//! Near-view fittings in the local metre axes of the Blender combat kits.
//! Dimensions refer to the original members, never to their screen-space
//! bounding boxes. The Low mesh, authored collision and LODs are unchanged.
const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const v = math.vec;
const Vec3 = math.Vec3;
const Bars = @import("meshext.zig").Bars;
const finish = @import("finish.zig");
const site = @import("constructiondetail.zig");

const Color = [4]u8;
const steel: Color = .{ 152, 157, 153, finish.alpha(.metal) };
const iron: Color = .{ 64, 65, 61, finish.alpha(.metal) };
const zinc: Color = .{ 196, 194, 179, finish.alpha(.metal) };
const ochre: Color = .{ 205, 138, 34, finish.alpha(.painted_metal) };
const red: Color = .{ 129, 64, 42, finish.alpha(.rust) };
const walnut: Color = .{ 192, 174, 152, finish.alpha(.wood) };
const oak: Color = .{ 252, 238, 213, finish.alpha(.wood) };
const sides = [_]f32{ -1, 1 };

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

const Site = enum { construction, forest, frontier, alpine };
const Shop = struct {
    bars: Bars,
    kit: Site,
    high: bool,

    fn bar(self: *Shop, a: Vec3, b: Vec3, w: f32, d: f32, c: Color) void {
        // Neutral portions of the mapped swatches. Layer codes are assigned
        // after tint + AO, so a ferrule never inherits its timber's finish.
        const uv: [2]f32 = switch (self.kit) {
            .construction => .{ 0.875, 0.97656 },
            .forest => .{ 0.013, 0.967 },
            .frontier => .{ 0.861, 0.913 },
            .alpine => .{ 0.4, 0.44 },
        };
        self.bars.bar(a, b, w, d, c, uv);
    }

    fn block(self: *Shop, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32, c: Color) void {
        self.bar(v(x, y - h * 0.5, z), v(x, y + h * 0.5, z), w, d, c);
    }

    fn timber(self: *Shop, a: Vec3, b: Vec3, w: f32, d: f32, c: Color) void {
        const chart: [4]f32 = switch (self.kit) {
            .forest => .{ 0.012, 0.257, 0.229, 0.274 },
            .frontier => .{ 0.017, 0.011, 0.228, 0.033 },
            .alpine => .{ 0.074, 0.755, 0.754, 0.776 },
            .construction => unreachable,
        };
        const end = chart[0] + (chart[2] - chart[0]) * std.math.clamp(a.distance(b) * 0.42, 0.24, 1);
        self.bars.beam(a, b, w, d, c, .{ chart[0], chart[1] }, .{ end, chart[3] });
    }
};

const Porch = struct {
    file: []const u8,
    x: []const f32,
    z: f32,
    top: f32,
    foot: f32 = 0.2,
};

const porches = [_]Porch{
    .{ .file = "forest/porch.glb", .x = &.{ -4, -1.433, 1.433, 4 }, .z = 3.91, .top = 3.32 },
    .{ .file = "forest/logcabin.glb", .x = &.{ -3.91, -3.36, 2.44, 2.99 }, .z = 3.99, .top = 3.42 },
    .{ .file = "forest/ranger.glb", .x = &.{ -3.3, -1.1, 1.1, 3.3 }, .z = 2.4, .top = 3.32 },
    .{ .file = "forest/washhouse.glb", .x = &.{ -3.9, -3, 0, 3, 3.9 }, .z = 2.5, .top = 3.17 },
    .{ .file = "frontier/house_1.glb", .x = &.{ -4.06, -1.353, 1.353, 4.06 }, .z = 5.26, .top = 2.95 },
    .{ .file = "frontier/house_3.glb", .x = &.{ -4.06, -1.353, 1.353, 4.06 }, .z = 5.31, .top = 3.08 },
    .{ .file = "frontier/house_4.glb", .x = &.{ -1.86, 1.86 }, .z = 5.11, .top = 2.78, .foot = 0.14 },
    .{ .file = "frontier/house_6.glb", .x = &.{ -3.49, 0, 3.49 }, .z = 5.21, .top = 2.82 },
    .{ .file = "frontier/house_7.glb", .x = &.{ -3.46, -1.153, 1.153, 3.46 }, .z = 4.21, .top = 2.92 },
    .{ .file = "frontier/house_8.glb", .x = &.{ -3.39, 0.45, 3.39 }, .z = 3.14, .top = 2.78, .foot = 0.06 },
    .{ .file = "frontier/house_11.glb", .x = &.{ -2.53, 2.53 }, .z = 2.79, .top = 2.38, .foot = 0.1 },
};

