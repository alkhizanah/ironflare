const std = @import("std");
const math = @import("math.zig");
const geom = @import("geom.zig");
const parry = @import("parry.zig");
const weapons = @import("weapons.zig");
const movement = @import("movement.zig");
const map = @import("map.zig");

const Vec3 = math.Vec3;

pub const kept = 32;
pub const body_r: f32 = 0.6;
pub const rocket_life: f32 = 6;
pub const rocket_ignite: f32 = 0.06;
pub const rocket_thrust: f32 = 520;

const rocket_top = weapons.specs[weapons.indexOf("Bazooka")].speed;

pub const Phase = enum { free, flying, ending, done, returned, refused };

pub const Flight = struct {
    phase: Phase = .free,
    owner: u8 = 0,
    id: u16 = 0,
    kind: parry.Kind = .grenade,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    gravity: f32 = 0,
    damage: f32 = 0,
    splash: f32 = 0,
    knockback: f32 = 0,
    rally: u8 = 0,
    lived: f32 = 0,
    age: u32 = 0,
    stopped: ?u32 = null,
    bounced: bool = false,
    served: bool = false,
    asked: u16 = 0,
    due: u64 = 0,
    ended: u32 = 0,
    at: Vec3 = .{},
    trail: [kept]Vec3 = undefined,

    pub fn begin(f: Flight) Flight {
        var out = f;

        out.trail[0] = f.pos;

        return out;
    }

    pub fn active(f: Flight) bool {
        return f.phase == .flying or f.phase == .ending;
    }

    pub fn seconds(f: Flight) f32 {
        return @as(f32, @floatFromInt(f.age)) * movement.dt;
    }

    pub fn placeAt(f: Flight, age_s: f32) Vec3 {
        const last: f32 = @floatFromInt(f.age);
        const first: f32 = @floatFromInt(f.age -| (kept - 1));
        const t = std.math.clamp(age_s / movement.dt, first, last);
        const lo: u32 = @intFromFloat(@floor(t));
        const hi = @min(lo + 1, f.age);

        return f.trail[lo % kept].lerp(f.trail[hi % kept], t - @floor(t));
    }

    pub fn step(f: *Flight, pieces: []const map.Piece, bodies: []const Vec3) ?Vec3 {
        const before = f.age;

        f.age += 1;

        const blast = if (f.stopped == null) f.move(pieces, bodies) else null;

        f.trail[f.age % kept] = f.pos;

        if (blast != null) f.stopped = before;

        return blast;
    }

    fn move(f: *Flight, pieces: []const map.Piece, bodies: []const Vec3) ?Vec3 {
        const dt = movement.dt;

        f.life -= dt;
        f.lived += dt;

        if (f.life <= 0) return f.pos;

        f.motor(dt);
        f.vel.y -= f.gravity * dt;

        const travel = f.vel.scale(dt);
        const len = travel.length();

        if (len < 1e-6) return null;

        const dir = travel.scale(1 / len);
        const wall = movement.raycast(pieces, f.pos, dir, len);
        var limit = if (wall) |h| h.t else len;
        var struck = false;

        for (bodies) |b| {
            limit = geom.raySphere(f.pos, dir, limit, b, body_r) orelse continue;
            struck = true;
        }

        if (struck) return f.pos.add(dir.scale(@max(0, limit - 0.15)));

        const h = wall orelse {
            f.pos = f.pos.add(travel);

            return null;
        };

        if (f.kind == .rocket) return f.pos.add(dir.scale(@max(0, h.t - 0.15)));

        f.pos = f.pos.add(dir.scale(@max(0, h.t - 0.02))).add(h.normal.scale(0.12));
        f.vel = f.vel.sub(h.normal.scale(f.vel.dot(h.normal) * 1.55)).scale(0.62);
        f.bounced = true;

        return null;
    }

    fn motor(f: *Flight, dt: f32) void {
        if (f.kind != .rocket or rocket_life - f.life < rocket_ignite) return;

        const speed = f.vel.length();

        if (speed >= rocket_top or speed < 1e-3) return;

        f.vel = f.vel.scale(@min(rocket_top, speed + rocket_thrust * dt) / speed);
    }

    pub fn slack(f: Flight) f32 {
        return 1 + f.vel.length() * 0.034 + @as(f32, if (f.bounced) 1.2 else 0);
    }

    pub fn turned(f: Flight, owner: u8, id: u16, from: Vec3, age_s: f32, way: Vec3) Flight {
        const flown = @as(f32, @floatFromInt(f.stopped orelse f.age)) * movement.dt;
        const since = @max(0, flown - age_s);
        const back = parry.back(f.kind, f.life + since, f.lived - since, f.rally);
        var out = f;

        out.phase = .flying;
        out.owner = owner;
        out.id = id;
        out.pos = from;
        out.vel = way;
        out.life = back.life;
        out.lived = f.lived - since;
        out.rally = back.rally;
        out.age = 0;
        out.stopped = null;
        out.bounced = false;
        out.served = false;
        out.asked = 0;

        return out.begin();
    }
};

const expect = std.testing.expect;

test "the trail gives back where the shot was" {
    var f = (Flight{ .phase = .flying, .pos = .{ .y = 50 }, .vel = .{ .x = 12 }, .life = 5 }).begin();

    for (0..60) |_| _ = f.step(&.{}, &.{});

    try expect(@abs(f.placeAt(f.seconds()).x - 12) < 0.01);
    try expect(@abs(f.placeAt(f.seconds() - 0.2).x - 9.6) < 0.01);
    try expect(f.placeAt(0).x > 5);
}

test "a shot reports its blast once, at a body or when the fuse runs out" {
    var f = (Flight{ .phase = .flying, .pos = .{ .y = 50 }, .vel = .{ .x = 12 }, .life = 0.5 }).begin();
    var blasts: u32 = 0;

    for (0..60) |_| {
        if (f.step(&.{}, &.{}) != null) blasts += 1;
    }

    try expect(blasts == 1);

    f = (Flight{ .phase = .flying, .pos = .{ .y = 50 }, .vel = .{ .x = 12 }, .life = 5 }).begin();
    blasts = 0;

    for (0..60) |_| {
        if (f.step(&.{}, &.{.{ .x = 4, .y = 50 }})) |at| {
            blasts += 1;
            try expect(at.x > 3 and at.x < 4);
        }
    }

    try expect(blasts == 1);
}
