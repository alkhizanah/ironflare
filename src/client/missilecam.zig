const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ui = @import("ui.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const jetarms = @import("jetarms.zig");
const fx = @import("guidedfx.zig");
const touch = @import("touch.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub const Button = enum { fire, aim };

const Phase = enum { off, held, ride, after };

const hold_time: f32 = 0.22;
const blend_time: f32 = 0.45;
const after_time: f32 = 1.7;
const behind: f32 = 7.5;
const above: f32 = 2.3;
const sway: f32 = 7;
const back_far: f32 = 34;
const level_pitch: f32 = 0.09;

var phase: Phase = .off;
var button: Button = .fire;
var shot: usize = 0;
var clock: f32 = 0;
var blend: f32 = 0;
var dir: Vec3 = .{ .z = 1 };
var spot: Vec3 = .{};
var eye: Vec3 = .{};
var look_yaw: f32 = 0;
var look_pitch: f32 = 0;

pub fn reset() void {
    stop();
    fx.own_trail = std.math.maxInt(usize);
}

fn stop() void {
    phase = .off;
    blend = 0;
}

pub fn start(g: *const Game, index: usize, b: Button) void {
    stop();
    phase = .held;
    button = b;
    shot = index;
    clock = 0;
    look_yaw = g.yaw;
    look_pitch = g.pitch;
    fx.own_trail = index;
}

pub fn riding() bool {
    return phase == .ride or phase == .after;
}

pub fn ridden() ?usize {
    return if (phase == .ride) shot else null;
}

fn down(c: Controls) bool {
    return if (button == .aim) c.aim else c.fire_down;
}

pub fn step(g: *Game, c: Controls, dt: f32) void {
    if (phase == .off) return;

    if (!down(c) or g.dead > 0 or !(arms.riding() or air.flying())) return stop();

    const m = arms.shots[shot].m;

    clock += dt;

    if (phase == .after) {
        if (clock > after_time) return stop();
    } else if (!m.active) {
        if (phase == .held or m.lived >= m.made().fuel + 1) return stop();

        phase = .after;
        clock = 0;
        spot = m.pos;
    }

    if (phase == .held and clock > hold_time) {
        phase = .ride;
        clock = 0;
        dir = m.vel.normalize();
        look_yaw = g.yaw;
        look_pitch = g.pitch;
    }

    if (phase == .held) return;

    if (air.flying() and air.crafts[air.seat.?].pos.y < 260) look_pitch = math.approach(look_pitch, @max(look_pitch, level_pitch), dt * 0.5);

    g.yaw = look_yaw;
    g.pitch = look_pitch;
}

fn floorAt(p: Vec3) f32 {
    return @max(terrain.height(p.x, p.z), terrain.waterSurface(p.x, p.z) orelse -1e9);
}

pub fn take(raw: View, dt: f32) View {
    if (!riding()) return raw;

    const m = arms.shots[shot].m;

    blend = @min(1, blend + dt / blend_time);

    if (phase == .ride) {
        dir = dir.lerp(m.vel.normalize(), 1 - @exp(-dt * sway)).normalize();
        eye = m.pos.sub(dir.scale(behind)).add(.{ .y = above });
    } else {
        const flat = Vec3{ .x = dir.x, .z = dir.z };
        const back = if (flat.length() > 0.1) flat.normalize() else dir;

        eye = eye.lerp(spot.sub(back.scale(back_far)).add(.{ .y = 11 }), 1 - @exp(-dt * 2.6));
    }

    eye.y = @max(eye.y, floorAt(eye) + 1.2);

    const k = blend * blend * (3 - 2 * blend);
    const aim = if (phase == .ride) m.pos.add(dir.scale(60)).sub(eye).normalize() else spot.add(.{ .y = 3 }).sub(eye).normalize();
    const mixed = raw.forward.lerp(aim, k);
    const forward = if (mixed.length() > 0.2) mixed.normalize() else aim;
    const right = forward.cross(math.up).normalize();

    if (phase == .after) dir = dir.lerp(aim, 1 - @exp(-dt * 5)).normalize();

    return .{ .eye = raw.eye.lerp(eye, k), .forward = forward, .right = right, .up = right.cross(forward), .muzzle = raw.muzzle };
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    if (!riding()) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    var buf: [32]u8 = undefined;

    if (phase == .ride) {
        const m = arms.shots[shot].m;

        if (arms.targetPos(g, m.target)) |p| {
            const from = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };

            if (p.sub(from).dot(dir) > 0) {
                const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);

                jetarms.corners(at, 26 * u, 2.5 * u, ui.red);

                const far = std.fmt.bufPrintSentinel(&buf, "{d} m", .{@as(u32, @intFromFloat(p.distance(m.pos)))}, 0) catch return;

                ui.text(font, far, at.x - ui.width(font, far, 16 * u) / 2, at.y + 32 * u, 16 * u, ui.red);
            }
        }
    }

    const line: [:0]const u8 = "Let go to return";
    const s = 20 * u;
    const wide = ui.width(font, line, s);
    const top = if (touch.shown) h * 0.16 else h - 84 * u;

    ui.card((w - wide) / 2 - 14 * u, top - 9 * u, wide + 28 * u, 38 * u, 1);
    ui.text(font, line, (w - wide) / 2, top, s, ui.white);
}
