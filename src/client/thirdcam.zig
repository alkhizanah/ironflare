const std = @import("std");
const Vec3 = @import("shared").math.Vec3;

pub fn aimFromEye(shoulder: Vec3, forward: Vec3, distance_to_sight: f32) ?Vec3 {
    const target = shoulder.add(forward.scale(distance_to_sight));

    // The camera can see geometry behind the player.
    return if (target.dot(forward) > 0.1) target.normalize() else null;
}

pub const Profile = struct {
    back: f32 = 2.90,
    side: f32 = 0.27,
    rise: f32 = 0.54,
    pivot: f32 = -0.23,
    width: f32 = 82,

    pub fn moved(p: Profile, m: Motion) Profile {
        return .{
            .back = p.back + m.back,
            .side = p.side + m.side,
            .rise = p.rise + m.rise,
            .pivot = p.pivot,
            .width = p.width,
        };
    }
};

pub var normal: Profile = .{};
pub const Motion = struct {
    back: f32 = 0,
    side: f32 = 0,
    rise: f32 = 0,
    fov: f32 = 0,
    wide: f32 = 0,

    pub const aim: Motion = .{ .back = -0.98, .side = 0.20, .rise = -0.04, .fov = -4 };
    pub const sprint: Motion = .{ .back = 0.10, .fov = 1.5 };
    pub const jump: Motion = .{ .back = 0.06 };
    pub const flight: Motion = .{ .back = -0.28, .side = -0.025, .rise = 0.37, .wide = 1 };

    pub fn step(m: *Motion, target: Motion, dt: f32) void {
        const k = 1 - @exp(-10 * dt);
        m.back += (target.back - m.back) * k;
        m.side += (target.side - m.side) * k;
        m.rise += (target.rise - m.rise) * k;
        m.fov += (target.fov - m.fov) * k;
        m.wide += (target.wide - m.wide) * k;
    }
};

pub const Drift = struct {
    height: ?f32 = null,
    lag: f32 = 0,

    pub fn step(d: *Drift, height: f32, dt: f32) void {
        const last = d.height orelse height;
        const moved = height - last;

        d.height = height;

        if (@abs(moved) > drift_snap) {
            d.lag = 0;

            return;
        }

        d.lag = std.math.clamp((d.lag + moved) * @exp(-drift_rate * dt), -drift_limit, drift_limit);
    }
};

pub const drift_rate: f32 = 15;
pub const drift_limit: f32 = 0.34;
pub const drift_snap: f32 = 1.5;
pub const frame_from: f32 = 0.60;
pub const frame_full: f32 = 1.40;
pub const flight_narrow: f32 = 12;
pub const phone_aspect: f32 = 2.1;
pub const square_extra: f32 = 9;

pub fn framed(d: f32) f32 {
    return eased((d - frame_from) / (frame_full - frame_from));
}

pub fn widthFor(tall: f32, aspect: f32) f32 {
    const square = std.math.clamp((phone_aspect - aspect) / (phone_aspect - 16.0 / 9.0), 0, 1);
    const across = std.math.radiansToDegrees(2 * std.math.atan(@tan(std.math.degreesToRadians(tall * 0.5)) * aspect));

    return across - square * square_extra;
}

pub fn fovy(width: f32, setting: f32, aspect: f32, wide: f32) f32 {
    const square = std.math.clamp((phone_aspect - aspect) / (phone_aspect - 16.0 / 9.0), 0, 1);
    const across = std.math.clamp(width + square * square_extra + (setting - 80) * 0.6, 60, 108);
    const half = std.math.degreesToRadians(across * 0.5);
    const tall = std.math.clamp(std.math.radiansToDegrees(2 * std.math.atan(@tan(half) / @max(aspect, 0.5))), 36, 68);

    return tall + (setting - flight_narrow - tall) * wide;
}

pub const margin: f32 = 0.25;
pub const fold_start: f32 = 0.3;
pub const fold_end: f32 = 0.6;
pub const shown_from: f32 = 0.60;
pub const blend_s: f32 = 0.18;

pub fn eased(k: f32) f32 {
    const c = std.math.clamp(k, 0, 1);

    return c * c * (3 - 2 * c);
}

pub fn pulled(hit: ?f32, want: f32) f32 {
    const t = hit orelse return want;

    return std.math.clamp(t - margin, 0, want);
}

pub fn folded(allowed: f32) f32 {
    return eased((allowed - fold_start) / (fold_end - fold_start));
}

