const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const carguns = @import("carguns.zig");
const rails = @import("rails.zig");
const battle = @import("battle.zig");
const game_mod = @import("game.zig");
const jobs = @import("jobs.zig");
const crews = @import("crews.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const sortie = @import("sortie.zig");
const lava = @import("lava.zig");
const c = std.c;

const rules = shared.battle;
const terrain = shared.terrain;
const world = shared.world;
const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;

const gpa = std.heap.page_allocator;
const dt: f32 = 1.0 / 60.0;

fn clock() f64 {
    var ts: c.timespec = undefined;

    _ = c.clock_gettime(c.CLOCK.THREAD_CPUTIME_ID, &ts);

    return @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) * 1e-9;
}

fn load(map: terrain.Map) void {
    terrain.current = map;
    terrain.configure();
    world.reset(gpa);
    world.build(gpa);
    @import("wallfit.zig").fit();
    shared.grid.reset();
    battle.survey();
}

fn prepare(g: *Game, seed: u64) void {
    battle.state = .{};
    g.* = Game.init(seed);
    g.parkVehicles();
}

fn number(name: [*:0]const u8, fallback: usize) usize {
    const raw = c.getenv(name) orelse return fallback;

    return std.fmt.parseInt(usize, std.mem.sliceTo(raw, 0), 10) catch fallback;
}

fn where(g: *const Game, i: usize) Vec3 {
    return if (i == game_mod.you) g.player.pos else g.bots.items[i].body.pos;
}

fn rideName(i: usize) [:0]const u8 {
    if (i == game_mod.you) return @tagName(sortie.choice.class);

    return @tagName(sortie.classOf(i));
}

test "battle matches end with a winner" {
    const matches = number("DF_BATTLESIM", 1);
    const from = number("DF_BATTLESEED", 1);
    const log = number("DF_BATTLELOG", 0);

    jobs.enabled = false;
    battle.on = true;
    battle.auto = true;
    samtruck.bare = true;
    air.bare = true;
    @import("battleplay.zig").on = c.getenv("DF_BATTLEPLAY") != null;
    battle.teams = c.getenv("DF_BATTLETEAMS") != null;
    game_mod.team_mode = .ffa;

    defer {
        battle.on = false;
        battle.auto = false;
        battle.teams = false;
        samtruck.bare = false;
        air.bare = false;
    }

    const selected = if (c.getenv("DF_BATTLEMAP")) |name| terrain.selected(std.mem.sliceTo(name, 0)) orelse return error.UnknownMap else terrain.Map.battle_island;
    if (shared.maps.battle.get(selected) == null) return error.UnknownMap;
    load(selected);
    battle.guard_time = @floatFromInt(number("DF_GUARD", 3));

    for (0..matches) |seed| {
        const g = try gpa.create(Game);
        defer gpa.destroy(g);

        prepare(g, from + seed * 7919);

        var tick: u32 = 0;
        var cost: f64 = 0;
        var worst: f64 = 0;
        var moved: [rules.fighters]f32 = @splat(0);
        var idle: [rules.fighters]f32 = @splat(0);
        var last: [rules.fighters]Vec3 = @splat(.{});
        var life: [rules.fighters]f32 = @splat(-1);
        var lives: [5]f32 = @splat(0);
        var ended: [5]f32 = @splat(0);
        var early: [5]f32 = @splat(0);
        var burnt: u32 = 0;

        while (tick < 60 * 900 and g.match_phase != .results) : (tick += 1) {
            var con: game_mod.Controls = .{};

            battle.drive(g, &con, dt);

            const start = clock();
            const seen = g.view();

            if (air.flying()) _ = air.smooth(seen, dt) else if (driving.driving()) _ = driving.smooth(seen, dt);

            g.simulate(dt, con);
            g.update(dt, con, seen);

            const spent = clock() - start;

            for (0..rules.fighters) |i| {
                const up = battle.state.souls[i].stage == .ground;

                if (up and !battle.holding()) life[i] = @max(0, life[i]) + dt;
                if (up or life[i] < 0) continue;

                const class = @backingInt(if (i == game_mod.you) sortie.choice.class else sortie.classOf(i));

                lives[class] += life[i];
                ended[class] += 1;
                early[class] += @floatFromInt(@intFromBool(life[i] < 8));
                life[i] = -1;
            }

            cost += spent;
            worst = @max(worst, spent);

            if (tick % 60 != 0) continue;

            for (0..rules.fighters) |i| {
                const at = where(g, i);
                const step = at.sub(last[i]).flatLength();

                if (battle.state.souls[i].stage == .ground and !battle.holding()) {
                    burnt += @intFromBool(lava.touches(at.sub(.{ .y = 1.2 })));
                    if (step < 1) idle[i] += 1;
                    if (step < 150) moved[i] += step;
                }

                last[i] = at;
            }

            if (log == 0 or tick % (60 * log) != 0) continue;

            std.debug.print("{d}s\n", .{tick / 60});

            for (0..rules.fighters) |i| std.debug.print("  {d:>2} {s:<5} {s:<7} at {d:>5.0} {d:>4.0} {d:>5.0} {s}\n", .{ i, rideName(i), @tagName(battle.state.souls[i].stage), last[i].x, last[i].y, last[i].z, if (i < game_mod.you) crews.note(i) else "" });
        }

        std.debug.print("match {d}: {d} s, {d:.2} ms a tick, worst {d:.1} ms, place {d}, in lava {d} s\n", .{ seed, tick / 60, cost * 1000 / @as(f64, @floatFromInt(@max(1, tick))), worst * 1000, battle.placing(), burnt });

        for (std.enums.values(sortie.Class), 0..) |class, k| {
            if (ended[k] > 0) std.debug.print("  LIFE {s:<5} ended {d:>3}, mean {d:>5.1} s, under 8 s {d:>2}\n", .{ @tagName(class), ended[k], lives[k] / ended[k], early[k] });
        }

        for (0..rules.fighters) |i| std.debug.print("  {d:>2} {s:<5} kills {d:>2} deaths {d:>2} travelled {d:>6.0} m still {d:>4.0} s\n", .{ i, rideName(i), battle.state.kills[i], battle.state.deaths[i], moved[i], idle[i] });

        try std.testing.expect(g.match_phase == .results);
    }
}

