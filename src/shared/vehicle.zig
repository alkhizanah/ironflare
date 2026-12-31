const std = @import("std");
const grid = @import("grid.zig");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
pub const amphibious = @import("amphibious.zig");
pub var marine_time: f32 = 0;

const battle_ground = @import("maps/battle_ground.zig");
const longtravel = @import("longtravel.zig");
const rush = @import("rush.zig");
const ramps = @import("ramps.zig");
const floor = @import("floor.zig");
const world = @import("world.zig");
const props = @import("props.zig");
const race_route = @import("race_route.zig");
const solids = @import("solids.zig");
pub const smash = @import("smash.zig");

const Vec3 = math.Vec3;

pub const racephys = struct {
    pub const launch_end: f32 = 34;
    pub const pull: f32 = 0.3;
    pub const drift_drag: f32 = 1.8;
    pub const drift_scrub: f32 = 0.086;
    pub const drift_choke: f32 = 0.8;
    pub const drift_hold_choke: f32 = 0.12;
    pub const drift_grip: f32 = 1.4;
    pub const drift_entry: f32 = 14;
    pub const drift_steer: f32 = 0.15;
    pub const drift_keep: f32 = 0.25;
    pub const drift_slack: f32 = 0.12;
    pub const drift_range: f32 = 0.1;
    pub const drift_fill: f32 = 0.27;
    pub const drift_fill_wait: f32 = 0.25;
    pub const drift_clean: f32 = 0.8;
    pub const drift_kick: f32 = 1.5;
    pub const drift_bonus: f32 = 0.06;
    pub const drift_recover: f32 = 0.45;
    pub const nitro_top = [4]f32{ 1.22, 1.26, 1.28, 1.30 };
    pub const nitro_force = [4]f32{ 7, 9, 12, 18 };
    pub const nitro_burn = [4]f32{ 10.5, 7.5, 5.5, 4 };
    pub const nitro_fade: f32 = 0.3;
    pub const nitro_low: f32 = 0.45;
    pub const nitro_punch: f32 = 1;
    pub const over_bleed: f32 = 3;
    pub const over_hold: f32 = 0.6;
    pub const over_ease: f32 = 4;
    pub const wall_floor: f32 = 0.06;
    pub const grip_peak: f32 = 0.052;
    pub const grip_slide: f32 = 0.35;
    pub const grip_slid: f32 = 0.83;
    pub const ellipse_floor: f32 = 0.5;
    pub const regrip_time: f32 = 1;
    pub const regrip_depth: f32 = 0.5;
    pub const drift_charge: f32 = 0.28;
    pub const bike_drift_lean: f32 = 0.1;
    pub const lean_turn_floor: f32 = 0.95;
    pub const lean_slow_g: f32 = gravity * 1.05 * 1.15 / @tan(lean_cap);
    pub const lean_fast_g: f32 = gravity * 1.6 * 1.15 / @tan(lean_cap);
    pub const air_charge: f32 = 0.09;
    pub const guard_speed: f32 = 12;
    pub const yaw_cap: f32 = 2.6;
    pub const slip_soft: f32 = 0.8;
    pub const slip_hard: f32 = 0.87;
    pub const align_rate: f32 = 6;
    pub const land_tilt: f32 = 2.4;
    pub const rock_damp: f32 = 5;

    pub fn slipGuard(gap: f32, dt: f32) f32 {
        const off = std.math.atan2(@sin(gap), @cos(gap));
        const excess = @abs(off) - slip_soft;

        if (excess <= 0) return 0;

        return std.math.sign(off) * @max(@min(excess, align_rate * dt), excess + slip_soft - slip_hard);
    }

    pub fn slipGrip(slip: f32) f32 {
        return 1 - (1 - grip_slid) * math.clamp01((@abs(slip) - grip_peak) / (grip_slide - grip_peak));
    }

    pub fn regrip(left: f32) f32 {
        const x = math.clamp01(left / regrip_time);

        return 1 - regrip_depth * x * x * x * (x * (x * 6 - 15) + 10);
    }
};

pub const stick = struct {
    pub const slope_share: f32 = 0.5;
    pub const press: f32 = 0.02;
    const downhill: f32 = 0.35;
    const droop: f32 = 0.09;
    const droop_least: f32 = 0.05;
    const follow: f32 = 12;
    const catch_up: f32 = 40;
    const rise_most: f32 = 7;
    const load_rate: f32 = 8;
    const load_share: f32 = 0.4;
    const grip_least: f32 = 0.7;
    const grip_most: f32 = 1.1;
    const coast: f32 = 0.12;
    pub const slide_coast: f32 = 0.35;
    const soft_sink: f32 = 2;
    const ramp_gap: f32 = 0.35;
    const foot_drop: f32 = 0.05;
    const touch_gap: f32 = 0.01;
    const hold_speed: f32 = 0.6;

    fn grip(load: f32) f32 {
        return std.math.clamp(1 + load_share * (load - 1), grip_least, grip_most);
    }

    fn travel(v: Vehicle) f32 {
        if (longtravel.of(v.kind)) |long| return long.hang;

        return if (v.twoWheeled()) std.math.clamp(rideOf(v.kind).rear * 0.6, droop_least, droop) else droop;
    }

    fn slopeRate(v: Vehicle, pitch: f32) f32 {
        return std.math.clamp(v.speed * @tan(pitch), -40, rise_most);
    }

    fn hug(v: *Vehicle, stand: f32, pitch: f32, dt: f32) void {
        const from = v.pos.y - v.raised;
        const hold = gravity + press * v.speed * v.speed;
        const fly = v.climb - hold * dt;
        const free = from + v.droop + fly * dt;
        const was = v.climb;

        v.vy = 0;
        v.aloft = 0;

        if (stand >= free) {
            const rise = stand - from;
            const step_up = rise - @max(0, v.speed * dt * @tan(pitch));

            v.pos.y = stand;
            v.droop = 0;

            const want = slopeRate(v.*, pitch);

            v.climb += (want - v.climb) * @min(1, dt * @as(f32, if (v.climb < want) catch_up else follow));

            if (step_up > 0.05) v.body_pitch_v += @min(step_up, 0.3) * 1.5 * std.math.sign(v.speed);
        } else if (v.rush.landed > 0 and from - stand < foot_drop) {
            v.pos.y = stand;
            v.droop = 0;
            v.climb = slopeRate(v.*, pitch);
        } else if (free - stand <= travel(v.*) or (from - stand < ramp_gap and ramps.under(v.pos.x, v.pos.z))) {
            v.pos.y = stand;
            v.droop = @min(free - stand, travel(v.*));
            v.climb = if (v.droop < touch_gap) fly + (slopeRate(v.*, pitch) - fly) * @min(1, catch_up * dt) else fly;
        } else {
            v.pos.y = free - travel(v.*);
            v.droop = travel(v.*);
            v.grounded = false;
            v.vy = fly;
        }

        const heavy = std.math.clamp(1 + (v.climb - was) / (dt * hold), 0, 1.6);

        v.load += (heavy - v.load) * @min(1, load_rate * dt);
    }
};

pub const Class = enum { car, bike };

pub const Pose = struct {
    marine: amphibious.State = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    ground_pitch: f32 = 0,
    ground_roll: f32 = 0,
    body_pitch: f32 = 0,
    body_roll: f32 = 0,
    steer: f32 = 0,
    spin: f32 = 0,
    lean: f32 = 0,
    wheelie: f32 = 0,
    set: bool = false,
};

const pose_jump: f32 = 0.5;

pub const Spec = struct {
    name: [:0]const u8,
    class: Class = .car,
    length: f32,
    width: f32,
    height: f32,
    seat: f32,
    wheel: f32,
    top_speed: f32,
    accel: f32,
    steer: f32 = 0.55,
    grip: f32 = 8,
    hp: f32,
    cab: ?f32 = null,
    seat_x: f32 = 0.36,
    tilt: f32 = lean_cap,
    open: bool = true,

    pub fn seatZ(s: Spec) f32 {
        return s.cab orelse -s.length * 0.06;
    }
};

pub const specs = [_]Spec{
    .{ .name = "Trevita", .length = 4.29, .width = 2.06, .height = 1.13, .seat = 0.33, .wheel = 0.334, .top_speed = 46.8, .accel = 15.4, .steer = 0.5, .grip = 10.1, .hp = 620 },
    .{ .name = "Vayanne", .length = 4.40, .width = 1.92, .height = 1.16, .seat = 0.33, .wheel = 0.334, .top_speed = 47.2, .accel = 15.8, .steer = 0.5, .grip = 10.4, .hp = 660 },
    .{ .name = "Supercar GT", .length = 4.64, .width = 2.08, .height = 1.12, .seat = 0.33, .wheel = 0.335, .top_speed = 46.2, .accel = 15.0, .steer = 0.5, .grip = 10.4, .hp = 680 },
    .{ .name = "Zerouno", .length = 4.84, .width = 1.97, .height = 1.20, .seat = 0.33, .wheel = 0.338, .top_speed = 45.8, .accel = 15.0, .steer = 0.5, .grip = 10.4, .hp = 610 },
    .{ .name = "Veneno", .length = 5.02, .width = 2.07, .height = 1.15, .seat = 0.33, .wheel = 0.334, .top_speed = 46.6, .accel = 15.2, .steer = 0.5, .grip = 10.4, .hp = 750 },
    .{ .name = "Zonda R", .length = 4.89, .width = 2.06, .height = 1.19, .seat = 0.33, .wheel = 0.339, .top_speed = 46.6, .accel = 15.3, .steer = 0.5, .grip = 10.6, .hp = 750 },
    .{ .name = "918 Spyder", .length = 4.64, .width = 2.06, .height = 1.15, .seat = 0.33, .wheel = 0.301, .top_speed = 46.0, .accel = 15.6, .steer = 0.5, .grip = 10.4, .hp = 700 },
    .{ .name = "Chiron", .length = 4.54, .width = 2.04, .height = 1.21, .seat = 0.33, .wheel = 0.367, .top_speed = 47.5, .accel = 15.6, .steer = 0.5, .grip = 10.0, .hp = 700 },
    .{ .name = "CSL Hommage", .length = 4.65, .width = 1.88, .height = 1.24, .seat = 0.35, .wheel = 0.337, .top_speed = 42.0, .accel = 13.6, .steer = 0.5, .grip = 10.6, .hp = 640 },
    .{ .name = "W1", .length = 4.64, .width = 2.06, .height = 1.17, .seat = 0.33, .wheel = 0.351, .top_speed = 48.5, .accel = 16.2, .steer = 0.5, .grip = 10.5, .hp = 720 },
    .{ .name = "Venom F5", .length = 4.72, .width = 1.98, .height = 1.13, .seat = 0.33, .wheel = 0.337, .top_speed = 49.0, .accel = 16.0, .steer = 0.5, .grip = 10.3, .hp = 760 },
    .{ .name = "GSX-R750", .class = .bike, .length = 2.04, .width = 0.78, .height = 1.15, .seat = 0.83, .wheel = 0.302, .top_speed = 56.0, .accel = 20.0, .steer = 0.5, .grip = 7.4, .hp = 280 },
    .{ .name = "GSX-R750 Sprint", .class = .bike, .length = 2.05, .width = 0.79, .height = 1.15, .seat = 0.81, .wheel = 0.303, .top_speed = 55.5, .accel = 20.0, .steer = 0.5, .grip = 7.4, .hp = 280 },
    .{ .name = "XDiavel S", .class = .bike, .length = 2.27, .width = 0.95, .height = 1.27, .seat = 0.76, .wheel = 0.310, .top_speed = 46.0, .accel = 16.0, .steer = 0.5, .grip = 7.8, .hp = 340, .tilt = 0.54 },
    .{ .name = "Iron 883", .class = .bike, .length = 2.185, .width = 0.89, .height = 1.19, .seat = 0.74, .wheel = 0.319, .top_speed = 44.0, .accel = 14.0, .steer = 0.5, .grip = 7.8, .hp = 340, .tilt = 0.54 },
    .{ .name = "Motocompo", .class = .bike, .length = 1.185, .width = 0.49, .height = 0.93, .seat = 0.61, .wheel = 0.166, .top_speed = 30.0, .accel = 10.0, .steer = 0.55, .grip = 8.0, .hp = 260, .tilt = 0.5 },
    .{ .name = "DT 125", .class = .bike, .length = 2.10, .width = 0.82, .height = 1.39, .seat = 0.95, .wheel = 0.347, .top_speed = 40.0, .accel = 15.0, .steer = 0.5, .grip = 8.4, .hp = 260 },
    .{ .name = "Fat Boy", .class = .bike, .length = 2.38, .width = 1.01, .height = 1.35, .seat = 0.70, .wheel = 0.355, .top_speed = 46.0, .accel = 15.0, .steer = 0.5, .grip = 7.8, .hp = 340, .tilt = 0.54 },
    .{ .name = "SX 125", .class = .bike, .length = 2.15, .width = 0.74, .height = 1.28, .seat = 1.05, .wheel = 0.3545, .top_speed = 54.0, .accel = 19.0, .steer = 0.5, .grip = 7.6, .hp = 300, .tilt = 0.5 },
    .{ .name = "FZ 16", .class = .bike, .length = 2.0, .width = 0.66, .height = 1.23, .seat = 0.79, .wheel = 0.298, .top_speed = 46.0, .accel = 17.0, .steer = 0.5, .grip = 7.6, .hp = 260 },
    .{ .name = "Night Rod", .class = .bike, .length = 2.38, .width = 0.81, .height = 1.08, .seat = 0.66, .wheel = 0.326, .top_speed = 45.0, .accel = 15.0, .steer = 0.5, .grip = 8.0, .hp = 300, .tilt = 0.54 },
    .{ .name = "Strada", .length = 4.73, .width = 2.06, .height = 1.34, .seat = 0.44, .wheel = 0.378, .top_speed = 47.2, .accel = 15.8, .steer = 0.5, .grip = 10.4, .hp = 660 },
    .{ .name = "Vesper", .length = 4.89, .width = 2.26, .height = 1.01, .seat = 0.28, .wheel = 0.340, .top_speed = 47.5, .accel = 15.4, .steer = 0.5, .grip = 10.4, .hp = 690 },
    .{ .name = "Cinnabar", .length = 4.75, .width = 2.06, .height = 1.15, .seat = 0.32, .wheel = 0.3505, .top_speed = 47.0, .accel = 14.6, .steer = 0.50, .grip = 10.8, .hp = 640 },
    .{ .name = "Dunestorm", .open = false, .length = 3.62, .width = 2.14, .height = 1.60, .seat = 0.44, .wheel = 0.355, .top_speed = 42.0, .accel = 16.4, .steer = 0.52, .grip = 9.6, .hp = 640, .cab = -0.12 },
    .{ .name = "Ridgeback", .open = false, .length = 3.70, .width = 2.14, .height = 2.10, .seat = 0.92, .wheel = 0.565, .top_speed = 39.5, .accel = 15.8, .steer = 0.52, .grip = 9.8, .hp = 820, .cab = -0.16 },
    .{ .name = "Sandviper", .open = false, .length = 3.98, .width = 2.12, .height = 1.66, .seat = 0.50, .wheel = 0.46, .top_speed = 41.0, .accel = 16.0, .steer = 0.51, .grip = 9.8, .hp = 880, .cab = -0.05 },
    .{ .name = "Elysium Veloce", .length = 4.70, .width = 2.03, .height = 1.18, .seat = 0.33, .wheel = 0.370, .top_speed = 47.8, .accel = 15.6, .steer = 0.50, .grip = 10.7, .hp = 620 },
    .{ .name = "Midnight Longtail", .length = 4.90, .width = 2.02, .height = 1.22, .seat = 0.335, .wheel = 0.360, .top_speed = 49.0, .accel = 14.9, .steer = 0.48, .grip = 10.2, .hp = 635 },
    .{ .name = "Bio-Manta", .length = 4.76, .width = 2.08, .height = 1.16, .seat = 0.305, .cab = -0.105, .seat_x = 0.29, .wheel = 0.370, .top_speed = 46.3, .accel = 16.2, .steer = 0.52, .grip = 10.9, .hp = 600 },
};

