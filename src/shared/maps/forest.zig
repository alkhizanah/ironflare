const std = @import("std");
const api = @import("api.zig");
const k = @import("forest_kit.zig");

const t = api.terrain;
const wd = api.world;
const kit = k.kit;
const K = k.K;
const Builder = api.Builder;
const vec = api.vec;
const mix3 = api.mix3;
const hp = api.half_pi;

const water: f32 = -0.9;

pub const meadow_shade = [3]f32{ 51, 79, 55 };
pub const meadow_light = [3]f32{ 121, 143, 75 };

pub const race_palette: api.Palette = .{
    .sun_dir = .{ 0.31, 0.53, 0.79 },
    .sun_tint = .{ 1.03, 1.01, 0.96 },
    .grade_tint = .{ 1.0, 1.0, 0.99 },
    .grade_sat = 1.06,
    .fog = 0.00198,
    .fog_color = .{ 0.61, 0.71, 0.76 },
    .amb_sky = .{ 0.90, 0.98, 1.08 },
    .amb_ground = .{ 0.76, 0.8, 0.58 },
    .shade_tint = .{ 0.92, 0.98, 1.05 },
    .zenith = .{ 0.19, 0.38, 0.57 },
    .ao = 0.75,
    .sun_light = .{ 0.86, 0.78, 0.66 },
    .sky_fill = .{ 0.62, 0.68, 0.73 },
    .ground_fill = .{ 0.56, 0.58, 0.47 },
    .haze = 0.34,
    .sun_disk = 0.50,
    .cloud_horizon = 0.19,
    .fog_start = 34,
};

pub const def: api.Def = .{
    .name = "Forest Camp",
    .note = "Pine woods, lake camp and river",
    .tint = .{ 96, 160, 88 },
    .ready = true,
    .half = api.arena_half + api.arena_rim,
    .play = api.arena_half,
    .facet = 2.5,
    .height = height,
    .ground = ground,
    .build = build,
    .spots = setSpots,
    .sea = .{ .level = water, .offshore = shore, .lake = true, .calm = 0.18, .tone = 0.12 },
    .layers = true,
    .uv_scale = 64,
    .props = &k.table,
    .palette = .{
        .sun_dir = .{ -0.56, 0.69, 0.46 },
        .sun_tint = .{ 1.11, 1.01, 0.88 },
        .grade_tint = .{ 1, 1, 1 },
        .grade_sat = 1.07,
        .fog = 0.0026,
        .fog_color = .{ 0.56, 0.65, 0.69 },
        .amb_sky = .{ 0.82, 0.91, 1.08 },
        .amb_ground = .{ 0.73, 0.75, 0.58 },
        .shade_tint = .{ 0.94, 0.99, 1.04 },
        .zenith = .{ 0.20, 0.31, 0.43 },
        .ao = 0.75,
        .sun_light = .{ 0.85, 0.71, 0.55 },
        .sky_fill = .{ 0.62, 0.69, 0.74 },
        .ground_fill = .{ 0.40, 0.44, 0.35 },
        .haze = 0.59,
        .sun_disk = 0.24,
        .fog_start = 28,
        .cloud_horizon = 0.23,
    },
    .backdrop = .{ 52, 104, 110 },
    .floor_y = water,
    .grip = 0.84,
    .scatter = .{ .flowers = 0.5, .litter = 0.7, .pebbles = 0.8, .flower_colors = .{ .{ 214, 196, 104 }, .{ 206, 200, 214 } } },
};

const cell: f32 = 2;
const grid_half: f32 = api.arena_half + api.arena_rim;
const grid_n: comptime_int = @intFromFloat(grid_half * 2 / cell);
const reach: f32 = api.arena_half + 12;

var shade_grid: [grid_n * grid_n]f32 = @splat(0);

const Claim = struct { x: f32, z: f32, r: f32 };

var claims: [1024]Claim = undefined;
var claim_n: usize = 0;

fn claim(x: f32, z: f32, r: f32) void {
    if (claim_n >= claims.len) return;

    claims[claim_n] = .{ .x = x, .z = z, .r = r };
    claim_n += 1;
}

fn open(x: f32, z: f32, r: f32) bool {
    for (claims[0..claim_n]) |c| {
        const dx = c.x - x;
        const dz = c.z - z;

        if (dx * dx + dz * dz < (c.r + r) * (c.r + r)) return false;
    }

    return true;
}

fn splat(x: f32, z: f32, r: f32, strength: f32) void {
    const x0: i32 = @intFromFloat(@floor((x - r + grid_half) / cell));
    const x1: i32 = @intFromFloat(@ceil((x + r + grid_half) / cell));
    const z0: i32 = @intFromFloat(@floor((z - r + grid_half) / cell));
    const z1: i32 = @intFromFloat(@ceil((z + r + grid_half) / cell));
    var j = @max(z0, 0);

    while (j <= @min(z1, grid_n - 1)) : (j += 1) {
        var i = @max(x0, 0);

        while (i <= @min(x1, grid_n - 1)) : (i += 1) {
            const cx = @as(f32, @floatFromInt(i)) * cell - grid_half;
            const cz = @as(f32, @floatFromInt(j)) * cell - grid_half;
            const d = @sqrt((cx - x) * (cx - x) + (cz - z) * (cz - z)) / r;

            if (d >= 1) continue;

            const idx: usize = @intCast(j * grid_n + i);

            shade_grid[idx] = @min(1, shade_grid[idx] + (1 - d) * (1 - d) * strength);
        }
    }
}

fn shadeAt(x: f32, z: f32) f32 {
    const fx = (x + grid_half) / cell;
    const fz = (z + grid_half) / cell;

    if (fx < 0 or fz < 0 or fx >= grid_n - 1 or fz >= grid_n - 1) return 0;

    const i: usize = @intFromFloat(fx);
    const j: usize = @intFromFloat(fz);
    const ux = fx - @as(f32, @floatFromInt(i));
    const uz = fz - @as(f32, @floatFromInt(j));
    const a = std.math.lerp(shade_grid[j * grid_n + i], shade_grid[j * grid_n + i + 1], ux);
    const c = std.math.lerp(shade_grid[(j + 1) * grid_n + i], shade_grid[(j + 1) * grid_n + i + 1], ux);

    return std.math.lerp(a, c, uz);
}

fn segDist(px: f32, pz: f32, s: [4]f32) f32 {
    const dx = s[2] - s[0];
    const dz = s[3] - s[1];
    const l2 = dx * dx + dz * dz;
    const u = std.math.clamp(((px - s[0]) * dx + (pz - s[1]) * dz) / l2, 0, 1);
    const qx = s[0] + dx * u - px;
    const qz = s[1] + dz * u - pz;

    return @sqrt(qx * qx + qz * qz);
}

const lake = [3]f32{ 36, 38, 20 };

fn lakeEdge(x: f32, z: f32) f32 {
    const a = std.math.atan2(z - lake[1], x - lake[0]);
    const wob = 0.82 + 0.3 * t.fbm(@cos(a) * 1.6 + 4, @sin(a) * 1.6 + 2) + 0.06 * @sin(a * 5 + 1);

    return lake[2] * wob;
}

fn lakeDist(x: f32, z: f32) f32 {
    const d = @sqrt((x - lake[0]) * (x - lake[0]) + (z - lake[1]) * (z - lake[1]));

    return d - lakeEdge(x, z);
}

const river = [_][2]f32{ .{ 38, 30 }, .{ 30, 4 }, .{ 6, -28 }, .{ -14, -42 }, .{ -46, -76 }, .{ -58, -110 } };