test "battle matches: lava wrecks whoever drives into it" {
    jobs.enabled = false;
    battle.on = true;
    battle.auto = true;
    samtruck.bare = true;
    game_mod.team_mode = .ffa;

    defer {
        battle.on = false;
        battle.auto = false;
        samtruck.bare = false;
    }

    load(.battle_volcano);

    const g = try gpa.create(Game);
    defer gpa.destroy(g);

    prepare(g, 5);

    for (0..60 * 30) |_| {
        var con: game_mod.Controls = .{};

        battle.drive(g, &con, dt);
        g.simulate(dt, con);
        g.update(dt, con, g.view());

        if (!battle.holding()) break;
    }

    try std.testing.expect(driving.seat != null);

    const pool = shared.maps.battle_volcano.lava.pool;
    const mine = driving.seat.?;
    const other: usize = for (0..g.vehicles.len) |i| {
        if (crews.pilotOf(.car, i) != null) break i;
    } else return error.NoDriver;

    for (0..60 * 8) |_| {
        for ([_]usize{ mine, other }, 0..) |i, n| {
            if (g.vehicles[i].alive()) g.vehicles[i].pos = .{ .x = pool.x + 12 * @as(f32, @floatFromInt(n)), .y = pool.y, .z = pool.z };
        }

        g.simulate(dt, .{});
        g.update(dt, .{}, g.view());
    }

    try std.testing.expect(battle.state.deaths[game_mod.you] == 1);
    try std.testing.expect(!g.vehicles[other].alive() or crews.pilotOf(.car, other) == null);
}

fn buriedAt(p: Vec3) f32 {
    return terrain.height(p.x, p.z) - p.y;
}

test "battle matches keep wheels and tracks above side slopes and crests" {
    const vehicle = shared.vehicle;
    const art = @import("vehicleart.zig");
    const truck = shared.samtruck;
    const Basis = @import("mesh.zig").Basis;

    for ([_]terrain.Map{ .battle_island, .battle_volcano }) |map| {
        load(map);
        var worst: [5]f32 = @splat(0);
        var banked: usize = 0;
        for (world.vehicle_spots, 0..) |spot, index| {
            if (index % 3 != 0) continue;
            const yaw = spot.yaw + 0.8;
            const at = spot.pos.add(shared.math.flatDir(spot.yaw + std.math.pi / 2.0).scale(5));
            for ([_]u8{ 0, 13, 25 }, 0..) |kind, k| {
                var v = vehicle.spawn(kind, at, yaw);
                v.occupied = true;
                vehicle.settle(&v, world.pieces);
                if (@abs(v.ground_roll) > 0.035) banked += 1;
                v.speed = 12;
                for (0..10) |_| {
                    if (v.grounded) {
                        var level = v;
                        level.roll = v.ground_roll;
                        level.pitch = v.ground_pitch;
                        level.lean = 0;
                        level.wheelie = 0;
                        const basis = art.bodyBasis(level);
                        worst[k] = @max(worst[k], buriedAt(v.pos));
                        for (vehicle.axles[kind]) |axle| for ([_]f32{ -1, 1 }) |side| {
                            const foot = v.pos.add(basis.z.scale(axle.z)).add(basis.x.scale(side * axle.x));
                            worst[k] = @max(worst[k], buriedAt(foot));
                        };
                    }
                    vehicle.step(&v, .{ .throttle = 1 }, world.pieces, dt);
                }
            }
            for ([_]truck.Kind{ .battle_tank, .strela }, 3..) |kind, k| {
                var t = truck.spawnKind(kind, at, yaw);
                truck.settle(&t, world.pieces);
                t.speed = 10;
                for (0..10) |_| {
                    if (t.fall == 0) {
                        const b = arms.tipped(Basis.yawed(t.yaw), t.pitch + t.nod);
                        const basis = art.rotateBasis(b, b.z, t.roll);
                        worst[k] = @max(worst[k], buriedAt(t.pos));
                        for (kind.contacts()) |axle| for ([_]f32{ -1, 1 }) |side| {
                            const foot = t.pos.add(basis.z.scale(axle)).add(basis.x.scale(side * kind.wheelSide()));
                            worst[k] = @max(worst[k], buriedAt(foot));
                        };
                    }
                    truck.drive(&t, .{ .throttle = 1 }, world.pieces, dt);
                }
            }
        }
        std.debug.print("{s} banks {d}, worst penetration car, bike, buggy, tank, Strela {any}\n", .{ @tagName(map), banked, worst });
        try std.testing.expect(banked > 0);
        for (worst) |depth| try std.testing.expect(depth < 0.002);
    }
}

