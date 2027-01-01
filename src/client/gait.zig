const std = @import("std");
const shared = @import("shared");
const Clip = @import("soldier.zig").Clip;

const Vec3 = shared.math.Vec3;
const Motion = @import("locomotion.zig").Motion;
const posture = @import("stance.zig");
const Self = posture.Self;
const Sway = posture.Sway;
const Hold = posture.Hold;
const Fall = @import("fall.zig").Fall;
const smoothing: f32 = 0.05;
const start_speed: f32 = 0.6;
const stop_speed: f32 = 0.35;
const stop_after: f32 = 0.08;
const walk_below: f32 = 4.85;
const jog_above: f32 = 5.1;
const sprint_above: f32 = shared.movement.combat_walk_speed + 0.8;
const sprint_below: f32 = shared.movement.combat_walk_speed + 0.5;
const shift_after: f32 = 0.065;
const ready_hold: f32 = 1.2;
const teleport: f32 = 2.5;
const carry_start: f32 = 0.8;
const carry_full: f32 = 1.6;
const carry_rate: f32 = 7;
const legs_blend_time: f32 = 0.15;
const top_blend_time: f32 = 0.12;
const landing_speed: f32 = 2.5;
const local_ready_hold: f32 = 0.45;
const face_rate: f32 = 13;
const backpedal_in: f32 = 2.05;
const backpedal_out: f32 = 1.75;
const pivot_limit: f32 = 0.70;
const pivot_time: f32 = 0.42;
const pivot_cap: f32 = 1.25;
const pivot_lift: f32 = 0.065;
const low_rate: f32 = 13;

pub var heavy_landing_threshold: f32 = 3.5;
const smallest_fall: f32 = 0.25;
const jump_fall: f32 = 1.4;
const light_dip: f32 = 0.12;
const heavy_dip: f32 = 0.46;
const light_fold: f32 = 0.10;
const heavy_fold: f32 = 0.62;
const light_time: f32 = 0.34;
const heavy_time: f32 = 0.95;
const air_release: f32 = 16;
const slide_rate: f32 = 15;

pub const Landing = enum { light, heavy };

pub fn landingFor(fall_height: f32) Landing {
    return if (fall_height < heavy_landing_threshold) .light else .heavy;
}

fn absorb(landing: Landing, t: f32) f32 {
    return switch (landing) {
        .light => smooth(t / 0.07) * (1 - smooth((t - 0.07) / (light_time - 0.07))),
        .heavy => smooth(t / 0.11) * (1 - smooth((t - 0.20) / (heavy_time - 0.20))),
    };
}

fn smooth(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);

    return k * k * (3 - 2 * k);
}

pub const Move = enum(u8) { stand, walk, jog, sprint };

pub const Layer = struct {
    clip: Clip = .idle,
    time: f32 = 0,
};

pub const Sight = struct {
    pos: Vec3,
    yaw: f32,
    dead: bool,
    reloading: bool,
    shooting: bool,
    alert: bool,
    gun: bool,
    local: bool = false,
    local_weapon: bool = false,
    grounded: bool = true,
    vertical_speed: f32 = 0,
    flying: bool = false,
    low: bool = false,
    slide: bool = false,
    seed: f32 = 0,
};

pub const Lengths = [std.enums.values(Clip).len]f32;