fn porch(s: *Shop, p: Porch) void {
    const forest = s.kit == .forest;
    if (forest) s.timber(v(p.x[0] - 0.14, p.top - 0.09, p.z), v(p.x[p.x.len - 1] + 0.14, p.top - 0.09, p.z), 0.16, 0.18, walnut);
    for (p.x, 0..) |x, i| {
        const foot = p.foot + if (forest) @as(f32, 0.08) else @as(f32, 0.18);
        const w: f32 = if (forest) 0.25 else 0.211;
        s.block(x, foot, p.z, w, 0.09, w, iron);
        s.block(x, p.top - 0.21, p.z, w, 0.076, w, iron);
        if (forest) {
            for (sides) |sign| {
                if ((sign < 0 and i == 0) or (sign > 0 and i + 1 == p.x.len)) continue;
                const neighbor = if (sign < 0) p.x[i - 1] else p.x[i + 1];
                const span = @min(@abs(neighbor - x) * 0.43, 0.64);
                s.timber(v(x, p.top - 0.13 - span, p.z), v(x + sign * span, p.top - 0.13, p.z), 0.11, 0.13, oak);
            }
        } else {
            // Turned capitals immediately below the roof's front stringer.
            s.timber(v(x - 0.19, p.top - 0.19, p.z), v(x + 0.19, p.top - 0.19, p.z), 0.249, 0.088, oak);
            s.timber(v(x - 0.145, p.top - 0.26, p.z), v(x + 0.145, p.top - 0.26, p.z), 0.222, 0.064, walnut);
        }
        if (s.high) {
            for ([_]f32{ foot, p.top - 0.21 }) |h| {
                for (sides) |sign| s.block(x + sign * 0.058, h, p.z + w * 0.5, 0.031, 0.031, 0.027, steel);
            }
        }
    }
}

const Fitting = enum {
    tower,
    tower2,
    crane,
    scaffold,
    frame,
    framebay,
    formwork,
    container,
    ibc,
    skip,
    fence,
    hoarding,
    barrier,
    pedbar,
    pipes,
    sign,
    pallet,
    genset,
    chalet,
    pylon,
    barn,
    refuge,
    patrol,
    logcabin,
    cabin,
    washhouse,
    ski_rack,
    snow_bench,
    cordwood,
    base,
    top,
    ski_lookout,
    camp_lookout,
    mine,
    windmill,
    orebin,
    bridge,
    dock,
    bench,
    kiosk,
    tent,
    walltent,
    watertower,
    bank,
    chest,
    fencepost,
    well,
    box,
    crate,
};
const Item = struct {
    file: []const u8,
    kind: Fitting,
};
const items = [_]Item{
    .{ .file = "construction/tower.glb", .kind = .tower },
    .{ .file = "construction/tower2.glb", .kind = .tower2 },
    .{ .file = "construction/crane.glb", .kind = .crane },
    .{ .file = "construction/scaffold.glb", .kind = .scaffold },
    .{ .file = "construction/frame.glb", .kind = .frame },
    .{ .file = "construction/framebay.glb", .kind = .framebay },
    .{ .file = "construction/formwork.glb", .kind = .formwork },
    .{ .file = "construction/box_blue.glb", .kind = .container },
    .{ .file = "construction/box_green.glb", .kind = .container },
    .{ .file = "construction/box_red.glb", .kind = .container },
    .{ .file = "construction/ibc.glb", .kind = .ibc },
    .{ .file = "construction/skip.glb", .kind = .skip },
    .{ .file = "construction/fence.glb", .kind = .fence },
    .{ .file = "construction/hoarding.glb", .kind = .hoarding },
    .{ .file = "construction/barrier.glb", .kind = .barrier },
    .{ .file = "construction/pedbar.glb", .kind = .pedbar },
    .{ .file = "construction/pipes.glb", .kind = .pipes },
    .{ .file = "construction/sign.glb", .kind = .sign },
    .{ .file = "construction/pallet.glb", .kind = .pallet },
    .{ .file = "construction/genset.glb", .kind = .genset },
    .{ .file = "alpine/chalet.glb", .kind = .chalet },
    .{ .file = "alpine/pylon.glb", .kind = .pylon },
    .{ .file = "alpine/barn.glb", .kind = .barn },
    .{ .file = "alpine/refuge.glb", .kind = .refuge },
    .{ .file = "alpine/patrol.glb", .kind = .patrol },
    .{ .file = "alpine/logcabin.glb", .kind = .logcabin },
    .{ .file = "alpine/cabin.glb", .kind = .cabin },
    .{ .file = "alpine/washhouse.glb", .kind = .washhouse },
    .{ .file = "alpine/skirack.glb", .kind = .ski_rack },
    .{ .file = "alpine/bench.glb", .kind = .snow_bench },
    .{ .file = "alpine/cordwood.glb", .kind = .cordwood },
    .{ .file = "alpine/base.glb", .kind = .base },
    .{ .file = "alpine/top.glb", .kind = .top },
    .{ .file = "alpine/lookout.glb", .kind = .ski_lookout },
    .{ .file = "forest/lookout.glb", .kind = .camp_lookout },
    .{ .file = "forest/well.glb", .kind = .well },
    .{ .file = "forest/bridge.glb", .kind = .bridge },
    .{ .file = "forest/dock.glb", .kind = .dock },
    .{ .file = "forest/bench.glb", .kind = .bench },
    .{ .file = "forest/kiosk.glb", .kind = .kiosk },
    .{ .file = "forest/tent.glb", .kind = .tent },
    .{ .file = "forest/walltent.glb", .kind = .walltent },
    .{ .file = "frontier/watertower.glb", .kind = .watertower },
    .{ .file = "frontier/headframe.glb", .kind = .mine },
    .{ .file = "frontier/windmill.glb", .kind = .windmill },
    .{ .file = "frontier/orebin.glb", .kind = .orebin },
    .{ .file = "frontier/box.glb", .kind = .box },
    .{ .file = "frontier/crate.glb", .kind = .crate },
    .{ .file = "frontier/house_0.glb", .kind = .bank },
    .{ .file = "frontier/chest.glb", .kind = .chest },
    .{ .file = "frontier/fence.glb", .kind = .fencepost },
};

