const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const parts = @import("battle_parts.zig");
const t = @import("battle_fjord_timber.zig");
const ledger = @import("battle_fjord_ledger.zig");

const Vec3 = api.Vec3;
const vec = api.vec;

pub const Coat = struct {
    layer: u8 = 1,
    color: [3]f32,
    fine: bool = false,
    near: bool = true,
    far: bool = false,
};

pub const cloth: u8 = 23;
pub const board: u8 = 17;
pub const bark: u8 = 29;
pub const grain: u8 = 11;
pub const painted: u8 = 15;
pub const plate: u8 = 27;
pub const drifted: u8 = 21;
pub const smooth: u8 = 1;
pub const cast: u8 = 5;
pub const block: u8 = 14;
pub const glass: u8 = 9;

pub fn num(i: usize) f32 {
    return @floatFromInt(i);
}

pub fn paint(layer: u8, color: [3]f32) Coat {
    return .{ .layer = layer, .color = color };
}

pub fn seen(c: Coat) Coat {
    var out = c;

    out.far = true;

    return out;
}

pub fn small(c: Coat) Coat {
    var out = c;

    out.fine = true;
    out.far = false;

    return out;
}

pub fn distantOnly(c: Coat) Coat {
    var out = c;

    out.near = false;
    out.far = true;

    return out;
}

pub fn shaded(c: Coat, k: f32) Coat {
    var out = c;

    for (&out.color) |*v| v.* *= k;

    return out;
}

pub fn skin(q: [4]Vec3, n: [4]Vec3, tones: [4][3]f32, c: Coat) void {
    var s: parts.Skin = .{ .q = q, .n = undefined, .c = undefined, .layer = c.layer, .fine = c.fine, .near = c.near, .far = c.far };

    for (0..4) |i| {
        s.n[i] = .{ pack(n[i].x), pack(n[i].y), pack(n[i].z) };

        for (0..3) |k| s.c[i][k] = @intFromFloat(std.math.clamp(tones[i][k], 0, 255));
    }

    parts.cover(s);
}

fn pack(v: f32) i8 {
    return @intFromFloat(std.math.clamp(v, -1, 1) * 127);
}

pub fn flat(q: [4]Vec3, away: Vec3, c: Coat) void {
    var n = q[2].sub(q[0]).cross(q[3].sub(q[1]));

    if (n.length() < 1e-6) return;

    n = n.normalize();

    if (n.dot(away) < 0) n = n.neg();

    skin(q, @splat(n), @splat(c.color), c);
}

pub fn twoSided(q: [4]Vec3, c: Coat) void {
    const n = q[2].sub(q[0]).cross(q[3].sub(q[1]));

    flat(q, n, c);
    flat(q, n.neg(), shaded(c, 0.72));
}

fn cross2(axis: Vec3) [2]Vec3 {
    const up: Vec3 = if (@abs(axis.y) > 0.8) .{ .x = 1 } else .{ .y = 1 };
    const u = up.cross(axis).normalize();

    return .{ u, axis.cross(u) };
}

pub fn tube(comptime sides: usize, a: Vec3, b: Vec3, ra: f32, rb: f32, c: Coat) void {
    tubeEnds(sides, a, b, ra, rb, c, c.color);
}

pub fn tubeEnds(comptime sides: usize, a: Vec3, b: Vec3, ra: f32, rb: f32, c: Coat, foot: [3]f32) void {
    const axis = b.sub(a).normalize();
    const e = cross2(axis);

    for (0..sides) |i| {
        const w0 = std.math.tau * (num(i) + 0.5) / sides;
        const w1 = std.math.tau * (num(i + 1) + 0.5) / sides;
        const n0 = e[0].scale(@cos(w0)).add(e[1].scale(@sin(w0)));
        const n1 = e[0].scale(@cos(w1)).add(e[1].scale(@sin(w1)));

        skin(.{ a.add(n0.scale(ra)), a.add(n1.scale(ra)), b.add(n1.scale(rb)), b.add(n0.scale(rb)) }, .{ n0, n1, n1, n0 }, .{ foot, foot, c.color, c.color }, c);
    }
}