pub const Gait = struct {
    live: bool = false,
    pos: Vec3 = .{},
    vx: f32 = 0,
    vz: f32 = 0,
    move: Move = .stand,
    motion: Motion = .{},
    sideways: bool = false,
    rest: f32 = 0,
    shift: f32 = 0,
    ready: f32 = 0,
    carry: f32 = 0,
    sprint_carry: f32 = 0,
    low_ready: f32 = 0,
    grounded: bool = true,
    falling_fast: bool = false,
    peak: f32 = 0,
    landing: Landing = .light,
    landed: f32 = 10,
    strength: f32 = 1,
    dip: f32 = 0,
    fold: f32 = 0,
    slope: f32 = 0,
    slope_goal: f32 = 0,
    low: f32 = 0,
    slide: f32 = 0,
    thrust: f32 = 0,
    thrust_rate: f32 = 0,
    yaw: f32 = 0,
    face: f32 = 0,
    retreating: bool = false,
    pivot: f32 = 1,
    pivot_from: f32 = 0,
    feet_yaw: [2]f32 = @splat(0),
    feet_lift: [2]f32 = @splat(0),
    legs: Layer = .{},
    old_legs: Layer = .{},
    legs_blend: f32 = 1,
    top: Layer = .{},
    old_top: Layer = .{},
    top_blend: f32 = 1,
    stand: f32 = 0,
    self: Self = .{},
    sway: Sway = .{},
    fall: Fall = .{},
    flash: f32 = 0,
    load: f32 = 0,
    footing: [2]f32 = @splat(0),
    footing_goal: [2]f32 = @splat(0),
    drop: f32 = 0,
    hold: Hold = .{},
    probed: Vec3 = .{ .y = -1e6 },

    pub fn feetAt(g: *const Gait) [2]Vec3 {
        const w = g.motion.weight;
        const facing = g.yaw + g.face;
        const sn = @sin(facing);
        const cs = @cos(facing);
        var out: [2]Vec3 = undefined;

        for (&out, g.motion.feet, [2][2]f32{ .{ 0.13, 0.16 }, .{ -0.14, -0.14 } }) |*o, foot, rest| {
            const x = rest[0] + (foot.x - rest[0]) * w;
            const z = rest[1] + (foot.z - rest[1]) * w;

            o.* = g.pos.add(.{ .x = cs * x + sn * z, .z = cs * z - sn * x });
        }

        return out;
    }

    pub fn takeStance(g: *Gait, class: shared.weapons.Class, dt: f32) void {
        g.hold.update(posture.form(class, g.relaxed(), g.self), g.motion.weight > 0.5 or !g.grounded, dt);
    }

    pub fn lifts(g: *const Gait) [2]f32 {
        const step = g.hold.lift();

        return .{ @max(g.feet_lift[0], step[0]), @max(g.feet_lift[1], step[1]) };
    }

    pub fn stepFooting(g: *Gait, dt: f32) void {
        const k = 1 - @exp(-dt * 20);

        for (&g.footing, g.footing_goal) |*now, goal| now.* += (goal - now.*) * k;

        g.slope += (g.slope_goal - g.slope) * (1 - @exp(-dt * 14));
        g.drop += (@max(0, -@min(g.footing_goal[0], g.footing_goal[1])) - g.drop) * (1 - @exp(-dt * 14));
    }

    fn speed(g: Gait) f32 {
        return @sqrt(g.vx * g.vx + g.vz * g.vz);
    }

    pub fn update(g: *Gait, s: Sight, lengths: *const Lengths, dt: f32) void {
        if (dt <= 0) return;

        g.self.seed = s.seed;
        g.self.clock += dt;

        g.load = if (s.reloading and !s.dead) g.load + dt else 0;

        const moved = s.pos.sub(g.pos);

        if (!g.live or moved.flatLength() > teleport) {
            const clip: Clip = if (s.dead) .death else if (s.grounded) .idle else .jump_loop;

            g.* = .{ .live = true, .stand = if (s.dead or !s.grounded) 0 else 1, .low_ready = if (s.gun and !s.alert and !s.shooting) 1 else 0, .self = g.self, .fall = if (s.dead) g.fall else .{}, .pos = s.pos, .peak = s.pos.y, .yaw = s.yaw, .grounded = s.grounded, .falling_fast = s.vertical_speed < -landing_speed, .legs = .{ .clip = clip }, .old_legs = .{ .clip = clip }, .top = .{ .clip = clip }, .old_top = .{ .clip = clip } };

            return;
        }

        const k = 1 - @exp(-dt / smoothing);

        g.pos = s.pos;
        const was = [2]f32{ g.vx, g.vz };

        g.vx += (moved.x / dt - g.vx) * k;
        g.vz += (moved.z / dt - g.vz) * k;
        g.sway.update(if (s.dead) 0 else (g.vx - was[0]) / dt, if (s.dead) 0 else (g.vz - was[1]) / dt, dt);

        if (!s.dead) g.fall.phase = .up;

        const settle_low = 1 - @exp(-dt * low_rate);

        g.low += (@as(f32, if (s.low and !s.dead) 1 else 0) - g.low) * settle_low;
        g.slide += (@as(f32, if (s.slide and !s.dead) 1 else 0) - g.slide) * (1 - @exp(-dt * slide_rate));
        g.takeLanding(s, dt);

        const thrust: f32 = if (s.flying and !s.dead) 1 else 0;
        // A critically damped spool keeps velocity continuous at ignition
        // and cutoff, including a quick change of direction mid-transition.
        if (g.thrust != thrust or g.thrust_rate != 0) {
            const omega = 24;
            const decay = @exp(-dt * omega);
            const offset = g.thrust - thrust;
            const step = (g.thrust_rate + omega * offset) * dt;
            g.thrust = thrust + (offset + step) * decay;
            g.thrust_rate = (g.thrust_rate - omega * step) * decay;
            if (@abs(g.thrust - thrust) < 0.0001 and @abs(g.thrust_rate) < 0.002) {
                g.thrust = thrust;
                g.thrust_rate = 0;
            }
        }

        const pace = g.speed();

        g.settle(pace, s.dead, dt);

        const firm: f32 = if (g.move == .stand and s.grounded and !s.dead and !s.flying) 1 else 0;

        g.stand += (firm - g.stand) * (1 - @exp(-dt * @as(f32, if (firm > 0) 9 else 14)));

        const looking = if (g.move == .stand) 0 else std.math.atan2(g.vx, g.vz) - s.yaw;

        g.turnBody(s, looking, dt);

        g.yaw = s.yaw;

        const heading = if (g.move == .stand) 0 else looking - g.face;

        if (s.shooting or s.alert) g.ready = if (s.local) local_ready_hold else ready_hold else g.ready = @max(0, g.ready - dt);

        // Leave a small dead band around the diagonal so minor input noise
        // cannot keep restarting the upper-body transition.
        g.sideways = g.move != .stand and @cos(heading) < (if (g.sideways) @as(f32, 0.77) else 0.64);
        const raised = s.gun and (g.ready > 0 or (!s.local_weapon and g.move != .sprint and g.sideways));
        const act: ?Clip = if (s.dead) .death else if (s.reloading) .reload else if (s.shooting) .shoot else if (raised) .aim else if (s.gun) .idle else null;
        const legs: Clip = if (s.dead) .death else g.jumpClip(s, lengths) orelse if (s.slide) .idle else if (g.move != .stand) loco(g.move) else act orelse .idle;
        g.grounded = s.grounded;
        // Physics zeros vertical speed on contact. Remember the preceding
        // descent, including remote actors with position-only vertical motion.
        g.falling_fast = !s.grounded and (s.vertical_speed < -landing_speed or moved.y < -landing_speed * dt);

        const hold: f32 = if (act == .idle) std.math.clamp((pace - carry_start) / carry_full, 0, 1) else 0;
        const sprint_hold: f32 = if (legs == .sprint and (s.local_weapon or !g.sideways)) hold else 0;
        const blend_carry = 1 - @exp(-dt * carry_rate);

        if (s.gun and !s.dead) {
            const low: f32 = if (act == .idle) 1 else 0;
            const blend_rate: f32 = if (low > g.low_ready) @as(f32, if (s.local) 12 else 7) else if (s.shooting or s.local) 28 else 14;
            g.low_ready += (low - g.low_ready) * (1 - @exp(-dt * blend_rate));
        }

        if (s.dead) {} else if (s.shooting and !s.local_weapon) {
            g.carry = 0;
            g.sprint_carry = 0;
        } else {
            g.carry += (hold - g.carry) * blend_carry;
            g.sprint_carry += (sprint_hold - g.sprint_carry) * blend_carry;
        }

        // The landing clip has a stationary crouch. Resume foot placement on
        // contact so the pelvis can absorb the impact while the stride continues.
        const stepping = !s.slide and (movingClip(legs) or (legs == .jump_land and g.move != .stand));
        g.motion.update(s.pos.x, s.pos.z, s.yaw + g.face, heading, moved.flatLength(), pace, g.move == .jog or g.move == .sprint, stepping, dt);
        g.stepLegs(legs, lengths, dt);
        g.stepTop(act orelse legs, lengths, dt, s.local_weapon);
    }

    pub fn relaxed(g: *const Gait) f32 {
        return @max(g.low_ready, g.sprint_carry);
    }

    fn takeLanding(g: *Gait, s: Sight, dt: f32) void {
        if (s.dead or s.flying) {
            g.peak = s.pos.y;
            g.landed = 10;
        } else if (!s.grounded) {
            g.peak = if (g.grounded) @max(g.pos.y, s.pos.y) else @max(g.peak, s.pos.y);
            g.landed = 10;
        } else if (!g.grounded) {
            const fall_height = g.peak - s.pos.y;

            if (fall_height > smallest_fall) {
                g.landing = landingFor(fall_height);
                g.landed = 0;
                g.strength = if (g.landing == .heavy) 1 else std.math.clamp(fall_height / jump_fall, 0.35, 1);
            }
        }

        if (g.landed > heavy_time) {
            const k = @exp(-dt * air_release);

            g.dip *= k;
            g.fold *= k;

            return;
        }

        g.landed += dt;

        const give = absorb(g.landing, g.landed) * g.strength * (1 - 0.6 * g.low) * (1 - g.slide);
        const run = 1 - 0.35 * g.motion.weight;

        g.dip = give * run * @as(f32, if (g.landing == .heavy) heavy_dip else light_dip);
        g.fold = give * run * @as(f32, if (g.landing == .heavy) heavy_fold else light_fold);
    }

    fn turnBody(g: *Gait, s: Sight, looking: f32, dt: f32) void {
        const turned = wrap(s.yaw - g.yaw);
        const loose = !s.dead and !s.flying and !s.shooting and !s.alert and g.ready <= 0;

        if (!s.gun and g.move == .stand) {
            g.pivot = 1;
            g.feet_yaw = @splat(0);
            g.feet_lift = @splat(0);
            g.face *= @exp(-face_rate * dt);

            return;
        }

        if (g.move == .stand and s.grounded and !s.dead and !s.flying) {
            g.face = std.math.clamp(g.face - turned, -pivot_cap, pivot_cap);

            if (g.pivot >= 1 and @abs(g.face) > (if (loose) pivot_limit else pivot_limit * 0.6)) {
                g.pivot = 0;
                g.pivot_from = g.face + turned;
            }

            g.stepPivot(turned, dt);

            return;
        }

        g.pivot = 1;
        g.feet_yaw = @splat(0);
        g.feet_lift = @splat(0);

        if (s.flying or s.dead) {
            g.face *= @exp(-face_rate * dt);

            return;
        }

        const h = wrap(looking);

        g.retreating = @abs(h) > if (g.retreating) backpedal_out else backpedal_in;

        const travel = if (g.move == .stand) g.face else if (g.retreating) wrap(h - std.math.pi) else h;
        const target = if (loose and s.local) travel else 0;

        g.face += (target - g.face) * (1 - @exp(-face_rate * dt));
    }

    fn stepPivot(g: *Gait, turned: f32, dt: f32) void {
        if (g.pivot >= 1) {
            g.feet_yaw = @splat(0);
            g.feet_lift = @splat(0);

            return;
        }

        g.pivot = @min(1, g.pivot + dt / pivot_time);
        g.pivot_from = std.math.clamp(g.pivot_from - turned, -pivot_cap, pivot_cap);

        const body = g.pivot * g.pivot * (3 - 2 * g.pivot);

        g.face = g.pivot_from * (1 - body);

        const lead: usize = if (g.pivot_from > 0) 1 else 0;

        for (0..2) |i| {
            const start: f32 = if (i == lead) 0 else 0.45;
            const u = std.math.clamp((g.pivot - start) / 0.55, 0, 1);
            const done = u * u * (3 - 2 * u);

            g.feet_yaw[i] = g.pivot_from * (1 - done) - g.face;
            g.feet_lift[i] = @sin(u * std.math.pi) * pivot_lift;
        }
    }

    fn settle(g: *Gait, pace: f32, dead: bool, dt: f32) void {
        if (dead) {
            g.move = .stand;

            return;
        }

        if (g.move == .stand) {
            if (pace > start_speed) g.move = if (pace > sprint_above) .sprint else if (pace < walk_below) .walk else .jog;

            g.rest = 0;
            g.shift = 0;

            return;
        }

        g.rest = if (pace < stop_speed) g.rest + dt else 0;

        if (g.rest > stop_after) {
            g.move = .stand;

            return;
        }

        const want: Move = switch (g.move) {
            .walk => if (pace > sprint_above) .sprint else if (pace > jog_above) .jog else .walk,
            .jog => if (pace < walk_below) .walk else if (pace > sprint_above) .sprint else .jog,
            .sprint => if (pace < walk_below) .walk else if (pace < sprint_below) .jog else .sprint,
            .stand => .stand,
        };

        g.shift = if (want != g.move) g.shift + dt else 0;

        if (g.shift > shift_after) {
            g.move = want;
            g.shift = 0;
        }
    }

    fn jumpClip(g: *const Gait, s: Sight, lengths: *const Lengths) ?Clip {
        if (!s.grounded) {
            if (g.grounded and (s.vertical_speed > 1 or s.flying)) return .jump_start;
            // Jump_Start reaches maximum ankle lift at about 0.32 s.
            if (g.legs.clip == .jump_start and g.legs.time < @min(lengths[@backingInt(Clip.jump_start)], 0.32)) return .jump_start;

            return .jump_loop;
        }

        if (s.low) return null;
        if (!g.grounded) return if (g.falling_fast) .jump_land else null;
        if (g.legs.clip == .jump_land and g.legs.time < @min(lengths[@backingInt(Clip.jump_land)], 0.19)) return .jump_land;

        return null;
    }

    fn stepLegs(g: *Gait, clip: Clip, lengths: *const Lengths, dt: f32) void {
        if (clip != g.legs.clip) {
            if (g.legs_blend >= 0.5) {
                g.old_legs = g.legs;
                g.legs_blend = 0;
            }

            g.legs = .{ .clip = clip, .time = if (clip == g.top.clip) g.top.time else 0 };
        }

        for ([_]*Layer{ &g.legs, &g.old_legs }) |layer| {
            if (movingClip(layer.clip)) {
                // All three source clips contact the ground at slightly
                // different times. Cross-fade on the same supporting foot.
                const offset: f32 = switch (layer.clip) {
                    .run => 0.026,
                    .sprint => 0.015,
                    else => 0,
                };
                layer.time = @mod(g.motion.phase + offset, 1) * lengths[@backingInt(layer.clip)];
            } else advance(layer, lengths, dt);
        }

        // Unfold the knees over the descent. A normal jump lasts about 0.73 s.
        const duration: f32 = if (clip == .jump_loop and g.old_legs.clip == .jump_start) 0.30 else legs_blend_time;
        g.legs_blend = @min(1, g.legs_blend + dt / duration);
    }

    fn stepTop(g: *Gait, clip: Clip, lengths: *const Lengths, dt: f32, local_weapon: bool) void {
        if (clip != g.top.clip) {
            if (g.top_blend >= 0.5) {
                g.old_top = g.top;
                g.top_blend = 0;
            }

            g.top = .{ .clip = clip };

            if (clip == .shoot and !local_weapon) g.top_blend = 1;
        }

        if (clip == g.legs.clip) {
            g.top.time = g.legs.time;
        } else {
            advance(&g.top, lengths, dt);
        }

        advance(&g.old_top, lengths, dt);
        g.top_blend = @min(1, g.top_blend + dt / top_blend_time);
    }
};

