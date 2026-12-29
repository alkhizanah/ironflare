// Near versions of individual harbour goods. Keep the original UV seams,
// baked colours, pivots and material slots. No extra submissions per prop.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const V = math.Vec3;
const v = math.vec;
const ext = @import("meshext.zig");
const Item = enum { barrel, pot, jar, sack, hay, nets, lemon, stair, quay, swall };
const Color = [4]u8;
fn f(i: usize) f32 {
    return @floatFromInt(i);
}
fn read(a: [*c]f32, i: usize) V {
    return v(a[i * 3], a[i * 3 + 1], a[i * 3 + 2]);
}
fn tint(c: Color, k: f32) Color {
    var r = c;
    for (r[0..3]) |*x| x.* = @intFromFloat(std.math.clamp(f(x.*) * k, 0, 255));
    return r;
}

const Builder = struct {
    from: rl.Mesh,
    to: rl.Mesh,
    high: bool,
    at: usize,
    count: usize,

    fn p(b: *Builder, i: usize) V {
        return read(b.from.vertices, i);
    }
    fn index(b: *Builder, t: usize) [3]u16 {
        return b.from.indices[3 * t ..][0..3].*;
    }
    fn color(b: *Builder, i: usize) Color {
        return b.from.colors[4 * i ..][0..4].*;
    }
    fn uv(b: *Builder, i: usize) [2]f32 {
        return b.from.texcoords[2 * i ..][0..2].*;
    }
    fn vert(b: *Builder, pt: V, n: V, c: Color, tex: [2]f32) u16 {
        const i = b.at;
        b.at += 1;
        b.to.vertices[3 * i ..][0..3].* = .{ pt.x, pt.y, pt.z };
        b.to.normals[3 * i ..][0..3].* = .{ n.x, n.y, n.z };
        b.to.colors[4 * i ..][0..4].* = c;
        b.to.texcoords[2 * i ..][0..2].* = tex;
        return @intCast(i);
    }
    fn sample(b: *Builder, a: u16, d: u16, s: f32, pt: V, shade: f32) u16 {
        const n = read(b.from.normals, a).lerp(read(b.from.normals, d), s).normalize();
        var c = b.color(a);
        for (c[0..3], b.color(d)[0..3]) |*k, y| k.* = @intFromFloat(f(k.*) * (1 - s) + f(y) * s);
        var uv0 = b.uv(a);
        for (&uv0, b.uv(d)) |*k, y| k.* += s * (y - k.*);
        return b.vert(pt, n, tint(c, shade), uv0);
    }
    fn face(b: *Builder, t: usize, a: u16, d: u16, c: u16) void {
        b.to.indices[t * 3 ..][0..3].* = .{ a, d, c };
    }
    fn tri(b: *Builder, a: u16, d: u16, c: u16) void {
        b.face(b.count, a, d, c);
        b.count += 1;
    }
    fn quad(b: *Builder, a: u16, d: u16, c: u16, e: u16) void {
        b.tri(a, d, c);
        b.tri(a, c, e);
    }
    fn pair(b: *Builder, t: usize) [4]u16 {
        const a = b.index(t);
        const d = b.index(t + 1);
        return if (b.p(a[0]).distance(b.p(d[0])) < 0.00001) .{ a[0], a[1], a[2], d[2] } else .{ a[0], a[1], d[1], a[2] };
    }

    // Take a circular arc through the two ends instead of bisecting a flat
    // facet. At the last ring of a closed mouth keep the original cap edge.
    fn arc(b: *Builder, item: Item, a: u16, d: u16, row: usize, i: usize, last: bool) u16 {
        const pa = b.p(a);
        const pd = b.p(d);
        var mid = pa.lerp(pd, 0.5);
        const radius = (pa.flatLength() + pd.flatLength()) * 0.5;
        var bow = if (last) 0 else radius - mid.flatLength();
        var light: f32 = 1;
        if (item == .sack) {
            // Gather each panel independently between the shoulder, tied
            // waist and splayed mouth. Ease these folds out by the foot.
            const pinch = [_]f32{ 0, 0.002, 0.006, 0.012, 0.019, 0.006, 0.009, 0.025, 0 };
            const pleat = pinch[row] * (0.75 + 0.25 * @sin(f(i) * 4.11));
            bow -= pleat;
            light -= pleat * 9.0;
        }
        const k = 1 + bow / @max(0.001, mid.flatLength());
        mid.x *= k;
        mid.z *= k;
        return b.sample(a, d, 0.5, mid, light);
    }
    fn profile(b: *Builder, item: Item, start: usize, cols: usize, rows: usize, cap: bool) void {
        for (0..rows) |j| for (0..cols) |i| {
            if (!b.high and i % 2 == 1) continue;
            const t = start + 2 * (j * cols + i);
            const q = b.pair(t);
            const lo = b.arc(item, q[0], q[1], j, i, false);
            const hi = b.arc(item, q[3], q[2], j + 1, i, cap and j + 1 == rows);
            b.face(t, q[0], lo, hi);
            b.face(t + 1, q[0], hi, q[3]);
            b.quad(lo, q[1], q[2], hi);
        };
    }
    fn barrel(b: *Builder) void {
        b.profile(.barrel, 0, 14, 7, false);
        // The hoop chart uses a different winding and stores all lower
        // triangles first. Match subdivisions on the adjacent oak staves.
        for (0..12) |j| for (0..14) |i| {
            if (!b.high and i % 2 == 0) continue;
            const t = 206 + 28 * j + i;
            const a = b.index(t);
            const d = b.index(t + 14);
            const lo = b.arc(.barrel, a[0], a[2], 0, i, false);
            const hi = b.arc(.barrel, d[1], d[2], 0, i, false);
            b.face(t, a[0], a[1], lo);
            b.face(t + 14, lo, d[1], hi);
            b.quad(lo, hi, d[2], d[0]);
        };
    }

    // Follow the folded shoulder of the bale. The old binding was a tall
    // solid box sticking out above both bevels.
    fn hay(b: *Builder) void {
        @memcpy(b.to.indices[90..126], b.from.indices[150..186]);
        b.count = 42;
        const stations = if (b.high) [_]usize{ 0, 1, 2, 3, 4, 5, 6, 7 } else [_]usize{ 0, 2, 3, 4, 5, 7, 7, 7 };
        const length: usize = if (b.high) 8 else 6;
        for ([_]f32{ -0.38, 0.38 }, 0..) |x, k| {
            // Face heights are slightly skewed in the original bale.
            const front = 0.69 + x * 0.033;
            const back = 0.69 - x * 0.033;
            const path = [_]V{ v(x, 0, 0.355), v(x, front - 0.045, 0.356), v(x, front + 0.002, 0.355), v(x, 0.805, 0.242), v(x, 0.805, -0.242), v(x, back + 0.002, -0.355), v(x, back - 0.045, -0.356), v(x, 0, -0.355) };
            var old: [3]u16 = undefined;
            for (stations[0..length], 0..) |j, i| {
                const a = path[j];
                const axis = path[@min(7, j + 1)].sub(path[j -| 1]).normalize();
                const n = v(1, 0, 0).cross(axis);
                var next: [3]u16 = undefined;
                const strand: usize = if (b.high) 3 else 2;
                for (0..strand) |h| {
                    const xoff = (f(h) / f(strand - 1) - 0.5) * 0.031;
                    const crest = b.high and h == 1;
                    const pt = a.add(v(xoff, 0, 0)).add(n.scale(if (crest) 0.004 else 0));
                    const color0: Color = .{ 137, 107, 68, 255 };
                    const tex = b.uv(64 + k * 20);
                    const across = 0.0055 + xoff * 0.35;
                    const light = (0.58 + 0.57 * @min(1, a.y * 3)) * @as(f32, if (crest) 1.19 else 1);
                    next[h] = b.vert(pt, n, tint(color0, light), .{ tex[0] + across, tex[1] - 0.196 * a.y });
                    if (i > 0 and h > 0) b.quad(old[h - 1], old[h], next[h], next[h - 1]);
                }
                old = next;
            }
        }
    }

    fn stair(b: *Builder) void {
        // An irregular shallow dip in the walking line. Split the riser
        // return, bevel and tread together so they still share every edge.
        const divisions: usize = if (b.high) 8 else 4;
        for (0..12) |step| for ([_]usize{ 2, 4, 20 }) |offset| {
            const t = step * 30 + offset;
            // Read the four source corners before writing a rotated
            // strip. These three faces use two different triangulations.
            const a = b.index(t);
            const corners: [4]u16 = if (offset == 2)
                .{ a[2], b.index(t + 1)[0], a[0], a[1] }
            else
                b.pair(t);
            const q: [4]u16 = if (@abs(b.p(corners[0]).x - b.p(corners[1]).x) < 1)
                .{ corners[1], corners[2], corners[3], corners[0] }
            else
                corners;
            var left = q[0];
            var right = q[3];
            for (1..divisions + 1) |j| {
                const u = f(j) / f(divisions);
                var pair0 = [_]u16{ q[1], q[2] };
                if (j < divisions) for ([_]u16{ q[0], q[3] }, &pair0) |start, *end| {
                    var pt = b.p(start).lerp(b.p(end.*), u);
                    const front = pt.z - f(step) * (4.4 / 12.0);
                    const groove = 0.5 + 0.5 * @cos(pt.x * 2.43 + 0.27 * @sin(f(step) * 1.9));
                    if (front < -0.025) {
                        pt.y -= groove * (0.007 + 0.003 * @sin(3.2 * f(step) + pt.x * 5));
                        pt.z += groove * (0.009 + 0.004 * @cos(f(step) + pt.x * 7));
                    }
                    end.* = b.sample(start, end.*, u, pt, 1 - 0.10 * groove);
                };
                if (j == 1) {
                    b.face(t, left, pair0[0], pair0[1]);
                    b.face(t + 1, left, pair0[1], right);
                } else b.quad(left, pair0[0], pair0[1], right);
                left = pair0[0];
                right = pair0[1];
            }
        };
    }

    // Round out the original tetrahedral fruit and six-sided floats along
    // their own axes. Both live on opaque, constant-colour atlas islands.
    fn oval(b: *Builder, center: V, axis: V, r: f32, h: f32, cols: usize, rows: usize, c: Color, uv0: [2]f32, fruit: bool) void {
        const x = axis.cross(if (@abs(axis.y) > 0.9) v(0, 0, 1) else math.up).normalize();
        const z = axis.cross(x);
        const north = b.vert(center.add(axis.scale(h)), axis, tint(c, 1.06), uv0);
        const south = b.vert(center.sub(axis.scale(h)), axis.neg(), tint(c, 0.68), uv0);
        var prev: [10]u16 = undefined;
        for (1..rows + 1) |row| {
            var ring: [10]u16 = undefined;
            const theta = std.math.pi * f(row) / f(rows + 1);
            for (0..cols) |i| {
                const a = 2 * std.math.pi * f(i) / f(cols);
                const radial = x.scale(@cos(a)).add(z.scale(@sin(a)));
                const n = radial.scale(@sin(theta) * h).add(axis.scale(@cos(theta) * r)).normalize();
                const width = if (fruit) r * (1 - 0.08 * @cos(theta)) else r;
                const pt = center.add(radial.scale(@sin(theta) * width)).add(axis.scale(h * @cos(theta)));
                ring[i] = b.vert(pt, n, tint(c, 0.88 + 0.19 * n.y), uv0);
            }
            for (0..cols) |i| {
                const j = (i + 1) % cols;
                if (row == 1) b.tri(north, ring[i], ring[j]) else b.quad(prev[i], ring[i], ring[j], prev[j]);
                if (row == rows) b.tri(south, ring[j], ring[i]);
            }
            prev = ring;
        }
    }
    fn nets(b: *Builder) void {
        b.count = 432;
        for (0..5) |k| {
            const id = 380 + 14 * k;
            const a = b.p(id);
            const d = b.p(id + 1);
            const h = a.distance(d) * 0.5;
            const color0: Color = if (k == 2) .{ 215, 213, 194, 120 } else .{ 198, 81, 53, 120 };
            b.oval(a.lerp(d, 0.5), a.sub(d).normalize(), h / 1.12, h, if (b.high) 10 else 8, if (b.high) 4 else 3, color0, b.uv(id), false);
        }
        // Interlace narrower twine between the original diamond knots,
        // following the sag of each separate strip over the heap.
        for (0..2) |axis| for (0..6) |row| {
            var prev: [2]u16 = undefined;
            for (0..7) |j| {
                const a: u16 = @intCast(148 + 98 * axis + 14 * row + 2 * j);
                var pair0: [2]u16 = undefined;
                for (0..2) |i| {
                    const l = a + @as(u16, @intCast(i));
                    var pt = b.p(l).lerp(b.p(l + 14), 0.5);
                    pt = pt.lerp(b.p(a).lerp(b.p(a + 1), 0.5).lerp(b.p(a + 14).lerp(b.p(a + 15), 0.5), 0.5), 0.38);
                    pt.y += if ((axis + j) % 2 == 0) @as(f32, 0.003) else -0.002;
                    pair0[i] = b.sample(l, l + 14, 0.5, pt, 0.74);
                }
                if (j > 0) {
                    if (axis == 0) b.quad(prev[0], pair0[0], pair0[1], prev[1]) else b.quad(prev[0], prev[1], pair0[1], pair0[0]);
                }
                prev = pair0;
            }
        };
    }
    fn lemon(b: *Builder) void {
        b.count = 120;
        const roots = [_]V{ v(0.30, 3.045, -0.075), v(-1.09, 2.48, -0.061), v(1.238, 2.8, 0.013), v(-0.26, 2.494, 0.546), v(0.471, 2.775, -0.755) };
        for (0..10) |i| {
            const k = 78 + 4 * i;
            const center = b.p(k).add(b.p(k + 1)).add(b.p(k + 2)).add(b.p(k + 3)).scale(0.25);
            const axis = v(0.17 * @cos(f(i) * 3.13), 1, 0.24 * @sin(f(i) * 1.12)).normalize();
            const r = 0.060 + 0.006 * @sin(f(i) * 4.13);
            b.oval(center, axis, r, 1.36 * r, if (b.high) 7 else 5, if (b.high) 3 else 2, .{ 242, 194, 41, 255 }, b.uv(k), true);
            const root = roots[i % 5];
            const tip = center.add(axis.scale(1.23 * r));
            const elbow = root.lerp(tip, 0.67).add(v(0.023 * @cos(f(i)), 0.101, 0.032 * @sin(f(i))));
            var prev: [3]u16 = undefined;
            for ([_]V{ root, elbow, tip }, 0..) |pt, row| {
                const y = if (row == 0) elbow.sub(root).normalize() else tip.sub(if (row == 1) root else elbow).normalize();
                const x = y.cross(v(0, 0, 1)).normalize();
                const z = y.cross(x);
                var ring: [3]u16 = undefined;
                for (0..3) |j| {
                    const a = 2 * std.math.pi * f(j) / 3;
                    const n = x.scale(@cos(a)).add(z.scale(@sin(a)));
                    ring[j] = b.vert(pt.add(n.scale(0.018 - 0.006 * f(row))), n, .{ 165, 143, 104, 255 }, b.uv(36 + row * 3 + j));
                }
                if (row != 0) for (0..3) |j| {
                    const next = (j + 1) % 3;
                    b.quad(prev[j], prev[next], ring[next], ring[j]);
                };
                prev = ring;
            }
        }
    }
};

