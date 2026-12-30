const std = @import("std");
const rl = @import("raylib");
const rm = @import("raymath");
const shared = @import("shared");
const ride = @import("ride.zig");
const settle = @import("settle.zig");

const Vec3 = shared.math.Vec3;
const Quat = rl.Quaternion;

const count = 15;
const hips = 0;
const neck = 1;
const crown = 2;
const shoulders = [2]usize{ 3, 4 };
const elbows = [2]usize{ 5, 6 };
const hands = [2]usize{ 7, 8 };
const sockets = [2]usize{ 9, 10 };
const knees = [2]usize{ 11, 12 };
const ankles = [2]usize{ 13, 14 };

const thick = [count]f32{ 0.12, 0.13, 0.10, 0.11, 0.11, 0.055, 0.055, 0.045, 0.045, 0.11, 0.11, 0.070, 0.070, 0.085, 0.085 };
const step_time: f32 = 1.0 / 90.0;
const gravity: f32 = -13.5;
const crown_up: f32 = 0.20;
const rounds = 7;

const Kind = enum { rod, apart, near };
const Link = struct { a: u8, b: u8, kind: Kind = .rod, part: f32 = 1 };

const links = [_]Link{
    .{ .a = 0, .b = 1 },                                .{ .a = 3, .b = 4 },                                .{ .a = 9, .b = 10 },
    .{ .a = 0, .b = 9 },                                .{ .a = 0, .b = 10 },                               .{ .a = 1, .b = 3 },
    .{ .a = 1, .b = 4 },                                .{ .a = 3, .b = 9, .kind = .apart, .part = 0.90 },  .{ .a = 4, .b = 10, .kind = .apart, .part = 0.90 },
    .{ .a = 3, .b = 10, .kind = .apart, .part = 0.93 }, .{ .a = 4, .b = 9, .kind = .apart, .part = 0.93 },  .{ .a = 0, .b = 3 },
    .{ .a = 0, .b = 4 },                                .{ .a = 1, .b = 2 },                                .{ .a = 0, .b = 2, .kind = .apart, .part = 0.90 },
    .{ .a = 2, .b = 3, .kind = .apart, .part = 0.80 },  .{ .a = 2, .b = 4, .kind = .apart, .part = 0.80 },  .{ .a = 3, .b = 5 },
    .{ .a = 4, .b = 6 },                                .{ .a = 5, .b = 7 },                                .{ .a = 6, .b = 8 },
    .{ .a = 9, .b = 11 },                               .{ .a = 10, .b = 12 },                              .{ .a = 11, .b = 13 },
    .{ .a = 12, .b = 14 },                              .{ .a = 1, .b = 11, .kind = .apart, .part = 0.86 }, .{ .a = 1, .b = 12, .kind = .apart, .part = 0.86 },
};
const torso_links = [2]usize{ links.len - 2, links.len - 1 };

