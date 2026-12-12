const std = @import("std");

pub const outer: f32 = 0.95;

pub const Stick = struct {
    x: f32 = 0,
    y: f32 = 0,
    mag: f32 = 0,
    raw: f32 = 0,
};

pub const Zones = struct {
    left: f32,
    right: f32,
    trigger: f32,
    fire: f32,
};

pub const worn: Zones = .{ .left = 0.15, .right = 0.12, .trigger = 0.08, .fire = 0.25 };
pub const hall: Zones = .{ .left = 0.05, .right = 0.04, .trigger = 0.02, .fire = 0.12 };

pub fn pick(chosen: f32, auto: f32) f32 {
    return if (chosen < 0) auto else chosen;
}

pub fn stick(x: f32, y: f32, dead: f32, curve: f32) Stick {
    const len = @sqrt(x * x + y * y);

    if (len <= dead or len < 0.001) return .{};

    const raw = @min(1, (len - dead) / @max(outer - dead, 0.05));
    const mag = std.math.pow(f32, raw, curve);

    return .{ .x = x / len * mag, .y = y / len * mag, .mag = mag, .raw = raw };
}

pub fn trigger(value: f32, dead: f32) f32 {
    return std.math.clamp((value - dead) / @max(outer - dead, 0.05), 0, 1);
}

pub fn bend(value: f32, curve: f32) f32 {
    return std.math.pow(f32, value, curve);
}

pub const Gate = struct {
    held: bool = false,

    pub fn update(g: *Gate, value: f32, on: f32) bool {
        const off = @max(on * 0.6, on - 0.08);

        g.held = if (g.held) value > off else value > on;

        return g.held;
    }
};

const hall_names = [_][]const u8{
    "gamesir",
    "ultimate 2",
    "ultimate 3",
    "8bitdo pro 3",
    "ultimate wireless bluetooth",
    "ultimate bt",
    "vader3",
    "vader4",
    "vader5",
    "vader 3",
    "vader 4",
    "vader 5",
    "apex 4",
    "apex4",
    "apex 5",
    "apex5",
    "direwolf",
    "gulikit",
    "kingkong",
    "king kong",
    "machenike g5",
    "easysmx x15",
    "easysmx x05",
    "easysmx d05",
    "easysmx d10",
    "mobapad",
    "stealth ultra",
    "wolverine v3",
    "revolution5 pro",
    "revolution 5 pro",
};

const old_names = [_][]const u8{
    "gamesir t1",
    "gamesir-t1",
    "gamesir t2",
    "gamesir-t2",
    "gamesir t3",
    "gamesir-t3",
    "gamesir t4w",
    "gamesir-t4w",
    "gamesir t4 pro",
    "gamesir-t4 pro",
    "gamesir g3",
    "gamesir-g3",
    "gamesir g4",
    "gamesir-g4",
    "gamesir g5",
    "gamesir-g5",
    "gamesir x1",
    "gamesir-x1",
    "gamesir x2 ",
    "gamesir-x2 ",
};

pub fn isHall(text: []const u8) bool {
    var low: [384]u8 = undefined;
    const n = @min(text.len, low.len);

    for (text[0..n], 0..) |c, k| low[k] = std.ascii.toLower(c);

    for (old_names) |word| {
        if (std.mem.indexOf(u8, low[0..n], word) != null) return false;
    }

    for (hall_names) |word| {
        if (std.mem.indexOf(u8, low[0..n], word) != null) return true;
    }

    return false;
}

test "stick travel starts at the deadzone and ends at the rim" {
    try std.testing.expectEqual(@as(f32, 0), stick(0.1, 0, 0.12, 1).mag);
    try std.testing.expect(stick(0.14, 0, 0.12, 1).mag < 0.05);
    try std.testing.expectEqual(@as(f32, 1), stick(0.96, 0, 0.12, 1.8).mag);
    try std.testing.expectEqual(@as(f32, 1), stick(0, -1, 0.05, 1).mag);
    try std.testing.expect(stick(0.5, 0, 0.04, 1.8).mag < stick(0.5, 0, 0.04, 1).mag);
    try std.testing.expectEqual(stick(0.5, 0, 0.04, 1.8).raw, stick(0.5, 0, 0.04, 1).raw);
}

test "triggers are progressive over the whole pull" {
    var last: f32 = -1;
    var steps: u32 = 0;
    var v: f32 = 0;

    while (v <= 1.0) : (v += 1.0 / 255.0) {
        const out = trigger(v, 0.02);

        try std.testing.expect(out >= last);

        if (out > last) steps += 1;

        last = out;
    }

    try std.testing.expect(steps > 220);
    try std.testing.expectEqual(@as(f32, 1), last);
}

test "the fire gate does not chatter at the point" {
    var g: Gate = .{};

    try std.testing.expect(!g.update(0.2, 0.25));
    try std.testing.expect(g.update(0.27, 0.25));
    try std.testing.expect(g.update(0.22, 0.25));
    try std.testing.expect(!g.update(0.14, 0.25));
    try std.testing.expect(!g.update(0.22, 0.25));
}

test "hall pads are found by name" {
    for ([_][]const u8{ "GameSir T4 Kaleid", "GameSir Nova Lite", "GameSir-G8+ MFi", "GameSir G7 SE", "8BitDo Ultimate 2C Wireless Controller", "8BitDo Ultimate Wireless Bluetooth", "Microsoft X-Box 360 pad Flydigi VADER4 Flydigi", "Flydigi Apex 5", "ZhiXu GuliKit Controller", "Machenike G5 Pro Controller", "Turtle Beach Stealth Ultra Controller" }) |n| try std.testing.expect(isHall(n));

    for ([_][]const u8{ "Microsoft X-Box 360 pad", "Sony Interactive Entertainment DualSense Wireless Controller", "Xbox Wireless Controller", "8BitDo SN30 Pro", "8BitDo Pro 2", "GameSir T4w", "GameSir G4 Pro", "Flydigi Vader 2", "Nintendo Switch Pro Controller" }) |n| try std.testing.expect(!isHall(n));
}
