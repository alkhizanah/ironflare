const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const foam = @import("shipfoam.zig");
const ui = @import("ui.zig");
const worldfx = @import("fx.zig");

const math = shared.math;
const Vec3 = math.Vec3;

const Fleck = struct { at: Vec3 = .{}, way: Vec3 = .{}, long: f32 = 0, half: f32 = 0, along: f32 = 0, age: f32 = 99, alpha: f32 = 0 };
const Drop = struct { x: f32 = 0, y: f32 = 0, size: f32 = 0, age: f32 = 99, life: f32 = 1, slide: f32 = 0 };

const fleck_life: f32 = 6;
const drop_side = 64;

var flecks: [128]Fleck = @splat(.{});
var next_fleck: usize = 0;
var owed: f32 = 0;
var drops: [18]Drop = @splat(.{});
var next_drop: usize = 0;
var wetness: f32 = 0;
var seed: std.Random.DefaultPrng = .init(0x5ea);
var glass: ?rl.Texture2D = null;

fn luck() f32 {
    return seed.random().float(f32);
}

pub fn clear() void {
    flecks = @splat(.{});
    drops = @splat(.{});
    owed = 0;
    wetness = 0;
}

pub fn unload() void {
    if (glass) |t| rl.UnloadTexture(t);

    glass = null;
}

pub fn step(at: Vec3, vel: Vec3, reach: f32, quick: f32, soak: f32, dt: f32) void {
    for (&flecks) |*f| f.age += dt;
    for (&drops) |*d| {
        d.age += dt;
        d.y += d.slide * dt;
    }

    const speed = vel.flatLength();
    const way = if (speed > 1) vel.scale(1 / speed) else return;
    const side = way.cross(math.up);
    const count: f32 = if (assets.mobile) 34 else 100;

    if (quick > 0.12) owed += speed * dt / (reach * 3.2) * count;

    while (owed > 1) : (owed -= 1) {
        const out = (luck() * 2 - 1);
        const size = 0.55 + 0.9 * luck();

        flecks[next_fleck] = .{
            .at = at.add(way.scale(reach * (1.5 + 0.5 * luck()))).add(side.scale(std.math.sign(out) * reach * (0.1 + 1.15 * out * out))),
            .way = way,
            .long = reach * 0.1 * size * (1 + quick),
            .half = (0.12 + reach * 0.011 * size),
            .along = luck() * 8,
            .age = 0,
            .alpha = (0.45 + 0.5 * luck()),
        };
        next_fleck = (next_fleck + 1) % flecks.len;
    }

    wetness = @max(0, wetness + (soak - wetness) * @min(1, dt * 3));

    if (luck() > dt * 9 * wetness) return;

    const x = luck();
    const y = luck();

    if (std.math.hypot(x - 0.5, y - 0.48) < 0.27) return;

    drops[next_drop] = .{ .x = x, .y = y, .size = (4 + 14 * luck() * luck()), .age = 0, .life = 0.7 + 0.9 * luck(), .slide = 0.01 + 0.05 * luck() };
    next_drop = (next_drop + 1) % drops.len;
}

pub fn surface(eye: Vec3, level: f32, quick: f32, reach: f32) void {
    const seen = math.clamp01((quick - 0.12) * 1.7);

    if (seen <= 0) return;

    for (flecks) |f| {
        if (f.age >= fleck_life) continue;

        const d = f.at.sub(eye).flatLength();
        const alpha = f.alpha * seen * math.clamp01(f.age * 3) * math.clamp01((fleck_life - f.age) * 0.8) * math.clamp01((reach * 2.4 - d) / reach);

        if (alpha < 0.02) continue;

        const side = f.way.cross(math.up);
        const up = level + 0.05 + @min(0.6, d * 0.0011);
        var last: ?foam.Side = null;

        for ([_]f32{ -1, 0, 1 }) |k| {
            const at = f.at.add(f.way.scale(f.long * k));
            const half = f.half * (if (k == 0) @as(f32, 1) else 0.35);
            const l = at.add(side.scale(half));
            const r = at.sub(side.scale(half));
            const now: foam.Side = .{ .left = .{ .x = l.x, .y = up, .z = l.z }, .right = .{ .x = r.x, .y = up, .z = r.z }, .along = f.along + k * f.long * 0.12, .alpha = if (k == 0) alpha else 0 };

            if (last) |a| foam.strip(a, now);

            last = now;
        }
    }
}

fn lens() ?rl.Texture2D {
    if (glass) |t| return t;

    var pixels: [drop_side * drop_side]rl.Color = undefined;

    for (&pixels, 0..) |*p, i| {
        const x = (@as(f32, @floatFromInt(i % drop_side)) + 0.5) / (drop_side / 2) - 1;
        const y = (@as(f32, @floatFromInt(i / drop_side)) + 0.5) / (drop_side / 2) - 1;
        const r = std.math.hypot(x, y);
        const body = math.clamp01((0.94 - r) * 9);
        const rim = @exp(-(r - 0.8) * (r - 0.8) * 34);
        const low = math.clamp01(0.5 + y * 0.6);
        const spark = @exp(-((x + 0.32) * (x + 0.32) + (y + 0.36) * (y + 0.36)) * 46);
        const tone = math.clamp01(0.28 + 0.62 * low + spark);

        p.* = .{ .r = @intFromFloat(255 * tone * 0.94), .g = @intFromFloat(255 * tone * 0.98), .b = @intFromFloat(255 * tone), .a = @intFromFloat(255 * body * math.clamp01(0.10 + 0.42 * rim + 0.16 * low + spark)) };
    }

    const image: rl.Image = .{ .data = &pixels, .width = drop_side, .height = drop_side, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    glass = rl.LoadTextureFromImage(image);

    if (glass) |t| rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);

    return glass;
}

pub fn glaze(w: f32, h: f32) void {
    const day = worldfx.inAir(.{ 1, 1, 1 });
    const u = h / 900;
    const tone: rl.Color = .{ .r = @intFromFloat(255 * math.clamp01(day[0])), .g = @intFromFloat(255 * math.clamp01(day[1])), .b = @intFromFloat(255 * math.clamp01(day[2])), .a = 255 };

    for (drops) |d| {
        if (d.age >= d.life) continue;

        const t = lens() orelse return;
        const k = d.age / d.life;
        const size = d.size * u * (0.8 + 0.2 * @min(1, k * 8));

        rl.DrawTexturePro(t, .{ .x = 0, .y = 0, .width = drop_side, .height = drop_side }, .{ .x = d.x * w - size, .y = d.y * h - size, .width = size * 2, .height = size * (2.1 + 0.6 * k) }, .{ .x = 0, .y = 0 }, 0, ui.fade(tone, 0.62 * (1 - k) * @min(1, k * 14)));
    }
}
