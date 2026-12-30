const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const audio = @import("audio.zig");
const fx_mod = @import("fx.zig");
const game_mod = @import("game.zig");
const gl = @import("skygl.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const gunart = @import("gunart.zig");
const swordanim = @import("swordanim.zig");
const swordmode = @import("swordmode.zig");

const room = shared.swordroom;
const math = shared.math;
const terrain = shared.terrain;
const movement = shared.movement;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;

const lean = assets.mobile;
const spark_cap = if (lean) 170 else 460;
const puff_cap = if (lean) 36 else 96;
const bit_cap = if (lean) 56 else 160;
const line_cap = 24;
const flash_cap = 12;
const glow_cap = 5;
const mark_cap = if (lean) 24 else 64;
const quad_cap = if (lean) 1100 else 3400;
const drift_cap = if (lean) 48 else 84;
const slots = 8;
const trail_points = 40;
const lamp_side = if (lean) 6 else 12;
const sheet = 512;

pub const View = struct { eye: Vec3, right: Vec3, up: Vec3, forward: Vec3, night: f32 = 0, rain: f32 = 0 };
pub const Kick = struct { yaw: f32 = 0, pitch: f32 = 0, roll: f32 = 0, back: f32 = 0 };
pub const ShieldKind = enum(u8) { round, tall, buckler };

const Rgb = [3]f32;
const Vertex = extern struct { at: [3]f32, uv: [2]u16, tint: [4]u8, mode: [4]u8 };
const Cell = struct { x: u16, y: u16, w: u16, h: u16 };

const cells = struct {
    const spark: Cell = .{ .x = 0, .y = 0, .w = 256, .h = 32 };
    const ray: Cell = .{ .x = 256, .y = 0, .w = 256, .h = 32 };
    const trail: Cell = .{ .x = 0, .y = 32, .w = 256, .h = 96 };

    const filament: Cell = .{ .x = 0, .y = 128, .w = 256, .h = 96 };
    const current: Cell = .{ .x = 256, .y = 32, .w = 256, .h = 64 };
    const scratch: Cell = .{ .x = 256, .y = 96, .w = 256, .h = 32 };
    const core: Cell = .{ .x = 256, .y = 128, .w = 128, .h = 128 };
    const hole: Cell = .{ .x = 384, .y = 128, .w = 128, .h = 128 };
    const puff = [4]Cell{ .{ .x = 0, .y = 256, .w = 128, .h = 128 }, .{ .x = 128, .y = 256, .w = 128, .h = 128 }, .{ .x = 256, .y = 256, .w = 128, .h = 128 }, .{ .x = 384, .y = 256, .w = 128, .h = 128 } };
    const leaf: Cell = .{ .x = 0, .y = 384, .w = 64, .h = 64 };
    const chip: Cell = .{ .x = 64, .y = 384, .w = 64, .h = 64 };
    const flake: Cell = .{ .x = 128, .y = 384, .w = 64, .h = 64 };
    const sliver: Cell = .{ .x = 192, .y = 384, .w = 64, .h = 64 };
    const drop: Cell = .{ .x = 256, .y = 384, .w = 64, .h = 64 };
    const flat: Cell = .{ .x = 320, .y = 384, .w = 64, .h = 64 };
    const lick: Cell = .{ .x = 384, .y = 384, .w = 128, .h = 64 };
    const rip: Cell = .{ .x = 128, .y = 448, .w = 128, .h = 64 };
    const petal: Cell = .{ .x = 0, .y = 448, .w = 64, .h = 64 };
    const soft: Cell = .{ .x = 64, .y = 448, .w = 64, .h = 64 };
};

const Spark = struct {
    at: Vec3 = .{},
    vel: Vec3 = .{},
    age: f32 = 0,
    life: f32 = 0,
    wide: f32 = 0.006,
    drag: f32 = 1.6,
    floor: f32 = -1e9,
    bounced: u8 = 0,
    since: f32 = 1,
    warm: f32 = 0,
    long: f32 = 1,
    fall: f32 = 11.5,
    filing: enum { none, gold, silver } = .none,
};

const Puff = struct {
    at: Vec3 = .{},
    vel: Vec3 = .{},
    age: f32 = 0,
    life: f32 = 0,
    from: f32 = 0.1,
    to: f32 = 0.6,
    tint: Rgb = .{ 1, 1, 1 },
    alpha: f32 = 0.4,
    turn: f32 = 0,
    spin: f32 = 0,
    cell: u8 = 0,
    floor: f32 = -1e9,
};

const Air = struct { count: usize, cell: Cell, small: f32, big: f32, fall: f32, sway: f32, wind: f32, alpha: f32, flat: bool = true, tint: [2]Rgb };
const Drift = struct { at: Vec3 = .{}, vel: Vec3 = .{}, size: f32 = 0, turn: f32 = 0, tone: f32 = 0 };

const Kind = enum { leaf, chip, flake, sliver, drop, thread };

const Bit = struct {
    kind: Kind = .chip,
    at: Vec3 = .{},
    vel: Vec3 = .{},
    age: f32 = 0,
    life: f32 = 0,
    size: f32 = 0.03,
    tint: Rgb = .{ 1, 1, 1 },
    turn: f32 = 0,
    spin: f32 = 0,
    tilt: f32 = 0,
    floor: f32 = -1e9,
    drag: f32 = 1,
    fall: f32 = 9.8,
    hot: f32 = 0,
};

const Line = struct {
    at: Vec3 = .{},
    way: Vec3 = .{},
    reach: f32 = 1,
    wide: f32 = 0.02,
    age: f32 = 0,
    life: f32 = 0,
    open: f32 = 0.02,
    tint: Rgb = .{ 1, 1, 1 },
    hot: f32 = 1,
    level: bool = false,
    late: f32 = 0,
    front: f32 = 0.04,
};

const Flash = struct { at: Vec3 = .{}, size: f32 = 1, age: f32 = 0, life: f32 = 0, turn: f32 = 0, tint: Rgb = gold, way: Vec3 = .{} };
const Glow = struct { at: Vec3 = .{}, tint: Rgb = gold, power: f32 = 0, reach: f32 = 3, age: f32 = 0, life: f32 = 0, hold: f32 = 0.05 };
const Mark = struct { at: Vec3 = .{}, normal: Vec3 = .{}, way: Vec3 = .{}, long: f32 = 0.4, age: f32 = 0, life: f32 = 0, hot: f32 = 0 };
const Dent = struct { x: f32 = 0, y: f32 = 0, turn: f32 = 0, long: f32 = 0.2, age: f32 = 1e9, hard: f32 = 0 };
const Point = struct { hilt: Vec3 = .{}, tip: Vec3 = .{}, born: f32 = 0, speed: f32 = 0 };
const Trail = struct { contact: Contact = .{}, points: [trail_points]Point = @splat(.{}), n: usize = 0, live: bool = false, tint: Rgb = steel, hot: f32 = 1, wide: f32 = 0.3, stay: f32 = 0.13, thick: f32 = 0.55 };
const Warning = struct { age: f32 = 1e9, on: f32 = 0 };
const Contact = struct { at: Vec3 = .{}, age: f32 = 1, strength: f32 = 0 };
var contacts: [slots]Contact = @splat(.{});

const ion: Rgb = .{ 0.035, 0.68, 1.0 };
const arc: Rgb = .{ 0.44, 0.39, 1.0 };
const gold: Rgb = .{ 1, 0.62, 0.22 };
const amber: Rgb = .{ 1, 0.5, 0.12 };
const steel: Rgb = .{ 0.92, 0.88, 0.9 };
const crimson: Rgb = .{ 1, 0.09, 0.02 };
const hot_white: Rgb = .{ 1, 0.93, 0.78 };

var sparks: [spark_cap]Spark = @splat(.{});
var spark_at: usize = 0;
var puffs: [puff_cap]Puff = @splat(.{});
var puff_at: usize = 0;
var bits: [bit_cap]Bit = @splat(.{});
var bit_at: usize = 0;
var lines: [line_cap]Line = @splat(.{});
var line_at: usize = 0;
var flashes: [flash_cap]Flash = @splat(.{});
var flash_at: usize = 0;
var glows: [glow_cap]Glow = @splat(.{});
var glow_at: usize = 0;
var marks: [mark_cap]Mark = @splat(.{});
var mark_at: usize = 0;
var trails: [slots]Trail = @splat(.{});
var warnings: [slots]Warning = @splat(.{});
var dents: [slots][6]Dent = @splat(@splat(.{}));
var dent_at: [slots]u8 = @splat(0);
pub var worn: [slots]ShieldKind = .{ .round, .tall, .buckler, .round, .tall, .buckler, .round, .tall };

var drifts: [drift_cap]Drift = @splat(.{});
var drifting = false;

var clock: f32 = 0;
var pause: f32 = 0;
var slow: f32 = 0;
var shade: f32 = 0;
var shade_want: f32 = 0;
var shade_left: f32 = 0;
var shade_at: Vec3 = .{};
var push: Kick = .{};
var zoom_left: f32 = 0;
var zoom: f32 = 0;
var rng: u32 = 0x1d872b41;
var seen: View = .{ .eye = .{}, .right = .{ .x = 1 }, .up = .{ .y = 1 }, .forward = .{ .z = 1 } };

var vertices: [quad_cap * 4]Vertex = undefined;
var used: usize = 0;
var program: gl.Id = 0;
var atlas: gl.Id = 0;
var array: gl.Id = 0;
var stream: gl.Id = 0;
var order: gl.Id = 0;
var locs: [2]c_int = @splat(-1);
pub var ready = false;
const Plate = struct { full: ?rl.Model = null, lods: [2]?rl.Model = @splat(null) };
var plates: [3]Plate = @splat(.{});
var steels: [room.Arsenal.files.len]Plate = @splat(.{});

const vs =
    \\layout(location = 0) in highp vec3 at;
    \\layout(location = 1) in highp vec2 uv;
    \\layout(location = 2) in vec4 tint;
    \\layout(location = 3) in vec4 mode;
    \\uniform highp mat4 project;
    \\out highp vec2 where;
    \\out vec4 ink;
    \\out vec4 way;
    \\void main() {
    \\    where = uv;
    \\    ink = tint;
    \\    way = mode;
    \\    gl_Position = project * vec4(at, 1.0);
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * (0.06 * mode.w);
    \\}
    \\
;

const fs =
    \\in highp vec2 where;
    \\in vec4 ink;
    \\in vec4 way;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D atlas;
    \\void main() {
    \\    vec4 t = texture(atlas, where) * smoothstep(0.0, 1.0, (way.z - 0.5) * 6.0);
    \\    color = vec4(ink.rgb * (t.g * way.y) + vec3(1.0, 0.95, 0.85) * (t.r * ink.a), t.b * way.x);
    \\}
    \\
;

fn rand() f32 {
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;

    return @as(f32, @floatFromInt(rng >> 8)) / 16777216.0;
}

fn spread(k: f32) f32 {
    return (rand() * 2 - 1) * k;
}

fn within(a: f32, b: f32) f32 {
    return a + (b - a) * rand();
}

fn ball() Vec3 {
    const z = spread(1);
    const a = rand() * std.math.tau;
    const r = @sqrt(@max(0, 1 - z * z));

    return .{ .x = @cos(a) * r, .y = z, .z = @sin(a) * r };
}

fn few(n: f32) usize {
    const want = if (lean) n * 0.5 else n;

    return @intFromFloat(@max(1, want));
}

fn smooth(a: f32, b: f32, x: f32) f32 {
    const k = math.clamp01((x - a) / (b - a));

    return k * k * (3 - 2 * k);
}

fn mix3(a: Rgb, b: Rgb, k: f32) Rgb {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn times(a: Rgb, k: f32) Rgb {
    return .{ a[0] * k, a[1] * k, a[2] * k };
}

fn groundAt(x: f32, z: f32, near: f32) f32 {
    const low = terrain.height(x, z);

    return @max(low, shared.floor.height(x, z, near + 0.35) orelse low);
}

pub fn reset() void {
    sparks = @splat(.{});
    puffs = @splat(.{});
    bits = @splat(.{});
    lines = @splat(.{});
    flashes = @splat(.{});
    glows = @splat(.{});
    marks = @splat(.{});
    trails = @splat(.{});
    warnings = @splat(.{});
    contacts = @splat(.{});
    dents = @splat(@splat(.{}));
    drifting = false;
    push = .{};
    pause = 0;
    slow = 0;
    shade = 0;
    shade_left = 0;
    zoom = 0;
    zoom_left = 0;
}

fn spark(s: Spark) void {
    sparks[spark_at] = s;
    spark_at = (spark_at + 1) % spark_cap;
}

fn puff(p: Puff) void {
    puffs[puff_at] = p;
    puff_at = (puff_at + 1) % puff_cap;
}

fn bit(b: Bit) void {
    bits[bit_at] = b;
    bit_at = (bit_at + 1) % bit_cap;
}

fn line(l: Line) void {
    lines[line_at] = l;
    line_at = (line_at + 1) % line_cap;
}

fn flash(f: Flash) void {
    flashes[flash_at] = f;
    flash_at = (flash_at + 1) % flash_cap;
}

fn glow(g: Glow) void {
    glows[glow_at] = g;
    glow_at = (glow_at + 1) % glow_cap;
}

fn mark(m: Mark) void {
    marks[mark_at] = m;
    mark_at = (mark_at + 1) % mark_cap;
}

fn sideOf(way: Vec3) Vec3 {
    const s = way.cross(.{ .y = 1 });

    return if (s.length() < 0.05) .{ .x = 1 } else s.normalize();
}

fn fan(at: Vec3, way: Vec3, count: f32, speed: f32, wide: f32, hot: f32) void {
    const side = sideOf(way);
    const up = way.cross(side).normalize();
    const floor = groundAt(at.x, at.z, at.y);
    // A few larger fragments keep travelling. Fine filings lose speed
    // quickly and cool in place. Keep the scatter in impact space.
    for (0..few(count)) |_| {
        const size = rand();
        const fleck = size < 0.74;
        const skip = size > 0.945;
        const turn = rand() * std.math.tau;
        const outward = side.scale(@cos(turn)).add(up.scale(@sin(turn)));
        const angle = if (skip) within(0.06, 0.5) else wide * within(0.18, 1.82);
        const path = way.scale(@cos(angle)).add(outward.scale(@sin(angle)));
        const velocity = speed * (if (skip) within(0.68, 1.18) else if (fleck) within(0.12, 0.64) else within(0.33, 0.87));
        spark(.{
            .at = at.add(outward.scale(within(0.001, 0.024))),
            .vel = path.scale(velocity).add(.{ .y = within(-0.6, 1.05) }),
            .floor = floor,
            .age = -0.017 * rand() * rand(),
            .life = if (skip) within(0.36, 0.64) else if (fleck) within(0.064, 0.20) else within(0.16, 0.4),
            .wide = if (fleck) within(0.0013, 0.0029) else within(0.0028, 0.0045),
            .long = if (skip) within(1.05, 1.54) else within(0.22, 0.88),
            .warm = hot + within(0.01, 0.21),
            .drag = if (skip) within(1.8, 3.6) else within(4, 9),
            .fall = within(9, 13),
        });
    }
}

fn filings(at: Vec3, along: Vec3, count: f32, speed: f32, silver: bool) void {
    const floor = groundAt(at.x, at.z, at.y);
    const side = sideOf(along);
    const up = along.cross(side);
    const n = few(count);

    for (0..n) |i| {
        const spread_at = (@as(f32, @floatFromInt(i)) + rand()) / @as(f32, @floatFromInt(n)) - 0.5;
        const path = along.add(side.scale(spread_at * 0.84)).add(up.scale(spread(0.23))).normalize();
        const fast = i % 3 == 0;
        spark(.{
            .at = at,
            .vel = path.scale(speed * (if (fast) within(0.91, 1.09) else within(0.44, 0.83))),
            .floor = floor,
            .life = if (fast) within(0.18, 0.30) else within(0.095, 0.19),
            .wide = if (fast) within(0.004, 0.0054) else within(0.0023, 0.0035),
            .long = if (fast) within(1.35, 1.84) else within(0.84, 1.26),
            .drag = if (fast) within(3.8, 5.4) else within(5.5, 9.5),
            .fall = within(9, 14),
            .filing = if (silver) .silver else .gold,
        });
    }
}

fn embers(at: Vec3, k: f32) void {
    const floor = groundAt(at.x, at.z, at.y);
    const grey = fx_mod.inAir(.{ 0.6, 0.59, 0.58 });

    for (0..few(9 + 7 * k)) |_| {
        spark(.{ .at = at.add(ball().scale(0.05)), .vel = ball().scale(0.7).add(.{ .y = within(0.5, 1.7) }), .floor = floor, .life = within(0.4, 1), .wide = within(0.0016, 0.003), .drag = within(2, 5), .long = 0.8, .fall = within(1.2, 4), .warm = within(0.1, 0.4) });
    }

    for (0..few(4 + 2 * k)) |_| {
        puff(.{ .at = at.add(ball().scale(0.05)), .vel = .{ .x = spread(0.3), .y = within(0.4, 1.1), .z = spread(0.3) }, .life = within(0.45, 0.9), .from = within(0.03, 0.06), .to = within(0.2, 0.4), .tint = grey, .alpha = within(0.2, 0.36), .turn = rand() * 6, .spin = spread(1.2), .cell = @intFromFloat(rand() * 3.99) });
    }
}

fn tear(at: Vec3, way: Vec3, size: f32, life: f32, tint: Rgb) void {
    flash(.{ .at = at, .way = way, .size = size, .life = life, .turn = rand(), .tint = tint });
    flash(.{ .at = at.add(way.scale(within(-0.16, 0.2) * size)), .way = way.add(ball().scale(1.1)).normalize(), .size = size * within(0.35, 0.6), .life = life * within(0.6, 1), .turn = rand(), .tint = tint });
}

fn slideOf(to: u8, way: Vec3) Vec3 {
    var out = way;

    if (swordanim.blade(to)) |b| {
        if (b.shield) |held| {
            const face = if (held.face.dot(way) > 0) held.face.neg() else held.face;

            out = way.sub(face.scale(way.dot(face))).add(face.scale(0.3));
        } else {
            const along = b.tip.sub(b.hilt).normalize();

            out = way.scale(0.7).add(along.scale(if (way.dot(along) < 0) -0.65 else 0.65));
        }
    }

    out = out.sub(seen.forward.scale(out.dot(seen.forward) * 0.75));
    out.y *= 0.7;

    return if (out.length() < 0.15) seen.right.scale(if (rand() < 0.5) -1 else 1) else out.normalize();
}

fn contact(at: Vec3, slide: Vec3, k: f32, tint: Rgb) void {
    const size = 0.17 + 0.17 * k;

    flash(.{ .at = at, .way = slide, .size = size * 0.76, .life = 0.073, .turn = 0.5, .tint = tint });
    line(.{ .at = at, .way = slide, .reach = size * 1.14, .wide = 0.010 + 0.006 * k, .open = 0.018, .life = 0.084 + 0.024 * k, .tint = tint, .hot = 0.92, .front = 0.027 });
    glow(.{ .at = at, .tint = mix3(tint, hot_white, 0.32), .power = 0.42 + 0.78 * k, .reach = 1.7 + k, .life = 0.12 + 0.045 * k, .hold = 0.018 });
}

fn kicked(way: Vec3, k: f32) void {
    push.yaw += -way.dot(seen.right) * 0.012 * k;
    push.pitch += way.dot(seen.up) * 0.010 * k;
    push.roll += -way.dot(seen.right) * 0.012 * k;
    push.back += -0.035 * k;
}

const Soil = enum { grass, snow, sand, stone, wood };

fn soilAt(p: Vec3) Soil {
    return switch (audio.surfaceAt(p)) {
        .grass => .grass,
        .snow => .snow,
        .sand => .sand,
        .wood => .wood,
        .stone, .metal => if (terrain.current == .alpine) .snow else .stone,
    };
}

fn dusty(soil: Soil) Rgb {
    const base: Rgb = switch (soil) {
        .grass => .{ 0.52, 0.49, 0.37 },
        .snow => .{ 0.93, 0.96, 1 },
        .sand => times(fx_mod.dustColor(), 1.0 / 255.0),
        .stone => .{ 0.62, 0.6, 0.56 },
        .wood => .{ 0.55, 0.46, 0.35 },
    };

    return fx_mod.inAir(base);
}

fn ground(at: Vec3, way: Vec3, k: f32, count: f32) void {
    const y = groundAt(at.x, at.z, at.y);
    const foot: Vec3 = .{ .x = at.x, .y = y + 0.03, .z = at.z };
    const soil = soilAt(foot);
    const tint = dusty(soil);
    const wet = seen.rain > 0;
    const thick: f32 = switch (soil) {
        .snow => 0.6,
        .sand => 0.46,
        .grass => 0.26,
        .stone => 0.3,
        .wood => 0.2,
    };

    if (!wet) {
        for (0..few(count * 0.5)) |_| {
            const out = way.scale(within(0.3, 1.5)).add(.{ .x = spread(0.7), .y = within(0.15, 0.7), .z = spread(0.7) }).scale(0.8 + k);

            puff(.{ .at = foot.add(.{ .x = spread(0.12), .y = 0.03, .z = spread(0.12) }), .vel = out, .life = within(0.35, 0.8), .from = within(0.08, 0.16), .to = within(0.35, 0.75) * (0.7 + 0.6 * k), .floor = y, .tint = tint, .alpha = thick * within(0.55, 1), .turn = rand() * std.math.tau, .spin = spread(1.4), .cell = @intFromFloat(rand() * 3.99) });
        }
    }

    for (0..few(count * 1.4)) |_| {
        const out = way.scale(within(0.4, 2.4)).add(.{ .x = spread(1.3), .y = within(0.8, 2.6), .z = spread(1.3) }).scale(0.7 + 0.6 * k);
        const from = foot.add(.{ .x = spread(0.14), .z = spread(0.14) });

        if (wet and rand() < 0.7) {
            bit(.{ .kind = .drop, .at = from, .vel = out.scale(1.25), .life = within(0.3, 0.6), .size = within(0.008, 0.018), .tint = fx_mod.inAir(.{ 0.8, 0.88, 0.95 }), .floor = y, .drag = 0.6 });
            continue;
        }

        switch (soil) {
            .grass, .wood => bit(.{ .kind = .leaf, .at = from, .vel = out, .life = within(0.8, 1.7), .size = within(0.018, 0.045), .tint = fx_mod.inAir(if (rand() < 0.45) .{ within(0.26, 0.4), within(0.36, 0.5), 0.16 } else .{ within(0.45, 0.68), within(0.3, 0.42), 0.14 }), .turn = rand() * 6, .spin = spread(9), .tilt = rand() * 6, .floor = y, .drag = 3.4, .fall = 4.2 }),
            .snow => bit(.{ .kind = .flake, .at = from, .vel = out, .life = within(0.35, 0.8), .size = within(0.012, 0.042), .tint = fx_mod.inAir(.{ 0.96, 0.98, 1 }), .turn = rand() * 6, .spin = spread(8), .tilt = rand() * 6, .floor = y, .drag = 1.6 }),
            else => bit(.{ .kind = .chip, .at = from, .vel = out, .life = within(0.4, 0.9), .size = within(0.007, 0.022), .tint = times(tint, within(0.45, 0.85)), .turn = rand() * 6, .spin = spread(14), .tilt = rand() * 6, .floor = y, .drag = 0.7 }),
        }
    }
}

fn cloth(at: Vec3, way: Vec3, k: f32) void {
    const tint = fx_mod.inAir(.{ 0.66, 0.6, 0.52 });

    for (0..few(4 + 3 * k)) |_| {
        puff(.{ .at = at.add(ball().scale(0.035)), .vel = way.scale(within(0.55, 1.7)).add(ball().scale(0.4)), .life = within(0.14, 0.29), .from = 0.035, .to = within(0.13, 0.23) * (0.8 + 0.4 * k), .tint = tint, .alpha = within(0.16, 0.29), .turn = rand() * 6, .spin = spread(2), .cell = @intFromFloat(rand() * 3.99) });
    }

    for (0..few(7 + 9 * k)) |_| {
        bit(.{ .kind = if (rand() < 0.5) .thread else .sliver, .at = at, .vel = way.scale(within(1, 4.2)).add(ball().scale(1.5)), .life = within(0.3, 0.75), .size = within(0.01, 0.026), .tint = times(tint, within(0.35, 0.9)), .turn = rand() * 6, .spin = spread(12), .tilt = rand() * 6, .floor = groundAt(at.x, at.z, at.y), .drag = 4.2, .fall = 4 });
    }
}

fn splinters(at: Vec3, way: Vec3, count: f32) void {
    const floor = groundAt(at.x, at.z, at.y);

    for (0..few(count)) |_| {
        const metal = rand() < 0.4;

        bit(.{ .kind = .sliver, .at = at.add(ball().scale(0.14)), .vel = way.scale(within(0.5, 3.6)).add(ball().scale(2.6)).add(.{ .y = 1.4 }), .life = within(0.7, 1.5), .size = within(0.018, 0.06), .tint = fx_mod.inAir(if (metal) .{ 0.55, 0.57, 0.6 } else .{ within(0.4, 0.6), within(0.27, 0.36), 0.18 }), .turn = rand() * 6, .spin = spread(18), .tilt = rand() * 6, .floor = floor, .drag = 0.9, .hot = if (metal) 0.5 else 0 });
    }
}

const ShieldFrame = struct { at: Vec3, x: Vec3, y: Vec3, z: Vec3 };

fn shieldFrame(slot: u8) ?ShieldFrame {
    if (slot >= slots) return null;

    const b = swordanim.blade(slot) orelse return null;
    const s = b.shield orelse return null;
    const z = s.face.normalize();
    const x = s.up.cross(z).normalize();

    return .{ .at = s.at, .x = x, .y = z.cross(x), .z = z };
}

pub fn shieldDepth(kind: ShieldKind, x: f32, y: f32) f32 {
    return switch (kind) {
        .round => dome(x, y, 0.62, 0.085),
        .tall => 0.075 - x * x * 0.62 - @max(0, y * y - 0.09) * 0.12,
        .buckler => dome(x, y, 0.42, 0.075),
    };
}

fn dome(x: f32, y: f32, radius: f32, top: f32) f32 {
    const r2 = x * x + y * y;

    return top - (radius - @sqrt(@max(0.0001, radius * radius - r2)));
}

fn onPlate(slot: u8, f: ShieldFrame, at: Vec3) [2]f32 {
    const kind = worn[slot];
    const half: [2]f32 = switch (kind) {
        .round => .{ 0.27, 0.27 },
        .tall => .{ 0.22, 0.38 },
        .buckler => .{ 0.15, 0.15 },
    };
    const rel = at.sub(f.at);
    var x = std.math.clamp(rel.dot(f.x), -half[0], half[0]);
    var y = std.math.clamp(rel.dot(f.y), -half[1], half[1]);
    const r = @sqrt(x * x + y * y);

    if (kind != .tall and r > half[0]) {
        x *= half[0] / r;
        y *= half[0] / r;
    }

    return .{ x, y };
}

pub fn guardPoint(slot: u8, at: Vec3) Vec3 {
    const f = shieldFrame(slot) orelse return at;
    const xy = onPlate(slot, f, at);
    const p = f.at.add(f.x.scale(xy[0])).add(f.y.scale(xy[1])).add(f.z.scale(shieldDepth(worn[slot], xy[0], xy[1])));

    return if (p.distance(at) < 0.4) p else at;
}

fn dent(slot: u8, at: Vec3, way: Vec3, k: f32) void {
    const f = shieldFrame(slot) orelse return;
    const xy = onPlate(slot, f, at);

    dents[slot][dent_at[slot]] = .{ .x = xy[0], .y = xy[1], .turn = std.math.atan2(way.dot(f.y), way.dot(f.x)) + spread(0.3), .long = within(0.1, 0.17) + 0.09 * k, .age = 0, .hard = k };
    dent_at[slot] = (dent_at[slot] + 1) % 6;
}

fn bodyOf(slot: u8) ?Vec3 {
    const v = swordmode.view(slot) orelse return null;

    return v.pos;
}

fn facing(from: u8, to: u8, else_way: Vec3) Vec3 {
    const a = bodyOf(from) orelse return else_way;
    const b = bodyOf(to) orelse return else_way;
    const d = (Vec3{ .x = b.x - a.x, .z = b.z - a.z });

    return if (d.length() < 0.05) else_way else d.normalize();
}

fn airOf() ?Air {
    const wet = seen.rain > 0;

    return switch (terrain.current) {
        .japan => if (wet) null else .{ .count = drift_cap * 5 / 7, .cell = cells.petal, .small = 0.024, .big = 0.04, .fall = 0.55, .sway = 0.5, .wind = 0.35, .alpha = 0.95, .tint = .{ .{ 1, 0.7, 0.8 }, .{ 1, 0.88, 0.92 } } },
        .alpine => .{ .count = drift_cap, .cell = cells.soft, .small = 0.011, .big = 0.025, .fall = 0.75, .sway = 0.3, .wind = 0.5, .alpha = 0.85, .flat = false, .tint = .{ .{ 0.9, 0.94, 1 }, .{ 1, 1, 1 } } },
        .desert => if (wet) null else .{ .count = drift_cap * 3 / 7, .cell = cells.soft, .small = 0.007, .big = 0.015, .fall = 0.05, .sway = 0.2, .wind = 0.7, .alpha = 0.5, .flat = false, .tint = .{ .{ 1, 0.84, 0.6 }, .{ 1, 0.92, 0.76 } } },
        .forest, .islands => if (wet) null else .{ .count = drift_cap / 6, .cell = cells.leaf, .small = 0.03, .big = 0.05, .fall = 0.6, .sway = 0.7, .wind = 0.4, .alpha = 1, .tint = .{ .{ 0.36, 0.44, 0.16 }, .{ 0.7, 0.5, 0.2 } } },
        else => null,
    };
}

fn blow(at: Vec3, way: Vec3, reach: f32, k: f32) void {
    for (&drifts) |*d| {
        const from = d.at.sub(at);
        const far = from.length();

        if (far > reach) continue;

        const power = k * (1 - far / reach);

        d.vel = d.vel.add(way.scale(power)).add(from.scale(power * 0.5 / @max(0.2, far))).add(.{ .y = power * 0.55 });
    }
}

fn wrapped(x: f32, mid: f32, half: f32) f32 {
    return mid - half + @mod(x - mid + half, half * 2);
}

fn drift(step: f32) void {
    const air = airOf() orelse return;
    const mid = seen.eye.add(seen.forward.scale(4.5));

    if (!drifting) {
        drifting = true;

        for (&drifts) |*d| d.* = .{ .at = mid.add(.{ .x = spread(7.5), .y = spread(3.2), .z = spread(7.5) }), .size = rand(), .turn = rand() * std.math.tau, .tone = rand() };
    }

    const calm = @exp(-1.8 * step);

    for (drifts[0..air.count], 0..) |*d, i| {
        const beat = clock * (0.7 + 0.8 * d.tone) + @as(f32, @floatFromInt(i)) * 1.7;

        d.vel = d.vel.scale(calm);
        d.at.x = wrapped(d.at.x + (d.vel.x + air.wind + air.sway * @sin(beat)) * step, mid.x, 7.5);
        d.at.y = wrapped(d.at.y + (d.vel.y - air.fall * (0.7 + 0.6 * d.tone) + air.sway * 0.3 * @sin(beat * 1.9)) * step, mid.y, 3.2);
        d.at.z = wrapped(d.at.z + (d.vel.z + air.wind * 0.4 + air.sway * @cos(beat * 0.8)) * step, mid.z, 7.5);
        d.turn += (1.1 + 2.2 * d.tone + d.vel.length() * 2) * step;
    }
}

fn drawDrift() void {
    const air = airOf() orelse return;

    if (!drifting) return;

    const mid = seen.eye.add(seen.forward.scale(4.5));

    for (drifts[0..air.count]) |d| {
        const to = d.at.sub(seen.eye);
        const depth = to.dot(seen.forward);

        if (depth < 1.5) continue;

        const off = d.at.sub(mid);
        const edge = @max(@abs(off.x) / 7.5, @max(@abs(off.y) / 3.2, @abs(off.z) / 7.5));
        const a = air.alpha * smooth(1.5, 2.6, depth) * (1 - smooth(0.82, 1, edge));

        if (a < 0.02) continue;

        const size = air.small + (air.big - air.small) * d.size;
        const tint = mix3(fx_mod.inAir(mix3(air.tint[0], air.tint[1], d.tone)), mix3(air.tint[0], air.tint[1], d.tone), 0.3);

        if (!air.flat) {
            const half = @max(size, depth * 0.0014);

            facingQuad(air.cell, d.at, half, 0, .{ .tint = tint, .gain = a * size / half, .cover = a * size / half });
            continue;
        }

        const flip = @cos(d.turn * 1.3 + d.tone * 6);
        const x = seen.right.scale(@cos(d.turn)).add(seen.up.scale(@sin(d.turn))).scale(size);
        const y = seen.up.scale(@cos(d.turn)).sub(seen.right.scale(@sin(d.turn))).scale(size * (0.35 + 0.65 * @abs(flip)));

        quad(air.cell, .{ d.at.sub(x).add(y), d.at.add(x).add(y), d.at.add(x).sub(y), d.at.sub(x).sub(y) }, .{ .tint = times(tint, 0.86 + 0.14 * flip), .gain = a, .cover = a });
    }
}

fn halt(seconds: f32) void {
    pause = @max(pause, seconds);
}

fn darken(at: Vec3, k: f32, seconds: f32) void {
    shade_at = at;
    shade_want = k;
    shade_left = seconds;
}

fn visibleSteel(g: *const Game, e: room.Event) Vec3 {
    const mine = swordmode.you;
    if ((e.by != mine and e.to != mine) or !swordmode.firstPerson()) return e.at;
    if (e.kind != .clash and shieldFrame(e.by) != null) return e.at;
    const held = displayBlade(g, mine) orelse return e.at;
    const body = swordanim.blade(mine) orelse return e.at;
    const axis = body.tip.sub(body.hilt);
    const along = std.math.clamp(e.at.sub(body.hilt).dot(axis) / @max(0.01, axis.dot(axis)), 0.23, 0.96);
    const projected = held.hilt.lerp(held.tip, along);
    const other = if (e.by == mine) e.to else e.by;
    const foe = swordanim.blade(other) orelse return projected;
    const eye = (swordmode.camera(g) orelse return projected).eye;
    const a = foe.hilt.sub(eye);
    const b = foe.tip.sub(eye);
    const plane = a.cross(b);
    const delta = held.tip.sub(held.hilt);
    const den = plane.dot(delta);
    if (@abs(den) < 0.0001) return projected;
    const t = plane.dot(eye.sub(held.hilt)) / den;
    if (t < 0.15 or t > 1) return projected;
    const p = held.hilt.add(delta.scale(t));
    const ray = p.sub(eye);
    return if (a.cross(ray).dot(plane) >= 0 and ray.cross(b).dot(plane) >= 0) p else projected;
}

pub fn event(g: *Game, e: room.Event) void {
    const k = math.clamp01(e.strength);
    const way = if (e.dir.length() < 0.1) Vec3{ .y = -1 } else e.dir.normalize();
    const mine = swordmode.you;
    const near = e.by == mine or e.to == mine;
    const felt: f32 = if (near) 1 else 0.25;

    if (e.kind == .clash or e.kind == .block or e.kind == .perfect) {
        const strength: f32 = if (e.kind == .perfect) 1 else if (e.kind == .clash) 0.88 else 0.49 + 0.26 * k;
        if (e.to < slots) contacts[e.to] = .{ .at = e.at, .age = 0, .strength = strength };
        if (e.by < slots and (e.kind == .clash or shieldFrame(e.by) == null))
            contacts[e.by] = .{ .at = e.at, .age = 0, .strength = strength };
    }

    switch (e.kind) {
        .swing => {},
        .warn => if (e.by < slots) {
            warnings[e.by].age = 0;
        },
        .clash => {
            const slide = slideOf(e.to, way);
            const point = visibleSteel(g, e);

            contact(point, slide, 0.55 + 0.4 * k, gold);
            const reverse = slide.neg().add(.{ .y = 0.32 }).normalize();
            filings(point, slide, 10 + 6 * k, 11.8, false);
            filings(point, reverse, 6, 7.6, false);
            fan(point, slide, 34 + 17 * k, 9.2, 0.54, 0.02);
            fan(point, reverse, 16, 6.4, 0.67, 0.11);
            embers(point, k);
            kicked(way, 0.8 * felt);
            halt(0.09);
        },
        .perfect => {
            const face = facing(e.by, e.to, way);
            const slide = slideOf(e.by, way);
            const front = visibleSteel(g, e).add(face.scale(0.025));

            const across = seen.forward.cross(slide).normalize();
            const deflect = slide.scale(0.32).add(across.scale(if (across.y < 0) -0.82 else 0.82)).add(face.scale(0.22)).normalize();
            const frost: Rgb = .{ 0.23, 0.78, 1 };
            contact(front, slide, 1.05, frost);
            line(.{ .at = front, .way = deflect, .reach = 0.29, .wide = 0.012, .open = 0.025, .life = 0.135, .tint = frost, .hot = 0.76, .front = 0.026 });
            filings(front, deflect, 14, 11.7, true);
            filings(front, slide, 12, 10.3, false);
            filings(front, slide.neg(), 8, 8.1, true);
            fan(front, slide, 42, 9.4, 0.58, 0);
            fan(front, slide.neg().add(.{ .y = 0.3 }).normalize(), 20, 6, 0.72, 0.1);
            embers(front, 1);
            dent(e.by, e.at, way, 1);
            kicked(way, 1.1 * felt);
            halt(0.11);
            slow = @max(slow, 0.33);
            glow(.{ .at = e.at, .tint = frost, .power = 0.34, .reach = 2.6, .life = 0.26, .hold = 0.042 });

            if (near) {
                zoom_left = 0.36;
                darken(e.at, 0.5, 0.34);
            }

            if (bodyOf(e.to)) |foe| ground(foe, face, 0.7, 9);
            if (bodyOf(e.by)) |me| ground(me, face.neg(), 0.4, 6);
        },
        .block => {
            const on_shield = shieldFrame(e.by) != null;
            const back = facing(e.by, e.to, way);
            const front = visibleSteel(g, e).add(back.scale(0.025));

            const slide = slideOf(e.by, way);

            contact(front, slide, 0.3 + 0.45 * k, gold);
            filings(front, slide, 6, 7.9, false);
            fan(front, slide, 18 + 17 * k, 7.2, 0.65, 0.04);
            fan(front, slide.neg().add(.{ .y = -0.38 }).normalize(), 12, 4.2, 0.94, 0.13);
            if (on_shield) dent(e.by, e.at, way, k);
            kicked(way, 0.6 * felt);
            halt(0.05);
            if (bodyOf(e.by)) |me| ground(me, back.neg(), 0.25 + 0.5 * k, 6);
        },
        .hit => {
            const foe = facing(e.to, e.by, way);
            const at = e.at.add(foe.scale(0.068));
            const cut = way.sub(seen.forward.scale(way.dot(seen.forward)));
            const axis = if (cut.length() > 0.13) cut.normalize() else seen.up;
            line(.{ .at = at, .way = axis, .reach = 0.088 + 0.12 * k, .wide = 0.011, .open = 0.012, .life = 0.074, .tint = .{ 1, 0.47, 0.18 }, .hot = 0.63, .front = 0.018 });
            cloth(at, way.add(foe.scale(0.4)).normalize(), 0.5 + 0.65 * k);
            kicked(way, (0.5 + 0.4 * k) * felt);
            halt(0.062);
        },
        .bash => {
            tear(e.at, seen.up, 0.24, 0.045, .{ 1, 0.84, 0.62 });
            cloth(e.at, way, 0.8);
            glow(.{ .at = e.at, .tint = gold, .power = 0.5, .reach = 1.8, .life = 0.14 });
            kicked(way, 0.8 * felt);
            halt(0.05);
            if (bodyOf(e.to)) |foe| ground(foe, way, 0.5, 8);
        },
        .broken => {
            tear(e.at, slideOf(e.to, way), 0.42, 0.055, amber);
            splinters(e.at, way, 40);
            fan(e.at, way, 34, 8, 0.9, 0.2);
            glow(.{ .at = e.at, .tint = amber, .power = 0.9, .reach = 2.8, .life = 0.24 });
            kicked(way, 1.2 * felt);
            halt(0.12);
            if (bodyOf(e.to)) |foe| ground(foe, way, 0.9, 14);
        },
        .finisher => {
            const last = k > 0.85;
            const feet = bodyOf(e.to) orelse e.at;
            const on: Vec3 = .{ .x = feet.x, .y = e.at.y, .z = feet.z };

            line(.{ .at = on, .way = way, .reach = if (last) 1.5 else 0.9, .wide = if (last) 0.012 else 0.008, .life = if (last) 0.3 else 0.16, .open = 0.035, .tint = .{ 1, 0.86, 0.72 }, .hot = 1, .front = 0.12 });
            tear(on, way, if (last) 0.36 else 0.24, 0.05, gold);
            cloth(on, way, 1);
            fan(on, way, if (last) 90 else 40, 9, 0.7, 0.08);
            glow(.{ .at = on, .tint = hot_white, .power = 1, .reach = 3, .life = 0.3 });
            darken(on, if (last) 0.9 else 0.8, if (last) 0.6 else 0.75);
            kicked(way, 1 * felt);
            halt(0.13);
            slow = @max(slow, @as(f32, if (last) 0.4 else 0.2));
            if (last) if (bodyOf(e.to)) |foe| ground(foe, way, 1, 16);
        },
        .wall => {
            const from = e.at.sub(way.scale(0.3));
            const hit = movement.raycast(shared.world.pieces, from, way, 0.9);
            const normal = if (hit) |h| h.normal else way.neg();
            const at = if (hit) |h| from.add(way.scale(h.t)) else e.at;
            const along = way.sub(normal.scale(way.dot(normal)));

            contact(at, if (along.length() > 0.1) along.normalize() else sideOf(normal), 0.2, gold);
            fan(at.add(normal.scale(0.03)), along.add(normal.scale(0.8)).normalize(), 28, 7, 0.7, 0.15);
            mark(.{ .at = at, .normal = normal, .way = if (along.length() > 0.1) along.normalize() else sideOf(normal), .long = within(0.28, 0.5), .life = 24, .hot = 1 });
            kicked(way, 0.45 * felt);
            for (0..few(6)) |_| bit(.{ .kind = .chip, .at = at, .vel = normal.scale(within(0.8, 2.6)).add(ball().scale(1.2)), .life = within(0.4, 0.9), .size = within(0.008, 0.024), .tint = times(dusty(.stone), within(0.5, 0.9)), .turn = rand() * 6, .spin = spread(14), .tilt = rand() * 6, .floor = groundAt(at.x, at.z, at.y), .drag = 0.8 });
        },
        .slip => {
            if (bodyOf(e.to)) |me| ground(me, way, 0.35, 7);
            if (near) slow = @max(slow, 0.16);
        },
        .land => {
            ground(e.at, .{}, 0.4 + 0.7 * k, 12 + 8 * k);
            blow(e.at, .{ .y = 0.6 }, 2.4, 1.6 + 1.8 * k);
            push.pitch += -0.012 * k * felt;
        },
        .step => ground(e.at, way.neg(), k, 6),
        .fall => ground(e.at, way, 0.9, 16),
        .round => {},
    }

    sound(e, k);
}

fn sound(e: room.Event, k: f32) void {
    switch (e.kind) {
        .swing => audio.cue(if (k > 0.5) .sword_heave else .sword_swing, e.at, 0.4 + 0.45 * k, 1.12 - 0.22 * k),
        .warn => audio.cue(.sword_draw, e.at, 0.65, 0.9),
        .clash => audio.cue(.sword_clash, e.at, 1, within(0.95, 1.06)),
        .perfect => audio.cue(.sword_ring, e.at, 1.15, 1),
        .block => {
            const on_shield = shieldFrame(e.by) != null;

            audio.cue(if (on_shield) .shield_hit else .sword_clash, e.at, 0.65 + 0.35 * k, 1.04 - 0.12 * k);
        },
        .hit => audio.cue(.sword_body, e.at, 0.7 + 0.3 * k, 1.05 - 0.15 * k),
        .bash => audio.cue(.shield_hit, e.at, 1, 0.8),
        .broken => audio.cue(.shield_break, e.at, 1.1, 1),
        .finisher => {
            audio.cue(.sword_body, e.at, 1, 0.86);
            audio.cue(if (k > 0.85) .sword_heave else .sword_swing, e.at, 0.9, 0.85);
        },
        .wall => audio.cue(.sword_clash, e.at, 0.6, 1.12),
        .slip => audio.cue(.sword_cloth, e.at, 0.7, 1.1),
        .step => audio.cue(.sword_cloth, e.at, 0.4, 1),
        .fall => audio.cue(.sword_cloth, e.at, 0.9, 0.8),
        .land, .round => {},
    }
}

pub fn kick(g: *const Game) Kick {
    _ = g;

    var out = push;

    out.back -= 0.3 * zoom;

    return out;
}

pub fn lit(at: Vec3) ?[2]Rgb {
    var way: Vec3 = .{};
    var sum: Rgb = .{ 0, 0, 0 };

    for (glows) |b| {
        const power = lampPower(b);

        if (power <= 0.01) continue;

        const d = b.at.sub(at.add(.{ .y = 1.1 }));
        const far = d.length();

        if (far > b.reach * 1.6) continue;

        const k = power * 1.82 / (1 + far * far * 1.3);

        way = way.add(d.scale(k / @max(far, 0.1)));
        for (&sum, b.tint) |*s, c| s.* += c * c * k;
    }

    if (@max(sum[0], sum[1], sum[2]) < 0.01 or way.dot(way) < 1e-8) return null;

    const n = way.normalize();

    return .{ .{ n.x, n.y, n.z }, sum };
}

fn lampPower(b: Glow) f32 {
    if (b.life <= 0) return 0;
    if (b.age < b.hold) return b.power;

    const k = 1 - math.clamp01((b.age - b.hold) / @max(0.01, b.life - b.hold));

    return b.power * k * k;
}

pub fn update(g: *Game, dt: f32) void {
    const real = @min(dt, 0.05);

    clock += real;
    pause = @max(0, pause - real);
    if (pause <= 0) slow = @max(0, slow - real);

    const pace: f32 = if (pause > 0) 0.3 else if (slow > 0) 0.38 else 1;
    const step = real * pace;

    const calm = @exp(-real * 13);

    push.yaw *= calm;
    push.pitch *= calm;
    push.roll *= calm;
    push.back *= calm;

    zoom_left = @max(0, zoom_left - real);
    zoom += ((if (zoom_left > 0) @as(f32, 1) else 0) - zoom) * (1 - @exp(-real * (if (zoom_left > 0) @as(f32, 16) else 7)));

    shade_left = @max(0, shade_left - real);
    const want: f32 = if (shade_left > 0) shade_want else 0;
    shade += (want - shade) * (1 - @exp(-real * (if (want > shade) @as(f32, 22) else 8)));

    const spark_step = @max(step, real * 0.86);
    for (&sparks) |*s| {
        if (s.age >= s.life) continue;

        s.age += spark_step;
        if (s.age < 0) continue;

        const elapsed = @min(s.age, spark_step);
        s.since += elapsed;
        s.vel = s.vel.scale(@exp(-s.drag * elapsed));
        s.vel.y -= s.fall * elapsed;
        s.at = s.at.add(s.vel.scale(elapsed));

        if (s.at.y < s.floor + 0.012 and s.vel.y < 0) {
            s.at.y = s.floor + 0.012;
            s.vel = .{ .x = s.vel.x * within(0.4, 0.75) + spread(0.5), .y = -s.vel.y * within(0.22, 0.46), .z = s.vel.z * within(0.4, 0.75) + spread(0.5) };
            s.bounced += 1;
            s.since = 0;
            s.wide *= 0.85;

            if (s.bounced == 1) {
                s.life = @max(s.life, s.age + within(0.16, 0.34));
            } else {
                s.age = @max(s.age, s.life - 0.07);
            }
        }
    }

    for (&puffs) |*p| {
        if (p.age >= p.life) continue;

        p.age += step;
        p.vel = p.vel.scale(@exp(-3.4 * step));
        p.at = p.at.add(p.vel.scale(step));
        p.turn += p.spin * step;
    }

    for (&bits) |*b| {
        if (b.age >= b.life) continue;

        b.age += step;
        b.vel = b.vel.scale(@exp(-b.drag * step));
        b.vel.y -= b.fall * step;
        b.at = b.at.add(b.vel.scale(step));
        b.turn += b.spin * step;

        if (b.at.y < b.floor + 0.008 and b.vel.y < 0) {
            b.at.y = b.floor + 0.008;
            b.vel = .{ .x = b.vel.x * 0.45, .y = if (b.kind == .drop) 0 else -b.vel.y * 0.28, .z = b.vel.z * 0.45 };
            b.spin *= 0.3;
            if (b.kind == .drop) b.age = b.life;
        }
    }

    for (&lines) |*l| {
        if (l.late > 0) l.late -= step else l.age += real;
    }

    for (&contacts) |*c| c.age += real;
    for (&flashes) |*f| f.age += real;
    for (&glows) |*b| b.age += real;
    for (&marks) |*m| m.age += step;

    for (&dents) |*row| {
        for (row) |*d| d.age += step;
    }

    for (0..slots) |i| follow(g, @intCast(i), real, step);

    drift(step);
}

pub fn clearSweep(slot: u8) void {
    trails[slot] = .{};
}

// Local camera coordinates. The server and both fighters' contact poses
// keep using the full skeleton. Use the same attack windows for the wrists.
const Grip = struct {
    at: Vec3 = .{ .x = 0.268, .y = -0.256, .z = 0.515 },
    axis: Vec3 = .{ .x = -0.105, .y = 0.975, .z = 0.18 },
    shield: f32 = 0,

    fn blend(a: Grip, b: Grip, t: f32) Grip {
        return .{ .at = a.at.lerp(b.at, t), .axis = a.axis.lerp(b.axis, t), .shield = std.math.lerp(a.shield, b.shield, t) };
    }
};

fn gripAt(kit: room.Kit, act: room.Act, t: f32) Grip {
    const rest: Grip = .{};
    if (act.guards() or act == .bash) {
        const lunge: f32 = if (act == .bash) @sin(math.clamp01(t / 0.36) * std.math.pi) else 0;
        if (kit == .shield) return .{ .at = vec(0.29, -0.18, 0.51), .shield = 1 + 0.39 * lunge };
        return .{ .at = vec(0.225, -0.084, 0.54 + 0.1 * lunge), .axis = vec(-0.94, 0.225, 0.235) };
    }
    const overhead = act == .heavy or act == .jumpcut or act == .charge;
    const raised: Grip = .{ .at = vec(0.305, 0.135, 0.48), .axis = vec(0.32, 0.9, 0.34) };
    if (act == .charge) return raised;
    if (!act.cuts()) return rest;
    const spec = room.spec(kit, act);
    const swing = smooth(spec.open - 0.079, spec.close + 0.043, t);
    const through = 4 * swing * (1 - swing);
    const back = smooth(spec.close + 0.045, spec.end, t);
    if (act == .thrust) {
        const point: Grip = .{ .at = vec(0.115, -0.155, 0.39 + 0.28 * swing), .axis = vec(-0.115, -0.04, 0.99) };
        return point.blend(rest, back);
    }
    if (overhead) {
        const down: Grip = .{ .at = vec(0.09, -0.255, 0.61), .axis = vec(-0.22, -0.52, 0.82) };
        var pose = raised.blend(down, swing);
        pose.axis.z += 0.45 * through;
        return pose.blend(rest, back);
    }
    const side: f32 = if (act == .light2 or act == .counter) -1 else 1;
    const rise: f32 = if (act == .light3) -0.36 else if (act == .light4) 0.52 else 0.23;
    const across = 1 - 2 * swing;
    const dir = across * side;
    const arc_lift: f32 = if (act == .light3) -0.144 else 0.155;
    const slice_pose: Grip = .{
        .at = vec(0.077 + 0.239 * dir, -0.131 + 0.24 * rise * across, 0.49 + 0.142 * through),
        .axis = vec(0.92 * dir - 0.095, rise * across + 0.04 + arc_lift * through, 0.38 + 0.62 * through),
    };
    return slice_pose.blend(rest, back);
}

pub fn displayBlade(g: *const Game, slot: u8) ?swordanim.Blade {
    const b = swordanim.blade(slot) orelse return null;
    if (slot != swordmode.you or !swordmode.firstPerson()) return b;
    const v = swordmode.view(slot) orelse return b;
    const cam = swordmode.camera(g) orelse return b;
    const x = cam.right;
    const y = cam.up;
    const z = cam.forward;
    const blend = smooth(0, if (v.act.cuts()) @as(f32, 0.105) else 0.145, v.since);
    const now = gripAt(v.kit, v.act, v.t);
    const pose = if (blend < 1) gripAt(v.kit, v.prev, v.prev_t).blend(now, blend) else now;
    const stride = math.clamp01(v.speed * 0.22);
    const float_y = 0.006 * @sin(g.time * 2.6) + 0.012 * stride * @sin(g.bob);
    const hilt = cam.eye.add(x.scale(pose.at.x + 0.01 * stride * @cos(g.bob))).add(y.scale(pose.at.y + float_y)).add(z.scale(pose.at.z));
    const direction = x.scale(pose.axis.x).add(y.scale(pose.axis.y)).add(z.scale(pose.axis.z)).normalize();
    // Rotate the cutting edge with the blade, including through a thrust.
    const edge = z.sub(x.scale(0.4));
    const rotated = edge.sub(direction.add(y).scale(edge.dot(direction) / (1 + y.dot(direction))));
    const lift = pose.shield;
    return .{ .hilt = hilt, .tip = hilt.add(direction.scale(v.kit.blade())), .edge = rotated, .shield = if (b.shield != null) .{ .at = cam.eye.sub(x.scale(0.39 - 0.20 * lift)).sub(y.scale(0.35 - 0.21 * lift)).add(z.scale(0.54 + 0.16 * lift)), .face = z.add(x.scale(-0.28)).normalize(), .up = y } else null };
}

fn strikingPoint(b: swordanim.Blade, weapon: u8) Vec3 {
    if (weapon != 3 and weapon != 5) return b.tip;
    const shaft = b.tip.sub(b.hilt).normalize();
    const edge = b.edge.sub(shaft.scale(b.edge.dot(shaft))).normalize();
    return if (weapon == 3) b.hilt.add(shaft.scale(0.922)).add(edge.scale(0.193)) else b.hilt.add(shaft.scale(1.246)).add(edge.scale(0.224));
}

fn follow(g: *Game, slot: u8, real: f32, step: f32) void {
    const t = &trails[slot];
    const w = &warnings[slot];

    w.age += real;
    t.contact = contacts[slot];

    const v = swordmode.view(slot) orelse {
        t.* = .{};
        w.on = 0;

        return;
    };
    const b = displayBlade(g, slot) orelse {
        t.* = .{};
        return;
    };
    const weapon = swordmode.steelOf(slot);
    const sweep = if (v.act.cuts()) room.spec(v.kit, v.act) else null;
    const active_cut = if (sweep) |span| v.t >= span.open - 0.085 and v.t <= span.close + 0.063 else room.cutting(v.kit, v.act, v.t);
    const cutting = active_cut or (v.act == .finisher and ((v.t > 0.57 and v.t < 0.78) or (v.t > 1.04 and v.t < 1.27)));

    w.on += ((if (v.red and (v.act == .charge or v.act == .heavy)) @as(f32, 1) else 0) - w.on) * (1 - @exp(-real * 18));

    if (cutting) {
        if (!t.live) t.n = 0;

        t.live = true;
        const id = weapon;

        t.tint = switch (id) {
            2 => ion,
            3 => .{ 1, 0.41, 0.14 },
            4 => gold,
            5 => .{ 1, 0.25, 0.09 },
            6 => arc,
            else => .{ 0.44, 0.77, 1 },
        };
        t.hot = if (id < 2) 0.76 else 0.94;
        t.thick = if (id < 2) 0.29 else 0.38;
        t.wide = switch (v.act) {
            .heavy, .light4, .jumpcut, .finisher => 0.84,
            .thrust => 0.2,
            else => 0.76,
        };
        t.stay = switch (v.act) {
            .heavy, .light4, .jumpcut, .finisher => 0.15,
            else => 0.12,
        };
        if (id == 3 or id == 4 or id == 5) t.wide *= 0.43;
        if (id == 6) t.wide *= 0.65;
    } else t.live = t.live and t.n > 0 and t.contact.age < 0.061 and t.contact.strength > 0;

    for (t.points[0..t.n]) |*p| p.born += if (t.live) step else real;

    while (t.n > 0 and t.points[t.n - 1].born > t.stay) t.n -= 1;

    if (!t.live) return;
    const tip = strikingPoint(b, weapon);
    if (t.n > 0 and t.points[0].tip.distance(tip) < 0.004) return;
    if (t.n == trail_points) t.n -= 1;

    var i = t.n;

    while (i > 0) : (i -= 1) t.points[i] = t.points[i - 1];

    if (t.wide > 0.8 and t.n > 0) blow(b.hilt.lerp(tip, 0.7), tip.sub(t.points[1].tip).normalize(), 1.3, 0.8);

    // Subtract hand travel so running does not paint an arc. Discard
    // corrections that jump the blade across the arena in a single frame.
    var speed: f32 = 0;
    if (t.n > 0) {
        const old = t.points[1];
        const prior_axis = old.tip.sub(old.hilt).normalize();
        const next_axis = tip.sub(b.hilt).normalize();
        if (old.hilt.distance(b.hilt) > 1.15 or prior_axis.dot(next_axis) < -0.75) {
            t.n = 0;
        } else {
            const travel = tip.sub(b.hilt).distance(old.tip.sub(old.hilt));
            const dt = @max(old.born, 0.004);
            speed = smooth(1.7, 9.8, travel / dt);
            if (v.act == .thrust) {
                const reach = b.hilt.sub(old.hilt).scale(1 / dt).sub(v.vel);
                speed = @max(speed, smooth(0.55, 2.1, reach.dot(b.tip.sub(b.hilt).normalize())));
            }
            if (t.n == 1) t.points[1].speed = speed;
        }
    }
    t.points[0] = .{ .hilt = b.hilt, .tip = tip, .speed = speed };
    t.n += 1;
}

fn byte(v: f32) u8 {
    return @intFromFloat(math.clamp01(v) * 255);
}

fn uvOf(c: Cell, u: f32, v: f32) [2]u16 {
    const x = @as(f32, @floatFromInt(c.x)) + 1.5 + u * (@as(f32, @floatFromInt(c.w)) - 3);
    const y = @as(f32, @floatFromInt(c.y)) + 1.5 + v * (@as(f32, @floatFromInt(c.h)) - 3);

    return .{ @intFromFloat(x / sheet * 65535), @intFromFloat(y / sheet * 65535) };
}

const Ink = struct { tint: Rgb, hot: f32 = 0, cover: f32 = 0, gain: f32 = 1, held: bool = false };

fn corner(p: Vec3, uv: [2]u16, ink: Ink) Vertex {
    const e = seen.eye;

    return .{ .at = .{ p.x - e.x, p.y - e.y, p.z - e.z }, .uv = uv, .tint = .{ byte(ink.tint[0]), byte(ink.tint[1]), byte(ink.tint[2]), byte(ink.hot) }, .mode = .{ byte(ink.cover), byte(ink.gain), 255, if (ink.held) 255 else 0 } };
}

fn quad(c: Cell, p: [4]Vec3, ink: Ink) void {
    mixed(c, p, .{ 0, 0, 1, 1 }, ink, ink);
}

fn mixed(c: Cell, p: [4]Vec3, uv: [4]f32, from: Ink, to: Ink) void {
    if (used + 4 > vertices.len) return;

    const v = vertices[used..][0..4];

    v[0] = corner(p[0], uvOf(c, uv[0], uv[1]), from);
    v[1] = corner(p[1], uvOf(c, uv[2], uv[1]), to);
    v[2] = corner(p[2], uvOf(c, uv[2], uv[3]), to);
    v[3] = corner(p[3], uvOf(c, uv[0], uv[3]), from);
    used += 4;
}

fn facingQuad(c: Cell, at: Vec3, half: f32, turn: f32, ink: Ink) void {
    const x = seen.right.scale(@cos(turn) * half).add(seen.up.scale(@sin(turn) * half));
    const y = seen.up.scale(@cos(turn) * half).sub(seen.right.scale(@sin(turn) * half));

    quad(c, .{ at.sub(x).add(y), at.add(x).add(y), at.add(x).sub(y), at.sub(x).sub(y) }, ink);
}

fn ribbon(c: Cell, a: Vec3, b: Vec3, half: f32, ink: Ink) void {
    const way = b.sub(a);
    const s = way.cross(a.sub(seen.eye));
    const long = s.length();

    if (long < 1e-6) return;

    const side = s.scale(half / long);

    quad(c, .{ a.sub(side), b.sub(side), b.add(side), a.add(side) }, ink);
}

fn heatOf(k: f32) Rgb {
    if (k < 0.3) return mix3(.{ 1, 0.8, 0.55 }, .{ 1, 0.54, 0.16 }, k / 0.3);
    if (k < 0.65) return mix3(.{ 1, 0.54, 0.16 }, .{ 1, 0.27, 0.04 }, (k - 0.3) / 0.35);

    return mix3(.{ 1, 0.27, 0.04 }, .{ 0.42, 0.05, 0.01 }, (k - 0.65) / 0.35);
}

fn towardEye(p: Vec3, k: f32) Vec3 {
    return p.lerp(seen.eye, k);
}

fn drawLamps() usize {
    const share: f32 = if (seen.night > 0.5) 0.6 else 0.24;
    const narrow: f32 = if (seen.night > 0.5) 1 else 0.72;

    for (glows) |raw| {
        var b = raw;

        b.reach *= narrow;

        const power = lampPower(b);

        if (power <= 0.02) continue;

        const mid = groundAt(b.at.x, b.at.z, b.at.y);
        const high = @max(0.25, b.at.y - mid);
        const n = lamp_side;

        if (high > b.reach) continue;

        var spots: [(n + 1) * (n + 1)]struct { at: Vec3, k: f32 } = undefined;

        for (0..n + 1) |j| {
            for (0..n + 1) |i| {
                const x = b.at.x + (@as(f32, @floatFromInt(i)) / n * 2 - 1) * b.reach;
                const z = b.at.z + (@as(f32, @floatFromInt(j)) / n * 2 - 1) * b.reach;
                const y = groundAt(x, z, mid + 0.2);
                const dx = x - b.at.x;
                const dz = z - b.at.z;
                const flat = (dx * dx + dz * dz) / (b.reach * b.reach);
                const edge = math.clamp01(1 - flat);
                const d2 = dx * dx + dz * dz + high * high;

                spots[j * (n + 1) + i] = .{ .at = towardEye(.{ .x = x, .y = y, .z = z }, 0.015), .k = share * power * edge * edge * high * @sqrt(high) / (d2 * @sqrt(@sqrt(d2))) * 0.95 };
            }
        }

        const uv = uvOf(cells.flat, 0.5, 0.5);

        for (0..n) |j| {
            for (0..n) |i| {
                const q = [4]usize{ j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i };

                if (used + 4 > vertices.len) return used;
                if (spots[q[0]].k + spots[q[1]].k + spots[q[2]].k + spots[q[3]].k < 0.01) continue;

                for (q) |at| {
                    vertices[used] = corner(spots[at].at, uv, .{ .tint = .{ b.tint[0], b.tint[1] * 0.78, b.tint[2] }, .gain = @min(1, spots[at].k) });
                    used += 1;
                }
            }
        }
    }

    return used;
}

fn warmGround(lamps: usize) void {
    const share: u32 = if (seen.night > 0.5) 34 else 20;

    if (used + lamps > vertices.len) return;

    for (vertices[0..lamps], vertices[used..][0..lamps]) |v, *out| {
        out.* = v;
        out.tint = .{ v.tint[0], @intCast(@as(u32, v.tint[1]) * 3 / 4), @intCast(@as(u32, v.tint[2]) / 2), 0 };
        out.mode = .{ 0, @intCast(@as(u32, v.mode[1]) * share / 255), 255, 0 };
    }

    used += lamps;
}

fn drawPuffs() void {
    for (puffs) |p| {
        if (p.age >= p.life) continue;

        const k = p.age / p.life;
        const size = p.from + (p.to - p.from) * (1 - (1 - k) * (1 - k));
        const a = p.alpha * smooth(0, 0.08, k) * (1 - smooth(0.25, 1, k));

        const from = used;

        facingQuad(cells.puff[p.cell], p.at, size, p.turn, .{ .tint = p.tint, .gain = a, .cover = a });

        for (vertices[from..used]) |*v| v.mode[2] = byte(0.5 + (v.at[1] + seen.eye.y - p.floor) / (size * 4.2));
    }
}

fn drawBits() void {
    for (bits) |b| {
        if (b.age >= b.life) continue;

        const k = b.age / b.life;
        const a = 1 - smooth(0.75, 1, k);

        if (b.kind == .drop) {
            const tail = b.at.sub(b.vel.scale(0.014));

            ribbon(cells.drop, tail, b.at.add(b.vel.normalize().scale(b.size)), b.size * 0.42, .{ .tint = b.tint, .gain = 0.55 * a, .cover = 0.32 * a, .hot = 0.3 * a });
            continue;
        }

        const flat = @cos(b.tilt + b.turn * 0.8);
        const x = seen.right.scale(@cos(b.turn)).add(seen.up.scale(@sin(b.turn))).scale(b.size);
        const y = seen.up.scale(@cos(b.turn)).sub(seen.right.scale(@sin(b.turn))).scale(b.size * (0.25 + 0.75 * @abs(flat)));
        const wide: f32 = if (b.kind == .thread) 0.22 else 1;
        const c = switch (b.kind) {
            .leaf => cells.leaf,
            .chip => cells.chip,
            .flake => cells.flake,
            .sliver, .thread, .drop => cells.sliver,
        };
        const light = 0.72 + 0.28 * flat;
        const y2 = y.scale(wide);

        quad(c, .{ b.at.sub(x).add(y2), b.at.add(x).add(y2), b.at.add(x).sub(y2), b.at.sub(x).sub(y2) }, .{ .tint = times(b.tint, light), .gain = a, .cover = a, .hot = b.hot * a * (1 - smooth(0, 0.3, k)) });
    }
}

fn drawSparks() void {
    const tall = 0.00114;

    for (sparks) |s| {
        if (s.age >= s.life or s.age < 0) continue;

        const k = s.age / s.life;
        const heat = math.clamp01(k * 0.9 + s.warm);
        const fast = s.vel.length();
        const shutter = @min(0.015 * s.long, @min(s.since, s.age));
        const projected = s.at.sub(seen.eye).dot(seen.forward);
        if (projected < 0.12) continue;
        const limit = @min(0.12 * projected, if (s.filing == .none) @as(f32, 0.156) else 0.23);
        const ago = @min(shutter, limit / @max(fast, 0.01));
        const span = fast * ago;
        const back = s.at.sub(s.vel.scale(ago)).sub(.{ .y = 0.5 * s.fall * ago * ago });
        const away = s.at.distance(seen.eye);
        const need = away * tall;
        const half = @max(s.wide, need) * (1 - 0.26 * k) * 2.1;
        const a = (1 - smooth(0.54, 1, k)) * @min(1, @max(0.62, s.wide / @max(need, 0.001)));

        if (s.bounced > 0 and s.bounced < 3 and s.since < 0.13) {
            const g = (1 - s.since / 0.13) * (1 - 0.7 * k) * (if (s.bounced == 1) @as(f32, 0.55) else 0.3);
            const r = 0.07 + 0.05 * g;
            const c: Vec3 = .{ .x = s.at.x, .y = s.floor + 0.012, .z = s.at.z };

            quad(cells.core, .{ c.add(.{ .x = -r, .z = -r }), c.add(.{ .x = r, .z = -r }), c.add(.{ .x = r, .z = r }), c.add(.{ .x = -r, .z = r }) }, .{ .tint = amber, .gain = g });
        }

        const silver = s.filing == .silver;
        const tint = if (silver) mix3(.{ 0.48, 0.9, 1 }, .{ 0.09, 0.28, 0.58 }, heat) else heatOf(heat);
        const glow_head = a * (1 - smooth(0.16, 0.77, heat));
        if (span > half) {
            const axis = s.vel.cross(s.at.sub(seen.eye)).normalize();
            const tail = axis.scale(half * 0.47);
            const head = axis.scale(half);
            const hot = if (s.filing == .none) @as(f32, 0.54) else 0.95;
            const cooled: Rgb = if (silver) .{ 0.05, 0.4, 1 } else .{ 1, 0.19, 0.012 };
            mixed(cells.spark, .{ back.sub(tail), s.at.sub(head), s.at.add(head), back.add(tail) }, .{ 0, 0, 1, 1 }, .{ .tint = cooled, .gain = a * 0.48, .cover = a * 0.22 }, .{ .tint = tint, .gain = a, .hot = glow_head * hot, .cover = a * 0.46 });
        }
        if (span <= half or s.wide >= 0.0034) facingQuad(cells.core, s.at, half * 1.48, 0, .{ .tint = tint, .gain = a, .hot = glow_head });
    }
}

fn drawLines() void {
    for (lines) |l| {
        if (l.age >= l.life or l.late > 0) continue;

        const open = smooth(0, l.open, l.age + 0.008);
        const k = math.clamp01((l.age - l.open) / @max(0.001, l.life - l.open));
        const way = if (l.level) seen.right else l.way;
        const reach = l.reach * (0.45 + 0.55 * open) * (if (l.level) 1 - 0.35 * k else 1);
        const half = @max(l.wide, l.at.distance(seen.eye) * 0.0016) * (1 - 0.75 * k) * 2.4;
        const a = 1 - k * k;
        const at = towardEye(l.at, l.front);

        ribbon(cells.ray, at.sub(way.scale(reach)), at.add(way.scale(reach)), half, .{ .tint = l.tint, .gain = a * 0.95, .hot = a * l.hot, .cover = a });
    }
}

fn drawFlashes() void {
    for (flashes) |f| {
        if (f.age >= f.life) continue;

        const k = f.age / f.life;
        const a = 1 - smooth(0.25, 1, k);
        const at = towardEye(f.at, 0.05);
        const grow = 0.72 + 0.28 * smooth(0, 0.25, k);

        const long = f.way.scale(f.size * grow);
        const white = a * (1 - smooth(0.15, 0.90, k));
        facingQuad(cells.core, at, f.size * (0.21 + 0.13 * k), 0, .{ .tint = hot_white, .gain = white, .hot = white, .cover = 0.27 * white });
        facingQuad(cells.soft, at, f.size * (0.48 + 0.36 * k), 0, .{ .tint = f.tint, .gain = 0.39 * a });

        ribbon(cells.rip, at.sub(long.scale(0.4 + 0.2 * f.turn)), at.add(long.scale(0.8 - 0.2 * f.turn)), f.size * (0.4 - 0.16 * k), .{ .tint = f.tint, .gain = a, .hot = a, .cover = a * 0.85 });
    }
}

fn curve(a: Vec3, b: Vec3, c: Vec3, d: Vec3, t: f32) Vec3 {
    const t2 = t * t;
    const t3 = t2 * t;

    return a.scale(-0.5 * t3 + t2 - 0.5 * t).add(b.scale(1.5 * t3 - 2.5 * t2 + 1)).add(c.scale(-1.5 * t3 + 2 * t2 + 0.5 * t)).add(d.scale(0.5 * t3 - 0.5 * t2));
}

fn drawTrail(t: *const Trail, held: bool) void {
    if (t.n < 2) return;

    const head = t.points[0];
    const blade = head.tip.distance(head.hilt);
    const depth = head.tip.sub(seen.eye).dot(seen.forward);
    const reach = @min(blade * @as(f32, if (held) 1 else 1.55), depth * @as(f32, if (held) 0.62 else 0.66));
    if (reach < 0.04) return;

    var distance: [trail_points]f32 = undefined;
    distance[0] = 0;
    var end: usize = 0;
    while (end + 1 < t.n and distance[end] < reach) {
        const delta = t.points[end].tip.distance(t.points[end + 1].tip);
        distance[end + 1] = distance[end] + delta;
        end += 1;
    }
    const span = @min(reach, distance[end]);
    if (span < 0.004) return;
    const sweep = span / @max(0.1, blade);
    const veil = smooth(0.11, 0.56, sweep) * 0.95;
    const segments: f32 = if (lean) 10 else 18;
    const count: usize = @intFromFloat(@ceil(std.math.clamp(sweep * segments, 2, segments)));
    var i: usize = 0;
    var last: [2]Vec3 = undefined;
    var fringe: [2]Vec3 = undefined;
    var last_light: Ink = undefined;
    var last_ink: Ink = undefined;
    var last_u: f32 = 0;
    for (0..count + 1) |j| {
        const long = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(count));
        const sample = long * span;
        while (i + 1 < end and distance[i + 1] < sample) i += 1;
        const f = math.clamp01((sample - distance[i]) / @max(1e-6, distance[i + 1] - distance[i]));
        const p0 = t.points[i -| 1];
        const p1 = t.points[i];
        const p2 = t.points[i + 1];
        const p3 = t.points[@min(i + 2, t.n - 1)];
        const hilt = curve(p0.hilt, p1.hilt, p2.hilt, p3.hilt, f);
        const axis_at = curve(p0.tip, p1.tip, p2.tip, p3.tip, f).sub(hilt).normalize();
        const tip = hilt.add(axis_at.scale(blade));
        const travel = head.tip.distance(tip) / reach;
        const visible = smooth(0.14, 0.42, tip.sub(seen.eye).dot(seen.forward)) * (1 - smooth(0.7, 1, travel));
        const u = math.clamp01((p1.born + (p2.born - p1.born) * f) / t.stay);
        const wide = t.wide * (1 - 0.76 * long);
        const fade = (1 - u * u) * (1 - long * (0.57 + 0.43 * long));
        const pulse = (1 - smooth(0.012, 0.102, t.contact.age)) * t.contact.strength;
        const speed = std.math.lerp(p1.speed, p2.speed, f);
        const a = visible * fade * (0.94 * speed + (1 - 0.87 * speed) * pulse);
        const edge = tip.lerp(hilt, 0.022 + 0.048 * long * long);
        const p = [2]Vec3{ edge, edge.lerp(hilt, wide) };
        const tone = mix3(t.tint, hot_white, 0.24 * pulse);
        const rays = veil * a * (0.86 + 0.42 * pulse);
        const ink: Ink = .{ .tint = tone, .gain = rays, .hot = rays * (0.34 + 0.18 * pulse), .cover = rays * t.thick, .held = held };
        const tangent = p2.tip.sub(p0.tip).lerp(p3.tip.sub(p1.tip), f);
        const radial = edge.sub(seen.eye);
        const half = @max(0.045, radial.length() * 0.013) * (1 - 0.87 * long);
        const axis = tangent.cross(radial).normalize().scale(half);
        const strip = [2]Vec3{ edge.sub(axis), edge.add(axis) };
        const strength = a * (0.89 + 0.24 * pulse);
        const light: Ink = .{ .tint = tone, .gain = strength, .hot = strength * t.hot, .cover = strength * 0.58, .held = held };
        if (j > 0) {
            if (veil > 0) mixed(if (pulse > 0.05) cells.current else cells.trail, .{ last[0], p[0], p[1], last[1] }, .{ last_u, 0, long, 1 }, last_ink, ink);
            mixed(cells.filament, .{ fringe[0], strip[0], strip[1], fringe[1] }, .{ last_u, 0, long, 1 }, last_light, light);
        }

        fringe = strip;
        last_light = light;
        last = p;
        last_ink = ink;
        last_u = long;
    }
}

fn drawEdges(g: *const Game, first: bool) void {
    for (contacts, 0..) |c, i| {
        const t = &trails[i];
        const speed = if (t.live and t.n > 1) t.points[0].speed * (1 - smooth(0.01, 0.051, t.points[0].born)) else 0;
        if (c.age >= 0.115 and speed <= 0.04) continue;
        const slot: u8 = @intCast(i);
        const b = displayBlade(g, slot) orelse continue;
        const held = first and i == swordmode.you;
        if (speed > 0.04 and t.n > 2) {
            const start = towardEye(b.hilt.lerp(t.points[0].tip, 1 - t.wide), 0.038);
            const stop = towardEye(t.points[0].tip, 0.038);
            const half = @max(0.042, 0.011 * stop.distance(seen.eye));
            ribbon(cells.ray, start, stop, half, .{ .held = held, .tint = t.tint, .gain = speed * 0.86, .hot = speed * 0.39 });
        }
        if (c.age >= 0.115) continue;
        const source = if (held) swordanim.blade(slot) orelse b else b;
        const axis = source.tip.sub(source.hilt);
        const along = std.math.clamp(c.at.sub(source.hilt).dot(axis) / @max(0.01, axis.dot(axis)), 0.23, 0.96);
        const at = b.hilt.lerp(b.tip, along);
        const gap = source.hilt.lerp(source.tip, along).distance(c.at);
        if (gap > 0.32) continue;
        const k = c.strength * (1 - smooth(0.015, 0.115, c.age)) * (1 - smooth(0.09, 0.32, gap));
        const tone = switch (swordmode.steelOf(slot)) {
            2 => ion,
            6 => arc,
            else => hot_white,
        };
        const reach = 0.14 + 0.22 * k;
        const a = towardEye(b.hilt.lerp(b.tip, @max(0.1, along - reach)), 0.018);
        const z = towardEye(b.hilt.lerp(b.tip, @min(1, along + reach)), 0.018);
        ribbon(cells.ray, a, z, 0.033, .{ .held = held, .tint = tone, .gain = k, .hot = 0.91 * k });
        facingQuad(cells.soft, towardEye(at, 0.025), 0.20, 0, .{ .held = held, .tint = tone, .gain = 0.54 * k });
    }
}

fn drawWarnings() void {
    for (warnings, 0..) |w, i| {
        if (w.on < 0.02) continue;

        const b = swordanim.blade(@intCast(i)) orelse continue;
        const burst = 1 - smooth(0, 0.28, w.age);
        // A small red tell above the attacker keeps the heavy readable
        // without turning the entire blade into an emissive strip.
        const at = towardEye(b.hilt.add(.{ .y = 0.12 }), 0.05);
        facingQuad(cells.core, at, 0.05 + 0.03 * burst, 0, .{ .tint = crimson, .gain = w.on, .hot = burst * 0.35 });
    }
}

fn drawMarks() void {
    for (marks) |m| {
        if (m.age >= m.life or m.life <= 0) continue;

        const a = 1 - smooth(0.8, 1, m.age / m.life);
        const hot = m.hot * @exp(-m.age * 1.7);
        const side = m.normal.cross(m.way).normalize().scale(0.028);
        const at = towardEye(m.at.add(m.normal.scale(0.006)), 0.004);
        const half = m.way.scale(m.long * 0.5);

        quad(cells.scratch, .{ at.sub(half).sub(side), at.add(half).sub(side), at.add(half).add(side), at.sub(half).add(side) }, .{ .tint = mix3(.{ 0.5, 0.5, 0.5 }, .{ 1, 0.36, 0.06 }, math.clamp01(hot * 1.6)), .gain = a * (0.3 + 0.7 * hot), .hot = math.clamp01(hot * 1.5 - 0.45) * a, .cover = a * 0.75 });
    }
}

fn drawDents() void {
    for (0..slots) |i| {
        const f = shieldFrame(@intCast(i)) orelse continue;

        if (f.z.dot(seen.eye.sub(f.at)) < 0) continue;

        for (dents[i]) |d| {
            if (d.age > 1e8) continue;

            const hot = @exp(-d.age * 1.25) * (0.45 + 0.55 * d.hard);
            const c = @cos(d.turn);
            const s = @sin(d.turn);
            const parts = 3;
            var last: [2]Vec3 = undefined;

            for (0..parts + 1) |j| {
                const u = @as(f32, @floatFromInt(j)) / parts;
                const run = (u - 0.5) * d.long;
                var p: [2]Vec3 = undefined;

                for (&p, [2]f32{ -0.016, 0.016 }) |*o, off| {
                    const x = d.x + c * run - s * off;
                    const y = d.y + s * run + c * off;

                    o.* = f.at.add(f.x.scale(x)).add(f.y.scale(y)).add(f.z.scale(shieldDepth(worn[i], x, y) + 0.004));
                }

                const tint = mix3(.{ 0.62, 0.63, 0.65 }, .{ 1, 0.34, 0.05 }, math.clamp01(hot * 1.6));
                const ink: Ink = .{ .tint = tint, .gain = 0.45 + 0.55 * hot, .hot = math.clamp01(hot * 1.6 - 0.5), .cover = 0.8 };

                if (j > 0) mixed(cells.scratch, .{ last[0], p[0], p[1], last[1] }, .{ u - 1.0 / @as(f32, parts), 0, u, 1 }, ink, ink);

                last = p;
            }
        }
    }
}

fn drawShade() void {
    if (shade < 0.01) return;

    const at = seen.eye.add(seen.forward.scale(0.4));
    const rel = shade_at.sub(seen.eye);
    const ahead = @max(0.5, rel.dot(seen.forward));
    const mid = at.add(seen.right.scale(std.math.clamp(rel.dot(seen.right) / ahead * 0.4, -0.2, 0.2))).add(seen.up.scale(std.math.clamp((rel.dot(seen.up) - 0.1) / ahead * 0.4, -0.12, 0.12)));
    const x = seen.right.scale(1.15);
    const y = seen.up.scale(0.8);

    quad(cells.hole, .{ mid.sub(x).add(y), mid.add(x).add(y), mid.add(x).sub(y), mid.sub(x).sub(y) }, .{ .tint = .{ 0, 0, 0 }, .gain = 0, .cover = shade });
}

pub fn drawShield(r: *gfx.Renderer, slot: u8, at: Vec3, face: Vec3, up: Vec3) void {
    if (slot >= slots) return;

    const plate = &plates[@backingInt(worn[slot])];
    const size = gfx.pixelSize(at, 0.6);
    const model = (if (size >= (if (lean) 420 else 150)) plate.full else if (size >= 45) plate.lods[0] else plate.lods[1]) orelse plate.full orelse return;
    const z = face.normalize();
    const x = up.cross(z).normalize();

    r.drawAuthoredModel(model, mesh.transform(at, .{ .x = x, .y = z.cross(x), .z = z }, 1));
}

pub fn drawSword(r: *gfx.Renderer, slot: u8, hilt: Vec3, tip: Vec3, edge: Vec3) bool {
    const line_of = tip.sub(hilt);
    const long = line_of.length();
    const heavy = long > 1.15;
    const id = swordmode.steelOf(slot);
    const steel_of = if (steels[id].full != null) &steels[id] else &steels[@intFromBool(heavy)];
    const size = gfx.pixelSize(hilt, long);
    const model = (if (size >= (if (lean) 520 else 190)) steel_of.full else if (size >= 60) steel_of.lods[0] else steel_of.lods[1]) orelse steel_of.full orelse return false;
    const y = line_of.scale(1 / @max(long, 0.01));
    const x = edge.sub(y.scale(edge.dot(y))).normalize();
    const s = long / (if (heavy) @as(f32, 1.35) else 0.95);

    r.drawAuthoredModel(model, mesh.transform(hilt, .{ .x = x, .y = y, .z = x.cross(y) }, s));

    return true;
}

pub fn draw(r: *gfx.Renderer, g: *const Game, view: View) void {
    if (!ready or r.phase != .main) return;

    seen = view;
    seen.night = r.environment.night;
    seen.rain = r.environment.rain;
    used = 0;

    const lamps = drawLamps();

    warmGround(lamps);

    drawShade();
    drawMarks();
    drawDents();
    drawDrift();
    drawPuffs();
    drawBits();

    const first = swordmode.firstPerson();
    drawTrail(&trails[swordmode.you], first);
    for (&trails, 0..) |*t, i| {
        if (i != swordmode.you) drawTrail(t, false);
    }

    drawEdges(g, first);
    drawWarnings();
    drawFlashes();
    drawLines();
    drawSparks();

    if (used == 0) return;

    const project = gfx.eyeProjection(view.eye);

    rlgl.rlDrawRenderBatchActive();

    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.enable(gl.depth_test, true);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(false);
    gl.use(program);
    gl.setMatrix(locs[0], &project);
    gl.bind(0, gl.flat, atlas);
    gl.array(array);
    gl.refill(stream, std.mem.sliceAsBytes(vertices[0..used]));

    if (lamps > 0) {
        gl.blendMode(0x0306, 1);
        gl.drawElements(0, @intCast(lamps / 4 * 6), false);
    }

    if (used > lamps) {
        gl.blendMode(1, 0x0303);
        gl.drawElements(lamps / 4 * 6, @intCast((used - lamps) / 4 * 6), false);
    }

    gl.array(0);
    gl.blendNormal();
    gl.depthWrites(true);
    gl.enable(gl.blending, false);
    gl.enable(gl.culling, true);
    gl.use(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bind(0, gl.flat, 0);
}

fn forge() void {
    var buf: [512]u8 = undefined;
    const dir = assets.dir(&buf, "sword");

    const files = [_][]const u8{ "shield_round", "shield_tall", "shield_buckler" } ++ room.Arsenal.files;
    for (files, 0..) |name, i| {
        const plate = if (i < plates.len) &plates[i] else &steels[i - plates.len];
        if (plate.full != null) continue;

        const model = gunart.loadGlb(dir, name) orelse continue;

        plate.lods = gunart.loadLods(dir, name, null, null, null);

        for (plate.lods) |lod| if (lod) |far| {
            for (far.materials[1..@intCast(far.materialCount)]) |to| @memcpy(to.maps[0..11], model.materials[1].maps[0..11]);
        };

        const source: usize = if (i >= plates.len + 3) 2 else 0;
        if (plate == &steels[1] or i >= plates.len + 3) if (steels[source].full) |short| {
            for (plate.lods) |lod| if (lod) |far| {
                for (far.materials[1..@intCast(far.materialCount)]) |to| @memcpy(to.maps[0..11], short.materials[1].maps[0..11]);
            };
            for (model.materials[1..@intCast(model.materialCount)]) |to| @memcpy(to.maps[0..11], short.materials[1].maps[0..11]);
        };

        mesh.dropCpu(model);
        plate.full = model;
    }
}

pub fn warm() void {
    forge();

    if (ready) return;

    program = gl.program(&.{vs}, &.{fs});

    if (program == 0) return;

    gl.use(program);
    locs[0] = gl.locate(program, "project");
    gl.set1i(gl.locate(program, "atlas"), 0);
    gl.use(0);

    const gpa = std.heap.page_allocator;
    const pixels = gpa.alloc(u8, sheet * sheet * 4) catch return;

    defer gpa.free(pixels);

    gl.aside(pixels, paint);
    atlas = gl.genTexture();
    gl.bind(0, gl.flat, atlas);
    gl.image2(gl.flat, gl.rgba8, sheet, sheet, gl.rgba, gl.byte, pixels.ptr);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, false);
    gl.param(gl.flat, 0x813d, 3);
    gl.bind(0, gl.flat, 0);

    const wide = @sizeOf(Vertex);
    const list = gpa.alloc(u16, quad_cap * 6) catch return;

    defer gpa.free(list);

    for (0..quad_cap) |i| {
        const at: u16 = @intCast(i * 4);

        list[i * 6 ..][0..6].* = .{ at, at + 1, at + 2, at, at + 2, at + 3 };
    }

    array = gl.genArray();
    gl.array(array);
    stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(vertices[0..4]));
    gl.attribute(0, 3, 0x1406, false, wide, 0);
    gl.attribute(1, 2, 0x1403, true, wide, 12);
    gl.attribute(2, 4, gl.byte, true, wide, 16);
    gl.attribute(3, 4, gl.byte, true, wide, 20);
    order = gl.buffer(gl.indices, std.mem.sliceAsBytes(list));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
    ready = true;
}