fn build(s: *Shop, kind: Fitting) void {
    switch (kind) {
        .tower, .tower2 => {
            const large = kind == .tower;
            const levels: usize = if (large) 4 else 3;
            const count: usize = if (large) 11 else 7;
            const left: f32 = if (large) -13 else -9;
            const z: f32 = if (large) -10.55 else -7.55;
            for (0..count) |i| {
                const x = left + f(i) * 2.6;
                // Screw jack, lower ferrule, pressed couplers at each ledger.
                s.block(x, 0.12, z, 0.19, 0.095, 0.19, iron);
                for (0..levels) |j| {
                    const y = 3.9 + f(j) * 3.6;
                    s.block(x, y - 0.10, z, 0.156, 0.14, 0.154, steel);
                    s.block(x, y + 1.05, z - 0.024, 0.134, 0.12, 0.168, ochre);
                    if (s.high) {
                        s.block(x, y + 0.55, z - 0.024, 0.134, 0.094, 0.168, iron);
                        s.block(x, y - 0.10, z - 0.078, 0.065, 0.069, 0.045, iron);
                        s.block(x, y - 0.10, z + 1.4, 0.15, 0.13, 0.15, steel);
                    }
                }
            }
        },
        .crane => {
            // The exported 900 mm rung spacing needs two intermediate rungs.
            for (0..45) |i| {
                for ([_]f32{ 0.3, 0.6 }) |h| s.block(0.775, 1.6 + 0.9 * f(i) + h, 0, 0.46, 0.035, 0.04, steel);
            }
            for (sides) |x| for (sides) |z| {
                for (sides) |a| for (sides) |b| s.block(x * 3 + a * 0.435, 1.097, z * 3 + b * 0.435, 0.105, 0.115, 0.105, zinc);
                if (s.high) for (0..15) |i| {
                    const h = 1.2 + (41.3 / 15.0) * f(i);
                    s.block(x * 1.28, h, z * 1.28, 0.355, 0.179, 0.355, ochre);
                    s.block(x * 1.28, h, z * 1.459, 0.067, 0.067, 0.043, iron);
                };
            };
        },
        .scaffold => {
            for (sides) |k| {
                const z = 0.679 * k;
                s.bar(v(1.94, 0.22, z), v(-1.94, 1.91, z), 0.046, 0.046, steel);
                for (sides) |j| {
                    const x = 1.94 * j;
                    s.block(x, 2.52, z, 0.097, 0.091, 0.098, iron);
                    s.block(x, 0.095, z, 0.086, 0.065, 0.086, steel);
                    if (s.high) for ([_]f32{ 0.2, 1.93, 3.03 }) |y| s.block(x, y, k * 0.71, 0.044, 0.044, 0.057, iron);
                }
            }
        },
        .frame, .framebay => {
            const single = kind == .framebay;
            const nx: usize = if (single) 2 else 6;
            const nz: usize = if (single) 2 else 4;
            for (0..nx) |i| for (0..nz) |j| {
                const x = if (single) f(i) * 3.68 - 1.84 else f(i) * 4 - 2;
                const z = if (single) f(j) * 3.68 - 1.84 else f(j) * 4 - 2;
                const h: f32 = if (single) 2.94 else 3.38;
                s.block(x, h, z, 0.272, 0.209, 0.275, red);
                for (sides) |k| {
                    s.block(x, h, z + k * 0.144, 0.138, 0.159, 0.03, iron);
                    if (s.high) for (sides) |l| s.block(x, h + l * 0.044, z + k * 0.163, 0.042, 0.039, 0.028, steel);
                }
            };
        },
        .formwork => {
            for (0..4) |i| {
                const x = f(i) - 1.5;
                for ([_]f32{ 0.68, 2.38 }) |y| {
                    s.block(x, y, -0.20, 0.077, 0.074, 0.068, steel);
                    for (sides) |k| {
                        s.block(x + 0.43 * k, y, 0.123, 0.141, 0.156, 0.036, iron);
                        if (s.high) s.block(x + 0.43 * k, y, 0.154, 0.052, 0.062, 0.046, zinc);
                    }
                }
            }
        },
        .container => {
            // Cam keepers, rod guides and hinge leaves on the opening end.
            for (sides) |k| {
                for ([_]f32{ 0.302, 0.753 }) |offset| {
                    const z = k * offset;
                    for ([_]f32{ 0.46, 1.71, 2.36 }) |y| {
                        s.block(3.033, y, z, 0.068, 0.063, 0.143, steel);
                        if (s.high) s.block(3.068, y, z, 0.036, 0.075, 0.073, iron);
                    }
                    s.block(3.031, 2.46, z, 0.073, 0.10, 0.16, iron);
                    s.block(3.047, 1.142, z, 0.075, 0.088, 0.073, zinc);
                }
                for ([_]f32{ 0.374, 1.29, 2.24 }) |y| {
                    s.block(3.03, y, k * 1.036, 0.058, 0.104, 0.244, iron);
                    if (s.high) s.block(3.057, y, k * 1.036, 0.041, 0.139, 0.055, zinc);
                }
            }
        },
        .ibc => {
            for (sides) |k| {
                for ([_]f32{ -0.38, 0, 0.38 }) |x| s.block(x, 0.609, k * 0.47, 0.019, 0.861, 0.021, steel);
                s.block(k * 0.57, 0.609, 0, 0.023, 0.862, 0.021, steel);
                for ([_]f32{ 0.301, 0.596, 0.888 }) |y| {
                    s.block(0, y, k * 0.47, 1.15, 0.018, 0.021, steel);
                    if (s.high) s.block(k * 0.57, y, 0, 0.019, 0.019, 0.947, steel);
                }
            }
            if (s.high) {
                s.block(0.3, 0.352, 0.483, 0.026, 0.083, 0.024, iron);
                s.block(0.3, 0.395, 0.483, 0.124, 0.027, 0.043, red);
            }
        },
        .skip => {
            for (sides) |k| {
                s.block(0, 0.207, k * 0.802, 2.53, 0.098, 0.057, iron);
                for (sides) |a| {
                    s.bar(v(1.225 * a, 0.17, k * 0.802), v(1.696 * a, 1.191, k * 0.802), 0.069, 0.093, ochre);
                    if (s.high) s.block(1.43 * a, 0.78, k * 0.806, 0.202, 0.218, 0.04, red);
                }
            }
        },
        .fence => {
            for (sides) |k| {
                const x = k * 1.72;
                s.bar(v(x, 0.145, -0.373), v(k * 1.949, 0.887, -0.017), 0.034, 0.033, steel);
                for (0..4) |i| s.block(k, 0.431 + 0.457 * f(i), -0.011, 1.85, 0.008, 0.008, steel);
                if (s.high) for (0..10) |i| s.block(k * (0.17 + f(i) * 0.184), 1.11, -0.016, 0.007, 1.727, 0.007, steel);
            }
        },
        .hoarding => {
            for (sides) |k| {
                const x = k * 0.65;
                s.block(x, 1.542, -0.141, 0.172, 0.151, 0.054, iron);
                if (s.high) s.block(x, 1.542, -0.181, 0.05, 0.05, 0.035, steel);
            }
            for ([_]f32{ 0.41, 1.16, 2.15 }) |h| s.block(0, h, -0.115, 3.915, 0.076, 0.049, ochre);
        },
        .barrier, .pedbar => {
            if (kind == .pedbar) {
                for (sides) |k| {
                    s.block(k * 0.8, 0.085, 0, 0.127, 0.08, 0.125, iron);
                    for (sides) |a| s.block(k * 0.876, 0.801, a * 0.028, 0.045, 0.051, 0.017, steel);
                }
            } else {
                for ([_]f32{ -1, 0, 1 }) |x| for ([_]f32{ 0.435, 0.924 }) |h| {
                    s.block(x, h, 0, 0.142, 0.106, 0.185, iron);
                    if (s.high) s.block(x, h, 0, 0.075, 0.158, 0.209, steel);
                };
            }
        },
        .pipes => {
            // Shipping bands run around the stack at both timber bearers.
            for (sides) |k| {
                const z = k * 0.75;
                const belt = [_][2]f32{ .{ -1.687, 0.605 }, .{ -1.602, 0.965 }, .{ -1.019, 1.943 }, .{ -0.775, 2.151 }, .{ -0.564, 2.188 }, .{ 0.564, 2.188 }, .{ 0.775, 2.151 }, .{ 1.019, 1.943 }, .{ 1.602, 0.965 }, .{ 1.687, 0.605 } };
                for (belt[0 .. belt.len - 1], belt[1..]) |a, b| s.bar(v(a[0], a[1], z), v(b[0], b[1], z), 0.061, 0.018, iron);
                for (sides) |a| s.bar(v(1.687 * a, 0.607, z), v(1.657 * a, 0.186, z), 0.038, 0.05, iron);
                if (s.high) s.block(0.12, 2.192, z, 0.147, 0.025, 0.084, steel);
            }
        },
        .sign => {
            for (sides) |k| {
                s.block(0.76 * k, 0.146, -0.05, 0.144, 0.104, 0.155, iron);
                for ([_]f32{ 0.934, 2.041 }) |y| s.block(0.76 * k, y, 0.043, 0.048, 0.048, 0.024, steel);
                if (s.high) s.bar(v(0.76 * k, 0.09, -0.205), v(0.76 * k, 0.611, -0.05), 0.037, 0.039, steel);
            }
        },
        .pallet => {
            // Crimp buckles crossing the blue tension straps and folded
            // corner protectors where the strap would cut into the load.
            for (sides) |a| {
                const x = a * 0.3;
                s.block(x, 1.089, 0.13, 0.094, 0.024, 0.121, steel);
                for (sides) |b| {
                    s.block(x, 1.048, b * 0.448, 0.135, 0.024, 0.095, iron);
                    if (s.high) s.block(x, 1.007, b * 0.466, 0.135, 0.081, 0.021, iron);
                }
            }
        },
        .genset => {
            for (sides) |k| {
                for ([_]f32{ -0.236, 0.447 }) |x| for ([_]f32{ 0.622, 1.229 }) |y| {
                    s.block(x, y, k * 0.49, 0.076, 0.108, 0.026, iron);
                    if (s.high) s.block(x, y, k * 0.506, 0.028, 0.141, 0.024, steel);
                };
                if (s.high) for (0..5) |i| s.block(-0.691, 0.597 + 0.144 * f(i), k * 0.502, 0.569, 0.014, 0.017, ochre);
            }
        },
        else => village(s, kind),
    }
}

