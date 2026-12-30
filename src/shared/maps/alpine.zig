const std = @import("std");
const api = @import("api.zig");
const k = @import("alpine_kit.zig");
const jumppads = @import("../jumppads.zig");

const t = api.terrain;
const kit = k.kit;
const K = k.K;
const Builder = api.Builder;
const vec = api.vec;
const mix3 = api.mix3;
const hp = api.half_pi;

const rim: f32 = 40;

pub const def: api.Def = .{
    .name = "Alpine",
    .note = "Ski village and lift line",
    .tint = .{ 200, 214, 230 },
    .ready = true,
    .half = api.arena_half + rim,
    .play = api.arena_half,
    .facet = 2.5,
    .height = height,
    .ground = ground,
    .build = build,
    .spots = placeSpots,
    .props = &k.table,
    .layers = true,
    .uv_scale = 64,
    .palette = .{
        .sun_dir = .{ -0.48, 0.68, 0.55 },
        .sun_tint = .{ 1.12, 1.05, 0.96 },
        .grade_tint = .{ 1.01, 1.0, 1.01 },
        .grade_sat = 1.08,
        .fog = 0.00225,
        .fog_color = .{ 0.64, 0.71, 0.78 },
        .amb_sky = .{ 0.82, 0.94, 1.2 },
        .amb_ground = .{ 0.86, 0.9, 1.0 },
        .shade_tint = .{ 0.94, 0.98, 1.05 },
        .zenith = .{ 0.08, 0.19, 0.44 },
        .ao = 0.9,
        .sun_light = .{ 0.88, 0.864, 0.85 },
        .sky_fill = .{ 0.69, 0.75, 0.83 },
        // Snow reflects the blue skylight back under eaves and lift cabins.
        .ground_fill = .{ 0.87, 0.88, 0.91 },
        .haze = 0.5,
        .fog_start = 26,
        .cloud_horizon = 0.215,
        .sky = "alpine_day",
        .sky_sun = 0.66,
        .sky_blend = 0.9,
    },
    .backdrop = .{ 214, 222, 234 },
    .grip = 0.8,
    .scatter = .{ .flowers = 0, .litter = 0, .pebbles = 0.15 },
};

const cell: f32 = 2;
const grid_half: f32 = api.arena_half + rim;
const grid_n: comptime_int = @intFromFloat(grid_half * 2 / cell + 1);

var shade_grid: [grid_n * grid_n]f32 = @splat(0);

const Claim = struct { x: f32, z: f32, r: f32 };

var claims: [1024]Claim = undefined;
var claim_n: usize = 0;

fn claim(x: f32, z: f32, r: f32) void {
    if (claim_n >= claims.len) return;

    claims[claim_n] = .{ .x = x, .z = z, .r = r };
    claim_n += 1;
}

const Footprint = struct { info: api.Building, x: f32, z: f32, c: f32, s: f32 };

var footprints: [64]Footprint = undefined;
var footprint_n: usize = 0;

fn wallDist(x: f32, z: f32) f32 {
    var best: f32 = 100;

    for (footprints[0..footprint_n]) |f| {
        const dx = x - f.x;
        const dz = z - f.z;

        if (@abs(dx) > 16 or @abs(dz) > 16) continue;

        const lx = dx * f.c - dz * f.s;
        const lz = dx * f.s + dz * f.c;

        for (f.info.blocks) |bl| {
            const ox = @max(bl[0] - lx, lx - bl[2], 0);
            const oz = @max(bl[1] - lz, lz - bl[3], 0);

            best = @min(best, @sqrt(ox * ox + oz * oz));
        }
    }

    return best;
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

const ctrl = [_][2]f32{ .{ -96, -80 }, .{ -84, -72 }, .{ -52, -48 }, .{ -26, -34 }, .{ 0, -20 }, .{ 18, -2 }, .{ 30, 22 }, .{ 38, 48 }, .{ 42, 82 }, .{ 44, 96 } };
const seg_n = 8;
const road_n = (ctrl.len - 3) * seg_n + 1;
const road_half: f32 = 4.3;

fn spline(a: f32, b: f32, c: f32, d: f32, u: f32) f32 {
    return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u * u * u);
}

const road_pts: [road_n][2]f32 = blk: {
    var p: [road_n][2]f32 = undefined;
    var n: usize = 0;

    for (0..ctrl.len - 3) |i| {
        for (0..seg_n) |j| {
            const u = @as(f32, @floatFromInt(j)) / seg_n;

            p[n] = .{ spline(ctrl[i][0], ctrl[i + 1][0], ctrl[i + 2][0], ctrl[i + 3][0], u), spline(ctrl[i][1], ctrl[i + 1][1], ctrl[i + 2][1], ctrl[i + 3][1], u) };
            n += 1;
        }
    }

    p[n] = ctrl[ctrl.len - 2];

    break :blk p;
};

const road_s: [road_n]f32 = blk: {
    var s: [road_n]f32 = undefined;

    s[0] = 0;

    for (1..road_n) |i| {
        const dx = road_pts[i][0] - road_pts[i - 1][0];
        const dz = road_pts[i][1] - road_pts[i - 1][1];

        s[i] = s[i - 1] + @sqrt(dx * dx + dz * dz);
    }

    break :blk s;
};

const RoadHit = struct { d: f32, lat: f32, s: f32 };

fn roadInfo(x: f32, z: f32) RoadHit {
    var best: RoadHit = .{ .d = 1000, .lat = 1000, .s = 0 };

    for (0..road_n - 1) |i| {
        const a = road_pts[i];
        const c = road_pts[i + 1];

        if (@abs(x - a[0]) > best.d + 16 and @abs(z - a[1]) > best.d + 16) continue;

        const dx = c[0] - a[0];
        const dz = c[1] - a[1];
        const l2 = dx * dx + dz * dz;
        const u = std.math.clamp(((x - a[0]) * dx + (z - a[1]) * dz) / l2, 0, 1);
        const qx = a[0] + dx * u - x;
        const qz = a[1] + dz * u - z;
        const d = @sqrt(qx * qx + qz * qz);

        if (d < best.d) {
            const l = @sqrt(l2);
            const side: f32 = if (dx * (z - a[1]) - dz * (x - a[0]) >= 0) 1 else -1;

            best = .{ .d = d, .lat = d * side, .s = road_s[i] + u * l };
        }
    }

    return best;
}

const RoadPoint = struct { x: f32, z: f32, tx: f32, tz: f32 };

fn roadAt(s: f32) RoadPoint {
    var i: usize = 0;

    while (i + 2 < road_n and road_s[i + 1] < s) : (i += 1) {}

    const a = road_pts[i];
    const c = road_pts[i + 1];
    const l = road_s[i + 1] - road_s[i];
    const u = std.math.clamp((s - road_s[i]) / l, 0, 1);

    return .{ .x = a[0] + (c[0] - a[0]) * u, .z = a[1] + (c[1] - a[1]) * u, .tx = (c[0] - a[0]) / l, .tz = (c[1] - a[1]) / l };
}

const paths = [_][4]f32{
    .{ -26, -34, -18, -23 },
    .{ -44, -43, -55, -8 },
    .{ -55, -8, -49, 22 },
    .{ 17, -4, 44, -20 },
    .{ 44, -20, 59, -25 },
    .{ 39, 58, -8, 62 },
    .{ -7, -25, 7, -53 },
    .{ 7, -53, 39, -57 },
};

fn pathDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.11) * 1.2;
    const wz = z + @sin(x * 0.09) * 1.2;
    var best: f32 = 1000;

    for (paths) |s| best = @min(best, segDist(wx, wz, s));

    return best;
}

fn pisteX(z: f32) f32 {
    return 20 + 8 * @sin(z * 0.035);
}

fn pisteDist(x: f32, z: f32) f32 {
    const along = t.smooth(-34, -22, z);

    return @abs(x - pisteX(z)) + (1 - along) * 60;
}

const mounds = [_][4]f32{
    .{ -6, -4, 7, 2.2 }, .{ 12, 5, 6, 1.8 }, .{ 30, -6, 7, 2.4 }, .{ 48, 4, 6, 2 },
};

fn moundAt(x: f32, z: f32) f32 {
    var h: f32 = 0;

    for (mounds) |m| {
        const dx = x - (pisteX(m[0]) + m[1]);
        const dz = (z - m[0]) * 0.7;
        const d = @sqrt(dx * dx + dz * dz);

        h = @max(h, m[3] * (1 - t.smooth(0, m[2], d)));
    }

    return h;
}

fn villageMask(x: f32, z: f32) f32 {
    const dx = @max(-def.play - 1 - x, x - def.play - 1, 0);
    const dz = @max(-def.play - 7 - z, z + 12, 0);

    return 1 - t.smooth(0, 14, @sqrt(dx * dx + dz * dz));
}

const pond = [3]f32{ 56, -6, 12 };

fn pondDist(x: f32, z: f32) f32 {
    return @sqrt((x - pond[0]) * (x - pond[0]) + (z - pond[1]) * (z - pond[1])) - pond[2];
}

fn rise(x: f32, z: f32) f32 {
    return 6 * t.smooth(-14, def.play - 3, z) * (1 - 0.45 * t.smooth(30, def.play, x));
}

fn rimEdge(x: f32, z: f32) f32 {
    return @max(@abs(x), @abs(z)) + (t.fbm(x * 0.02 + 5, z * 0.02 - 3) - 0.45) * 12;
}

fn bell(v: f32, c: f32, w: f32) f32 {
    const q = (v - c) / w;

    return @exp(-q * q);
}

fn notch(x: f32, z: f32) f32 {
    const sw = @sqrt((x + 94) * (x + 94) + (z + 80) * (z + 80));
    const north = @sqrt((x - 43) * (x - 43) + (z - 94) * (z - 94));
    const sunset = @sqrt((x - 67) * (x - 67) + (z - 106) * (z - 106));
    const beside = @sqrt((x + 52) * (x + 52) + (z - 108) * (z - 108));

    return @max(0.75 - 0.75 * t.smooth(14, 44, beside), 1 - t.smooth(12, 38, sw), 1 - t.smooth(10, 42, north), 1 - t.smooth(12, 38, sunset));
}

