//! Mechanical joints, architectural returns and rough carpentry for the
//! Frontier kit. Added once, after the existing near fittings. Each member
//! consumes exactly 12 triangles from the remaining tier allowance.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Bars = @import("meshext.zig").Bars;
const finish = @import("finish.zig");
const Color = [4]u8;
const iron: Color = .{ 76, 71, 64, finish.alpha(.metal) };
const zinc: Color = .{ 156, 152, 141, finish.alpha(.metal) };
const dark: Color = .{ 88, 67, 49, finish.alpha(.wood) };
const oak: Color = .{ 214, 195, 176, finish.alpha(.wood) };
const cream: Color = .{ 197, 171, 139, finish.alpha(.wood) };
const yellow: Color = .{ 205, 146, 62, finish.alpha(.wood) };
const red: Color = .{ 127, 55, 41, finish.alpha(.wood) };
const sides = [_]f32{ -1, 1 };
const neutral = [2]f32{ 0.861, 0.913 };

fn box(b: *Bars, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32, c: Color) void {
    b.bar(v(x, y - h * 0.5, z), v(x, y + h * 0.5, z), w, d, c, neutral);
}
fn timber(b: *Bars, a: math.Vec3, end: math.Vec3, w: f32, d: f32) void {
    b.beam(a, end, w, d, oak, .{ 0.017, 0.011 }, .{ 0.228, 0.033 });
}
fn f(i: usize) f32 {
    return @floatFromInt(i);
}
const Kind = enum { bench, barrel, deadtree, headframe, house_0, house_1, house_10, house_11, house_3, house_4, house_6, house_7, house_8, lantern, orebin, pole, walk, watertower, windmill };
pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1 or !std.mem.endsWith(u8, file, ".glb")) return;
    const kind = std.meta.stringToEnum(Kind, file["frontier/".len .. file.len - 4]) orelse return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    const left = cap -| @as(usize, @intCast(part.triangleCount));
    var b = Bars.begin(part, @min(left / 12, if (detail == 1) @as(usize, 24) else 64)) orelse return;
    defer b.finish();
    const high = detail >= 2;
    switch (kind) {
        .barrel => {
            // Oak bung set into the recessed head.
            box(&b, 0.09, 0.745, -0.09, 0.054, 0.013, 0.049, dark);
            if (high) box(&b, 0.09, 0.753, -0.09, 0.039, 0.008, 0.036, cream);
        },
        .bench => {
            box(&b, 0.63, 1.35, 0.154, 0.061, 0.061, 0.174, zinc);
            box(&b, 0.63, 1.35, 0.229, 0.092, 0.088, 0.044, iron);
            b.bar(v(0.571, 1.21, 0.232), v(0.689, 1.49, 0.232), 0.023, 0.023, zinc, neutral);
            for (sides) |s| {
                box(&b, 0.63, 1.468, s * 0.115, 0.37, 0.044, 0.05, iron);
                timber(&b, v(s * 1.02, 0.43, 0), v(s * 0.79, 0.19, 0.12), 0.086, 0.089);
                if (high) box(&b, s * 1.02, 0.405, 0.079, 0.043, 0.043, 0.023, iron);
            }
        },
        .deadtree => {
            // The trunk forks are extracted from the mesh below the first branch fan.
            var i: usize = 0;
            var d: f32 = 100;
            var root: math.Vec3 = .{};
            while (i < @as(usize, @intCast(part.vertexCount))) : (i += 1) {
                const p = v(part.vertices[3 * i], part.vertices[3 * i + 1], part.vertices[3 * i + 2]);
                const score = p.distance(v(0.49, 2.8, 0.27));
                if (score < d) {
                    root = p;
                    d = score;
                }
            }
            const a = root.add(v(0.21, 0.19, 0.11));
            timber(&b, root.sub(v(0.055, 0.05, 0.03)), a, 0.146, 0.121);
            timber(&b, a, a.add(v(0.14, 0.21, 0.018)), 0.087, 0.092);
            if (high) timber(&b, a, a.add(v(0.13, 0.026, 0.05)), 0.063, 0.051);
        },
        .headframe => {
            box(&b, 0, 9.70, 0, 0.87, 0.12, 0.12, zinc);
            box(&b, 0, 5.62, 0.794, 0.046, 8.15, 0.046, iron);
            for (sides) |s| {
                box(&b, 0.31 * s, 9.68, 0, 0.12, 0.23, 0.32, iron);
                if (high) for (sides) |r| {
                    box(&b, 1.94 * s, 0.068, 1.94 * r, 0.463, 0.136, 0.463, cream);
                };
            }
        },
        .house_0, .house_7 => {
            const bank = kind == .house_0;
            const z: f32 = if (bank) 5.397 else 3.087;
            const height: f32 = if (bank) 1.45 else 1.35;
            const y: f32 = if (bank) 3.95 else 3.90;
            for (sides) |s| for (sides) |r| {
                const x = s * (if (bank) @as(f32, 1.325) else 1.60) + r * (if (bank) @as(f32, 0.443) else 0.85);
                const w: f32 = if (bank) 0.49 else 0.46;
                for (sides) |j| {
                    box(&b, x + j * (w / 2 - 0.022), y + height / 2, z + 0.011, 0.046, height, 0.053, if (bank) red else yellow);
                    box(&b, x - r * (w / 2 - 0.047), y + height / 2 + j * height * 0.36, z + 0.043, 0.135, 0.041, 0.021, iron);
                }
                if (high) for (0..11) |k| {
                    box(&b, x, y + (f(k) + 0.5) * height / 11, z + 0.021, w - 0.084, 0.028, 0.038, if (bank) red else yellow);
                };
            };
        },
        .house_1 => {
            // Sewn edging follows the same sag as the striped canvas.
            const n: usize = if (high) 34 else 17;
            for (0..n) |i| {
                const x = 8.54 * f(i) / f(n) - 4.27;
                const end = 8.54 * f(i + 1) / f(n) - 4.27;
                const a = @cos(x * std.math.pi / 2.82);
                const c = @cos(end * std.math.pi / 2.82);
                b.bar(v(x, 2.827 - 0.115 * a * a, 5.543), v(end, 2.827 - 0.115 * c * c, 5.543), 0.022, 0.019, cream, neutral);
            }
        },
        .house_10 => {
            box(&b, 0, 9.78, -0.10, 0.268, 0.164, 10.86, iron);
            box(&b, 0, 3.323, 5.022, 3.53, 0.071, 0.132, iron);
            for (sides) |s| {
                box(&b, s * 2.856, 7.921, -0.1, 0.164, 0.126, 10.89, dark);
                if (high) for ([_]f32{ 0.31, 1.20 }) |x| {
                    box(&b, s * x, 3.209, 4.875, 0.079, 0.282, 0.052, iron);
                };
            }
        },
        .house_11 => {
            for (sides) |s| box(&b, -0.85 + s * 0.565, 1.25, 2.048, 0.092, 2.25, 0.091, red);
            timber(&b, v(-1.48, 0.142, 2.03), v(-0.22, 0.142, 2.03), 0.091, 0.23);
            if (high) box(&b, -0.85, 2.372, 2.053, 1.27, 0.113, 0.103, red);
        },
        .house_3 => {
            timber(&b, v(-4.21, 3.283, 5.415), v(4.21, 3.283, 5.415), 0.146, 0.184);
            for ([_]f32{ -4, -1.34, 1.34, 4 }) |x| {
                box(&b, x, 3.861, 5.321, 0.104, 0.983, 0.104, cream);
                if (high) box(&b, x, 3.462, 5.321, 0.151, 0.18, 0.149, dark);
            }
        },
        .house_4 => {
            for (sides) |s| {
                box(&b, 0, 4.524, s * 4.45 - 0.4, 7.51, 0.073, 0.334, cream);
                box(&b, s * 3.62, 4.524, -0.4, 0.337, 0.073, 8.66, cream);
                if (high) box(&b, s * 2.15, 1.216, 4.14, 1.39, 0.094, 0.259, cream);
            }
        },
        .house_6 => {
            box(&b, 0, 3.385, 4.012, 7.49, 0.088, 0.185, zinc);
            if (high) for (sides) |s| b.bar(v(s * 3.696, 3.36, 3.982), v(s * 3.696, 2.844, 5.475), 0.061, 0.085, zinc, neutral);
        },
        .house_8 => {
            box(&b, 1.90, 7.705, -0.1, 0.584, 0.022, 0.584, iron);
            for (sides) |s| {
                box(&b, 1.9 + s * 0.346, 7.748, -0.1, 0.118, 0.123, 0.803, cream);
                box(&b, 1.9, 7.748, -0.1 + s * 0.346, 0.585, 0.123, 0.118, cream);
                b.bar(v(1.36, 4.69, -0.1 + s * 0.406), v(2.44, 4.135, -0.1 + s * 0.406), 0.146, 0.081, zinc, neutral);
                box(&b, 1.9 + s * 0.402, 4.412 - s * 0.209, -0.1, 0.16, 0.129, 0.883, zinc);
            }
            const n: usize = if (high) 10 else 5;
            for (0..n + 1) |i| {
                const x = (f(i) / f(n) - 0.5) * 7.05;
                timber(&b, v(x, 3.364, 1.35), v(x, 2.742, 3.403), 0.089, 0.127);
            }
        },
        .lantern => {
            box(&b, 0, 0.46, 0, 0.223, 0.096, 0.227, iron);
            if (high) for (sides) |s| {
                box(&b, 0, 0.467, s * 0.116, 0.047, 0.047, 0.022, zinc);
            };
        },
        .orebin => {
            for (sides) |s| {
                timber(&b, v(s * 0.363, 2.272, 0.941), v(s * 0.363, 1.525, 1.614), 0.08, 0.089);
                if (high) box(&b, s * 0.38, 2.217, 1.061, 0.126, 0.116, 0.12, iron);
            }
        },
        .pole => {
            box(&b, 0.675, 0.063, -0.216, 0.198, 0.17, 0.21, iron);
            if (high) box(&b, 0.675, 0.14, -0.217, 0.158, 0.055, 0.154, zinc);
        },
        .walk => {
            for (sides) |s| timber(&b, v(s * 0.814, 0.146, -0.409), v(s * 0.814, 0.146, 0.409), 0.132, 0.12);
            if (high) for (sides) |s| timber(&b, v(s * 0.259, 0.146, -0.409), v(s * 0.259, 0.146, 0.409), 0.132, 0.12);
        },
        .watertower => {
            for (0..14) |i| {
                const a = std.math.tau * f(i) / 14;
                const e = std.math.tau * f(i + 1) / 14;
                timber(&b, v(1.168 * @sin(a), 6.515, 1.168 * @cos(a)), v(1.168 * @sin(e), 6.515, 1.168 * @cos(e)), 0.134, 0.151);
            }
            if (high) for (sides) |s| for (sides) |r| {
                box(&b, s * 0.974, 6.247, r * 0.974, 0.286, 0.165, 0.276, iron);
            };
        },
        .windmill => {
            box(&b, 0, 6.78, 0.80, 0.15, 0.156, 0.467, iron);
            box(&b, 0, 6.78, 1.022, 0.183, 0.179, 0.049, zinc);
            b.bar(v(0, 6.605, -0.37), v(0, 6.765, -1.418), 0.091, 0.085, zinc, neutral);
            if (high) b.bar(v(0, 6.929, -0.363), v(0, 6.765, -1.418), 0.063, 0.063, iron, neutral);
        },
    }
}
