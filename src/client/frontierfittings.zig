// Close-view additions to dryland props, built once in their own material.
// All locations are in the unscaled local frames of the Frontier exports.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec = math.Vec3;
const v = math.vec;
const ext = @import("meshext.zig");
const Color = [4]u8;
const plain: [2]f32 = .{ 0.875, 0.913 };
const Kind = enum { cactus, saguaro, pear, gravel, drift, tumbleweed };

fn f(n: usize) f32 {
    return @floatFromInt(n);
}

fn pos(m: rl.Mesh, id: usize) Vec {
    const a = m.vertices[id * 3 ..][0..3];
    return v(a[0], a[1], a[2]);
}

const Mesh = struct {
    dst: rl.Mesh,
    vertex: usize,
    tri: usize,

    fn point(self: *Mesh, p: Vec, n: Vec, uv: [2]f32, c: Color) u16 {
        const i = self.vertex;
        const m = self.dst;
        m.vertices[i * 3 ..][0..3].* = .{ p.x, p.y, p.z };
        m.normals[i * 3 ..][0..3].* = .{ n.x, n.y, n.z };
        m.texcoords[i * 2 ..][0..2].* = uv;
        m.colors[i * 4 ..][0..4].* = c;
        if (m.texcoords2 != null) m.texcoords2[i * 2 ..][0..2].* = uv;
        if (m.tangents != null) {
            const t = n.cross(if (@abs(n.y) > 0.9) v(1, 0, 0) else math.up).normalize();
            m.tangents[i * 4 ..][0..4].* = .{ t.x, t.y, t.z, 1 };
        }
        self.vertex += 1;
        return @intCast(i);
    }

    fn face(self: *Mesh, a: u16, b: u16, c: u16) void {
        self.dst.indices[self.tri * 3 ..][0..3].* = .{ a, b, c };
        self.tri += 1;
    }

    fn facet(self: *Mesh, a: Vec, b: Vec, c: Vec, uv: [2]f32, tint: Color) void {
        const n = b.sub(a).cross(c.sub(a)).normalize();
        const i = self.point(a, n, uv, tint);
        const j = self.point(b, n, uv, tint);
        const k = self.point(c, n, uv, tint);
        self.face(i, j, k);
    }
};

const Crown = struct {
    base: Vec,
    radius: f32,
    lift: f32,
    count: usize,
    fn less(center: Vec, a: Vec, b: Vec) bool {
        return std.math.atan2(a.x - center.x, a.z - center.z) < std.math.atan2(b.x - center.x, b.z - center.z);
    }
};

const cactus = [_]Crown{
    .{ .base = v(-0.0145, 3.109, 0), .radius = 0.13, .lift = 0.111, .count = 14 },
    .{ .base = v(0.375, 2.508, -0.104), .radius = 0.069, .lift = 0.049, .count = 10 },
    .{ .base = v(-0.294, 1.665, -0.137), .radius = 0.059, .lift = 0.043, .count = 10 },
};
const saguaro = [_]Crown{
    .{ .base = v(0.025, 4.277, 0), .radius = 0.167, .lift = 0.169, .count = 16 },
    .{ .base = v(0.568, 3.2405, -0.016), .radius = 0.099, .lift = 0.088, .count = 10 },
    .{ .base = v(-0.407, 3.796, -0.203), .radius = 0.089, .lift = 0.068, .count = 10 },
    .{ .base = v(-0.137, 2.1045, 0.431), .radius = 0.081, .lift = 0.061, .count = 10 },
};

