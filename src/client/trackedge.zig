// Near roadside meshes. The stand and the wall are used at the shoulder
// as well as in the background. Keep the original pivots and LOD assets.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const ext = @import("meshext.zig");
const Vec = math.Vec3;
const v = math.vec;

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

const Point = struct {
    p: Vec,
    n: Vec,
    uv: [2]f32,
    c: [4]u8,

    fn get(m: rl.Mesh, i: usize) Point {
        const p = m.vertices[3 * i ..][0..3];
        const n = m.normals[3 * i ..][0..3];
        return .{ .p = v(p[0], p[1], p[2]), .n = v(n[0], n[1], n[2]), .uv = m.texcoords[2 * i ..][0..2].*, .c = m.colors[4 * i ..][0..4].* };
    }
    fn put(self: Point, m: rl.Mesh, i: usize) void {
        m.vertices[3 * i ..][0..3].* = .{ self.p.x, self.p.y, self.p.z };
        m.normals[3 * i ..][0..3].* = .{ self.n.x, self.n.y, self.n.z };
        m.texcoords[2 * i ..][0..2].* = self.uv;
        m.colors[4 * i ..][0..4].* = self.c;
    }
    fn mix(a: Point, b: Point, t: f32) Point {
        var result = a;
        result.p = a.p.lerp(b.p, t);
        result.n = a.n.lerp(b.n, t).normalize();
        for (0..2) |i| result.uv[i] = std.math.lerp(a.uv[i], b.uv[i], t);
        for (0..3) |i| result.c[i] = @intFromFloat(std.math.lerp(f(a.c[i]), f(b.c[i]), t));
        return result;
    }
    fn gain(self: *Point, r: f32, g: f32, b: f32) void {
        for ([_]f32{ r, g, b }, 0..) |factor, k| self.c[k] = @intFromFloat(@min(255, f(self.c[k]) * factor));
    }
};

fn face(m: rl.Mesh, t: *usize, a: usize, b: usize, c: usize) void {
    m.indices[t.* * 3 ..][0..3].* = .{ @intCast(a), @intCast(b), @intCast(c) };
    t.* += 1;
}

// The silhouette in each tree atlas cell is asymmetric. Recover the wide
// lower boughs cropped by the straight line from the shoulder to the foot.
// Each pair of adult cards shares one leaning axis to avoid doubled leaders.
fn grove(m: *rl.Mesh, high: bool, cap: usize) void {
    if (m.vertexCount != 90 or m.triangleCount != 60) return;
    const rows: []const f32 = if (high) &.{ 0, 0.215, 0.42, 0.665, 1 } else &.{ 0, 0.42, 0.665, 1 };
    const extra = 30 * (rows.len - 3);
    if (cap < 60 + extra) return;
    var next = ext.begin(m, extra, extra) orelse return;
    var t: usize = 0;
    const drift = [_]Vec{ v(-0.29, 0, 0.13), v(-0.43, -0.68, -0.28), v(0.23, 0, -0.62), v(0.14, -0.55, 0.45), v(0.35, -0.27, -0.18) };
    for (0..15) |card| {
        const at = card * 6;
        const pine = card < 10 and (card / 2) % 2 == 0;
        const young = card >= 10;
        const tree = if (young) card - 10 else card / 2;
        const shift = if (young) drift[tree].scale(-0.43) else drift[tree];
        for (rows, 0..) |h, j| {
            const upper = h <= 0.42;
            const start = at + @as(usize, if (upper) 0 else 2);
            const w = if (upper) h / 0.42 else (h - 0.42) / 0.58;
            const a = Point.get(m.*, start).mix(Point.get(m.*, start + 2), w);
            const b = Point.get(m.*, start + 1).mix(Point.get(m.*, start + 3), w);
            const unit = b.p.sub(a.p).scale(1 / (b.uv[0] - a.uv[0]));
            const mid = a.p.lerp(b.p, 0.5);
            var axis = mid;
            if (pine) {
                const other = if (card % 2 == 0) start + 6 else start - 6;
                const opposite = Point.get(m.*, other).mix(Point.get(m.*, other + 1), 0.5).p.lerp(Point.get(m.*, other + 2).mix(Point.get(m.*, other + 3), 0.5).p, w);
                axis = mid.lerp(opposite, 0.4 * (1 - h));
            }
            const phase = @sin(f(tree) * 3.8 + 0.6);
            axis = axis.add(shift.scale((1 - h) * (1 - h)));
            const width = 1 - (if (young) @as(f32, 0.056) else 0.108) * (1 - h);
            const target: [2]f32 = if (h == 0.665 and pine) .{ 0.261, 0.49 } else .{ a.uv[0], b.uv[0] };
            const base = (card * rows.len + j) * 2;
            for ([_]Point{ a, b }, 0..) |src, k| {
                var pt = src;
                pt.uv[0] = target[k];
                const reach = pt.uv[0] - (a.uv[0] + b.uv[0]) * 0.5;
                const offset = unit.scale(reach * width);
                const curve = @sin(h * std.math.pi) * phase;
                pt.p = axis.add(offset).add(v(-offset.z, 0, offset.x).scale(curve * 0.11));
                pt.p.y += offset.length() * curve * (if (k == 0) @as(f32, 0.089) else -0.056);
                const sun = (1 - h) * (0.20 + 0.06 * phase) + 0.045;
                pt.gain(1 + sun, 1 + sun * 0.94, 1 + sun * 0.68);
                pt.put(next, base + k);
            }
            if (j > 0) {
                face(next, &t, base - 2, base, base - 1);
                face(next, &t, base - 1, base, base + 1);
            }
        }
    }
    ext.finish(m, &next);
}

