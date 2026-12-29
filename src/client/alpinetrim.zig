// Close-range construction in the Alpine kit's metre coordinates. The service
// counter, timing gear and fascias ride in the original static mesh and LOD.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Vec3 = math.Vec3;
const Bars = @import("meshext.zig").Bars;
const finish = @import("finish.zig");

const Color = [4]u8;
const oak: Color = .{ 246, 228, 198, finish.alpha(.wood) };
const fir: Color = .{ 199, 177, 145, finish.alpha(.wood) };
const red: Color = .{ 232, 89, 67, finish.alpha(.painted_wood) };
const iron: Color = .{ 62, 69, 73, finish.alpha(.metal) };
const fold: Color = .{ 91, 99, 103, finish.alpha(.painted_metal) };
const steel: Color = .{ 155, 160, 158, finish.alpha(.metal) };
const zinc: Color = .{ 203, 202, 189, finish.alpha(.metal) };
const sides = [_]f32{ -1, 1 };

fn board(b: *Bars, a: Vec3, end: Vec3, w: f32, d: f32, c: Color) void {
    const u = 0.074 + 0.68 * std.math.clamp(a.distance(end) * 0.42, 0.24, 1);
    b.beam(a, end, w, d, c, .{ 0.074, 0.755 }, .{ u, 0.776 });
}

fn bar(b: *Bars, a: Vec3, end: Vec3, w: f32, d: f32, c: Color) void {
    b.bar(a, end, w, d, c, .{ 0.4, 0.44 });
}

fn block(b: *Bars, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32, c: Color) void {
    bar(b, v(x, y - h / 2, z), v(x, y + h / 2, z), w, d, c);
}

