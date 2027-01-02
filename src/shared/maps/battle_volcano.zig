const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_volcano_land.zig");
const look = @import("battle_volcano_look.zig");
const maps = @import("battle_maps.zig");
const places_map = @import("battle_volcano_places.zig");
pub const roads_map = @import("battle_volcano_roads.zig");
pub const lava = @import("battle_volcano_lava.zig");

const tr = api.terrain;
const Rgb = api.Rgb;
const mix3 = api.mix3;
const smooth = tr.smooth;
const lerp = std.math.lerp;

pub const landscape = land;
pub const sea_level = land.sea_level;
pub const half = land.half;
pub const play = land.play;
pub const paint_half: f32 = 1152;
pub const height = land.height;
pub const fingerprint = land.fingerprint;
pub const waterLevel = land.waterLevel;
pub const lakes = land.lakes;
pub const places = places_map.places;
pub const runway = places_map.runway;
pub const jets = places_map.jets;
pub const ships = places_map.ships;
pub const trucks = places_map.trucks;
pub const final_zones = places_map.final_zones;
pub const roads = roads_map.roads;
pub const loot = places_map.loot;
pub const cars = places_map.cars;

const shelf = "#define SLOPE_TILES\n#define PAVE_SCALE 2.1\n#define ISLAND_SWELL\n#define SHELF 400.0\n#define SEA_CLEAR 0.42\n#define SEA_PAINT\n#define SHELF_TINT(clear, blue) mix(clear, blue, smoothstep(9.0, 46.0, off + 5.0 * sa) * (1.0 - step(2.0, worldPos.y)))\n";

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
    .trees = &@import("battle_volcano_plants.zig").trees,
    .loot = loot,
    .cars = cars,
    .height = land.height,
    .ground = ground,
    .wooded = land.forest,
    .paved = land.paved,
    .roadGap = roads_map.distance,
    .roadNear = roads_map.near,
    .waterLevel = land.waterLevel,
    .lakes = &land.lakes,
    .look = .{
        .like = .islands,
        .ground = .{
            .look = .{ 1.0 / 11.0, 1.0 / 2.1, 0.09, 0.12 },
            .normal = .{ 1, 1, 0, 0.45 },
            .pave = .{ 0.085, 0.125, 0, 0 },
            .grass_contrast = 0.8,
        },
        .noon = .{ .sun = 1.42, .sky = 1.5, .ground = 1.4, .grey = 0.68 },
        .turf = .{
            .straw = .{ .low = .{ 92, 90, 76 }, .high = .{ 176, 172, 142 } },
            .blade = .{ .low = .{ 98, 104, 88 }, .high = .{ 144, 146, 120 } },
            .herb = .{ .low = .{ 66, 74, 62 }, .high = .{ 130, 134, 112 } },
            .daisies = true,
            .cinders = true,
            .fern = .{ .low = .{ 63, 79, 49 }, .high = .{ 134, 158, 105 } },
            .pebble = .{ 0.5, 0.5, 0.54 },
        },
        .tree_reach = 345,
        .depth = .{ 0.44, 90, 0.07 },
        .haze = 0.00054,
        .sea = .{
            .noon = shelf ++ "#define OPEN_SEA\n#define SEA_BROAD (p + 7.0 * sin(p.yx * 0.023))\n#define SEA_A (SEA_BROAD * vec2(0.061, 0.094) + t * vec2(0.017, 0.003))\n#define SEA_B (vec2(dot(SEA_BROAD, vec2(0.6, 0.8)), dot(SEA_BROAD, vec2(-0.8, 0.6))) * vec2(0.31, 0.19) + t * vec2(0.036, -0.005))\n#define WIDE_SEA 330.0\n#define SEA_SKY mix(sky * vec3(0.58, 0.76, 0.94) * (0.9 + 0.4 * sb), vec3(0.135, 0.275, 0.400) * (1.0 + 0.24 * sa), FARSEA)\n#define SEA_DEEP SHELF_TINT(seaPaint * (0.9 + 0.35 * sa) + vec3(0.05, 0.10, 0.09) * mix(SEA_NET, 0.3, FARSEA) * smoothstep(26.0, 8.0, off), vec3(0.052, 0.165, 0.262) * mix(vec3(0.75, 0.74, 0.82) + vec3(0.3, 0.34, 0.3) * smoothstep(-0.6, 0.6, sb + 0.4 * sa), vec3(1.0), FARSEA))\n",
            .dim = shelf ++ "#define SEA_GLITTER\n#define SEA_DEEP SHELF_TINT(seaPaint * 0.72, vec3(0.022, 0.13, 0.24))\n",
            .shoal = .{ 0.05, 0.28, 0.32 },
            .abyss = .{ 0.012, 0.09, 0.17 },
            .air = maps.seaAir,
        },
    },
};