pub const Handling = struct {
    top: f32,
    reverse: f32,
    accel: f32,
    steer: f32,
    grip: f32,
    bike_grip: f32,
    wheelbase: f32,
    response: f32,
    turn_cap: f32,
    climb: f32,
    mass: f32,
    offroad_top: ?f32,
    offroad_drag: f32,
    corner_scrub: f32,
    slide_scrub: f32,
    handbrake_decel: f32,
    drift: bool,
    quicken: f32 = 0,
    unwind: f32 = 0,
};

const base_race: Handling = .{
    .top = 40,
    .reverse = 9.5,
    .accel = 15,
    .steer = 0.5,
    .grip = 1.05,
    .bike_grip = 1,
    .wheelbase = 2.2,
    .response = 10,
    .turn_cap = 1.15,
    .climb = 0.36,
    .mass = 1,
    .offroad_top = 0.6,
    .offroad_drag = 12,
    .corner_scrub = 3,
    .slide_scrub = 0.35,
    .handbrake_decel = 1.2,
    .drift = true,
    .quicken = 4,
    .unwind = 6,
};

pub const race_setups = @import("racetune.zig").roster;

// Resolve the roster once. Collision, steering, AI and the local driver
// use the same fixed-size lookup without touching the free-roam specs.
const race_handling = blk: {
    @setEvalBranchQuota(10000);
    var table: [specs.len]Handling = undefined;
    for (specs, race_setups, &table, 0..) |model, setup, *h, k| {
        if (!std.mem.eql(u8, model.name, setup.name)) @compileError("Mismatched race setup for " ++ model.name);
        h.* = base_race;
        h.top = setup.top;
        h.response = setup.response;
        h.grip = setup.grip;
        h.mass = setup.mass;
        h.offroad_top = setup.loose;

        if (longtravel.of(@intCast(k))) |long| {
            h.climb = long.climb;
            h.offroad_drag = 5;
        }

        if (model.class == .bike) {
            h.quicken = 5;
            h.wheelbase = rideOf(@intCast(k)).base;
        }
    }
    break :blk table;
};

const rides = @import("racetune.zig").rides;
const first_bike = blk: {
    for (specs, 0..) |model, k| {
        if (model.class != .bike) continue;

        for (specs[k..][0..rides.len], rides) |bike, ride| {
            if (!std.mem.eql(u8, bike.name, ride.name)) @compileError("Mismatched ride for " ++ bike.name);
        }

        break :blk k;
    }
};

pub fn rideOf(kind: u8) @import("racetune.zig").Ride {
    return rides[kind - first_bike];
}

const open_turn: f32 = 1.9;
const open_push: f32 = 23;

pub fn openRoads() bool {
    return terrain.car_top > 100;
}

pub fn openTop(kind: u8) f32 {
    return race_setups[kind].top;
}

fn roaming(s: Spec, kind: u8) Handling {
    const two = s.class == .bike;
    const open = openRoads();

    return .{
        .top = if (open) openTop(kind) else @min(s.top_speed, if (two) terrain.car_top * bike_cap else terrain.car_top),
        .reverse = s.top_speed * 0.28,
        .accel = s.accel,
        .steer = s.steer,
        .grip = if (open) (if (two) @as(f32, 1.5) else 1.65) else if (two) 0.95 else 1.05,
        .bike_grip = if (two) 1.5 else 1,
        .wheelbase = if (open and two) rideOf(kind).base else @max(s.length * 0.6, 0.9),
        .response = if (open) (if (two) @as(f32, 11) else 12) else if (two) 7 else 9,
        .turn_cap = 1.25,
        .climb = if (longtravel.of(kind)) |long| long.climb else if (two) @max(0.26, s.wheel) else @max(0.32, s.wheel * 1.15),
        .mass = if (two) 0.45 else 1.5,
        .offroad_top = null,
        .offroad_drag = 0,
        .corner_scrub = 0,
        .slide_scrub = 0.35,
        .handbrake_decel = if (two) rear_brake else 3.5,
        .drift = !two,
        .quicken = if (open) 3 else 0,
        .unwind = if (open) 5 else 0,
    };
}

pub const bike_cap: f32 = 1.2;
pub const lean_cap: f32 = 0.59;
const lean_slow: f32 = 0.2;
const roam_lean_rate: f32 = 2.2;

pub fn leanLimit(s: Spec, speed: f32) f32 {
    return @min(s.tilt, lean_slow + (s.tilt - lean_slow) * math.clamp01((@abs(speed) - 2) / 14));
}
pub const stand_lean: f32 = 0.1;
pub const fall_time: f32 = 2.4;

pub const regen_delay: f32 = 5;
pub const regen_rate: f32 = 0.08;
pub const wreck_time: f32 = 14;

pub const count = specs.len;

pub const arches: [count][2]f32 = [_][2]f32{
    .{ 0.044, 0.055 },
    .{ 0.06, 0.08 },
    .{ 0.055, 0.06 },
    .{ 0.045, 0.07 },
    .{ 0.02, 0.03 },
    .{ 0.035, 0.085 },
    .{ 0.08, 0.085 },
    .{ 0.065, 0.065 },
    .{ 0.047, 0.085 },
    .{ 0.055, 0.055 },
    .{ 0.07, 0.085 },
} ++ @as([10][2]f32, @splat(.{ 0, 0 })) ++ [_][2]f32{
    .{ 0.04, 0.04 },
    .{ 0.022, 0.025 },
    .{ 0.022, 0.028 },
    .{ 0.185, 0.185 },
    .{ 0.19, 0.19 },
    .{ 0.165, 0.165 },
    .{ 0.030, 0.035 },
    .{ 0.032, 0.033 },
    .{ 0.030, 0.034 },
};

pub const axles = [count][2]Vec3{
    .{ .{ .x = -0.833, .y = 0.335, .z = 1.257 }, .{ .x = -0.816, .y = 0.357, .z = -1.392 } },
    .{ .{ .x = -0.798, .y = 0.334, .z = 1.214 }, .{ .x = -0.798, .y = 0.334, .z = -1.440 } },
    .{ .{ .x = -0.819, .y = 0.335, .z = 1.227 }, .{ .x = -0.844, .y = 0.350, .z = -1.473 } },
    .{ .{ .x = -0.838, .y = 0.338, .z = 1.258 }, .{ .x = -0.828, .y = 0.338, .z = -1.399 } },
    .{ .{ .x = -0.863, .y = 0.334, .z = 1.246 }, .{ .x = -0.879, .y = 0.360, .z = -1.452 } },
    .{ .{ .x = -0.817, .y = 0.339, .z = 1.307 }, .{ .x = -0.817, .y = 0.357, .z = -1.466 } },
    .{ .{ .x = -0.837, .y = 0.301, .z = 1.280 }, .{ .x = -0.809, .y = 0.301, .z = -1.456 } },
    .{ .{ .x = -0.862, .y = 0.367, .z = 1.335 }, .{ .x = -0.846, .y = 0.385, .z = -1.375 } },
    .{ .{ .x = -0.783, .y = 0.336, .z = 1.331 }, .{ .x = -0.785, .y = 0.337, .z = -1.325 } },
    .{ .{ .x = -0.833, .y = 0.351, .z = 1.251 }, .{ .x = -0.833, .y = 0.351, .z = -1.519 } },
    .{ .{ .x = -0.787, .y = 0.337, .z = 1.311 }, .{ .x = -0.821, .y = 0.358, .z = -1.526 } },
    .{ .{ .x = 0, .y = 0.3032, .z = 0.7182 }, .{ .x = 0, .y = 0.3184, .z = -0.6855 } },
    .{ .{ .x = 0, .y = 0.3047, .z = 0.7217 }, .{ .x = 0, .y = 0.3199, .z = -0.6889 } },
    .{ .{ .x = 0, .y = 0.3000, .z = 0.8362 }, .{ .x = 0, .y = 0.3237, .z = -0.7792 } },
    .{ .{ .x = 0, .y = 0.3187, .z = 0.7740 }, .{ .x = 0, .y = 0.3187, .z = -0.7110 } },
    .{ .{ .x = 0, .y = 0.1689, .z = 0.4261 }, .{ .x = 0, .y = 0.1662, .z = -0.4105 } },
    .{ .{ .x = 0, .y = 0.3468, .z = 0.7024 }, .{ .x = 0, .y = 0.3075, .z = -0.6142 } },
    .{ .{ .x = 0, .y = 0.360, .z = 0.840 }, .{ .x = 0, .y = 0.345, .z = -0.812 } },
    .{ .{ .x = 0, .y = 0.3545, .z = 0.7205 }, .{ .x = 0, .y = 0.3545, .z = -0.7205 } },
    .{ .{ .x = 0, .y = 0.298, .z = 0.702 }, .{ .x = 0, .y = 0.3135, .z = -0.6475 } },
    .{ .{ .x = 0, .y = 0.3319, .z = 0.8638 }, .{ .x = 0, .y = 0.3303, .z = -0.8264 } },
    .{ .{ .x = -0.833, .y = 0.379, .z = 1.435 }, .{ .x = -0.841, .y = 0.378, .z = -1.506 } },
    .{ .{ .x = -0.88, .y = 0.34, .z = 1.585 }, .{ .x = -0.93, .y = 0.345, .z = -1.555 } },
    .{ .{ .x = -0.8632, .y = 0.352, .z = 1.375 }, .{ .x = -0.8331, .y = 0.372, .z = -1.375 } },
    .{ .{ .x = -0.9, .y = 0.355, .z = 1.33 }, .{ .x = -0.87, .y = 0.47, .z = -1.13 } },
    .{ .{ .x = -0.86, .y = 0.565, .z = 1.24 }, .{ .x = -0.86, .y = 0.565, .z = -1.24 } },
    .{ .{ .x = -0.9, .y = 0.46, .z = 1.38 }, .{ .x = -0.9, .y = 0.46, .z = -1.36 } },
    .{ .{ .x = -0.866, .y = 0.370, .z = 1.36 }, .{ .x = -0.866, .y = 0.370, .z = -1.55 } },
    .{ .{ .x = -0.862, .y = 0.360, .z = 1.39 }, .{ .x = -0.862, .y = 0.360, .z = -1.35 } },
    .{ .{ .x = -0.873, .y = 0.370, .z = 1.375 }, .{ .x = -0.881, .y = 0.370, .z = -1.585 } },
};

pub const flat_time: f32 = 3;
const flat_settle: f32 = 0.3;

pub const Input = struct {
    throttle: f32 = 0,
    steer: f32 = 0,
    brake: bool = false,
    boost: bool = false,
    battle_nitro: bool = false,
    trick: bool = false,
    shock: bool = false,
    assist: f32 = 0,

    // Run once per player tick, after combining keyboard, trigger and touch.
    // A dedicated handbrake tap stays a powered slide. Holding the service
    // brake into a corner progressively trades speed for a tighter line.
    pub fn racePedal(input: *Input, v: *const Vehicle, raw_steer: f32) void {
        const threshold = 0.3;
        if (input.throttle >= -threshold or v.speed <= racephys.drift_entry) return;
        if (@abs(raw_steer) <= racephys.drift_steer and v.drift_dir == 0) return;

        if (v.twoWheeled()) {
            input.brake = true;
            input.throttle = 1;
            return;
        }
        if (@abs(raw_steer) <= racephys.drift_steer) return;

        input.brake = true;
        const t = math.clamp01(v.drift_time / 0.45);
        // Keep trigger travel continuous across the entry threshold and
        // carry braking intent through to the nitro cutout.
        const pressure = 0.1 + 0.5 * t * t * (3 - 2 * t);
        input.throttle = -threshold + (input.throttle + threshold) * pressure;
    }
};

pub const race_settle: f32 = 0.6;

fn raceDrive(speed: f32, top: f32, setup: *const @import("racetune.zig").Setup) f32 {
    const pace = @max(speed, 0) / @max(top, 1);
    const pace4 = pace * pace * pace * pace;

    return @max(0, setup.drive * (1 - pace4)) + setup.launch * math.clamp01(1 - speed / racephys.launch_end);
}

fn racePull(v: Vehicle, top: f32, drive: f32) f32 {
    if (ramps.under(v.pos.x, v.pos.z)) return 0;

    const pace = @max(v.speed, 0) / @max(top, 1);

    return @max(0, drive * racephys.pull * (1 - pace * pace * pace * pace));
}

pub fn nitroDrive(speed: f32, top: f32, force: f32, since: f32) f32 {
    const p = racephys;
    const build = p.nitro_low + (1 - p.nitro_low) * math.clamp01(speed / 25);
    const punch = 1 + p.nitro_punch * @exp(-since / 0.35);

    return force * build * punch * math.clamp01((top - speed) / (top * p.nitro_fade));
}

fn overBleed(v: Vehicle) f32 {
    const p = racephys;
    const x = math.clamp01(v.rush.idle / p.over_ease);

    return p.over_hold + (p.over_bleed - p.over_hold) * x * x * (3 - 2 * x);
}

pub const nitro_burn: f32 = 3.2;
pub const nitro_refill: f32 = 8;
pub const nitro_delay: f32 = 1.2;

