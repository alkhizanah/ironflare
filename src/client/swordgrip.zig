const std = @import("std");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const vmhands = @import("vmhands.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const room = shared.swordroom;
const vec = math.vec;

pub const Frame = struct {
    eye: Vec3,
    right: Vec3,
    up: Vec3,
    forward: Vec3,

    pub fn of(v: anytype) Frame {
        return .{ .eye = v.eye, .right = v.right, .up = v.up, .forward = v.forward };
    }

    pub fn out(f: Frame, d: Vec3) Vec3 {
        return f.right.scale(d.x).add(f.up.scale(d.y)).add(f.forward.scale(d.z));
    }

    pub fn at(f: Frame, p: Vec3) Vec3 {
        return f.eye.add(f.out(p));
    }

    pub fn in(f: Frame, d: Vec3) Vec3 {
        return .{ .x = d.dot(f.right), .y = d.dot(f.up), .z = d.dot(f.forward) };
    }
};

pub const Grip = struct {
    at: Vec3 = .{ .x = 0.11, .y = -0.095, .z = 0.56 },
    axis: Vec3 = .{ .x = -0.05, .y = 0.91, .z = 0.41 },
    shield: f32 = 0,

    fn mixed(a: Grip, b: Grip, t: f32) Grip {
        return .{ .at = a.at.lerp(b.at, t), .axis = a.axis.lerp(b.axis, t).normalize(), .shield = std.math.lerp(a.shield, b.shield, t) };
    }
};

const Key = struct { at: Vec3, axis: Vec3 };
const Swing = [5]Key;

fn key(x: f32, y: f32, z: f32, i: f32, j: f32, k: f32) Key {
    return .{ .at = vec(x, y, z), .axis = vec(i, j, k).normalize() };
}

const falling: Swing = .{
    key(0.24, 0, 0.45, 0.34, 0.93, 0.02),
    key(0.2, -0.05, 0.55, 0.55, 0.7, 0.45),
    key(0.05, -0.12, 0.62, 0, 0.48, 0.88),
    key(-0.08, -0.19, 0.57, -0.62, 0.34, 0.71),
    key(-0.15, -0.24, 0.51, -0.78, 0.05, 0.62),
};
const backhand: Swing = .{
    key(-0.13, -0.03, 0.47, -0.42, 0.9, 0.1),
    key(-0.07, -0.07, 0.56, -0.56, 0.65, 0.5),
    key(0.03, -0.12, 0.62, 0, 0.48, 0.88),
    key(0.16, -0.17, 0.57, 0.62, 0.34, 0.71),
    key(0.22, -0.22, 0.51, 0.78, 0.08, 0.62),
};
const rising: Swing = .{
    key(0.22, -0.26, 0.48, 0.66, 0.05, 0.75),
    key(0.17, -0.22, 0.55, 0.5, 0.2, 0.84),
    key(0.05, -0.13, 0.62, 0, 0.5, 0.86),
    key(-0.06, -0.03, 0.58, -0.45, 0.75, 0.48),
    key(-0.11, 0.02, 0.52, -0.5, 0.85, 0.15),
};
const crushing: Swing = .{
    key(0.19, 0.09, 0.45, 0.28, 0.95, -0.16),
    key(0.16, 0.09, 0.54, 0.36, 0.8, 0.48),
    key(0.04, -0.08, 0.64, 0, 0.45, 0.89),
    key(-0.02, -0.19, 0.6, -0.16, 0.12, 0.98),
    key(-0.05, -0.26, 0.55, -0.22, -0.02, 0.98),
};
const splitting: Swing = .{
    key(0.15, 0.1, 0.46, 0.16, 0.97, -0.16),
    key(0.11, 0.1, 0.55, 0.1, 0.84, 0.53),
    key(0.04, -0.07, 0.64, 0, 0.45, 0.89),
    key(0.02, -0.22, 0.59, -0.05, -0.02, 1),
    key(0.01, -0.29, 0.53, -0.08, -0.14, 0.98),
};
const stabbing: Swing = .{
    key(0.17, -0.18, 0.42, -0.1, 0.25, 0.96),
    key(0.15, -0.17, 0.48, -0.09, 0.22, 0.97),
    key(0.05, -0.13, 0.68, -0.05, 0.15, 0.99),
    key(0.05, -0.13, 0.69, -0.05, 0.15, 0.99),
    key(0.09, -0.15, 0.58, -0.06, 0.4, 0.91),
};

fn swingOf(act: room.Act) *const Swing {
    return switch (act) {
        .light2, .counter => &backhand,
        .light3, .risecut => &rising,
        .light4 => &crushing,
        .heavy, .jumpcut, .slam => &splitting,
        .thrust => &stabbing,
        else => &falling,
    };
}

fn smooth(from: f32, to: f32, t: f32) f32 {
    const k = math.clamp01((t - from) / (to - from));

    return k * k * (3 - 2 * k);
}

fn hermite(a: Vec3, b: Vec3, pull: Vec3, push: Vec3, k: f32) Vec3 {
    const kk = k * k;
    const kkk = kk * k;

    return a.scale(2 * kkk - 3 * kk + 1).add(pull.scale(kkk - 2 * kk + k)).add(b.scale(3 * kk - 2 * kkk)).add(push.scale(kkk - kk));
}

fn slope(a: Vec3, c: Vec3, span: f32, step: f32) Vec3 {
    return c.sub(a).scale(step / span);
}

fn swung(keys: *const Swing, times: [5]f32, t: f32) Grip {
    if (t <= times[0]) return .{ .at = keys[0].at, .axis = keys[0].axis };
    if (t >= times[4]) return .{ .at = keys[4].at, .axis = keys[4].axis };

    var i: usize = 0;

    while (t >= times[i + 1]) i += 1;

    const step = times[i + 1] - times[i];
    const k = (t - times[i]) / step;
    const a = &keys[i];
    const b = &keys[i + 1];
    const lead: Key = if (i == 0) .{ .at = .{}, .axis = .{} } else .{ .at = slope(keys[i - 1].at, b.at, times[i + 1] - times[i - 1], step), .axis = slope(keys[i - 1].axis, b.axis, times[i + 1] - times[i - 1], step) };
    const tail: Key = if (i == 3) .{ .at = .{}, .axis = .{} } else .{ .at = slope(a.at, keys[i + 2].at, times[i + 2] - times[i], step), .axis = slope(a.axis, keys[i + 2].axis, times[i + 2] - times[i], step) };

    return .{ .at = hermite(a.at, b.at, lead.at, tail.at, k), .axis = hermite(a.axis, b.axis, lead.axis, tail.axis, k).normalize() };
}

pub fn goal(kit: room.Kit, act: room.Act, t: f32) Grip {
    const rest: Grip = .{};
    const aside: Vec3 = if (kit == .shield) vec(0.1, 0, 0) else .{};
    var pose: Grip = switch (act) {
        .block => .{ .at = vec(0.05, -0.06, 0.55), .axis = vec(-0.47, 0.83, 0.3) },
        .blocked => .{ .at = vec(0.05, -0.075, 0.49), .axis = vec(-0.40, 0.89, 0.2) },
        .bash => .{ .at = vec(0.04, -0.09, 0.50 + 0.14 * @sin(math.clamp01(t / 0.36) * std.math.pi)), .axis = vec(-0.36, 0.90, 0.24) },
        .charge => .{ .at = splitting[0].at, .axis = splitting[0].axis },
        .dodge => .{ .at = vec(0.10, -0.17, 0.5), .axis = vec(0.08, 0.96, 0.27) },
        .hurt => .{ .at = vec(0.16, -0.17, 0.48), .axis = vec(0.26, 0.94, 0.22) },
        .recoil => .{ .at = vec(0.22, -0.03, 0.45), .axis = vec(0.40, 0.91, 0.05) },
        .stagger, .broken => .{ .at = vec(0.15, -0.22, 0.53), .axis = vec(0.34, 0.62, 0.70) },
        else => rest,
    };

    pose.axis = pose.axis.normalize();

    if (kit == .shield and (act.guards() or act == .bash)) {
        const lunge: f32 = if (act == .bash) @sin(math.clamp01(t / 0.36) * std.math.pi) else 0;

        pose = .{ .at = vec(0.19, -0.17, 0.46), .axis = vec(0.10, 0.93, 0.35).normalize(), .shield = 1 + 0.39 * lunge };
    }

    if (act.cuts()) {
        const s = room.spec(kit, act);
        const wind = @max(0.02, s.open - 0.075);
        const over = s.close + 0.03;
        const times: [5]f32 = .{ wind, s.open, (s.open + s.close) * 0.5, over, over + 0.1 };

        pose = swung(swingOf(act), times, t).mixed(rest, smooth(over + 0.11, @max(s.end, over + 0.3), t));
    }

    if (act == .recoil or act == .hurt) pose = pose.mixed(rest, smooth(0.16, room.spec(kit, act).end, t));

    pose.at = pose.at.add(aside);

    return pose;
}

fn pressing(kit: room.Kit, act: room.Act) f32 {
    if (act.cuts()) return std.math.clamp(4.6 / @max(0.02, room.spec(kit, act).open - 0.02), 24, 46);

    return switch (act) {
        .block, .blocked, .bash => 30,
        .hurt, .recoil, .dodge, .stagger, .broken => 24,
        else => 14,
    };
}

const Glide = struct {
    off: Vec3 = .{},
    rate: Vec3 = .{},

    fn run(g: *Glide, k: f32, dt: f32) void {
        const fade = @exp(-k * dt);
        const push = g.rate.add(g.off.scale(k));
        const off = g.off.add(push.scale(dt)).scale(fade);

        g.rate = push.sub(g.off.add(push.scale(dt)).scale(k)).scale(fade);
        g.off = off;
    }
};

pub const Hold = struct {
    live: bool = false,
    serial: u8 = 0,
    act: room.Act = .idle,
    k: f32 = 14,
    at: Glide = .{},
    axis: Glide = .{},
    shield: Glide = .{},
    last: Grip = .{},
    shown: Grip = .{},
    speed: Key = .{ .at = .{}, .axis = .{} },
    sway: Vec3 = .{},
    clock: f32 = 0,

    pub fn step(h: *Hold, kit: room.Kit, act: room.Act, serial: u8, t: f32, drift: Vec3, stride: f32, beat: f32, dt: f32) void {
        const aim = goal(kit, act, t);

        h.clock += dt;
        h.sway = h.sway.lerp(drift, 1 - @exp(-9 * dt));

        if (!h.live) {
            h.* = .{ .live = true, .serial = serial, .act = act, .last = aim };
        } else if (serial != h.serial or act != h.act) {
            h.at = .{ .off = h.last.at.sub(aim.at), .rate = h.speed.at };
            h.axis = .{ .off = h.last.axis.sub(aim.axis), .rate = h.speed.axis };
            h.shield = .{ .off = vec(h.last.shield - aim.shield, 0, 0) };
            h.k = pressing(kit, act);
            h.serial = serial;
            h.act = act;
        }

        h.at.run(h.k, dt);
        h.axis.run(h.k, dt);
        h.shield.run(h.k, dt);

        const was = h.last;

        h.last = .{ .at = aim.at.add(h.at.off), .axis = aim.axis.add(h.axis.off).normalize(), .shield = aim.shield + h.shield.off.x };

        if (dt > 0) h.speed = .{ .at = capped(h.last.at.sub(was.at).scale(1 / dt), 3), .axis = capped(h.last.axis.sub(was.axis).scale(1 / dt), 14) };

        const calm: f32 = if (act.cuts()) 0.25 else 1;
        const breath = @sin(h.clock * 2.2);

        h.shown = h.last;
        h.shown.at = h.shown.at.add(vec(0.008 * stride * @cos(beat), 0.004 * breath + 0.010 * stride * @sin(beat * 2), 0).scale(calm)).sub(h.sway.scale(calm));
        h.shown.axis = h.shown.axis.add(vec(0.016 * @sin(h.clock * 0.9) - h.sway.x * 1.6, 0, -0.018 * breath + 0.02 * stride * @cos(beat * 2) - h.sway.z * 1.2).scale(calm)).normalize();
    }
};

fn capped(v: Vec3, top: f32) Vec3 {
    const n = v.length();

    return if (n > top) v.scale(top / n) else v;
}

const Side = struct {
    pose: vmhands.Pose,
    handle: Vec3,
    centre: Vec3,
    along: f32,
    open: f32,
    way: f32,
};

const fore_side: Side = .{ .pose = .fist_r, .handle = vec(0, -0.342, -0.94), .centre = vec(-0.009, 0.0236, -0.0086), .along = 0.095, .open = 0.79, .way = 1 };
const rear_side: Side = .{ .pose = .vgrip_l, .handle = vec(0.06, 0.95, -0.30), .centre = vec(0.011, -0.007, -0.019), .along = 0.205, .open = 0.72, .way = -1 };
const thumb_up = vec(0.3, 0.62, -0.74);
const ease = vec(0.354, -0.609, -0.709);
const spreads = 10;
const rolls = 11;

pub const Arm = struct {
    pose: vmhands.Pose,
    at: Vec3,
    basis: Basis,
    wrist: Vec3,
    elbow: Vec3,
    shoulder: Vec3,
    fore: Vec3,
    bend: f32,
    roll: f32,

    pub fn local(a: *const Arm, d: Vec3) Vec3 {
        return .{ .x = d.dot(a.basis.x), .y = d.dot(a.basis.y), .z = d.dot(a.basis.z) };
    }

    pub fn bones(a: *const Arm) [3]vmhands.Matrix {
        return vmhands.reached(a.pose, a.local(a.fore), a.local(a.shoulder.sub(a.at)));
    }
};

fn turn(b: Basis, d: Vec3) Vec3 {
    return b.x.scale(d.x).add(b.y.scale(d.y)).add(b.z.scale(d.z));
}

fn fitted(side: *const Side, u: Vec3, x: Vec3) Basis {
    const h = side.handle.normalize();
    const wrist = vmhands.wristAxis(side.pose);
    const a = wrist.sub(h.scale(wrist.dot(h))).normalize();
    const b = h.cross(a);
    const y = u.cross(x);

    return .{
        .x = u.scale(h.x).add(x.scale(a.x)).add(y.scale(b.x)),
        .y = u.scale(h.y).add(x.scale(a.y)).add(y.scale(b.y)),
        .z = u.scale(h.z).add(x.scale(a.z)).add(y.scale(b.z)),
    };
}

fn armOf(side: *const Side, f: Frame, hilt: Vec3, u: Vec3, along: f32) Arm {
    const grip = hilt.sub(u.scale(along));
    const ask = f.out(vec(thumb_up.x * side.way, thumb_up.y, thumb_up.z));
    const wish = f.out(vec(ease.x * side.way, ease.y, ease.z));
    const back = ask.sub(u.scale(ask.dot(u))).normalize();
    const aside = back.cross(u).scale(side.way);
    const fall = wish.dot(u);
    const near = wish.dot(back);
    const wide = wish.dot(aside);
    var all: f32 = 0;
    var spread: f32 = 0;
    var roll: f32 = 0;

    for (0..spreads) |i| {
        const open = 0.21 + 0.96 * @as(f32, @floatFromInt(i)) / (spreads - 1);
        const off = (open - side.open) / 0.44;
        const c = @cos(open);
        const s = @sin(open);

        for (0..rolls) |k| {
            const a = -1.31 + 2.62 * @as(f32, @floatFromInt(k)) / (rolls - 1);
            const cost = 3.6 * (1 + c * fall - s * (@cos(a) * near + @sin(a) * wide)) + 0.45 * a * a + 0.42 * off * off;
            const w = @exp(-8 * cost);

            all += w;
            spread += w * open;
            roll += w * a;
        }
    }

    spread /= all;
    roll /= all;

    const x = back.scale(@cos(roll)).add(aside.scale(@sin(roll)));
    const fore = x.scale(@sin(spread)).sub(u.scale(@cos(spread)));
    const basis = fitted(side, u, x);
    const at = grip.sub(turn(basis, side.centre));
    const wrist = at.add(turn(basis, vmhands.wristJoint(side.pose)));
    const elbow = wrist.add(fore.scale(vmhands.fore_length));
    const body = f.at(vec(0.27 * side.way, -0.62, -0.18));

    return .{
        .pose = side.pose,
        .at = at,
        .basis = basis,
        .wrist = wrist,
        .elbow = elbow,
        .shoulder = elbow.add(body.sub(elbow).normalize().scale(vmhands.upper_length)),
        .fore = fore,
        .bend = spread - side.open,
        .roll = roll,
    };
}

pub fn leading(f: Frame, hilt: Vec3, axis: Vec3, steel: u8) Arm {
    return armOf(&fore_side, f, hilt, axis, switch (steel) {
        0 => 0.084,
        3, 4 => 0.055,
        else => fore_side.along,
    });
}

pub fn trailing(f: Frame, hilt: Vec3, axis: Vec3) Arm {
    return armOf(&rear_side, f, hilt, axis, rear_side.along);
}

pub fn knuckles(a: *const Arm, axis: Vec3) Vec3 {
    return axis.scale(a.fore.dot(axis)).sub(a.fore).normalize();
}

pub fn single(f: Frame, centre: Vec3, axis: Vec3) Arm {
    return armOf(&fore_side, f, centre, axis, 0);
}

pub const fist_tilt: f32 = std.math.atan(@as(f32, 0.342 / 0.94));
pub const fist_centre = fore_side.centre;

const Swipe = struct { at: Vec3, axis: Vec3, flat: f32 = 0 };

const sword_rest: Swipe = .{ .at = vec(0.25, -0.2, 0.5), .axis = vec(-0.34, 0.86, 0.38), .flat = 0.9 };
const knife_rest: Swipe = .{ .at = vec(0.22, -0.19, 0.46), .axis = vec(-0.36, 0.78, 0.5), .flat = 0.9 };
const sword_running: Swipe = .{ .at = vec(0.27, -0.25, 0.47), .axis = vec(-0.44, 0.86, 0.26), .flat = 0.9 };
const sword_guard: Swipe = .{ .at = vec(0.24, -0.16, 0.5), .axis = vec(-0.88, 0.42, 0.22) };
const sword_thrown: Swipe = .{ .at = vec(0.34, -0.14, 0.46), .axis = vec(0.5, 0.84, 0.05) };

const swipes = [4][2]Swipe{
    .{ .{ .at = vec(0.32, -0.08, 0.46), .axis = vec(0.5, 0.82, 0.28) }, .{ .at = vec(-0.1, -0.22, 0.52), .axis = vec(-0.86, 0.08, 0.5) } },
    .{ .{ .at = vec(-0.06, -0.14, 0.5), .axis = vec(-0.84, 0.42, 0.36) }, .{ .at = vec(0.3, -0.2, 0.52), .axis = vec(0.8, 0.22, 0.56) } },
    .{ .{ .at = vec(0.2, -0.04, 0.46), .axis = vec(0.12, 0.98, -0.1) }, .{ .at = vec(0.06, -0.25, 0.54), .axis = vec(-0.24, -0.02, 0.97) } },
    .{ .{ .at = vec(0.33, -0.05, 0.44), .axis = vec(0.4, 0.91, 0.02) }, .{ .at = vec(-0.12, -0.25, 0.54), .axis = vec(-0.88, -0.1, 0.46) } },
};

fn smoothed(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);

    return k * k * (3 - 2 * k);
}

