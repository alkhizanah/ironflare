const std = @import("std");

const tau = std.math.tau;

pub const snap_time: f32 = 0.14;
pub const snap_pull: f32 = 0.75;
pub const hold_zone: f32 = 1.8;

pub const Target = struct {
    index: usize,
    angle: f32,
    cone: f32,
    yaw: f32,
    pitch: f32,
};

pub const State = struct {
    target: ?usize = null,
    last_yaw: f32 = 0,
    last_pitch: f32 = 0,
    snap: f32 = 0,
};

pub const Input = struct {
    dt: f32,
    yaw: f32,
    pitch: f32,
    look: f32 = 0,
    look_yaw: f32 = 0,
    look_pitch: f32 = 0,
    move: f32 = 0,
    aim_started: bool = false,
    strength: f32 = 1,
    follow: f32 = 0,
    slow_scale: f32 = 1,
};

pub const Out = struct {
    yaw: f32 = 0,
    pitch: f32 = 0,
    slow: f32 = 1,
};

pub fn wrap(a: f32) f32 {
    return a - tau * @round(a / tau);
}

pub fn pick(state: State, targets: []const Target) ?Target {
    var best: ?Target = null;

    for (targets) |t| {
        if (state.target) |held| {
            if (t.index == held and t.angle < t.cone * hold_zone) return t;
        }

        if (best == null or t.angle < best.?.angle) best = t;
    }

    return best;
}

pub fn step(s: *State, targets: []const Target, in: Input) Out {
    const t = pick(s.*, targets) orelse {
        s.* = .{};

        return .{};
    };
    const same = if (s.target) |held| held == t.index else false;
    const strength = std.math.clamp(in.strength, 0, 1);
    const dy = wrap(t.yaw - in.yaw);
    const dp = t.pitch - in.pitch;
    const away = in.look > 0.3 and dy * in.look_yaw + dp * in.look_pitch < 0;
    var out: Out = .{};

    if (!same) s.snap = 0;

    if (in.aim_started) s.snap = snap_time;

    if (away) s.snap = 0;

    if (s.snap > 0) {
        const k = @min(1, in.dt * 16) * snap_pull * strength;

        s.snap -= in.dt;
        out.yaw += dy * k;
        out.pitch += dp * k;
    }

    if (same and !away and (in.look > 0.05 or in.move > 0.1) and t.angle < t.cone * hold_zone) {
        out.yaw += wrap(t.yaw - s.last_yaw) * in.follow * strength;
        out.pitch += (t.pitch - s.last_pitch) * in.follow * strength;
    }

    s.target = t.index;
    s.last_yaw = t.yaw;
    s.last_pitch = t.pitch;

    if (away) return out;

    const raw: f32 = if (t.angle < t.cone) 0.5 else 0.75;

    out.slow = 1 - (1 - raw) * in.slow_scale * strength;

    return out;
}

const testing = std.testing;

const cone: f32 = 0.06;

const crossing = struct {
    const frames = 60;
    const dt: f32 = 1.0 / 60.0;

    fn foe(i: usize, frame: usize) Target {
        const t: f32 = @as(f32, @floatFromInt(frame)) * dt;
        const yaw: f32 = if (i == 0) 0.01 + 0.02 * t else 0.12 - 0.3 * t;

        return .{ .index = i, .angle = @abs(yaw), .cone = cone, .yaw = yaw, .pitch = 0 };
    }

    fn eligible(frame: usize, buf: *[2]Target) []const Target {
        var n: usize = 0;

        for (0..2) |i| {
            const f = foe(i, frame);

            if (f.angle > f.cone * 2.6) continue;

            buf[n] = f;
            n += 1;
        }

        return buf[0..n];
    }
};

const closest = struct {
    fn pick(targets: []const Target) ?Target {
        var best: ?Target = null;

        for (targets) |t| {
            if (best == null or t.angle < best.?.angle) best = t;
        }

        return best;
    }
};

