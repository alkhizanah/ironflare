const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const nitroshape = @import("nitroshape.zig");
const vehicleart = @import("vehicleart.zig");

const Vec3 = shared.math.Vec3;
const vehicle = shared.vehicle;
const gpa = std.heap.page_allocator;

pub const Paint = struct {
    tint: [3]f32,
    hot: [3]f32,
    level: f32 = 1,
    run: f32,
    sweep: [2]f32 = .{ 2, -2 },
    floor: f32 = 0,
    clock: f32 = 0,
    heat: [4]f32 = .{ 0, 0, 0, 2.4 },
    pipe: [4]f32 = .{ 0, 0, 0, 0 },
    lane: [4]f32 = .{ 0, 0, 0, 1 },
    cast: [3]f32 = .{ 0, 0, 0 },
    wing: f32 = 99,
};

const Skin = struct {
    fill: rl.Mesh,
    points: []Vec3,
    span: f32,
    mid: f32,
};

const Raw = struct { verts: []f32, norms: []f32 };

var skins: [vehicle.count]?Skin = @splat(null);
var waiting: [vehicle.count]?Raw = @splat(null);

const Program = struct { shader: rl.Shader, material: rl.Material, eye: c_int, sweep: c_int, tint: c_int, hot: c_int, shape: c_int, heat: c_int, pipe: c_int, lane: c_int, cast: c_int };

var cached: ?Program = null;

const fill_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform highp vec3 eyeLocal;
    \\out highp vec3 lp;
    \\out vec4 ln;
    \\out float firm;
    \\void main() {
    \\    lp = vertexPosition;
    \\    firm = smoothstep(0.5, 0.78, vertexColor.a);
    \\    ln = vec4(vertexColor.rgb * 2.0 - 1.0, vertexNormal.z);
    \\    gl_Position = mvp * vec4(vertexPosition + normalize(eyeLocal - vertexPosition) * 0.05, 1.0);
    \\}
;

const fill_fs =
    \\#version 330
    \\in highp vec3 lp;
    \\in vec4 ln;
    \\in float firm;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform highp vec3 eyeLocal;
    \\uniform vec4 sweep;
    \\uniform vec4 tint;
    \\uniform vec3 hot;
    \\uniform highp vec4 shape;
    \\uniform vec4 heat;
    \\uniform vec4 pipe;
    \\uniform vec4 lane;
    \\uniform vec3 second;
    \\void main() {
    \\    vec3 n = normalize(ln.xyz);
    \\    vec3 e = normalize(eyeLocal - lp);
    \\    float flow = texture(texture0, vec2(lp.x * 0.42 + lp.y * 0.38, lp.z * 0.13 - shape.z)).r;
    \\    float s = 0.5 - (lp.z - shape.y) / shape.x;
    \\    float at = s + (flow - 0.5) * 0.16;
    \\    float wave = smoothstep(0.0, 0.07, sweep.x - at) * smoothstep(0.0, 0.07, at - sweep.y);
    \\    float crest = wave * max(1.0 - abs(sweep.x - at - 0.08) * 7.0, 0.0);
    \\    float lit = max(wave, sweep.z) * sweep.w;
    \\    float sky = smoothstep(-0.55, 0.05, n.y);
    \\    float rim = (1.0 - abs(dot(n, e))) * (0.35 + 0.65 * firm) * sky;
    \\    float turn = smoothstep(0.52, 0.95, rim);
    \\    float edge = smoothstep(0.36, 0.94, rim);
    \\    float wing = smoothstep(tint.w, tint.w + 0.02, lp.y) * smoothstep(0.87, 0.88, s);
    \\    float glow = edge * edge * 0.8 + turn * (0.5 + 0.8 * flow) + wing * (0.06 + 0.3 * flow + 0.25 * edge);
    \\    float wind = abs(lp.x) * 1.25 + lp.y * 0.5 + 0.22 * sin(lp.z * 1.5 + shape.z * 6.2832) + (flow - 0.5) * 0.12;
    \\    float vein = max(1.0 - abs(fract(wind) - 0.5) * 15.0, 0.0) * (0.35 + 0.9 * smoothstep(0.3, 0.6, flow));
    \\    float vein2 = vein * vein * (0.25 + rim) * sky * shape.w;
    \\    float flat1 = 1.0 - smoothstep(0.45, 0.8, abs(n.x));
    \\    float wob = (flow - 0.5) * 0.1;
    \\    float ax = abs(lp.x);
    \\    vec2 off = vec2(ax - lane.x + wob, ax - lane.y - wob);
    \\    off *= off;
    \\    vec2 band = exp(-min(off * 330.0, 16.0)) * (0.35 + 0.95 * smoothstep(0.32, 0.66, flow));
    \\    band *= lane.z * flat1 * sky * smoothstep(0.12, 0.42, s);
    \\    float k = glow * lane.w + vein2 * 0.8 + band.y * 0.8 + crest * (0.3 + 0.7 * turn);
    \\    vec3 d = vec3(abs(lp.x) - pipe.x, lp.y - pipe.y, (lp.z - pipe.z) * 0.6);
    \\    float q = max(1.0 - dot(d, d) * heat.w, 0.0);
    \\    float warm = pipe.w * q * q * (0.3 + 0.7 * max(-ln.w, 0.0));
    \\    vec3 c = (tint.rgb * k + second * band.x + hot * (turn * turn * 0.4 + vein2 * 0.55 + band.x * 0.12 + crest * 0.15)) * lit + heat.rgb * warm;
    \\    float a = clamp((k * 0.85 + band.x * 0.6) * lit + warm * 0.3, 0.0, 0.76);
    \\    finalColor = vec4(min(c, 1.0), a);
    \\}
