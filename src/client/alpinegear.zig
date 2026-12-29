// Alpine close-view equipment. Preserve the continuous lower-detail silhouettes,
// map transforms, interaction geometry and existing metal / timber atlas.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const v = math.vec;
const ext = @import("meshext.zig");
const Bars = ext.Bars;
const alpha = @import("finish.zig").alpha;
const Color = [4]u8;
const steel: Color = .{ 155, 160, 159, alpha(.metal) };
const zinc: Color = .{ 201, 199, 186, alpha(.metal) };
const iron: Color = .{ 60, 65, 65, alpha(.metal) };
const dark: Color = .{ 40, 44, 43, alpha(.matte) };
const web: Color = .{ 115, 104, 83, alpha(.matte) };
const fir: Color = .{ 185, 165, 134, alpha(.wood) };
const snow: Color = .{ 225, 230, 233, alpha(.matte) };
const bank: Color = .{ 201, 210, 217, alpha(.matte) };
const sides = [_]f32{ -1, 1 };

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

fn vertex(m: rl.Mesh, j: usize, p: Vec3, n: Vec3, c: Color, u: f32, w: f32) void {
    m.vertices[j * 3 ..][0..3].* = .{ p.x, p.y, p.z };
    m.normals[j * 3 ..][0..3].* = .{ n.x, n.y, n.z };
    m.colors[j * 4 ..][0..4].* = c;
    if (m.texcoords != null) m.texcoords[j * 2 ..][0..2].* = .{ u, w };
    if (m.texcoords2 != null) m.texcoords2[j * 2 ..][0..2].* = .{ 0, 0 };
    if (m.tangents != null) {
        const t = n.cross(if (@abs(n.y) > 0.97) v(0, 0, 1) else v(0, 1, 0)).normalize();
        m.tangents[j * 4 ..][0..4].* = .{ t.x, t.y, t.z, 1 };
    }
}

fn face(m: rl.Mesh, i: usize, a: usize, b: usize, c: usize) void {
    m.indices[i * 3 ..][0..3].* = .{ @intCast(a), @intCast(b), @intCast(c) };
}

fn beam(b: *Bars, a: Vec3, z: Vec3, width: f32, depth: f32, color: Color) void {
    if (color[3] == alpha(.wood)) {
        const u = 0.074 + 0.68 * std.math.clamp(a.distance(z) * 0.45, 0.17, 1);
        b.beam(a, z, width, depth, color, .{ 0.074, 0.755 }, .{ u, 0.776 });
    } else b.bar(a, z, width, depth, color, .{ 0.4, 0.44 });
}
fn box(b: *Bars, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32, c: Color) void {
    beam(b, v(x, y - h * 0.5, z), v(x, y + h * 0.5, z), w, d, c);
}

// Exposed side of a sleeve or curved lip between two existing sections.
// One six-sided ring pair consumes exactly one 12-triangle allowance.
fn sleeve(b: *Bars, a: Vec3, end: Vec3, r0: f32, r1: f32, count: usize, c: Color) void {
    const slots = (count + 5) / 6;
    if (b.left < slots) return;
    const y = end.sub(a).normalize();
    const x = (if (@abs(y.y) > 0.97) v(0, 0, -1) else v(0, 1, 0)).cross(y).normalize();
    const z = x.cross(y);
    const start = b.v;
    for (0..count) |i| {
        const angle = 2 * std.math.pi * f(i) / f(count);
        const radial = x.scale(@cos(angle)).add(z.scale(@sin(angle)));
        const n = radial.add(y.scale((r0 - r1) / a.distance(end))).normalize();
        const j = b.v;
        const k = start + ((i + 1) % count) * 2;
        vertex(b.next, j, a.add(radial.scale(r0)), n, c, 0.4, 0.44);
        vertex(b.next, j + 1, end.add(radial.scale(r1)), n, c, 0.4, 0.44);
        face(b.next, b.t, j, j + 1, k + 1);
        face(b.next, b.t + 1, j, k + 1, k);
        b.t += 2;
        b.v += 2;
    }
    b.left -= slots;
}

// An inner rim faces the opening. Reverse both winding and normals so
// the front lip remains visible with back-face culling.
fn lining(b: *Bars, a: Vec3, end: Vec3, r0: f32, r1: f32, count: usize, c: Color) void {
    const first_vertex = b.v;
    const first_face = b.t;
    sleeve(b, a, end, r0, r1, count, c);
    for (first_vertex..b.v) |j| {
        const n = b.next.normals[j * 3 ..][0..3];
        for (n) |*axis| axis.* = -axis.*;
        if (b.next.tangents != null) b.next.tangents[j * 4 + 3] = -1;
    }
    for (first_face..b.t) |i| {
        const tri = b.next.indices[i * 3 ..][0..3];
        std.mem.swap(u16, &tri[1], &tri[2]);
    }
}

