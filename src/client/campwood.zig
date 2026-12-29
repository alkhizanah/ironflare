// Close-view timber. The midkit exporter emits consecutive bark quads
// followed by separately unwrapped end faces. Split whole longitudinal
// strips and fit their rims against the existing cuts, including UV seams.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const ext = @import("meshext.zig");

fn read(src: [*c]f32, i: usize) Vec3 {
    return math.vec(src[i * 3], src[i * 3 + 1], src[i * 3 + 2]);
}

const Sleeve = struct {
    start: usize,
    sides: usize,
    rows: usize,
    base_cut: bool = false,
    top_cut: bool = false,
    alpine: bool = false,

    fn strip(self: Sleeve, part: rl.Mesh, row: usize, side: usize) [6]u16 {
        const offset = self.start * 3 + 6 * (row * self.sides + side);
        const q = part.indices[offset..][0..6].*;
        // Slightly skewed Alpine quads can be triangulated on either diagonal.
        if (self.alpine and read(part.vertices, q[1]).distance(read(part.vertices, q[3])) < 0.00001 and
            read(part.vertices, q[2]).distance(read(part.vertices, q[5])) < 0.00001)
            return .{ q[0], q[1], q[4], q[0], q[4], q[5] };
        return q;
    }

    fn center(self: Sleeve, part: rl.Mesh, row: usize, corner: usize) Vec3 {
        var c = Vec3{};
        for (0..self.sides) |i| c = c.add(read(part.vertices, self.strip(part, row, i)[corner]));
        return c.scale(1.0 / @as(f32, @floatFromInt(self.sides)));
    }

    // The two edges on adjacent strips can have different indices, but share
    // positions. Use the same chord on both sides of each UV seam.
    fn bow(self: Sleeve, part: rl.Mesh, row: usize, side: usize, back: bool) Vec3 {
        const q = self.strip(part, row, side);
        const j: usize = if (back) 5 else 0;
        const a = read(part.vertices, q[j]);
        const b = read(part.vertices, q[if (back) 2 else 1]);
        const mid = a.lerp(b, 0.5);
        const centerline = self.center(part, row, j);
        const radial = mid.sub(centerline);
        const sag = 0.5 * (a.distance(centerline) + b.distance(centerline)) - radial.length();
        // Split firewood has actual planar cleaves. Leave those faces straight.
        const cleft = self.sides == 6 and radial.length() < 0.079;
        const bend: f32 = if (cleft) 0.12 else if (self.rows == 1) 0.95 else 0.73 + 0.32 * @sin(@as(f32, @floatFromInt(side)) * 3.79);
        return mid.add(radial.scale(bend * sag / @max(0.0001, radial.length())));
    }

    fn capVertex(self: Sleeve, part: rl.Mesh, back: bool, point: Vec3) ?u16 {
        const count = (self.sides - 2) * 3;
        const offset = self.start * 3 + self.rows * self.sides * 6 + if (back and self.base_cut) count else 0;
        for (part.indices[offset..][0..count]) |id| {
            if (read(part.vertices, id).distance(point) < 0.00001) return id;
        }
        return null;
    }
};

