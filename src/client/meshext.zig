//! Load-time additions to static, Raylib-owned props. Preserve vertex order
//! (including baked AO) and replace a mesh in its existing material slot.
const std = @import("std");
const rl = @import("raylib");
const Vec3 = @import("shared").math.Vec3;

pub fn begin(part: *rl.Mesh, extra_vertices: usize, extra_triangles: usize) ?rl.Mesh {
    return extend(part, extra_vertices, extra_triangles) catch null;
}

fn extend(part: *rl.Mesh, extra_vertices: usize, extra_triangles: usize) !rl.Mesh {
    if (part.vertices == null or part.vertexCount <= 0 or part.triangleCount <= 0 or
        part.boneCount != 0 or part.boneIndices != null or part.animVertices != null) return error.NotStatic;
    const v: usize = @intCast(part.vertexCount);
    const t: usize = @intCast(part.triangleCount);
    if (v +| extra_vertices > 65536 or t +| extra_triangles > std.math.maxInt(c_uint) / 6) return error.TooLarge;
    if (part.indices == null and t * 3 != v) return error.BadIndices;
    var out = std.mem.zeroes(rl.Mesh);
    errdefer rl.UnloadMesh(out);
    out.vertexCount = @intCast(v + extra_vertices);
    out.triangleCount = @intCast(t + extra_triangles);
    inline for (.{ "vertices", "normals", "texcoords", "texcoords2", "colors", "tangents" }, .{ 3, 3, 2, 2, 4, 4 }) |name, width| {
        const src = @field(part, name);
        if (src != null) {
            const bytes = (v + extra_vertices) * width * @sizeOf(@TypeOf(src[0]));
            const dst: @TypeOf(src) = @ptrCast(@alignCast(rl.MemAlloc(@intCast(bytes)) orelse return error.OutOfMemory));
            @memcpy(dst[0 .. v * width], src[0 .. v * width]);
            @field(out, name) = dst;
        }
    }
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast((t + extra_triangles) * 6)) orelse return error.OutOfMemory));
    if (part.indices != null) {
        @memcpy(out.indices[0 .. t * 3], part.indices[0 .. t * 3]);
    } else {
        for (out.indices[0..v], 0..) |*id, i| id.* = @intCast(i);
    }
    return out;
}

pub fn finish(part: *rl.Mesh, next: *rl.Mesh) void {
    rl.UploadMesh(next, false);
    rl.UnloadMesh(part.*);
    part.* = next.*;
}

const ext = @This();

/// A bar uses 12 triangles and 24 flat-shaded vertices. Width and depth
/// are full dimensions. Vertical beams take width along X and depth along Z.
pub const Bars = struct {
    part: *rl.Mesh,
    next: rl.Mesh,
    left: usize,
    v: usize,
    t: usize,

    pub fn begin(part: *rl.Mesh, max_bars: usize) ?Bars {
        if (part.colors == null or part.normals == null or part.vertexCount <= 0) return null;
        const v: usize = @intCast(part.vertexCount);
        const room = @min(max_bars, (65536 -| v) / 24);
        if (room == 0) return null;
        return .{
            .part = part,
            .next = ext.begin(part, room * 24, room * 12) orelse return null,
            .left = room,
            .v = v,
            .t = @intCast(part.triangleCount),
        };
    }

    pub fn finish(self: *Bars) void {
        if (self.v == self.part.vertexCount) {
            rl.UnloadMesh(self.next);
            return;
        }
        self.next.vertexCount = @intCast(self.v);
        self.next.triangleCount = @intCast(self.t);
        ext.finish(self.part, &self.next);
    }

    pub fn bar(self: *Bars, a: Vec3, b: Vec3, width: f32, depth: f32, rgba: [4]u8, uv: [2]f32) void {
        self.beam(a, b, width, depth, rgba, uv, uv);
    }

    /// Run a board chart along the member, past each rotation of the beam.
    pub fn beam(self: *Bars, a: Vec3, b: Vec3, width: f32, depth: f32, rgba: [4]u8, uv: [2]f32, end: [2]f32) void {
        if (self.left == 0) return;
        const axis = b.sub(a);
        const len = axis.length();
        if (len < 0.0001 or width <= 0 or depth <= 0) return;
        const y = axis.scale(1 / len);
        const ref: Vec3 = if (@abs(y.y) > 0.98) .{ .z = -1 } else .{ .y = 1 };
        const x = ref.cross(y).normalize();
        const z = x.cross(y);
        const dirs = [3]Vec3{ x, y, z };
        const sides = [3]Vec3{ x.scale(width * 0.5), axis.scale(0.5), z.scale(depth * 0.5) };
        const mid = a.lerp(b, 0.5);
        const m = self.next;
        for (0..3) |i| {
            const u = (i + 1) % 3;
            const w = (i + 2) % 3;
            for ([_]f32{ -1, 1 }) |sign| {
                const center = mid.add(sides[i].scale(sign));
                const n = dirs[i].scale(sign);
                const tangent = dirs[u];
                for ([_]u16{ 0, 1, 2, 0, 2, 3 }, 0..) |corner, k| m.indices[self.t * 3 + k] = @intCast(self.v + corner);
                self.t += 2;
                for (0..4) |k| {
                    const p = center.add(sides[u].scale(if (k == 1 or k == 2) 1 else -1)).add(sides[w].scale(if (k >= 2) sign else -sign));
                    const v = self.v;
                    m.vertices[v * 3 ..][0..3].* = .{ p.x, p.y, p.z };
                    m.normals[v * 3 ..][0..3].* = .{ n.x, n.y, n.z };
                    m.colors[v * 4 ..][0..4].* = rgba;
                    if (m.texcoords != null) {
                        const along = k == 1 or k == 2;
                        const across = (k >= 2) == (sign > 0);
                        m.texcoords[v * 2 ..][0..2].* = .{
                            if (if (w == 1) across else along) end[0] else uv[0],
                            if (if (w == 1) along else across) end[1] else uv[1],
                        };
                    }
                    if (m.texcoords2 != null) m.texcoords2[v * 2 ..][0..2].* = .{ 0, 0 };
                    if (m.tangents != null) m.tangents[v * 4 ..][0..4].* = .{ tangent.x, tangent.y, tangent.z, sign };
                    self.v += 1;
                }
            }
        }
        self.left -= 1;
    }
};
