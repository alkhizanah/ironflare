const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const arms = @import("arms.zig");
const energy = @import("energy.zig");
const fx = @import("guidedfx.zig");
const game_mod = @import("game.zig");
const samtruck = @import("samtruck.zig");
const worldfx = @import("fx.zig");
const wreckparts = @import("wreckparts.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const lean = assets.mobile;

const Burst = struct { at: Vec3 = .{}, size: f32 = 0, age: f32 = burst_time, seed: f32 = 0, low: bool = false, wet: bool = false };
const Later = struct { at: Vec3 = .{}, size: f32 = 0, wait: f32 = 0, live: bool = false };
const Fire = struct { at: Vec3 = .{}, tall: f32 = 0, want: f32 = 0, power: f32 = 0, soot: f32 = 1, quiet: f32 = 9, floor: f32 = 0, puff: f32 = 0, ember: f32 = 0, seed: f32 = 0, pace: f32 = 0 };

const burst_time: f32 = 1.4;
const ring_time: f32 = 0.42;
const fire_out: f32 = 0.7;
const smoke_reach: f32 = 1400;

var bursts: [12]Burst = @splat(.{});
var laters: [24]Later = @splat(.{});
var fires: [if (lean) 14 else 28]Fire = @splat(.{});
var seen: [32]Vec3 = @splat(.{ .y = -1e9 });
var last_eye: Vec3 = .{};
pub var thrust: Vec3 = .{};

const smut = [3]f32{ 0.19, 0.178, 0.168 };
const thin = [3]f32{ 0.33, 0.325, 0.325 };

pub fn reset() void {
    bursts = @splat(.{});
    laters = @splat(.{});
    fires = @splat(.{});
    seen = @splat(.{ .y = -1e9 });
    wreckparts.reset();
}

pub fn takes(e: game_mod.Explosion) bool {
    return fx.ready and e.radius >= 0.6 and energy.of(e.gun) == null;
}

fn luck() f32 {
    return fx.luck();
}

fn swing() f32 {
    return luck() * 2 - 1;
}

fn around(rise: f32) Vec3 {
    const a = luck() * std.math.tau;

    return .{ .x = @cos(a), .y = rise, .z = @sin(a) };
}

fn dome(least: f32) Vec3 {
    const y = least + (1 - least) * luck();
    const r = @sqrt(@max(0, 1 - y * y));
    const a = luck() * std.math.tau;

    return .{ .x = r * @cos(a), .y = y, .z = r * @sin(a) };
}

fn either() fx.Book {
    return @fromBackingInt(@as(u8, 1) + @as(u8, @intFromFloat(luck() * 2.99)));
}

fn cut(pc: usize, phone: usize) usize {
    return if (lean) phone else pc;
}

fn wetAt(at: Vec3) bool {
    const level = shared.terrain.waterSurface(at.x, at.z) orelse return false;

    return level > shared.terrain.height(at.x, at.z);
}

pub fn go(at: Vec3, vel: Vec3, size: f32) void {
    const floor = arms.floorOf(at);
    const low = at.y - floor < size * 0.9;
    const wet = wetAt(at);
    const mid = if (low) Vec3{ .x = at.x, .y = @max(at.y, floor + size * 0.46), .z = at.z } else at;
    const life = 1.42 + 0.145 * size;

    note(.{ .at = mid, .size = size, .age = 0, .seed = luck() * 9, .low = low, .wet = wet });
    roll(mid, vel, size, life, if (low) floor else fx.nowhere);
    jets(mid, vel, size, life, if (low) floor else fx.nowhere);
    column(mid, vel, size, if (low) floor else fx.nowhere);
    spray(mid, vel, size, floor);

    if (!low) return;

    if (wet) return drench(.{ .x = at.x, .y = floor, .z = at.z }, size * 1.5);

    dust(.{ .x = at.x, .y = floor, .z = at.z }, size);
}

pub fn fragSize(radius: f32) f32 {
    return @min(1.45, radius * 0.3);
}

fn frag(at: Vec3, radius: f32) void {
    const size = fragSize(radius);
    const floor = arms.floorOf(at);
    const low = at.y - floor < size * 0.7;
    const wet = low and wetAt(at);
    const mid = if (low) Vec3{ .x = at.x, .y = @max(at.y, floor + size * 0.27), .z = at.z } else at;
    const ground = if (low) floor else fx.nowhere;

    note(.{ .at = mid, .size = size, .age = 0, .seed = luck() * 9, .low = low, .wet = wet });
    fx.puff(.{
        .at = mid,
        .vel = .{ .y = 1.1 },
        .life = 0.46,
        .from = size * 0.76,
        .to = size * 1.08,
        .tint = smut,
        .late = thin,
        .alpha = 0.75,
        .heat = 0.95,
        .book = either(),
        .first = 3,
        .turn = luck() * 6,
        .floor = ground,
        .hold = 0.12,
    });
    spray(mid, .{}, size, ground);
    if (!low) return;
    const base = Vec3{ .x = at.x, .y = floor, .z = at.z };
    if (wet) return drench(base, size);
    const soil = soilTint();
    for (0..cut(7, 4)) |_| {
        const out = around(0.08);
        fx.puff(.{
            .at = base.add(out.scale(size * 0.24)).add(.{ .y = size * 0.11 }),
            .vel = out.scale(size * (2.1 + luck())),
            .drag = 3,
            .life = 0.42 + 0.25 * luck(),
            .from = size * 0.18,
            .to = size * 0.52,
            .tint = soil,
            .late = soil,
            .alpha = 0.23,
            .book = either(),
            .first = 32 + 8 * luck(),
            .turn = luck() * 6,
            .floor = floor,
            .hold = 0.1,
        });
    }
}

pub fn pop(at: Vec3, size: f32) void {
    note(.{ .at = at, .size = size, .age = 0.01, .seed = luck() * 9 });
    fx.puff(.{ .at = at, .vel = .{ .y = size * 0.5 }, .drag = 1, .life = 0.7 + 0.35 * size, .from = size * 0.9, .to = size * 1.5, .tint = smut, .late = thin, .heat = 0.86, .shade = 1, .book = either(), .first = 2.5, .pace = 0.69, .turn = luck() * 6, .spin = swing() * 0.6, .flip = luck() < 0.5, .hold = 0.3 });

    for (0..cut(10, 3)) |_| {
        fx.puff(.{ .at = at, .vel = dome(-0.6).scale(3 + 9 * size * luck()), .drag = 0.8, .lift = -13, .life = 0.3 + 0.6 * luck(), .from = 0.018, .to = 0.008, .tint = .{ 1, 0.72, 0.32 }, .late = .{ 1, 0.42, 0.1 }, .shade = 0, .cell = .streak, .axial = 0.03 });
    }
}

fn ail(g: *Game, dt: f32) void {
    for (g.vehicles) |v| {
        if (!v.alive() or v.racing) continue;

        const left = v.hp / v.spec().hp;

        if (left < 0.5) suffer(v.center().add(v.forward().scale(v.spec().length * (if (v.twoWheeled()) @as(f32, 0) else 0.3))).add(.{ .y = 0.25 }), v.forward().scale(v.speed), left, if (v.twoWheeled()) 0.55 else 0.9, dt);
    }

    for (samtruck.trucks) |t| {
        const left = t.hp / shared.samtruck.max_hp;

        if (t.alive() and left < 0.5) suffer(t.center().sub(t.forward().scale(2)).add(.{ .y = 0.9 }), t.forward().scale(t.speed), left, 1.2, dt);
    }
}

fn suffer(at: Vec3, vel: Vec3, left: f32, size: f32, dt: f32) void {
    if (at.distance(last_eye) > 420) return;

    const bad = math.clamp01((0.5 - left) / 0.4);
    const rate: f32 = (if (lean) @as(f32, 4) else 9) * (0.5 + 0.7 * bad);
    const tone = 0.34 - 0.25 * bad;

    if (luck() < dt * rate) fx.puff(.{ .at = at.add(around(0).scale(0.25 * size * luck())), .vel = vel.scale(0.35).add(fx.wind.scale(0.4)).add(.{ .x = swing() * 0.4, .y = 1.6 + luck(), .z = swing() * 0.4 }), .drag = 0.7, .lift = 0.7, .life = 1.3 + 1.2 * luck() * (0.6 + bad), .from = size * 0.3, .to = size * (1.1 + 0.9 * bad), .tint = .{ tone, tone, tone }, .late = .{ 0.4, 0.4, 0.41 }, .alpha = 0.3 + 0.45 * bad, .shade = 0.9, .book = either(), .first = 28 + 7 * luck(), .pace = 1, .heat = 0, .turn = luck() * 6, .spin = swing() * 0.7, .flip = luck() < 0.5, .hold = 0.1 });

    if (left < 0.25 and luck() < dt * (if (lean) @as(f32, 9) else 18)) lick(at, vel, size * 0.42);

    if (left < 0.35 and luck() < dt * 1.6) for (0..cut(7, 3)) |_| {
        fx.puff(.{ .at = at, .vel = vel.scale(0.8).add(dome(0).scale(2 + 4 * luck())), .drag = 0.5, .lift = -13, .life = 0.3 + 0.6 * luck(), .from = 0.02, .to = 0.008, .tint = .{ 1, 0.9, 0.62 }, .late = .{ 1, 0.45, 0.12 }, .shade = 0, .cell = .streak, .axial = 0.03 });
    };
}

fn note(b: Burst) void {
    var slot = &bursts[0];

    for (&bursts) |*o| {
        if (o.age > slot.age) slot = o;
    }

    slot.* = b;
}

fn roll(mid: Vec3, vel: Vec3, size: f32, life: f32, floor: f32) void {
    const way = thrust.scale(size * 0.34);

    thrust = .{};

    for (0..cut(5, 3)) |i| {
        const k: f32 = @floatFromInt(i);
        const part = if (i == 0) 1 else @max(0.3, 0.84 - 0.13 * k + 0.14 * swing());
        const off = if (i == 0) Vec3{} else way.scale(0.4 + 0.3 * k * luck()).add(dome(-0.05).scale(size * (0.32 + 0.12 * k)));

        fx.puff(.{ .at = mid.add(off), .vel = vel.scale(0.4).add(way.scale(if (i == 0) @as(f32, 0.7) else 1.2)).add(off.scale(0.55)).add(.{ .y = size * (0.4 + 0.26 * luck()) }), .drag = 1, .lift = size * 0.07, .age = if (i == 0) 0 else -0.045 * k - 0.05 * luck(), .life = life * (0.8 + 0.35 * luck()), .from = size * part * 1.03, .to = size * part * 1.54, .tint = smut, .late = thin, .alpha = 0.8, .heat = 0.8 + 0.07 * luck(), .shade = 0.62, .book = either(), .first = 2.4 + 1.6 * luck(), .pace = 0.69, .turn = swing() * 0.7, .spin = swing() * 0.16, .flip = luck() < 0.5, .floor = floor, .hold = 0.45 });
    }
}

fn jets(mid: Vec3, vel: Vec3, size: f32, life: f32, floor: f32) void {
    for (0..cut(4, 2)) |_| {
        const out = dome(-0.05);
        const far = 0.4 + 0.5 * luck();
        const wide = 0.75 + 0.5 * luck();
        const pale = luck() * luck();
        const early = [3]f32{ 0.17 + 0.09 * pale, 0.158 + 0.08 * pale, 0.149 + 0.07 * pale };
        const grey = [3]f32{ 0.29 + 0.16 * pale, 0.284 + 0.15 * pale, 0.28 + 0.135 * pale };

        for (0..cut(5, 3)) |n| {
            const k = @as(f32, @floatFromInt(n + 1)) / @as(f32, @floatFromInt(cut(5, 3)));
            const part = size * wide * (0.36 - 0.13 * k);

            fx.puff(.{ .at = mid.add(out.scale(size * 0.5 * k)), .vel = vel.scale(0.3).add(out.scale(size * 2.5 * far * k)).add(.{ .y = size * 0.12 }), .drag = 1.7, .lift = size * 0.02, .age = -0.03 - 0.03 * luck(), .life = life * (0.75 + 0.5 * luck()), .from = part, .to = part * (2.4 + 0.8 * luck()), .tint = early, .late = grey, .alpha = 0.57, .heat = 0.78, .shade = 0.55, .book = either(), .first = 2 + 5 * k + 2 * luck(), .pace = 0.62, .turn = luck() * 6, .spin = swing() * 0.4, .flip = luck() < 0.5, .floor = floor, .hold = 0.3 });
        }
    }
}

fn column(mid: Vec3, vel: Vec3, size: f32, floor: f32) void {
    const count = cut(7, 3);

    for (0..count) |i| {
        const k = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(count));
        const out = dome(-0.1);

        fx.puff(.{ .at = mid.add(out.scale(size * 0.35)).add(.{ .y = -size * 0.32 * (1 - k) }), .vel = vel.scale(0.15).add(fx.wind.scale(0.8)).add(out.scale(size * 0.16)).add(.{ .y = size * (0.1 + 0.72 * k) }), .drag = 0.2, .lift = 0.2, .age = -life0(size) - 0.16 * k, .life = 2.4 + 1.8 * luck() + 0.1 * size, .from = size * (0.5 + 0.4 * k + 0.15 * luck()), .to = size * (0.85 + 0.85 * k + 0.38 * luck()), .tint = .{ 0.205, 0.204, 0.21 }, .late = .{ 0.41, 0.43, 0.46 }, .alpha = 0.49, .shade = 0.58, .book = either(), .first = 27 + 7 * luck(), .pace = 1, .turn = luck() * 6, .spin = swing() * 0.14, .flip = luck() < 0.5, .floor = floor, .hold = 0.18 });
    }
}

