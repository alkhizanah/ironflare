const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const fbm = shared.terrain.fbm;
const smooth = shared.terrain.smooth;

const Ridge = struct { away: f32, deep: f32, low: f32, tall: f32, seed: f32, veil: f32, turns: f32, columns: usize, rows: usize, canopy: f32 };

pub const ridges = [_]Ridge{
    .{ .away = 138, .deep = 62, .low = 34, .tall = 42, .seed = 3, .veil = 0.10, .turns = 1.7, .columns = 88, .rows = 26, .canopy = 1.5 },
    .{ .away = 262, .deep = 100, .low = 65, .tall = 55, .seed = 17, .veil = 0.34, .turns = 2.1, .columns = 72, .rows = 18, .canopy = 2.6 },
    .{ .away = 470, .deep = 170, .low = 105, .tall = 97, .seed = 41, .veil = 0.60, .turns = 2.6, .columns = 56, .rows = 14, .canopy = 3.6 },
};

const sectors = 8;
const air = [3]f32{ 0.97, 1.03, 1.17 };

const Sector = struct { mesh: rl.Mesh, centre: Vec3, radius: f32 };

var made: [ridges.len * sectors]?Sector = @splat(null);
var made_for: u8 = 255;

fn blend(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn around(a: f32, turns: f32, seed: f32) f32 {
    return fbm(@cos(a) * turns + seed, @sin(a) * turns - seed * 0.7);
}

fn crest(r: Ridge, a: f32) f32 {
    const ridged = 1 - @abs(2 * around(a, r.turns, r.seed) - 1);
    const spur = 1 - @abs(2 * around(a, r.turns * 4, r.seed + 9) - 1);
    const crag = around(a, r.turns * 17, r.seed + 23) - 0.45;

    return r.low + r.tall * (ridged * ridged * 1.0 + 0.16 * spur * spur - 0.2) + r.tall * 0.07 * crag;
}

fn bare(r: Ridge, a: f32, t: f32) f32 {
    const n = around(a, r.turns * 5.5, r.seed + 31) * 0.6 + fbm(a * r.turns * 9, t * 4 + r.seed) * 0.4;

    return smooth(0.58, 0.66, n + 0.10 * smooth(0.4, 0.95, t));
}

pub fn spot(r: Ridge, a: f32, t: f32) Vec3 {
    const gully = fbm(@cos(a) * r.turns * 7 + r.seed, @sin(a) * r.turns * 7 + t * 1.4) - 0.47;
    const away = r.away + r.deep * t + gully * r.deep * 0.34 * (0.4 + t);
    const climb = std.math.pow(f32, t, 0.80) * (1 + gully * 0.55 * (1 - t));

    return vec(@sin(a) * away, -8 + (crest(r, a) + 8) * climb, @cos(a) * away);
}

pub fn treeBase(r: Ridge, a: f32, t: f32) Vec3 {
    const step = std.math.tau / @as(f32, @floatFromInt(sectors * r.columns));
    const rise = 0.88 / @as(f32, @floatFromInt(r.rows));
    const ix = @floor(a / step);
    const iy = @min(@floor((t - 0.12) / rise), @as(f32, @floatFromInt(r.rows - 1)));
    const left = ix * step;
    const bottom = 0.12 + iy * rise;
    const u = (a - left) / step;
    const v = (t - bottom) / rise;
    const right = canopied(r, left + step, bottom);
    const top = canopied(r, left, bottom + rise);

    if (u + v < 1) return canopied(r, left, bottom).scale(1 - u - v).add(right.scale(u)).add(top.scale(v));

    return canopied(r, left + step, bottom + rise).scale(u + v - 1).add(right.scale(1 - v)).add(top.scale(1 - u));
}

pub fn wooded(r: Ridge, a: f32, t: f32) bool {
    return bare(r, a, t) < 0.35;
}

fn canopied(r: Ridge, a: f32, t: f32) Vec3 {
    var p = spot(r, a, t);
    const rock = bare(r, a, t);
    const top = fbm(p.x * 0.42 / r.canopy * 1.5 + 5, p.z * 0.42 / r.canopy * 1.5 + p.y * 0.2) - 0.45;

    p.y += top * 3.4 * r.canopy * (1 - rock) + rock * r.canopy * 5.5 * (0.5 - @abs(2 * fbm(p.x * 0.21 / r.canopy + 7, p.z * 0.21 / r.canopy - 3) - 1));

    return p;
}

fn paint(r: Ridge, a: f32, t: f32, p: Vec3) [3]f32 {
    const patch = fbm(p.x * 0.05 + r.seed, p.z * 0.05 + p.y * 0.03);
    const speck = fbm(p.x * 0.42 / r.canopy * 1.5 + 5, p.z * 0.42 / r.canopy * 1.5 + p.y * 0.2);
    const fir = blend(.{ 40, 54, 34 }, .{ 74, 86, 46 }, smooth(0.40, 0.62, patch));
    const crown = blend(blend(fir, .{ 20, 30, 22 }, 0.7), fir, smooth(0.32, 0.60, speck));
    const crack = fbm(p.x * 0.30 + p.y * 0.10, p.z * 0.30 + p.y * 0.07);
    const rock = blend(.{ 66, 66, 68 }, .{ 142, 138, 130 }, smooth(0.32, 0.62, crack));

    return blend(crown, rock, bare(r, a, t));
}

fn build(r: Ridge, sector: usize, sun: Vec3, haze: [3]f32, glow: f32) ?Sector {
    const across = r.columns + 1;
    const up = r.rows + 1;
    const verts = across * up;
    const tris = r.columns * r.rows * 2;
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(verts);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 12)) orelse return null));
    m.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 8)) orelse return null));
    m.colors = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 4)) orelse return null));
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));
    @memset(m.texcoords[0 .. verts * 2], 0);

    const wide = std.math.tau / @as(f32, sectors);
    const across_sun = @sqrt(@max(1e-6, sun.x * sun.x + sun.z * sun.z));
    const square = vec(-sun.x / across_sun * sun.y, across_sun, -sun.z / across_sun * sun.y).normalize();
    const step = wide / @as(f32, @floatFromInt(r.columns));
    const rise = 1 / @as(f32, @floatFromInt(r.rows));
    var low = vec(1e9, 1e9, 1e9);
    var high = vec(-1e9, -1e9, -1e9);

    for (0..across) |i| {
        const a = wide * @as(f32, @floatFromInt(sector)) + step * @as(f32, @floatFromInt(i));

        for (0..up) |j| {
            const t = 0.12 + 0.88 * rise * @as(f32, @floatFromInt(j));
            const p = canopied(r, a, t);
            const flank = canopied(r, a + step, t).sub(canopied(r, a - step, t));
            const climb = canopied(r, a, @min(1, t + rise)).sub(canopied(r, a, t - rise));
            var normal = flank.cross(climb).normalize();

            if (normal.y < 0) normal = normal.scale(-1);

            const lit = (0.55 + 0.85 * @max(0, normal.dot(sun))) * glow;

            normal = square;

            const at = i * up + j;
            const tone = paint(r, a, t, p);

            m.vertices[at * 3 ..][0..3].* = .{ p.x, p.y, p.z };
            m.normals[at * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
            for (0..3) |k| m.colors[at * 4 + k] = @intFromFloat(std.math.clamp((tone[k] * lit * (1 - r.veil) + haze[k] * r.veil) * air[k], 0, 255));
            m.colors[at * 4 + 3] = 191;
            low = vec(@min(low.x, p.x), @min(low.y, p.y), @min(low.z, p.z));
            high = vec(@max(high.x, p.x), @max(high.y, p.y), @max(high.z, p.z));
        }
    }

    var n: usize = 0;

    for (0..r.columns) |i| {
        for (0..r.rows) |j| {
            const a: u16 = @intCast(i * up + j);
            const b: u16 = @intCast(a + up);

            m.indices[n..][0..6].* = .{ a, b, a + 1, a + 1, b, b + 1 };
            n += 6;
        }
    }

    rl.UploadMesh(&m, false);

    return .{ .mesh = m, .centre = low.add(high).scale(0.5), .radius = high.sub(low).length() * 0.5 };
}