// Hinge straps sit on the two door ledges from alpinekit/kit.py. Keep
// the short knuckle against the jamb, with the handle on the latch side.
fn door(s: *Shop, x: f32, y: f32, z: f32, w: f32, h: f32) void {
    for ([_]f32{ 0.16, 0.74 }) |k| {
        const height = y + k * h + 0.065;
        const left = x - 0.5 * w;
        s.block(left + 0.16 * w, height, z + 0.126, w * 0.4, 0.067, 0.04, iron);
        s.block(left, height, z + 0.153, 0.052, 0.148, 0.054, steel);
        if (s.high) for ([_]f32{ 0.115, 0.295 }) |u| s.block(left + w * u, height, z + 0.15, 0.026, 0.027, 0.015, zinc);
    }
    s.block(x + w * 0.273, y + h * 0.501, z + 0.18, 0.054, 0.056, 0.092, iron);
    s.block(x + w * 0.273 - 0.061, y + h * 0.501, z + 0.225, 0.174, 0.039, 0.039, steel);
}

// Metal shoes at the real joints of the tapered trestles. The towers use
// different tapers and cross-brace heights, including the oblong windmill.
fn ties(s: *Shop, start: f32, end: f32, height: f32, width: f32, levels: []const f32, stretch: f32) void {
    for (levels) |y| {
        const r = start + (end - start) * y / height;
        for (sides) |a| for (sides) |b| {
            const x = a * r;
            const z = b * r * stretch;
            s.block(x, y, z, width, 0.129, width, iron);
            if (s.high) {
                s.block(x, y, z + b * width * 0.51, 0.06, 0.06, 0.043, steel);
                s.block(x + a * width * 0.51, y, z, 0.042, 0.06, 0.06, steel);
            }
        };
    }
}

