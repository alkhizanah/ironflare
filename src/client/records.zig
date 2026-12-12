const std = @import("std");
const shared = @import("shared");
const settings = @import("settings.zig");
const bench = @import("bench.zig");
const game_mod = @import("game.zig");

const Game = game_mod.Game;
const race = shared.race;

pub var lap_beaten = false;
pub var time_beaten = false;

var seen_lap: u8 = 0;
var seen_clock: f32 = 0;
var finished = false;

fn class(kind: u8) usize {
    return @backingInt(shared.vehicle.specs[@min(kind, shared.vehicle.count - 1)].class);
}

fn distance(laps: u8) ?usize {
    return std.mem.indexOfScalar(u8, &settings.race_laps, laps);
}

pub fn lap(kind: u8) f32 {
    return settings.best_lap[class(kind)];
}

pub fn time(kind: u8, laps: u8) f32 {
    return settings.best_race[class(kind)][distance(laps) orelse return 0];
}

pub fn kept(map: shared.terrain.Map) bool {
    _ = map;

    return false;
}

fn offer(record: *f32, value: f32, beaten: *bool) bool {
    if (value <= 0 or (record.* > 0 and value >= record.*)) return false;

    if (record.* > 0) beaten.* = true;

    record.* = value;

    return true;
}

pub fn watch(g: *const Game) void {
    if (!g.racing) return;

    const state = &g.race;

    if (state.clock <= 0 or state.clock < seen_clock) {
        seen_lap = 0;
        finished = false;
        lap_beaten = false;
        time_beaten = false;
    }

    seen_clock = state.clock;

    if (state.clock <= 0 or bench.active or !kept(shared.terrain.current)) return;

    const racer = state.racers[race.player_slot];
    const mine = class(g.vehicles[race.player_slot].kind);
    var changed = false;

    if (racer.lap > seen_lap) {
        seen_lap = racer.lap;

        if (offer(&settings.best_lap[mine], racer.last_lap, &lap_beaten)) changed = true;
    }

    if (racer.finish_place > 0 and !finished) {
        finished = true;

        if (distance(state.config.laps)) |i| {
            if (offer(&settings.best_race[mine][i], racer.finish_time, &time_beaten)) changed = true;
        }
    }

    if (changed) settings.save();
}
