const std = @import("std");
const math = @import("math.zig");
const longtravel = @import("longtravel.zig");
const terrain = @import("terrain.zig");
const vehicle = @import("vehicle.zig");
const ramps = @import("ramps.zig");
const race = @import("race.zig");
const route = @import("race_route.zig");

const Vec3 = math.Vec3;
const Vehicle = vehicle.Vehicle;

pub const Tier = enum(u8) {
    off,
    yellow,
    blue,
    orange,
    shock,
};

pub const Air = enum(u8) { none, jump, barrel };

pub const Tune = struct { top: f32, force: f32, burn: f32, turn: f32 = 1, grip: f32 = 1 };

pub fn tune(t: Tier) Tune {
    if (t == .off) return .{ .top = 1, .force = 0, .burn = 1 };

    const p = vehicle.racephys;
    const i = @backingInt(t) - 1;

    return .{ .top = p.nitro_top[i], .force = p.nitro_force[i], .burn = p.nitro_burn[i], .turn = nitro_turn[i], .grip = nitro_grip[i] };
}

pub const tap_window: f32 = 0.32;
pub const start_fill: f32 = 0.45;
pub const shock_need: f32 = 1;
const boost_min: f32 = 0.04;
const nitro_turn = [4]f32{ 1, 1.06, 0.9, 0.82 };
const nitro_grip = [4]f32{ 1, 1.08, 0.92, 0.95 };
pub const spin_time: f32 = 0.78;
pub const whip_time: f32 = 1.05;
pub const bike_pay: f32 = 0.2;
pub const whirl_step: f32 = 0.05;
pub const whirl_curve = [_]f32{ 0, 10, 28, 45, 60, 75, 90, 107, 125, 144, 163, 182, 201, 220, 237, 251, 262, 272, 282, 292, 303, 313, 322, 331, 339, 345, 350, 354, 357, 359, 360 };
pub const whirl_time: f32 = whirl_step * (whirl_curve.len - 1);
pub const whirl_air: f32 = 0.95;
pub const whirl_pay: f32 = 0.3;
pub const whirl_call: f32 = 305;
pub const whirl_dip: f32 = 0.35;
pub const whirl_cost: f32 = 0.12;
pub const whirl_drive: f32 = 0.45;
pub const whirl_steer: f32 = 0.3;
pub const whirl_keep: f32 = 0.91;
const whirl_lean: f32 = 0.18;
const pair_window: f32 = 0.32;
const pair_hold: f32 = 0.2;
const degree: f32 = std.math.pi / 180.0;
pub const spin_cool: f32 = 2.2;
pub const guard_time: f32 = 2;
pub const dry_time: f32 = 2;
pub const ghost_time: f32 = 1.5;
pub const reset_fill: f32 = 0.35;
pub const wreck_hold: f32 = race.respawn_time + 0.3;
const clear_time: f32 = 0.3;
pub const roll_spin: f32 = 5.76;
pub const roll_cap_rate: f32 = 5.24;
pub const roll_settle: f32 = 1.2;
const roll_deck: f32 = 1.22;
const jump_rise = [2]f32{ 1.4, 2 };
const roll_over: f32 = 0.15;
pub const roll_pay: f32 = 0.5;
const roll_call: f32 = 270;
const roll_paid: f32 = 300;
pub const regain: f32 = 16;
const regain_time: f32 = 0.3;
const land_settle: f32 = 0.9;
pub const roll_tail: f32 = 0.04;
pub const roll_cap: f32 = 3;
pub const air_gravity: f32 = 12.1;
pub const air_gravity_cap: f32 = 14;
pub const hop_gravity: f32 = 16;
pub const hop_from: f32 = 5;
const hop_full: f32 = 12;
const flip_rate: f32 = 6;
const flip_early: f32 = 0.16;
const flip_ease: f32 = 1.35;
const flip_cap: f32 = 11;
const hop_rise: f32 = 0.9;
const hop_ahead: f32 = 0.3;
const hang: f32 = 0.09;
const glide_share: f32 = 0.8;
const glide_rate: f32 = 4;
const level_time: f32 = 0.35;
const level_keep: f32 = 0.4;
const spin_up: f32 = 0.16;
const reach_room: f32 = 0.85;
const tick: f32 = 1.0 / 60.0;
const horizon_lean: f32 = 0.065;
const draft_speed: f32 = 28;
const draft_reach: f32 = 24;
pub const draft_drive: f32 = 2.1;
pub const draft_top: f32 = 0.04;
const bike_track: f32 = 0.6;
const bot_spin_after: f32 = 10;
const steady_time: f32 = 0.12;
const passive_refill: f32 = 0.05;
const passive_delay: f32 = 1.5;
const tau = std.math.tau;

pub const State = struct {
    tier: Tier = .off,
    held: bool = false,
    trick_held: bool = false,
    tap_age: f32 = 9,
    tap_full: bool = false,
    taps: u8 = 0,
    denied: u8 = 0,
    zone_lo: f32 = 0,
    zone_hi: f32 = 0,
    since: f32 = 9,
    serial: u8 = 0,
    idle: f32 = 0,
    wreck: f32 = 0,
    stun: f32 = 0,
    draft: f32 = 0,
    draft_time: f32 = 0,
    guard: f32 = 0,
    dry: f32 = 0,
    ghost: f32 = 0,
    air: Air = .none,
    air_time: f32 = 0,
    air_left: f32 = 0,
    roll: f32 = 0,
    roll_prev: f32 = 0,
    roll_goal: f32 = 0,
    roll_rate: f32 = 0,
    bank: f32 = 0,
    spin: f32 = 0,
    spin_prev: f32 = 0,
    spin_goal: f32 = 0,
    spin_elapsed: f32 = 0,
    spin_duration: f32 = spin_time,
    spin_wait: f32 = 0,
    whirl_pace: f32 = 0,
    whirl_road: f32 = 0,
    whirl_flying: bool = false,
    whirl_shove: bool = false,
    whirls: u8 = 0,
    pair_age: f32 = 9,
    pair_held: bool = false,
    pair_short: bool = false,
    launches: u8 = 0,
    lands: u8 = 0,
    spins: u8 = 0,
    flown: f32 = 0,
    turns: u8 = 0,
    carry: f32 = 0,
    sink: f32 = 0,
    squash: f32 = 0,
    squash_v: f32 = 0,
    squash_prev: f32 = 0,
    settle: f32 = 0,
    landed: f32 = 0,
    force: f32 = 0,
    bumps: u8 = 0,
    weight: f32 = air_gravity,
    hop: f32 = 0,
    hopping: bool = false,
    first: u8 = 0,
    second: f32 = 0,
    struck: [2]bool = @splat(false),
    pitch_v: f32 = 0,
    roll_v: f32 = 0,
    front: f32 = 0,
    front_v: f32 = 0,
    rear: f32 = 0,
    rear_v: f32 = 0,
    floor: [2]f32 = @splat(0),
    rise: [2]f32 = @splat(0),
    rolling: bool = false,
    heading: f32 = 0,
    hint: u32 = 0,
    blast: bool = false,
    blast_by: u8 = 0,
    blast_at: Vec3 = .{},
    blast_vel: Vec3 = .{},

    pub fn wrecked(s: State) bool {
        return s.wreck > 0;
    }

    pub fn stunned(s: State) bool {
        return s.stun > 0;
    }

    pub fn immune(s: State) bool {
        return s.tier == .shock or s.guard > 0;
    }

    pub fn spinning(s: State) bool {
        return s.spin_goal != 0 or s.spin != 0;
    }

    pub fn striking(s: State) bool {
        const turned = @abs(@sin(s.spin * 0.5));

        return s.spinning() and turned >= 0.5;
    }

    fn paired(s: *State, v: *const Vehicle, input: vehicle.Input, dt: f32) bool {
        const pressed = input.brake and !s.pair_held;
        const second = pressed and s.pair_short and s.pair_age < pair_window;

        s.pair_age += dt;

        if (!input.brake and s.pair_held) s.pair_short = s.pair_age < pair_hold;

        s.pair_held = input.brake;

        if (!pressed) return false;

        s.pair_age = 0;
        s.pair_short = false;

        return second and input.throttle >= 0 and v.handling().drift;
    }

    pub fn perfectReady(s: State, fill: f32) bool {
        return s.tier == .yellow and s.zone_hi > 0 and fill <= s.zone_hi and fill >= s.zone_lo;
    }

    pub fn horizon(s: State) f32 {
        if (s.roll_goal == 0) return 0;

        const progress = std.math.clamp(s.roll / s.roll_goal, 0, 1);
        const amount = @min(1, @abs(s.roll_goal) / tau);

        return std.math.sign(s.roll_goal) * horizon_lean * amount * @sin(progress * std.math.pi);
    }

    pub fn clearing(s: State) bool {
        return s.air != .none and s.air_time < clear_time;
    }

    pub fn planted(s: State, grounded: bool) bool {
        return grounded or s.hopping;
    }

    pub fn rest(s: *State) void {
        s.squash = 0;
        s.squash_v = 0;
        s.squash_prev = 0;
        s.front = 0;
        s.front_v = 0;
        s.rear = 0;
        s.rear_v = 0;
        s.hop = 0;
        s.hopping = false;
        s.landed = 0;
        s.pitch_v = 0;
        s.roll_v = 0;
        s.weight = air_gravity;
    }

    pub fn soaring(s: State, at: Vec3) bool {
        return s.air != .none and at.y > terrain.height(at.x, at.z) + 1.2;
    }

    fn activate(s: *State, v: *Vehicle, t: Tier) void {
        s.tier = t;
        s.since = 0;
        s.serial +%= 1;
        v.boost_start = 0.35;

        if (t != .yellow) {
            s.zone_hi = 0;
            s.zone_lo = 0;
            s.tap_age = tap_window;
            s.tap_full = false;
        }
    }

    fn tap(s: *State, v: *Vehicle) void {
        s.taps +%= 1;

        const second = s.tier == .yellow and s.tap_age < tap_window;

        if (second and s.tap_full) {
            s.activate(v, .shock);
        } else if (s.perfectReady(v.nitro)) {
            s.activate(v, .blue);
        } else if (second and v.nitro > 0) {
            s.activate(v, .orange);
        } else if (s.tier == .off and v.nitro > boost_min) {
            // The first press starts draining the meter before the second can arrive.
            s.tap_full = v.nitro >= shock_need;
            s.tap_age = 0;
            s.activate(v, .yellow);
            s.zone_hi = v.nitro - @min(0.13, v.nitro * 0.42);
            s.zone_lo = v.nitro - @min(0.28, v.nitro * 0.78);
        } else if (s.tier == .off) {
            s.denied +%= 1;
        } else if (s.tier == .yellow) {
            s.tap_full = false;
            s.tap_age = 0;
        }
    }

    fn trick(s: *State, v: *Vehicle, steer: f32) void {
        const side: f32 = if (steer < -0.2) -1 else 1;

        const car = !v.twoWheeled();
        const in_air = s.air == .jump and !v.grounded and s.air_left > @as(f32, if (car) 0.3 else 0.62);

        if ((!v.grounded and !in_air) or s.air == .barrel or @abs(v.speed) <= 9 or s.spin_wait > 0 or s.spinning()) return;

        s.spin_goal = side * tau;
        s.spin_elapsed = 0;
        s.spin_duration = if (car) (if (in_air) @min(spin_time, s.air_left - 0.06) else spin_time) else if (in_air) @min(whip_time, s.air_left - 0.1) else spin_time;
        s.spin_wait = spin_cool;

        s.whirl_flying = in_air;

        if (!car) return;

        s.whirl_pace = @abs(v.speed);
        s.whirl_road = 0;
        s.whirl_shove = !in_air;
        s.whirls = 0;
        v.drift_dir = 0;
        v.drift_time = 0;
        v.drift_slack = 0;
        v.drift_out = 0;
    }
};

