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

    fn airDamage(k: Rack, d: net.Ride) f32 {
        return if (d.kind == Ride.ground) guns.paired_damage else guns.airDamage(k.damage);
    }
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
            .{ .count = sam.max_rounds, .gap = guns.gap, .reload = sam.reload_time, .damage = sam.damage }
        else
            .{ .count = sam.tank_salvos, .gap = guns.gap, .reload = sam.tank_rearm, .damage = guns.shell_jet },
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

fn lockable(e: *const Ent, ships: bool) ?guided.Target {
    if (airborne(e)) return .{ .jet = e.ride.index };
    if (ships and e.used and e.alive and e.spawned and e.ride.kind == Ride.ship and e.ride.drives() and e.ride.valid() and e.ride.flags & net.RideFlag.wrecked == 0)
        return .{ .ship = e.ride.index };
    return null;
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

const Pair = struct {
    tick: u64,
    seq: u16,
    target: u16,
    index: u8,
    pos: Vec3,
    vel: Vec3,

    fn matches(p: Pair, now: u64, index: u8, ev: net.Event) bool {
        if (now != p.tick or index != p.index or ev.seq != p.seq +% 1 or ev.id != p.target or !std.meta.eql(ev.vel, p.vel)) return false;
        return @abs(p.pos.distance(ev.pos) - guns.missile_span) <= 0.05;
    }
};

pub const Control = struct {
    ammo: Magazine = .{},
    flares: Magazine = .{},
    decoy: guns.AirFlare = .{},
    burst: Volley = .{},
    lock: guided.Lock = .{},
    lock_token: u32 = 0,
    parked: u8 = 0,
    pair: ?Pair = null,
    launched: [2 * sam.max_rounds]u64 = @splat(0),

    fn grant(c: *Control, now: u64, fuel: f32) void {
        const oldest = std.mem.indexOfMin(u64, &c.launched);
        c.launched[oldest] = now + ticks(fuel + 2);
    }

    pub fn impact(c: *Control, d: net.Ride, now: u64, amount: f32) bool {
        if (d.kind != Ride.ground and d.kind != Ride.truck) return true;
        if (d.kind == Ride.ground and d.index >= shared.vehicle.count) return false;
        const needed: usize = if (d.kind == Ride.ground) blk: {
            const parts = @round(amount / guns.paired_damage);
            if (parts < 1 or @abs(amount - parts * guns.paired_damage) > 0.11) return true;
            if (parts > @as(f32, @floatFromInt(guns.pair_count))) return false;
            break :blk @intFromFloat(parts);
        } else if (@abs(amount - sam.damage) <= 0.11) 1 else return true;
        var remaining = c.launched;
        for (0..needed) |_| {
            var first: ?usize = null;
            for (remaining, 0..) |expires, i| {
                if (expires > now and (first == null or expires < remaining[first.?])) first = i;
            }
            remaining[first orelse return false] = 0;
        }
        c.launched = remaining;
        return true;
    }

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
            const candidate = lockable(t, d.kind == Ride.ground or d.kind == Ride.truck) orelse continue;
            if (!shared.team.hostile(r.mode, @intCast(i), @intCast(j))) continue;
            const at = center(t.ride);
            const prior = if (rewind) r.rewind(j, e.view).add(at.sub(t.ride.pos)) else at;
            const angle = errorAngle(nose, from, look, prior) orelse errorAngle(nose, from, look, at) orelse continue;
            if (candidate == .ship and @min(from.distance(at), from.distance(prior)) > guns.reach) continue;
            const same = guided.same(c.lock.target, candidate);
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
            break :blk lockable(t, true);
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
    ground: [shared.vehicle.count]Magazine = @splat(.{}),
    trucks: [shared.maps.battle.most_berths]Magazine = @splat(.{}),

    fn magazine(pool: *Pool, e: *Ent) *Magazine {
        return switch (e.ride.kind) {
            Ride.ground => &pool.ground[e.ride.index],
            Ride.truck => &pool.trucks[e.ride.index],
            else => &e.control.ammo,
        };
    }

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
        if (!shooter.used or shooter.token != f.shooter_token or t.token != f.victim_token or t.deaths != f.deaths or
            !guided.same(lockable(t, true) orelse return false, m.target)) return false;
        const at = center(t.ride);
        const moving = velocity(t.ride);
        if (t.control.decoy.divert(m, at, moving)) return false;
        const before = m.pos;
        guided.step(m, at, moving, dt);
        if (!m.active or !clear(before, m.pos)) return false;
        if (!guided.struck(m.*, at, moving, 3, dt)) return true;
        const hp = if (m.target == .ship) shared.ship.specs[t.ride.index % 2].hp else shared.hangar.hull_hp[t.ride.model];
        r.damage(f.victim, f.damage * 100 / hp, m.owner, false);
        return false;
    }
};

