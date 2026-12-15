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
    .note = "Ski village, lift line and snowbound ridges",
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
        .grade_sat = 1.02,
        .fog = 0.00225,
        .fog_color = .{ 0.64, 0.71, 0.78 },
        .amb_sky = .{ 0.82, 0.94, 1.2 },
        .amb_ground = .{ 0.86, 0.9, 1.0 },
        .shade_tint = .{ 0.94, 0.98, 1.05 },
        .zenith = .{ 0.13, 0.28, 0.51 },
        .ao = 0.75,
        .sun_light = .{ 0.88, 0.81, 0.73 },
        .sky_fill = .{ 0.69, 0.75, 0.83 },
        .ground_fill = .{ 0.75, 0.79, 0.84 },
        .haze = 0.68,
        .fog_start = 26,
        .cloud_horizon = 0.215,
        .sky = "alpine_day",
        .sky_sun = 0.66,
        .sky_blend = 0.63,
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

fn couloir(x: f32, z: f32) f32 {
    const ang = std.math.atan2(z, x);
    const warp = (t.fbm(x * 0.021 + 5, z * 0.021 - 1) - 0.47) * 7;
    const a = 0.5 + 0.5 * @sin(ang * 29 + warp);
    const b = 0.5 + 0.5 * @sin(ang * 23 - warp * 0.8 + 1.9);
    const gate = t.smooth(0.3, 0.62, t.fbm(x * 0.045 - 3, z * 0.045 + 8));

    return @max(t.smooth(0.55, 0.93, a) * gate, t.smooth(0.7, 0.96, b) * (1 - gate * 0.6));
}

fn bell(v: f32, c: f32, w: f32) f32 {
    const q = (v - c) / w;

    return @exp(-q * q);
}

fn notch(x: f32, z: f32) f32 {
    const sw = @sqrt((x + 94) * (x + 94) + (z + 80) * (z + 80));
    const north = @sqrt((x - 43) * (x - 43) + (z - 94) * (z - 94));

    return @max(1 - t.smooth(12, 38, sw), 1 - t.smooth(10, 42, north));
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
    const crest = 11 + 10 * along + 15 * peak * ridged * ridged + 4 * crags;
    const main = m * crest;
    const shoulder = t.smooth(def.play - 2, def.play + 6, e) * 1.5;

    return (@max(foot, main) + shoulder + crags * m * 1.5) * (1 - 0.55 * notch(x, z));
}

