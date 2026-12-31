// Battle cars use the same throttle, steering, momentum, collisions and nitro as
// land vehicles. This module supplies the water contact patch and suspension.
const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const battle = @import("maps/battle_maps.zig");
const ship = @import("ship.zig");
const vehicle = @import("vehicle.zig");
const Vec3 = math.Vec3;
const Vehicle = vehicle.Vehicle;
const smooth = terrain.smooth;

// Folded tread tops are 28 mm above the chassis datum. Leave a narrow
// shoulder visible above the mean surface, even when planing.
pub const idle_height: f32 = -0.028;
const plane_rise: f32 = 0.021;
const nitro_rise: f32 = 0.004;

pub const Phase = enum(u2) { road, entering_water, water, exiting_water };

pub const State = struct {
    phase: Phase = .road,
    contact: u4 = 0,
    astern: bool = false,
    level: f32 = 0,
    crest_wait: f32 = 0,
    progress: f32 = 0,
    front: f32 = 0,
    rear: f32 = 0,
    hull: f32 = 0,
    support: f32 = 0,
    impact: f32 = 0,
    // Separate clocks let the loaded axle stay upright on diagonal entries.
    travel: [2]f32 = .{ 0, 0 },

    pub fn blend(s: *State, before: State, t: f32) void {
        s.progress = std.math.lerp(before.progress, s.progress, t);
        s.front = std.math.lerp(before.front, s.front, t);
        s.rear = std.math.lerp(before.rear, s.rear, t);
        s.hull = std.math.lerp(before.hull, s.hull, t);
        s.support = std.math.lerp(before.support, s.support, t);
    }
};

pub fn enabled(v: *const Vehicle) bool {
    return !v.racing and !v.twoWheeled() and battle.current() != null;
}

// Keep a single continuous wheel angle on local and replicated cars. The
// folded rims turn at a lower rate so their spokes stay readable at speed.
pub fn spinStep(v: *const Vehicle, road_step: f32, dt: f32) f32 {
    const fold = (v.marine.front + v.marine.rear) * 0.5;
    if (fold <= 0) return road_step;
    const drive: f32 = if (v.boosting) 0.42 else 0.35;
    const rate = drive * v.speed / (1 + 0.03 * @abs(v.speed));
    return std.math.lerp(road_step, rate * dt, smooth(0, 0.78, fold));
}

