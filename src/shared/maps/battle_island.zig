const std = @import("std");
const api = @import("api.zig");
pub const land = @import("battle_island_land.zig");
const look = @import("battle_island_look.zig");
const roads_map = @import("battle_island_roads.zig");
const trails = @import("battle_island_trails.zig");
const maps = @import("battle_maps.zig");
const places_map = @import("battle_island_places.zig");
const town_map = @import("battle_island_town.zig");
pub const parts = @import("battle_parts.zig");
pub const plants = @import("battle_island_plants.zig");
const scene = @import("battle_island_scene.zig");

const tr = api.terrain;
const Vec3 = api.Vec3;
const Rgb = api.Rgb;
const mix3 = api.mix3;

fn tarmac(wear: f32) [3]f32 {
    var tone = mix3(look.paint.asphalt, look.paint.worn, std.math.clamp(wear, 0, 1));

    if (@import("desert.zig").rain) for (&tone) |*t| {
        t.* *= 1.45;
    };

    return tone;
}

pub const sea_level = land.sea_level;
pub const half = land.half;
pub const play = land.play;
pub const paint_half: f32 = 1152;

pub const places = places_map.places;
pub const runway = places_map.runway;
pub const jets = places_map.jets;
pub const ships = places_map.ships;
pub const trucks = places_map.trucks;
pub const final_zones = places_map.final_zones;
pub const roads = roads_map.roads;
pub const loot = places_map.loot;
pub const cars = places_map.cars;
pub const height = land.height;
pub const fingerprint = land.fingerprint;

const shelf = "#define SLOPE_TILES\n#define PAVE_SCALE 2.1\n#define ISLAND_SWELL\n#define SHELF 400.0\n#define SEA_CLEAR 0.42\n#define SHELF_TINT(clear, blue) mix(clear, blue, smoothstep(9.0, 46.0, off + 5.0 * sa))\n";

pub const battle: maps.Map = .{
    .def = &def,
    .sea_level = sea_level,
    .play = play,
    .paint_half = paint_half,
    .places = &places,
    .runway = runway,
    .jets = &jets,
    .ships = &ships,
    .trucks = &trucks,
    .final_zones = &final_zones,
    .roads = roads,
    .trees = &plants.trees,
    .loot = loot,
    .cars = cars,
    .height = land.height,
    .ground = ground,
    .wooded = land.forest,
    .paved = land.paved,
    .roadGap = roads_map.distance,
    .roadNear = roads_map.near,
    .look = .{
        .like = .islands,
        .ground = .{
            .look = .{ 1.0 / 11.0, 1.0 / 1.45, 0.14, 0.12 },
            .normal = .{ 1, 0.78, 0, 0.36 },
            .pave = .{ 0.08, 0.125, 0, 0 },
            .grass_contrast = 0.82,
        },
        .noon = .{ .sun = 1.30, .sky = 1.95, .ground = 1.7, .grey = 0.7 },
        .night = .{ .sun = 0.95, .sky = 3.2, .ground = 1.8 },
        .depth = .{ 0.44, 90, 0.07 },
        .turf = .{
            .straw = .{ .low = .{ 104, 116, 96 }, .high = .{ 164, 178, 156 } },
            .blade = .{ .low = .{ 104, 116, 96 }, .high = .{ 164, 176, 156 } },
            .flowers = 0.15,
            .herb = .{ .low = .{ 90, 104, 88 }, .high = .{ 158, 168, 150 } },
            .daisies = true,
            .fern = .{ .low = .{ 66, 90, 54 }, .high = .{ 134, 156, 104 } },
            .dry_below = 1.1,
        },
        .tree = .{ 225, 234, 226 },
        .haze = 0.00086,
        .tree_reach = 345,
        .sea = .{
            .noon = shelf ++ "#define OPEN_SEA\n#define SEA_BROAD (p + 7.0 * sin(p.yx * 0.023))\n#define SEA_A (SEA_BROAD * vec2(0.061, 0.094) + t * vec2(0.017, 0.003))\n#define SEA_B (vec2(dot(SEA_BROAD, vec2(0.6, 0.8)), dot(SEA_BROAD, vec2(-0.8, 0.6))) * vec2(0.31, 0.19) + t * vec2(0.036, -0.005))\n#define WIDE_SEA 330.0\n#define SEA_SKY mix(sky * vec3(0.58, 0.76, 0.94) * (0.9 + 0.4 * sb), vec3(0.125, 0.335, 0.500) * (1.0 + 0.24 * sa), FARSEA)\n#define SEA_DEEP SHELF_TINT(vec3(0.03, 0.42, 0.40) * (0.9 + 0.4 * sa) + vec3(0.07, 0.15, 0.13) * mix(SEA_NET, 0.3, FARSEA) * smoothstep(26.0, 8.0, off), vec3(0.028, 0.18, 0.295) * mix(vec3(0.75, 0.74, 0.82) + vec3(0.3, 0.34, 0.3) * smoothstep(-0.6, 0.6, sb + 0.4 * sa), vec3(1.0), FARSEA))\n",
            .dim = shelf ++ "#define SEA_GLITTER\n#define SEA_DEEP SHELF_TINT(vec3(0.05, 0.30, 0.30), vec3(0.025, 0.145, 0.255))\n",
            .shoal = .{ 0.075, 0.34, 0.36 },
            .abyss = .{ 0.012, 0.10, 0.17 },
            .air = maps.seaAir,
        },
    },
};