fn height(x: f32, z: f32) f32 {
    const n1 = t.fbm(x * 0.018 + 3, z * 0.018 - 7);
    const n2 = t.fbm(x * 0.06, z * 0.06);
    const groom = 1 - t.smooth(18, 34, pisteDist(x, z));
    const lane = t.smooth(road_half, road_half + 6, roadInfo(x, z).d);
    const bumps = ((n1 - 0.45) * 3.5 + (n2 - 0.45) * 1.2) * (1 - 0.8 * groom) * (0.3 + 0.7 * lane);
    var h = rise(x, z) + bumps + moundAt(x, z) * lane;

    h += t.smooth(-30, -70, x) * 4 * n2;

    const vm = villageMask(x, z);

    h = h * (1 - vm) + (0.6 + (n2 - 0.45) * 0.5) * vm;

    const pd = pondDist(x, z);

    if (pd < 6) h = std.math.lerp(h, 0.12, 1 - t.smooth(-2, 6, pd));

    return h + mountains(x, z);
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const h = t.height(x, z);
    const vary = 0.95 + t.fbm(x * 0.11, z * 0.11) * 0.1;
    const drift = t.fbm(x * 0.022 + 4, z * 0.022);
    const wind = t.fbm(x * 0.052 + z * 0.019, z * 0.15 - drift * 4.0);
    const powder = mix3(.{ 181, 201, 215 }, .{ 220, 226, 226 }, t.smooth(0.24, 0.72, drift));
    var c = mix3(powder, .{ 229, 230, 225 }, t.smooth(0.50, 0.73, wind) * 0.58);
    const sastrugi = t.fbm((x * 0.83 + z * 0.56) * 0.05 + 3, (z * 0.83 - x * 0.56) * 0.24 - 2);

    c = mix3(c, .{ 170, 189, 207 }, t.smooth(0.52, 0.72, sastrugi) * 0.32);
    c = mix3(c, .{ 236, 238, 237 }, t.smooth(0.34, 0.16, sastrugi) * 0.4);

    const pd = pisteDist(x, z);
    const lane = 1 - t.smooth(13, 19, pd + wind * 2);
    const traverse = x - pisteX(z);
    const cord = 0.5 + 0.5 * @cos(traverse * 4.2);
    const piste_snow = mix3(.{ 189, 205, 214 }, .{ 212, 220, 223 }, wind * 0.7 + cord * 0.3);

    c = mix3(c, piste_snow, lane * 0.6);

    const rut = t.fbm(x * 0.32, z * 0.51);
    const trail = pathDist(x, z) + (wind - 0.5) * 0.9 + (rut - 0.5) * 0.5;
    const trodden = 1 - t.smooth(0.6, 1.5, trail);

    c = mix3(c, mix3(.{ 186, 194, 200 }, .{ 206, 212, 216 }, rut), trodden * 0.8);
    c = mix3(c, .{ 150, 134, 112 }, trodden * t.smooth(0.55, 0.75, rut) * 0.5);

    const rh = roadInfo(x, z);
    const streak = t.fbm(rh.s * 0.09 + 3, rh.lat * 0.95 - 2);
    const lat = @abs(rh.lat + 0.3 * @sin(rh.s * 0.21) + (drift - 0.5) * 0.9);
    const edge = lat + (drift - 0.5) * 2.0 + (streak - 0.5) * 0.9;
    const carriageway = 1 - t.smooth(road_half - 0.5, road_half + 0.9, edge);
    const track = @max(1 - t.smooth(0.25, 0.85, @abs(lat - 1.25 + (streak - 0.5) * 0.3)), (1 - t.smooth(0.25, 0.8, @abs(lat - 3.0 + (streak - 0.5) * 0.4))) * 0.7);
    const mud = mix3(.{ 136, 124, 107 }, .{ 173, 159, 138 }, t.smooth(0.3, 0.72, streak));
    const crust = t.smooth(0.12, 0.48, wind * 0.65 + streak * 0.66 - track * 0.67 + (1 - t.smooth(0.0, 0.85, lat)) * 0.15);
    const slush = mix3(mud, mix3(.{ 192, 196, 197 }, .{ 214, 219, 221 }, wind), crust * 0.9);

    c = mix3(c, slush, carriageway);

    const spray = (1 - t.smooth(road_half + 0.6, road_half + 2.8, edge)) * (1 - carriageway);

    c = mix3(c, .{ 156, 142, 122 }, spray * 0.35 * t.smooth(0.35, 0.7, streak));

    const bank = t.smooth(road_half + 1.1, road_half + 2.0, edge) * (1 - t.smooth(road_half + 2.2, road_half + 3.8, edge));

    c = mix3(c, .{ 226, 231, 232 }, bank * 0.7);
    c = mix3(c, .{ 162, 181, 196 }, bank * t.smooth(road_half + 2.2, road_half + 3.1, edge) * 0.45);

    const under = shadeAt(x, z);

    c = mix3(c, .{ 182, 186, 192 }, t.smooth(0.25, 0.7, under) * (1 - carriageway) * 0.6);

    const wall = wallDist(x, z) + (wind - 0.5) * 0.5;
    const drift_lip = t.smooth(0.5, 1.1, wall) * (1 - t.smooth(1.3, 2.6, wall));

    c = mix3(c, .{ 128, 145, 164 }, (1 - t.smooth(0.0, 1.7, wall)) * 0.78);
    c = mix3(c, .{ 232, 236, 238 }, drift_lip * 0.45);

    const peak = t.smooth(def.play + 2, def.half - 14, rimEdge(x, z));
    const gx = (t.height(x + 3, z) - t.height(x - 3, z)) / 6;
    const gz = (t.height(x, z + 3) - t.height(x, z - 3)) / 6;
    const grad = @sqrt(gx * gx + gz * gz);
    const along = t.fbm(x * 0.013 + 3, z * 0.013 - 8);
    const dip = (t.fbm(x * 0.007 + 2, z * 0.007 - 5) - 0.47) * 30 + x * 0.03 - z * 0.025;
    const sv = (h + dip) * (std.math.tau / 19.0);
    const strata = 0.5 + 0.5 * @sin(sv);
    var rock = mix3(.{ 74, 78, 86 }, .{ 116, 114, 110 }, strata * 0.4 + along * 0.6);

    rock = mix3(rock, .{ 122, 110, 96 }, t.smooth(0.5, 0.75, along) * strata * 0.55);

    const breakup = t.smooth(0.32, 0.56, t.fbm(x * 0.05 + h * 0.06, z * 0.05 - h * 0.045));
    const ledge = t.smooth(0.62, 0.86, strata) * t.smooth(0.3, 0.6, breakup);
    const gully = couloir(x, z) * (0.35 + 0.65 * breakup);
    const crest = t.smooth(28, 60, h + along * 14);
    const exposed = t.smooth(1.25, 2.0, grad + (along - 0.47) * 0.9 + crest * 0.35) * (1 - gully * 0.9) * (1 - ledge * 0.7);
    const wall_snow = mix3(.{ 176, 194, 212 }, .{ 228, 233, 236 }, t.smooth(0.15, 0.85, along * 0.5 + strata * 0.2 + (1 - t.smooth(0.7, 2.0, grad)) * 0.5));
    const mountain = mix3(wall_snow, rock, exposed);
    const reach = @max(peak, t.smooth(0.7, 1.3, grad));
    const scree = t.smooth(0.35, 0.6, grad) * (1 - t.smooth(0.7, 1.1, grad)) * t.smooth(0.5, 0.66, t.fbm(x * 0.09, z * 0.09)) * t.smooth(0.05, 0.4, peak);

    c = mix3(c, .{ 152, 160, 165 }, scree * 0.45);
    c = mix3(c, mountain, reach);

    const pdist = pondDist(x, z);
    const depth = 1 - t.smooth(-8.5, -0.6, pdist);
    const ice = mix3(.{ 133, 178, 186 }, .{ 67, 123, 142 }, depth * (0.74 + 0.26 * wind));
    const qx = x - pond[0];
    const qz = z - pond[1];
    const kink = @abs(qz + 1.8) * 0.23 + @sin(qz * 0.56) * 0.18;
    const fracture = @min(@abs(qx - kink - 2.2), @abs(qz - qx * 0.37 - 0.8));
    const seam = 1 - t.smooth(0.07, 0.35, fracture);
    const floe = t.smooth(0.40, 0.66, rut - depth * 0.14);
    var lakec = mix3(ice, .{ 186, 209, 214 }, floe * 0.71);

    lakec = mix3(lakec, .{ 208, 227, 228 }, seam * 0.77);

    const shore = pdist + (wind - 0.5) * 2.5;

    c = mix3(c, lakec, 1 - t.smooth(-1.3, 0.48, shore));
    c = mix3(c, .{ 222, 229, 229 }, (1 - t.smooth(0.24, 1.7, @abs(shore - 0.65))) * 0.65);

    const ao = 1 - 0.36 * under;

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

fn sink(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32, d: f32) void {
    b.putAt(kit.of(e), vec(x, t.height(x, z) - d, z), yaw, s);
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
        .{ ki(.cordwood), 2.3, 0.1, 0.05, 1.25 },
        .{ ki(.logs), 1.2, 1.6, hp + 0.2, 1.3 },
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

    row(b, .fence, 0, -67, 14, -67, 2.1, 1.0);
    row(b, .fence, 33, -68, 47, -68, 2.1, 1.0);
    row(b, .fence, -55, 37, -43, 40, 2.1, 1.0);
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
    put(b, .skirack, -9.6, -12.2, hp, 1.2);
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
    put(b, .skis, lx - 1.5, lz + r + 2.4, 0.4, 1.2);

    for ([_][3]f32{ .{ 0.6, 3.2, 2.2 }, .{ 4.1, 3.4, 2.4 } }) |q| {
        const x = lx + @cos(q[0]) * (r + q[1]);
        const z = lz + @sin(q[0]) * (r + q[1]);

        sink(b, .boulders, x, z, q[0] * 3, q[2], 0.25);
    }

    claim(lx, lz, r + 2);
}

const lift_x: f32 = -18;
const lift_base_z: f32 = -15;

fn lift(b: *Builder) void {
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
        const y = api.world.lowest(lx, z, 1.2) + 0.4;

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

            b.putAt(kit.of(.rope), vec(lx, y, std.math.lerp(a.z, c.z, u)), 0, s);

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
        .{ ki(.drum), -4, 0, 0, 1.1 },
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

        put(b, e, px, pz, b.rng.range(0, std.math.tau), s);
        placed += 1;
    }

    if (placed > 3 and api.inArena(cx, cz, 4) and b.rng.next() < 0.3) {
        const a = turn + 1.3;

        put(b, .dwarf, cx + @cos(a) * 5.5, cz + @sin(a) * 5.5, b.rng.range(0, 6), b.rng.range(1.0, 1.4));
    }
}

