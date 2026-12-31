const std = @import("std");
const memlog = @import("memlog.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const grading = @import("look.zig");
const pvs = @import("pvs.zig");
const etc = @import("etc.zig");
const glproc = @import("glproc.zig");
const assets = @import("assets.zig");

const Vec3 = shared.math.Vec3;

extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

const tex_array: c_uint = 0x8C1A;
const texture_slot: c_int = 2;
const lod_count = 3;
pub var lod_reach = [lod_count - 1]f32{ 75, 210 };
const reach: f32 = 2000;
const stride = 20;
const max_chunks = 2048;

const Kind = enum(u8) { road, ground, solid, cutout, decal };
const kind_count = 5;

const Set = enum { ground, solid, alpha };

const shared_layers = [3]usize{ 15, 9, 8 };
const max_extra = 16;
const prefix = [3]u8{ 'g', 's', 'a' };

var layer_count = shared_layers;
var track_tag: [32]u8 = undefined;
var track_tag_len: usize = 0;

fn layerPath(name: []u8, set: usize, layer: usize, ext: []const u8) ![]const u8 {
    var buf: [512]u8 = undefined;
    const own = try std.fmt.bufPrint(name, "tracks/{s}/{c}{d}.{s}", .{ track_tag[0..track_tag_len], prefix[set], layer, ext });

    if (layer >= shared_layers[set] or assets.exists(assets.file(&buf, own))) return own;

    return std.fmt.bufPrint(name, "tracks/near/{c}{d}.{s}", .{ prefix[set], layer, ext });
}

fn countLayers(set: usize) usize {
    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;
    const ext: []const u8 = if (assets.mobile) "etc" else if (set == @backingInt(Set.alpha)) "png" else "jpg";
    var n = shared_layers[set];

    while (n < shared_layers[set] + max_extra) : (n += 1) {
        const sub = layerPath(&name, set, n, ext) catch break;

        if (!assets.exists(assets.file(&buf, sub))) break;
    }

    return n;
}

const Part = struct {
    vao: c_uint,
    vbo: c_uint,
    ibo: c_uint,
    count: u32,
    kind: Kind,
    origin: [4]f32,
    uv_base: [2]f32,
};

const Chunk = struct {
    center: Vec3,
    radius: f32,
    parts: [lod_count][]Part,
    lod: u8 = lod_count - 1,
};

const Program = struct {
    shader: rl.Shader,
    mvp: c_int,
    origin: c_int,
    uv_base: c_int,
    view: c_int,
    fog: c_int,
    fog_color: c_int,
    sun: c_int,
    maps: c_int,
    aerial: c_int,
    road_look: c_int,
    dyn_vp: c_int,
    dyn_map: c_int,
    dyn_bias: c_int,
    dyn_shade: c_int,
    dyn_scale: c_int,
};

const vs =
    \\#version 330
    \\layout(location = 0) in vec3 vertexPosition;
    \\layout(location = 1) in vec2 vertexLayer;
    \\layout(location = 2) in vec2 vertexUv;
    \\layout(location = 3) in vec4 vertexColor;
    \\layout(location = 4) in vec4 vertexAux;
    \\uniform mat4 mvp;
    \\uniform highp vec4 origin;
    \\uniform highp vec2 uvBase;
    \\uniform highp vec3 viewPos;
    \\uniform vec2 fogParam;
    \\uniform vec4 aerial;
    \\uniform vec3 sunDir;
    \\uniform highp mat4 dynVP;
    \\out highp vec3 dynPos;
    \\out float inscat;
    \\out highp vec2 uv0;
    \\out highp vec2 uv1;
    \\out highp vec2 uv2;
    \\out vec4 tint;
    \\flat out vec2 layer;
    \\out float fog;
    \\out float sunVis;
    \\out float sheen;
    \\out float wet;
    \\out highp vec3 eyeDir;
    \\const float tile[32] = float[32](0.36, 0.36, 0.42, 0.36, 0.55, 0.8, 0.26, 0.24, 0.3, 0.3, 0.3, 0.2, 0.26, 0.3, 0.42, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3);
    \\void main() {
    \\    highp vec3 world = origin.xyz + vertexPosition * origin.w;
    \\    highp vec2 own = vertexUv / 512.0 + uvBase;
    \\    uv0 = vertexAux.y > 0.5 ? own : world.xz * tile[int(vertexLayer.x) & 31];
    \\    uv1 = vertexAux.y > 0.5 ? own : world.xz * tile[int(vertexLayer.y) & 31];
    \\    uv2 = own;
    \\    layer = vertexLayer;
    \\    tint = vertexColor;
    \\    highp vec3 toEye = viewPos - world;
    \\    highp float dist = length(toEye);
    \\    float dens = fogParam.x * 0.55;
    \\    float cap = 0.85;
    \\    inscat = 0.0;
    \\    if (aerial.w > 0.5) {
    \\        dens *= 0.55 + 1.6 * exp(-max(0.5 * (world.y + viewPos.y) - aerial.x, 0.0) * aerial.y);
    \\        cap = 0.95;
    \\        float s = max(dot(-toEye / max(dist, 0.1), sunDir), 0.0);
    \\        s *= s;
    \\        inscat = s * s * aerial.z;
    \\    }
    \\    fog = min(1.0 - exp(-max(dist - fogParam.y, 0.0) * dens), cap);
    \\    sunVis = vertexAux.x;
    \\    float graze = 1.0 - clamp(toEye.y / max(dist, 0.1), 0.0, 1.0);
    \\    float g2 = graze * graze;
    \\    sheen = g2 * g2 * g2 * 0.34;
    \\    wet = vertexAux.z;
    \\    eyeDir = toEye / max(dist, 0.1);
    \\    dynPos = (dynVP * vec4(world + vec3(0.0, 0.04, 0.0), 1.0)).xyz * 0.5 + 0.5;
    \\    gl_Position = mvp * vec4(world, 1.0);
    \\}
;

const fs_head =
    \\#version 330
    \\
++ (if (assets.mobile) "#define SINGLE_DYNAMIC_TAP\n" else "") ++
    \\
    \\in highp vec2 uv0;
    \\in highp vec2 uv1;
    \\in highp vec2 uv2;
    \\in vec4 tint;
    \\flat in vec2 layer;
    \\in float fog;
    \\in float inscat;
    \\in float sunVis;
    \\in float sheen;
    \\in float wet;
    \\in highp vec3 eyeDir;
    \\uniform mediump sampler2DArray maps;
    \\uniform vec3 fogColor;
    \\uniform vec3 sunDir;
    \\uniform vec4 roadLook;
    \\uniform mediump sampler2DShadow dynMap;
    \\uniform highp vec4 dynBias;
    \\uniform float dynShade;
    \\uniform highp float dynScale;
    \\in highp vec3 dynPos;
    \\out vec4 finalColor;
    \\vec3 airColor() {
    \\    return fogColor + vec3(0.5, 0.45, 0.36) * inscat;
    \\}
    \\float dynLight() {
    \\    if (dynBias.w < 0.5) return 1.0;
    \\    highp vec2 rim = min(dynPos.xy, 1.0 - dynPos.xy);
    \\    if (min(rim.x, rim.y) <= 0.0 || dynPos.z >= 1.0) return 1.0;
    \\    highp float ref = dynPos.z - dynBias.z;
    \\    highp vec2 du = vec2(dynPos.x * dynScale, dynPos.y);
    \\    float d = texture(dynMap, vec3(du, ref));
    \\#ifndef SINGLE_DYNAMIC_TAP
    \\    if (dynBias.w > 1.5) {
    \\        highp vec2 o = vec2(dynScale, 1.0) * (0.5 / 2048.0);
    \\        d = 0.25 * (texture(dynMap, vec3(du - o, ref)) + texture(dynMap, vec3(du + o, ref)) + texture(dynMap, vec3(du + vec2(o.x, -o.y), ref)) + texture(dynMap, vec3(du + vec2(-o.x, o.y), ref)));
    \\    }
    \\#endif
    \\    return mix(1.0, d, smoothstep(0.0, 0.08, min(rim.x, rim.y)));
    \\}
    \\void main() {
    \\
;

const fs_road = fs_head ++
    \\    vec3 a = texture(maps, vec3(uv0, layer.x)).rgb;
    \\    float broad = texture(maps, vec3(uv0.yx * 0.137, layer.x)).g;
    \\    vec3 c = a * tint.rgb * 3.0 * (0.72 + broad * 0.56);
    \\    if (layer.x < 0.5 || (layer.x > 7.5 && layer.x < 10.5)) {
    \\        c *= roadLook.z;
    \\        vec3 nm = texture(maps, vec3(uv0, 1.0)).rgb;
    \\        vec2 slope = nm.xy * 2.0 - 1.0;
    \\        c *= 1.0 + (slope.x * sunDir.x - slope.y * sunDir.z) * sunVis * 0.85;
    \\        vec3 nn = normalize(vec3(slope.x * 0.8, 1.0, -slope.y * 0.8));
    \\        vec3 v = normalize(eyeDir);
    \\        float rough = clamp(mix(0.42, 0.92, nm.b) - max(wet, roadLook.y) * 0.3 - roadLook.x * 0.22, 0.12, 1.0);
    \\        float fres = 0.04 + 0.96 * pow(1.0 - max(dot(nn, v), 0.0), 5.0);
    \\        float gloss = 1.0 - rough;
    \\        c = mix(c, fogColor * (1.02 + roadLook.x * 0.12), min((fres * (0.25 + gloss * 0.9) + sheen * 0.35) * (1.0 + roadLook.x), 0.88));
    \\        vec3 hv = normalize(sunDir + v);
    \\        float r2 = rough * rough;
    \\        float power = min(2.0 / (r2 * r2), 300.0);
    \\        float lobe = exp2((max(dot(nn, hv), 0.0) - 1.0) * power * 1.4427) * (power + 8.0) * 0.012;
    \\        c += vec3(1.0, 0.94, 0.82) * min(lobe, 2.0) * sunVis * (0.04 + fres) * gloss * (1.0 + roadLook.x * 2.0);
    \\    }
    \\    c *= mix(1.0, dynShade, (1.0 - dynLight()) * sunVis);
    \\    float wt = max(wet, layer.x < 0.5 ? roadLook.y : 0.0);
    \\    if (wt > 0.01) {
    \\        vec3 v = normalize(eyeDir);
    \\        float graze = 1.0 - clamp(v.y, 0.0, 1.0);
    \\        vec3 r = vec3(-v.x, v.y, -v.z);
    \\        float glint = pow(max(dot(r, sunDir), 0.0), 12.0) * sunVis;
    \\        c = mix(c * (1.0 - 0.38 * wt), fogColor * 1.08, wt * (0.1 + 0.72 * graze * graze));
    \\        c += vec3(1.0, 0.95, 0.85) * glint * wt * 0.55;
    \\    }
    \\    finalColor = vec4(mix(c, airColor(), fog), 1.0);
    \\}
;

const fs_ground = fs_head ++
    \\    vec3 a = texture(maps, vec3(uv0, layer.x)).rgb;
    \\    vec3 b = texture(maps, vec3(uv1, layer.y)).rgb;
    \\    float broad = texture(maps, vec3(uv0.yx * 0.137, layer.x)).g;
    \\    float k = clamp((tint.a * 2.0 - 1.0 + (b.g - a.g) * 1.3) * 1.7 + 0.5, 0.0, 1.0);
    \\    vec3 c = mix(a, b, k) * tint.rgb * 3.0 * (0.72 + broad * 0.56);
    \\    if (layer.x + layer.y < 0.5) c = mix(c, fogColor * 0.92, sheen * (0.55 + a.g * 0.9));
    \\    if (wet > 0.01) {
    \\        float graze = 1.0 - clamp(normalize(eyeDir).y, 0.0, 1.0);
    \\        c = mix(c * (1.0 - 0.3 * wet), fogColor * 1.05, wet * (0.1 + 0.5 * graze * graze));
    \\    }
    \\    c *= mix(1.0, dynShade, (1.0 - dynLight()) * sunVis);
    \\    finalColor = vec4(mix(c, airColor(), fog), 1.0);
    \\}