fn life0(size: f32) f32 {
    return 0.42 + 0.035 * size;
}

fn spray(mid: Vec3, vel: Vec3, size: f32, floor: f32) void {
    const rest = @max(0.4, @min(1.6, size / 5));

    for (0..@intFromFloat(@as(f32, @floatFromInt(cut(110, 22))) * rest)) |_| {
        const fast = 0.15 + 1.1 * luck() * luck();
        const thick = 0.012 + 0.016 * luck() + 0.0016 * size;

        fx.puff(.{ .at = mid.add(dome(-0.3).scale(size * 0.45)), .vel = vel.scale(0.5).add(dome(-0.35).scale(4 + size * 4.4 * fast)), .drag = 0.5 + 0.7 * luck(), .lift = -13, .age = -0.12 * luck(), .life = 0.5 + 2 * luck() * luck(), .from = thick, .to = thick * 0.4, .tint = .{ 1, 0.7, 0.3 }, .late = .{ 1, 0.3, 0.05 }, .shade = 0, .cell = .streak, .axial = 0.008 + 0.014 * luck(), .floor = floor + 0.05, .bounce = 0.36 });
    }

    for (0..@intFromFloat(@as(f32, @floatFromInt(cut(22, 6))) * rest)) |i| {
        const wide = 0.05 + 0.13 * luck() * luck();

        fx.puff(.{ .at = mid, .vel = vel.scale(0.5).add(dome(-0.1).scale(4 + size * (1.2 + 2.6 * luck()))), .drag = 0.25, .lift = -14, .life = 1.6 + 1.6 * luck(), .from = wide * (1 + size * 0.06), .to = wide * (1 + size * 0.06), .tint = .{ 0.095, 0.088, 0.083 }, .late = .{ 0.095, 0.088, 0.083 }, .shade = 0.5, .cell = @fromBackingInt(@as(u8, @intCast(@as(usize, @backingInt(fx.Cell.shard_a)) + i % 3))), .turn = luck() * 6, .spin = swing() * 16, .floor = floor + 0.04, .bounce = 0.3, .hold = 0.85 });
    }

    for (0..cut(10, 3)) |_| {
        fx.puff(.{ .at = mid.add(dome(0).scale(size * 0.5)), .vel = fx.wind.add(dome(0.3).scale(size * (0.3 + 0.5 * luck()))), .drag = 0.4, .lift = 0.5, .age = -0.4 * luck(), .life = 2 + 2.4 * luck(), .from = 0.05, .to = 0.03, .tint = .{ 1, 0.62, 0.24 }, .late = .{ 1, 0.3, 0.06 }, .shade = 0, .cell = .glow });
    }
}

