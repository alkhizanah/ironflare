const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const blades = @import("bladesweep.zig");
const matter = @import("swordmatter.zig");
const hotsteel = @import("hotsteel.zig");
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
const spark_cap = if (lean) 260 else 900;
const puff_cap = if (lean) 44 else 120;
const bit_cap = if (lean) 110 else 420;
const line_cap = 40;
const sprite_cap = if (lean) 48 else 110;
const bolt_cap = if (lean) 18 else 44;
const ghost_cap = 6;
const flash_cap = 12;
const glow_cap = 14;
const mark_cap = if (lean) 24 else 64;
const quad_cap = if (lean) 1700 else 5200;
const drift_cap = if (lean) 48 else 84;
const slots = 8;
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

    const scratch: Cell = .{ .x = 256, .y = 96, .w = 256, .h = 32 };
    const core: Cell = .{ .x = 256, .y = 128, .w = 128, .h = 128 };
    const puff = [4]Cell{ .{ .x = 0, .y = 256, .w = 128, .h = 128 }, .{ .x = 128, .y = 256, .w = 128, .h = 128 }, .{ .x = 256, .y = 256, .w = 128, .h = 128 }, .{ .x = 384, .y = 256, .w = 128, .h = 128 } };
    const leaf: Cell = .{ .x = 0, .y = 384, .w = 64, .h = 64 };
    const chip: Cell = .{ .x = 64, .y = 384, .w = 64, .h = 64 };
    const flake: Cell = .{ .x = 128, .y = 384, .w = 64, .h = 64 };
    const sliver: Cell = .{ .x = 192, .y = 384, .w = 64, .h = 64 };
    const drop: Cell = .{ .x = 256, .y = 384, .w = 64, .h = 64 };
    const flat: Cell = .{ .x = 320, .y = 384, .w = 64, .h = 64 };
    const lick: Cell = .{ .x = 384, .y = 384, .w = 128, .h = 64 };
    const gash: Cell = .{ .x = 256, .y = 448, .w = 256, .h = 64 };
    const rip: Cell = .{ .x = 128, .y = 448, .w = 128, .h = 64 };
    const burst: Cell = .{ .x = 0, .y = 128, .w = 128, .h = 128 };
    const bubble: Cell = .{ .x = 128, .y = 128, .w = 128, .h = 128 };
    const rays: Cell = .{ .x = 384, .y = 128, .w = 128, .h = 128 };
    const lens: Cell = .{ .x = 256, .y = 32, .w = 256, .h = 32 };
    const limb: Cell = .{ .x = 0, .y = 32, .w = 128, .h = 64 };
    const shard: Cell = .{ .x = 128, .y = 32, .w = 64, .h = 64 };
    const fire: Cell = .{ .x = 192, .y = 32, .w = 64, .h = 96 };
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
    tint: ?Rgb = null,
    airy: bool = false,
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

const Kind = enum { leaf, chip, flake, sliver, drop, thread, petal, shard };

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

const Bolt = struct {
    from: Vec3 = .{},
    to: Vec3 = .{},
    seed: f32 = 0,
    age: f32 = 0,
    life: f32 = 0,
    wide: f32 = 0.004,
    jag: f32 = 0.2,
    forks: u8 = 0,
};

const Sprite = struct {
    cell: Cell = cells.soft,
    at: Vec3 = .{},
    vel: Vec3 = .{},
    way: Vec3 = .{},
    from: f32 = 0.1,
    to: f32 = 0.5,
    tall: f32 = 1,
    turn: f32 = 0,
    age: f32 = 0,
    life: f32 = 0,
    tint: Rgb = .{ 1, 1, 1 },
    gain: f32 = 1,
    hot: f32 = 0,
    cover: f32 = 0,
    flat: bool = false,
    dome: bool = false,
};
const Ghost = struct { age: f32 = 0, life: f32 = 0, gain: f32 = 0.24, tint: Rgb = .{ 1, 1, 1 }, joints: [clip_count]Vec3 = undefined };
const clip_count = @import("swordclips.zig").count;
var burns: [slots]f32 = @splat(0);

const Veil = struct { age: f32 = 0, life: f32 = 0, peak: f32 = 0, tint: Rgb = .{ 0, 0, 0 } };
const Wake = struct { burn: f32 = 0, alight: f32 = 0, caught: f32 = 0, tip: ?Vec3 = null, run: f32 = 0, smoke: f32 = 0, warm: f32 = 0, idle: f32 = 0, ghosts: u8 = 0, slam: ?u8 = null, flared: ?u8 = null, glint: bool = false, aura: f32 = 0, planted: [2]bool = @splat(true), pace: ?Vec3 = null, scuffed: f32 = 0 };

const Flash = struct { steel: bool = false, at: Vec3 = .{}, size: f32 = 1, age: f32 = 0, life: f32 = 0, turn: f32 = 0, tint: Rgb = gold, way: Vec3 = .{} };
const Glow = struct { at: Vec3 = .{}, tint: Rgb = gold, power: f32 = 0, reach: f32 = 3, age: f32 = 0, life: f32 = 0, hold: f32 = 0.05 };
const Mark = struct { at: Vec3 = .{}, normal: Vec3 = .{}, way: Vec3 = .{}, long: f32 = 0.4, age: f32 = 0, life: f32 = 0, hot: f32 = 0 };
const Dent = struct { x: f32 = 0, y: f32 = 0, turn: f32 = 0, long: f32 = 0.2, age: f32 = 1e9, hard: f32 = 0 };
const Warning = struct { age: f32 = 1e9, on: f32 = 0 };
const Contact = struct { at: Vec3 = .{}, age: f32 = 1, strength: f32 = 0 };
var contacts: [slots]Contact = @splat(.{});
const Parry = struct { e: room.Event, wait: f32 = 0 };
var parries: [slots * 2]?Parry = @splat(null);
const Stamp = struct { serial: u8, kind: room.Kind, at: f32, final: bool };
var recent: [slots][slots]?Stamp = @splat(@splat(null));
pub var disabled = false;

// Confirmations may repeat a predicted event. Distinct victims of the same
// stroke and both authored finisher beats must still produce their own effects.
pub fn accept(e: room.Event) bool {
    if (disabled) return false;
    switch (e.kind) {
        .clash, .block, .perfect, .hit, .finisher => {},
        else => return true,
    }
    if (e.by >= slots or e.to >= slots) return false;
    const stamp = &recent[e.by][e.to];
    const final = e.kind == .finisher and e.strength > 0.85;
    if (stamp.*) |old| {
        if (old.kind == e.kind and old.serial == e.serial and old.final == final and clock - old.at < 0.7) return false;
    }
    stamp.* = .{ .serial = e.serial, .kind = e.kind, .at = clock, .final = final };
    return true;
}

const gold: Rgb = .{ 1, 0.62, 0.22 };
const amber: Rgb = .{ 1, 0.5, 0.12 };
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
var warnings: [slots]Warning = @splat(.{});
var dents: [slots][6]Dent = @splat(@splat(.{}));
var dent_at: [slots]u8 = @splat(0);
pub var worn: [slots]ShieldKind = .{ .round, .tall, .buckler, .round, .tall, .buckler, .round, .tall };

var sprites: [sprite_cap]Sprite = @splat(.{});
var sprite_at: usize = 0;
var bolts: [bolt_cap]Bolt = @splat(.{});
var bolt_at: usize = 0;
var ghosts: [ghost_cap]Ghost = @splat(.{});
var ghost_at: usize = 0;
var veils: [2]Veil = @splat(.{});
var wakes: [slots]Wake = @splat(.{});

var drifts: [drift_cap]Drift = @splat(.{});
var drifting = false;

var clock: f32 = 0;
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
var longsword: Plate = .{};
var longsword_tried = false;

fn ownSword() ?*const Plate {
    if (!longsword_tried) {
        longsword_tried = true;

        var buf: [512]u8 = undefined;
        const dir = assets.dir(&buf, "sword");
        const name = "longsword";

        if (gunart.loadGlb(dir, name)) |model| {
            for (model.materials[1..@intCast(model.materialCount)]) |material| {
                for (material.maps[0..11]) |*map| {
                    if (map.texture.id <= 1 or map.texture.width < 8 or map.texture.mipmaps > 1) continue;

                    rl.GenTextureMipmaps(&map.texture);
                    rl.SetTextureFilter(map.texture, rl.TEXTURE_FILTER_TRILINEAR);
                    rl.SetTextureFilter(map.texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
                }
            }

            longsword.lods = gunart.loadLods(dir, name, null, null, null);

            for (longsword.lods) |lod| if (lod) |far| {
                for (far.materials[1..@intCast(far.materialCount)], 1..) |to, k| @memcpy(to.maps[0..11], model.materials[@min(k, @as(usize, @intCast(model.materialCount)) - 1)].maps[0..11]);
            };

            mesh.dropCpu(model);
            longsword.full = model;
        }
    }

    return if (longsword.full != null) &longsword else null;
}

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
    \\    color = vec4(ink.rgb * (t.g * way.y) + vec3(1.0, 0.98, 0.94) * (t.r * ink.a), t.b * way.x);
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
    blades.reset();
    clock = 0;
    warnings = @splat(.{});
    contacts = @splat(.{});
    parries = @splat(null);
    recent = @splat(@splat(null));
    dents = @splat(@splat(.{}));
    drifting = false;
    sprites = @splat(.{});
    bolts = @splat(.{});
    ghosts = @splat(.{});
    veils = @splat(.{});
    wakes = @splat(.{});
    burns = @splat(0);
    matter.reset();
}

fn sprite(p: Sprite) void {
    sprites[sprite_at] = p;

    if (swordmode.firstPerson() and !p.flat and !p.dome) {
        sprites[sprite_at].from *= 0.62;
        sprites[sprite_at].to *= 0.62;
    }

    sprite_at = (sprite_at + 1) % sprite_cap;
}

fn bolt(b: Bolt) void {
    bolts[bolt_at] = b;
    bolts[bolt_at].seed = rand() * 97;
    bolt_at = (bolt_at + 1) % bolt_cap;
}

