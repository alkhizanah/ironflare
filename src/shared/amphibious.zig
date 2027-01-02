// Battle vehicles use the same throttle, steering, momentum, collisions and nitro
// on water as on land. This module supplies the buoyancy and the tyre swelling.
const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const battle = @import("maps/battle_maps.zig");
const ship = @import("ship.zig");
const vehicle = @import("vehicle.zig");
const Vec3 = math.Vec3;
const Vehicle = vehicle.Vehicle;
const smooth = terrain.smooth;

const plane_rise: f32 = 0.021;
const nitro_rise: f32 = 0.004;
const look_ahead: f32 = 0.18;
const swell_rate: f32 = 13;
pub const tilt_rate: f32 = 8;
const tilt_lag: f32 = 1 / tilt_rate;
const shelf: f32 = 0.3;
pub const growth: f32 = 0.12;

pub const Phase = enum(u2) { road, entering_water, water, exiting_water };

pub const State = struct {
    phase: Phase = .road,
    contact: u4 = 0,
    level: f32 = 0,
    crest_wait: f32 = 0,
    progress: f32 = 0,
    front: f32 = 0,
    rear: f32 = 0,
    support: f32 = 0,
    impact: f32 = 0,
    pace: [2]f32 = .{ 0, 0 },

    pub fn blend(s: *State, before: State, t: f32) void {
        s.progress = std.math.lerp(before.progress, s.progress, t);
        s.front = std.math.lerp(before.front, s.front, t);
        s.rear = std.math.lerp(before.rear, s.rear, t);
        s.support = std.math.lerp(before.support, s.support, t);
    }
};

pub fn enabled(v: *const Vehicle) bool {
    return !v.racing and battle.current() != null;
}

pub fn draftOf(kind: usize) f32 {
    if (vehicle.specs[kind].class == .bike) return 0.56;

    return std.math.clamp(radiusOf(kind) * 1.68, 0.52, 0.62);
}

pub fn droopOf(kind: usize, radius: f32) f32 {
    return @max(0, radius * (2 + growth) - draftOf(kind) + 0.06);
}

fn radiusOf(kind: usize) f32 {
    const pair = vehicle.axles[kind];

    return @max(pair[0].y, pair[1].y);
}

pub fn spinStep(v: *const Vehicle, road_step: f32, dt: f32) f32 {
    const wet = v.marine.support;

    if (wet <= 0) return road_step;

    const drive: f32 = if (v.boosting) 0.62 else 0.5;
    const rate = drive * v.speed / (1 + 0.03 * @abs(v.speed)) / @max(v.spec().wheel, 0.1);

    return std.math.lerp(road_step, rate * dt, wet);
}

// Battle Volcano has elevated lakes as well as the sea. Its cached terrain
// field is the same bed used by both the map water mask and the hull physics.
fn surface(land: *const battle.Map, x: f32, z: f32) f32 {
    return if (land.waterLevel) |level| level(x, z) else land.sea_level;
}

pub fn levelAt(x: f32, z: f32) ?f32 {
    const land = battle.current() orelse return null;
    const level = surface(land, x, z);
    return if (land.height(x, z) < level) level else null;
}

fn depthAt(land: *const battle.Map, at: Vec3, level: f32) f32 {
    return if (surface(land, at.x, at.z) == level) @max(0, level - land.height(at.x, at.z)) else 0;
}

const Probe = struct { depth: f32, wave: f32 };

// Actual gameplay water mask, including dry piers. Wave displacement shares the
// ship clock, attenuated to a short hull and the mostly flat rendered surface.
fn probe(land: *const battle.Map, at: Vec3, level: f32) Probe {
    const depth = depthAt(land, at, level);

    return .{ .depth = depth, .wave = ship.swell(at.x, at.z, vehicle.marine_time) * 0.15 * math.clamp01(depth / 6) };
}

pub const Ride = struct {
    afloat: bool = false,
    pitch: f32 = 0,
    roll: f32 = 0,
};

pub fn swellFor(depth: f32) f32 {
    return smooth(0.03, 0.4, depth);
}

pub fn spring(x: *f32, pace: *f32, goal: f32, rate: f32, dt: f32) void {
    const damp = 1 + 2 * rate * dt + rate * rate * dt * dt;

    pace.* = (pace.* + rate * rate * (goal - x.*) * dt) / damp;
    x.* += pace.* * dt;

    if (x.* > 0 and x.* < 1 and (@abs(goal - x.*) > 0.002 or @abs(pace.*) > 0.03)) return;

    x.* = if (@abs(goal - x.*) <= 0.01) goal else std.math.clamp(x.*, 0, 1);
    pace.* = 0;
}