test "a car scrapes along every slanted island wall without stopping" {
    load(.battle_island);
    try std.testing.expect(try scrapeIslandWalls() > 0);

    world.reset(gpa);
    defer world.reset(gpa);

    const island = shared.maps.battle_island;
    const wall = shared.maps.api.Kit(island.plants.K).of(.wall);
    var fixture: world.Builder = .{ .gpa = gpa };

    for (0..4) |quadrant| {
        const z = island.runway.z + (@as(f32, @floatFromInt(quadrant)) - 1.5) * 20;
        const base = @as(f32, @floatFromInt(quadrant)) * std.math.pi / 2;

        for (0..20) |i| {
            const x = island.runway.x + (@as(f32, @floatFromInt(i)) - 9.5) * 20;
            const yaw = base + 0.22 + @as(f32, @floatFromInt(i)) * 0.059;

            fixture.put(wall, x, z, yaw, 1);
        }
    }

    world.placements = try fixture.placed.toOwnedSlice(gpa);
    world.pieces = try fixture.solids.toOwnedSlice(gpa);
    @import("wallfit.zig").fit();

    const walls = try scrapeIslandWalls();
    try std.testing.expect(walls > 20);
    try std.testing.expectEqual(80, walls);
}

fn scrapeIslandWalls() !usize {
    const vehicle = shared.vehicle;
    var walls: usize = 0;
    var kept: usize = 0;
    var slow: usize = 0;
    var total: f32 = 0;

    vehicle.seated = true;
    defer vehicle.seated = false;

    for (world.placements) |pl| {
        const info = shared.props.info(pl.kind);

        if (std.mem.indexOf(u8, info.file, "swall") == null or @min(@abs(@cos(pl.yaw)), @abs(@sin(pl.yaw))) < 0.2) continue;

        const along = Vec3{ .x = @cos(pl.yaw), .z = -@sin(pl.yaw) };
        const out = Vec3{ .x = @sin(pl.yaw), .z = @cos(pl.yaw) };
        const from = pl.pos.add(out.scale(2.6)).sub(along.scale(4));
        const at = Vec3{ .x = from.x, .y = terrain.height(from.x, from.z), .z = from.z };
        const heading = along.scale(0.97).sub(out.scale(0.24));

        var v = vehicle.spawn(if (walls % 2 == 0) 13 else 7, at, std.math.atan2(heading.x, heading.z));

        if (!vehicle.fits(v, world.pieces)) continue;

        vehicle.settle(&v, world.pieces);
        v.speed = 22;
        walls += 1;

        var least: f32 = 99;

        for (0..30) |_| {
            vehicle.step(&v, .{ .throttle = 1 }, world.pieces, dt);
            least = @min(least, @abs(v.speed));
        }

        total += least;

        if (least > 13) kept += 1;
        if (least < 4) slow += 1;
    }

    std.debug.print("walls {d}, kept speed {d}, near stop {d}, mean slowest {d:.1} m/s\n", .{ walls, kept, slow, total / @as(f32, @floatFromInt(@max(1, walls))) });
    try std.testing.expect(kept * 10 > walls * 7);
    return walls;
}

