const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const grid = @import("grid.zig");
const world = @import("world.zig");
const drone = @import("drone.zig");

const Vec3 = math.Vec3;

pub const near_range: f32 = 12;
pub const far_range: f32 = 25;
pub const fire_range: f32 = 45;
pub const stuck_time: f32 = 1.5;
pub const recover_time: f32 = 1.2;
pub const phases: u32 = 3;
pub const ram_trigger: f32 = 2.4;
pub const ram_contact: f32 = 1.3;
const tick_dt: f32 = 1.0 / 60.0;

pub const Output = struct {
    input: drone.Input = .{},
    fire: bool = false,
};

pub const Bot = struct {
    skill: f32 = 0.5,
    phase: u8 = 0,
    ahead: f32 = 99,
    above: f32 = 99,
    left: f32 = 99,
    right: f32 = 99,
    clear_shot: bool = false,
    strafe: f32 = 1,
    strafe_clock: f32 = 0,
    best: f32 = std.math.inf(f32),
    idle: f32 = 0,
    recover: f32 = 0,
    heading: f32 = 0,
    turns: u32 = 0,
    last: Vec3 = .{},
    pace: Vec3 = .{},
    seen: u32 = 0,

    pub fn init(skill: f32, index: usize) Bot {
        return .{
            .skill = std.math.clamp(skill, 0, 1),
            .phase = @intCast(index % phases),
            .strafe = if (index % 2 == 0) 1 else -1,
        };
    }

    pub fn due(b: *const Bot, tick: u32) bool {
        return tick % phases == b.phase;
    }
};

fn wrapAngle(a: f32) f32 {
    return @mod(a + std.math.pi, 2 * std.math.pi) - std.math.pi;
}

pub fn clearance(origin: Vec3, dir: Vec3, len: f32) f32 {
    var limit = len;

    if (terrain.raycast(origin, dir, len)) |t| limit = @min(limit, t);

    var near = grid.ray(world.pieces, origin, dir, limit);

    while (near.next()) |piece| {
        const h = piece.shape.raycast(origin, dir, limit) orelse continue;

        limit = h.t;
    }

    return limit;
}

fn look(b: *Bot, s: *const drone.State, target: Vec3, enemy: bool) void {
    const fwd = s.forward();
    const side = s.right();
    const reach = 8 + s.vel.flatLength() * 0.7;
    const rise = fwd.add(math.up).normalize();

    b.ahead = clearance(s.pos, fwd, reach);
    b.above = clearance(s.pos, rise, reach);
    b.left = clearance(s.pos, side.scale(-1), 6);
    b.right = clearance(s.pos, side, 6);

    if (!enemy) {
        b.clear_shot = false;

        return;
    }

    const to = target.sub(s.pos);
    const dist = to.length();

    b.clear_shot = dist <= fire_range and dist > 1e-3 and clearance(s.pos, to.scale(1 / dist), dist - 0.5) >= dist - 0.6;
}

fn track(b: *Bot, gap: f32, settled: bool, dt: f32) bool {
    if (settled or gap < b.best - 0.75) {
        b.best = gap;
        b.idle = 0;

        return false;
    }

    b.idle += dt;

    if (b.idle < stuck_time) return false;

    b.idle = 0;
    b.best = std.math.inf(f32);

    return true;
}

