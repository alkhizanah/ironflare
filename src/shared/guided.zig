const std = @import("std");
const math = @import("math.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const Target = union(enum) {
    none,
    jet: u8,
    vehicle: u8,
    ship: u8,
    soldier: u8,
    point: Vec3,
};

pub const Kind = enum { air, surface, torpedo };

pub const Make = struct {
    top: f32,
    push: f32,
    turn: f32,
    fuel: f32,
    view: f32,
    reach: f32,
    drop: f32 = 0,
    climb: f32 = 0,
    tip: f32 = 0,
};

pub const Missile = struct {
    active: bool = false,
    kind: Kind = .air,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    owner: u8 = 0,
    target: Target = .none,
    fuel: f32 = 0,
    lived: f32 = 0,
    fooled: bool = false,
    make: ?Make = null,

    pub fn made(m: Missile) Make {
        return m.make orelse makeOf(m.kind);
    }

    pub fn burning(m: Missile) bool {
        return m.fuel > 0;
    }

    pub fn lit(m: Missile) bool {
        return m.burning() and m.lived >= m.made().drop;
    }

    pub fn tipping(m: Missile) bool {
        const make = m.made();

        return make.tip > 0 and m.lived < make.climb + tip_time;
    }
};

pub const Lock = struct {
    target: Target = .none,
    held: f32 = 0,
    full: bool = false,
};

pub const Flare = struct {
    active: bool = false,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
};

pub const flare_life: f32 = 3.2;
const flare_reach: f32 = 900;
const flare_late: f32 = 90;
const flare_edge: f32 = 0.12;
const flare_view: f32 = 0.6;
const flare_fall: f32 = 9.8;
const flare_drag: f32 = 0.9;
const coast_drag: f32 = 0.22;
const coast_time: f32 = 1.2;
const lead_limit: f32 = 2.5;
const lock_fade: f32 = 2;
const tip_time: f32 = 1.7;
const tip_ease: f32 = 0.3;
const rail_drop: f32 = 7;

pub fn makeOf(kind: Kind) Make {
    return switch (kind) {
        .air => .{ .top = 980, .push = 620, .turn = 1.05, .fuel = 5.5, .view = 0.95, .reach = 16 },
        .surface => .{ .top = 420, .push = 260, .turn = 0.95, .fuel = 9, .view = 1.4, .reach = 5 },
        .torpedo => .{ .top = 34, .push = 14, .turn = 0.45, .fuel = 28, .view = 1.6, .reach = 4 },
    };
}

pub fn launch(kind: Kind, pos: Vec3, vel: Vec3, owner: u8, target: Target) Missile {
    return .{ .active = true, .kind = kind, .pos = pos, .vel = vel, .owner = owner, .target = target, .fuel = makeOf(kind).fuel };
}

pub fn launchMade(kind: Kind, make: Make, pos: Vec3, vel: Vec3, owner: u8, target: Target) Missile {
    var m = launch(kind, pos, vel, owner, target);

    m.make = make;
    m.fuel = make.fuel;

    return m;
}

pub fn same(a: Target, b: Target) bool {
    return std.meta.eql(a, b);
}

pub fn lockStep(lock: *Lock, seen: ?Target, need_s: f32, dt: f32) void {
    const now = seen orelse {
        lock.full = false;
        lock.held = @max(0, lock.held - dt * lock_fade);

        if (lock.held <= 0) lock.target = .none;

        return;
    };

    if (!same(lock.target, now)) lock.* = .{ .target = now };

    lock.held = @min(need_s, lock.held + dt);
    lock.full = lock.held >= need_s;
}

pub fn angle(a: Vec3, b: Vec3) f32 {
    return std.math.atan2(a.cross(b).length(), a.dot(b));
}

pub fn turned(dir: Vec3, want: Vec3, most: f32) Vec3 {
    const off = angle(dir, want);

    if (off <= most) return want;

    var axis = dir.cross(want);

    if (axis.length() < 1e-5) axis = dir.cross(if (@abs(dir.y) < 0.9) math.up else vec(1, 0, 0));

    const side = axis.normalize().cross(dir);

    return dir.scale(@cos(most)).add(side.scale(@sin(most))).normalize();
}

pub fn lead(from: Vec3, speed: f32, at: Vec3, moving: Vec3) Vec3 {
    var t = @min(lead_limit, at.distance(from) / @max(1, speed));

    for (0..2) |_| t = @min(lead_limit, at.add(moving.scale(t)).distance(from) / @max(1, speed));

    return at.add(moving.scale(t));
}

