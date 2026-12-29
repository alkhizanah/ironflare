const std = @import("std");
const shared = @import("shared");

const kick_mod = @import("kick.zig");

const math = shared.math;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;

pub var muzzle_seen: ?Vec3 = null;
pub var barrel_dir: Vec3 = .{ .z = -1 };
pub var body_muzzle: ?Vec3 = null;

pub const Carry = struct {
    x: f32 = 0,
    y: f32 = 0,
    z: f32 = 0,
    pitch: f32 = 0,
    rise: f32 = 0,
    tip: f32 = 0,
    cant: f32 = 0,
};

pub const Tuning = struct {
    bob_side: f32 = 0.009,
    bob_up: f32 = 0.005,
    bob_roll: f32 = 0.015,
    bob_yaw: f32 = 0.006,
    sprint_bob: f32 = 4,
    sway_gain: f32 = 0.03,
    sway_max: f32 = 0.07,
    sway_hz: f32 = 3.2,
    sway_damping: f32 = 0.72,
    strafe_roll: f32 = 0.075,
    strafe_shift: f32 = 0.014,
    move_hz: f32 = 4,
    carry_long: Carry = .{ .x = 0.01, .y = 0.015, .rise = 0.36, .tip = 0.42, .cant = -0.1 },
    carry_hand: Carry = .{ .x = 0, .y = 0.01, .rise = 0.45, .tip = 0.12, .cant = 0 },
    carry_blade: Carry = .{},
    sprint_rate: f32 = 13,
    sprint_out_rate: f32 = 16,
    sprint_fire_hold: f32 = 0.15,
    air_lag: f32 = 0.0045,
    air_max: f32 = 0.03,
    land_dip: f32 = 0.006,
    land_max: f32 = 0.06,
    land_hz: f32 = 4.5,
    land_damping: f32 = 0.6,
    camera_land: f32 = 0.003,
    camera_land_max: f32 = 0.035,
    camera_hz: f32 = 3.5,
    head_bob_up: f32 = 0.012,
    head_bob_roll: f32 = 0.0035,
    breath_up: f32 = 0.0022,
    breath_pitch: f32 = 0.004,
    breath_rate: f32 = 1.7,
    ads_keep: f32 = 0.04,
    camera_kick: f32 = 0.02,
    slide_rate: f32 = 11,
    slide_cant: f32 = 0.22,
    slide_roll: f32 = 0.022,
};

pub const tuning: Tuning = .{};

pub const Spring = struct {
    x: f32 = 0,
    v: f32 = 0,

    pub fn step(s: *Spring, target: f32, hz: f32, damping: f32, dt: f32) void {
        const w = hz * std.math.tau;
        const steps: u32 = @intFromFloat(@ceil(dt * 240));
        const h = dt / @as(f32, @floatFromInt(@max(steps, 1)));

        for (0..steps) |_| {
            s.v += (-(w * w) * (s.x - target) - 2 * damping * w * s.v) * h;
            s.x += s.v * h;
        }
    }

    pub fn kick(s: *Spring, peak: f32, hz: f32) void {
        s.v += peak * hz * std.math.tau * std.math.e;
    }
};

pub const Input = struct {
    yaw: f32,
    pitch: f32,
    vel: Vec3,
    grounded: bool,
    ads: f32,
    reloading: f32,
    mag: u16,
    slide: bool = false,
};

