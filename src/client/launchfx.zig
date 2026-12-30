const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const fx = @import("guidedfx.zig");
const trail = @import("smoketrail.zig");
const worldfx = @import("fx.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Kind = trail.Kind;
const vec = math.vec;

const lean = assets.mobile;

const Flash = struct { at: Vec3 = .{}, vel: Vec3 = .{}, strength: f32 = 0, time: f32 = 1, left: f32 = 0 };
const blast_trail = trail.trail_count - trail.capped_count;
const tick = 1.0 / 60.0;

const Torch = struct { kind: Kind = .car, at: Vec3 = .{}, back: Vec3 = .{}, vel: Vec3 = .{}, size: f32 = 0, time: f32 = 1, age: f32 = 1, reach: f32 = 0, wide: f32 = 1 };
const Bit = struct { on: bool = false, at: Vec3 = .{}, vel: Vec3 = .{}, turn: f32 = 0, spin: f32 = 0, axis: Vec3 = .{ .y = 1 }, half: Vec3 = .{}, age: f32 = 0, hot: f32 = 0 };
const Lamp = struct { at: Vec3, strength: f32 };

const Hum = struct { at: Vec3, vel: Vec3, reach: f32, tone: f32, power: f32 };
pub const Heard = struct { at: Vec3, vel: Vec3, level: f32, tone: f32 };

pub var night: f32 = 0;

var seen_from: Vec3 = .{};

var flashes: [12]Flash = @splat(.{});
var torches: [10]Torch = @splat(.{});
var bits: [if (lean) 8 else 20]Bit = @splat(.{});
var next_flash: usize = 0;
var next_torch: usize = 0;
var next_bit: usize = 0;
var clock: f32 = 0;
var dice: u32 = 0x1d872b41;
var plate: ?rl.Mesh = null;
var hums: [64]Hum = undefined;
var hum_count: usize = 0;
var hum_age: u8 = 0;
var lamp: Lamp = .{ .at = .{}, .strength = 0 };

fn luck() f32 {
    dice = dice *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(dice >> 8)) / 16777216;
}

fn swing() f32 {
    return luck() * 2 - 1;
}

fn anyWay() Vec3 {
    const v = vec(swing(), swing(), swing());

    return if (v.length() < 0.05) .{ .y = 1 } else v.normalize();
}

fn some(n: usize) usize {
    return if (lean) (n + 2) / 3 else n;
}

fn cloud(i: usize) fx.Cell {
    return @fromBackingInt(@as(u8, @intCast(i % 4)));
}

pub fn delayOf(kind: Kind) f32 {
    return switch (kind) {
        .car, .bike => 0.09,
        .shell => 0.05,
        .strela => 0.2,
        .sea => 0.34,
        .cell, .air, .jet => 0,
    };
}

pub fn reset() void {
    flashes = @splat(.{});
    torches = @splat(.{});
    bits = @splat(.{});
    lamp.strength = 0;
    hum_count = 0;
}

pub fn unload() void {
    if (plate) |old| rl.UnloadMesh(old);

    plate = null;
}

pub fn flash(at: Vec3, vel: Vec3, strength: f32, time: f32) void {
    flashes[next_flash] = .{ .at = at.sub(vel.scale(tick)), .vel = vel, .strength = strength, .time = time, .left = time };
    next_flash = (next_flash + 1) % flashes.len;
}

fn torch(kind: Kind, at: Vec3, back: Vec3, vel: Vec3, size: f32, time: f32, reach: f32, wide: f32) void {
    trail.cut(blast_trail + next_torch);
    torches[next_torch] = .{ .reach = reach, .wide = wide, .kind = kind, .at = at, .back = back, .vel = vel, .size = size, .time = time, .age = 0 };
    next_torch = (next_torch + 1) % torches.len;
}