fn loft(x: f32, z: f32) f32 {
    return 1 - t.smooth(35, 65, z) * (1 - 0.5 * t.smooth(-10, 40, x));
}

fn iceDome(x: f32, z: f32) f32 {
    return (1 - t.smooth(30, 50, @abs(x - 1))) * t.smooth(66, 80, z);
}

fn mountains(x: f32, z: f32) f32 {
    const e = rimEdge(x, z);

    if (e < def.play - 2) return 0;

    const along = t.fbm(x * 0.0105 + 9, z * 0.0105 + 2);
    const ridged = 1 - @abs(2 * t.fbm(x * 0.021 + 4, z * 0.021 - 6) - 1);
    const crags = 1 - @abs(2 * t.fbm(x * 0.06 - 4, z * 0.06 + 6) - 1);
    const foot = bell(e, def.play + 11, 6) * (4.5 + 7 * t.fbm(x * 0.035 - 2, z * 0.035 + 7));
    const m = t.smooth(def.play + 10, def.half + 2, e);
    const peak = t.smooth(0.5, 0.8, along);
    const tall = loft(x, z);
    const crest = 11 + 10 * along + 15 * peak * ridged * ridged + 4 * crags + tall * (4 + 7 * along + 10 * peak * ridged * ridged + 4 * crags);
    const dome = iceDome(x, z);
    const bulge = 9 + 9.5 * (1 - t.smooth(4, 52, @abs(x - 1))) + 3.5 * crags;
    const main = std.math.lerp(m * crest, t.smooth(def.play + 12, def.play + 29, e) * bulge, dome);
    const shoulder = t.smooth(def.play - 2, def.play + 6, e) * 1.5;

    return (@max(foot, main) + shoulder + crags * m * (1.5 + 2.1 * tall)) * (1 - 0.55 * notch(x, z));
}

const Pad = struct { x: f32, z: f32, yaw: f32, w: f32, d: f32, y: f32 };

const pads = [_]Pad{
    .{ .x = 11.70, .z = 7.98, .yaw = 2.1117, .w = 4.78, .d = 4.60, .y = 0.85 },
    .{ .x = 38.78, .z = 12.29, .yaw = -1.1759, .w = 4.01, .d = 3.66, .y = 1.42 },
    .{ .x = 19.65, .z = 28.67, .yaw = 1.9454, .w = 4.60, .d = 4.80, .y = 2.80 },
    .{ .x = 48.82, .z = 38.34, .yaw = -1.3318, .w = 5.10, .d = 5.08, .y = 3.48 },
    .{ .x = 26.37, .z = 56.89, .yaw = 1.7114, .w = 5.25, .d = 5.60, .y = 5.25 },
    .{ .x = 52.04, .z = 65.88, .yaw = -1.4741, .w = 4.01, .d = 3.66, .y = 4.75 },
    .{ .x = 56.71, .z = 18.00, .yaw = -1.5708, .w = 2.38, .d = 2.38, .y = 2.18 },
    .{ .x = 62.00, .z = 50.00, .yaw = 0, .w = 2.60, .d = 2.60, .y = 3.66 },
    .{ .x = -46.00, .z = 58.00, .yaw = 0, .w = 4.01, .d = 3.66, .y = 5.65 },
    .{ .x = -58.00, .z = 54.00, .yaw = 0, .w = 2.60, .d = 2.60, .y = 6.30 },
    .{ .x = -60.00, .z = 4.00, .yaw = 1.5708, .w = 3.72, .d = 4.25, .y = 1.95 },
    .{ .x = -48.00, .z = 30.00, .yaw = 0, .w = 5.25, .d = 5.60, .y = 3.55 },
};

fn level(x: f32, z: f32, h: f32, road_gap: f32) f32 {
    var out = h;

    for (pads) |p| {
        const dx = x - p.x;
        const dz = z - p.z;

        if (@abs(dx) > 14 or @abs(dz) > 14) continue;

        const c = @cos(p.yaw);
        const s = @sin(p.yaw);
        const ox = @max(@abs(dx * c - dz * s) - p.w, 0);
        const oz = @max(@abs(dx * s + dz * c) - p.d, 0);
        const near = 1 - t.smooth(1.8, 6, @sqrt(ox * ox + oz * oz));

        out = std.math.lerp(out, p.y, near * t.smooth(road_half, road_half + 2.2, road_gap));
    }

    return out;
}

const rim_rocks = [_][4]f32{
    .{ -65.5, -79.1, 4.6, 0.72 },
    .{ -1.6, -79.6, 5.1, 0.72 },
    .{ 56.8, -79.9, 5.4, 0.72 },
    .{ -68.9, 79.1, 4.5, 0.72 },
    .{ -19.5, 79.1, 4.6, 0.72 },
    .{ -80.0, -14.6, 5.5, 0.72 },
    .{ -78.2, 33.2, 3.5, 0.72 },
    .{ 79.3, -65.8, 4.8, 0.81 },
    .{ 78.2, -8.2, 3.5, 0.72 },
    .{ 78.3, 47.3, 3.7, 0.42 },
};

const field_rocks = [_][3]f32{
    .{ -42, -4, 3.2 },
    .{ -45.6, -6, 1.6 },
    .{ -2, 50, 2.3 },
    .{ 14, 44, 3.2 },
    .{ 10.4, 42, 1.6 },
    .{ 68.5, 2.6, 2.2 },
    .{ 47.15, -18.6, 2.4 },
};

fn leeDrift(x: f32, z: f32) f32 {
    var h: f32 = 0;

    for (field_rocks) |r| {
        const dx = x - r[0];
        const dz = z - r[1];
        const reach = r[2] * 2.7;
        const d = @sqrt(dx * dx + dz * dz);

        if (d >= reach) continue;

        const lee = if (d > 0.01) (dx * 0.86 + dz * 0.51) / d else 0;
        const ragged = d + (t.fbm(x * 0.31 + 5, z * 0.31 - 8) - 0.47) * r[2];

        h = @max(h, r[2] * (0.13 + 0.09 * lee) * (1 - t.smooth(r[2], reach, ragged)) * (1 - t.smooth(reach * 0.85, reach, d)));
    }

    return h;
}

fn driftAt(x: f32, z: f32) f32 {
    if (@max(@abs(x), @abs(z)) < def.play - 10) return 0;

    var h: f32 = 0;

    for (rim_rocks) |r| {
        const dx = x - r[0];
        const dz = z - r[1];
        const reach = r[2] * 2.5;

        if (dx * dx + dz * dz >= reach * reach) continue;

        h = @max(h, 0.36 * r[2] * (1 - t.smooth(0.42, 1, @sqrt(dx * dx + dz * dz) / reach)));
    }

    return h;
}

fn height(x: f32, z: f32) f32 {
    const n1 = t.fbm(x * 0.018 + 3, z * 0.018 - 7);
    const n2 = t.fbm(x * 0.06, z * 0.06);
    const groom = 1 - t.smooth(18, 34, pisteDist(x, z));
    const road_gap = roadInfo(x, z).d;
    const lane = t.smooth(road_half, road_half + 6, road_gap);
    const bumps = ((n1 - 0.45) * 3.5 + (n2 - 0.45) * 1.2) * (1 - 0.8 * groom) * (0.3 + 0.7 * lane);
    var h = rise(x, z) + bumps + moundAt(x, z) * lane;

    h += t.smooth(-30, -70, x) * 4 * n2 + leeDrift(x, z) * lane;

    const vm = villageMask(x, z);

    h = h * (1 - vm) + (0.6 + (n2 - 0.45) * 0.5) * vm;
    h = level(x, z, h, road_gap);

    const pd = pondDist(x, z);

    if (pd < 6) h = std.math.lerp(h, 0.12, 1 - t.smooth(-2, 6, pd));

    return h + mountains(x, z) + driftAt(x, z);
}

fn brow(x: f32, z: f32) f32 {
    return 1 - @abs(t.fbm(x, z) - 0.47) * 4;
}

fn drifts(x: f32, z: f32) f32 {
    const along = x * 0.86 + z * 0.51;
    const across = z * 0.86 - x * 0.51;
    const bend = t.fbm(x * 0.045 + 21, z * 0.045 - 13) * 3.2;

    return 1.5 * brow(along * 0.045 + 7, across * 0.1 + bend) + 0.42 * brow(along * 0.17 + 5, across * 0.38 + bend) + 0.2 * t.fbm(along * 0.75 - 8, across * 1.5 + bend);
}

fn folds(x: f32, z: f32) f32 {
    return 3.4 * brow(x * 0.03 + 3, z * 0.03 - 8) + 1.1 * brow(x * 0.085 - 4, z * 0.085 + 6) + 0.2 * brow(x * 0.27 + 9, z * 0.27) + 0.07 * t.fbm(x * 0.9, z * 0.9);
}

const Cell = struct { gap: f32, u: f32, v: f32, id: f32 };

fn scatter(i: f32, j: f32, salt: f32) f32 {
    const n = @sin(i * 127.1 + j * 311.7 + salt * 74.7) * 43758.547;

    return n - @floor(n);
}

fn cells(u: f32, v: f32) Cell {
    const iu = @floor(u);
    const iv = @floor(v);
    var near: f32 = 9;
    var next: f32 = 9;
    var out: Cell = .{ .gap = 0, .u = 0, .v = 0, .id = 0 };

    for (0..9) |at| {
        const cu = iu + @as(f32, @floatFromInt(at % 3)) - 1;
        const cv = iv + @as(f32, @floatFromInt(at / 3)) - 1;
        const du = u - cu - 0.15 - 0.7 * scatter(cu, cv, 1);
        const dv = v - cv - 0.15 - 0.7 * scatter(cu, cv, 2);
        const d = @sqrt(du * du + dv * dv);

        if (d < near) {
            next = near;
            near = d;
            out = .{ .gap = 0, .u = du, .v = dv, .id = scatter(cu, cv, 3) };
        } else next = @min(next, d);
    }

    out.gap = next - near;

    return out;
}