pub fn disc(comptime sides: usize, at: Vec3, away: Vec3, r: f32, c: Coat) void {
    const axis = away.normalize();
    const e = cross2(axis);
    var i: usize = 0;

    while (i < sides) : (i += 2) {
        var q: [4]Vec3 = .{ at, at, at, at };

        for (1..4) |k| {
            const w = std.math.tau * (num(@min(i + k - 1, sides)) + 0.5) / sides;

            q[k] = at.add(e[0].scale(@cos(w) * r)).add(e[1].scale(@sin(w) * r));
        }

        skin(q, @splat(axis), @splat(c.color), c);
    }
}

pub fn rod(a: Vec3, b: Vec3, r: f32, c: Coat) void {
    tube(4, a, b, r, r, c);
}

pub fn lathe(comptime sides: usize, x: f32, y: f32, z: f32, profile: []const [2]f32, c: Coat) void {
    for (profile[1..], profile[0 .. profile.len - 1]) |hi, lo| {
        const run = vec(hi[1] - lo[1], lo[0] - hi[0], 0).normalize();

        for (0..sides) |i| {
            const w0 = std.math.tau * num(i) / sides;
            const w1 = std.math.tau * num(i + 1) / sides;
            const d0 = vec(@cos(w0), 0, @sin(w0));
            const d1 = vec(@cos(w1), 0, @sin(w1));
            const n0 = vec(d0.x * run.x, run.y, d0.z * run.x);
            const n1 = vec(d1.x * run.x, run.y, d1.z * run.x);

            skin(.{
                vec(x + d0.x * lo[0], y + lo[1], z + d0.z * lo[0]),
                vec(x + d1.x * lo[0], y + lo[1], z + d1.z * lo[0]),
                vec(x + d1.x * hi[0], y + hi[1], z + d1.z * hi[0]),
                vec(x + d0.x * hi[0], y + hi[1], z + d0.z * hi[0]),
            }, .{ n0, n1, n1, n0 }, @splat(c.color), c);
        }
    }
}

pub fn Grid(comptime rows: usize, comptime cols: usize) type {
    return struct {
        p: [rows][cols]Vec3 = undefined,
        c: [rows][cols][3]f32 = undefined,
        hole: [rows][cols]bool = @splat(@splat(false)),

        const Self = @This();

        fn normal(g: *const Self, r: usize, k: usize) Vec3 {
            const along = g.p[@min(r + 1, rows - 1)][k].sub(g.p[r -| 1][k]);
            const across = g.p[r][@min(k + 1, cols - 1)].sub(g.p[r][k -| 1]);
            const n = along.cross(across);

            return if (n.length() < 1e-6) vec(0, 1, 0) else n.normalize();
        }

        pub fn lay(g: *const Self, away: ?Vec3, step: usize, c: Coat) void {
            var facing: f32 = 0;

            for (0..rows) |r| {
                var mid = vec(0, 0, 0);

                for (g.p[r]) |p| mid = mid.add(p.scale(1.0 / @as(f32, cols)));
                for (0..cols) |k| facing += g.normal(r, k).dot(away orelse g.p[r][k].sub(mid));
            }

            const side: f32 = if (facing < 0) -1 else 1;
            var r: usize = 0;

            while (r + 1 < rows) : (r += step) {
                var k: usize = 0;

                while (k + 1 < cols) : (k += step) {
                    if (g.hole[r][k]) continue;

                    const r1 = @min(r + step, rows - 1);
                    const k1 = @min(k + step, cols - 1);
                    const at = [4][2]usize{ .{ r, k }, .{ r, k1 }, .{ r1, k1 }, .{ r1, k } };
                    var q: [4]Vec3 = undefined;
                    var n: [4]Vec3 = undefined;
                    var tones: [4][3]f32 = undefined;

                    for (at, 0..) |i, j| {
                        q[j] = g.p[i[0]][i[1]];
                        n[j] = g.normal(i[0], i[1]).scale(side);
                        tones[j] = g.c[i[0]][i[1]];
                    }

                    skin(q, n, tones, c);
                }
            }
        }
    };
}

