const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const ui = @import("ui.zig");
const glproc = @import("glproc.zig");

extern fn glGetIntegerv(key: c_uint, value: [*]c_int) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glReadPixels(x: c_int, y: c_int, w: c_int, h: c_int, format: c_uint, kind: c_uint, data: ?*anyopaque) callconv(.c) void;

pub var enabled = false;
var pending = false;
var viewport: [4]c_int = @splat(0);
var center: [2]f32 = @splat(-1);
var sample: ?Reading = null;
var blade: ?Reading = null;

const Reading = struct {
    source: usize,
    width: u16,
    height: u16,
    density: f32,
    lambda: f32,
    mip: f32,
    mode: usize,
};

const modes = [_][]const u8{ "derivative estimate", "driver query", "biased estimate", "gradient estimate", "explicit request" };
const sources = [_][]const u8{ "Grass tint", "Ground map", "Ground bake", "Material layer", "Terrain layer", "Base texture", "Wear layer" };

pub fn init() void {
    const value = std.c.getenv("DF_SURFACE_AUDIT") orelse return;
    enabled = value[0] == '1' and std.c.getenv("DF_ES_SHADERS") == null;
}

const prefix =
    \\#define main surfaceOriginal
    \\uniform vec2 surfaceCenter = vec2(-1.0);
    \\int surfaceSource = 0;
    \\ivec2 surfaceDim = ivec2(0);
    \\vec2 surfaceTexel = vec2(0.0);
    \\vec2 surfaceMip = vec2(0.0);
    \\vec2 surfaceGradient(ivec2 dim, vec2 dx, vec2 dy) {
    \\    dx *= vec2(dim);
    \\    dy *= vec2(dim);
    \\    return vec2(3.0, 0.5 * log2(max(1e-12, max(dot(dx, dx), dot(dy, dy)))));
    \\}
    \\void surfacePick(int src, ivec2 dim, vec2 p, vec2 selected) {
    \\    if (src > surfaceSource && max(dim.x, dim.y) > 1) {
    \\        surfaceSource = src;
    \\        surfaceDim = dim;
    \\        surfaceTexel = p * vec2(dim);
    \\        surfaceMip = selected;
    \\    }
    \\}
    \\vec4 surfaceRead(int src, sampler2D s, vec2 p) {
    \\    surfacePick(src, textureSize(s, 0), p, SURFACE_LOD(s, p));
    \\    return texture(s, p);
    \\}
    \\vec4 surfaceRead(int src, sampler2D s, vec2 p, float b) {
    \\    surfacePick(src, textureSize(s, 0), p, vec2(2.0, b));
    \\    return texture(s, p, b);
    \\}
    \\vec4 surfaceLod(int src, sampler2D s, vec2 p, float lod) {
    \\    surfacePick(src, textureSize(s, 0), p, vec2(4.0, lod));
    \\    return textureLod(s, p, lod);
    \\}
    \\void surfaceLayer(int src, sampler2DArray s, vec3 p, vec2 selected) {
    \\    if (src == 3 && (p.z == 48.0 || p.z == 49.0)) src = 6;
    \\    surfacePick(src, textureSize(s, 0).xy, p.xy, selected);
    \\}
    \\vec4 surfaceRead(int src, sampler2DArray s, vec3 p) {
    \\    surfaceLayer(src, s, p, SURFACE_LOD(s, p.xy));
    \\    return texture(s, p);
    \\}
    \\vec4 surfaceRead(int src, sampler2DArray s, vec3 p, float b) {
    \\    surfaceLayer(src, s, p, vec2(2.0, b));
    \\    return texture(s, p, b);
    \\}
    \\vec4 surfaceLod(int src, sampler2DArray s, vec3 p, float lod) {
    \\    surfaceLayer(src, s, p, vec2(4.0, lod));
    \\    return textureLod(s, p, lod);
    \\}
    \\vec4 surfaceGrad(int src, sampler2DArray s, vec3 p, vec2 dx, vec2 dy) {
    \\    surfaceLayer(src, s, p, surfaceGradient(textureSize(s, 0).xy, dx, dy));
    \\    return textureGrad(s, p, dx, dy);
    \\}
    \\vec4 surfaceGrad(int src, sampler2D s, vec2 p, vec2 dx, vec2 dy) {
    \\    surfacePick(src, textureSize(s, 0), p, surfaceGradient(textureSize(s, 0), dx, dy));
    \\    return textureGrad(s, p, dx, dy);
    \\}
    \\
;

