//! Close-view hardware in the local metre axes of the Islands kit. These
//! dimensions follow village.py, street.py, detail.py and refit.py. Build
//! once into the existing opaque material, after the common window pass.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const V = math.Vec3;
const Bars = @import("meshext.zig").Bars;
const finish = @import("finish.zig");
const Color = [4]u8;
const iron: Color = .{ 60, 65, 65, finish.alpha(.metal) };
const zinc: Color = .{ 159, 165, 160, finish.alpha(.metal) };
const enamel: Color = .{ 216, 215, 198, finish.alpha(.painted_metal) };
const blue: Color = .{ 30, 64, 100, finish.alpha(.painted_metal) };
const green: Color = .{ 48, 78, 63, finish.alpha(.painted_metal) };
const rock: Color = .{ 194, 184, 163, finish.alpha(.stone) };
const joint: Color = .{ 140, 131, 116, finish.alpha(.stone) };
const wood: Color = .{ 118, 79, 45, finish.alpha(.wood) };
const fibre: Color = .{ 185, 155, 99, 255 };
const twig: Color = .{ 101, 83, 57, 255 };
const stem: Color = .{ 78, 103, 42, 255 };
const sides = [_]f32{ -1, 1 };

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

fn polar(a: f32, r: f32, y: f32) V {
    return v(@cos(a) * r, y, @sin(a) * r);
}

fn bay(face: usize, along: f32, y: f32, d: f32) V {
    return switch (face % 4) {
        0 => v(along, y, d),
        1 => v(d, y, -along),
        2 => v(-along, y, -d),
        else => v(-d, y, along),
    };
}

const Piece = enum {
    ac,
    awning,
    pipes,
    tank,
    solar,
    wire,
    boathouse,
    light,
    windmill,
    cube1,
    cube1b,
    cube1c,
    cube1p,
    cube2,
    cube2b,
    cube2c,
    cube3,
    dome1,
    dome2,
    chair,
    kafe,
    taverna,
    lamp,
    parasol,
    bollard,
    crates,
    parapet,
    block,
    haystack,
    rope,
    geranium,
    basil,
    bougain,
};

