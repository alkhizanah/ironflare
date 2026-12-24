const std = @import("std");
const enginemodel = @import("enginemodel.zig");

fn noise(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed.* >> 9)) / 4194304.0 - 1;
}

fn pole(hz: f32, rate: f32) f32 {
    return 1 - @exp(-std.math.tau * hz / rate);
}

fn normalize(out: []f32) void {
    var peak: f32 = 1e-6;

    for (out) |s| peak = @max(peak, @abs(s));

    for (out) |*s| s.* /= peak;
}

pub fn fillWhizz(out: []f32, rate: f32) void {
    var seed: u32 = 0x51ab3e7;
    var lo: f32 = 0;
    var hi: f32 = 0;

    for (out, 0..) |*s, i| {
        const t = @as(f32, @floatFromInt(i)) / rate;
        const white = noise(&seed);
        const crack = if (t < 0.0012) 1 - 2 * t / 0.0012 else 0;
        const sweep = 1500 + 5200 * @exp(-t * 22);

        hi += (white - hi) * pole(sweep * 1.5, rate);
        lo += (hi - lo) * pole(sweep * 0.55, rate);
        s.* = crack * 0.9 + (hi - lo) * 2.4 * @exp(-t * 26) * @min(1, t * 700);
    }

    normalize(out);
}

pub fn fillJet(out: []f32, rate: f32) void {
    var seed: u32 = 0x3d9f1c5;
    var r1: f32 = 0;
    var r2: f32 = 0;
    var body: f32 = 0;
    var under: f32 = 0;
    var top: f32 = 0;

    for (out) |*s| {
        const white = noise(&seed);

        r1 += (white - r1) * pole(150, rate);
        r2 += (r1 - r2) * pole(150, rate);
        body += (white - body) * pole(1300, rate);
        under += (body - under) * pole(260, rate);
        top += (white - top) * pole(5200, rate);
        s.* = r2 * 5.2 + (body - under) * 1.5 + (top - body) * 0.34;
    }

    normalize(out);
}

pub fn fillGravel(out: []f32, rate: f32) void {
    var seed: u32 = 0x6b43a9d;
    var low: f32 = 0;
    var body: f32 = 0;
    var top: f32 = 0;
    var grain: f32 = 0;

    for (out) |*s| {
        const white = noise(&seed);

        if (seed < 17000000) grain = 0.35 + @as(f32, @floatFromInt(seed % 1000)) * 0.00065;

        grain *= 1 - 420 / rate;
        low += (white - low) * pole(170, rate);
        body += (white - body) * pole(900, rate);
        top += (white - top) * pole(4200, rate);
        s.* = low * 2.6 + (body - low) * 0.5 + (top - body) * (0.12 + grain);
    }

    normalize(out);
}

pub fn fillSquealFrom(src: []const i16, out: []f32) void {
    const from = src.len * 12 / 100;
    const span = src.len * 58 / 100;
    const grain = @min(span, 2600);
    const hop = grain / 2;
    var seed: u32 = 0x19c4d73;
    var at: usize = 0;

    @memset(out, 0);

    while (at < out.len) : (at += hop) {
        _ = noise(&seed);

        const start = from + if (span > grain) seed % (span - grain) else 0;

        for (0..grain) |k| {
            if (at + k >= out.len) break;

            const w = @sin(std.math.pi * @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(grain)));

            out[at + k] += @as(f32, @floatFromInt(src[start + k])) / 32768 * w;
        }
    }

    normalize(out);
}

pub fn loopEnd(raw: []const f32, overlap: usize, search: usize) usize {
    if (raw.len <= overlap * 2 + search) return raw.len -| overlap;

    var best: f32 = -1e9;
    var end = raw.len - overlap;

    for (0..search) |lag| {
        const n = raw.len - overlap - lag;
        var dot: f32 = 0;
        var power: f32 = 1e-6;

        for (raw[0..overlap], raw[n..][0..overlap]) |a, b| {
            dot += a * b;
            power += b * b;
        }

        const score = dot / @sqrt(power);

        if (score > best) {
            best = score;
            end = n;
        }
    }

    return end;
}

