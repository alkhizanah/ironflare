const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const Kind = enum(u8) { patrol, frigate };

pub const Mount = struct { at: Vec3, rest: f32 = 0, arc: f32 };

pub const Spec = struct {
    name: [:0]const u8,
    dir: [:0]const u8,
    length: f32,
    beam: f32,
    draft: f32,
    top_side: f32,
    deck: f32,
    top: f32,
    astern: f32,
    push: f32,
    launch: f32,
    coast: f32,
    spool: f32,
    helm: f32,
    turn: f32,
    answer: f32,
    grip: f32,
    scrub: f32,
    pivot: f32,
    hp: f32,
    missiles: u8,
    big: bool,
    guns: []const Mount,
    gun_gap: f32,
    gun_rate: f32,
    gun_up: Vec3,
    gun_long: f32,
    gun_apart: f32,
    radar_at: ?Vec3 = null,
    launch_at: [2]Vec3,
    flak_at: [2]Vec3,
    roll: f32,
    squat: f32,
    dig: f32,
    sink: f32,
    float: f32,
    rise: f32,
    sway: [3]f32,
    calm: f32,
    feel: f32,
    slam: f32,
};

pub const specs = [_]Spec{
    .{ .name = "Skimmer", .dir = "ship_patrol", .length = 12, .beam = 4.4, .draft = 0.91, .top_side = 4.6, .deck = 1.0, .top = 52, .astern = 21, .push = 29, .launch = 0.3, .coast = 0.3, .spool = 10, .helm = 13, .turn = 1.72, .answer = 9, .grip = 3.1, .scrub = 0.26, .pivot = 0.16, .hp = 1700, .missiles = 2, .big = false, .guns = &.{.{ .at = vec(-0.01, 1.28, 3.43), .arc = 2.5 }}, .gun_gap = 0.075, .gun_rate = 2.6, .gun_up = vec(0, 0.25, 0), .gun_long = 1.8, .gun_apart = 0.12, .launch_at = .{ vec(0.7, 2.6, -1.5), vec(-0.7, 2.6, -1.5) }, .flak_at = .{ vec(0.12, 2.1, -3.9), vec(-0.12, 2.1, -3.9) }, .roll = -0.42, .squat = 0.15, .dig = 0.07, .sink = 9, .float = 0.36, .rise = 0.3, .sway = .{ 6.5, 5.6, 7 }, .calm = 0.42, .feel = 1.6, .slam = 3.6 },
    .{ .name = "Grimtide", .dir = "ship_frigate", .length = 72, .beam = 8.2, .draft = 2.4, .top_side = 17, .deck = 2.7, .top = 43, .astern = 17, .push = 14, .launch = 0.35, .coast = 0.09, .spool = 6, .helm = 10, .turn = 0.94, .answer = 5.5, .grip = 2.5, .scrub = 0.4, .pivot = 0.14, .hp = 4200, .missiles = 6, .big = true, .guns = &.{ .{ .at = vec(0, 4.849, 19.25), .arc = 2.3 }, .{ .at = vec(0, 3.3, -18.833), .rest = std.math.pi, .arc = 2.3 } }, .gun_gap = 2.3, .gun_rate = 1.25, .gun_up = vec(0.079, 1.842, -0.65), .gun_long = 5.45, .gun_apart = 0.284, .radar_at = vec(0, 14.28, 1.802), .launch_at = .{ vec(2.7, 8, 11.6), vec(-2.7, 8, 11.6) }, .flak_at = .{ vec(2.4, 4.9, -27), vec(-2.4, 4.9, -27) }, .roll = 0.22, .squat = 0.026, .dig = 0.022, .sink = 15, .float = 0, .rise = 0.5, .sway = .{ 1.8, 1.4, 1.9 }, .calm = 0.4, .feel = 2, .slam = 0.85 },
};

pub const Tick = struct { ahead: f32 = 0, turn: f32 = 0, push: f32 = 0, boost: bool = false };

pub const surge_time: f32 = 5;
pub const surge_rest: f32 = 9;
const surge_least: f32 = 0.4;
const surge_gain: f32 = 0.32;
const surge_kick: f32 = 0.24;

pub const lock_need: f32 = 1;
pub const lock_reach: f32 = 1500;
pub const lock_cone: f32 = 0.955;
pub const missile_damage: f32 = 1100;
pub const missile_reload: f32 = 8;
pub const missile_gap: f32 = 0.8;
pub const make: guided.Make = .{ .top = 290, .push = 180, .turn = 0.3, .fuel = 7, .view = 1.35, .reach = 5 };
pub const rise: f32 = 0.45;
pub const lead_speed: f32 = 220;
pub const strike: guided.Make = .{ .top = 120, .push = 80, .turn = 1.7, .fuel = 11, .view = 3, .reach = 4 };
pub const strike_lead: f32 = 100;
pub const strike_reach: f32 = 1200;
pub const list_most: f32 = 0.17;
pub const settle_most: f32 = 0.22;
pub const wreck_time: f32 = 22;

pub const mounts = 2;
pub const gun_stagger: f32 = 0.08;
pub const shell_speed: f32 = 270;
pub const shell_pull: f32 = 15;
pub const flak_speed: f32 = 620;
pub const flak_reach: f32 = 900;
pub const flak_near: f32 = 13;
pub const flak_damage: f32 = 40;
const flak_gap: f32 = 0.1;
const flak_heat: f32 = 0.034;
const flak_cool: f32 = 0.26;