// Remove the original flat button and fan. Follow the actual rib vertices
// across every UV split, closing them into a domed tip with waning flutes.
fn crown(out: *Mesh, src: rl.Mesh, spec: Crown, rows: usize, limit: usize) bool {
    var ring: [16]Vec = undefined;
    var count: usize = 0;
    const radius = spec.radius * 1.35;
    points: for (0..@intCast(src.vertexCount)) |i| {
        const p = pos(src, i);
        if (@abs(p.y - spec.base.y) > 0.002 or p.sub(spec.base).flatLength() > radius) continue;
        for (ring[0..count]) |a| if (a.distance(p) < 0.00001) continue :points;
        if (count >= spec.count) return false;
        ring[count] = p;
        count += 1;
    }
    if (count != spec.count or out.vertex + count * rows + 1 > @as(usize, @intCast(out.dst.vertexCount))) return false;
    std.mem.sort(Vec, ring[0..count], spec.base, Crown.less);
    var kept: usize = 0;
    faces: for (0..out.tri) |i| {
        const ids = out.dst.indices[i * 3 ..][0..3].*;
        for (ids) |id| {
            const d = pos(out.dst, id).sub(spec.base);
            if (d.y > 0.002 and d.flatLength() < radius) continue :faces;
        }
        out.dst.indices[kept * 3 ..][0..3].* = ids;
        kept += 1;
    }
    if (kept + count * (rows * 2 - 1) > limit) return false;
    out.tri = kept;
    const start = out.vertex;
    for (0..rows) |j| {
        const t = f(j) / f(rows);
        const angle = 0.5 * std.math.pi * t;
        for (ring[0..count]) |a| {
            const radial = v(a.x - spec.base.x, 0, a.z - spec.base.z);
            const normal = radial.normalize();
            const width = std.math.lerp(radial.length(), spec.radius * 0.92, t);
            const p = if (j == 0) a else spec.base.add(normal.scale(width * @cos(angle))).add(math.up.scale(spec.lift * @sin(angle)));
            const n = normal.scale(@cos(angle)).add(math.up.scale(@sin(angle)));
            const shade = std.math.clamp((width / spec.radius - 0.66) * 62 + t * 15, 0, 35);
            const k: u8 = @intFromFloat(shade);
            _ = out.point(p, n, plain, .{ 97 + k, 103 + k, 47 + k, 255 });
        }
    }
    const top = out.point(spec.base.add(math.up.scale(spec.lift)), math.up, plain, .{ 136, 139, 82, 255 });
    for (0..rows) |j| for (0..count) |i| {
        const row = start + j * count;
        const a: u16 = @intCast(row + i);
        const b: u16 = @intCast(row + (i + 1) % count);
        if (j + 1 == rows) {
            out.face(a, b, top);
        } else {
            const step: u16 = @intCast(count);
            out.face(a, b, a + step);
            out.face(b, b + step, a + step);
        }
    };
    return true;
}

// The old broad faces are planar decagons with a hard chamfer. Follow the
// original outer landmarks with a periodic cubic, then roll the skin over
// the rim into gently convex cheeks. Keep one continuous areole UV island.
fn padPoint(src: rl.Mesh, pad: usize, i: usize) Vec {
    return pos(src, pad * 172 + (i % 10) * 6);
}

fn padRim(src: rl.Mesh, pad: usize, u: f32) Vec {
    const i: usize = @intFromFloat(u);
    const t = u - f(i);
    const a = padPoint(src, pad, i);
    const b = padPoint(src, pad, i + 1);
    const da = b.sub(padPoint(src, pad, i + 9)).scale(0.5);
    const db = padPoint(src, pad, i + 2).sub(a).scale(0.5);
    return a.lerp(b, t * t * (3 - 2 * t)).add(da.scale(t * (1 - t) * (1 - t))).sub(db.scale(t * t * (1 - t)));
}

// A pair of poles enclosing two or three latitude rings. The contour runs CCW
// when viewed from the last pole. The same winding works for the fruit.
fn shell(out: *Mesh, start: u16, steps: u16, rings: u16) void {
    const back = start + rings * steps;
    for (0..steps) |idx| {
        const a: u16 = @intCast(idx);
        const b = (a + 1) % steps;
        for (0..rings - 1) |r| {
            const s = start + steps * @as(u16, @intCast(r));
            out.face(s + a, s + b, s + a + steps);
            out.face(s + b, s + b + steps, s + a + steps);
        }
        out.face(start + b, start + a, back);
        out.face(back - steps + a, back - steps + b, back + 1);
    }
}

