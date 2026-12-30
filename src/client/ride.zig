const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const Vec3 = shared.math.Vec3;
const Quat = rl.Quaternion;

pub const Fit = struct {
    saddle: Vec3 = .{},
    left: Vec3 = .{},
    right: ?Vec3 = null,
    peg: Vec3 = .{},
    pillion: Vec3 = .{},
    pillion_peg: Vec3 = .{},
    lean: f32 = 0.4,
    knee: f32 = 0.45,
};

pub const Hold = enum { bars, waist, wheel };

pub const Reach = struct { weight: f32 = 0, target: Vec3 = .{}, pole: Vec3 = .{ .z = 1 }, grip: Vec3 = .{ .y = 1 }, stretch: f32 = 1 };

pub const Overlay = struct {
    torso: Vec3 = .{},
    head: [2]f32 = .{ 0, 0 },
    hips: Vec3 = .{},
    roll: f32 = 0,
    arms: [2]Reach = @splat(.{}),
    legs: [2]Reach = @splat(.{}),
    neck: Reach = .{},
    tilt: f32 = 0,
};

pub const Targets = struct {
    seat: Vec3,
    hands: [2]Vec3,
    feet: [2]Vec3,
    toes: [2]f32,
    knees: [2]f32,
    lean: f32,
    hold: Hold,
    grips: [2]Vec3 = @splat(.{ .y = 1 }),
    twist: f32 = 0,
    act: Overlay = .{},
};

pub const Ready = struct {
    drop: f32,
    feet: [2]rl.Vector3,
    toes: [2]f32,
    head: f32,
    shift: f32 = 0,
    breath: f32 = 0,
    lean: f32 = 0,
};

const hip_height = 0.1;

pub fn crouched(s: shared.rush.State) f32 {
    if (s.landed <= 0) return 0;

    const t = (shared.vehicle.landing_time - s.landed) / bend_peak;

    return s.force * t * @exp(1 - t) * @min(1, s.landed * 6);
}

const bend_peak: f32 = 0.17;

pub fn follow(t: *Targets, v: shared.vehicle.Vehicle) void {
    const setup = shared.vehicle.rideOf(v.kind);
    const s = v.rush;
    const sag = std.math.clamp((s.front / setup.front + s.rear / setup.rear) * 0.5, -1, 0.4);
    const stand = @max(sag, 0) / 0.4;
    const crouch = @max(-sag, 0);
    const lift = std.math.clamp(v.wheelie / 0.35, 0, 1);
    const tuck = std.math.clamp(-v.wheelie / 0.15, 0, 1);
    const dive = std.math.clamp((s.rear - s.front) / setup.front, 0, 1) * (if (v.grounded) @as(f32, 1) else 0);
    const lean = std.math.clamp(v.lean, -0.6, 0.6);
    const inside: usize = if (lean > 0) 1 else 0;
    const give = crouched(s);

    t.act.hips = t.act.hips.add(.{ .x = -lean * 0.16, .y = 0.075 * stand - 0.02 * crouch - 0.14 * give, .z = -0.04 * stand - 0.05 * dive - 0.05 * tuck + 0.03 * lift - 0.05 * give });
    t.lean += 0.12 * stand + 0.22 * crouch + 0.3 * lift - 0.16 * dive - 0.12 * tuck + 0.34 * give;
    t.act.torso.z -= lean * 0.22;
    t.act.head[1] += 0.2 * give;
    t.knees[0] += 0.3 * give;
    t.knees[1] += 0.3 * give;
    t.knees[inside] += @abs(lean) * 0.7;
}

const Limb = struct { root: usize = 0, mid: usize = 0, end: usize = 0 };

const Hand = struct {
    middle: usize = 0,
    index: usize = 0,
    pinky: usize = 0,
    digits: [5][3]usize = @splat(@splat(0)),
};

const Grip = enum { firing, support, vertical };
const GripPose = [5][3]rl.Transform;

