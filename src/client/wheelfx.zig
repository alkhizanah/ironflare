const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const battle = @import("battle.zig");
const bigground = @import("bigground.zig");
const driving = @import("driving.zig");
const fxs = @import("fx.zig");
const game_mod = @import("game.zig");
const speedfx = @import("speedfx.zig");

const vehicle = shared.vehicle;
const terrain = shared.terrain;
const Vec3 = shared.math.Vec3;

const Bit = struct { pos: Vec3 = .{}, prev: Vec3 = .{}, vel: Vec3 = .{}, tint: [3]f32 = .{ 0, 0, 0 }, age: f32 = 9, life: f32 = 1, size: f32 = 0, own: bool = false };

const cloud_cap = if (assets.mobile) 16 else 110;
const stone_cap = if (assets.mobile) 10 else 48;
const belt_reach: i32 = if (assets.mobile) 0 else 8;
const belt_cell: f32 = 1.4;
const others_reach: f32 = 110;
const from_speed: f32 = 7;
const full_speed: f32 = 38;
const shutter: f32 = 1.0 / 75.0;

var clouds: [cloud_cap]Bit = @splat(.{});
var stones: [stone_cap]Bit = @splat(.{});
var next_cloud: usize = 0;
var next_stone: usize = 0;
var cloud_wait: [vehicle.count]f32 = @splat(0);
var stone_wait: [vehicle.count]f32 = @splat(0);
var side_now: usize = 0;
var seed: u32 = 1;

fn rand() f32 {
    seed = seed *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed >> 8)) / 16777216.0;
}

fn spread(k: f32) f32 {
    return (rand() * 2 - 1) * k;
}

pub fn tick(g: *const game_mod.Game, dt: f32) void {
    if (!battle.active()) return;

    age(&clouds, dt, 1.1, -0.5);
    age(&stones, dt, 0.7, 9.8);

    for (&g.vehicles, 0..) |*v, i| {
        const own = driving.seat == i;

        if (!own and (assets.mobile or v.pos.distance(g.player.pos) > others_reach)) continue;
        if (!v.alive() or !v.grounded or @abs(v.speed) < from_speed or shared.longtravel.is(v.kind)) continue;

        if (v.marine.contact != 0 or v.marine.support > 0) continue;
        throwUp(v.*, i, own, dt);
    }
}

fn age(bits: []Bit, dt: f32, drag: f32, fall: f32) void {
    for (bits) |*b| {
        if (b.age >= b.life) continue;

        b.age += dt;
        b.prev = b.pos;
        b.vel = b.vel.scale(@exp(-drag * dt)).add(.{ .y = -fall * dt });
        b.pos = b.pos.add(b.vel.scale(dt));
    }
}

