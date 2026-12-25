const std = @import("std");
const shared = @import("shared");
const k = @import("craft.zig");
const house = @import("fjordcraft.zig");
const gear = @import("fjordgear.zig");

const Vec3 = k.Vec3;
const Tone = k.Tone;
const v = k.v;
const num = k.num;
const hash = k.hash;
const dim = k.dim;
const blend = k.blend;
const ledger = shared.maps.battle_fjord_ledger;
const land = ledger.land;

const up = v(0, 1, 0);
const pale: Tone = .{ 196, 216, 230 };
const deep: Tone = .{ 92, 152, 190 };
const snow: Tone = .{ 204, 215, 229 };

const Fall = struct {
    z0: f32,
    z1: f32,
    rows: usize,
    cols: usize,

    pub fn at(q: Fall, i: usize, j: usize) k.Knot {
        const steps = &ledger.ice_steps;
        const t = num(i) / num(q.rows - 1) * num(steps.len - 1);
        const r = @min(steps.len - 2, @as(usize, @intFromFloat(t)));
        const f = t - num(r);
        const s = num(j) / num(q.cols - 1);
        const edge = std.math.clamp(@min(s, 1 - s) * 9, 0, 1);
        const wander = 0.7 * k.noise(v(s * 9, t * 0.35, 3));
        const z = q.z0 + (q.z1 - q.z0) * s;
        const big = @abs(@sin(z * 1.15 + wander * 2.2));
        const mid = @abs(@sin(z * 3.1 + 2.4 * k.noise(v(z * 0.6, t * 0.5, 7))));
        const fine = @abs(@sin(z * 8.3 + 1.8 * k.noise(v(z * 1.1, t * 0.9, 9))));
        const flute = 0.55 * @sqrt(big) + 0.3 * @sqrt(mid) + 0.15 * @sqrt(fine);
        const sill = std.math.clamp(t, 0, 1);
        const lump = 0.5 + 0.5 * k.noise(v(z * 0.35, t * 1.3, 11));
        const bulge = sill * edge * (0.45 + 0.05 * t) * (2.1 * flute + 1.4 * lump);
        const x = land.arch(z) + steps[r][0] + (steps[r + 1][0] - steps[r][0]) * f - bulge;
        const floor = land.height(x, z);
        const y = steps[r][1] + (steps[r + 1][1] - steps[r][1]) * f + 0.5 * k.noise(v(z * 0.8, t, 13)) * sill;
        const last = std.math.clamp(t - num(steps.len - 2), 0, 1);
        const level = floor + (@max(y, floor + 0.7) - floor) * (1 - last * last) - 0.12 * last;
        const flat = if (r == 0 or r == 4 or r == 7 or r == 10) @as(f32, 1) else 0;
        const drift = flat * @min(1, 4 * f * (1 - f) + 0.3);
        const tone = blend(blend(deep, pale, flute * 1.35 - 0.25 + 0.3 * k.noise(v(z * 2, t * 2, 17))), .{ 186, 190, 172 }, 0.3 * std.math.clamp(k.noise(v(z * 0.5, t * 0.3, 21)), 0, 1));

        return .{ .p = v(x, level, z + 0.12 * k.noise(v(z * 2, t * 4, 5))), .c = blend(tone, snow, drift * 0.85) };
    }
};

pub fn curtain(z0: f32, z1: f32) void {
    const rows: usize = if (k.fast) 24 else if (k.coarse) 100 else 300;
    const cols: usize = if (k.fast) 34 else if (k.coarse) 120 else 206;

    k.base = .{};
    k.layer = k.plaster;
    k.weave(rows, cols, v(-1, 0.35, 0), Fall{ .z0 = z0, .z1 = z1, .rows = rows, .cols = cols });

    if (k.fast) return;

    for ([_][4]f32{ .{ -8.6, 50.2, 7, 74 }, .{ -12.3, 33, 6, 88 }, .{ -15.6, 26.4, 4, 60 } }, 0..) |ledge, i| {
        for (0..@intFromFloat(ledge[3])) |j| {
            const salt = i * 200 + j;
            const z = z0 + 1.4 + (z1 - z0 - 2.8) * (num(j) + hash(salt, 3)) / ledge[3];
            const x = land.arch(z) + ledge[0] - 1.2 - 1.8 * hash(salt, 5);

            k.icicle(v(x, ledge[1] + 0.8 * hash(salt, 7), z), 0.6 + ledge[2] * hash(salt, 9) * hash(salt, 11), 0.09 + 0.2 * hash(salt, 13), salt);
        }
    }

    for (0..26) |i| {
        const z = z0 - 1 + (z1 - z0 + 2) * hash(i, 15);
        const x = land.arch(z) - 26 - 6 * hash(i, 17);
        const r = 0.35 + 0.9 * hash(i, 19) * hash(i, 21);

        k.boulder(v(x, land.height(x, z) + r * 0.3, z), .{ .r = v(r * 1.3, r * 0.85, r), .salt = i, .c = .{ 150, 190, 212 }, .capped = snow, .rows = 13, .cols = 17, .square = 0.75, .lump = 0.24 });
    }
}

