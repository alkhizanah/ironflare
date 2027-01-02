const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Basis = mesh.Basis;
const smooth = shared.terrain.smooth;
const amphibious = shared.vehicle.amphibious;

const girth: f32 = 1.95;
const tuck: f32 = 0.5;
const tight: f32 = 0.95;
pub const covered: f32 = 0.985;

const profile = [_][2]f32{ .{ 0, 1 }, .{ 0.3, 0.995 }, .{ 0.55, 0.975 }, .{ 0.75, 0.925 }, .{ 0.89, 0.845 }, .{ 0.97, 0.74 }, .{ 1, 0.62 }, .{ 0.975, 0.52 }, .{ 0.915, 0.465 }, .{ 0.885, 0.44 }, .{ 0.93, 0.415 }, .{ 0.95, 0.3 }, .{ 0.905, 0.2 }, .{ 0.92, 0.11 }, .{ 0.925, 0 } };
const shades = [_][3]u8{ .{ 30, 30, 31 }, .{ 32, 32, 33 }, .{ 36, 36, 36 }, .{ 42, 41, 40 }, .{ 47, 46, 44 }, .{ 50, 49, 47 }, .{ 46, 45, 44 }, .{ 36, 36, 36 }, .{ 20, 20, 21 }, .{ 15, 15, 16 }, .{ 62, 64, 67 }, .{ 74, 77, 81 }, .{ 52, 54, 57 }, .{ 82, 85, 89 }, .{ 88, 91, 95 } };
const coarse = [_]usize{ 0, 2, 4, 6, 8, 10, 14 };

pub const Rig = struct {
    near: rl.Model,
    far: rl.Model,

    pub fn init() Rig {
        return .{
            .near = rl.LoadModelFromMesh(tyre(if (assets.mobile) 20 else 40, if (assets.mobile) 11 else 20, false)),
            .far = rl.LoadModelFromMesh(tyre(14, 0, true)),
        };
    }

    pub fn unload(self: Rig) void {
        rl.UnloadModel(self.near);
        rl.UnloadModel(self.far);
    }

    pub fn draw(self: *const Rig, r: *gfx.Renderer, tyres: []const rl.Matrix, close: bool) void {
        if (tyres.len == 0) return;

        r.setSurface(.{ .roughness = 0.92 });
        r.drawInstanced(if (close) self.near else self.far, tyres, false);
    }
};

fn spoke(x: f32, radius: f32, turn: f32) Vec3 {
    return vec(x, @cos(turn) * radius, @sin(turn) * radius);
}

fn slope(points: []const usize, i: usize, side: f32, turn: f32) Vec3 {
    const a = profile[points[if (i == 0) 0 else i - 1]];
    const b = profile[points[@min(i + 1, points.len - 1)]];
    const along = [2]f32{ b[0] - a[0], b[1] - a[1] };

    if (i == 0) return spoke(0, 1, turn);
    if (i == points.len - 1) return vec(side, 0, 0);

    return spoke(-along[1] * side, along[0], turn).normalize();
}

fn tyre(around: usize, lugs: usize, simple: bool) rl.Mesh {
    var b: mesh.Builder = .{};
    var every: [profile.len]usize = undefined;

    for (&every, 0..) |*e, i| e.* = i;

    const points: []const usize = if (simple) &coarse else &every;
    const arc = std.math.tau / @as(f32, @floatFromInt(around));

    for ([_]f32{ -1, 1 }) |side| {
        for (0..points.len - 1) |i| {
            const a = profile[points[i]];
            const c = profile[points[i + 1]];
            const tones = [2][3]u8{ shades[points[i]], shades[points[i + 1]] };

            for (0..around) |k| {
                const t0 = arc * @as(f32, @floatFromInt(k));
                const t1 = t0 + arc;
                const p = [4]Vec3{ spoke(a[0] * side, a[1], t0), spoke(c[0] * side, c[1], t0), spoke(c[0] * side, c[1], t1), spoke(a[0] * side, a[1], t1) };
                const n = [4]Vec3{ slope(points, i, side, t0), slope(points, i + 1, side, t0), slope(points, i + 1, side, t1), slope(points, i, side, t1) };

                facing(&b, .{ p[0], p[1], p[2] }, .{ n[0], n[1], n[2] }, .{ tones[0], tones[1], tones[1] });
                if (c[1] > 0 and a[1] > 0) facing(&b, .{ p[0], p[2], p[3] }, .{ n[0], n[2], n[3] }, .{ tones[0], tones[1], tones[0] });
            }
        }

        for (0..lugs) |k| {
            const half: f32 = if (side > 0) 0.5 else 0;

            lug(&b, side, (@as(f32, @floatFromInt(k)) + half) * std.math.tau / @as(f32, @floatFromInt(lugs)), std.math.tau / @as(f32, @floatFromInt(lugs)) * 0.25);
        }

        if (!simple) for (0..8) |k| {
            const t = std.math.tau * @as(f32, @floatFromInt(k)) / 8;

            b.style.color = .{ 118, 121, 125 };
            b.cylinder(spoke(side * 0.91, 0.255, t), spoke(side * 0.965, 0.255, t), 0.022, 5, true);
        };
    }

    return b.finish();
}

