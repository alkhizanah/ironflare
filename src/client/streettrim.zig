// Close-range construction for small street props. Append to the original
// material slots after AO. No new instances, textures or per-frame work.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const v = math.vec;
const ext = @import("meshext.zig");
const Color = [4]u8;

fn pos(m: rl.Mesh, i: usize) Vec3 {
    const p = m.vertices[i * 3 ..][0..3];
    return v(p[0], p[1], p[2]);
}

const Writer = struct {
    mesh: rl.Mesh,
    vn: usize,
    tn: usize,

    fn start(m: *rl.Mesh, count: usize) ?Writer {
        return .{ .mesh = ext.begin(m, count * 3, count) orelse return null, .vn = @intCast(m.vertexCount), .tn = @intCast(m.triangleCount) };
    }

    fn finish(w: *Writer, m: *rl.Mesh) void {
        std.debug.assert(w.tn <= w.mesh.triangleCount and w.vn <= w.mesh.vertexCount);
        w.mesh.vertexCount = @intCast(w.vn);
        w.mesh.triangleCount = @intCast(w.tn);
        ext.finish(m, &w.mesh);
    }

    fn face(w: *Writer, a: u16, b: u16, c: u16) void {
        w.mesh.indices[w.tn * 3 ..][0..3].* = .{ a, b, c };
        w.tn += 1;
    }

    fn poly(w: *Writer, p: []const Vec3, color: Color) void {
        const n = p[1].sub(p[0]).cross(p[2].sub(p[0])).normalize();
        const base: u16 = @intCast(w.vn);
        for (p) |a| {
            const i = w.vn;
            w.mesh.vertices[i * 3 ..][0..3].* = .{ a.x, a.y, a.z };
            w.mesh.normals[i * 3 ..][0..3].* = .{ n.x, n.y, n.z };
            w.mesh.colors[i * 4 ..][0..4].* = color;
            w.mesh.texcoords[i * 2 ..][0..2].* = .{ 0.5 + 0.66 * a.x + 0.18 * a.z, 0.88 - 0.7 * a.y + 0.1 * a.z };
            w.vn += 1;
        }
        w.face(base, base + 1, base + 2);
        if (p.len == 4) w.face(base, base + 2, base + 3);
    }
};

fn angle(i: usize, n: usize) f32 {
    return 2 * std.math.pi * @as(f32, @floatFromInt(i % n)) / @as(f32, @floatFromInt(n));
}

fn radial(a: f32, r: f32, y: f32) Vec3 {
    return v(r * @cos(a), y, r * @sin(a));
}

const Ring = struct { r: f32, y: f32, color: Color = .{ 0, 0, 0, 119 } };

fn lathe(w: *Writer, n: usize, rings: []const Ring) void {
    for (rings[0 .. rings.len - 1], rings[1..]) |lo, hi| {
        for (0..n) |i| {
            const a = angle(i, n);
            const b = angle(i + 1, n);
            w.poly(&.{ radial(a, lo.r, lo.y), radial(a, hi.r, hi.y), radial(b, hi.r, hi.y), radial(b, lo.r, lo.y) }, lo.color);
        }
    }
}

// Replace the five flat faces with a moulded octagonal rubber foot.
fn corner(i: usize, r: f32, y: f32) Vec3 {
    const side = i % 8;
    const a = angle(side / 2, 4);
    const b = if (side % 2 == 0) 0.031 - r else r - 0.031;
    return v(r * @cos(a) - b * @sin(a), y, r * @sin(a) + b * @cos(a));
}