pub fn ghosting(a: *Vehicle, b: *Vehicle) bool {
    if (a.rush.ghost <= 0 and b.rush.ghost <= 0) return false;

    for ([_]*Vehicle{ a, b }) |v| {
        if (v.rush.ghost > 0) v.rush.ghost = @max(v.rush.ghost, 2 * tick);
    }

    return true;
}

pub fn whirlAt(t: f32) f32 {
    const last: usize = whirl_curve.len - 1;
    const x = std.math.clamp(t / whirl_step, 0, @as(f32, @floatFromInt(last)));
    const i = @min(@as(usize, @intFromFloat(x)), last - 1);
    const u = x - @as(f32, @floatFromInt(i));
    const a = whirl_curve[i];
    const b = whirl_curve[i + 1];
    const ma = if (i == 0) 0 else (b - whirl_curve[i - 1]) * 0.5;
    const mb = if (i + 2 > last) 0 else (whirl_curve[i + 2] - a) * 0.5;

    return (a + (ma + (3 * (b - a) - 2 * ma - mb + (2 * (a - b) + ma + mb) * u) * u) * u) * degree;
}

pub fn whirlTime(angle: f32) f32 {
    var lo: f32 = 0;
    var hi: f32 = whirl_time;

    for (0..14) |_| {
        const mid = (lo + hi) * 0.5;

        if (whirlAt(mid) < angle) lo = mid else hi = mid;
    }

    return (lo + hi) * 0.5;
}

pub fn whirlNext(spin: f32, seconds: f32, flying: bool) f32 {
    if (spin == 0) return 0;

    const side: f32 = std.math.sign(spin);
    const at = @abs(spin);

    if (flying) return side * @mod(at + seconds * tau / whirl_air, tau);

    const t = whirlTime(at) + seconds;

    return if (t >= whirl_time) 0 else side * whirlAt(t);
}

pub fn swing(v: Vehicle, spin: f32) Vec3 {
    const at = @abs(spin);

    if (!v.rush.whirl_shove or spin * v.rush.spin_goal <= 0 or at > 2.7 or v.twoWheeled()) return .{};

    const u = std.math.clamp((at - 1.3) / 1.2, 0, 1);
    const fade = 1 - u * u * (3 - 2 * u);
    const length = v.spec().length;
    const back = if (at < std.math.pi / 2.0) @sin(at * 2) else 0;

    return v.right().scale(-@sin(spin) * length * 0.27 * fade).add(v.forward().scale(-back * length * 0.24));
}

pub fn swayed(v: Vehicle, alpha: f32) Vec3 {
    return swing(v, v.rush.spin_prev).lerp(swing(v, v.rush.spin), alpha);
}

pub fn whirlPush(v: Vehicle) f32 {
    const s = v.rush;

    return if (s.tier == .off and v.speed > s.whirl_pace * whirl_keep) 0.02 else whirl_drive;
}

pub fn leaning(v: Vehicle, spin: f32) f32 {
    if (v.twoWheeled()) return 0;

    const u = std.math.clamp(v.rush.whirl_road / 0.18, 0, 1);

    return -whirl_lean * v.right().dot(math.flatDir(v.yaw - spin)) * u * u * (3 - 2 * u) * std.math.clamp(@abs(v.speed) / 25, 0, 1);
}

pub fn whirl(v: *Vehicle, dt: f32) void {
    const s = &v.rush;

    if (v.twoWheeled()) return;

    s.spin_prev = s.spin;

    if (s.spin_goal == 0) {
        s.spin = 0;

        return;
    }

    const side: f32 = std.math.sign(s.spin_goal);
    const was = @abs(s.spin);
    const planted = s.planted(v.grounded);
    var now = was;

    if (!planted) {
        s.spin_elapsed += dt;
        s.whirl_flying = true;
        now += dt * tau / whirl_air * std.math.clamp(0.3 + s.spin_elapsed / 0.12, 0, 1);
    } else {
        s.spin_elapsed = (if (s.whirl_flying) whirlTime(was) else s.spin_elapsed) + dt;
        s.whirl_flying = false;
        s.whirl_road += dt;
        now = @max(was, whirlAt(s.spin_elapsed));

        if (s.spin_elapsed >= whirl_time) now = tau;
    }

    const paid = std.math.clamp(now / degree, 265, 340) - std.math.clamp(was / degree, 265, 340);

    v.nitro = @min(1, v.nitro + whirl_pay * paid / 75);

    if (was < whirl_call * degree and now >= whirl_call * degree and s.stun <= 0) {
        s.whirls +|= 1;
        s.spins +%= 1;
    }

    s.spin = side * now;

    if (now < tau) return;

    s.spin_prev -= side * tau;
    s.spin -= side * tau;
    s.whirl_shove = false;

    if (!planted) return;

    s.spin = 0;
    s.spin_goal = 0;
    s.spin_wait = @max(s.spin_wait, 0.7);
}

pub fn control(v: *Vehicle, input: vehicle.Input, dt: f32) void {
    const s = &v.rush;

    s.dry = @max(0, s.dry - dt);
    s.ghost = @max(0, s.ghost - dt);
    s.tap_age += dt;
    s.since += dt;
    s.guard = @max(0, s.guard - dt);
    s.spin_wait = @max(0, s.spin_wait - dt);
    s.stun = @max(0, s.stun - dt);
    v.boost_start = @max(0, v.boost_start - dt);

    if (s.wreck > 0) {
        s.wreck = @max(0.001, s.wreck - dt);
        s.tier = .off;
        v.boosting = false;

        return;
    }

    const pair = s.paired(v, input, dt);
    const tricked = pair or (input.trick and !s.trick_held);
    const whirling = s.spinning() and !v.twoWheeled();
    const handbrake = input.brake and !whirling and v.drift_dir == 0 and (@abs(input.steer) <= vehicle.racephys.drift_steer or v.speed < vehicle.racephys.drift_entry);
    const braking = handbrake or input.throttle < -0.3;

    s.trick_held = input.trick;

    boostControl(v, input, braking, dt);
    if (tricked) s.trick(v, input.steer);
}

// Battle shares the tap windows, burn curves and recharge, but its
// handbrake must never trigger the racing stunt controller.
pub fn battleControl(v: *Vehicle, input: vehicle.Input, dt: f32) void {
    v.rush.tap_age += dt;
    v.rush.since += dt;
    v.boost_start = @max(0, v.boost_start - dt);
    boostControl(v, input, input.brake or input.throttle < -0.3, dt);
    v.nitro = @min(1, v.nitro + dt * slideCharge(v.*));
}

fn boostControl(v: *Vehicle, input: vehicle.Input, braking: bool, dt: f32) void {
    const s = &v.rush;
    const tapped = input.boost and !s.held;
    s.held = input.boost;
    const barred = braking or s.dry > 0;

    if (tapped and barred) s.denied +%= 1;
    if (tapped and !barred) s.tap(v);

    if (input.shock and !barred and s.tier != .shock and v.nitro >= shock_need) s.activate(v, .shock);

    if (braking or v.speed < -0.5) {
        s.tier = .off;
        s.tap_age = tap_window;
        s.tap_full = false;
    }

    if (s.tier != .off) {
        v.nitro = @max(0, v.nitro - dt / tune(s.tier).burn);
        s.idle = 0;

        if (v.nitro <= 0) s.tier = .off;
    } else {
        s.idle += dt;

        if (s.idle > passive_delay) v.nitro = @min(1, v.nitro + dt * passive_refill);
    }

    v.nitro_idle = s.idle;
    v.boosting = s.tier != .off;
}

pub fn slideCharge(v: Vehicle) f32 {
    const p = vehicle.racephys;

    if (v.drift_dir != 0) return if (v.rush.tier == .off and v.drift_time > p.drift_fill_wait) p.drift_fill else 0;

    return if (v.drift_out <= 0 and (v.grounded or (v.rush.air == .none and v.aloft < vehicle.stick.slide_coast)) and @abs(v.side) > 2.2 and v.speed > 10) p.drift_charge else 0;
}

fn predict(v: Vehicle) f32 {
    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
    const step: f32 = 1.0 / 30.0;
    var t: f32 = step;

    while (t < 4) : (t += step) {
        if (above(v, vel, t) > 0) continue;

        var lo = t - step;
        var hi = t;

        for (0..7) |_| {
            const mid = (lo + hi) * 0.5;

            if (above(v, vel, mid) > 0) lo = mid else hi = mid;
        }

        return hi;
    }

    return 4;
}

fn above(v: Vehicle, vel: Vec3, t: f32) f32 {
    const y = v.pos.y + v.vy * t - 0.5 * v.rush.weight * t * (t + tick);

    return y - terrain.height(v.pos.x + vel.x * t, v.pos.z + vel.z * t);
}