fn zap(at: Vec3, way: Vec3, k: f32) void {
    for (0..few(5 + 4 * k)) |_| {
        var out = ball().add(way.scale(0.7));

        out = out.sub(seen.forward.scale(out.dot(seen.forward) * 0.7)).normalize();

        bolt(.{ .from = at.add(out.scale(0.03)), .to = at.add(out.scale(within(0.20, 0.42) + 0.16 * k)), .age = -0.05 * rand(), .life = within(0.12, 0.24), .wide = within(0.0012, 0.0028), .jag = within(0.11, 0.18), .forks = 2 });
    }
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

fn filings(at: Vec3, along: Vec3, count: f32, speed: f32, tint: ?Rgb) void {
    const floor = groundAt(at.x, at.z, at.y);
    const side = sideOf(along);
    const up = along.cross(side);
    const n = few(count);

    for (0..n) |i| {
        const spread_at = (@as(f32, @floatFromInt(i)) + rand()) / @as(f32, @floatFromInt(n)) - 0.5;
        // Slower flecks scatter above and below the contact plane. Keep
        // a narrow stream of faster fragments along the actual sword.
        const scatter: f32 = if (i % 3 == 0) 0.68 else 1.65;
        const path = along.add(side.scale(spread_at * scatter)).add(up.scale(spread(0.49 * scatter))).normalize();
        const fast = i % 3 == 0;
        spark(.{
            .at = at,
            .vel = path.scale(speed * (if (fast) within(0.91, 1.09) else within(0.44, 0.83))),
            .floor = floor,
            .life = if (fast) within(0.23, 0.34) else within(0.14, 0.24),
            .wide = if (fast) within(0.0045, 0.0061) else within(0.0030, 0.0042),
            .long = if (fast) within(1.10, 1.50) else within(0.42, 0.85),
            .drag = if (fast) within(3.8, 5.4) else within(5.5, 9.5),
            .fall = within(9, 14),
            .filing = .silver,
            .tint = tint,
        });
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

pub fn cloth(at: Vec3, way: Vec3, k: f32) void {
    const tint = fx_mod.inAir(.{ 0.61, 0.59, 0.56 });
    const floor = groundAt(at.x, at.z, at.y);
    for (0..few(2 + 2 * k)) |_| {
        puff(.{ .at = at.add(ball().scale(0.018)), .vel = way.scale(within(0.19, 0.66)).add(ball().scale(0.24)), .life = within(0.12, 0.23), .from = 0.023, .to = within(0.079, 0.16), .tint = tint, .alpha = within(0.10, 0.20), .turn = rand() * 6, .spin = spread(2), .cell = @intFromFloat(rand() * 3.99) });
    }
    for (0..few(4 + 4 * k)) |_| {
        bit(.{ .kind = .thread, .at = at, .vel = way.scale(within(0.35, 1.8)).add(ball().scale(0.88)), .life = within(0.12, 0.29), .size = within(0.006, 0.014), .tint = times(tint, within(0.62, 1.12)), .turn = rand() * 6, .spin = spread(12), .tilt = rand() * 6, .floor = floor, .drag = 4.2, .fall = 4 });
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

fn strike(g: *Game, e: room.Event, allow_wait: bool) bool {
    const k = math.clamp01(e.strength);
    const way = if (e.dir.length() < 0.1) Vec3{ .y = -1 } else e.dir.normalize();
    const plate = if (e.kind != .clash) shieldFrame(e.by) else null;
    const shield = plate != null;
    var point = e.at;
    if (plate) |f| {
        if (swordanim.blade(e.to)) |b| {
            const steel = sockets(b, swordmode.steelOf(e.to));
            const axis = steel.tip.sub(steel.base);
            const facing_dot = f.z.dot(axis);
            const along = if (@abs(facing_dot) > 0.001)
                (f.at.sub(steel.base).dot(f.z) + 0.06) / facing_dot
            else
                f.at.sub(steel.base).dot(axis) / @max(0.001, axis.dot(axis));
            const blade_point = steel.base.add(axis.scale(math.clamp01(along)));
            const xy = onPlate(e.by, f, blade_point);
            point = f.at.add(f.x.scale(xy[0])).add(f.y.scale(xy[1])).add(f.z.scale(shieldDepth(worn[e.by], xy[0], xy[1])));
            if (allow_wait and point.distance(blade_point) > 0.15) return false;
        }
    } else if (swordmode.firstPerson() and (e.by == swordmode.you or e.to == swordmode.you)) {
        point = visibleSteel(g, e);
    } else point = steelContact(e);
    const tangent = slideOf(if (e.kind == .clash) e.to else e.by, way);
    const relative = if (e.kind == .clash) blades.velocity(e.by).sub(blades.velocity(e.to)) else blades.velocity(e.to);
    const slide = if (relative.length() > 0.85) relative.normalize().scale(0.70).add(tangent.scale(0.30)).normalize() else tangent;
    const strong = e.act == .heavy or e.act == .jumpcut or e.act == .counter or e.act == .light4;
    const mine = swordmode.toneOf(e.to);
    const theirs = swordmode.toneOf(e.by);
    const strength: f32 = if (e.kind == .perfect) 1 else if (e.kind == .clash) (if (strong) @as(f32, 0.90) else 0.74) else if (shield) 0.42 + 0.17 * k else 0.55 + 0.18 * k;
    if (e.to < slots) contacts[e.to] = .{ .at = point, .age = 0, .strength = strength };
    if (e.by < slots and !shield) contacts[e.by] = .{ .at = point, .age = 0, .strength = strength };
    if (shield) dent(e.by, point, way, k);
    const opposite = slide.neg().add(.{ .y = 0.38 }).normalize();
    // A short contact flash reads at gameplay distance even when the
    // blade stops on the guard and the metallic fragments have separated.
    flash(.{ .steel = true, .at = point, .way = slide, .size = 0.07 + 0.07 * strength, .life = 0.11, .tint = mix3(glare(mine), white, 0.5) });
    filings(point, slide, 5 + 9 * strength, 4.6 + 3.3 * strength, glare(mine));
    filings(point, opposite, 3 + 4 * strength, 5.3, glare(theirs));
    // A sparse second fan crosses the main spray in the contact plane.
    const normal = if (plate) |f| f.z else way;
    const radial = slide.cross(normal);
    const axis = if (radial.length() > 0.1) radial.normalize() else sideOf(slide);
    for (0..few(4 + 6 * strength)) |i| {
        const outward = if (i % 2 == 0) axis else axis.neg();
        const path = outward.add(slide.scale(spread(1.3))).add(ball().scale(0.5)).normalize();
        spark(.{ .at = point, .vel = path.scale(within(1.6, 5.6)), .filing = .silver, .tint = if (i % 2 == 0) glare(mine) else glare(theirs), .life = within(0.09, 0.235), .wide = within(0.002, 0.004), .long = within(0.6, 1.5), .drag = 4.5, .fall = 8.0 });
    }
    line(.{ .at = point, .way = slide, .reach = 0.047 + 0.044 * strength, .wide = 0.005, .open = 0.009, .life = 0.064, .tint = .{ 0.94, 0.91, 0.82 }, .hot = 0.55, .front = 0.006 });

    switch (e.kind) {
        .perfect => radiance(point, theirs, mine),
        .clash => collide(point, slide, e.by, e.to),
        else => {
            sprite(.{ .cell = cells.core, .at = point, .from = 0.13, .to = 0.05, .life = 0.08, .tint = mix3(glare(mine), white, 0.5), .gain = 0.9, .hot = 0.9, .cover = 0.15 });
            sprite(.{ .cell = cells.soft, .at = point, .from = 0.22, .to = 0.46, .life = 0.16, .tint = glare(mine), .gain = 0.24 });
            ball_of(point, slide, 44, 5.6, sparkOf(mine));
            flourish(mine, point, slide, 0.1);
            glow(.{ .at = point, .tint = glare(mine), .power = 1.1, .reach = 2.6, .life = 0.2, .hold = 0.03 });
        },
    }

    return true;
}

const white: Rgb = .{ 0.96, 0.98, 1 };
const Look = struct { tint: Rgb, smoke: Rgb, thick: f32, heat: bool = false, rise: f32 = 0.6 };

fn lookOf(tone: blades.Tone) Look {
    const c = blades.colourOf(tone);
    const tint: Rgb = .{ @as(f32, @floatFromInt(c[0])) / 255, @as(f32, @floatFromInt(c[1])) / 255, @as(f32, @floatFromInt(c[2])) / 255 };

    return switch (tone) {
        .plasma => .{ .tint = tint, .smoke = .{ 0.5, 0.9, 1 }, .thick = 0 },
        .flame => .{ .tint = tint, .smoke = .{ 0.24, 0.17, 0.14 }, .thick = 0.22, .heat = true, .rise = -1.8 },
        .water => .{ .tint = .{ 0.66, 0.82, 0.88 }, .smoke = .{ 0.8, 0.93, 1 }, .thick = 0.3, .rise = 7 },
        .abyss => .{ .tint = tint, .smoke = .{ 0.09, 0.03, 0.17 }, .thick = 0.5, .rise = -1.1 },
        .venom => .{ .tint = tint, .smoke = .{ 0.05, 0.22, 0.12 }, .thick = 0.36, .rise = 5 },
        .ice => .{ .tint = tint, .smoke = .{ 0.46, 0.68, 0.84 }, .thick = 0.16, .rise = 1 },
        .flash => .{ .tint = tint, .smoke = .{ 0.52, 0.50, 0.46 }, .thick = 0.08, .rise = -0.7 },
        .bloom => .{ .tint = tint, .smoke = .{ 1, 0.8, 0.88 }, .thick = 0.2, .rise = 0.8 },
        .crimson => .{ .tint = tint, .smoke = .{ 0.22, 0.02, 0.04 }, .thick = 0.5, .rise = -0.9 },
        .ink => .{ .tint = tint, .smoke = .{ 0.03, 0.03, 0.05 }, .thick = 0.62, .rise = 1.4 },
    };
}

fn sparkOf(tone: blades.Tone) ?Rgb {
    const look = lookOf(tone);

    return if (look.heat) null else if (tone == .ink) Rgb{ 0.5, 0.5, 0.56 } else look.tint;
}

fn paler(tone: blades.Tone, k: f32) Rgb {
    return mix3(glare(tone), white, if (tone == .ice) k * 0.35 else k);
}

fn glare(tone: blades.Tone) Rgb {
    return if (tone == .ink) .{ 0.62, 0.62, 0.7 } else lookOf(tone).tint;
}

fn shed(tone: blades.Tone, at: Vec3, by: Vec3) void {
    const look = lookOf(tone);
    const floor = groundAt(at.x, at.z, at.y);
    const loose = by.add(ball().scale(0.22));

    switch (tone) {
        .flame => spark(.{ .at = at, .vel = loose.add(.{ .y = within(0.2, 0.9) }), .floor = floor, .life = within(0.3, 1.0), .wide = within(0.0018, 0.0042), .long = 0.8, .drag = 1.8, .fall = -0.9, .warm = within(0.12, 0.42) }),
        .ice => bit(.{ .kind = .shard, .at = at, .vel = loose, .life = within(0.9, 2.1), .size = within(0.003, 0.009), .tint = mix3(look.tint, white, within(0.1, 0.6)), .turn = rand() * 6, .spin = spread(6), .tilt = rand() * 6, .floor = floor, .drag = 2.6, .fall = 0.45, .hot = 0.6 }),
        .water => bit(.{ .kind = .drop, .at = at, .vel = loose, .life = within(0.3, 0.7), .size = within(0.004, 0.011), .tint = mix3(look.tint, white, within(0.35, 0.9)), .floor = floor, .drag = 1, .fall = 7 }),
        .venom => bit(.{ .kind = .drop, .at = at, .vel = loose.scale(0.7), .life = within(0.4, 0.9), .size = within(0.005, 0.014), .tint = mix3(.{ 0.004, 0.11, 0.07 }, .{ 0.03, 0.42, 0.26 }, rand() * rand()), .floor = floor, .drag = 0.8, .fall = 6 }),
        .bloom => if (rand() < 0.3) bit(.{ .kind = .petal, .at = at, .vel = loose, .life = within(0.8, 1.8), .size = within(0.013, 0.026), .tint = mix3(.{ 0.66, 0.11, 0.32 }, .{ 0.93, 0.44, 0.60 }, rand()), .turn = rand() * 6, .spin = spread(7), .tilt = rand() * 6, .floor = floor, .drag = 3, .fall = 1.1 }) else spark(.{ .at = at, .vel = loose, .floor = floor, .life = within(0.4, 1), .wide = within(0.001, 0.002), .long = 0.7, .drag = 2, .fall = 0.2, .tint = .{ 0.96, 0.30, 0.52 }, .airy = true }),
        .ink => for (0..3) |_| bit(.{ .kind = .chip, .at = at.add(ball().scale(0.03)), .vel = loose.add(ball().scale(0.15)), .life = within(0.5, 1.1), .size = within(0.0014, 0.0036), .tint = mix3(.{ 0.015, 0.015, 0.02 }, .{ 0.16, 0.16, 0.19 }, rand() * rand()), .turn = rand() * 6, .floor = floor, .drag = 1.6, .fall = 4.5 }),
        .abyss => {
            const out = ball();
            const far = within(0.10, 0.30);

            spark(.{ .at = at.add(out.scale(far)), .vel = out.scale(-far * 3), .floor = floor, .life = within(0.22, 0.4), .wide = within(0.001, 0.0022), .long = 1.6, .drag = 0.3, .fall = 0, .tint = .{ 0.55, 0.22, 0.95 } });
        },
        .flash => if (rand() < 0.05) bolt(.{ .from = at, .to = at.add(loose.normalize().add(ball().scale(0.6)).normalize().scale(within(0.16, 0.36))), .life = within(0.08, 0.16), .wide = within(0.0008, 0.0016), .jag = 0.13 }) else spark(.{ .at = at, .vel = loose.add(ball().scale(0.6)), .floor = floor, .life = within(0.16, 0.45), .wide = within(0.0009, 0.0020), .long = 1.4, .drag = 2.6, .fall = 2.4, .tint = .{ 1, 0.90, 0.56 } }),
        .crimson => spark(.{ .at = at, .vel = loose, .floor = floor, .life = within(0.3, 0.8), .wide = within(0.0011, 0.0024), .long = 1.2, .drag = 2, .fall = 1.6, .tint = .{ 0.95, 0.06, 0.08 } }),
        .plasma => spark(.{ .at = at, .vel = loose.scale(0.8), .floor = floor, .life = within(0.25, 0.7), .wide = within(0.001, 0.0022), .long = 0.8, .drag = 2.6, .fall = 0, .tint = look.tint }),
    }
}

fn smokeAt(at: Vec3, vel: Vec3, tint: Rgb, alpha: f32, size: f32, life: f32) void {
    puff(.{ .at = at, .vel = vel, .life = life, .from = size * 0.36, .to = size, .tint = tint, .alpha = alpha, .turn = rand() * std.math.tau, .spin = spread(1.6), .cell = @intFromFloat(rand() * 3.99) });
}

fn ball_of(at: Vec3, way: Vec3, count: f32, speed: f32, tint: ?Rgb) void {
    const floor = groundAt(at.x, at.z, at.y);

    for (0..few(count)) |_| {
        const quick = rand();

        spark(.{ .at = at.add(ball().scale(0.02)), .age = -0.045 * rand() * rand(), .vel = ball().scale(speed * (0.35 + 0.95 * quick)).add(way.scale(speed * 0.28)).add(.{ .y = 0.9 }), .floor = floor, .life = within(0.18, 0.62), .wide = within(0.0012, 0.0028), .long = within(1.0, 1.9), .drag = within(3.2, 5.2), .fall = within(8, 12), .warm = within(0, 0.16), .tint = tint });
    }
}

fn flourish(tone: blades.Tone, at: Vec3, way: Vec3, k: f32) void {
    const look = lookOf(tone);
    const floor = groundAt(at.x, at.z, at.y);

    switch (tone) {
        .ice => {
            for (0..few(16 + 14 * k)) |_| bit(.{ .kind = .shard, .at = at.add(ball().scale(0.05)), .vel = way.scale(within(0.4, 2.6)).add(ball().scale(1.5)).add(.{ .y = 0.6 }), .life = within(0.4, 0.9), .size = within(0.005, 0.019), .tint = mix3(look.tint, white, within(0, 0.45)), .turn = rand() * 6, .spin = spread(11), .tilt = rand() * 6, .floor = floor, .drag = 1.8, .fall = 6, .hot = 0.5 });
            for (0..2) |_| chill(at.add(ball().scale(0.08)), way.scale(0.4), 0.7);
        },
        .flame => {
            for (0..few(2 + 2 * k)) |_| lick(at.add(ball().scale(0.06)), way.scale(within(0.1, 0.7)).add(.{ .y = within(0.4, 1.1) }), within(0.03, 0.06), within(0.16, 0.34), way.scale(0.25));
            smokeAt(at.add(.{ .y = 0.12 }), .{ .y = 0.8 }, .{ 0.07, 0.06, 0.055 }, 0.16, 0.42, 0.9);
        },
        .flash => zap(at, way, k),
        .water => {
            for (0..few(16 + 16 * k)) |_| bit(.{ .kind = .drop, .at = at.add(ball().scale(0.04)), .vel = way.scale(within(0.6, 4.4)).add(ball().scale(1.3)).add(.{ .y = within(0.4, 1.8) }), .life = within(0.35, 0.8), .size = within(0.004, 0.015), .tint = mix3(look.tint, white, within(0.4, 0.95)), .floor = floor, .drag = 0.9, .fall = 9 });
        },
        .bloom => for (0..few(12 + 14 * k)) |_| bit(.{ .kind = .petal, .at = at.add(ball().scale(0.06)), .vel = ball().scale(within(0.6, 2.2)).add(way.scale(1.1)).add(.{ .y = 0.6 }), .life = within(0.8, 1.9), .size = within(0.014, 0.031), .tint = mix3(.{ 0.64, 0.10, 0.30 }, .{ 0.93, 0.44, 0.60 }, rand()), .turn = rand() * 6, .spin = spread(9), .tilt = rand() * 6, .floor = floor, .drag = 3.2, .fall = 1.2 }),
        .venom => for (0..few(18 + 14 * k)) |_| bit(.{ .kind = .drop, .at = at.add(ball().scale(0.04)), .vel = way.scale(within(0.4, 2.8)).add(ball().scale(1)).add(.{ .y = within(0.3, 1.5) }), .life = within(0.4, 0.9), .size = within(0.006, 0.019), .tint = mix3(.{ 0.004, 0.10, 0.065 }, .{ 0.03, 0.40, 0.25 }, rand() * rand()), .floor = floor, .drag = 0.7, .fall = 8 }),
        .abyss => {
            for (0..few(24)) |_| {
                const out = ball();
                const far = within(0.3, 0.75);

                spark(.{ .at = at.add(out.scale(far)), .vel = out.scale(-far * within(2.8, 4.2)), .floor = floor, .life = within(0.2, 0.34), .wide = within(0.0012, 0.0028), .long = 2.4, .drag = 0.4, .fall = 0, .tint = .{ 0.55, 0.22, 0.95 } });
            }
        },
        else => {},
    }

    for (0..few(16 + 14 * k)) |_| shed(tone, at.add(ball().scale(0.06)), way.scale(within(0.1, 1.8)).add(ball().scale(0.9)));
}

fn crash(tone: blades.Tone, at: Vec3, way: Vec3, k: f32) void {
    const look = lookOf(tone);
    const floor = groundAt(at.x, at.z, at.y);
    const air: Rgb = .{ 0.60, 0.60, 0.59 };
    const haze = switch (tone) {
        .ice => Rgb{ 0.44, 0.66, 0.82 },
        .water => Rgb{ 0.80, 0.90, 0.95 },
        .ink, .abyss => look.smoke,
        .flame, .crimson => Rgb{ 0.20, 0.17, 0.16 },
        else => mix3(air, look.tint, 0.14),
    };

    for (0..few(3 + 3 * k)) |_| {
        const out = way.scale(within(0.3, 1.9)).add(ball().scale(0.8)).add(.{ .y = 0.25 });

        smokeAt(at.add(ball().scale(0.07)), out, haze, within(0.05, 0.12) * (if (tone == .ice) @as(f32, 0.5) else 1), within(0.32, 0.80) * (0.8 + 0.4 * k), within(0.45, 1.1));
    }

    const wetness = !shines(tone) and tone != .ice;

    if (!wetness) for (0..few(12 + 12 * k)) |_| {
        const path = way.scale(within(0.5, 1)).add(ball().scale(0.62)).normalize();

        spark(.{ .at = at.add(path.scale(0.04)), .vel = path.scale(within(4.5, 9.5)), .floor = floor, .life = within(0.18, 0.46), .wide = within(0.0020, 0.0040), .long = within(2.6, 4), .drag = within(3, 5), .fall = within(5, 9), .warm = within(0, 0.12), .tint = if (tone == .ice) Rgb{ 0.44, 0.78, 1 } else sparkOf(tone) });
    };

    if (!wetness) for (0..few(6 + 6 * k)) |_| bit(.{ .kind = .sliver, .at = at.add(ball().scale(0.05)), .vel = way.scale(within(0.5, 3)).add(ball().scale(1.8)).add(.{ .y = 0.9 }), .life = within(0.35, 0.9), .size = within(0.004, 0.012), .tint = if (tone == .ice) mix3(look.tint, white, 0.35) else white, .turn = rand() * 6, .spin = spread(16), .tilt = rand() * 6, .floor = floor, .drag = 1.6, .fall = 7, .hot = 0.3 });
}

fn remnants() void {
    const scars = @import("swordcloth.zig");

    for (0..slots) |slot| {
        for (0..scars.each) |i| {
            const w = scars.wound(slot, i) orelse continue;
            const tone: blades.Tone = @fromBackingInt(@intCast(w.tone));

            if (tone != .ice and tone != .flame) continue;
            if (w.at.distance(seen.eye) > 14) continue;

            const side = w.out.cross(w.along);
            const left = 1 - w.age / w.life;

            if (tone == .ice) {
                const count: usize = if (lean) 5 else 9;

                for (0..count) |n| {
                    const at: f32 = @floatFromInt(n);
                    const a = @sin(at * 91.7 + w.seed * 3.1);
                    const b = @sin(at * 47.3 + w.seed * 7.7);
                    const c = @sin(at * 13.9 + w.seed * 1.9) * 0.5 + 0.5;
                    const born = 0.05 + 0.24 * c;
                    const gone = w.life * (0.62 + 0.30 * (a * 0.5 + 0.5));

                    if (w.age < born or w.age > gone) continue;

                    const spot = w.at.add(w.along.scale(a * w.span * 0.85)).add(side.scale(b * 0.028)).sub(w.out.scale(0.012));
                    const long = (0.022 + 0.052 * c * c) * smooth(0, 0.16, w.age - born);

                    matter.grow(.{ .at = spot, .way = w.out.add(w.along.scale(a * 0.75)).add(side.scale(b * 0.8)).normalize(), .long = long, .wide = long * 0.21, .seed = at + w.seed, .age = 1, .life = 2, .tint = .{ 0.36, 0.74, 1 } }, seen.eye);
                }
            } else {
                const count: usize = if (lean) 4 else 7;
                const strength = smooth(0, 0.12, w.age) * smooth(0.12, 0.72, left);

                if (strength <= 0) continue;

                for (0..count) |n| {
                    const at = @as(f32, @floatFromInt(n)) + 0.5;
                    const own = @sin(at * 57.3 + w.seed) * 0.5 + 0.5;
                    const beat = clock * (1.7 + 0.7 * own) + own * 7 + w.seed;
                    const turn = beat - @floor(beat);
                    const round: u32 = @intFromFloat(@floor(beat));
                    const place = @sin(@floor(beat) * 2.3 + at * 5.1);
                    const spot = w.at.add(w.along.scale(place * w.span * 0.75)).add(w.out.scale(0.012)).add(.{ .y = 0.05 * turn });

                    matter.show(.{ .at = spot, .size = (0.018 + 0.040 * own) * strength, .grow = 1.4, .age = 0.08 + 0.76 * turn, .life = 1, .kind = @intCast((round + n) % 4), .flip = (round + n) % 3 == 0 }, seen.eye, seen.up);
                }
            }
        }
    }
}

fn linger(dt: f32) void {
    const scars = @import("swordcloth.zig");

    for (0..slots) |slot| {
        for (0..scars.each) |i| {
            const w = scars.wound(slot, i) orelse continue;
            const tone: blades.Tone = @fromBackingInt(@intCast(w.tone));
            const left = 1 - w.age / w.life;
            const rate: f32 = switch (tone) {
                .flame => 9,
                .flash => 12,
                .water, .venom, .ink => 7,
                .ice => 5,
                .bloom => 4,
                else => 11,
            };

            if (rand() > rate * left * dt * (if (lean) @as(f32, 0.5) else 1)) continue;

            const spot = w.at.add(w.along.scale(spread(w.span * 0.8))).add(w.out.scale(0.015));

            switch (tone) {
                .water, .venom => bit(.{ .kind = .drop, .at = spot.sub(.{ .y = within(0, 0.12) }), .vel = w.out.scale(0.15), .life = within(0.4, 0.8), .size = within(0.004, 0.009), .tint = if (tone == .water) .{ 0.72, 0.90, 0.96 } else .{ 0.01, 0.22, 0.14 }, .floor = groundAt(spot.x, spot.z, spot.y), .drag = 0.4, .fall = 7 }),
                .ice => if (rand() < 0.5) smokeAt(spot, w.out.scale(0.16).sub(.{ .y = 0.22 }), .{ 0.44, 0.68, 0.85 }, 0.08, within(0.14, 0.26), within(0.6, 1.1)) else shed(tone, spot, w.out.scale(0.2)),
                .flame => if (rand() < 0.3) smokeAt(spot.add(.{ .y = 0.06 }), .{ .y = 0.5 }, .{ 0.10, 0.09, 0.085 }, 0.13, within(0.14, 0.28), within(0.7, 1.3)) else shed(tone, spot, w.out.scale(0.15)),
                .flash => if (rand() < 0.45 * left) bolt(.{ .from = spot, .to = spot.add(w.along.scale(spread(0.16))).add(ball().scale(0.06)).add(w.out.scale(0.02)), .life = within(0.07, 0.14), .wide = within(0.0007, 0.0014), .jag = 0.2 }) else shed(tone, spot, w.out.scale(0.25)),
                else => shed(tone, spot, w.out.scale(0.25)),
            }
        }
    }
}

fn shines(tone: blades.Tone) bool {
    return switch (tone) {
        .plasma, .flame, .flash, .crimson => true,
        else => false,
    };
}

fn struck(e: room.Event) void {
    const k = math.clamp01(e.strength);
    const tone = swordmode.toneOf(e.by);
    const look = lookOf(tone);
    const strong = k > 0.55 or e.kind == .finisher;
    const cut = blades.velocity(e.by);
    var way = if (cut.length() > 0.8) cut.normalize() else if (e.dir.length() > 0.1) e.dir.normalize() else seen.right;
    const at = e.at.add(seen.eye.sub(e.at).normalize().scale(0.17));

    way = way.sub(seen.forward.scale(way.dot(seen.forward) * 0.8));
    way = if (way.length() < 0.15) seen.right else way.normalize();

    const size: f32 = 0.5 + 0.35 * k + (if (strong) @as(f32, 0.12) else 0);
    const pale = if (tone == .ice) paler(tone, 0.6) else mix3(look.tint, white, 0.6);

    if (shines(tone)) {
        sprite(.{ .cell = cells.soft, .at = at, .from = 0.26 * size, .to = 0.48 * size, .life = 0.12, .tint = mix3(look.tint, white, 0.2), .gain = 0.30 });
        sprite(.{ .cell = cells.core, .at = at, .from = 0.12 * size, .to = 0.05 * size, .life = 0.07, .tint = pale, .gain = 0.9, .hot = 0.8, .cover = 0.2 });
    }

    blades.burst(at, way, tone, (0.40 + 0.20 * k) * (if (strong) @as(f32, 1.15) else 1));

    for (0..few(if (shines(tone)) 10 + 8 * k else 5)) |_| spark(.{ .at = at.add(ball().scale(0.05)), .vel = way.scale(spread(3.4)).add(ball().scale(2)).add(.{ .y = 0.5 }), .life = within(0.22, 0.6), .wide = within(0.0011, 0.0024), .long = within(1, 1.8), .drag = 3, .fall = 1.1, .tint = white });

    crash(tone, at, way, k);
    if (shines(tone)) ball_of(at, way, (if (look.heat) @as(f32, 56) else 34) + 56 * k, 4.4 + 2 * k, sparkOf(tone));
    flourish(tone, at, way, k);

    glow(.{ .at = at, .tint = if (tone == .ink) white else paler(tone, 0.5), .power = 0.26 + 0.28 * k, .reach = 2.2 + 0.8 * k, .life = 0.18 + 0.1 * k, .hold = 0.03 });
}

fn radiance(at: Vec3, tone: blades.Tone, foe: blades.Tone) void {
    const tint = glare(tone);
    const pale = paler(tone, 0.5);

    sprite(.{ .cell = cells.soft, .at = at, .from = 0.32, .to = 0.6, .life = 0.18, .tint = tint, .gain = 0.26 });
    sprite(.{ .cell = cells.core, .at = at, .from = 0.16, .to = 0.07, .life = 0.09, .tint = pale, .gain = 0.9, .hot = 0.9, .cover = 0.15 });
    line(.{ .at = at, .way = seen.right, .reach = 0.55, .wide = 0.008, .open = 0.02, .life = 0.17, .tint = pale, .hot = 0.95, .level = true, .front = 0.06 });
    ball_of(at, .{ .y = 0.4 }, 110, 6.8, sparkOf(tone));
    ball_of(at, .{ .y = 0.4 }, 44, 5.2, sparkOf(foe));
    flourish(tone, at, .{ .y = 0.6 }, 0.5);
    glow(.{ .at = at, .tint = tint, .power = 0.8, .reach = 4, .life = 0.32, .hold = 0.05 });
}

fn collide(at: Vec3, way: Vec3, a: u8, b: u8) void {
    const tones = [2]blades.Tone{ swordmode.toneOf(a), swordmode.toneOf(b) };

    sprite(.{ .cell = cells.core, .at = at, .from = 0.11, .to = 0.05, .life = 0.07, .tint = white, .gain = 0.9, .hot = 0.9, .cover = 0.2 });
    line(.{ .at = at, .way = seen.right, .reach = 0.36, .wide = 0.006, .open = 0.014, .life = 0.11, .tint = white, .hot = 1, .level = true, .front = 0.06 });

    for (tones, 0..) |tone, i| {
        const out = if (i == 0) way else way.neg();

        sprite(.{ .cell = cells.soft, .at = at.add(out.scale(0.10)), .from = 0.3, .to = 0.6, .life = 0.22, .tint = glare(tone), .gain = 0.2 });
        ball_of(at, out, 58, 5.8, sparkOf(tone));
        if (tone == .flash) zap(at, out, 0.3);
        for (0..few(10)) |_| shed(tone, at.add(ball().scale(0.05)), out.scale(within(0.4, 1.8)));
    }

    glow(.{ .at = at, .tint = white, .power = 0.7, .reach = 2.8, .life = 0.2, .hold = 0.03 });
}

fn shatter(at: Vec3, way: Vec3) void {
    sprite(.{ .cell = cells.soft, .at = at, .from = 0.4, .to = 0.9, .life = 0.2, .tint = white, .gain = 0.3 });
    sprite(.{ .cell = cells.core, .at = at, .from = 0.13, .to = 0.05, .life = 0.08, .tint = white, .gain = 0.9, .hot = 0.9, .cover = 0.15 });
    line(.{ .at = at, .way = seen.right, .reach = 0.5, .wide = 0.008, .open = 0.02, .life = 0.16, .tint = white, .hot = 1, .level = true, .front = 0.06 });
    ball_of(at, way, 90, 6.2, null);

    for (0..few(24)) |_| bit(.{ .kind = .shard, .at = at.add(ball().scale(0.1)), .vel = ball().scale(within(1, 3.6)).add(way.scale(1.4)).add(.{ .y = 1 }), .life = within(0.5, 1.1), .size = within(0.008, 0.030), .tint = mix3(.{ 0.55, 0.59, 0.66 }, white, rand()), .turn = rand() * 6, .spin = spread(12), .tilt = rand() * 6, .floor = groundAt(at.x, at.z, at.y), .drag = 2.4, .fall = 7, .hot = 0.4 });
    for (0..few(4)) |_| smokeAt(at.add(ball().scale(0.12)), ball().scale(0.7).add(way.scale(0.6)), .{ 0.74, 0.76, 0.79 }, within(0.12, 0.22), within(0.3, 0.6), within(0.4, 0.8));

    glow(.{ .at = at, .tint = white, .power = 1.0, .reach = 3.2, .life = 0.26 });
}

fn blast(e: room.Event) void {
    const tone = swordmode.toneOf(e.by);
    const tint = glare(tone);
    const pale = paler(tone, 0.5);
    const body = if (bodyOf(e.to)) |feet| feet.add(.{ .y = 0.95 }) else e.at;
    const mid = body.add(seen.eye.sub(body).normalize().scale(0.16));
    const foot: Vec3 = .{ .x = body.x, .y = groundAt(body.x, body.z, body.y) + 0.06, .z = body.z };
    const cut = blades.velocity(e.by);
    const way = if (cut.length() > 0.8) cut.normalize() else Vec3{ .y = 1 };

    veils[1] = .{ .life = 0.16, .peak = 0.07, .tint = paler(tone, 0.7) };
    blades.burst(mid, way, tone, 1.05);
    sprite(.{ .cell = cells.soft, .at = mid, .from = 0.6, .to = 1.15, .life = 0.3, .tint = tint, .gain = if (shines(tone)) 0.32 else 0.12 });
    sprite(.{ .cell = cells.core, .at = mid, .from = 0.34, .to = 0.12, .life = 0.13, .tint = pale, .gain = if (tone == .ice) 0.6 else 1, .hot = if (tone == .ice) 0.25 else 0.95, .cover = 0.25 });
    line(.{ .at = mid, .way = way, .reach = 0.8, .wide = 0.010, .open = 0.02, .life = 0.12, .tint = pale, .hot = 1, .front = 0.05 });

    switch (tone) {
        .ice, .bloom, .water, .venom, .ink, .abyss => {},
        else => ball_of(mid, way, 190, 7.2, sparkOf(tone)),
    }

    flourish(tone, mid, way, 1.6);
    for (0..few(70)) |_| shed(tone, body.add(.{ .x = spread(0.28), .y = spread(0.6), .z = spread(0.28) }), way.scale(within(0, 1.2)).add(ball().scale(0.7)));

    switch (tone) {
        .flame => burns[e.to] = 0.35,
        .crimson => for (0..2) |i| {
            const step = @as(f32, @floatFromInt(i)) + 1;

            sprite(.{ .cell = cells.gash, .at = mid.add(seen.up.scale(0.12 * step)), .way = way.add(seen.up.scale(0.3 * step)).normalize(), .from = 0.3, .to = 0.62, .tall = 0.05, .age = -0.06 * step, .life = 0.4, .tint = .{ 0.86, 0.03, 0.05 }, .gain = 0.8, .hot = 0.14, .cover = 0.7 });
        },
        .bloom => for (0..few(46)) |_| {
            const turn = rand() * std.math.tau;
            const out: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };

            bit(.{ .kind = .petal, .at = body.add(out.scale(within(0.2, 0.55))).add(.{ .y = spread(0.6) }), .vel = (Vec3{ .x = -out.z, .z = out.x }).scale(within(1.2, 2.8)).add(.{ .y = within(0.4, 2) }), .life = within(1, 2.4), .size = within(0.014, 0.032), .tint = mix3(.{ 0.64, 0.10, 0.30 }, .{ 0.93, 0.44, 0.60 }, rand()), .turn = rand() * 6, .spin = spread(9), .tilt = rand() * 6, .floor = foot.y, .drag = 1.9, .fall = 1.4 });
        },
        else => {},
    }

    ground(foot, .{}, 0.4, 6);
    glow(.{ .at = mid, .tint = pale, .power = 0.9, .reach = 3.8, .life = 0.4, .hold = 0.06 });
}

fn slam(tone: blades.Tone, at: Vec3) void {
    const foot: Vec3 = .{ .x = at.x, .y = groundAt(at.x, at.z, at.y) + 0.04, .z = at.z };

    ball_of(foot, .{ .y = 1 }, 34, 4.2, sparkOf(tone));
    ground(foot, .{}, 0.6, 9);
    glow(.{ .at = foot.add(.{ .y = 0.4 }), .tint = mix3(lookOf(tone).tint, white, 0.3), .power = 0.7, .reach = 2.6, .life = 0.26 });
}

fn quake(tone: blades.Tone, at: Vec3) void {
    const y = groundAt(at.x, at.z, at.y);
    const foot: Vec3 = .{ .x = at.x, .y = y + 0.06, .z = at.z };

    slam(tone, at);

    for (0..5) |i| {
        const turn = (@as(f32, @floatFromInt(i)) + rand()) * std.math.tau / 5.0;
        const out: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };

        smokeAt(foot.add(out.scale(0.35)), out.scale(within(1.4, 2.6)).add(.{ .y = 0.3 }), dusty(soilAt(foot)), 0.26, within(0.5, 0.9), within(0.5, 0.9));
    }

    for (0..few(12)) |_| bit(.{ .kind = .chip, .at = foot, .vel = ball().scale(1.8).add(.{ .y = within(1.4, 3.4) }), .life = within(0.6, 1.1), .size = within(0.007, 0.020), .tint = times(dusty(.stone), within(0.55, 0.95)), .turn = rand() * 6, .spin = spread(14), .tilt = rand() * 6, .floor = y, .drag = 0.6 });
}

fn haunt(slot: u8) void {
    var ghost: Ghost = .{ .life = 0.32, .tint = mix3(glare(swordmode.toneOf(slot)), white, 0.2), .gain = if (slot == swordmode.you) 0.09 else 0.24 };

    for (&ghost.joints, 0..) |*joint, i| joint.* = (swordanim.anchor(slot, i) orelse return).pos;

    ghosts[ghost_at] = ghost;
    ghost_at = (ghost_at + 1) % ghost_cap;
}

fn lick(at: Vec3, vel: Vec3, size: f32, life: f32, lean_way: Vec3) void {
    matter.flame(.{ .age = life * 0.22, .at = at, .vel = vel, .lean = lean_way, .size = size, .grow = within(1.2, 1.7), .life = life, .kind = @intFromFloat(rand() * 3.99), .flip = rand() < 0.5 });
}

fn chill(at: Vec3, vel: Vec3, k: f32) void {
    smokeAt(at, vel.add(.{ .y = -0.35 }), .{ 0.44, 0.68, 0.85 }, within(0.08, 0.16) * k, within(0.4, 0.8), within(0.7, 1.3));
}

fn frosted(g: *const Game) void {
    for (0..slots) |i| {
        const slot: u8 = @intCast(i);

        if (swordmode.toneOf(slot) != .ice or blades.bared[slot]) continue;

        const v = swordmode.view(slot) orelse continue;

        if (!v.alive) continue;

        const b = displayBlade(g, slot) orelse continue;
        const steel = sockets(b, swordmode.steelOf(slot));
        const axis = steel.tip.sub(steel.base);
        const long = axis.length();

        if (long < 0.1 or steel.base.distance(seen.eye) > 16) continue;

        const held = slot == swordmode.you and swordmode.firstPerson();
        const along = axis.scale(1 / long);
        const side = b.edge.sub(along.scale(b.edge.dot(along))).normalize();
        const flat = along.cross(side);
        const swell = 1 + 0.8 * blades.lightOf(slot);

        for (0..11) |n| {
            const at: f32 = @floatFromInt(n);
            const roll = @sin(at * 91.7) * 0.5 + 0.5;
            const turn = at * 2.4;
            const out = side.scale(@cos(turn)).add(flat.scale(@sin(turn) * 0.6));
            const size = (0.050 + 0.115 * roll * roll) * swell * (1 - 0.45 * at / 11);

            matter.grow(.{ .at = steel.base.add(axis.scale(0.06 + 0.86 * at / 10.5)).add(out.scale(0.004)), .way = along.scale(0.95).add(out.scale(0.62)).normalize(), .long = size, .wide = size * 0.17, .seed = at * 1.7, .age = 1, .life = 2, .held = held, .tint = .{ 0.34, 0.72, 1 } }, seen.eye);
        }

        matter.grow(.{ .at = steel.base.add(axis.scale(0.05)), .way = along, .long = long * 1.03, .wide = 0.015, .seed = 2.3, .age = 1, .life = 2, .held = held, .tint = .{ 0.36, 0.74, 1 } }, seen.eye);
    }
}

fn whisper(tone: blades.Tone, at: Vec3, vel: Vec3) void {
    const look = lookOf(tone);
    const floor = groundAt(at.x, at.z, at.y);

    switch (tone) {
        .bloom => bit(.{ .kind = .petal, .at = at, .vel = vel, .life = within(1.6, 2.8), .size = within(0.016, 0.028), .tint = mix3(.{ 0.74, 0.18, 0.39 }, .{ 0.95, 0.52, 0.67 }, rand()), .turn = rand() * 6, .spin = spread(3), .tilt = rand() * 6, .floor = floor, .drag = 1.4, .fall = 0.45 }),
        .ice => if (rand() < 0.4) smokeAt(at, vel.scale(0.5), look.smoke, within(0.05, 0.10), within(0.4, 0.7), within(1.2, 2.0)) else bit(.{ .kind = .shard, .at = at, .vel = vel, .life = within(1.2, 2.2), .size = within(0.005, 0.012), .tint = mix3(look.tint, white, within(0, 0.4)), .turn = rand() * 6, .spin = spread(3), .tilt = rand() * 6, .floor = floor, .drag = 1.4, .fall = 0.35, .hot = 0.4 }),
        .water => smokeAt(at, vel.scale(0.6), look.smoke, within(0.04, 0.09), within(0.4, 0.7), within(1.0, 1.8)),
        .venom, .ink, .abyss => smokeAt(at, vel.scale(0.6), look.smoke, within(0.08, 0.16), within(0.35, 0.65), within(1.0, 1.8)),
        else => spark(.{ .at = at, .vel = vel, .floor = floor, .life = within(1.0, 2.0), .wide = within(0.0018, 0.0036), .long = 0.7, .drag = 1.2, .fall = -0.25, .tint = if (tone == .flame) null else look.tint, .warm = 0.15, .airy = true }),
    }
}

fn touch(slot: u8, at: Vec3) void {
    if (slot < slots) ground(at, .{}, 0.3, 4);
}

fn atmosphere(slot: u8, v: swordmode.View, power: f32, dt: f32) void {
    const w = &wakes[slot];
    const tone = swordmode.toneOf(slot);
    const near = slot == swordmode.you and swordmode.firstPerson();
    const share: f32 = if (lean) 0.5 else 1;
    const charge = if (v.act == .charge) smooth(0, room.charge_red, v.t) else 0;

    w.aura += (2 + 7 * charge) * share * dt;

    while (w.aura > 1) : (w.aura -= 1) {
        const turn = rand() * std.math.tau;
        const out: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const away = if (near) within(1.0, 1.7) else within(0.45, 1.15);
        const round: Vec3 = .{ .x = -out.z, .z = out.x };

        whisper(tone, v.pos.add(out.scale(away)).add(.{ .y = within(0.1, 1.7) }), round.scale(within(0.12, 0.35)).sub(out.scale(charge * 0.5)).add(.{ .y = within(0, 0.18) }));
    }

    if (power > 0.4) {
        const push = blades.velocity(slot).scale(0.9 * dt);

        for (&sparks) |*p| {
            if (!p.airy or p.age >= p.life) continue;

            const far = p.at.sub(v.pos.add(.{ .y = 1 })).length();

            if (far < 1.9) p.vel = p.vel.add(push.scale(1 - far / 1.9));
        }
    }

    w.scuffed = @max(0, w.scuffed - dt);

    const flat: Vec3 = .{ .x = v.vel.x, .z = v.vel.z };
    const pace = flat.length();
    const change = if (w.pace) |old| flat.sub(old) else Vec3{};

    w.pace = if (w.pace) |old| old.lerp(flat, math.clamp01(dt * 9)) else flat;

    const feet = [2]u8{ 12, 20 };

    for (feet, 0..) |bone, i| {
        const foot = (swordanim.anchor(slot, bone) orelse continue).pos;
        const high = foot.y - groundAt(foot.x, foot.z, v.pos.y);
        const down = high < 0.13 or (w.planted[i] and high < 0.19);

        if (down and !w.planted[i] and pace > 1.2) ground(foot, flat.scale(-0.08), math.clamp01(pace * 0.03), 1 + pace * 0.22);
        w.planted[i] = down;

        if (down and w.scuffed == 0 and change.length() > 2.4) {
            w.scuffed = 0.35;
            ground(foot, change.scale(-0.22), 0.3, 6);
        }
    }
}

fn idleRate(tone: blades.Tone) f32 {
    return switch (tone) {
        .flame => 9,
        .plasma, .crimson => 5,
        .flash, .abyss => 7,
        .ice => 6,
        .bloom => 2.5,
        .water, .venom, .ink => 2,
    };
}

fn trail(slot: u8, v: swordmode.View, steel: blades.Edge, power: f32, dt: f32) void {
    const w = &wakes[slot];
    const tone = swordmode.toneOf(slot);
    const look = lookOf(tone);
    const old = w.tip orelse steel.tip;
    const step = steel.tip.sub(old);
    const moved = @min(step.length(), 1.6);

    w.tip = steel.tip;

    if (power > 0.3 and moved > 0.001 and !v.frozen) {
        const way = step.normalize();
        const heavy = v.act == .heavy or v.act == .jumpcut or v.act == .finisher or v.act == .light4 or v.act == .slam or v.act == .dashcut or v.act == .risecut or v.act == .spincut;

        w.run += moved;
        w.smoke += moved;

        const fine: f32 = switch (tone) {
            .flame, .crimson => 0.014,
            .flash => 0.022,
            .bloom, .water, .venom => 0.040,
            else => 0.030,
        };
        const gap = fine * (if (lean) @as(f32, 2.4) else 1);

        while (w.run > gap) : (w.run -= gap) shed(tone, steel.base.lerp(steel.tip, 1.02 - 0.7 * rand() * rand()).sub(step.scale(rand())), way.scale(within(0.2, 2.2)));

        while (w.smoke > (if (lean) @as(f32, 1.1) else 0.6)) : (w.smoke -= if (lean) @as(f32, 1.1) else 0.6) {
            const at = steel.base.lerp(steel.tip, within(0.6, 1)).sub(step.scale(rand()));

            switch (tone) {
                .ice => chill(at, way.scale(within(0.4, 1)), 0.55),
                .ink, .abyss => smokeAt(at, way.scale(within(0.4, 1.2)), look.smoke, look.thick * 0.5, within(0.2, 0.36), within(0.26, 0.5)),
                else => {},
            }
        }

        if (tone == .flame) {
            w.warm += moved;

            while (w.warm > 0.55) : (w.warm -= 0.55) glow(.{ .at = steel.base.lerp(steel.tip, 0.8).sub(step.scale(rand())), .tint = .{ 1, 0.50, 0.17 }, .power = 0.34, .reach = 2.4, .life = 0.42, .hold = 0.06 });
        }

        const y = groundAt(steel.tip.x, steel.tip.z, steel.tip.y);

        if (heavy and v.act != .slam and step.y < 0 and steel.tip.y < y + 0.2 and w.slam != v.serial) {
            w.slam = v.serial;
            slam(tone, steel.tip);
        }
    }

    const charging = v.act == .charge;

    if (tone == .venom and rand() < dt * 3) smokeAt(steel.base.lerp(steel.tip, within(0.15, 1)), .{ .y = 0.10 }, .{ 0.012, 0.105, 0.072 }, within(0.10, 0.18), within(0.14, 0.28), within(0.9, 1.6));
    if (tone == .ice and !lean and rand() < dt * 20) bit(.{ .kind = .shard, .at = steel.base.lerp(steel.tip, within(0.1, 1.05)).add(ball().scale(within(0.03, 0.15))), .vel = ball().scale(0.05), .life = within(1.6, 2.8), .size = 0.0022 + 0.0062 * rand() * rand(), .tint = mix3(look.tint, white, within(0.35, 0.95)), .turn = rand() * 6, .spin = spread(2.2), .tilt = rand() * 6, .floor = groundAt(steel.tip.x, steel.tip.z, steel.tip.y), .drag = 1.6, .fall = 0.10, .hot = 0.7 });
    if (tone == .ice and rand() < dt * 5) chill(steel.base.lerp(steel.tip, within(0.2, 1)), .{ .y = -0.15 }, 0.5);

    if (tone == .flash and rand() < dt * (if (charging) @as(f32, 26) else 6)) {
        const low = within(0.05, 0.7);

        bolt(.{ .from = steel.base.lerp(steel.tip, low), .to = steel.base.lerp(steel.tip, low + within(0.14, 0.32)), .life = within(0.05, 0.09), .wide = within(0.0008, 0.0016), .jag = within(0.10, 0.18) });
    }

    const stoked = @max(power, if (charging) smooth(0, 0.35, v.t) else 0);

    if (stoked > 0.02) w.caught = @min(1, w.caught + dt / 0.15);
    w.alight += std.math.clamp(@min(1, stoked * 1.5) - w.alight, -dt / 0.38, dt / 0.05);
    if (w.alight < 0.01 and stoked <= 0.02) w.caught = 0;
    blades.stoke(slot, w.alight, w.caught);

    const rate: f32 = (if (charging) 50 + 80 * math.clamp01(v.t / room.charge_red) else idleRate(tone) + 34 * w.alight) * (if (lean) @as(f32, 0.5) else 1);

    w.idle += rate * dt;

    while (w.idle > 1) : (w.idle -= 1) {
        shed(tone, steel.base.lerp(steel.tip, within(0.05, 1)).add(ball().scale(if (charging) 0.05 else 0.012)), blades.velocity(slot).scale(0.06));
    }

    if (!charging) w.glint = false;

    if (charging and !w.glint and v.t > room.charge_red) {
        w.glint = true;
        sprite(.{ .cell = cells.core, .at = steel.base, .from = 0.10, .to = 0.04, .life = 0.14, .tint = look.tint, .gain = 0.8, .hot = 0.8, .cover = 0.15 });
        line(.{ .at = steel.base, .way = seen.right, .reach = 0.9, .wide = 0.02, .open = 0.03, .life = 0.24, .tint = mix3(look.tint, white, 0.4), .level = true });
    }

    blades.kindle(slot, if (charging) 0.4 + 0.5 * smooth(0, room.charge_red, v.t) else 0.26);

    if (v.act == .dodge or v.act == .dashcut) {
        const due = [_]f32{ 0.03, 0.10, 0.17 };

        if (w.ghosts < due.len and v.t >= due[w.ghosts] and !(slot == swordmode.you and swordmode.firstPerson())) {
            w.ghosts += 1;
            haunt(slot);
            ground(v.pos, v.vel.scale(-0.12), 0.35, 5);
        }
    } else w.ghosts = 0;

    if (power > 0.3 and w.flared != v.serial) switch (v.act) {
        .risecut => {
            w.flared = v.serial;

            ground(v.pos, .{}, 0.6, 9);
        },
        .spincut => {
            w.flared = v.serial;
            ground(v.pos, .{}, 0.5, 9);
        },
        else => {},
    };
}

pub fn event(g: *Game, e: room.Event) void {
    const k = math.clamp01(e.strength);
    const way = if (e.dir.length() < 0.1) Vec3{ .y = -1 } else e.dir.normalize();
    switch (e.kind) {
        .swing => {},
        .warn => if (e.by < slots) {
            warnings[e.by].age = 0;
        },
        .clash, .block, .perfect => {
            // Animation consumes this event before this frame's final IK solve.
            for (&parries) |*pending| {
                if (pending.* != null) continue;
                pending.* = .{ .e = e };
                return;
            }
            _ = strike(g, e, false);
        },
        // The room emits these only after applying damage. The two scripted
        // finisher contacts share an action serial but have distinct strengths.
        .hit, .finisher => if (e.by < slots and e.to < slots and e.strength > 0) {
            blades.hit(e.by, e.serial, e.kind == .finisher and k > 0.85);
            struck(e);

            if (e.kind == .finisher) {
                if (k > 0.85) blast(e) else veils[0] = .{ .life = 0.62, .peak = 0.7 };
            }
        },
        .bash => {
            if (bodyOf(e.to)) |foe| ground(foe, way, 0.5, 8);
        },
        .broken => {
            shatter(e.at, way);
            tear(e.at, slideOf(e.to, way), 0.42, 0.055, white);
            splinters(e.at, way, 40);
            if (e.by < slots) ball_of(e.at, way, 40, 7.4, sparkOf(swordmode.toneOf(e.by)));
            if (bodyOf(e.to)) |foe| ground(foe, way, 0.9, 14);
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
            for (0..few(6)) |_| bit(.{ .kind = .chip, .at = at, .vel = normal.scale(within(0.8, 2.6)).add(ball().scale(1.2)), .life = within(0.4, 0.9), .size = within(0.008, 0.024), .tint = times(dusty(.stone), within(0.5, 0.9)), .turn = rand() * 6, .spin = spread(14), .tilt = rand() * 6, .floor = groundAt(at.x, at.z, at.y), .drag = 0.8 });
        },
        .slip => {
            if (bodyOf(e.to)) |me| ground(me, way, 0.35, 7);
        },
        .land => {
            touch(e.by, e.at);
            ground(e.at, .{}, 0.4 + 0.7 * k, 12 + 8 * k);
            blow(e.at, .{ .y = 0.6 }, 2.4, 1.6 + 1.8 * k);
            if (e.act == .slam and e.by < slots) quake(swordmode.toneOf(e.by), e.at);
        },
        .step => {
            ground(e.at, way.neg(), k, 6);
            touch(e.by, e.at);
        },
        .fall => ground(e.at, way, 0.9, 16),
        .round => {},
    }
}

pub fn kick(_: *const Game) Kick {
    return .{};
}

pub fn lit(at: Vec3) ?[2]Rgb {
    if (disabled) return null;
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
    if (disabled) return;
    clock += real;
    const step = real;
    const spark_step = real;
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

    for (&sprites) |*p| {
        if (p.age >= p.life) continue;

        p.age += real;
        if (p.age > 0) p.at = p.at.add(p.vel.scale(real));
        p.vel = p.vel.scale(@exp(-3.6 * real));
    }

    for (&bolts) |*b| b.age += real;
    for (&ghosts) |*b| b.age += real;
    for (&veils) |*b| b.age += real;
    for (&contacts) |*c| c.age += real;
    for (&flashes) |*f| f.age += real;
    for (&glows) |*b| b.age += real;
    for (&marks) |*m| m.age += step;

    for (&dents) |*row| {
        for (row) |*d| d.age += step;
    }

    for (0..slots) |i| follow(g, @intCast(i), dt);

    // Resolve after sampling the final posed edges and aging existing particles.
    for (&parries) |*entry| {
        if (entry.*) |*p| {
            // Bound corrections to the existing visible hold on a shield.
            p.wait += dt;
            if (strike(g, p.e, p.wait <= 0.04)) entry.* = null;
        }
    }

    for (&burns, 0..) |*left, i| {
        if (left.* <= 0) continue;

        left.* -= dt;

        if (rand() > dt * (if (lean) @as(f32, 10) else 20) * math.clamp01(left.* * 1.6 + 0.2)) continue;

        const bones = [_]usize{ 1, 2, 3, 4, 8, 9 };
        const at = (swordanim.anchor(@intCast(i), bones[@intFromFloat(rand() * 5.99)]) orelse continue).pos;

        lick(at.add(ball().scale(0.07)), .{ .x = spread(0.2), .y = within(0.4, 1), .z = spread(0.2) }, within(0.045, 0.10), within(0.25, 0.5), .{});
        shed(.flame, at, .{ .y = 0.4 });
        if (rand() < 0.2) smokeAt(at.add(.{ .y = 0.2 }), .{ .y = 1 }, .{ 0.07, 0.06, 0.055 }, 0.14, within(0.3, 0.5), within(0.6, 1));
    }

    linger(dt);

    var broken: [12]matter.Broken = undefined;

    blades.tick(real);

    for (broken[0..matter.update(real, &broken)]) |c| {
        const floor = groundAt(c.at.x, c.at.z, c.at.y);

        for (0..few(3 + 5 * c.long)) |_| bit(.{ .kind = .shard, .at = c.at.add(c.way.scale(c.long * rand())), .vel = ball().scale(0.9).add(c.way.scale(0.5)), .life = within(0.5, 1), .size = within(0.012, 0.03) + 0.02 * c.long, .tint = mix3(c.tint, white, within(0.3, 1)), .turn = rand() * 6, .spin = spread(9), .tilt = rand() * 6, .floor = floor, .drag = 1.4, .fall = 7, .hot = 0.4 });
        if (rand() < 0.35) chill(c.at, .{}, 0.7);
    }

    drift(step);
}

pub fn clearSweep(slot: u8) void {
    blades.clear(slot);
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
    return .{ .hilt = hilt, .tip = hilt.add(direction.scale(room.Arsenal.reach(swordmode.steelOf(slot)))), .edge = rotated, .shield = if (b.shield != null) .{ .at = cam.eye.sub(x.scale(0.39 - 0.20 * lift)).sub(y.scale(0.35 - 0.21 * lift)).add(z.scale(0.54 + 0.16 * lift)), .face = z.add(x.scale(-0.28)).normalize(), .up = y } else null };
}

// Local steel endpoints measured from the seven authored GLBs. Heads and
// hafted weapons sweep only their striking faces, never the wooden shaft.
fn sockets(b: swordanim.Blade, weapon: u8) blades.Edge {
    const span = b.tip.sub(b.hilt);
    const axis = span.normalize();
    const edge = b.edge.sub(axis.scale(b.edge.dot(axis))).normalize();
    const scale = span.length() / room.Arsenal.reach(weapon);
    const local: [4]f32 = switch (weapon) {
        0 => .{ 0.081, 0, 0.949, -0.017 },
        1 => .{ 0.101, 0, room.Arsenal.sword_length, 0 },
        2 => .{ 0.178, 0, room.Arsenal.sword_length, 0 },
        3 => .{ 0.582, 0.24, 0.922, 0.193 },
        4 => .{ 0.708, 0.066, 0.939, 0.042 },
        5 => .{ 1.065, 0.22, 1.246, 0.224 },
        6 => .{ 0.795, 0, 1.349, 0 },
        else => return .{ .base = b.hilt.lerp(b.tip, 0.12), .tip = b.tip },
    };
    return .{
        .base = b.hilt.add(axis.scale(local[0] * scale)).add(edge.scale(local[1] * scale)),
        .tip = b.hilt.add(axis.scale(local[2] * scale)).add(edge.scale(local[3] * scale)),
    };
}

fn nearest(a: blades.Edge, b: blades.Edge) Vec3 {
    const u = a.tip.sub(a.base);
    const v = b.tip.sub(b.base);
    const d = a.base.sub(b.base);
    const uu = @max(0.000001, u.dot(u));
    const vv = @max(0.000001, v.dot(v));
    const uv = u.dot(v);
    const det = uu * vv - uv * uv;
    var x = if (det > 0.000001) math.clamp01((uv * v.dot(d) - vv * u.dot(d)) / det) else 0;
    const y = math.clamp01((v.dot(d) + uv * x) / vv);
    x = math.clamp01((uv * y - u.dot(d)) / uu);
    return a.base.add(u.scale(x)).lerp(b.base.add(v.scale(y)), 0.5);
}

fn steelContact(e: room.Event) Vec3 {
    const a = swordanim.blade(e.by) orelse return e.at;
    const b = swordanim.blade(e.to) orelse return e.at;
    return nearest(sockets(a, swordmode.steelOf(e.by)), sockets(b, swordmode.steelOf(e.to)));
}

fn follow(g: *Game, slot: u8, dt: f32) void {
    const w = &warnings[slot];
    w.age += dt;
    const v = swordmode.view(slot) orelse {
        w.on = 0;
        wakes[slot] = .{};
        return blades.clear(slot);
    };
    if (!v.alive) {
        w.on = 0;
        wakes[slot] = .{};
        return blades.clear(slot);
    }
    const b = displayBlade(g, slot) orelse return blades.clear(slot);
    const weapon = swordmode.steelOf(slot);
    const held = slot == swordmode.you and swordmode.firstPerson();
    const power = if (v.act == .finisher)
        @max(window(v.t, 0.16, 0.68), window(v.t, 0.99, 1.26))
    else if (v.act.cuts()) blk: {
        const span = room.spec(v.kit, v.act);
        break :blk window(v.t, span.open, span.close);
    } else 0;
    w.on += ((if (v.red and (v.act == .charge or v.act == .heavy)) @as(f32, 1) else 0) - w.on) * (1 - @exp(-dt * 18));
    blades.weigh(slot, switch (weapon) {
        3, 4 => 1.25,
        5 => 1.45,
        else => 1,
    });
    blades.sample(slot, sockets(b, weapon), v.pos, dt, power, v.frozen, weapon, held, v.serial, swordmode.toneOf(slot));
    atmosphere(slot, v, power, dt);
    trail(slot, v, sockets(b, weapon), power, dt);
}

fn window(t: f32, open: f32, close: f32) f32 {
    return smooth(@max(0.0, open - 0.20), open - 0.045, t) * (1 - smooth(close + 0.046, close + 0.185, t));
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
    const share: f32 = if (seen.night > 0.5) 0.34 else 0.12;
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
                if (spots[q[0]].k + spots[q[1]].k + spots[q[2]].k + spots[q[3]].k < 0.001) continue;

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

        const gap = b.at.sub(seen.eye).length();

        if (gap < @as(f32, if (b.size < 0.013) 0.24 else 0.55)) continue;

        const flat = @cos(b.tilt + b.turn * 0.8);
        const x = seen.right.scale(@cos(b.turn)).add(seen.up.scale(@sin(b.turn))).scale(b.size);
        const y = seen.up.scale(@cos(b.turn)).sub(seen.right.scale(@sin(b.turn))).scale(b.size * (0.25 + 0.75 * @abs(flat)));
        const wide: f32 = if (b.kind == .thread) 0.22 else if (b.kind == .shard) 0.42 else 1;
        const clear: f32 = if (b.kind == .shard) 0.5 else 1;
        const c = switch (b.kind) {
            .leaf => cells.leaf,
            .chip => cells.chip,
            .flake => cells.flake,
            .sliver, .thread, .drop => cells.sliver,
            .petal => cells.petal,
            .shard => cells.shard,
        };
        const light = if (b.kind == .shard or b.kind == .petal) 0.93 + 0.07 * flat else 0.72 + 0.28 * flat;
        const y2 = y.scale(wide);

        quad(c, .{ b.at.sub(x).add(y2), b.at.add(x).add(y2), b.at.add(x).sub(y2), b.at.sub(x).sub(y2) }, .{ .tint = times(b.tint, light), .gain = a * (0.4 + 0.6 * clear), .cover = a * clear, .hot = b.hot * a * (if (b.kind == .shard) @as(f32, 0.8) else 1 - smooth(0, 0.3, k)) });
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
        const limit = @min(0.12 * projected, if (s.long > 2.5) @as(f32, 0.42) else if (s.filing == .none) @as(f32, 0.27) else 0.23);
        const ago = @min(shutter, limit / @max(fast, 0.01));
        const span = fast * ago;
        const back = s.at.sub(s.vel.scale(ago)).sub(.{ .y = 0.5 * s.fall * ago * ago });
        const away = s.at.distance(seen.eye);
        const need = away * tall;
        const half = @max(s.wide, need) * (1 - 0.26 * k) * (if (s.filing != .none and !swordmode.firstPerson()) @as(f32, 2.65) else 1.5);
        const a = (1 - smooth(0.54, 1, k)) * @min(1, @max(0.62, s.wide / @max(need, 0.001)));

        if (s.bounced > 0 and s.bounced < 3 and s.since < 0.13) {
            const g = (1 - s.since / 0.13) * (1 - 0.7 * k) * (if (s.bounced == 1) @as(f32, 0.55) else 0.3);
            const r = 0.07 + 0.05 * g;
            const c: Vec3 = .{ .x = s.at.x, .y = s.floor + 0.012, .z = s.at.z };

            quad(cells.core, .{ c.add(.{ .x = -r, .z = -r }), c.add(.{ .x = r, .z = -r }), c.add(.{ .x = r, .z = r }), c.add(.{ .x = -r, .z = r }) }, .{ .tint = s.tint orelse amber, .gain = g });
        }

        const silver = s.filing == .silver;
        const tint = switch (s.filing) {
            .silver => if (s.tint) |c| mix3(mix3(c, white, 0.6), c, heat) else mix3(.{ 0.92, 0.96, 1 }, .{ 0.32, 0.42, 0.55 }, heat),
            .gold => mix3(.{ 1, 0.88, 0.67 }, .{ 0.55, 0.36, 0.17 }, heat),
            .none => if (s.tint) |c| (if (s.airy) c else mix3(mix3(c, white, 0.45), c, smooth(0, 0.3, k))) else heatOf(heat),
        };
        const glow_head = if (s.airy) a * 0.12 else a * (1 - smooth(0.16, 0.77, heat));
        if (span > half) {
            const axis = s.vel.cross(s.at.sub(seen.eye)).normalize();
            const tail = axis.scale(half * 0.47);
            const head = axis.scale(half);
            const hot = if (s.filing == .none) @as(f32, 0.54) else 0.95;
            const cooled: Rgb = if (s.tint) |c| c else if (silver) .{ 0.35, 0.45, 0.56 } else if (s.filing == .gold) .{ 0.72, 0.49, 0.25 } else .{ 1, 0.19, 0.012 };
            mixed(cells.spark, .{ back.sub(tail), s.at.sub(head), s.at.add(head), back.add(tail) }, .{ 0, 0, 1, 1 }, .{ .tint = cooled, .gain = a * 0.48, .cover = a * 0.22 }, .{ .tint = tint, .gain = a, .hot = glow_head * hot, .cover = a * 0.46 });
        }
        if (span <= half or s.wide >= 0.0036) facingQuad(cells.core, s.at, half * (if (span <= half) @as(f32, 1.0) else 1.48), 0, .{ .tint = tint, .gain = a, .hot = glow_head });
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

        ribbon(if (l.level) cells.lens else cells.ray, at.sub(way.scale(reach)), at.add(way.scale(reach)), half * (if (l.level) @as(f32, 2.2) else 1), .{ .tint = l.tint, .gain = a * 0.95, .hot = a * l.hot, .cover = if (l.level) a * 0.4 else a });
    }
}

fn jitter(seed: f32, n: f32) f32 {
    const x = @sin(n * 12.9898 + seed * 78.233) * 437.585;

    return (x - @floor(x)) * 2 - 1;
}

fn streak(from: Vec3, to: Vec3, seed: f32, jag: f32, wide: f32, comptime parts: usize, ink: Ink) [parts + 1]Vec3 {
    const way = to.sub(from);
    const long = way.length();
    var path: [parts + 1]Vec3 = @splat(from);

    if (long < 0.001) return path;

    const x = sideOf(way.normalize());
    const y = x.cross(way).normalize();

    for (0..parts + 1) |i| {
        const n: f32 = @floatFromInt(i);
        const t = n / parts;
        const loose = jag * long * smooth(0, 0.2, t) * (0.6 + 0.4 * t);
        const turn: f32 = if (i % 2 == 0) 1 else -1;

        path[i] = from.lerp(to, t + 0.05 * jitter(seed, n + 40) * smooth(0, 0.2, t)).add(x.scale(turn * loose * (0.35 + 0.65 * @abs(jitter(seed, n))))).add(y.scale(loose * jitter(seed, n + 20)));
    }

    var last: [2]Vec3 = undefined;

    for (path, 0..) |p, i| {
        const run = path[@min(i + 1, parts)].sub(path[i -| 1]);
        const half = @max(wide, p.distance(seen.eye) * 0.0005) * 4.4 * (1 - 0.72 * @as(f32, @floatFromInt(i)) / parts);
        const side = run.cross(p.sub(seen.eye)).normalize().scale(half);
        const next = [2]Vec3{ p.sub(side), p.add(side) };

        if (i > 0) mixed(cells.ray, .{ last[0], next[0], next[1], last[1] }, .{ 0.49, 0, 0.51, 1 }, ink, ink);
        last = next;
    }

    return path;
}

fn drawBolts() void {
    for (bolts) |b| {
        if (b.age >= b.life or b.age < 0) continue;
        if (!gfx.sphereVisible(b.from, 0.6)) continue;

        const k = b.age / b.life;
        const a = 1 - smooth(0.30, 1, k);
        const grown = 0.35 + 0.65 * smooth(0, 0.035, b.age + 0.01);
        const ink: Ink = .{ .tint = .{ 1, 0.76, 0.16 }, .gain = a * 0.7, .hot = a, .cover = a * 0.35 };
        const wide = b.wide * (1 - 0.6 * k);
        const from = towardEye(b.from, 0.03);
        const to = towardEye(b.from.lerp(b.to, grown), 0.03);
        const path = streak(from, to, b.seed, b.jag, wide, if (lean) 6 else 11, ink);

        for (0..b.forks) |i| {
            const n: f32 = @floatFromInt(i);
            const at = path[2 + (if (lean) @as(usize, 2) else 3) * i];
            const out = to.sub(from).scale(0.34 - 0.08 * n);
            const bent = sideOf(out.normalize()).scale(jitter(b.seed, 60 + n)).add(seen.up.scale(jitter(b.seed, 70 + n))).scale(out.length() * 0.9);

            _ = streak(at, at.add(out).add(bent), b.seed + 5 + n, b.jag, wide * 0.6, if (lean) 3 else 5, ink);
        }
    }
}

fn drawSprites() void {
    for (sprites) |p| {
        if (p.age >= p.life or p.age < 0) continue;

        const k = p.age / p.life;
        const size = p.from + (p.to - p.from) * (1 - (1 - k) * (1 - k) * (1 - k));
        const a = (1 - smooth(0.3, 1, k)) * (if (p.cell.x == cells.bubble.x and p.cell.y == cells.bubble.y) smooth(0.9, 1.9, p.at.distance(seen.eye)) else 1);
        const ink: Ink = .{ .tint = p.tint, .gain = p.gain * a, .hot = p.hot * a * (1 - 0.5 * k), .cover = p.cover * a };

        if (p.flat) {
            const at = towardEye(p.at, 0.012);

            quad(p.cell, .{ at.add(.{ .x = -size, .z = -size }), at.add(.{ .x = size, .z = -size }), at.add(.{ .x = size, .z = size }), at.add(.{ .x = -size, .z = size }) }, ink);
            continue;
        }

        if (p.dome) {
            const wide = seen.right.scale(size);
            const crown = p.at.add(.{ .y = size });
            const half: Cell = .{ .x = p.cell.x, .y = p.cell.y, .w = p.cell.w / 2, .h = p.cell.h };

            mixed(half, .{ crown.sub(wide), p.at.sub(wide), p.at.add(wide), crown.add(wide) }, .{ 0, 0, 1, 1 }, ink, .{ .tint = p.tint });
            continue;
        }

        const at = towardEye(p.at, 0.05);

        if (p.way.dot(p.way) > 0.1) {
            ribbon(p.cell, at.sub(p.way.scale(size)), at.add(p.way.scale(size)), size * p.tall * (1 - 0.6 * k), ink);
            continue;
        }

        const x = seen.right.scale(@cos(p.turn) * size).add(seen.up.scale(@sin(p.turn) * size));
        const y = seen.up.scale(@cos(p.turn) * size * p.tall).sub(seen.right.scale(@sin(p.turn) * size * p.tall));

        quad(p.cell, .{ at.sub(x).add(y), at.add(x).add(y), at.add(x).sub(y), at.sub(x).sub(y) }, ink);
    }
}

fn drawGhosts() void {
    const limbs = [_]struct { a: u8, b: u8, w: f32 }{ .{ .a = 4, .b = 0, .w = 0.25 }, .{ .a = 7, .b = 8, .w = 0.085 }, .{ .a = 8, .b = 9, .w = 0.07 }, .{ .a = 15, .b = 16, .w = 0.085 }, .{ .a = 16, .b = 17, .w = 0.07 }, .{ .a = 10, .b = 11, .w = 0.125 }, .{ .a = 11, .b = 12, .w = 0.095 }, .{ .a = 18, .b = 19, .w = 0.125 }, .{ .a = 19, .b = 20, .w = 0.095 } };

    for (ghosts) |b| {
        if (b.age >= b.life) continue;

        const a = b.gain * (1 - smooth(0, 1, b.age / b.life));
        const ink: Ink = .{ .tint = b.tint, .gain = a, .cover = 0.2 * a };

        for (limbs) |l| {
            const way = b.joints[l.b].sub(b.joints[l.a]).scale(0.34);

            ribbon(cells.limb, b.joints[l.a].sub(way), b.joints[l.b].add(way), l.w * 1.15, ink);
        }

        facingQuad(cells.soft, b.joints[5].add(.{ .y = 0.08 }), 0.20, 0, ink);
    }
}

fn drawVeils() void {
    const at = seen.eye.add(seen.forward.scale(0.3));
    const x = seen.right.scale(0.9);
    const y = seen.up.scale(0.7);

    for (veils) |b| {
        if (b.age >= b.life) continue;

        const k = b.age / b.life;
        const a = b.peak * smooth(0, 0.16, k) * (1 - smooth(0.62, 1, k));

        quad(cells.flat, .{ at.sub(x).add(y), at.add(x).add(y), at.add(x).sub(y), at.sub(x).sub(y) }, .{ .tint = b.tint, .gain = a, .cover = a });
    }
}

fn drawFlashes() void {
    for (flashes) |f| {
        if (f.age >= f.life) continue;

        const k = f.age / f.life;
        const a = 1 - smooth(0.25, 1, k);
        const at = towardEye(f.at, 0.05);
        if (f.steel) {
            const core = 1 - smooth(0.008, 0.046, f.age);
            const beam = 1 - smooth(0.012, 0.092, f.age);
            // World anchor remains fixed. Orient just the narrow star in
            // the view plane so the glint also reads along the cutting axis.
            const x = f.way.dot(seen.right);
            const y = f.way.dot(seen.up);
            const dir = if (x * x + y * y > 0.02) seen.right.scale(x).add(seen.up.scale(y)).normalize() else seen.right;
            const up = seen.forward.cross(dir);
            facingQuad(cells.soft, at, f.size * 1.18, 0, .{ .tint = f.tint, .gain = a * 0.53 });
            if (beam > 0) {
                const glint = Ink{ .tint = f.tint, .gain = beam, .hot = 0.72 * beam, .cover = 0.36 * beam };
                const length = f.size * (0.58 + 0.56 * beam);
                ribbon(cells.ray, at.sub(dir.scale(length)), at.add(dir.scale(length)), length * 0.103, glint);
                ribbon(cells.ray, at.sub(up.scale(length * 0.58)), at.add(up.scale(length * 0.58)), length * 0.071, glint);
            }
            if (core > 0) facingQuad(cells.core, at, f.size * 0.33, 0, .{ .tint = hot_white, .gain = core, .hot = core, .cover = 0.43 * core });
            continue;
        }
        const grow = 0.72 + 0.28 * smooth(0, 0.25, k);

        const long = f.way.scale(f.size * grow);
        const pale = a * (1 - smooth(0.15, 0.90, k));
        facingQuad(cells.core, at, f.size * (0.21 + 0.13 * k), 0, .{ .tint = hot_white, .gain = pale, .hot = pale, .cover = 0.27 * pale });
        facingQuad(cells.soft, at, f.size * (0.48 + 0.36 * k), 0, .{ .tint = f.tint, .gain = 0.39 * a });

        ribbon(cells.rip, at.sub(long.scale(0.4 + 0.2 * f.turn)), at.add(long.scale(0.8 - 0.2 * f.turn)), f.size * (0.4 - 0.16 * k), .{ .tint = f.tint, .gain = a, .hot = a, .cover = a * 0.85 });
    }
}

fn drawEdges(g: *const Game, first: bool) void {
    for (contacts, 0..) |c, i| {
        if (c.age >= 0.095) continue;
        const slot: u8 = @intCast(i);
        const b = displayBlade(g, slot) orelse continue;
        const held = first and i == swordmode.you;
        const steel = sockets(b, swordmode.steelOf(slot));
        const axis = steel.tip.sub(steel.base);
        const along = math.clamp01(c.at.sub(steel.base).dot(axis) / @max(0.001, axis.dot(axis)));
        const at = steel.base.lerp(steel.tip, along);
        const gap = at.distance(c.at);
        if (gap > 0.18) continue;
        const k = c.strength * (1 - smooth(0.012, 0.095, c.age)) * (1 - smooth(0.045, 0.18, gap));
        const tint: Rgb = .{ 0.91, 0.92, 0.96 };
        facingQuad(cells.core, towardEye(at, 0.009), 0.064, 0, .{ .held = held, .tint = tint, .gain = k, .hot = 0.46 * k });
    }
}

fn drawWarnings() void {
    for (warnings, 0..) |w, i| {
        if (w.on < 0.02) continue;

        const b = swordanim.blade(@intCast(i)) orelse continue;
        const burst = 1 - smooth(0, 0.28, w.age);
        // Preserve the heavy-attack tell without using the damage colour.
        const at = towardEye(b.hilt.add(.{ .y = 0.12 }), 0.05);
        facingQuad(cells.core, at, 0.05 + 0.03 * burst, 0, .{ .tint = .{ 1, 0.76, 0.44 }, .gain = w.on, .hot = burst * 0.35 });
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

pub fn drawShield(r: *gfx.Renderer, slot: u8, at: Vec3, face: Vec3, up: Vec3) void {
    if (slot >= slots) return;

    const plate = &plates[@backingInt(worn[slot])];
    const size = gfx.pixelSize(at, 0.6);
    const model = (if (size >= (if (lean) 420 else 150)) plate.full else if (size >= 45) plate.lods[0] else plate.lods[1]) orelse plate.full orelse return;
    const z = face.normalize();
    const x = up.cross(z).normalize();

    r.drawAuthoredModel(model, mesh.transform(at, .{ .x = x, .y = z.cross(x), .z = z }, 1));
}

const Turn = struct { angle: f32 = 0, at: f32 = 0 };
var turns: [slots]Turn = @splat(.{});

fn presented(slot: u8, middle: Vec3, along: Vec3, cut: Vec3) Vec3 {
    if (slot >= slots) return cut;

    const flat = cut.cross(along);
    const t = &turns[slot];
    const dt = @min(@abs(clock - t.at), 0.1);

    t.at = clock;

    if (dt > 0) {
        const look = seen.eye.sub(middle).normalize();
        const across = look.dot(cut);
        const fronting = look.dot(flat);
        const broad = smooth(0.25, 0.6, @sqrt(across * across + fronting * fronting));
        var want = std.math.atan2(across, fronting);

        while (want - t.angle > std.math.pi / 2.0) want -= std.math.pi;
        while (want - t.angle < -std.math.pi / 2.0) want += std.math.pi;

        if (want > 1.75) want -= std.math.pi;
        if (want < -1.75) want += std.math.pi;

        const calm = 1 - smooth(2.5, 9, blades.velocity(slot).length());
        const held = slot == swordmode.you and swordmode.firstPerson();
        const goal = if (held) 0 else std.math.clamp(want, -1.15, 1.15) * calm * broad;

        t.angle += (goal - t.angle) * (1 - @exp(-(if (calm < 0.5) @as(f32, 26) else 9) * dt));
    }

    return cut.scale(@cos(t.angle)).sub(flat.scale(@sin(t.angle)));
}

pub fn drawSword(r: *gfx.Renderer, slot: u8, hilt: Vec3, tip: Vec3, edge: Vec3) bool {
    const line_of = tip.sub(hilt);
    const long = line_of.length();
    const id = swordmode.steelOf(slot);
    const model_id = if (steels[id].full != null) id else @as(u8, @intFromBool(room.Arsenal.kits[id] == .long));
    const own = if (id < 3) ownSword() else null;
    const steel_of = own orelse &steels[model_id];
    const size = gfx.pixelSize(hilt, long);
    const model = (if (size >= (if (lean) 520 else 190)) steel_of.full else if (size >= 60) steel_of.lods[0] else steel_of.lods[1]) orelse steel_of.full orelse return false;
    const y = line_of.scale(1 / @max(long, 0.01));
    const cut = edge.sub(y.scale(edge.dot(y))).normalize();
    const x = if (own != null) presented(slot, hilt.lerp(tip, 0.5), y, cut) else cut;
    const s = long / (if (own != null) room.Arsenal.sword_length else room.Arsenal.reach(model_id));

    const forged = r.forged_metal;
    const packed_ao = r.mr_ao;
    defer r.forged_metal = forged;
    defer r.mr_ao = packed_ao;

    if (slot < blades.bared.len) blades.bared[slot] = own != null;

    if (own != null) {
        r.forged_metal = true;
        r.mr_ao = true;
    }

    const pose = mesh.transform(hilt, .{ .x = x, .y = y, .z = x.cross(y) }, s);

    r.drawAuthoredModel(model, pose);

    if (own != null and r.phase == .main) hotsteel.put(slot, model, pose, slot == swordmode.you and swordmode.firstPerson(), @backingInt(swordmode.toneOf(slot)));

    return true;
}

fn linear(c: [3]f32, gain: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, c) |*o, v| o.* = std.math.pow(f32, @max(v, 0), 2.2) * gain;

    return out;
}

pub fn draw(r: *gfx.Renderer, g: *const Game, view: View) void {
    if (disabled or !ready or r.phase != .main or !swordmode.active()) return;

    seen = view;
    seen.night = r.environment.night;
    seen.rain = r.environment.rain;
    used = 0;

    const lamps = drawLamps();

    drawVeils();

    const veiled = used;

    warmGround(lamps);

    drawMarks();
    drawDents();
    drawDrift();
    drawPuffs();
    drawBits();

    const first = swordmode.firstPerson();
    const swept = blades.prepare(view.eye);
    drawEdges(g, first);
    drawWarnings();
    drawGhosts();
    drawSprites();
    drawFlashes();
    drawBolts();
    drawLines();
    drawSparks();

    _ = matter.prepare(view.eye, view.up);

    frosted(g);
    remnants();

    const formed = matter.busy();

    if (used == 0 and !swept and !formed and !hotsteel.busy()) return;

    const project = gfx.eyeProjection(view.eye);

    rlgl.rlDrawRenderBatchActive();

    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.enable(gl.depth_test, true);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(false);

    if (used > 0) {
        gl.use(program);
        gl.setMatrix(locs[0], &project);
        gl.bind(0, gl.flat, atlas);
        gl.array(array);
        gl.refill(stream, std.mem.sliceAsBytes(vertices[0..used]));

        if (lamps > 0) {
            gl.blendMode(0x0306, 1);
            gl.drawElements(0, @intCast(lamps / 4 * 6), false);
        }

        if (veiled > lamps) {
            gl.blendMode(1, 0x0303);
            gl.drawElements(lamps / 4 * 6, @intCast((veiled - lamps) / 4 * 6), false);
        }
    }

    matter.drawIce(&project, r.sun_dir, seen.night);

    const light: blades.Light = .{
        .sun = r.sun_dir.normalize(),
        .color = linear(r.sun_light, 2.6),
        .sky = linear(r.sky_fill, 1),
        .night = seen.night,
    };

    hotsteel.draw(&project, .{ view.eye.x, view.eye.y, view.eye.z }, clock, blades.steelSheets(), &blades.stoked, light);

    if (swept) blades.draw(&project, clock, light);

    matter.drawFire(&project);

    if (used > veiled) {
        gl.use(program);
        gl.bind(0, gl.flat, atlas);
        gl.array(array);
        gl.blendMode(1, 0x0303);
        gl.drawElements(veiled / 4 * 6, @intCast((used - veiled) / 4 * 6), false);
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
    blades.warm();
    hotsteel.warm();
    matter.warm();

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
    blades.drop();
    matter.drop();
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

fn burstShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const r_ = @sqrt(x * x + y * y);
    var ray: f32 = 0;

    for (0..15) |i| {
        const n: f32 = @floatFromInt(i);
        const turn = (n + 0.7 * noise(n * 1.37 + 0.3, 4.5, 64)) * std.math.tau / 15.0;
        const long = 0.34 + 0.64 * std.math.pow(f32, noise(n * 2.71 + 0.4, 9.5, 64), 1.3);
        const along = x * @cos(turn) + y * @sin(turn);
        const off = @abs(y * @cos(turn) - x * @sin(turn));

        if (along <= 0 or along >= long) continue;

        ray = @max(ray, 1 - smooth(0.35, 1, off / (0.052 * (1 - along / long) + 0.002)));
    }

    const heart = 1 - smooth(0.05, 0.24, r_);
    const full = @max(ray, heart);

    return .{ full * (1 - smooth(0.35, 0.95, r_) * 0.7), @max(full, 0.55 * std.math.pow(f32, math.clamp01(1 - r_), 2)), full };
}

fn bubbleShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const r_ = @sqrt(x * x + y * y);
    const in = 1 - smooth(0.91, 0.97, r_);
    const turn = (std.math.atan2(y, x) + std.math.pi) / std.math.tau;
    const torn = 0.3 + 0.7 * smooth(0.3, 0.7, noise(turn * 9, 5.5, 9) * 0.7 + noise(turn * 28, 2.5, 28) * 0.3);
    const rim = bell(r_ - 0.92, 0.022) * torn;
    const skin = std.math.pow(f32, math.clamp01(r_ / 0.92), 7) * 0.42 * in * torn;

    return .{ rim * 0.9, @min(1, rim + skin), @min(1, rim * 0.8 + skin * 0.7) };
}

fn raysShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const r_ = @sqrt(x * x + y * y);
    const turn = (std.math.atan2(y, x) + std.math.pi) / std.math.tau;
    const n = noise(turn * 24, 3.5, 24) * 0.65 + noise(turn * 60, 8.5, 60) * 0.35;
    const beam = smooth(0.42, 0.78, n) * smooth(0.08, 0.3, r_) * std.math.pow(f32, math.clamp01(1 - r_ / (0.62 + 0.38 * n)), 0.8);

    return .{ beam * beam, beam, beam };
}

fn lensShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = @abs(u * 2 - 1);
    const y = v * 2 - 1;
    const fade = std.math.pow(f32, 1 - x, 1.5);
    const rim = 1 - smooth(0.75, 1, @abs(y));

    return .{ bell(y, 0.05 + 0.12 * fade) * std.math.pow(f32, 1 - x, 0.7), (bell(y, 0.16 + 0.2 * fade) + 0.3 * bell(y, 0.6) * fade) * fade * rim, bell(y, 0.12) * fade };
}

fn limbShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = @abs(u * 2 - 1);
    const y = @abs(v * 2 - 1);
    const ends = 1 - smooth(0.45, 1, x);
    const body = 1 - smooth(0.6, 1, y);

    const mist = std.math.pow(f32, math.clamp01(1 - y), 1.4) * ends * (0.6 + 0.8 * noise(u * 9, v * 4 + 2, 16));

    return .{ 0, @min(1, mist), body * mist * 0.5 };
}

