const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const vehicleart = @import("vehicleart.zig");
const fx = @import("speedfx.zig");
const gfx = @import("gfx.zig");
const rlgl = @import("rlgl");

const vehicle = shared.vehicle;
const Vec3 = shared.math.Vec3;

const accel_full: f32 = 8;
const accel_smooth: f32 = 0.12;
const lag_time: f32 = 0.2;
const launch_arm: f32 = 3.5;

pub const Puff = struct { pos: Vec3 = .{}, along: Vec3 = .{ .z = 1 }, gap: f32 = 0, age: f32 = 9, size: f32 = 1 };

pub var puffs: [fx.puff_cap]Puff = @splat(.{});
var puff_next: usize = 0;
var puff_clock: f32 = 0;
var kick: f32 = 0;
var armed = true;

var last_speed: f32 = 0;
var accel: f32 = 0;
var lag: f32 = 0;
var fov_now: f32 = 0;
var pace: f32 = 0;
var slow_speed: f32 = 0;
var travel: f32 = 0;
var show: f32 = 0;
var clock: f32 = 0;
var ready = false;

const road_repeat = 12.5;

pub fn reset() void {
    ready = false;
    accel = 0;
    lag = 0;
    fov_now = 0;
    pace = 0;
    slow_speed = 0;
    travel = 0;
    show = 0;
    kick = 0;
    armed = true;
    puffs = @splat(.{});
    gfx.road_run = .{ 0, 0 };
}

pub fn tick(v: vehicle.Vehicle, dt: f32) void {
    if (!ready) {
        last_speed = v.speed;
        // A restart or a car change is not a stretch of road traversed.
        gfx.road_anchor = .{ v.pos.x, v.pos.z, 0, 0 };
        ready = true;
    }

    const raw = if (v.grounded and v.scrape <= 0 and v.impact < 0.3) (v.speed - last_speed) / dt else 0;

    last_speed = v.speed;
    accel += (raw - accel) * (1 - @exp(-dt / accel_smooth));

    const want = std.math.clamp(accel / accel_full, -1, 1);

    lag += (want - lag) * (1 - @exp(-dt / lag_time));

    if (@abs(v.speed) < 3 or accel < -4) armed = true;

    if (armed and accel > launch_arm and v.speed < fx.launch_below and v.grounded) {
        kick = 1;
        armed = false;
    }

    kick *= @exp(-dt / fx.kick_fall);
    // Match the speedometer and road motion through a drift. Keep the
    // signed longitudinal acceleration above for launch and braking cues.
    const ground_speed = if (v.racing) @sqrt(v.speed * v.speed + v.side * v.side) else @abs(v.speed);
    slow_speed += (ground_speed - slow_speed) * (1 - @exp(-dt / fx.pace_settle));
    const inv_top = 1 / @max(v.topSpeed(), 1);
    const speed = slow_speed * inv_top;

    const open = !v.racing and vehicle.openRoads();
    const rush = std.math.pow(f32, std.math.clamp((slow_speed - fx.open_from) / (fx.open_full - fx.open_from), 0, 1), fx.open_curve);

    travel = if (open) rush * fx.open_fov / fx.fov_speed else fx.smoothstep(0.04, 1, speed);

    // Use ordinary top speed for the lens. Reserve the last few degrees
    // for nitro and keep the short acceleration response separate.
    const transient = fx.fov_surge * @max(lag, 0) - fx.fov_dive * @max(-lag, 0) + fx.fov_kick * kick;
    const fov_want = std.math.clamp((if (open) fx.open_fov * rush else fx.fov_speed * speed) + transient, 0, if (open) fx.open_fov_cap else fx.fov_cap);
    fov_now += (fov_want - fov_now) * (1 - @exp(-dt / (if (fov_want > fov_now) fx.fov_in else fx.fov_out)));

    if (v.racing) smoke(v, dt);

    pace = if (open) rush else std.math.clamp(speed / vehicle.racephys.nitro_top[3], 0, 1.2);
    show = if (open) fx.smoothstep(fx.open_lines_from, fx.open_lines_full, ground_speed) else fx.smoothstep(fx.lines_from, fx.lines_full, ground_speed * inv_top * fx.lines_full);
    clock += dt * (1.2 + 3.6 * pace);

    const moved = v.forward().scale(v.speed / 60).add(v.right().scale(if (v.racing) v.side / 60 else 0));

    gfx.road_run = .{ moved.x, moved.z };
    roll(v);
    // Effects Off still advanced the camera and sampled four swept positions
    // for each of the ground's colour and normal layers. Preserve the actual
    // vehicle motion and road anchor, but use the normal anisotropic sample.
    if (!@import("assets.zig").mobile and !v.racing and @import("settings.zig").effects == 0 and shared.maps.battle.current() != null) {
        gfx.road_run = .{ 0, 0 };
    }
}

fn roll(v: vehicle.Vehicle) void {
    const run = @sqrt(gfx.road_run[0] * gfx.road_run[0] + gfx.road_run[1] * gfx.road_run[1]);
    const from = gfx.road_anchor;

    gfx.road_anchor[0] = v.pos.x;
    gfx.road_anchor[1] = v.pos.z;

    if (run < 0.02) return;

    const x = (v.pos.x - from[0]) / run;
    const z = (v.pos.z - from[1]) / run;

    gfx.road_anchor[2] = @mod(from[2] + gfx.road_run[0] * x + gfx.road_run[1] * z, road_repeat);
    gfx.road_anchor[3] = @mod(from[3] + gfx.road_run[0] * z - gfx.road_run[1] * x, road_repeat);
}

pub fn raceFlow() f32 {
    return fx.smoothstep(20, 72, slow_speed);
}