pub fn drop() void {
    ready = false;
    gl.dropTexture(&atlas);
    gl.dropProgram(&program);
    gl.dropArray(&array);
    gl.dropBuffer(&stream);
    gl.dropBuffer(&order);
}

const noise = @import("nitrofx.zig").valueNoise;

fn fbm(x: f32, y: f32, period: u32) f32 {
    const p: f32 = @floatFromInt(period);

    return 0.5 * noise(x * p, y * p, period) + 0.27 * noise(x * p * 2, y * p * 2, period * 2) + 0.15 * noise(x * p * 4, y * p * 4, period * 4) + 0.08 * noise(x * p * 8, y * p * 8, period * 8);
}

fn plot(pixels: []u8, c: Cell, comptime shape: fn (u: f32, v: f32, seed: f32) [3]f32, seed: f32) void {
    for (0..c.h) |j| {
        for (0..c.w) |i| {
            const u = (@as(f32, @floatFromInt(i)) - 1) / (@as(f32, @floatFromInt(c.w)) - 3);
            const v = (@as(f32, @floatFromInt(j)) - 1) / (@as(f32, @floatFromInt(c.h)) - 3);
            const o = shape(math.clamp01(u), math.clamp01(v), seed);
            const at = ((c.y + j) * sheet + c.x + i) * 4;

            for (0..3) |k| pixels[at + k] = byte(o[k]);

            pixels[at + 3] = 255;
        }
    }
}