;

fn program(noise: rl.Texture2D) Program {
    if (cached) |p| return p;

    const shader = gfx.mediumShader(fill_vs, fill_fs);
    var material = rl.LoadMaterialDefault();

    material.shader = shader;
    material.maps[0].texture = noise;
    cached = .{
        .shader = shader,
        .material = material,
        .eye = rl.GetShaderLocation(shader, "eyeLocal"),
        .sweep = rl.GetShaderLocation(shader, "sweep"),
        .tint = rl.GetShaderLocation(shader, "tint"),
        .hot = rl.GetShaderLocation(shader, "hot"),
        .shape = rl.GetShaderLocation(shader, "shape"),
        .heat = rl.GetShaderLocation(shader, "heat"),
        .pipe = rl.GetShaderLocation(shader, "pipe"),
        .lane = rl.GetShaderLocation(shader, "lane"),
        .cast = rl.GetShaderLocation(shader, "second"),
    };

    return cached.?;
}

pub fn warm(noise: rl.Texture2D) void {
    _ = program(noise);
}

pub fn has(kind: usize) bool {
    return skins[kind] != null;
}

fn gather(meshes: []const rl.Mesh, scale: f32) ?Raw {
    var count: usize = 0;

    for (meshes) |m| {
        if (m.vertices != null and m.normals != null) count += @intCast(m.triangleCount * 3);
    }

    if (count == 0) return null;

    const verts = gpa.alloc(f32, count * 3) catch return null;
    const norms = gpa.alloc(f32, count * 3) catch {
        gpa.free(verts);

        return null;
    };
    var n: usize = 0;

    for (meshes) |m| {
        if (m.vertices == null or m.normals == null) continue;

        for (0..@intCast(m.triangleCount * 3)) |i| {
            const v: usize = if (m.indices != null) m.indices[i] else i;

            for (0..3) |a| {
                verts[n * 3 + a] = m.vertices[v * 3 + a] * scale;
                norms[n * 3 + a] = m.normals[v * 3 + a];
            }

            n += 1;
        }
    }

    return .{ .verts = verts, .norms = norms };
}

fn free(raw: Raw) void {
    gpa.free(raw.verts);
    gpa.free(raw.norms);
}

pub fn body(kind: usize, model: rl.Model, waits: bool) void {
    if (waiting[kind]) |old| free(old);

    waiting[kind] = gather(model.meshes[0..@intCast(model.meshCount)], vehicleart.heroes[kind].scale);

    if (!waits) settle(kind, null);
}

pub fn glass(kind: usize, model: rl.Model) void {
    if (waiting[kind] == null) return;

    const pane = gather(model.meshes[0..@intCast(model.meshCount)], vehicleart.heroes[kind].scale);
    defer if (pane) |p| free(p);

    settle(kind, pane);
}

pub fn finish() void {
    for (0..vehicle.count) |kind| {
        if (waiting[kind] == null) continue;

        settle(kind, null);

        return;
    }
}

pub fn drop(kind: usize) void {
    const s = skins[kind] orelse return;

    rl.UnloadMesh(s.fill);
    gpa.free(s.points);
    skins[kind] = null;
}

pub fn release() void {
    for (0..vehicle.count) |kind| {
        drop(kind);

        if (waiting[kind]) |raw| free(raw);

        waiting[kind] = null;
    }
}

fn settle(kind: usize, pane: ?Raw) void {
    const raw = waiting[kind] orelse return;

    waiting[kind] = null;
    defer free(raw);
    drop(kind);

    build(kind, raw, if (pane) |p| p.verts else &.{}) catch {};
}