fn shardShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const d = @max(@max(@abs(x * 0.9 + y * 0.5), @abs(y * 0.8 - x * 0.55)), @abs(x * 0.35 + y * 1.05));
    const in = 1 - smooth(0.66, 0.72, d);
    const face: f32 = if (x * 0.8 + y * 0.4 > 0.08) 1 else 0.66;

    return .{ in * smooth(0.5, 0.68, d), in * face, in };
}

fn fireShape(u: f32, v: f32, _: f32) [3]f32 {
    const t = 1 - v;
    const x = (u * 2 - 1) + 0.24 * @sin(t * 5.2) * t;
    const rag = 0.82 + 0.4 * (noise(u * 5 + 1, v * 6 + 2, 16) - 0.5);
    const half = 0.62 * smooth(0, 0.24, t) * std.math.pow(f32, math.clamp01(1 - t), 0.75) * rag;
    const d = @abs(x) / @max(0.01, half);
    const body = (1 - smooth(0.45, 1, d)) * smooth(0, 0.1, t);

    return .{ (1 - smooth(0.05, 0.6, d)) * body * (1 - smooth(0.35, 0.8, t)), body, body };
}

fn gashShape(u: f32, v: f32, _: f32) [3]f32 {
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const side: u8 = if (y > 0) 1 else 0;
    const saw = noise(u * 26, 3.5 + 6 * @as(f32, @floatFromInt(side)), 32);
    const taper = std.math.pow(f32, math.clamp01(1 - @abs(x)), 0.8);
    const half = taper * (0.22 + 0.72 * saw * saw);
    const in = 1 - smooth(half * 0.8, half + 0.02, @abs(y));

    return .{ in, in, in };
}