pub fn lightNow(eye: Vec3) [4]f32 {
    var out: [4]f32 = .{ lamp.at.x, lamp.at.y, lamp.at.z, lamp.strength };
    var best = if (lamp.strength > 0) lamp.strength / (1 + 0.0008 * lamp.at.sub(eye).dot(lamp.at.sub(eye))) else 0;

    for (flashes) |f| {
        if (f.left <= 0) continue;

        const away = f.at.sub(eye);
        const far = away.dot(away);

        if (far > 160 * 160) continue;

        const k = f.left / f.time;
        const strength = f.strength * k * k;
        const score = strength / (1 + 0.0008 * far);

        if (score <= best) continue;

        best = score;
        out = .{ f.at.x, f.at.y, f.at.z, strength };
    }

    lamp.strength = 0;

    return out;
}

fn floorAt(p: Vec3) f32 {
    const land = shared.terrain.height(p.x, p.z);

    return @max(land, shared.terrain.waterSurface(p.x, p.z) orelse land);
}

fn wet(p: Vec3) bool {
    return (shared.terrain.waterSurface(p.x, p.z) orelse return false) > shared.terrain.height(p.x, p.z);
}

pub fn embers(at: Vec3, way: Vec3, vel: Vec3, n: usize, pace: f32, spread: f32, size: f32) void {
    for (0..some(n * 3 / 2)) |_| {
        const out = way.add(anyWay().scale(spread * 1.35)).scale(pace * (0.2 + luck() * 1.1));
        const long = luck();

        fx.puff(.{ .at = at.sub(vel.scale(tick)).add(out.scale(tick * luck() * 2)), .vel = vel.add(out), .drag = 2.6, .lift = -13, .life = 0.2 + 0.95 * long * long, .from = (0.022 + 0.022 * luck()) * size, .to = 0.012 * size, .tint = .{ 1, 0.62, 0.22 }, .late = .{ 0.95, 0.26, 0.05 }, .shade = 0, .cell = .streak, .axial = 0.011 });
    }
}

fn skirt(at: Vec3, back: Vec3, size: f32) void {
    const down = floorAt(at);
    const high = at.y - down;

    if (high > 5 * size + 1.5 or high < -2) return;

    const near = 1 - math.clamp01(high / (5 * size + 1.5)) * 0.6;
    const water = wet(at);
    const dust = worldfx.dustColor();
    const tint: [3]f32 = if (water) .{ 0.93, 0.96, 0.98 } else .{ dust[0] / 255 * 0.98, dust[1] / 255 * 0.95, dust[2] / 255 * 0.92 };
    const pale: [3]f32 = if (water) .{ 0.86, 0.91, 0.95 } else .{ 0.5 * tint[0] + 0.42, 0.5 * tint[1] + 0.42, 0.5 * tint[2] + 0.42 };
    const flat = vec(back.x, 0, back.z).normalize();
    const spot = vec(at.x + back.x * high * 0.8, down + 0.2, at.z + back.z * high * 0.8);
    const n = some(18);

    for (0..n) |i| {
        const a = (@as(f32, @floatFromInt(i)) + luck() * 0.8) / @as(f32, @floatFromInt(n)) * std.math.tau;
        const out = vec(@cos(a), 0.07 + 0.16 * luck(), @sin(a)).add(flat.scale(0.9));
        const quick = 4 + 9 * luck();

        fx.puff(.{ .at = spot.add(out.scale(1.1 * luck() * size)), .vel = out.scale(quick * size * near * (0.3 + 0.7 * luck())), .drag = 1.9, .lift = 0.22, .life = 2.6 + 2.8 * luck(), .from = 0.35 * size, .to = (2.6 + 2 * luck()) * size, .tint = tint, .late = pale, .shade = 0.6, .alpha = 0.34 * near, .cell = cloud(i), .turn = luck() * 6, .spin = swing() * 0.6, .blow = 0.8, .stay = 0.5 });
    }

    for (0..some(16)) |i| {
        const out = vec(swing(), 0.35 + 0.9 * luck(), swing()).add(flat.scale(1.2)).normalize();
        const dark = 0.45 + 0.3 * luck();

        fx.puff(.{ .at = spot, .vel = out.scale((5 + 11 * luck()) * size * near), .drag = 0.5, .lift = -13, .life = 0.5 + 0.7 * luck(), .from = (0.03 + 0.05 * luck()) * size, .to = 0.03 * size, .tint = if (water) .{ 0.95, 0.98, 1 } else .{ tint[0] * dark, tint[1] * dark, tint[2] * dark }, .late = if (water) .{ 0.9, 0.95, 1 } else .{ tint[0] * dark, tint[1] * dark, tint[2] * dark }, .shade = 0.6, .cell = cloud(i), .turn = luck() * 6 });
    }
}

