const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ride = @import("ride.zig");
const settle = @import("settle.zig");
const clips = @import("swordclips.zig");
const swordmode = @import("swordmode.zig");
const mesh = @import("mesh.zig");
const game_mod = @import("game.zig");

const Vec3 = shared.math.Vec3;
const Quat = rl.Quaternion;
const Basis = mesh.Basis;
const rules = shared.swordroom;

pub const Shield = struct { at: Vec3, face: Vec3, up: Vec3 };
pub const Blade = struct { hilt: Vec3, tip: Vec3, edge: Vec3 = .{ .y = 1 }, shield: ?Shield = null };

const scale: f32 = 0.95;
const none = std.math.maxInt(usize);
const stance_feet = [2]Vec3{ .{ .x = 0.125, .z = 0.225 }, .{ .x = -0.14, .z = -0.25 } };
const drag: f32 = 0.4;
const stance_toes = [2]f32{ 0.078, -0.49 };
const rest_feet = [2]Vec3{ .{ .x = 0.118, .z = 0.03 }, .{ .x = -0.118, .z = -0.03 } };
const rest_toes = [2]f32{ 0.2, -0.26 };
const sole: f32 = 0.17;
const win_wait: f32 = 0.4;
const torso: f32 = 0.16;
const arm_room: f32 = 0.34;
const shield_gap: f32 = 0.09;
const shield_thick: f32 = 0.07;

const follow = [clips.count]f32{ 1.2, 1.1, 0.98, 0.88, 0.76, 0.7, 0.86, 0.78, 0.7, 0.64, 1.2, 1.2, 1.15, 1.1, 0.86, 0.78, 0.7, 0.64, 1.2, 1.2, 1.15, 1.1 };
const crouch: f32 = 0.1;

const Body = struct {
    sk: ride.Skeleton = .{},
    total: usize = 0,
    parents: [settle.most]i16 = undefined,
    order: [settle.most]u8 = undefined,
    links: [settle.most]rl.Vector3 = undefined,
    rest: [settle.most]Quat = undefined,
    bind: [settle.most]rl.Transform = undefined,
    bones: [clips.count]usize = undefined,
    fists: [settle.most]Quat = undefined,
    root: usize = none,
    toes: [2]usize = @splat(0),
    clavicles: [2]usize = @splat(0),
    head: usize = 0,
    leg: f32 = 0.82,
    share: [settle.most]f32 = @splat(0.64),
};

const Foot = struct {
    at: Vec3 = .{},
    yaw: f32 = 0,
    from: Vec3 = .{},
    from_yaw: f32 = 0,
    to: Vec3 = .{},
    to_yaw: f32 = 0,
    t: f32 = 1,
    span: f32 = 0.2,
    lift: f32 = 0,
    heel: f32 = 0,
    sole: f32 = 1,
    carry: f32 = 0,
    rest: f32 = 0,
    slip: Vec3 = .{},
    slip_v: Vec3 = .{},
    was: Vec3 = .{},
    toe: Vec3 = .{},
    known: bool = false,
    planted: bool = false,
    probed: Vec3 = .{ .y = 1e9 },
    height: f32 = 0,
    normal: Vec3 = .{ .y = 1 },
    ground: f32 = 0,

    fn ease(f: *Foot, pull: f32, flow: f32) void {
        const fading = @exp(-pull * flow);
        const gain = f.slip_v.add(f.slip.scale(pull));
        const left = f.slip.add(gain.scale(flow)).scale(fading);

        f.slip_v = gain.scale(fading).sub(left.scale(pull));
        f.slip = left;
    }
};

const Touch = struct { at: Vec3 = .{}, w: f32 = 0, hold: f32 = 0 };

const Stop = struct { grip: Vec3 = .{}, way: Vec3 = .{ .z = 1 }, back: Vec3 = .{}, turned: Vec3 = .{ .z = 1 }, serial: u8 = 0, since: f32 = 0, w: f32 = 0, hold: f32 = 0 };

const Slot = struct {
    live: bool = false,
    act: rules.Act = .idle,
    serial: u8 = 0,
    t: f32 = 0,
    clock: f32 = 0,
    moves: settle.State = .{},
    joints: [settle.most]rl.Transform = undefined,
    feet: [2]Foot = @splat(.{}),
    foot_w: f32 = 1,
    vel: Vec3 = .{},
    run: f32 = 0,
    air: f32 = 0,
    phase: f32 = 0,
    face: f32 = 0,
    face_v: f32 = 0,
    running: bool = false,
    tall: f32 = 0,
    lean: Vec3 = .{},
    lean_v: Vec3 = .{},
    twist: f32 = 0,
    twist_v: f32 = 0,
    sink: f32 = 0,
    look: [2]f32 = @splat(0),
    calm: f32 = 0,
    hips: f32 = 0,
    wait: f32 = 0.6,
    shuffle: Vec3 = .{},
    shuffled: Vec3 = .{},
    steps: u8 = 0,
    aim: f32 = 0,
    opener: f32 = 9,
    won: ?f32 = null,
    nick: f32 = 0,
    reach: Vec3 = .{},
    reached: Vec3 = .{},
    met: u8 = 255,
    met_w: f32 = 0,
    blade_touch: Touch = .{},
    shield_touch: Touch = .{},
    stop: Stop = .{},
    pos: Vec3 = .{},
    yaw: f32 = 0,
    kit: rules.Kit = .shield,
    struck: clips.Id = .hurt,
    swing: Vec3 = .{ .z = 1 },
    swing_v: Vec3 = .{},
    swing_was: Vec3 = .{ .z = 1 },
    shove: f32 = 9,
    hang: f32 = 0,
    bed: Vec3 = .{ .y = 1 },
    blade: Blade = .{ .hilt = .{}, .tip = .{} },
    veer: f32 = 0,
    veer_k: f32 = 16,
    ready: f32 = 0,
    raise: f32 = 0,
    gait: Vec3 = .{},
    roll: f32 = 0,
    turn: f32 = 0,
    chest: f32 = 0,
    fall: f32 = 0,
    fall_v: f32 = 0,
    low: f32 = 0,
};

const Floor = struct { y: f32, normal: Vec3 };

fn floor(x: f32, z: f32, near: f32) ?Floor {
    const top = near + 0.8;
    const hit = shared.movement.raycast(shared.world.pieces, .{ .x = x, .y = top, .z = z }, .{ .y = -1 }, 1.7) orelse return null;

    return .{ .y = top - hit.t, .normal = hit.normal };
}

var body: Body = .{};
var slots: [rules.max_fighters]Slot = @splat(.{});

fn xyz(v: Vec3) rl.Vector3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn vec(v: rl.Vector3) Vec3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn spin(axis: Vec3, angle: f32) Quat {
    const s = @sin(angle * 0.5);

    return .{ .x = axis.x * s, .y = axis.y * s, .z = axis.z * s, .w = @cos(angle * 0.5) };
}

fn clamp01(x: f32) f32 {
    return std.math.clamp(x, 0, 1);
}

fn smooth(x: f32) f32 {
    const k = clamp01(x);

    return k * k * (3 - 2 * k);
}

fn toward(now: f32, goal: f32, rate: f32, dt: f32) f32 {
    return now + (goal - now) * (1 - @exp(-rate * dt));
}

fn wrapped(a: f32) f32 {
    return @mod(a + std.math.pi, std.math.tau) - std.math.pi;
}

pub fn learn(sk: ride.Skeleton, bones: []const rl.BoneInfo, bind: []const rl.Transform) void {
    if (!sk.ok or bones.len > settle.most) return;

    var placed: [settle.most]bool = @splat(false);
    var n: usize = 0;

    body.sk = sk;
    body.total = bones.len;

    while (n < bones.len) {
        const before = n;

        for (bones, 0..) |bone, i| {
            if (placed[i] or (bone.parent >= 0 and !placed[@intCast(bone.parent)])) continue;

            placed[i] = true;
            body.order[n] = @intCast(i);
            n += 1;
        }

        if (n == before) return;
    }

    for (bones, bind, 0..) |bone, at, i| {
        const name = std.mem.sliceTo(&bone.name, 0);

        body.bind[i] = at;
        body.parents[i] = @intCast(bone.parent);

        if (bone.parent < 0) {
            body.links[i] = at.translation;
            body.rest[i] = at.rotation;
            body.root = i;
        } else {
            const up = bind[@intCast(bone.parent)];
            const gap: rl.Vector3 = .{ .x = at.translation.x - up.translation.x, .y = at.translation.y - up.translation.y, .z = at.translation.z - up.translation.z };

            body.links[i] = settle.turned(settle.conj(up.rotation), gap);
            body.rest[i] = settle.mul(settle.conj(up.rotation), at.rotation);
        }

        body.fists[i] = body.rest[i];

        for (clips.bone_names, &body.bones) |want, *out| {
            if (std.mem.eql(u8, name, want)) out.* = i;
        }

        if (std.mem.eql(u8, name, "DEF-toe.L")) body.toes[0] = i;
        if (std.mem.eql(u8, name, "DEF-toe.R")) body.toes[1] = i;
        if (std.mem.eql(u8, name, "DEF-head")) body.head = i;
        if (std.mem.eql(u8, name, "DEF-shoulder.L")) body.clavicles[0] = i;
        if (std.mem.eql(u8, name, "DEF-shoulder.R")) body.clavicles[1] = i;
    }

    for (body.bones, follow) |bone, part| body.share[bone] = part;

    const curls = [5][3]f32{ .{ 78, 77, 60 }, .{ 78, 77, 60 }, .{ 78, 77, 60 }, .{ 82, 77, 60 }, .{ 11, 25, 60 } };

    for (sk.hands) |hand| {
        for (hand.digits, curls) |digit, angles| {
            for (digit, angles) |bone, angle| body.fists[bone] = settle.mul(body.rest[bone], spin(.{ .x = 1 }, std.math.degreesToRadians(angle)));
        }
    }

    const leg = sk.legs[0];

    body.leg = vec(bind[leg.mid].translation).sub(vec(bind[leg.root].translation)).length() + vec(bind[leg.end].translation).sub(vec(bind[leg.mid].translation)).length();
}

