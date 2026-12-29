// Near-model fittings for the Battle kit. Coordinates match the Blender
// rig in tools/blender/assets/volcano.py, before instance scale and yaw.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Bars = @import("meshext.zig").Bars;
const metal = @import("matlib.zig").alpha(15);

const iron = [4]u8{ 62, 60, 58, metal };
const rib = [4]u8{ 136, 142, 139, metal };
const zinc = [4]u8{ 178, 175, 162, metal };
const rail = [4]u8{ 196, 139, 46, metal };
const oxide = [4]u8{ 118, 70, 43, metal };
const sides = [_]f32{ -1, 1 };
const Kind = enum { palm, dome, crust_a, crust_b, cableway, pipe_gate, pipe_run, pipe_turn, well, silencer, separators, cooling };

fn kind(file: []const u8) ?Kind {
    if (std.mem.eql(u8, file, "battle/palm.glb")) return .palm;
    if (!std.mem.startsWith(u8, file, "volcano/") or !std.mem.endsWith(u8, file, ".glb")) return null;
    return std.meta.stringToEnum(Kind, file[8 .. file.len - 4]);
}

pub fn supported(file: []const u8) bool {
    return kind(file) != null;
}

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

fn beam(s: *Bars, from: math.Vec3, to: math.Vec3, wide: f32, deep: f32, color: [4]u8) void {
    s.beam(from, to, wide, deep, color, .{ 0, 0 }, .{ wide / 140.8, to.sub(from).length() / 140.8 });
}

fn stair(s: *Bars, x: f32, z: f32, low: f32, high: f32, steps: usize) void {
    for (sides) |k| {
        const side = x + 0.33 * k;
        beam(s, v(side, low, z), v(side, high, z), 0.066, 0.068, rail);
        // The gate has two fixed flange heights. Cylindrical vessels take
        // their brackets on the straight wall, below the dished head.
        const ties = if (z < 0) [2]f32{ 2.79, 4.99 } else [2]f32{ low + 1.1, high - 0.57 };
        const seat = if (z < 0) @as(f32, -0.81) else z - 0.41;
        for (ties) |y| beam(s, v(side, y, z), v(side, y, seat), 0.063, 0.069, rib);
    }
    for (0..steps) |i| {
        const y = low + (high - low) * (f(i) + 0.5) / f(steps);
        beam(s, v(x - 0.33, y, z), v(x + 0.33, y, z), 0.055, 0.047, iron);
    }
}

fn hoop(s: *Bars, x: f32, z: f32, y: f32, radius: f32, count: usize, color: [4]u8) void {
    const r = radius / @cos(std.math.pi / f(count));
    for (0..count) |i| {
        const a = f(i) * std.math.tau / f(count);
        const b = f(i + 1) * std.math.tau / f(count);
        beam(s, v(x + r * @cos(a), y, z + r * @sin(a)), v(x + r * @cos(b), y, z + r * @sin(b)), 0.075, 0.09, color);
    }
}

fn crown(s: *Bars, high: bool) void {
    // Frond stubs spiral around the last metre of the trunk. Use the bark
    // slot so foliage alpha testing never punches through the cut ends.
    for (0..if (high) @as(usize, 16) else 9) |i| {
        const turn = f(i) * 2.39996;
        const dir = v(@cos(turn), 0, @sin(turn));
        const y = 6.76 + 0.041 * f(i);
        const t = y / 7.4;
        const bend = @sin(std.math.pi * t);
        const base = v(0.85 * t + 0.44 * bend, y, 0.32 * bend - 0.142 * t);
        const end = base.add(dir.scale(0.34 + 0.07 * @cos(turn * 3))).add(v(0, 0.32, 0));
        beam(s, base, end, 0.145, 0.092, if (i % 3 == 0) .{ 96, 75, 43, 255 } else .{ 125, 102, 66, 255 });
    }
    for (0..if (high) @as(usize, 10) else 6) |i| {
        const turn = f(i) * 2.4;
        const base = v(0.046, 0.26 + 0.11 * @cos(turn), -0.02);
        beam(s, base, v(0.38 * @cos(turn), 0.025, 0.38 * @sin(turn)), 0.106, 0.098, .{ 72, 54, 39, 255 });
    }
}