fn scrap(at: Vec3, way: Vec3, vel: Vec3, n: usize, pace: f32, size: f32, hot: f32) void {
    for (0..some(n)) |_| {
        bits[next_bit] = .{
            .on = true,
            .at = at,
            .vel = vel.add(way.add(anyWay().scale(0.6)).add(.{ .y = 0.25 }).scale(pace * (0.4 + 0.8 * luck()))),
            .spin = 9 + 22 * luck(),
            .turn = luck() * 6,
            .axis = anyWay(),
            .half = vec(0.05 + 0.09 * luck(), 0.007, 0.04 + 0.07 * luck()).scale(size),
            .hot = hot * luck(),
        };
        next_bit = (next_bit + 1) % bits.len;
    }
}

fn gas(at: Vec3, way: Vec3, vel: Vec3, n: usize, pace: f32, spread: f32, size: f32, heat: f32, life: f32) void {
    const count = some(n);

    for (0..count) |i| {
        const k = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(count));
        const out = way.add(anyWay().scale(spread * (0.35 + 0.65 * k))).scale(pace * (0.04 + 0.7 * (1 - k) * (1 - k)));

        fx.puff(.{ .at = at.add(way.scale(size * 0.5 * luck())), .vel = vel.add(out), .drag = 2.7, .lift = 0.35, .life = life * (0.6 + 0.6 * luck()), .from = (0.3 + 0.35 * k) * size, .to = (2.3 + 1.6 * luck()) * size, .tint = .{ 0.95, 0.93, 0.9 }, .late = .{ 0.82, 0.84, 0.88 }, .heat = if (k < 0.5) heat * 0.8 else 0, .glow = 0.07 + 0.09 * luck(), .shade = 0.6, .alpha = 0.34, .cell = cloud(i), .turn = luck() * 6, .spin = swing() * 1.1, .blow = 1, .stay = 0.5 });
    }
}

fn bloom(at: Vec3, along: Vec3, vel: Vec3, n: usize, size: f32) void {
    for (0..some(n)) |i| fx.puff(.{ .at = at.add(along.scale(swing() * size)), .vel = vel.add(anyWay().scale(1.6 * size)).add(along.scale(swing() * 4 * size)), .drag = 1.6, .lift = 0.3, .life = 3 + 2.4 * luck(), .from = 0.5 * size, .to = (2.1 + 1.3 * luck()) * size, .tint = .{ 0.95, 0.93, 0.9 }, .late = .{ 0.82, 0.84, 0.88 }, .shade = 0.6, .alpha = 0.3, .cell = cloud(i), .turn = luck() * 6, .spin = swing() * 0.7, .blow = 1, .stay = 0.5 });
}

fn glare(at: Vec3, vel: Vec3, size: f32, time: f32) void {
    fx.puff(.{ .at = at.sub(vel.scale(tick)), .vel = vel, .life = time, .from = size, .to = size * 1.7, .tint = .{ 1, 0.9, 0.68 }, .late = .{ 1, 0.55, 0.2 }, .shade = 0, .cell = .glow });
}