test "steering frees a car or bike pressed into any slanted island wall" {
    const vehicle = shared.vehicle;

    load(.battle_island);

    var tries: usize = 0;
    var stuck: usize = 0;
    var alone: usize = 0;

    vehicle.seated = true;
    defer vehicle.seated = false;

    for (world.placements) |pl| {
        if (std.mem.indexOf(u8, shared.props.info(pl.kind).file, "swall") == null) continue;

        for ([_]u8{ 13, 7 }) |kind| for ([_]f32{ -0.5, 0, 0.5 }) |angle| {
            const out = shared.math.flatDir(pl.yaw + angle);
            const from = pl.pos.add(out.scale(5));
            const at = Vec3{ .x = from.x, .y = terrain.height(from.x, from.z), .z = from.z };
            var v = vehicle.spawn(kind, at, pl.yaw + angle + std.math.pi);

            if (!vehicle.fits(v, world.pieces)) continue;

            vehicle.settle(&v, world.pieces);
            v.speed = 12;

            for (0..120) |_| vehicle.step(&v, .{ .throttle = 1 }, world.pieces, dt);

            const held = v.pos;
            var best: f32 = 0;

            for ([_]f32{ -1, 0, 1 }, 0..) |steer, k| {
                var w = v;
                var far: f32 = 0;

                for (0..240) |_| {
                    vehicle.step(&w, .{ .throttle = 1, .steer = steer }, world.pieces, dt);
                    far = @max(far, w.pos.sub(held).flatLength());
                }

                best = @max(best, far);

                if (k == 1 and far < 3) alone += 1;
            }

            tries += 1;

            if (best < 3) stuck += 1;
        };
    }

    std.debug.print("pressed {d}, still stuck {d}, stuck on throttle alone {d}\n", .{ tries, stuck, alone });
    try std.testing.expect(tries > 100);
    try std.testing.expect(stuck * 100 < tries * 3);
}

test "a brush at speed never spins a car or bike on any slanted island wall" {
    const vehicle = shared.vehicle;

    load(.battle_island);

    vehicle.seated = true;
    defer vehicle.seated = false;

    var brushes: usize = 0;
    var spun: usize = 0;
    var most: f32 = 0;
    var quickest: f32 = 0;

    for (world.placements) |pl| {
        if (std.mem.indexOf(u8, shared.props.info(pl.kind).file, "swall") == null) continue;

        for ([_]u8{ 13, 7 }) |kind| for ([_]f32{ 0, std.math.pi }) |flip| for ([_]f32{ -0.45, -0.25, -0.12, 0.12, 0.25, 0.45 }) |angle| {
            const face = pl.yaw + flip;
            const way = face + std.math.pi / 2.0 + angle;
            const from = pl.pos.add(shared.math.flatDir(face).scale(2.2)).sub(shared.math.flatDir(way).scale(5));
            const at = Vec3{ .x = from.x, .y = terrain.height(from.x, from.z), .z = from.z };
            var v = vehicle.spawn(kind, at, way);

            if (!vehicle.fits(v, world.pieces)) continue;

            vehicle.settle(&v, world.pieces);
            v.speed = 22;

            var last = v.yaw;
            var turned: f32 = 0;
            var far: f32 = 0;

            for (0..90) |_| {
                vehicle.step(&v, .{ .throttle = 1 }, world.pieces, dt);

                const change = std.math.atan2(@sin(v.yaw - last), @cos(v.yaw - last));

                last = v.yaw;

                if (@abs(v.speed) < 5) continue;

                turned += change;
                far = @max(far, @abs(turned));
                quickest = @max(quickest, @abs(change) / dt);
            }

            brushes += 1;
            most = @max(most, far);

            if (far > 1.2) spun += 1;
        };
    }

    std.debug.print("brushes {d}, turned over 70 degrees {d}, most {d:.2} rad, quickest {d:.2} rad/s\n", .{ brushes, spun, most, quickest });
    try std.testing.expect(brushes > 100);
    try std.testing.expectEqual(0, spun);
    try std.testing.expect(quickest < 12);
}

fn coast(g: *Game) void {
    const con: game_mod.Controls = .{};

    g.simulate(dt, con);
    g.update(dt, con, g.view());
}

test "a fresh start takes no damage for three seconds or until the first shot" {
    jobs.enabled = false;
    battle.on = true;
    air.bare = true;
    samtruck.bare = true;

    defer {
        jobs.enabled = true;
        battle.on = false;
        air.bare = false;
        samtruck.bare = false;
    }

    load(.battle_island);
    sortie.choice = .{ .class = .car, .kind = 0 };

    const g = try gpa.create(Game);
    defer gpa.destroy(g);

    prepare(g, 5);
    for (g.vehicles, carguns.racks) |v, rack| {
        const expected = shared.carguns.full(v.kind);
        try std.testing.expectEqual(expected.rounds, rack.rounds);
        try std.testing.expectEqual(expected.right_barrel, rack.right_barrel);
        try std.testing.expect(rack.loaded());
    }
    battle.auto = true;
    defer battle.auto = false;

    coast(g);

    while (battle.holding()) coast(g);

    const i = driving.seat.?;
    const full = g.vehicles[i].hp;
    const own: shared.guided.Target = .{ .vehicle = @intCast(i) };

    try std.testing.expect(battle.protected(game_mod.you));
    try std.testing.expect(arms.targetPos(g, own) == null);

    driving.damage(g, i, 100, g.vehicles[i].pos);
    try std.testing.expectEqual(full, g.vehicles[i].hp);

    battle.fired(game_mod.you);
    try std.testing.expect(arms.targetPos(g, own) != null);

    driving.damage(g, i, 100, g.vehicles[i].pos);
    try std.testing.expect(g.vehicles[i].hp < full);

    battle.protect(game_mod.you);

    for (0..185) |_| coast(g);

    try std.testing.expect(!battle.protected(game_mod.you));
}

