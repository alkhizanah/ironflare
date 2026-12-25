const std = @import("std");
const shared = @import("shared");
const battle = @import("battle.zig");
const game_mod = @import("game.zig");
const jobs = @import("jobs.zig");
const c = std.c;

const movement = shared.movement;
const nav = shared.nav;
const rules = shared.battle;
const terrain = shared.terrain;
const world = shared.world;
const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;

const gpa = std.heap.page_allocator;
const dt: f32 = 1.0 / 60.0;
const arenas = [_]terrain.Map{ .desert, .islands, .alpine, .construction, .japan, .forest };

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
    shared.grid.reset();
    battle.survey();

    var prng = std.Random.DefaultPrng.init(number("DF_BATTLESEED", 1));

    const began = clock();

    for (0..2000) |_| if (battle.readied()) break;

    if (c.getenv("DF_BATTLELOG") != null) std.debug.print("  {s} routes ready in {d:.0} ms\n", .{ @tagName(map), (clock() - began) * 1000 });

    while (!battle.vet(prng.random(), 40)) {}
}

fn number(name: [*:0]const u8, fallback: usize) usize {
    const raw = c.getenv(name) orelse return fallback;

    return std.fmt.parseInt(usize, std.mem.sliceTo(raw, 0), 10) catch fallback;
}

fn where(g: *const Game, i: usize) Vec3 {
    return if (i == game_mod.you) g.player.pos else g.bots.items[i].body.pos;
}

const Tally = struct {
    matches: usize = 0,
    seconds: f32 = 0,
    longest: f32 = 0,
    air: f32 = 0,
    circle: usize = 0,
    wet: usize = 0,
    unarmed: usize = 0,
    armed_at: f32 = 0,
    armed: usize = 0,
    outside: f32 = 0,
    wins: usize = 0,
    place: usize = 0,
    warps: u32 = 0,
    loot: usize = 0,
    cost: f64 = 0,
    ticks: f64 = 0,
    worst: f64 = 0,
    kills: usize = 0,
    heals: usize = 0,
};

