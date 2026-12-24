const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const ride = @import("ride.zig");
const anim = @import("brawlanim.zig");
const fx_mod = @import("fx.zig");
const vehicleart = @import("vehicleart.zig");
const nitrofx = @import("nitrofx.zig");
const brawlart = @import("brawlart.zig");
const render = @import("render.zig");
const reload = @import("reload.zig");
const mesh = @import("mesh.zig");
const gunmag = @import("gunmag.zig");
const audio = @import("audio.zig");

const Vec3 = shared.math.Vec3;
const rules = shared.brawl;
const race = shared.race;
const vehicle = shared.vehicle;
const clamp01 = shared.math.clamp01;

const State = struct {
    move: rules.Move = .none,
    timer: f32 = 0,
    since: f32 = 1,
    fade: f32 = 0.1,
    from: ride.Overlay = .{},
    shown: ride.Overlay = .{},
    side: f32 = -1,
    stop: f32 = 0,
    lag: f32 = 0,
    react: ?anim.Id = null,
    react_t: f32 = 0,
    react_side: f32 = 1,
    held: f32 = 0,
    holder: usize = 0,
    press: f32 = 0,
    holder_side: f32 = 1,
    trail: [trail_len]Sample = @splat(.{}),
    trail_head: u8 = 0,
    swinging: bool = false,
    anchor: Vec3 = .{},
    barrel: Vec3 = .{ .z = 1 },
    gun: bool = false,
    mouth: Vec3 = .{},
    seen: f32 = 9,
    flash: f32 = 0,
    reload: f32 = 0,
    since_shot: f32 = 9,
    work: ?Work = null,
    look: usize = 0,
    shouldered: bool = false,
    smoke: f32 = 0,
    flat: [4]f32 = @splat(0),
    grind: [4]f32 = @splat(0),
    at: Vec3 = .{},
    origin: Vec3 = .{},
    chest: Vec3 = .{},
    turn: f32 = 0,
    body_age: f32 = 9,
    joints: [joint_count]Vec3 = @splat(.{}),
    wrap: Wrap = .{},
    elbow_fix: Vec3 = .{},
    neck_fix: Vec3 = .{},
    clear: ?[3]f32 = null,
};

const Sample = struct { hilt: Vec3 = .{}, tip: Vec3 = .{}, age: f32 = 9 };

const Spark = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, drift: Vec3 = .{}, life: f32 = 0, total: f32 = 1, hot: bool = true };

pub const joint_count = 11;
const joint_spine = 8;
const joint_neck = 9;
const joint_head = 10;
const upper_radius = 0.098;
const fore_radius = 0.076;
const hand_radius = 0.06;
const head_radius = 0.145;
const collar_radius = 0.085;
const chest_radius = 0.16;
const touch_slack = -0.016;
const trail_len = 14;
const near_range: f32 = 45;
const trail_life: f32 = 0.16;

const Bit = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, floor: f32 = 0, life: f32 = 0, size: f32 = 0.03, turn: f32 = 0, curl: f32 = 0 };

var bits: [48]Bit = @splat(.{});
var bit_head: usize = 0;
var shells: [rules.max_rockets]?[2]Vec3 = @splat(null);
var trail_due: f32 = 0;
var states: [rules.slots]State = @splat(.{});
var sparks: [160]Spark = @splat(.{});
var spark_head: usize = 0;
var clock: f32 = 0;
var ticks: usize = 0;

pub fn reset() void {
    states = @splat(.{});
    sparks = @splat(.{});
    spark_head = 0;
    bits = @splat(.{});
    shells = @splat(null);
    clock = 0;
}

fn smooth(k: f32) f32 {
    const c = clamp01(k);

    return c * c * (3 - 2 * c);
}

pub fn moveClip(field: *const rules.Field, slot: usize, f: rules.Fighter, t: f32) ?struct { id: anim.Id, t: f32 } {
    return switch (f.move) {
        .none => null,
        .swing => .{ .id = rules.swingClip(f.tool, f.heavy), .t = t },
        .kick => .{ .id = .kick, .t = t },
        .grab => if (f.target != rules.none and field.fighters[f.target].held_by == slot)
            .{ .id = .grab_hold, .t = @mod(t, rules.clipLength(.grab_hold)) }
        else if (t < rules.clipContact(.grab) + 0.12)
            .{ .id = .grab, .t = t }
        else
            .{ .id = .grab_miss, .t = t },
        .throw => .{ .id = .throw, .t = t },
        .block => .{ .id = .block, .t = t },
        .recoil => .{ .id = .blocked, .t = t },
        .slam => .{ .id = .slam, .t = t },
        .swap => null,
    };
}

fn aimAt(cars: []const vehicle.Vehicle, i: usize, j: usize) Vec3 {
    const rel = cars[j].pos.sub(cars[i].pos);
    const seat = cars[j].spec().seat - cars[i].spec().seat;

    return .{ .x = rel.dot(rules.lateral(cars[i])), .y = rel.y + seat + 0.02, .z = rel.dot(cars[i].forward()) - 0.12 };
}

fn reachFor(out: *ride.Overlay, near: usize, side: f32, target: Vec3, k: f32, grab: bool) void {
    const arm = &out.arms[near];
    const shoulder = Vec3{ .x = side * 0.18, .y = 0.12, .z = 0 };
    const to = target.sub(shoulder);

    if (to.x * side < 0.2) return;

    const toward = to.normalize();
    const want = shoulder.add(toward.scale(@min(to.length(), if (grab) @as(f32, 0.62) else 0.58)));

    arm.target = arm.target.lerp(want, k * (if (grab) @as(f32, 0.9) else 0.6));

    if (!grab) arm.grip = arm.grip.lerp(toward, k * 0.45).normalize();

    out.torso.y += std.math.clamp(std.math.atan2(toward.z, toward.x * side) * side, -0.5, 0.5) * k * -0.45;
}