;

const fs_solid = fs_head ++
    \\    vec3 c = texture(maps, vec3(uv2, layer.x)).rgb * tint.rgb * 3.0;
    \\    finalColor = vec4(mix(c, airColor(), fog), 1.0);
    \\}
;

const fs_cutout = fs_head ++
    \\    vec4 t = texture(maps, vec3(uv2, layer.x), -0.6);
    \\    if (t.a < 0.42) discard;
    \\    vec3 c = t.rgb * tint.rgb * 1.5;
    \\    finalColor = vec4(mix(c, airColor(), fog), 1.0);
    \\}
;

var medium = true;

const fs_decal = fs_head ++
    \\    vec4 t = texture(maps, vec3(uv2, layer.x));
    \\    vec3 c = t.rgb * tint.rgb * 1.5;
    \\    finalColor = vec4(mix(c, airColor(), fog), t.a * tint.a);
    \\}
;

const depth_vs =
    \\#version 330
    \\layout(location = 0) in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\uniform highp vec4 origin;
    \\void main() {
    \\    gl_Position = mvp * vec4(origin.xyz + vertexPosition * origin.w, 1.0);
    \\}
;

const depth_fs =
    \\#version 330
    \\out vec4 finalColor;
    \\void main() {
    \\    finalColor = vec4(1.0);
    \\}
