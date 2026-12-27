const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");

const math = shared.math;
const Vec3 = math.Vec3;

pub const Look = enum { missile, jet_missile, boost, coast, flare, black, damage, tip, debris, shard };

pub const View = struct { eye: Vec3, forward: Vec3, right: Vec3, up: Vec3, sun: Vec3, project: [16]f32, size: [2]f32, far: f32 = 52000, light: [3]f32 = .{ 1, 1, 1 }, clouds: bool = true };

pub const Cell = enum(u8) { puff_a, puff_b, puff_c, puff_d, glow, plume, streak, sheet, jet_envelope, jet_core, jet_nozzle };

pub const trail_count = 160;

pub var own_trail: usize = trail_count;

const point_count = 128;
const puff_count = 1536;
const sprite_count = 6144;
const bins = 256;
const cell_px = 128;
const atlas_w = cell_px * 4;
const atlas_h = cell_px * 3;
const cells = @typeInfo(Cell).@"enum".field_names.len;

const Shape = struct {
    space: f32,
    life: f32,
    from: f32,
    to: f32,
    grow: f32,
    tint: [3]f32,
    late: [3]f32,
    alpha: f32,
    fade: f32,
    shade: f32,
    heat: f32 = 0,
    heat_for: f32 = 0,
    wild: f32 = 0,
    detail: u32 = 8,
    reach: f32 = 14000,
    blow: f32 = 0,
};

pub var wind: Vec3 = .{};

const lean = @import("assets.zig").mobile;
const fine: u32 = if (lean) 4 else 8;
const corners = 8;
const budget: f32 = 2;

fn shape(look: Look) Shape {
    return switch (look) {
        .missile => .{ .space = 42, .life = 7.5, .from = 1.5, .to = 8.5, .grow = 4.2, .tint = .{ 1, 1, 1 }, .late = .{ 0.93, 0.95, 0.98 }, .alpha = 0.92, .fade = 0.42, .shade = 0.5, .wild = 0.32 },
        .jet_missile => .{ .space = 22, .life = 6, .from = 0.73, .to = 10.5, .grow = 3, .tint = .{ 1, 0.97, 0.91 }, .late = .{ 0.85, 0.89, 0.95 }, .alpha = 0.9, .fade = 0.4, .shade = 0.71, .wild = 0.45, .detail = if (lean) 2 else 4, .blow = 1 },
        .boost => .{ .space = 16, .life = 13, .from = 0.7, .to = 7.6, .grow = 4.4, .tint = .{ 0.97, 0.95, 0.92 }, .late = .{ 0.84, 0.86, 0.9 }, .alpha = 0.9, .fade = 0.25, .shade = 0.78, .heat = 0.85, .heat_for = 0.085, .wild = 0.42, .detail = fine, .reach = 6000, .blow = 1 },
        .coast => .{ .space = 12, .life = 4, .from = 0.2, .to = 1.6, .grow = 3, .tint = .{ 0.6, 0.6, 0.61 }, .late = .{ 0.75, 0.76, 0.78 }, .alpha = 0.3, .fade = 0.1, .shade = 0.6, .wild = 0.4, .detail = 4, .reach = 2500, .blow = 1 },
        .flare => .{ .space = 5, .life = 4.6, .from = 0.3, .to = 2.6, .grow = 3, .tint = .{ 0.98, 0.96, 0.93 }, .late = .{ 0.82, 0.83, 0.86 }, .alpha = 0.62, .fade = 0.15, .shade = 0.6, .heat = 0.9, .heat_for = 0.1, .wild = 0.5, .detail = fine, .reach = 4000, .blow = 1 },
        .shard => .{ .space = 4, .life = 2.4, .from = 0.22, .to = 1.5, .grow = 2.4, .tint = .{ 0.3, 0.28, 0.27 }, .late = .{ 0.55, 0.55, 0.57 }, .alpha = 0.6, .fade = 0.1, .shade = 0.7, .heat = 1, .heat_for = 0.09, .wild = 0.3, .detail = 2, .reach = 2500, .blow = 1 },
        .black => .{ .space = 16, .life = 9, .from = 2.8, .to = 15, .grow = 3.4, .tint = .{ 0.13, 0.12, 0.115 }, .late = .{ 0.34, 0.34, 0.35 }, .alpha = 0.94, .fade = 0.4, .shade = 0.8, .heat = 1, .heat_for = 0.42, .wild = 0.8, .detail = 4, .blow = 0.8 },
        .damage => .{ .space = 22, .life = 2.6, .from = 0.9, .to = 5, .grow = 2, .tint = .{ 0.3, 0.3, 0.31 }, .late = .{ 0.55, 0.56, 0.58 }, .alpha = 0.6, .fade = 0.25, .shade = 0.7, .wild = 0.6, .reach = 5000, .blow = 0.6 },
        .tip => .{ .space = 17, .life = 1.7, .from = 0.13, .to = 0.5, .grow = 1.6, .tint = .{ 1, 1, 1 }, .late = .{ 1, 1, 1 }, .alpha = 0.62, .fade = 0.2, .shade = 0, .detail = 1, .reach = 2600 },
        .debris => .{ .space = 12, .life = 3.4, .from = 0.55, .to = 3.6, .grow = 2.4, .tint = .{ 0.2, 0.19, 0.18 }, .late = .{ 0.42, 0.42, 0.43 }, .alpha = 0.7, .fade = 0.3, .shade = 0.7, .heat = 0.8, .heat_for = 0.12, .wild = 0.6, .detail = 8, .reach = 4500, .blow = 0.6 },
    };
}

const Point = struct { at: Vec3 = .{}, drift: Vec3 = .{}, born: f32 = 0, strength: f32 = 0, joined: bool = false };

const Trail = struct {
    wide: f32 = 1,
    look: Look = .missile,
    points: [point_count]Point = undefined,
    next: u32 = 0,
    len: u32 = 0,
    head: Vec3 = .{},
    fed: f32 = -1,
    strength: f32 = 0,
    broken: bool = true,
};

const Puff = struct {
    at: Vec3,
    vel: Vec3,
    drag: f32 = 1.5,
    lift: f32 = 0,
    age: f32 = 0,
    life: f32,
    from: f32,
    to: f32,
    tint: [3]f32,
    late: [3]f32,
    alpha: f32 = 1,
    heat: f32 = 0,
    shade: f32 = 0.7,
    cell: Cell = .puff_a,
    turn: f32 = 0,
    spin: f32 = 0,
    axial: f32 = 0,
    blow: f32 = 0,
    glow: f32 = 0,
};

const Sprite = extern struct { center: [4]f32, axis: [4]f32, tint: [4]u8, extra: [4]u8 };

var trails: [trail_count]Trail = @splat(.{});
var puffs: [puff_count]Puff = undefined;
var puff_live: usize = 0;
var sprites: [sprite_count]Sprite = undefined;
var sorted: [sprite_count]Sprite = undefined;
var keys: [sprite_count]u8 = undefined;
var used: usize = 0;
var clock: f32 = 0;
var dice: u32 = 0x9e3779b9;
var eye: Vec3 = .{};