pub const Skeleton = struct {
    ok: bool = false,
    hips: usize = 0,
    spine1: usize = 0,
    spine2: usize = 0,
    chest: usize = 0,
    neck: usize = 0,
    arms: [2]Limb = @splat(.{}),
    legs: [2]Limb = @splat(.{}),
    hands: [2]Hand = @splat(.{}),
    grips: [3]GripPose = undefined,
    under: [64]u64 = @splat(0),

    pub fn init(bones: []const rl.BoneInfo, bind: []const rl.Transform) Skeleton {
        var s: Skeleton = .{};

        if (bones.len > 64) return s;

        var found: u32 = 0;
        const wanted = .{
            .{ "DEF-hips", &s.hips },
            .{ "DEF-spine.001", &s.spine1 },
            .{ "DEF-spine.002", &s.spine2 },
            .{ "DEF-spine.003", &s.chest },
            .{ "DEF-neck", &s.neck },
            .{ "DEF-upper_arm.L", &s.arms[0].root },
            .{ "DEF-forearm.L", &s.arms[0].mid },
            .{ "DEF-hand.L", &s.arms[0].end },
            .{ "DEF-upper_arm.R", &s.arms[1].root },
            .{ "DEF-forearm.R", &s.arms[1].mid },
            .{ "DEF-hand.R", &s.arms[1].end },
            .{ "DEF-thigh.L", &s.legs[0].root },
            .{ "DEF-shin.L", &s.legs[0].mid },
            .{ "DEF-foot.L", &s.legs[0].end },
            .{ "DEF-thigh.R", &s.legs[1].root },
            .{ "DEF-shin.R", &s.legs[1].mid },
            .{ "DEF-foot.R", &s.legs[1].end },
            .{ "DEF-f_middle.01.L", &s.hands[0].middle },
            .{ "DEF-f_index.01.L", &s.hands[0].index },
            .{ "DEF-f_pinky.01.L", &s.hands[0].pinky },
            .{ "DEF-f_middle.01.R", &s.hands[1].middle },
            .{ "DEF-f_index.01.R", &s.hands[1].index },
            .{ "DEF-f_pinky.01.R", &s.hands[1].pinky },
        };

        for (bones, 0..) |bone, i| {
            const name = std.mem.sliceTo(&bone.name, 0);

            inline for (wanted) |pair| {
                if (std.mem.eql(u8, name, pair[0])) {
                    pair[1].* = i;
                    found += 1;
                }
            }

            inline for (.{ "L", "R" }, 0..) |side, arm| {
                inline for (.{ "f_index", "f_middle", "f_ring", "f_pinky", "thumb" }, 0..) |digit, f| {
                    inline for (.{ "01", "02", "03" }, 0..) |joint, k| {
                        if (std.mem.eql(u8, name, "DEF-" ++ digit ++ "." ++ joint ++ "." ++ side)) s.hands[arm].digits[f][k] = i;
                    }
                }
            }

            var at: c_int = @intCast(i);

            while (at >= 0) : (at = bones[@intCast(at)].parent) s.under[@intCast(at)] |= @as(u64, 1) << @intCast(i);
        }

        s.ok = found == wanted.len;
        if (s.ok) {
            s.grips = .{
                bindGrip(&s, bind, 1, .firing),
                bindGrip(&s, bind, 0, .support),
                bindGrip(&s, bind, 0, .vertical),
            };
        }

        return s;
    }
};

fn add(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.x + b.x, .y = a.y + b.y, .z = a.z + b.z };
}

fn sub(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.x - b.x, .y = a.y - b.y, .z = a.z - b.z };
}

fn mul(a: rl.Vector3, k: f32) rl.Vector3 {
    return .{ .x = a.x * k, .y = a.y * k, .z = a.z * k };
}

fn dot(a: rl.Vector3, b: rl.Vector3) f32 {
    return a.x * b.x + a.y * b.y + a.z * b.z;
}

fn cross(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.y * b.z - a.z * b.y, .y = a.z * b.x - a.x * b.z, .z = a.x * b.y - a.y * b.x };
}

fn length(a: rl.Vector3) f32 {
    return @sqrt(dot(a, a));
}

