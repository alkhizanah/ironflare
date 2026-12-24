const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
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

pub const Class = struct {
    hull: f32,
    shield: f32,
    pace: f32,
    damage: f32,
    gap: f32,
    ram: bool = false,
};

pub const heavy: u8 = 0;
pub const lite: u8 = 1;
pub const kamikaze: u8 = 2;
pub const class_count = 3;

pub const classes = [class_count]Class{
    .{ .hull = 140, .shield = 120, .pace = 0.85, .damage = 1.2, .gap = 0.12 },
    .{ .hull = 75, .shield = 80, .pace = 1.18, .damage = 0.8, .gap = 0.075 },
    .{ .hull = 80, .shield = 60, .pace = 1.12, .damage = 0.7, .gap = 0.11, .ram = true },
};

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
    boosting: bool = false,
    destroyed: bool = false,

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
    s.* = .{ .pos = pos, .prev = pos, .yaw = yaw };
}

pub fn equip(s: *State, code: u8) void {
    const c = class(code);

    s.hull_max = c.hull;
    s.shield_max = c.shield;
    s.pace = c.pace;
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
    var plane = s.forward().scale(std.math.clamp(in.forward, -1, 1)).add(s.right().scale(std.math.clamp(in.strafe, -1, 1)));
    const len = plane.length();

    if (len > 1) plane = plane.scale(1 / len);

    const pace = (if (boosting) boost_speed else top_speed) * s.pace;

    return plane.scale(pace).add(.{ .y = std.math.clamp(in.climb, -1, 1) * climb_speed * s.pace });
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

    s.impact = @max(s.impact, impact);
    s.vel = s.vel.sub(normal.scale(vn));

    if (impact > crash_speed) _ = damage(s, (impact - crash_speed) * crash_damage);
}

fn sweep(s: *State, from: Vec3, delta: Vec3) Vec3 {
    var origin = from;
    var move = delta;
    var pass: usize = 0;

    while (pass < 2) : (pass += 1) {
        const dist = move.length();

        if (dist < 1e-5) break;

        const dir = move.scale(1 / dist);
        const reach = dist + radius;
        var limit = reach;
        var normal: ?Vec3 = null;
        var near = grid.ray(world.pieces, origin, dir, reach);

        while (near.next()) |piece| {
            const h = piece.shape.raycast(origin, dir, limit) orelse continue;

            limit = h.t;
            normal = h.normal;
        }

        const n = normal orelse return origin.add(move);
        const travel = @max(limit - radius, 0);
        const rest = move.sub(dir.scale(travel));

        origin = origin.add(dir.scale(travel));
        hit(s, n);
        move = rest.sub(n.scale(rest.dot(n)));
    }

    return origin;
}

fn settle(s: *State) void {
    const ground = terrain.height(s.pos.x, s.pos.z);
    const wet = terrain.waterSurface(s.pos.x, s.pos.z);
    const floor = wet orelse ground;

    if (s.pos.y - radius < floor) {
        s.pos.y = floor + radius;
        hit(s, if (wet == null) terrain.normal(s.pos.x, s.pos.z) else .{ .y = 1 });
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
        s.pos = sweep(s, s.pos, s.vel.scale(dt));
        settle(s);
        clampSquare(s);

        return;
    }

    s.yaw = @mod(s.yaw + std.math.clamp(in.yaw, -1, 1) * yaw_rate * dt + std.math.pi, 2 * std.math.pi) - std.math.pi;
    s.pitch = std.math.clamp(s.pitch + std.math.clamp(in.pitch, -1, 1) * look_rate * dt, -look_limit, look_limit);

    const moving = @abs(in.forward) + @abs(in.strafe) > 0.05;

    s.boosting = in.boost and moving and !in.brake and s.energy > 0;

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

    if (in.brake) {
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

    s.pos = sweep(s, s.pos, s.vel.scale(dt));
    settle(s);
    clampSquare(s);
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
    var racer = spawnAt(-70, 20, 25, std.math.pi / 2.0);

    equip(&tank, heavy);
    equip(&racer, lite);

    try testing.expectEqual(@as(f32, 140), tank.health);
    try testing.expectEqual(@as(f32, 75), racer.health);

    run(&tank, .{ .forward = 1 }, 2);
    run(&racer, .{ .forward = 1 }, 2);

    try testing.expect(flat(racer.vel) > flat(tank.vel) + 5);
    try testing.expect(class(kamikaze).ram);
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