pub const Ship = struct {
    active: bool = false,
    kind: Kind = .patrol,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    yaw: f32 = 0,
    prev_yaw: f32 = 0,
    ahead: f32 = 0,
    side: f32 = 0,
    spin: f32 = 0,
    rudder: f32 = 0,
    throttle: f32 = 0,
    drive: f32 = 0,
    swing: f32 = 0,
    heel: f32 = 0,
    trim: f32 = 0,
    rise: f32 = 0,
    heel_rate: f32 = 0,
    trim_rate: f32 = 0,
    rise_rate: f32 = 0,
    prev_heel: f32 = 0,
    prev_trim: f32 = 0,
    dip: f32 = 0,
    slam: f32 = 0,
    slam_wait: f32 = 0,
    fuel: f32 = 1,
    surge: f32 = 0,
    surging: bool = false,
    list: f32 = 0,
    stuck: f32 = 0,
    shed: f32 = 0,
    clock: f32 = 0,
    hp: f32 = 0,
    wreck: f32 = 0,
    missiles: u8 = 0,
    missile_wait: f32 = 0,
    missile_load: f32 = 0,
    lock: guided.Lock = .{},
    gun_yaw: [mounts]f32 = @splat(0),
    gun_lift: [mounts]f32 = @splat(0),
    gun_wait: [mounts]f32 = @splat(0),
    gun_side: bool = false,
    kick: [mounts]f32 = @splat(0),
    flak_wait: f32 = 0,
    flak_heat: f32 = 0,
    flak_hot: bool = false,
    flak_side: bool = false,
    rail: bool = false,

    pub fn spec(s: Ship) Spec {
        return specs[@backingInt(s.kind)];
    }

    pub fn alive(s: Ship) bool {
        return s.active and s.hp > 0;
    }

    pub fn forward(s: Ship) Vec3 {
        return vec(@sin(s.yaw), 0, @cos(s.yaw));
    }

    pub fn across(s: Ship) Vec3 {
        return vec(@cos(s.yaw), 0, -@sin(s.yaw));
    }

    pub fn vel(s: Ship) Vec3 {
        return s.forward().scale(s.ahead).add(s.across().scale(s.side + s.swing));
    }

    pub fn aground(s: Ship) bool {
        return s.stuck > 0;
    }

    pub fn hurt(s: Ship) f32 {
        return math.clamp01(1 - s.hp / s.spec().hp);
    }

    pub fn crippled(s: Ship) f32 {
        return math.clamp01((s.hurt() - 0.45) / 0.55);
    }

    pub fn middle(s: Ship) Vec3 {
        return s.pos.add(.{ .y = s.spec().deck * 0.8 });
    }
};

pub const Water = struct {
    ctx: *const anyopaque,
    depth: *const fn (*const anyopaque, f32, f32) f32,
    free: *const fn (*const anyopaque, Vec3) bool,
    wave: ?*const fn (*const anyopaque, f32, f32) f32 = null,

    fn waveAt(w: Water, p: Vec3) f32 {
        const f = w.wave orelse return 0;

        return f(w.ctx, p.x, p.z);
    }
};

const thruster: f32 = 0.4;
const wash: f32 = 0.75;
const weight: f32 = 10.5;
const push_speed: f32 = 2.2;
const compass = blk: {
    var out: [8]Vec3 = undefined;

    for (&out, 0..) |*o, k| {
        const a = @as(f32, @floatFromInt(k)) * std.math.tau / 8.0;

        o.* = vec(@sin(a), 0, @cos(a));
    }

    break :blk out;
};
const glance: f32 = 2.4;
const probes = [_][2]f32{ .{ 0, 0.5 }, .{ 0.62, 0.36 }, .{ -0.62, 0.36 }, .{ 1, 0.12 }, .{ -1, 0.12 }, .{ 1, -0.14 }, .{ -1, -0.14 }, .{ 0.95, -0.36 }, .{ -0.95, -0.36 }, .{ 0.8, -0.5 }, .{ -0.8, -0.5 }, .{ 0, -0.5 } };

pub fn spawn(kind: Kind, pos: Vec3, yaw: f32) Ship {
    const s = specs[@backingInt(kind)];

    return .{ .active = true, .kind = kind, .pos = pos, .prev = pos, .yaw = yaw, .prev_yaw = yaw, .hp = s.hp, .missiles = s.missiles };
}

pub fn probe(s: Ship, pos: Vec3, yaw: f32, k: usize) Vec3 {
    const sp = s.spec();
    const f = vec(@sin(yaw), 0, @cos(yaw));
    const r = vec(@cos(yaw), 0, -@sin(yaw));

    return pos.add(f.scale(probes[k][1] * sp.length)).add(r.scale(probes[k][0] * sp.beam * 0.5));
}

const Touch = struct { hit: bool = false, normal: Vec3 = .{}, twist: f32 = 0, soft: bool = true };

fn shoal(w: Water, p: Vec3, need: f32) bool {
    return w.depth(w.ctx, p.x, p.z) < need;
}

fn blocked(w: Water, p: Vec3) bool {
    return !w.free(w.ctx, p.add(.{ .y = 0.8 }));
}

fn outward(w: Water, p: Vec3, solid: bool, back: Vec3) Vec3 {
    var out: Vec3 = .{};

    if (solid) {
        for (compass) |way| {
            for ([_]f32{ 1, 2.5, 5 }) |far| {
                if (blocked(w, p.add(way.scale(far)))) continue;

                out = out.add(way.scale(1 / far));

                break;
            }
        }
    } else {
        const e: f32 = 3;

        out = vec(w.depth(w.ctx, p.x + e, p.z) - w.depth(w.ctx, p.x - e, p.z), 0, w.depth(w.ctx, p.x, p.z + e) - w.depth(w.ctx, p.x, p.z - e));
    }

    return if (out.flatLength() > 0.02) out.normalize() else back;
}

