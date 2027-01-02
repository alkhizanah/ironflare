const std = @import("std");
const api = @import("api.zig");
const k = @import("forest_kit.zig");

const t = api.terrain;
const wd = api.world;
const kit = k.kit;
pub const K = k.K;
pub const kindOf = kit.of;
const Builder = api.Builder;
const vec = api.vec;
const mix3 = api.mix3;
const hp = api.half_pi;

const water: f32 = -0.9;

pub const Hour = enum { day, dusk, dim };
pub var hour: Hour = .day;

const Paint = struct {
    shade: [3]f32,
    light: [3]f32,
    deep: [3]f32,
    dry: [3]f32,
    under: [3]f32,
    trodden: [3]f32,
    trodden_dry: [3]f32,
    verge: [3]f32,
    trail: [3]f32,
    trail_dry: [3]f32,
    rut: [3]f32,
    clearing: [3]f32,
    yard_turf: [3]f32,
    yard_edge: [3]f32,
    yard: [3]f32,
    pitch: [3]f32,
    hearth: [3]f32,
    hearth_dry: [3]f32,
    seat: [3]f32,
    seat_deep: [3]f32,
    beach: [3]f32,
    beach_wet: [3]f32,
    mud: [3]f32,
    mud_dry: [3]f32,
    bank: [3]f32,
    slope: [3]f32,
    granite: [3]f32,
    granite_dry: [3]f32,
    foot: [3]f32,
    ledge: [3]f32,
};

const day_paint: Paint = .{
    .shade = .{ 24, 39, 14 },
    .light = .{ 44, 60, 22 },
    .deep = .{ 16, 28, 11 },
    .dry = .{ 58, 70, 30 },
    .under = .{ 28, 42, 17 },
    .trodden = .{ 65, 57, 42 },
    .trodden_dry = .{ 85, 74, 57 },
    .verge = .{ 36, 50, 22 },
    .trail = .{ 67, 57, 48 },
    .trail_dry = .{ 104, 90, 77 },
    .rut = .{ 46, 40, 35 },
    .clearing = .{ 75, 62, 51 },
    .yard_turf = .{ 40, 55, 24 },
    .yard_edge = .{ 62, 54, 37 },
    .yard = .{ 92, 79, 67 },
    .pitch = .{ 72, 63, 46 },
    .hearth = .{ 77, 65, 54 },
    .hearth_dry = .{ 103, 87, 73 },
    .seat = .{ 66, 52, 38 },
    .seat_deep = .{ 50, 40, 30 },
    .beach = .{ 108, 94, 76 },
    .beach_wet = .{ 88, 76, 61 },
    .mud = .{ 52, 45, 36 },
    .mud_dry = .{ 78, 67, 53 },
    .bank = .{ 42, 51, 24 },
    .slope = .{ 37, 49, 23 },
    .granite = .{ 84, 76, 61 },
    .granite_dry = .{ 99, 89, 72 },
    .foot = .{ 92, 86, 66 },
    .ledge = .{ 35, 50, 21 },
};

const dim_paint: Paint = .{
    .shade = .{ 62, 84, 40 },
    .light = .{ 91, 118, 50 },
    .deep = .{ 46, 58, 35 },
    .dry = .{ 98, 112, 62 },
    .under = .{ 58, 68, 41 },
    .trodden = .{ 96, 91, 59 },
    .trodden_dry = .{ 114, 101, 79 },
    .verge = .{ 78, 92, 52 },
    .trail = .{ 120, 106, 85 },
    .trail_dry = .{ 138, 124, 104 },
    .rut = .{ 108, 92, 69 },
    .clearing = .{ 114, 102, 79 },
    .yard_turf = .{ 84, 100, 52 },
    .yard_edge = .{ 90, 97, 56 },
    .yard = .{ 138, 124, 104 },
    .pitch = .{ 102, 92, 60 },
    .hearth = .{ 118, 105, 84 },
    .hearth_dry = .{ 138, 124, 104 },
    .seat = .{ 109, 99, 76 },
    .seat_deep = .{ 90, 82, 64 },
    .beach = .{ 146, 130, 98 },
    .beach_wet = .{ 126, 110, 82 },
    .mud = .{ 68, 60, 47 },
    .mud_dry = .{ 104, 91, 69 },
    .bank = .{ 56, 66, 40 },
    .slope = .{ 62, 74, 44 },
    .granite = .{ 119, 120, 119 },
    .granite_dry = .{ 131, 129, 125 },
    .foot = .{ 131, 126, 115 },
    .ledge = .{ 68, 73, 45 },
};