pub fn think(b: *Bot, s: *const drone.State, target: Vec3, enemy: bool, tick: u32, dt: f32) Output {
    if (s.destroyed) return .{};

    if (b.due(tick)) look(b, s, target, enemy);

    const skill = b.skill;
    const to = target.sub(s.pos);
    const flat_dist = to.flatLength();
    const dist = to.length();
    const reach = 8 + s.vel.flatLength() * 0.7;
    const in_band = enemy and flat_dist >= near_range and flat_dist <= far_range;
    const gap = if (enemy) @max(0, flat_dist - far_range) + @max(0, near_range - flat_dist) else flat_dist;

    if (track(b, gap, in_band or (!enemy and flat_dist < 3), dt)) {
        const lean: f32 = if (b.left > b.right) -1 else 1;
        const swing = 1.2 + @as(f32, @floatFromInt(b.turns % 3)) * 0.4;

        b.turns += 1;
        b.recover = recover_time;
        b.heading = wrapAngle(s.yaw + lean * swing);
    }

    var out: Output = .{};
    var heading = std.math.atan2(to.x, to.z);
    var pace: f32 = 0.7 + 0.3 * skill;

    if (enemy) {
        out.input.forward = if (flat_dist > far_range) 1 else if (flat_dist < near_range) -0.7 else (flat_dist - 18) / 12;

        b.strafe_clock += dt;

        const switch_at = 2.6 - 1.2 * skill;

        if (b.strafe_clock > switch_at or (b.strafe > 0 and b.right < 2.5) or (b.strafe < 0 and b.left < 2.5)) {
            b.strafe_clock = 0;
            b.strafe = -b.strafe;
        }

        if (flat_dist < far_range + 10) out.input.strafe = b.strafe * (0.35 + 0.5 * skill);
    } else {
        out.input.forward = std.math.clamp(flat_dist / 8, 0, 1);
    }

    var want_y = target.y + if (enemy) @as(f32, 2) else 0;

    if (b.ahead < reach) {
        const close = 1 - b.ahead / reach;

        want_y = @max(want_y, s.pos.y + 6);
        pace *= 1 - close * 0.7;

        if (b.above < reach * 0.6) heading = s.yaw + (if (b.left > b.right) @as(f32, -1) else 1) * 1.2;
    }

    if (b.recover > 0) {
        b.recover -= dt;
        heading = b.heading;
        want_y = s.pos.y + 8;
        pace = 0.6;
        out.input.forward = 1;
        out.input.strafe = 0;
    }

    out.input.forward = std.math.clamp(out.input.forward * pace, -1, 1);
    out.input.climb = std.math.clamp((want_y - s.pos.y) * 0.5, -1, 1);
    out.input.yaw = std.math.clamp(wrapAngle(heading - s.yaw) * (2 + 2 * skill), -1, 1);

    const want_pitch = std.math.atan2(to.y, @max(flat_dist, 0.1));

    out.input.pitch = std.math.clamp((want_pitch - s.pitch) * 4, -1, 1);

    const open_road = b.ahead >= reach and b.recover <= 0;
    const far = if (enemy) flat_dist > fire_range else flat_dist > 40;

    out.input.boost = open_road and far and s.energy > 0.35;

    if (enemy and dist <= fire_range and dist > 1e-3 and b.clear_shot) {
        const cone = 0.35 - 0.27 * skill;
        const off = std.math.acos(std.math.clamp(s.aim().dot(to.scale(1 / dist)), -1, 1));

        out.fire = off <= cone;
    }

    return out;
}

pub fn ram(b: *Bot, s: *const drone.State, target: Vec3, tick: u32) Output {
    if (s.destroyed) return .{};

    if (b.due(tick)) look(b, s, target, false);

    const gap = target.sub(s.pos);
    const pace = target.sub(b.last).scale(1 / tick_dt);
    const fresh = b.seen +% 1 == tick and pace.length() < 60;
    const eta = std.math.clamp(gap.length() / @max(s.speed(), 14), 0, 1.2);
    const to = if (s.inertia and fresh) gap.add(b.pace.scale(eta)) else gap;

    b.pace = if (fresh) b.pace.add(pace.sub(b.pace).scale(0.2)) else .{};
    b.last = target;
    b.seen = tick;

    const dist = gap.length();
    const flat = @max(to.flatLength(), 0.1);
    const reach = 8 + s.vel.flatLength() * 0.7;
    const off = wrapAngle(std.math.atan2(to.x, to.z) - s.yaw);
    var want_y = s.pos.y + to.y;
    var out: Output = .{};

    if (b.ahead < reach and b.ahead + 1 < flat) want_y = @max(want_y, s.pos.y + 6);

    out.input.yaw = std.math.clamp(off * (2.5 + 2 * b.skill), -1, 1);
    out.input.forward = if (@abs(off) < 1.1) 1 else 0.25;
    out.input.climb = std.math.clamp((want_y - s.pos.y) * 0.6, -1, 1);
    out.input.pitch = std.math.clamp((std.math.atan2(to.y, flat) - s.pitch) * 4, -1, 1);
    if (s.inertia) {
        const drift = s.vel.dot(s.right()) / @max(s.vel.flatLength(), 4);

        out.input.strafe = std.math.clamp(-drift * 2.2, -1, 1);
    }

    out.input.boost = @abs(off) < 0.3 and b.ahead >= reach and s.energy > 0.2 and dist > 8;
    const closing = s.vel.sub(b.pace).dot(gap) > 0;

    out.fire = dist <= ram_contact or (dist <= ram_trigger and !closing);

    return out;
}