pub fn after(v: *Vehicle, dt: f32) void {
    const s = &v.rush;

    s.roll_prev = s.roll;

    if (v.twoWheeled()) s.spin_prev = s.spin;

    if (s.air == .none) {
        if (v.speed > 6) {
            if (ramps.launched(v.prev, v.pos)) |r| launch(v, r, dt) else {
                if (v.grounded) magnet(v, dt);

                tip(v, dt);
            }
        }
    } else if (!v.grounded) {
        s.air_time += dt;
        s.air_left = predict(v.*);
        s.sink = -v.vy;
        v.yaw_rate *= @exp(-dt * 9);
        v.side *= @exp(-dt * 3);

        if (s.air_time < steady_time) {
            const off = std.math.atan2(@sin(s.heading - v.yaw), @cos(s.heading - v.yaw));

            v.yaw += std.math.clamp(off * 12, -3.2, 3.2) * dt;
        } else follow(v, dt);

        if (v.twoWheeled()) {
            v.lean *= @exp(-dt * 5);
            v.wheelie *= @exp(-dt * 7);
            v.slip = 0;
        }
    } else {
        s.flown = s.air_time;
        const attitude = s.bank + s.roll;

        s.roll = std.math.atan2(@sin(attitude), @cos(attitude));
        s.roll_prev = s.roll;

        if (!v.twoWheeled()) {
            v.roll -= v.ground_roll;
            v.ground_roll = 0;
            v.before.roll -= v.before.ground_roll;
            v.before.ground_roll = 0;
        }

        s.roll_goal = 0;
        s.bank = 0;
        s.lands +%= 1;
        s.air = .none;
        s.air_left = 0;
        s.settle = land_settle;
        v.yaw_kick = 0;
    }

    springs(v, dt);

    if (s.air != .none and (s.roll_goal != 0 or s.bank != 0)) {
        const rest = @abs(s.roll_goal - s.roll);
        const two = v.twoWheeled();
        const time = @max(if (two) s.air_left - flip_early else s.air_left + rollOver(s.roll_goal), 0.10);
        const nominal = if (two) flip_ease * rest / time else @min(s.roll_rate, roll_settle * rest);
        const rate = @min(if (two) flip_cap else 9, @max(nominal, rest / time)) * math.clamp01(0.35 + 0.65 * s.air_time / spin_up);

        const was = s.bank + s.roll;

        s.roll = math.approach(s.roll, s.roll_goal, rate * dt);
        payRoll(v, @abs(was), @abs(s.bank + s.roll));

        if (!v.twoWheeled()) {
            v.roll += s.bank - v.ground_roll;
            v.ground_roll = s.bank;
        }
    } else {
        s.roll = math.approach(s.roll, 0, std.math.clamp(@abs(s.roll) * 8, 2.6, 10) * dt);
    }

    if (v.twoWheeled() and s.spin_goal != 0) {
        s.spin_elapsed += dt;
        const t = @min(s.spin_elapsed / s.spin_duration, 1);
        const eased = t + 0.65 * (t * t * (3 - 2 * t) - t);
        s.spin = s.spin_goal * eased;

        if (t == 1) {
            // Interpolate across the equivalent angles for the last render tick.
            s.spin_prev -= s.spin_goal;
            s.spin = 0;
            s.spin_goal = 0;

            if (s.stun <= 0) s.spins +%= 1;
        }
    }
}

pub const land_time: f32 = 0.6;
const land_soft: f32 = 1.8;
const load_push: f32 = 20;
const extend_push: f32 = 0.4;
const land_turn: f32 = 4;
const land_rate: f32 = 10.5;
pub const bike_rate: f32 = 19;
const land_stiff: f32 = 21;
const land_fall: f32 = 11;
const land_damp: f32 = 0.08;
const land_push: f32 = 1.12;
const land_least: f32 = 0.2;
const bike_travel: f32 = 1.3;
const bike_deep: f32 = 0.16;
const second_soon: f32 = 0.03;
const second_slow: f32 = 0.7;
const second_late: f32 = 0.045;

pub fn springs(v: *Vehicle, dt: f32) void {
    const s = &v.rush;

    s.settle = @max(0, s.settle - dt);
    s.landed = @max(0, s.landed - dt);

    if (!v.twoWheeled()) {
        const long = longtravel.of(v.kind);
        const rest: f32 = if (v.grounded or s.hopping) 0 else if (long) |l| l.hang else hang;

        s.squash_prev = s.squash;

        if (long) |l| {
            longtravel.rough(v, l, dt);
            flex(&s.front, &s.front_v, &s.struck[0], rest, l, dt);
            flex(&s.rear, &s.rear_v, &s.struck[1], rest, l, dt);
        } else {
            sway(&s.front, &s.front_v, &s.struck[0], rest, land_rate, dt);
            sway(&s.rear, &s.rear_v, &s.struck[1], rest, land_rate, dt);
        }

        if (v.droop > 0) extend(v) else if (v.grounded and s.landed <= 0) {
            const push = (1 - v.load) * load_push * dt;

            s.front_v += push;
            s.rear_v += push;
        }

        s.squash = (s.front + s.rear) * 0.5;
        s.squash_v = (s.front_v + s.rear_v) * 0.5;
    }

    if (s.second > 0) {
        s.second -= dt;

        if (s.second <= 0) compress(v, 1 - s.first, s.force);
    }

    rebound(v);
}

pub fn extend(v: *Vehicle) void {
    const s = &v.rush;
    const gap = std.math.clamp(v.droop - (s.front + s.rear) * 0.5, -0.06, 0.03);
    const pace = std.math.clamp(v.climb, -extend_push, 0);

    s.front += gap;
    s.rear += gap;
    s.front_v = pace;
    s.rear_v = pace;
}

fn flex(x: *f32, speed: *f32, struck: *bool, rest: f32, long: *const longtravel.Long, dt: f32) void {
    if (struck.* and x.* > 0) {
        x.* += @min(speed.*, -x.* * land_fall) * dt;

        return;
    }

    struck.* = false;

    const off = x.* - rest;
    const rate = if (off < 0 and rest <= 0) long.stiff else long.settle;
    const share: f32 = if (rest > 0) 1 else if (off > 0 and speed.* < 0) 0.72 else long.damp;

    speed.* -= (rate * off + 2 * share * speed.*) * rate * dt;
    x.* += speed.* * dt;
    longtravel.stop(long, x, speed);
}

pub fn sway(x: *f32, speed: *f32, struck: *bool, rest: f32, lift: f32, dt: f32) void {
    if (struck.* and x.* > 0) {
        x.* += @min(speed.*, -x.* * land_fall) * dt;

        return;
    }

    struck.* = false;

    const off = x.* - rest;
    const rate = if (off < 0 and rest <= 0) land_stiff else lift;
    const share: f32 = if (rest > 0 or (off > 0 and speed.* < 0)) 1 else land_damp;

    speed.* -= (rate * off + 2 * share * speed.*) * rate * dt;
    x.* += speed.* * dt;
}

fn compress(v: *Vehicle, axle: u8, load: f32) void {
    const s = &v.rush;
    const depth = if (v.twoWheeled()) blk: {
        const ride = vehicle.rideOf(v.kind);

        break :blk @min((if (axle == 0) ride.front else ride.rear) * bike_travel, bike_deep);
    } else vehicle.arches[v.kind][axle];
    const stiff = if (longtravel.of(v.kind)) |long| long.stiff * 1.25 else land_stiff;
    const push = -depth * stiff * land_push * (land_least + (1 - land_least) * load);

    if (axle == 0) s.front_v = push else s.rear_v = push;

    s.struck[axle] = true;
}

pub fn touch(v: *Vehicle, sink: f32, pitch: f32, roll: f32) void {
    const s = &v.rush;
    const p = vehicle.racephys;
    const flip = std.math.atan2(@sin(s.bank + s.roll), @cos(s.bank + s.roll));
    const two = v.twoWheeled();
    const side = std.math.clamp(if (two) 0 else flip + v.roll - v.ground_roll - roll, -0.4, 0.4);
    const load = math.clamp01(sink / hop_full);

    s.hop = if (s.hopping or longtravel.is(v.kind)) 0 else hop_rise * math.clamp01((sink - hop_from) / (hop_full - hop_from));
    s.hopping = false;
    s.weight = air_gravity;

    if (sink > land_soft) {
        const gap = pitch - v.ground_pitch;

        s.first = if (gap >= 0) 0 else 1;
        s.second = second_soon + @min(@abs(gap) * second_slow, second_late);
        s.landed = land_time;
        s.force = load;
        s.bumps +%= 1;
        s.pitch_v += std.math.clamp(gap * land_turn, -1, 1) * load;
        compress(v, s.first, load);
    }

    if (two) s.hop *= vehicle.rideOf(v.kind).hop else v.body_roll_v += load * side * p.land_tilt;
}

fn rebound(v: *Vehicle) void {
    const s = &v.rush;

    if (s.hopping and v.vy < -hop_rise - 1.5) s.hopping = false;

    if (s.hop <= 0 or !v.grounded or s.squash_v <= 0 or s.squash < -0.012) return;

    const next = v.pos.add(v.forward().scale(v.speed * hop_ahead));
    const climb = if (v.racing) (terrain.height(next.x, next.z) - terrain.height(v.pos.x, v.pos.z)) / hop_ahead else v.speed * @tan(v.ground_pitch);

    v.vy = climb + s.hop;
    v.grounded = false;
    s.weight = hop_gravity;
    s.hop = 0;
    s.hopping = true;
}

pub fn flightPitch(v: *Vehicle, dt: f32) void {
    const s = &v.rush;
    const pace = @max(@abs(v.speed), 8);
    const glide = std.math.clamp(std.math.atan2(v.vy, pace) * glide_share, -0.45, 0.45);
    const near = math.clamp01(1 - s.air_left / level_time);
    const at = v.pos.add(v.forward().scale(pace * s.air_left));
    const step = v.forward().scale(1.5);
    const slope = std.math.atan2(terrain.height(at.x + step.x, at.z + step.z) - terrain.height(at.x - step.x, at.z - step.z), 3);
    const want = glide + (slope - glide) * (1 - level_keep) * near;
    const was = v.ground_pitch;

    v.ground_pitch += (want - v.ground_pitch) * @min(1, dt * (glide_rate + 6 * near));
    s.pitch_v = (v.ground_pitch - was) / dt;
}

pub fn regaining(s: State) bool {
    return s.air == .none and s.settle > land_settle - regain_time;
}

fn rollOver(goal: f32) f32 {
    return roll_over / @max(1, @round(@abs(goal) / tau));
}

fn rollDue(angle: f32) f32 {
    const turn = @floor(angle / tau);
    const part = (angle - turn * tau) * 180 / std.math.pi;

    return turn + math.clamp01((part - roll_call) / (roll_paid - roll_call));
}