pub const Vehicle = struct {
    kind: u8,
    pos: Vec3,
    prev: Vec3,
    yaw: f32,
    before: Pose = .{},
    marine: amphibious.State = .{},
    speed: f32 = 0,
    side: f32 = 0,
    vy: f32 = 0,
    climb: f32 = 0,
    droop: f32 = 0,
    raised: f32 = 0,
    aloft: f32 = 0,
    load: f32 = 1,
    steer: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    spin: f32 = 0,
    grounded: bool = true,
    occupied: bool = false,
    hp: f32 = 0,
    since_hurt: f32 = 99,
    wreck: f32 = 0,
    home: Vec3 = .{},
    home_yaw: f32 = 0,
    yaw_kick: f32 = 0,
    jolt: f32 = 0,
    jolt_roll: f32 = 0,
    impact: f32 = 0,
    scrape: f32 = 0,
    pinned: f32 = 0,
    nitro: f32 = 1,
    nitro_idle: f32 = 0,
    boosting: bool = false,
    boost_start: f32 = 0,
    exhaust_heat: f32 = 0,
    yaw_rate: f32 = 0,
    ground_pitch: f32 = 0,
    ground_roll: f32 = 0,
    body_pitch: f32 = 0,
    body_pitch_v: f32 = 0,
    body_roll: f32 = 0,
    body_roll_v: f32 = 0,
    paved: bool = true,
    tilt_time: f32 = 0,
    righting: f32 = 0,
    remote: bool = false,
    lean: f32 = 0,
    lean_v: f32 = 0,
    loose: f32 = 0,
    wheelie: f32 = 0,
    lane: u16 = 0,
    down: f32 = 0,
    down_side: f32 = 1,
    slip: f32 = 0,
    thrown: bool = false,
    racing: bool = false,
    drift_dir: f32 = 0,
    drift_time: f32 = 0,
    drift_slack: f32 = 0,
    drift_hit: bool = false,
    drifts: u8 = 0,
    drift_last: f32 = 0,
    drift_clean: bool = false,
    drift_out: f32 = 0,
    show_roll: f32 = 0,
    rush: rush.State = .{},
    flat: [4]f32 = @splat(0),
    smash: smash.Smash = .{},
    over: bool = false,

    pub fn wheelCount(v: Vehicle) usize {
        return if (v.twoWheeled()) 2 else 4;
    }

    pub fn wheelAt(v: Vehicle, w: usize) Vec3 {
        const two = v.twoWheeled();
        const axle = axles[v.kind][if (two) w else w / 2];
        const out: f32 = if (two) 0 else if (w % 2 == 0) -@abs(axle.x) else @abs(axle.x);

        return v.pos.add(v.flank().scale(out)).add(.{ .y = axle.y }).add(v.nose().scale(axle.z));
    }

    pub fn puncture(v: *Vehicle, w: usize) bool {
        if (v.flat[w] > flat_time - flat_settle) return false;

        v.flat[w] = flat_time;

        return true;
    }

    pub fn remember(v: *Vehicle) void {
        v.prev = v.pos;
        v.before = .{ .marine = v.marine, .yaw = v.yaw, .pitch = v.pitch, .roll = v.roll, .ground_pitch = v.ground_pitch, .ground_roll = v.ground_roll, .body_pitch = v.body_pitch, .body_roll = v.body_roll, .steer = v.steer, .spin = v.spin, .lean = v.lean, .wheelie = v.wheelie, .set = true };
    }

    pub fn eased(v: Vehicle, alpha: f32) Vehicle {
        var out = v;

        out.pos = v.prev.lerp(v.pos, alpha);
        out.prev = out.pos;

        if (!v.before.set or v.remote) return out;

        const b = v.before;
        const turn = std.math.atan2(@sin(v.yaw - b.yaw), @cos(v.yaw - b.yaw));

        if (@abs(turn) > pose_jump or v.prev.distance(v.pos) > 3) return out;

        out.marine.blend(b.marine, alpha);
        out.yaw = b.yaw + turn * alpha;
        out.pitch = b.pitch + (v.pitch - b.pitch) * alpha;
        out.roll = b.roll + (v.roll - b.roll) * alpha;
        out.ground_pitch = b.ground_pitch + (v.ground_pitch - b.ground_pitch) * alpha;
        out.ground_roll = b.ground_roll + (v.ground_roll - b.ground_roll) * alpha;
        out.body_pitch = b.body_pitch + (v.body_pitch - b.body_pitch) * alpha;
        out.body_roll = b.body_roll + (v.body_roll - b.body_roll) * alpha;
        out.steer = b.steer + (v.steer - b.steer) * alpha;
        out.spin = b.spin + (v.spin - b.spin) * alpha;
        out.lean = b.lean + (v.lean - b.lean) * alpha;
        out.wheelie = b.wheelie + (v.wheelie - b.wheelie) * alpha;

        return out;
    }

    pub fn bank(v: Vehicle) f32 {
        if (v.down > 0 or v.righting > 0) return v.roll + v.lean;

        const limit = @min(lean_cap, v.spec().tilt) + 0.04;

        return v.roll + std.math.clamp(v.lean + v.show_roll, -limit, limit);
    }

    pub fn yawLimit(v: Vehicle) f32 {
        const h = v.handling();
        const pace = @abs(v.speed);
        const turn_pace = if (v.racing and !v.twoWheeled()) pace - @max(0, pace - h.top) * 0.35 else pace;
        const grip = surfaceGrip(v.paved) * gravity * h.grip * limp(v).grip;
        const tilt: f32 = if (v.racing and v.twoWheeled()) @max(racephys.lean_turn_floor, @tan(v.spec().tilt) / @tan(lean_cap)) else 1;

        const turn = rush.tune(v.rush.tier).turn;

        return @min(pace * @tan(h.steer) / h.wheelbase, grip * h.turn_cap * tilt / @max(turn_pace, 1)) * turn;
    }

    pub fn handling(v: Vehicle) Handling {
        if (!v.racing) return roaming(v.spec(), v.kind);

        return race_handling[v.kind];
    }

    pub fn topSpeed(v: Vehicle) f32 {
        return if (v.racing or openRoads()) race_setups[v.kind].top else v.spec().top_speed;
    }

    pub fn alive(v: Vehicle) bool {
        return v.wreck <= 0;
    }

    pub fn twoWheeled(v: Vehicle) bool {
        return v.spec().class == .bike;
    }

    pub fn spec(v: Vehicle) Spec {
        return specs[v.kind];
    }

    pub fn forward(v: Vehicle) Vec3 {
        return math.flatDir(v.yaw);
    }

    pub fn right(v: Vehicle) Vec3 {
        return v.forward().cross(math.up);
    }

    pub fn facing(v: Vehicle) f32 {
        return if (v.twoWheeled()) v.yaw else v.yaw - v.rush.spin;
    }

    pub fn nose(v: Vehicle) Vec3 {
        return math.flatDir(v.facing());
    }

    pub fn flank(v: Vehicle) Vec3 {
        return v.nose().cross(math.up);
    }

    pub fn whirling(v: Vehicle) bool {
        return !v.twoWheeled() and v.rush.spinning();
    }

    pub fn radius(v: Vehicle) f32 {
        return @max(v.spec().width * 0.45, 0.35);
    }

    pub fn reach(v: Vehicle) f32 {
        return v.spec().length * 0.5;
    }

    pub fn center(v: Vehicle) Vec3 {
        return v.pos.add(.{ .y = v.spec().height * 0.45 });
    }

    pub fn seat(v: Vehicle) Vec3 {
        const s = v.spec();

        return v.pos.add(v.forward().scale(s.seatZ())).add(.{ .y = s.seat });
    }
};

const gravity: f32 = 22;

const Ground = struct {
    y: f32,
    piece: bool,
};

fn groundAt(pieces: []const map.Piece, p: Vec3, r: f32, climb: f32, lane: ?u16) Ground {
    const soil = terrain.height(p.x, p.z);
    const road = if (lane) |i| race_route.track.surface(p.x, p.z, i, soil) else soil;
    var best = road;
    var piece = false;
    const box: @import("geom.zig").Rect = .{ .min_x = p.x - r, .max_x = p.x + r, .min_z = p.z - r, .max_z = p.z + r };

    var near = grid.rect(pieces, box);

    while (near.next()) |pc| {
        const top = pc.shape.topOver(box) orelse continue;

        if (top <= p.y + climb and top > best) {
            best = top;
            piece = true;
        }
    }

    if (floor.height(p.x, p.z, p.y + climb)) |top| best = @max(best, top);

    if (ramps.height(p.x, p.z, p.y)) |deck| {
        const top = deck + (road - soil) * (1 - ramps.entry(p.x, p.z));

        if (top > best) {
            best = top;
            piece = true;
        }
    }

    return .{ .y = best, .piece = piece };
}

fn blocked(pieces: []const map.Piece, p: Vec3, r: f32, climb: f32, height: f32) bool {
    const box: @import("geom.zig").Rect = .{ .min_x = p.x - r, .max_x = p.x + r, .min_z = p.z - r, .max_z = p.z + r };

    var near = grid.rect(pieces, box);

    while (near.next()) |pc| {
        const top = pc.shape.topOver(box) orelse continue;

        if (top > p.y + climb and pc.shape.bottom() < p.y + height) return true;
    }

    return false;
}

const Contact = struct {
    y: f32,
    pitch: f32,
    roll: f32,
    paved: bool,
    feet: [4]f32 = @splat(0),
    lane: ?u16 = null,
};

fn bankAt(pieces: []const map.Piece, v: Vehicle, base: Vec3, climb: f32, lane: ?u16) f32 {
    const side = v.right().scale(0.45 * battle_ground.bankSign());
    const left = groundAt(pieces, base.sub(side), 0.05, climb, lane);
    const right = groundAt(pieces, base.add(side), 0.05, climb, lane);

    if (left.piece != right.piece) return 0;

    return std.math.clamp(std.math.atan2(right.y - left.y, 0.9), -0.3, 0.3);
}

const bank_limit: f32 = 0.9;

fn contact(pieces: []const map.Piece, v: Vehicle, base: Vec3) Contact {
    const s = v.spec();
    const climb = v.handling().climb;
    const two = s.class == .bike;
    const half_l = s.length * 0.34;
    const half_w: f32 = if (two) 0 else s.width * 0.4;
    const f = v.nose().scale(half_l);
    const r = v.flank().scale(half_w * battle_ground.bankSign());
    const pr: f32 = if (two) 0.12 else 0.18;
    const shoulder = terrain.roadDistance(base.x, base.z);
    const lane = if (v.racing and shoulder < terrain.road_half + 3) race_route.track.onto(base.x, base.z, v.lane) else null;
    const bank = if (two) bankAt(pieces, v, base, climb, lane) else 0;
    const fl = groundAt(pieces, base.add(f).sub(r), pr, climb, lane);
    const fr = groundAt(pieces, base.add(f).add(r), pr, climb, lane);
    const bl = groundAt(pieces, base.sub(f).sub(r), pr, climb, lane);
    const br = groundAt(pieces, base.sub(f).add(r), pr, climb, lane);
    const front = (fl.y + fr.y) * 0.5;
    const back = (bl.y + br.y) * 0.5;
    const left = (fl.y + bl.y) * 0.5;
    const right_y = (fr.y + br.y) * 0.5;
    const mean = (front + back) * 0.5;
    const pitch = std.math.clamp(std.math.atan2(front - back, half_l * 2), -0.6, 0.6);
    const road = shoulder < terrain.road_half + 1;
    const steepest: f32 = if (v.racing and !road) bank_limit else 0.5;
    const roll = if (two) bank else std.math.clamp(std.math.atan2(right_y - left, @max(half_w * 2, 0.5)), -steepest, steepest);
    const rise = @tan(pitch) * half_l;
    const tilt = if (two) 0 else @tan(roll) * half_w;
    const lift = @max(@max(fl.y - (mean + rise - tilt), fr.y - (mean + rise + tilt)), @max(bl.y - (mean - rise - tilt), br.y - (mean - rise + tilt)));

    return .{
        .y = mean + @max(lift, 0) * (if (v.racing and ramps.under(base.x, base.z)) @as(f32, 0.5) else 1),
        .pitch = pitch,
        .roll = roll,
        .paved = fl.piece or br.piece or road or terrain.current == .facility or terrain.current == .prism,
        .feet = .{ fl.y, fr.y, bl.y, br.y },
        .lane = lane,
    };
}

fn footing(v: Vehicle, touch: Contact, ground: f32) f32 {
    if (v.rush.clearing() or (v.grounded and v.rush.landed <= 0)) return ground;

    const s = v.spec();
    const flying = v.rush.air != .none;
    const rise = @tan(v.ground_pitch) * s.length * 0.34;
    const tilt = if (v.twoWheeled() or flying) 0 else @tan(v.ground_roll) * s.width * 0.4;
    const front = @max(touch.feet[0] + tilt, touch.feet[1] - tilt) - rise;
    const back = @max(touch.feet[2] + tilt, touch.feet[3] - tilt) + rise;
    const share = if (v.grounded) @min(1, v.rush.landed / foot_ease) else if (flying) 1 else @min(1, v.aloft / foot_ease);

    return ground + std.math.clamp(@max(front, back) - ground, 0, foot_lift) * share;
}

const foot_ease: f32 = 0.25;
const bump_stop: f32 = 1.35;
const foot_lift: f32 = 0.6;
const foot_rate: f32 = 23;
const bike_limit: f32 = 22;
const hard_landing: f32 = 14;

fn supportBody(v: *Vehicle) void {
    const soil = battle_ground.support(v.pos, v.yaw, v.ground_pitch, v.ground_roll, axles[v.kind], false);
    v.raised = @max(0, soil - v.pos.y);
    v.pos.y += v.raised;
}

fn clearance(v: Vehicle, touch: Contact) f32 {
    const s = v.spec();
    const rise = @tan(v.ground_pitch) * s.length * 0.34;
    const tilt = @tan(v.ground_roll) * s.width * 0.4;

    return @max(@max(touch.feet[0] - rise + tilt, touch.feet[1] - rise - tilt), @max(touch.feet[2] + rise + tilt, touch.feet[3] + rise - tilt));
}

fn surfaceGrip(paved: bool) f32 {
    if (paved) return 1;

    if (@import("maps/registry.zig").current()) |d| return d.grip;

    return switch (terrain.current) {
        .desert => 0.72,
        .valley, .islands, .conquest => 0.84,
        else => 0.95,
    };
}

pub fn massOf(v: Vehicle) f32 {
    return v.handling().mass;
}

fn massive(file: []const u8) bool {
    return std.mem.indexOf(u8, file, "mesa") != null;
}

const Massive = struct {
    x: f32,
    z: f32,
    top: f32,
    c: f32,
    sn: f32,
    lo_x: f32,
    hi_x: f32,
    lo_z: f32,
    hi_z: f32,
    ex: f32,
    ez: f32,
};

const massive_cap: usize = 512;
var massive_list: [massive_cap]Massive = undefined;
var massive_count: usize = 0;
var massive_ptr: usize = 0;
var massive_len: usize = std.math.maxInt(usize);
var massive_over = false;

fn gatherMassive() void {
    var n: usize = 0;
    var over = false;

    for (world.placements) |pl| {
        const info = props.info(pl.kind);

        if (info.collide != .none or !massive(info.file)) continue;

        if (n == massive_cap) {
            over = true;
            break;
        }

        const s = pl.scale * 0.85;

        massive_list[n] = .{
            .x = pl.pos.x,
            .z = pl.pos.z,
            .top = pl.pos.y + info.max[1] * pl.scale * 0.5,
            .c = @cos(pl.yaw),
            .sn = @sin(pl.yaw),
            .lo_x = info.min[0] * s,
            .hi_x = info.max[0] * s,
            .lo_z = info.min[2] * s,
            .hi_z = info.max[2] * s,
            .ex = @max(@abs(info.min[0]), @abs(info.max[0])) * s,
            .ez = @max(@abs(info.min[2]), @abs(info.max[2])) * s,
        };
        n += 1;
    }

    massive_count = n;
    massive_over = over;
    massive_ptr = @intFromPtr(world.placements.ptr);
    massive_len = world.placements.len;
}

fn insideMassiveSlow(p: Vec3, r: f32) bool {
    for (world.placements) |pl| {
        const info = props.info(pl.kind);

        if (info.collide != .none or !massive(info.file)) continue;

        const s = pl.scale * 0.85;
        const ex = @max(@abs(info.min[0]), @abs(info.max[0])) * s + r;
        const ez = @max(@abs(info.min[2]), @abs(info.max[2])) * s + r;
        const dx = p.x - pl.pos.x;
        const dz = p.z - pl.pos.z;

        if (dx * dx + dz * dz > ex * ex + ez * ez) continue;

        if (p.y > pl.pos.y + info.max[1] * pl.scale * 0.5) continue;

        const c = @cos(pl.yaw);
        const sn = @sin(pl.yaw);
        const lx = dx * c - dz * sn;
        const lz = dx * sn + dz * c;

        if (lx > info.min[0] * s - r and lx < info.max[0] * s + r and lz > info.min[2] * s - r and lz < info.max[2] * s + r) return true;
    }

    return false;
}

fn insideMassive(p: Vec3, r: f32) bool {
    if (@intFromPtr(world.placements.ptr) != massive_ptr or world.placements.len != massive_len) gatherMassive();

    if (massive_over) return insideMassiveSlow(p, r);

    for (massive_list[0..massive_count]) |m| {
        const ex = m.ex + r;
        const ez = m.ez + r;
        const dx = p.x - m.x;
        const dz = p.z - m.z;

        if (dx * dx + dz * dz > ex * ex + ez * ez) continue;

        if (p.y > m.top) continue;

        const lx = dx * m.c - dz * m.sn;
        const lz = dx * m.sn + dz * m.c;

        if (lx > m.lo_x - r and lx < m.hi_x + r and lz > m.lo_z - r and lz < m.hi_z + r) return true;
    }

    return false;
}

fn seaward(pieces: []const map.Piece, from: Vec3, to: Vec3) bool {
    const adrift = @import("movement.zig").adrift;

    return adrift(pieces, to) and !adrift(pieces, from);
}

fn railNormal(x: f32, z: f32) Vec3 {
    const e: f32 = 0.25;
    const n = Vec3{ .x = terrain.rail(x + e, z) - terrain.rail(x - e, z), .z = terrain.rail(x, z + e) - terrain.rail(x, z - e) };
    const len = n.length();

    return if (len > 1e-4) n.scale(1 / len) else .{};
}