fn cone(m: *rl.Mesh, high: bool, budget: usize) void {
    if (m.vertexCount != 525 or m.triangleCount != 371 or @abs(@abs(m.vertices[0]) - 0.212) > 0.01) return;
    const n: usize = if (high) 26 else 12;
    const added = 40 + 12 * n;
    if (added - 10 > budget) return;
    var w = Writer.start(m, added - 10) orelse return;
    w.tn = 0;
    for (0..w.vn) |i| {
        const y = &w.mesh.vertices[3 * i + 1];
        if (y.* > 0.678) y.* = 0.669;
    }
    for (10..371) |i| {
        const ids = m.indices[i * 3 ..][0..3];
        w.face(ids[0], ids[1], ids[2]);
    }
    for (0..8) |i| {
        const j = i + 1;
        w.poly(&.{ corner(i, 0.212, 0), corner(i, 0.2199, 0.031), corner(j, 0.2199, 0.031), corner(j, 0.212, 0) }, .{ 31, 33, 34, 119 });
        w.poly(&.{ corner(i, 0.2199, 0.031), corner(i, 0.211, 0.04), corner(j, 0.211, 0.04), corner(j, 0.2199, 0.031) }, .{ 56, 58, 57, 119 });
        w.poly(&.{ corner(i, 0.211, 0.04), v(0, 0.04, 0), corner(j, 0.211, 0.04) }, .{ 41, 42, 43, 119 });
    }
    lathe(&w, n, &.{
        .{ .r = 0.037, .y = 0.657, .color = .{ 175, 78, 35, 119 } },
        .{ .r = 0.036, .y = 0.671, .color = .{ 197, 97, 46, 119 } },
        .{ .r = 0.031, .y = 0.6799, .color = .{ 219, 124, 66, 119 } },
        .{ .r = 0.023, .y = 0.6799, .color = .{ 72, 36, 24, 119 } },
        .{ .r = 0.0215, .y = 0.670 },
    });
    for ([_]Ring{ .{ .r = 0.115, .y = 0.341 }, .{ .r = 0.0795, .y = 0.501 } }) |edge| {
        lathe(&w, n, &.{ .{ .r = edge.r, .y = edge.y, .color = .{ 206, 209, 199, 119 } }, .{ .r = edge.r - 0.004, .y = edge.y + 0.0035 } });
    }
    w.finish(m);
}

fn drum(m: *rl.Mesh, high: bool, budget: usize) void {
    if (m.vertexCount != 673 or m.triangleCount != 510) return;
    const n: usize = if (high) 40 else 20;
    if (n * 12 > budget) return;
    var w = Writer.start(m, n * 12) orelse return;
    // Lift the baked shadow progressively toward the bottom crimp, keeping
    // contact and the two fittings on the lid intact.
    for (0..w.vn) |i| {
        const y = m.vertices[3 * i + 1];
        if (y < 0.02 or y > 0.32) continue;
        const lift = (0.32 - y) * 100;
        for (w.mesh.colors[i * 4 ..][0..3]) |*c| c.* +|= @intFromFloat(lift);
    }
    lathe(&w, n, &.{
        .{ .r = 0.289, .y = 0.856, .color = .{ 131, 142, 149, 119 } },
        .{ .r = 0.294, .y = 0.881, .color = .{ 163, 175, 180, 119 } },
        .{ .r = 0.282, .y = 0.898, .color = .{ 188, 196, 198, 119 } },
        .{ .r = 0.254, .y = 0.898 },
    });
    lathe(&w, n, &.{
        .{ .r = 0.271, .y = 0.001, .color = .{ 61, 64, 65, 119 } },
        .{ .r = 0.29, .y = 0.01, .color = .{ 86, 91, 93, 119 } },
        .{ .r = 0.295, .y = 0.023, .color = .{ 119, 126, 130, 119 } },
        .{ .r = 0.289, .y = 0.039 },
    });
    w.finish(m);
}

// Grow each cluster from its own soil contact. Keep the alpha-tested sprays
// as the background foliage. The new stems and cupped corollas are opaque.
fn bloom(w: *Writer, root: Vec3, tip: Vec3, phi: f32, cream: bool) void {
    for (0..3) |i| {
        const a = phi + angle(i, 3);
        const b = phi + angle(i + 1, 3);
        w.poly(&.{ root.add(radial(a, 0.003, 0)), tip.add(radial(a, 0.0018, 0)), tip.add(radial(b, 0.0018, 0)), root.add(radial(b, 0.003, 0)) }, .{ 72, 100, 39, 55 });
    }
    for (0..3) |i| {
        const a = phi + angle(i, 3);
        const joint = root.lerp(tip, 0.19 + 0.21 * @as(f32, @floatFromInt(i)));
        const blade = joint.add(radial(a, 0.055, 0.022));
        const fold = joint.add(radial(a, 0.027, 0.021));
        const side = radial(a + std.math.pi / 2.0, 0.013, -0.007);
        w.poly(&.{ joint, fold.add(side), blade }, .{ 74, 112, 47, 55 });
        w.poly(&.{ joint, blade, fold.add(v(-side.x, side.y, -side.z)) }, .{ 96, 132, 54, 55 });
    }
    for (0..5) |i| {
        const a = phi + angle(i, 5);
        const p = tip.add(radial(a, 0.023, 0.011 + 0.004 * @cos(3 * a)));
        const color: Color = if (cream) .{ 251, 207, 97, 55 } else .{ 229, 104, 134, 55 };
        w.poly(&.{ tip, tip.add(radial(a + 0.57, 0.014, 0.005)), p, tip.add(radial(a - 0.57, 0.014, 0.005)) }, color);
    }
}