pub fn step(m: *Missile, at: ?Vec3, moving: Vec3, dt: f32) void {
    if (!m.active) return;

    const make = m.made();
    var dir = m.vel.normalize();
    var speed = m.vel.length();

    m.lived += dt;

    if (m.lived < make.drop) {
        m.vel.y -= rail_drop * dt;
        m.pos = m.pos.add(m.vel.scale(dt));

        return;
    }

    if (m.burning()) {
        m.fuel = @max(0, m.fuel - dt);
        speed = if (speed < make.top) @min(make.top, speed + make.push * dt) else math.approach(speed, make.top, make.push * 0.5 * dt);
    } else {
        speed -= speed * coast_drag * dt;
        m.fuel -= dt;
    }

    if (at) |p| {
        var goal = lead(m.pos, speed, p, moving).sub(m.pos);

        if (m.kind == .torpedo) goal.y = 0;

        const tipped = m.tipping();
        const eased = math.clamp01((m.lived - make.climb) / tip_ease);
        const rate = if (tipped) @max(make.turn, make.tip) * eased else make.turn;

        if (m.lived >= make.climb and m.fuel >= 0 and goal.length() > 0.01 and (tipped or angle(dir, p.sub(m.pos)) < make.view)) dir = turned(dir, goal.normalize(), rate * dt);
    }

    m.vel = dir.scale(speed);
    m.pos = m.pos.add(m.vel.scale(dt));

    if (m.fuel < -coast_time) m.active = false;
}

pub fn passed(m: Missile, at: Vec3, moving: Vec3, dt: f32) f32 {
    const rel = m.pos.sub(at);
    const back = m.vel.sub(moving).scale(-dt);
    const len2 = back.dot(back);
    const t = if (len2 > 1e-6) math.clamp01(-rel.dot(back) / len2) else 0;

    return rel.add(back.scale(t)).length();
}

pub fn struck(m: Missile, at: Vec3, moving: Vec3, size: f32, dt: f32) bool {
    return m.active and passed(m, at, moving, dt) <= m.made().reach + size;
}

pub fn dropFlare(pos: Vec3, vel: Vec3) Flare {
    return .{ .active = true, .pos = pos, .vel = vel, .life = flare_life };
}

pub fn flareStep(f: *Flare, dt: f32) void {
    if (!f.active) return;

    f.life -= dt;
    f.vel = f.vel.scale(@max(0, 1 - flare_drag * dt));
    f.vel.y -= flare_fall * dt;
    f.pos = f.pos.add(f.vel.scale(dt));

    if (f.life <= 0) f.active = false;
}

pub fn fooled(m: Missile, flares: []const Flare, target_pos: Vec3) ?usize {
    if (!m.active or m.fooled or m.kind != .air) return null;

    const dir = m.vel.normalize();
    const to = target_pos.sub(m.pos);

    if (to.length() < flare_late) return null;

    const own = angle(dir, to);
    var best: ?usize = null;
    var least = @min(flare_view, own + flare_edge);

    for (flares, 0..) |f, i| {
        if (!f.active) continue;

        const d = f.pos.sub(m.pos);
        const off = angle(dir, d);

        if (d.length() > flare_reach or off >= least) continue;

        least = off;
        best = i;
    }

    return best;
}

const tick: f32 = 1.0 / 60.0;

fn chase(m: *Missile, at: *Vec3, moving: Vec3, seconds: f32) bool {
    var t: f32 = 0;

    while (t < seconds and m.active) : (t += tick) {
        at.* = at.add(moving.scale(tick));
        step(m, at.*, moving, tick);

        if (struck(m.*, at.*, moving, 6, tick)) return true;
    }

    return false;
}

test "an air missile catches a jet that crosses in front of it" {
    var m = launch(.air, .{ .y = 2000 }, vec(0, 0, 420), 0, .{ .jet = 1 });
    var at = vec(0, 2000, 1500);

    try std.testing.expect(chase(&m, &at, vec(260, 0, 200), 6));
    try std.testing.expect(m.lived < 3.5);
}

test "a missile chasing from behind hits after about two seconds" {
    var m = launch(.air, .{ .y = 2000 }, vec(0, 0, 420), 0, .{ .jet = 1 });
    var at = vec(0, 2000, 900);

    try std.testing.expect(chase(&m, &at, vec(0, 0, 380), 6));
    try std.testing.expect(m.lived > 1.2 and m.lived < 2.6);
}

test "a missile sent straight up tips over and still catches a circling jet" {
    const make: Make = .{ .top = 180, .push = 100, .turn = 0.46, .fuel = 9, .view = 1.35, .reach = 5, .climb = 0.4, .tip = 2.4 };

    for ([_]f32{ 200, 380, 700, 1100 }) |far| {
        var m = launchMade(.air, make, .{ .y = 8 }, vec(0, 28, 3), 0, .{ .jet = 0 });
        var yaw: f32 = std.math.pi / 2.0;
        var at = vec(0, 150, far);
        var hit = false;

        for (0..60 * 10) |_| {
            const moving = math.flatDir(yaw).scale(84);

            yaw += 84 / far * tick;
            at = at.add(moving.scale(tick));
            step(&m, at, moving, tick);

            if (struck(m, at, moving, 3, tick)) hit = true;
            if (hit or !m.active) break;
        }

        try std.testing.expect(hit);
    }
}

