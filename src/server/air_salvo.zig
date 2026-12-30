const std = @import("std");
const shared = @import("shared");
const Room = @import("room.zig").Room;
const Ent = @import("room.zig").Ent;
const net = shared.net;
const guns = shared.carguns;
const sam = shared.samtruck;
const guided = shared.guided;
const Vec3 = shared.math.Vec3;
const Ride = net.RideKind;
const dt = shared.movement.dt;

const Rack = struct {
    count: u8,
    gap: f32,
    reload: f32,
    damage: f32,
};

fn rack(d: net.Ride) ?Rack {
    if (!d.valid() or !d.drives() or d.flags & net.RideFlag.wrecked != 0) return null;
    switch (d.kind) {
        Ride.ground => {
            if (d.index >= shared.vehicle.count) return null;
            const k = guns.kindOf(d.index);
            return .{ .count = k.tubes, .gap = guns.gap, .reload = k.reload, .damage = guns.damage };
        },
        Ride.truck => return if (sam.kindOf(d.index) == .strela)
            .{ .count = sam.max_rounds, .gap = 0.9, .reload = sam.reload_time, .damage = sam.damage }
        else
            .{ .count = sam.cannon_rounds, .gap = sam.cannon_gap, .reload = sam.cannon_reload, .damage = guns.shell_jet },
        Ride.ship => return .{ .count = shared.ship.specs[d.index % 2].missiles, .gap = shared.ship.missile_gap, .reload = shared.ship.missile_reload, .damage = shared.ship.missile_damage },
        Ride.fighter => return .{ .count = shared.hangar.missiles[d.model], .gap = 0.6, .reload = 7, .damage = 1100 },
        else => return null,
    }
}

fn ticks(seconds: f32) u64 {
    return @intFromFloat(@round(seconds * net.tick_hz));
}

fn airborne(e: *const Ent) bool {
    return e.used and e.alive and e.spawned and e.ride.kind == Ride.fighter and e.ride.drives() and e.ride.valid() and e.ride.flags & (net.RideFlag.grounded | net.RideFlag.wrecked) == 0;
}

fn center(d: net.Ride) Vec3 {
    const height: f32 = switch (d.kind) {
        Ride.ship => shared.ship.specs[d.index % 2].top_side * 0.6,
        Ride.truck => 3.4,
        Ride.ground => shared.vehicle.specs[d.index].height * 0.45 + 0.7,
        Ride.fighter => shared.hangar.heights[d.model] * 0.45,
        else => unreachable,
    };
    return d.pos.add(.{ .y = height });
}

fn velocity(d: net.Ride) Vec3 {
    return shared.math.lookDir(d.yaw, d.pitch).scale(d.speed);
}

fn clear(from: Vec3, to: Vec3) bool {
    const segment = to.sub(from);
    const len = segment.length();
    return len < 0.01 or shared.movement.raycast(shared.world.pieces, from, segment.scale(1 / len), len) == null;
}

const Magazine = struct {
    used: u8 = 0,
    refill: u64 = 0,
    ready: u64 = 0,

    fn spend(m: *Magazine, now: u64, k: Rack) bool {
        while (m.used > 0 and now >= m.refill) {
            m.used -= 1;
            m.refill += ticks(k.reload);
        }
        if (m.used >= k.count or now + 2 < m.ready) return false;
        if (m.used == 0) m.refill = now + ticks(k.reload);
        m.used += 1;
        m.ready = @max(now, m.ready) + ticks(k.gap);
        return true;
    }
};

const Volley = struct {
    token: u32 = 0,
    victim: u8 = net.none,
    jet: u8 = net.none,
    started: u64 = 0,
    seen: u8 = 0,
};

