const std = @import("std");
const shared = @import("shared");
const k = @import("craft.zig");
const gear = @import("fjordgear.zig");

const Vec3 = k.Vec3;
const Tone = k.Tone;
const v = k.v;
const num = k.num;
const hash = k.hash;
const dim = k.dim;
const blend = k.blend;
const Shape = shared.maps.battle_fjord_ledger.Ship;
const long = Shape.long;

const up = v(0, 1, 0);
const rust: Tone = .{ 116, 70, 50 };
const scale: Tone = .{ 78, 46, 36 };
const coat: Tone = .{ 66, 76, 82 };
const cream: Tone = .{ 172, 166, 150 };
const steel: Tone = .{ 96, 78, 66 };
const snow: Tone = .{ 200, 211, 226 };
const snow_low: Tone = .{ 172, 190, 214 };

fn spot(s: f32, a: f32) Vec3 {
    const p = Shape.skin(s, a);

    return v(p[0], p[1], p[2]);
}

fn away(s: f32, a: f32) Vec3 {
    const e: f32 = 0.004;
    const along = spot(@min(1, s + e), a).sub(spot(@max(0, s - e), a));
    const over = spot(s, @min(1, a + 0.02)).sub(spot(s, @max(-1, a - 0.02)));
    const n = over.cross(along).normalize();

    return if (n.x * a < 0) n.neg() else n;
}

const Plate = struct {
    s0: f32,
    s1: f32,
    a0: f32,
    a1: f32,
    rows: usize,
    cols: usize,
    lap: f32,
    salt: usize,
    lining: bool,

    pub fn at(q: Plate, i: usize, j: usize) k.Knot {
        const s = q.s0 + (q.s1 - q.s0) * num(i) / num(q.rows - 1);
        const a = q.a0 + (q.a1 - q.a0) * num(j) / num(q.cols - 1);
        const p = spot(s, a);
        const seed = num(q.salt % 613) * 1.3;
        const dent = 0.045 * k.noise(v(p.x * 0.5 + seed, p.y * 0.8, p.z * 0.6)) + 0.012 * k.noise(v(p.z * 2.3, p.y * 2.3, seed));
        const out = if (q.lining) -0.09 else q.lap + dent;
        const top = Shape.deck(s) + 1.05;
        const paint = std.math.clamp((p.y - top + 3) / 1.6 + 0.9 * k.noise(v(p.z * 0.7, p.y * 0.9, 3)) + 0.6 * k.noise(v(p.z * 3.1, p.y * 1.4, 9)), 0, 1);
        const run = std.math.clamp(k.noise(v(p.z * 2.2 + seed, p.y * 0.18, 5)) * 1.6, 0, 1);
        const frost = std.math.clamp((1.6 - p.y) / 2.2 + 0.7 * k.noise(v(p.z * 0.9, p.y * 1.7, 12)), 0, 1);
        const base = blend(blend(rust, scale, 0.5 + 0.9 * k.noise(v(p.z * 1.3, p.y * 1.1, seed))), blend(coat, dim(coat, 0.8), hash(q.salt, 1)), paint * 0.85);

        return .{ .p = p.add(away(s, a).scale(out)), .c = if (q.lining) dim(.{ 58, 46, 42 }, 0.7 + 0.5 * k.noise(v(p.z * 1.7, p.y, 2))) else blend(blend(base, .{ 128, 66, 38 }, run * 0.75), .{ 178, 196, 212 }, frost * 0.62) };
    }
};

fn gone(s: f32, a: f32) bool {
    const r = s * 24;
    const c = (a + 1) * 5;

    return r > 9 and r < 12 and c > 7 and c < 9 and !(r > 11 and c > 8);
}