// One windward ridge, broken rim buried in the receiving surface. Share
// normals across the crest so snow doesn't read as a stack of white boxes.
fn patch(b: *Bars, p: Vec3, rx: f32, rz: f32, height: f32, phase: f32, c: Color) void {
    if (b.left == 0) return;
    const start = b.v;
    vertex(b.next, start, p.add(v(rx * 0.19 * @sin(phase), height, rz * 0.17 * @cos(phase))), v(0, 1, 0), c, 0.4, 0.44);
    b.v += 1;
    for (0..10) |i| {
        const angle = f(i) * (2 * std.math.pi / 10.0);
        const skew = 0.93 + 0.10 * @sin(phase + 3 * angle) + 0.05 * @cos(phase + 4 * angle);
        const x = @cos(angle) * skew;
        const z = -@sin(angle) * skew;
        const n = v(x * height / rx, 0.74, z * height / rz).normalize();
        vertex(b.next, b.v, p.add(v(x * rx, -0.003, z * rz)), n, c, 0.4 + x * 0.077, 0.44 + z * 0.05);
        face(b.next, b.t, start, b.v, start + (i + 1) % 10 + 1);
        b.v += 1;
        b.t += 1;
    }
    b.left -= 1;
}

// Replace just the two square-section runs. Keep the clamp faces, their
// spacing and the fitted span's exact centreline, gauge, sag and end heights.
fn cable(part: *rl.Mesh, high: bool, cap: usize) void {
    if (part.triangleCount != 208 or part.vertexCount != 416 or part.indices == null or part.normals == null or part.colors == null) return;
    const n: usize = if (high) 8 else 6;
    const extra = 40 * (n - 4);
    if (208 + extra > cap) return;
    // In the current static kit each span is 160 cable vertices followed
    // by 48 clamp vertices. Reuse the original run, leaving clamp UVs intact.
    for (0..2) |line| {
        const first = line * 104 + 80;
        for (part.indices[first * 3 .. (first + 24) * 3]) |id| {
            if (id < line * 208 + 160 or id >= (line + 1) * 208) return;
        }
    }
    var out = ext.begin(part, 0, extra) orelse return;
    var t: usize = 208;
    for (sides, 0..) |sign, line| {
        const base = line * 208;
        for (0..11) |i| {
            const z = 6.01196 - f(i) * 1.202392;
            const mid = v(sign * 1.79869, -0.4 + z * z * (0.4 / (6.01196 * 6.01196)), z);
            const up = v(0, 1, -0.8 * z / (6.01196 * 6.01196)).normalize();
            for (0..n) |j| {
                const a = f(j) * (2 * std.math.pi) / f(n);
                const dir = up.scale(@sin(a)).add(v(@cos(a), 0, 0));
                const p = mid.add(up.scale(0.028 * @sin(a))).add(v(0.03139 * @cos(a), 0, 0));
                const k = base + i * n + j;
                vertex(out, k, p, dir, .{ 111, 116, 120, alpha(.metal) }, 0.4, 0.44);
                if (i == 10) continue;
                const next = base + i * n + (j + 1) % n;
                const at = if (j < 4) line * 104 + i * 8 + j * 2 else t;
                face(out, at, k, k + n, next + n);
                face(out, at + 1, k, next + n, next);
                if (j >= 4) t += 2;
            }
        }
    }
    ext.finish(part, &out);
}