var program: gl.Id = 0;
var near_program: gl.Id = 0;
var rims: [cells * corners / 2][4]f32 = undefined;
var near_locs: [5]c_int = @splat(-1);
var mask_program: gl.Id = 0;
var atlas: gl.Id = 0;
var array: gl.Id = 0;
var stream: gl.Id = 0;
var quads: gl.Id = 0;
var blank: gl.Id = 0;
var locs: [5]c_int = @splat(-1);
var mask_locs: [4]c_int = @splat(-1);
pub var ready = false;

const over_lib =
    \\uniform sampler2D cover;
    \\uniform sampler2D reach;
    \\uniform highp vec4 screen;
    \\vec4 cloudAt(highp float dist) {
    \\    highp vec2 p = gl_FragCoord.xy * screen.xy;
    \\    vec4 over = texture(cover, p);
    \\    if (over.a < 0.004) return vec4(0.0);
    \\    highp vec2 far = texture(reach, p).rg / max(over.a, 0.004);
    \\    far = far * far * screen.z;
    \\    return over * smoothstep(far.x, far.y * 1.12 + 60.0, dist);
    \\}
    \\
;

const open_lib =
    \\vec4 cloudAt(highp float dist) {
    \\    return vec4(0.0);
    \\}
    \\
;

const square_lib =
    \\vec2 cornerOf(float cell) {
    \\    return vec2(gl_VertexID == 1 || gl_VertexID == 2 ? 1.0 : -1.0, gl_VertexID >= 2 ? 1.0 : -1.0);
    \\}
    \\
;

const rim_lib =
    \\uniform vec4 rims[44];
    \\vec2 cornerOf(float cell) {
    \\    int i = int(cell) * 8 + gl_VertexID;
    \\    vec4 two = rims[i / 2];
    \\    return (i & 1) == 0 ? two.xy : two.zw;
    \\}
    \\
;

const vs =
    \\layout(location = 0) in highp vec4 center;
    \\layout(location = 1) in highp vec4 axis;
    \\layout(location = 2) in vec4 tint;
    \\layout(location = 3) in vec4 extra;
    \\uniform highp mat4 project;
    \\uniform highp vec4 view[4];
    \\out highp vec3 uvd;
    \\out vec4 ink;
    \\flat out vec4 look;
    \\flat out vec2 turn;
    \\void main() {
    \\    highp vec3 p = center.xyz;
    \\    float cell = floor(extra.x * 255.0 + 0.5);
    \\    vec2 c = cornerOf(cell);
    \\    vec2 spin = axis.w > 1000.0 ? vec2(1.0, 0.0) : vec2(cos(axis.w), sin(axis.w));
    \\    if (dot(axis.xyz, axis.xyz) > 0.0001) {
    \\        highp vec3 side = normalize(cross(axis.xyz, p) + vec3(0.00001));
    \\        if (axis.w > 1000.0) side = normalize(vec3(mod(axis.w, 256.0), mod(floor(axis.w / 256.0), 256.0), floor(axis.w / 65536.0)) - 127.5);
    \\        p += axis.xyz * c.y + side * c.x * center.w;
    \\        spin = vec2(1.0, 0.0);
    \\    } else {
    \\        vec2 q = vec2(c.x * spin.x - c.y * spin.y, c.x * spin.y + c.y * spin.x) * center.w;
    \\        p += view[0].xyz * q.x + view[1].xyz * q.y;
    \\    }
    \\    vec2 at = c * 0.5 + 0.5;
    \\    uvd = vec3((vec2(mod(cell, 4.0), floor(cell / 4.0)) + at) * vec2(0.25, 1.0 / 3.0), length(p));
    \\    ink = tint;
    \\    look = extra;
    \\    turn = spin;
    \\    gl_Position = project * vec4(p, 1.0);
    \\}
    \\
;

const fs =
    \\in highp vec3 uvd;
    \\in vec4 ink;
    \\flat in vec4 look;
    \\flat in vec2 turn;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D atlas;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    vec4 t = texture(atlas, uvd.xy);
    \\    float a = t.a * ink.a;
    \\    vec2 n = t.rg * 2.0 - 1.0;
    \\    n = vec2(n.x * turn.x - n.y * turn.y, n.x * turn.y + n.y * turn.x);
    \\    float lit = clamp(0.5 + 0.62 * dot(n, view[2].xy) + 0.22 * view[2].z, 0.0, 1.0);
    \\    vec3 dim = mix(vec3(0.52, 0.58, 0.68), vec3(1.08, 1.05, 1.0), lit);
    \\    vec3 c = ink.rgb * mix(vec3(1.0), dim, look.z) * mix(view[3].rgb, vec3(1.0), look.w);
    \\    float h = clamp(look.y * (0.52 + 1.05 * t.b), 0.0, 1.0);
    \\    vec3 fire = vec3(1.0, 0.86, 0.6) * smoothstep(0.62, 1.0, h) + vec3(1.0, 0.42, 0.08) * smoothstep(0.12, 0.62, h) + vec3(0.42, 0.06, 0.01) * smoothstep(0.0, 0.25, h);
    \\    float pure = step(0.99, look.w);
    \\    c = mix(c, fire, max(smoothstep(0.02, 0.4, h), 0.0) * (1.0 - pure));
    \\    vec4 o = vec4(min(c, vec3(1.0)) * a, a * (1.0 - look.w));
    \\    vec4 over = cloudAt(uvd.z);
    \\    color = vec4(o.rgb * (1.0 - over.a), o.a * (1.0 - over.a));
    \\}
    \\
;

const mask_vs =
    \\uniform highp mat4 project;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    vec2 c = vec2(gl_VertexID == 1 || gl_VertexID == 2 || gl_VertexID == 4 ? 1.0 : -1.0, gl_VertexID == 2 || gl_VertexID == 4 || gl_VertexID == 5 ? 1.0 : -1.0);
    \\    highp vec3 p = view[3].xyz + (view[0].xyz * c.x + view[1].xyz * c.y) * view[3].w;
    \\    gl_Position = project * vec4(p, 1.0);
    \\}
    \\
;

const mask_fs =
    \\layout(location = 0) out vec4 color;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    color = cloudAt(length(view[3].xyz) - view[3].w);
    \\}
    \\
;

fn proc(comptime name: []const u8, comptime T: type) *const T {
    if (@import("builtin").os.tag == .windows) return @extern(*const *const T, .{ .name = "glad_" ++ name }).*;

    return @extern(*const T, .{ .name = name });
}

fn blendOver(on: bool) void {
    proc("glBlendFunc", fn (c_uint, c_uint) callconv(.c) void)(if (on) 1 else 0x0302, 0x0303);
}