fn soilTint() [3]f32 {
    const c = worldfx.inAir(worldfx.dustColor());

    return .{ c[0] / 255 * 0.6, c[1] / 255 * 0.6, c[2] / 255 * 0.6 };
}

fn dust(base: Vec3, size: f32) void {
    const soil = soilTint();
    const dark = [3]f32{ soil[0] * 0.58, soil[1] * 0.54, soil[2] * 0.5 };
    var turn = luck() * std.math.tau;

    for (0..cut(22, 7)) |_| {
        turn += 0.12 + 0.45 * luck();

        const out = Vec3{ .x = @cos(turn), .y = 0.05, .z = @sin(turn) };
        const half = size * (0.24 + 0.24 * luck());
        const spot = base.add(out.scale(size * (0.1 + 0.5 * luck())));

        fx.puff(.{ .at = .{ .x = spot.x, .y = shared.terrain.height(spot.x, spot.z) + half * 0.3, .z = spot.z }, .vel = out.scale(size * (1.4 + 3.2 * luck())), .drag = 2.3, .lift = 0.35, .age = -0.07 * luck(), .life = 1.2 + 1.8 * luck(), .from = half * 0.6, .to = half * (2.2 + 1.4 * luck()), .tint = soil, .late = soil, .alpha = 0.16 + 0.16 * luck(), .shade = 0.65, .book = either(), .first = 32 + 10 * luck(), .pace = 1, .heat = 0, .turn = swing(), .spin = swing() * 0.4, .flip = luck() < 0.5, .floor = base.y, .hold = 0.1 });
    }

    for (0..cut(9, 4)) |_| {
        const out = around(0).scale(0.12 + 0.5 * luck()).add(.{ .y = 1 });

        fx.puff(.{ .at = base, .vel = out.scale(size * (0.8 + 1.1 * luck())), .drag = 0.7, .age = -0.05 - 0.07 * luck(), .lift = -17, .life = 1.2 + 0.9 * luck(), .from = size * 0.1, .to = size * (0.36 + 0.3 * luck()), .tint = dark, .late = soil, .alpha = 0.5, .shade = 0.85, .book = either(), .first = 33 + 8 * luck(), .pace = 1, .heat = 0, .turn = luck() * 6, .spin = swing() * 1.4, .floor = base.y, .hold = 0.35 });
    }

    for (0..cut(26, 6)) |i| {
        const wide = 0.04 + 0.13 * luck() * luck();

        fx.puff(.{ .at = base.add(.{ .y = 0.2 }), .vel = around(0).scale(size * (0.3 + 1.2 * luck())).add(.{ .y = size * (0.9 + 2.2 * luck()) }), .drag = 0.12, .lift = -16, .life = 1.4 + 1.5 * luck(), .from = wide, .to = wide, .tint = dark, .late = dark, .shade = 0.7, .cell = @fromBackingInt(@as(u8, @intCast(@as(usize, @backingInt(fx.Cell.shard_a)) + i % 3))), .turn = luck() * 6, .spin = swing() * 9, .floor = base.y + 0.03, .bounce = 0.22, .hold = 0.85 });
    }
}

