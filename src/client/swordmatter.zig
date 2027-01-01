const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const gl = @import("skygl.zig");
const gfx = @import("gfx.zig");

const math = shared.math;
const Vec3 = math.Vec3;

pub const Rgb = [3]f32;

const lean = assets.mobile;
const flame_cap = if (lean) 96 else 260;
const crystal_cap = if (lean) 72 else 170;
const sides = 5;
const fire_quads = flame_cap + 128;
const ice_quads = crystal_cap * sides * 2;

pub const Flame = struct {
    at: Vec3 = .{},
    vel: Vec3 = .{},
    lean: Vec3 = .{},
    size: f32 = 0.2,
    grow: f32 = 1.5,
    age: f32 = 0,
    life: f32 = 0,
    kind: u2 = 0,
    flip: bool = false,
    tint: Rgb = .{ 0.96, 0.24, 0.02 },
    hot: Rgb = .{ 1, 0.68, 0.30 },
    dark: Rgb = .{ 0.10, 0.045, 0.03 },
    alpha: f32 = 1,
    held: bool = false,
};

pub const Crystal = struct {
    at: Vec3 = .{},
    way: Vec3 = .{ .y = 1 },
    long: f32 = 0.3,
    wide: f32 = 0.05,
    seed: f32 = 0,
    age: f32 = 0,
    rise: f32 = 0.06,
    life: f32 = 0,
    tint: Rgb = .{ 0.42, 0.78, 1 },
    held: bool = false,
    burst: bool = true,
};

pub const Broken = struct { at: Vec3, way: Vec3, long: f32, tint: Rgb };

const Fire = extern struct { at: [3]f32, spot: [4]u8, frame: f32, tint: [4]u8, hot: [4]u8, dark: [4]u8 };
const Ice = extern struct { at: [3]f32, normal: [4]i8, face: [4]u8, tint: [4]u8 };

var flames: [flame_cap]Flame = @splat(.{});
var crystals: [crystal_cap]Crystal = @splat(.{});
var next_flame: usize = 0;
var next_crystal: usize = 0;
var fire: [fire_quads * 4]Fire = undefined;
var ice: [ice_quads * 4]Ice = undefined;
var burning: usize = 0;
var frozen: usize = 0;
var fire_program: gl.Id = 0;
var ice_program: gl.Id = 0;
var fire_project: c_int = -1;
var ice_project: c_int = -1;
var ice_sun: c_int = -1;
var picture: gl.Id = 0;
var fire_array: gl.Id = 0;
var ice_array: gl.Id = 0;
var fire_stream: gl.Id = 0;
var ice_stream: gl.Id = 0;
var order: gl.Id = 0;

pub fn reset() void {
    flames = @splat(.{});
    crystals = @splat(.{});
    burning = 0;
    frozen = 0;
}

pub fn flame(f: Flame) void {
    flames[next_flame] = f;
    next_flame = (next_flame + 1) % flame_cap;
}

pub fn crystal(c: Crystal) void {
    crystals[next_crystal] = c;
    next_crystal = (next_crystal + 1) % crystal_cap;
}

pub fn update(dt: f32, out: []Broken) usize {
    var n: usize = 0;

    for (&flames) |*f| {
        if (f.age >= f.life) continue;

        f.age += dt;
        f.at = f.at.add(f.vel.scale(dt));
        f.vel = f.vel.scale(@exp(-2.6 * dt));
    }

    for (&crystals) |*c| {
        if (c.age >= c.life) continue;

        c.age += dt;

        if (c.age >= c.life and c.burst and n < out.len) {
            out[n] = .{ .at = c.at, .way = c.way, .long = c.long, .tint = c.tint };
            n += 1;
        }
    }

    return n;
}

fn byte(v: f32) u8 {
    return @intFromFloat(math.clamp01(v) * 255);
}

fn colour(c: Rgb, a: f32) [4]u8 {
    return .{ byte(c[0]), byte(c[1]), byte(c[2]), byte(a) };
}

fn chance(seed: f32, n: f32) f32 {
    const v = @sin(seed * 12.9898 + n * 78.233) * 43758.547;

    return v - @floor(v);
}

fn rel(p: Vec3, eye: Vec3) [3]f32 {
    return .{ p.x - eye.x, p.y - eye.y, p.z - eye.z };
}

pub fn busy() bool {
    return burning + frozen > 0;
}

pub fn prepare(eye: Vec3, up: Vec3) bool {
    burning = 0;
    frozen = 0;

    if (fire_program == 0 or ice_program == 0) return false;

    for (flames) |f| show(f, eye, up);
    for (crystals) |c| if (c.age < c.life and c.age >= 0) grow(c, eye);

    return burning + frozen > 0;
}