const Kit = struct {
    bars: Bars,
    high: bool,

    fn beam(self: *Kit, a: V, b: V, w: f32, d: f32, c: Color) void {
        // Reserved white texel on the trim chart, clear of the glazing.
        self.bars.bar(a, b, w, d, c, .{ 2029.0 / 2048.0, 1005.0 / 1280.0 });
    }

    fn rod(self: *Kit, a: V, b: V, w: f32, c: Color) void {
        self.beam(a, b, w, w, c);
    }

    fn service(self: *Kit, item: Piece) void {
        switch (item) {
            .ac => {
                for ([_]f32{ 0.46, 2.08 }) |y| self.beam(v(0.30, y, 0), v(0.30, y, 0.064), 0.072, 0.039, zinc);
                const count: usize = if (self.high) 7 else 3;
                for (0..count) |j| {
                    const y = 2.42 + 0.44 * f(j + 1) / f(count + 1);
                    self.beam(v(-0.37, y, 0.37), v(0.09, y, 0.37), 0.019, 0.011, enamel);
                }
                if (self.high) for ([_]f32{ -0.35, 0.07 }) |x| self.beam(v(x, 2.41, 0.365), v(x, 2.87, 0.365), 0.016, 0.028, zinc);
            },
            .pipes => {
                for ([_]f32{ 0.34, 2.99 }) |y| self.beam(v(0, y, 0), v(0, y, 0.18), 0.142, 0.042, zinc);
                for ([_]f32{ 0.44, 2.56 }) |y| self.beam(v(0.47, y, 0), v(0.47, y, 0.074), 0.091, 0.042, iron);
                self.rod(v(0.47, 1.75, 0.04), v(0.47, 1.64, 0.112), 0.044, zinc);
                self.rod(v(0.47, 1.64, 0.112), v(0.47, 1.60, 0.112), 0.061, iron);
                self.rod(v(0.47, 1.03, 0.04), v(0.47, 1.13, 0.092), 0.043, zinc);
                if (self.high) {
                    self.beam(v(0.69, 2.72, 0), v(0.69, 2.72, 0.076), 0.042, 0.074, zinc);
                    self.beam(v(1.31, 2.72, 0), v(1.31, 2.72, 0.076), 0.042, 0.074, zinc);
                    self.beam(v(0.31, 1.57, 0.176), v(0.635, 1.57, 0.176), 0.066, 0.025, iron);
                    self.beam(v(0, 1.62, 0), v(0, 1.62, 0.18), 0.142, 0.042, zinc);
                }
            },
            .wire => {
                self.rod(v(0, 2.93, 0.12), v(0, 2.924, 0.174), 0.046, iron);
                self.rod(v(0, 2.845, 0.20), v(0.065, 2.865, 0.215), 0.018, iron);
                self.rod(v(0.065, 2.865, 0.215), v(0.072, 2.816, 0.23), 0.018, iron);
                self.beam(v(0, 2.814, 0.21), v(0, 2.85, 0.21), 0.075, 0.076, zinc);
                for (sides) |s| {
                    self.beam(v(2.10 * s, 3.12, 0.20), v(2.16 * s, 3.12, 0.20), 0.078, 0.069, enamel);
                    self.beam(v(2.10 * s, 3.25, 0.12), v(2.16 * s, 3.25, 0.12), 0.078, 0.069, enamel);
                    if (self.high) {
                        self.rod(v(2.15 * s, 3.01, 0.015), v(2.08 * s, 3.11, 0.20), 0.034, iron);
                        self.rod(v(0.08 * s, 2.52, 0.31), v(0.10 * s, 2.68, 0.33), 0.014, iron);
                    }
                }
            },
            .tank => {
                for (sides) |s| {
                    const x = 0.36 * s;
                    for (sides) |t| self.beam(v(x, 0.642, 0.356 * t), v(x, 0.855, 0.328 * t), 0.105, 0.115, zinc);
                    self.beam(v(x, 0.701, -0.36), v(x, 0.701, 0.36), 0.115, 0.107, iron);
                }
                self.beam(v(-0.90, 0.052, -0.55), v(-0.90, 0.164, -0.55), 0.095, 0.095, zinc);
                self.beam(v(0.82, 0.002, -0.10), v(0.82, 0.104, -0.10), 0.124, 0.124, iron);
                self.rod(v(0.82, 0.92, -0.10), v(0.82, 0.77, -0.10), 0.075, zinc);
                if (self.high) {
                    for (sides) |s| {
                        self.rod(v(-0.5, 0.07, 0.374 * s), v(0.44, 0.60, 0.341 * s), 0.033, iron);
                        for (sides) |t| self.beam(v(0.50 * t, 0.002, 0.38 * s), v(0.5 * t, 0.044, 0.38 * s), 0.116, 0.104, zinc);
                    }
                    self.rod(v(-0.92, 0.08, -0.54), v(-0.90, 0.50, -0.55), 0.058, iron);
                }
            },
            .solar => {
                for (sides) |s| {
                    const x = s * 0.964;
                    self.rod(v(0.953 * s, 2.17, -0.44), v(1.034 * s, 2.17, -0.44), 0.102, zinc);
                    self.rod(v(1.024 * s, 2.17, -0.44), v(1.024 * s, 1.92, -0.343), 0.046, iron);
                    self.rod(v(1.024 * s, 1.92, -0.343), v(x, 1.76, -0.268), 0.046, iron);
                    self.rod(v(x, 1.76, -0.268), v(0.82 * s, 1.737, -0.269), 0.048, zinc);
                }
                if (self.high) for (sides) |s| {
                    for (0..8) |j| {
                        const a = std.math.pi * f(j) / 4;
                        const b = std.math.pi * f(j + 1) / 4;
                        const x = 0.884 * s;
                        self.beam(v(x, 2.17 + 0.3 * @cos(a), -0.44 + 0.30 * @sin(a)), v(x, 2.17 + 0.30 * @cos(b), -0.44 + 0.30 * @sin(b)), 0.044, 0.029, zinc);
                    }
                };
            },
            .awning => {
                for (sides) |s| {
                    self.beam(v(0.749 * s, 2.57, 0.053), v(0.749 * s, 2.695, 0.053), 0.065, 0.106, zinc);
                    self.beam(v(0.75 * s, 2.639, 0.07), v(0.797 * s, 2.639, 0.07), 0.076, 0.075, iron);
                }
                if (self.high) {
                    for (sides) |s| self.rod(v(0.466 * s, 2.60, 0.05), v(0.444 * s, 2.209, 0.943), 0.017, zinc);
                    self.rod(v(0.763, 2.61, 0.057), v(0.763, 2.367, 0.068), 0.015, iron);
                }
            },
            else => unreachable,
        }
    }

    fn door(self: *Kit, side: usize, cx: f32, h: f32) void {
        // The upper opening is a full terrace door. Put a short guard on
        // the deepened stone slab. Keep the ground threshold unobstructed.
        if (h > 1) {
            self.beam(bay(side, cx - 0.62, h + 0.82, 2.34), bay(side, cx + 0.62, h + 0.82, 2.34), 0.049, 0.048, green);
            self.beam(bay(side, cx - 0.605, h + 0.118, 2.34), bay(side, cx + 0.605, h + 0.118, 2.34), 0.028, 0.034, green);
            for (sides) |s| {
                self.rod(bay(side, cx + 0.59 * s, h + 0.82, 2.34), bay(side, cx + 0.59 * s, h + 0.82, 2.115), 0.044, green);
                self.rod(bay(side, cx + 0.59 * s, h - 0.019, 2.34), bay(side, cx + 0.59 * s, h + 0.82, 2.34), 0.045, green);
            }
            const count: usize = if (self.high) 7 else 4;
            for (0..count) |j| {
                const u = cx - 0.59 + 1.18 * f(j + 1) / f(count + 1);
                self.rod(bay(side, u, h + 0.11, 2.34), bay(side, u, h + 0.82, 2.34), 0.019, green);
            }
        }
        if (self.high) {
            const depth: f32 = 1.936;
            for ([_]f32{ 0.28, 1.68 }) |dy| self.beam(bay(side, cx - 0.47, h + dy, depth), bay(side, cx - 0.272, h + dy, depth), 0.021, 0.04, iron);
        }
    }

    fn house(self: *Kit, item: Piece) void {
        const spin: usize = switch (item) {
            .cube1b, .cube1p, .cube2b => 1,
            .cube1c, .cube2c => 2,
            .cube3 => 3,
            else => 0,
        };
        const floors: usize = switch (item) {
            .cube2, .cube2b, .cube2c, .dome2 => 2,
            .cube3 => 3,
            else => 1,
        };
        for (0..floors) |floor| {
            const h = f(floor) * 3.3;
            const front = floor + spin;
            self.door(front, -0.8132, if (floor > 0) h + 0.14 else 0);
            self.door(front + 2, 0.8132, if (floor > 0) h + 0.14 else 0);
            for ([_]f32{ 1.1128, 0, -1.1556 }, 0..) |cx, i| {
                for (sides) |s| {
                    const u = cx + 0.481 * s;
                    for ([_]f32{ 1.243, 1.984 }) |y| {
                        self.rod(bay(front + i, u, y + h, 2.131), bay(front + i, u, y + h, 2.219), 0.042, iron);
                        if (self.high) self.beam(bay(front + i, u, y + h, 2.211), bay(front + i, u + 0.077 * s, y + h, 2.226), 0.017, 0.032, iron);
                    }
                }
            }
        }
        if (item == .cube1p) {
            for (sides) |s| for ([_]f32{ 1.86, -0.20 }) |z| {
                self.beam(v(1.86 * s, 3.32, z), v(1.86 * s, 3.44, z), 0.293, 0.293, rock);
                self.beam(v(1.86 * s, 3.433, z), v(1.86 * s, 3.492, z), 0.178, 0.178, iron);
                self.rod(v(1.86 * s, 5.15, z), v(1.53 * s, 5.57, z), 0.072, wood);
            };
            self.rod(v(-1.79, 5.59, 1.90), v(-1.53, 5.76, 1.93), 0.034, twig);
            self.rod(v(-1.53, 5.76, 1.93), v(-1.09, 5.762, 1.75), 0.026, twig);
        }
        if (item == .cube2c) {
            const clay: Color = .{ 166, 91, 61, 255 };
            self.beam(v(1.39, 6.72, -1.84), v(1.88, 6.72, -1.84), 0.375, 0.267, clay);
            self.beam(v(1.37, 6.85, -1.84), v(1.90, 6.85, -1.84), 0.409, 0.053, clay);
            self.beam(v(1.41, 6.881, -1.84), v(1.86, 6.881, -1.84), 0.336, 0.018, twig);
        }
        if (item == .dome1 or item == .dome2) {
            const h = f(floors) * 3.3 + 1.112;
            for (sides) |s| for (0..8) |j| {
                const a = std.math.pi * f(j) / 4;
                const b = std.math.pi * f(j + 1) / 4;
                self.rod(v(1.351 * s, h + 0.20 * @sin(a), 0.21 * @cos(a)), v(1.351 * s, h + 0.20 * @sin(b), 0.21 * @cos(b)), 0.058, enamel);
            };
        }
    }

    fn coast(self: *Kit, item: Piece) void {
        switch (item) {
            .boathouse => {
                self.beam(v(-1.26, 2.327, 4.244), v(1.26, 2.327, 4.244), 0.123, 0.061, zinc);
                for (sides) |s| {
                    self.beam(v(1.211 * s, 0.036, 4.232), v(1.211 * s, 2.32, 4.232), 0.064, 0.127, iron);
                    self.beam(v(0.039 * s, 1.31, 4.156), v(0.039 * s, 1.54, 4.156), 0.024, 0.063, zinc);
                    for ([_]f32{ 0.29, 0.91 }) |x| {
                        self.rod(v(x * s, 2.128, 4.10), v(x * s, 2.344, 4.235), 0.043, iron);
                        self.beam(v(x * s, 2.326, 4.276), v(x * s, 2.327, 4.347), 0.083, 0.086, iron);
                    }
                    if (self.high) for (0..6) |j| {
                        const a = std.math.pi * f(j) / 12;
                        const b = std.math.pi * f(j + 1) / 12;
                        self.rod(v(1.247 * s * @cos(a), 2.35 + 1.05 * @sin(a), 4.367), v(1.247 * s * @cos(b), 2.35 + 1.05 * @sin(b), 4.367), 0.038, blue);
                    };
                }
            },
            .light => {
                for (0..8) |j| {
                    const a = std.math.pi * (f(j) + 0.5) / 4;
                    const b = std.math.pi * (f(j) + 1.5) / 4;
                    self.rod(polar(a, 0.671, 5.23), polar(b, 0.671, 5.23), 0.031, blue);
                    if (self.high) self.rod(polar(a, 0.674, 4.72), polar(b, 0.674, 4.72), 0.023, zinc);
                }
            },
            .windmill => {
                const hub = v(0, 7.4, 3.685);
                for (0..8) |j| {
                    const a = std.math.pi * (f(j) + 0.5) / 4;
                    const u = v(@sin(a), 0, @cos(a)); // planar axes in the rotor, Y up
                    const axis = v(u.x, u.z, 0);
                    const cross = v(u.z, -u.x, 0);
                    const tack = hub.add(axis.scale(1.65)).add(cross.scale(0.62));
                    const tip = hub.add(axis.scale(4.5)).add(cross.scale(1.38));
                    self.rod(hub.add(axis.scale(0.33)), tack, 0.026, fibre);
                    self.rod(hub.add(axis.scale(1.45)), tack, 0.036, wood);
                    self.rod(hub.add(axis.scale(4.72)), tip, 0.043, wood);
                    if (self.high) {
                        self.rod(hub.add(v(0, 0, 0.10)), tip, 0.015, fibre);
                        self.rod(tip, hub.add(axis.scale(4.95)), 0.024, wood);
                    }
                }
            },
            .block => for (0..4) |side| {
                for ([_]f32{ -1.271, 0.407, 1.43 }) |x| {
                    if (!self.high and x > 1) continue;
                    self.beam(bay(side, x, -0.015, 2.172), bay(side, x, -0.015, 2.238), 0.016, 0.036, joint);
                    if (self.high) self.rod(bay(side, x, -0.209, 2.238), bay(side, x, -0.032, 2.238), 0.015, joint);
                }
            },
            .parapet => for ([_]f32{ -1.62, -0.50, 0.36, 1.45 }) |x| self.beam(v(x, 0.948, -0.216), v(x, 0.948, 0.216), 0.016, 0.009, joint),
            .bollard => for (sides) |s| {
                for (sides) |t| {
                    const x = 0.235 * s;
                    const z = 0.154 * t;
                    self.beam(v(x, 0.106, z), v(x, 0.119, z), 0.066, 0.065, zinc);
                    self.rod(v(x, 0.114, z), v(x, 0.143, z), 0.041, iron);
                }
            },
            .crates => {
                // Upper green slat, two degrees off the pallet.
                for (sides) |s| for (sides) |t| {
                    const x = -0.24 + 0.259 * s;
                    const z = 0.10 + 0.245 * t - 0.009 * s;
                    for ([_]f32{ 0.452, 0.507 }) |y| self.rod(v(x, y, z - 0.013 * t), v(x, y, z + 0.009 * t), 0.016, iron);
                };
            },
            .rope => {
                for (0..7) |j| {
                    const a = f(j) * 0.8976;
                    const root = v(0.155, 0.045 + 0.024 * @sin(a), 0.37 + 0.024 * @cos(a));
                    self.rod(root, root.add(v(-0.061 + 0.024 * @sin(a), -0.011 + 0.01 * @sin(a), 0.019 * @cos(a))), 0.009, fibre);
                }
            },
            .haystack => for (0..(if (self.high) @as(usize, 11) else 6)) |j| {
                const a = f(j) * 2.40;
                self.rod(polar(a, 0.159, 1.465), polar(a + 0.32, 0.061, 1.74 + 0.055 * @sin(a)).add(v(0.102, 0, 0)), 0.027, fibre);
            },
            else => unreachable,
        }
    }

    fn street(self: *Kit, item: Piece) void {
        switch (item) {
            .chair => {
                for (sides) |s| for (sides) |t| {
                    self.rod(v(0.191 * s, 0.255, 0.189 * t), v(0.221 * s, 0.255, 0.189 * t), 0.018, wood);
                    self.rod(v(0.19 * s, 0.175, 0.19 * t), v(0.19 * s, 0.175, 0.219 * t), 0.018, wood);
                };
                if (self.high) for (sides) |s| for (sides) |t| {
                    self.rod(v(0, 0.504, 0.015), v(0.17 * s, 0.502, 0.015 + 0.16 * t), 0.007, fibre);
                };
            },
            .kafe, .taverna => {
                const cafe = item == .kafe;
                if (cafe) {
                    for (sides) |s| {
                        self.rod(v(-0.34, 0.772, 0.343 * s), v(0.34, 0.772, 0.343 * s), 0.014, green);
                        self.rod(v(0.343 * s, 0.772, -0.34), v(0.343 * s, 0.772, 0.34), 0.014, green);
                        for (sides) |t| self.rod(v(0.25 * t, 0.477, 0.25 * s), v(0.084 * t, 0.713, 0.25 * s), 0.022, green);
                    }
                }
                if (!cafe or self.high) {
                    const h: f32 = if (cafe) 0.853 else 0.825;
                    for (sides) |s| {
                        const x: f32 = if (cafe) (if (s > 0) 0.24 else -0.27) else (if (s > 0) 0.17 else -0.16);
                        const z: f32 = if (cafe) (if (s > 0) -0.18 else 0.22) else (if (s > 0) 0.18 else 0.12);
                        const centre = v(x, h, z);
                        if (cafe) {
                            self.rod(centre.add(v(0.03, -0.013, 0)), centre.add(v(0.052, -0.012, 0)), 0.008, enamel);
                            self.rod(centre.add(v(0.052, -0.012, 0)), centre.add(v(0.05, -0.036, 0)), 0.008, enamel);
                            self.rod(centre.add(v(0.05, -0.036, 0)), centre.add(v(0.027, -0.043, 0)), 0.008, enamel);
                        } else for (0..6) |j| {
                            const a = std.math.pi * f(j) / 3;
                            const b = std.math.pi * f(j + 1) / 3;
                            self.rod(centre.add(polar(a, 0.032, 0)), centre.add(polar(b, 0.032, 0)), 0.005, enamel);
                        }
                    }
                }
            },
            .lamp => {
                self.beam(v(0, 0.55, 0), v(0, 0.596, 0), 0.210, 0.210, iron);
                for (0..6) |j| {
                    const a = std.math.pi * f(j) / 3;
                    const b = std.math.pi * f(j + 1) / 3;
                    self.rod(polar(a, 0.131, 2.615).add(v(0, 0, 0.25)), polar(b, 0.131, 2.615).add(v(0, 0, 0.25)), 0.012, iron);
                    if (self.high) self.rod(polar(a, 0.112, 2.461).add(v(0, 0, 0.25)), polar(a, 0.151, 2.735).add(v(0, 0, 0.25)), 0.013, iron);
                }
            },
            .parasol => {
                for (0..8) |j| {
                    const a = std.math.pi * f(j) / 4;
                    self.rod(polar(a, 0.79, 2.44), polar(a, 1.354, 2.061), 0.018, wood);
                    if (self.high) self.rod(polar(a, 0.79, 2.44), v(0, 2.583, 0), 0.016, wood);
                }
            },
            .bougain => {
                for ([_][3]f32{ .{ -1.01, 1.752, 0.126 }, .{ -1.36, 1.668, 0.102 }, .{ -1.78, 2.693, 0.129 }, .{ 0.88, 2.804, 0.118 } }) |pt| {
                    const a = v(pt[0], pt[1], pt[2]);
                    self.rod(a, a.add(v(0, 0, -pt[2])), 0.024, zinc);
                    self.rod(a, a.add(v(0.135, 0.125, 0.014)), 0.019, twig);
                    self.rod(a, a.add(v(-0.052, 0.15, 0.005)), 0.017, twig);
                }
            },
            .basil, .geranium => {
                const basil = item == .basil;
                const base: f32 = if (basil) 0.538 else 0.632;
                for (0..5) |j| {
                    const a = 2 * std.math.pi * f(j) / 5;
                    const mid = polar(a, 0.068, base + 0.105);
                    self.rod(polar(a, 0.032, base - 0.02), mid, 0.012, stem);
                    for (sides) |s| self.rod(mid, polar(a + 0.448 * s, if (basil) 0.195 else 0.151, base + 0.187 + 0.027 * s), 0.009, stem);
                }
            },
            else => unreachable,
        }
    }
};