pub fn drench(base: Vec3, tall: f32) void {
    const count = cut(13, 5);
    const white = [3]f32{ 0.95, 0.975, 1 };

    for (0..count) |i| {
        const middle = if (i < count / 3) @as(f32, 0.35) else 1;
        const out = around(0).scale(tall * 0.34 * middle * (0.3 + 0.7 * luck()));
        const peak = tall * (1.75 - 0.95 * middle * (0.4 + 0.6 * luck()));
        const foot = base.add(out.scale(0.35 * luck()));
        const late = 0.07 * luck();

        for (0..cut(5, 3)) |n| {
            const k = @as(f32, @floatFromInt(n)) / @as(f32, @floatFromInt(cut(4, 2)));
            const wide = tall * (0.1 - 0.074 * k) * (0.75 + 0.5 * luck());

            fx.puff(.{ .at = foot.add(.{ .y = tall * 0.02 }), .vel = out.add(.{ .y = peak }).scale(0.4 + 0.6 * k), .drag = 0.35, .lift = -tall * 0.82, .age = -late, .life = 1.3 + 0.8 * k + 0.4 * luck(), .from = wide * 0.55, .to = wide * (2.1 - 0.7 * k), .tint = white, .late = .{ 0.88, 0.92, 0.95 }, .alpha = 0.9 - 0.25 * k, .shade = 0.55, .cell = if (luck() < 0.5) .puff_a else .puff_b, .axial = 0.075 * (0.7 + 0.6 * luck()), .hold = 0.35 });
        }
    }

    for (0..cut(5, 2)) |i| {
        const k = @as(f32, @floatFromInt(i)) * 0.2;

        fx.puff(.{ .at = base.add(around(0).scale(tall * 0.1 * luck())).add(.{ .y = tall * 0.06 }), .vel = fx.wind.scale(0.5).add(.{ .y = tall * (0.45 + 0.8 * k) }), .drag = 0.8, .lift = -tall * 0.3, .age = -0.12 - 0.1 * k, .life = 2.2 + 1.2 * luck(), .from = tall * 0.12, .to = tall * (0.36 + 0.12 * luck()), .tint = white, .late = .{ 0.9, 0.94, 0.97 }, .alpha = 0.42, .shade = 0.6, .book = either(), .first = 32 + 8 * luck(), .pace = 1, .heat = 0, .turn = luck() * 6, .spin = swing() * 0.5, .flip = luck() < 0.5, .floor = base.y, .hold = 0.15 });
    }

    var turn = luck() * std.math.tau;

    for (0..cut(20, 7)) |_| {
        turn += 0.12 + 0.75 * luck() * luck();

        const far = 0.35 + 1.25 * luck();
        const out = Vec3{ .x = @cos(turn), .y = 0.1 + 0.5 * luck(), .z = @sin(turn) };
        const wide = tall * (0.05 + 0.13 * luck() * luck());

        fx.puff(.{ .at = base.add(out.scale(tall * 0.1 * luck())).add(.{ .y = tall * 0.03 }), .vel = out.scale(tall * far), .drag = 1.9, .lift = -tall * 0.1, .age = -0.05 * luck(), .life = 0.7 + 1.3 * luck(), .from = wide * 0.7, .to = wide * (1.9 + 1.2 * luck()), .tint = white, .late = white, .alpha = 0.3 + 0.35 * luck(), .shade = 0.4, .book = either(), .first = 30 + 14 * luck(), .pace = 1, .heat = 0, .turn = luck() * 6, .spin = swing(), .flip = luck() < 0.5, .floor = base.y, .hold = 0.1 });
    }

    for (0..cut(30, 9)) |_| {
        const out = around(0);
        const quick = tall * (0.45 + 1.2 * luck());

        fx.puff(.{ .at = base.add(out.scale(tall * 0.08)), .vel = out.scale(quick * (0.25 + 0.7 * luck())).add(.{ .y = quick }), .drag = 0.5, .lift = -tall * 1.1, .age = -0.04 * luck(), .life = 0.6 + 0.8 * luck(), .from = tall * 0.012, .to = tall * (0.03 + 0.03 * luck()), .tint = white, .late = white, .alpha = 0.6, .shade = 0.25, .cell = .splash, .axial = 0.05 + 0.05 * luck(), .hold = 0.35 });
    }

    for (0..cut(44, 12)) |_| {
        const wide = 0.05 + 0.1 * luck();

        fx.puff(.{ .at = base, .vel = around(0).scale(tall * (0.1 + 0.55 * luck())).add(.{ .y = tall * (0.7 + 1.1 * luck()) }), .drag = 0.15, .lift = -tall * 0.85, .life = 1.5 + 0.9 * luck(), .from = wide, .to = wide * 0.7, .tint = white, .late = white, .alpha = 0.8, .shade = 0.2, .cell = .splash, .axial = 0.018, .hold = 0.6 });
    }
}