pub fn reset() void {
    slots = @splat(.{});
}

pub fn blade(slot: u8) ?Blade {
    if (slot >= slots.len or !slots[slot].live) return null;

    return slots[slot].blade;
}

pub const Anchor = struct { pos: Vec3, basis: Basis };

/// Index follows swordclips.bone_names, independent of the skin's bone order.
pub fn anchor(slot: u8, index: usize) ?Anchor {
    if (slot >= slots.len or !slots[slot].live or index >= clips.count or body.total == 0) return null;
    const s = &slots[slot];
    const joint = s.joints[body.bones[index]];
    const rotation = settle.mul(spin(.{ .y = 1 }, s.yaw), joint.rotation);
    return .{ .pos = outside(s, vec(joint.translation)), .basis = .{
        .x = vec(settle.turned(rotation, xyz(.{ .x = 1 }))),
        .y = vec(settle.turned(rotation, xyz(.{ .y = 1 }))),
        .z = vec(settle.turned(rotation, xyz(.{ .z = 1 }))),
    } };
}

pub fn restOf(index: usize) Vec3 {
    return vec(settle.turned(settle.conj(body.bind[body.bones[index]].rotation), .{ .z = 1 }));
}

pub fn toeRest() [2]f32 {
    return .{ body.bind[body.toes[0]].translation.y * scale, body.bind[body.toes[1]].translation.y * scale };
}

pub fn feet(slot: u8) ?[2]?Vec3 {
    if (slot >= slots.len or !slots[slot].live) return null;
    var toes: [2]?Vec3 = @splat(null);
    for (&toes, slots[slot].feet) |*toe, f| {
        if (f.known and f.planted) toe.* = f.toe;
    }
    return toes;
}

pub fn slotOf(index: usize, count: usize) ?u8 {
    if (!swordmode.active()) return null;

    const slot = swordmode.slotAt(if (index == count) game_mod.you else index) orelse return null;

    return if (slots[slot].live) slot else null;
}

pub fn posed(slot: u8, joints: []rl.Transform) bool {
    if (joints.len != body.total) return false;

    @memcpy(joints, slots[slot].joints[0..body.total]);

    return true;
}

const Grip = struct { hold: Vec3, tip: Vec3, edge: f32 };

fn gripOf(weapon: u8) Grip {
    return if (weapon == shared.weapons.swords[0]) .{ .hold = .{ .y = 0.215, .z = 0.045 }, .tip = .{ .y = -0.279, .z = -0.831 }, .edge = 1 } else .{ .hold = .{ .y = -0.012, .z = 0.02 }, .tip = .{ .y = 0.064, .z = -0.567 }, .edge = -1 };
}

pub const Held = struct { origin: Vec3, basis: Basis, scale: f32 };

pub fn held(slot: u8, weapon: u8) Held {
    const b = slots[slot].blade;
    const g = gripOf(weapon);
    const span = g.tip.sub(g.hold);
    const long = span.length();
    const u = span.scale(1 / long);
    const e: Vec3 = (Vec3{ .y = -u.z, .z = u.y }).scale(if (u.z < 0) g.edge else -g.edge);
    const line = b.tip.sub(b.hilt);
    const size = line.length() / long;
    const way = line.normalize();
    const edge = b.edge.sub(way.scale(b.edge.dot(way))).normalize();
    const y = way.scale(u.y).add(edge.scale(e.y));
    const z = way.scale(u.z).add(edge.scale(e.z));

    return .{ .origin = b.hilt.sub(y.scale(g.hold.y * size)).sub(z.scale(g.hold.z * size)), .basis = .{ .x = y.cross(z), .y = y, .z = z }, .scale = size };
}

pub const Stand = struct { pos: Vec3, yaw: f32 };

pub fn stand(slot: u8) Stand {
    return .{ .pos = slots[slot].pos, .yaw = slots[slot].yaw };
}

pub fn event(e: rules.Event) void {
    switch (e.kind) {
        .round => {
            for (&slots) |*s| s.won = null;

            if (e.strength == 0) {
                for (&slots) |*s| s.opener = 0;
            } else if (e.by < slots.len) slots[e.by].won = 0;
        },
        .block, .perfect => {
            touch(e.by, e.at, true, 0.12);
            if (e.kind == .perfect) {
                // The simulation already registered contact. Seed a firm wrist
                // correction before the first frozen frame, even at 120 Hz.
                touch(e.to, e.at, false, 0.015);
                if (e.to < slots.len) slots[e.to].blade_touch.w = 0.8;
                if (e.by < slots.len and slots[e.by].kit != .shield) slots[e.by].blade_touch.w = 0.8;
            } else halt(e);
            if (e.kind == .perfect) {
                if (e.by < slots.len) slots[e.by].shove = 0;
                push(e.by, e.dir.scale(-1), 1.4);
            } else push(e.by, e.dir, 1.1 + 2.2 * e.strength);
            push(e.to, e.dir.scale(-1), if (e.kind == .perfect) 4.4 else 1.3);
        },
        .clash => {
            touch(e.by, e.at, false, 0.015);
            touch(e.to, e.at, false, 0.015);
            push(e.by, e.dir.scale(-1), 1.8);
            push(e.to, e.dir, 1.8);
        },
        .hit, .bash, .finisher, .broken => {
            if (e.kind == .hit or e.kind == .finisher) meet(e);
            const away = if (e.by < slots.len and e.to < slots.len) slots[e.to].pos.sub(slots[e.by].pos).normalize() else e.dir;
            const blow = e.dir.scale(0.78).add(away.scale(0.54)).normalize();

            if (e.to < slots.len) slots[e.to].struck = reaction(e.to, blow, e.dir.y);
            push(e.to, blow, 4.6 + 5.4 * e.strength);
        },
        .land => if (e.by < slots.len) {
            slots[e.by].fall_v += 1.7 + 1.9 * clamp01(e.strength);
        },
        else => {},
    }
}

fn reaction(slot: u8, blow: Vec3, rise: f32) clips.Id {
    const b = Basis.yawed(slots[slot].yaw);
    const across = blow.dot(b.x);

    if (rise > 0.45 or (@abs(across) < 0.3 and blow.dot(b.z) < 0)) return .hurt_up;

    return if (across > 0) .hurt_side else .hurt;
}

fn touch(slot: u8, at: Vec3, defends: bool, hold: f32) void {
    if (slot >= slots.len) return;

    const s = &slots[slot];

    if (defends and s.kit == .shield) s.shield_touch = .{ .at = at, .hold = hold } else s.blade_touch = .{ .at = at, .hold = hold };
}

fn between2(a: Vec3, b: Vec3, c: Vec3, d: Vec3) struct { d: f32, blade: Vec3, flesh: Vec3 } {
    const u = b.sub(a);
    const w = d.sub(c);
    const long = u.dot(u);
    const wide = w.dot(w);
    const cross = u.dot(w);
    const off = a.sub(c);
    const den = long * wide - cross * cross;
    const first = if (den > 0.0001) clamp01((cross * w.dot(off) - wide * u.dot(off)) / den) else 0.5;
    const k = clamp01((w.dot(off) + first * cross) / wide);
    const h = clamp01((k * cross - u.dot(off)) / long);
    const blade_at = a.add(u.scale(h));
    const flesh = c.add(w.scale(k));

    return .{ .d = blade_at.distance(flesh), .blade = blade_at, .flesh = flesh };
}

fn meet(e: rules.Event) void {
    if (e.by >= slots.len or e.to >= slots.len) return;

    const s = &slots[e.by];
    const foe = &slots[e.to];
    const v = swordmode.view(e.by) orelse return;

    if (!s.live or !foe.live or v.act != e.act) return;

    const hips = outside(foe, vec(foe.joints[body.sk.hips].translation));
    const head = outside(foe, vec(foe.joints[body.head].translation));
    var best: f32 = 9;
    var way: Vec3 = .{};

    for (0..38) |k| {
        const off = -0.036 + @as(f32, @floatFromInt(k)) * 0.002;
        const p = shared.swordpath.forWeapon(swordmode.steelOf(v.slot), v.act, v.t + off);
        const near = between2(place(v.pos, v.yaw, p.hilt), place(v.pos, v.yaw, p.tip), hips, head);

        if (near.d >= best) continue;

        best = near.d;
        way = near.flesh.sub(near.blade);
        s.nick = off;

        if (best <= torso) break;
    }

    const flat: Vec3 = .{ .x = way.x, .z = way.z };
    const far = flat.length();

    s.reach = if (best > torso and far > 0.02) flat.scale(@min(0.34, best - torso) / far) else .{};
    s.met = e.to;
    s.met_w = 1;
}

fn push(slot: u8, dir: Vec3, strength: f32) void {
    if (slot >= slots.len) return;

    const s = &slots[slot];
    const b = Basis.yawed(s.yaw);
    const local: Vec3 = .{ .x = dir.dot(b.x), .y = dir.y, .z = dir.dot(b.z) };

    s.lean_v = s.lean_v.add(local.scale(strength));
    s.twist_v += local.x * strength * 2.8;
}

pub fn update(g: *game_mod.Game, dt: f32) void {
    _ = g;

    if (body.total == 0) return;

    for (&slots, 0..) |*s, i| {
        const v = swordmode.view(@intCast(i)) orelse {
            s.live = false;

            continue;
        };

        step(s, v, dt);
    }
}

const Choice = struct { id: clips.Id, t: f32, loop: bool = false };

fn styled(v: swordmode.View, first: clips.Id) clips.Id {
    return @fromBackingInt(@backingInt(first) + (v.slot + @backingInt(v.kit)) % 3);
}

fn weightOf(slot: u8) f32 {
    return switch (swordmode.steelOf(slot)) {
        2 => 0.12,
        3, 4 => 0.68,
        5 => 1,
        6 => 0.54,
        else => 0.34,
    };
}