fn unit(a: rl.Vector3) rl.Vector3 {
    const n = length(a);

    return if (n > 1e-6) mul(a, 1 / n) else .{ .x = 0, .y = 1, .z = 0 };
}

fn qmul(a: Quat, b: Quat) Quat {
    return .{
        .x = a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
        .y = a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
        .z = a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
        .w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z,
    };
}

fn qconj(q: Quat) Quat {
    return .{ .x = -q.x, .y = -q.y, .z = -q.z, .w = q.w };
}

fn qrot(q: Quat, v: rl.Vector3) rl.Vector3 {
    const u: rl.Vector3 = .{ .x = q.x, .y = q.y, .z = q.z };
    const t = mul(cross(u, v), 2);

    return add(add(v, mul(t, q.w)), cross(u, t));
}

fn pitched(angle: f32) Quat {
    return .{ .x = @sin(angle * 0.5), .y = 0, .z = 0, .w = @cos(angle * 0.5) };
}

fn yawed(angle: f32) Quat {
    return .{ .x = 0, .y = @sin(angle * 0.5), .z = 0, .w = @cos(angle * 0.5) };
}

fn rolled(angle: f32) Quat {
    return .{ .x = 0, .y = 0, .z = @sin(angle * 0.5), .w = @cos(angle * 0.5) };
}

fn mix(a: rl.Vector3, b: rl.Vector3, k: f32) rl.Vector3 {
    return add(a, mul(sub(b, a), k));
}

fn partial(q: Quat, k: f32) Quat {
    const s: f32 = if (q.w < 0) -1 else 1;
    const r: Quat = .{ .x = q.x * s * k, .y = q.y * s * k, .z = q.z * s * k, .w = 1 + (q.w * s - 1) * k };
    const n = @sqrt(r.x * r.x + r.y * r.y + r.z * r.z + r.w * r.w);

    return .{ .x = r.x / n, .y = r.y / n, .z = r.z / n, .w = r.w / n };
}

fn point(v: Vec3, k: f32) rl.Vector3 {
    return .{ .x = v.x * k, .y = v.y * k, .z = v.z * k };
}

fn between(a: rl.Vector3, b: rl.Vector3) Quat {
    const u = unit(a);
    const v = unit(b);
    const c = cross(u, v);
    const q: Quat = .{ .x = c.x, .y = c.y, .z = c.z, .w = 1 + dot(u, v) };
    const n = @sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);

    if (n < 1e-6) return .{ .x = 1, .y = 0, .z = 0, .w = 0 };

    return .{ .x = q.x / n, .y = q.y / n, .z = q.z / n, .w = q.w / n };
}

fn frame(along: rl.Vector3, side: rl.Vector3) Quat {
    const x = unit(along);
    const y = unit(sub(side, mul(x, dot(side, x))));
    const z = cross(x, y);
    const trace = x.x + y.y + z.z;

    if (trace > 0) {
        const s = @sqrt(trace + 1) * 2;

        return .{ .x = (y.z - z.y) / s, .y = (z.x - x.z) / s, .z = (x.y - y.x) / s, .w = s * 0.25 };
    }

    if (x.x > y.y and x.x > z.z) {
        const s = @sqrt(1 + x.x - y.y - z.z) * 2;

        return .{ .x = s * 0.25, .y = (y.x + x.y) / s, .z = (z.x + x.z) / s, .w = (y.z - z.y) / s };
    }

    if (y.y > z.z) {
        const s = @sqrt(1 + y.y - x.x - z.z) * 2;

        return .{ .x = (y.x + x.y) / s, .y = s * 0.25, .z = (z.y + y.z) / s, .w = (z.x - x.z) / s };
    }

    const s = @sqrt(1 + z.z - x.x - y.y) * 2;

    return .{ .x = (z.x + x.z) / s, .y = (z.y + y.z) / s, .z = s * 0.25, .w = (x.y - y.x) / s };
}

fn carry(sk: *const Skeleton, pose: []rl.Transform, bone: usize, by: rl.Vector3) void {
    var rest = sk.under[bone];

    while (rest != 0) : (rest &= rest - 1) {
        const p = &pose[@ctz(rest)];

        p.translation = add(p.translation, by);
    }
}

