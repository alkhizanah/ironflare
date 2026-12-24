const std = @import("std");
const shared = @import("shared");
const haptics = @import("haptics.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");

const math = shared.math;
const vehicle = shared.vehicle;
const Game = game_mod.Game;

var seat: ?usize = null;
var impact: f32 = 0;
var grounded = true;
var falling: f32 = 0;

pub fn update(g: *const Game, live: bool) void {
    haptics.mixer.textures = .{};

    if (!live or air.flying()) {
        seat = null;

        return;
    }

    if (driving.seat) |i| return ride(g, i);

    seat = null;

    if (!g.racing and g.dead <= 0) hands(g);
}

fn ride(g: *const Game, i: usize) void {
    const v = g.vehicles[i];
    const fresh = seat != i;
    const hit = v.impact > impact + 0.08 and v.impact > 0.1;
    const landed = !grounded and v.grounded and falling < -3.5;
    const drop = -falling;

    seat = i;
    impact = v.impact;
    grounded = v.grounded;
    falling = v.vy;

    if (fresh or !v.alive() or v.rush.wrecked()) return;

    if (landed) haptics.play(.vehicle_land, math.clamp01(drop / 13)) else if (hit and !struck()) haptics.play(.crash, 0.25 + v.impact);

    haptics.mixer.textures = road(v, g.racing);
}

fn struck() bool {
    for (haptics.mixer.news[0..haptics.mixer.fresh]) |p| {
        switch (p.kind) {
            .hurt, .hurt_heavy, .hit_light, .hit_heavy, .tyre_pop, .wreck, .death, .knockdown => return true,
            else => {},
        }
    }

    return false;
}

fn road(v: vehicle.Vehicle, racing: bool) haptics.Textures {
    var t: haptics.Textures = .{};
    const speed = @abs(v.speed);

    if (v.grounded) {
        if (!v.paved and speed > 4) t.offroad = math.clamp01((speed - 4) / 22) * @as(f32, if (racing) 0.9 else 0.45);

        if (speed > 8) t.drift = math.clamp01((@abs(v.side) - 2.5) / 6);

        if (v.scrape > 0 and speed > 4) t.scrape = 0.35 + 0.65 * math.clamp01(speed / 30);

        for (0..v.wheelCount()) |w| {
            if (v.flat[w] <= 0 or speed < 1) continue;

            t.flat = 0.3 + 0.7 * math.clamp01(speed / 16);
            t.flat_rate = std.math.clamp(speed / (std.math.tau * @max(v.spec().wheel, 0.2)), 3, 11);
        }
    }

    t.boost = if (!racing) (if (v.boosting) 0.35 else 0) else switch (v.rush.tier) {
        .off => 0,
        .yellow => 0.28,
        .blue => 0.42,
        .orange => 0.62,
        .shock => 0.9,
    };

    return t;
}

fn hands(g: *const Game) void {
    const a = g.arsenal;
    const spin = @max(a.spec().spinup, a.spec().charge);

    if (g.melee_state.holding) haptics.mixer.textures.charge = g.melee_state.charging();

    if (g.fire_held) haptics.mixer.textures.charge = math.clamp01(g.fire_hold / game_mod.fire_charge_time);

    if (spin > 0 and a.spin > 0 and a.spin < spin) haptics.mixer.textures.spinup = a.spin / spin;
}
