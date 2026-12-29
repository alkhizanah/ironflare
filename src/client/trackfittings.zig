// Roadside vegetation, built once on the near mesh. No new material slots,
// alpha layers on the grasses, or changes to the collision/LOD assets.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const ext = @import("meshext.zig");

fn pos(m: rl.Mesh, i: usize) Vec3 {
    return math.vec(m.vertices[3 * i], m.vertices[3 * i + 1], m.vertices[3 * i + 2]);
}

fn put(m: rl.Mesh, i: usize, p: Vec3, n: Vec3) void {
    m.vertices[3 * i ..][0..3].* = .{ p.x, p.y, p.z };
    m.normals[3 * i ..][0..3].* = .{ n.x, n.y, n.z };
}

fn rotate(v: Vec3, c: f32, s: f32) Vec3 {
    return math.vec(v.x * c - v.z * s, v.y, v.x * s + v.z * c);
}

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

// The generator's nine-point sprays have a folded midrib from 3 through 5.
// Bridge empty angles between tiers with a drooping lateral. On High, fork
// from the existing midrib too, keeping the top leader free of extra growth.
fn conifer(m: *rl.Mesh, scotch: bool, high: bool, budget: usize) void {
    const Sprig = struct { v: usize, idx: usize };
    var sprigs: [48]Sprig = undefined;
    var count: usize = 0;
    const size: usize = @intCast(m.triangleCount * 3);
    var i: usize = 0;
    while (i < size and count < sprigs.len) {
        const base: usize = m.indices[i];
        var last = base;
        const first = i;
        while (i < size) : (i += 3) {
            const tri = m.indices[i..][0..3];
            if (@min(tri[0], tri[1], tri[2]) > last) break;
            last = @max(last, tri[0], tri[1], tri[2]);
        }
        if (i == first) return;
        if (last != base + 8 or i - first != 24 or last >= m.vertexCount) continue;
        if (m.texcoords[(base + 3) * 2] > 0.02 or m.texcoords[(base + 5) * 2] < 0.98) continue;
        const root = pos(m.*, base + 3);
        if (root.y < 1.7 or root.y > 22.5 or (scotch and root.y > 21.1)) continue;
        sprigs[count] = .{ .v = base, .idx = first };
        count += 1;
    }
    const n = @min(budget / 8, count * @as(usize, if (high) 2 else 1));
    if (n == 0) return;
    var next = ext.begin(m, n * 9, n * 8) orelse return;
    const box = rl.GetMeshBoundingBox(m.*);
    for (0..n) |j| {
        const src = sprigs[j % count];
        const fork = j >= count;
        const root = pos(m.*, src.v + 3);
        const start = if (fork) root.lerp(pos(m.*, src.v + 4), 0.81) else root;
        const wave = @sin(f(src.v) * 0.771);
        const direction: f32 = if (src.v % 3 == 0) -1 else 1;
        const yaw = if (fork) -direction * (0.71 + 0.24 * wave) else direction * (1.81 + 0.55 * wave);
        const c = @cos(yaw);
        const s = @sin(yaw);
        const reach = if (fork) 0.48 + wave * 0.08 else 0.87 + wave * 0.11;
        const at: usize = @as(usize, @intCast(m.vertexCount)) + j * 9;
        for (0..9) |k| {
            const a = src.v + k;
            const b = at + k;
            const d = rotate(pos(m.*, a).sub(root), c, s).scale(reach);
            var p = start.add(d);
            const t = m.texcoords[2 * a];
            // Fir tips hang under their shoulders. Scotch shoots reach up
            // unevenly, opening small gaps above the exposed red branches.
            p.y += d.flatLength() * (if (scotch) 0.12 + 0.17 * wave else 0.16 - 0.29 * t * t + 0.10 * wave);
            p.x = std.math.clamp(p.x, box.min.x, box.max.x);
            p.y = std.math.clamp(p.y, box.min.y, box.max.y);
            p.z = std.math.clamp(p.z, box.min.z, box.max.z);
            const normal = m.normals[3 * a ..][0..3];
            put(next, b, p, rotate(math.vec(normal[0], normal[1], normal[2]), c, s));
            next.texcoords[2 * b ..][0..2].* = m.texcoords[2 * a ..][0..2].*;
            const light = 0.85 + 0.23 * t + 0.09 * wave;
            for (0..3) |q| next.colors[4 * b + q] = @intFromFloat(@min(255, f(m.colors[4 * a + q]) * light));
            next.colors[4 * b + 3] = m.colors[4 * a + 3];
        }
        for (m.indices[src.idx..][0..24], 0..) |v, k| next.indices[size + j * 24 + k] = @intCast(at + v - src.v);
    }
    ext.finish(m, &next);
}

