const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
const geom = @import("geom.zig");
const grid = @import("grid.zig");
const world = @import("world.zig");

const Vec3 = math.Vec3;

pub const radius: f32 = 0.35;
pub const top_speed: f32 = 22;
pub const boost_speed: f32 = 34;
pub const climb_speed: f32 = 10;
pub const yaw_rate: f32 = 2.6;
pub const look_rate: f32 = 2.2;
pub const look_limit: f32 = 1.25;
pub const response: f32 = 0.2175;
pub const brake_response: f32 = 0.1;
pub const drift_response: f32 = 0.9;
pub const ceiling: f32 = 40;
pub const crash_speed: f32 = 14;
pub const crash_damage: f32 = 6;
pub const boost_drain: f32 = 0.25;
pub const energy_regen: f32 = 0.18;
pub const shield_delay: f32 = 4;
pub const shield_regen: f32 = 25;
pub const max_health: f32 = 100;
pub const max_shield: f32 = 100;
pub const bank_limit: f32 = 0.6;
pub const gravity: f32 = 9.81;
pub const edge_soft: f32 = 10;
pub const edge_push: f32 = 3;
pub const motor_lag: f32 = 0.11;
pub const steer_response: f32 = 0.5;
pub const coast_response: f32 = 0.95;
pub const lift_response: f32 = 0.4;
pub const stop_response: f32 = 0.2;
pub const max_push: f32 = 21;
pub const max_boost_push: f32 = 30;
pub const max_stop_push: f32 = 34;
pub const fatal_speed: f32 = 12;
pub const scrape_speed: f32 = 5;
pub const scrape_damage: f32 = 9;
pub const bounce: f32 = 0.3;
pub const level_band: f32 = 0.1;
pub const spent_pace: f32 = 0.45;
pub const spent_sink: f32 = 2.2;
pub const travel_step: f32 = 0.3;

pub const Class = struct {
    hull: f32,
    shield: f32,
    pace: f32,
    damage: f32,
    gap: f32,
    ram: bool = false,
    grip: f32 = 1,
    blast: f32 = 130,
    burst: f32 = 6.5,
    reach: f32 = 110,
};

pub const heavy: u8 = 0;
pub const racer: u8 = 1;
pub const kamikaze: u8 = 2;
pub const warhead: u8 = 3;
pub const dart: u8 = 4;
pub const hunter: u8 = 5;
pub const class_count = 6;

pub const classes = [class_count]Class{
    .{ .hull = 140, .shield = 120, .pace = 0.85, .damage = 1.2, .gap = 0.12 },
    .{ .hull = 75, .shield = 80, .pace = 1.18, .damage = 0.8, .gap = 0.075 },
    .{ .hull = 80, .shield = 60, .pace = 1.12, .damage = 0.7, .gap = 0.11, .ram = true, .grip = 1.8 },
    .{ .hull = 110, .shield = 70, .pace = 0.98, .damage = 0.7, .gap = 0.11, .ram = true, .grip = 1.6, .blast = 190, .burst = 9 },
    .{ .hull = 60, .shield = 45, .pace = 1.28, .damage = 0.7, .gap = 0.11, .ram = true, .grip = 2, .blast = 100, .burst = 5 },
    .{ .hull = 100, .shield = 95, .pace = 1, .damage = 1.45, .gap = 0.16, .reach = 170 },
};

const lineup = [_]u8{ heavy, racer, kamikaze, hunter, racer, dart, heavy, hunter, warhead };

pub fn botClass(i: usize) u8 {
    return lineup[i % lineup.len];
}

pub fn class(code: u8) Class {
    return classes[code % class_count];
}

pub const Input = struct {
    forward: f32 = 0,
    strafe: f32 = 0,
    climb: f32 = 0,
    yaw: f32 = 0,
    pitch: f32 = 0,
    boost: bool = false,
    brake: bool = false,
    stabilize: bool = true,
    follow: bool = false,
};

