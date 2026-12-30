const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const smoke_fx = @import("guidedfx.zig");

const math = shared.math;
const Vec3 = math.Vec3;

pub const Kind = enum { car, bike, shell, strela, cell, sea, air, jet };

pub const Flame = struct { long: f32, half: f32, cruise: f32, thin: f32, boost: f32, beads: f32, mouth: f32 };

pub const Style = struct {
    gap: f32,
    life: f32,
    from: f32,
    to: f32,
    grow: f32,
    alpha: f32,
    twist: f32,
    turn: f32,
    wander: f32,
    tint: [3]f32,
    late: [3]f32,
    glow: f32,
    flame: Flame,
    sparks: f32,
};

pub fn styleOf(kind: Kind) Style {
    return switch (kind) {
        .car => .{ .gap = 4, .life = 7, .from = 0.2, .to = 2.1, .grow = 1.5, .alpha = 0.86, .twist = 0.55, .turn = 26, .wander = 0.7, .tint = .{ 0.96, 0.95, 0.93 }, .late = .{ 0.86, 0.88, 0.91 }, .glow = 0.035, .flame = .{ .long = 5.2, .half = 0.5, .cruise = 2.3, .thin = 0.25, .boost = 0.7, .beads = 5, .mouth = 0.07 }, .sparks = 34 },
        .bike => .{ .gap = 4, .life = 6, .from = 0.15, .to = 1.6, .grow = 1.3, .alpha = 0.76, .twist = 0.8, .turn = 17, .wander = 0.8, .tint = .{ 0.93, 0.95, 0.97 }, .late = .{ 0.84, 0.87, 0.92 }, .glow = 0.03, .flame = .{ .long = 4, .half = 0.38, .cruise = 1.9, .thin = 0.2, .boost = 0.5, .beads = 6, .mouth = 0.052 }, .sparks = 22 },
        .shell => .{ .gap = 3, .life = 5, .from = 0.2, .to = 1.7, .grow = 1.1, .alpha = 0.8, .twist = 0.9, .turn = 19, .wander = 0.5, .tint = .{ 0.88, 0.83, 0.75 }, .late = .{ 0.76, 0.75, 0.73 }, .glow = 0.045, .flame = .{ .long = 3.6, .half = 0.42, .cruise = 1.3, .thin = 0.17, .boost = 0.45, .beads = 4, .mouth = 0.056 }, .sparks = 60 },
        .strela => .{ .gap = 6, .life = 10, .from = 0.3, .to = 4, .grow = 1.9, .alpha = 0.94, .twist = 0.8, .turn = 38, .wander = 0.9, .tint = .{ 0.98, 0.97, 0.95 }, .late = .{ 0.87, 0.89, 0.92 }, .glow = 0.04, .flame = .{ .long = 9.5, .half = 0.8, .cruise = 4.4, .thin = 0.4, .boost = 1.3, .beads = 6, .mouth = 0.13 }, .sparks = 46 },
        .cell => .{ .gap = 6, .life = 12, .from = 0.45, .to = 7, .grow = 2.4, .alpha = 0.96, .twist = 0.7, .turn = 60, .wander = 1.2, .tint = .{ 0.98, 0.97, 0.95 }, .late = .{ 0.88, 0.9, 0.93 }, .glow = 0.06, .flame = .{ .long = 13, .half = 1.25, .cruise = 6, .thin = 0.55, .boost = 1.9, .beads = 5, .mouth = 0.2 }, .sparks = 70 },
        .sea => .{ .gap = 5, .life = 10, .from = 0.3, .to = 3.9, .grow = 1.8, .alpha = 0.9, .twist = 0.8, .turn = 34, .wander = 1, .tint = .{ 0.94, 0.95, 0.96 }, .late = .{ 0.84, 0.87, 0.91 }, .glow = 0.045, .flame = .{ .long = 8, .half = 0.75, .cruise = 3.6, .thin = 0.36, .boost = 1.1, .beads = 6, .mouth = 0.12 }, .sparks = 44 },
        .air => .{ .gap = 9, .life = 9, .from = 0.36, .to = 4, .grow = 2, .alpha = 0.92, .twist = 1.1, .turn = 52, .wander = 1.1, .tint = .{ 0.97, 0.98, 1 }, .late = .{ 0.86, 0.89, 0.94 }, .glow = 0.03, .flame = .{ .long = 12, .half = 0.82, .cruise = 5.5, .thin = 0.42, .boost = 1.6, .beads = 7, .mouth = 0.085 }, .sparks = 40 },
        .jet => .{ .gap = 14, .life = 9, .from = 0.55, .to = 8.5, .grow = 2.6, .alpha = 0.92, .twist = 1.8, .turn = 90, .wander = 1.8, .tint = .{ 0.98, 0.97, 0.95 }, .late = .{ 0.85, 0.89, 0.95 }, .glow = 0.022, .flame = .{ .long = 17, .half = 1.2, .cruise = 9, .thin = 0.62, .boost = 1.6, .beads = 7, .mouth = 0.11 }, .sparks = 30 },
    };
}

pub const trail_count = 58;
pub const capped_count = 10;

const lean = @import("assets.zig").mobile;
const point_count = 160;
const pair_most = 4095;
const flame_most = 40;
const noise_size = 256;
const fineness: f32 = if (lean) 4 else 9;
const merge: f32 = if (lean) 0.5 else 0.45;
const relax_passes = if (lean) 2 else 7;
const width: f32 = if (lean) 1.24 else 1.4;
const step_most: u32 = if (lean) 2 else 6;

const Point = struct { at: Vec3 = .{}, push: Vec3 = .{}, blow: Vec3 = .{}, born: f32 = 0, strength: f32 = 0, wide: f32 = 1, run: f32 = 0, floor: f32 = -1e9, slow: f32 = 0, quick: f32 = 0, rag: [2]f32 = .{ 0, 0 }, joined: bool = false };

const Trail = struct {
    kind: Kind = .car,
    points: [point_count]Point = undefined,
    next: u32 = 0,
    len: u32 = 0,
    head: Vec3 = .{},
    way: Vec3 = .{ .z = 1 },
    fed: f32 = -1,
    strength: f32 = 0,
    wide: f32 = 1,
    run: f32 = 0,
    seed: f32 = 0,
    spin: f32 = 0,
    size: f32 = 1,
    broken: bool = true,
    open: bool = false,
    capped: bool = false,
};

const Corner = extern struct { at: [4]f32, run: [4]f32, side: [4]f32, tint: [4]u8, extra: [4]u8 };
const Tongue = extern struct { at: [4]f32, cfg: [4]f32, more: [4]f32 };
const Node = struct { at: Vec3, r: f32, alpha: f32, age: f32, run: f32, floor: f32, rag: [2]f32 = .{ 0, 0 }, slot: usize = 0 };