fn ease(t: f32) f32 {
    const x = math.clamp01(t);
    return x * x * x * (x * (6 * x - 15) + 10);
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

const Probe = struct {
    depth: f32,
    wave: f32,
    gap: f32,
    pressure: f32,
    wet: bool,
};

// Actual gameplay water mask, including dry piers. Wave displacement shares the
// ship clock, attenuated to a short hull and the mostly flat rendered surface.
fn probe(land: *const battle.Map, at: Vec3, level: f32, reach: f32, fall: f32) Probe {
    const bed = land.height(at.x, at.z);
    const gap = at.y - bed;
    if (bed >= level or surface(land, at.x, at.z) != level)
        return .{ .depth = 0, .wave = 0, .gap = gap, .pressure = 0, .wet = false };
    const depth = level - bed;
    const wave = ship.swell(at.x, at.z, vehicle.marine_time) * 0.15 * math.clamp01(depth / 6);
    const immersion = level + wave - at.y - fall;
    return .{
        .depth = depth,
        .wave = wave,
        .gap = gap,
        .pressure = smooth(0.09, 0.46, depth) * smooth(-0.105, 0.02, immersion + reach),
        .wet = immersion + reach >= -0.018,
    };
}

fn approachingLand(v: *const Vehicle, level: f32) bool {
    const velocity = v.forward().scale(v.speed).add(v.right().scale(v.side));
    if (velocity.dot(velocity) < 0.25) return false;
    // Recheck the whole run-up, including narrow beaches crossed at boost speed.
    for ([_]f32{ 0.16, 0.35, 0.55 }) |t| {
        const p = v.pos.add(velocity.scale(t));
        if (terrain.height(p.x, p.z) > level - 0.24) return true;
    }
    return false;
}

pub const Ride = struct {
    afloat: bool = false,
    pitch: f32 = 0,
    roll: f32 = 0,
    clearance: f32 = -1e9,
};

fn driveClock(clock: *f32, opening: bool, dt: f32) void {
    clock.* = if (opening) @min(1, clock.* + dt / 0.9) else @max(0, clock.* - dt / 0.53);
}

// Called once after the usual swept horizontal collision step. A failed or
// reversed entry only changes the direction of each actuator's clock.
pub fn update(v: *Vehicle, stand: f32, dt: f32) Ride {
    if (!enabled(v)) return .{};
    const land = battle.current().?;
    const level = surface(land, v.pos.x, v.pos.z);
    const m = &v.marine;
    const fall = @min(0, v.vy * dt);
    if (m.phase == .road and (v.pos.y + fall > level + 1.5 or stand > level + 1.5)) {
        m.* = .{};
        return .{};
    }
    m.level = level;
    m.crest_wait = @max(0, m.crest_wait - dt);
    const axles = vehicle.axles[v.kind];
    const f = v.forward();
    const right = v.right();
    const pitch = @sin(v.ground_pitch);
    const roll = @sin(v.ground_roll);
    var wheels: [4]Probe = undefined;
    const last = m.contact;
    m.contact = 0;
    var load: f32 = 0;
    var displacement: f32 = 0;
    var ride: Ride = .{};
    const folds = [_]f32{ m.front, m.rear };
    for (&wheels, 0..) |*p, i| {
        const a = axles[i / 2];
        const x = if (i % 2 == 0) -@abs(a.x) else @abs(a.x);
        const at = v.pos.add(f.scale(a.z)).add(right.scale(x)).add(.{ .y = pitch * a.z - roll * x });
        p.* = probe(land, at, level, folds[i / 2] * 0.27, fall);
        if (p.wet) m.contact |= @as(u4, 1) << @intCast(i);
        load += p.pressure;
        displacement += p.wave;
    }
    const bow = v.spec().length * 0.4;
    var keel: [3]Probe = undefined;
    var depth: f32 = std.math.inf(f32);
    for (&keel, [_]f32{ bow, 0, -bow }) |*p, z| {
        const at = v.pos.add(f.scale(z)).add(.{ .y = pitch * z });
        p.* = probe(land, at, level, m.hull * 0.36, fall);
        depth = @min(depth, p.depth);
        load += p.pressure;
        displacement += p.wave;
    }

    const launching = !v.grounded and v.vy > 1.5 and m.hull > 0.9 and (m.crest_wait > 2.6 or v.pos.y > level + 0.05);
    const in_range = !launching and v.pos.y + fall <= level + 0.41 and stand < level + 0.08;
    if (!in_range) m.contact = 0;
    const arriving = in_range and (m.contact != 0 or keel[1].wet or m.phase != .road);
    const flying = !v.grounded and !in_range and stand < v.pos.y - 0.45;
    if (m.phase == .road and !arriving) {
        m.support = 0;
        m.impact = @max(0, m.impact - dt * 42);
        return .{};
    }

    const retreat = approachingLand(v, level);
    const deep = depth >= (if (m.progress > 0) @as(f32, 0.25) else 0.42);
    const deploy = !retreat and ((arriving and deep) or (flying and m.progress > 0));
    driveClock(&m.progress, deploy, dt);
    m.hull = ease((m.progress - 0.085) / 0.72);
    if (m.phase == .road) m.astern = v.speed < -0.5;
    var opening = deploy;
    for (&m.travel, 0..) |*clock, i| {
        const a = wheels[2 * i];
        const b = wheels[2 * i + 1];
        const ready = @min(a.depth, b.depth) >= (if (clock.* > 0) @as(f32, 0.27) else 0.43);
        const extend = !retreat and ((arriving and ready and (@min(a.gap, b.gap) > 0.14 or clock.* > 0)) or (flying and clock.* > 0));
        opening = opening or extend;
        driveClock(clock, extend, dt);
    }
    const leading: f32 = if (m.astern) 0.17 else 0.09;
    const trailing: f32 = if (m.astern) 0.09 else 0.17;
    m.front = ease((m.travel[0] - leading) / 0.71);
    m.rear = ease((m.travel[1] - trailing) / 0.71);
    m.phase = if (m.progress == 0 and m.travel[0] == 0 and m.travel[1] == 0)
        .road
    else if (m.progress == 1 and m.front == 1 and m.rear == 1)
        .water
    else if (opening)
        .entering_water
    else
        .exiting_water;
    m.impact = @max(0, m.impact - dt * 42);
    if ((m.contact & ~last) != 0 and in_range and (m.support < 0.7 or (last == 0 and v.vy < -1.2))) {
        const hit = @max(0, -if (v.grounded) v.climb else v.vy);
        m.impact = @max(m.impact, @min(30, hit + @abs(v.speed) * 0.085));
        if (last == 0) {
            v.rush.front_v -= @min(1.2, m.impact * 0.1);
            v.rush.rear_v -= @min(0.8, m.impact * 0.06);
        }
    }
    // Taller buggy tyres reach the 41 cm limit earlier in the fold.
    const sweep: f32 = if (@import("longtravel.zig").is(v.kind)) 1.22 else 1.08;
    for ([_]f32{ m.front, m.rear }, 0..) |fold, i| {
        if (fold == 0) continue;
        const drop = @min(0.41, 0.41 * fold + sweep * fold * (1 - fold));
        ride.clearance = @max(ride.clearance, v.pos.y + drop - @min(wheels[i * 2].gap, wheels[i * 2 + 1].gap));
    }
    if (m.hull > 0) {
        for (keel) |p| ride.clearance = @max(ride.clearance, v.pos.y + m.hull * 0.36 - p.gap);
    }

    // Buoyancy starts before the folding finishes. A crossing at speed must not
    // dive to the sea floor during the first few tenths of a second.
    const support = if (in_range) smooth(0.13, 0.76, load / 7) else 0;
    m.support = support;
    if (support <= 0) return ride;
    const plane = smooth(3, 37, @abs(v.speed));
    const boost: f32 = if (v.boosting) nitro_rise * plane else 0;
    const deployed = idle_height + plane_rise * plane + boost;
    // The rendered sea is flat. Keep the wave gradient for launching but
    // limit common-mode heave so a crest doesn't expose the whole axle.
    const rest = level + displacement / 7 * (1 - 0.66 * m.hull) + std.math.lerp(@as(f32, -0.115), deployed, m.hull);
    if (stand >= rest or keel[1].depth < 0.1) return ride;

    const swell_pitch = (keel[0].wave - keel[2].wave) / (2 * bow);
    // On a fast, steep up-swell, water can push the keel up but cannot
    // pull it down. Use the underlying wave slope before ride smoothing.
    const rise = v.speed * swell_pitch / 0.15;
    if (m.phase == .water and m.crest_wait == 0 and v.boosting and v.speed > 52 and
        depth > 5 and rise > 2.6 and keel[1].wave > 0.005 and v.pos.y > level + deployed - 0.105)
    {
        // Preserve the jump apex from the lower planing position (v² + 2gh).
        const launch_speed = rise * 1.75;
        v.vy = @min(6.8, @sqrt(launch_speed * launch_speed + 2 * 22 * (0.12 - deployed)));
        m.crest_wait = 2.8;
        m.support = 0;
        m.contact = 0;
        return ride;
    }

    const vy = if (v.grounded) v.climb else v.vy;
    // Critically damped heave with gravity on unsupported sections. Implicit
    // damping absorbs large downward impulses without launching off the surface.
    const compression = rest - v.pos.y;
    const accel = 145 * support * compression - 22 * (1 - support);
    v.vy = (vy + accel * dt) / (1 + dt * 20 * support);
    v.vy = @max(v.vy, -5 - 40 * (1 - support));
    const next = v.pos.y + v.vy * dt;
    if (next <= stand) return ride;
    v.pos.y = @max(next, ride.clearance);
    v.grounded = false;
    v.aloft = 0;
    v.raised = 0;
    v.climb = 0;
    v.droop = 0;
    v.load = 1;
    ride.afloat = true;
    const swell_roll = (wheels[0].wave + wheels[2].wave - wheels[1].wave - wheels[3].wave) / (4 * @abs(axles[0].x));
    const bank = std.math.clamp(v.yaw_rate * v.speed * 0.0028, -0.077, 0.077);
    ride.pitch = swell_pitch + std.math.sign(v.speed) * (0.014 * plane + 0.5 * boost) - @min(0.065, m.impact * 0.004);
    ride.roll = swell_roll + bank;
    return ride;
}

// Replicas receive the two independent, quantized axle angles. Interpolate
// these rather than running a second controller on snapshot positions.
pub fn mimic(v: *Vehicle, front: f32, rear: f32, dt: f32) void {
    const m = &v.marine;
    if (!enabled(v)) {
        m.* = .{};
        return;
    }
    // Preserve deployment if ownership changes between snapshots. The two
    // transmitted values are eased angles, so recover the actuator clocks.
    const old = m.front + m.rear;
    const rate = 1 - @exp(-23 * dt);
    m.front = std.math.lerp(m.front, front, rate);
    m.rear = std.math.lerp(m.rear, rear, rate);
    if (@abs(m.front - front) < 0.002) m.front = front;
    if (@abs(m.rear - rear) < 0.002) m.rear = rear;
    if (old == 0) m.astern = rear > front;
    for (&m.travel, [_]f32{ m.front, m.rear }, 0..) |*clock, fold, i| {
        if (fold == 0 or fold == 1) {
            clock.* = fold;
            continue;
        }
        var low: f32 = 0;
        var high: f32 = 1;
        for (0..8) |_| {
            const middle = (low + high) * 0.5;
            if (ease(middle) < fold) low = middle else high = middle;
        }
        const lag: f32 = if ((i == 1) == m.astern) 0.09 else 0.17;
        clock.* = lag + (low + high) * 0.355;
    }
    m.progress = (m.travel[0] + m.travel[1]) * 0.5;
    m.hull = ease((m.progress - 0.085) / 0.72);
    m.phase = if (m.progress == 0) .road else if (m.progress == 1) .water else if (old > m.front + m.rear) .exiting_water else .entering_water;
    m.contact = 0;
    m.support = 0;
    m.impact = @max(0, m.impact - dt * 42);
    const land = battle.current().?;
    const level = surface(land, v.pos.x, v.pos.z);
    m.level = level;
    if (v.pos.y > level + 0.5) return;
    for (0..4) |i| {
        const w = v.wheelAt(i);
        const fold = if (i < 2) m.front else m.rear;
        if (v.pos.y < level + 0.05 + 0.28 * fold and levelAt(w.x, w.z) != null)
            m.contact |= @as(u4, 1) << @intCast(i);
    }
    if (levelAt(v.pos.x, v.pos.z) != null) {
        m.support = smooth(0.09, 0.46, level - terrain.height(v.pos.x, v.pos.z)) * smooth(-0.42, -0.2, level - v.pos.y);
    }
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

fn advance(v: *Vehicle, input: vehicle.Input, seconds: f32) void {
    vehicle.step(v, input, &.{}, seconds);
    vehicle.marine_time += seconds;
}

test "amphibious entry across both shorelines retains momentum, launches from a swell, lands and drives back" {
    for ([_]terrain.Map{ .battle_island, .battle_volcano }) |map| {
        const saved = TestMap.use(map);
        defer saved.restore();
        const island = map == .battle_island;
        const start = if (island) math.vec(781, 0, -340) else math.vec(477, 0, -900);
        var v = vehicle.spawn(27, start, east);
        v.occupied = true;
        vehicle.settle(&v, &.{});
        var first: ?usize = null;
        var lifted = false;
        var landing = false;
        var jumps: u8 = 0;
        var exiting = false;
        var returned = false;
        var stagger = false;
        for (0..3300) |i| {
            const prev = v.marine;
            advance(&v, .{ .throttle = if (i < 400) 1 else -1, .boost = i > 210 and i < 390 }, tick);
            try std.testing.expect(v.pos.y > -0.55);
            try std.testing.expect(@abs(v.marine.front - prev.front) < 0.10);
            try std.testing.expect(@abs(v.marine.rear - prev.rear) < 0.10);
            if (v.marine.phase == .entering_water) {
                if (first == null) first = i;
                stagger = stagger or v.marine.front > v.marine.rear + 0.1;
                if (i < 300) try std.testing.expect(v.speed > 29);
            }
            if (v.marine.phase == .water) {
                if (!lifted and first != null) {
                    try std.testing.expect(i - first.? >= 42 and i - first.? <= 70);
                    first = null;
                }
                if (v.marine.support == 0 and prev.support > 0) jumps += 1;
                if (v.pos.y > 0.5) {
                    try std.testing.expect(v.marine.support == 0 and v.marine.contact == 0);
                    try std.testing.expect(v.marine.front == 1 and v.marine.rear == 1 and v.marine.hull == 1);
                    lifted = true;
                }
                if (lifted and v.marine.support > 0.8) landing = true;
            }
            if (i == 389) try std.testing.expect(v.nitro < 0.1 and v.speed > 65);
            if (i > 400 and v.marine.phase == .exiting_water) exiting = true;
            if (exiting and v.pos.x < start.x + 30) {
                try std.testing.expect(v.grounded and v.marine.phase == .road);
                try std.testing.expect(v.marine.hull == 0 and v.marine.front == 0 and v.marine.rear == 0);
                returned = true;
                break;
            }
        }
        try std.testing.expect(stagger and lifted and landing and exiting and returned);
        try std.testing.expectEqual(@as(u8, 1), jumps);
    }
}

test "amphibious interrupted diagonal entry, reverse first and exact stow" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    for ([_]bool{ false, true }) |reverse| {
        var v = vehicle.spawn(27, math.vec(826, 0, -340), if (reverse) -east + 0.22 else east + 0.22);
        vehicle.settle(&v, &.{});
        v.occupied = true;
        var reversing = false;
        var leading = false;
        for (0..540) |_| {
            const old = v.marine;
            const sign: f32 = if (reverse != reversing) -1 else 1;
            advance(&v, .{ .throttle = sign }, tick);
            try std.testing.expect(@abs(old.front - v.marine.front) < 0.1 and @abs(old.rear - v.marine.rear) < 0.1);
            if (!reversing) {
                leading = leading or (if (reverse) v.marine.rear > v.marine.front + 0.05 else v.marine.front > v.marine.rear + 0.05);
                if (@max(v.marine.front, v.marine.rear) > 0.25) reversing = true;
            } else if (v.pos.x < 826) break;
        }
        try std.testing.expect(leading and reversing and v.pos.x < 826);
        try std.testing.expect(v.marine.phase == .road and v.grounded);
    }
}

test "amphibious deep landing and level idle on the high crater lake across tick rates" {
    const saved = TestMap.use(.battle_volcano);
    defer saved.restore();
    const level = levelAt(560, 70) orelse return error.MissingLake;
    try std.testing.expectEqual(@as(f32, 58), level);
    for ([_]usize{ 30, 60, 120 }) |hz| {
        const dt = 1.0 / @as(f32, @floatFromInt(hz));
        var v = vehicle.spawn(27, math.vec(560, level + 4, 70), 0);
        v.grounded = false;
        v.vy = -18;
        var splash: f32 = 0;
        var height: f32 = 0;
        var motion: f32 = 0;
        vehicle.marine_time = 0;
        for (0..6 * hz) |i| {
            advance(&v, .{}, dt);
            splash = @max(splash, v.marine.impact);
            try std.testing.expect(v.pos.y >= level - 0.48);
            if (i >= 3 * hz) {
                if (i == 3 * hz) height = v.pos.y;
                motion = @max(motion, @abs(height - v.pos.y));
                try std.testing.expect(@abs(v.pos.y - level - idle_height) < 0.084);
            }
        }
        try std.testing.expect(splash > 12 and v.marine.phase == .water and motion > 0.01);
    }
}

test "amphibious eligibility excludes bikes, race cars and combat" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    const bike = vehicle.spawn(11, .{}, 0);
    try std.testing.expect(!enabled(&bike));
    var v = vehicle.spawn(27, .{}, 0);
    try std.testing.expect(enabled(&v));
    v.racing = true;
    try std.testing.expect(!enabled(&v));
    v.racing = false;
    terrain.current = .islands;
    terrain.configure();
    try std.testing.expect(!enabled(&v));
}