pub fn relay(r: *Room, i: usize, ev: net.Event) void {
    if (!accept(r, i, ev)) return;
    const vel = if (ev.radius == 0) ev.vel else blk: {
        const last = r.salvos.shots[r.salvos.count - 1];
        if (ev.radius == guns.ground_event) break :blk center(r.ents[last.victim].ride).sub(ev.pos).normalize().scale(55);
        break :blk last.missile.vel;
    };
    r.pushEvent(.{ .slot = @intCast(i), .kind = .salvo, .what = ev.what, .id = ev.id, .pos = ev.pos, .vel = vel, .radius = ev.radius });
}

fn accept(r: *Room, i: usize, ev: net.Event) bool {
    const e = &r.ents[i];
    const d = e.ride;
    const c = &e.control;
    const pair = c.pair;
    c.pair = null;
    const k = rack(d) orelse return false;
    if (r.phase != .live) return false;
    const fighter = d.kind == Ride.fighter;
    if (ev.what == net.Salvo.flare) {
        if (ev.radius != 0 or !fighter or !c.flares.spend(r.tick, .{ .count = guns.flare_loads, .reload = guns.flare_rearm, .gap = 0, .damage = 0 })) return false;
        c.decoy.drop(center(d), velocity(d));
        return true;
    }
    const ammo = r.salvos.magazine(e);
    if (ev.radius == 0) {
        if (ev.what == net.Salvo.tracer) return true;
        if (d.kind == Ride.ground or d.kind == Ride.truck) {
            if (ev.what != @backingInt(guided.Kind.air)) return false;
            if (d.kind == Ride.ground and ev.id == net.none and ev.vel.length() >= guns.shell_speed - 1 and ev.vel.sub(velocity(d)).length() >= 75) return true;
            if (d.kind == Ride.truck and sam.kindOf(d.index) != .strela) return false;
            const twin = d.kind == Ride.ground;
            const second = twin and pair != null and pair.?.matches(r.tick, d.index, ev);
            if (!second) {
                if (!ammo.spend(r.tick, k)) return false;
                if (twin) c.pair = .{ .tick = r.tick, .index = d.index, .seq = ev.seq, .target = ev.id, .pos = ev.pos, .vel = ev.vel };
            }
            c.grant(r.tick, if (d.kind == Ride.ground) guns.make.fuel else sam.make.fuel);
            return true;
        }
        if (ev.what <= @backingInt(guided.Kind.surface)) _ = ammo.spend(r.tick, k);
        return true;
    }
    const burst = ev.radius == guns.ground_event;
    const ship = ev.what == @backingInt(guided.Kind.surface);
    if (burst) {
        if (d.kind != Ride.ground and d.kind != Ride.truck) return false;
        if (!ship and ev.what != @backingInt(guided.Kind.air)) return false;
    } else {
        const count = if (d.kind == Ride.ground) guns.pair_count else guns.air_count;
        if (ev.what != @backingInt(guided.Kind.air) or ev.radius < 1 or ev.radius > @as(f32, @floatFromInt(count)) or ev.radius != @floor(ev.radius)) return false;
    }
    if (ev.id >= (if (ship) @as(usize, shared.maps.battle.most_berths) else net.max_air)) return false;
    const wanted: guided.Target = if (ship) .{ .ship = @intCast(ev.id) } else .{ .jet = @intCast(ev.id) };
    const j = for (&r.ents, 0..) |*other, slot| {
        if (guided.same(lockable(other, ship) orelse continue, wanted)) break slot;
    } else return false;
    const target = &r.ents[j];
    const needed: usize = if (burst) guns.ground_count else 1;
    if (!shared.team.hostile(r.mode, @intCast(i), @intCast(j)) or r.salvos.count + needed > r.salvos.shots.len) return false;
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
    const n: u8 = if (burst) 0 else @as(u8, @intFromFloat(ev.radius)) - 1;
    const bit = @as(u8, 1) << @intCast(n);
    if (n == 0) {
        const dwell: f32 = if (fighter) 0.7 else guns.air_lock;
        if (!guided.same(c.lock.target, wanted) or c.lock_token != target.token or c.lock.held + 2 * dt < dwell) return false;
        if (d.kind == Ride.truck and sam.kindOf(d.index) == .strela and c.parked +| 2 < ticks(0.5)) return false;
        if (!clear(ev.pos, at) or !ammo.spend(r.tick, k)) return false;
        if (burst) {
            c.burst = .{};
            for (guns.groundBurst(ev.pos, at.sub(ev.pos), @intCast(i), wanted)) |m| {
                r.salvos.shots[r.salvos.count] = .{
                    .missile = m,
                    .victim = @intCast(j),
                    .victim_token = target.token,
                    .deaths = target.deaths,
                    .shooter_token = e.token,
                    .damage = k.damage / guns.ground_count,
                };
                r.salvos.count += 1;
            }
            return true;
        }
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
        .damage = k.airDamage(d),
    };
    r.salvos.count += 1;
    return true;
}