fn bell(x: f32, w: f32) f32 {
    return @exp(-x * x / (w * w));
}

fn sparkShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = v * 2 - 1;
    const body = std.math.pow(f32, u, 0.78) * (1 - smooth(0.91, 1, u));
    const w = 0.055 + 0.26 * u;
    const line_ = bell(y, w) * body;
    const halo = bell(y, w * 1.9) * (1 - smooth(0.75, 1, @abs(y))) * body;

    return .{ line_ * smooth(0.35, 0.9, u), halo * 0.9, bell(y, w * 1.25) * body };
}

fn rayShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = @abs(u * 2 - 1);
    const y = v * 2 - 1;
    const fade = std.math.pow(f32, 1 - x, 1.6);
    const w = 0.05 + 0.3 * fade;
    const rim = 1 - smooth(0.8, 1, @abs(y));

    return .{ bell(y, w) * std.math.pow(f32, 1 - x, 0.8), bell(y, w * 2) * fade * rim, bell(y, w * 1.2) * fade };
}

fn filamentShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = 2 * v - 1;
    const core = bell(y, 0.093);
    const halo = bell(y, 0.42);
    const echo = bell(y - 0.52 + 0.32 * u, 0.049) * (1 - u);
    return .{ core, 0.49 * halo + 0.48 * core + 0.35 * echo, 0.72 * core + 0.23 * halo };
}

