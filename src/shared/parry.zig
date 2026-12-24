const std = @import("std");
const math = @import("math.zig");
const weapons = @import("weapons.zig");

const Vec3 = math.Vec3;

pub const Kind = enum(u8) { bullet, grenade, rocket, melee };

pub const Skill = enum { easy, normal, hard };

pub const swing_s: f32 = 0.35;
pub const window_s: f32 = 0.2;
pub const touch_window_s: f32 = 0.27;
pub const miss_rest_s: f32 = 0.45;
pub const hand_s: f32 = 0.4;
pub const hold_s: f32 = 0.05;

pub const grenade_reach: f32 = 2.6;
pub const rocket_reach: f32 = 3.2;
pub const point_blank: f32 = 1;
pub const front: f32 = 0.25;
pub const grenade_lift: f32 = 3.5;
pub const grenade_total_s: f32 = 6;
pub const rocket_total_s: f32 = 9;
pub const last_moment_s: f32 = 0.3;

const long_ago: f32 = 100;
const ricochet_share: f32 = 0.6;
const ricochet_most: f32 = 45;

pub fn restAfter(kind: Kind) f32 {
    return switch (kind) {
        .bullet => 0.45,
        .grenade => 0.12,
        .rocket => 0.15,
        .melee => 0.3,
    };
}

pub const Swat = struct {
    age: f32 = long_ago,
    window: f32 = window_s,
    rest: f32 = 0,
    caught: ?Kind = null,
    since: f32 = long_ago,
    shot: u64 = 0,

    pub fn press(s: *Swat, touch: bool) bool {
        if (s.rest > 0) return false;

        s.* = .{ .age = 0, .window = if (touch) touch_window_s else window_s, .rest = swing_s + miss_rest_s };

        return true;
    }

    pub fn step(s: *Swat, dt: f32) void {
        s.age = @min(long_ago, s.age + dt);
        s.since = @min(long_ago, s.since + dt);
        s.rest = @max(0, s.rest - dt);
    }

    pub fn swinging(s: Swat) bool {
        return s.age < swing_s;
    }

    pub fn open(s: Swat) bool {
        return s.caught == null and s.age <= s.window;
    }

    pub fn openFor(s: Swat, kind: Kind) bool {
        if (s.age > s.window) return false;

        return s.caught == null or (s.caught == .bullet and kind != .bullet);
    }

    pub fn take(s: *Swat, kind: Kind) bool {
        if (!s.openFor(kind)) return false;

        s.caught = kind;
        s.since = 0;
        s.rest = restAfter(kind);

        return true;
    }

    pub fn takeShot(s: *Swat, shot: u64) bool {
        if (s.caught == .bullet and s.shot == shot) return true;

        if (!s.take(.bullet)) return false;

        s.shot = shot;

        return true;
    }
};

fn flat(v: Vec3) Vec3 {
    return (Vec3{ .x = v.x, .z = v.z }).normalize();
}

fn closest(point: Vec3, from: Vec3, travel: Vec3) Vec3 {
    const len = travel.dot(travel);

    if (len < 1e-9) return from;

    return from.add(travel.scale(math.clamp01(point.sub(from).dot(travel) / len)));
}

pub fn reach(kind: Kind) f32 {
    return if (kind == .rocket) rocket_reach else grenade_reach;
}

pub fn reachable(kind: Kind, body: Vec3, look: Vec3, from: Vec3, travel: Vec3) bool {
    if (kind == .rocket and travel.dot(body.sub(from)) <= 0) return false;

    const to = closest(body, from, travel).sub(body);

    if (to.length() > reach(kind)) return false;

    if (to.flatLength() < point_blank) return true;

    return flat(to).dot(flat(look)) >= front;
}

pub fn faces(look: Vec3, travel: Vec3) bool {
    return flat(travel).neg().dot(flat(look)) >= front;
}

pub fn free(own: bool, leg: f32) bool {
    return !own or leg >= hand_s;
}

pub fn total(kind: Kind) f32 {
    return if (kind == .rocket) rocket_total_s else grenade_total_s;
}

pub fn returnable(kind: Kind, lived: f32) bool {
    return total(kind) - lived > last_moment_s;
}

pub fn topUp(kind: Kind, rally: u8) f32 {
    if (kind != .grenade) return 0;

    return 0.6 * std.math.pow(f32, 0.85, @floatFromInt(rally -| 1));
}

