//! Small near-camera hardware in the local axes of the Suburb kit.
//! The original mesh carries each silhouette. All fittings share its first
//! primitive, material, instance buffer and LOD switch.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Bars = @import("meshext.zig").Bars;
const mat = @import("matlib.zig");
const Color = [4]u8;
const zinc = Color{ 163, 169, 165, mat.alpha(15) };
const steel = Color{ 100, 107, 107, mat.alpha(15) };
const iron = Color{ 57, 62, 64, mat.alpha(15) };
const rubber = Color{ 33, 35, 34, mat.alpha(15) };
const wood = Color{ 131, 91, 58, mat.alpha(11) };
const mortar = Color{ 92, 86, 76, mat.alpha(13) };
const sides = [_]f32{ -1, 1 };

const Kind = enum {
    ac,
    apartment,
    awning,
    barhut,
    barrow,
    bench,
    bikerack,
    bin,
    blockwall,
    board,
    bush,
    compost,
    corner,
    drop,
    firewood,
    greenhouse,
    grill,
    guardrail,
    kanji,
    konbini,
    lamp,
    lantern,
    longspan,
    meter,
    mirror,
    noren,
    olive,
    parlour,
    pole,
    postbox,
    potted,
    ramen,
    shop2,
    shop3,
    shutter,
    signal,
    span,
    stairs,
    stonefence,
    toolshed,
    tower,
    vending,
    wheelie,
    wide,
};

fn f(n: usize) f32 {
    return @floatFromInt(n);
}

