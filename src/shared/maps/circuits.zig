const std = @import("std");
const api = @import("api.zig");
const woodland = @import("woodland.zig");
const suburb = @import("circuits/suburb.zig");
const Field = @import("scanfield.zig").Field;
const desert_kit = @import("desert_kit.zig");
const islands_kit = @import("islands_kit.zig");
const alpine_kit = @import("alpine_kit.zig");
const coast_kit = @import("coast_kit.zig");
const construction_kit = @import("construction_kit.zig");
const japan_kit = @import("japan_kit.zig");
const racing_kit = @import("racing_kit.zig");
const lab_kit = @import("lab_kit.zig");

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
    lots: [2]u8 = .{ 6, 6 },
    setback: f32 = 4.3,
    coast: bool = false,
};

pub const desert = Circuit("desert", @import("desert.zig").def, .{
    .note = "Frontier main street, a mine bend and exposed canyon straights",
    .ground = .{ 163, 127, 78 },
    .gravel = .{ 188, 147, 97 },
    .edge = .{ 128, 86, 54 },
    .cover = .{ 123, 116, 73 },
    .apron = .{ 176, 132, 89 },
    .scenery_start = .{ -87, -126 },
    .districts = .{ .{ .center = .{ -20, -105 }, .reach = .{ 65, 20 } }, .{ .center = .{ -123, 23 }, .reach = .{ 26, 43 } } },
    .sites = &.{
        site(desert_kit.K.house_10, .{ -200, 51 }, .{ -110, 34 }, 2.22),
        site(desert_kit.K.house_0, .{ -136, -78 }, .{ -123, -85 }, 1.34),
        site(desert_kit.K.house_10, .{ -131, 35 }, .{ -120, 26 }, 2.22),
        site(desert_kit.K.house_10, .{ -148, 10 }, .{ -125, 9 }, 2.22),
    },
    .roadside = kinds(desert_kit.K, &.{ .saguaro, .sage, .cactus, .rock_1, .fence, .lantern, .tumbleweed }),
    .landmarks = kinds(desert_kit.K, &.{ .house_0, .house_3, .watertower, .house_6, .headframe, .orebin, .mesa_1, .house_10 }),
    .frontage = kinds(desert_kit.K, &.{ .house_3, .house_0, .house_6, .house_10 }),
});
pub const islands = Circuit("islands", @import("islands.zig").def, .{
    .note = "Island quay, olive terraces and windmill corners",
    .ground = .{ 167, 150, 110 },
    .gravel = .{ 193, 182, 150 },
    .edge = .{ 153, 142, 119 },
    .cover = .{ 110, 125, 90 },
    .apron = .{ 188, 172, 148 },
    .scenery_start = .{ -57, -134 },
    .districts = .{ .{ .center = .{ 10, -111 }, .reach = .{ 52, 16 } }, .{ .center = .{ 139, 57 }, .reach = .{ 16, 31 } } },
    .sites = &.{
        // Present the quay mill broadside to the opening straight; the three
        // inland sails follow the wind across the olive terraces.
        site(islands_kit.K.windmill, .{ 20, -109 }, .{ 48, -165 }, -0.91),
        site(islands_kit.K.cube3, .{ 134, 42 }, .{ 139, 43 }, 1.88),
        site(islands_kit.K.windmill, .{ -136, 18 }, .{ -156, 98 }, 0.72),
        site(islands_kit.K.windmill, .{ -139, 7 }, .{ -114, 103 }, 0.72),
        site(islands_kit.K.windmill, .{ -141, -17 }, .{ -99, 147 }, 0.72),
    },
    .roadside = kinds(islands_kit.K, &.{ .olive, .cypress, .parapet, .lamp, .bougain, .pine, .gwall }),
    .landmarks = kinds(islands_kit.K, &.{ .windmill, .cube2b, .cube1c, .dome1, .taverna, .cube3, .windmill, .boathouse }),
    .frontage = kinds(islands_kit.K, &.{ .cube2b, .taverna, .cube1c, .cube3, .dome1 }),
    .lots = .{ 5, 3 },
    .setback = 5.2,
    .coast = true,
});
pub const alpine = Circuit("alpine", @import("alpine.zig").def, .{
    .note = "Ski village, mountain sweepers and a downhill switchback",
    .ground = .{ 178, 199, 211 },
    .gravel = .{ 179, 185, 183 },
    .edge = .{ 96, 106, 113 },
    .cover = .{ 237, 237, 226 },
    .apron = .{ 154, 145, 127 },
    .scenery_start = .{ -77, -144 },
    .districts = .{ .{ .center = .{ -4, -119 }, .reach = .{ 53, 15 } }, .{ .center = .{ 124, 41 }, .reach = .{ 35, 35 } } },
    .sites = &.{
        site(alpine_kit.K.starthut, .{ 79, -99 }, .{ 100, -91 }, null),
        site(alpine_kit.K.pylon, .{ 29, 119 }, .{ 43, 103 }, null),
        site(alpine_kit.K.base, .{ 145, 23 }, .{ 94, 37 }, 1.57),
        site(alpine_kit.K.pylon, .{ 144, 28 }, .{ 112, 61 }, 1.57),
        site(alpine_kit.K.barn, .{ 146, 34 }, .{ 102, 50 }, 1.57),
        site(alpine_kit.K.chalet, .{ -134, 32 }, .{ -117, 33 }, 1.77),
    },
    .roadside = kinds(alpine_kit.K, &.{ .spruce, .pines, .larch, .outcrop, .bank, .fence, .trailsign }),
    .landmarks = kinds(alpine_kit.K, &.{ .chalet, .refuge, .starthut, .barn, .base, .pylon, .cabin, .aframe }),
    .frontage = kinds(alpine_kit.K, &.{ .chalet, .aframe, .refuge, .starthut, .cabin }),
    .lots = .{ 4, 5 },
    .setback = 6.0,
});
pub const coast = Circuit("coast", @import("coast.zig").def, .{
    .note = "Seafront promenade, beach bends and a boardwalk straight",
    .ground = .{ 145, 153, 107 },
    .gravel = .{ 182, 165, 131 },
    .edge = .{ 162, 142, 112 },
    .cover = .{ 114, 139, 91 },
    .apron = .{ 180, 161, 140 },
    .scenery_start = .{ -65, -136 },
    .districts = .{ .{ .center = .{ 4, -110 }, .reach = .{ 51, 19 } }, .{ .center = .{ -126, 19 }, .reach = .{ 23, 37 } } },
    .sites = &.{
        site(coast_kit.K.bandstand, .{ 14, -113 }, .{ -14, -91 }, null),
        site(coast_kit.K.hotel, .{ 183, 63 }, .{ 195, 85 }, null),
        site(coast_kit.K.boatshed, .{ 181, 78 }, .{ 195, 105 }, 1.1),
        site(coast_kit.K.clock, .{ -134, -2 }, .{ -113, 8 }, 1.65),
        site(coast_kit.K.bandstand, .{ -138, -14 }, .{ -108, -8 }, 1.65),
    },
    .roadside = kinds(coast_kit.K, &.{ .pine, .lamp, .dunefence, .tamarisk, .bench, .bunting, .shrub }),
    .landmarks = kinds(coast_kit.K, &.{ .bandstand, .terrace_a, .terrace_c, .villa, .hotel, .boatshed, .arcade, .clock }),
    .frontage = kinds(coast_kit.K, &.{ .villa, .terrace_a, .arcade, .terrace_c, .bandstand }),
    .lots = .{ 6, 3 },
    .setback = 4.9,
    .coast = true,
});
pub const construction = Circuit("construction", @import("construction.zig").def, .{
    .note = "Crane yards, a container lane and a sweeping works road",
    .ground = .{ 160, 133, 99 },
    .gravel = .{ 173, 156, 127 },
    .edge = .{ 106, 103, 97 },
    .cover = .{ 117, 107, 91 },
    .apron = .{ 151, 151, 140 },
    .scenery_start = .{ -86, -111 },
    .districts = .{ .{ .center = .{ -15, -80 }, .reach = .{ 63, 29 } }, .{ .center = .{ -140, 25 }, .reach = .{ 28, 44 } } },
    .sites = &.{
        site(construction_kit.K.box_blue, .{ 66, -73 }, .{ 72, -68 }, null),
        site(construction_kit.K.tower2, .{ -43, -89 }, .{ -49, -71 }, 0.0),
        site(construction_kit.K.tower2, .{ -7, -87 }, .{ -20, -67 }, 0.0),
        site(construction_kit.K.cabins, .{ 5, -87 }, .{ 11, -62 }, 0.0),
        site(construction_kit.K.tower2, .{ -146, 35 }, .{ -122, 43 }, 1.57),
    },
    .roadside = kinds(construction_kit.K, &.{ .hoarding, .cone, .lights, .pipes, .sandbags, .pedbar, .precast }),
    .landmarks = kinds(construction_kit.K, &.{ .tower2, .cabins, .box_blue, .crane, .framebay, .core, .box_red, .sitecabin }),
    .frontage = kinds(construction_kit.K, &.{ .cabins, .framebay, .sitecabin, .core }),
    .lots = .{ 4, 4 },
    .setback = 7.0,
});
pub const japan = Circuit("japan", @import("japan.zig").def, .{
    .note = "Blossom avenues, shopfront straights and suburban hairpins",
    .ground = .{ 115, 135, 100 },
    .gravel = .{ 165, 155, 135 },
    .edge = .{ 102, 118, 94 },
    .cover = .{ 80, 108, 73 },
    .apron = .{ 164, 156, 145 },
    .scenery_start = .{ -71, -123 },
    .districts = .{ .{ .center = .{ -47, -123 }, .reach = .{ 50, 25 } }, .{ .center = .{ 150, 45 }, .reach = .{ 25, 41 } } },
    .sites = &.{
        site(japan_kit.K.konbini, .{ 75, -90 }, .{ 60, -76 }, null),
        site(japan_kit.K.apartment, .{ 147, 33 }, .{ 142, 15 }, 1.74),
        site(japan_kit.K.tower, .{ 154, 54 }, .{ 168, 36 }, 1.74),
        site(japan_kit.K.apartment, .{ 157, 72 }, .{ 161, 69 }, 1.74),
        site(japan_kit.K.parlour, .{ -147, -11 }, .{ -128, -9 }, 1.77),
    },
    .roadside = kinds(japan_kit.K, &.{ .cherry, .lantern, .bamboo, .planter, .maple, .vending, .lamp }),
    .landmarks = kinds(japan_kit.K, &.{ .parlour, .shop2, .konbini, .tower, .apartment, .shop3, .barhut, .corner }),
    .frontage = kinds(japan_kit.K, &.{ .wide, .shop3, .parlour, .corner, .konbini, .apartment }),
    .blocks = &.{
        .{ .center = .{ -38, -124 }, .reach = .{ 60, 23 }, .lots = .{ 7, 7 }, .first = 0 },
        .{ .center = .{ 105, -101 }, .reach = .{ 38, 31 }, .lots = .{ 5, 2 }, .first = 4 },
        .{ .center = .{ 140, -31 }, .reach = .{ 32, 41 }, .lots = .{ 6, 3 }, .first = 3 },
        .{ .center = .{ 127, 38 }, .reach = .{ 28, 48 }, .lots = .{ 6, 6 }, .first = 2 },
        .{ .center = .{ 5, 114 }, .reach = .{ 52, 28 }, .lots = .{ 5, 7 }, .first = 5 },
        .{ .center = .{ -93, 104 }, .reach = .{ 43, 23 }, .lots = .{ 5, 2 }, .first = 3 },
        .{ .center = .{ -166, 3 }, .reach = .{ 22, 44 }, .lots = .{ 7, 4 }, .first = 1 },
        .{ .center = .{ -131, -121 }, .reach = .{ 40, 22 }, .lots = .{ 4, 4 }, .first = 4 },
    },
});
pub const racing = Circuit("racing", @import("racing.zig").def, .{
    .note = "High-speed desert sweepers past the motel, diners and pits",
    .ground = .{ 168, 137, 87 },
    .gravel = .{ 184, 155, 108 },
    .edge = .{ 149, 110, 73 },
    .cover = .{ 136, 127, 80 },
    .apron = .{ 145, 134, 117 },
    .scenery_start = .{ -100, -138 },
    .districts = .{ .{ .center = .{ -11, -111 }, .reach = .{ 68, 25 } }, .{ .center = .{ -148, 50 }, .reach = .{ 25, 42 } } },
    .sites = &.{
        // Seat the motel on the shelf above the starting straight.
        site(racing_kit.K.motel, .{ -75, -172 }, .{ -96, -184 }, null),
        site(racing_kit.K.diner, .{ -33, -116 }, .{ -30, -98 }, 0.0),
        site(racing_kit.K.diner, .{ 3, -114 }, .{ 26, -113 }, 0.0),
        site(racing_kit.K.stand, .{ -152, 67 }, .{ -134, 64 }, 1.58),
        site(racing_kit.K.repair, .{ -155, 52 }, .{ -136, 36 }, 1.58),
    },
    .roadside = kinds(racing_kit.K, &.{ .joshua, .creosote, .light, .dsign, .saguaro, .weed, .rail }),
    .landmarks = kinds(racing_kit.K, &.{ .motel, .canopy, .diner, .tower, .shops, .mesa, .repair, .stand }),
    .frontage = kinds(racing_kit.K, &.{ .shops, .diner, .repair, .canopy, .stand }),
    .lots = .{ 5, 4 },
    .setback = 7.0,
});
pub const lab = Circuit("lab", @import("lab.zig").def, .{
    .note = "Campus boulevards, research yards and glass-pavilion bends",
    .ground = .{ 121, 151, 104 },
    .gravel = .{ 157, 159, 137 },
    .edge = .{ 119, 132, 114 },
    .cover = .{ 102, 140, 92 },
    .apron = .{ 147, 156, 151 },
    .scenery_start = .{ -71, -124 },
    .districts = .{ .{ .center = .{ 3, -105 }, .reach = .{ 61, 22 } }, .{ .center = .{ 172, 42 }, .reach = .{ 29, 37 } } },
    .sites = &.{
        site(lab_kit.K.command, .{ -88, 139 }, .{ -99, 134 }, -0.25),
        site(lab_kit.K.lab_mid, .{ -122, -81 }, .{ -108, -77 }, null),
        site(lab_kit.K.lab_tall, .{ 165, 62 }, .{ 194, 47 }, 1.34),
    },
    .roadside = kinds(lab_kit.K, &.{ .hedge, .tree, .lamp, .bollard, .tree2, .banner, .solar }),
    .landmarks = kinds(lab_kit.K, &.{ .lab_mid, .dish, .dome, .glass, .lab_tall, .lab_low, .command, .ctower }),
    .frontage = kinds(lab_kit.K, &.{ .lab_low, .lab_mid, .glass, .lab_tall }),
    .lots = .{ 5, 4 },
    .setback = 6.0,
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
        const samples: [count]api.RouteSample = init: {
            @setEvalBranchQuota(15000);
            var out: [count]api.RouteSample = undefined;
            for (&out, 0..) |*sample, i| {
                const at = 16 + i * 8;
                sample.* = .{ .x = readFloat(bytes, at), .z = readFloat(bytes, at + 4), .left = width, .right = width };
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
    @setEvalBranchQuota(15000);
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
    const water: f32 = if (venue.coast) -1.5 else -12;
    const scenery_origin = nearestSample(road.samples[0..], venue.scenery_start);

    const district_center = nearestSample(road.samples[0..], venue.districts[1].center);
    const back_straight = if (district_center < road.samples.len / 2) road.samples.len * 2 / 3 else road.samples.len / 3;
    const frontage_centers = [2]usize{ 5, district_center };

    return struct {
        pub const def: api.Def = .{
            .name = source.name,
            .note = venue.note,
            .tint = source.tint,
            .mode = .racing,
            .route = &road.route,
            .half = 240,
            .play = 228,
            .facet = 3,
            .height = land.height,
            .ground = ground,
            .road = land.road,
            .rail = rail,
            .spots = spots,
            .build = build,
            .props = source.props,
            .palette = if (std.mem.eql(u8, tag, "japan")) suburb.light(source.palette) else source.palette,
            .sea = if (venue.coast) .{ .offshore = shore, .top = 3.5, .open = true } else null,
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

        fn shore(x: f32, z: f32) f32 {
            return (water - land.height(x, z)) * 4;
        }

        fn ground(x: f32, z: f32) api.Rgb {
            if (comptime std.mem.eql(u8, tag, "coast")) return @import("boardwalk_ground.zig").sample(x, z);
            if (comptime std.mem.eql(u8, tag, "racing")) return @import("highway_ground.zig").sample(x, z);
            const t = api.terrain;
            const distance = land.edge(x, z);
            if (comptime std.mem.eql(u8, tag, "lab")) return @import("lab_circuit.zig").ground(x, z, distance);
            const patch = t.fbm(x * 0.073 + 13, z * 0.077);
            const grain = t.fbm(x * 0.29, z * 0.31 - 17);
            const gravel = api.mix3(venue.edge, venue.gravel, 0.50 + 0.50 * grain);
            if (distance < 1) return api.shade(gravel, 1);

            const dx = land.height(x + 3, z) - land.height(x - 3, z);
            const dz = land.height(x, z + 3) - land.height(x, z - 3);
            const grade = @sqrt(dx * dx + dz * dz) / 6;
            const contours = t.fbm(x * 0.022 + dx * 0.07, z * 0.028 + dz * 0.07 - 9);
            const cover = t.smooth(0.28, 0.70, contours + (patch - 0.5) * 0.45);
            const surface = api.mix3(venue.ground, venue.cover, cover);
            const cut = t.smooth(0.22, 0.89, grade + (grain - 0.5) * 0.19);
            var bank = api.mix3(surface, venue.edge, cut);
            if (comptime std.mem.eql(u8, tag, "desert")) {
                // Iron-rich beds on the canyon side, grey mine tailings on the
                // western loop, and pale sandy fans below the exposed slopes.
                const mine = (1 - t.smooth(-168, -100, x)) * t.smooth(-88, -20, z);
                const canyon = t.smooth(27, 154, x) + (1 - t.smooth(27, 154, x)) * t.smooth(61, 120, z);
                const bed = land.height(x, z) + (contours - 0.5) * 7.8 + x * 0.019 - z * 0.008;
                const ferric = t.smooth(9, 13, bed) * (1 - t.smooth(19, 24, bed));
                const slip = t.smooth(26, 27.5, bed) * (1 - t.smooth(28, 30, bed));
                const cap = t.smooth(29, 36, bed);
                const red = api.mix3(.{ 176, 133, 98 }, .{ 141, 91, 68 }, ferric + (1 - ferric) * slip);
                const sandstone = api.mix3(red, .{ 192, 153, 115 }, cap);
                bank = api.mix3(bank, sandstone, canyon * (0.24 + 0.57 * cut) * (0.66 + 0.34 * patch));
                bank = api.mix3(bank, .{ 111, 103, 96 }, mine * (0.44 + 0.47 * grain));
            }

            if (comptime std.mem.eql(u8, tag, "alpine")) {
                // Warm ploughed gravel at the chalets gives way to drifted
                // shoulders and dark, exposed bedding on the high return.
                const village = 1 - t.smooth(-134, -96, z);
                const high_pass = t.smooth(65, 132, z);
                const drift = t.smooth(0.32, 0.67, contours + 0.22 * (patch - 0.5) + 0.14 * high_pass);
                const snow = api.mix3(venue.ground, venue.cover, drift);
                const strata = t.smooth(0.18, 0.59, grade + 0.20 * (grain - 0.5) - 0.10 * drift);
                const schist = api.mix3(venue.edge, .{ 153, 148, 139 }, patch);
                const slope = api.mix3(snow, schist, strata);
                const spoil = api.mix3(gravel, venue.apron, village * 0.82);
                const shoulder = api.mix3(spoil, snow, drift * (0.46 + high_pass * 0.44));
                const melt = t.smooth(1, 4 + 7 * patch + 4 * village, distance);
                return api.shade(api.mix3(shoulder, slope, melt), 0.94 + 0.07 * patch + 0.035 * grain);
            }

            var apron: f32 = 0;
            for (venue.districts) |district| {
                const sx = (x - district.center[0]) / district.reach[0];
                const sz = (z - district.center[1]) / district.reach[1];
                const radius2 = sx * sx + sz * sz + (patch - 0.5) * 0.38;
                apron = @max(apron, 1 - t.smooth(0.52, 1.06, radius2));
            }
            var block_paving: f32 = 0;
            for (venue.blocks) |block| {
                const sx = (x - block.center[0]) / block.reach[0];
                const sz = (z - block.center[1]) / block.reach[1];
                block_paving = @max(block_paving, 1 - t.smooth(0.67, 1.10, sx * sx + sz * sz));
            }
            // Limestone shelves follow the north headland's contours. Broad,
            // cultivated strips break up the inland olive slopes on the return.
            const district_ground = if (comptime std.mem.eql(u8, tag, "islands")) blk: {
                const headland = t.smooth(34, 115, z) * t.smooth(3, 18, distance);
                const shelf = @mod(land.height(x, z) + patch * 1.4, 4.8);
                const limestone = api.mix3(bank, .{ 190, 179, 150 }, headland * (1 - t.smooth(0.65, 2.15, shelf)) * 0.74);
                const grove = (1 - t.smooth(-124, -52, x)) * (1 - t.smooth(40, 85, @abs(z - 4))) * t.smooth(5, 15, distance);
                const plot = @mod(z + x * 0.24 + contours * 3.8, 21);
                break :blk api.mix3(limestone, .{ 134, 119, 86 }, grove * (1 - t.smooth(1.5, 6.0, plot)) * 0.68);
            } else bank;
            const yard = api.mix3(district_ground, venue.apron, apron * (1 - t.smooth(0.13, 0.36, grade)));
            const shore_mask = if (venue.coast) 1 - t.smooth(0.5, 5 + patch * 3, land.height(x, z) - water) else 0;
            const shore_tone = api.mix3(gravel, venue.edge, 0.36 * (1 - shore_mask));
            const terrain_color = api.mix3(yard, shore_tone, shore_mask);
            const verge = api.mix3(gravel, terrain_color, t.smooth(1, 3 + patch * 8, distance));
            if (comptime std.mem.eql(u8, tag, "construction")) {
                // Compacted access roads connect the crane and container yards.
                // Broad tyre paths stay legible on the three-metre terrain grid.
                const crane_lane = @abs(z + 84 - x * 0.09);
                const west_lane = @abs(x + 143 + z * 0.14);
                const lane = @min(crane_lane, west_lane);
                const access = (1 - t.smooth(4, 9, lane)) * (1 - t.smooth(0.12, 0.38, grade));
                const tracks = 1 - t.smooth(1, 3, @abs(lane - 3.5));
                const haul = api.mix3(.{ 153, 137, 113 }, .{ 107, 99, 85 }, tracks * 0.8);
                const bench = t.smooth(0.16, 0.55, grade) * t.smooth(12, 30, distance);
                const exposed = api.mix3(verge, .{ 167, 122, 85 }, bench * (0.48 + contours * 0.45));
                return api.shade(api.mix3(exposed, haul, access), 0.84 + patch * 0.21 + grain * 0.10);
            }
            const paving = block_paving * (1 - t.smooth(7, 15, distance)) * (1 - t.smooth(0.15, 0.32, grade));
            const sidewalk = api.mix3(venue.apron, .{ 118, 117, 113 }, t.smooth(5, 9, distance) * 0.65);
            const surface_color = api.mix3(verge, sidewalk, paving);
            const finish = if (std.mem.eql(u8, tag, "japan")) suburb.verge(x, z, distance, patch, surface_color) else surface_color;
            return api.shade(finish, 0.92 + patch * 0.10 + grain * 0.06);
        }

        fn compose(b: *api.Builder) void {
            for (venue.sites) |mark| {
                for (b.placed.items) |*p| {
                    if (p.kind != mark.kind) continue;
                    if (@abs(p.pos.x - mark.from[0]) > 1 or @abs(p.pos.z - mark.from[1]) > 1) continue;
                    const info = api.props.info(p.kind);
                    if (info.collide != .none or std.mem.indexOf(u8, info.file, "mesa") != null) break;
                    const x, const z = mark.to;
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

        fn build(b: *api.Builder) void {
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
                    const center = nearestSample(road.samples[0..], block.center);
                    frontage(b, center, -1, block.first, block.lots[0]);
                    frontage(b, (center + 2) % count, 1, block.first + 2, block.lots[1]);
                }
            }
            compose(b);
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