fn build(kind: usize, raw: Raw, pane: []const f32) !void {
    var arena_state: std.heap.ArenaAllocator = .init(gpa);
    defer arena_state.deinit();

    const arena = arena_state.allocator();
    const keep = try nitroshape.outside(arena, raw.verts, raw.norms, pane);
    var kept: usize = 0;

    for (keep) |k| {
        if (k) kept += 1;
    }

    if (kept < 20) return;

    const verts = try room(f32, kept * 9);
    const norms = try room(f32, kept * 9);
    var out: usize = 0;

    for (keep, 0..) |k, t| {
        if (!k) continue;

        @memcpy(verts[out * 9 ..][0..9], raw.verts[t * 9 ..][0..9]);
        @memcpy(norms[out * 9 ..][0..9], raw.norms[t * 9 ..][0..9]);
        out += 1;
    }

    var low: f32 = 1e9;
    var high: f32 = -1e9;

    for (0..kept * 3) |i| {
        low = @min(low, verts[i * 3 + 2]);
        high = @max(high, verts[i * 3 + 2]);
    }

    const soft = try nitroshape.soften(arena, verts, norms);
    const cols = try room(u8, soft.len * 4);

    for (soft, 0..) |n, v| cols[v * 4 ..][0..4].* = .{ coded(n.way.x), coded(n.way.y), coded(n.way.z), @intFromFloat(std.math.clamp(n.firm, 0, 1) * 255) };

    const spots = try gpa.dupe(Vec3, try nitroshape.surface(arena, verts));
    var fill = upload(verts, norms, cols);

    shed(&fill);
    skins[kind] = .{ .fill = fill, .points = spots, .span = high - low, .mid = (high + low) * 0.5 };
}

fn coded(k: f32) u8 {
    return @intFromFloat(std.math.clamp(k * 127.5 + 127.5, 0, 255));
}

fn room(comptime T: type, n: usize) ![]T {
    const raw = rl.MemAlloc(@intCast(@max(n, 1) * @sizeOf(T))) orelse return error.OutOfMemory;

    return @as([*]T, @ptrCast(@alignCast(raw)))[0..n];
}

fn upload(verts: []f32, norms: []f32, cols: []u8) rl.Mesh {
    var m: rl.Mesh = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(verts.len / 3);
    m.triangleCount = @intCast(verts.len / 9);
    m.vertices = verts.ptr;
    m.normals = norms.ptr;
    m.colors = cols.ptr;

    rl.UploadMesh(&m, false);

    return m;
}

fn shed(m: *rl.Mesh) void {
    rl.MemFree(m.vertices);
    rl.MemFree(m.normals);
    rl.MemFree(m.colors);
    m.vertices = null;
    m.normals = null;
    m.colors = null;
}

pub fn points(kind: usize) []const Vec3 {
    return if (skins[kind]) |s| s.points else &.{};
}

pub fn span(kind: usize) [2]f32 {
    return if (skins[kind]) |s| .{ s.span, s.mid } else .{ 1, 0 };
}

pub fn draw(kind: usize, transform: rl.Matrix, eye: Vec3, paint: Paint, close: bool, noise: rl.Texture2D) void {
    const s = skins[kind] orelse return;
    const p = program(noise);
    const local = [3]f32{ eye.x, eye.y, eye.z };
    const sweep = [4]f32{ paint.sweep[0], paint.sweep[1], paint.floor, paint.level };
    const tint = [4]f32{ paint.tint[0], paint.tint[1], paint.tint[2], paint.wing };
    const shape = [4]f32{ s.span, s.mid, @mod(paint.clock * 0.42, 1), paint.run };

    rlgl.rlSetBlendMode(rl.BLEND_ALPHA_PREMULTIPLY);
    rlgl.rlEnableDepthMask();
    rl.SetShaderValue(p.shader, p.eye, &local, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(p.shader, p.sweep, &sweep, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.tint, &tint, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.hot, &paint.hot, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(p.shader, p.shape, &shape, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.heat, &paint.heat, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.pipe, &paint.pipe, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.lane, &paint.lane, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(p.shader, p.cast, &paint.cast, rl.SHADER_UNIFORM_VEC3);

    if (close) {
        rlgl.rlColorMask(false, false, false, false);
        gfx.tally(s.fill, 1);
        rl.DrawMesh(s.fill, p.material, transform);
        rlgl.rlColorMask(true, true, true, true);
    }

    gfx.tally(s.fill, 1);
    rl.DrawMesh(s.fill, p.material, transform);
    rlgl.rlDisableDepthMask();
}