fn wrap(a: f32) f32 {
    return a - std.math.tau * @round(a / std.math.tau);
}

fn loco(move: Move) Clip {
    return switch (move) {
        .stand => .idle,
        .walk => .walk,
        .jog => .run,
        .sprint => .sprint,
    };
}

fn movingClip(clip: Clip) bool {
    return clip == .walk or clip == .run or clip == .sprint;
}

fn advance(layer: *Layer, lengths: *const Lengths, dt: f32) void {
    layer.time += dt;

    if (movingClip(layer.clip)) layer.time = @mod(layer.time, lengths[@backingInt(layer.clip)]);
}

test "running touchdown resumes ground contacts during landing recovery" {
    const lengths: Lengths = @splat(1);
    for ([_]u16{ 30, 60, 120 }) |hz| {
        const dt = 1.0 / @as(f32, @floatFromInt(hz));
        var g: Gait = .{};
        var s: Sight = .{ .pos = .{ .y = 8 }, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .grounded = false, .vertical_speed = -8 };
        for (0..hz) |_| {
            g.update(s, &lengths, dt);
            s.pos.z += 8 * dt;
            s.pos.y -= 8 * dt;
        }
        try std.testing.expectEqual(Clip.jump_loop, g.legs.clip);
        try std.testing.expectEqual(0, g.motion.weight);

        s.grounded = true;
        s.vertical_speed = 0;
        g.update(s, &lengths, dt);
        try std.testing.expectEqual(Clip.jump_land, g.legs.clip);
        try std.testing.expect(g.motion.feet[0].planted);
        for (1..hz / 10) |_| {
            s.pos.z += 8 * dt;
            g.update(s, &lengths, dt);
        }
        try std.testing.expectEqual(Clip.jump_land, g.legs.clip);
        try std.testing.expect(g.motion.weight > 0.7 and g.motion.phase > 0.17);
        for (0..hz / 5) |_| {
            s.pos.z += 8 * dt;
            g.update(s, &lengths, dt);
        }
        try std.testing.expectEqual(Clip.sprint, g.legs.clip);
        try std.testing.expect(g.motion.weight > 0.98);
    }
}