pub fn fire(kind: Kind, front: Vec3, rear: Vec3, dir: Vec3, vel: Vec3, size: f32, own: bool) void {
    const roof = own and (kind == .car or kind == .bike or kind == .shell);
    const side = dir.cross(math.up).normalize();
    const sign: f32 = if (side.dot(rear.sub(seen_from)) < 0) -1 else 1;
    const back = if (roof) side.scale(sign).sub(dir.scale(0.28)).add(.{ .y = 0.18 }).normalize() else dir.neg();
    const much: f32 = if (roof) 0.34 else if (own) 0.55 else 1;

    switch (kind) {
        .strela => {
            torch(kind, rear, back, vel, 0.85, 0.2, 9, 1.25);
            glare(rear.add(back.scale(0.4)), vel, 2.2, 0.13);
            flash(rear.add(back.scale(0.8)), vel, 5, 0.34);
            gas(rear, back, vel, 18, 30, 0.34, 1.3, 1, 4.4);
            gas(front, dir, vel, 7, 7, 0.8, 0.8, 0.5, 2.4);
            embers(rear, back, vel, 30, 34, 0.42, 1.2);
            bloom(rear.lerp(front, 0.5), dir, vel, 14, 1.7);
            skirt(rear.add(back.scale(1.6)), back, 1.6);
            scrap(front, dir, vel, 5, 15, 1.5, 0.3);
            scrap(rear, back, vel, 5, 17, 1.4, 0.8);
        },
        .shell => {
            torch(kind, rear, back, vel, size * (if (roof) @as(f32, 0.4) else 1.1), 0.13, if (roof) 2.2 else 5, 1.1 * much);
            glare(front, vel, 0.8 * much, 0.08);
            flash(rear, vel, 3.4 * much, 0.24);
            gas(rear, back, vel, if (own) 5 else 10, 24, 0.5, 0.85 * much, 1, 2.8);
            gas(front, dir, vel, 5, 9, 0.7, 0.45 * much, 0.6, 1.3);
            embers(rear, back, vel, 26, 26, 0.6, 0.9);
            bloom(rear.lerp(front, 0.6), dir, vel, if (own) 4 else 9, 0.9 * much);
            skirt(rear.add(back.scale(0.8)), back, 0.8);
        },
        else => {
            torch(kind, rear, back, vel, size * (if (roof) @as(f32, 0.33) else 1.05), if (roof) 0.105 else 0.15, if (roof) 2.2 else 6, 1.25 * much);
            glare(rear.add(back.scale(0.2)), vel, 1.1 * much, 0.1);
            flash(rear.add(back.scale(0.3)), vel, 3.8 * much, 0.28);
            gas(rear, back, vel, if (own) 6 else 12, 26, 0.3, 0.8 * much, 1, 3);
            gas(front, dir, vel, 4, 6, 0.8, 0.4 * much, 0.4, 1.6);
            embers(rear, back, vel, 22, 28, 0.42, 0.9);
            bloom(rear.lerp(front, 0.6), dir, vel, if (own) 4 else 10, 1.05 * much);
            skirt(rear.add(back.scale(0.9)), back, 0.95);
            scrap(front, dir, vel, 3, 11, 0.8, 0.2);
        },
    }
}

pub fn gun(at: Vec3, dir: Vec3) void {
    const side = dir.cross(math.up).normalize();

    torch(.strela, at, dir, .{}, 0.52, 0.09, 5, 0.85);
    glare(at.add(dir.scale(0.6)), .{}, 1.8, 0.09);
    flash(at.add(dir.scale(0.7)), .{}, 5.5, 0.2);
    gas(at, dir, .{}, 12, 24, 0.3, 1.15, 1, 3.2);

    for ([_]f32{ -1, 1 }) |hand| gas(at.sub(dir.scale(0.2)), side.scale(hand).add(dir.scale(-0.15)), .{}, 6, 15, 0.25, 0.7, 0.9, 2.2);

    embers(at, dir, .{}, 26, 38, 0.3, 1.1);
    skirt(at.add(dir.scale(1.2)), dir, 1.4);
}

