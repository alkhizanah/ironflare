const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const audio = @import("audio.zig");
const energy = @import("energy.zig");
const fx_mod = @import("fx.zig");
const game_mod = @import("game.zig");
const kit = @import("kit.zig");
const mesh = @import("mesh.zig");
const net = @import("net.zig");
const soldier = @import("soldier.zig");
const survival = @import("survival.zig");
const theme = @import("theme.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Fx = fx_mod.Fx;
const View = fx_mod.View;
const Game = game_mod.Game;
const Bot = game_mod.Bot;
const robots = shared.robots;

const slots = shared.net.max_slots;
const reach: f32 = 95;
const smoke_reach: f32 = 60;
const burst_at: f32 = 1.15;
const notice_s: f32 = 4.5;
const pull: f32 = 13;
const amber: [3]f32 = .{ 255, 176, 84 };
const hot: [3]f32 = .{ 255, 236, 196 };
const alarm: [3]f32 = .{ 255, 44, 22 };
const ember: [3]f32 = .{ 255, 112, 34 };
const arc_blue: [3]f32 = .{ 150, 205, 255 };
const steel: [3]f32 = .{ 142, 148, 154 };
const iron: [3]f32 = .{ 62, 64, 68 };

const State = struct {
    live: bool = false,
    dying: bool = false,
    burst: bool = false,
    hp: f32 = 0,
    mark: Vec3 = .{},
    marked: f32 = 9,
    hard: bool = false,
    smoke: f32 = 0,
    spark: f32 = 0,
    jolt: f32 = 0,
    swing: f32 = 1,
    charge: f32 = -1,
    servo: f32 = 0,
    yaw: f32 = 0,
    wounds: [3]?Vec3 = @splat(null),
    next: u8 = 0,
};

const Bit = struct {
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    total: f32 = 1,
    size: f32 = 0.05,
    floor: f32 = -1e9,
};

const Piece = struct {
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    basis: mesh.Basis = .{ .x = .{ .x = 1 }, .y = .{ .y = 1 }, .z = .{ .z = 1 } },
    axis: Vec3 = .{ .x = 1 },
    rate: f32 = 0,
    half: Vec3 = .{},
    life: f32 = 0,
    floor: f32 = 0,
    tone: [3]f32 = steel,
    heat: f32 = 0,
    smoke: f32 = 0,
    puff: f32 = 0,
    loud: bool = false,
};

var states: [slots]State = @splat(.{});
var bits: [160]Bit = @splat(.{});
var pieces: [80]Piece = @splat(.{});
var cursor: usize = 0;
var laid: usize = 0;
var flying: bool = false;
var lying: bool = false;
var rng = std.Random.DefaultPrng.init(41);
var shown_level: u16 = 0;
var notice_t: f32 = 0;
var fresh: ?robots.Kind = null;

fn rand() f32 {
    return rng.random().float(f32);
}

fn any(k: f32) Vec3 {
    return .{ .x = (rand() - 0.5) * 2 * k, .y = (rand() - 0.5) * 2 * k, .z = (rand() - 0.5) * 2 * k };
}

fn running() bool {
    return survival.active() or net.survival_live;
}

fn spray(at: Vec3, out: Vec3, count: usize, power: f32, floor: f32) void {
    for (0..count) |_| {
        const life = 0.24 + rand() * 0.42;

        bits[cursor] = .{ .pos = at, .vel = out.scale(power * (0.4 + rand() * 0.8)).add(any(power * 0.55)).add(.{ .y = rand() * power * 0.35 }), .life = life, .total = life, .size = 0.02 + rand() * 0.022, .floor = floor };
        cursor = (cursor + 1) % bits.len;
    }

    flying = true;
}

fn throw(at: Vec3, vel: Vec3, half: Vec3, tone: [3]f32, life: f32, home: f32) *Piece {
    const lift = @sqrt(@max(0, vel.y * vel.y + 2 * pull * @max(0, at.y - home)));
    const spot = at.add(vel.scale((@max(0, vel.y) + lift) / pull));
    const floor = if (shared.nav.floorAt(spot.x, spot.z)) |f| (if (@abs(f.y - home) < 1.2) f.y else home) else home;
    const p = &pieces[laid];
    const x = any(1).add(.{ .x = 0.01 }).normalize();
    const z = x.cross(any(1).add(.{ .y = 0.02 }).normalize()).normalize();

    p.* = .{ .pos = at, .vel = vel, .basis = .{ .x = x, .y = z.cross(x), .z = z }, .axis = any(1).add(.{ .y = 0.02 }).normalize(), .rate = 5 + rand() * 9, .half = half, .life = life, .floor = floor, .tone = tone };
    laid = (laid + 1) % pieces.len;
    lying = true;

    return p;
}

fn chips(at: Vec3, out: Vec3, count: usize, power: f32, home: f32) void {
    for (0..count) |_| {
        const k = 0.7 + rand() * 0.8;

        _ = throw(at.add(any(0.08)), out.scale(power * 0.5).add(any(power * 0.6)).add(.{ .y = power * (0.3 + rand() * 0.6) }), .{ .x = 0.034 * k, .y = 0.007, .z = 0.022 * k }, steel, 1.4 + rand(), home);
    }
}

fn plates(at: Vec3, out: Vec3, count: usize, power: f32, kind: robots.Kind, home: f32) void {
    const size = sizeOf(kind);

    for (0..count) |_| {
        const k = size * (0.8 + rand() * 0.45);
        const p = throw(at.add(any(0.14)), out.scale(power * 0.6).add(any(power * 0.4)).add(.{ .y = power * (0.45 + rand() * 0.45) }), .{ .x = 0.125 * k, .y = 0.022 * k, .z = 0.085 * k }, paint(kind), 4 + rand() * 1.5, home);

        p.loud = true;
        p.heat = 0.5;
    }
}

fn wreck(b: Bot, kind: robots.Kind, heart: Vec3) void {
    const size = sizeOf(kind);
    const home = b.body.pos.y;
    const power: f32 = if (kind == .heavy) 2.5 else 3;
    const side = math.flatDir(b.yaw + std.math.pi / 2.0);

    const chest = throw(heart, any(0.5).add(.{ .y = 2.1 }), (Vec3{ .x = 0.23, .y = 0.15, .z = 0.17 }).scale(size), paint(kind), 6, home);

    chest.rate = 2.4;
    chest.heat = 1;
    chest.smoke = 3.2;
    chest.loud = true;

    const head = throw(heart.add(.{ .y = 0.2 }), any(1).add(.{ .y = 3.8 }), (Vec3{ .x = 0.1, .y = 0.095, .z = 0.12 }).scale(size), iron, 5.6, home);

    head.heat = 0.5;
    head.loud = true;

    for (0..4) |i| {
        const way: f32 = if (i % 2 == 0) 1 else -1;
        const limb = throw(heart.add(side.scale(way * 0.18)), side.scale(way * power * (0.4 + rand() * 0.5)).add(any(power * 0.4)).add(.{ .y = 1.4 + rand() * 1.8 }), (Vec3{ .x = 0.2 + rand() * 0.07, .y = 0.05, .z = 0.055 }).scale(size), if (i < 2) paint(kind) else iron, 5 + rand(), home);

        limb.heat = rand() * 0.9;
        limb.loud = i < 2;
        limb.smoke = if (i == 0) 1.8 else 0;

        const rod = throw(heart.add(any(0.15)), any(power * 0.7).add(.{ .y = 1.6 + rand() * 2.4 }), (Vec3{ .x = 0.13 + rand() * 0.06, .y = 0.016, .z = 0.016 }).scale(size), steel, 4.4 + rand(), home);

        rod.rate += 6;

        _ = throw(heart.add(any(0.2)), any(power * 0.7).add(.{ .y = 1.2 + rand() * 2 }), (Vec3{ .x = 0.062, .y = 0.05, .z = 0.05 }).scale(size), iron, 4.4 + rand(), home);
    }

    plates(heart, .{ .y = 0.3 }, if (kind == .heavy) 7 else 4, power * 1.15, kind, home);
    chips(heart, .{ .y = 0.6 }, 9, 3.8, home);
}

fn paint(kind: robots.Kind) [3]f32 {
    return switch (kind) {
        .trooper => .{ 112, 106, 88 },
        .heavy => .{ 88, 92, 66 },
        .runner => .{ 104, 104, 106 },
    };
}

pub fn struck(b: Bot, slot: usize, at: Vec3, share: f32) void {
    if (robots.kindOf(b.look) == null or slot >= slots) return;

    states[slot].mark = at;
    states[slot].marked = 0;
    states[slot].hard = share < 0.7;
}

pub fn gone(b: Bot) bool {
    return b.dead > burst_at and robots.kindOf(b.look) != null;
}

pub fn lean(slot: usize, basis: mesh.Basis) mesh.Basis {
    if (slot >= slots or states[slot].jolt <= 0) return basis;

    const s = states[slot];
    const k = @sin(std.math.pi * @min(1, s.jolt)) * 0.24;
    const wobble = @sin(s.jolt * 26) * 0.05 * s.jolt;

    return tip(tip(basis, basis.x, -k), basis.z, (k * 0.5 + wobble) * s.swing);
}

fn tip(basis: mesh.Basis, axis: Vec3, angle: f32) mesh.Basis {
    return .{ .x = spun(basis.x, axis, angle), .y = spun(basis.y, axis, angle), .z = spun(basis.z, axis, angle) };
}

fn spun(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn sizeOf(kind: robots.Kind) f32 {
    return switch (kind) {
        .trooper => 1,
        .heavy => 1.3,
        .runner => 0.88,
    };
}

fn chestOf(b: Bot, kind: robots.Kind) Vec3 {
    return b.body.pos.add(.{ .y = robots.of(kind).torso.y });
}

fn headOf(b: Bot, kind: robots.Kind) Vec3 {
    const top = robots.of(kind).top;

    return b.body.pos.add(.{ .y = top.y }).add(math.flatDir(b.yaw).scale(top.ahead + top.r));
}

fn muzzleOf(b: Bot, kind: robots.Kind) Vec3 {
    const ahead = math.flatDir(b.yaw);
    const right: Vec3 = .{ .x = -ahead.z, .z = ahead.x };

    return chestOf(b, kind).add(ahead.scale(0.5)).add(right.scale(0.12)).add(.{ .y = 0.14 });
}

fn woundAt(b: Bot, off: Vec3) Vec3 {
    const ahead = math.flatDir(b.yaw);
    const right: Vec3 = .{ .x = -ahead.z, .z = ahead.x };

    return b.body.pos.add(right.scale(off.x)).add(.{ .y = off.y }).add(ahead.scale(off.z));
}

fn scar(b: Bot, s: *State, kind: robots.Kind, at: Vec3) void {
    const ahead = math.flatDir(b.yaw);
    const right: Vec3 = .{ .x = -ahead.z, .z = ahead.x };
    const d = at.sub(b.body.pos);
    const wide = robots.of(kind).torso.r * 0.55;

    s.wounds[s.next % s.wounds.len] = .{ .x = std.math.clamp(d.dot(right), -wide, wide), .y = std.math.clamp(d.y, 0.55, robots.of(kind).torso.y + 0.3), .z = std.math.clamp(d.dot(ahead), -wide, wide) };
    s.next +%= 1;
}

pub fn update(g: *Game, dt: f32) void {
    if (!running()) {
        if (shown_level != 0 or flying or lying) reset();

        return;
    }

    level(dt);
    fall(dt);
    tumble(g, dt);

    for (&g.bots.items, 0..) |*b, i| {
        if (i >= slots) break;

        const s = &states[i];
        const kind = if (b.active) robots.kindOf(b.look) else null;

        if (kind == null) {
            s.* = .{};

            continue;
        }

        const near = b.body.pos.distance(g.player.pos);

        s.marked += dt;
        s.jolt = @max(0, s.jolt - dt / robots.of(kind.?).stagger);

        if (b.dead >= 0) {
            dying(g, b.*, s, kind.?, near, dt);

            continue;
        }

        if (!s.live or s.dying) {
            s.* = .{ .live = true, .hp = b.hp, .yaw = b.yaw, .servo = rand() * 3 };

            if (survival.active()) net.localName(i, robots.names[@backingInt(kind.?)]);
        }

        if (b.hp < s.hp - 0.5) wound(b.*, s, kind.?, near);

        s.hp = b.hp;
        worn(g, b.*, s, kind.?, near, dt);
        voice(b.*, s, kind.?, near, dt);
    }
}

fn reset() void {
    states = @splat(.{});
    bits = @splat(.{});
    pieces = @splat(.{});
    flying = false;
    lying = false;
    shown_level = 0;
    notice_t = 0;
}

fn level(dt: f32) void {
    const at = if (survival.active()) survival.level() else net.survival_level;

    notice_t = @max(0, notice_t - dt);

    if (at == shown_level or at == 0) return;

    fresh = if (at == shown_level + 1 or shown_level == 0) robots.newcomer(at) else null;
    shown_level = at;
    notice_t = notice_s;
}

fn wound(b: Bot, s: *State, kind: robots.Kind, near: f32) void {
    const known = s.marked < 0.4;
    const at = if (known) s.mark else chestOf(b, kind).add(any(0.2));
    const out = at.sub(chestOf(b, kind).sub(.{ .y = 0.15 }));
    const away: Vec3 = if (out.length() > 0.05) out.normalize() else math.flatDir(b.yaw);
    const lost = s.hp - b.hp;
    const floor = b.body.pos.y + 0.02;
    const hard = known and s.hard;

    if (near < reach) {
        spray(at, away, @intFromFloat(std.math.clamp(5 + lost * 0.28, 6, 18)), if (hard) 7.5 else 5, floor);

        if (!hard) chips(at, away, @intFromFloat(std.math.clamp(1 + lost * 0.05, 1, 4)), 2.6, b.body.pos.y);
    }

    audio.cue(.robot_hit, at, if (hard) 0.75 else 0.6, if (hard) 1.35 else if (kind == .heavy) 0.8 else 1);

    if (!robots.broke(s.hp, b.hp, b.max_hp)) return;

    scar(b, s, kind, at);
    s.jolt = 1;
    s.swing = if (rand() < 0.5) 1 else -1;

    if (near < reach) {
        spray(at, away, 22, 6, floor);
        plates(at, away, if (kind == .heavy) 3 else 2, 3.2, kind, b.body.pos.y);
        chips(at, away, 5, 3.4, b.body.pos.y);
    }

    audio.cue(.robot_break, at, 0.55, if (kind == .heavy) 0.95 else 1.3);
    audio.cue(.robot_spark, at, 0.6, 1);
}

fn worn(g: *Game, b: Bot, s: *State, kind: robots.Kind, near: f32, dt: f32) void {
    const left = b.hp / @max(1, b.max_hp);

    if (left > 0.62 or near > smoke_reach) return;

    s.smoke -= dt;
    s.spark -= dt;

    if (s.smoke <= 0 and !b.charging) {
        s.smoke = if (left > 0.3) 0.15 else 0.085;

        const from = sore(b, s.*, kind);
        const past = from.sub(g.player.pos.add(.{ .y = 1.5 })).normalize().scale(0.34 * sizeOf(kind));

        g.puffs.spawn(.{ .pos = from.add(past).add(any(0.05)), .vel = .{ .x = (rand() - 0.5) * 0.4, .y = 0.9 + rand() * 0.4, .z = (rand() - 0.5) * 0.4 }, .life = 1.5, .total = 1.5, .size = if (left > 0.3) 0.2 * sizeOf(kind) else 0.3 * sizeOf(kind), .grow = if (left > 0.3) 0.8 else 1.25, .shade = if (left > 0.3) 84 else 34, .drag = 0.8, .rise = 0.9, .alpha = if (left > 0.3) 0.75 else 1 });
    }

    if (left > 0.3 or s.spark > 0) return;

    s.spark = 0.35 + rand() * 0.6;

    const at = sore(b, s.*, kind);

    spray(at, any(1).normalize(), 11, 3.2, b.body.pos.y + 0.02);
    audio.cue(.robot_spark, at, 0.45, 1.05);
}

fn sore(b: Bot, s: State, kind: robots.Kind) Vec3 {
    const last = s.wounds[(s.next +% s.wounds.len - 1) % s.wounds.len] orelse return chestOf(b, kind);

    return woundAt(b, last);
}

fn voice(b: Bot, s: *State, kind: robots.Kind, near: f32, dt: f32) void {
    if (b.charging and s.charge < 0) {
        s.charge = 0;
        audio.cue(.robot_charge, muzzleOf(b, kind), 0.9, switch (kind) {
            .trooper => 1,
            .heavy => 0.72,
            .runner => 1.3,
        });
    }

    s.charge = if (b.charging) s.charge + dt else -1;
    s.servo -= dt;

    const swept = @abs(std.math.wrap(b.yaw - s.yaw, std.math.pi));

    s.yaw = b.yaw;

    if (near > 34 or s.servo > 0 or (swept < dt * 0.9 and rand() > dt * 0.4)) return;

    s.servo = 1.1 + rand() * 1.8;
    audio.cue(.robot_servo, chestOf(b, kind), if (kind == .heavy) 0.42 else 0.26, switch (kind) {
        .trooper => 1,
        .heavy => 0.62,
        .runner => 1.35,
    });
}

fn dying(g: *Game, b: Bot, s: *State, kind: robots.Kind, near: f32, dt: f32) void {
    const size = sizeOf(kind);
    const floor = b.body.pos.y + 0.02;
    const drop = 1 - 0.65 * @min(1, b.dead / 0.7);
    const at = b.body.pos.add(.{ .y = robots.of(kind).torso.y * drop });

    if (!s.dying) {
        s.* = .{ .dying = true, .live = true, .mark = s.mark, .marked = s.marked };

        if (b.dead > 0.5) {
            s.burst = true;

            return;
        }

        const from = if (s.marked < 0.4) s.mark else at;

        audio.cue(.robot_down, at, 0.9, if (kind == .heavy) 0.72 else if (kind == .runner) 1.25 else 1);
        audio.cue(.robot_hit, at, 0.8, 0.8);

        if (near < reach) {
            spray(from, .{ .y = 0.4 }, 24, 6, floor);
            chips(from, .{ .y = 0.3 }, 5, 3, b.body.pos.y);
            plates(from, .{ .y = 0.3 }, 2, 2.6, kind, b.body.pos.y);
        }
    }

    if (s.burst) return;

    s.spark -= dt;

    if (s.spark <= 0 and near < reach) {
        s.spark = 0.09 + rand() * 0.14;

        const spot = at.add(any(0.25 * size));

        spray(spot, .{ .y = 0.5 }, 6, 3.4, floor);
        g.puffs.spawn(.{ .pos = spot, .vel = .{ .y = 1 + rand() }, .life = 0.9, .total = 0.9, .size = 0.2 * size, .grow = 1.3, .shade = 52, .drag = 1, .rise = 0.8, .alpha = 0.75 });

        if (rand() < 0.4) audio.cue(.robot_spark, spot, 0.5, 1);
    }

    if (b.dead < burst_at) return;

    s.burst = true;

    const heart = b.body.pos.add(.{ .y = 0.42 * size });

    g.explosions.spawn(.{ .pos = heart, .radius = if (kind == .heavy) 1.5 else 0.85, .life = 0.9, .total = 0.9 });
    audio.cue(.robot_break, heart, 1, if (kind == .heavy) 0.75 else 1);

    if (near > reach) return;

    spray(heart, .{ .y = 0.8 }, 34, 7, floor);
    wreck(b, kind, heart);
    g.scorch(b.body.pos.add(.{ .y = 0.1 }), if (kind == .heavy) 1.6 else 1.1, energy.bullet);

    for (0..5) |_| g.puffs.spawn(.{ .pos = heart.add(any(0.25)), .vel = any(1.1).add(.{ .y = 1.1 }), .life = 1.3 + rand() * 0.5, .total = 1.8, .size = 0.42 * size, .grow = 1.5, .shade = 46 + rand() * 24, .drag = 1.6, .rise = 0.7, .alpha = 0.85 });
}

fn fall(dt: f32) void {
    if (!flying) return;

    flying = false;

    for (&bits) |*b| {
        if (b.life <= 0) continue;

        flying = true;
        b.life -= dt;
        b.vel.y -= pull * dt;
        b.pos = b.pos.add(b.vel.scale(dt));

        if (b.pos.y > b.floor or b.vel.y > 0) continue;

        b.pos.y = b.floor;
        b.vel = .{ .x = b.vel.x * 0.5, .y = -b.vel.y * 0.34, .z = b.vel.z * 0.5 };
    }
}

fn tumble(g: *Game, dt: f32) void {
    if (!lying) return;

    lying = false;

    for (&pieces) |*p| {
        if (p.life <= 0) continue;

        lying = true;
        p.life -= dt;
        p.heat = @max(0, p.heat - dt * 0.55);
        p.vel.y -= pull * dt;
        p.pos = p.pos.add(p.vel.scale(dt));
        p.basis = tip(p.basis, p.axis, p.rate * dt);

        if (p.smoke > 0) {
            p.smoke -= dt;
            p.puff -= dt;

            if (p.puff <= 0) {
                p.puff = 0.13;
                g.puffs.spawn(.{ .pos = p.pos, .vel = .{ .x = (rand() - 0.5) * 0.3, .y = 0.8 + rand() * 0.4, .z = (rand() - 0.5) * 0.3 }, .life = 1.5, .total = 1.5, .size = 0.2, .grow = 0.95, .shade = 44, .drag = 0.8, .rise = 0.8, .alpha = 0.9 * math.clamp01(p.smoke) });
            }
        }

        const low = p.floor + p.half.y * 0.9 - 0.25 * math.clamp01(1 - p.life * 1.6);

        if (p.pos.y > low or p.vel.y > 0) continue;

        const hit = -p.vel.y;

        p.pos.y = low;
        settle(p, dt);

        if (hit < 0.7) {
            p.vel = .{};
            p.rate = 0;

            continue;
        }

        p.vel = .{ .x = p.vel.x * 0.55, .y = hit * 0.24, .z = p.vel.z * 0.55 };
        p.rate *= 0.35;

        if (!p.loud or hit < 1.5) continue;

        p.loud = false;
        audio.cue(.robot_hit, p.pos, 0.34, 0.62 + rand() * 0.2);
        g.puffs.spawn(.{ .pos = p.pos, .vel = .{ .y = 0.35 }, .life = 0.7, .total = 0.7, .size = 0.18, .grow = 0.8, .shade = 165, .drag = 2, .rise = 0.1, .alpha = 0.4 });
    }
}

fn settle(p: *Piece, dt: f32) void {
    const flat = if (p.basis.y.y < 0) math.up.neg() else math.up;
    const turn = p.basis.y.cross(flat);
    const off = turn.length();

    if (off < 0.01) return;

    p.basis = tip(p.basis, turn.scale(1 / off), std.math.asin(@min(1, off)) * @min(1, dt * 16 + 0.25));
}

pub fn solid(fx: Fx, v: View, g: *const Game) void {
    if (!running()) return;

    if (lying) {
        for (&pieces) |*p| {
            if (p.life > 0) box(fx, p, v);
        }
    }

    for (g.bots.items, 0..) |b, i| {
        const kind = robots.kindOf(b.look) orelse continue;

        if (!b.active or b.dead >= 0 or i >= slots or b.body.pos.distance(v.eye) > smoke_reach) continue;

        for (states[i].wounds) |maybe| {
            const at = woundAt(b, maybe orelse continue);

            fx_mod.sprite(fx, v, at.add(v.eye.sub(at).normalize().scale(0.2)), 0.42 * sizeOf(kind), .{ 9, 8, 8 }, 0.9);
        }
    }
}

pub fn glow(fx: Fx, v: View, g: *const Game) void {
    if (!running()) return;

    if (flying) {
        for (&bits) |*b| {
            if (b.life <= 0) continue;

            const k = b.life / b.total;
            const col: [3]f32 = .{ 255, 120 + 116 * k, 40 + 156 * k * k };
            const wide = @max(b.size, b.pos.distance(v.eye) * 0.0016);

            fx_mod.streak(fx, v, b.pos.sub(b.vel.scale(0.032)), b.pos, wide * 1.7, col, k);
        }
    }

    if (lying) {
        for (&pieces) |*p| {
            if (p.life > 0 and p.heat > 0.02) fx_mod.sprite(fx, v, p.pos, p.half.length() * 2.3, ember, p.heat * 0.75);
        }
    }

    for (g.bots.items, 0..) |b, i| {
        const kind = robots.kindOf(b.look) orelse continue;

        if (!b.active or b.dead >= 0 or i >= slots) continue;
        if (b.body.pos.distance(v.eye) < smoke_reach) burning(fx, v, b, i, kind, g.time);
        if (b.charging) warn(fx, v, b, i, kind);
    }
}

fn burning(fx: Fx, v: View, b: Bot, slot: usize, kind: robots.Kind, time: f32) void {
    const left = b.hp / @max(1, b.max_hp);
    const size = sizeOf(kind);

    for (states[slot].wounds, 0..) |maybe, n| {
        const at = woundAt(b, maybe orelse continue);
        const near = at.add(v.eye.sub(at).normalize().scale(0.24));
        const phase = @as(f32, @floatFromInt(slot * 3 + n)) * 2.1;
        const beat = 0.72 + 0.28 * @sin(time * 11 + phase) * @sin(time * 6.3 + phase);

        fx_mod.sprite(fx, v, near, 0.3 * size, ember, 0.8 * beat);
        fx_mod.sprite(fx, v, near, 0.12 * size, hot, 0.85 * beat);

        if (left > 0.34) continue;

        for (0..3) |k| {
            const f: f32 = @floatFromInt(k);
            const run = @mod(time * 2.1 + f / 3 + phase, 1);

            fx_mod.sprite(fx, v, near.add(.{ .x = @sin(time * 9 + f * 2 + phase) * 0.05, .y = run * 0.42 * size }), (0.3 - 0.2 * run) * size, .{ 255, 150 - 70 * run, 50 - 30 * run }, (1 - run) * 0.8);
        }

        if (@sin(time * 23 + phase) + @sin(time * 14.7 + phase * 1.7) > 0.7) zap(fx, v, near, near.add(.{ .x = @sin(phase + time * 3) * 0.3, .y = @cos(phase * 2 + time * 5) * 0.34, .z = @cos(phase + time * 3) * 0.3 }), time);
    }
}

fn zap(fx: Fx, v: View, a: Vec3, b: Vec3, time: f32) void {
    var last = a;

    for (1..5) |n| {
        const k = @as(f32, @floatFromInt(n)) / 4;
        const w = @floor(time * 30) * 1.7 + k * 9;
        const at = a.lerp(b, k).add((Vec3{ .x = @sin(w * 3.1), .y = @sin(w * 5.3), .z = @sin(w * 4.1) }).scale(0.06));

        fx_mod.streak(fx, v, last, at, 0.05, arc_blue, 0.95);
        last = at;
    }
}

fn warn(fx: Fx, v: View, b: Bot, slot: usize, kind: robots.Kind) void {
    const charge = @max(0, states[slot].charge);
    const grown = math.clamp01(charge / robots.warning(kind, @max(1, shown_level)));
    const size = sizeOf(kind);
    const eye = soldier.sensorAt(slot) orelse headOf(b, kind);
    const at = eye.add(v.eye.sub(eye).normalize().scale(0.3 * size));
    const far = @max(1, at.distance(v.eye) / 12);
    const beat = 0.8 + 0.2 * @sin(charge * (18 + 30 * grown));
    const gun = muzzleOf(b, kind);

    fx_mod.sprite(fx, v, at, (0.7 + 0.8 * grown) * size * far * beat, alarm, 0.7 + 0.3 * grown);
    fx_mod.sprite(fx, v, at, (0.34 + 0.3 * grown) * size * far * beat, alarm, 1);
    fx_mod.sprite(fx, v, at, (0.13 + 0.17 * grown) * size * far, hot, 1);
    fx_mod.sprite(fx, v, chestOf(b, kind).add(v.eye.sub(eye).normalize().scale(0.5)), 1.3 * size, alarm, 0.16 + 0.16 * grown);
    fx_mod.streak(fx, v, gun, gun.add(math.lookDir(b.yaw, b.pitch).scale(18)), 0.03, alarm, 0.25 + 0.4 * grown);
}

fn box(fx: Fx, p: *const Piece, v: View) void {
    const tone = fx_mod.inAir(p.tone);
    const alpha = math.clamp01(p.life * 3);
    const legs = [_]Vec3{ p.basis.x.scale(p.half.x), p.basis.y.scale(p.half.y), p.basis.z.scale(p.half.z) };
    const ways = [_]Vec3{ p.basis.x, p.basis.y, p.basis.z };

    for (0..3) |k| {
        const back = v.eye.sub(p.pos);
        const sign: f32 = if (ways[k].dot(back) >= 0) 1 else -1;
        const face = ways[k].scale(sign);
        const mid = p.pos.add(legs[k].scale(sign));

        if (face.dot(v.eye.sub(mid)) <= 0) continue;

        const s = legs[(k + 1) % 3].scale(sign);
        const t = legs[(k + 2) % 3];
        const lit = 0.4 + 0.34 * math.clamp01(face.y * 0.5 + 0.5) + 0.62 * math.clamp01(face.dot(sun));
        const glint = std.math.pow(f32, math.clamp01(face.dot(sun.add(back.normalize()).normalize())), 20) * 120 * fx_mod.inAir(.{ 1, 1, 1 })[0];
        const col: [3]f32 = .{ tone[0] * lit + glint, tone[1] * lit + glint, tone[2] * lit + glint };

        quad(fx, mid, s, t, .{ col[0] * 1.14 + 4, col[1] * 1.14 + 4, col[2] * 1.14 + 4 }, alpha);
        quad(fx, mid.add(face.scale(0.002)), s.scale(0.9), t.scale(0.88), col, alpha);

        if (p.half.length() > 0.1) quad(fx, mid.add(face.scale(0.004)).add(s.scale(0.52)), s.scale(0.12), t.scale(0.6), .{ col[0] * 0.62, col[1] * 0.62, col[2] * 0.63 }, alpha);
    }
}

pub var sun: Vec3 = .{ .y = 1 };

fn quad(fx: Fx, at: Vec3, s: Vec3, t: Vec3, col: [3]f32, alpha: f32) void {
    const p = [_]Vec3{ at.sub(s).sub(t), at.add(s).sub(t), at.add(s).add(t), at.sub(s).add(t) };

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(@intFromFloat(std.math.clamp(col[0], 0, 255)), @intFromFloat(std.math.clamp(col[1], 0, 255)), @intFromFloat(std.math.clamp(col[2], 0, 255)), @intFromFloat(alpha * 255));
    rlgl.rlTexCoord2f(0.5, 0.5);

    for (p) |c| rlgl.rlVertex3f(c.x, c.y, c.z);

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn hint() [:0]const u8 {
    const kind = fresh orelse return if (shown_level == 1) "Robots are coming" else "";

    return switch (kind) {
        .trooper => "Robots are coming",
        .runner => "Runners join: fast and light, they come from the side",
        .heavy => "Heavies join: hit the head or the power pack on the back",
    };
}

pub fn notice(cx: f32, h: f32) void {
    if (notice_t <= 0 or !running()) return;

    const v = theme.screenView();
    const age = notice_s - notice_t;
    const alpha = math.clamp01(notice_t * 2.5) * math.clamp01(age * 6);
    const pop = 1 - math.clamp01(age * 4);
    var buf: [24]u8 = undefined;
    const title = std.fmt.bufPrintSentinel(&buf, "LEVEL {d}", .{shown_level}, 0) catch return;
    const line = hint();
    const size = @round(v.fs(30));
    const small = @round(v.fs(18));
    const cap = theme.capHeight(theme.heavy, size);
    const low = theme.capHeight(theme.bold, small);
    const pad = v.sp(18);
    const wide = @round(@max(theme.measure(theme.heavy, title, size), theme.measure(theme.bold, line, small)) + pad * 2);
    const tall = @round(cap + pad * 2 + if (line.len > 0) low + v.sp(16) else 0);
    const y = @round(h * 0.17 - pop * pop * v.sp(14));

    theme.round(.{ .x = @round(cx - wide / 2), .y = y, .width = wide, .height = tall }, v.sp(10), theme.fade(kit.navy, 0.84 * alpha));
    theme.write(theme.heavy, title, @round(cx - theme.measure(theme.heavy, title, size) / 2), y + pad + cap / 2, size, theme.fade(kit.cream, alpha));

    if (line.len > 0) theme.write(theme.bold, line, @round(cx - theme.measure(theme.bold, line, small) / 2), y + tall - pad - low / 2, small, theme.fade(kit.cream, 0.82 * alpha));
}
