// Near woodland models. Follow the exported fan and strip boundaries so the
// silhouette can bend while retaining separate bark, petal and gill normals.
const std = @import("std");
const rl = @import("raylib");
const ext = @import("meshext.zig");
const math = @import("shared").math;
const Vec = math.Vec3;
const Kind = enum { flower, lily, toadstool };

fn point(m: rl.Mesh, id: usize) Vec {
    const a = m.vertices[id * 3 ..][0..3];
    return math.vec(a[0], a[1], a[2]);
}

fn write(m: rl.Mesh, id: usize, p: Vec) void {
    m.vertices[id * 3 ..][0..3].* = .{ p.x, p.y, p.z };
}

const Profile = struct {
    m: rl.Mesh,
    v: usize,
    t: usize,

    // Cut the edge directly opposite the given corner, preserving winding.
    fn split(self: *Profile, face: usize, corner: usize, delta: Vec) void {
        const m = self.m;
        const tri = m.indices[face * 3 ..][0..3].*;
        const a: usize = tri[(corner + 1) % 3];
        const b: usize = tri[(corner + 2) % 3];
        const j = self.v;
        write(m, j, point(m, a).lerp(point(m, b), 0.5).add(delta));
        inline for (.{ "normals", "texcoords", "texcoords2", "tangents" }, .{ 3, 2, 2, 4 }) |key, width| {
            const data = @field(m, key);
            if (data != null) for (0..width) |c| {
                data[j * width + c] = (data[a * width + c] + data[b * width + c]) * 0.5;
            };
        }
        for (0..4) |c| m.colors[j * 4 + c] = @intCast((@as(u16, m.colors[a * 4 + c]) + m.colors[b * 4 + c]) / 2);
        m.indices[face * 3 + (corner + 2) % 3] = @intCast(j);
        m.indices[self.t * 3 ..][0..3].* = .{ tri[corner], @intCast(j), @intCast(b) };
        self.t += 1;
        self.v += 1;
    }

    fn cap(self: *Profile, start: usize, high: bool) void {
        // Each mushroom has three rings of nine sectors. Centre every new
        // rim point on the same arc on both sides of the gill seam.
        const m = self.m;
        for (0..3) |ring| {
            if (ring == 0 and !high) continue;
            const base = start + 37 + 18 * ring;
            var center = Vec{};
            for (0..9) |side| center = center.add(point(m, m.indices[(base + 2 * side) * 3]));
            center = center.scale(1.0 / 9.0);
            for (0..9) |side| {
                const at = base + 2 * side;
                const face = if (ring == 0) start + 28 + side else at - 18;
                // The largest cap closes its last gill sector after the
                // underside fan in the exported index stream.
                const other = if (at == 89) 97 else at + 1;
                const a = point(m, m.indices[face * 3 + 1]);
                const b = point(m, m.indices[face * 3 + 2]);
                const d = a.lerp(b, 0.5).sub(center).scale(0.061);
                self.split(face, 0, d);
                self.split(other, 1, d);
            }
        }
    }

    fn pads(self: *Profile, high: bool) void {
        const m = self.m;
        for (0..28) |i| {
            if (!high and i >= 20) break;
            const q = m.indices[3 * i ..][0..3];
            const mid = point(m, q[1]).lerp(point(m, q[2]), 0.5);
            const radial = mid.sub(point(m, q[0]));
            const lift = 0.004 * @sin(@as(f32, @floatFromInt(i)) * 2.17);
            self.split(i, 0, math.vec(radial.x * 0.047, lift, radial.z * 0.047));
        }
        if (high) for (0..12) |i| {
            // The centre fold is shared by two sides of each raised petal.
            const bend = math.up.scale(if (i % 2 == 0) -0.010 else -0.006);
            self.split(28 + 2 * i, 2, bend);
            self.split(29 + 2 * i, 1, bend);
        };
    }

    fn sprays(self: *Profile, high: bool) void {
        // Cup the seven blossoms in two stages. Both sides of the radial
        // seam must reach the same height, even on the two folded buds.
        for (0..7) |i| {
            const base = 18 + i * 6;
            const bud = i == 2 or i == 5;
            const d = math.up.scale(if (bud) -0.007 else -0.004);
            for (0..4) |j| {
                if (high or j % 2 == 0) self.split(base + j, 2, d);
                if (high or j % 2 == 1) self.split(base + j, 1, d);
            }
        }
    }
};

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (model.meshCount != 1 or !std.mem.startsWith(u8, file, "forest/") or !std.mem.endsWith(u8, file, ".glb")) return;
    const kind = std.meta.stringToEnum(Kind, file[7 .. file.len - 4]) orelse return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.indices == null or m.colors == null or m.texcoords == null or m.normals == null) return;
    const expected: usize = switch (kind) {
        .flower => 58,
        .lily => 52,
        .toadstool => 294,
    };
    if (m.triangleCount != expected) return;
    if (kind == .toadstool and m.vertexCount == 599) {
        // Off-white colour occupied entire triangular facets in the old
        // cap mesh. Keep their warm highlight with the red cap pigment.
        for (0..3) |i| {
            const first = (98 * i + 28) * 3;
            for (m.indices[first..][0 .. 45 * 3]) |id| {
                const c = m.colors[@as(usize, id) * 4 ..][0..3];
                if (c[1] > 96 and c[2] > 90) {
                    c[1] = @intCast((@as(u16, c[0]) * 42) / 100);
                    c[2] = @intCast((@as(u16, c[0]) * 25) / 100);
                }
            }
        }
        rl.UpdateMeshBuffer(m.*, 3, m.colors, m.vertexCount * 4, 0);
    }
    if (kind == .flower and m.vertexCount == 87) {
        // Seat the painted stem tip at its real UV position under the
        // flower, including mirrored cards. The tip isn't at the card centre.
        for (0..7) |i| {
            const q = m.indices[(17 + 6 * i) * 3 ..][0..6];
            const first_u = m.texcoords[2 * q[1]] * 512;
            const last_u = m.texcoords[2 * q[2]] * 512;
            const tip: f32 = if (first_u < 384) 343.0 else 413.5;
            if (@abs(first_u - last_u) < 1) continue;
            const goal = point(m.*, q[3]);
            const shift = goal.sub(point(m.*, q[1]).lerp(point(m.*, q[2]), (tip - first_u) / (last_u - first_u)));
            for (q[1..3]) |v| {
                write(m.*, v, point(m.*, v).add(shift));
                m.texcoords[2 * v + 1] = 140.5 / 512.0;
            }
        }
        rl.UpdateMeshBuffer(m.*, 0, m.vertices, m.vertexCount * 12, 0);
        rl.UpdateMeshBuffer(m.*, 1, m.texcoords, m.vertexCount * 8, 0);
    }
    const high = detail >= 2;
    const extra: usize = switch (kind) {
        .lily => if (high) 52 else 20,
        .toadstool => if (high) 162 else 108,
        .flower => if (high) 56 else 28,
    };
    if (detail == 0 or cap < expected + extra) return;
    var shape = Profile{ .m = ext.begin(m, extra, extra) orelse return, .v = @intCast(m.vertexCount), .t = expected };
    switch (kind) {
        .lily => shape.pads(high),
        .toadstool => for (0..3) |i| shape.cap(98 * i, high),
        .flower => shape.sprays(high),
    }
    std.debug.assert(shape.t == expected + extra);
    ext.finish(m, &shape.m);
}