pub const Control = struct {
    ammo: Magazine = .{},
    flares: Magazine = .{},
    decoy: guns.AirFlare = .{},
    burst: Volley = .{},
    lock: guided.Lock = .{},
    lock_token: u32 = 0,
    parked: u8 = 0,

    fn track(c: *Control, r: *const Room, i: usize, now: f64) void {
        const e = &r.ents[i];
        const d = e.ride;
        c.decoy.step(dt);
        c.parked = if (@abs(d.speed) < 0.6) c.parked +| 1 else 0;
        if (rack(d) == null or now - e.input_at > 0.25) {
            c.lock = .{};
            return;
        }
        const nose = d.kind == Ride.fighter;
        const look = if (nose) shared.math.lookDir(d.yaw, d.pitch) else shared.math.lookDir(e.yaw, e.pitch);
        const from = center(d);
        var best: ?usize = null;
        var least: f32 = std.math.inf(f32);
        const rewind = e.view != 0 and r.time() -| e.view <= 350;
        for (&r.ents, 0..) |*t, j| {
            if (!airborne(t) or !shared.team.hostile(r.mode, @intCast(i), @intCast(j))) continue;
            const at = center(t.ride);
            const prior = if (rewind) r.rewind(j, e.view).add(at.sub(t.ride.pos)) else at;
            const angle = errorAngle(nose, from, look, prior) orelse errorAngle(nose, from, look, at) orelse continue;
            const same = c.lock.target == .jet and c.lock.target.jet == t.ride.index;
            const score = if (same) angle - 0.025 else angle;
            if (score >= least) continue;
            least = score;
            best = j;
        }
        const seen: ?guided.Target = if (best) |j| blk: {
            const t = &r.ents[j];
            if (t.token != c.lock_token) c.lock = .{};
            c.lock_token = t.token;
            if (!clear(from, center(t.ride))) break :blk null;
            break :blk .{ .jet = t.ride.index };
        } else null;
        guided.lockStep(&c.lock, seen, if (nose) 0.7 else guns.air_lock, dt);
    }

    fn errorAngle(nose: bool, from: Vec3, look: Vec3, at: Vec3) ?f32 {
        if (!nose) return guns.seesJet(from, look, at);
        const delta = at.sub(from);
        const len = delta.length();
        if (len < 12 or len > 1900 or look.dot(delta) < 0.90 * len) return null;
        return guided.angle(look, delta);
    }
};

const Flight = struct {
    missile: guided.Missile,
    shooter_token: u32,
    victim_token: u32,
    victim: u8,
    deaths: u32,
    damage: f32,
};

pub const Pool = struct {
    shots: [net.max_humans * 7 * guns.air_count]Flight = undefined,
    count: usize = 0,

    pub fn step(pool: *Pool, r: *Room, now: f64) void {
        for (&r.ents, 0..) |*e, i| {
            if (e.used and e.spawned and e.alive) e.control.track(r, i, now);
        }
        var i: usize = 0;
        while (i < pool.count) {
            const f = &pool.shots[i];
            if (advance(r, f)) {
                i += 1;
            } else {
                pool.count -= 1;
                pool.shots[i] = pool.shots[pool.count];
            }
        }
    }

    fn advance(r: *Room, f: *Flight) bool {
        const m = &f.missile;
        const shooter = &r.ents[m.owner];
        const t = &r.ents[f.victim];
        if (!shooter.used or shooter.token != f.shooter_token or !airborne(t) or
            t.token != f.victim_token or t.deaths != f.deaths or t.ride.index != m.target.jet) return false;
        const at = center(t.ride);
        const moving = velocity(t.ride);
        if (t.control.decoy.divert(m, at, moving)) return false;
        const before = m.pos;
        guided.step(m, at, moving, dt);
        if (!m.active or !clear(before, m.pos)) return false;
        if (!guided.struck(m.*, at, moving, 3, dt)) return true;
        r.damage(f.victim, f.damage * 100 / shared.hangar.hull_hp[t.ride.model], m.owner, false);
        return false;
    }
};

pub fn relay(r: *Room, i: usize, ev: net.Event) void {
    if (!accept(r, i, ev)) return;
    const vel = if (ev.radius != 0) r.salvos.shots[r.salvos.count - 1].missile.vel else ev.vel;
    r.pushEvent(.{ .slot = @intCast(i), .kind = .salvo, .what = ev.what, .id = ev.id, .pos = ev.pos, .vel = vel, .radius = ev.radius });
}