pub fn clientImpact(d: net.Ride, amount: f32) bool {
    if (amount > guns.shell_jet) return false;
    const k = rack(d) orelse return true;
    if (d.kind == Ride.ground or d.kind == Ride.truck) {
        for (1..guns.ground_count + 1) |n| {
            const multiple = @as(f32, @floatFromInt(n)) * k.damage / guns.ground_count;
            if (@abs(amount - multiple) <= 0.11 and amount != guns.shell_jet) return false;
        }
    }
    const part = k.airDamage(d);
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
            .what = @backingInt(if (r.ents[1].ride.kind == Ride.ship) guided.Kind.surface else guided.Kind.air),
            .pos = center(e.ride),
            .vel = .{ .z = 55 },
            .radius = @floatFromInt(order),
        };
        try f.send(in);
    }

    fn send(f: *Fixture, in: net.Input) !void {
        const r = f.room;
        const e = &r.ents[0];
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
    try std.testing.expectEqual(1, r.salvos.magazine(&r.ents[0]).used);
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
        const part = if (d.kind == Ride.ground) guns.damage / 2 else guns.airDamage(gun.damage);
        try std.testing.expect(!clientImpact(r.ents[0].ride, part));
        try std.testing.expectEqual(part, r.salvos.shots[0].damage);
        var mag: Magazine = .{};
        for (0..gun.count) |n| try std.testing.expect(mag.spend(ticks(gun.gap) * n, gun));
        const last = ticks(gun.gap) * (gun.count - 1);
        try std.testing.expect(!mag.spend(last, gun));
        const next = last + ticks(gun.gap);
        if (next < ticks(gun.reload)) try std.testing.expect(!mag.spend(next, gun));
        try std.testing.expect(mag.spend(@max(ticks(gun.reload), next), gun));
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
    try std.testing.expectEqual(0, r.salvos.magazine(&r.ents[0]).used);
    relay(r, 0, .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = 48 } });
    try std.testing.expectEqual(3, r.event_total);
    try std.testing.expectEqual(1, r.salvos.magazine(&r.ents[0]).used);
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    f.advance(ticks(guns.gap));
    try f.fire(1);
    try std.testing.expectEqual(1, r.salvos.count);
}