pub fn body(slot: usize, look: usize, origin: Vec3, chest: Vec3, joints: [joint_count]Vec3) void {
    if (slot >= rules.slots) return;

    const s = &states[slot];

    s.look = look;

    for (&s.joints, joints) |*to, from| to.* = from.sub(s.at);

    s.origin = origin.sub(s.at);
    s.chest = chest.sub(s.at);
    s.body_age = 0;
}

const lock_neck = Vec3{ .x = 0.26, .y = -0.08, .z = 0.13 };

const Wrap = struct { neck: Vec3 = lock_neck, front: Vec3 = .{ .y = 0.1, .z = 0.995 } };

fn wrapAround(cars: []const vehicle.Vehicle, i: usize, j: usize) void {
    const a = &states[i];
    const b = &states[j];

    if (a.body_age > 0.2 or b.body_age > 0.2) return;

    const basis = vehicleart.bodyBasis(cars[i]);
    const neck = b.at.add(b.joints[joint_neck]);
    const spine = b.at.add(b.joints[joint_spine]);
    const rel = neck.sub(a.at.add(a.chest));
    const up = neck.sub(spine).normalize();
    const ahead = basis.z.sub(up.scale(basis.z.dot(up))).normalize();
    const local = Vec3{ .x = rel.dot(basis.x), .y = rel.dot(basis.y), .z = rel.dot(basis.z) };

    a.wrap = .{
        .neck = a.wrap.neck.lerp(local, 0.6),
        .front = a.wrap.front.lerp(.{ .x = ahead.dot(basis.x), .y = ahead.dot(basis.y), .z = ahead.dot(basis.z) }, 0.3).normalize(),
    };
}

const Capsule = struct { a: Vec3, b: Vec3, r: f32 };

const Gap = struct { deep: f32, normal: Vec3 };

fn nearest(p: Capsule, q: Capsule) Gap {
    const u = p.b.sub(p.a);
    const v = q.b.sub(q.a);
    const w = p.a.sub(q.a);
    const a = @max(u.dot(u), 1e-6);
    const e = @max(v.dot(v), 1e-6);
    const b = u.dot(v);
    const c = u.dot(w);
    const f = v.dot(w);
    const den = a * e - b * b;
    var k = if (den > 1e-6) clamp01((b * f - c * e) / den) else 0;
    var l = clamp01((b * k + f) / e);

    k = clamp01((b * l - c) / a);
    l = clamp01((b * k + f) / e);

    const d = p.a.add(u.scale(k)).sub(q.a.add(v.scale(l)));
    const far = d.length();

    return .{ .deep = p.r + q.r - far, .normal = if (far > 1e-4) d.scale(1 / far) else .{ .z = 1 } };
}

fn arms(s: *const State, side: f32) [3]Capsule {
    const k = anim.index(side) * 4;
    const sh = s.at.add(s.joints[k]);
    const el = s.at.add(s.joints[k + 1]);
    const wr = s.at.add(s.joints[k + 2]);
    const tip = wr.add(s.at.add(s.joints[k + 3]).sub(wr).scale(1.35));

    return .{
        .{ .a = sh.lerp(el, 0.25), .b = el, .r = upper_radius },
        .{ .a = el, .b = wr, .r = fore_radius },
        .{ .a = wr, .b = tip, .r = hand_radius },
    };
}

fn trunk(s: *const State) [3]Capsule {
    const spine = s.at.add(s.joints[joint_spine]);
    const neck = s.at.add(s.joints[joint_neck]);
    const head = s.at.add(s.joints[joint_head]);
    const up = head.sub(neck).normalize();
    const crown = head.add(up.scale(0.12));

    return .{
        .{ .a = crown, .b = crown, .r = head_radius },
        .{ .a = neck, .b = neck, .r = collar_radius },
        .{ .a = spine, .b = spine.lerp(neck, 0.58), .r = chest_radius },
    };
}

pub fn clearance(slot: usize) ?[3]f32 {
    return if (slot < rules.slots) states[slot].clear else null;
}

fn separate(cars: []const vehicle.Vehicle, i: usize, j: usize, dt: f32) void {
    const a = &states[i];
    const b = &states[j];

    if (a.body_age > 0.2 or b.body_age > 0.2) return;

    const mine = arms(a, a.side);
    const theirs = trunk(b);
    const basis = vehicleart.bodyBasis(cars[i]);
    const gain = @min(1, dt * 40);
    var worst: [3]f32 = @splat(-1);

    for (mine, 0..) |limb, k| {
        for (theirs, 0..) |part, n| {
            const gap = nearest(limb, part);

            worst[k] = @max(worst[k], gap.deep);

            const deep = gap.deep - touch_slack;

            if (deep <= 0) continue;

            const push = gap.normal.scale(deep * gain);
            const local = Vec3{ .x = push.dot(basis.x), .y = push.dot(basis.y), .z = push.dot(basis.z) };

            if (k == 0) a.elbow_fix = a.elbow_fix.add(local);
            if (n != 2) b.neck_fix = b.neck_fix.sub(push.scale(if (k == 0) 0.45 else 0.2));
        }
    }

    a.clear = .{ -worst[0], -worst[1], -worst[2] };
    const side = a.side;

    a.elbow_fix = limit(a.elbow_fix.scale(1 - dt * 0.4), 0.11);
    a.elbow_fix.y = std.math.clamp(a.elbow_fix.y, -0.03, 0.08);
    a.elbow_fix.x = side * @max(a.elbow_fix.x * side, 0);
    b.neck_fix = limit(b.neck_fix.scale(1 - dt * 0.4), 0.07);
    b.neck_fix.y = @min(b.neck_fix.y, 0.0);
}

fn limit(v: Vec3, most: f32) Vec3 {
    const n = v.length();

    return if (n > most) v.scale(most / n) else v;
}

fn yank(i: usize) f32 {
    const beat = clock * 5.2 + @as(f32, @floatFromInt(i));

    return @max(0, @sin(beat)) * @max(0, @sin(beat)) * 0.9 + @sin(beat * 3.1) * 0.1;
}

