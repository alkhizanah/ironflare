const std = @import("std");
fn clearAir(p: anytype) @TypeOf(p) {
    var q = p;

    q.haze *= 0.5;
    q.look = .{ .on = true, .contrast = 0.28, .sat = 0.92, .gamma = 0.86, .vignette = 0.12, .lift = .{ 0.006, 0.006, 0.008 }, .glow = 0.15, .shadow = .{ 0, 0.008, 0.016 }, .high = .{ 0.04, 0.025, 0 }, .gloss = 0.8, .wet = 0.8, .rim = 0.5 };
    q.fog *= 0.8;

    return q;
}

fn sunlit(p: api.Palette, venue: Venue) api.Palette {
    var q = p;

    if (venue.sun_dir) |dir| q.sun_dir = dir;
    if (venue.sun_elevation) |elevation| q.sun_elevation = elevation;

    return q;
}

const api = @import("api.zig");
const woodland = @import("woodland.zig");
const suburb = @import("circuits/suburb.zig");
const Field = @import("scanfield.zig").Field;
const desert_kit = @import("desert_kit.zig");
const islands_kit = @import("islands_kit.zig");
const alpine_kit = @import("alpine_kit.zig");
const construction_kit = @import("construction_kit.zig");
const japan_kit = @import("japan_kit.zig");
const lab_kit = @import("lab_kit.zig");
const forest_kit = @import("forest_kit.zig");
const fk_kit = forest_kit.kit;

const District = struct {
    center: [2]f32,
    reach: [2]f32,
};

const StreetBlock = struct {
    center: [2]f32,
    reach: [2]f32,
    lots: [2]u8,
    first: usize,
};

const Site = struct {
    kind: api.Kind,
    from: [2]f32,
    to: [2]f32,
    yaw: ?f32 = null,
};

fn site(kind: anytype, from: [2]f32, to: [2]f32, yaw: ?f32) Site {
    return .{ .kind = api.Kit(@TypeOf(kind)).of(kind), .from = from, .to = to, .yaw = yaw };
}

const Side = enum { left, right, both, either };

const Row = struct {
    zone: api.Zone,
    kinds: []const api.Kind,
    every: f32,
    offset: [2]f32,
    side: Side = .both,
    scale: [2]f32 = .{ 1, 1 },
    loose: f32 = 0.35,
    slope: f32 = 0.82,
    turn: f32 = 0,
    spin: bool = false,
    reach: f32 = 0,
    avoid: bool = false,
    clump: usize = 1,
};

const Feature = struct {
    kind: api.Kind,
    at: f32,
    offset: f32,
    turn: f32 = 0,
    scale: f32 = 1,
};

fn feature(kind: anytype, at: f32, offset: f32, turn: f32, scale: f32) Feature {
    return .{ .kind = api.Kit(@TypeOf(kind)).of(kind), .at = at, .offset = offset, .turn = turn, .scale = scale };
}

const Woods = struct {
    species: woodland.Species,
    margin: f32,
    spacing: f32 = 12,
};

const Stand = struct {
    kinds: []const api.Kind,
    margin: f32,
    spacing: f32 = 9,
    scale: [2]f32 = .{ 1, 1.4 },
    slope: f32 = 0.55,
    cover: f32 = 0.35,
    reach: f32 = 250,
    low: f32 = -99,
    skip: []const api.Zone = &.{},
};

const Venue = struct {
    note: [:0]const u8,
    ground: [3]f32,
    gravel: [3]f32,
    edge: [3]f32,
    cover: [3]f32,
    apron: [3]f32,
    scenery_start: [2]f32,
    districts: [2]District,
    sites: []const Site,
    roadside: []const api.Kind,
    landmarks: []const api.Kind,
    frontage: []const api.Kind,
    blocks: []const StreetBlock = &.{},
    rows: []const Row = &.{},
    extra: []const Row = &.{},
    features: []const Feature = &.{},
    lots: [2]u8 = .{ 6, 6 },
    setback: f32 = 4.3,
    coast: bool = false,
    lake: ?f32 = null,
    woods: ?Woods = null,
    stands: []const Stand = &.{},
    borrow: []const api.Info = &.{},
    sun_dir: ?[3]f32 = null,
    sun_elevation: ?f32 = null,
};

fn lent(comptime base: usize, comptime j: usize) api.Kind {
    return api.props.localKind(base + j);
}

const lab_trees = [_]api.Info{ lab_kit.table[@backingInt(lab_kit.K.tree)], lab_kit.table[@backingInt(lab_kit.K.tree2)], lab_kit.table[@backingInt(lab_kit.K.shrub)] };
const ck_tree = lent(construction_kit.table.len, 0);
const ck_tree2 = lent(construction_kit.table.len, 1);
const ck_shrub = lent(construction_kit.table.len, 2);

const SC = enum { joshua_a, joshua_b, saguaro_a, saguaro_b, saguaro_c, sagebrush, rock_e, rock_a, rock_b, rock_c, rock_d, cliff_b, pillar, grey_a, grey_b, grey_c, grey_d, bush_a, bush_b, bush_c, bush_d, rail, fpine, fpines };