fn refill(bytes: []const u8) void {
    gl.bindBuffer(gl.vertices, stream);
    proc("glBufferData", fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void)(gl.vertices, sprite_count * @sizeOf(Sprite), null, 0x88e0);
    proc("glBufferSubData", fn (c_uint, isize, isize, ?*const anyopaque) callconv(.c) void)(gl.vertices, 0, @intCast(bytes.len), bytes.ptr);
}

pub fn load(gpa: std.mem.Allocator) void {
    if (ready) return;

    const corner_lib = if (lean) rim_lib else square_lib;

    program = gl.program(&.{ corner_lib, vs }, &.{ over_lib, fs });
    near_program = if (lean) gl.program(&.{ corner_lib, vs }, &.{ open_lib, fs }) else 0;
    mask_program = gl.program(&.{mask_vs}, &.{ over_lib, mask_fs });

    if (program == 0 or mask_program == 0) return;

    gl.use(program);
    gl.set1i(gl.locate(program, "atlas"), 0);
    gl.set1i(gl.locate(program, "cover"), 2);
    gl.set1i(gl.locate(program, "reach"), 3);

    for ([_][*:0]const u8{ "project", "view", "screen" }, 0..) |name, i| {
        locs[i] = gl.locate(program, name);
        mask_locs[i] = gl.locate(mask_program, name);
    }

    if (near_program != 0) {
        gl.use(near_program);
        gl.set1i(gl.locate(near_program, "atlas"), 0);

        for ([_][*:0]const u8{ "project", "view", "screen" }, 0..) |name, i| near_locs[i] = gl.locate(near_program, name);
    }

    gl.use(mask_program);
    gl.set1i(gl.locate(mask_program, "cover"), 2);
    gl.set1i(gl.locate(mask_program, "reach"), 3);
    gl.use(0);

    const pixels = gpa.alloc(u8, atlas_w * atlas_h * 4) catch return;

    defer gpa.free(pixels);

    gl.aside(pixels, paintAtlas);

    if (lean) {
        traceRims(pixels);

        for ([_]gl.Id{ program, near_program }) |id| {
            if (id == 0) continue;

            gl.use(id);
            gl.set4(gl.locate(id, "rims"), &rims);
        }

        gl.use(0);
    }

    atlas = gl.genTexture();
    gl.bind(0, gl.flat, atlas);
    gl.image2(gl.flat, gl.rgba8, atlas_w, atlas_h, gl.rgba, gl.byte, pixels.ptr);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, false);
    gl.param(gl.flat, 0x813d, 4);
    gl.bind(0, gl.flat, 0);
    blank = gl.genArray();
    array = gl.genArray();
    gl.array(array);
    stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(sprites[0..1]));

    const wide = @sizeOf(Sprite);

    gl.attribute(0, 4, 0x1406, false, wide, 0);
    gl.attribute(1, 4, 0x1406, false, wide, 16);
    gl.attribute(2, 4, gl.byte, true, wide, 32);
    gl.attribute(3, 4, gl.byte, true, wide, 36);

    for (0..4) |i| gl.divisor(@intCast(i), 1);

    quads = gl.buffer(gl.indices, std.mem.sliceAsBytes(&fan));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
    ready = true;
    reset();
}

pub fn drop() void {
    ready = false;
    gl.dropTexture(&atlas);
    gl.dropProgram(&program);
    gl.dropProgram(&near_program);
    gl.dropProgram(&mask_program);
    gl.dropArray(&array);
    gl.dropArray(&blank);
    gl.dropBuffer(&stream);
    gl.dropBuffer(&quads);
}

pub fn reset() void {
    for (&trails) |*t| {
        t.len = 0;
        t.fed = -1;
        t.broken = true;
    }

    puff_live = 0;
    used = 0;
    clock = 0;
    wind = .{};
}

fn lattice(x: i32, y: i32, period: i32, seed: u32) f32 {
    const a: u32 = @bitCast(@mod(x, period));
    const b: u32 = @bitCast(@mod(y, period));

    return hash(a *% 374761393 +% b *% 668265263 +% seed *% 2246822519);
}

fn hash(n: u32) f32 {
    var h = n;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;
    h = h *% 2654435769;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216;
}

fn noise(x: f32, y: f32, period: i32, seed: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    const fx = x - @floor(x);
    const fy = y - @floor(y);
    const u = fx * fx * (3 - 2 * fx);
    const v = fy * fy * (3 - 2 * fy);
    const top = std.math.lerp(lattice(ix, iy, period, seed), lattice(ix + 1, iy, period, seed), u);
    const low = std.math.lerp(lattice(ix, iy + 1, period, seed), lattice(ix + 1, iy + 1, period, seed), u);

    return std.math.lerp(top, low, v);
}

fn layered(x: f32, y: f32, period: i32, seed: u32) f32 {
    var sum: f32 = 0;
    var part: f32 = 0.5;
    var k: f32 = 1;
    var p = period;

    for (0..4) |i| {
        sum += part * noise(x * k, y * k, p, seed +% @as(u32, @intCast(i)) * 71);
        k *= 2;
        p *= 2;
        part *= 0.5;
    }

    return sum / 0.9375;
}

fn blob(u: f32, v: f32, seed: u32) f32 {
    var top: f32 = 0;

    for (0..13) |i| {
        const k = seed *% 97 +% @as(u32, @intCast(i)) *% 13;
        const a = hash(k) * std.math.tau;
        const d = if (i == 0) 0 else 0.16 + 0.42 * hash(k + 1);
        const size = if (i == 0) 0.6 else 0.2 + 0.2 * hash(k + 2);
        const dx = (u - @cos(a) * d) / size;
        const dy = (v - @sin(a) * d) / size;
        const left = 1 - dx * dx - dy * dy;

        if (left > 0) top = @max(top, @sqrt(left) * size);
    }

    const rough = layered((u + 1) * 3.2, (v + 1) * 3.2, 64, seed) - 0.5;

    return top + rough * 0.3 * @min(1, top * 5);
}

fn smooth(a: f32, b: f32, v: f32) f32 {
    const k = math.clamp01((v - a) / (b - a));

    return k * k * (3 - 2 * k);
}

fn byteOf(v: f32) u8 {
    return @intFromFloat(math.clamp01(v) * 255);
}