fn accept(r: *Room, i: usize, ev: net.Event) bool {
    const e = &r.ents[i];
    const d = e.ride;
    const c = &e.control;
    const k = rack(d) orelse return false;
    if (r.phase != .live) return false;
    const fighter = d.kind == Ride.fighter;
    if (ev.what == net.Salvo.flare) {
        if (ev.radius != 0 or !fighter or !c.flares.spend(r.tick, .{ .count = guns.flare_loads, .reload = guns.flare_rearm, .gap = 0, .damage = 0 })) return false;
        c.decoy.drop(center(d), velocity(d));
        return true;
    }
    if (ev.radius == 0) {
        if (ev.what <= @backingInt(guided.Kind.surface) and
            (d.kind != Ride.ground or ev.id != net.none or ev.vel.sub(velocity(d)).length() < 75))
            _ = c.ammo.spend(r.tick, k);
        return true;
    }
    if (ev.what != @backingInt(guided.Kind.air) or ev.id >= net.max_air or
        ev.radius < 1 or ev.radius > guns.air_count or ev.radius != @floor(ev.radius)) return false;
    const j = for (&r.ents, 0..) |*other, slot| {
        if (airborne(other) and other.ride.index == ev.id) break slot;
    } else return false;
    const target = &r.ents[j];
    if (!shared.team.hostile(r.mode, @intCast(i), @intCast(j)) or r.salvos.count == r.salvos.shots.len) return false;
    const at = center(target.ride);
    const speed = ev.vel.length();
    const slack = @min(34, @abs(d.speed) * 0.12);
    const muzzle_reach: f32 = switch (d.kind) {
        Ride.ship => 17,
        Ride.truck => 8,
        else => 6,
    };
    if (ev.pos.distance(d.pos) > muzzle_reach + slack or
        speed < 53 or speed > (if (fighter) @min(310, @max(58, d.speed + 32)) else @as(f32, 57)) or ev.vel.dot(at.sub(ev.pos)) <= 0) return false;
    if (!clear(center(d), ev.pos)) return false;
    const n: u8 = @as(u8, @intFromFloat(ev.radius)) - 1;
    const bit = @as(u8, 1) << @intCast(n);
    if (n == 0) {
        const dwell: f32 = if (fighter) 0.7 else guns.air_lock;
        if (c.lock.target != .jet or c.lock.target.jet != ev.id or c.lock_token != target.token or c.lock.held + 2 * dt < dwell) return false;
        if (d.kind == Ride.truck and sam.kindOf(d.index) == .strela and c.parked +| 2 < ticks(0.5)) return false;
        if (!clear(ev.pos, at) or !c.ammo.spend(r.tick, k)) return false;
        c.burst = .{ .token = target.token, .victim = @intCast(j), .jet = @intCast(ev.id), .started = r.tick };
    } else {
        const expected = c.burst.started + ticks(@as(f32, @floatFromInt(n)) * guns.air_gap);
        if (c.burst.victim != j or c.burst.jet != ev.id or c.burst.token != target.token or
            c.burst.seen & bit != 0 or r.tick + 4 < expected or r.tick > expected + 12) return false;
    }
    c.burst.seen |= bit;
    const launch_speed = if (fighter) std.math.clamp(d.speed + 12, 55, 310) else @as(f32, 55);
    const launch_velocity = guns.airVelocity(ev.pos, at, n, launch_speed);
    r.salvos.shots[r.salvos.count] = .{
        .missile = guided.launchMade(.air, guns.air_make, ev.pos, launch_velocity, @intCast(i), .{ .jet = @intCast(ev.id) }),
        .victim = @intCast(j),
        .victim_token = target.token,
        .deaths = target.deaths,
        .shooter_token = e.token,
        .damage = guns.airDamage(k.damage),
    };
    r.salvos.count += 1;
    return true;
}

pub fn clientImpact(d: net.Ride, amount: f32) bool {
    if (amount > guns.shell_jet) return false;
    const k = rack(d) orelse return true;
    const part = guns.airDamage(k.damage);
    return @abs(amount - part) > 0.11 and @abs(amount - 2 * part) > 0.11;
}

