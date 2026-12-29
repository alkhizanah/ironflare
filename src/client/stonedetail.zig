// Split ridges in pairs, including across UV seams and duplicated hard normals.
// The two halves share the cut position but keep independent atlas coordinates.
const std = @import("std");
const rl = @import("raylib");
const ext = @import("meshext.zig");
const Vec3 = @import("shared").math.Vec3;

pub fn supported(file: []const u8) bool {
    const names = [_][]const u8{
        "forest/boulder",        "forest/rock",               "forest/spire",         "alpine/boulders",             "alpine/slab",
        "alpine/cairn",          "alpine/outcrop",            "islands/outcrop",      "islands/rock",                "japan/rock",
        "frontier/pillar",       "frontier/spoil",            "construction/spoil",   "construction/gravel",         "frontier_ph/slab",
        "frontier_ph/spire",     "frontier_study/boulder_01", "frontier_ph/talus",    "frontier_ph/shelf",           "frontier_bend/bend_cliff",
        "frontier_sections/cut", "frontier_sections/debris",  "frontier_study/ledge", "frontier_study/fallen_block", "frontier_study/strata",
        "construction/sand",
    };
    for (names) |name| if (std.mem.eql(u8, file[0..file.len -| 4], name)) return true;
    return std.mem.startsWith(u8, file, "frontier/rock_") or std.mem.startsWith(u8, file, "frontier/mesa_") or std.mem.startsWith(u8, file, "desert_race_road/mesa_");
}

// The same source meshes also occur in Fjord. Compute their exposed faces
// and ground contact once at load so the other map retains its original art.
pub fn surface(model: rl.Model, file: []const u8) void {
    const cold = std.mem.eql(u8, file, "alpine/boulders.glb") or std.mem.eql(u8, file, "alpine/slab.glb") or std.mem.eql(u8, file, "alpine/outcrop.glb");
    const coast = std.mem.eql(u8, file, "islands/outcrop.glb") or std.mem.eql(u8, file, "islands/rock.glb");
    if (!cold and !coast and !std.mem.eql(u8, file, "forest/boulder.glb")) return;
    const bounds = rl.GetModelBoundingBox(model);
    const scale = 1.0 / @max(0.1, bounds.max.y - bounds.min.y);
    const smooth = @import("shared").terrain.smooth;
    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        if (m.vertices == null or m.normals == null or m.colors == null) continue;
        const size: usize = @intCast(m.vertexCount);
        for (0..size) |i| {
            const p = pos(m, i);
            const n = m.normals[i * 3 ..][0..3];
            const c = m.colors[i * 4 ..][0..4];
            // Gently dipping bedding and broken snow or lichen margins.
            const bed = p.y + 0.16 * p.x - 0.08 * p.z;
            const grain = @sin(bed * 6.7 + 0.75 * @sin(p.x * 2.1 + p.z));
            const ridge = smooth(0.54, 0.97, grain);
            const foot = 1 - smooth(0.03, 0.39, (p.y - bounds.min.y) * scale + 0.045 * grain);
            const shelf = smooth(0.46, 0.89, n[1] + 0.09 * grain);
            const wet = if (coast) foot * 0.22 else foot * 0.13;
            const wash = if (cold) [3]f32{ 0.90, 0.95, 1 } else if (coast) [3]f32{ 1.0, 0.937, 0.84 } else [3]f32{ 0.47, 0.55, 0.29 };
            const amount = if (cold) 0.36 * shelf else if (coast) 0.065 * ridge else 0.15 * shelf * (0.4 + 0.6 * ridge);
            for (0..3) |j| {
                const v: f32 = @floatFromInt(c[j]);
                const color = v * (1.0 - wet + 0.037 * grain - 0.071 * ridge);
                c[j] = @intFromFloat(std.math.clamp(@round(color + (wash[j] * (if (cold) @max(v, 207) else v) - color) * amount), 0, 255));
            }
        }
        rl.UpdateMeshBuffer(m, 3, m.colors, @intCast(size * 4), 0);
    }
}

fn pos(m: rl.Mesh, i: usize) Vec3 {
    const a = m.vertices[i * 3 ..][0..3];
    return .{ .x = a[0], .y = a[1], .z = a[2] };
}
fn vertex(m: rl.Mesh, t: usize, k: usize) usize {
    const i = t * 3 + k % 3;
    return if (m.indices == null) i else m.indices[i];
}
fn before(a: Vec3, b: Vec3) bool {
    if (a.x != b.x) return a.x < b.x;
    if (a.y != b.y) return a.y < b.y;
    return a.z < b.z;
}
const Edge = struct {
    a: Vec3,
    b: Vec3,
    n: Vec3,
    t: usize,
    k: usize,
    flip: bool,
    height: f32,
    fn less(_: void, a: Edge, b: Edge) bool {
        if (!std.meta.eql(a.a, b.a)) return before(a.a, b.a);
        return before(a.b, b.b);
    }
};
const Cut = struct {
    first: usize,
    score: f32,
    fn greater(_: void, a: Cut, b: Cut) bool {
        return a.score > b.score;
    }
};

pub fn refine(model: rl.Model, file: []const u8, detail: u8) void {
    if (std.mem.eql(u8, file, "construction/spoil.glb")) {
        for (model.meshes[0..@intCast(model.meshCount)]) |*part| @import("constructiondetail.zig").spoil(part, detail);
        return;
    }
    const beds = std.mem.startsWith(u8, file, "frontier") or std.mem.startsWith(u8, file, "desert_race");
    for (model.meshes[0..@intCast(model.meshCount)]) |*part| split(part, detail, beds) catch continue;
}

