const std = @import("std");
const rl = @import("raylib");

const Quat = rl.Quaternion;
const V3 = [3]f32;

pub const most = 64;

pub const Local = struct {
    turns: [most]Quat,
    hip: rl.Vector3,
};

const Track = struct {
    off: V3 = @splat(0),
    rate: V3 = @splat(0),

    fn at(t: Track, k: f32, time: f32) V3 {
        const fade = @exp(-k * time);
        var out: V3 = undefined;

        for (&out, t.off, t.rate) |*o, x, v| o.* = (x + (v + k * x) * time) * fade;

        return out;
    }
};

pub const State = struct {
    joints: [most]Track = @splat(.{}),
    hip: Track = .{},
    speed: [most]f32 = @splat(1),
    slowest: f32 = 1,
    shown: [2]Local = undefined,
    known: u8 = 0,
    gap: f32 = 1.0 / 60.0,
    k: f32 = 0,
    time: f32 = 0,
    on: bool = false,

    pub fn reset(s: *State) void {
        s.known = 0;
        s.on = false;
    }

    pub fn capture(s: *State, goal: *const Local, count: usize, half: f32, share: *const [most]f32, least: f32) void {
        if (s.known == 0) return;

        const last = &s.shown[0];
        const before = &s.shown[if (s.known > 1) 1 else 0];
        const per = 1 / @max(s.gap, 1.0 / 240.0);

        s.k = 1.678 / half;
        s.time = 0;
        s.on = true;
        s.slowest = s.k;

        for (s.speed[0..count], share[0..count]) |*k, part| {
            k.* = @max(s.k * part, @min(least, s.k * 1.5));
            s.slowest = @min(s.slowest, k.*);
        }

        for (s.joints[0..count], goal.turns[0..count], last.turns[0..count], before.turns[0..count]) |*t, to, now, old| {
            t.off = vectorOf(mul(now, conj(to)));
            t.rate = scaled(vectorOf(mul(now, conj(old))), per);
            limit(&t.rate, 14);
        }

        s.hip.off = .{ last.hip.x - goal.hip.x, last.hip.y - goal.hip.y, last.hip.z - goal.hip.z };
        s.hip.rate = .{ (last.hip.x - before.hip.x) * per, (last.hip.y - before.hip.y) * per, (last.hip.z - before.hip.z) * per };
        limit(&s.hip.rate, 3);
    }

    pub fn apply(s: *State, pose: *Local, count: usize, dt: f32) void {
        if (s.on) {
            s.time += dt;

            for (pose.turns[0..count], s.joints[0..count], s.speed[0..count]) |*q, t, k| q.* = mul(quatOf(t.at(k, s.time)), q.*);

            const hip = s.hip.at(s.k, s.time);

            pose.hip.x += hip[0];
            pose.hip.y += hip[1];
            pose.hip.z += hip[2];

            if (s.time * s.slowest > 9) s.on = false;
        }

        if (dt <= 0) return;

        s.shown[1] = s.shown[0];
        @memcpy(s.shown[0].turns[0..count], pose.turns[0..count]);
        s.shown[0].hip = pose.hip;
        s.known = @min(2, s.known + 1);
        s.gap = dt;
    }
};

pub fn localOf(parents: []const i16, joints: []const rl.Transform, hips: usize, out: *Local) void {
    for (joints, parents, 0..) |joint, up, i| {
        out.turns[i] = if (up < 0) joint.rotation else mul(conj(joints[@intCast(up)].rotation), joint.rotation);
    }

    out.hip = joints[hips].translation;
}

pub fn modelOf(parents: []const i16, order: []const u8, links: []const rl.Vector3, hips: usize, pose: *const Local, joints: []rl.Transform) void {
    for (order) |bone| {
        const i: usize = bone;
        const up = parents[i];

        if (up < 0) {
            joints[i].rotation = pose.turns[i];
        } else {
            const above = joints[@intCast(up)];

            joints[i].rotation = mul(above.rotation, pose.turns[i]);
            joints[i].translation = add(above.translation, turned(above.rotation, links[i]));
        }

        if (i == hips) joints[i].translation = pose.hip;
    }
}

fn limit(v: *V3, top: f32) void {
    const n = @sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);

    if (n > top) v.* = scaled(v.*, top / n);
}

fn scaled(v: V3, k: f32) V3 {
    return .{ v[0] * k, v[1] * k, v[2] * k };
}

fn add(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.x + b.x, .y = a.y + b.y, .z = a.z + b.z };
}

pub fn mul(a: Quat, b: Quat) Quat {
    return .{
        .x = a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
        .y = a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
        .z = a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
        .w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z,
    };
}

pub fn conj(q: Quat) Quat {
    return .{ .x = -q.x, .y = -q.y, .z = -q.z, .w = q.w };
}

pub fn turned(q: Quat, v: rl.Vector3) rl.Vector3 {
    const tx = 2 * (q.y * v.z - q.z * v.y);
    const ty = 2 * (q.z * v.x - q.x * v.z);
    const tz = 2 * (q.x * v.y - q.y * v.x);

    return .{
        .x = v.x + q.w * tx + q.y * tz - q.z * ty,
        .y = v.y + q.w * ty + q.z * tx - q.x * tz,
        .z = v.z + q.w * tz + q.x * ty - q.y * tx,
    };
}

pub fn vectorOf(q: Quat) V3 {
    const s: f32 = if (q.w < 0) -1 else 1;
    const sine = @sqrt(q.x * q.x + q.y * q.y + q.z * q.z);

    if (sine < 1e-6) return .{ 2 * s * q.x, 2 * s * q.y, 2 * s * q.z };

    const angle = 2 * std.math.atan2(sine, q.w * s);

    return .{ q.x * s * angle / sine, q.y * s * angle / sine, q.z * s * angle / sine };
}

pub fn quatOf(v: V3) Quat {
    const angle = @sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);

    if (angle < 1e-6) return .{ .x = v[0] * 0.5, .y = v[1] * 0.5, .z = v[2] * 0.5, .w = 1 };

    const s = @sin(angle * 0.5) / angle;

    return .{ .x = v[0] * s, .y = v[1] * s, .z = v[2] * s, .w = @cos(angle * 0.5) };
}

test "a captured pose starts where it was and settles on the goal" {
    var s: State = .{};
    var shown: Local = undefined;

    shown.turns = @splat(quatOf(.{ 0, 0.8, 0 }));
    shown.hip = .{ .x = 0, .y = 1, .z = 0 };
    s.apply(&shown, 4, 1.0 / 60.0);
    s.apply(&shown, 4, 1.0 / 60.0);

    var goal: Local = undefined;

    goal.turns = @splat(quatOf(.{ 0, 0, 0 }));
    goal.hip = .{ .x = 0, .y = 0.8, .z = 0 };
    s.capture(&goal, 4, 0.06, &@splat(1), 0);

    var now = goal;

    s.apply(&now, 4, 0.0001);
    try std.testing.expectApproxEqAbs(@as(f32, 0.8), vectorOf(now.turns[2])[1], 0.01);
    try std.testing.expectApproxEqAbs(@as(f32, 1), now.hip.y, 0.01);

    for (0..40) |_| {
        now = goal;
        s.apply(&now, 4, 1.0 / 60.0);
    }

    try std.testing.expectApproxEqAbs(@as(f32, 0), vectorOf(now.turns[2])[1], 0.001);
    try std.testing.expectApproxEqAbs(@as(f32, 0.8), now.hip.y, 0.001);
}