pub fn kick(kind: Kind, at: Vec3, back: Vec3, vel: Vec3, size: f32, own: bool) void {
    const big: f32 = switch (kind) {
        .strela => 1.5,
        .sea, .air => 1.35,
        .cell => 1.8,
        .jet => 2,
        else => 0.9,
    };
    const s = big * size * (if (own) @as(f32, 0.6) else 1);

    glare(at, vel, 1.5 * s, 0.1);
    flash(at.add(back.scale(0.5)), vel, 2.4 + big, 0.26);
    gas(at, back, vel.scale(0.35), if (own) 7 else 13, 22 * s, 0.3, 1.15 * s, 1, 3.6);
    embers(at, back, vel.scale(0.3), 24, 30 * size, 0.5, @min(1.4, big * size));

    if (at.y - floorAt(at) < 4) skirt(at, back, 0.9 * s);
}

pub fn cell(at: Vec3, vel: Vec3, size: f32, hot: bool) void {
    const up = Vec3{ .y = 1 };

    if (hot) {
        torch(.cell, at, up, vel, size * 0.62, 0.3, 9, 0.9);
        glare(at.add(up.scale(1.2 * size)), vel, 6.4 * size, 0.48);
        flash(at.add(up.scale(1.6 * size)), vel, 8, 0.75);
        gas(at, up, vel, 16, 17 * size, 0.3, 1.5 * size, 0, 3);
        embers(at, up, vel, 44, 22 * size, 0.38, 1.6);
        scrap(at, up, vel, 8, 15, 2.6, 0.7);

        for (0..3) |i| {
            const high: f32 = @floatFromInt(i);

            fx.puff(.{ .at = at.add(up.scale((0.8 + 1.7 * high) * size)), .vel = vel.add(up.scale(2.5 * size)), .drag = 1.5, .life = 0.62 - 0.08 * high, .from = (4.6 - 0.7 * high) * size, .to = (8 - 1.2 * high) * size, .tint = .{ 1, 0.88, 0.58 }, .late = .{ 1, 0.62, 0.26 }, .shade = 0, .alpha = 0.9, .cell = .glow });
        }

        for (0..some(12)) |i| {
            const high = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(some(12)));
            const a = luck() * std.math.tau;
            const wide = (1 - high) * (5 + 9 * luck());

            fx.puff(.{ .at = at.add(up.scale((0.5 + 2.6 * high) * size)), .vel = vel.add(vec(@cos(a) * wide, 2 + 13 * high * luck(), @sin(a) * wide).scale(size)), .drag = 2.4, .life = 1.5 + 1.1 * luck(), .from = 1.7 * size, .to = (6 - 2 * high) * size, .tint = .{ 0.95, 0.94, 0.91 }, .late = .{ 0.84, 0.86, 0.9 }, .lamp = 0.62 + 0.2 * luck(), .shade = 0.62, .alpha = 0.8, .cell = cloud(i), .turn = luck() * 6, .spin = swing(), .blow = 0.4, .stay = 0.5 });
        }

        for (0..some(24)) |i| {
            const a = luck() * std.math.tau;
            const far = luck();
            const out = vec(@cos(a), 0.03 + 0.05 * luck(), @sin(a));

            fx.puff(.{ .at = at.add(out.scale(size * (0.5 + 0.8 * luck()))).add(.{ .y = 0.35 * size }), .vel = vel.add(out.scale(size * (7 + 19 * far))), .drag = 1.35, .lift = if (far > 0.55) -0.75 else 0.12, .life = 4.5 + 4.5 * luck(), .from = 0.8 * size, .to = (6.2 + 4.4 * luck()) * size, .tint = .{ 0.94, 0.93, 0.91 }, .late = .{ 0.82, 0.85, 0.89 }, .lamp = 0.6 - 0.35 * far, .shade = 0.62, .alpha = 0.44, .cell = cloud(i), .turn = luck() * 6, .spin = swing() * 0.4, .blow = 1, .stay = 0.35 });
        }

        return;
    }

    flash(at.add(up.scale(size)), vel, 1.6, 0.2);
    gas(at, up, vel, 20, 19 * size, 0.24, 1.25 * size, 0.12, 3.4);
    scrap(at, up, vel, 6, 12, 2, 0);
    embers(at, up, vel, 8, 15 * size, 0.3, 1);
}