fn village(s: *Shop, kind: Fitting) void {
    switch (kind) {
        .barn => door(s, -0.76, 1.18, 3.72, 1.5, 1.66),
        .refuge => door(s, 0.52, 0.24, 2.85, 1.08, 2.3),
        .patrol => door(s, 1.03, 0.16, 1.94, 0.9, 2.38),
        .logcabin => {
            door(s, 0, 0.14, 3.45, 1.34, 2.28);
            for (sides) |k| {
                s.timber(v(k * 2.45, 3.48, 3.469), v(k * 0.065, 5.762, 3.469), 0.145, 0.133, oak);
                if (s.high) s.timber(v(k * 1.57, 3.54, 3.471), v(k * 0.066, 4.762, 3.471), 0.111, 0.101, walnut);
            }
        },
        .washhouse => {
            for ([_]f32{ -3.15, -1.05, 1.05, 3.15 }) |x| door(s, x, 0.18, 2.02, 0.96, 2.46);
        },
        .cabin => {
            door(s, 0, 0.5, 1.72, 1.34, 2.8);
            s.timber(v(-4.43, 3.14, 4.29), v(4.43, 3.14, 4.29), 0.196, 0.187, oak);
            for ([_]f32{ -4.1, -1.35, 1.35, 4.1 }) |x| {
                s.block(x, 0.433, 4.29, 0.235, 0.134, 0.235, iron);
                s.timber(v(x, 2.517, 4.29), v(x, 3.195, 3.537), 0.128, 0.126, walnut);
                if (s.high) for (sides) |k| s.block(x + k * 0.054, 0.433, 4.416, 0.04, 0.045, 0.032, steel);
            }
        },
        .ski_rack => {
            for (sides) |k| {
                // Rubber fork liners and iron endplates on the A supports.
                for (0..8) |i| s.block(-0.66 + f(i) * 0.19, 1.357, 0.258 * k, 0.086, 0.091, 0.059, iron);
                s.block(k * 0.84, 1.312, 0, 0.139, 0.082, 0.282, steel);
                if (s.high) for (sides) |a| {
                    s.block(k * 0.84, 0.553, a * 0.315, 0.126, 0.109, 0.064, iron);
                    s.block(k * 0.84, 0.553, a * 0.349, 0.046, 0.048, 0.033, zinc);
                };
            }
        },
        .snow_bench => {
            for (sides) |k| {
                const x = k * 0.76;
                s.block(x, 0.413, 0, 0.151, 0.059, 0.547, iron);
                for ([_]f32{ 0.635, 0.795, 0.955 }) |y| s.block(x, y, -0.124 - y * 0.16, 0.038, 0.041, 0.029, steel);
                if (s.high) {
                    s.bar(v(x, 0.478, 0.151), v(x, 0.685, 0.097), 0.047, 0.046, iron);
                    s.timber(v(x, 0.684, 0.111), v(x, 0.743, -0.267), 0.09, 0.052, oak);
                }
            }
        },
        .cordwood => {
            for (sides) |k| {
                const x = 0.93 * k;
                s.timber(v(x, 0.14, 0.2), v(x, 0.868, -0.2), 0.059, 0.061, walnut);
                for (sides) |a| {
                    s.block(x, 0.557, 0.2 * a, 0.128, 0.069, 0.106, iron);
                    if (s.high) s.block(x + 0.068 * k, 0.557, a * 0.2, 0.033, 0.037, 0.036, steel);
                }
            }
        },
        .base => {
            for (sides) |a| for (sides) |b| {
                const x = 6.2 * a;
                const z = 3.72 * b;
                for ([_]f32{ 0.448, 2.376, 3.087 }) |y| {
                    s.block(x, y, z, 0.582, 0.088, 0.581, iron);
                    if (s.high) for (sides) |u| s.block(x + u * 0.186, y, z + b * 0.304, 0.046, 0.047, 0.042, steel);
                }
            };
        },
        .top => {
            for (sides) |k| for ([_]f32{ 3, -5 }) |z| {
                const x = k * 3.75;
                for (sides) |a| for (sides) |b| s.block(x + a * 0.225, 0.64, z + b * 0.225, 0.076, 0.099, 0.077, steel);
                if (s.high) s.block(x, 0.527, z, 0.628, 0.08, 0.614, iron);
            };
        },
        .ski_lookout => ties(s, 2.4, 1.86, 7.55, 0.30, &.{ 0.6, 2.9, 5.15, 7.3 }, 1),
        .camp_lookout => ties(s, 2.75, 1.55, 8.7, 0.361, &.{ 1.05, 3.55, 6.15, 8.73 }, 1),
        .mine => ties(s, 1.95, 0.8, 8.7, 0.276, &.{ 0.4, 3.2, 5.9, 8.62 }, 1),
        .windmill => ties(s, 1.28, 0.28, 6.2, 0.194, &.{ 0.5, 2.3, 4, 5.4 }, 1.1),
        .orebin => ties(s, 1.38, 1.12, 2.35, 0.263, &.{ 0.45, 2.1 }, 1),
        .well => {
            for (sides) |k| {
                s.block(0.95 * k, 1.6, 0, 0.194, 0.203, 0.2, iron);
                s.timber(v(0.95 * k, 1.781, 0), v(0.95 * k, 2.027, 0.64), 0.066, 0.084, oak);
            }
            s.bar(v(1.052, 1.6, 0), v(1.052, 1.33, -0.12), 0.061, 0.053, iron);
            s.timber(v(1.03, 1.33, -0.12), v(1.222, 1.33, -0.12), 0.072, 0.066, oak);
            if (s.high) for (0..6) |i| s.block(-0.112 + f(i) * 0.044, 1.6, 0, 0.034, 0.193, 0.195, .{ 131, 104, 69, 255 });
        },
        .crate, .box => {
            const single = kind == .crate;
            const cx: f32 = if (single) -0.24 else -0.45;
            const cz: f32 = if (single) 0 else -0.04;
            const depth: f32 = if (single) 0.48 else 0.56;
            const height: f32 = if (single) 0.99 else 0.72;
            const half: f32 = if (single) 0.55 else 0.525;
            for (sides) |a| for (sides) |b| {
                const x = cx + a * (half - 0.065);
                const z = cz + b * depth;
                for ([_]f32{ 0.099, height - 0.099 }) |y| {
                    s.block(x, y, z, 0.142, 0.073, 0.023, iron);
                    s.block(cx + a * half, y, z - b * 0.064, 0.024, 0.072, 0.143, iron);
                    if (s.high) s.block(x, y, z + b * 0.016, 0.034, 0.035, 0.015, steel);
                }
            };
        },
        .chalet => {
            door(s, 0, 0.12, 4.03, 1.34, 2.5);
            // The Low balcony has a single sawn board chart. These projecting
            // rails and narrow waisted stiles cast shadows against that backing.
            for ([_]f32{ 3.66, 4.62 }) |y| s.timber(v(-5.1, y, 5.259), v(5.1, y, 5.259), 0.098, 0.089, oak);
            for (0..4) |bay| {
                const start = -5.1 + f(bay) * 2.55;
                for (0..6) |i| {
                    const x = start + (f(i) + 0.5) * 0.425;
                    s.timber(v(x, 3.66, 5.244), v(x, 4.62, 5.244), 0.118, 0.069, oak);
                    for ([_]f32{ 3.801, 4.477 }) |y| {
                        s.timber(v(x, y - 0.102, 5.247), v(x, y + 0.102, 5.247), 0.273, 0.086, oak);
                        if (s.high) {
                            for (sides) |a| {
                                const toward: f32 = if (y < 4.1) 1 else -1;
                                s.timber(v(x + a * 0.10, y + toward * 0.092, 5.254), v(x + a * 0.026, y + toward * 0.219, 5.254), 0.048, 0.057, walnut);
                            }
                        }
                    }
                }
            }
        },
        .pylon => {
            for (sides) |k| {
                const x = k * 1.82;
                for ([_]f32{ -0.72, -0.25, 0.25, 0.72 }) |z| {
                    s.block(x, 8.9, z, 0.253, 0.083, 0.081, zinc);
                    if (s.high) s.block(x + k * 0.133, 8.9, z, 0.04, 0.056, 0.056, iron);
                }
                // Lower gusset transfers each sheave train into the crosshead.
                for (sides) |a| s.bar(v(k * 0.24, 8.36, a * 0.05), v(x, 9.23, a * 0.74), 0.064, 0.088, steel);
            }
            for (0..8) |i| {
                const a = f(i) * (std.math.pi / 4.0);
                s.block(0.406 * @cos(a), 0.748, 0.406 * @sin(a), 0.06, 0.045, 0.06, iron);
            }
        },
        .bridge => {
            for (sides) |side| {
                const z = side * 1.35;
                for (0..5) |i| {
                    const x = -3.15 + f(i) * 1.575;
                    for ([_]f32{ 1.05, 1.499 }) |y| {
                        s.block(x, y, z, 0.16, 0.079, 0.164, iron);
                        if (s.high) s.block(x, y, z + side * 0.09, 0.042, 0.04, 0.036, zinc);
                    }
                    if (i == 4) break;
                    s.timber(v(x, 0.523, z), v(x + 1.575, 1.058, z), 0.053, 0.07, walnut);
                    if (s.high) s.timber(v(x, 1.058, z), v(x + 1.575, 0.523, z), 0.046, 0.065, oak);
                }
            }
        },
        .dock => {
            for (sides) |a| for (sides) |b| {
                const x = a * 1.45;
                const z = b * 1.1;
                s.block(x, 1.155, z, 0.21, 0.069, 0.213, iron);
                s.block(x, 1.22, z, 0.26, 0.052, 0.07, steel);
                if (s.high) {
                    s.block(x, 1.17, z + b * 0.112, 0.043, 0.041, 0.025, zinc);
                    s.timber(v(x, 0.37, z), v(x - a * 0.48, 0.794, z), 0.086, 0.089, walnut);
                }
            };
        },
        .bench => {
            for (sides) |a| {
                const x = 0.85 * a;
                s.timber(v(x, 0.472, -0.267), v(x, 0.472, 0.266), 0.113, 0.072, walnut);
                s.timber(v(x, 0.224, -0.236), v(x, 0.47, 0.137), 0.063, 0.062, oak);
                if (s.high) for (0..3) |i| s.block(x, 0.72 + f(i) * 0.16, -0.245 - f(i) * 0.015, 0.032, 0.032, 0.026, iron);
            }
        },
        .kiosk => {
            for (sides) |k| {
                s.timber(v(k * 0.8, 2.021, 0), v(k * 0.8, 2.31, 0.394), 0.068, 0.068, oak);
                s.block(k * 0.8, 0.156, 0, 0.155, 0.266, 0.155, iron);
                if (s.high) for ([_]f32{ 1.096, 1.945 }) |y| s.block(k * 0.696, y, 0.125, 0.073, 0.067, 0.019, red);
            }
            s.timber(v(-0.867, 0.971, 0.122), v(0.867, 0.971, 0.122), 0.185, 0.054, walnut);
        },
        .tent, .walltent => {
            // The two embedded canvas images differ. Use their common dull
            // patch for the tiny pegs and oxide ferrules, away from the doors.
            const wall = kind == .walltent;
            const x: f32 = if (wall) 2.675 else 1.856;
            const z: f32 = if (wall) 2.073 else 1.864;
            for (sides) |a| for (sides) |b| {
                s.bars.bar(v(a * x, 0.015, b * z), v(a * (x + 0.033), 0.231, b * z), 0.039, 0.041, steel, .{ 0.37, 0.45 });
                if (s.high) s.bars.bar(v(a * (x + 0.025), 0.147, b * z), v(a * (x + 0.025), 0.19, b * z), 0.077, 0.067, ochre, .{ 0.37, 0.45 });
            };
        },
        .watertower => {
            // Retaining plates over each cross-brace joint, and bolted hoop
            // tensioners facing the supply spout.
            ties(s, 1.25, 0.95, 6.4, 0.232, &.{ 0.55, 2.45, 4.35, 6.3 }, 1);
            for ([_]f32{ 6.79, 7.56, 8.41, 9.13 }) |y| {
                for (sides) |k| s.block(k * 0.08, y, 1.201, 0.063, 0.135, 0.133, iron);
                s.block(0, y, 1.253, 0.279, 0.032, 0.033, steel);
            }
        },
        .bank => {
            // Ground-floor security bars return into the stone window reveals.
            for (sides) |k| {
                const x = 2.65 * k;
                for (0..5) |i| s.block(x + 0.232 * (f(i) - 2), 1.774, 5.384, 0.025, 1.784, 0.032, iron);
                for ([_]f32{ 1.14, 2.37 }) |y| {
                    s.block(x, y, 5.408, 1.464, 0.046, 0.054, iron);
                    for (sides) |a| {
                        s.block(x + a * 0.709, y, 5.323, 0.047, 0.077, 0.218, iron);
                        if (s.high) s.block(x + a * 0.709, y, 5.439, 0.043, 0.043, 0.025, steel);
                    }
                }
                if (s.high) for ([_]f32{ 0.55, 1.99, 3.27, 4.89, 5.81 }) |y| {
                    s.block(k * 4.15, y, 5.278, 0.165, 0.063, 0.141, iron);
                };
            }
        },
        .chest => {
            for ([_][3]f32{ .{ 0, 0.34, 0.271 }, .{ -0.07, 0.79, 0.241 }, .{ 0.06, 1.13, 0.211 } }) |p| {
                s.block(p[0], p[1], p[2], 0.047, 0.119, 0.039, iron);
                s.block(p[0], p[1] - 0.04, p[2] + 0.019, 0.079, 0.072, 0.024, ochre);
                if (s.high) s.block(p[0], p[1] - 0.043, p[2] + 0.033, 0.011, 0.031, 0.011, iron);
            }
        },
        .fencepost => {
            for ([_]f32{ -1.13, 0, 1.13 }) |x| {
                for ([_]f32{ 0.4, 0.81, 1.22 }) |y| {
                    s.block(x, y, 0.089, 0.041, 0.045, 0.028, iron);
                    if (s.high) s.block(x, y - 0.082, 0.09, 0.036, 0.039, 0.026, steel);
                }
            }
        },
        else => unreachable,
    }
}