pub const Pose = struct {
    at: Vec3,
    x: Vec3 = .{ .x = 1 },
    y: Vec3 = .{ .y = 1 },
    z: Vec3 = .{ .z = 1 },

    pub fn turned(at: Vec3, yaw: f32, pitch: f32, heel: f32) Pose {
        const fwd = vec(@sin(yaw) * @cos(pitch), @sin(pitch), @cos(yaw) * @cos(pitch));
        const flank = vec(@cos(yaw), 0, -@sin(yaw));
        const up = fwd.cross(flank);

        return .{
            .at = at,
            .z = fwd,
            .x = flank.scale(@cos(heel)).add(up.scale(@sin(heel))),
            .y = up.scale(@cos(heel)).sub(flank.scale(@sin(heel))),
        };
    }

    pub fn put(p: Pose, a: [3]f32) Vec3 {
        return p.at.add(p.x.scale(a[0])).add(p.y.scale(a[1])).add(p.z.scale(a[2]));
    }

    pub fn box(p: Pose, a: [3]f32, b: [3]f32, c: Coat) void {
        const q = [8]Vec3{
            p.put(.{ a[0], a[1], a[2] }), p.put(.{ b[0], a[1], a[2] }), p.put(.{ b[0], a[1], b[2] }), p.put(.{ a[0], a[1], b[2] }),
            p.put(.{ a[0], b[1], a[2] }), p.put(.{ b[0], b[1], a[2] }), p.put(.{ b[0], b[1], b[2] }), p.put(.{ a[0], b[1], b[2] }),
        };

        flat(.{ q[4], q[5], q[6], q[7] }, p.y, c);
        flat(.{ q[0], q[1], q[5], q[4] }, p.z.neg(), c);
        flat(.{ q[3], q[2], q[6], q[7] }, p.z, c);
        flat(.{ q[0], q[3], q[7], q[4] }, p.x.neg(), c);
        flat(.{ q[1], q[2], q[6], q[5] }, p.x, c);
    }

    pub fn beam(p: Pose, a: [3]f32, b: [3]f32, r: f32, c: Coat) void {
        rod(p.put(a), p.put(b), r, c);
    }
};

pub fn mass(x0: f32, y0: f32, z0: f32, x1: f32, y1: f32, z1: f32) void {
    parts.add(.{ .shape = .mass, .min = vec(x0, y0, z0), .max = vec(x1, y1, z1), .mat = .stone, .color = t.concrete });
}

pub fn ramp(x0: f32, y0: f32, z0: f32, x1: f32, y1: f32, z1: f32, rise: api.geom.Rise) void {
    parts.add(.{ .shape = .hidden, .rise = rise, .min = vec(x0, y0, z0), .max = vec(x1, y1, z1), .mat = .stone, .color = t.concrete });
}

pub fn jag(i: usize, salt: u32) f32 {
    var h: u32 = @as(u32, @truncate(i)) *% 0x9e3779b1 ^ salt *% 0x85ebca77;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

pub fn spot(x: f32, z: f32, salt: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x * 8));
    const iz: i32 = @intFromFloat(@floor(z * 8));

    return jag(@as(u32, @bitCast(ix)) *% 73856093 ^ @as(u32, @bitCast(iz)) *% 19349663, salt);
}