fn touching(s: Ship, w: Water, pos: Vec3, yaw: f32) Touch {
    const sp = s.spec();
    const need = sp.draft * 0.85;
    var out: Touch = .{};

    for (0..probes.len) |k| {
        const p = probe(s, pos, yaw, k);
        const solid = blocked(w, p);

        if (!solid and !shoal(w, p, need)) continue;

        out.hit = true;

        if (solid) out.soft = false;

        const arm_at = p.sub(pos);
        const n = outward(w, p, solid, vec(-arm_at.x, 0, -arm_at.z).normalize());

        out.normal = out.normal.add(n);
        out.twist += (arm_at.z * n.x - arm_at.x * n.z) / (sp.length * 0.5);
    }

    if (!out.hit) return out;

    out.normal = if (out.normal.flatLength() > 0.05) out.normal.normalize() else s.forward().scale(if (s.ahead > 0) -1 else 1);
    out.twist = std.math.clamp(out.twist, -1, 1);

    return out;
}

fn settle(s: Ship, w: Water, from: Vec3, yaw: f32, stride: f32) ?Vec3 {
    var p = from;

    for (0..7) |k| {
        const t = touching(s, w, p, yaw);

        if (!t.hit) return p;

        p = p.add(t.normal.scale(stride * @as(f32, @floatFromInt(k + 1))));
    }

    return null;
}

pub fn steer(ahead: f32, turn: f32) Tick {
    const edge = @max(@abs(ahead), @abs(turn));

    if (edge < 0.02) return .{};

    const scale = @min(1, std.math.hypot(ahead, turn)) / edge;
    const travel = @max(0, @abs(ahead) * scale - 0.12 * @abs(turn) * scale);

    return .{ .ahead = std.math.sign(ahead) * @min(1, travel * 1.2), .turn = turn * scale };
}

pub const Contact = struct { shift: Vec3, closing: f32 };

pub fn contact(large: Ship, small: Ship) ?Contact {
    const delta = small.pos.sub(large.pos);
    const reach = (large.spec().length + small.spec().length) * 0.55;

    if (@abs(delta.x) > reach or @abs(delta.z) > reach) return null;

    const axes = [_]Vec3{ large.across(), large.forward(), small.across(), small.forward() };
    const spans = [_]f32{ large.spec().beam, large.spec().length, small.spec().beam, small.spec().length };
    var depth: f32 = 1e6;
    var normal: Vec3 = .{};

    for (axes) |axis| {
        const centre = delta.dot(axis);
        var width: f32 = 0;

        for (axes, spans) |side, size| width += @abs(side.dot(axis)) * size;

        const overlap = width * 0.5 - @abs(centre);

        if (overlap <= 0) return null;
        if (overlap >= depth) continue;

        normal = if (centre < 0) axis.scale(-1) else axis;
        depth = overlap;
    }

    const sweep = vec(delta.z, 0, -delta.x).scale(large.spin);
    const into = large.vel().add(sweep).sub(small.vel()).dot(normal);

    return .{ .shift = normal.scale(depth + 0.02), .closing = @max(0, into) };
}

pub fn fits(s: Ship, w: Water) bool {
    return !touching(s, w, s.pos, s.yaw).hit;
}

pub fn step(s: *Ship, w: Water, c: Tick, dt: f32) void {
    const sp = s.spec();

    s.prev = s.pos;
    s.prev_yaw = s.yaw;
    s.clock += dt;

    const want = std.math.clamp(c.ahead, -1, 1);

    burn(s, c.boost and want > 0.2, dt);

    s.throttle = math.approach(s.throttle, want, sp.spool * dt);
    s.rudder = math.approach(s.rudder, std.math.clamp(c.turn, -1, 1), sp.helm * dt);

    const before = s.ahead;

    s.ahead += propel(s.*) * dt;

    if (want == 0 and @abs(s.ahead) < 0.05) s.ahead = 0;

    const way = s.ahead / sp.top;
    const flow = math.clamp01(@abs(way) * 3);
    const bite = flow * (1 - 0.22 * math.clamp01(way * way));
    const still = (thruster + wash * @max(0, s.throttle)) * (1 - flow);
    const hold = (bite + still) * (if (s.ahead < -0.4) @as(f32, -1) else 1);

    // Counter-helm checks an existing turn sooner than coasting the wheel.
    const target_spin = -s.rudder * sp.turn * hold + s.shed * sp.turn * 0.55 * (1 - @abs(s.rudder)) * @abs(want);
    const checking = target_spin * s.spin < 0 or @abs(target_spin) < @abs(s.spin) * 0.5;
    s.spin += (target_spin - s.spin) * @min(1, dt * sp.answer * (if (checking) @as(f32, 2.3) else 1));
    s.swing = -s.spin * sp.pivot * sp.length * flow;

    move(s, w, dt);

    const turned = wrap(s.yaw - s.prev_yaw);
    const ahead = s.ahead;

    s.ahead += (ahead * (@cos(turned) - 1) + s.side * @sin(turned)) * sp.scrub;
    s.side += -ahead * @sin(turned) + s.side * (@cos(turned) - 1);
    // Water across the keel resists broadside drift at speed. Keep the
    // existing stern swing and low-speed docking thrusters.
    const grip = sp.grip + @abs(way) * (if (sp.big) @as(f32, 0.85) else 3.2);
    s.side += (c.push * push_speed - s.side) * @min(1, dt * grip);
    s.drive += ((s.ahead - before) / dt / sp.push - s.drive) * @min(1, dt * 7);

    ride(s, w, dt);
}