const scan_set = [_]api.Info{
    .{ .file = "scan/joshua_a.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -0.832, 0.000, -0.796 }, .max = .{ 5.605, 6.000, 2.788 } },
    .{ .file = "scan/joshua_b.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.185, 0.000, -1.554 }, .max = .{ 1.340, 6.984, 1.883 } },
    .{ .file = "scan/saguaro_a.glb", .scale = 1.00, .collide = .cylinder, .group = .tree, .foliage = false, .min = .{ -0.846, 0.010, -1.097 }, .max = .{ 0.620, 4.954, 1.100 } },
    .{ .file = "scan/saguaro_b.glb", .scale = 1.00, .collide = .cylinder, .group = .tree, .foliage = false, .min = .{ -1.445, 0.003, -1.095 }, .max = .{ 1.550, 6.175, 1.238 } },
    .{ .file = "scan/saguaro_c.glb", .scale = 1.00, .collide = .cylinder, .group = .tree, .foliage = false, .min = .{ -0.369, 0.000, -0.378 }, .max = .{ 0.372, 7.400, 0.368 } },
    .{ .file = "scan/sagebrush.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.416, 0.000, -0.302 }, .max = .{ 0.377, 1.300, 0.271 } },
    .{ .file = "scan/rock_e.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.585, -0.312, -1.605 }, .max = .{ 1.585, 2.288, 1.602 } },
    .{ .file = "scan/rock_a.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -0.859, -0.142, -0.578 }, .max = .{ 0.859, 1.056, 0.578 } },
    .{ .file = "scan/rock_b.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.297, -0.168, -1.397 }, .max = .{ 1.297, 1.232, 1.397 } },
    .{ .file = "scan/rock_c.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.004, -0.132, -0.338 }, .max = .{ 1.010, 0.964, 0.338 } },
    .{ .file = "scan/rock_d.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -0.855, -0.180, -0.622 }, .max = .{ 0.855, 1.320, 0.622 } },
    .{ .file = "scan/cliff_b.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -9.797, -1.440, -7.540 }, .max = .{ 9.797, 10.560, 7.531 } },
    .{ .file = "scan/pillar.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -8.125, -2.160, -7.614 }, .max = .{ 8.125, 15.840, 7.614 } },
    .{ .file = "scan/grey_a.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.777, -0.192, -1.128 }, .max = .{ 1.777, 1.405, 1.130 } },
    .{ .file = "scan/grey_b.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.178, -0.156, -1.024 }, .max = .{ 1.179, 1.140, 1.025 } },
    .{ .file = "scan/grey_c.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -3.766, -0.376, -3.045 }, .max = .{ 3.765, 2.816, 3.044 } },
    .{ .file = "scan/grey_d.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -22.200, -1.065, -13.055 }, .max = .{ 22.236, 7.920, 13.026 } },
    .{ .file = "scan/bush_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.884, 0.000, -0.986 }, .max = .{ 0.969, 2.400, 1.213 } },
    .{ .file = "scan/bush_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.667, 0.000, -0.686 }, .max = .{ 1.193, 2.000, 0.783 } },
    .{ .file = "scan/bush_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.406, 0.000, -0.439 }, .max = .{ 0.341, 1.400, 0.351 } },
    .{ .file = "scan/bush_d.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.534, 0.000, -0.627 }, .max = .{ 0.510, 0.800, 0.453 } },
    .{ .file = "frontier/fence.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.205, -0.430, -0.095 }, .max = .{ 1.205, 1.430, 0.085 } },
    .{ .file = "forest/pine.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -1.739, 0.000, -1.589 }, .max = .{ 1.739, 9.050, 1.589 } },
    .{ .file = "forest/pines.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.522, 0.000, -1.991 }, .max = .{ 2.522, 9.050, 1.991 } },
};

fn scanKind(comptime kit: type, comptime v: SC) api.Kind {
    return lent(kit.table.len, @backingInt(v));
}

fn scans(comptime kit: type, comptime values: []const SC) []const api.Kind {
    const out = comptime init: {
        var list: [values.len]api.Kind = undefined;
        for (values, &list) |v, *p| p.* = scanKind(kit, v);
        break :init list;
    };
    return &out;
}

const dk = desert_kit.K;
const ak = alpine_kit.K;

pub const desert = Circuit("desert", @import("desert.zig").def, .{
    .note = "Frontier main street, a red rock canyon and the mine switchback",
    .sun_dir = .{ 0.33, 0.3, -0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 163, 127, 78 },
    .gravel = .{ 188, 147, 97 },
    .edge = .{ 128, 86, 54 },
    .cover = .{ 123, 116, 73 },
    .apron = .{ 176, 132, 89 },
    .scenery_start = .{ -60, -150 },
    .districts = .{ .{ .center = .{ -40, -150 }, .reach = .{ 150, 26 } }, .{ .center = .{ -150, -40 }, .reach = .{ 40, 60 } } },
    .sites = &.{},
    .roadside = scans(desert_kit, &.{ .sagebrush, .rock_a, .sagebrush, .rock_c }),
    .landmarks = kinds(dk, &.{.watertower}),
    .frontage = kinds(dk, &.{.house_3}),
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(dk, &.{ .house_3, .house_0, .house_6, .house_10, .house_1, .house_7, .house_4, .house_8 }), .every = 13.5, .offset = .{ 10.5, 11.5 }, .loose = 0.04 },
        .{ .zone = .town, .kinds = kinds(dk, &.{.pole}), .every = 27, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(dk, &.{.lantern}), .every = 27, .offset = .{ 3.0, 3.0 }, .side = .left, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(dk, &.{ .barrel, .crate, .bench, .box, .barrel, .chest }), .every = 9, .offset = .{ 3.6, 5.2 }, .side = .either, .spin = true },
        .{ .zone = .town, .kinds = kinds(dk, &.{ .house_11, .windmill, .house_4, .deadtree, .house_8 }), .every = 31, .offset = .{ 27, 34 }, .side = .either, .scale = .{ 1, 1.1 } },
        .{ .zone = .open, .kinds = kinds(dk, &.{.fence}), .every = 2.42, .offset = .{ 3.2, 3.2 }, .side = .left, .loose = 0 },
        .{ .zone = .open, .kinds = kinds(dk, &.{.pole}), .every = 30, .offset = .{ 4.4, 4.4 }, .side = .right, .loose = 0 },
        .{ .zone = .open, .kinds = scans(desert_kit, &.{ .sagebrush, .sagebrush, .rock_a, .sagebrush, .rock_c, .sagebrush }), .every = 4.5, .offset = .{ 3.5, 15 }, .scale = .{ 0.9, 1.5 }, .spin = true, .slope = 0.6 },
        .{ .zone = .open, .kinds = scans(desert_kit, &.{ .saguaro_a, .joshua_a, .saguaro_b, .joshua_b, .saguaro_c, .rock_b }), .every = 15, .offset = .{ 6, 22 }, .scale = .{ 1, 1.5 }, .spin = true, .slope = 0.6 },
        .{ .zone = .open, .kinds = scans(desert_kit, &.{ .rock_e, .rock_a, .rock_d, .rock_b }), .every = 11, .offset = .{ 5, 26 }, .scale = .{ 1.1, 2.2 }, .spin = true, .slope = 0.5 },
        .{ .zone = .cut, .kinds = scans(desert_kit, &.{ .rock_e, .rock_b, .rock_d, .rock_a, .rock_c }), .every = 5, .offset = .{ 3.2, 9 }, .scale = .{ 0.9, 1.6 }, .spin = true, .slope = 0.25 },
        .{ .zone = .cut, .kinds = scans(desert_kit, &.{ .pillar, .cliff_b, .pillar, .cliff_b }), .every = 46, .offset = .{ 24, 34 }, .scale = .{ 0.7, 1.1 }, .spin = true, .slope = 0.25, .side = .either },
        .{ .zone = .cut, .kinds = scans(desert_kit, &.{ .rock_a, .sagebrush, .rock_c, .sagebrush }), .every = 9, .offset = .{ 2.8, 5.5 }, .scale = .{ 0.8, 1.5 }, .spin = true, .slope = 0.7 },
        .{ .zone = .cut, .kinds = scans(desert_kit, &.{ .sagebrush, .saguaro_b, .sagebrush, .rock_e }), .every = 7, .offset = .{ 3, 6 }, .scale = .{ 0.9, 1.4 }, .spin = true, .slope = 0.5 },
        .{ .zone = .cut, .kinds = scans(desert_kit, &.{ .saguaro_c, .joshua_a }), .every = 26, .offset = .{ 7, 16 }, .scale = .{ 1.1, 1.6 }, .spin = true, .slope = 0.45 },
        .{ .zone = .crest, .kinds = kinds(dk, &.{.fence}), .every = 2.42, .offset = .{ 3.0, 3.0 }, .loose = 0 },
        .{ .zone = .crest, .kinds = scans(desert_kit, &.{ .joshua_b, .rock_e, .saguaro_a, .rock_b }), .every = 12, .offset = .{ 5, 14 }, .scale = .{ 1.1, 1.8 }, .spin = true, .slope = 0.4 },
        .{ .zone = .crest, .kinds = scans(desert_kit, &.{ .sagebrush, .rock_c, .sagebrush }), .every = 5, .offset = .{ 3.6, 10 }, .scale = .{ 0.9, 1.4 }, .spin = true, .slope = 0.5 },
        .{ .zone = .yard, .kinds = kinds(dk, &.{ .spoil, .orebin, .spoil, .box, .spoil }), .every = 14, .offset = .{ 6.5, 12 }, .spin = true, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(dk, &.{ .crate, .barrel, .box, .barrel }), .every = 6, .offset = .{ 3.4, 5.5 }, .side = .either, .spin = true },
        .{ .zone = .yard, .kinds = kinds(dk, &.{.pole}), .every = 24, .offset = .{ 3.6, 3.6 }, .side = .left, .loose = 0 },
        .{ .zone = .yard, .kinds = scans(desert_kit, &.{ .rock_a, .rock_d, .sagebrush }), .every = 5, .offset = .{ 4, 16 }, .scale = .{ 1, 1.8 }, .spin = true, .slope = 0.5 },
        .{ .zone = .open, .kinds = kinds(dk, &.{.fence}), .every = 2.42, .offset = .{ 3.2, 3.2 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .open, .kinds = kinds(dk, &.{.lantern}), .every = 36, .offset = .{ 3.6, 3.6 }, .side = .left, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(dk, &.{.lantern}), .every = 27, .offset = .{ 3.0, 3.0 }, .side = .right, .loose = 0 },
    },
    .features = &.{
        feature(dk.watertower, 0.035, -19, 0, 1.25),
        feature(dk.windmill, 0.12, 21, 0, 1.3),
        .{ .kind = scanKind(desert_kit, .cliff_b), .at = 0.21, .offset = 46, .turn = 0.4, .scale = 1.6 },
        .{ .kind = scanKind(desert_kit, .cliff_b), .at = 0.33, .offset = -44, .turn = 1.1, .scale = 1.4 },
        .{ .kind = scanKind(desert_kit, .pillar), .at = 0.41, .offset = 34, .turn = 0.2, .scale = 1.3 },
        .{ .kind = scanKind(desert_kit, .pillar), .at = 0.52, .offset = -52, .turn = 2.0, .scale = 1.4 },
        .{ .kind = scanKind(desert_kit, .cliff_b), .at = 0.64, .offset = 40, .turn = 0.7, .scale = 1.3 },
        feature(dk.headframe, 0.80, -17, 0, 1.3),
        feature(dk.orebin, 0.83, 15, 0, 1.25),
        feature(dk.headframe, 0.865, 20, 0.6, 1.1),
        feature(dk.watertower, 0.935, 16, 0, 1.1),
        .{ .kind = scanKind(desert_kit, .pillar), .at = 0.74, .offset = -38, .turn = 1.6, .scale = 1.2 },
    },
    .borrow = &scan_set,
    .stands = &.{
        .{ .kinds = scans(desert_kit, &.{ .sagebrush, .sagebrush, .rock_a, .sagebrush, .rock_c, .sagebrush, .rock_d, .sagebrush }), .margin = 5.5, .spacing = 3.6, .scale = .{ 0.9, 1.7 }, .slope = 0.4, .cover = 0.18, .reach = 24, .skip = &.{.town} },
        .{ .kinds = scans(desert_kit, &.{ .saguaro_a, .rock_e, .sagebrush, .joshua_a, .saguaro_b, .rock_b, .joshua_b, .sagebrush, .saguaro_c, .rock_d }), .margin = 7, .spacing = 7.5, .scale = .{ 1.1, 2.1 }, .slope = 0.35, .cover = 0.22, .reach = 80, .skip = &.{.town} },
        .{ .kinds = scans(desert_kit, &.{ .rock_e, .rock_b, .joshua_a, .rock_d, .saguaro_b, .joshua_b }), .margin = 40, .spacing = 11, .scale = .{ 1.2, 2.2 }, .slope = 0.3, .cover = 0.32 },
    },
});
const ik = islands_kit.K;

pub const islands = Circuit("islands", @import("islands.zig").def, .{
    .note = "Harbour quay, a limestone cliff shelf, the windmill headland and olive terraces",
    .sun_dir = .{ 0.33, 0.3, -0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 172, 152, 106 },
    .gravel = .{ 193, 182, 150 },
    .edge = .{ 158, 146, 120 },
    .cover = .{ 118, 124, 82 },
    .apron = .{ 196, 186, 164 },
    .scenery_start = .{ -60, -146 },
    .districts = .{ .{ .center = .{ -20, -161 }, .reach = .{ 160, 12 } }, .{ .center = .{ 88, -186 }, .reach = .{ 6, 22 } } },
    .sites = &.{},
    .roadside = kinds(ik, &.{ .olive, .cypress, .parapet, .lamp, .bougain, .pine, .swall }),
    .landmarks = kinds(ik, &.{ .windmill, .cube2b, .cube1c, .taverna, .cube3, .windmill, .boathouse }),
    .frontage = kinds(ik, &.{ .cube2b, .taverna, .cube1c, .cube3, .cube2 }),
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(ik, &.{ .cube1, .cube2b, .cube2, .cube1, .cube3, .cube2b, .cube2, .cube1 }), .every = 9.2, .offset = .{ 6.4, 7.6 }, .side = .left, .scale = .{ 1, 1.15 }, .loose = 0.22, .slope = 0.45 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .cube2, .cube3, .cube2b, .cube1, .cube2, .cube1, .cube3, .cube1 }), .every = 17, .offset = .{ 13, 16 }, .side = .left, .scale = .{ 1, 1.2 }, .loose = 0.1, .slope = 0.4 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .cube3, .cypress, .cube2, .olive, .cube2b, .cypress }), .every = 14, .offset = .{ 21, 30 }, .side = .left, .scale = .{ 1, 1.2 }, .loose = 0.15, .slope = 0.4 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .cypress, .olive, .cypress, .olive }), .every = 12, .offset = .{ 32, 46 }, .side = .left, .scale = .{ 1.05, 1.3 }, .loose = 0.2, .slope = 0.4 },
        .{ .zone = .town, .kinds = kinds(ik, &.{.lamp}), .every = 16, .offset = .{ 3.1, 3.1 }, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .cypress, .bougain, .olive, .cypress, .olive }), .every = 9, .offset = .{ 9, 18 }, .side = .left, .scale = .{ 1.1, 1.4 }, .spin = true, .slope = 0.4 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .pot, .bougain, .pot, .bougain, .pot }), .every = 6.5, .offset = .{ 3.2, 4.0 }, .side = .left, .spin = true, .slope = 0.5 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .parasol, .taverna, .taverna }), .every = 14, .offset = .{ 4.0, 4.6 }, .side = .left, .spin = true, .slope = 0.5 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .bollard, .jar, .bollard, .nets, .bollard }), .every = 6, .offset = .{ 3.4, 9 }, .side = .right, .spin = true, .slope = 0.5 },
        .{ .zone = .town, .kinds = kinds(ik, &.{.quay}), .every = 4.4, .offset = .{ 12.6, 12.6 }, .side = .right, .loose = 0, .slope = 0 },
        .{ .zone = .town, .kinds = kinds(ik, &.{ .parasol, .taverna, .parasol }), .every = 19, .offset = .{ 4.2, 5.4 }, .side = .right, .spin = true, .slope = 0.5 },
        .{ .zone = .town, .kinds = kinds(ik, &.{.boathouse}), .every = 62, .offset = .{ 9.4, 9.8 }, .side = .right, .loose = 0.2, .slope = 0 },
        .{ .zone = .shelf, .kinds = kinds(ik, &.{ .pine, .cypress, .pine, .olive, .cypress }), .every = 12.6, .offset = .{ 12, 28 }, .side = .left, .scale = .{ 1.2, 1.7 }, .spin = true, .slope = 0.4 },
        .{ .zone = .shelf, .kinds = kinds(ik, &.{ .cypress, .pine }), .every = 23, .offset = .{ 3.4, 4.4 }, .side = .right, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.45 },
        .{ .zone = .crest, .kinds = kinds(ik, &.{.swall}), .every = 5.2, .offset = .{ 4.0, 4.0 }, .scale = .{ 1.3, 1.3 }, .loose = 0, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(ik, &.{.windmill}), .every = 42, .offset = .{ 12, 20 }, .side = .right, .scale = .{ 1.1, 1.3 }, .slope = 0.6 },
        .{ .zone = .shelf, .kinds = kinds(ik, &.{ .pine, .rbush, .cypress, .bush }), .every = 9, .offset = .{ 6, 16 }, .side = .right, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.3 },
        .{ .zone = .crest, .kinds = kinds(ik, &.{ .haystack, .hay, .olive, .cypress, .hay, .cube1 }), .every = 14, .offset = .{ 6, 20 }, .side = .left, .scale = .{ 1, 1.3 }, .spin = true, .slope = 0.6 },
        .{ .zone = .crest, .kinds = kinds(ik, &.{ .cypress, .olive, .pine, .pine }), .every = 12.6, .offset = .{ 10, 34 }, .scale = .{ 1.1, 1.6 }, .spin = true, .slope = 0.35 },
        .{ .zone = .cut, .kinds = kinds(ik, &.{ .pine, .cypress, .pine, .olive }), .every = 10.8, .offset = .{ 9, 34 }, .scale = .{ 1.2, 1.7 }, .spin = true, .slope = 0.2 },
        .{ .zone = .grove, .kinds = kinds(ik, &.{.swall}), .every = 5.2, .offset = .{ 4.0, 4.0 }, .scale = .{ 1.3, 1.3 }, .loose = 0, .slope = 0.5 },
        .{ .zone = .grove, .kinds = kinds(ik, &.{.cypress}), .every = 21.6, .offset = .{ 8, 18 }, .side = .right, .scale = .{ 1.2, 1.5 }, .loose = 0.05, .slope = 0.5 },
        .{ .zone = .grove, .kinds = kinds(ik, &.{ .olive, .olive, .lemon, .olive }), .every = 12.6, .offset = .{ 8, 18 }, .side = .left, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.5 },
        .{ .zone = .grove, .kinds = kinds(ik, &.{ .olive, .lemon, .olive, .haystack, .olive }), .every = 8, .offset = .{ 10, 17 }, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.5 },
        .{ .zone = .grove, .kinds = kinds(ik, &.{ .olive, .cypress, .pine, .olive, .cube1c, .olive }), .every = 9, .offset = .{ 20, 36 }, .scale = .{ 1.1, 1.6 }, .spin = true, .slope = 0.5 },
        .{ .zone = .water, .kinds = kinds(ik, &.{ .pine, .pine, .cypress }), .every = 23.4, .offset = .{ 8, 18 }, .side = .right, .scale = .{ 1.2, 1.6 }, .spin = true, .slope = 0.4 },
        .{ .zone = .water, .kinds = kinds(ik, &.{ .pine, .olive, .cypress, .pine, .lemon }), .every = 9.9, .offset = .{ 8, 26 }, .side = .left, .scale = .{ 1.1, 1.7 }, .spin = true, .slope = 0.4 },
        .{ .zone = .water, .kinds = kinds(ik, &.{ .cube1c, .cube2b, .cube1, .cube2 }), .every = 17, .offset = .{ 18, 30 }, .side = .left, .scale = .{ 1, 1.15 }, .slope = 0.6 },
    },
    .features = &.{
        feature(ik.windmill, 0.1285, 40, 1.2, 1.2),
        feature(ik.boathouse, 0.035, 7.6, 0, 1),
        feature(ik.boathouse, 0.088, 7.6, 0, 1),
        feature(ik.boathouse, 0.965, 7.6, 0, 1),
        feature(ik.windmill, 0.045, -52, 0.3, 1.35),
        feature(ik.windmill, 0.105, -44, -0.2, 1.3),
        feature(ik.windmill, 0.98, -40, 0.5, 1.25),
        feature(ik.windmill, 0.25, -46, 0.2, 1.3),
        feature(ik.windmill, 0.31, -40, -0.4, 1.3),
        feature(ik.windmill, 0.60, -30, 0.6, 1.25),
        feature(ik.windmill, 0.75, -40, 0.1, 1.3),
        feature(ik.cube3, 0.70, -30, 0.3, 1.2),
        feature(ik.cube2c, 0.715, -36, 0.9, 1.2),
        feature(ik.cube2b, 0.86, -40, 0.4, 1.2),
        feature(ik.cube3, 0.875, -48, 0, 1.2),
    },
    .borrow = &scan_set,
    .stands = &.{
        .{ .kinds = kinds(ik, &.{ .pine, .cypress, .pine, .olive, .cypress, .pine }), .margin = 7, .spacing = 6, .scale = .{ 1.1, 1.7 }, .slope = 0.4, .cover = 0.26, .reach = 70, .skip = &.{.town} },
        .{ .kinds = kinds(ik, &.{ .pine, .olive, .cypress, .pine }), .margin = 40, .spacing = 10, .scale = .{ 1.2, 1.8 }, .slope = 0.4, .cover = 0.32 },
    },
    .lots = .{ 5, 3 },
    .setback = 5.2,
    .coast = true,
});
pub const alpine = Circuit("alpine", @import("alpine.zig").def, .{
    .note = "Ski village, spruce hairpins, a rock shelf and the summit lifts",
    .sun_dir = .{ 0.33, 0.3, -0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 172, 146, 94 },
    .gravel = .{ 128, 120, 106 },
    .edge = .{ 92, 96, 99 },
    .cover = .{ 148, 126, 80 },
    .apron = .{ 146, 136, 118 },
    .scenery_start = .{ -40, -168 },
    .districts = .{ .{ .center = .{ -4, -168 }, .reach = .{ 53, 15 } }, .{ .center = .{ -110, 158 }, .reach = .{ 35, 35 } } },
    .sites = &.{},
    .roadside = kinds(ak, &.{.spruce}),
    .landmarks = kinds(ak, &.{.chalet}),
    .frontage = kinds(ak, &.{.chalet}),
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(ak, &.{ .chalet, .aframe, .logcabin, .refuge, .cabin, .aframe, .logcabin, .chalet, .washhouse, .refuge }), .every = 24, .offset = .{ 12.5, 14 }, .loose = 0.08, .slope = 0.7 },
        .{ .zone = .town, .kinds = kinds(ak, &.{.flood}), .every = 30, .offset = .{ 3.4, 3.4 }, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(ak, &.{ .bench, .skirack, .cordwood, .sled, .picnic }), .every = 10, .offset = .{ 3.6, 6.5 }, .side = .either, .spin = true },
        .{ .zone = .town, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 30, .offset = .{ 24, 40 }, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.6 },
        .{ .zone = .grove, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 26, .offset = .{ 24, 44 }, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .cut, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 22, .offset = .{ 16, 34 }, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .shelf, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 22, .offset = .{ 22, 40 }, .side = .right, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.35 },
        .{ .zone = .shelf, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 20, .offset = .{ 20, 40 }, .side = .left, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.45 },
        .{ .zone = .crest, .kinds = kinds(ak, &.{.pylon}), .every = 34, .offset = .{ 20, 20 }, .side = .right, .loose = 0, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(ak, &.{ .cannon, .marker, .gate, .marker }), .every = 15, .offset = .{ 6, 10 }, .side = .either, .slope = 0.5 },
        .{ .zone = .crest, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 26, .offset = .{ 22, 40 }, .side = .right, .scale = .{ 2.0, 2.8 }, .spin = true, .slope = 0.5 },
        .{ .zone = .open, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 34, .offset = .{ 26, 48 }, .scale = .{ 2.2, 3.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .open, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 70, .offset = .{ 12, 22 }, .scale = .{ 1.6, 2.4 }, .loose = 0.5, .spin = true, .slope = 0.5 },
        .{ .zone = .open, .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine }), .every = 38, .offset = .{ 9, 16 }, .scale = .{ 1.6, 2.2 }, .loose = 0.45, .spin = true, .slope = 0.55 },
        .{ .zone = .grove, .kinds = kinds(ak, &.{ .boulders, .slab, .outcrop, .boulders }), .every = 34, .offset = .{ 3.4, 5.5 }, .side = .either, .scale = .{ 1.1, 1.7 }, .spin = true, .slope = 0.6, .loose = 0.4, .clump = 3 },
        .{ .zone = .open, .kinds = kinds(ak, &.{ .slab, .boulders, .outcrop }), .every = 38, .offset = .{ 3.4, 5.5 }, .side = .either, .scale = .{ 1.1, 1.7 }, .spin = true, .slope = 0.6, .loose = 0.4, .clump = 3 },
        .{ .zone = .cut, .kinds = kinds(ak, &.{ .boulders, .outcrop, .slab }), .every = 28, .offset = .{ 3.2, 5 }, .side = .either, .scale = .{ 1.1, 1.8 }, .spin = true, .slope = 0.7, .loose = 0.4, .clump = 3 },
    },
    .features = &.{
        feature(ak.base, 0.035, -24, 0, 1.1),
        feature(ak.top, 0.66, 26, 0, 1.2),
        feature(ak.lookout, 0.575, 14, 0, 1.1),
        feature(ak.falls, 0.47, 6.2, 0, 1.7),
        feature(ak.falls, 0.58, 6.4, 0, 1.8),
        feature(ak.exploder, 0.45, -11, 0, 1.2),
        feature(ak.patrol, 0.69, -14, 0, 1.1),
        feature(ak.starthut, 0.64, -9, 0, 1.1),
        feature(ak.mast, 0.68, 12, 0, 1.4),
    },
    .borrow = &scan_set,
    .stands = &.{
        .{ .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine, .fpine, .fpines, .fpine }), .margin = 22, .spacing = 5.5, .scale = .{ 1.5, 2.2 }, .slope = 0.45, .cover = 0.36, .reach = 90 },
        .{ .kinds = scans(alpine_kit, &.{ .fpine, .fpines, .fpine, .fpines, .fpine }), .margin = 40, .spacing = 8.5, .scale = .{ 1.5, 2.1 }, .slope = 0.5, .cover = 0.3 },
    },
});
const ck = construction_kit.K;