pub fn distance(allowed: f32, k: f32) f32 {
    return allowed * eased(k) * folded(allowed);
}

pub fn recover(old: f32, allowed: f32, dt: f32) f32 {
    return if (allowed <= old) allowed else old + (allowed - old) * (1 - @exp(-14 * dt));
}

pub fn visible(d: f32) bool {
    return d > shown_from;
}

pub fn blend(k: f32, on: bool, dt: f32) f32 {
    const step = dt / blend_s;

    return if (on) @min(1, k + step) else @max(0, k - step);
}

test "open ground keeps the full distance" {
    try std.testing.expectApproxEqAbs(@as(f32, 2), distance(pulled(null, 2), 1), 1e-4);
    try std.testing.expectApproxEqAbs(@as(f32, 2), distance(pulled(5, 2), 1), 1e-4);
}

test "a wall pulls the camera in by the margin" {
    const hit: f32 = 1.5;

    try std.testing.expectApproxEqAbs(hit - margin, distance(pulled(hit, 2), 1), 1e-4);
}

test "a wall right behind falls back to first person" {
    try std.testing.expectEqual(@as(f32, 0), distance(pulled(0.4, 2), 1));
    try std.testing.expectEqual(@as(f32, 0), distance(pulled(0.0, 2), 1));
    try std.testing.expect(!visible(distance(pulled(0.7, 2), 1)));
}

test "fold is smooth between thresholds" {
    const a = distance(0.55, 1);
    const b = distance(0.8, 1);

    try std.testing.expect(a > 0 and a < 0.55);
    try std.testing.expect(b > a);
}

test "blend reaches both ends in the transition time" {
    var k: f32 = 0;
    var t: f32 = 0;

    while (t < blend_s + 0.01) : (t += 0.01) k = blend(k, true, 0.01);

    try std.testing.expectEqual(@as(f32, 1), k);

    t = 0;

    while (t < blend_s + 0.01) : (t += 0.01) k = blend(k, false, 0.01);

    try std.testing.expectEqual(@as(f32, 0), k);
}

test "phones share one horizontal view and 16:9 opens up" {
    const Case = struct { aspect: f32, across: f32 };

    for ([_]Case{ .{ .aspect = 20.0 / 9.0, .across = 82 }, .{ .aspect = 2.17, .across = 82 }, .{ .aspect = 16.0 / 9.0, .across = 91 } }) |c| {
        const half = std.math.degreesToRadians(fovy(82, 80, c.aspect, 0) * 0.5);

        try std.testing.expectApproxEqAbs(c.across, std.math.radiansToDegrees(2 * std.math.atan(@tan(half) * c.aspect)), 0.01);
    }

    try std.testing.expect(fovy(82, 100, 2, 0) > fovy(82, 80, 2, 0));
    try std.testing.expectApproxEqAbs(@as(f32, 68), fovy(82, 80, 2, 1), 1e-4);
}

test "framing is off before the character shows and full from there on" {
    try std.testing.expectEqual(@as(f32, 0), framed(shown_from));
    try std.testing.expectEqual(@as(f32, 1), framed(frame_full));
    try std.testing.expect(framed(1) > 0 and framed(1) < 1);
}

test "the camera trails a jump, settles at rest and ignores a teleport" {
    for ([_]f32{ 30, 60, 120 }) |hz| {
        const dt = 1 / hz;
        var d: Drift = .{};
        var y: f32 = 0;
        var t: f32 = 0;

        while (t < 0.2) : (t += dt) {
            y += 8 * dt;
            d.step(y, dt);
        }

        try std.testing.expect(d.lag > 0.25 and d.lag <= drift_limit);

        t = 0;

        while (t < 0.5) : (t += dt) d.step(y, dt);

        try std.testing.expect(@abs(d.lag) < 0.002);

        d.step(y + 20, dt);
        try std.testing.expectEqual(@as(f32, 0), d.lag);
    }
}

test "zero blend means no distance" {
    try std.testing.expectEqual(@as(f32, 0), distance(2, 0));
}

test "a new obstruction pulls in immediately and room returns at the same rate across refresh rates" {
    try std.testing.expectEqual(@as(f32, 0.25), recover(1, 0.25, 0));
    try std.testing.expectApproxEqAbs(recover(0.25, 1, 1.0 / 60.0), recover(recover(0.25, 1, 1.0 / 120.0), 1, 1.0 / 120.0), 1e-5);
}