fn inflate(v: *Vehicle, land: *const battle.Map, level: f32, stand: f32, dt: f32) void {
    const m = &v.marine;
    const f = v.forward();
    const soon = v.pos.add(f.scale(v.speed * look_ahead)).add(v.right().scale(v.side * look_ahead));
    const height = v.pos.y + (if (v.grounded) 0 else v.vy * look_ahead) - level;
    const near: f32 = if (v.grounded and stand > level + 0.03 and stand > land.height(v.pos.x, v.pos.z) + 0.3) 0 else 1 - smooth(1.4, 4, height);
    const axles = vehicle.axles[v.kind];

    for ([_]*f32{ &m.front, &m.rear }, &m.pace, 0..) |x, *pace, i| {
        const now = depthAt(land, v.pos.add(f.scale(axles[i].z)), level);
        const next = depthAt(land, soon.add(f.scale(axles[i].z)), level);
        const shore = swellFor(next);
        const goal = @max(shore * near, if (now > 0 and next > 0) swellFor(now) * near * 0.5 else 0);

        spring(x, pace, goal, swell_rate, dt);
    }

    m.progress = (m.front + m.rear) * 0.5;
}

fn label(m: *State) void {
    const wet = m.contact != 0 or m.support > 0;

    m.phase = if (!wet and m.front == 0 and m.rear == 0)
        .road
    else if (m.support > 0.8 and m.progress > 0.97)
        .water
    else if (m.pace[0] + m.pace[1] < 0)
        .exiting_water
    else
        .entering_water;
}

fn blended(rest: f32, bed: f32) f32 {
    const over = bed - rest;

    if (over <= -shelf) return rest;
    if (over >= shelf) return bed;

    return rest + (over + shelf) * (over + shelf) / (4 * shelf);
}

const Bed = struct { height: f32, pitch: f32 };

fn bedUnder(land: *const battle.Map, at: Vec3, f: Vec3, axles: [2]Vec3) Bed {
    const front = land.height(at.x + f.x * axles[0].z, at.z + f.z * axles[0].z);
    const rear = land.height(at.x + f.x * axles[1].z, at.z + f.z * axles[1].z);
    const span = axles[0].z - axles[1].z;
    const middle = rear + (front - rear) * (-axles[1].z / span);

    return .{ .height = @max(middle, land.height(at.x, at.z)), .pitch = std.math.clamp(std.math.atan2(front - rear, span), -0.5, 0.5) };
}