fn swept(a: Vec3, b: Vec3, k: f32) Vec3 {
    const whole = std.math.acos(std.math.clamp(a.dot(b), -1, 1));

    if (whole < 0.01) return a.lerp(b, k).normalize();

    return a.scale(@sin((1 - k) * whole)).add(b.scale(@sin(k * whole))).normalize();
}

fn between(a: Swipe, b: Swipe, k: f32) Swipe {
    return .{ .at = a.at.lerp(b.at, k), .axis = swept(a.axis.normalize(), b.axis.normalize(), k), .flat = a.flat + (b.flat - a.flat) * k };
}

pub const Melee = struct {
    knife: bool = false,
    sprint: f32 = 0,
    arc: ?u8 = null,
    progress: f32 = 0,
    stagger: f32 = 0,
    block: f32 = -1,
    hold: f32 = -1,
    charge: f32 = 0,

    fn phase(m: *const Melee) u8 {
        if (m.arc) |a| return 8 + @as(u8, @min(a, 3));

        return if (m.stagger > 0) 1 else if (m.block >= 0) 2 else if (m.hold >= 0) 3 else 0;
    }

    fn goal(m: *const Melee) Swipe {
        const rest = between(if (m.knife) knife_rest else sword_rest, sword_running, m.sprint);

        if (m.arc) |a| {
            const arc = swipes[@min(a, 3)];
            const t = m.progress;

            if (t < 0.24) return between(rest, arc[0], smoothed(t / 0.24));

            if (t < 0.52) {
                const k = smoothed((t - 0.24) / 0.28);
                var cut = between(arc[0], arc[1], k);

                cut.at.z += 0.09 * @sin(k * std.math.pi);

                return cut;
            }

            return between(arc[1], rest, smoothed((t - 0.52) / 0.48));
        }

        if (m.stagger > 0) return between(rest, sword_thrown, smoothed(m.stagger / 0.3));

        if (m.block >= 0) return sword_guard;

        if (m.hold >= 0) return between(rest, swipes[3][0], smoothed(m.hold / 0.25) * (0.55 + 0.45 * m.charge));

        return rest;
    }
};