pub fn after(at: Vec3, size: f32, wait: f32) void {
    for (&laters) |*l| {
        if (l.live) continue;

        l.* = .{ .at = at, .size = size, .wait = wait, .live = true };

        return;
    }
}

pub fn flame(at: Vec3, tall: f32, power: f32, soot: f32) void {
    var slot: ?*Fire = null;

    for (&fires) |*f| {
        if (f.quiet < fire_out) {
            const moved = f.at.distance(at);

            if (moved < tall * 0.75 + 1.2) {
                f.pace = @max(f.pace, moved / @max(0.008, f.quiet));
                f.at = at;
                f.floor = arms.floorOf(at);
                f.want = power;
                f.tall = @max(f.tall * 0.995, tall);
                f.quiet = 0;

                return;
            }
        } else slot = f;
    }

    const f = slot orelse return;

    f.* = .{ .at = at, .tall = tall, .want = power, .soot = soot, .quiet = 0, .floor = arms.floorOf(at), .seed = luck() * 31 };
}

pub fn step(g: *Game, dt: f32) void {
    if (!fx.ready) return;

    for (g.explosions.items, 0..) |e, i| {
        if (i >= seen.len) break;

        const fresh = e.active and !e.waiting() and e.pos.distance(seen[i]) > 0.01;

        seen[i] = if (e.active) e.pos else .{ .y = -1e9 };

        if (!fresh or e.own or !takes(e)) continue;

        if (e.frag) {
            frag(e.pos, e.radius);
            continue;
        }

        const size = @min(6.5, e.radius) * 0.62;

        if (e.radius < 1.7 or e.total < 0.5) pop(e.pos, size) else go(e.pos, .{}, size);
    }

    advance(dt);

    for (&laters) |*l| {
        if (!l.live) continue;

        l.wait -= dt;

        if (l.wait > 0) continue;

        l.live = false;
        go(l.at, .{ .y = l.size }, l.size);
        g.explosions.spawn(.{ .pos = l.at, .radius = @max(1, l.size), .life = 0.8, .total = 0.8, .own = true });
        g.blastShake(l.at, l.size);
    }

    for (&fires) |*f| {
        if (f.quiet >= fire_out) continue;

        f.quiet += dt;
        f.power = math.approach(f.power, if (f.quiet > 0.35) 0 else f.want, dt * 2.4);
        smoulder(f, dt);
    }

    wreckparts.step(g, dt);
    ail(g, dt);

    if (arms.live()) return;

    arms.shards(dt);
    fx.step(dt);
}