test "only a hard descent triggers a standing landing crouch" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    for ([_]f32{ 0, -1.2, -8 }) |speed| {
        var g: Gait = .{};
        var s: Sight = .{ .pos = .{}, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .grounded = false, .vertical_speed = speed };
        for (0..20) |_| g.update(s, &lengths, dt);
        s.grounded = true;
        s.vertical_speed = 0;
        for (0..6) |_| g.update(s, &lengths, dt);
        try std.testing.expectEqual(if (speed == -8) Clip.jump_land else Clip.idle, g.legs.clip);
        try std.testing.expectEqual(0, g.motion.weight);
    }
}

fn landFrom(height: f32, speed: f32) Gait {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    var g: Gait = .{};
    var s: Sight = .{ .pos = .{ .y = 20 }, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true };

    for (0..20) |_| {
        g.update(s, &lengths, dt);
        s.pos.z += speed * dt;
    }

    s.grounded = false;
    s.vertical_speed = 5.3;

    const apex = s.pos.y + 1.43;

    while (true) {
        s.vertical_speed -= 9.8 * dt;
        s.pos.y += s.vertical_speed * dt;
        s.pos.z += speed * dt;

        if (s.vertical_speed < 0 and s.pos.y < apex - height) break;

        g.update(s, &lengths, dt);
    }

    s.pos.y = apex - height;
    s.grounded = true;
    s.vertical_speed = 0;

    for (0..9) |_| {
        g.update(s, &lengths, dt);
        s.pos.z += speed * dt;
    }

    return g;
}

