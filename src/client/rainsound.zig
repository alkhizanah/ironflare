const std = @import("std");

// Two filtered noise bands and scattered, short drop transients. The mixer
// crossfades the extra tail using its standard seamless loop generator.
pub fn fill(out: []f32, rate: f32) void {
    var seed: u32 = 0x34f7c91;
    var soft: f32 = 0;
    var low: f32 = 0;
    var drop: f32 = 0;
    for (out) |*sample| {
        seed = seed *% 1664525 +% 1013904223;
        const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304 - 1;
        soft += (white - soft) * 0.42;
        low += (soft - low) * 0.065;
        drop *= 1 - 270 / rate;
        if (seed < 5100000) drop = 0.27;
        sample.* = low * 0.85 + soft * 0.31 + (white - soft) * (0.085 + drop);
    }
}

test "rain loop is audible, bounded and continuous through the crossfade" {
    var raw: [22050 + 1024]f32 = undefined;
    fill(&raw, 22050);
    const continuation = raw[22050];
    @import("enginemodel.zig").seamless(&raw, 22050);
    try std.testing.expectEqual(continuation, raw[0]);
    var energy: f32 = 0;
    for (raw) |sample| {
        try std.testing.expect(@abs(sample) < 1);
        energy += sample * sample;
    }
    try std.testing.expect(energy > 100 and energy < 2205);
}
