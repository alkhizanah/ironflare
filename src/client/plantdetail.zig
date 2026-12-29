// Close-view wood and foliage. These shoots share the parent materials, the
// original instance buffer, and the original model bounds. LODs stay as baked.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const ext = @import("meshext.zig");

const Tree = struct {
    file: []const u8,
    // Trunk axis just above the root flare, in the source mesh's local metres.
    x: f32 = 0,
    z: f32 = 0,
    radius: f32,
    // Broken lower limbs are characteristic of the exposed pine trunks.
    snags: bool = false,
    atlas: bool = false,
};

const trees = [_]Tree{
    .{ .file = "forest/pine.glb", .x = -0.05, .z = -0.04, .radius = 0.24, .snags = true },
    .{ .file = "forest/pines.glb", .z = 0.03, .radius = 0.27, .snags = true },
    .{ .file = "forest/oak.glb", .z = 0.04, .radius = 0.21 },
    .{ .file = "forest/birch.glb", .z = 0.02, .radius = 0.086 },
    .{ .file = "forest/maple.glb", .z = 0.02, .radius = 0.085 },
    .{ .file = "forest/bush.glb", .radius = 0.043 },
    .{ .file = "forest/young.glb", .z = 0.01, .radius = 0.039 },
    .{ .file = "forest/dead.glb", .radius = 0.15, .snags = true },
    .{ .file = "alpine/spruce.glb", .x = -0.27, .z = -0.14, .radius = 0.125, .snags = true },
    .{ .file = "alpine/larch.glb", .x = 0.11, .z = -0.04, .radius = 0.095, .snags = true },
    .{ .file = "alpine/pine.glb", .x = -0.06, .z = -0.04, .radius = 0.14, .snags = true },
    .{ .file = "islands/pine.glb", .z = 0.02, .radius = 0.15, .snags = true },
    .{ .file = "islands/bush.glb", .radius = 0.026 },
    .{ .file = "islands/rbush.glb", .radius = 0.029 },
    .{ .file = "islands/shrub.glb", .radius = 0.031 },
    .{ .file = "islands/olive.glb", .radius = 0.15 },
    .{ .file = "islands/cypress.glb", .z = 0.02, .radius = 0.13 },
    .{ .file = "japan/tree.glb", .x = 0.05, .z = 0.05, .radius = 0.15, .atlas = true },
    .{ .file = "japan/maple.glb", .x = 0.04, .radius = 0.12, .atlas = true },
    .{ .file = "japan/cherry.glb", .x = -0.21, .z = -0.03, .radius = 0.18, .atlas = true },
};

fn treeFor(file: []const u8) ?Tree {
    for (trees) |tree| if (std.mem.eql(u8, tree.file, file)) return tree;
    return null;
}

pub fn supported(file: []const u8) bool {
    return treeFor(file) != null;
}

fn f(value: usize) f32 {
    return @floatFromInt(value);
}

fn position(part: rl.Mesh, i: usize) Vec3 {
    const v = part.vertices[i * 3 ..][0..3];
    return math.vec(v[0], v[1], v[2]);
}

// Anchor the cambium to the actual donor vertex and copy its baked occlusion.
// Twigs grow from bark only. The mixed Japanese atlases use separate UV strips.
fn attachment(part: rl.Mesh, point: Vec3) usize {
    var best: f32 = std.math.inf(f32);
    var index: usize = 0;
    for (0..@intCast(part.vertexCount)) |i| {
        const d = position(part, i).sub(point);
        if (d.dot(d) < best) {
            best = d.dot(d);
            index = i;
        }
    }
    return index;
}

const Sweep = struct {
    start: Vec3,
    bend: Vec3,
    end: Vec3,
    radius: f32,
    donor: usize,
    side: Vec3,
    root: bool,
};