fn flowers(m: *rl.Mesh, sprays: *rl.Mesh, bed: bool, high: bool, budget: usize) void {
    if (sprays.vertices == null or (if (bed) sprays.vertexCount != 446 or m.vertexCount != 333 else sprays.vertexCount != 257 or m.vertexCount != 851)) return;
    const groups: usize = if (bed) 9 else 4;
    const repeats: usize = if (bed) (if (high) @as(usize, 2) else 1) else (if (high) @as(usize, 8) else 4);
    const count = groups * repeats * 22;
    if (count > budget) return;
    var w = Writer.start(m, count) orelse return;
    // The atlas soil patch and stem roots share the original flat Y. Sink
    // both together inside the coping, leaving the opaque backing in place.
    // Rake the taller sprays outward along one edge of the timber bed.
    if (ext.begin(sprays, 0, 0)) |copy| {
        var plants = copy;
        const floor: f32 = if (bed) 0.276 else 0.3744;
        // The concrete backing is at 0.367 m. Leave 3 mm between it and the soil.
        const drop: f32 = if (bed) 0.023 else 0.004;
        for (0..@as(usize, @intCast(plants.vertexCount))) |id| {
            const p = pos(plants, id);
            const height = math.clamp01((p.y - floor) / 0.087);
            plants.vertices[3 * id + 1] -= drop * (1 - height);
            if (!bed or id < 14) continue;
            const spill = math.clamp01((p.x - 0.16) / 0.19) * height;
            plants.vertices[3 * id] = @min(0.493, p.x * 0.94 + 0.071 * spill);
            plants.vertices[3 * id + 2] *= 0.94;
        }
        ext.finish(sprays, &plants);
    }
    for (0..groups) |i| {
        for (0..repeats) |j| {
            const id = if (bed) 17 + 48 * i + 12 * j else 5 + 63 * i + 8 * (j % 4);
            const anchor = pos(sprays.*, id);
            const phi = 2.39996 * @as(f32, @floatFromInt(i * 9 + j));
            const offset: f32 = if (bed) 0.031 else if (j < 4) 0.012 else 0.055;
            var tip = anchor.add(radial(phi, offset, if (bed) -0.015 else 0.012 + 0.009 * @sin(phi)));
            tip.x = std.math.clamp(tip.x, -0.432, 0.432);
            tip.y = @min(tip.y, if (bed) @as(f32, 0.388) else 0.472);
            const root = v(std.math.clamp(anchor.x, -0.425, 0.425), if (bed) 0.245 else 0.348, anchor.z);
            bloom(&w, root, tip, phi, if (bed) i % 3 == 1 else i == 2);
        }
    }
    w.finish(m);
}

// Choose splits using only the edge endpoints. Adjacent triangles, including
// duplicates on UV seams, therefore agree on the bent edge of each garment.
fn split(m: rl.Mesh, a: usize, b: usize, width: f32) bool {
    const p = pos(m, a);
    const q = pos(m, b);
    const y = @min(p.y, q.y);
    return @max(@abs(p.x), @abs(q.x)) < 1.79 and y > 0.235 and y < 0.99 and @abs(p.x - q.x) > width;
}

fn midpoint(w: *Writer, a: usize, b: usize) u16 {
    const i = w.vn;
    const m = w.mesh;
    for (0..3) |k| {
        m.vertices[i * 3 + k] = (m.vertices[a * 3 + k] + m.vertices[b * 3 + k]) * 0.5;
        m.normals[i * 3 + k] = (m.normals[a * 3 + k] + m.normals[b * 3 + k]) * 0.5;
        m.colors[i * 4 + k] = @intCast((@as(u16, m.colors[a * 4 + k]) + m.colors[b * 4 + k]) / 2);
    }
    m.colors[i * 4 + 3] = m.colors[a * 4 + 3];
    for (0..2) |k| m.texcoords[i * 2 + k] = (m.texcoords[a * 2 + k] + m.texcoords[b * 2 + k]) * 0.5;
    w.vn += 1;
    return @intCast(i);
}