fn plating() void {
    const runs: usize = if (k.fast) 24 else 48;
    const strakes: usize = if (k.fast) 10 else 20;

    k.layer = k.metal;

    for (0..runs) |i| {
        for (0..strakes) |j| {
            const s0 = num(i) / num(runs);
            const s1 = num(i + 1) / num(runs);
            const a0 = num(j) / num(strakes) * 2 - 1;
            const a1 = num(j + 1) / num(strakes) * 2 - 1;
            const mid = spot((s0 + s1) / 2, (a0 + a1) / 2);

            if (mid.y < -2.4 or gone((s0 + s1) / 2, (a0 + a1) / 2)) continue;

            const rows: usize = if (k.fast) 2 else if (k.coarse) 5 else 14;
            const cols: usize = if (k.fast) 2 else if (k.coarse) 4 else 9;
            const salt = i * 31 + j;

            k.weave(rows, cols, away((s0 + s1) / 2, (a0 + a1) / 2), Plate{ .s0 = s0 - 0.0006, .s1 = s1 + 0.0006, .a0 = a0 - 0.004, .a1 = a1 + 0.004, .rows = rows, .cols = cols, .lap = if ((i + j) % 2 == 0) 0.018 else 0.0, .salt = salt, .lining = false });

            if (k.fast) continue;
            if (s0 > 0.3 and s1 < 0.6) k.weave(3, 3, away(s0, (a0 + a1) / 2).neg(), Plate{ .s0 = s0, .s1 = s1, .a0 = a0, .a1 = a1, .rows = 3, .cols = 3, .lap = 0, .salt = salt, .lining = true });
            if (k.coarse or mid.y < -0.5) continue;

            for (0..9) |r| {
                const a = a0 + (a1 - a0) * (num(r) + 0.5) / 9;
                const n = away(s0, a);
                const at = spot(s0 + 0.0012, a).add(n.scale(0.016));

                k.round(at, at.add(n.scale(0.016)), 0.019, 0.013, .{ .sides = 6, .step = 1, .caps = scale }, scale);
            }
        }
    }
}

fn ribs() void {
    for (0..9) |i| {
        const s = (8.6 + 0.5 * num(i)) / 24;
        var last: ?Vec3 = null;

        for (0..15) |j| {
            const a = 0.05 + 0.95 * num(j) / 14;
            const here = spot(s, a).sub(away(s, a).scale(0.2));

            if (last) |p| k.beam(p, here, v(0, 0, 1), .{ .w = 0.09, .h = 0.26, .bevel = 0.012, .step = 0.5, .salt = i * 9 + j, .fade = 0.25 }, .{ 92, 58, 44 });

            last = here;
        }
    }

    for (0..46) |i| {
        const s0: f32 = 9.0 / 24.0;
        const s1: f32 = 11.0 / 24.0;
        const w = num(i) / 46 * 4;
        const t = w - @floor(w);
        const at: [2]f32 = switch (@as(usize, @intFromFloat(w))) {
            0 => .{ s0 + (s1 - s0) * t, 0.4 },
            1 => .{ s1, 0.4 + 0.4 * t },
            2 => .{ s1 - (s1 - s0) * t, 0.8 },
            else => .{ s0, 0.8 - 0.4 * t },
        };
        const n = away(at[0], at[1]);
        const p = spot(at[0], at[1]);
        const in = spot((s0 + s1) / 2, 0.6).sub(p).normalize();

        k.beam(p.sub(in.scale(0.1)), p.add(in.scale(0.2 + 0.5 * hash(i, 5))).add(n.scale(0.35 * (hash(i, 7) - 0.6))), n, .{ .w = 0.2 + 0.24 * hash(i, 9), .h = 0.025, .bevel = 0.004, .step = 0.2, .wander = 0.03, .salt = i }, scale);
    }
}

const Floor = struct {
    rows: usize,
    cols: usize,

    pub fn at(q: Floor, i: usize, j: usize) k.Knot {
        const s = num(i) / num(q.rows - 1);
        const a = num(j) / num(q.cols - 1) * 2 - 1;
        const x = a * (Shape.beam(s) - 0.1);
        const z = (s - 0.5) * long;
        const lean = 0.4 * std.math.pow(f32, @max(0, -a), 6) + 0.24 * std.math.pow(f32, @max(0, a), 6);
        const deep = 0.05 + 0.09 * k.noise(v(x * 0.5, 1, z * 0.4)) + 0.04 * k.noise(v(x * 1.9, 4, z * 1.9));
        const bare = std.math.clamp((0.035 - deep) * 16, 0, 1);
        const board = if (@mod(x + 40, 0.22) < 0.03) @as(f32, 0.7) else 1;

        return .{ .p = v(x, Shape.deck(s) + 0.03 + @max(0, deep) + lean, z), .c = blend(blend(snow_low, snow, 0.5 + 4 * deep), dim(.{ 116, 104, 92 }, board), bare) };
    }
};