pub fn vent(at: Vec3, vel: Vec3, size: f32, left: f32, hot: bool) void {
    for (0..2) |i| {
        const a = luck() * std.math.tau;
        const out = vec(@cos(a), 0.1 + 0.3 * luck(), @sin(a));
        const heat: f32 = if (hot and i == 0 and luck() < left) 0.5 * left else 0;

        fx.puff(.{ .at = at.add(out.scale(0.7 * size * luck())), .vel = vel.scale(0.8).add(out.scale(size * (4 + 9 * luck() * (0.4 + left)))), .drag = 1.7, .lift = 0.35, .life = 3.4 + 3.4 * luck(), .from = 0.5 * size, .to = (3.2 + 2.6 * luck()) * size, .tint = .{ 0.94, 0.93, 0.91 }, .late = .{ 0.82, 0.84, 0.87 }, .lamp = heat * 0.5, .shade = 0.62, .alpha = 0.42, .cell = cloud(@intFromFloat(luck() * 3.99)), .turn = luck() * 6, .spin = swing() * 0.7, .blow = 1, .stay = 0.5 });
    }

    if (hot and left > 0.35) {
        fx.puff(.{ .at = at, .vel = vel.add(vec(swing() * 2, size * (9 + 9 * luck()), swing() * 2)), .drag = 1.9, .life = 3 + 2.4 * luck(), .from = 0.45 * size, .to = (2.2 + 1.6 * luck()) * size, .tint = .{ 0.95, 0.92, 0.88 }, .late = .{ 0.83, 0.85, 0.88 }, .lamp = 0.4 * left, .shade = 0.62, .alpha = 0.42, .cell = cloud(@intFromFloat(luck() * 3.99)), .turn = luck() * 6, .spin = swing() * 0.7, .blow = 1, .stay = 0.5 });
        flash(at.add(.{ .y = size }), vel, 4 * left, 0.12);
    }
}

pub fn die(at: Vec3, vel: Vec3, size: f32) void {
    embers(at, vel.normalize().neg(), vel.scale(0.75), 9, 12, 0.7, size);

    for (0..some(4)) |i| fx.puff(.{ .at = at, .vel = vel.scale(0.5 - 0.1 * @as(f32, @floatFromInt(i))).add(anyWay().scale(2)), .drag = 2.6, .life = 1.6 + luck(), .from = 0.2 * size, .to = 1.3 * size, .tint = .{ 0.5, 0.48, 0.46 }, .late = .{ 0.7, 0.71, 0.73 }, .heat = 0.5, .glow = 0.12, .alpha = 0.6, .shade = 0.8, .cell = cloud(i), .turn = luck() * 6, .blow = 1, .stay = 0.5 });
}

pub fn hum(kind: Kind, at: Vec3, vel: Vec3, power: f32) void {
    if (hum_age > 0) hum_count = 0;

    hum_age = 0;

    if (hum_count == hums.len) return;

    hums[hum_count] = .{ .at = at, .vel = vel, .power = power, .reach = switch (kind) {
        .car, .bike, .shell => 26,
        .strela, .sea, .air => 42,
        .cell, .jet => 60,
    }, .tone = switch (kind) {
        .bike => 1.22,
        .car => 1.12,
        .shell => 1.3,
        .cell => 0.82,
        .jet => 0.88,
        else => 1,
    } };
    hum_count += 1;
}