fn footing(x: f32, z: f32) api.Footing {
    for (@import("battle_volcano_sites.zig").decks()) |d| {
        if (@abs(z - d.z) < d.half and x > d.x0 and x < d.x1) return .{ .deck = d.y };
    }

    return if (lava.away(x, z) < 1.4 or land.waterLevel(x, z) > land.height(x, z) + 0.7) .shut else .ground;
}

const garage = blk: {
    var all: [@import("../vehicle.zig").count]u8 = undefined;

    for (&all, 0..) |*slot, i| slot.* = i;

    break :blk all;
};

pub const def: api.Def = .{
    .name = "Battle Volcano",
    .mode = .battle,
    .ready = true,
    .note = "A living volcano rising from the sea",
    .tint = .{ 196, 92, 48 },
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
    .footing = footing,
    .sea = .{ .level = sea_level, .offshore = land.offshore, .open = true },
    .layers = true,
    .uv_scale = 64,
    .street_contrast = 1.2,
    .build = places_map.build,
    .props = look.kit,
    .spots = places_map.setSpots,
    .runway = .{ runway.x, runway.z, runway.length / 2, runway.width / 2 },
    .aircraft = true,
    .palette = look.palette,
    .backdrop = look.backdrop,
    .grip = 0.84,
    .scatter = look.scatter,
};

fn water(x: f32, z: f32) bool {
    return land.height(x, z) < land.waterLevel(x, z);
}

fn flat(x: f32, z: f32) f32 {
    return @max(land.padMask(x, z), 1 - smooth(roads_map.half_width, roads_map.half_width + 6, roads_map.distance(x, z)));
}

fn hypot(x: f32, z: f32) f32 {
    return @sqrt(x * x + z * z);
}

const Noise = struct { broad: f32, patch: f32, fine: f32 };

fn rockface(x: f32, z: f32, h: f32, n: Noise) [3]f32 {
    const paint = look.paint;
    const k = (h + n.broad * 26 + n.fine * 7) / 5.2;
    const i: i32 = @intFromFloat(@floor(k));
    const f = k - @floor(k);
    const count: i32 = paint.strata.len;
    const south = smooth(-560, -420, z + n.broad * 120);
    const a = mix3(paint.strata[@intCast(@mod(i, count))], paint.dusk[@intCast(@mod(i, count))], south);
    const c = mix3(paint.strata[@intCast(@mod(i + 1, count))], paint.dusk[@intCast(@mod(i + 1, count))], south);
    const layered = smooth(-0.05, 0.12, tr.fbm(x * 0.004 + 9, z * 0.004 + 3) - 0.47);
    const dark = mix3(paint.basalt, paint.cinder, smooth(-0.15, 0.2, n.patch));

    return mix3(dark, mix3(a, c, smooth(0.7, 1, f)), 0.25 + 0.6 * layered);
}

fn conePaint(x: f32, z: f32, r: f32, h: f32, slope: f32, n: Noise) [3]f32 {
    const paint = look.paint;
    const spur = land.ravine(x, z);
    const gully = 1 - smooth(0.05, 0.42, spur + n.fine * 0.5);
    var c = mix3(paint.basalt, paint.cinder, smooth(-0.12, 0.14, n.patch + n.fine * 0.4));

    c = mix3(c, paint.ash, gully * smooth(110, 200, r) * (1 - smooth(420, 640, r)) * (1 - 0.75 * smooth(0.45, 0.9, slope)) * 0.62);
    c = mix3(c, paint.rust, smooth(0.0, 0.22, n.broad + n.patch * 0.7 + 0.24 * (1 - smooth(110, 260, r))) * (1 - smooth(230, 430, r)) * (1 - 0.8 * smooth(0.5, 0.95, slope + n.fine * 0.6)) * 0.6);
    c = mix3(c, paint.ochre, smooth(0.10, 0.24, n.patch + n.fine * 0.5) * (1 - smooth(110, 180, r)) * 0.55);

    c = mix3(c, paint.sulphur, smooth(0.02, 0.18, n.fine + n.patch * 0.6) * (1 - smooth(112, 168, r)) * smooth(60, 92, r) * 0.62);
    c = mix3(c, paint.ash, smooth(0.08, 0.2, n.fine + n.patch * 0.4) * 0.25 * smooth(20, 120, h));

    const scar = smooth(0.02, 0.16, n.patch - n.fine * 0.6);

    return mix3(c, paint.ash, scar * smooth(0.45, 0.9, slope) * 0.42);
}