;

var depth_program: ?rl.Shader = null;
var depth_mvp: c_int = -1;
var depth_origin: c_int = -1;

var programs: [kind_count]Program = undefined;
var programs_ready = false;
var textures: [3]c_uint = .{ 0, 0, 0 };
var chunks: []Chunk = &.{};
var order: [max_chunks]u16 = undefined;
var keys: [max_chunks]f32 = undefined;
var visible: usize = 0;

pub var drawn_tris: u64 = 0;

fn program(comptime fragment: [:0]const u8) Program {
    const sh = if (medium) gfx.mediumShader(vs, fragment) else gfx.shader(vs, fragment);

    return .{
        .shader = sh,
        .mvp = rl.GetShaderLocation(sh, "mvp"),
        .origin = rl.GetShaderLocation(sh, "origin"),
        .uv_base = rl.GetShaderLocation(sh, "uvBase"),
        .view = rl.GetShaderLocation(sh, "viewPos"),
        .fog = rl.GetShaderLocation(sh, "fogParam"),
        .fog_color = rl.GetShaderLocation(sh, "fogColor"),
        .sun = rl.GetShaderLocation(sh, "sunDir"),
        .maps = rl.GetShaderLocation(sh, "maps"),
        .aerial = rl.GetShaderLocation(sh, "aerial"),
        .road_look = rl.GetShaderLocation(sh, "roadLook"),
        .dyn_vp = rl.GetShaderLocation(sh, "dynVP"),
        .dyn_map = rl.GetShaderLocation(sh, "dynMap"),
        .dyn_bias = rl.GetShaderLocation(sh, "dynBias"),
        .dyn_shade = rl.GetShaderLocation(sh, "dynShade"),
        .dyn_scale = rl.GetShaderLocation(sh, "dynScale"),
    };
}