fn sled(b: *Bars, rescue: bool, high: bool) void {
    // Form the stainless wear shoe around the existing runner. In local
    // coordinates +Z points towards the tow loop on both sleds.
    const rescue_path = [_][2]f32{ .{ -0.862, 0.005 }, .{ 0.558, 0.005 }, .{ 0.696, 0.043 }, .{ 0.781, 0.121 }, .{ 0.77, 0.153 }, .{ 0.689, 0.197 } };
    const sport_path = [_][2]f32{ .{ -0.462, 0.005 }, .{ 0.315, 0.005 }, .{ 0.427, 0.078 }, .{ 0.494, 0.173 }, .{ 0.488, 0.196 }, .{ 0.375, 0.271 } };
    const path = if (rescue) rescue_path else sport_path;
    for (sides) |s| {
        const x: f32 = s * (if (rescue) @as(f32, 0.3) else 0.2);
        for (path[0..5], path[1..]) |a, z| {
            const p = v(x, a[1], a[0]);
            const q = v(x, z[1], z[0]);
            const lip = q.sub(p).normalize().scale(0.004);
            beam(b, p.sub(lip), q.add(lip), 0.041, 0.014, steel);
        }
        if (rescue) {
            // The old stanchion stops 9 mm short of the metal runner.
            for ([_]f32{ -0.5, 0.4 }) |z| box(b, s * 0.271, 0.036, z, 0.107, 0.029, 0.079, iron);
        } else {
            beam(b, v(x, 0.266, 0.364), v(x, 0.201, 0.278), 0.046, 0.029, fir);
            for ([_]f32{ -0.31, 0.25 }) |z| box(b, x, 0.05, z, 0.048, 0.037, 0.076, iron);
        }
    }
    if (rescue) {
        for ([_]f32{ -0.34, 0.22 }) |z| box(b, 0.156, 0.377, z, 0.029, 0.017, 0.101, zinc);
    } else {
        patch(b, v(-0.193, 0.208, 0.083), 0.021, 0.125, 0.013, 1.13, snow);
        patch(b, v(0.165, 0.199, -0.125), 0.022, 0.098, 0.009, 3.45, snow);
    }
    if (!high) return;
    for (sides) |s| {
        if (rescue) {
            for ([_]f32{ -0.34, 0.22 }) |z| {
                beam(b, v(0.406 * s, 0.312, z), v(0.402 * s, 0.253, z), 0.022, 0.078, web);
                box(b, 0.412 * s, 0.258, z, 0.023, 0.027, 0.099, steel);
                box(b, 0.136, 0.376, z + s * 0.05, 0.092, 0.017, 0.018, zinc);
            }
            beam(b, v(0.3 * s, 0.181, 0.70), v(0.235 * s, 0.255, 0.659), 0.027, 0.026, iron);
        } else {
            for ([_]f32{ -0.31, 0.25 }) |z| {
                beam(b, v(0.202 * s, 0.061, z), v(0.202 * s, 0.18, z * 0.49), 0.027, 0.025, fir);
                box(b, 0.201 * s, 0.172, z, 0.047, 0.035, 0.081, steel);
                box(b, 0.221 * s, 0.175, z, 0.018, 0.018, 0.021, iron);
            }
            box(b, 0.203 * s, 0.216, 0.449, 0.042, 0.041, 0.041, iron);
        }
    }
}

fn boards(b: *Bars, high: bool) void {
    for ([_]f32{ -0.5, 0.02, 0.52 }) |x| {
        for (sides) |s| {
            box(b, x + 0.135 * s, 0.229, 0.23, 0.032, 0.109, 0.167, iron);
            beam(b, v(x + s * 0.1, 0.185, 0.135), v(x + s * 0.1, 0.11, -0.155), 0.04, 0.04, steel);
        }
        for ([_]f32{ 0.684, 1.254 }, [_]f32{ 0.25, 0.14 }) |y, z| {
            for (sides) |s| {
                beam(b, v(x + s * 0.097, y - 0.036, z - 0.044), v(x + s * 0.101, y + 0.052, z + 0.075), 0.032, 0.038, iron);
                beam(b, v(x + s * 0.101, y + 0.052, z + 0.075), v(x + s * 0.045, y + 0.06, z + 0.113), 0.034, 0.046, dark);
            }
            box(b, x, y + 0.058, z + 0.114, 0.104, 0.045, 0.034, web);
            if (high) {
                box(b, x - 0.023, y + 0.058, z + 0.136, 0.047, 0.032, 0.017, zinc);
                beam(b, v(x, y - 0.052, z - 0.039), v(x, y - 0.146, z + 0.009), 0.119, 0.027, iron);
                for (sides) |s| {
                    box(b, x + s * 0.118, y, z, 0.023, 0.041, 0.042, steel);
                    beam(b, v(x + s * 0.092, y - 0.055, z - 0.021), v(x + s * 0.052, y - 0.14, z + 0.003), 0.023, 0.032, dark);
                }
            }
        }
    }
}

fn skis(b: *Bars, high: bool) void {
    for ([_]f32{ -0.48, 0.02, 0.50 }, [_]f32{ -0.0524, 0.0875, 0.0349 }) |x, lean| {
        for (sides) |s| {
            const foot = x + 0.052 * s;
            const toe = foot + 0.714 * lean;
            const heel = foot + 0.515 * lean;
            box(b, toe, 0.736, 0.064, 0.075, 0.038, 0.031, web);
            box(b, toe + s * 0.022, 0.736, 0.082, 0.03, 0.029, 0.015, zinc);
            beam(b, v(heel, 0.51, 0.041), v(heel, 0.538, 0.076), 0.058, 0.024, iron);
            for (sides) |q| beam(b, v(heel + q * 0.03, 0.555, 0.021), v(toe + q * 0.031, 0.672, 0.022), 0.012, 0.015, steel);
            if (high) {
                for (sides) |q| {
                    beam(b, v(toe + q * 0.031, 0.739, 0.072), v(toe + q * 0.036, 0.735, 0.013), 0.014, 0.033, web);
                    box(b, heel + q * 0.029, 0.536, 0.057, 0.014, 0.042, 0.043, iron);
                }
                const tip = x + s * 0.21 + lean * 0.9;
                beam(b, v(tip, 1.109, 0.041), v(tip + s * 0.047, 1.058, 0.05), 0.014, 0.014, web);
                beam(b, v(tip + s * 0.047, 1.058, 0.05), v(tip - 0.009 * s, 0.982, 0.04), 0.014, 0.014, web);
            }
        }
    }
}