fn buildPad(out: *Mesh, src: rl.Mesh, j: usize, steps: u16) void {
    const start: u16 = @intCast(out.vertex);
    var center = Vec{};
    for (0..10) |i| center = center.add(padPoint(src, j, i).scale(0.1));
    const axis = padPoint(src, j, 5).sub(padPoint(src, j, 0)).normalize();
    const forward = padPoint(src, j, 2).sub(padPoint(src, j, 8)).cross(axis).normalize();
    const across = axis.cross(forward);
    const depth = 0.052 + 0.009 * @cos(f(j) * 1.43);
    const hue = 0.94 + 0.07 * @sin(f(j) + 0.7);
    const origin: [2]f32 = .{ 0.125, 0.654 };
    for (0..3) |r| for (0..steps) |k| {
        const u = f(k) * 10 / f(steps);
        const edge = padRim(src, j, u);
        const tangent = padRim(src, j, u + 0.07).sub(padRim(src, j, u + 9.93));
        const radial = tangent.cross(forward).normalize();
        const side = f(r) - 1;
        const d = edge.sub(center);
        const h = 0.5 + 1.28 * d.dot(axis);
        const body = d.scale(if (r == 1) 1 else 0.823 + 0.025 * @sin(u * 1.7 + f(j)));
        const p = center.add(body).add(forward.scale(side * depth * 0.72));
        const n = if (r == 1) radial else forward.scale(side).add(radial.scale(0.32)).normalize();
        const gain = hue * (0.82 + 0.17 * h + 0.042 * @sin(u * 2.6 + f(j)));
        const tint: Color = .{ @intFromFloat(187 * gain), @intFromFloat(210 * gain), @intFromFloat(198 * gain), 255 };
        const uv: [2]f32 = .{ origin[0] + 0.358 * body.dot(across), origin[1] - 0.241 * body.dot(axis) };
        _ = out.point(p, n, uv, tint);
    };
    for ([_]f32{ -1, 1 }) |s| _ = out.point(center.add(forward.scale(depth * s)), forward.scale(s), origin, .{ 178, 200, 188, 255 });
    shell(out, start, steps, 3);
}

fn pear(out: *Mesh, src: rl.Mesh, detail: u8) void {
    const high = detail >= 2;
    const low = detail == 0;
    out.vertex = 0;
    out.tri = 0;
    for (0..7) |i| buildPad(out, src, i, if (high) 20 else if (low) 12 else 15);
    // Keep the original seven bud positions but seat their stalks in the
    // nearest live rim. Some source fruits hovered in front of their pad.
    for ([_]usize{ 1, 1, 2, 2, 3, 6, 4 }, 0..) |parent, j| {
        const off = 1204 + 54 * j;
        var bud = Vec{};
        var root = Vec{};
        for (0..6) |i| {
            bud = bud.add(pos(src, off + 48 + i).scale(1.0 / 6.0));
            root = root.add(pos(src, off + 4 * i).scale(1.0 / 6.0));
        }
        var socket = padPoint(src, parent, 5);
        for (0..21) |i| {
            const p = padRim(src, parent, 2.5 + 0.25 * f(i));
            if (p.distance(root) < socket.distance(root)) socket = p;
        }
        const closed = j == 4 or j == 5;
        root = socket.lerp(padPoint(src, parent, 0), 0.067);
        bud = bud.lerp(socket, if (closed) 0.31 else 0.15);
        const axis = bud.sub(root).normalize();
        const x = axis.cross(v(0, 0, 1)).normalize();
        const z = axis.cross(x);
        const steps: u16 = if (high) 9 else 7;
        const start: u16 = @intCast(out.vertex);
        const coral = j == 2 or j == 3;
        const blush: Color = if (coral) .{ 203, 84, 64, 255 } else .{ 188, 64, 95, 255 };
        const radius: f32 = if (closed) 0.033 else 0.044 + 0.004 * @sin(f(j) * 3.9);
        const heights: []const f32 = if (low) &.{ 0.28, 0.69 } else &.{ 0.24, 0.63, 0.9 };
        for (heights, 0..) |h, row| for (0..steps) |k| {
            const a = f(k) * std.math.tau / f(steps) + f(j);
            const dir = x.scale(@cos(a)).add(z.scale(@sin(a)));
            const width = ([_]f32{ 0.68, 1, 0.70 })[row] * radius;
            const n = dir.add(axis.scale(([_]f32{ -0.62, 0.06, 0.89 })[row])).normalize();
            _ = out.point(root.lerp(bud, h).add(dir.scale(width)), n, plain, if (row == 0) .{ 109, 64, 55, 255 } else blush);
        };
        _ = out.point(root, axis.scale(-1), plain, .{ 95, 64, 46, 255 });
        _ = out.point(bud, axis, plain, .{ 227, 123, 76, 255 });
        shell(out, start, steps, @intCast(heights.len));
        if (closed or low) continue;
        const blades: usize = if (high) 8 else 5;
        for (0..blades) |i| {
            const a = f(i) * std.math.tau / f(blades) + f(j);
            const dir = x.scale(@cos(a)).add(z.scale(@sin(a)));
            const side = axis.cross(dir).scale(0.015);
            const heel = bud.add(dir.scale(0.009)).sub(axis.scale(0.015));
            const mid = bud.add(dir.scale(radius * 0.73)).add(axis.scale(0.008));
            const tip = bud.add(dir.scale(radius * 1.07)).add(axis.scale(0.022 + 0.009 * @sin(f(i) * 5)));
            const left = mid.sub(side);
            const right = mid.add(side);
            const light: Color = if (coral) .{ 239, 127, 84, 255 } else .{ 221, 93, 115, 255 };
            out.facet(heel, left, tip, plain, light);
            out.facet(heel, tip, right, plain, light);
            out.facet(heel, right, left, plain, blush);
            out.facet(left, right, tip, plain, blush);
        }
    }
    // Preserve the separate ground stone.
    for (700..711) |i| {
        const a: u16 = @intCast(out.vertex);
        for (src.indices[i * 3 ..][0..3]) |id| {
            const n = src.normals[id * 3 ..][0..3];
            _ = out.point(pos(src, id), v(n[0], n[1], n[2]), plain, src.colors[id * 4 ..][0..4].*);
        }
        out.face(a, a + 1, a + 2);
    }
}

