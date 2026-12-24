const std = @import("std");
const shared = @import("shared");
const dronemode = @import("dronemode.zig");
const dronematch = @import("dronematch.zig");
const dronereplay = @import("dronereplay.zig");
const dronetitle = @import("dronetitle.zig");
const cfg = @import("dronecfg.zig");

const drone = shared.drone;
const Vec3 = shared.math.Vec3;

pub const Mix = struct {
    pitch: f32 = 1,
    motor: f32 = 0,
    high_pitch: f32 = 1,
    high: f32 = 0,
    other_pitch: f32 = 1,
    other: f32 = 0,
    wind_pitch: f32 = 1,
    wind: f32 = 0,
    birds: f32 = 0,
    field_pitch: f32 = 1,
    field: f32 = 0,
};

const motor_gain: f32 = 0.95;
const high_gain: f32 = 0.6;
const wind_gain: f32 = 1.1;
const bed_gain: f32 = 0.9;
const hear_other: f32 = 45;

var rush: f32 = 0;
var load: f32 = 0;
var clock: f32 = 0;

fn green() bool {
    return switch (shared.terrain.current) {
        .forest, .forest_race, .islands, .japan, .valley, .coast => true,
        else => false,
    };
}

fn bed(out: *Mix) void {
    const high = std.math.clamp(dronemode.altitude() / 45, 0, 1);
    const level = cfg.v.ambient * bed_gain;
    const leafy = green();

    out.birds = if (leafy) level * (1 - 0.6 * high) else 0;
    out.field = level * (if (leafy) 0.25 + 0.45 * high else 0.55 + 0.35 * high);
    out.field_pitch = 0.96 + 0.06 * @sin(clock * 0.13);
}

fn nearest(out: *Mix, ear: Vec3) void {
    var near: f32 = hear_other;
    var who: ?usize = null;

    for (1..dronematch.count) |i| {
        if (!dronematch.alive(i)) continue;

        const d = dronematch.fighters[i].state.pos.sub(ear).length();

        if (d >= near) continue;

        near = d;
        who = i;
    }

    const i = who orelse return;
    const st = dronematch.fighters[i].state;
    const k = 1 - near / hear_other;

    out.other = 0.75 * k * k * cfg.v.motor;
    out.other_pitch = 0.92 + std.math.clamp(st.speed() / drone.top_speed, 0, 1.4) * 0.3;
}

fn staged(dt: f32, h: dronereplay.Heard) Mix {
    var out: Mix = .{};

    rush += (std.math.clamp(h.wind / drone.top_speed, 0, 1.6) - rush) * @min(1, dt * 6);
    bed(&out);
    out.wind = std.math.pow(f32, std.math.clamp((rush - 0.12) / 1.1, 0, 1), 1.4) * wind_gain * cfg.v.wind;
    out.wind_pitch = 0.78 + 0.4 * rush;
    out.pitch = (0.74 + 0.5 * h.power) * h.pitch;
    out.motor = (0.34 + 0.5 * h.power) * motor_gain * cfg.v.motor * h.level;
    out.high_pitch = (0.62 + 0.62 * h.power) * h.pitch;
    out.high = (0.12 + 0.75 * h.power * h.power) * high_gain * cfg.v.motor * h.level;

    return out;
}

pub fn mix(dt: f32) Mix {
    if (!dronemode.active) return .{};

    clock = @mod(clock + dt, 3600);

    if (dronetitle.up) return staged(dt, .{ .power = dronetitle.power(), .wind = 0, .level = 1 / (1 + dronetitle.distance() / 4), .pitch = 1 });
    if (dronereplay.playing) return staged(dt, dronereplay.heard());

    const s = dronemode.state;
    const pace = std.math.clamp(s.speed() / drone.top_speed, 0, 1.6);
    const pull = std.math.clamp(dronemode.power - load, -0.4, 0.4);

    rush += ((if (s.destroyed) 0 else pace) - rush) * @min(1, dt * 4);
    load += (dronemode.power - load) * @min(1, dt * 2.5);

    var out: Mix = .{};

    bed(&out);
    nearest(&out, s.pos);

    out.wind = std.math.pow(f32, std.math.clamp((rush - 0.12) / 1.1, 0, 1), 1.4) * wind_gain * cfg.v.wind;
    out.wind_pitch = 0.78 + 0.4 * rush;

    if (s.destroyed or dronematch.over()) return out;

    const p = dronemode.power;

    out.pitch = 0.74 + 0.5 * p + 0.12 * pull;
    out.motor = (0.34 + 0.5 * p) * motor_gain * cfg.v.motor;
    out.high_pitch = 0.62 + 0.62 * p + 0.16 * pull;
    out.high = (0.12 + 0.75 * p * p + 0.5 * @max(0, pull)) * high_gain * cfg.v.motor;

    return out;
}

fn noise(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed.* >> 9)) / 4194304.0 - 1;
}

pub fn fillLaunch(out: []f32, rate: f32) void {
    var seed: u32 = 0x7654321;
    var low: f32 = 0;
    var p: f32 = 0;
    const n: f32 = @floatFromInt(out.len);

    for (out, 0..) |*s, i| {
        const t = @as(f32, @floatFromInt(i)) / n;
        const env = @min(1, t * 40) * @exp(-t * 3);

        low += (noise(&seed) - low) * 0.12;
        p = @mod(p + (90 + 160 * t) / rate, 1);
        s.* = (low * 1.6 + @sin(std.math.tau * p) * 0.4) * env;
    }
}