fn compressedArray(set: usize) bool {
    var name: [64]u8 = undefined;
    var buf: [512]u8 = undefined;
    var id: c_uint = 0;
    var format: c_uint = 0;

    for (0..layer_count[set]) |layer| {
        assets.pace();

        const sub = layerPath(&name, set, layer, "etc") catch return false;
        var size: c_int = 0;
        const raw = rl.LoadFileData(assets.file(&buf, sub).ptr, &size) orelse return false;

        defer rl.UnloadFileData(raw);

        const data = raw[0..@intCast(size)];
        const head = etc.header(data) orelse return false;

        if (id == 0) {
            format = if (head.alpha) 0x9278 else 0x9274;
            glGenTextures(1, &id);
            glBindTexture(tex_array, id);
            glproc.texStorage3D(tex_array, head.mips, format, head.width, head.height, @intCast(layer_count[set]));
            textures[set] = id;
        }

        var w: c_int = head.width;
        var h: c_int = head.height;

        for (0..head.mips) |mip| {
            const bytes = etc.level(data, mip) orelse return false;

            glproc.compressedTexSubImage3D(tex_array, @intCast(mip), @intCast(layer), w, h, 1, format, @intCast(bytes.len), bytes.ptr);
            w = @max(1, @divTrunc(w, 2));
            h = @max(1, @divTrunc(h, 2));
        }
    }

    return true;
}