// Project chips onto the actual drift triangles, including the eroded toes.
fn surface(m: rl.Mesh, p: Vec) f32 {
    var y: f32 = -1;
    for (0..@intCast(m.triangleCount)) |i| {
        const tri = m.indices[3 * i ..][0..3];
        const a = pos(m, tri[0]);
        const b = pos(m, tri[1]).sub(a);
        const c = pos(m, tri[2]).sub(a);
        const q = p.sub(a);
        const det = b.x * c.z - b.z * c.x;
        if (@abs(det) < 0.000001) continue;
        const u = (q.x * c.z - q.z * c.x) / det;
        const w = (b.x * q.z - b.z * q.x) / det;
        if (u >= 0 and w >= 0 and u + w <= 1) y = @max(y, a.y + u * b.y + w * c.y);
    }
    return y;
}

fn rubble(out: *Mesh, src: rl.Mesh, drift: bool, high: bool) void {
    const bank = [_]Vec{ v(-2.575, 0, -0.94), v(-1.559, 0, 1.265), v(-0.451, 0, -1.473), v(0.513, 0, 1.54), v(1.647, 0, -1.219), v(2.4, 0, 0.71) };
    const bed = [_]Vec{ v(0.382, 0, 0.254), v(-0.373, 0, 0.392), v(0.238, 0, -0.424), v(0.465, 0, 0.484), v(-0.639, 0, -0.225) };
    const sites: []const Vec = if (drift) &bank else &bed;
    const count: usize = if (drift) (if (high) 36 else 18) else (if (high) 16 else 8);
    for (0..count) |i| {
        const anchor = sites[i % sites.len];
        const a = 2.39996 * f(i) + 0.38;
        const r = (if (drift) @as(f32, 0.137) else 0.057) * (0.73 + 0.23 * @sin(3.3 * a));
        const reach = if (drift) (0.22 + 0.046 * f(i / sites.len)) else (0.155 + 0.043 * f(i / sites.len));
        var center = anchor.add(math.flatDir(a).scale(reach));
        if (drift) center.z = anchor.z - std.math.sign(anchor.z) * @abs(center.z - anchor.z);
        if (!drift and (@abs(center.x) + r > 0.72 or @abs(center.z) + r > 0.65)) center = anchor.sub(math.flatDir(a).scale(reach));
        center.y = if (drift) surface(src, center) else 0;
        if (center.y < 0) continue;
        const apex = center.add(v(0.13 * r, 0.42 * r, -0.09 * r));
        var edge: [5]Vec = undefined;
        for (&edge, 0..) |*p, j| {
            const angle = a + f(j) * std.math.tau / 5;
            const d = math.flatDir(angle).scale(r * (0.86 + 0.21 * @cos(angle * 3.5)));
            p.* = center.add(v(d.x, 0, d.z * 0.73));
            const ground = if (drift) surface(src, p.*) else 0;
            p.y = if (ground < 0) -0.01 else @min(ground, center.y) - 0.15 * r;
        }
        for (edge, 0..) |p, j| {
            const gray: u8 = @intFromFloat(166 + 19 * @sin(a * 2.4) + 9 * @cos(f(j)));
            const uv: [2]f32 = if (drift) .{ 0.13 + 0.07 * @cos(a), 0.274 } else .{ 0.351, 0.455 + 0.052 * @sin(a) };
            out.facet(apex, p, edge[(j + 1) % 5], uv, .{ gray, gray + 3, gray + 1, 249 });
        }
    }
}