// Bend the existing atlas rectangles into ridges running up each fan.
// Reuse their original outside edges and interpolate the UVs at the crease.
fn fold(m: *rl.Mesh, budget: usize, straw: bool) void {
    const verts: usize = @intCast(m.vertexCount);
    const tris: usize = @intCast(m.triangleCount);
    if (verts != tris * 2 or verts % 4 != 0) return;
    const n = @min(verts / 4, budget / 2);
    if (n == 0) return;
    for (0..verts / 4) |i| {
        for ([_]u16{ 0, 1, 2, 0, 2, 3 }, 0..) |v, j| if (m.indices[6 * i + j] != i * 4 + v) return;
    }
    var next = ext.begin(m, n * 2, n * 2) orelse return;
    for (0..n) |i| {
        // Interleave the big and small rooted groups on Medium.
        const card = i * (verts / 4) / n;
        const a: u16 = @intCast(4 * card);
        const b: u16 = @intCast(verts + 2 * i);
        const across = pos(m.*, a + 1).sub(pos(m.*, a));
        const wave = @cos(f(card) * 2.76);
        const lean = across.cross(math.up).scale((if (straw) @as(f32, 0.18) else 0.14) * wave);
        const t = 0.5 + 0.12 * @sin(f(card) * 4.51);
        for (0..2) |k| {
            const left: usize = if (k == 0) a else a + 3;
            const right: usize = if (k == 0) a + 1 else a + 2;
            const v = b + k;
            var p = pos(m.*, left).lerp(pos(m.*, right), t);
            p = p.add(lean.scale(if (k == 0) 0.22 else 1));
            if (k != 0) p.y -= 0.04 * across.length() * (1 + wave * 0.7);
            const normal = m.normals[3 * left ..][0..3];
            put(next, v, p, math.vec(normal[0], normal[1], normal[2]).add(lean.scale(0.6)).normalize());
            for (0..2) |q| next.texcoords[2 * v + q] = std.math.lerp(m.texcoords[2 * left + q], m.texcoords[2 * right + q], t);
            next.colors[4 * v ..][0..4].* = m.colors[left * 4 ..][0..4].*;
        }
        next.indices[6 * card ..][0..6].* = .{ a, b, b + 1, a, b + 1, a + 3 };
        next.indices[tris * 3 + 6 * i ..][0..6].* = .{ b, a + 1, a + 2, b, a + 2, b + 1 };
    }
    ext.finish(m, &next);
}

// The existing mesquite has two long leaders under four canopy lobes.
// Taper smaller limbs from those leaders into the unsupported outer lobes.
fn mesquite(m: *rl.Mesh, budget: usize) void {
    if (m.vertexCount != 68 or m.triangleCount != 34) return;
    const Limb = struct { a: Vec3, b: Vec3, r: f32 };
    const limbs = [_]Limb{
        .{ .a = math.vec(0.29, 1.37, 0.0), .b = math.vec(0.49, 2.65, 0.72), .r = 0.083 },
        .{ .a = math.vec(-0.32, 2.11, 0.20), .b = math.vec(-1.45, 2.89, 0.64), .r = 0.068 },
        .{ .a = math.vec(0.83, 2.24, -0.32), .b = math.vec(1.69, 3.02, -0.21), .r = 0.06 },
        .{ .a = math.vec(-0.91, 3.0, 0.38), .b = math.vec(-0.60, 3.77, -0.45), .r = 0.049 },
        .{ .a = math.vec(0.42, 2.22, 0.48), .b = math.vec(0.06, 2.89, 1.02), .r = 0.047 },
    };
    const count: usize = @min(budget / 6, limbs.len);
    if (count == 0) return;
    var next = ext.begin(m, count * 8, count * 6) orelse return;
    for (limbs[0..count], 0..) |limb, k| {
        const axis = limb.b.sub(limb.a).normalize();
        const x = axis.cross(math.up).normalize();
        const z = axis.cross(x);
        for (0..4) |j| {
            const theta = std.math.tau * f(j % 3) / 3;
            const normal = x.scale(@cos(theta)).add(z.scale(@sin(theta)));
            const v = 68 + 8 * k + 2 * j;
            for (0..2) |end| {
                const p = if (end == 0) limb.a.add(normal.scale(limb.r)) else limb.b.add(normal.scale(limb.r * 0.26));
                put(next, v + end, p, normal);
                next.texcoords[(v + end) * 2 ..][0..2].* = .{ 0.482 + 0.012 * f(j), if (end == 0) 0.93 else 0.57 };
                next.colors[(v + end) * 4 ..][0..4].* = if (end == 0) .{ 142, 141, 138, 255 } else .{ 172, 171, 160, 255 };
            }
            if (j < 3) {
                const start = 102 + 18 * k + 6 * j;
                const a: u16 = @intCast(v);
                next.indices[start..][0..6].* = .{ a, a + 2, a + 1, a + 1, a + 2, a + 3 };
            }
        }
    }
    ext.finish(m, &next);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1) return;
    if (!std.mem.startsWith(u8, file, "forest_race_road/") and !std.mem.startsWith(u8, file, "desert_race_road/")) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.vertices == null or m.indices == null or m.normals == null or m.colors == null or m.texcoords == null or m.texcoords2 != null or m.tangents != null) return;
    const budget = cap -| @as(usize, @intCast(m.triangleCount));
    if (std.mem.eql(u8, file, "forest_race_road/fir.glb")) return conifer(m, false, detail >= 2, budget);
    if (std.mem.eql(u8, file, "forest_race_road/scotch.glb")) return conifer(m, true, detail >= 2, budget);
    if (std.mem.eql(u8, file, "desert_race_road/mesquite.glb")) return mesquite(m, budget);
    const straw = std.mem.eql(u8, file, "desert_race_road/straw.glb");
    if (straw or std.mem.eql(u8, file, "desert_race_road/sage_b.glb") or std.mem.eql(u8, file, "forest_race_road/scrub.glb")) fold(m, budget, straw);
}
