// Battle uses the ordinary match clock and kill feed. Vehicles are simulated
// by their driver, with one server-owned health pool and seat per combatant.
const std = @import("std");
const shared = @import("shared");
const net = shared.net;
const game = @import("game.zig");
const battle = @import("battle.zig");
const sortie = @import("sortie.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const ships = @import("ships.zig");
const samtruck = @import("samtruck.zig");
const arms = @import("arms.zig");
const link = @import("net.zig");
const downcam = @import("downcam.zig");

const Owners = struct {
    cars: [net.max_ground]u8 = @splat(net.none),
    jets: [net.max_air]u8 = @splat(net.none),
    ships: [ships.count]u8 = @splat(net.none),
    trucks: [samtruck.count]u8 = @splat(net.none),

    fn seat(o: *Owners, d: net.Ride) ?*u8 {
        if (!d.valid() or !d.drives()) return null;
        return switch (d.kind) {
            net.RideKind.ground => &o.cars[d.index],
            net.RideKind.fighter => &o.jets[d.index],
            net.RideKind.ship => &o.ships[d.index],
            net.RideKind.truck => &o.trucks[d.index],
            else => null,
        };
    }
};

var owners: Owners = .{};
var rides: [net.max_slots]net.Ride = @splat(.{});
pub var score: [2]u8 = .{ 0, 0 };
pub var wrecked = false;

pub fn start(g: *game.Game) void {
    owners = .{};
    rides = @splat(.{});
    score = .{ 0, 0 };
    wrecked = false;
    battle.auto = std.c.getenv("DF_BATTLEAUTO") != null;
    battle.state = .{ .live = true, .placed = true, .picking = !battle.auto };
    battle.me().* = .{ .stage = .out };
    g.parkVehicles();
    g.match_phase = .live;
    g.kills = 0;
    battle.seat(g);
}

pub fn pilotOf(t: shared.guided.Target) ?u8 {
    if (!battle.online()) return null;
    const slot = switch (t) {
        .vehicle => |i| if (i >= arms.truck_base and i - arms.truck_base < samtruck.count) owners.trucks[i - arms.truck_base] else if (i < owners.cars.len) owners.cars[i] else net.none,
        .jet => |i| if (i < owners.jets.len) owners.jets[i] else net.none,
        .ship => |i| if (i < owners.ships.len) owners.ships[i] else net.none,
        else => net.none,
    };
    return if (slot == net.none) null else slot;
}

pub fn available(class: sortie.Class, kind: u8) bool {
    if (!battle.online()) return true;
    switch (class) {
        .car, .bike => return kind < shared.vehicle.count and shared.vehicle.specs[kind].open and owners.cars[kind] == net.none,
        .jet => return kind < air.count,
        .ship => for (&ships.ships, 0..) |*s, i| {
            if (s.active and @backingInt(s.kind) == kind and owners.ships[i] == net.none) return true;
        },
        .truck => for (&samtruck.trucks, 0..) |*t, i| {
            if (t.active and @backingInt(t.kind) == kind and owners.trucks[i] == net.none) return true;
        },
    }
    return false;
}

pub fn strike(t: shared.guided.Target, amount: f32) bool {
    const slot = pilotOf(t) orelse return false;
    if (arms.by == game.you and !game.friendly(slot) and amount < 1e5) link.hullHit(slot, amount, rides[slot].pos);
    return true;
}

fn destroy(g: *game.Game, d: net.Ride) void {
    const i = d.index;
    switch (d.kind) {
        net.RideKind.ground => if (i < g.vehicles.len) driving.wreckRemote(g, i),
        net.RideKind.fighter => if (i < air.crafts.len) air.wreckRemote(g, i),
        net.RideKind.ship => if (i < ships.count) {
            const s = &ships.ships[i];
            if (!s.alive()) return;
            s.hp = 0;
            s.wreck = shared.ship.wreck_time;
            s.ahead = 0;
            arms.fireball(g, s.pos, .{ .y = 6 }, 10);
        },
        net.RideKind.truck => if (i < samtruck.count) {
            const t = &samtruck.trucks[i];
            if (!t.alive()) return;
            t.hp = 0;
            t.wreck = shared.samtruck.wreck_time;
            t.speed = 0;
            arms.fireball(g, t.center(), .{ .y = 6 }, 6);
        },
        else => {},
    }
}

pub fn down(g: *game.Game) void {
    if (driving.seat) |i| driving.wreckRemote(g, i);
    if (air.seat) |i| air.wreckRemote(g, i);
    destroy(g, special());
    sortie.leaveAll();
    downcam.reset();
    wrecked = false;
    battle.me().* = .{ .stage = .out };
    battle.state.picking = !battle.auto;
    battle.state.go = battle.auto;
    battle.state.back = 0;
}

fn health(g: *game.Game, d: net.Ride, hp: u8) void {
    const f = @as(f32, @floatFromInt(hp)) / 100;
    const i = d.index;
    switch (d.kind) {
        net.RideKind.ground => if (i < g.vehicles.len and g.vehicles[i].alive()) {
            g.vehicles[i].hp = g.vehicles[i].spec().hp * f;
        },
        net.RideKind.fighter => if (i < air.crafts.len and air.crafts[i].alive()) {
            air.crafts[i].hp = air.crafts[i].spec().hp * f;
        },
        net.RideKind.ship => if (i < ships.count and ships.ships[i].alive()) {
            ships.ships[i].hp = ships.ships[i].spec().hp * f;
        },
        net.RideKind.truck => if (i < samtruck.count and samtruck.trucks[i].alive()) {
            samtruck.trucks[i].hp = shared.samtruck.max_hp * f;
        },
        else => {},
    }
}

fn roster(g: *game.Game, s: *const net.Snapshot) void {
    const st = &battle.state;
    battle.teams = s.mode.active();
    score = s.score;
    st.roster = .{ .teams = battle.teams };
    st.kills = @splat(0);
    st.deaths = @splat(0);
    var next: Owners = .{};
    var used: [net.max_slots]bool = @splat(false);
    for (s.ents[0..s.count]) |e| {
        if (e.slot >= net.max_slots) continue;
        const mine = e.slot == link.slot;
        const i = if (mine) game.you else e.slot;
        st.roster.standing[i] = true;
        st.roster.side[i] = if (battle.teams) shared.team.of(e.slot) else e.slot;
        st.roster.count += 1;
        st.kills[i] = e.kills;
        st.deaths[i] = e.deaths;
        if (e.flags & net.EntFlag.alive != 0) {
            if (!mine) {
                if (next.seat(e.ride)) |seat| seat.* = e.slot;
                rides[e.slot] = e.ride;
                used[e.slot] = true;
            }
            if (e.ride.valid() and !wrecked) health(g, e.ride, e.hp);
        } else if (!mine) destroy(g, rides[e.slot]);
    }
    for (&rides, 0..) |*d, i| {
        if (!used[i]) d.* = .{};
    }
    owners = next;
}

pub fn frame(g: *game.Game, dt: f32, latest: ?*const net.Snapshot, mine: net.Ride) void {
    const st = &battle.state;
    if (latest) |s| roster(g, s);
    st.ticks +%= 1;
    st.clock = @floatCast(@max(0, link.timeLeft()));
    st.finished = link.over();
    g.match_phase = if (st.finished) .results else .live;
    if (st.finished) return;

    // If two players picked the same free ride before the next snapshot,
    // the first accepted driver keeps it and the other can pick again.
    if (owners.seat(mine)) |owner| {
        if (owner.* != net.none) {
            sortie.leaveAll();
            st.picking = true;
            st.go = false;
            st.first = true;
        }
    }
    if (battle.me().stage == .out) st.back += dt;
    if (st.go and battle.wait() <= 0) {
        if (!available(sortie.choice.class, sortie.choice.kind)) {
            st.go = false;
            st.picking = true;
        } else if (sortie.deploy(g)) {
            st.picking = false;
            st.go = false;
            st.first = false;
            battle.me().* = .{ .stage = .ground };
            downcam.reset();
        }
    }
    if (!st.first and !st.picking) {
        battle.me().landed += dt;
        battle.scorch(g, dt);
    }
}

pub fn special() net.Ride {
    if (ships.seat) |i| {
        const s = &ships.ships[i];
        return .{ .kind = net.RideKind.ship, .index = @intCast(i), .flags = net.RideFlag.occupied, .pos = s.pos, .yaw = s.yaw, .pitch = s.trim, .roll = s.heel, .speed = s.ahead };
    }
    if (samtruck.seat) |i| {
        const t = &samtruck.trucks[i];
        return .{ .kind = net.RideKind.truck, .index = @intCast(i), .flags = net.RideFlag.occupied, .pos = t.pos, .yaw = t.yaw, .pitch = t.pitch, .roll = t.roll, .speed = t.speed, .steer = t.turret / std.math.pi, .gun = t.lift / 3 };
    }
    return .{};
}

pub fn applySpecial(d: net.Ride) void {
    if (!battle.online() or !d.valid()) return;
    if (d.kind == net.RideKind.ship and ships.seat != d.index) {
        const s = &ships.ships[d.index];
        if (!s.alive()) ships.reset(d.index);
        s.pos = d.pos;
        s.prev = d.pos;
        s.yaw = d.yaw;
        s.prev_yaw = d.yaw;
        s.trim = d.pitch;
        s.prev_trim = d.pitch;
        s.heel = d.roll;
        s.prev_heel = d.roll;
        s.ahead = d.speed;
    } else if (d.kind == net.RideKind.truck and samtruck.seat != d.index) {
        const t = &samtruck.trucks[d.index];
        if (!t.alive()) samtruck.reset(d.index);
        t.pos = d.pos;
        t.prev = d.pos;
        t.yaw = d.yaw;
        t.prev_yaw = d.yaw;
        t.pitch = d.pitch;
        t.roll = d.roll;
        t.speed = d.speed;
        t.turret = d.steer * std.math.pi;
        t.lift = d.gun * 3;
    }
}

var traced_at: f64 = 0;

pub fn trace(from: shared.math.Vec3, to: shared.math.Vec3) void {
    if (!battle.online()) return;
    const now = link.wallNow();
    if (now - traced_at < 0.1) return;
    traced_at = now;
    link.salvo(net.Salvo.tracer, 0, from, to.sub(from));
}

pub fn launch(m: shared.guided.Missile) void {
    const target: u16 = for (0..arms.target_count) |k| {
        if (shared.guided.same(m.target, arms.targetAt(k))) break @intCast(k);
    } else net.none;
    link.salvo(@backingInt(m.kind), target, m.pos, m.vel);
}

fn made(d: net.Ride, kind: shared.guided.Kind, e: net.Event, target: shared.guided.Target) shared.guided.Missile {
    const jetarms = @import("jetarms.zig");

    if (kind == .torpedo) return shared.guided.launch(kind, e.pos, e.vel, e.slot, target);

    const make = switch (d.kind) {
        net.RideKind.ground => shared.carguns.make,
        net.RideKind.fighter => if (kind == .air) jetarms.at_jets else jetarms.at_ground,
        net.RideKind.ship => if (kind == .air) shared.ship.make else shared.ship.strike,
        net.RideKind.truck => shared.samtruck.make,
        else => return shared.guided.launch(kind, e.pos, e.vel, e.slot, target),
    };

    return shared.guided.launchMade(kind, make, e.pos, e.vel, e.slot, target);
}

fn seatOf(d: net.Ride) shared.guided.Target {
    return switch (d.kind) {
        net.RideKind.ground => .{ .vehicle = d.index },
        net.RideKind.fighter => .{ .jet = d.index },
        net.RideKind.ship => .{ .ship = d.index },
        net.RideKind.truck => arms.truckTarget(d.index),
        else => .none,
    };
}

pub fn receive(g: *game.Game, e: net.Event) void {
    if (!battle.online() or e.slot >= net.max_slots) return;
    if (e.what == net.Salvo.tracer) {
        g.tracers.spawn(.{ .from = e.pos, .to = e.pos.add(e.vel), .life = 0.09 });
        return;
    }
    if (e.what == net.Salvo.flare) {
        const d = rides[e.slot];
        if (d.kind == net.RideKind.fighter and d.index < air.crafts.len) @import("jetarms.zig").scatter(g, d.index);
        return;
    }
    if (e.what > @backingInt(shared.guided.Kind.torpedo)) return;
    if (e.radius == shared.carguns.ground_event) {
        const source = seatOf(rides[e.slot]);
        if (source != .vehicle) return;
        const at: shared.guided.Target = if (e.what == @backingInt(shared.guided.Kind.surface) and e.id < ships.count)
            .{ .ship = @intCast(e.id) }
        else if (e.what == @backingInt(shared.guided.Kind.air) and e.id < air.crafts.len)
            .{ .jet = @intCast(e.id) }
        else
            return;
        var slots: [shared.carguns.ground_count]usize = undefined;
        var free: usize = 0;
        for (arms.shots.len / 2..arms.shots.len) |i| {
            if (arms.shots[i].m.active) continue;
            slots[free] = i;
            free += 1;
            if (free == slots.len) break;
        }
        if (free != slots.len) return;
        for (shared.carguns.groundBurst(e.pos, e.vel, e.slot, at), slots, 0..) |m, i, n| {
            arms.shots[i] = .{ .m = m, .from = source, .air_salvo = true };
            @import("smoketrail.zig").cut(i);
            if (source.vehicle < arms.truck_base)
                @import("carguns.zig").releaseSalvo(g, source.vehicle, i, n, true)
            else
                samtruck.releaseSalvo(source.vehicle - arms.truck_base, i, n);
        }
        return;
    }
    const volley = e.what == @backingInt(shared.guided.Kind.air) and e.radius >= 1 and e.radius <= shared.carguns.air_count;
    if (volley and e.id >= air.crafts.len) return;
    const target: shared.guided.Target = if (e.id < arms.target_count) arms.targetAt(e.id) else .none;
    // Preserve at least half of the existing missile pool for local weapons.
    for (arms.shots[arms.shots.len / 2 ..], arms.shots.len / 2..) |*shot, i| {
        if (shot.m.active) continue;
        const kind: shared.guided.Kind = @fromBackingInt(@intCast(e.what));

        const missile = if (volley)
            shared.guided.launchMade(.air, shared.carguns.air_make, e.pos, e.vel, e.slot, target)
        else
            made(rides[e.slot], kind, e, target);
        shot.* = .{ .m = missile, .from = seatOf(rides[e.slot]), .air_salvo = volley };
        @import("smoketrail.zig").cut(i);
        const source = rides[e.slot];
        if (source.kind == net.RideKind.ground and kind == .air) @import("carguns.zig").remoteRelease(g, source.index, i, if (volley) @intFromFloat(e.radius) else 0);
        return;
    }
}