pub fn show(f: Flame, eye: Vec3, up: Vec3) void {
    if (burning + 4 > fire.len) return;
    if (f.age >= f.life or f.age < 0) return;
    if (!f.held and !gfx.sphereVisible(f.at, f.size * 3)) return;

    const k = f.age / f.life;
    const size = f.size * 1.7 * (1 + (f.grow - 1) * k);
    const view = eye.sub(f.at);
    const far = view.length();

    if (far < 0.12) return;

    const near = f.at.add(view.scale(@min(0.04, far * 0.3) / far));
    var tall = up.lerp(.{ .y = 1 }, 0.75).add(f.lean);
    const n = view.scale(1 / far);

    tall = tall.sub(n.scale(tall.dot(n)));

    if (tall.length() < 0.05) return;

    tall = tall.normalize();

    const side = tall.cross(n).scale(if (f.flip) -size * 0.72 else size * 0.72);
    const root = near.sub(tall.scale(size * 0.56));
    const top = root.add(tall.scale(size * 2));
    const frame = @as(f32, @floatFromInt(f.kind)) * 16 + @min(14.98, k * 15);
    const fade = f.alpha * math.clamp01((far - 0.12) * 3);
    const spots = [4][2]f32{ .{ 0, 0 }, .{ 1, 0 }, .{ 1, 1 }, .{ 0, 1 } };
    const points = [4]Vec3{ top.sub(side), top.add(side), root.add(side), root.sub(side) };

    for (points, spots, fire[burning..][0..4]) |p, uv, *v| {
        v.* = .{ .at = rel(p, eye), .spot = .{ byte(uv[0]), byte(uv[1]), if (f.held) 255 else 0, 0 }, .frame = frame, .tint = colour(f.tint, fade), .hot = colour(f.hot, 1), .dark = colour(f.dark, 1) };
    }

    burning += 4;
}

pub fn grow(c: Crystal, eye: Vec3) void {
    if (!c.held and !gfx.sphereVisible(c.at, c.long)) return;

    const t = math.clamp01(c.age / @max(0.001, c.rise));
    const up = 1 - (1 - t) * (1 - t) * (1 - t);
    const long = c.long * up;
    const wide = c.wide * (0.4 + 0.6 * up);

    if (long < 0.004) return;

    const x = c.way.cross(if (@abs(c.way.y) > 0.9) Vec3{ .x = 1 } else Vec3{ .y = 1 }).normalize();
    const z = c.way.cross(x);
    const bend = x.scale((chance(c.seed, 41) - 0.5) * wide * 1.5).add(z.scale((chance(c.seed, 43) - 0.5) * wide * 1.5));
    const tip = c.at.add(c.way.scale(long)).add(bend);
    var low: [sides]Vec3 = undefined;
    var high: [sides]Vec3 = undefined;

    for (0..sides) |i| {
        const n: f32 = @floatFromInt(i);
        const turn = (n + 0.55 * chance(c.seed, n)) * std.math.tau / sides + c.seed;
        const out = x.scale(@cos(turn)).add(z.scale(@sin(turn))).scale(wide * (0.72 + 0.5 * chance(c.seed, n + 9)));

        low[i] = c.at.add(out);
        high[i] = c.at.add(out.scale(0.80)).add(bend.scale(0.5)).add(c.way.scale(long * (0.46 + 0.30 * chance(c.seed, n + 17))));
    }

    for (0..sides) |i| {
        const j = (i + 1) % sides;

        face(.{ low[i], low[j], high[j], high[i] }, .{ 0, 0.6 }, c, eye);
        face(.{ high[i], high[j], tip, tip }, .{ 0.6, 1 }, c, eye);
    }
}

fn face(p: [4]Vec3, rise: [2]f32, c: Crystal, eye: Vec3) void {
    if (frozen + 4 > ice.len) return;

    var n = p[1].sub(p[0]).cross(p[2].sub(p[0]));

    if (n.dot(p[0].sub(c.at.add(c.way.scale(0.4 * c.long)))) < 0) n = n.neg();
    if (n.dot(eye.sub(p[0])) <= 0 or n.length() < 1e-9) return;

    n = n.normalize();

    const normal = [4]i8{ @intFromFloat(n.x * 127), @intFromFloat(n.y * 127), @intFromFloat(n.z * 127), 0 };
    const uv = [4][2]f32{ .{ 0, rise[0] }, .{ 1, rise[0] }, .{ if (rise[1] == 1) 0.5 else 1, rise[1] }, .{ if (rise[1] == 1) 0.5 else 0, rise[1] } };

    for (p, uv, ice[frozen..][0..4]) |at, w, *v| {
        v.* = .{ .at = rel(at, eye), .normal = normal, .face = .{ byte(w[0]), byte(w[1]), byte(c.seed - @floor(c.seed)), if (c.held) 255 else 0 }, .tint = colour(c.tint, 1) };
    }

    frozen += 4;
}