pub const construction = Circuit("construction", @import("construction.zig").def, .{
    .note = "Hoarded city blocks, a deep excavation and the container yard",
    .sun_dir = .{ 0.33, 0.3, -0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 160, 133, 99 },
    .gravel = .{ 158, 149, 132 },
    .edge = .{ 106, 103, 97 },
    .cover = .{ 117, 107, 91 },
    .apron = .{ 151, 151, 140 },
    .scenery_start = .{ -60, -166 },
    .districts = .{ .{ .center = .{ -40, -166 }, .reach = .{ 120, 20 } }, .{ .center = .{ -168, 70 }, .reach = .{ 20, 40 } } },
    .sites = &.{},
    .roadside = kinds(ck, &.{.hoarding}),
    .landmarks = kinds(ck, &.{.crane}),
    .frontage = kinds(ck, &.{.cabins}),
    .rows = &.{
        .{ .zone = .yard, .kinds = kinds(ck, &.{.hoarding}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .right, .loose = 0 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{.lamp}), .every = 40, .offset = .{ 4.8, 4.8 }, .loose = 0 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{ .box_blue, .genset, .skip, .pallet, .ibc, .box_green, .drums }), .every = 15, .offset = .{ 6.5, 9 }, .side = .right, .slope = 0.95 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{ .cabins, .silo }), .every = 60, .offset = .{ 16, 22 }, .side = .right, .slope = 0.95 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{ .scaffold, .rebar, .blocks, .formwork }), .every = 15, .offset = .{ 5.5, 7 }, .side = .left },
        .{ .zone = .town, .kinds = kinds(ck, &.{.hoarding}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .right, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(ck, &.{.lamp}), .every = 36, .offset = .{ 4.8, 4.8 }, .side = .either, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(ck, &.{ .scaffold, .formwork, .scafstack }), .every = 16, .offset = .{ 5.5, 7 }, .side = .either },
        .{ .zone = .town, .kinds = kinds(ck, &.{.cabins}), .every = 55, .offset = .{ 17, 20 }, .side = .right, .slope = 0.95 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{.precast}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{.pilewall}), .every = 7.9, .offset = .{ 7.3, 7.3 }, .side = .left, .loose = 0, .slope = 0.1 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{ .formwork, .rebarmat, .starter, .mixer, .framebay, .tracks, .puddle, .rebar, .core }), .every = 13, .offset = .{ 14, 44 }, .side = .left, .spin = true, .slope = 0.9 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .right, .loose = 0 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{.lamp}), .every = 40, .offset = .{ 4.8, 4.8 }, .side = .right, .loose = 0 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{ .box_red, .spoil, .box_green, .spoil, .box_blue }), .every = 20, .offset = .{ 7, 14 }, .side = .right, .slope = 0.95 },
        .{ .zone = .shelf, .kinds = kinds(ck, &.{ .cabins, .silo }), .every = 60, .offset = .{ 18, 28 }, .side = .right, .slope = 0.95 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{.barrier}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{.lamp}), .every = 40, .offset = .{ 4.5, 4.5 }, .loose = 0 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{ .spoil, .drums, .spoil, .pallet, .spoil, .timber }), .every = 8, .offset = .{ 4, 14 }, .side = .right, .scale = .{ 1, 1.8 }, .spin = true, .slope = 0.85 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{ .spoil, .pipes, .spoil, .spoil }), .every = 11, .offset = .{ 5, 16 }, .side = .left, .scale = .{ 1, 1.25 }, .spin = true, .slope = 0.75 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{ .cabins, .silo }), .every = 60, .offset = .{ 16, 28 }, .side = .right, .slope = 0.95 },
        .{ .zone = .open, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .open, .kinds = kinds(ck, &.{.lamp}), .every = 40, .offset = .{ 4.6, 4.6 }, .loose = 0 },
        .{ .zone = .open, .kinds = kinds(ck, &.{ .spoil, .skip, .spoil, .timber, .spoil, .spool }), .every = 9, .offset = .{ 4, 12 }, .side = .right, .scale = .{ 1, 1.3 }, .spin = true, .slope = 0.85 },
        .{ .zone = .open, .kinds = kinds(ck, &.{ .silo, .cabins }), .every = 55, .offset = .{ 9, 18 }, .side = .left, .slope = 0.95 },
        .{ .zone = .open, .kinds = kinds(ck, &.{ .box_red, .cabins, .box_blue }), .every = 45, .offset = .{ 14, 26 }, .side = .right, .slope = 0.95 },
        .{ .zone = .grove, .kinds = kinds(ck, &.{ .box_red, .box_blue, .box_green, .box_blue, .box_red, .box_green, .box_blue }), .every = 6.6, .offset = .{ 5.2, 5.8 }, .side = .right, .loose = 0.08, .slope = 0.95 },
        .{ .zone = .grove, .kinds = kinds(ck, &.{.fence}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .side = .left, .loose = 0 },
        .{ .zone = .grove, .kinds = kinds(ck, &.{ .box_green, .box_red, .cabins, .box_blue }), .every = 22, .offset = .{ 9, 14 }, .side = .left, .loose = 0.15, .slope = 0.95 },
        .{ .zone = .grove, .kinds = kinds(ck, &.{.lamp}), .every = 40, .offset = .{ 4.2, 4.2 }, .side = .either, .loose = 0 },
        .{ .zone = .cut, .kinds = kinds(ck, &.{.precast}), .every = 4.0, .offset = .{ 4.0, 4.0 }, .loose = 0, .slope = 0.6 },
        .{ .zone = .cut, .kinds = kinds(ck, &.{ .spoil, .sandbags, .spoil, .pipes, .spoil, .lights }), .every = 9, .offset = .{ 4.5, 10 }, .scale = .{ 1, 1.25 }, .spin = true, .slope = 0.8 },
        .{ .zone = .cut, .kinds = kinds(ck, &.{.spoil}), .every = 13, .offset = .{ 9, 22 }, .scale = .{ 1.6, 2.6 }, .spin = true, .slope = 0.8 },
        .{ .zone = .yard, .kinds = kinds(ck, &.{.spoil}), .every = 14, .offset = .{ 12, 26 }, .scale = .{ 1.5, 2.4 }, .spin = true, .slope = 0.8 },
        .{ .zone = .crest, .kinds = kinds(ck, &.{.spoil}), .every = 14, .offset = .{ 12, 26 }, .side = .left, .scale = .{ 1.5, 2.4 }, .spin = true, .slope = 0.8 },
        .{ .zone = .open, .kinds = kinds(ck, &.{.spoil}), .every = 16, .offset = .{ 10, 24 }, .side = .left, .scale = .{ 1.5, 2.2 }, .spin = true, .slope = 0.8 },
    },
    .features = &.{
        feature(ck.crane, 0.05, 40, 0.6, 1.1),
        feature(ck.tower, 0.24, -40, 0.3, 1.25),
        feature(ck.crane, 0.29, -30, 1.4, 1.2),
        feature(ck.silo, 0.31, 13, 0, 1.2),
        feature(ck.crane, 0.58, 40, 0.9, 1.1),
        feature(ck.tower2, 0.66, -30, 1.2, 1.2),
        feature(ck.crane, 0.82, -42, 2.4, 1.2),
        feature(ck.frame, 0.12, -28, 0.5, 1.1),
    },
    .stands = &.{
        .{ .kinds = &.{ ck_tree, ck_shrub, ck_tree2, ck_shrub, ck_tree }, .margin = 6, .spacing = 7, .scale = .{ 1.2, 1.9 }, .slope = 0.35, .cover = 0.22, .reach = 80, .skip = &.{ .yard, .town } },
        .{ .kinds = &.{ ck_shrub, ck_shrub, lent(construction_kit.table.len, 2) }, .margin = 3.4, .spacing = 4.2, .scale = .{ 0.9, 1.4 }, .slope = 0.35, .cover = 0.2, .reach = 14, .skip = &.{ .yard, .town, .grove } },
        .{ .kinds = &.{ ck_tree, ck_tree2, ck_tree }, .margin = 60, .spacing = 10, .scale = .{ 1.4, 2.1 }, .slope = 0.4, .cover = 0.32 },
        .{ .kinds = kinds(ck, &.{ .tower, .frame, .tower2, .cabins, .frame, .silo }), .margin = 45, .spacing = 34, .scale = .{ 1.0, 1.25 }, .slope = 0.85, .cover = 0.32 },
        .{ .kinds = kinds(ck, &.{ .spoil, .spoil, .timber, .pipes, .spoil }), .margin = 14, .spacing = 12, .scale = .{ 1.2, 2.2 }, .slope = 0.6, .cover = 0.42, .reach = 45 },
    },
    .borrow = &lab_trees,
});
const jk = japan_kit.K;
const jturn = std.math.pi;
const jwire = std.math.pi / 2.0;