fn payRoll(v: *Vehicle, was: f32, now: f32) void {
    const s = &v.rush;

    if (s.air != .barrel) return;

    s.turns = @intFromFloat(@floor(now / tau + 1 - roll_call / 360));

    if (!s.wrecked()) v.nitro = @min(1, v.nitro + roll_pay * @max(0, rollDue(now) - rollDue(was)));
}

fn deckTilt(v: Vehicle, r: ramps.Ramp, ahead: f32) f32 {
    const track = v.spec().width * 0.4;
    const side = v.right().scale(track);
    const at = v.pos.add(v.forward().scale(ahead));

    return std.math.atan2(r.deck(at.x + side.x, at.z + side.z) - r.deck(at.x - side.x, at.z - side.z), track * 2);
}

fn tip(v: *Vehicle, dt: f32) void {
    for (ramps.active()) |r| {
        const q = r.local(v.pos.x, v.pos.z);

        if (q[0] < 0 or q[0] > r.length or @abs(q[1]) > r.width * 0.5 + v.spec().width * 0.5) continue;

        const want = deckTilt(v.*, r, 0);
        const entry = std.math.clamp(q[0] / 1.5, 0, 1) * @min(1, dt * 60);

        const tilt = (want - v.ground_roll) * entry;
        v.ground_roll += tilt;
        v.roll += tilt;

        return;
    }
}

fn follow(v: *Vehicle, dt: f32) void {
    const t = &route.track;

    if (t.count == 0) return;

    const s = &v.rush;
    const lead = std.math.clamp(s.air_left, 0.3, 0.9);
    const pace = @max(v.speed, 8);
    const now = t.project(v.pos, s.hint, 24);
    const here = t.project(v.pos.add(v.forward().scale(pace * lead)), now.index, 32);
    const sample = t.at(here.index);
    const lateral = std.math.clamp(now.lateral, @min(-sample.left + 2.4, 0), @max(sample.width_right - 2.4, 0));
    const to = t.point(here.distance, lateral).sub(v.pos);
    const want = std.math.atan2(to.x, to.z);
    const off = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));
    const ease = std.math.clamp((s.air_time - steady_time) * 4, 0, 1);

    s.hint = @intCast(now.index);

    if (@abs(off) > 0.9) return;

    v.yaw += std.math.clamp(off * 3, -1.1, 1.1) * ease * dt;
}

fn magnet(v: *Vehicle, dt: f32) void {
    for (ramps.active()) |r| {
        const q = r.local(v.pos.x, v.pos.z);

        if (q[0] < -18 or q[0] > r.length - 0.2) continue;

        const on = q[0] > 0;
        const wide = r.width * 0.5 + if (on) @as(f32, 0.2) else 0.55;

        if (@abs(q[1]) > wide) continue;

        const want = std.math.atan2(r.fwd.x, r.fwd.z) + std.math.clamp(q[1] * (if (on) @as(f32, 0.05) else 0.11), -0.32, 0.32);
        const off = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

        if (@abs(off) > 0.62 or (!on and @abs(v.steer) > 0.12)) continue;

        const pull = if (on) @as(f32, 1) else std.math.clamp((q[0] + 18) / 12, 0, 1);

        v.yaw += std.math.clamp(off * 6, -2.4, 2.4) * pull * dt;
        v.yaw_rate *= @exp(-dt * 7 * pull);
        v.side *= @exp(-dt * 7 * pull);

        return;
    }
}

fn launch(v: *Vehicle, r: *const ramps.Ramp, dt: f32) void {
    const s = &v.rush;

    v.side = 0;
    v.yaw_rate = 0;
    v.yaw_kick = 0;

    const ahead = std.math.atan2(r.fwd.x, r.fwd.z);

    s.heading = ahead + std.math.clamp(std.math.atan2(@sin(v.yaw - ahead), @cos(v.yaw - ahead)), -0.05, 0.05);

    const climb = climbRates(v.*, r.*);

    s.air = if (r.kind == .barrel) .barrel else .jump;
    s.hint = if (route.track.count > 0) @intCast(route.track.indexAt(r.distance + r.length)) else 0;
    v.grounded = false;
    const speed = @max(v.speed, 8);
    const target_time: f32 = if (r.kind == .barrel) 2.77 else 1.89;
    const flight = @min(target_time, r.clear * reach_room / speed);
    const at = v.pos.add(v.forward().scale(speed * flight));
    const ground = terrain.height(at.x, at.z);
    const fall = (ground - v.pos.y) / flight;
    const half = 0.5 * (flight + tick);

    s.weight = std.math.clamp((climb.up - fall) / half, air_gravity, air_gravity_cap);
    v.vy = std.math.clamp(climb.up, 0, @min(@max(0, fall + s.weight * half), @sqrt(2 * s.weight * jump_rise[@backingInt(r.kind)])));
    s.hop = 0;
    s.hopping = false;
    v.pos.y = @max(v.pos.y, v.prev.y + v.vy * dt);
    s.carry = v.speed;
    s.turns = 0;
    s.air_time = 0;
    s.air_left = predict(v.*);
    s.roll = 0;
    s.roll_prev = 0;
    s.launches +%= 1;
    s.bank = if (v.twoWheeled()) 0 else v.ground_roll;

    const side = if (v.twoWheeled()) 1 else if (@abs(v.ground_roll) > 0.05) std.math.sign(v.ground_roll) else if (@abs(climb.roll) > 0.1) std.math.sign(climb.roll) else r.side;
    const window = @max(s.air_left - roll_tail, 0.1);
    const plan = if (s.air == .barrel) (if (v.twoWheeled()) flipPlan(s.air_left, vehicle.rideOf(v.kind).flip) else rollPlan(s.bank * side, s.air_left)) else Plan{ .turns = 0, .rate = 0 };
    const turns = if (s.air == .barrel and window > 0.73) @max(plan.turns, 1) else plan.turns;

    s.roll_goal = side * turns * tau - s.bank;
    s.roll_rate = @max(plan.rate, @abs(s.roll_goal) / (s.air_left + rollOver(s.roll_goal)));
}

pub const Plan = struct { turns: f32, rate: f32 };

pub fn rollPlan(tilt: f32, time: f32) Plan {
    const window = time - roll_tail;
    const turns = @min(roll_cap, @floor((window * roll_spin + @max(tilt, roll_deck)) / tau));

    if (window <= 0 or turns < 1) return .{ .turns = 0, .rate = 0 };

    const rest = turns * tau - tilt;

    return .{ .turns = turns, .rate = @max(@min(roll_settle * rest, roll_cap_rate), rest / (time + roll_over)) };
}

pub fn flipPlan(time: f32, quick: f32) Plan {
    const window = time - roll_tail;

    if (window < 0.73) return .{ .turns = 0, .rate = 0 };

    const turns = std.math.clamp(@floor((window * flip_rate * quick + 0.6) / tau), 1, 2);

    return .{ .turns = turns, .rate = turns * tau / @max(time - flip_early, 0.1) };
}

pub const Climb = struct { up: f32, roll: f32 };

pub fn climbRates(v: Vehicle, r: ramps.Ramp) Climb {
    const track: f32 = if (v.twoWheeled()) bike_track else v.spec().width * 0.8;
    const u = r.local(v.pos.x, v.pos.z)[1];
    const across = v.right().dot(r.right);
    const reach = track * 0.5 * across;
    const left = surfaceSlope(r, u - reach);
    const right = surfaceSlope(r, u + reach);

    return .{ .up = v.speed * (left + right) * 0.5, .roll = v.speed * (right - left) / track };
}

fn surfaceSlope(r: ramps.Ramp, u: f32) f32 {
    const lip = r.point(r.length, u);
    const before = r.point(r.length - 1, u);

    if (@abs(u) <= r.width * 0.5) return lip.y - before.y;

    return terrain.height(lip.x, lip.z) - terrain.height(before.x, before.z);
}

pub const EventKind = enum(u8) { boost, wreck, pickup, near, launch, land, spin, stray, knock, drift };
pub const Cause = enum(u8) { shock, spin, ram, shot };

fn destroy(state: *race.State, v: *Vehicle, slot: usize) bool {
    if (!state.racing(slot) or state.crashed(slot) or v.rush.wrecked()) return false;

    state.crash(slot);
    v.rush.wreck = wreck_hold;
    v.rush.tier = .off;
    v.rush.air = .none;
    v.rush.roll = 0;
    v.rush.roll_goal = 0;
    v.rush.bank = 0;
    v.rush.spin = 0;
    v.rush.spin_goal = 0;
    v.boosting = false;
    v.speed *= 0.6;
    v.side *= 0.3;

    if (v.twoWheeled()) vehicle.fall(v);

    return true;
}

pub fn blow(state: *race.State, v: *Vehicle, slot: usize, by: usize, vel: Vec3) bool {
    if (v.rush.immune()) return false;

    const at = v.center();

    if (!destroy(state, v, slot)) return false;

    v.rush.blast = true;
    v.rush.blast_by = @intCast(by);
    v.rush.blast_at = at;
    v.rush.blast_vel = vel;

    return true;
}

pub const Event = struct {
    kind: EventKind,
    from: u8,
    to: u8 = none,
    at: Vec3 = .{},
    vel: Vec3 = .{},
    value: f32 = 0,
    tier: Tier = .off,
    cause: Cause = .shock,
};

pub const none: u8 = 255;
pub const slots = race.racer_count;
pub const event_cap = 64;
pub const max_bottles = 48;
const bottle_return: f32 = 7;
const bottle_gain: f32 = 0.3;

pub const Bottle = struct { pos: Vec3 = .{}, distance: f32 = 0, lateral: f32 = 0, wait: f32 = 0 };

const Seen = struct {
    serial: u8 = 0,
    launches: u8 = 0,
    lands: u8 = 0,
    spins: u8 = 0,
    drifts: u8 = 0,
    resets: u16 = 0,
    out: bool = false,
    fill: f32 = start_fill,
    near_wait: f32 = 0,
};

const Pass = struct { start: i8 = 0, near: bool = false, paid: bool = false };

pub const near_speed: f32 = 15;
const pass_reach: f32 = 25;

const Bot = struct {
    think: f32 = 0,
    second: f32 = -1,
};

