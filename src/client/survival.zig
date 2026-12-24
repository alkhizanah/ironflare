const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const settings = @import("settings.zig");

const weapons = shared.weapons;
const Game = game_mod.Game;

pub const slots = 16;
pub const first_rest_s: f32 = 3;

const spawn_gap: f32 = 0.7;
const kills_per_level: u32 = 6;

pub const Run = struct {
    time: f32 = 0,
    kills: u16 = 0,
    spawn_t: f32 = first_rest_s,
    over: bool = false,
    record: bool = false,
    turn: [slots]f32 = @splat(0),
    pause: [slots]f32 = @splat(0),
};

pub var on = false;
pub var run: Run = .{};

pub fn active() bool {
    return on and !game_mod.online;
}

pub fn level() u16 {
    return levelAt(run.kills);
}

pub fn levelAt(kills: u32) u16 {
    return @intCast(@min(99, 1 + kills / kills_per_level));
}

pub fn crowd(at: u16) u16 {
    return @min(9, 2 + at);
}

pub fn shooters(at: u16) u16 {
    return @min(4, 1 + (at + 1) / 2);
}

pub fn health(at: u16) f32 {
    return @min(1.5, 0.55 + 0.1 * @as(f32, @floatFromInt(at)));
}

pub fn calm(at: u16) f32 {
    return @max(0.8, 1.7 - 0.12 * @as(f32, @floatFromInt(at)));
}

fn fits(class: weapons.Class, at: u16) bool {
    return switch (class) {
        .pistol => true,
        .smg, .shotgun => at >= 2,
        .rifle => at >= 3,
        else => false,
    };
}

pub fn weapon(rng: std.Random, at: u16) ?u8 {
    if (at >= 5) return null;

    var pick: ?u8 = null;
    var seen: u32 = 0;

    for (weapons.specs, 0..) |spec, i| {
        if (spec.fire != .hitscan or !fits(spec.class, at)) continue;

        seen += 1;

        if (rng.uintLessThan(u32, seen) == 0) pick = @intCast(i);
    }

    return pick;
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

pub fn mayAttack(i: usize) bool {
    if (!active()) return true;

    if (i >= slots) return false;

    if (run.turn[i] > 0) return true;

    if (run.pause[i] > 0) return false;

    var busy: u16 = 0;

    for (run.turn) |t| {
        if (t > 0) busy += 1;
    }

    if (busy >= shooters(level())) return false;

    run.turn[i] = 1.8;

    return true;
}

fn living(g: *const Game) u16 {
    var n: u16 = 0;

    for (g.bots.items) |b| {
        if (b.alive()) n += 1;
    }

    return n;
}

pub fn tick(g: *Game, dt: f32) void {
    for (&run.turn, &run.pause) |*turn, *pause| {
        pause.* = @max(0, pause.* - dt);

        if (turn.* <= 0) continue;

        turn.* -= dt;

        if (turn.* <= 0) pause.* = 1.1;
    }

    if (run.over) return;

    const before = level();

    run.time += dt;
    run.kills = @intCast(@min(65535, g.kills));

    if (level() > before) g.arsenal.grenades = @max(g.arsenal.grenades, 2);

    run.spawn_t -= dt;

    if (run.spawn_t > 0 or living(g) >= crowd(level())) return;

    g.spawnBot();
    run.spawn_t = spawn_gap;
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
        if (mayAttack(i)) allowed += 1;
    }

    try std.testing.expectEqual(shooters(1), allowed);
}