const crossings = [_][2]f32{ .{ 31, 8 }, .{ 6, -28 }, .{ -31, -60 } };

fn riverDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.05) * 3;
    var best: f32 = 1000;
    var i: usize = 0;

    while (i + 1 < river.len) : (i += 1) {
        best = @min(best, segDist(wx, z, .{ river[i][0], river[i][1], river[i + 1][0], river[i + 1][1] }));
    }

    return best;
}

fn riverHalf(x: f32, z: f32) f32 {
    var w: f32 = 5.5 + 1.5 * t.fbm(x * 0.03, z * 0.03);

    for (crossings) |c| {
        const d = @sqrt((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]));

        w = std.math.lerp(3.2, w, t.smooth(4, 16, d));
    }

    return w;
}

const trails = [_][4]f32{
    .{ -40, 10, 6, -28 },
    .{ 6, -28, 42, -42 },
    .{ -40, 10, -52, -46 },
    .{ -52, -46, -31, -60 },
    .{ -31, -60, 8, -48 },
    .{ 8, -48, 42, -42 },
    .{ 42, -42, 56, -2 },
    .{ 56, -2, 31, 8 },
    .{ 31, 8, -4, 40 },
    .{ -40, 10, -4, 40 },
    .{ -4, 40, -2, 56 },
    .{ -2, 56, -24, 64 },
    .{ -40, 10, -54, 56 },
    .{ -54, 56, -24, 64 },
};

fn trailDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.07) * 2.2;
    const wz = z + @sin(x * 0.06) * 2.2;
    var best: f32 = 1000;

    for (trails) |s| best = @min(best, segDist(wx, wz, s));

    return best;
}

const clearings = [_][3]f32{
    .{ -40, 10, 24 },
    .{ 42, -42, 16 },
    .{ -52, -46, 16 },
    .{ 56, -2, 12 },
    .{ -54, 56, 12 },
    .{ 8, -48, 10 },
};

fn clearingMask(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (clearings) |c| {
        const d = @sqrt((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]));

        m = @max(m, 1 - t.smooth(c[2] * 0.75, c[2] * 1.15, d));
    }

    return m;
}

fn rimEdge(x: f32, z: f32) f32 {
    return @max(@abs(x), @abs(z)) + (t.fbm(x * 0.02 + 5, z * 0.02 - 3) - 0.45) * 24;
}

fn hillAt(x: f32, z: f32, cx: f32, cz: f32, r: f32, h: f32) f32 {
    const d = @sqrt((x - cx) * (x - cx) + (z - cz) * (z - cz));

    return h * (1 - t.smooth(r * 0.25, r, d));
}

fn height(x: f32, z: f32) f32 {
    const n1 = t.fbm(x * 0.016 + 3, z * 0.016 - 7);
    const n2 = t.fbm(x * 0.07, z * 0.07);
    var h = (n1 - 0.4) * 9 + (n2 - 0.45) * 1.6;

    h += hillAt(x, z, -54, 56, 26, 9);
    h += hillAt(x, z, 62, -6, 20, 5) + hillAt(x, z, 8, -50, 16, 3);

    const cm = clearingMask(x, z);

    h = std.math.lerp(h, @max(h * 0.4 + 0.8, 0.5), cm * 0.8);
    h = @max(h, 0.3 + (n2 - 0.45));

    const e = rimEdge(x, z);
    const m = t.smooth(def.play - 14, def.half - 6, e);
    const ridged = 1 - @abs(2 * t.fbm(x * 0.012 + 9, z * 0.012 + 2) - 1);
    const foothill = m * m * (16 + 24 * ridged + 6 * n2);
    const rim = t.smooth(def.play - 2, def.play + 12, api.arenaEdge(x, z));

    h += foothill;
    if (rim > 0) {
        const spur = ridged * ridged * ridged;
        const gullies = @sin(x * 0.146 - z * 0.083 + n2 * 3);
        const crest = m * m * (9 + 30 * spur + 8 * n2 + 4 * gullies);
        const jag = 1 - @abs(2 * t.fbm(x * 0.041 - 6, z * 0.041 + 13) - 1);
        const rough = crest + m * m * m * jag * jag * 9;
        const craggy = t.smooth(0.34, 0.6, t.fbm(x * 0.021 + 17, z * 0.021 - 8));
        const step: f32 = 8.5;
        const q = rough / step + n2 * 0.6;
        const lift = q - @floor(q);
        const ledges = (@floor(q) + t.smooth(0.35, 0.9, lift) - n2 * 0.6) * step;
        const shaped = std.math.lerp(rough, ledges, (0.55 + 0.4 * craggy) * m * (1 - t.smooth(24, 40, rough)));

        h += (shaped - foothill) * rim;
    }

    const ld = lakeDist(x, z);
    const bed = t.smooth(10, -6, ld);

    h = std.math.lerp(h, water - 2.2, bed);

    const rd = riverDist(x, z) - riverHalf(x, z);
    const bank = t.smooth(5, -2, rd) * (1 - t.smooth(def.play - 6, def.play + 14, api.arenaEdge(x, z)));

    h = std.math.lerp(h, water - 1.7, bank);

    return h;
}