const garage = blk: {
    var all: [@import("../vehicle.zig").count]u8 = undefined;

    for (&all, 0..) |*slot, i| slot.* = i;

    break :blk all;
};

pub const def: api.Def = .{
    .name = "Battle Island",
    .mode = .battle,
    .note = "One big island and the open sea",
    .tint = .{ 96, 150, 110 },
    .half = half,
    .play = play,
    .facet = land.facet,
    .car_top = 1e9,
    .cars = &garage,
    .configure = land.prepare,
    .height = land.height,
    .ground = ground,
    .road = roads_map.distance,
    .flat = flat,
    .water = water,
    .sea = .{ .level = sea_level, .offshore = land.offshore, .open = true },
    .layers = true,
    .uv_scale = 64,
    .street_contrast = 1.2,
    .build = build,
    .props = look.kit,
    .spots = places_map.setSpots,
    .runway = .{ runway.x, runway.z, runway.length / 2, runway.width / 2 },
    .aircraft = true,
    .palette = look.palette,
    .backdrop = look.backdrop,
    .grip = 0.84,
    .scatter = look.scatter,
};

pub fn depth(x: f32, z: f32) f32 {
    return battle.depth(x, z);
}

pub fn onLand(x: f32, z: f32) bool {
    return battle.onLand(x, z);
}

pub fn walkable(x: f32, z: f32) bool {
    return battle.walkable(x, z);
}

fn water(x: f32, z: f32) bool {
    return land.height(x, z) < sea_level;
}

fn flat(x: f32, z: f32) f32 {
    return @max(land.padMask(x, z), 1 - tr.smooth(roads_map.half_width, roads_map.half_width + 6, roads_map.distance(x, z)));
}

fn build(b: *api.Builder) void {
    places_map.build(b);
}

fn ringGap(x: f32, z: f32) f32 {
    var best: f32 = 1000;

    for ([_][4]f32{ .{ -297, 14, 46, 20 }, .{ -668, -642, 40, 30 } }) |b| {
        const dx = @abs(x - b[0]) - b[2] + 12;
        const dz = @abs(z - b[1]) - b[3] + 12;
        const gap = @sqrt(@max(dx, 0) * @max(dx, 0) + @max(dz, 0) * @max(dz, 0)) + @min(@max(dx, dz), 0) - 12;

        if (@abs(gap) < @abs(best)) best = gap;
    }

    return best;
}

fn camped(x: f32, z: f32, ragged: f32) f32 {
    var on: f32 = 0;

    for ([_][4]f32{ .{ -297, 11, 66, 56 }, .{ -670, -640, 72, 66 }, .{ 640, -606, 26, 26 } }) |b| {
        const past = @max(@abs(x - b[0]) - b[2], @abs(z - b[1]) - b[3]);

        on = @max(on, 1 - tr.smooth(-7, 7, past + ragged * 16));
    }

    return on;
}

