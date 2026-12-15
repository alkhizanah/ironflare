const std = @import("std");
const shared = @import("shared");
const Clip = @import("soldier.zig").Clip;

const Vec3 = shared.math.Vec3;
const Motion = @import("locomotion.zig").Motion;
const smoothing: f32 = 0.05;
const start_speed: f32 = 0.6;
const stop_speed: f32 = 0.35;
const stop_after: f32 = 0.08;
const walk_below: f32 = 1.9;
const jog_above: f32 = 2.4;
const sprint_above: f32 = shared.movement.combat_walk_speed + 1.2;
const sprint_below: f32 = shared.movement.combat_walk_speed + 0.6;
const shift_after: f32 = 0.065;
const ready_hold: f32 = 1.2;
const teleport: f32 = 2.5;
const carry_start: f32 = 0.8;
const carry_full: f32 = 1.6;
const carry_rate: f32 = 7;
const legs_blend_time: f32 = 0.15;
const top_blend_time: f32 = 0.12;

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
    local_weapon: bool = false,
    grounded: bool = true,
    vertical_speed: f32 = 0,
    flying: bool = false,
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
    thrust: f32 = 0,
    legs: Layer = .{},
    old_legs: Layer = .{},
    legs_blend: f32 = 1,
    top: Layer = .{},
    old_top: Layer = .{},
    top_blend: f32 = 1,

    fn speed(g: Gait) f32 {
        return @sqrt(g.vx * g.vx + g.vz * g.vz);
    }

    pub fn update(g: *Gait, s: Sight, lengths: *const Lengths, dt: f32) void {
        if (dt <= 0) return;

        const moved = s.pos.sub(g.pos);

        if (!g.live or moved.flatLength() > teleport) {
            const clip: Clip = if (s.dead) .death else if (s.grounded) .idle else .jump_loop;

            g.* = .{ .live = true, .pos = s.pos, .grounded = s.grounded, .legs = .{ .clip = clip }, .old_legs = .{ .clip = clip }, .top = .{ .clip = clip }, .old_top = .{ .clip = clip } };

            return;
        }

        const k = 1 - @exp(-dt / smoothing);

        g.pos = s.pos;
        g.vx += (moved.x / dt - g.vx) * k;
        g.vz += (moved.z / dt - g.vz) * k;

        const thrust: f32 = if (s.flying and !s.dead) 1 else 0;
        g.thrust += (thrust - g.thrust) * (1 - @exp(-dt * 14));

        const pace = g.speed();

        g.settle(pace, s.dead, dt);

        const heading = if (g.move == .stand) 0 else std.math.atan2(g.vx, g.vz) - s.yaw;

        if (s.shooting or s.alert) g.ready = if (s.local_weapon) 0.30 else ready_hold else g.ready = @max(0, g.ready - dt);

        // Leave a small dead band around the diagonal so minor input noise
        // cannot keep restarting the upper-body transition.
        g.sideways = g.move != .stand and @cos(heading) < (if (g.sideways) @as(f32, 0.77) else 0.64);
        const raised = s.gun and (g.ready > 0 or (g.move != .sprint and g.sideways));
        const act: ?Clip = if (s.dead) .death else if (s.reloading) .reload else if (s.shooting) .shoot else if (raised) .aim else if (s.gun) .idle else null;
        const legs: Clip = if (s.dead) .death else g.jumpClip(s, lengths) orelse if (g.move != .stand) loco(g.move) else act orelse .idle;
        g.grounded = s.grounded;

        const hold: f32 = if (act == .idle) std.math.clamp((pace - carry_start) / carry_full, 0, 1) else 0;
        const sprint_hold: f32 = if (legs == .sprint and !g.sideways) hold else 0;
        const blend_carry = 1 - @exp(-dt * carry_rate);

        if (s.local_weapon) {
            const low: f32 = if (act == .idle and legs != .sprint) 1 else 0;
            const blend_rate: f32 = if (low > g.low_ready) 12 else 28;
            g.low_ready += (low - g.low_ready) * (1 - @exp(-dt * blend_rate));
        }

        if (s.shooting and !s.local_weapon) {
            g.carry = 0;
            g.sprint_carry = 0;
        } else {
            g.carry += (hold - g.carry) * blend_carry;
            g.sprint_carry += (sprint_hold - g.sprint_carry) * blend_carry;
        }

        g.motion.update(s.pos.x, s.pos.z, s.yaw, heading, moved.flatLength(), pace, movingClip(legs), dt);
        g.stepLegs(legs, lengths, dt);
        g.stepTop(act orelse legs, lengths, dt, s.local_weapon);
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
            if (g.legs.clip == .jump_start and g.legs.time < @min(lengths[@backingInt(Clip.jump_start)], 0.17)) return .jump_start;

            return .jump_loop;
        }

        if (!g.grounded) return .jump_land;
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

        g.legs_blend = @min(1, g.legs_blend + dt / legs_blend_time);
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