fn shore(x: f32, z: f32) f32 {
    if (api.arenaEdge(x, z) > def.play + 30) return -100;

    const d = (water - t.height(x, z)) * 4.5;

    return d + @max(d - 2.5, 0) * 1.6;
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);
    const vary = 0.94 + t.fbm(x * 0.11, z * 0.11) * 0.12;
    const p1 = t.fbm(x * 0.03 + 11, z * 0.03 - 4);
    const p2 = t.fbm(x * 0.09 - 3, z * 0.09 + 8);
    var c = mix3(meadow_shade, meadow_light, t.smooth(0.32, 0.62, p1 + (p2 - 0.48) * 0.45));
    const sward = t.fbm(x * 0.012 - 31, z * 0.012 + 22);

    c = mix3(c, .{ 150, 143, 83 }, t.smooth(0.52, 0.7, sward) * 0.55);
    c = mix3(c, .{ 56, 80, 54 }, t.smooth(0.42, 0.25, sward) * 0.45);

    c = mix3(c, .{ 145, 155, 90 }, t.smooth(0.6, 0.78, p2) * 0.7);
    c = mix3(c, .{ 67, 94, 76 }, t.smooth(0.55, 0.7, t.fbm(x * 0.2, z * 0.2)) * 0.4);

    const under = shadeAt(x, z);

    c = mix3(c, mix3(.{ 64, 88, 73 }, .{ 113, 91, 64 }, t.smooth(0.4, 0.7, p2)), t.smooth(0.15, 0.6, under));
    const glade = t.smooth(0.43, 0.73, p1 + (p2 - 0.5) * 0.38);
    c = mix3(c, .{ 139, 143, 92 }, glade * (1 - t.smooth(0.12, 0.42, under)) * 0.42);

    const td = trailDist(x, z);

    const grit = t.fbm(x * 1.53 + 9, z * 1.53 - 12);
    const fray = t.fbm(x * 0.43 - 21, z * 0.43 + 6);
    const tread = td + (p2 - 0.5) * 2.4 + (fray - 0.47) * 1.6;
    const needles = t.smooth(0.27, 0.56, under) * t.smooth(2.8, 4.5, tread) * t.smooth(0.43, 0.72, grit);
    c = mix3(c, .{ 133, 108, 71 }, needles * 0.5);
    c = mix3(c, .{ 112, 108, 74 }, 1 - t.smooth(2.4, 4.8, tread));
    c = mix3(c, mix3(.{ 128, 104, 79 }, .{ 158, 136, 104 }, p1), 1 - t.smooth(1.1, 2.9, tread));
    const rut = 1 - t.smooth(0.10, 0.40, @abs(tread - 1.34));
    c = mix3(c, mix3(.{ 98, 80, 64 }, .{ 140, 118, 92 }, grit), rut * (0.25 + p1 * 0.37));
    const gravel = t.smooth(0.53, 0.77, grit) * (1 - t.smooth(2.7, 4.3, tread));
    c = mix3(c, .{ 168, 156, 132 }, gravel * 0.44);

    const cm = clearingMask(x, z);

    c = mix3(c, .{ 134, 120, 86 }, cm * t.smooth(0.5, 0.75, t.fbm(x * 0.15 + 2, z * 0.15)) * 0.7);

    const yard = 1 - t.smooth(10, 17, @sqrt((x - 42) * (x - 42) + (z + 42) * (z + 42)));
    const chips = t.smooth(0.4, 0.62, t.fbm(x * 0.24 - 5, z * 0.24 + 1));

    c = mix3(c, mix3(.{ 142, 122, 92 }, .{ 176, 152, 112 }, chips), yard * (0.55 + 0.4 * chips));

    const pitch = 1 - t.smooth(8, 15, @sqrt((x + 52) * (x + 52) + (z + 46) * (z + 46)));

    c = mix3(c, .{ 132, 130, 84 }, pitch * t.smooth(0.35, 0.6, t.fbm(x * 0.3 + 9, z * 0.3)) * 0.7);

    // Bare mineral soil around the two communal hearths feathers into the meadow.
    const hearth = @min((x + 38) * (x + 38) + (z - 8) * (z - 8), (x + 52) * (x + 52) + (z + 46) * (z + 46));
    const trampled = 1 - t.smooth(6, 49, hearth + (p2 - 0.5) * 18);
    c = mix3(c, mix3(.{ 117, 95, 74 }, .{ 162, 140, 107 }, chips), trampled * 0.86);
    c = mix3(c, .{ 79, 76, 70 }, (1 - t.smooth(1, 8, hearth)) * 0.79);

    const bx = lake[0] + @cos(@as(f32, 2.6)) * (lakeEdge(lake[0] + @cos(@as(f32, 2.6)) * 30, lake[1] + @sin(@as(f32, 2.6)) * 30) + 2);
    const bz = lake[1] + @sin(@as(f32, 2.6)) * (lakeEdge(lake[0] + @cos(@as(f32, 2.6)) * 30, lake[1] + @sin(@as(f32, 2.6)) * 30) + 2);
    const beach = 1 - t.smooth(5, 10, @sqrt((x - bx) * (x - bx) + (z - bz) * (z - bz)));

    c = mix3(c, mix3(.{ 168, 152, 112 }, .{ 150, 136, 100 }, t.fbm(x * 0.5, z * 0.5)), beach * 0.85);

    // The waterline follows the shaped height field. The centreline
    // distance alone leaves a grass strip across much of the actual bank.
    const wet = (h - water) * 3.6 + (fray - 0.48) * 1.85 + (grit - 0.46) * 0.88;

    c = mix3(c, .{ 70, 96, 64 }, 1 - t.smooth(1.5, 4.6, wet));
    c = mix3(c, mix3(.{ 150, 138, 106 }, .{ 112, 108, 84 }, t.smooth(0.4, 0.62, fray)), 1 - t.smooth(0.35, 2.45 + (fray - 0.47) * 2, wet));
    const silt = (1 - t.smooth(0.1, 1.9, @abs(wet + (grit - 0.5) * 1.3))) * t.smooth(0.27, 0.65, p2);
    c = mix3(c, .{ 82, 78, 65 }, silt * 0.80);

    if (h < water + 0.05) c = .{ 82, 86, 66 };

    // Broad granite bands and darker gullies are baked into the ground colors.
    const bed = h * 0.42 + x * 0.13 - z * 0.083 + p1 * 8 + p2 * 2;
    const slate = mix3(.{ 86, 90, 92 }, .{ 128, 126, 116 }, t.smooth(0.28, 0.73, p2));
    const granite = mix3(.{ 140, 134, 121 }, .{ 172, 162, 141 }, t.smooth(0.37, 0.69, p1));
    // Interrupted mineral beds follow the pitching rock. Dark talus gathers
    // below exposed shelves, leaving the grassy shoulders unbroken.
    const outcrop = t.smooth(0.28, 0.62, p1 + p2 * 0.16);
    const shelf = t.smooth(-0.24, 0.65, @sin(bed)) * outcrop;
    const cleavage = t.smooth(0.50, 0.94, @sin(bed * 1.76 - p1 * 3)) * outcrop;
    const bands = t.smooth(-0.35, 0.35, @sin(h * 0.27 + p1 * 4.5 + p2 * 1.5));
    const layered = mix3(mix3(mix3(slate, granite, shelf * 0.88), .{ 78, 82, 84 }, cleavage * 0.34), .{ 152, 146, 132 }, bands * 0.32);
    const seam = (1 - t.smooth(0.0, 0.3, @abs(@sin(h * 0.36 + p2 * 3.1)))) * t.smooth(0.25, 0.45, slope);
    const lichen = t.smooth(0.55, 0.75, t.fbm(x * 0.06 + 40, z * 0.06 - 12)) * (1 - t.smooth(0.35, 0.7, slope));
    const rock = mix3(mix3(layered, .{ 62, 64, 63 }, seam * 0.55), .{ 104, 112, 86 }, lichen * 0.5);
    const flute = t.smooth(0.5, 0.72, t.fbm(x * 0.23 - 7, z * 0.23 + 3)) * t.smooth(0.4, 0.65, slope);
    const fluted = mix3(rock, .{ 64, 66, 64 }, flute * 0.65);

    const rim = t.smooth(def.play - 14, def.half - 30, rimEdge(x, z));

    c = mix3(c, mix3(c, .{ 77, 105, 81 }, 0.6), t.smooth(0.2, 0.32, slope));
    const runnel = t.smooth(0.48, 0.66, t.fbm(x * 0.19 + 3, z * 0.19 - 15)) * t.smooth(0.15, 0.35, slope);

    c = mix3(c, .{ 52, 70, 48 }, runnel * 0.5);
    // Exposed talus climbs the outer mountains in broad, irregular tongues.
    const talus = t.smooth(0.38, 0.75, p1 + (p2 - 0.5) * 0.55) * rim;
    const alpine_rock = mix3(fluted, .{ 131, 133, 109 }, (1 - shelf) * 0.29);
    const face = t.smooth(0.32 + p1 * 0.16 - rim * 0.05, 0.54 + p1 * 0.18 - rim * 0.07, slope + (p2 - 0.42) * 0.33 * rim + talus * 0.22);
    const treeline = t.smooth(10, 28, h + (p1 - 0.5) * 25) * rim;
    const scree = t.smooth(0.28, 0.66, p2 + n.x * 0.15);
    const ledge = 0.35 + 0.65 * t.smooth(0.1, 0.3, slope);

    c = mix3(c, alpine_rock, @max(face, treeline * (0.48 + scree * 0.52) * ledge));
    c = mix3(c, .{ 138, 137, 96 }, t.smooth(0.66, 0.8, t.fbm(x * 0.018 + 30, z * 0.018)) * 0.45 * (1 - under));

    const ao = 1 - 0.4 * under;

    return api.shade(c, vary * ao + n.x * 0.04 - n.z * 0.03);
}