const wall_loss: f32 = 0.012;
const wall_loss_cap: f32 = 0.35;
const wall_turn: f32 = 0.05;

fn wallLoss(into: f32) f32 {
    const floor_loss: f32 = if (into > 2) racephys.wall_floor else 0;

    return std.math.clamp(floor_loss + (into - 2) * wall_loss, 0, wall_loss_cap);
}

fn scrapeWall(v: *Vehicle, vel: Vec3, n: Vec3, into: f32) f32 {
    const fresh = v.scrape <= 0;
    const flat = Vec3{ .x = vel.x, .z = vel.z };
    const along = flat.add(n.scale(into));
    const keep = if (fresh) 1 - wallLoss(into) else 0.997;
    const out = along.scale(keep).add(n.scale(@min(into * 0.12, 1.5)));

    turnToward(v, along, if (fresh) 0.75 else 0.2, wall_turn);

    v.speed = out.dot(v.forward());
    v.side = out.dot(v.right());
    v.yaw_rate *= 0.4;
    v.scrape = 0.25;

    return if (fresh) into else 0;
}

fn pry(v: *Vehicle, pieces: []const map.Piece, throttle: f32, dt: f32) void {
    const stuck = @abs(v.speed) < unstick_speed and throttle > 0.5 and (v.scrape > 0 or hull(pieces, v.*, v.pos.add(v.forward().scale(0.15)), 1));

    v.pinned = if (stuck) v.pinned + dt else @max(0, v.pinned - dt * 2);

    if (v.pinned < unstick_wait) return;

    const n = railNormal(v.pos.x, v.pos.z);
    const out = if (n.x != 0 or n.z != 0) n else v.forward().scale(-1);
    const to = v.pos.add(out.scale(unstick_push * dt));

    if (!hull(pieces, v.*, to, -1)) v.pos = to;

    const along = Vec3{ .x = -out.z, .z = out.x };
    const f = v.forward();
    const way = (if (along.x * f.x + along.z * f.z < 0) along.scale(-1) else along).add(out.scale(0.6));
    const want = std.math.atan2(way.x, way.z);
    const diff = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

    v.yaw += std.math.clamp(diff, -unstick_turn * dt, unstick_turn * dt);
}

fn turnToward(v: *Vehicle, course: Vec3, share: f32, cap: f32) void {
    if (course.flatLength() < 2) return;

    const way = if (v.speed < 0) course.scale(-1) else course;
    const want = std.math.atan2(way.x, way.z);
    const diff = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

    if (@abs(diff) >= 1.4) return;

    const loose = v.racing or std.math.isInf(cap);
    const limit = if (!loose or (v.grounded and v.rush.air == .none and v.rush.tier == .off)) cap else std.math.inf(f32);

    v.yaw += std.math.clamp(diff * share, -limit, limit);
}

fn deflect(v: *Vehicle, pieces: []const map.Piece, part: Vec3, dir_sign: f32) bool {
    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));

    for ([_]f32{ 0.12, -0.12, 0.24, -0.24, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05 }) |angle| {
        const c = @cos(angle);
        const sn = @sin(angle);
        const bent = Vec3{ .x = part.x * c - part.z * sn, .z = part.x * sn + part.z * c };
        const to = Vec3{ .x = v.pos.x + bent.x * c, .y = v.pos.y, .z = v.pos.z + bent.z * c };

        if (hull(pieces, v.*, to, dir_sign)) continue;

        const lost = vel.sub(.{ .x = (vel.x * c - vel.z * sn) * c, .z = (vel.x * sn + vel.z * c) * c });

        if (jams(v, lost)) return true;

        const fresh = v.scrape <= 0;
        const into = vel.flatLength() * @abs(sn);
        const keep = c * (if (fresh) 1 - wallLoss(into) * 0.5 else 1);
        const out = Vec3{ .x = (vel.x * c - vel.z * sn) * keep, .z = (vel.x * sn + vel.z * c) * keep };

        v.pos.x = to.x;
        v.pos.z = to.z;
        turnToward(v, out, 0.6, wall_turn);
        v.speed = out.dot(v.forward());
        v.side = out.dot(v.right());
        v.yaw_rate *= 0.4;
        v.scrape = 0.25;

        if (fresh) thud(v, into);

        return true;
    }

    return false;
}

fn thud(v: *Vehicle, into: f32) void {
    if (into < 2.5) return;

    const k = @min(1, into / 30);

    v.impact = @max(v.impact, k);
    v.jolt = -k * 0.08;

    if (v.twoWheeled() and into > wall_fall and !v.rush.immune()) fall(v);
}

const wall_fall: f32 = 25;
const guard_time: f32 = 0.6;
const unstick_speed: f32 = 3;
const unstick_wait: f32 = 0.5;
const unstick_push: f32 = 3;
const unstick_turn: f32 = 2.2;
const drift_gain: f32 = 3.6;
const drift_spin: f32 = 2.4;
const drift_catch: f32 = 0.12;
const drift_hold: f32 = 4;
const drift_swap: f32 = 0.1;
const drift_done: f32 = 0.05;
const align_dead: f32 = 0.04;
const align_gain: f32 = 2.5;
const align_cap: f32 = 1.4;

const Turn = struct { rate: f32, grip: ?f32 = null };

fn yawResponse(v: Vehicle, h: Handling, target: f32) f32 {
    const pace = math.clamp01((@abs(v.speed) - 10) / 22);
    const unwinding = @abs(target) < @abs(v.yaw_rate) or target * v.yaw_rate < 0;

    return h.response + pace * (if (unwinding) h.unwind else h.quicken);
}

fn latchDrift(v: *Vehicle, steer: f32, handbrake: bool, braking: bool, dt: f32) void {
    const slip = std.math.atan2(v.side, @max(@abs(v.speed), 4));
    const p = racephys;

    if (v.drift_dir == 0) {
        if (!handbrake or v.speed < p.drift_entry) return;

        if (@abs(steer) > p.drift_steer) {
            v.drift_dir = std.math.sign(steer);
        } else if (@abs(v.side) > 1.5) {
            v.drift_dir = -std.math.sign(v.side);
        }

        v.drift_slack = 0;
        v.drift_hit = false;

        return;
    }

    if (v.speed < 8 or (!v.grounded and v.rush.air != .none)) return endDrift(v, braking);

    if (handbrake) {
        v.drift_slack = 0;

        if (steer * v.drift_dir < -0.5 and @abs(slip) < drift_swap) v.drift_dir = -v.drift_dir;

        return;
    }

    if (steer * v.drift_dir > p.drift_keep) {
        v.drift_slack = 0;

        return;
    }

    v.drift_slack += dt;

    if (steer * v.drift_dir < -p.drift_keep or v.drift_slack > p.drift_slack) endDrift(v, braking);
}

fn driftBite(v: Vehicle) f32 {
    if (!v.racing or v.drift_dir == 0) return 0;

    const x = math.clamp01((v.drift_time - 1.7) / 0.9);

    return math.clamp01(v.drift_time / 0.2) * (1 - x * x * (3 - 2 * x));
}

fn driftThrust(v: Vehicle) f32 {
    if (!v.racing or v.drift_dir == 0) return 1;

    const p = racephys;

    return 1 - p.drift_hold_choke - (p.drift_choke - p.drift_hold_choke) * driftBite(v);
}

fn endDrift(v: *Vehicle, braking: bool) void {
    const p = racephys;
    const clean = v.drift_time >= p.drift_clean and !v.drift_hit and (v.grounded or v.rush.air == .none);

    v.drift_dir = 0;
    v.drift_slack = 0;
    v.drift_last = v.drift_time;
    v.drift_clean = clean;
    v.drifts +%= 1;
    v.drift_out = p.drift_recover;

    if (clean and !braking) {
        const top = v.handling().top * (if (v.boosting) rush.tune(v.rush.tier).top else 1);
        const mag = @sqrt(v.speed * v.speed + v.side * v.side);
        const gain = @min(p.drift_kick, @max(0, top - mag));

        if (mag > 1) {
            v.speed += v.speed / mag * gain;
            v.side += v.side / mag * gain;
        }
    }
}

fn raceTurn(v: Vehicle, input: Input, lat_max: f32) Turn {
    const limit = v.yawLimit();
    const steer = std.math.clamp(std.math.clamp(input.steer, -1, 1) + guard(v, input.assist), -1, 1);
    const slip = std.math.atan2(v.side, @max(@abs(v.speed), 4));

    if (v.speed > 8 and v.drift_dir != 0) {
        const into = v.drift_dir;
        const lean = steer * into;
        const angle = race_setups[v.kind].angle;
        const want = -into * (angle + racephys.drift_range * lean);
        const glide = lat_max * racephys.drift_grip / @max(@sqrt(v.speed * v.speed + v.side * v.side), 4);
        const course = into * @min(limit, glide) * (1.05 + 0.45 * lean);
        const over = math.clamp01((@abs(slip) - @abs(want)) / drift_catch);
        const gain = drift_gain + drift_hold * math.clamp01((@abs(slip) - @abs(want) * 0.8) / drift_catch);
        const rate = std.math.clamp(course + (slip - want) * gain, -drift_spin, drift_spin);
        const held = into * std.math.clamp(rate * into, -drift_spin, @abs(course) * 0.7);
        const grip = @min(@abs(v.speed * course), lat_max * racephys.drift_grip) * (0.5 + 0.5 * math.clamp01((@abs(slip) / @abs(want) - 0.5) / 0.4));

        return .{ .rate = rate + (held - rate) * over, .grip = grip + (lat_max * racephys.drift_grip - grip) * over };
    }

    var rate = std.math.sign(v.speed) * steer * limit;
    const loose = @abs(slip) - align_dead;

    if (loose > 0 and v.speed > 4) {
        const square = std.math.sign(slip) * @min(loose * align_gain, align_cap);

        rate = if (rate * square > 0) std.math.sign(square) * @max(@abs(rate), @abs(square)) else rate + square;
    }

    return .{ .rate = rate };
}

fn guard(v: Vehicle, strength: f32) f32 {
    if (strength <= 0 or v.speed < 6) return 0;

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
    const margin = v.spec().width * 0.5 + 3;
    const near = v.pos.add(vel.scale(guard_time * 0.5));
    const far = v.pos.add(vel.scale(guard_time));
    const gap = @min(terrain.rail(near.x, near.z), terrain.rail(far.x, far.z));

    if (gap >= margin or gap > 50) return 0;

    const swing = v.right().scale(vel.flatLength() * guard_time * 0.5);
    const base = v.pos.add(vel.scale(guard_time * 0.85));
    const right = base.add(swing);
    const left = base.sub(swing);
    const room = terrain.rail(right.x, right.z) - terrain.rail(left.x, left.z);

    if (@abs(room) < 0.2) return 0;

    return std.math.sign(room) * strength * math.clamp01((margin - gap) / margin);
}

fn straighten(v: *Vehicle) void {
    if (v.speed < 6) return;

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));

    turnToward(v, vel, 0.75, std.math.inf(f32));
    v.speed = vel.dot(v.forward());
    v.side = vel.dot(v.right());
    v.yaw_rate *= 0.3;
}

fn roadward(pos: Vec3, half_width: f32) ?Vec3 {
    const t = &race_route.track;

    if (t.count == 0) return null;

    const p = t.locate(pos);
    const wall = race_route.wallAt(t, p);

    if (wall <= 0 or @abs(p.lateral) < wall - half_width - 1) return null;

    return t.at(p.index).right.scale(-std.math.sign(p.lateral));
}

pub fn boxOf(v: Vehicle) smash.Box {
    const s = v.spec();

    return .{ .hx = s.width * 0.5, .hy = s.height * 0.46, .hz = s.length * 0.5, .ride = 0 };
}

fn stance(v: Vehicle, flip: f32) smash.Pose {
    const two = v.twoWheeled();
    const yaw = v.facing() - (if (two and !v.rush.whirl_flying) v.rush.spin else 0);
    const tip = v.pitch + (if (two) v.wheelie + flip else 0);
    const c = @cos(yaw);
    const sn = @sin(yaw);
    const flat = Vec3{ .x = sn, .z = c };
    const x = Vec3{ .x = c, .z = -sn };
    const z = flat.scale(@cos(tip)).add(.{ .y = @sin(tip) });
    const y = z.cross(x);
    const roll = v.bank() + (if (two) 0 else flip);

    return .{ .x = x.scale(@cos(roll)).add(y.scale(@sin(roll))), .y = y.scale(@cos(roll)).sub(x.scale(@sin(roll))), .z = z };
}

fn crashes(v: *Vehicle, n: Vec3, into: f32, cause: smash.Cause) bool {
    if (!v.racing or v.smash.on() or v.rush.wrecked() or v.rush.guard > 0) return false;

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side)).add(.{ .y = v.vy });

    if (cause == .wall and !smash.wrecks(vel.flatLength(), into)) return false;

    const box = boxOf(v.*);
    const heart = v.pos.add(stance(v.*, 0).y.scale(box.hy + box.ride));

    smash.begin(&v.smash, box, heart, stance(v.*, v.rush.roll), vel, n, into, cause);

    const roll = v.rush;

    v.rush = .{ .wreck = smash.lasts + 0.3, .serial = roll.serial, .launches = roll.launches, .lands = roll.lands, .spins = roll.spins };
    v.boosting = false;
    v.drift_dir = 0;
    v.steer = 0;
    v.wheelie = 0;
    v.lean = 0;
    v.yaw_rate = 0;
    v.impact = @min(0.9, into / 45);

    if (v.twoWheeled()) {
        v.down = smash.lasts;
        v.down_side = if (n.dot(v.right()) > 0) 1 else -1;
        v.thrown = true;
    }

    mirror(v);

    return true;
}

pub fn wreckFrom(v: *Vehicle, yaw: f32, into: f32) void {
    v.rush.guard = 0;
    v.rush.wreck = 0;

    if (into <= 0) {
        _ = crashes(v, math.up, smash.hard * 0.5, .landing);
    } else {
        _ = crashes(v, math.flatDir(yaw), @max(into, smash.hard + 1), .wall);
    }
}

pub fn tumble(v: *Vehicle, pieces: []const map.Piece, dt: f32) void {
    if (v.smash.on()) _ = smashStep(v, pieces, dt);
}

pub fn calm(v: *Vehicle) void {
    v.smash = .{ .serial = v.smash.serial };
    v.rush = .{};
    v.down = 0;
    v.down_side = 1;
    v.pitch = 0;
    v.roll = 0;
    v.lean = 0;
}

pub fn jams(v: *Vehicle, lost: Vec3) bool {
    const into = lost.flatLength();

    return into > 1 and crashes(v, lost.scale(-1 / into), into, .wall);
}

fn halts(v: *Vehicle, entry: Vec3) bool {
    const pace = entry.flatLength();

    if (pace < 1) return false;

    const lost = entry.sub(v.forward().scale(v.speed).add(v.right().scale(v.side)));

    return smash.wrecks(pace, lost.dot(entry) / pace) and jams(v, lost);
}

fn mirror(v: *Vehicle) void {
    const s = &v.smash;
    const flat_x = Vec3{ .x = s.pose.z.z, .z = -s.pose.z.x };
    const x = if (flat_x.length() > 0.02) flat_x.normalize() else v.right().scale(-1);
    const y = s.pose.z.cross(x);

    v.pos = s.origin(boxOf(v.*));
    v.yaw = std.math.atan2(-x.z, x.x);
    v.pitch = std.math.asin(std.math.clamp(s.pose.z.y, -1, 1));
    v.roll = std.math.atan2(s.pose.x.dot(y), s.pose.x.dot(x));
    v.lean = 0;
    v.speed = s.vel.dot(v.forward());
    v.side = s.vel.dot(v.right());
    v.vy = s.vel.y;
    v.grounded = false;
}