fn split(m: *rl.Mesh, detail: u8, beds: bool) !void {
    if (m.triangleCount < 4 or m.triangleCount > 16384 or m.normals == null or m.vertices == null) return;
    const tris: usize = @intCast(m.triangleCount);
    const gpa = std.heap.page_allocator;
    const edges = try gpa.alloc(Edge, tris * 3);
    defer gpa.free(edges);
    var len: usize = 0;
    for (0..tris) |t| {
        const p = [3]Vec3{ pos(m.*, vertex(m.*, t, 0)), pos(m.*, vertex(m.*, t, 1)), pos(m.*, vertex(m.*, t, 2)) };
        const cross = p[1].sub(p[0]).cross(p[2].sub(p[0]));
        const area = cross.length();
        if (area < 0.0003) continue;
        const n = cross.scale(1 / area);
        for (0..3) |k| {
            const a = p[k];
            const b = p[(k + 1) % 3];
            const span = b.sub(a).length();
            if (span < 0.10) continue;
            const flip = before(b, a);
            edges[len] = .{ .a = if (flip) b else a, .b = if (flip) a else b, .n = n, .t = t, .k = k, .flip = flip, .height = area / span };
            len += 1;
        }
    }
    std.mem.sort(Edge, edges[0..len], {}, Edge.less);
    const cuts = try gpa.alloc(Cut, len / 2);
    defer gpa.free(cuts);
    var count: usize = 0;
    var start: usize = 0;
    while (start < len) {
        const e = edges[start];
        var end = start + 1;
        while (end < len and std.meta.eql(e.a, edges[end].a) and std.meta.eql(e.b, edges[end].b)) end += 1;
        defer start = end;
        if (end - start != 2) continue;
        const other = edges[start + 1];
        const cosine = e.n.dot(other.n);
        if (e.flip == other.flip or cosine < 0.12 or e.n.y + other.n.y < -1.1) continue;
        const d = e.b.sub(e.a);
        const altitude = @min(other.height, e.height);
        if (altitude < 0.045) continue;
        // Prefer stony ridges to diagonals across a nearly planar cap.
        const priority = if (beds) 0.65 + @abs(d.y) / d.length() else 1.0;
        cuts[count] = .{ .first = start, .score = priority * @min(d.length(), 2 * altitude) * (1.6 - cosine) };
        count += 1;
    }
    std.mem.sort(Cut, cuts[0..count], {}, Cut.greater);
    const taken = try gpa.alloc(bool, tris);
    defer gpa.free(taken);
    @memset(taken, false);
    const room = @min(tris * detail / 4, (65536 -| @as(usize, @intCast(m.vertexCount))) / 2);
    var chosen: usize = 0;
    for (cuts[0..count]) |c| {
        if (chosen == room) break;
        const a = edges[c.first].t;
        const b = edges[c.first + 1].t;
        if (taken[a] or taken[b]) continue;
        taken[a] = true;
        taken[b] = true;
        cuts[chosen] = c;
        chosen += 1;
    }
    if (chosen == 0) return;
    var out = ext.begin(m, chosen * 2, chosen * 2) orelse return;
    for (cuts[0..chosen], 0..) |c, i| {
        const a = edges[c.first];
        const b = edges[c.first + 1];
        const n = a.n.add(b.n).normalize();
        const d = a.b.sub(a.a);
        const side = if (beds) (Vec3{ .x = n.x, .z = n.z }).normalize() else n;
        const layer = @sin(a.a.y * 4.2 + a.a.x * 0.23 - a.a.z * 0.31);
        const fraction = 0.47 + 0.14 * layer;
        const depth = @min(@min(a.height, b.height), d.length() * 0.65);
        const lift = @min(depth * 0.135, if (beds) @as(f32, 0.25) else 0.115);
        const displacement = side.scale(lift * (0.32 + 0.92 * layer));
        const point = a.a.lerp(a.b, fraction).add(displacement);
        for (edges[c.first..][0..2], 0..) |e, k| {
            const v: usize = @as(usize, @intCast(m.vertexCount)) + i * 2 + k;
            const u = vertex(m.*, e.t, e.k);
            const w = vertex(m.*, e.t, e.k + 1);
            const tip = vertex(m.*, e.t, e.k + 2);
            const f = if (e.flip) 1 - fraction else fraction;
            out.vertices[v * 3 ..][0..3].* = .{ point.x, point.y, point.z };
            inline for (.{ "texcoords", "texcoords2", "tangents" }, .{ 2, 2, 4 }) |name, width| {
                const arr = @field(out, name);
                if (arr != null) for (0..width) |j| {
                    arr[v * width + j] = arr[u * width + j] * (1 - f) + arr[w * width + j] * f;
                };
            }
            const axis = pos(m.*, w).sub(pos(m.*, u)).normalize();
            const normal = e.n.sub(e.n.cross(axis).scale(-displacement.dot(e.n) / e.height)).normalize();
            out.normals[v * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
            if (out.colors != null) {
                const shade = 1 + @min(layer, 0) * 0.105;
                for (0..3) |j| {
                    const x: f32 = @floatFromInt(out.colors[u * 4 + j]);
                    const y: f32 = @floatFromInt(out.colors[w * 4 + j]);
                    out.colors[v * 4 + j] = @intFromFloat(@round((x + (y - x) * f) * shade));
                }
                out.colors[v * 4 + 3] = out.colors[u * 4 + 3];
            }
            out.indices[e.t * 3 ..][0..3].* = .{ @intCast(u), @intCast(v), @intCast(tip) };
            out.indices[(tris + i * 2 + k) * 3 ..][0..3].* = .{ @intCast(v), @intCast(w), @intCast(tip) };
        }
    }
    ext.finish(m, &out);
}
