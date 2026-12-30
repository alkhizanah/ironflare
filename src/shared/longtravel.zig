const std = @import("std");
const vehicle = @import("vehicle.zig");
const terrain = @import("terrain.zig");

pub const first: u8 = 24;

pub const Long = struct {
    depth: f32,
    stiff: f32,
    damp: f32,
    settle: f32,
    hang: f32,
    lean: [2]f32,
    body: [2]f32,
    limit: [2]f32,
    feel: f32,
    climb: f32,
};

const makes = [_]Long{
    .{ .depth = 0.185, .stiff = 12.5, .damp = 0.28, .settle = 8, .hang = 0.17, .lean = .{ 1.7, 1.75 }, .body = .{ 62, 7.6 }, .limit = .{ 0.19, 0.15 }, .feel = 0.62, .climb = 0.5 },
    .{ .depth = 0.19, .stiff = 11, .damp = 0.3, .settle = 7, .hang = 0.18, .lean = .{ 1.9, 2.2 }, .body = .{ 44, 6.2 }, .limit = .{ 0.19, 0.19 }, .feel = 0.7, .climb = 0.78 },
    .{ .depth = 0.165, .stiff = 13, .damp = 0.3, .settle = 8.5, .hang = 0.15, .lean = .{ 1.5, 1.5 }, .body = .{ 66, 8.6 }, .limit = .{ 0.17, 0.13 }, .feel = 0.56, .climb = 0.6 },
};

pub fn of(kind: u8) ?*const Long {
    if (kind < first or kind - first >= makes.len) return null;

    return &makes[kind - first];
}

pub fn is(kind: u8) bool {
    return of(kind) != null;
}

const kick_most: f32 = 4.5;
const slowest: f32 = 1.5;

pub fn rough(v: *vehicle.Vehicle, long: *const Long, dt: f32) void {
    const s = &v.rush;

    if (!v.grounded or s.squash_prev > 0.05) {
        s.rolling = false;

        return;
    }

    const ahead = v.forward();
    const speeds = [2]*f32{ &s.front_v, &s.rear_v };
    const places = [2]f32{ s.front, s.rear };

    for (speeds, places, 0..) |speed, place, axle| {
        const at = v.pos.add(ahead.scale(vehicle.axles[v.kind][axle].z));
        const ground = terrain.height(at.x, at.z);
        const rise = std.math.clamp((ground - s.floor[axle]) / dt, -14, 14);

        if (s.rolling and !s.struck[axle] and @abs(v.speed) > slowest) {
            const push = std.math.clamp((rise - s.rise[axle]) * long.feel, -kick_most, kick_most);
            const room = std.math.clamp(1 - @abs(place) / long.depth, 0, 1);

            speed.* -= if (push * place < 0) push * room else push;
        }

        s.floor[axle] = ground;
        s.rise[axle] = rise;
    }

    s.rolling = true;
}

pub fn stop(long: *const Long, x: *f32, speed: *f32) void {
    const most = long.depth * 1.03;

    if (x.* < -most) {
        x.* = -most;
        speed.* = @max(speed.*, 0);
    } else if (x.* > long.hang) {
        x.* = long.hang;
        speed.* = @min(speed.*, 0);
    }
}

test "a buggy lands with a deep squash, one clear rebound, then settles" {
    const before = terrain.current;

    defer {
        terrain.current = before;
        terrain.configure();
    }

    for (makes, 0..) |make, i| {
        terrain.current = .facility;
        terrain.configure();

        var v = vehicle.spawn(first + @as(u8, @intCast(i)), .{ .z = -20 }, 0);
        var deepest: f32 = 0;
        var highest: f32 = 0;
        var clock: f32 = 0;

        v.occupied = true;
        vehicle.settle(&v, &.{});
        v.pos.y += 2.4;
        v.grounded = false;
        v.speed = 18;

        for (0..240) |_| {
            vehicle.step(&v, .{ .throttle = 1 }, &.{}, 1.0 / 60.0);

            if (!v.grounded and deepest == 0) continue;

            clock += 1.0 / 60.0;
            deepest = @min(deepest, v.rush.front);

            if (v.rush.front_v > 0 or deepest < 0) highest = @max(highest, v.rush.front);
            if (clock > 1.3) try std.testing.expect(@abs(v.rush.front) < 0.02);
        }

        try std.testing.expect(deepest < -make.depth * 0.7);
        try std.testing.expect(highest > 0.015 and highest < make.depth * 0.7);
        try std.testing.expect(v.speed > 17);
    }
}

test "rough ground keeps the wheels of a buggy working" {
    const before = terrain.current;

    defer {
        terrain.current = before;
        terrain.configure();
    }

    terrain.current = .forest_race;
    terrain.configure();

    var v = vehicle.spawn(first, .{ .x = 0, .z = 0 }, 0.6);
    var swing: f32 = 0;

    v.occupied = true;
    vehicle.settle(&v, &.{});
    v.speed = 14;

    for (0..180) |_| {
        const was = v.rush.front;

        vehicle.step(&v, .{ .throttle = 1 }, &.{}, 1.0 / 60.0);
        swing += @abs(v.rush.front - was);
    }

    try std.testing.expect(swing > 0.1);
}