fn headlock(out: *ride.Overlay, s: *const State, i: usize, side: f32, press: f32, k: f32) void {
    const near = anim.index(side);
    const pull = yank(i) * (0.6 + press * 0.7);
    const arm = &out.arms[near];
    const shoulder = Vec3{ .x = side * 0.18, .y = 0.12, .z = -0.06 };
    const wrap = s.wrap;
    const across = Vec3{ .x = side };
    const front = wrap.front.scale(chest_radius + fore_radius + 0.045 - pull * 0.012);
    const middle = wrap.neck.add(front);
    const wrist = middle.sub(across.scale(0.15)).add(.{ .y = -0.015 });
    const elbow = middle.add(across.scale(0.17)).sub(wrap.front.scale(0.07)).add(.{ .y = 0.02 });
    const bend = elbow.sub(shoulder.lerp(wrist, 0.5)).add(s.elbow_fix.scale(3)).normalize();

    arm.target = arm.target.lerp(wrist.add(wrist.sub(shoulder).normalize().scale(0.07)), k);
    arm.pole = arm.pole.lerp(bend, k).normalize();
    arm.grip = arm.grip.lerp(.{ .y = 1, .z = 0.1 }, k).normalize();
    arm.weight = @max(arm.weight, k);
    arm.stretch = 1 + 0.32 * k;
    out.torso = out.torso.lerp(.{ .x = -0.03 - pull * 0.14, .y = side * (0.34 - pull * 0.08), .z = -side * (0.1 - pull * 0.07) }, k);
    out.head = .{ out.head[0] + (-side * (0.1 + pull * 0.2) - out.head[0]) * k, out.head[1] + (-0.18 - pull * 0.12 - out.head[1]) * k };
    out.tilt += (side * (0.5 + pull * 0.14) - out.tilt) * k;
    out.hips.x += (side * 0.05 - out.hips.x) * k;
    out.roll += (side * 0.1 - out.roll) * k;
}

fn trapped(s: *State, cars: []const vehicle.Vehicle, i: usize, holder: usize) void {
    const a = states[holder];
    const mine = states[i];

    if (a.body_age > 0.2 or mine.body_age > 0.2) return;

    const side = s.holder_side;
    const lock = a.side;
    const p = s.press;
    const pull = yank(holder) * (0.6 + p * 0.7);
    const from = vehicleart.bodyBasis(cars[holder]);
    const drop = std.math.clamp((cars[i].spec().seat - cars[holder].spec().seat) * 0.55, -0.18, 0.08);
    const neck = Vec3{ .x = lock * (lock_neck.x - pull * 0.03), .y = lock_neck.y + drop + pull * 0.008, .z = lock_neck.z - pull * 0.02 };
    const world = a.at.add(a.chest).add(from.x.scale(neck.x)).add(from.y.scale(neck.y)).add(from.z.scale(neck.z)).add(s.neck_fix);
    const rel = world.sub(mine.at.add(mine.origin));
    const to = vehicleart.bodyBasis(cars[i]);
    const local = struct {
        fn of(b: @TypeOf(to), v: Vec3) Vec3 {
            return .{ .x = v.dot(b.x), .y = v.dot(b.y), .z = v.dot(b.z) };
        }
    }.of;
    const h = s.held;
    const beat = clock * (14 + p * 8);
    const jerk = @sin(beat) * @max(0, @sin(clock * 4.7)) * (0.4 + p * 0.7);
    const kick = @max(0, @sin(clock * 7.3 + 1)) * (0.4 + p * 0.6);

    s.shown.neck = .{ .weight = h, .target = local(to, rel).add(.{ .x = jerk * 0.012, .y = jerk * 0.01 }) };
    s.shown.torso = s.shown.torso.lerp(.{ .x = 0.04, .y = side * 0.28 + jerk * 0.1, .z = 0 }, h);
    s.shown.head = .{ -side * (0.2 - jerk * 0.2) * h, (-0.25 - p * 0.2 + jerk * 0.14) * h };
    s.shown.tilt = -side * (0.14 + jerk * 0.08) * h;
    s.shown.roll = s.shown.roll * (1 - h) + side * 0.09 * h;

    const forearm = arms(&a, a.side)[1];
    const chest = mine.at.add(mine.chest);

    for (0..2) |k| {
        const near = k == anim.index(side);
        const on = forearm.a.lerp(forearm.b, if (near) 0.3 else 0.65);
        const forward = from.z.scale(0.85).add(from.y.scale(if (near) @as(f32, -0.1) else -0.6)).normalize();
        const outside = on.add(forward.scale(fore_radius + hand_radius * 0.9));
        const tug = jerk * (if (near) @as(f32, 0.02) else -0.02);

        s.shown.arms[k] = .{
            .weight = h,
            .target = local(to, outside.sub(chest)).add(.{ .x = tug, .y = -@abs(tug) }),
            .pole = .{ .x = if (k == 0) 0.7 else -0.7, .y = -1, .z = 0.1 },
            .grip = .{ .x = side, .y = 0.35, .z = 0.1 },
        };
        s.shown.legs[k] = .{
            .weight = h * (if (near) @as(f32, 0.2) else 0.75) * @min(1, kick * 1.4),
            .target = .{ .x = (if (k == 0) @as(f32, 0.26) else -0.26), .y = -0.36 + kick * 0.14, .z = 0.28 + jerk * 0.16 },
            .pole = .{ .x = if (k == 0) 0.5 else -0.5, .y = 0.5, .z = 1 },
        };
    }
}