fn terraces(x: f32, z: f32, slope: f32, n: Noise) [3]f32 {
    const paint = look.paint;
    const row = 0.5 + 0.5 * @sin(land.teaRow(x, z) * std.math.tau / 5.4);
    const c = mix3(paint.furrow, mix3(paint.tea, paint.lush, smooth(-0.05, 0.2, n.broad)), smooth(0.20, 0.55, row + n.fine * 0.5));

    return mix3(c, paint.bank, smooth(0.52, 0.72, slope + n.fine * 0.3) * 0.8);
}

fn mineral(base: [3]f32, x: f32, z: f32, n: Noise) [3]f32 {
    const paint = look.paint;
    var c = base;
    const vents = [_][3]f32{ .{ 300, -92, 96 }, .{ 246, -150, 44 }, .{ 372, -44, 34 } };

    for (vents) |v| {
        const q = hypot(x - v[0], z - v[1]) / v[2] + n.patch * 1.2 + n.fine * 0.8;
        const on = 1 - smooth(0.55, 1.0, q);

        if (on <= 0) continue;

        const hot = mix3(paint.clay, paint.sulphur, smooth(-0.10, 0.10, n.fine + n.patch * 0.5));

        c = mix3(c, mix3(hot, paint.lemon, smooth(0.10, 0.22, n.fine) * 0.8), on * 0.92);
    }

    const steam = 1 - smooth(0.6, 1.0, hypot((x + 560) / 128, (z + 560) / 108) + n.patch * 1.1 + n.fine * 0.5);

    if (steam > 0) {
        c = mix3(c, mix3(paint.ash, paint.rust, smooth(0.04, 0.2, n.patch + n.fine)), steam * 0.8);
        c = mix3(c, paint.sinter, smooth(0.12, 0.24, n.fine - n.patch * 0.4) * steam * 0.45);
    }

    return c;
}

fn springs(base: [3]f32, x: f32, z: f32, n: Noise) [3]f32 {
    if (x < 420 or x > 740 or z < 370 or z > 690) return base;

    const paint = look.paint;
    var gap: f32 = 1000;
    var nearest = land.pools[0];

    for (land.pools) |p| {
        const g = land.poolEdge(p, x, z);

        if (g < gap) {
            gap = g;
            nearest = p;
        }
    }

    const down = 1 - smooth(-10, 60, (x - nearest.x) * 0.66 + (z - nearest.z) * 0.75);
    const spill = gap * lerp(0.42, 1, down) + n.patch * 60 + n.fine * 14;
    var c = mix3(base, paint.sinter, 1 - smooth(6, 30, spill));

    c = mix3(c, paint.rind, (1 - smooth(1, 12, spill)) * smooth(-0.14, 0.10, n.fine + n.patch * 0.4) * 0.9);

    if (gap > 0) return mix3(c, paint.sinter, (1 - smooth(0, 3, gap)) * 0.5);

    const t = -gap / nearest.r;

    c = mix3(paint.algae, paint.halo, smooth(0.08, 0.30, t + n.fine * 0.2));

    return mix3(c, paint.eye, smooth(0.34, 0.72, t + n.fine * 0.2));
}

fn strip(base: [3]f32, x: f32, z: f32, patch: f32, fine: f32) [3]f32 {
    const paint = look.paint;
    const run = land.runway_pad;
    const hx = run.hx - 12;
    const wide: f32 = 22;
    const along = x - run.x;
    const across = @abs(z - run.z);
    const past = @max(@abs(along) - hx, across - wide);
    const apron = @max(@abs(x - land.apron_pad.x) - 150, @abs(z - land.apron_pad.z) - 44);
    const link = @max(@min(@abs(x + 40) - 9, @abs(x - 160) - 9), @abs(z + 846) - 14);
    var c = mix3(base, paint.yard, (1 - smooth(-1, 2, @min(apron, link) + fine * 4)) * (0.88 + patch));

    if (past > 3) return c;

    c = mix3(c, mix3(paint.asphalt, paint.worn, std.math.clamp(0.5 + patch * 1.8, 0, 1)), 1 - smooth(-0.8, 0.8, past + fine * 2));

    const grit = tr.fbm(x * 0.44 - 13, z * 0.72) - 0.47;
    if (past < -0.8) {
        const shoulder = 1 - smooth(0.4, 4, -past + grit * 2.6);
        const repair = smooth(0.08, 0.23, patch + grit * 0.56);
        c = mix3(c, paint.cinder, 0.38 * repair);
        c = mix3(c, paint.ash, shoulder * (0.52 + grit));
    }
    const from_end = hx - @abs(along);

    // Main gear deposits rubber in two broken bands past the threshold bars.
    if (across < 8 and from_end > 34) {
        const landing = smooth(34, 72, from_end) * (1 - smooth(110, 266, from_end));
        const tread = @abs(across - 3.1 + patch * 1.6 + fine * 0.7);
        const marks = (1 - smooth(0.36, 2.9, tread)) * (0.14 + 0.30 * smooth(-0.16, 0.18, fine + patch));

        c = mix3(c, .{ 72, 71, 70 }, landing * marks);
    }

    return c;
}

