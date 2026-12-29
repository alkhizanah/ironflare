//! Local connections for the construction kit, emitted once at mesh load.
//! Authored positions are in the same metres as the kit recipes. Share the
//! existing near budget and draw with the parent, including in Battle maps.
const std = @import("std");
const math = @import("shared").math;
const v = math.vec;
const V = math.Vec3;
const Bars = @import("meshext.zig").Bars;
const alpha = @import("finish.zig").alpha;
const Color = [4]u8;

const charcoal: Color = .{ 44, 43, 40, alpha(.matte) };
const zinc: Color = .{ 154, 159, 156, alpha(.metal) };
const steel: Color = .{ 91, 98, 98, alpha(.metal) };
const dark: Color = .{ 66, 67, 64, alpha(.metal) };
const oxide: Color = .{ 118, 67, 45, alpha(.rust) };
const ochre: Color = .{ 186, 123, 29, alpha(.painted_metal) };
const cement: Color = .{ 136, 130, 120, alpha(.stone) };
const plank: Color = .{ 158, 121, 80, alpha(.wood) };
const strap: Color = .{ 92, 78, 55, alpha(.matte) };
const sides = [_]f32{ -1, 1 };
const uv = [2]f32{ 0.875, 0.97656 };
const up = math.up;

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

pub const Kind = enum {
    bag,
    barrier,
    blocks,
    box_blue,
    box_green,
    box_red,
    cabins,
    cone,
    core,
    crane,
    drums,
    formwork,
    frame,
    framebay,
    genset,
    hoarding,
    ibc,
    lamp,
    lights,
    mixer,
    pallet,
    pedbar,
    pilewall,
    pipes,
    precast,
    rebar,
    sandbags,
    scaffold,
    scafstack,
    sign,
    silo,
    skip,
    spool,
    timber,
    tower,
    tower2,
    tplate,
    vault,
    wrap,
};

pub fn key(file: []const u8) ?Kind {
    const prefix = "construction/";
    if (!std.mem.startsWith(u8, file, prefix) or !std.mem.endsWith(u8, file, ".glb")) return null;
    return std.meta.stringToEnum(Kind, file[prefix.len .. file.len - 4]);
}