test "a second enemy crossing the crosshair does not steal the held target" {
    var s: State = .{};
    var buf: [2]Target = undefined;
    var old_switches: usize = 0;
    var new_switches: usize = 0;
    var old_last: ?usize = null;

    for (0..crossing.frames) |frame| {
        const list = crossing.eligible(frame, &buf);
        const old = closest.pick(list);

        if (old) |o| {
            if (old_last != null and old_last.? != o.index) old_switches += 1;

            old_last = o.index;
        }

        const before = s.target;

        _ = step(&s, list, .{ .dt = crossing.dt, .yaw = 0, .pitch = 0, .look = 0.5, .follow = 0.45 });

        if (before != null and s.target != null and before.? != s.target.?) new_switches += 1;
    }

    std.debug.print("\n[aimhold] crossing: closest-pick switches {d}, held-pick switches {d}\n", .{ old_switches, new_switches });

    try testing.expect(old_switches >= 2);
    try testing.expectEqual(@as(usize, 0), new_switches);
    try testing.expectEqual(@as(?usize, 0), s.target);
}

test "switching target cancels a snap in progress" {
    var s: State = .{};
    const a: Target = .{ .index = 0, .angle = 0.1, .cone = cone, .yaw = 0.1, .pitch = 0 };
    const b: Target = .{ .index = 1, .angle = 0.05, .cone = cone, .yaw = -0.05, .pitch = 0 };

    _ = step(&s, &.{a}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .aim_started = true });

    try testing.expect(s.snap > 0);

    const out = step(&s, &.{b}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0 });

    try testing.expectEqual(@as(f32, 0), s.snap);
    try testing.expectEqual(@as(f32, 0), out.yaw);
    try testing.expectEqual(@as(?usize, 1), s.target);
}

test "losing every target clears the snap and the hold" {
    var s: State = .{};
    const a: Target = .{ .index = 0, .angle = 0.1, .cone = cone, .yaw = 0.1, .pitch = 0 };

    _ = step(&s, &.{a}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .aim_started = true });

    const out = step(&s, &.{}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0 });

    try testing.expectEqual(State{}, s);
    try testing.expectEqual(@as(f32, 1), out.slow);
}

test "the strength setting scales snap, tracking and slowdown together" {
    const a: Target = .{ .index = 0, .angle = 0.02, .cone = cone, .yaw = 0.02, .pitch = 0 };
    const moved: Target = .{ .index = 0, .angle = 0.03, .cone = cone, .yaw = 0.03, .pitch = 0 };
    var pulls: [3]f32 = undefined;
    var slows: [3]f32 = undefined;

    for ([_]f32{ 0, 0.5, 1 }, 0..) |strength, i| {
        var s: State = .{};

        _ = step(&s, &.{a}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .aim_started = true, .strength = strength, .follow = 0.45 });

        const out = step(&s, &.{moved}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .look = 0.5, .strength = strength, .follow = 0.45 });

        pulls[i] = out.yaw;
        slows[i] = out.slow;
    }

    std.debug.print("\n[aimhold] second-frame pull at strength 0/0.5/1: {d:.5} {d:.5} {d:.5} rad, slow {d:.3} {d:.3} {d:.3}\n", .{ pulls[0], pulls[1], pulls[2], slows[0], slows[1], slows[2] });

    try testing.expectEqual(@as(f32, 0), pulls[0]);
    try testing.expectApproxEqAbs(pulls[2] / 2, pulls[1], 1e-6);
    try testing.expectEqual(@as(f32, 1), slows[0]);
    try testing.expectApproxEqAbs(@as(f32, 0.75), slows[1], 1e-6);
    try testing.expectApproxEqAbs(@as(f32, 0.5), slows[2], 1e-6);
}

test "pushing the stick away from the target drops slowdown, snap and tracking" {
    var s: State = .{};
    const a: Target = .{ .index = 0, .angle = 0.02, .cone = cone, .yaw = 0.02, .pitch = 0 };
    const moved: Target = .{ .index = 0, .angle = 0.03, .cone = cone, .yaw = 0.03, .pitch = 0 };

    _ = step(&s, &.{a}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .aim_started = true, .follow = 0.45 });

    const away = step(&s, &.{moved}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .look = 0.8, .look_yaw = -1, .follow = 0.45 });

    try testing.expectEqual(@as(f32, 1), away.slow);
    try testing.expectEqual(@as(f32, 0), away.yaw);
    try testing.expectEqual(@as(f32, 0), s.snap);

    const toward = step(&s, &.{a}, .{ .dt = 1.0 / 60.0, .yaw = 0, .pitch = 0, .look = 0.8, .look_yaw = 1, .follow = 0.45 });

    try testing.expect(toward.slow < 1);
}