fn strip(base: [3]f32, x: f32, z: f32, patch: f32, fine: f32) [3]f32 {
    const paint = look.paint;
    const run = places_map.runway;
    const along = x - run.x;
    const side = @abs(z - run.z);
    const past = @max(@abs(along) - run.length / 2, side - run.width / 2);
    const apron = @max(@max(@abs(x + 400) - 178, @abs(z - 452) - 34), -side + run.width / 2);
    const link = @max(@min(@abs(x + 472) - 10, @abs(x + 250) - 10), @abs(z - 508) - 32);
    var c = mix3(base, paint.yard, (1 - tr.smooth(-1, 2, @min(apron, link) + fine * 4)) * (0.86 + patch));

    if (past > 3) return c;

    const tar = tarmac(0.45 + patch * 1.8);

    c = mix3(c, mix3(paint.track, paint.dust, 0.6), (1 - tr.smooth(0.7, 2.6, past - fine * 7)) * 0.9);

    c = mix3(c, tar, 1 - tr.smooth(-0.8, 0.8, past + fine * 2));

    const from_end = run.length / 2 - @abs(along);
    const grain = tr.fbm(x * 0.41, z * 0.74) - 0.47;
    if (past < -0.8) {
        // Accumulated rubber and paler patches of replacement aggregate.
        const touchdown = tr.smooth(29, 72, from_end) * (1 - tr.smooth(134, 279, from_end));
        const track = 1 - tr.smooth(0.23, 2.65, @abs(side - 3.2 + fine * 2.9));
        const edge = 1 - tr.smooth(0.6, 4.8, -past + grain * 1.65);
        const slick = touchdown * track * (0.28 + 0.56 * tr.smooth(-0.17, 0.22, grain + patch));
        c = mix3(c, .{ 46, 46, 45 }, slick);
        c = mix3(c, .{ 137, 134, 125 }, edge * (0.4 + grain));
    }
    return c;
}

fn setts(patch: f32, fine: f32) [3]f32 {
    const k = 1 + patch * 0.5 + fine * 0.3;
    const tone = look.paint.setts;

    return .{ tone[0] * k, tone[1] * k, tone[2] * k };
}