// One cross-section carries both batters, the bevels and the coping. Keep
// the old end stones, including the two corners missing from each end cap.
fn wall(m: *rl.Mesh, high: bool, cap: usize) void {
    if (m.vertexCount != 56 or m.triangleCount != 54) return;
    const extra: usize = if (high) 5 else 2;
    if (cap < 58 + extra * 10) return;
    var next = ext.begin(m, extra * 8, extra * 10 + 4) orelse return;
    const offset = [_]f32{ 0.46, 0.36, 0.61, 0.40, 0.66 };
    const rise = [_]f32{ -0.048, 0.055, -0.041, 0.057, -0.034 };
    var t: usize = 0;
    var column: usize = 0;
    for (0..6) |i| {
        const split = i < 5 and (high or i == 1 or i == 3);
        const count: usize = if (split) 2 else 1;
        for (0..count) |k| {
            const base = column * 8;
            for (0..8) |j| {
                const a = if (j < 6) (j / 3) * 18 + i * 3 + j % 3 else 36 + 2 * i + j - 6;
                const src = Point.get(m.*, a);
                var pt = src;
                const toe = j == 0 or j == 3;
                const shoulder = j == 1 or j == 4;
                const side: f32 = if (j < 3 or j == 6) -1 else 1;
                if (k == 1) {
                    pt = src.mix(Point.get(m.*, a + @as(usize, if (j < 6) 3 else 2)), offset[i]);
                    if (!toe) {
                        pt.p.y += rise[i] * (if (shoulder) @as(f32, 0.54) else 1);
                        pt.p.z += side * (if (shoulder) -0.013 else rise[i] * 0.48);
                        pt.n = pt.n.add(v(-rise[i] * 2.0, 0, 0)).normalize();
                    }
                }
                // Match stone joints across the two bevels and top. Retain
                // the independently weathered courses below the shoulder.
                if (j >= 3 and j < 6) pt.uv[0] = 1 - pt.uv[0];
                if (!toe) {
                    const wet = 0.5 + 0.5 * @sin(pt.p.x * 5.3 + side);
                    pt.gain(0.98 - 0.08 * wet, 0.99 - 0.035 * wet, 0.97 - 0.15 * wet);
                }
                pt.put(next, base + j);
            }
            if (column > 0) {
                for (0..2) |s| for (0..2) |r| {
                    const a = base - 8 + 3 * s + r;
                    if (s == 0) {
                        face(next, &t, a + 1, a + 8, a);
                        face(next, &t, a + 9, a + 8, a + 1);
                    } else {
                        face(next, &t, a, a + 8, a + 1);
                        face(next, &t, a + 1, a + 8, a + 9);
                    }
                };
                face(next, &t, base - 2, base - 1, base + 6);
                face(next, &t, base - 1, base + 7, base + 6);
            }
            column += 1;
        }
    }
    const end = column * 8;
    for (48..56) |i| Point.get(m.*, i).put(next, end + i - 48);
    for (50..54) |i| {
        const ids = m.indices[i * 3 ..][0..3];
        face(next, &t, end + ids[0] - 48, end + ids[1] - 48, end + ids[2] - 48);
    }
    face(next, &t, 0, 2, 1);
    face(next, &t, 3, 4, 5);
    face(next, &t, end - 8, end - 7, end - 6);
    face(next, &t, end - 5, end - 3, end - 4);
    ext.finish(m, &next);
}