fn sweepShape(u: f32, v: f32, impact: bool) [3]f32 {
    const curl = 4 * u * (1 - u);
    const grain = noise(8 * u, 2.4, 64) - 0.5;
    const d = v + 0.011 * grain * u;
    const w = 1 - 0.41 * u;
    const rim = bell(d - 0.065, 0.022 * w);
    const split = d - (0.206 + 0.082 * curl - 0.092 * u);
    const inside = d - (0.44 + 0.14 * curl - 0.18 * u);
    const thread = bell(split, 0.019 * w) * (1 - smooth(0.52, 0.94, u));
    const fine = bell(inside, 0.017 * w) * (1 - smooth(0.26, 0.76, u));
    const outer = if (impact) 0.78 * bell(d - 0.73 + 0.19 * u, 0.018 * w) * (1 - smooth(0.18, 0.62, u)) else 0;
    const cuts = rim + 0.91 * thread + 0.71 * fine + outer;
    const glow_band = 0.33 * bell(d - 0.065, 0.062) + 0.18 * bell(split, 0.052) + 0.12 * bell(inside, 0.045);
    const mist = 0.065 * bell(d - 0.18, 0.35) * (0.6 + noise(3 * u, 28 * v, 64));
    const fade = smooth(0, 0.035, v) * (1 - smooth(0.78, 1, v));
    return .{ fade * cuts, fade * (cuts + glow_band + mist), fade * (0.58 * cuts + 0.31 * glow_band) };
}