fn burn(s: *Ship, asked: bool, dt: f32) void {
    const was = s.surge;

    if (!asked or s.fuel <= 0) s.surging = false else if (s.fuel > surge_least) s.surging = true;

    s.fuel = if (s.surging) @max(0, s.fuel - dt / surge_time) else @min(1, s.fuel + dt / surge_rest);
    s.surge = math.approach(s.surge, if (s.surging) 1 else 0, dt * (if (s.surging) @as(f32, 4) else 1.6));

    if (s.surging) s.ahead += s.spec().top * surge_kick * (s.surge - was);
}

fn propel(s: Ship) f32 {
    const sp = s.spec();
    const drag = sp.push / (sp.top * sp.top);
    const top = sp.top * (1 - 0.4 * s.crippled()) * (1 + surge_gain * s.surge);
    const water = -drag * s.ahead * @abs(s.ahead) - sp.coast * s.ahead * (1 - @abs(s.throttle));

    const early = 1 + sp.launch * math.clamp01(1 - s.ahead / (sp.top * 0.7));

    if (s.throttle >= 0) return drag * top * top * s.throttle * early * (if (s.ahead < 0) @as(f32, 1.4) else 1) + water;

    if (s.ahead > 0) return sp.push * 1.25 * s.throttle + water;

    return sp.push * 0.75 * s.throttle * (1 - math.clamp01(s.ahead * s.ahead / (sp.astern * sp.astern)));
}

fn hump(p: f32) f32 {
    const climb = math.clamp01(p / 0.32);
    const over = math.clamp01((p - 0.32) / 0.45);

    return climb * climb * (3 - 2 * climb) * (1 - 0.6 * over * over * (3 - 2 * over));
}

fn spring(gap: f32, rate: f32, quick: f32, calm: f32) f32 {
    return quick * quick * gap - 2 * calm * quick * rate;
}

fn ride(s: *Ship, w: Water, dt: f32) void {
    const sp = s.spec();
    const long = sp.length * 0.42;
    const wide = sp.beam * 0.45;
    const f = s.forward().scale(long);
    const r = s.across().scale(wide);
    const fore = w.waveAt(s.pos.add(f)) * sp.feel;
    const aft = w.waveAt(s.pos.sub(f)) * sp.feel;
    const left = w.waveAt(s.pos.add(r)) * sp.feel;
    const right = w.waveAt(s.pos.sub(r)) * sp.feel;
    const way = s.ahead / sp.top;
    const quick = math.clamp01(way);
    const lean = std.math.clamp(s.spin * s.ahead / (sp.turn * sp.top), -1, 1) * sp.roll;

    s.prev_heel = s.heel;
    s.prev_trim = s.trim;

    const rise_goal = (fore + aft + left + right) * 0.25 + sp.rise * quick * quick;
    const trim_goal = (fore - aft) / (2 * long) + sp.squat * hump(quick) + sp.dig * std.math.clamp(s.drive, -1.2, 1.2);
    const heel_goal = (left - right) / (2 * wide) * 0.7 + lean + s.list * s.crippled() * list_most;

    s.rise_rate += std.math.clamp(spring(rise_goal - s.rise, s.rise_rate, sp.sway[0], sp.calm), -weight, 60) * dt;
    s.trim_rate += spring(trim_goal - s.trim, s.trim_rate, sp.sway[1], sp.calm) * dt;
    s.heel_rate += spring(heel_goal - s.heel, s.heel_rate, sp.sway[2], sp.calm + 0.1) * dt;
    s.rise += s.rise_rate * dt;
    s.trim += s.trim_rate * dt;
    s.heel += s.heel_rate * dt;

    const dip = fore - s.rise - long * (s.trim - sp.squat * hump(quick));
    const closing = (dip - s.dip) / dt;

    s.dip = dip;
    s.slam = @max(0, s.slam - dt * 2.5);
    s.slam_wait = @max(0, s.slam_wait - dt);

    if (dip < 0 or s.slam_wait > 0 or closing < sp.slam or quick < 0.35) return;

    s.slam = math.clamp01(0.3 + (closing - sp.slam) / (sp.slam * 2.2));
    s.slam_wait = if (sp.big) 2.4 else 0.55;
    s.trim_rate += s.slam * (if (sp.big) @as(f32, 0.012) else 0.35);
    s.ahead *= 1 - 0.03 * s.slam;
}

fn free(s: *Ship, w: Water, dt: f32) bool {
    const now = touching(s.*, w, s.pos, s.yaw);

    if (!now.hit) return false;

    const go = s.vel().scale(dt);
    const out = @max(0, go.dot(now.normal));

    s.pos = s.pos.add(now.normal.scale(out + dt * 1.5));
    s.ahead = std.math.clamp(s.ahead, -3, 3);
    s.stuck = 0.7;

    return true;
}

fn move(s: *Ship, w: Water, dt: f32) void {
    if (free(s, w, dt)) return;

    const turned = s.yaw + s.spin * dt;
    const go = s.vel().scale(dt);
    const next = s.pos.add(go);
    const hit = touching(s.*, w, next, turned);

    s.stuck = if (hit.hit and hit.soft) 0.7 else @max(0, s.stuck - dt);

    if (!hit.hit) {
        s.shed = math.approach(s.shed, 0, dt * 2.5);
        s.pos = next;
        s.yaw = turned;

        return;
    }

    s.shed = std.math.clamp(hit.twist * 4, -1, 1);

    const stride = 0.04 + go.flatLength() * 0.3;

    if (settle(s.*, w, next, turned, stride)) |p| {
        s.pos = p;
        s.yaw = turned;
    } else if (settle(s.*, w, next, s.yaw, stride)) |p| {
        s.pos = p;
        s.spin *= 0.5;
    } else {
        s.ahead *= 0.6;
        s.spin *= -0.2;
    }

    const v = s.forward().scale(s.ahead).add(s.across().scale(s.side));
    const into = v.dot(hit.normal);

    if (into < 0) {
        const kept = v.sub(hit.normal.scale(into));

        s.spin = std.math.clamp(s.spin - into * hit.twist * glance * dt, -s.spec().turn, s.spec().turn);
        s.ahead = kept.dot(s.forward());
        s.side = kept.dot(s.across()) * 0.8;
    }

    s.ahead *= 1 - dt * (if (hit.soft) @as(f32, 0.5) else 0.9);
}