pub var wind: Vec3 = .{};
pub var lag: f32 = 0;
pub var film = false;
pub var night: f32 = 0;

const Bend = struct { id: usize = trail_count, end: f32 = 0, span: f32 = 1, shift: Vec3 = .{} };

var bent: Bend = .{};
pub var ready = false;

var trails: [trail_count]Trail = @splat(.{});
var corners: [(pair_most + 1) * 2]Corner = undefined;
var pairs: usize = 0;
var tongues: [flame_most * 4]Tongue = undefined;
var flames: usize = 0;
var clock: f32 = 0;
const Pair = struct { smoke: gl.Id = 0, fire: gl.Id = 0, locs: [4]c_int = @splat(-1), fire_locs: [2]c_int = @splat(-1) };

var sky: Pair = .{};
var open: Pair = .{};
var noise: gl.Id = 0;
var ribbon: gl.Id = 0;
var ribbon_bytes: gl.Id = 0;
var ribbon_order: gl.Id = 0;
var torch: gl.Id = 0;
var torch_bytes: gl.Id = 0;
var torch_order: gl.Id = 0;

const vs =
    \\layout(location = 0) in highp vec4 at;
    \\layout(location = 1) in highp vec4 run;
    \\layout(location = 2) in highp vec4 side;
    \\layout(location = 3) in vec4 tint;
    \\layout(location = 4) in vec4 extra;
    \\uniform highp mat4 project;
    \\uniform highp vec4 sun;
    \\out highp vec4 where;
    \\out highp vec2 weft;
    \\out vec4 ink;
    \\out vec4 beam;
    \\out highp vec3 far;
    \\void main() {
    \\    highp vec3 to = normalize(-at.xyz + vec3(0.00001));
    \\    highp vec3 along = normalize(cross(side.xyz, to) + vec3(0.00001));
    \\    where = vec4(at.w * run.y, run.y, run.x, run.z);
    \\    weft = vec2(side.w, run.w);
    \\    float glare = max(dot(-to, sun.xyz), 0.0);
    \\    beam = vec4(dot(sun.xyz, side.xyz), dot(sun.xyz, along), dot(sun.xyz, to), glare * glare * glare * glare * glare);
    \\    ink = tint;
    \\    far = vec3(length(at.xyz), extra.y, extra.x);
    \\    gl_Position = project * vec4(at.xyz, 1.0);
    \\}
    \\
;

const open_lib =
    \\float hidden(highp float dist) {
    \\    return 0.0;
    \\}
    \\
;

const cover_lib =
    \\uniform sampler2D cover;
    \\uniform sampler2D reach;
    \\uniform highp vec4 screen;
    \\float hidden(highp float dist) {
    \\    highp vec2 p = gl_FragCoord.xy * screen.xy;
    \\    vec4 over = texture(cover, p);
    \\    if (over.a < 0.004) return 0.0;
    \\    highp vec2 far = texture(reach, p).rg / max(over.a, 0.004);
    \\    far = far * far * screen.z;
    \\    return over.a * smoothstep(far.x, far.y * 1.12 + 60.0, dist);
    \\}
    \\
;

const fs =
    \\in highp vec4 where;
    \\in highp vec2 weft;
    \\in vec4 ink;
    \\in vec4 beam;
    \\in highp vec3 far;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D noise;
    \\uniform highp vec4 light;
    \\uniform highp vec4 sun;
    \\void main() {
    \\    highp float r = where.y;
    \\    float old = clamp(where.w, 0.0, 1.0);
    \\    float u = where.x / r;
    \\    vec2 w = texture(noise, vec2(where.z, where.x * 0.6) * weft.x + vec2(weft.y * 5.3, weft.y)).gr;
    \\    highp vec2 p = vec2(where.z + 0.3 * where.x + (w.y - 0.5) * r * 1.1, where.x * (1.0 + 0.25 * u * u) + (w.x - 0.5) * r * 0.8);
    \\    highp vec2 seed = vec2(weft.y, weft.y * 3.1);
    \\#ifdef PHONE
    \\    vec4 n = texture(noise, p * weft.x * 1.9 + seed);
    \\#else
    \\    highp float zoom = log2(max(r, 0.05) * 0.6);
    \\    highp float low = floor(zoom);
    \\    highp float fine = 0.07 / exp2(low);
    \\    highp vec2 px = dFdx(p) * fine;
    \\    highp vec2 py = dFdy(p) * fine;
    \\    vec4 n = mix(textureGrad(noise, p * fine + seed, px, py), textureGrad(noise, p * fine * 0.5 + seed, px * 0.5, py * 0.5), zoom - low);
    \\#endif
    \\    float tear = sqrt(old);
    \\#ifdef PHONE
    \\    float x = u * 1.26 + (w.x - 0.5) * (0.5 + 0.7 * tear);
    \\#else
    \\    float x = u * 1.42 + (w.x - 0.5) * (0.5 + 0.9 * tear) + (n.g - 0.5) * 0.3;
    \\#endif
    \\    float thick = max(1.0 - x * x, 0.0);
    \\    float deep = sqrt(thick);
    \\    float body = thick * 1.2 - 0.06 - 0.12 * tear - 0.3 * old * old + ((n.r - 0.5) * (0.75 + 0.35 * tear) + (w.y - 0.5) * 2.1 * tear + (n.g - 0.5) * 1.5 * tear) * (0.15 + 0.85 * deep);
    \\    float veil = max(1.0 - u * u, 0.0);
    \\    float cut = 1.0 - exp(-max(body, 0.0) * mix(3.8, 1.5, tear) - veil * veil * veil * max(n.g + w.y - 0.8, 0.0) * (0.12 + 0.6 * tear));
    \\    cut *= mix(1.0, smoothstep(0.5, 0.74, 0.5 * w.y + 0.5 * n.g + 0.12 * deep), old);
    \\    cut *= smoothstep(0.0, 0.4, veil);
    \\    float alpha = ink.a * cut * far.y;
    \\    vec2 slope = (n.ba - 0.5) * 1.1;
    \\    vec3 face = vec3(clamp(x, -1.0, 1.0) * 0.9 + slope.y, slope.x, 0.3 + 0.55 * deep);
    \\    float lit = clamp(0.4 + 0.58 * dot(face, beam.xyz) + 0.3 * (1.0 - cut), 0.0, 1.0);
    \\    lit *= mix(0.46, 1.12, smoothstep(0.22, 0.76, 0.25 * n.r + 0.35 * n.g + 0.4 * w.y));
    \\    vec3 c = ink.rgb * mix(vec3(0.47, 0.53, 0.63), vec3(1.05, 1.03, 1.0), lit) * light.rgb;
    \\    c += light.rgb * vec3(1.0, 0.95, 0.87) * beam.w * (1.0 - cut) * 0.8;
    \\    c = mix(c, mix(vec3(0.95, 0.42, 0.16), vec3(1.0, 0.8, 0.56), clamp(far.z * 0.7 + n.r * 0.5 - 0.15, 0.0, 1.0)), far.z * (0.5 + 0.5 * deep));
    \\    alpha *= 1.0 - hidden(far.x);
    \\    color = vec4(min(c, vec3(1.0)) * alpha, alpha);
    \\}
    \\