fn smashStep(v: *Vehicle, pieces: []const map.Piece, dt: f32) bool {
    if (v.smash.spent()) {
        v.smash = .{ .serial = v.smash.serial };
        v.down = 0;
        reset(v);

        return false;
    }

    if (!v.smash.on()) return false;

    v.remember();
    v.impact = @max(0, v.impact - dt * 3);
    v.impact = @max(v.impact, @min(0.45, smash.step(&v.smash, boxOf(v.*), pieces, dt) / 32));
    v.spin += v.speed * dt;
    mirror(v);

    return true;
}

fn faceOf(pieces: []const map.Piece, v: Vehicle, at: Vec3, dir_sign: f32) Vec3 {
    var out: Vec3 = .{};

    for (0..12) |k| {
        const angle = @as(f32, @floatFromInt(k)) * std.math.pi / 6.0;
        const dir = Vec3{ .x = @cos(angle), .z = @sin(angle) };

        if (!hull(pieces, v, at.add(dir.scale(0.5)), dir_sign)) out = out.add(dir);
    }

    if (out.length() > 0.3) return out.normalize();

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));

    return if (vel.length() > 0.5) vel.normalize().scale(-1) else v.forward().scale(-dir_sign);
}

fn cliff(v: Vehicle, travel: Vec3) ?Vec3 {
    const pace = travel.flatLength();

    if (!v.racing or !v.grounded or pace < 0.02) return null;

    const dir = Vec3{ .x = travel.x / pace, .z = travel.z / pace };
    const tip = v.pos.add(dir.scale(v.spec().length * 0.5 + pace));

    if (terrain.roadDistance(tip.x, tip.z) < terrain.road_half + 1.5) return null;

    const ahead = tip.add(dir.scale(1.2));
    const rise = terrain.height(ahead.x, ahead.z) - terrain.height(tip.x, tip.z);

    if (rise < 1.45) return null;

    const n = terrain.normal(tip.x + dir.x * 0.6, tip.z + dir.z * 0.6);
    const flat = Vec3{ .x = n.x, .z = n.z };

    return if (flat.length() > 0.05) flat.normalize() else dir.scale(-1);
}

fn touchdown(v: *Vehicle, perched: bool) bool {
    const edge = terrain.roadDistance(v.pos.x, v.pos.z) - terrain.road_half;
    const rail = terrain.rail(v.pos.x, v.pos.z);
    const over = perched or (rail < -0.4 and rail > -90 and !v.over);

    if (edge < 2.5 and !over) return false;

    const n = if (perched) math.up else terrain.normal(v.pos.x, v.pos.z);

    if (!over and n.y > 0.86) return false;

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side)).add(.{ .y = v.vy });
    const into = -vel.dot(n);

    if (into < (if (over) @as(f32, 2.5) else smash.belly)) return false;

    if (n.y > 0.62) return crashes(v, n, into, .landing);

    const flat = (Vec3{ .x = n.x, .z = n.z }).normalize();

    return crashes(v, flat, @max(into, smash.hard + 1), .wall);
}

fn pushOut(v: *Vehicle) bool {
    const reach = v.spec().length * 0.35;
    const spots = [_]f32{ reach, 0, -reach, reach, 0, -reach };
    const came = v.forward().scale(v.speed).add(v.right().scale(v.side));
    var clear: usize = 0;

    for (spots) |along| {
        const out = solids.escape(v.pos.add(v.nose().scale(along)), 0.3, 1.1) orelse {
            clear += 1;

            if (clear == 3) return false;

            continue;
        };
        const n = out.normalize();
        const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
        const into = -vel.dot(n);

        v.pos = v.pos.add(out);
        clear = 0;

        if (into <= 0) continue;

        if (crashes(v, n, into, .wall)) return true;

        const kept = vel.add(n.scale(into));
        const lost = came.sub(kept);

        if (smash.wrecks(came.flatLength(), lost.flatLength())) {
            v.speed = came.dot(v.forward());
            v.side = came.dot(v.right());

            if (jams(v, lost)) return true;
        }

        v.speed = kept.dot(v.forward());
        v.side = kept.dot(v.right());
    }

    return crashes(v, math.up, 3, .landing);
}

fn mounts(v: *Vehicle, from: f32) bool {
    const s = v.spec();

    if (v.vy >= 0 or @abs(terrain.rail(v.pos.x, v.pos.z)) > (s.length + s.width) * 0.5) return false;

    const rail = race_route.railBeside(&race_route.track, v.pos) orelse return false;

    if (from <= rail.crest or v.pos.y > rail.crest or rail.past > rail_thick) return false;

    const reach = @abs(v.nose().dot(rail.out)) * s.length * 0.5 + @abs(v.flank().dot(rail.out)) * s.width * 0.5;

    return rail.past + reach > mount_bite and crashes(v, math.up, @max(-v.vy, 3), .landing);
}

fn pushBehind(v: *Vehicle, rail: race_route.Rail) f32 {
    const s = v.spec();
    const reach = @abs(v.nose().dot(rail.out)) * s.length * 0.5 + @abs(v.flank().dot(rail.out)) * s.width * 0.5;
    const deep = rail_thick + reach - rail.past;

    if (deep <= 0) return 0;

    v.pos = v.pos.add(rail.out.scale(@min(deep, if (deep > rail_deep) rail_ease else deep)));

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
    const into = -vel.dot(rail.out);

    if (into <= 0 or crashes(v, rail.out, into, .wall)) return 0;

    return scrapeWall(v, vel, rail.out, into);
}

const rail_thick: f32 = 0.3;
const mount_bite: f32 = 0.35;
const rail_lost: f32 = 1.5;
const rail_deep: f32 = 0.6;
const rail_ease: f32 = 0.12;

fn railPush(v: *Vehicle) f32 {
    const s = v.spec();
    const hl = s.length * 0.5;
    const hw = s.width * 0.5;
    const offsets = [_][2]f32{ .{ hl, hw }, .{ hl, -hw }, .{ -hl, hw }, .{ -hl, -hw }, .{ hl, 0 }, .{ -hl, 0 }, .{ 0, hw }, .{ 0, -hw } };
    const margin: f32 = 0.04;
    var hit_speed: f32 = 0;
    var inward: ?Vec3 = null;

    const links = if (v.racing) solids.fencesNear(v.pos) else &.{};
    const centre = v.pos;

    const room = terrain.rail(v.pos.x, v.pos.z);
    const near = room <= hl + hw + 2;
    var clear = !near;

    if (v.racing and near and (v.over or !v.grounded or room < hl + hw + margin)) {
        const rail = race_route.railBeside(&race_route.track, v.pos);

        if (rail) |b| {
            const high = v.pos.y > b.crest;

            v.over = b.past > 0 and (v.over or high or b.past > rail_lost);
            clear = high or v.over;

            if (v.over and !high) hit_speed = pushBehind(v, b);

            if (v.smash.on()) return 0;
        } else {
            v.over = false;
            clear = true;
        }
    } else if (!near) v.over = false;

    if (links.len == 0 and clear) return hit_speed;

    for (0..6) |_| {
        const fwd = v.forward();
        const right = v.right();
        const nose = v.nose();
        const flank = v.flank();
        var deepest: f32 = 0;
        var at = Vec3{};
        var plank: ?Vec3 = null;

        for (offsets) |o| {
            const p = v.pos.add(nose.scale(o[0])).add(flank.scale(o[1]));
            const sd = terrain.rail(p.x, p.z);
            const pen = margin - sd;

            if (!clear and sd < 50 and pen > deepest) {
                deepest = pen;
                at = p;
                plank = null;
            }

            for (links) |k| {
                const gap = solids.fenceGap(k, centre, p) orelse continue;

                if (margin - gap.room > deepest) {
                    deepest = margin - gap.room;
                    at = p;
                    plank = gap.n;
                }
            }
        }

        if (deepest <= 0) break;

        var n = plank orelse railNormal(at.x, at.z);
        const astride = v.racing and plank == null and deepest > rail_deep;

        if (v.racing and plank == null) {
            if (inward == null) inward = roadward(v.pos, hw);

            if (inward) |w| {
                if (n.x * w.x + n.z * w.z < 0) n = w;
            }
        }

        if (n.x == 0 and n.z == 0) break;

        const shift = if (astride) rail_ease else deepest;

        v.pos.x += n.x * shift;
        v.pos.z += n.z * shift;

        const vel = fwd.scale(v.speed).add(right.scale(v.side));
        const into = vel.x * n.x + vel.z * n.z;

        if (into < 0 and crashes(v, n, -into, .wall)) return 0;

        if (into < 0 and v.racing) {
            hit_speed = @max(hit_speed, scrapeWall(v, vel, n, -into));
        } else if (into < 0) {
            const kept = Vec3{ .x = vel.x - n.x * into * 1.1, .z = vel.z - n.z * into * 1.1 };
            const scrub = 1 - @min(0.35, -into * 0.03);

            v.speed = (kept.x * fwd.x + kept.z * fwd.z) * scrub;
            v.side = kept.x * right.x + kept.z * right.z;
            v.yaw_rate *= 0.7;
            hit_speed = @max(hit_speed, -into);
        }

        if (astride) break;
    }

    return hit_speed;
}

pub fn fits(v: Vehicle, pieces: []const map.Piece) bool {
    return !hull(pieces, v, v.pos, 1) and !hull(pieces, v, v.pos, -1);
}

const wriggle_wait: f32 = 0.5;
const wriggle_most: f32 = 2;
const wriggle_back: f32 = 2.4;
const wriggle_spin: f32 = 2.4;

fn openAhead(v: Vehicle, pieces: []const map.Piece, yaw: f32) bool {
    var probe = v;

    probe.yaw = yaw;

    for ([_]f32{ 0.4, 1.1, 1.9, 2.7 }) |far| {
        if (hull(pieces, probe, v.pos.add(math.flatDir(yaw).scale(far)), 1)) return false;
    }

    return true;
}

fn openWay(v: Vehicle, pieces: []const map.Piece, steer: f32) ?f32 {
    if (openAhead(v, pieces, v.yaw)) return 0;

    const steered = @abs(steer) > 0.2;
    const side: f32 = if (steered) -std.math.sign(steer) else 1;
    const angles = [_]f32{ 0.2, 0.4, 0.6, 0.8, 1, 1.2 };

    for (angles) |a| {
        if (openAhead(v, pieces, v.yaw + a * side)) return a * side;
        if (!steered and openAhead(v, pieces, v.yaw - a * side)) return -a * side;
    }

    return null;
}

fn squeezeOut(v: *Vehicle, pieces: []const map.Piece, dt: f32) bool {
    if (fits(v.*, pieces)) return false;

    for ([_]f32{ 0.2, 0.4, 0.6, 0.9, 1.2, 1.6, 2, 2.5, 3, 3.5 }) |far| for (0..16) |k| {
        const dir = math.flatDir(@as(f32, @floatFromInt(k)) * std.math.pi / 8.0);
        const to = v.pos.add(dir.scale(far));

        if (hull(pieces, v.*, to, 1) or hull(pieces, v.*, to, -1)) continue;

        const move = dir.scale(@min(far, wriggle_back * dt));

        v.pos.x += move.x;
        v.pos.z += move.z;

        return true;
    };

    return false;
}

fn wriggle(v: *Vehicle, pieces: []const map.Piece, steer: f32, throttle: f32, dt: f32) void {
    if (@abs(throttle) < 0.5 or !v.grounded or @abs(v.speed) > 2.5) {
        v.pinned = 0;

        return;
    }

    if (v.pinned < wriggle_wait) {
        const way: f32 = if (throttle < 0) -1 else 1;

        v.pinned = if (hull(pieces, v.*, v.pos.add(v.forward().scale(0.3 * way)), way)) v.pinned + dt else @max(0, v.pinned - dt);

        return;
    }

    v.pinned += dt;

    if (squeezeOut(v, pieces, dt)) return;

    if (throttle < 0) {
        v.pinned = 0;

        return;
    }

    const turn = openWay(v.*, pieces, steer);

    if (v.pinned > wriggle_most or (turn orelse 1) == 0) {
        v.pinned = 0;

        return;
    }

    v.speed = 0;
    v.side = 0;
    v.yaw_rate = 0;

    if (turn) |a| {
        var spun = v.*;

        spun.yaw += std.math.clamp(a, -wriggle_spin * dt, wriggle_spin * dt);

        if (!hull(pieces, spun, v.pos, 1)) {
            v.yaw = spun.yaw;

            return;
        }
    }

    const back = v.pos.sub(v.forward().scale(wriggle_back * dt));

    if (!hull(pieces, v.*, back, -1)) {
        v.pos.x = back.x;
        v.pos.z = back.z;
    }
}

const glide_blunt: f32 = 0.8;
const glide_drag: f32 = 0.35;
const glide_creep: f32 = 4;
const glide_turn: f32 = 1.8;

fn skirt(v: *Vehicle, pieces: []const map.Piece, part: *Vec3, dir_sign: f32, steer: f32, throttle: f32, dt: f32) bool {
    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
    const pace = vel.flatLength();
    const n = faceOf(pieces, v.*, v.pos, dir_sign);
    const into = @max(0, -vel.dot(n));

    if (pace > glide_creep and into > pace * glide_blunt) return false;

    const flat = Vec3{ .x = part.x, .z = part.z };
    const along = flat.sub(n.scale(@min(0, flat.dot(n))));

    const free = for ([_][2]f32{ .{ 1, 0 }, .{ 1, 0.02 }, .{ 1, 0.05 }, .{ 1, 0.1 }, .{ 0.5, 0.1 }, .{ 0, 0.05 }, .{ 0, 0.1 }, .{ 0, 0.2 }, .{ 0, 0.35 } }) |way| {
        const to = v.pos.add(along.scale(way[0])).add(n.scale(way[1]));

        if (!hull(pieces, v.*, to, dir_sign)) break to;
    } else return false;

    v.pos.x = free.x;
    v.pos.z = free.z;
    part.x = along.x;
    part.z = along.z;

    const fresh = v.scrape <= 0;
    const keep = if (fresh) 1 - wallLoss(into) else 1 - glide_drag * dt;
    const out = vel.add(n.scale(into)).scale(keep);

    turnToward(v, out, if (fresh) 0.5 else 0.12, wall_turn);

    if (pace < glide_creep and @abs(throttle) > 0.2) {
        const f = v.forward().scale(dir_sign);
        const lean = f.x * n.z - f.z * n.x;
        const swing = if (@abs(steer) > 0.2) -steer * dir_sign else -std.math.sign(lean) * @min(1, @abs(lean) * 2);

        if (f.dot(n) < 0.1) v.yaw += swing * glide_turn * dt;
    }

    v.speed = out.dot(v.forward());
    v.side = out.dot(v.right());
    v.scrape = 0.25;

    if (fresh and into > 2.5) {
        const k = @min(1, into / 30);

        v.impact = @max(v.impact, k);
        v.jolt = -k * 0.08;

        if (v.twoWheeled() and into > 13 and !v.rush.immune()) fall(v);
    }

    return true;
}

fn hull(pieces: []const map.Piece, v: Vehicle, at: Vec3, dir_sign: f32) bool {
    const s = v.spec();
    const climb = v.handling().climb;
    const h = @max(1.0, s.height * 0.9);
    const fwd = v.nose();
    const side = v.flank();
    const r = @max(s.width * 0.42, 0.3);
    const half = @max(s.length * 0.5 - r, 0);

    if (blocked(pieces, at, r, climb, h)) return true;

    if (ramps.blocked(v.pos, at, s.width * 0.5)) return true;

    if (insideMassive(at, r) and !insideMassive(v.pos, r)) return true;

    const lead = at.add(fwd.scale(half * dir_sign));

    if (v.racing and (solids.blocked(v.pos, at, r, h) or solids.blocked(v.pos.add(fwd.scale(half * dir_sign)), lead, r, h))) return true;

    if (blocked(pieces, lead, r, climb, h)) return true;

    if (v.whirling() and blocked(pieces, at.sub(fwd.scale(half * dir_sign)), r, climb, h)) return true;

    if (!amphibious.enabled(&v) and (seaward(pieces, v.pos, at) or seaward(pieces, v.pos.add(fwd.scale(half * dir_sign)), lead))) return true;

    if (s.class == .bike) return false;

    const w = side.scale(s.width * 0.28);

    if (blocked(pieces, lead.add(w), r * 0.6, climb, h) or blocked(pieces, lead.sub(w), r * 0.6, climb, h)) return true;

    return false;
}