fn throwUp(v: vehicle.Vehicle, i: usize, own: bool, dt: f32) void {
    const speed = @abs(v.speed);
    // Damp sand stops throwing dust before the tyres reach the surf.
    // Shorten its travel too, so the dry plume stays on the beach.
    const dry: f32 = if (vehicle.amphibious.enabled(&v)) terrain.smooth(0.40, 1.5, v.pos.y - v.marine.level) else 1;
    if (dry < 0.04) return;
    const growth = bigground.growthAt(v.pos.x, v.pos.z);
    const loose: f32 = switch (growth) {
        .stony => 0.12,
        .lawn, .wood => 0.5,
        else => 1,
    };
    const push: f32 = if (v.boosting) 0.3 else 0;
    const k = @min(1.3, speedfx.smoothstep(from_speed, full_speed, speed) + push + @min(0.4, @abs(v.side) * 0.05));

    cloud_wait[i] -= dt;
    stone_wait[i] -= dt;

    const wheels: usize = if (v.twoWheeled()) 1 else 2;

    if (cloud_wait[i] <= 0) {
        cloud_wait[i] = if (own) 0.055 - 0.025 * @min(k, 1) else 0.09;

        const rows: usize = if (own and !assets.mobile) 2 else 1;

        for (0..wheels * rows) |n| {
            const w = n % wheels;
            const front = n >= wheels;
            const at = wheelSpot(v, w, front);
            const life = (0.5 + 0.55 * k + rand() * 0.25) * (0.46 + 0.54 * dry);

            clouds[next_cloud] = .{ .pos = at, .prev = at, .vel = v.forward().scale(v.speed * (0.39 + 0.35 * dry + rand() * 0.12)).add(v.right().scale(outward(v, w) * (1.2 + 2.6 * k) + spread(0.7))).add(.{ .y = 0.5 + 1.3 * k * rand() }), .tint = dustTint(growth), .age = 0, .life = life, .size = (if (front) @as(f32, 0.28) else 0.46) * (1 + 0.9 * k) * (0.45 + 0.55 * loose) * dry, .own = own };
            next_cloud = (next_cloud + 1) % cloud_cap;
        }
    }

    if (stone_wait[i] <= 0 and dry > 0.5) {
        stone_wait[i] = (if (own) @as(f32, 0.09) - 0.065 * @min(k, 1) else 0.12) / @max(loose, 0.3);
        side_now = (side_now + 1) % wheels;

        const at = wheelSpot(v, side_now, own and rand() < 0.45);
        const shade = 0.55 + rand() * 0.5;
        const tint = stoneTint(growth);

        stones[next_stone] = .{ .pos = at, .prev = at, .vel = v.forward().scale(v.speed * (0.46 + 0.32 * dry + rand() * 0.22)).add(v.right().scale(outward(v, side_now) * (1 + 3.4 * k * rand()) + spread(0.8))).add(.{ .y = 1.2 + (1.6 + 2.2 * k) * rand() }), .tint = .{ tint[0] * shade, tint[1] * shade, tint[2] * shade }, .age = 0, .life = 0.55 + rand() * 0.25, .size = (0.025 + rand() * 0.035) * dry, .own = own };
        next_stone = (next_stone + 1) % stone_cap;
    }
}

fn outward(v: vehicle.Vehicle, w: usize) f32 {
    if (v.twoWheeled()) return 0;

    return if (w == 0) -1 else 1;
}

fn wheelSpot(v: vehicle.Vehicle, w: usize, front: bool) Vec3 {
    const s = v.spec();
    const at = v.pos.add(v.right().scale(outward(v, w) * s.width * 0.5)).add(v.forward().scale(s.length * (if (front) @as(f32, 0.27) else -0.34) + spread(0.15)));

    return .{ .x = at.x, .y = @max(terrain.height(at.x, at.z), v.pos.y - 0.4) + 0.14, .z = at.z };
}

fn dustTint(growth: bigground.Growth) [3]f32 {
    return switch (growth) {
        .lawn, .wood => .{ 158, 142, 104 },
        .stony => .{ 184, 178, 166 },
        else => .{ 206, 174, 130 },
    };
}

fn stoneTint(growth: bigground.Growth) [3]f32 {
    return switch (growth) {
        .lawn, .wood => .{ 128, 134, 62 },
        .stony => .{ 150, 146, 138 },
        else => .{ 168, 134, 96 },
    };
}