pub const State = struct {
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    tilt: f32 = 0,
    health: f32 = max_health,
    shield: f32 = max_shield,
    energy: f32 = 1,
    calm: f32 = 0,
    impact: f32 = 0,
    hull_max: f32 = max_health,
    shield_max: f32 = max_shield,
    pace: f32 = 1,
    grip: f32 = 1,
    boosting: bool = false,
    destroyed: bool = false,
    inertia: bool = false,
    spent: bool = false,
    push: Vec3 = .{},
    struck: Vec3 = .{},
    entry: Vec3 = .{},

    pub fn forward(s: *const State) Vec3 {
        return math.flatDir(s.yaw);
    }

    pub fn right(s: *const State) Vec3 {
        return math.flatDir(s.yaw).cross(math.up);
    }

    pub fn aim(s: *const State) Vec3 {
        return math.lookDir(s.yaw, s.pitch);
    }

    pub fn speed(s: *const State) f32 {
        return s.vel.length();
    }
};

pub fn reset(s: *State, pos: Vec3, yaw: f32) void {
    s.* = .{ .pos = pos, .prev = pos, .yaw = yaw, .inertia = s.inertia };
}

pub fn equip(s: *State, code: u8) void {
    const c = class(code);

    s.hull_max = c.hull;
    s.shield_max = c.shield;
    s.pace = c.pace;
    s.grip = c.grip;
    s.inertia = s.inertia or c.ram;
    s.health = c.hull;
    s.shield = c.shield;
}

pub fn life(s: *const State) f32 {
    return std.math.clamp((s.health + s.shield) / (s.hull_max + s.shield_max), 0, 1);
}

pub fn damage(s: *State, amount: f32) bool {
    if (s.destroyed) return true;

    if (amount <= 0) return false;

    s.calm = 0;

    const absorbed = @min(s.shield, amount);

    s.shield -= absorbed;
    s.health -= amount - absorbed;

    if (s.health > 0) return false;

    s.health = 0;
    s.destroyed = true;

    return true;
}

fn blend(tau: f32, dt: f32) f32 {
    return 1 - @exp(-dt / tau);
}

fn wish(s: *const State, in: Input, boosting: bool) Vec3 {
    const ahead = if (in.follow) math.lookDir(s.yaw, climbAngle(s.pitch)) else s.forward();
    var plane = ahead.scale(std.math.clamp(in.forward, -1, 1)).add(s.right().scale(std.math.clamp(in.strafe, -1, 1)));
    const len = plane.length();

    if (len > 1) plane = plane.scale(1 / len);

    const pace = (if (boosting) boost_speed else top_speed) * s.pace;

    return plane.scale(pace).add(.{ .y = std.math.clamp(in.climb, -1, 1) * climb_speed * s.pace });
}

fn climbAngle(pitch: f32) f32 {
    return std.math.sign(pitch) * @max(0, @abs(pitch) - level_band);
}

fn fence(p: Vec3, target: *Vec3) void {
    const soft = terrain.play - edge_soft;

    inline for (.{ "x", "z" }) |axis| {
        const v = @field(p, axis);
        const excess = @abs(v) - soft;

        if (excess > 0) {
            const sign: f32 = if (v > 0) 1 else -1;
            const outward = @field(target.*, axis) * sign;
            const limit = -excess * edge_push;

            if (outward > limit) @field(target.*, axis) = limit * sign;
        }
    }
}

fn clampSquare(s: *State) void {
    const bound = terrain.play;

    inline for (.{ "x", "z" }) |axis| {
        const v = @field(s.pos, axis);

        if (@abs(v) > bound) {
            const sign: f32 = if (v > 0) 1 else -1;

            @field(s.pos, axis) = bound * sign;

            if (@field(s.vel, axis) * sign > 0) @field(s.vel, axis) = 0;
        }
    }
}

fn hit(s: *State, normal: Vec3) void {
    const vn = s.vel.dot(normal);

    if (vn >= 0) return;

    const impact = -vn;

    if (impact > s.impact) {
        s.struck = normal;
        s.entry = s.vel;
    }

    s.impact = @max(s.impact, impact);

    if (s.inertia) return bump(s, normal, impact);

    s.vel = s.vel.sub(normal.scale(vn));

    if (impact > crash_speed) _ = damage(s, (impact - crash_speed) * crash_damage);
}

