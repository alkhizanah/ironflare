const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const settings = @import("settings.zig");

const Game = game_mod.Game;
const rules = shared.survival;
const robots = shared.robots;

pub const slots = rules.slots;
pub const first_rest_s = rules.first_rest_s;
pub const levelAt = rules.levelAt;
pub const crowd = rules.crowd;
pub const shooters = rules.shooters;
pub const health = rules.health;
pub const calm = rules.calm;

pub const Run = struct {
    time: f32 = 0,
    kills: u16 = 0,
    spawn_t: f32 = first_rest_s,
    over: bool = false,
    record: bool = false,
    attackers: rules.Attackers = .{},
    level: u16 = 1,
    misses: u8 = 0,
};

pub var on = false;
pub var hosted = false;

pub fn coop() bool {
    return hosted and game_mod.online;
}

pub var run: Run = .{};

pub fn active() bool {
    return on and !game_mod.online;
}

pub fn level() u16 {
    return levelAt(run.kills);
}

fn index() usize {
    return @min(@backingInt(game_mod.difficulty), settings.best_run.len - 1);
}

pub fn best() u16 {
    return settings.best_run[index()];
}

pub fn start() void {
    run = .{};
}

pub fn mayAttack(i: usize, look: u8) bool {
    if (!active()) return true;

    return run.attackers.allow(i, level(), if (robots.kindOf(look)) |kind| robots.warning(kind, level()) else 0);
}

fn standing(g: *const Game) [robots.kinds]u8 {
    var n: [robots.kinds]u8 = @splat(0);

    for (g.bots.items) |b| {
        if (!b.active) continue;

        if (robots.kindOf(b.look)) |kind| n[@backingInt(kind)] += 1;
    }

    return n;
}

pub fn tick(g: *Game, dt: f32) void {
    run.attackers.tick(dt);

    if (run.over) return;

    const before = level();

    run.time += dt;
    run.kills = @intCast(@min(65535, g.kills));

    if (level() > before) g.arsenal.grenades = @max(g.arsenal.grenades, 2);

    if (level() != run.level) {
        run.level = level();
        run.spawn_t = @max(run.spawn_t, rules.level_rest_s);
    }

    run.spawn_t -= dt;

    if (run.spawn_t > 0) return;

    const kind = robots.next(run.level, standing(g)) orelse return;

    if (g.spawnRobot(kind, run.level, run.misses)) {
        run.spawn_t = rules.spawn_gap;
        run.misses = 0;
    } else {
        run.spawn_t = robots.retry_s;
        run.misses +|= 1;
    }
}

pub fn lose(g: *const Game) void {
    if (run.over) return;

    run.over = true;
    run.kills = @intCast(@min(65535, g.kills));

    if (run.kills <= best()) return;

    run.record = true;
    settings.best_run[index()] = run.kills;

    if (std.c.getenv("DF_TEST") == null) settings.save();
}

test "survival gets harder with kills and stays inside its limits" {
    try std.testing.expectEqual(1, levelAt(0));
    try std.testing.expect(levelAt(60) > levelAt(6));

    for (1..99) |i| {
        const at: u16 = @intCast(i);

        try std.testing.expect(crowd(at + 1) >= crowd(at));
        try std.testing.expect(crowd(at) <= 9);
        try std.testing.expect(shooters(at) <= 4);
        try std.testing.expect(health(at) <= 1.5);
    }
}

test "survival lets only a few bots may attack at once" {
    on = true;

    defer {
        on = false;
        start();
    }

    start();

    var allowed: u16 = 0;

    for (0..slots) |i| {
        if (mayAttack(i, 255)) allowed += 1;
    }

    try std.testing.expectEqual(shooters(1), allowed);
}

test "a robot warns before it may shoot" {
    on = true;

    defer {
        on = false;
        start();
    }

    start();

    const look = robots.lookOf(.heavy);

    try std.testing.expect(!mayAttack(3, look));
    try std.testing.expect(run.attackers.warning(3));

    run.attackers.tick(robots.warning(.heavy, 1) + 0.01);

    try std.testing.expect(!run.attackers.warning(3));
    try std.testing.expect(mayAttack(3, look));

    run.attackers.cancel(3, 0.5);

    try std.testing.expect(!mayAttack(3, look));
}
