const std = @import("std");
const api = @import("api.zig");
const forest = @import("forest.zig");
const kit = @import("forest_kit.zig");
const course = @import("forest_race_route.zig");
const field = @import("scanfield.zig").Field(@embedFile("forest_race_field.bin"));

const woodland_population = @import("woodland.zig");
const race_props = blk: {
    var table = kit.table;
    for ([_]kit.K{ .pine, .pines, .oak, .birch, .young, .maple }) |kind| {
        table[@backingInt(kind)].impostor_pixels = 65;
    }
    // The three-tree group keeps an opaque middle-distance canopy. About two pixels
    // of branch error are enough to use its 204-triangle mesh between detailed models and cards.
    table[@backingInt(kit.K.pines)].mid_lod_tolerance = 1.9;
    break :blk table;
};

const terrain = api.terrain;
const water: f32 = -0.9;
const shoulder: f32 = 1.55;

pub const def: api.Def = .{
    .name = "Forest Camp",
    .note = "Pine-lined road, lakeshore bends and a ridge descent",
    .tint = forest.def.tint,
    .mode = .racing,
    .route = &course.route,
    .half = 288,
    .play = 280,
    .facet = 4,
    .height = field.height,
    .ground = ground,
    .road = field.road,
    .rail = rail,
    .spots = spots,
    .build = build,
    .props = &race_props,
    .palette = blk: {
        var p = forest.race_palette;
        p.fog_color = .{ 0.56, 0.69, 0.73 };
        p.fog = 0.00265;
        p.sky_fill = .{ 0.65, 0.73, 0.78 };
        p.ground_fill = .{ 0.57, 0.60, 0.49 };
        p.zenith = .{ 0.13, 0.30, 0.50 };
        p.haze = 0.23;
        break :blk p;
    },
    .sea = .{ .offshore = shore, .top = 8.5, .tone = 0.85, .calm = 0.55, .lake = true },
    .layers = true,
    .uv_scale = 64,
    .backdrop = .{ 76, 103, 91 },
    .floor_y = water,
    .grip = 0.90,
    .paved = true,
    .scatter = .{ .enabled = false },
};

pub fn rail(x: f32, z: f32) f32 {
    return shoulder - field.edge(x, z);
}

fn shore(x: f32, z: f32) f32 {
    const bend = @max(x - 11, 0);
    const centre = -125 + 2.8 * @sin((x + 105) / 31) + 0.026 * bend * bend;
    const width = 7.4 + 1.5 * @sin((x + 95) / 23);
    const reach = terrain.smooth(-175, -140, x) * (1 - terrain.smooth(6, 48, x));
    const offset = @abs(z - centre) / @sqrt(1 + 0.052 * 0.052 * bend * bend);
    const east_side = 1 - terrain.smooth(width - 2, width + 3, offset);
    const west_bend = terrain.smooth(-73, -25, x) * (2.8 * @sin((x + 73) / 27) + 2);
    const west_centre = -159.6 - 0.075 * (x + 92.8) + 0.9 * @sin((x + 110) / 32) - west_bend;
    const west_reach = terrain.smooth(-192, -158, x) * (1 - terrain.smooth(-16, 24, x));
    const west_side = 1 - terrain.smooth(5.8, 8.6, @abs(z - west_centre) * (if (z < west_centre) @as(f32, 0.75) else 1));
    const deck = field.height(x, -143.4 - 0.075 * (x + 92.8));
    const east = water + @max(deck - 0.65 - water, 0) * reach * east_side;
    const west = water + @max(deck - 0.29 - water, 0) * west_reach * west_side;

    return (@max(east, west) - field.height(x, z)) * 4.5;
}

// Distant stands follow the contours, with exposed shelves interrupting the trees.
fn woodlandCover(x: f32, z: f32, height: f32, slope: f32) f32 {
    const stands = terrain.fbm(x * 0.028 + height * 0.077, z * 0.033 - height * 0.042 - 9);
    return terrain.smooth(0.25, 0.56, stands) * (1 - terrain.smooth(0.13, 0.32, slope));
}