pub fn drawIce(project: *const [16]f32, sun: Vec3, night: f32) void {
    if (frozen == 0) return;

    gl.enable(gl.blending, true);
    gl.blendMode(1, 0x0303);
    gl.depthWrites(true);
    gl.use(ice_program);
    gl.setMatrix(ice_project, project);
    gl.set4(ice_sun, &.{.{ sun.x, sun.y, sun.z, night }});
    gl.array(ice_array);
    gl.refill(ice_stream, std.mem.sliceAsBytes(ice[0..frozen]));
    gl.drawElements(0, @intCast(frozen / 4 * 6), false);
    gl.array(0);
    gl.depthWrites(false);
}

pub fn drawFire(project: *const [16]f32) void {
    if (burning == 0) return;

    gl.blendMode(1, 0x0303);
    gl.use(fire_program);
    gl.setMatrix(fire_project, project);
    gl.bind(0, gl.flat, picture);
    gl.array(fire_array);
    gl.refill(fire_stream, std.mem.sliceAsBytes(fire[0..burning]));
    gl.drawElements(0, @intCast(burning / 4 * 6), false);
    gl.array(0);
}

const fire_vs =
    \\layout(location = 0) in highp vec3 at;
    \\layout(location = 1) in vec4 spot;
    \\layout(location = 2) in highp float frame;
    \\layout(location = 3) in vec4 tint;
    \\layout(location = 4) in vec4 hot;
    \\layout(location = 5) in vec4 dark;
    \\uniform highp mat4 project;
    \\out highp vec4 where;
    \\out float turn;
    \\out vec4 mid;
    \\out vec3 top;
    \\out vec3 low;
    \\vec2 cell(float n) {
    \\    return (vec2(mod(n, 8.0), floor(n / 8.0)) * 192.0 + 2.0 + spot.xy * 188.0) / 1536.0;
    \\}
    \\void main() {
    \\    float n = floor(frame);
    \\    where = vec4(cell(n), cell(n + 1.0));
    \\    turn = frame - n;
    \\    mid = tint;
    \\    top = hot.rgb;
    \\    low = dark.rgb;
    \\    gl_Position = project * vec4(at, 1.0);
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * (0.06 * spot.z);
    \\}
    \\
;

const fire_fs =
    \\in highp vec4 where;
    \\in float turn;
    \\in vec4 mid;
    \\in vec3 top;
    \\in vec3 low;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D frames;
    \\void main() {
    \\    vec2 f = mix(texture(frames, where.xy).rg, texture(frames, where.zw).rg, turn);
    \\    float t = f.r;
    \\    vec3 c = mix(vec3(0.60, 0.04, 0.004), vec3(0.90, 0.115, 0.01), smoothstep(0.02, 0.28, t));
    \\    c = mix(c, vec3(1.0, 0.36, 0.03), smoothstep(0.22, 0.48, t));
    \\    c = mix(c, vec3(1.0, 0.66, 0.17), smoothstep(0.44, 0.70, t));
    \\    c = mix(c, vec3(1.0, 0.93, 0.66), smoothstep(0.70, 1.0, t));
    \\    float body = smoothstep(0.02, 0.42, t);
    \\    float soot = f.g * 0.8 * (1.0 - body);
    \\    color = vec4(0.92 * c * body + low * soot, 0.86 * body + soot) * mid.a;
    \\}
    \\
;

const ice_vs =
    \\layout(location = 0) in highp vec3 at;
    \\layout(location = 1) in vec4 normal;
    \\layout(location = 2) in vec4 face;
    \\layout(location = 3) in vec4 tint;
    \\uniform highp mat4 project;
    \\out highp vec3 from;
    \\out vec3 n;
    \\out highp vec3 uv;
    \\out vec3 ink;
    \\void main() {
    \\    from = at;
    \\    n = normal.xyz;
    \\    uv = face.xyz;
    \\    ink = tint.rgb;
    \\    gl_Position = project * vec4(at, 1.0);
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * (0.06 * face.w);
    \\}
    \\
;