fn paintAtlas(out: []u8) void {
    for (0..atlas_h) |py| {
        for (0..atlas_w) |px| {
            const cell = px / cell_px + py / cell_px * 4;
            const u = (@as(f32, @floatFromInt(px % cell_px)) + 0.5) / cell_px * 2 - 1;
            const v = (@as(f32, @floatFromInt(py % cell_px)) + 0.5) / cell_px * 2 - 1;
            const d = @sqrt(u * u + v * v);
            const o = out[(py * atlas_w + px) * 4 ..][0..4];

            switch (cell) {
                0...3 => {
                    const seed: u32 = @intCast(cell * 5 + 3);
                    const e: f32 = 0.035;
                    const h = blob(u, v, seed);
                    const nx = (blob(u - e, v, seed) - blob(u + e, v, seed)) / (2 * e);
                    const ny = (blob(u, v - e, seed) - blob(u, v + e, seed)) / (2 * e);
                    const nl = 1 / @sqrt(nx * nx + ny * ny + 0.7);
                    const edge = 1 - smooth(0.74, 0.97, d);

                    o.* = .{ byteOf(0.5 + 0.5 * nx * nl), byteOf(0.5 + 0.5 * ny * nl), byteOf(smooth(0.18, 0.62, h) * (0.2 + 1.3 * layered((u + 1) * 4, (v + 1) * 4, 64, seed + 40))), byteOf(smooth(0.0, 0.5, h) * edge) };
                },
                4 => {
                    const k = @max(0, 1 - d);

                    o.* = .{ 128, 128, byteOf(k), byteOf(k * k * 0.75 + smooth(0.72, 1, k) * 0.6) };
                },
                5 => {
                    const along = (v + 1) * 0.5;
                    const wide = 0.62 * (1 - along * 0.72) + 0.05;
                    const across = @abs(u) / wide;
                    const rings = 0.72 + 0.28 * @cos(along * 27) * (1 - along);
                    const body = @max(0, 1 - across * across);
                    const core = std.math.pow(f32, body, 1.5) * (1 - smooth(0.35, 1, along)) * smooth(0, 0.05, along);

                    o.* = .{ 128, 128, byteOf(core * rings), byteOf(core * rings) };
                },
                6 => {
                    const across = @max(0, 1 - u * u * 1.6);
                    const along = smooth(-1, 0.6, v) * (1 - smooth(0.8, 1, v));

                    o.* = .{ 128, 128, byteOf(across * along), byteOf(std.math.pow(f32, across, 1.5) * along) };
                },
                7 => {
                    const across = @max(0, 1 - u * u * 1.05);
                    const wisps = layered((u + 1) * 1.6, (v + 1) * 0.7, 64, 91);
                    const ends = smooth(-1, -0.7, v) * (1 - smooth(0.7, 1, v));

                    o.* = .{ byteOf(0.5 + u * 0.3), byteOf(0.62), byteOf(across), byteOf(across * (0.4 + 0.6 * across) * ends * (0.62 + 0.38 * smooth(0.25, 0.65, wisps))) };
                },
                8, 9 => {
                    const core = cell == 9;
                    const along = (v + 1) * 0.5;
                    const swirl = layered((u + 1) * 1.7, along * 6, 64, 179);
                    const wander = (swirl - 0.46) * along * (if (core) @as(f32, 0.065) else 0.24);
                    const width = if (core) 0.83 - along * 0.40 else 0.83 + 0.13 * smooth(0, 0.22, along) - 0.6 * along * along;
                    const across = @abs(u - wander) / width;
                    const edge = 1 - smooth(if (core) 0.03 else 0.14, 1, across);
                    const cell_wave = 0.5 + 0.5 * @cos((along - 0.045 - 0.055 * across) * (33 - 4 * along));
                    const compression = 0.68 + 0.32 * cell_wave * cell_wave;
                    const ends = smooth(0.0, 0.045, along) * (1 - smooth(if (core) 0.15 else 0.22, 0.98, along));
                    const grain = std.math.lerp(1, 0.29 + 0.95 * swirl, if (core) 0.25 else 0.20 + 0.7 * along);
                    const alpha = ends * edge * (if (core) compression * grain else grain * (0.9 + 0.1 * compression));

                    o.* = .{ 128, 128, byteOf(alpha), byteOf(alpha) };
                },
                10 => {
                    const hot = 1 - smooth(0.08, 0.7, d);
                    const lip = smooth(0.46, 0.69, d) * (1 - smooth(0.75, 0.92, d));
                    const broken = layered((u + 1) * 3, (v + 1) * 3, 64, 521);
                    const alpha = (0.94 * hot + 0.38 * lip) * (0.67 + 0.42 * broken);

                    o.* = .{ 128, 128, byteOf(alpha), byteOf(alpha) };
                },
                else => o.* = .{ 128, 128, 0, 0 },
            }
        }
    }
}

const fan = if (lean) [_]u16{ 0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5, 0, 5, 6, 0, 6, 7 } else [_]u16{ 0, 1, 2, 0, 2, 3 };

fn traceRims(pixels: []const u8) void {
    for (0..cells) |cell| {
        var reach: [corners]f32 = @splat(0);

        for (0..cell_px) |y| {
            for (0..cell_px) |x| {
                const px = (cell / 4 * cell_px + y) * atlas_w + cell % 4 * cell_px + x;

                if (pixels[px * 4 + 3] < 4) continue;

                const u = (@as(f32, @floatFromInt(x)) + 0.5) / cell_px * 2 - 1;
                const v = (@as(f32, @floatFromInt(y)) + 0.5) / cell_px * 2 - 1;

                for (&reach, 0..) |*r, i| {
                    const way = compass(i);

                    r.* = @max(r.*, u * way[0] + v * way[1] + 0.03);
                }
            }
        }

        for (0..corners) |i| {
            const a = compass(i);
            const b = compass(i + 1);
            const area = a[0] * b[1] - a[1] * b[0];
            const p = reach[i];
            const q = reach[(i + 1) % corners];
            const n = cell * corners + i;

            rims[n / 2][n % 2 * 2] = std.math.clamp((p * b[1] - q * a[1]) / area, -1, 1);
            rims[n / 2][n % 2 * 2 + 1] = std.math.clamp((a[0] * q - b[0] * p) / area, -1, 1);
        }
    }
}

fn compass(i: usize) [2]f32 {
    const turn = @as(f32, @floatFromInt(i)) / corners * std.math.tau;

    return .{ @cos(turn), @sin(turn) };
}

fn onScreen(mid: f32, half: f32) f32 {
    return @max(0, @min(1, mid + half) - @max(-1, mid - half)) * 0.5;
}

fn covers(s: *const Sprite, m: *const [16]f32) f32 {
    const c = s.center;

    if (s.axis[0] != 0 or s.axis[1] != 0 or s.axis[2] != 0) return 0;

    const w = m[3] * c[0] + m[7] * c[1] + m[11] * c[2] + m[15];

    if (w < 0.1) return 0;

    const x = (m[0] * c[0] + m[4] * c[1] + m[8] * c[2] + m[12]) / w;
    const y = (m[1] * c[0] + m[5] * c[1] + m[9] * c[2] + m[13]) / w;
    const wide = @sqrt(m[0] * m[0] + m[4] * m[4] + m[8] * m[8]) * c[3] / w;
    const tall = @sqrt(m[1] * m[1] + m[5] * m[5] + m[9] * m[9]) * c[3] / w;

    return onScreen(x, wide) * onScreen(y, tall) * 0.7;
}