test "a fresh start ends with the bazooka and stops enemy rockets" {
    jobs.enabled = false;
    battle.on = true;
    air.bare = true;
    samtruck.bare = true;

    defer {
        jobs.enabled = true;
        battle.on = false;
        air.bare = false;
        samtruck.bare = false;
    }

    load(.battle_island);
    sortie.choice = .{ .class = .car, .kind = 0 };

    const g = try gpa.create(Game);
    defer gpa.destroy(g);

    prepare(g, 5);
    battle.auto = true;
    defer battle.auto = false;

    coast(g);

    while (battle.holding()) coast(g);

    const i = driving.seat.?;
    const full = g.vehicles[i].hp;
    const up: Vec3 = .{ .y = 1 };

    try std.testing.expect(battle.protected(game_mod.you));

    const side = g.vehicles[i].right();

    for ([_]bool{ true, false }) |safe| {
        if (safe) battle.protect(game_mod.you) else battle.fired(game_mod.you);

        const before = g.vehicles[i];
        const aim = before.center();
        const m = shared.guided.launchMade(.air, shared.carguns.shell, aim.add(side.scale(6)), side.scale(-shared.carguns.shell_speed), 3, .none);
        const k = arms.launchAs(m, shared.carguns.shell_damage, .none).?;

        arms.shots[k].rocket = true;

        var push: f32 = 0;

        for (0..12) |_| {
            coast(g);
            push = @max(push, @abs(g.vehicles[i].side) + @abs(g.vehicles[i].speed));
        }

        try std.testing.expect(!arms.shots[k].m.active);

        if (safe) {
            try std.testing.expectEqual(full, g.vehicles[i].hp);
            try std.testing.expect(push < 0.5);
            try std.testing.expect(battle.protected(game_mod.you));
        } else {
            try std.testing.expect(g.vehicles[i].hp < full);
            try std.testing.expect(push > 0.5 or !g.vehicles[i].alive());
        }
    }

    g.vehicles[i].hp = full;
    battle.protect(game_mod.you);

    try std.testing.expect(carguns.rocketFor(g, i, game_mod.you, g.vehicles[i].forward().add(up.scale(0.3))));
    try std.testing.expect(!battle.protected(game_mod.you));
}