pub fn loudest(ear: Vec3) ?Heard {
    if (hum_age > 2) return null;

    var best: ?Heard = null;

    for (hums[0..hum_count]) |h| {
        const d = h.at.distance(ear) / h.reach;

        if (d > 9) continue;

        const level = h.power / (1 + d * d);

        if (best == null or level > best.?.level) best = .{ .at = h.at, .vel = h.vel, .level = level, .tone = h.tone };
    }

    return best;
}

pub fn shed(kind: Kind, at: Vec3, vel: Vec3, size: f32, power: f32, dt: f32) void {
    const d = at.sub(seen_from).length();
    const reach: f32 = if (lean) 180 else 420;

    if (d > reach) return;

    const rate = trail.styleOf(kind).sparks * (0.35 + power) * (1 - 0.7 * d / reach) * (if (lean) @as(f32, 0.5) else 1);
    const back = vel.normalize().neg();
    const pace = vel.length();
    var due = rate * dt;

    while (due > 0) : (due -= 1) {
        if (due < 1 and luck() > due) return;

        const falls = luck() < 0.45;
        const slip = if (falls) 0.12 + 0.2 * luck() else 0.35 + 0.45 * luck();
        const wide = (if (falls) @as(f32, 0.8) else 0.7 + 0.03 * pace) * size;
        const long = luck();

        fx.puff(.{ .at = at.add(back.scale(0.6 * size + (0.7 + luck()) * pace * dt)), .vel = vel.scale(1 - slip).add(anyWay().scale(wide * 2.2)), .drag = 1.1, .lift = if (falls) -24 else -11, .life = if (falls) 0.3 + 0.45 * luck() else 0.14 + 0.5 * long * long, .from = 0.026 * (0.6 + size), .to = 0.01, .tint = .{ 1, 0.64, 0.24 }, .late = .{ 0.95, 0.28, 0.06 }, .shade = 0, .cell = .streak, .axial = 0.004 });
    }
}

pub fn motor(kind: Kind, at: Vec3, back: Vec3, diameter: f32, power: f32, age: f32, seed: f32, eye: Vec3) void {
    const d = at.sub(eye).length();

    if (d > 14000) return;

    const size: f32 = 1;
    const near = if (kind == .car or kind == .bike or kind == .shell) math.clamp01((d - 1.4) / 4.6) else 1;
    const facing = math.clamp01(back.dot(eye.sub(at).scale(1 / @max(d, 0.1))));
    const taper = math.clamp01((facing - 0.7) * 4);
    const rear = taper * taper * (3 - 2 * taper);

    trail.flame(kind, at, back, eye, size, power, age, seed, diameter, rear);

    const style = trail.styleOf(kind).flame;
    const early = 1 - math.clamp01(age / style.boost);
    const beat = 0.9 + 0.1 * @sin(clock * 91 + seed * 4.7);
    const halo = @max((0.5 + 0.7 * early + 0.5 * facing) * size * (1 + night * 0.6), d * 0.0032);

    fx.light(at.add(back.scale(0.12 * size)), @min(halo, std.math.lerp(halo, diameter, rear)) * beat, .{ 1, 0.74, 0.42 }, (0.16 + 0.16 * facing + 0.12 * night) * power * near);
    fx.light(at.add(back.scale(style.cruise * 0.3 * size)), @min(halo * 2.6, std.math.lerp(halo * 2.6, diameter, rear)) * beat, .{ 1, 0.5, 0.2 }, (0.05 + 0.2 * night) * power * near);

    if (d < 160) {
        const strength = (1.3 + 1.5 * early) * power * beat * (0.6 + 0.6 * night);

        if (strength / (1 + 0.0008 * d * d) > lamp.strength / (1 + 0.0008 * lamp.at.sub(eye).dot(lamp.at.sub(eye)))) lamp = .{ .at = at.add(back.scale(0.8 * size)), .strength = strength };
    }

    if (d > 1600) return;

    const down = floorAt(at);
    const high = at.y - down;
    const span = (3 + style.long * 0.5) * size + high * 0.85;

    if (high > 42 or high < 0) return;

    const pool = power * beat * (0.045 + 0.4 * night) / (1 + high * high * 0.006);

    fx.pool(vec(at.x, down + 0.22, at.z), span, .{ 1, 0.56, 0.24 }, pool);
}