fn daylit(c: [3]f32) [3]f32 {
    return .{ @min(c[0] * 1.38, 230), @min(c[1] * 1.30, 230), @min(c[2] * 1.22, 230) };
}

fn footpath(x: f32, z: f32) f32 {
    if (x < 600 or x > 860 or z < -640 or z > -470) return 100;

    const via = [_][2]f32{ .{ 634, -520 }, .{ 668, -546 }, .{ 706, -540 }, .{ 736, -522 }, .{ 758, -520 }, .{ 762, -512 }, .{ 754, -502 }, .{ 747, -493 }, .{ 746, -488 }, .{ 743, -484 }, .{ 744, -479 } };
    var best: f32 = 100;

    for (via[0 .. via.len - 1], via[1..]) |a, b| {
        const dx = b[0] - a[0];
        const dz = b[1] - a[1];
        const t = std.math.clamp(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1);

        best = @min(best, hypot(a[0] + dx * t - x, a[1] + dz * t - z));
    }

    return best;
}

fn hardstand(x: f32, z: f32) bool {
    const run = land.runway_pad;
    const pad = land.apron_pad;

    return @max(@abs(x - run.x) - run.hx + 12, @abs(z - run.z) - 22) < 2 or @max(@abs(x - pad.x) - 150, @abs(z - pad.z) - 44) < 2 or @max(@min(@abs(x + 40) - 9, @abs(x - 160) - 9), @abs(z + 846) - 14) < 2;
}

fn underwater(base: [3]f32, x: f32, z: f32, h: f32, n: Noise) [3]f32 {
    const paint = look.paint;
    const down = -h;

    // The shelf alternates between submerged basalt and pale suspended sediment.
    const silt = smooth(-0.13, 0.16, n.broad + n.patch * 0.65 + n.fine * 0.26);
    const shallows = mix3(paint.reef, paint.shoal, 0.28 + 0.72 * silt);
    var tint = mix3(shallows, paint.reef, smooth(1.1, 6.5, down + n.patch * 4));

    tint = mix3(tint, paint.deep, smooth(7, 26, down + n.patch * 5));

    const boil = @min(hypot(x - 262, z - 905), hypot(x - 48, z - 900) + 26);

    tint = mix3(tint, mix3(paint.halo, paint.sinter, 0.2), (1 - smooth(20, 120, boil + n.patch * 60)) * 0.55);
    tint = mix3(tint, paint.halo, (1 - smooth(90, 170, hypot(x - land.cove.x, z - land.cove.z))) * 0.12);

    return mix3(base, tint, smooth(0.15, 1.65, down));
}

// The turf bake reads saturation from quantized RGB. Weather only exposed
// stone and keep its pigment inside the same band, including after rounding.
fn isStone(rgb: Rgb) bool {
    const low: u16 = @min(rgb[0], rgb[1], rgb[2]);
    const high: u16 = @max(rgb[0], rgb[1], rgb[2]);

    return low * 100 > high * 83;
}