pub fn advance(dt: f32) void {
    for (&bursts) |*b| b.age = @min(b.age + dt, burst_time);
}

fn smoulder(f: *Fire, dt: f32) void {
    const away = f.at.distance(last_eye);

    if (away > smoke_reach) return;

    f.puff -= dt;
    f.ember -= dt;

    if (f.ember <= 0 and away < 160) {
        f.ember = (if (lean) @as(f32, 0.5) else 0.13) + 0.2 * luck();
        fx.puff(.{ .at = f.at.add(.{ .x = swing() * f.tall * 0.4, .y = f.tall * 0.5, .z = swing() * f.tall * 0.4 }), .vel = fx.wind.scale(0.8).add(.{ .x = swing() * 1.6, .y = 2.6 + 3 * luck(), .z = swing() * 1.6 }), .drag = 0.3, .lift = 0.4, .life = 1.1 + 1.4 * luck(), .from = 0.045, .to = 0.02, .tint = .{ 1, 0.66, 0.26 }, .late = .{ 1, 0.28, 0.05 }, .shade = 0, .cell = .glow });
    }

    if (f.puff > 0) return;

    f.puff = @min((if (lean) @as(f32, 0.34) else 0.115) * (1 + away * 0.004), f.tall * (if (lean) @as(f32, 0.8) else 0.4) / @max(0.5, f.pace));
    f.pace *= 0.8;

    const tall = f.tall;

    fx.puff(.{ .at = f.at.add(.{ .x = swing() * tall * 0.3, .y = tall * (0.75 + 0.45 * luck()), .z = swing() * tall * 0.3 }), .vel = fx.wind.scale(0.75).add(.{ .x = swing() * 0.4, .y = 1.6 + 1.1 * tall + 0.6 * luck(), .z = swing() * 0.4 }), .drag = 0.13, .lift = 0.1, .life = (3.4 + 1.8 * luck()) * (0.8 + 0.2 * tall), .from = tall * (0.38 + 0.2 * luck()), .to = tall * (1.3 + 1.1 * luck()) * f.soot, .tint = .{ 0.15, 0.142, 0.136 }, .late = .{ 0.48, 0.48, 0.485 }, .alpha = 0.21 + 0.32 * f.power, .shade = 0.64, .book = either(), .first = 28 + 7 * luck(), .pace = 1, .heat = 0, .turn = luck() * 6, .spin = swing() * 0.4, .flip = luck() < 0.5, .hold = 0.12 });
}