pub fn turn(sk: *const Skeleton, pose: []rl.Transform, bone: usize, q: Quat) void {
    const pivot = pose[bone].translation;
    var rest = sk.under[bone];

    while (rest != 0) : (rest &= rest - 1) {
        const p = &pose[@ctz(rest)];

        p.translation = add(pivot, qrot(q, sub(p.translation, pivot)));
        p.rotation = qmul(q, p.rotation);
    }
}

fn reach(sk: *const Skeleton, pose: []rl.Transform, limb: Limb, target: rl.Vector3, pole: rl.Vector3) void {
    solve(sk, pose, limb, target, pole, true);
}

fn solve(sk: *const Skeleton, pose: []rl.Transform, limb: Limb, target: rl.Vector3, pole: rl.Vector3, align_plane: bool) void {
    const a = pose[limb.root].translation;
    const b = pose[limb.mid].translation;
    const c = pose[limb.end].translation;
    const upper = length(sub(b, a));
    const lower = length(sub(c, b));
    const to = sub(target, a);
    const d = std.math.clamp(length(to), @abs(upper - lower) + 0.002, upper + lower - 0.002);
    const u = unit(to);
    const bend = unit(sub(pole, mul(u, dot(pole, u))));
    const cosine = std.math.clamp((upper * upper + d * d - lower * lower) / (2 * upper * d), -1, 1);
    const elbow = add(a, add(mul(u, upper * cosine), mul(bend, upper * @sqrt(1 - cosine * cosine))));
    const end = add(a, mul(u, d));
    const old_upper = sub(b, a);
    const new_upper = sub(elbow, a);
    var swing = between(old_upper, new_upper);
    if (align_plane) {
        const old_side = sub(c, a);
        const straight = length(cross(unit(old_upper), unit(old_side))) < 0.02;
        swing = qmul(frame(new_upper, sub(end, a)), qconj(frame(old_upper, if (straight) pole else old_side)));
    }
    turn(sk, pose, limb.root, swing);

    const mid = pose[limb.mid].translation;

    turn(sk, pose, limb.mid, between(sub(pose[limb.end].translation, mid), sub(end, mid)));
}

pub fn ready(sk: *const Skeleton, bind: []const rl.Transform, pose: []rl.Transform, t: Ready) void {
    for (pose) |*p| {
        p.translation.y -= t.drop;
        p.translation.x += t.shift;
    }

    turn(sk, pose, sk.spine1, rolled(t.lean));
    turn(sk, pose, sk.spine2, pitched(-t.breath * 0.6));
    turn(sk, pose, sk.chest, pitched(-t.breath));

    for (0..2) |i| {
        const side: f32 = if (i == 0) 1 else -1;
        const leg = sk.legs[i];

        reach(sk, pose, leg, .{ .x = t.feet[i].x, .y = bind[leg.end].translation.y, .z = t.feet[i].z }, .{ .x = side * 0.45, .y = 0.2, .z = 1 });

        const flat = qmul(yawed(t.toes[i]), bind[leg.end].rotation);

        turn(sk, pose, leg.end, qmul(flat, qconj(pose[leg.end].rotation)));
    }

    turn(sk, pose, sk.neck, yawed(t.head));
}

pub fn hold(sk: *const Skeleton, pose: []rl.Transform, arm: usize, wrist: rl.Vector3, pole: rl.Vector3) void {
    reach(sk, pose, sk.arms[arm], wrist, pole);
}

pub fn orientHand(sk: *const Skeleton, pose: []rl.Transform, arm: usize, fingers: rl.Vector3, thumb: rl.Vector3) void {
    const wrist = sk.arms[arm].end;
    const hand = sk.hands[arm];
    const along = sub(pose[hand.middle].translation, pose[wrist].translation);
    const across = sub(pose[hand.index].translation, pose[hand.pinky].translation);
    const rotation = qmul(frame(fingers, thumb), qconj(frame(along, across)));

    turn(sk, pose, wrist, rotation);
}