pub fn update(v: *Vehicle, stand: f32, dt: f32) Ride {
    if (!enabled(v)) return .{};

    const land = battle.current().?;
    const level = surface(land, v.pos.x, v.pos.z);
    const m = &v.marine;
    const last = m.contact;
    const draft = draftOf(v.kind);
    const fall = @min(0, v.vy * dt);

    if (m.phase == .road and v.pos.y + fall > level + 5) {
        m.* = .{};

        return .{};
    }

    m.level = level;
    m.crest_wait = @max(0, m.crest_wait - dt);
    m.impact = @max(0, m.impact - dt * 42);
    inflate(v, land, level, stand, dt);

    const axles = vehicle.axles[v.kind];
    const f = v.forward();
    const right = v.right();
    const pitch = @sin(v.ground_pitch);
    const roll = @sin(v.ground_roll);
    const two = v.twoWheeled();
    var wheels: [4]Probe = undefined;
    var displacement: f32 = 0;
    var water: f32 = 0;

    m.contact = 0;

    for (&wheels, 0..) |*p, i| {
        const a = axles[i / 2];
        const x: f32 = if (two) 0 else if (i % 2 == 0) -@abs(a.x) else @abs(a.x);
        const at = v.pos.add(f.scale(a.z)).add(right.scale(x)).add(.{ .y = pitch * a.z - roll * x });

        p.* = probe(land, at, level);
        displacement += p.wave;
        water += smooth(0, 0.25, p.depth);

        if (p.depth > 0 and at.y + fall < level + p.wave - 0.01) m.contact |= @as(u4, 1) << @intCast(i);
    }

    const bow = v.spec().length * 0.4;
    var keel: [3]Probe = undefined;

    for (&keel, [_]f32{ bow, 0, -bow }) |*p, z| {
        p.* = probe(land, v.pos.add(f.scale(z)), level);
        displacement += p.wave;
        water += smooth(0, 0.25, p.depth);
    }

    const launching = !v.grounded and v.vy > 0 and m.crest_wait > 2.4;

    if (launching or stand >= level) m.contact = 0;

    const immersion = if (launching or stand >= level) 0 else (level + displacement / 7 - v.pos.y - fall) / draft;

    m.support = smooth(0.15, 0.7, immersion) * (water / 7);

    defer label(m);

    if ((m.contact & ~last) != 0 and (m.support < 0.7 or (last == 0 and v.vy < -1.2))) {
        const hit = @max(0, -if (v.grounded) v.climb else v.vy);

        m.impact = @max(m.impact, @min(30, hit + @abs(v.speed) * 0.085));

        if (last == 0) {
            v.rush.front_v -= @min(1.2, m.impact * 0.1);
            v.rush.rear_v -= @min(0.8, m.impact * 0.06);
        }
    }

    if (launching) return .{};

    const plane = smooth(3, 37, @abs(v.speed));
    const boost: f32 = if (v.boosting) nitro_rise * plane else 0;
    const deployed = -draft + plane_rise * plane + boost;
    const rest = level + displacement / 7 * 0.34 + deployed;
    const travel = f.scale(v.speed).add(right.scale(v.side));
    const here = bedUnder(land, v.pos, f, axles);
    const floor = @max(stand, here.height);

    const past = bedUnder(land, v.pos.sub(travel.scale(dt)), f, axles).height - here.height;
    const older = bedUnder(land, v.pos.sub(travel.scale(2 * dt)), f, axles).height - here.height;
    const goal = blended(rest, floor);
    const before = blended(rest, floor + past);
    const held = v.grounded or last != 0 or m.support > 0;
    const close = held and @abs(v.pos.y - before) < 0.3;

    if (floor >= rest + shelf) {
        if (close and !v.grounded and floor + past < rest + shelf) {
            v.grounded = true;
            v.climb = v.vy;
            v.vy = 0;
        }

        return .{};
    }

    if (water <= 0 and !close) return .{};

    const shore = close and floor > rest - shelf;
    const hold: f32 = if (shore) 1 else m.support;

    if (hold <= 0) return .{};

    const swell_pitch = (keel[0].wave - keel[2].wave) / (2 * bow);
    // On a fast, steep up-swell, water can push the keel up but cannot
    // pull it down. Use the underlying wave slope before ride smoothing.
    const rise = v.speed * swell_pitch / 0.15;

    if (m.crest_wait == 0 and m.progress > 0.9 and v.boosting and v.speed > 52 and
        @min(keel[0].depth, keel[2].depth) > 5 and rise > 2.6 and keel[1].wave > 0.005 and v.pos.y > level + deployed - 0.105)
    {
        const launch_speed = rise * 1.75;

        v.vy = @min(6.8, @sqrt(launch_speed * launch_speed + 2 * 22 * 0.12));
        m.crest_wait = 2.8;
        m.support = 0;
        m.contact = 0;

        return .{};
    }

    const flow = (goal - before) / dt;
    const came = (before - blended(rest, floor + older)) / dt;
    const vy = if (v.grounded) v.climb else v.vy;
    const accel = 145 * hold * (before - v.pos.y) - 22 * (1 - hold);

    v.vy = @max(flow + (vy - came + accel * dt) / (1 + dt * 20 * hold), @min(flow, 0) - 5 - 40 * (1 - hold));
    v.aloft = 0;
    v.raised = 0;
    v.droop = 0;
    v.load = 1;
    m.support = @max(m.support, 0.03);

    const next = v.pos.y + v.vy * dt;

    if (next < floor - 0.25 and v.vy < -4) return .{};

    v.pos.y = @max(next, floor);
    v.grounded = false;
    v.climb = 0;

    const swell_roll = if (two) 0 else (wheels[0].wave + wheels[2].wave - wheels[1].wave - wheels[3].wave) / (4 * @abs(axles[0].x));
    const bank = std.math.clamp(v.yaw_rate * v.speed * 0.0028, -0.077, 0.077);
    const calm = swell_pitch + std.math.sign(v.speed) * (0.014 * plane + 0.5 * boost) - @min(0.065, m.impact * 0.004);
    const ahead = bedUnder(land, v.pos.add(travel.scale(tilt_lag)), f, axles);
    const touch = math.clamp01((ahead.height - rest + shelf) / (2 * shelf));
    const tilt = std.math.lerp(calm, ahead.pitch, touch);

    return .{ .afloat = true, .pitch = tilt, .roll = swell_roll + bank };
}