const Fixture = struct {
    room: *Room,
    seq: u16 = 0,

    fn init(d: net.Ride) !Fixture {
        const r = try std.testing.allocator.create(Room);
        r.* = .{
            .code = 790,
            .empty_since = 0,
            .prng = std.Random.DefaultPrng.init(1),
            .fill = 0,
            .minutes = 10,
            .battle = shared.maps.battle.get(.battle_volcano).?,
        };
        for (0..2) |i| {
            const a: std.c.sockaddr.in = .{ .port = @intCast(9000 + i), .addr = 0x0100007f };
            const seat = r.join(a, net.nameOf(if (i == 0) "Driver" else "Pilot"), 0, @intCast(i + 1), 0).?;
            std.debug.assert(seat == i);
            var ride = if (i == 0) d else net.Ride{ .kind = Ride.fighter, .index = @intCast(r.battle.?.jets.len + i) };
            ride.flags = net.RideFlag.occupied;
            ride.pos = .{ .y = 600, .z = if (i == 0) -55 else 55 };
            r.onInput(i, a, .{ .time = 1, .ride = ride, .pos = ride.pos, .flags = net.InFlag.alive }, 0);
        }
        return .{ .room = r };
    }

    fn advance(f: *Fixture, n: usize) void {
        for (0..n) |_| {
            const now = @as(f64, @floatFromInt(f.room.tick + 1)) * dt;
            for (f.room.ents[0..2]) |*e| e.input_at = now;
            f.room.step(now);
        }
    }

    fn fire(f: *Fixture, order: u8) !void {
        const r = f.room;
        const e = &r.ents[0];
        f.seq += 1;
        var in: net.Input = .{ .time = f.seq + 1, .flags = net.InFlag.alive, .pos = e.pos, .ride = e.ride, .event_count = 1 };
        in.events[0] = .{
            .kind = .salvo,
            .seq = f.seq,
            .id = r.ents[1].ride.index,
            .what = @backingInt(guided.Kind.air),
            .pos = center(e.ride),
            .vel = .{ .z = 55 },
            .radius = @floatFromInt(order),
        };
        var w: net.Writer = .{};
        in.write(&w);
        var reader: net.Reader = .{ .data = w.bytes() };
        const decoded = net.Input.read(&reader);
        try std.testing.expect(reader.ok and reader.at == w.len);
        const now = @as(f64, @floatFromInt(r.tick)) * dt;
        r.onInput(0, e.addr, decoded, now);
        r.onInput(0, e.addr, decoded, now);
    }
};

test "Battle volley validates lock, timing, marked effects, ammo and damage once on the wire" {
    var f = try Fixture.init(.{ .kind = Ride.truck, .index = 0 });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    try f.fire(1);
    try std.testing.expectEqual(0, r.event_total);
    f.advance(36);
    try f.fire(1);
    try f.fire(1);
    try f.fire(2);
    try std.testing.expectEqual(1, r.event_total);
    f.advance(10);
    try f.fire(2);
    try f.fire(2);
    f.advance(10);
    try f.fire(3);
    try std.testing.expectEqual(3, r.event_total);
    try std.testing.expectEqual(3, r.salvos.count);
    try std.testing.expect(r.events[1].vel.x * r.events[2].vel.x < 0);
    try std.testing.expectEqual(1, r.ents[0].control.ammo.used);
    for (r.events[0..3], 1..) |ev, ordinal| {
        try std.testing.expect(ev.slot == 0 and ev.id == r.ents[1].ride.index);
        try std.testing.expectEqual(@as(f32, @floatFromInt(ordinal)), ev.radius);
    }
    try std.testing.expectEqual(100, r.ents[1].hp);
    f.advance(100);
    try std.testing.expectEqual(0, r.salvos.count);
    try std.testing.expectEqual(1, r.ents[0].kills);
    try std.testing.expectEqual(1, r.ents[1].deaths);
    try std.testing.expect(!r.ents[1].alive);
}

test "Battle volley respects each launcher magazine and accepts a direct bazooka hit" {
    const bike = for (shared.vehicle.specs, 0..) |spec, i| {
        if (spec.class == .bike) break i;
    } else unreachable;
    const kinds = [_]net.Ride{
        .{ .kind = Ride.ground, .index = 0 },
        .{ .kind = Ride.ground, .index = @intCast(bike) },
        .{ .kind = Ride.truck, .index = 1 },
        .{ .kind = Ride.ship },
        .{ .kind = Ride.fighter },
    };
    for (kinds) |d| {
        var f = try Fixture.init(d);
        const r = f.room;
        defer std.testing.allocator.destroy(r);
        f.advance(48);
        try f.fire(1);
        try std.testing.expectEqual(1, r.salvos.count);
        const gun = rack(r.ents[0].ride).?;
        try std.testing.expect(clientImpact(r.ents[0].ride, guns.shell_jet));
        try std.testing.expect(!clientImpact(r.ents[0].ride, guns.airDamage(gun.damage)));
        try std.testing.expectEqual(guns.airDamage(gun.damage), r.salvos.shots[0].damage);
        var mag: Magazine = .{};
        for (0..gun.count) |n| try std.testing.expect(mag.spend(ticks(gun.gap) * n, gun));
        try std.testing.expect(!mag.spend(ticks(gun.gap) * gun.count, gun));
        try std.testing.expect(mag.spend(ticks(gun.reload), gun));
    }
}