fn crumbs(x: f32, z: f32) f32 {
    return t.fbm(x * 0.85 + 31, z * 0.85 - 17);
}

fn facing(comptime field: fn (f32, f32) f32, x: f32, z: f32, reach: f32) f32 {
    return field(x - sun_x * reach, z - sun_z * reach) - field(x + sun_x * reach, z + sun_z * reach);
}

var feet: [8][2]f32 = undefined;
var feet_n: usize = 0;

fn footDistance(x: f32, z: f32) f32 {
    var best: f32 = 100;

    for (feet[0..@min(feet_n, feet.len)]) |f| best = @min(best, @sqrt((x - f[0]) * (x - f[0]) + (z - f[1]) * (z - f[1])));

    return best;
}

fn snowTone(v: f32) [3]f32 {
    const low = mix3(.{ 150, 172, 200 }, .{ 200, 207, 217 }, t.smooth(-1.0, 0.05, v));

    return mix3(low, .{ 248, 246, 242 }, t.smooth(0.0, 0.95, v));
}

const Lane = struct { x: f32, half: f32, crosses: bool };

const track_tile = 3.4;

fn skiLane(n: f32, crosses: bool) Lane {
    return .{ .x = track_tile * n + 0.85, .half = 0.05, .crosses = crosses };
}

fn sledLane(n: f32, crosses: bool) Lane {
    return .{ .x = track_tile * n + 2.55, .half = 0.24, .crosses = crosses };
}

const lanes = [_]Lane{
    skiLane(-10, false), skiLane(-8, true),  skiLane(-3, false), skiLane(-2, false),
    skiLane(3, false),   skiLane(4, true),   skiLane(7, false),  sledLane(-14, true),
    sledLane(-6, false), sledLane(0, false), sledLane(5, true),  sledLane(8, false),
};

fn laneAt(x: f32, uphill: bool) f32 {
    var best: f32 = 0;

    for (lanes) |l| {
        if (!uphill and !l.crosses) continue;

        best = @max(best, 1 - (@abs(x - l.x) - l.half) / 0.48);
    }

    return @min(best, 1);
}

const Bed = struct { floor: f32, snow: f32, damp: f32, core: f32 };

fn rutLine(s: f32) [2]f32 {
    return .{ 0.3 * @sin(s * 0.13) + 0.12 * @sin(s * 0.31 + 1), 0.36 * @sin(s * 0.09 + 2) };
}

fn rutFloor(lat: f32, line: [2]f32) f32 {
    const gap = @min(@min(@abs(lat + 2.75 - line[0]), @abs(lat + 0.95 - line[0])), @min(@abs(lat - 1.15 - line[1]), @abs(lat - 2.95 - line[1])));

    return 1 - t.smooth(0.2, 0.62, gap);
}

fn bedAt(lat: f32, s: f32) Bed {
    const line = rutLine(s);
    const crown = @abs(lat - 0.5 * (line[0] + line[1]) - 0.08);
    const ridge = @min(@abs(lat + 1.85 - line[0]), @abs(lat - 2.05 - line[1]));
    const broken = t.fbm(s * 0.16 + 9, lat * 0.75 + 4);
    const lumps = t.fbm(s * 1.3 - 6, lat * 2.1 + 2) - 0.47;
    const middle = (1 - t.smooth(0.12, 0.5, crown)) * t.smooth(0.46, 0.56, broken);
    const between = (1 - t.smooth(0.05, 0.3, ridge)) * t.smooth(0.52, 0.62, broken);

    const cover = @max(middle, between) + lumps * 1.3;

    return .{ .floor = rutFloor(lat, line), .snow = t.smooth(0.52, 0.58, cover), .damp = t.smooth(0.28, 0.52, cover), .core = t.smooth(0.6, 0.78, cover) };
}

fn rutWall(x: f32, z: f32) f32 {
    const at = roadInfo(x, z);

    return rutFloor(at.lat, rutLine(at.s));
}

fn pondLip(x: f32, z: f32) f32 {
    const d = pondDist(x, z) + (t.fbm(x * 0.6, z * 0.6 + 9) - 0.47) * 1.6;

    return t.smooth(-0.3, 0.9, d) * (1 - t.smooth(1.4, 3.6, d));
}

const sun_x = -0.657;
const sun_z = 0.753;

const Slope = struct { snow: [3]f32, rock: [3]f32, bare: f32 };

fn rimRun(x: f32, z: f32) f32 {
    return std.math.atan2(z, x) * 95 + (t.fbm(x * 0.045 + 2, z * 0.045 - 6) - 0.47) * 19 + (t.fbm(x * 0.13 - 9, z * 0.13 + 5) - 0.47) * 4;
}

fn slopeAt(x: f32, z: f32, h: f32, gx: f32, gz: f32, grad: f32, high: f32) Slope {
    const out = @max(@abs(x), @abs(z));
    const a = rimRun(x, z);
    const lean = -(gx * sun_x + gz * sun_z);
    const cap = t.smooth(def.half - 5, def.half - 1.5, out);
    const far = @sqrt(x * x + z * z);
    const along = (sun_z * x - sun_x * z) / far;
    const wobble = t.fbm(x * 0.22 + 3, z * 0.22 - 9) - 0.47;

    const block = cells(a * 0.15 + wobble * 0.8, h * 0.062 + wobble * 0.5 + 4);
    const chunk = cells(a * 0.42 + wobble * 1.2 + 9, h * 0.17 + wobble - 3);
    const grit = t.fbm(a * 1.3, h * 1.1 + 5) - 0.47;

    const cluster = t.fbm(x * 0.027 + 11, z * 0.027 - 5) - 0.47 + 0.09 * bell(x, 15, 26) * t.smooth(90, 98, z);
    const climb = t.smooth(0.55, 1.5, grad) * high * (1 - cap);
    const mass = 0.58 + cluster * 2.9 + climb * 0.55 + (block.id - 0.5) * 0.34 + (chunk.id - 0.5) * 0.24 + @min(block.gap, 0.4) * 0.35;
    const shelf = t.smooth(0.16, 0.3, block.v + grit * 0.5) * t.smooth(0.3, 0.42, block.id) + t.smooth(0.24, 0.36, chunk.v + grit * 0.4) * t.smooth(0.55, 0.65, chunk.id) * 0.9;
    const wall = t.smooth(0.8, 0.84, mass) * t.smooth(0.1, 0.3, climb) * (1 - t.smooth(0.4, 0.6, shelf));

    const facet = 0.46 + (block.u * 1.1 + chunk.u * 0.75) * along * 1.25 + block.v * 0.35 + (chunk.id - 0.5) * 0.4 + grit * 0.7 + std.math.clamp(lean, -0.4, 0.4) * 0.45;
    const crack = (1 - 0.42 * (1 - t.smooth(0.0, 0.2, block.gap + grit * 0.12))) * (1 - 0.3 * (1 - t.smooth(0.0, 0.16, chunk.gap + grit * 0.1)));
    const core = mix3(.{ 78, 79, 82 }, .{ 141, 137, 130 }, t.smooth(0.05, 0.95, facet));
    // Pale quartz follows the joint down the face. Snow only catches on
    // the lip and in the shoulders of the deeper, sheltered fissures.
    const vein = @abs(chunk.u + 0.23 * chunk.v + wobble * 0.12);
    const quartz = (1 - t.smooth(0.018, 0.083, vein)) * t.smooth(0.35, 0.62, block.id + grit);
    const stone = mix3(core, .{ 157, 158, 154 }, quartz * 0.72);
    const rock = [3]f32{ stone[0] * crack, stone[1] * crack, stone[2] * crack };

    const lee = (1 - t.smooth(0.0, 0.1, wall)) * t.smooth(0.55, 0.8, mass) * t.smooth(0.1, 0.3, climb);
    const tone = facing(folds, x, z, 0.5) * 2.1 + std.math.clamp(lean, -0.7, 0.35) * 0.75 + 0.04 - lee * 0.3 + cap * 0.3;
    const lit = snowTone(std.math.clamp(tone, -1, 1));
    const dim = 1 - 0.1 * t.smooth(0.05, 0.5, lean);
    const snow = [3]f32{ lit[0] * dim, lit[1] * dim, lit[2] * dim };

    const fall = iceDome(x, z) * t.smooth(82, 88, z) * t.smooth(0.55, 0.78, grad + grit * 0.9);
    const hang = t.smooth(0.0, 1.0, h - 9.5 - (t.fbm(x * 0.5 - 7, 2.5) - 0.47) * 13) * (1 - t.smooth(-1.2, 0.2, h - 25 + (t.fbm(x * 0.21 + 2, 8.5) - 0.47) * 22));
    const sheet = t.smooth(0.3, 0.5, fall) * hang * t.smooth(0.33, 0.37, t.fbm(x * 0.2 + 21, h * 0.03));
    const rib = cells(x * 0.62 + (t.fbm(x * 0.4, h * 0.16) - 0.47) * 1.6, h * 0.075 + 2);
    const lump = 0.84 + 0.36 * t.fbm(x * 1.1 + 2, h * 0.5 - 5);
    const glaze = mix3(mix3(.{ 44, 68, 90 }, .{ 80, 114, 136 }, t.smooth(0.02, 0.34, rib.gap)), .{ 146, 178, 196 }, t.smooth(0.1, 0.36, -rib.u * 0.8 + grit * 0.5) * 0.75);
    const ribs = [3]f32{ glaze[0] * lump, glaze[1] * lump, glaze[2] * lump };

    const pocket = (1 - t.smooth(0.018, 0.11, chunk.gap)) * t.smooth(0.12, 0.35, chunk.v + grit * 0.42);
    return .{ .snow = snow, .rock = mix3(rock, ribs, sheet), .bare = @max(wall * (1 - pocket), sheet) };
}

