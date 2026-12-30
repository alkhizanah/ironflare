const std = @import("std");
const math = @import("math.zig");

pub const Device = enum { keys, pad, touch, pads };

const Feel = struct {
    curve: f32,
    slow: f32,
    fast: f32,
    back: f32,
    reverse: f32,
    assist: f32,
    ramp: f32 = 0,
    bite: f32 = 0,
};

pub fn feel(d: Device) Feel {
    return switch (d) {
        .keys => .{ .curve = 1, .slow = 7, .fast = 4.2, .back = 12, .reverse = 16, .assist = 0.75, .bite = 0.06 },
        .pad => .{ .curve = 1.2, .slow = 14, .fast = 10, .back = 14, .reverse = 18, .assist = 0.5 },
        .touch => .{ .curve = 1.35, .slow = 10, .fast = 6, .back = 11, .reverse = 14, .assist = 0.9 },
        .pads => .{ .curve = 1, .slow = 6.5, .fast = 3.6, .back = 12, .reverse = 16, .assist = 0.9, .ramp = 5 },
    };
}

const fast_speed: f32 = 45;
const tap_time: f32 = 0.12;
const calm: f32 = 0.66;
const lock_from: f32 = 0.1;
const lock_time: f32 = 0.3;
const lock_back: f32 = 4;

pub const Pilot = struct {
    value: f32 = 0,
    held: f32 = 0,
    lock: f32 = 0,

    pub fn shape(p: *Pilot, raw: f32, device: Device, speed: f32, sliding: bool, dt: f32) f32 {
        const f = feel(device);
        const x = std.math.clamp(raw, -1, 1);
        const target = std.math.sign(x) * std.math.pow(f32, @abs(x), f.curve);
        const pace = math.clamp01((@abs(speed) - 8) / (fast_speed - 8));

        p.held = if (target * p.value < 0) 0 else if (target != 0) p.held + dt else 0;

        const late = math.clamp01((p.held - tap_time) / tap_time);
        const reverse = f.reverse * (if (sliding) 1 + 0.26 * pace else 1);
        const rate = if (target * p.value < 0) reverse else if (@abs(target) < @abs(p.value)) f.back else f.slow + (f.fast - f.slow + f.ramp * late) * pace;

        if (f.bite > 0 and target * p.value >= 0 and @abs(p.value) < f.bite * @abs(target)) p.value = std.math.sign(target) * f.bite * @abs(target);

        p.value = math.approach(p.value, target, dt * rate);

        const dug: f32 = if (sliding) 1 else if (p.held > lock_from) math.clamp01((@abs(x) - 0.55) / 0.3) else 0;

        p.lock = math.approach(p.lock, dug, dt * (if (dug > p.lock) 1 / lock_time else lock_back));

        const quick = math.clamp01((@abs(speed) - 8) / 12);

        return p.value * (1 - (1 - calm) * (1 - p.lock) * quick);
    }
};

test "a keyboard tap eases in and returns quickly" {
    var p: Pilot = .{};
    const dt: f32 = 1.0 / 60.0;

    for (0..6) |_| _ = p.shape(1, .keys, 46, false, dt);

    try std.testing.expect(p.value > 0.4 and p.value < 0.7);

    for (0..12) |_| _ = p.shape(1, .keys, 46, false, dt);

    try std.testing.expect(p.value > 0.95);

    for (0..9) |_| _ = p.shape(0, .keys, 46, false, dt);

    try std.testing.expectEqual(@as(f32, 0), p.value);
}

test "a short pad tap is a small correction and a hold reaches full lock" {
    var p: Pilot = .{};
    const dt: f32 = 1.0 / 60.0;

    for (0..5) |_| _ = p.shape(1, .pads, 46, false, dt);

    try std.testing.expect(p.value > 0.2 and p.value < 0.35);

    for (0..10) |_| _ = p.shape(0, .pads, 46, false, dt);

    try std.testing.expectEqual(@as(f32, 0), p.value);

    for (0..18) |_| _ = p.shape(1, .pads, 46, false, dt);

    try std.testing.expectEqual(@as(f32, 1), p.value);
}

test "a held key bites on the first tick and reaches full lock in about a quarter second" {
    var p: Pilot = .{};
    const dt: f32 = 1.0 / 60.0;

    _ = p.shape(1, .keys, 46, false, dt);

    try std.testing.expect(p.value >= 0.1);

    for (0..2) |_| _ = p.shape(1, .keys, 46, false, dt);

    try std.testing.expect(p.value < 0.4);

    for (0..11) |_| _ = p.shape(1, .keys, 46, false, dt);

    try std.testing.expectEqual(@as(f32, 1), p.value);
}

test "a tap at speed stays calm and a held key keeps growing to the whole wheel" {
    var p: Pilot = .{};
    const dt: f32 = 1.0 / 60.0;
    var out: f32 = 0;

    for (0..6) |_| out = p.shape(1, .keys, 46, false, dt);

    try std.testing.expect(out > 0.25 and out < 0.4);

    for (0..20) |_| {
        const last = out;

        out = p.shape(1, .keys, 46, false, dt);

        try std.testing.expect(out > last or out == 1);
    }

    try std.testing.expectEqual(@as(f32, 1), out);
}

test "slow cars and slides get the whole wheel" {
    const dt: f32 = 1.0 / 60.0;
    var slow: Pilot = .{};
    var slide: Pilot = .{};
    var out: f32 = 0;

    for (0..18) |_| out = slow.shape(1, .keys, 6, false, dt);

    try std.testing.expectEqual(@as(f32, 1), out);

    for (0..42) |_| out = slide.shape(1, .keys, 46, true, dt);

    try std.testing.expect(out > 0.98);
}

test "fast countersteer crosses center earlier during a slide without changing the steering limit" {
    for ([_]f32{ 1.0 / 60, 1.0 / 120 }) |dt| {
        var slide: Pilot = .{ .value = 1, .lock = 1 };
        var turn = slide;
        const frames: usize = @intFromFloat(@round(0.05 / dt));
        for (0..frames) |_| {
            _ = slide.shape(-1, .keys, 56, true, dt);
            _ = turn.shape(-1, .keys, 56, false, dt);
        }
        try std.testing.expect(slide.value <= 0 and turn.value > 0);
        for (0..60) |_| _ = slide.shape(-1, .keys, 56, true, dt);
        try std.testing.expectEqual(@as(f32, -1), slide.value);
    }
}