test "the fall height from the top of the jump picks the landing" {
    const hop = landFrom(1.43, 0);
    const ledge = landFrom(heavy_landing_threshold - 0.15, 0);
    const roof = landFrom(heavy_landing_threshold + 0.15, 0);

    try std.testing.expectEqual(Landing.light, hop.landing);
    try std.testing.expectEqual(Landing.light, ledge.landing);
    try std.testing.expectEqual(Landing.heavy, roof.landing);
    try std.testing.expect(hop.dip > 0.05 and hop.dip < 0.13);
    try std.testing.expect(roof.dip > hop.dip * 3 and roof.fold > hop.fold * 4);
    try std.testing.expectEqual(Landing.heavy, landFrom(9, 7).landing);
}

test "a slide stops the stride and a new jump lets go of the landing" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    var g = landFrom(8, 7);
    var s: Sight = .{ .pos = g.pos, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .grounded = false, .vertical_speed = 5 };
    var last = g.dip;

    try std.testing.expect(last > 0.2);

    for (0..20) |_| {
        s.pos.y += 5 * dt;
        g.update(s, &lengths, dt);
        try std.testing.expect(g.dip <= last and last - g.dip < 0.12);
        last = g.dip;
    }

    try std.testing.expect(last < 0.01);

    s.grounded = true;
    s.low = true;
    s.slide = true;

    for (0..30) |_| {
        s.pos.z += 7 * dt;
        g.update(s, &lengths, dt);
    }

    try std.testing.expectEqual(Clip.idle, g.legs.clip);
    try std.testing.expect(g.motion.weight < 0.01 and g.slide > 0.99);
}