pub fn collect(eye: Vec3) void {
    last_eye = eye;

    for (bursts) |b| {
        if (b.age < burst_time) glare(b, eye);
    }

    for (fires) |f| {
        if (f.quiet >= fire_out or f.power < 0.02) continue;

        const foot = @max(f.at.y - f.tall * 0.75, f.floor + 0.05);
        const pulse = f.power * (0.8 + 0.35 * fx.flicker(f.seed));
        const heat = 0.88 + 0.12 * pulse;

        fx.tilt = .{ 0, 0 };

        for (0..cut(4, 2)) |i| {
            const k: f32 = @floatFromInt(i);
            const half = f.tall * (1.05 - 0.17 * k) * (0.5 + 0.5 * f.power) * (0.92 + 0.16 * fx.flicker(f.seed + k * 3));
            const spread = f.tall * 0.46;

            fx.page(.{ .x = f.at.x + @sin(f.seed + k * 2.1) * spread * (if (i == 0) @as(f32, 0.2) else 1), .y = foot + half * 0.94, .z = f.at.z + @cos(f.seed * 1.7 + k * 2.6) * spread * (if (i == 0) @as(f32, 0.2) else 1) }, half, 0.08 * @sin(k * 7 + f.seed + fx.now() * 6), .{ 0.18, 0.155, 0.13, math.clamp01(f.power * 1.2) }, .burn, @mod(f.seed * 7 + k * 11 + fx.now() * (24 + 3 * k), fx.burn_frames), heat, 0.66, i % 2 == 1, f.floor);
        }

        fx.tilt = .{ 0, 0 };
        fx.lightOver(.{ .x = f.at.x, .y = foot + f.tall * 0.44, .z = f.at.z }, f.tall * 1.34, .{ 1, 0.59, 0.13 }, 0.28 * pulse, f.floor);
        if (foot - f.floor < 0.8) fx.pool(.{ .x = f.at.x, .y = f.floor + 0.065, .z = f.at.z }, f.tall * 1.7, .{ 1, 0.48, 0.105 }, 0.34 * pulse);
    }
}

fn glare(b: Burst, eye: Vec3) void {
    const to = eye.sub(b.at);
    const floor = if (b.low) arms.floorOf(b.at) else fx.nowhere;
    const lens = b.at.add(to.normalize().scale(@min(b.size * 1.5, to.length() * 0.5)));

    fx.tilt = if (b.low and !b.wet) fx.tiltAt(b.at) else .{ 0, 0 };
    defer fx.tilt = .{ 0, 0 };

    if (b.age < 0.05) {
        const k = 1 - b.age / 0.05;

        fx.lightOver(lens, b.size * (1.8 + 6 * b.age), .{ 1, 0.97, 0.88 }, 0.95, floor);
        fx.lightOver(lens, b.size * 4.4, .{ 1, 0.84, 0.6 }, 0.45 * k, floor);
    }

    if (b.age < 0.5) {
        const k = 1 - b.age / 0.5;

        fx.lightOver(lens, b.size * (2.6 - 0.7 * k), .{ 1, 0.5, 0.17 }, 0.5 * k * k * (0.8 + 0.3 * fx.flicker(b.seed)), floor);
    }

    if (b.age >= ring_time) return;

    const k = b.age / ring_time;
    const wide = b.size * (0.6 + 3.8 * (1 - @exp(-b.age * 6)));
    const weak = (1 - k) * (1 - k);

    if (!b.low) return fx.put(b.at, wide * 0.8, .{}, b.seed, .{ 1, 0.96, 0.9, 0.2 * weak }, .ring, 0, 0, 0.6);

    const n = if (b.wet) Vec3{ .y = 1 } else shared.terrain.normal(b.at.x, b.at.z);
    const x = n.cross(.{ .z = 1 }).normalize();
    const base = Vec3{ .x = b.at.x, .y = arms.floorOf(b.at) + 0.25, .z = b.at.z };
    const soil = if (b.wet) [3]f32{ 0.95, 0.98, 1 } else soilTint();

    fx.flatRing(base, x, n.cross(x), wide, .{ math.clamp01(soil[0] * 1.3), math.clamp01(soil[1] * 1.3), math.clamp01(soil[2] * 1.3) }, 0.34 * weak * math.clamp01(b.age * 14));
}