fn plainArray(set: usize) bool {
    const gpa = std.heap.page_allocator;
    var name: [64]u8 = undefined;
    var buf: [512]u8 = undefined;
    var pixels: []u8 = &.{};
    var side: c_int = 0;

    defer if (pixels.len > 0) gpa.free(pixels);

    const ext: []const u8 = if (set == @backingInt(Set.alpha)) "png" else "jpg";

    for (0..layer_count[set]) |layer| {
        assets.pace();

        const sub = layerPath(&name, set, layer, ext) catch return false;
        var image = rl.LoadImage(assets.file(&buf, sub).ptr);

        if (image.data == null) return false;

        defer rl.UnloadImage(image);

        rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

        const bytes: usize = @intCast(image.width * image.height * 4);

        if (pixels.len == 0) {
            side = image.width;
            pixels = gpa.alloc(u8, bytes * layer_count[set]) catch return false;
        }

        if (image.width != side or image.height != side) return false;

        const source: [*]const u8 = @ptrCast(image.data);

        @memcpy(pixels[layer * bytes ..][0..bytes], source[0..bytes]);
    }

    var id: c_uint = 0;

    glGenTextures(1, &id);
    glBindTexture(tex_array, id);
    glproc.texImage3D(tex_array, 0, 0x8058, side, side, @intCast(layer_count[set]), 0, 0x1908, 0x1401, pixels.ptr);
    glproc.generateMipmap(tex_array);
    @import("texpack.zig").squeezeArray(id, side, @intCast(layer_count[set]));
    glBindTexture(tex_array, id);
    textures[set] = id;

    return true;
}

fn loadTextures() bool {
    for (0..textures.len) |set| {
        assets.pace();
        layer_count[set] = countLayers(set);

        const ok = if (comptime assets.mobile) compressedArray(set) else plainArray(set);

        if (!ok) return false;

        const wrap: c_int = 0x2901;

        glTexParameteri(tex_array, 0x2802, wrap);
        glTexParameteri(tex_array, 0x2803, wrap);
        glTexParameteri(tex_array, 0x2800, 0x2601);
        glTexParameteri(tex_array, 0x2801, 0x2703);
        if (assets.mobile) glTexParameteri(tex_array, 0x84FE, if (set == @backingInt(Set.ground)) 4 else 2) else @import("glproc.zig").surfaceAnisotropy(tex_array);
        glBindTexture(tex_array, 0);
    }

    return true;
}

fn read(comptime T: type, data: []const u8, at: *usize) !T {
    if (at.* + @sizeOf(T) > data.len) return error.Truncated;

    const v = std.mem.readInt(T, data[at.*..][0..@sizeOf(T)], .little);

    at.* += @sizeOf(T);

    return v;
}

fn readF(data: []const u8, at: *usize) !f32 {
    return @bitCast(try read(u32, data, at));
}