;

const fire_vs =
    \\layout(location = 0) in highp vec4 at;
    \\layout(location = 1) in highp vec4 cfg;
    \\layout(location = 2) in highp vec4 more;
    \\uniform highp mat4 project;
    \\out highp vec4 spot;
    \\out highp vec4 set;
    \\out highp float far;
    \\void main() {
    \\    spot = vec4(at.w, cfg.x, cfg.y, cfg.z);
    \\    set = more;
    \\    far = length(at.xyz);
    \\    gl_Position = project * vec4(at.xyz, 1.0);
    \\}
    \\
;

const fire_fs =
    \\in highp vec4 spot;
    \\in highp vec4 set;
    \\in highp float far;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D noise;
    \\void main() {
    \\    float y = spot.y;
    \\    float x = spot.x;
    \\    highp vec2 p = vec2(y * set.x * 0.11 - spot.z * 2.3, x * 0.16 + spot.w);
    \\    vec4 n = texture(noise, p);
    \\    vec4 m = texture(noise, p * vec2(2.1, 2.3) - vec2(spot.z * 1.7, 0.37));
    \\    float rough = 0.6 * n.r + 0.4 * m.r - 0.5;
    \\    float power = set.z;
    \\    float open = set.w + (1.0 - set.w) * smoothstep(0.0, 0.5, y + 0.06);
    \\    float wide = open * (1.0 - 0.55 * smoothstep(0.35, 1.0, y)) * 0.74;
    \\    float across = abs(x + (n.g - 0.5) * 0.35 * y) / wide + rough * (0.1 + 1.3 * y);
    \\    float body = clamp(1.0 - across, 0.0, 1.0);
    \\    float reach = y * (1.0 + 0.35 * across) + (m.g - 0.5) * 0.4 * y;
    \\    float tail = 1.0 - smoothstep(0.3, 0.96, reach);
    \\    float beat = 0.5 + 0.5 * cos((y * set.x + 0.5 * abs(x) * (1.0 - y)) * set.y - 1.0);
    \\    float bead = beat * beat * smoothstep(0.08, 0.55, body) * (1.0 - smoothstep(0.1, 0.62, y));
    \\    float heat = body * tail * (0.62 + 0.38 * power);
    \\    float glow = heat * (0.78 - 0.3 * y) + bead * 0.46 - 0.12 * (1.0 - beat) * (1.0 - smoothstep(0.3, 0.7, y));
    \\    glow += rough * 0.5 * heat * (0.3 + y);
    \\    vec3 c = mix(vec3(0.82, 0.24, 0.06), vec3(1.0, 0.47, 0.13), smoothstep(0.02, 0.24, glow));
    \\    c = mix(c, vec3(1.0, 0.76, 0.38), smoothstep(0.2, 0.46, glow));
    \\    c = mix(c, vec3(1.0, 0.97, 0.9), smoothstep(0.46, 0.8, glow));
    \\    c = mix(c, vec3(0.8, 0.9, 1.0), (1.0 - smoothstep(0.02, 0.17, y)) * smoothstep(0.05, 0.4, body));
    \\    float a = smoothstep(0.0, 0.42, heat) * smoothstep(0.0, 0.03, y - 0.02 * x * x) * min(1.0, power * 1.6);
    \\    a *= 1.0 - hidden(far);
    \\    color = vec4(c * a, a * (0.35 + 0.5 * smoothstep(0.1, 0.5, heat)));
    \\}
    \\
;

fn pairOf(lib: []const u8) Pair {
    var out = Pair{ .smoke = gl.program(&.{vs}, &.{ lib, fs }), .fire = gl.program(&.{fire_vs}, &.{ lib, fire_fs }) };

    for ([_]gl.Id{ out.smoke, out.fire }) |id| {
        if (id == 0) continue;

        gl.use(id);
        gl.set1i(gl.locate(id, "noise"), 0);
        gl.set1i(gl.locate(id, "cover"), 2);
        gl.set1i(gl.locate(id, "reach"), 3);
    }

    for ([_][*:0]const u8{ "project", "sun", "light", "screen" }, 0..) |name, i| out.locs[i] = gl.locate(out.smoke, name);
    for ([_][*:0]const u8{ "project", "screen" }, 0..) |name, i| out.fire_locs[i] = gl.locate(out.fire, name);

    return out;
}

fn pairFor(v: View) *const Pair {
    return if (!v.clouds and open.smoke != 0 and open.fire != 0) &open else &sky;
}

pub fn load(gpa: std.mem.Allocator) void {
    if (ready) return;

    sky = pairOf(cover_lib);

    if (lean) open = pairOf(open_lib);

    if (sky.smoke == 0 or sky.fire == 0) return;

    gl.use(0);

    const pixels = gpa.alloc(u8, noise_size * noise_size * 4) catch return;

    defer gpa.free(pixels);

    gl.aside(pixels, paint);
    noise = gl.genTexture();
    gl.bind(0, gl.flat, noise);
    gl.image2(gl.flat, gl.rgba8, noise_size, noise_size, gl.rgba, gl.byte, pixels.ptr);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, true);
    gl.bind(0, gl.flat, 0);

    const order = gpa.alloc(u16, pair_most * 6) catch return;

    defer gpa.free(order);

    for (0..pair_most) |i| {
        const k: u16 = @intCast(i * 2);

        order[i * 6 ..][0..6].* = .{ k, k + 1, k + 2, k + 2, k + 1, k + 3 };
    }

    ribbon = gl.genArray();
    gl.array(ribbon);
    ribbon_bytes = gl.buffer(gl.vertices, std.mem.sliceAsBytes(corners[0..2]));

    const wide = @sizeOf(Corner);

    for (0..3) |i| gl.attribute(@intCast(i), 4, 0x1406, false, wide, i * 16);

    gl.attribute(3, 4, gl.byte, true, wide, 48);
    gl.attribute(4, 4, gl.byte, true, wide, 52);
    ribbon_order = gl.buffer(gl.indices, std.mem.sliceAsBytes(order));

    var fan: [flame_most * 6]u16 = undefined;

    for (0..flame_most) |i| {
        const k: u16 = @intCast(i * 4);

        fan[i * 6 ..][0..6].* = .{ k, k + 1, k + 2, k + 2, k + 1, k + 3 };
    }

    torch = gl.genArray();
    gl.array(torch);
    torch_bytes = gl.buffer(gl.vertices, std.mem.sliceAsBytes(tongues[0..4]));

    for (0..3) |i| gl.attribute(@intCast(i), 4, 0x1406, false, @sizeOf(Tongue), i * 16);

    torch_order = gl.buffer(gl.indices, std.mem.sliceAsBytes(&fan));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
    ready = true;
    reset();
}

