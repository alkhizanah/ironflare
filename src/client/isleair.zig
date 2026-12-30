const std = @import("std");
const shared = @import("shared");
const fx = @import("guidedfx.zig");
const smoketrail = @import("smoketrail.zig");
const assets = @import("assets.zig");

const Vec3 = shared.math.Vec3;
const smooth = shared.terrain.smooth;

const Trail = struct { from: Vec3, to: Vec3, life: f32, seed: f32 };

const wreck = Vec3{ .x = 922, .y = 3, .z = -292 };
const billows = 54;
const wisps = 44;

const trails = [_]Trail{
    .{ .from = .{ .x = 940, .y = 196, .z = -270 }, .to = .{ .x = 1420, .y = 330, .z = 180 }, .life = 70, .seed = 3 },
    .{ .from = .{ .x = 250, .y = 560, .z = 760 }, .to = .{ .x = -980, .y = 330, .z = 900 }, .life = 84, .seed = 11 },
    .{ .from = .{ .x = -60, .y = 640, .z = 560 }, .to = .{ .x = -760, .y = 300, .z = 1180 }, .life = 96, .seed = 23 },
};

const bank = [_]Vec3{
    .{ .x = 96, .y = 116, .z = -118 },
    .{ .x = 190, .y = 100, .z = -176 },
    .{ .x = 300, .y = 88, .z = -262 },
    .{ .x = 402, .y = 72, .z = -330 },
    .{ .x = 520, .y = 52, .z = -390 },
};

fn part(seed: f32) f32 {
    const v = @sin(seed * 12.9898) * 43758.547;

    return v - @floor(v);
}

fn cell(i: usize) fx.Cell {
    return @fromBackingInt(@as(u8, @intCast(i % 4)));
}

pub fn active() bool {
    return !assets.mobile and shared.terrain.current == .battle_island;
}

pub fn drift(clock: f32) void {
    if (!active()) return;

    column(clock);
    mist(clock);

    for (trails) |t| trail(t, clock);
}

fn column(clock: f32) void {
    for (0..billows) |i| {
        const own: f32 = @floatFromInt(i);
        const turn = clock / 34 + own / billows;
        const k = turn - @floor(turn);
        const lap = own * 7.31 + @floor(turn) * 3.17;
        const wide = 4 + 36 * k;
        const spin = lap * 2.4 + k * 1.6;
        const out = wide * (0.2 + 0.7 * part(lap));
        const tone = 0.05 + 0.13 * k + 0.05 * part(lap + 4.2);
        const at = wreck.add(.{ .x = @cos(spin) * out + 34 * k * k, .y = 176 * k * (1.3 - 0.3 * k), .z = @sin(spin) * out - 12 * k });

        fx.put(at, 7 + 27 * @sqrt(k), .{}, lap + k * 0.7, .{ tone * 1.05, tone, tone * 0.98, (0.53 + 0.17 * part(lap + 2.8)) * smooth(0, 0.04, k) * (1 - smooth(0.45, 1, k)) }, cell(i), 0, 0.55, 0);
    }

    for (0..7) |i| {
        const own: f32 = @floatFromInt(i);
        const beat = 0.7 + 0.3 * @sin(clock * 7.3 + own * 2.1);

        fx.light(wreck.add(.{ .x = (part(own) - 0.5) * 7, .y = 1 + 2 * part(own + 3) * beat, .z = (part(own + 5) - 0.5) * 20 }), 3.6 * beat, .{ 1, 0.46, 0.13 }, 0.85);
    }
}

fn mist(clock: f32) void {
    for (0..wisps) |i| {
        const own: f32 = @floatFromInt(i);
        const run = @mod(own / wisps + clock * 0.0016, 1);
        const along = run * @as(f32, @floatFromInt(bank.len - 1));
        const n: usize = @intFromFloat(@min(along, @as(f32, @floatFromInt(bank.len)) - 1.001));
        const t = along - @as(f32, @floatFromInt(n));
        const mid = bank[n].add(bank[n + 1].sub(bank[n]).scale(t));
        const at = mid.add(.{ .x = (part(own + 1.7) - 0.5) * 22, .y = (part(own + 8.3) - 0.5) * 9, .z = (part(own + 4.1) - 0.5) * 22 });

        fx.put(at, 15 + 11 * part(own + 6.6), .{}, own * 1.9 + clock * 0.004, .{ 0.93, 0.95, 0.97, (0.19 + 0.13 * part(own + 2.2)) * smooth(0, 0.1, run) * (1 - smooth(0.86, 1, run)) }, cell(i), 0, 0.35, 0);
    }
}

fn trail(t: Trail, clock: f32) void {
    const at = @mod(clock + 20 + t.seed * 7, t.life);

    smoketrail.stretch(t.from, t.to, 60, at / 12, 12, t.life, t.seed);
}