fn readPart(data: []const u8, at: *usize) !Part {
    const kind_raw = try read(u32, data, at);

    if (kind_raw >= kind_count) return error.Format;

    var part: Part = undefined;

    part.kind = @fromBackingInt(@intCast(kind_raw));

    for (&part.origin) |*v| v.* = try readF(data, at);
    for (&part.uv_base) |*v| v.* = try readF(data, at);

    const vertices = try read(u32, data, at);

    part.count = try read(u32, data, at);

    const vertex_bytes = @as(usize, vertices) * stride;
    const index_bytes = @as(usize, part.count) * 2;
    const total = std.mem.alignForward(usize, vertex_bytes + index_bytes, 4);

    if (at.* + total > data.len) return error.Truncated;

    part.vao = rlgl.rlLoadVertexArray();
    _ = rlgl.rlEnableVertexArray(part.vao);
    part.vbo = rlgl.rlLoadVertexBuffer(data[at.*..].ptr, @intCast(vertex_bytes), false);

    const short: c_int = 0x1402;
    const byte: c_int = 0x1401;

    rlgl.rlSetVertexAttribute(0, 3, short, false, stride, 0);
    rlgl.rlSetVertexAttribute(1, 2, byte, false, stride, 6);
    rlgl.rlSetVertexAttribute(2, 2, short, false, stride, 8);
    rlgl.rlSetVertexAttribute(3, 4, byte, true, stride, 12);
    rlgl.rlSetVertexAttribute(4, 4, byte, true, stride, 16);

    for (0..5) |i| rlgl.rlEnableVertexAttribute(@intCast(i));

    part.ibo = rlgl.rlLoadVertexBufferElement(data[at.* + vertex_bytes ..].ptr, @intCast(index_bytes), false);
    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();
    at.* += total;

    return part;
}

fn parse(data: []const u8) !void {
    const gpa = std.heap.page_allocator;

    if (data.len < 12 or !std.mem.eql(u8, data[0..4], "DFNR")) return error.Format;

    var at: usize = 4;

    if (try read(u32, data, &at) != 1) return error.Version;

    const count = try read(u32, data, &at);

    if (count > max_chunks) return error.Format;

    chunks = try gpa.alloc(Chunk, count);

    for (chunks) |*c| c.* = .{ .center = .{}, .radius = 0, .parts = @splat(&.{}) };

    for (chunks) |*c| {
        assets.pace();
        c.center = .{ .x = try readF(data, &at), .y = try readF(data, &at), .z = try readF(data, &at) };
        c.radius = try readF(data, &at);

        for (&c.parts) |*list| {
            const n = try read(u32, data, &at);
            const parts = try gpa.alloc(Part, n);

            for (parts) |*p| p.* = try readPart(data, &at);

            list.* = parts;
        }

        var l: usize = lod_count - 1;

        while (l > 0) {
            l -= 1;

            if (c.parts[l].len == 0 and c.parts[l + 1].len > 0) c.parts[l] = c.parts[l + 1];
        }
    }
}

pub fn active() bool {
    return chunks.len > 0;
}

pub fn load(tag: []const u8) void {
    unload();

    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;
    const sub = std.fmt.bufPrint(&name, "tracks/{s}/near.bin", .{tag}) catch return;
    var size: c_int = 0;
    const raw = rl.LoadFileData(assets.file(&buf, sub).ptr, &size) orelse return;

    defer rl.UnloadFileData(raw);

    memlog.at("near.bin read");

    track_tag_len = @min(tag.len, track_tag.len);
    @memcpy(track_tag[0..track_tag_len], tag[0..track_tag_len]);

    if (!programs_ready) {
        if (assets.mobile) {
            var prop: [92]u8 = @splat(0);

            medium = !(__system_property_get("debug.df.tsmedium", &prop) > 0 and prop[0] == '0');
        }

        assets.pace();

        inline for (.{ fs_road, fs_ground, fs_solid, fs_cutout, fs_decal }, 0..) |fs, k| {
            programs[k] = program(fs);
            assets.pace();
        }

        programs_ready = true;
    }

    if (!loadTextures()) {
        std.log.err("trackside {s}: textures missing", .{tag});
        unload();

        return;
    }

    memlog.at("near textures");

    parse(raw[0..@intCast(size)]) catch |e| {
        std.log.err("trackside {s}: {s}", .{ tag, @errorName(e) });
        unload();
    };
}