fn decking() void {
    const rows: usize = if (k.fast) 24 else if (k.coarse) 120 else 300;
    const cols: usize = if (k.fast) 5 else if (k.coarse) 24 else 80;

    k.layer = k.plaster;
    k.weave(rows, cols, up, Floor{ .rows = rows, .cols = cols });
    k.layer = k.metal;

    for ([_]f32{ -1, 1 }) |side| {
        const n: usize = if (k.fast) 24 else 72;

        for (0..n) |i| {
            const s0 = num(i) / num(n);
            const s1 = num(i + 1) / num(n);
            const p = spot(s0, side);
            const q = spot(s1, side);

            k.beam(p.add(v(-side * 0.06, 0.02, 0)), q.add(v(-side * 0.06, 0.02, 0)), up, .{ .w = 0.26, .h = 0.07, .bevel = 0.02, .step = 2, .salt = i, .fade = 0.2 }, dim(coat, 0.9));

            if (k.fast) {
                const e = v(-side * 0.16, 0, 0);

                k.flat(.{ p.add(e), q.add(e), q.add(e).sub(v(0, 1.1, 0)), p.add(e).sub(v(0, 1.1, 0)) }, v(-side, 0, 0), .{ 96, 60, 46 });

                continue;
            }

            const e = v(-side * 0.1, 0, 0);

for ([_]f32{ -1, 1 }) |face| k.flat(.{ p.add(e), q.add(e), q.add(e).sub(v(0, 1.08, 0)), p.add(e).sub(v(0, 1.08, 0)) }, v(face * side, 0, 0), dim(.{ 96, 60, 46 }, 0.86 + 0.2 * hash(i, 43)));
            k.beam(p.add(v(-side * 0.5, -1.02, 0)), p.add(v(-side * 0.14, -0.05, 0)), v(0, 0, 1), .{ .w = 0.05, .h = 0.09, .bevel = 0.008, .step = 0.6, .salt = i }, dim(rust, 0.9));
            k.layer = k.plaster;
            k.beam(p.add(v(-side * 0.06, 0.08, 0)), q.add(v(-side * 0.06, 0.08, 0)), up, .{ .w = 0.24 + 0.05 * hash(i, 41), .h = 0.1, .bevel = 0.045, .step = 0.12, .wander = 0.02, .salt = i * 3 }, snow_low);
            k.layer = k.metal;
        }

        if (!k.fast) for (0..20) |i| gear.icicles(spot(0.03 + 0.044 * num(i), side).add(v(side * 0.1, 0, 0)), spot(0.074 + 0.044 * num(i), side).add(v(side * 0.1, 0, 0)), i * 71 + 9, 22);

        k.layer = k.metal;
    }
}

threadlocal var home: k.Set = .{};

const Sheet = struct {
    wide: f32,
    high: f32,
    rows: usize,
    cols: usize,
    seed: f32,
    c: Tone,

    pub fn at(q: Sheet, i: usize, j: usize) k.Knot {
        const x = q.wide * (num(j) / num(q.cols - 1) - 0.5);
        const y = q.high * num(i) / num(q.rows - 1);
        const worn = std.math.clamp(1.7 * k.noise(v(x * 0.9 + q.seed, y * 0.7, 4)) + 0.7 * k.noise(v(x * 4 + q.seed, y * 1.1, 8)) - 0.25 + 0.5 * @max(0, 0.4 - y), 0, 1);
        const run = std.math.clamp(1.5 * k.noise(v(x * 3 + q.seed, y * 0.2, 14)), 0, 1);

        return .{ .p = v(x, y, 0.025 * k.noise(v(x * 1.1 + q.seed, y * 1.1, 1))), .c = blend(blend(q.c, .{ 138, 84, 52 }, run * 0.55), scale, worn * 0.9) };
    }
};

