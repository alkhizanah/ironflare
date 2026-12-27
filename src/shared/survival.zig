//! Survival progression and attack pacing are identical in local and hosted runs.
const std = @import("std");
const weapons = @import("weapons.zig");

pub const play_byte: u8 = 5;
pub const slots = @import("net.zig").max_slots;
pub const first_rest_s: f32 = 3;
pub const spawn_gap: f32 = 0.7;
pub const max_enemies = 9;
pub const crew_slots = slots - max_enemies;
const kills_per_level: u32 = 6;

// There is no opposing team in Survival. Carry a single cooperative total
// in the combat snapshot's two score bytes, including during results.
pub fn encodeKills(kills: u16) [2]u8 {
    return .{ @truncate(kills), @truncate(kills >> 8) };
}

pub fn decodeKills(score: [2]u8) u16 {
    return @as(u16, score[0]) | (@as(u16, score[1]) << 8);
}

pub fn levelAt(kills: u32) u16 {
    return @intCast(@min(99, 1 + kills / kills_per_level));
}

pub fn crowd(at: u16) u16 {
    return @min(max_enemies, 2 + at);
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

pub const Attackers = struct {
    turn: [slots]f32 = @splat(0),
    pause: [slots]f32 = @splat(0),

    pub fn tick(a: *Attackers, dt: f32) void {
        for (&a.turn, &a.pause) |*turn, *pause| {
            pause.* = @max(0, pause.* - dt);

            if (turn.* <= 0) continue;

            turn.* -= dt;

            if (turn.* <= 0) pause.* = 1.1;
        }
    }

    pub fn allow(a: *Attackers, i: usize, at: u16) bool {
        if (i >= slots or a.pause[i] > 0) return false;
        if (a.turn[i] > 0) return true;

        var busy: u16 = 0;

        for (a.turn) |t| {
            if (t > 0) busy += 1;
        }

        if (busy >= shooters(at)) return false;

        a.turn[i] = 1.8;

        return true;
    }
};