pub fn refine(model: rl.Model, listed: []const u8, detail: u8, cap: usize) void {
    if (detail == 0 or model.meshCount <= 0 or !std.mem.startsWith(u8, listed, "islands/") or !std.mem.endsWith(u8, listed, ".glb")) return;
    const item = std.meta.stringToEnum(Piece, listed["islands/".len .. listed.len - 4]) orelse return;
    var remaining = cap;
    for (model.meshes[0..@intCast(model.meshCount)]) |part| remaining -|= @intCast(part.triangleCount);
    const max_bars: usize = switch (item) {
        .cube3 => 120,
        .cube2, .cube2b, .cube2c, .dome2 => 98,
        .cube1, .cube1b, .cube1c, .cube1p, .dome1, .windmill => 48,
        .solar, .boathouse, .block => 26,
        else => 18,
    };
    var kit = Kit{ .bars = Bars.begin(@ptrCast(model.meshes), @min(max_bars, remaining / 12)) orelse return, .high = detail >= 2 };
    switch (item) {
        .ac, .awning, .pipes, .tank, .solar, .wire => kit.service(item),
        .cube1, .cube1b, .cube1c, .cube1p, .cube2, .cube2b, .cube2c, .cube3, .dome1, .dome2 => kit.house(item),
        .boathouse, .light, .windmill, .block, .parapet, .bollard, .crates, .rope, .haystack => kit.coast(item),
        .chair, .kafe, .taverna, .lamp, .parasol, .bougain, .basil, .geranium => kit.street(item),
    }
    kit.bars.finish();
}