const Builder = struct {
    src: rl.Mesh,
    dst: rl.Mesh,
    vertex: usize,
    face: usize,

    fn midpoint(b: *Builder, a: u16, c: u16, p: Vec3, cut: bool) u16 {
        const j = b.vertex;
        b.vertex += 1;
        const normal = read(b.src.normals, a).add(read(b.src.normals, c)).normalize();
        b.dst.vertices[j * 3 ..][0..3].* = .{ p.x, p.y, p.z };
        b.dst.normals[j * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
        inline for (.{ "texcoords", "texcoords2", "tangents" }, .{ 2, 2, 4 }) |attr, w| {
            const from = @field(b.src, attr);
            const to = @field(b.dst, attr);
            if (to != null) {
                for (0..w) |k| to[j * w + k] = (from[@as(usize, a) * w + k] + from[@as(usize, c) * w + k]) * 0.5;
            }
        }
        if (cut) {
            // Continue the end-grain chart right up to the narrow bark lip.
            for ([_]f32{ 0.4375, 0.875 }, [_]f32{ 0.058, 0.116 }, 0..) |axis, border, k| {
                const t = &b.dst.texcoords[j * 2 + k];
                t.* = axis + std.math.clamp((t.* - axis) * 1.15, -border, border);
            }
        }
        for (0..4) |k| b.dst.colors[j * 4 + k] = @intCast((@as(u16, b.src.colors[@as(usize, a) * 4 + k]) + b.src.colors[@as(usize, c) * 4 + k]) / 2);
        return @intCast(j);
    }

    fn rim(b: *Builder, tube: Sleeve, back: bool, i: u16, j: u16, p: Vec3) bool {
        const a = tube.capVertex(b.src, back, read(b.src.vertices, i)) orelse return false;
        const c = tube.capVertex(b.src, back, read(b.src.vertices, j)) orelse return false;
        const tip = b.midpoint(a, c, p, !tube.alpine);
        b.dst.indices[b.face * 3 ..][0..3].* = .{ a, c, tip };
        b.face += 1;
        return true;
    }

    fn round(b: *Builder, tube: Sleeve, side: usize) bool {
        for (0..tube.rows) |row| {
            const q = tube.strip(b.src, row, side);
            const next = tube.strip(b.src, row, (side + 1) % tube.sides);
            // If a re-export changed topology, retain the authored model.
            if (read(b.src.vertices, q[0]).distance(read(b.src.vertices, q[3])) > 0.00001 or
                read(b.src.vertices, q[2]).distance(read(b.src.vertices, q[4])) > 0.00001 or
                read(b.src.vertices, q[1]).distance(read(b.src.vertices, next[0])) > 0.00001) return false;
            const lo = tube.bow(b.src, row, side, false);
            const hi = tube.bow(b.src, row, side, true);
            const u = b.midpoint(q[0], q[1], lo, false);
            const v = b.midpoint(q[2], q[5], hi, false);
            const offset = tube.start * 3 + 6 * (row * tube.sides + side);
            b.dst.indices[offset..][0..6].* = .{ q[0], u, v, q[3], v, q[5] };
            b.dst.indices[b.face * 3 ..][0..6].* = .{ u, q[1], q[2], u, q[4], v };
            b.face += 2;
            if (tube.base_cut and row == 0 and !b.rim(tube, false, q[0], q[1], lo)) return false;
            if (tube.top_cut and row + 1 == tube.rows and !b.rim(tube, true, q[2], q[5], hi)) return false;
        }
        return true;
    }
};

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1) return;
    const alpine = std.mem.eql(u8, file, "alpine/logs.glb");
    const stump = std.mem.eql(u8, file, "forest/stump.glb");
    const short = std.mem.eql(u8, file, "forest/firewood.glb");
    if (!alpine and !stump and !short and !std.mem.eql(u8, file, "forest/cordwood.glb")) return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    const expected: usize = if (alpine) 796 else if (stump) 238 else if (short) 492 else 596;
    if (part.triangleCount != expected or part.indices == null or part.colors == null or part.texcoords == null or part.normals == null) return;
    const high = detail >= 2;
    const sides: usize = if (alpine) 8 else if (short) 6 else 5;
    const logs: usize = if (alpine) 15 else if (short) 22 else 34;
    const splits: usize = if (alpine) (if (high) 8 else 4) else if (high) sides - 1 else 2;
    const roots: usize = if (high) 5 else 2;
    const extra = if (stump) 70 + 6 * 4 * roots else logs * splits * 4;
    if (expected + extra > cap) return;
    var out = Builder{
        .src = part.*,
        .dst = ext.begin(part, extra, extra) orelse return,
        .vertex = @intCast(part.vertexCount),
        .face = expected,
    };
    var finished = false;
    defer if (!finished) rl.UnloadMesh(out.dst);
    if (stump) {
        const trunk = Sleeve{ .start = 0, .rows = 3, .sides = 10, .top_cut = true };
        for (0..10) |side| if (!out.round(trunk, side)) return;
        for (0..6) |i| {
            const root = Sleeve{ .start = 118 + i * 20, .rows = 2, .sides = 5 };
            for (0..roots) |j| if (!out.round(root, (i + 2 * j) % 5)) return;
        }
    } else {
        for (0..logs) |i| {
            // Alpine timber keeps a 16-triangle heartwood overlay after each
            // cut. Interpolate its own Atlas chart instead of the forest UV disc.
            const log = Sleeve{ .alpine = alpine, .start = if (alpine) 36 + i * 44 else i * (4 * sides - 4), .rows = 1, .sides = sides, .base_cut = true, .top_cut = true };
            for (0..splits) |j| {
                const step = if (high) j else 2 * j;
                if (!out.round(log, (i * 7 + step) % sides)) return;
            }
        }
    }
    std.debug.assert(out.face == expected + extra);
    finished = true;
    ext.finish(part, &out.dst);
}