pub fn update(field: *const rules.Field, cars: []const vehicle.Vehicle, ahead: f32, alpha: f32, dt: f32) void {
    clock += dt;
    ticks +%= 1;
    flights(field, alpha, dt);
    drift(dt);

    for (&states, 0..) |*s, i| {
        if (i >= cars.len) break;

        s.at = cars[i].prev.lerp(cars[i].pos, alpha);
        s.body_age += dt;

        if (i >= field.fighters.len) continue;

        const f = field.fighters[i];
        const spinup = if (f.tool.gun()) rules.gunSpec(f.tool).spinup else 0;

        if (spinup > 0) s.turn = @mod(s.turn + @import("game.zig").turn_rate * dt * f.spin / spinup, std.math.tau);
    }

    for (&sparks) |*p| {
        if (p.life <= 0) continue;

        p.life -= dt;
        p.vel.y -= 9 * dt;
        p.pos = p.pos.add(p.vel.scale(dt));
    }

    for (&states, 0..) |*s, i| {
        if (i >= cars.len) break;

        const f = field.fighters[i];
        const far = cars[i].pos.distance(cars[race.player_slot].pos) > near_range;

        for (&s.trail) |*sample| sample.age += dt;

        s.flash = @max(0, s.flash - dt);
        s.seen += dt;
        s.since_shot += dt;

        if (!far and !f.out and cars[i].alive()) {
            damaged(s, cars[i], f, dt);
            tyres(s, cars[i], i, dt);
        }

        if (s.stop > 0) {
            s.stop -= dt;
            s.lag += dt;
        } else {
            s.lag = @max(0, s.lag - dt * 0.8);
        }

        const restarted = f.move == s.move and f.timer < s.timer - 0.05;
        const gun = f.tool.gun() and cars[i].twoWheeled();
        const reloading = f.reload > 0;

        if (f.move != s.move or restarted or gun != s.gun or reloading != (s.reload > 0)) {
            s.from = s.shown;
            s.since = 0;
            s.fade = if (f.move == .recoil) 0.03 else if (f.move != .none) 0.07 else 0.14;
            s.move = f.move;
            s.gun = gun;
        }

        s.reload = f.reload;

        s.timer = f.timer;
        s.since += dt;

        if (f.move == .swing or f.move == .grab or f.move == .throw or f.move == .kick or f.move == .block) s.side = f.side;

        if (far and (ticks + i) % 3 != 0) continue;

        s.work = null;

        var out: ride.Overlay = .{};
        var t = @max(0, f.timer + (if (f.charging()) 0 else ahead) - s.lag);

        s.swinging = false;

        if (!f.out and cars[i].twoWheeled() and (gun or f.move == .swap)) {
            out = shooting(s, cars, i, f, t);
        } else if (!f.out) {
            if (s.stop > 0 and (f.move == .swing or f.move == .kick or f.move == .throw) and f.timer >= f.contactAt()) t = f.contactAt();

            if (moveClip(field, i, f, t)) |c| {
                const frame = anim.frameOf(c.id, c.t);

                out = anim.overlay(frame, f.side);

                const contact = rules.clipContact(c.id);
                const near = anim.index(f.side);

                if (f.move == .swing) {
                    s.swinging = t > contact - 0.13 and t < contact + 0.22;

                    if (f.charging()) {
                        const deep = smooth(f.charge / 0.35);

                        out.torso.y += -f.side * 0.16 * deep + @sin(clock * 31) * 0.012 * deep;
                        out.torso.z += f.side * 0.07 * deep;
                        out.arms[near].target.y += @sin(clock * 27) * 0.008 * deep;
                    }
                }

                if (f.target != rules.none and f.target < cars.len) {
                    const target = aimAt(cars, i, f.target);

                    switch (f.move) {
                        .swing => reachFor(&out, near, f.side, target, smooth(1 - @abs(t - contact) / 0.14), f.tool == .fists and !f.heavy),
                        .grab => if (c.id == .grab_hold) headlock(&out, s, i, f.side, shared.math.clamp01(f.timer / rules.grab_time), 1) else if (c.id == .grab) reachFor(&out, near, f.side, target.add(.{ .y = 0.1 }), smooth(t / @max(contact, 0.01)), true),
                        .slam => headlock(&out, s, i, f.side, 1, smooth(1 - t / (contact * 0.75))),
                        .throw => headlock(&out, s, i, f.side, 1, smooth(1 - t / (contact * 0.8))),
                        else => {},
                    }
                }
            }
        }

        const k = smooth(s.since / s.fade);

        s.shown = if (k >= 1) out else anim.blend(s.from, out, k);

        if (s.react) |id| {
            if (s.stop <= 0) s.react_t += dt;

            s.shown = anim.add(s.shown, anim.overlay(anim.frameOf(id, s.react_t), s.react_side));

            if (s.react_t >= rules.clipLength(id) or f.out) s.react = null;
        }

        if (f.held_by != rules.none) s.holder = f.held_by;

        if (f.held_by != rules.none and f.held_by < cars.len) s.holder_side = if (cars[f.held_by].pos.sub(cars[i].pos).dot(rules.lateral(cars[i])) >= 0) 1 else -1;

        s.held += ((if (f.held_by != rules.none) @as(f32, 1) else 0) - s.held) * @min(1, dt * 12);

        const press: f32 = if (f.held_by != rules.none) shared.math.clamp01(field.fighters[f.held_by].timer / rules.grab_time) else 0;

        if (f.held_by != rules.none) s.press = press;

        if (s.held > 0.01 and s.holder < cars.len) trapped(s, cars, i, s.holder);

        if (field.holding(i)) {
            wrapAround(cars, i, f.target);
            separate(cars, i, f.target, dt);
        } else if (f.move != .grab) {
            s.wrap = .{};
            s.elbow_fix = .{};
            s.clear = null;
        }

        if (f.held_by == rules.none and s.held < 0.01) s.neck_fix = .{};
    }
}