pub const japan = Circuit("japan", @import("japan.zig").def, .{
    .note = "Shopfront streets, a blossom climb and the hilltop crest over the roofs",
    .sun_dir = .{ 0.33, 0.3, -0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 115, 135, 100 },
    .gravel = .{ 150, 147, 139 },
    .edge = .{ 112, 110, 104 },
    .cover = .{ 80, 108, 73 },
    .apron = .{ 164, 156, 145 },
    .scenery_start = .{ -60, -170 },
    .districts = .{ .{ .center = .{ -30, -170 }, .reach = .{ 120, 25 } }, .{ .center = .{ 60, -75 }, .reach = .{ 40, 40 } } },
    .sites = &.{},
    .roadside = kinds(jk, &.{.cherry}),
    .landmarks = kinds(jk, &.{.tower}),
    .frontage = kinds(jk, &.{.shop3}),
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(jk, &.{ .shop2, .konbini, .shop3, .shop2, .corner, .konbini, .shop3 }), .every = 9.6, .offset = .{ 6.9, 7.3 }, .loose = 0.04, .slope = 0.75, .turn = jturn },
        .{ .zone = .town, .kinds = kinds(jk, &.{ .vending, .postbox, .vending }), .every = 14, .offset = .{ 4.6, 5.0 }, .slope = 0.7, .turn = jturn },
        .{ .zone = .town, .kinds = kinds(jk, &.{.pole}), .every = 8.18, .offset = .{ 3.0, 3.0 }, .reach = 0.4, .side = .right, .loose = 0, .turn = jwire },
        .{ .zone = .town, .kinds = kinds(jk, &.{.lamp}), .every = 28, .offset = .{ 3.0, 3.0 }, .side = .left, .loose = 0 },
        .{ .zone = .open, .kinds = kinds(jk, &.{ .konbini, .shop2, .corner, .konbini, .shop2 }), .every = 9.8, .offset = .{ 7.0, 7.4 }, .side = .right, .loose = 0.04, .slope = 0.75, .turn = jturn },
        .{ .zone = .open, .kinds = kinds(jk, &.{ .parlour, .corner }), .every = 30, .offset = .{ 18, 22 }, .side = .right, .loose = 0.08, .slope = 0.92, .turn = jturn },
        .{ .zone = .open, .kinds = kinds(jk, &.{ .cherry, .maple, .maple }), .every = 14, .offset = .{ 5, 10 }, .side = .left, .scale = .{ 1.1, 1.4 }, .spin = true, .slope = 0.6 },
        .{ .zone = .open, .kinds = kinds(jk, &.{.blockwall}), .every = 5.0, .scale = .{ 1.3, 1.3 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .left, .loose = 0, .slope = 0.6 },
        .{ .zone = .open, .kinds = kinds(jk, &.{ .vending, .postbox, .vending }), .every = 11.2, .offset = .{ 4.6, 5.0 }, .side = .right, .slope = 0.7, .turn = jturn },
        .{ .zone = .open, .kinds = kinds(jk, &.{.pole}), .every = 8.18, .offset = .{ 3.0, 3.0 }, .reach = 0.4, .side = .right, .loose = 0, .turn = jwire },
        .{ .zone = .water, .kinds = kinds(jk, &.{ .shop2, .konbini, .corner, .shop2, .konbini }), .every = 9.8, .offset = .{ 7.0, 7.4 }, .side = .left, .loose = 0.04, .slope = 0.75, .turn = jturn },
        .{ .zone = .water, .kinds = kinds(jk, &.{ .parlour, .corner }), .every = 30, .offset = .{ 18, 22 }, .side = .left, .loose = 0.08, .slope = 0.75, .turn = jturn },
        .{ .zone = .water, .kinds = kinds(jk, &.{ .maple, .cherry, .maple }), .every = 14, .offset = .{ 5, 10 }, .side = .right, .scale = .{ 1.1, 1.4 }, .spin = true, .slope = 0.6 },
        .{ .zone = .water, .kinds = kinds(jk, &.{.blockwall}), .every = 5.0, .scale = .{ 1.3, 1.3 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .water, .kinds = kinds(jk, &.{ .vending, .postbox, .vending }), .every = 11.2, .offset = .{ 4.6, 5.0 }, .side = .left, .slope = 0.7, .turn = jturn },
        .{ .zone = .water, .kinds = kinds(jk, &.{.pole}), .every = 8.18, .offset = .{ 3.0, 3.0 }, .reach = 0.4, .side = .left, .loose = 0, .turn = jwire },
        .{ .zone = .grove, .kinds = kinds(jk, &.{.stonefence}), .every = 4.81, .scale = .{ 1.2, 1.2 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .right, .loose = 0, .slope = 0.5 },
        .{ .zone = .grove, .kinds = kinds(jk, &.{ .cherry, .maple, .maple, .cherry, .maple, .cherry, .cherry }), .every = 11, .offset = .{ 5, 13 }, .side = .right, .scale = .{ 1.2, 1.5 }, .spin = true, .slope = 0.3 },
        .{ .zone = .grove, .kinds = kinds(jk, &.{ .cherry, .maple, .cherry, .maple }), .every = 15, .offset = .{ 4, 10 }, .side = .left, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.3 },
        .{ .zone = .grove, .kinds = kinds(jk, &.{ .barhut, .corner, .shop3, .barhut }), .every = 39, .offset = .{ 16, 30 }, .side = .left, .loose = 0.25, .slope = 0.85, .turn = jturn },
        .{ .zone = .grove, .kinds = kinds(jk, &.{.lamp}), .every = 30, .offset = .{ 3.0, 3.0 }, .side = .left, .loose = 0, .reach = 0.4 },
        .{ .zone = .grove, .kinds = kinds(jk, &.{.bush}), .every = 5, .offset = .{ 3.8, 14 }, .scale = .{ 1.6, 2.8 }, .spin = true, .slope = 0.25 },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{.blockwall}), .every = 5.0, .scale = .{ 1.3, 1.3 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .right, .loose = 0, .slope = 0.5 },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{ .maple, .maple, .cherry, .maple, .cherry }), .every = 11, .offset = .{ 5, 13 }, .side = .right, .scale = .{ 1.2, 1.5 }, .spin = true, .slope = 0.2 },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{ .cherry, .cherry, .maple }), .every = 15, .offset = .{ 3.8, 8 }, .side = .left, .scale = .{ 1.1, 1.5 }, .spin = true, .slope = 0.25 },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{ .barhut, .corner, .shop3, .konbini, .barhut, .parlour }), .every = 33, .offset = .{ 16, 40 }, .side = .left, .loose = 0.3, .slope = 0.85, .turn = jturn },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{.lamp}), .every = 30, .offset = .{ 3.0, 3.0 }, .side = .right, .loose = 0, .reach = 0.4 },
        .{ .zone = .shelf, .kinds = kinds(jk, &.{.bush}), .every = 5, .offset = .{ 3.8, 12 }, .scale = .{ 1.6, 2.8 }, .spin = true, .slope = 0.2 },
        .{ .zone = .crest, .kinds = kinds(jk, &.{.cherry}), .every = 16, .offset = .{ 4, 10 }, .scale = .{ 1.2, 1.6 }, .spin = true, .slope = 0.3 },
        .{ .zone = .crest, .kinds = kinds(jk, &.{.stonefence}), .every = 4.81, .scale = .{ 1.2, 1.2 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .left, .loose = 0, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(jk, &.{ .bench, .vending, .bench, .lamp }), .every = 14, .offset = .{ 3.8, 4.2 }, .side = .left, .slope = 0.6, .turn = jturn },
        .{ .zone = .crest, .kinds = kinds(jk, &.{ .barhut, .parlour, .corner, .barhut }), .every = 33, .offset = .{ 18, 40 }, .loose = 0.3, .slope = 0.85, .turn = jturn },
        .{ .zone = .crest, .kinds = kinds(jk, &.{.pole}), .every = 8.18, .offset = .{ 3.0, 3.0 }, .reach = 0.4, .side = .right, .loose = 0, .turn = jwire },
        .{ .zone = .crest, .kinds = kinds(jk, &.{.bush}), .every = 5, .offset = .{ 3.8, 12 }, .scale = .{ 1.6, 2.6 }, .spin = true, .slope = 0.25 },
        .{ .zone = .cut, .kinds = kinds(jk, &.{.blockwall}), .every = 5.0, .scale = .{ 1.3, 1.3 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .loose = 0, .slope = 0.5 },
        .{ .zone = .cut, .kinds = kinds(jk, &.{ .maple, .maple, .cherry, .cherry, .maple }), .every = 12, .offset = .{ 4.8, 13 }, .scale = .{ 1.2, 1.5 }, .spin = true, .slope = 0.2 },
        .{ .zone = .cut, .kinds = kinds(jk, &.{.bush}), .every = 5, .offset = .{ 4.2, 12 }, .scale = .{ 1.6, 2.8 }, .spin = true, .slope = 0.2 },
        .{ .zone = .cut, .kinds = kinds(jk, &.{.lamp}), .every = 30, .offset = .{ 3.0, 3.0 }, .side = .right, .loose = 0, .reach = 0.4 },
        .{ .zone = .yard, .kinds = kinds(jk, &.{.blockwall}), .every = 5.0, .scale = .{ 1.3, 1.3 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .left, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(jk, &.{.stonefence}), .every = 4.64, .scale = .{ 1.15, 1.15 }, .offset = .{ 3.5, 3.5 }, .reach = 0.4, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(jk, &.{ .barhut, .shed, .barhut, .corner, .shop2 }), .every = 10, .offset = .{ 8.5, 9.5 }, .loose = 0.1, .slope = 0.8, .turn = jturn },
        .{ .zone = .yard, .kinds = kinds(jk, &.{ .laundry, .firewood, .sunflower, .grill }), .every = 12, .offset = .{ 4.5, 6.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(jk, &.{ .maple, .maple, .cherry }), .every = 22, .offset = .{ 5, 7 }, .side = .either, .scale = .{ 1.0, 1.3 }, .spin = true, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(jk, &.{ .parlour, .barhut }), .every = 45, .offset = .{ 18, 28 }, .loose = 0.2, .slope = 0.8, .turn = jturn },
        .{ .zone = .yard, .kinds = kinds(jk, &.{.lamp}), .every = 30, .offset = .{ 3.0, 3.0 }, .side = .left, .loose = 0, .reach = 0.4 },
    },
    .features = &.{
        feature(jk.signal, 0.095, 3.8, -jwire, 1),
        feature(jk.signal, 0.172, -3.8, jwire, 1),
        feature(jk.signal, 0.252, 3.8, -jwire, 1),
        feature(jk.mirror, 0.150, -3.4, 0, 1),
        feature(jk.mirror, 0.200, 3.4, 0, 1),
        feature(jk.tower, 0.03, -30, jturn, 1.15),
    },
    .stands = &.{
        .{ .kinds = kinds(jk, &.{ .maple, .tree, .cherry, .maple, .bamboo, .tree, .bush }), .margin = 22, .spacing = 8, .scale = .{ 1.1, 1.6 }, .slope = 0.35, .cover = 0.26 },
        .{ .kinds = kinds(jk, &.{ .bush, .bamboo, .bush, .rock, .maple }), .margin = 4.5, .spacing = 5, .scale = .{ 1.3, 2.2 }, .slope = 0.3, .cover = 0.22, .reach = 24, .skip = &.{ .town, .open, .water, .yard } },
    },
});
const fk = forest_kit.K;

pub const forest = Circuit("forest", @import("forest.zig").def, .{
    .note = "River gorge bridge, the logging yard, switchbacks to the ridge and the lakeshore run",
    .ground = .{ 86, 80, 58 },
    .gravel = .{ 128, 122, 108 },
    .edge = .{ 104, 102, 94 },
    .cover = .{ 74, 86, 50 },
    .apron = .{ 128, 112, 86 },
    .scenery_start = .{ -60, -165 },
    .districts = .{ .{ .center = .{ 150, -70 }, .reach = .{ 34, 52 } }, .{ .center = .{ -40, -186 }, .reach = .{ 34, 12 } } },
    .sites = &.{},
    .roadside = kinds(fk, &.{.pine}),
    .landmarks = kinds(fk, &.{.lookout}),
    .frontage = kinds(fk, &.{.ranger}),
    .lake = 0,
    .woods = .{
        .species = .{ .conifer = fk_kit.of(.pine), .conifer_group = fk_kit.of(.pines), .hardwoods = .{ fk_kit.of(.pines), fk_kit.of(.oak) }, .pioneer = fk_kit.of(.young), .sapling = fk_kit.of(.young) },
        .margin = 34,
        .spacing = 13,
    },
    .borrow = &scan_set,
    .stands = &.{
        .{ .kinds = kinds(fk, &.{ .bush, .fern, .tuft, .bush, .rock, .fern, .stump, .tuft, .fallen, .boulder, .fern }), .margin = 2.6, .spacing = 2.4, .scale = .{ 1.0, 1.7 }, .slope = 0.4, .cover = 0.18, .reach = 24 },
        .{ .kinds = kinds(fk, &.{ .young, .birch, .pine, .young, .pines }), .margin = 5, .spacing = 4.2, .scale = .{ 1.3, 2.1 }, .slope = 0.5, .cover = 0.22, .reach = 30 },
        .{ .kinds = kinds(fk, &.{ .pine, .pines, .pine, .pine, .pines, .pine }), .margin = 13, .spacing = 6, .scale = .{ 2.0, 2.8 }, .slope = 0.45, .cover = 0.42, .reach = 70 },
        .{ .kinds = kinds(fk, &.{ .pines, .pine, .pines, .pine, .oak }), .margin = 34, .spacing = 9, .scale = .{ 1.8, 2.5 }, .slope = 0.5, .cover = 0.3 },
    },
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .walltent, .kiosk, .tent, .walltent, .table, .tent }), .every = 8, .offset = .{ 6, 8 }, .side = .right, .slope = 0.7 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .cooler, .bench, .barrel, .bench, .lantern }), .every = 14, .offset = .{ 8, 20 }, .side = .right, .spin = true, .slope = 0.7 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .pines, .pine, .pines }), .every = 10, .offset = .{ 14, 26 }, .side = .right, .scale = .{ 1.6, 2.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .birch, .pine, .young, .pines }), .every = 14, .offset = .{ 8, 20 }, .side = .left, .scale = .{ 1.4, 2.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .grove, .kinds = kinds(fk, &.{ .pines, .pine, .pines, .oak }), .every = 14, .offset = .{ 12, 26 }, .scale = .{ 1.8, 2.6 }, .spin = true, .slope = 0.6 },
        .{ .zone = .grove, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .left, .loose = 0, .slope = 0.6 },
        .{ .zone = .water, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{ .fallen, .cordwood, .fallen, .firewood, .fallen, .barrel, .cordwood }), .every = 5, .offset = .{ 5, 9 }, .side = .left, .scale = .{ 1.3, 1.8 }, .loose = 0.15, .slope = 0.8 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{ .stump, .stump, .roots, .stump, .dead }), .every = 6, .offset = .{ 5, 22 }, .side = .right, .scale = .{ 1.0, 1.5 }, .spin = true, .slope = 0.6 },
        .{ .zone = .shelf, .kinds = kinds(fk, &.{ .pine, .pines, .rock, .pine, .young, .pines }), .every = 13, .offset = .{ 8, 18 }, .scale = .{ 1.3, 2.0 }, .spin = true, .slope = 0.55 },
        .{ .zone = .shelf, .kinds = kinds(fk, &.{ .pines, .pine, .birch, .pines }), .every = 11, .offset = .{ 9, 20 }, .scale = .{ 1.6, 2.3 }, .spin = true, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(fk, &.{ .dead, .pine, .young }), .every = 22, .offset = .{ 4, 12 }, .side = .left, .scale = .{ 1.2, 1.9 }, .spin = true, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(fk, &.{ .pines, .pine, .pines, .dead, .pine }), .every = 12, .offset = .{ 8, 20 }, .side = .right, .scale = .{ 1.4, 2.2 }, .spin = true, .slope = 0.5 },
        .{ .zone = .cut, .kinds = kinds(fk, &.{ .pine, .dead, .pines }), .every = 9, .offset = .{ 12, 24 }, .scale = .{ 1.6, 2.3 }, .spin = true, .slope = 0.4 },
        .{ .zone = .water, .kinds = kinds(fk, &.{ .birch, .pine, .birch }), .every = 24, .offset = .{ 3.4, 6 }, .side = .left, .scale = .{ 1.4, 2.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .water, .kinds = kinds(fk, &.{ .pine, .pines, .birch, .pines, .pine }), .every = 13, .offset = .{ 8, 18 }, .side = .right, .scale = .{ 1.4, 2.1 }, .spin = true, .slope = 0.55 },
    },
    .features = &.{
        feature(fk.washhouse, 0.225, -14, 0, 1.45),
        feature(fk.hiproof, 0.25, -15, 0, 1.4),
        feature(fk.woodshed, 0.205, -12, 0, 1.3),
        feature(fk.rack, 0.24, 9, 0, 1.3),
        feature(fk.ranger, 0.27, 12, 0, 1.2),
        feature(fk.leanto, 0.212, 8, 0, 1.3),
        feature(fk.lookout, 0.58, -16, 0, 1.2),
        feature(fk.dock, 0.87, -9, 0, 1.4),
        feature(fk.dock, 0.885, -10, 0, 1.3),
        feature(fk.aframe, 0.905, 16, 0, 1.1),
        feature(fk.logcabin, 0.80, 15, 0, 1.1),
    },
});
const lk = lab_kit.K;