fn bld(e: K) api.Building {
    for (k.buildings) |b| {
        if (b.kind == kit.of(e)) return b;
    }

    return k.buildings[0];
}

const Lot = struct { x: f32, z: f32, yaw: f32, w: f32, d: f32 };

var lots: [24]Lot = undefined;
var lot_n: usize = 0;

var groves: [24][2]f32 = undefined;
var grove_n: usize = 0;

fn house(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    const info = bld(e);

    if (lot_n < lots.len) {
        lots[lot_n] = .{ .x = x, .z = z, .yaw = yaw, .w = info.w * 0.5, .d = info.d * 0.5 };
        lot_n += 1;
    }

    claim(x, z, @max(info.w, info.d) * 0.5 + 1);
    _ = api.building(b, info, x, z, yaw);
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(kit.of(e), x, z, yaw, s);
}

fn sink(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32, d: f32) void {
    b.putAt(kit.of(e), vec(x, t.height(x, z) - d, z), yaw, s);
}

fn jit(b: *Builder, a: f32) f32 {
    return b.rng.range(-a, a);
}

fn dry(x: f32, z: f32, pad: f32) bool {
    return lakeDist(x, z) > pad and riverDist(x, z) - riverHalf(x, z) > pad;
}

fn row(b: *Builder, e: K, x0: f32, z0: f32, x1: f32, z1: f32, step: f32, s: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: usize = @intFromFloat(@max(1, @round(len / step)));
    const yaw = std.math.atan2(dx, dz) + hp;
    var i: usize = 0;

    while (i <= n) : (i += 1) {
        const u = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));

        put(b, e, x0 + dx * u, z0 + dz * u, yaw, s);
    }
}

fn scatterIn(b: *Builder, kinds: []const K, n: usize, cx: f32, cz: f32, r: f32, smin: f32, smax: f32) void {
    var i: usize = 0;
    var tries: usize = 0;

    while (i < n and tries < n * 12) : (tries += 1) {
        const a = b.rng.range(0, std.math.tau);
        const d = r * @sqrt(b.rng.next());
        const x = cx + @cos(a) * d;
        const z = cz + @sin(a) * d;

        if (!open(x, z, 0.8) or trailDist(x, z) < 2.5 or !dry(x, z, 1)) continue;

        put(b, kinds[i % kinds.len], x, z, b.rng.range(0, std.math.tau), b.rng.range(smin, smax));
        i += 1;
    }
}

fn around(b: *Builder, x: f32, z: f32, yaw: f32, w: f32, d: f32) void {
    const c = @cos(yaw);
    const s = @sin(yaw);
    const kinds = [_]K{ .firewood, .barrel, .bench, .cordwood, .barrel, .table };
    const n = 1 + @as(usize, @intFromFloat(b.rng.next() * 1.99));
    var i: usize = 0;

    while (i < n) : (i += 1) {
        const side: usize = @intFromFloat(b.rng.next() * 3.99);
        const u = b.rng.range(-0.7, 0.7);
        const lx: f32 = switch (side) {
            0 => u * w,
            1 => w + 1.4,
            2 => u * w,
            else => -w - 1.4,
        };
        const lz: f32 = switch (side) {
            0 => d + 1.4,
            1 => u * d,
            2 => -d - 1.4,
            else => u * d,
        };
        const wx = x + lx * c + lz * s;
        const wz = z - lx * s + lz * c;

        if (trailDist(wx, wz) < 2 or !open(wx, wz, 0.5)) continue;

        put(b, b.rng.pick(K, &kinds), wx, wz, yaw + @as(f32, @floatFromInt(side)) * hp, 1);

        if (b.rng.next() < 0.35) put(b, .barrel, wx + 1.1 * c, wz - 1.1 * s, b.rng.range(0, 6), 0.95);
    }

    if (b.rng.next() < 0.6) put(b, .bush, x + (w + 1.8) * c, z - (w + 1.8) * s, b.rng.range(0, 6), b.rng.range(0.9, 1.3));
}

fn camp(b: *Builder) void {
    house(b, .ranger, -40, 34, std.math.pi);
    around(b, -40, 34, std.math.pi, 4, 2.7);
    house(b, .logcabin, -66, 14, hp);
    around(b, -66, 14, hp, 4.2, 4.9);
    house(b, .woodshed, -62, -8, hp);
    house(b, .outhouse, -58, 34, std.math.pi);
    house(b, .leanto, -16, 26, std.math.pi);
    put(b, .kiosk, -28, -6, 0.5, 1);
    put(b, .sign, -36, -12, 0.3, 1);
    put(b, .well, -48, 4, 0, 1);

    put(b, .firepit, -38, 8, 0, 1);
    put(b, .tripod, -38, 8, 0.4, 1);
    put(b, .bench, -37.2, 12.3, std.math.pi + 0.2, 1);
    put(b, .bench, -42.2, 7, hp - 0.3, 1);
    claim(-38, 8, 5);

    for ([_][3]f32{ .{ -22, 8, 0.2 }, .{ -52, 22, 1.6 } }, 0..) |p, i| {
        put(b, .table, p[0], p[1], p[2], 1);

        if (i == 0) put(b, .cooler, p[0] + 1.4, p[1] + 1.4, 0.3, 1);
    }

    put(b, .lights, -38, 16, 0, 1);
    put(b, .lights, -30, 12, hp, 1);
    put(b, .cordwood, -18, -6, 2.6, 1);
    put(b, .firewood, -70, -16, 0.3, 1);

    for ([_][3]f32{ .{ -20, 40, 0 }, .{ -12, 44, 0.3 }, .{ -4, 38, -0.4 } }) |p| {
        put(b, .walltent, p[0], p[1], p[2] + std.math.pi, 1);
        claim(p[0], p[1], 3);
    }

    for ([_][2]f32{ .{ -46, -14 }, .{ -14, 4 } }) |p| put(b, .lantern, p[0], p[1], 0, 1);
}

fn lakeshore(b: *Builder) void {
    for ([_][2]f32{ .{ 0.4, 1.1 }, .{ 1.2, 1.5 }, .{ 3.6, 1.3 }, .{ 4.5, 1.7 }, .{ 5.6, 1.2 } }) |q| {
        const a = q[0];
        var r = lakeEdge(lake[0] + @cos(a) * 30, lake[1] + @sin(a) * 30) + 2;

        while (t.height(lake[0] + @cos(a) * r, lake[1] + @sin(a) * r) < water + 0.35 and r < 40) r += 0.5;

        const x = lake[0] + @cos(a) * r;
        const z = lake[1] + @sin(a) * r;

        if (!open(x, z, 1.5)) continue;

        sink(b, .rock, x, z, a * 5, q[1], 0.35);
    }

    const dock_a: f32 = 2.6;
    const dr = lakeEdge(lake[0] + @cos(dock_a) * 30, lake[1] + @sin(dock_a) * 30);
    var i: usize = 0;

    while (i < 6) : (i += 1) {
        const rr = dr + 2 - @as(f32, @floatFromInt(i)) * 3.2;
        const x = lake[0] + @cos(dock_a) * rr;
        const z = lake[1] + @sin(dock_a) * rr;
        const yaw = std.math.atan2(@cos(dock_a), @sin(dock_a));

        b.putAt(kit.of(.dock), vec(x, water + 0.45, z), yaw + hp, 1);
        api.box(b, x - 1.7, water - 3, z - 1.7, x + 1.7, water + 1.35, z + 1.7);
    }

    const shore_x = lake[0] + @cos(dock_a) * (dr + 8);
    const shore_z = lake[1] + @sin(dock_a) * (dr + 8);

    put(b, .rack, shore_x, shore_z + 4, 0.2, 1);
    put(b, .firepit, shore_x - 4, shore_z - 2, 0, 1);
    put(b, .bench, shore_x - 4, shore_z + 1.6, std.math.pi, 1);
    put(b, .barrel, shore_x + 2.5, shore_z - 3.5, 2.2, 1);
    claim(shore_x, shore_z, 6);

    house(b, .washhouse, -2, 56, 0);
    around(b, -2, 56, 0, 4.8, 2.4);
    house(b, .aframe, -26, 66, std.math.pi);
    house(b, .porch, 62, -4, -hp);
    put(b, .woodshed, 66, 12, 0.6, 1);
    put(b, .firewood, 61, 8, 0.4, 1);
    put(b, .dome, 48, -10, 0.3, 1);
    put(b, .firepit, 54, -4, 0, 1);
    put(b, .bench, 54, 0, std.math.pi, 1);
}