fn thin(m: *const [16]f32) void {
    for (0..3) |_| {
        var sum: f32 = 0;

        for (sprites[0..used]) |*s| sum += covers(s, m);

        covered = sum;

        if (sum <= budget) return;

        const less = @max(0.6, @sqrt(budget / sum));

        for (sprites[0..used]) |*s| s.center[3] *= 1 + (less - 1) * smooth(0.01, 0.12, covers(s, m));
    }
}

pub var covered: f32 = 0;

fn luck() f32 {
    dice = dice *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(dice >> 8)) / 16777216;
}

fn swing() f32 {
    return luck() * 2 - 1;
}

fn anyWay() Vec3 {
    const v = Vec3{ .x = swing(), .y = swing(), .z = swing() };

    return if (v.length() < 0.05) .{ .y = 1 } else v.normalize();
}

pub fn feed(id: usize, look: Look, at: Vec3, drift: Vec3, strength: f32) void {
    if (id >= trail_count) return;

    const t = &trails[id];
    const space = shape(look).space;

    if (t.look != look or clock - t.fed > 0.2 or t.len == 0) t.broken = true;

    t.look = look;
    t.fed = clock;
    t.head = at;
    t.strength = strength;

    if (t.broken) {
        push(t, .{ .at = at, .drift = drift, .born = clock, .strength = strength });
        t.broken = false;

        return;
    }

    var last = t.points[(t.next + point_count - 1) % point_count];
    var gap = at.sub(last.at);
    var d = gap.length();
    var guard: usize = 0;

    while (d >= space and guard < 24) : (guard += 1) {
        const k = space / d;

        last = .{ .at = last.at.add(gap.scale(k)), .drift = drift, .born = last.born + (clock - last.born) * k, .strength = last.strength + (strength - last.strength) * k, .joined = true };
        push(t, last);
        gap = at.sub(last.at);
        d = gap.length();
    }
}

pub fn widen(id: usize, wide: f32) void {
    if (id < trail_count) trails[id].wide = wide;
}

pub fn cut(id: usize) void {
    if (id < trail_count) trails[id].broken = true;
}

fn push(t: *Trail, p: Point) void {
    t.points[t.next % point_count] = p;
    t.next = (t.next + 1) % (point_count * 4096);
    t.len = @min(t.len + 1, point_count);
}

pub fn puff(p: Puff) void {
    if (puff_live == puff_count) {
        puffs[@intFromFloat(luck() * (puff_count - 1))] = p;

        return;
    }

    puffs[puff_live] = p;
    puff_live += 1;
}

fn open(at: Vec3, age: f32) f32 {
    return 1 - smooth(0.5, 1.7, age) * (1 - smooth(34, 95, at.sub(eye).length()));
}

fn snug(half: f32, d: f32, room: f32) f32 {
    return @min(half * (0.35 + 0.65 * room), @max(0.5, d * 0.17));
}

fn gust(at: Vec3) Vec3 {
    const a = @sin(at.z * 0.043 + at.y * 0.031 + clock * 0.5);
    const b = @sin(at.x * 0.051 - at.y * 0.027 + clock * 0.63);

    return .{ .x = wind.x + 1.5 * a, .y = 0.5 + 0.9 * @sin(at.x * 0.037 + at.z * 0.029 + 1.7), .z = wind.z + 1.5 * b };
}

pub fn flicker(seed: f32) f32 {
    return 0.5 + 0.28 * @sin(clock * 71 + seed * 5.1) + 0.22 * @sin(clock * 117 + seed * 2.3);
}

pub fn motor(at: Vec3, back: Vec3, size: f32, power: f32, age: f32, seed: f32) void {
    const d = at.sub(eye).length();
    if (d > 14000 or !gfx.sphereVisible(at, @max(14, d * 0.004))) return;

    const f = flicker(seed);
    const flash = 1 - smooth(0.035, 0.24, age);
    const long = size * power * (6.5 + 2.8 * f + 4.5 * flash);

    if (d < 460) {
        plume(at, back.scale(long), (0.57 + 0.32 * flash) * size, .{ 1, 0.48, 0.17 }, 0.77 * power);
        plume(at, back.scale(0.54 * long), (0.23 + 0.16 * flash) * size, .{ 1, 0.96, 0.83 }, power);
    }

    const halo = @max(1.55 * size, d * 0.004);
    light(at, halo * (1 + 1.45 * flash), .{ 1, 0.77, 0.43 }, (0.74 + 0.25 * flash) * power);
}

pub fn ignite(at: Vec3, back: Vec3, vel: Vec3, size: f32) void {
    puff(.{ .at = at, .vel = vel, .life = 0.11, .from = 1.6 * size, .to = 3.4 * size, .tint = .{ 1, 0.88, 0.66 }, .late = .{ 1, 0.55, 0.2 }, .shade = 0, .cell = .glow });

    for (0..12) |i| {
        const out = back.scale(5 + 14 * luck()).add(anyWay().scale(3.2));

        puff(.{ .at = at.add(back.scale(0.6 * luck())), .vel = vel.scale(0.55).add(out.scale(size)), .drag = 2.4, .life = 1.5 + 1.4 * luck(), .from = 0.35 * size, .to = (1.7 + 1.3 * luck()) * size, .tint = .{ 0.94, 0.92, 0.89 }, .late = .{ 0.58, 0.59, 0.62 }, .heat = if (i < 5) 0.8 else 0.1, .glow = 0.16, .shade = 0.7, .alpha = 0.7, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6, .spin = swing(), .blow = 1 });
    }

    embers(at, back, vel, 10, 22 * size, @min(1, size));
}

fn embers(at: Vec3, way: Vec3, vel: Vec3, count: usize, pace: f32, size: f32) void {
    for (0..count) |_| {
        const out = way.add(anyWay().scale(0.7)).scale(pace * (0.35 + luck()));

        puff(.{ .at = at, .vel = vel.add(out), .drag = 1.7, .lift = -14, .life = 0.3 + 0.55 * luck(), .from = 0.07 * size * size, .to = 0.025 * size, .tint = .{ 1, 0.84, 0.5 }, .late = .{ 1, 0.42, 0.12 }, .shade = 0, .cell = .streak, .axial = 0.035 });
    }
}

pub fn wash(at: Vec3, way: Vec3, vel: Vec3) void {
    puff(.{ .at = at, .vel = vel, .life = 0.14, .from = 2.4, .to = 5.5, .tint = .{ 1, 0.88, 0.64 }, .late = .{ 1, 0.5, 0.18 }, .shade = 0, .cell = .glow });

    for (0..26) |i| {
        const out = way.add(anyWay().scale(0.55)).scale(5 + 17 * luck());

        puff(.{ .at = at.add(way.scale(luck())), .vel = vel.add(out), .drag = 1.9, .lift = 0.5, .life = 3 + 2.6 * luck(), .from = 0.5, .to = 2.8 + 2.4 * luck(), .tint = .{ 0.93, 0.9, 0.86 }, .late = .{ 0.82, 0.83, 0.86 }, .heat = if (i < 9) 1 else 0.15, .glow = 0.3, .shade = 0.75, .alpha = 0.82, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6, .spin = swing() * 0.8, .blow = 1 });
    }

    embers(at, way, vel, 14, 26, 1);
}