pub fn drop() void {
    ready = false;
    gl.dropTexture(&noise);

    for ([_]*Pair{ &sky, &open }) |p| {
        gl.dropProgram(&p.smoke);
        gl.dropProgram(&p.fire);
    }

    gl.dropArray(&ribbon);
    gl.dropArray(&torch);
    gl.dropBuffer(&ribbon_bytes);
    gl.dropBuffer(&ribbon_order);
    gl.dropBuffer(&torch_bytes);
    gl.dropBuffer(&torch_order);
}

pub fn reset() void {
    for (&trails) |*t| {
        t.len = 0;
        t.fed = -1;
        t.broken = true;
        t.open = false;
    }

    pairs = 0;
    flames = 0;
    clock = 0;
    lag = 0;
    film = false;
    bent = .{};
    wind = .{};
}

fn hash(n: u32) f32 {
    var h = n;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;
    h = h *% 2654435769;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216;
}

fn spotOf(x: i32, y: i32, period: i32, seed: u32) u32 {
    const a: u32 = @bitCast(@mod(x, period));
    const b: u32 = @bitCast(@mod(y, period));

    return a *% 374761393 +% b *% 668265263 +% seed *% 2246822519;
}

fn value(x: f32, y: f32, period: i32, seed: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    const fx = x - @floor(x);
    const fy = y - @floor(y);
    const u = fx * fx * (3 - 2 * fx);
    const v = fy * fy * (3 - 2 * fy);
    const top = std.math.lerp(hash(spotOf(ix, iy, period, seed)), hash(spotOf(ix + 1, iy, period, seed)), u);
    const low = std.math.lerp(hash(spotOf(ix, iy + 1, period, seed)), hash(spotOf(ix + 1, iy + 1, period, seed)), u);

    return std.math.lerp(top, low, v);
}

fn billow(x: f32, y: f32, period: i32, seed: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    var top: f32 = 0;

    for (0..3) |j| {
        for (0..3) |i| {
            const cx = ix + @as(i32, @intCast(i)) - 1;
            const cy = iy + @as(i32, @intCast(j)) - 1;
            const at = spotOf(cx, cy, period, seed);
            const dx = @as(f32, @floatFromInt(cx)) + 0.15 + 0.7 * hash(at) - x;
            const dy = @as(f32, @floatFromInt(cy)) + 0.15 + 0.7 * hash(at +% 31) - y;
            const size = 0.62 + 0.36 * hash(at +% 67);

            const ball = 1 - (dx * dx + dy * dy) / (size * size);
            const join = @max(0, 0.45 - @abs(top - ball));

            top = @max(top, ball) + join * join * 0.55;
        }
    }

    return @sqrt(@max(0, top));
}

fn heightAt(px: f32, py: f32) f32 {
    const x = px / noise_size;
    const y = py / noise_size;
    const skew = 0.16 * (value(x * 4, y * 4, 4, 5) - 0.5) + 0.05 * (value(x * 13, y * 13, 13, 15) - 0.5);
    const swing = 0.16 * (value(x * 4, y * 4, 4, 9) - 0.5) + 0.05 * (value(x * 13, y * 13, 13, 19) - 0.5);
    var sum: f32 = 0;

    sum += 0.3 * billow((x + skew) * 3, (y + swing) * 3, 3, 11);
    sum += 0.24 * value((x + swing) * 7, (y + skew) * 7, 7, 53);
    sum += 0.2 * billow((x + swing) * 8, (y + skew) * 8, 8, 23);
    sum += 0.13 * value((x - skew) * 17, (y + swing) * 17, 17, 59);
    sum += 0.09 * billow((x + skew) * 21, (y - swing) * 21, 21, 37);
    sum += 0.06 * value(x * 41, y * 41, 41, 41);
    sum += 0.04 * value(x * 86, y * 86, 86, 47);

    return sum;
}

fn paint(out: []u8) void {
    const S = struct {
        var rows: [noise_size][noise_size]f32 = undefined;
    };

    for (0..noise_size) |y| {
        for (0..noise_size) |x| S.rows[y][x] = heightAt(@floatFromInt(x), @floatFromInt(y));
    }

    for (0..noise_size) |y| {
        for (0..noise_size) |x| {
            const h = S.rows[y][x];
            const dx = S.rows[y][(x + noise_size - 2) % noise_size] - S.rows[y][(x + 2) % noise_size];
            const dy = S.rows[(y + noise_size - 2) % noise_size][x] - S.rows[(y + 2) % noise_size][x];
            const fx = @as(f32, @floatFromInt(x)) / noise_size;
            const fy = @as(f32, @floatFromInt(y)) / noise_size;
            var soft: f32 = 0;
            var part: f32 = 0.5;
            var k: f32 = 4;

            for (0..5) |i| {
                soft += part * value(fx * k, fy * k, @intFromFloat(k), 71 + @as(u32, @intCast(i)));
                part *= 0.5;
                k *= 2;
            }

            out[(y * noise_size + x) * 4 ..][0..4].* = .{ byteOf((h - 0.28) * 1.75), byteOf((soft / 0.97 - 0.5) * 1.7 + 0.5), byteOf(0.5 + dx * 2.6), byteOf(0.5 + dy * 2.6) };
        }
    }
}

fn byteOf(v: f32) u8 {
    return @intFromFloat(math.clamp01(v) * 255);
}

fn ease(a: f32, b: f32, v: f32) f32 {
    const k = math.clamp01((v - a) / (b - a));

    return k * k * (3 - 2 * k);
}

fn wave(x: f32, seed: f32) f32 {
    const i = @floor(x);
    const f = x - i;
    const k = f * f * (3 - 2 * f);
    const n: u32 = @bitCast(@as(i32, @intFromFloat(i)) *% 7919 +% @as(i32, @intFromFloat(seed * 9973)));

    return std.math.lerp(hash(n), hash(n +% 7919), k) * 2 - 1;
}