fn ridgeLine(x: f32, z: f32, sharp: f32) f32 {
    return @max(1 - @abs(t.fbm(x, z) - 0.47) * sharp, 0);
}

pub fn crag(x: f32, z: f32) f32 {
    const rim_at = rimEdge(x, z);

    if (rim_at < def.play + 6) return 0;

    const high = t.smooth(def.play + 6, def.play + 15, rim_at);
    const out = @max(@abs(x), @abs(z));
    const far = std.math.atan2(z, x) * 95;
    const a = far + (t.fbm(x * 0.045 + 2, z * 0.045 - 6) - 0.47) * 19;
    const h = t.height(x, z);
    const west = t.smooth(-81, -88, x) * (0.75 * t.smooth(-62, -46, z) * t.smooth(-14, -30, z) + t.smooth(-12, 2, z) * t.smooth(44, 26, z));
    const loft_at = t.smooth(def.play + 9, def.play + 32, rim_at);
    const peak = ridgeLine(a * 0.021 + 7, 0.4 + out * 0.008, 5);
    const tooth = ridgeLine(a * 0.062 - 3, out * 0.026 + 5, 4.4);
    const nick = ridgeLine(a * 0.21 + 9, out * 0.07, 4);
    const lifted = loft_at * (9 * peak * @sqrt(peak) + 5.5 * tooth + 0.8 * nick) + west * (17 + 4 * tooth);
    const total = h + lifted;
    const warp = (t.fbm(a * 0.06 + 4, out * 0.06 - 8) - 0.47) * 24;
    const band: f32 = 5.6;
    const at = (total + warp) / band;
    const part = at - @floor(at);
    const stepped = (@floor(at) + t.smooth(0.34, 0.6, part) * 0.86 + part * 0.14) * band - warp;
    const stony = std.math.clamp(0.42 + (t.fbm(x * 0.031 + 11, z * 0.031 - 5) - 0.47) * 2.4 + west, 0, 1) * (1 - t.smooth(0, 0.6, iceDome(x, z)));
    const block = cells(a * 0.24 + warp * 0.05, total * 0.13 + 4);
    const split = t.smooth(0, 0.22, block.gap);
    const face = t.smooth(0.2, 0.4, part) * (1 - t.smooth(0.6, 0.85, part));
    const grit = (t.fbm(a * 0.9, total * 0.8 + 5) - 0.47) * 1.5;

    return high * (lifted + stony * 0.6 * (stepped - total) + stony * (face * (split * (0.3 + 1.7 * block.id) - 0.9) + grit) + grit * 0.4);
}

fn rockFoot(x: f32, z: f32) f32 {
    var best: f32 = 0;

    for (field_rocks) |r| {
        const dx = x - r[0];
        const dz = z - r[1];
        const d = @sqrt(dx * dx + dz * dz);

        if (d < r[2] * 2.7) best = @max(best, 1 - t.smooth(r[2] * 1.5, r[2] * 2.7, d));
    }

    return best;
}

const soil_top: f32 = 112;
const snow_lip = [3]f32{ 200, 210, 230 };

fn pondIce(x: f32, z: f32, depth: f32, rut: f32) [3]f32 {
    const frost = t.fbm(x * 0.19 + 3, z * 0.27 - 6);
    const clear = t.smooth(0.39, 0.63, t.fbm(x * 0.11 - 5, z * 0.13 + 7) + depth * 0.05);
    const ice = mix3(.{ 58, 108, 128 }, .{ 20, 56, 76 }, clear * (0.27 + 0.73 * depth));
    // Interrupt the large pressure seams with softer refrozen sections.
    // Jitter both coordinates so subsidiary cracks kink at a different
    // scale and fade as they run away from the main break.
    const warp = (frost - 0.47) * 0.56 + (rut - 0.47) * 0.19;
    const plate = cells(x * 0.14 + warp, z * 0.11 + 3 + warp * 0.45);
    const shard = cells(x * 0.47 + 5 - warp * 0.62, z * 0.33 - warp);
    const close = 1 - t.smooth(0.012, 0.13, plate.gap);
    const split = (1 - t.smooth(0.004, 0.029, plate.gap)) * t.smooth(0.25, 0.56, rut);
    const branch = (1 - t.smooth(0.009, 0.073, shard.gap)) * t.smooth(0.28, 0.72, shard.id + 0.3 * close);
    const cloud = t.smooth(0.48, 0.7, frost + (rut - 0.47) * 0.32 + (1 - depth) * 0.12);
    const trapped = t.smooth(0.48, 0.71, shard.id) * (1 - t.smooth(0.02, 0.16, @sqrt(shard.u * shard.u + shard.v * shard.v)));
    var c = mix3(ice, .{ 122, 163, 180 }, 0.55 * cloud + 0.22 * close);
    c = mix3(c, .{ 205, 231, 239 }, @max(split * 0.85, branch * (0.19 + 0.45 * close)));
    return mix3(c, .{ 209, 223, 233 }, trapped * (0.3 + 0.45 * cloud));
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const h = t.height(x, z);
    const vary = 0.985 + t.fbm(x * 0.11, z * 0.11) * 0.03;
    const rim_at = rimEdge(x, z);
    const gx = (t.height(x + 3, z) - t.height(x - 3, z)) / 6;
    const gz = (t.height(x, z + 3) - t.height(x, z - 3)) / 6;
    const grad = @sqrt(gx * gx + gz * gz);
    const reach = @max(t.smooth(def.play - 3, def.play + 5, rim_at), t.smooth(0.9, 1.4, grad));
    const slope = if (reach > 0) slopeAt(x, z, h, gx, gz, grad, t.smooth(def.play + 8, def.play + 14, rim_at)) else null;

    if (reach >= 1 and roadInfo(x, z).d > road_half + 6) {
        const c = if (slope) |at| mix3(at.snow, at.rock, at.bare) else unreachable;

        return api.shade(c, vary * (1 - 0.08 * shadeAt(x, z)) + n.x * 0.04 - n.z * 0.03);
    }

    const drift = t.fbm(x * 0.022 + 4, z * 0.022);
    const wind = t.fbm(x * 0.052 + z * 0.019, z * 0.15 - drift * 4.0);
    const lean_in = std.math.clamp(-(gx * sun_x + gz * sun_z), -0.5, 0.4);
    var c = snowTone(std.math.clamp(facing(drifts, x, z, 0.45) * 1.55 + lean_in * 0.9 + 0.06, -1, 1));

    const pd = pisteDist(x, z);
    const lane = 1 - t.smooth(13, 19, pd + wind * 2);

    // Break up the open powder with low wind slabs. Reuse the wind field
    // for both sides of the crest so the hollow follows the deposited snow.
    const slab = wind + (drift - 0.47) * 0.32;
    const wind_lip = t.smooth(0.48, 0.55, slab) * (1 - t.smooth(0.55, 0.64, slab));
    const hollow = t.smooth(0.38, 0.45, slab) * (1 - t.smooth(0.45, 0.51, slab));
    c = mix3(c, .{ 154, 176, 207 }, hollow * 0.27);
    c = mix3(c, .{ 237, 239, 242 }, wind_lip * 0.34);
    c = mix3(c, .{ 219, 224, 231 }, lane * 0.24);

    const rut = t.fbm(x * 0.32, z * 0.51);
    const trail = pathDist(x, z) + (wind - 0.5) * 0.9 + (rut - 0.5) * 0.5;
    const trodden = 1 - t.smooth(0.6, 1.5, trail);

    c = mix3(c, mix3(.{ 147, 164, 191 }, .{ 202, 210, 221 }, rut), trodden * 0.75);
    const trail_edge = t.smooth(0.55, 0.95, trail) * (1 - t.smooth(0.95, 1.55, trail));
    c = mix3(c, .{ 232, 235, 241 }, trail_edge * t.smooth(0.33, 0.57, rut) * 0.54);

    const rh = roadInfo(x, z);
    const clod = crumbs(x, z);
    const near_road = rh.d < road_half + 5;
    const lump = if (near_road) facing(crumbs, x, z, 0.36) * 5 else 0;
    const edge = @abs(rh.lat) + (drift - 0.5) * 0.6 + (rut - 0.5) * 0.5 + (clod - 0.47) * 1.1;
    const carriageway = 1 - t.smooth(road_half - 0.62, road_half - 0.28, edge);

    if (carriageway > 0) {
        const bed = bedAt(rh.lat, rh.s);
        const streak = t.fbm(rh.s * 0.16 + 3, rh.lat * 1.9 - 2);
        const wet = t.smooth(0.44, 0.56, t.fbm(rh.s * 0.05 + 11, rh.lat * 0.5 + 5));
        const cut = facing(rutWall, x, z, 0.24);
        const soil = mix3(.{ 112, 105, 99 }, .{ 138, 129, 122 }, t.smooth(0.36, 0.58, streak));
        const mud = mix3(.{ 100, 93, 88 }, .{ 86, 80, 77 }, wet);
        const dirt = mix3(soil, mud, bed.floor);
        const shaped = std.math.clamp(1 + lump * 0.16 - cut * 0.24, 0.7, 1.16) * (1 - 0.24 * bed.damp);
        const relief = @min(shaped, soil_top / (0.3 * dirt[0] + 0.59 * dirt[1] + 0.11 * dirt[2]));
        const churned = [3]f32{ dirt[0] * relief, dirt[1] * relief, dirt[2] * relief };
        const melt = t.smooth(0.59, 0.98, bed.floor) * t.smooth(0.42, 0.79, wet + (streak - 0.47) * 0.76 - clod * 0.5);
        const earth = mix3(churned, .{ 142, 147, 154 }, melt * 0.5);
        const margin = t.smooth(road_half - 1.5, road_half - 0.5, edge) * t.smooth(0.51, 0.54, clod);
        // The wheel channels cut through refrozen slush. Snow lasts on the
        // centre ridge and scatters in clods towards the ploughed edge.
        const pack = t.smooth(0.47, 0.6, streak + (clod - 0.47) * 0.45 - wet * 0.10);
        const shoulder = t.smooth(road_half - 2.0, road_half - 0.45, edge);
        const left = @max(@max(bed.snow, pack * (0.8 + 0.2 * shoulder)) * (1 - bed.floor), margin);

        const crust = mix3(snow_lip, snowTone(std.math.clamp(0.5 + lump * 0.7 - cut * 0.25, 0, 1)), bed.core);

        c = mix3(c, mix3(earth, crust, left), carriageway);
    }

    const spray = (1 - t.smooth(road_half - 0.4, road_half + 1.8, edge)) * (1 - carriageway);

    c = mix3(c, .{ 178, 176, 182 }, spray * 0.42 * t.smooth(0.46, 0.6, clod));

    const bank = t.smooth(road_half - 0.35, road_half + 0.2, edge) * (1 - t.smooth(road_half + 0.8, road_half + 2.6, edge));

    c = mix3(c, snowTone(std.math.clamp(lump * 1.9 + 0.2, -1, 1)), bank * 0.94);

    c = mix3(c, snow_lip, (1 - t.smooth(road_half - 0.1, road_half + 0.35, edge)) * (1 - carriageway) * 0.8);

    const under = shadeAt(x, z);

    c = mix3(c, .{ 160, 176, 208 }, t.smooth(0.25, 0.7, under) * (1 - carriageway) * 0.6);

    const wall = wallDist(x, z) + (wind - 0.5) * 0.5;
    const drift_lip = t.smooth(0.5, 1.1, wall) * (1 - t.smooth(1.3, 2.6, wall));

    c = mix3(c, .{ 134, 152, 186 }, (1 - t.smooth(0.0, 1.5, wall)) * 0.55);
    c = mix3(c, .{ 236, 232, 232 }, drift_lip * 0.5);

    if (wall < 3) c = mix3(c, snowTone(std.math.clamp(facing(crumbs, x, z, 0.36) * 2.6 + 0.1, -1, 1)), (1 - t.smooth(1.4, 3.0, wall)) * 0.6);

    const post = footDistance(x, z);

    if (post < 3.4) {
        const clump = facing(crumbs, x, z, 0.36) * 2.8 + 0.2 - 0.9 * t.smooth(1.5, 0.95, post) + 0.35 * bell(post, 1.9, 0.5);

        c = mix3(c, snowTone(std.math.clamp(clump, -1, 1)), 1 - t.smooth(2.0, 3.4, post + (crumbs(x, z) - 0.5)));
    }

    const foot = rockFoot(x, z);

    if (foot > 0) c = mix3(c, snowTone(std.math.clamp(facing(leeDrift, x, z, 0.8) * 2.4 + facing(crumbs, x, z, 0.36) * 2 + 0.1, -1, 1)), foot * 0.8);

    if (slope) |at| {
        c = mix3(c, at.snow, reach);
        if (reach > 0.4) c = mix3(c, at.rock, at.bare);
    }

    const pdist = pondDist(x, z);
    const shore = pdist + (wind - 0.5) * 2.5 + (rut - 0.47) * 2.2;

    if (shore < 0.48) {
        const depth = 1 - t.smooth(-8.5, -0.6, pdist);
        c = mix3(c, pondIce(x, z, depth, rut), 1 - t.smooth(-1.3, 0.48, shore));
    }
    if (@abs(shore - 1) < 4) {
        const lip = facing(pondLip, x, z, 0.5) * 1.1 + facing(crumbs, x, z, 0.36) * 4;

        c = mix3(c, snowTone(std.math.clamp(0.1 + lip, -1, 1)), t.smooth(-0.2, 0.5, shore) * (1 - t.smooth(2.6, 4.6, shore)));
        c = mix3(c, .{ 52, 104, 142 }, (1 - t.smooth(0.0, 0.55, @abs(shore + 0.45))) * t.smooth(0.0, 0.5, -facing(pondLip, x, z, 0.5)) * 0.75);
    }

    const bare = (1 - carriageway) * (1 - reach) * t.smooth(0.8, 1.6, shore);
    const steps = trodden * bare;
    const lines = if (steps > 0.5 or bare < 0.6) 0 else laneAt(x, rh.lat > 0);

    if (lines > 0) {
        c = mix3(c, .{ 196, 200, 213 }, lines * 0.5);
        c[0] += @max(c[2] - 22 - c[0], 0) * @min(lines * 4, 1);
        c[1] = 0.62 * c[0] + 0.38 * c[2] + 26 * lines;
    } else if (steps > 0.5) {
        c = mix3(c, .{ 178, 186, 206 }, 0.4);
        c[1] = @min(c[0], c[2]) - 17;
    }

    const ao = 1 - 0.08 * under;

    return api.shade(c, vary * ao + n.x * 0.04 - n.z * 0.03);
}