pub fn arm(s: *Ship, dt: f32) void {
    for (&s.gun_wait) |*w| w.* = @max(0, w.* - dt);
    for (&s.kick) |*k| k.* *= @exp(-dt * 3.4);

    s.flak_wait = @max(0, s.flak_wait - dt);
    s.flak_heat = @max(0, s.flak_heat - dt * flak_cool);

    if (s.flak_heat < 0.25) s.flak_hot = false;

    s.missile_wait = @max(0, s.missile_wait - dt);

    if (s.missiles < s.spec().missiles) {
        s.missile_load += dt;

        if (s.missile_load >= missile_reload) {
            s.missile_load = 0;
            s.missiles += 1;
        }
    } else s.missile_load = 0;
}

pub fn takeMissile(s: *Ship) bool {
    if (!s.alive() or s.missiles == 0 or s.missile_wait > 0 or !s.lock.full) return false;

    s.missiles -= 1;
    s.missile_wait = missile_gap;

    return true;
}

pub fn takeRound(s: *Ship, k: usize) bool {
    if (!s.alive() or s.gun_wait[k] > 0) return false;

    const sp = s.spec();

    for (sp.guns, 0..) |_, n| {
        s.gun_wait[n] = @max(s.gun_wait[n], if (n == k) sp.gun_gap else sp.gun_gap * gun_stagger);
    }

    s.gun_side = !s.gun_side;

    return true;
}

pub fn takeFlak(s: *Ship) bool {
    if (!s.alive() or s.flak_hot or s.flak_wait > 0) return false;

    s.flak_wait = flak_gap;
    s.flak_heat += flak_heat + flak_cool * flak_gap;
    s.flak_side = !s.flak_side;

    if (s.flak_heat >= 1) {
        s.flak_heat = 1;
        s.flak_hot = true;
    }

    return true;
}

pub fn recoil(s: *Ship, k: usize) void {
    const way = s.spec().guns[k].rest + s.gun_yaw[k];

    s.kick[k] = 1;

    if (!s.spec().big) return;

    s.heel_rate += @sin(way) * 0.075;
    s.trim_rate += @cos(way) * 0.012;
}

pub const Lob = struct { lift: f32, time: f32 };

pub fn lob(far: f32, up: f32) Lob {
    const v = shell_speed * shell_speed;
    const x = @max(1, far);
    const inside = v * v - shell_pull * (shell_pull * x * x + 2 * up * v);
    const lift = if (inside <= 0) std.math.pi / 4.0 else std.math.atan((v - @sqrt(inside)) / (shell_pull * x));

    return .{ .lift = lift, .time = x / (shell_speed * @cos(lift)) };
}

pub fn blastOn(gap: f32, radius: f32, amount: f32) f32 {
    return if (gap < radius) amount * (1 - gap / radius) else 0;
}

pub fn strikeFrom(at: Vec3, target: Vec3, moving: Vec3) Vec3 {
    const to = guided.lead(at, strike_lead, target, moving).sub(at);
    const far = to.flatLength();
    const flat = vec(to.x, 0, to.z).normalize();

    return flat.add(.{ .y = 0.35 + 0.35 * math.clamp01(far / 500) }).normalize();
}

pub fn off(s: Ship, k: usize, yaw: f32) f32 {
    return wrap(yaw - s.yaw - s.spec().guns[k].rest);
}

pub fn bears(s: Ship, k: usize, yaw: f32) bool {
    return @abs(off(s, k, yaw)) < s.spec().guns[k].arc;
}

pub fn aim(s: *Ship, k: usize, yaw: f32, lift: f32, dt: f32) void {
    const sp = s.spec();
    const ok = bears(s.*, k, yaw);

    s.gun_yaw[k] = math.approach(s.gun_yaw[k], if (ok) off(s.*, k, yaw) else 0, sp.gun_rate * dt);
    s.gun_lift[k] = math.approach(s.gun_lift[k], if (ok) std.math.clamp(lift, -0.25, 1.1) else 0, sp.gun_rate * 0.7 * dt);
}

pub fn settled(s: Ship, k: usize, yaw: f32) bool {
    return bears(s, k, yaw) and @abs(off(s, k, yaw) - s.gun_yaw[k]) < 0.06;
}

pub fn wrap(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}

pub fn swell(x: f32, z: f32, t: f32) f32 {
    return 0.3 * @sin(x * 0.094 + z * 0.076 - t * 1.09) + 0.17 * @sin(z * 0.19 - x * 0.071 - t * 1.41 + 1.3) + 0.08 * @sin(x * 0.3 - z * 0.217 - t * 1.9 + 4.1);
}

const Pool = struct {
    wall: f32 = 1e9,
    shore: f32 = 1e9,
    deep: f32 = 60,

    fn depthAt(ctx: *const anyopaque, _: f32, z: f32) f32 {
        const p: *const Pool = @ptrCast(@alignCast(ctx));

        return if (z > p.shore) @max(-3, p.deep * (1 - (z - p.shore) / 60)) else p.deep;
    }

    fn freeAt(ctx: *const anyopaque, at: Vec3) bool {
        const p: *const Pool = @ptrCast(@alignCast(ctx));

        return at.z < p.wall;
    }

    fn water(p: *const Pool) Water {
        return .{ .ctx = p, .depth = depthAt, .free = freeAt };
    }
};

