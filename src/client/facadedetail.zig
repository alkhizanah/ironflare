// Window joinery follows the original glazed triangles. Never infer an
// opening from a building's bounding box, which could span an entrance.
const std = @import("std");
const rl = @import("raylib");
const V = @import("shared").math.Vec3;
const Bars = @import("meshext.zig").Bars;
const mat = @import("matlib.zig");

const Window = struct {
    n: V,
    plane: f32,
    left: f32,
    right: f32,
    bottom: f32,
    top: f32,
    fn point(self: Window, along: f32, h: f32, d: f32) V {
        const axis = V{ .x = self.n.z, .z = -self.n.x };
        return self.n.scale(self.plane + d).add(axis.scale(along)).add(.{ .y = h });
    }
    fn merge(a: *Window, b: Window) bool {
        if (a.n.dot(b.n) < 0.9999 or @abs(a.plane - b.plane) > 0.012 or a.left > b.right + 0.08 or a.right < b.left - 0.08 or a.top < b.bottom - 0.045 or a.bottom > b.top + 0.045) return false;
        a.left = @min(a.left, b.left);
        a.right = @max(a.right, b.right);
        a.top = @max(a.top, b.top);
        a.bottom = @min(a.bottom, b.bottom);
        return true;
    }

    fn assemble(w: Window, bars: *Bars, island: bool, high: bool) void {
        const width = w.right - w.left;
        const height = w.top - w.bottom;
        if (width < 0.23 or height < 0.36 or width > 4.3 or height > 3.2 or w.bottom < 0.08) return;
        const trim: [4]u8 = if (island) .{ 211, 225, 232, 251 } else .{ 102, 109, 108, mat.alpha(15) };
        const sill: [4]u8 = if (island) .{ 229, 225, 213, 249 } else .{ 183, 181, 172, mat.alpha(5) };
        const frame_uv: [2]f32 = if (island) .{ 0.67, 0.48 } else .{ 0.50, 0.45 };
        const ledge_uv: [2]f32 = if (island) .{ 0.11, 0.16 } else .{ 0.35, 0.32 };
        // Projecting sill and narrow return lip under the head.
        bars.bar(w.point(w.left - 0.068, w.bottom - 0.038, 0.035), w.point(w.right + 0.068, w.bottom - 0.038, 0.035), 0.065, 0.18, sill, ledge_uv);
        bars.bar(w.point(w.left - 0.031, w.top + 0.008, 0.022), w.point(w.right + 0.031, w.top + 0.008, 0.022), 0.035, 0.088, trim, frame_uv);
        if (!high or bars.left < 2) return;
        const along_x = @abs(w.n.x) > 0.5;
        for ([2]f32{ w.left, w.right }) |x| {
            bars.bar(w.point(x, w.bottom - 0.006, 0.019), w.point(x, w.top, 0.019), if (along_x) 0.072 else 0.027, if (along_x) 0.027 else 0.072, trim, frame_uv);
        }
        if (island and height > 0.58) {
            const y = w.bottom + height * 0.63;
            bars.bar(w.point(w.left, y, 0.014), w.point(w.right, y, 0.014), 0.019, 0.038, trim, frame_uv);
        } else if (!island and width > 1.5) {
            const x = 0.5 * (w.left + w.right);
            bars.bar(w.point(x, w.bottom, 0.014), w.point(x, w.top, 0.014), if (along_x) 0.051 else 0.032, if (along_x) 0.032 else 0.051, trim, frame_uv);
        }
    }
};

fn panel(m: rl.Mesh, t: usize, island: bool) ?Window {
    var p: [3]V = undefined;
    var u: f32 = 0;
    var v: f32 = 0;
    for (0..3) |k| {
        const i: usize = if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;
        const alpha = m.colors[i * 4 + 3];
        if (island) {
            if (alpha != 248) return null;
        } else if (alpha != 64 and alpha != 72 and alpha != 80 and alpha != 147 and alpha != 248) return null;
        const a = m.vertices[3 * i ..][0..3];
        p[k] = .{ .x = a[0], .y = a[1], .z = a[2] };
        u += m.texcoords[i * 2] / 3;
        v += m.texcoords[i * 2 + 1] / 3;
        if (!island and alpha == 248 and m.texcoords[i * 2 + 1] > 0.167) return null;
    }
    if (island and (u < 0.914 or u > 0.985 or v < 0.53 or v > 0.714)) return null;
    const face = p[1].sub(p[0]).cross(p[2].sub(p[0]));
    if (face.length() < 0.018) return null;
    const n = face.normalize();
    if (@abs(n.y) > 0.012 or @max(@abs(n.x), @abs(n.z)) < 0.9999) return null;
    const dir = V{ .x = n.z, .z = -n.x };
    const l = p[0].dot(dir);
    const r = p[1].dot(dir);
    const s = p[2].dot(dir);
    const w = Window{ .n = n, .plane = p[0].dot(n), .left = @min(l, r, s), .right = @max(l, r, s), .bottom = @min(p[0].y, p[1].y, p[2].y), .top = @max(p[0].y, p[1].y, p[2].y) };
    if (w.right - w.left < 0.11 or w.top - w.bottom < 0.14) return null;
    return w;
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, max_triangles: usize) void {
    const island = std.mem.startsWith(u8, file, "islands/");
    if (@import("buildingfinish.zig").forFile(file, 1024) == null or std.mem.endsWith(u8, file, "greenhouse.glb")) return;
    var room = max_triangles;
    for (model.meshes[0..@intCast(model.meshCount)]) |m| room -|= @intCast(m.triangleCount);
    for (model.meshes[0..@intCast(model.meshCount)]) |*part| {
        if (part.colors == null or part.texcoords == null or part.normals == null) continue;
        var panes: [192]Window = undefined;
        var used: usize = 0;
        for (0..@intCast(part.triangleCount)) |t| {
            var w = panel(part.*, t, island) orelse continue;
            var index: usize = 0;
            while (index < used) {
                if (w.merge(panes[index])) {
                    used -= 1;
                    panes[index] = panes[used];
                } else index += 1;
            }
            if (used == panes.len) break;
            panes[used] = w;
            used += 1;
        }
        const before = part.triangleCount;
        var bars = Bars.begin(part, @min(room / 12, used * if (detail == 2) @as(usize, 5) else 2)) orelse continue;
        for (panes[0..used]) |w| w.assemble(&bars, island, detail == 2);
        bars.finish();
        room -|= @intCast(part.triangleCount - before);
    }
}
