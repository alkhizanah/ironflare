const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const air = @import("air.zig");
const fx = @import("guidedfx.zig");
const jetart = @import("jetart.zig");
const worldfx = @import("fx.zig");

const terrain = shared.terrain;
const math = shared.math;
const Vec3 = math.Vec3;
const vec = math.vec;

const tip_trail = 144;
const tip_pairs = 8;
const line_count: u32 = if (assets.mobile) 26 else 46;
const wisp_count: u32 = 0;
const near_room: f32 = 110;
const exposure: f32 = 0.022;

pub const Place = struct { wide: f32 = 900, size: f32 = 20, low: f32 = 55 };

var clock: f32 = 0;
var travelled: [air.crafts.len]f32 = @splat(0);

fn part(seed: u32) f32 {
    var h = seed *% 2654435769;

    h ^= h >> 15;
    h *%= 2246822519;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216;
}

fn around(eye: Vec3, seed: u32, room: f32) Vec3 {
    const x = part(seed) * room - eye.x;
    const y = part(seed +% 101) * room - eye.y;
    const z = part(seed +% 211) * room - eye.z;

    return vec(x - room * @floor(x / room + 0.5), y - room * @floor(y / room + 0.5), z - room * @floor(z / room + 0.5));
}

pub fn passing(eye: Vec3, vel: Vec3, rush: f32, ground: f32, place: Place) void {
    if (vel.length() < 30) return;

    const strength = math.clamp01(rush);

    if (strength > 0.02) lines(eye, vel.scale(exposure * 0.5), strength, ground);

    const reach = place.wide * 0.48;

    for (0..wisp_count) |n| {
        const seed: u32 = @intCast(n * 29 + 977);
        const rel = around(eye, seed, place.wide);
        const at = eye.add(rel);
        const d = rel.length();

        if (at.y < ground + place.low or d > reach) continue;

        const size = place.size * (0.6 + 0.9 * part(seed + 7));
        const alpha = 0.3 * math.clamp01((reach - d) / (reach * 0.35)) * math.clamp01((d - size * 0.7) / (size * 1.4));
        const turn = part(seed + 11) * std.math.tau;

        for (0..3) |k| {
            const shift = @as(f32, @floatFromInt(k)) - 1;

            fx.put(at.add(vec(@cos(turn) * shift * size * 0.95, shift * size * 0.08, @sin(turn) * shift * size * 0.95)), size * (1 - 0.25 * @abs(shift)), .{}, part(seed + 13 + @as(u32, @intCast(k))) * std.math.tau, .{ 1, 1, 1, alpha }, @fromBackingInt(@as(u8, @intCast((n + k) % 4))), 0, 0.45, 0);
        }
    }
}

fn lines(eye: Vec3, half: Vec3, strength: f32, ground: f32) void {
    for (0..line_count) |n| {
        const rel = around(eye, @intCast(n * 17 + 5), near_room);
        const at = eye.add(rel);
        const d = rel.length();

        if (at.y < ground + 1 or d > near_room * 0.5) continue;

        const edge = math.clamp01((near_room * 0.5 - d) / 14) * math.clamp01((d - 5) / 9);

        fx.put(at, @max(0.014, d * 0.0009), half, 0, .{ 1, 1, 1, 0.5 * strength * edge }, .streak, 0, 0, 0);
    }
}