pub fn floe(at: Vec3, size: f32, salt: usize) void {
    const jag = ledger.forms.jag;
    const n = 3 + @as(usize, @intFromFloat(2.99 * jag(salt, 41)));

    k.layer = k.plaster;

    for (0..n) |i| {
        const w = num(i) * 2.4 + jag(salt + i, 43);
        const r = if (i == 0) 0 else size * (0.45 + 0.5 * jag(salt + i, 45));
        const s = size * (if (i == 0) @as(f32, 1.25) else 0.55 + 0.5 * jag(salt + i, 47));
        const pose = ledger.forms.Pose.turned(v(at.x + @cos(w) * r, at.y - 0.1 * s, at.z + @sin(w) * r), w * 1.7, 0.5 - 1.0 * jag(salt + i, 49), 0.45 - 0.9 * jag(salt + i, 51));

        k.base = .{ .o = pose.at, .x = pose.x, .y = pose.y, .z = pose.z };
        k.boulder(v(0, s * 0.22, 0), .{ .r = v(s * 0.62, s * 0.5, s * 0.42), .salt = salt + i, .c = blend(.{ 128, 174, 200 }, .{ 172, 202, 218 }, jag(salt + i, 53)), .capped = snow, .rows = if (k.fast) 5 else 21, .cols = if (k.fast) 6 else 28, .square = 0.86, .lump = 0.2 });
    }

    if (k.fast) return;

    k.base = .{ .o = at };

    for (0..9) |i| {
        const w = hash(salt + i, 3) * std.math.tau;
        const r = size * (1 + 0.9 * hash(salt + i, 5));
        const s = 0.07 + 0.16 * hash(salt + i, 7);
        const x = @cos(w) * r;
        const z = @sin(w) * r;

        k.boulder(v(x, house.ground(at.x + x, at.z + z) - at.y + s * 0.4, z), .{ .r = v(s * 1.3, s * 0.7, s), .salt = salt + i, .c = .{ 172, 204, 220 }, .rows = 6, .cols = 8, .square = 0.8, .lump = 0.2 });
    }
}

