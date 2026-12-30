const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const mesh = @import("mesh.zig");
const woods = @import("campwoods.zig");

const terrain = shared.terrain;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const smooth = terrain.smooth;
const fbm = terrain.fbm;
const gpa = std.heap.page_allocator;

const play: f32 = 75;
const fine = 5;
const facet: f32 = 2.5;
const gap: f32 = facet / @as(f32, fine);
const cells = 28;
const side = cells * fine + 3;

const Point = struct { p: Vec3 = .{}, n: Vec3 = .{}, c: [3]u8 = .{ 0, 0, 0 }, used: bool = false };

pub const Patch = struct {
    x0: f32,
    z0: f32,
    points: []Point,

    pub fn over(x0: f32, z0: f32, colour: *const fn (f32, f32) [3]u8) ?Patch {
        if (assets.mobile or terrain.current != .forest or std.c.getenv("DF_NOCRAG") != null) return null;

        const points = gpa.alloc(Point, side * side) catch return null;
        const patch: Patch = .{ .x0 = x0, .z0 = z0, .points = points };

        for (points, 0..) |*pt, k| {
            pt.* = .{};

            const x = x0 + (@as(f32, @floatFromInt(k / side)) - 1) * gap;
            const z = z0 + (@as(f32, @floatFromInt(k % side)) - 1) * gap;

            if (reach(x, z) < play - 2 * facet) continue;

            pt.* = .{ .p = shifted(x, z), .c = colour(x, z), .used = true };
        }

        for (1..side - 1) |i| {
            for (1..side - 1) |j| {
                const pt = &points[i * side + j];
                const a = &points[(i + 1) * side + j];
                const b = &points[(i - 1) * side + j];
                const c = &points[i * side + j + 1];
                const d = &points[i * side + j - 1];

                if (!pt.used or !a.used or !b.used or !c.used or !d.used) continue;

                pt.n = c.p.sub(d.p).cross(a.p.sub(b.p)).normalize();
            }
        }

        return patch;
    }

    pub fn free(p: *const Patch) void {
        gpa.free(p.points);
    }

    pub fn cell(p: *const Patch, b: *mesh.Builder, x: f32, z: f32) bool {
        if (@max(@abs(x + facet / 2), @abs(z + facet / 2)) < play + facet * 0.4) return false;

        const row: usize = @as(usize, @intFromFloat(@round((x - p.x0) / gap))) + 1;
        const col: usize = @as(usize, @intFromFloat(@round((z - p.z0) / gap))) + 1;

        for (0..fine) |i| {
            for (0..fine) |j| {
                const k = (row + i) * side + col + j;
                const q = [4]*const Point{ &p.points[k], &p.points[k + 1], &p.points[k + side + 1], &p.points[k + side] };
                const near = q[0].p.sub(q[2].p).length() <= q[1].p.sub(q[3].p).length();
                const order: [6]usize = if (near) .{ 0, 1, 2, 0, 2, 3 } else .{ 0, 1, 3, 1, 2, 3 };

                for (0..2) |t| {
                    const o = order[t * 3 ..][0..3];
                    const face = q[o[1]].p.sub(q[o[0]].p).cross(q[o[2]].p.sub(q[o[0]].p)).normalize();

                    b.rawTri(
                        .{ q[o[0]].p, q[o[1]].p, q[o[2]].p },
                        .{ q[o[0]].n.lerp(face, 0.45).normalize(), q[o[1]].n.lerp(face, 0.45).normalize(), q[o[2]].n.lerp(face, 0.45).normalize() },
                        .{ q[o[0]].c, q[o[1]].c, q[o[2]].c },
                    );
                }
            }
        }

        return true;
    }
};

fn reach(x: f32, z: f32) f32 {
    return @max(@abs(x), @abs(z));
}

fn dice(a: i32, b: i32, c: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(a)) *% 0x9e3779b1 ^ @as(u32, @bitCast(b)) *% 0x85ebca77 ^ @as(u32, @bitCast(c)) *% 0xc2b2ae3d ^ salt *% 0x27d4eb2f;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn broken(q: Vec3, salt: u32) f32 {
    const cx: i32 = @intFromFloat(@floor(q.x));
    const cy: i32 = @intFromFloat(@floor(q.y));
    const cz: i32 = @intFromFloat(@floor(q.z));
    var best: f32 = 1e9;
    var next: f32 = 1e9;
    var out: f32 = 0;

    for (0..27) |k| {
        const ix = cx + @as(i32, @intCast(k % 3)) - 1;
        const iy = cy + @as(i32, @intCast(k / 3 % 3)) - 1;
        const iz = cz + @as(i32, @intCast(k / 9)) - 1;
        const dx = q.x - @as(f32, @floatFromInt(ix)) - dice(ix, iy, iz, salt);
        const dy = q.y - @as(f32, @floatFromInt(iy)) - dice(ix, iy, iz, salt + 1);
        const dz = q.z - @as(f32, @floatFromInt(iz)) - dice(ix, iy, iz, salt + 2);
        const d = dx * dx + dy * dy + dz * dz;

        if (d < best) {
            next = best;
            best = d;
            out = dice(ix, iy, iz, salt + 3) * 1.5 - 0.75 + (dice(ix, iy, iz, salt + 4) - 0.5) * 1.3 * dx + (dice(ix, iy, iz, salt + 5) - 0.5) * 1.3 * dz - 0.35 * dy;
        } else if (d < next) next = d;
    }

    const seam = @sqrt(next) - @sqrt(best);

    return out - 0.45 * (1 - smooth(0, 0.16, seam));
}

