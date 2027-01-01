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
const Field = @import("scanfield.zig").Field;
const desert_kit = @import("desert_kit.zig");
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
    thin: f32 = 0,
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
    thin: f32 = 0,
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

const dk = desert_kit.K;

const frontier = @import("frontier_sandstone.zig");

fn ph(comptime asset: frontier.Asset) api.Kind {
    return api.props.localKind(desert_kit.table.len + @backingInt(asset));
}

const pigment_strength: f32 = 0.78;

pub const desert = Circuit("desert", @import("desert.zig").def, .{
    .note = "Bajada highway, sandstone narrows, dry wash overlook and the western ridge",
    .sun_dir = .{ 0.07, 0.58, 0.81 },
    .sun_elevation = 0.62,
    // Wind-sorted sand on the flats, iron-rich layers on the cuts.
    // Keep the compacted shoulder darker than the loose dune faces.
    .ground = .{ 182, 151, 132 },
    .gravel = .{ 146, 124, 109 },
    .edge = .{ 94, 82, 75 },
    .cover = .{ 143, 106, 87 },
    .apron = .{ 192, 164, 145 },
    .scenery_start = .{ 0, 0 },
    .districts = .{ .{ .center = .{ 0, 0 }, .reach = .{ 0, 0 } }, .{ .center = .{ 0, 0 }, .reach = .{ 0, 0 } } },
    .sites = &.{},
    .roadside = &.{ ph(.scrub), ph(.slab) },
    .landmarks = &.{},
    .frontage = kinds(dk, &.{.house_3}),
    .rows = &.{
        .{ .zone = .open, .kinds = &.{ ph(.dry_grass), ph(.othonna), ph(.shard) }, .every = 36, .offset = .{ 3.7, 12 }, .side = .right, .slope = 0.65, .spin = true, .clump = 3 },
        .{ .zone = .shelf, .kinds = &.{ ph(.slab), ph(.othonna), ph(.dry_grass), ph(.shard) }, .every = 20, .offset = .{ 3.4, 11 }, .side = .right, .slope = 0.56, .spin = true, .clump = 3 },
        .{ .zone = .cut, .kinds = &.{ ph(.blocks), ph(.dry_grass), ph(.slab) }, .every = 24, .offset = .{ 4.1, 11 }, .side = .left, .slope = 0.57, .spin = true, .clump = 3 },
        .{ .zone = .crest, .kinds = &.{ ph(.othonna), ph(.dry_grass), ph(.shard) }, .every = 26, .offset = .{ 5, 10 }, .side = .left, .slope = 0.55, .spin = true, .clump = 3 },
        .{ .zone = .grove, .kinds = &.{ ph(.othonna), ph(.slab), ph(.dry_grass) }, .every = 20, .offset = .{ 3.8, 12 }, .side = .right, .slope = 0.62, .spin = true, .clump = 3 },
        .{ .zone = .yard, .kinds = &.{ ph(.slab), ph(.dry_grass), ph(.scrub) }, .every = 25, .offset = .{ 5, 12 }, .side = .right, .slope = 0.62, .spin = true, .clump = 3 },
    },
    .features = &.{
        .{ .kind = ph(.othonna), .at = 0.037, .offset = -5.2, .scale = 1.18 },
        .{ .kind = ph(.othonna), .at = 0.040, .offset = -7.7, .turn = 1.30, .scale = 0.73 },
        .{ .kind = ph(.quiver_tree), .at = 0.153, .offset = -13, .turn = 1.5, .scale = 1.05 },
        .{ .kind = ph(.othonna), .at = 0.154, .offset = -8.2, .scale = 1.04 },
        .{ .kind = ph(.othonna), .at = 0.395, .offset = -5.4, .turn = 0.60, .scale = 1.24 },
        .{ .kind = ph(.quiver_tree), .at = 0.537, .offset = 11, .turn = 2.11, .scale = 1.22 },
        .{ .kind = ph(.othonna), .at = 0.540, .offset = 9.1, .turn = 1.25, .scale = 1.08 },
        .{ .kind = ph(.othonna), .at = 0.727, .offset = 6.8, .turn = 0.31, .scale = 1.12 },
        .{ .kind = ph(.quiver_tree), .at = 0.923, .offset = -10.1, .turn = 2.65, .scale = 0.85 },
        .{ .kind = ph(.scrub), .at = 0.083, .offset = 12, .scale = 0.72 },
        .{ .kind = ph(.scrub), .at = 0.469, .offset = -6.6, .scale = 0.75 },
        .{ .kind = ph(.scrub), .at = 0.475, .offset = -7.8, .scale = 1.1 },
        .{ .kind = ph(.scrub), .at = 0.585, .offset = 15, .scale = 1.06 },
        .{ .kind = ph(.scrub), .at = 0.587, .offset = 11, .scale = 0.8 },
        .{ .kind = ph(.dry_grass), .at = 0.592, .offset = 12.5, .scale = 0.85 },
        .{ .kind = ph(.scrub), .at = 0.625, .offset = 11, .scale = 0.76 },
        .{ .kind = ph(.scrub), .at = 0.627, .offset = 12, .scale = 0.68 },
        .{ .kind = ph(.quiver_tree), .at = 0.642, .offset = 12, .turn = 0.57, .scale = 0.85 },
        .{ .kind = ph(.quiver_tree), .at = 0.647, .offset = 15, .turn = 2.15, .scale = 1.08 },
    },
    .borrow = &frontier.props,
    .stands = &.{
        .{ .kinds = &.{ ph(.scrub), ph(.dry_grass), ph(.dry_grass), ph(.slab) }, .margin = 8, .spacing = 7.8, .scale = .{ 0.78, 1.26 }, .slope = 0.65, .cover = 0.50, .reach = 34, .skip = &.{ .cut, .crest, .yard } },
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
    .frontage = &.{},
    .lake = 0,
    .woods = .{
        .species = .{ .conifer = fk_kit.of(.pine), .conifer_group = fk_kit.of(.pine), .hardwoods = .{ fk_kit.of(.pine), fk_kit.of(.oak) }, .pioneer = fk_kit.of(.pine), .sapling = fk_kit.of(.young) },
        .margin = 34,
        .spacing = 13,
        .thin = 0.6,
    },
    .stands = &.{
        .{ .kinds = kinds(fk, &.{ .tuft, .fern, .rock, .tuft, .rock, .fern, .tuft, .rock, .fallen, .boulder, .fern }), .margin = 2.3, .spacing = 2.8, .scale = .{ 0.8, 1.55 }, .slope = 0.4, .cover = 0.15, .reach = 21, .thin = 0.9 },
        .{ .kinds = kinds(fk, &.{ .rock, .pine, .boulder, .fern, .rock, .pine }), .margin = 5.5, .spacing = 5.8, .scale = .{ 0.95, 1.70 }, .slope = 0.48, .cover = 0.19, .reach = 29, .thin = 0.5 },
        .{ .kinds = kinds(fk, &.{ .pine, .pine, .pine, .pine, .boulder, .pine }), .margin = 13, .spacing = 6.8, .scale = .{ 1.0, 2.25 }, .slope = 0.48, .cover = 0.36, .reach = 72, .thin = 0.5 },
        .{ .kinds = kinds(fk, &.{ .pine, .pine, .pines, .pine, .pine }), .margin = 43, .spacing = 10, .scale = .{ 1.3, 2.35 }, .slope = 0.5, .cover = 0.33, .thin = 0.6 },
    },
    .rows = &.{
        .{ .zone = .town, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .pines, .pine, .pines }), .every = 10, .offset = .{ 14, 26 }, .side = .right, .scale = .{ 1.6, 2.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .town, .kinds = kinds(fk, &.{ .birch, .pine, .young, .pines }), .every = 14, .offset = .{ 8, 20 }, .side = .left, .scale = .{ 1.4, 2.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .grove, .kinds = kinds(fk, &.{ .pine, .pine, .pine, .rock }), .every = 16, .offset = .{ 15, 33 }, .scale = .{ 1.35, 2.2 }, .spin = true, .slope = 0.6 },
        .{ .zone = .grove, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .left, .loose = 0, .slope = 0.6 },
        .{ .zone = .water, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{.fence}), .every = 2.56, .offset = .{ 3.4, 3.4 }, .side = .right, .loose = 0, .slope = 0.6 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{ .fallen, .cordwood, .fallen, .firewood, .fallen, .barrel, .cordwood }), .every = 5, .offset = .{ 5, 9 }, .side = .left, .scale = .{ 1.3, 1.8 }, .loose = 0.15, .slope = 0.8 },
        .{ .zone = .yard, .kinds = kinds(fk, &.{ .stump, .stump, .roots, .stump, .dead }), .every = 6, .offset = .{ 5, 22 }, .side = .right, .scale = .{ 1.0, 1.5 }, .spin = true, .slope = 0.6 },
        .{ .zone = .shelf, .kinds = kinds(fk, &.{ .pine, .boulder, .rock, .fallen, .fern, .pine }), .every = 14, .offset = .{ 6.5, 16 }, .scale = .{ 1.15, 1.85 }, .spin = true, .slope = 0.55 },
        .{ .zone = .shelf, .kinds = kinds(fk, &.{ .pine, .pine, .pine, .boulder }), .every = 15, .offset = .{ 14, 29 }, .scale = .{ 1.25, 2.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(fk, &.{ .dead, .pine, .young }), .every = 22, .offset = .{ 4, 12 }, .side = .left, .scale = .{ 1.2, 1.9 }, .spin = true, .slope = 0.5 },
        .{ .zone = .crest, .kinds = kinds(fk, &.{ .pine, .rock, .pine, .dead, .pine }), .every = 14, .offset = .{ 9, 24 }, .side = .right, .scale = .{ 1.2, 1.9 }, .spin = true, .slope = 0.5 },
        .{ .zone = .cut, .kinds = kinds(fk, &.{ .pine, .dead, .pine, .boulder, .fallen, .pine }), .every = 10, .offset = .{ 11, 24 }, .scale = .{ 1.3, 2.15 }, .spin = true, .slope = 0.4 },
        .{ .zone = .water, .kinds = kinds(fk, &.{ .birch, .pine, .birch }), .every = 24, .offset = .{ 3.4, 6 }, .side = .left, .scale = .{ 1.4, 2.0 }, .spin = true, .slope = 0.5 },
        .{ .zone = .water, .kinds = kinds(fk, &.{ .pine, .pines, .birch, .pines, .pine }), .every = 13, .offset = .{ 8, 18 }, .side = .right, .scale = .{ 1.4, 2.1 }, .spin = true, .slope = 0.55 },
    },
    .features = &.{
        feature(fk.lookout, 0.58, -16, 0, 1.2),
        feature(fk.dock, 0.87, -9, 0, 1.4),
        feature(fk.dock, 0.885, -10, 0, 1.3),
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

fn Course(comptime path: []const u8) type {
    return struct {
        const bytes = @embedFile(path);
        const count = std.mem.readInt(u32, bytes[4..8], .little);
        const width = readFloat(bytes, 12);
        const zones_at = 16 + count * 8 + 11 * 12;
        const zoned = bytes.len >= zones_at + 4 + count and std.mem.eql(u8, bytes[zones_at..][0..4], "ZONE");
        const samples: [count]api.RouteSample = init: {
            @setEvalBranchQuota(400000);
            var out: [count]api.RouteSample = undefined;
            for (&out, 0..) |*sample, i| {
                const at = 16 + i * 8;
                sample.* = .{ .x = readFloat(bytes, at), .z = readFloat(bytes, at + 4), .left = width, .right = width, .zone = if (zoned) @fromBackingInt(@intCast(bytes[zones_at + 4 + i])) else .open };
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
    const land = Field("circuits/" ++ tag ++ "_field.bin");
    const road = Course("circuits/" ++ tag ++ "_course.bin");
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
            .palette = sunlit(clearAir(source.palette), venue),
            .sea = if (venue.coast) .{ .level = water, .offshore = shore, .top = 3.5, .open = true } else if (venue.lake != null) .{ .level = water, .offshore = shore, .top = 8.5, .tone = 0.85, .calm = 0.55, .lake = true } else null,
            .layers = true,
            .uv_scale = 64,
            .backdrop = source.backdrop,
            .floor_y = water,
            .grip = 0.90,
            .paved = true,
            .scatter = .{ .enabled = false },
        };

        fn rail(x: f32, z: f32) f32 {
            if (comptime std.mem.eql(u8, tag, "desert")) return land.rail(x, z);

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
            if (comptime std.mem.eql(u8, tag, "desert")) {
                const h = land.height(x, z);
                // Follow the strata through the cut. Warp the bedding with
                // the same contours as the soil so the ledges break unevenly.
                const bed = h + x * 0.014 - z * 0.01 + (contours - 0.5) * 1.35;
                const cap = t.smooth(0.30, 0.68, t.fbm(bed * 0.18 + 8, 5.4));
                const layer = @abs(@mod(bed + cap * 0.83, 4.1) - 2.05);
                const lamina = t.smooth(0.12, 1.17, layer + (grain - 0.5) * 0.58);
                const rim = api.mix3(.{ 135, 82, 62 }, .{ 178, 126, 99 }, cap);
                const beds = api.mix3(.{ 93, 57, 46 }, rim, 0.34 + lamina * 0.66);
                const outcrop = t.smooth(0.10, 0.54, grade + (patch - 0.5) * 0.24);
                const upland = t.smooth(12, 30, h) * t.smooth(6, 19, distance);
                const sandstone = api.mix3(surface, beds, @max(outcrop, upland * 0.60));
                const wash = (1 - t.smooth(1.5, 5.8, h)) * (1 - outcrop) * t.smooth(5, 16, distance);
                const floor = api.mix3(sandstone, venue.apron, wash * 0.72);
                // Outwash tongues cross the exposed bedding and finish as
                // pale grit fans. Keep the actual grade and collision untouched.
                const fan = t.smooth(0.47, 0.58, grain * 0.48 + contours * 0.52 - grade * 0.33);
                const scree = t.smooth(0.50, 0.58, grain * 0.62 + (1 - contours) * 0.38) * (1 - fan);
                const talus = api.mix3(api.mix3(floor, .{ 128, 92, 76 }, scree * 0.52), .{ 201, 171, 150 }, fan * 0.64);
                const shoulder = api.mix3(gravel, talus, t.smooth(1.1, 4.9 + patch * 6.0, distance + (grain - 0.5) * 3.4));
                const clump = t.smooth(0.46, 0.60, patch * 0.50 + t.fbm(x * 0.41 - 31, z * 0.43 + 11) * 0.50);
                const flat = (1 - t.smooth(0.16, 0.42, grade)) * t.smooth(3.5, 9, distance);
                const base = api.shade(shoulder, 0.74 + patch * 0.27 + grain * 0.225);
                var soil: [3]f32 = undefined;
                const hour = @import("forest_race.zig");
                const iron: [3]f32 = if (hour.noon) .{ 1.03, 0.99, 0.985 } else if (hour.dusk) .{ 1.30, 1.14, 0.90 } else .{ 1.05, 1.05, 1.05 };
                const verge: f32 = if (hour.noon or hour.dusk) 1 else 0.92 + 0.08 * t.smooth(0.15, 0.32, grade);

                for (&soil, base, iron) |*out, v, gain| out.* = @as(f32, @floatFromInt(v)) * gain * verge;

                const land_tone = weathered(x, z, h, distance, grade, grain, contours, soil);
                const tint = 0.78 + grain * 0.44;
                const bare: [3]f32 = .{ @floatFromInt(land_tone[0]), @floatFromInt(land_tone[1]), @floatFromInt(land_tone[2]) };

                // Sage roots interrupt the sand in small patches. A broad
                // green stain reads as turf between the individual shrubs.
                return api.shade(api.mix3(bare, .{ 112 * tint, 108 * tint, 80 * tint }, clump * flat * 0.39), 1);
            }

            const h = land.height(x, z);
            const needles = api.mix3(.{ 92, 78, 56 }, .{ 70, 62, 46 }, t.smooth(0.3, 0.7, grain));
            const grass = api.mix3(.{ 39, 61, 38 }, .{ 88, 104, 55 }, t.smooth(0.32, 0.66, patch + (grain - 0.5) * 0.32));
            const growth = contours + (patch - 0.5) * 0.40 + (grain - 0.5) * 0.14;
            const grass_cover = t.smooth(0.28, 0.56, growth) * (1 - t.smooth(0.44, 0.94, grade));
            const meadow = api.mix3(needles, grass, grass_cover);
            const bed = t.fbm(h * 0.07 + patch * 0.8, 3.3 + grain * 0.4);
            const granite = api.mix3(.{ 70, 70, 64 }, .{ 106, 102, 92 }, t.smooth(0.3, 0.72, bed));
            const joint = 1 - t.smooth(0.08, 0.52, @abs(@mod(h + (contours - 0.5) * 3.2 + (grain - 0.5) * 0.86, 3.9) - 1.95));
            const jointed = api.mix3(granite, .{ 46, 46, 44 }, joint * 0.55);
            const lichen = api.mix3(jointed, .{ 82, 90, 62 }, t.smooth(0.45, 0.8, grain) * 0.6);
            // Break up the banks with fractured granite ribs and cold pockets
            // of needles. Reuse the same fields as the baked ground map.
            const ridge = grade + (grain - 0.5) * 0.46 + (bed - 0.5) * 0.36;
            const rocky = api.mix3(meadow, lichen, t.smooth(0.28, 0.77, ridge));
            const wet = 1 - t.smooth(water + 0.4, water + 2.6 + patch * 1.5, h);
            const shoreline = api.mix3(rocky, api.mix3(.{ 98, 90, 74 }, .{ 74, 70, 60 }, wet), wet * 0.9);
            var apron_mix: f32 = 0;
            for (venue.districts) |district| {
                const sx = (x / k - district.center[0]) / district.reach[0];
                const sz = (z / k - district.center[1]) / district.reach[1];
                apron_mix = @max(apron_mix, 1 - t.smooth(0.55, 1.05, sx * sx + sz * sz + (patch - 0.5) * 0.4));
            }
            const worked = api.mix3(shoreline, api.mix3(venue.apron, .{ 102, 88, 66 }, t.smooth(0.4, 0.7, grain)), apron_mix * (1 - t.smooth(0.15, 0.35, grade)));
            const shoulder = api.mix3(gravel, worked, t.smooth(1, 2.9 + patch * 2.4, distance + (grain - 0.5) * 2.2));
            return api.shade(shoulder, 0.72 + patch * 0.24 + grain * 0.22);
        }

        fn weathered(x: f32, z: f32, h: f32, distance: f32, grade: f32, grain: f32, contours: f32, soil: [3]f32) api.Rgb {
            const t = api.terrain;
            const hour = @import("forest_race.zig");
            const force: f32 = if (hour.noon) 1 else 0.34;
            const bank = t.smooth(0.15, 0.32, grade) * t.smooth(3.2, 6.5, distance);
            const loose = t.smooth(2.4, 6.0, distance);
            var rgb = soil;

            const scree = t.fbm(x * 0.63 - 5, z * 0.61 + 12);
            const spread = t.fbm(x * 0.10 + 3, z * 0.10 - 21);
            const drifts: [2]f32 = if (hour.noon) .{ 0.44, 0.68 } else .{ 0.505, 0.55 };
            rgb = blend(rgb, if (hour.noon) .{ 142, 103, 84 } else .{ 142, 66, 40 }, force * loose * @as(f32, if (hour.noon) 0.42 else 0.58) * t.smooth(drifts[0], drifts[1], scree * 0.35 + spread * 0.65));

            if (bank > 0) {
                const gx = (land.height(x + 9, z) - land.height(x - 9, z)) / 18;
                const gz = (land.height(x, z + 9) - land.height(x, z - 9)) / 18;
                const fall = std.math.clamp(h / @max(gx * gx + gz * gz, 0.04), -45, 45);
                const gully = t.fbm((x - gx * fall) * 0.34 + 3, (z - gz * fall) * 0.34 - 8);
                rgb = blend(rgb, if (hour.noon) .{ 194, 168, 134 } else .{ 206, 152, 100 }, force * bank * 0.45 * (1 - t.smooth(0.38, 0.46, gully)));
                rgb = blend(rgb, if (hour.noon) .{ 104, 84, 66 } else .{ 110, 60, 38 }, force * bank * 0.46 * t.smooth(0.53, 0.57, gully));

                const block = nearest(x, z, 3.7);
                const level = h + x * 0.014 - z * 0.01 + (contours - 0.5) * 1.6 + (grain - 0.5) * 0.3 + (block.tone - 0.5) * 1.15;
                const bed = @floor(level / 3.3);
                const course = level - bed * 3.3;
                const seed = scatter(bed * 7.31, 3.7);
                const present = t.fbm(x * 0.085 + bed * 5.3, z * 0.085 - bed * 3.1) + (block.tone - 0.5) * 0.10 + t.smooth(0.45, 0.85, grade) * 0.16;
                const broken = force * bank * t.smooth(0.39, 0.55, present);
                const tall = 1.25 + seed * 0.95;
                const face = t.smooth(0.50, 0.66, course) * (1 - t.smooth(tall, tall + 0.12, course));
                const cap = t.smooth(tall, tall + 0.10, course) * (1 - t.smooth(tall + 0.45, tall + 0.80, course));
                const under = t.smooth(0.0, 0.10, course) * (1 - t.smooth(0.46, 0.60, course));
                const joint = 1 - t.smooth(0.10, 0.34, block.edge);
                const stone = if (hour.noon) blend(.{ 104, 82, 65 }, if (seed > 0.72) .{ 188, 160, 128 } else .{ 152, 121, 92 }, block.tone * 0.75 + (scree - 0.3) * 0.5) else blend(.{ 120, 56, 34 }, if (seed > 0.72) .{ 206, 136, 84 } else .{ 174, 88, 52 }, block.tone * 0.75 + (scree - 0.3) * 0.5);

                rgb = blend(rgb, stone, broken * face * 0.94);
                rgb = blend(rgb, if (hour.noon) .{ 193, 144, 115 } else .{ 226, 160, 104 }, broken * cap * 0.70);
                rgb = blend(rgb, if (hour.noon) .{ 42, 34, 28 } else .{ 40, 18, 13 }, broken * @max(under * 0.82, joint * face) * 0.88);
            }

            const boulder = nearest(x, z, 5.2);
            const size = 0.50 + boulder.tone * 0.85;
            const strewn = force * loose * t.smooth(0.44, 0.52, spread + bank * 0.05) * t.smooth(3.4, 4.6, distance);

            if (strewn > 0) {
                const lean = std.math.clamp(boulder.dz / size, -1, 1);
                const body = 1 - t.smooth(size * 0.86, size * 1.05, boulder.reach + (scree - 0.5) * 0.7);
                const back = @sqrt(boulder.dx * boulder.dx + (boulder.dz + size * 0.8) * (boulder.dz + size * 0.8));
                const shadow = 1 - t.smooth(size * 0.72, size * 1.08, back);
                rgb = blend(rgb, if (hour.noon) .{ 50, 41, 34 } else .{ 52, 25, 17 }, strewn * shadow * 0.62);
                rgb = blend(rgb, if (hour.noon) blend(.{ 92, 76, 62 }, .{ 184, 158, 128 }, t.smooth(-0.7, 0.8, lean)) else blend(.{ 92, 38, 25 }, .{ 206, 112, 68 }, t.smooth(-0.7, 0.8, lean)), strewn * body);
            }

            if (!hour.noon) {
                const depth = (rgb[0] * 0.3 + rgb[1] * 0.6 + rgb[2] * 0.1) / @max(soil[0] * 0.3 + soil[1] * 0.6 + soil[2] * 0.1, 1);

                for (&rgb, soil) |*channel, value| channel.* = std.math.lerp(value * depth, channel.*, @as(f32, if (hour.dusk) 0.12 else 0));
            }

            if (hour.noon and distance < 7) {
                const pebble = nearest(x + 31, z - 17, 1.9);
                const reach = 0.38 + pebble.tone * 0.42;
                const near = t.smooth(1.0, 1.7, distance) * (1 - t.smooth(4.6, 7.0, distance)) * (1 - t.smooth(reach * 0.8, reach * 1.25, pebble.reach));
                rgb = blend(rgb, blend(.{ 88, 74, 62 }, .{ 186, 164, 136 }, pebble.tone), near * 0.72);
            }

            if (hour.noon) {
                const luma = rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;

                for (&rgb) |*channel| channel.* = std.math.lerp(luma, channel.*, pigment_strength);
            }

            var out: api.Rgb = undefined;
            for (&out, rgb) |*channel, value| channel.* = @intFromFloat(std.math.clamp(value, 0, 255));

            return out;
        }

        const Cell = struct { dx: f32 = 0, dz: f32 = 0, reach: f32 = 1e3, edge: f32 = 1e3, tone: f32 = 0 };

        fn scatter(a: f32, b: f32) f32 {
            const v = @sin(a * 12.9898 + b * 78.233) * 437.5453;

            return v - @floor(v);
        }

        fn nearest(x: f32, z: f32, cell: f32) Cell {
            const ix = @floor(x / cell);
            const iz = @floor(z / cell);
            var best: Cell = .{};
            var second: f32 = 1e3;

            for ([_]f32{ -1, 0, 1 }) |ox| {
                for ([_]f32{ -1, 0, 1 }) |oz| {
                    const cx = ix + ox;
                    const cz = iz + oz;
                    const dx = x - (cx + 0.12 + 0.76 * scatter(cx, cz)) * cell;
                    const dz = z - (cz + 0.12 + 0.76 * scatter(cz + 19.7, cx)) * cell;
                    const reach = @sqrt(dx * dx + dz * dz);

                    if (reach < best.reach) {
                        second = best.reach;
                        best = .{ .dx = dx, .dz = dz, .reach = reach, .tone = scatter(cx * 1.7 + 4.1, cz * 2.3) };
                    } else {
                        second = @min(second, reach);
                    }
                }
            }

            best.edge = second - best.reach;

            return best;
        }

        fn blend(a: [3]f32, b: [3]f32, weight: f32) [3]f32 {
            return .{ std.math.lerp(a[0], b[0], weight), std.math.lerp(a[1], b[1], weight), std.math.lerp(a[2], b[2], weight) };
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

            if (venue.woods) |w| woodland.populate(b, def.half, w.spacing, w.species, woods, w.thin);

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
                    if (cover < stand.cover + stand.thin) continue;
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
