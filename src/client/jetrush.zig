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
const pass_count: u32 = if (assets.mobile) 26 else 46;
const wisp_count: u32 = if (assets.mobile) 8 else 16;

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
    const speed = vel.length();
    const strength = math.clamp01(rush);
    if (speed < 30 or strength <= 0.02) return;

    const clearance = eye.y - ground;
    const mist = terrain.smooth(place.low, place.low + place.size * 4, clearance);
    const mist_slots = mist * @as(f32, @floatFromInt(wisp_count));
    const wisps: u32 = @intFromFloat(mist_slots);
    const flecks: u32 = if (assets.mobile or speed < 60) 0 else @intFromFloat(18 * (1 - terrain.smooth(75, 150, clearance)));
    const count = pass_count - wisps - flecks;

    if (flecks > 0) skimming(eye, vel, clearance, strength, flecks);
    const dir = vel.scale(1 / speed);
    const half = dir.scale(std.math.lerp(1.0, 5.6, math.clamp01(speed / 570)));
    const skim = 1 - terrain.smooth(60, 230, clearance);
    lines(eye, dir, half, strength, skim, ground, count);

    // Positions wrap outside the visible radius. Vary the cell period so
    // the same formation doesn't repeat during a long straight climb.
    for (0..wisps) |n| {
        const seed: u32 = @intCast(n * 29 + 977);
        const room = place.wide * (0.52 + 0.42 * part(seed + 3));
        const rel = around(eye, seed, room);
        const at = eye.add(rel);
        const d = rel.length();

        if (at.y < ground + place.low or d > room * 0.48) continue;

        const size = place.size * (if (assets.mobile) 0.7 + 0.65 * part(seed + 7) else 1.4 + 1.1 * part(seed + 7));
        const clear = math.clamp01((d * 0.96 - rel.dot(dir)) / @max(1, d * 0.12));
        const fade = math.clamp01((room * 0.48 - d) / (room * 0.15)) * math.clamp01((d - size) / (size * 2));
        const fill = math.clamp01((mist_slots - @as(f32, @floatFromInt(n))) / 2);
        const alpha = (if (assets.mobile) @as(f32, 0.26) else 0.15) * strength * mist * clear * fade * fill;
        const turn = part(seed + 11) * std.math.tau;

        fx.put(at, size, .{}, turn, .{ 1, 1, 1, alpha }, @fromBackingInt(@as(u8, @intCast(n % 4))), 0, 0.35, 0);
    }
}

fn lines(eye: Vec3, dir: Vec3, half: Vec3, strength: f32, skim: f32, ground: f32, count: u32) void {
    for (0..count) |n| {
        const seed: u32 = @intCast(n * 17 + 5);
        const room = 72 + 52 * part(seed + 311);
        const rel = around(eye, seed, room);
        const at = eye.add(rel);
        const d = rel.length();

        if (at.y < ground + 1 or d >= room * 0.5 or d < 5) continue;

        const edge = math.clamp01((room * 0.5 - d) / 14) * math.clamp01((d - 5) / 9);
        const away = 1 - terrain.smooth(0.75, 0.965, rel.dot(dir) / d);
        const low = 1 - terrain.smooth(5, 32, rel.y);
        const fade = edge * away * std.math.lerp(1, 0.4 + 0.6 * low, skim);

        fx.put(at, @max(0.022, d * 0.0026), half.scale(0.67 + 0.5 * part(seed + 13)), 0, .{ 1, 1, 1, 0.74 * strength * fade }, .streak, 0, 0, 0);
    }
}

fn skimming(eye: Vec3, vel: Vec3, high: f32, strength: f32, fleck_count: u32) void {
    const speed = vel.length();
    const near = 1 - terrain.smooth(35, 150, high);

    if (speed < 60 or near * strength <= 0.02) return;

    const dir = vec(vel.x, 0, vel.z).normalize();
    const mid = eye.add(dir.scale(75));
    const room: f32 = 230;
    const c = worldfx.inAir(worldfx.dustColor());
    const long = std.math.clamp(speed * 0.018, 1.5, 9);

    for (0..fleck_count) |n| {
        const seed: u32 = @intCast(n * 23 + 4001);
        const rel = around(vec(mid.x, 0, mid.z), seed, room);
        const x = mid.x + rel.x;
        const z = mid.z + rel.z;
        const surface = floorAt(vec(x, 0, z));
        const wet = surface.wet;
        const at = vec(x, surface.level + 0.6 + 3.5 * part(seed + 9), z);
        const edge = math.clamp01((room * 0.5 - @max(@abs(rel.x), @abs(rel.z))) / 24);
        const tint: [3]f32 = if (wet) .{ 0.95, 0.98, 1 } else .{ c[0] / 255, c[1] / 255, c[2] / 255 };

        fx.put(at, 0.07 + 0.0019 * at.sub(eye).length(), dir.scale(long * (0.6 + 0.8 * part(seed + 5))), 0, .{ tint[0], tint[1], tint[2], 0.72 * near * strength * edge }, .streak, 0, 0, 0);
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

            fx.puff(.{ .at = at, .vel = side.scale(way * (6 + 8 * r) * size).add(vec(vel.x * 0.72, rise * size, vel.z * 0.72)), .drag = 1.1, .lift = if (wet) -12 * size else 0.6, .life = if (wet) 0.8 + 0.5 * r else 1.3 + 0.8 * r, .from = (if (wet) @as(f32, 1.5) else 1.8) * size, .to = (if (wet) 6 + 3 * r else 7 + 4 * r) * size, .tint = tint, .late = tint, .alpha = strength * (if (wet) @as(f32, 0.56) else 0.34), .shade = if (wet) 0 else 0.5, .cell = if (wet) .splash else @fromBackingInt(@as(u8, @intCast(roll % 4))), .turn = if (wet) 1.4 * (r - 0.5) else r * std.math.tau });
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

    if (a.grounded) return;

    const floor = floorAt(eye).level;
    const quick = a.speed / air.topOf(a);

    passing(eye, a.vel, (quick - 0.3) * 1.2 + 0.35 * a.burn, floor, .{});
}