fn growth(part: rl.Mesh, tree: Tree, i: usize, root: bool) Sweep {
    const angle = 2.39996 * f(i) + 0.62 + tree.radius * 5;
    const out = math.flatDir(angle);
    const side = out.cross(math.up);
    const axis = math.vec(tree.x, 0, tree.z);
    const r = tree.radius;
    const wave = @sin(f(i) * 1.73 + 1.6);
    if (root) {
        // Raised buttress blending into a shallow twisting surface root.
        // Ornamental trees sit in maintained beds. Leave a shallow flare,
        // with less exposed wood than the forest boles on eroded slopes.
        const height = if (tree.atlas) 1.24 + 0.33 * wave else 2.1 + 0.55 * wave;
        const shoulder = axis.add(out.scale(r * 0.64)).add(math.up.scale(r * height));
        const reach = r * if (tree.atlas) 2.74 + 0.72 * wave else 3.68 + wave;
        const bulge: f32 = if (tree.atlas) 0.38 else 0.49;
        const lift: f32 = if (tree.atlas) 0.12 else 0.31;
        return .{
            .start = shoulder,
            .bend = axis.add(out.scale(1.46 * r)).add(side.scale(r * 0.61 * wave)).add(math.up.scale(lift * r)),
            .end = axis.add(out.scale(reach)).add(side.scale(-0.35 * r * wave)),
            .radius = r * (bulge + 0.10 * @cos(angle * 3)),
            .donor = attachment(part, shoulder),
            .side = side,
            .root = true,
        };
    }
    const want = axis.add(out.scale(0.68 * r)).add(math.up.scale(1.12 + 0.39 * f(i) + 0.15 * wave));
    const donor = attachment(part, want);
    const p = position(part, donor);
    const n = part.normals[donor * 3 ..][0..3];
    const dir = math.vec(n[0], 0, n[2]).add(out.scale(0.31)).normalize();
    const length = (0.12 + r) * (0.92 + 0.38 * wave);
    return .{
        .start = p.sub(dir.scale(0.17 * r)),
        .bend = p.add(dir.scale(0.24 * length)).add(math.up.scale(0.16 * length)),
        .end = p.add(dir.scale(length)).add(math.up.scale((0.16 + 0.38 * wave) * length)),
        .radius = r * 0.23,
        .donor = donor,
        .side = dir.cross(math.up),
        .root = false,
    };
}

// Folded sprays are contiguous index islands in the near exports. Follow
// each whole blade, including its UV seams, to bud a smaller side shoot.
// Never sample a partial island or the wood strip of a mixed blossom atlas.
const Branch = struct { vertex: usize, count: usize, index: usize, size: usize };