const dusk_paint = blk: {
    var p = dim_paint;

    p.shade = .{ 47, 74, 36 };
    p.light = .{ 64, 94, 42 };
    p.deep = .{ 40, 60, 33 };
    p.dry = .{ 80, 90, 46 };
    p.slope = .{ 82, 88, 52 };
    p.ledge = .{ 126, 104, 76 };
    p.trail = .{ 124, 113, 82 };
    p.trail_dry = .{ 138, 125, 94 };
    p.rut = .{ 106, 95, 67 };
    p.yard = .{ 138, 125, 94 };
    p.hearth = .{ 122, 110, 80 };
    p.hearth_dry = .{ 138, 125, 94 };
    p.beach = .{ 154, 142, 110 };
    p.beach_wet = .{ 134, 121, 93 };
    p.mud_dry = .{ 108, 97, 74 };
    p.granite = .{ 134, 122, 111 };
    p.granite_dry = .{ 145, 132, 119 };
    p.foot = .{ 140, 129, 116 };

    break :blk p;
};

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
    .sun_light = .{ 0.83, 0.785, 0.71 },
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
        .sun_dir = .{ 0.15, 0.69, 0.99 },
        .sun_tint = .{ 1.11, 1.01, 0.88 },
        .grade_tint = .{ 1, 1, 1 },
        .grade_sat = 0.9,
        .fog = 0.0013,
        .fog_color = .{ 0.56, 0.65, 0.69 },
        .amb_sky = .{ 0.92, 0.95, 0.98 },
        .amb_ground = .{ 0.73, 0.75, 0.66 },
        .shade_tint = .{ 0.94, 0.99, 1.04 },
        .zenith = .{ 0.20, 0.31, 0.43 },
        .ao = 0.75,
        .sun_light = .{ 0.98, 0.84, 0.66 },
        .sky_fill = .{ 0.67, 0.75, 0.85 },
        .ground_fill = .{ 0.48, 0.48, 0.44 },
        .haze = 0.3,
        .sun_disk = 0.24,
        .fog_start = 60,
        .cloud_horizon = 0.23,
        .sun_elevation = 0.79,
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

const seat_cell: f32 = 0.5;
const seat_half: f32 = api.arena_half + 12;
const seat_n: comptime_int = @intFromFloat(seat_half * 2 / seat_cell);

var seat_grid: [seat_n * seat_n]u8 = @splat(0);

const Print = struct { x: f32, z: f32, yaw: f32, w: f32, d: f32, round: bool, reach: f32, weight: f32 };

fn press(p: Print) void {
    const c = @cos(p.yaw);
    const s = @sin(p.yaw);
    const r = @sqrt(p.w * p.w + p.d * p.d) + p.reach;
    const x0: i32 = @intFromFloat(@floor((p.x - r + seat_half) / seat_cell));
    const x1: i32 = @intFromFloat(@ceil((p.x + r + seat_half) / seat_cell));
    const z0: i32 = @intFromFloat(@floor((p.z - r + seat_half) / seat_cell));
    const z1: i32 = @intFromFloat(@ceil((p.z + r + seat_half) / seat_cell));
    var j = @max(z0, 0);

    while (j <= @min(z1, seat_n - 1)) : (j += 1) {
        var i = @max(x0, 0);

        while (i <= @min(x1, seat_n - 1)) : (i += 1) {
            const dx = @as(f32, @floatFromInt(i)) * seat_cell - seat_half - p.x;
            const dz = @as(f32, @floatFromInt(j)) * seat_cell - seat_half - p.z;
            const lx = @abs(dx * c - dz * s);
            const lz = @abs(dx * s + dz * c);
            const ox = @max(lx - p.w, 0);
            const oz = @max(lz - p.d, 0);
            const off = if (p.round) @max(@sqrt(dx * dx + dz * dz) - p.w, 0) else @sqrt(ox * ox + oz * oz);

            if (off >= p.reach) continue;

            const idx: usize = @intCast(j * seat_n + i);
            const v: u8 = @intFromFloat((1 - off / p.reach) * p.weight * 255);

            seat_grid[idx] = @max(seat_grid[idx], v);
        }
    }
}

fn contactAt(x: f32, z: f32) f32 {
    const fx = (x + seat_half) / seat_cell;
    const fz = (z + seat_half) / seat_cell;

    if (fx < 0 or fz < 0 or fx >= seat_n - 1 or fz >= seat_n - 1) return 0;

    const i: usize = @intFromFloat(fx);
    const j: usize = @intFromFloat(fz);
    const ux = fx - @as(f32, @floatFromInt(i));
    const uz = fz - @as(f32, @floatFromInt(j));
    const row0 = seat_grid[j * seat_n + i ..][0..2];
    const row1 = seat_grid[(j + 1) * seat_n + i ..][0..2];
    const a = std.math.lerp(@as(f32, @floatFromInt(row0[0])), @as(f32, @floatFromInt(row0[1])), ux);
    const c = std.math.lerp(@as(f32, @floatFromInt(row1[0])), @as(f32, @floatFromInt(row1[1])), ux);

    return std.math.lerp(a, c, uz) / 255;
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

const crossings = [_][3]f32{ .{ 29.8, 8.4, 0.6 }, .{ 7.6, -29.2, 0.4 }, .{ -30.9, -60.1, 0.5 } };

fn nearCrossing(x: f32, z: f32, from: f32, to: f32) f32 {
    var near: f32 = 0;

    for (crossings) |c| near = @max(near, t.smooth(to, from, @sqrt((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]))));

    return near;
}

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

        w = std.math.lerp(2.1, w, t.smooth(4, 16, d));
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