fn axisAngle(axis: rl.Vector3, angle: f32) Quat {
    const v = mul(axis, @sin(angle * 0.5));
    return .{ .x = v.x, .y = v.y, .z = v.z, .w = @cos(angle * 0.5) };
}

fn bindGrip(sk: *const Skeleton, bind: []const rl.Transform, i: usize, grip: Grip) GripPose {
    const hand = sk.hands[i];
    const wrist = bind[sk.arms[i].end];
    const along = sub(bind[hand.middle].translation, wrist.translation);
    const across = sub(bind[hand.index].translation, bind[hand.pinky].translation);
    const inward = mul(unit(cross(along, across)), if (i == 0) 1 else -1);
    const palm_frame = frame(along, across);
    const from_wrist = qconj(wrist.rotation);
    var buffer: [64]rl.Transform = undefined;
    const pose = buffer[0..bind.len];
    @memcpy(pose, bind);
    var result: GripPose = undefined;

    for (hand.digits, &result, 0..) |digit, *out, f| {
        if (digit[2] == 0) continue;
        if (grip == .support and f == 4) {
            // Set the thumb pad along the outside of the handguard. Closing
            // it toward the middle knuckle drives the tip into the receiver.
            const aimed = [3]rl.Vector3{
                .{ .x = 0.76, .y = 0.61, .z = 0.20 },
                .{ .x = 0.82, .y = 0.52, .z = -0.22 },
                .{ .x = 0.69, .y = 0.42, .z = -0.58 },
            };
            for (digit, aimed, 0..) |bone, dir, k| {
                const next = if (k < 2) sub(pose[digit[k + 1]].translation, pose[bone].translation) else sub(pose[bone].translation, pose[digit[k - 1]].translation);
                turn(sk, pose, bone, between(next, qrot(palm_frame, dir)));
            }
        } else {
            const support = [4][3]f32{ .{ 0.25, 1.02, 0.31 }, .{ 0.68, 1.06, 0.29 }, .{ 0.90, 1.02, 0.28 }, .{ 1.04, 0.95, 0.34 } };
            const angles: [3]f32 = if (f == 4) .{ 0.14, 0.25, 0.22 } else switch (grip) {
                .firing => if (f == 0) .{ 0.28, 0.65, 0.40 } else .{ 0.88, 1.07, 0.60 },
                .support => support[f],
                .vertical => .{ 0.83, 1.02, 0.56 },
            };
            const direction = sub(bind[digit[1]].translation, bind[digit[0]].translation);
            const curl = if (f == 4) sub(bind[hand.middle].translation, bind[digit[0]].translation) else if (grip == .support) add(inward, mul(unit(across), 0.68)) else inward;
            const hinge = unit(cross(direction, curl));
            for (digit, angles) |bone, angle| turn(sk, pose, bone, axisAngle(hinge, angle));
        }
        for (digit, out) |bone, *joint| joint.* = .{
            .translation = qrot(from_wrist, sub(pose[bone].translation, wrist.translation)),
            .rotation = qmul(from_wrist, pose[bone].rotation),
            .scale = pose[bone].scale,
        };
    }
    return result;
}

pub fn weaponHand(sk: *const Skeleton, pose: []rl.Transform, i: usize, target: rl.Vector3, pole: rl.Vector3, fingers: rl.Vector3, thumb: rl.Vector3, grip: Grip) void {
    const arm = sk.arms[i];
    const hand = sk.hands[i];
    solve(sk, pose, arm, target, pole, false);

    // Share pronation between the sleeve and wrist while keeping the solved
    // elbow and wrist positions fixed. Shoulder armor keeps its sampled roll.
    const axis = unit(sub(pose[arm.end].translation, pose[arm.mid].translation));
    const across = sub(pose[hand.index].translation, pose[hand.pinky].translation);
    const from = sub(across, mul(axis, dot(across, axis)));
    const to = sub(thumb, mul(axis, dot(thumb, axis)));
    const roll = std.math.atan2(dot(axis, cross(from, to)), dot(from, to));
    turn(sk, pose, arm.mid, axisAngle(axis, std.math.clamp(roll * 0.66, -1.12, 1.12)));
    orientHand(sk, pose, i, fingers, thumb);

    // The grip is stored relative to the hand joint. Compose it with the
    // solved palm because raylib expects model-space transforms.
    const palm = pose[arm.end];
    for (hand.digits, &sk.grips[@backingInt(grip)]) |digit, *authored| {
        if (digit[2] == 0) continue;
        for (digit, authored) |bone, joint| {
            pose[bone].translation = add(palm.translation, qrot(palm.rotation, joint.translation));
            pose[bone].rotation = qmul(palm.rotation, joint.rotation);
        }
    }
}