const ice_fs =
    \\in highp vec3 from;
    \\in vec3 n;
    \\in highp vec3 uv;
    \\in vec3 ink;
    \\layout(location = 0) out vec4 color;
    \\uniform vec4 sun;
    \\void main() {
    \\    vec3 v = -normalize(from);
    \\    float light = max(0.0, dot(n, sun.xyz));
    \\    float face = dot(n, v);
    \\    float rim = 1.0 - face;
    \\    float gleam = pow(max(0.0, dot(reflect(-v, n), sun.xyz)), 14.0);
    \\    float w = 0.5 * (1.0 - smoothstep(0.6, 1.0, uv.y)) + 0.001;
    \\    float side = w - abs(uv.x - 0.5);
    \\    float line = 1.0 - smoothstep(0.0, 0.03 + 1.6 * fwidth(uv.x), side);
    \\    highp float h = fract(uv.z * 7.13 + floor(uv.y * 1.6) * 0.37);
    \\    float vein = 1.0 - smoothstep(0.0, 0.07, abs(fract(uv.x * (0.7 + h) + uv.y * (1.9 - 2.6 * h) + uv.z * 9.0) - 0.5));
    \\    float frost = 1.0 - smoothstep(0.0, 0.34, uv.y);
    \\    vec3 deep = ink * vec3(0.16, 0.42, 0.64);
    \\    float grain = 0.5 + 0.5 * sin(uv.x * 9.0 + uv.z * 40.0 + 2.2 * sin(uv.y * 11.0 + uv.z * 17.0));
    \\    float lit = mix(0.24 + 0.72 * light + 0.22 * max(0.0, n.y), 0.30 + 0.25 * light, sun.w);
    \\    vec3 c = mix(deep, ink, clamp(lit + 0.25 * uv.y, 0.0, 1.0));
    \\    vec3 pale = vec3(0.62, 0.88, 1.0) * mix(1.0, 0.62, sun.w);
    \\    float haze = grain * (0.16 + 0.30 * frost) + 0.34 * max(0.0, n.y) * (1.0 - 0.6 * sun.w);
    \\    c = mix(c, pale, clamp(haze + 0.22 * frost * (0.5 + 0.5 * light) + 0.45 * rim * rim + 0.16 * vein + 0.50 * line, 0.0, 0.80));
    \\    c += pale * gleam * 0.9;
    \\    float a = clamp(0.30 + 0.10 * grain + 0.30 * rim + 0.34 * line + 0.12 * frost + gleam, 0.0, 0.92);
    \\    color = vec4(c * a, a);
    \\}
    \\
;

pub fn warm() void {
    if (fire_program != 0) return;

    fire_program = gl.program(&.{fire_vs}, &.{fire_fs});
    ice_program = gl.program(&.{ice_vs}, &.{ice_fs});

    if (fire_program == 0 or ice_program == 0) return drop();

    fire_project = gl.locate(fire_program, "project");
    ice_project = gl.locate(ice_program, "project");
    ice_sun = gl.locate(ice_program, "sun");
    gl.use(fire_program);
    gl.set1i(gl.locate(fire_program, "frames"), 0);
    gl.use(0);

    picture = @import("bladesweep.zig").heats(@embedFile("sworddata/flames.png"), false);

    if (picture == 0) return drop();

    const gpa = std.heap.page_allocator;
    const most = @max(fire_quads, ice_quads);
    const list = gpa.alloc(u16, most * 6) catch return drop();

    defer gpa.free(list);

    for (0..most) |i| {
        const at: u16 = @intCast(i * 4);

        list[i * 6 ..][0..6].* = .{ at, at + 1, at + 2, at, at + 2, at + 3 };
    }

    const wide = @sizeOf(Fire);

    fire_array = gl.genArray();
    gl.array(fire_array);
    fire_stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(fire[0..4]));
    gl.attribute(0, 3, 0x1406, false, wide, @offsetOf(Fire, "at"));
    gl.attribute(1, 4, gl.byte, true, wide, @offsetOf(Fire, "spot"));
    gl.attribute(2, 1, 0x1406, false, wide, @offsetOf(Fire, "frame"));
    gl.attribute(3, 4, gl.byte, true, wide, @offsetOf(Fire, "tint"));
    gl.attribute(4, 4, gl.byte, true, wide, @offsetOf(Fire, "hot"));
    gl.attribute(5, 4, gl.byte, true, wide, @offsetOf(Fire, "dark"));
    order = gl.buffer(gl.indices, std.mem.sliceAsBytes(list));

    const step = @sizeOf(Ice);

    ice_array = gl.genArray();
    gl.array(ice_array);
    ice_stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(ice[0..4]));
    gl.attribute(0, 3, 0x1406, false, step, @offsetOf(Ice, "at"));
    gl.attribute(1, 4, 0x1400, true, step, @offsetOf(Ice, "normal"));
    gl.attribute(2, 4, gl.byte, true, step, @offsetOf(Ice, "face"));
    gl.attribute(3, 4, gl.byte, true, step, @offsetOf(Ice, "tint"));
    gl.bindBuffer(gl.indices, order);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
}

pub fn drop() void {
    gl.dropTexture(&picture);
    gl.dropProgram(&fire_program);
    gl.dropProgram(&ice_program);
    gl.dropArray(&fire_array);
    gl.dropArray(&ice_array);
    gl.dropBuffer(&fire_stream);
    gl.dropBuffer(&ice_stream);
    gl.dropBuffer(&order);
    reset();
}