pub const Field = struct {
    events: [event_cap]Event = undefined,
    head: u32 = 0,
    bottles: [max_bottles]Bottle = @splat(.{}),
    bottle_count: usize = 0,
    seen: [slots]Seen = @splat(.{}),
    bots: [slots]Bot = @splat(.{}),
    knockdowns: [slots]u16 = @splat(0),
    passes: [slots][slots]Pass = @splat(@splat(.{})),
    tick: u32 = 0,
    seed: u32 = 1,
    peaceful: bool = false,

    pub fn start(f: *Field, cars: []Vehicle) void {
        const calm = f.peaceful;

        f.* = .{ .peaceful = calm };
        ramps.load(terrain.current);

        for (cars[0..@min(slots, cars.len)]) |*v| {
            v.rush = .{ .guard = guard_time };
            v.nitro = start_fill;
        }

        f.place();
    }

    fn place(f: *Field) void {
        const t = &route.track;
        const lanes = [_]f32{ -2.8, 2.6, 0.2 };
        var d: f32 = 90;
        var k: usize = 0;

        while (d < t.length - 40 and f.bottle_count + 2 <= max_bottles) : (d += 125) {
            var clear = true;

            for (ramps.spots(terrain.current)) |r| {
                if (d > r.distance - 30 and d < r.distance + 95) clear = false;
            }

            if (!clear) continue;

            for (0..2) |j| {
                const along = d + @as(f32, @floatFromInt(j)) * 9;
                const sample = t.at(t.indexAt(along));
                const lateral = std.math.clamp(lanes[k % lanes.len], -sample.left + 1.6, sample.width_right - 1.6);
                var pos = t.point(along, lateral);

                pos.y = terrain.height(pos.x, pos.z);
                f.bottles[f.bottle_count] = .{ .pos = pos, .distance = along, .lateral = lateral };
                f.bottle_count += 1;
            }

            k += 1;
        }
    }

    pub fn emit(f: *Field, e: Event) void {
        f.events[f.head % event_cap] = e;
        f.head +%= 1;
    }

    pub fn event(f: *const Field, cursor: *u32) ?Event {
        if (f.head -% cursor.* > event_cap) cursor.* = f.head -% event_cap;

        if (cursor.* == f.head) return null;

        const e = f.events[cursor.* % event_cap];

        cursor.* +%= 1;

        return e;
    }

    pub fn prepare(f: *Field, state: *const race.State, cars: []Vehicle) void {
        for (cars[0..@min(slots, cars.len)], 0..) |*v, i| {
            const seen = &f.seen[i];
            const out = state.crashed(i);

            if (state.racers[i].resets != seen.resets or (seen.out and !out)) {
                v.nitro = if (seen.out) seen.fill else @min(seen.fill, reset_fill);
                v.rush = .{ .guard = guard_time, .dry = dry_time, .ghost = ghost_time };
                seen.serial = 0;
                seen.launches = 0;
                seen.lands = 0;
                seen.spins = 0;
                seen.drifts = v.drifts;
            }

            if (state.phase == .countdown) v.rush.guard = guard_time;

            seen.resets = state.racers[i].resets;
            seen.out = out;
        }
    }

    pub fn step(f: *Field, state: *race.State, cars: []Vehicle, dt: f32) void {
        f.tick +%= 1;

        const n = @min(slots, cars.len);

        for (f.bottles[0..f.bottle_count]) |*b| b.wait = @max(0, b.wait - dt);

        if (state.phase == .countdown) return;

        for (cars[0..n], 0..) |*v, i| {
            const seen = &f.seen[i];
            const s = &v.rush;

            seen.near_wait = @max(0, seen.near_wait - dt);

            if (!s.wrecked()) {
                v.nitro = @min(1, v.nitro + dt * slideCharge(v.*));

                if (s.air != .none and !v.grounded) v.nitro = @min(1, v.nitro + dt * vehicle.racephys.air_charge);

                if (s.air != .none or s.settle > 0) guide(state, v, i, dt);

                f.collect(v, i);
            }

            if (s.lands != seen.lands and !v.remote) f.recover(state, v.*, i);

            f.watch(v, i);
            seen.fill = v.nitro;
        }

        for (0..n) |i| slipstream(state, cars[0..n], i, dt);

        if (f.peaceful) return;

        for (0..n) |a| {
            for (a + 1..n) |b| f.meet(state, cars, a, b);
        }
    }

    fn slipstream(state: *const race.State, cars: []Vehicle, i: usize, dt: f32) void {
        const v = &cars[i];
        const s = &v.rush;
        var pull: f32 = 0;

        if (v.speed > draft_speed and state.racing(i) and !s.wrecked()) {
            const fwd = v.forward();
            const right = v.right();

            for (cars, 0..) |other, j| {
                if (j == i or other.speed < draft_speed or other.rush.wrecked()) continue;

                const d = other.pos.sub(v.pos);
                const ahead = d.dot(fwd);

                if (ahead < 4 or ahead > draft_reach or @abs(d.y) > 2) continue;

                const off = @abs(d.dot(right));

                if (off < 1.7) pull = @max(pull, math.clamp01((draft_reach - ahead) / 8) * math.clamp01((1.7 - off) / 0.5));
            }
        }

        s.draft = math.approach(s.draft, pull, dt / @as(f32, if (pull > s.draft) 0.8 else 0.5));
        s.draft_time = if (s.draft > 0.5) s.draft_time + dt else 0;
    }

    fn watch(f: *Field, v: *Vehicle, i: usize) void {
        const seen = &f.seen[i];
        const s = v.rush;
        const from: u8 = @intCast(i);

        if (s.blast) {
            v.rush.blast = false;
            f.knockdowns[s.blast_by] += 1;
            f.emit(.{ .kind = .wreck, .from = s.blast_by, .to = from, .at = s.blast_at, .vel = s.blast_vel, .tier = .orange, .cause = .shot });
        }

        if (s.serial != seen.serial) {
            seen.serial = s.serial;
            f.emit(.{ .kind = .boost, .from = from, .at = v.center(), .tier = s.tier });
        }

        if (s.launches != seen.launches) {
            seen.launches = s.launches;
            f.emit(.{ .kind = .launch, .from = from, .at = v.pos });
        }

        if (s.lands != seen.lands) {
            seen.lands = s.lands;
            f.emit(.{ .kind = .land, .from = from, .at = v.pos, .value = s.flown, .to = s.turns });
        }

        if (v.drifts != seen.drifts) {
            seen.drifts = v.drifts;

            if (v.drift_clean) v.nitro = @min(1, v.nitro + vehicle.racephys.drift_bonus);

            f.emit(.{ .kind = .drift, .from = from, .at = v.center(), .value = v.drift_last, .tier = if (v.drift_clean) .blue else .off });
        }

        if (s.spins != seen.spins) {
            seen.spins = s.spins;

            if (v.twoWheeled()) v.nitro = @min(1, v.nitro + bike_pay);

            f.emit(.{ .kind = .spin, .from = from, .at = v.center(), .value = @floatFromInt(s.whirls) });
        }
    }

    fn recover(f: *Field, state: *race.State, v: Vehicle, i: usize) void {
        const t = &route.track;

        if (t.count == 0) return;

        const racer = state.racers[i];
        const here = t.project(v.pos, racer.hint, 40);
        const sample = t.at(here.index);
        const outside = here.lateral < -sample.left - 2.5 or here.lateral > sample.width_right + 2.5;

        if (!outside and terrain.rail(v.pos.x, v.pos.z) >= -0.4 and v.pos.y >= sample.pos.y - 6) return;

        state.requestResetSlot(i);
        f.emit(.{ .kind = .stray, .from = @intCast(i), .at = v.pos, .value = here.lateral });
    }

    fn collect(f: *Field, v: *Vehicle, i: usize) void {
        const reach = v.spec().width * 0.5 + 1.15;

        for (f.bottles[0..f.bottle_count]) |*b| {
            if (b.wait > 0) continue;

            const dx = b.pos.x - v.pos.x;
            const dz = b.pos.z - v.pos.z;

            if (dx * dx + dz * dz > reach * reach or @abs(b.pos.y - v.pos.y) > 3) continue;

            b.wait = bottle_return;
            v.nitro = @min(1, v.nitro + bottle_gain);
            f.emit(.{ .kind = .pickup, .from = @intCast(i), .at = b.pos.add(.{ .y = 0.9 }) });
        }
    }

    fn guide(state: *const race.State, v: *Vehicle, i: usize, dt: f32) void {
        const t = &route.track;

        if (t.count == 0 or v.rush.air != .none or @abs(v.steer) > 0.07) return;

        const lead: f32 = 0.45;
        const velocity_now = v.forward().scale(@max(v.speed, 8));
        const at = v.pos.add(velocity_now.scale(lead));
        const here = t.project(at, t.indexAt(state.racers[i].route_distance + @max(v.speed, 8) * lead), 24);
        const sample = t.at(here.index);
        const low = @min(-sample.left + 2.4, 0);
        const high = @max(sample.width_right - 2.4, 0);
        const lateral = std.math.clamp(here.lateral, low, high);

        if (@abs(lateral - here.lateral) < 0.05) return;

        const to = t.point(here.distance, lateral).sub(v.pos);
        const want = std.math.atan2(to.x, to.z);
        const off = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

        if (@abs(off) > 0.9) return;

        v.yaw += std.math.clamp(off * 3, -0.7, 0.7) * dt;
        v.side *= @exp(-dt * 4);
    }

    fn meet(f: *Field, state: *race.State, cars: []Vehicle, ai: usize, bi: usize) void {
        const a = &cars[ai];
        const b = &cars[bi];

        if (a.rush.wrecked() or b.rush.wrecked() or !state.racing(ai) or !state.racing(bi)) return;

        const d = b.pos.sub(a.pos);
        const flat = Vec3{ .x = d.x, .z = d.z };
        const dist = flat.flatLength();
        const far = (a.spec().length + b.spec().length) * 0.5 + 1.6;

        f.overtake(state, cars, ai, bi, d, dist);

        if (dist > far or dist < 0.001 or @abs(d.y) > 1.8) return;

        const n = flat.scale(1 / dist);
        const gap = dist - extent(a.*, n) - extent(b.*, n);
        const va = velocity(a.*);
        const vb = velocity(b.*);

        if (gap < 0.3) {
            const pa = canSpinAttack(a.*);
            const pb = canSpinAttack(b.*);

            if (pa and !pb and !b.rush.immune()) {
                f.wreck(state, cars, ai, bi, n);
            } else if (pb and !pa and !a.rush.immune()) {
                f.wreck(state, cars, bi, ai, n.neg());
            }

            return;
        }

        if (gap <= 1.1 and va.sub(vb).flatLength() >= 5) f.passes[ai][bi].near = true;
    }

    fn overtake(f: *Field, state: *const race.State, cars: []Vehicle, ai: usize, bi: usize, d: Vec3, dist: f32) void {
        const pass = &f.passes[ai][bi];

        if (dist > pass_reach) {
            pass.* = .{};

            return;
        }

        const along = d.dot(cars[ai].forward());

        if (@abs(along) < 1) return;

        const ahead: i8 = if (along > 0) 1 else -1;

        if (pass.start == 0) pass.start = ahead;
        if (pass.start == ahead or !pass.near or pass.paid) return;

        const i = if (ahead > 0) bi else ai;
        const other = if (ahead > 0) ai else bi;

        for ([_]usize{ i, other }) |k| {
            if (!state.canDrive(k) or cars[k].rush.guard > 0) return;
        }

        if (cars[i].speed < near_speed or f.seen[i].near_wait > 0) return;

        pass.paid = true;
        f.seen[i].near_wait = 2.5;
        cars[i].nitro = @min(1, cars[i].nitro + 0.07);
        f.emit(.{ .kind = .near, .from = @intCast(i), .at = cars[i].center() });
    }

    fn wreck(f: *Field, state: *race.State, cars: []Vehicle, att: usize, vic: usize, n: Vec3) void {
        const a = &cars[att];
        const b = &cars[vic];

        const vel = velocity(a.*).scale(0.5).add(velocity(b.*).scale(0.45)).add(n.scale(7));
        const at = b.center();

        if (!destroy(state, b, vic)) return;

        a.nitro = @min(1, a.nitro + 0.28);
        f.knockdowns[att] += 1;
        f.emit(.{ .kind = .wreck, .from = @intCast(att), .to = @intCast(vic), .at = at, .vel = vel, .tier = a.rush.tier, .cause = .spin });
    }

    fn roll(f: *const Field, slot: usize, salt: u32) f32 {
        var x: u32 = @as(u32, @intCast(slot)) *% 0x9E3779B1 ^ f.tick *% 0x85EBCA77 ^ salt *% 0xC2B2AE35 ^ f.seed;

        x ^= x >> 15;
        x *%= 0x2C1B3C6D;
        x ^= x >> 13;

        return @as(f32, @floatFromInt(x & 0xFFFF)) / 65535.0;
    }

    pub fn botInput(f: *Field, state: *const race.State, cars: []Vehicle, slot: usize, input: *vehicle.Input, limit: f32, dt: f32) void {
        const v = cars[slot];
        const bot = &f.bots[slot];
        const level = state.config.difficulty;
        var press = false;

        input.boost = false;
        input.trick = false;

        if (!state.canDrive(slot) or !state.racing(slot)) return;

        const racer = state.racers[slot];
        const t = &route.track;

        for (ramps.active()) |r| {
            var ahead = r.distance - racer.route_distance;

            if (ahead < -t.length / 2) ahead += t.length;
            if (ahead > t.length / 2) ahead -= t.length;

            if (ahead < -r.length or ahead > 42 or v.speed < 14 or input.throttle <= 0 or (slot + r.kindIndex()) % 4 == 3) continue;

            const off = r.lateral - racer.lateral;
            const want = std.math.atan2(r.fwd.x, r.fwd.z);
            const turn = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

            if (@abs(off) < @max(1.5, ahead * 0.16) + 1 and @abs(turn) < 0.4) {
                const side = std.math.clamp(off * 0.14, -0.45, 0.45);

                input.steer = std.math.clamp(side - turn * 1.5 + input.steer * 0.3, -1, 1);
            }
        }

        if (level != .easy and state.clock > bot_spin_after and v.grounded and v.rush.spin_wait <= 0 and v.speed > 14 and f.tick % 12 == slot % 12) {
            for (cars[0..@min(slots, cars.len)], 0..) |other, j| {
                const person = if (state.referee) state.external[j] else j == race.player_slot;

                if (j == slot or !person or other.rush.wrecked() or other.rush.immune()) continue;

                if (other.pos.sub(v.pos).flatLength() < 3.6) {
                    input.trick = f.roll(slot, 5) < @as(f32, if (level == .hard) 0.35 else 0.15);

                    break;
                }
            }
        }

        bot.think -= dt;

        if (v.rush.since > 0.6 and v.rush.tier != .off and v.rush.tier != .shock and limit < v.speed * 0.96) cars[slot].rush.tier = .off;

        if (v.rush.since > 1.8 and v.rush.tier == .shock and limit < v.speed * 0.66) cars[slot].rush.tier = .off;

        if (bot.second >= 0) {
            bot.second -= dt;

            if (bot.second < 0) press = true;
        } else if (bot.think <= 0) {
            bot.think = 0.28 + f.roll(slot, 1) * 0.3;

            var bend: f32 = 0;

            for ([_]f32{ 8, 28, 50 }) |along| bend = @max(bend, @abs(t.at(t.indexAt(racer.route_distance + along)).curve));

            const straight = bend < 0.016 and @abs(input.steer) < 0.4 and v.speed > 9 and input.throttle > 0.3 and limit > v.speed * 1.12;
            const yellow_need: f32 = switch (level) {
                .easy => 0.7,
                .normal => 0.35,
                .hard => 0.22,
            };

            if (v.rush.perfectReady(v.nitro)) {
                press = f.roll(slot, 2) < @as(f32, switch (level) {
                    .easy => 0,
                    .normal => 0.45,
                    .hard => 0.8,
                });
                bot.think = 0.12;
            } else if (v.rush.tier == .off and straight and v.grounded) {
                const r = f.roll(slot, 4);

                if (level != .easy and v.nitro >= shock_need and r < @as(f32, if (level == .hard) 0.7 else 0.3)) {
                    press = true;
                    bot.second = 0.1;
                } else if (level != .easy and v.nitro > 0.55 and v.nitro < 0.9 and r < @as(f32, if (level == .hard) 0.3 else 0.15)) {
                    press = true;
                    bot.second = 0.1;
                } else if (v.nitro > yellow_need and (level != .hard or v.nitro < 0.8) and r < @as(f32, if (level == .easy) 0.25 else 0.5)) {
                    press = true;
                }
            }
        } else if (v.rush.perfectReady(v.nitro) and bot.think > 0.15) {
            bot.think = 0.15;
        }

        input.boost = press;
    }
};

