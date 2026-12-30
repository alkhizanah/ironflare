const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ride = @import("ride.zig");
const settle = @import("settle.zig");

const Vec3 = shared.math.Vec3;
const Quat = rl.Quaternion;
const Class = shared.weapons.Class;

const Foot = struct {
    x: f32,
    z: f32,
    toe: f32,

    fn mix(a: Foot, b: Foot, k: f32) Foot {
        return .{ .x = lerp(a.x, b.x, k), .z = lerp(a.z, b.z, k), .toe = lerp(a.toe, b.toe, k) };
    }

    fn apart(a: Foot, b: Foot) f32 {
        return @sqrt((a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z)) + @abs(a.toe - b.toe) * 0.1;
    }
};

pub const Form = struct {
    pelvis: f32,
    chest: f32,
    lean: f32,
    drop: f32,
    back: f32,
    left: Foot,
    right: Foot,
    tilt: f32,

    fn mix(a: Form, b: Form, k: f32) Form {
        var out = a;

        inline for (.{ "pelvis", "chest", "lean", "drop", "back", "tilt" }) |name| @field(out, name) = lerp(@field(a, name), @field(b, name), k);

        out.left = a.left.mix(b.left, k);
        out.right = a.right.mix(b.right, k);

        return out;
    }
};

const long_aim: Form = .{ .pelvis = -0.50, .chest = -0.46, .lean = 0.19, .drop = 0.050, .back = 0.005, .left = .{ .x = 0.115, .z = 0.155, .toe = -0.06 }, .right = .{ .x = -0.135, .z = -0.145, .toe = -0.68 }, .tilt = 0.22 };
const short_aim: Form = .{ .pelvis = -0.24, .chest = -0.10, .lean = 0.17, .drop = 0.055, .back = 0, .left = .{ .x = 0.145, .z = 0.10, .toe = 0.05 }, .right = .{ .x = -0.145, .z = -0.12, .toe = -0.42 }, .tilt = 0.05 };
const tube_aim: Form = .{ .pelvis = -0.42, .chest = -0.30, .lean = 0.10, .drop = 0.055, .back = 0, .left = .{ .x = 0.13, .z = 0.17, .toe = -0.02 }, .right = .{ .x = -0.15, .z = -0.16, .toe = -0.62 }, .tilt = 0.10 };
const heavy_aim: Form = .{ .pelvis = -0.46, .chest = -0.38, .lean = 0.12, .drop = 0.065, .back = 0, .left = .{ .x = 0.14, .z = 0.165, .toe = -0.02 }, .right = .{ .x = -0.155, .z = -0.15, .toe = -0.62 }, .tilt = 0.04 };
const long_rest: Form = .{ .pelvis = -0.30, .chest = -0.20, .lean = 0.055, .drop = 0.018, .back = 0, .left = .{ .x = 0.125, .z = 0.10, .toe = 0.10 }, .right = .{ .x = -0.115, .z = -0.10, .toe = -0.50 }, .tilt = 0 };
const short_rest: Form = .{ .pelvis = -0.20, .chest = -0.10, .lean = 0.045, .drop = 0.014, .back = 0, .left = .{ .x = 0.125, .z = 0.07, .toe = 0.12 }, .right = .{ .x = -0.115, .z = -0.07, .toe = -0.42 }, .tilt = 0 };

pub const Self = struct {
    seed: f32 = 0,
    clock: f32 = 0,

    pub fn pick(s: Self, n: f32) f32 {
        const v = @sin((s.seed + 1) * 12.9898 + n * 78.233) * 43758.5453;

        return (v - @floor(v)) * 2 - 1;
    }
};