test "amphibious fleet steers, drifts, floats at idle and stops at solid walls" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    for (vehicle.specs, 0..) |spec, kind| {
        if (spec.class != .car) continue;
        var v = vehicle.spawn(@intCast(kind), math.vec(1330, 0, -340), east);
        v.occupied = true;
        v.grounded = false;
        for (0..120) |_| advance(&v, .{}, tick);
        try std.testing.expect(v.marine.phase == .water and v.marine.support > 0.9);
        const spin = v.spin;
        for (0..130) |_| advance(&v, .{ .throttle = 1 }, tick);
        try std.testing.expect(v.speed > 17 and v.spin > spin + 1);
        for (0..52) |_| advance(&v, .{ .throttle = 1, .steer = 1 }, tick);
        try std.testing.expect(v.yaw < east - 0.42 and @abs(v.side) > 1);
        try std.testing.expect(v.roll > 0.025 and v.roll < 0.19);
        for (0..90) |_| advance(&v, .{ .throttle = 1 }, tick);
        try std.testing.expect(@abs(v.side) < 0.35);
    }

    var v = vehicle.spawn(27, math.vec(1330, 0, -340), east);
    v.grounded = false;
    for (0..120) |_| advance(&v, .{}, tick);
    const wall = [_]@import("map.zig").Piece{.{ .shape = .{ .box = .{ .min = math.vec(1350, -2, -355), .max = math.vec(1352, 6, -325) } } }};
    v.speed = 70;
    for (0..50) |_| vehicle.step(&v, .{ .throttle = 1 }, &wall, tick);
    try std.testing.expect(v.pos.x < 1350 and v.speed < 10);
}