test "ground missile reload never blocks sustained car or bike bazooka fire" {
    const bike: u8 = for (shared.vehicle.specs, 0..) |spec, i| {
        if (spec.class == .bike) break @intCast(i);
    } else unreachable;
    for ([_]u8{ 0, bike }) |index| {
        var f = try Fixture.init(.{ .kind = Ride.ground, .index = index });
        const r = f.room;
        defer std.testing.allocator.destroy(r);
        f.advance(40);
        const driver = &r.ents[0];
        const from = center(driver.ride);
        const missile: net.Event = .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = 48 } };
        try std.testing.expect(accept(r, 0, missile));
        const mag = r.salvos.magazine(driver);
        const before = mag.*;
        for (0..20) |_| {
            const bazooka: net.Event = .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = guns.shell_speed } };
            try std.testing.expect(accept(r, 0, bazooka));
            try std.testing.expectEqualDeep(before, mag.*);
            f.advance(ticks(guns.shell_gap));
        }
        try std.testing.expect(accept(r, 0, missile));
    }
}

test "ground missile reload rejects rapid ordinary and mixed launches across drivers" {
    var f = try Fixture.init(.{ .kind = Ride.ground });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const e = &r.ents[0];
    const from = center(e.ride);
    const shot: net.Event = .{ .kind = .salvo, .id = net.none, .pos = from, .vel = .{ .z = 48 } };
    relay(r, 0, shot);
    relay(r, 0, shot);
    try std.testing.expectEqual(1, r.event_total);
    try std.testing.expect(!e.control.impact(e.ride, r.tick, guns.damage));
    try std.testing.expect(e.control.impact(e.ride, r.tick, guns.damage / 2));
    try std.testing.expect(!e.control.impact(e.ride, r.tick, guns.damage / 2));
    try std.testing.expect(e.control.impact(e.ride, r.tick, guns.shell_heavy));
    f.advance(45);
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    try std.testing.expect(!accept(r, 0, shot));
    r.ents[2].ride = e.ride;
    try std.testing.expect(!accept(r, 2, shot));
    f.advance(ticks(guns.gap) - 45);
    try f.fire(1);
    try std.testing.expectEqual(1, r.salvos.count);
    f.advance(10);
    try f.fire(2);
    f.advance(10);
    try f.fire(3);
    try std.testing.expectEqual(2, r.salvos.count);
    try std.testing.expectEqual(guns.damage, r.salvos.shots[0].damage + r.salvos.shots[1].damage);
    try std.testing.expect(!accept(r, 0, shot));
    try std.testing.expect(!e.control.impact(e.ride, r.tick, guns.damage / 2));
}

test "ground missile reload gates the next tank and Strela volley but not the two follow-ups" {
    for (0..2) |index| {
        var f = try Fixture.init(.{ .kind = Ride.truck, .index = @intCast(index) });
        const r = f.room;
        defer std.testing.allocator.destroy(r);
        f.advance(40);
        try f.fire(1);
        f.advance(10);
        try f.fire(2);
        f.advance(10);
        try f.fire(3);
        f.advance(37);
        try f.fire(1);
        try std.testing.expectEqual(3, r.event_total);
        r.tick += ticks(guns.gap) - 57;
        try f.fire(1);
        try std.testing.expectEqual(4, r.event_total);
    }
}