fn bld(e: K) api.Building {
    for (k.buildings) |b| {
        if (b.kind == kit.of(e)) return b;
    }

    return k.buildings[0];
}

fn slices(b: *Builder, x: f32, z: f32, c: f32, s: f32, bl: [5]f32, y0: f32) void {
    const loc = [4][2]f32{ .{ bl[0], bl[1] }, .{ bl[2], bl[1] }, .{ bl[2], bl[3] }, .{ bl[0], bl[3] } };
    var pts: [4][2]f32 = undefined;
    var lo: f32 = 1e9;
    var hi: f32 = -1e9;

    for (loc, 0..) |p, i| {
        pts[i] = .{ x + p[0] * c + p[1] * s, z - p[0] * s + p[1] * c };
        lo = @min(lo, pts[i][0]);
        hi = @max(hi, pts[i][0]);
    }

    const n: usize = @intFromFloat(@max(1, @ceil((hi - lo) / 0.5)));
    const w = (hi - lo) / @as(f32, @floatFromInt(n));

    for (0..n) |i| {
        const xc = lo + (@as(f32, @floatFromInt(i)) + 0.5) * w;
        var z0: f32 = 1e9;
        var z1: f32 = -1e9;

        for (0..4) |e| {
            const p = pts[e];
            const q = pts[(e + 1) % 4];

            if ((p[0] - xc) * (q[0] - xc) > 0 or p[0] == q[0]) continue;

            const zz = p[1] + (xc - p[0]) / (q[0] - p[0]) * (q[1] - p[1]);

            z0 = @min(z0, zz);
            z1 = @max(z1, zz);
        }

        if (z1 - z0 < 0.05) continue;

        api.box(b, xc - w * 0.5, y0 - 0.9, z0, xc + w * 0.5, y0 + bl[4] + 0.1, z1);
    }
}

fn house(b: *Builder, e: K, x: f32, z: f32, yaw: f32) f32 {
    const info = bld(e);
    const r = @max(info.w, info.d) * 0.5;
    const c = @cos(yaw);
    const s = @sin(yaw);

    claim(x, z, r + 1);

    if (footprint_n < footprints.len) {
        footprints[footprint_n] = .{ .info = info, .x = x, .z = z, .c = c, .s = s };
        footprint_n += 1;
    }

    if (@abs(s) < 0.01 or @abs(c) < 0.01) return api.building(b, info, x, z, yaw);

    const y0 = api.world.lowest(x, z, r + 0.5) + 0.4;

    b.putAt(info.kind, vec(x, y0, z), yaw, 1);

    for (info.blocks) |bl| slices(b, x, z, c, s, bl, y0);

    return y0;
}

fn roadside(b: *Builder, e: K, s: f32, side: f32, gap: f32) void {
    const info = bld(e);
    const r = @max(info.w, info.d) * 0.5;
    const off = road_half + 2.4 + info.d * 0.5 + gap;

    for ([_]f32{ 0, 4, -4, 8, -8 }) |shift| {
        const p = roadAt(s + shift);
        const nx = -p.tz * side;
        const nz = p.tx * side;
        const x = p.x + nx * off;
        const z = p.z + nz * off;

        if (!open(x, z, r) or !api.inArena(x, z, r + 1)) continue;

        _ = house(b, e, x, z, std.math.atan2(-nx, -nz));

        return;
    }
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(kit.of(e), x, z, yaw, s);
}

fn downhill(e: K, x: f32, z: f32, yaw: f32, s: f32) f32 {
    const info = api.props.info(kit.of(e));
    const rx = (info.max[0] - info.min[0]) * 0.48 * s;
    const rz = (info.max[2] - info.min[2]) * 0.48 * s;
    const c = @cos(yaw);
    const n = @sin(yaw);
    var y = t.height(x, z);

    for (0..16) |i| {
        const a = @as(f32, @floatFromInt(i)) * std.math.tau / 16.0;
        const lx = @cos(a) * rx;
        const lz = @sin(a) * rz;

        y = @min(y, t.height(x + lx * c + lz * n, z - lx * n + lz * c));
    }

    return y - 0.06 * s;
}