fn weatherRock(base: Rgb, x: f32, z: f32, h: f32, slope: f32, n: Noise, heat: f32, exposure: f32) Rgb {
    if (exposure <= 0 or !isStone(base)) return base;

    // Keep pale sinter, cultivated ground and painted surfaces clean.
    const original = [3]f32{ @floatFromInt(base[0]), @floatFromInt(base[1]), @floatFromInt(base[2]) };
    const amount = exposure * (1 - smooth(101, 148, @max(original[0], original[1], original[2])));

    if (amount <= 0) return base;

    // Read a wider footprint than the slope sample. Concave runoff channels
    // stay damp while exposed spurs collect fine, wind-blown ash.
    const reach: f32 = 13;
    const rim = land.height(x - reach, z) + land.height(x + reach, z) +
        land.height(x, z - reach) + land.height(x, z + reach);
    const relief = (h - rim * 0.25) / (1 + slope) * (1 - 0.92 * smooth(0.38, 0.8, slope));
    const channel = smooth(0.10, 2.1, -relief + n.fine * 1.4);
    const spur = smooth(0.16, 2.4, relief + n.patch * 1.5);
    const dust = smooth(-0.12, 0.2, n.broad * 0.6 + n.patch + n.fine * 0.65);
    var c = mix3(original, look.paint.scoria, channel * 0.52);

    c = mix3(c, look.paint.tuff, spur * (0.16 + 0.36 * dust));

    if (heat > 0) {
        const clinker = smooth(0.68, 0.98, heat - n.fine * 0.18);
        const ash = smooth(0.10, 0.56, heat) * (1 - clinker) * dust;

        c = mix3(c, look.paint.tuff, ash * 0.46);
        c = mix3(c, look.paint.scoria, clinker * (0.28 + 0.44 * dust));
    }

    // Thin iron-stained beds follow the exposed scarp. Let the dark layers
    // reappear through broken ash and clinker along the lava margin.
    const strata = @abs(@mod(h * 0.38 + n.broad * 3.9 + n.patch * 1.8 + n.fine * 0.85, 1) - 0.5);
    const seam = (1 - smooth(0.015, 0.145, strata)) * smooth(0.12, 0.74, slope);
    const oxide = smooth(-0.08, 0.16, n.patch - n.fine + 0.5 * n.broad);
    c = mix3(c, .{ 76, 68, 65 }, seam * oxide * 0.62);
    const result = api.shade(mix3(original, c, amount), 1 + (n.fine * 0.54 + n.patch * 0.24 - seam * 0.19) * amount);

    return if (isStone(result)) result else base;
}

fn bridgeRamp(x: f32, z: f32) f32 {
    const west = @max(84 - x, x - 102, 0);
    const east = @max(150 - x, x - 168, 0);

    return hypot(@min(west, east), z - 440);
}

fn warmAsh(rgb: Rgb) Rgb {
    const r: f32 = @floatFromInt(rgb[0]);
    const g: f32 = @floatFromInt(rgb[1]);
    const b: f32 = @floatFromInt(rgb[2]);
    const lum = r * 0.3 + g * 0.59 + b * 0.11;
    const warm = smooth(58, 65, lum) * (1 - smooth(112, 134, lum));
    const high = @max(r, g, b);

    if (warm <= 0 or @min(r, g, b) < high * 0.88) return rgb;

    return api.shade(mix3(.{ r, g, b }, .{ high, @min(g, high * 0.945), high * 0.88 }, warm), 1);
}

pub fn ground(x: f32, z: f32) Rgb {
    const c = painted(x, z);
    const r: f32 = @floatFromInt(c[0]);
    const g: f32 = @floatFromInt(c[1]);
    const b: f32 = @floatFromInt(c[2]);

    if (g < r * 1.04 or b > g * 0.84) return c;

    const leafy = smooth(1.04, 1.16, g / @max(r, 1));
    const cool = [3]f32{ @min(r, 0.84 * g) * 0.86, g * 0.86, b * 0.98 };

    return api.shade(mix3(.{ r, g, b }, cool, leafy), 1);
}