test "ground missile reload rejects a second hull claim after an unaccepted launch" {
    var f = try Fixture.init(.{ .kind = Ride.ground });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const driver = &r.ents[0];
    const victim = &r.ents[1];
    victim.ride.kind = Ride.truck;
    victim.ride.index = 0;
    var input = net.Input{ .flags = net.InFlag.alive, .time = 2, .ride = driver.ride, .pos = driver.pos, .event_count = 1, .hit_count = 1 };
    input.events[0] = .{ .kind = .salvo, .seq = 1, .id = net.none, .pos = center(driver.ride), .vel = .{ .z = 48 } };
    input.hits[0] = .{ .hull = true, .id = 1, .target = 1, .amount = guns.damage / 2, .at = victim.ride.pos, .head = false, .splash = false, .view = 0 };
    r.onInput(0, driver.addr, input, 1);
    const hp = victim.hp;
    try std.testing.expect(hp > 0 and hp < 100);
    input.events[0].seq += 1;
    input.hits[0].id += 1;
    input.time += 1;
    r.onInput(0, driver.addr, input, 1);
    try std.testing.expectEqual(hp, victim.hp);
    try std.testing.expectEqual(1, r.hits_ok);
    try std.testing.expectEqual(1, r.hits_bad);
}

test "ground missile pair pays once and relays two car rails and two hits exactly once on the wire" {
    var f = try Fixture.init(.{ .kind = Ride.ground });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const driver = &r.ents[0];
    const victim = &r.ents[1];
    victim.ride.kind = Ride.truck;
    victim.ride.index = 0;
    var input = net.Input{ .flags = net.InFlag.alive, .time = 2, .ride = driver.ride, .pos = driver.pos, .event_count = 3, .hit_count = 3 };
    for (0..3) |i| {
        const id: u16 = @intCast(i + 1);
        const from = center(driver.ride).add(.{ .x = if (i == 1) guns.missile_span / 2 else -guns.missile_span / 2 });
        input.events[i] = .{ .kind = .salvo, .seq = id, .id = 1, .pos = from, .vel = .{ .z = 48 } };
        input.hits[i] = .{ .hull = true, .id = id, .target = 1, .amount = guns.damage / 2, .at = victim.ride.pos, .head = false, .splash = false, .view = 0 };
    }
    try f.send(input);
    const mag = r.salvos.magazine(driver);
    try std.testing.expectEqual(1, mag.used);
    try std.testing.expectEqual(r.tick + ticks(guns.gap), mag.ready);
    try std.testing.expectEqual(2, r.event_total);
    try std.testing.expectEqual(2, r.hits_ok);
    try std.testing.expectEqual(1, r.hits_bad);
    f.advance(ticks(guns.gap) - 3);
    try std.testing.expect(!accept(r, 0, input.events[0]));
    f.advance(3);
    try std.testing.expect(accept(r, 0, input.events[0]));
    try std.testing.expect(accept(r, 0, input.events[1]));
    try std.testing.expectEqual(2, mag.used);
    try std.testing.expect(!driver.control.impact(driver.ride, r.tick, 3 * guns.paired_damage));
    try std.testing.expect(driver.control.impact(driver.ride, r.tick, guns.damage));
    try std.testing.expect(!driver.control.impact(driver.ride, r.tick, guns.damage / 2));
}

test "ground missile pair rejects mismatched rails and handles event sequence wrap" {
    var f = try Fixture.init(.{ .kind = Ride.ground });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const driver = &r.ents[0];
    const left: net.Event = .{ .kind = .salvo, .seq = 65535, .id = 1, .pos = center(driver.ride), .vel = .{ .z = 48 } };
    var right = left;
    right.seq = 0;
    right.pos.x += guns.missile_span;
    for (0..6) |i| {
        var bad = right;
        r.tick += ticks(guns.car.reload);
        try std.testing.expect(accept(r, 0, left));
        switch (i) {
            0 => bad.id += 1,
            1 => bad.vel.x += 1,
            2 => bad.pos = left.pos,
            3 => bad.seq += 1,
            4 => r.tick += 1,
            5 => bad.radius = 1,
            else => unreachable,
        }
        try std.testing.expect(!accept(r, 0, bad));
        try std.testing.expect(!accept(r, 0, right));
        try std.testing.expect(!driver.control.impact(driver.ride, r.tick, guns.damage));
        try std.testing.expect(driver.control.impact(driver.ride, r.tick, guns.damage / 2));
    }
    r.tick += ticks(guns.car.reload);
    try std.testing.expect(accept(r, 0, left));
    try std.testing.expect(accept(r, 0, right));
    try std.testing.expect(driver.control.impact(driver.ride, r.tick, guns.damage));
}

