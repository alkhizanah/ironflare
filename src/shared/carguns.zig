const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");
const vehicle = @import("vehicle.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const reach: f32 = 700;
pub const lock_near: f32 = 14;
pub const lock_foot: f32 = 260;
pub const lock_time: f32 = 1.1;
pub const lock_cone: f32 = 0.2;
pub const damage: f32 = 380;
pub const pair_count: u8 = 2;
pub const paired_damage: f32 = damage / @as(f32, @floatFromInt(pair_count));
pub const missile_span: f32 = 0.96;
pub const gun_reach: f32 = 260;
pub const gun_damage: f32 = 11;
pub const light_damage: f32 = 8;
pub const gun_gap: f32 = 0.09;
pub const gun_spread: f32 = 0.011;
pub const gap: f32 = 2;
pub const make: guided.Make = .{ .top = 185, .push = 190, .turn = 1.5, .fuel = 5, .view = 1.3, .reach = 2.5 };

// A single ground lock is one charge and one wire event. Fan the two
// sides apart immediately, then let each seeker converge independently.
pub const ground_count = 4;
pub const ground_event: f32 = ground_count;

pub fn groundBurst(origin: Vec3, velocity: Vec3, owner: u8, target: guided.Target) [ground_count]guided.Missile {
    const axis = velocity.normalize();
    const side = if (@abs(axis.y) < 0.99) math.up.cross(axis).normalize() else vec(1, 0, 0);
    const up = axis.cross(side);
    var shots: [ground_count]guided.Missile = undefined;
    for (&shots, 0..) |*shot, i| {
        const sign: f32 = if (i % 2 == 0) -1 else 1;
        const outer = i >= 2;
        const pos = origin.add(side.scale(sign * (if (outer) @as(f32, 0.69) else 0.48))).add(up.scale(if (outer) 0.21 else 0));
        const dir = axis.add(side.scale(sign * (if (outer) @as(f32, 0.25) else 0.083))).add(up.scale(if (outer) 0.14 else 0.035));
        shot.* = guided.launchMade(.air, air_make, pos, dir.normalize().scale(55), owner, target);
    }
    return shots;
}

pub const air_count: u8 = 3;
pub const air_gap: f32 = 0.16;
pub const air_lock: f32 = 0.45;
pub const air_reach: f32 = 1300;
pub const air_cone: f32 = lock_cone;
pub const air_near: f32 = lock_near;
pub const air_make: guided.Make = .{ .top = 350, .push = 300, .turn = 1.6, .fuel = 6, .view = 1.45, .reach = 4 };
pub const flare_loads: u8 = 3;
pub const flare_rearm: f32 = 14;

pub fn airDamage(total: f32) f32 {
    return total / @as(f32, @floatFromInt(air_count));
}

pub fn railHeight(rounds: u8) f32 {
    return if (rounds > 1) 0.24 else 0.025;
}

pub fn airVelocity(from: Vec3, at: Vec3, n: u8, speed: f32) Vec3 {
    const direct = at.sub(from).normalize();
    const side: f32 = switch (n) {
        1 => -0.15,
        2 => 0.15,
        else => 0,
    };
    return direct.add(direct.cross(math.up).normalize().scale(side)).normalize().scale(speed);
}

pub fn seesJet(from: Vec3, look: Vec3, at: Vec3) ?f32 {
    if (!(look.dot(look) > 1e-6)) return null;
    return sees(from, look, at, air_reach);
}

pub const Volley = struct {
    jet: u8 = 0,
    remaining: u8 = 0,
    wait: f32 = 0,

    pub fn start(v: *Volley, jet: u8) void {
        v.startCount(jet, air_count);
    }

    pub fn startCount(v: *Volley, jet: u8, count: u8) void {
        std.debug.assert(count > 0 and count <= air_count);
        v.* = .{ .jet = jet, .remaining = count - 1, .wait = air_gap };
    }

    pub fn cancel(v: *Volley) void {
        v.* = .{};
    }

    pub fn step(v: *Volley, dt: f32) ?u8 {
        if (v.remaining == 0 or !(dt > 0)) return null;
        v.wait -= dt;
        if (v.wait > 1e-6) return null;
        v.remaining -= 1;
        v.wait = if (v.remaining == 0) 0 else @max(air_gap * 0.75, v.wait + air_gap);
        return v.jet;
    }
};

pub const AirFlare = struct {
    decoy: guided.Flare = .{},
    course: Vec3 = .{},

    pub fn drop(f: *AirFlare, at: Vec3, moving: Vec3) void {
        f.course = moving.normalize();
        f.decoy = guided.dropFlare(at.sub(f.course.scale(6)), moving.scale(0.78));
    }

    pub fn step(f: *AirFlare, dt: f32) void {
        guided.flareStep(&f.decoy, dt);
    }

    pub fn divert(f: AirFlare, m: *guided.Missile, at: Vec3, moving: Vec3) bool {
        if (!f.decoy.active or !m.active or m.fooled or m.kind != .air or m.target != .jet) return false;
        const age = guided.flare_life - f.decoy.life;
        if (age < 0.22 or age > 0.95) return false;
        const to = at.sub(m.pos);
        const range = to.length();
        if (range < 75 or range > 320) return false;
        const speed = moving.length();
        if (speed < 30 or f.course.dot(f.course) < 0.5 or f.course.dot(moving) > speed * @cos(@as(f32, 0.21))) return false;
        if (to.cross(moving).length() < range * speed * 0.23) return false;
        const lure = f.decoy.pos.sub(m.pos);
        if (m.vel.dot(lure) <= 0 or guided.angle(to, lure) > 0.55) return false;
        m.fooled = true;
        m.target = .{ .point = f.decoy.pos };
        return true;
    }
};

const heat_shot: f32 = 0.021;
const heat_loss: f32 = 0.34;
const cool_enough: f32 = 0.3;
const slew: f32 = 11;
const rest: f32 = 0.25;

pub const shell_gap: f32 = 0.4;
pub const shell_speed: f32 = 130;
pub const shell_damage: f32 = 60;
pub const shell_heavy: f32 = 150;
pub const shell_jet: f32 = 320;
pub const shell: guided.Make = .{ .top = shell_speed, .push = 60, .turn = 0, .fuel = 3.4, .view = 0, .reach = 2.5 };

pub const Kind = struct { tubes: u8, gun: f32, reload: f32, low: f32, high: f32, side: f32 };

pub const car: Kind = .{ .tubes = 2, .gun = gun_damage, .reload = 5, .low = -0.09, .high = 1.2, .side = std.math.pi };
pub const bike: Kind = .{ .tubes = 1, .gun = light_damage, .reload = 6, .low = -0.1, .high = 1.2, .side = 2.4 };

pub fn kindOf(index: usize) Kind {
    return if (vehicle.specs[index].class == .bike) bike else car;
}

pub const Rack = struct {
    rounds: u8 = 2,
    salvo: bool = false,
    right_barrel: bool = false,
    shell_wait: f32 = 0,
    reload: f32 = 0,
    wait: f32 = 0,
    gun_wait: f32 = 0,
    heat: f32 = 0,
    hot: bool = false,
    turn: f32 = 0,
    lift: f32 = 0,
    aimed: f32 = 0,
    want: Vec3 = .{},
    punch: f32 = 0,
    lock: guided.Lock = .{},

    pub fn ready(r: Rack) bool {
        return r.rounds > 0 and r.wait <= 0;
    }

    pub fn missileWait(r: Rack, k: Kind) f32 {
        return @max(r.wait, if (r.rounds == 0) k.reload - r.reload else 0);
    }

    pub fn loaded(r: Rack) bool {
        return r.shell_wait <= 0;
    }

    pub fn canSpray(r: Rack) bool {
        return !r.hot and r.gun_wait <= 0;
    }
};

pub const Trouble = enum { none, empty, waiting };

pub fn full(index: usize) Rack {
    const k = kindOf(index);

    return .{ .rounds = k.tubes };
}

pub fn shellDelay(wait: f32, dt: f32) f32 {
    const left = wait - dt;
    return if (left > 0.000001) left else 0;
}

pub fn clock(r: *Rack, k: Kind, dt: f32) void {
    r.wait = @max(0, r.wait - dt);
    if (r.ready()) r.salvo = false;
    r.gun_wait = @max(0, r.gun_wait - dt);
    r.punch = @max(0, r.punch - dt * 5);
    r.heat = @max(0, r.heat - heat_loss * dt);
    r.aimed = @max(0, r.aimed - dt);

    if (r.hot and r.heat < cool_enough) r.hot = false;

    r.shell_wait = shellDelay(r.shell_wait, dt);

    if (r.rounds >= k.tubes) {
        r.rounds = k.tubes;
        r.reload = 0;

        return;
    }

    r.reload += dt;

    if (r.reload < k.reload) return;

    r.reload = 0;
    r.rounds += 1;
    if (r.ready()) r.salvo = false;
}

pub fn aim(r: *Rack, dir: Vec3) void {
    r.want = dir;
    r.aimed = rest;
}

pub fn swing(r: *Rack, k: Kind, local: Vec3, dt: f32) void {
    const at = if (r.aimed > 0) local else vec(0, 0, 1);
    const flat = @sqrt(at.x * at.x + at.z * at.z);
    const turn = std.math.clamp(std.math.atan2(at.x, at.z), -k.side, k.side);
    const lift = std.math.clamp(std.math.atan2(at.y, flat), k.low, k.high);
    const eased = 1 - @exp(-slew * dt);
    const off = if (k.side < std.math.pi) turn - r.turn else wrap(turn - r.turn);

    r.turn = wrap(r.turn + off * eased);
    r.lift += (lift - r.lift) * eased;
}

pub fn wrap(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}

pub fn trouble(r: Rack) Trouble {
    if (r.rounds == 0) return .empty;

    return if (r.wait > 0) .waiting else .none;
}

pub fn fire(r: *Rack) bool {
    if (!r.ready()) return false;

    r.rounds -= 1;
    r.wait = gap;
    r.punch = 1;

    return true;
}

pub fn shoot(r: *Rack) bool {
    if (!r.loaded()) return false;

    r.right_barrel = !r.right_barrel;
    r.shell_wait = shell_gap;
    r.punch = 1;

    return true;
}

pub fn spray(r: *Rack) bool {
    if (!r.canSpray()) return false;

    r.gun_wait = gun_gap;
    r.heat += heat_shot + heat_loss * gun_gap;

    if (r.heat >= 1) {
        r.heat = 1;
        r.hot = true;
    }

    return true;
}

pub fn sees(from: Vec3, look: Vec3, at: Vec3, far: f32) ?f32 {
    const to = at.sub(from);
    const len = to.length();

    if (len < lock_near or len > far) return null;

    const off = guided.angle(look, to);

    return if (off <= lock_cone) off else null;
}

test "two charges leave with a gap and come back one at a time" {
    var r = full(0);

    try std.testing.expect(fire(&r));
    try std.testing.expect(!fire(&r));
    clock(&r, car, gap);
    try std.testing.expect(fire(&r));
    clock(&r, car, gap);
    try std.testing.expectEqual(Trouble.empty, trouble(r));
    try std.testing.expect(!fire(&r));

    var t: f32 = gap * 2;

    while (t < car.reload + 0.2) : (t += 0.1) clock(&r, car, 0.1);

    try std.testing.expectEqual(@as(u8, 1), r.rounds);

    while (t < car.reload * 2 + 0.4) : (t += 0.1) clock(&r, car, 0.1);

    try std.testing.expectEqual(car.tubes, r.rounds);
    clock(&r, car, 20);
    try std.testing.expectEqual(car.tubes, r.rounds);
}

test "bikes carry one missile charge and cars two" {
    for (vehicle.specs, 0..) |s, i| try std.testing.expectEqual(@as(u8, if (s.class == .bike) 1 else 2), full(i).rounds);
}

test "each vehicle spends one charge and shares damage across its missiles" {
    try std.testing.expectEqual(@as(u8, 2), pair_count);
    try std.testing.expectEqual(damage, paired_damage * @as(f32, @floatFromInt(pair_count)));
    for (vehicle.specs, 0..) |_, i| {
        var rack = full(i);
        var burst: Volley = .{};
        try std.testing.expect(fire(&rack));
        burst.startCount(4, pair_count);
        try std.testing.expect(burst.step(air_gap * 0.5) == null);
        try std.testing.expectEqual(@as(?u8, 4), burst.step(air_gap * 0.5));
        try std.testing.expect(burst.step(air_gap) == null);
        try std.testing.expectEqual(full(i).rounds - 1, rack.rounds);
    }
}

test "a bike never keeps a second missile charge" {
    var r: Rack = .{};

    clock(&r, bike, 1.0 / 60.0);

    try std.testing.expectEqual(@as(u8, 1), r.rounds);
}

test "the roof gun overheats, rests and fires again" {
    var r = full(0);
    var t: f32 = 0;

    while (!r.hot and t < 20) : (t += 1.0 / 60.0) {
        _ = spray(&r);
        clock(&r, car, 1.0 / 60.0);
    }

    try std.testing.expect(r.hot);
    try std.testing.expect(t > 2.5 and t < 6);
    try std.testing.expect(!spray(&r));

    while (r.hot) clock(&r, car, 0.05);

    try std.testing.expect(spray(&r));
}

test "a lock needs a target in the ring, in range, for the whole time" {
    const look = vec(0, 0, 1);

    try std.testing.expect(sees(.{}, look, vec(0, 0, 400), reach) != null);
    try std.testing.expect(sees(.{}, look, vec(0, 0, 800), reach) == null);
    try std.testing.expect(sees(.{}, look, vec(0, 0, 5), reach) == null);
    try std.testing.expect(sees(.{}, look, vec(200, 0, 400), reach) == null);

    var lock: guided.Lock = .{};

    guided.lockStep(&lock, .{ .jet = 1 }, lock_time, lock_time * 0.6);
    try std.testing.expect(!lock.full);
    guided.lockStep(&lock, .{ .jet = 1 }, lock_time, lock_time * 0.6);
    try std.testing.expect(lock.full);
    guided.lockStep(&lock, .{ .jet = 2 }, lock_time, 0.1);
    try std.testing.expect(!lock.full);
}

test "the launcher turns to the target, stays off the roof and rests straight ahead" {
    var r = full(0);

    for (0..120) |_| {
        aim(&r, vec(1, 0, 0));
        swing(&r, car, vec(1, -3, 0), 1.0 / 60.0);
    }

    try std.testing.expectApproxEqAbs(std.math.pi / 2.0, r.turn, 0.02);
    try std.testing.expectApproxEqAbs(car.low, r.lift, 0.02);

    for (0..240) |_| {
        clock(&r, car, 1.0 / 60.0);
        swing(&r, car, vec(1, -3, 0), 1.0 / 60.0);
    }

    try std.testing.expectApproxEqAbs(@as(f32, 0), r.turn, 0.02);
}

test "a car missile reaches a driving car, a ship and a passing jet" {
    const Case = struct { at: Vec3, vel: Vec3, size: f32 };

    for ([_]Case{
        .{ .at = vec(30, 1, 300), .vel = vec(35, 0, 0), .size = 3 },
        .{ .at = vec(-60, 6, 600), .vel = vec(-9, 0, 4), .size = 3 },
        .{ .at = vec(80, 120, 420), .vel = vec(-40, 0, -70), .size = 3 },
    }) |c| {
        const dir = c.at.normalize();
        var m = guided.launchMade(.air, make, vec(0, 1.5, 0), dir.scale(40), 0, .{ .jet = 0 });
        var at = c.at;
        var hit = false;

        for (0..600) |_| {
            const dt = 1.0 / 60.0;

            at = at.add(c.vel.scale(dt));
            guided.step(&m, at, c.vel, dt);

            if (guided.struck(m, at, c.vel, c.size, dt)) {
                hit = true;

                break;
            }

            if (!m.active) break;
        }

        try std.testing.expect(hit);
    }
}

test "a car salvo downs a bike, two down a sports car and three down the heavy buggies" {
    const truck = @import("samtruck.zig");

    try std.testing.expect(damage * 2 < truck.damage and reach < truck.lock_far);

    for (vehicle.specs) |s| {
        const heavy = std.mem.eql(u8, s.name, "Ridgeback") or std.mem.eql(u8, s.name, "Sandviper");
        const shots: f32 = if (s.class == .bike) 1 else if (heavy) 3 else 2;
        try std.testing.expect(s.hp > damage * (shots - 1) and s.hp <= damage * shots);
    }
}

test "car and bike bazookas fire every 0.4 seconds without reloading or consuming missiles" {
    for ([_]Kind{ car, bike }) |k| {
        var r: Rack = .{ .rounds = k.tubes };
        for (0..40) |shot| {
            try std.testing.expectEqual(shot % 2 != 0, r.right_barrel);
            try std.testing.expect(shoot(&r));
            for (0..24) |_| {
                try std.testing.expect(!shoot(&r));
                clock(&r, k, 1.0 / 60.0);
            }
            try std.testing.expect(r.loaded());
            try std.testing.expectEqual(k.tubes, r.rounds);
            try std.testing.expectEqual(@as(f32, 0), r.reload);
        }
    }
}

test "anti-air lock rejects empty aim, nearby, off-axis and distant targets" {
    const look = vec(0, 0, 1);
    try std.testing.expect(seesJet(.{}, .{}, look.scale(500)) == null);
    try std.testing.expect(seesJet(.{}, look, look.scale(air_near - 1)) == null);
    try std.testing.expect(seesJet(.{}, look, vec(200, 0, 500)) == null);
    try std.testing.expect(seesJet(.{}, look, look.scale(air_reach + 1)) == null);
    try std.testing.expect(seesJet(.{}, look, vec(0, 70, 1100)) != null);
    var lock: guided.Lock = .{};
    guided.lockStep(&lock, .{ .jet = 0 }, air_lock, air_lock * 0.75);
    guided.lockStep(&lock, .{ .jet = 2 }, air_lock, air_lock * 0.5);
    try std.testing.expect(!lock.full);
    guided.lockStep(&lock, .{ .jet = 2 }, air_lock, air_lock * 0.5);
    try std.testing.expect(lock.full);
}

test "anti-air volley spends one charge, staggers two follow-ups and respects cancellation" {
    var rack = full(0);
    var volley: Volley = .{};
    try std.testing.expect(fire(&rack));
    volley.start(0);
    try std.testing.expectEqual(@as(u8, 2), volley.remaining);
    var shots: u8 = 1;
    for (1..61) |tick| {
        if (volley.step(1.0 / 60.0)) |jet| {
            try std.testing.expectEqual(@as(u8, 0), jet);
            try std.testing.expectEqual(@as(usize, shots) * 10, tick);
            shots += 1;
        }
    }
    try std.testing.expectEqual(air_count, shots);
    try std.testing.expectEqual(car.tubes - 1, rack.rounds);
    for ([_]f32{ damage, shell_jet, 1100 }) |base| {
        try std.testing.expectApproxEqAbs(base, airDamage(base) * @as(f32, @floatFromInt(shots)), 0.001);
    }
    volley.start(4);
    try std.testing.expectEqual(@as(?u8, 4), volley.step(1));
    try std.testing.expect(volley.step(0.01) == null);
    volley.cancel();
    try std.testing.expect(volley.step(air_gap) == null);
}

const Defense = struct { flare: bool = true, side: f32 = 1, range: f32 = 400 };
const Result = struct { hits: u8 = 0, diverted: u8 = 0 };
const Pilot = struct { top: f32, agility: f32, throttle: f32 = 1, bearing: f32 = 0 };

fn shipVolley(p: Pilot, defense: Defense, dt: f32) Result {
    var result: Result = .{};
    var missiles: [air_count]guided.Missile = @splat(.{});
    var volley: Volley = .{};
    var flare: AirFlare = .{};
    var defending = false;
    var turn: f32 = 0;
    var held: f32 = 0;
    var strain: f32 = 0;
    const cruise = p.top * (0.25 + 0.75 * p.throttle);
    var speed = cruise;
    var yaw: f32 = std.math.pi - p.bearing;
    var at = vec(0, 120, 340);
    var moving = math.flatDir(yaw).scale(speed);
    const deck = vec(0, 8, -340);
    var elapsed: f32 = 0;
    while (elapsed < 8) : (elapsed += dt) {
        if (elapsed == 0 or volley.step(dt) != null) {
            if (elapsed == 0) volley.start(0);
            const index = air_count - 1 - volley.remaining;
            missiles[index] = guided.launchMade(.air, air_make, deck, airVelocity(deck, at, index, 55), 0, .{ .jet = 0 });
        }
        if (!defending and missiles[0].pos.distance(at) <= defense.range) {
            defending = true;
            if (defense.flare) flare.drop(at, moving);
        }
        speed += @import("jetaid.zig").gain(speed, cruise, p.top, strain, 0, false, p.throttle) * dt;
        const most = 0.62 * (0.35 + 0.65 * p.agility) * std.math.clamp(1.28 - 0.28 * speed / p.top, 0.8, 1.2);
        const input = @import("jetflight.zig").keyAxis(&held, if (defending) defense.side else 0, dt);
        turn += (input * most - turn) * (1 - @exp(-13 * dt));
        strain = @min(1, @abs(turn / most));
        yaw -= turn * dt;
        moving = math.flatDir(yaw).scale(speed);
        at = at.add(moving.scale(dt));
        flare.step(dt);
        for (&missiles) |*m| {
            if (!m.active) continue;
            if (flare.divert(m, at, moving)) result.diverted += 1;
            const point = if (m.fooled) m.target.point else at;
            const vel = if (m.fooled) Vec3{} else moving;
            guided.step(m, point, vel, dt);
            if (guided.struck(m.*, at, moving, 3, dt)) {
                result.hits += 1;
                m.active = false;
            } else if (m.fooled and guided.struck(m.*, point, vel, 3, dt)) m.active = false;
        }
        if (volley.remaining == 0 and !missiles[0].active and !missiles[1].active and !missiles[2].active) break;
    }
    return result;
}

test "anti-air ship salvo needs a timed flare and a hard crossing turn to escape" {
    for ([_]Pilot{
        .{ .top = 140, .agility = 0.7 },
        .{ .top = 192, .agility = 1.4 },
    }) |base| {
        for ([_]f32{ 0, 0.7, 1.57 }) |bearing| {
            for ([_]f32{ 1.0, 1.0 / 3.0 }) |throttle| {
                var p = base;
                p.bearing = bearing;
                p.throttle = throttle;
                for ([_]f32{ 1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0 }) |dt| {
                    const straight = shipVolley(p, .{ .flare = false, .side = 0 }, dt);
                    const flare_only = shipVolley(p, .{ .side = 0 }, dt);
                    const turn_only = shipVolley(p, .{ .flare = false }, dt);
                    const late = shipVolley(p, .{ .range = 105 }, dt);
                    const escape = shipVolley(p, .{}, dt);
                    const early = shipVolley(p, .{ .range = 650 }, dt);
                    const mild = shipVolley(p, .{ .side = 0.25 }, dt);
                    try std.testing.expectEqual(air_count, straight.hits);
                    try std.testing.expectEqual(air_count, flare_only.hits);
                    try std.testing.expectEqual(air_count, turn_only.hits);
                    try std.testing.expectEqual(air_count, mild.hits);
                    try std.testing.expect(late.hits > 0 and early.hits > 0);
                    try std.testing.expectEqual(air_count, escape.diverted);
                    try std.testing.expectEqual(@as(u8, 0), escape.hits);
                }
            }
        }
    }
}

test "ground missile reload separates bursts and leaves the bazooka independent" {
    var rack = full(0);
    try std.testing.expect(fire(&rack));
    var volley: Volley = .{};
    volley.start(1);
    for (0..2) |_| {
        clock(&rack, car, air_gap);
        try std.testing.expectEqual(@as(?u8, 1), volley.step(air_gap));
        try std.testing.expect(!fire(&rack));
    }
    try std.testing.expect(rack.missileWait(car) >= 1.5);
    try std.testing.expect(shoot(&rack));
    clock(&rack, car, shell_gap);
    try std.testing.expect(shoot(&rack));
    try std.testing.expect(!fire(&rack));
    clock(&rack, car, rack.wait);
    try std.testing.expect(fire(&rack));
    try std.testing.expectApproxEqAbs(car.reload - gap, rack.missileWait(car), 0.001);
    clock(&rack, car, gap);
    try std.testing.expect(!fire(&rack));
    clock(&rack, car, rack.missileWait(car));
    try std.testing.expect(fire(&rack));

    var one = Rack{ .rounds = 1 };
    try std.testing.expect(fire(&one));
    try std.testing.expectEqual(bike.reload, one.missileWait(bike));
    clock(&one, bike, bike.reload - 0.1);
    try std.testing.expect(!fire(&one));
    clock(&one, bike, 0.11);
    try std.testing.expect(fire(&one));
}