fn chair(b: *Bars, high: bool) void {
    // The hanger was offset laterally to meet Alpine's actual sheave gauge.
    for (sides) |s| {
        const jaw = 0.466 + s * 0.159;
        box(b, jaw, 3.798, 0.012, 0.108, 0.128, 0.493, iron);
        box(b, jaw, 3.857, 0.011, 0.115, 0.04, 0.407, steel);
        beam(b, v(jaw, 3.757, 0.095), v(0.464 + s * 0.055, 3.556, 0.094), 0.063, 0.067, iron);
        const x = 0.95 * s;
        // Join each restraint pivot to the back frame and retain the gap
        // between the armrest and the slatted seat.
        beam(b, v(x, 1.174, -0.326), v(x, 1.18, -0.106), 0.068, 0.067, iron);
        box(b, x, 1.18, -0.157, 0.119, 0.124, 0.133, steel);
        box(b, x * 1.066, 1.18, -0.157, 0.039, 0.072, 0.075, iron);
        beam(b, v(x, 1.183, -0.091), v(x, 1.199, 0.352), 0.081, 0.073, dark);
        box(b, s * 0.812, 0.319, 0.539, 0.109, 0.076, 0.089, iron);
        if (high) {
            for ([_]f32{ -0.15, 0.167 }) |z| box(b, jaw + s * 0.06, 3.804, z, 0.03, 0.061, 0.061, zinc);
            box(b, 0.167 * s, 1.778, -0.376, 0.076, 0.165, 0.157, iron);
            box(b, 0.153 * s, 1.783, -0.285, 0.046, 0.051, 0.036, zinc);
            beam(b, v(0.61 * s, 0.796, -0.319), v(0.61 * s, 1.49, -0.355), 0.059, 0.058, iron);
        }
    }
    sleeve(b, v(0.393, 3.333, 0.025), v(0.459, 3.621, 0.079), 0.075, 0.102, 12, iron);
    sleeve(b, v(0, 1.874, -0.395), v(0, 2.007, -0.491), 0.107, 0.073, 12, steel);
    if (high) {
        for ([_]f32{ -0.55, 0, 0.55 }) |x| {
            box(b, x, 0.32, 0.536, 0.07, 0.079, 0.081, steel);
            beam(b, v(x - 0.086, 0.05, 0.553), v(x, 0.126, 0.55), 0.023, 0.019, iron);
            beam(b, v(x + 0.086, 0.05, 0.553), v(x, 0.126, 0.55), 0.023, 0.019, iron);
        }
    }
}

fn drum(b: *Bars, high: bool) void {
    for (sides) |s| {
        // Rolled steel bead on the dished head and two oak saddle cheeks.
        const n: usize = if (high) 18 else 12;
        sleeve(b, v(0.468 * s, 0.6, 0), v(0.489 * s, 0.6, 0), 0.338, 0.324, n, steel);
        lining(b, v(0.466 * s, 0.6, 0), v(0.489 * s, 0.6, 0), 0.299, 0.324, n, iron);
        for (sides) |t| {
            beam(b, v(s * 0.379, 0.258, 0.188 * t), v(s * 0.379, 0.424, 0.327 * t), 0.134, 0.103, fir);
            box(b, s * 0.38, 0.187, 0.417 * t, 0.16, 0.067, 0.155, iron);
            if (high) {
                box(b, s * 0.461, 0.188, 0.417 * t, 0.027, 0.041, 0.041, zinc);
                beam(b, v(s * 0.384, 0.373, 0.315 * t), v(s * 0.384, 0.546, 0.338 * t), 0.048, 0.036, iron);
            }
        }
        if (high) {
            for ([_]f32{ -0.087, 0.087 }) |z| {
                sleeve(b, v(0.535, 0.6 + s * 0.07, z), v(0.559, 0.6 + s * 0.07, z), 0.024, 0.017, 6, iron);
            }
            box(b, s * 0.17, 0.586, 0.349, 0.068, 0.108, 0.035, iron);
            box(b, s * 0.17, 0.59, 0.371, 0.041, 0.037, 0.024, zinc);
        }
    }
    patch(b, v(-0.017, 0.911, -0.047), 0.174, 0.113, 0.045, 2.3, snow);
    patch(b, v(0.115, 0.91, -0.03), 0.076, 0.09, 0.037, 0.4, bank);
    sleeve(b, v(0.05, 0.927, 0), v(0.05, 0.97, 0), 0.092, 0.062, 12, iron);
    if (high) {
        // Form a proper catch pan rather than a featureless slab.
        for (sides) |s| {
            box(b, s * 0.209, 0.085, 0.35, 0.021, 0.06, 0.289, steel);
            box(b, 0, 0.085, 0.35 + 0.139 * s, 0.408, 0.06, 0.022, steel);
        }
    }
}