pub const Carry = struct {
    live: bool = false,
    phase: u8 = 0,
    progress: f32 = 0,
    at: Glide = .{},
    axis: Glide = .{},
    last: Swipe = .{ .at = .{}, .axis = .{} },
    speed: Swipe = .{ .at = .{}, .axis = .{} },

    pub fn step(c: *Carry, m: Melee, dt: f32) Swipe {
        const aim = m.goal();
        const phase = m.phase();

        if (!c.live) {
            c.* = .{ .live = true, .phase = phase, .progress = m.progress, .last = aim };
        } else if (dt <= 0) {
            return c.last;
        } else if (phase != c.phase or m.progress < c.progress) {
            c.at = .{ .off = c.last.at.sub(aim.at), .rate = c.speed.at };
            c.axis = .{ .off = c.last.axis.sub(aim.axis), .rate = c.speed.axis };
        }

        c.phase = phase;
        c.progress = m.progress;

        const k: f32 = if (phase >= 8) 30 else if (phase == 0) 16 else 34;

        c.at.run(k, dt);
        c.axis.run(k, dt);

        const was = c.last;

        c.last = .{ .at = aim.at.add(c.at.off), .axis = aim.axis.add(c.axis.off).normalize(), .flat = aim.flat + (was.flat - aim.flat) * @exp(-18 * dt) };

        if (dt > 0) c.speed = .{ .at = capped(c.last.at.sub(was.at).scale(1 / dt), 3), .axis = capped(c.last.axis.sub(was.axis).scale(1 / dt), 14) };

        return c.last;
    }
};