const tick: f32 = 1.0 / 60.0;

test "a ship at full speed grounds on a beach and can back off" {
    for (std.enums.values(Kind)) |kind| {
        const pool: Pool = .{ .shore = 200, .deep = 20 };
        var s = spawn(kind, .{}, 0);

        for (0..60 * 90) |_| {
            step(&s, pool.water(), .{ .ahead = 1 }, tick);
            try std.testing.expect(fits(s, pool.water()));
        }

        try std.testing.expect(s.aground());
        try std.testing.expect(@abs(s.ahead) < 3);

        const stuck = s.pos.z;

        for (0..60 * 12) |_| step(&s, pool.water(), .{ .ahead = -1 }, tick);

        try std.testing.expect(s.pos.z < stuck - 10);
    }
}

test "a ship left in water that is too shallow slides back out" {
    for (std.enums.values(Kind)) |kind| {
        const pool: Pool = .{ .shore = 0, .deep = 20 };
        var s = spawn(kind, vec(0, 0, if (kind == .patrol) 58 else 40), 0.3);

        try std.testing.expect(!fits(s, pool.water()));

        for (0..60 * 40) |_| step(&s, pool.water(), .{ .ahead = -1 }, tick);

        try std.testing.expect(fits(s, pool.water()));
    }
}

test "a pier stops a ship at any speed" {
    for ([_]f32{ 10, 40, 90, 400 }) |speed| {
        const pool: Pool = .{ .wall = 80 };
        var s = spawn(.patrol, .{}, 0.4);

        s.ahead = speed;

        for (0..600) |_| {
            step(&s, pool.water(), .{ .ahead = 1 }, tick);
            try std.testing.expect(fits(s, pool.water()));
        }

        try std.testing.expect(s.pos.z < 80);
    }
}

test "a thumb can pivot at rest, back up or hold full diagonal power" {
    try std.testing.expectEqual(@as(f32, 0), steer(0.08, 0.99).ahead);
    try std.testing.expect(steer(-0.72, 0.69).ahead < -0.95);
    try std.testing.expect(steer(0.71, -0.71).ahead > 0.99);
    try std.testing.expect(steer(0.71, -0.71).turn < -0.99);
}

test "ramming separates the full hull and only counts closing speed" {
    var ship = spawn(.frigate, .{}, 0);
    var boat = spawn(.patrol, vec(0, 0, 41), 0);

    ship.ahead = 36;
    boat.ahead = 8;
    const hit = contact(ship, boat).?;
    try std.testing.expectApproxEqAbs(@as(f32, 28), hit.closing, 0.01);
    boat.pos = boat.pos.add(hit.shift);
    try std.testing.expect(contact(ship, boat) == null);

    boat.pos = vec(6, 0, 21);
    try std.testing.expectEqual(@as(f32, 0), contact(ship, boat).?.closing);
    boat.side = 16;
    try std.testing.expectEqual(@as(f32, 0), contact(ship, boat).?.closing);
    ship.spin = 0.8;
    boat.side = 0;
    try std.testing.expect(contact(ship, boat).?.closing > 15);

    boat.yaw = std.math.pi / 2.0;
    boat.pos = vec(9, 0, 18);
    boat.pos = boat.pos.add(contact(ship, boat).?.shift);
    try std.testing.expect(contact(ship, boat) == null);
}

test "the frigate is slower and heavier than the patrol boat" {
    const pool: Pool = .{};
    var a = spawn(.patrol, .{}, 0);
    var b = spawn(.frigate, .{}, 0);

    for (0..240) |_| {
        step(&a, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);
        step(&b, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);
    }

    try std.testing.expect(a.ahead > b.ahead * 1.3);
    try std.testing.expect(@abs(a.yaw) > @abs(b.yaw) * 1.5);

    for (0..60 * 40) |_| step(&b, pool.water(), .{ .ahead = 1 }, tick);

    try std.testing.expect(b.ahead > b.spec().top * 0.93);

    var t: f32 = 0;

    while (b.ahead > 1) : (t += tick) step(&b, pool.water(), .{}, tick);

    try std.testing.expect(t > 8);
}

test "steering follows the wheel and flips going backwards" {
    const pool: Pool = .{};
    var a = spawn(.patrol, .{}, 0);
    var b = spawn(.patrol, .{}, 0);

    for (0..180) |_| {
        step(&a, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);
        step(&b, pool.water(), .{ .ahead = -1, .turn = 1 }, tick);
    }

    try std.testing.expect(a.yaw < -0.5);
    try std.testing.expect(b.yaw > 0.1);
}

const Chase = struct { nearest: f32, dodged: bool };

fn chase(far: f32, turn: f32, late: f32) Chase {
    const r = far;
    var spot = vec(0, 150, far);
    var yaw: f32 = std.math.pi / 2.0;
    const to = guided.lead(.{ .y = 6 }, lead_speed, spot, vec(160, 0, 0)).normalize();
    const flat = vec(to.x, 0, to.z).normalize();
    var m = guided.launchMade(.air, make, .{ .y = 6 }, flat.add(.{ .y = @max(rise, to.y / to.flatLength()) }).normalize().scale(45), 0, .{ .jet = 0 });
    var nearest: f32 = 1e9;

    for (0..60 * 9) |_| {
        const gap = m.pos.distance(spot);
        const moving = vec(@sin(yaw) * 160, 0, @cos(yaw) * 160);

        yaw += (if (gap < late and turn != 0) turn else 160 / r) * tick;
        spot = spot.add(moving.scale(tick));
        guided.step(&m, spot, moving, tick);

        if (!m.active) break;

        nearest = @min(nearest, guided.passed(m, spot, moving, tick));
    }

    return .{ .nearest = nearest, .dodged = nearest > make.reach };
}