fn shooting(s: *State, cars: []const vehicle.Vehicle, i: usize, f: rules.Fighter, t: f32) ride.Overlay {
    if (!f.tool.gun()) return anim.overlay(anim.frameOf(.gun_holster, t), s.side);

    const gun = rules.gunSpec(f.tool);
    const job = reloadJob(f);

    s.shouldered = gun.pose == .shoulder;

    if (gun.pose == .shoulder) s.side = -1;

    var want = Vec3{ .x = s.side * 0.12, .y = 0, .z = 1 };

    if (f.lock != rules.none and f.lock < cars.len) {
        want = if (f.wheel != rules.no_wheel) wheelAim(cars, i, f.lock, f.wheel) else aimAt(cars, i, f.lock);

        if (@abs(want.x) > 0.6 and gun.pose != .shoulder and f.reload <= 0) s.side = if (want.x >= 0) 1 else -1;
    }

    const near = anim.index(s.side);
    const shoulder = Vec3{ .x = s.side * 0.18, .y = 0.12, .z = 0 };
    const carry: Vec3, const reach: f32, const pole: Vec3, const across: f32 = switch (gun.pose) {
        .hand => .{ .{}, 0.52, .{ .x = s.side * 0.5, .y = -0.85, .z = -0.15 }, -0.45 },
        .braced => .{ .{ .x = s.side * 0.25, .y = -0.27 }, 0.36, .{ .x = s.side * 0.8, .y = -0.55, .z = -0.25 }, -0.18 },
        .shoulder => .{ .{}, 0, .{ .x = -0.45, .y = -1, .z = -0.1 }, -0.35 },
    };
    var dir = want.sub(shoulder.add(carry)).normalize();

    if (gun.pose == .shoulder) dir = dir.add(.{ .y = 0.05 }).normalize();

    if (dir.x * s.side < across) dir = (Vec3{ .x = s.side * across, .y = dir.y, .z = dir.z }).normalize();

    s.barrel = s.barrel.lerp(dir, 0.35).normalize();

    const base = anim.frameOf(.gun_draw, rules.draw_time);
    var frame = base;

    if (f.move == .swap) {
        frame = anim.frameOf(.gun_draw, t);
    } else if (f.reload > 0) {
        frame = base;
    } else if (s.since_shot < rules.clipLength(.gun_fire)) {
        frame = anim.frameOf(.gun_fire, s.since_shot);
    }

    var out = anim.overlay(frame, s.side);
    const settled: f32 = if (f.move == .swap) smooth(t / rules.draw_time) else 1;

    if (settled > 0) {
        const heft = std.math.clamp(0.35 + gun.wobble * 8, 0.5, 2.6);
        const arm = &out.arms[near];
        const kick = arm.target.sub(.{ .x = base[shared.brawlclips.at_hand] * s.side, .y = base[shared.brawlclips.at_hand + 1], .z = base[shared.brawlclips.at_hand + 2] }).scale(heft);
        const aimed = if (gun.pose == .shoulder) mountedGrip(s, cars[i], f.tool, shoulder).add(kick.scale(0.4)) else shoulder.add(carry).add(s.barrel.scale(reach)).add(kick);
        const up = Vec3{ .y = 1 };
        const grip_up = up.sub(s.barrel.scale(s.barrel.y)).normalize();
        const turn = std.math.atan2(s.barrel.x, s.barrel.z);
        const punch = if (gun.wobble > 0.1) @max(0, 1 - s.since_shot / 0.25) * (heft - 0.8) else 0;

        arm.target = arm.target.lerp(aimed, settled);
        arm.grip = arm.grip.lerp(grip_up, settled).normalize();
        arm.pole = pole;
        out.torso.y = std.math.clamp(turn * (if (gun.pose == .hand) @as(f32, 0.34) else 0.42), -0.55, 0.55) * settled;
        out.torso.x -= punch * 0.1 * settled;
        out.tilt += (if (gun.pose == .shoulder) @as(f32, 0.1) else 0) * settled;
        out.head[0] = std.math.clamp(turn * 0.6, -0.9, 0.9) * settled;

        if (job) |j| handle(s, cars[i], f.tool, j, &out, near, aimed);
    }

    return out;
}

pub const Job = struct { kind: reload.Kind, pose: reload.Pose, hold: f32 };

pub const Work = struct { job: Job, origin: Vec3, basis: mesh.Basis, fixed: bool };

pub fn reloadJob(f: rules.Fighter) ?Job {
    if (!f.tool.gun() or f.out) return null;

    const weapon = f.tool.weapon();
    const spec = shared.weapons.specs[weapon];
    const stats = rules.gunSpec(f.tool);

    if (f.reload > 0) {
        const t = clamp01(1 - f.reload / stats.reload);
        const kind = reload.kind(spec, gunmag.found[weapon]);

        return .{ .kind = kind, .pose = reload.sample(kind, t, f.mags[weapon] == 0, stats.mag -| f.mags[weapon]), .hold = smooth(@min(t, 1 - t) / 0.12) };
    }

    if (!reload.boltAction(spec) or f.shot <= 0.001 or f.mags[weapon] == 0) return null;

    return .{ .kind = .bolt, .pose = reload.sample(.bolt, clamp01(1 - f.shot / stats.interval), false, 0), .hold = 0 };
}