fn swingTime(v: swordmode.View) f32 {
    if (!v.act.cuts() or v.act.leaps()) return v.t;
    const spec = rules.spec(v.kit, v.act);
    const before = v.t < spec.open;
    if (!before and v.t <= spec.close) return v.t;
    const start = if (before) 0 else spec.close;
    const span = if (before) spec.open else spec.end - spec.close;
    const f = clamp01((v.t - start) / @max(span, 0.001));
    const bell = 16 * f * f * (1 - f) * (1 - f);
    const mass = weightOf(v.slot);
    const amount = if (before) -0.05 - 0.075 * mass else 0.036 + 0.029 * mass;
    return v.t + span * amount * bell;
}

fn loadCut(pose: *clips.Pose, v: swordmode.View) void {
    if (!v.act.cuts() or v.act.leaps() or v.act == .spincut) return;
    const spec = rules.spec(v.kit, v.act);
    const mass = weightOf(v.slot);
    const prep = smooth(v.t / (spec.open * 0.55)) * (1 - smooth((v.t - spec.open * 0.55) / (spec.open * 0.45)));
    const after = smooth((v.t - spec.close) / 0.089) * (1 - smooth((v.t - spec.close - 0.089) / 0.17));
    const late = smooth(v.t / (spec.open * 0.7)) * (1 - smooth((v.t - spec.open * 0.7) / (spec.open * 0.3)));
    const weight = prep - 0.6 * after;
    const chest = late - 0.85 * after;
    const side: f32 = switch (v.act) {
        .light2, .counter, .dashcut => -1,
        .thrust, .heavy, .risecut => 0,
        else => 1,
    };
    const wind = weight * side * (0.09 + 0.09 * mass);
    const coil = chest * side * (0.085 + 0.09 * mass);
    pose.hip.y -= (0.03 + 0.032 * mass) * (prep + 0.52 * after);
    pose.turns[0] = settle.mul(spin(.{ .y = 1 }, -wind), pose.turns[0]);
    pose.turns[2] = settle.mul(spin(.{ .y = 1 }, wind * 0.4 - coil), pose.turns[2]);
    pose.turns[3] = settle.mul(spin(.{ .x = 1 }, -chest * (0.045 + 0.045 * mass)), pose.turns[3]);
}

fn choose(v: swordmode.View) ?Choice {
    const t = swingTime(v);

    return switch (v.act) {
        .idle => null,
        .light1 => .{ .id = .light1, .t = t },
        .light2 => .{ .id = .light2, .t = t },
        .light3 => .{ .id = .light3, .t = t },
        .light4 => .{ .id = .light4, .t = t },
        .charge => .{ .id = .charge, .t = t },
        .heavy => .{ .id = .heavy, .t = t },
        .thrust => .{ .id = .thrust, .t = t },
        .jumpcut => .{ .id = .jumpcut, .t = t },
        .dodge => .{ .id = .dodge_front, .t = t },
        .block => .{ .id = .block, .t = if (t > 1) 1 + @mod(t - 1, 1) else t },
        .blocked => .{ .id = .blocked, .t = t },
        .bash => .{ .id = .bash, .t = t },
        .counter => .{ .id = .counter, .t = t },
        .hurt => .{ .id = slots[v.slot].struck, .t = t },
        .recoil => .{ .id = .recoil, .t = t },
        .stagger => .{ .id = .stagger, .t = t },
        .broken => .{ .id = .broken, .t = t },
        .finisher => .{ .id = .finisher, .t = t },
        .finished => .{ .id = .finished, .t = t },
        .fall => if (v.prev == .finished) .{ .id = .finished, .t = v.prev_t + t } else .{ .id = .fall, .t = t },
        .dashcut => .{ .id = .dashcut, .t = t },
        .risecut => .{ .id = .risecut, .t = t },
        .spincut => .{ .id = .spincut, .t = t },
        .slam => .{ .id = .slam, .t = t },
        .aloft => .{ .id = .aloft, .t = t },
        .win => .{ .id = styled(v, .win_a), .t = if (t > 1) 1 + @mod(t - 1, 2) else t },
    };
}

fn dodged(v: swordmode.View, out: *clips.Pose) void {
    const kit = @backingInt(v.kit);
    const a = wrapped(v.dir);
    const side: clips.Id = if (a > 0) .dodge_left else .dodge_right;
    const along: clips.Id = if (@abs(a) < std.math.pi * 0.5) .dodge_front else .dodge_back;
    var other: clips.Pose = undefined;

    clips.sample(along, kit, v.t, false, out);
    clips.sample(side, kit, v.t, false, &other);
    // Keep the low backward evasion readable on diagonal inputs. The
    // lateral pose still takes over continuously for a pure sidestep.
    const side_weight = @sin(a) * @sin(a);
    clips.mix(out, &other, if (along == .dodge_back) side_weight * side_weight else side_weight);
}

fn easing(act: rules.Act, from: rules.Act) f32 {
    // The third cut loads its rear foot in the first 100 ms. Retain the
    // outgoing pose and velocity but clear the old follow-through earlier.
    if (act.cuts() and from.cuts()) return 0.036;
    return switch (act) {
        .idle => if (from == .block) 0.075 else 0.12,
        .block => 0.034,
        .blocked, .hurt, .recoil, .stagger, .broken, .finished, .fall, .aloft => 0.028,
        .counter => 0.03,
        .dodge => 0.03,
        .win => 0.12,
        .jumpcut, .slam => 0.045,
        else => 0.038,
    };
}

fn cheered(s: *Slot, seen: swordmode.View, dt: f32) swordmode.View {
    const t = s.won orelse return seen;

    if (!seen.alive or (seen.act != .idle and seen.act != .block and seen.act != .charge)) return seen;

    s.won = t + dt;

    if (t < win_wait) return seen;

    var v = seen;

    v.act = .win;
    v.t = t - win_wait;

    return v;
}

fn step(s: *Slot, seen: swordmode.View, dt: f32) void {
    var v = cheered(s, seen, dt);
    const kit = @backingInt(v.kit);
    const fresh = !s.live or s.opener < 0.1 or v.pos.sub(s.pos).length() > 3;
    const turned = fresh or v.serial != s.serial or v.act != s.act;
    const pace: f32 = if (v.frozen) 0 else if (!turned and dt > 0 and v.act != .idle) clamp01((v.t - s.t) / dt) else 1;
    const flow = dt * pace;
    const was = s.act;

    if (fresh) {
        const intro = s.opener;

        s.* = .{ .live = true, .opener = intro, .pos = v.pos, .yaw = v.yaw, .wait = 0.35 + @mod(seatOf(s) * 0.53, 1) };
        for (&s.feet, stance_feet, stance_toes) |*f, home, toe| {
            f.at = place(v.pos, v.yaw, home.scale(scale));
            f.yaw = v.yaw + toe;
        }
    }

    s.act = v.act;
    s.serial = v.serial;
    s.t = v.t;
    s.kit = v.kit;
    s.clock += flow;
    s.opener += dt;

    if (turned and v.act != was) {
        s.nick = 0;
        s.met_w = 0;
    } else if (!v.frozen) {
        s.nick *= @exp(-14 * dt);
        s.reach = s.reach.scale(@exp(-7 * dt));
        s.met_w = toward(s.met_w, 0, 16, dt);
    }

    if (s.met_w == 0) s.reach = s.reach.scale(@exp(-7 * dt));

    s.reached = s.reached.lerp(s.reach, 1 - @exp(-55 * dt));
    s.pos = v.pos.add(s.reached);
    v.pos = s.pos;
    v.t = @max(0, v.t + s.nick);

    if (v.act != .idle) s.opener = 9;

    const old = s.vel;

    s.vel = s.vel.add(v.vel.sub(s.vel).scale(1 - @exp(-flow * 22)));

    const flat: Vec3 = .{ .x = s.vel.x, .z = s.vel.z };
    const speed = flat.length();
    const free = onFeet(v.act);
    const running = v.act == .idle and v.grounded and (v.run or speed > 4.2);

    s.run = toward(s.run, if (running) smooth((speed - 1.8) / 2) else 0, 16, flow);
    s.air = toward(s.air, if (v.act == .idle and !v.grounded) 0.15 + 0.65 * smooth(above(v.pos) / (0.6 + 0.2 * @max(0, -v.y_vel))) else 0, if (v.grounded) 24 else 15, flow);

    const going = running and (s.running or speed > 2.1);

    const course = if (speed > 0.4) wrapped(std.math.atan2(flat.x, flat.z) - v.yaw) else 0;

    const pull: f32 = if (running) 14 else if (v.act.cuts()) @max(20, 6.2 / rules.spec(v.kit, v.act).open) else 20;

    steer(s, if (running) course else 0, pull, flow);

    const shown = s.yaw;

    s.veer *= @exp(-s.veer_k * flow);
    s.yaw = v.yaw + s.face;

    if (turned and !fresh) {
        s.veer = std.math.clamp(wrapped(shown - s.yaw), -1.9, 1.9);
        s.veer_k = if (v.act.cuts()) @max(20, 5.5 / rules.spec(v.kit, v.act).open) else 13;
    }

    s.yaw += s.veer;

    var pose: clips.Pose = undefined;

    s.hang = if (v.act.leaps() and !v.grounded and v.t > 0.195 and v.t < 0.21) s.hang + flow + (if (pace == 0 and !v.frozen) dt else 0) else if (v.act.leaps() and !v.grounded) s.hang else 0;

    if (choose(v)) |c| {
        if (v.act == .dodge) dodged(v, &pose) else clips.sample(c.id, kit, if (s.hang > 0 and v.act == .jumpcut) @max(c.t, 0.2 + 0.035 * (1 - @exp(-5 * s.hang))) else c.t, c.loop, &pose);

        if (s.hang > 0 and v.act == .jumpcut and !v.grounded) {
            var other: clips.Pose = undefined;

            clips.sample(.stance, kit, 0, true, &other);
            for ([_]usize{ 10, 11, 12, 13, 18, 19, 20, 21 }) |i| pose.turns[i] = clips.between(pose.turns[i], other.turns[i], 0.55 * smooth(s.hang / 0.3));
        }

        if (v.act == .spincut and v.t > 0.62) {
            var other: clips.Pose = undefined;

            clips.sample(.stance, kit, s.clock, true, &other);
            clips.mix(&pose, &other, 0.9 * smooth((v.t - 0.62) / 0.34));
        }
    } else {
        var other: clips.Pose = undefined;

        clips.sample(.stance, kit, s.clock, true, &pose);

        if (s.opener < 1.4 and speed < 0.4) {
            clips.sample(styled(v, .open_a), kit, s.opener, false, &other);
            clips.mix(&pose, &other, smooth((1.4 - s.opener) / 0.25));
        }

        if (going and !s.running) s.phase = strideFor(s, kit, v.yaw + course);

        if (s.run > 0.002) {
            const lap = clips.length(.run, kit);

            s.phase += flow / lap * std.math.clamp(speed / 6.2, 0.55, 1.25);
            clips.sample(.run, kit, s.phase * lap, true, &other);
            clips.mix(&pose, &other, s.run);

            if (s.run > 0.3) {
                const beat = s.phase - @floor(s.phase);

                pose.planted = .{ beat < 0.17, beat > 0.515 and beat < 0.685 };
            }
        }

        if (s.air > 0.002) {
            clips.sample(.air, kit, s.clock, true, &other);
            clips.mix(&pose, &other, s.air);
        }
    }

    s.running = going;
    loadCut(&pose, v);
    var local: settle.Local = undefined;

    @memcpy(local.turns[0..body.total], body.fists[0..body.total]);
    local.hip = pose.hip;

    for (body.bones, pose.turns, 0..) |bone, q, i| {
        local.turns[bone] = if (i == 0) settle.mul(settle.conj(body.rest[body.root]), q) else q;
    }

    if (turned and !fresh) {
        s.moves.capture(&local, body.total, easing(v.act, was), &body.share, if (v.act.cuts()) 6.2 / rules.spec(v.kit, v.act).open else 0);

        if (v.act == .recoil) {
            for (s.moves.joints[0..body.total]) |*j| {
                for (&j.rate) |*x| x.* *= -0.45;
            }
        }
    }

    s.moves.apply(&local, body.total, flow);
    settle.modelOf(body.parents[0..body.total], body.order[0..body.total], body.links[0..body.total], body.sk.hips, &local, s.joints[0..body.total]);
    if (body.root != none) s.joints[body.root].translation = body.bind[body.root].translation;
    for (s.joints[0..body.total]) |*j| j.scale = .{ .x = 1, .y = 1, .z = 1 };

    const push_now = s.vel.sub(old).scale(1 / @max(flow, 0.002));

    sway(s, v, push_now, dt, flow);
    alive(s, v, speed, flow);
    if (going and s.foot_w > 0) handOver(s);

    footwork(s, v, flow, speed, free and !going and (v.grounded or v.act != .idle), turned and was != v.act);
    legs(s, v, &pose, flow);
    if (v.act == .fall or v.act == .finished) restOn(s, v.grounded, flow);
    watch(s, v, flow);
    if (v.act == .spincut) whirl(s, v.t);
    whip(s, v, flow);
    contact(s, dt, v.frozen, rules.Arsenal.reach(swordmode.steelOf(v.slot)));
    if (v.kit == .long) second(s, pose.second);
    shoulders(s);
    show(s, v);
}

