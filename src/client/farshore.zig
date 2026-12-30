const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const vec = math.vec;
const fbm = shared.terrain.fbm;

const Ridge = struct { from: f32, to: f32, away: f32, deep: f32, tall: f32, seed: f32, veil: f32, towns: []const Town = &.{} };
const Town = struct { at: f32, wide: f32, homes: u32 };

const ridges = [_]Ridge{
    .{ .from = -2.30, .to = -1.36, .away = 679, .deep = 36, .tall = 67, .seed = 71, .veil = 0.66 },
    .{ .from = -2.44, .to = -1.46, .away = 600, .deep = 120, .tall = 44, .seed = 3, .veil = 0.34, .towns = &.{ .{ .at = -1.70, .wide = 0.15, .homes = 210 }, .{ .at = -2.06, .wide = 0.12, .homes = 130 }, .{ .at = -2.28, .wide = 0.07, .homes = 40 } } },
    .{ .from = -3.70, .to = -2.30, .away = 658, .deep = 42, .tall = 30, .seed = 11, .veil = 0.72 },
    .{ .from = 2.52, .to = 2.70, .away = 640, .deep = 40, .tall = 14, .seed = 23, .veil = 0.45 },
    .{ .from = 1.72, .to = 2.46, .away = 590, .deep = 110, .tall = 34, .seed = 31, .veil = 0.38, .towns = &.{ .{ .at = 2.20, .wide = 0.14, .homes = 140 }, .{ .at = 1.95, .wide = 0.10, .homes = 60 } } },
    .{ .from = -0.95, .to = 1.12, .away = 620, .deep = 120, .tall = 46, .seed = 47, .veil = 0.40, .towns = &.{ .{ .at = 0.30, .wide = 0.14, .homes = 130 }, .{ .at = -0.3, .wide = 0.12, .homes = 80 }, .{ .at = 0.90, .wide = 0.13, .homes = 110 } } },
};

const rows: usize = if (assets.mobile) 3 else 11;
const step: f32 = if (assets.mobile) 0.030 else 0.0068;
const haze = [3]f32{ 168, 188, 214 };

var air = [3]f32{ 1.2, 1.32, 1.52 };
var level: f32 = 0;
var made_for: usize = 0;

var made: ?rl.Mesh = null;

const Sheet = struct {
    v: [*]f32,
    n: [*]f32,
    c: [*]u8,
    i: [*]u16,
    vs: usize = 0,
    is: usize = 0,

    fn vertex(s: *Sheet, p: Vec3, normal: Vec3, tone: [3]f32) u16 {
        const at = s.vs;

        s.v[at * 3 ..][0..3].* = .{ p.x, p.y, p.z };
        const n = normal.add(.{ .y = level }).normalize();

        s.n[at * 3 ..][0..3].* = .{ n.x, n.y, n.z };

        for (0..3) |k| s.c[at * 4 + k] = @intFromFloat(std.math.clamp(tone[k] * air[k], 0, 255));

        s.c[at * 4 + 3] = 255;
        s.vs += 1;

        return @intCast(at);
    }

    fn tri(s: *Sheet, a: u16, b: u16, c: u16) void {
        s.i[s.is..][0..3].* = .{ a, b, c };
        s.is += 3;
    }
};