pub fn ground(x: f32, z: f32) Rgb {
    const h = land.height(x, z);
    const e: f32 = 3;
    const dx = land.height(x + e, z) - land.height(x - e, z);
    const dz = land.height(x, z + e) - land.height(x, z - e);
    const slope = @sqrt(dx * dx + dz * dz) / (2 * e);
    const broad = tr.fbm(x * 0.006 + 71, z * 0.006 - 23) - 0.47;
    const patch = tr.fbm(x * 0.0243 - z * 0.0139 - 9, z * 0.0243 + x * 0.0139 + 41) - 0.47;
    const fine = tr.fbm(x * 0.0508 + z * 0.0366 + 5, z * 0.0508 - x * 0.0366 + 2) - 0.47;
    const clump = tr.fbm(x * 0.19 + 4, z * 0.23 - 9) - 0.47;
    const paint = look.paint;
    const wild = land.jungle(x, z);
    const dry = tr.smooth(-0.16, 0.16, broad + patch * 0.5);
    var c = mix3(mix3(paint.lush, paint.dry, dry), paint.wood, land.forest(x, z) * 0.6);

    const hollow = tr.smooth(0.04, -0.17, broad + patch * 0.35) * (1 - 0.6 * tr.smooth(30, 90, h));
    const parched = tr.smooth(0.05, 0.24, broad * 0.8 + patch * 0.75 + fine * 0.25 + 0.10 * tr.smooth(14, 60, h));

    c = mix3(c, paint.wood, hollow * 0.55);
    c = mix3(c, paint.straw, parched * 0.72);
    c = mix3(c, paint.scrub, tr.smooth(0.03, 0.2, patch + clump * 0.55) * tr.smooth(0.06, 0.3, slope + wild * 0.2) * 0.5);

    const swell = std.math.clamp(1 + clump * 0.5 - broad * 0.3, 0.88, 1.12);

    for (&c) |*channel| channel.* *= swell;

    c = mix3(c, paint.soil, tr.smooth(0.33, 0.47, patch * 0.25 + fine * 0.55 + clump * 0.75) * 0.5);

    const field = land.field(x, z);

    if (field.on > 0) c = mix3(c, field.color, field.on);

    const beach = 1 - tr.smooth(5.0, 5.3, h - sea_level + patch * 3 + fine * 1.4 + clump * 1.6);
    const near = 1 - tr.smooth(62, 69, land.shoreward(x, z) + patch * 70);
    const stone = mix3(paint.chalk, paint.rock, tr.smooth(0.15, 0.9, wild + patch * 0.5));

    c = mix3(c, paint.sand, beach * near * (1 - tr.smooth(0.42, 0.62, slope)));
    c = mix3(c, stone, tr.smooth(0.62, 0.92, slope + fine * 0.4 + patch * 0.3));
    c = mix3(c, stone, tr.smooth(150, 190, h + patch * 60) * 0.7);
    c = mix3(c, stone, land.scar(x, z));

    const rough = if (h > sea_level - 3 and h < sea_level + 9) scene.rocky(x + fine * 9, z + clump * 7) * (1 - tr.smooth(4.5, 7.5, h - sea_level + patch * 4 + clump * 3)) else 0;

    c = mix3(c, mix3(.{ 146, 128, 104 }, .{ 104, 94, 78 }, std.math.clamp(0.3 + clump * 2.6 + fine * 1.5, 0, 1)), rough);

    const walked = trails.distance(x + patch * 9, z + broad * 14) + clump * 2.2 + fine * 1.6;

    if (walked < 3.4 and h > sea_level + 1.2) {
        c = mix3(c, mix3(paint.dry, paint.straw, 0.5), (1 - tr.smooth(1.4, 3.4, walked)) * 0.6);
        c = mix3(c, mix3(paint.soil, paint.track, std.math.clamp(0.5 + clump * 3, 0, 1)), 1 - tr.smooth(0.5, 1.5, walked));
    }

    const road = roads_map.distance(x, z);
    const mown = land.airside(x, z);

    if (mown > 0) {
        c = mix3(c, mix3(paint.mown, paint.straw, std.math.clamp(0.4 + broad * 1.4 + patch * 1.6, 0, 1)), mown * 0.8);
    }

    const town = town_map.floor(x, z, patch + fine * 0.6);
    const verge = town_map.verge(x, z);
    var wear: f32 = 1;

    if (town > 0) {
        c = mix3(c, mix3(paint.dust, paint.track, 0.35 + patch), town * 0.9);
        c = mix3(c, mix3(paint.soil, paint.straw, tr.smooth(-0.1, 0.12, fine - patch)), town * 0.55 * tr.smooth(0.03, 0.16, @abs(fine * 0.9 + patch * 0.5)));
        const paved = town_map.paving(x, z, fine) * tr.smooth(-0.34, -0.28, fine + patch);
        c = mix3(c, setts(patch, fine), paved);

        // The crown stays dusty while runoff collects at the edges of each lane.
        const margin = @abs(town_map.lane(x, z) - 8);
        wear -= paved * tr.smooth(1.8, 3.6, margin + fine * 1.4) * (0.18 + patch * 0.30);
    }

    if (roads_map.pavedAt(x, z)) {
        const gravel = mix3(.{ 146, 137, 121 }, paint.soil, std.math.clamp(0.25 + clump * 1.6, 0, 1));

        c = mix3(c, gravel, 1 - tr.smooth(roads_map.half_width + 0.5, roads_map.half_width + 1.0 + clump * 1.6, road));
    } else c = mix3(c, mix3(paint.dust, paint.track, wild), 1 - tr.smooth(roads_map.half_width - 0.6, roads_map.half_width + 0.7 + fine * 2, road));

    if (road < roads_map.half_width + 1 and roads_map.pavedAt(x, z)) {
        const seat = @abs(@abs(road - 1.0) - 0.9);
        const tar = tarmac(0.35 + patch * 1.6 - seat * 0.25);
        const fray = (1 - verge) * fine * 0.5;

        const paved = 1 - tr.smooth(roads_map.half_width - 0.2 + fray, roads_map.half_width + 0.1 + fray, road);
        c = mix3(c, tar, paved);

        // Two tyre paths per lane leave the exposed aggregate lighter between them.
        const wheel = @abs(@abs(road - 1.85) - 0.87);
        wear = std.math.lerp(wear, 0.91 + 0.17 * tr.smooth(0.12, 0.82, wheel + clump * 0.4), paved);
    }

    if (verge > 0.1 and road > roads_map.half_width - 0.2 and road < roads_map.half_width + 3 and roads_map.pavedAt(x, z)) {
        const walk = tr.smooth(roads_map.half_width - 0.1, roads_map.half_width + 0.3, road) * (1 - tr.smooth(roads_map.half_width + 2.1 + fine, roads_map.half_width + 2.4 + fine, road));

        c = mix3(c, setts(patch, fine), walk * tr.smooth(0.2, 0.26, verge));
        wear -= 0.16 * walk * (1 - tr.smooth(0.3, 1.6, road - roads_map.half_width));
    }

    const beaten = camped(x, z, patch + fine);

    if (beaten > 0) {
        const loose = tr.fbm(x * 0.09 + 31, z * 0.09 + 12) - 0.47;
        const tufts = tr.smooth(0.10, 0.2, patch * 0.8 + loose * 0.7) * 0.85;
        const ruts = (1 - tr.smooth(0.5, 1.3, @abs(@abs(ringGap(x, z) + loose * 3) - 1.1))) * 0.85;

        c = mix3(c, mix3(paint.track, paint.dust, std.math.clamp(0.5 + patch * 2.4 + loose * 2, 0, 1)), beaten * 0.92);
        c = mix3(c, mix3(paint.dry, paint.straw, 0.4), beaten * tufts);
        c = mix3(c, paint.soil, beaten * ruts);
    }

    const slab = land.paved(x, z);

    if (slab > 0) {
        const cell = tr.fbm(@floor(x / 9.2) * 3.7 + 11, @floor(z / 12.5) * 5.3 + 4) - 0.47;
        const oil = tr.smooth(0.12, 0.24, fine * 0.8 + patch * 0.7);
        const worked = 1 - tr.smooth(1.2, 3.4, if (x > 0) @abs(@abs(x - 772) - 2.2) + fine * 5 else @abs(@abs(z - 468) - 1.4) + fine * 4);

        var yard = mix3(.{ 112, 110, 105 }, paint.worn, std.math.clamp(0.42 + cell * 5, 0, 1));

        yard = mix3(yard, paint.asphalt, @max(oil * 0.8, worked * 0.6));
        c = mix3(c, yard, slab);
    }

    c = strip(c, x, z, patch, fine);

    if (h < sea_level + 1.55) {
        // The wash reaches farther up a sheltered beach than up bare limestone.
        // Keep the sand line below the 1.6 m start of ground cover.
        const tide = h - sea_level;
        const rock = @max(tr.smooth(0.30, 0.62, slope), rough);
        const wash = tide + patch * 0.76 + fine * 0.42 + clump * 0.19 + rock * 0.38;
        const damp = (1 - tr.smooth(0.12, 1.13, wash)) * (1 - tr.smooth(1.2, 1.55, tide));
        const wrack = (1 - tr.smooth(0.04, 0.24, @abs(wash - 0.82))) * tr.smooth(-0.05, 0.14, fine + clump);
        c = mix3(c, mix3(paint.wet, paint.wet_rock, rock), damp);
        c = mix3(c, paint.wrack, wrack * (1 - rock) * 0.54);
        c = mix3(c, paint.bed, tr.smooth(0.6, 4, sea_level - h));
        c = mix3(c, paint.deep, tr.smooth(0.05, 0.13, patch + fine * 0.3) * tr.smooth(1.5, 4, sea_level - h) * 0.75);
        c = mix3(c, paint.deep, tr.smooth(9, 34, sea_level - h));
    }

    // Grass and pebbles use the same paint field. Keep wear on neutral paving
    // so the colour transition to soil still selects the same ground cover.
    var k = 1 + fine * 0.22 + patch * 0.16;
    if (wear != 1 and @min(c[0], c[1], c[2]) > 0.87 * @max(c[0], c[1], c[2])) k *= wear;

    const base = api.shade(c, k);
    // South-facing pasture dries in ribbons between the shaded groves.
    // Keep the grass classification used by the turf and pebble batches.
    const r: f32 = @floatFromInt(base[0]);
    const g: f32 = @floatFromInt(base[1]);
    const b: f32 = @floatFromInt(base[2]);
    if (h < sea_level + 1.6 or g < r * 1.13 or b >= g * 0.78) return base;
    const sun = tr.smooth(-0.24, 0.32, dz * 0.15 - dx * 0.09 + broad + fine * 0.35);
    const drying = sun * tr.smooth(-0.16, 0.09, patch - clump * 0.74);
    const pasture = [3]f32{ @min(0.88 * g, r + drying * g * 0.03), g, b };
    const tint = api.shade(pasture, 0.95 + 0.05 * drying + 0.04 * sun);
    return if (@as(f32, @floatFromInt(tint[1])) > @as(f32, @floatFromInt(tint[0])) * 1.1) tint else base;
}

