// Near-only woodland timber. Keep the existing planting socket, cut ends,
// material, ambient occlusion on the stump and the distance representations.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const ext = @import("meshext.zig");
const Vec = math.Vec3;
const v = math.vec;

fn f(k: usize) f32 {
    return @floatFromInt(k);
}
fn pos(m: rl.Mesh, i: usize) Vec {
    return v(m.vertices[i * 3], m.vertices[i * 3 + 1], m.vertices[i * 3 + 2]);
}
const Writer = struct {
    m: rl.Mesh,
    vertex: usize,
    tri: usize,

    fn corner(w: *Writer, p: Vec, n: Vec, u: f32, t: f32, tint: Vec) u16 {
        const j = w.vertex;
        w.vertex += 1;
        w.m.vertices[j * 3 ..][0..3].* = .{ p.x, p.y, p.z };
        w.m.normals[j * 3 ..][0..3].* = .{ n.x, n.y, n.z };
        w.m.texcoords[j * 2 ..][0..2].* = .{ u, t };
        for ([_]f32{ tint.x, tint.y, tint.z }, 0..) |c, k| w.m.colors[j * 4 + k] = @intFromFloat(std.math.clamp(c, 0, 255));
        w.m.colors[j * 4 + 3] = 253;
        return @intCast(j);
    }

    fn face(w: *Writer, a: u16, b: u16, c: u16) void {
        w.m.indices[3 * w.tri ..][0..3].* = .{ a, b, c };
        w.tri += 1;
    }

    // Carry the section frame around each bend. Taper the last two sections
    // into the forest floor, with a darker underside where the wood meets soil.
    fn root(w: *Writer, spine: []const Vec, radii: []const f32, sides: usize, seed: f32) void {
        var tangent = math.up;
        var distance: f32 = 0;
        for (spine, 0..) |p, j| {
            const prev = spine[j -| 1];
            const axis = spine[@min(j + 1, spine.len - 1)].sub(prev).normalize();
            const right = tangent.cross(axis).normalize();
            tangent = axis.cross(right).normalize();
            distance += p.distance(prev);
            for (0..sides + 1) |k| {
                const angle = std.math.tau * f(k % sides) / f(sides) + seed;
                const n = right.scale(@cos(angle)).add(tangent.scale(@sin(angle)));
                const radius = radii[j] * (1 + 0.083 * @cos(3 * angle + seed + 1.7 * distance));
                const q = p.add(n.scale(radius));
                const light = (0.57 + 0.43 * math.clamp01((q.y + 0.04) * 3.2)) * (0.90 + 0.13 * n.y);
                const id = w.corner(q, n, 0.758 + 0.231 * distance / (if (spine.len > 4) @as(f32, 2.8) else 1.6), 0.514 + 0.284 * f(k) / f(sides), v(185, 181, 166).scale(light));
                if (k == 0 or j == 0) continue;
                const last = id - @as(u16, @intCast(sides + 1));
                w.face(last - 1, last, id);
                w.face(last - 1, id, id - 1);
            }
        }
    }
};

const Limb = struct { knee: Vec, elbow: Vec, toe: Vec, spur: Vec };
const limbs = [_]Limb{
    .{ .knee = v(0.50, 0.73, 0.01), .elbow = v(0.93, 0.16, 0.27), .toe = v(1.82, -0.09, -0.21), .spur = v(1.25, -0.11, 0.58) },
    .{ .knee = v(0.26, 0.64, -0.35), .elbow = v(0.74, 0.22, -0.53), .toe = v(1.22, -0.11, -1.09), .spur = v(1.44, -0.09, -0.48) },
    .{ .knee = v(0.01, 0.73, -0.37), .elbow = v(0.24, 0.29, -0.72), .toe = v(0.71, -0.14, -1.04), .spur = v(-0.07, -0.11, -1.10) },
    .{ .knee = v(-0.43, 0.72, -0.23), .elbow = v(-0.79, 0.24, -0.45), .toe = v(-1.06, -0.13, -0.97), .spur = v(-0.51, -0.10, -0.89) },
    .{ .knee = v(-0.64, 0.63, -0.14), .elbow = v(-1.09, 0.26, -0.51), .toe = v(-1.86, -0.14, 0.15), .spur = v(-1.63, -0.11, -0.79) },
    .{ .knee = v(-0.57, 0.49, 0.06), .elbow = v(-0.97, 0.11, 0.44), .toe = v(-1.15, -0.10, 1.15), .spur = v(-1.61, -0.10, 0.53) },
    .{ .knee = v(0.01, 0.68, 0.27), .elbow = v(-0.03, 0.29, 0.56), .toe = v(-0.18, -0.13, 0.94), .spur = v(-0.65, -0.12, 1.04) },
    .{ .knee = v(0.25, 0.79, 0.17), .elbow = v(0.52, 0.33, 0.38), .toe = v(0.96, -0.08, 0.58), .spur = v(0.34, -0.10, 1.07) },
};