pub fn trailDist(x: f32, z: f32) f32 {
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

const footpath = [_][5]f32{
    .{ 33, 7.5, 48.5, 13.5, 1.0 },
    .{ 48.5, 13.5, 51.6, 20, 1.0 },
    .{ 51.6, 20, 53.4, 27, 1.0 },
    .{ 53.4, 27, 53.6, 35, 1.0 },
    .{ 53.6, 35, 57, 43, 1.0 },
    .{ 57, 43, 50, 60, 1.15 },
    .{ 25, -38.6, 41, -41, -0.2 },
    .{ 20.5, -32.3, 27.5, -32.3, 0.7 },
    .{ -11, 57, -20, 57, 0.7 },
    .{ -20, 57, -33, 57.5, 0.7 },
    .{ -33, 57.5, -44, 58, 0.58 },
    .{ -44, 58, -50.6, 56.7, 0.64 },
};

pub fn pathDist(x: f32, z: f32) f32 {
    return @min(trailDist(x, z), footpathDist(x, z));
}

fn footpathDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.23) * 0.9;
    const wz = z + @sin(x * 0.19) * 0.9;
    var best: f32 = 1000;

    for (footpath) |s| best = @min(best, segDist(wx, wz, s[0..4].*) + s[4]);

    return best;
}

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

    for ([_][5]f32{ .{ 62, -5, 4.3, 8, 13 }, .{ -26, 66, 0.6, 6.2, 8.2 } }) |lot| {
        const dx = x - lot[0];
        const dz = z - lot[1];
        const d2 = dx * dx + dz * dz;

        if (d2 < lot[4] * lot[4]) h = std.math.lerp(h, lot[2], t.smooth(lot[4], lot[3], @sqrt(d2)));
    }

    const ld = lakeDist(x, z);
    const bed = t.smooth(10, -6, ld);

    h = std.math.lerp(h, water - 1.1, bed);

    for (crossings) |c| {
        const d = @sqrt((x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]));

        h = std.math.lerp(h, c[2], t.smooth(12, 4.5, d));
    }

    const rd = riverDist(x, z) - riverHalf(x, z);
    const pinch = nearCrossing(x, z, 4, 10);
    const bank = t.smooth(5 - 3.6 * pinch, -2 + 0.4 * pinch, rd) * (1 - t.smooth(def.play - 6, def.play + 14, api.arenaEdge(x, z)));

    h = std.math.lerp(h, water - 1.1, bank);

    return h;
}

fn shore(x: f32, z: f32) f32 {
    if (api.arenaEdge(x, z) > def.play + 30) return -100;

    const d = (water - t.height(x, z)) * 4.5;

    return d + @max(d - 2.5, 0) * 1.6;
}