test {
    _ = land;
    _ = roads_map;
    _ = places_map;
}

test "battle island keeps its spots on ground and in deep water" {
    const previous = tr.current;
    defer {
        tr.current = previous;
        tr.configure();
    }

    tr.current = .battle_island;
    tr.configure();

    for (places) |p| try std.testing.expect(onLand(p.x, p.z));

    for (final_zones) |f| {
        try std.testing.expect(onLand(f[0], f[1]));
        try std.testing.expect(walkable(f[0], f[1]));
    }

    for (ships) |s| {
        for ([_][2]f32{ .{ 0, 0 }, .{ 40, 0 }, .{ -40, 0 } }) |o| {
            const x = s.x + @sin(s.yaw) * o[0];
            const z = s.z + @cos(s.yaw) * o[0];

            std.testing.expect(depth(x, z) >= 12) catch |err| {
                std.debug.print("ship {d:.0},{d:.0} depth {d:.1}\n", .{ x, z, depth(x, z) });

                return err;
            };
        }
    }

    for (jets) |j| try std.testing.expectApproxEqAbs(runway.y, height(j.x, j.z), 0.05);

    for (trucks) |t| try std.testing.expect(walkable(t.x, t.z));
}

test "battle island runway is flat and the edge of play is deep sea" {
    land.prepare();

    var t: f32 = -runway.length / 2;

    while (t <= runway.length / 2) : (t += 7) {
        for ([_]f32{ -runway.width / 2, 0, runway.width / 2 }) |s| try std.testing.expectApproxEqAbs(runway.y, height(runway.x + t, runway.z + s), 0.02);
    }

    var a: f32 = -half + 4;

    while (a < half - 4) : (a += 60) {
        for ([_][2]f32{ .{ a, half - 8 }, .{ a, -half + 8 }, .{ half - 8, a }, .{ -half + 8, a }, .{ a, play }, .{ -play, a } }) |p| {
            try std.testing.expect(depth(p[0], p[1]) > 30);
        }
    }
}

test "battle island roads are dry, gentle and join up" {
    land.prepare();

    for (roads_map.roads) |*road| {
        const pts = road.points();

        try std.testing.expect(pts.len > 8);

        for (pts[1..], pts[0 .. pts.len - 1]) |p, q| {
            const run = @sqrt((p.x - q.x) * (p.x - q.x) + (p.z - q.z) * (p.z - q.z));

            try std.testing.expect(p.y > sea_level + 1);
            std.testing.expect(@abs(p.y - q.y) <= run * 0.14) catch |err| {
                std.debug.print("{s} grade {d:.2} at {d:.0},{d:.0}\n", .{ road.name, @abs(p.y - q.y) / run, p.x, p.z });

                return err;
            };
            std.testing.expect(@abs(height(p.x, p.z) - p.y) < 0.9) catch |err| {
                std.debug.print("{s} ground {d:.2} road {d:.2} at {d:.0},{d:.0}\n", .{ road.name, height(p.x, p.z), p.y, p.x, p.z });

                return err;
            };
        }
    }
}