fn painted(x: f32, z: f32) Rgb {
    const h = land.height(x, z);
    const e: f32 = 3;
    const dx = land.height(x + e, z) - land.height(x - e, z);
    const dz = land.height(x, z + e) - land.height(x, z - e);
    const slope = hypot(dx, dz) / (2 * e);
    const lift = smooth(0.35, 0.9, slope) * h;
    const u = x + lift * 0.74;
    const v = z + lift * 0.83;
    const n: Noise = .{
        .broad = tr.fbm(x * 0.006 + 71, z * 0.006 - 23) - 0.47,
        .patch = tr.fbm(u * 0.0243 - v * 0.0139 - 9, v * 0.0243 + u * 0.0139 + 41) - 0.47,
        .fine = tr.fbm(u * 0.0508 + v * 0.0366 + 5, v * 0.0508 - u * 0.0366 + 2) - 0.47,
    };
    const paint = look.paint;

    if (h < -12) return api.shade(underwater(paint.wet, x, z, h, n), 1 + n.fine * 0.12);

    const r = hypot(x - land.cone.x, z - land.cone.z);
    const green = land.lush(x, z);
    var c = conePaint(x, z, r, h, slope, n);
    const torn = if (green > 0.01 and green < 0.95) (tr.fbm(x * 0.21 + 14, z * 0.21 - 6) - 0.47) * 1.1 else 0;
    const mossy = smooth(0.14, 0.38, green + n.patch * 0.8 + n.fine * 0.5 + torn);
    const rich = smooth(0.42, 0.85, green + n.patch * 0.6 + n.fine * 0.25 + torn * 0.5);

    c = mix3(c, paint.moss, @max(mossy, land.shoulders(x, z)) * 0.9);
    c = mix3(c, mix3(paint.lush, paint.moss, smooth(-0.02, 0.2, n.broad + n.patch * 0.6) * 0.6), rich);
    c = mix3(c, paint.soil, smooth(0.17, 0.27, n.patch * 0.7 + n.fine * 0.7) * 0.5 * rich);
    c = mix3(c, paint.wood, land.forest(x, z) * 0.85);

    const old = land.oldLava(x, z);

    if (old > 0) {
        const rope = 0.5 + 0.5 * @sin(h * 5.2 + n.fine * 16 + n.patch * 22);
        const crust = mix3(paint.wet, mix3(paint.basalt, paint.cinder, 0.5 + n.patch), 0.55 + 0.45 * rope);

        c = mix3(c, mix3(crust, paint.moss, smooth(0.16, 0.28, n.patch + n.fine * 0.6) * 0.55), old * 0.97);
    }

    const fallen = land.ashfall(x, z);

    if (fallen > 0) {
        const streak = tr.fbm((x * 0.94 + z * 0.34) * 0.011 + 3, (z * 0.94 - x * 0.34) * 0.085 + 8) - 0.47;
        const ash = mix3(paint.basalt, mix3(paint.cinder, paint.ash, 0.55), smooth(-0.14, 0.16, streak + n.fine * 0.35));

        c = mix3(c, ash, fallen * 0.85 * (1 - smooth(26, 60, h)));
    }

    const tea = land.tea(x, z);

    if (tea > 0) c = mix3(c, terraces(x, z, slope, n), smooth(0.1, 0.5, tea));

    c = mineral(c, x, z, n);

    const steep = smooth(0.66, 1.0, slope + n.fine * 0.5 + n.patch * 0.3);

    c = mix3(c, daylit(rockface(x, z, h, n)), steep * (1 - 0.65 * smooth(60, 160, h)));
    c = mix3(c, paint.scoria, steep * (1 - smooth(34, 62, h)) * smooth(-620, -560, z) * 0.74);
    const track = footpath(x, z);

    if (track < 2.5 and slope < 0.62) {
        const dust = mix3(paint.clay, paint.sinter, 0.18 + 0.32 * n.patch);
        const path = (1 - smooth(0.26, 1.02, track + n.fine * 1.3)) * (1 - smooth(0.36, 0.62, slope));
        c = mix3(c, dust, path);
    }

    const beach = (1 - smooth(2.6, 4.8, h + n.patch * 3 + n.fine * 1.4)) * (1 - smooth(0.42, 0.62, slope)) * smooth(44, 64, std.math.hypot(x - 325, z - 965));

    c = mix3(c, mix3(paint.basalt, paint.scoria, smooth(0.04, 0.16, n.patch + n.fine * 0.5) * 0.45), 1 - smooth(40, 56, std.math.hypot(x - 325, z - 965)));

    c = mix3(c, mix3(paint.sand, paint.drift, smooth(0.02, 0.24, n.patch + n.fine * 0.7) * 0.7), beach);

    if (beach > 0 and h > 0) {
        const swash = 0.5 + 0.5 * @sin(land.inland(x, z) * 1.25 + n.fine * 10 + n.patch * 16);

        c = mix3(c, paint.ash, beach * smooth(0.55, 0.95, swash) * smooth(1.4, 2.4, h) * 0.42);
        c = mix3(c, paint.rust, beach * smooth(0.10, 0.2, n.fine - n.patch * 0.5) * 0.5);
    }

    if (h < 4 and land.waterLevel(x, z) == 0) {
        const tide = h + n.patch * 2.2 + n.fine * 0.8;
        const wrack = smooth(1.5, 1.9, tide) * (1 - smooth(1.9, 2.5, tide));

        c = mix3(c, paint.ash, wrack * smooth(-0.06, 0.12, n.fine) * 0.4);
        c = mix3(c, paint.wet, (1 - smooth(0.7, 1.7, tide)) * 0.9 + smooth(0.7, 1.7, tide) * (1 - smooth(1.7, 2.7, tide)) * 0.34);
    }

    const settled = land.town(x, z);

    if (settled > 0) {
        const s = land.seaward(x, z);
        const stone = mix3(mix3(paint.paving, paint.clay, 0.12 + n.patch * 0.7), mix3(paint.basalt, paint.paving, 0.4 + n.fine), smooth(0.3, 0.62, slope));
        const garden = smooth(0.05, 0.13, n.patch + n.fine * 0.25);

        c = mix3(c, stone, settled * smooth(-2, 3, s) * (0.96 - 0.6 * garden));
    }

    const ramp = bridgeRamp(x, z);
    const road = @min(roads_map.distance(x, z), ramp);
    const bend = roads_map.half_width;

    c = mix3(c, paint.track, 1 - smooth(bend - 0.4, bend + 2.2 + n.fine * 3, road));

    if (road < bend + 1 and (ramp < bend + 1 or roads_map.pavedAt(x, z))) {
        const seat = @abs(@abs(road - 1.0) - 0.9);
        const tar = mix3(paint.asphalt, paint.worn, std.math.clamp(0.35 + n.patch * 1.6 - seat * 0.25, 0, 1));

        c = mix3(c, tar, 1 - smooth(bend - 1.1 + n.fine, bend - 0.1 + n.fine, road));
    }

    c = mix3(c, paint.yard, land.paved(x, z));
    c = strip(c, x, z, n.patch, n.fine);
    c = springs(c, x, z, n);

    const lake = hypot(x - land.crater.x, z - land.crater.z);

    if (lake < land.crater.ring and h < land.crater.y + 1.6) {
        const down = land.crater.y - h;

        c = mix3(c, paint.sinter, (1 - smooth(-1.2, 0.4, @abs(down))) * 0.6);
        c = mix3(c, mix3(paint.lagoon, paint.basin, smooth(2.5, 12, down + n.patch * 4)), smooth(0, 1.2, down));
    }

    const heat = land.lava.heat(x, z);

    if (heat > 0) {
        const gap = land.lava.away(x, z);
        const laid = 1 - smooth(bend - 1.1 + n.fine, bend - 0.1 + n.fine, ramp);
        const rope = 0.5 + 0.5 * @sin(gap * 1.15 + n.fine * 13 + n.patch * 9);
        const crust = mix3(paint.wet, mix3(paint.basalt, paint.ash, smooth(-0.06, 0.16, n.fine)), 0.4 + 0.6 * rope);

        c = mix3(c, crust, smooth(0, 0.6, heat) * 0.85 * (1 - laid));
        c = mix3(c, paint.rust, (1 - laid) * smooth(2, 5, gap) * (1 - smooth(8, 17, gap)) * smooth(-0.02, 0.2, n.patch + n.fine * 0.6) * 0.42);
        const bank = 1 - smooth(0.6, 6.3, @abs(gap - 0.55 + n.fine * 4.1));
        c = mix3(c, paint.scoria, bank * (0.5 + 0.32 * rope));
        c = mix3(c, paint.ember, heat * heat * heat * heat * 0.064 * (1 - bank * 0.64));
    }

    if (h < 0.5 and land.waterLevel(x, z) == 0) {
        c = mix3(c, paint.wet, 1 - smooth(-0.1, 0.5, h));
        c = underwater(c, x, z, h, n);
    }

    const base = api.shade(c, 1 + n.fine * 0.24 + n.patch * 0.16);
    const rock = @max(smooth(0.04, 0.24, slope), smooth(0, 0.3, heat), old * 0.75, fallen * 0.72);
    const exposure = if (hardstand(x, z)) 0 else rock * (1 - settled) * smooth(0, 1.8, h) * smooth(bend, bend + 4, road);

    const stone = weatherRock(base, x, z, h, slope, n, heat, exposure);

    if (road < bend or settled > 0 or hardstand(x, z) or land.paved(x, z) > 0) return stone;

    return warmAsh(stone);
}

