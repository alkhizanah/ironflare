const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const land = @import("battle_island_land.zig");
const roads = @import("battle_island_roads.zig");
const trails = @import("battle_island_trails.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const town = @import("battle_island_town.zig");
const dress = @import("battle_island_dress.zig");
const look = @import("battle_island_look.zig");
const scene = @import("battle_island_scene.zig");

const tr = api.terrain;
const Vec3 = api.Vec3;
const half_pi = api.half_pi;

pub const K = enum { oak, pine, slender, olive, palm, broad, cypress, lemon, bush, shrub, rbush, bougain, rock, outcrop, crag, boulder, wall, barrel, sack, jar, pot, geranium, basil, nets, rope, crates, hay, haystack, drums, pallet, spool, ibc, timber, pipes, sandbags, genset, kerb, laundry, lamp, kafe, chair, parasol, barrow, bench, rail, mesh, blocks, lights, skip, potted, tank, cone, barrier, elder, banana, leafy, daisy, ledge, shelfrock, dead, yellow, wrack, shells, edging };
const kit = api.Kit(K);

pub const trees = [_]maps.Tree{
    .{ .prop = kit.of(.oak), .crown = .{ .u = 0.25, .v = 0.28, .w = 0.15, .h = 0.13, .reach = 3.1, .base = 1.0, .top = 6.7, .x = 0.55 } },
    .{ .prop = kit.of(.pine), .crown = .{ .u = 0.25, .v = 0.24, .w = 0.15, .h = 0.11, .reach = 3.6, .base = 2.6, .top = 6.0, .x = -0.2 } },
    .{ .prop = kit.of(.slender), .crown = .{ .u = 0.25, .v = 0.22, .w = 0.12, .h = 0.11, .reach = 2.0, .base = 4.8, .top = 10.2, .x = 1.4 } },
    .{ .prop = kit.of(.olive), .crown = .{ .u = 0.25, .v = 0.43, .w = 0.12, .h = 0.10, .reach = 2.8, .base = 2.4, .top = 7.1, .x = 0.2 } },
    .{ .prop = kit.of(.palm), .form = .palm, .crown = .{ .reach = 3.2, .base = 6.4, .top = 10.0, .x = 1.6 } },
    .{ .prop = kit.of(.broad), .crown = .{ .u = 0.25, .v = 0.36, .w = 0.12, .h = 0.15, .reach = 3.3, .base = 1.5, .top = 8.1 } },
    .{ .prop = kit.of(.cypress), .form = .slim, .crown = .{ .u = 0.25, .v = 0.60, .w = 0.13, .h = 0.28, .reach = 0.95, .base = 0.3, .top = 7.9 } },
};

pub const table = [_]api.Info{
    .{ .file = "forest/oak.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.675, 0.000, -2.956 }, .max = .{ 3.822, 6.777, 2.946 } },
    .{ .file = "islands/pine.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -4.016, 0.000, -3.564 }, .max = .{ 3.346, 5.988, 3.704 } },
    .{ .file = "battle/slender.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -0.980, 0.000, -2.323 }, .max = .{ 4.098, 10.331, 2.461 } },
    .{ .file = "islands/olive.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.942, 0.000, -2.905 }, .max = .{ 4.054, 7.286, 3.576 } },
    .{ .file = "battle/palm.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.326, 0.000, -3.003 }, .max = .{ 4.586, 10.008, 3.081 } },
    .{ .file = "battle/broad.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.934, 0.000, -3.405 }, .max = .{ 3.324, 8.565, 3.093 } },
    .{ .file = "islands/cypress.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.238, 0.000, -1.322 }, .max = .{ 1.312, 7.944, 1.225 } },
    .{ .file = "islands/lemon.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.531, 0.000, -1.127 }, .max = .{ 1.531, 3.799, 1.127 } },
    .{ .file = "forest/bush.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.784, 0.000, -1.439 }, .max = .{ 1.768, 1.598, 1.517 } },
    .{ .file = "islands/shrub.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.092, 0.000, -1.111 }, .max = .{ 1.127, 1.489, 0.963 } },
    .{ .file = "islands/rbush.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.572, 0.000, -1.311 }, .max = .{ 1.406, 1.430, 1.234 } },
    .{ .file = "islands/bougain.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -2.235, 0.000, -0.256 }, .max = .{ 2.235, 3.540, 0.256 } },
    .{ .file = "battle/stone.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.063, 0.000, -0.665 }, .max = .{ 0.929, 0.797, 0.645 } },
    .{ .file = "islands/outcrop.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -2.000, 0.000, -2.000 }, .max = .{ 2.000, 3.275, 2.000 } },
    .{ .file = "islands/rock.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -1.202, 0.000, -0.866 }, .max = .{ 1.202, 1.542, 0.866 } },
    .{ .file = "battle/boulder.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.098, 0.000, -0.718 }, .max = .{ 1.128, 1.228, 0.839 } },
    .{ .file = "islands/swall.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.000, 0.000, -0.385 }, .max = .{ 2.000, 1.361, 0.385 } },
    .{ .file = "islands/barrel.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.444, 0.000, -0.444 }, .max = .{ 0.444, 0.920, 0.444 } },
    .{ .file = "islands/sack.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -0.290, 0.000, -0.277 }, .max = .{ 0.290, 0.726, 0.277 } },
    .{ .file = "islands/jar.glb", .scale = 1.00, .collide = .cylinder, .group = .street, .foliage = false, .min = .{ -0.377, 0.000, -0.408 }, .max = .{ 0.377, 0.987, 0.408 } },
    .{ .file = "islands/pot.glb", .scale = 1.00, .collide = .cylinder, .group = .street, .foliage = false, .min = .{ -0.455, 0.000, -0.374 }, .max = .{ 0.455, 0.950, 0.374 } },
    .{ .file = "islands/geranium.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.336, 0.000, -0.296 }, .max = .{ 0.355, 1.016, 0.283 } },
    .{ .file = "islands/basil.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.373, 0.000, -0.366 }, .max = .{ 0.373, 0.959, 0.366 } },
    .{ .file = "islands/nets.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.996, 0.000, -0.746 }, .max = .{ 0.996, 0.608, 0.746 } },
    .{ .file = "islands/rope.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -0.413, 0.000, -0.420 }, .max = .{ 0.413, 0.305, 0.420 } },
    .{ .file = "islands/crates.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.235, 0.000, -0.502 }, .max = .{ 1.373, 0.840, 0.420 } },
    .{ .file = "islands/hay.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.717, 0.000, -0.365 }, .max = .{ 0.717, 0.820, 0.365 } },
    .{ .file = "islands/haystack.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.971, 0.000, -0.963 }, .max = .{ 0.971, 1.690, 0.971 } },
    .{ .file = "construction/drums.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.100, 0.000, -1.100 }, .max = .{ 1.100, 1.020, 1.100 } },
    .{ .file = "construction/pallet.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.600, 0.000, -0.500 }, .max = .{ 0.600, 1.088, 0.500 } },
    .{ .file = "construction/spool.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.700, 0.000, -0.850 }, .max = .{ 0.700, 1.700, 0.850 } },
    .{ .file = "construction/ibc.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.600, 0.000, -0.501 }, .max = .{ 0.600, 1.160, 0.501 } },
    .{ .file = "construction/timber.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.134, 0.000, -1.030 }, .max = .{ 2.139, 0.950, 1.030 } },
    .{ .file = "construction/pipes.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.820, 0.000, -1.200 }, .max = .{ 1.820, 2.190, 1.170 } },
    .{ .file = "construction/sandbags.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.000, 0.000, -0.304 }, .max = .{ 2.000, 1.200, 0.304 } },
    .{ .file = "construction/genset.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.250, 0.000, -0.513 }, .max = .{ 1.250, 1.864, 0.513 } },
    .{ .file = "islands/parapet.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -2.230, 0.000, -0.220 }, .max = .{ 2.230, 0.950, 0.220 } },
    .{ .file = "islands/laundry.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -1.980, 0.000, -0.231 }, .max = .{ 1.980, 1.198, 0.231 } },
    .{ .file = "islands/lamp.glb", .scale = 1.00, .collide = .cylinder, .group = .street, .foliage = false, .min = .{ -0.225, 0.000, -0.398 }, .max = .{ 0.225, 3.150, 0.398 } },
    .{ .file = "islands/kafe.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.345, 0.000, -0.345 }, .max = .{ 0.345, 0.914, 0.345 } },
    .{ .file = "islands/chair.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.230, 0.000, -0.225 }, .max = .{ 0.230, 0.920, 0.225 } },
    .{ .file = "islands/parasol.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -1.358, 0.000, -1.358 }, .max = .{ 1.358, 2.688, 1.358 } },
    .{ .file = "japan/barrow.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -0.275, 0.000, -0.662 }, .max = .{ 0.275, 0.743, 0.662 } },
    .{ .file = "forest/bench.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.000, 0.000, -0.345 }, .max = .{ 1.000, 1.114, 0.345 } },
    .{ .file = "forest/fence.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.280, 0.000, -0.115 }, .max = .{ 1.280, 1.220, 0.115 } },
    .{ .file = "construction/fence.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.000, 0.000, -0.541 }, .max = .{ 2.000, 2.019, 0.541 } },
    .{ .file = "construction/blocks.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.380, 0.000, -0.400 }, .max = .{ 2.380, 1.660, 0.400 } },
    .{ .file = "construction/lights.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.620, 0.000, -0.505 }, .max = .{ 0.620, 2.400, 0.505 } },
    .{ .file = "construction/skip.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.801, 0.000, -0.850 }, .max = .{ 1.801, 1.316, 0.850 } },
    .{ .file = "japan/potted.glb", .scale = 1.00, .collide = .cylinder, .group = .street, .foliage = false, .min = .{ -0.454, 0.000, -0.445 }, .max = .{ 0.454, 1.412, 0.445 } },
    .{ .file = "islands/tank.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.200, 0.000, -0.720 }, .max = .{ 1.054, 2.600, 0.670 } },
    .{ .file = "construction/cone.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -0.175, 0.000, -0.175 }, .max = .{ 0.175, 0.750, 0.175 } },
    .{ .file = "construction/barrier.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.000, 0.000, -0.300 }, .max = .{ 2.000, 1.235, 0.300 } },
    .{ .file = "battle/elder.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -3.833, 0.000, -4.075 }, .max = .{ 4.873, 8.600, 3.925 } },
    .{ .file = "battle/banana.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.820, 0.000, -1.800 }, .max = .{ 2.090, 3.850, 1.850 } },
    .{ .file = "battle/leafy.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.280, 0.000, -1.380 }, .max = .{ 1.470, 1.770, 1.410 } },
    .{ .file = "battle/daisy.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.560, 0.000, -0.600 }, .max = .{ 0.870, 0.710, 0.880 } },
    .{ .file = "battle/ledge.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -3.100, 0.000, -1.650 }, .max = .{ 2.900, 1.380, 1.750 } },
    .{ .file = "battle/shelfrock.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.750, 0.000, -1.200 }, .max = .{ 1.700, 1.080, 1.300 } },
    .{ .file = "forest/dead.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.223, 0.000, -1.066 }, .max = .{ 1.223, 5.431, 1.066 } },
    .{ .file = "battle/yellow.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.560, 0.000, -0.600 }, .max = .{ 0.870, 0.710, 0.880 } },
    .{ .file = "battle/wrack.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.600, 0.000, -1.190 }, .max = .{ 1.690, 0.100, 1.500 } },
    .{ .file = "battle/shells.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.850, -0.030, -0.850 }, .max = .{ 0.850, 0.120, 0.850 } },
    .{ .file = "battle/edging.glb", .scale = 1.00, .collide = .none, .group = .street, .foliage = false, .min = .{ -0.520, -0.080, -0.055 }, .max = .{ 0.520, 0.022, 0.055 } },
};

const bed = beds.Bed(K, land);
const Cell = beds.Cell;
const hash = beds.hash;
const mark = beds.mark;
pub const slope = bed.slope;
pub const add = bed.add;
pub const hang = bed.hang;

pub fn placed() []const beds.Plant {
    return beds.list.items;
}
const grid = bed.grid;

pub const place = bed.place;

fn doorsteps() void {
    for (parts.doors.items, 0..) |d, i| {
        const seed: i32 = @intCast(i);
        const out = [2]f32{ @sin(d.yaw), @cos(d.yaw) };
        const tall = land.height(d.pos.x, d.pos.z);
        const rural = town.floor(d.pos.x, d.pos.z, 0) <= 0;

        if (rural and tall > 0 and @min(std.math.hypot(d.pos.x + 660, d.pos.z - 110), std.math.hypot(d.pos.x - 250, d.pos.z - 470)) > 110) continue;

        for ([_]f32{ -1, 1 }, 0..) |hand, k| {
            const at: u32 = 80 + @as(u32, @intCast(k)) * 10;

            for (0..3) |n| {
                const pick = hash(seed, @intCast(n), at);

                if (pick > 0.62) continue;

                const along = hand * (1.95 + 0.72 * @as(f32, @floatFromInt(n)) + 0.2 * hash(seed, @intCast(n), at + 1));
                const off = 0.78 + 0.2 * hash(seed, @intCast(n), at + 2);
                const x = d.pos.x + out[0] * off + out[1] * along;
                const z = d.pos.z + out[1] * off - out[0] * along;

                if (beds.taken(x, z, 0.1) or slope(x, z) > 0.35) continue;

                const choice = [_]K{ .pot, .jar, .geranium, .basil, .barrel, .sack, .geranium, .jar };
                const kind = choice[@intFromFloat(hash(seed, @intCast(n), at + 3) * 7.99)];

                add(kind, x, z, hash(seed, @intCast(n), at + 4) * 6.28, 0.85 + 0.35 * hash(seed, @intCast(n), at + 5), 0.03, 0.3);
            }
        }
    }
}

fn yards() void {
    const quay = [_]struct { K, f32, f32, f32 }{
        .{ .nets, 794, 262, 0.4 },     .{ .rope, 796, 258, 0 },         .{ .nets, 793, 268, 2.1 },     .{ .barrel, 795, 271, 0 },
        .{ .barrel, 794.2, 272.3, 1 }, .{ .crates, 794, 292, 1.5 },     .{ .rope, 797, 289, 1 },       .{ .crates, 792, 297, 0.3 },
        .{ .drums, 736, 226, 0 },      .{ .drums, 739, 229.5, 1.2 },    .{ .pallet, 742, 224, 0.1 },   .{ .pallet, 742.2, 226, 0 },
        .{ .ibc, 736, 200, 0 },        .{ .ibc, 737.6, 200.2, 0.1 },    .{ .spool, 752, 206, 0.6 },    .{ .timber, 742, 243, 1.57 },
        .{ .pipes, 760, 58, 0.1 },     .{ .pipes, 766, 58.6, 0 },       .{ .timber, 752, 60, 0 },      .{ .spool, 747, 57, 1.1 },
        .{ .genset, 777, 129, 1.57 },  .{ .drums, 778, 146, 0.4 },      .{ .crates, 775, 149, 0.5 },   .{ .rope, 795, 118, 2 },
        .{ .rope, 796, 164, 0 },       .{ .nets, 794, 206, 1 },         .{ .barrel, 793, 210, 0 },     .{ .crates, 768, 214, 0.2 },
        .{ .ibc, 766, 256, 1.6 },      .{ .pallet, 762, 268, 0.3 },     .{ .drums, 732, 275, 0.8 },    .{ .timber, 720, 50, 0.5 },
        .{ .spool, 712, 62, 0 },       .{ .pallet, 722, 72, 1.1 },      .{ .drums, 716, 90, 2 },       .{ .genset, 726, 182, 0 },
        .{ .pallet, 761, 191, 0.1 },   .{ .crates, 762.4, 189.6, 0.4 }, .{ .crates, 759, 193.4, 0.9 }, .{ .drums, 763, 176, 1.1 },
        .{ .ibc, 759.4, 150, 0.1 },    .{ .ibc, 761, 150.4, 0 },        .{ .timber, 763, 112, 1.57 },  .{ .crates, 760, 98, 0.2 },
        .{ .pallet, 762, 96.4, 1.2 },  .{ .rope, 783, 196, 0 },         .{ .nets, 786, 199, 0.8 },     .{ .barrel, 784.6, 193, 0 },
        .{ .pipes, 785, 70, 1.57 },    .{ .spool, 762, 232, 0.9 },      .{ .crates, 765, 226, 1.3 },   .{ .crates, 782, 240, 0.2 },
    };
    const field = [_]struct { K, f32, f32, f32 }{
        .{ .drums, -533, 424, 0.3 },    .{ .drums, -536, 427, 1.4 },  .{ .pallet, -531, 429, 0.2 },    .{ .genset, -489, 424, 0 },
        .{ .ibc, -487, 428, 0.2 },      .{ .spool, -578, 424, 0 },    .{ .pallet, -575, 428, 1 },      .{ .timber, -574, 462, 1.57 },
        .{ .drums, -246, 446, 0 },      .{ .pallet, -243, 449, 0.4 }, .{ .genset, -300, 476, 1.57 },   .{ .sandbags, -286, 494, 0 },
        .{ .sandbags, -290.4, 494, 0 }, .{ .sandbags, -590, 502, 0 }, .{ .sandbags, -222, 406, 1.57 }, .{ .pipes, -466, 420, 0 },
        .{ .hay, 244, 470, 0.2 },       .{ .hay, 245.6, 470.4, 0.1 }, .{ .hay, 244.4, 472, 1.7 },      .{ .haystack, 238, 476, 0 },
        .{ .haystack, 285, 474, 1 },    .{ .crates, 252, 452, 0.3 },  .{ .barrel, 254, 456, 0 },       .{ .haystack, 281, 478, 2 },
    };

    const all = quay ++ field;
    var clear: [all.len]bool = undefined;

    for (all, &clear) |s, *c| c.* = !beds.taken(s[1], s[2], 0.9);

    for (all, clear) |s, c| {
        if (c) add(s[0], s[1], s[2], s[3], 1, 0.02, 1.2);
    }
}

fn corners() void {
    const choice = [_]K{ .crates, .barrel, .sack, .barrel, .jar, .crates, .basil, .pot };

    for (parts.rooms.items, 0..) |r, i| {
        const seed: i32 = @intCast(i);
        const ground = land.height((r.min.x + r.max.x) / 2, (r.min.z + r.max.z) / 2);

        if (r.min.y > ground + 1.6 or town.verge(r.min.x, r.min.z) < 0.3) continue;

        for (0..4) |k| {
            if (hash(seed, @intCast(k), 121) > 0.4) continue;

            const east = k % 2 == 0;
            const south = k < 2;
            const x0 = if (east) r.max.x + 1.3 else r.min.x - 1.3;
            const z0 = if (south) r.max.z - 1.2 else r.min.z + 1.2;

            for (0..3) |n| {
                const x = x0 + (hash(seed, @intCast(k * 4 + n), 122) - 0.5) * 0.3;
                const z = z0 + (if (south) @as(f32, -0.95) else 0.95) * @as(f32, @floatFromInt(n));

                if (hash(seed, @intCast(k * 4 + n), 123) > 0.7 or beds.taken(x, z, 0.1) or slope(x, z) > 0.35) continue;
                if (roads.distance(x, z) < roads.half_width + 0.6 or town.street(x, z) > 0.4) continue;

                add(choice[@intFromFloat(hash(seed, @intCast(k * 4 + n), 124) * 7.99)], x, z, hash(seed, @intCast(k * 4 + n), 125) * 0.7, 0.85 + 0.3 * hash(seed, @intCast(k * 4 + n), 126), 0.03, 0.4);
            }
        }
    }
}

fn kerbs() void {
    const length: f32 = 1.62;

    for (roads.roads, 0..) |*road, which| {
        if (!road.paved) continue;

        const path = road.points();
        var walked: f32 = 0;
        var next: f32 = 0;
        var n: i32 = 0;

        for (path[0 .. path.len - 1], path[1..], 0..) |a, b, i| {
            const dx = b.x - a.x;
            const dz = b.z - a.z;
            const long = @sqrt(dx * dx + dz * dz);
            const from = path[i -| 1];
            const to = path[@min(i + 2, path.len - 1)];
            const turn = @abs((b.x - from.x) * (to.z - a.z) - (b.z - from.z) * (to.x - a.x)) / (long * long * long * 4);
            const plain = turn < 0.035 and @abs(b.y - a.y) < long * 0.05;

            while (next < walked + long) : (next += length) {
                const t = (next - walked) / long;
                const x = a.x + dx * t;
                const z = a.z + dz * t;

                n += 1;

                if (!plain or town.verge(x, z) < 0.4) continue;

                for ([_]f32{ -1, 1 }) |side| {
                    const px = x - dz / long * side * (roads.half_width - 0.1);
                    const pz = z + dx / long * side * (roads.half_width - 0.1);

                    if (hash(@divFloor(n, 7), @intFromFloat(side), 131 + @as(u32, @intCast(which))) < 0.14) continue;
                    if (roads.distance(px, pz) < roads.half_width - 0.5 or town.street(px, pz) > 0.2) continue;

                    add(.kerb, px, pz, std.math.atan2(-dz, dx), 0.37, 0.29, 0);
                }
            }

            walked += long;
        }
    }
}

fn blocks(rest: bool) void {
    for (parts.list.items) |p| {
        if (p.inside or p.shape == .gable) continue;

        const ground = land.height((p.min.x + p.max.x) / 2, (p.min.z + p.max.z) / 2);

        if (p.min.y > ground + 6 or (p.max.y < ground + 0.15 or p.min.y > ground + 2.3) != rest) continue;

        mark(p.min.x - 0.4, p.min.z - 0.4, p.max.x + 0.4, p.max.z + 0.4);
    }
}

fn footprints(spare: []const [3]f32) void {
    const pad = land.runway_pad;

    blocks(false);

    mark(-357, -39, -237, 61);

    for (parts.rooms.items) |r| mark(r.min.x, r.min.z, r.max.x, r.max.z);
    for (spare) |s| mark(s[0] - s[2], s[1] - s[2], s[0] + s[2], s[1] + s[2]);
    yards();
    dress.apron();
    mark(pad.x - 440, pad.z - 30, pad.x + 440, pad.z + 30);
    mark(-585, 414, -216, 545);
    doorsteps();
    for (parts.doors.items) |d| mark(d.pos.x - 1.4, d.pos.z - 1.4, d.pos.x + 1.4, d.pos.z + 1.4);
    dress.streetsAndSquare(spare);
    for (parts.doors.items) |d| mark(d.pos.x - 2.4, d.pos.z - 2.4, d.pos.x + 2.4, d.pos.z + 2.4);
    corners();
    kerbs();
    blocks(true);
}

pub fn open(x: f32, z: f32, r: f32) bool {
    return town.paving(x, z, 0) < 0.02 and roads.distance(x, z) > roads.half_width + 1.2 + r and land.paved(x, z) < 0.02 and town.street(x, z) < 0.02 and !beds.taken(x, z, r);
}

fn forest(c: Cell) void {
    const f = land.forest(c.x, c.z);

    if (f < 0.05 or hash(c.ix, c.iz, 3) > 0.08 + 0.88 * tr.smooth(0.04, 0.44, f)) return;

    const s = slope(c.x, c.z);

    if (s > 1.65 or scene.kept(c.x, c.z) or !open(c.x, c.z, 1.6)) return;

    const grove = tr.fbm(c.x * 0.021 + 7, c.z * 0.021 + 4);
    const high = hash(c.ix, c.iz, 4);
    const yaw = hash(c.ix, c.iz, 5) * 6.28;
    const grown = (0.62 + 0.38 * f) * (0.86 + 0.42 * grove);
    const kind = hash(c.ix, c.iz, 7);
    const lush = tr.smooth(0.40, 0.60, tr.fbm(c.x * 0.0105 + 71, c.z * 0.0105 + 29));

    const glade = 0.8 * tr.smooth(0.66, 0.76, tr.fbm(c.x * 0.031 + 19, c.z * 0.031 + 57));

    if (glade > hash(c.ix, c.iz, 9)) return;

    const tall = 1 + 0.75 * high * high * high;
    const low = 0.12 + s * 0.35;

    if (kind < @as(f32, if (land.height(c.x, c.z) < 48) 0.15 else 0.06)) return add(.palm, c.x, c.z, yaw, 1.05 + 0.5 * high, 0.15, 1);
    if (kind < 0.24) return add(.slender, c.x, c.z, yaw, @max(0.8, grown) * (1.05 + 0.5 * high), low, 1);
    if (kind < 0.34) return add(.pine, c.x, c.z, yaw, grown * (1.2 + 0.7 * high), low, 1);
    if (kind < 0.42) return add(.olive, c.x, c.z, yaw, grown * (1.0 + 0.55 * high), low, 1);

    if (kind < 0.45 + 0.42 * lush) add(.broad, c.x, c.z, yaw, grown * 1.12 * tall, low, 1) else add(.oak, c.x, c.z, yaw, grown * 1.22 * tall, low, 1);
}

fn nursery() void {
    for (0..27) |j| {
        const iz: i32 = @intCast(j);

        for (0..27) |i| {
            const ix: i32 = @intCast(i);
            const x = -276 + (@as(f32, @floatFromInt(ix)) + hash(ix, iz, 189) - 13.5) * 3.1;
            const z = 132 + (@as(f32, @floatFromInt(iz)) + hash(ix, iz, 190) - 13.5) * 3.1;

            saplings(.{ .x = x, .z = z, .ix = ix, .iz = iz });
        }
    }
}

fn saplings(c: Cell) void {
    const out = std.math.hypot(c.x + 276, c.z - 132);

    if (out > 40 or std.math.hypot(c.x + 264, c.z - 100) < 9 or hash(c.ix, c.iz, 191) > 0.62 - out * 0.008) return;
    if (land.height(c.x, c.z) < 12 or slope(c.x, c.z) > 1.7 or !open(c.x, c.z, 1.2)) return;

    const pick = hash(c.ix, c.iz, 192);
    const size = hash(c.ix, c.iz, 193);
    const yaw = hash(c.ix, c.iz, 194) * 6.28;

    add(if (pick < 0.46) .slender else if (pick < 0.74) .broad else if (pick < 0.90) .oak else .palm, c.x, c.z, yaw, 0.34 + 0.26 * size, 0.1, 0.6);
}

fn dryland(c: Cell) void {
    const f = land.forest(c.x, c.z);

    if (f > 0.3 or land.field(c.x, c.z).on > 0) return;

    const patch = tr.smooth(0.46, 0.68, tr.fbm(c.x * 0.013 + 51, c.z * 0.013 + 27));
    const h = land.height(c.x, c.z);

    if (hash(c.ix, c.iz, 13) > (0.012 + patch * 0.13) * tr.smooth(2.5, 6, h) or slope(c.x, c.z) > 0.8 or scene.kept(c.x, c.z) or !open(c.x, c.z, 2.2)) return;

    const pick = hash(c.ix, c.iz, 14);
    const size = hash(c.ix, c.iz, 15);
    const yaw = hash(c.ix, c.iz, 16) * 6.28;

    const pines = 0.02 + 0.74 * tr.smooth(0.54, 0.64, tr.fbm(c.x * 0.0085 + 13, c.z * 0.0085 + 41));

    if (pick > 0.93) add(.palm, c.x, c.z, yaw, 0.8 + 0.5 * size, 0.1, 1) else if (pick > 0.60) add(.oak, c.x, c.z, yaw, 0.95 + 0.6 * size, 0.12, 1) else if (pick < pines * 0.6) add(.pine, c.x, c.z, yaw, 0.85 + 0.75 * size, 0.15, 1) else add(.olive, c.x, c.z, yaw, 0.85 + 0.75 * size, 0.12, 1);
}

fn palms(c: Cell) void {
    const h = land.height(c.x, c.z);
    const shore = land.shoreward(c.x, c.z);

    if (h < 2.4 or h > 26 or shore > 210 or land.forest(c.x, c.z) > 0.35 or land.field(c.x, c.z).on > 0) return;

    const stand = tr.smooth(0.48, 0.60, tr.fbm(c.x * 0.019 + 17, c.z * 0.019 + 83)) * (1 - tr.smooth(50, 170, shore));
    const settled = 1 - tr.smooth(30, 190, @min(std.math.hypot(c.x - 600, c.z - 90), std.math.hypot(c.x + 660, c.z - 110)));

    if (hash(c.ix, c.iz, 73) > @max(stand * 0.19, settled * 0.055) or slope(c.x, c.z) > 0.6 or scene.kept(c.x, c.z) or !open(c.x, c.z, 1)) return;

    add(.palm, c.x, c.z, hash(c.ix, c.iz, 74) * 6.28, 0.78 + 0.5 * hash(c.ix, c.iz, 75), 0.12, 1);
}

fn brush(c: Cell) void {
    const f = land.forest(c.x, c.z);
    const h = land.height(c.x, c.z);

    if (land.field(c.x, c.z).on > 0) return;

    const patch = tr.smooth(0.4, 0.66, tr.fbm(c.x * 0.034 + 5, c.z * 0.034 + 71));
    const rim = 1 - @abs(f * 2 - 0.9);
    const coast = (1 - tr.smooth(60, 190, land.shoreward(c.x, c.z))) * tr.smooth(0.34, 0.56, tr.fbm(c.x * 0.022 + 15, c.z * 0.022 + 38));
    const want = @max(@max(f * 0.34, coast * 0.6), @max(rim * 0.34, patch * 0.24)) * tr.smooth(1.6, 3.4, h);

    if (hash(c.ix, c.iz, 23) > want or scene.kept(c.x, c.z) or !open(c.x, c.z, 0.9)) return;

    const s = slope(c.x, c.z);

    if (s > 1.4) return;

    const pick = hash(c.ix, c.iz, 24);
    const size = 0.75 + 0.75 * hash(c.ix, c.iz, 25);
    const yaw = hash(c.ix, c.iz, 26) * 6.28;

    if (f > 0.25) add(if (pick < 0.86) .bush else .shrub, c.x, c.z, yaw, size * 1.15, 0.1 + s * 0.3, 0) else if (pick < 0.16) add(.shrub, c.x, c.z, yaw, size, 0.08 + s * 0.2, 0) else if (pick < 0.24) add(.rbush, c.x, c.z, yaw, size, 0.08 + s * 0.2, 0) else if (pick < 0.72) add(.leafy, c.x, c.z, yaw, size * 0.95, 0.08 + s * 0.3, 0) else if (pick < 0.86) add(.shrub, c.x, c.z, yaw, size * 1.3, 0.1 + s * 0.2, 0) else if (land.jungle(c.x, c.z) > 0.12) add(.bush, c.x, c.z, yaw, size * 0.8, 0.1 + s * 0.3, 0);
}

fn stones(c: Cell) void {
    const s = slope(c.x, c.z);
    const steep = @max(tr.smooth(0.5, 1.0, s), land.cliff(c.x, c.z) * 0.7);
    const patch = tr.smooth(0.5, 0.7, tr.fbm(c.x * 0.027 + 91, c.z * 0.027 + 13));
    const shore = 1 - tr.smooth(3, 7, land.height(c.x, c.z));

    if (hash(c.ix, c.iz, 33) > steep * 0.5 + patch * 0.16 + shore * patch * 0.4 or scene.kept(c.x, c.z) or !open(c.x, c.z, 2.4)) return;
    if (land.field(c.x, c.z).on > 0) return;

    const pick = hash(c.ix, c.iz, 34);
    const size = hash(c.ix, c.iz, 35);
    const yaw = hash(c.ix, c.iz, 36) * 6.28;
    const near = roads.distance(c.x, c.z);

    if (steep > 0.35 and s > 0.5 and pick < 0.4 and near > 16) {
        add(.crag, c.x, c.z, yaw, 2.2 + 2.4 * size * size, 0.7 + s * 2.2, 3);
    } else if (pick < 0.62 and s > 0.45) {
        add(.boulder, c.x, c.z, yaw, 0.8 + 1.1 * size, 0.42 + s * 0.9, 1.5);
    } else if (pick < 0.82) {
        add(.rock, c.x, c.z, yaw, 0.7 + 1.1 * size, 0.2 + s * 0.8, 1.2);
    } else {
        add(.boulder, c.x, c.z, yaw, 0.9 + 1.2 * size, 0.42 + s * 1.0, 1.6);
    }
}

fn gardens(c: Cell) void {
    if (town.floor(c.x, c.z, 0) <= 0 or !open(c.x, c.z, 0.7)) return;

    const strip = @abs(town.lane(c.x, c.z) - 22.5) < 3;
    const pick = hash(c.ix, c.iz, 43);

    if (pick > if (strip) @as(f32, 0.92) else 0.64) return;

    const kind = hash(c.ix, c.iz, 44);
    const size = hash(c.ix, c.iz, 45);
    const yaw = hash(c.ix, c.iz, 46) * 6.28;

    if (!strip and kind > 0.5) {
        const low = [_]K{ .rbush, .shrub, .rbush, .geranium, .bougain, .shrub, .barrel, .rbush, .shrub, .crates };

        add(low[@intFromFloat((kind - 0.5) * 19.99)], c.x, c.z, yaw, 0.75 + 0.5 * size, 0.06, 0.6);

        return;
    }

    if (kind < 0.26) add(.palm, c.x, c.z, yaw, 0.75 + 0.45 * size, 0.1, 1) else if (kind < 0.36) add(.oak, c.x, c.z, yaw, 0.8 + 0.4 * size, 0.1, 1) else if (kind < 0.46) add(.lemon, c.x, c.z, yaw, 0.85 + 0.4 * size, 0.1, 1) else if (kind < 0.6) add(.olive, c.x, c.z, yaw, 0.8 + 0.3 * size, 0.1, 1.5) else if (kind < 0.8) add(.rbush, c.x, c.z, yaw, 0.7 + 0.4 * size, 0.08, 0) else add(.geranium, c.x, c.z, yaw, 0.9 + 0.5 * size, 0.04, 0);
}

fn boundary(p: look.Plot, seed: i32) void {
    for (0..2) |s| {
        const sign: f32 = if (s == 0) -1 else 1;

        for ([_]bool{ true, false }) |along| {
            const length = if (along) p.hx else p.hz;
            const n: usize = @min(max_run, @as(usize, @intFromFloat(length * 2 / 3.9)));
            var stands: [max_run + 2]bool = @splat(false);

            for (0..n) |k| {
                const at = spot(p, length, sign, along, k);

                stands[k + 1] = kept(seed, s, along, k, at) and slope(at[0], at[1]) < 0.3;
            }

            for (0..n) |k| {
                const at = spot(p, length, sign, along, k);

                if (!kept(seed, s, along, k, at)) continue;

                const x = at[0];
                const z = at[1];
                const ax: f32 = if (along) 2 else 0;
                const az: f32 = if (along) 0 else 2;
                const tilt = @abs(land.height(x + ax, z + az) - land.height(x - ax, z - az));
                const lean = @abs(land.height(x + az * 0.2, z + ax * 0.2) - land.height(x - az * 0.2, z - ax * 0.2));

                if (stands[k + 1] and (stands[k] or stands[k + 2])) add(.wall, x, z, if (along) 0 else half_pi, 1, 0.12 + tilt * 0.5 + lean * 0.5, 0);
                mark(x - @as(f32, if (along) 1.6 else 0.3), z - @as(f32, if (along) 0.3 else 1.6), x + @as(f32, if (along) 1.6 else 0.3), z + @as(f32, if (along) 0.3 else 1.6));
            }
        }
    }
}

const max_run = 160;

fn spot(p: look.Plot, length: f32, sign: f32, along: bool, k: usize) [2]f32 {
    const t = -length + (@as(f32, @floatFromInt(k)) + 0.5) * 3.9;

    return .{ if (along) p.x + t else p.x + sign * (p.hx + 1.6), if (along) p.z + sign * (p.hz + 1.6) else p.z + t };
}

fn kept(seed: i32, s: usize, along: bool, k: usize, at: [2]f32) bool {
    const run: i32 = @intCast(k / 5);

    if (hash(run + seed * 31, @intCast(s * 2 + @intFromBool(along)), 53) < 0.2 or k % 11 == 6) return false;

    return land.height(at[0], at[1]) >= land.sea_level + 1.4 and open(at[0], at[1], 0.6);
}

fn orchard(p: look.Plot, seed: i32) void {
    const nx: i32 = @intFromFloat(p.hx * 2 / 7.5 - 1);
    const nz: i32 = @intFromFloat(p.hz * 2 / 7 - 1);
    var iz: i32 = 0;

    while (iz < nz) : (iz += 1) {
        var ix: i32 = 0;

        while (ix < nx) : (ix += 1) {
            if (hash(ix, iz, 61 + @as(u32, @intCast(seed))) < 0.1) continue;

            const x = p.x - p.hx + 7 + 7.5 * @as(f32, @floatFromInt(ix)) + hash(ix, iz, 62) * 0.9;
            const z = p.z - p.hz + 7 + 7 * @as(f32, @floatFromInt(iz)) + hash(ix, iz, 63) * 0.9;

            if (open(x, z, 1.8)) add(.olive, x, z, hash(ix, iz, 64) * 6.28, 0.85 + 0.35 * hash(ix, iz, 65), 0.1, 1);
        }
    }
}

const strips = [_][4]f32{ .{ -585, 487, -216, 538 }, .{ -870, 530, 10, 590 } };

fn pasture(c: Cell) void {
    const high = land.height(c.x, c.z) - land.sea_level;

    if (high > 1 and high < 4.6 and hash(c.ix, c.iz, 82) < 0.16 and slope(c.x, c.z) < 0.4 and open(c.x, c.z, 1)) {
        const size = 0.25 + 0.6 * hash(c.ix, c.iz, 85);

        return add(.rock, c.x, c.z, hash(c.ix, c.iz, 86) * 6.28, size, 0.4 * size, 0.7);
    }

    if (land.forest(c.x, c.z) > 0.22 or land.height(c.x, c.z) < 5.5 or land.field(c.x, c.z).on > 0 or land.airside(c.x, c.z) > 0) return;

    const drift = tr.smooth(0.40, 0.62, tr.fbm(c.x * 0.011 + 33, c.z * 0.011 + 58));

    if (hash(c.ix, c.iz, 83) > 0.2 + 0.5 * drift) return;

    const s = slope(c.x, c.z);

    if (s > 0.5 or !open(c.x, c.z, 3.4) or scene.kept(c.x, c.z) or roads.distance(c.x, c.z) < roads.half_width + 5) return;

    const grown = hash(c.ix, c.iz, 85);
    const scale = 0.5 + 1.5 * grown * grown * grown;
    const grey = hash(c.ix, c.iz, 84) > 0.45;

    if (grey) add(.boulder, c.x, c.z, hash(c.ix, c.iz, 86) * 6.28, 0.7 + 1.2 * grown * grown, 0.4 + s * 1.0, 1.1) else add(.rock, c.x, c.z, hash(c.ix, c.iz, 86) * 6.28, scale, 0.42 * scale + s * 0.8, 1.1 * scale);

    const n: usize = @intFromFloat(0.6 + hash(c.ix, c.iz, 87) * 2.3);

    for (0..n) |k| {
        const salt: u32 = 88 + @as(u32, @intCast(k)) * 4;
        const turn = hash(c.ix, c.iz, salt) * 6.28;
        const away = 1.5 * scale + 0.4 + 2.6 * hash(c.ix, c.iz, salt + 1);
        const x = c.x + @cos(turn) * away;
        const z = c.z + @sin(turn) * away;
        const size = 0.2 + 0.42 * hash(c.ix, c.iz, salt + 2);

        if (open(x, z, 0.2)) add(if (k == 0) .rock else .boulder, x, z, hash(c.ix, c.iz, salt + 3) * 6.28, size, 0.35 * size + slope(x, z) * 0.5, 0.6);
    }
}

fn blossom(c: Cell) void {
    if (land.forest(c.x, c.z) > 0.2 or land.height(c.x, c.z) < 5.5 or land.airside(c.x, c.z) > 0 or land.field(c.x, c.z).on > 0) return;

    const drift = tr.smooth(0.52, 0.66, tr.fbm(c.x * 0.017 + 63, c.z * 0.017 + 11));

    if (hash(c.ix, c.iz, 93) > drift * 0.06 or slope(c.x, c.z) > 0.6 or !open(c.x, c.z, 0.6)) return;

    add(if (hash(c.ix, c.iz, 96) < 0.24) .yellow else .daisy, c.x, c.z, hash(c.ix, c.iz, 94) * 6.28, 0.42 + 0.2 * hash(c.ix, c.iz, 95), 0.02 + slope(c.x, c.z) * 0.2, 0);
}

fn offRoad(p: beds.Plant) bool {
    if (table[p.kind].collide != .trunk) return true;
    return roads.distance(p.pos.x, p.pos.z) >= roads.half_width + 6 and trails.distance(p.pos.x, p.pos.z) >= 6;
}

fn hillside(p: beds.Plant) bool {
    if (!offRoad(p)) return false;
    const x = p.pos.x;
    const z = p.pos.z;
    // Open connected clearings on the gentler benches. Keep continuous
    // canopy on the steep faces and groups of trees between clearings.
    const grade = slope(x, z);
    if (grade >= 0.46) return true;
    const grove = tr.fbm(x * 0.018 + 7, z * 0.018 + 4);
    return grove >= 0.50 - 0.14 * tr.smooth(0.20, 0.46, grade);
}

fn woodland(p: beds.Plant) bool {
    return land.forest(p.pos.x, p.pos.z) >= 0.12;
}

pub fn verge(p: beds.Plant) bool {
    if (table[p.kind].collide != .trunk) return true;
    const gap = roads.distance(p.pos.x, p.pos.z) - roads.half_width;
    return gap >= 6 and (gap <= 9 or woodland(p)) and trails.distance(p.pos.x, p.pos.z) >= 6;
}

pub fn plant(spare: []const [3]f32) void {
    beds.lawns = &strips;
    footprints(spare);
    scene.set();
    const fields = beds.list.items.len;

    for (look.plots, 0..) |p, i| {
        boundary(p, @intCast(i));

        if (p.crop == .grove) orchard(p, @intCast(i));
    }

    beds.gates(fields, @backingInt(K.wall), 5, 12);
    dress.outside();

    const gardens_start = beds.list.items.len;
    grid(4.2, 41, gardens);
    beds.select(gardens_start, offRoad);
    const stones_start = beds.list.items.len;
    grid(13, 31, stones);
    bed.clearStones(stones_start, roads, 1, null);
    const palms_start = beds.list.items.len;
    grid(6.8, 71, palms);
    beds.select(palms_start, offRoad);
    beds.stands(palms_start, 12.3, woodland);
    const forest_start = beds.list.items.len;
    grid(7.2, 1, forest);
    beds.select(forest_start, hillside);
    nursery();
    const dryland_start = beds.list.items.len;
    grid(8.6, 11, dryland);
    beds.select(dryland_start, offRoad);
    beds.stands(dryland_start, 21, woodland);
    grid(6.4, 21, brush);
    const pasture_start = beds.list.items.len;
    grid(17, 81, pasture);
    bed.clearStones(pasture_start, roads, 1, null);
    grid(6.2, 91, blossom);
}