fn sink(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32, d: f32) void {
    b.putAt(kit.of(e), vec(x, @min(t.height(x, z) - d, downhill(e, x, z, yaw, s)), z), yaw, s);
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

fn fenceRow(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: usize = @intFromFloat(@max(1, @round(len / 2)));
    const yaw = std.math.atan2(-dz, dx);

    for (0..n) |i| {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

        put(b, .rails, x0 + dx * u, z0 + dz * u, yaw, 1);
    }

    put(b, .post, x1, z1, yaw, 1);
}

fn group(b: *Builder, x: f32, z: f32, yaw: f32, items: []const [5]f32) void {
    const c = @cos(yaw);
    const s = @sin(yaw);

    for (items) |q| {
        const e: K = @fromBackingInt(@intCast(@as(u8, @intFromFloat(q[0]))));
        const wx = x + q[1] * c + q[2] * s;
        const wz = z - q[1] * s + q[2] * c;

        put(b, e, wx, wz, yaw + q[3], q[4]);
    }
}

fn ki(e: K) f32 {
    return @floatFromInt(@backingInt(e));
}

fn woodpile(b: *Builder, x: f32, z: f32, yaw: f32) void {
    group(b, x, z, yaw, &.{
        .{ ki(.cordwood), 0, 0, 0, 1.3 },
        .{ ki(.cordwood), 2.75, 0.1, 0.05, 1.25 },
        .{ ki(.logs), 1.35, 2.25, hp + 0.2, 1.3 },
    });
}

fn nearPad(x: f32, z: f32, r: f32) bool {
    for (jumppads.forMap(.alpine)) |p| {
        if ((p.x - x) * (p.x - x) + (p.z - z) * (p.z - z) < r * r) return true;
    }

    return false;
}

fn placeSpots(gpa: std.mem.Allocator) void {
    api.autoSpots(gpa);

    const w = api.world;
    var cars: usize = 0;
    var loot: usize = 0;

    for (w.vehicle_spots) |v| {
        if (nearPad(v.pos.x, v.pos.z, 8)) continue;

        w.vehicle_spots[cars] = v;
        cars += 1;
    }

    for (w.weapon_spots) |v| {
        if (nearPad(v.x, v.z, 4.5)) continue;

        w.weapon_spots[loot] = v;
        loot += 1;
    }

    w.vehicle_spots = w.vehicle_spots[0..cars];
    w.weapon_spots = w.weapon_spots[0..loot];
}

fn claimPads() void {
    for (jumppads.forMap(.alpine)) |p| {
        claim(p.x, p.z, 4.5);
        claim(p.land[0], p.land[2], 4.5);
    }
}

const Lot = struct { e: K, s: f32, side: f32, gap: f32 };

const street = [_]Lot{
    .{ .e = .cabin, .s = 30, .side = -1, .gap = 0.8 },
    .{ .e = .chalet, .s = 36, .side = 1, .gap = 0.6 },
    .{ .e = .chalet, .s = 50, .side = -1, .gap = 0.6 },
    .{ .e = .logcabin, .s = 54, .side = 1, .gap = 1.4 },
    .{ .e = .washhouse, .s = 68, .side = 1, .gap = 1.0 },
    .{ .e = .refuge, .s = 70, .side = -1, .gap = 1.4 },
    .{ .e = .barn, .s = 86, .side = -1, .gap = 1.2 },
    .{ .e = .chalet, .s = 122, .side = -1, .gap = 0.8 },
    .{ .e = .ranger, .s = 130, .side = 1, .gap = 1.6 },
    .{ .e = .refuge, .s = 146, .side = -1, .gap = 1.2 },
    .{ .e = .logcabin, .s = 154, .side = 1, .gap = 1.2 },
    .{ .e = .cabin, .s = 172, .side = -1, .gap = 1.0 },
    .{ .e = .barn, .s = 186, .side = 1, .gap = 1.0 },
    .{ .e = .refuge, .s = 198, .side = -1, .gap = 1.0 },
};

fn village(b: *Builder) void {
    for (street) |l| roadside(b, l.e, l.s, l.side, l.gap);

    for (street, 0..) |l, i| {
        if (i % 3 != 1) continue;

        const p = roadAt(l.s + 2);
        const off = road_half + 2.4 + bld(l.e).d + 4.5;
        const x = p.x - p.tz * l.side * off;
        const z = p.z + p.tx * l.side * off;

        if (open(x, z, 2.5) and api.inArena(x, z, 3)) {
            put(b, .spruce, x, z, b.rng.range(0, 6), b.rng.range(1.9, 2.4));
            claim(x, z, 2);
        }
    }

    _ = house(b, .logcabin, 8, -60, 0);
    _ = house(b, .cabin, 40, -61, std.math.pi);
    _ = house(b, .refuge, -46, 58, std.math.pi);
    _ = house(b, .lookout, 52, -56, 0);
    _ = house(b, .lookout, 62, 50, 0);

    fenceRow(b, -2, -67, 16, -67);
    fenceRow(b, 33, -68, 47, -68);
}

fn square(b: *Builder) void {
    const x: f32 = -6;
    const z: f32 = -13;

    claim(x, z, 5);
    put(b, .firepit, x, z, 0, 1.4);
    put(b, .bench, x + 0.3, z + 3.5, std.math.pi + 0.1, 1.15);
    put(b, .bench, x - 3.4, z - 0.4, hp - 0.2, 1.15);
    put(b, .bench, x + 3.3, z - 1.5, -hp + 0.3, 1.15);
    put(b, .picnic, x + 2.5, z - 5.2, 0.35, 1.0);
    put(b, .skirack, -9.6, -10.6, hp, 1.2);
    put(b, .boards, -9.6, -16.2, hp, 1.2);
    put(b, .skis, -9.4, -18.6, hp + 0.15, 1.1);
    put(b, .wayfinder, -23.5, -27.5, 0.6, 1.2);
    put(b, .finger, 21, 4.5, -0.6, 1.2);
}

fn roadLights(b: *Builder) void {
    var s: f32 = 24;
    var side: f32 = 1;

    while (s < 205) : (s += 27) {
        const p = roadAt(s);
        const x = p.x - p.tz * side * (road_half + 1.9);
        const z = p.z + p.tx * side * (road_half + 1.9);

        if (open(x, z, 0.8) and api.inArena(x, z, 2)) put(b, .flood, x, z, std.math.atan2(p.tz * side, -p.tx * side), 0.9);

        side = -side;
    }
}

fn lake(b: *Builder) void {
    const lx = pond[0];
    const lz = pond[1];
    const r = pond[2];

    _ = house(b, .aframe, lx + 5, lz - r - 9, 0);

    group(b, lx + 11, lz + r + 3, -0.6, &.{
        .{ ki(.firepit), 0, 0, 0, 1.4 },
        .{ ki(.bench), 0, 3.4, std.math.pi, 1.2 },
        .{ ki(.bench), -3.2, -0.6, hp, 1.2 },
        .{ ki(.cordwood), 3.6, 2, hp, 1.3 },
    });

    put(b, .bench, lx - 4, lz - r - 1.8, 0.1, 1.2);
    put(b, .toboggan, lx + 13.5, lz - 2, 1.1, 1.2);
    put(b, .skis, lx - 2.5, lz + r + 3.4, 1.9, 1.2);

    for ([_][3]f32{ .{ 0.6, 3.2, 2.2 }, .{ 4.1, 3.4, 1.4 } }) |q| {
        const x = lx + @cos(q[0]) * (r + q[1]);
        const z = lz + @sin(q[0]) * (r + q[1]);

        sink(b, .boulders, x, z, q[0] * 3, q[2], 0.25);
    }

    claim(lx, lz, r + 2);
}

const lift_x: f32 = -18;
const lift_base_z: f32 = -15;

fn lift(b: *Builder) void {
    feet_n = 0;

    const lx = lift_x;
    const z0: f32 = 2;
    const z1: f32 = 50;
    const top_z: f32 = def.play - 11;
    const n: usize = 4;
    var tops: [n + 2]api.Vec3 = undefined;
    const base_y = t.height(lx, lift_base_z) + 9.5;
    const top_y = t.height(lx, top_z + 2) + 10.5;

    _ = house(b, .base, lx, lift_base_z, std.math.pi);

    tops[0] = vec(lx, base_y, lift_base_z + 6);
    tops[n + 1] = vec(lx, top_y, top_z - 6);

    var i: usize = 0;

    while (i < n) : (i += 1) {
        const z = z0 + (z1 - z0) * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n - 1));
        const y = api.world.lowest(lx, z, 2.6) + 0.34;

        feet[feet_n % feet.len] = .{ lx, z };
        feet_n += 1;
        b.putAt(kit.of(.pylon), vec(lx, y, z), 0, 1.3);
        api.box(b, lx - 0.7, y - 1, z - 0.7, lx + 0.7, y + 12.4, z + 0.7);
        tops[i + 1] = vec(lx, y + 12.0, z);
        claim(lx, z, 2);
    }

    i = 0;

    while (i < n + 1) : (i += 1) {
        const a = tops[i];
        const c = tops[i + 1];
        const len = c.z - a.z;
        const pieces: usize = @intFromFloat(@max(1, @round(len / 14)));
        const s = len / @as(f32, @floatFromInt(pieces)) / 12;
        var p: usize = 0;

        while (p < pieces) : (p += 1) {
            const u = (@as(f32, @floatFromInt(p)) + 0.5) / @as(f32, @floatFromInt(pieces));
            const y = std.math.lerp(a.y, c.y, u) - 0.25;

            b.putAt(kit.of(.rope), vec(lx, y + 0.41 * s, std.math.lerp(a.z, c.z, u)), if (c.y < a.y) std.math.pi else 0, s);

            if (p % 2 == 0) {
                const side: f32 = if ((i + p) % 4 == 0) -1.9 else 1.9;

                b.putAt(kit.of(.chair), vec(lx + side, y - 3.9, std.math.lerp(a.z, c.z, u)), if (side < 0) std.math.pi else 0, 1);
            }
        }
    }

    _ = house(b, .top, lx, top_z, 0);
    _ = house(b, .starthut, lx + 11, top_z - 1, std.math.pi);

    group(b, lx, lift_base_z, 0, &.{
        .{ ki(.drum), -9.4, 4.4, 0, 1.0 },
        .{ ki(.drum), -8.3, 4.9, 0.6, 0.95 },
        .{ ki(.akja), -9.2, 7.6, 0.2, 1.1 },
    });
}