test "a fresh start vehicle fires one simultaneous volley at a hostile jet or ship" {
    const aa = @import("battleaa.zig");
    jobs.enabled = false;
    battle.on = true;
    battle.auto = true;
    air.bare = true;
    samtruck.bare = true;
    defer {
        jobs.enabled = true;
        battle.on = false;
        battle.auto = false;
        air.bare = false;
        samtruck.bare = false;
        aa.reset();
    }
    load(.battle_island);
    sortie.choice = .{ .class = .car, .kind = 0 };
    const g = try gpa.create(Game);
    defer gpa.destroy(g);
    prepare(g, 5);
    coast(g);
    while (battle.holding()) coast(g);
    const i = driving.seat.?;
    const rack = &carguns.racks[i];
    const rounds = rack.rounds;
    const barrel = rack.right_barrel;
    g.yaw = 0;
    g.pitch = 0.3;
    g.vehicles[i].pos.y = 500;
    for (&air.crafts) |*craft| craft.active = false;
    const target = &air.crafts[0];
    target.* = .{ .kind = 0, .active = true, .hp = 100, .pos = g.vehicles[i].pos.add(shared.math.lookDir(g.yaw, g.pitch).scale(350)) };
    crews.board(g, .jet, 0, 0);
    battle.state.roster.side[game_mod.you] = 0;
    battle.state.roster.side[0] = 0;
    try std.testing.expect(!aa.hostile(0));
    target.grounded = false;
    try std.testing.expect(!aa.hostile(0));
    battle.state.roster.side[0] = 1;
    battle.protect(0);
    try std.testing.expect(!aa.hostile(0));
    battle.fired(0);
    try std.testing.expect(aa.hostile(0));
    arms.shots = @splat(.{});
    var input: game_mod.Controls = .{};
    for (0..32) |_| aa.route(g, dt, &input);
    try std.testing.expect(aa.tracking());
    for (arms.shots[3..]) |*shot| shot.m.active = true;
    input = .{ .fire_pressed = true };
    aa.route(g, dt, &input);
    try std.testing.expect(rack.rounds == rounds and !arms.shots[0].m.active);
    arms.shots = @splat(.{});
    input = .{};
    aa.route(g, dt, &input);
    for (0..50) |frame| {
        input = .{ .fire_down = true, .aim = true };
        aa.route(g, dt, &input);
        try std.testing.expect(!input.fire_down and !input.aim);
        if (frame == 0) {
            try std.testing.expect(rack.salvo);
            for (arms.shots[0..shared.carguns.ground_count], 0..) |shot, n| {
                try std.testing.expect(shot.m.active and shot.m.lived == 0 and shot.rail != null);
                try std.testing.expectEqual(n % 2 == 1, shot.right_rail);
                try std.testing.expectEqual(n >= 2, shot.reserve_rail);
                for (arms.shots[0..n]) |other| try std.testing.expect(shot.root.distance(other.root) > 0.1);
            }
        }
    }
    var count: usize = 0;
    var damage: f32 = 0;
    for (arms.shots) |s| {
        if (!s.m.active) continue;
        try std.testing.expect(s.air_salvo and s.m.target == .jet and s.m.target.jet == 0);
        count += 1;
        damage += s.damage;
    }
    try std.testing.expectEqual(@as(usize, shared.carguns.ground_count), count);
    try std.testing.expectApproxEqAbs(@as(f32, 0.96), arms.shots[0].m.pos.distance(arms.shots[1].m.pos), 0.001);
    try std.testing.expectApproxEqAbs(shared.carguns.damage, damage, 0.001);
    try std.testing.expectEqual(rounds - 1, rack.rounds);
    try std.testing.expectEqual(barrel, rack.right_barrel);
    try std.testing.expect(rack.loaded());
    target.hp = 2000;
    for (0..180) |_| arms.carry(g, dt);
    try std.testing.expectApproxEqAbs(2000 - shared.carguns.damage, target.hp, 0.001);
    aa.reset();
    target.grounded = true;
    input = .{ .fire_pressed = true, .fire_down = true };
    aa.route(g, dt, &input);
    try std.testing.expect(input.fire_pressed and input.fire_down);

    target.grounded = false;
    const pos = g.vehicles[i].pos;
    const ships = @import("ships.zig");
    defer {
        air.seat = null;
        samtruck.seat = null;
        ships.seat = null;
        driving.seat = null;
    }

    const bike: u8 = for (shared.vehicle.specs, 0..) |spec, k| {
        if (spec.class == .bike) break @intCast(k);
    } else unreachable;
    carguns.park(g);
    try testCarMissiles(g, i, bike);
    carguns.park(g);
    for ([_]u8{ 0, bike }) |kind| {
        const vehicle = shared.vehicle.spawn(kind, pos, 0);
        rack.* = shared.carguns.full(kind);
        rack.rounds = 0;
        var first: Vec3 = .{};
        for (0..8) |n| {
            arms.shots = @splat(.{});
            g.vehicles[i] = vehicle;
            try std.testing.expect(carguns.rocketFor(g, i, game_mod.you, vehicle.forward()));
            try std.testing.expect(!carguns.rocketFor(g, i, game_mod.you, vehicle.forward()));
            try std.testing.expect(arms.shots[0].rocket and !arms.shots[1].m.active);
            if (n == 0) first = arms.shots[0].m.pos;
            const offset: f32 = if (kind == bike or n % 2 == 0) 0 else 2 * (rails.spread + rails.bore(true, true).x);
            try std.testing.expectEqual(kind != bike, arms.shots[0].staggered);
            try std.testing.expectApproxEqAbs(offset, first.distance(arms.shots[0].m.pos), 0.001);
            carguns.clock(i, shared.carguns.kindOf(kind), shared.carguns.shell_gap);
            try std.testing.expectEqual(@as(u8, 0), rack.rounds);
        }
    }
    g.vehicles[i] = shared.vehicle.spawn(bike, pos, 0);
    rack.* = shared.carguns.full(bike);
    try testAirTrigger(g, &rack.rounds, shared.carguns.damage);
    try std.testing.expect(rack.salvo and rack.rounds == 0);
    carguns.clock(i, shared.carguns.bike, 5.7);
    const wait = rack.missileWait(shared.carguns.bike);
    try std.testing.expect(rails.feed(wait, false) > rails.feed(wait, true) and rails.feed(wait, true) > 0);
    carguns.clock(i, shared.carguns.bike, 0.31);
    try std.testing.expect(!rack.salvo and rack.ready());
    arms.shots = @splat(.{});
    ships.ships[0] = shared.ship.spawn(.patrol, pos.add(.{ .z = 200 }), 0);
    @import("captains.zig").board(g, 0, 0);
    battle.fired(0);
    aa.reset();
    g.pitch = 0;
    for (0..40) |_| {
        input = .{ .aim = true };
        aa.route(g, dt, &input);
    }
    try std.testing.expect(aa.locked());
    g.pitch = 0.3;
    for (arms.shots[0..4], 0..) |shot, n| {
        try std.testing.expect(shot.m.active and shot.m.target == .ship and shot.kind == .bike);
        try std.testing.expectEqual(n >= 2, shot.reserve_rail);
        for (arms.shots[0..n]) |other| try std.testing.expect(shot.root.distance(other.root) > 0.1);
    }
    try std.testing.expect(!arms.shots[4].m.active);
    ships.ships[0] = .{};
    driving.seat = null;

    samtruck.seat = 0;
    const t = &samtruck.trucks[0];
    t.* = shared.samtruck.spawnKind(.battle_tank, pos, 0);
    try testAirTrigger(g, &t.rounds, shared.carguns.shell_jet);
    t.* = shared.samtruck.spawnKind(.strela, pos, 0);
    t.parked = 10;
    try testAirTrigger(g, &t.rounds, shared.samtruck.damage);
    samtruck.seat = null;

    ships.seat = 0;
    for ([_]shared.ship.Kind{ .patrol, .frigate }) |kind| {
        ships.ships[0] = shared.ship.spawn(kind, pos, 0);
        try testAirTrigger(g, &ships.ships[0].missiles, shared.ship.missile_damage);
    }
    ships.seat = null;

    air.seat = 1;
    air.crafts[1] = .{ .kind = 0, .active = true, .hp = 100, .pos = pos, .pitch = g.pitch, .grounded = false, .missiles = 4 };
    try testAirTrigger(g, &air.crafts[1].missiles, 1100);
}

