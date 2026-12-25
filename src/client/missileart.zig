const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const palette = @import("palette.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Rgb = palette.Rgb;
const Basis = mesh.Basis;
const vec = math.vec;

const Ring = struct { z: f32, r: f32, tone: [3]f32 };
const Fin = struct { root: [2]f32, tip: [2]f32, reach: f32, thick: f32, tone: [3]f32 };

pub const missile_tail: f32 = 1.86;

const sides = 20;
const paint = [3]f32{ 196, 200, 202 };
const steel = [3]f32{ 112, 116, 120 };
const seam = [3]f32{ 74, 78, 84 };
const glass = [3]f32{ 34, 40, 50 };
const char = [3]f32{ 42, 40, 40 };
const yellow = [3]f32{ 206, 164, 44 };

const missile_rings = [_]Ring{
    .{ .z = -1.98, .r = 0.0, .tone = glass },
    .{ .z = -1.95, .r = 0.045, .tone = .{ 78, 92, 108 } },
    .{ .z = -1.86, .r = 0.082, .tone = glass },
    .{ .z = -1.78, .r = 0.1, .tone = glass },
    .{ .z = -1.775, .r = 0.108, .tone = seam },
    .{ .z = -1.75, .r = 0.112, .tone = steel },
    .{ .z = -1.52, .r = 0.13, .tone = steel },
    .{ .z = -1.51, .r = 0.127, .tone = seam },
    .{ .z = -1.49, .r = 0.133, .tone = paint },
    .{ .z = -1.05, .r = 0.136, .tone = paint },
    .{ .z = -1.045, .r = 0.139, .tone = yellow },
    .{ .z = -0.985, .r = 0.139, .tone = yellow },
    .{ .z = -0.98, .r = 0.136, .tone = paint },
    .{ .z = -0.42, .r = 0.136, .tone = .{ 184, 188, 190 } },
    .{ .z = -0.41, .r = 0.131, .tone = seam },
    .{ .z = -0.39, .r = 0.136, .tone = paint },
    .{ .z = 0.62, .r = 0.136, .tone = .{ 188, 191, 192 } },
    .{ .z = 0.63, .r = 0.131, .tone = seam },
    .{ .z = 0.65, .r = 0.136, .tone = .{ 176, 178, 178 } },
    .{ .z = 1.3, .r = 0.136, .tone = .{ 158, 158, 156 } },
    .{ .z = 1.72, .r = 0.13, .tone = .{ 96, 92, 88 } },
    .{ .z = 1.74, .r = 0.116, .tone = char },
    .{ .z = missile_tail, .r = 0.112, .tone = char },
    .{ .z = missile_tail, .r = 0.086, .tone = .{ 128, 92, 62 } },
    .{ .z = 1.7, .r = 0.05, .tone = .{ 20, 18, 18 } },
    .{ .z = 1.7, .r = 0.0, .tone = .{ 20, 18, 18 } },
};

const missile_fins = [_]Fin{
    .{ .root = .{ -1.42, -1.1 }, .tip = .{ -1.2, -1.12 }, .reach = 0.2, .thick = 0.014, .tone = steel },
    .{ .root = .{ -0.3, 0.5 }, .tip = .{ 0.12, 0.46 }, .reach = 0.24, .thick = 0.014, .tone = paint },
    .{ .root = .{ 1.12, 1.68 }, .tip = .{ 1.42, 1.7 }, .reach = 0.34, .thick = 0.02, .tone = .{ 168, 170, 170 } },
};

var built: ?rl.Mesh = null;

fn shade(tone: [3]f32, k: f32) Rgb {
    var c: Rgb = undefined;

    for (tone, 0..) |v, i| c[i] = @trunc(std.math.clamp(v * k, 0, 255));

    return c;
}

fn wear(z: f32, a: f32) f32 {
    return 0.95 + 0.05 * @sin(z * 11 + @cos(a * 2) * 2.3) * @sin(a * 3 + z * 4.1) - 0.07 * math.clamp01(z * 0.4) * (0.5 + 0.5 * @sin(a * 5 + z * 1.7));
}

fn lathe(b: *mesh.Builder, rings: []const Ring) void {
    for (rings[0 .. rings.len - 1], rings[1..]) |p, q| {
        const slope = vec(q.z - p.z, p.r - q.r, 0).normalize();

        for (0..sides) |i| {
            const a0 = std.math.tau * @as(f32, @floatFromInt(i)) / sides;
            const a1 = std.math.tau * @as(f32, @floatFromInt(i + 1)) / sides;
            const o0 = vec(@cos(a0), @sin(a0), 0);
            const o1 = vec(@cos(a1), @sin(a1), 0);
            const n0 = o0.scale(slope.x).add(.{ .z = -slope.y }).normalize();
            const n1 = o1.scale(slope.x).add(.{ .z = -slope.y }).normalize();
            const hint = n0.add(n1);

            b.shadedQuad(
                .{ o0.scale(p.r).add(.{ .z = p.z }), o1.scale(p.r).add(.{ .z = p.z }), o1.scale(q.r).add(.{ .z = q.z }), o0.scale(q.r).add(.{ .z = q.z }) },
                .{ n0, n1, n1, n0 },
                .{ shade(p.tone, wear(p.z, a0)), shade(p.tone, wear(p.z, a1)), shade(q.tone, wear(q.z, a1)), shade(q.tone, wear(q.z, a0)) },
                hint,
            );
        }
    }
}

fn fin(b: *mesh.Builder, f: Fin, turn: f32, from: f32) void {
    const out = vec(@cos(turn), @sin(turn), 0);
    const side = vec(-@sin(turn), @cos(turn), 0);

    for ([_]f32{ 1, -1 }) |s| {
        const n = side.scale(s);
        const root0 = out.scale(from).add(.{ .z = f.root[0] });
        const root1 = out.scale(from).add(.{ .z = f.root[1] }).add(n.scale(f.thick));
        const mid = out.scale(from).add(.{ .z = f.root[0] + (f.root[1] - f.root[0]) * 0.3 }).add(n.scale(f.thick));
        const tip0 = out.scale(from + f.reach).add(.{ .z = f.tip[0] });
        const tip1 = out.scale(from + f.reach).add(.{ .z = f.tip[1] }).add(n.scale(f.thick * 0.35));
        const base = shade(f.tone, 0.6);
        const edge = shade(f.tone, 1.12);

        b.shadedQuad(.{ root0, mid, tip1, tip0 }, .{ n, n, n, n }, .{ base, base, edge, edge }, n);
        b.shadedQuad(.{ mid, root1, tip1, tip1 }, .{ n, n, n, n }, .{ base, shade(f.tone, 0.5), shade(f.tone, 0.95), edge }, n);
    }
}

fn build() rl.Mesh {
    var b: mesh.Builder = .{};

    lathe(&b, &missile_rings);

    for (missile_fins) |f| {
        for (0..4) |i| fin(&b, f, std.math.pi / 4.0 + std.math.pi / 2.0 * @as(f32, @floatFromInt(i)), 0.128);
    }

    return b.finish();
}

pub fn draw(r: *gfx.Renderer, pos: Vec3, along: Vec3, turn: f32, scale: f32) void {
    if (built == null) built = build();

    const b = Basis.facing(along);
    const c = @cos(turn);
    const s = @sin(turn);
    const spun: Basis = .{ .x = b.x.scale(c).add(b.y.scale(s)), .y = b.y.scale(c).sub(b.x.scale(s)), .z = b.z };

    r.setSurface(.{ .roughness = 0.42, .metallic = 0 });
    r.draw(built.?, mesh.transform(pos, spun, scale), false);
}

pub fn unload() void {
    if (built) |old| rl.UnloadMesh(old);

    built = null;
}