pub const State = struct {
    sway_yaw: Spring = .{},
    sway_pitch: Spring = .{},
    roll: Spring = .{},
    shift: Spring = .{},
    lift: Spring = .{},
    camera_dip: Spring = .{},
    recoil: kick_mod.State = .{},
    stride: f32 = 0,
    sprint: f32 = 0,
    dash: f32 = 0,
    slide: f32 = 0,
    ads: f32 = 0,
    time: f32 = 0,
    last_yaw: f32 = 0,
    last_pitch: f32 = 0,
    fall: f32 = 0,
    grounded: bool = true,
    started: bool = false,
    reload_total: f32 = 1,
    reload_empty: bool = false,
    was_reloading: bool = false,

    pub fn update(s: *State, in: Input, dt: f32) void {
        if (dt <= 0) return;

        const t = tuning;

        if (!s.started) {
            s.started = true;
            s.last_yaw = in.yaw;
            s.last_pitch = in.pitch;
        }

        const turn_yaw = std.math.clamp(wrap(in.yaw - s.last_yaw) / dt, -12, 12);
        const turn_pitch = std.math.clamp((in.pitch - s.last_pitch) / dt, -12, 12);
        const forward = math.flatDir(in.yaw);
        const right: Vec3 = .{ .x = -forward.z, .z = forward.x };
        const ahead = in.vel.x * forward.x + in.vel.z * forward.z;
        const side = in.vel.x * right.x + in.vel.z * right.z;
        const speed = in.vel.flatLength();
        const ground: f32 = if (in.grounded and !in.slide) 1 else 0;
        const running = math.clamp01((speed - movement.combat_walk_speed - 0.3) / 1.5) * math.clamp01(ahead / @max(speed, 0.01) * 1.5) * ground * (1 - in.ads);
        const air = std.math.clamp(-in.vel.y * t.air_lag * @as(f32, if (in.grounded) 0 else 1), -t.air_max, t.air_max);

        s.last_yaw = in.yaw;
        s.last_pitch = in.pitch;
        s.time += dt;
        s.ads = in.ads;
        s.stride += (math.clamp01(speed / movement.combat_walk_speed) * ground - s.stride) * (1 - @exp(-dt * 10));
        const firing = s.recoil.idle < s.recoil.last.hold + t.sprint_fire_hold;
        const goal = if (firing) 0 else running;
        const rate = if (goal < s.sprint) t.sprint_out_rate else t.sprint_rate;

        s.sprint += (goal - s.sprint) * (1 - @exp(-dt * rate));
        s.slide += (@as(f32, if (in.slide) 1 else 0) - s.slide) * (1 - @exp(-dt * t.slide_rate));
        s.dash += (running - s.dash) * (1 - @exp(-dt * t.sprint_rate));

        s.sway_yaw.step(std.math.clamp(turn_yaw * t.sway_gain, -t.sway_max, t.sway_max), t.sway_hz, t.sway_damping, dt);
        s.sway_pitch.step(std.math.clamp(turn_pitch * t.sway_gain, -t.sway_max, t.sway_max), t.sway_hz, t.sway_damping, dt);
        s.roll.step(std.math.clamp(side / movement.combat_walk_speed, -1, 1) * t.strafe_roll, t.move_hz, 0.7, dt);
        s.shift.step(std.math.clamp(side / movement.combat_walk_speed, -1, 1) * t.strafe_shift, t.move_hz, 0.7, dt);

        if (in.grounded and !s.grounded) {
            const hit = std.math.clamp(-s.fall, 0, 30);

            s.lift.kick(-@min(hit * t.land_dip, t.land_max), t.land_hz);
            s.camera_dip.kick(-@min(hit * t.camera_land, t.camera_land_max), t.camera_hz);
        }

        s.lift.step(air, t.land_hz, t.land_damping, dt);
        s.camera_dip.step(0, t.camera_hz, 1, dt);
        s.recoil.update(dt);
        s.grounded = in.grounded;
        s.fall = in.vel.y;

        const reloading = in.reloading > 0;

        if (reloading and !s.was_reloading) {
            s.reload_total = @max(in.reloading, 0.05);
            s.reload_empty = in.mag == 0;
        }

        s.was_reloading = reloading;
    }

    pub fn fire(s: *State, strength: f32) void {
        s.camera_dip.kick(-tuning.camera_kick * strength, tuning.camera_hz);
    }

    pub fn shot(s: *State, spec: weapons.Spec, steady: bool) void {
        s.recoil.fire(if (spec.recoil <= 0) stillProfile(spec) else if (steady) humProfile(spec) else kickProfile(spec));
    }

    pub fn reloadPhase(s: State, reloading: f32) ?f32 {
        if (reloading <= 0) return null;

        return math.clamp01(1 - reloading / s.reload_total);
    }
};

pub const Offset = struct {
    x: f32 = 0,
    y: f32 = 0,
    z: f32 = 0,
    pitch: f32 = 0,
    yaw: f32 = 0,
    roll: f32 = 0,
    cant: f32 = 0,
    tip: f32 = 0,
    rise: f32 = 0,

    pub fn add(a: Offset, b: Offset) Offset {
        return .{
            .x = a.x + b.x,
            .y = a.y + b.y,
            .z = a.z + b.z,
            .pitch = a.pitch + b.pitch,
            .yaw = a.yaw + b.yaw,
            .roll = a.roll + b.roll,
            .cant = a.cant + b.cant,
            .tip = a.tip + b.tip,
            .rise = a.rise + b.rise,
        };
    }

    pub fn scaled(a: Offset, k: f32) Offset {
        return mix(.{}, a, k);
    }

    pub fn mix(a: Offset, b: Offset, k: f32) Offset {
        return .{
            .x = a.x + (b.x - a.x) * k,
            .y = a.y + (b.y - a.y) * k,
            .z = a.z + (b.z - a.z) * k,
            .pitch = a.pitch + (b.pitch - a.pitch) * k,
            .yaw = a.yaw + (b.yaw - a.yaw) * k,
            .roll = a.roll + (b.roll - a.roll) * k,
            .cant = a.cant + (b.cant - a.cant) * k,
            .tip = a.tip + (b.tip - a.tip) * k,
            .rise = a.rise + (b.rise - a.rise) * k,
        };
    }
};