// Seven racetrack prickly-pear pads. Their exported latitude rings are
// evenly spaced in angle, so a chord midpoint is short by cos(0.94*pi/10).
// Restore the silhouette between rings, retaining the emitter vertices and
// all the original UV landmarks, end faces and stippled spine patches.
fn pear(m: *rl.Mesh, high: bool, cap: usize) void {
    if (m.vertexCount != 672 or m.triangleCount != 1036) return;
    const rings: usize = if (high) 5 else 2;
    const extra = 7 * 12 * rings;
    if (cap < 1036 + 2 * extra) return;
    var next = ext.begin(m, extra, 2 * extra) orelse return;
    var t: usize = 0;
    var fresh: usize = 672;
    for (0..7) |pad| {
        const base = pad * 96;
        const crown = Point.get(m.*, base).p.lerp(Point.get(m.*, base + 6).p, 0.5);
        const foot = Point.get(m.*, base + 60).p.lerp(Point.get(m.*, base + 66).p, 0.5);
        const center = crown.lerp(foot, 0.5);
        const axis = crown.sub(foot).normalize();
        const side = Point.get(m.*, base + 24).p.sub(Point.get(m.*, base + 30).p).normalize();
        const front = side.cross(axis).normalize();
        const phase = @sin(1.6 * f(pad) + 0.5);
        for (0..96) |j| {
            var pt = Point.get(m.*, base + j);
            const d = pt.p.sub(center);
            const height = 1 - pt.uv[1];
            const socket = @max(0, 1 - 2.2 * height);
            // Leave the attachment points in the same places while tapering
            // the bases and curling each free margin out of the centre plane.
            const lip = 0.0055 * phase * @sin(height * std.math.pi) * @abs(pt.uv[0] - 0.5) * 2;
            pt.p = pt.p.sub(side.scale(d.dot(side) * socket * 0.18)).add(front.scale(lip - d.dot(front) * 0.17));
            if (j < 72) {
                const wax = 0.07 + height * 0.10;
                pt.gain(1 + wax * 0.86, 1 + wax, 1 + wax * 1.27);
            }
            pt.put(next, base + j);
        }
        for (0..5) |i| {
            const a = base + i * 12;
            const split = high or i == 0 or i == 3;
            if (split) for (0..12) |k| {
                var mid = Point.get(next, a + k).mix(Point.get(next, a + 12 + k), 0.5);
                mid.p = center.lerp(mid.p, 1.04525);
                mid.uv[0] = 0.5 + (mid.uv[0] - 0.5) * 1.04525;
                mid.uv[1] = 0.5 + (mid.uv[1] - 0.5) * 1.04525;
                const wave = @sin(f(k) * 2.31 + f(i) * 3.13 + f(pad));
                mid.p = mid.p.add(side.scale(0.0034 * wave * (mid.uv[0] - 0.5)));
                mid.gain(1 + 0.033 * wave, 1 + 0.024 * wave, 1 + 0.019 * wave);
                mid.put(next, fresh + k);
            };
            const count: usize = if (split) 2 else 1;
            for (0..count) |half| {
                const upper = if (half == 0) a else fresh;
                const lower = if (half + 1 == count) a + 12 else fresh;
                for (0..12) |k| {
                    const j = (k + 1) % 12;
                    face(next, &t, upper + k, lower + k, lower + j);
                    face(next, &t, upper + k, lower + j, upper + j);
                }
            }
            if (split) fresh += 12;
        }
        const first = pad * 148 + 120;
        for (first..first + 28) |i| {
            const tri = m.indices[i * 3 ..][0..3];
            face(next, &t, tri[0], tri[1], tri[2]);
        }
    }
    ext.finish(m, &next);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.vertices == null or m.indices == null or m.normals == null or m.colors == null or m.texcoords == null or m.texcoords2 != null or m.tangents != null) return;
    if (std.mem.eql(u8, file, "frontier_bend/bend_cactus.glb")) return pear(m, detail >= 2, cap);
    if (std.mem.eql(u8, file, "forest_race_road/stand.glb")) return grove(m, detail >= 2, cap);
    if (std.mem.eql(u8, file, "forest_race_road/wall.glb")) return wall(m, detail >= 2, cap);
}