test "Battle volley rejects parked jets, invalid locks, teammate targets, stale seats and moving Strela launches" {
    var f = try Fixture.init(.{ .kind = Ride.truck });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    const target = &r.ents[1];
    target.ride.flags |= net.RideFlag.grounded;
    f.advance(50);
    try f.fire(1);
    target.ride.flags &= ~net.RideFlag.grounded;
    r.ents[0].yaw = std.math.pi;
    f.advance(50);
    try f.fire(1);
    r.ents[0].ride.speed = 4;
    f.advance(50);
    try f.fire(1);
    try std.testing.expectEqual(0, r.event_total);
    r.ents[0].ride.speed = 0;
    f.advance(40);
    r.mode = .tdm3;
    std.mem.swap(Ent, &r.ents[1], &r.ents[2]);
    const event: net.Event = .{ .kind = .salvo, .radius = 1, .id = r.ents[2].ride.index, .pos = center(r.ents[0].ride), .vel = .{ .z = 55 } };
    try std.testing.expect(!accept(r, 0, event));
    std.mem.swap(Ent, &r.ents[1], &r.ents[2]);
    try f.fire(1);
    try std.testing.expectEqual(1, r.salvos.count);
    target.token +%= 1;
    f.advance(1);
    try std.testing.expectEqual(0, r.salvos.count);
    try std.testing.expectEqual(100, target.hp);
}

test "Battle volley can be diverted by a correctly timed flare and lateral turn" {
    var f = try Fixture.init(.{ .kind = Ride.truck });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    try f.fire(1);
    const target = &r.ents[1];
    target.ride.speed = 65;
    const flare: net.Event = .{ .kind = .salvo, .what = net.Salvo.flare, .pos = target.pos };
    try std.testing.expect(accept(r, 1, flare));
    f.advance(15);
    try std.testing.expectEqual(1, r.salvos.count);
    target.ride.yaw = 0.7;
    f.advance(1);
    try std.testing.expectEqual(0, r.salvos.count);
    try std.testing.expectEqual(100, target.hp);
    for (1..guns.flare_loads) |_| try std.testing.expect(accept(r, 1, flare));
    try std.testing.expect(!accept(r, 1, flare));
    r.tick += ticks(guns.flare_rearm);
    try std.testing.expect(accept(r, 1, flare));
}

test "Battle volley shifts lock to the closer jet without carrying the first jet's progress" {
    var f = try Fixture.init(.{ .kind = Ride.truck });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    r.ents[1].ride.pos.x = 10;
    f.advance(36);
    try std.testing.expect(r.ents[0].control.lock.full);
    r.ents[2] = r.ents[1];
    r.ents[2].token +%= 1;
    r.ents[2].ride.index += 1;
    r.ents[2].ride.pos.x = 0;
    f.advance(1);
    try std.testing.expect(!r.ents[0].control.lock.full);
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    f.advance(30);
    try std.testing.expect(r.ents[0].control.lock.full);
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    try std.testing.expect(accept(r, 0, .{ .kind = .salvo, .radius = 1, .id = r.ents[2].ride.index, .pos = center(r.ents[0].ride), .vel = .{ .z = 55 } }));
}

test "Battle volley keeps ordinary ground shot effects separate from the missile magazine" {
    var f = try Fixture.init(.{ .kind = Ride.ground });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const from = center(r.ents[0].ride);
    const jet = r.ents[1].ride.index;
    var e: net.Event = .{ .kind = .salvo, .id = jet, .radius = 1, .pos = from, .vel = .{ .z = 55 } };
    e.pos.z += 40;
    try std.testing.expect(!accept(r, 0, e));
    e.pos = from;
    e.vel.z = 900;
    try std.testing.expect(!accept(r, 0, e));
    e.vel.z = -55;
    try std.testing.expect(!accept(r, 0, e));
    e.what = net.Salvo.flare;
    try std.testing.expect(!accept(r, 0, e));
    relay(r, 0, .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = guns.shell_speed } });
    relay(r, 0, .{ .kind = .salvo, .what = net.Salvo.tracer, .pos = from, .vel = .{ .z = 90 } });
    try std.testing.expectEqual(0, r.ents[0].control.ammo.used);
    relay(r, 0, .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = 48 } });
    try std.testing.expectEqual(3, r.event_total);
    try std.testing.expectEqual(1, r.ents[0].control.ammo.used);
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    f.advance(ticks(guns.gap));
    try f.fire(1);
    try std.testing.expectEqual(1, r.salvos.count);
}