pub const Fall = struct {
    phase: enum { up, armed, live, still } = .up,
    at: [count]Vec3 = undefined,
    old: [count]Vec3 = undefined,
    span: [links.len]f32 = undefined,
    shape: [count]Vec3 = undefined,
    ground: [count]f32 = @splat(0),
    push: Vec3 = .{},
    speed: Vec3 = .{},
    high: bool = false,
    time: f32 = 0,
    rest: f32 = 0,
    spare: f32 = 0,
    turn: usize = 0,
    from: [settle.most]Quat = undefined,
    bulk: f32 = 1,

    pub fn arm(f: *Fall, push: Vec3, speed: Vec3, high: bool) void {
        if (f.phase != .up) return;

        f.* = .{ .phase = .armed, .push = push, .speed = speed, .high = high };
    }

    pub fn seed(f: *Fall, sk: *const ride.Skeleton, head: usize, joints: []const rl.Transform, frame: Frame) void {
        const chest = sk.neck;

        f.at[hips] = frame.out(joints[sk.hips].translation);
        f.at[neck] = frame.out(joints[chest].translation);
        f.at[crown] = frame.out(joints[head].translation).add(frame.way(settle.turned(settle.mul(joints[head].rotation, settle.conj(frame.head)), .{ .x = 0, .y = crown_up, .z = 0.02 })).scale(frame.scale));

        for (0..2) |i| {
            f.at[shoulders[i]] = frame.out(joints[sk.arms[i].root].translation);
            f.at[elbows[i]] = frame.out(joints[sk.arms[i].mid].translation);
            f.at[hands[i]] = frame.out(joints[sk.arms[i].end].translation);
            f.at[sockets[i]] = frame.out(joints[sk.legs[i].root].translation);
            f.at[knees[i]] = frame.out(joints[sk.legs[i].mid].translation);
            f.at[ankles[i]] = frame.out(joints[sk.legs[i].end].translation);
        }

        for (joints, f.from[0..joints.len]) |j, *q| q.* = j.rotation;

        f.bulk = frame.bulk;
        f.begin(frame.floor);
    }

    fn begin(f: *Fall, floor: f32) void {
        for (&f.span, links) |*s, l| s.* = f.at[l.a].sub(f.at[l.b]).length();
        for (torso_links, knees) |l, knee| f.span[l] = f.at[neck].sub(f.at[hips]).length() + f.at[knee].sub(f.at[hips]).length();

        const base = f.at[hips];
        const thrown = f.push.y > 1;
        const weight: [count]f32 = if (thrown) .{ 0.85, 1.05, 1.1, 1.15, 0.9, 0.9, 0.7, 0.9, 0.6, 0.95, 0.8, 1.0, 0.8, 1.1, 0.75 } else .{ 0.42, 1.12, 1.25, 1.10, 1.10, 0.7, 0.7, 0.3, 0.3, 0.40, 0.40, 0.12, 0.12, 0, 0 };
        const side = f.at[shoulders[0]].sub(f.at[shoulders[1]]).normalize();

        for (&f.old, &f.shape, f.at, weight, 0..) |*o, *s, p, w, i| {
            const lash: f32 = if (f.high and i == crown) 1.7 else if (f.high and i == hips) 0.8 else 1;
            const wring = if (i == shoulders[0]) @as(f32, 0.16) else if (i == shoulders[1]) @as(f32, -0.10) else 0;
            const v = f.push.scale(w * lash).add(f.speed.scale(if (i >= 13) 0.2 else 0.52)).add(side.cross(.{ .y = 1 }).scale(wring * f.push.length() * 0.5));

            o.* = p.sub(v.scale(step_time));
            s.* = p.sub(base);
        }

        f.ground = @splat(floor);

        f.phase = .live;
        f.time = 0;
    }

    pub fn update(f: *Fall, dt: f32, probe: anytype) void {
        if (f.phase == .armed) f.time += dt;
        if (f.phase != .live) return;

        f.spare = @min(f.spare + dt, 0.06);

        while (f.spare >= step_time) : (f.spare -= step_time) {
            for (0..3) |_| {
                f.ground[f.turn] = probe.floor(f.at[f.turn]) orelse f.ground[f.turn];
                f.turn = (f.turn + 1) % count;
            }

            f.step();
        }

        for ([_]usize{ neck, crown, knees[0], knees[1] }) |i| {
            if (probe.wall(f.at[hips], f.at[i])) |hit| {
                f.old[i] = hit.sub(f.at[i].sub(f.old[i]).scale(0.2));
                f.at[i] = hit;
            }
        }

        var fastest: f32 = 0;

        for (f.at, f.old) |p, o| fastest = @max(fastest, p.sub(o).length() / step_time);

        f.time += dt;
        f.rest = if (fastest < 0.16) f.rest + dt else 0;

        if (f.rest > 0.25 or f.time > 4) f.phase = .still;
    }

    fn step(f: *Fall) void {
        const drag: f32 = if (f.time > 1.1) 0.955 else 0.992;

        for (&f.at, &f.old) |*p, *o| {
            const v = p.sub(o.*).scale(drag);

            o.* = p.*;
            p.* = p.add(v).add(.{ .y = gravity * step_time * step_time });
        }

        const shove = Vec3{ .x = f.push.x, .z = f.push.z };
        const press = 4.2 * @max(0, 1 - f.time / 0.9) * step_time * step_time;

        for (f.at[0..5], [5]f32{ 0.7, 1.2, 1.3, 1.2, 1.2 }) |*p, k| p.* = p.add(shove.scale(press * k));

        const brace = 0.22 * @max(0, 1 - f.time / 0.55);

        if (brace > 0) {
            const base = f.at[hips];

            for (&f.at, f.shape, 0..) |*p, s, i| {
                if (i == hips or i >= 13) continue;

                p.* = p.lerp(base.add(s), brace * @as(f32, if (i <= 4) 0.06 else if (i < 9) 0.05 else 1));
            }
        }

        for (0..rounds) |_| {
            for (links, f.span) |l, length| f.tie(l, length);

            f.limbs();
            f.land();
        }

        const quick: f32 = if (f.push.y > 1) 8 else 4.6;
        const rise: f32 = if (f.push.y > 1 and f.time < 0.3) 5 else 0.7;

        for (f.at, &f.old) |p, *o| {
            const v = p.sub(o.*);
            const speed = v.length() / step_time;

            if (speed > quick) o.* = p.sub(v.scale(quick / speed));

            o.y = @max(o.y, p.y - rise * step_time);
        }
    }

    fn tie(f: *Fall, l: Link, length: f32) void {
        const away = f.at[l.b].sub(f.at[l.a]);
        const now = @max(away.length(), 1e-4);
        const want = length * l.part;

        if (l.kind == .apart and now >= want) return;
        if (l.kind == .near and now <= want) return;

        const share: f32 = if (l.a <= 4 and l.b >= 5 and l.b < 9) 0.05 else if (l.a >= 9 and l.b >= 11) 0.38 else 0.5;
        const fix = away.scale((now - want) / now);

        f.at[l.a] = f.at[l.a].add(fix.scale(share));
        f.at[l.b] = f.at[l.b].sub(fix.scale(1 - share));
    }

    pub fn front(f: *const Fall, pair: [2]usize, up: Vec3) Vec3 {
        return f.at[pair[0]].sub(f.at[pair[1]]).cross(up).normalize();
    }

    fn nudge(f: *Fall, i: usize, by: Vec3) void {
        f.at[i] = f.at[i].add(by);
        f.old[i] = f.old[i].add(by);
    }

    fn limbs(f: *Fall) void {
        const up = f.at[neck].sub(f.at[hips]).normalize();
        const ahead = f.front(sockets, up);
        const chest = f.front(shoulders, up);
        const across = f.at[sockets[0]].sub(f.at[sockets[1]]).normalize();

        for (0..2) |i| {
            const side: f32 = if (i == 0) 1 else -1;

            f.bend(sockets[i], knees[i], ankles[i], ahead, 0.62 + 0.22 * std.math.clamp((f.time - 0.5) / 0.5, 0, 1));
            f.bend(shoulders[i], elbows[i], hands[i], chest.scale(-0.7).sub(up.scale(0.5)).normalize(), 0.45);

            const thigh = f.at[knees[i]].sub(f.at[sockets[i]]);
            const back = -thigh.dot(ahead) - 0.12;

            if (back > 0) f.nudge(knees[i], ahead.scale(back * 0.4));

            const over = 0.02 - thigh.dot(across) * side;

            if (over > 0) f.nudge(knees[i], across.scale(over * side * 0.4));

            const spread = thigh.dot(across) * side - 0.24;

            if (spread > 0) f.nudge(knees[i], across.scale(spread * side * 0.4).neg());

            for ([_]usize{ elbows[i], hands[i] }) |j| {
                const from = f.at[j].sub(f.at[hips]);
                const along = std.math.clamp(from.dot(up), 0, 0.5);
                const off = from.sub(up.scale(along));
                const gap = off.length();

                if (gap < 0.19 and gap > 1e-3) f.nudge(j, off.scale((0.19 - gap) / gap * 0.5));
            }
        }

        for ([_][2]usize{ knees, ankles }) |pair| {
            const gap = f.at[pair[0]].sub(f.at[pair[1]]);
            const far = gap.length();

            if (far < 0.17 and far > 1e-3) {
                const fix = gap.scale((0.17 - far) / far * 0.5);

                f.nudge(pair[0], fix);
                f.nudge(pair[1], fix.neg());
            }
        }

        const lift = f.at[crown].sub(f.at[neck]);
        const slack = up.scale(lift.dot(up)).sub(lift);
        const tilt = slack.length();

        if (tilt > 0.14) f.nudge(crown, slack.scale((tilt - 0.14) / tilt * 0.4));
    }

    fn bend(f: *Fall, a: usize, b: usize, c: usize, way: Vec3, least: f32) void {
        const line = f.at[c].sub(f.at[a]);
        const far = @max(line.length(), 1e-4);
        const u = line.scale(1 / far);
        const out = f.at[b].sub(f.at[a]);
        const joint = out.sub(u.scale(out.dot(u)));
        const wrong = 0.015 - joint.dot(way);

        if (wrong > 0) {
            f.nudge(b, way.scale(wrong * 0.5));
            f.nudge(a, way.scale(wrong * 0.12).neg());
            f.nudge(c, way.scale(wrong * 0.25).neg());
        }

        const short = (out.length() + f.at[c].sub(f.at[b]).length()) * least - far;

        if (short > 0) f.nudge(c, u.scale(short * 0.5));
    }

    fn land(f: *Fall) void {
        for (&f.at, &f.old, f.ground, thick) |*p, *o, floor, r| {
            const under = floor + r * f.bulk - p.y;

            if (under <= 0) continue;

            p.y += under;
            o.y = p.y - (p.y - o.y) * 0.1;

            const grip: f32 = 0.16;

            o.x += (p.x - o.x) * grip;
            o.z += (p.z - o.z) * grip;
        }
    }
};

