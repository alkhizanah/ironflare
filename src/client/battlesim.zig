const std = @import("std");
const shared = @import("shared");
const battle = @import("battle.zig");
const game_mod = @import("game.zig");
const jobs = @import("jobs.zig");
const crews = @import("crews.zig");
const samtruck = @import("samtruck.zig");
const sortie = @import("sortie.zig");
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
    shared.grid.reset();
    battle.survey();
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
    @import("battleplay.zig").on = c.getenv("DF_BATTLEPLAY") != null;
    battle.teams = c.getenv("DF_BATTLETEAMS") != null;
    game_mod.team_mode = .ffa;

    defer {
        battle.on = false;
        battle.auto = false;
        battle.teams = false;
        samtruck.bare = false;
    }

    load(.battle_island);

    for (0..matches) |seed| {
        const g = try gpa.create(Game);
        defer gpa.destroy(g);

        g.* = Game.init(from + seed * 7919);

        var tick: u32 = 0;
        var cost: f64 = 0;
        var worst: f64 = 0;
        var moved: [rules.fighters]f32 = @splat(0);
        var idle: [rules.fighters]f32 = @splat(0);
        var last: [rules.fighters]Vec3 = @splat(.{});

        while (tick < 60 * 900 and g.match_phase != .results) : (tick += 1) {
            var con: game_mod.Controls = .{};

            battle.drive(g, &con, dt);

            const start = clock();
            const seen = g.view();

            g.simulate(dt, con);
            g.update(dt, con, seen);

            const spent = clock() - start;

            cost += spent;
            worst = @max(worst, spent);

            if (tick % 60 != 0) continue;

            for (0..rules.fighters) |i| {
                const at = where(g, i);
                const step = at.sub(last[i]).flatLength();

                if (battle.state.souls[i].stage == .ground and !battle.holding()) {
                    if (step < 1) idle[i] += 1;
                    if (step < 150) moved[i] += step;
                }

                last[i] = at;
            }

            if (log == 0 or tick % (60 * log) != 0) continue;

            std.debug.print("{d}s\n", .{tick / 60});

            for (0..rules.fighters) |i| std.debug.print("  {d:>2} {s:<5} {s:<7} at {d:>5.0} {d:>4.0} {d:>5.0} {s}\n", .{ i, rideName(i), @tagName(battle.state.souls[i].stage), last[i].x, last[i].y, last[i].z, if (i < game_mod.you) crews.note(i) else "" });
        }

        std.debug.print("match {d}: {d} s, {d:.2} ms a tick, worst {d:.1} ms, place {d}\n", .{ seed, tick / 60, cost * 1000 / @as(f64, @floatFromInt(@max(1, tick))), worst * 1000, battle.placing() });

        for (0..rules.fighters) |i| std.debug.print("  {d:>2} {s:<5} kills {d:>2} deaths {d:>2} travelled {d:>6.0} m still {d:>4.0} s\n", .{ i, rideName(i), battle.state.kills[i], battle.state.deaths[i], moved[i], idle[i] });

        try std.testing.expect(g.match_phase == .results);
    }
}
