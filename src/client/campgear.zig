// Close fittings for the Forest Camp kit. Dimensions are metres in the
// exporter’s local frame, including the off-centre lantern and sign pivots.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Vec = math.Vec3;
const finish = @import("finish.zig");
const Bars = @import("meshext.zig").Bars;
const Kind = enum { barrel, cooler, dome, fence, firepit, lantern, leanto, lights, outhouse, rack, sign, table, tripod, woodshed };
const Color = [4]u8;
const wood: Color = .{ 216, 209, 191, finish.alpha(.wood) };
const seasoned: Color = .{ 174, 169, 159, finish.alpha(.wood) };
const char: Color = .{ 92, 87, 82, finish.alpha(.wood) };
const black: Color = .{ 69, 66, 60, finish.alpha(.metal) };
const iron: Color = .{ 119, 114, 101, finish.alpha(.metal) };
const bright: Color = .{ 177, 165, 142, finish.alpha(.metal) };
const rope: Color = .{ 163, 134, 91, 255 };
const canvas: Color = .{ 162, 151, 109, 255 };
const white = [2]f32{ 0.013, 0.967 };
const signs = [_]f32{ -1, 1 };

fn f(i: usize) f32 {
    return @floatFromInt(i);
}
fn pos(m: rl.Mesh, i: usize) Vec {
    const p = m.vertices[3 * i ..][0..3];
    return v(p[0], p[1], p[2]);
}

