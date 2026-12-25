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
pub const gun_reach: f32 = 260;
pub const gun_damage: f32 = 11;
pub const light_damage: f32 = 8;
pub const gun_gap: f32 = 0.09;
pub const gun_spread: f32 = 0.011;
pub const gap: f32 = 0.45;
pub const make: guided.Make = .{ .top = 185, .push = 190, .turn = 1.5, .fuel = 5, .view = 1.3, .reach = 2.5 };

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

pub const Kind = struct { tubes: u8, shells: u8, shell_time: f32, gun: f32, reload: f32, low: f32, high: f32, side: f32 };

pub const car: Kind = .{ .tubes = 2, .shells = 2, .shell_time = 1.4, .gun = gun_damage, .reload = 5, .low = -0.09, .high = 1.2, .side = std.math.pi };
pub const bike: Kind = .{ .tubes = 1, .shells = 1, .shell_time = 1.5, .gun = light_damage, .reload = 6, .low = -0.1, .high = 1.2, .side = 2.4 };

pub fn kindOf(index: usize) Kind {
    return if (vehicle.specs[index].class == .bike) bike else car;
}

pub const Rack = struct {
    rounds: u8 = 2,
    shells: u8 = 2,
    shell_load: f32 = 0,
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

    pub fn loaded(r: Rack) bool {
        return r.shells > 0 and r.shell_wait <= 0;
    }

    pub fn canSpray(r: Rack) bool {
        return !r.hot and r.gun_wait <= 0;
    }
};

pub const Trouble = enum { none, empty, waiting };

pub fn full(index: usize) Rack {
    const k = kindOf(index);

    return .{ .rounds = k.tubes, .shells = k.shells };
}

pub fn clock(r: *Rack, k: Kind, dt: f32) void {
    r.wait = @max(0, r.wait - dt);
    r.gun_wait = @max(0, r.gun_wait - dt);
    r.punch = @max(0, r.punch - dt * 5);
    r.heat = @max(0, r.heat - heat_loss * dt);
    r.aimed = @max(0, r.aimed - dt);

    if (r.hot and r.heat < cool_enough) r.hot = false;

    r.shell_wait = @max(0, r.shell_wait - dt);

    if (r.shells >= k.shells) {
        r.shells = k.shells;
        r.shell_load = 0;
    } else {
        r.shell_load += dt;

        if (r.shell_load >= k.shell_time) {
            r.shell_load = 0;
            r.shells += 1;
        }
    }

    if (r.rounds >= k.tubes) {
        r.rounds = k.tubes;
        r.reload = 0;

        return;
    }

    r.reload += dt;

    if (r.reload < k.reload) return;

    r.reload = 0;
    r.rounds += 1;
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

    r.shells -= 1;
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

test "two missiles leave with a gap and come back one at a time" {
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

test "bikes carry one missile and cars two" {
    for (vehicle.specs, 0..) |s, i| try std.testing.expectEqual(@as(u8, if (s.class == .bike) 1 else 2), full(i).rounds);
}

test "a bike never keeps a second missile" {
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

test "a car missile hurts less than a truck missile and two of them finish any car" {
    const truck = @import("samtruck.zig");

    try std.testing.expect(damage * 2 < truck.damage and reach < truck.lock_far);

    for (vehicle.specs) |s| try std.testing.expect(s.hp <= damage * 2);
}

test "the bazooka fires at once, waits between shells and reloads quickly" {
    var r = full(0);

    try std.testing.expect(shoot(&r));
    try std.testing.expect(!shoot(&r));
    clock(&r, car, shell_gap);
    try std.testing.expect(shoot(&r));

    var t: f32 = 0;

    while (!r.loaded()) : (t += 1.0 / 60.0) clock(&r, car, 1.0 / 60.0);

    try std.testing.expect(t < 1.5);
    try std.testing.expectEqual(car.tubes, r.rounds);
}