test "a missile dropped from a wing falls first and then lights" {
    var m = launchMade(.air, .{ .top = 330, .push = 220, .turn = 0.75, .fuel = 6, .view = 1.1, .reach = 6, .drop = 0.3 }, .{ .y = 500 }, vec(0, 0, 90), 0, .none);

    for (0..12) |_| step(&m, null, .{}, tick);

    try std.testing.expect(!m.lit() and m.pos.y < 500 and m.vel.z < 91);

    for (0..60) |_| step(&m, null, .{}, tick);

    try std.testing.expect(m.lit() and m.vel.length() > 200);
}

test "a missile never turns faster than its make allows" {
    var m = launch(.air, .{}, vec(0, 0, 900), 0, .{ .jet = 1 });

    for (0..120) |_| {
        const before = m.vel.normalize();

        step(&m, vec(600, 200, 300), .{}, tick);

        try std.testing.expect(angle(before, m.vel.normalize()) <= makeOf(.air).turn * tick + 1e-3);
    }
}

test "a target behind the missile is lost" {
    var m = launch(.air, .{}, vec(0, 0, 900), 0, .{ .jet = 1 });

    step(&m, vec(0, 0, -300), .{}, tick);

    try std.testing.expectApproxEqAbs(@as(f32, 0), m.vel.x, 1e-3);
    try std.testing.expect(m.vel.z > 0);
}

test "a missile runs out of fuel and ends" {
    var m = launch(.air, .{}, vec(0, 0, 400), 0, .none);
    var t: f32 = 0;

    while (m.active and t < 30) : (t += tick) step(&m, null, .{}, tick);

    try std.testing.expect(t > 5 and t < 8);
}

test "a make can be given per missile" {
    var slow = makeOf(.air);

    slow.top = 240;
    slow.fuel = 7;

    var m = launchMade(.air, slow, .{}, vec(0, 0, 60), 3, .{ .jet = 0 });

    for (0..240) |_| step(&m, null, .{}, tick);

    try std.testing.expectApproxEqAbs(@as(f32, 240), m.vel.length(), 1);
    try std.testing.expect(m.owner == 3);
}

test "a torpedo stays at its depth" {
    var m = launch(.torpedo, vec(0, -3, 0), vec(0, 0, 10), 0, .{ .ship = 0 });

    for (0..300) |_| step(&m, vec(60, 4, 200), .{}, tick);

    try std.testing.expectApproxEqAbs(@as(f32, -3), m.pos.y, 1e-3);
    try std.testing.expect(m.pos.x > 1);
}

test "a lock fills, holds and starts again on a new target" {
    var lock: Lock = .{};

    for (0..30) |_| lockStep(&lock, .{ .jet = 2 }, 0.8, tick);

    try std.testing.expect(!lock.full and lock.held > 0.4);

    for (0..30) |_| lockStep(&lock, .{ .jet = 2 }, 0.8, tick);

    try std.testing.expect(lock.full);

    lockStep(&lock, .{ .jet = 3 }, 0.8, tick);

    try std.testing.expect(!lock.full and same(lock.target, .{ .jet = 3 }));

    for (0..10) |_| lockStep(&lock, null, 0.8, tick);

    try std.testing.expect(lock.target == .none);
}

test "a flare in time pulls the missile away and a late one does not" {
    var m = launch(.air, .{}, vec(0, 0, 900), 0, .{ .jet = 0 });
    const flares = [_]Flare{ .{}, dropFlare(vec(6, -6, 480), .{}) };

    try std.testing.expect(fooled(m, &flares, vec(20, 30, 520)).? == 1);
    try std.testing.expect(fooled(m, &flares, vec(0, 0, 60)) == null);
    try std.testing.expect(fooled(m, flares[0..1], vec(20, 30, 520)) == null);

    m.fooled = true;

    try std.testing.expect(fooled(m, &flares, vec(20, 30, 520)) == null);
}

test "flares fall, slow down and burn out" {
    var f = dropFlare(.{ .y = 1000 }, vec(0, 0, 300));

    for (0..60) |_| flareStep(&f, tick);

    try std.testing.expect(f.active and f.vel.z < 200 and f.pos.y < 1000);

    for (0..200) |_| flareStep(&f, tick);

    try std.testing.expect(!f.active);
}