pub fn distantWoodland(x: f32, z: f32) f32 {
    const distance = field.edge(x, z);
    const elevation = field.height(x, z);
    // The launch venue and bridge occupy both banks of the first straight.
    const launch = z < -98 and x > -185 and x < 80;
    const margin: f32 = if (launch) 47 else 28;
    if (distance < margin or elevation < 7 or shore(x, z) > -3) return 0;

    return terrain.smooth(margin, margin + 17, distance) * terrain.smooth(7, 16, elevation) *
        woodlandCover(x, z, elevation, 1 - terrain.normal(x, z).y);
}

// The pigment field uses the same extent and orientation as the collision
// scan. The renderer bakes it into its existing ground map alongside contact AO.
const pigment = @embedFile("forest_race_ground.idx")[4..];
const pigment_side = 512;

fn ground(x: f32, z: f32) api.Rgb {
    const last: f32 = pigment_side - 1;
    const u = std.math.clamp((x + def.half) * (last / (2 * def.half)), 0, last);
    const v = std.math.clamp((z + def.half) * (last / (2 * def.half)), 0, last);
    const i: usize = @min(@as(usize, @intFromFloat(u)), pigment_side - 2);
    const j: usize = @min(@as(usize, @intFromFloat(v)), pigment_side - 2);
    const fx = u - @as(f32, @floatFromInt(i));
    const fz = v - @as(f32, @floatFromInt(j));
    const at = 768 + j * pigment_side + i;
    const a = @as(usize, pigment[at]) * 3;
    const b = @as(usize, pigment[at + 1]) * 3;
    const c = @as(usize, pigment[at + pigment_side]) * 3;
    const d = @as(usize, pigment[at + pigment_side + 1]) * 3;
    var rgb: api.Rgb = undefined;
    for (0..3) |k| {
        const top = std.math.lerp(@as(f32, @floatFromInt(pigment[a + k])), @as(f32, @floatFromInt(pigment[b + k])), fx);
        const bottom = std.math.lerp(@as(f32, @floatFromInt(pigment[c + k])), @as(f32, @floatFromInt(pigment[d + k])), fx);
        rgb[k] = @intFromFloat(std.math.lerp(top, bottom, fz));
    }
    return rgb;
}

fn sidePoint(i: usize, offset: f32) [2]f32 {
    const samples = course.route.samples;
    const previous = samples[(i + samples.len - 1) % samples.len];
    const next = samples[(i + 1) % samples.len];
    const dx = next.x - previous.x;
    const dz = next.z - previous.z;
    const k = offset / @sqrt(dx * dx + dz * dz);
    const at = samples[i];

    return .{ at.x + dz * k, at.z - dx * k };
}

fn clear(p: [2]f32, radius: f32) bool {
    return field.edge(p[0], p[1]) > shoulder + radius and shore(p[0], p[1]) < -1.5 and terrain.normal(p[0], p[1]).y > 0.68;
}

