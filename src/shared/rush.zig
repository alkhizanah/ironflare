const std = @import("std");
const math = @import("math.zig");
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

pub const Tune = struct { top: f32, force: f32, burn: f32 };

pub fn tune(t: Tier) Tune {
    if (t == .off) return .{ .top = 1, .force = 0, .burn = 1 };

    const p = vehicle.racephys;
    const i = @backingInt(t) - 1;

    return .{ .top = p.nitro_top[i], .force = p.nitro_force[i], .burn = p.nitro_burn[i] };
}

pub const tap_window: f32 = 0.32;
pub const start_fill: f32 = 0.45;
pub const shock_need: f32 = 1;
const boost_min: f32 = 0.04;
pub const spin_time: f32 = 0.78;
pub const spin_cool: f32 = 2.2;
pub const guard_time: f32 = 2;
pub const wreck_hold: f32 = race.respawn_time + 0.3;
const clear_time: f32 = 0.3;
pub const roll_spin: f32 = 5.76;
pub const roll_cap_rate: f32 = 5.24;
pub const roll_settle: f32 = 1.2;
const roll_deck: f32 = 1.22;
const pre_roll: f32 = 1.2;
const pre_reach: f32 = 5;
pub const roll_tail: f32 = 0.04;
pub const roll_cap: f32 = 3;
pub const air_gravity: f32 = 12.1;
const reach_room: f32 = 0.85;
const tick: f32 = 1.0 / 60.0;
const horizon_lean: f32 = 0.065;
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
    guard: f32 = 0,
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
    launches: u8 = 0,
    lands: u8 = 0,
    spins: u8 = 0,
    flown: f32 = 0,
    turns: u8 = 0,
    sink: f32 = 0,
    squash: f32 = 0,
    squash_v: f32 = 0,
    squash_prev: f32 = 0,
    settle: f32 = 0,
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
        return s.spin_goal != 0;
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

        const in_air = s.air == .jump and !v.grounded and s.air_left > 0.62;

        if ((!v.grounded and !in_air) or s.air == .barrel or @abs(v.speed) <= 9 or s.spin_wait > 0 or s.spinning()) return;

        s.spin_goal = side * tau;
        s.spin_elapsed = 0;
        s.spin_duration = if (in_air) @min(spin_time, s.air_left - 0.06) else spin_time;
        s.spin_wait = spin_cool;
    }
};

pub fn control(v: *Vehicle, input: vehicle.Input, dt: f32) void {
    const s = &v.rush;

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

    const tapped = input.boost and !s.held;
    const tricked = input.trick and !s.trick_held;
    const handbrake = input.brake and v.drift_dir == 0 and (@abs(input.steer) <= vehicle.racephys.drift_steer or v.speed < vehicle.racephys.drift_entry);
    const braking = handbrake or input.throttle < -0.3;

    s.held = input.boost;
    s.trick_held = input.trick;

    if (tapped and braking) s.denied +%= 1;
    if (tapped and !braking) s.tap(v);

    if (input.shock and !braking and s.tier != .shock and v.nitro >= shock_need) s.activate(v, .shock);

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

    if (tricked) s.trick(v, input.steer);
}

pub fn slideCharge(v: Vehicle) f32 {
    const p = vehicle.racephys;

    if (v.drift_dir != 0) return if (v.rush.tier == .off and v.drift_time > p.drift_fill_wait) p.drift_fill else 0;

    return if (v.drift_out <= 0 and v.grounded and @abs(v.side) > 2.2 and v.speed > 10) p.drift_charge else 0;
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
    const y = v.pos.y + v.vy * t - 0.5 * air_gravity * t * (t + tick);

    return y - terrain.height(v.pos.x + vel.x * t, v.pos.z + vel.z * t);
}