pub fn form(class: Class, loose: f32, self: Self) Form {
    const aimed = switch (class) {
        .pistol => short_aim,
        .launcher => tube_aim,
        .special => heavy_aim,
        else => long_aim,
    };
    const rest = if (class == .pistol) short_rest else long_rest;
    var out = aimed.mix(rest, loose);
    const wide = 1 + self.pick(1) * lerp(0.08, 0.16, loose);
    const deep = 1 + self.pick(2) * lerp(0.12, 0.45, loose);

    out.pelvis += self.pick(3) * lerp(0.05, 0.12, loose);
    out.chest += self.pick(4) * lerp(0.03, 0.09, loose);
    out.lean += self.pick(5) * lerp(0.02, 0.025, loose);
    out.drop += self.pick(6) * lerp(0.012, 0.006, loose);
    out.left.x *= wide;
    out.right.x *= wide;
    out.left.z *= deep;
    out.right.z *= deep;
    out.left.toe += self.pick(7) * 0.10;
    out.right.toe += self.pick(8) * 0.12;

    return out;
}

const stride_time: f32 = 0.19;
const stride_lift: f32 = 0.035;
const stride_slack: f32 = 0.012;

pub const Hold = struct {
    live: bool = false,
    form: Form = long_rest,
    from: [2]Foot = .{ long_rest.left, long_rest.right },
    stride: [2]f32 = @splat(1),

    pub fn update(h: *Hold, goal: Form, free: bool, dt: f32) void {
        if (free or !h.live) {
            h.* = .{ .live = true, .form = goal };

            return;
        }

        var feet = [2]Foot{ h.form.left, h.form.right };

        for ([2]Foot{ goal.left, goal.right }, 0..) |want, i| {
            if (h.stride[i] >= 1) {
                if (h.stride[1 - i] < 1 or feet[i].apart(want) < stride_slack) continue;

                h.from[i] = feet[i];
                h.stride[i] = 0;
            }

            const u = @min(1, h.stride[i] + dt / stride_time);

            h.stride[i] = u;
            feet[i] = h.from[i].mix(want, u * u * (3 - 2 * u));
        }

        h.form = h.form.mix(goal, 1 - @exp(-dt * 20));
        h.form.left = feet[0];
        h.form.right = feet[1];
    }

    pub fn lift(h: *const Hold) [2]f32 {
        return .{ @sin(h.stride[0] * std.math.pi) * stride_lift, @sin(h.stride[1] * std.math.pi) * stride_lift };
    }
};

test "feet step one at a time and never slide" {
    const dt: f32 = 1.0 / 60.0;
    var h: Hold = .{};

    h.update(long_rest, false, dt);

    for ([_]Form{ long_aim, short_aim, long_rest }) |goal| {
        for (0..60) |_| {
            const was = [2]Foot{ h.form.left, h.form.right };

            h.update(goal, false, dt);

            const up = h.lift();

            for (was, [2]Foot{ h.form.left, h.form.right }, up) |old, now, high| {
                try std.testing.expect(high > 1e-4 or old.apart(now) < stride_slack);
            }

            try std.testing.expect(@min(up[0], up[1]) < 1e-4);
        }

        try std.testing.expect(h.form.left.apart(goal.left) < stride_slack and h.form.right.apart(goal.right) < stride_slack);
    }
}

pub const Sway = struct {
    x: f32 = 0,
    z: f32 = 0,
    vx: f32 = 0,
    vz: f32 = 0,
    wring: f32 = 0,
    wring_rate: f32 = 0,

    pub fn update(s: *Sway, ax: f32, az: f32, dt: f32) void {
        const size = @sqrt(ax * ax + az * az);
        const gain = 0.0062 * @min(1, 26 / @max(size, 1e-3));
        var left = dt;

        while (left > 0) {
            const h = @min(left, 1.0 / 120.0);

            left -= h;
            s.vx += ((ax * gain - s.x) * 190 - s.vx * 19) * h;
            s.vz += ((az * gain - s.z) * 190 - s.vz * 19) * h;
            s.wring_rate += (-s.wring * 210 - s.wring_rate * 20) * h;
            s.x += s.vx * h;
            s.z += s.vz * h;
            s.wring += s.wring_rate * h;
        }
    }

    pub fn hit(s: *Sway, push: Vec3, side: f32) void {
        s.vx = std.math.clamp(s.vx + push.x, -12, 12);
        s.vz = std.math.clamp(s.vz + push.z, -12, 12);
        s.wring_rate = std.math.clamp(s.wring_rate + side, -9, 9);
    }

    pub fn tilt(s: Sway, facing: f32) Quat {
        const sn = @sin(facing);
        const cs = @cos(facing);
        const x = std.math.clamp(s.x * cs - s.z * sn, -0.34, 0.34);
        const z = std.math.clamp(s.x * sn + s.z * cs, -0.34, 0.34);

        return settle.quatOf(.{ z, s.wring, -x });
    }
};