fn bump(s: *State, normal: Vec3, impact: f32) void {
    const spring: f32 = if (s.destroyed) bounce else if (impact > 1.5) bounce else 0;
    const into = s.push.dot(normal);

    s.vel = s.vel.add(normal.scale(impact * (1 + spring)));

    if (into < 0) s.push = s.push.sub(normal.scale(into));

    if (s.destroyed) {
        s.vel = s.vel.scale(0.72);

        return;
    }

    if (impact >= fatal_speed) {
        s.shield = 0;
        s.health = 0;
        s.destroyed = true;
    } else if (impact > scrape_speed) _ = damage(s, (impact - scrape_speed) * scrape_damage);
}

fn thick(shape: geom.Shape) geom.Shape {
    const r: Vec3 = .{ .x = radius, .y = radius, .z = radius };

    return switch (shape) {
        .box => |b| .{ .box = .{ .min = b.min.sub(r), .max = b.max.add(r) } },
        .ramp => |p| .{ .ramp = .{ .min = .{ .x = p.min.x, .y = p.min.y + radius * 1.4, .z = p.min.z }, .max = .{ .x = p.max.x, .y = p.max.y + radius * 1.4, .z = p.max.z }, .rise = p.rise } },
        .cylinder => |c| .{ .cylinder = .{ .base = c.base.sub(.{ .y = radius }), .radius = c.radius + radius, .height = c.height + radius * 2 } },
    };
}

fn deeper(p: Vec3, shape: geom.Shape) ?geom.Hit {
    var out: geom.Hit = .{ .t = std.math.inf(f32), .normal = .{ .y = 1 } };
    const b = shape.bounds();

    if (p.x <= b.min.x or p.x >= b.max.x or p.y <= b.min.y or p.y >= b.max.y or p.z <= b.min.z or p.z >= b.max.z) return null;

    switch (shape) {
        .cylinder => |c| {
            const off: Vec3 = .{ .x = p.x - c.base.x, .z = p.z - c.base.z };
            const far = off.length();

            if (far >= c.radius) return null;

            if (far > 1e-3) out = .{ .t = c.radius - far, .normal = off.scale(1 / far) };
        },
        .ramp => |r| {
            const top = r.heightAt(p.x, p.z);

            if (p.y >= top) return null;

            return .{ .t = top - p.y, .normal = .{ .y = 1 } };
        },
        .box => {
            const sides = [_]geom.Hit{
                .{ .t = p.x - b.min.x, .normal = .{ .x = -1 } },
                .{ .t = b.max.x - p.x, .normal = .{ .x = 1 } },
                .{ .t = p.z - b.min.z, .normal = .{ .z = -1 } },
                .{ .t = b.max.z - p.z, .normal = .{ .z = 1 } },
            };

            for (sides) |h| {
                if (h.t < out.t) out = h;
            }
        },
    }

    if (b.max.y - p.y < out.t) out = .{ .t = b.max.y - p.y, .normal = .{ .y = 1 } };
    if (p.y - b.min.y < out.t) out = .{ .t = p.y - b.min.y, .normal = .{ .y = -1 } };

    return out;
}

fn loosen(s: *State) void {
    for (0..3) |_| {
        var worst: ?geom.Hit = null;
        var near = grid.rect(world.pieces, geom.Rect.around(s.pos, radius + 0.1));

        while (near.next()) |piece| {
            const h = deeper(s.pos, thick(piece.shape)) orelse continue;

            if (worst == null or h.t > worst.?.t) worst = h;
        }

        const h = worst orelse return;

        s.pos = s.pos.add(h.normal.scale(h.t + 1e-3));
        hit(s, h.normal);
    }
}

fn sweep(s: *State, from: Vec3, delta: Vec3) Vec3 {
    var origin = from;
    var move = delta;
    var pass: usize = 0;

    while (pass < 3) : (pass += 1) {
        const dist = move.length();

        if (dist < 1e-5) break;

        const dir = move.scale(1 / dist);
        var limit = dist + skin;
        var normal: ?Vec3 = null;
        var near = grid.ray(world.pieces, origin, dir, limit + radius);

        while (near.next()) |piece| {
            const shape = thick(piece.shape);

            if (deeper(origin, shape) != null) continue;

            const h = shape.raycast(origin, dir, limit) orelse continue;

            if (h.normal.dot(dir) >= -1e-4) continue;

            limit = h.t;
            normal = h.normal;
        }

        const n = normal orelse return origin.add(move);
        const travel = @max(limit - skin, 0);
        const rest = move.sub(dir.scale(travel));

        origin = origin.add(dir.scale(travel));
        hit(s, n);
        move = rest.sub(n.scale(rest.dot(n)));
    }

    return origin;
}