pub fn bank(a: [2]f32, b: [2]f32, tall: f32, wide: f32, solid: bool) void {
    const cols = 6;
    const rows = 7;
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];
    const long = @sqrt(dx * dx + dz * dz);
    const side = [2]f32{ -dz / long, dx / long };
    const across = [cols]f32{ -1.35, -0.74, -0.24, 0.2, 0.7, 1.5 };
    const rise = [cols]f32{ -0.1, 0.46, 0.96, 1, 0.42, -0.1 };
    var g: Grid(rows, cols) = .{};
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .bank = .{ .a = a, .b = b, .tall = tall, .wide = wide } });

    for (0..rows) |r| {
        const s = num(r) / (rows - 1);
        const taper = ([rows]f32{ 0.02, 0.46, 0.84, 1, 0.92, 0.55, 0.02 })[r] * (0.82 + 0.3 * spot(a[0] + dx * s, a[1] + dz * s, 5));
        const sway = 0.35 * wide * (spot(a[0] + dx * s, a[1] + dz * s, 9) - 0.5);

        for (0..cols) |k| {
            const o = across[k] * wide * (0.45 + 0.55 * taper) + sway;
            const x = a[0] + dx * s + side[0] * o;
            const z = a[1] + dz * s + side[1] * o;
            const lift = rise[k] * tall * taper;

            g.p[r][k] = vec(x, land.height(x, z) + lift, z);
            g.c[r][k] = api.mix3(t.snow_edge, t.snow, api.terrain.smooth(-0.1, 0.8, rise[k] * taper) * (0.86 + 0.14 * spot(x, z, 3)));
        }
    }

    g.lay(vec(0, 1, 0), 1, paint(drifted, t.snow));

    if (!solid) return;

    const n: usize = @max(1, @as(usize, @intFromFloat(@round(long / 1.4))));

    for (0..n) |i| {
        const s = (num(i) + 0.5) / num(n);
        const x = a[0] + dx * s;
        const z = a[1] + dz * s;
        const y = land.height(x, z);
        const w = wide * 0.52;

        if (s * long < 1.2 or (1 - s) * long < 1.2) continue;

        mass(x - @max(w, 0.7), y - 0.5, z - @max(w, 0.7), x + @max(w, 0.7), y + tall * 0.9, z + @max(w, 0.7));
    }
}

pub fn drift(f: parts.Frame, x0: f32, x1: f32, wall: f32, out: f32, tall: f32) void {
    const rows = 6;
    var g: Grid(rows, 4) = .{};

    for (0..rows) |r| {
        const s = num(r) / (rows - 1);
        const x = x0 + (x1 - x0) * s;
        const wane = @sin(std.math.pi * (0.08 + 0.84 * s)) * (0.65 + 0.35 * jag(r * 7 + @as(usize, @intFromFloat(@abs(f.x) * 3)), 21));
        const reach = [4]f32{ 0, 0.22, 0.6, 1 };
        const lift = [4]f32{ 1, 0.72, 0.26, -0.06 };

        for (0..4) |k| {
            var p = f.at(x, 0, wall + out * reach[k] * (0.5 + 0.5 * wane));

            p.y = land.height(p.x, p.z) + @max(-0.08, lift[k] * tall * wane);
            g.p[r][k] = p;
            g.c[r][k] = api.mix3(t.snow, .{ 182, 199, 220 }, if (k == 0) 0.5 else 0.1);
        }
    }

    g.lay(vec(0, 1, 0), 1, paint(drifted, t.snow));
}

pub fn icicles(a: Vec3, b: Vec3, salt: usize) void {
    const long = b.sub(a).length();
    const n: usize = @intFromFloat(@min(16, long * 1.5));

    for (0..n) |i| {
        if (jag(i + salt, 31) < 0.3) continue;

        const p = a.lerp(b, (num(i) + 0.2 + 0.6 * jag(i + salt, 33)) / num(n));
        const drop = 0.14 + 0.5 * jag(i + salt, 35) * jag(i + salt, 36);

        tube(3, p, p.sub(vec(0, drop, 0)), 0.035 + drop * 0.05, 0.004, small(paint(smooth, .{ 186, 214, 232 })));
    }
}

fn shard(pose: Pose, k: f32, salt: usize, tone: [3]f32) void {
    var q: [8]Vec3 = undefined;

    for (0..8) |i| {
        const x: f32 = if (i % 4 == 0 or i % 4 == 3) -1 else 1;
        const z: f32 = if (i % 4 < 2) -1 else 1;
        const up = i >= 4;
        const w: f32 = if (up) 0.62 else 1;

        q[i] = pose.put(.{
            x * k * w * (0.36 + 0.44 * jag(salt * 9 + i, 57)),
            if (up) k * (0.42 + 0.72 * jag(salt * 9 + i, 58)) else -0.4 * k,
            z * k * w * (0.24 + 0.4 * jag(salt * 9 + i, 59)),
        });
    }

    const mid = pose.put(.{ 0, 0.2 * k, 0 });
    const faces = [5][4]usize{ .{ 0, 1, 5, 4 }, .{ 1, 2, 6, 5 }, .{ 2, 3, 7, 6 }, .{ 3, 0, 4, 7 }, .{ 4, 5, 6, 7 } };

    for (faces, 0..) |f, i| {
        const p = [4]Vec3{ q[f[0]], q[f[1]], q[f[2]], q[f[3]] };
        const away = p[0].lerp(p[2], 0.5).sub(mid);
        var n = p[2].sub(p[0]).cross(p[3].sub(p[1])).normalize();

        if (n.dot(away) < 0) n = n.neg();

        if (i == 4) {
            skin(p, @splat(n), @splat(t.snow), paint(drifted, t.snow));
            continue;
        }

        const low = shaded(paint(1, tone), 0.78 + 0.1 * jag(salt + i, 60)).color;
        const high = api.mix3(tone, .{ 206, 222, 232 }, 0.35 + 0.4 * jag(salt + i, 61));

        skin(p, .{ n, n, n.add(vec(0, 0.4, 0)).normalize(), n.add(vec(0, 0.4, 0)).normalize() }, .{ low, low, high, high }, paint(smooth, tone));
    }
}