pub fn show(eye: Vec3) void {
    trail.night = night;
    seen_from = eye;

    for (torches) |t| {
        if (t.age >= t.time) continue;

        const k = t.age / t.time;

        trail.flame(t.kind, t.at, t.back, eye, t.size * (0.8 + 0.5 * k), 1 - k * k * 0.75, 0.05, k * 3 + t.at.x, 0, 0);
    }

    for (bits) |b| {
        if (b.on and b.hot > 0.25 and b.age < 0.7) fx.light(b.at, 0.16, .{ 1, 0.55, 0.2 }, b.hot * (1 - b.age / 0.7));
    }
}

pub fn step(dt: f32) void {
    clock += dt;
    hum_age +|= 1;

    for (&flashes) |*f| {
        f.left = @max(0, f.left - dt);
        f.at = f.at.add(f.vel.scale(dt));
    }

    for (&torches, 0..) |*t, i| {
        t.age += dt;
        t.at = t.at.add(t.vel.scale(dt));

        if (t.age > 0.42 or t.reach <= 0) continue;

        const far = t.reach * (1 - @exp(-t.age * 9));
        const end = 1 - math.clamp01((t.age - 0.1) / 0.32);

        trail.feed(blast_trail + i, t.kind, t.at.add(t.back.scale(far)), t.back.scale(1), 0.45 + 0.55 * end, t.wide * (1 + 0.6 * t.age / 0.42), 1);
    }

    for (&bits) |*b| {
        if (!b.on) continue;

        b.age += dt;
        b.vel = b.vel.scale(@exp(-0.7 * dt));
        b.vel.y -= 13 * dt;
        b.at = b.at.add(b.vel.scale(dt));
        b.turn += b.spin * dt;

        const down = floorAt(b.at) + 0.02;

        if (b.at.y < down) {
            b.at.y = down;
            b.vel = vec(b.vel.x * 0.45, @abs(b.vel.y) * 0.3, b.vel.z * 0.45);
            b.spin *= 0.4;
        }

        if (b.age > 5) b.on = false;
    }
}

fn box() rl.Mesh {
    var b: mesh.Builder = .{};
    const tone = [3]u8{ 118, 122, 116 };
    const ways = [_][3]Vec3{
        .{ .{ .x = 1 }, .{ .y = 1 }, .{ .z = 1 } },
        .{ .{ .y = 1 }, .{ .z = 1 }, .{ .x = 1 } },
        .{ .{ .z = 1 }, .{ .x = 1 }, .{ .y = 1 } },
    };

    for (ways) |w| for ([_]f32{ -1, 1 }) |hand| {
        const n = w[0].scale(hand);

        b.shadedQuad(.{ n.sub(w[1]).sub(w[2]), n.add(w[1]).sub(w[2]), n.add(w[1]).add(w[2]), n.sub(w[1]).add(w[2]) }, @splat(n), @splat(tone), n);
    };

    return b.finish();
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    for (bits) |b| {
        if (!b.on or b.at.distance(eye) > 90 or !gfx.sphereVisible(b.at, 0.4)) continue;

        if (plate == null) plate = box();

        const small = math.clamp01((5 - b.age) * 2);
        const side = b.axis.cross(if (@abs(b.axis.y) < 0.9) math.up else .{ .x = 1 }).normalize();
        const other = b.axis.cross(side);
        const x = side.scale(@cos(b.turn)).add(other.scale(@sin(b.turn)));
        const basis: mesh.Basis = .{ .x = x.scale(b.half.x), .y = b.axis.scale(b.half.y), .z = x.cross(b.axis).scale(b.half.z) };

        r.setSurface(.{ .roughness = 0.6, .metallic = 0.1 });
        r.draw(plate.?, mesh.transform(b.at, basis, small), false);
    }
}
