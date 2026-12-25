const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const tennis = @import("tennis.zig");
const mesh = @import("mesh.zig");
const kick = @import("kick.zig");
const swing = @import("swing.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;

pub const sweet: f32 = 0.415;

const depth: f32 = 0.6;
const wind_s: f32 = 0.07;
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

pub fn bladeOf(b: Basis) Vec3 {
    return b.z.neg();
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

fn swung(age: f32, window: f32, from: Grip, drawn: Grip, air: Grip, past: Grip) Grip {
    const gone = age - window;

    if (age < wind_s) return from.mix(drawn, soft(age / wind_s));
    if (gone < 0) return drawn.mix(air, slowing((age - wind_s) / (window - wind_s)));
    if (gone < through_s) return air.mix(past, slowing(gone / through_s));

    return past.mix(from, soft((gone - through_s) / home_s));
}

pub fn grip(g: *const Game, scene: kick.Lens, held: kick.Lens) Grip {
    const st = &tennis.state;
    const s = st.swings[game_mod.you];
    const left = s.stroke == .backhand or s.stroke == .low_backhand;
    const back_full = soft((s.lead - 0.04) / 0.26);
    const past = if (left) past_left else past_right;
    const ready = idle.mix(drawn_right, 0.3 * soft(tennis.closing(g)));
    const drawn = ready.mix(if (left) drawn_left else drawn_right, back_full);

    if (s.t >= s.lead + through_s + home_s) return ready;

    const spot = if (s.met) st.own_spot else if (s.live) tennis.seenSpot(g, s.at) else Vec3{ .x = if (left) -0.3 else 0.1, .y = 0.05, .z = 1 };
    const hit = struck(seen(scene, held, spot));

    if (s.t < s.lead) {
        const k = s.t / s.lead;

        if (s.lead < 0.12) return ready.mix(hit, k);

        const back = @min(0.55, @max(0.3, wind_s / s.lead));

        if (k < back) return ready.mix(drawn, soft(k / back));

        return drawn.mix(hit, soft((k - back) / (1 - back)));
    }

    const gone = s.t - s.lead;

    if (gone < through_s) return hit.mix(past, slowing(gone / through_s));

    return past.mix(ready, soft((gone - through_s) / home_s));
}

pub fn loose() f32 {
    const s = tennis.state.swings[game_mod.you];

    if (s.t < s.lead) return 0;

    return math.clamp01((s.t - s.lead - through_s) / home_s);
}

pub fn given(b: Basis, slot: usize) Basis {
    const frame = tennis.giveOf(slot).frame;

    if (@abs(frame) < 0.0005) return b;

    return strung(bladeOf(b).sub(tennis.state.hit_way.scale(frame / sweet)), b.x);
}

pub fn carried(a: swing.Act, basis: Basis, hand: Vec3) Basis {
    const blade = turned(basis, a.blade).normalize();
    const face = turned(basis, a.face);
    const aim = a.aim orelse return strung(blade, face);

    return strung(blade.lerp(aim.sub(hand).normalize(), a.pull), face);
}

fn turned(b: Basis, p: Vec3) Vec3 {
    return b.x.scale(p.x).add(b.y.scale(p.y)).add(b.z.scale(p.z));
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

test "tennis racket: a swing moves from the first frames and never jumps" {
    const air = struck(.{ .x = 0.06, .y = 0.03, .z = depth });
    const window: f32 = 0.2;
    const dt: f32 = 1.0 / 60.0;
    var was = head(swung(0, window, idle, drawn_right, air, past_right));
    const first = was;
    var t: f32 = 0;

    while (t < window + through_s + home_s) : (t += dt) {
        const now = head(swung(t, window, idle, drawn_right, air, past_right));

        try std.testing.expect(now.distance(was) < 0.45);
        was = now;
    }

    try std.testing.expect(head(swung(0.034, window, idle, drawn_right, air, past_right)).distance(first) > 0.1);
    try std.testing.expect(was.distance(first) < 0.05);
}

pub fn head(g: Grip) Vec3 {
    return g.hand.add(g.basis().z.scale(-sweet));
}