pub const Frame = struct {
    pos: Vec3,
    x: Vec3,
    z: Vec3,
    scale: f32,
    bulk: f32 = 1,
    floor: f32,
    head: Quat,

    fn out(f: Frame, v: rl.Vector3) Vec3 {
        return f.pos.add(f.way(v).scale(f.scale));
    }

    fn way(f: Frame, v: rl.Vector3) Vec3 {
        return f.x.scale(v.x).add(.{ .y = v.y }).add(f.z.scale(v.z));
    }

    fn in(f: Frame, v: Vec3) Vec3 {
        const d = v.sub(f.pos).scale(1 / f.scale);

        return .{ .x = d.dot(f.x), .y = d.y, .z = d.dot(f.z) };
    }
};

pub fn apply(f: *const Fall, sk: *const ride.Skeleton, bind: [*c]const rl.Transform, head: usize, joints: []rl.Transform, frame: Frame) void {
    var at: [count]Vec3 = undefined;

    for (&at, f.at) |*a, p| a.* = frame.in(p);

    const up = at[neck].sub(at[hips]).normalize();
    const low = facing(at[sockets[0]].sub(at[sockets[1]]), up);
    const high = facing(at[shoulders[0]].sub(at[shoulders[1]]), up);
    const mid = at[sockets[0]].add(at[sockets[1]]).scale(0.5);
    const shift = mid.sub(vec(joints[sk.legs[0].root].translation).lerp(vec(joints[sk.legs[1].root].translation), 0.5));

    for (joints) |*j| j.translation = raw(vec(j.translation).add(shift));

    set(sk, bind, joints, sk.hips, low);

    const settled = mid.sub(vec(joints[sk.legs[0].root].translation).lerp(vec(joints[sk.legs[1].root].translation), 0.5));

    for (joints) |*j| j.translation = raw(vec(j.translation).add(settled));

    set(sk, bind, joints, sk.spine1, part(low, high, 0.33));
    set(sk, bind, joints, sk.spine2, part(low, high, 0.66));
    set(sk, bind, joints, sk.chest, high);

    const skull = at[crown].sub(at[neck]).normalize();
    const nod = settle.mul(swing(up, skull), high);

    set(sk, bind, joints, sk.neck, part(high, nod, 0.5));
    set(sk, bind, joints, head, nod);

    for (0..2) |i| {
        aim(sk, bind, joints, sk.arms[i], at[elbows[i]], at[hands[i]], high);
        aim(sk, bind, joints, sk.legs[i], at[knees[i]], at[ankles[i]], low);

        const shin = settle.mul(joints[sk.legs[i].mid].rotation, settle.conj(bind[sk.legs[i].mid].rotation));
        const flex: Quat = .{ .x = @sin(0.22), .y = 0, .z = 0, .w = @cos(0.22) };

        set(sk, bind, joints, sk.legs[i].end, settle.mul(shin, flex));
    }

    const fresh = 1 - f.time / 0.14;

    if (fresh <= 0) return;

    for (joints, f.from[0..joints.len]) |*j, q| j.rotation = part(j.rotation, q, fresh * fresh);
}