fn gust(at: Vec3) Vec3 {
    const calm = wind.length() < 1.2;
    const x = if (calm) 2.3 else wind.x;
    const z = if (calm) 1.2 else wind.z;
    const high = 1 + math.clamp01((at.y - shared.terrain.height(at.x, at.z)) / 90) * 0.8;

    return .{ .x = x * high + 1.1 * @sin(at.z * 0.023 + at.y * 0.031 + clock * 0.4) + 1.2 * @sin(at.y * 0.083 + at.z * 0.071 + 0.6), .y = 0.35 + 0.7 * @sin(at.x * 0.027 + at.z * 0.019 + 1.7) + 0.5 * @sin(at.x * 0.09 + at.z * 0.077), .z = z * high + 1.1 * @sin(at.x * 0.021 - at.y * 0.027 + clock * 0.5) + 1.2 * @sin(at.x * 0.079 - at.y * 0.093 + 2.1) };
}

pub fn feed(id: usize, kind: Kind, at: Vec3, vel: Vec3, strength: f32, wide: f32, size: f32) void {
    if (id >= trail_count) return;

    const t = &trails[id];
    const style = styleOf(kind);

    if (clock - t.fed > 0.2 or t.len == 0 or t.kind != kind) t.broken = true;

    t.kind = kind;
    t.fed = clock;
    t.head = at;
    t.way = vel.normalize();
    t.strength = strength;
    t.wide = wide;
    t.size = size;
    t.open = true;
    t.capped = id >= trail_count - capped_count;

    const pace = vel.length();

    if (t.broken) {
        t.seed = @mod(clock * 0.37 + @as(f32, @floatFromInt(id)) * 0.61803, 1);
        t.run = 0;
        t.broken = false;
        push(t, style, at, vel, clock, strength, wide, 0, false);

        return;
    }

    const last = t.points[(t.next + point_count - 1) % point_count];
    const gap = at.sub(last.at);
    const d = gap.length();
    const space = @max(style.gap * (0.4 + 0.6 * ease(0, 60, t.run)), pace * style.life / (point_count - 14));

    if (d < space) return;

    const n: usize = @min(12, @as(usize, @intFromFloat(d / space)));

    for (1..n + 1) |i| {
        const k = @as(f32, @floatFromInt(i)) * space / d;

        push(t, style, last.at.add(gap.scale(k)), vel, last.born + (clock - last.born) * k, last.strength + (strength - last.strength) * k, last.wide + (wide - last.wide) * k, space, true);
    }
}

fn push(t: *Trail, style: Style, at: Vec3, vel: Vec3, born: f32, strength: f32, wide: f32, went: f32, joined: bool) void {
    const along = vel.normalize();
    const side = (if (@abs(along.y) < 0.95) along.cross(math.up) else along.cross(.{ .x = 1 })).normalize();
    const up = side.cross(along);

    t.run += went;

    const turn = t.run / style.turn * std.math.tau;
    const lazy = t.run / (style.turn * 0.8);
    const a = 0.45 * style.twist * @cos(turn) + style.wander * wave(lazy, t.seed);
    const b = 0.45 * style.twist * @sin(turn) + style.wander * wave(lazy + 31.7, t.seed + 0.37);
    const land = shared.terrain.height(at.x, at.z);

    t.points[t.next % point_count] = .{
        .at = at,
        .push = side.scale(a).add(up.scale(b)).add(along.scale(-@min(9, vel.length() * 0.03))),
        .blow = gust(at),
        .born = born,
        .strength = strength,
        .wide = wide,
        .run = t.run,
        .floor = @max(land, shared.terrain.waterSurface(at.x, at.z) orelse land),
        .slow = wave(t.run / (style.turn * 0.85), t.seed + 0.19),
        .quick = wave(t.run / (style.turn * 0.23), t.seed + 0.71),
        .rag = .{ wave(t.run / (style.gap * 1.6 + 1.6 * style.to), t.seed + 0.29), wave(t.run / (style.gap * 1.6 + 1.6 * style.to), t.seed + 0.71) },
        .joined = joined,
    };
    t.next = (t.next + 1) % (point_count * 4096);
    t.len = @min(t.len + 1, point_count);
}

pub fn cut(id: usize) void {
    if (id >= trail_count) return;

    finish(&trails[id]);
    trails[id].broken = true;
}

fn finish(t: *Trail) void {
    if (!t.open) return;

    t.open = false;

    if (t.broken or t.len == 0) return;

    const last = t.points[(t.next + point_count - 1) % point_count];
    const gap = t.head.sub(last.at);

    if (gap.length() > 0.3) push(t, styleOf(t.kind), t.head, gap, clock, t.strength, t.wide, gap.length(), true);
}

pub fn bend(id: usize, end: f32, span: f32, shift: Vec3) void {
    bent = .{ .id = id, .end = end, .span = @max(span, 0.01), .shift = shift };
}

pub fn fed(id: usize) f32 {
    return trails[id].fed;
}

pub fn stamp() f32 {
    return clock;
}

pub fn rewind(end: f32, back: f32) void {
    lag = @max(1e-4, clock - end + back);
}

pub fn headAt(id: usize, at: Vec3) void {
    if (id < trail_count) trails[id].head = at;
}

pub fn step(dt: f32) void {
    clock += dt;

    for (&trails) |*t| {
        if (t.open and clock - t.fed > 0.06) finish(t);

        const life = styleOf(t.kind).life;

        while (t.len > 0 and clock - t.points[(t.next + point_count - t.len) % point_count].born > life) t.len -= 1;
    }
}

fn place(p: Point, age: f32) Vec3 {
    const slow = @exp(-1.1 * age);
    const push_k = (1 - slow) / 1.1;
    const blow_k = age - (1 - @exp(-0.8 * age)) / 0.8;

    return p.at.add(p.push.scale(push_k)).add(p.blow.scale(blow_k * 0.8));
}

fn nodeOf(t: *const Trail, s: Style, p: Point) Node {
    const age = @max(0, clock - lag - p.born);
    const k = age / s.life;
    const slow = p.slow;
    const quick = p.quick;
    const grown = 0.05 * (1 - @exp(-age * 5)) + (0.72 * @sqrt(math.clamp01(k)) + 0.5 * math.clamp01(k)) * math.clamp01(0.25 + age * 1.6);
    const lump = 1 + (0.24 * slow + 0.15 * quick) * math.clamp01(age * 3);
    const size = t.size * p.wide;
    const thin = (1 - 0.9 * ease(0.42, 1, k * (1 + 0.32 * slow + 0.14 * quick))) * (1 - 0.3 * math.clamp01(age * 0.8) * math.clamp01(0.4 - 0.6 * slow - 0.5 * quick)) * (1 - ease(0.8, 1, k));
    const shut: f32 = if (t.capped) 1 else if (t.open) 0 else math.clamp01((clock - lag - t.fed) * 3);

    const r = (s.from + (s.to - s.from) * grown + 0.9 * @sqrt(age) * s.from) * size * lump * (0.28 + 0.72 * ease(0, 0.045, age));

    return .{
        .at = place(p, age),
        .r = r,
        .alpha = s.alpha * p.strength * ease(0, 0.8 + 0.9 * r, p.run) * std.math.lerp(1, ease(0, 0.6 + 4.5 * r, t.points[(t.next + point_count - 1) % point_count].run + 0.1 - p.run), shut) * thin * math.clamp01(age * 60),
        .age = age,
        .run = p.run,
        .floor = p.floor,
        .rag = p.rag,
    };
}

