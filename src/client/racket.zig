const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const tennis = @import("tennis.zig");
const mesh = @import("mesh.zig");
const kick = @import("kick.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;

pub const sweet: f32 = 0.415;

const depth: f32 = 0.6;
const wind_s: f32 = 0.07;
const draw_s: f32 = 0.16;
const whiff_s: f32 = 0.08;
const through_s: f32 = 0.15;
const home_s: f32 = 0.28;

pub const Grip = struct {
    hand: Vec3,
    blade: Vec3,
    face: Vec3,

    fn mix(a: Grip, b: Grip, t: f32) Grip {
        return .{ .hand = a.hand.lerp(b.hand, t), .blade = a.blade.normalize().lerp(b.blade.normalize(), t), .face = a.face.normalize().lerp(b.face.normalize(), t) };
    }

    pub fn basis(g: Grip) Basis {
        return strung(g.blade, g.face);
    }
};

const idle: Grip = .{ .hand = .{ .x = 0.29, .y = -0.268, .z = 0.56 }, .blade = .{ .x = 0.06, .y = 0.62, .z = 0.75 }, .face = .{ .x = -0.4, .y = 0.1, .z = 1 } };
const drawn_right: Grip = .{ .hand = .{ .x = 0.36, .y = -0.2, .z = 0.44 }, .blade = .{ .x = 0.55, .y = 0.85, .z = 0.05 }, .face = .{ .x = 0.35, .z = 1 } };
const drawn_left: Grip = .{ .hand = .{ .x = -0.04, .y = -0.39, .z = 0.44 }, .blade = .{ .x = -0.6, .y = 0.8, .z = 0.05 }, .face = .{ .x = -0.35, .z = 1 } };
const past_right: Grip = .{ .hand = .{ .x = 0.0, .y = -0.42, .z = 0.46 }, .blade = .{ .x = -0.72, .y = 0.62, .z = 0.35 }, .face = .{ .x = 0.4, .y = -0.1, .z = 1 } };
const past_left: Grip = .{ .hand = .{ .x = 0.3, .y = -0.31, .z = 0.46 }, .blade = .{ .x = 0.62, .y = 0.7, .z = 0.35 }, .face = .{ .x = -0.4, .y = -0.1, .z = 1 } };

pub fn used(weapon: usize) bool {
    return tennis.active() and weapon == shared.weapons.knife;
}

fn strung(blade: Vec3, face: Vec3) Basis {
    const z = blade.normalize().neg();
    const x = face.sub(z.scale(face.dot(z))).normalize();

    return .{ .x = x, .y = z.cross(x), .z = z };
}

fn soft(t: f32) f32 {
    const k = math.clamp01(t);

    return k * k * (3 - 2 * k);
}

fn slowing(t: f32) f32 {
    const k = 1 - math.clamp01(t);

    return 1 - k * k;
}

fn struck(target: Vec3) Grip {
    const across = std.math.clamp(0.35 * target.x - 0.06, -0.16, 0.16);
    const ahead: f32 = 0.24;
    const up = @sqrt(sweet * sweet - across * across - ahead * ahead);
    const blade: Vec3 = .{ .x = across / sweet, .y = up / sweet, .z = ahead / sweet };

    return .{ .hand = target.sub(blade.scale(sweet)), .blade = blade, .face = .{ .x = -0.25 * target.x, .y = 0.12, .z = 1 } };
}

fn seen(scene: kick.Lens, held: kick.Lens, spot: Vec3) Vec3 {
    const near = depth - 0.75 * std.math.clamp(spot.y - 0.16, 0, 0.16);
    const at = kick.reproject(scene, held, .{ spot.x * near, spot.y * near, near });

    return .{ .x = at[0], .y = at[1], .z = at[2] };
}

pub fn grip(g: *const Game, scene: kick.Lens, held: kick.Lens) Grip {
    const s = tennis.state;
    const swat = g.parry.swat;
    const spot = if (s.strike.active and s.strike.by == game_mod.you) s.strike.spot else if (s.own_age < through_s + home_s) s.own_spot else tennis.expected(g);
    const right = spot.x > -0.12;
    const drawn = if (right) drawn_right else drawn_left;
    const past = if (right) past_right else past_left;
    const hit = struck(seen(scene, held, spot));

    if (s.strike.active and s.strike.by == game_mod.you) {
        const k = math.clamp01(s.strike.t / s.strike.span);
        const up = soft(swat.age / wind_s);

        return idle.mix(drawn, @max(up, 0.8)).mix(hit, k * k);
    }

    if (s.drawing) return idle.mix(drawn, soft(s.draw_t / draw_s) * tennis.drawn());

    if (s.own_age < through_s) return hit.mix(past, slowing(s.own_age / through_s));
    if (s.own_age < through_s + home_s) return past.mix(idle, soft((s.own_age - through_s) / home_s));

    if (swat.caught == null and swat.age < swat.window + whiff_s + through_s + home_s) {
        const t = swat.age;
        const gone = t - swat.window;
        const air = struck(seen(scene, held, .{ .x = if (right) 0.1 else -0.3, .y = 0.05, .z = 1 }));

        if (gone < 0) return drawn;
        if (gone < whiff_s) return drawn.mix(air, soft(gone / whiff_s));
        if (gone < whiff_s + through_s) return air.mix(past, slowing((gone - whiff_s) / through_s));

        return past.mix(idle, soft((gone - whiff_s - through_s) / home_s));
    }

    return idle.mix(drawn, 0.4 * soft(tennis.closing(g)));
}

pub fn loose() f32 {
    const s = tennis.state;

    if (s.strike.active and s.strike.by == game_mod.you) return 0;

    return math.clamp01((s.own_age - through_s) / home_s);
}

pub fn carried(g: *const Game, slot: usize, yaw: f32, hand: Vec3) Basis {
    const s = tennis.state;
    const by: usize = if (slot < game_mod.you) slot else game_mod.you;
    const ahead = math.flatDir(yaw);
    const side = ahead.cross(math.up);
    const rest = ahead.scale(0.45).add(math.up.scale(0.85)).add(side.scale(0.2)).normalize();
    const to = s.hit_at.sub(hand).normalize();
    const lean: f32 = if (to.dot(side) > -0.1) 1 else -1;
    const back = side.scale(0.8 * lean).add(math.up.scale(0.7)).sub(ahead.scale(0.35)).normalize();
    const past = side.scale(-0.85 * lean).add(math.up.scale(0.25)).add(ahead.scale(0.45)).normalize();
    var blade = rest;

    if (s.strike.active and s.strike.by == by) {
        const k = math.clamp01(s.strike.t / s.strike.span);

        blade = back.lerp(to, k * k);
    } else if (s.hit_by == by and s.hit_age < through_s) {
        blade = to.lerp(past, slowing(s.hit_age / through_s));
    } else if (s.hit_by == by and s.hit_age < through_s + home_s) {
        blade = past.lerp(rest, soft((s.hit_age - through_s) / home_s));
    } else if (by < g.parry.bots.len and g.parry.bots[by].swinging()) {
        blade = rest.lerp(back, soft(g.parry.bots[by].age / wind_s));
    }

    return strung(blade, ahead);
}

test "the racket face meets the point it swings at" {
    for ([_]Vec3{ .{ .x = 0.3, .y = 0.1, .z = depth }, .{ .x = -0.35, .y = -0.12, .z = depth }, .{ .y = 0.3, .z = depth } }) |at| {
        const g = struck(at);
        const b = g.basis();

        try std.testing.expect(g.hand.add(b.z.scale(-sweet)).distance(at) < 0.001);
        try std.testing.expect(b.x.z > 0.4);
        try std.testing.expect(@abs(b.x.dot(b.z)) < 0.001);
    }
}