pub fn iceBlock(x: f32, z: f32, size: f32, salt: usize) void {
    const y = land.height(x, z);
    const n = 3 + @as(usize, @intFromFloat(2.99 * jag(salt, 41)));
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .floe = .{ .at = vec(x, y, z), .size = size, .salt = salt } });

    for (0..n) |i| {
        const w = num(i) * 2.4 + jag(salt + i, 43);
        const r = if (i == 0) 0 else size * (0.45 + 0.5 * jag(salt + i, 45));
        const k = size * (if (i == 0) @as(f32, 1.25) else 0.55 + 0.5 * jag(salt + i, 47));
        const pose = Pose.turned(vec(x + @cos(w) * r, y - 0.1 * k, z + @sin(w) * r), w * 1.7, 0.5 - 1.0 * jag(salt + i, 49), 0.45 - 0.9 * jag(salt + i, 51));

        shard(pose, k, salt * 5 + i, api.mix3(.{ 138, 170, 188 }, .{ 168, 194, 208 }, jag(salt + i, 53)));
    }

    mass(x - size * 0.55, y - 0.4, z - size * 0.55, x + size * 0.55, y + size * 0.95, z + size * 0.55);
}

pub fn logPile(x: f32, z: f32, along_x: bool, layers: usize, wide: usize, long: f32) void {
    const reach = long * 0.45;
    const dx = if (along_x) reach else 0;
    const dz = if (along_x) 0 else reach;
    const rest = @min(land.height(x, z), @min(land.height(x - dx, z - dz), land.height(x + dx, z + dz)));
    const f: parts.Frame = .{ .x = x, .z = z, .y = rest - 0.1, .q = if (along_x) 0 else 1 };
    const r: f32 = 0.36;
    const span = num(wide) * r * 2;

    parts.owner += 1;
    t.claim(x, z, f.q, long + 1, span + 1.6);

    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .logs = .{ .f = f, .layers = layers, .wide = wide, .long = long } });

    for (0..layers) |k| {
        const n = wide - k;

        for (0..n) |i| {
            const salt = k * 31 + i * 7 + @as(usize, @intFromFloat(@abs(x) + @abs(z)));
            const g = r * (0.82 + 0.3 * jag(salt, 61));
            const c = (num(i) - num(n - 1) / 2) * r * 2.02;
            const y = r + num(k) * r * 1.74;
            const a = f.at(-long / 2 + 0.7 * jag(salt, 63), y, c);
            const b = f.at(long / 2 - 0.7 * jag(salt, 65), y, c);
            const tone = api.mix3(.{ 74, 62, 52 }, .{ 112, 92, 72 }, jag(salt, 67));
            const cut = api.mix3(.{ 172, 138, 96 }, .{ 196, 168, 124 }, jag(salt, 69));

            tube(7, a, b, g, g * 0.93, paint(bark, tone));
            disc(7, a, a.sub(b), g * 0.97, paint(grain, cut));
            disc(7, b, b.sub(a), g * 0.9, paint(grain, shaded(paint(1, cut), 0.94).color));
        }
    }

    const top = r + num(layers - 1) * r * 1.74 + r * 0.7;
    const half = num(wide - layers + 1) * r;
    var g: Grid(5, 4) = .{};

    for (0..5) |i| {
        for (0..4) |k| {
            const s = num(k) / 3 * 2 - 1;

            g.p[i][k] = f.at((num(i) / 4 - 0.5) * (long - 2), top + 0.42 * (1 - s * s) * (0.7 + 0.4 * jag(i, 71)) - 0.16 * @abs(s), s * (half + 0.1));
            g.c[i][k] = t.snow;
        }
    }

    g.lay(vec(0, 1, 0), 1, paint(drifted, t.snow));

    const lo = f.span(.{ -long / 2, 0, -span / 2 }, .{ long / 2, top, span / 2 });

    mass(lo[0].x, lo[0].y - 0.4, lo[0].z, lo[1].x, lo[1].y, lo[1].z);

    const far: Coat = distantOnly(paint(bark, .{ 98, 82, 66 }));
    const h0 = f.at(-long / 2, 0, -span / 2);
    const h1 = f.at(long / 2, 0, -span / 2);
    const h2 = f.at(long / 2, 0, span / 2);
    const h3 = f.at(-long / 2, 0, span / 2);
    const top0 = f.at(-long / 2, top, -half);
    const top1 = f.at(long / 2, top, -half);
    const top2 = f.at(long / 2, top, half);
    const top3 = f.at(-long / 2, top, half);

    flat(.{ h0, h1, top1, top0 }, h0.sub(h3), far);
    flat(.{ h3, h2, top2, top3 }, h3.sub(h0), far);
    flat(.{ h0, h3, top3, top0 }, h0.sub(h1), distantOnly(paint(grain, .{ 160, 130, 94 })));
    flat(.{ h1, h2, top2, top1 }, h1.sub(h0), distantOnly(paint(grain, .{ 160, 130, 94 })));
    flat(.{ top0, top1, top2, top3 }, vec(0, 1, 0), distantOnly(paint(drifted, t.snow)));
}