pub fn speed(kind: Kind, rally: u8) f32 {
    const n: f32 = @floatFromInt(rally -| 1);

    return switch (kind) {
        .grenade => weapons.grenade.speed * @min(1.9, 1.15 + 0.08 * n),
        else => rocket_speed * @min(1.5, 1.08 + 0.06 * n),
    };
}

const rocket_speed = weapons.specs[weapons.indexOf("Bazooka")].speed;

pub const Back = struct { rally: u8, speed: f32, life: f32 };

pub fn back(kind: Kind, life: f32, lived: f32, rally: u8) Back {
    const count = rally +| 1;

    return .{
        .rally = count,
        .speed = speed(kind, count),
        .life = @min(life + topUp(kind, count), total(kind) - lived),
    };
}

pub fn ringPitch(rally: u8) f32 {
    const steps: f32 = @floatFromInt(@min(rally -| 1, 8));

    return std.math.pow(f32, 2, steps * 1.5 / 12);
}

pub fn ricochets(look: Vec3, eye: Vec3, shooter: Vec3) bool {
    const to = shooter.sub(eye);
    const along = to.dot(look);

    if (along <= 0) return false;

    return to.sub(look.scale(along)).length() < 0.9 + along * 0.02;
}

pub fn ricochetDamage(amount: f32) f32 {
    return @min(ricochet_most, amount * ricochet_share);
}

pub fn lob(from: Vec3, to: Vec3, pace: f32, gravity: f32) Vec3 {
    const way = to.sub(from);
    const x = way.flatLength();
    const ahead = flat(way);

    if (x < 0.1) return way.normalize().scale(pace);

    const v2 = pace * pace;
    const under = v2 * v2 - gravity * (gravity * x * x + 2 * way.y * v2);
    const angle = if (under > 0) std.math.atan2(v2 - @sqrt(under), gravity * x) else std.math.pi / 4.0;

    return ahead.scale(@cos(angle) * pace).add(.{ .y = @sin(angle) * pace });
}

pub const sight_reach: f32 = 60;
pub const wind_s: f32 = 0.07;
pub const lead_s: f32 = 0.12;
pub const hold_cap_ms: f32 = 200;
pub const look_back_ms: f32 = 250;
pub const early_ms: f32 = 70;
pub const loose_ms: f32 = 17;
pub const loose_reach: f32 = 0.5;
const loose_rest_s: f32 = 0.05;

pub fn thrown(kind: Kind, rally: u8, from: Vec3, eye: Vec3, look: Vec3, sight: ?f32) Vec3 {
    const spot = eye.add(look.scale(if (sight) |t| @max(4, t) else sight_reach));
    const lift: Vec3 = .{ .y = if (kind == .grenade) grenade_lift else 0 };

    return spot.sub(from).normalize().scale(speed(kind, rally)).add(lift);
}

pub fn holdMs(lag_ms: f32) f32 {
    return if (lag_ms <= 0) 0 else @min(hold_cap_ms, lag_ms + loose_ms);
}

pub const Timed = struct {
    swat: Swat = .{},
    at: u32 = 0,
    pressed: ?u32 = null,

    fn sync(t: *Timed, at: u32) void {
        if (at <= t.at) return;

        t.swat.step(@as(f32, @floatFromInt(at - t.at)) / 1000);
        t.at = at;
    }

    pub fn press(t: *Timed, touch: bool, at: u32) bool {
        t.sync(at);

        if (t.swat.rest > loose_rest_s) return false;

        t.swat.rest = 0;

        if (!t.swat.press(touch)) return false;

        t.at = at;
        t.pressed = at;

        return true;
    }

    fn ageAt(t: Timed, at: u32) ?f32 {
        const from: f32 = @floatFromInt(t.pressed orelse return null);
        const since = @as(f32, @floatFromInt(at)) - from;

        if (since < -loose_ms) return null;

        return @max(0, since - loose_ms) / 1000;
    }

    pub fn take(t: *Timed, kind: Kind, at: u32) bool {
        const age = t.ageAt(at) orelse return false;

        t.sync(at);

        const kept = t.swat.age;

        defer t.swat.age = kept;

        t.swat.age = age;

        return t.swat.take(kind);
    }

    pub fn takeShot(t: *Timed, shot: u64, at: u32) bool {
        const age = t.ageAt(at) orelse return false;

        t.sync(at);

        const kept = t.swat.age;

        defer t.swat.age = kept;

        t.swat.age = age;

        return t.swat.takeShot(shot);
    }
};