fn fence(b: *Bars, high: bool) void {
    for ([_]f32{ 0.62, 1.14 }, [_]f32{ -0.054, -0.179 }) |y, z| {
        for (sides) |s| {
            box(b, 0.929 * s, y, z - 0.051, 0.143, 0.154, 0.111, iron);
            box(b, 0.929 * s, y, z + 0.039, 0.057, 0.056, 0.031, steel);
        }
        patch(b, v(if (y > 1) 0.38 else -0.33, y + 0.095, z), 0.45, 0.06, 0.048, y * 7, snow);
        patch(b, v(if (y > 1) -0.44 else 0.448, y + 0.086, z), 0.26, 0.049, 0.049, y * 4, bank);
        if (high) {
            for (0..11) |i| box(b, (f(i) - 5) * 0.152, y, z + 0.029, 0.024, 0.024, 0.012, iron);
        }
    }
    patch(b, v(0.716, 0, 0.061), 0.285, 0.312, 0.307, 3, bank);
    patch(b, v(-0.382, 0, 0.062), 0.498, 0.428, 0.291, 1.3, bank);
    if (high) {
        patch(b, v(-0.759, 0, 0.092), 0.244, 0.258, 0.194, 2.1, snow);
        patch(b, v(0.333, 0, -0.127), 0.222, 0.217, 0.265, 5.1, bank);
        for (sides) |s| beam(b, v(0.931 * s, 0.26, -0.045), v(0.931 * s, 0.271, -0.591), 0.061, 0.047, fir);
    }
}

fn signs(b: *Bars, finger: bool, high: bool) void {
    if (finger) {
        for ([_]f32{ 2.185, 1.851, 1.554, 1.276 }, [_]f32{ 162, -18, -140, 42 }, 0..) |y, deg, i| {
            const a = deg * (std.math.pi / 180.0);
            const axis = v(@cos(a), 0, -@sin(a));
            const cross = v(-axis.z, 0, axis.x);
            const mid = v(0, y, 0);
            const toe = mid.sub(v(0, if (i == 3) 0.074 else 0.082, 0));
            beam(b, toe.add(axis.scale(0.063)), toe.add(axis.scale(if (i == 3) 0.705 else 0.728)), 0.059, 0.024, fir);
            box(b, 0, y, 0, 0.183, 0.062, 0.182, iron);
            for (sides) |s| {
                const p = mid.add(cross.scale(s * 0.036));
                beam(b, p.add(axis.scale(0.064)), p.add(axis.scale(0.208)), 0.022, 0.054, iron);
                if (high) {
                    const center = p.add(axis.scale(0.171));
                    beam(b, center, center.add(cross.scale(0.023 * s)), 0.03, 0.029, zinc);
                }
            }
            if (high) beam(b, toe.add(axis.scale(0.519)).add(v(0, 0.162, 0)), toe.add(axis.scale(0.68)).add(v(0, 0.146, 0)), 0.058, 0.023, snow);
        }
    } else {
        for ([_]f32{ 1.58, 1.94, 2.30 }, [_]f32{ 0.313, 0.427, 0.366 }, [_]f32{ 1, -1, 1 }) |y, half, s| {
            beam(b, v(-0.29, y, 0.062), v(0.29, y, 0.062), 0.048, 0.082, fir);
            box(b, 0, y, -0.09, 0.192, 0.069, 0.035, iron);
            beam(b, v(0.058 * s - half, y - 0.109, 0.109), v(0.058 * s + half, y - 0.109, 0.109), 0.063, 0.023, fir);
            if (high) {
                for (sides) |side| {
                    box(b, side * 0.113, y, 0.033, 0.046, 0.049, 0.022, steel);
                    box(b, side * 0.078, y, -0.009, 0.043, 0.071, 0.165, iron);
                }
                patch(b, v(-0.12 * s, y + 0.141, 0.11), 0.188, 0.05, 0.031, y * 7, snow);
            }
        }
    }
}