fn ground(x: f32, z: f32) api.Rgb {
    const paint = switch (hour) {
        .day => &day_paint,
        .dusk => &dusk_paint,
        .dim => &dim_paint,
    };
    const day = hour == .day;
    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);

    if (h < water - 0.6) return .{ 66, 66, 50 };

    const vary = 0.95 + t.fbm(x * 0.11, z * 0.11) * 0.1;
    const p1 = t.fbm(x * 0.03 + 11, z * 0.03 - 4);
    const p2 = t.fbm(x * 0.09 - 3, z * 0.09 + 8);
    const grit = t.fbm(x * 1.53 + 9, z * 1.53 - 12);
    const fray = t.fbm(x * 0.43 - 21, z * 0.43 + 6);
    const under = shadeAt(x, z);
    var c = mix3(paint.shade, paint.light, t.smooth(0.36, 0.64, p1 + (p2 - 0.47) * 0.5));

    c = mix3(c, paint.deep, t.smooth(0.42, 0.68, fray + (p2 - 0.47) * 0.5) * 0.5);
    c = mix3(c, paint.dry, t.smooth(0.48, 0.3, fray + (grit - 0.47) * 0.25) * t.smooth(0.36, 0.56, p1) * 0.45);
    c = mix3(c, paint.under, t.smooth(0.15, 0.6, under) * 0.7);

    if (day) {
        const clump = t.fbm(x * 0.21 + 4, z * 0.27 - 9) - t.fbm(x * 0.21 + 4 + 0.42, z * 0.27 - 9);
        const tuft = t.fbm(x * 1.25 + 4, z * 0.95 - 9) - t.fbm(x * 1.25 + 4 + 0.5, z * 0.95 - 9);
        const lit = std.math.clamp(1 - clump * 0.93 - tuft * 0.52, 0.73, 1.30);

        for (&c) |*channel| channel.* *= lit;
    }

    const td = pathDist(x, z);
    const line = td + (p2 - 0.5) * 1.25 + (fray - 0.47) * 0.48;
    const tread = line + ((fray - 0.47) * 2.3 + (grit - 0.47) * 1.8) * t.smooth(0.4, 2.2, td);
    const worn = t.smooth(0.45, 0.75, under) * t.smooth(0.46, 0.62, fray) * 0.8 * (1 - t.smooth(0.12, 0.3, slope));
    const trodden = mix3(paint.trodden, paint.trodden_dry, t.smooth(0.42, 0.56, grit));

    c = mix3(c, trodden, worn);
    c = mix3(c, paint.verge, 1 - t.smooth(2.6, 5.4, tread));
    const dust = if (day) t.smooth(0.28, 0.62, p2 * 0.45 + fray * 0.25 + grit * 0.3) else t.smooth(0.3, 0.46, p2 * 0.7 + fray * 0.22 + grit * 0.08);

    c = mix3(c, mix3(paint.trail, paint.trail_dry, dust), 1 - if (day) t.smooth(0.7, 2.7, tread) else t.smooth(0.9, 2.5, tread));
    if (day) c = mix3(c, paint.light, t.smooth(0.52, 0.6, grit * 0.65 + fray * 0.35) * t.smooth(0.1, 1.5, tread) * (1 - t.smooth(2.7, 5.4, tread)) * 0.8);

    const clod = if (day) std.math.clamp(1 - (t.fbm(x * 1.9 - 6, z * 1.9 + 3) - t.fbm(x * 1.9 - 6 + 0.5, z * 1.9 + 3)) * 1.1, 0.66, 1.34) else 1;
    // Two continuous, compressed tracks with a verge of loose stones and
    // small islands of grass. The centre survives where the trail is dry.
    const rut = 1 - t.smooth(0.11, 0.44, @abs(line - 0.86));
    const median = (1 - t.smooth(0.05, 0.6, line)) * t.smooth(0.45, 0.62, fray + (grit - 0.47) * 0.32);
    const gravel = t.smooth(0.6, 0.71, grit) * (1 - t.smooth(0.15, 0.8, @abs(tread - 1.36)));
    c = mix3(c, paint.verge, median * 0.68);
    c = mix3(c, paint.rut, rut * (0.36 + p1 * 0.45));
    c = mix3(c, paint.beach, gravel * 0.92);

    const cm = clearingMask(x, z);

    const yard = 1 - t.smooth(12.5, 18.5, @sqrt((x - 42) * (x - 42) + (z + 42) * (z + 42)) + (fray - 0.47) * 6);
    const patch = t.fbm(x * 0.17 - 5, z * 0.17 + 1) + (fray - 0.47) * 0.16 + (grit - 0.47) * 0.07;
    const spur = @min(segDist(x, z, .{ 41, -43, 45.5, -47 }), segDist(x, z, .{ 45.5, -47, 51, -50.5 })) + (p2 - 0.47) * 1.7 + (fray - 0.47) * 1.6 + (grit - 0.47) * 0.5;

    c = mix3(c, paint.clearing, cm * (1 - yard) * t.smooth(0.5, 0.64, fray * 0.6 + p2 * 0.4) * (1 - t.smooth(2, 4.6, tread)) * 0.7);

    const chips = t.smooth(0.36, 0.44, patch);

    c = mix3(c, paint.yard_turf, yard * t.smooth(0.47, 0.53, patch) * t.smooth(0.45, 1.7, td) * 0.55);
    c = mix3(c, paint.yard_edge, yard * (1 - t.smooth(1.1, 2.1, spur)) * 0.8);
    c = mix3(c, paint.yard, yard * (1 - if (day) t.smooth(0.5, 1.5, spur + (grit - 0.47) * 1.2) else t.smooth(0.8, 1.25, spur)));

    const pitch = 1 - t.smooth(8, 15, @sqrt((x + 52) * (x + 52) + (z + 46) * (z + 46)));

    c = mix3(c, paint.pitch, pitch * t.smooth(0.48, 0.62, fray) * 0.6);

    const hearth = @min((x + 38) * (x + 38) + (z - 8) * (z - 8), (x + 52) * (x + 52) + (z + 46) * (z + 46));
    const trampled = 1 - t.smooth(6, 49, hearth + (p2 - 0.5) * 18);

    c = mix3(c, mix3(paint.hearth, paint.hearth_dry, chips), trampled * 0.86);
    c = mix3(c, .{ 66, 62, 56 }, (1 - t.smooth(1, 8, hearth)) * 0.79);

    const seat = contactAt(x, z);

    if (seat > 0) {
        const edge = seat + if (day) (grit - 0.47) * 1.3 + (fray - 0.47) * 0.7 else (grit - 0.47) * 0.36;

        c = mix3(c, mix3(paint.seat, paint.seat_deep, seat), if (day) t.smooth(0.42, 1.05, edge) * 0.62 else t.smooth(0.34, 0.6, edge) * 0.92);
        c = mix3(c, .{ 40, 34, 27 }, if (day) t.smooth(0.7, 1, seat) * 0.4 else t.smooth(0.62, 1, seat) * 0.55);
    }

    const bx = lake[0] + @cos(@as(f32, 2.6)) * (lakeEdge(lake[0] + @cos(@as(f32, 2.6)) * 30, lake[1] + @sin(@as(f32, 2.6)) * 30) + 2);
    const bz = lake[1] + @sin(@as(f32, 2.6)) * (lakeEdge(lake[0] + @cos(@as(f32, 2.6)) * 30, lake[1] + @sin(@as(f32, 2.6)) * 30) + 2);
    const beach = 1 - t.smooth(5, 10, @sqrt((x - bx) * (x - bx) + (z - bz) * (z - bz)));

    c = mix3(c, mix3(paint.beach, paint.beach_wet, fray), beach * 0.85);

    const lift = h - water;

    if (lift < 1.8) {
        const chips_on_bank = t.fbm(x * 3.4 + 5, z * 3.4 - 21);
        const bank = lift + @max(lift - 0.62, 0) * 1.8 + (fray - 0.47) * 0.8 + (grit - 0.47) * 0.55 + (chips_on_bank - 0.47) * 0.4;
        const mud = mix3(paint.mud, paint.mud_dry, t.smooth(0.1, 0.85, bank));

        c = mix3(c, paint.bank, (1 - t.smooth(0.7, 1.15, bank)) * 0.7);
        c = mix3(c, mud, 1 - t.smooth(0.29, 0.82, bank));
        const shingle = (1 - t.smooth(0.09, 0.54, @abs(bank - 0.29))) * t.smooth(0.51, 0.65, chips_on_bank * 0.68 + grit * 0.32);
        c = mix3(c, mix3(paint.foot, paint.beach_wet, p2), shingle);
        const soaked = 1 - t.smooth(0.01, 0.24, lift + (fray - 0.47) * 0.65);
        c = mix3(c, paint.mud, soaked * 0.78);

        const grain = 1 + (chips_on_bank - 0.47) * (1 - t.smooth(0.25, 1.25, lift)) * 0.78;

        for (&c) |*channel| channel.* *= grain;
    }

    if (day and c[0] > c[1]) for (&c) |*channel| {
        channel.* *= clod;
    };

    const green = c[1] - @max(c[0] * 0.97, c[2] * 1.12);
    const seam = t.smooth(-9, 1, green) * (1 - t.smooth(5, 11, green));

    if (day) c = mix3(c, .{ c[0] * 0.68, c[1] * 0.72, c[2] * 0.68 }, seam);

    const rim = t.smooth(def.play - 14, def.half - 30, rimEdge(x, z));

    const dry_bank = t.smooth(0.32, 1.24, lift);

    c = mix3(c, paint.slope, t.smooth(0.18, 0.32, slope) * t.smooth(1.4, 4.2, td) * dry_bank * 0.65);

    const talus = t.smooth(0.38, 0.75, p1 + (p2 - 0.5) * 0.55) * rim;
    const face = t.smooth(0.32 + p1 * 0.16 - rim * 0.05, 0.54 + p1 * 0.18 - rim * 0.07, slope + (p2 - 0.42) * 0.33 * rim + talus * 0.22);
    const treeline = t.smooth(10, 28, h + (p1 - 0.5) * 25) * rim;
    const scree = t.smooth(0.28, 0.66, p2 + n.x * 0.15);
    const ledge = 0.35 + 0.65 * t.smooth(0.1, 0.3, slope);
    const bare = @max(face, treeline * (0.48 + scree * 0.52) * ledge);

    if (bare > 0) {
        const granite = mix3(paint.granite, paint.granite_dry, t.smooth(0.34, 0.62, p1));
        const sheer = t.smooth(0.3, 0.6, slope);
        const foot = (1 - t.smooth(3, 13, h + (p2 - 0.47) * 8)) * sheer;
        var rock = mix3(granite, paint.foot, foot * 0.6);
        const turf = if (day) t.smooth(0.3, 0.44, p2 * 0.55 + fray * 0.45) * (1 - t.smooth(0.58, 0.82, slope)) else t.smooth(0.43, 0.55, p2 * 0.55 + fray * 0.45) * (1 - t.smooth(0.39, 0.59, slope));

        const weight = bare * (1 - turf) * dry_bank;

        if (day) {
            const along = if (@abs(n.x) > @abs(n.z)) z * std.math.sign(n.x) else -x * std.math.sign(n.z);
            const bed = t.fbm((h * 0.894 + along * 0.447) * 0.035 + 17, (along * 0.894 - h * 0.447) * 0.3 + (fray - 0.47) * 0.5);

            for (&rock) |*channel| channel.* *= std.math.clamp(1 + (bed - 0.47) * 0.8, 0.76, 1.16);
        }

        const toe = t.smooth(0.05, 0.31, weight) * (1 - t.smooth(0.38, 0.67, weight));
        const chips_at_foot = t.smooth(0.43, 0.59, grit + (fray - 0.47) * 0.66);
        c = mix3(c, paint.ledge, t.smooth(0, 0.3, weight));
        c = mix3(c, mix3(paint.trodden, paint.foot, chips_at_foot), toe * (0.41 + 0.52 * chips_at_foot));
        c = mix3(c, rock, t.smooth(0.36, 0.61, weight + (grit - 0.47) * 0.49));

        if (day) {
            const shelf = t.fbm(x * 0.045 + z * 0.03 + 7, h * 0.4 + (x - z) * 0.05);

            c = mix3(c, paint.ledge, t.smooth(0.45, 0.56, shelf + (fray - 0.47) * 0.26) * (1 - t.smooth(0.7, 0.9, slope)) * 0.92);
        }
    }

    const ao = 1 - 0.32 * under;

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
    settle(b, e, x, z, yaw);
}

