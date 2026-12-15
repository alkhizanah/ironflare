const std = @import("std");
const Vec3 = @import("shared").math.Vec3;

pub fn aimFromEye(shoulder: Vec3, forward: Vec3, distance_to_sight: f32) ?Vec3 {
    const target = shoulder.add(forward.scale(distance_to_sight));

    // The camera can see geometry behind the player.
    return if (target.dot(forward) > 0.1) target.normalize() else null;
}

pub const Profile = struct {
    back: f32 = 3.40,
    side: f32 = 0.43,
    rise: f32 = 0.48,
    pivot: f32 = -0.23,
    fov_extra: f32 = -20,

    pub fn moved(p: Profile, m: Motion) Profile {
        return .{
            .back = p.back + m.back,
            .side = p.side + m.side,
            .rise = p.rise + m.rise,
            .pivot = p.pivot,
            .fov_extra = p.fov_extra + m.fov,
        };
    }
};

pub var normal: Profile = .{};
pub const Motion = struct {
    back: f32 = 0,
    side: f32 = 0,
    rise: f32 = 0,
    fov: f32 = 0,

    pub const aim: Motion = .{ .back = -1.08, .side = 0.45, .rise = 0.04, .fov = -6 };
    pub const sprint: Motion = .{ .back = 0.22, .side = -0.035, .fov = 3 };
    pub const jump: Motion = .{ .back = 0.12, .rise = 0.045, .fov = 2 };
    pub const flight: Motion = .{ .back = -0.78, .side = -0.185, .rise = 0.43, .fov = 8 };

    pub fn step(m: *Motion, target: Motion, dt: f32) void {
        const k = 1 - @exp(-12 * dt);
        m.back += (target.back - m.back) * k;
        m.side += (target.side - m.side) * k;
        m.rise += (target.rise - m.rise) * k;
        m.fov += (target.fov - m.fov) * k;
    }
};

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

test "zero blend means no distance" {
    try std.testing.expectEqual(@as(f32, 0), distance(2, 0));
}

test "a new obstruction pulls in immediately and room returns at the same rate across refresh rates" {
    try std.testing.expectEqual(@as(f32, 0.25), recover(1, 0.25, 0));
    try std.testing.expectApproxEqAbs(recover(0.25, 1, 1.0 / 60.0), recover(recover(0.25, 1, 1.0 / 120.0), 1, 1.0 / 120.0), 1e-5);
}
