const std = @import("std");
const builtin = @import("builtin");

pub const low_floor: f32 = 0.12;
pub const high_floor: f32 = 0.08;
pub const keep_s: f32 = 0.1;
pub const effect_ms: u16 = 300;

pub const Gate = struct {
    low: u8 = 0,
    high: u8 = 0,
    since: f32 = 1,

    pub fn want(g: *Gate, low: u8, high: u8, dt: f32) bool {
        g.since += dt;

        const moved = @max(@abs(@as(i16, low) - g.low), @abs(@as(i16, high) - g.high));
        const silent = low == 0 and high == 0;
        const send = if (moved == 0) !silent and g.since >= keep_s else if (silent) true else if (g.since < 0.008) false else if (moved > 40) true else if (g.since < 0.015) false else moved > 4 or g.since >= 0.05;

        if (!send) return false;

        g.low = low;
        g.high = high;
        g.since = 0;

        return true;
    }
};

pub fn level(value: f32, strength: f32, floor: f32) u8 {
    const v = value * std.math.clamp(strength, 0, 1);

    if (v < 0.02) return 0;

    return @intFromFloat(@round(@min(1, floor + (1 - floor) * v) * 255));
}

pub const Effect = extern struct {
    kind: u16,
    id: i16,
    direction: u16,
    button: u16,
    interval: u16,
    length: u16,
    delay: u16,
    pad: u16 = 0,
    strong: u16,
    weak: u16,
    rest: [28]u8 = @splat(0),
};

pub const InputEvent = extern struct {
    sec: isize = 0,
    usec: isize = 0,
    kind: u16,
    code: u16,
    value: i32,
};

const ff_rumble: u16 = 0x50;
pub const ev_ff: u16 = 0x15;
pub const eviocsff: c_int = 0x40000000 | (@sizeOf(Effect) << 16) | (0x45 << 8) | 0x80;

pub fn effect(id: i16, low: u8, high: u8) Effect {
    return .{ .kind = ff_rumble, .id = id, .direction = 0, .button = 0, .interval = 0, .length = effect_ms, .delay = 0, .strong = @as(u16, low) * 257, .weak = @as(u16, high) * 257 };
}

test "the output gate limits the send rate but stops at once" {
    var g: Gate = .{};
    var sends: u32 = 0;
    var value: u8 = 100;

    for (0..1000) |i| {
        value = 100 + @as(u8, @intCast(i % 20));

        if (g.want(value, value, 0.001)) sends += 1;
    }

    try std.testing.expect(sends > 20 and sends <= 70);
    try std.testing.expect(g.want(0, 0, 0.001));
    try std.testing.expect(!g.want(0, 0, 5));
}

test "a held level is refreshed before the effect runs out" {
    var g: Gate = .{};
    var sends: u32 = 0;

    for (0..60) |_| {
        if (g.want(90, 90, 1.0 / 60.0)) sends += 1;
    }

    try std.testing.expect(sends >= 9 and sends <= 12);
    try std.testing.expect(keep_s * 1000 < effect_ms);
}

test "strength scales and silences the motors" {
    try std.testing.expectEqual(@as(u8, 0), level(1, 0, 0.1));
    try std.testing.expectEqual(@as(u8, 0), level(0.01, 1, 0.1));
    try std.testing.expectEqual(@as(u8, 255), level(1, 1, 0.1));
    try std.testing.expect(level(1, 0.5, 0.06) > 120 and level(1, 0.5, 0.06) < 145);
}

test "the force feedback structs match the kernel" {
    if (builtin.os.tag != .linux or @sizeOf(usize) != 8) return;

    try std.testing.expectEqual(48, @sizeOf(Effect));
    try std.testing.expectEqual(16, @offsetOf(Effect, "strong"));
    try std.testing.expectEqual(10, @offsetOf(Effect, "length"));
    try std.testing.expectEqual(24, @sizeOf(InputEvent));
    try std.testing.expectEqual(0x40304580, eviocsff);
}