test "amphibious wheel spin follows signed speed and blends back into road rotation" {
    var v = vehicle.spawn(27, .{}, 0);
    v.speed = 32;
    const road = v.speed * tick / v.spec().wheel;
    try std.testing.expectEqual(road, spinStep(&v, road, tick));
    v.marine.front = 1;
    const halfway = spinStep(&v, road, tick);
    v.marine.rear = 1;
    const cruise = spinStep(&v, road, tick);
    try std.testing.expect(road > halfway and halfway > cruise and cruise > 0);
    try std.testing.expectApproxEqAbs(cruise, 2 * spinStep(&v, road / 2, tick / 2), 0.00001);
    v.boosting = true;
    try std.testing.expect(spinStep(&v, road, tick) > cruise);
    v.boosting = false;
    v.speed = 5;
    try std.testing.expect(spinStep(&v, road, tick) < cruise);
    v.speed = 0;
    try std.testing.expectEqual(@as(f32, 0), spinStep(&v, 0, tick));
    v.speed = -32;
    try std.testing.expectApproxEqAbs(-cruise, spinStep(&v, -road, tick), 0.00001);
    v.marine = .{};
    try std.testing.expectEqual(-road, spinStep(&v, -road, tick));
}

test "amphibious replica angles survive driver takeover without snapping back to road" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    var v = vehicle.spawn(27, math.vec(1330, 0.14, -340), east);
    v.grounded = false;
    for (0..30) |_| vehicle.mimicMarine(&v, 1, 1, tick);
    try std.testing.expect(v.marine.phase == .water and v.marine.contact == 15);
    advance(&v, .{ .throttle = 1 }, tick);
    try std.testing.expect(v.marine.front == 1 and v.marine.rear == 1 and v.marine.hull == 1);
    for (0..30) |_| vehicle.mimicMarine(&v, 0.5, 0.3, tick);
    advance(&v, .{}, tick);
    try std.testing.expect(@abs(v.marine.front - 0.5) < 0.06 and @abs(v.marine.rear - 0.3) < 0.06);
}

test "amphibious Veloce shows only a narrow tyre shoulder when planing" {
    const saved = TestMap.use(.battle_island);
    defer saved.restore();
    var v = vehicle.spawn(27, math.vec(1330, 0, -340), east);
    v.grounded = false;
    for (0..150) |_| advance(&v, .{}, tick);
    const at_rest = v.pos.y;
    try std.testing.expect(@abs(at_rest - idle_height) < 0.03);
    // Force straight, sustained planing below the crest launch speed.
    for (0..120) |i| {
        v.speed = 43;
        advance(&v, .{ .throttle = 1, .boost = i >= 60 }, tick);
        if (i < 30) continue;
        try std.testing.expect(v.marine.phase == .water and v.marine.contact == 15);
        for (vehicle.axles[v.kind]) |axle| {
            const y = v.pos.y + @sin(v.pitch) * axle.z;
            const exposed = y + 0.028;
            try std.testing.expect(exposed < 0.075 and exposed > -0.065);
        }
    }
}
