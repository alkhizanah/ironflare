const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const crews = @import("crews.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const terrain = shared.terrain;
const movement = shared.movement;
const vehicle = shared.vehicle;
const world = shared.world;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;
const you = game_mod.you;

pub const Class = enum { car, bike, jet, ship, truck };
pub const Choice = struct { class: Class = .car, kind: u8 = 0 };

const row_gap: f32 = 46;
const lane: f32 = 12;
const take_off: f32 = 390;
const ship_room: f32 = 600;

pub var choice: Choice = .{};

pub fn classOf(slot: usize) Class {
    return switch (slot) {
        0...2 => .jet,
        3, 4 => .truck,
        5, 6 => .ship,
        7, 10, 13 => .bike,
        else => .car,
    };
}

pub fn fromEnv() void {
    const text = std.mem.sliceTo(std.c.getenv("DF_BATTLERIDE") orelse return, 0);
    const cut = std.mem.indexOfScalar(u8, text, ':') orelse return;

    choice = .{ .class = std.meta.stringToEnum(Class, text[0..cut]) orelse return, .kind = std.fmt.parseInt(u8, text[cut + 1 ..], 10) catch 0 };
}

pub fn deploy(g: *Game) bool {
    if (!@import("battleonline.zig").available(choice.class, choice.kind)) return false;
    leaveAll();

    switch (choice.class) {
        .car, .bike => {
            const i: usize = choice.kind;

            if (crews.evict(g, .car, i)) |bot| battle.recall(bot);

            if (!putCar(g, i, true)) return false;

            g.respawn();
            driving.take(g, i);
        },
        .jet => {
            air.fetch(choice.kind);

            const i = putJet(g, choice.kind, true) orelse return false;

            g.respawn();
            air.enter(g, i);
        },
        .ship => {
            const i = shipFor(g) orelse return false;

            putShip(g, i, true);
            g.respawn();
            ships.board(g, i);
            g.yaw = ships.ships[i].yaw;
        },
        .truck => {
            const i = truckFor(g, choice.kind) orelse return false;

            putTruck(g, i, true);
            g.respawn();
            samtruck.enter(g, i);
        },
    }

    g.player.pos = whereNow(g);
    g.prev_pos = g.player.pos;

    return true;
}

fn whereNow(g: *const Game) Vec3 {
    if (driving.seat) |i| return g.vehicles[i].pos;
    if (air.seat) |i| return air.crafts[i].pos;
    if (ships.seat) |i| return ships.ships[i].pos.add(.{ .y = 1.4 });
    if (samtruck.seat) |i| return samtruck.trucks[i].pos.add(.{ .y = 1.2 });

    return g.player.pos;
}

pub fn leaveAll() void {
    air.seat = null;
    ships.seat = null;
    samtruck.seat = null;
    driving.seat = null;
}

pub fn enlist(g: *Game, bot: u8) bool {
    switch (classOf(bot)) {
        .jet => {
            const first: usize = @intFromFloat(g.rand() * (@as(f32, air.count) - 0.01));
            const kind: u8 = for (0..air.count) |n| {
                const k = (first + n) % air.count;

                if (air.ready(k)) break @intCast(k);
            } else return enlistCar(g, bot, .car);
            const i = putJet(g, kind, false) orelse return false;

            crews.board(g, .jet, i, bot);
        },
        .ship => {
            for ([_]usize{ 2, 0, 3, 1 }) |i| {
                if (i >= ships.count or !ships.ships[i].alive() or captains.manned(i) or ships.seat == i) continue;

                putShip(g, i, false);
                captains.board(g, i, bot);

                return true;
            }

            return enlistCar(g, bot, .car);
        },
        .truck => {
            for (samtruck.trucks, 0..) |t, i| {
                if (!t.alive() or crews.pilotOf(.truck, i) != null or samtruck.seat == i or near(g, t.pos, 200)) continue;

                putTruck(g, i, false);
                crews.board(g, .truck, i, bot);

                return true;
            }

            return enlistCar(g, bot, .car);
        },
        .car, .bike => |class| return enlistCar(g, bot, class),
    }

    return true;
}

fn enlistCar(g: *Game, bot: u8, class: Class) bool {
    const from: usize = @intFromFloat(g.rand() * (@as(f32, @floatFromInt(vehicle.count)) - 0.01));

    for (0..vehicle.count) |n| {
        const i = (from + n) % vehicle.count;
        const v = g.vehicles[i];

        if (!vehicle.specs[i].open or (vehicle.specs[i].class == .bike) != (class == .bike) or crews.pilotOf(.car, i) != null or driving.seat == i) continue;

        if (v.wreck < 1e8 and near(g, v.pos, 200) and v.alive()) continue;

        if (!putCar(g, i, false)) return false;

        crews.board(g, .car, i, bot);

        return true;
    }

    return false;
}

fn near(g: *const Game, at: Vec3, far: f32) bool {
    return !battle.holding() and at.sub(g.player.pos).flatLength() < far;
}

fn focus(g: *const Game) Vec3 {
    if (!battle.holding()) return g.player.pos;

    const m = shared.maps.battle.current() orelse return .{};
    const r = m.runway orelse return .{};

    return vec(r.x, r.y, r.z);
}

pub fn road(g: *Game, mine: bool, open: bool) ?shared.maps.battle.Spot {
    const m = shared.maps.battle.current() orelse return null;
    const all = m.cars();

    if (all.len == 0) return null;

    const home = focus(g);
    const start = battle.holding();
    var best: ?shared.maps.battle.Spot = null;
    var most: f32 = -1e9;

    for (0..36) |_| {
        var s = if (open) lane_at: {
            const r = &m.roads[@intFromFloat(g.rand() * (@as(f32, @floatFromInt(m.roads.len)) - 0.01))];
            const pts = r.points();

            if (pts.len < 2) continue;

            const n: usize = @intFromFloat(g.rand() * (@as(f32, @floatFromInt(pts.len - 1)) - 0.01));
            const to = pts[n + 1].sub(pts[n]);
            const p = pts[n].add(to.scale(0.5));

            break :lane_at shared.maps.battle.Spot{ .pos = vec(p.x, terrain.height(p.x, p.z), p.z), .yaw = std.math.atan2(to.x, to.z) };
        } else all[@intFromFloat(g.rand() * (@as(f32, @floatFromInt(all.len)) - 0.01))];
        var foe: f32 = 1e9;

        for (g.bots.items[0..you]) |b| {
            if (b.alive()) foe = @min(foe, b.body.pos.sub(s.pos).flatLength());
        }

        const away = s.pos.sub(home).flatLength();

        if (foe < 45 or (!mine and !start and away < 220)) continue;

        const score = if (mine) -@abs(@min(foe, 900) - 230) - away * @as(f32, if (start) 0.8 else 0.1) else -@abs(away - 380) - 50 * g.rand();

        if (score <= most) continue;

        if (crews.roadBlocked(s.pos, s.yaw, 11, 1.45)) {
            const back = s.yaw + std.math.pi;
            if (crews.roadBlocked(s.pos, back, 11, 1.45)) continue;
            s.yaw = back;
        }

        const risk = if (start) 0 else 170 * @as(f32, @floatFromInt(watchers(g, s.pos.add(.{ .y = 1.6 }), mine)));

        if (score - risk <= most) continue;

        most = score - risk;
        best = s;
    }

    return best;
}

const watch_far: f32 = 700;

fn foePos(g: *const Game, slot: usize, mine: bool) ?Vec3 {
    if (slot == you) return if (mine or g.dead > 0) null else g.player.pos;

    const b = &g.bots.items[slot];

    return if (b.alive()) b.body.pos else null;
}

fn watchers(g: *const Game, at: Vec3, mine: bool) usize {
    var n: usize = 0;

    for (0..you + 1) |k| {
        const p = (foePos(g, k, mine) orelse continue).add(.{ .y = 2 });

        if (p.distance(at) < watch_far and arms.sees(p, at)) n += 1;
    }

    return n;
}

fn nearestFoe(g: *const Game, at: Vec3, mine: bool) f32 {
    var far: f32 = 1e9;

    for (0..you + 1) |k| {
        if (foePos(g, k, mine)) |p| far = @min(far, p.distance(at));
    }

    return far;
}

fn putCar(g: *Game, i: usize, mine: bool) bool {
    for (0..5) |n| {
        const s = road(g, mine, n > 1) orelse return false;

        if (driving.set(g, i, s.pos, s.yaw)) return true;
    }

    return false;
}

fn putTruck(g: *Game, i: usize, mine: bool) void {
    for (0..16) |_| {
        const s = road(g, mine, true) orelse break;

        if (!shared.samtruck.free(world.pieces, s.pos, s.yaw)) continue;

        const blocked = for (g.vehicles) |v| {
            if (v.wreck < 1e8 and v.pos.sub(s.pos).flatLength() < 9) break true;
        } else false;

        if (blocked) continue;

        return samtruck.put(i, s.pos, s.yaw);
    }

    samtruck.reset(i);
}

fn putShip(g: *const Game, i: usize, mine: bool) void {
    ships.reset(i);

    const s = ships.ships[i];
    const out = s.pos.flatLength();
    const from = std.math.atan2(s.pos.x, s.pos.z);

    var best: ?shared.maps.battle.Spot = null;
    var most: f32 = -1e9;
    var found: usize = 0;

    search: for (0..22) |n| {
        for ([_]f32{ 0, 0.24, -0.24, 0.5, -0.5, 0.8, -0.8 }) |turn| {
            const dir = math.flatDir(from + turn);
            const at = dir.scale(out + 90 + 30 * @as(f32, @floatFromInt(n)));

            if (!clearSea(i, at, from + turn + std.math.pi)) continue;

            const room = @min(ship_room, nearestFoe(g, at, mine)) - 8 * @as(f32, @floatFromInt(n));

            if (room > most) {
                most = room;
                best = .{ .pos = at, .yaw = from + turn + std.math.pi };
            }

            found += 1;

            if (found > 8 or room > ship_room - 1) break :search;
        }
    }

    if (best) |b| ships.stationAt(i, b.pos, if (mine) openWater(i, b) else b.yaw);
}

fn openWater(i: usize, from: shared.maps.battle.Spot) f32 {
    const floor = ships.ships[i].spec().draft + 3;
    var best = from.yaw;
    var most: f32 = 0;

    for ([_]f32{ 0.6, -0.6, 0.9, -0.9, 1.2, -1.2, 1.5, -1.5 }) |turn| {
        const way = math.flatDir(from.yaw + turn);
        var run: f32 = 0;

        while (run < 1200) : (run += 40) {
            const p = from.pos.add(way.scale(run));

            if (ships.levelAt(p.x, p.z) - terrain.height(p.x, p.z) < floor) break;
        }

        const score = run - 160 * @abs(turn);

        if (score <= most) continue;

        most = score;
        best = from.yaw + turn;
    }

    return best;
}

fn clearSea(i: usize, at: Vec3, yaw: f32) bool {
    const floor = ships.ships[i].spec().draft + 4;

    for ([_]f32{ 120, 170, 220 }) |far| {
        const p = at.add(math.flatDir(yaw).scale(far));

        if (ships.levelAt(p.x, p.z) - terrain.height(p.x, p.z) < floor) return false;
    }

    for (ships.ships, 0..) |o, k| {
        if (k != i and o.active and o.pos.sub(at).flatLength() < 130) return false;
    }

    for (0..13) |n| {
        const p = if (n == 0) at else at.add(math.flatDir(@as(f32, @floatFromInt(n)) * std.math.tau / 12).scale(75));

        if (ships.levelAt(p.x, p.z) - terrain.height(p.x, p.z) < ships.ships[i].spec().draft + 5) return false;
        if (movement.raycast(world.pieces, at.add(.{ .y = 8 }), p.sub(at).add(.{ .y = 0.01 }).normalize(), 90) != null) return false;
    }

    return true;
}

fn putJet(_: *Game, kind: u8, mine: bool) ?usize {
    const m = shared.maps.battle.current() orelse return null;
    const r = m.runway orelse return null;
    const i = if (battle.online()) m.jets.len + game_mod.my_slot else for (air.crafts, 0..) |c, k| {
        if (k >= m.jets.len and !c.active) break k;
    } else for (air.crafts, 0..) |c, k| {
        if (k >= m.jets.len and crews.pilotOf(.jet, k) == null and air.seat != k and c.grounded) break k;
    } else return null;
    if (i >= air.crafts.len) return null;
    const along = math.flatDir(r.yaw);
    const side = vec(along.z, 0, -along.x);
    const rows: usize = @intFromFloat(@max(1, (r.length - take_off - 30) / row_gap));

    for (0..rows) |n| {
        if (!mine and n == 0) continue;

        for ([_]f32{ -lane, lane }) |x| {
            const at = vec(r.x, 0, r.z).add(along.scale(r.length * 0.5 - take_off - @as(f32, @floatFromInt(n)) * row_gap)).add(side.scale(x));
            const taken = for (air.crafts, 0..) |c, k| {
                if (k != i and c.active and c.grounded and c.pos.sub(at).flatLength() < 21) break true;
            } else false;

            if (taken and !(mine and n + 1 == rows and x > 0)) continue;

            air.stand(i, kind, at.x, at.z, r.yaw);

            return i;
        }
    }

    return null;
}

fn shipFor(g: *Game) ?usize {
    var held: ?usize = null;

    for (ships.ships, 0..) |s, i| {
        if (@backingInt(s.kind) != choice.kind or !s.active) continue;
        if (@import("battleonline.zig").pilotOf(.{ .ship = @intCast(i) }) != null) continue;

        if (s.alive() and !captains.manned(i)) return i;

        if (held == null) held = i;
    }

    const i = held orelse return null;

    if (captains.evict(g, i)) |bot| battle.recall(bot);

    return i;
}

fn truckFor(g: *Game, kind: u8) ?usize {
    for (samtruck.trucks, 0..) |t, i| {
        if (t.active and @backingInt(t.kind) == kind and crews.pilotOf(.truck, i) == null and @import("battleonline.zig").pilotOf(arms.truckTarget(i)) == null) return i;
    }

    for (samtruck.trucks, 0..) |t, i| {
        if (!t.active or @backingInt(t.kind) != kind or @import("battleonline.zig").pilotOf(arms.truckTarget(i)) != null) continue;

        if (crews.evict(g, .truck, i)) |bot| battle.recall(bot);

        return i;
    }

    return null;
}