test {
    _ = land;
}

test "battle volcano keeps its spots on ground and in deep water" {
    const previous = tr.current;

    defer {
        tr.current = previous;
        tr.configure();
    }

    tr.current = .battle_volcano;
    tr.configure();

    for (places) |p| try std.testing.expect(!water(p.x, p.z) and !lava.burning(p.x, height(p.x, p.z), p.z));

    for (final_zones) |f| try std.testing.expect(!water(f[0], f[1]) and lava.away(f[0], f[1]) > 5);

    for (trucks) |t| try std.testing.expect(!water(t.x, t.z) and lava.away(t.x, t.z) > 5);

    for (jets) |j| try std.testing.expectApproxEqAbs(runway.y, height(j.x, j.z), 0.05);

    for (ships) |s| {
        for ([_]f32{ -40, 0, 40 }) |o| {
            const x = s.x + @sin(s.yaw) * o;
            const z = s.z + @cos(s.yaw) * o;

            std.testing.expect(height(x, z) <= sea_level - 12) catch |err| {
                std.debug.print("ship {d:.0},{d:.0} ground {d:.1}\n", .{ x, z, height(x, z) });

                return err;
            };
        }
    }
}

test "battle volcano parks every car and bike beside a road, clear of lava and water" {
    const world = @import("../world.zig");
    const previous = tr.current;
    const gpa = std.heap.page_allocator;

    defer {
        tr.current = previous;
        tr.configure();
        world.reset(gpa);
    }

    tr.current = .battle_volcano;
    tr.configure();
    world.reset(gpa);
    world.build(gpa);

    const bays = @import("battle_volcano_bays.zig").all();

    std.debug.print("bays {d}, vehicle spots {d}\n", .{ bays.len, world.vehicle_spots.len });

    for (bays) |b| {
        std.debug.print("bay {d:.0},{d:.0} up {d:.1}\n", .{ b.pos.x, b.pos.z, b.pos.y });

        try std.testing.expect(!water(b.pos.x, b.pos.z) and lava.away(b.pos.x, b.pos.z) > 12);
        try std.testing.expect(roads_map.distance(b.pos.x, b.pos.z) > roads_map.half_width);
    }

    try std.testing.expect(bays.len >= @import("../vehicle.zig").count);
}

