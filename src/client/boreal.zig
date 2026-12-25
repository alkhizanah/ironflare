const std = @import("std");

pub const ray_width = 2048;
pub const ray_height = 128;
pub const lanes = 5;
pub const segments = 480;
pub const star_count = 3400;
pub const ribbon_vertices = lanes * (segments + 1) * 2;
pub const ribbon_indices = lanes * segments * 6;

const Wave = [ray_width]f32;

pub const Star = struct { position: [3]f32, color: [3]f32, size: f32, seed: f32 };

pub const milky_pole = [3]f32{ 0.52, 0.42, 0.74 };

fn step(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

fn bell(x: f32) f32 {
    return @exp(-x * x);
}

fn wave(random: std.Random, out: *Wave, cells: usize, octaves: u5) void {
    out.* = @splat(0);

    var knots: [1024]f32 = undefined;
    var amplitude: f32 = 1;
    var total: f32 = 0;

    for (0..octaves) |octave| {
        const count = cells << @intCast(octave);

        for (knots[0..count]) |*k| k.* = random.float(f32);

        for (out, 0..) |*v, x| {
            const at = @as(f32, @floatFromInt(x * count)) / ray_width;
            const i: usize = @trunc(at);
            const f = at - @as(f32, @floatFromInt(i));
            const w = f * f * (3 - 2 * f);

            v.* += amplitude * (knots[i % count] * (1 - w) + knots[(i + 1) % count] * w);
        }

        total += amplitude;
        amplitude *= 0.5;
    }

    for (out) |*v| v.* /= total;
}

const Column = struct { energy: f32, base: f32, streak: f32, tall: f32, foot: f32, ceiling: f32, gust: f32 };

pub fn rays(pixels: *[ray_width * ray_height][4]u8) void {
    var prng = std.Random.DefaultPrng.init(41);
    const random = prng.random();
    var waves: [8]Wave = undefined;
    const plan = [8]struct { usize, u5 }{ .{ 14, 3 }, .{ 60, 2 }, .{ 240, 2 }, .{ 20, 3 }, .{ 40, 3 }, .{ 30, 3 }, .{ 22, 2 }, .{ 120, 2 } };

    for (&waves, plan) |*w, p| wave(random, w, p[0], p[1]);

    var streaks: Wave = @splat(0);
    var lifts: Wave = @splat(0);

    for (0..70) |k| {
        const centre = random.float(f32) * ray_width;
        const width = ([_]f32{ 2, 3.5, 7, 16 })[k % 4] * (0.8 + 0.5 * random.float(f32));
        const strength = std.math.pow(f32, random.float(f32), 2.5);
        const lift = random.float(f32);

        for (&streaks, &lifts, 0..) |*s, *l, x| {
            const away = @abs(@as(f32, @floatFromInt(x)) - centre);
            const g = strength * bell(@min(away, ray_width - away) / width);

            s.* += g;
            l.* += g * lift;
        }
    }

    for (0..ray_width) |x| {
        const broad = waves[0][x];
        const middle = waves[1][x];
        const streak = @min(streaks[x], 1);
        const column = Column{
            .energy = step(0.24, 0.78, 0.52 * broad + 0.32 * middle + 0.16 * waves[2][x]),
            .base = 0.30 + 0.70 * step(0.25, 0.75, 0.7 * broad + 0.3 * middle),
            .streak = streak,
            .tall = 0.60 + 0.95 * waves[3][x] + 0.55 * @min(lifts[x], 1),
            .foot = 0.145 + 0.05 * (waves[4][x] - 0.5) - 0.02 * streak,
            .ceiling = 0.45 + 0.3 * waves[5][x],
            .gust = step(0.25, 0.78, 0.6 * waves[6][x] + 0.4 * waves[7][x]),
        };

        for (0..ray_height) |y| pixels[y * ray_width + x] = emission(column, (@as(f32, @floatFromInt(y)) + 0.5) / ray_height);
    }
}

fn emission(c: Column, v: f32) [4]u8 {
    const y = v - c.foot;
    const above = @max(y, 0);
    const rise = step(-0.040, 0.034, y);
    const top = 1 - step(c.ceiling, 1, v);
    const high = step(0, 0.25, above);
    const body = c.base * (1 - high) + (c.energy * 0.95 + 0.05) * high + 0.50 * c.streak * step(-0.01, 0.08, above);
    const haze = 0.16 * bell(@min(y, 0) / 0.055) * @exp(-above * 4) * step(0, 0.05, v) * (0.4 + 0.6 * c.energy);
    const green = rise * @exp(-above * 5.2 / c.tall) * body + 0.10 * rise * @exp(-above * 2.6 / c.tall) * c.energy + haze;
    const violet = step(0.04, 0.42, above) * @exp(-@max(above - 0.16, 0) * 3 / c.tall) * (c.energy * 0.75 + 0.40 * c.streak + 0.14);
    const fringe = bell((y + 0.022) / 0.021) * std.math.pow(f32, c.energy, 1.5);

    return .{ byte(green * top * 0.8), byte(violet * top * 0.9), byte(fringe), byte(c.gust) };
}

fn byte(v: f32) u8 {
    return @round(std.math.clamp(v, 0, 1) * 255);
}

pub fn ribbon(positions: *[ribbon_vertices][3]f32, indices: *[ribbon_indices]u16) void {
    const stride = (segments + 1) * 2;

    for (0..lanes) |lane| {
        for (0..segments + 1) |i| {
            const along = 2 * @as(f32, @floatFromInt(i)) / segments - 1;

            for (0..2) |up| positions[lane * stride + i * 2 + up] = .{ along, @floatFromInt(up), @floatFromInt(lane) };
        }

        for (0..segments) |i| {
            const first: u16 = @intCast(lane * stride + i * 2);

            indices[(lane * segments + i) * 6 ..][0..6].* = .{ first, first + 2, first + 3, first, first + 3, first + 1 };
        }
    }
}

pub fn stars(out: *[star_count]Star) void {
    var prng = std.Random.DefaultPrng.init(5);
    const random = prng.random();
    const pole_length = @sqrt(milky_pole[0] * milky_pole[0] + milky_pole[1] * milky_pole[1] + milky_pole[2] * milky_pole[2]);
    var count: usize = 0;

    while (count < star_count) {
        const up = random.float(f32);
        const turn = random.float(f32) * std.math.tau;
        const flat = @sqrt(1 - up * up);
        const d = [3]f32{ flat * @cos(turn), up, flat * @sin(turn) };
        const band = (d[0] * milky_pole[0] + d[1] * milky_pole[1] + d[2] * milky_pole[2]) / pole_length;

        if (up < 0.03 or random.float(f32) > 0.22 + 0.78 * @exp(-band * band * 20)) continue;

        const m = random.float(f32);
        const warmth = random.float(f32);
        const light = 0.16 + 0.36 * m + 7.5 * @max(m - 0.90, 0);
        const tone: [3]f32 = if (warmth < 0.62) .{ 0.72, 0.84, 1 } else if (warmth < 0.86) .{ 1, 0.97, 0.92 } else .{ 1, 0.78, 0.55 };

        out[count] = .{
            .position = d,
            .color = .{ @min(tone[0] * light, 1), @min(tone[1] * light, 1), @min(tone[2] * light, 1) },
            .size = 1 + 0.45 * m + step(0.965, 1, m),
            .seed = random.float(f32),
        };
        count += 1;
    }
}

test "ray sheet wraps without a seam and fades at both ends" {
    const pixels = try std.testing.allocator.create([ray_width * ray_height][4]u8);

    defer std.testing.allocator.destroy(pixels);

    rays(pixels);

    for (0..ray_height) |y| {
        const row = pixels[y * ray_width ..][0..ray_width];

        for (row[0], row[ray_width - 1]) |a, b| try std.testing.expect(@abs(@as(i32, a) - b) < 40);
    }

    for (pixels[0..ray_width], pixels[(ray_height - 1) * ray_width ..]) |low, high| {
        for (low[0..3], high[0..3]) |a, b| try std.testing.expect(a <= 3 and b <= 3);
    }
}

test "stars stay above the horizon" {
    var out: [star_count]Star = undefined;

    stars(&out);

    for (out) |s| {
        const length = @sqrt(s.position[0] * s.position[0] + s.position[1] * s.position[1] + s.position[2] * s.position[2]);

        try std.testing.expectApproxEqAbs(@as(f32, 1), length, 0.001);
        try std.testing.expect(s.position[1] >= 0.03);
    }
}

test "curtain triangles keep one lane and one winding" {
    var positions: [ribbon_vertices][3]f32 = undefined;
    var indices: [ribbon_indices]u16 = undefined;

    ribbon(&positions, &indices);

    for (0..ribbon_indices / 3) |i| {
        const a = positions[indices[i * 3]];
        const b = positions[indices[i * 3 + 1]];
        const c = positions[indices[i * 3 + 2]];

        try std.testing.expect(a[2] == b[2] and b[2] == c[2]);
        try std.testing.expect((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0);
    }
}