const testing = std.testing;
const map = @import("map.zig");

test {
    _ = drone;
}

test "bots split ray work across three ticks" {
    var due: [3]u32 = @splat(0);

    for (0..9) |i| {
        const b = Bot.init(0.5, i);

        for (0..3) |t| {
            if (b.due(@intCast(t))) due[t] += 1;
        }
    }

    try testing.expectEqual([3]u32{ 3, 3, 3 }, due);
}

var wall = [_]map.Piece{.{ .shape = .{ .box = .{ .min = .{ .x = -0.5, .y = -30, .z = -20 }, .max = .{ .x = 0.5, .y = 0, .z = 20 } } } }};

test "a bot closes on a target behind a wall and opens fire" {
    terrain.current = .facility;

    var top: f32 = -1e9;
    var z: f32 = -20;

    while (z <= 20) : (z += 1) top = @max(top, terrain.height(0, z));

    wall[0].shape.box.max.y = top + 14;

    const saved = world.pieces;

    world.pieces = &wall;
    defer world.pieces = saved;

    const target: Vec3 = .{ .x = 30, .y = terrain.height(30, 0) + 3, .z = 0 };
    var s: drone.State = .{};

    drone.reset(&s, .{ .x = -30, .y = terrain.height(-30, 0) + 3, .z = 0 }, std.math.pi / 2.0);

    try testing.expect(clearance(s.pos, target.sub(s.pos).normalize(), 60) < 40);

    var b = Bot.init(0.6, 0);
    var fired = false;
    var tick: u32 = 0;
    const dt: f32 = 1.0 / 60.0;

    while (tick < 20 * 60 and !fired) : (tick += 1) {
        const out = think(&b, &s, target, true, tick, dt);

        drone.step(&s, out.input, dt);

        try testing.expect(!s.destroyed);

        fired = out.fire;
    }

    try testing.expect(fired);
    try testing.expect(s.pos.sub(target).length() <= fire_range);
}

test "a ramming bot closes to trigger range in the open" {
    terrain.current = .facility;

    const saved = world.pieces;

    world.pieces = &.{};
    defer world.pieces = saved;

    const target: Vec3 = .{ .x = 30, .y = terrain.height(30, 0) + 10, .z = 0 };
    var s: drone.State = .{};

    drone.reset(&s, .{ .x = -30, .y = terrain.height(-30, 0) + 10, .z = 0 }, 0);

    var b = Bot.init(0.7, 1);
    var hit = false;
    var tick: u32 = 0;
    const dt: f32 = 1.0 / 60.0;

    while (tick < 15 * 60 and !hit) : (tick += 1) {
        const out = ram(&b, &s, target, tick);

        drone.step(&s, out.input, dt);
        hit = out.fire;

    }

    try testing.expect(hit);
}

test "a ramming bot catches a drone that crosses its path" {
    terrain.current = .facility;

    const saved = world.pieces;

    world.pieces = &.{};
    defer world.pieces = saved;

    const y = terrain.height(0, 0) + 14;
    var target: Vec3 = .{ .x = 25, .y = y, .z = -20 };
    var s: drone.State = .{};

    drone.reset(&s, .{ .x = -25, .y = y, .z = 0 }, std.math.pi / 2.0);
    drone.equip(&s, drone.kamikaze);

    var b = Bot.init(0.7, 1);
    var hit = false;
    var tick: u32 = 0;
    const dt: f32 = 1.0 / 60.0;

    while (tick < 8 * 60 and !hit) : (tick += 1) {
        target.z += 9 * dt;

        const out = ram(&b, &s, target, tick);

        drone.step(&s, out.input, dt);
        hit = out.fire and target.sub(s.pos).length() <= ram_trigger;
    }

    try testing.expect(s.inertia);
    try testing.expect(hit);
}