test "a ship missile hits a jet that only circles" {
    for ([_]f32{ 500, 600, 900 }) |far| try std.testing.expect(!chase(far, 0, 0).dodged);
}

test "a hard turn into a ship missile gets away and a weak or very late one does not" {
    for ([_]f32{ 500, 700, 900 }) |far| {
        try std.testing.expect(chase(far, -0.8, 550).nearest > make.reach + 6);
        try std.testing.expect(chase(far, -0.8, 450).nearest > make.reach + 6);
        try std.testing.expect(!chase(far, -0.22, 550).dodged);
        try std.testing.expect(!chase(far, -0.8, 150).dodged);
    }
}

test "a badly hurt ship is slower and leans to the side it was hit on" {
    const pool: Pool = .{};
    var whole = spawn(.frigate, .{}, 0);
    var torn = spawn(.frigate, .{}, 0);

    torn.hp = torn.spec().hp * 0.15;
    torn.list = -1;

    for (0..60 * 40) |_| {
        step(&whole, pool.water(), .{ .ahead = 1 }, tick);
        step(&torn, pool.water(), .{ .ahead = 1 }, tick);
    }

    try std.testing.expect(torn.ahead < whole.ahead * 0.8 and torn.ahead > whole.ahead * 0.5);
    try std.testing.expect(torn.heel < -0.05 and @abs(whole.heel) < 0.01);
}

test "a ship missile finds a truck, a building and a moving ship from close and far" {
    for ([_]f32{ 90, 200, 500, 1100 }) |far| {
        for ([_]Vec3{ .{}, vec(16, 0, 0), vec(0, 0, 20) }) |moving| {
            var spot = vec(0, 2, far);
            const from = vec(0, 6, 0);
            var m = guided.launchMade(.surface, strike, from, strikeFrom(from, spot, moving).scale(45), 0, .{ .ship = 1 });
            var hit = false;

            for (0..60 * 14) |_| {
                spot = spot.add(moving.scale(tick));
                guided.step(&m, spot, moving, tick);

                if (guided.struck(m, spot, moving, 3, tick)) {
                    hit = true;

                    break;
                }

                if (!m.active or m.pos.y < 0) break;
            }

            try std.testing.expect(hit);
        }
    }
}

test "a blast fades with distance" {
    try std.testing.expect(blastOn(2, 16, 1000) > blastOn(10, 16, 1000));
    try std.testing.expect(blastOn(17, 16, 1000) == 0);
}

test "both gun houses turn to a target abeam and only the near one takes a target ahead" {
    var s = spawn(.frigate, .{}, 0.4);
    const beam = 0.4 + std.math.pi / 2.0;

    for (0..300) |_| for (0..2) |k| aim(&s, k, beam, 0.2, 1.0 / 60.0);

    try std.testing.expect(settled(s, 0, beam) and settled(s, 1, beam));
    try std.testing.expect(@abs(wrap(s.yaw + s.gun_yaw[1] + s.spec().guns[1].rest - beam)) < 0.01);
    try std.testing.expect(bears(s, 0, 0.4) and !bears(s, 1, 0.4));
    try std.testing.expect(!bears(s, 0, 0.4 + std.math.pi) and bears(s, 1, 0.4 + std.math.pi));
}

test "a lobbed shell comes down on its target" {
    for ([_]f32{ 60, 300, 900, 1500 }) |far| {
        for ([_]f32{ -8, 0, 40 }) |up| {
            const l = lob(far, up);
            const y = shell_speed * @sin(l.lift) * l.time - 0.5 * shell_pull * l.time * l.time;

            try std.testing.expect(@abs(y - up) < 0.5);
        }
    }
}

test "the anti-air guns overheat when held and cool down again" {
    var s = spawn(.frigate, .{}, 0);
    var shots: usize = 0;
    var t: f32 = 0;

    while (!s.flak_hot) : (t += tick) {
        arm(&s, tick);
        shots += @intFromBool(takeFlak(&s));
    }

    try std.testing.expect(shots > 20 and t > 2.4 and t < 6);
    try std.testing.expect(!takeFlak(&s));

    for (0..200) |_| arm(&s, tick);

    try std.testing.expect(takeFlak(&s));
}

test "a broadside rolls the hull away from the guns" {
    const pool: Pool = .{};
    var s = spawn(.frigate, .{}, 0);

    s.gun_yaw = .{ std.math.pi / 2.0, -std.math.pi / 2.0 };
    recoil(&s, 0);
    recoil(&s, 1);

    var most: f32 = 0;

    for (0..90) |_| {
        step(&s, pool.water(), .{}, tick);
        most = @max(most, s.heel);
    }

    try std.testing.expect(most > 0.02 and most < 0.12);
}

test "both gun houses fire as one broadside" {
    var s = spawn(.frigate, .{}, 0);

    try std.testing.expect(takeRound(&s, 0));
    try std.testing.expect(!takeRound(&s, 1));

    arm(&s, s.spec().gun_gap * gun_stagger + 0.01);

    try std.testing.expect(takeRound(&s, 1));
    try std.testing.expect(!takeRound(&s, 0));
}

test "a ship turns on the spot and thrusters push it off a quay" {
    const still: Pool = .{};
    var s = spawn(.frigate, .{}, 0);

    for (0..600) |_| step(&s, still.water(), .{ .turn = 1 }, tick);

    try std.testing.expect(s.yaw < -1.6 and s.yaw > -4.6);
    try std.testing.expect(s.pos.flatLength() < 3);

    s = spawn(.frigate, .{}, 0);

    for (0..600) |_| step(&s, still.water(), .{ .push = 1 }, tick);

    try std.testing.expect(@abs(s.pos.dot(s.across())) > 14 and @abs(s.yaw) < 0.01);
}