fn handle(s: *State, car: vehicle.Vehicle, tool: rules.Tool, job: Job, out: *ride.Overlay, near: usize, aimed: Vec3) void {
    const art = brawlart.guns orelse return;
    const weapon = tool.weapon();
    const mounted = rules.gunSpec(tool).pose == .shoulder;
    const hold = if (mounted) 0 else job.hold;
    const dir = s.barrel.lerp((Vec3{ .x = -s.side * 0.3, .y = 0.42, .z = 0.86 }).normalize(), hold).normalize();
    var pivot = aimed.lerp(.{ .x = s.side * 0.27, .y = -0.06, .z = 0.3 }, hold);
    var held: render.Held = undefined;

    if (mounted) {
        const mount = render.shoulderGun(art.arts, weapon, s.look, shoulderOf(s, car, .{ .x = -0.18, .y = 0.12 }), .{ .x = -1 }, s.barrel);

        held = mount.held;
        pivot = mount.grip;
    } else {
        held = render.seatedGun(art.arts, weapon, pivot, mesh.Basis.facing(dir));
    }

    var offset = render.seatedOffset(job.pose.gun, mounted);

    if (!mounted) {
        offset.x *= -s.side;
        offset.yaw *= -s.side;
        offset.roll *= -s.side;
        offset.cant *= -s.side;
        offset.tip *= -s.side;
        out.torso.y *= 1 - hold;
        out.head[0] *= 1 - hold;
    }

    const from = held;

    held = render.offsetGun(held, pivot, dir, offset);

    const moved = pivot.sub(from.origin);
    const held_at = held.origin.add(held.basis.x.scale(moved.dot(from.basis.x))).add(held.basis.y.scale(moved.dot(from.basis.y))).add(held.basis.z.scale(moved.dot(from.basis.z)));
    const arm = &out.arms[near];

    arm.target = held_at;
    arm.weight = 1;
    s.work = .{ .job = job, .origin = held.origin, .basis = held.basis, .fixed = mounted };

    const reach = smooth(job.pose.hand);

    if (reach <= 0.001) return;

    const free = 1 - near;
    const shoulder = Vec3{ .x = if (free == anim.index(1)) 0.18 else -0.18, .y = 0.12 };
    const palm = render.reloadPalm(art.arts, weapon, held, job.kind, job.pose);
    const stretch = palm.sub(shoulder);
    const far = stretch.length();
    const target = if (far > 0.62) shoulder.add(stretch.scale(0.62 / far)) else palm;

    out.arms[free] = .{ .weight = reach, .target = target, .pole = .{ .x = if (shoulder.x > 0) 0.7 else -0.7, .y = -0.75, .z = -0.15 }, .grip = held.basis.y };
    out.head[1] += 0.24 * reach;
}

pub fn barrelTurn(slot: usize) f32 {
    return if (slot < states.len) states[slot].turn else 0;
}

pub fn work(slot: usize) ?Work {
    return if (slot < rules.slots) states[slot].work else null;
}

fn shoulderOf(s: *const State, car: vehicle.Vehicle, fallback: Vec3) Vec3 {
    if (s.body_age >= 0.3) return fallback;

    const basis = vehicleart.bodyBasis(car);
    const rel = s.joints[anim.index(-1) * 4].sub(s.chest);

    return .{ .x = rel.dot(basis.x), .y = rel.dot(basis.y), .z = rel.dot(basis.z) };
}

fn mountedGrip(s: *const State, car: vehicle.Vehicle, tool: rules.Tool, fallback: Vec3) Vec3 {
    const arms_art = brawlart.guns orelse return fallback;
    const mount = render.shoulderGun(arms_art.arts, tool.weapon(), s.look, shoulderOf(s, car, fallback), .{ .x = -1 }, s.barrel);

    return mount.grip.sub(s.barrel.scale(0.05));
}

fn wheelAim(cars: []const vehicle.Vehicle, i: usize, j: usize, w: u8) Vec3 {
    const rel = cars[j].wheelAt(w).sub(cars[i].pos);

    return .{ .x = rel.dot(rules.lateral(cars[i])), .y = rel.y - cars[i].spec().seat - 0.55, .z = rel.dot(cars[i].forward()) };
}

pub fn recoil(slot: usize) void {
    if (slot < rules.slots) states[slot].since_shot = 0;
}

fn damaged(s: *State, car: vehicle.Vehicle, f: rules.Fighter, dt: f32) void {
    if (f.hull > 0.5) return;

    s.smoke += dt;

    if (s.smoke < 0.085) return;

    s.smoke = 0;

    const spec = car.spec();
    const at = car.pos.add(car.forward().scale(if (car.twoWheeled()) 0.2 else spec.length * 0.32)).add(.{ .y = if (car.twoWheeled()) 0.62 else spec.height * 0.62 });

    nitrofx.damage(at, car.forward().scale(car.speed * 0.55).add(.{ .y = 1.2 }), 1 - f.hull);
}

fn tyres(s: *State, car: vehicle.Vehicle, slot: usize, dt: f32) void {
    for (0..car.wheelCount()) |w| {
        const left = car.flat[w];
        const before = s.flat[w];

        s.flat[w] = left;

        if (before > 0.28 and left <= 0.28) {
            audio.reinflate(car.wheelAt(w), slot == race.player_slot);
            burst(car.wheelAt(w), car.forward().scale(car.speed * 0.8).add(.{ .y = 1 }), 8, false, @intCast(ticks * 8 + slot + w));
        }

        if (left <= 0.28 or @abs(car.speed) < 4) continue;

        s.grind[w] += dt;

        if (s.grind[w] < 0.05) continue;

        s.grind[w] = 0;

        const hub = car.wheelAt(w);
        const touch = Vec3{ .x = hub.x, .y = car.pos.y + 0.05, .z = hub.z };
        const flung = car.forward().scale(car.speed * 0.82);
        const seed: u32 = @intCast((ticks * 31 + slot * 7 + w) & 0xFFFFFF);

        if (ticks % 2 == 0) burst(touch, flung.add(.{ .y = 1.4 }), 3, true, seed);

        const side = car.right().scale(@as(f32, if (w % 2 == 0) -1 else 1) * (0.8 + scatter(seed, 1) * 1.6));

        bits[bit_head] = .{ .pos = touch.add(.{ .y = 0.1 }), .vel = flung.scale(0.65 + scatter(seed, 2) * 0.25).add(side).add(.{ .y = 1.5 + scatter(seed, 3) * 2 }), .floor = car.pos.y + 0.02, .life = 0.7, .size = 0.03 + scatter(seed, 4) * 0.028, .turn = scatter(seed, 5) * std.math.tau, .curl = scatter(seed, 6) * 0.7 - 0.35 };
        bit_head = (bit_head + 1) % bits.len;
    }
}

fn scatter(seed: u32, k: u32) f32 {
    var x = seed *% 0x9E3779B1 ^ k *% 0x85EBCA77;

    x ^= x >> 15;
    x *%= 0x2C1B3C6D;
    x ^= x >> 13;

    return @as(f32, @floatFromInt(x & 0xFFFF)) / 65535.0;
}