const skin: f32 = 2e-3;

fn advance(s: *State, dt: f32) void {
    const far = s.vel.length() * dt;
    const parts: usize = @intFromFloat(std.math.clamp(@ceil(far / travel_step), 1, 8));
    const slice = dt / @as(f32, @floatFromInt(parts));

    for (0..parts) |_| {
        s.pos = sweep(s, s.pos, s.vel.scale(slice));
        settle(s);
    }

    loosen(s);
    settle(s);
    clampSquare(s);
}

fn settle(s: *State) void {
    const ground = terrain.height(s.pos.x, s.pos.z);
    const wet = terrain.waterSurface(s.pos.x, s.pos.z);
    const floor = wet orelse ground;

    if (s.pos.y - radius < floor) {
        const n = if (wet == null) terrain.normal(s.pos.x, s.pos.z) else Vec3{ .y = 1 };

        if (n.y > 0.2 and n.y < 0.98) s.pos = s.pos.add(n.scale((floor + radius - s.pos.y) * n.y));

        s.pos.y = @max(s.pos.y, (terrain.waterSurface(s.pos.x, s.pos.z) orelse terrain.height(s.pos.x, s.pos.z)) + radius);
        hit(s, n);
    }

    const top = ground + ceiling;

    if (s.pos.y > top) {
        s.pos.y = top;

        if (s.vel.y > 0) s.vel.y = 0;
    }
}

pub fn step(s: *State, in: Input, dt: f32) void {
    s.prev = s.pos;
    s.impact = 0;

    if (s.destroyed) {
        s.boosting = false;
        s.vel.y -= gravity * dt;
        s.vel = s.vel.scale(1 - blend(drift_response, dt));
        advance(s, dt);

        return;
    }

    s.yaw = @mod(s.yaw + std.math.clamp(in.yaw, -1, 1) * yaw_rate * dt + std.math.pi, 2 * std.math.pi) - std.math.pi;
    s.pitch = std.math.clamp(s.pitch + std.math.clamp(in.pitch, -1, 1) * look_rate * dt, -look_limit, look_limit);

    const moving = @abs(in.forward) + @abs(in.strafe) > 0.05;

    s.boosting = in.boost and moving and !in.brake and s.energy > 0 and !s.spent;

    if (s.boosting) {
        s.energy = @max(0, s.energy - boost_drain * dt);
    } else {
        s.energy = @min(1, s.energy + energy_regen * dt);
    }

    s.calm += dt;

    if (s.calm >= shield_delay) s.shield = @min(s.shield_max, s.shield + shield_regen * dt);

    const before = s.vel;
    var target = if (in.brake) Vec3{} else wish(s, in, s.boosting);

    fence(s.pos, &target);

    if (s.spent) {
        target = target.scale(spent_pace);
        target.y = @min(target.y, 0) - spent_sink;
    }

    if (s.inertia) {
        fly(s, target, in, dt);
    } else if (in.brake) {
        s.vel = s.vel.add(target.sub(s.vel).scale(blend(brake_response, dt)));

        if (s.vel.length() < 0.3) s.vel = .{};
    } else if (in.stabilize) {
        s.vel = s.vel.add(target.sub(s.vel).scale(blend(response, dt)));
    } else {
        const k = blend(drift_response, dt);

        s.vel.x += (target.x - s.vel.x) * k;
        s.vel.z += (target.z - s.vel.z) * k;
        s.vel.y += (in.climb * climb_speed * 2 - gravity * (1 - @abs(in.climb))) * dt;
    }

    const accel = if (dt > 0) s.vel.sub(before).scale(1 / dt) else Vec3{};
    const bank = std.math.clamp(-accel.dot(s.right()) / gravity * 0.5, -bank_limit, bank_limit);
    const lean = std.math.clamp(accel.dot(s.forward()) / gravity * 0.4, -bank_limit, bank_limit);
    const ease = blend(0.12, dt);

    s.roll += (bank - s.roll) * ease;
    s.tilt += (lean - s.tilt) * ease;

    advance(s, dt);
}

