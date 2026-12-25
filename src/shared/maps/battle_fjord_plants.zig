const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const beds = @import("battle_plants.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const parts = @import("battle_parts.zig");
const cover = @import("battle_fjord_cover.zig");

const tr = api.terrain;

pub const K = enum { spruce, pine, birch, dwarf, outcrop, boulders, slab, boulder, logs, cordwood, sled, nets, crates, barrel, drums, pallet, spool, pipes, genset };
const kit = api.Kit(K);

pub const trees = [_]maps.Tree{
    .{ .prop = kit.of(.spruce), .form = .cone, .crown = .{ .u = 0.20, .v = 0.80, .w = 0.05, .h = 0.09, .reach = 1.6, .base = 0.35, .top = 6.0, .tint = .{ 0.25, 0.345, 0.41 }, .snow = 0.38 } },
    .{ .prop = kit.of(.pine), .form = .cone, .crown = .{ .u = 0.20, .v = 0.83, .w = 0.05, .h = 0.07, .reach = 1.9, .base = 1.2, .top = 9.0, .tint = .{ 0.25, 0.345, 0.41 }, .snow = 0.38 } },
    .{ .prop = kit.of(.birch), .form = .slim, .crown = .{ .u = 0.25, .v = 0.76, .w = 0.03, .h = 0.12, .reach = 0.9, .base = 1.6, .top = 5.4, .tint = .{ 0.62, 0.58, 0.58 }, .snow = 0.1 } },
};

pub const table = [_]api.Info{
    .{ .file = "alpine/spruce.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.500, 0.000, -1.500 }, .max = .{ 1.500, 6.056, 1.500 } },
    .{ .file = "alpine/pine.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.833, 0.000, -1.782 }, .max = .{ 1.833, 9.000, 1.782 } },
    .{ .file = "forest/dead.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.223, 0.000, -1.066 }, .max = .{ 1.223, 5.431, 1.066 } },
    .{ .file = "alpine/dwarf.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.250, 0.000, -1.250 }, .max = .{ 1.250, 1.292, 1.250 } },
    .{ .file = "alpine/outcrop.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.466, 0.000, -1.103 }, .max = .{ 1.410, 2.179, 1.042 } },
    .{ .file = "alpine/boulders.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.250, 0.000, -1.000 }, .max = .{ 1.250, 1.452, 1.000 } },
    .{ .file = "alpine/slab.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.100, 0.000, -0.695 }, .max = .{ 1.100, 0.660, 0.695 } },
    .{ .file = "forest/boulder.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -2.644, 0.000, -1.503 }, .max = .{ 2.644, 1.527, 1.503 } },
    .{ .file = "alpine/logs.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.000, 0.000, -0.750 }, .max = .{ 1.000, 1.173, 0.750 } },
    .{ .file = "alpine/cordwood.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.000, 0.000, -0.250 }, .max = .{ 1.000, 1.046, 0.250 } },
    .{ .file = "alpine/sled.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.503, 0.000, -1.300 }, .max = .{ 0.503, 0.999, 1.300 } },
    .{ .file = "islands/nets.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.996, 0.000, -0.746 }, .max = .{ 0.996, 0.608, 0.746 } },
    .{ .file = "islands/crates.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.235, 0.000, -0.502 }, .max = .{ 1.373, 0.840, 0.420 } },
    .{ .file = "islands/barrel.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.444, 0.000, -0.444 }, .max = .{ 0.444, 0.920, 0.444 } },
    .{ .file = "construction/drums.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.100, 0.000, -1.100 }, .max = .{ 1.100, 1.020, 1.100 } },
    .{ .file = "construction/pallet.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.600, 0.000, -0.500 }, .max = .{ 0.600, 1.088, 0.500 } },
    .{ .file = "construction/spool.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.700, 0.000, -0.850 }, .max = .{ 0.700, 1.700, 0.850 } },
    .{ .file = "construction/pipes.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.820, 0.000, -1.200 }, .max = .{ 1.820, 2.190, 1.170 } },
    .{ .file = "construction/genset.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.250, 0.000, -0.513 }, .max = .{ 1.250, 1.864, 0.513 } },
};

const bed = beds.Bed(K, land);
const Cell = beds.Cell;
const hash = beds.hash;
const mark = beds.mark;
const taken = beds.taken;
const slope = bed.slope;
const add = bed.add;

pub const place = bed.place;

fn footprints(spare: []const [3]f32) void {
    const pad = land.runway_pad;

    mark(pad.x - pad.hx - 30, pad.z - 30, pad.x + pad.hx + 10, pad.z + 30);

    for (parts.list.items) |p| {
        if (p.inside or p.shape == .gable) continue;
        if (p.min.y > land.height((p.min.x + p.max.x) / 2, (p.min.z + p.max.z) / 2) + 6) continue;

        mark(p.min.x - 0.4, p.min.z - 0.4, p.max.x + 0.4, p.max.z + 0.4);
    }

    for (parts.rooms.items) |r| mark(r.min.x, r.min.z, r.max.x, r.max.z);

    yards();

    for (parts.doors.items) |d| mark(d.pos.x - 2.4, d.pos.z - 2.4, d.pos.x + 2.4, d.pos.z + 2.4);
    for (spare) |s| mark(s[0] - s[2], s[1] - s[2], s[0] + s[2], s[1] + s[2]);

    cover.all(add);
}

fn yards() void {
    const spots = [_]struct { K, f32, f32, f32 }{
        .{ .drums, 104, 580, 0 },     .{ .drums, 106, 584, 1 },      .{ .pallet, 110, 588, 0.2 },   .{ .spool, 108, 626, 0.4 },
        .{ .pipes, 112, 636, 1.57 },  .{ .crates, 104, 648, 0.2 },   .{ .crates, 107, 651, 1.1 },   .{ .barrel, 102, 654, 0 },
        .{ .genset, 126, 586, 0 },    .{ .pallet, 104, 690, 1 },     .{ .drums, 108, 694, 2 },      .{ .nets, 140, -424, 0.4 },
        .{ .nets, 144, -372, 2 },     .{ .crates, 148, -392, 0.5 },  .{ .barrel, 146, -396, 0 },    .{ .nets, 150, -444, 1 },
        .{ .logs, -734, -168, 0 },    .{ .cordwood, -770, -170, 0 }, .{ .cordwood, 778, -58, 1.57 }, .{ .cordwood, 794, -44, 0 },
        .{ .sled, 764, -34, 0.6 },    .{ .sled, -156, -728, 1 },     .{ .drums, -164, -734, 0 },    .{ .crates, -152, -746, 0.6 },
        .{ .drums, -600, 432, 0 },    .{ .drums, -598, 436, 1 },     .{ .pallet, -560, 437, 0.2 },  .{ .genset, -526, 452, 0 },
        .{ .spool, 488, 520, 0 },     .{ .pipes, 474, 516, 0.3 },    .{ .drums, 262, -30, 0 },      .{ .spool, 266, -38, 0.6 },
        .{ .sled, 648, -570, 2 },     .{ .nets, 634, -566, 0 },      .{ .barrel, 628, -562, 0 },    .{ .genset, -258, 56, 1.57 },
    };

    for (spots) |s| {
        if (!taken(s[1], s[2], 0.9)) add(s[0], s[1], s[2], s[3], 1, 0.02, 1.2);
    }
}

fn open(x: f32, z: f32, r: f32) bool {
    return roads.distance(x, z) > roads.half_width + 1.4 + r and land.padMask(x, z) < 0.5 and land.lakeGap(x, z) > 4 and land.glacier(x, z).gap > 6 and !taken(x, z, r);
}

fn forest(c: Cell) void {
    const f = land.wooded(c.x, c.z);

    if (f < 0.05 or hash(c.ix, c.iz, 3) > f * 0.92) return;

    const s = slope(c.x, c.z);

    if (s > 1.15 or !open(c.x, c.z, 1.6)) return;

    const h = land.height(c.x, c.z);
    const tall = hash(c.ix, c.iz, 4);
    const yaw = hash(c.ix, c.iz, 5) * 6.28;
    const upland = tr.smooth(40, 120, h);
    const grown = (0.7 + 0.3 * f) * (1 - 0.35 * upland);
    const birches = tr.smooth(0.44, 0.6, tr.fbm(c.x * 0.014 + 37, c.z * 0.014 + 14)) * 0.7 + 0.25 * upland;
    const pick = hash(c.ix, c.iz, 6);

    if (pick < birches) {
        add(.birch, c.x, c.z, yaw, grown * (1.0 + 0.6 * tall), 0.15 + s * 0.4, 0.8);
    } else if (hash(c.ix, c.iz, 7) < 0.24) {
        add(.pine, c.x, c.z, yaw, grown * (1.05 + 0.5 * tall), 0.15 + s * 0.5, 1);
    } else {
        add(.spruce, c.x, c.z, yaw, grown * (1.3 + 1.0 * tall), 0.2 + s * 0.5, 1);
    }
}

fn scrub(c: Cell) void {
    const f = land.wooded(c.x, c.z);
    const h = land.height(c.x, c.z);
    const patch = tr.smooth(0.46, 0.66, tr.fbm(c.x * 0.03 + 5, c.z * 0.03 + 71));
    const want = @max(f * 0.18, patch * 0.22) * tr.smooth(4, 8, h) * (1 - tr.smooth(110, 170, h));
    const s = slope(c.x, c.z);

    if (hash(c.ix, c.iz, 23) > want or s > 1 or !open(c.x, c.z, 0.9)) return;

    const yaw = hash(c.ix, c.iz, 26) * 6.28;
    const size = hash(c.ix, c.iz, 25);

    if (hash(c.ix, c.iz, 24) > 0.6) add(.birch, c.x, c.z, yaw, 0.42 + 0.3 * size, 0.1 + s * 0.3, 0.5);
}

fn stones(c: Cell) void {
    const s = slope(c.x, c.z);
    const h = land.height(c.x, c.z);
    const patch = tr.smooth(0.48, 0.68, tr.fbm(c.x * 0.027 + 91, c.z * 0.027 + 13));
    const beach = 1 - tr.smooth(3, 7, h);
    const foot = tr.smooth(0.35, 0.6, s) * (1 - tr.smooth(0.9, 1.3, s));

    if (hash(c.ix, c.iz, 33) > 0.05 + foot * 0.34 + patch * 0.16 + beach * 0.4 or s > 1.5 or !open(c.x, c.z, 2.4)) return;

    const pick = hash(c.ix, c.iz, 34);
    const size = hash(c.ix, c.iz, 35);
    const yaw = hash(c.ix, c.iz, 36) * 6.28;

    if (pick < 0.3) rock(.outcrop, c.x, c.z, yaw, 0.9 + 1.7 * size * size, 2) else if (pick < 0.62) rock(.boulders, c.x, c.z, yaw, 0.8 + 1.4 * size, 1.6) else if (pick < 0.8) rock(.slab, c.x, c.z, yaw, 1 + 1.8 * size, 1.4) else rock(.boulder, c.x, c.z, yaw, 0.6 + 0.9 * size, 1.8);
}

fn rock(comptime kind: K, x: f32, z: f32, yaw: f32, size: f32, gap: f32) void {
    const deep = sink(kind, x, z, size);

    if (deep < table[@intFromEnum(kind)].max[1] * size * 0.6) return add(kind, x, z, yaw, size, deep, gap);

    const fallen = sink(.outcrop, x, z, size);

    if (fallen < table[@intFromEnum(K.outcrop)].max[1] * size * 0.7) add(.outcrop, x, z, yaw, size, fallen, gap);
}

fn sink(kind: K, x: f32, z: f32, size: f32) f32 {
    const info = table[@intFromEnum(kind)];
    const reach = @max(info.max[0], info.max[2]) * size * 0.85;
    const mid = land.height(x, z);
    var low = mid;

    for (0..8) |i| {
        const a = @as(f32, @floatFromInt(i)) / 8 * std.math.tau;

        low = @min(low, land.height(x + @cos(a) * reach, z + @sin(a) * reach));
    }

    return mid - low + 0.08 + 0.05 * size;
}

pub fn plant(spare: []const [3]f32) void {
    footprints(spare);
    bed.grid(12, 31, stones);
    bed.grid(6.4, 1, forest);
    bed.grid(8, 21, scrub);
}
