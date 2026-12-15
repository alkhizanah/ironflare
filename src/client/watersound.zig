const std = @import("std");

// A short, filtered rush followed by quieter, rising droplet resonances.
// Synthesized once at audio load, then played by the existing positional mixer.
pub fn fill(out: []f32, rate: f32) void {
    var seed: u32 = 0x8d928c91;
    var low: f32 = 0;
    var soft: f32 = 0;
    var phase: f32 = 0;
    var drop: f32 = 0;
    var hz: f32 = 0;

    for (out, 0..) |*sample, i| {
        seed = seed *% 1664525 +% 1013904223;
        const t = @as(f32, @floatFromInt(i)) / rate;
        const n = @as(f32, @floatFromInt(seed >> 9)) / 4194304 - 1;
        soft += 0.52 * (n - soft);
        low += 0.105 * (soft - low);
        const rush = @exp(-19 * t) + 0.46 * @exp(-36 * @abs(t - 0.071));
        if (seed < 7600000) {
            drop = 0.22;
            hz = 420 + @as(f32, @floatFromInt(seed % 1270));
        }
        hz += 11500 / rate;
        phase += (2 * std.math.pi) * hz / rate;
        drop *= 1 - 102 / rate;
        const edge = std.math.clamp(@min(t * 260, (0.34 - t) * 65), 0, 1);
        sample.* = edge * ((low * 1.3 + (soft - low) * 0.34) * rush + 0.9 * @sin(phase) * drop * @exp(-6 * t));
    }
}

test "water transient starts and ends quietly with a bounded decay" {
    var data: [10880]f32 = undefined;
    fill(&data, 32000);
    var early: f32 = 0;
    var tail: f32 = 0;
    for (data, 0..) |sample, i| {
        try std.testing.expect(@abs(sample) < 1);
        if (i < data.len / 2) early += sample * sample else tail += sample * sample;
    }
    try std.testing.expect(early > 1 and early > 5 * tail);
    try std.testing.expect(data[0] == 0 and @abs(data[data.len - 1]) < 0.001);
}