pub fn heft(class: weapons.Class) kick_mod.Heft {
    return switch (class) {
        .pistol => .pistol,
        .smg => .smg,
        .rifle => .rifle,
        .dmr => .dmr,
        .lmg => .lmg,
        .special => .light,
        .shotgun => .shotgun,
        .sniper => .sniper,
        .launcher => .launcher,
        .melee => .none,
    };
}

pub fn kickProfile(spec: weapons.Spec) kick_mod.Profile {
    var p = kick_mod.profile(heft(spec.class), spec.interval, spec.recoil, spec.auto or spec.burst > 1);

    p.back *= spec.punch;
    p.roll *= spec.punch;
    p.hz /= @sqrt(@sqrt(spec.punch));

    return p;
}

fn stillProfile(spec: weapons.Spec) kick_mod.Profile {
    const p = kickProfile(spec);

    return .{ .hz = p.hz, .hold = p.hold };
}

pub fn humProfile(spec: weapons.Spec) kick_mod.Profile {
    var p = kickProfile(spec);
    const share = std.math.clamp(spec.interval * 2.2, 0.1, 0.24);

    p.back *= share;
    p.rise *= share;
    p.yaw *= share;
    p.roll *= share;
    p.hz = kick_mod.settleHz(0.3);

    return p;
}

pub fn gun(s: State, phase: f32, carry: Carry) Offset {
    const t = tuning;
    const k = s.recoil.out(s.ads);
    const calm = 1 - (1 - t.ads_keep) * s.ads;
    const swing = s.stride * (1 + (t.sprint_bob - 1) * s.dash) * calm;
    const idle = (1 - s.stride) * calm;
    const breath = @sin(s.time * t.breath_rate);
    // The hands trail each weight transfer. Keep a shared stride phase
    // with the camera, with a smaller, delayed response at the wrists.
    const across = @cos(phase - 0.22);
    const bounce = -@cos(2 * phase - 0.48);
    const follow = @cos(phase - 0.54);

    return .{
        .x = across * t.bob_side * swing * 0.78 - s.shift.x * calm + carry.x * s.sprint,
        .y = bounce * t.bob_up * swing * 0.82 + breath * t.breath_up * idle + s.lift.x * calm + carry.y * s.sprint + k.rise * 0.06,
        .z = -k.back + carry.z * s.sprint,
        .rise = k.rise + carry.rise * s.sprint,
        .pitch = -s.sway_pitch.x * calm + breath * t.breath_pitch * idle + carry.pitch * s.sprint,
        .yaw = -s.sway_yaw.x * calm + follow * t.bob_yaw * swing * 0.58,
        .roll = follow * t.bob_roll * swing * 0.62 + s.roll.x * calm,
        .cant = carry.cant * s.sprint + k.roll - t.slide_cant * s.slide * calm,
        .tip = carry.tip * s.sprint + k.yaw,
    };
}

pub const Camera = struct {
    y: f32 = 0,
    roll: f32 = 0,
};

pub fn camera(s: State, phase: f32, head_bob: bool, steady_aim: bool) Camera {
    const t = tuning;
    const hip = 1 - s.ads;
    const on = if (head_bob) s.stride * hip else 0;
    const dip = s.camera_dip.x * (if (steady_aim) hip else 1);

    return .{
        .y = dip - @cos(2 * phase) * t.head_bob_up * on,
        .roll = @cos(phase) * t.head_bob_roll * on + t.slide_roll * s.slide * hip,
    };
}

test "aiming damps the cosmetic landing offset without changing hip or flight motion" {
    var s: State = .{ .camera_dip = .{ .x = -0.03 }, .stride = 1 };
    const expect = std.testing.expectApproxEqAbs;

    try expect(@as(f32, -0.03), camera(s, 0, false, true).y, 0.00001);
    s.ads = 0.5;
    try expect(@as(f32, -0.015), camera(s, 0, false, true).y, 0.00001);
    s.ads = 1;
    try std.testing.expectEqual(Camera{}, camera(s, 0, true, true));
    try expect(@as(f32, -0.03), camera(s, 0, true, false).y, 0.00001);
}

fn wrap(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}