fn velocity(v: Vehicle) Vec3 {
    return v.forward().scale(v.speed).add(v.right().scale(v.side));
}

fn extent(v: Vehicle, n: Vec3) f32 {
    const s = v.spec();

    return @abs(n.dot(v.nose())) * s.length * 0.5 + @abs(n.dot(v.flank())) * s.width * 0.5;
}

fn canSpinAttack(v: Vehicle) bool {
    return !v.rush.stunned() and v.rush.striking();
}

fn testCar(speed: f32) Vehicle {
    var v = vehicle.spawn(0, .{}, 0);

    v.racing = true;
    v.speed = speed;
    v.nitro = 1;

    return v;
}

fn hold(v: *Vehicle, on: bool, seconds: f32) void {
    var t: f32 = 0;

    while (t < seconds) : (t += 1.0 / 60.0) control(v, .{ .throttle = 1, .boost = on }, 1.0 / 60.0);
}

test "every tier burns a full bar for its whole burn time" {
    for ([_]Tier{ .yellow, .blue, .orange, .shock }) |t| {
        var v = testCar(30);
        var lit: f32 = 0;

        v.rush.activate(&v, t);

        while (v.rush.tier != .off and lit < 30) : (lit += 1.0 / 60.0) control(&v, .{ .throttle = 1 }, 1.0 / 60.0);

        try std.testing.expectApproxEqAbs(tune(t).burn, lit, 0.05);
    }
}

test "one tap is yellow and a double tap with a full bar is a shockwave" {
    var v = testCar(20);

    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.yellow, v.rush.tier);

    hold(&v, false, 0.08);
    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.shock, v.rush.tier);
}

test "a double tap on a part bar is orange" {
    var v = testCar(20);

    v.nitro = 0.9;
    hold(&v, true, 0.05);
    hold(&v, false, 0.08);
    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.orange, v.rush.tier);
}

test "a second tap inside the blue marker is perfect nitro" {
    var v = testCar(20);

    v.nitro = 0.8;
    hold(&v, true, 0.05);
    hold(&v, false, 0.2 * tune(.yellow).burn);

    try std.testing.expect(v.rush.perfectReady(v.nitro));

    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.blue, v.rush.tier);
}

test "a double tap while yellow is burning is orange" {
    var v = testCar(20);

    v.nitro = 0.9;
    hold(&v, true, 0.05);
    hold(&v, false, 3.2);
    hold(&v, true, 0.05);
    hold(&v, false, 0.1);
    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.orange, v.rush.tier);
}

test "a slow second tap outside the marker changes nothing" {
    var v = testCar(20);

    v.nitro = 0.8;
    hold(&v, true, 0.05);
    hold(&v, false, 0.45);
    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.yellow, v.rush.tier);
}

test "a low partial bar still allows orange" {
    var v = testCar(20);

    v.nitro = 0.15;
    hold(&v, true, 0.05);
    hold(&v, false, 0.08);
    hold(&v, true, 0.05);

    try std.testing.expectEqual(Tier.orange, v.rush.tier);
}

test "the shockwave button requires a full bar" {
    var low = testCar(20);
    var high = testCar(20);

    low.nitro = 0.999;
    high.nitro = 1;
    control(&low, .{ .throttle = 1, .shock = true }, 1.0 / 60.0);
    control(&high, .{ .throttle = 1, .shock = true }, 1.0 / 60.0);

    try std.testing.expectEqual(Tier.off, low.rush.tier);
    try std.testing.expectEqual(Tier.shock, high.rush.tier);
}

test "braking ends nitro" {
    var v = testCar(20);

    hold(&v, true, 0.05);
    control(&v, .{ .throttle = -1 }, 1.0 / 60.0);

    try std.testing.expectEqual(Tier.off, v.rush.tier);
}

test "braking cancels shockwave and clears a pending double tap" {
    var v = testCar(20);

    hold(&v, true, 0.05);
    control(&v, .{ .throttle = 1, .brake = true }, tick);
    hold(&v, true, 0.05);
    try std.testing.expectEqual(Tier.yellow, v.rush.tier);

    v.nitro = 1;
    control(&v, .{ .throttle = 1, .shock = true }, tick);
    try std.testing.expectEqual(Tier.shock, v.rush.tier);
    control(&v, .{ .throttle = 1, .brake = true }, tick);
    try std.testing.expectEqual(Tier.off, v.rush.tier);
}