pub fn boat(x: f32, z: f32, yaw: f32, keel_up: bool, tone: [3]f32) void {
    const rows = 9;
    const cols = 7;
    const long: f32 = 5.4;
    const y = land.height(x, z);
    const pose = Pose.turned(vec(x, y + if (keel_up) @as(f32, 0.86) else 0.06, z), yaw, 0, if (keel_up) 0 else 0.16);
    var g: Grid(rows, cols) = .{};
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .boat = .{ .at = pose.at, .yaw = yaw, .keel_up = keel_up, .tone = tone } });

    for (0..rows) |r| {
        const s = num(r) / (rows - 1);
        const beam = 0.92 * @sqrt(@max(0.0001, 1 - std.math.pow(f32, @abs(s * 2 - 0.86) / 1.16, 2.6)));
        const sheer = 0.62 + 0.34 * (s * 2 - 0.8) * (s * 2 - 0.8);
        const rocker = 0.10 * (s * 2 - 1) * (s * 2 - 1);

        for (0..cols) |k| {
            const a = (num(k) / (cols - 1) * 2 - 1);
            const o = beam * std.math.sign(a) * std.math.pow(f32, @abs(a), 0.62);
            const h = rocker + (sheer - rocker) * std.math.pow(f32, @abs(a), 2.2);
            const flip: f32 = if (keel_up) -1 else 1;

            g.p[r][k] = pose.put(.{ o, h * flip, (s - 0.5) * long });
            g.c[r][k] = if (@abs(a) > 0.8) .{ 178, 172, 158 } else tone;
        }
    }

    const down = vec(0, if (keel_up) 1 else -1, 0);

    g.lay(down, 1, paint(4, tone));

    if (keel_up) {
        pose.box(.{ -0.05, -0.02, -long * 0.46 }, .{ 0.05, 0.08, long * 0.44 }, small(paint(4, .{ 92, 74, 58 })));
        pose.box(.{ -0.9, -0.86, -1.5 }, .{ 0.9, -0.72, -1.3 }, paint(grain, t.grey_wood));
        pose.box(.{ -0.9, -0.86, 1.2 }, .{ 0.9, -0.72, 1.4 }, paint(grain, t.grey_wood));
    } else {
        for (&g.c) |*row| {
            for (row) |*c| c.* = .{ 118, 98, 76 };
        }

        g.lay(vec(0, 1, 0), 1, paint(4, .{ 118, 98, 76 }));

        for ([_]f32{ -1.3, 0.1, 1.4 }) |o| pose.box(.{ -0.78, 0.4, o - 0.14 }, .{ 0.78, 0.45, o + 0.14 }, paint(4, .{ 150, 126, 94 }));
    }

    const c = @abs(@cos(yaw));
    const s = @abs(@sin(yaw));
    const hx = 0.8 * c + long * 0.42 * s;
    const hz = 0.8 * s + long * 0.42 * c;

    mass(x - hx, y - 0.3, z - hz, x + hx, y + 0.84, z + hz);
}

