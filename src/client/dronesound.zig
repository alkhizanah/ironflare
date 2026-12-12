const std = @import("std");
const shared = @import("shared");
const dronemode = @import("dronemode.zig");
const dronematch = @import("dronematch.zig");

const drone = shared.drone;
const Vec3 = shared.math.Vec3;

pub const Mix = struct {
    pitch: f32 = 1,
    volume: f32 = 0,
    other_pitch: f32 = 1,
    other_volume: f32 = 0,
    wind: f32 = 0,
};

var throttle: f32 = 0;

fn noise(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed.* >> 9)) / 4194304.0 - 1;
}

fn motors(out: []f32, rate: f32, base: f32, spread: f32, air: f32) void {
    const tones = [4]f32{ base, base + spread, base + spread * 2.2, base + spread * 3.1 };
    var phase = [4]f32{ 0, 0.3, 0.6, 0.9 };
    var seed: u32 = 0x9e3779b9;
    var low: f32 = 0;
    var band: f32 = 0;
    const a_low = 1 - @exp(-std.math.tau * 900 / rate);
    const a_band = 1 - @exp(-std.math.tau * 3500 / rate);
    var peak: f32 = 1e-6;

    for (out, 0..) |*s, n| {
        var v: f32 = 0;

        for (&phase, tones) |*p, f| {
            p.* = @mod(p.* + f / rate, 1);

            const saw = 2 * p.* - 1;
            const blade = @sin(std.math.tau * p.* * 2);
            const t: f32 = @floatFromInt(n);
            const beat = 0.85 + 0.15 * @sin(std.math.tau * t / rate * 2.5 + f);

            v += (saw * 0.35 + blade * 0.65) * beat;
        }

        const w = noise(&seed);

        low += (w - low) * a_low;
        band += (w - band) * a_band;
        v = v * 0.22 + (band - low) * air;
        s.* = v;
        peak = @max(peak, @abs(v));
    }

    for (out) |*s| s.* /= peak;
}

pub fn fillWhine(out: []f32, rate: f32) void {
    motors(out, rate, 210, 3.5, 0.9);
}

pub fn fillWhineFar(out: []f32, rate: f32) void {
    motors(out, rate, 190, 4.5, 1.3);
}

pub fn fillZap(out: []f32, rate: f32) void {
    var seed: u32 = 0x1234567;
    var p: f32 = 0;
    var low: f32 = 0;
    const n: f32 = @floatFromInt(out.len);

    for (out, 0..) |*s, i| {
        const t = @as(f32, @floatFromInt(i)) / n;
        const f = 1800 * @exp(-t * 3.2) + 260;
        const env = @exp(-t * 6) * @min(1, t * 80);

        p = @mod(p + f / rate, 1);
        low += (noise(&seed) - low) * 0.3;
        s.* = (@sin(std.math.tau * p) * 0.7 + (2 * p - 1) * 0.25 + low * 0.35 * @exp(-t * 14)) * env;
    }
}

pub fn fillLaunch(out: []f32, rate: f32) void {
    var seed: u32 = 0x7654321;
    var low: f32 = 0;
    var p: f32 = 0;
    const n: f32 = @floatFromInt(out.len);

    for (out, 0..) |*s, i| {
        const t = @as(f32, @floatFromInt(i)) / n;
        const env = @min(1, t * 40) * @exp(-t * 3);

        low += (noise(&seed) - low) * 0.12;
        p = @mod(p + (90 + 160 * t) / rate, 1);
        s.* = (low * 1.6 + @sin(std.math.tau * p) * 0.4) * env;
    }
}

pub fn mix(dt: f32) Mix {
    if (!dronemode.active) return .{};

    const s = dronemode.state;
    const in = dronemode.input;
    const push = @min(1, @abs(in.forward) + @abs(in.strafe) * 0.6 + @abs(in.climb) * 0.8 + @as(f32, if (s.boosting) 0.6 else 0));
    const want = if (s.destroyed) 0 else 0.25 + 0.55 * push + 0.2 * std.math.clamp(s.speed() / drone.top_speed, 0, 1.4);

    throttle += (want - throttle) * @min(1, dt * 5);

    var out: Mix = .{
        .pitch = 0.75 + throttle * 0.75,
        .volume = if (s.destroyed) 0 else 0.22 + throttle * 0.28,
        .wind = std.math.clamp((s.speed() - 6) / 30, 0, 1),
    };

    var near: f32 = 40;
    var who: ?usize = null;

    for (1..dronematch.count) |i| {
        if (!dronematch.alive(i)) continue;

        const d = dronematch.fighters[i].state.pos.sub(s.pos).length();

        if (d >= near) continue;

        near = d;
        who = i;
    }

    if (who) |i| {
        const o = dronematch.fighters[i].state;
        const k = 1 - near / 40;

        out.other_volume = 0.35 * k * k;
        out.other_pitch = 0.8 + std.math.clamp(o.speed() / drone.top_speed, 0, 1.4) * 0.35;
    }

    return out;
}