pub fn hut(at: Vec3, yaw: f32, tone: Tone) void {
    const pose = ledger.forms.Pose.turned(at, yaw, 0, 0);
    const home = k.Set{ .o = pose.at, .x = pose.x, .y = pose.y, .z = pose.z };
    const salt = house.saltOf(at.x, at.z);
    const trim: Tone = .{ 206, 200, 186 };

    k.base = home;

    if (k.fast) {
        k.layer = k.planks;
        k.bar(.{ -1.1, 0.14, -1.35 }, .{ 1.1, 2.15, 1.35 }, .{ .w = 0, .h = 0, .bevel = 0 }, tone);
    } else {
        const gate = [1]house.Gap{.{ .at = 0, .half = 0.42, .low = 0.04, .high = 1.8, .kind = .door }};
        const pane = [1]house.Gap{.{ .at = 0, .half = 0.34, .low = 1.02, .high = 1.55, .kind = .window }};

        for (0..4) |i| {
            const end = i % 2 == 0;
            const gaps: []const house.Gap = if (i == 0) &gate else if (i == 2) &.{} else &pane;
            const side = house.Side{ .half = if (end) 1.1 else 1.35, .tall = 2.0, .pitch = if (end) 0.27 else 0, .gaps = gaps, .salt = salt + i };

            k.base = home.moved(0, 0.14, 0).yawed(num(i) * std.math.pi / 2).moved(0, 0, if (end) 1.35 else 1.1);
            house.siding(side, tone);
            house.corners(side, trim);

            for (gaps) |g| {
                house.casing(g, trim, salt + i);
                k.layer = if (i == 0) k.detail else k.glass;
                k.bar(.{ g.at - g.half, g.low, -0.02 }, .{ g.at + g.half, g.high, 0.012 }, .{ .w = 0, .h = 0, .bevel = 0 }, if (i == 0) dim(tone, 0.6) else .{ 62, 80, 94 });
                k.layer = k.detail;

                if (i == 0) {
                    for (0..5) |j| k.beam(v(-0.34 + 0.17 * num(j), 0.06, 0.02), v(-0.34 + 0.17 * num(j), 1.78, 0.02), v(0, 0, 1), .{ .w = 0.155, .h = 0.022, .bevel = 0.005, .salt = salt + j }, dim(tone, 0.62));
                    for ([_]f32{ 0.35, 1.45 }) |y| k.bar(.{ -0.4, y, 0.03 }, .{ 0.4, y + 0.1, 0.055 }, .{ .w = 0, .h = 0, .bevel = 0.006 }, dim(tone, 0.54));

                    k.layer = k.metal;
                    k.coil(v(0.3, 0.95, 0.07), v(1, 0, 0), 0.05, 0.008, 1, .{ 50, 50, 52 });
                } else for ([_]f32{ -1, 1 }) |s| k.bar(.{ s * 0.012 - 0.012, g.low, 0.01 }, .{ s * 0.012 + 0.012, g.high, 0.035 }, .{ .w = 0, .h = 0, .bevel = 0.003 }, trim);
            }
        }
    }

    k.base = home;
    k.layer = k.detail;

    for ([_]f32{ -1.12, 1.12 }) |x| {
        k.bar(.{ x - 0.07, 0.0, -1.7 }, .{ x + 0.07, 0.14, 1.8 }, .{ .w = 0, .h = 0, .bevel = if (k.fast) 0 else 0.02, .salt = salt }, .{ 118, 106, 92 });

        if (!k.fast) k.beam(v(x, 0.07, 1.78), v(x, 0.34, 2.12), up, .{ .w = 0.14, .h = 0.1, .bevel = 0.015, .step = 0.1 }, .{ 118, 106, 92 });
    }

    k.layer = k.plaster;
    k.base = home.moved(0, 2.16, 0);
    k.pillow(v(0, 0, 0), .{ .w = 2.7, .d = 3.24, .h = 0.46, .salt = salt, .rows = if (k.fast) 6 else 38, .cols = if (k.fast) 6 else 44, .edge = 7, .ragged = 0.02 });
    k.base = home;
    k.layer = k.metal;
    k.round(v(0.6, 2.2, -0.8), v(0.6, 3.2, -0.8), 0.085, 0.085, .{ .sides = if (k.fast) 5 else 18, .step = 0.2 }, .{ 70, 62, 56 });

    if (k.fast) return;

    k.round(v(0.6, 3.27, -0.8), v(0.6, 3.36, -0.8), 0.17, 0.02, .{ .sides = 18, .step = 0.05, .caps = .{ 60, 54, 50 } }, .{ 70, 62, 56 });
    gear.icicles(v(-1.3, 2.18, 1.6), v(1.3, 2.18, 1.6), salt, 26);

    for ([_]f32{ -1.33, 1.33 }) |x| gear.icicles(v(x, 2.18, -1.6), v(x, 2.18, 1.6), salt + 31, 30);

    k.layer = k.metal;
    k.round(v(2.2, 0.02, 0.6), v(2.2, 0.05, 0.6), 0.22, 0.22, .{ .sides = 26, .step = 1, .caps = .{ 34, 58, 70 } }, .{ 120, 150, 166 });
    k.layer = k.detail;
    k.round(v(1.75, 0.02, 0.75), v(2.2, 0.62, 0.6), 0.012, 0.008, .{ .sides = 7, .step = 0.2 }, .{ 128, 96, 60 });
    k.bar(.{ 1.9, 0, -0.5 }, .{ 2.4, 0.36, -0.15 }, .{ .w = 0, .h = 0, .bevel = 0.02, .salt = salt }, .{ 146, 118, 84 });

    for (0..14) |i| {
        const w = hash(salt + i, 31) * std.math.tau;
        const r = 0.28 + 0.3 * hash(salt + i, 33);

        k.layer = k.plaster;
        k.boulder(v(2.2 + @cos(w) * r, 0.02, 0.6 + @sin(w) * r), .{ .r = v(0.06, 0.04, 0.05), .salt = i, .c = .{ 190, 208, 222 }, .rows = 5, .cols = 6 });
    }
}
