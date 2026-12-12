const std = @import("std");

pub const resume_dt_cap: f32 = 1.0 / 30.0;

pub const away_dt: f32 = 0.75;

pub const Screens = struct {
    online: bool = false,
    benching: bool = false,
    playing: bool = true,
    menu_open: bool = false,
    loadout_open: bool = false,
    confirm_open: bool = false,
    unfocused: bool = false,
};

pub const Gate = struct {
    was: bool = false,

    pub fn step(gate: *Gate, now: bool) bool {
        const resumed = gate.was and !now;

        gate.was = now;

        return resumed;
    }
};

pub fn frozen(s: Screens) bool {
    if (s.online or s.benching) return false;

    return !s.playing or s.menu_open or s.loadout_open or s.confirm_open or s.unfocused;
}

pub fn wasAway(raw_dt: f32) bool {
    return raw_dt > away_dt;
}

pub fn dtAfter(dt: f32, resumed: bool) f32 {
    const safe = if (std.math.isFinite(dt) and dt > 0) dt else 0;

    return if (resumed) @min(safe, resume_dt_cap) else safe;
}

test "online never freezes" {
    try std.testing.expect(!frozen(.{ .online = true, .playing = false, .menu_open = true }));
}

test "offline freezes on every pause screen" {
    try std.testing.expect(!frozen(.{}));
    try std.testing.expect(frozen(.{ .playing = false }));
    try std.testing.expect(frozen(.{ .menu_open = true }));
    try std.testing.expect(frozen(.{ .loadout_open = true }));
    try std.testing.expect(frozen(.{ .confirm_open = true }));
    try std.testing.expect(frozen(.{ .unfocused = true }));
    try std.testing.expect(!frozen(.{ .benching = true, .playing = false }));
}

test "long gap counts as away" {
    try std.testing.expect(wasAway(2.0));
    try std.testing.expect(!wasAway(0.05));
}

test "resume clamps dt" {
    try std.testing.expectEqual(resume_dt_cap, dtAfter(5.0, true));
    try std.testing.expectEqual(@as(f32, 0.016), dtAfter(0.016, true));
    try std.testing.expectEqual(@as(f32, 0.5), dtAfter(0.5, false));
    try std.testing.expectEqual(@as(f32, 0), dtAfter(-1, true));
}

test "gate reports resume once" {
    var gate: Gate = .{};

    try std.testing.expect(!gate.step(true));
    try std.testing.expect(!gate.step(true));
    try std.testing.expect(gate.step(false));
    try std.testing.expect(!gate.step(false));
}