pub fn unload() void {
    const gpa = std.heap.page_allocator;

    for (chunks) |c| {
        for (c.parts, 0..) |list, l| {
            if (l + 1 < lod_count and list.ptr == c.parts[l + 1].ptr) continue;

            for (list) |p| {
                rlgl.rlUnloadVertexArray(p.vao);
                rlgl.rlUnloadVertexBuffer(p.vbo);
                rlgl.rlUnloadVertexBuffer(p.ibo);
            }

            if (list.len > 0) gpa.free(list);
        }
    }

    if (chunks.len > 0) gpa.free(chunks);

    for (&textures) |*t| {
        if (t.* != 0) rlgl.rlUnloadTexture(t.*);

        t.* = 0;
    }

    chunks = &.{};
    visible = 0;
}

fn pick(c: *Chunk, distance: f32) void {
    var lod: usize = c.lod;

    while (lod > 0 and distance < lod_reach[lod - 1] * 0.94) lod -= 1;
    while (lod < lod_count - 1 and distance > lod_reach[lod] * 1.06) lod += 1;

    c.lod = @intCast(lod);
}

fn gather(eye: Vec3) void {
    visible = 0;
    const visibility = pvs.fromEye(eye);

    for (chunks, 0..) |*c, i| {
        const d = c.center.sub(eye).length() - c.radius;

        if (d > reach) continue;
        if (!gfx.sphereVisible(c.center, c.radius)) continue;
        if (!visibility.visible(c.center, c.radius)) continue;

        pick(c, d);
        order[visible] = @intCast(i);
        keys[i] = d;
        visible += 1;
    }

    std.mem.sort(u16, order[0..visible], &keys, struct {
        fn less(k: *[max_chunks]f32, a: u16, b: u16) bool {
            return k[a] < k[b];
        }
    }.less);
}