pub fn closeLoop(raw: []f32, overlap: usize, search: usize) []f32 {
    const n = loopEnd(raw, overlap, search);

    if (n + overlap <= raw.len) enginemodel.seamless(raw[0 .. n + overlap], n);

    return raw[0..n];
}

pub fn softEdges(samples: []i16, rate: f32) void {
    const head = @min(samples.len / 2, @as(usize, @intFromFloat(rate * 0.0006)));
    const tail = @min(samples.len / 2, @as(usize, @intFromFloat(rate * 0.006)));

    for (samples[0..head], 0..) |*s, i| s.* = scaled(s.*, @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(head)));

    for (0..tail) |i| {
        const s = &samples[samples.len - 1 - i];

        s.* = scaled(s.*, @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(tail)));
    }
}

fn scaled(s: i16, k: f32) i16 {
    return @intFromFloat(@as(f32, @floatFromInt(s)) * k);
}

pub const Limiter = struct {
    pub const ahead = 96;
    pub const ceiling: f32 = 0.89;
    const release: f32 = 0.00025;
    const attack: f32 = 0.055;

    line: [ahead][2]f32 = @splat(.{ 0, 0 }),
    at: usize = 0,
    low: f32 = 1,
    held: usize = 0,
    gain: f32 = 1,

    pub fn run(l: *Limiter, out: []f32) void {
        var i: usize = 0;

        while (i + 1 < out.len) : (i += 2) {
            const peak = @max(@abs(out[i]), @abs(out[i + 1]));
            const want = if (peak > ceiling) ceiling / peak else 1;

            if (want <= l.low) {
                l.low = want;
                l.held = ahead;
            } else if (l.held > 0) l.held -= 1 else l.low += (want - l.low) * release;

            l.gain += (l.low - l.gain) * attack;

            const late = l.line[l.at];

            l.line[l.at] = .{ out[i], out[i + 1] };
            l.at = (l.at + 1) % ahead;
            out[i] = std.math.clamp(late[0] * l.gain, -0.98, 0.98);
            out[i + 1] = std.math.clamp(late[1] * l.gain, -0.98, 0.98);
        }
    }
};

test "limiter leaves quiet sound alone and holds loud sound under the ceiling" {
    var l: Limiter = .{};
    var quiet: [2048]f32 = undefined;

    for (&quiet, 0..) |*s, i| s.* = 0.4 * @sin(@as(f32, @floatFromInt(i / 2)) * 0.1);

    const before = quiet;

    l.run(&quiet);

    for (quiet[Limiter.ahead * 2 ..], before[0 .. before.len - Limiter.ahead * 2]) |a, b| try std.testing.expectApproxEqAbs(b, a, 1e-5);

    var loud: [8192]f32 = undefined;

    for (&loud, 0..) |*s, i| s.* = 3 * @sin(@as(f32, @floatFromInt(i / 2)) * 0.1);

    l.run(&loud);

    var over: usize = 0;

    for (loud) |s| {
        try std.testing.expect(@abs(s) <= 0.98);

        if (@abs(s) > Limiter.ceiling + 0.03) over += 1;
    }

    try std.testing.expect(over < 60);
}

test "a closed loop has no jump at its seam" {
    var raw: [9000]f32 = undefined;

    for (&raw, 0..) |*s, i| s.* = @sin(@as(f32, @floatFromInt(i)) * 0.07);

    const out = closeLoop(&raw, 600, 400);

    try std.testing.expect(@abs(out[0] - out[out.len - 1]) < 0.09);
}

test "synthesised sounds are bounded" {
    var buf: [9000]f32 = undefined;

    fillWhizz(buf[0..5000], 32000);
    fillJet(&buf, 32000);
    fillGravel(&buf, 32000);

    for (buf) |s| try std.testing.expect(std.math.isFinite(s) and @abs(s) <= 1);
}

test "edges fade to silence" {
    var s: [4000]i16 = @splat(9000);

    softEdges(&s, 22050);

    try std.testing.expectEqual(@as(i16, 0), s[0]);
    try std.testing.expectEqual(@as(i16, 0), s[s.len - 1]);
    try std.testing.expectEqual(@as(i16, 9000), s[2000]);
}