const Kit = struct {
    b: Bars,
    high: bool,

    fn bar(s: *Kit, a: Vec, z: Vec, w: f32, d: f32, colour: Color) void {
        s.b.bar(a, z, w, d, colour, white);
    }

    fn timber(s: *Kit, a: Vec, z: Vec, w: f32, d: f32, colour: Color) void {
        const row = @mod(@abs(a.x * 8 + a.y * 12 + a.z * 5), 4);
        const y = 0.382 + @floor(row) * 0.03125;
        s.b.beam(a, z, w, d, colour, .{ 0.01, y }, .{ 0.01 + std.math.clamp(a.distance(z) * 0.16, 0.032, 0.229), y + 0.018 });
    }

    fn point(s: *Kit, p: Vec, n: Vec, colour: Color) u16 {
        const i = s.b.v;
        const m = s.b.next;
        m.vertices[i * 3 ..][0..3].* = .{ p.x, p.y, p.z };
        m.normals[i * 3 ..][0..3].* = .{ n.x, n.y, n.z };
        m.texcoords[i * 2 ..][0..2].* = white;
        m.colors[i * 4 ..][0..4].* = colour;
        if (m.texcoords2 != null) m.texcoords2[i * 2 ..][0..2].* = white;
        if (m.tangents != null) {
            const t = n.cross(if (@abs(n.y) > 0.98) v(1, 0, 0) else math.up).normalize();
            m.tangents[i * 4 ..][0..4].* = .{ t.x, t.y, t.z, 1 };
        }
        s.b.v += 1;
        return @intCast(i);
    }

    fn face(s: *Kit, a: u16, z: u16, c: u16) void {
        s.b.next.indices[3 * s.b.t ..][0..3].* = .{ a, z, c };
        s.b.t += 1;
    }

    // Round fastener with a flat end. The buried end is always inside the
    // supporting timber, or a mating part. Keep the end normal separate.
    fn stud(s: *Kit, a: Vec, z: Vec, r: f32, colour: Color, n: usize) void {
        if (s.b.t + n * 3 - 2 > s.b.next.triangleCount or s.b.v + 3 * n > s.b.next.vertexCount) return;
        const dir = z.sub(a).normalize();
        const x = dir.cross(if (@abs(dir.y) > 0.96) v(1, 0, 0) else math.up).normalize();
        const y = dir.cross(x);
        const start = s.b.v;
        for (0..n) |i| {
            const angle = 2 * std.math.pi * (f(i) + 0.5) / f(n);
            const radial = x.scale(@cos(angle)).add(y.scale(@sin(angle)));
            const off = radial.scale(r);
            const k = s.point(a.add(off), radial, colour);
            _ = s.point(z.add(off), radial, colour);
            _ = s.point(z.add(off), dir, colour);
            const j: u16 = @intCast(start + 3 * ((i + 1) % n));
            s.face(k, j, j + 1);
            s.face(k, j + 1, k + 1);
            if (i >= 2) s.face(@intCast(start + 2), k - 1, k + 2);
        }
        s.b.left = @min((@as(usize, @intCast(s.b.next.triangleCount)) - s.b.t) / 12, (@as(usize, @intCast(s.b.next.vertexCount)) - s.b.v) / 24);
    }

    fn stavePoint(s: *Kit, a: usize, z: usize, t: f32) u16 {
        const m = s.b.part.*;
        var p = pos(m, a).lerp(pos(m, z), t);
        // Bring the stave into the two existing centre hoops at y=.36/.73.
        const bend = 1 + 0.087 * 4 * t * (1 - t);
        p.x *= bend;
        p.z *= bend;
        const n = m.normals[a * 3 ..][0..3];
        const normal = v(n[0], 0.11 * (2 * t - 1), n[2]).normalize();
        var c: Color = undefined;
        for (0..3) |j| c[j] = @intFromFloat(f(m.colors[a * 4 + j]) * (1 - t) + f(m.colors[z * 4 + j]) * t);
        c[3] = m.colors[a * 4 + 3];
        const i = s.point(p, normal, c);
        for (0..2) |j| s.b.next.texcoords[i * 2 + j] = m.texcoords[a * 2 + j] * (1 - t) + m.texcoords[z * 2 + j] * t;
        return i;
    }

    fn barrel(s: *Kit) void {
        const m = s.b.part.*;
        const rows: usize = if (s.high) 5 else 3;
        if (m.triangleCount != 342 or s.b.left * 12 < 24 * (rows - 1)) return;
        // The exporter can reorder the two triangles of a quad.
        var strips: [12][6]u16 = undefined;
        for (&strips, 0..) |*strip, i| {
            const src = m.indices[72 + 6 * i ..][0..6];
            strip.* = if (src[2] == src[4]) src.* else .{ src[3], src[4], src[5], src[0], src[1], src[2] };
            const q = strip.*;
            if (q[0] != q[3] or q[2] != q[4] or pos(m, q[5]).y - pos(m, q[0]).y < 1 or pos(m, q[2]).y - pos(m, q[1]).y < 1) return;
        }
        for (strips, 0..) |q, i| {
            var left = q[0];
            var right = q[1];
            for (1..rows + 1) |j| {
                const next_l = if (j == rows) q[5] else s.stavePoint(q[0], q[5], f(j) / f(rows));
                const next_r = if (j == rows) q[2] else s.stavePoint(q[1], q[2], f(j) / f(rows));
                if (j == 1) {
                    s.b.next.indices[72 + i * 6 ..][0..6].* = .{ left, right, next_r, left, next_r, next_l };
                } else {
                    s.face(left, right, next_r);
                    s.face(left, next_r, next_l);
                }
                left = next_l;
                right = next_r;
            }
        }
        // Riveted overlaps sit on different staves, away from the lid bung.
        for ([_]f32{ 0.041, 0.363, 0.726, 1.05 }, 0..) |h, j| {
            const dir = math.flatDir(std.math.pi / 6.0 * f((j * 5 + 1) % 12));
            const r: f32 = if (j == 0 or j == 3) 0.344 else 0.365;
            const a = dir.scale(r).add(v(0, h, 0));
            s.stud(a.sub(dir.scale(0.011)), a.add(dir.scale(0.006)), 0.011, iron, if (s.high) 8 else 5);
        }
    }

    fn cooler(s: *Kit) void {
        // Hinged pull on the inset clasp and a compressible lid seal.
        s.bar(v(-0.423, 0.408, 0.248), v(0.417, 0.408, 0.248), 0.012, 0.024, black);
        for (signs) |d| {
            const x = 0.062 * d - 0.003;
            s.bar(v(x, 0.396, 0.271), v(x, 0.346, 0.29), 0.013, 0.014, iron);
            s.bar(v(0.438 * d - 0.003, 0.406, -0.245), v(0.438 * d - 0.003, 0.406, 0.214), 0.013, 0.021, black);
        }
        s.bar(v(-0.072, 0.346, 0.29), v(0.066, 0.346, 0.29), 0.017, 0.014, bright);
        if (s.high) for (signs) |d| {
            const x = 0.062 * d - 0.003;
            s.stud(v(x, 0.396, 0.266), v(x, 0.396, 0.283), 0.012, bright, 6);
            const hx = d * 0.273;
            s.bar(v(hx, 0.37, -0.279), v(hx, 0.445, -0.28), 0.068, 0.026, black);
            s.bar(v(hx - 0.042, 0.404, -0.297), v(hx + 0.042, 0.404, -0.297), 0.022, 0.021, iron);
        };
    }

    fn dome(s: *Kit) void {
        // Sewn entrance binding follows the actual five-sided fly opening.
        const flap = [_]Vec{ v(-0.296, 0.12, 1.882), v(-0.243, 0.682, 1.882), v(0.015, 0.900, 1.882), v(0.270, 0.673, 1.882), v(0.302, 0.118, 1.882) };
        for (flap[0..4], flap[1..]) |a, b| s.bar(a, b, 0.019, 0.025, canvas);
        s.bar(flap[0], flap[4], 0.024, 0.034, black);
        s.bar(v(0.007, 0.12, 1.884), flap[2], 0.015, 0.012, iron);
        for (signs) |x| for (signs) |z| {
            const p = v(x * 1.944, 0.021, z * 1.945);
            // The old guy rope terminated at the foot of the stake.
            s.bar(p, v(x * 1.944, 0.102, z * 1.945), 0.068, 0.071, rope);
            if (s.high) {
                s.bar(v(x * 1.183, 0.329, z * 1.180), v(x * 1.293, 0.279, z * 1.30), 0.043, 0.036, canvas);
                s.bar(v(x * 1.293, 0.279, z * 1.30), v(x * 1.274, 0.14, z * 1.289), 0.055, 0.032, seasoned);
            }
        };
        if (s.high) {
            for (signs) |x| s.bar(v(x * 0.499, 0.038, 1.85), v(x * 0.414, 0.877, 1.85), 0.018, 0.031, canvas);
            s.bar(v(0.012, 0.819, 1.887), v(0.033, 0.746, 1.906), 0.02, 0.012, bright);
        }
    }

    fn fence(s: *Kit) void {
        for (0..9) |i| {
            const x = (f(i) - 4) * 0.26;
            for ([_]f32{ 0.425, 0.855 }) |h| {
                const y = h + 0.012 * @sin(f(i) * 4 + h * 17);
                s.stud(v(x, y, 0.081), v(x, y, 0.098), 0.015, iron, if (s.high) 6 else 4);
            }
        }
        if (s.high) for (signs) |d| for ([_]f32{ 0.425, 0.855 }) |y| {
            s.stud(v(1.20 * d, y, 0.10), v(1.20 * d, y, 0.126), 0.025, black, 7);
        };
    }

    fn firepit(s: *Kit) void {
        // Two split sticks rest across an ash bed. Fill the gaps between
        // the larger stones with short, broken pieces of charred kindling.
        s.timber(v(-0.35, 0.111, -0.105), v(0.277, 0.127, 0.196), 0.089, 0.046, char);
        s.timber(v(-0.215, 0.155, 0.248), v(0.176, 0.143, -0.289), 0.069, 0.041, seasoned);
        s.timber(v(-0.14, 0.119, 0.32), v(0.32, 0.107, -0.21), 0.053, 0.025, char);
        const count: usize = if (s.high) 24 else 13;
        for (0..count) |i| {
            const a = f(i) * 2.39996;
            const r = 0.37 + 0.078 * @sin(4.73 * f(i));
            const d = math.flatDir(a);
            const p = d.scale(r).add(v(0, 0.092, 0));
            const off = math.flatDir(a + 0.85 + @cos(a * 3)).scale(0.047 + 0.019 * @sin(a * 2));
            s.timber(p.sub(off), p.add(off).add(v(0, 0.018, 0)), 0.047 + 0.015 * @cos(a * 7), 0.041, if (i % 4 == 0) seasoned else char);
        }
        // Angular spalls along the inner stone edges share the existing
        // granite chart. The dark side faces the coals.
        for (0..if (s.high) @as(usize, 16) else 9) |i| {
            const a = f(i) * 2.39996 + 0.19;
            const p = math.flatDir(a).scale(0.55 + 0.043 * @sin(a * 4));
            const d = math.flatDir(a + 1.08).scale(0.047 + 0.024 * @cos(5 * a));
            const u = 0.528 + 0.123 * @abs(@sin(a));
            s.b.beam(p.sub(d).add(v(0, 0.046, 0)), p.add(d).add(v(0, 0.074, 0)), 0.081, 0.086, .{ 149, 139, 130, finish.alpha(.stone) }, .{ u, 0.60 }, .{ u + 0.028, 0.665 });
        }
    }

    fn lantern(s: *Kit) void {
        const cx: f32 = 0.015;
        const cz: f32 = -0.511;
        for (signs) |d| {
            // Half-height steel guard around the glazing.
            s.bar(v(cx - 0.123, 2.50, cz + d * 0.117), v(cx + 0.123, 2.50, cz + d * 0.117), 0.014, 0.014, iron);
            s.bar(v(cx + d * 0.117, 2.50, cz - 0.123), v(cx + d * 0.117, 2.50, cz + 0.123), 0.014, 0.014, iron);
            s.bar(v(cx + d * 0.038, 2.754, cz), v(cx, 2.852, cz), 0.012, 0.012, black);
        }
        s.stud(v(cx, 2.735, cz), v(cx, 2.776, cz), 0.055, iron, 6);
        s.stud(v(cx, 0.183, 0.389), v(cx, 0.292, 0.389), 0.148, black, 8);
        if (s.high) {
            s.stud(v(cx, 0.28, 0.389), v(cx, 0.305, 0.389), 0.151, iron, 10);
            for (signs) |d| {
                s.bar(v(cx - 0.112, 2.382, cz + d * 0.112), v(cx + 0.112, 2.645, cz + d * 0.112), 0.01, 0.01, black);
                s.bar(v(cx + d * 0.112, 2.382, cz - 0.112), v(cx + d * 0.112, 2.645, cz + 0.112), 0.01, 0.01, black);
                s.stud(v(cx + d * 0.096, 2.885, 0.388), v(cx + d * 0.142, 2.885, 0.388), 0.029, iron, 6);
            }
        }
    }

    fn leanto(s: *Kit) void {
        // Boards bridge the five original joists. Rear boards stop below
        // the sleeping mat, leaving a ventilation gap at the back wall.
        for (0..6) |i| {
            const z = 0.936 - 0.18 * f(i);
            s.timber(v(-1.626, 0.549, z), v(1.626, 0.549, z), 0.174, 0.058, if (i % 3 == 0) seasoned else wood);
        }
        s.timber(v(-1.63, 0.466, 1.061), v(1.63, 0.466, 1.061), 0.124, 0.155, seasoned);
        for (signs) |d| {
            const x = 1.702 * d;
            s.timber(v(x, 0.22, 1.252), v(x, 2.383, 1.252), 0.129, 0.131, wood);
            s.timber(v(x, 1.815, 1.223), v(x, 2.38, 0.572), 0.122, 0.116, seasoned);
            s.timber(v(x, 2.191, 1.215), v(x, 2.191, 1.529), 0.219, 0.163, wood);
            for ([_]f32{ 0.539, 1.269, 2.023 }) |h| s.stud(v(x, h, 1.314), v(x, h, 1.392), 0.029, iron, 6);
            if (s.high) {
                s.timber(v(x, 2.36, 1.66), v(x, 3.08, -1.37), 0.161, 0.133, seasoned);
                s.timber(v(d * 1.3, 0.18, -0.14), v(d * 1.3, 0.469, -0.14), 0.14, 0.114, wood);
                s.timber(v(d * 1.32, 0.18, -1.02), v(d * 1.32, 0.469, -1.02), 0.14, 0.114, wood);
                for ([_]f32{ 0.56, 1.31, 2.03 }) |h| s.stud(v(x, h, 1.324), v(x, h, 1.365), 0.061, black, 8);
            }
        }
        if (s.high) {
            s.timber(v(-1.61, 0.428, -0.125), v(1.61, 0.428, -0.125), 0.143, 0.117, wood);
            for (0..5) |j| {
                const z = -0.212 - 0.192 * f(j);
                s.timber(v(-1.616, 0.447, z), v(1.616, 0.447, z), 0.182, 0.049, seasoned);
            }
        }
    }

    // The string lamps have six side quads and a separately unwrapped
    // diffuser. Lift their widest ring, roll the lip under and keep the
    // diffuser in its original plane. Follow the lean of each suspension.
    fn lampLips(s: *Kit) void {
        const m = s.b.part.*;
        if (m.triangleCount != 328 or s.b.left * 12 < 132) return;
        const dst = s.b.next;
        for (0..11) |i| {
            const ids = m.indices[(152 + i * 16) * 3 ..][0..48];
            var center = Vec{};
            for (0..6) |j| center = center.add(pos(m, ids[j * 6 + 5]));
            center = center.scale(1.0 / 6.0);
            for (ids[36..]) |k| {
                const p = center.lerp(pos(m, k), 0.605);
                dst.vertices[k * 3 ..][0..3].* = .{ p.x, p.y, p.z };
            }
            for (0..6) |j| {
                const q = ids[j * 6 ..][0..6];
                const first = s.b.v;
                for ([_]u16{ q[5], q[2] }) |idx| {
                    const base = pos(m, idx);
                    const p = center.lerp(base, 0.605);
                    const normal = base.sub(center).add(v(0, -0.091, 0)).normalize();
                    const k = s.point(p, normal, .{ 226, 220, 198, 255 });
                    dst.texcoords[k * 2 ..][0..2].* = m.texcoords[idx * 2 ..][0..2].*;
                }
                for ([_]usize{ 2, 4, 5 }) |corner| {
                    const idx = q[corner];
                    const base = pos(m, idx);
                    const top = pos(m, q[if (corner == 5) @as(usize, 0) else 1]);
                    const p = base.lerp(top, 0.213).add(base.sub(center).scale(0.143));
                    dst.vertices[idx * 3 ..][0..3].* = .{ p.x, p.y, p.z };
                }
                s.face(q[5], q[2], @intCast(first + 1));
                s.face(q[5], @intCast(first + 1), @intCast(first));
            }
        }
        s.b.left -= 11;
    }

    fn lights(s: *Kit) void {
        // These are attachment points on the sagging cable. Fit each
        // pendant socket between its lamp throat and the actual sag.
        if (s.high) s.lampLips();
        const throat = [_]f32{ 2.961, 2.976, 3.022, 3.099, 3.206, 3.344 };
        const cord = [_]f32{ 2.95, 2.970, 3.028, 3.119, 3.235, 3.366 };
        for (0..11) |i| {
            const j = if (i > 5) i - 5 else 5 - i;
            const x = (f(i) - 5) * 5.2 / 12.0;
            s.stud(v(x, throat[j] - 0.032, 0), v(x, cord[j] + 0.018, 0), 0.039, black, if (s.high) 6 else 5);
        }
    }

    fn outhouse(s: *Kit) void {
        // Drop the threshold into the plinth and seat the two hinge
        // straps against the door rails. Positive Z is the entrance.
        s.timber(v(-0.604, 0.114, 1.34), v(0.604, 0.114, 1.34), 0.336, 0.16, seasoned);
        s.timber(v(-0.612, 0.194, 1.337), v(0.612, 0.194, 1.337), 0.355, 0.045, wood);
        for (signs) |d| {
            s.timber(v(0.488 * d, 0.195, 1.234), v(0.488 * d, 2.221, 1.234), 0.039, 0.153, seasoned);
            s.timber(v(0.552 * d, 0.201, 1.357), v(0.552 * d, 2.235, 1.357), 0.122, 0.044, wood);
        }
        s.timber(v(-0.682, 2.272, 1.344), v(0.682, 2.272, 1.344), 0.167, 0.11, seasoned);
        for ([_]f32{ 0.605, 1.805 }) |y| {
            s.bar(v(-0.509, y, 1.251), v(-0.118, y, 1.251), 0.028, 0.053, black);
            s.stud(v(-0.488, y - 0.062, 1.275), v(-0.488, y + 0.062, 1.275), 0.03, iron, 8);
            for ([_]f32{ -0.365, -0.173 }) |x| s.stud(v(x, y, 1.26), v(x, y, 1.278), 0.013, bright, 6);
        }
        s.bar(v(0.341, 1.204, 1.247), v(0.557, 1.204, 1.329), 0.039, 0.037, black);
        s.bar(v(0.54, 1.154, 1.341), v(0.54, 1.26, 1.341), 0.05, 0.067, iron);
        if (s.high) {
            s.timber(v(-0.344, 0.641, 1.205), v(0.342, 1.769, 1.205), 0.05, 0.087, wood);
            for (signs) |d| {
                s.timber(v(1.218 * d, 0.215, 1.245), v(1.218 * d, 2.592, 1.245), 0.131, 0.066, seasoned);
                for (0..6) |i| {
                    const x = d * (0.084 + f(i) * 0.227);
                    s.timber(v(x, 2.685, 1.193), v(x, 2.453, 1.538), 0.091, 0.089, seasoned);
                }
            }
        }
    }

    fn rack(s: *Kit) void {
        // A notched bearer extends through the rack at each pair of legs.
        for ([_]f32{ -2.70, 0, 2.70 }) |x| {
            s.timber(v(x, 2.066, -1.14), v(x, 2.066, 1.14), 0.148, 0.144, seasoned);
            for (signs) |d| {
                s.timber(v(x, 1.618, d * 0.85), v(x, 2.03, d * 0.429), 0.113, 0.122, wood);
                s.stud(v(x, 1.9, d * 0.916), v(x, 1.9, d * 0.975), 0.039, iron, 7);
                s.stud(v(x, 1.0, d * 0.916), v(x, 1.0, d * 0.975), 0.035, black, 6);
                if (s.high) {
                    s.timber(v(x, 2.081, d * 1.033), v(x, 2.24, d * 1.033), 0.143, 0.063, wood);
                    s.stud(v(x, 2.088, d * 1.118), v(x, 2.088, d * 1.155), 0.029, iron, 7);
                }
            }
        }
        if (s.high) for (signs) |x| for (signs) |d| s.timber(v(x * 2.7, 1.386, d * 0.85), v(x * 2.155, 1.899, d * 0.85), 0.097, 0.113, seasoned);
    }

    fn sign(s: *Kit) void {
        // Each blade is cut on a different bearing. Fit the pegs in the
        // normal of that face, not parallel to the world Z axis.
        const blades = [_]Vec{ v(-0.566, 0.041, -0.566), v(1.087, 0.102, 0.507), v(0.324, -0.022, -0.893) };
        for (blades, [_]f32{ 1.962, 1.613, 1.262 }) |blade, h| {
            const origin = v(-0.257, h, 0.186);
            const n = blade.cross(math.up).normalize();
            for ([_]f32{ 0.156, 0.276 }) |k| {
                const p = origin.add(blade.normalize().scale(k));
                s.stud(p.sub(n.scale(0.023)), p.add(n.scale(0.039)), 0.021, iron, if (s.high) 7 else 5);
                if (s.high) s.stud(p.add(n.scale(0.021)), p.sub(n.scale(0.035)), 0.018, black, 5);
            }
        }
        if (s.high) s.stud(v(-0.257, 2.152, 0.186), v(-0.257, 2.196, 0.186), 0.129, iron, 12);
    }

    fn table(s: *Kit) void {
        for (signs) |d| {
            const x = 0.8 * d;
            s.timber(v(x, 0.651, -0.768), v(x, 0.651, 0.768), 0.106, 0.122, seasoned);
            for (signs) |z| {
                s.timber(v(x, 0.221, z * 0.488), v(x, 0.221, z * 0.81), 0.098, 0.102, wood);
                s.stud(v(x + d * 0.047, 0.383, z * 0.553), v(x + d * 0.087, 0.383, z * 0.553), 0.024, iron, 6);
                if (s.high) {
                    s.timber(v(x, 0.378, z * 0.5), v(x, 0.677, z * 0.244), 0.081, 0.075, seasoned);
                    s.stud(v(x, 0.802, z * 0.551), v(x, 0.845, z * 0.551), 0.014, iron, 6);
                }
            }
        }
        if (s.high) s.timber(v(-0.805, 0.379, 0), v(0.805, 0.379, 0), 0.103, 0.101, seasoned);
    }

    fn tripod(s: *Kit) void {
        // The iron dropper already runs down through the cauldron bail.
        // Captive eyes on either end lock it to the bail and the yoke.
        const x: f32 = -0.010;
        const z: f32 = -0.213;
        for ([_]f32{ 1.029, 1.596 }) |h| {
            s.bar(v(x - 0.037, h - 0.034, z), v(x - 0.037, h + 0.034, z), 0.012, 0.013, iron);
            s.bar(v(x + 0.037, h - 0.034, z), v(x + 0.037, h + 0.034, z), 0.012, 0.013, iron);
            for (signs) |d| s.bar(v(x - 0.043, h + 0.034 * d, z), v(x + 0.043, h + 0.034 * d, z), 0.013, 0.014, iron);
        }
        s.stud(v(x, 1.666, z), v(x, 1.708, z), 0.105, rope, 10);
        if (s.high) {
            s.stud(v(x, 1.62, z), v(x, 1.647, z), 0.108, rope, 10);
            s.stud(v(x, 1.733, z), v(x, 1.754, z), 0.105, rope, 10);
            for (signs) |d| {
                s.stud(v(x + 0.267 * d, 0.892, z), v(x + 0.302 * d, 0.892, z), 0.042, iron, 8);
                s.bar(v(x + d * 0.066, 1.637, z - 0.075), v(x - d * 0.063, 1.740, z - 0.086), 0.022, 0.02, rope);
            }
        }
    }

    // The top row is partly split. Map bark on the curved outside only,
    // expose pale heartwood on the cleave, and register both cut faces
    // against the scan on the existing end-grain chart.
    fn billet(s: *Kit, p: Vec, r: f32, angle: f32, split: bool) void {
        const n: usize = if (split) 6 else 9;
        const faces = 4 * n - 4;
        if (s.b.t + faces > s.b.next.triangleCount or s.b.v + 6 * n > s.b.next.vertexCount) return;
        const start = s.b.v;
        const m = s.b.next;
        for (0..n) |i| {
            const arc: f32 = if (split) std.math.pi else 2 * std.math.pi;
            const k = if (split) n - 1 else n;
            const a = angle + arc * f(i) / f(k);
            const d = v(@cos(a), @sin(a), 0);
            const root = p.add(d.scale(r));
            const back = v(root.x, root.y, -0.76);
            const z = v(0, 0, 1);
            const front = s.point(root, z, wood);
            const rear = s.point(back, z.neg(), seasoned);
            const cut = [2]f32{ 0.4375 + 0.043 * d.x, 0.875 + 0.086 * d.y };
            m.texcoords[front * 2 ..][0..2].* = cut;
            m.texcoords[rear * 2 ..][0..2].* = cut;
            if (i >= 2) {
                s.face(@intCast(start), front - 2, front);
                s.face(@intCast(start + 1), rear, rear - 2);
            }
        }
        for (0..n) |i| {
            const a = pos(m, start + 2 * i);
            const b = pos(m, start + 2 * ((i + 1) % n));
            const norm = b.sub(a).cross(v(0, 0, -1)).neg().normalize();
            const cleave = split and i + 1 == n;
            const u: f32 = if (cleave) 0.012 else 0.758;
            const y: f32 = if (cleave) 0.265 else 0.531 + f(i) * 0.025;
            const j = s.b.v;
            for ([_]Vec{ a, v(a.x, a.y, -0.76), v(b.x, b.y, -0.76), b }, 0..) |q, k| {
                const id = s.point(q, norm, if (cleave) wood else seasoned);
                m.texcoords[id * 2 ..][0..2].* = .{ if (k == 1 or k == 2) u + 0.207 else u, if (k > 1) y + 0.019 else y };
            }
            s.face(@intCast(j), @intCast(j + 1), @intCast(j + 2));
            s.face(@intCast(j), @intCast(j + 2), @intCast(j + 3));
        }
        s.b.left = @min((@as(usize, @intCast(m.triangleCount)) - s.b.t) / 12, (@as(usize, @intCast(m.vertexCount)) - s.b.v) / 24);
    }

    fn woodshed(s: *Kit) void {
        s.timber(v(-2.36, 2.792, 1.112), v(2.36, 2.792, 1.112), 0.185, 0.182, seasoned);
        for (signs) |d| {
            s.timber(v(d * 2.30, 2.247, 1.129), v(d * 1.748, 2.776, 1.129), 0.108, 0.121, wood);
            s.timber(v(d * 0.057, 2.414, 1.103), v(d * 0.42, 2.776, 1.103), 0.098, 0.108, wood);
            s.timber(v(d * 0.084, 0.308, 1.104), v(d * 2.286, 0.308, 1.104), 0.12, 0.144, seasoned);
            // Cross-stick the fresh upper layer over the seasoned logs.
            // Two narrow stickers bridge the uneven tops of the fifth row.
            for ([_]f32{ -0.4, 0.428 }) |z| s.timber(v(d * 0.056, 1.622, z), v(d * 2.205, 1.622, z), 0.119, 0.115, seasoned);
            for (0..4) |j| {
                const x = (0.248 + 0.5 * f(j)) * d;
                const z = 0.691 + 0.14 * @sin(x * 6.7);
                const split = (j == 1 or (j == 3 and d > 0));
                const y: f32 = if (split) 1.67 else 1.801;
                s.billet(v(x, y, z), 0.156 + 0.013 * @sin(7 * x), if (split) d * 0.093 else x, split);
            }
        }
        if (s.high) {
            for (signs) |d| {
                for (0..4) |j| {
                    const x = d * (0.248 + 0.50 * f(j));
                    const half = j == 1 or (j == 3 and d > 0);
                    const r = 0.156 + 0.013 * @sin(7 * x);
                    const y = if (half) 1.65 + r else 1.78 + r;
                    s.billet(v(x + 0.017, y, 0.718 + 0.15 * @sin(x * 4.4)), 0.149, 0.09 * @cos(5.2 * x), true);
                }
                for ([_]f32{ 0.36, 2.765 }) |y| s.stud(v(2.30 * d, y, 1.168), v(2.30 * d, y, 1.219), 0.032, iron, 7);
                s.timber(v(2.294 * d, 2.674, 1.147), v(2.294 * d, 2.674, 1.533), 0.154, 0.18, wood);
            }
        }
    }
};

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1 or !std.mem.startsWith(u8, file, "forest/") or !std.mem.endsWith(u8, file, ".glb")) return;
    const kind = std.meta.stringToEnum(Kind, file["forest/".len .. file.len - 4]) orelse return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.indices == null or m.texcoords == null or m.triangleCount <= 0) return;
    const base: usize = @intCast(m.triangleCount);
    var s = Kit{ .b = Bars.begin(m, (cap -| base) / 12) orelse return, .high = detail >= 2 };
    switch (kind) {
        .barrel => s.barrel(),
        .cooler => s.cooler(),
        .dome => s.dome(),
        .fence => s.fence(),
        .firepit => s.firepit(),
        .lantern => s.lantern(),
        .leanto => s.leanto(),
        .lights => s.lights(),
        .outhouse => s.outhouse(),
        .rack => s.rack(),
        .sign => s.sign(),
        .table => s.table(),
        .tripod => s.tripod(),
        .woodshed => s.woodshed(),
    }
    std.debug.assert(s.b.t <= cap);
    s.b.finish();
}