pub fn kickUp(moved: *f32, pos: Vec3, vel: Vec3, side: Vec3, floor: f32, wet: bool, span: f32, reach: f32, dt: f32) void {
    const speed = vel.length();
    const high = pos.y - floor;

    if (high > reach or speed < 60) return;

    const strength = math.clamp01(1.15 - high / reach);
    const stride = span * (if (assets.mobile) @as(f32, 1) else 0.42);
    const size = span / 8;
    const c = worldfx.inAir(worldfx.dustColor());
    const tint: [3]f32 = if (wet) .{ 0.94, 0.97, 1 } else .{ c[0] / 255, c[1] / 255, c[2] / 255 };

    moved.* = @min(moved.* + speed * dt, stride * 3);

    while (moved.* > stride) {
        moved.* -= stride;

        const back = pos.add(vel.scale((span * 0.7 - moved.*) / speed));

        for ([_]f32{ 1, -1 }) |way| {
            const roll: u32 = @intFromFloat(@mod(@abs(back.x * 13.7 + back.z * 7.3) + way * 31 + 50, 100000));
            const r = part(roll);
            const at = vec(back.x, floor + (if (wet) 0.3 else 1.1 + 0.8 * r) * size, back.z).add(side.scale(way * span * (0.22 + 0.3 * r)));
            const rise = if (wet) 7 + 7 * r else 5 + 5 * r;

            fx.puff(.{ .at = at, .vel = side.scale(way * (6 + 8 * r) * size).add(vec(vel.x * 0.72, rise * size, vel.z * 0.72)), .drag = 1.1, .lift = if (wet) -12 * size else 0.6, .life = if (wet) 0.8 + 0.5 * r else 1.3 + 0.8 * r, .from = (if (wet) @as(f32, 1) else 1.5) * size, .to = (if (wet) 3 + 1.8 * r else 5 + 3 * r) * size, .tint = tint, .late = tint, .alpha = strength * (if (wet) @as(f32, 0.5) else 0.55), .shade = 0.5, .cell = @fromBackingInt(@as(u8, @intCast(roll % 4))), .turn = r * std.math.tau });
        }
    }
}

const Floor = struct { level: f32, wet: bool };

fn floorAt(p: Vec3) Floor {
    const land = terrain.height(p.x, p.z);
    const level = if (terrain.sea()) |s| s.level else land - 1;

    return .{ .level = @max(land, level), .wet = level > land };
}

pub fn step(dt: f32) void {
    clock = @mod(clock + dt, 4096);

    for (&air.crafts, 0..) |*a, i| {
        if (!a.alive() or a.grounded or a.pos.distance(air.view_eye) > 700) continue;

        const b = a.basis();
        const floor = floorAt(a.pos);

        kickUp(&travelled[i], a.pos, a.vel, vec(b.x.x, 0, b.x.z), floor.level, floor.wet, a.spec().radius * 1.4, 30, dt);

        const slot = if (air.seat == i) 0 else i + 1;

        if (slot >= tip_pairs or a.strain < 0.6) continue;

        const pose = poseOf(a.*, 1);
        const hard = math.clamp01((a.strain - 0.6) * 3);

        fx.feed(tip_trail + slot * 2, .tip, jetart.tip(pose, 1), .{}, hard);
        fx.feed(tip_trail + slot * 2 + 1, .tip, jetart.tip(pose, -1), .{}, hard);
    }
}

fn poseOf(a: air.Craft, alpha: f32) jetart.Pose {
    const b = a.shown(alpha);

    return .{ .kind = a.kind, .pos = a.prev.lerp(a.pos, alpha).add(b.y.scale(air.middleOf(a.kind))), .basis = b };
}

pub fn draw(eye: Vec3, alpha: f32) void {
    for (air.crafts, 0..) |a, i| {
        if (!a.alive() or (a.grounded and a.throttle < 0.05)) continue;

        const d = a.pos.distance(eye);

        if (d > 2600) continue;

        const mine = air.seat == i;
        const pose = poseOf(a, alpha);

        jetart.engines(pose, a.throttle, if (mine) a.burn else 0.35 * math.clamp01(a.throttle * 4 - 3), clock, d);

        if (mine or (!assets.mobile and d < 500)) jetart.vapour(pose, a.strain * math.clamp01(a.speed / air.topOf(a) * 2 - 0.7) * 0.95, clock, d);
    }

    const a = air.current() orelse return;

    if (!a.grounded) passing(eye, a.vel, (a.speed / air.topOf(a) - 0.45) * 1.1 + 0.3 * a.burn, floorAt(eye).level, .{});
}