fn rubble(x: f32, z: f32) f32 {
    const wide: f32 = 2.1;
    const cx: i32 = @intFromFloat(@floor(x / wide));
    const cz: i32 = @intFromFloat(@floor(z / wide));
    var top: f32 = 0;

    for (0..9) |k| {
        const ix = cx + @as(i32, @intCast(k % 3)) - 1;
        const iz = cz + @as(i32, @intCast(k / 3)) - 1;

        if (dice(ix, 5, iz, 71) > 0.46) continue;

        const big = dice(ix, 5, iz, 72);
        const r = 0.55 + 0.95 * big * big;
        const dx = (x - (@as(f32, @floatFromInt(ix)) + dice(ix, 5, iz, 73)) * wide) / r;
        const dz = (z - (@as(f32, @floatFromInt(iz)) + dice(ix, 5, iz, 74)) * wide) / r;
        const turn = dice(ix, 5, iz, 75) * 3.14;
        const u = @abs(dx * @cos(turn) + dz * @sin(turn));
        const v = @abs(dz * @cos(turn) - dx * @sin(turn));
        const d = @max(@max(u, v * 1.25), (u + v) * 0.74);

        if (d < 1) top = @max(top, r * (0.55 + 0.5 * dice(ix, 5, iz, 76)) * smooth(0, 0.5, 1 - d) * (1 + 0.45 * dx));
    }

    return top;
}

fn coarse(x: f32, z: f32) f32 {
    const cx = @floor(x / facet) * facet;
    const cz = @floor(z / facet) * facet;
    const u = (x - cx) / facet;
    const v = (z - cz) / facet;
    const a = terrain.height(cx, cz);
    const f = terrain.height(cx + facet, cz + facet);

    if (u < v) return a + (terrain.height(cx, cz + facet) - a) * v + (f - terrain.height(cx, cz + facet)) * u;

    return a + (terrain.height(cx + facet, cz) - a) * u + (f - terrain.height(cx + facet, cz)) * v;
}

fn brow(x: f32, z: f32, h: f32) f32 {
    const r: f32 = 3.2;
    const mean = 0.25 * (terrain.height(x + r, z) + terrain.height(x - r, z) + terrain.height(x, z + r) + terrain.height(x, z - r));

    return smooth(0.15, 1.5, h - mean);
}

fn shifted(x: f32, z: f32) Vec3 {
    const edge = reach(x, z);
    const fade = smooth(play + 0.2, play + 4.5, edge) * (1 - smooth(98.8, 99.9, edge));

    if (fade <= 0) return vec(x, coarse(x, z), z);

    const e: f32 = 1.6;
    const h = terrain.height(x, z);
    const dx = terrain.height(x + e, z) - terrain.height(x - e, z);
    const dz = terrain.height(x, z + e) - terrain.height(x, z - e);
    const slope = @sqrt(dx * dx + dz * dz);
    const up = 2 * e / @sqrt(slope * slope + 4 * e * e);
    const steep = smooth(0.14, 0.42, 1 - up);
    const wide = fbm(x * 0.05 + 40, z * 0.05 - 9);
    const lean = h * 0.20;
    const calm = (1 - 0.88 * brow(x, z, h)) * (1 - smooth(91, 97.5, edge));
    const big = broken(vec((x + lean) * 0.155, h * 0.040, (z + lean * 0.6) * 0.155), 11);
    const small = broken(vec((x + lean * 1.2) * 0.46, h * 0.095, (z - lean * 0.5) * 0.46), 41);
    const out = steep * calm * (2.35 * big + 0.50 * small) * (0.65 + 0.8 * wide);
    const rough = (1 - steep) * smooth(9, 18, h) * (fbm(x * 0.31, z * 0.31) - 0.45) * 1.5;
    const crest = smooth(15, 30, h) * steep * calm * (big * 0.6 + small * 0.2);
    const k = if (slope > 0.01) 1 / slope else 0;
    const scree = smooth(0.05, 0.13, 1 - up) * (1 - smooth(0.30, 0.44, 1 - up)) * smooth(17, 8, h) * smooth(0.32, 0.46, fbm(x * 0.09 + 3, z * 0.09 + 17));
    const loose = if (scree > 0.01) rubble(x, z) * scree else 0;

    return vec(x - dx * k * out * fade, std.math.lerp(coarse(x, z), h - woods.worn(x, z), fade) + (rough + crest + 0.35 * out + loose) * fade, z - dz * k * out * fade);
}

pub fn foot(x: f32, z: f32) Vec3 {
    if (reach(x, z) < play or std.c.getenv("DF_NOCRAG") != null) return vec(x, terrain.height(x, z), z);

    const cx = @floor(x / gap) * gap;
    const cz = @floor(z / gap) * gap;
    const u = (x - cx) / gap;
    const v = (z - cz) / gap;
    const a = shifted(cx, cz);
    const b = shifted(cx, cz + gap);
    const c = shifted(cx + gap, cz + gap);
    const d = shifted(cx + gap, cz);

    if (a.sub(c).length() <= b.sub(d).length()) {
        if (u < v) return a.scale(1 - v).add(b.scale(v - u)).add(c.scale(u));

        return a.scale(1 - u).add(c.scale(v)).add(d.scale(u - v));
    }

    if (u + v < 1) return a.scale(1 - u - v).add(b.scale(v)).add(d.scale(u));

    return b.scale(1 - u).add(c.scale(u + v - 1)).add(d.scale(1 - v));
}