pub fn after(v: *Vehicle, dt: f32) void {
    const s = &v.rush;

    s.roll_prev = s.roll;
    s.spin_prev = s.spin;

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
        s.turns = if (s.air == .barrel) @intFromFloat(@floor((@abs(attitude) + 0.25) / tau)) else 0;
        const wrapped = std.math.atan2(@sin(attitude), @cos(attitude)) - v.ground_roll;
        s.roll_prev = wrapped + s.roll_prev - s.roll;
        s.roll = wrapped;
        s.roll_goal = 0;
        s.bank = 0;
        s.lands +%= 1;
        s.air = .none;
        s.air_left = 0;
        s.squash_v = -landingSquash(s.sink);
        v.body_pitch_v -= @min(s.sink, 14) * vehicle.racephys.land_dip;
        s.settle = 0.9;
        v.yaw_kick = 0;
    }

    s.settle = @max(0, s.settle - dt);
    s.squash_prev = s.squash;
    s.squash_v += (-s.squash * vehicle.racephys.land_k - s.squash_v * vehicle.racephys.land_c) * dt;
    s.squash = std.math.clamp(s.squash + s.squash_v * dt, -0.12, 0.12);

    if (s.air != .none and (s.roll_goal != 0 or s.bank != 0)) {
        const rest = @abs(s.roll_goal - s.roll);
        const time = @max(s.air_left - roll_tail, 0.10);
        const nominal = @min(s.roll_rate, roll_settle * rest);
        const rate = @min(9, @max(nominal, rest / time));

        s.roll = math.approach(s.roll, s.roll_goal, rate * dt);
        v.roll += s.bank - v.ground_roll;
        v.ground_roll = s.bank;
    } else {
        s.roll = math.approach(s.roll, 0, 10 * dt);
    }

    if (s.spinning()) {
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

        const lead = std.math.clamp((q[0] - r.length + pre_reach) / pre_reach, 0, 1);
        const want = deckTilt(v.*, r, 0) * (1 + if (r.kind == .barrel) pre_roll * lead * lead * (3 - 2 * lead) else 0);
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
    const max_launch = (ground - v.pos.y) / flight + 0.5 * air_gravity * (flight + tick);

    v.vy = std.math.clamp(climb.up, 0, @max(0, max_launch));
    v.pos.y = @max(v.pos.y, v.prev.y + v.vy * dt);
    s.air_time = 0;
    s.air_left = predict(v.*);
    s.roll = 0;
    s.roll_prev = 0;
    s.launches +%= 1;
    s.bank = v.ground_roll;

    const side = if (@abs(v.ground_roll) > 0.05) std.math.sign(v.ground_roll) else if (@abs(climb.roll) > 0.1) std.math.sign(climb.roll) else r.side;
    const window = @max(s.air_left - roll_tail, 0.1);
    const plan = if (s.air == .barrel) rollPlan(s.bank * side, s.air_left) else Plan{ .turns = 0, .rate = 0 };
    const turns = if (s.air == .barrel and window > 0.73) @max(plan.turns, 1) else plan.turns;

    s.roll_goal = side * turns * tau - s.bank;
    s.roll_rate = @max(plan.rate, @abs(s.roll_goal) / window);
}

pub const Plan = struct { turns: f32, rate: f32 };

pub fn rollPlan(tilt: f32, time: f32) Plan {
    const window = time - roll_tail;
    const turns = @min(roll_cap, @floor((window * roll_spin + @max(tilt, roll_deck)) / tau));

    if (window <= 0 or turns < 1) return .{ .turns = 0, .rate = 0 };

    const rest = turns * tau - tilt;

    return .{ .turns = turns, .rate = @max(@min(roll_settle * rest, roll_cap_rate), rest / window) };
}

pub fn landingSquash(sink: f32) f32 {
    return std.math.clamp(sink * vehicle.racephys.land_kick, 0, vehicle.racephys.land_kick_cap);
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
                v.nitro = seen.fill;
                v.rush = .{ .guard = guard_time };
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

            if (s.lands != seen.lands) f.recover(state, v.*, i);

            f.watch(v, i);
            seen.fill = v.nitro;
        }

        if (f.peaceful) return;

        for (0..n) |a| {
            for (a + 1..n) |b| f.meet(state, cars, a, b);
        }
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
            v.nitro = @min(1, v.nitro + 0.1 * @as(f32, @floatFromInt(s.turns)));
            f.emit(.{ .kind = .land, .from = from, .at = v.pos, .value = s.flown, .to = s.turns });
        }

        if (v.drifts != seen.drifts) {
            seen.drifts = v.drifts;

            if (v.drift_clean) v.nitro = @min(1, v.nitro + vehicle.racephys.drift_bonus);

            f.emit(.{ .kind = .drift, .from = from, .at = v.center(), .value = v.drift_last, .tier = if (v.drift_clean) .blue else .off });
        }

        if (s.spins != seen.spins) {
            seen.spins = s.spins;
            v.nitro = @min(1, v.nitro + 0.06);
            f.emit(.{ .kind = .spin, .from = from, .at = v.center() });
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

        if (gap > 1.1 or va.sub(vb).flatLength() < 6.5) return;

        for ([_]usize{ ai, bi }) |i| {
            if (f.seen[i].near_wait > 0) continue;

            f.seen[i].near_wait = 2.5;
            cars[i].nitro = @min(1, cars[i].nitro + 0.07);
            f.emit(.{ .kind = .near, .from = @intCast(i), .at = cars[i].center() });
        }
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
                if (j == slot or other.rush.wrecked() or other.rush.immune()) continue;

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

    return @abs(n.dot(v.forward())) * s.length * 0.5 + @abs(n.dot(v.right())) * s.width * 0.5;
}

fn canSpinAttack(v: Vehicle) bool {
    return !v.rush.stunned() and v.rush.spinning();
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

    for (0..120) |_| after(&v, 1.0 / 60.0);

    try std.testing.expect(!v.rush.spinning());
    try std.testing.expectEqual(@as(f32, 0), v.rush.spin);
}

test "a jump accepts a 360 when there is room to finish before touchdown" {
    var v = testCar(25);
    v.grounded = false;
    v.rush.air = .jump;
    v.rush.air_left = 1;
    control(&v, .{ .trick = true, .steer = -0.5 }, tick);
    try std.testing.expectEqual(@as(f32, -tau), v.rush.spin_goal);

    v.rush = .{ .air = .jump, .air_left = 0.3 };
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

            try std.testing.expect(plan.rate * (time - roll_tail) >= rest - 1e-3);
            try std.testing.expect(plan.rate <= @max(roll_cap_rate, rest / (time - roll_tail)) + 1e-4);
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