pub fn hatch(at: Vec3, vel: Vec3, size: f32) void {
    puff(.{ .at = at.add(.{ .y = 1.2 * size }), .vel = vel, .life = 0.2, .from = 6 * size, .to = 12 * size, .tint = .{ 1, 0.93, 0.76 }, .late = .{ 1, 0.6, 0.25 }, .shade = 0, .cell = .glow });
    puff(.{ .at = at.add(.{ .y = 0.6 * size }), .vel = vel, .life = 0.75, .from = 4 * size, .to = 8 * size, .tint = .{ 1, 0.62, 0.28 }, .late = .{ 1, 0.36, 0.1 }, .alpha = 0.8, .shade = 0, .cell = .glow });

    for (0..12) |i| {
        const up = Vec3{ .x = swing() * 0.22, .y = 1, .z = swing() * 0.22 };

        puff(.{ .at = at, .vel = vel.add(up.scale(size * (6 + 15 * luck()))), .drag = 2.3, .lift = 0.4, .life = 0.42 + 0.4 * luck(), .from = 0.5 * size, .to = (1.5 + luck()) * size, .tint = .{ 0.5, 0.36, 0.26 }, .late = .{ 0.72, 0.7, 0.68 }, .heat = 1, .glow = 0.26, .shade = 0.4, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6, .spin = swing() * 1.6 });
    }

    embers(at, .{ .y = 1 }, vel, 18, 24 * size, 1);
}

pub fn vent(at: Vec3, vel: Vec3, size: f32, left: f32) void {
    for (0..2) |i| {
        const turn = luck() * std.math.tau;
        const out = Vec3{ .x = @cos(turn), .y = 0.12 + 0.3 * luck(), .z = @sin(turn) };
        const hot = i == 0 and luck() < left;

        puff(.{ .at = at.add(out.scale(0.7 * size * luck())), .vel = vel.scale(0.8).add(out.scale(size * (4 + 9 * luck() * (0.4 + left)))), .drag = 1.7, .lift = 0.35, .life = 3.4 + 3.4 * luck(), .from = 0.55 * size, .to = (2.6 + 2.6 * luck()) * size, .tint = .{ 0.95, 0.92, 0.88 }, .late = .{ 0.82, 0.84, 0.87 }, .heat = if (hot) 0.42 * left else 0, .glow = 0.15, .shade = 0.8, .alpha = 0.86, .cell = @fromBackingInt(@as(u8, @intFromFloat(luck() * 3.99))), .turn = luck() * 6, .spin = swing() * 0.7, .blow = 1 });
    }

    if (left > 0.35) puff(.{ .at = at, .vel = vel.add(.{ .x = swing() * 2, .y = size * (9 + 9 * luck()), .z = swing() * 2 }), .drag = 1.9, .life = 3 + 2.4 * luck(), .from = 0.45 * size, .to = (2.2 + 1.6 * luck()) * size, .tint = .{ 0.95, 0.92, 0.88 }, .late = .{ 0.83, 0.85, 0.88 }, .heat = 0.6 * left, .glow = 0.16, .shade = 0.8, .alpha = 0.84, .cell = @fromBackingInt(@as(u8, @intFromFloat(luck() * 3.99))), .turn = luck() * 6, .spin = swing() * 0.7, .blow = 1 });
}

pub fn step(dt: f32) void {
    clock += dt;

    const windy = wind.x != 0 or wind.z != 0;

    for (&trails) |*t| {
        const s = shape(t.look);
        const life = s.life;
        const blow = s.blow;

        while (t.len > 0 and clock - t.points[(t.next + point_count - t.len) % point_count].born > life) t.len -= 1;

        for (0..t.len) |i| {
            const p = &t.points[(t.next + point_count - 1 - i) % point_count];

            p.at = p.at.add(p.drift.scale(dt * @exp(-(clock - p.born) * 1.4)));

            if (windy and blow > 0) p.at = p.at.add(gust(p.at).scale(blow * dt * @min(1, (clock - p.born) * 0.7)));
        }
    }

    var i: usize = 0;

    while (i < puff_live) {
        const p = &puffs[i];

        p.age += dt;

        if (p.age >= p.life) {
            puff_live -= 1;
            puffs[i] = puffs[puff_live];

            continue;
        }

        p.vel = p.vel.scale(@exp(-p.drag * dt));
        p.vel.y += p.lift * dt;
        p.at = p.at.add(p.vel.scale(dt));

        if (p.blow > 0) p.at = p.at.add(gust(p.at).scale(p.blow * dt * @min(1, p.age * 0.8)));

        p.turn += p.spin * dt;
        i += 1;
    }
}

pub fn blast(at: Vec3, vel: Vec3, size: f32) void {
    puff(.{ .at = at, .vel = vel.scale(0.4), .life = 0.16, .from = size * 1.6, .to = size * 3, .tint = .{ 1, 0.86, 0.62 }, .late = .{ 1, 0.5, 0.2 }, .heat = 0, .shade = 0, .cell = .glow, .alpha = 1 });

    for (0..11) |i| {
        const out = anyWay();

        puff(.{ .at = at.add(out.scale(size * 0.35 * luck())), .vel = vel.scale(0.45).add(out.scale(size * (1.2 + 2.6 * luck()))), .drag = 2.6, .life = 0.6 + 0.7 * luck(), .from = size * 0.4, .to = size * (0.9 + 0.5 * luck()), .tint = .{ 0.24, 0.19, 0.16 }, .late = .{ 0.16, 0.15, 0.15 }, .heat = 1, .shade = 0.6, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6, .spin = swing() * 1.4 });
    }

    for (0..9) |i| {
        const out = anyWay();

        puff(.{ .at = at.add(out.scale(size * 0.5)), .vel = vel.scale(0.35).add(out.scale(size * (0.7 + 1.3 * luck()))), .drag = 1.8, .lift = 1.2, .life = 2.6 + 2.4 * luck(), .from = size * 0.45, .to = size * (1.5 + 0.8 * luck()), .tint = .{ 0.13, 0.12, 0.12 }, .late = .{ 0.33, 0.33, 0.34 }, .heat = 0.1, .shade = 0.85, .alpha = 0.9, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6, .spin = swing() * 0.5 });
    }

    for (0..14) |_| {
        const out = anyWay();

        puff(.{ .at = at, .vel = vel.scale(0.6).add(out.scale(size * (9 + 16 * luck()))), .drag = 1.6, .lift = -22, .life = 0.4 + 0.6 * luck(), .from = 0.24, .to = 0.05, .tint = .{ 1, 0.8, 0.45 }, .late = .{ 1, 0.4, 0.12 }, .shade = 0, .cell = .streak, .axial = 0.045 });
    }
}