fn side(face: usize, x: f32, y: f32, z: f32) V {
    return switch (face) {
        0 => v(x, y, z),
        1 => v(z, y, -x),
        2 => v(-x, y, -z),
        else => v(-z, y, x),
    };
}
fn masonry(part: *rl.Mesh, item: Item, high: bool, budget: usize) void {
    const count: usize = if (item == .swall) (if (high) @as(usize, 39) else 21) else (if (high) @as(usize, 32) else 16);
    if (count * 12 > budget) return;
    var bars = ext.Bars.begin(part, count) orelse return;
    const white = [2]f32{ 2029.0 / 2048.0, 1005.0 / 1280.0 };
    if (item == .quay) {
        // Seat the eight timber fenders in paired forged straps. Their
        // broad faces were originally split between wood and masonry UVs.
        for (0..4) |face| for ([_]f32{ -1.1, 1.1 }, 0..) |x, k| {
            const off = 3 * (152 + 80 * face + 10 * k);
            for (part.indices[off..][0..6]) |id| {
                const p = read(part.vertices, id);
                const u = if (face % 2 == 0) p.x else p.z;
                bars.next.texcoords[2 * id ..][0..2].* = .{ 0.916 + 0.024 * f(face % 3) + 0.097 * (@abs(u) - 1.1), 0.811 - 0.144 * (p.y + 0.3) };
                bars.next.colors[4 * id ..][0..4].* = if (p.y < -1) .{ 106, 114, 98, 250 } else .{ 176, 164, 143, 250 };
            }
            for ([_]f32{ -0.414, -0.848 }) |y| {
                bars.bar(side(face, x - 0.115, y, 2.222), side(face, x + 0.115, y, 2.222), 0.042, 0.05, .{ 76, 75, 68, 254 }, white);
                if (high) bars.bar(side(face, x, y, 2.236), side(face, x, y, 2.258), 0.031, 0.031, .{ 126, 117, 96, 253 }, white);
            }
        };
    } else {
        // Each course steps backwards. Bring the core forward to leave a
        // shallow mortar recess instead of a black slot between stones.
        const limits = [_]usize{ 0, 5, 11, 16, 22 };
        const levels = [_]f32{ 0, 0.34, 0.62, 0.90, 1.086 };
        for (0..4) |row| {
            const z = 0.310 - 0.028 * f(row);
            if (row != 0) bars.bar(v(-1.98, levels[row], 0), v(1.98, levels[row], 0), 2 * z + 0.006, 0.060, .{ 139, 131, 115, 249 }, white);
            for (limits[row] + 1..limits[row + 1]) |i| {
                var x: f32 = 2;
                for (part.indices[78 * i ..][0..78]) |id| x = @min(x, part.vertices[3 * id]);
                const a = levels[row] + 0.002;
                const d = levels[row + 1] - 0.006;
                const c = tint(.{ 157, 143, 125, 249 }, 0.87 + 0.09 * @sin(f(i) * 1.73));
                if (high) {
                    const mid = (a + d) * 0.5 + 0.026 * @sin(f(i));
                    bars.bar(v(x - 0.013, a, 0), v(x - 0.013, mid, 0), 0.067, 2 * z - 0.021, c, white);
                    bars.bar(v(x - 0.013, mid, 0), v(x - 0.013, d, 0), 0.058, 2 * z - 0.005, tint(c, 1.06), white);
                } else bars.bar(v(x - 0.013, a, 0), v(x - 0.013, d, 0), 0.056, 2 * z - 0.016, c, white);
            }
        }
    }
    bars.finish();
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or !std.mem.startsWith(u8, file, "islands/") or !std.mem.endsWith(u8, file, ".glb") or model.meshCount < 1) return;
    const kind = std.meta.stringToEnum(Item, file["islands/".len .. file.len - 4]) orelse return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    const original: usize = switch (kind) {
        .barrel => 542,
        .pot => 406,
        .jar => 374,
        .sack => 232,
        .hay => 62,
        .nets => 552,
        .lemon => 160,
        .stair => 676,
        .quay => 412,
        .swall => 700,
    };
    if (part.triangleCount != original or part.vertices == null or part.normals == null or part.colors == null or part.texcoords == null or part.indices == null or part.tangents != null or part.texcoords2 != null) return;
    if (kind == .lemon) {
        if (model.meshCount != 2 or model.meshes[1].triangleCount != 496 or part.vertexCount != 118) return;
    } else if (model.meshCount != 1) return;
    if (kind == .nets and part.vertexCount != 450 or kind == .hay and part.vertexCount != 128) return;
    const base = original + @as(usize, if (kind == .lemon) 496 else 0);
    const budget = cap -| base;
    const high = detail >= 2;
    if (budget < if (high) base else base / 2) return;
    if (kind == .quay or kind == .swall) return masonry(part, kind, high, budget);
    var b = Builder{ .from = part.*, .to = ext.begin(part, budget + 64, budget) orelse return, .high = high, .at = @intCast(part.vertexCount), .count = original };
    switch (kind) {
        .barrel => b.barrel(),
        .pot => {
            b.profile(kind, 0, 12, 12, true);
            b.profile(kind, 358, 12, 2, false);
        },
        .jar => {
            b.profile(kind, 0, 12, 11, true);
            b.profile(kind, 326, 12, 2, false);
        },
        .sack => b.profile(kind, 0, 10, 8, true),
        .hay => b.hay(),
        .lemon => b.lemon(),
        .nets => b.nets(),
        .stair => b.stair(),
        else => unreachable,
    }
    std.debug.assert(b.count <= original + budget and b.at <= b.to.vertexCount);
    b.to.vertexCount = @intCast(b.at);
    b.to.triangleCount = @intCast(b.count);
    ext.finish(part, &b.to);
}