// A drift trapped against a standing seam. Its irregular outer ring sinks
// into the metal skin. Only the exposed slope needs triangles.
fn drift(b: *Bars, side: f32, z: f32, y: f32, run: f32, spread: f32) void {
    if (b.left == 0) return;
    const m = b.next;
    const start = b.v;
    const rim = [_][2]f32{ .{ 0, 0 }, .{ 0.94, 0.11 }, .{ 0.61, 0.86 }, .{ -0.12, 1 }, .{ -0.44, 0.61 }, .{ -1, 0.09 }, .{ -0.68, -0.42 }, .{ -0.19, -0.89 }, .{ 0.74, -0.65 } };
    for (rim, 0..) |pt, i| {
        const dy = pt[0];
        const dz = pt[1] * side;
        const py = y + run * dy;
        const x: f32 = if (i == 0) 2.703 else 2.593;
        const normal = v(side, 0.395 + dy * 0.29, dz * 0.33).normalize();
        const j = b.v;
        m.vertices[j * 3 ..][0..3].* = .{ side * (x - 0.395 * py), py, z + spread * dz };
        m.normals[j * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
        m.colors[j * 4 ..][0..4].* = if (i == 0) .{ 228, 232, 236, 255 } else .{ 207, 212, 218, 255 };
        if (m.texcoords != null) m.texcoords[j * 2 ..][0..2].* = .{ 0.405 + dz * 0.09, 0.455 + dy * 0.054 };
        if (m.texcoords2 != null) m.texcoords2[j * 2 ..][0..2].* = .{ 0, 0 };
        if (m.tangents != null) m.tangents[j * 4 ..][0..4].* = .{ 0, 0, 1, side };
        b.v += 1;
        if (i != 0) {
            m.indices[b.t * 3 ..][0..3].* = .{ @intCast(start), @intCast(j), @intCast(start + i % 8 + 1) };
            b.t += 1;
        }
    }
    b.left -= 1;
}

fn aframe(b: *Bars, high: bool) void {
    for (sides) |s| {
        for ([_]f32{ 3.257, -5.117 }) |z| {
            board(b, v(s * 2.32, 0.31, z), v(0, 6.31, z), 0.065, 0.156, oak);
        }
        block(b, s * 2.55, 0.169, -0.93, 0.084, 0.126, 8.1, fold);
        block(b, s * 2.595, 0.122, -0.93, 0.037, 0.038, 8.1, iron);
        for ([_]f32{ -3.63, -2.28, -0.93, 0.42, 1.77 }) |z| {
            bar(b, v(2.536 * s, 0.195, z), v(0.891 * s, 4.36, z), 0.043, 0.056, fold);
        }
        drift(b, s, -3.63, 4.10 + 0.13 * s, 0.61, 0.51);
        drift(b, s, -0.93, 4.24 - 0.15 * s, 0.66, 0.74);
        drift(b, s, 1.77, 4.07 + 0.12 * s, 0.51, 0.66);
        board(b, v(s * 0.593, 0.49, 2.795), v(s * 0.593, 2.908, 2.795), 0.062, 0.063, oak);
        board(b, v(s * 0.379, 1.914, -4.675), v(s * 0.379, 2.103, -4.934), 0.085, 0.088, fir);
    }
    board(b, v(-0.78, 3.007, 2.818), v(0.78, 3.007, 2.818), 0.098, 0.084, fir);
    board(b, v(-0.64, 2.111, -4.827), v(0.64, 2.111, -4.827), 0.348, 0.086, oak);
    board(b, v(0, 2.195, -4.839), v(0, 2.985, -4.839), 0.046, 0.054, oak);
    board(b, v(-0.388, 2.592, -4.836), v(0.388, 2.592, -4.836), 0.044, 0.043, oak);
    if (!high) return;
    for (sides) |s| {
        for ([_]f32{ -4.305, -2.955, -1.605, -0.255, 1.095, 2.445 }) |z| {
            bar(b, v(2.532 * s, 0.205, z), v(0.893 * s, 4.355, z), 0.024, 0.037, fold);
        }
        drift(b, s, -2.28, 2.124, 0.45, 0.69);
        drift(b, s, 0.42, 2.077 + 0.09 * s, 0.38, 0.53);
        for ([_]f32{ 0.698, 1.054, 1.41, 1.766 }) |x| {
            board(b, v(s * x, 0.43, -4.675), v(s * x, 5.93 - 2.46 * x, -4.675), 0.067, 0.054, fir);
        }
        board(b, v(s * 0.455, 2.17, -4.849), v(s * 0.455, 3.008, -4.849), 0.103, 0.061, oak);
        board(b, v(s * 1.496, 0.44, 2.689), v(s * 1.496, 2.286, 2.689), 0.067, 0.06, fir);
        for ([_]f32{ 3.12, -4.98 }) |z| {
            block(b, s * 2.254, 0.54, z, 0.407, 0.092, 0.37, iron);
            block(b, s * 2.254, 0.54, z + (if (z > 0) @as(f32, 0.193) else -0.193), 0.06, 0.06, 0.037, steel);
        }
    }
    for ([_]f32{ 0.934, 2.32 }) |h| {
        block(b, -0.395, h, 2.754, 0.318, 0.056, 0.035, iron);
        block(b, -0.541, h, 2.778, 0.044, 0.149, 0.055, steel);
    }
}

fn ranger(b: *Bars, high: bool) void {
    // Halyard, flag clips, foot sleeve and cleat. The baked pennant has
    // a scalloped tapered fly. Leave its doubled cloth faces intact.
    for ([_]f32{ 6.22, 7.002 }) |y| {
        block(b, -3.44, y, 1.14, 0.156, 0.065, 0.161, steel);
        block(b, -3.486, y, 1.214, 0.102, 0.034, 0.078, iron);
    }
    bar(b, v(-3.455, 7.148, 1.25), v(-3.455, 1.264, 1.264), 0.016, 0.016, zinc);
    block(b, -3.44, 7.125, 1.199, 0.066, 0.068, 0.165, iron);
    block(b, -3.44, 1.283, 1.209, 0.112, 0.109, 0.117, steel);
    block(b, -3.455, 1.283, 1.269, 0.039, 0.264, 0.04, iron);
    block(b, -3.44, 0.66, 1.14, 0.207, 0.32, 0.206, iron);
    block(b, -3.44, 0.796, 1.14, 0.232, 0.046, 0.232, steel);

    // Shelf edge, trestles, shutter channels and undercut awning.
    board(b, v(0.316, 1.24, 1.82), v(3.483, 1.24, 1.82), 0.092, 0.102, oak);
    block(b, 1.9, 1.188, 1.818, 3.142, 0.032, 0.072, iron);
    board(b, v(0.421, 2.269, 2.381), v(3.379, 2.269, 2.381), 0.087, 0.129, fir);
    block(b, 1.9, 2.331, 2.409, 2.975, 0.046, 0.059, steel);
    for (sides) |s| {
        const x = 1.9 + 1.292 * s;
        board(b, v(x, 1.288, 1.343), v(x, 2.231, 1.343), 0.1, 0.111, red);
        block(b, x - 0.063 * s, 1.766, 1.355, 0.032, 0.936, 0.062, iron);
        board(b, v(x, 0.793, 1.31), v(x, 1.175, 1.742), 0.09, 0.09, fir);
        block(b, x, 0.868, 1.343, 0.113, 0.255, 0.073, iron);
        board(b, v(x, 2.22, 1.317), v(x, 2.22, 2.41), 0.096, 0.107, oak);
    }
    for ([_]f32{ 1.447, 2.353 }) |x| board(b, v(x, 1.29, 1.329), v(x, 2.21, 1.329), 0.047, 0.069, fir);
    for ([_]f32{ 1.965, 2.064, 2.163 }) |y| {
        bar(b, v(0.674, y, 1.372), v(3.126, y, 1.372), 0.058, 0.087, steel);
    }
    block(b, 1.9, 1.907, 1.385, 2.453, 0.046, 0.073, iron);

    // Projecting eave ends and a red painted casing around the side door.
    for (sides) |s| {
        const z = -0.24 + s * 0.696;
        board(b, v(4.254, 0.118, z), v(4.254, 2.541, z), 0.104, 0.126, red);
        board(b, v(-2.424, 3.138, s * 2.38), v(4.784, 3.138, s * 2.38), 0.111, 0.101, fir);
        block(b, 1.18, 3.214, s * 2.414, 7.224, 0.056, 0.071, fold);
        for ([_]f32{ -1.76, -0.45, 0.86, 2.17, 3.48, 4.29 }) |x| {
            board(b, v(x, 3.064, s * 1.91), v(x, 3.064, s * 2.386), 0.132, 0.144, oak);
        }
    }
    board(b, v(4.272, 2.535, -1.052), v(4.272, 2.535, 0.572), 0.155, 0.138, red);
    for ([_]f32{ -1.728, 1.188 }) |z| {
        board(b, v(-1.767, 2.118, z), v(-1.062, 2.792, z), 0.14, 0.148, fir);
        block(b, -1.76, 0.509, z, 0.288, 0.166, 0.29, fold);
    }
    if (!high) return;
    for ([_]f32{ -1.728, 1.188 }) |z| {
        const dir: f32 = if (z < 0) 1 else -1;
        board(b, v(-1.76, 2.271, z), v(-1.76, 2.806, z + dir * 0.591), 0.134, 0.132, fir);
        block(b, -1.76, 2.117, z, 0.284, 0.083, 0.284, iron);
        block(b, -1.914, 2.117, z, 0.047, 0.059, 0.059, zinc);
    }
    for ([_]f32{ 1.243, 1.899, 2.555 }) |x| {
        board(b, v(x, 2.229, 1.473), v(x, 2.229, 2.401), 0.069, 0.075, fir);
        block(b, x, 1.236, 1.874, 0.031, 0.031, 0.022, steel);
    }
    for (sides) |s| {
        const x = 1.9 + 1.292 * s;
        block(b, x, 0.811, 1.392, 0.039, 0.039, 0.029, zinc);
        block(b, x, 1.926, 1.399, 0.073, 0.086, 0.052, steel);
        for ([_]f32{ -1.105, 0.205, 1.515, 2.825, 3.885 }) |x0| {
            board(b, v(x0, 3.096, s * 1.901), v(x0, 3.096, s * 2.293), 0.085, 0.073, fir);
        }
    }
    for ([_]f32{ 1.965, 2.064, 2.163 }) |y| block(b, 1.9, y + 0.029, 1.405, 2.418, 0.016, 0.017, zinc);
    for ([_]f32{ 0.674, 1.807, 2.258 }) |y| {
        block(b, 4.289, y, -0.826, 0.062, 0.063, 0.288, iron);
        block(b, 4.321, y, -0.94, 0.051, 0.142, 0.048, steel);
    }
    board(b, v(4.248, 2.702, -1.088), v(4.248, 2.702, 0.608), 0.345, 0.109, fir);
    block(b, 4.406, 2.751, -0.24, 0.06, 0.05, 1.729, fold);
}

fn startHut(b: *Bars, high: bool) void {
    // Keep the launch lane free. L-section nosing wraps the existing edge.
    board(b, v(-1.127, 0.136, 2.288), v(1.127, 0.136, 2.288), 0.084, 0.115, oak);
    block(b, 0, 0.217, 2.258, 2.276, 0.036, 0.136, steel);
    block(b, 0, 0.19, 2.321, 2.276, 0.058, 0.036, iron);
    for (sides) |s| {
        const x = s * 0.82;
        block(b, x, 0.324, 1.91, 0.196, 0.218, 0.195, fold);
        block(b, x, 0.253, 1.91, 0.289, 0.061, 0.302, steel);
        block(b, x, 0.864, 1.985, 0.156, 0.22, 0.053, iron);
        block(b, x, 0.86, 2.02, 0.088, 0.088, 0.053, zinc);
        block(b, x - s * 0.088, 0.861, 1.911, 0.068, 0.151, 0.136, steel);
        block(b, x, 1.158, 1.91, 0.157, 0.063, 0.162, fold);
        board(b, v(s * 0.928, 0.238, 0.56), v(s * 0.928, 2.787, 0.56), 0.146, 0.098, red);
        block(b, s * 0.928, 0.356, 0.559, 0.159, 0.239, 0.115, iron);
        board(b, v(s * 1.12, 2.839, 0.82), v(0, 3.557, 0.82), 0.109, 0.118, oak);
        board(b, v(s * 1.12, 2.828, -1.76), v(0, 3.564, -1.76), 0.09, 0.117, fir);
        board(b, v(s * 1.126, 2.804, -1.777), v(s * 1.126, 2.804, 0.763), 0.109, 0.131, fir);
        block(b, s * 1.188, 2.851, -0.512, 0.051, 0.076, 2.567, fold);
        for ([_]f32{ -1.427, -0.843, -0.259, 0.325 }) |z| {
            board(b, v(s * 0.913, 2.764, z), v(s * 1.175, 2.764, z), 0.114, 0.131, oak);
        }
    }
    board(b, v(-1.033, 2.786, 0.579), v(1.033, 2.786, 0.579), 0.134, 0.138, red);
    board(b, v(0.994, 1.277, -0.587), v(0.994, 1.277, 0.263), 0.254, 0.097, oak);
    board(b, v(0.984, 2.506, -0.574), v(0.984, 2.506, 0.254), 0.128, 0.106, fir);
    board(b, v(0.995, 1.323, -0.16), v(0.995, 2.49, -0.16), 0.083, 0.048, fir);
    board(b, v(0.995, 1.871, -0.499), v(0.995, 1.871, 0.179), 0.085, 0.058, fir);
    block(b, -1.03, 1.084, 2.203, 0.17, 0.177, 0.037, iron);
    block(b, -1.03, 1.125, 2.226, 0.113, 0.051, 0.024, steel);
    if (!high) return;
    for (sides) |s| {
        const x = 0.82 * s;
        for ([_]f32{ 0.792, 0.931 }) |y| block(b, x, y, 2.015, 0.036, 0.036, 0.021, steel);
        for (sides) |t| {
            block(b, x + 0.111 * t, 0.294, 2.014, 0.039, 0.04, 0.041, iron);
            block(b, x + 0.111 * t, 0.294, 1.806, 0.039, 0.04, 0.041, iron);
        }
        block(b, s * 0.929, 0.404, 0.626, 0.06, 0.06, 0.028, steel);
        block(b, s * 0.929, 2.791, 0.656, 0.058, 0.058, 0.032, iron);
        board(b, v(0.958, 1.067, -0.16 + s * 0.28), v(1.073, 1.242, -0.16 + s * 0.28), 0.071, 0.074, fir);
        board(b, v(0.982, 1.319, -0.16 + s * 0.325), v(0.982, 2.461, -0.16 + s * 0.325), 0.124, 0.071, oak);
        for ([_]f32{ -1.39, -0.814, -0.238, 0.338 }) |z| {
            board(b, v(s * 0.935, 0.233, z), v(s * 0.935, 1.026, z), 0.095, 0.079, fir);
        }
    }
    for ([_]f32{ 2.118, 2.211, 2.304, 2.397 }) |y| {
        bar(b, v(1.04, y, -0.456), v(1.04, y, 0.136), 0.048, 0.079, steel);
    }
    for ([_]f32{ -0.992, -0.68, -0.34, 0, 0.34, 0.68, 0.992 }) |x| {
        block(b, x, 0.19, 2.344, 0.032, 0.032, 0.021, zinc);
    }
    block(b, -0.902, 0.86, 1.909, 0.071, 0.154, 0.149, iron);
    bar(b, v(-0.925, 0.86, 1.911), v(-1.027, 1.051, 2.039), 0.043, 0.041, steel);
    block(b, -1.03, 1.034, 2.228, 0.054, 0.036, 0.021, .{ 190, 61, 43, finish.alpha(.painted_metal) });
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1) return;
    const kind: enum { aframe, ranger, starthut } = if (std.mem.eql(u8, file, "alpine/aframe.glb")) .aframe else if (std.mem.eql(u8, file, "alpine/ranger.glb")) .ranger else if (std.mem.eql(u8, file, "alpine/starthut.glb")) .starthut else return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (part.triangleCount <= 0) return;
    const base: usize = @intCast(part.triangleCount);
    const high = detail >= 2;
    const count: usize = switch (kind) {
        .aframe => if (high) 72 else 32,
        .ranger => if (high) 90 else 53,
        .starthut => if (high) 84 else 42,
    };
    var bars = Bars.begin(part, @min(count, (cap -| base) / 12)) orelse return;
    defer bars.finish();
    switch (kind) {
        .aframe => aframe(&bars, high),
        .ranger => ranger(&bars, high),
        .starthut => startHut(&bars, high),
    }
}