pub fn spark(at: Vec3, vel: Vec3) void {
    puff(.{ .at = at, .vel = vel, .drag = 0.4, .life = 0.1, .from = 1.3, .to = 2.6, .tint = .{ 1, 0.85, 0.55 }, .late = .{ 1, 0.6, 0.3 }, .shade = 0, .cell = .glow });

    for (0..3) |i| {
        const out = anyWay();

        puff(.{ .at = at, .vel = vel.add(out.scale(30 + 60 * luck())), .drag = 1.4, .life = 0.18 + 0.2 * luck(), .from = 0.1, .to = 0.03, .tint = .{ 1, 0.85, 0.55 }, .late = .{ 1, 0.5, 0.2 }, .shade = 0, .cell = .streak, .axial = 0.03 });

        if (i == 0) puff(.{ .at = at, .vel = vel.scale(0.7), .drag = 2, .life = 0.7, .from = 0.8, .to = 3, .tint = .{ 0.4, 0.4, 0.4 }, .late = .{ 0.6, 0.6, 0.62 }, .alpha = 0.55, .cell = .puff_b, .turn = luck() * 6 });
    }
}

pub fn plunge(at: Vec3, size: f32) void {
    for (0..12) |i| {
        const a = luck() * std.math.tau;
        const out = Vec3{ .x = @cos(a) * 0.35, .y = 1, .z = @sin(a) * 0.35 };

        puff(.{ .at = at, .vel = out.scale(size * (2.4 + 3.4 * luck())), .drag = 0.9, .lift = -22, .life = 1.8 + luck(), .from = size * 0.3, .to = size * 1.1, .tint = .{ 0.95, 0.98, 1 }, .late = .{ 0.86, 0.92, 0.96 }, .alpha = 0.85, .shade = 0.5, .cell = @fromBackingInt(@as(u8, @intCast(i % 4))), .turn = luck() * 6 });
    }
}

pub fn put(at: Vec3, whole: f32, axis: Vec3, turn: f32, tint: [4]f32, cell: Cell, heat: f32, shade: f32, glow: f32) void {
    if (used == sprite_count or tint[3] <= 0.004) return;

    const size = whole + axis.length();

    if (!gfx.sphereVisible(at, size)) return;

    const rel = at.sub(eye);
    const d = rel.length();
    const round = @backingInt(cell) < 4 and axis.length() == 0;
    const half = if (lean and round) @min(whole, @max(0.5, d * 0.42)) else whole;
    const near = if (heat > 0) math.clamp01((d - half * 0.9) / (half * 0.9 + 3)) else math.clamp01((d - half * 0.55) / (half * 0.7 + 1));

    if (near <= 0) return;

    sprites[used] = .{
        .center = .{ rel.x, rel.y, rel.z, half },
        .axis = .{ axis.x, axis.y, axis.z, turn },
        .tint = .{ byteOf(tint[0]), byteOf(tint[1]), byteOf(tint[2]), byteOf(tint[3] * near) },
        .extra = .{ @backingInt(cell), byteOf(heat), byteOf(shade), byteOf(@max(glow, 0.9 * heat * (1 - near))) },
    };
    keys[used] = @intFromFloat(std.math.clamp(@log2(@max(1, d)) * 18, 0, bins - 1));
    used += 1;
}

fn packedSide(side: Vec3) f32 {
    const s = side.normalize();

    return @floor((s.z + 1) * 127.4) * 65536 + @floor((s.y + 1) * 127.4) * 256 + @floor((s.x + 1) * 127.4);
}

pub fn jetNozzle(at: Vec3, up: Vec3, side: Vec3, radius: f32, heat: f32) void {
    put(at, radius, up.scale(radius), packedSide(side), .{ 1, 0.63 + 0.36 * heat, 0.24 + 0.72 * heat, 0.16 + 0.78 * heat }, .jet_nozzle, 0, 0, 0.86);
}

pub fn sheet(at: Vec3, axis: Vec3, side: Vec3, half: f32, tint: [3]f32, alpha: f32, shade: f32) void {
    put(at, half, axis, packedSide(side), .{ tint[0], tint[1], tint[2], alpha }, .sheet, 0, shade, 0);
}

pub fn light(at: Vec3, size: f32, tint: [3]f32, alpha: f32) void {
    put(at, size, .{}, 0, .{ tint[0], tint[1], tint[2], alpha }, .glow, 0, 0, 1);
}

pub fn streak(at: Vec3, axis: Vec3, half: f32, tint: [3]f32, alpha: f32) void {
    const least = at.sub(eye).length() * 0.0011;

    put(at, @max(half, least), axis, 0, .{ tint[0], tint[1], tint[2], alpha * @min(1, half / least * 1.6) }, .streak, 0, 0, 1);
}

pub fn plume(from: Vec3, axis: Vec3, half: f32, tint: [3]f32, alpha: f32) void {
    put(from.add(axis.scale(0.5)), half, axis.scale(0.5), 0, .{ tint[0], tint[1], tint[2], alpha }, .plume, 0, 0, 1);
}

