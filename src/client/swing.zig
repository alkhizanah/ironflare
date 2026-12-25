const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const game_mod = @import("game.zig");
const tennis = @import("tennis.zig");
const mesh = @import("mesh.zig");
const ride = @import("ride.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;

pub const sweet: f32 = 0.415;

const meet_s: f32 = 0.05;
const follow_s: f32 = 0.17;
const rest_s: f32 = 0.42;
const shoulder: Vec3 = .{ .x = -0.19, .y = 1.45 };

pub const Act = struct {
    on: bool = false,
    hand: Vec3 = .{},
    blade: Vec3 = .{ .y = 1 },
    face: Vec3 = .{ .z = 1 },
    aim: ?Vec3 = null,
    pull: f32 = 0,
    off: Vec3 = .{},
    off_w: f32 = 0,
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    drop: f32 = 0,
    lift: f32 = 0,
    feet: [2]Vec3 = @splat(.{}),
    feet_w: [2]f32 = @splat(0),
    stretch: f32 = 0,
    look: f32 = 0,
};

const sweep_marks = 12;
const sweep_s: f32 = 0.085;

pub const Sweep = struct {
    tip: [sweep_marks]Vec3 = undefined,
    root: [sweep_marks]Vec3 = undefined,
    t: [sweep_marks]f32 = undefined,
    n: usize = 0,

    fn add(s: *Sweep, hand: Vec3, blade: Vec3, now: f32) void {
        if (s.n > 0 and (now < s.t[0] or now - s.t[0] > 0.12)) s.n = 0;
        if (s.n > 0 and now == s.t[0]) return;

        s.n = @min(s.n + 1, sweep_marks);

        var i = s.n - 1;

        while (i > 0) : (i -= 1) {
            s.tip[i] = s.tip[i - 1];
            s.root[i] = s.root[i - 1];
            s.t[i] = s.t[i - 1];
        }

        s.tip[0] = hand.add(blade.scale(sweet + 0.13));
        s.root[0] = hand.add(blade.scale(sweet - 0.13));
        s.t[0] = now;
    }

    pub fn alpha(s: *const Sweep, i: usize, now: f32) f32 {
        const age = (now - s.t[i]) / sweep_s;

        return if (age < 0 or age >= 1) 0 else (1 - age) * (1 - age);
    }
};

pub var sweeps: [tennis.slots]Sweep = @splat(.{});

pub fn swept(slot: usize, hand: Vec3, blade: Vec3, now: f32) void {
    const s = &tennis.state.swings[@min(slot, game_mod.you)];

    if (!tennis.active() or s.since() < -0.09 or s.since() > 0.13) return;

    sweeps[@min(slot, game_mod.you)].add(hand, blade, now);
}

const Key = struct {
    hand: Vec3,
    blade: Vec3,
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,

    fn mix(a: Key, b: Key, k: f32) Key {
        return .{
            .hand = a.hand.lerp(b.hand, k),
            .blade = a.blade.lerp(b.blade, k).normalize(),
            .yaw = std.math.lerp(a.yaw, b.yaw, k),
            .pitch = std.math.lerp(a.pitch, b.pitch, k),
            .roll = std.math.lerp(a.roll, b.roll, k),
        };
    }
};

const guard: Key = .{ .hand = .{ .x = -0.2, .y = 1.1, .z = 0.4 }, .blade = .{ .x = 0.22, .y = 0.72, .z = 0.6 }, .yaw = -0.12, .pitch = 0.2 };

const Set = struct { wound: Key, through: Vec3, past: Key };

fn setOf(s: tennis.Swing) Set {
    var set: Set = switch (s.stroke) {
        .overhead, .jump => .{
            .wound = .{ .hand = .{ .x = -0.42, .y = 1.62, .z = -0.16 }, .blade = .{ .x = 0.12, .y = -0.5, .z = -0.75 }, .yaw = -0.75, .pitch = -0.24, .roll = 0.12 },
            .through = .{ .x = -0.45, .y = 0.25, .z = -0.8 },
            .past = .{ .hand = .{ .x = 0.16, .y = 1.02, .z = 0.42 }, .blade = .{ .x = 0.5, .y = -0.72, .z = 0.3 }, .yaw = 0.5, .pitch = 0.42 },
        },
        .forehand => .{
            .wound = .{ .hand = .{ .x = -0.55, .y = 1.32, .z = -0.12 }, .blade = .{ .x = -0.3, .y = 0.6, .z = -0.7 }, .yaw = -0.6, .pitch = 0.08 },
            .through = .{ .x = -0.8, .y = 0.35, .z = 0.1 },
            .past = .{ .hand = .{ .x = 0.08, .y = 1.36, .z = 0.48 }, .blade = .{ .x = 0.78, .y = 0.3, .z = 0.3 }, .yaw = 0.35, .pitch = 0.2 },
        },
        .backhand => .{
            .wound = .{ .hand = .{ .x = 0.16, .y = 1.24, .z = 0.26 }, .blade = .{ .x = 0.7, .y = 0.35, .z = -0.45 }, .yaw = 0.75, .pitch = 0.12 },
            .through = .{ .x = 0.85, .y = 0.3, .z = 0.35 },
            .past = .{ .hand = .{ .x = -0.5, .y = 1.42, .z = 0.36 }, .blade = .{ .x = -0.75, .y = 0.45, .z = 0.35 }, .yaw = -0.2, .pitch = 0.12 },
        },
        .low_forehand => .{
            .wound = .{ .hand = .{ .x = -0.56, .y = 0.98, .z = -0.14 }, .blade = .{ .x = -0.3, .y = -0.05, .z = -0.9 }, .yaw = -0.5, .pitch = 0.4 },
            .through = .{ .x = -0.45, .y = -0.75, .z = -0.1 },
            .past = .{ .hand = .{ .x = 0.02, .y = 1.6, .z = 0.4 }, .blade = .{ .x = 0.3, .y = 0.9, .z = 0.05 }, .yaw = 0.3, .pitch = 0.16 },
        },
        .low_backhand => .{
            .wound = .{ .hand = .{ .x = 0.2, .y = 1.0, .z = 0.24 }, .blade = .{ .x = 0.75, .y = 0.05, .z = -0.5 }, .yaw = 0.7, .pitch = 0.42 },
            .through = .{ .x = 0.5, .y = -0.7, .z = 0.2 },
            .past = .{ .hand = .{ .x = -0.44, .y = 1.5, .z = 0.4 }, .blade = .{ .x = -0.45, .y = 0.85, .z = 0.2 }, .yaw = -0.15, .pitch = 0.16 },
        },
    };

    switch (s.button) {
        .smash => {
            set.past.pitch += 0.16;
            set.past.hand.y -= 0.12;
        },
        .drop => {
            const past: f32 = 0.85;
            const held: Key = .{ .hand = .{ .x = if (s.stroke == .backhand or s.stroke == .low_backhand) 0.02 else -0.22, .y = if (s.stroke == .overhead or s.stroke == .jump) 1.62 else 1.15, .z = 0.55 }, .blade = .{ .x = 0.05, .y = 0.55, .z = 0.8 }, .yaw = 0, .pitch = 0.2 };

            set.wound = set.wound.mix(guard, 0.3);
            set.past = set.past.mix(held, past);
        },
        .clear => set.past.hand.y += 0.1,
        .drive => {},
    }

    return set;
}

fn soft(t: f32) f32 {
    const k = math.clamp01(t);

    return k * k * (3 - 2 * k);
}

fn easing(t: f32) f32 {
    const k = 1 - math.clamp01(t);

    return 1 - k * k;
}

fn arched(a: Vec3, m: Vec3, b: Vec3, k: f32) Vec3 {
    const x = a.lerp(m, k);
    const y = m.lerp(b, k);

    return x.lerp(y, k).normalize();
}

fn meeting(at: Vec3, set: Set) Key {
    const high = at.y > 1.75;
    const low = at.y < 1.0;
    const root: Vec3 = if (high) .{ .x = shoulder.x, .y = 1.5, .z = 0.05 } else if (low) .{ .x = shoulder.x, .y = 1.15, .z = 0.2 } else .{ .x = shoulder.x * 0.6, .y = 1.3, .z = 0.1 };
    const way = at.sub(root);
    const lean: Vec3 = if (high) .{ .y = 0.5 } else if (low) .{ .y = 0.12, .z = 0.1 } else .{ .y = 0.42 };
    const blade = way.normalize().add(lean).normalize();

    return .{ .hand = at.sub(blade.scale(sweet)), .blade = blade, .yaw = std.math.lerp(set.wound.yaw, set.past.yaw, 0.55), .pitch = std.math.lerp(set.wound.pitch, set.past.pitch, 0.5), .roll = set.wound.roll * 0.6 };
}

pub fn keyed(s: tennis.Swing, at: Vec3, from: Key) Key {
    const set = setOf(s);
    const met = meeting(at, set);

    if (s.t < s.lead) {
        const k = s.t / s.lead;
        const back = @min(0.62, @max(0.35, 1 - 0.1 / s.lead));

        if (k < back) return from.mix(set.wound, soft(k / back));

        const w = (k - back) / (1 - back);
        const e = w * w * (1.6 - 0.6 * w);
        var key = set.wound.mix(met, e);

        key.blade = arched(set.wound.blade.normalize(), set.through.normalize(), met.blade, e);

        return key;
    }

    const gone = s.t - s.lead;

    if (gone < follow_s) return met.mix(set.past, easing(gone / follow_s));

    return set.past.mix(guard, soft((gone - follow_s) / (rest_s - follow_s)));
}

pub const guard_key = guard;

fn into(pos: Vec3, basis: Basis, scale: f32, p: Vec3) Vec3 {
    const d = p.sub(pos).scale(1 / scale);

    return .{ .x = d.dot(basis.x), .y = d.dot(basis.y), .z = d.dot(basis.z) };
}

fn bump(t: f32, from: f32, to: f32) f32 {
    if (t <= from or t >= to) return 0;

    return @sin((t - from) / (to - from) * std.math.pi);
}

pub fn actOf(g: *const Game, slot: usize, body: *const shared.movement.Player, pos: Vec3, basis: Basis, scale: f32) Act {
    if (!tennis.active()) return .{};

    const st = &tennis.state;
    const by: usize = if (slot < game_mod.you) slot else game_mod.you;
    const s = st.swings[by];
    const side = shared.team.of(@intCast(by));
    const pace = body.vel.flatLength();
    const still = 1 - math.clamp01((pace - 0.6) / 2.4);
    const at = into(pos, basis, scale, s.at);
    const reachable: Vec3 = .{ .x = std.math.clamp(at.x, -1.15, 0.95), .y = std.math.clamp(at.y, 0.2, 2.75), .z = std.math.clamp(at.z, 0.1, 1.35) };
    const sway = @sin(g.time * 3.1 + @as(f32, @floatFromInt(by)) * 1.7);
    var a: Act = .{ .on = true };
    var key = guard;

    key.hand.y += 0.012 * sway;

    if (s.shown()) {
        key = keyed(s, reachable, guard);

        if (@abs(s.t - s.lead) < meet_s and s.live) {
            a.aim = s.at;
            a.pull = 1 - @abs(s.t - s.lead) / meet_s;
        }
    }

    const wind = if (s.shown()) (if (s.t < s.lead) soft(s.t / @max(0.05, s.lead * 0.6)) else 1 - soft((s.t - s.lead) / 0.16)) else 0;
    const reachy = if (s.shown()) (if (s.t < s.lead) soft(s.t / s.lead) else 1 - soft((s.t - s.lead - 0.1) / 0.28)) else 0;
    const high = s.stroke == .overhead or s.stroke == .jump;
    const low = s.stroke == .low_forehand or s.stroke == .low_backhand;

    a.hand = key.hand;
    a.blade = key.blade;
    a.yaw = key.yaw;
    a.pitch = key.pitch;
    a.roll = key.roll;
    a.face = if (s.shown() and !s.met and s.t < s.lead) .{ .x = 0.1, .y = 0.05, .z = 1 } else .{ .z = 1 };
    a.off = (Vec3{ .x = 0.34, .y = 1.12, .z = 0.3 }).lerp(if (high) .{ .x = 0.3, .y = 2.0, .z = 0.36 } else .{ .x = 0.56, .y = 1.28, .z = 0.02 }, wind);
    a.off_w = 0.85;
    a.drop = 0.085 * still * (1 - wind * @as(f32, if (high) 0.7 else 0));

    const near: Vec3 = .{ .x = 0.27, .y = 0, .z = 0.1 };
    const far: Vec3 = .{ .x = -0.29, .y = 0, .z = -0.04 };

    a.feet = .{ near, far };
    a.feet_w = @splat(0.8 * still);
    a.stretch = if (s.live and !s.serve) reachy else 0;

    const incoming = st.phase == .rally and st.hitter != side;

    if (incoming and st.t < 0.24 and !s.shown()) a.lift = 0.07 * bump(st.t, 0, 0.24) * (0.4 + 0.6 * still);

    const air = pos.y - tennis.floorY(pos);

    if (air > 0.06) {
        const k = math.clamp01((air - 0.06) / 0.14);

        a.drop *= 1 - k;
        a.feet = .{ (Vec3{ .x = 0.15, .y = 0.06, .z = 0.16 }), (Vec3{ .x = -0.13, .y = 0.3, .z = -0.32 }) };
        a.feet_w = @splat(k);
    } else if (s.shown() and s.live and !s.serve and reachy > 0) {
        const stretch = math.clamp01(@as(f32, if (low) 0.9 else if (high) 0.35 else 0.55) + 0.2 * std.math.clamp(tennis.slid(by), 0, 2));
        const lead_x = std.math.clamp(reachable.x * 0.45, -0.4, 0.35) - 0.06;
        const front: Vec3 = .{ .x = lead_x, .z = (if (high) @as(f32, 0.1) else 0.34) + 0.34 * stretch, .y = 0.12 * bump(s.t, 0, s.lead) };
        const rear: Vec3 = .{ .x = 0.16, .z = -0.2 - 0.36 * stretch };

        a.feet = .{ rear, front };
        a.feet_w = @splat(reachy * (0.55 + 0.45 * stretch));
        a.drop = std.math.lerp(a.drop, if (low) 0.13 + 0.17 * stretch else if (high) 0.03 else 0.05 + 0.1 * stretch, reachy);
    }

    if (st.phase == .serve and tennis.servedBy(by) and !s.met) {
        a.off = into(pos, basis, scale, tennis.heldAt(g, by)).add(.{ .x = 0.02, .y = -0.05, .z = -0.04 });
        a.off_w = if (st.held) 1 else 0;

        if (!s.shown()) {
            a.hand = .{ .x = -0.42, .y = 0.98, .z = 0.02 };
            a.blade = .{ .x = -0.25, .y = -0.1, .z = -0.8 };
            a.yaw = -0.22;
        }
    }

    if (st.phase == .point) {
        const t = tennis.sincePoint();
        const k = soft((t - 0.3) / 0.25) * (1 - soft((t - 1.5) / 0.3));

        if (side == st.winner) {
            const pump = @sin(t * 11) * 0.06;

            a.hand = a.hand.lerp(.{ .x = -0.34, .y = 1.95 + pump, .z = 0.12 }, k);
            a.blade = a.blade.lerp(.{ .x = 0.1, .y = 1, .z = 0.05 }, k).normalize();
            a.off = a.off.lerp(.{ .x = 0.36, .y = 1.34 - pump, .z = 0.34 }, k);
            a.pitch = std.math.lerp(a.pitch, -0.08, k);
            a.lift = 0.05 * @abs(@sin(t * 5.5)) * k;
        } else {
            a.hand = a.hand.lerp(.{ .x = -0.32, .y = 0.82, .z = 0.16 }, k);
            a.blade = a.blade.lerp(.{ .x = -0.1, .y = -0.6, .z = 0.7 }, k).normalize();
            a.off = a.off.lerp(.{ .x = 0.27, .y = 0.84, .z = 0.1 }, k);
            a.pitch = std.math.lerp(a.pitch, 0.34, k);
            a.look = 0.35 * k;
        }
    }

    if (g.match_phase == .results) a.off_w = 0;

    return a;
}

fn span(a: rl.Vector3, b: rl.Vector3) f32 {
    const d: Vec3 = .{ .x = a.x - b.x, .y = a.y - b.y, .z = a.z - b.z };

    return d.length();
}

fn vec(p: Vec3) rl.Vector3 {
    return .{ .x = p.x, .y = p.y, .z = p.z };
}

fn quat(axis: rl.Vector3, angle: f32) rl.Quaternion {
    const s = @sin(angle * 0.5);

    return .{ .x = axis.x * s, .y = axis.y * s, .z = axis.z * s, .w = @cos(angle * 0.5) };
}

pub fn apply(sk: *const ride.Skeleton, bind: [*c]const rl.Transform, joints: []rl.Transform, a: Act) void {
    if (!a.on or !sk.ok) return;

    var feet: [2]rl.Vector3 = undefined;

    for (sk.legs, &feet, 0..) |leg, *foot, i| {
        const now = joints[leg.end].translation;
        const w = a.feet_w[i];
        const want = a.feet[i];
        const ground = bind[leg.end].translation.y;

        foot.* = .{ .x = std.math.lerp(now.x, want.x, w), .y = std.math.lerp(now.y, ground + want.y, w), .z = std.math.lerp(now.z, want.z, w) };
    }

    for (joints) |*j| j.translation.y -= a.drop;

    const bones = [3]usize{ sk.spine1, sk.spine2, sk.chest };

    for (bones, [3]f32{ 0.28, 0.34, 0.38 }) |bone, share| {
        ride.turn(sk, joints, bone, quat(.{ .x = 0, .y = 1, .z = 0 }, a.yaw * share));
        ride.turn(sk, joints, bone, quat(.{ .x = 1, .y = 0, .z = 0 }, a.pitch * share));
        ride.turn(sk, joints, bone, quat(.{ .x = 0, .y = 0, .z = 1 }, a.roll * share));
    }

    if (a.stretch > 0) {
        const arm = sk.arms[1];
        const root = joints[arm.root].translation;
        const long = 0.97 * (span(root, joints[arm.mid].translation) + span(joints[arm.mid].translation, joints[arm.end].translation));
        const want: Vec3 = .{ .x = a.hand.x - root.x, .y = a.hand.y - root.y, .z = a.hand.z - root.z };
        const over = want.length() - long;

        if (over > 0) {
            const step = want.normalize().scale(@min(over, 0.55) * a.stretch);

            for (joints) |*j| {
                j.translation.x += step.x;
                j.translation.y += step.y;
                j.translation.z += step.z;
            }

            for (&feet) |*foot| foot.y += @max(0, step.y - a.drop);
        }
    }

    ride.turn(sk, joints, sk.neck, quat(.{ .x = 0, .y = 1, .z = 0 }, -a.yaw * 0.8));
    ride.turn(sk, joints, sk.neck, quat(.{ .x = 1, .y = 0, .z = 0 }, a.look - a.pitch * 0.7));

    for (sk.legs, feet, 0..) |leg, foot, i| {
        const side: f32 = if (i == 0) 1 else -1;

        _ = leg;

        ride.placeFoot(sk, joints, i, foot, .{ .x = side * 0.28, .y = 0, .z = 1 }, false);
    }

    if (a.off_w > 0) {
        const now = joints[sk.arms[0].end].translation;
        const to: rl.Vector3 = .{ .x = std.math.lerp(now.x, a.off.x, a.off_w), .y = std.math.lerp(now.y, a.off.y, a.off_w), .z = std.math.lerp(now.z, a.off.z, a.off_w) };

        ride.hold(sk, joints, 0, to, .{ .x = 0.6, .y = -0.7, .z = -0.35 });
    }

    const blade = a.blade.normalize();
    const thumb = blade;
    const arm = a.hand.sub(shoulder).normalize().add(a.face.scale(0.45));
    const fingers = arm.sub(blade.scale(arm.dot(blade))).normalize();
    const high = a.hand.y > 1.55;

    ride.weaponHand(sk, joints, 1, vec(a.hand), if (high) .{ .x = -0.7, .y = -0.15, .z = -0.5 } else .{ .x = -0.55, .y = -0.8, .z = -0.3 }, vec(fingers), vec(thumb), .firing);

    if (a.lift > 0) for (joints) |*j| {
        j.translation.y += a.lift;
    };
}

test "swing: every stroke meets the grenade on the strings and never jumps" {
    for (std.enums.values(tennis.Stroke)) |stroke| {
        for (std.enums.values(tennis.Button)) |button| {
            for ([_]f32{ 0.12, 0.26, 0.4 }) |lead| {
                const at: Vec3 = switch (stroke) {
                    .overhead => .{ .x = -0.28, .y = 2.25, .z = 0.45 },
                    .jump => .{ .x = -0.24, .y = 2.35, .z = 0.4 },
                    .forehand => .{ .x = -0.8, .y = 1.35, .z = 0.5 },
                    .backhand => .{ .x = 0.68, .y = 1.35, .z = 0.55 },
                    .low_forehand => .{ .x = -0.55, .y = 0.6, .z = 1.0 },
                    .low_backhand => .{ .x = 0.5, .y = 0.6, .z = 1.0 },
                };
                var s: tennis.Swing = .{ .stroke = stroke, .button = button, .lead = lead, .live = true, .t = lead };
                const met = keyed(s, at, guard);

                try std.testing.expect(met.hand.add(met.blade.scale(sweet)).distance(at) < 0.001);

                s.t = 0;

                var was = guard.hand.add(guard.blade.normalize().scale(sweet));

                while (s.t < lead + rest_s) : (s.t += 1.0 / 240.0) {
                    const k = keyed(s, at, guard);
                    const now = k.hand.add(k.blade.scale(sweet));

                    try std.testing.expect(now.distance(was) < 0.24);
                    was = now;
                }
            }
        }
    }
}