fn above(pos: Vec3) f32 {
    const hit = shared.movement.raycast(shared.world.pieces, .{ .x = pos.x, .y = pos.y + 0.3, .z = pos.z }, .{ .y = -1 }, 3) orelse return 2.7;

    return @max(0, hit.t - 0.3);
}

fn steer(s: *Slot, goal: f32, pull: f32, flow: f32) void {
    const off = -wrapped(goal - s.face);
    const gain = s.face_v + off * pull;
    const left = (off + gain * flow) * @exp(-pull * flow);

    s.face_v = gain * @exp(-pull * flow) - left * pull;
    s.face = wrapped(goal + left);
}

const marks = 32;

var strides: [2][marks][2]Vec3 = undefined;
var strode: [2]bool = @splat(false);

fn learnStride(kit: u8) void {
    strode[kit] = true;

    for (&strides[kit], 0..) |*both, n| {
        var pose: clips.Pose = undefined;
        var local: settle.Local = undefined;
        var joints: [settle.most]rl.Transform = undefined;

        clips.sample(.run, kit, clips.length(.run, kit) * @as(f32, @floatFromInt(n)) / marks, true, &pose);
        @memcpy(local.turns[0..body.total], body.fists[0..body.total]);
        local.hip = pose.hip;

        for (body.bones, pose.turns, 0..) |bone, q, i| local.turns[bone] = if (i == 0) settle.mul(settle.conj(body.rest[body.root]), q) else q;

        settle.modelOf(body.parents[0..body.total], body.order[0..body.total], body.links[0..body.total], body.sk.hips, &local, joints[0..body.total]);

        for (both, body.sk.legs) |*at, leg| at.* = vec(joints[leg.end].translation);
    }
}

pub fn stride(kit: u8) []const [2]Vec3 {
    if (!strode[kit]) learnStride(kit);

    return &strides[kit];
}

fn strideFor(s: *const Slot, kit: u8, yaw: f32) f32 {
    const b = Basis.yawed(yaw);
    var best: f32 = 1e9;
    var pick: usize = 0;

    for (stride(kit), 0..) |*both, n| {
        var miss: f32 = 0;

        const beat = @as(f32, @floatFromInt(n)) / marks;
        const down = [2]bool{ beat < 0.17, beat > 0.515 and beat < 0.685 };

        for (both, &s.feet, down) |want, *f, lands| {
            const d = f.was.sub(s.pos).scale(1 / scale);
            const x = d.dot(b.x) - want.x;
            const y = d.y - want.y;
            const z = d.dot(b.z) - want.z;

            miss += x * x + z * z + 2 * y * y + @as(f32, if (lands and f.t < 1) 0.3 else 0);
        }

        if (miss < best) pick = n;
        best = @min(best, miss);
    }

    return @as(f32, @floatFromInt(pick)) / marks;
}

fn onFeet(act: rules.Act) bool {
    return act == .idle or act == .block or act == .charge or act == .win;
}

fn place(pos: Vec3, yaw: f32, local: Vec3) Vec3 {
    const b = Basis.yawed(yaw);

    return pos.add(b.x.scale(local.x)).add(b.y.scale(local.y)).add(b.z.scale(local.z));
}

fn inside(s: *const Slot, world: Vec3) Vec3 {
    const b = Basis.yawed(s.yaw);
    const d = world.sub(s.pos);

    return (Vec3{ .x = d.dot(b.x), .y = d.y, .z = d.dot(b.z) }).scale(1 / scale);
}

fn outside(s: *const Slot, local: Vec3) Vec3 {
    return place(s.pos, s.yaw, local.scale(scale));
}

fn sway(s: *Slot, v: swordmode.View, force: Vec3, dt: f32, flow: f32) void {
    const b = Basis.yawed(s.yaw);
    const goal: Vec3 = if (v.act == .idle or v.act == .block) .{ .x = std.math.clamp(force.dot(b.x) * 0.0125 + s.vel.dot(b.x) * 0.024, -0.3, 0.3), .z = std.math.clamp(force.dot(b.z) * 0.0125 + s.vel.dot(b.z) * 0.024, -0.3, 0.3) } else .{};
    const k: f32 = 150;
    const c: f32 = 17;
    const time = @min(if (v.frozen) dt * 0.35 else @max(flow, dt * 0.35), 0.03);

    s.lean_v = s.lean_v.add(goal.sub(s.lean).scale(k * time)).sub(s.lean_v.scale(@min(1, c * time)));
    s.lean = s.lean.add(s.lean_v.scale(time));
    s.twist_v += (-s.twist * 190 - s.twist_v * 19) * time;
    s.twist += s.twist_v * time;

    const lean: Vec3 = .{ .x = std.math.clamp(s.lean.x, -0.4, 0.4), .y = std.math.clamp(s.lean.y, -0.3, 0.1), .z = std.math.clamp(s.lean.z, -0.4, 0.4) };
    const sk = &body.sk;
    const joints = s.joints[0..body.total];
    const shift: Vec3 = .{ .x = lean.x * 0.16, .y = lean.y * 0.6, .z = lean.z * 0.16 };

    for (joints) |*j| {
        j.translation.x += shift.x;
        j.translation.y += shift.y;
        j.translation.z += shift.z;
    }

    const tip = spin(.{ .x = 1 }, lean.z * 0.34);
    const roll = spin(.{ .z = 1 }, -lean.x * 0.34);
    const yaw = spin(.{ .y = 1 }, std.math.clamp(s.twist, -0.5, 0.5) * 0.4);
    const q = settle.mul(yaw, settle.mul(tip, roll));

    ride.turn(sk, joints, sk.spine1, q);
    ride.turn(sk, joints, sk.spine2, q);
    ride.turn(sk, joints, sk.neck, settle.conj(q));
}

fn cleared(s: *const Slot, board: Shield) Shield {
    const wide: f32 = 0.33;
    const room = std.math.clamp(board.at.y - s.pos.y - 0.02, 0.03, wide);
    const need = @sqrt(@max(0, 1 - (room / wide) * (room / wide)));

    if (@abs(board.face.y) >= need) return board;

    const flat: Vec3 = .{ .x = board.face.x, .z = board.face.z };
    const face = flat.scale(@sqrt(@max(0, 1 - need * need)) / @max(flat.length(), 0.001)).add(.{ .y = if (board.face.y < -0.3) -need else need });

    return .{ .at = board.at, .face = face, .up = board.up.sub(face.scale(board.up.dot(face))).normalize() };
}

const shuffles = [_]Vec3{ .{ .x = 0.05, .z = 0.03 }, .{ .x = 0.02, .z = -0.05 }, .{ .x = -0.05, .z = 0.02 }, .{ .x = 0.03, .z = 0.06 }, .{ .x = -0.03, .z = -0.03 } };

fn seatOf(s: *const Slot) f32 {
    return @floatFromInt((@intFromPtr(s) - @intFromPtr(&slots)) / @sizeOf(Slot));
}