fn currentShape(u: f32, v: f32, _: f32) [3]f32 {
    return sweepShape(u, v, true);
}

fn trailShape(u: f32, v: f32, _: f32) [3]f32 {
    return sweepShape(u, v, false);
}

fn scratchShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = v * 2 - 1 + 0.16 * (noise(u * 7, 3.2, 16) - 0.5);
    const taper = smooth(0, 0.18, u) * (1 - smooth(0.7, 1, u));
    const rough = 0.75 + 0.5 * (noise(u * 30, v * 4, 32) - 0.5);
    const cut = bell(y, 0.17 * (0.35 + 0.65 * taper) * rough) * taper;
    const lip = bell(y - 0.32, 0.1) * taper * noise(u * 22, 1.7, 22);

    return .{ cut, cut * 0.55 + lip * 0.7 + bell(y, 0.45) * taper * 0.22, @min(1, cut * 1.1 + lip * 0.5) };
}

fn coreShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const r = @sqrt(x * x + y * y);
    const a = std.math.atan2(y, x);
    const rag = 1 + 0.35 * (noise((a + 4) * 2.4, 0.5, 64) - 0.5) + 0.2 * (noise((a + 4) * 6.1, 4.5, 64) - 0.5);
    const d = r * rag;

    return .{ 1 - smooth(0.12, 0.5, d), std.math.pow(f32, math.clamp01(1 - d / 0.95), 2) * (1 - smooth(0.8, 1, r)), 1 - smooth(0.2, 0.62, d) };
}