const Distant = struct { from: Vec3, to: Vec3, sag: f32, head: f32, age: f32, life: f32, seed: f32 };

var distant: [4]Distant = undefined;
var distant_count: usize = 0;

pub fn stretch(from: Vec3, to: Vec3, sag: f32, head: f32, age: f32, life: f32, seed: f32) void {
    if (distant_count == distant.len) return;

    distant[distant_count] = .{ .from = from, .to = to, .sag = sag, .head = head, .age = age, .life = life, .seed = seed };
    distant_count += 1;
}

fn skyline(f: Distant, eye: Vec3) void {
    const t = Trail{ .kind = .jet, .seed = @mod(f.seed * 0.37, 1) };
    const s = styleOf(.jet);
    const long = f.from.distance(f.to);
    const steps = 44;
    const way = f.to.sub(f.from).normalize();
    const span = @min(1, f.head);
    var shown = false;

    if (!gfx.sphereVisible(f.from.lerp(f.to, 0.5), long * 0.5 + 60)) return;

    for (0..steps + 1) |i| {
        const own = span * @as(f32, @floatFromInt(i)) / steps;
        const age = f.age * (f.head - own);
        const loose = 1 + 0.12 * age;
        const run = own * long;
        const at = f.from.lerp(f.to, own).add(.{ .x = wave(run / 95, t.seed) * 2.2 * loose, .y = wave(run / 80 + 9, t.seed + 0.3) * 1.6 * loose - f.sag * own * own, .z = wave(run / 110 + 21, t.seed + 0.6) * 2.2 * loose });
        const end = ease(0, 40, run) * ease(0, 30, (span - own) * long);

        edge(&t, s, .{ .at = at, .r = 3 + 0.2 * age, .alpha = 0.72 * end * (1 - ease(f.life * 0.5, f.life * 0.98, age)), .age = s.life * math.clamp01(0.12 + 0.8 * age / f.life), .run = run, .floor = -1000 }, way.cross(eye.sub(at)).normalize(), eye, false, !shown);
        shown = true;
    }

    seal();
}

pub fn collect(eye: Vec3, own: usize) void {
    pairs = 0;
    flames = 0;

    if (!ready) return;

    for (distant[0..distant_count]) |f| skyline(f, eye);

    distant_count = 0;

    var order: [trail_count]u8 = undefined;
    var far: [trail_count]f32 = undefined;
    var n: usize = 0;

    for (&trails, 0..) |*t, i| {
        if (t.len < 2) continue;

        var least: f32 = 1e9;
        var k: u32 = 0;

        while (k < t.len) : (k += 8) least = @min(least, t.points[(t.next + point_count - 1 - k) % point_count].at.distance(eye));

        var at = n;

        while (at > 0 and far[at - 1] < least) : (at -= 1) {
            far[at] = far[at - 1];
            order[at] = order[at - 1];
        }

        far[at] = least;
        order[at] = @intCast(i);
        n += 1;
    }

    for (order[0..n]) |i| weave(&trails[i], i, eye, i == own);
}