// Replicas receive the two independent, quantized axle values. Interpolate
// these rather than running a second controller on snapshot positions.
pub fn mimic(v: *Vehicle, front: f32, rear: f32, dt: f32) void {
    const m = &v.marine;

    if (!enabled(v)) {
        m.* = .{};

        return;
    }

    const rate = 1 - @exp(-23 * dt);

    for ([_]*f32{ &m.front, &m.rear }, &m.pace, [_]f32{ front, rear }) |x, *pace, goal| {
        const was = x.*;

        x.* = std.math.lerp(was, goal, rate);

        if (@abs(x.* - goal) < 0.002) x.* = goal;

        pace.* = (x.* - was) / @max(dt, 0.001);
    }

    settleOn(v, dt);
}

pub fn follow(v: *Vehicle, dt: f32) void {
    if (!enabled(v)) {
        v.marine = .{};

        return;
    }

    const land = battle.current().?;

    inflate(v, land, surface(land, v.pos.x, v.pos.z), terrain.height(v.pos.x, v.pos.z), dt);
    settleOn(v, dt);
}

fn settleOn(v: *Vehicle, dt: f32) void {
    const m = &v.marine;
    m.progress = (m.front + m.rear) * 0.5;
    m.contact = 0;
    m.support = 0;
    m.impact = @max(0, m.impact - dt * 42);

    const land = battle.current().?;
    const level = surface(land, v.pos.x, v.pos.z);

    m.level = level;

    defer label(m);

    if (v.pos.y > level) return;

    for (0..4) |i| {
        const w = v.wheelAt(if (v.twoWheeled()) i / 2 else i);

        if (levelAt(w.x, w.z) != null) m.contact |= @as(u4, 1) << @intCast(i);
    }

    if (levelAt(v.pos.x, v.pos.z) != null) m.support = smooth(0.15, 0.7, (level - v.pos.y) / draftOf(v.kind)) * smooth(0, 0.25, level - terrain.height(v.pos.x, v.pos.z));
}

const TestMap = struct {
    old: terrain.Map,
    clock: f32,

    fn use(map: terrain.Map) TestMap {
        const saved = TestMap{ .old = terrain.current, .clock = vehicle.marine_time };
        vehicle.marine_time = 0;
        terrain.current = map;
        terrain.configure();
        return saved;
    }

    fn restore(t: TestMap) void {
        terrain.current = t.old;
        terrain.configure();
        vehicle.marine_time = t.clock;
    }
};

const tick: f32 = 1.0 / 60.0;
const east = std.math.pi / 2.0;
const test_car: u8 = 21;
const test_bike: u8 = 11;

fn advance(v: *Vehicle, input: vehicle.Input, seconds: f32) void {
    vehicle.step(v, input, &.{}, seconds);
    vehicle.marine_time += seconds;
}

test "amphibious cars and bikes cross the shore both ways without losing speed or jolting" {
    for ([_]u8{ test_car, 0, test_bike }) |kind| {
        const saved = TestMap.use(.battle_island);
        defer saved.restore();
        var v = vehicle.spawn(kind, math.vec(781, 0, -340), east);
        v.occupied = true;
        vehicle.settle(&v, &.{});
        var wet: ?usize = null;
        var afloat: ?usize = null;
        var back = false;
        for (0..2400) |i| {
            const was = v;
            advance(&v, .{ .throttle = if (i < 330) 1 else -1 }, tick);
            try std.testing.expect(@abs(v.marine.front - was.marine.front) < 0.1 and @abs(v.marine.rear - was.marine.rear) < 0.1);
            try std.testing.expect(v.pos.y > v.marine.level - draftOf(kind) - 0.3 or v.grounded);
            if (i > 30 and i < 330) try std.testing.expect(v.speed > was.speed - 0.35);
            if (i > 30 and (v.marine.support > 0 or was.marine.support > 0)) try std.testing.expect(@abs(v.pos.y - was.pos.y) < 0.03 + @abs(v.speed) * tick * 0.22);
            if (wet == null and v.marine.support > 0) wet = i;
            if (afloat == null and v.marine.support > 0.95 and !v.grounded) afloat = i;
            if (i > 400 and v.pos.x < 790 and v.marine.phase == .road) {
                back = true;
                break;
            }
        }
        try std.testing.expect(afloat.? - wet.? < 40);
        try std.testing.expect(back and v.grounded and v.marine.front == 0 and v.marine.rear == 0);
    }
}