pub fn botChance(kind: Kind, skill: Skill, rally: u8) f32 {
    const base: f32 = switch (kind) {
        .grenade => switch (skill) {
            .easy => 0.12,
            .normal => 0.28,
            .hard => 0.45,
        },
        .rocket => switch (skill) {
            .easy => 0,
            .normal => 0.06,
            .hard => 0.14,
        },
        .bullet, .melee => 0,
    };

    if (rally == 0 or base == 0) return base;

    return @max(base * 0.5, base + 0.35 - 0.06 * @as(f32, @floatFromInt(rally)));
}

pub fn botMiss(skill: Skill) f32 {
    return switch (skill) {
        .easy => 2.6,
        .normal => 1.6,
        .hard => 0.9,
    };
}

const expect = std.testing.expect;
const ahead_look: Vec3 = .{ .z = 1 };

test "a press opens a short window, a miss costs a rest and holding the button does nothing" {
    var s: Swat = .{};

    try expect(!s.open());
    try expect(s.press(false));
    try expect(s.open());

    s.step(window_s - 0.01);
    try expect(s.open());
    s.step(0.02);
    try expect(!s.open());
    try expect(!s.take(.grenade));

    var opened: f32 = 0;
    var clock: f32 = 0;

    s = .{};

    while (clock < 10) : (clock += 0.01) {
        s.step(0.01);
        _ = s.press(false);

        if (s.open()) opened += 0.01;
    }

    try expect(opened / clock < 0.3);
}

test "touch gets a slightly longer window" {
    var s: Swat = .{};

    _ = s.press(true);
    s.step(window_s + 0.03);
    try expect(s.open());
    s.step(touch_window_s);
    try expect(!s.open());
}

test "all pellets of one shot are one parry and the next shot needs new timing" {
    var s: Swat = .{};

    _ = s.press(false);

    for (0..8) |_| try expect(s.takeShot(41));

    try expect(!s.takeShot(42));
    try expect(!s.press(false));
}

test "a stray bullet does not use up the parry meant for the grenade behind it" {
    var s: Swat = .{};

    _ = s.press(false);

    try expect(s.takeShot(1));
    try expect(!s.takeShot(2));
    try expect(s.take(.grenade));
    try expect(!s.take(.grenade));
    try expect(!s.takeShot(3));
}

test "one press blocks one bullet of a burst and mashing blocks less than a third" {
    for ([_]f32{ 0.06, 0.09, 0.12 }) |interval| {
        var s: Swat = .{};
        var blocked: usize = 0;

        _ = s.press(true);

        for (0..12) |shot| {
            if (s.takeShot(shot + 1)) blocked += 1;

            s.step(interval);
        }

        try std.testing.expectEqual(@as(usize, 1), blocked);

        blocked = 0;
        s = .{};

        for (0..200) |shot| {
            _ = s.press(true);

            if (s.takeShot(shot + 1)) blocked += 1;

            s.step(interval);
        }

        try expect(blocked * 3 < 200);
    }
}

test "the parry reaches what is in front, not behind, and never a rocket that is leaving" {
    const body: Vec3 = .{ .y = 1 };

    try expect(reachable(.grenade, body, ahead_look, .{ .y = 0.1, .z = 2 }, .{}));
    try expect(!reachable(.grenade, body, ahead_look, .{ .y = 1, .z = -2 }, .{}));
    try expect(!reachable(.grenade, body, ahead_look, .{ .y = 1, .z = 3 }, .{}));
    try expect(reachable(.rocket, body, ahead_look, .{ .y = 1, .z = 5 }, .{ .z = -6 }));
    try expect(!reachable(.rocket, body, ahead_look, .{ .y = 1, .z = 1 }, .{ .z = 6 }));
    try expect(faces(ahead_look, .{ .z = -1 }));
    try expect(!faces(ahead_look, .{ .z = 1 }));
}

test "a grenade cannot be parried by its thrower before it has left the hand" {
    try expect(!free(true, 0));
    try expect(!free(true, hand_s - 0.01));
    try expect(free(true, hand_s));
    try expect(free(false, 0));
}

test "a returned ball is faster and higher pitched every time" {
    var life: f32 = 2.1;
    var last = weapons.grenade.speed;
    var pitch: f32 = 0;
    var rally: u8 = 0;

    for (0..6) |_| {
        const b = back(.grenade, life, 0, rally);

        try expect(b.speed > last);
        try expect(ringPitch(b.rally) > pitch);

        last = b.speed;
        pitch = ringPitch(b.rally);
        rally = b.rally;
        life = b.life - 0.5;
    }

    try expect(speed(.rocket, 1) > rocket_speed);
}