fn buds(model: rl.Model, tree: Tree, high: bool) void {
    if (model.meshCount < 2 and !tree.atlas) return;
    const leaf: *rl.Mesh = @ptrCast(&model.meshes[@intCast(model.meshCount - 1)]);
    if (leaf.indices == null or leaf.vertices == null or leaf.colors == null or leaf.texcoords == null or leaf.normals == null) return;
    const total: usize = @intCast(leaf.triangleCount * 3);
    const camp = std.mem.startsWith(u8, tree.file, "forest/");
    var selected: [768]Branch = undefined;
    var count: usize = 0;
    var vertices: usize = 0;
    var indices: usize = 0;
    var first: usize = 0;
    while (first < total and count < selected.len) {
        const start: usize = leaf.indices[first];
        var last = start;
        var end = first;
        while (end < total) : (end += 3) {
            const tri = leaf.indices[end..][0..3];
            const low = @min(tri[0], tri[1], tri[2]);
            if (low < start or low > last) break;
            last = @max(last, tri[0], tri[1], tri[2]);
        }
        if (end == first) return;
        defer first = end;
        const n = last - start + 1;
        if (n < 4 or n > 11 or end - first < 6 or end - first > 36) continue;
        if (tree.atlas and (n != 6 or leaf.texcoords[start * 2] < 0.46)) continue;
        const seed = (@as(u32, @intCast(first)) *% 0x9e3779b1) >> 24;
        const frequency: u32 = if (camp) (if (high) 224 else 106) else (if (high) 114 else 52);
        if (seed > frequency) continue;
        // Retain room for branch collars and roots even in single-mesh trees.
        const divisor: usize = if (high) 1 else 2;
        if (indices + end - first > total / (if (camp) divisor else divisor * 2)) break;
        selected[count] = .{ .vertex = start, .count = n, .index = first, .size = end - first };
        vertices += n;
        indices += end - first;
        count += 1;
    }
    if (count == 0) return;
    const box = rl.GetMeshBoundingBox(leaf.*);
    var next = ext.begin(leaf, vertices, indices / 3) orelse return;
    var at: usize = @intCast(leaf.vertexCount);
    var out = total;
    for (selected[0..count]) |branch| {
        const begin = branch.vertex;
        const end = begin + branch.count;
        var root = position(leaf.*, begin);
        var best: f32 = std.math.inf(f32);
        for (begin..end) |i| {
            const p = position(leaf.*, i);
            // The folded cherry spray's first vertex is the centre of its
            // basal edge. Conifer sprays run away from the local leader.
            const dist = if (tree.atlas) f(i - begin) else p.x * p.x + p.z * p.z + 0.08 * p.y;
            if (dist < best) {
                root = p;
                best = dist;
            }
        }
        const phase = @sin(f(begin) * 4.7127);
        const alpha = (if (begin % 3 == 0) @as(f32, -1) else 1) * (1.05 + 0.39 * phase);
        const ca = @cos(alpha);
        const sa = @sin(alpha);
        const reach = if (camp) 0.77 + 0.14 * phase else 0.62 + 0.12 * phase;
        const droop: f32 = if (camp) 0.12 + 0.31 * @sin(f(begin) * 0.786) else if (tree.atlas) 0.36 else if (tree.snags) 0.25 else 0.19;
        for (leaf.indices[branch.index..][0..branch.size]) |id| {
            next.indices[out] = @intCast(at + id - begin);
            out += 1;
        }
        for (begin..end) |i| {
            const d = position(leaf.*, i).sub(root);
            const v = root.add(math.vec(ca * d.x - sa * d.z, d.y - droop * d.flatLength(), sa * d.x + ca * d.z).scale(reach));
            next.vertices[at * 3 ..][0..3].* = .{
                std.math.clamp(v.x, box.min.x, box.max.x),
                std.math.clamp(v.y, box.min.y, box.max.y),
                std.math.clamp(v.z, box.min.z, box.max.z),
            };
            const n = leaf.normals[i * 3 ..][0..3];
            next.normals[at * 3 ..][0..3].* = .{ ca * n[0] - sa * n[2], n[1], sa * n[0] + ca * n[2] };
            next.texcoords[at * 2 ..][0..2].* = leaf.texcoords[i * 2 ..][0..2].*;
            if (next.texcoords2 != null) next.texcoords2[at * 2 ..][0..2].* = leaf.texcoords2[i * 2 ..][0..2].*;
            if (next.tangents != null) next.tangents[at * 4 ..][0..4].* = leaf.tangents[i * 4 ..][0..4].*;
            const tint: [3]f32 = if (tree.atlas) .{ 1, 0.94, 0.98 } else .{ 0.95, 0.98, 0.93 };
            for (next.colors[at * 4 ..][0..3], leaf.colors[i * 4 ..][0..3], tint) |*c, channel, tone| {
                c.* = @intFromFloat(f(channel) * tone * (0.84 + 0.16 * @min(1, 2 * d.length())));
            }
            next.colors[at * 4 + 3] = leaf.colors[i * 4 + 3];
            at += 1;
        }
    }
    ext.finish(leaf, &next);
}