test "landing straight into a slide never plays the landing crouch under it" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    var g: Gait = .{};
    var s: Sight = .{ .pos = .{ .y = 5 }, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .grounded = false, .vertical_speed = -6, .low = true };

    for (0..40) |_| {
        g.update(s, &lengths, dt);
        s.pos.y -= 6 * dt;
        s.pos.z += 7 * dt;
    }

    s.grounded = true;
    s.slide = true;
    s.vertical_speed = 0;

    for (0..20) |_| {
        g.update(s, &lengths, dt);
        s.pos.z += 7 * dt;
        try std.testing.expectEqual(Clip.idle, g.legs.clip);
    }

    try std.testing.expect(g.dip < 0.03);
}

test "walking and running use their own gait" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;

    for ([_]f32{ 4.05, 4.6, 6.16, 7 }, [_]Move{ .walk, .walk, .jog, .sprint }) |speed, move| {
        var g: Gait = .{};
        var s = localSight(0);

        for (0..60) |_| {
            g.update(s, &lengths, dt);
            s.pos.z += speed * dt;
        }

        try std.testing.expectEqual(move, g.move);
        try std.testing.expectEqual(@as(f32, if (move == .walk) 0 else 1), g.motion.jog);
    }
}

test "takeoff reaches the knee tuck before easing into descent" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    var g: Gait = .{ .live = true };
    var s: Sight = .{ .pos = .{}, .yaw = 0, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .grounded = false, .vertical_speed = 8 };
    for (0..18) |_| g.update(s, &lengths, dt);
    try std.testing.expectEqual(Clip.jump_start, g.legs.clip);
    s.vertical_speed = -2;
    for (0..10) |_| g.update(s, &lengths, dt);
    try std.testing.expectEqual(Clip.jump_loop, g.legs.clip);
    try std.testing.expect(g.legs_blend > 0.35 and g.legs_blend < 0.65);
    for (0..12) |_| g.update(s, &lengths, dt);
    try std.testing.expectEqual(1, g.legs_blend);
}