test "a flat spin ends facing forward" {
    var v = testCar(20);

    control(&v, .{ .trick = true }, 1.0 / 60.0);

    try std.testing.expect(v.rush.spinning());

    for (0..120) |_| {
        whirl(&v, 1.0 / 60.0);
        after(&v, 1.0 / 60.0);
    }

    try std.testing.expect(!v.rush.spinning());
    try std.testing.expectEqual(@as(f32, 0), v.rush.spin);
}

test "landing rebound cannot extend a finished spin into a second turn" {
    var v = testCar(34);
    v.grounded = false;
    v.rush.hopping = true;
    v.rush.spin_goal = tau;
    v.rush.spin = tau - 0.01;
    v.rush.spin_elapsed = whirl_time - tick * 0.5;
    v.rush.spins = 1;
    whirl(&v, tick);
    try std.testing.expect(!v.rush.spinning());
    try std.testing.expectEqual(@as(u8, 1), v.rush.spins);
}

test "a jump accepts a 360 while there is air left to turn in" {
    var v = testCar(25);
    v.grounded = false;
    v.rush.air = .jump;
    v.rush.air_left = 1;
    control(&v, .{ .trick = true, .steer = -0.5 }, tick);
    try std.testing.expectEqual(@as(f32, -tau), v.rush.spin_goal);

    v.rush = .{ .air = .jump, .air_left = 0.2 };
    control(&v, .{ .trick = true }, tick);
    try std.testing.expect(!v.rush.spinning());

    v.rush = .{ .air = .barrel, .air_left = 1 };
    control(&v, .{ .trick = true }, tick);
    try std.testing.expect(!v.rush.spinning());
}

fn airborne(roll: f32, rise: f32) Vehicle {
    terrain.current = .facility;
    terrain.configure();

    var v = testCar(30);

    v.pos = .{ .x = 0, .y = terrain.height(0, -20) + rise, .z = -20 };
    v.prev = v.pos.sub(.{ .z = 0.5 });
    v.grounded = false;
    v.vy = 2;
    v.ground_roll = roll;

    return v;
}

test "roll plans are whole turns that spin at the asphalt rate and ease to level at touchdown" {
    for ([_]f32{ -0.5, 0, 0.3, 0.6, 1.2 }) |tilt| {
        var time: f32 = 0.3;

        while (time < 4) : (time += 0.05) {
            const plan = rollPlan(tilt, time);

            try std.testing.expectEqual(@round(plan.turns), plan.turns);
            try std.testing.expect(plan.turns <= roll_cap);

            if (plan.turns == 0) {
                try std.testing.expect((time - roll_tail) * roll_spin + @max(tilt, roll_deck) < tau + 1e-3);

                continue;
            }

            const rest = plan.turns * tau - tilt;

            try std.testing.expect(plan.rate * (time + roll_over) >= rest - 1e-3);
            try std.testing.expect(plan.rate <= @max(roll_cap_rate, rest / (time + roll_over)) + 1e-4);
        }
    }

    const deck: f32 = std.math.degreesToRadians(70);
    const short = rollPlan(deck, 0.98 + roll_tail);
    const long = rollPlan(deck, 1.94 + roll_tail);
    const tall = rollPlan(deck, 2.46 + roll_tail);

    try std.testing.expectEqual(@as(f32, 1), short.turns);
    try std.testing.expectEqual(@as(f32, 1), long.turns);
    try std.testing.expectEqual(@as(f32, 2), tall.turns);
    try std.testing.expectApproxEqAbs(@as(f32, 300), std.math.radiansToDegrees(long.rate), 15);
    try std.testing.expectApproxEqAbs(@as(f32, 300), std.math.radiansToDegrees(tall.rate), 1);
}

fn bareForest() void {
    const world = @import("world.zig");

    world.placements = &.{};
    world.scenery = &.{};
    terrain.current = .forest_race;
    terrain.configure();
    route.load(route.current());
    ramps.load(.forest_race);
}

const Flight = struct { entry: f32 = 0, launch: f32 = 0, total: f32 = 0, low: f32 = 99, high: f32 = 0, land: f32 = 0, back: f32 = 0, time: f32 = 0, left: f32 = 0, level: f32 = -1, turns: u8 = 0, nitro: f32 = 0 };

fn flyRamp(index: usize, speed: f32, throttle: f32) Flight {
    bareForest();
    defer ramps.clear();

    const r = ramps.active()[index];
    const from = r.origin.sub(r.fwd.scale(10));
    var v = vehicle.spawn(race.carKind(8), .{ .x = from.x, .y = terrain.height(from.x, from.z), .z = from.z }, std.math.atan2(r.fwd.x, r.fwd.z));
    var out: Flight = .{};
    var road: f32 = 0;

    v.racing = true;
    v.speed = speed;
    v.nitro = 0;

    for (0..600) |_| {
        const was = v.rush;

        if (was.launches == 0) out.entry = v.speed;

        vehicle.step(&v, .{ .throttle = throttle }, &.{}, tick);

        if (v.rush.launches == 0) continue;

        if (was.launches == 0) {
            out.launch = v.speed;
            out.total = @sqrt(v.speed * v.speed + v.vy * v.vy);
        }

        if (v.rush.air != .none) {
            out.low = @min(out.low, v.speed);
            out.high = @max(out.high, v.speed);
            out.time += tick;

            continue;
        }

        if (road == 0) {
            out.land = v.speed;
            out.left = @abs(v.rush.roll);
            out.turns = v.rush.turns;
            out.nitro = v.nitro;
        }

        road += tick;

        if (out.level < 0 and v.rush.roll == 0) out.level = road;

        if (road > 0.3) break;
    }

    out.back = v.speed;

    return out;
}

test "a ramp keeps every bit of speed and full throttle adds more in the air" {
    for (0..2) |i| {
        for ([_]f32{ 28, 36, 45, 54 }) |speed| {
            const f = flyRamp(i, speed, 1);

            try std.testing.expect(f.time > 1);
            try std.testing.expect(f.launch >= f.entry - 0.2);
            try std.testing.expect(f.low >= f.launch - 1e-3);
            try std.testing.expect(f.land > f.launch + 0.3);
            try std.testing.expect(f.back >= f.land - 0.5);
        }
    }

    const coast = flyRamp(0, 45, 0);

    try std.testing.expect(coast.back <= coast.land + 1e-3);
}

test "a barrel ramp pays half a bar for each roll and lands a few degrees short of level" {
    for ([_]f32{ 28, 36, 45, 54 }) |speed| {
        const f = flyRamp(1, speed, 1);
        const left = std.math.radiansToDegrees(f.left);

        const paid = @min(1, roll_pay * @as(f32, @floatFromInt(f.turns)));

        try std.testing.expect(f.turns == 1 or f.turns == 2);
        try std.testing.expect(f.nitro >= paid - 1e-3 and f.nitro < paid + 0.05);
        try std.testing.expect(left > 5 and left < 30);
        try std.testing.expect(f.level > 0 and f.level <= 0.2);
    }

    try std.testing.expect(flyRamp(0, 45, 1).nitro < 0.05);
}

const Landing = struct { rise: f32 = 0, path: f32 = 0, deck: f32 = 0, down: f32 = 0, hop: f32 = 0, hops: u8 = 0, squash: f32 = 0, calm: f32 = 9, touch: f32 = 0, after: f32 = 0, roll: f32 = 0, turns: u8 = 0 };

fn landRamp(kind: u8, index: usize, speed: f32, throttle: f32) Landing {
    bareForest();
    defer ramps.clear();

    const r = ramps.active()[index];
    const from = r.origin.sub(r.fwd.scale(10));
    var v = vehicle.spawn(kind, .{ .x = from.x, .y = terrain.height(from.x, from.z), .z = from.z }, std.math.atan2(r.fwd.x, r.fwd.z));
    var out: Landing = .{};
    var since: f32 = 0;
    var landed = false;

    v.racing = true;
    v.occupied = true;
    v.speed = speed;
    v.nitro = 0;

    for (0..600) |_| {
        const was = v;

        vehicle.step(&v, .{ .throttle = throttle }, &.{}, tick);

        const high = v.pos.y - terrain.height(v.pos.x, v.pos.z);

        if (was.rush.launches == 0 and v.rush.launches == 1) {
            out.path = std.math.atan2(v.vy, v.speed);
            out.deck = std.math.atan2(r.lift(r.length, 0) - r.lift(r.length - 0.5, 0), 0.5);
        }

        if (!landed) {
            if (v.rush.launches == 1) out.rise = @max(out.rise, high);

            if (was.rush.air != .none and v.rush.air == .none) {
                landed = true;
                out.down = -was.vy;
                out.touch = v.speed;
                out.roll = was.rush.roll;
                out.turns = v.rush.turns;
            }

            continue;
        }

        since += tick;

        if (since > 1.6) break;

        if (since < 1.2) {
            out.hop = @max(out.hop, high);
            out.squash = @min(out.squash, v.rush.squash);
        }

        if (!was.rush.hopping and v.rush.hopping) out.hops += 1;

        const still = v.grounded and @abs(v.rush.squash) < 0.012 and @abs(v.rush.squash - v.rush.squash_prev) < 0.003;

        if (!still) out.calm = 9 else if (out.calm == 9) out.calm = since;
    }

    out.after = v.speed;

    return out;
}

test "a hard landing gives one short low bounce and settles within a second" {
    for ([_]u8{ 0, 7, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20 }) |kind| {
        for (0..2) |index| {
            const f = landRamp(kind, index, 45, 1);

            try std.testing.expect(f.squash < -0.03);
            try std.testing.expectEqual(@as(u8, 1), f.hops);
            try std.testing.expect(f.hop > 0 and f.hop < 0.15);
            try std.testing.expect(f.calm <= 1);
            try std.testing.expect(f.after >= f.touch - 0.5);
        }
    }
}

test "a small drop only dips the springs" {
    terrain.current = .facility;
    terrain.configure();

    for ([_]u8{ 0, 11, 17, 18 }) |kind| {
        var v = vehicle.spawn(kind, .{ .z = -20 }, 0);
        var low: f32 = 0;

        v.racing = true;
        v.occupied = true;
        vehicle.settle(&v, &.{});
        v.pos.y += 0.5;
        v.grounded = false;
        v.speed = 20;

        for (0..90) |_| {
            vehicle.step(&v, .{ .throttle = 1 }, &.{}, tick);
            low = @min(low, v.rush.squash);

            try std.testing.expect(!v.rush.hopping);
        }

        try std.testing.expect(low < -0.005 and low > -0.12);
    }
}