fn laundry(m: *rl.Mesh, island: bool, high: bool, budget: usize) void {
    const width: f32 = if (!high) 0.1 else if (island) 0.05 else 0.008;
    const tris: usize = @intCast(m.triangleCount);
    var extra: usize = 0;
    for (0..tris) |i| {
        const ids = m.indices[i * 3 ..][0..3];
        for (0..3) |j| extra += @intFromBool(split(m.*, ids[j], ids[(j + 1) % 3], width));
    }
    if (extra == 0 or extra > budget) return;
    var w = Writer{ .mesh = ext.begin(m, extra, extra) orelse return, .vn = @intCast(m.vertexCount), .tn = 0 };
    for (0..tris) |i| {
        const ids = m.indices[i * 3 ..][0..3];
        var mid = [_]u16{ 0, 0, 0 };
        var count: usize = 0;
        for (0..3) |j| {
            const a = ids[j];
            const b = ids[(j + 1) % 3];
            if (split(m.*, a, b, width)) {
                mid[j] = midpoint(&w, a, b);
                count += 1;
            }
        }
        if (count == 0) {
            w.face(ids[0], ids[1], ids[2]);
        } else if (count == 3) {
            for (0..3) |j| w.face(ids[j], mid[j], mid[(j + 2) % 3]);
            w.face(mid[0], mid[1], mid[2]);
        } else {
            var first: usize = 0;
            while (mid[first] == 0 or mid[(first + 2) % 3] != 0) first += 1;
            const b = (first + 1) % 3;
            const c = (first + 2) % 3;
            w.face(ids[first], mid[first], ids[c]);
            if (count == 1) w.face(mid[first], ids[b], ids[c]) else {
                w.face(mid[first], mid[b], ids[c]);
                w.face(mid[first], ids[b], mid[b]);
            }
        }
    }
    // The clothesline and pegs stay fixed. A broad bow and smaller wrinkles
    // share the direction of the breeze and fade out at the attachment.
    for (0..w.vn) |i| {
        const p = pos(w.mesh, i);
        const normal = w.mesh.normals[i * 3 ..][0..3];
        if (@abs(p.x) >= 1.79 or p.y <= 0.235 or p.y >= 1.015) continue;
        const amount = math.clamp01((1.015 - p.y) * 3.5);
        const phase = 24 * p.x + 3 * p.y + 1.3 * @sin(7 * p.x);
        const fold = 0.017 * amount;
        const slope = fold * @cos(phase) * (24 + 9.1 * @cos(7 * p.x));
        const n = v(normal[0] - normal[2] * slope, normal[1] - normal[2] * 3 * fold * @cos(phase), normal[2]).normalize();
        normal.* = .{ n.x, n.y, n.z };
        w.mesh.vertices[i * 3 + 1] += amount * amount * 0.011 * @sin(15 * p.x + 4 * p.y);
        const z = p.z + fold * (0.85 + @sin(phase));
        w.mesh.vertices[i * 3 + 2] = if (island) std.math.clamp(z, -0.13, 0.291) else std.math.clamp(z, -0.23, 0.23);
    }
    w.finish(m);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount < 1) return;
    const bed = std.mem.eql(u8, file, "japan/bed.glb");
    const planter = std.mem.eql(u8, file, "japan/planter.glb");
    const island = std.mem.eql(u8, file, "islands/laundry.glb");
    const cloth = island or std.mem.eql(u8, file, "japan/laundry.glb");
    const barrel = std.mem.eql(u8, file, "japan/drum.glb");
    if (!bed and !planter and !cloth and !barrel and !std.mem.eql(u8, file, "japan/cone.glb")) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.vertices == null or m.indices == null or m.normals == null or m.texcoords == null or m.colors == null or m.tangents != null or m.texcoords2 != null) return;
    var used: usize = 0;
    for (model.meshes[0..@intCast(model.meshCount)]) |part| used += @intCast(part.triangleCount);
    const budget = cap -| used;
    const high = detail >= 2;
    if (bed or planter) {
        if (model.meshCount == 2) flowers(m, @ptrCast(&model.meshes[1]), bed, high, budget);
    } else if (cloth) {
        laundry(m, island, high, budget);
    } else if (barrel) {
        drum(m, high, budget);
    } else cone(m, high, budget);
}