fn shop(model: rl.Model, file: []const u8, detail: u8, max_triangles: usize, max_bars: usize) ?Shop {
    if (model.meshCount != 1 or detail == 0) return null;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    const remaining = max_triangles -| @as(usize, @intCast(part.triangleCount));
    const kit = std.meta.stringToEnum(Site, file[0 .. std.mem.indexOfScalar(u8, file, '/') orelse return null]) orelse return null;
    return .{
        .bars = Bars.begin(part, @min(max_bars, remaining / 12)) orelse return null,
        .kit = kit,
        .high = detail >= 2,
    };
}

// Add depth along the measured roof edges. Separate wood fascia from the
// folded metal skin. Place the straps on the outside of the exposed frame.
fn cabinRoof(s: *Shop, hip: bool) void {
    const cap: Color = .{ 95, 118, 102, finish.alpha(.painted_metal) };
    const fold: Color = .{ 79, 99, 87, finish.alpha(.painted_metal) };
    if (!hip) {
        for (sides) |sx| {
            s.timber(v(sx * 2.24, 0.93, 4.033), v(sx * 0.03, 8.89, 4.033), 0.158, 0.17, oak);
            s.timber(v(sx * 2.19, 0.88, 3.91), v(sx * 2.19, 0.88, -5.34), 0.16, 0.19, walnut);
            s.timber(v(sx * 1.68, 2.93, 4.04), v(sx * 1.15, 3.54, 4.04), 0.14, 0.139, oak);
            if (s.high) {
                for (0..10) |i| {
                    const z = -5.05 + 0.962 * f(i);
                    s.bar(v(sx * 2.305, 0.849, z), v(sx * 0.02, 9.006, z), 0.046, 0.048, cap);
                }
                for ([_]f32{ 1.16, 3.15, 5.84, 8.01 }) |y| {
                    const x = sx * (2.24 - (y - 0.93) * 0.278);
                    s.block(x, y, 4.121, 0.133, 0.155, 0.028, iron);
                    s.block(x, y, 4.14, 0.054, 0.054, 0.023, zinc);
                }
            }
        }
        s.timber(v(-1.64, 3.12, 4.016), v(1.64, 3.12, 4.016), 0.137, 0.159, oak);
        s.timber(v(-0.97, 5.58, 4.02), v(0.97, 5.58, 4.02), 0.129, 0.127, oak);
        s.bar(v(0, 9.06, -5.35), v(0, 9.06, 3.96), 0.195, 0.115, cap);
        return;
    }
    s.bar(v(-2.435, 6.34, -0.087), v(2.435, 6.34, -0.087), 0.23, 0.133, cap);
    for (sides) |sz| {
        const z = sz * 2.447 - 0.087;
        s.timber(v(-4.843, 2.495, z), v(4.843, 2.495, z), 0.126, 0.167, oak);
        for (sides) |sx| {
            s.bar(v(sx * 2.421, 6.337, -0.087), v(sx * 4.853, 2.648, z), 0.176, 0.128, cap);
            s.timber(v(sx * 4.42, 0.36, sz * 2.016 - 0.087), v(sx * 4.42, 2.477, sz * 2.016 - 0.087), 0.208, 0.179, walnut);
        }
        for (0..17) |i| {
            const x = (f(i) - 8) * 0.53;
            const inset = @max(0, @abs(x) - 2.37);
            const top = 6.286 - 1.5 * inset;
            s.bar(v(x, top, sz * (0.029 + inset) - 0.087), v(x, 2.63, sz * 2.472 - 0.087), 0.042, 0.049, fold);
            if (s.high) s.timber(v(x, 2.34, sz * 2.034 - 0.087), v(x, 2.361, z), 0.106, 0.121, oak);
        }
    }
    for (sides) |sx| {
        s.timber(v(sx * 4.847, 2.493, -2.544), v(sx * 4.847, 2.493, 2.37), 0.131, 0.17, oak);
        if (s.high) for (0..9) |i| {
            const d = (f(i) - 4) * 0.49;
            const z = d - 0.087;
            s.bar(v(sx * (2.453 + @abs(d)), 6.267 - 1.5 * @abs(d), z), v(sx * 4.883, 2.62, z), 0.045, 0.052, fold);
        };
    }
    for ([_]f32{ -0.49, -1.31 }) |z| s.bar(v(2.96, 5.548, z), v(3.83, 4.241, z), 0.133, 0.134, zinc);
    s.bar(v(3.829, 4.23, -1.33), v(3.829, 4.23, -0.45), 0.133, 0.14, steel);
}