pub fn mimicMarine(v: *Vehicle, front: f32, rear: f32, dt: f32) void {
    amphibious.mimic(v, front, rear, dt);
}

pub fn step(v: *Vehicle, raw: Input, pieces: []const map.Piece, dt: f32) void {
    const input: Input = if (v.rush.wrecked() or v.rush.stunned()) .{} else raw;

    for (&v.flat) |*t| t.* = @max(0, t.* - dt);

    v.scrape = @max(0, v.scrape - dt);

    if (smashStep(v, pieces, dt)) return;

    if (rightingStep(v, pieces, dt)) return;

    if (fallenStep(v, pieces, dt)) return;

    const s = v.spec();
    const two = s.class == .bike;

    v.remember();

    if (v.racing) {
        rush.control(v, input, dt);

        if (v.rush.wrecked()) v.speed = math.approach(v.speed, 0, 16 * dt);
    } else if (input.battle_nitro) {
        rush.battleControl(v, input, dt);
    } else {
        const was = v.boosting;

        v.boosting = input.boost and v.nitro > 0.02 and v.speed > -0.5;

        if (v.boosting) {
            v.nitro = @max(0, v.nitro - dt / nitro_burn);
            v.nitro_idle = 0;
        } else {
            v.nitro_idle += dt;

            if (v.nitro_idle > nitro_delay) v.nitro = @min(1, v.nitro + dt / nitro_refill);
        }

        if (v.boosting and !was) v.boost_start = 0.35;

        v.boost_start = @max(0, v.boost_start - dt);
    }

    const whirling = v.racing and v.whirling();
    const throttle = std.math.clamp(input.throttle, -1, 1) * (if (whirling) rush.whirlPush(v.*) else 1);
    const h = v.handling();
    const setup = &race_setups[v.kind];
    const brake = if (v.racing) setup.brake else brake_decel;
    const water = v.marine.support;
    const mu = std.math.lerp(surfaceGrip(v.paved), @as(f32, 1), water);
    const soft = 1 - mu;
    const surface = if (h.offroad_top) |k| (if (v.paved) @as(f32, 1) else k) else 1 - soft * 0.5;
    const tiered = v.racing or input.battle_nitro;
    const boost_top: f32 = if (tiered) rush.tune(v.rush.tier).top else 1.35;
    const ease = math.clamp01(v.rush.since / 0.18);
    const swell: f32 = (if (tiered and v.rush.tier == .shock) ease * ease * (3 - 2 * ease) else 1) * driftThrust(v.*);
    const draft: f32 = if (v.racing) v.rush.draft else 0;
    const slope = if (ramps.under(v.pos.x, v.pos.z)) 0 else @sin(v.ground_pitch) * (1 - water);
    const top = (if (v.boosting) h.top * boost_top else h.top) * surface * (1 + rush.draft_top * draft) * (1 + stick.downhill * @max(0, -slope));
    const before = v.speed;
    var long_accel: f32 = 0;

    v.loose = @max(0, v.loose - dt);

    const planted = water > 0.02 or v.rush.planted(v.grounded) or (v.rush.air == .none and v.aloft > 0 and v.aloft < @as(f32, if (v.drift_dir != 0) stick.slide_coast else stick.coast));

    if (planted) {
        if (v.occupied and (throttle != 0 or @abs(v.speed) > stick.hold_speed)) {
            v.speed -= gravity * stick.slope_share * slope * dt;

            if (!two) v.side -= gravity * stick.slope_share * @sin(v.ground_roll) * dt * battle_ground.bankSign() * (1 - water);
        }

        const thrust = driftThrust(v.*);
        const ratio = math.clamp01(v.speed / top);
        const curve = std.math.pow(f32, 1 - ratio, 0.7);

        if (v.boosting and tiered) {
            v.speed += nitroDrive(v.speed, top, rush.tune(v.rush.tier).force * setup.nitro, v.rush.since) * swell * dt;
        } else if (v.boosting) {
            v.speed += (if (openRoads()) nitroDrive(v.speed, top, open_push, 0.35 - v.boost_start) else h.accel * 1.6 * curve) * dt;
        }

        if (throttle > 0) {
            if (draft > 0) v.speed += throttle * rush.draft_drive * draft * math.clamp01((top - v.speed) / 3) * dt;

            if (v.speed < -0.5) {
                v.speed = math.approach(v.speed, 0, brake * throttle * dt);
            } else if (v.racing) {
                v.speed += throttle * thrust * (raceDrive(v.speed, h.top * surface, setup) + racePull(v.*, h.top * surface, setup.drive)) * dt;

                if (rush.regaining(v.rush) and v.speed < v.rush.carry) v.speed = math.approach(v.speed, v.rush.carry, throttle * rush.regain * dt);
            } else {
                v.speed += throttle * h.accel * dt * curve;
            }
        } else if (throttle < 0) {
            if (v.speed > 0.5) {
                v.speed = math.approach(v.speed, 0, brake * -throttle * dt);
            } else {
                v.speed = @max(v.speed + throttle * h.accel * 0.55 * dt, -h.reverse);
            }
        } else {
            v.speed = math.approach(v.speed, 0, (2.2 + soft * 4) * dt);
        }

        if (input.brake and !whirling and !(v.racing and v.drift_dir != 0)) v.speed = math.approach(v.speed, 0, h.handbrake_decel * dt);

        const air: f32 = if (v.racing) 1 - math.clamp01(throttle) else 1;

        v.speed = math.approach(v.speed, 0, (soft * 1.5 + v.speed * v.speed * 0.0004 * air) * dt);

        if (water > 0) {
            const drag = 0.039 * @abs(v.speed) + v.speed * v.speed * 0.00068;
            v.speed = math.approach(v.speed, 0, water * drag * dt);
        }

        if (v.speed > top) {
            const ease_down = if (v.racing and v.paved) overBleed(v.*) else if (v.racing) (v.speed - top) * (1 - @exp(-dt / race_settle)) / dt else h.accel * 0.6;

            v.speed = math.approach(v.speed, top, @max(ease_down, if (v.paved) 0 else h.offroad_drag) * dt);
        }
    } else if (tiered and v.speed > 0) {
        if (v.boosting) v.speed += nitroDrive(v.speed, top, rush.tune(v.rush.tier).force * setup.nitro, v.rush.since) * swell * dt;

        if (v.racing and throttle > 0) v.speed += throttle * raceDrive(v.speed, h.top * surface, setup) * dt;
    }

    const spin_slip = if (two and v.grounded and v.rush.spinning()) @abs(@sin(v.rush.spin * 0.5)) else 0;
    const dip: f32 = if (whirling and v.grounded and v.rush.whirl_road < rush.whirl_dip) v.rush.whirl_pace * rush.whirl_cost / rush.whirl_dip else 0;

    v.speed = math.approach(v.speed, 0, (spin_slip * 6 + dip) * dt);

    const pull = @abs(v.speed - before) / dt;
    const steer_limit = h.steer / (1 + @abs(v.speed) / 16);
    const steer_target = std.math.clamp(input.steer, -1, 1) * @max(steer_limit, h.steer * 0.18);
    const toward_center = @abs(steer_target) < @abs(v.steer);

    const quick = v.racing and !two;
    const wheel_in: f32 = if (quick) 10 else 3.5;
    const wheel_back: f32 = if (quick) 14 else 6;

    v.steer = math.approach(v.steer, steer_target, dt * (if (toward_center) wheel_back else wheel_in));

    const handbrake = input.brake and !whirling and h.drift and @abs(v.speed) > 4;
    const hurt = limp(v.*);
    const lat_max = mu * gravity * h.grip * hurt.grip * (if (v.drift_dir == 0) stick.grip(v.load) else 1) * (if (tiered) rush.tune(v.rush.tier).grip else 1);
    var target_rate: f32 = 0;
    var drift_grip: ?f32 = null;

    if (v.racing) latchDrift(v, input.steer, handbrake, throttle < 0, dt);

    const drifting = v.racing and v.drift_dir != 0;
    const recovering = v.racing and !drifting and v.drift_out > 0;

    v.drift_out = if (drifting) 0 else @max(0, v.drift_out - dt);
    v.drift_time = if (drifting) v.drift_time + dt else 0;

    if (planted) {
        if (v.racing) {
            const turn = raceTurn(v.*, input, lat_max);

            target_rate = turn.rate;
            drift_grip = turn.grip;
        } else {
            target_rate = if (openRoads()) std.math.sign(v.speed) * std.math.clamp(input.steer, -1, 1) * @min(v.yawLimit(), open_turn) else v.speed * @tan(v.steer) / h.wheelbase;

            const cap = lat_max * h.turn_cap / @max(@abs(v.speed), 1);

            target_rate = std.math.clamp(target_rate, -cap, cap);

            if (handbrake) target_rate *= 1.7;

            if (water > 0) {
                const pace = @abs(v.speed);
                const helm = @min(1.4, 36 / @max(1, pace)) * terrain.smooth(0, 5.5, pace);
                const rudder = std.math.clamp(input.steer, -1, 1) * std.math.sign(v.speed) * helm;
                target_rate = std.math.lerp(target_rate, rudder, water);
            }
        }

        target_rate += (hurt.turn + hurt.shimmy) * math.clamp01(@abs(v.speed) / 15) * std.math.sign(v.speed);
    }

    target_rate *= if (whirling) rush.whirl_steer else 1 - 0.7 * spin_slip;

    const yaw_response: f32 = if (!planted) 3 else if (drifting) 8 else if (!handbrake or v.racing) yawResponse(v.*, h, target_rate) else 3;

    v.yaw_rate += (target_rate - v.yaw_rate) * @min(1, dt * std.math.lerp(yaw_response, @as(f32, 5.2), water));

    const fwd0 = v.forward();
    const right0 = v.right();
    const world_vel = fwd0.scale(v.speed).add(right0.scale(v.side));
    const guarded = v.racing and planted and world_vel.flatLength() > racephys.guard_speed;

    if (guarded) v.yaw_rate = std.math.clamp(v.yaw_rate, -racephys.yaw_cap, racephys.yaw_cap);

    v.yaw -= v.yaw_rate * dt + v.yaw_kick * dt;

    if (guarded) v.yaw += racephys.slipGuard(std.math.atan2(world_vel.x, world_vel.z) - v.yaw, dt);
    v.yaw_kick = math.approach(v.yaw_kick, 0, dt * (3 + @abs(v.yaw_kick) * 2));

    const fwd = v.forward();
    const right = v.right();

    v.speed = world_vel.dot(fwd);
    v.side = world_vel.dot(right);

    if (planted) {
        const counter = v.side * v.steer < 0;
        const base_grip = lat_max * h.bike_grip;
        const slide = @abs(v.side);
        const ellipse = @sqrt(@max(racephys.ellipse_floor, 1 - (pull * pull) / (lat_max * lat_max)));
        const shaped = if (v.racing) base_grip * racephys.slipGrip(std.math.atan2(slide, @max(@abs(v.speed), 4))) * ellipse * racephys.regrip(v.loose) else base_grip;
        const lat_grip: f32 = drift_grip orelse if (handbrake and !v.racing) lat_max * 0.22 else if (counter) shaped * 1.3 else shaped;
        const mag = @sqrt(v.speed * v.speed + v.side * v.side);

        const road_side = math.approach(v.side, 0, lat_grip * dt);
        if (water > 0) {
            const drag = if (handbrake) @as(f32, 1.8) else 3.35 + 0.12 * slide;
            v.side = std.math.lerp(road_side, v.side / (1 + dt * drag), water);
        } else v.side = road_side;

        if (drifting or recovering) {
            const angle = std.math.clamp(std.math.atan2(slide, @max(@abs(v.speed), 4)) / 0.5, 0.5, 1.25);
            const keep = @max(0, mag - (racephys.drift_drag + racephys.drift_scrub * driftBite(v.*) * mag * angle) * dt);
            const now = @sqrt(v.speed * v.speed + v.side * v.side);

            if (now > 0.01) {
                v.speed *= keep / now;
                v.side *= keep / now;
            }
        } else if (slide > 1) {
            v.speed = math.approach(v.speed, 0, slide * h.slide_scrub * (if (drifting) @as(f32, 0.4) else 1) * dt);
        }

        const overdrive = math.clamp01((@abs(v.speed * v.yaw_rate) / lat_max - (if (v.racing) @as(f32, 1.0) else 0.95)) / 0.2);

        if (overdrive > 0 and !drifting and !recovering) v.speed = math.approach(v.speed, 0, h.corner_scrub * overdrive * dt);
    }

    if (v.racing) rush.whirl(v, dt);

    const sway = rush.swing(v.*, v.rush.spin).sub(rush.swing(v.*, v.rush.spin_prev));
    const travel = fwd.scale(v.speed * dt).add(right.scale(v.side * dt)).add(sway);
    const dist = @sqrt(travel.x * travel.x + travel.z * travel.z);
    const steps: usize = @intFromFloat(@min(8, @ceil(dist / 0.35) + 1));
    var part = travel.scale(1 / @as(f32, @floatFromInt(steps)));
    const dir_sign: f32 = if (v.speed < -0.2) -1 else 1;
    const entry = fwd.scale(v.speed).add(right.scale(v.side));
    var stopped = false;
    var normal_speed: f32 = 0;

    if (cliff(v.*, travel)) |n| {
        const vel = fwd.scale(v.speed).add(right.scale(v.side));
        const into = -vel.dot(n);

        if (into > 0) {
            if (crashes(v, n, into, .wall)) return;

            thud(v, scrapeWall(v, vel, n, into));
            part = part.sub(n.scale(part.dot(n)));
        }
    }

    for (0..steps) |_| {
        const full = Vec3{ .x = v.pos.x + part.x, .y = v.pos.y, .z = v.pos.z + part.z };

        if (!hull(pieces, v.*, full, dir_sign)) {
            v.pos.x = full.x;
            v.pos.z = full.z;

            const wall = railPush(v);

            if (v.smash.on()) return;

            if (v.racing) thud(v, wall) else normal_speed = @max(normal_speed, wall * 0.6);

            continue;
        }

        if (v.racing and v.rush.guard <= 0) {
            const vel = fwd.scale(v.speed).add(right.scale(v.side));

            if (vel.flatLength() > smash.blunt) {
                const n = faceOf(pieces, v.*, v.pos, dir_sign);

                if (crashes(v, n, -vel.dot(n), .wall)) return;
            }
        }

        if (v.racing and deflect(v, pieces, part, dir_sign)) {
            if (v.smash.on()) return;

            break;
        }

        if (!v.racing and skirt(v, pieces, &part, dir_sign, input.steer, throttle, dt)) continue;

        const only_x = Vec3{ .x = v.pos.x + part.x, .y = v.pos.y, .z = v.pos.z };
        const only_z = Vec3{ .x = v.pos.x, .y = v.pos.y, .z = v.pos.z + part.z };
        const vel = fwd.scale(v.speed).add(right.scale(v.side));

        if (@abs(part.x) > 1e-5 and !hull(pieces, v.*, only_x, dir_sign)) {
            v.pos.x = only_x.x;
            normal_speed = @max(normal_speed, @abs(vel.z));

            if (jams(v, .{ .z = vel.z })) return;

            slideAlong(v, .{ .x = vel.x }, fwd, right, dt);
        } else if (@abs(part.z) > 1e-5 and !hull(pieces, v.*, only_z, dir_sign)) {
            v.pos.z = only_z.z;
            normal_speed = @max(normal_speed, @abs(vel.x));

            if (jams(v, .{ .x = vel.x })) return;

            slideAlong(v, .{ .z = vel.z }, fwd, right, dt);
        } else {
            if (jams(v, vel)) return;

            normal_speed = @max(normal_speed, vel.length());
            stopped = true;
        }

        break;
    }

    if (v.racing and halts(v, entry)) return;

    if (stopped) {
        if (v.racing) thud(v, normal_speed) else hit(v, if (normal_speed > 0) normal_speed * dir_sign else 0, v.side);
        v.speed *= -0.15;
        v.side *= -0.15;
        v.yaw_rate *= 0.3;
    } else if (normal_speed > 3) {
        hit(v, normal_speed * dir_sign * (if (two) @as(f32, 1) else 0.6), v.side);
    }

    if (v.grounded and !stopped) long_accel = (v.speed - before) / dt;

    if (drifting and (stopped or v.scrape > 0.24)) v.drift_hit = true;

    if (v.racing) pry(v, pieces, throttle, dt) else wriggle(v, pieces, input.steer, throttle, dt);

    const lat_accel = v.speed * v.yaw_rate;
    const bound = terrain.play - 2;

    v.pos.x = std.math.clamp(v.pos.x, -bound, bound);
    v.pos.z = std.math.clamp(v.pos.z, -bound, bound);

    const touch = contact(pieces, v.*, v.pos);

    if (touch.lane) |i| v.lane = i;

    const crown = if (v.racing) solids.crown(v.pos, if (v.grounded) 0.4 else 0.8) else null;
    const base = if (v.rush.clearing()) @min(touch.y, terrain.height(v.pos.x, v.pos.z)) else touch.y;
    const under = if (crown) |y| @max(base, y) else base;

    v.paved = touch.paved or v.rush.air != .none;

    const bed = footing(v.*, touch, under);
    const ride = amphibious.update(v, bed, dt);
    const stand = @max(bed, ride.clearance);
    const flew = !v.grounded;

    if (v.grounded) stick.hug(v, stand, touch.pitch, dt);

    v.raised = 0;

    if (!v.grounded and !ride.afloat) {
        const high = v.pos.y;

        v.aloft += dt;

        if (flew) {
            v.droop = 0;
            v.vy -= (if (v.rush.air != .none or (v.racing and v.rush.hopping)) v.rush.weight else gravity) * dt;
            v.pos.y += v.vy * dt;
        }

        if (v.racing and mounts(v, high)) return;

        if (v.pos.y <= stand) {
            if (v.racing and touchdown(v, crown != null and under > base)) return;

            const fell = -v.vy;
            const sink = v.speed * @tan(touch.pitch) + fell;

            v.pos.y = stand;
            v.grounded = true;
            v.vy = 0;

            const firm = sink > stick.soft_sink;

            v.climb = if (firm) stick.slopeRate(v.*, touch.pitch) else -fell;
            v.droop = if (firm) 0 else std.math.clamp(v.rush.squash, 0, stick.travel(v.*));

            if (v.racing and (firm or v.rush.air != .none)) v.loose = racephys.regrip_time;

            if (two and sink > bike_limit and v.rush.air == .none) fall(v);

            if (v.racing and firm and v.rush.air == .none) straighten(v);

            if (!v.racing) v.speed *= 1 - std.math.clamp((sink - hard_landing) * 0.004, 0, 0.03);

            rush.touch(v, sink, touch.pitch, touch.roll);
        }
    }

    if (v.racing and pushOut(v)) return;

    if (ride.afloat) {
        const damp = 1 - @exp(-dt * 8);
        v.ground_pitch += (ride.pitch - v.ground_pitch) * damp;
        v.ground_roll += (ride.roll - v.ground_roll) * damp;
        v.rush.pitch_v = 0;
        v.rush.roll_v = 0;
    } else if (v.grounded) {
        const was = v.ground_pitch;
        const hold: f32 = if (v.racing and ramps.under(v.pos.x, v.pos.z)) 18 else 12;
        const follow: f32 = if (v.racing and !two and !touch.paved) 12 + 90 * @abs(touch.roll - v.ground_roll) else 12;

        if (v.rush.landed > 0) {
            v.rush.pitch_v += ((touch.pitch - v.ground_pitch) * foot_rate - 2 * v.rush.pitch_v) * foot_rate * dt;
            v.rush.roll_v += ((touch.roll - v.ground_roll) * foot_rate - 2 * v.rush.roll_v) * foot_rate * dt;
            v.ground_pitch += v.rush.pitch_v * dt;
            v.ground_roll += v.rush.roll_v * dt;
        } else {
            v.ground_pitch += (touch.pitch - v.ground_pitch) * @min(1, dt * hold);
            v.ground_roll += (touch.roll - v.ground_roll) * @min(1, dt * follow);
            v.rush.pitch_v = (v.ground_pitch - was) / dt;
            v.rush.roll_v = 0;
        }

        if (v.racing and !two and !touch.paved) {
            const low = v.pos.y;

            v.pos.y = @max(low, clearance(v.*, touch));
            v.raised = v.pos.y - low;
        } else if (!v.racing) supportBody(v);
    } else if (v.rush.air != .none) {
        rush.flightPitch(v, dt);
        v.ground_roll += (0 - v.ground_roll) * @min(1, dt * 3);
    } else {
        const glide = std.math.clamp(std.math.atan2(v.vy, @max(@abs(v.speed), 4)) * 0.8, -0.45, 0.45);

        const turn = (glide - v.ground_pitch) * @min(1, dt * 3);

        v.ground_pitch += turn;
        v.ground_roll += (0 - v.ground_roll) * @min(1, dt * 3);
        v.rush.pitch_v = turn / dt;
        v.rush.roll_v = 0;
    }

    const soft_body: f32 = if (v.racing) 0.012 * setup.mass else 0.012;
    const long = longtravel.of(v.kind);
    const lean: [2]f32 = if (long) |l| l.lean else .{ 1, 1 };
    const squat = 1 - math.clamp01(v.rush.landed / rush.land_time);
    const pitch_target = if (v.grounded and !two) std.math.clamp(long_accel * soft_body * lean[0], -0.09 * lean[0], 0.07 * lean[0]) * squat else 0;
    const roll_target = if (v.grounded and !two) std.math.clamp(lat_accel * soft_body * 0.55 * lean[1], -0.08 * lean[1], 0.08 * lean[1]) else 0;
    const k: f32 = if (long) |l| l.body[0] else 90;
    const c: f32 = if (long) |l| l.body[1] else if (v.rush.settle > 0 or v.rush.landed > 0) racephys.rock_damp else 13;

    if (two) bikeSprings(v, long_accel, dt) else {
        v.body_pitch_v += ((pitch_target - v.body_pitch) * k - v.body_pitch_v * c) * dt;
        v.body_pitch += v.body_pitch_v * dt;
    }

    v.body_roll_v += ((roll_target - v.body_roll) * k - v.body_roll_v * c) * dt;
    v.body_roll += v.body_roll_v * dt;
    const most: [2]f32 = if (long) |l| l.limit else .{ 0.15, 0.12 };

    v.body_pitch = std.math.clamp(v.body_pitch, -most[0], most[0]);
    v.body_roll = std.math.clamp(v.body_roll, -most[1], most[1]);

    v.jolt = math.approach(v.jolt, 0, dt * 2.2) * (1 - @min(1, dt * 3));
    v.jolt_roll = math.approach(v.jolt_roll, 0, dt * 2.2) * (1 - @min(1, dt * 3));
    v.impact = @max(0, v.impact - dt * 2.5);

    const wobble = @sin(v.impact * 38) * v.impact * 0.5;

    const rock = if (two) 0 else (v.rush.front - v.rush.rear) / (axles[v.kind][0].z - axles[v.kind][1].z);

    v.pitch = std.math.clamp(v.ground_pitch + v.body_pitch + rock + v.jolt * (1 + wobble), -0.75, 0.75);
    v.roll = v.ground_roll + v.body_roll + v.jolt_roll * (1 - wobble);

    if (two) bikeLean(v, input, lat_accel, long_accel, mu, dt);

    const tilted = @abs(v.pitch) > 0.45 or @abs(v.roll) > @as(f32, if (v.racing) bank_limit + 0.2 else 0.6);
    const slow = @abs(v.speed) < 0.6 and @abs(v.side) < 0.6;

    v.tilt_time = if (tilted and slow and v.grounded) v.tilt_time + dt else 0;

    if (v.tilt_time > 2) reset(v);
    const road_spin = v.speed * (if (two) @as(f32, 1) else @cos(v.rush.spin)) * dt / @max(s.wheel, 0.1);
    v.spin += amphibious.spinStep(v, road_spin, dt);

    if (v.racing) rush.after(v, dt) else rush.springs(v, dt);
}