fn hearth(b: *Bars, high: bool) void {
    // Restrict melt to the rim. Leave all animated flame faces untouched.
    const m = b.next;
    if (b.part.triangleCount == 1115) {
        for (0..b.v) |j| {
            const q = m.vertices[j * 3 ..][0..3];
            const r2 = q[0] * q[0] + q[2] * q[2];
            if (q[1] < 0.1 or q[1] > 0.24 or r2 < 0.55) continue;
            const w = std.math.clamp((0.809 + 0.039 * @sin(q[0] * 16 + q[2] * 9) - r2) * 5.6, 0, 1);
            const c = m.colors[j * 4 ..][0..4];
            if (c[0] < 108) continue;
            for (0..3) |k| c[k] = @intFromFloat(f(c[k]) * (1 - 0.57 * w));
        }
    }
    for (0..12) |i| {
        const a = (f(i) + 0.35) * (std.math.pi / 6.0);
        const r = 0.65 + 0.041 * @sin(a * 5);
        const p = v(r * @cos(a), 0.032, -r * @sin(a));
        const ash: Color = if (i % 3 == 0) .{ 91, 84, 74, alpha(.stone) } else .{ 64, 61, 56, alpha(.stone) };
        patch(b, p, 0.126, 0.101, 0.061 + 0.019 * @sin(7 * a), a, ash);
        if (high) {
            const q = p.scale(0.72).add(v(0, 0.015, 0));
            patch(b, q, 0.082, 0.067, 0.08, a * 4, ash);
            if (i % 3 != 0) patch(b, p.scale(1.48).add(v(0, -0.05, 0)), 0.145, 0.17, 0.079, a * 3, bank);
        }
    }
}

fn flood(b: *Bars, high: bool) void {
    for (sides) |s| {
        const x = 0.47 * s;
        box(b, x, 5.234, 0.079, 0.863, 0.089, 0.119, iron);
        for (sides) |t| {
            const pole = x + 0.405 * t;
            box(b, pole, 5.404, 0.082, 0.051, 0.391, 0.088, steel);
            box(b, pole + t * 0.028, 5.565, 0.081, 0.064, 0.113, 0.11, iron);
            beam(b, v(x + 0.337 * t, 5.843, 0.576), v(x + 0.337 * t, 5.719, 0.353), 0.034, 0.039, iron);
        }
        const n: usize = if (high) 18 else 12;
        sleeve(b, v(x, 5.6, 0.412), v(x, 5.6, 0.47), 0.272, 0.234, n, iron);
        lining(b, v(x, 5.6, 0.433), v(x, 5.6, 0.47), 0.20, 0.234, n, zinc);
        if (high) {
            for ([_]f32{ 5.456, 5.561, 5.666, 5.771 }) |h| box(b, x, h, -0.158, 0.58, 0.042, 0.079, steel);
            beam(b, v(x, 5.294, -0.076), v(-0.21, 4.85, -0.074), 0.063, 0.053, steel);
        }
    }
}

fn fort(b: *Bars, high: bool) void {
    // Backfill the three block joints visible from the entrance. Leave
    // the inner footprint, crenellations and front opening unobstructed.
    for (sides) |s| {
        patch(b, v(1.086 * s, -0.021, 0.524), 0.354, 0.391, 0.391, 2.4 * s, bank);
        patch(b, v(1.084 * s, -0.016, -0.291), 0.396, 0.583, 0.433, 3.1 + s, bank);
        patch(b, v(0.592 * s, -0.018, -0.818), 0.462, 0.357, 0.423, 0.9 * s, bank);
        patch(b, v(0.943 * s, 0.307, 0.07), 0.176, 0.378, 0.161, 4 + s, snow);
        if (high) {
            patch(b, v(1.17 * s, 0.299, -0.279), 0.215, 0.314, 0.192, s, bank);
            patch(b, v(0.742 * s, 0.29, -0.697), 0.279, 0.219, 0.16, 4 * s, bank);
            patch(b, v(0.419 * s, 0.646, -0.876), 0.268, 0.182, 0.146, s + 3.1, bank);
            patch(b, v(1.091 * s, 0.658, -0.333), 0.195, 0.223, 0.108, s + 1.3, snow);
        }
    }
    patch(b, v(0, -0.021, -0.938), 0.523, 0.352, 0.442, 2.77, bank);
    if (high) patch(b, v(0.023, 0.313, -0.787), 0.479, 0.22, 0.126, 1.7, bank);
}

fn logs(b: *Bars, high: bool) void {
    // Round cut ends are fitted by campwood. Keep the exposed bark shoulders.
    for ([_]f32{ -0.319, 0, 0.319 }, 0..) |x, i| {
        patch(b, v(x, 0.955, 0.514 - 0.092 * f(i)), 0.122, 0.219, 0.099, f(i) * 2.1, snow);
        patch(b, v(x, 0.957, -0.391 - 0.066 * f(i)), 0.11, 0.221, 0.097, f(i) - 0.4, bank);
        if (high) patch(b, v(x + 0.046, 0.975, 0.067), 0.081, 0.316, 0.072, f(i) + 0.4, snow);
    }
    for (sides) |s| {
        patch(b, v(0.635 * s, 0.718, 0.419), 0.07, 0.184, 0.049, s, snow);
        if (high) {
            patch(b, v(0.819 * s, 0.425, -0.411), 0.066, 0.186, 0.05, s + 2, snow);
            patch(b, v(0.901 * s, 0.017, 0.049), 0.136, 0.264, 0.18, s + 3, bank);
        }
    }
}