fn facing(b: *mesh.Builder, p: [3]Vec3, n: [3]Vec3, c: [3][3]u8) void {
    const face = p[1].sub(p[0]).cross(p[2].sub(p[0]));

    if (face.dot(n[0].add(n[1]).add(n[2])) >= 0) return b.woundTri(p, n, c);

    b.woundTri(.{ p[0], p[2], p[1] }, .{ n[0], n[2], n[1] }, .{ c[0], c[2], c[1] });
}

fn lug(b: *mesh.Builder, side: f32, turn: f32, half: f32) void {
    const rows = [_]struct { x: f32, base: f32, tall: f32, wide: f32, sweep: f32 }{
        .{ .x = 0.02, .base = 0.985, .tall = 0.05, .wide = 0.8, .sweep = 0.16 },
        .{ .x = 0.4, .base = 0.975, .tall = 0.06, .wide = 1, .sweep = 0.06 },
        .{ .x = 0.72, .base = 0.92, .tall = 0.065, .wide = 1.05, .sweep = 0 },
        .{ .x = 0.96, .base = 0.765, .tall = 0.055, .wide = 1.1, .sweep = 0 },
        .{ .x = 1.0, .base = 0.64, .tall = 0.0, .wide = 1.0, .sweep = 0 },
    };
    const top = [3]u8{ 50, 50, 49 };
    const foot = [3]u8{ 24, 24, 25 };

    for (rows[0 .. rows.len - 1], rows[1..]) |a, c| {
        var low: [2][2]Vec3 = undefined;
        var high: [2][2]Vec3 = undefined;

        for ([_]@TypeOf(a){ a, c }, 0..) |row, i| {
            for ([_]f32{ -1, 1 }, 0..) |edge, j| {
                const t = turn + row.sweep + edge * half * row.wide;
                const out = row.tall * smooth(0.9, 0.7, row.x);

                low[i][j] = spoke(row.x * side * 0.97, row.base - 0.02, t);
                high[i][j] = spoke((row.x + (row.tall - out) * 0.9) * side, row.base + @max(out, row.tall * 0.35), turn + row.sweep + edge * half * row.wide * 0.8);
            }
        }

        const mid = high[0][0].add(high[1][1]).scale(0.5);

        b.shadedQuad(.{ high[0][0], high[1][0], high[1][1], high[0][1] }, @splat(vec(0, mid.y, mid.z).normalize().add(vec(side * mid.x * mid.x * side * side, 0, 0)).normalize()), @splat(top), mid);

        for (0..2) |j| {
            const face = high[0][j].sub(high[0][1 - j]).normalize();

            b.shadedQuad(.{ low[0][j], low[1][j], high[1][j], high[0][j] }, @splat(face), .{ foot, foot, top, top }, face);
        }

        if (a.x < 0.1) b.shadedQuad(.{ low[0][0], low[0][1], high[0][1], high[0][0] }, @splat(vec(-side, 0, 0)), .{ foot, foot, top, top }, vec(-side, 0, 0));
    }
}

pub const Wheel = struct {
    centre: Vec3,
    basis: Basis,
    radius: f32,
    half: f32,
    swell: f32,
    droop: f32,
    outward: f32,
};

pub fn droop(most: f32, radius: f32, centre: Vec3, up: f32) f32 {
    const room = centre.y - shared.terrain.height(centre.x, centre.z) - radius * up;
    const slack = @max(0, room);

    return if (most <= 0) 0 else most * slack / (slack + most) + @max(0, @min(slack, most) - most * slack / (slack + most)) * smooth(0, 1.6, slack / most);
}

pub fn pose(w: Wheel) rl.Matrix {
    const wide = w.half * std.math.lerp(tuck, girth, w.swell);
    const loose = smooth(0, 0.16, w.droop);
    const tall = w.radius * (std.math.lerp(tight, 1, smooth(0, 0.35, w.swell)) + (0.02 + (amphibious.growth - 0.02) * loose) * smooth(0.1, 1, w.swell));
    const shift = w.basis.x.scale(w.outward * w.half * 0.3 * w.swell);

    return mesh.transform(w.centre.add(shift), .{ .x = w.basis.x.scale(wide), .y = w.basis.y.scale(tall), .z = w.basis.z.scale(tall) }, 1);
}