fn testCarMissiles(g: *Game, i: usize, bike: u8) !void {
    const guns = shared.carguns;
    const rack = &carguns.racks[i];
    const car = shared.vehicle.spawn(0, g.vehicles[i].pos, 0);
    const from: shared.guided.Target = .{ .vehicle = @intCast(i) };
    const way = car.forward();
    // A cross-slope formerly pushed a downhill shot high and sideways.
    const look = shared.math.lookDir(0.24, -0.31);
    const ship = car.pos.add(look.scale(372));
    for ([_]f32{ -0.68, 0.68 }) |bank| {
        var tilted = car;
        tilted.roll = bank;
        tilted.pitch = 0.74;
        g.vehicles[i] = tilted;
        rack.* = guns.full(tilted.kind);
        for (0..2) |side| {
            const muzzle = carguns.bazookaBore(tilted, i);
            arms.shots = @splat(.{});
            try std.testing.expect(carguns.rocketFor(g, i, game_mod.you, carguns.converged(muzzle, ship, look)));
            const shot = arms.shots[0];
            try std.testing.expect(shot.m.vel.normalize().cross(ship.sub(shot.m.pos)).length() < 0.002);
            try std.testing.expect(shot.staggered);
            try std.testing.expect(shot.root.add(shot.rail.?.scale(rails.tail)).distance(muzzle) < 0.001);
            try std.testing.expectEqual(side == 0, rack.right_barrel);
            carguns.clock(i, guns.car, guns.shell_gap);
        }
    }
    g.vehicles[i] = car;
    // A spectator must see the same physical rail as the driver, even
    // when the turret axis no longer separates the left and right fenders.
    for ([_]f32{ -1.57, 1.57 }) |turn| {
        for ([_]bool{ false, true }) |right| {
            rack.* = guns.full(car.kind);
            rack.turn = turn;
            rack.right_barrel = right;
            const muzzle = carguns.bazookaBore(car, i);
            arms.shots = @splat(.{});
            const dir = carguns.liveRail(g, i, 1, right, true).?.dir;
            try std.testing.expect(carguns.rocketFor(g, i, game_mod.you, dir));
            rack.* = guns.full(car.kind);
            rack.turn = turn;
            arms.shots[0].right_rail = !right;
            carguns.remoteRelease(g, i, 0, 0);
            const s = arms.shots[0];
            try std.testing.expectEqual(right, s.right_rail);
            try std.testing.expect(s.root.add(s.rail.?.scale(rails.tail)).distance(muzzle) < 0.001);
            g.vehicles[i] = car;
        }
    }
    rack.* = guns.full(car.kind);
    arms.shots = @splat(.{});
    try std.testing.expect(!carguns.fireFor(g, i, game_mod.you, from, way));
    for (arms.shots[1..]) |*s| s.m.active = true;
    try std.testing.expect(!carguns.fireFor(g, i, game_mod.you, .none, way));
    try std.testing.expect(!arms.shots[0].m.active and rack.rounds == 2 and rack.wait == 0);

    arms.shots = @splat(.{});
    var upper: Vec3 = .{};
    for (0..2) |row| {
        g.vehicles[i] = car;
        try std.testing.expect(carguns.fireFor(g, i, game_mod.you, .none, way));
        try std.testing.expectEqual(1 - row, rack.rounds);
        try std.testing.expectEqual(@as(f32, 2), rack.wait);
        try std.testing.expect(!carguns.fireFor(g, i, game_mod.you, .none, way));
        const a = arms.shots[0];
        const b = arms.shots[1];
        try std.testing.expect(!arms.shots[2].m.active);
        for (arms.shots[0..2]) |s| {
            try std.testing.expect(s.m.active and s.m.kind == .air and !s.air_salvo and !s.rocket);
            try std.testing.expect(shared.guided.same(s.from, from) and s.m.owner == game_mod.you);
            try std.testing.expect(s.kind == .car and s.met);
        }
        try std.testing.expectEqual(a.m.vel, b.m.vel);
        try std.testing.expect(a.staggered and b.staggered);
        try std.testing.expectApproxEqAbs(2 * (rails.spread + rails.bore(true, false).x), a.root.distance(b.root), 0.001);
        try std.testing.expectApproxEqAbs(@as(f32, 0.96), a.m.pos.distance(b.m.pos), 0.001);
        try std.testing.expectEqual(guns.damage, a.damage + b.damage);
        try std.testing.expectEqual(@as(f32, 1), a.blast_scale + b.blast_scale);
        if (row == 0) upper = a.m.pos else try std.testing.expectApproxEqAbs(@as(f32, 0.215), upper.distance(a.m.pos), 0.001);
        for (0..6) |_| arms.carry(g, dt);
        try std.testing.expect(arms.shots[0].m.active and arms.shots[1].m.active);
        try std.testing.expectEqual(car.hp, g.vehicles[i].hp);
        arms.shots = @splat(.{});
        carguns.clock(i, guns.car, guns.gap);
    }

    g.vehicles[i] = shared.vehicle.spawn(bike, car.pos, 0);
    rack.* = guns.full(bike);
    try std.testing.expect(carguns.fireFor(g, i, game_mod.you, .none, way));
    try std.testing.expect(arms.shots[0].m.active and arms.shots[1].m.active and !arms.shots[2].m.active);
    try std.testing.expectApproxEqAbs(@as(f32, 0.96), arms.shots[0].m.pos.distance(arms.shots[1].m.pos), 0.001);
    for (arms.shots[0..2]) |s| {
        try std.testing.expect(s.kind == .bike and s.met);
        try std.testing.expectEqual(guns.paired_damage, s.damage);
        try std.testing.expectEqual(@as(f32, 0.5), s.blast_scale);
    }
    try std.testing.expectEqual(@as(u8, 0), rack.rounds);
    try std.testing.expectEqual(@as(f32, 6), rack.missileWait(guns.bike));
    guns.clock(rack, guns.bike, 5.9);
    try std.testing.expect(!rack.ready());
    guns.clock(rack, guns.bike, 0.11);
    try std.testing.expect(rack.ready() and rack.rounds == 1);
}