fn alive(s: *Slot, v: swordmode.View, speed: f32, flow: f32) void {
    const waits = v.grounded and onFeet(v.act);
    const seat = seatOf(s);

    s.calm = toward(s.calm, if (waits) clamp01(1.15 - speed * 0.25) else 0, if (waits) 5 else 18, flow);

    if (waits and speed < 0.25 and v.act != .charge) {
        s.wait -= flow;

        if (s.wait <= 0) {
            s.steps +%= 1;
            s.shuffle = shuffles[(s.steps + @as(usize, @trunc(seat)) * 2) % shuffles.len];
            s.wait = 0.95 + 0.4 * @sin(s.clock * 3.1 + seat * 2.1);
        }
    } else if (speed > 0.6 or !waits) s.shuffle = .{};

    s.shuffled = s.shuffled.lerp(s.shuffle, 1 - @exp(-5 * flow));

    const flat = @sqrt(s.vel.x * s.vel.x + s.vel.z * s.vel.z);
    const course = if (flat > 0.3) wrapped(std.math.atan2(s.vel.x, s.vel.z) - v.yaw) else 0;
    const along = if (waits and s.run < 0.5) @sin(course) * smooth((@cos(course) + 0.8) / 0.5) * clamp01(flat / 1.4) else 0;

    s.hips = toward(s.hips, along * 0.7, 9, flow);

    if (@abs(s.hips) > 0.002) {
        const joints = s.joints[0..body.total];
        const back = spin(.{ .y = 1 }, -s.hips * 0.5);

        ride.turn(&body.sk, joints, body.sk.hips, spin(.{ .y = 1 }, s.hips));
        ride.turn(&body.sk, joints, body.sk.spine1, back);
        ride.turn(&body.sk, joints, body.sk.spine2, back);
    }

    weigh(s, v, waits, flow);

    if (s.calm < 0.01) return;

    const t = s.clock + seat * 1.7;
    const w = s.calm;
    const side = 0.03 * @sin(t * 1.25) + 0.010 * @sin(t * 2.7 + 0.7);
    const fore = 0.022 * @sin(t * 0.9 + 1.9);
    const shift: Vec3 = .{ .x = (side + s.shuffled.x * 0.7) * w, .y = (-0.011 + 0.011 * @cos(t * 2.5)) * w, .z = (fore + s.shuffled.z * 0.7) * w };
    const joints = s.joints[0..body.total];
    const sk = &body.sk;

    for (joints) |*j| j.translation = xyz(vec(j.translation).add(shift));

    const breath = @sin(t * 2.2);

    ride.turn(sk, joints, sk.spine1, settle.mul(spin(.{ .y = 1 }, 0.05 * w * @sin(t * 0.8)), spin(.{ .z = 1 }, side * 1.1 * w)));
    ride.turn(sk, joints, sk.spine2, spin(.{ .x = 1 }, (0.012 - 0.036 * breath) * w));

    for (body.clavicles, [2]f32{ 1, -1 }) |bone, way| ride.turn(sk, joints, bone, spin(.{ .z = 1 }, way * 0.05 * breath * w));

    const drift = spin(.{ .x = 0.82, .y = 0.57 }, (0.045 * @sin(t * 2.2 - 0.9) + 0.03 * @sin(t * 0.83 + 2.1)) * w);

    ride.turn(sk, joints, sk.arms[1].root, drift);
    if (v.kit == .shield) ride.turn(sk, joints, sk.arms[0].root, spin(.{ .x = 1 }, (0.035 * @sin(t * 2.2 - 1.3)) * w));
}

fn airborne(f: *const Foot) f32 {
    return if (f.t < 1) @sin(std.math.pi * f.t) else 0;
}

fn sunk(s: *const Slot, hip: Vec3) f32 {
    const long = body.leg * 0.99;
    var low: f32 = -0.16;

    for (&s.feet, body.sk.legs) |*f, leg| {
        const at = inside(s, f.at);
        const dx = at.x - hip.x;
        const dz = at.z - hip.z;
        const reach = @sqrt(@max(0.05, long * long - dx * dx - dz * dz));
        const root = hip.y + vec(s.joints[leg.root].translation).y - vec(s.joints[body.sk.hips].translation).y;

        low = @max(low, root - reach - body.bind[leg.end].translation.y - airborne(f) * 0.06);
    }

    return @min(low, 0.4);
}

fn weigh(s: *Slot, v: swordmode.View, waits: bool, flow: f32) void {
    const joints = s.joints[0..body.total];
    const sk = &body.sk;
    const b = Basis.yawed(s.yaw);
    const treads = waits and s.run < 0.5 and s.foot_w > 0.5;
    const pace = clamp01(@sqrt(s.vel.x * s.vel.x + s.vel.z * s.vel.z) / 2.6);

    s.ready = toward(s.ready, if (waits) 1 - s.run else 0, if (waits) 9 else 24, flow);

    var shift: Vec3 = .{};
    var roll: f32 = 0;
    var turn: f32 = 0;

    if (treads) {
        for (&s.feet, 0..) |*f, i| {
            if (f.t >= 1) continue;

            const up = @sin(std.math.pi * f.t);
            const way: f32 = if (i == 0) -1 else 1;

            shift.y += up;
            shift.x += way * up;
            roll += way * up;
        }

        const split = s.feet[0].at.sub(s.feet[1].at);

        turn = std.math.clamp((split.dot(b.z) - 0.45) * 0.55, -0.34, 0.34) * pace;
    }

    if (v.act == .aloft and !v.grounded) {
        const beat = s.clock * 8.5 + seatOf(s);

        ride.turn(sk, joints, sk.hips, settle.mul(spin(.{ .y = 1 }, 0.3 * @sin(v.t * 5)), spin(.{ .x = 1 }, std.math.clamp(s.vel.y * 0.075, -0.55, 0.5))));
        ride.turn(sk, joints, sk.spine2, spin(.{ .x = 1 }, 0.1 * @sin(beat)));

        for (sk.arms, sk.legs, 0..) |arm, leg, i| {
            const off: f32 = @floatFromInt(i);

            ride.turn(sk, joints, arm.root, spin(.{ .x = 1 }, 0.32 * @sin(beat + off * 2.2)));
            ride.turn(sk, joints, leg.root, spin(.{ .x = 1 }, 0.24 * @sin(beat * 0.8 + off * 2.6)));
        }
    }

    s.gait = s.gait.lerp(shift, 1 - @exp(-19 * flow));
    s.roll = toward(s.roll, roll, 17, flow);
    s.turn = toward(s.turn, turn, 15, flow);
    s.chest = toward(s.chest, s.turn, 9, flow);

    const steps: usize = @intFromFloat(std.math.clamp(@ceil(flow * 120), 1, 8));
    const h = @min(flow, 0.066) / @as(f32, @floatFromInt(steps));

    for (0..steps) |_| {
        s.fall_v += (-150 * s.fall - 17 * s.fall_v) * h;
        s.fall += s.fall_v * h;
    }

    const dip = std.math.clamp(s.fall, -0.02, 0.2);
    const gives: f32 = if (v.act.cuts() and !v.act.leaps()) 0.35 else 1;

    s.tall = toward(s.tall, if (v.act == .win) 1 else 0, if (v.act == .win) 4 else 12, flow);
    s.low = s.ready * (crouch * (1 - 0.8 * s.tall) + 0.03 * pace - 0.036 * s.gait.y * pace) + dip * gives;

    var by: Vec3 = .{ .x = s.gait.x * 0.034 * pace * s.ready };

    if (s.tall > 0.01) {
        const hip = vec(joints[sk.hips].translation);
        const mid = inside(s, s.feet[0].at.lerp(s.feet[1].at, 0.5 + 0.2 * (airborne(&s.feet[0]) - airborne(&s.feet[1])))).sub(hip);

        by.x += mid.x * 0.85 * s.tall;
        by.z += mid.z * 0.85 * s.tall;

        const due = sunk(s, hip.add(by));

        s.low = if (due > s.low) std.math.lerp(s.low, due, smooth(s.tall * 3)) else std.math.lerp(s.low, due, smooth(s.tall));
    }

    by.y = -s.low;

    for (joints) |*j| j.translation = xyz(vec(j.translation).add(by));

    const bend = s.ready * 0.15 + dip * gives * 2.2;

    ride.turn(sk, joints, sk.hips, settle.mul(spin(.{ .y = 1 }, -s.turn * s.ready), spin(.{ .z = 1 }, s.roll * 0.055 * pace * s.ready)));
    ride.turn(sk, joints, sk.spine1, settle.mul(spin(.{ .y = 1 }, s.chest * 0.85 * s.ready), spin(.{ .x = 1 }, bend * 0.6)));
    ride.turn(sk, joints, sk.spine2, settle.mul(spin(.{ .y = 1 }, s.chest * 0.75 * s.ready), settle.mul(spin(.{ .z = 1 }, -s.roll * 0.05 * pace * s.ready), spin(.{ .x = 1 }, bend * 0.5))));
    ride.turn(sk, joints, sk.neck, spin(.{ .x = 1 }, -bend * 0.8));

    if (s.tall > 0.01) {
        const spine = vec(joints[body.head].translation).sub(vec(joints[sk.hips].translation)).normalize();
        const axis = spine.cross(.{ .y = 1 });
        const n = axis.length();

        if (n > 0.01) {
            const q = spin(axis.scale(1 / n), std.math.atan2(n, spine.y) * 0.3 * s.tall);

            ride.turn(sk, joints, sk.spine1, q);
            ride.turn(sk, joints, sk.spine2, q);
            ride.turn(sk, joints, body.head, settle.conj(q));
        }
    }

    s.raise = toward(s.raise, if (v.act == .idle and v.grounded and v.alive) 1 - s.run else 0, if (v.act == .idle) 9 else 26, flow);

    if (s.raise < 0.01) return;

    ride.turn(sk, joints, sk.arms[1].root, settle.mul(spin(.{ .y = 1 }, -0.12 * s.raise), spin(.{ .x = 1 }, -0.42 * s.raise)));
    ride.turn(sk, joints, sk.arms[1].end, spin(.{ .x = 1 }, 0.2 * s.raise));
    if (v.kit == .shield) ride.turn(sk, joints, sk.arms[0].root, settle.mul(spin(.{ .y = 1 }, 0.1 * s.raise), spin(.{ .x = 1 }, -0.36 * s.raise)));
}