fn holeShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;

    return .{ 0, 0, smooth(0.05, 0.3, @sqrt(x * x + y * y)) };
}

fn puffShape(u: f32, v: f32, seed: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const r = @sqrt(x * x + y * y);
    const su = @mod(u * 0.9 + seed * 0.37, 1);
    const sv = @mod(v * 0.9 + seed * 0.61, 1);
    const n = fbm(su, sv, 5);
    const lump = math.clamp01((0.28 + 0.9 * n - r * 0.92) * 2.6);
    const rim = 1 - smooth(0.7, 1, r);
    const d = lump * lump * (3 - 2 * lump) * rim * (0.45 + 0.75 * n);
    const up = fbm(su, @mod(sv + 0.05, 1), 5);
    const light = 0.74 + 0.22 * (0.5 - v) + 0.9 * (n - up);

    return .{ 0, math.clamp01(d * math.clamp01(light)), math.clamp01(d) };
}

fn leafShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const half = 0.42 * std.math.pow(f32, math.clamp01(1 - x * x), 0.8) * (1 - 0.3 * x);
    const in = 1 - smooth(half - 0.06, half + 0.02, @abs(y));
    const vein = bell(y, 0.035) * 0.3 + bell(@mod(x * 4 + @abs(y) * 2.4, 1) - 0.5, 0.08) * 0.12;

    return .{ 0, in * (0.86 - vein + 0.2 * y), in };
}

