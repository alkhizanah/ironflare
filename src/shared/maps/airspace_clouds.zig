const std = @import("std");
const math = @import("../math.zig");

const Vec3 = math.Vec3;

pub const side = 256;
pub const layers = 32;
pub const cell: f32 = 80;
pub const tile: f32 = side * cell;
pub const floor_y: f32 = 1040;
pub const top_y: f32 = floor_y + layers * cell;
pub const inner: f32 = 256;
pub const outer: f32 = 1024;
pub const soft: f32 = 110;

pub const Cover = enum { broken, heavy, closed };

const Ball = struct { x: f32, y: f32, z: f32, r: f32 };
const count = side * side * layers;
const rest: f32 = 1300;
const blend: f32 = 110;
const wrap = side - 1;

var balls: [4096]Ball = undefined;
var ball_count: usize = 0;
var cover: Cover = .broken;
pub var field: []u8 = &.{};
pub var shade: []u8 = &.{};

const Dice = struct {
    seed: u32,

    fn next(d: *Dice) f32 {
        d.seed = d.seed *% 1664525 +% 1013904223;

        return @as(f32, @floatFromInt(d.seed >> 8)) / 16777216;
    }

    fn range(d: *Dice, a: f32, b: f32) f32 {
        return a + (b - a) * d.next();
    }
};

const Bank = struct { x: f32, z: f32, r: f32, tall: f32, stretch: f32 = 1, turn: f32 = 0, lumps: u32 };

fn ball(x: f32, y: f32, z: f32, r: f32) void {
    if (ball_count == balls.len) return;

    balls[ball_count] = .{ .x = x, .y = y, .z = z, .r = r };
    ball_count += 1;
}

fn raise(d: *Dice, b: Bank) void {
    const c = @cos(b.turn);
    const s = @sin(b.turn);

    for (0..b.lumps) |i| {
        const u = @sqrt((@as(f32, @floatFromInt(i)) + d.next()) / @as(f32, @floatFromInt(b.lumps)));
        const a = d.range(0, std.math.tau);
        const px = @cos(a) * u * b.r * b.stretch;
        const pz = @sin(a) * u * b.r / b.stretch;
        const x = b.x + px * c - pz * s;
        const z = b.z + px * s + pz * c;
        const dome = 1 - std.math.pow(f32, u, 1.6);
        const peak = 150 + b.tall * (0.12 + 0.88 * dome) * d.range(0.62, 1.08);
        const r = std.math.clamp(peak * d.range(0.36, 0.58), 130, 580);
        var y = rest + peak - r;

        ball(x, y, z, r);

        while (y - r > rest + 40) {
            y -= r * 1.15;
            ball(x + d.range(-0.3, 0.3) * r, @max(y, rest + 60), z + d.range(-0.3, 0.3) * r, r * d.range(1.0, 1.2));
        }
    }
}

const banks = [_]Bank{
    .{ .x = 3400, .z = 3000, .r = 3000, .tall = 1500, .stretch = 1.35, .turn = 0.5, .lumps = 95 },
    .{ .x = 9800, .z = 1900, .r = 2300, .tall = 1050, .stretch = 1.5, .turn = -0.3, .lumps = 70 },
    .{ .x = 16200, .z = 4600, .r = 3100, .tall = 1750, .stretch = 1.2, .turn = 1.1, .lumps = 110 },
    .{ .x = 6900, .z = 8900, .r = 2700, .tall = 1250, .stretch = 1.6, .turn = 0.2, .lumps = 90 },
    .{ .x = 13100, .z = 11600, .r = 2900, .tall = 1900, .stretch = 1.15, .turn = 0.9, .lumps = 100 },
    .{ .x = 1700, .z = 13400, .r = 2500, .tall = 1100, .stretch = 1.45, .turn = -0.7, .lumps = 75 },
    .{ .x = 7600, .z = 16300, .r = 3200, .tall = 1600, .stretch = 1.4, .turn = 0.6, .lumps = 110 },
    .{ .x = 18100, .z = 16900, .r = 2400, .tall = 1300, .stretch = 1.3, .turn = -0.2, .lumps = 80 },
};

fn gather() void {
    var d = Dice{ .seed = 0x51f0a7 };

    ball_count = 0;

    for (banks) |b| raise(&d, b);

    const puffs: u32 = switch (cover) {
        .broken => 62,
        .heavy => 100,
        .closed => 60,
    };

    for (0..puffs) |i| {
        const big = i % 4 == 0;

        raise(&d, .{
            .x = d.next() * tile,
            .z = d.next() * tile,
            .r = if (big) d.range(520, 980) else d.range(180, 460),
            .tall = if (big) d.range(520, 1100) else d.range(160, 460),
            .stretch = d.range(1, 1.6),
            .turn = d.range(0, 3.1),
            .lumps = if (big) 20 else 6,
        });
    }
}