fn spread(w: *Writer, high: bool) void {
    // Replace the eight old three-span sweeps only. The first 138 and final
    // 176 faces form the original stump and exposed heart.
    @memcpy(w.m.indices[138 * 3 ..][0 .. 176 * 3], w.m.indices[426 * 3 ..][0 .. 176 * 3]);
    w.tri = 314;
    for (limbs, 0..) |limb, i| {
        const seed = 2.40 * f(i) + 0.3;
        const anchor = v(-0.105, 0.775 + 0.084 * @sin(seed), 0.015);
        const knee = limb.knee;
        const elbow = limb.elbow;
        const toe = limb.toe;
        const across = math.up.cross(elbow).normalize();
        const bend = across.scale(0.065 * @cos(seed));
        const shoulder = knee.lerp(elbow, 0.51).add(bend);
        const arch = elbow.lerp(toe, 0.51).sub(bend).add(math.up.scale(0.046 * @cos(1.6 * seed)));
        const thick = 0.154 + 0.027 * @cos(seed + 0.7);
        if (high) {
            const knuckle = anchor.lerp(knee, 0.50).add(v(0, 0.042, 0)).sub(bend.scale(0.39));
            w.root(&.{ anchor, knuckle, knee, shoulder, elbow, arch, toe }, &.{ 0.169, 0.174, thick, thick * 0.85, 0.104, 0.071, 0.023 }, 6, seed);
        } else {
            w.root(&.{ anchor, knee, shoulder, elbow, arch, toe }, &.{ 0.169, thick, thick * 0.85, 0.104, 0.071, 0.023 }, 6, seed);
        }
        if (high or i % 2 == 0) {
            const start = shoulder.lerp(elbow, 0.41);
            const fork = elbow.lerp(limb.spur, 0.29).add(bend.scale(0.7));
            const turn = fork.lerp(limb.spur, 0.59).sub(bend);
            w.root(&.{ start, fork, turn, limb.spur }, &.{ 0.081, 0.059, 0.034, 0.012 }, if (high) 5 else 4, seed + 1.1);
        }
    }
}

// The three snapped limbs of the horizontal log have their own broken cap.
// Position each swollen bark collar where the limb emerges from the trunk.
const Branch = struct { base: Vec, tip: Vec };
const branches = [_]Branch{
    .{ .base = v(-0.846, 0.767, -0.303), .tip = v(-0.741, 1.262, -0.605) },
    .{ .base = v(0.446, 0.761, 0.356), .tip = v(0.556, 1.127, 0.613) },
    .{ .base = v(1.447, 0.758, -0.317), .tip = v(1.553, 1.087, -0.535) },
};

fn splinter(w: *Writer, base: Vec, axis: Vec, angle: f32, length: f32) void {
    const right = axis.cross(math.up).normalize();
    const tangent = axis.cross(right);
    const n = right.scale(@cos(angle)).add(tangent.scale(@sin(angle)));
    const side = n.cross(axis);
    const root = base.add(n.scale(0.031)).sub(axis.scale(0.060));
    const tip = root.add(axis.scale(length)).add(n.scale(0.036));
    const j = w.corner(root.add(side.scale(0.019)), n, 0.425, 0.84, v(128, 105, 82));
    _ = w.corner(root.sub(side.scale(0.019)), n, 0.447, 0.86, v(194, 169, 133));
    _ = w.corner(root.add(n.scale(0.031)), n, 0.446, 0.88, v(151, 115, 94));
    _ = w.corner(tip, n, 0.457, 0.89, v(242, 221, 193));
    w.face(j + 1, j, j + 3);
    w.face(j + 2, j + 1, j + 3);
    w.face(j, j + 2, j + 3);
}

// A lifted bark scale grows out of a real face of the log. Its outer lip
// breaks up the long grooves, and the skirt folds back into the same face.
fn scalePlate(w: *Writer, src: rl.Mesh, index: usize) bool {
    const ids = src.indices[index * 3 ..][0..3];
    const a = pos(src, ids[0]);
    const b = pos(src, ids[1]);
    const c = pos(src, ids[2]);
    const center = a.add(b).add(c).scale(1.0 / 3.0);
    if (center.y < 0.30) return false;
    const n = b.sub(a).cross(c.sub(a)).normalize();
    const along = v(1, 0, 0).sub(n.scale(n.x)).normalize();
    const around = n.cross(along);
    const seed = f(index) * 2.407;
    const width = 0.033 + 0.013 * @sin(seed * 2.5);
    const reach = 0.093 + 0.031 * @cos(seed);
    const height = 0.014 + 0.008 * @sin(seed + 1);
    const offset = center.sub(n.scale(0.008));
    const lift = n.scale(height);
    const shade = (0.79 + 0.21 * n.y) * (0.95 + 0.08 * @sin(seed * 1.5));
    const uv = 0.575 + 0.049 * @cos(seed);
    const bark = v(184, 178, 162).scale(shade);
    const j = w.corner(offset.sub(along.scale(reach)), n, 0.789, uv, bark.scale(0.83));
    _ = w.corner(offset.sub(around.scale(width)), n.sub(around.scale(0.27)).normalize(), 0.831, uv - 0.031, bark.scale(0.77));
    _ = w.corner(center.add(along.scale(reach * 0.78)).add(lift).sub(around.scale(width * 0.43)), n, 0.872, uv - 0.016, bark.scale(1.07));
    _ = w.corner(center.add(along.scale(reach * 0.51)).add(lift.scale(0.65)).add(around.scale(width * 0.64)), n, 0.861, uv + 0.019, bark.scale(1.10));
    _ = w.corner(offset.add(around.scale(width)), n.add(around.scale(0.35)).normalize(), 0.833, uv + 0.037, bark.scale(0.84));
    _ = w.corner(offset.add(along.scale(reach * 0.85)), along, 0.885, uv, bark.scale(0.48));
    w.face(j, j + 1, j + 2);
    w.face(j, j + 2, j + 3);
    w.face(j, j + 3, j + 4);
    w.face(j + 1, j + 5, j + 2);
    w.face(j + 2, j + 5, j + 3);
    w.face(j + 3, j + 5, j + 4);
    return true;
}