test "the fuse grows by less each time and total life stays under the cap" {
    var life: f32 = 2.1;
    var lived: f32 = 0;
    var rally: u8 = 0;

    while (returnable(.grenade, lived)) {
        const b = back(.grenade, life, lived, rally);

        try expect(b.life <= life + 0.6 + 0.001);
        try expect(lived + b.life <= grenade_total_s + 0.001);

        rally = b.rally;
        life = b.life;

        const flight = @min(life, 0.02);

        life -= flight;
        lived += flight;
    }

    try expect(topUp(.grenade, 5) < topUp(.grenade, 1));
}

test "a rally always ends whatever the timing" {
    var prng = std.Random.DefaultPrng.init(7);
    const random = prng.random();

    for (0..500) |_| {
        for ([_]Kind{ .grenade, .rocket }) |kind| {
            var life: f32 = if (kind == .grenade) 2.1 else 6;
            var lived: f32 = 0;
            var rally: u8 = 0;
            var turns: usize = 0;

            while (life > 0) : (turns += 1) {
                const flight = 0.05 + random.float(f32) * 0.8;

                life -= flight;
                lived += flight;

                if (life <= 0 or !returnable(kind, lived)) break;

                const b = back(kind, life, lived, rally);

                rally = b.rally;
                life = b.life;
                try expect(turns < 200);
            }

            try expect(lived <= total(kind) + 0.9);
        }
    }
}

test "client and server steps agree on the same press" {
    for ([_]f32{ 0.02, 0.1, 0.17, 0.24, 0.4 }) |arrives| {
        var verdicts: [4]bool = undefined;

        for ([_]f32{ 30, 60, 90, 144 }, &verdicts) |hz, *out| {
            var s: Swat = .{};

            _ = s.press(false);

            const steps: usize = @intFromFloat(@round(arrives * hz));

            for (0..steps) |_| s.step(1 / hz);

            out.* = s.take(.grenade);
        }

        for (verdicts) |v| try std.testing.expectEqual(arrives < window_s, v);
    }
}

test "a ricochet needs the look on the shooter and is capped" {
    const eye: Vec3 = .{ .y = 1.5 };

    try expect(ricochets(ahead_look, eye, .{ .y = 1, .z = 20 }));
    try expect(!ricochets(ahead_look, eye, .{ .x = 5, .y = 1, .z = 20 }));
    try expect(!ricochets(ahead_look, eye, .{ .y = 1, .z = -20 }));
    try expect(ricochetDamage(400) <= ricochet_most);
}

test "a timed press blocks what falls inside its window whatever order the packets arrive in" {
    var t: Timed = .{};

    try expect(!t.takeShot(1, 5000));
    try expect(t.press(false, 5000));
    try expect(!t.takeShot(2, 4900));
    try expect(!t.takeShot(3, 5000 + 260));
    try expect(t.takeShot(4, 5100));
    try expect(!t.takeShot(5, 5120));
    try expect(t.take(.grenade, 5180));
    try expect(!t.press(false, 5200));
    try expect(t.press(false, 5400));
}

test "mashing the timed press opens it no more often than the game does" {
    var t: Timed = .{};
    var opened: u32 = 0;
    var at: u32 = 1000;

    while (at < 11000) : (at += 10) {
        if (t.press(false, at)) opened += 1;
    }

    try expect(opened <= 14);
}

test "the hold for a lagged player is capped" {
    try expect(holdMs(0) == 0);
    try expect(holdMs(40) > 40 and holdMs(40) < 80);
    try expect(holdMs(900) == hold_cap_ms);
}

test "a lob lands on its target" {
    const from: Vec3 = .{ .y = 1.5 };
    const to: Vec3 = .{ .x = 6, .y = 1, .z = 8 };
    const g: f32 = 18;
    var p = from;
    var v = lob(from, to, 20, g);
    var best: f32 = 1e9;

    for (0..2000) |_| {
        v.y -= g * 0.001;
        p = p.add(v.scale(0.001));
        best = @min(best, p.distance(to));
    }

    try expect(best < 0.2);
}

test "bots parry rarely, better players more, and tire in a long rally" {
    try expect(botChance(.grenade, .easy, 0) < botChance(.grenade, .normal, 0));
    try expect(botChance(.grenade, .normal, 0) < botChance(.grenade, .hard, 0));
    try expect(botChance(.rocket, .hard, 0) < botChance(.grenade, .normal, 0));
    try expect(botChance(.grenade, .hard, 9) < botChance(.grenade, .hard, 1));
    try expect(botChance(.bullet, .hard, 0) == 0);
}