const suffix =
    \\
    \\#undef main
    \\void main() {
    \\    surfaceOriginal();
    \\    vec2 dx = dFdx(surfaceTexel), dy = dFdy(surfaceTexel);
    \\    float area = length(cross(dFdx(worldPos), dFdy(worldPos)));
    \\    ivec2 cell = ivec2(gl_FragCoord.xy) - ivec2(surfaceCenter);
    \\    if (surfaceCenter.x < 0.0 || any(lessThan(cell, ivec2(0))) || any(greaterThan(cell, ivec2(1)))) return;
    \\    float density = sqrt(abs(dx.x * dy.y - dx.y * dy.x) / max(area, 1e-18));
    \\    float lod = 0.5 * log2(max(1e-12, max(dot(dx, dx), dot(dy, dy))));
    \\    int i = cell.x + 2 * cell.y;
    \\    float raw = vec4(vec2(surfaceDim), density * 4.0, 32768.0 + lod * 512.0)[i];
    \\    float value = clamp(round(raw), 0.0, 65535.0);
    \\    float mip = surfaceMip.y + (surfaceMip.x == 0.0 || surfaceMip.x == 2.0 ? lod : 0.0);
    \\    int packet = int(surfaceMip.x) * 512 + int(clamp(round(mip * 32.0), 0.0, 511.0));
    \\    int tag = 8 + surfaceSource * 8 + i * 64 + ((packet >> (i * 3)) & 7);
    \\    finalColor = vec4(vec3(float(tag), mod(value, 256.0), floor(value / 256.0)) / 255.0, 1.0);
    \\}
    \\
;

pub fn instrument(src: [:0]const u8) !?[:0]u8 {
    if (!std.mem.startsWith(u8, src, "#version 330\n") or std.mem.indexOf(u8, src, "uniform mediump sampler2DArray terrainLib;") == null or std.mem.indexOf(u8, src, "#define TERRAIN_BAKE") != null) return null;
    const gpa = std.heap.c_allocator;
    var out: std.ArrayList(u8) = .empty;
    defer out.deinit(gpa);

    var start: usize = "#version 330\n".len;
    try out.appendSlice(gpa, switch (glproc.mipQuery()) {
        .extension => "#version 330\n#extension GL_ARB_texture_query_lod : enable\n#define SURFACE_LOD(s,p) vec2(1.0, textureQueryLOD(s,p).x)\n",
        .core => "#version 400\n#define SURFACE_LOD(s,p) vec2(1.0, textureQueryLod(s,p).x)\n",
        .estimate => "#version 330\n#define SURFACE_LOD(s,p) vec2(0.0)\n",
    });
    try out.appendSlice(gpa, prefix);
    var from = start;
    while (std.mem.indexOfPos(u8, src, from, "texture")) |at| {
        from = at + "texture".len;
        const tail = src[from..];
        const spec: struct { name: []const u8, len: usize } = if (std.mem.startsWith(u8, tail, "("))
            .{ .name = "surfaceRead(", .len = 1 }
        else if (std.mem.startsWith(u8, tail, "Grad("))
            .{ .name = "surfaceGrad(", .len = 5 }
        else if (std.mem.startsWith(u8, tail, "Lod("))
            .{ .name = "surfaceLod(", .len = 4 }
        else
            continue;
        const arg = from + spec.len;
        const names = [_][]const u8{ "groundMap,", "groundLit,", "matLib,", "terrainLib,", "texture0," };
        for (names, 1..) |name, id| {
            if (!std.mem.startsWith(u8, src[arg..], name)) continue;
            try out.appendSlice(gpa, src[start..at]);
            try out.appendSlice(gpa, spec.name);
            try out.append(gpa, '0' + @as(u8, @intCast(id)));
            try out.append(gpa, ',');
            start = arg;
            from = arg + name.len;
            break;
        }
    }
    try out.appendSlice(gpa, src[start..]);
    try out.appendSlice(gpa, suffix);
    return try out.toOwnedSliceSentinel(gpa, 0);
}

const blade_suffix =
    \\
    \\#undef main
    \\uniform vec2 surfaceCenter = vec2(-1.0);
    \\void main() {
    \\    surfaceOriginal();
    \\    ivec2 cell = ivec2(gl_FragCoord.xy) - ivec2(surfaceCenter);
    \\    if (surfaceCenter.x >= 0.0 && all(greaterThanEqual(cell, ivec2(0))) && all(lessThanEqual(cell, ivec2(1)))) finalColor = vec4(239.0, 17.0, 213.0, 255.0) / 255.0;
    \\}
    \\
;

pub fn bladeShader(src: [:0]const u8) ![:0]u8 {
    const line = "#version 330\n".len;
    return std.mem.concatWithSentinel(std.heap.c_allocator, u8, &.{ src[0..line], "#define main surfaceOriginal\n", src[line..], blade_suffix }, 0);
}

pub fn bladeSource(tex: rl.Texture2D, scale: f32) void {
    if (!pending or tex.id == 0 or scale <= 0) return;
    blade = .{ .source = 0, .width = @intCast(tex.width), .height = @intCast(tex.height), .density = @as(f32, @floatFromInt(tex.width)) * scale, .lambda = 0, .mip = 0, .mode = 4 };
}

pub fn arm() void {
    sample = null;
    blade = null;
    pending = true;
    viewport = @splat(0);
}