test "battle matches end with one winner" {
    const matches = number("DF_BATTLESIM", 2);
    const from = number("DF_BATTLESEED", 1);
    const level = game_mod.difficulty;

    jobs.enabled = false;
    battle.on = true;
    battle.auto = true;
    battle.teams = c.getenv("DF_BATTLETEAMS") != null;
    game_mod.team_mode = .ffa;

    defer {
        battle.on = false;
        battle.auto = false;
        battle.teams = false;
        game_mod.difficulty = level;
    }

    for (std.enums.values(terrain.Map)) |map| {
        if (battle.islandOf(map) == null and std.mem.indexOfScalar(terrain.Map, &arenas, map) == null) continue;

        if (c.getenv("DF_BATTLEMAP")) |only| if (!std.mem.eql(u8, std.mem.sliceTo(only, 0), @tagName(map))) continue;

        load(map);

        var t: Tally = .{};

        for (0..matches) |seed| {
            const g = try gpa.create(Game);
            defer gpa.destroy(g);

            g.* = Game.init(from + seed * 7919);
            battle.warps = 0;

            var tick: u32 = 0;
            var armed: [rules.fighters]bool = @splat(false);
            var out: [rules.fighters]f32 = @splat(0);
            var stormed: usize = 0;
            var was: [rules.fighters]bool = @splat(true);

            if (battle.teams) was[0] = false;

            while (tick < 60 * 1200 and g.match_phase != .results) : (tick += 1) {
                var con: game_mod.Controls = .{};

                battle.drive(g, &con, dt);

                const view = g.view();
                const start = clock();

                g.simulate(dt, con);
                g.update(dt, con, view);

                const spent = clock() - start;

                t.cost += spent;

                if (c.getenv("DF_BATTLELOG") != null and spent > 0.002) std.debug.print("  tick {d} took {d:.1} ms\n", .{ tick, spent * 1000 });

                t.worst = @max(t.worst, spent);
                t.ticks += 1;

                const s = &battle.state;
                const now = s.storm.now();
                const time = @as(f32, @floatFromInt(tick)) * dt;

                for (0..rules.fighters) |i| {
                    const at = where(g, i);
                    const soul = &s.souls[i];

                    if (soul.stage == .falling) t.air = @max(t.air, soul.fall.time);

                    if (soul.stage == .ground and s.roster.standing[i]) {
                        if (movement.adrift(world.pieces, at)) t.wet += 1;

                        const gun = if (i == game_mod.you) g.arsenal.slots[0] != null else g.bots.items[i].weapon != shared.weapons.knife;

                        if (gun and !armed[i]) {
                            armed[i] = true;
                            t.armed += 1;
                            t.armed_at += time;
                        }

                        if (!now.circle.holds(at.x, at.z)) out[i] += dt else out[i] = 0;

                        if (now.stage < 6) t.outside = @max(t.outside, out[i]);

                        if (c.getenv("DF_BATTLELOG") != null and out[i] > 15 and tick % 180 == 0) std.debug.print("  {d:.0}s bot {d} outside {d:.0} s at {d:.1} {d:.1} {d:.1} ground {d:.1} goal {d:.1} {d:.1} {d:.1} vel {d:.1} circle {d:.0} {d:.0} r {d:.0}\n", .{ time, i, out[i], at.x, at.y, at.z, terrain.height(at.x, at.z), soul.goal.x, soul.goal.y, soul.goal.z, if (i == game_mod.you) g.player.vel.flatLength() else g.bots.items[i].body.vel.flatLength(), now.circle.x, now.circle.z, now.circle.r });
                    }

                    if (was[i] and !s.roster.standing[i] and tick > 2) {
                        was[i] = false;

                        if (s.roster.by[i] == rules.nobody) stormed += 1 else t.kills += 1;

                        if (!armed[i]) t.unarmed += 1;
                    }
                }

                if (c.getenv("DF_BATTLELOG") != null and tick % 600 == 0) std.debug.print("  {d:.0}s left {d} circle {d:.0} m stage {d} loot {d}/{d}\n", .{ time, s.roster.left(), now.circle.r, now.stage, s.count, s.want });
            }

            const s = &battle.state;

            try std.testing.expect(g.match_phase == .results);
            try std.testing.expect(s.roster.over());
            try std.testing.expectEqual(@as(usize, 1), s.roster.sidesLeft());
            try std.testing.expect(battle.teams or s.roster.left() == 1);

            var firsts: usize = 0;

            for (s.roster.place) |p| firsts += @intFromBool(p == 1);

            try std.testing.expectEqual(@as(usize, if (battle.teams) rules.squad else 1), firsts);

            const time = @as(f32, @floatFromInt(tick)) * dt;

            t.matches += 1;
            t.seconds += time;
            t.longest = @max(t.longest, time);
            t.circle += stormed;
            t.wins += @intFromBool(s.roster.place[game_mod.you] == 1);
            t.place += s.roster.place[game_mod.you];
            t.warps += battle.warps;
            t.loot += s.count;
        }

        const n: f32 = @floatFromInt(@max(1, t.matches));

        std.debug.print("{s}: {d} matches, {d:.0} s each, longest {d:.0}, loot {d:.0}, armed {d:.1} of 16 at {d:.0} s, killed {d:.1}, circle took {d:.1}, died without a gun {d:.1}, longest in the air {d:.1} s, longest outside {d:.0} s, ticks in water {d}, nudged {d:.1}, autoplay place {d:.1} wins {d}, {d:.2} ms a tick, worst {d:.1}\n", .{ @tagName(map), t.matches, t.seconds / n, t.longest, @as(f32, @floatFromInt(t.loot)) / n, @as(f32, @floatFromInt(t.armed)) / n, t.armed_at / @as(f32, @floatFromInt(@max(1, t.armed))), @as(f32, @floatFromInt(t.kills)) / n, @as(f32, @floatFromInt(t.circle)) / n, @as(f32, @floatFromInt(t.unarmed)) / n, t.air, t.outside, t.wet, @as(f32, @floatFromInt(t.warps)) / n, @as(f32, @floatFromInt(t.place)) / n, t.wins, t.cost * 1000 / t.ticks, t.worst * 1000 });

        try std.testing.expect(t.wet == 0);
        try std.testing.expect(t.air < 60);
    }
}