fn flights(field: *const rules.Field, alpha: f32, dt: f32) void {
    trail_due += dt;

    const puff = trail_due >= 0.016;

    if (puff) trail_due = 0;

    for (field.rockets, &shells) |r, *shell| {
        if (!r.active) {
            shell.* = null;

            continue;
        }

        const at = r.prev.lerp(r.pos, clamp01(alpha));
        const dir = r.vel.normalize();

        shell.* = .{ at, dir };

        if (!puff) continue;

        nitrofx.damage(at.sub(dir.scale(0.6)), dir.scale(2), 0.6);
        burst(at.sub(dir.scale(0.45)), r.vel.scale(0.7), 2, true, @intCast(ticks & 0xFFFFFF));
    }
}

fn drift(dt: f32) void {
    for (&bits) |*b| {
        if (b.life <= 0) continue;

        b.life -= dt;
        b.vel.y -= 14 * dt;
        b.pos = b.pos.add(b.vel.scale(dt));

        if (b.pos.y > b.floor) continue;

        b.pos.y = b.floor;
        b.vel = .{ .x = b.vel.x * 0.55, .y = -b.vel.y * 0.35, .z = b.vel.z * 0.55 };
    }
}

pub fn react(slot: usize, id: anim.Id, side: f32) void {
    if (slot >= rules.slots) return;

    const s = &states[slot];

    s.react = id;
    s.react_t = 0;
    s.react_side = side;
}

pub fn hitStop(slot: usize, time: f32) void {
    if (slot < rules.slots) states[slot].stop = @max(states[slot].stop, time);
}

pub fn burst(at: Vec3, along: Vec3, count: u8, hot: bool, seed: u32) void {
    var x = seed *% 0x9E3779B1 +% 0x7F4A7C15;

    for (0..count) |_| {
        var r: [4]f32 = undefined;

        for (&r) |*v| {
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            v.* = @as(f32, @floatFromInt(x & 0xFFFF)) / 65535.0;
        }

        const spread = Vec3{ .x = r[0] * 2 - 1, .y = r[1] * 1.4 - 0.2, .z = r[2] * 2 - 1 };
        const total = 0.14 + r[3] * 0.24;

        sparks[spark_head] = .{ .pos = at, .vel = spread.scale(3 + r[3] * 4).add(along), .drift = along, .life = total, .total = total, .hot = hot };
        spark_head = (spark_head + 1) % sparks.len;
    }

    sparks[spark_head] = .{ .pos = at, .vel = along, .drift = along.sub(.{ .y = 5 }), .life = 0.09, .total = 0.09, .hot = hot };
    spark_head = (spark_head + 1) % sparks.len;
}

pub fn posed(slot: usize, base: ride.Targets) ride.Targets {
    if (slot >= rules.slots) return base;

    var t = base;

    t.act = states[slot].shown;

    for (0..2) |i| {
        const k = t.act.legs[i].weight;

        t.toes[i] *= 1 - k;
    }

    return t;
}

pub fn attacking(slot: usize) bool {
    return slot < rules.slots and states[slot].move != .none;
}

pub fn tangled(slot: usize) bool {
    if (slot >= rules.slots) return false;

    const s = &states[slot];

    return s.held > 0.3 or s.move == .grab or s.move == .slam or s.move == .throw;
}

pub fn barrel(slot: usize) Vec3 {
    if (slot >= rules.slots) return .{ .z = 1 };

    const s = &states[slot];

    return s.barrel;
}

pub fn muzzle(slot: usize, at: Vec3, anchor: Vec3) void {
    if (slot >= rules.slots) return;

    states[slot].mouth = at.sub(anchor);
    states[slot].anchor = anchor;
    states[slot].seen = 0;
}

pub fn fired(slot: usize) ?Vec3 {
    if (slot >= rules.slots or states[slot].seen > 0.1) return null;

    states[slot].flash = 0.05;

    return states[slot].anchor.add(states[slot].mouth);
}

pub fn roll(slot: usize) f32 {
    return if (slot < rules.slots) states[slot].shown.roll else 0;
}

pub const Grip = struct { hand: usize, held: bool, dir: Vec3, side: f32 };

pub fn grip(slot: usize) Grip {
    const s = &states[slot];
    const near = anim.index(s.side);
    const arm = s.shown.arms[near];
    const armed = s.move == .swing or s.move == .recoil or s.move == .block or s.move == .kick;
    const out = (armed or s.gun) and arm.weight > 0.45;

    return .{ .hand = near, .held = out, .dir = arm.grip, .side = s.side };
}

pub fn track(slot: usize, anchor: Vec3, world_hilt: Vec3, world_tip: Vec3) void {
    const s = &states[slot];

    s.anchor = anchor;

    if (!s.swinging or s.stop > 0) return;

    const hilt = world_hilt.sub(anchor);
    const tip = world_tip.sub(anchor);

    const last = s.trail[(s.trail_head + trail_len - 1) % trail_len];

    if (last.age < 0.008) return;

    if (last.age < trail_life and last.tip.distance(tip) > 0.12) {
        s.trail[s.trail_head] = .{ .hilt = last.hilt.lerp(hilt, 0.5), .tip = bowed(last, hilt, tip), .age = last.age * 0.5 };
        s.trail_head = @intCast((s.trail_head + 1) % trail_len);
    }

    s.trail[s.trail_head] = .{ .hilt = hilt, .tip = tip, .age = 0 };
    s.trail_head = @intCast((s.trail_head + 1) % trail_len);
}

fn bowed(last: Sample, hilt: Vec3, tip: Vec3) Vec3 {
    const mid_hilt = last.hilt.lerp(hilt, 0.5);
    const mid = last.tip.lerp(tip, 0.5);
    const length = (last.tip.distance(last.hilt) + tip.distance(hilt)) * 0.5;
    const out = mid.sub(mid_hilt);

    return if (out.length() < 0.05) mid else mid_hilt.add(out.normalize().scale(length));
}