fn fly(s: *State, target: Vec3, in: Input, dt: f32) void {
    const held = @min(1, @abs(in.forward) + @abs(in.strafe));
    const flat_tau = if (in.brake) stop_response else (coast_response + (steer_response - coast_response) * held) / s.grip;
    const lift_tau = if (in.brake) stop_response else lift_response;
    const off = target.sub(s.vel);
    var want: Vec3 = .{ .x = off.x / flat_tau, .y = off.y / lift_tau, .z = off.z / flat_tau };
    const most = if (in.brake) max_stop_push else if (s.boosting) max_boost_push * s.grip else max_push * @max(1, s.pace) * s.grip;
    const len = want.length();

    if (len > most) want = want.scale(most / len);

    s.push = s.push.add(want.sub(s.push).scale(blend(motor_lag, dt)));
    s.vel = s.vel.add(s.push.scale(dt));
}

const testing = std.testing;
const tick: f32 = 1.0 / 60.0;

fn spawnAt(x: f32, z: f32, above: f32, yaw: f32) State {
    var s: State = .{};

    reset(&s, .{ .x = x, .y = terrain.height(x, z) + above, .z = z }, yaw);

    return s;
}

fn run(s: *State, in: Input, seconds: f32) void {
    const n: usize = @intFromFloat(@round(seconds / tick));

    for (0..n) |_| step(s, in, tick);
}

fn flat(v: Vec3) f32 {
    return v.flatLength();
}

test "hover holds altitude with zero input" {
    terrain.current = .facility;

    var s = spawnAt(10, 10, 8, 0);
    const start = s.pos.y;

    for (0..300) |_| {
        step(&s, .{}, tick);

        try testing.expect(@abs(s.pos.y - start) <= 0.1);
    }
}

test "forward input reaches top speed" {
    terrain.current = .facility;

    var s = spawnAt(-70, 0, 25, std.math.pi / 2.0);

    run(&s, .{ .forward = 1 }, 2);

    try testing.expect(flat(s.vel) >= 20 and flat(s.vel) <= 24);
}

test "boost reaches boost speed and drains energy" {
    terrain.current = .facility;

    var s = spawnAt(-85, 0, 25, std.math.pi / 2.0);

    run(&s, .{ .forward = 1, .boost = true }, 2);

    try testing.expect(flat(s.vel) >= 31 and flat(s.vel) <= 36);
    try testing.expect(s.energy < 0.6);

    run(&s, .{}, 1);

    try testing.expect(s.energy > 0.5);
}

test "brake stops from top speed quickly" {
    terrain.current = .facility;

    var s = spawnAt(-70, 0, 25, std.math.pi / 2.0);

    run(&s, .{ .forward = 1 }, 2);

    var t: f32 = 0;

    while (s.vel.length() > 0.3 and t < 2) : (t += tick) step(&s, .{ .brake = true }, tick);

    try testing.expect(t < 0.6);
}

test "never passes below terrain" {
    terrain.current = .facility;

    var s = spawnAt(-60, -40, 3, 0.7);
    var turn: f32 = 1;

    for (0..1800) |i| {
        if (i % 240 == 0) turn = -turn;

        step(&s, .{ .forward = 1, .climb = -1, .yaw = turn * 0.4, .boost = i % 600 < 200 }, tick);

        try testing.expect(s.pos.y - radius >= terrain.height(s.pos.x, s.pos.z) - 1e-3);
        try testing.expect(@abs(s.pos.x) <= terrain.play and @abs(s.pos.z) <= terrain.play);
    }
}

test "damage drains shield before health and shield recharges" {
    terrain.current = .facility;

    var s = spawnAt(0, 0, 10, 0);

    try testing.expect(!damage(&s, 30));
    try testing.expectEqual(@as(f32, 70), s.shield);
    try testing.expectEqual(@as(f32, 100), s.health);
    try testing.expect(!damage(&s, 90));
    try testing.expectEqual(@as(f32, 0), s.shield);
    try testing.expectEqual(@as(f32, 80), s.health);

    run(&s, .{}, 3.9);

    try testing.expectEqual(@as(f32, 0), s.shield);

    run(&s, .{}, 1);

    try testing.expect(s.shield > 0);
    try testing.expect(damage(&s, 500));
    try testing.expect(s.destroyed);
}