fn aim(sk: *const ride.Skeleton, bind: [*c]const rl.Transform, joints: []rl.Transform, limb: anytype, mid: Vec3, end: Vec3, body: Quat) void {
    const upper = vec(bind[limb.mid].translation).sub(vec(bind[limb.root].translation));
    const from = vec(settle.turned(body, raw(upper)));

    set(sk, bind, joints, limb.root, settle.mul(swing(from.normalize(), mid.sub(vec(joints[limb.root].translation)).normalize()), body));

    const now = vec(joints[limb.end].translation).sub(vec(joints[limb.mid].translation)).normalize();

    ride.turn(sk, joints, limb.mid, swing(now, end.sub(vec(joints[limb.mid].translation)).normalize()));
}

fn set(sk: *const ride.Skeleton, bind: [*c]const rl.Transform, joints: []rl.Transform, bone: usize, q: Quat) void {
    ride.turn(sk, joints, bone, settle.mul(settle.mul(q, bind[bone].rotation), settle.conj(joints[bone].rotation)));
}

fn facing(across: Vec3, up: Vec3) Quat {
    const z = across.cross(up).normalize();
    const x = up.cross(z);

    const q = rm.QuaternionFromMatrix(.{ .m0 = x.x, .m1 = x.y, .m2 = x.z, .m4 = up.x, .m5 = up.y, .m6 = up.z, .m8 = z.x, .m9 = z.y, .m10 = z.z, .m15 = 1 });

    return .{ .x = q.x, .y = q.y, .z = q.z, .w = q.w };
}