fn angle(a: Basis, b: Basis) f32 {
    return std.math.acos(std.math.clamp((a.x.dot(b.x) + a.y.dot(b.y) + a.z.dot(b.z) - 1) * 0.5, -1, 1));
}

const Worst = struct {
    bend: f32 = 0,
    roll: f32 = 0,
    grip: f32 = 0,
    gap: f32 = 0,
    step: f32 = 0,
    turn: f32 = 0,
    jerk: f32 = 0,

    fn hand(w: *Worst, a: *const Arm, side: *const Side, hilt: Vec3, axis: Vec3, along: f32) void {
        w.bend = @max(w.bend, @abs(a.bend));
        w.roll = @max(w.roll, @abs(a.roll));
        w.grip = @max(w.grip, a.at.add(turn(a.basis, side.centre)).sub(hilt.sub(axis.scale(along))).length());
        w.gap = @max(w.gap, @abs(a.elbow.sub(a.wrist).length() - vmhands.fore_length));
    }
};

test "sword contact: first person wrists stay human and both hands stay on the handle" {
    const f: Frame = .{ .eye = .{}, .right = .{ .x = 1 }, .up = .{ .y = 1 }, .forward = .{ .z = -1 } };
    const dt: f32 = 1.0 / 60.0;
    var all: Worst = .{};

    for ([_]room.Kit{ .long, .shield }) |kit| {
        for (std.enums.values(room.Act)) |from| {
            for (std.enums.values(room.Act)) |to| {
                for ([_]f32{ 0.1, 0.3 }) |cut_at| {
                    var h: Hold = .{};
                    var w: Worst = .{};
                    var was: ?[2]Arm = null;
                    var move: [2]Vec3 = @splat(.{});
                    const first: usize = @intFromFloat(cut_at / dt);
                    const last = first + @as(usize, @intFromFloat(@min(room.spec(kit, to).end, 1) / dt)) + 20;

                    for (0..last) |i| {
                        const now = if (i < first) from else to;
                        const t = @as(f32, @floatFromInt(if (i < first) i else i - first)) * dt;

                        h.step(kit, now, if (i < first) 1 else 2, t, .{}, 1, @as(f32, @floatFromInt(i)) * 0.15, dt);

                        const hilt = f.at(h.shown.at);
                        const axis = f.out(h.shown.axis);
                        const arms = [2]Arm{ leading(f, hilt, axis, 1), trailing(f, hilt, axis) };

                        w.hand(&arms[0], &fore_side, hilt, axis, fore_side.along);
                        w.hand(&arms[1], &rear_side, hilt, axis, rear_side.along);

                        if (was) |*old| for (&arms, old, &move) |*a, *b, *m| {
                            const moved = a.at.sub(b.at);

                            w.step = @max(w.step, moved.length());
                            w.turn = @max(w.turn, angle(a.basis, b.basis));
                            if (i > 1) w.jerk = @max(w.jerk, moved.sub(m.*).length());
                            m.* = moved;
                        };

                        was = arms;
                    }

                    errdefer std.debug.print("{s} {s} to {s} at {d:.1}: bend {d:.1} roll {d:.1} grip {d:.4} gap {d:.4} step {d:.3} turn {d:.1} jerk {d:.3}\n", .{ @tagName(kit), @tagName(from), @tagName(to), cut_at, std.math.radiansToDegrees(w.bend), std.math.radiansToDegrees(w.roll), w.grip, w.gap, w.step, std.math.radiansToDegrees(w.turn), w.jerk });

                    try std.testing.expect(w.bend < 0.6);
                    try std.testing.expect(w.roll < 1.3);
                    try std.testing.expect(w.grip < 0.004);
                    try std.testing.expect(w.gap < 0.002);
                    try std.testing.expect(w.step < 0.14);
                    try std.testing.expect(w.turn < 1.1);
                    try std.testing.expect(w.jerk < 0.07);

                    inline for (@typeInfo(Worst).@"struct".field_names) |name| @field(all, name) = @max(@field(all, name), @field(w, name));
                }
            }
        }
    }

    if (std.c.getenv("SWORDGRIP") != null) std.debug.print("hands: bend {d:.1} roll {d:.1} grip {d:.4} step {d:.3} turn {d:.1} jerk {d:.3}\n", .{ std.math.radiansToDegrees(all.bend), std.math.radiansToDegrees(all.roll), all.grip, all.step, std.math.radiansToDegrees(all.turn), all.jerk });
}