test "classes change hull, shield and pace" {
    terrain.current = .facility;

    var tank = spawnAt(-70, 0, 25, std.math.pi / 2.0);
    var quick = spawnAt(-70, 20, 25, std.math.pi / 2.0);

    equip(&tank, heavy);
    equip(&quick, racer);

    try testing.expectEqual(@as(f32, 140), tank.health);
    try testing.expectEqual(@as(f32, 75), quick.health);

    run(&tank, .{ .forward = 1 }, 2);
    run(&quick, .{ .forward = 1 }, 2);

    try testing.expect(flat(quick.vel) > flat(tank.vel) + 5);
    try testing.expect(class(kamikaze).ram);
}

test "the three ram drones trade blast for pace and a third of the bots ram" {
    const mid = class(kamikaze);
    const big = class(warhead);
    const fast = class(dart);

    try testing.expect(big.ram and fast.ram and !class(hunter).ram);
    try testing.expect(big.blast > mid.blast and mid.blast > fast.blast);
    try testing.expect(big.burst > mid.burst and mid.burst > fast.burst);
    try testing.expect(big.pace < mid.pace and mid.pace < fast.pace);
    try testing.expect(class(hunter).reach > class(heavy).reach);

    var rams: usize = 0;
    var seen: [class_count]bool = @splat(false);

    for (0..lineup.len) |i| {
        const code = botClass(i);

        seen[code] = true;

        if (class(code).ram) rams += 1;
    }

    try testing.expectEqual(lineup.len / 3, rams);

    for (seen) |s| try testing.expect(s);
}

test "a fast dive into the ground hurts and a shallow graze does not" {
    terrain.current = .facility;

    var s = spawnAt(20, 20, 0.6, 0);

    s.vel = .{ .z = 20, .y = -3 };
    step(&s, .{ .forward = 1 }, tick);

    try testing.expectEqual(@as(f32, 100), s.shield);

    var d = spawnAt(20, 20, 0.5, 0);

    d.vel = .{ .y = -30 };
    step(&d, .{}, tick);

    try testing.expect(d.shield < 100);
}

test "a drone stays above open water" {
    const previous = terrain.current;

    defer {
        terrain.current = previous;
        terrain.configure();
    }

    terrain.current = .islands;
    terrain.configure();

    const top = terrain.waterSurface(32, -64) orelse return error.MissingWater;
    var s: State = .{};

    reset(&s, .{ .x = 32, .y = top + 0.5, .z = -64 }, 0);

    for (0..240) |_| step(&s, .{ .climb = -1 }, 1.0 / 60.0);

    try testing.expect(s.pos.y - radius >= top - 1e-3);
}

fn pilotAt(x: f32, z: f32, above: f32, yaw: f32) State {
    var s = spawnAt(x, z, above, yaw);

    s.inertia = true;

    return s;
}

test "the pilot's drone carries momentum and settles without overshoot" {
    terrain.current = .facility;

    var s = pilotAt(-70, 0, 25, std.math.pi / 2.0);

    step(&s, .{ .forward = 1 }, tick);

    try testing.expect(flat(s.vel) < 0.2);

    var top: f32 = 0;

    for (0..240) |_| {
        step(&s, .{ .forward = 1 }, tick);
        top = @max(top, flat(s.vel));
    }

    try testing.expect(top >= 20.5 and top <= 22.6);

    run(&s, .{}, 0.5);

    try testing.expect(flat(s.vel) > 8);

    run(&s, .{ .brake = true }, 1.1);

    try testing.expect(s.vel.length() < 1.5);
}

test "looking up or down while flying forward climbs and dives" {
    terrain.current = .facility;

    var s = pilotAt(-70, 0, 20, std.math.pi / 2.0);
    const from = s.pos.y;

    s.pitch = 0.5;
    run(&s, .{ .forward = 1, .follow = true }, 1);

    try testing.expect(s.pos.y > from + 2);

    var level = pilotAt(-70, 0, 20, std.math.pi / 2.0);
    const start = level.pos.y;

    level.pitch = 0.08;
    run(&level, .{ .forward = 1, .follow = true }, 1);

    try testing.expect(@abs(level.pos.y - start) < 0.2);
}