pub fn raceBlur() f32 {
    return 0.86 * fx.smoothstep(23, 63, slow_speed) + 0.24 * fx.smoothstep(62, 88, slow_speed);
}

pub fn blur() f32 {
    return std.math.clamp((pace - 0.42) / 0.5, 0, 1);
}

pub fn fov() f32 {
    return fov_now;
}

pub fn cruise() f32 {
    return travel;
}

// Let the car pull away briefly under throttle and catch it under braking.
pub fn pullback() f32 {
    return lag * 0.16 + kick * 0.1;
}

pub fn lines(v: vehicle.Vehicle) void {
    if (show <= 0.01 or v.rush.wrecked()) return;

    const view = theme.view();
    const cx = view.w * 0.5;
    const cy = view.h * 0.5;
    const surge = @max(lag, 0) + kick * 0.5;
    const boost: f32 = if (v.rush.tier != .off or (!v.racing and v.boosting)) 1 else 0;
    const p = @min(pace, 1);
    const want = fx.lines_min + (fx.lines_max - fx.lines_min) * p + fx.lines_nitro * boost;
    const count: usize = @min(fx.lines_cap, @as(usize, @intFromFloat(want * show)));
    const strength = @min(fx.lines_alpha, show * (fx.lines_alpha * 0.55 + fx.lines_alpha * 0.3 * p + fx.lines_alpha * 0.4 * boost + 0.1 * surge));

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlSetTexture(0);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (0..count) |i| {
        const fi: f32 = @floatFromInt(i);
        const r0 = noise(fi * 91.7 + 3.1);
        const r1 = noise(fi * 37.3 + 1.7);
        const side: f32 = if (r0 < 0.5) -1 else 1;
        const uy = fx.lines_top + (fx.lines_bottom - fx.lines_top) * r1;
        const phase = @mod(clock * (0.5 + r0 * 0.5) + r1 * 5, 1);
        const reach = (fx.lines_reach + fx.lines_reach_speed * p + fx.lines_reach_surge * surge) * (0.7 + r1 * 0.6);
        const from = fx.lines_inner + phase * (1.04 - fx.lines_inner);
        const to = from + reach;
        const mid = from + reach * 0.5;
        const wide = view.h / 720 * fx.lines_width * (0.7 + r0 * 0.6);
        const a = std.math.clamp(@sin(phase * std.math.pi), 0, 1) * strength;
        const tail: rl.Vector2 = .{ .x = cx + side * from * cx, .y = cy + uy * from * cy };
        const centre: rl.Vector2 = .{ .x = cx + side * mid * cx, .y = cy + uy * mid * cy };
        const head: rl.Vector2 = .{ .x = cx + side * to * cx, .y = cy + uy * to * cy };
        const dx = head.x - tail.x;
        const dy = head.y - tail.y;
        const len = @max(1, @sqrt(dx * dx + dy * dy));
        const nx = -dy / len * wide;
        const ny = dx / len * wide;
        const alpha: u8 = @intFromFloat(std.math.clamp(a, 0, 1) * 255);

        rlgl.rlColor4ub(255, 251, 244, 0);
        rlgl.rlVertex2f(tail.x, tail.y);
        rlgl.rlVertex2f(tail.x, tail.y);
        rlgl.rlColor4ub(255, 251, 244, alpha);
        rlgl.rlVertex2f(centre.x + nx, centre.y + ny);
        rlgl.rlVertex2f(centre.x - nx, centre.y - ny);

        rlgl.rlVertex2f(centre.x - nx, centre.y - ny);
        rlgl.rlVertex2f(centre.x + nx, centre.y + ny);
        rlgl.rlColor4ub(255, 251, 244, 0);
        rlgl.rlVertex2f(head.x, head.y);
        rlgl.rlVertex2f(head.x, head.y);
    }

    rlgl.rlEnd();
    rl.EndBlendMode();
    rlgl.rlEnableBackfaceCulling();
}

fn noise(x: f32) f32 {
    const s = @sin(x) * 43758.5453;

    return s - @floor(s);
}

fn smoke(v: vehicle.Vehicle, dt: f32) void {
    for (&puffs) |*p| p.age += dt;

    if (kick < 0.25 or v.speed > fx.launch_below or !v.grounded or v.rush.wrecked()) {
        puff_clock = 0;

        return;
    }

    puff_clock += dt;

    if (puff_clock < fx.puff_every) return;

    puff_clock = 0;

    const s = v.spec();
    const basis = vehicleart.bodyBasis(v);
    const rear = basis.z.neg();

    for ([_]f32{ -1, 1 }) |side| {
        const at = v.pos.add(basis.x.scale(side * s.width * 0.42)).add(rear.scale(s.length * 0.36)).add(.{ .y = 0.18 });

        puffs[puff_next] = .{ .pos = at, .along = basis.z, .gap = @abs(v.speed) * (fx.puff_every + dt), .age = 0, .size = (0.7 + kick * 0.6) * fx.puff_size };
        puff_next = (puff_next + 1) % fx.puff_cap;
    }
}

pub fn puffShape(p: Puff) ?struct { at: Vec3, length: f32, width: f32, alpha: f32 } {
    if (p.age >= fx.puff_life) return null;

    const u = p.age / fx.puff_life;

    const size = p.size * (0.5 + u * 1.6);

    const length = @max(size * 1.25, p.gap * 1.7);
    const width = @min(size * 0.72, @max(size * size / length, size * 0.48));

    return .{ .at = p.pos.add(.{ .y = u * 0.3 + width * 0.5 }), .length = length, .width = width, .alpha = (1 - u) * (1 - u) * fx.puff_alpha };
}