pub fn draw(r: *gfx.Renderer) void {
    if (assets.mobile or shared.terrain.current != .forest or r.phase == .shadow) return;

    const mood: u8 = @backingInt(r.environment.id);

    if (made_for != mood) {
        const dark = r.environment.night > 0;
        const wet = r.environment.rain > 0;
        const warm = r.environment.sunset > 0;
        const grey = r.environment.id == .overcast;
        const haze: [3]f32 = if (dark) .{ 26, 36, 58 } else if (wet) .{ 78, 88, 98 } else if (warm) .{ 150, 134, 136 } else if (grey) .{ 104, 114, 120 } else .{ 108, 138, 150 };
        const glow: f32 = if (dark) 0.34 else if (wet) 0.6 else if (grey) 0.68 else 1;

        for (ridges, 0..) |ridge, i| {
            for (0..sectors) |s| {
                const slot = &made[i * sectors + s];

                if (slot.*) |old| rl.UnloadMesh(old.mesh);
                slot.* = build(ridge, s, r.sun_dir, haze, glow);
            }
        }

        made_for = mood;
    }

    r.setDeco(true);
    rlgl.rlDisableBackfaceCulling();

    for (made) |entry| {
        const s = entry orelse continue;

        if (gfx.sphereVisible(s.centre, s.radius)) r.draw(s.mesh, mesh.identity, false);
    }

    rlgl.rlEnableBackfaceCulling();
    r.setDeco(false);
}