test "both ships reach full speed and come about in the time a player expects" {
    const Case = struct { kind: Kind, up: [2]f32, about: [2]f32 };

    for ([_]Case{ .{ .kind = .patrol, .up = .{ 2, 4 }, .about = .{ 1.8, 3.6 } }, .{ .kind = .frigate, .up = .{ 3.5, 6.5 }, .about = .{ 3.4, 6 } } }) |case| {
        const pool: Pool = .{};
        var s = spawn(case.kind, .{}, 0);
        var t: f32 = 0;

        while (s.ahead < s.spec().top * 0.95) : (t += tick) step(&s, pool.water(), .{ .ahead = 1 }, tick);

        try std.testing.expect(t > case.up[0] and t < case.up[1]);

        for (0..240) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);

        const from = s.yaw;

        t = 0;

        while (@abs(s.yaw - from) < std.math.pi) : (t += tick) step(&s, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);

        try std.testing.expect(t > case.about[0] and t < case.about[1]);
        try std.testing.expect(s.ahead > s.spec().top * 0.6);
    }
}

test "the stern slides out of a turn and each hull leans its own way" {
    const pool: Pool = .{};

    for (std.enums.values(Kind)) |kind| {
        var s = spawn(kind, .{}, 0);

        for (0..900) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);
        for (0..240) |_| step(&s, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);

        const drift = std.math.atan2(@abs(s.side + s.swing), s.ahead);

        try std.testing.expect(s.side > 0 and drift > 0.08 and drift < 0.5);
        try std.testing.expect(if (kind == .patrol) s.heel > 0.08 else s.heel < -0.05);
    }
}

test "counter-helm arrests the turn while the ship retains headway" {
    const pool: Pool = .{};
    for (std.enums.values(Kind)) |kind| {
        var s = spawn(kind, .{}, 0);
        s.ahead = s.spec().top;
        for (0..120) |_| step(&s, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);
        try std.testing.expect(s.spin < 0);

        const ticks: usize = if (s.spec().big) 24 else 10;
        for (0..ticks) |_| step(&s, pool.water(), .{ .ahead = 1, .turn = -1 }, tick);
        try std.testing.expect(s.spin > 0);
        try std.testing.expect(s.ahead > 0.6 * s.spec().top);
    }
}

test "the boost adds speed, runs dry and fills again" {
    const pool: Pool = .{};
    var s = spawn(.patrol, .{}, 0);

    for (0..600) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);

    const plain = s.ahead;

    for (0..240) |_| step(&s, pool.water(), .{ .ahead = 1, .boost = true }, tick);

    try std.testing.expect(s.ahead > plain * 1.12);

    for (0..240) |_| step(&s, pool.water(), .{ .ahead = 1, .boost = true }, tick);

    try std.testing.expect(s.fuel < 0.35 and !s.surging);

    for (0..60 * 12) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);

    try std.testing.expect(s.fuel == 1);
}

fn choppy(_: *const anyopaque, x: f32, z: f32) f32 {
    return swell(x, z, sea_clock);
}

var sea_clock: f32 = 0;

test "ships ride the swell, slam at speed and never leave the water for long" {
    for (std.enums.values(Kind)) |kind| {
        const pool: Pool = .{};
        var s = spawn(kind, .{}, 2.2);
        var w = pool.water();
        var slams: usize = 0;
        var most: [3]f32 = @splat(0);

        w.wave = choppy;
        sea_clock = 0;

        for (0..60 * 60) |_| {
            const was = s.slam;

            sea_clock += tick;
            step(&s, w, .{ .ahead = 1 }, tick);

            if (s.slam > was) slams += 1;

            most = .{ @max(most[0], @abs(s.rise)), @max(most[1], @abs(s.trim)), @max(most[2], @abs(s.heel)) };
        }

        try std.testing.expect(slams > 0 and slams < 70);
        try std.testing.expect(most[0] > 0.15 and most[0] < 2.5);
        try std.testing.expect(most[1] < 0.35 and most[2] < 0.3);
    }
}

test "both ships jump off the line and answer the wheel within half a second" {
    const pool: Pool = .{};

    for (std.enums.values(Kind)) |kind| {
        var s = spawn(kind, .{}, 0);
        var t: f32 = 0;

        while (s.ahead < 15) : (t += tick) step(&s, pool.water(), .{ .ahead = 1 }, tick);

        try std.testing.expect(t < 1.2);

        for (0..600) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);
        for (0..30) |_| step(&s, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);

        try std.testing.expect(@abs(s.yaw) > 0.12);

        for (0..60) |_| step(&s, pool.water(), .{ .ahead = 1, .turn = 1 }, tick);
        for (0..45) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);

        const held = s.yaw;

        for (0..120) |_| step(&s, pool.water(), .{ .ahead = 1 }, tick);

        try std.testing.expect(@abs(s.yaw - held) < 0.02);
    }
}

test "a ship that runs into a shore at an angle slides along it and keeps sailing" {
    for (std.enums.values(Kind)) |kind| {
        for ([_]Pool{ .{ .shore = 200, .deep = 20 }, .{ .wall = 200 } }) |pool| {
            for ([_]f32{ 0.3, 0.6, 1 }) |yaw| {
                var s = spawn(kind, .{}, yaw);

                for (0..60 * 16) |_| {
                    step(&s, pool.water(), .{ .ahead = 1 }, tick);
                    try std.testing.expect(fits(s, pool.water()));
                }

                try std.testing.expect(s.ahead > s.spec().top * 0.6);
                try std.testing.expect(s.pos.x > 120);
            }
        }
    }
}