fn log(w: *Writer, src: rl.Mesh, high: bool) void {
    // The old root fingers ended several centimetres above the ground.
    // Preserve their four sockets, curve each knee and bury the tapered tip.
    w.tri = 369;
    for ([_]f32{ -0.33, 0.34, -0.19, 0.23 }, 0..) |z, i| {
        const sign: f32 = if (z < 0) -1 else 1;
        const lower = i >= 2;
        const start = v(-1.77, 0.51, z * 0.42);
        const knee = v(-2.14, if (lower) 0.34 else 0.60, z);
        const reach = v(if (lower) -2.26 else -2.39, if (lower) 0.22 else 0.39, 1.29 * z);
        const end = v(if (lower) -2.38 else -2.46, -0.06, z + sign * 0.20);
        w.root(&.{ start, knee, reach, end }, &.{ 0.185, 0.131, 0.081, 0.024 }, if (high) 6 else 5, f(i) * 1.3);
    }
    for (branches, 0..) |branch, i| {
        const axis = branch.tip.sub(branch.base).normalize();
        w.root(&.{ branch.base, branch.base.lerp(branch.tip, 0.31), branch.base.lerp(branch.tip, 0.61) }, &.{ 0.186, 0.136, 0.061 }, if (high) 7 else 5, f(i) * 1.71);
        const count: usize = if (high) 3 else 2;
        for (0..count) |k| splinter(w, branch.tip, axis, 2.18 * f(k) + f(i), 0.129 + 0.030 * @sin(3.8 * f(i) + 2.19 * f(k)));
    }
    // 73 is coprime to the first 240 triangle ordinals. Interleave sectors
    // along the entire trunk and leave the soil-facing strips clean.
    const num: usize = if (high) 45 else 17;
    var emitted: usize = 0;
    for (0..240) |j| {
        if (scalePlate(w, src, (73 * j + 17) % 240)) emitted += 1;
        if (emitted == num) break;
    }
}

// Drop obsolete vertex islands from the replaced roots after AO. Each
// live vertex is copied only towards the front of its own attribute array.
fn compact(m: *rl.Mesh) void {
    var remap: [2054]u16 = @splat(0);
    const indices = m.indices[0 .. @as(usize, @intCast(m.triangleCount)) * 3];
    for (indices) |id| remap[id] = 1;
    var live: usize = 0;
    for (0..@intCast(m.vertexCount)) |i| {
        if (remap[i] == 0) continue;
        if (i != live) {
            inline for (.{ "vertices", "normals", "texcoords", "colors" }, .{ 3, 3, 2, 4 }) |field, width| {
                const values = @field(m, field);
                values[live * width ..][0..width].* = values[i * width ..][0..width].*;
            }
        }
        remap[i] = @intCast(live);
        live += 1;
    }
    for (indices) |*id| id.* = remap[id.*];
    m.vertexCount = @intCast(live);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1) return;
    const roots = std.mem.eql(u8, file, "forest/roots.glb");
    if (!roots and !std.mem.eql(u8, file, "forest/fallen.glb")) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.indices == null or m.vertices == null or m.normals == null or m.texcoords == null or m.colors == null or m.tangents != null or m.texcoords2 != null) return;
    if (roots) {
        if (m.triangleCount != 602 or m.vertexCount != 1470) return;
    } else if (m.triangleCount != 449 or m.vertexCount != 1099) return;
    const high = detail >= 2;
    const faces: usize = if (roots) (if (high) @as(usize, 1130) else 890) else (if (high) @as(usize, 894) else 669);
    if (faces > cap) return;
    const count: usize = if (roots) (if (high) @as(usize, 584) else 416) else (if (high) @as(usize, 490) else 276);
    var w = Writer{ .m = ext.begin(m, count, faces - @as(usize, @intCast(m.triangleCount))) orelse return, .vertex = @intCast(m.vertexCount), .tri = @intCast(m.triangleCount) };
    if (roots) spread(&w, high) else log(&w, m.*, high);
    std.debug.assert(w.vertex <= w.m.vertexCount and w.tri == faces);
    w.m.vertexCount = @intCast(w.vertex);
    w.m.triangleCount = @intCast(w.tri);
    compact(&w.m);
    ext.finish(m, &w.m);
}