fn deck(e: K) f32 {
    return switch (e) {
        .logcabin => 0.87,
        .ranger => 0.75,
        .washhouse => 0.9,
        .aframe => 0.8,
        .hiproof => 0.7,
        .porch => 0.68,
        .woodshed => 0.87,
        .outhouse => 0.6,
        .leanto => 0.5,
        else => 0.4,
    };
}

fn floorAt(e: K, x: f32, z: f32, yaw: f32) f32 {
    const info = bld(e);
    const c = @cos(yaw);
    const s = @sin(yaw);
    var top: f32 = -1000;
    var low: f32 = 1000;

    for (0..7) |i| {
        for (0..7) |j| {
            const u = (@as(f32, @floatFromInt(i)) / 6 - 0.5) * info.w;
            const v = (@as(f32, @floatFromInt(j)) / 6 - 0.5) * info.d;
            const y = t.height(x + u * c + v * s, z - u * s + v * c);

            top = @max(top, y);
            low = @min(low, y);
        }
    }

    return @min(top + 0.06 - deck(e), low + 0.85);
}

fn settle(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    const info = bld(e);
    const y = floorAt(e, x, z, yaw);

    b.putAt(info.kind, vec(x, y, z), yaw, 1);

    for (info.blocks) |bl| {
        const r = wd.rotBox(x, z, yaw, bl[0], bl[1], bl[2], bl[3]);

        b.solid(.{ .box = .{ .min = vec(r[0], y - 0.5, r[1]), .max = vec(r[2], y + bl[4] + 0.1, r[3]) } });
    }
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    // Leave gaps in the path and meadow scatter without rerolling the grove.
    const sites = @import("sites.zig");
    const gap = switch (e) {
        .stump => sites.has(x, z, &.{
            .{ 31.5, -31.13 },  .{ 35.69, -37.87 }, .{ 44.99, -50.82 }, .{ 50.95, -44.01 },
            .{ 53.32, -38.06 },
        }),
        .cooler => sites.has(x, z, &.{ .{ -67, -51.15 }, .{ -65.6, -56.84 } }),
        .barrel => sites.has(x, z, &.{ .{ -52.7, -3.14 }, .{ -39.79, -10.23 }, .{ -60, 36.3 } }),
        .bench => sites.has(x, z, &.{ .{ -26.97, -4.77 }, .{ 7.84, 54.14 } }),
        else => false,
    };

    if (gap) return;

    b.put(kit.of(e), x, z, yaw, s);
}