const Limp = struct { turn: f32 = 0, shimmy: f32 = 0, grip: f32 = 1 };

fn limp(v: Vehicle) Limp {
    var out: Limp = .{};
    const two = v.twoWheeled();

    for (0..v.wheelCount()) |w| {
        const left = v.flat[w];

        if (left <= 0) continue;

        const age = flat_time - left;
        const k = math.clamp01(age / 0.2) * math.clamp01(left / 0.35);
        const front = if (two) w == 0 else w < 2;
        const side: f32 = if (two) 0 else if (w % 2 == 0) -1 else 1;
        const shake: f32 = if (two) (if (front) 0.17 else 0.11) else if (front) 0.07 else 0.05;

        out.turn += side * k * (if (front) @as(f32, 0.17) else 0.1);
        out.shimmy += @sin(age * (if (front) @as(f32, 27) else 17) + @as(f32, @floatFromInt(w))) * k * shake;
        out.grip *= 1 - k * (if (front) @as(f32, 0.14) else 0.26);
    }

    return out;
}

const brake_decel: f32 = 15;
const rear_brake: f32 = 9;

pub const landing_time = rush.land_time;

pub fn mimic(v: *Vehicle, fell: f32, dt: f32) void {
    const span = @min(dt, 1.0 / 30.0);

    v.ground_pitch = v.pitch;
    v.ground_roll = v.roll;

    if (fell > 2 and v.grounded) rush.touch(v, fell, v.pitch, v.roll);

    v.rush.hop = 0;

    if (v.twoWheeled()) bikeSprings(v, 0, span);

    rush.springs(v, span);
    v.rush.squash_prev = v.rush.squash;
}

fn bikeSprings(v: *Vehicle, long_accel: f32, dt: f32) void {
    const ride = rideOf(v.kind);
    const s = &v.rush;
    const axle = axles[v.kind];

    s.squash_prev = s.squash;

    const push = std.math.clamp(long_accel, -35, 20);
    const lean = @abs(v.lean) * 0.25;
    const front_rest = if (!v.grounded) ride.front * 0.4 else if (push < 0) ride.front * (push / 45 - lean) else ride.front * (@min(push / 50, 0.3) - lean);
    const rear_rest = if (!v.grounded) ride.rear * 0.4 else if (push < 0) ride.rear * (@min(-push / 90, 0.35) - lean) else -ride.rear * (push / 32 + lean);

    if (s.landed > 0) {
        rush.sway(&s.front, &s.front_v, &s.struck[0], if (v.grounded or s.hopping) 0 else front_rest, rush.bike_rate, dt);
        rush.sway(&s.rear, &s.rear_v, &s.struck[1], if (v.grounded or s.hopping) 0 else rear_rest, rush.bike_rate, dt);
    } else {
        s.front_v += (ride.front_rate * ride.front_rate * (front_rest - s.front) - 2 * ride.damp * ride.front_rate * s.front_v) * dt;
        s.rear_v += (ride.rear_rate * ride.rear_rate * (rear_rest - s.rear) - 2 * ride.damp * ride.rear_rate * s.rear_v) * dt;
        s.front = std.math.clamp(s.front + s.front_v * dt, -ride.front * bump_stop, ride.front * 0.6);
        s.rear = std.math.clamp(s.rear + s.rear_v * dt, -ride.rear * bump_stop, ride.rear * 0.6);
    }

    if (v.droop > 0) {
        rush.extend(v);
        s.front = std.math.clamp(s.front, -ride.front * bump_stop, ride.front * 0.6);
        s.rear = std.math.clamp(s.rear, -ride.rear * bump_stop, ride.rear * 0.6);
    }

    const share = axle[0].z / (axle[0].z - axle[1].z);

    s.squash = s.rear * share + s.front * (1 - share);
    s.squash_v = s.rear_v * share + s.front_v * (1 - share);
    v.body_pitch = (s.front - s.rear) / (axle[0].z - axle[1].z);
}

fn bikeLean(v: *Vehicle, input: Input, lat_accel: f32, long_accel: f32, mu: f32, dt: f32) void {
    const moving = @abs(v.speed) > 1.5;
    const rest: f32 = if (v.occupied or v.remote) 0 else stand_lean;
    const demand = std.math.atan2(lat_accel, gravity);
    const limit = leanLimit(v.spec(), v.speed);

    if (v.racing and moving) {
        const sliding = v.drift_dir != 0;
        const lean_g = racephys.lean_slow_g + (racephys.lean_fast_g - racephys.lean_slow_g) * math.clamp01((@abs(v.speed) - 12) / 20);
        const want = std.math.atan2(lat_accel, lean_g) + (if (sliding) std.math.sign(lat_accel) * racephys.bike_drift_lean else 0);
        const target = std.math.clamp(want, -limit, limit);
        const w = race_setups[v.kind].response;

        v.lean_v = std.math.clamp(v.lean_v + (w * w * (target - v.lean) - 2 * w * v.lean_v) * dt, -rideOf(v.kind).roll_in, rideOf(v.kind).roll_in);
        v.lean += v.lean_v * dt;

        if (@abs(v.lean) > limit) {
            v.lean = std.math.clamp(v.lean, -limit, limit);
            v.lean_v = 0;
        }
    } else {
        const target = if (moving) std.math.clamp(demand, -limit, limit) else rest;
        const rate: f32 = if (!moving) 3 else if (v.racing) 9 else 6;
        const cap = if (v.racing) rideOf(v.kind).roll_in else roam_lean_rate;
        const change = (target - v.lean) * @min(1, dt * rate);

        v.lean += std.math.clamp(change, -cap * dt, cap * dt);
        v.lean_v = 0;
    }

    const lift_target: f32 = if (v.racing) raceLift(v.*, input, long_accel) else if (v.boosting and v.grounded and v.speed > 2 and v.speed < 22 and input.throttle > 0.5) 0.32 * (1 - v.speed / 22) + 0.06 else 0;

    v.wheelie += (lift_target - v.wheelie) * @min(1, dt * (if (@abs(lift_target) > @abs(v.wheelie)) @as(f32, if (v.racing) 4.5 else 3) else 5));

    if (!v.grounded) v.wheelie *= 1 - @min(1, dt * 2);

    if (v.racing) {
        const slide = std.math.atan2(@abs(v.side), @max(@abs(v.speed), 4));
        const edge = if (mu < 0.9) bike_slide else bike_spin;
        const loose = math.clamp01((slide - edge) / bike_slide);

        v.slip = if (loose > 0 and @abs(v.speed) > 8 and v.grounded) v.slip + dt * (0.3 + loose) else @max(0, v.slip - dt * 2);
    } else {
        const loose = mu < 0.9 and @abs(demand) > 0.68 and @abs(v.speed) > 10;

        v.slip = if (loose) v.slip + dt else @max(0, v.slip - dt * 2);
    }

    if (v.slip > 0.6 or @abs(v.pitch + (if (v.racing) 0 else v.wheelie)) > 0.62) fall(v);
}