pub const lab = Circuit("lab", @import("lab.zig").def, .{
    .note = "Campus boulevards, research yards and glass-pavilion bends",
    .sun_dir = .{ 0.33, 0.3, 0.94 },
    .sun_elevation = 0.30,
    .ground = .{ 121, 151, 104 },
    .gravel = .{ 157, 159, 137 },
    .edge = .{ 119, 132, 114 },
    .cover = .{ 102, 140, 92 },
    .apron = .{ 147, 156, 151 },
    .scenery_start = .{ -71, -124 },
    .districts = .{ .{ .center = .{ 3, -105 }, .reach = .{ 61, 22 } }, .{ .center = .{ 172, 42 }, .reach = .{ 29, 37 } } },
    .sites = &.{},
    .roadside = kinds(lk, &.{ .hedge, .tree, .lamp, .planter, .tree2, .banner, .solar }),
    .landmarks = kinds(lk, &.{ .lab_mid, .dish, .dome, .glass, .lab_tall, .lab_low, .gmod, .ctower }),
    .frontage = kinds(lk, &.{ .lab_low, .lab_mid, .glass, .lab_tall }),
    .lots = .{ 5, 4 },
    .setback = 6.0,
    .coast = true,
    .rows = &.{
        .{ .zone = .town, .kinds = scans(lab_kit, &.{ .bush_a, .bush_c, .bush_b, .bush_c, .bush_d }), .every = 7, .offset = .{ 5.2, 7.5 }, .scale = .{ 0.85, 1.35 }, .loose = 0.45, .spin = true, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(lk, &.{.streetlight}), .every = 26, .offset = .{ 3.6, 3.6 }, .loose = 0 },
        .{ .zone = .town, .kinds = kinds(lk, &.{ .tree, .pit, .tree2, .tree }), .every = 31, .offset = .{ 8, 15 }, .scale = .{ 1.15, 1.7 }, .loose = 0.5, .spin = true, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(lk, &.{ .planter, .bench, .flowers, .planter, .cylinder }), .every = 12, .offset = .{ 6.4, 10 }, .spin = true, .slope = 0.7 },
        .{ .zone = .town, .kinds = kinds(lk, &.{ .glass, .lab_low, .gmod, .dome, .glass, .lab_low, .gmod, .reactor }), .every = 44, .offset = .{ 16, 19 }, .loose = 0.15, .slope = 0.7, .turn = std.math.pi },
        .{ .zone = .town, .kinds = kinds(lk, &.{ .tree, .tree2, .tree, .tree2 }), .every = 40, .offset = .{ 28, 60 }, .scale = .{ 1.4, 2.0 }, .spin = true, .slope = 0.3 },
        .{ .zone = .grove, .kinds = kinds(lk, &.{ .tree, .tree2, .tree, .tree2 }), .every = 12, .offset = .{ 15, 50 }, .scale = .{ 1.6, 2.3 }, .spin = true, .slope = 0.3 },
        .{ .zone = .grove, .kinds = kinds(lk, &.{.lamp}), .every = 30, .offset = .{ 3.3, 3.3 }, .side = .right, .loose = 0 },
        .{ .zone = .cut, .kinds = kinds(lk, &.{.wallp}), .every = 2, .offset = .{ 3.2, 3.2 }, .side = .right, .loose = 0, .slope = 0.2 },
        .{ .zone = .cut, .kinds = kinds(lk, &.{ .tree, .tree2, .tree2 }), .every = 11, .offset = .{ 9, 50 }, .side = .right, .scale = .{ 1.4, 1.9 }, .spin = true, .slope = 0.25 },
        .{ .zone = .cut, .kinds = kinds(lk, &.{.streetlight}), .every = 28, .offset = .{ 3.6, 3.6 }, .side = .left, .loose = 0 },
        .{ .zone = .crest, .kinds = kinds(lk, &.{.fence}), .every = 2.05, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.45 },
        .{ .zone = .crest, .kinds = kinds(lk, &.{ .dish, .dish, .mast }), .every = 19, .offset = .{ 10, 17 }, .side = .right, .scale = .{ 1.3, 1.7 }, .loose = 0.2, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(lk, &.{ .solar, .solar, .hvac, .solar, .battery }), .every = 5, .offset = .{ 5, 8.5 }, .side = .right, .loose = 0.15, .slope = 0.5, .turn = std.math.pi },
        .{ .zone = .crest, .kinds = kinds(lk, &.{.floodmast}), .every = 24, .offset = .{ 3.6, 3.6 }, .side = .left, .loose = 0 },
        .{ .zone = .crest, .kinds = kinds(lk, &.{ .tree, .tree2, .tree }), .every = 12, .offset = .{ 18, 60 }, .scale = .{ 1.3, 1.9 }, .spin = true, .slope = 0.25 },
        .{ .zone = .cut, .kinds = kinds(lk, &.{ .tree, .tree2, .tree }), .every = 11, .offset = .{ 14, 50 }, .side = .left, .scale = .{ 1.3, 1.9 }, .spin = true, .slope = 0.25 },
        .{ .zone = .yard, .kinds = kinds(lk, &.{.barrier}), .every = 4.1, .offset = .{ 3.2, 3.2 }, .side = .left, .loose = 0, .slope = 0.5 },
        .{ .zone = .yard, .kinds = kinds(lk, &.{.fence}), .every = 2.05, .offset = .{ 3.3, 3.3 }, .side = .right, .loose = 0, .slope = 0.45 },
        .{ .zone = .yard, .kinds = kinds(lk, &.{ .htank, .crate, .pallet, .genset, .canister, .crate, .battery, .pipe }), .every = 5.5, .offset = .{ 4.8, 9.5 }, .spin = true, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(lk, &.{ .tank, .gmod, .htank, .tank, .reactor, .lab_low }), .every = 24, .offset = .{ 14, 20 }, .loose = 0.15, .slope = 0.4, .turn = std.math.pi },
        .{ .zone = .yard, .kinds = kinds(lk, &.{.floodmast}), .every = 24, .offset = .{ 4.0, 4.0 }, .side = .right, .loose = 0 },
        .{ .zone = .yard, .kinds = kinds(lk, &.{ .tree, .tree2, .tree }), .every = 10, .offset = .{ 22, 60 }, .scale = .{ 1.3, 1.9 }, .spin = true, .slope = 0.25 },
        .{ .zone = .water, .kinds = kinds(lk, &.{.lamp}), .every = 17, .offset = .{ 3.3, 3.3 }, .side = .left, .loose = 0, .slope = 0.5 },
        .{ .zone = .water, .kinds = kinds(lk, &.{.fence}), .every = 2.05, .offset = .{ 3.6, 3.6 }, .side = .left, .loose = 0, .slope = 0.4 },
        .{ .zone = .water, .kinds = kinds(lk, &.{ .tree, .pit, .tree2 }), .every = 19, .offset = .{ 9, 22 }, .side = .right, .scale = .{ 1.3, 2.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .water, .kinds = scans(lab_kit, &.{ .bush_b, .bush_c, .bush_a, .bush_d }), .every = 9, .offset = .{ 5, 8 }, .side = .right, .scale = .{ 0.85, 1.4 }, .loose = 0.45, .spin = true, .slope = 0.5 },
        .{ .zone = .water, .kinds = kinds(lk, &.{ .tree, .tree2, .tree }), .every = 12, .offset = .{ 16, 60 }, .side = .right, .scale = .{ 1.4, 2.1 }, .spin = true, .slope = 0.25 },
    },
    .features = &.{
        feature(lk.ctower, 0.03, -64, 0, 1.1),
        feature(lk.dome, 0.08, 34, 0, 1.2),
        feature(lk.lab_low, 0.11, -44, 0, 1.1),
        feature(lk.otower, 0.16, 26, 0, 1.1),
        feature(lk.lab_mid, 0.21, -44, 0.4, 1),
        feature(lk.lab_tall, 0.28, -46, 0.2, 1),
        feature(lk.glass, 0.31, -30, 0.5, 1.2),
        feature(lk.dish, 0.355, 26, 0.3, 2.3),
        feature(lk.ctower, 0.39, 30, 0, 0.9),
        feature(lk.dish, 0.415, 34, -0.4, 2.0),
        feature(lk.tank, 0.47, -26, 0, 1.6),
        feature(lk.reactor, 0.52, -30, 0, 1.1),
        feature(lk.dome, 0.60, -64, 0, 1.3),
        feature(lk.lab_mid, 0.64, -72, 0.3, 1),
        feature(lk.tank, 0.69, -62, 0, 1.8),
        feature(lk.glass, 0.79, -36, 0, 1.3),
        feature(lk.ctower, 0.84, 34, 0, 1),
        feature(lk.gmod, 0.88, -40, 0.2, 1.3),
        feature(lk.otower, 0.93, 30, 0, 1),
    },
    .borrow = &scan_set,
    .stands = &.{
        .{ .kinds = kinds(lk, &.{ .tree, .pit, .tree2, .tree, .pit }), .margin = 12, .spacing = 8, .scale = .{ 1.3, 2.2 }, .slope = 0.3, .cover = 0.3 },
        .{ .kinds = scans(lab_kit, &.{ .bush_a, .bush_b, .bush_c, .bush_d, .bush_c }), .margin = 6, .spacing = 5, .scale = .{ 0.9, 1.5 }, .slope = 0.35, .cover = 0.32, .reach = 30, .skip = &.{ .town, .yard } },
    },
});

fn kinds(comptime E: type, comptime values: []const E) []const api.Kind {
    const kinds_array = comptime init: {
        var out: [values.len]api.Kind = undefined;
        for (values, &out) |v, *p| p.* = api.Kit(E).of(v);
        break :init out;
    };
    return &kinds_array;
}

fn readFloat(bytes: []const u8, offset: usize) f32 {
    return @bitCast(std.mem.readInt(u32, bytes[offset..][0..4], .little));
}

fn Course(comptime bytes: []const u8) type {
    return struct {
        const count = std.mem.readInt(u32, bytes[4..8], .little);
        const width = readFloat(bytes, 12);
        const zones_at = 16 + count * 8 + 11 * 12;
        const zoned = bytes.len >= zones_at + 4 + count and std.mem.eql(u8, bytes[zones_at..][0..4], "ZONE");
        const samples: [count]api.RouteSample = init: {
            @setEvalBranchQuota(400000);
            var out: [count]api.RouteSample = undefined;
            for (&out, 0..) |*sample, i| {
                const at = 16 + i * 8;
                sample.* = .{ .x = readFloat(bytes, at), .z = readFloat(bytes, at + 4), .left = width, .right = width, .zone = if (zoned) @enumFromInt(bytes[zones_at + 4 + i]) else .open };
            }
            break :init out;
        };
        const grid: [11]api.GridSlot = init: {
            var out: [11]api.GridSlot = undefined;
            for (&out, 0..) |*slot, i| {
                const at = 16 + count * 8 + i * 12;
                slot.* = .{ .x = readFloat(bytes, at), .z = readFloat(bytes, at + 4), .yaw = readFloat(bytes, at + 8) };
            }
            break :init out;
        };
        const route: api.Route = .{ .samples = &samples, .spacing = readFloat(bytes, 8), .grid = grid };
    };
}

fn nearestSample(samples: []const api.RouteSample, point: [2]f32) usize {
    @setEvalBranchQuota(200000);
    var nearest: usize = 0;
    var distance = std.math.inf(f32);
    for (samples, 0..) |sample, i| {
        const dx = sample.x - point[0];
        const dz = sample.z - point[1];
        const d = dx * dx + dz * dz;
        if (d < distance) {
            nearest = i;
            distance = d;
        }
    }
    return nearest;
}

fn Circuit(comptime tag: []const u8, comptime source: api.Def, comptime venue: Venue) type {
    const land = Field(@embedFile("circuits/" ++ tag ++ "_field.bin"));
    const road = Course(@embedFile("circuits/" ++ tag ++ "_course.bin"));
    const water: f32 = if (venue.coast) -1.5 else venue.lake orelse -12;
    const k = readFloat(@embedFile("circuits/" ++ tag ++ "_field.bin"), 8) / 240;
    const scenery_origin = nearestSample(road.samples[0..], .{ venue.scenery_start[0] * k, venue.scenery_start[1] * k });

    const district_center = nearestSample(road.samples[0..], .{ venue.districts[1].center[0] * k, venue.districts[1].center[1] * k });
    const back_straight = if (district_center < road.samples.len / 2) road.samples.len * 2 / 3 else road.samples.len / 3;
    const frontage_centers = [2]usize{ 5, district_center };

    return struct {
        pub const def: api.Def = .{
            .name = source.name,
            .note = venue.note,
            .tint = source.tint,
            .mode = .racing,
            .route = &road.route,
            .half = 240 * k,
            .play = 240 * k - 12,
            .facet = 3,
            .height = land.height,
            .ground = ground,
            .road = land.road,
            .rail = rail,
            .spots = spots,
            .build = build,
            .props = if (venue.borrow.len == 0) source.props else source.props ++ venue.borrow,
            .palette = sunlit(clearAir(if (std.mem.eql(u8, tag, "japan")) suburb.light(source.palette) else if (std.mem.eql(u8, tag, "alpine")) @import("circuits/alpine_light.zig").light(source.palette) else source.palette), venue),
            .sea = if (venue.coast) .{ .offshore = shore, .top = 3.5, .open = true } else if (venue.lake != null) .{ .offshore = shore, .top = 8.5, .tone = 0.85, .calm = 0.55, .lake = true } else null,
            .layers = true,
            .uv_scale = 64,
            .backdrop = source.backdrop,
            .floor_y = water,
            .grip = 0.90,
            .paved = true,
            .scatter = .{ .enabled = false },
        };

        fn rail(x: f32, z: f32) f32 {
            return 1.55 - land.edge(x, z);
        }

        fn woods(x: f32, z: f32) f32 {
            const margin = if (venue.woods) |w| w.margin else return 0;
            const distance = land.edge(x, z);
            const height = land.height(x, z);
            if (distance < margin or height < water + 1.5) return 0;

            const t = api.terrain;
            const slope = 1 - t.normal(x, z).y;
            const stands = t.fbm(x * 0.031 + height * 0.05, z * 0.029 - height * 0.04 + 7);
            return t.smooth(margin, margin + 14, distance) * t.smooth(0.18, 0.5, stands) * (1 - t.smooth(0.3, 0.55, slope));
        }

        fn shore(x: f32, z: f32) f32 {
            return (water - land.height(x, z)) * 4;
        }

        fn ground(x: f32, z: f32) api.Rgb {
            const t = api.terrain;
            const distance = land.edge(x, z);
            if (comptime std.mem.eql(u8, tag, "lab")) {
                const height = land.height(x, z);
                const across = land.height(x + 3, z) - land.height(x - 3, z);
                const ahead = land.height(x, z + 3) - land.height(x, z - 3);
                return @import("lab_circuit.zig").ground(x, z, distance, height, @sqrt(across * across + ahead * ahead) / 6);
            }
            const patch = t.fbm(x * 0.073 + 13, z * 0.077);
            const grain = t.fbm(x * 0.29, z * 0.31 - 17);
            const gravel = api.mix3(venue.edge, venue.gravel, 0.50 + 0.50 * grain);
            if (distance < 1 and comptime !std.mem.eql(u8, tag, "alpine")) return api.shade(gravel, 1);

            const dx = land.height(x + 3, z) - land.height(x - 3, z);
            const dz = land.height(x, z + 3) - land.height(x, z - 3);
            const grade = @sqrt(dx * dx + dz * dz) / 6;
            const contours = t.fbm(x * 0.022 + dx * 0.07, z * 0.028 + dz * 0.07 - 9);
            const cover = t.smooth(0.28, 0.70, contours + (patch - 0.5) * 0.45);
            const surface = api.mix3(venue.ground, venue.cover, cover);
            const cut = t.smooth(0.22, 0.89, grade + (grain - 0.5) * 0.19);
            var bank = api.mix3(surface, venue.edge, cut);
            if (comptime std.mem.eql(u8, tag, "japan")) return suburb.ground(distance, land.height(x, z), grade, patch, grain, contours, gravel);
            if (comptime std.mem.eql(u8, tag, "desert")) {
                const bed = land.height(x, z) + (contours - 0.5) * 3.4 + (patch - 0.5) * 1.3;
                const layer = t.fbm(bed * 0.41 + 3, 7.3);
                const seam = 1 - t.smooth(0.05, 0.3, @abs(@mod(bed, 3.1) - 1.55) - 1.2);
                const pale = api.mix3(.{ 203, 165, 124 }, .{ 176, 128, 92 }, t.smooth(0.34, 0.5, layer));
                const beds = api.mix3(pale, .{ 139, 84, 61 }, t.smooth(0.52, 0.68, layer));
                const sandstone = api.mix3(beds, .{ 96, 62, 49 }, seam * 0.55);
                const scree = api.mix3(bank, .{ 171, 131, 96 }, t.smooth(0.12, 0.3, grade) * 0.6);
                bank = api.mix3(scree, sandstone, t.smooth(0.34, 0.62, grade + (grain - 0.5) * 0.12));
            }

            if (comptime std.mem.eql(u8, tag, "forest")) {
                const h = land.height(x, z);
                const needles = api.mix3(.{ 92, 78, 56 }, .{ 70, 62, 46 }, t.smooth(0.3, 0.7, grain));
                const moss = api.mix3(.{ 74, 86, 50 }, .{ 92, 98, 58 }, t.smooth(0.35, 0.75, patch));
                const floor = api.mix3(needles, moss, t.smooth(0.32, 0.68, contours + (patch - 0.5) * 0.5));
                const clearing = t.smooth(0.55, 0.8, patch + (contours - 0.5) * 0.4) * (1 - t.smooth(0.12, 0.3, grade));
                const meadow = api.mix3(floor, api.mix3(.{ 108, 112, 70 }, .{ 128, 122, 80 }, grain), clearing * 0.55);
                const bed = t.fbm(h * 0.07 + patch * 0.8, 3.3 + grain * 0.4);
                const granite = api.mix3(.{ 70, 70, 64 }, .{ 106, 102, 92 }, t.smooth(0.3, 0.72, bed));
                const joint = 1 - t.smooth(0.05, 0.28, @abs(@mod(h + (contours - 0.5) * 2.2 + (grain - 0.5) * 0.6, 2.6) - 1.3) - 1.0);
                const jointed = api.mix3(granite, .{ 46, 46, 44 }, joint * 0.55);
                const lichen = api.mix3(jointed, .{ 82, 90, 62 }, t.smooth(0.45, 0.8, grain) * 0.6);
                const rocky = api.mix3(meadow, lichen, t.smooth(0.42, 0.78, grade + (grain - 0.5) * 0.2));
                const wet = 1 - t.smooth(water + 0.4, water + 2.6 + patch * 1.5, h);
                const shoreline = api.mix3(rocky, api.mix3(.{ 98, 90, 74 }, .{ 74, 70, 60 }, wet), wet * 0.9);
                var apron_mix: f32 = 0;
                for (venue.districts) |district| {
                    const sx = (x / k - district.center[0]) / district.reach[0];
                    const sz = (z / k - district.center[1]) / district.reach[1];
                    apron_mix = @max(apron_mix, 1 - t.smooth(0.55, 1.05, sx * sx + sz * sz + (patch - 0.5) * 0.4));
                }
                const worked = api.mix3(shoreline, api.mix3(venue.apron, .{ 102, 88, 66 }, t.smooth(0.4, 0.7, grain)), apron_mix * (1 - t.smooth(0.15, 0.35, grade)));
                const shoulder = api.mix3(gravel, worked, t.smooth(1, 3 + patch * 5, distance));
                return api.shade(shoulder, 0.9 + patch * 0.12 + grain * 0.06);
            }

            if (comptime std.mem.eql(u8, tag, "alpine")) {
                // Warm ploughed gravel at the chalets gives way to drifted
                // shoulders and dark, exposed bedding on the high return.
                const h = land.height(x, z);
                const alt = t.smooth(16, 46, h + (patch - 0.5) * 12);
                const lap = (land.height(x + 3, z) + land.height(x - 3, z) + land.height(x, z + 3) + land.height(x, z - 3)) * 0.25 - h;
                const gully = t.smooth(0.1, 0.42, lap + (grain - 0.5) * 0.12);
                const spur = t.smooth(0.08, 0.36, -lap);
                const nx = -dx / 6;
                const nz = -dz / 6;
                const sunward = (nx * -0.48 + 0.68 + nz * 0.55) / @sqrt(nx * nx + 1 + nz * nz);
                const warm = t.smooth(0.62, 0.9, sunward);
                const cold = 1 - t.smooth(0.25, 0.55, sunward);
                const golden = api.mix3(.{ 148, 128, 86 }, .{ 192, 170, 116 }, grain);
                const tuft = t.fbm(x * 0.55 + 7, z * 0.55 - 3);
                const streak = t.fbm(x * 0.21 + z * 0.9, z * 0.21 - x * 0.9);
                const straw = api.mix3(golden, .{ 206, 184, 130 }, t.smooth(0.6, 0.8, streak) * 0.5);
                const khaki = api.mix3(straw, .{ 118, 110, 78 }, 0.4 * t.smooth(0.55, 0.85, patch));
                const dry = api.mix3(khaki, .{ 88, 76, 58 }, t.smooth(0.58, 0.74, tuft + (grain - 0.5) * 0.3) * 0.7);
                const drift = contours + 0.35 * (patch - 0.5) + 0.3 * alt + 0.25 * gully;
                const snowy = t.smooth(0.59, 0.62, drift + 0.2 * gully + 0.25 * cold - 0.1 * warm) * t.smooth(12, 26, distance) * (1 - t.smooth(0.22, 0.4, grade));
                const powder = api.mix3(.{ 232, 235, 239 }, .{ 212, 218, 226 }, grain * 0.7);
                const drifted = t.smooth(0.63, 0.66, patch * 0.5 + gully * 0.9 + cold * 0.45 - warm * 0.25 + (grain - 0.5) * 0.08) * t.smooth(3.5, 5.5, distance) * (1 - t.smooth(0.5, 0.7, grade));
                const field = api.mix3(dry, powder, @max(snowy, drifted));
                const bedh = h + (contours - 0.5) * 2.6 + (patch - 0.5) * 1.1;
                const layer = t.fbm(bedh * 0.45 + 5, 2.7 + grain * 0.3);
                const pale = api.mix3(.{ 170, 162, 150 }, .{ 134, 128, 120 }, t.smooth(0.35, 0.6, layer));
                const beds = api.mix3(pale, .{ 88, 85, 84 }, t.smooth(0.58, 0.7, layer));
                const seam = 1 - t.smooth(0.05, 0.26, @abs(@mod(bedh, 2.3) - 1.15) - 0.9);
                const jointed = api.mix3(beds, .{ 44, 44, 48 }, @max(seam * 0.7, gully * 0.55));
                const lit = api.mix3(jointed, .{ 188, 160, 124 }, warm * 0.32 + spur * 0.12);
                const rock = api.mix3(lit, .{ 66, 72, 84 }, cold * 0.28);
                const outcrop = t.smooth(0.56, 0.74, grade + 0.3 * (patch - 0.5) + 0.2 * (contours - 0.5));
                const away = t.smooth(13, 20, distance);
                const chute = t.smooth(0.58, 0.68, gully * (0.75 + 0.35 * cold) + (patch - 0.5) * 0.35) * away * t.smooth(0.3, 0.55, grade);
                const shelf = t.smooth(0.25, 0.5, spur) * t.smooth(0.2, 0.4, grade) * (1 - t.smooth(0.7, 0.9, grade)) * t.smooth(0.45, 0.6, patch + 0.3 * cold) * away;
                const capped = api.mix3(rock, powder, t.smooth(0.55, 0.62, patch + 0.3 * cold - 0.25 * warm) * 0.35 * outcrop);
                const slope = api.mix3(api.mix3(field, capped, outcrop), powder, @min(chute + shelf, 1) * 0.95);
                const damp = api.mix3(.{ 66, 60, 50 }, .{ 84, 76, 62 }, patch);
                const verge = api.mix3(damp, slope, t.smooth(0.6, 2.6 + 2 * patch, distance));
                return api.shade(verge, 0.93 + 0.08 * patch + 0.04 * grain);
            }

            var apron: f32 = 0;
            for (venue.districts) |district| {
                const sx = (x / k - district.center[0]) / district.reach[0];
                const sz = (z / k - district.center[1]) / district.reach[1];
                const radius2 = sx * sx + sz * sz + (patch - 0.5) * 0.38;
                apron = @max(apron, 1 - t.smooth(0.52, 1.06, radius2));
            }
            var block_paving: f32 = 0;
            for (venue.blocks) |block| {
                const sx = (x / k - block.center[0]) / block.reach[0];
                const sz = (z / k - block.center[1]) / block.reach[1];
                block_paving = @max(block_paving, 1 - t.smooth(0.67, 1.10, sx * sx + sz * sz));
            }
            // Limestone shelves follow the north headland's contours. Broad,
            // cultivated strips break up the inland olive slopes on the return.
            const district_ground = if (comptime std.mem.eql(u8, tag, "islands")) blk: {
                const h = land.height(x, z);
                const bed = @mod(h + (patch - 0.5) * 1.6 + (contours - 0.5) * 0.9, 2.7);
                const strata = 1 - t.smooth(0.1, 0.45, @abs(bed - 1.35) - 0.9);
                const pale = api.mix3(.{ 176, 170, 152 }, .{ 141, 134, 117 }, t.smooth(0.35, 0.7, grain));
                const limestone = api.mix3(pale, .{ 122, 116, 102 }, strata * 0.65 + (1 - t.smooth(0.2, 0.6, patch)) * 0.18);
                const rock = t.smooth(0.6, 1.15, grade + (grain - 0.5) * 0.2);
                const scrub = api.mix3(bank, .{ 92, 104, 66 }, (0.4 + 0.5 * t.smooth(0.45, 0.8, contours + (grain - 0.5) * 0.3)) * (0.55 + 0.45 * t.smooth(0.06, 0.25, grade)) * t.smooth(3, 6, h) * (1 - rock * 0.6));
                const tilled = t.smooth(6, 14, distance) * (1 - t.smooth(0.16, 0.34, grade)) * t.smooth(6, 9, h);
                const furrow = 1 - t.smooth(0.25, 0.9, @abs(@mod(h + contours * 0.7, 3.2) - 1.6) - 0.55);
                const plots = api.mix3(scrub, .{ 141, 118, 84 }, tilled * furrow * 0.6);
                break :blk api.mix3(plots, limestone, rock);
            } else bank;
            const yard = api.mix3(district_ground, venue.apron, apron * (1 - t.smooth(0.13, 0.36, grade)));
            const shore_mask = if (venue.coast) 1 - t.smooth(0.5, 5 + patch * 3, land.height(x, z) - water) else 0;
            const shore_tone = api.mix3(gravel, venue.edge, 0.36 * (1 - shore_mask));
            const terrain_color = api.mix3(yard, shore_tone, shore_mask);
            const verge = api.mix3(gravel, terrain_color, t.smooth(1, 3 + patch * 8, distance));
            if (comptime std.mem.eql(u8, tag, "construction")) {
                const h = land.height(x, z);
                const dust = api.mix3(.{ 168, 146, 112 }, .{ 141, 124, 98 }, t.smooth(0.3, 0.75, patch));
                const ruts = t.smooth(0.55, 0.8, t.fbm(x * 0.11 + contours * 2.2, z * 0.019 + 5)) * (1 - t.smooth(0.1, 0.3, grade));
                const worn = api.mix3(dust, .{ 112, 104, 92 }, ruts * 0.55);
                const slab = (1 - t.smooth(0.06, 0.16, grade)) * t.smooth(0.52, 0.62, contours) * (1 - t.smooth(20, 34, distance)) * t.smooth(5, 8, distance);
                const paved = api.mix3(worn, .{ 146, 144, 134 }, slab * 0.85);
                const strata = 0.5 + 0.5 * @sin(h * 1.9 + (grain - 0.5) * 2.4);
                const clay = api.mix3(.{ 164, 122, 88 }, .{ 122, 90, 66 }, strata * 0.75);
                const tufts = t.smooth(0.46, 0.64, t.fbm(x * 0.07 + 3, z * 0.07 - 7) + (grain - 0.5) * 0.3);
                const ledges = t.smooth(0.55, 0.75, t.fbm(x * 0.03 + h * 0.35, z * 0.03 - h * 0.2));
                const sage = api.mix3(.{ 132, 124, 92 }, .{ 104, 106, 78 }, t.smooth(0.35, 0.7, contours));
                const scrub = api.mix3(api.mix3(sage, .{ 74, 80, 56 }, tufts * 0.75), .{ 158, 146, 124 }, ledges * 0.55);
                const hills = t.smooth(14, 26, h) * t.smooth(24, 50, distance);
                const upland = api.mix3(paved, scrub, t.smooth(24, 70, distance) * 0.45 * cover);
                const banded = api.mix3(api.mix3(clay, .{ 84, 78, 56 }, tufts * 0.7), .{ 176, 160, 136 }, ledges * 0.45);
                const face = api.mix3(upland, banded, t.smooth(0.2, 0.5, grade + (grain - 0.5) * 0.15));
                const brush = api.mix3(scrub, banded, t.smooth(0.6, 0.9, grade + (patch - 0.5) * 0.5) * 0.5);
                const cutface = api.mix3(face, brush, hills);
                const pit = 1 - t.smooth(-3.5, 0.5, h);
                const bed = api.mix3(.{ 104, 88, 70 }, .{ 82, 72, 62 }, t.smooth(0.4, 0.7, grain));
                const dug = api.mix3(cutface, bed, pit * (1 - t.smooth(0.25, 0.5, grade)));
                const shoulder = api.mix3(gravel, dug, t.smooth(1, 3.5 + patch * 4, distance));
                return api.shade(shoulder, 0.88 + patch * 0.14 + grain * 0.08);
            }
            const paving = block_paving * (1 - t.smooth(7, 15, distance)) * (1 - t.smooth(0.15, 0.32, grade));
            const sidewalk = api.mix3(venue.apron, .{ 118, 117, 113 }, t.smooth(5, 9, distance) * 0.65);
            const surface_color = api.mix3(verge, sidewalk, paving);
            const finish = if (std.mem.eql(u8, tag, "japan")) suburb.verge(x / k, z / k, distance, patch, surface_color) else surface_color;
            return api.shade(finish, 0.92 + patch * 0.10 + grain * 0.06);
        }

        fn compose(b: *api.Builder) void {
            for (venue.sites) |mark| {
                for (b.placed.items) |*p| {
                    if (p.kind != mark.kind) continue;
                    if (@abs(p.pos.x - mark.from[0] * k) > 1 or @abs(p.pos.z - mark.from[1] * k) > 1) continue;
                    const info = api.props.info(p.kind);
                    if (info.collide != .none or std.mem.indexOf(u8, info.file, "mesa") != null) break;
                    const x = mark.to[0] * k;
                    const z = mark.to[1] * k;
                    const radius = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * p.scale * 0.54;
                    if (land.edge(x, z) < radius + 2 or land.height(x, z) < water + 1) break;
                    p.pos = api.vec(x, woodland.rootY(x, z, def.half, p.scale), z);
                    p.yaw = mark.yaw orelse p.yaw;
                    break;
                }
            }
        }

        fn place(b: *api.Builder, i: usize, offset: f32, kind: api.Kind, scale: f32) void {
            const route = road.route;
            const index = (i + scenery_origin) % route.samples.len;
            const sample = route.samples[index];
            const before = route.samples[(index + route.samples.len - 1) % route.samples.len];
            const after = route.samples[(index + 1) % route.samples.len];
            const along = api.vec(after.x - before.x, 0, after.z - before.z).normalize();
            const p = api.vec(sample.x + along.z * offset, 0, sample.z - along.x * offset);
            const info = api.props.info(kind);
            const radius = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * scale * info.scale * 0.54;

            if (land.edge(p.x, p.z) < radius + 2 or land.height(p.x, p.z) < water + 1 or api.terrain.normal(p.x, p.z).y < 0.82) return;

            const yaw = std.math.atan2(along.x, along.z) + (if (offset < 0) -api.half_pi else api.half_pi);
            b.put(kind, p.x, p.z, yaw, scale);
        }

        fn frontage(b: *api.Builder, center: usize, side: f32, first: usize, lots: u8) void {
            const samples = road.route.samples;
            const spacing = road.route.spacing;
            const n: f32 = @floatFromInt(samples.len);
            const connected = venue.blocks.len != 0;
            var along_m: f32 = if (connected) -@as(f32, @floatFromInt(lots)) * 4 else -34;
            const lot_gap: f32 = if (connected) 1.4 else 2.4;
            for (0..lots) |lot| {
                const kind = venue.frontage[(first + lot + lot / 2) % venue.frontage.len];
                const info = api.props.info(kind);
                const wide = (info.max[0] - info.min[0]) * info.scale;
                const deep = @max(@abs(info.min[2]), @abs(info.max[2])) * info.scale;
                const pos = @as(f32, @floatFromInt(center)) + (along_m + wide / 2) / spacing;
                const index: usize = @intFromFloat(@mod(@round(pos), n));
                along_m += wide + (if (lot == 2) @as(f32, 7) else lot_gap);

                const sample = samples[index];
                const before = samples[(index + samples.len - 1) % samples.len];
                const after = samples[(index + 1) % samples.len];
                const along = api.vec(after.x - before.x, 0, after.z - before.z).normalize();
                const across = api.vec(along.z, 0, -along.x).scale(side);
                const setback: f32 = venue.setback + deep + (if (!connected and (lot + first) % 3 == 0) @as(f32, 2) else 0);
                const p = api.vec(sample.x, 0, sample.z).add(across.scale(road.width + setback));
                const y = land.height(p.x, p.z);
                if (y < water + 1 or api.terrain.normal(p.x, p.z).y < 0.85) continue;

                const half = wide / 2;
                var clear = true;
                for ([_]f32{ -half, half }) |dx| {
                    for ([_]f32{ -deep, deep }) |dz| {
                        const corner = p.add(along.scale(dx)).add(across.scale(dz));
                        if (land.edge(corner.x, corner.z) < 2.2 or @abs(y - land.height(corner.x, corner.z)) > 2) clear = false;
                    }
                }
                if (!clear) continue;

                const yaw = std.math.atan2(along.x, along.z) - side * api.half_pi;
                b.putAt(kind, api.vec(p.x, y, p.z), yaw, 1);
            }
        }

        fn crowded(b: *api.Builder, x: f32, z: f32, radius: f32) bool {
            for (b.placed.items) |p| {
                const info = api.props.info(p.kind);
                if (info.group != .building) continue;

                const r = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * p.scale * 0.55 + radius;
                const dx = p.pos.x - x;
                const dz = p.pos.z - z;
                if (dx * dx + dz * dz < r * r) return true;
            }

            return false;
        }

        fn footing(x: f32, z: f32, radius: f32, scale: f32, sunk: f32) ?f32 {
            const r = @max(radius * 0.7, 0.3);
            var low = land.height(x, z);
            var high = low;
            for ([_][2]f32{ .{ r, 0 }, .{ -r, 0 }, .{ 0, r }, .{ 0, -r } }) |d| {
                const h = land.height(x + d[0], z + d[1]);
                low = @min(low, h);
                high = @max(high, h);
            }
            if (high - low > @max(@max(0.7, radius * 0.45), sunk)) return null;

            return @min(woodland.rootY(x, z, def.half, scale), low - 0.12 * scale);
        }

        fn set(b: *api.Builder, index: usize, offset: f32, kind: api.Kind, scale: f32, slope: f32, turn: ?f32, reach: f32) void {
            setAvoiding(b, index, offset, kind, scale, slope, turn, reach, false);
        }

        fn setAvoiding(b: *api.Builder, index: usize, offset: f32, kind: api.Kind, scale: f32, slope: f32, turn: ?f32, reach: f32, avoid: bool) void {
            const samples = road.route.samples;
            const sample = samples[index];
            const before = samples[(index + samples.len - 1) % samples.len];
            const after = samples[(index + 1) % samples.len];
            const along = api.vec(after.x - before.x, 0, after.z - before.z).normalize();
            const p = api.vec(sample.x + along.z * offset, 0, sample.z - along.x * offset);
            const info = api.props.info(kind);
            const radius = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * scale * info.scale * 0.5;

            if (@abs(p.x) > def.half - 4 or @abs(p.z) > def.half - 4) return;
            if (land.edge(p.x, p.z) < (if (reach > 0) reach else @min(radius, 7)) + 1.9 or land.height(p.x, p.z) < water + 1 or api.terrain.normal(p.x, p.z).y < slope) return;
            if (avoid and crowded(b, p.x, p.z, @min(radius, 4))) return;

            const facing = std.math.atan2(along.x, along.z) + (if (offset < 0) -api.half_pi else api.half_pi);
            const y = footing(p.x, p.z, if (info.group == .tree) @min(radius, 1.2) else radius, scale * info.scale, -info.min[1] * scale * info.scale) orelse return;
            b.putAt(kind, api.vec(p.x, y, p.z), turn orelse facing, scale);
        }

        fn dress(b: *api.Builder) void {
            const samples = road.route.samples;

            lay(b, venue.rows);
            lay(b, venue.extra);
            for (venue.stands, 0..) |stand, n| plant(b, stand, n);

            if (venue.woods) |w| woodland.populate(b, def.half, w.spacing, w.species, woods);

            for (venue.features) |f| {
                const index: usize = @intFromFloat(@mod(f.at, 1) * @as(f32, @floatFromInt(samples.len)));
                const side: f32 = if (f.offset < 0) -1 else 1;
                const before = samples[(index + samples.len - 1) % samples.len];
                const after = samples[(index + 1) % samples.len];
                const facing = std.math.atan2(after.x - before.x, after.z - before.z) + side * api.half_pi;
                set(b, index, f.offset + side * road.width, f.kind, f.scale, 0.2, facing + f.turn, 0);
            }
        }

        fn plant(b: *api.Builder, stand: Stand, seed: u64) void {
            const t = api.terrain;
            var rng: api.Rng = .{ .state = 0x7374_616e_6400 + seed };
            const half = def.half - 6;
            var x = -half;
            while (x + stand.spacing <= half) : (x += stand.spacing) {
                var z = -half;
                while (z + stand.spacing <= half) : (z += stand.spacing) {
                    const px = x + stand.spacing * rng.range(0.05, 0.95);
                    const pz = z + stand.spacing * rng.range(0.05, 0.95);
                    const pick = rng.next();
                    const size = rng.range(stand.scale[0], stand.scale[1]);
                    const yaw = rng.range(0, std.math.tau);
                    const distance = land.edge(px, pz);
                    if (distance < stand.margin or distance > stand.reach) continue;

                    const height = land.height(px, pz);
                    if (height < water + 1.2 or height < stand.low) continue;
                    if (t.normal(px, pz).y < stand.slope) continue;

                    const clumps = t.fbm(px * 0.035 + @as(f32, @floatFromInt(seed)) * 3.1, pz * 0.033 - height * 0.03);
                    const near = 1 - t.smooth(stand.margin, stand.margin + 22, distance);
                    const cover = t.smooth(0.22, 0.6, clumps) * (0.75 + 0.25 * near);
                    if (cover < stand.cover or pick > cover + 0.2) continue;

                    const species = t.fbm(px * 0.021 + @as(f32, @floatFromInt(seed)) * 1.7 + 11, pz * 0.019 - 7);
                    const slot: usize = @intFromFloat(@max(0, species * 2.4 + rng.next() * 0.6) * @as(f32, @floatFromInt(stand.kinds.len)));
                    const kind = stand.kinds[slot % stand.kinds.len];
                    const info = api.props.info(kind);
                    const radius = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * size * info.scale * 0.5;
                    if (distance < stand.margin + @min(radius, 6) * 0.6) continue;
                    if (crowded(b, px, pz, @min(radius, 4) + 1)) continue;
                    if (stand.skip.len != 0) {
                        const zone = road.samples[nearestSample(road.samples[0..], .{ px, pz })].zone;
                        if (std.mem.indexOfScalar(api.Zone, stand.skip, zone) != null) continue;
                    }

                    const y = footing(px, pz, if (info.group == .tree) @min(radius, 1.2) else radius, size * info.scale, -info.min[1] * size * info.scale) orelse continue;
                    b.scenery.append(b.gpa, .{
                        .kind = kind,
                        .pos = api.vec(px, y, pz),
                        .yaw = yaw,
                        .scale = size * info.scale,
                    }) catch return;
                }
            }
        }

        fn lay(b: *api.Builder, rows: []const Row) void {
            const samples = road.route.samples;
            const spacing = road.route.spacing;

            for (rows, 0..) |r, n| {
                var due: f32 = b.rng.range(0, r.every);
                var next: usize = n;

                for (samples, 0..) |sample, i| {
                    if (sample.zone != r.zone) continue;

                    due -= spacing;
                    if (due > 0) continue;

                    due += r.every * b.rng.range(1 - r.loose, 1 + r.loose);
                    const ahead = samples[(i + 1) % samples.len];
                    const behind = samples[(i + samples.len - 1) % samples.len];
                    const heading = std.math.atan2(ahead.x - behind.x, ahead.z - behind.z);
                    const flip: f32 = if ((next + n) % 2 == 0) -1 else 1;
                    const sides: [2]f32 = switch (r.side) {
                        .left => .{ -1, 0 },
                        .right => .{ 1, 0 },
                        .both => .{ -1, 1 },
                        .either => .{ flip, 0 },
                    };

                    for (sides) |side| {
                        if (side == 0) continue;

                        const kind = r.kinds[next % r.kinds.len];
                        next += 1;
                        setAvoiding(b, i, side * (road.width + b.rng.range(r.offset[0], r.offset[1])), kind, b.rng.range(r.scale[0], r.scale[1]), r.slope, if (r.spin) b.rng.range(0, std.math.tau) else if (r.turn != 0) heading + side * api.half_pi + r.turn else null, r.reach, r.avoid);

                        for (1..r.clump) |c| {
                            const near = (i + c) % samples.len;
                            const small = r.kinds[(next + c) % r.kinds.len];

                            setAvoiding(b, near, side * (road.width + b.rng.range(r.offset[0], r.offset[1] + 1.5)), small, b.rng.range(r.scale[0], r.scale[1]) * b.rng.range(0.45, 0.8), r.slope, b.rng.range(0, std.math.tau), r.reach, r.avoid);
                        }
                    }
                }
            }
        }

        fn build(b: *api.Builder) void {
            if (venue.rows.len != 0) return dress(b);

            const count = road.samples.len;
            const prop_spacing = if (venue.blocks.len == 0) 6 else 12;
            for (0..count / prop_spacing) |n| {
                const side: f32 = if (n % 5 < 2) -1 else 1;
                const spacing = b.rng.range(4.5, 12);
                const prop = b.rng.pick(api.Kind, venue.roadside);
                place(b, n * prop_spacing, side * (road.width + spacing), prop, b.rng.range(0.85, 1.3));

                if (n % 3 == 0) {
                    const back = b.rng.pick(api.Kind, venue.roadside);
                    place(b, n * prop_spacing + 3, -side * (road.width + b.rng.range(12, 31)), back, b.rng.range(1.15, 1.55));
                }
            }

            for (venue.landmarks, 0..) |prop, n| {
                const i = (12 + n * (count / venue.landmarks.len)) % count;
                const side: f32 = if (n % 3 == 1) -1 else 1;
                const offset = road.width + b.rng.range(17, 31);
                place(b, i, side * offset, prop, 1);
                if (venue.blocks.len == 0) place(b, (i + 10) % count, side * (offset + 5), venue.landmarks[(n + 1) % venue.landmarks.len], 0.93);
            }

            if (venue.blocks.len == 0) {
                for (frontage_centers, 0..) |center, district| {
                    frontage(b, center, -1, district * 3, venue.lots[0]);
                    frontage(b, (center + 4) % count, 1, district * 3 + 2, venue.lots[1]);
                }
                frontage(b, back_straight, -1, 1, 3);
                frontage(b, (back_straight + 9) % count, 1, 4, 2);
            } else {
                for (venue.blocks) |block| {
                    const center = nearestSample(road.samples[0..], .{ block.center[0] * k, block.center[1] * k });
                    frontage(b, center, -1, block.first, block.lots[0]);
                    frontage(b, (center + 2) % count, 1, block.first + 2, block.lots[1]);
                }
            }
            compose(b);
            lay(b, venue.extra);
            for (venue.stands, 0..) |stand, n| plant(b, stand, n);
        }

        fn spots(gpa: std.mem.Allocator) void {
            const starts = gpa.alloc(api.Vec3, road.route.grid.len) catch return;
            const yaws = gpa.alloc(f32, road.route.grid.len) catch {
                gpa.free(starts);
                return;
            };

            for (road.route.grid, starts, yaws) |slot, *start, *yaw| {
                start.* = api.vec(slot.x, land.height(slot.x, slot.z), slot.z);
                yaw.* = slot.yaw;
            }

            api.world.spawns = starts;
            api.world.spawn_yaws = yaws;
            api.world.weapon_spots = &.{};
            api.world.drone_anchors = &.{};
            api.world.vehicle_spots = &.{};
        }
    };
}