fn weave(t: *const Trail, id: usize, eye: Vec3, own: bool) void {
    const s = styleOf(t.kind);
    var nodes: [point_count + 1]Node = undefined;
    var n: usize = 0;
    var i: u32 = t.len;

    while (i > 0) : (i -= 1) {
        const slot = (t.next + point_count - i) % point_count;
        var p = t.points[slot];

        if (lean and slot % 2 == 1 and n > 0 and i > 2 and clock - p.born > 0.9) continue;

        if (lag > 0 and id == bent.id) p.at = p.at.add(bent.shift.scale(ease(0, bent.span, p.born - bent.end + bent.span)));

        if (p.born > clock - lag) {
            if (i == t.len) return;

            const was = t.points[(t.next + point_count - i - 1) % point_count];
            const f = (clock - lag - was.born) / @max(1e-4, p.born - was.born);

            nodes[n] = nodeOf(t, s, .{ .at = was.at.lerp(p.at, f), .push = was.push, .blow = was.blow, .born = clock - lag, .strength = was.strength, .wide = was.wide, .run = was.run + (p.run - was.run) * f, .floor = was.floor, .slow = was.slow, .quick = was.quick, .rag = was.rag });
            n += 1;

            break;
        }

        nodes[n] = nodeOf(t, s, p);
        nodes[n].slot = slot;
        n += 1;
    }

    if (t.open and lag == 0 and clock - t.fed < 0.05) {
        while (n > 1 and nodes[n - 1].age < 0.05 and nodes[n - 1].at.sub(t.head).dot(t.way) > -0.02) n -= 1;

        const newest = t.points[(t.next + point_count - 1) % point_count];
        const end = nodes[n - 1];
        const gap = t.head.sub(end.at);

        if (gap.length() > 0.05) {
            nodes[n] = nodeOf(t, s, .{ .at = t.head, .born = clock, .strength = t.strength, .wide = t.wide, .run = end.run + gap.length(), .floor = end.floor, .slow = newest.slow, .quick = newest.quick, .rag = newest.rag });
            n += 1;
        } else nodes[n - 1].alpha = 0;
    }

    if (n < 2) return;

    if (film and id == bent.id) {
        const tip = nodes[n - 1].run;

        for (nodes[n -| 3..n]) |*node| {
            const taper = ease(0, @max(s.gap, node.r * 2), tip - node.run);

            node.alpha *= taper;
            node.r *= 0.35 + 0.65 * taper;
        }
    }

    relax(nodes[0..n]);

    const back = nodes[0].at.distance(eye) < nodes[n - 1].at.distance(eye);
    var shown = false;
    var side: Vec3 = .{};
    var last: Vec3 = .{};
    var went: Vec3 = .{};
    var missed: u32 = 0;

    for (0..n - 1) |k| {
        const at = if (back) n - 1 - k else k;
        const to = if (back) at - 1 else at + 1;
        const a = nodes[at];
        const b = nodes[to];
        const mid = a.at.lerp(b.at, 0.5);
        const span = a.at.distance(b.at);

        if (!gfx.sphereVisible(mid, span * 0.5 + @max(a.r, b.r) * 1.4)) {
            if (shown) seal();

            shown = false;

            continue;
        }

        const before = near(a.at, (if (back) nodes[@min(n - 1, at + 1)] else nodes[if (at > 0) at - 1 else 0]).at, span);
        const after = near(b.at, (if (back) nodes[if (to > 0) to - 1 else 0] else nodes[@min(n - 1, to + 1)]).at, span);
        const d = @max(1, mid.distance(eye) - span * 0.5);
        const sight = eye.sub(mid).normalize();
        const run = b.at.sub(a.at);
        const spread = ease(0.45, 1.3, run.sub(sight.scale(run.dot(sight))).length() / @max(a.r, b.r));
        const steps: u32 = @intFromFloat(std.math.clamp(@ceil(span / d * fineness), 1, @as(f32, step_most)));

        if (!shown) {
            const lead = b.at.sub(a.at);

            side = lead.cross(eye.sub(a.at)).normalize();
            last = a.at;
            went = .{};

            const looked = eye.sub(a.at).normalize();
            const tilt = lead.normalize().cross(looked).length();

            if (tilt > 0.16 or spread > 0) {
                var first = a;

                first.alpha *= @max(ease(0.16, 0.42, tilt), spread);
                edge(t, s, first, side, eye, own, true);
                shown = true;
            }
        }

        for (1..steps + 1) |j| {
            const f = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(steps));
            const here = curve(before, a.at, b.at, after, f);
            const ahead = curveWay(before, a.at, b.at, after, f);
            var across = ahead.cross(eye.sub(here));

            const slant = across.length() / @max(1e-4, ahead.length() * eye.sub(here).length());

            if (slant < 1e-4) across = side;

            across = across.normalize();

            if (across.dot(side) < 0) across = across.neg();

            const wide = std.math.lerp(a.r, b.r, f);
            const flat = @max(ease(0.16, 0.42, slant), spread);

            if (j == steps) bulb(s, b, b.slot, t.seed, eye, own, (1 - ease(0.2, 0.5, slant)) * (1 - spread));

            if (flat <= 0) {
                if (shown) seal();

                shown = false;

                continue;
            }

            if (!shown) {
                shown = true;
                last = here;
                went = .{};
                side = across;
                edge(t, s, .{ .at = here, .r = wide, .alpha = 0, .age = std.math.lerp(a.age, b.age, f), .run = std.math.lerp(a.run, b.run, f), .floor = b.floor }, side, eye, own, true);

                continue;
            }

            const moved = here.sub(last);
            const drawn_step = moved.sub(sight.scale(moved.dot(sight)));
            const back_step = drawn_step.dot(went) < 0.25 * drawn_step.length() * went.length();

            if ((k + 2 < n or j < steps) and (drawn_step.length() < wide * @max(merge, 0.8 * (1 - ease(0.2, 0.75, slant))) or (back_step and missed < 5))) {
                missed += 1;

                continue;
            }

            missed = 0;
            went = drawn_step;
            last = here;

            var level = drawn_step.cross(eye.sub(here)).normalize();

            if (level.dot(side) < 0) level = level.neg();

            side = side.lerp(level, std.math.clamp(slant * 2.4, 0.12, 0.6)).normalize();
            edge(t, s, .{ .at = here, .r = wide, .alpha = std.math.lerp(a.alpha, b.alpha, f) * flat, .age = std.math.lerp(a.age, b.age, f), .run = std.math.lerp(a.run, b.run, f), .floor = std.math.lerp(a.floor, b.floor, f), .rag = .{ std.math.lerp(a.rag[0], b.rag[0], f), std.math.lerp(a.rag[1], b.rag[1], f) } }, side, eye, own, false);
        }
    }

    if (shown) seal();
}

fn relax(nodes: []Node) void {
    for (0..relax_passes) |_| {
        var was = nodes[0].at;

        for (1..nodes.len - 1) |i| {
            const here = nodes[i].at;
            const gap = was.distance(nodes[i + 1].at) * 0.5;
            const pull = 0.62 * ease(0.35, 1.3, nodes[i].r / @max(gap, 0.01));

            nodes[i].at = here.lerp(was.lerp(nodes[i + 1].at, 0.5), pull);
            was = here;
        }
    }
}

fn near(from: Vec3, to: Vec3, span: f32) Vec3 {
    const away = to.sub(from);

    return from.add(away.scale(@min(1, 1.5 * span / @max(away.length(), 1e-4))));
}

fn curve(a: Vec3, b: Vec3, c: Vec3, d: Vec3, f: f32) Vec3 {
    const f2 = f * f;
    const f3 = f2 * f;

    return a.scale(-0.5 * f3 + f2 - 0.5 * f).add(b.scale(1.5 * f3 - 2.5 * f2 + 1)).add(c.scale(-1.5 * f3 + 2 * f2 + 0.5 * f)).add(d.scale(0.5 * f3 - 0.5 * f2));
}

fn curveWay(a: Vec3, b: Vec3, c: Vec3, d: Vec3, f: f32) Vec3 {
    const f2 = f * f;

    return a.scale(-1.5 * f2 + 2 * f - 0.5).add(b.scale(4.5 * f2 - 5 * f)).add(c.scale(-4.5 * f2 + 4 * f + 0.5)).add(d.scale(1.5 * f2 - f));
}

fn seal() void {
    if (pairs == 0 or pairs > pair_most) return;

    const a = corners[(pairs - 1) * 2];
    const b = corners[(pairs - 1) * 2 + 1];
    var c = a;

    for (0..3) |i| c.at[i] = (a.at[i] + b.at[i]) * 0.5;

    c.tint[3] = 0;
    corners[pairs * 2] = c;
    corners[pairs * 2 + 1] = c;
    pairs += 1;
}

fn bulb(s: Style, n: Node, id: usize, seed: f32, eye: Vec3, own: bool, much: f32) void {
    if (much <= 0.02 or n.alpha <= 0.01) return;
    if (lean and id % 2 == 1 and n.age < 0.9) return;

    const d = n.at.distance(eye);
    const k = math.clamp01(n.age / s.life);
    const tone = math.clamp01(k * 1.8);
    var clear = ease(1, 7 + n.r * 2.6, d - n.r * 0.7);

    if (own and !film) clear *= 0.3 + 0.7 * ease(10, 55, d);

    const hot = @exp(-n.age / (s.glow * (1.7 - 0.7 * night)));

    smoke_fx.put(n.at, n.r * (if (lean) @as(f32, 1.45) else 1.35), .{}, @mod(n.run * 1.7 + seed * 9, std.math.tau), .{ s.tint[0] + (s.late[0] - s.tint[0]) * tone, s.tint[1] + (s.late[1] - s.tint[1]) * tone, s.tint[2] + (s.late[2] - s.tint[2]) * tone, n.alpha * clear * much * (if (lean) @as(f32, 0.82) else 0.62) * (1 - 0.48 * k) }, @fromBackingInt(@as(u8, @intCast((if (lean) id / 2 else id) % 4))), 0, 0.6, 0.35 * hot);
}