pub fn tent(x: f32, z: f32, q: u2, tone: [3]f32, place: u8) void {
    const rows = 7;
    const cols = 9;
    const wide: f32 = 2.3;
    const tall: f32 = 2.35;
    const long: f32 = 6.2;
    const f = t.stand(x, z, q, 5, 7);
    var g: Grid(rows, cols) = .{};
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .tent = .{ .f = f, .tone = tone } });

    for (0..rows) |r| {
        const s = num(r) / (rows - 1);
        const hoop: f32 = if (r % 2 == 0) 1 else 0.955;
        const pinch = if (r == rows - 1) @as(f32, 0.93) else hoop;

        for (0..cols) |k| {
            const w = std.math.pi * num(k) / (cols - 1);

            g.p[r][k] = f.at(@cos(w) * wide * pinch, @sin(w) * tall * pinch - 0.05, (s - 0.5) * long);
            g.c[r][k] = shaded(paint(1, tone), if (r % 2 == 0) 0.78 else 1.04).color;
        }
    }

    g.lay(null, 1, seen(paint(cloth, tone)));

    for (&g.c) |*row| {
        for (row) |*c| c.* = shaded(paint(1, tone), 0.62).color;
    }

    g.lay(vec(0, -1, 0), 1, paint(cloth, tone));

    const rear = -long / 2;

    for (0..4) |k| {
        const a = std.math.pi * num(k * 2) / (cols - 1);
        const b = std.math.pi * num(k * 2 + 1) / (cols - 1);
        const c = std.math.pi * num(k * 2 + 2) / (cols - 1);

        flat(.{ f.at(0, 0, rear), f.at(@cos(a) * wide, @sin(a) * tall, rear), f.at(@cos(b) * wide, @sin(b) * tall, rear), f.at(@cos(c) * wide, @sin(c) * tall, rear) }, f.at(0, 0, -1).sub(f.at(0, 0, 0)), seen(paint(cloth, tone)));
    }

    for ([_]f32{ -1, 1 }) |k| {
        const front = long / 2;

        twoSided(.{ f.at(k * wide * 0.93, 0, front), f.at(k * wide * 0.38, 0, front + 0.28), f.at(k * wide * 0.3, tall * 0.86, front), f.at(k * wide * 0.72, tall * 0.62, front) }, paint(cloth, shaded(paint(1, tone), 0.9).color));
        drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% if (k < 0) @as(u2, 3) else 1 }, -long / 2 - 0.2, long / 2, wide - 0.25, 0.9, 0.55);

        for ([_]f32{ -2.6, 0, 2.6 }) |o| rod(f.at(k * wide * 0.75, tall * 0.66, o), f.at(k * (wide + 1.5), 0, o), 0.012, small(paint(smooth, .{ 206, 204, 190 })));
    }

    const side = f.span(.{ -wide, -0.3, -long / 2 }, .{ -wide + 0.5, 1.5, long / 2 });
    const other = f.span(.{ wide - 0.5, -0.3, -long / 2 }, .{ wide, 1.5, long / 2 });
    const back = f.span(.{ -wide, -0.3, -long / 2 }, .{ wide, 2, -long / 2 + 0.2 });

    for ([_][2]Vec3{ side, other, back }) |m| mass(m[0].x, m[0].y, m[0].z, m[1].x, m[1].y, m[1].z);

    parts.craft = before;
    f.put(.{ -wide + 0.2, -0.4, -long / 2 }, .{ wide - 0.2, 0.05, long / 2 }, .floor, t.grey_wood, .{});
    f.drop(0, 0.1, -1.6, place);
}