fn corner(p: Vec3, alpha: f32, u: f32, v: f32, color: [3]u8) void {
    rlgl.rlColor4ub(color[0], color[1], color[2], @intFromFloat(clamp01(alpha) * 255));
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

pub fn draw(soft: rl.Texture2D, view: fx_mod.View) void {
    rlgl.rlDrawRenderBatchActive();
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlSetTexture(soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (&states) |*s| {
        for (0..trail_len - 1) |k| {
            const a = s.trail[(s.trail_head + k) % trail_len];
            const b = s.trail[(s.trail_head + k + 1) % trail_len];

            if (a.age >= trail_life or b.age >= trail_life or a.age < b.age) continue;

            const fa = (1 - a.age / trail_life) * 0.62;
            const fb = (1 - b.age / trail_life) * 0.62;

            const at = s.anchor;

            corner(at.add(a.hilt.lerp(a.tip, 0.35)), 0, 0.5, 0.5, .{ 255, 214, 160 });
            corner(at.add(a.tip), fa, 0.5, 0.62, .{ 255, 236, 205 });
            corner(at.add(b.tip), fb, 0.5, 0.62, .{ 255, 236, 205 });
            corner(at.add(b.hilt.lerp(b.tip, 0.35)), 0, 0.5, 0.5, .{ 255, 214, 160 });
        }
    }

    for (&states) |*s| {
        if (s.flash <= 0 or s.seen > 0.1) continue;

        const at = s.anchor.add(s.mouth);
        const to = view.eye.sub(at).normalize();
        const right = to.cross(.{ .y = 1 }).normalize();
        const up = right.cross(to);
        const a = s.flash / 0.05;
        const spin = s.flash * 190;

        for ([_][2]f32{ .{ 0.2, 0.2 }, .{ 0.34, 0.05 }, .{ 0.05, 0.3 } }, 0..) |size, k| {
            const turn = spin + @as(f32, @floatFromInt(k)) * 0.8;
            const x = right.scale(@cos(turn)).add(up.scale(@sin(turn))).scale(size[0] * 0.6);
            const y = up.scale(@cos(turn)).sub(right.scale(@sin(turn))).scale(size[1] * 0.6);
            const color: [3]u8 = if (k == 0) .{ 255, 170, 60 } else .{ 255, 222, 150 };

            corner(at.sub(x).sub(y), a, 0.2, 0.2, color);
            corner(at.add(x).sub(y), a, 0.8, 0.2, color);
            corner(at.add(x).add(y), a, 0.8, 0.8, color);
            corner(at.sub(x).add(y), a, 0.2, 0.8, color);
        }
    }

    for (sparks) |p| {
        if (p.life <= 0) continue;

        const tail = p.pos.sub(p.vel.sub(p.drift).scale(0.05));
        const side = p.pos.sub(tail).cross(view.eye.sub(p.pos)).normalize().scale(0.008);
        const a = p.life / p.total;
        const color: [3]u8 = if (p.hot) .{ 255, 132, 28 } else .{ 205, 200, 188 };

        corner(tail.sub(side), 0, 0.5, 0.3, color);
        corner(tail.add(side), 0, 0.5, 0.7, color);
        const head: [3]u8 = if (p.hot) .{ 255, 206, 110 } else .{ 235, 232, 224 };

        corner(p.pos.add(side), a, 0.5, 0.62, head);
        corner(p.pos.sub(side), a, 0.5, 0.38, head);
    }

    for (shells) |shell| {
        const r = shell orelse continue;
        const tail = r[0].sub(r[1].scale(0.35));
        const to = view.eye.sub(tail).normalize();
        const right = to.cross(.{ .y = 1 }).normalize();
        const up = right.cross(to);

        for ([_][2]f32{ .{ 0.85, 0 }, .{ 0.34, 0.15 } }, 0..) |glow, k| {
            const x = right.scale(glow[0]);
            const y = up.scale(glow[0]);
            const c = tail.sub(r[1].scale(glow[1]));
            const color: [3]u8 = if (k == 0) .{ 255, 120, 30 } else .{ 255, 230, 170 };

            corner(c.sub(x).sub(y), 0.9, 0, 0, color);
            corner(c.add(x).sub(y), 0.9, 1, 0, color);
            corner(c.add(x).add(y), 0.9, 1, 1, color);
            corner(c.sub(x).add(y), 0.9, 0, 1, color);
        }
    }

    rlgl.rlEnd();
    rlgl.rlDrawRenderBatchActive();
    rl.EndBlendMode();
    rl.BeginBlendMode(rl.BLEND_ALPHA);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (bits) |b| {
        if (b.life <= 0) continue;

        const air = clamp01((b.pos.y - b.floor) * 6);
        const face = (Vec3{ .y = 1 }).lerp(view.eye.sub(b.pos).normalize(), air).normalize();
        const turn = b.turn + air * b.life * 9;
        const flat = face.cross(.{ .x = @cos(turn), .y = 0.01, .z = @sin(turn) }).normalize();
        const long = flat.scale(b.size);
        const wide = flat.cross(face).scale(b.size);
        const a = clamp01(b.life / 0.25);

        corner(b.pos.add(long.scale(b.curl)).add(wide.scale(0.52)), a, 0.5, 0.5, .{ 74, 70, 67 });
        corner(b.pos.add(long).sub(wide.scale(0.34 + b.curl * 0.4)), a, 0.5, 0.5, .{ 44, 41, 39 });
        corner(b.pos.add(long.scale(b.curl * 0.6 + 0.12)).add(wide.scale(0.1)), a, 0.5, 0.5, .{ 27, 25, 24 });
        corner(b.pos.sub(long).sub(wide.scale(0.3 - b.curl * 0.5)), a, 0.5, 0.5, .{ 56, 52, 50 });
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
}