fn logging(b: *Builder) void {
    const cx: f32 = 42;
    const cz: f32 = -42;

    house(b, .woodshed, cx, cz + 14, 0);
    house(b, .hiproof, cx + 16, cz - 8, -hp);
    around(b, cx + 16, cz - 8, -hp, 4.8, 2.4);
    put(b, .cordwood, cx - 10, cz - 10, 0.5, 1);
    put(b, .firewood, cx + 4, cz - 18, 1, 1);

    for ([_][3]f32{ .{ -16, 6, 0 }, .{ -13.3, 6.2, 0.05 }, .{ -10.6, 5.9, -0.04 } }) |p| put(b, .cordwood, cx + p[0], cz + p[1], p[2], 1);

    for ([_][4]f32{ .{ -13, -3, 0.25, 1.15 }, .{ -10.5, -6.5, 0.6, 1.0 }, .{ -7, -4, 1.9, 1.2 } }) |p| put(b, .fallen, cx + p[0], cz + p[1], p[2], p[3]);

    scatterIn(b, &.{ .stump, .roots, .stump }, 5, cx - 4, cz + 2, 12, 0.9, 1.2);
}

fn campground(b: *Builder) void {
    const cx: f32 = -52;
    const cz: f32 = -46;
    const pitches = [_][3]f32{ .{ 7.5, 11.5, 0.5 }, .{ -5.4, 9.2, -0.4 }, .{ -12.6, 1.2, 1.1 }, .{ -6.5, -10.5, 2.3 }, .{ 9.8, -6.2, -1.4 } };

    for (pitches, 0..) |q, i| {
        const e: K = if (i % 3 == 0) .walltent else if (i % 3 == 1) .tent else .dome;
        const p = [3]f32{ cx + q[0], cz + q[1], q[2] };

        put(b, e, p[0], p[1], p[2], 1);
        claim(p[0], p[1], 3);
        if (i % 2 == 0) put(b, .table, p[0] + 3 * @cos(p[2]), p[1] - 3 * @sin(p[2]), p[2], 1);

        if (i % 3 == 1) put(b, .cooler, p[0] - 2.5 * @cos(p[2]), p[1] + 2.5 * @sin(p[2]), 0.4, 1);
    }

    put(b, .firepit, cx, cz, 0, 1);
    put(b, .tripod, cx, cz, 0.2, 1);
    claim(cx, cz, 3);
    house(b, .outhouse, cx - 18, cz - 12, hp);
    put(b, .kiosk, cx + 10, cz + 4, 0.8, 1);
    put(b, .firewood, cx - 18, cz + 14, 0.9, 1);
    put(b, .lights, cx, cz + 7, 0, 1);
}

fn outposts(b: *Builder) void {
    house(b, .lookout, -54, 56, 0.3);
    around(b, -54, 56, 0.3, 3.4, 3.4);
    sink(b, .spire, -46, 50, 0.7, 1.5, 0.4);
    sink(b, .spire, -62, 44, 2.6, 1.2, 0.4);
    sink(b, .boulder, -44, 62, 1.9, 1.1, 0.35);

    house(b, .leanto, 12, -56, hp);
    put(b, .firepit, 6, -54, 0, 1);
    claim(6, -54, 2);
    sink(b, .spire, 18, -60, 1.2, 1.3, 0.4);
    sink(b, .rock, 4, -62, 0.3, 1.4, 0.3);

    for (crossings) |c| {
        const seg = blk: {
            var best: usize = 0;
            var bd: f32 = 1e9;
            var i: usize = 0;

            while (i + 1 < river.len) : (i += 1) {
                const d = segDist(c[0], c[1], .{ river[i][0], river[i][1], river[i + 1][0], river[i + 1][1] });

                if (d < bd) {
                    bd = d;
                    best = i;
                }
            }

            break :blk best;
        };
        const dx = river[seg + 1][0] - river[seg][0];
        const dz = river[seg + 1][1] - river[seg][1];
        const yaw = std.math.atan2(dx, dz);
        const y = @max(t.height(c[0] + @cos(yaw) * 6, c[1] - @sin(yaw) * 6), t.height(c[0] - @cos(yaw) * 6, c[1] + @sin(yaw) * 6));

        b.putAt(kit.of(.bridge), vec(c[0], y - 0.35, c[1]), yaw, 1);
        api.box(b, c[0] - 2.6, water - 2, c[1] - 2.6, c[0] + 2.6, y + 0.15, c[1] + 2.6);
        claim(c[0], c[1], 6);
        put(b, .sign, c[0] + 6, c[1] + 5, yaw, 1);
    }
}

fn forestDensity(x: f32, z: f32) f32 {
    const e = rimEdge(x, z);

    if (api.arenaEdge(x, z) > reach - 4) return 0;

    if (1 - t.normal(x, z).y > 0.55) return 0.15;

    if (!dry(x, z, 3)) return 0;

    if (trailDist(x, z) < 4) return 0;

    const cm = clearingMask(x, z);
    const patch = t.smooth(0.3, 0.55, t.fbm(x * 0.022 + 11, z * 0.022 + 4));
    const glade = 1 - t.smooth(0.62, 0.7, t.fbm(x * 0.05 - 3, z * 0.05 + 7)) * 0.8;

    return (0.08 + 0.55 * patch * patch) * (1 - cm) * glade + t.smooth(def.play - 2, def.play + 10, e) * 0.7;
}

fn treeKind(b: *Builder, x: f32, z: f32) K {
    const wet = 1 - t.smooth(5, 18, @min(lakeDist(x, z), riverDist(x, z) - riverHalf(x, z)));
    const climb = t.smooth(1.5, 6, t.height(x, z)) * 0.45 + (1 - t.normal(x, z).y) * 2;
    const score = t.fbm(x * 0.012 - 20, z * 0.012 + 5) - 0.1 + t.smooth(def.play - 34, def.play - 4, rimEdge(x, z)) * 0.8 + climb - wet * 0.9;
    const conifer = t.smooth(0.25, 0.45, score);
    const roll = b.rng.next();

    if (roll < 0.04) return .dead;

    if (b.rng.next() < conifer) {
        return if (roll < 0.45) .pine else if (roll < 0.75) .pines else .young;
    }

    return if (roll < 0.3) .oak else if (roll < 0.72) .birch else if (roll < 0.86) .maple else .young;
}