// Ellipses select the existing hillside population. Destination crowns grow in
// a broad primary pocket and a smaller off-centre pocket, independent of the
// donor grid. Open ground separates the pockets from the neighbouring grove.
fn shapeStands(placements: *std.ArrayList(api.world.Placement)) void {
    const Stand = struct {
        source: [2]f32,
        radius: [2]f32,
        root: [2]f32,
        spread: [2]f32,
        angle: f32,
        offshoot: [2]f32,
        east_west: bool = false,
        road_sign: f32 = 1,
        retain: f32 = 1,
    };
    const stands = [_]Stand{
        .{ .source = .{ 268, 20 }, .radius = .{ 26, 28 }, .root = .{ 240, 36 }, .spread = .{ 11, 8 }, .angle = -0.58, .offshoot = .{ 4, 12 }, .road_sign = -1 },
        .{ .source = .{ 268, 64 }, .radius = .{ 23, 23 }, .root = .{ 229, 66 }, .spread = .{ 8, 11 }, .angle = 0.92, .offshoot = .{ 11, -4 }, .road_sign = -1 },
        .{ .source = .{ 259, 104 }, .radius = .{ 33, 26 }, .root = .{ 234, 94 }, .spread = .{ 14, 10 }, .angle = -1.01, .offshoot = .{ -6, 10 }, .road_sign = -1 },
        .{ .source = .{ 131, 14 }, .radius = .{ 27, 25 }, .root = .{ 178, 31 }, .spread = .{ 10, 8 }, .angle = 0.29, .offshoot = .{ -4, 11 } },
        .{ .source = .{ 128, 57 }, .radius = .{ 28, 21 }, .root = .{ 151, 68 }, .spread = .{ 12, 10 }, .angle = -0.94, .offshoot = .{ 11, 1 } },
        .{ .source = .{ 119, 85 }, .radius = .{ 27, 18 }, .root = .{ 165, 89 }, .spread = .{ 8, 11 }, .angle = 0.43, .offshoot = .{ -10, 3 } },
        // Beyond the launch terraces, folded spruce stands follow both drainage banks.
        .{ .source = .{ -75, -235 }, .radius = .{ 40, 22 }, .root = .{ -66, -223 }, .spread = .{ 14, 10 }, .angle = 0.67, .offshoot = .{ 13, -4 }, .east_west = true, .retain = 0.48 },
        .{ .source = .{ -11, -252 }, .radius = .{ 34, 34 }, .root = .{ -24, -258 }, .spread = .{ 16, 11 }, .angle = -0.84, .offshoot = .{ 8, 14 }, .east_west = true, .retain = 0.48 },
        .{ .source = .{ 43, -244 }, .radius = .{ 28, 36 }, .root = .{ 44, -233 }, .spread = .{ 12, 15 }, .angle = 0.24, .offshoot = .{ -12, -5 }, .east_west = true, .retain = 0.48 },
        .{ .source = .{ 95, -253 }, .radius = .{ 32, 27 }, .root = .{ 70, -251 }, .spread = .{ 14, 9 }, .angle = -0.33, .offshoot = .{ 5, -13 }, .east_west = true, .retain = 0.62 },
        .{ .source = .{ -121, -50 }, .radius = .{ 28, 27 }, .root = .{ -81, -80 }, .spread = .{ 11, 9 }, .angle = 0.93, .offshoot = .{ 8, -7 }, .east_west = true, .road_sign = -1, .retain = 0.62 },
        .{ .source = .{ -7, -57 }, .radius = .{ 36, 19 }, .root = .{ -14, -74 }, .spread = .{ 9, 8 }, .angle = -0.72, .offshoot = .{ -6, 10 }, .east_west = true, .road_sign = -1 },
        // Scalloped tree lines behind the valley turn leave the glacial saddle open.
        .{ .source = .{ 232, 209 }, .radius = .{ 32, 22 }, .root = .{ 220, 151 }, .spread = .{ 12, 11 }, .angle = -0.89, .offshoot = .{ 11, 6 }, .road_sign = -1, .retain = 0.55 },
        .{ .source = .{ 178, 240 }, .radius = .{ 35, 37 }, .root = .{ 172, 194 }, .spread = .{ 15, 12 }, .angle = 0.32, .offshoot = .{ -12, 7 }, .east_west = true, .road_sign = -1, .retain = 0.44 },
        .{ .source = .{ 106, 251 }, .radius = .{ 35, 38 }, .root = .{ 117, 211 }, .spread = .{ 14, 10 }, .angle = 0.81, .offshoot = .{ 7, 14 }, .east_west = true, .road_sign = -1, .retain = 0.55 },
        .{ .source = .{ 26, 237 }, .radius = .{ 32, 34 }, .root = .{ 36, 185 }, .spread = .{ 10, 13 }, .angle = -0.35, .offshoot = .{ 10, -8 }, .east_west = true, .road_sign = -1, .retain = 0.57 },
        // Short headlands frame the long view across the lake to its wooded west bank.
        .{ .source = .{ 0, 204 }, .radius = .{ 29, 23 }, .root = .{ 14, 115 }, .spread = .{ 10, 12 }, .angle = 0.61, .offshoot = .{ -7, -8 }, .retain = 0.48 },
        .{ .source = .{ 101, 72 }, .radius = .{ 21, 21 }, .root = .{ 84, 81 }, .spread = .{ 12, 8 }, .angle = -0.73, .offshoot = .{ 3, 12 }, .road_sign = -1, .retain = 0.57 },
        .{ .source = .{ -144, 24 }, .radius = .{ 23, 36 }, .root = .{ -94, 24 }, .spread = .{ 13, 11 }, .angle = 0.48, .offshoot = .{ -8, 9 }, .retain = 0.63 },
        .{ .source = .{ -159, -23 }, .radius = .{ 33, 26 }, .root = .{ -77, -38 }, .spread = .{ 9, 10 }, .angle = -0.52, .offshoot = .{ 9, -3 }, .east_west = true },
    };
    const clearings = [_][2]f32{ sidePoint(8, 31), sidePoint(15, -36), sidePoint(198, -14.5), sidePoint(218, 20), sidePoint(344, 14.5), sidePoint(350, -21) };
    var roots: [stands.len][32][2]f32 = undefined;
    var counts: [stands.len]usize = @splat(0);
    var rng: api.Rng = .{ .state = 0xc254_36ce_97d2_84b1 };
    var kept: usize = 0;
    next_tree: for (placements.items) |original| {
        var pl = original;
        for (stands, 0..) |stand, index| {
            const dx = (pl.pos.x - stand.source[0]) / stand.radius[0];
            const dz = (pl.pos.z - stand.source[1]) / stand.radius[1];
            const rr = dx * dx + dz * dz;
            if (rr > 1) continue;
            if (rr > stand.retain or counts[index] == roots[index].len) continue :next_tree;
            const u = if (stand.east_west) dz else dx;
            const v = if (stand.east_west) dx else dz;
            const point: [2]f32 = find: for (0..12) |_| {
                const theta = rng.range(0, std.math.tau);
                const radius = @sqrt(rng.next()) * (0.93 + 0.21 * @sin(3 * theta + stand.angle));
                const offshoot = rng.next() < 0.32;
                const scale: f32 = if (offshoot) 0.56 else 1;
                const a = stand.spread[0] * scale * radius * @cos(theta);
                const b = stand.spread[1] * scale * radius * @sin(theta);
                const x = stand.root[0] + a * @cos(stand.angle) - b * @sin(stand.angle) + if (offshoot) stand.offshoot[0] else 0;
                const z = stand.root[1] + a * @sin(stand.angle) + b * @cos(stand.angle) + if (offshoot) stand.offshoot[1] else 0;
                if (field.edge(x, z) < 11 or shore(x, z) > -2 or terrain.normal(x, z).y < 0.70) continue;
                for (clearings) |c| {
                    if ((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]) < 100) continue :find;
                }
                for (roots[index][0..counts[index]]) |other| {
                    if ((x - other[0]) * (x - other[0]) + (z - other[1]) * (z - other[1]) < 7.3) continue :find;
                }
                break :find .{ x, z };
            } else continue :next_tree;
            const x, const z = point;
            roots[index][counts[index]] = point;
            counts[index] += 1;
            // Keep the original mixture of mature crowns and saplings as the population moves.
            const roadward = stand.road_sign * u;
            if (roadward > 0.40) {
                pl.kind = kit.kit.of(.young);
                pl.scale *= 0.80;
            } else if (roadward < -0.40) {
                pl.scale = @min(1.40, pl.scale * 1.07);
            } else {
                // One mature pine between the wider groups keeps their crowns legible.
                if (stand.retain < 1 and v < 0 and pl.kind == kit.kit.of(.pines)) pl.kind = kit.kit.of(.pine);
                pl.scale *= 0.92;
            }
            pl.pos = api.vec(x, woodland_population.rootY(x, z, def.half, pl.scale), z);
            break;
        }
        placements.items[kept] = pl;
        kept += 1;
    }
    placements.shrinkRetainingCapacity(kept);

    // The launch camera sees the north rim edge-on. Fold its four exposed
    // crowns into two overlapping groups on different parts of the slope.
    const north_rim = [_]struct { from: [2]f32, to: [2]f32 }{
        .{ .from = .{ 34.69, -282.97 }, .to = .{ 40, -277 } },
        .{ .from = .{ 51.04, -279.00 }, .to = .{ 43, -279 } },
        .{ .from = .{ 63.44, -271.24 }, .to = .{ 70, -268 } },
        .{ .from = .{ 80.71, -284.26 }, .to = .{ 67, -273 } },
    };
    for (placements.items) |*pl| {
        if (pl.pos.z > -270) continue;
        for (north_rim) |crown| {
            if (@abs(pl.pos.x - crown.from[0]) > 0.1 or @abs(pl.pos.z - crown.from[1]) > 0.1) continue;
            const x, const z = crown.to;
            pl.pos = api.vec(x, woodland_population.rootY(x, z, def.half, pl.scale), z);
            break;
        }
    }
}