fn footwork(s: *Slot, v: swordmode.View, flow: f32, speed: f32, on: bool, switched: bool) void {
    const joints = s.joints[0..body.total];

    if (!on) {
        s.foot_w = toward(s.foot_w, 0, if (v.act == .idle or v.act == .dodge) 18 else 30, flow);

        return;
    }

    if (s.foot_w < 0.5 or (switched and s.foot_w < 1)) {
        for (&s.feet, body.sk.legs, body.toes) |*f, leg, toe| {
            const now = if (f.known) f.was else outside(s, vec(joints[leg.end].translation));
            const rest = body.bind[toe].translation;
            const bent = f.toe.sub(f.was);

            if (f.known and bent.x * bent.x + bent.z * bent.z > 0.0004) {
                f.yaw = wrapped(std.math.atan2(bent.x, bent.z) - std.math.atan2(rest.x - body.bind[leg.end].translation.x, rest.z - body.bind[leg.end].translation.z));
            }

            f.at = .{ .x = now.x, .y = s.pos.y, .z = now.z };
            f.t = 1;
            f.rest = 0;

            const high = now.y - s.pos.y - body.bind[leg.end].translation.y * scale - f.ground;

            if (high > 0.035 and v.grounded) {
                f.t = 0.12;
                f.span = 0.2;
                f.from = f.at;
                f.from_yaw = f.yaw;
                f.lift = 0.035;
                f.carry = high;
            }
        }
    }

    s.foot_w = 1;

    const pace = clamp01(speed / 3.3);
    const near = clamp01(speed / 1.6);
    const won = v.act == .win;
    const span: f32 = if (won) 0.36 else 0.24 - 0.045 * near;
    const travel: Vec3 = .{ .x = s.vel.x, .z = s.vel.z };
    var late: [2]f32 = undefined;

    for (&s.feet, stance_feet, stance_toes, &late) |*f, home, toe, *over| {
        const side: usize = if (toe > 0) 0 else 1;
        const rest = if (won) place(s.pos, v.yaw, rest_feet[side].scale(scale)) else place(s.pos, v.yaw + s.hips, home.add(s.shuffle).scale(scale * (1 - 0.5 * near)));
        const facing = if (won) v.yaw + rest_toes[side] else v.yaw + s.hips + toe * (1 - 0.5 * near);

        f.rest += flow;

        if (f.t < 1) {
            f.t = @min(1, f.t + flow / f.span);
            if (f.t < 0.8) {
                f.to = rest.add(travel.scale(f.span * (1 - f.t) + span * 0.5));
                f.to_yaw = facing;
            }

            const k = smooth((f.t - 0.03) / 0.94);

            f.at = f.from.lerp(f.to, k);
            f.at.y = s.pos.y;
            f.yaw = f.from_yaw + wrapped(f.to_yaw - f.from_yaw) * k;
            if (f.t >= 1) f.rest = 0;
            over.* = -1;

            continue;
        }

        const lag: Vec3 = .{ .x = f.at.x - rest.x, .z = f.at.z - rest.z };

        if (lag.length() > drag and !won) {
            const held_at = rest.add(lag.scale(drag / lag.length()));

            f.at.x = held_at.x;
            f.at.z = held_at.z;
        }

        const gap = f.at.sub(rest);
        const off = @sqrt(gap.x * gap.x + gap.z * gap.z);
        const reach = 0.06 + speed * span * 0.44;
        const swung = @abs(wrapped(f.yaw - facing));
        const fresh = f.rest < 0.09 and off < 0.34 and speed < 1;
        const settled = speed < 0.15 and f.rest > 0.16 and off > 0.035;
        const behind = speed < 0.3 or gap.x * travel.x + gap.z * travel.z < 0;

        over.* = if (fresh) -1 else if (off > 0.55) off * 3 else if (off > reach and behind) off / reach else if (settled) off * 4 else if (swung > 0.42) swung else -1;
    }

    const poised = s.feet[0].t >= 1 and s.feet[1].t >= 1 and @min(s.feet[0].rest, s.feet[1].rest) > 0.14;

    if (poised and speed > 0.2 and speed < 2.6 and late[0] <= 0 and late[1] <= 0) {
        const ahead = s.feet[0].at.sub(s.feet[1].at).dot(travel);

        late[if (ahead > 0) 0 else 1] = 1;
    }

    const first: usize = if (late[0] > late[1]) 0 else 1;

    if (late[first] <= 0) return;

    const f = &s.feet[first];
    const other = &s.feet[1 - first];

    if (other.t < (if (won) @as(f32, 1) else 0.92) and (won or late[first] < 1.7)) return;

    f.from = f.at;
    f.from_yaw = f.yaw;
    f.to = f.at;
    f.to_yaw = f.yaw;
    f.t = 0;
    f.span = span;
    f.lift = std.math.clamp(0.03 + late[first] * 0.02 + pace * 0.07, 0.035, 0.13);
}

fn handOver(s: *Slot) void {
    s.foot_w = 0;

    for (&s.feet, body.toes) |*f, toe| {
        if (f.known) f.slip = f.toe.sub(outside(s, vec(s.joints[toe].translation).add(.{ .y = s.low })));
    }
}

fn stands(s: *Slot, f: *Foot, at: Vec3, grounded: bool, flow: f32) void {
    const dx = at.x - f.probed.x;
    const dz = at.z - f.probed.z;

    if (dx * dx + dz * dz > 0.0012 or @abs(s.pos.y - f.probed.y) > 0.25) {
        const under = floor(at.x, at.z, s.pos.y);

        f.probed = .{ .x = at.x, .y = s.pos.y, .z = at.z };
        f.height = if (under) |u| u.y else s.pos.y;
        f.normal = if (under) |u| (if (u.normal.y > 0.65) u.normal else .{ .y = 1 }) else .{ .y = 1 };
    }

    const goal = if (grounded) std.math.clamp(f.height - s.pos.y, -0.45, 0.45) else 0;

    f.ground = toward(f.ground, goal, 26, flow);
}

fn tilted(s: *const Slot, normal: Vec3, weight: f32) Quat {
    const b = Basis.yawed(s.yaw);
    const n: Vec3 = .{ .x = normal.dot(b.x), .y = normal.y, .z = normal.dot(b.z) };
    const axis: Vec3 = .{ .x = n.z, .z = -n.x };
    const long = axis.length();

    return if (long < 0.01) .{ .x = 0, .y = 0, .z = 0, .w = 1 } else spin(axis.scale(1 / long), std.math.atan2(long, n.y) * weight);
}

fn restOn(s: *Slot, grounded: bool, flow: f32) void {
    const joints = s.joints[0..body.total];
    const low = smooth((0.55 - joints[body.sk.hips].translation.y) / 0.25);

    if (low < 0.01 or !grounded) return;

    stands(s, &s.feet[0], s.pos, true, flow);
    s.bed = s.bed.lerp(s.feet[0].normal, 1 - @exp(-12 * flow)).normalize();

    const q = tilted(s, s.bed, low);

    for (joints) |*j| {
        j.translation = settle.turned(q, j.translation);
        j.rotation = settle.mul(q, j.rotation);
    }
}

fn speedOf(s: *const Slot) f32 {
    return @sqrt(s.vel.x * s.vel.x + s.vel.z * s.vel.z);
}

fn stepTo(s: *Slot, i: usize, end: usize, ankle: Vec3, turn: Quat, knee: Vec3) void {
    const joints = s.joints[0..body.total];

    ride.placeFoot(&body.sk, joints, i, xyz(ankle), xyz(knee), false);
    ride.turn(&body.sk, joints, end, settle.mul(turn, settle.conj(joints[end].rotation)));
}