fn swing(a: Vec3, b: Vec3) Quat {
    const c = a.cross(b);
    const w = 1 + a.dot(b);

    if (w < 1e-4) return .{ .x = 0, .y = 0, .z = 1, .w = 0 };

    const n = @sqrt(c.dot(c) + w * w);

    return .{ .x = c.x / n, .y = c.y / n, .z = c.z / n, .w = w / n };
}

fn part(a: Quat, b: Quat, k: f32) Quat {
    const v = settle.vectorOf(settle.mul(b, settle.conj(a)));

    return settle.mul(settle.quatOf(.{ v[0] * k, v[1] * k, v[2] * k }), a);
}

fn vec(v: rl.Vector3) Vec3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn raw(v: Vec3) rl.Vector3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

test "a body falls the way it was pushed and comes to rest on the floor" {
    const Flat = struct {
        pub fn floor(_: @This(), _: Vec3) ?f32 {
            return 0;
        }

        pub fn wall(_: @This(), _: Vec3, _: Vec3) ?Vec3 {
            return null;
        }
    };
    const standing = [count]Vec3{
        .{ .y = 0.90 },                        .{ .y = 1.41 },                       .{ .y = 1.68 },                        .{ .x = 0.18, .y = 1.37 },
        .{ .x = -0.18, .y = 1.37 },            .{ .x = 0.24, .y = 1.12, .z = 0.05 }, .{ .x = -0.24, .y = 1.12, .z = 0.05 }, .{ .x = 0.10, .y = 1.15, .z = 0.30 },
        .{ .x = -0.10, .y = 1.15, .z = 0.30 }, .{ .x = 0.085, .y = 0.88 },           .{ .x = -0.085, .y = 0.88 },           .{ .x = 0.10, .y = 0.50, .z = 0.06 },
        .{ .x = -0.10, .y = 0.50, .z = 0.06 }, .{ .x = 0.10, .y = 0.10, .z = 0 },    .{ .x = -0.10, .y = 0.10, .z = 0 },
    };

    for ([_]Vec3{ .{ .z = 2.7 }, .{ .z = -2.7 }, .{ .x = 2.7 }, .{ .x = -2.7 }, .{ .x = 3, .y = 3, .z = 3 } }) |push| {
        var f: Fall = .{};

        f.arm(push, .{}, false);
        f.at = standing;
        f.begin(0);

        for (0..300) |_| f.update(1.0 / 60.0, Flat{});

        const moved = f.at[neck].sub(standing[neck]);

        try std.testing.expect(f.phase == .still);
        try std.testing.expect(moved.x * push.x + moved.z * push.z > 0.5);
        try std.testing.expect(moved.flatLength() < 6);
        try std.testing.expect(f.at[neck].y < 0.5 and f.at[hips].y < 0.45);

        for (f.at) |p| try std.testing.expect(p.y > -0.01);
        for (links[0..7], f.span[0..7]) |l, span| if (l.kind == .rod) try std.testing.expectApproxEqAbs(span, f.at[l.a].sub(f.at[l.b]).length(), 0.05);
    }
}