fn pass(r: *gfx.Renderer, eye: Vec3, kind: Kind, mvp: rlgl.Matrix) void {
    const p = programs[@backingInt(kind)];
    const set: Set = switch (kind) {
        .road, .ground => .ground,
        .solid => .solid,
        .cutout, .decal => .alpha,
    };
    const hazy = r.haze > 0;
    const fog = [2]f32{ if (hazy) r.fog * (1 + 1.4 * r.haze) else r.fog, if (hazy) 10 else 60 };
    const view = [3]f32{ eye.x, eye.y, eye.z };
    const sun = [3]f32{ r.sun_dir.x, r.sun_dir.y, r.sun_dir.z };
    const slot = texture_slot;

    rlgl.rlEnableShader(p.shader.id);
    rlgl.rlSetUniformMatrix(p.mvp, mvp);
    rlgl.rlSetUniform(p.view, &view, rl.SHADER_UNIFORM_VEC3, 1);
    rlgl.rlSetUniform(p.fog, &fog, rl.SHADER_UNIFORM_VEC2, 1);
    rlgl.rlSetUniform(p.fog_color, if (hazy) &r.haze_color else &r.fog_color, rl.SHADER_UNIFORM_VEC3, 1);
    rlgl.rlSetUniform(p.sun, &sun, rl.SHADER_UNIFORM_VEC3, 1);
    rlgl.rlSetUniform(p.maps, &slot, rl.SHADER_UNIFORM_INT, 1);
    rlgl.rlSetUniform(p.aerial, &r.aerial, rl.SHADER_UNIFORM_VEC4, 1);

    const lk = grading.current();
    const road_look = [4]f32{ lk.gloss, lk.wet, lk.road, 0 };

    rlgl.rlSetUniform(p.road_look, &road_look, rl.SHADER_UNIFORM_VEC4, 1);

    const dyn_unit = gfx.dyn_slot;
    const dyn = r.dynBias();
    const shade: f32 = 0.45;

    rl.SetShaderValueMatrix(p.shader, p.dyn_vp, r.dyn_vp);
    rlgl.rlSetUniform(p.dyn_map, &dyn_unit, rl.SHADER_UNIFORM_INT, 1);
    rlgl.rlSetUniform(p.dyn_bias, &dyn, rl.SHADER_UNIFORM_VEC4, 1);
    rlgl.rlSetUniform(p.dyn_shade, &shade, rl.SHADER_UNIFORM_FLOAT, 1);

    const scale = gfx.shadowAtlas()[0];

    rlgl.rlSetUniform(p.dyn_scale, &scale, rl.SHADER_UNIFORM_FLOAT, 1);
    rlgl.rlActiveTextureSlot(texture_slot);
    glBindTexture(tex_array, textures[@backingInt(set)]);

    for (order[0..visible]) |ci| {
        const c = &chunks[ci];

        for (c.parts[c.lod]) |part| {
            if (part.kind != kind) continue;

            rlgl.rlSetUniform(p.origin, &part.origin, rl.SHADER_UNIFORM_VEC4, 1);
            rlgl.rlSetUniform(p.uv_base, &part.uv_base, rl.SHADER_UNIFORM_VEC2, 1);
            _ = rlgl.rlEnableVertexArray(part.vao);
            rlgl.rlDrawVertexArrayElements(0, @intCast(part.count), null);
            gfx.draw_calls += 1;
            gfx.draw_tris += part.count / 3;
            drawn_tris += part.count / 3;
        }
    }

    rlgl.rlDisableVertexArray();
    glBindTexture(tex_array, 0);
    rlgl.rlActiveTextureSlot(0);
    rlgl.rlDisableShader();
}

fn transform() rlgl.Matrix {
    return gfx.viewProjectionGl();
}

pub fn drawOpaque(r: *gfx.Renderer, eye: Vec3) void {
    if (chunks.len == 0) return;

    gather(eye);
    drawn_tris = 0;
    rlgl.rlDrawRenderBatchActive();

    const mvp = transform();

    pass(r, eye, .road, mvp);
    pass(r, eye, .solid, mvp);
    pass(r, eye, .ground, mvp);
}

pub fn drawShadow(r: *gfx.Renderer) void {
    if (chunks.len == 0 or r.skip) return;

    const sh = depth_program orelse made: {
        const made = gfx.shader(depth_vs, depth_fs);

        depth_mvp = rl.GetShaderLocation(made, "mvp");
        depth_origin = rl.GetShaderLocation(made, "origin");
        depth_program = made;

        break :made made;
    };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableShader(sh.id);
    rlgl.rlSetUniformMatrix(depth_mvp, transform());

    for (chunks) |*c| {
        if (!gfx.inDynamic(c.center, c.radius)) continue;

        for (c.parts[1]) |part| {
            if (part.kind != .solid) continue;

            rlgl.rlSetUniform(depth_origin, &part.origin, rl.SHADER_UNIFORM_VEC4, 1);
            _ = rlgl.rlEnableVertexArray(part.vao);
            rlgl.rlDrawVertexArrayElements(0, @intCast(part.count), null);
            gfx.draw_calls += 1;
            gfx.draw_tris += part.count / 3;
        }
    }

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableShader();
}

pub fn drawCutout(r: *gfx.Renderer, eye: Vec3) void {
    if (chunks.len == 0) return;

    rlgl.rlDrawRenderBatchActive();
    const mvp = transform();

    rlgl.rlDisableBackfaceCulling();
    pass(r, eye, .cutout, mvp);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableColorBlend();
    rlgl.rlDisableDepthMask();
    pass(r, eye, .decal, mvp);
    rlgl.rlEnableDepthMask();
    rlgl.rlDisableColorBlend();
}