fn blend(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn dice(i: usize, salt: usize) f32 {
    var h: u32 = @truncate(i *% 374761393 +% salt *% 668265263);

    h = (h ^ (h >> 13)) *% 1274126177;

    return @as(f32, @floatFromInt((h ^ (h >> 16)) & 0xffff)) / 65535;
}

fn crest(r: Ridge, a: f32) f32 {
    const u = (a - r.from) / (r.to - r.from);
    const ends = shared.terrain.smooth(0, 0.22, u) * shared.terrain.smooth(0, 0.2, 1 - u);
    const roll = fbm(a * 5.2 + r.seed, r.seed * 1.7);
    const crag = fbm(a * 34 + r.seed * 3, 4.1);

    return r.tall * ends * (0.26 + 0.42 * roll + 1.15 * roll * roll + 0.14 * (crag - 0.45)) + 1.5 * @sqrt(@max(0, ends));
}

fn spot(r: Ridge, a: f32, t: f32) Vec3 {
    const gully = fbm(a * 46 + r.seed, t * 3.1 + r.seed) - 0.47;
    const spit = (fbm(a * 11.0 + r.seed, r.seed) - 0.5) * r.deep * 0.62;
    const away = r.away + r.deep * t + spit + gully * 12 * t;
    const climb = std.math.pow(f32, t, 0.72) * (1 + gully * 0.62 * (1 - t));
    const shore = -1.3 + 1.8 * shared.terrain.smooth(0, 0.15, t);

    return vec(@sin(a) * away, shore + crest(r, a) * climb, @cos(a) * away);
}

fn paint(r: Ridge, a: f32, t: f32) [3]f32 {
    const ravine = fbm(a * 55 + r.seed * 2 - t * 1.4, t * 2 - r.seed);
    const patch = fbm(a * 134 + r.seed * 2, t * 9 - r.seed);
    const scrub = fbm(a * 140 - r.seed, t * 11);
    const dry = blend(.{ 163, 134, 107 }, .{ 108, 92, 83 }, shared.terrain.smooth(0.25, 0.70, patch));
    const brush = shared.terrain.smooth(0.41, 0.57, scrub * 0.65 + ravine * 0.35);
    const land = blend(dry, .{ 68, 74, 64 }, brush * 0.68);
    const shore = blend(.{ 152, 131, 109 }, land, shared.terrain.smooth(0.01, 0.12, t));

    return blend(shore, haze, r.veil * (0.85 + 0.15 * t));
}

fn build() ?rl.Mesh {
    var verts: usize = 0;
    var tris: usize = 0;

    for (ridges) |r| {
        const n: usize = @intFromFloat(@ceil((r.to - r.from) / step));

        verts += (n + 1) * (rows + 1);
        tris += n * rows * 2;

        for (r.towns) |t| {
            const homes = if (assets.mobile) t.homes / 3 else t.homes * 2;

            verts += homes * 6;
            tris += homes * 4;
        }
    }

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(verts);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 12)) orelse return null));
    m.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 8)) orelse return null));
    m.colors = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 4)) orelse return null));
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));

    var s: Sheet = .{ .v = m.vertices, .n = m.normals, .c = m.colors, .i = m.indices };

    for (ridges) |r| {
        const n: usize = @intFromFloat(@ceil((r.to - r.from) / step));
        const first: usize = s.vs;

        for (0..n + 1) |x| {
            const a = r.from + (r.to - r.from) * @as(f32, @floatFromInt(x)) / @as(f32, @floatFromInt(n));

            for (0..rows + 1) |y| {
                const t = @as(f32, @floatFromInt(y)) / @as(f32, @floatFromInt(rows));
                const p = spot(r, a, t);
                const side = spot(r, a + 0.006, t).sub(spot(r, a - 0.006, t));
                const up = spot(r, a, @min(1, t + 0.09)).sub(spot(r, a, @max(0.02, t - 0.09)));
                var normal = side.cross(up).normalize();

                if (normal.y < 0) normal = normal.scale(-1);

                _ = s.vertex(p, normal, paint(r, a, t));
            }
        }

        for (0..n) |x| {
            for (0..rows) |y| {
                const a: u16 = @intCast(first + x * (rows + 1) + y);
                const b: u16 = @intCast(a + rows + 1);

                s.tri(a, b, a + 1);
                s.tri(a + 1, b, b + 1);
            }
        }

        for (r.towns, 0..) |t, k| {
            const homes = if (assets.mobile) t.homes / 3 else t.homes * 2;

            for (0..homes) |h| {
                const u = (dice(h, k * 7 + 1) + dice(h, k * 7 + 2) + dice(h, k * 7 + 3)) / 1.5 - 1;
                const a = t.at + u * t.wide;
                const lone = dice(h, k * 7 + 8) < 0.16;
                const bank = 0.09 + 0.11 * fbm(a * 26, r.seed);
                const up = bank + (if (lone) @as(f32, 0.49) else 0.19) * dice(h, k * 7 + 4) * (1 - @abs(u) * 0.55);
                const at = spot(r, a, up);
                const wide = (1.1 + 1.7 * dice(h, k * 7 + 5) * dice(h, k * 7 + 9) + (if (lone) @as(f32, 0) else 0.3)) * if (assets.mobile) @as(f32, 1.7) else 0.59;
                const tall = (1.9 + 2.3 * dice(h, k * 7 + 6)) * if (assets.mobile) @as(f32, 1) else 0.58;
                const out = vec(-@sin(a), 0, -@cos(a));
                const along = vec(@cos(a), 0, -@sin(a));
                const lit = out.add(.{ .y = 2.6 }).normalize();
                const base = at.add(.{ .y = -4 });
                const worn = 0.8 + 0.2 * dice(h, k * 7 + 10);
                const bright = @min(1, (air[0] + air[1] + air[2]) / 3.2);
                const wall = blend(.{ 255 * worn / air[0] * bright, 250 * worn / air[1] * bright, 244 * worn / air[2] * bright }, haze, r.veil * 0.12);
                const lid = blend(wall, .{ 222, 207, 183 }, 0.55);
                const shade = blend(wall, .{ 84, 81, 74 }, 0.58);
                const top = at.add(.{ .y = tall });
                const q = [4]u16{
                    s.vertex(base.sub(along.scale(wide)), lit, shade),
                    s.vertex(base.add(along.scale(wide)), lit, shade),
                    s.vertex(top.add(along.scale(wide)), lit, wall),
                    s.vertex(top.sub(along.scale(wide)), lit, wall),
                };
                const back = top.sub(out.scale(wide * 2)).add(.{ .y = 0.2 });
                const c = s.vertex(back.add(along.scale(wide)), .{ .y = 1 }, lid);
                const d = s.vertex(back.sub(along.scale(wide)), .{ .y = 1 }, lid);

                s.tri(q[0], q[1], q[2]);
                s.tri(q[0], q[2], q[3]);
                s.tri(q[3], q[2], c);
                s.tri(q[3], c, d);
            }
        }
    }

    @memset(m.texcoords[0 .. verts * 2], 0);
    rl.UploadMesh(&m, false);

    return m;
}

pub fn draw(r: *gfx.Renderer) void {
    if (shared.terrain.current != .islands or r.phase == .shadow) return;

    const mood: usize = if (r.environment.night > 0) 4 else if (r.environment.rain > 0) 3 else if (r.environment.sunset > 0) 2 else if (r.environment.id == .midday) 1 else 5;

    if (made != null and made_for != mood) {
        rl.UnloadMesh(made.?);
        made = null;
    }

    if (made == null) {
        air = switch (mood) {
            1 => .{ 1.2, 1.32, 1.52 },
            2 => .{ 0.60, 0.56, 0.74 },
            3 => .{ 0.44, 0.50, 0.57 },
            4 => .{ 0.27, 0.30, 0.36 },
            else => .{ 0.70, 0.78, 0.90 },
        };
        level = if (mood == 1) 0.38 else 6;
        made = build();
        made_for = mood;
    }

    const m = made orelse return;

    rlgl.rlDisableBackfaceCulling();
    r.draw(m, mesh.identity, false);
    rlgl.rlEnableBackfaceCulling();
}
