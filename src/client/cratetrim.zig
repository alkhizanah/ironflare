// The suburb beverage crate has two freestanding painted strips. Fit the
// openings with solid hand-hole boards. Keep the original AO vertex order.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const ext = @import("meshext.zig");

const Writer = struct {
    mesh: rl.Mesh,
    v: usize,
    t: usize,

    fn quad(w: *Writer, a: Vec3, b: Vec3, c: Vec3, d: Vec3, shade: f32) void {
        const normal = b.sub(a).cross(c.sub(a)).normalize();
        const base: u16 = @intCast(w.v);
        w.mesh.indices[3 * w.t ..][0..6].* = .{ base, base + 1, base + 2, base, base + 2, base + 3 };
        w.t += 2;
        for ([_]Vec3{ a, b, c, d }) |p| {
            const v = w.v;
            w.mesh.vertices[3 * v ..][0..3].* = .{ p.x, p.y, p.z };
            w.mesh.normals[3 * v ..][0..3].* = .{ normal.x, normal.y, normal.z };
            // Continue the adjacent slats' horizontal grain around the lip.
            w.mesh.texcoords[2 * v ..][0..2].* = .{ 0.46 + 0.78 * p.x + 1.1 * @abs(p.z), 0.6 - 2.08 * p.y - 0.41 * @abs(p.z) };
            for ([_]f32{ 146, 113, 81 }, 0..) |channel, k| w.mesh.colors[v * 4 + k] = @intFromFloat(channel * shade);
            w.mesh.colors[v * 4 + 3] = 87; // wood swatch in the suburb prop atlas
            w.v += 1;
        }
    }
};

const Ring = struct { radius: f32, depth: f32, shade: f32 };
const section = [_]Ring{
    .{ .radius = 0, .depth = 0.2078, .shade = 0.94 },
    .{ .radius = 0.024, .depth = 0.2078, .shade = 1.08 },
    .{ .radius = 0.0205, .depth = 0.2065, .shade = 0.91 },
    .{ .radius = 0.019, .depth = 0.203, .shade = 0.60 },
    .{ .radius = 0.019, .depth = 0.182, .shade = 0.67 },
    .{ .radius = 0.0205, .depth = 0.1785, .shade = 0.73 },
    .{ .radius = 0.024, .depth = 0.1772, .shade = 0.62 },
    .{ .radius = 0, .depth = 0.1772, .shade = 0.74 },
};

// Two semicircular ends joined by straight runs. The outer contour shares
// the exact number of stations so the bevel cannot leave seams at the ends.
fn point(side: f32, station: usize, steps: usize, ring: Ring) Vec3 {
    const sign: f32 = if (station <= steps) 1 else -1;
    const u = @as(f32, @floatFromInt(station % (steps + 1))) / @as(f32, @floatFromInt(steps));
    const theta = (u - 0.5) * std.math.pi;
    const x = if (ring.radius == 0) 0.054 + 0.110 * @min(1, 4 * @min(u, 1 - u)) else 0.054 + ring.radius * @cos(theta);
    const y = if (ring.radius == 0) 0.045 * std.math.clamp((u - 0.5) * 4, -1, 1) else ring.radius * @sin(theta);
    return math.vec(side * sign * x, 0.265 + sign * y, side * ring.depth);
}

fn handHole(w: *Writer, side: f32, steps: usize) void {
    const stations = 2 * (steps + 1);
    const profile: []const usize = if (steps == 4) &.{ 0, 1, 3, 4, 6, 7 } else &.{ 0, 1, 2, 3, 4, 5, 6, 7 };
    for (profile, 0..) |id, j| {
        const outer = section[id];
        const inner = section[profile[(j + 1) % profile.len]];
        for (0..stations) |i| {
            const next = (i + 1) % stations;
            w.quad(point(side, i, steps, outer), point(side, next, steps, outer), point(side, next, steps, inner), point(side, i, steps, inner), outer.shade);
        }
    }
    // Close the raw interior side of the existing centre rail, leaving the
    // gaps above and below it open to the same set of bottle dividers.
    const x = 0.188 * side;
    const z = 0.18036 * side;
    w.quad(math.vec(x, 0.12827, z), math.vec(-x, 0.12827, z), math.vec(-x, 0.19773, z), math.vec(x, 0.19773, z), 0.47);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (!std.mem.eql(u8, file, "japan/crate.glb") or model.meshCount != 1) return;
    const m: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (m.vertexCount != 1100 or m.triangleCount != 874 or m.indices == null or m.vertices == null or m.normals == null or m.texcoords == null or m.colors == null or m.tangents != null or m.texcoords2 != null) return;
    // These spans belong to the imported crate only. Fail closed on a new export.
    if (m.colors[351 * 4 + 3] != 119 or m.colors[705 * 4 + 3] != 119 or @abs(m.vertices[317 * 3 + 1] - 0.3143) > 0.001 or @abs(m.vertices[671 * 3 + 1] - 0.3143) > 0.001) return;
    var seen: [2048]u16 = @splat(0);
    var keep: [874]bool = undefined;
    var unique: usize = 0;
    for (&keep, 0..) |*live, i| {
        const tri = m.indices[3 * i ..][0..3];
        var h = (@as(usize, tri[0]) * 197 + @as(usize, tri[1]) * 67 + tri[2]) % seen.len;
        while (seen[h] != 0) : (h = (h + 1) % seen.len) {
            const start = 3 * (seen[h] - 1);
            if (std.mem.eql(u16, tri, m.indices[start..][0..3])) break;
        }
        live.* = seen[h] == 0;
        if (live.*) {
            seen[h] = @intCast(i + 1);
            unique += 1;
        }
    }
    if (unique != 748 or cap < unique) return;
    const steps: usize = if (detail >= 2) 8 else 4;
    const quads: usize = if (detail == 0) 0 else 2 * (2 * (steps + 1) * @as(usize, if (steps == 4) 6 else 8) + 1);
    if (quads > 0 and unique + quads * 2 > cap) return;
    var w = Writer{ .mesh = ext.begin(m, 4 * quads, 2 * quads) orelse return, .v = 1100, .t = 0 };
    for (keep, 0..) |live, i| {
        if (!live) continue;
        const tri = m.indices[i * 3 ..][0..3];
        if (detail != 0 and ((tri[0] >= 347 and tri[0] < 363) or (tri[0] >= 697 and tri[0] < 713))) continue;
        w.mesh.indices[w.t * 3 ..][0..3].* = tri.*;
        w.t += 1;
    }
    if (detail != 0) {
        // Shorten the centre uprights so the grip is open all the way through.
        for ([_]usize{ 311, 661 }) |start| {
            for (start..start + 16) |v| {
                const y = &w.mesh.vertices[3 * v + 1];
                y.* = @min(y.*, 0.225);
            }
        }
        handHole(&w, 1, steps);
        handHole(&w, -1, steps);
    }
    w.mesh.triangleCount = @intCast(w.t);
    std.debug.assert(w.v == w.mesh.vertexCount and w.t <= cap);
    ext.finish(m, &w.mesh);
}