test "battle volcano runway is flat and the edge of play is deep sea" {
    land.prepare();

    var t: f32 = -runway.length / 2;

    while (t <= runway.length / 2) : (t += 7) {
        for ([_]f32{ -runway.width / 2, 0, runway.width / 2 }) |s| try std.testing.expectApproxEqAbs(runway.y, height(runway.x + t, runway.z + s), 0.02);
    }

    var a: f32 = -half + 4;

    while (a < half - 4) : (a += 60) {
        for ([_][2]f32{ .{ a, half - 8 }, .{ a, -half + 8 }, .{ half - 8, a }, .{ -half + 8, a }, .{ a, play }, .{ -play, a } }) |p| {
            try std.testing.expect(height(p[0], p[1]) < sea_level - 30);
        }
    }
}

test "battle volcano roads are dry, gentle and clear of lava" {
    land.prepare();

    for (roads_map.roads) |*road| {
        const pts = road.points();

        try std.testing.expect(pts.len > 8);

        for (pts[1..], pts[0 .. pts.len - 1]) |p, q| {
            const run = hypot(p.x - q.x, p.z - q.z);
            const deck = footing(p.x, p.z) == .deck;

            errdefer std.debug.print("{s} at {d:.0},{d:.0}: grade {d:.2}, road {d:.1}, ground {d:.1}, lava {d:.1}\n", .{ road.name, p.x, p.z, @abs(p.y - q.y) / run, p.y, height(p.x, p.z), lava.away(p.x, p.z) });

            try std.testing.expect(p.y > sea_level + 1);
            try std.testing.expect(@abs(p.y - q.y) <= run * 0.24);

            if (deck) continue;

            try std.testing.expect(@abs(height(p.x, p.z) - p.y) < 0.9);
            try std.testing.expect(lava.away(p.x, p.z) > 3);
        }
    }
}

test "bots can walk between the places and never step into lava" {
    const movement = @import("../movement.zig");
    const routes = @import("../routes.zig");
    const world = @import("../world.zig");
    const previous = tr.current;
    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer {
        routes.reset();
        world.reset(arena.allocator());
        tr.current = previous;
        tr.configure();
        arena.deinit();
    }

    tr.current = .battle_volcano;
    tr.configure();
    world.build(arena.allocator());

    while (!routes.ready()) routes.prepare(world.pieces, tr.play);

    var tick: u64 = 0;

    for ([_][2]usize{ .{ 7, 6 }, .{ 4, 3 }, .{ 2, 5 } }) |trip| {
        const from = places[trip[0]];
        const to = places[trip[1]];
        const goal: api.Vec3 = .{ .x = to.x, .y = height(to.x, to.z), .z = to.z };
        var body = movement.Player.spawn(.{ .x = from.x, .y = height(from.x, from.z), .z = from.z });
        var left: usize = 30_000;

        routes.forget(0);

        while (left > 0 and body.pos.sub(goal).flatLength() > 14) : (left -= 1) {
            tick += 1;
            routes.think(tick);

            const way = (routes.toward(0, body.pos, goal) orelse body.pos).sub(body.pos);

            movement.step(&body, .{ .forward = if (way.flatLength() > 0.01) 1 else 0, .yaw = std.math.atan2(way.x, way.z) }, world.pieces);

            try std.testing.expect(!lava.burning(body.pos.x, body.pos.y, body.pos.z));
        }

        try std.testing.expect(left > 0);
    }
}