fn sink(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32, d: f32) void {
    b.putAt(kit.of(e), vec(x, t.height(x, z) - d, z), yaw, s);
}

fn jit(b: *Builder, a: f32) f32 {
    return b.rng.range(-a, a);
}

pub fn dry(x: f32, z: f32, pad: f32) bool {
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
    house(b, .logcabin, -54, 12.5, hp);
    around(b, -54, 12.5, hp, 4.2, 4.9);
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

    for ([_][3]f32{ .{ -22.6, 8.3, 0.2 }, .{ -52, 22, 1.6 } }, 0..) |p, i| {
        put(b, .table, p[0], p[1], p[2], 1);

        if (i == 0) put(b, .cooler, p[0] + 1.4, p[1] + 1.4, 0.3, 1);
    }

    put(b, .lights, -38, 16, 0, 1);
    put(b, .lights, -30, 12, hp, 1);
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
        const rr = dr + 3.8 - @as(f32, @floatFromInt(i)) * 3.2;
        const x = lake[0] + @cos(dock_a) * rr;
        const z = lake[1] + @sin(dock_a) * rr;
        const yaw = std.math.atan2(@cos(dock_a), @sin(dock_a));

        b.putAt(kit.of(.dock), vec(x, water - 0.15, z), yaw + hp, 1);
        api.box(b, x - 1.7, water - 3, z - 1.7, x + 1.7, water + 0.75, z + 1.7);
    }

    const shore_x = lake[0] + @cos(dock_a) * (dr + 8);
    const shore_z = lake[1] + @sin(dock_a) * (dr + 8);

    put(b, .rack, shore_x, shore_z + 4, 0.2, 1);
    put(b, .firepit, shore_x - 4, shore_z - 2, 0, 1);
    put(b, .bench, shore_x - 4, shore_z + 1.6, std.math.pi, 1);
    put(b, .barrel, shore_x + 2.5, shore_z - 3.5, 2.2, 1);
    claim(shore_x, shore_z, 6);

    house(b, .washhouse, -0.9, 55.9, 0);
    around(b, -0.9, 55.9, 0, 4.8, 2.4);
    house(b, .aframe, -26, 66, std.math.pi);
    house(b, .porch, 62, -5, -hp);
    settle(b, .woodshed, 66, 12, 0);
    put(b, .firewood, 61, 8, 0.4, 1);
    put(b, .dome, 48, -10, 0.3, 1);
    put(b, .firepit, 54, -4, 0, 1);
    put(b, .bench, 54, 0, std.math.pi, 1);
}

fn logging(b: *Builder) void {
    const cx: f32 = 42;
    const cz: f32 = -42;

    house(b, .woodshed, cx + 2, cz + 13.25, 0);
    house(b, .hiproof, cx + 16, cz - 8, -hp);
    around(b, cx + 16, cz - 8, -hp, 4.8, 2.4);
    put(b, .cordwood, cx - 10, cz - 10, 0.5, 1);
    put(b, .firewood, cx + 4, cz - 18, 1, 1);

    for ([_][3]f32{ .{ -21, 8.4, 0 }, .{ -18.3, 8.6, 0.05 }, .{ -15.6, 8.3, -0.04 } }) |p| put(b, .cordwood, cx + p[0], cz + p[1], p[2], 1);

    for ([_][3]f32{ .{ -5.5, -4, 0.3 }, .{ 0.5, -9, 0.12 } }) |p| put(b, .logpile, cx + p[0], cz + p[1], p[2], 1);

    scatterIn(b, &.{ .stump, .roots, .stump }, 5, cx - 4, cz + 2, 12, 0.6, 0.78);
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

        if (i % 2 == 0) {
            const offset: f32 = if (e == .walltent) 4.25 else 3;
            put(b, .table, p[0] + offset * @cos(p[2]), p[1] - offset * @sin(p[2]), p[2], 1);
        }
    }

    put(b, .firepit, cx, cz, 0, 1);
    put(b, .tripod, cx, cz, 0.2, 1);
    claim(cx, cz, 3);
    house(b, .outhouse, cx - 18, cz - 12, hp);
    put(b, .kiosk, cx + 10, cz + 4, 0.8, 1);
    put(b, .lights, cx, cz + 7, 0, 1);
}