test "ground missile pair fires both bike rails and waits six seconds for a two-shot anti-air volley" {
    const bike: u8 = for (shared.vehicle.specs, 0..) |spec, i| {
        if (spec.class == .bike) break @intCast(i);
    } else unreachable;
    var f = try Fixture.init(.{ .kind = Ride.ground, .index = bike });
    const r = f.room;
    defer std.testing.allocator.destroy(r);
    f.advance(40);
    const driver = &r.ents[0];
    const mag = r.salvos.magazine(driver);
    var input = net.Input{ .flags = net.InFlag.alive, .time = 2, .ride = driver.ride, .pos = driver.pos, .event_count = 3 };
    for (0..input.event_count) |i| {
        const from = center(driver.ride).add(.{ .x = if (i == 1) guns.missile_span / 2 else -guns.missile_span / 2 });
        f.seq += 1;
        input.events[i] = .{ .kind = .salvo, .seq = f.seq, .id = net.none, .pos = from, .vel = .{ .z = 48 } };
    }
    try f.send(input);
    try std.testing.expectEqual(2, r.event_total);
    try std.testing.expectEqual(1, mag.used);
    try std.testing.expectEqual(r.tick + ticks(6), mag.refill);
    try std.testing.expect(driver.control.impact(driver.ride, r.tick, guns.paired_damage));
    try std.testing.expect(driver.control.impact(driver.ride, r.tick, guns.paired_damage));
    try std.testing.expect(!driver.control.impact(driver.ride, r.tick, guns.paired_damage));
    f.advance(ticks(6) - 1);
    try std.testing.expect(!accept(r, 0, input.events[0]));
    try f.fire(1);
    try std.testing.expectEqual(0, r.salvos.count);
    f.advance(1);
    try f.fire(1);
    f.advance(10);
    try f.fire(2);
    f.advance(10);
    try f.fire(3);
    try std.testing.expectEqual(2, r.salvos.count);
    try std.testing.expectEqual(1, mag.used);
    try std.testing.expectEqual(guns.damage, r.salvos.shots[0].damage + r.salvos.shots[1].damage);
    try std.testing.expect(!driver.control.impact(driver.ride, r.tick, guns.paired_damage));
}

test "Battle ground locks launch four independent missiles atomically for jets and ships" {
    for ([_]bool{ false, true }) |ship| {
        var f = try Fixture.init(.{ .kind = Ride.ground });
        const r = f.room;
        defer std.testing.allocator.destroy(r);
        const t = &r.ents[1];
        if (ship) {
            t.ride.kind = Ride.ship;
            t.ride.index = 0;
        }
        try f.fire(guns.ground_count);
        try std.testing.expectEqual(0, r.salvos.count);
        f.advance(48);
        r.salvos.count = r.salvos.shots.len - 3;
        try f.fire(guns.ground_count);
        try std.testing.expectEqual(0, r.salvos.ground[0].used);
        r.salvos.count = 0;
        try f.fire(guns.ground_count);
        try f.fire(guns.ground_count);
        try std.testing.expectEqual(1, r.event_total);
        try std.testing.expectEqual(1, r.salvos.ground[0].used);
        try std.testing.expectEqual(guns.ground_count, r.salvos.count);
        for (r.salvos.shots[0..r.salvos.count], 0..) |shot, i| {
            try std.testing.expectEqual(ship, shot.missile.target == .ship);
            try std.testing.expectEqual(guns.damage / guns.ground_count, shot.damage);
            for (r.salvos.shots[0..i]) |prev| try std.testing.expect(shot.missile.pos.distance(prev.missile.pos) > 0.1);
        }
        f.advance(100);
        try std.testing.expect(t.hp < 100);
    }
}