test "a fast head-on crash is fatal and a slow bump is not" {
    terrain.current = .facility;

    var s = pilotAt(20, 20, 6, 0);

    s.vel = .{ .y = -25 };

    for (0..60) |_| step(&s, .{ .climb = -1 }, tick);

    try testing.expect(s.destroyed);
    try testing.expect(s.struck.y > 0.7);

    var soft = pilotAt(20, 20, 1.2, 0);

    soft.vel = .{ .y = -3 };

    for (0..60) |_| step(&soft, .{}, tick);

    try testing.expect(!soft.destroyed);
}

fn inside(p: Vec3, margin: f32) bool {
    var near = grid.rect(world.pieces, geom.Rect.around(p, 1));

    while (near.next()) |piece| {
        const h = deeper(p, piece.shape) orelse continue;

        if (h.t > margin) return true;
    }

    return false;
}

test "no speed carries a drone through a wall, a post or a roof" {
    const kept = terrain.current;
    const pieces = world.pieces;

    defer {
        terrain.current = kept;
        terrain.configure();
        world.pieces = pieces;
        grid.reset();
    }

    terrain.current = .facility;
    terrain.configure();

    const base = terrain.height(0, 0) + 8;
    const Piece = @TypeOf(world.pieces[0]);
    var list = [_]Piece{
        .{ .shape = .{ .box = .{ .min = .{ .x = -20, .y = base - 6, .z = 10 }, .max = .{ .x = 20, .y = base + 6, .z = 10.05 } } } },
        .{ .shape = .{ .cylinder = .{ .base = .{ .x = 0, .y = base - 6, .z = -10 }, .radius = 0.05, .height = 12 } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = -4, .y = base + 5, .z = -4 }, .max = .{ .x = 4, .y = base + 5.04, .z = 4 } } } },
    };

    world.pieces = &list;
    grid.reset();

    for ([_]bool{ false, true }) |pilot| {
        for ([_]f32{ 5, 11, 30, 60, 140 }) |speed| {
            var wall: State = .{ .inertia = pilot };

            reset(&wall, .{ .y = base }, 0);
            wall.vel = .{ .z = speed, .x = speed * 0.2 };

            for (0..90) |_| {
                step(&wall, .{ .forward = 1, .boost = true }, tick);

                try testing.expect(wall.pos.z <= 10 - radius + 0.02);
            }

            for ([_]f32{ -0.38, -0.2, 0, 0.2, 0.38 }) |off| {
                var post: State = .{ .inertia = pilot };

                reset(&post, .{ .x = off, .y = base, .z = -6 }, std.math.pi);
                post.vel = .{ .z = -speed };

                for (0..60) |_| {
                    const was = post.pos;

                    step(&post, .{ .forward = 1 }, tick);

                    const gap = @sqrt(post.pos.x * post.pos.x + (post.pos.z + 10) * (post.pos.z + 10));

                    try testing.expect(gap >= radius + 0.05 - 0.02);

                    if (was.z > -10 and post.pos.z < -10) try testing.expect(@abs(post.pos.x) >= radius);
                }
            }

            var roof: State = .{ .inertia = pilot };

            reset(&roof, .{ .y = base + 2 }, 0);
            roof.vel = .{ .y = speed };

            for (0..60) |_| {
                step(&roof, .{ .climb = 1 }, tick);

                try testing.expect(roof.pos.y <= base + 5 - radius + 0.02);
            }
        }
    }
}

test "a flight at full boost through a real map never ends inside a solid" {
    const kept = terrain.current;

    defer {
        terrain.current = kept;
        terrain.configure();
    }

    terrain.current = .construction;
    terrain.configure();
    world.build(std.heap.page_allocator);
    grid.reset();

    var prng = std.Random.DefaultPrng.init(5);
    const r = prng.random();

    for (0..24) |i| {
        const from = world.spawns[i % world.spawns.len];
        var s: State = .{ .inertia = i % 2 == 0 };

        reset(&s, .{ .x = from.x, .y = @max(from.y, terrain.height(from.x, from.z)) + 2, .z = from.z }, r.float(f32) * 6.28);

        for (0..600) |n| {
            const turn = if (n % 60 < 20) r.float(f32) * 2 - 1 else 0;

            step(&s, .{ .forward = 1, .yaw = turn, .climb = if (n % 90 < 30) -0.6 else 0.3, .boost = true }, tick);
            s.health = 100;
            s.destroyed = false;

            try testing.expect(!inside(s.pos, 0.05));
        }
    }
}