fn outposts(b: *Builder) void {
    house(b, .lookout, -54, 56, 0.3);
    around(b, -54, 56, 0.3, 3.4, 3.4);
    sink(b, .spire, -46, 50, 0.7, 1.5, 2.8);
    sink(b, .spire, -62, 44, 2.6, 1.2, 2.2);
    sink(b, .boulder, -44, 62, 1.9, 1.1, 0.35);

    house(b, .leanto, 12, -56, hp);
    put(b, .firepit, 6, -54, 0, 1);
    claim(6, -54, 2);
    sink(b, .spire, 18, -60, 1.2, 1.3, 2.4);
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
        const nx = @cos(yaw);
        const nz = -@sin(yaw);
        const y = c[2];
        var step: f32 = -2.8;

        b.putAt(kit.of(.bridge), vec(c[0], y - 0.4, c[1]), yaw, 1);

        while (step < 3) : (step += 1.4) {
            const x = c[0] + nx * step;
            const z = c[1] + nz * step;

            api.box(b, x - 1.1, y - 0.3, z - 1.1, x + 1.1, y + 0.02, z + 1.1);
        }

        for ([_]f32{ -1, 1 }) |side| {
            step = -3.2;

            while (step < 3.3) : (step += 0.8) {
                const x = c[0] + nx * step - nz * side;
                const z = c[1] + nz * step + nx * side;

                api.box(b, x - 0.45, y - 0.3, z - 0.45, x + 0.45, y + 0.02, z + 0.45);
            }

            step = -3.3;

            while (step < 3.4) : (step += 0.55) {
                const x = c[0] + nx * step - nz * side * 1.46;
                const z = c[1] + nz * step + nx * side * 1.46;

                api.box(b, x - 0.2, y - 0.4, z - 0.2, x + 0.2, y + 1.17, z + 0.2);
            }
        }

        claim(c[0], c[1], 6);
        put(b, .sign, c[0] + nx * 5.2 - nz * 2.4, c[1] + nz * 5.2 + nx * 2.4, yaw - std.math.pi / 4.0, 1.15);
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

    return if (roll < 0.3) .oak else if (roll < 0.72) .birch else if (roll < 0.86) .oak else .young;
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
        put(b, .toadstool, ux, uz, b.rng.range(0, 6), b.rng.range(0.22, 0.34));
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
            put(b, if (roll < 0.78) .fern else .flower, x, z, b.rng.range(0, 6), b.rng.range(0.8, 1.3));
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

        const e = kinds[i % kinds.len];
        const s: f32 = if (e == .stump or e == .roots) 0.68 else 1;

        put(b, e, x, z, b.rng.range(0, std.math.tau), s * b.rng.range(0.9, 1.1));
        claim(x, z, 0.9);
        i += 1;
    }
}