fn testAirTrigger(g: *Game, ammo: *const u8, damage: f32) !void {
    const aa = @import("battleaa.zig");
    aa.reset();
    arms.shots = @splat(.{});
    const before = ammo.*;
    for (0..80) |_| {
        var input: game_mod.Controls = .{ .fire_down = true };
        aa.route(g, dt, &input);
        try std.testing.expect(!input.fire_down);
    }
    try std.testing.expectEqual(before - 1, ammo.*);
    var total: f32 = 0;
    var active: usize = 0;
    for (arms.shots) |s| {
        if (!s.m.active) continue;
        try std.testing.expect(s.air_salvo and s.m.target == .jet and s.m.target.jet == 0);
        total += s.damage;
        active += 1;
    }
    const expected = if (driving.seat != null or @import("samtruck.zig").seat != null) shared.carguns.ground_count else shared.carguns.air_count;
    try std.testing.expectEqual(@as(usize, expected), active);
    if (driving.seat != null) try std.testing.expectApproxEqAbs(@as(f32, 0.96), arms.shots[0].m.pos.distance(arms.shots[1].m.pos), 0.001);
    try std.testing.expectApproxEqAbs(damage, total, 0.001);
}

test "battle matches keep car paths through the farm, airfield, North Point and lava field open" {
    const vehicle = shared.vehicle;
    const Path = struct { map: terrain.Map, x: f32, z: f32, yaw: f32, metres: f32 };
    const paths = [_]Path{
        .{ .map = .battle_island, .x = 125.2, .z = 400.3, .yaw = 0.619, .metres = 91 },
        .{ .map = .battle_island, .x = -545.5, .z = 657.9, .yaw = -2.148, .metres = 48 },
        .{ .map = .battle_island, .x = 601.2, .z = -451.1, .yaw = 1.339, .metres = 52 },
        .{ .map = .battle_volcano, .x = -169.1, .z = -991.4, .yaw = 1.059, .metres = 73 },
    };
    const seated = vehicle.seated;
    defer vehicle.seated = seated;
    vehicle.seated = true;
    for (paths, 0..) |path, i| {
        if (i == 0 or paths[i - 1].map != path.map) load(path.map);
        const start = Vec3{ .x = path.x, .y = terrain.height(path.x, path.z) + 0.15, .z = path.z };
        var car = vehicle.spawn(0, start, path.yaw);
        car.occupied = true;
        vehicle.settle(&car, world.pieces);
        const forward = car.forward();
        car.speed = 14;
        for (0..360) |_| {
            const speed = car.speed;
            vehicle.step(&car, .{ .throttle = 0.75 }, world.pieces, dt);
            try std.testing.expect(speed - car.speed < 2.5);
            if (car.pos.sub(start).dot(forward) >= path.metres) break;
        } else return error.BlockedDrive;
    }
}