const Fit = struct {
    b: *Bars,
    high: bool,

    fn bar(s: Fit, a: V, end: V, w: f32, d: f32, c: Color) void {
        s.b.bar(a, end, w, d, c, uv);
    }

    fn block(s: Fit, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32, c: Color) void {
        s.bar(v(x, y - h * 0.5, z), v(x, y + h * 0.5, z), w, d, c);
    }

    // One allocation unit holds six independent quads. Reserve a whole
    // course before starting so a tight tier cannot leave a ring half open.
    fn rim(s: Fit, center: V, axis: V, radius: f32, inner: f32, depth: f32, steps: usize, face: Color, lip: Color) void {
        const cross = if (@abs(axis.y) > 0.96) v(1, 0, 0) else up;
        s.rimFrom(center, axis, cross.cross(axis).normalize(), radius, inner, depth, steps, face, lip);
    }

    fn rimFrom(s: Fit, center: V, axis: V, x: V, radius: f32, inner: f32, depth: f32, steps: usize, face: Color, lip: Color) void {
        const units = (steps + 5) / 6;
        if (s.b.left < units) return;
        s.b.left -= units;
        const y = axis.cross(x);
        const mesh = s.b.next;
        var a = x;
        for (0..steps) |i| {
            const t = (2 * std.math.pi) * f(i + 1) / f(steps);
            const b = x.scale(@cos(t)).add(y.scale(@sin(t)));
            const end = center.add(axis.scale(depth));
            const normal = axis.scale(radius - inner).add(a.add(b).scale(0.5 * depth)).normalize();
            const corners = [_]V{ center.add(a.scale(radius)), center.add(b.scale(radius)), end.add(b.scale(inner)), end.add(a.scale(inner)) };
            const first = s.b.v;
            for ([_]usize{ 0, 1, 2, 0, 2, 3 }, 0..) |j, k| mesh.indices[s.b.t * 3 + k] = @intCast(first + j);
            for (corners, 0..) |p, k| {
                const at = first + k;
                mesh.vertices[at * 3 ..][0..3].* = .{ p.x, p.y, p.z };
                mesh.normals[at * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
                mesh.colors[at * 4 ..][0..4].* = if (k < 2) face else lip;
                if (mesh.texcoords != null) mesh.texcoords[at * 2 ..][0..2].* = uv;
                if (mesh.texcoords2 != null) mesh.texcoords2[at * 2 ..][0..2].* = .{ 0, 0 };
                if (mesh.tangents != null) {
                    const tan = b.sub(a).normalize();
                    mesh.tangents[at * 4 ..][0..4].* = .{ tan.x, tan.y, tan.z, 1 };
                }
            }
            s.b.t += 2;
            s.b.v += 4;
            a = b;
        }
    }

    fn stairs(s: Fit, large: bool) void {
        const left: f32 = if (large) -14.6 else -10.6;
        const land: f32 = if (large) -2 else 1;
        for ([_]f32{ left, left + 2.4 }) |x| {
            // Return the edge flange into a bearing shoe at both landings.
            s.bar(v(x, 3.568, land), v(x, 0.021, land + 8.79), 0.184, 0.054, steel);
            s.block(x, 3.71, land - 0.024, 0.162, 0.264, 0.34, dark);
            s.block(x, 0.046, land + 8.85, 0.27, 0.09, 0.39, steel);
        }
        for (0..12) |i| {
            const z = land + 0.75 * f(i + 1);
            const y = 3.9 - 0.325 * f(i + 1);
            s.block(left + 1.2, y - 0.051, z - 0.029, 2.247, 0.072, 0.049, steel);
            if (s.high) for (sides) |a| s.block(left + 1.2 + a * 1.12, y - 0.096, z - 0.21, 0.126, 0.105, 0.33, dark);
        }
    }

    fn cargo(s: Fit) void {
        // Retain the existing lettering. Cut shadowed slots into the
        // castings and turn both ends of each cam rod over a dark anchor.
        for (sides) |x| for (sides) |z| {
            s.block(x * 2.94, 2.591, z * 1.13, 0.099, 0.006, 0.058, charcoal);
            if (s.high) s.block(x * 2.94, 2.595, z * 1.165, 0.115, 0.01, 0.012, steel);
        };
        for (sides) |a| for ([_]f32{ 0.302, 0.753 }) |z| {
            s.block(3.033, 0.179, z * a, 0.061, 0.115, 0.152, dark);
            if (s.high) s.block(3.063, 0.205, z * a, 0.034, 0.051, 0.095, steel);
        };
        s.block(2.998, 1.306, 0, 0.019, 2.211, 0.023, charcoal);
    }

    fn vessels(s: Fit, kind: Kind) void {
        switch (kind) {
            .drums => for (0..4) |i| {
                const x: f32 = if (i % 2 == 0) -0.52 else 0.52;
                const z: f32 = if (i < 2) -0.5 else 0.5;
                const angle = (f(i) + 1) * 1.34;
                const paint = ([_]Color{ .{ 66, 93, 119, alpha(.painted_metal) }, steel, oxide, ochre })[i];
                // The four exported shells have different rotations. Match
                // the azimuth of a crest vertex on each thirteen-sided drum
                // so every fold meets the barrel wall at a uniform height.
                const azimuth = ([_]f32{ 0.4693794, 0.276768, 0.289548, 0.0313299 })[i];
                const radial = v(@cos(azimuth), 0, @sin(azimuth));
                s.rimFrom(v(x, 1.019, z), up, radial, 0.303, 0.278, 0.007, 13, paint, zinc);
                s.rimFrom(v(x, 0.159, z), up, radial, 0.297, 0.289, 0.018, 13, dark, paint);
                for ([_][3]f32{ .{ 0.13, 0.08, 0.041 }, .{ -0.15, -0.09, 0.025 } }) |o| {
                    const px = x + o[0] * @cos(angle) - o[1] * @sin(angle);
                    const pz = z + o[0] * @sin(angle) + o[1] * @cos(angle);
                    s.rim(v(px, 0.996, pz), up, o[2] + 0.013, o[2] * 0.84, if (o[0] > 0) 0.025 else 0.014, 8, dark, zinc);
                }
                if (s.high) for ([_]f32{ 0.46, 0.74 }) |h| s.rimFrom(v(x, h, z), up, radial, 0.324, 0.3005, 0.028, 13, paint, dark);
            },
            .pipes => {
                const centers = [_][2]f32{ .{ -1.13, 0.66 }, .{ 0, 0.66 }, .{ 1.13, 0.66 }, .{ -0.565, 1.63 }, .{ 0.565, 1.63 } };
                for (centers, 0..) |p, i| {
                    const start: f32 = if (i % 2 == 0) -1.2 else -1.16;
                    for (sides) |a| {
                        const z = start + if (a < 0) @as(f32, 0) else 2.33;
                        const r: f32 = if (a < 0) 0.43 else 0.42;
                        const seg: usize = if (s.high) 20 else 12;
                        s.rim(v(p[0], p[1], z + a * 0.004), v(0, 0, a), r + 0.031, r - 0.012, -0.028, seg, .{ 165, 159, 147, alpha(.stone) }, cement);
                        s.rim(v(p[0], p[1], z - a * 0.024), v(0, 0, a), r - 0.012, 0.395, -1.146, seg, cement, charcoal);
                    }
                }
            },
            .silo => {
                for ([_]f32{ 4.57, 7.33, 10.32, 13.38 }) |y| {
                    s.rim(v(0, y - 0.046, 0), up, 1.642, 1.607, 0.076, 16, steel, zinc);
                }
                for (sides) |x| for (sides) |z| {
                    s.bar(v(x * 1.26, 3.91, z * 1.26), v(x * 1.08, 4.52, z * 1.08), 0.174, 0.114, dark);
                    s.block(x * 1.235, 4.52, z * 1.235, 0.36, 0.126, 0.36, steel);
                };
                if (s.high) {
                    s.rim(v(0, 2.09, 0), up, 0.4, 0.36, 0.156, 12, dark, zinc);
                    for ([_]f32{ 5.79, 8.94, 11.86 }) |h| s.rim(v(0, h, 0), up, 1.612, 1.601, 0.029, 16, cement, zinc);
                }
            },
            .mixer => {
                const axis = v(0, 0.72, 0.62).normalize();
                const center = v(0, 0.82, 0).add(axis.scale(0.383));
                s.rim(center, axis, 0.274, 0.241, 0.008, 24, steel, zinc);
                s.rim(center.add(axis.scale(0.008)), axis, 0.241, 0.232, -0.053, 24, dark, charcoal);
                for (sides) |a| {
                    s.rim(v(a * 0.501, 0.75, 0), v(a, 0, 0), 0.095, 0.043, 0.018, 12, dark, zinc);
                    s.block(a * 0.508, 0.75, 0, 0.026, 0.072, 0.073, oxide);
                }
            },
            .cone => {
                const orange: Color = .{ 182, 66, 24, alpha(.matte) };
                s.rim(v(0, 0.733, 0), up, 0.043, 0.041, 0.019, 12, orange, .{ 216, 87, 27, alpha(.matte) });
                s.rim(v(0, 0.752, 0), up, 0.041, 0.027, 0.002, 12, orange, dark);
                if (s.high) s.rim(v(0, 0.055, 0), up, 0.143, 0.124, 0.014, 16, charcoal, orange);
            },
            else => unreachable,
        }
    }

    fn tubeEnds(s: Fit) void {
        // Find the tips of the 20 staggered tubes from their front fans.
        const m = s.b.part.*;
        var tips: [4][5][2]f32 = @splat(@splat(.{ 0, 0 }));
        const count: usize = @intCast(m.vertexCount);
        for (0..count) |i| {
            const p = m.vertices[i * 3 ..][0..3];
            if (@abs(p[0]) < 1.64 or p[2] > 0 or p[1] < 0.099) continue;
            const row: usize = @intFromFloat(std.math.clamp(@round((p[1] - 0.16) / 0.112), 0, 3));
            const first: f32 = if (row % 2 == 0) -0.62 else -0.565;
            const index: usize = @intFromFloat(std.math.clamp(@round((p[2] - first) / 0.125), 0, 4));
            if (@abs(p[1] - (0.16 + 0.112 * f(row))) > 0.054 or @abs(p[2] - (first + 0.125 * f(index))) > 0.055) continue;
            const side: usize = @intFromBool(p[0] > 0);
            const tip = &tips[row][index][side];
            if (@abs(p[0]) > @abs(tip.*)) tip.* = p[0];
        }
        for ([_]f32{ -1.47, 1.47 }) |x| {
            s.block(x, 0.554, -0.331, 0.061, 0.016, 0.626, dark);
            s.block(x, 0.336, -0.652, 0.061, 0.412, 0.021, dark);
            s.block(x, 0.326, -0.019, 0.061, 0.452, 0.021, dark);
        }
        for (tips, 0..) |row, j| for (row, 0..) |ends, k| {
            if (!s.high and j < 2) continue;
            const z = -0.62 + f(k) * 0.125 + (if (j % 2 == 0) @as(f32, 0) else 0.055);
            for (ends, sides) |x, a| {
                if (@abs(x) < 1.64) continue;
                s.rim(v(x + a * 0.001, 0.16 + f(j) * 0.112, z), v(a, 0, 0), 0.056, 0.041, 0.003, 6, zinc, steel);
            }
        };
    }
};

pub fn add(bars: *Bars, kind: Kind, high: bool) void {
    const s = Fit{ .b = bars, .high = high };
    switch (kind) {
        .drums, .pipes, .silo, .mixer, .cone => s.vessels(kind),
        .scafstack => s.tubeEnds(),
        .tower, .tower2 => s.stairs(kind == .tower),
        .box_blue, .box_red, .box_green => s.cargo(),
        .bag => {
            // Sewn reinforcement at the four loop roots on the folded rim.
            for (sides) |a| for (sides) |b| {
                s.bar(v(a * 0.419, 0.644, b * 0.312), v(a * 0.451, 0.834, b * 0.289), 0.065, 0.019, strap);
            };
            if (high) for (sides) |a| for (sides) |b| {
                s.bar(v(a * 0.31, 0.65, b * 0.422), v(a * 0.287, 0.837, b * 0.451), 0.063, 0.019, strap);
            };
        },
        .barrier => {
            for (0..4) |i| {
                const x = f(i) - 1.5;
                const c: Color = if (i % 2 == 0) .{ 132, 51, 35, alpha(.matte) } else .{ 154, 146, 129, alpha(.matte) };
                for (sides) |a| {
                    s.block(x, 0.807, a * 0.145, 0.793, 0.028, 0.019, c);
                    if (high) {
                        s.block(x, 0.591, a * 0.169, 0.793, 0.028, 0.018, c);
                        for (sides) |k| s.bar(v(x + k * 0.385, 0.602, a * 0.169), v(x + k * 0.385, 0.8, a * 0.145), 0.023, 0.023, c);
                    }
                }
            }
        },
        .blocks => {
            for ([_][2]f32{ .{ -1.6, 0 }, .{ 0, 0 }, .{ 1.6, 0 }, .{ -0.8, 0.8 }, .{ 0.8, 0.8 } }) |p| {
                for (sides) |a| {
                    const z = a * 0.405;
                    s.block(p[0], p[1] + 0.3, z, 0.21, 0.028, 0.009, cement);
                    s.block(p[0], p[1] + 0.18, z, 0.21, 0.028, 0.009, zinc);
                    if (high) for (sides) |k| s.block(p[0] + 0.091 * k, p[1] + 0.24, z, 0.028, 0.11, 0.012, cement);
                }
            }
        },
        .cabins => {
            s.block(4.1, 3.242, 3.703, 12.25, 0.207, 0.114, steel);
            s.block(4.1, 3.147, 3.703, 12.25, 0.037, 0.203, dark);
            for ([_]f32{ 2.1, 3.73 }) |z| {
                s.block(-2.077, 3.244, z, 0.273, 0.283, 0.133, dark);
                s.block(-9.14, 0.062, z, 0.312, 0.121, 0.202, steel);
            }
            for ([_]f32{ -2, 2, 6, 10.2 }) |x| {
                s.block(x, 3.155, 3.69, 0.29, 0.081, 0.258, dark);
                if (high) s.bar(v(x, 2.732, 3.69), v(x, 3.246, 3.12), 0.097, 0.093, steel);
            }
            if (high) for (0..5) |i| {
                const x = if (i < 3) f(i) * 4.1 else 2.05 + f(i - 3) * 4.1;
                const y: f32 = if (i < 3) 0 else 3.4;
                for ([_][4]f32{ .{ -1.105, 1.815, 0.975, 0.99 }, .{ 1.36, 1.915, 0.501, 0.791 } }) |window| {
                    for (sides) |a| {
                        s.block(x + window[0] + a * window[2] * 0.5, y + window[1], 1.987, 0.029, window[3], 0.016, dark);
                        s.block(x + window[0], y + window[1] + a * window[3] * 0.5, 1.987, window[2], 0.029, 0.016, dark);
                    }
                }
            };
        },
        .core => {
            // Countersunk tie-hole lips at the original form-tie centres.
            for (0..4) |i| for (sides) |a| for ([_]f32{ 0, 3.31 }) |rise| {
                for ([_][2]f32{ .{ 0.25, 0.7 }, .{ 0.75, 2.4 } }) |p| {
                    if (!high and rise > 0) continue;
                    s.rim(v(f(i) - 2 + p[0], rise + p[1], a * 0.154), v(0, 0, a), 0.075, 0.038, -0.002, 6, cement, dark);
                }
            };
        },
        .crane => {
            // First two joints on the triangular luffing jib, where the
            // lower chords spread from the heel pin to their full width.
            for (sides) |a| {
                s.block(-1.45, 44, a * 0.251, 0.48, 0.37, 0.159, ochre);
                s.rim(v(-1.45, 44, a * 0.332), v(0, 0, a), 0.14, 0.056, 0.038, 12, dark, zinc);
                s.block(-3.973, 44.907, a * 0.669, 0.322, 0.296, 0.167, ochre);
                if (high) s.block(-6.497, 45.814, a * 0.88, 0.293, 0.256, 0.198, ochre);
            }
        },
        .formwork => {
            for (sides) |a| {
                s.block(a, 0.12, 0.915, 0.175, 0.087, 0.139, steel);
                s.block(a * 1.45, 0.12, -0.915, 0.175, 0.087, 0.139, steel);
                if (high) for (sides) |k| {
                    s.block(a + k * 0.108, 0.105, 0.804, 0.041, 0.052, 0.042, dark);
                    s.block(a * 1.45 + k * 0.108, 0.105, -0.804, 0.041, 0.052, 0.042, dark);
                };
            }
        },
        .frame => {
            for (0..5) |i| for ([_]f32{ -2, 10 }) |z| {
                // The two absent front bays are stair openings.
                if (i == 0 and z < 0) continue;
                const face = z + if (z < 0) @as(f32, 0.012) else -0.012;
                const count: usize = if (high) 10 else 5;
                for (0..count) |k| s.block(f(i) * 4 - 1.83 + f(k) * 3.67 / f(count - 1), 3.537, face, 0.127, 0.063, 0.071, zinc);
            };
        },
        .framebay => {
            for (sides) |x| for (sides) |z| {
                s.block(x * 1.84, 0.06, z * 1.84, 0.299, 0.028, 0.304, oxide);
                if (x > 0) s.bar(v(x * 1.76, 2.431, z * 1.84), v(x * 1.346, 2.86, z * 1.84), 0.09, 0.106, oxide);
                if (z < 0) s.bar(v(x * 1.84, 2.431, z * 1.76), v(x * 1.84, 2.86, z * 1.346), 0.09, 0.106, oxide);
                if (high) s.block(x * 1.84, 2.519, z * 1.84, 0.249, 0.145, 0.262, dark);
            };
        },
        .genset => {
            for (sides) |a| {
                for ([_]f32{ -0.267, 0.4, 1.062 }) |x| s.block(x, 0.923, a * 0.478, 0.019, 0.808, 0.014, dark);
                for ([_]f32{ 0.519, 1.323 }) |y| s.block(0.399, y, a * 0.478, 1.329, 0.015, 0.012, dark);
            }
        },
        .hoarding => {
            for ([_]f32{ -1, 0, 1 }) |x| {
                s.block(x, 0.67, 0.023, 0.022, 0.868, 0.012, .{ 49, 55, 56, alpha(.painted_wood) });
                s.block(x, 1.708, 0.023, 0.018, 1.162, 0.012, strap);
            }
        },
        .ibc => {
            s.block(0.3, 0.291, 0.446, 0.228, 0.211, 0.018, dark);
            s.rim(v(0.3, 0.28, 0.484), v(0, 0, 1), 0.085, 0.047, 0.019, 10, steel, oxide);
            if (high) for (sides) |a| s.block(0.26 * a, 0.139, 0.486, 0.356, 0.016, 0.022, zinc);
        },
        .lamp => {
            for ([_]f32{ 8.215, 8.705 }) |y| for ([_]f32{ -0.635, -0.005, 0.625 }) |x| {
                for (sides) |a| {
                    s.block(x, y + a * 0.149, 0.246, 0.459, 0.035, 0.048, steel);
                    s.block(x + a * 0.215, y, 0.246, 0.028, 0.29, 0.048, zinc);
                }
                if (high) s.rim(v(x, y, 0.248), v(0, 0, 1), 0.131, 0.052, 0.024, 12, zinc, .{ 237, 230, 207, alpha(.glass) });
            };
            for (sides) |a| {
                s.bar(v(a * 0.219, 7.749, -0.01), v(a * 0.94, 8.189, -0.07), 0.099, 0.098, steel);
                s.rim(v(a, 8.189, 0), v(a, 0, 0), 0.088, 0.026, 0.019, 10, dark, zinc);
            }
            for ([_]f32{ 3.785, 5.985, 7.885 }, [_]f32{ 0.21, 0.166, 0.13 }) |h, w| {
                s.block(w, h, 0, 0.089, 0.092, 0.149, zinc);
                if (high) s.block(w + 0.054, h - 0.076, 0, 0.044, 0.196, 0.057, dark);
            }
        },
        .lights => {
            s.block(0, 0.703, 0, 0.335, 0.029, 0.326, dark);
            s.rim(v(0, 0.719, 0), up, 0.144, 0.107, 0.046, 12, steel, zinc);
            for (sides) |a| for (sides) |b| s.block(a * 0.124, 0.729, b * 0.124, 0.034, 0.031, 0.034, zinc);
            if (high) for ([_]f32{ 2.17, 1.9, 1.63 }) |y| s.rim(v(0, y, 0.159), v(0, 0, 1), 0.104, 0.087, 0.012, 12, dark, charcoal);
        },
        .pallet => {
            for (sides) |a| {
                s.block(0, 0.129, a * 0.472, 1.171, 0.022, 0.063, plank);
                if (high) for ([_]f32{ 0.367, 0.593, 0.818 }) |y| {
                    s.block(0, y, a * 0.454, 1.081, 0.014, 0.022, .{ 106, 63, 41, alpha(.stone) });
                };
            }
        },
        .pedbar => {
            for (sides) |a| {
                s.block(a * 0.93, 0.807, 0.022, 0.098, 0.097, 0.032, dark);
                if (high) s.block(a * 0.93, 0.807, 0.043, 0.034, 0.039, 0.027, zinc);
            }
        },
        .pilewall => {
            for (0..13) |i| {
                const x = -4 + (f(i) + 0.815) * (8.0 / 13.0);
                s.block(x, -3.394, 0.206, 0.039, 7.586, 0.037, dark);
                if (high) {
                    s.block(x - 0.027, -3.394, 0.225, 0.066, 7.586, 0.025, oxide);
                    for ([_]f32{ -1, -3.4, -5.8 }) |h| s.block(x - 0.06, h, 0.55, 0.054, 0.056, 0.04, dark);
                }
            }
        },
        .precast => {
            for ([_]f32{ -0.38, 0.38 }) |z| for ([_]f32{ -1.4, if (z < 0) @as(f32, 1.5) else 0.6 }) |x| {
                s.block(x, 0.782, z, 0.263, 0.01, 0.073, dark);
                if (high) for (sides) |a| s.rim(v(x + 0.089 * a, 0.789, z), up, 0.036, 0.021, -0.005, 6, cement, charcoal);
            };
        },
        .rebar => {
            for ([_][2]f32{ .{ -0.5, -0.5 }, .{ 0.5, -0.46 } }, 0..) |center, i| {
                const rows: usize = if (i == 0) 6 else 5;
                for (0..rows) |j| {
                    const y = 0.28 + f(j) * 0.3;
                    const a: f32 = if (j % 2 == 0) 1 else -1;
                    const x = center[0] + a * 0.298;
                    const z = center[1] + 0.296;
                    s.bar(v(x, y, z), v(x - 0.091 * a, y + 0.035, z - 0.069), 0.015, 0.015, steel);
                    if (high) {
                        s.bar(v(x - 0.041 * a, y - 0.039, z - 0.038), v(x, y + 0.03, z + 0.012), 0.012, 0.012, dark);
                        s.bar(v(x, y + 0.03, z + 0.012), v(x - 0.047 * a, y + 0.031, z - 0.051), 0.012, 0.012, zinc);
                    }
                }
            }
        },
        .sandbags => {
            for (0..6) |i| {
                const x = -1.667 + f(i) * (2.0 / 3.0);
                const k: f32 = if (i % 2 == 0) -1 else 1;
                const ca = v(x - 0.242, 1.169, -0.062 * k);
                const cb = v(x, 1.194, 0.012 * k);
                const cc = v(x + 0.242, 1.17, 0.048 * k);
                s.bar(ca, cb, 0.018, 0.017, strap);
                s.bar(cb, cc, 0.018, 0.017, strap);
            }
        },
        .scaffold => {
            for (sides) |a| {
                s.block(0, 2.144, a * 0.62, 3.819, 0.032, 0.064, ochre);
                for (sides) |b| {
                    s.rim(v(a * 1.94, 1.897, b * 0.65), up, 0.081, 0.069, 0.07, 8, steel, zinc);
                    if (high) s.block(a * 1.94, 1.936, b * 0.723, 0.07, 0.071, 0.044, dark);
                }
            }
        },
        .sign => {
            for (sides) |a| {
                s.block(a * 0.993, 1.49, -0.021, 0.019, 1.39, 0.082, steel);
                s.block(0, 1.49 + a * 0.699, -0.021, 1.975, 0.022, 0.082, steel);
                if (high) s.block(0.76 * a, 1.405, -0.082, 0.207, 0.067, 0.065, zinc);
            }
        },
        .skip => {
            for (sides) |a| {
                s.block(0, 1.265, a * 0.727, 3.295, 0.084, 0.023, steel);
                for (sides) |k| s.rim(v(k * 1.43, 0.78, a * 0.844), v(0, 0, a), 0.101, 0.058, -0.009, 10, oxide, charcoal);
            }
        },
        .spool => {
            for (sides) |a| s.rim(v(a * 0.712, 0.85, 0), v(a, 0, 0), 0.102, 0.07, 0.01, 12, steel, charcoal);
            // Lead leaves the last turn on a tangent and lies on the chock.
            const lead = [_]V{ v(0.442, 1.183, 0.491), v(0.409, 0.976, 0.608), v(0.34, 0.722, 0.647), v(0.181, 0.403, 0.651), v(0.069, 0.216, 0.647) };
            for (lead[0 .. lead.len - 1], lead[1..]) |a, b| s.bar(a, b, 0.05, 0.051, charcoal);
            if (high) s.bar(lead[4], v(0.061, 0.201, 0.637), 0.058, 0.053, oxide);
        },
        .timber => {
            for (sides) |a| {
                s.bar(v(a, 0.93, 0.24), v(a, 0.776, 0.313), 0.086, 0.022, dark);
                s.block(a, 0.773, 0.658, 0.089, 0.017, 0.707, dark);
                s.block(a, 0.835, -1.003, 0.146, 0.112, 0.031, steel);
                if (high) s.block(a, 0.836, -1.021, 0.089, 0.048, 0.012, dark);
            }
            // Exposed ends of the three narrow boards under the short top lift.
            for (0..3) |i| s.block(0, 0.751, 0.37 + 0.253 * f(i), 3.795, 0.028, 0.236, plank);
        },
        .tplate => {
            for (sides) |a| for (sides) |b| {
                s.rim(v(a * 1.04, 0.101, b * 0.55), up, 0.081, 0.051, 0.003, 10, steel, dark);
                if (high) s.rim(v(a * 1.04, 0.104, b * 0.55), up, 0.039, 0.014, 0.001, 6, zinc, dark);
            };
        },
        .vault => {
            s.block(0, 1.283, 0.572, 1.995, 0.059, 0.033, dark);
            for ([_]f32{ -0.667, 0, 0.667 }) |x| {
                s.block(x, 1.425, -0.567, 0.306, 0.062, 0.061, steel);
                if (high) for (sides) |a| s.block(x + 0.106 * a, 1.426, -0.567, 0.064, 0.073, 0.072, dark);
            }
            if (high) for (sides) |a| s.block(a * 0.981, 0.876, 0, 0.012, 0.126, 0.34, dark);
        },
        .wrap => {
            for (sides) |a| {
                s.bar(v(0.24 * a, 1.149, 0.394), v(0.24 * a, 1.211, 0.305), 0.054, 0.014, plank);
                s.bar(v(0.24 * a, 1.149, -0.394), v(0.24 * a, 1.211, -0.305), 0.054, 0.014, plank);
                for ([_]f32{ 0.51, 0.85 }) |h| {
                    const z: f32 = if (h < 0.6) 0.391 else 0.377;
                    // Keep the gathered film within the joint, below the
                    // visible edge of the woven course above it.
                    s.bar(v(-0.416, h - 0.008, a * z), v(0.412, h + 0.002, a * (z - 0.003)), 0.008, 0.012, .{ 154, 158, 156, alpha(.matte) });
                }
            }
        },
    }
}

/// Seat broken brick, slab and stone on the actual deformed toe. Reuse the
/// original triangle stream for spacing so nothing floats off the shovel cut.
pub fn spoil(mesh: *@import("raylib").Mesh, detail: u8) void {
    if (mesh.indices == null or mesh.vertexCount <= 0 or mesh.triangleCount <= 0) return;
    const tris: usize = @intCast(mesh.triangleCount);
    const count = @min(24, tris * detail / 24);
    var bars = Bars.begin(mesh, count) orelse return;
    defer bars.finish();
    const colors = [_]Color{
        .{ 122, 103, 82, alpha(.stone) }, .{ 103, 78, 58, alpha(.stone) }, .{ 142, 131, 114, alpha(.stone) },
        .{ 106, 86, 73, alpha(.stone) },  .{ 131, 96, 74, alpha(.stone) }, .{ 96, 89, 80, alpha(.stone) },
    };
    var used: usize = 0;
    for (0..tris) |step| {
        const at = ((step * 37 + 3) % tris) * 3;
        var tri: [3]V = undefined;
        for (&tri, 0..) |*p, j| {
            const idx: usize = mesh.indices[at + j];
            const a = mesh.vertices[idx * 3 ..][0..3];
            p.* = v(a[0], a[1], a[2]);
        }
        const center = tri[0].scale(0.31).add(tri[1].scale(0.45)).add(tri[2].scale(0.24));
        if (center.y < 0.29 or center.y > 0.92 or center.flatLength() < 0.64) continue;
        const n = tri[1].sub(tri[0]).cross(tri[2].sub(tri[0])).normalize();
        const tangent = tri[1].sub(tri[0]).normalize();
        const width = 0.051 + 0.017 * f((step + 3) % 6);
        const extent = tangent.scale(0.88 * width);
        const seat = center.sub(n.scale(0.043 * width));
        bars.bar(seat.sub(extent), seat.add(extent), width, width * (0.55 + 0.21 * f(step % 3)), colors[step % colors.len], uv);
        used += 1;
        if (used == count) break;
    }
}