fn mixed(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn drawTrail(t: *const Trail, id: usize) void {
    if (t.len < 2) return;

    const s = shape(t.look);
    var i: u32 = t.len;

    while (i >= 2) : (i -= 1) {
        const a = t.points[(t.next + point_count - i) % point_count];
        const b = t.points[(t.next + point_count - i + 1) % point_count];

        if (b.joined) segment(t, s, a, b, (t.next + point_count - i) % point_count, id);
    }

    const last = t.points[(t.next + point_count - 1) % point_count];

    if (clock - t.fed < 0.05) segment(t, s, last, .{ .at = t.head, .born = clock, .strength = t.strength, .joined = true }, (t.next + point_count - 1) % point_count, id);
}

fn segment(t: *const Trail, s: Shape, a: Point, b: Point, index: u32, id: usize) void {
    const span = b.at.sub(a.at);
    const mid = a.at.add(span.scale(0.5));
    const d = mid.sub(eye).length();

    if (d > s.reach or !gfx.sphereVisible(mid, span.length() * 0.5 + s.to)) return;

    if (t.look == .tip) {
        const age = clock - (a.born + b.born) * 0.5;
        const k = math.clamp01(age / s.life);
        const alpha = s.alpha * (a.strength + b.strength) * 0.5 * (1 - k) * math.clamp01((s.reach - d) / 600);
        const half = @max(s.from + (s.to - s.from) * k, d * 0.0007);

        put(mid, half, span.scale(0.53), 0, .{ 1, 1, 1, alpha }, .sheet, 0, 0, 0);

        return;
    }

    const step_want = @max(s.space / @as(f32, @floatFromInt(s.detail)), d * 0.008);
    var pieces: u32 = 1;

    while (pieces < s.detail and s.space / @as(f32, @floatFromInt(pieces)) > step_want * 1.42) pieces *= 2;

    var skip: u32 = 1;

    while (@as(f32, @floatFromInt(skip)) * s.space * 1.42 < step_want and skip < 8) skip *= 2;

    if (index % skip != 0) return;

    const length = span.length();
    const real = @min(pieces, @max(1, @as(u32, @intFromFloat(@ceil(length / s.space * @as(f32, @floatFromInt(pieces)))))));
    const far = @min(1, (s.reach - d) / (s.reach * 0.15));
    const stride = s.space / @as(f32, @floatFromInt(pieces));
    const along = if (length > 0.01) span.scale(1 / length) else Vec3{ .y = 1 };

    for (0..real) |n| {
        const k = (@as(f32, @floatFromInt(n)) + 0.5) / @as(f32, @floatFromInt(pieces));

        if (k > 1) break;

        const age = clock - (a.born + (b.born - a.born) * k);

        if (age > s.life) continue;

        const seed = index *% 64 +% @as(u32, @intCast(n * (s.detail / pieces))) +% @as(u32, @intCast(id)) *% 9176;
        const r0 = hash(seed);
        const r1 = hash(seed +% 77);
        const r2 = hash(seed +% 154);
        const grown = 1 - @exp(-age * 2.6 / s.grow);
        const cover: f32 = if (skip > 1) @floatFromInt(skip) else @floatFromInt(s.detail / pieces);
        const room = if (t.look == .boost) open(a.at.add(span.scale(k)), age) else 1;

        if (room < 0.04) continue;

        const full = (s.from + (s.to - s.from) * grown) * t.wide * (0.8 + 0.45 * r0) * (1 + 0.16 * @log2(cover));
        const half = if (t.look == .boost) snug(full, d, room) else full;
        const off = Vec3{ .x = r0 - 0.5, .y = r1 - 0.5, .z = r2 - 0.5 };
        const at = a.at.add(span.scale(k)).add(off.scale(half * s.wild * 1.3));
        const strength = a.strength + (b.strength - a.strength) * k;
        const fade = 1 - smooth(s.fade, 1, age / s.life);
        const fresh = math.clamp01(age * 14);
        const tint = mixed(s.tint, s.late, math.clamp01(age / s.life * 1.6));
        const heat = if (s.heat_for > 0) s.heat * math.clamp01(1 - age / s.heat_for) else 0;
        const clear = if (id == own_trail) smooth(45, 130, d) else room;
        const alpha = s.alpha * strength * fade * far * clear * (0.35 + 0.65 * fresh);
        const cell: Cell = @fromBackingInt(@as(u8, @intFromFloat(r2 * 3.99)));

        const joined = s.blow == 1 and half < stride * 1.05 and @abs(at.sub(eye).normalize().dot(along)) < 0.94;
        const axis = if (joined) along.scale(@max(half, stride * 1.15) * (if (r0 > 0.5) @as(f32, 1) else -1)) else Vec3{};

        put(at, half, axis, if (joined) 0 else r1 * std.math.tau, .{ tint[0], tint[1], tint[2], alpha }, cell, heat, s.shade, 0);
    }
}

pub fn collect(from: Vec3) void {
    used = 0;
    eye = from;

    for (&trails, 0..) |*t, i| drawTrail(t, i);

    for (puffs[0..puff_live]) |p| {
        const k = p.age / p.life;
        const room = if (p.blow > 0) open(p.at, p.age) else 1;

        if (room < 0.04) continue;

        const full = p.from + (p.to - p.from) * (1 - (1 - k) * (1 - k));
        const size = if (p.blow > 0) snug(full, p.at.sub(eye).length(), room) else full;
        const tint = mixed(p.tint, p.late, @min(1, k * 1.5));
        const lit = p.cell == .glow or p.cell == .streak;
        const alpha = p.alpha * (if (lit) 1 - k else 1 - smooth(0.4, 1, k)) * room;

        put(p.at, size, if (p.axial > 0) p.vel.scale(p.axial) else .{}, p.turn, .{ tint[0], tint[1], tint[2], alpha }, p.cell, p.heat * math.clamp01(1 - if (p.glow > 0) p.age / p.glow else k * 1.35), p.shade, if (lit) 1 else 0);
    }
}

pub fn drawn() usize {
    return used;
}

fn frameOf(id: gl.Id, at: *const [5]c_int, v: View, last: [4]f32) void {
    gl.use(id);
    gl.setMatrix(at[0], &v.project);
    gl.set4(at[1], &.{ .{ v.right.x, v.right.y, v.right.z, 0 }, .{ v.up.x, v.up.y, v.up.z, 0 }, .{ v.sun.dot(v.right), v.sun.dot(v.up), -v.sun.dot(v.forward), 0 }, last });
    gl.set4(at[2], &.{.{ 1 / v.size[0], 1 / v.size[1], v.far, 0 }});
}

pub fn veil(v: View, spots: []const [4]f32) void {
    if (!ready or spots.len == 0) return;

    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.depthWrites(false);
    gl.depthTest(0x0204);
    blendOver(true);
    gl.array(blank);

    for (spots) |s| {
        const rel = Vec3{ .x = s[0] - v.eye.x, .y = s[1] - v.eye.y, .z = s[2] - v.eye.z };
        const behind = rel.add(v.forward.scale(s[3]));

        frameOf(mask_program, &.{ mask_locs[0], mask_locs[1], mask_locs[2], -1, -1 }, v, .{ behind.x, behind.y, behind.z, s[3] * 1.3 });
        gl.drawArrays(6);
    }

    restore();
}

fn restore() void {
    gl.array(0);
    blendOver(false);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(true);
    gl.enable(gl.blending, false);
    gl.enable(gl.culling, true);
    gl.use(0);
}

pub fn draw(v: View) void {
    if (!ready or used == 0) return;

    if (lean and !v.clouds) thin(&v.project);

    var counts: [bins + 1]u32 = @splat(0);

    for (keys[0..used]) |k| counts[bins - 1 - @as(usize, k) + 1] += 1;
    for (1..bins + 1) |i| counts[i] += counts[i - 1];

    for (sprites[0..used], keys[0..used]) |s, k| {
        const slot = &counts[bins - 1 - @as(usize, k)];

        sorted[slot.*] = s;
        slot.* += 1;
    }

    refill(std.mem.sliceAsBytes(sorted[0..used]));
    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.enable(gl.depth_test, true);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(false);
    blendOver(true);
    if (near_program != 0 and !v.clouds)
        frameOf(near_program, &near_locs, v, .{ v.light[0], v.light[1], v.light[2], 0 })
    else
        frameOf(program, &locs, v, .{ v.light[0], v.light[1], v.light[2], 0 });

    gl.bind(0, gl.flat, atlas);
    gl.array(array);
    gl.drawInstanced(fan.len, @intCast(used));
    restore();
    gl.bindBuffer(gl.vertices, 0);
    gl.bind(0, gl.flat, 0);
}