fn localSight(yaw: f32) Sight {
    return .{ .pos = .{}, .yaw = yaw, .dead = false, .reloading = false, .shooting = false, .alert = false, .gun = true, .local = true, .local_weapon = true };
}

test "a relaxed strafe turns the whole body into the travel direction" {
    const lengths: Lengths = @splat(1);

    for ([_]f32{ 30, 60, 120 }) |hz| {
        const dt = 1 / hz;

        for ([_]f32{ -1, 1 }) |side| {
            var g: Gait = .{};
            var s = localSight(0);
            var t: f32 = 0;

            while (t < 0.6) : (t += dt) {
                g.update(s, &lengths, dt);
                s.pos.x += side * 5.8 * dt;
            }

            try std.testing.expectApproxEqAbs(side * std.math.pi / 2.0, g.face, 0.03);
            try std.testing.expect(@abs(g.motion.heading.lateral) < 0.05);

            s.shooting = true;
            t = 0;

            while (t < 0.35) : (t += dt) {
                g.update(s, &lengths, dt);
                s.pos.x += side * 5.8 * dt;
            }

            try std.testing.expect(@abs(g.face) < 0.05);
        }
    }
}

test "running straight back keeps the chest forward" {
    const lengths: Lengths = @splat(1);
    var g: Gait = .{};
    var s = localSight(0);

    for (0..60) |_| {
        g.update(s, &lengths, 1.0 / 60.0);
        s.pos.z -= 5.8 / 60.0;
    }

    try std.testing.expect(@abs(g.face) < 0.03);
    try std.testing.expect(g.motion.heading.forward < -0.95);
}

test "standing feet hold their ground, then step round" {
    const lengths: Lengths = @splat(1);
    const dt: f32 = 1.0 / 60.0;
    var g: Gait = .{};
    var s = localSight(0);

    g.update(s, &lengths, dt);

    for (0..20) |_| {
        s.yaw += 0.03;
        g.update(s, &lengths, dt);
        try std.testing.expectApproxEqAbs(@as(f32, 0), s.yaw + g.face, 1e-4);
        try std.testing.expectEqual(@as(f32, 0), g.feet_lift[0]);
    }

    s.yaw += 0.15;

    var lifted: f32 = 0;
    var last = [2]f32{ s.yaw - 0.75, s.yaw - 0.75 };

    for (0..40) |_| {
        g.update(s, &lengths, dt);
        lifted = @max(lifted, g.feet_lift[0]);

        for (&last, g.feet_yaw) |*old, foot| {
            const now = s.yaw + g.face + foot;

            try std.testing.expect(@abs(now - old.*) < 0.12);
            old.* = now;
        }
    }

    try std.testing.expect(lifted > 0.05);
    try std.testing.expectApproxEqAbs(@as(f32, 0), g.face, 1e-4);
}

test "other fighters keep facing their aim" {
    const lengths: Lengths = @splat(1);
    var g: Gait = .{};
    var s = localSight(0);

    s.local = false;
    s.local_weapon = false;

    for (0..60) |_| {
        g.update(s, &lengths, 1.0 / 60.0);
        s.pos.x += 5.8 / 60.0;
    }

    try std.testing.expectEqual(@as(f32, 0), g.face);
    try std.testing.expect(g.motion.heading.lateral > 0.95);
}