pub fn shine(light: *[4]f32, eye: Vec3) void {
    var best = light[3] / (1 + 0.0008 * eye.sub(.{ .x = light[0], .y = light[1], .z = light[2] }).dot(eye.sub(.{ .x = light[0], .y = light[1], .z = light[2] })));

    for (bursts) |b| {
        if (b.age >= burst_time) continue;

        const k = @max(0, 1 - b.age / 0.6);
        const power = b.size * (if (b.age < 0.06) @as(f32, 4.2) else 3 * k * k * (0.8 + 0.3 * fx.flicker(b.seed)));

        brighter(light, &best, b.at.add(.{ .y = b.size * 0.3 }), power, eye);
    }

    for (fires) |f| {
        if (f.quiet < fire_out and f.power > 0.1) brighter(light, &best, f.at.add(.{ .y = f.tall * 0.4 }), f.tall * 2.6 * f.power * (0.72 + 0.39 * fx.flicker(f.seed)), eye);
    }
}

fn brighter(light: *[4]f32, best: *f32, at: Vec3, power: f32, eye: Vec3) void {
    const away = at.sub(eye);
    const score = power / (1 + 0.0008 * away.dot(away));

    if (score <= best.* or away.length() > 260) return;

    best.* = score;
    light.* = .{ at.x, at.y, at.z, power };
}

pub fn scuff(at: Vec3, size: f32) void {
    const soil = soilTint();

    for (0..cut(3, 1)) |_| {
        fx.puff(.{ .at = at.add(.{ .y = size * 0.4 }), .vel = around(0.35).scale(0.6 + 1.2 * luck()), .drag = 1.4, .lift = 0.2, .life = 0.8 + 0.7 * luck(), .from = size * 0.5, .to = size * (1.4 + 0.6 * luck()), .tint = soil, .late = soil, .alpha = 0.5, .shade = 0.7, .book = either(), .first = 30 + 8 * luck(), .pace = 1, .turn = swing() * 0.8, .flip = luck() < 0.5, .floor = at.y, .hold = 0.1 });
    }
}

pub fn gush(at: Vec3, way: Vec3, power: f32) void {
    fx.puff(.{ .at = at, .vel = way.scale(13 * power).add(around(0).scale(0.7 * luck())), .drag = 1.5, .lift = 2, .life = 0.42 + 0.3 * luck(), .from = 0.4 * power, .to = (1.3 + 0.8 * luck()) * power, .tint = .{ 0.16, 0.14, 0.13 }, .late = .{ 0.13, 0.12, 0.12 }, .heat = 1, .shade = 0.7, .book = either(), .first = 3 + 3 * luck(), .last = 24, .pace = 0.9, .turn = luck() * 6, .spin = swing() * 2, .flip = luck() < 0.5, .hold = 0.6 });
}

pub fn lick(at: Vec3, vel: Vec3, size: f32) void {
    fx.puff(.{ .at = at.add(dome(-1).scale(size * 0.3)), .vel = vel.scale(0.55), .drag = 0.9, .lift = 1, .life = 0.55 + 0.35 * luck(), .from = size * 0.7, .to = size * (1.3 + 0.5 * luck()), .tint = .{ 0.14, 0.13, 0.12 }, .late = .{ 0.12, 0.115, 0.11 }, .heat = 1, .shade = 0.8, .book = either(), .first = 5 + 4 * luck(), .last = 30, .pace = 0.9, .turn = luck() * 6, .spin = swing(), .flip = luck() < 0.5, .hold = 0.45 });
}

pub fn steam(at: Vec3, size: f32) void {
    const white = [3]f32{ 0.93, 0.95, 0.97 };

    fx.puff(.{ .at = at, .vel = fx.wind.scale(0.5).add(.{ .x = swing(), .y = 4 + 4 * luck(), .z = swing() }), .drag = 0.6, .lift = 0.8, .life = 2.2 + 1.6 * luck(), .from = size * 0.35, .to = size * (1.3 + 0.7 * luck()), .tint = white, .late = white, .alpha = 0.34, .shade = 0.55, .book = either(), .first = 36 + 7 * luck(), .pace = 1, .turn = luck() * 6, .spin = swing() * 0.5, .flip = luck() < 0.5, .hold = 0.1 });
}