fn stand(b: *Builder, cx: f32, cz: f32, edge: bool) void {
    const n = (if (edge) @as(usize, 3) else 2) + @as(usize, @intFromFloat(b.rng.next() * 2.99));
    const turn = b.rng.range(0, std.math.tau);
    var placed: usize = 0;
    var j: usize = 0;

    while (j < n + 3 and placed < n) : (j += 1) {
        const a = turn + @as(f32, @floatFromInt(j)) * 2.4 + b.rng.range(-0.5, 0.5);
        const d = if (j == 0) 0 else b.rng.range(2.6, 6.2);
        const px = cx + @cos(a) * d;
        const pz = cz + @sin(a) * d;

        if (forestDensity(px, pz) <= 0 or !open(px, pz, 2.2)) continue;

        const e = treeKind(b, px, pz);
        const fall = 1 - @as(f32, @floatFromInt(placed)) * 0.08;
        const s: f32 = fall * switch (e) {
            .oak => b.rng.range(1.4, 2.1),
            .birch => b.rng.range(1.2, 1.7),
            .maple => b.rng.range(1.3, 1.9),
            .pine => b.rng.range(1.1, 1.6),
            .pines => b.rng.range(0.9, 1.3),
            .young => b.rng.range(1.0, 1.5),
            else => b.rng.range(1.2, 1.5),
        };

        put(b, e, px, pz, b.rng.range(0, std.math.tau), s);
        placed += 1;
    }

    if (edge or placed == 0) return;

    const a = turn + 1.2;
    const ux = cx + @cos(a) * 4.5;
    const uz = cz + @sin(a) * 4.5;
    const under = b.rng.next();

    if (under < 0.3) {
        put(b, .fern, ux, uz, b.rng.range(0, 6), b.rng.range(1.0, 1.5));
        put(b, .fern, ux + 1.3, uz - 0.8, b.rng.range(0, 6), b.rng.range(0.8, 1.1));
    } else if (under < 0.55) {
        put(b, .bush, ux, uz, b.rng.range(0, 6), b.rng.range(0.9, 1.4));
    } else if (under < 0.68) {
        put(b, .fallen, ux, uz, b.rng.range(0, 6), b.rng.range(0.9, 1.1));
    } else if (under < 0.76) {
        put(b, .toadstool, ux, uz, b.rng.range(0, 6), b.rng.range(0.9, 1.3));
        put(b, .stump, ux + 1.4, uz + 0.6, b.rng.range(0, 6), 1);
    } else if (under < 0.86) {
        sink(b, .boulder, ux, uz, b.rng.range(0, 6), b.rng.range(0.8, 1.3), 0.3);
    }
}

fn forest(b: *Builder) void {
    var spots: [24][2]f32 = undefined;
    var n: usize = 0;
    var tries: usize = 0;

    while (tries < 12000 and n < spots.len) : (tries += 1) {
        const x = b.rng.range(-reach + 5, reach - 5);
        const z = b.rng.range(-reach + 5, reach - 5);
        const d = forestDensity(x, z);

        if (d < 0.12 or b.rng.next() > d * 1.4) continue;

        if (!open(x, z, 2.5)) continue;

        const edge = api.arenaEdge(x, z) > def.play - 4;
        const gap: f32 = if (edge) 12 else 17;
        var far = true;

        for (spots[0..n]) |p| {
            if ((p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) < gap * gap) far = false;
        }

        if (!far) continue;

        spots[n] = .{ x, z };
        stand(b, x, z, edge);

        if (!edge and grove_n < groves.len) {
            groves[grove_n] = .{ x, z };
            grove_n += 1;
        }

        n += 1;
    }
}

fn meadow(b: *Builder) void {
    const edge = def.play - 2;
    const area = 4 * edge * edge;
    const decor: usize = @intFromFloat(area / 1600);
    const covers: usize = @intFromFloat(area / 2600);
    var i: usize = 0;

    while (i < decor) : (i += 1) {
        const x = b.rng.range(-edge, edge);
        const z = b.rng.range(-edge, edge);

        if (!dry(x, z, 0.5) or trailDist(x, z) < 1.6 or !open(x, z, 0.3)) continue;

        const bloom = t.fbm(x * 0.05 + 13, z * 0.05 - 9);
        const roll = b.rng.next();

        if (bloom > 0.55) {
            put(b, .flower, x, z, b.rng.range(0, 6), b.rng.range(0.8, 1.3));
            put(b, .flower, x + b.rng.range(-1.5, 1.5), z + b.rng.range(-1.5, 1.5), b.rng.range(0, 6), b.rng.range(0.7, 1.1));
        } else if (roll < 0.5) {
            continue;
        } else if (roll < 0.86) {
            put(b, .fern, x, z, b.rng.range(0, 6), b.rng.range(0.8, 1.3));
        } else {
            put(b, .stone, x, z, b.rng.range(0, 6), b.rng.range(0.7, 1.2));
        }
    }

    i = 0;

    while (i < covers) : (i += 1) {
        const x = b.rng.range(-edge + 6, edge - 6);
        const z = b.rng.range(-edge + 6, edge - 6);

        if (!dry(x, z, 2) or trailDist(x, z) < 3.5 or !open(x, z, 2.5)) continue;

        const roll = b.rng.next();

        if (roll < 0.4) {
            sink(b, .boulder, x, z, b.rng.range(0, 6), b.rng.range(1, 1.7), 0.35);
            put(b, .bush, x + 2, z + 1, 0, 1);
        } else if (roll < 0.65) {
            put(b, .fallen, x, z, b.rng.range(0, 6), b.rng.range(1, 1.3));
            put(b, .fern, x + 1, z + 1.5, 0, 1.2);
        } else if (roll < 0.8) {
            sink(b, .spire, x, z, b.rng.range(0, 6), b.rng.range(0.7, 1.1), 0.4);
            sink(b, .rock, x + 2, z - 1, b.rng.range(0, 6), 1.2, 0.2);
        } else {
            put(b, .firewood, x, z, b.rng.range(0, 6), 1);
            put(b, .stump, x + 1.8, z + 0.6, 0, 1);
        }

        claim(x, z, 2);
    }
}

fn mouths(b: *Builder) void {
    var i: usize = 0;
    var was = api.arenaEdge(river[0][0], river[0][1]) >= def.play + 1;

    while (i + 1 < river.len) : (i += 1) {
        const dx = river[i + 1][0] - river[i][0];
        const dz = river[i + 1][1] - river[i][1];
        const len = @sqrt(dx * dx + dz * dz);
        var d: f32 = 0;

        while (d < len) : (d += 1) {
            const x = river[i][0] + dx * d / len;
            const z = river[i][1] + dz * d / len;
            const out = api.arenaEdge(x, z) >= def.play + 1;

            if (out == was) continue;

            was = out;

            const nx = dz / len;
            const nz = -dx / len;
            var o: f32 = -10;

            while (o <= 10) : (o += b.rng.range(4.2, 5.4)) {
                const px = x + nx * o + b.rng.range(-1.2, 1.2);
                const pz = z + nz * o + b.rng.range(-1.2, 1.2);
                const big = b.rng.range(1.3, 2.2);
                const low = api.world.lowest(px, pz, big * 1.6);

                if (t.height(px, pz) - low > big) continue;

                b.putAt(kit.of(.boulder), vec(px, low - big * 0.35, pz), b.rng.range(0, 6), big);
            }
        }
    }
}

