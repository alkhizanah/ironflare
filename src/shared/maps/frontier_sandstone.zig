const std = @import("std");
const api = @import("api.zig");
const roadside = @import("desert_race_roadside.zig");

pub const Asset = enum { escarpment, broken_cliff, shelf, fracture, slab, blocks, shard, talus, mesa, spire, scrub, dry_grass, quiver_tree, othonna, cut, buttress, bedrock, debris, dense_othonna, skyline_mesa, skyline_apron, strata, ledge, fallen_block, succulent, boulder_01, bend_brush, bend_grass, bend_cliff, bend_shelf, bend_block, bend_cactus, brush_clump, grass_tuft, distant_scrub, distant_talus, shoulder_block, eroded_shelf, pale_bench, wall_ledge, mesa_foot, sage_b, sage_far, straw, mesquite, mesa_a, mesa_b };

pub const props = [_]api.Info{
    .{ .file = "frontier_ph/escarpment.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -19.730, -1.442, -7.684 }, .max = .{ 16.550, 14.929, 8.082 } },
    .{ .file = "frontier_ph/broken_cliff.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -6.192, -0.692, -3.402 }, .max = .{ 6.209, 7.494, 3.377 } },
    .{ .file = "frontier_ph/shelf.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -5.074, -0.036, -2.662 }, .max = .{ 5.056, 4.056, 2.679 } },
    .{ .file = "frontier_ph/fracture.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.507, -0.250, -1.861 }, .max = .{ 2.507, 4.198, 1.861 } },
    .{ .file = "frontier_ph/slab.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -1.255, -0.050, -0.596 }, .max = .{ 1.257, 0.819, 0.613 } },
    .{ .file = "frontier_ph/blocks.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -1.257, -0.023, -1.234 }, .max = .{ 1.259, 1.868, 1.239 } },
    .{ .file = "frontier_ph/shard.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -0.676, -0.003, -0.368 }, .max = .{ 0.682, 0.516, 0.360 } },
    .{ .file = "frontier_ph/talus.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.313, -0.104, -1.879 }, .max = .{ 2.313, 0.387, 1.929 } },
    .{ .file = "frontier_ph/mesa.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -33.501, -2.292, -16.948 }, .max = .{ 28.233, 23.684, 17.897 } },
    .{ .file = "frontier_ph/spire.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.451, -0.126, -2.542 }, .max = .{ 2.449, 9.980, 2.531 } },
    .{ .file = "frontier_ph/scrub.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.258, -0.055, -0.333 }, .max = .{ 0.258, 0.525, 0.331 } },
    .{ .file = "frontier_ph/dry_grass.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.084, -0.021, -0.100 }, .max = .{ 0.084, 0.436, 0.100 } },
    .{ .file = "frontier_ph/quiver_tree.glb", .scale = 1, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -0.605, -0.029, -0.520 }, .max = .{ 0.614, 3.015, 0.557 } },
    .{ .file = "frontier_ph/othonna.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.328, -0.030, -0.264 }, .max = .{ 0.328, 1.122, 0.284 } },
    .{ .file = "frontier_sections/cut.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -13.654, -0.226, -4.159 }, .max = .{ 13.614, 10.159, 4.274 } },
    .{ .file = "frontier_sections/buttress.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -5.776, -0.629, -2.854 }, .max = .{ 5.787, 6.813, 2.837 } },
    .{ .file = "frontier_sections/bedrock.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.231, -0.221, -1.914 }, .max = .{ 2.237, 3.731, 1.886 } },
    .{ .file = "frontier_sections/debris.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.261, -0.057, -1.879 }, .max = .{ 2.313, 0.305, 1.929 } },
    .{ .file = "frontier_sections/dense_othonna.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.385, -0.027, -0.420 }, .max = .{ 0.389, 1.446, 0.443 } },
    .{ .file = "frontier_ph/mesa.lod2.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -33.501, -2.292, -16.948 }, .max = .{ 28.233, 23.684, 17.897 } },
    .{ .file = "frontier_ph/escarpment.lod2.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -19.730, -1.442, -7.684 }, .max = .{ 16.550, 14.929, 8.082 } },
    .{ .file = "frontier_study/strata.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -10.504, -0.149, -3.232 }, .max = .{ 10.488, 6.726, 3.316 } },
    .{ .file = "frontier_study/ledge.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -3.220, -0.030, -1.755 }, .max = .{ 3.206, 3.458, 1.734 } },
    .{ .file = "frontier_study/fallen_block.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -1.299, -0.097, -1.106 }, .max = .{ 1.301, 1.633, 1.106 } },
    .{ .file = "frontier_study/succulent.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.291, 0.0, -0.289 }, .max = .{ 0.291, 0.351, 0.289 } },
    .{ .file = "frontier_study/boulder_01.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -0.634, -0.074, -0.891 }, .max = .{ 0.636, 0.925, 0.909 } },
    .{ .file = "frontier_bend/bend_brush.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.81, -0.025, -0.94 }, .max = .{ 1.07, 0.74, 0.75 } },
    .{ .file = "frontier_bend/bend_grass.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.50, -0.025, -0.50 }, .max = .{ 0.50, 0.60, 0.50 } },
    .{ .file = "frontier_bend/bend_cliff.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -10.61, -1.30, -3.77 }, .max = .{ 10.05, 9.76, 3.73 } },
    .{ .file = "frontier_bend/bend_shelf.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -4.65, -1.36, -2.67 }, .max = .{ 4.44, 3.43, 2.67 } },
    .{ .file = "frontier_bend/bend_block.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -0.87, -0.38, -0.65 }, .max = .{ 0.87, 0.73, 0.65 } },
    .{ .file = "frontier_bend/bend_cactus.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.56, -0.08, -0.18 }, .max = .{ 0.59, 0.91, 0.19 } },
    .{ .file = "frontier_bend/bend_brush.lod1.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = true, .min = .{ -0.81, -0.025, -0.94 }, .max = .{ 1.07, 0.74, 0.75 } },
    .{ .file = "frontier_bend/bend_grass.lod1.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.50, -0.025, -0.50 }, .max = .{ 0.50, 0.60, 0.50 } },
    .{ .file = "frontier_bend/bend_brush.lod2.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = true, .min = .{ -0.81, -0.025, -0.94 }, .max = .{ 1.07, 0.74, 0.75 } },
    .{ .file = "frontier_ph/talus.lod2.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -2.313, -0.104, -1.879 }, .max = .{ 2.313, 0.387, 1.929 } },
    .{ .file = "frontier_bend/bend_block.lod1.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -0.87, -0.38, -0.65 }, .max = .{ 0.87, 0.73, 0.65 } },
    .{ .file = "frontier_ph/shelf.lod1.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -5.074, -0.036, -2.662 }, .max = .{ 5.056, 4.056, 2.679 } },
    .{ .file = "frontier_bend/bend_shelf.lod1.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -4.65, -1.36, -2.67 }, .max = .{ 4.44, 3.43, 2.67 } },
    .{ .file = "frontier_bend/bend_cliff.lod1.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -10.61, -1.30, -3.77 }, .max = .{ 10.05, 9.76, 3.73 } },
    .{ .file = "frontier_ph/escarpment.lod1.glb", .scale = 1, .collide = .none, .group = .rock, .foliage = false, .min = .{ -19.730, -1.442, -7.684 }, .max = .{ 16.550, 14.929, 8.082 } },
    .{ .file = "desert_race_road/sage_b.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = true, .min = .{ -1.098, -0.115, -1.243 }, .max = .{ 2.092, 1.256, 1.146 } },
    .{ .file = "desert_race_road/sage_far.glb", .scale = 1, .collide = .none, .group = .street, .foliage = true, .min = .{ -2.464, -0.105, -1.383 }, .max = .{ 2.721, 1.089, 1.712 } },
    .{ .file = "desert_race_road/straw.glb", .scale = 1, .collide = .none, .group = .ground, .foliage = true, .min = .{ -0.846, -0.057, -0.637 }, .max = .{ 0.949, 0.643, 0.645 } },
    .{ .file = "desert_race_road/mesquite.glb", .scale = 1, .collide = .none, .group = .tree, .foliage = true, .min = .{ -2.399, -0.200, -1.846 }, .max = .{ 2.446, 5.008, 2.039 } },
    .{ .file = "desert_race_road/mesa_a.glb", .scale = 1, .collide = .none, .group = .building, .foliage = false, .min = .{ -63.482, 0.000, -36.006 }, .max = .{ 72.110, 28.600, 39.218 } },
    .{ .file = "desert_race_road/mesa_b.glb", .scale = 1, .collide = .none, .group = .building, .foliage = false, .min = .{ -95.713, 0.000, -48.302 }, .max = .{ 114.318, 32.933, 51.830 } },
};

const circuit = @import("circuits.zig").desert;

const Formation = struct {
    rock: Asset,
    x: f32,
    z: f32,
    yaw: f32,
    scale: f32,
    sink: f32 = 0.65,
};

// The lower beds run between the existing tall silhouettes. Leave openings
// into the basin and the wash where the road naturally crosses a drainage.
const lower_beds = [_]Formation{
    // The start straight crosses the toe of two fans.
    .{ .rock = .mesa_foot, .x = -131, .z = -175, .yaw = 0.18, .scale = 1.08, .sink = 3.25 },
    .{ .rock = .eroded_shelf, .x = -117, .z = -143, .yaw = -0.29, .scale = 1.38, .sink = 1.16 },
    .{ .rock = .pale_bench, .x = -106, .z = -136.8, .yaw = 0.26, .scale = 1.04, .sink = 0.63 },
    .{ .rock = .wall_ledge, .x = -101, .z = -91, .yaw = 2.9, .scale = 0.93, .sink = 2.0 },
    .{ .rock = .eroded_shelf, .x = -84, .z = -102.0, .yaw = 2.54, .scale = 1.19, .sink = 0.9 },
    .{ .rock = .pale_bench, .x = -72, .z = -140, .yaw = 0.11, .scale = 1.56, .sink = 0.88 },
    .{ .rock = .wall_ledge, .x = -52, .z = -150, .yaw = -0.28, .scale = 1.10, .sink = 1.97 },
    .{ .rock = .eroded_shelf, .x = -42, .z = -138.8, .yaw = -0.41, .scale = 1.15, .sink = 0.67 },
    .{ .rock = .pale_bench, .x = -26, .z = -95, .yaw = 2.82, .scale = 1.35, .sink = 0.81 },
    .{ .rock = .mesa_foot, .x = -4, .z = -66, .yaw = -2.94, .scale = 1.10, .sink = 4.4 },
    .{ .rock = .wall_ledge, .x = 9, .z = -152, .yaw = 0.19, .scale = 1.05, .sink = 2.47 },
    .{ .rock = .eroded_shelf, .x = 13.7, .z = -137.7, .yaw = -0.52, .scale = 1.17, .sink = 1.07 },
    .{ .rock = .pale_bench, .x = 23, .z = -99, .yaw = 2.74, .scale = 1.37, .sink = 0.67 },

    // Thin ledges interrupt the sand apron below the upper cut.
    .{ .rock = .eroded_shelf, .x = 140, .z = -55, .yaw = 1.80, .scale = 1.48, .sink = 1.45 },
    .{ .rock = .pale_bench, .x = 187, .z = -69, .yaw = -1.16, .scale = 1.58, .sink = 0.93 },
    .{ .rock = .eroded_shelf, .x = 187, .z = -27, .yaw = -1.45, .scale = 1.43, .sink = 0.98 },
    .{ .rock = .pale_bench, .x = 150.9, .z = 37.1, .yaw = 1.91, .scale = 1.1, .sink = 0.52 },
    .{ .rock = .eroded_shelf, .x = 163, .z = 77, .yaw = -2.18, .scale = 1.42, .sink = 1.04 },
    .{ .rock = .pale_bench, .x = 155, .z = 105, .yaw = -2.22, .scale = 1.43, .sink = 0.94 },

    // The basin rim has a broken upper bench with lower shelves at its toe.
    .{ .rock = .wall_ledge, .x = 112, .z = 153, .yaw = -2.79, .scale = 1.17, .sink = 2.61 },
    .{ .rock = .eroded_shelf, .x = 105, .z = 138.2, .yaw = -2.85, .scale = 1.12, .sink = 0.89 },
    .{ .rock = .pale_bench, .x = 72, .z = 110, .yaw = 0.21, .scale = 1.71, .sink = 0.73 },
    .{ .rock = .mesa_foot, .x = 58, .z = 166, .yaw = 2.96, .scale = 1.13, .sink = 3.85 },
    .{ .rock = .eroded_shelf, .x = 32, .z = 151.2, .yaw = 2.76, .scale = 1.35, .sink = 1.14 },
    .{ .rock = .wall_ledge, .x = 18, .z = 109, .yaw = -0.19, .scale = 0.95, .sink = 2.05 },
    .{ .rock = .pale_bench, .x = 7.4, .z = 118, .yaw = 0.31, .scale = 1.18, .sink = 0.63 },
    .{ .rock = .wall_ledge, .x = -25, .z = 156, .yaw = 2.7, .scale = 1.02, .sink = 2.69 },
    .{ .rock = .eroded_shelf, .x = -44, .z = 143.8, .yaw = 2.39, .scale = 1.30, .sink = 0.95 },
    .{ .rock = .pale_bench, .x = -58, .z = 87, .yaw = 0.57, .scale = 1.50, .sink = 0.88 },

    // Gravel fans descend in steps along the west bank and final turn.
    .{ .rock = .wall_ledge, .x = -92, .z = 61, .yaw = 0.16, .scale = 1.16, .sink = 2.14 },
    .{ .rock = .pale_bench, .x = -107, .z = 67, .yaw = 0.33, .scale = 1.24, .sink = 0.68 },
    .{ .rock = .eroded_shelf, .x = -119, .z = 104, .yaw = 2.76, .scale = 1.34, .sink = 0.92 },
    .{ .rock = .wall_ledge, .x = -148, .z = 101, .yaw = 2.11, .scale = 1.05, .sink = 2.24 },
    .{ .rock = .pale_bench, .x = -116, .z = 42, .yaw = -0.85, .scale = 1.53, .sink = 1.19 },
    .{ .rock = .mesa_foot, .x = -188, .z = 84, .yaw = 1.52, .scale = 1.14, .sink = 3.05 },
    .{ .rock = .pale_bench, .x = -172, .z = 52, .yaw = 1.95, .scale = 1.22, .sink = 0.84 },
    .{ .rock = .wall_ledge, .x = -144, .z = 7, .yaw = -1.23, .scale = 1.09, .sink = 2.25 },
    .{ .rock = .eroded_shelf, .x = -154, .z = 11.8, .yaw = -1.32, .scale = 1.38, .sink = 1.16 },
    .{ .rock = .pale_bench, .x = -194, .z = 3.8, .yaw = 1.61, .scale = 1.43, .sink = 0.58 },
    .{ .rock = .pale_bench, .x = -157, .z = -19.4, .yaw = -1.51, .scale = 1.37, .sink = 0.81 },
    .{ .rock = .wall_ledge, .x = -144, .z = -45, .yaw = -1.84, .scale = 1.23, .sink = 2.80 },
    .{ .rock = .eroded_shelf, .x = -153, .z = -51.9, .yaw = -1.43, .scale = 1.50, .sink = 0.97 },
    .{ .rock = .pale_bench, .x = -185, .z = -88.1, .yaw = 0.98, .scale = 1.33, .sink = 0.69 },
    .{ .rock = .wall_ledge, .x = -125, .z = -81, .yaw = -2.51, .scale = 1.13, .sink = 2.1 },
    .{ .rock = .pale_bench, .x = -118, .z = -88, .yaw = -2.55, .scale = 1.47, .sink = 0.82 },
    .{ .rock = .cut, .x = 185, .z = -35, .yaw = -1.43, .scale = 0.98, .sink = 0.9 },
};

const formations = [_]Formation{
    // 0–145 m. Open bajada with a distant mesa and small wash outcrops.
    .{ .rock = .mesa, .x = 234, .z = -217, .yaw = -0.92, .scale = 1.93, .sink = 4.8 },
    .{ .rock = .mesa, .x = 257, .z = -182, .yaw = -1.35, .scale = 1.58, .sink = 4.4 },
    .{ .rock = .escarpment, .x = 197, .z = -187, .yaw = -1.04, .scale = 1.04, .sink = 1.9 },
    // 63–113 m. An eroded ledge backs the wash, with its debris fan below.
    .{ .rock = .strata, .x = 49, .z = -143, .yaw = -0.37, .scale = 1.45, .sink = 1.87 },
    .{ .rock = .strata, .x = 74, .z = -152, .yaw = -0.15, .scale = 1.18, .sink = 0.93 },
    .{ .rock = .ledge, .x = 37, .z = -140, .yaw = -0.40, .scale = 1.50, .sink = 0.88 },
    .{ .rock = .ledge, .x = 50.8, .z = -136.7, .yaw = -0.49, .scale = 1.12, .sink = 0.72 },
    .{ .rock = .ledge, .x = 64.1, .z = -141.5, .yaw = -0.33, .scale = 1.76, .sink = 0.92 },
    .{ .rock = .boulder_01, .x = 31.2, .z = -132.6, .yaw = -0.69, .scale = 1.56, .sink = 0.23 },
    .{ .rock = .boulder_01, .x = 32.5, .z = -132.25, .yaw = 1.43, .scale = 0.33, .sink = 0.06 },
    .{ .rock = .boulder_01, .x = 33.2, .z = -132.76, .yaw = -2.75, .scale = 0.25, .sink = 0.047 },
    .{ .rock = .boulder_01, .x = 35.4, .z = -136.5, .yaw = 2.12, .scale = 0.96, .sink = 0.20 },
    .{ .rock = .fallen_block, .x = 35.8, .z = -145.1, .yaw = -0.56, .scale = 1.41, .sink = 0.36 },
    .{ .rock = .boulder_01, .x = 45.9, .z = -134.6, .yaw = -1.82, .scale = 1.18, .sink = 0.20 },
    .{ .rock = .debris, .x = 32.7, .z = -132.4, .yaw = 0.43, .scale = 1.20, .sink = 0.01 },
    .{ .rock = .debris, .x = 44.5, .z = -132.9, .yaw = 2.1, .scale = 1.22, .sink = 0.02 },
    .{ .rock = .debris, .x = 53.7, .z = -134.1, .yaw = 1.22, .scale = 1.1, .sink = 0.02 },
    .{ .rock = .strata, .x = 68, .z = -94, .yaw = -2.85, .scale = 1.63, .sink = 1.27 },
    .{ .rock = .shelf, .x = 84, .z = -86, .yaw = -2.63, .scale = 1.69, .sink = 0.54 },
    .{ .rock = .ledge, .x = 52.4, .z = -100.6, .yaw = -2.55, .scale = 1.43, .sink = 0.73 },
    .{ .rock = .ledge, .x = 66.4, .z = -100.1, .yaw = -2.69, .scale = 1.23, .sink = 0.77 },
    .{ .rock = .fallen_block, .x = 34.3, .z = -108.1, .yaw = -2.05, .scale = 0.43, .sink = 0.10 },
    .{ .rock = .debris, .x = 37.8, .z = -110.0, .yaw = -0.42, .scale = 0.65, .sink = 0.02 },
    .{ .rock = .boulder_01, .x = 43.4, .z = -109.1, .yaw = -2.70, .scale = 0.62, .sink = 0.09 },
    .{ .rock = .boulder_01, .x = 48.7, .z = -108.5, .yaw = -2.51, .scale = 1.70, .sink = 0.24 },
    .{ .rock = .fallen_block, .x = 55, .z = -108.1, .yaw = -2.80, .scale = 0.73, .sink = 0.12 },
    .{ .rock = .fallen_block, .x = 61.9, .z = -105.7, .yaw = -2.65, .scale = 0.92, .sink = 0.29 },
    .{ .rock = .fallen_block, .x = 68.5, .z = -106, .yaw = -2.21, .scale = 1.08, .sink = 0.37 },
    .{ .rock = .debris, .x = 47.1, .z = -108.1, .yaw = 2.2, .scale = 1.0, .sink = 0.03 },
    .{ .rock = .debris, .x = 58.5, .z = -106.6, .yaw = 0.9, .scale = 1.12, .sink = 0.025 },
    .{ .rock = .debris, .x = 67.6, .z = -107.9, .yaw = 1.42, .scale = 1.12, .sink = 0.03 },
    .{ .rock = .boulder_01, .x = 67, .z = -137, .yaw = 0.45, .scale = 1.22, .sink = 0.21 },

    // Existing 124–144 m bend. Exposed beds lean into the same talus apron.
    .{ .rock = .bend_cliff, .x = 87, .z = -142.5, .yaw = -0.21, .scale = 1.83, .sink = 0.83 },
    .{ .rock = .bend_cliff, .x = 116, .z = -137.8, .yaw = -0.34, .scale = 1.43, .sink = 0.83 },
    .{ .rock = .bend_shelf, .x = 76.0, .z = -142.4, .yaw = -0.22, .scale = 2.03, .sink = 0.44 },
    .{ .rock = .bend_shelf, .x = 92.5, .z = -134.2, .yaw = 0.34, .scale = 1.73, .sink = 0.81 },
    .{ .rock = .bend_shelf, .x = 107.7, .z = -129.3, .yaw = 0.42, .scale = 1.63, .sink = 1.13 },
    .{ .rock = .bend_block, .x = 72, .z = -131.2, .yaw = -0.47, .scale = 1.62, .sink = 0.28 },
    .{ .rock = .bend_block, .x = 81, .z = -131, .yaw = 1.63, .scale = 1.28, .sink = 0.31 },
    .{ .rock = .bend_block, .x = 86.4, .z = -132.9, .yaw = -0.22, .scale = 1.14, .sink = 0.34 },
    .{ .rock = .bend_block, .x = 94.8, .z = -128.8, .yaw = 0.74, .scale = 1.51, .sink = 0.36 },
    .{ .rock = .bend_block, .x = 74.2, .z = -130.5, .yaw = 1.29, .scale = 0.96, .sink = 0.04 },
    .{ .rock = .bend_block, .x = 85.5, .z = -129.2, .yaw = 2.9, .scale = 0.94, .sink = 0.031 },
    .{ .rock = .bend_block, .x = 102.5, .z = -126.4, .yaw = 1.15, .scale = 1.02, .sink = 0.042 },
    .{ .rock = .bend_shelf, .x = 84.4, .z = -98.6, .yaw = -2.85, .scale = 1.85, .sink = 0.52 },
    .{ .rock = .bend_block, .x = 83.7, .z = -105.8, .yaw = -2.43, .scale = 1.08, .sink = 0.28 },
    .{ .rock = .bend_block, .x = 98.4, .z = -101.4, .yaw = -2.83, .scale = 0.94, .sink = 0.24 },
    .{ .rock = .bend_block, .x = 78.3, .z = -108.7, .yaw = -2.87, .scale = 1.29, .sink = 0.30 },
    .{ .rock = .bend_block, .x = 101.2, .z = -99.3, .yaw = 1.6, .scale = 1.15, .sink = 0.23 },
    .{ .rock = .bend_block, .x = 81, .z = -109.4, .yaw = -0.43, .scale = 0.86, .sink = 0.028 },
    .{ .rock = .bend_block, .x = 100.6, .z = -103.2, .yaw = 0.91, .scale = 1.1, .sink = 0.036 },

    .{ .rock = .bend_cliff, .x = 100, .z = -91, .yaw = 2.82, .scale = 1.24, .sink = 0.86 },
    .{ .rock = .bend_shelf, .x = 108, .z = -91, .yaw = 2.68, .scale = 1.37, .sink = 0.69 },

    .{ .rock = .bend_cliff, .x = 134, .z = -127, .yaw = -0.40, .scale = 1.32, .sink = 0.66 },
    .{ .rock = .bend_shelf, .x = 117, .z = -120, .yaw = -0.43, .scale = 1.35, .sink = 0.48 },

    .{ .rock = .bend_shelf, .x = 85, .z = -132, .yaw = -0.29, .scale = 1.05, .sink = 0.46 },
    .{ .rock = .bend_shelf, .x = 97.2, .z = -129.5, .yaw = -0.24, .scale = 1.19, .sink = 0.54 },
    .{ .rock = .bend_shelf, .x = 96.7, .z = -100.7, .yaw = 2.85, .scale = 1.02, .sink = 0.54 },
    .{ .rock = .bend_block, .x = 79.5, .z = -132.3, .yaw = 0.61, .scale = 1.08, .sink = 0.22 },
    .{ .rock = .bend_block, .x = 90.2, .z = -129.2, .yaw = 1.15, .scale = 0.57, .sink = 0.16 },
    .{ .rock = .bend_block, .x = 95.2, .z = -127.1, .yaw = -1.04, .scale = 0.98, .sink = 0.18 },
    .{ .rock = .bend_block, .x = 98.7, .z = -126.2, .yaw = -2.5, .scale = 0.64, .sink = 0.18 },
    .{ .rock = .bend_block, .x = 90.7, .z = -106.5, .yaw = 0.43, .scale = 0.85, .sink = 0.18 },
    .{ .rock = .bend_block, .x = 92.4, .z = -107.8, .yaw = -1.74, .scale = 0.61, .sink = 0.12 },
    .{ .rock = .bend_block, .x = 99.9, .z = -102.3, .yaw = 0.86, .scale = 0.77, .sink = 0.14 },

    // 145–265 m. Staggered buttresses frame the climb into the cut.
    .{ .rock = .shelf, .x = 121, .z = -80, .yaw = 3.42, .scale = 1.5, .sink = 0.95 },
    .{ .rock = .escarpment, .x = 169, .z = -103, .yaw = -0.80, .scale = 1.16, .sink = 1.2 },
    .{ .rock = .shelf, .x = 162, .z = -91, .yaw = -0.76, .scale = 0.99 },
    .{ .rock = .escarpment, .x = 205, .z = -70, .yaw = -1.12, .scale = 1.18 },
    .{ .rock = .shelf, .x = 185, .z = -51, .yaw = -1.15, .scale = 1.61, .sink = 0.52 },
    .{ .rock = .talus, .x = 177, .z = -55, .yaw = 0.85, .scale = 0.85, .sink = 0.03 },
    .{ .rock = .shelf, .x = 144, .z = -39, .yaw = 1.9, .scale = 1.13 },

    // 265–425 m. Exposed rock beds alternate across the narrows.
    .{ .rock = .cut, .x = 189, .z = -12, .yaw = -1.43, .scale = 1.31, .sink = 1.16 },
    .{ .rock = .shelf, .x = 149, .z = -9, .yaw = 1.62, .scale = 1.42, .sink = 0.45 },
    .{ .rock = .bedrock, .x = 157, .z = 5, .yaw = 1.8, .scale = 1.03, .sink = 0.56 },
    .{ .rock = .cut, .x = 145, .z = 17, .yaw = 1.71, .scale = 1.36, .sink = 0.7 },
    .{ .rock = .shelf, .x = 188, .z = 12, .yaw = -1.39, .scale = 1.19, .sink = 0.38 },
    .{ .rock = .debris, .x = 184, .z = 1, .yaw = 0.4, .scale = 1.02, .sink = 0.045 },
    .{ .rock = .debris, .x = 159, .z = 16, .yaw = -0.5, .scale = 1, .sink = 0.04 },
    .{ .rock = .shelf, .x = 151, .z = 38, .yaw = 1.56, .scale = 0.86, .sink = 0.28 },
    .{ .rock = .escarpment, .x = 192, .z = 41, .yaw = -2.04, .scale = 1.34, .sink = 1.4 },
    .{ .rock = .shelf, .x = 178, .z = 57, .yaw = -2.20, .scale = 1.89, .sink = 0.6 },
    .{ .rock = .talus, .x = 172, .z = 55, .yaw = 0.05, .scale = 0.85, .sink = 0.05 },
    .{ .rock = .shelf, .x = 126, .z = 73, .yaw = 1.03, .scale = 1.77, .sink = 0.57 },
    .{ .rock = .shelf, .x = 117, .z = 86, .yaw = 1.85, .scale = 1.12 },
    .{ .rock = .mesa, .x = 255, .z = 43, .yaw = -1.56, .scale = 1.81, .sink = 3 },
    .{ .rock = .escarpment, .x = 187, .z = 104, .yaw = -1.66, .scale = 1.48 },

    // 425–600 m. Basin reveal over a low foreground shelf.
    .{ .rock = .shelf, .x = 111, .z = 92, .yaw = 0.69, .scale = 1.26 },
    .{ .rock = .shelf, .x = 53, .z = 150, .yaw = 3.07, .scale = 1.19 },
    .{ .rock = .talus, .x = 47, .z = 145, .yaw = 0.60, .scale = 1.09, .sink = 0.08 },
    .{ .rock = .mesa, .x = 75, .z = 275, .yaw = 2.78, .scale = 2.48, .sink = 3 },
    .{ .rock = .mesa, .x = -11, .z = 267, .yaw = 2.93, .scale = 2.83, .sink = 3 },
    .{ .rock = .escarpment, .x = -49, .z = 244, .yaw = 2.68, .scale = 1.74, .sink = 2.3 },
    .{ .rock = .mesa, .x = -152, .z = 221, .yaw = 2.25, .scale = 2.55, .sink = 2.5 },
    .{ .rock = .shelf, .x = -19, .z = 111, .yaw = 0.20, .scale = 1.27, .sink = 0.41 },
    .{ .rock = .blocks, .x = -12, .z = 118, .yaw = 1.38, .scale = 1.44 },
    .{ .rock = .shard, .x = -11, .z = 122, .yaw = 0.91, .scale = 1.22, .sink = 0.10 },

    // 600–785 m. Low sloping fans open the sweepers toward the wash.
    .{ .rock = .shelf, .x = -83, .z = 117, .yaw = 2.88, .scale = 1.0 },
    .{ .rock = .escarpment, .x = -126, .z = 113, .yaw = 2.43, .scale = 0.98, .sink = 1.2 },
    .{ .rock = .shelf, .x = -145, .z = 90, .yaw = 2.29, .scale = 0.90 },
    .{ .rock = .shelf, .x = -126, .z = 36, .yaw = -0.84, .scale = 1.29, .sink = 0.41 },
    .{ .rock = .mesa, .x = -274, .z = 144, .yaw = 1.78, .scale = 2.17, .sink = 2.8 },
    .{ .rock = .mesa, .x = -305, .z = 90, .yaw = 1.13, .scale = 2.68, .sink = 3.3 },
    .{ .rock = .fracture, .x = -165, .z = 56, .yaw = 1.71, .scale = 1.06 },
    .{ .rock = .talus, .x = -169, .z = 43, .yaw = 1.58, .scale = 0.85, .sink = 0.08 },

    // 785–999 m. Paired spires mark the ridge pass and the last bend.
    .{ .rock = .cut, .x = -198, .z = -31, .yaw = 1.57, .scale = 1.61, .sink = 1.1 },
    .{ .rock = .bedrock, .x = -189, .z = -29, .yaw = 1.86, .scale = 1.16, .sink = 0.52 },
    .{ .rock = .debris, .x = -187, .z = -40, .yaw = 0.53, .scale = 0.75, .sink = 0.06 },
    .{ .rock = .bedrock, .x = -158, .z = -35, .yaw = -1.49, .scale = 0.86, .sink = 0.82 },
    .{ .rock = .debris, .x = -163, .z = -35, .yaw = 1.06, .scale = 0.82, .sink = 0.06 },
    .{ .rock = .skyline_mesa, .x = -117, .z = -213, .yaw = -0.37, .scale = 1.34, .sink = 3.7 },
    .{ .rock = .skyline_apron, .x = -132, .z = -190, .yaw = -0.44, .scale = 1.25, .sink = 3.1 },
    .{ .rock = .skyline_mesa, .x = -70, .z = -247, .yaw = -0.15, .scale = 1.16, .sink = 3.4 },
    .{ .rock = .spire, .x = -197, .z = -62, .yaw = 2.17, .scale = 1.11, .sink = 0.75 },
    .{ .rock = .talus, .x = -184, .z = -56, .yaw = 0.44, .scale = 0.85, .sink = 0.08 },
    .{ .rock = .shelf, .x = -146, .z = -72, .yaw = -1.41, .scale = 1.32 },
    .{ .rock = .fracture, .x = -136, .z = -77, .yaw = -1.25, .scale = 1.10 },
    .{ .rock = .mesa, .x = -242, .z = -172, .yaw = 0.75, .scale = 1.99, .sink = 2.8 },
    .{ .rock = .escarpment, .x = -193, .z = -141, .yaw = 1.15, .scale = 1.10, .sink = 1.15 },
    .{ .rock = .shelf, .x = -91, .z = -145, .yaw = 0.38, .scale = 1.08 },
    .{ .rock = .shard, .x = -83, .z = -133, .yaw = 1.07, .scale = 1.35, .sink = 0.12 },
};

const Cluster = struct { x: f32, z: f32, yaw: f32, scale: f32 };

const clusters = [_]Cluster{
    .{ .x = 162, .z = -15, .yaw = -1.02, .scale = 0.97 },
    .{ .x = 181, .z = -4, .yaw = -0.82, .scale = 1.11 },
    .{ .x = 180, .z = -19, .yaw = -0.6, .scale = 1.02 },
    .{ .x = 180.5, .z = -46, .yaw = -1.1, .scale = 0.94 },
    .{ .x = 159, .z = 17, .yaw = 1.3, .scale = 0.86 },
    .{ .x = -166.1, .z = -31, .yaw = -1.61, .scale = 1.14 },
    .{ .x = -186.5, .z = -38, .yaw = 1.94, .scale = 0.98 },
    .{ .x = -166, .z = -51, .yaw = 0.24, .scale = 1.06 },
};

const patch = [_]struct { asset: Asset, x: f32, z: f32, scale: f32 }{
    .{ .asset = .dense_othonna, .x = 0, .z = 0, .scale = 1.0 },
    .{ .asset = .scrub, .x = -1.47, .z = -0.31, .scale = 1.2 },
    .{ .asset = .dry_grass, .x = 1.8, .z = 0.44, .scale = 1.24 },
    .{ .asset = .dry_grass, .x = -0.80, .z = 1.2, .scale = 1.03 },
    .{ .asset = .shard, .x = 2.55, .z = -1.07, .scale = 0.49 },
};

const wash_clusters = [_]Cluster{
    .{ .x = 15.6, .z = -130.8, .yaw = 0.60, .scale = 0.78 },
    .{ .x = 24.7, .z = -132.2, .yaw = -0.21, .scale = 1.08 },
    .{ .x = 30.5, .z = -110.3, .yaw = 1.15, .scale = 1.26 },
    .{ .x = 34.8, .z = -130.9, .yaw = 0.56, .scale = 0.89 },
    .{ .x = 36.2, .z = -107.8, .yaw = -0.87, .scale = 1.18 },
    .{ .x = 41.0, .z = -133.2, .yaw = -0.38, .scale = 1.04 },
    .{ .x = 45.2, .z = -111.0, .yaw = -1.34, .scale = 0.94 },
    .{ .x = 49.9, .z = -129.9, .yaw = 0.68, .scale = 0.89 },
    .{ .x = 56.0, .z = -110.3, .yaw = -0.45, .scale = 1.10 },
    .{ .x = 58.7, .z = -133.6, .yaw = -1.09, .scale = 1.15 },
    .{ .x = 54.2, .z = -104.5, .yaw = 1.74, .scale = 1.06 },
    .{ .x = 63.4, .z = -131.9, .yaw = 0.77, .scale = 1.10 },
    .{ .x = 64.0, .z = -108.9, .yaw = 1.37, .scale = 0.98 },
    .{ .x = 72.1, .z = -134.2, .yaw = -1.3, .scale = 1.24 },
    .{ .x = 74.6, .z = -105.4, .yaw = 0.22, .scale = 1.11 },
};

const bend_clusters = [_]Cluster{
    // Broken rock crowns and the shoulder pockets directly below them.
    .{ .x = 64.8, .z = -128.4, .yaw = -0.20, .scale = 1.0 },
    .{ .x = 73.2, .z = -134.2, .yaw = 2.06, .scale = 1.22 },
    .{ .x = 76.2, .z = -128.7, .yaw = 1.03, .scale = 1.0 },
    .{ .x = 82.8, .z = -136.8, .yaw = -1.04, .scale = 1.29 },
    .{ .x = 89.8, .z = -136.1, .yaw = 0.36, .scale = 1.31 },
    .{ .x = 103.1, .z = -130.0, .yaw = 2.67, .scale = 1.1 },
    .{ .x = 107.9, .z = -132.7, .yaw = -2.27, .scale = 1.39 },
    .{ .x = 113.3, .z = -125.7, .yaw = 1.21, .scale = 1.11 },
    .{ .x = 72.2, .z = -113.1, .yaw = 1.25, .scale = 1.45 },
    .{ .x = 84.7, .z = -109.3, .yaw = -1.76, .scale = 1.28 },
    .{ .x = 92.9, .z = -110.5, .yaw = -0.34, .scale = 1.34 },
    .{ .x = 94.5, .z = -107.4, .yaw = 1.96, .scale = 1.27 },
    // Dry pockets at the outside edge. Stagger them with the rockfall.
    .{ .x = 55.7, .z = -130.2, .yaw = 0.41, .scale = 1.16 },
    .{ .x = 60.1, .z = -132.9, .yaw = 2.33, .scale = 1.20 },
    .{ .x = 63.9, .z = -129.8, .yaw = -0.62, .scale = 0.91 },
    .{ .x = 68.8, .z = -134.1, .yaw = 1.14, .scale = 1.26 },
    .{ .x = 70.7, .z = -129.3, .yaw = 0.38, .scale = 0.87 },
    .{ .x = 76.1, .z = -130.8, .yaw = -1.27, .scale = 1.07 },
    .{ .x = 78.8, .z = -136.3, .yaw = 2.19, .scale = 1.22 },
    .{ .x = 81.9, .z = -129.1, .yaw = -0.43, .scale = 1.16 },
    .{ .x = 86.7, .z = -130.6, .yaw = 1.25, .scale = 0.90 },
    .{ .x = 90.1, .z = -128.0, .yaw = -1.88, .scale = 1.02 },
    .{ .x = 93.9, .z = -134.1, .yaw = 0.98, .scale = 1.29 },
    .{ .x = 98.3, .z = -126.4, .yaw = 2.16, .scale = 0.93 },
    .{ .x = 105.8, .z = -124.2, .yaw = -1.31, .scale = 1.15 },
    .{ .x = 114.4, .z = -120.5, .yaw = 0.37, .scale = 1.22 },
    .{ .x = 125.3, .z = -114.5, .yaw = -0.96, .scale = 1.39 },
    .{ .x = 72.2, .z = -128.7, .yaw = -2.16, .scale = 0.95 },
    .{ .x = 84.1, .z = -129.3, .yaw = 2.44, .scale = 1.16 },
    .{ .x = 94.7, .z = -127.2, .yaw = 0.24, .scale = 1.08 },
    .{ .x = 103.3, .z = -124.7, .yaw = -1.65, .scale = 1.28 },
    .{ .x = 118.4, .z = -117.9, .yaw = 0.84, .scale = 1.0 },
    // Low scrub fans on the inside of the bend and behind the roadside.
    .{ .x = 53.6, .z = -111.3, .yaw = 0.89, .scale = 0.98 },
    .{ .x = 57.3, .z = -108.8, .yaw = -1.35, .scale = 1.16 },
    .{ .x = 63.5, .z = -110.4, .yaw = 0.33, .scale = 0.89 },
    .{ .x = 66.9, .z = -105.4, .yaw = -2.14, .scale = 1.28 },
    .{ .x = 70.2, .z = -111.0, .yaw = 0.73, .scale = 1.06 },
    .{ .x = 72.4, .z = -107.6, .yaw = 2.15, .scale = 1.14 },
    .{ .x = 77.5, .z = -110.4, .yaw = -0.75, .scale = 1.23 },
    .{ .x = 77.2, .z = -100.3, .yaw = 1.72, .scale = 1.33 },
    .{ .x = 82.8, .z = -106.7, .yaw = 0.01, .scale = 1.19 },
    .{ .x = 87.6, .z = -105.2, .yaw = 1.55, .scale = 0.94 },
    .{ .x = 89.0, .z = -109.3, .yaw = 2.70, .scale = 1.13 },
    .{ .x = 92.9, .z = -101.5, .yaw = -0.77, .scale = 1.37 },
    .{ .x = 95.9, .z = -105.5, .yaw = 0.77, .scale = 1.06 },
    .{ .x = 99.7, .z = -106.4, .yaw = -2.21, .scale = 1.10 },
    .{ .x = 103.7, .z = -101.9, .yaw = 1.26, .scale = 0.93 },
    .{ .x = 106.3, .z = -96.9, .yaw = -0.63, .scale = 1.31 },
    .{ .x = 111.6, .z = -98.7, .yaw = 0.80, .scale = 1.16 },
    .{ .x = 113.8, .z = -89.5, .yaw = -2.1, .scale = 1.59 },
    .{ .x = 119.7, .z = -93.0, .yaw = 1.39, .scale = 1.13 },
    .{ .x = 80.4, .z = -110.4, .yaw = -1.11, .scale = 1.11 },
    .{ .x = 85.2, .z = -104.4, .yaw = 2.32, .scale = 1.36 },
    .{ .x = 90.9, .z = -106.5, .yaw = -0.15, .scale = 1.46 },
    .{ .x = 93.8, .z = -104.0, .yaw = 1.89, .scale = 1.23 },
    .{ .x = 97.7, .z = -108.1, .yaw = -1.35, .scale = 1.29 },
    .{ .x = 103.7, .z = -103.2, .yaw = 2.65, .scale = 1.40 },
};

const prickly_pear = [_]Cluster{
    .{ .x = 68.4, .z = -130.8, .yaw = -0.23, .scale = 1.12 },
    .{ .x = 76.4, .z = -110.9, .yaw = -1.76, .scale = 1.29 },
    .{ .x = 82.1, .z = -108.2, .yaw = 1.26, .scale = 1.43 },
    .{ .x = 87.3, .z = -129.0, .yaw = 1.44, .scale = 1.31 },
    .{ .x = 90.7, .z = -131.3, .yaw = -2.75, .scale = 1.54 },
    .{ .x = 96.3, .z = -106.1, .yaw = -0.93, .scale = 1.45 },
    .{ .x = 100.1, .z = -104.3, .yaw = 1.29, .scale = 1.07 },
    .{ .x = 105.1, .z = -122.3, .yaw = -1.14, .scale = 1.24 },
    .{ .x = 112.3, .z = -117.0, .yaw = 1.57, .scale = 1.15 },
};

const bend_patch = [_]struct { asset: Asset, x: f32, z: f32, scale: f32 }{
    .{ .asset = .bend_brush, .x = 0, .z = 0, .scale = 1.90 },
    .{ .asset = .bend_brush, .x = -1.39, .z = 0.96, .scale = 1.16 },
    .{ .asset = .bend_grass, .x = 1.46, .z = -0.32, .scale = 1.58 },
    .{ .asset = .bend_brush, .x = 1.64, .z = 0.96, .scale = 0.84 },
    .{ .asset = .bend_grass, .x = -0.66, .z = -0.91, .scale = 1.48 },
    .{ .asset = .debris, .x = -1.88, .z = -0.61, .scale = 0.32 },
};

const widening: f32 = 3.2;

fn outward(x: f32, z: f32) struct { f32, f32 } {
    const road = circuit.def.road.?;
    const across = api.vec(road(x + 1, z) - road(x - 1, z), 0, road(x, z + 1) - road(x, z - 1)).normalize();
    const reach = widening * (1 - api.terrain.smooth(41, 97, road(x, z)));

    return .{ x + across.x * reach, z + across.z * reach };
}

fn moved(authored: Cluster) Cluster {
    const x, const z = outward(authored.x, authored.z);

    return .{ .x = x, .z = z, .yaw = authored.yaw, .scale = authored.scale };
}

pub fn build(b: *api.Builder) void {
    const first = b.placed.items.len;
    const first_scenery = b.scenery.items.len;
    circuit.def.build(b);

    const road = circuit.def.road.?;
    const height = api.terrain.height;
    const base = circuit.def.props.len - props.len;
    const budget = reclaimDress(&b.placed, first, base) + reclaimDress(&b.scenery, first_scenery, base);
    var outcrops: std.ArrayList(Footprint) = .empty;
    defer outcrops.deinit(b.gpa);
    for ([_][]const Formation{ &formations, &lower_beds }, 0..) |beds, pass| for (beds, 0..) |authored, ordinal| {
        var rock = authored;
        rock.x, rock.z = outward(authored.x, authored.z);

        if (rock.rock == .mesa or rock.rock == .skyline_mesa or rock.rock == .skyline_apron) continue;

        const index = @backingInt(rock.rock);
        const info = props[index];
        const c = @cos(rock.yaw);
        const s = @sin(rock.yaw);
        const front = info.max[2] * rock.scale;
        var clearance = road(rock.x, rock.z);
        var footing = height(rock.x, rock.z);
        var lowest = footing;

        for ([_]f32{ 0, 0.25, 0.5, 0.75, 1 }) |u| {
            const width = (info.min[0] + (info.max[0] - info.min[0]) * u) * rock.scale;
            for ([_]f32{ 0, 0.5, 1 }) |v| {
                const depth = (info.min[2] + (info.max[2] - info.min[2]) * v) * rock.scale;
                const px = rock.x + width * c + depth * s;
                const pz = rock.z - width * s + depth * c;

                clearance = @min(clearance, road(px, pz));
                lowest = @min(lowest, height(px, pz));
            }
            const x = rock.x + width * c + front * s;
            const z = rock.z - width * s + front * c;
            footing = @min(footing, height(x, z));
        }

        // The field encodes the road edge at 7 m. Leave the gravel shoulder
        // and the first strip of runoff clear of the rock bounds.
        if (clearance < 9.8) continue;

        const gap = road(rock.x, rock.z);
        const asset: Asset = switch (rock.rock) {
            .mesa => if (gap > 105 and clearance > 48) .skyline_mesa else .mesa,
            .bend_cliff => if (clearance > 15) .wall_ledge else .bend_cliff,
            .bend_shelf => if (clearance > 10.8) .eroded_shelf else .shelf,
            .escarpment => if (clearance > 78) .skyline_apron else .mesa_foot,
            .shelf => if (clearance > 10.8) .eroded_shelf else .shelf,
            .pale_bench => .eroded_shelf,
            .bend_block => .debris,
            .fracture => .wall_ledge,
            .bedrock => .eroded_shelf,
            else => rock.rock,
        };
        if (asset == .skyline_apron) continue;

        const kind = api.props.localKind(base + @backingInt(asset));
        const layered = asset == .eroded_shelf or asset == .shelf;
        const flat = rock.rock == .bend_block;
        const size = if (flat) rock.scale * 0.5 else if (rock.rock == .fracture) rock.scale * 0.46 else if (rock.rock == .bedrock) rock.scale * 0.62 else if (rock.rock == .pale_bench or rock.rock == .bend_shelf) rock.scale * 0.92 else rock.scale;
        const sink = if (flat) 0.03 else rock.sink;

        if (layered) footing = @min(footing, lowest + 0.5);

        b.putAt(kind, api.vec(rock.x, footing - sink, rock.z), rock.yaw, size);
        if (!flat and info.max[1] * rock.scale - rock.sink > 0.7) {
            outcrops.append(b.gpa, .{
                .x = rock.x,
                .z = rock.z,
                .cosine = c,
                .sine = s,
                .half_width = @max(-info.min[0], info.max[0]) * rock.scale * 0.86,
                .half_depth = @max(-info.min[2], info.max[2]) * rock.scale * 0.86,
                .top = footing - rock.sink + info.max[1] * rock.scale,
            }) catch {};
        }
        if (pass == 1) dressRockfall(b, base, rock, info, ordinal);
    };

    wallRoad(b, base, &outcrops);

    for (clusters) |authored| {
        const cluster = moved(authored);
        const c = @cos(cluster.yaw);
        const s = @sin(cluster.yaw);
        for (patch, 0..) |item, i| {
            const x = cluster.x + (item.x * c + item.z * s) * cluster.scale;
            const z = cluster.z + (item.z * c - item.x * s) * cluster.scale;
            if (road(x, z) < 9.45 or api.terrain.normal(x, z).y < 0.67) continue;
            const kind = api.props.localKind(base + @backingInt(item.asset));
            const yaw = cluster.yaw + @as(f32, @floatFromInt(i)) * 2.1;
            b.putAt(kind, api.vec(x, height(x, z) - 0.04, z), yaw, item.scale * cluster.scale);
        }
    }

    for (wash_clusters, 0..) |authored, j| {
        const cluster = moved(authored);
        const c = @cos(cluster.yaw);
        const s = @sin(cluster.yaw);
        for (patch, 0..) |item, i| {
            const x = cluster.x + (item.x * c + item.z * s) * cluster.scale;
            const z = cluster.z + (item.z * c - item.x * s) * cluster.scale;
            if (road(x, z) < 8.55 or api.terrain.normal(x, z).y < 0.68) continue;
            const asset = if (i == 2 and j % 2 == 0) .succulent else item.asset;
            const kind = api.props.localKind(base + @backingInt(asset));
            const yaw = cluster.yaw + @as(f32, @floatFromInt(i)) * 2.1;
            const scale = item.scale * cluster.scale * (if (i == 0) @as(f32, 1.22) else 1);
            b.putAt(kind, api.vec(x, height(x, z) - 0.065, z), yaw, scale);
        }
    }

    for (prickly_pear) |authored| {
        const plant = moved(authored);
        if (road(plant.x, plant.z) < 8.9 or api.terrain.normal(plant.x, plant.z).y < 0.60) continue;
        const kind = api.props.localKind(base + @backingInt(Asset.bend_cactus));
        b.putAt(kind, api.vec(plant.x, height(plant.x, plant.z) - 0.06, plant.z), plant.yaw, plant.scale);
    }

    for (bend_clusters) |authored| {
        const cluster = moved(authored);
        const c = @cos(cluster.yaw);
        const s = @sin(cluster.yaw);
        for (bend_patch, 0..) |item, i| {
            const x = cluster.x + (item.x * c + item.z * s) * cluster.scale;
            const z = cluster.z + (item.z * c - item.x * s) * cluster.scale;
            const scale = item.scale * cluster.scale;
            const clearance = if (item.asset == .bend_brush) @max(8.65, 7.6 + scale) else 8.65;
            if (road(x, z) < clearance or api.terrain.normal(x, z).y < 0.61) continue;
            const kind = api.props.localKind(base + @backingInt(item.asset));
            const yaw = cluster.yaw + @as(f32, @floatFromInt(i)) * 1.64;
            b.putAt(kind, api.vec(x, height(x, z) - 0.055, z), yaw, scale);
        }
    }
    dressShoulders(b, base, outcrops.items);
    dressTerrain(b, base, budget, outcrops.items);
    thin(&b.placed, first, base);
    thin(&b.scenery, first_scenery, base);
    repot(&b.placed, first, base);
    repot(&b.scenery, first_scenery, base);
    raiseSkyline(b, base);
    plantRoadside(b, base, outcrops.items);
    layVerge(b, base, outcrops.items);
    plantTrees(b, base, outcrops.items);
    settle(&b.placed, first, base);
    settle(&b.scenery, first_scenery, base);
    roadside.solids(b, circuit.def.route.?);
}

fn wallRoad(b: *api.Builder, base: usize, outcrops: *std.ArrayList(Footprint)) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const route = circuit.def.route.?;
    const samples = route.samples;
    var rng: api.Rng = .{ .state = 0x3c5f_71d9 };
    var i: usize = 6;

    while (i < samples.len) : (i += (if (i > 218 and i < 346) @as(usize, 9) else 6) + @as(usize, @intFromFloat(rng.next() * 4))) {
        const spot = samples[i];
        const ahead = samples[(i + 3) % samples.len];
        const forward = api.vec(ahead.x - spot.x, 0, ahead.z - spot.z).normalize();
        const favoured: f32 = if (t.fbm(@as(f32, @floatFromInt(i)) * 0.041 + 3, 9.7) > 0.47) 1 else -1;
        const tall = rng.next() < 0.55 and (i < 230 or i > 300);
        const grown = rng.next();
        const drift = rng.next();
        const turn = rng.range(0.05, 0.42);

        for ([_]f32{ favoured, -favoured }) |side| {
            const out = api.vec(forward.z * side, 0, -forward.x * side);
            const asset: Asset = if (tall) .wall_ledge else .eroded_shelf;
            const info = props[@backingInt(asset)];
            const scale = if (tall) 0.52 + 0.34 * grown else 0.95 + 0.55 * grown;
            const depth = info.max[2] * scale;
            const across = 8.6 + 3.1 + depth + (info.max[0] * scale * @sin(turn)) + drift * 2.4;
            const x = spot.x + out.x * across;
            const z = spot.z + out.z * across;
            const face = api.vec(-out.x, 0, -out.z).scale(@cos(turn)).sub(forward.scale(@sin(turn)));
            const yaw = std.math.atan2(face.x, face.z);
            const c = @cos(yaw);
            const s = @sin(yaw);
            var low = t.height(x, z);
            var high = low;
            var near = road(x, z);
            var free = !roadside.reserved(route, i, side * across, info.max[0] * scale);

            for ([_]f32{ -1, -0.5, 0, 0.5, 1 }) |u| for ([_]f32{ -1, 0, 1 }) |v| {
                const px = x + (u * info.max[0] * c + v * info.max[2] * s) * scale;
                const pz = z + (v * info.max[2] * c - u * info.max[0] * s) * scale;
                const y = t.height(px, pz);

                low = @min(low, y);
                high = @max(high, y);
                near = @min(near, road(px, pz));
                if (!clearOf(outcrops.items, px, pz, 0.6)) free = false;
            };

            if (!free or near < 9.6 or high - low > (if (tall) @as(f32, 5) else 3.2)) continue;

            const y = low - (if (tall) @as(f32, 0.35) else 0.12) * scale;

            b.scenery.append(b.gpa, .{ .kind = api.props.localKind(base + @backingInt(asset)), .pos = api.vec(x, y, z), .yaw = yaw, .scale = scale }) catch return;
            outcrops.append(b.gpa, .{
                .x = x,
                .z = z,
                .cosine = c,
                .sine = s,
                .half_width = info.max[0] * scale * 0.92,
                .half_depth = depth * 0.92,
                .top = y + info.max[1] * scale,
            }) catch {};
            break;
        }
    }
}

const Skyline = struct { asset: Asset, x: f32, z: f32, yaw: f32, scale: f32 };

const skyline = [_]Skyline{
    .{ .asset = .mesa_a, .x = 262, .z = -205, .yaw = 0.95, .scale = 0.92 },
    .{ .asset = .mesa_b, .x = 358, .z = -128, .yaw = 1.42, .scale = 1.12 },
    .{ .asset = .mesa_b, .x = 208, .z = -338, .yaw = 0.35, .scale = 0.94 },
    .{ .asset = .mesa_a, .x = 284, .z = 58, .yaw = 1.62, .scale = 1.02 },
    .{ .asset = .mesa_b, .x = 246, .z = 262, .yaw = -0.72, .scale = 1.0 },
    .{ .asset = .mesa_a, .x = 92, .z = 258, .yaw = 3.0, .scale = 1.12 },
    .{ .asset = .mesa_b, .x = -34, .z = 318, .yaw = 0.12, .scale = 1.24 },
    .{ .asset = .mesa_a, .x = -168, .z = 232, .yaw = 0.72, .scale = 1.18 },
    .{ .asset = .mesa_b, .x = -318, .z = 196, .yaw = 1.02, .scale = 1.05 },
    .{ .asset = .mesa_a, .x = -286, .z = 62, .yaw = 1.72, .scale = 0.98 },
    .{ .asset = .mesa_b, .x = -356, .z = -78, .yaw = 1.5, .scale = 1.15 },
    .{ .asset = .mesa_a, .x = -258, .z = -196, .yaw = -0.85, .scale = 1.0 },
    .{ .asset = .mesa_a, .x = -122, .z = -238, .yaw = 0.18, .scale = 0.86 },
    .{ .asset = .mesa_b, .x = -52, .z = -346, .yaw = -0.08, .scale = 1.18 },
};

fn raiseSkyline(b: *api.Builder, base: usize) void {
    for (skyline) |rock| {
        const info = props[@backingInt(rock.asset)];
        const c = @cos(rock.yaw);
        const s = @sin(rock.yaw);
        var footing = api.terrain.height(rock.x, rock.z);

        for ([_]f32{ info.min[0], 0, info.max[0] }) |lx| for ([_]f32{ info.min[2], 0, info.max[2] }) |lz| {
            const x = rock.x + (lx * c + lz * s) * rock.scale;
            const z = rock.z + (lz * c - lx * s) * rock.scale;
            footing = @min(footing, api.terrain.height(x, z));
        };

        b.scenery.append(b.gpa, .{
            .kind = api.props.localKind(base + @backingInt(rock.asset)),
            .pos = api.vec(rock.x, footing - 0.6, rock.z),
            .yaw = rock.yaw,
            .scale = rock.scale,
        }) catch return;
    }
}

fn thin(items: *std.ArrayList(api.world.Placement), first: usize, base: usize) void {
    const offset = @backingInt(api.props.localKind(base));
    const road = circuit.def.road.?;
    var kept = first;

    for (items.items[first..], 0..) |item, i| {
        const kind = @backingInt(item.kind);

        if (kind >= offset and kind - offset < props.len) {
            const asset: Asset = @fromBackingInt(@intCast(kind - offset));
            const gap = road(item.pos.x, item.pos.z);

            if (asset == .distant_talus or asset == .shard or asset == .blocks) continue;

            if ((asset == .talus or asset == .debris) and api.terrain.normal(item.pos.x, item.pos.z).y < 0.93) continue;

            if ((asset == .bend_block or asset == .shoulder_block) and gap > 16) continue;

            if ((asset == .bend_shelf or asset == .eroded_shelf or asset == .pale_bench) and gap > 48 and i % 2 != 0) continue;

            const tufts = switch (asset) {
                .dry_grass, .bend_grass, .grass_tuft, .succulent => true,
                else => false,
            };
            const brush = switch (asset) {
                .scrub, .othonna, .dense_othonna, .bend_brush, .brush_clump, .distant_scrub => true,
                else => false,
            };

            if (tufts and gap > 24) continue;

            if (brush and gap > 32 and i % 5 > 1) continue;
        }

        items.items[kept] = item;
        kept += 1;
    }

    items.shrinkRetainingCapacity(kept);
}

fn repot(items: *std.ArrayList(api.world.Placement), first: usize, base: usize) void {
    const offset = @backingInt(api.props.localKind(base));

    for (items.items[first..]) |*item| {
        const kind = @backingInt(item.kind);

        if (kind < offset or kind - offset >= props.len) continue;

        const asset: Asset = @fromBackingInt(@intCast(kind - offset));
        if (asset == .shoulder_block) {
            item.kind = api.props.localKind(base + @backingInt(Asset.debris));
            item.scale *= 0.42;
            continue;
        }

        const plant: Asset = switch (asset) {
            .scrub, .othonna, .dense_othonna, .bend_brush, .brush_clump => .sage_b,
            .distant_scrub => .sage_b,
            .quiver_tree => .mesquite,
            .dry_grass, .bend_grass, .grass_tuft, .succulent => .straw,
            else => continue,
        };
        const tall = props[@backingInt(asset)].max[1] * item.scale;
        const grown = props[@backingInt(plant)].max[1];
        const range: [2]f32 = switch (plant) {
            .straw => .{ 0.75, 1.35 },
            .mesquite => .{ 0.7, 1.2 },
            else => .{ 0.62, 1.15 },
        };

        item.kind = api.props.localKind(base + @backingInt(plant));
        item.scale = std.math.clamp(tall * 1.12 / grown, range[0], range[1]);
    }
}

fn clearOf(outcrops: []const Footprint, x: f32, z: f32, room: f32) bool {
    const ground = api.terrain.height(x, z);

    for (outcrops) |rock| {
        if (ground < rock.top - 0.8 and rock.clearance(x, z) < room) return false;
    }

    return true;
}

fn plantRoadside(b: *api.Builder, base: usize, outcrops: []const Footprint) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const samples = circuit.def.route.?.samples;
    var rng: api.Rng = .{ .state = 0x51e7_90ab_3d };

    for (samples, 0..) |spot, i| {
        const c = samples[(i + 1) % samples.len];
        const forward = api.vec(c.x - spot.x, 0, c.z - spot.z).normalize();

        for ([_]f32{ -1, 1 }) |side| {
            for (0..3) |n| {
                const u = rng.next();
                const across = side * switch (n) {
                    0 => 11.0 + 3.0 * u,
                    1 => 14.6 + 8.6 * u,
                    else => 24.2 + 19 * u,
                };
                const along = rng.range(-1.2, 1.2);
                const x = spot.x + forward.z * across + forward.x * along;
                const z = spot.z - forward.x * across + forward.z * along;
                const chance = rng.next();
                const turn = rng.range(0, std.math.tau);
                const grown = rng.next();
                const thicket = t.smooth(0.34, 0.66, t.fbm(x * 0.052 + 40, z * 0.049 - 13));
                const odds: f32 = switch (n) {
                    0 => 0.30 + 0.56 * thicket,
                    1 => 0.12 + 0.74 * thicket + 0.5 * (1 - t.smooth(0.84, 0.95, t.normal(x, z).y)),
                    else => 0.05 + 0.40 * thicket,
                };

                if (chance > odds) continue;

                const asset: Asset = switch (n) {
                    0 => if (grown < 0.5) .straw else .sage_b,
                    1 => if (grown < 0.16) .straw else .sage_b,
                    else => .sage_b,
                };
                const scale = switch (n) {
                    0 => 0.62 + 0.42 * rng.next(),
                    1 => 0.66 + 0.58 * rng.next(),
                    else => 0.86 + 0.5 * rng.next(),
                };
                const normal = t.normal(x, z).y;
                const size = scale * (1 + 0.45 * (1 - t.smooth(0.62, 0.86, normal)));
                const radius = props[@backingInt(asset)].max[0] * size;

                if (normal < 0.40) continue;
                if (road(x, z) < 8.75 + radius * 0.72 or (normal > 0.8 and !clearOf(outcrops, x, z, 0.2))) continue;
                if (roadside.reserved(circuit.def.route.?, i, across, radius)) continue;

                b.scenery.append(b.gpa, .{
                    .kind = api.props.localKind(base + @backingInt(asset)),
                    .pos = api.vec(x, t.height(x, z) - (1 - normal) * 0.3 - 0.02, z),
                    .yaw = turn,
                    .scale = size,
                }) catch return;
            }
        }
    }
}

fn layVerge(b: *api.Builder, base: usize, outcrops: []const Footprint) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const samples = circuit.def.route.?.samples;
    var rng: api.Rng = .{ .state = 0x2b93_c4f7 };

    for (samples, 0..) |spot, i| {
        const next = samples[(i + 1) % samples.len];
        const forward = api.vec(next.x - spot.x, 0, next.z - spot.z).normalize();

        for ([_]f32{ -1, 1 }) |side| {
            const across = side * rng.range(10.4, 13.2);
            const along = rng.range(-1.1, 1.1);
            const scale = rng.range(0.45, 0.95);
            const turn = rng.range(0, std.math.tau);
            const chance = rng.next();
            const x = spot.x + forward.z * across + forward.x * along;
            const z = spot.z - forward.x * across + forward.z * along;
            const fall = t.smooth(0.44, 0.62, t.fbm(x * 0.061 - 17, z * 0.058 + 29));
            const radius = props[@backingInt(Asset.debris)].max[0] * scale;

            if (chance > 0.03 + 0.13 * fall) continue;
            if (roadside.fenced(i, side) and @abs(across) < 11.4 + radius) continue;
            if (road(x, z) < 8.3 + radius * 0.55 or t.normal(x, z).y < 0.62 or !clearOf(outcrops, x, z, 0.2)) continue;
            if (roadside.reserved(circuit.def.route.?, i, across, radius)) continue;

            const low = @min(t.height(x, z), @min(t.height(x + forward.z * radius * 0.5, z - forward.x * radius * 0.5), t.height(x - forward.z * radius * 0.5, z + forward.x * radius * 0.5)));

            b.scenery.append(b.gpa, .{
                .kind = api.props.localKind(base + @backingInt(Asset.debris)),
                .pos = api.vec(x, low - 0.02, z),
                .yaw = turn,
                .scale = scale,
            }) catch return;
        }
    }
}

fn settle(items: *std.ArrayList(api.world.Placement), first: usize, base: usize) void {
    const offset = @backingInt(api.props.localKind(base));
    const samples = circuit.def.route.?.samples;
    var entries: [roadside.shacks.len]api.Vec3 = undefined;

    for (roadside.shacks, 0..) |house, i| {
        const here = samples[house.sample];
        const a = samples[(house.sample + samples.len - 1) % samples.len];
        const c = samples[(house.sample + 1) % samples.len];
        const d = api.vec(c.x - a.x, 0, c.z - a.z).normalize();
        const side = house.across - std.math.sign(house.across) * (house.size[0] + 1.6);

        entries[i] = api.vec(here.x + d.z * side + d.x * house.along, 0, here.z - d.x * side + d.z * house.along);
    }

    var kept = first;

    next: for (items.items[first..]) |item| {
        const k = @backingInt(item.kind);

        if (k >= offset and k - offset < props.len and props[k - offset].foliage) {
            const radius = 1.72 + @min(item.scale, 1.4);

            for (entries) |door| {
                const x = item.pos.x - door.x;
                const z = item.pos.z - door.z;

                if (x * x + z * z < radius * radius) continue :next;
            }
        }

        items.items[kept] = item;
        kept += 1;
    }
    items.shrinkRetainingCapacity(kept);

    for (items.items[first..]) |*item| {
        const kind = @backingInt(item.kind);

        if (kind < offset or kind - offset >= props.len) continue;

        const asset: Asset = @fromBackingInt(@intCast(kind - offset));

        switch (asset) {
            .sage_b, .sage_far, .straw => {},
            else => continue,
        }

        const bounds = props[@backingInt(asset)];
        const ground = api.terrain.height(item.pos.x, item.pos.z);

        var best = std.math.inf(f32);
        var turn = item.yaw;

        for (0..8) |k| {
            const yaw = item.yaw + @as(f32, @floatFromInt(k)) * std.math.pi / 4.0;
            const drop = hang(bounds, item.*, yaw, ground);

            if (drop < best - 0.05) {
                best = drop;
                turn = yaw;
            }
        }

        const tall = bounds.max[1] * item.scale;

        item.yaw = turn;
        item.pos.y = ground - std.math.clamp(best * 0.62, 0.02, 0.36 * tall);
    }
}

fn hang(bounds: anytype, item: api.world.Placement, yaw: f32, ground: f32) f32 {
    const c = @cos(yaw);
    const s = @sin(yaw);
    var drop: f32 = 0;

    for ([_]f32{ bounds.min[0], 0, bounds.max[0] }) |x| {
        for ([_]f32{ bounds.min[2], 0, bounds.max[2] }) |z| {
            const reach = item.scale * @as(f32, if (x != 0 and z != 0) 0.68 else 0.92);
            const under = api.terrain.height(item.pos.x + (x * c + z * s) * reach, item.pos.z + (z * c - x * s) * reach);

            drop = @max(drop, ground - under + bounds.min[1] * item.scale + 0.04);
        }
    }

    return drop;
}

fn plantTrees(b: *api.Builder, base: usize, outcrops: []const Footprint) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const samples = circuit.def.route.?.samples;
    var rng: api.Rng = .{ .state = 0x77c0_19d5 };
    const groves = [_][2]f32{ .{ 24, 15 }, .{ 33, -24 }, .{ 52, 21 }, .{ 78, -19 }, .{ 104, 17 }, .{ 118, -24 }, .{ 182, 17 }, .{ 196, -20 }, .{ 222, -17 }, .{ 256, -23 }, .{ 290, -18 }, .{ 312, 15 }, .{ 338, -25 }, .{ 356, 16 }, .{ 384, -17 }, .{ 418, -24 }, .{ 436, 19 }, .{ 460, -23 }, .{ 478, 17 }, .{ 492, -18 } };

    for (groves) |grove| {
        const i: usize = @intFromFloat(grove[0]);
        const spot = samples[i];
        const c = samples[(i + 1) % samples.len];
        const forward = api.vec(c.x - spot.x, 0, c.z - spot.z).normalize();
        const count: usize = 2 + @as(usize, @intFromFloat(rng.next() * 3.4));

        for (0..count) |n| {
            const across = grove[1] + std.math.sign(grove[1]) * widening + rng.range(-1, 1) * (if (n == 0) @as(f32, 1) else 6.5);
            const along = if (n == 0) 0 else rng.range(-9, 9);
            const x = spot.x + forward.z * across + forward.x * along;
            const z = spot.z - forward.x * across + forward.z * along;
            const scale = rng.range(0.6, 1.28);
            const turn = rng.range(0, std.math.tau);

            if (road(x, z) < 11.4 or t.normal(x, z).y < 0.80 or !clearOf(outcrops, x, z, 0.8)) continue;

            b.scenery.append(b.gpa, .{
                .kind = api.props.localKind(base + @backingInt(Asset.mesquite)),
                .pos = api.vec(x, t.height(x, z) - 0.08, z),
                .yaw = turn,
                .scale = scale,
            }) catch return;
        }
    }
}

// Full-detail triangle caps for redistributed modules. Keep extra allowance
// for the brush cards, whose alpha-tested area also has a rendering cost.
fn dressCost(asset: Asset) u32 {
    return switch (asset) {
        .scrub => 642,
        .othonna => 869,
        .dry_grass => 220,
        .slab => 477,
        .shard => 240,
        .blocks => 540,
        .bend_brush => 264,
        .bend_grass => 152,
        .bend_block => 320,
        .bedrock => 300,
        .debris => 120,
        .brush_clump => 144,
        .grass_tuft => 76,
        .distant_scrub => 48,
        .distant_talus => 55,
        else => 0,
    };
}

fn inOpeningBend(x: f32, z: f32) bool {
    return x > 52 and x < 120 and z > -148 and z < -88;
}

fn dressRockfall(b: *api.Builder, base: usize, rock: Formation, info: api.Info, ordinal: usize) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const sn = @sin(rock.yaw);
    const cs = @cos(rock.yaw);
    const width = (info.max[0] - info.min[0]) * rock.scale * 0.5;
    const depth = (info.max[2] - info.min[2]) * rock.scale * 0.5;
    const toward_road: f32 = if (road(rock.x + sn * depth, rock.z + cs * depth) <
        road(rock.x - sn * depth, rock.z - cs * depth)) 1 else -1;
    var rng: api.Rng = .{ .state = 0x8ac1_95e0 +% @as(u64, ordinal) *% 0x521 };
    for ([_]Asset{ .distant_talus, .distant_talus, .brush_clump }, 0..) |asset, j| {
        const along = width * (if (j == 1) rng.range(0.15, 0.76) else rng.range(-0.68, 0.24));
        const forward = toward_road * (depth + rng.range(1.25, 4.15));
        const x = rock.x + cs * along + sn * forward;
        const z = rock.z - sn * along + cs * forward;
        const scale = if (asset == .brush_clump) rng.range(1.05, 1.7) else rng.range(0.92, 1.6);
        if (road(x, z) < 8.1 + scale * 1.8 or inOpeningBend(x, z)) continue;
        const normal = t.normal(x, z).y;
        if (normal < (if (asset == .brush_clump) @as(f32, 0.78) else 0.54)) continue;
        b.scenery.append(b.gpa, .{
            .kind = api.props.localKind(base + @backingInt(asset)),
            .pos = api.vec(x, t.height(x, z) - 0.025, z),
            .yaw = rock.yaw + rng.range(-1.7, 1.7),
            .scale = scale,
        }) catch return;
    }
}

fn dressShoulders(b: *api.Builder, base: usize, outcrops: []const Footprint) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const samples = circuit.def.route.?.samples;
    var rng: api.Rng = .{ .state = 0x6a17_70e1_15 };
    var i: usize = 0;
    while (i < samples.len) : (i += 7) {
        for ([_]f32{ -1, 1 }) |side| {
            const index = (i + (if (side > 0) @as(usize, 3) else 0)) % samples.len;
            const spot = samples[index];
            const a = samples[(index + samples.len - 2) % samples.len];
            const c = samples[(index + 2) % samples.len];
            const forward = api.vec(c.x - a.x, 0, c.z - a.z).normalize();
            const across = api.vec(forward.z * side, 0, -forward.x * side);
            const bend = t.fbm(spot.x * 0.035 + 5.1, spot.z * 0.037);
            const size = rng.range(0.85, 1.18);
            const lip = rng.range(12.9, 16.5);
            const toe = rng.range(17.7, 23.8);
            const sway = rng.range(-2.8, 2.8);
            const heading = std.math.atan2(across.x, across.z);
            const pieces = [_]struct { asset: Asset, along: f32, across: f32, scale: f32 }{
                .{ .asset = .distant_talus, .along = sway + 1.1, .across = lip, .scale = size * rng.range(0.57, 1.0) },
                .{ .asset = .shoulder_block, .along = sway, .across = toe, .scale = size * rng.range(1.28, 2.3) },
                .{ .asset = .distant_talus, .along = sway - 2.8, .across = toe - 2.4, .scale = size * rng.range(0.76, 1.36) },
                .{ .asset = .brush_clump, .along = sway + rng.range(1.6, 4.3), .across = toe - 1.4, .scale = size * rng.range(0.95, 1.56) },
                .{ .asset = .grass_tuft, .along = sway - 3.2, .across = lip + 0.65, .scale = size * rng.range(0.66, 1.19) },
            };
            for (pieces, 0..) |piece, j| {
                const p = api.vec(spot.x, 0, spot.z).add(forward.scale(piece.along)).add(across.scale(piece.across));
                const info = props[@backingInt(piece.asset)];
                const radius = @max(info.max[0], info.max[2]) * piece.scale;
                if (inOpeningBend(p.x, p.z) or road(p.x, p.z) < 8.05 + radius * 0.8) continue;
                const plant = info.group == .bush;
                const normal = t.normal(p.x, p.z).y;
                if (normal < 0.57 or (plant and normal < 0.76 + (0.55 - bend) * 0.21)) continue;
                if (j == 1 and bend < 0.32 and rng.next() < 0.6) continue;
                for (outcrops) |rock| {
                    if (rock.clearance(p.x, p.z) < radius * 0.65) break;
                } else {
                    const y = t.height(p.x, p.z);
                    const footing = if (plant) y else @min(y, t.height(p.x + across.x * radius * 0.37, p.z + across.z * radius * 0.37));
                    const sink: f32 = if (j == 1) piece.scale * 0.13 else 0.015;
                    b.scenery.append(b.gpa, .{
                        .kind = api.props.localKind(base + @backingInt(piece.asset)),
                        .pos = api.vec(p.x, footing - sink, p.z),
                        .yaw = heading + rng.range(-1.0, 1.0),
                        .scale = piece.scale,
                    }) catch return;
                }
            }
        }
    }
}

fn reclaimDress(items: *std.ArrayList(api.world.Placement), first: usize, base: usize) u32 {
    const offset = @backingInt(api.props.localKind(base));
    var budget: u32 = 0;
    var kept = first;
    for (items.items[first..]) |item| {
        const kind = @backingInt(item.kind);
        if (kind >= offset and kind - offset < props.len and !inOpeningBend(item.pos.x, item.pos.z)) {
            const asset: Asset = @fromBackingInt(@intCast(kind - offset));
            const cost = dressCost(asset);
            if (cost != 0 and props[@backingInt(asset)].collide == .none) {
                budget += cost;
                continue;
            }
        }
        items.items[kept] = item;
        kept += 1;
    }
    items.shrinkRetainingCapacity(kept);
    return budget;
}

const Footprint = struct {
    x: f32,
    z: f32,
    cosine: f32,
    sine: f32,
    half_width: f32,
    half_depth: f32,
    top: f32,

    fn clearance(rock: Footprint, x: f32, z: f32) f32 {
        const dx = x - rock.x;
        const dz = z - rock.z;
        const u = @abs(dx * rock.cosine - dz * rock.sine) - rock.half_width;
        const v = @abs(dx * rock.sine + dz * rock.cosine) - rock.half_depth;
        return @max(u, v);
    }
};

const Patch = struct {
    x: f32,
    z: f32,
    rank: f32,
    vegetation: f32,
    shelf: bool,
    clear: bool,
    sector: usize,

    fn byRank(_: void, a: Patch, b: Patch) bool {
        return a.rank > b.rank;
    }
};

const Band = struct { min: f32, max: f32, spacing: f32, share: u32 };
const sectors = 24;
const bands = [_]Band{
    .{ .min = 8, .max = 15, .spacing = 5.0, .share = 6 },
    .{ .min = 15, .max = 60, .spacing = 8.9, .share = 25 },
    .{ .min = 60, .max = 126, .spacing = 17, .share = 10 },
};

fn dressTerrain(b: *api.Builder, base: usize, budget: u32, outcrops: []const Footprint) void {
    const t = api.terrain;
    const road = circuit.def.road.?;
    const half = circuit.def.half - 8;
    var rng: api.Rng = .{ .state = 0x21f5_e19b_3f54 };
    var patches: std.ArrayList(Patch) = .empty;
    defer patches.deinit(b.gpa);

    for (bands, 0..) |band, zone| {
        patches.clearRetainingCapacity();
        var cx = -half;
        while (cx < half - band.spacing) : (cx += band.spacing) {
            var cz = -half;
            while (cz < half - band.spacing) : (cz += band.spacing) {
                const x = cx + band.spacing * rng.range(0.06, 0.94);
                const z = cz + band.spacing * rng.range(0.06, 0.94);
                const distance = road(x, z) - 7;
                if (distance < band.min or distance >= band.max or inOpeningBend(x, z)) continue;
                const normal = t.normal(x, z).y;
                if (normal < 0.59) continue;
                var clearance: f32 = 18;
                for (outcrops) |rock| clearance = @min(clearance, rock.clearance(x, z));
                if (clearance < 0.4) continue;
                const toe = 1 - t.smooth(1.0, 13.0, clearance);
                const y = t.height(x, z);
                const relief = (t.height(x + 5, z) + t.height(x - 5, z) + t.height(x, z + 5) + t.height(x, z - 5)) * 0.25 - y;
                const drainage = t.smooth(-0.15, 0.7, relief);
                const soil = t.smooth(0.77, 0.97, normal);
                const shelter = t.fbm(x * 0.046 + 12, z * 0.047 - y * 0.046);
                const coverage = t.smooth(0.27, 0.67, shelter);
                const density = coverage * 0.63 + toe * 0.20 + drainage * 0.17;
                if (density < rng.range(0.14, 0.36)) continue;
                const richness = soil * (0.46 + coverage * 0.33 + toe * 0.13 + drainage * 0.08);
                patches.append(b.gpa, .{
                    .x = x,
                    .z = z,
                    .rank = density + rng.range(0, 0.32),
                    .vegetation = richness,
                    .shelf = zone == 1 and distance < 32 and normal < 0.95 and (toe > 0.14 or drainage > 0.32),
                    .clear = normal > 0.88,
                    .sector = routeSector(x, z),
                }) catch return;
            }
        }

        std.mem.sort(Patch, patches.items, {}, Patch.byRank);
        // Divide each band along the circuit so a dense wash cannot consume
        // the allowance for the open approach, ridge and basin.
        var remaining: [sectors]u32 = @splat(budget * band.share * 76 / (10000 * sectors));
        var has_shelf: [sectors]bool = @splat(false);
        for (patches.items) |site| {
            if (remaining[site.sector] < 48) continue;
            const count: usize = if (zone == 2) 3 else 4;
            const angle = rng.range(0, std.math.tau);
            const spread: f32 = if (zone == 0) 1.6 else if (zone == 1) 4.0 else 8.0;
            for (0..count) |i| {
                const turn = angle + @as(f32, @floatFromInt(i)) * 2.39;
                const offset = if (i == 0) 0 else spread * rng.range(0.42, 1);
                const x = site.x + @cos(turn) * offset;
                const z = site.z + @sin(turn) * offset;
                const plant = rng.next() < site.vegetation + (if (i == 0) @as(f32, 0.19) else 0);
                const exposed_shelf = i == 0 and site.shelf and site.clear and !has_shelf[site.sector];
                const vegetation = plant and !exposed_shelf;
                const asset: Asset = if (exposed_shelf) .eroded_shelf else if (vegetation) switch (zone) {
                    0 => if (i < 2) .brush_clump else .grass_tuft,
                    1 => if (i == 0) .brush_clump else .distant_scrub,
                    else => .distant_scrub,
                } else switch (zone) {
                    0 => .debris,
                    1 => if (i == 0) .debris else .distant_talus,
                    else => .distant_talus,
                };
                const size = switch (asset) {
                    .debris => if (zone == 1) rng.range(0.62, 1.0) else rng.range(0.36, 0.87),
                    .grass_tuft => rng.range(0.65, 1.28),
                    .brush_clump => rng.range(0.94, 1.73),
                    .distant_scrub => if (zone == 2) rng.range(1.7, 3.4) else rng.range(0.96, 2.25),
                    .distant_talus => rng.range(0.85, 1.9),
                    .eroded_shelf => rng.range(0.62, 0.95),
                    else => if (zone == 1) rng.range(1.25, 2.10) else rng.range(0.45, 0.9),
                };
                if (asset == .distant_talus and (zone == 2 or i == 3 or t.normal(x, z).y < 0.94)) continue;

                const cost = dressCost(asset);
                if (cost > remaining[site.sector] or inOpeningBend(x, z)) continue;
                const info = props[@backingInt(asset)];
                const radius = @max(info.max[0], info.max[2]) * size;
                const normal = t.normal(x, z);
                if (road(x, z) < 8.0 + radius or normal.y < (if (vegetation) @as(f32, 0.76) else 0.60)) continue;
                for (outcrops) |rock| {
                    if (rock.clearance(x, z) < 0.30 + radius * 0.65) break;
                } else {
                    const h = t.height(x, z);
                    const footing = if (vegetation) h else @min(h, t.height(x + radius * 0.4, z), t.height(x, z - radius * 0.4));
                    b.scenery.append(b.gpa, .{
                        .kind = api.props.localKind(base + @backingInt(asset)),
                        .pos = api.vec(x, footing - (if (exposed_shelf) size * 0.68 else 0.018), z),
                        .yaw = if (exposed_shelf) std.math.atan2(normal.x, normal.z) else turn,
                        .scale = size,
                    }) catch return;
                    remaining[site.sector] -= cost;
                    if (exposed_shelf) has_shelf[site.sector] = true;
                }
            }
        }
    }
}

fn routeSector(x: f32, z: f32) usize {
    const samples = circuit.def.route.?.samples;
    var nearest: usize = 0;
    var distance: f32 = std.math.inf(f32);
    var i: usize = 0;
    while (i < samples.len) : (i += 4) {
        const dx = samples[i].x - x;
        const dz = samples[i].z - z;
        const sq = dx * dx + dz * dz;
        if (sq >= distance) continue;
        nearest = i;
        distance = sq;
    }
    return nearest * sectors / samples.len;
}