fn woodland(b: *api.Builder) void {
    woodland_population.populate(b, def.half, 12, .{
        .conifer = kit.kit.of(.pine),
        .conifer_group = kit.kit.of(.pines),
        .hardwoods = .{ kit.kit.of(.oak), kit.kit.of(.maple) },
        .pioneer = kit.kit.of(.birch),
        .sapling = kit.kit.of(.young),
    }, distantWoodland);
    shapeStands(&b.scenery);

    const scrub = [_]kit.K{ .fern, .bush, .fern, .rock, .stump };
    const margin = [_]kit.K{ .young, .birch, .pine, .oak, .pine, .young };
    var trees: usize = 0;

    for ([_]f32{ -1, 1 }) |side| {
        var i: usize = 0;
        while (i < course.route.samples.len) : (i += 5) {
            const clearing = (side < 0 and i >= 305 and i < 403) or i < 77 or i >= course.route.samples.len - 34;
            const p = sidePoint(i, side * b.rng.range(16, 29));
            const stand = terrain.fbm(p[0] * 0.026, p[1] * 0.026);
            const marshal = (side < 0 and i >= 194 and i <= 202) or (side > 0 and i >= 339 and i <= 349);

            if (!clearing and !marshal and stand > 0.48 and clear(p, 3)) {
                b.put(kit.kit.of(b.rng.pick(kit.K, &margin)), p[0], p[1], b.rng.range(0, std.math.tau), b.rng.range(0.72, 1.02));
                trees += 1;
            }

            const verge = sidePoint(i, side * b.rng.range(11.5, 16));
            if (i % 10 == 0 and !marshal and clear(verge, 1.2)) {
                b.put(kit.kit.of(b.rng.pick(kit.K, &scrub)), verge[0], verge[1], b.rng.range(0, std.math.tau), b.rng.range(0.65, 1.06));
            }
        }
    }

    // Each stand follows a stretch of hillside. A staggered row of irregular clusters
    // gives the slopes a broken canopy, with smaller trees along each stand's edge.
    const Stand = struct { x: f32, z: f32, dx: f32, dz: f32, width: f32, clusters: usize };
    const stands = [_]Stand{
        // Banks above the two launch-straight channels, with a gap for each grandstand.
        .{ .x = -103, .z = -196, .dx = 77, .dz = -4, .width = 10, .clusters = 10 },
        .{ .x = -12, .z = -184, .dx = 106, .dz = -16, .width = 11, .clusters = 10 },
        .{ .x = -106, .z = -94, .dx = 83, .dz = -2, .width = 9, .clusters = 14 },
        .{ .x = -14, .z = -90, .dx = 96, .dz = -7, .width = 11, .clusters = 12 },
        // Staggered woods around the ridge turn and the approach to the lakeshore.
        .{ .x = 236, .z = 31, .dx = -39, .dz = 109, .width = 10, .clusters = 13 },
        .{ .x = 168, .z = 39, .dx = -38, .dz = 92, .width = 12, .clusters = 10 },
        .{ .x = 73, .z = 119, .dx = -11, .dz = -65, .width = 10, .clusters = 12 },
        .{ .x = 22, .z = 116, .dx = -79, .dz = -12, .width = 11, .clusters = 12 },
        .{ .x = -19, .z = 51, .dx = -65, .dz = -14, .width = 10, .clusters = 5 },
        .{ .x = -170, .z = 70, .dx = 28, .dz = -100, .width = 13, .clusters = 5 },
        .{ .x = -243, .z = 88, .dx = -7, .dz = -90, .width = 14, .clusters = 4 },
    };
    // The kit's three-tree mesh closes the canopy in mature stands, while
    // individual trunks and saplings break its silhouette along the margins.
    const mature = [_]kit.K{ .pines, .pine, .young, .pines, .birch, .pine, .oak, .pines, .pine, .young };

    const grandstand = sidePoint(15, -36);
    for (stands) |stand| {
        const length = @sqrt(stand.dx * stand.dx + stand.dz * stand.dz);
        for (0..stand.clusters) |j| {
            const along = (@as(f32, @floatFromInt(j)) + b.rng.range(0.12, 0.88)) / @as(f32, @floatFromInt(stand.clusters));
            const across = stand.width * (0.44 * @sin(along * 9) + b.rng.range(-0.68, 0.68));
            const cx = stand.x + along * stand.dx - across * stand.dz / length;
            const cz = stand.z + along * stand.dz + across * stand.dx / length;
            const angle = b.rng.range(0, std.math.tau);

            for (0..3) |member| {
                const yaw = angle + @as(f32, @floatFromInt(member)) * 2.09;
                const radius = b.rng.range(2.2, 6.1);
                const x = cx + radius * @cos(yaw);
                const z = cz + radius * @sin(yaw);
                if (field.edge(x, z) < 14 or shore(x, z) > -2) continue;
                const elevation = field.height(x, z);
                const normal = terrain.normal(x, z);
                if (normal.y < 0.73 or elevation < 2.5) continue;

                const shelter = terrain.smooth(4, 22, elevation) * normal.y;
                const edge = @abs(across) / stand.width;
                const scale = b.rng.range(0.94, 1.23) + shelter * 0.15 - edge * 0.19;
                const kind = b.rng.pick(kit.K, &mature);
                if (@abs(x - grandstand[0]) < 13 and @abs(z - grandstand[1]) < 8.0) continue;
                b.put(kit.kit.of(kind), x, z, yaw, scale);
                trees += 1;
                if (trees >= 375) return;
            }
        }
    }
}