// Old dry wood visible through the fine twig cards. Use the opaque bark
// strip in the existing plants atlas so these forks share the same pass.
fn tumbleweed(out: *Mesh, high: bool) void {
    const root = v(-0.031, 0.061, 0.023);
    const uv: [2]f32 = .{ 0.09375, 0.45 };
    const count: usize = if (high) 10 else 5;
    for (0..count) |i| {
        const a = 2.39996 * f(i);
        const d = math.flatDir(a);
        const mid = root.add(d.scale(0.09 + 0.024 * @sin(a))).add(math.up.scale(0.205 + 0.048 * @cos(3 * a)));
        const tip = mid.add(math.flatDir(a + 0.58).scale(0.153)).add(math.up.scale(0.128 + 0.096 * @sin(2 * a)));
        var low: [3]Vec = undefined;
        var high_ring: [3]Vec = undefined;
        for (0..3) |k| {
            const offset = math.flatDir(a + f(k) * std.math.tau / 3);
            low[k] = root.add(offset.scale(0.019));
            high_ring[k] = mid.add(offset.scale(0.009));
        }
        for (0..3) |k| {
            const j = (k + 1) % 3;
            const bark: Color = .{ 222, 193, 148, 255 };
            out.facet(low[k], low[j], high_ring[k], uv, bark);
            out.facet(low[j], high_ring[j], high_ring[k], uv, bark);
            out.facet(high_ring[k], high_ring[j], tip, uv, .{ 249, 227, 183, 255 });
        }
    }
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (model.meshCount != 1 or !std.mem.startsWith(u8, file, "frontier/") or !std.mem.endsWith(u8, file, ".glb")) return;
    const kind = std.meta.stringToEnum(Kind, file["frontier/".len .. file.len - 4]) orelse return;
    if (detail == 0 and kind != .pear) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.vertices == null or m.normals == null or m.colors == null or m.texcoords == null or m.indices == null) return;
    const n: usize = @intCast(m.triangleCount);
    const high = detail >= 2;
    const extra: usize = switch (kind) {
        .cactus, .saguaro => cap -| n,
        .pear => if (high) 678 else if (detail == 0) 0 else 324,
        .gravel => if (high) 80 else 40,
        .drift => if (high) 180 else 90,
        .tumbleweed => if (high) 90 else 45,
    };
    if (n + extra > cap or (extra == 0 and kind != .pear)) return;
    if (kind == .pear and (m.vertexCount != 1615 or n != 711)) return;
    var out = Mesh{ .dst = ext.begin(m, if (kind == .pear) 0 else 3 * extra, extra) orelse return, .vertex = @intCast(m.vertexCount), .tri = n };
    switch (kind) {
        .cactus, .saguaro => {
            const tips: []const Crown = if (kind == .cactus) &cactus else &saguaro;
            for (tips) |tip| {
                if (!crown(&out, m.*, tip, if (high) 6 else 4, cap)) {
                    rl.UnloadMesh(out.dst);
                    return;
                }
            }
        },
        .pear => pear(&out, m.*, detail),
        .gravel, .drift => rubble(&out, m.*, kind == .drift, high),
        .tumbleweed => tumbleweed(&out, high),
    }
    out.dst.triangleCount = @intCast(out.tri);
    out.dst.vertexCount = @intCast(out.vertex);
    ext.finish(m, &out.dst);
}