test "amphibious tyres answer on the first tick of a changed depth" {
    var x: f32 = 0;
    var pace: f32 = 0;
    spring(&x, &pace, 1, swell_rate, tick);
    try std.testing.expect(x > 0.02);
    for (0..45) |_| spring(&x, &pace, 1, swell_rate, tick);
    try std.testing.expectEqual(@as(f32, 1), x);
    spring(&x, &pace, 0, swell_rate, tick);
    try std.testing.expect(x < 0.98);
    for (0..60) |_| spring(&x, &pace, 0, swell_rate, tick);
    try std.testing.expectEqual(@as(f32, 0), x);
}

test "amphibious deep landing and level idle on the high crater lake across tick rates" {
    const saved = TestMap.use(.battle_volcano);
    defer saved.restore();
    const level = levelAt(560, 70) orelse return error.MissingLake;
    try std.testing.expectEqual(@as(f32, 58), level);
    for ([_]usize{ 30, 60, 120 }) |hz| {
        const dt = 1.0 / @as(f32, @floatFromInt(hz));
        var v = vehicle.spawn(test_car, math.vec(560, level + 4, 70), 0);
        v.grounded = false;
        v.vy = -18;
        var splash: f32 = 0;
        var motion: f32 = 0;
        var height: f32 = 0;
        vehicle.marine_time = 0;
        for (0..6 * hz) |i| {
            advance(&v, .{}, dt);
            splash = @max(splash, v.marine.impact);
            try std.testing.expect(v.pos.y >= level - draftOf(v.kind) - 0.6);
            if (i >= 3 * hz) {
                if (i == 3 * hz) height = v.pos.y;
                motion = @max(motion, @abs(height - v.pos.y));
                try std.testing.expect(@abs(v.pos.y - level + draftOf(v.kind)) < 0.084);
            }
        }
        try std.testing.expect(splash > 12 and v.marine.phase == .water and motion > 0.01);
    }
}

test "amphibious eligibility includes bikes and excludes race cars and combat" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    const bike = vehicle.spawn(test_bike, .{}, 0);
    try std.testing.expect(enabled(&bike));
    var v = vehicle.spawn(test_car, .{}, 0);
    try std.testing.expect(enabled(&v));
    v.racing = true;
    try std.testing.expect(!enabled(&v));
    v.racing = false;
    terrain.current = .islands;
    terrain.configure();
    try std.testing.expect(!enabled(&v));
}

test "amphibious fleet steers, floats at idle with every tyre under water and stops at solid walls" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    for (vehicle.specs, 0..) |_, kind| {
        var v = vehicle.spawn(@intCast(kind), math.vec(1330, 0, -340), east);
        v.occupied = true;
        v.grounded = false;
        for (0..120) |_| advance(&v, .{}, tick);
        try std.testing.expect(v.marine.phase == .water and v.marine.support > 0.9);
        for (vehicle.axles[kind]) |axle| {
            const top = v.pos.y + axle.y * (2 + growth) - droopOf(kind, axle.y);
            try std.testing.expect(top < v.marine.level - 0.01);
        }
        const spin = v.spin;
        for (0..130) |_| advance(&v, .{ .throttle = 1 }, tick);
        try std.testing.expect(v.speed > 17 and v.spin > spin + 1);
        for (0..52) |_| advance(&v, .{ .throttle = 1, .steer = 1 }, tick);
        try std.testing.expect(v.yaw < east - 0.3);
        for (0..90) |_| advance(&v, .{ .throttle = 1 }, tick);
        try std.testing.expect(@abs(v.side) < 0.35);
    }

    var v = vehicle.spawn(test_car, math.vec(1330, 0, -340), east);
    v.grounded = false;
    for (0..120) |_| advance(&v, .{}, tick);
    const wall = [_]@import("map.zig").Piece{.{ .shape = .{ .box = .{ .min = math.vec(1350, -2, -355), .max = math.vec(1352, 6, -325) } } }};
    v.speed = 70;
    for (0..50) |_| vehicle.step(&v, .{ .throttle = 1 }, &wall, tick);
    try std.testing.expect(v.pos.x < 1350 and v.speed < 10);
}

test "amphibious replica tyres survive driver takeover without snapping back to road" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    var v = vehicle.spawn(test_car, math.vec(1330, -draftOf(test_car), -340), east);
    v.grounded = false;
    for (0..60) |_| vehicle.mimicMarine(&v, 1, 1, tick);
    try std.testing.expect(v.marine.phase == .water and v.marine.contact == 15);
    advance(&v, .{ .throttle = 1 }, tick);
    try std.testing.expect(v.marine.front > 0.95 and v.marine.rear > 0.95);
}
