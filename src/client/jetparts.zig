const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const air = @import("air.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const vec = shared.math.vec;

pub const count = 4;

const Set = struct {
    meshes: [count]rl.Mesh = undefined,
    models: [count]rl.Model = undefined,
    first: c_int = 0,
    ready: bool = false,
};

pub var burnt = false;
var sets: [air.count]Set = @splat(.{});

fn piece(x: f32, z: f32, span: f32, split: f32) usize {
    if (x > span * 0.3) return 0;
    if (x < -span * 0.3) return 1;

    return if (z > split) 2 else 3;
}

fn corner(m: rl.Mesh, t: usize, k: usize) usize {
    return if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;
}

fn floats(n: usize) [*c]f32 {
    return @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * @sizeOf(f32)))));
}

pub fn make(kind: usize, model: rl.Model) void {
    if (sets[kind].ready or model.meshCount == 0) return;

    const box = rl.GetModelBoundingBox(model);
    const span = @max(@abs(box.min.x), @abs(box.max.x));
    const split = box.min.z + (box.max.z - box.min.z) * 0.52;
    const main = model.meshMaterial[0];
    var sizes: [count]usize = @splat(0);

    for (0..2) |round| {
        if (round == 1) {
            for (&sets[kind].meshes, sizes) |*m, n| {
                m.* = std.mem.zeroes(rl.Mesh);

                if (n == 0) continue;

                m.vertexCount = @intCast(n * 3);
                m.triangleCount = @intCast(n);
                m.vertices = floats(n * 9);
                m.normals = floats(n * 9);
                m.texcoords = floats(n * 6);
            }

            sizes = @splat(0);
        }

        for (model.meshes[0..@intCast(model.meshCount)], 0..) |m, i| {
            if (m.vertices == null or model.meshMaterial[i] != main) continue;

            for (0..@intCast(m.triangleCount)) |t| {
                var x: f32 = 0;
                var z: f32 = 0;

                for (0..3) |k| {
                    const v = corner(m, t, k);

                    x += m.vertices[v * 3] / 3;
                    z += m.vertices[v * 3 + 2] / 3;
                }

                const p = piece(x, z, span, split);

                if (round == 1) {
                    const out = &sets[kind].meshes[p];

                    for (0..3) |k| {
                        const v = corner(m, t, k);
                        const o = sizes[p] * 3 + k;

                        for (0..3) |a| {
                            out.vertices[o * 3 + a] = m.vertices[v * 3 + a];
                            out.normals[o * 3 + a] = if (m.normals != null) m.normals[v * 3 + a] else 0;
                        }

                        for (0..2) |a| out.texcoords[o * 2 + a] = if (m.texcoords != null) m.texcoords[v * 2 + a] else 0;
                    }
                }

                sizes[p] += 1;
            }
        }
    }

    sets[kind].first = main;

    for (&sets[kind].meshes, &sets[kind].models) |*m, *out| {
        out.* = model;
        out.meshCount = if (m.vertexCount > 0) 1 else 0;
        out.meshes = m;
        out.meshMaterial = &sets[kind].first;

        if (m.vertexCount == 0) continue;

        rl.UploadMesh(m, false);
        mesh.dropCpu(out.*);
    }

    sets[kind].ready = true;
}

pub fn forget(kind: usize) void {
    const s = &sets[kind];

    if (!s.ready) return;

    for (s.meshes) |m| {
        if (m.vertexCount > 0) rl.UnloadMesh(m);
    }

    s.ready = false;
}

pub fn drop() void {
    for (0..sets.len) |kind| forget(kind);
}

pub fn ready(kind: usize) bool {
    return sets[kind].ready;
}

pub fn draw(r: *gfx.Renderer, kind: usize, part: usize, at: Vec3, basis: Basis, scale: f32) void {
    const s = &sets[kind];

    if (!s.ready or s.models[part].meshCount == 0) return;

    air.painted(s.models[part], true);

    const paint = &s.models[part].materials[@intCast(s.first)].maps[0].color;
    const was = paint.*;

    if (burnt) paint.* = .{ .r = 52, .g = 47, .b = 44, .a = was.a };

    r.drawModelLit(s.models[part], mesh.transform(at, basis, scale));
    paint.* = was;
}
