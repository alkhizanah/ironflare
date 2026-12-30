//! Survival progression and attack pacing are identical in local and hosted runs.

pub const play_byte: u8 = 5;
pub const slots = @import("net.zig").max_slots;
pub const first_rest_s: f32 = 3;
pub const spawn_gap: f32 = 0.7;
pub const level_rest_s: f32 = 3;
pub const attack_s: f32 = 1.8;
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

pub const Attackers = struct {
    turn: [slots]f32 = @splat(0),
    pause: [slots]f32 = @splat(0),
    warn: [slots]f32 = @splat(0),

    pub fn tick(a: *Attackers, dt: f32) void {
        for (&a.turn, &a.pause, &a.warn) |*turn, *pause, *warn| {
            pause.* = @max(0, pause.* - dt);
            warn.* = @max(0, warn.* - dt);

            if (turn.* <= 0) continue;

            turn.* -= dt;

            if (turn.* <= 0) pause.* = 1.1;
        }
    }

    pub fn warning(a: *const Attackers, i: usize) bool {
        return i < slots and a.turn[i] > 0 and a.warn[i] > 0;
    }

    pub fn cancel(a: *Attackers, i: usize, rest: f32) void {
        if (i >= slots) return;

        a.turn[i] = 0;
        a.warn[i] = 0;
        a.pause[i] = rest;
    }

    pub fn allow(a: *Attackers, i: usize, at: u16, warn: f32) bool {
        if (i >= slots or a.pause[i] > 0) return false;
        if (a.turn[i] > 0) return a.warn[i] <= 0;

        var busy: u16 = 0;

        for (a.turn) |t| {
            if (t > 0) busy += 1;
        }

        if (busy >= shooters(at)) return false;

        a.turn[i] = attack_s + warn;
        a.warn[i] = warn;

        return warn <= 0;
    }
};