fn legs(s: *Slot, v: swordmode.View, pose: *const clips.Pose, flow: f32) void {
    const sk = &body.sk;
    const joints = s.joints[0..body.total];
    var ankles: [2]Vec3 = undefined;
    var turns: [2]Quat = undefined;
    var knees: [2]Vec3 = undefined;
    const lying = joints[sk.hips].translation.y < 0.34;

    for (sk.legs, &s.feet, 0..) |leg, *f, i| {
        const bind = body.bind[leg.end];
        const clip = vec(joints[leg.end].translation).add(.{ .y = s.low });
        const shown = outside(s, clip);
        const planted = pose.planted[i] and s.foot_w < 0.5 and !lying and (v.grounded or v.act != .idle);

        const lift: f32 = if (planted) 0 else if (!v.grounded) 1 else clamp01((clip.y - bind.translation.y) / 0.07);

        if (f.known and !lying and lift < 1 and (planted or s.foot_w < 0.5)) {
            const slid = f.toe.sub(outside(s, vec(joints[body.toes[i]].translation)));

            f.ease(if (s.running) 18 else 28, flow);

            const kept: Vec3 = .{ .x = slid.x, .y = f.slip.y, .z = slid.z };
            const loose: f32 = if (planted) 0 else if (s.running) 1 else 0.25 + 0.75 * lift;

            f.slip = kept.lerp(f.slip, loose);
            f.slip_v = f.slip_v.scale(loose);

            const n = f.slip.length();
            const most: f32 = if (v.act == .blocked) 0.16 else 0.42 - 0.14 * s.run;

            if (n > most) f.slip = f.slip.scale(most / n);
        } else f.ease(28, flow);

        var ankle = inside(s, shown.add(f.slip));

        ankle.y = clip.y + f.slip.y / scale;

        var turn = joints[leg.end].rotation;
        const w = s.foot_w;
        const thigh = vec(joints[leg.root].translation);
        const shin = vec(joints[leg.mid].translation);
        var knee = shin.sub(thigh).normalize();

        f.sole = toward(f.sole, w, 30, flow);

        if (w > 0.001 or f.sole > 0.001) {
            const up = if (f.t < 1) @sin(std.math.pi * std.math.pow(f32, f.t, 0.86)) else 0;
            const behind = thigh.z - inside(s, f.at).z;
            const off = if (f.t < 1) @sin(std.math.pi * clamp01(f.t * 1.6)) * 0.5 - 0.18 * smooth((f.t - 0.55) / 0.3) * (1 - f.t) * 3 else 0.34 * smooth((behind - 0.2) / 0.26) * clamp01(speedOf(s) / 1.5);

            f.heel = toward(f.heel, off, 30, flow);

            const heel = f.heel + (if (i == 1) 0.12 * (1 - s.tall) else 0);
            const yaw = f.yaw - s.yaw;
            var at = inside(s, f.at);

            f.carry *= @exp(-13 * flow);

            at.y = bind.translation.y + (f.lift * up + f.carry) / scale + @sin(@max(heel, 0)) * sole * 0.9;
            const hop = @min(0.08, ankle.sub(at).length() * 0.4) * 4 * w * (1 - w);

            ankle = ankle.lerp(at, w);
            ankle.y += hop;
            turn = clips.between(turn, settle.mul(spin(.{ .y = 1 }, yaw), settle.mul(spin(.{ .x = 1 }, heel), bind.rotation)), f.sole);
            knee = knee.lerp(.{ .x = 0.6 * @sin(yaw) + (if (i == 0) @as(f32, 0.02) else -0.02), .y = 0.15, .z = 0.6 + 0.4 * @cos(yaw) }, f.sole * 0.65);
        }

        const strain = clamp01(f.slip.flatLength() / 0.15) * (1 - w);

        if (strain > 0.001) {
            const line = ankle.sub(thigh).normalize();
            const front = vec(joints[body.toes[i]].translation).sub(vec(joints[leg.end].translation));
            const ahead: Vec3 = .{ .x = front.x, .z = front.z };
            const side = knee.sub(line.scale(knee.dot(line)));
            const fore = ahead.sub(line.scale(ahead.dot(line)));

            knee = side.add(fore.normalize().scale(0.3 * strain));
        }

        if (!lying) {
            stands(s, f, outside(s, ankle), v.grounded, flow);
            turn = settle.mul(tilted(s, f.normal, if (v.grounded) clamp01(1.4 - (ankle.y - bind.translation.y) * 8) else 0), turn);
            ankle.y += f.ground / scale;
        }

        ankles[i] = ankle;
        turns[i] = turn;
        knees[i] = knee;
    }

    if (s.run > 0.02) for (sk.legs, &ankles) |leg, *ankle| {
        const hip = vec(joints[leg.root].translation);
        const long = body.leg * 0.978;
        const down = hip.y - ankle.y - 0.05;
        const room = @sqrt(@max(0.01, long * long - down * down));
        const dx = ankle.x - hip.x;
        const dz = ankle.z - hip.z;
        const far = @sqrt(dx * dx + dz * dz);

        const loose = room * 0.88;

        if (far <= loose) continue;

        const kept = loose + (room - loose) * (1 - @exp((loose - far) / (room - loose)));
        const k = (1 - kept / far) * s.run;

        ankle.x -= dx * k;
        ankle.z -= dz * k;
    };

    var drop: f32 = 0;

    for (sk.legs, ankles) |leg, ankle| {
        const hip = vec(joints[leg.root].translation);
        const long = body.leg * 0.992;
        const dx = ankle.x - hip.x;
        const dz = ankle.z - hip.z;

        drop = @max(drop, hip.y - (ankle.y + @sqrt(@max(long * long - dx * dx - dz * dz, 0.02))));
    }

    s.sink = if (drop > s.sink) toward(s.sink, drop, 60, @max(flow, 0.001)) else toward(s.sink, drop, 12, flow);

    if (!lying) for (joints) |*j| {
        j.translation.y -= s.sink;
    };

    if (!lying) {
        var under: [2]f32 = @splat(0);

        for (sk.legs, ankles, turns, knees, body.toes, &under, 0..) |leg, ankle, turn, knee, toe, *low, i| {
            stepTo(s, i, leg.end, ankle, turn, knee);
            low.* = @max(0, body.bind[toe].translation.y + s.feet[i].ground / scale - joints[toe].translation.y);
        }

        const rise = @max(under[0], under[1]);

        if (rise > 0.001) {
            for (joints) |*j| j.translation.y += rise;
            for (sk.legs, ankles, turns, knees, under, 0..) |leg, ankle, turn, knee, low, i| stepTo(s, i, leg.end, ankle.add(.{ .y = low }), turn, knee);
        }
    }

    for (sk.legs, 0..) |leg, i| {
        s.feet[i].was = outside(s, vec(joints[leg.end].translation));
        s.feet[i].toe = outside(s, vec(joints[body.toes[i]].translation));
        const grounded = joints[body.toes[i]].translation.y - body.bind[body.toes[i]].translation.y - s.feet[i].ground / scale < 0.046;
        s.feet[i].planted = v.grounded and !lying and grounded and (if (s.foot_w > 0.5) s.feet[i].t >= 1 else pose.planted[i]);
        s.feet[i].known = true;
    }
}

fn watch(s: *Slot, v: swordmode.View, flow: f32) void {
    const sk = &body.sk;
    const joints = s.joints[0..body.total];
    const heed: f32 = switch (v.act) {
        .idle, .block, .blocked, .charge, .dodge => 1,
        .recoil, .hurt, .bash => 0.6,
        .stagger, .broken, .finished, .fall, .aloft, .spincut => 0,
        else => if (v.act.cuts()) 0.7 else 0,
    };
    var goal: [2]f32 = .{ 0, 0 };
    var tilt: f32 = 0;

    if (v.foe != rules.none) {
        if (swordmode.view(v.foe)) |foe| {
            const to = foe.pos.sub(v.pos);
            const far = @max(@sqrt(to.x * to.x + to.z * to.z), 0.6);
            const front = settle.turned(settle.mul(joints[body.head].rotation, settle.conj(body.bind[body.head].rotation)), .{ .z = 1 });
            const side = std.math.clamp(wrapped(std.math.atan2(to.x, to.z) - s.yaw), -1.15, 1.15);
            const down = std.math.clamp(-std.math.atan2(to.y, far), -0.5, 0.5);

            goal[0] = std.math.clamp(wrapped(side - std.math.atan2(front.x, front.z)), -0.9, 0.9) * heed;
            goal[1] = std.math.clamp(down + std.math.asin(std.math.clamp(front.y, -1, 1)), -0.6, 0.6) * heed;
            if (v.act.cuts()) tilt = std.math.clamp(-std.math.atan2(to.y, far), -0.45, 0.45);
        }
    }

    for (&s.look, goal) |*now, to| now.* = toward(now.*, to, 14, flow);
    s.aim = toward(s.aim, tilt, 18, flow);

    if (@abs(s.aim) > 0.002) {
        const q = spin(.{ .x = 1 }, s.aim * 0.4);

        ride.turn(sk, joints, sk.spine1, q);
        ride.turn(sk, joints, sk.spine2, q);
    }

    const front = settle.turned(settle.mul(joints[body.head].rotation, settle.conj(body.bind[body.head].rotation)), .{ .z = 1 });
    const level = std.math.atan2(front.x, front.z);
    const q = settle.mul(spin(.{ .y = 1 }, s.look[0] * 0.5), spin(.{ .x = @cos(level), .z = -@sin(level) }, s.look[1] * 0.5));

    ride.turn(sk, joints, sk.neck, q);
    ride.turn(sk, joints, body.head, q);
}

const Palm = struct { grip: Vec3, along: Vec3, thumb: Vec3, inward: Vec3 };

fn shoulders(s: *Slot) void {
    const sk = &body.sk;
    const joints = s.joints[0..body.total];

    for (sk.arms, body.clavicles, 0..) |arm, bone, i| {
        const chest = settle.mul(joints[bone].rotation, settle.conj(body.bind[bone].rotation));
        const rest = vec(settle.turned(chest, xyz(vec(body.bind[arm.mid].translation).sub(vec(body.bind[arm.root].translation))))).normalize();
        const now = vec(joints[arm.mid].translation).sub(vec(joints[arm.root].translation));
        const axis = rest.cross(now.normalize());
        const n = axis.length();
        const angle = std.math.atan2(n, rest.dot(now.normalize()));
        const share = @min(0.45, 0.4 * @max(0, angle - 0.7));

        if (share < 0.01 or n < 0.01) continue;

        const wrist = joints[arm.end];

        ride.turn(sk, joints, bone, spin(axis.scale(1 / n), share));
        ride.hold(sk, joints, i, wrist.translation, xyz(now));
        ride.turn(sk, joints, arm.end, settle.mul(wrist.rotation, settle.conj(joints[arm.end].rotation)));
    }
}

fn palmOf(joints: []const rl.Transform, arm: usize) Palm {
    const hand = body.sk.hands[arm];
    const wrist = vec(joints[body.sk.arms[arm].end].translation);
    const middle = vec(joints[hand.middle].translation);
    const thumb = vec(joints[hand.index].translation).sub(vec(joints[hand.pinky].translation)).normalize();
    const along = middle.sub(wrist).normalize();
    const inward = if (arm == 1) thumb.cross(along) else along.cross(thumb);

    return .{ .grip = wrist.lerp(middle, 0.78).add(inward.scale(0.035)), .along = along, .thumb = thumb, .inward = inward };
}

fn moveHand(s: *Slot, arm: usize, by: Vec3) void {
    const sk = &body.sk;
    const joints = s.joints[0..body.total];
    const limb = sk.arms[arm];
    const kept = joints[limb.end].rotation;
    const elbow = vec(joints[limb.mid].translation).sub(vec(joints[limb.root].translation));

    const from = vec(joints[limb.root].translation);
    const wrist = vec(joints[limb.end].translation);
    const near = @min(arm_room, wrist.sub(from).length());
    var goal = wrist.add(by).sub(from);
    const long = goal.length();

    if (arm == 1 and long < near) goal = (if (long > 0.01) goal else wrist.sub(from)).normalize().scale(near);

    ride.hold(sk, joints, arm, xyz(from.add(goal)), xyz(elbow));
    ride.turn(sk, joints, limb.end, settle.mul(kept, settle.conj(joints[limb.end].rotation)));
}