fn trailside(b: *Builder) void {
    for (trails, 0..) |s, ti| {
        const dx = s[2] - s[0];
        const dz = s[3] - s[1];
        const len = @sqrt(dx * dx + dz * dz);
        var d: f32 = 6 + @as(f32, @floatFromInt(ti % 3)) * 4;

        while (d < len - 6) : (d += b.rng.range(44, 60)) {
            const u = d / len;
            const side: f32 = if (b.rng.next() < 0.5) 1 else -1;
            const x = s[0] + dx * u + dz / len * 3.6 * side;
            const z = s[1] + dz * u - dx / len * 3.6 * side;

            if (!open(x, z, 1) or !dry(x, z, 1)) continue;

            const roll = b.rng.next();

            if (roll < 0.15) {
                put(b, .lantern, x, z, std.math.atan2(dx, dz), 1);
            } else if (roll < 0.45) {
                put(b, .sign, x, z, std.math.atan2(dx, dz), 1);
            }
        }
    }
}

fn soft(x: f32, z: f32, pad: f32) bool {
    return dry(x, z, 0.6) and trailDist(x, z) > pad and open(x, z, 0.4) and api.arenaEdge(x, z) < def.play - 2;
}

fn tuck(b: *Builder, x: f32, z: f32) void {
    const roll = b.rng.next();

    if (roll < 0.18) {
        sink(b, .rock, x, z, b.rng.range(0, 6), b.rng.range(0.22, 0.36), 0.14);
    }
}

fn skirts(b: *Builder) void {
    for (lots[0..lot_n]) |l| {
        const c = @cos(l.yaw);
        const s = @sin(l.yaw);
        var side: usize = 0;

        while (side < 4) : (side += 1) {
            const along = if (side % 2 == 0) l.w else l.d;
            const off = (if (side % 2 == 0) l.d else l.w) + 0.55;
            const sg: f32 = if (side < 2) 1 else -1;
            var u = -along + b.rng.range(0.3, 1.2);

            while (u < along) : (u += b.rng.range(1.6, 3.0)) {
                const lx = if (side % 2 == 0) u else off * sg;
                const lz = if (side % 2 == 0) off * sg else u;
                const wx = l.x + lx * c + lz * s;
                const wz = l.z - lx * s + lz * c;

                if (side == 0 and @abs(u) < 1.6) continue;

                if (!dry(wx, wz, 0.5) or trailDist(wx, wz) < 1.8) continue;

                const roll = b.rng.next();

                if (roll < 0.25) {
                    put(b, .bush, wx, wz, b.rng.range(0, 6), b.rng.range(0.55, 0.8));
                } else if (roll < 0.45) {
                    sink(b, .rock, wx, wz, b.rng.range(0, 6), b.rng.range(0.28, 0.42), 0.12);
                }
            }
        }

        const back = -(l.d + 0.75);
        const bx = l.x + b.rng.range(-0.4, 0.4) * l.w * c + back * s;
        const bz = l.z - b.rng.range(-0.4, 0.4) * l.w * s + back * c;

        if (trailDist(bx, bz) > 2.4 and dry(bx, bz, 1) and b.rng.next() < 0.4) {
            put(b, .barrel, bx + 1.6 * c, bz - 1.6 * s, b.rng.range(0, 6), 1);
        }
    }
}

fn drop(b: *Builder, e: K, x: f32, z: f32, yaw: f32, r: f32) void {
    if (trailDist(x, z) < 2.4 or !dry(x, z, 1) or !open(x, z, r)) return;

    put(b, e, x, z, yaw, 1);
    claim(x, z, r);
}

fn ring(b: *Builder, kinds: []const K, cx: f32, cz: f32, r0: f32, r1: f32, n: usize) void {
    var i: usize = 0;
    var tries: usize = 0;

    while (i < n and tries < n * 10) : (tries += 1) {
        const a = b.rng.range(0, std.math.tau);
        const r = b.rng.range(r0, r1);
        const x = cx + @cos(a) * r;
        const z = cz + @sin(a) * r;

        if (trailDist(x, z) < 2.6 or !dry(x, z, 1) or !open(x, z, 0.9)) continue;

        put(b, kinds[i % kinds.len], x, z, b.rng.range(0, std.math.tau), b.rng.range(0.9, 1.1));
        claim(x, z, 0.9);
        i += 1;
    }
}

fn yards(b: *Builder) void {
    for ([_][4]f32{ .{ -44, 0, -32, 2 }, .{ -46, 16, -34, 18 }, .{ -30, 20, -20, 14 }, .{ -58, -40, -46, -38 }, .{ -58, -52, -48, -56 }, .{ -8, 50, 4, 48 } }) |w| {
        const mx = (w[0] + w[2]) * 0.5;
        const mz = (w[1] + w[3]) * 0.5;

        if (!open(mx, mz, 0.5)) continue;

        put(b, .lights, mx, mz, std.math.atan2(w[2] - w[0], w[3] - w[1]) + hp, 1);
    }

    ring(b, &.{ .stump, .roots, .stump, .fallen, .stump }, 42, -42, 9, 15, 7);
    ring(b, &.{ .barrel, .stump, .barrel }, -54, 56, 4.5, 7.5, 4);
    ring(b, &.{ .cooler, .barrel }, -52, -46, 13, 18, 3);
    ring(b, &.{ .barrel, .bench }, -40, 10, 14, 22, 3);
    ring(b, &.{ .roots, .stump }, 12, -56, 3, 7, 3);

    for (lots[0..lot_n]) |l| {
        const c = @cos(l.yaw);
        const s = @sin(l.yaw);

        drop(b, .barrel, l.x - (l.w + 0.8) * c + (l.d - 0.6) * s, l.z + (l.w + 0.8) * s + (l.d - 0.6) * c, b.rng.range(0, 6), 0.5);
    }
}

fn shoreline(b: *Builder) void {
    var a: f32 = 0;

    while (a < std.math.tau) : (a += b.rng.range(0.16, 0.3)) {
        if (@abs(a - 2.6) < 0.35) continue;

        const edge = lakeEdge(lake[0] + @cos(a) * 30, lake[1] + @sin(a) * 30);
        const r = edge + b.rng.range(1.2, 3.4);
        const x = lake[0] + @cos(a) * r;
        const z = lake[1] + @sin(a) * r;

        if (t.height(x, z) > water + 0.15 and trailDist(x, z) > 2.6 and open(x, z, 0.4)) {
            const roll = b.rng.next();

            if (roll < 0.35) {
                sink(b, .rock, x, z, b.rng.range(0, 6), b.rng.range(0.35, 0.55), 0.15);
            } else if (roll < 0.7) {
                put(b, .bush, x, z, b.rng.range(0, 6), b.rng.range(0.55, 0.8));
            } else if (roll < 0.82) {
                sink(b, .rock, x, z, b.rng.range(0, 6), b.rng.range(0.5, 0.8), 0.25);
            } else {
                put(b, .bush, x, z, b.rng.range(0, 6), b.rng.range(0.7, 1.0));
            }
        }

        if (b.rng.next() < 0.45) {
            const lr = edge - b.rng.range(1.5, 4.5);
            const lx = lake[0] + @cos(a) * lr;
            const lz = lake[1] + @sin(a) * lr;

            if (t.height(lx, lz) < water - 0.3) {
                b.putAt(kit.of(.lily), vec(lx, water + 0.03, lz), b.rng.range(0, 6), b.rng.range(0.8, 1.3));
            }
        }
    }
}