pub fn placeFoot(sk: *const Skeleton, pose: []rl.Transform, leg: usize, target: rl.Vector3, knee: ?rl.Vector3, align_plane: bool) void {
    const limb = sk.legs[leg];
    const rotation = pose[limb.end].rotation;
    const pole = knee orelse sub(pose[limb.mid].translation, pose[limb.root].translation);

    solve(sk, pose, limb, target, pole, align_plane);
    turn(sk, pose, limb.end, qmul(rotation, qconj(pose[limb.end].rotation)));
}

pub fn plantFoot(sk: *const Skeleton, pose: []rl.Transform, leg: usize, bind: rl.Transform, lateral: f32, forward: f32, toe: f32, weight: f32) void {
    const foot = sk.legs[leg].end;
    const at = mix(pose[foot].translation, .{ .x = lateral, .y = bind.translation.y, .z = forward }, weight);
    const limb = sk.legs[leg];
    const shin = sub(pose[limb.mid].translation, pose[limb.root].translation);
    const along = sub(pose[foot].translation, pose[limb.root].translation);
    const bent = unit(sub(shin, mul(along, dot(shin, along) / @max(dot(along, along), 1e-4))));
    const knee = mix(bent, .{ .x = @sin(toe), .y = 0, .z = @cos(toe) }, weight);

    placeFoot(sk, pose, leg, at, knee, true);
    const grounded = qmul(yawed(toe), bind.rotation);
    turn(sk, pose, foot, partial(qmul(grounded, qconj(pose[foot].rotation)), weight));
}