pub fn refine(model: rl.Model, file: []const u8, detail: u8, max_triangles: usize) void {
    const hip = std.mem.eql(u8, file, "forest/hiproof.glb");
    if (hip or std.mem.eql(u8, file, "forest/aframe.glb")) {
        var s = shop(model, file, detail, max_triangles, if (hip) 110 else 48) orelse return;
        cabinRoof(&s, hip);
        s.bars.finish();
        return;
    }
    for (porches) |p| {
        if (!std.mem.eql(u8, file, p.file)) continue;
        var s = shop(model, file, detail, max_triangles, 1 + 8 * p.x.len) orelse return;
        porch(&s, p);
        s.bars.finish();
        return;
    }
    for (items) |item| {
        if (!std.mem.eql(u8, file, item.file)) continue;
        const limit: usize = switch (item.kind) {
            .tower, .tower2, .crane, .frame => 320,
            .chalet => 256,
            .pipes => 128,
            else => 64,
        };
        var s = shop(model, file, detail, max_triangles, limit) orelse return;
        if (site.key(file)) |kind| site.add(&s.bars, kind, s.high);
        build(&s, item.kind);
        s.bars.finish();
        return;
    }
    if (site.key(file)) |kind| {
        const limit: usize = switch (kind) {
            .core, .scafstack, .drums, .lamp, .pilewall => 80,
            else => 56,
        };
        var s = shop(model, file, detail, max_triangles, limit) orelse return;
        site.add(&s.bars, kind, s.high);
        s.bars.finish();
    }
}