fn block(a: [3]f32, b: [3]f32, c: Tone, ports: []const [2]f32) void {
    const wide = b[0] - a[0];
    const deep = b[2] - a[2];
    const high = b[1] - a[1];
    const mid = home.moved((a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2);

    for (0..4) |i| {
        const run = if (i % 2 == 1) deep else wide;
        const rows: usize = if (k.fast) 2 else k.count(high / if (k.coarse) @as(f32, 0.5) else 0.13) + 1;
        const cols: usize = if (k.fast) 2 else k.count(run / if (k.coarse) @as(f32, 0.5) else 0.13) + 1;

        k.base = mid.yawed(num(i) * std.math.pi / 2).moved(0, 0, (if (i % 2 == 1) wide else deep) / 2);
        k.layer = k.metal;
        k.weave(rows, cols, v(0, 0, 1), Sheet{ .wide = run, .high = high, .rows = rows, .cols = cols, .seed = num(i) * 17 + a[1], .c = c });

        if (k.fast) continue;

        for (0..k.count(run / 1.9) + 1) |j| {
            const x = -run / 2 + run * num(j) / num(k.count(run / 1.9));

            k.bar(.{ x - 0.035, 0, 0 }, .{ x + 0.035, high, 0.035 }, .{ .w = 0, .h = 0, .bevel = 0.006, .step = 0.8, .salt = j, .fade = 0.2 }, dim(c, 0.86));
        }

        k.bar(.{ -run / 2 - 0.05, high - 0.12, 0 }, .{ run / 2 + 0.05, high, 0.07 }, .{ .w = 0, .h = 0, .bevel = 0.01, .step = 1 }, dim(c, 0.9));

        for (ports) |p| {
            const n = k.count(run / p[1]);

            for (0..n) |j| {
                const x = -run / 2 + run * (num(j) + 0.5) / num(n);

                if (i == 0 and a[1] < 6 and @abs(x + 0.45) < 1) continue;

                window(x, p[0], j * 7 + i * 3, a[1] > 8);
            }
        }
    }

    k.base = mid;
    k.layer = k.metal;
    k.flat(.{ v(-wide / 2, high, -deep / 2), v(wide / 2, high, -deep / 2), v(wide / 2, high, deep / 2), v(-wide / 2, high, deep / 2) }, up, c);
}

fn window(x: f32, y: f32, salt: usize, square: bool) void {
    const smashed = hash(salt, 3) < 0.35;
    const pane: Tone = if (smashed) .{ 22, 24, 28 } else .{ 62, 80, 92 };

    k.layer = k.metal;

    if (square) {
        k.layer = if (smashed) k.plaster else k.glass;
        k.bar(.{ x - 0.5, y - 0.55, 0.0 }, .{ x + 0.5, y + 0.55, 0.045 }, .{ .w = 0, .h = 0, .bevel = 0 }, pane);
        k.layer = k.metal;

        for ([_]f32{ -1, 1 }) |s| {
            k.bar(.{ x + s * 0.54 - 0.05, y - 0.62, 0 }, .{ x + s * 0.54 + 0.05, y + 0.62, 0.08 }, .{ .w = 0, .h = 0, .bevel = 0.012 }, .{ 92, 74, 60 });
            k.bar(.{ x - 0.59, y + s * 0.58 - 0.05, 0 }, .{ x + 0.59, y + s * 0.58 + 0.05, 0.085 }, .{ .w = 0, .h = 0, .bevel = 0.012 }, .{ 92, 74, 60 });
        }

        k.layer = k.plaster;
        k.pillow(v(x, y - 0.53, 0.09), .{ .w = 1.0, .d = 0.13, .h = 0.09, .salt = salt, .rows = 14, .cols = 6, .edge = 5 });

        return;
    }

    k.coil(v(x, y, 0.05), v(0, 0, 1), 0.33, 0.055, 1, .{ 110, 84, 58 });
    k.layer = if (smashed) k.plaster else k.glass;
    k.round(v(x, y, 0), v(x, y, 0.04), 0.31, 0.31, .{ .sides = 22, .step = 1, .caps = pane }, pane);
}

fn blanket(a: [3]f32, b: [3]f32, deep: f32, salt: usize) void {
    k.base = home.moved((a[0] + b[0]) / 2, b[1], (a[2] + b[2]) / 2);
    k.layer = k.plaster;
    k.pillow(v(0, -0.03, 0), .{ .w = b[0] - a[0], .d = b[2] - a[2], .h = deep, .salt = salt, .rows = if (k.fast) 5 else 44, .cols = if (k.fast) 5 else 52, .edge = 11, .ragged = 0.02 });
}

fn upperworks() void {
    block(.{ -5.2, 4.2, -33 }, .{ 5.2, 8.9, -18 }, cream, &.{ .{ 2.75, 2.4 }, .{ 1.1, 4.1 } });
    blanket(.{ -5.6, 8.9, -33.6 }, .{ 5.6, 8.9, -17.2 }, 0.34, 3);
    block(.{ -4.1, 9.1, -30 }, .{ 4.1, 12.3, -20.6 }, dim(cream, 1.06), &.{.{ 1.95, 1.62 }});
    blanket(.{ -4.6, 12.3, -30.6 }, .{ 4.6, 12.3, -19.8 }, 0.36, 5);

    k.base = home;
    k.layer = k.metal;

    const funnel = [_][4]f32{ .{ 12.2, 15.5, 1.5, 1.42 }, .{ 15.5, 16.4, 1.45, 1.43 }, .{ 16.4, 17.2, 1.42, 1.38 } };

    for (funnel, 0..) |f, i| k.round(v(0, f[0], -26.5 - 0.166 * (f[0] - 12.4)), v(0, f[1], -26.5 - 0.166 * (f[1] - 12.4)), f[2], f[3], .{ .sides = if (k.fast) 10 else 48, .step = 0.3, .salt = i, .fade = 0.2, .caps = if (i == 2) .{ 28, 26, 26 } else null }, if (i == 1) .{ 178, 172, 158 } else .{ 128, 44, 36 });

    if (!k.fast) {
        for ([_]f32{ 12.5, 15.5, 16.4, 17.2 }) |y| k.coil(v(0, y, -26.5 - 0.166 * (y - 12.4)), v(0, 0.986, -0.164), 1.47, 0.045, 1, scale);

        k.round(v(0.9, 12.3, -24.8), v(0.9, 17.6, -25.7), 0.1, 0.1, .{ .sides = 12, .step = 0.6 }, steel);
        k.bar(.{ -1.05, 4.4, -18.05 }, .{ 0.15, 6.55, -17.93 }, .{ .w = 0, .h = 0, .bevel = 0.05 }, .{ 74, 62, 54 });
        k.coil(v(-0.45, 5.6, -17.9), v(0, 0, 1), 0.16, 0.018, 1, steel);

        for ([_]f32{ -5.35, 5.35 }) |x| {
            for (0..8) |i| {
                const z = -33.2 + 2.2 * num(i);

                k.round(v(x, 8.9, z), v(x, 9.95, z), 0.024, 0.024, .{ .sides = 8, .step = 1 }, steel);

                if (i > 0) for ([_]f32{ 9.4, 9.95 }) |y| k.round(v(x, y, z - 2.2), v(x, y + 0.03 * (hash(i, 4) - 0.5), z), 0.02, 0.02, .{ .sides = 8, .step = 1.1 }, steel);
            }
        }

        k.base = home.moved(3.4, 8.9, -20.45);
        gear.ladderway(v(0, 0, 0.02), 3.4);
        k.base = home;
    }

    k.layer = k.metal;

    const spar: Tone = .{ 136, 100, 70 };
    const sides: usize = if (k.fast) 5 else 22;

    k.round(v(0, 4, 2), v(0, 21, 2), 0.42, 0.22, .{ .sides = sides, .step = 0.6, .fade = 0.2 }, spar);
    k.round(v(0, 6.2, 2.5), v(2.6, 15.4, 15.5), 0.24, 0.13, .{ .sides = sides, .step = 0.6, .fade = 0.2 }, spar);
    k.round(v(0, 6.2, 1.5), v(-3.2, 9.6, -13), 0.24, 0.13, .{ .sides = sides, .step = 0.6, .fade = 0.2 }, spar);

    for ([_][6]f32{ .{ 0, 20.6, 2, 2.6, 15.4, 15.5 }, .{ 0, 20.6, 2, 0, 8.0, 42.1 }, .{ 0, 20.6, 2, -6.6, 5.2, 4 }, .{ 0, 20.6, 2, 6.6, 5.2, 4 }, .{ 0, 20.6, 2, -6.6, 5.2, -1 }, .{ 0, 20.6, 2, 6.6, 5.2, -1 }, .{ 0, 20.6, 2, -3.2, 9.6, -13 } }) |l| k.round(v(l[0], l[1], l[2]), v(l[3], l[4], l[5]), 0.03, 0.03, .{ .sides = if (k.fast) 3 else 8, .step = 3 }, .{ 66, 54, 46 });

    if (!k.fast) {
        k.round(v(0, 20.7, 2), v(0, 21.1, 2), 0.3, 0.3, .{ .sides = 18, .step = 1, .caps = spar }, spar);
        k.bar(.{ -1.4, 13.6, 1.9 }, .{ 1.4, 13.75, 2.1 }, .{ .w = 0, .h = 0, .bevel = 0.02 }, spar);
        k.base = home.moved(0, 5.2, 2.44);
        gear.ladderway(v(0, 0, 0), 8.2);
    }

    for ([_]f32{ -8, 13 }, 0..) |z, i| {
        block(.{ -3, 4.3, z - 3.6 }, .{ 3, 5.35, z + 3.6 }, .{ 112, 70, 52 }, &.{});
        blanket(.{ -3, 5.35, z - 3.6 }, .{ 2.8, 5.35, z + 3.5 }, 0.26, 21 + i);
    }

    k.base = home;
    k.layer = k.metal;
    k.round(v(-1.4, 6.3, 30), v(1.4, 6.3, 30), 0.5, 0.5, .{ .sides = if (k.fast) 8 else 26, .step = 0.4, .caps = steel }, .{ 78, 66, 58 });

    if (k.fast) return;

    for ([_]f32{ -1.45, -0.05, 1.45 }) |x| k.round(v(x - 0.05, 6.3, 30), v(x + 0.05, 6.3, 30), 0.78, 0.78, .{ .sides = 30, .step = 1, .caps = .{ 104, 70, 52 } }, .{ 92, 62, 48 });
    for (0..9) |i| k.coil(v(-1.2 + 0.13 * num(i), 6.3, 30), v(1, 0, 0), 0.55, 0.045, 1, .{ 92, 70, 54 });
    for ([_]f32{ -1.8, 1.8 }) |x| k.bar(.{ x - 0.12, 5.1, 29.5 }, .{ x + 0.12, 6.5, 30.5 }, .{ .w = 0, .h = 0, .bevel = 0.03 }, rust);
    for ([_]f32{ -1, 1 }) |s| {
        for ([_]f32{ 0, 0.7 }) |o| k.round(v(s * 3.6, 5.4, 24 + o), v(s * 3.6, 6.25, 24 + o), 0.17, 0.2, .{ .sides = 16, .step = 0.3, .caps = steel }, .{ 86, 62, 50 });
    }

    k.layer = k.plaster;
    k.pillow(v(0, 6.72, 30), .{ .w = 2.6, .d = 0.7, .h = 0.16, .rows = 26, .cols = 12, .edge = 4 });
}

pub fn build(at: k.Set) void {
    home = at;
    k.base = home;
    plating();

    if (!k.fast) ribs();

    decking();
    upperworks();
    k.base = .{};
}