test "sword contact: first person blades keep a human wrist through every swing" {
    const f: Frame = .{ .eye = .{}, .right = .{ .x = 1 }, .up = .{ .y = 1 }, .forward = .{ .z = -1 } };
    const dt: f32 = 1.0 / 60.0;

    for ([_]bool{ false, true }) |knife| {
        for ([_]f32{ 0.3, 0.34, 0.5, 0.8 }) |length| {
            for (0..4) |a| {
                for (0..4) |b| {
                    var c: Carry = .{};
                    var w: Worst = .{};
                    var was: ?Arm = null;
                    var t: f32 = 0;

                    while (t < 3) : (t += dt) {
                        var m: Melee = .{ .knife = knife, .sprint = smoothed((t - 2.6) / 0.25) };
                        const first = t - 0.3;
                        const second = first - length * 0.7;

                        if (second >= 0 and second < length) {
                            m.arc = @intCast(b);
                            m.progress = second / length;
                        } else if (first >= 0 and second < 0) {
                            m.arc = @intCast(a);
                            m.progress = first / length;
                        } else if (t > 1.8 and t < 2.1) m.block = t - 1.8 else if (t >= 2.1 and t < 2.3) m.stagger = 2.3 - t else if (t >= 2.3 and t < 2.6) m.hold = t - 2.3;

                        const s = c.step(m, dt);
                        const centre = f.at(s.at);
                        const axis = f.out(s.axis);
                        const arm = single(f, centre, axis);

                        w.hand(&arm, &fore_side, centre, axis, 0);

                        if (was) |*old| {
                            w.step = @max(w.step, arm.at.sub(old.at).length());
                            w.turn = @max(w.turn, angle(arm.basis, old.basis));
                        }

                        was = arm;
                    }

                    errdefer std.debug.print("arc {d} to {d}, {d:.2} s: bend {d:.1} roll {d:.1} grip {d:.4} step {d:.3} turn {d:.1}\n", .{ a, b, length, std.math.radiansToDegrees(w.bend), std.math.radiansToDegrees(w.roll), w.grip, w.step, std.math.radiansToDegrees(w.turn) });

                    try std.testing.expect(w.bend < 0.6);
                    try std.testing.expect(w.roll < 1.3);
                    try std.testing.expect(w.grip < 0.004);
                    try std.testing.expect(w.gap < 0.002);
                    try std.testing.expect(w.step < 0.2);
                    try std.testing.expect(w.turn < 1.45);
                }
            }
        }
    }
}