pub const Life = struct {
    breath: f32,
    sway: f32,
    glance: f32,
};

pub fn life(self: Self, loose: f32) Life {
    const t = self.clock + self.seed * 3.7;
    const pace = 1.45 + self.pick(9) * 0.22;
    const wave = @sin(t * pace);
    const shift = @sin(t * 0.39 + self.pick(10) * 3) * 0.7 + @sin(t * 0.23 + 1.3) * 0.5;

    return .{
        .breath = (wave + 0.22 * @sin(2 * t * pace)) * lerp(0.35, 1, loose),
        .sway = std.math.clamp(shift, -1, 1) * lerp(0.3, 1, loose),
        .glance = @sin(t * 0.31 + self.pick(11) * 3) * @sin(t * 0.17 + 0.6) * loose,
    };
}

pub fn plant(sk: *const ride.Skeleton, bind: [*c]const rl.Transform, joints: []rl.Transform, f: Form, l: Life, shove: Quat, swing: [2]f32, lift: [2]f32, weight: f32) void {
    if (weight < 0.002) return;

    const was = [2]rl.Transform{ joints[sk.legs[0].end], joints[sk.legs[1].end] };
    const knees = [2]rl.Vector3{ bend(sk, joints, 0), bend(sk, joints, 1) };
    const now = settle.mul(joints[sk.hips].rotation, settle.conj(bind[sk.hips].rotation));
    const goal = settle.mul(part(shove, 0.6), settle.mul(axis(0, 1, 0, f.pelvis), settle.mul(axis(0, 0, 1, l.sway * 0.028), axis(1, 0, 0, f.lean * 0.28))));

    ride.turn(sk, joints, sk.hips, part(settle.mul(goal, settle.conj(now)), weight));

    const hip = joints[sk.hips].translation;
    const at: rl.Vector3 = .{
        .x = (f.left.x + f.right.x) * 0.5 + l.sway * 0.017 - settle.vectorOf(shove)[2] * 0.22,
        .y = bind[sk.hips].translation.y - f.drop + l.breath * 0.0015,
        .z = (f.left.z + f.right.z) * 0.5 - 0.035 - f.back + settle.vectorOf(shove)[0] * 0.22,
    };
    const by: rl.Vector3 = .{ .x = (at.x - hip.x) * weight, .y = (at.y - hip.y) * weight, .z = (at.z - hip.z) * weight };

    for (joints) |*j| {
        j.translation.x += by.x;
        j.translation.y += by.y;
        j.translation.z += by.z;
    }

    for ([_]Foot{ f.left, f.right }, 0..) |foot, i| {
        const leg = sk.legs[i];
        const side: f32 = if (i == 0) 1 else -1;
        const sn = @sin(swing[i]);
        const cs = @cos(swing[i]);
        const toe = foot.toe + swing[i];
        const ground = bind[leg.end];
        const spot: rl.Vector3 = .{ .x = foot.x * cs + foot.z * sn, .y = ground.translation.y + lift[i], .z = foot.z * cs - foot.x * sn };
        const knee: rl.Vector3 = .{ .x = @sin(toe) * 0.8 + side * 0.10, .y = 0, .z = @cos(toe) };

        ride.placeFoot(sk, joints, i, mix(was[i].translation, spot, weight), mix(knees[i], knee, weight), true);

        const flat = settle.mul(axis(0, 1, 0, toe), settle.mul(axis(1, 0, 0, lift[i] * 3), ground.rotation));

        ride.turn(sk, joints, leg.end, settle.mul(between(was[i].rotation, flat, weight), settle.conj(joints[leg.end].rotation)));
    }
}