fn banks(b: *Builder) void {
    var i: usize = 0;

    while (i + 1 < river.len) : (i += 1) {
        const dx = river[i + 1][0] - river[i][0];
        const dz = river[i + 1][1] - river[i][1];
        const len = @sqrt(dx * dx + dz * dz);
        var d: f32 = b.rng.range(0, 3);

        while (d < len) : (d += b.rng.range(2.4, 4.2)) {
            const cx = river[i][0] + dx * d / len;
            const cz = river[i][1] + dz * d / len;
            var near = false;

            for (crossings) |q| {
                if ((q[0] - cx) * (q[0] - cx) + (q[1] - cz) * (q[1] - cz) < 64) near = true;
            }

            if (near or api.arenaEdge(cx, cz) > def.play - 3) continue;

            const sg: f32 = if (b.rng.next() < 0.5) 1 else -1;
            var o = riverHalf(cx, cz) + 0.6;
            var x = cx + dz / len * o * sg;
            var z = cz - dx / len * o * sg;
            var tries: usize = 0;

            while (t.height(x, z) < water + 0.15 and tries < 12) : (tries += 1) {
                o += 0.5;
                x = cx + dz / len * o * sg;
                z = cz - dx / len * o * sg;
            }

            if (trailDist(x, z) < 2.4 or !open(x, z, 0.4)) continue;

            const roll = b.rng.next();

            if (roll < 0.5) {
                sink(b, .rock, x, z, b.rng.range(0, 6), b.rng.range(0.3, 0.5), 0.15);
            } else if (roll < 0.8) {
                put(b, .bush, x, z, b.rng.range(0, 6), b.rng.range(0.55, 0.8));
            } else {
                sink(b, .rock, x, z, b.rng.range(0, 6), b.rng.range(0.45, 0.7), 0.25);
            }
        }
    }
}

fn verges(b: *Builder) void {
    for (trails) |s| {
        const dx = s[2] - s[0];
        const dz = s[3] - s[1];
        const len = @sqrt(dx * dx + dz * dz);
        var d: f32 = b.rng.range(1, 4);

        while (d < len) : (d += b.rng.range(2.6, 5.0)) {
            const sg: f32 = if (b.rng.next() < 0.5) 1 else -1;
            const o = b.rng.range(3.1, 4.2);
            const x = s[0] + dx * d / len + dz / len * o * sg;
            const z = s[1] + dz * d / len - dx / len * o * sg;

            if (trailDist(x, z) < 2.6 or !soft(x, z, 2.6)) continue;

            tuck(b, x, z);
        }
    }
}

fn understory(b: *Builder) void {
    for (groves[0..grove_n]) |g| {
        var j: usize = 0;
        const n = 4 + @as(usize, @intFromFloat(b.rng.next() * 3.99));

        while (j < n) : (j += 1) {
            const a = b.rng.range(0, std.math.tau);
            const r = b.rng.range(1.6, 6.5);
            const x = g[0] + @cos(a) * r;
            const z = g[1] + @sin(a) * r;

            if (!soft(x, z, 3)) continue;

            tuck(b, x, z);
        }
    }
}

fn patches(b: *Builder) void {
    var placed: usize = 0;
    var tries: usize = 0;

    while (placed < 48 and tries < 6000) : (tries += 1) {
        const x = b.rng.range(-def.play + 4, def.play - 4);
        const z = b.rng.range(-def.play + 4, def.play - 4);

        if (!soft(x, z, 3.5) or 1 - t.normal(x, z).y > 0.3) continue;

        placed += 1;
        put(b, .bush, x, z, b.rng.range(0, std.math.tau), b.rng.range(0.6, 0.95));

        var j: usize = 0;

        while (j < 3) : (j += 1) {
            const a = b.rng.range(0, std.math.tau);
            const r = b.rng.range(1.0, 2.4);

            tuck(b, x + @cos(a) * r, z + @sin(a) * r);
        }
    }
}

fn timberline(b: *Builder) void {
    var placed: usize = 0;
    var tries: usize = 0;

    while (placed < 34 and tries < 8000) : (tries += 1) {
        const x = b.rng.range(-def.half + 8, def.half - 8);
        const z = b.rng.range(-def.half + 8, def.half - 8);
        const e = api.arenaEdge(x, z);

        if (e < def.play + 9 or e > def.half - 8) continue;

        if (1 - t.normal(x, z).y > 0.5 or t.height(x, z) < water + 1) continue;

        if (!open(x, z, 5.5)) continue;

        claim(x, z, 5.5);
        placed += 1;

        const n = 2 + @as(usize, @intFromFloat(b.rng.next() * 2.99));
        var j: usize = 0;

        while (j < n) : (j += 1) {
            const a = b.rng.range(0, std.math.tau);
            const r = if (j == 0) 0 else b.rng.range(2.2, 6);
            const px = x + @cos(a) * r;
            const pz = z + @sin(a) * r;

            if (1 - t.normal(px, pz).y > 0.55) continue;

            const roll = b.rng.next();
            const e2: K = if (roll < 0.45) .pine else if (roll < 0.8) .pines else if (roll < 0.95) .young else .dead;

            sink(b, e2, px, pz, b.rng.range(0, std.math.tau), b.rng.range(1.0, 1.6), 0.3);
        }
    }
}

fn shadeProps(b: *Builder) void {
    for (b.placed.items) |pl| {
        const info = api.props.info(pl.kind);
        const ext = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;

        if (@abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 2.5) continue;

        switch (info.group) {
            .tree => splat(pl.pos.x, pl.pos.z, @max(ext * 0.6, 3), 0.5),
            .building => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 2, 12), 0.5),
            .rock => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 1, 8), 0.35),
            .street => if (ext > 1.5) splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.6, 1, 4), 0.3),
            .bush => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.6, 1, 3), 0.25),
            else => {},
        }
    }
}

fn build(b: *Builder) void {
    claim_n = 0;
    lot_n = 0;
    grove_n = 0;
    @memset(&shade_grid, 0);

    camp(b);
    lakeshore(b);
    logging(b);
    campground(b);
    outposts(b);
    mouths(b);
    trailside(b);
    meadow(b);
    forest(b);
    skirts(b);
    yards(b);
    shoreline(b);
    banks(b);
    verges(b);
    understory(b);
    timberline(b);
    patches(b);
    shadeProps(b);
}

fn keepDry(gpa: std.mem.Allocator, list: []api.Vec3) []api.Vec3 {
    var out: std.ArrayList(api.Vec3) = .empty;

    for (list) |p| {
        if (t.height(p.x, p.z) > water + 0.4) out.append(gpa, p) catch {};
    }

    return out.toOwnedSlice(gpa) catch list;
}

fn setSpots(gpa: std.mem.Allocator) void {
    wd.autoSpots(gpa, .{ .loot = 48, .vehicles = 6, .seed = 913 });

    var spawns: std.ArrayList(api.Vec3) = .empty;
    var yaws: std.ArrayList(f32) = .empty;

    for (wd.spawns, 0..) |p, i| {
        if (t.height(p.x, p.z) <= water + 0.4) continue;

        spawns.append(gpa, p) catch {};
        yaws.append(gpa, wd.spawn_yaws[i]) catch {};
    }

    if (spawns.items.len >= 3) {
        wd.spawns = spawns.toOwnedSlice(gpa) catch wd.spawns;
        wd.spawn_yaws = yaws.toOwnedSlice(gpa) catch wd.spawn_yaws;
    }

    wd.weapon_spots = keepDry(gpa, wd.weapon_spots);

    var cars: std.ArrayList(wd.Spot) = .empty;

    for (wd.vehicle_spots) |v| {
        if (t.height(v.pos.x, v.pos.z) > water + 0.4 and dry(v.pos.x, v.pos.z, 4)) cars.append(gpa, v) catch {};
    }

    wd.vehicle_spots = cars.toOwnedSlice(gpa) catch wd.vehicle_spots;
}