// Bridge the open space between the bole and the outer sprays. Each limb has
// a folded ridge and lifts at the tip, using the matching region of the
// species' existing needle atlas. Vary the pitch and spacing around the bole.
fn laterals(model: rl.Model, full: bool, high: bool, cap: usize) void {
    if (model.meshCount != 2) return;
    const wood = model.meshes[0];
    const leaf: *rl.Mesh = @ptrCast(&model.meshes[1]);
    if (leaf.colors == null or leaf.texcoords == null or leaf.normals == null) return;
    const used: usize = @intCast(wood.triangleCount + leaf.triangleCount);
    const wanted: usize = if (full) (if (high) 66 else 35) else (if (high) 47 else 25);
    const count = @min(wanted, (cap -| used) / 12);
    if (count == 0) return;
    var next = ext.begin(leaf, count * 12, count * 12) orelse return;
    var at: usize = @intCast(leaf.vertexCount);
    var idx: usize = @intCast(leaf.triangleCount * 3);
    for (0..count) |i| {
        const a = f(i) * 2.39996 + 0.31 * @sin(f(i) * 0.741);
        const u = (f(i) + 0.5) / f(count);
        const y = if (full) 1.72 + 6.55 * u else 3.14 + 4.89 * u;
        const out = math.flatDir(a);
        const side = out.cross(math.up);
        const origin = math.vec(0.11 * u, y, if (full) 0 else -0.09 * u);
        const root = position(wood, attachment(wood, origin.add(out.scale(0.09))));
        const wave = @sin(a * 1.367);
        const length = (1.65 - 1.03 * u) * (0.98 + 0.19 * wave);
        const roll = 0.56 * @sin(a * 2.043);
        const across = side.scale(@cos(roll)).add(math.up.scale(@sin(roll)));
        const pitch = 0.44 * u - 0.25 + 0.17 * @cos(3.69 * a);
        for (0..4) |j| {
            const t = f(j) / 3;
            const spine = root.add(out.scale(length * t)).add(math.up.scale(length * t * (pitch + 0.23 * (t - 0.6)))).add(side.scale(length * 0.10 * wave * t * t));
            for (0..3) |k| {
                const b = f(k) - 1;
                const p = spine.add(across.scale(b * length * (0.28 + t * 0.14))).sub(math.up.scale(@abs(b) * length * (0.12 + t * 0.15)));
                const normal = math.up.add(across.scale(b * 0.58)).add(out.scale(0.34)).normalize();
                next.vertices[at * 3 ..][0..3].* = .{ p.x, p.y, p.z };
                next.normals[at * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
                next.texcoords[at * 2 ..][0..2].* = if (full) .{ 0.99 - 0.79 * t, 0.278 + 0.264 * b } else .{ 0.006 + t * 0.74, 0.577 + 0.422 * b };
                if (next.texcoords2 != null) next.texcoords2[at * 2 ..][0..2].* = next.texcoords[at * 2 ..][0..2].*;
                if (next.tangents != null) next.tangents[at * 4 ..][0..4].* = .{ out.x, 0, out.z, 1 };
                const gain = 0.64 + 0.22 * t + 0.12 * u + 0.06 * wave;
                for (next.colors[at * 4 ..][0..3], [_]f32{ 205, 224, 197 }) |*value, pigment| value.* = @intFromFloat(pigment * gain);
                next.colors[at * 4 + 3] = 255;
                if (j < 3 and k < 2) {
                    const m: u16 = @intCast(at);
                    next.indices[idx..][0..6].* = .{ m, m + 1, m + 3, m + 1, m + 4, m + 3 };
                    idx += 6;
                }
                at += 1;
            }
        }
    }
    ext.finish(leaf, &next);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount == 0) return;
    const tree = treeFor(file) orelse return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (part.vertices == null or part.colors == null or part.normals == null or part.texcoords == null) return;
    const high = detail >= 2;
    buds(model, tree, high);
    if (tree.radius < 0.035 or std.mem.eql(u8, file, "forest/bush.glb")) return;
    const sides: usize = if (high) 6 else 4;
    const steps: usize = if (high) 5 else 3;
    const roots: usize = if (high) 7 else 4;
    const count = roots + if (tree.snags) @as(usize, if (high) 7 else 4) else 0;
    const faces = count * steps * sides * 2;
    if (faces > @as(usize, @intCast(part.triangleCount)) * @min(2, @as(usize, detail)) / 2) return;
    const bounds = rl.GetModelBoundingBox(model);
    var next = ext.begin(part, count * (steps + 1) * (sides + 1), faces) orelse return;
    var at: usize = @intCast(part.vertexCount);
    var idx: usize = @intCast(3 * part.triangleCount);
    for (0..count) |i| {
        const s = growth(part.*, tree, i, i < roots);
        const tone = part.colors[s.donor * 4 ..][0..4];
        for (0..steps + 1) |j| {
            const t = f(j) / f(steps);
            const a = s.start.lerp(s.bend, t);
            const b = s.bend.lerp(s.end, t);
            const spine = a.lerp(b, t);
            const tangent = b.sub(a).normalize();
            const v = tangent.cross(s.side).normalize();
            const u = v.cross(tangent);
            const radius = s.radius * (1 - t * 0.96) * (1 + 0.24 * @sin(t * 5.5));
            for (0..sides + 1) |k| {
                const turn = f(k) / f(sides);
                const phi = turn * std.math.tau + 0.42 * t;
                const normal = u.scale(@cos(phi)).add(v.scale(@sin(phi)));
                const p = spine.add(normal.scale(radius));
                const xyz = next.vertices[at * 3 ..][0..3];
                xyz.* = .{
                    std.math.clamp(p.x, bounds.min.x, bounds.max.x),
                    std.math.clamp(p.y, bounds.min.y, bounds.max.y),
                    std.math.clamp(p.z, bounds.min.z, bounds.max.z),
                };
                next.normals[at * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
                next.texcoords[at * 2 ..][0..2].* = .{ 0.04 + (if (tree.atlas) @as(f32, 0.34) else 0.85) * turn, 1 - t + 0.23 * f(i) };
                if (next.texcoords2 != null) next.texcoords2[at * 2 ..][0..2].* = part.texcoords2[s.donor * 2 ..][0..2].*;
                if (next.tangents != null) next.tangents[at * 4 ..][0..4].* = part.tangents[s.donor * 4 ..][0..4].*;
                const level = if (s.root) 0.9 - 0.31 * t + 0.12 * normal.y else 0.88 + 0.25 * t;
                for (next.colors[at * 4 ..][0..3], tone[0..3]) |*channel, c| channel.* = @intFromFloat(@min(255, f(c) * level));
                next.colors[at * 4 + 3] = tone[3];
                if (k < sides and j < steps) {
                    const m: u16 = @intCast(at);
                    const n: u16 = @intCast(at + sides + 1);
                    next.indices[idx..][0..6].* = .{ m, m + 1, n, n, m + 1, n + 1 };
                    idx += 6;
                }
                at += 1;
            }
        }
    }
    ext.finish(part, &next);
    if (std.mem.eql(u8, file, "forest/pine.glb") or std.mem.eql(u8, file, "forest/pines.glb"))
        laterals(model, std.mem.eql(u8, file, "forest/pines.glb"), high, cap);
}

// Outcrops are ordered across all four slopes before filling in behind
// individual stands. Each row offers a pine or a fir site. The load-time
// triangle ledger stops at the last affordable one for each species.
// Coordinates in metres (x, z, scale). All roots are beyond the 75 m arena.
const Ledge = struct { x: f32, z: f32, scale: f32 };
const outcrops = [_][2][3]f32{
    .{ .{ 78.4, 18.1, 0.96 }, .{ 78.4, 23.2, 0.91 } },
    .{ .{ -78.3, -17.5, 1.26 }, .{ -80.6, -22.9, 1.47 } },
    .{ .{ -15.3, -78.2, 1.15 }, .{ -24.7, -78.5, 1.30 } },
    .{ .{ -18.6, 80.7, 0.83 }, .{ -23.2, 80.5, 0.95 } },
    .{ .{ 78.5, -61.7, 1.32 }, .{ 79.9, -56.8, 1.50 } },
    .{ .{ -78.5, 9.3, 1.13 }, .{ -78.7, 16.2, 1.28 } },
    .{ .{ -57.2, -78.8, 1.22 }, .{ -63.8, -79.5, 1.49 } },
    .{ .{ -41.2, 78.9, 1.48 }, .{ -34.4, 78.6, 1.20 } },
    .{ .{ 78.2, 28.3, 1.02 }, .{ 77.9, 44.4, 0.86 } },
    .{ .{ 26.5, 78.4, 0.90 }, .{ 23.1, 78.6, 0.73 } },
    .{ .{ 78.2, 40.7, 1.01 }, .{ 78.0, 52.8, 0.73 } },
    .{ .{ 78.8, -36.3, 1.22 }, .{ 78.2, -30.6, 1.40 } },
    .{ .{ 10.2, -78.8, 1.40 }, .{ 16.8, -78.1, 1.18 } },
    .{ .{ -78.2, -54.1, 1.26 }, .{ -78.8, -48.2, 1.38 } },
    .{ .{ -79.3, 59.7, 1.02 }, .{ -78.4, 54.2, 1.14 } },
    .{ .{ -78.6, -4.1, 0.87 }, .{ -79.4, -10.2, 1.16 } },
    .{ .{ 78.4, -46.3, 1.11 }, .{ 81.0, -40.4, 1.21 } },
    .{ .{ -34.8, -78.0, 1.03 }, .{ -40.3, -78.1, 1.22 } },
    .{ .{ 78.3, -69.3, 1.31 }, .{ 73.4, -79.0, 1.43 } },
    .{ .{ -78.4, 29.8, 0.82 }, .{ -78.1, 24.4, 1.07 } },
    .{ .{ 53.2, 78.3, 1.32 }, .{ 47.4, 78.1, 1.11 } },
    .{ .{ 77.9, -6.4, 1.21 }, .{ 78.3, 0.7, 1.33 } },
    .{ .{ -78.6, -60.4, 1.08 }, .{ -78.1, -68.8, 1.23 } },
    .{ .{ 37.5, -78.8, 1.07 }, .{ 28.8, -78.4, 1.41 } },
    .{ .{ -49.8, 78.4, 1.06 }, .{ -55.7, 78.4, 0.91 } },
    .{ .{ -77.9, 42.5, 1.04 }, .{ -78.2, 35.3, 1.20 } },
    .{ .{ -2.4, -78.3, 0.94 }, .{ -9.7, -78.5, 1.15 } },
    .{ .{ -78.7, -28.4, 0.94 }, .{ -80.0, -33.9, 1.35 } },
    .{ .{ 67.0, 78.2, 1.32 }, .{ 61.8, 78.7, 1.13 } },
    .{ .{ 78.5, -23.6, 0.85 }, .{ 78.1, -15.4, 1.22 } },
    .{ .{ 50.0, -78.3, 1.26 }, .{ 44.5, -78.4, 1.19 } },
    .{ .{ -78.9, 71.2, 1.14 }, .{ -78.0, 65.7, 1.23 } },
    .{ .{ -11.2, 79.7, 0.92 }, .{ -5.7, 78.9, 1.20 } },
    .{ .{ 35.9, 78.0, 1.14 }, .{ 41.3, 79.8, 1.32 } },
    .{ .{ -70.3, -78.4, 1.26 }, .{ -75.2, -79.5, 1.07 } },
    .{ .{ 77.9, 70.6, 0.95 }, .{ 78.3, 65.8, 1.14 } },
};

const sites = blk: {
    var rows: [2][outcrops.len]Ledge = undefined;
    for (outcrops, 0..) |pair, i| {
        for (pair, 0..) |v, j| rows[j][i] = .{ .x = v[0], .z = v[1], .scale = v[2] };
    }
    break :blk rows;
};

pub fn ledges(file: []const u8) []const Ledge {
    return &sites[@intFromBool(std.mem.eql(u8, file, "forest/pines.glb"))];
}

pub fn isLedge(x: f32, z: f32) bool {
    for (&sites) |*row| {
        for (row) |spot| if (x == spot.x and z == spot.z) return true;
    }
    return false;
}

// The leader keeps both crossed portraits. Each flanking sapling has
// one oblique face on Low. Extra crossings keep the flanks visible edge-on.
pub const flank: f32 = 2.39;
pub const other_flank: f32 = -2.72;
pub fn treeline(lod: rl.Model, full: bool, detail: u8, painted: bool) rl.Model {
    const mesh = @import("mesh.zig");
    var b: mesh.Builder = .{};
    const TreeCard = struct { x: f32, h: f32, w: f32, light: u8 };
    const group = [_]TreeCard{
        .{ .x = 0, .h = 9.05, .w = if (full) 4.78 else 3.86, .light = 255 },
        .{ .x = flank, .h = if (full) 6.73 else 5.84, .w = if (full) 3.87 else 3.13, .light = 239 },
        .{ .x = other_flank, .h = if (full) 4.87 else 7.61, .w = if (full) 3.26 else 3.84, .light = 247 },
    };
    for (group, 0..) |tree, i| {
        const light: [3]u8 = @splat(tree.light);
        const low: [3]u8 = if (painted) @splat(tree.light / 2) else light;
        const base = math.vec(tree.x, if (i == 0) -0.14 else -0.88, 0);
        const top = math.vec(tree.x, tree.h, 0);
        const count: usize = if (i == 0 or detail >= 2 or (detail == 1 and i == 1)) 2 else 1;
        for (0..count) |axis| {
            const bearing: f32 = if (i == 0) 0.37 else if (i == 1) 1.24 else 1.93;
            const side = math.flatDir(bearing + std.math.pi / 2.0 * f(axis));
            const normal = math.up.add(side.cross(math.up).scale(0.23)).normalize();
            const delta = side.scale(tree.w * (if (full) @as(f32, 0.67) else 0.61));
            const u = 0.5 * f(if (i == 2) 1 else axis) + 0.25;
            const span = 0.246 * @as(f32, if (i == 0) 1 else -1);
            const a = [2]f32{ u - span, 0.998 };
            const d = [2]f32{ u + span, 0.002 };
            b.smoothUvTri(.{ base.sub(delta), base.add(delta), top.add(delta) }, @splat(normal), .{ low, low, light }, .{ a, .{ u + span, 0.998 }, d });
            b.smoothUvTri(.{ base.sub(delta), top.add(delta), top.sub(delta) }, @splat(normal), .{ low, light, light }, .{ a, d, .{ u - span, 0.002 } });
        }
    }
    const model = rl.LoadModelFromMesh(b.finishIndexed());
    model.materials[0].maps[0] = lod.materials[@intCast(lod.meshMaterial[0])].maps[0];
    // The source portraits already contain the parent tree's needle pigment.
    // Retain a lighter wash here so shaded pairs separate from the granite.
    if (painted) return model;

    const colour = &model.materials[0].maps[0].color;
    colour.r = @intCast((@as(u16, colour.r) + 299) / 3);
    colour.g = @intCast((@as(u16, colour.g) + 365) / 3);
    colour.b = @intCast((@as(u16, colour.b) + 332) / 3);
    return model;
}