fn yards(b: *Builder) void {
    for ([_][4]f32{ .{ -44, 0, -32, 2 }, .{ -46, 16, -34, 18 }, .{ -30, 20, -20, 14 }, .{ -58, -52, -48, -56 }, .{ -8, 50, 4, 48 } }) |w| {
        const mx = (w[0] + w[2]) * 0.5;
        const mz = (w[1] + w[3]) * 0.5;

        if (!open(mx, mz, 0.5)) continue;

        put(b, .lights, mx, mz, std.math.atan2(w[2] - w[0], w[3] - w[1]) + hp, 1);
    }

    ring(b, &.{ .stump, .roots, .stump, .stump, .stump }, 42, -42, 9, 15, 7);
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
                b.putAt(kit.of(.lily), vec(lx, water + 0.03, lz), b.rng.range(0, 6), b.rng.range(0.36, 0.6));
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

    while (placed < 58 and tries < 16000) : (tries += 1) {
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

const vistas = [_][3]f32{
    .{ -20.5, 4, 7 },
    .{ -33.5, -19.9, 6 },
    .{ -23.9, 59.2, 4 },
    .{ -25.5, 55.4, 3 },
    .{ 53.5, 22.5, 7 },
    .{ 6.5, 54.5, 5 },
    .{ 4, 23.8, 5 },
    .{ 25, -30.5, 5 },
};

fn clearView(b: *Builder) void {
    const tall = [_]K{ .oak, .birch, .maple, .pine, .pines, .young, .dead, .boulder, .stump, .roots };
    var i: usize = 0;

    while (i < b.placed.items.len) {
        const pl = b.placed.items[i];
        var gone = false;

        for (tall) |e| {
            if (pl.kind != kit.of(e)) continue;

            for (vistas) |v| {
                const dx = pl.pos.x - v[0];
                const dz = pl.pos.z - v[1];

                gone = gone or dx * dx + dz * dz < v[2] * v[2];
            }
        }

        if (gone) unblock(b, b.placed.orderedRemove(i).pos) else i += 1;
    }
}

fn unblock(b: *Builder, pos: api.Vec3) void {
    for (b.solids.items, 0..) |piece, i| {
        const at: [2]f32 = switch (piece.shape) {
            .cylinder => |c| .{ c.base.x, c.base.z },
            .box => |c| .{ (c.min.x + c.max.x) * 0.5, (c.min.z + c.max.z) * 0.5 },
            else => continue,
        };
        const slack: f32 = if (piece.shape == .box) 0.6 else 0.01;

        if (@abs(at[0] - pos.x) > slack or @abs(at[1] - pos.z) > slack) continue;

        _ = b.solids.orderedRemove(i);

        return;
    }
}

fn scenery(b: *Builder) void {
    put(b, .walltent, -21.5, 48.4, 2.75, 1);
    put(b, .walltent, -28.5, 48.6, 3.25, 1);
    put(b, .barrel, 15.6, 52.6, 0.6, 1);

    for ([_][4]f32{ .{ 5.5, -19.5, 1.45, 0 }, .{ -1.8, -14.6, 1.3, 1 }, .{ -11, -27.2, 1.4, 2 } }) |p| put(b, .birch, p[0], p[1], p[3] * 1.7, p[2]);

    put(b, .birch, 39, -21.5, 0.8, 2.1);
    put(b, .barrel, 40.45, -29.25, 0.7, 0.95);
    put(b, .bush, 28.8, -66.7, 1.1, 0.5);
    put(b, .pine, -33.7, 50.3, 0.7, 1);
    put(b, .cordwood, 35, -60.6, 0.35, 1.1);

    sink(b, .boulder, 41.5, -58.6, 0.7, 1.0, 0.3);
    sink(b, .spire, 57.6, 31.6, 0.9, 0.94, 0.85);
    sink(b, .rock, 56.6, 29.8, 2.1, 1.12, 0.37);

    const px: f32 = -20.2;
    const pz: f32 = 3.4;

    b.putAt(kit.of(.platform), vec(px, t.height(px, pz) + 0.06, pz), 0.5, 1);
    api.box(b, px - 1.35, t.height(px, pz) - 1, pz - 1.2, px + 1.35, t.height(px, pz) + 0.59, pz + 1.2);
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

fn seatProps(b: *Builder) void {
    for (b.placed.items) |pl| {
        const info = api.props.info(pl.kind);

        if (@abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 1.2) continue;

        const w = (info.max[0] - info.min[0]) * 0.5 * pl.scale;
        const d = (info.max[2] - info.min[2]) * 0.5 * pl.scale;
        var print: Print = .{ .x = pl.pos.x, .z = pl.pos.z, .yaw = pl.yaw, .w = w, .d = d, .round = false, .reach = std.math.clamp(@min(w, d) * 1.1, 0.35, 0.75), .weight = 1 };

        for (k.buildings) |known| {
            if (known.kind != pl.kind) continue;

            print.w = known.w * 0.5;
            print.d = known.d * 0.5;
        }

        if (info.group == .tree) {
            print = .{ .x = pl.pos.x, .z = pl.pos.z, .yaw = 0, .w = 0.3 * pl.scale, .d = 0.3 * pl.scale, .round = true, .reach = if (pl.kind == kit.of(.bush)) 0.7 else 1.3, .weight = if (pl.kind == kit.of(.bush)) 0.5 else 0.8 };
        } else if (info.group == .rock) {
            print.w *= 0.72;
            print.d *= 0.72;
            print.round = w < d * 1.4 and d < w * 1.4;
            print.weight = if (@min(w, d) < 0.5) 0.4 else 0.85;
        } else if (info.group == .street) {
            const thin = pl.kind == kit.of(.lights) or pl.kind == kit.of(.sign) or pl.kind == kit.of(.lantern) or pl.kind == kit.of(.dock) or pl.kind == kit.of(.bridge);

            if (thin) continue;

            print.round = pl.kind == kit.of(.stump) or pl.kind == kit.of(.roots) or pl.kind == kit.of(.barrel) or pl.kind == kit.of(.well);

            if (print.round) print.w = @min(w, d) * 0.85;
        } else if (info.group != .building) continue;

        press(print);
    }
}

fn build(b: *Builder) void {
    claim_n = 0;
    lot_n = 0;
    grove_n = 0;
    @memset(&shade_grid, 0);
    @memset(&seat_grid, 0);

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
    clearView(b);
    scenery(b);
    api.bed(b, &.{ kit.of(.rock), kit.of(.boulder), kit.of(.fallen), kit.of(.logpile), kit.of(.roots), kit.of(.dome), kit.of(.tent), kit.of(.walltent), kit.of(.firewood), kit.of(.cordwood), kit.of(.table), kit.of(.bench), kit.of(.kiosk) }, 1);

    const sill = floorAt(.porch, 62, -5, -hp) + 0.77;
    for ([_]f32{ -9.4, -7.4, -2.9 }) |z| b.putAt(kit.of(.firewood), vec(59.6, sill, z), hp, 0.95);

    shadeProps(b);
    seatProps(b);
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
