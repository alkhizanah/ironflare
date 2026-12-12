const std = @import("std");

pub const hold: f32 = 0.13;
pub const settle: f32 = 0.4;
pub const bolt_len: f32 = 0.35;
const cover_from: f32 = 0.7;
const cover_full: f32 = 0.92;
const tilt_time: f32 = 0.26;
const patience: f32 = 0.25;
const give_up: f32 = 0.6;

pub const Gun = struct {
    equipped: bool = false,
    blocked: bool = false,
    key: u16 = 0,
    wait: f32 = 0,
};

pub const Pull = struct {
    aim: bool = false,
    fire: bool = false,
};

const Stage = enum { off, held, queued };

pub const Trigger = struct {
    stage: Stage = .off,
    finger: i32 = 0,
    key: u16 = 0,
    t: f32 = 0,
    waited: f32 = 0,
    scoped: bool = false,

    pub fn press(s: *Trigger, gun: Gun, finger: i32) void {
        if (gun.blocked or s.stage != .off) return;

        s.* = .{ .stage = .held, .finger = finger, .key = gun.key, .t = -1 };
    }

    pub fn step(s: *Trigger, gun: Gun, holding: bool, dt: f32) Pull {
        if (s.stage == .off) return .{};

        if (!gun.equipped or gun.blocked or gun.key != s.key) return s.drop();

        if (s.stage == .held) {
            if (holding) {
                s.t = if (s.t < 0) 0 else s.t + dt;

                return .{ .aim = s.t >= hold };
            }

            if (gun.wait > patience) return s.drop();

            s.stage = .queued;
            s.scoped = s.t >= hold;
        } else s.waited += dt;

        if (s.waited > give_up) return s.drop();

        const aim = s.scoped;

        if (gun.wait > 0) return .{ .aim = aim };

        _ = s.drop();

        return .{ .aim = aim, .fire = true };
    }

    pub fn drop(s: *Trigger) Pull {
        s.* = .{};

        return .{};
    }
};

fn smooth(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);

    return k * k * (3 - 2 * k);
}

pub fn cover(ads: f32) f32 {
    return std.math.clamp((ads - cover_from) / (cover_full - cover_from), 0, 1);
}

pub fn cycling(since: f32) bool {
    return since < settle + bolt_len;
}

pub fn boltAt(since: f32) f32 {
    return std.math.clamp((since - settle) / bolt_len, 0, 1);
}

pub fn boltPhase(since: f32) ?f32 {
    if (since < settle or !cycling(since)) return null;

    return boltAt(since);
}

pub fn recoil(since: f32) f32 {
    const k = std.math.clamp(1 - since / settle, 0, 1);

    return k * k;
}

pub fn tilt(t: f32) f32 {
    return smooth(t / tilt_time) * smooth((1 - t) / tilt_time);
}

const frame: f32 = 1.0 / 60.0;
const ready: Gun = .{ .equipped = true, .key = 7 };

test "a quick tap fires from the hip without ever aiming" {
    var s: Trigger = .{};

    s.press(ready, 1);

    for (0..6) |_| try std.testing.expectEqual(Pull{}, s.step(ready, true, frame));

    try std.testing.expectEqual(Pull{ .fire = true }, s.step(ready, false, frame));
    try std.testing.expectEqual(Pull{}, s.step(ready, false, frame));
}

test "a press and release inside one frame still fires" {
    var s: Trigger = .{};

    s.press(ready, 1);

    try std.testing.expectEqual(Pull{ .fire = true }, s.step(ready, false, frame));
}

test "holding scopes after the threshold and release fires at once" {
    var s: Trigger = .{};
    var held: f32 = 0;

    s.press(ready, 1);
    _ = s.step(ready, true, frame);

    while (held < 1) {
        held += frame;

        const pull = s.step(ready, true, frame);

        try std.testing.expect(!pull.fire);

        if (held < hold - frame) try std.testing.expect(!pull.aim);
        if (held > hold + frame) try std.testing.expect(pull.aim);
    }

    try std.testing.expectEqual(Pull{ .aim = true, .fire = true }, s.step(ready, false, frame));
    try std.testing.expectEqual(Pull{}, s.step(ready, false, frame));
}

test "a tap just before the bolt is done fires when it is" {
    var s: Trigger = .{};
    var gun = ready;

    gun.wait = 0.2;
    s.press(gun, 1);

    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));
    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));

    gun.wait = 0;

    try std.testing.expectEqual(Pull{ .fire = true }, s.step(gun, false, frame));
}

test "a tap far ahead of the next shot is dropped" {
    var s: Trigger = .{};
    var gun = ready;

    gun.wait = 0.9;
    s.press(gun, 1);

    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));

    gun.wait = 0;

    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));
}

test "swapping or reloading cancels a held shot" {
    var s: Trigger = .{};
    var gun = ready;

    s.press(gun, 1);
    _ = s.step(gun, true, frame);
    gun.key = 8;

    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));

    gun = ready;
    s.press(gun, 1);
    _ = s.step(gun, true, frame);
    gun.blocked = true;

    try std.testing.expectEqual(Pull{}, s.step(gun, false, frame));
}

test "the scope covers the screen only near full aim" {
    try std.testing.expectEqual(@as(f32, 0), cover(0.5));
    try std.testing.expectEqual(@as(f32, 1), cover(1));
    try std.testing.expect(cover(0.8) > 0 and cover(0.8) < 1);
}

test "the bolt runs once the rifle has settled" {
    try std.testing.expectEqual(@as(?f32, null), boltPhase(0.2));
    try std.testing.expect(boltPhase(settle + bolt_len / 2) != null);
    try std.testing.expectEqual(@as(?f32, null), boltPhase(settle + bolt_len));
    try std.testing.expect(cycling(0.1) and !cycling(0.8));
    try std.testing.expectEqual(@as(f32, 0), recoil(settle));
}

test "the reload tilt eases out and back" {
    var last: f32 = 0;
    var i: u32 = 0;

    try std.testing.expectEqual(@as(f32, 0), tilt(0));
    try std.testing.expectEqual(@as(f32, 0), tilt(1));
    try std.testing.expectEqual(@as(f32, 1), tilt(0.5));

    while (i <= 100) : (i += 1) {
        const now = tilt(@as(f32, @floatFromInt(i)) / 100);

        try std.testing.expect(@abs(now - last) < 0.07);
        last = now;
    }
}