var middle: Vec3 = .{};

fn edge(t: *const Trail, s: Style, n: Node, side: Vec3, eye: Vec3, own: bool, first: bool) void {
    if (pairs + 4 > pair_most) return;

    const rel = n.at.sub(eye);
    const d = rel.length();
    const least = d * 0.0009;
    const r = @max(n.r * width, least);
    const k = math.clamp01(n.age / s.life);
    const tone = math.clamp01(k * 1.8);
    var clear = ease(0.5, 5 + n.r * 2.4, d - n.r * 0.7) * smoke_fx.parted(n.at, n.r);

    if (own and !film) clear *= 0.3 + 0.7 * ease(10, 55, d);

    const inside = ease(0.7, 3.6, d / @max(0.1, r));
    const alpha = n.alpha * @min(1, n.r * width / @max(0.0001, least)) * clear * inside;
    const hot = @exp(-n.age / (s.glow * (1.7 - 0.7 * night))) * 0.95;
    const old = ease(0.02, 0.85, k);
    const soft = n.r * 0.9;
    const tint = [4]u8{ byteOf(s.tint[0] + (s.late[0] - s.tint[0]) * tone), byteOf(s.tint[1] + (s.late[1] - s.tint[1]) * tone), byteOf(s.tint[2] + (s.late[2] - s.tint[2]) * tone), byteOf(alpha) };

    var two: [2]Corner = undefined;

    const ragged = 0.2 * math.clamp01(n.age * 1.2);

    const moved = rel.sub(middle);

    middle = rel;

    for (&two, [_]f32{ -1, 1 }, 0..) |*c, hand, h| {
        const wide = r * (1 + ragged * n.rag[h]);
        var out = rel.add(side.scale(hand * wide));

        if (!first and pairs > 0) {
            const was = corners[(pairs - 1) * 2 + h].at;
            const held = Vec3{ .x = was[0], .y = was[1], .z = was[2] };

            if (out.sub(held).dot(moved) < 0) out = held;
        }

        const high = out.y + eye.y - n.floor;

        c.* = .{
            .at = .{ out.x, out.y, out.z, hand },
            .run = .{ n.run, wide, old, t.seed },
            .side = .{ side.x, side.y, side.z, 0.085 / s.to },
            .tint = tint,
            .extra = .{ byteOf(hot), byteOf(ease(-0.35 * soft, 0.5 * soft, high)), 0, 0 },
        };
    }

    if (first) {
        var c = two[0];

        for (0..3) |i| c.at[i] = (two[0].at[i] + two[1].at[i]) * 0.5;

        c.tint[3] = 0;
        corners[pairs * 2] = c;
        corners[pairs * 2 + 1] = c;
        pairs += 1;
    }

    corners[pairs * 2] = two[0];
    corners[pairs * 2 + 1] = two[1];
    pairs += 1;
}

pub fn flame(kind: Kind, at: Vec3, back: Vec3, eye: Vec3, size: f32, power: f32, age: f32, seed: f32, diameter: f32, rear: f32) void {
    if (!ready or flames == flame_most) return;

    const s = styleOf(kind).flame;
    const boost = 1 - ease(s.boost * 0.75, s.boost, age);
    const kick = 1 + 0.35 * (1 - ease(0.03, 0.22, age));
    const shake = 1 + 0.07 * @sin(clock * 83 + seed * 5) + 0.05 * @sin(clock * 131 + seed * 3);
    const rel = at.sub(eye);
    const d = rel.length();
    const roof = kind == .car or kind == .bike or kind == .shell;
    const visible = if (roof) ease(1.4, 6, d) else 1;
    if (visible <= 0.01) return;

    const raw = size * power * (s.cruise + (s.long - s.cruise) * boost) * kick * shake;
    const long = if (roof) @min(raw, (d - 1.4) * 0.58) else raw;
    const half = size * (0.55 + 0.45 * power) * (s.thin + (s.half - s.thin) * boost) * (0.94 + 0.06 * shake) * kick * 1.25 * visible;

    if (d > 9000 or !gfx.sphereVisible(at.add(back.scale(long * 0.5)), long * 0.6 + half)) return;

    var side = back.cross(rel);

    if (side.length() < 1e-4) side = back.cross(math.up);

    const span = @max(half, d * 0.0011);
    const radius = std.math.lerp(span, @min(span, diameter), rear);

    side = side.normalize().scale(radius);

    const end = back.scale(@max(long, d * 0.003));

    for (0..4) |i| {
        const along: f32 = if (i >= 2) 1 else 0;
        const across: f32 = if (i % 2 == 0) -1 else 1;
        const p = rel.add(end.scale(along)).add(side.scale(across));

        tongues[flames * 4 + i] = .{ .at = .{ p.x, p.y, p.z, across }, .cfg = .{ along, @mod(clock, 64) + seed * 0.13, seed * 0.317, 0 }, .more = .{ long / half, s.beads * 0.55, power * visible * (0.45 + 0.55 * boost), @min(0.9, s.mouth * size * 1.35 / @min(radius, half)) } };
    }

    flames += 1;
}

pub fn drawn() usize {
    return pairs + flames;
}

pub const View = struct { project: [16]f32, sun: Vec3, light: [3]f32, size: [2]f32, far: f32, clouds: bool };

pub fn draw(v: View) void {
    if (!ready or pairs == 0) return;

    const p = pairFor(v);

    gl.use(p.smoke);
    gl.setMatrix(p.locs[0], &v.project);
    gl.set4(p.locs[1], &.{.{ v.sun.x, v.sun.y, v.sun.z, 0 }});
    gl.set4(p.locs[2], &.{.{ v.light[0], v.light[1], v.light[2], 0 }});
    gl.set4(p.locs[3], &.{.{ 1 / v.size[0], 1 / v.size[1], v.far, 0 }});
    gl.bind(0, gl.flat, noise);
    gl.refill(ribbon_bytes, std.mem.sliceAsBytes(corners[0 .. pairs * 2]));
    gl.array(ribbon);
    gl.drawElements(0, @intCast((pairs - 1) * 6), false);
}

pub fn burn(v: View) void {
    if (!ready or flames == 0) return;

    const p = pairFor(v);

    gl.use(p.fire);
    gl.setMatrix(p.fire_locs[0], &v.project);
    gl.set4(p.fire_locs[1], &.{.{ 1 / v.size[0], 1 / v.size[1], v.far, 0 }});
    gl.bind(0, gl.flat, noise);
    gl.refill(torch_bytes, std.mem.sliceAsBytes(tongues[0 .. flames * 4]));
    gl.array(torch);
    gl.drawElements(0, @intCast(flames * 6), false);
}