fn mast(b: *Bars, high: bool) void {
    for (0..3) |i| {
        const ang = 0.5236 + f(i) * (2 * std.math.pi / 3.0);
        const radial = v(@cos(ang), 0, -@sin(ang));
        const base = radial.scale(0.99).add(v(0, 0.05, 0));
        const top = radial.scale(0.1819).add(v(0, 3.7, 0));
        const axis = top.sub(base);
        const mid = base.add(axis.scale(0.04));
        box(b, mid.x, 0.204, mid.z, 0.146, 0.061, 0.146, steel);
        sleeve(b, base.lerp(top, 0.046), base.lerp(top, 0.068), 0.046, 0.027, 6, iron);
        sleeve(b, base.lerp(top, 0.068), base.lerp(top, 0.115), 0.027, 0.019, 6, zinc);
        box(b, top.x, top.y, top.z, 0.109, 0.115, 0.111, steel);
        beam(b, top, v(0, 4.168, 0), 0.035, 0.038, iron);
        patch(b, v(base.x, 0, base.z), 0.188, 0.183, 0.108, ang, bank);
        if (high) {
            for (sides) |s| {
                box(b, mid.x + s * 0.049, 0.247, mid.z, 0.028, 0.029, 0.026, iron);
                beam(b, base.lerp(top, 0.055), mid.add(v(0.031 * s, 0, 0)), 0.021, 0.022, steel);
            }
            const leg = radial.scale(0.257);
            box(b, leg.x, 0.314, leg.z, 0.131, 0.106, 0.137, iron);
        }
    }
    for ([_]f32{ 4.228, 4.338, 4.448 }, [_]f32{ 0.271, 0.26, 0.249 }) |y, r| {
        sleeve(b, v(0, y, 0), v(0, y + 0.025, 0), r, r * 0.71, if (high) 18 else 12, steel);
        sleeve(b, v(0, y + 0.025, 0), v(0, y + 0.046, 0), r * 0.71, if (y > 4.4) 0.025 else 0.139, 12, iron);
    }
    sleeve(b, v(0, 4.68, 0), v(0, 4.849, 0), 0.032, 0.069, 12, iron);
    if (high) {
        for ([_]f32{ 1.621, 1.983 }) |y| beam(b, v(0, y, 0.228), v(0.483, y, 0.274), 0.035, 0.045, steel);
        box(b, -0.119, 1.169, 0.312, 0.316, 0.411, 0.051, iron);
        for ([_]f32{ 1.232, 1.278, 1.324 }) |y| box(b, -0.118, y, 0.344, 0.233, 0.02, 0.036, steel);
    }
}

fn picnic(b: *Bars, high: bool) void {
    for (sides) |s| {
        const x = s * 0.78;
        for (sides) |t| {
            const z = t * 0.419;
            box(b, x, 0.383, z, 0.119, 0.123, 0.147, iron);
            sleeve(b, v(x + 0.048 * s, 0.381, z), v(x + 0.078 * s, 0.381, z), 0.039, 0.021, 6, steel);
            patch(b, v(x, 0.496, t * 0.713), 0.196, 0.078, 0.035, t + x * 4, snow);
            patch(b, v(x + 0.059, 0.836, t * 0.313), 0.172, 0.066, 0.037, t * 2 + s, snow);
            if (high) {
                patch(b, v(x, -0.008, t * 0.566), 0.161, 0.192, 0.12 + 0.022 * s, t * 4 + x, bank);
                patch(b, v(x + t * 0.104, 0.497, t * 0.599), 0.225, 0.029, 0.016, t * 3 + s, snow);
                beam(b, v(x, 0.386, t * 0.387), v(x, 0.602, t * 0.337), 0.117, 0.029, iron);
            }
        }
        for ([_]f32{ -0.24, -0.08, 0.08, 0.24 }, 0..) |z, i| {
            const x0 = s * (0.485 + @sin(f(i) * 4 + s) * 0.141);
            patch(b, v(x0, 0.833, z), 0.264, 0.044, 0.033, z + x, snow);
        }
    }
    if (high) {
        for ([_]f32{ -0.32, -0.16, 0, 0.16, 0.32 }) |z| {
            for (sides) |s| box(b, s * 0.784, 0.839, z, 0.026, 0.011, 0.026, iron);
        }
    }
}