fn ripShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = v * 2 - 1;
    const bow = 0.16 * @sin(u * 5.1 + 0.7) + 0.2 * (noise(u * 5, 1.5, 64) - 0.5);
    const rag = 0.35 + 0.9 * noise(u * 9, if (y > bow) 3.5 else 7.5, 64) + 0.5 * noise(u * 23, if (y > bow) 11.5 else 15.5, 64);
    const body = smooth(0, 0.3, u) * (1 - smooth(0.42, 1, u));
    const d = @abs(y - bow) / @max(0.01, 0.44 * body * rag);
    const ends = smooth(0, 0.08, u) * (1 - smooth(0.9, 1, u)) * (1 - smooth(0.75, 1, @abs(y)));

    return .{ (1 - smooth(0.35, 1, d)) * ends, @exp(-d * d * 0.35) * body * ends, (1 - smooth(0.4, 1.3, d)) * ends };
}

fn petalShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const notch = 0.2 * bell(y, 0.16);
    const half = 0.62 * @sqrt(math.clamp01((x + 0.92) / 1.1)) * std.math.pow(f32, math.clamp01((0.92 - notch - x) / 0.5), 0.42);
    const in = 1 - smooth(half - 0.1, half + 0.02, @abs(y));

    return .{ 0, in * (0.8 + 0.2 * smooth(-0.6, 0.5, x)), in };
}