pub fn bind(sh: rl.Shader) void {
    const loc = rl.GetShaderLocation(sh, "surfaceCenter");
    if (loc < 0) return;
    if (pending and viewport[2] == 0) {
        glGetIntegerv(0x0ba2, &viewport);
        for (&center, 0..) |*coord, i| coord.* = @floatFromInt(viewport[i] + @divTrunc(viewport[2 + i] - 1, 2));
    }
    rlgl.rlSetUniform(loc, &center, rl.SHADER_UNIFORM_VEC2, 1);
}

fn decode(pixels: [4][4]u8) ?Reading {
    if (blade) |grass| {
        const hit = pixels[@intCast(3 - (viewport[2] & 1) - 2 * (viewport[3] & 1))];
        if (hit[0] == 239 and hit[1] == 17 and hit[2] == 213) return grass;
    }
    const header = pixels[0][0] & 0xf8;
    if (header < 16 or header > 56) return null;
    var packet: u16 = 0;
    var values: [4]u16 = undefined;
    for (pixels, &values, 0..) |pixel, *value, i| {
        if ((pixel[0] & 0xf8) != header + 64 * i) return null;
        packet |= @as(u16, pixel[0] & 7) << @intCast(3 * i);
        value.* = @as(u16, pixel[1]) | (@as(u16, pixel[2]) << 8);
    }
    if (values[0] == 0 or values[1] == 0 or values[2] == 0 or packet / 512 >= modes.len) return null;
    return .{
        .source = (header - 8) / 8,
        .mode = packet / 512,
        .mip = @as(f32, @floatFromInt(packet % 512)) / 32,
        .width = values[0],
        .height = values[1],
        .density = @as(f32, @floatFromInt(values[2])) * 0.25,
        .lambda = (@as(f32, @floatFromInt(values[3])) - 32768) / 512,
    };
}

pub fn capture(scene: ?c_uint) void {
    if (!pending) return;
    pending = false;
    defer center = @splat(-1);
    if (viewport[2] < 2 or viewport[3] < 2) return;
    var previous: [1]c_int = undefined;
    if (scene) |id| {
        glGetIntegerv(0x8caa, &previous);
        glBindFramebuffer(0x8ca8, id);
    }
    var pixels: [4][4]u8 = @splat(@splat(0));
    glReadPixels(@intFromFloat(center[0]), @intFromFloat(center[1]), 2, 2, 0x1908, 0x1401, &pixels);
    if (scene != null) glBindFramebuffer(0x8ca8, @intCast(previous[0]));
    sample = decode(pixels);
}

pub fn draw(font: rl.Font) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const k = std.math.clamp(@min(w / 1180, h / 760), 0.75, 1.35);
    const x = 18 * k;
    const y = h * 0.31;
    ui.card(x, y, 324 * k, 122 * k, 1);
    ui.box(x + 12 * k, y + 14 * k, 3 * k, 14 * k, ui.accent);
    ui.text(font, "SURFACE  /  CENTER", x + 23 * k, y + 11 * k, 16 * k, ui.accent);
    var buf: [128]u8 = undefined;
    const size = std.fmt.bufPrintSentinel(&buf, "Render {d} x {d}     Display {d} x {d}", .{ viewport[2], viewport[3], rl.GetRenderWidth(), rl.GetRenderHeight() }, 0) catch "";
    ui.text(font, size, x + 12 * k, y + 94 * k, 14 * k, ui.dim);
    const cx = w * 0.5;
    const cy = h * 0.5;
    ui.box(cx - 3, cy - 3, 6, 6, ui.ink);
    ui.box(cx - 2, cy - 2, 4, 4, ui.accent);
    const hit = sample orelse {
        ui.text(font, "No stable texture sample", x + 12 * k, y + 47 * k, 16 * k, ui.white);
        return;
    };
    const source = std.fmt.bufPrintSentinel(&buf, "{s}    {d} x {d}", .{ sources[hit.source], hit.width, hit.height }, 0) catch "";
    ui.text(font, source, x + 12 * k, y + 34 * k, 17 * k, ui.white);
    if (hit.source == 0) {
        const soil = std.fmt.bufPrintSentinel(&buf, "{d:.1} ground texels/m", .{hit.density}, 0) catch "";
        ui.text(font, soil, x + 12 * k, y + 54 * k, 15 * k, ui.white);
        ui.text(font, "Mip 0    (vertex request at grass root)", x + 12 * k, y + 74 * k, 15 * k, ui.white);
        return;
    }
    const detail = std.fmt.bufPrintSentinel(&buf, "{d:.1} texels/m     {d:.2} texels/pixel", .{ hit.density, @exp2(hit.lambda) }, 0) catch "";
    ui.text(font, detail, x + 12 * k, y + 54 * k, 15 * k, if (hit.lambda < -1) ui.orange else ui.white);
    const mip = std.fmt.bufPrintSentinel(&buf, "Mip {d:.2}    ({s})", .{ hit.mip, modes[hit.mode] }, 0) catch "";
    ui.text(font, mip, x + 12 * k, y + 74 * k, 15 * k, ui.white);
}