fn paint(pixels: []u8) void {
    @memset(pixels, 0);
    plot(pixels, cells.burst, burstShape, 0);
    plot(pixels, cells.bubble, bubbleShape, 0);
    plot(pixels, cells.rays, raysShape, 0);
    plot(pixels, cells.lens, lensShape, 0);
    plot(pixels, cells.limb, limbShape, 0);
    plot(pixels, cells.shard, shardShape, 0);
    plot(pixels, cells.fire, fireShape, 0);
    plot(pixels, cells.gash, gashShape, 0);
    plot(pixels, cells.spark, sparkShape, 0);
    plot(pixels, cells.ray, rayShape, 0);

    plot(pixels, cells.scratch, scratchShape, 0);
    plot(pixels, cells.core, coreShape, 0);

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

test "sweep: parry points stay on finite blade segments" {
    const a: blades.Edge = .{ .base = .{}, .tip = .{ .x = 1 } };
    const cross = nearest(a, .{ .base = .{ .x = 0.4, .y = -1 }, .tip = .{ .x = 0.4, .y = 1 } });
    try std.testing.expect(cross.distance(.{ .x = 0.4 }) < 0.00001);
    const wide = nearest(a, .{ .base = .{ .x = 2, .y = 1 }, .tip = .{ .x = 2, .y = 2 } });
    try std.testing.expect(wide.distance(.{ .x = 1.5, .y = 0.5 }) < 0.00001);
    const parallel = nearest(a, .{ .base = .{ .x = 0.5, .y = 0.1 }, .tip = .{ .x = 2, .y = 0.1 } });
    try std.testing.expect(parallel.distance(.{ .x = 0.5, .y = 0.05 }) < 0.00001);
}

test "sweep: both long sword sockets stop at the tip without moving the guard" {
    const start = Vec3{ .x = 2, .y = 3, .z = -4 };
    const end = start.add(.{ .x = 1.13 });
    for ([_]u8{ 1, 2 }, [_]f32{ 0.101, 0.178 }) |id, guard| {
        const edge = sockets(.{ .hilt = start, .tip = end, .edge = .{ .z = 1 } }, id);
        try std.testing.expectApproxEqAbs(guard, edge.base.distance(start), 0.0001);
        try std.testing.expectApproxEqAbs(@as(f32, 0), edge.tip.distance(end), 0.0001);
    }
}

test "sword contact: suppress confirmations without losing separate targets or finisher beats" {
    reset();
    defer reset();
    var e = room.Event{ .by = 1, .to = 0, .serial = 4, .kind = .clash };
    try std.testing.expect(accept(e));
    try std.testing.expect(!accept(e));
    e.to = 2;
    try std.testing.expect(accept(e));
    e.kind = .finisher;
    e.strength = 0.48;
    try std.testing.expect(accept(e));
    e.strength = 1;
    try std.testing.expect(accept(e));
    try std.testing.expect(!accept(e));
    e.serial += 1;
    try std.testing.expect(accept(e));
}