const Job = struct {
    count: usize = 0,
    bars: ?*Bars = null,
    high: bool,
    plant_atlas: bool,

    fn bar(s: *Job, a: math.Vec3, b: math.Vec3, w: f32, d: f32, paint: Color) void {
        s.count += 1;
        if (s.bars) |bars| {
            const uv: [2]f32 = if (s.plant_atlas) .{ 0.85, 0.78 } else if (paint[3] == 255) .{ 0.008, 0.008 } else .{ 0.48, 0.37 };
            bars.bar(a, b, w, d, paint, uv);
        }
    }

    fn across(s: *Job, x: f32, y: f32, z: f32, length: f32, height: f32, depth: f32, paint: Color) void {
        s.bar(v(x - length / 2, y, z), v(x + length / 2, y, z), depth, height, paint);
    }

    fn post(s: *Job, x: f32, bottom: f32, top: f32, z: f32, width: f32, depth: f32, paint: Color) void {
        s.bar(v(x, bottom, z), v(x, top, z), width, depth, paint);
    }

    fn rail(s: *Job, x: f32, y: f32, a: f32, b: f32, w: f32, h: f32, paint: Color) void {
        s.bar(v(x, y, a), v(x, y, b), w, h, paint);
    }

    fn fittings(s: *Job, kind: Kind) void {
        switch (kind) {
            .ac => {
                // Thread the fine guard between the existing horizontal ribs.
                for ([_]f32{ -0.16, -0.08, 0, 0.08, 0.16 }) |d| {
                    s.across(-0.14, 0.318 + d, 0.188, 2 * @sqrt(0.18 * 0.18 - d * d), 0.006, 0.007, zinc);
                }
                for (sides) |k| {
                    s.across(0.30 * k - 0.01, 0.039, 0, 0.11, 0.019, 0.364, rubber);
                    if (s.high) {
                        s.post(-0.14 + 0.093 * k, 0.165, 0.471, 0.186, 0.006, 0.007, steel);
                        s.post(-0.01 + 0.412 * k, 0.105, 0.549, 0.131, 0.014, 0.018, zinc);
                    }
                }
            },
            .apartment, .tower => {
                // Alternating stair flights start at opposite ends. Follow the
                // stair stringer and connect each handrail down to its slab.
                const floors: usize = if (kind == .apartment) 3 else 6;
                for (1..floors) |i| {
                    const edge: f32 = if (i % 2 == 1) -1 else 1;
                    const h = 2.8 * f(i - 1) + 0.015;
                    const start = edge * 5.8 + 0.025;
                    const end = edge * 2.2 + 0.025;
                    for (0..5) |j| {
                        const t = 0.25 * f(j);
                        const y = h + 2.8 * t;
                        s.post(start + (end - start) * t, y + 0.07, y + 1.0, 1.68, 0.032, 0.035, steel);
                    }
                    s.bar(v(start, h + 0.1, 1.65), v(end, h + 2.9, 1.65), 0.055, 0.085, iron);
                    if (s.high) {
                        for (0..14) |j| {
                            const y = h + 0.2 * f(j + 1);
                            const x = start - edge * 3.6 / 14 * f(j);
                            s.rail(x, y - 0.018, 0.764, 1.647, 0.036, 0.042, zinc);
                        }
                    }
                }
            },
            .awning => {
                for ([_]f32{ -1.9, -0.65, 0.65, 1.9 }) |x| {
                    s.across(x, 0.094, -0.512, 0.126, 0.052, 0.07, steel);
                    s.post(x, 1.174, 1.304, -0.527, 0.084, 0.079, iron);
                    if (s.high) s.bar(v(x, 0.39, 0.055), v(x, 0.813, 0.225), 0.024, 0.024, steel);
                }
            },
            .barhut => {
                for (0..10) |i| s.rail(f(i) * 0.41 - 1.845, 2.119, 1.46, 1.883, 0.07, 0.085, wood);
                s.across(0, 2.035, 1.56, 2.36, 0.068, 0.094, wood);
                if (s.high) s.across(0, 1.006, 1.451, 2.36, 0.068, 0.216, wood);
            },
            .barrow => {
                for (sides) |k| {
                    s.across(k * 0.06, 0.183, 0.482, 0.045, 0.071, 0.071, steel);
                    if (s.high) s.across(k * 0.084, 0.183, 0.482, 0.013, 0.041, 0.041, zinc);
                }
            },
            .bench => {
                for (sides) |k| {
                    const x = 0.65 * k;
                    for ([_]f32{ -0.076, 0.054, 0.184 }) |z| s.post(x, 0.458, 0.467, z, 0.024, 0.024, steel);
                    if (s.high) {
                        s.rail(x, 0.398, -0.163, 0.229, 0.063, 0.024, steel);
                        for (0..2) |i| s.rail(x, 0.625 + 0.16 * f(i), -0.18 - 0.03 * f(i), -0.151 - 0.03 * f(i), 0.023, 0.023, steel);
                    }
                }
            },
            .bikerack => {
                for (sides) |k| {
                    for (sides) |j| s.post(0.98 * j, 0.04, 0.069, 0.31 * k, 0.04, 0.04, zinc);
                    for (0..7) |i| {
                        const x = -0.9 + 0.3 * f(i);
                        s.post(x, 0.038, 0.073, k * 0.307, 0.058, 0.055, steel);
                        if (s.high) s.bar(v(x, 0.411, k * 0.226), v(x, 0.44, k * 0.196), 0.037, 0.038, zinc);
                    }
                }
            },
            .bin => {
                s.across(0, 0.713, 0.273, 0.344, 0.02, 0.038, steel);
                for (sides) |k| s.post(k * 0.158, 0.565, 0.714, 0.273, 0.014, 0.03, steel);
                if (s.high) s.across(0, 0.572, 0.274, 0.323, 0.012, 0.035, zinc);
            },
            .blockwall => {
                for (0..4) |i| {
                    const x = -1.2 + 0.8 * f(i);
                    s.rail(x, 1.591, -0.088, 0.088, 0.016, 0.008, mortar);
                    for (sides) |k| s.post(x, 1.542, 1.592, k * 0.1, 0.016, 0.008, mortar);
                }
                if (s.high) {
                    for (0..4) |i| {
                        const x = -0.6 + f(i) * 0.4;
                        for (sides) |k| {
                            s.across(x, 1.086, k * 0.08, 0.299, 0.016, 0.025, mortar);
                            s.post(x, 0.99, 1.08, k * 0.079, 0.014, 0.014, mortar);
                        }
                    }
                }
            },
            .board => {
                for (sides) |k| {
                    s.rail(0.31 * k, 0.379, -0.144, 0.144, 0.018, 0.015, .{ 100, 88, 71, 255 });
                    s.across(0.315 * k, 0.947, 0, 0.037, 0.041, 0.052, .{ 92, 93, 80, 255 });
                    if (s.high) s.across(0, 0.258, k * 0.182, 0.553, 0.018, 0.024, .{ 139, 109, 76, 255 });
                }
            },
            .bush => {
                // An opaque earth texel in the plants sheet supplies the bark.
                const bark = Color{ 213, 196, 181, 255 };
                for (sides) |k| {
                    const root = v(k * 0.16, 0, 0.019);
                    const fork = v(k * 0.203, 0.178, 0.036);
                    s.bar(root, fork, 0.033, 0.031, bark);
                    s.bar(fork, v(k * 0.36, 0.286, 0.122), 0.019, 0.023, bark);
                    if (s.high) s.bar(fork, v(k * 0.083, 0.32, -0.127), 0.016, 0.017, bark);
                }
            },
            .compost => {
                // Short, irregular split twigs on the crown.
                for (0..if (s.high) @as(usize, 11) else 6) |i| {
                    const t = f(i) * 2.4;
                    const x = 0.165 * @sin(t);
                    const z = 0.14 * @cos(t);
                    s.bar(v(x * 0.6, 0.475, z), v(x, 0.566 + 0.034 * @sin(t * 3), z + 0.04), 0.031, 0.015, wood);
                }
            },
            .corner => {
                for (sides) |k| {
                    s.rail(-1.42 + k * 0.27, 3.455, 1.57, 1.902, 0.053, 0.052, steel);
                    s.bar(v(-1.42 + k * 0.27, 3.275, 1.61), v(-1.42 + k * 0.27, 3.445, 1.846), 0.03, 0.032, steel);
                }
                s.across(-0.02, 9.425, 1.546, 4.076, 0.064, 0.193, zinc);
                if (s.high) s.rail(1.97, 9.425, -1.8, 1.546, 0.176, 0.064, zinc);
            },
            .drop => {
                // The facade raycast embeds the last 0.2 m. Let the sleeve
                // reach through that allowance for either orientation.
                s.rail(0, -0.007, -5, -4.68, 0.044, 0.032, steel);
                if (s.high) s.rail(0, -0.007, 4.68, 5, 0.044, 0.032, steel);
            },
            .firewood => {
                for (sides) |k| {
                    s.bar(v(0.95 * k, 0.762, 0.3), v(0.95 * k, 0.935, 0.46), 0.051, 0.052, wood);
                    if (s.high) s.rail(0.95 * k, 0.919, 0.12, 0.462, 0.078, 0.05, wood);
                }
            },
            .greenhouse => {
                for ([_]f32{ 1.035, 1.885 }) |z| {
                    s.bar(v(0.035, 4.427, z), v(0.953, 4.084, z), 0.036, 0.042, zinc);
                    s.bar(v(0.824, 3.563, z), v(0.943, 4.073, z), 0.02, 0.022, steel);
                }
                if (s.high) s.rail(0.947, 4.075, 1.018, 1.901, 0.038, 0.04, zinc);
            },
            .grill => {
                s.across(0, 0.947, -0.276, 0.632, 0.035, 0.041, steel);
                for (sides) |k| s.post(0.247 * k, 0.9, 0.991, -0.271, 0.054, 0.049, iron);
                if (s.high) s.across(0, 0.944, 0.221, 0.65, 0.016, 0.036, steel);
            },
            .guardrail => {
                for (sides) |k| {
                    for (sides) |j| {
                        s.across(k, 0.70 + 0.09 * j, 0.089, 0.136, 0.059, 0.014, zinc);
                        if (s.high) s.across(k, 0.7 + 0.026 * j, 0.093, 0.018, 0.018, 0.018, steel);
                    }
                }
            },
            .kanji => {
                for ([_]f32{ 0.414, 1.964 }) |y| {
                    s.across(0.25, y, 0, 0.157, 0.046, 0.053, .{ 76, 79, 77, 255 });
                    if (s.high) s.post(0.207, y - 0.05, y + 0.048, 0, 0.032, 0.091, .{ 109, 104, 87, 255 });
                }
            },
            .konbini => {
                for ([_]f32{ -1.065, 2.785 }, [_]f32{ 5.4, 1.6 }) |x, w| {
                    s.across(x, 2.462, 1.523, w, 0.097, 0.111, steel);
                    if (s.high) s.across(x, 0.204, 1.507, w, 0.053, 0.146, zinc);
                }
                for (sides) |k| s.post(0.935 + k * 0.61, 0.169, 2.405, 1.484, 0.049, 0.117, steel);
            },
            .lamp => {
                s.bar(v(-0.14, 4.32, -0.805), v(-0.14, 4.816, -0.326), 0.043, 0.048, steel);
                for ([_]f32{ 2.628, 3.6 }) |y| {
                    s.across(0.117, y, -0.805, 0.363, 0.041, 0.046, iron);
                    if (s.high) s.post(-0.14, y - 0.052, y + 0.052, -0.805, 0.155, 0.158, steel);
                }
                if (s.high) for (sides) |k| s.rail(-0.14 + k * 0.136, 4.793, 0.38, 0.919, 0.021, 0.041, iron);
            },
            .lantern => {
                // Roll the two edges of the paper cartouche onto the shell.
                const paper = Color{ 162, 149, 123, mat.alpha(7) };
                for (sides) |k| {
                    s.post(k * 0.057, 0.141, 0.338, 0.152, 0.011, 0.008, paper);
                    if (s.high) s.post(k * 0.067, 0.145, 0.334, 0.148, 0.01, 0.008, paper);
                }
            },
            .span, .longspan => {
                const end: f32 = if (kind == .span) 8.19 else 16.38;
                // Keep phase and service heights identical to the pole model.
                for (sides) |k| {
                    s.rail(0.2, 4.918, k * end, k * (end - 0.18), 0.067, 0.063, iron);
                    if (s.high) {
                        for ([_]f32{ 0.3, 0.95, 0.15, 0.6, 1.6, 0.25, 1.25 }, [_]f32{ 7.94, 7.94, 7.39, 7.39, 7.39, 6.84, 6.84 }) |x, y| {
                            s.rail(x, y, k * end, k * (end - 0.14), 0.044, 0.045, steel);
                        }
                    }
                }
            },
            .meter => {
                s.post(0.121, 0.005, 0.114, 0.119, 0.047, 0.041, steel);
                s.across(0.121, 0.096, 0.124, 0.063, 0.04, 0.053, iron);
                if (s.high) s.across(0, 0.518, 0.145, 0.269, 0.018, 0.034, zinc);
            },
            .mirror => {
                s.post(0, 1.798, 2.121, 0.109, 0.082, 0.073, iron);
                for (sides) |k| s.across(k * 0.047, 1.976, 0.091, 0.067, 0.067, 0.074, steel);
                if (s.high) s.bar(v(0, 1.688, -0.269), v(0, 1.843, 0.085), 0.033, 0.033, iron);
            },
            .noren => {
                if (s.high) for (0..4) |i| {
                    const x = 0.32 * f(i) - 0.48;
                    s.across(x, 0.669, 0, 0.293, 0.017, 0.038, .{ 42, 50, 69, 255 });
                };
            },
            .olive, .potted => {
                const y: f32 = if (kind == .olive) 0.857 else 0.681;
                const x: f32 = if (kind == .olive) -0.025 else 0.03;
                for (sides) |k| {
                    const tip = if (kind == .olive) v(k * 0.224, 1.24, k * 0.12) else v(k * 0.16, 0.946, k * 0.088);
                    s.bar(v(x, y, 0.018), tip, 0.024, 0.024, wood);
                    if (s.high) s.bar(tip, tip.add(v(k * 0.069, 0.103, -0.074)), 0.013, 0.013, wood);
                }
            },
            .parlour => {
                // The large upper panel is the original signboard. Retain
                // its face and finish all four edges with a folded return.
                for (sides) |k| {
                    s.post(3.78 * k, 3.682, 8.337, 1.53, 0.115, 0.183, steel);
                    s.across(0, 6.015 + 2.278 * k, 1.53, 7.55, 0.108, 0.185, zinc);
                    s.post(2.49 * k, 0.139, 2.62, 1.276, 0.081, 0.228, steel);
                    if (s.high) s.post(3.668 * k, 3.804, 8.201, 1.512, 0.023, 0.052, iron);
                }
                if (s.high) {
                    s.across(0, 0.177, 1.278, 5.014, 0.054, 0.251, zinc);
                    for (0..3) |i| s.post(f(i) * 1.844 - 1.844, 3.785, 8.238, 1.505, 0.028, 0.038, steel);
                }
            },
            .pole => {
                for ([_]f32{ 6.65, 7.2, 7.75 }) |y| {
                    s.across(0, y, 0, 0.286, 0.088, 0.248, iron);
                    if (s.high) s.across(0, y - 0.087, 0, 0.25, 0.037, 0.251, steel);
                }
                // Seat the remote service box on its extended saddle.
                s.bar(v(0.043, 4.585, 0.051), v(0.195, 4.864, 0.804), 0.035, 0.044, steel);
                if (s.high) for ([_]f32{ 0.808, 1.18 }) |z| s.across(0.2, 4.909, z, 0.177, 0.171, 0.026, iron);
            },
            .postbox => {
                for (sides) |k| {
                    for (sides) |j| s.post(0.113 * k, 0.053, 0.078, 0.11 * j - 0.015, 0.029, 0.03, steel);
                    s.across(0.109 * k, 1.017, 0.227, 0.176, 0.015, 0.025, iron);
                    if (s.high) s.post(0.094 * k, 0.731, 0.852, 0.226, 0.011, 0.018, steel);
                }
            },
            .ramen => {
                for (sides) |k| {
                    s.across(k * 0.881, 0.3, -0.166, 0.057, 0.093, 0.094, iron);
                    if (s.high) {
                        s.across(k * 0.913, 0.3, -0.166, 0.017, 0.033, 0.033, zinc);
                        s.bar(v(k * 0.72, 1.612, 0.081), v(k * 0.72, 1.803, 0.478), 0.033, 0.032, wood);
                    }
                }
            },
            .shop2 => {
                s.across(0, 2.39, 1.47, 3.091, 0.092, 0.108, steel);
                s.across(0, 2.73, 2.123, 4.107, 0.046, 0.12, iron);
                if (s.high) for (sides) |k| s.rail(k * 1.443, 2.396, 1.267, 1.513, 0.056, 0.067, iron);
            },
            .shop3 => {
                for ([_]f32{ 4.15, 6.95 }) |y| {
                    s.across(-0.28, y, 1.285, 2.525, 0.066, 0.173, steel);
                    if (s.high) for (sides) |k| s.post(-0.28 + k * 1.218, y, y + 1.301, 1.242, 0.063, 0.16, zinc);
                }
            },
            .shutter => {
                for (sides) |k| {
                    s.post(1.847 * k, 0.04, 2.16, 0.068, 0.057, 0.092, steel);
                    if (s.high) s.post(1.811 * k, 0.04, 2.16, 0.064, 0.016, 0.036, iron);
                }
                s.across(0, 0.051, 0.037, 3.677, 0.039, 0.063, rubber);
            },
            .signal => {
                s.post(-1.425, 4.395, 4.68, -0.14, 0.183, 0.183, iron);
                s.across(-1.31, 4.547, -0.14, 0.283, 0.151, 0.139, steel);
                if (s.high) {
                    for ([_]f32{ 0.675, 1.025, 1.375 }) |x| {
                        s.across(x, 4.675, 0.123, 0.256, 0.022, 0.072, iron);
                        for (sides) |k| s.post(x + k * 0.122, 4.459, 4.666, 0.115, 0.02, 0.05, iron);
                    }
                }
            },
            .stairs => {
                // Keep the top treads and both end heights clear of raised trim.
                for (sides) |k| {
                    s.bar(v(-5.941, 5.536, k * 1.245), v(5.957, 0.182, k * 1.245), 0.043, 0.079, mortar);
                    if (s.high) {
                        for (0..5) |i| {
                            const x = f(i) * 2.4 - 4.8;
                            const y = 3.765 - x * 0.45;
                            s.post(x, y - 0.327, y, k * 1.34, 0.039, 0.043, steel);
                        }
                    }
                }
            },
            .stonefence => {
                for (sides) |p| {
                    for (sides) |k| {
                        for ([_]f32{ 0.575, 0.815 }) |y| {
                            s.across(p + k * 0.142, y, 0, 0.039, 0.148, 0.166, mortar);
                        }
                    }
                    if (s.high) s.across(p, 0.872, 0, 0.312, 0.028, 0.302, mortar);
                }
            },
            .toolshed => {
                s.across(0, 2.134, 0.878, 1.724, 0.052, 0.081, iron);
                s.across(0, 2.436, 0.987, 2.013, 0.079, 0.074, steel);
                for (sides) |k| {
                    s.post(k * 0.822, 0.258, 2.155, 0.872, 0.041, 0.044, steel);
                    if (s.high) s.post(k * 0.084, 1.06, 1.277, 0.924, 0.025, 0.043, zinc);
                }
            },
            .vending => {
                const rim = Color{ 109, 122, 126, 255 };
                for (sides) |k| {
                    s.post(k * 0.467, 0.851, 1.547, 0.371, 0.029, 0.04, rim);
                    s.across(0, 1.198 + k * 0.341, 0.369, 0.95, 0.029, 0.039, rim);
                }
                s.across(-0.1, 0.253, 0.369, 0.659, 0.03, 0.042, .{ 69, 75, 75, 255 });
                if (s.high) for (0..3) |i| s.across(0, 0.938 + f(i) * 0.2, 0.383, 0.869, 0.008, 0.011, .{ 173, 185, 185, 255 });
            },
            .wheelie => {
                s.across(0, 0.982, -0.331, 0.604, 0.035, 0.035, zinc);
                s.across(0, 0.101, -0.254, 0.546, 0.038, 0.044, iron);
                for (sides) |k| {
                    s.post(k * 0.21, 0.971, 1.059, -0.316, 0.045, 0.05, iron);
                    if (s.high) s.rail(k * 0.205, 1.006, 0.26, 0.348, 0.039, 0.041, steel);
                }
            },
            .wide => {
                for (sides) |k| {
                    s.post(-1.9 + k * 1.58, 0.157, 2.489, 1.401, 0.081, 0.127, steel);
                    if (s.high) s.post(-1.9 + k * 1.522, 0.162, 2.442, 1.379, 0.036, 0.074, zinc);
                }
                s.across(-1.9, 2.448, 1.419, 3.245, 0.083, 0.112, steel);
                s.across(-1.9, 0.181, 1.37, 3.136, 0.057, 0.146, iron);
                if (s.high) s.across(2, 2.445, 1.506, 3.226, 0.094, 0.138, steel);
            },
        }
    }
};

pub fn refine(model: rl.Model, listed: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount < 1 or model.meshes == null or !std.mem.startsWith(u8, listed, "japan/") or !std.mem.endsWith(u8, listed, ".glb")) return;
    const kind = std.meta.stringToEnum(Kind, listed[6 .. listed.len - 4]) orelse return;
    var room = cap;
    for (model.meshes[0..@intCast(model.meshCount)]) |part| room -|= @intCast(part.triangleCount);
    if (room < 12) return;
    var job = Job{ .high = detail >= 2, .plant_atlas = kind == .bush };
    job.fittings(kind);
    var bars = Bars.begin(@ptrCast(model.meshes), @min(job.count, room / 12)) orelse return;
    job.bars = &bars;
    job.fittings(kind);
    bars.finish();
}