fn wrapped(d: f32) f32 {
    return d - tile * @round(d / tile);
}

fn hash(x: i32, z: i32) f32 {
    var h: u32 = @bitCast(x *% 374761393 +% z *% 668265263);

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn swell(x: f32, z: f32, period: i32) f32 {
    const fx = x / tile * @as(f32, @floatFromInt(period));
    const fz = z / tile * @as(f32, @floatFromInt(period));
    const xi: i32 = @intFromFloat(@floor(fx));
    const zi: i32 = @intFromFloat(@floor(fz));
    const ax = fx - @floor(fx);
    const az = fz - @floor(fz);
    const ux = ax * ax * (3 - 2 * ax);
    const uz = az * az * (3 - 2 * az);
    const x0 = @mod(xi, period);
    const x1 = @mod(xi + 1, period);
    const z0 = @mod(zi, period);
    const z1 = @mod(zi + 1, period);

    return std.math.lerp(std.math.lerp(hash(x0, z0), hash(x1, z0), ux), std.math.lerp(hash(x0, z1), hash(x1, z1), ux), uz);
}

fn index(x: usize, y: usize, z: usize) usize {
    return (y * side + z) * side + x;
}

pub fn prepare(gpa: std.mem.Allocator, wanted: Cover) bool {
    cover = wanted;
    gather();

    if (field.len != count * 2) {
        field = gpa.alloc(u8, count * 2) catch return false;
        shade = gpa.alloc(u8, side * side) catch return false;
    }

    return true;
}

pub fn release(gpa: std.mem.Allocator) void {
    if (field.len > 0) gpa.free(field);
    if (shade.len > 0) gpa.free(shade);

    field = &.{};
    shade = &.{};
}

pub const slices = side;

pub fn fillSlice(iz: usize) void {
    var row: [side * layers]f32 = @splat(outer);
    const z = (@as(f32, @floatFromInt(iz)) + 0.5) * cell;

    for (balls[0..ball_count]) |b| {
        const dz = wrapped(z - b.z);
        const reach = b.r + outer;

        if (@abs(dz) >= reach) continue;

        const wide = @sqrt(reach * reach - dz * dz);
        const from: i32 = @intFromFloat(@floor((b.x - wide) / cell));
        const upto: i32 = @intFromFloat(@ceil((b.x + wide) / cell));

        for (0..layers) |iy| {
            const dy = floor_y + (@as(f32, @floatFromInt(iy)) + 0.5) * cell - b.y;
            const flat = dy * dy + dz * dz;

            if (flat > reach * reach) continue;

            var i = from;

            while (i <= upto) : (i += 1) {
                const dx = (@as(f32, @floatFromInt(i)) + 0.5) * cell - b.x;
                const at = &row[iy * side + @as(usize, @intCast(i & wrap))];
                const d = @sqrt(flat + dx * dx) - b.r;
                const gap = @max(blend - @abs(d - at.*), 0) / blend;

                at.* = @min(d, at.*) - gap * gap * blend * 0.25;
            }
        }
    }

    for (0..layers) |iy| {
        const y = floor_y + (@as(f32, @floatFromInt(iy)) + 0.5) * cell;

        for (0..side) |ix| {
            const x = (@as(f32, @floatFromInt(ix)) + 0.5) * cell;
            const base = rest + (swell(x, z, 23) - 0.5) * 130;
            var d = row[iy * side + ix];

            const patch = swell(x + 900, z, 5) * 0.5 + swell(x, z + 700, 11) * 0.3 + swell(x, z, 27) * 0.2;
            const slab = (@abs(y - rest - 170) - std.math.clamp((patch - 0.56) * 1900, -500, 170)) * 0.7;
            const join = @max(200 - @abs(slab - d), 0) / 200;

            d = @min(slab, d) - join * join * 50;

            if (cover != .broken) {
                const lift: f32 = if (cover == .closed) 430 else 40;
                const deck = rest + lift + (swell(x, z, 11) - 0.5) * 620 + (swell(x, z, 29) - 0.5) * 260;

                d = @min(d, (y - deck) * 0.85);
            }

            d = @max(d, (base - y) * 0.9);
            field[index(ix, iy, iz) * 2] = encode(d);
        }
    }
}

fn encode(d: f32) u8 {
    return @intFromFloat(@round(math.clamp01((d + inner) / (inner + outer)) * 255));
}

fn decode(v: f32) f32 {
    return v * (inner + outer) / 255 - inner;
}

pub const Beam = struct { dx: f32, dz: f32, path: f32 };

const thickness: f32 = 0.0024;

pub fn beam(sun: Vec3) Beam {
    const rise = @max(sun.y, 0.2);
    const flat = @max(@sqrt(sun.x * sun.x + sun.z * sun.z), 1e-4);
    const run = @sqrt(@max(0, 1 - rise * rise)) / rise;

    return .{ .dx = sun.x / flat * run, .dz = sun.z / flat * run, .path = cell / rise };
}

pub fn lightRow(b: Beam, iy: usize, iz: usize) void {
    if (iy == layers - 1) {
        for (0..side) |ix| field[index(ix, iy, iz) * 2 + 1] = 255;

        return;
    }

    const ox = @floor(b.dx);
    const oz = @floor(b.dz);
    const fx = b.dx - ox;
    const fz = b.dz - oz;
    const jx: i32 = @intFromFloat(ox);
    const jz: i32 = @intFromFloat(oz);
    const z0: usize = @intCast((@as(i32, @intCast(iz)) + jz) & wrap);
    const z1: usize = (z0 + 1) & wrap;
    const weights = [4]f32{ (1 - fx) * (1 - fz), fx * (1 - fz), (1 - fx) * fz, fx * fz };
    const hops: usize = @intFromFloat(@ceil(@max(@abs(b.dx), @abs(b.dz))) + 1);

    for (0..side) |ix| {
        const x0: usize = @intCast((@as(i32, @intCast(ix)) + jx) & wrap);
        const x1: usize = (x0 + 1) & wrap;
        var light: f32 = 0;

        for ([4][2]usize{ .{ x0, z0 }, .{ x1, z0 }, .{ x0, z1 }, .{ x1, z1 } }, weights) |p, w| light += w * @as(f32, @floatFromInt(field[index(p[0], iy + 1, p[1]) * 2 + 1]));

        var sum: f32 = 0;

        for (0..hops) |k| {
            const t = (@as(f32, @floatFromInt(k)) + 0.5) / @as(f32, @floatFromInt(hops));
            const px: usize = @intCast((@as(i32, @intCast(ix)) + @as(i32, @intFromFloat(@round(b.dx * t)))) & wrap);
            const pz: usize = @intCast((@as(i32, @intCast(iz)) + @as(i32, @intFromFloat(@round(b.dz * t)))) & wrap);
            const low = decode(@floatFromInt(field[index(px, iy, pz) * 2]));
            const high = decode(@floatFromInt(field[index(px, iy + 1, pz) * 2]));

            sum += math.clamp01(-(low + (high - low) * t) / soft);
        }

        const lost = @exp(-thickness * b.path * sum / @as(f32, @floatFromInt(hops)));

        field[index(ix, iy, iz) * 2 + 1] = @intFromFloat(@round(light * lost));
    }

    if (iy == 0) for (0..side) |ix| {
        shade[iz * side + ix] = field[index(ix, 0, iz) * 2 + 1];
    };
}

pub fn build(gpa: std.mem.Allocator, wanted: Cover, sun: Vec3) bool {
    if (!prepare(gpa, wanted)) return false;

    for (0..slices) |iz| fillSlice(iz);

    const b = beam(sun);
    var iy: usize = layers;

    while (iy > 0) {
        iy -= 1;

        for (0..side) |iz| lightRow(b, iy, iz);
    }

    return true;
}

pub fn distance(p: Vec3) f32 {
    if (field.len == 0 or p.y <= floor_y or p.y >= top_y) return outer;

    const gx = p.x / cell - 0.5;
    const gz = p.z / cell - 0.5;
    const gy = std.math.clamp((p.y - floor_y) / cell - 0.5, 0, layers - 1.001);
    const x0: usize = @intCast(@as(i32, @intFromFloat(@floor(gx))) & wrap);
    const z0: usize = @intCast(@as(i32, @intFromFloat(@floor(gz))) & wrap);
    const y0: usize = @intFromFloat(gy);
    const x1 = (x0 + 1) & wrap;
    const z1 = (z0 + 1) & wrap;
    const fx = gx - @floor(gx);
    const fz = gz - @floor(gz);
    const fy = gy - @floor(gy);
    var plane: [2]f32 = undefined;

    for (&plane, 0..) |*v, k| {
        const y = y0 + k;
        const a = std.math.lerp(sample(x0, y, z0), sample(x1, y, z0), fx);
        const b = std.math.lerp(sample(x0, y, z1), sample(x1, y, z1), fx);

        v.* = std.math.lerp(a, b, fz);
    }

    return decode(std.math.lerp(plane[0], plane[1], fy));
}

fn sample(x: usize, y: usize, z: usize) f32 {
    return @floatFromInt(field[index(x, y, z) * 2]);
}

pub fn density(p: Vec3) f32 {
    return math.clamp01(-distance(p) / soft);
}

pub fn veil(from: Vec3, to: Vec3) f32 {
    const way = to.sub(from);
    const far = way.length();

    if (far < 1) return 0;

    const dir = way.scale(1 / far);
    var t: f32 = 0;
    var thick: f32 = 0;

    for (0..48) |_| {
        const d = distance(from.add(dir.scale(t)));
        const step = @min(std.math.clamp(@abs(d), 40, 900), far - t);

        thick += math.clamp01(-d / soft) * step;
        t += step;

        if (t >= far or thick > 500) break;
    }

    return 1 - @exp(-thick * 0.012);
}

test "clouds leave open lanes, repeat without a seam and shade the sea below" {
    const gpa = std.testing.allocator;

    try std.testing.expect(build(gpa, .broken, (Vec3{ .x = 0.5, .y = 0.7, .z = 0.3 }).normalize()));
    defer release(gpa);

    var inside: usize = 0;
    var bright: usize = 0;

    for (0..side) |i| {
        for (0..side) |j| {
            const p = Vec3{ .x = @as(f32, @floatFromInt(i)) * cell, .y = 1600, .z = @as(f32, @floatFromInt(j)) * cell };

            if (density(p) > 0.5) inside += 1;
            if (shade[i * side + j] > 200) bright += 1;
        }
    }

    const share = @as(f32, @floatFromInt(inside)) / (side * side);

    try std.testing.expect(share > 0.1 and share < 0.6);
    try std.testing.expect(bright > side * side / 4);
    try std.testing.expectApproxEqAbs(distance(.{ .x = 3, .y = 1500, .z = 9000 }), distance(.{ .x = 3 + tile, .y = 1500, .z = 9000 - tile }), 1);
    try std.testing.expectEqual(@as(f32, 0), density(.{ .y = 100 }));
}

pub const grain_side = 64;
pub const grain_layers = grain_side;

fn point(x: i32, y: i32, z: i32, period: i32, salt: u32) Vec3 {
    var h: u32 = @bitCast(@mod(x, period) *% 374761393 +% @mod(y, period) *% 1103515245 +% @mod(z, period) *% 668265263);

    h = (h +% salt) *% 2654435761;
    h ^= h >> 15;
    h *%= 2246822519;
    h ^= h >> 13;

    const a = h *% 3266489917;
    const b = (a ^ (a >> 16)) *% 668265263;

    return .{ .x = unit(h), .y = unit(a ^ (a >> 11)), .z = unit(b ^ (b >> 14)) };
}

fn unit(h: u32) f32 {
    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn cellular(p: Vec3, period: i32, salt: u32) f32 {
    const f: f32 = @floatFromInt(period);
    const q = p.scale(f);
    const cx: i32 = @intFromFloat(@floor(q.x));
    const cy: i32 = @intFromFloat(@floor(q.y));
    const cz: i32 = @intFromFloat(@floor(q.z));
    var best: f32 = 4;
    var dz: i32 = -1;

    while (dz <= 1) : (dz += 1) {
        var dy: i32 = -1;

        while (dy <= 1) : (dy += 1) {
            var dx: i32 = -1;

            while (dx <= 1) : (dx += 1) {
                const o = point(cx + dx, cy + dy, cz + dz, period, salt);
                const at = Vec3{ .x = @as(f32, @floatFromInt(cx + dx)) + o.x, .y = @as(f32, @floatFromInt(cy + dy)) + o.y, .z = @as(f32, @floatFromInt(cz + dz)) + o.z };
                const gap = at.sub(q);

                best = @min(best, gap.dot(gap));
            }
        }
    }

    return @min(1, @sqrt(best));
}

pub fn grainLayer(out: []u8, iy: usize) void {
    const n: f32 = grain_side;

    for (0..grain_side) |iz| {
        for (0..grain_side) |ix| {
            const p = Vec3{ .x = @as(f32, @floatFromInt(ix)) / n, .y = @as(f32, @floatFromInt(iy)) / n, .z = @as(f32, @floatFromInt(iz)) / n };
            const v = cellular(p, 3, 7) * 0.58 + cellular(p, 7, 91) * 0.28 + cellular(p, 15, 503) * 0.14;

            out[(iy * grain_side + iz) * grain_side + ix] = @intFromFloat(math.clamp01((v - 0.14) / 0.72) * 255);
        }
    }
}