fn raceLift(v: Vehicle, input: Input, long_accel: f32) f32 {
    if (!v.grounded or v.rush.spinning() or v.drift_dir != 0 or v.rush.settle > 0.5 or v.rush.hop > 0) return 0;

    const ride = rideOf(v.kind);
    const upright = math.clamp01(1 - @abs(v.lean) / 0.35);
    const flat = math.clamp01(1 - @abs(v.ground_pitch) / 0.14);

    if (input.throttle > 0.5) {
        const pull = math.clamp01((long_accel - 7.5) / 10);
        const pace = math.clamp01((v.speed - 1) / 4) * (1 - math.clamp01((v.speed - 40) / 30));

        return ride.lift * pull * pace * upright * flat;
    }

    if (input.throttle < -0.3) return -ride.tuck * math.clamp01((-long_accel - 14) / 16) * math.clamp01((v.speed - 5) / 8) * upright * flat;

    return 0;
}

const bike_slide: f32 = 0.3;
const bike_spin: f32 = 1.0;

pub var seated = false;

pub fn fall(v: *Vehicle) void {
    if (!v.twoWheeled() or v.down > 0 or v.righting > 0) return;

    if (seated) {
        v.slip = 0;
        v.wheelie = 0;

        return;
    }

    v.down = fall_time;
    v.down_side = if (v.lean > 0.05) 1 else if (v.lean < -0.05) -1 else if (@sin(v.pos.x * 5.3 + v.pos.z * 2.9) > 0) 1 else -1;
    v.thrown = true;
    v.boosting = false;
    v.wheelie = 0;
    v.slip = 0;
}

fn fallenStep(v: *Vehicle, pieces: []const map.Piece, dt: f32) bool {
    if (v.down <= 0) return false;

    v.remember();
    v.down = @max(0, v.down - dt);
    v.lean += (v.down_side * 1.4 - v.lean) * @min(1, dt * 7);
    v.wheelie = 0;
    v.rush.rest();
    v.steer = 0;
    v.yaw_rate *= 1 - @min(1, dt * 3);
    v.speed = math.approach(v.speed, 0, 11 * dt);
    v.side = math.approach(v.side, 0, 11 * dt);

    const travel = v.forward().scale(v.speed * dt).add(v.right().scale(v.side * dt));
    const next = Vec3{ .x = v.pos.x + travel.x, .y = v.pos.y, .z = v.pos.z + travel.z };
    const rail_to = terrain.rail(next.x, next.z);
    const into_rail = !v.over and rail_to < 0.4 and rail_to < terrain.rail(v.pos.x, v.pos.z);

    if (!into_rail and !hull(pieces, v.*, next, if (v.speed < 0) -1 else 1)) {
        v.pos.x = next.x;
        v.pos.z = next.z;

        if (v.over) if (race_route.railBeside(&race_route.track, v.pos)) |rail| {
            _ = pushBehind(v, rail);

            if (v.smash.on()) return true;
        };
    } else if (v.racing and into_rail) {
        const n = railNormal(next.x, next.z);
        const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
        const kept = vel.sub(n.scale(@min(0, vel.dot(n))));

        v.speed = kept.dot(v.forward()) * 0.97;
        v.side = kept.dot(v.right()) * 0.97;
    } else {
        const thrown = v.thrown;

        if (jams(v, v.forward().scale(v.speed).add(v.right().scale(v.side)))) {
            v.thrown = thrown;

            return true;
        }

        v.speed = 0;
        v.side = 0;
    }

    const touch = contact(pieces, v.*, v.pos);

    if (touch.lane) |i| v.lane = i;

    if (v.pos.y > touch.y + 0.05) {
        v.vy -= gravity * dt;
        v.pos.y = @max(touch.y, v.pos.y + v.vy * dt);
    } else {
        v.pos.y = touch.y;
        v.vy = 0;
    }

    v.ground_pitch += (touch.pitch - v.ground_pitch) * @min(1, dt * 8);
    v.pitch = v.ground_pitch;
    v.roll = 0;
    v.grounded = true;

    if (v.down <= 0) reset(v);

    return true;
}

fn slideAlong(v: *Vehicle, kept: Vec3, fwd: Vec3, right: Vec3, dt: f32) void {
    const scrub = 1 - dt * 1.5;
    const mag = @sqrt(kept.x * kept.x + kept.z * kept.z);

    v.speed = kept.dot(fwd) * scrub;
    v.side = kept.dot(right) * scrub;
    v.yaw_rate *= 1 - dt * 6;

    if (mag > 1.5) {
        const dir = if (kept.dot(fwd) >= 0) kept else kept.scale(-1);
        const want = std.math.atan2(dir.x, dir.z);
        const diff = std.math.atan2(@sin(want - v.yaw), @cos(want - v.yaw));

        v.yaw += diff * @min(1, dt * 4);
    }
}

pub fn hit(v: *Vehicle, speed: f32, side: f32) void {
    const force = @abs(speed);

    if (force < 2.5) return;

    const k = @min(1, force / 30);
    const glance = std.math.clamp(side / @max(force, 1) + @sin(v.pos.x * 3.1 + v.pos.z * 1.7) * 0.35, -1, 1);
    const two = v.twoWheeled();

    v.jolt = -std.math.sign(speed) * k * (if (two) @as(f32, 0.3) else 0.16);
    v.jolt_roll = if (two) 0 else glance * k * 0.2;
    v.yaw_kick += glance * k * (if (v.racing) @as(f32, 1.2) else 2.5);
    v.impact = @max(v.impact, k);

    if (two and force > 13 and !v.rush.immune()) {
        v.lean += glance * 0.4;
        fall(v);
    }

    if (force > 16 and v.grounded) v.vy = 0.6 + k * 1.6;
}

pub fn settle(v: *Vehicle, pieces: []const map.Piece) void {
    v.marine = .{};
    v.pos.y = terrain.height(v.pos.x, v.pos.z);

    const touch = contact(pieces, v.*, v.pos);

    if (touch.lane) |i| v.lane = i;

    v.pos.y = touch.y;
    v.ground_pitch = touch.pitch;
    v.ground_roll = touch.roll;
    v.pitch = touch.pitch;
    v.roll = touch.roll;
    v.body_pitch = 0;
    v.body_roll = 0;
    v.body_pitch_v = 0;
    v.body_roll_v = 0;
    v.yaw_rate = 0;
    v.paved = touch.paved;
    v.grounded = true;
    v.vy = 0;
    v.climb = 0;
    v.droop = 0;
    v.raised = 0;
    v.aloft = 0;
    v.load = 1;
    if (!v.racing) supportBody(v);
    v.remember();
    v.lean = if (v.twoWheeled() and !v.occupied) stand_lean else 0;
    v.wheelie = 0;
    v.down = 0;
    v.over = false;
}

pub fn reset(v: *Vehicle) void {
    if (v.righting > 0) return;

    v.righting = 0.6;
    v.speed = 0;
    v.side = 0;
    v.yaw_rate = 0;
    v.vy = 0;
    v.climb = 0;
    v.droop = 0;
    v.raised = 0;
    v.tilt_time = 0;
}

fn rightingStep(v: *Vehicle, pieces: []const map.Piece, dt: f32) bool {
    if (v.righting <= 0) return false;

    v.righting = @max(0, v.righting - dt);

    const k = @min(1, dt * 9);

    v.remember();
    v.speed = 0;
    v.side = 0;
    v.yaw_rate = 0;
    v.ground_pitch += (0 - v.ground_pitch) * k;
    v.ground_roll += (0 - v.ground_roll) * k;
    v.body_pitch = 0;
    v.body_roll = 0;
    v.body_pitch_v = 0;
    v.body_roll_v = 0;
    v.jolt = 0;
    v.jolt_roll = 0;
    v.pitch = v.ground_pitch;
    v.roll = v.ground_roll;
    v.lean += (0 - v.lean) * k;
    v.wheelie = 0;
    v.rush.rest();
    v.down = 0;

    const touch = contact(pieces, v.*, v.pos);

    if (touch.lane) |i| v.lane = i;

    const surface = if (amphibious.enabled(v)) amphibious.levelAt(v.pos.x, v.pos.z) else null;
    const level = if (surface) |y| @max(touch.y, y + amphibious.idle_height) else touch.y;
    v.pos.y += (level + 0.6 * (v.righting / 0.6) - v.pos.y) * k;

    if (v.righting <= 0) {
        v.grounded = false;
        v.vy = 0;
    }

    return true;
}

pub fn spawn(kind: u8, pos: Vec3, yaw: f32) Vehicle {
    return .{ .kind = kind, .pos = pos, .prev = pos, .yaw = yaw, .hp = specs[kind].hp, .home = pos, .home_yaw = yaw };
}

pub fn usableBy(pos: Vec3, v: Vehicle) bool {
    return pos.distance(v.pos) < v.spec().length * 0.5 + 1.8;
}

pub fn inView(pos: Vec3, yaw: f32, v: Vehicle) bool {
    const dx = v.pos.x - pos.x;
    const dz = v.pos.z - pos.z;
    const d = @sqrt(dx * dx + dz * dz);

    if (d < v.spec().width * 0.5 + 0.6) return true;

    const f = math.flatDir(yaw);

    return (dx * f.x + dz * f.z) / d > 0.5;
}

fn slantWall(out: *[80]map.Piece, slope: f32) []const map.Piece {
    for (out, 0..) |*p, i| {
        const z = @as(f32, @floatFromInt(i)) * 0.5 - 4;
        const x = 3 - (z + 4) * slope + 4 * slope;

        p.* = .{ .shape = .{ .box = .{ .min = .{ .x = x, .y = -2, .z = z }, .max = .{ .x = x + 1, .y = 1.4, .z = z + 0.5 } } } };
    }

    return out;
}

fn plainGround() terrain.Map {
    const before = terrain.current;

    terrain.current = .town;
    terrain.bakeHeights(std.testing.allocator);
    terrain.current = .facility;
    terrain.configure();

    return before;
}

test "a shallow touch slides along a wall and keeps its speed" {
    var store: [80]map.Piece = undefined;
    const before = plainGround();

    defer {
        terrain.current = before;
        terrain.configure();
    }

    for ([_]u8{ 0, 7, 13 }) |kind| for ([_]f32{ 0, 0.12, 0.25 }) |slope| {
        const pieces = slantWall(&store, slope);

        grid.reset();
        defer grid.reset();

        var v = spawn(kind, .{}, 0.12);

        seated = true;
        defer seated = false;

        settle(&v, pieces);
        v.speed = 22;

        var slowest: f32 = 99;
        var touched = false;

        for (0..90) |_| {
            step(&v, .{ .throttle = 1 }, pieces, 1.0 / 60.0);
            touched = touched or v.scrape > 0;
            slowest = @min(slowest, v.speed);
        }

        try std.testing.expect(touched);
        try std.testing.expect(slowest > 14);
        try std.testing.expect(v.pos.z > 24);
    };
}

test "steering frees a car that is pressed against a wall" {
    const pieces = [_]map.Piece{.{ .shape = .{ .box = .{ .min = .{ .x = -40, .y = -2, .z = 4 }, .max = .{ .x = 40, .y = 1.4, .z = 5 } } } }};
    const before = plainGround();

    defer {
        terrain.current = before;
        terrain.configure();
    }

    for ([_]u8{ 0, 7, 13 }) |kind| for ([_]f32{ -1, 1 }) |steer| {
        var v = spawn(kind, .{}, 0);

        seated = true;
        defer seated = false;

        settle(&v, &pieces);

        for (0..50) |_| step(&v, .{ .throttle = 1 }, &pieces, 1.0 / 60.0);

        const from = v.pos;

        var most: f32 = 0;

        for (0..120) |_| {
            step(&v, .{ .throttle = 1, .steer = steer }, &pieces, 1.0 / 60.0);
            most = @max(most, v.pos.sub(from).flatLength());
        }

        try std.testing.expect(most > 4);
    };
}

fn slopeGround(comptime shape: fn (f32, f32) f32) terrain.Map {
    const before = plainGround();

    terrain.bakeWith(std.heap.page_allocator, shape);

    return before;
}

fn flatten(before: terrain.Map) void {
    _ = plainGround();
    terrain.current = before;
    terrain.configure();
}

fn hillside(_: f32, z: f32) f32 {
    return 0.2 * z;
}

fn hilltop(_: f32, z: f32) f32 {
    return if (z > 1) -8 else 0.2 * z;
}

test "a car gains speed down a hill, loses it going up and holds still when it stops there" {
    const before = slopeGround(hillside);

    defer flatten(before);

    for ([_]u8{ 0, 7, 11, 16 }) |kind| for ([_]bool{ false, true }) |racing| {
        var ended: [2]f32 = undefined;

        for ([_]f32{ 0, std.math.pi }, &ended) |yaw, *out| {
            var v = spawn(kind, .{ .y = 0 }, yaw);

            v.racing = racing;
            v.occupied = true;
            settle(&v, &.{});
            v.speed = 20;

            for (0..60) |_| step(&v, .{ .throttle = 0.5 }, &.{}, 1.0 / 60.0);

            try std.testing.expect(v.grounded);
            out.* = v.speed;
        }

        try std.testing.expect(ended[1] > ended[0] + 1.5 and ended[1] < ended[0] + 6);

        var still = spawn(kind, .{}, 0);

        still.racing = racing;
        still.occupied = true;
        settle(&still, &.{});

        const at = still.pos;

        for (0..240) |_| step(&still, .{}, &.{}, 1.0 / 60.0);

        try std.testing.expect(still.grounded and still.pos.distance(at) < 0.05);
    };
}

test "a car driven off a hilltop keeps its climb, falls at one steady rate and settles after landing" {
    const before = slopeGround(hilltop);

    defer flatten(before);

    for ([_]u8{ 0, 7, 11, 16 }) |kind| for ([_]bool{ false, true }) |racing| {
        var v = spawn(kind, .{ .z = -35 }, 0);

        v.racing = racing;
        v.occupied = true;
        settle(&v, &.{});
        v.speed = 24;

        const start = v.pos.y;
        var top: f32 = -99;
        var air: f32 = 0;
        var left: f32 = 0;
        var back: f32 = 0;
        var landings: usize = 0;

        for (0..240) |_| {
            const was = v;

            step(&v, .{ .throttle = 0.3 }, &.{}, 1.0 / 60.0);

            if (was.grounded and !v.grounded and left == 0) left = v.speed;

            if (landings == 0 and !was.grounded and !v.grounded) {
                try std.testing.expectApproxEqAbs(was.vy - gravity / 60.0, v.vy, 1e-3);

                air += 1.0 / 60.0;
                top = @max(top, v.pos.y);
            }

            if (!was.grounded and v.grounded) {
                landings += 1;

                if (back == 0) back = v.speed;
            }
        }

        try std.testing.expect(start < -6 and top > -0.2 and top < 2);
        try std.testing.expect(air > 0.9 and air < 1.6);
        try std.testing.expect(back > left * 0.94);
        try std.testing.expect(landings >= 1 and landings <= 3 and v.grounded and v.droop == 0);
    };
}

test "a car leaves a small drop at the speed it falls and is never pulled down to the road" {
    const before = plainGround();

    defer {
        terrain.current = before;
        terrain.configure();
    }

    for ([_]f32{ 0.12, 0.25, 0.5 }) |drop| {
        const pieces = [_]map.Piece{.{ .shape = .{ .box = .{ .min = .{ .x = -20, .y = -2, .z = -60 }, .max = .{ .x = 20, .y = drop, .z = 0 } } } }};

        grid.reset();
        defer grid.reset();

        for ([_]u8{ 0, 11 }) |kind| {
            var v = spawn(kind, .{ .y = drop, .z = -15 }, 0);

            v.occupied = true;
            settle(&v, &pieces);
            v.pos.y = drop;
            v.speed = 25;

            var fell: f32 = 0;

            for (0..90) |_| {
                step(&v, .{ .throttle = 0.5 }, &pieces, 1.0 / 60.0);

                const body = v.pos.y + v.rush.squash;

                if (body < drop - 0.01 and body > drop * 0.4) fell += 1.0 / 60.0;
            }

            try std.testing.expect(fell > 0.6 * @sqrt(1.2 * drop / gravity));
            try std.testing.expect(v.grounded);
        }
    }
}