fn piste(b: *Builder) void {
    const forts = [_][3]f32{ .{ -16, 8, 0 }, .{ 20, 10, 1 }, .{ 56, -8, 2 } };

    for (forts) |f| {
        const pz = f[0];
        const px = pisteX(pz) + f[1];

        if (!open(px, pz, 4)) continue;

        claim(px, pz, 4);

        switch (@as(usize, @intFromFloat(f[2]))) {
            0 => group(b, px, pz, 0.2, &.{
                .{ ki(.fort), 0, 0, 0, 1.5 },
                .{ ki(.fort), 3, 1.2, -0.7, 1.4 },
                .{ ki(.akja), -2.6, -2, 0.3, 1.3 },
            }),
            1 => group(b, px, pz, -0.3, &.{
                .{ ki(.logs), -1.5, 0, 0, 1.5 },
                .{ ki(.logs), 0.8, 0.3, 0.1, 1.5 },
                .{ ki(.drum), 3, -1.4, 0, 1.2 },
                .{ ki(.drum), 3.3, 0.6, 0, 1.2 },
            }),
            else => group(b, px, pz, 0.6, &.{
                .{ ki(.fort), 0, 0, 0, 1.6 },
                .{ ki(.fort), 2.6, -1.8, 0.9, 1.3 },
            }),
        }
    }

    const mid_z: f32 = 18;
    const mid_x = pisteX(mid_z) + 32;

    _ = house(b, .patrol, mid_x, mid_z, -hp);
    group(b, mid_x, mid_z, 0, &.{
        .{ ki(.flood), -5, -6, 0, 1.2 },
        .{ ki(.drum), -4.6, -0.5, 0, 1.1 },
        .{ ki(.akja), -3.5, -3, 0, 1.2 },
        .{ ki(.probe), 3.8, 3.5, 0.2, 1.0 },
        .{ ki(.mast), 6.5, 5.2, 0.6, 1.0 },
    });
}

fn summit(b: *Builder) void {
    const z = def.play - 12;

    put(b, .mast, 6, z + 2, 0, 1.4);
    put(b, .cairn, 30, z + 8, 2.2, 1.5);
    sink(b, .outcrop, 4, z - 5, 0.8, 3.4, 1.0);
    sink(b, .outcrop, 10, z - 1, 2.7, 2.2, 0.6);
    sink(b, .boulders, 1, z - 2, 1.4, 2.2, 0.2);
}

fn westFarm(b: *Builder) void {
    _ = house(b, .logcabin, -60, 4, hp);
    _ = house(b, .barn, -48, 30, 0);
    _ = house(b, .lookout, -58, 54, 0);
    woodpile(b, -54, 3, hp);
    put(b, .trough, -53.5, 31, 0, 1.3);
    group(b, -62, 40, 0, &.{
        .{ ki(.firepit), 0, 0, 0, 1.3 },
        .{ ki(.bench), 0, 3.4, std.math.pi, 1.2 },
        .{ ki(.bench), 3.3, 0.4, -hp, 1.2 },
    });
}

fn forestDensity(x: f32, z: f32) f32 {
    const e = rimEdge(x, z);

    if (e > def.play + 9 or api.arenaEdge(x, z) > def.play + 10) return 0;

    const n = t.normal(x, z);

    if (1 - n.y > 0.42) return 0;

    if (roadInfo(x, z).d < 10) return 0;

    if (pathDist(x, z) < 4) return 0;

    if (@abs(x - lift_x) < 6 and z > -24 and z < def.play) return 0;

    if (pondDist(x, z) < 7) return 0;

    const patch = t.smooth(0.42, 0.6, t.fbm(x * 0.025 + 11, z * 0.025 + 4));
    const east = t.smooth(44, 64, x) * (0.2 + 0.8 * patch);
    const west = t.smooth(-30, -56, x) * 0.6 * patch;
    const north = t.smooth(36, 62, z) * 0.5 * patch;
    const edge = t.smooth(def.play - 10, def.play + 2, e) * 0.7;

    return @max(@max(east, west), @max(north, edge));
}

fn grove(b: *Builder, cx: f32, cz: f32, i: usize) void {
    const h = t.height(cx, cz);
    const lead: K = if (h > 30) .larch else switch (i % 5) {
        0, 2 => .spruce,
        1 => .pine,
        3 => .pine,
        else => if (i % 10 == 4) .rowan else .spruce,
    };
    const n = 2 + @as(usize, @intFromFloat(b.rng.next() * 2.99));
    const turn = b.rng.range(0, std.math.tau);
    var placed: usize = 0;
    var j: usize = 0;

    while (j < n + 3 and placed < n) : (j += 1) {
        const a = turn + @as(f32, @floatFromInt(j)) * 2.4 + b.rng.range(-0.4, 0.4);
        const d = if (j == 0) 0 else b.rng.range(2.6, 5.2);
        const px = cx + @cos(a) * d;
        const pz = cz + @sin(a) * d;

        if (forestDensity(px, pz) <= 0 or !open(px, pz, 2.2)) continue;

        const e: K = if (j == 0 or b.rng.next() < 0.7) lead else if (lead == .spruce) .pine else .spruce;
        const fall = 1 - @as(f32, @floatFromInt(placed)) * 0.12;
        const s: f32 = switch (e) {
            .spruce => b.rng.range(1.5, 2.5) * fall,
            .pine, .pines => b.rng.range(1.0, 1.4) * fall,
            else => b.rng.range(0.95, 1.3) * fall,
        };

        const yaw = b.rng.range(0, std.math.tau);

        placed += 1;

        if (e != .rowan and @abs(px - 7.68) + @abs(pz + 75.66) > 1) put(b, e, px, pz, yaw, s);
    }

    if (placed > 3 and api.inArena(cx, cz, 4) and b.rng.next() < 0.3) {
        const a = turn + 1.3;

        put(b, .dwarf, cx + @cos(a) * 5.5, cz + @sin(a) * 5.5, b.rng.range(0, 6), b.rng.range(1.0, 1.4));
    }
}

fn forest(b: *Builder) void {
    const reach = def.play + 8;
    var spots: [7][2]f32 = undefined;
    var n: usize = 0;
    var tries: usize = 0;

    while (tries < 8000 and n < spots.len) : (tries += 1) {
        const x = b.rng.range(-reach, reach);
        const z = b.rng.range(-reach, reach);
        const d = forestDensity(x, z);

        if (d < 0.3 or b.rng.next() > d) continue;

        if (!open(x, z, 3)) continue;

        var far = true;

        for (spots[0..n]) |p| {
            if ((p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) < 22 * 22) far = false;
        }

        if (!far) continue;

        spots[n] = .{ x, z };
        grove(b, x, z, n);
        n += 1;
    }
}

fn knot(b: *Builder, x: f32, z: f32, v: usize) void {
    claim(x, z, 4);

    switch (v % 3) {
        0 => {
            sink(b, .outcrop, x, z, b.rng.range(0, 6), 3.2, 0.9);
            put(b, .spruce, x + 4, z + 2, b.rng.range(0, 6), 1.9);
            sink(b, .boulders, x - 3.6, z - 2, b.rng.range(0, 6), 1.6, 0.2);
        },
        1 => {
            put(b, .pine, x, z, b.rng.range(0, 6), 1.3);
            put(b, .logs, x - 3, z + 1, hp, 1.5);
            put(b, .logs, x - 3, z + 3.2, hp, 1.5);
        },
        else => {
            sink(b, .boulders, x, z, b.rng.range(0, 6), 2.3, 0.2);
            sink(b, .slab, x + 3, z + 2, b.rng.range(0, 6), 2.6, 0.75);
            put(b, .larch, x - 3, z + 3, b.rng.range(0, 6), 1.1);
        },
    }
}

fn midfield(b: *Builder) void {
    const spots = [_][2]f32{ .{ -42, -4 }, .{ -32, 36 }, .{ -2, 50 }, .{ 14, 44 } };

    for (spots, 0..) |p, i| {
        if (open(p[0], p[1], 5)) knot(b, p[0], p[1], i);
    }
}

fn seat(b: *Builder, x: f32, z: f32, s: f32) void {
    const yaw = b.rng.range(0, 6);
    const out = def.play + s * 0.9;
    const side = @abs(x) > def.play + 5;
    const px = if (side) std.math.sign(x) * out else x;
    const pz = if (side) z else std.math.sign(z) * out;

    var depth: f32 = 0.72;

    for (rim_rocks) |r| {
        if (@abs(px - r[0]) + @abs(pz - r[1]) < 2) depth = r[3];
    }

    b.putAt(kit.of(.outcrop), vec(px, downhill(.outcrop, px, pz, yaw, s) - depth * s, pz), yaw, s);
}

fn rimDressing(b: *Builder) void {
    const span = def.play + 4;
    var side: usize = 0;

    while (side < 4) : (side += 1) {
        var a: f32 = -span + b.rng.range(0, 18);

        while (a < span) : (a += b.rng.range(46, 64)) {
            const out = def.play + b.rng.range(6, 11);
            const x = switch (side) {
                0, 1 => a,
                2 => -out,
                else => out,
            };
            const z = switch (side) {
                0 => -out,
                1 => out,
                else => a,
            };

            if (roadInfo(x, z).d < 8) continue;

            seat(b, x, z, b.rng.range(3.4, 5.6));
        }
    }
}

fn shadeProps(b: *Builder) void {
    for (b.placed.items) |pl| {
        const info = api.props.info(pl.kind);
        const ext = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;

        if (info.group != .rock and @abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 2.5) continue;

        switch (info.group) {
            .tree => splat(pl.pos.x, pl.pos.z, @max(ext * 0.55, 2.5), 0.55),
            .building => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 2, 12), 0.5),
            .rock => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 1, 8), 0.4),
            .street => if (ext > 1.2) splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.6, 1, 4), 0.35),
            else => {},
        }
    }
}