fn build(b: *api.Builder) void {
    const buildings = [_]struct { index: usize, offset: f32, kind: usize, yaw: f32 }{
        .{ .index = 48, .offset = 42, .kind = 1, .yaw = 3.1 },
        .{ .index = 19, .offset = 20, .kind = 0, .yaw = 2.9 },
        .{ .index = 28, .offset = 16, .kind = 3, .yaw = 3.3 },
        .{ .index = 51, .offset = 18, .kind = 6, .yaw = 3.1 },
        .{ .index = 79, .offset = -20, .kind = 2, .yaw = 0 },
        .{ .index = 328, .offset = -16, .kind = 7, .yaw = -0.75 },
        .{ .index = 339, .offset = -24, .kind = 3, .yaw = -0.85 },
        .{ .index = 475, .offset = -17, .kind = 2, .yaw = 0.15 },
        .{ .index = 560, .offset = 20, .kind = 1, .yaw = 1.5 },
    };

    for (buildings) |house| {
        const p = sidePoint(house.index, house.offset);

        if (clear(p, 7)) _ = api.building(b, kit.buildings[house.kind], p[0], p[1], house.yaw);
    }

    b.putAt(kit.kit.of(.bridge), api.vec(-85, 6.29, -162.5), api.half_pi, 2.15);

    woodland(b);

    const landmarks = [_]struct { index: usize, offset: f32, kind: kit.K, scale: f32 }{
        .{ .index = 12, .offset = -11.2, .kind = .sign, .scale = 1.3 },
        .{ .index = 17, .offset = -14, .kind = .firewood, .scale = 1.1 },
        .{ .index = 27, .offset = -13, .kind = .picnic, .scale = 1 },
        .{ .index = 185, .offset = 18, .kind = .boulder, .scale = 2.1 },
        .{ .index = 189, .offset = 21, .kind = .spire, .scale = 1.8 },
        .{ .index = 331, .offset = -12, .kind = .bench, .scale = 1 },
        .{ .index = 346, .offset = -14, .kind = .kiosk, .scale = 1 },
        .{ .index = 459, .offset = 12, .kind = .boulder, .scale = 1.5 },
        .{ .index = 462, .offset = 17, .kind = .spire, .scale = 1.7 },
        .{ .index = 468, .offset = 19, .kind = .boulder, .scale = 2.1 },
        .{ .index = 563, .offset = 13.5, .kind = .cordwood, .scale = 1 },
    };

    for (landmarks) |item| {
        const p = sidePoint(item.index, item.offset);

        if (clear(p, 1.8)) b.put(kit.kit.of(item.kind), p[0], p[1], 0.6, item.scale);
    }
}

fn spots(gpa: std.mem.Allocator) void {
    const starts = gpa.alloc(api.Vec3, course.route.grid.len) catch return;
    const yaws = gpa.alloc(f32, course.route.grid.len) catch {
        gpa.free(starts);
        return;
    };

    for (course.route.grid, starts, yaws) |slot, *start, *yaw| {
        start.* = api.vec(slot.x, terrain.height(slot.x, slot.z), slot.z);
        yaw.* = slot.yaw;
    }

    api.world.spawns = starts;
    api.world.spawn_yaws = yaws;
    api.world.weapon_spots = &.{};
    api.world.drone_anchors = &.{};
    api.world.vehicle_spots = &.{};
}