fn probe(b: *Bars, high: bool) void {
    // Ribbed blade and socket follow the shovel's existing 13-degree lean.
    for ([_]f32{ -0.076, 0, 0.076 }) |dx| {
        beam(b, v(0.249 + dx, 0.279 - dx * 0.23, 0.181), v(0.297 + dx, 0.491 - dx * 0.23, 0.221), 0.018, 0.02, steel);
    }
    sleeve(b, v(0.283, 0.463, 0.203), v(0.317, 0.62, 0.201), 0.049, 0.028, 12, iron);
    patch(b, v(0.273, 0.15, 0.244), 0.197, 0.113, 0.179, 3, snow);
    patch(b, v(0.399, 0.017, 0.272), 0.148, 0.174, 0.223, 2, bank);
    patch(b, v(0.505, -0.002, 0.371), 0.114, 0.127, 0.137, 0.1, snow);
    patch(b, v(0.409, -0.003, 0.463), 0.07, 0.078, 0.089, 4.1, bank);
    if (high) {
        patch(b, v(0.591, 0, 0.379), 0.046, 0.067, 0.046, 2.7, snow);
        patch(b, v(0.324, 0, 0.513), 0.073, 0.049, 0.069, 6.2, snow);
        beam(b, v(0.331, 1.116, 0.202), v(0.499, 1.079, 0.202), 0.06, 0.054, dark);
        for ([_]f32{ 0.641, 0.941, 1.241 }) |y| {
            sleeve(b, v(-0.06, y - 0.01, -0.02), v(-0.06, y + 0.023, -0.02), 0.028, 0.016, 6, steel);
        }
    }
}

fn trough(b: *Bars, high: bool) void {
    // Lining meets the lowered water plane at y=.497. Close the short
    // fall from the spout to that plane without touching water gameplay.
    for (sides) |s| {
        beam(b, v(s * 0.244, 0.545, -0.833), v(s * 0.244, 0.545, 0.818), 0.027, 0.13, fir);
        box(b, 0, 0.531, s * 0.821 - 0.01, 0.494, 0.106, 0.041, fir);
        patch(b, v(0.286 * s, 0.656, s * 0.368), 0.042, 0.328, 0.038, s + 3.1, snow);
        for ([_]f32{ -0.62, 0.60 }) |z| {
            beam(b, v(0.346 * s, 0.412, z), v(0.179 * s, 0.316, z), 0.074, 0.039, iron);
            box(b, 0.31 * s, 0.669, z, 0.112, 0.034, 0.079, steel);
            if (high) {
                box(b, 0.368 * s, 0.596, z, 0.029, 0.043, 0.044, steel);
                beam(b, v(0.304 * s, 0.662, z), v(0.247 * s, 0.593, z), 0.063, 0.023, iron);
            }
        }
    }
    sleeve(b, v(0, 0.601, 0.68), v(0, 0.497, 0.671), 0.041, 0.033, 8, .{ 160, 190, 192, alpha(.glass) });
    if (high) {
        sleeve(b, v(0, 0.741, 0.85), v(0, 0.741, 0.782), 0.064, 0.038, 12, steel);
        patch(b, v(0.282, 0.656, -0.358), 0.031, 0.118, 0.031, 1.23, bank);
    }
}

const Gear = enum { akja, boards, chair, drum, fence, finger, firepit, flood, fort, logs, mast, picnic, probe, rope, skis, toboggan, trough, wayfinder };

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount != 1 or !std.mem.startsWith(u8, file, "alpine/") or !std.mem.endsWith(u8, file, ".glb")) return;
    const gear = std.meta.stringToEnum(Gear, file[7 .. file.len - 4]) orelse return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (part.triangleCount <= 0) return;
    const high = detail >= 2;
    if (gear == .rope) return cable(part, high, cap);
    const current: usize = @intCast(part.triangleCount);
    const max_slots: usize = switch (gear) {
        .akja => 30,
        .boards => 75,
        .chair => 40,
        .drum => 44,
        .fence => 40,
        .finger => 29,
        .firepit => 32,
        .flood => 36,
        .fort => 18,
        .logs => 14,
        .mast => 58,
        .picnic => 48,
        .probe => 16,
        .skis => 66,
        .toboggan => 32,
        .trough => 28,
        .wayfinder => 24,
        .rope => unreachable,
    };
    var b = Bars.begin(part, @min(max_slots, (cap -| current) / 12)) orelse return;
    defer b.finish();
    switch (gear) {
        .akja, .toboggan => sled(&b, gear == .akja, high),
        .boards => boards(&b, high),
        .chair => chair(&b, high),
        .drum => drum(&b, high),
        .fence => fence(&b, high),
        .finger, .wayfinder => signs(&b, gear == .finger, high),
        .firepit => hearth(&b, high),
        .flood => flood(&b, high),
        .fort => fort(&b, high),
        .logs => logs(&b, high),
        .mast => mast(&b, high),
        .picnic => picnic(&b, high),
        .probe => probe(&b, high),
        .skis => skis(&b, high),
        .trough => trough(&b, high),
        .rope => unreachable,
    }
}
