const std = @import("std");

pub const star_count = 6200;

pub const Star = struct { position: [3]f32, color: [3]f32, size: f32, seed: f32 };

pub const milky_pole = [3]f32{ 0.52, 0.42, 0.74 };

fn step(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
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

        if (up < 0.03 or random.float(f32) > 0.6 + 0.4 * @exp(-band * band * 20)) continue;

        const m = random.float(f32);
        const warmth = random.float(f32);
        const light = 0.24 + 0.80 * m * m + 7 * @max(m - 0.84, 0);
        const tone: [3]f32 = if (warmth < 0.62) .{ 0.80, 0.88, 1 } else if (warmth < 0.95) .{ 0.96, 0.97, 1 } else .{ 1, 0.86, 0.70 };

        out[count] = .{
            .position = d,
            .color = .{ @min(tone[0] * light, 1), @min(tone[1] * light, 1), @min(tone[2] * light, 1) },
            .size = 0.8 + 0.2 * m + 0.35 * step(0.965, 1, m),
            .seed = random.float(f32),
        };
        count += 1;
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