fn fittings(s: *Bars, item: Kind, high: bool) void {
    switch (item) {
        .palm => crown(s, high),
        .crust_a, .crust_b => unreachable,
        .cooling => {
            // Safety cages over the three rotor wells and kick rails behind the louvres.
            for ([_]f32{ -10, 0, 10 }) |x| {
                for (0..7) |i| {
                    const z = (f(i) - 3) * 0.85;
                    const span = @sqrt(3.42 * 3.42 - z * z);
                    beam(s, v(x - span, 10.13, z), v(x + span, 10.13, z), 0.048, 0.052, iron);
                    if (high) beam(s, v(x + z, 10.16, -span), v(x + z, 10.16, span), 0.05, 0.046, rib);
                }
            }
            for (sides) |k| {
                beam(s, v(-15, 8.16, 5.5 * k), v(15, 8.16, 5.5 * k), 0.042, 0.042, rail);
                for (0..6) |i| {
                    const x = f(i) * 5 - 12.5;
                    beam(s, v(x, 1.2, 5.34 * k), v(x, 4.54, 5.34 * k), 0.126, 0.14, rib);
                }
            }
        },
        .dome => {
            // Radial standing seams follow the spun aluminium shell.
            for (0..if (high) @as(usize, 10) else 6) |i| {
                const angle = std.math.tau * (f(i) + 0.5) / (if (high) @as(f32, 10) else 6);
                const out = v(@cos(angle), 0, @sin(angle));
                const steps: usize = if (high) 8 else 7;
                for (0..steps) |j| {
                    const a = 1.32 * f(j) / f(steps);
                    const b = 1.32 * f(j + 1) / f(steps);
                    const from = out.scale(@cos(a) * 7.425).add(v(0, 1.25 + @sin(a) * 7.425, 0));
                    const to = out.scale(@cos(b) * 7.425).add(v(0, 1.25 + @sin(b) * 7.425, 0));
                    if (@abs(to.x) > 1.84 or to.z < 0) beam(s, from, to, 0.044, 0.055, zinc);
                }
            }
        },
        .well => {
            for (sides) |k| beam(s, v(-1.74, 0.30, k * 0.64), v(-1.74, 1.12, k * 0.64), 0.17, 0.17, iron);
            const count: usize = if (high) 8 else 5;
            for ([_]f32{ 0.53, 1.54, 2.40 }, 0..) |y, row| {
                for (0..count) |i| {
                    const a = std.math.tau * f(i) / f(count);
                    const radius: f32 = if (row == 0) 0.61 else 0.465;
                    const x = @cos(a) * radius;
                    const z = @sin(a) * radius;
                    beam(s, v(x, y - 0.035, z), v(x, y + 0.093, z), 0.075, 0.075, iron);
                }
            }
            if (high) for (sides) |k| {
                for (0..6) |i| {
                    const a = std.math.tau * f(i) / 6.0;
                    const y = 1.9 + 0.30 * @sin(a);
                    const z = 0.30 * @cos(a);
                    beam(s, v(k * 1.47, y, z), v(k * 1.575, y, z), 0.066, 0.066, iron);
                }
            };
        },
        .silencer => {
            for (sides) |k| {
                hoop(s, k * 1.55, 0, 5.44, 1.45, if (high) 12 else 10, iron);
                if (high) stair(s, k * 1.55, 1.73, 0.35, 5.8, 11);
            }
        },
        .separators => {
            hoop(s, -2.5, 0, 6.84, 1.55, 16, rib);
            hoop(s, 2.0, 0, 2.45, 1.25, 14, iron);
            stair(s, 2.0, 1.54, 0.30, 6.45, 15);
            if (high) {
                hoop(s, -2.5, 0, 1.42, 1.55, 16, iron);
                hoop(s, 2.0, 0, 5.72, 1.25, 14, zinc);
            }
        },
        .pipe_gate => {
            for (sides) |k| {
                const x = k * 5.4;
                const count: usize = if (high) 8 else 5;
                for ([_]f32{ 2.7, 4.9 }) |y| {
                    for (sides) |c| {
                        for (0..count) |i| {
                            const a = std.math.tau * f(i) / f(count);
                            const px = x + 0.477 * @cos(a);
                            const pz = c * 0.6 + 0.477 * @sin(a);
                            beam(s, v(px, y - 0.039, pz), v(px, y + 0.223, pz), 0.055, 0.055, iron);
                        }
                    }
                }
                if (high) stair(s, x, -1.30, 0.60, 5.33, 12);
            }
        },
        .pipe_run => {
            for ([_]f32{ -4.6, 0, 4.6 }) |x| {
                for (sides) |k| {
                    const z = k * 0.6;
                    for (sides) |d| {
                        const at = z + d * 0.44;
                        beam(s, v(x, 1.0, at), v(x, if (high) 1.76 else 1.96, at), 0.065, 0.058, iron);
                        if (high) beam(s, v(x, 1.74, at), v(x, 1.96, z + d * 0.18), 0.074, 0.058, iron);
                    }
                    const half: f32 = if (high) 0.18 else 0.44;
                    beam(s, v(x, 1.96, z - half), v(x, 1.96, z + half), 0.073, 0.058, rib);
                }
            }
        },
        .pipe_turn => {
            for (sides) |k| {
                const x = -0.879 + k * 0.424;
                const z = 0.879 - k * 0.424;
                for (sides) |d| {
                    const a = v(x + d * 0.32, 1.05, z - d * 0.32);
                    const b = v(a.x, 1.77, a.z);
                    beam(s, a, b, 0.067, 0.078, rib);
                    if (high) beam(s, b, v(x, 2.0, z), 0.071, 0.082, iron);
                }
            }
        },
        .cableway => {
            // The lower bays transfer the rope tension into four concrete anchors.
            for ([_][2]f32{ .{ -88, 36 }, .{ -46, 31.9 }, .{ 0, 0 }, .{ 54, -20.5 }, .{ 112, -33.8 } }) |p| {
                const z = p[0];
                const y = p[1];
                for (sides) |k| {
                    for (sides) |m| {
                        beam(s, v(k * 1.27, y + 0.12, z + 1.27 * m), v(k * 1.27, y + 0.64, z + 1.27 * m), 0.31, 0.31, iron);
                    }
                    beam(s, v(k * 1.26, y + 0.38, z - 1.26), v(k * 1.12, y + 2.04, z + 1.12), 0.105, 0.103, oxide);
                    beam(s, v(k * 1.26, y + 0.38, z + 1.26), v(k * 1.12, y + 2.04, z - 1.12), 0.105, 0.103, oxide);
                    if (high) {
                        beam(s, v(k * 0.53, y + 10, z), v(k * 2.24, y + 12.66, z), 0.12, 0.13, iron);
                        for (0..9) |j| {
                            const t = f(j) / 9;
                            const r = 1.12 - t * 0.75;
                            beam(s, v(-r, y + 2 + t * 10, z + k * r), v(r, y + 2 + t * 10, z + k * r), 0.086, 0.088, oxide);
                        }
                    }
                }
            }
        },
    }
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount < 1) return;
    const item = kind(file) orelse return;
    if (item == .crust_a or item == .crust_b) return @import("stonedetail.zig").refine(model, file, detail);
    var used: usize = 0;
    for (model.meshes[0..@intCast(model.meshCount)]) |part| used += @intCast(part.triangleCount);
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    var bars = Bars.begin(part, (cap -| used) / 12) orelse return;
    fittings(&bars, item, detail == 2);
    bars.finish();
}