pub fn apply(sk: *const Skeleton, bind: []const rl.Transform, pose: []rl.Transform, t: Targets, scale: f32, aim: f32) void {
    const unscale = 1 / scale;
    const act = t.act;
    const seated = t.seat.add(.{ .y = hip_height }).add(act.hips);
    const hips = point(seated, unscale);
    const shift = sub(hips, pose[sk.hips].translation);

    for (pose) |*p| p.translation = add(p.translation, shift);

    const spine = sub(pose[sk.neck].translation, pose[sk.hips].translation);
    const lean = t.lean * (1 - aim * 0.5);
    const bow = lean - std.math.atan2(spine.z, spine.y);

    turn(sk, pose, sk.hips, pitched(bow * 0.45));
    turn(sk, pose, sk.spine1, pitched(bow * 0.25));
    turn(sk, pose, sk.spine2, pitched(bow * 0.18));
    turn(sk, pose, sk.chest, pitched(bow * 0.12));
    turn(sk, pose, sk.neck, pitched(-bow * 0.85));

    if (t.twist != 0) {
        turn(sk, pose, sk.spine2, yawed(t.twist * 0.45));
        turn(sk, pose, sk.chest, yawed(t.twist * 0.4));
        turn(sk, pose, sk.neck, yawed(-t.twist * 0.6));
    }

    const torso = act.torso;

    if (torso.x != 0 or torso.y != 0 or torso.z != 0) {
        for ([_]usize{ sk.spine1, sk.spine2, sk.chest }, [_]f32{ 0.3, 0.35, 0.35 }) |bone, share| {
            turn(sk, pose, bone, qmul(yawed(torso.y * share), qmul(pitched(torso.x * share), rolled(torso.z * share))));
        }
    }

    if (act.neck.weight > 0) {
        const goal = point(act.neck.target, unscale);
        const slide = mul(sub(goal, pose[sk.neck].translation), act.neck.weight * 0.34);

        for (pose) |*p| p.translation = add(p.translation, .{ .x = slide.x, .y = 0, .z = slide.z * 0.5 });

        const pivot = pose[sk.spine1].translation;

        turn(sk, pose, sk.spine1, partial(between(sub(pose[sk.neck].translation, pivot), sub(goal, pivot)), act.neck.weight));
    }

    const nod = qmul(yawed(act.head[0] - torso.y * 0.55), qmul(pitched(act.head[1] - torso.x * 0.5), rolled(-torso.z * 0.55 + act.tilt)));

    turn(sk, pose, sk.neck, nod);

    for (0..2) |i| {
        const side: f32 = if (i == 0) 1 else -1;
        const kick = act.legs[i];
        const ankle = mix(point(t.feet[i], unscale), point(seated.add(kick.target), unscale), kick.weight);
        const leg = sk.legs[i];

        reach(sk, pose, leg, ankle, mix(.{ .x = side * t.knees[i], .y = 0.35, .z = 1 }, point(kick.pole, 1), kick.weight));

        const flat = qmul(pitched(t.toes[i]), bind[leg.end].rotation);

        turn(sk, pose, leg.end, partial(qmul(flat, qconj(pose[leg.end].rotation)), 1 - kick.weight));
    }

    if (aim > 0.999) return;

    for (0..2) |i| {
        const side: f32 = if (i == 0) 1 else -1;
        const grip = rl.Vector3{ .x = t.hands[i].x * unscale, .y = t.hands[i].y * unscale, .z = t.hands[i].z * unscale };
        const fingers = unit(switch (t.hold) {
            .bars => .{ .x = -side * 0.15, .y = -0.45, .z = 0.9 },
            .waist => .{ .x = -side * 0.5, .y = -0.1, .z = 0.85 },
            .wheel => .{ .x = -side * 0.42, .y = 0.18, .z = 0.88 },
        });
        const thumb: rl.Vector3 = switch (t.hold) {
            .bars => .{ .x = -side, .y = 0, .z = 0 },
            .waist => .{ .x = 0, .y = 1, .z = 0 },
            .wheel => point(t.grips[i], 1),
        };
        const palm: rl.Vector3 = switch (t.hold) {
            .bars => .{ .x = 0, .y = 0.035, .z = 0 },
            .waist => .{ .x = side * 0.025, .y = 0, .z = 0 },
            .wheel => .{ .x = side * 0.03, .y = 0, .z = -0.01 },
        };
        const arm = sk.arms[i];
        const hand = sk.hands[i];
        const move = act.arms[i];
        const w = move.weight;
        var wrist = add(sub(grip, mul(fingers, 0.08)), palm);
        var pole = rl.Vector3{ .x = side * 0.75, .y = -0.6, .z = -0.35 };

        if (w > 0 and move.stretch != 1) {
            const k = 1 + (move.stretch - 1) * w;

            carry(sk, pose, arm.mid, mul(sub(pose[arm.mid].translation, pose[arm.root].translation), k - 1));
            carry(sk, pose, arm.end, mul(sub(pose[arm.end].translation, pose[arm.mid].translation), k - 1));
        }

        if (w > 0) {
            const held = add(pose[sk.chest].translation, point(move.target, unscale));
            const toward = unit(sub(held, pose[arm.root].translation));

            wrist = mix(wrist, sub(held, mul(toward, 0.07)), w);
            pole = mix(pole, point(move.pole, 1), w);
        }

        reach(sk, pose, arm, wrist, pole);

        var point_to = fingers;
        var over = thumb;

        if (w > 0) {
            const axis = unit(point(move.grip, 1));
            const forearm = sub(pose[arm.end].translation, pose[arm.mid].translation);
            const open = unit(sub(forearm, mul(axis, dot(forearm, axis))));

            point_to = unit(mix(fingers, open, w));
            over = unit(mix(thumb, axis, w));
        }

        const along = sub(pose[hand.middle].translation, pose[arm.end].translation);
        const across = sub(pose[hand.index].translation, pose[hand.pinky].translation);

        turn(sk, pose, arm.end, qmul(frame(point_to, over), qconj(frame(along, across))));
    }
}