fn local(b: *Builder, f: Footprint, e: K, lx: f32, lz: f32, turn: f32, sc: f32) void {
    put(b, e, f.x + lx * f.c + lz * f.s, f.z - lx * f.s + lz * f.c, std.math.atan2(f.s, f.c) + turn, sc);
}

fn dressHouses(b: *Builder) void {
    for (footprints[0..footprint_n], 0..) |f, i| {
        if (f.info.kind == kit.of(.base) or f.info.kind == kit.of(.top) or f.info.kind == kit.of(.lookout)) continue;

        var x0: f32 = 100;
        var z0: f32 = 100;
        var x1: f32 = -100;
        var z1: f32 = -100;

        for (f.info.blocks) |bl| {
            x0 = @min(x0, bl[0]);
            z0 = @min(z0, bl[1]);
            x1 = @max(x1, bl[2]);
            z1 = @max(z1, bl[3]);
        }

        if (x1 - x0 < 4 or z1 - z0 < 4) continue;

        const side: f32 = if (i % 2 == 0) 1 else -1;
        const wide = f.info.kind == kit.of(.cabin) or f.info.kind == kit.of(.barn) or f.info.kind == kit.of(.aframe) or f.info.kind == kit.of(.patrol);
        const gap: f32 = if (f.info.kind == kit.of(.refuge)) 0.6 else if (wide) 0.7 else 0.35;
        const wx = if (side > 0) x1 + gap else x0 - gap;
        const mid = (z0 + z1) * 0.5;

        local(b, f, .cordwood, wx, mid, hp, 1.3);

        if (i % 2 == 1) continue;

        const fx = x1 - 1.4;
        const fz = z1 + 0.7;

        if (f.info.kind == kit.of(.barn)) {
            local(b, f, .skis, -2.55, 5.52, 0, 1);
            local(b, f, .bench, 1.5, 5.62, 0, 1);
            continue;
        }
        if (f.info.kind == kit.of(.aframe)) {
            local(b, f, .logs, 1.4, 6.5, 0.1, 0.9);
            local(b, f, .cordwood, -1.9, 5.95, 0, 1.1);
            continue;
        }

        switch ((i / 2) % 4) {
            0 => {
                local(b, f, .skis, fx, fz - 0.4, 0, 1.0);
                local(b, f, .bench, fx - 2.6, fz, 0, 1.0);
            },
            1 => {
                local(b, f, .drum, fx, fz, 0, 1.0);
                local(b, f, .drum, fx - 1.1, fz + 0.2, 0.7, 0.95);
            },
            2 => {
                local(b, f, if (f.info.kind == kit.of(.chalet)) .bench else .skirack, fx - 0.4, fz + 0.15, 0, 1.0);
                local(b, f, .akja, fx - 2.8, fz + 0.6, hp - 0.25, 1.0);
            },
            else => {
                local(b, f, .logs, fx - 0.6, fz + 0.4, 0.1, 0.9);
                local(b, f, .cordwood, fx - 3.2, fz - 0.1, 0, 1.1);
            },
        }
    }
}

fn fieldStops(b: *Builder) void {
    const stops = [_][4]f32{
        .{ -44, -16, 0.3, 0 }, .{ 41.6, -26.6, -0.2, 2 }, .{ -46, 18, 1.2, 1 },
        .{ 4, 38, 0.5, 0 },    .{ 56, 32, -0.9, 1 },      .{ 22, 62, 2.6, 0 },
        .{ -64, -26, 0.8, 1 },
    };

    for (stops) |q| {
        if (!open(q[0], q[1], 4.5)) continue;

        claim(q[0], q[1], 4);

        if (q[3] > 1.5) {
            for (0..5) |i| {
                const a = @as(f32, @floatFromInt(i)) * 1.08 + 0.5;

                put(b, .fort, q[0] + @cos(a) * 2.7, q[1] + @sin(a) * 2.7, hp - a, 1.12);
            }
        } else if (q[0] > 3 and q[0] < 5) {
            group(b, q[0], q[1], -0.42, &.{
                .{ ki(.cordwood), 1.2, 0, 0, 1.7 },
                .{ ki(.cordwood), -2.1, 0.1, -0.05, 1.6 },
                .{ ki(.logs), -1.2, 5.0, 0.25, 1.7 },
                .{ ki(.trough), 4.2, 0.7, hp, 1.4 },
            });
        } else if (q[3] < 0.5) {
            group(b, q[0], q[1], q[2], &.{
                .{ ki(.cordwood), 0, 0, 0, 1.3 },
                .{ ki(.cordwood), 2.7, 0.1, 0.05, 1.2 },
                .{ ki(.logs), 1.35, 2.4, hp + 0.2, 1.4 },
                .{ ki(.drum), -1.9, 1.2, 0.3, 1.0 },
                .{ ki(.trough), 3.85, 1.55, hp, 1.1 },
            });
        } else {
            group(b, q[0], q[1], q[2], &.{
                .{ ki(.fort), 0, 0, 0, 1.4 },
                .{ ki(.fort), 2.8, 0.9, -0.6, 1.3 },
                .{ ki(.fort), -2.7, 0.7, 0.7, 1.25 },
                .{ ki(.toboggan), 0.4, -2.55, 1.2, 1.2 },
            });
        }
    }
}

fn pictured(b: *Builder) void {
    const firs = [_][3]f32{
        .{ 8.6, -70.2, 1.45 }, .{ 3.2, -72.6, 1.75 }, .{ -65.4, 11.6, 1.7 }, .{ -67.6, 13.4, 2.0 },
        .{ -44.2, 0.4, 1.8 },  .{ 12.2, 55.6, 2.1 },  .{ 17.6, 19.2, 2.1 },  .{ 14.8, -28.4, 1.5 },
    };

    for (firs, 0..) |f, i| put(b, if (i % 5 == 4) .pine else .spruce, f[0], f[1], f[0] * 1.7, if (i % 5 == 4) f[2] * 0.62 else f[2]);

    const rocks = [_][5]f32{
        .{ 0, -72.6, 45.2, 0.7, 3.4 }, .{ 1, -70.4, 49.4, 2.1, 1.7 }, .{ 1, -59.4, -4.8, 1.1, 2.0 }, .{ 0, 45.9, -17.3, 2.4, 0.62 },
        .{ 0, 9.2, 49.4, 1.2, 2.3 },   .{ 1, 12.4, 47.0, 2.8, 1.5 },
    };

    for (rocks) |r| sink(b, if (r[0] > 0.5) .boulders else .outcrop, r[1], r[2], r[3], r[4], 0.3);

    for ([_][3]f32{ .{ 1.9, 0.6, 0.5 }, .{ 1.2, 1.9, 1.4 }, .{ -1.4, 1.6, 2.4 }, .{ -2.0, 0.1, 0.2 }, .{ -1.1, -1.7, 1.1 } }) |s| put(b, .stool, -62 + s[0], 40 + s[1], s[2], 1);
    for ([_][3]f32{ .{ 1.4, -1.9, 0.5 }, .{ -0.6, -2.3, 1.4 }, .{ -2.4, -1.0, 2.4 } }) |s| put(b, .stool, -6 + s[0], -13 + s[1], s[2], 1);
    for ([_][3]f32{ .{ 2.0, 0.9, 0.5 }, .{ 0.7, -2.1, 1.4 } }) |s| put(b, .stool, 67 + s[0], 9 + s[1], s[2], 1);

    fenceRow(b, -55.6, 5.4, -55.6, 11.4);
    fenceRow(b, 23.4, 33.4, 28.6, 40.4);
    fenceRow(b, -33.6, -37.0, -27.6, -41.0);
    fenceRow(b, 57.4, 42.0, 57.4, 34.0);
    fenceRow(b, -6.0, 45.6, 2.0, 45.6);

    put(b, .lantern, 17.4, 5.6, 2.6, 1);
    put(b, .lantern, -23.6, -31.6, 0.4, 1);
    put(b, .lantern, 45.6, -56.4, 2.0, 1);
    put(b, .lantern, -55.4, -58.0, 1.0, 1);
    put(b, .kitbox, 52.2, 13.2, -0.3, 1);
    put(b, .poles, 53.6, 8.0, 0.2, 1);
    put(b, .poles, 51.9, 7.6, 0.7, 1);
    put(b, .cone, 63.95, 13.6, 0, 1);
    put(b, .cordwood, 62.2, 13.9, 0.1, 1.4);
    put(b, .bench, 60.2, 11.4, 3.3, 1.2);

    _ = house(b, .shed, 33.0, 3.0, hp);
    put(b, .cordwood, 34.1, 2.5, hp, 1.35);
    put(b, .kitbox, 33.6, 0.5, 1.9, 1);
}

pub fn roadGap(x: f32, z: f32) f32 {
    return roadInfo(x, z).d - road_half;
}

pub fn openSnow(x: f32, z: f32, r: f32) bool {
    return roadInfo(x, z).d > road_half + r and pondDist(x, z) > 1 + r and pathDist(x, z) > 1.4 + r * 0.5 and wallDist(x, z) > 0.8 + r;
}

fn build(b: *Builder) void {
    claim_n = 0;
    footprint_n = 0;
    @memset(&shade_grid, 0);

    claimPads();
    lift(b);
    village(b);
    lake(b);
    westFarm(b);
    piste(b);
    square(b);
    summit(b);
    midfield(b);
    fieldStops(b);
    forest(b);
    rimDressing(b);
    dressHouses(b);
    roadLights(b);
    pictured(b);
    api.bed(b, &.{ kit.of(.rails), kit.of(.post), kit.of(.stool), kit.of(.kitbox), kit.of(.fort), kit.of(.flood), kit.of(.logs), kit.of(.cordwood), kit.of(.trough), kit.of(.bench), kit.of(.drum), kit.of(.lookout), kit.of(.boulders), kit.of(.slab) }, 1);
    shadeProps(b);
}