fn bend(sk: *const ride.Skeleton, joints: []const rl.Transform, i: usize) rl.Vector3 {
    const leg = sk.legs[i];
    const a = vec(joints[leg.root].translation);
    const shin = vec(joints[leg.mid].translation).sub(a);
    const along = vec(joints[leg.end].translation).sub(a);
    const out = shin.sub(along.scale(shin.dot(along) / @max(along.dot(along), 1e-4)));

    return raw(if (out.length() < 1e-3) .{ .z = 1 } else out.normalize());
}

pub const eye_at: Vec3 = .{ .x = -0.030, .y = 0.075, .z = 0.095 };

pub fn sight(sk: *const ride.Skeleton, bind: [*c]const rl.Transform, joints: []rl.Transform, head: usize, line: Vec3, along: Vec3, weight: f32) Vec3 {
    const turn = settle.mul(joints[head].rotation, settle.conj(bind[head].rotation));
    const eye = vec(joints[head].translation).add(vec(settle.turned(turn, raw(eye_at))));
    const away = line.sub(eye);
    const gap = away.sub(along.scale(away.dot(along))).scale(weight);
    const gun: Vec3 = .{
        .x = std.math.clamp(-gap.x * 0.45, -0.030, 0.034),
        .y = std.math.clamp(-gap.y * 0.66, -0.020, 0.080),
        .z = 0,
    };
    const rest = gap.add(gun);
    const neck = vec(joints[sk.neck].translation);
    const stem = vec(joints[head].translation).sub(neck);
    const chest = vec(joints[sk.chest].translation);
    const spine = neck.sub(chest);
    const keep = joints[head].rotation;

    ride.turn(sk, joints, sk.chest, cap(from(spine, spine.add(rest.scale(0.35))), 0.13));

    const left = rest.scale(0.65);

    ride.turn(sk, joints, sk.neck, cap(from(stem, stem.add(left)), 0.62));
    ride.turn(sk, joints, head, settle.mul(keep, settle.conj(joints[head].rotation)));

    return gun;
}

fn cap(q: Quat, most: f32) Quat {
    const v = settle.vectorOf(q);
    const n = @sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);

    if (n <= most) return q;

    return settle.quatOf(.{ v[0] * most / n, v[1] * most / n, v[2] * most / n });
}

fn from(a: Vec3, b: Vec3) Quat {
    const u = a.normalize();
    const v = b.normalize();
    const c = u.cross(v);
    const w = 1 + u.dot(v);
    const n = @sqrt(c.dot(c) + w * w);

    return .{ .x = c.x / n, .y = c.y / n, .z = c.z / n, .w = w / n };
}

fn part(q: Quat, k: f32) Quat {
    const v = settle.vectorOf(q);

    return settle.quatOf(.{ v[0] * k, v[1] * k, v[2] * k });
}

fn between(a: Quat, b: Quat, k: f32) Quat {
    return settle.mul(part(settle.mul(b, settle.conj(a)), k), a);
}

fn axis(x: f32, y: f32, z: f32, angle: f32) Quat {
    const s = @sin(angle * 0.5);

    return .{ .x = x * s, .y = y * s, .z = z * s, .w = @cos(angle * 0.5) };
}

fn vec(v: rl.Vector3) Vec3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn raw(v: Vec3) rl.Vector3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn mix(a: rl.Vector3, b: rl.Vector3, k: f32) rl.Vector3 {
    return .{ .x = lerp(a.x, b.x, k), .y = lerp(a.y, b.y, k), .z = lerp(a.z, b.z, k) };
}

fn lerp(a: f32, b: f32, k: f32) f32 {
    return a + (b - a) * k;
}