fn fade(t: *Touch, dt: f32, frozen: bool) void {
    if (t.hold > 0) {
        t.w = toward(t.w, 1, 70, dt);
        if (!frozen) t.hold -= dt;
    } else t.w = toward(t.w, 0, 26, dt);
}

fn contact(s: *Slot, dt: f32, frozen: bool, reach: f32) void {
    const joints = s.joints[0..body.total];

    fade(&s.blade_touch, dt, frozen);
    fade(&s.shield_touch, dt, frozen);

    if (s.blade_touch.w > 0.01) {
        const at = inside(s, s.blade_touch.at);
        const palm = palmOf(joints, 1);
        const along = std.math.clamp(at.sub(palm.grip).dot(palm.thumb), 0.25, reach / scale);
        var gap = at.sub(palm.grip.add(palm.thumb.scale(along)));
        const n = gap.length();

        if (n > 0.28) gap = gap.scale(0.28 / n);
        const weight = s.blade_touch.w;

        moveHand(s, 1, gap.scale(weight));

        const to = at.sub(palmOf(joints, 1).grip);
        if (to.length() > 0.12) aimBlade(s, to.normalize(), weight);
    }

    glance(s, dt, frozen);

    s.shove += if (frozen) @max(0, @min(dt, 0.07 - s.shove)) else dt;

    if (s.shove < 0.6 and (s.act == .block or s.act == .blocked)) {
        const w = smooth(s.shove / 0.05) * @exp(-7 * @max(0, s.shove - 0.07));

        moveHand(s, if (s.kit == .shield) 0 else 1, (Vec3{ .x = -0.03, .y = 0.05, .z = 0.24 }).scale(w));
    }

    if (s.shield_touch.w > 0.01 and s.kit == .shield) {
        const at = inside(s, s.shield_touch.at);
        const board = boardOf(joints);
        var gap = at.sub(board.at);
        const n = gap.length();

        if (n > 0.2) gap = gap.scale(0.2 / n);
        moveHand(s, 0, gap.scale(s.shield_touch.w * 0.8));
    }
}

fn halt(e: rules.Event) void {
    if (e.to >= slots.len or e.by >= slots.len) return;

    const s = &slots[e.to];
    const v = swordmode.view(e.to) orelse return;
    const z = Basis.yawed(v.yaw).z;
    var board: Shield = slots[e.by].blade.shield orelse .{ .at = e.at, .face = z.neg(), .up = .{ .y = 1 } };

    if (slots[e.by].kit == .shield) board.at = board.at.add(board.face.scale(shield_thick));

    var t = v.t;
    var f = shared.swordpath.forWeapon(swordmode.steelOf(v.slot), v.act, t);

    for (0..9) |_| {
        if (!pierces(place(v.pos, v.yaw, f.hilt), place(v.pos, v.yaw, f.tip), board)) break;

        t -= 1.0 / 120.0;
        f = shared.swordpath.forWeapon(swordmode.steelOf(v.slot), v.act, t);
    }

    const way = f.tip.sub(f.hilt).normalize();
    const at = inside(s, board.at.add(board.face.scale(0.01))).scale(scale);
    var gap = at.sub(f.hilt.add(way.scale(std.math.clamp(at.sub(f.hilt).dot(way), 0.3, rules.Arsenal.reach(swordmode.steelOf(v.slot))))));
    const n = gap.length();

    if (n > 0.24) gap = gap.scale(@min(n - 0.24, 0.26) / n) else gap = .{};

    const before = shared.swordpath.forWeapon(swordmode.steelOf(v.slot), v.act, t - 0.05);

    s.stop = .{
        .grip = f.hilt.add(gap).scale(1 / scale),
        .way = way,
        .back = f.hilt.lerp(before.hilt, 0.55).add(gap).add(.{ .y = 0.03 }).scale(1 / scale),
        .turned = way.lerp(before.tip.sub(before.hilt).normalize(), 0.7).add(.{ .y = 0.12 }).normalize(),
        .serial = v.serial,
        .hold = 0.05,
    };
}

fn pierces(hilt: Vec3, tip: Vec3, board: Shield) bool {
    const near = hilt.sub(board.at).dot(board.face);
    const far = tip.sub(board.at).dot(board.face);

    if (far > 0.01) return false;
    if (near < 0.02) return true;

    return hilt.lerp(tip, near / (near - far)).sub(board.at).length() < 0.6;
}

fn glance(s: *Slot, dt: f32, frozen: bool) void {
    const stop = &s.stop;

    if (stop.hold > 0) {
        stop.w = toward(stop.w, 1, 90, dt);
        if (!frozen) stop.hold -= dt;
    } else if (stop.w > 0 and !frozen) {
        const chained = s.serial != stop.serial;

        stop.since += dt;
        if (stop.since > 0.1 or chained) stop.w = @max(0, stop.w - dt * @as(f32, if (chained) 9 else 4.6));
    }

    if (stop.w < 0.01) return;

    const w = smooth(stop.w);
    const k = 1 - @exp(-22 * stop.since);

    aimBlade(s, stop.way.lerp(stop.turned, k).normalize(), w);
    moveHand(s, 1, stop.grip.lerp(stop.back, k).sub(palmOf(s.joints[0..body.total], 1).grip).scale(w));
}

fn whirl(s: *Slot, t: f32) void {
    const w = smooth((t - 0.1) / 0.16) * (1 - smooth((t - 0.5) / 0.22));

    if (w < 0.01) return;

    const joints = s.joints[0..body.total];
    const sk = &body.sk;

    ride.turn(sk, joints, sk.spine1, spin(.{ .z = 1 }, -0.13 * w));
    ride.turn(sk, joints, sk.spine2, spin(.{ .z = 1 }, -0.19 * w));
    ride.turn(sk, joints, sk.neck, spin(.{ .z = 1 }, 0.16 * w));
}

fn whip(s: *Slot, v: swordmode.View, flow: f32) void {
    const goal = palmOf(s.joints[0..body.total], 1).thumb;

    if (flow <= 0) return;

    const previous = s.swing_was;
    s.swing_was = goal;
    if (previous.length() < 0.5 or v.act == .fall or previous.dot(goal) < -0.3) {
        s.swing = goal;
        s.swing_v = .{};
        return;
    }

    const mass = weightOf(v.slot);
    const hz = 49 - 17 * mass;
    const steps: usize = @intFromFloat(std.math.clamp(@ceil(flow * 120), 1, 8));
    const h = @min(flow, 0.066) / @as(f32, @floatFromInt(steps));
    const decay = @exp(-hz * h);
    for (0..steps) |i| {
        const t = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(steps));
        const target = previous.lerp(goal, t);
        const offset = s.swing.sub(target);
        const change = s.swing_v.add(offset.scale(hz));
        s.swing = target.add(offset.add(change.scale(h)).scale(decay));
        s.swing_v = s.swing_v.sub(change.scale(hz * h)).scale(decay);
    }

    const off = s.swing.sub(goal);
    const n = off.length();
    const limit = 0.072 + 0.11 * mass;
    var w = 1 - @max(s.stop.w, s.blade_touch.w);
    if (v.act.cuts()) {
        const spec = rules.spec(v.kit, v.act);
        w *= 1 - smooth((v.t - spec.open + 0.06) / 0.06) * (1 - smooth((v.t - spec.close) / 0.065));
    } else if (v.act == .finisher or v.act == .finished) w = 0;
    if (n > 0.001 and w > 0) aimBlade(s, goal.add(off.scale(w * limit / @sqrt(limit * limit + n * n))).normalize(), 1);
}

fn aimBlade(s: *Slot, goal: Vec3, weight: f32) void {
    const joints = s.joints[0..body.total];
    const palm = palmOf(joints, 1);
    const axis = palm.thumb.cross(goal);
    const n = axis.length();

    if (n < 0.001) return;

    const angle = std.math.atan2(n, palm.thumb.dot(goal)) * weight;

    ride.turn(&body.sk, joints, body.sk.arms[1].end, spin(axis.scale(1 / n), angle));
    moveHand(s, 1, palm.grip.sub(palmOf(joints, 1).grip));
}

fn boardOf(joints: []const rl.Transform) Shield {
    const arm = body.sk.arms[0];
    const elbow = vec(joints[arm.mid].translation);
    const wrist = vec(joints[arm.end].translation);
    const palm = palmOf(joints, 0);
    const along = wrist.sub(elbow).normalize();
    const back = palm.inward.neg();
    const face = back.sub(along.scale(back.dot(along))).normalize();
    const up = palm.thumb.sub(along.scale(palm.thumb.dot(along)));

    return .{ .at = elbow.lerp(wrist, 0.72).add(face.scale(shield_gap)), .face = face, .up = up.sub(face.scale(up.dot(face))).normalize() };
}

fn second(s: *Slot, weight: f32) void {
    if (weight < 0.01) return;

    const joints = s.joints[0..body.total];
    const right = palmOf(joints, 1);
    const left = palmOf(joints, 0);
    const want = right.grip.sub(right.thumb.scale(0.17));

    moveHand(s, 0, want.sub(left.grip).scale(weight));
}

fn show(s: *Slot, v: swordmode.View) void {
    const joints = s.joints[0..body.total];
    const palm = palmOf(joints, 1);
    const b = Basis.yawed(s.yaw);
    const way = struct {
        fn of(basis: Basis, d: Vec3) Vec3 {
            return basis.x.scale(d.x).add(basis.y.scale(d.y)).add(basis.z.scale(d.z));
        }
    }.of;
    const hilt = outside(s, palm.grip);
    const dir = way(b, palm.thumb);
    const board = boardOf(joints);

    s.blade = .{
        .hilt = hilt,
        .tip = hilt.add(dir.scale(rules.Arsenal.reach(swordmode.steelOf(v.slot)))),
        .edge = way(b, palm.along),
        .shield = if (v.kit == .shield) cleared(s, .{ .at = outside(s, board.at), .face = way(b, board.face), .up = way(b, board.up) }) else null,
    };
}

test {
    _ = @import("swordlab.zig");
}