fn forest(b: *Builder) void {
    const reach = def.play + 8;
    var spots: [9][2]f32 = undefined;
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
    b.putAt(kit.of(.outcrop), vec(x, api.world.lowest(x, z, s * 1.1) - s * 0.25, z), b.rng.range(0, 6), s);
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

        if (@abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 2.5) continue;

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
        const wx = if (side > 0) x1 + 0.35 else x0 - 0.35;
        const mid = (z0 + z1) * 0.5;

        local(b, f, .cordwood, wx, mid, hp, 1.3);

        if (i % 2 == 1) continue;

        const fx = x1 - 1.4;
        const fz = z1 + 0.7;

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
                local(b, f, .skirack, fx - 0.4, fz, 0, 1.0);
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
        .{ -44, -16, 0.3, 0 }, .{ 32, -36, -0.2, 1 }, .{ -46, 18, 1.2, 1 },
        .{ 4, 38, 0.5, 0 },    .{ 56, 32, -0.9, 1 },  .{ 22, 62, 2.6, 0 },
        .{ -64, -26, 0.8, 1 },
    };

    for (stops) |q| {
        if (!open(q[0], q[1], 4.5)) continue;

        claim(q[0], q[1], 4);

        if (q[3] < 0.5) {
            group(b, q[0], q[1], q[2], &.{
                .{ ki(.cordwood), 0, 0, 0, 1.3 },
                .{ ki(.cordwood), 2.2, 0.1, 0.05, 1.2 },
                .{ ki(.logs), 1.1, 1.7, hp + 0.2, 1.4 },
                .{ ki(.drum), -1.9, 1.2, 0.3, 1.0 },
                .{ ki(.trough), 3.6, 1.4, hp, 1.1 },
            });
        } else {
            group(b, q[0], q[1], q[2], &.{
                .{ ki(.fort), 0, 0, 0, 1.4 },
                .{ ki(.fort), 2.8, 0.9, -0.6, 1.3 },
                .{ ki(.fort), -2.7, 0.7, 0.7, 1.25 },
                .{ ki(.toboggan), 0.4, -2.2, 1.2, 1.2 },
            });
        }
    }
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
    shadeProps(b);
}