fn softShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const a = 1 - smooth(0.1, 0.9, @sqrt(x * x + y * y));

    return .{ 0, a, a };
}

fn chipShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const a = std.math.atan2(y, x);
    const d = @sqrt(x * x + y * y) * (1 + 0.3 * @sin(a * 3 + 0.6) * @sin(a * 2 + 1.9));
    const in = 1 - smooth(0.68, 0.76, d);

    return .{ 0, in * (0.7 + 0.35 * (x * 0.4 - y * 0.7)), in };
}

fn flakeShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const n = fbm(u * 0.99, v * 0.99, 4);
    const in = 1 - smooth(0.55, 0.8, @sqrt(x * x + y * y) * (0.75 + 0.6 * n));

    return .{ 0, in * (0.72 + 0.4 * n - 0.14 * y), in };
}

fn sliverShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const half = 0.3 * (1 - x) * 0.6 + 0.04 + 0.05 * noise(u * 9, 2.5, 16);
    const in = (1 - smooth(half - 0.04, half + 0.02, @abs(y + 0.1 * x))) * (1 - smooth(0.9, 0.97, @abs(x)));

    return .{ in * smooth(-0.5, 0.9, -x), in * (0.62 + 0.38 * noise(u * 3, v * 22, 32)), in };
}

fn dropShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = v * 2 - 1;
    const half = 0.12 + 0.68 * u * @sqrt(math.clamp01(1 - std.math.pow(f32, u, 5)));
    const in = (1 - smooth(half - 0.12, half + 0.05, @abs(y))) * smooth(0, 0.15, u);

    return .{ in * bell(y + 0.25, 0.16) * smooth(0.4, 0.8, u), in * (0.5 + 0.5 * @abs(y)), in };
}

fn flatShape(_: f32, _: f32, _: f32) [3]f32 {
    return .{ 0, 1, 1 };
}

fn lickShape(u: f32, v: f32, _: f32) [3]f32 {
    const y = v * 2 - 1;
    const n = noise(u * 12, v * 3, 16);
    const rag = 0.3 + 0.35 * n;
    const ends = smooth(0, 0.1, u) * (1 - smooth(0.9, 1, u));

    return .{ bell(y, 0.1) * ends, bell(y, rag) * ends * (1 - smooth(0.75, 1, @abs(y))), bell(y, 0.22) * ends };
}

fn paint(pixels: []u8) void {
    @memset(pixels, 0);
    plot(pixels, cells.spark, sparkShape, 0);
    plot(pixels, cells.ray, rayShape, 0);
    plot(pixels, cells.trail, trailShape, 0);

    plot(pixels, cells.filament, filamentShape, 0);
    plot(pixels, cells.current, currentShape, 0);
    plot(pixels, cells.scratch, scratchShape, 0);
    plot(pixels, cells.core, coreShape, 0);
    plot(pixels, cells.hole, holeShape, 0);

    for (cells.puff, 0..) |c, i| plot(pixels, c, puffShape, @floatFromInt(i));

    plot(pixels, cells.leaf, leafShape, 0);
    plot(pixels, cells.chip, chipShape, 0);
    plot(pixels, cells.flake, flakeShape, 0);
    plot(pixels, cells.sliver, sliverShape, 0);
    plot(pixels, cells.drop, dropShape, 0);
    plot(pixels, cells.flat, flatShape, 0);
    plot(pixels, cells.lick, lickShape, 0);
    plot(pixels, cells.rip, ripShape, 0);
    plot(pixels, cells.petal, petalShape, 0);
    plot(pixels, cells.soft, softShape, 0);
}