fn springTravel(kind: u8) f32 {
    if (vehicle.specs[kind].class != .bike) return (vehicle.arches[kind][0] + vehicle.arches[kind][1]) / 2;

    const ride = vehicle.rideOf(kind);

    return (@min(ride.front * bike_travel, bike_deep) + @min(ride.rear * bike_travel, bike_deep)) / 2;
}

const Drop = struct { next: f32 = 0, dip: f32 = 0, springs: f32 = 0, axle: [2]f32 = @splat(0), calm: f32 = 9, hops: u8 = 0, high: f32 = 0, kept: f32 = 0, fell: bool = false };

fn dropFlat(kind: u8, racing: bool, height: f32, speed: f32, side: f32, steer: f32, boost: bool) Drop {
    terrain.current = .facility;
    terrain.configure();

    var v = vehicle.spawn(kind, .{ .z = -20 }, 0);
    var out: Drop = .{};
    var landed: usize = 0;
    var before: f32 = 0;

    v.racing = racing;
    v.occupied = true;
    vehicle.settle(&v, &.{});
    v.pos.y += height;
    v.grounded = false;
    v.speed = speed;
    v.side = side;
    v.nitro = if (boost) 1 else 0;

    const floor_y = v.pos.y - height;

    for (0..240) |_| {
        const was = v;

        vehicle.step(&v, .{ .throttle = 1, .steer = steer, .boost = boost }, &.{}, tick);

        const body = v.pos.y + v.rush.squash - floor_y;
        const prior = was.pos.y + was.rush.squash - floor_y;

        out.fell = out.fell or v.down > 0 or v.smash.on();

        if (landed == 0) {
            if (!v.grounded) continue;

            before = @sqrt(was.speed * was.speed + was.side * was.side);
            out.kept = @sqrt(v.speed * v.speed + v.side * v.side) / before;
            landed = 1;

            continue;
        }

        if (landed == 1) out.next = prior - body;

        const time = @as(f32, @floatFromInt(landed)) * tick;

        out.dip = @min(out.dip, body);
        out.springs = @min(out.springs, v.rush.squash);
        out.axle[0] = @min(out.axle[0], v.rush.front);
        out.axle[1] = @min(out.axle[1], v.rush.rear);
        out.kept = @min(out.kept, @sqrt(v.speed * v.speed + v.side * v.side) / before);

        if (was.grounded and !v.grounded) out.hops += 1;
        if (out.hops > 0 and !v.grounded) out.high = @max(out.high, v.pos.y - floor_y);

        const still = v.grounded and @abs(body - prior) < 0.003 and @abs(body) < 0.015;

        if (!still) out.calm = 9 else if (out.calm == 9) out.calm = time;

        landed += 1;

        if (landed > 90) break;
    }

    return out;
}

test "every vehicle keeps moving on its springs after a hard landing in a race and in combat" {
    for (vehicle.specs, 0..) |_, kind| {
        for ([_]bool{ true, false }) |racing| {
            const f = dropFlat(@intCast(kind), racing, 4, 24, 0, 0, false);

            try std.testing.expect(f.next > 0.015);
            const travel = springTravel(@intCast(kind));

            try std.testing.expect(f.springs < -0.5 * travel);
            try std.testing.expect(f.dip > -0.2);
            if (vehicle.specs[kind].class != .bike) for (vehicle.arches[kind], f.axle) |room, low| try std.testing.expect(low > -room * 1.05);
            try std.testing.expect(f.calm <= 1);
            try std.testing.expect(f.hops <= 1 and f.high < 0.15);
            try std.testing.expect(f.kept > 0.96);
            try std.testing.expect(!f.fell);
        }
    }
}

test "a landing in combat keeps its speed when small, steered, sideways or under boost" {
    for ([_]u8{ 0, 7, 11, 16, 18 }) |kind| {
        for ([_]f32{ 0.5, 1, 2, 6 }) |height| {
            try std.testing.expect(dropFlat(kind, false, height, 20, 0, 0, false).kept > 0.96);
            try std.testing.expect(!dropFlat(kind, false, height, 20, 0, 1, false).fell);
            try std.testing.expect(!dropFlat(kind, false, height, 30, 0, 0, true).fell);
            try std.testing.expect(dropFlat(kind, false, height, 20, 4, 0, false).hops <= 1);
        }
    }
}

test "the second axle comes down over several ticks" {
    for ([_]u8{ 0, 11 }) |kind| {
        terrain.current = .facility;
        terrain.configure();

        var v = vehicle.spawn(kind, .{ .z = -20 }, 0);

        v.occupied = true;
        vehicle.settle(&v, &.{});
        v.pos.y += 2;
        v.grounded = false;
        v.speed = 20;
        v.ground_pitch = -0.2;

        while (!v.grounded) vehicle.step(&v, .{ .throttle = 1 }, &.{}, tick);

        const first = @abs(v.ground_pitch);
        var ticks: usize = 0;

        while (@abs(v.ground_pitch) > first * 0.2 and ticks < 60) : (ticks += 1) {
            const was = v.ground_pitch;

            vehicle.step(&v, .{ .throttle = 1 }, &.{}, tick);

            try std.testing.expect(@abs(v.ground_pitch - was) < first * 0.3);
        }

        try std.testing.expect(first > 0.08);
        try std.testing.expect(ticks >= 5 and ticks <= 20);
    }
}

test "a mirrored rival dips on its springs and never hops" {
    for ([_]u8{ 0, 11 }) |kind| {
        var v = vehicle.spawn(kind, .{}, 0);
        var low: f32 = 0;

        v.remote = true;
        v.grounded = true;
        vehicle.mimic(&v, 10, tick);

        for (0..60) |_| {
            vehicle.mimic(&v, 0, tick);
            low = @min(low, v.rush.squash);

            try std.testing.expect(v.grounded and v.vy == 0);
        }

        try std.testing.expect(low < -0.03);
        try std.testing.expect(@abs(v.rush.squash) < 0.01);
    }
}

test "a slow car never flies higher off a ramp than a fast one should" {
    for ([_]u8{ 0, 7, 11, 18 }) |kind| {
        for (0..2) |index| {
            for ([_]f32{ 28, 36, 45, 60 }) |speed| {
                const f = landRamp(kind, index, speed, 1);

                try std.testing.expect(f.rise < @as(f32, if (index == 0) 3.8 else 4.6));
            }
        }
    }
}

test "a car leaves a ramp climbing and never steeper than its deck" {
    for ([_]u8{ 0, 11, 18 }) |kind| {
        for ([_]f32{ 28, 36, 45 }) |speed| {
            const f = landRamp(kind, 0, speed, 1);

            try std.testing.expect(f.path > 0.04 and f.path < f.deck + 0.06);
        }
    }
}

test "a bike backflips whole turns off a barrel ramp" {
    for (vehicle.specs, 0..) |s, kind| {
        if (s.class != .bike) continue;

        const f = landRamp(@intCast(kind), 1, 45, 1);
        const whole = @round(f.roll / tau);

        try std.testing.expect(f.turns == 1 or f.turns == 2);
        try std.testing.expect(@abs(f.roll - whole * tau) < 0.15);
    }
}

test "a parked racer never moves on its springs" {
    terrain.current = .facility;
    terrain.configure();

    for (vehicle.race_setups, 0..) |_, kind| {
        var v = vehicle.spawn(@intCast(kind), .{ .z = -20 }, 0);

        v.racing = true;
        v.occupied = true;
        vehicle.settle(&v, &.{});

        for (0..120) |_| vehicle.step(&v, .{}, &.{}, tick);

        const at = v;

        for (0..120) |_| {
            vehicle.step(&v, .{}, &.{}, tick);

            try std.testing.expectApproxEqAbs(at.pos.y, v.pos.y, 1e-4);
            try std.testing.expectApproxEqAbs(at.rush.squash, v.rush.squash, 1e-4);
            try std.testing.expectApproxEqAbs(at.body_pitch, v.body_pitch, 1e-4);
            try std.testing.expect(!v.rush.hopping);
        }
    }
}

test "leaving the ground off a crest never starts a roll" {
    for ([_]f32{ -0.5, -0.2, 0, 0.1, 0.4, 0.5 }) |bank| {
        for ([_]f32{ 0.3, 2, 6 }) |rise| {
            var v = airborne(bank, rise);

            for (0..90) |_| after(&v, 1.0 / 60.0);

            try std.testing.expectEqual(Air.none, v.rush.air);
            try std.testing.expectEqual(@as(f32, 0), v.rush.roll_goal);
            try std.testing.expectEqual(@as(f32, 0), v.rush.roll);
        }
    }
}

test "nitro contact alone cannot knock out rivals" {
    for ([_]Tier{ .yellow, .blue, .orange, .shock }) |tier| {
        var cars = [_]Vehicle{ testCar(30), testCar(0) };
        cars[0].rush.tier = tier;
        cars[0].nitro = 0.5;
        cars[1].pos.z = cars[1].spec().length + 0.1;

        var state: race.State = .{ .phase = .running };
        var field: Field = .{};
        var cursor: u32 = 0;
        field.meet(&state, &cars, 0, 1);

        try std.testing.expect(!state.crashed(1));
        try std.testing.expect(!cars[1].rush.wrecked());
        try std.testing.expect(!cars[1].rush.stunned());
        try std.testing.expectEqual(@as(u16, 0), field.knockdowns[0]);
        try std.testing.expectEqual(@as(f32, 0.5), cars[0].nitro);
        try std.testing.expect(field.event(&cursor) == null);
    }
}

test "Battle drivers share racing boost timing without handbrake stunts" {
    for ([_]u8{ 0, 11 }) |kind| {
        for ([_]f32{ 1, 0.73 }) |fill| {
            var v = vehicle.spawn(kind, .{}, 0);
            v.nitro = fill;
            v.speed = 28;
            var racer = v;
            racer.racing = true;
            for (0..180) |frame| {
                const input: vehicle.Input = .{ .boost = frame == 0 or frame == 8, .brake = frame == 51 };
                battleControl(&v, input, 1.0 / 60.0);
                control(&racer, input, 1.0 / 60.0);
                try std.testing.expectEqual(racer.rush.tier, v.rush.tier);
                try std.testing.expectEqual(racer.nitro, v.nitro);
                if (frame == 8) try std.testing.expectEqual(if (fill == 1) Tier.shock else Tier.orange, v.rush.tier);
            }
            try std.testing.expect(!v.boosting and !v.racing and !v.rush.spinning());
        }
    }
}