pub fn draw(fx: fxs.Fx, v: fxs.View, g: *const game_mod.Game) void {
    if (!battle.active()) return;

    const alpha = shared.math.clamp01(g.accumulator / shared.movement.dt);
    const riding = if (driving.seat) |i| g.vehicles[i] else null;
    const carried = if (riding) |r| r.forward().scale(r.speed) else Vec3{};

    if (riding) |r| belt(fx, v, r, alpha);

    var cloud = fx;

    cloud.soft = fx.billow;

    for (&clouds) |*b| {
        if (b.age >= b.life) continue;

        const t = b.age / b.life;
        const at = b.prev.lerp(b.pos, alpha);
        const size = b.size * (1 + 3.4 * t);
        const near = std.math.clamp((at.distance(v.eye) - size * 0.4 - 0.3) / 1.4, 0, 1);
        const a = std.math.clamp(b.age * 30, 0, 1) * (1 - t) * (1 - t) * 0.72 * near;

        fxs.sprite(cloud, v, at.add(.{ .y = size * 0.22 }), size, fxs.inAir(b.tint), a);
    }

    for (&stones) |*b| {
        if (b.age >= b.life) continue;

        const at = b.prev.lerp(b.pos, alpha);
        const drift = b.vel.sub(if (b.own) carried else Vec3{}).scale(shutter * 0.6);
        const reach = @max(drift.length(), b.size);
        const along = if (drift.length() > 0.001) drift.scale(reach / drift.length()) else Vec3{ .y = b.size };

        fxs.streak(fx, v, at.sub(along.scale(0.5)), at.add(along.scale(0.5)), b.size * 1.6, fxs.inAir(b.tint), 0.95 * std.math.clamp((b.life - b.age) * 8, 0, 1) * std.math.clamp((at.distance(v.eye) - 2.2) / 1.5, 0, 1));
    }
}

fn belt(fx: fxs.Fx, v: fxs.View, r: vehicle.Vehicle, alpha: f32) void {
    if (belt_reach == 0 or !r.grounded or r.marine.contact != 0 or r.marine.support > 0) return;

    const k = speedfx.smoothstep(16, 48, @abs(r.speed));

    if (k <= 0.01) return;

    const here = r.eased(alpha).pos;
    const fwd = r.forward();
    const half = fwd.scale(r.speed * shutter * 0.5);
    const mid = here.add(fwd.scale(3));
    const ci: i32 = @intFromFloat(@floor(mid.x / belt_cell));
    const cj: i32 = @intFromFloat(@floor(mid.z / belt_cell));
    const span = belt_cell * @as(f32, @floatFromInt(belt_reach));
    var j = cj - belt_reach;

    while (j <= cj + belt_reach) : (j += 1) {
        var i = ci - belt_reach;

        while (i <= ci + belt_reach) : (i += 1) {
            const h = cellHash(i, j);

            if (h & 3 == 0) continue;

            const u = @as(f32, @floatFromInt((h >> 4) & 1023)) / 1023;
            const w = @as(f32, @floatFromInt((h >> 14) & 1023)) / 1023;
            const c = @as(f32, @floatFromInt((h >> 24) & 255)) / 255;
            const x = (@as(f32, @floatFromInt(i)) + u) * belt_cell;
            const z = (@as(f32, @floatFromInt(j)) + w) * belt_cell;
            const off = Vec3{ .x = x - here.x, .z = z - here.z };
            const beside = @abs(off.dot(r.right()));

            if (beside < 1.25) continue;

            const away = @sqrt((x - mid.x) * (x - mid.x) + (z - mid.z) * (z - mid.z));
            const fade = std.math.clamp((span - away) / (span * 0.45), 0, 1);

            if (fade <= 0) continue;

            const growth = bigground.growthAt(x, z);
            const green = growth == .lawn or growth == .wood;
            const base: [3]f32 = if (green) .{ 150, 156, 74 } else if (growth == .stony) .{ 176, 172, 164 } else .{ 204, 172, 128 };
            const tone = if (c < 0.5) 0.4 + c * 0.4 else 0.55 + c * 0.38;
            const at = Vec3{ .x = x, .y = terrain.height(x, z) + 0.03 + (if (green) 0.16 * c else 0.02), .z = z };

            fxs.streak(fx, v, at.sub(half), at.add(half), 0.04 + 0.06 * w, fxs.inAir(.{ base[0] * tone, base[1] * tone, base[2] * tone }), k * fade * 0.5);
        }
    }
}

fn cellHash(i: i32, j: i32) u32 {
    var h: u32 = @as(u32, @bitCast(i)) *% 0x8da6b343 ^ @as(u32, @bitCast(j)) *% 0xd8163841;

    h ^= h >> 13;
    h *%= 0x5bd1e995;
    h ^= h >> 15;

    return h;
}
