const std = @import("std");
const api = @import("api.zig");
const k = @import("islands_kit.zig");

const tr = api.terrain;
const wd = api.world;
const Builder = api.Builder;
const Kind = api.Kind;
const Vec3 = api.Vec3;
const vec = api.vec;
const half_pi = api.half_pi;
const shade = api.shade;
const mix3 = api.mix3;
const kit = k.kit;
const K = k.K;

pub const def: api.Def = .{
    .name = "Islands",
    .note = "Hillside village, windmills",
    .tint = .{ 110, 180, 90 },
    .half = api.arena_half + api.arena_rim,
    .play = api.arena_half,
    .facet = 2.0,
    .height = height,
    .water = water,
    .sea = .{ .level = sea_y, .offshore = offshore, .open = true, .harbour = true },
    .layers = true,
    .uv_scale = 64,
    .street_contrast = 1.2,
    .ground = groundColor,
    .build = build,
    .spots = setSpots,
    .props = &k.table,
    .palette = .{
        .sun_dir = .{ -0.528, 0.689, -0.497 },
        .sun_elevation = 0.76,
        .sun_tint = .{ 1.05, 1.01, 0.96 },
        .grade_tint = .{ 1, 1, 1 },
        .grade_sat = 1.0,
        .fog = 0.0017,
        .fog_color = .{ 0.61, 0.78, 0.88 },
        .amb_sky = .{ 0.86, 0.98, 1.13 },
        .amb_ground = .{ 0.78, 0.76, 0.65 },
        .shade_tint = .{ 0.92, 0.97, 1.04 },
        .zenith = .{ 0.38, 0.57, 0.82 },
        .ao = 0.72,
        .sun_light = .{ 0.97, 0.90, 0.80 },
        .sky_fill = .{ 0.54, 0.63, 0.74 },
        // The whitewashed terraces throw light into the harbour lanes.
        .ground_fill = .{ 0.69, 0.68, 0.65 },
        .haze = 0.36,
        .sun_disk = 0.82,
        .fog_start = 35,
        .cloud_horizon = 0.20,
        .sky = "harbour_noon",
        .sky_sun = 0.60,
        .sky_blend = 1.0,
    },
    .backdrop = .{ 34, 112, 150 },
    // The open-water disc meets the last row of coastal terrain just below
    // its surface. A lower disc creates a visible step and a false shadow line.
    .floor_y = sea_y - 0.02 - 0.15 - 0.004,
    .grip = 0.84,
    .scatter = .{ .flowers = 0, .litter = 0, .pebbles = 0.45 },
};

pub var noon = true;

const sea_y: f32 = 0.35;
const pier_x: f32 = 46;
const cell: f32 = 4.4;
const tier: f32 = 3.3;
const cols: i32 = 25;
const rows: i32 = 13;
const tiers: i32 = 5;
const vx0: f32 = -55.0;
const vz0: f32 = -60;
const y0: f32 = 1.3;
const pier_tip: f32 = vz0 - cell * 3;
const quay_tip: f32 = vx0 + cell * @as(f32, @floatFromInt(cols + 2));
const quay_end: f32 = api.arena_half - 5;
const summit = [2]f32{ -4, 22 };
const mills = [_][3]f32{ .{ -26, 12, 0.4 }, .{ -6, 32, 0.1 }, .{ 18, 20, -0.3 } };

pub fn villageMask(x: f32, z: f32) f32 {
    if (tr.current != .islands) return 0;

    return 1 - tr.smooth(0, 6, villageOut(x, z));
}

fn villageOut(x: f32, z: f32) f32 {
    const x1 = vx0 + cell * @as(f32, @floatFromInt(cols));
    const z1 = vz0 + cell * @as(f32, @floatFromInt(rows));
    const dx = @max(vx0 - x, x - x1, 0);
    const dz = @max(vz0 - z, z - z1, 0);

    return @sqrt(dx * dx + dz * dz);
}

fn villageInset(x: f32, z: f32) f32 {
    const x1 = vx0 + cell * @as(f32, @floatFromInt(cols));
    const z1 = vz0 + cell * @as(f32, @floatFromInt(rows));

    return @min(@min(x - vx0, x1 - x), @min(z - vz0, z1 - z));
}

fn rowLevel(r: i32) f32 {
    if (r < 3) return y0;

    const t = @divFloor(r - 3, 2);

    return y0 + @as(f32, @floatFromInt(if (@mod(r - 3, 2) == 1) t + 1 else t)) * tier;
}

fn rowOf(z: f32) i32 {
    return @intFromFloat(std.math.clamp(@floor((z - vz0) / cell), 0, @as(f32, @floatFromInt(rows - 1))));
}

fn terraceLevel(x: f32, z: f32) f32 {
    const x1 = vx0 + cell * @as(f32, @floatFromInt(cols));
    const inset = @min(x - vx0, x1 - x);
    var r: i32 = 4;

    while (r < rows) : (r += 2) {
        const front = vz0 + cell * @as(f32, @floatFromInt(r));
        const ahead = z - front;

        if (ahead <= -def.facet + 0.01 or ahead >= def.facet - 0.01) continue;

        const gap = @mod(front + def.half + 0.01, def.facet) - 0.01;
        const sunk = inset >= def.facet;

        if (ahead > 0.01) return rowLevel(if (sunk and inset >= def.facet * 2) r else r - 1);

        return rowLevel(r - 1) - if (sunk) tier * @max(gap, 0) / (def.facet - gap) else 0;
    }

    return rowLevel(rowOf(z));
}

fn villageRamp(z: f32) f32 {
    const t = (z - vz0) / cell - 3;

    return y0 + std.math.clamp(t / 2, 0, @as(f32, @floatFromInt(tiers))) * tier;
}

pub fn islandEdge(x: f32, z: f32) f32 {
    const ang = std.math.atan2(z, x);

    return (api.arena_half - 4) * (0.96 + 0.06 * tr.fbm(@cos(ang) * 1.6 + 7.3, @sin(ang) * 1.6 + 3.1) + 0.02 * @sin(ang * 6 + 1.3));
}

fn squareNorm(x: f32, z: f32) f32 {
    const ax = @abs(x);
    const az = @abs(z);

    return std.math.pow(f32, ax * ax * ax * ax * ax * ax + az * az * az * az * az * az, 1.0 / 6.0);
}

pub fn coastDistance(x: f32, z: f32) f32 {
    return @min(islandEdge(x, z) - squareNorm(x, z), z - vz0);
}

fn dist(x: f32, z: f32, p: [2]f32) f32 {
    return @sqrt((x - p[0]) * (x - p[0]) + (z - p[1]) * (z - p[1]));
}

fn segDist(x: f32, z: f32, s: [4]f32) f32 {
    const dx = s[2] - s[0];
    const dz = s[3] - s[1];
    const l2 = dx * dx + dz * dz;
    const t = std.math.clamp(((x - s[0]) * dx + (z - s[1]) * dz) / l2, 0, 1);
    const px = s[0] + dx * t - x;
    const pz = s[1] + dz * t - z;

    return @sqrt(px * px + pz * pz);
}

const paths = [_][4]f32{
    .{ -8, -3, -26, 12 },
    .{ -26, 12, -6, 32 },
    .{ -6, 32, 18, 20 },
    .{ 18, 20, 10, -3 },
    .{ -26, 12, -58, 20 },
    .{ -58, 20, -60, -40 },
    .{ 18, 20, 56, 30 },
    .{ 56, 30, 60, -40 },
    .{ -6, 32, -8, 58 },
};

pub fn pathDistance(x: f32, z: f32) f32 {
    if (tr.current != .islands) return 1000;

    const wx = x + @sin(z * 0.08) * 1.6;
    const wz = z + @sin(x * 0.07) * 1.6;
    var best: f32 = 1000;

    for (paths) |s| best = @min(best, segDist(wx, wz, s));

    return best;
}

fn natural(x: f32, z: f32) f32 {
    const sd = dist(x, z, summit);
    const hill = 22 * (1 - tr.smooth(0, api.arena_half - 3, sd));
    const ridge = (tr.fbm(x * 0.02 + 4, z * 0.02 - 9) - 0.45) * 9;
    const bumps = (tr.fbm(x * 0.07, z * 0.07) - 0.5) * 1.6;

    return y0 + @max(0, hill + ridge + bumps);
}

const olives = [_][3]f32{
    .{ -47.0, 26.0, 2.45 },
    .{ -52.5, 8.5, 1.15 },
    .{ -47.5, 6.0, 0.75 },
    .{ -42.5, 10.0, 1.3 },
    .{ -53.5, 39.0, 1.2 },
    .{ -58.5, 34.0, 0.7 },
    .{ -50.0, 44.0, 0.85 },
    .{ -34.5, 31.5, 1.05 },
    .{ -33.0, 37.5, 0.65 },
    .{ -23.0, 48.5, 1.25 },
    .{ -28.0, 53.0, 0.75 },
    .{ -17.5, 53.5, 0.95 },
    .{ 3.5, 46.0, 1.1 },
    .{ 8.5, 42.5, 0.7 },
    .{ 33.0, 12.5, 0.9 },
    .{ 30.5, 17.5, 1.3 },
    .{ 46.5, 38.5, 1.05 },
    .{ 52.0, 43.0, 0.8 },
    .{ 51.5, 35.0, 0.65 },
    .{ 29.0, 50.0, 1.15 },
    .{ 33.5, 55.5, 0.7 },
};

fn groveMask(x: f32, z: f32) f32 {
    const wobble = (tr.fbm(x * 0.17 + 9, z * 0.17 - 4) - 0.5) * 9;
    var m: f32 = 0;

    for (olives) |o| m = @max(m, 1 - tr.smooth(2.2 * o[2], 4.6 * o[2] + 1.5, dist(x, z, .{ o[0], o[1] }) + wobble));

    return m;
}

fn landHeight(x: f32, z: f32) f32 {
    var h = natural(x, z);

    for (mills) |m| {
        const md = dist(x, z, .{ m[0], m[1] });

        if (md < 12) h = h * tr.smooth(5, 12, md) + natural(m[0], m[1]) * (1 - tr.smooth(5, 12, md));
    }

    return h;
}

fn height(x: f32, z: f32) f32 {
    const cd = coastDistance(x, z);

    if (cd < 0) return sea_y - 0.02 - 1.1 * tr.smooth(0, 3.8, -cd);

    if (z < vz0 + 1.5 and @abs(x - pier_x) < 8) return sea_y - 1.12;

    const out = villageOut(x, z);

    if (out <= 0) return terraceLevel(x, z) - 0.25 + 0.17 * tr.smooth(0.4, 1.6, villageInset(x, z));

    const quayside = z < vz0 + 20 and @abs(x) < quay_end + 2;
    var land = landHeight(x, z);

    if (quayside) land = land * tr.smooth(vz0 + 14, vz0 + 28, z) + y0 * (1 - tr.smooth(vz0 + 14, vz0 + 28, z));

    const vm = 1 - tr.smooth(0, 26, out);
    const blended = land * (1 - vm) + (villageRamp(z) - 0.25) * vm;
    const beach = tr.smooth(0, 7, cd);
    const cliff = tr.smooth(0.5, 0.62, tr.fbm(x * 0.02 + 5, z * 0.02 + 2));
    const shore = if (quayside and @abs(x) < quay_tip) 1 else if (quayside) tr.smooth(0, 3, z - vz0) else beach * (1 - cliff) + tr.smooth(0, 1.5, cd) * cliff;

    return sea_y + (blended - sea_y) * shore;
}

pub fn offshore(x: f32, z: f32) f32 {
    const px = @max(@abs(x - pier_x) - 2.2, 0);
    const pz = @max(pier_tip - z, z - vz0, 0);

    const quay = vz0 - z;
    const drop = @min(quay * 6.0, 6.6 + (quay - 1.1) * 0.8);
    const open = @max((squareNorm(x, z) - islandEdge(x, z)) * 1.5, drop);

    return @min(open, @sqrt(px * px + pz * pz) * 2.2);
}

fn water(x: f32, z: f32) bool {
    return coastDistance(x, z) < -0.5;
}

fn waterColor(cd: f32, x: f32, z: f32) api.Rgb {
    const d = -cd;
    const wave = tr.fbm(x * 0.05 + 3, z * 0.05 - 4) * 0.12 + 0.94;
    const shoal = mix3(.{ 182, 165, 141 }, .{ 92, 178, 166 }, tr.smooth(0.4, 4, d));
    const deep = [3]f32{ 34, 96, 126 };

    return shade(mix3(shoal, deep, tr.smooth(5, 18, d)), wave);
}

fn speck(i: i32, j: i32) f32 {
    var n: u32 = @bitCast(i *% 374761393 +% j *% 668265263);
    n = (n ^ (n >> 13)) *% 1274126177;

    return @as(f32, @floatFromInt((n ^ (n >> 16)) & 0xffff)) / 65535;
}

fn tuft(x: f32, z: f32, size: f32) f32 {
    const u = x / size;
    const v = z / size;
    const iu = @floor(u);
    const iv = @floor(v);
    var best: f32 = 0;

    for ([_]f32{ -1, 0, 1 }) |di| {
        for ([_]f32{ -1, 0, 1 }) |dj| {
            const i: i32 = @intFromFloat(iu + di);
            const j: i32 = @intFromFloat(iv + dj);
            const reach = 0.42 + 0.38 * speck(i + 91, j - 17);
            const away = @sqrt(squared(u - iu - di - speck(i, j)) + squared(v - iv - dj - speck(j + 53, i)));

            best = @max(best, 1 - away / reach);
        }
    }

    return best;
}

fn squared(v: f32) f32 {
    return v * v;
}

fn swell(x: f32, z: f32) f32 {
    return 0.50 * tuft(x, z, 0.72) + 0.50 * tuft(x + 37, z - 11, 0.38) + 0.38 * tr.fbm(x * 1.2 + 17, z * 1.2 - 23);
}

fn meadow(x: f32, z: f32, bare: f32, shelter: f32) [3]f32 {
    const reach = 0.2;
    const patch = tr.fbm(x * 0.11 + 17, z * 0.11 - 3);
    const fine = tr.fbm(x * 0.9 - 7, z * 0.9 + 5);
    const clump = tuft(x, z, 0.72);
    const blade = tuft(x + 37, z - 11, 0.38);
    const soil = mix3(.{ 160, 136, 110 }, .{ 126, 102, 80 }, fine);
    const straw = mix3(.{ 166, 138, 92 }, .{ 130, 106, 66 }, tr.smooth(0.3, 0.7, patch));
    const green = mix3(.{ 68, 86, 47 }, .{ 110, 119, 61 }, fine);
    const cover = tr.smooth(0.02, 0.36, @max(clump, blade * 0.85) + 0.24 + (patch - 0.5) * 0.6 - bare);
    // Keep the driest straw on the exposed ridges. Beneath the olives,
    // grass follows the larger moisture patches across individual tufts.
    const fresh = tr.smooth(0.38, 0.59, patch + 0.17 * shelter + (fine - 0.47) * 0.31);
    var c = mix3(soil, mix3(straw, green, fresh * (0.3 + 0.4 * shelter)), cover);

    if (speck(@intFromFloat(@floor(x / 0.44)), @intFromFloat(@floor(z / 0.44))) > 0.965 - bare * 0.08) c = mix3(c, .{ 206, 190, 160 }, 0.6);

    const lit = std.math.clamp((swell(x + reach * 0.706, z - reach * 0.708) - swell(x - reach * 0.706, z + reach * 0.708)) * -0.6, -0.24, 0.12);

    return .{ c[0] * (1 + lit), c[1] * (1 + lit), c[2] * (1 + lit * 0.9) };
}

fn groundColor(x: f32, z: f32) api.Rgb {
    const cd = coastDistance(x, z);

    if (cd < 0) return waterColor(cd, x, z);

    const n = tr.normal(x, z);
    const slope = 1 - n.y;
    const light = api.light(x, z);
    const h = tr.height(x, z);
    const fleck = tr.fbm(x * 0.3 - 7, z * 0.3 + 5);

    if (villageMask(x, z) > 0.5) {
        const wind = tr.fbm(x * 0.095 + 5, z * 0.10 - 12);
        const paving = mix3(.{ 172, 163, 148 }, .{ 200, 188, 168 }, tr.smooth(0.28, 0.75, wind));
        return shade(paving, light * (0.95 + fleck * 0.10));
    }

    if (z < vz0 + 20 and @abs(x) < quay_end + 2) return shade(mix3(.{ 204, 189, 159 }, .{ 188, 172, 142 }, fleck), light);

    const g = groveMask(x, z);

    const pd = pathDistance(x, z);
    const grit = tr.fbm(x * 1.34 - 16, z * 1.17 + 9);
    const ledge = tr.smooth(0.13, 0.41, slope + (fleck - 0.5) * 0.24 + (grit - 0.47) * 0.16);
    const hillside = if (ledge >= 1) [3]f32{ 0, 0, 0 } else meadow(x, z, ledge * 0.3, g);
    // Cultivated terraces keep a strip of dry earth between each grassy bank.
    const row = @sin(h * 1.65 + x * 0.22 + fleck * 1.3);
    const tilth = mix3(.{ 146, 119, 87 }, .{ 137, 143, 96 }, tr.smooth(-0.64, 0.38, row));
    const field = mix3(hillside, tilth, g * 0.32);
    const core = mix3(.{ 146, 139, 122 }, .{ 206, 196, 173 }, tr.smooth(0.28, 0.63, fleck + (grit - 0.47) * 0.5));
    const joint = @mod(h * 1.53 + x * 0.06 + (fleck - 0.47) * 0.54 + grit * 0.17, 1.0);
    const limestone = mix3(core, .{ 106, 99, 85 }, (1 - tr.smooth(0.035, 0.15, @abs(joint - 0.5))) * 0.72);
    const base = mix3(field, limestone, ledge);
    const verge = pd + (fleck - 0.48) * 2.2 + (grit - 0.47) * 1.52;
    const chips = tr.smooth(0.49, 0.67, grit) * tr.smooth(0.45, 1.66, verge);
    const path = mix3(mix3(.{ 167, 145, 108 }, .{ 203, 185, 151 }, fleck), core, chips);
    const land = mix3(path, base, tr.smooth(1.02, 2.66, verge));

    // Combine elevation and distance so low coves carry a wider strip of
    // wet sand than the steep banks. Feather the upper beach into the scrub.
    const bank = cd + (fleck - 0.47) * 3.2;
    const beach = (1 - tr.smooth(5, 10, bank)) * (1 - tr.smooth(0.86, 1.92, h - sea_y));
    if (beach <= 0) return shade(land, light);

    const wet = 1 - tr.smooth(0.16, 0.88, h - sea_y + bank * 0.075);
    const shingle = mix3(.{ 185, 168, 137 }, .{ 227, 213, 179 }, fleck);
    const strand = mix3(mix3(shingle, .{ 129, 118, 102 }, wet), limestone, tr.smooth(0.45, 0.65, grit + ledge * 0.26) * 0.74);
    return shade(mix3(land, strand, beach), light);
}

var occ: [430 * 430]u8 = undefined;

fn occIndex(x: f32, z: f32) ?usize {
    const ix: i32 = @intFromFloat(@floor(x + 215));
    const iz: i32 = @intFromFloat(@floor(z + 215));

    if (ix < 0 or iz < 0 or ix >= 430 or iz >= 430) return null;

    return @intCast(iz * 430 + ix);
}

fn taken(x: f32, z: f32, r: f32) bool {
    var dz: f32 = -r;

    while (dz <= r) : (dz += 1) {
        var dx: f32 = -r;

        while (dx <= r) : (dx += 1) {
            if (occIndex(x + dx, z + dz)) |i| {
                if (occ[i] != 0) return true;
            }
        }
    }

    return false;
}

fn claim(x: f32, z: f32, r: f32) void {
    var dz: f32 = -r;

    while (dz <= r) : (dz += 1) {
        var dx: f32 = -r;

        while (dx <= r) : (dx += 1) {
            if (occIndex(x + dx, z + dz)) |i| occ[i] = 1;
        }
    }
}

fn claimRect(x0: f32, z0: f32, x1: f32, z1: f32) void {
    var z = z0;

    while (z <= z1) : (z += 1) {
        var x = x0;

        while (x <= x1) : (x += 1) {
            if (occIndex(x, z)) |i| occ[i] = 1;
        }
    }
}

fn of(e: K) Kind {
    return kit.of(e);
}

fn rnd(b: *Builder) f32 {
    return b.rng.next();
}

fn spin(b: *Builder) f32 {
    return b.rng.range(0, std.math.tau);
}

fn quarter(b: *Builder) f32 {
    return @floor(b.rng.next() * 3.99) * half_pi;
}

fn cellX(c: i32) f32 {
    return vx0 + (@as(f32, @floatFromInt(c)) + 0.5) * cell;
}

fn cellZ(r: i32) f32 {
    return vz0 + (@as(f32, @floatFromInt(r)) + 0.5) * cell;
}

fn box(b: *Builder, x0: f32, ya: f32, z0: f32, x1: f32, yb: f32, z1: f32) void {
    b.solid(.{ .box = .{ .min = vec(x0, ya, z0), .max = vec(x1, yb, z1) } });
}

var spawn_list: std.ArrayList(Vec3) = .empty;
var spawn_yaw: std.ArrayList(f32) = .empty;
var anchor_list: std.ArrayList(Vec3) = .empty;
var park_list: std.ArrayList(wd.Spot) = .empty;

fn spawnAt(b: *Builder, x: f32, y: f32, z: f32, yaw: f32) void {
    spawn_list.append(b.gpa, vec(x, y, z)) catch {};
    spawn_yaw.append(b.gpa, yaw) catch {};
}

fn loot(b: *Builder, x: f32, y: f32, z: f32) void {
    wd.kit_loot.append(b.gpa, vec(x, y + 0.1, z)) catch {};
}

fn busy(x: f32, z: f32) bool {
    return tr.fbm(x * 0.11 + 3.7, z * 0.19 - 11.3) > 0.43;
}

fn place(b: *Builder, show: bool, kind: Kind, pos: Vec3, yaw: f32, scale: f32) void {
    if (show) b.putAt(kind, pos, yaw, scale);
}

fn villageBlock(b: *Builder, c: i32, r: i32, top: f32) void {
    const x = cellX(c);
    const z = cellZ(r);
    const h = cell * 0.5;

    b.putAt(of(.block), vec(x, top, z), 0, 1);
    box(b, x - h, top - 17, z - h - 0.1, x + h, top, z + h);
}

fn houseKind(b: *Builder, c: i32, k_: i32) struct { kind: Kind, floors: f32, dome: bool } {
    const roll = rnd(b);
    const mid = @abs(c - 12) < 6;

    if (mid and k_ >= 3 and roll < 0.06) return .{ .kind = of(.cube3), .floors = 3, .dome = false };

    if (roll < 0.07) return .{ .kind = of(.dome1), .floors = 1, .dome = true };

    if (roll < 0.1 and k_ > 1) return .{ .kind = of(.dome2), .floors = 2, .dome = true };

    if (roll < 0.38) return .{ .kind = b.rng.pick(Kind, &.{ of(.cube2), of(.cube2b), of(.cube2c) }), .floors = 2, .dome = false };

    if (roll < 0.46) return .{ .kind = b.rng.pick(Kind, &.{ of(.cave1), of(.cave1) }), .floors = 1, .dome = false };

    if (roll < 0.54) return .{ .kind = of(.cube1p), .floors = 1, .dome = false };

    return .{ .kind = b.rng.pick(Kind, &.{ of(.cube1), of(.cube1), of(.cube1b), of(.cube1c), of(.cube1b) }), .floors = 1, .dome = false };
}

fn hrand(x: f32, z: f32, salt: u32) f32 {
    const ix: u32 = @bitCast(@as(i32, @intFromFloat(@floor(x * 7.31))));
    const iz: u32 = @bitCast(@as(i32, @intFromFloat(@floor(z * 5.17))));
    var h: u32 = (ix *% 73856093) ^ (iz *% 19349663) ^ (salt *% 83492791);

    h ^= h >> 13;
    h *%= 0x5bd1e995;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

const Opening = struct { u: f32, door: bool };

const patterns = [4][]const Opening{
    &.{ .{ .u = 0.31, .door = true }, .{ .u = 0.76, .door = false } },
    &.{.{ .u = 0.5, .door = false }},
    &.{ .{ .u = 0.23, .door = false }, .{ .u = 0.69, .door = true } },
    &.{},
};

const face_w: f32 = 4.28;
const face_p0 = [4][2]f32{ .{ -2.14, 2.14 }, .{ 2.14, 2.14 }, .{ 2.14, -2.14 }, .{ -2.14, -2.14 } };
const face_t = [4][2]f32{ .{ 1, 0 }, .{ 0, -1 }, .{ -1, 0 }, .{ 0, 1 } };
const face_n = [4][2]f32{ .{ 0, 1 }, .{ 1, 0 }, .{ 0, -1 }, .{ -1, 0 } };

fn kindSpin(kind: Kind) i32 {
    if (kind == of(.cube1b) or kind == of(.cube1p) or kind == of(.cube2b)) return 1;

    if (kind == of(.cube1c) or kind == of(.cube2c)) return 2;

    if (kind == of(.cube3)) return 3;

    return 0;
}

const Span = struct {
    lo: [10]f32 = undefined,
    hi: [10]f32 = undefined,
    n: usize = 0,

    fn add(s: *Span, lo: f32, hi: f32) void {
        if (s.n == s.lo.len) return;

        s.lo[s.n] = lo;
        s.hi[s.n] = hi;
        s.n += 1;
    }

    fn free(s: *const Span, lo: f32, hi: f32) bool {
        if (lo < 0.08 or hi > face_w - 0.08) return false;

        for (s.lo[0..s.n], s.hi[0..s.n]) |a, c| {
            if (hi > a and lo < c) return false;
        }

        return true;
    }
};

fn wallPut(b: *Builder, kind: Kind, x: f32, z: f32, yaw: f32, face: usize, u: f32, out: f32, y: f32, wyaw: f32, scale: f32) void {
    const lx = face_p0[face][0] + face_t[face][0] * u + face_n[face][0] * out;
    const lz = face_p0[face][1] + face_t[face][1] * u + face_n[face][1] * out;
    const q = wd.rotPoint(x, z, yaw, lx, lz);

    b.putAt(kind, vec(q[0], y, q[1]), wyaw, scale);
}

fn wallDetail(b: *Builder, kind: Kind, x: f32, z: f32, base: f32, floors: f32, yaw: f32, plaza: bool) void {
    const spin_k = kindSpin(kind);
    const nfl: i32 = @intFromFloat(floors);

    for (0..4) |i| {
        const n = wd.rotPoint(0, 0, yaw, face_n[i][0], face_n[i][1]);
        const south = n[1] < -0.5;
        const north = n[1] > 0.5;

        if (!south and !north) continue;

        const wyaw = std.math.atan2(n[0], n[1]);
        const fi: i32 = @intCast(i);
        const f0 = patterns[@intCast(@mod(fi - spin_k, 4))];
        var vent = false;
        var any = false;

        for (f0) |o| vent = vent or o.door;

        var f: i32 = 0;

        while (f < nfl) : (f += 1) any = any or patterns[@intCast(@mod(fi - spin_k - f, 4))].len > 0;

        f = 0;

        while (f < nfl) : (f += 1) {
            if (north and f == 0) continue;

            const pat = patterns[@intCast(@mod(fi - spin_k - f, 4))];
            const fy = base + @as(f32, @floatFromInt(f)) * tier;
            const top_floor = f == nfl - 1;
            const salt: u32 = @intCast(i * 7 + @as(usize, @intCast(f)) * 31);
            var used: Span = .{};

            for (pat) |o| {
                const ox = o.u * face_w;

                if (o.door and f == 0) {
                    if (o.u < 0.5) used.add(ox - 0.62, ox + 0.95) else used.add(ox - 0.95, ox + 0.62);
                } else used.add(ox - (if (o.door) @as(f32, 0.72) else 0.84), ox + (if (o.door) @as(f32, 0.72) else 0.84));
            }

            if (top_floor and vent) used.add(2.1, 2.52);

            if (top_floor and !any) used.add(2.4, 2.9);

            if (top_floor and any and f0.len == 1) used.add(3.58, 4.08);

            if (f == 0 and f0.len <= 1) used.add(0.08, 1.5);

            const r0 = hrand(x + @as(f32, @floatFromInt(i)), z + fy, salt);
            const r1 = hrand(x - fy, z + @as(f32, @floatFromInt(i)), salt + 3);

            if (r0 < 0.5) {
                const cands = [_]f32{ 0.3, 2.9, 1.7, 3.3, 0.6, 2.4, 1.2 };
                const start: usize = @intFromFloat(r1 * 6.99);

                for (0..cands.len) |j| {
                    const u = cands[(start + j) % cands.len];

                    if (!used.free(u - 0.2, u + 0.74)) continue;

                    if (top_floor and vent and u < 2.52 and u + 1.35 > 2.1) continue;

                    wallPut(b, of(.pipes), x, z, yaw, i, u, 0.005, fy, wyaw, 1);
                    used.add(u - 0.2, u + 0.74);

                    break;
                }
            }

            if (r1 < 0.42) {
                const cands = [_]f32{ 3.6, 0.6, 2.2, 1.4, 3.1, 1.0 };
                const start: usize = @intFromFloat(r0 * 5.99);

                for (0..cands.len) |j| {
                    const u = cands[(start + j) % cands.len];

                    if (!used.free(u - 0.52, u + 0.52)) continue;

                    wallPut(b, of(.ac), x, z, yaw, i, u, 0.005, fy, wyaw, 1);
                    used.add(u - 0.52, u + 0.52);

                    break;
                }
            }

            if (!south or f != 0) continue;

            for (pat) |o| {
                if (!o.door) continue;

                const ox = o.u * face_w;
                const r2 = hrand(x + ox, z, salt + 11);

                if (r2 < (if (plaza) @as(f32, 0.8) else 0.42)) wallPut(b, of(.awning), x, z, yaw, i, ox, 0.005, fy, wyaw, 1);
            }
        }
    }
}

var last_chimney: [2]f32 = .{ 0, 0 };

fn vaultRoof(b: *Builder, x: f32, z: f32, base: f32, yaw: f32) void {
    const h = cell * 0.5;
    const along_z = @abs(@cos(yaw)) > 0.5;
    const steps = [_][4]f32{ .{ 0.86, 1.72, 3.02, 2.84 }, .{ 1.72, 2.2, 2.84, 2.6 } };

    if (along_z) box(b, x - 0.86, base + 2.5, z - h, x + 0.86, base + 3.06, z + h) else box(b, x - h, base + 2.5, z - 0.86, x + h, base + 3.06, z + 0.86);

    for (steps) |p| {
        if (along_z) {
            b.solid(.{ .ramp = .{ .min = vec(x - p[1], base + p[3], z - h), .max = vec(x - p[0], base + p[2], z + h), .rise = .pos_x } });
            b.solid(.{ .ramp = .{ .min = vec(x + p[0], base + p[3], z - h), .max = vec(x + p[1], base + p[2], z + h), .rise = .neg_x } });
        } else {
            b.solid(.{ .ramp = .{ .min = vec(x - h, base + p[3], z - p[1]), .max = vec(x + h, base + p[2], z - p[0]), .rise = .pos_z } });
            b.solid(.{ .ramp = .{ .min = vec(x - h, base + p[3], z + p[0]), .max = vec(x + h, base + p[2], z + p[1]), .rise = .neg_z } });
        }
    }
}

fn villageHouse(b: *Builder, kind: Kind, x: f32, z: f32, base: f32, floors: f32, dome: bool) void {
    const h = cell * 0.5;
    const top = base + floors * tier;
    const cave = kind == of(.cave1) or kind == of(.cave1);
    const yaw: f32 = if (dome or kind == of(.cube1p) or kind == of(.cube3)) 0 else quarter(b);

    b.putAt(kind, vec(x, base, z), yaw, 1);
    box(b, x - h, base - 0.5, z - h, x + h, if (cave) base + 2.6 else top, z + h);

    if (cave) vaultRoof(b, x, z, base, yaw);

    if (!cave) wallDetail(b, kind, x, z, base, floors, yaw, z < cellZ(3) + 0.1);

    if (dome) {
        box(b, x - 1.35, top, z - 1.35, x + 1.35, top + 2.0, z + 1.35);

        return;
    }

    if (cave) return;

    if (kind == of(.cube1p)) {
        for ([_][2]f32{ .{ -1.9, -1.9 }, .{ 1.9, -1.9 }, .{ -1.9, 0.2 }, .{ 1.9, 0.2 } }) |p| {
            const q = wd.rotPoint(x, z, yaw, p[0], -p[1]);

            box(b, q[0] - 0.1, top, q[1] - 0.1, q[0] + 0.1, top + 2.3, q[1] + 0.1);
        }

        return;
    }

    const right = kind == of(.cube1b) or kind == of(.cube2b) or kind == of(.cube3);
    const lx: f32 = if (right) 1.3 else -1.3;
    const ch = wd.rotPoint(x, z, yaw, lx, -1.5);

    last_chimney = ch;

    box(b, ch[0] - 0.4, top, ch[1] - 0.4, ch[0] + 0.4, top + 1.4, ch[1] + 0.4);

    if (floors > 1.5 and rnd(b) < 0.55) {
        b.putAt(of(.solar), vec(x + 0.6, top, z - 0.4), quarter(b), 1);
    } else if (floors > 1.5 and hrand(x, z, 41) < 0.7) {
        roofTank(b, x, top, z, ch);
    }
}

fn roofTank(b: *Builder, x: f32, top: f32, z: f32, ch: [2]f32) void {
    const sx: f32 = if (ch[0] > x) -0.85 else 0.85;
    const sz: f32 = if (ch[1] > z) -0.95 else 0.95;

    b.putAt(of(.tank), vec(x + sx, top + 0.02, z + sz), if (sx > 0) std.math.pi else 0, 1);
}

fn villageStair(b: *Builder, x: f32, z_south: f32, base: f32) void {
    b.putAt(of(.stair), vec(x, base, z_south), 0, 1);
    b.solid(.{ .ramp = .{ .min = vec(x - 1.3, base, z_south), .max = vec(x + 1.3, base + tier, z_south + cell), .rise = .pos_z } });
    box(b, x - 2.2, base - 0.5, z_south, x - 1.3, base + tier + 1.0, z_south + cell);
    box(b, x + 1.3, base - 0.5, z_south, x + 2.2, base + tier + 1.0, z_south + cell);
}

fn parapetX(b: *Builder, x: f32, y: f32, z: f32) void {
    b.putAt(of(.parapet), vec(x, y, z), 0, 1);
    box(b, x - 2.2, y, z - 0.22, x + 2.2, y + 0.95, z + 0.22);
}

fn parapetZ(b: *Builder, x: f32, y: f32, z: f32) void {
    b.putAt(of(.parapet), vec(x, y, z), half_pi, 1);
    box(b, x - 0.22, y, z - 2.2, x + 0.22, y + 0.95, z + 2.2);
}

fn laneClutter(b: *Builder, x: f32, y: f32, z: f32, crowd: bool) void {
    const wall_z = z + cell * 0.5 - 0.45;
    const roll = rnd(b);
    const show = busy(x, z);
    const hug = !crowd;

    if (roll < 0.3) {
        place(b, show, of(.geranium), vec(x - 1.4, y, wall_z), 0, 1.1);
        place(b, hug, of(.pot), vec(x + 0.6, y, wall_z), spin(b), 1);
    } else if (roll < 0.5) {
        place(b, true, of(.bougain), vec(x, y, wall_z + 0.15), 0, 1);
    } else if (roll < 0.64) {
        place(b, show, of(.kafe), vec(x, y, z - 0.6), 0, 1);
        place(b, show, of(.chair), vec(x - 0.8, y, z - 0.6), half_pi, 1);
        place(b, show, of(.chair), vec(x + 0.9, y, z - 0.9), -2.2, 1);
    } else if (roll < 0.74) {
        place(b, hug, of(.jar), vec(x - 1.2, y, wall_z), spin(b), 1.15);
        place(b, hug, of(.jar), vec(x - 0.4, y, wall_z - 0.2), spin(b), 0.75);
    } else if (roll < 0.8) {
        place(b, hug, of(.pot), vec(x - 0.5, y, wall_z), spin(b), 1.25);
        place(b, true, of(.basil), vec(x + 0.6, y, wall_z - 0.1), spin(b), 0.9);
    } else if (roll < 0.86) {
        place(b, true, of(.sack), vec(x - 0.8, y, wall_z - 0.2), spin(b), 1.1);
        place(b, true, of(.sack), vec(x + 0.1, y, wall_z), spin(b), 0.85);
        _ = spin(b);
    } else if (roll < 0.93) {
        _ = spin(b);
        place(b, hug, of(.pot), vec(x + 1.4, y, wall_z), spin(b), 0.9);
    } else {
        place(b, hug, of(.barrel), vec(x + 1.2, y, wall_z - 0.1), spin(b), 1);
        place(b, true, of(.basil), vec(x + 0.4, y, wall_z), 0, 1);
    }
}

fn roofClutter(b: *Builder, x: f32, top: f32, z: f32) void {
    const roll = rnd(b);
    const show = true;
    const pots = busy(x + 37, z + 5);

    if (roll < 0.22) {
        place(b, show, of(.parasol), vec(x - 0.4, top, z - 0.2), 0, 0.9);
        place(b, show, of(.taverna), vec(x - 0.4, top, z - 0.2), half_pi, 1);
    } else if (roll < 0.4) {
        place(b, show, of(.chair), vec(x - 0.8, top, z - 0.8), spin(b), 1);
        place(b, show, of(.chair), vec(x + 0.6, top, z - 0.9), spin(b), 1);
        place(b, pots, of(.geranium), vec(x + 1.5, top + 0.02, z - 2.0), 0, 1);
    } else if (roll < 0.55) {
        place(b, show, of(.laundry), vec(x, top + 0.02, z + 0.6), 0, 1);
    } else if (roll < 0.68) {
        place(b, pots, of(.pot), vec(x - 1.4, top + 0.02, z - 1.8), spin(b), 1);
        place(b, pots, of(.basil), vec(x + 1.4, top + 0.02, z - 1.9), 0, 1);
    } else if (hrand(x, z, 53) < 0.8) {
        roofTank(b, x, top, z, last_chimney);
    }
}

fn medVillage(b: *Builder) void {
    var c: i32 = 0;

    for (&floors_at) |*row| row.* = @splat(0);

    while (c < cols) : (c += 1) {
        var r: i32 = 0;

        while (r < 3) : (r += 1) {
            const x = cellX(c);
            const z = cellZ(r);

            if (r == 0) {
                b.putAt(of(.quay), vec(x, y0, z), 0, 1);
                box(b, x - 2.2, y0 - 6, z - 2.2, x + 2.2, y0, z + 2.2);
            } else villageBlock(b, c, r, y0);
        }
    }

    harbourQuay(b);
    harbourCafes(b);
    harbourRow(b, 57.2, 1);
    harbourRow(b, -57.2, -1);

    var t: i32 = 1;

    while (t <= tiers) : (t += 1) {
        const hr = 3 + (t - 1) * 2;
        const lr = hr + 1;
        const base = y0 + @as(f32, @floatFromInt(t - 1)) * tier;
        const lane_y = base + tier;
        const s0: i32 = @intCast(@mod(t * 7 + 3, 6) + 4);
        const s1: i32 = @intCast(@mod(t * 5 + 1, 5) + 14);
        const edge: i32 = 2 + @divFloor(t, 2);
        const n0: i32 = @intCast(@mod((t + 1) * 7 + 3, 6) + 4);
        const n1: i32 = @intCast(@mod((t + 1) * 5 + 1, 5) + 14);
        var arch_col: i32 = 11 + @mod(t * 3, 5) - 2;

        while (arch_col == s0 or arch_col == s1 or arch_col == n0 or arch_col == n1) arch_col += 1;

        c = 0;

        while (c < cols) : (c += 1) {
            const x = cellX(c);
            const hz = cellZ(hr);
            const lz = cellZ(lr);
            const garden = c < edge or c >= cols - edge;

            villageBlock(b, c, hr, base);
            villageBlock(b, c, lr, lane_y);

            if (garden) {
                gardenCell(b, false, x, lane_y, lz);
                gardenCell(b, false, x, base, hz);

                if (c == 0 or c == cols - 1) parapetZ(b, if (c < 12) x - 2.0 else x + 2.0, lane_y, lz);

                continue;
            }

            if (c == s0 or c == s1) {
                villageStair(b, x, hz - cell * 0.5, base);

                if (c == s0) b.putAt(of(.geranium), vec(x - 1.6, lane_y, lz - 1.6), 0, 1);

                if (c == s1 or @mod(t, 2) == 1) b.putAt(of(.lamp), vec(x + 1.7, lane_y, lz + cell * 0.5 - 0.55), std.math.pi, 1);

                continue;
            }

            if (c == arch_col) {
                b.putAt(of(.arch), vec(x, lane_y, lz), half_pi, 1);
                box(b, x - 2.2, lane_y - 0.5, lz - 2.2, x + 2.2, lane_y + tier, lz - 1.6);
                box(b, x - 2.2, lane_y - 0.5, lz + 1.6, x + 2.2, lane_y + tier, lz + 2.2);
                box(b, x - 2.2, lane_y - 0.5, lz - 1.6, x + 2.2, lane_y + 0.035, lz + 1.6);
                box(b, x - 2.2, lane_y + 2.9, lz - 2.2, x + 2.2, lane_y + tier, lz + 2.2);
                loot(b, x, lane_y, lz);
            }

            if (rnd(b) < 0.08) {
                gardenCell(b, true, x, base, hz);
                b.putAt(of(.bougain), vec(x, base, hz + 1.9), std.math.pi, 1);
                parapetX(b, x, lane_y, hz + 2.0);
                laneClutter(b, x, lane_y, lz, @mod(c * 3 + t, 11) == 4);

                continue;
            }

            const hk = houseKind(b, c, t);

            villageHouse(b, hk.kind, x, hz, base, hk.floors, hk.dome);
            floors_at[@intCast(hr)][@intCast(c)] = @intFromFloat(hk.floors);

            if (hk.floors < 1.5 and !hk.dome) {
                if (rnd(b) < 0.55) parapetX(b, x, lane_y, hz - 2.0);

                if (hk.kind != of(.cube1p)) roofClutter(b, x, lane_y, hz);
            }

            if (c != arch_col and rnd(b) < 0.5) laneClutter(b, x, lane_y, lz, @mod(c * 3 + t, 11) == 4);

            if (t == 1 and rnd(b) < 0.5) place(b, !cafeCell(c), b.rng.pick(Kind, &.{ of(.geranium), of(.basil), of(.pot), of(.jar) }), vec(x + b.rng.range(-1.6, 1.6), base, hz - 2.6), spin(b), 1);

            if (@mod(c + t, 4) == 1) loot(b, x, lane_y, lz);

            if (@mod(c * 3 + t, 11) == 4) spawnAt(b, x, lane_y + 0.1, lz, std.math.pi);
        }
    }

    const top_y = y0 + @as(f32, @floatFromInt(tiers)) * tier;

    laneWires(b);
    flankTerraces(b);

    for ([_][3]f32{ .{ -33, 0.4, 1.15 }, .{ -31.2, 1.3, 0.75 }, .{ 23, 0.6, 0.95 }, .{ 38.5, 0.2, 1.1 }, .{ 40.4, 0.9, 0.85 }, .{ 39.2, 2.2, 0.65 } }) |p| {
        b.put(of(.cypress), p[0], p[1], p[2] * 5, p[2]);
    }

    spawnAt(b, -8, top_y, vz0 + cell * @as(f32, @floatFromInt(rows)) + 6, std.math.pi);
    anchor_list.append(b.gpa, vec(0, top_y + 18, vz0 + 32)) catch {};
    anchor_list.append(b.gpa, vec(-30, top_y + 14, vz0 + 16)) catch {};
    anchor_list.append(b.gpa, vec(30, top_y + 14, vz0 + 16)) catch {};
    claimRect(vx0 - 4, vz0 - 4, vx0 + cell * @as(f32, @floatFromInt(cols)) + 4, vz0 + cell * @as(f32, @floatFromInt(rows)) + 4);
}

fn gardenCell(b: *Builder, show: bool, x: f32, y: f32, z: f32) void {
    const roll = rnd(b);

    if (roll < 0.35) {
        place(b, show, of(.olive), vec(x + b.rng.range(-0.6, 0.6), y, z + b.rng.range(-0.6, 0.6)), spin(b), b.rng.range(0.7, 0.9));
    } else if (roll < 0.55) {
        place(b, show, of(.lemon), vec(x, y, z), spin(b), 0.85);
    } else if (roll < 0.75) {
        place(b, show, of(.rbush), vec(x - 0.8, y, z), spin(b), 1);
        _ = spin(b);
    } else {
        place(b, show, of(.cypress), vec(x, y, z), 0, b.rng.range(0.7, 0.9));
        place(b, show, of(.bush), vec(x + 1.2, y, z - 1.0), spin(b), 0.8);
    }
}

const Garden = enum { orchard, elder, kitchen, pair, spires };

fn flankTerraces(b: *Builder) void {
    const west = [_]Garden{ .orchard, .elder, .kitchen, .pair, .spires };
    const east = [_]Garden{ .pair, .kitchen, .spires, .orchard, .elder };

    for ([_][5]Garden{ west, east }, 0..) |plan, side| {
        const inward: f32 = if (side == 0) 1 else -1;
        const outer = if (side == 0) cellX(0) else cellX(cols - 1);

        for (plan, 0..) |garden, i| {
            const t: i32 = @intCast(i + 1);
            const back = y0 + @as(f32, @floatFromInt(t - 1)) * tier;
            const front = back + tier;
            const bz = cellZ(1 + t * 2);
            const fz = cellZ(2 + t * 2);
            const span = @as(f32, @floatFromInt(1 + @divFloor(t, 2))) * cell;

            switch (garden) {
                .orchard => {
                    b.putAt(of(.lemon), vec(outer + inward * span * 0.15, front, fz + 0.3), spin(b), 1.0);
                    b.putAt(of(.lemon), vec(outer + inward * span * 0.7, back, bz - 0.4), spin(b), 0.75);
                    b.putAt(of(.rbush), vec(outer + inward * span * 0.95, back, bz + 0.9), spin(b), 0.7);
                },
                .elder => {
                    b.putAt(of(.olive), vec(outer + inward * span * 0.45, front, fz), 0.35, 1.1);
                    b.putAt(of(.jar), vec(outer + inward * span * 0.45 + 2.2, front, fz + 1.3), spin(b), 1.1);
                    b.putAt(of(.rbush), vec(outer + inward * span * 0.85, back, bz - 0.7), spin(b), 0.85);
                },
                .kitchen => {
                    const kx = outer + inward * span * 0.75;

                    b.putAt(of(.pot), vec(kx - 1.0, back, bz + 1.4), spin(b), 1.2);
                    b.putAt(of(.basil), vec(kx, back, bz + 1.6), spin(b), 1.0);
                    b.putAt(of(.geranium), vec(kx + 0.9, back, bz + 1.5), spin(b), 0.9);
                    b.putAt(of(.bush), vec(outer + inward * 0.3, front, fz + 0.8), spin(b), 1.1);
                    b.putAt(of(.lemon), vec(outer + inward * span * 0.2, back, bz - 0.5), spin(b), 0.65);
                },
                .pair => {
                    b.putAt(of(.olive), vec(outer + inward * span * 0.2, back, bz), spin(b), 0.85);
                    b.putAt(of(.olive), vec(outer + inward * span * 0.8, front, fz - 0.5), spin(b), 0.6);
                },
                .spires => {
                    const sx = outer + inward * span * 0.3;

                    b.putAt(of(.cypress), vec(sx, back, bz + 0.6), 0.4, 0.95);
                    b.putAt(of(.cypress), vec(sx + 1.5, back, bz - 0.2), 2.1, 0.65);
                    b.putAt(of(.cypress), vec(sx + 0.5, back, bz - 1.3), 4.0, 0.5);
                    b.putAt(of(.bush), vec(outer + inward * span * 0.85, front, fz), spin(b), 0.9);
                },
            }
        }
    }
}

fn harbourRow(b: *Builder, x0: f32, dir: f32) void {
    const kinds = [_]Kind{ of(.cube2), of(.cube1p), of(.cube2c), of(.dome1), of(.cube1b) };
    const floors = [_]f32{ 2, 1, 2, 1, 1 };

    for (kinds, floors, 0..) |kind, fl, i| {
        const x = x0 + dir * @as(f32, @floatFromInt(i)) * cell;
        const z = vz0 + cell * 2.5;

        if (@abs(x) > 60 or coastDistance(x + dir * 2.2, z) < 3) continue;

        b.putAt(of(.block), vec(x, y0, z), 0, 1);
        villageHouse(b, kind, x, z, y0, fl, kind == of(.dome1));
        b.putAt(of(.block), vec(x, y0, z - cell), 0, 1);
        box(b, x - 2.2, y0 - 6, z - cell - 2.2, x + 2.2, y0, z - 2.2);

        if (i == 2) {
            b.putAt(of(.taverna), vec(x, y0, z - 3.6), half_pi, 1);
            b.putAt(of(.parasol), vec(x, y0, z - 3.6), 0, 0.9);
        } else if (i % 2 == 1) {
            b.putAt(of(.bougain), vec(x + 0.6, y0, z - 2.35), 0, 1);
        }
    }

    claimRect(@min(x0, x0 + dir * 13) - 3, vz0 - 2, @max(x0, x0 + dir * 13) + 3, vz0 + cell * 3 + 3);
}

fn harbourQuay(b: *Builder) void {
    const qz = vz0 + cell * 0.5;
    const front = vz0 - 0.2;

    var x: f32 = vx0 - 2.2;

    while (x - 2.2 > -quay_end and coastDistance(x - 2.2, qz + cell) > 1) : (x -= cell) {
        b.putAt(of(.quay), vec(x, y0, qz), 0, 1);
        box(b, x - 2.2, y0 - 6, qz - 2.2, x + 2.2, y0, qz + 2.2);
    }

    const west = x + 2.2;

    x = vx0 + cell * @as(f32, @floatFromInt(cols)) + 2.2;

    while (x + 2.2 < quay_end and coastDistance(x + 2.2, qz + cell) > 1) : (x += cell) {
        b.putAt(of(.quay), vec(x, y0, qz), 0, 1);
        box(b, x - 2.2, y0 - 6, qz - 2.2, x + 2.2, y0, qz + 2.2);
    }

    const east = x - 2.2;
    const pier_end = -(api.arena_half - 2);
    var z: f32 = qz - cell;

    while (z > pier_end + cell) : (z -= cell) {
        b.putAt(of(.quay), vec(pier_x, y0, z), 0, 1);
        box(b, pier_x - 2.2, y0 - 6, z - 2.2, pier_x + 2.2, y0, z + 2.2);

        if (@mod(@as(i32, @intFromFloat(@abs(z))), 3) == 0) b.putAt(of(.bollard), vec(pier_x - 1.8, y0, z), half_pi, 1);
    }

    b.putAt(of(.quay), vec(pier_x, y0, z), 0, 1);
    box(b, pier_x - 2.2, y0 - 6, z - 2.2, pier_x + 2.2, y0, z + 2.2);
    b.putAt(of(.light), vec(pier_x, y0, z), 0, 0.9);
    b.putAt(of(.bollard), vec(pier_x - 1.6, y0, z - 1.6), 0, 1);
    b.putAt(of(.bollard), vec(pier_x + 1.6, y0, z - 1.6), 0, 1);
    anchor_list.append(b.gpa, vec(pier_x, 22, z + 8)) catch {};

    for ([_]f32{ west, east }) |ex| {
        const in: f32 = if (ex < 0) 1 else -1;

        b.putAt(of(.lamp), vec(ex + in * 1.2, y0, qz + 1.4), 0, 1);
        b.putAt(of(.bollard), vec(ex + in * 0.5, y0, qz - 1.4), half_pi, 1);
        b.putAt(of(.bollard), vec(ex + in * 0.5, y0, qz + 0.4), half_pi, 1);
    }

    var i: i32 = 0;

    while (i < 34) : (i += 1) {
        const px = west + 1 + @as(f32, @floatFromInt(i)) * 4.3;

        if (px + 2.5 > east) continue;

        if (@mod(i, 3) == 0 and (i < 8 or i > 24)) b.putAt(of(.bollard), vec(px, y0, front + 0.9), 0, 1);

        const roll = rnd(b);
        const fishing = px < -30;
        const cargo = px > 24 and px < 44;

        if (roll < 0.18) {
            place(b, fishing, of(.nets), vec(px + 1.5, y0, front + 2.6), spin(b), 1);
        } else if (roll < 0.3) {
            place(b, fishing, of(.nets), vec(px + 1.2, y0, front + 2.2), quarter(b), 1);
            place(b, fishing, of(.nets), vec(px + 2.0, y0, front + 2.4), quarter(b), 0.75);
            place(b, fishing, of(.rope), vec(px + 0.4, y0, front + 1.8), spin(b), 1);
        } else if (roll < 0.4) {
            place(b, cargo, of(.barrel), vec(px + 1.5, y0, front + 2.2), spin(b), 1);
            place(b, cargo, of(.barrel), vec(px + 2.3, y0, front + 2.5), spin(b), 1);
        } else if (roll < 0.48) {
            place(b, fishing or cargo, of(.rope), vec(px + 1.2, y0, front + 1.6), spin(b), 1);
        }

        const filled = (roll < 0.4 and (fishing or cargo)) or (roll >= 0.4 and roll < 0.48 and (fishing or cargo));

        if (@mod(i, 3) != 0 and i >= 8 and i <= 24 and @abs(px - pier_x) > 4) b.putAt(of(.bollard), vec(px, y0, front + 0.9), 0, 1);

        if (!filled and @mod(i, 2) == 1) quayGear(b, px + 1.6, front + 2.5);
    }

    const plaza_z = cellZ(2);

    for ([_]f32{ -37, 17 }) |px| {
        b.putAt(of(.parasol), vec(px, y0, plaza_z), 0, 1);
        b.putAt(of(.taverna), vec(px - 0.2, y0, plaza_z), half_pi, 1);
        b.putAt(of(.chair), vec(px + 1.3, y0, plaza_z - 1.4), 2.6, 1);
    }

    b.putAt(of(.taverna), vec(-33.6, y0, plaza_z + 0.7), 0.35, 1);
    b.putAt(of(.lamp), vec(-6, y0, plaza_z - 2), 0, 1);
    b.putAt(of(.kafe), vec(-4.4, y0, plaza_z + 0.4), 0, 1);
    b.putAt(of(.chair), vec(-3.6, y0, plaza_z + 0.4), -half_pi, 1);
    b.putAt(of(.chair), vec(-5.2, y0, plaza_z + 0.1), 1.2, 1);
    b.putAt(of(.lamp), vec(34, y0, plaza_z - 2), 0, 1);
    b.putAt(of(.pot), vec(32.4, y0, plaza_z + 1.4), 0, 1.2);

    b.putAt(of(.nets), vec(-31, y0, cellZ(1)), half_pi, 1);
    b.putAt(of(.barrel), vec(20, y0, cellZ(1) + 0.4), 0, 1);
    b.putAt(of(.barrel), vec(20.8, y0, cellZ(1) + 0.8), 0.6, 1);
    b.putAt(of(.jar), vec(-2, y0, cellZ(1)), 0.4, 1.2);
    b.putAt(of(.pot), vec(-0.8, y0, cellZ(1) + 0.3), 0.5, 1.2);
    b.putAt(of(.hay), vec(36, y0, cellZ(1)), 1.2, 1);
    park_list.append(b.gpa, .{ .pos = vec(30, y0, cellZ(1)), .yaw = half_pi }) catch {};
    park_list.append(b.gpa, .{ .pos = vec(-16, y0, cellZ(1)), .yaw = half_pi }) catch {};

    for ([_]f32{ -64, 64 }) |px| b.putAt(of(.lamp), vec(px, y0, qz + 1.4), 0, 1);

    b.putAt(of(.boathouse), vec(-62.4, tr.height(-62.4, vz0 + 14) + 0.1, vz0 + 14), 0, 1);
    b.putAt(of(.nets), vec(-58, y0, vz0 + 8), 0.4, 1);
    b.putAt(of(.pine), vec(60, y0, vz0 + 16), spin(b), 0.9);
    b.putAt(of(.hay), vec(62, y0, vz0 + 10), 0.3, 1);
    b.put(of(.jar), 60.2, vz0 + 12.6, 0, 1);

    spawnAt(b, -56, y0, vz0 + 6, 0);
    spawnAt(b, 57.2, y0, vz0 + 7, 0);
    spawnAt(b, pier_x, y0, vz0 - 3, 0);
    loot(b, pier_x, y0, z + 2);
    loot(b, -58, y0, vz0 + 4);
    loot(b, 0, y0, cellZ(1));
    loot(b, 40, y0, cellZ(1));
}

fn quayGear(b: *Builder, x: f32, z: f32) void {
    if (@abs(x - pier_x) < 5 or @abs(x + 58) < 3.5 or @abs(x + 41) < 3 or @abs(x + 56) < 3 or @abs(x - 60) < 3) return;

    const r = hrand(x, z, 71);
    const turn = (hrand(x, z, 73) - 0.5) * 0.5;

    if (r < 0.3) {
        b.putAt(of(.crates), vec(x, y0, z), turn, 1);
        b.putAt(of(.rope), vec(x + 2.0, y0, z - 0.6), r * 9, 0.9);
    } else if (r < 0.55) {
        b.putAt(of(.nets), vec(x - 0.4, y0, z), turn + 0.3, 1);
        b.putAt(of(.barrel), vec(x + 1.1, y0, z + 0.3), r * 7, 1);
        b.putAt(of(.rope), vec(x + 0.5, y0, z - 0.9), r * 11, 0.8);
    } else if (r < 0.78) {
        b.putAt(of(.barrel), vec(x - 0.6, y0, z), r * 5, 1);
        b.putAt(of(.barrel), vec(x + 0.2, y0, z + 0.25), r * 13, 1);
        b.putAt(of(.sack), vec(x + 0.95, y0, z - 0.2), r * 3, 1);
        b.putAt(of(.sack), vec(x + 0.7, y0, z + 0.55), r * 17, 0.85);
    } else {
        b.putAt(of(.crates), vec(x, y0, z), std.math.pi + turn, 0.9);
        b.putAt(of(.jar), vec(x - 1.8, y0, z + 0.1), r * 9, 1.1);
        b.putAt(of(.jar), vec(x - 2.4, y0, z - 0.3), r * 5, 0.8);
    }
}

fn cafeCell(c: i32) bool {
    return c == 2 or c == 7 or c == 13 or c == 18 or c == 4 or c == 10 or c == 16 or c == 21;
}

fn harbourCafes(b: *Builder) void {
    var c: i32 = 0;

    while (c < cols) : (c += 1) {
        if (!cafeCell(c)) continue;

        const x = cellX(c);
        const z = cellZ(2) + 0.2;
        const turn = hrand(x, z, 79) * 0.6;

        if (c == 4 or c == 10 or c == 16 or c == 21) {
            const wz = cellZ(2) + 1.5;
            const r = hrand(x, wz, 83);

            if (r < 0.5) {
                b.putAt(of(.crates), vec(x - 0.6, y0, wz), std.math.pi, 1);
                b.putAt(of(.sack), vec(x + 1.4, y0, wz + 0.2), r * 9, 1);
                b.putAt(of(.basil), vec(x + 2.0, y0, wz + 0.5), 0, 1);
            } else {
                b.putAt(of(.barrel), vec(x - 1.2, y0, wz + 0.2), r * 5, 1);
                b.putAt(of(.barrel), vec(x - 0.4, y0, wz + 0.4), r * 11, 1);
                b.putAt(of(.jar), vec(x + 0.5, y0, wz + 0.3), r * 3, 1.2);
                b.putAt(of(.geranium), vec(x + 1.3, y0, wz + 0.5), 0, 1);
            }

            continue;
        }

        b.putAt(of(.parasol), vec(x, y0, z), turn, 1);
        b.putAt(of(.kafe), vec(x, y0, z), turn, 1);
        b.putAt(of(.chair), vec(x - 0.85, y0, z + 0.1), half_pi + turn, 1);
        b.putAt(of(.chair), vec(x + 0.85, y0, z - 0.15), -half_pi + turn, 1);
        b.putAt(of(.pot), vec(x - 1.9, y0, z + 1.4), turn, 1.1);
        b.putAt(of(.lamp), vec(x + 2.2, y0, cellZ(2) - 1.9), 0, 1);
    }
}

fn laneWires(b: *Builder) void {
    var t: i32 = 1;

    while (t < tiers) : (t += 1) {
        const hr: usize = @intCast(3 + (t - 1) * 2);
        const lz = cellZ(@intCast(hr + 1));
        const lane_y = y0 + @as(f32, @floatFromInt(t)) * tier;
        var c: usize = 0;

        while (c < cols) : (c += 1) {
            if (floors_at[hr][c] < 2 or floors_at[hr + 2][c] < 1) continue;

            const x = cellX(@intCast(c));

            if (hrand(x, lz, 61) > 0.65) continue;

            b.putAt(of(.wire), vec(x + (hrand(x, lz, 67) - 0.5) * 1.8, lane_y, lz), half_pi, 1.035);
        }
    }
}

var floors_at: [rows][cols]u8 = undefined;

fn buildable(x: f32, z: f32, margin: f32) bool {
    return coastDistance(x, z) > margin and villageOut(x, z) > 2 and pathDistance(x, z) > 3 and !taken(x, z, 1);
}

fn wallPiece(b: *Builder, kind: Kind, x: f32, y: f32, z: f32, yaw: f32) void {
    const info = api.props.info(kind);
    const top = y + info.max[1];
    const half_t = (info.max[2] - info.min[2]) * 0.5;
    var i: f32 = -1.5;

    b.putAt(kind, vec(x, y, z), yaw, 1);

    while (i <= 1.5) : (i += 1) {
        const p = wd.rotPoint(x, z, yaw, i, 0);
        const r = @max(half_t, 0.3);

        box(b, p[0] - r, y - 0.5, p[1] - r, p[0] + r, top, p[1] + r);
    }
}

fn terraceWall(b: *Builder, x0: f32, z0: f32, pieces: u32) void {
    const level = tr.height(x0, z0);
    var x = x0;
    var z = z0;
    var heading: ?f32 = null;
    var i: u32 = 0;

    while (i < pieces) : (i += 1) {
        const gx = tr.height(x + 1.5, z) - tr.height(x - 1.5, z);
        const gz = tr.height(x, z + 1.5) - tr.height(x, z - 1.5);
        var want = std.math.atan2(gx, -gz);

        if (heading) |h| {
            const turn = std.math.atan2(@sin(want - h), @cos(want - h));

            want = h + std.math.clamp(turn, -0.24, 0.24);
        }

        heading = want;

        const tx = @cos(want);
        const tz = @sin(want);
        const px = x + tx * 2.1;
        const pz = z + tz * 2.1;

        if (buildable(px, pz, 4) and buildable(px + tx * 1.8, pz + tz * 1.8, 4) and buildable(px - tx * 1.8, pz - tz * 1.8, 4)) {
            const low = @min(tr.height(px + tx * 1.6, pz + tz * 1.6), tr.height(px - tx * 1.6, pz - tz * 1.6));

            wallPiece(b, of(.swall), px, @min(low, tr.height(px, pz)) - 0.12, pz, -want);
        }

        x += tx * 4.2;
        z += tz * 4.2;

        const sx = tr.height(x + 1.5, z) - tr.height(x - 1.5, z);
        const sz = tr.height(x, z + 1.5) - tr.height(x, z - 1.5);
        const steep = (sx * sx + sz * sz) / 9;

        if (steep > 0.004) {
            const off = std.math.clamp((level - tr.height(x, z)) / steep / 3, -0.5, 0.5);

            x += sx * off;
            z += sz * off;
        }
    }
}

fn crag(b: *Builder, x: f32, z: f32, yaw: f32, scale: f32) void {
    const y = wd.lowest(x, z, 1.4 * scale) - 0.1;
    const parts = [_][4]f32{ .{ 0, -0.15, 1.0, 3.0 }, .{ -1.05, 0.3, 0.7, 1.6 }, .{ 1.05, -0.25, 0.72, 1.35 }, .{ 0.45, 1.05, 0.6, 1.0 }, .{ -0.55, -1.05, 0.62, 1.15 } };

    b.putAt(of(.outcrop), vec(x, y, z), yaw, scale);

    for (parts) |p| {
        const q = wd.rotPoint(x, z, yaw, p[0] * scale, p[1] * scale);

        b.solid(.{ .cylinder = .{ .base = vec(q[0], y - 0.5, q[1]), .radius = p[2] * scale, .height = p[3] * scale + 0.5 } });
    }
}

fn windmills(b: *Builder) void {
    for (mills, 0..) |m, n| {
        const y = wd.lowest(m[0], m[1], 2.8) + 0.4;

        b.putAt(of(.windmill), vec(m[0], y, m[1]), m[2], 1);
        b.solid(.{ .cylinder = .{ .base = vec(m[0], y - 0.5, m[1]), .radius = 2.7, .height = 9 } });

        for ([_][2]f32{ .{ -2.2, -2.2 }, .{ 2.2, -2.2 }, .{ -2.2, 2.2 }, .{ 2.2, 2.2 } }) |corner| {
            const q = wd.rotPoint(m[0], m[1], m[2], corner[0], corner[1]);

            b.solid(.{ .cylinder = .{ .base = vec(q[0], y - 0.5, q[1]), .radius = 0.6, .height = 0.7 } });
        }

        claim(m[0], m[1], 6);

        const s = @sin(m[2]);
        const c_ = @cos(m[2]);

        b.put(of(.jar), m[0] + 3.6 * c_, m[1] - 3.6 * s, 0, 1);
        b.put(of(.sack), m[0] + 4.2 * c_ + 0.6, m[1] - 4.2 * s, 0.3, 1);
        _ = spin(b);

        if (n == 0) b.put(of(.rbush), m[0] - 3 * c_ + 2, m[1] + 3 * s - 3, spin(b), 1);

        loot(b, m[0] + 4, tr.height(m[0] + 4, m[1] + 4), m[1] + 4);
        claim(m[0] + 4, m[1] + 4, 2);

        if (n == 1) {
            spawnAt(b, m[0] + 6, tr.height(m[0] + 6, m[1] - 6), m[1] - 6, std.math.pi);
            claim(m[0] + 6, m[1] - 6, 3);
            anchor_list.append(b.gpa, vec(m[0], y + 24, m[1])) catch {};
        }
    }
}

const open_spawns = [_][2]f32{ .{ -58, 22 }, .{ 56, 32 }, .{ -8, 58 }, .{ 40, 46 }, .{ -44, 46 }, .{ 30, 4 } };

fn landmarks(b: *Builder) void {
    for ([_]f32{ 0.5, 1.2, 3.55, 4.25, 4.95 }) |a| {
        const px = olives[0][0] + @cos(a) * 8.2;
        const pz = olives[0][1] + @sin(a) * 8.2;

        if (!buildable(px, pz, 4)) continue;

        wallPiece(b, of(.swall), px, wd.lowest(px, pz, 1.6) - 0.15, pz, half_pi - a);
    }

    b.put(of(.jar), olives[0][0] + 2.0, olives[0][1] - 1.4, 0.3, 1.3);
    b.put(of(.sack), olives[0][0] + 2.7, olives[0][1] - 0.6, 1.1, 1.1);
    b.put(of(.olive), olives[0][0], olives[0][1], -0.98, olives[0][2]);
    claim(olives[0][0], olives[0][1], 9);

    crag(b, 47, 14, 0.4, 2.0);
    crag(b, 51.5, 9.5, 2.7, 1.15);
    boulder(b, 42.2, 17.2, 0, 1.5);
    boulder(b, 44.5, 8.6, half_pi, 0.8);
    b.put(of(.bush), 41.0, 13.4, 1.7, 1.2);
    b.put(of(.rbush), 53.0, 15.5, 0.6, 0.9);
    claim(47, 13, 8);

    b.put(of(.pine), 17.5, 53.5, 0.4, 1.55);
    b.put(of(.pine), 22.8, 58.0, 2.3, 1.15);
    b.put(of(.pine), 13.0, 59.5, 4.4, 0.85);
    boulder(b, 20.4, 50.0, 0, 1.2);
    b.put(of(.rbush), 15.0, 56.0, 2.0, 1.0);
    claim(18, 56, 7);

    b.put(of(.haystack), 34.0, 36.0, 0.3, 1.35);
    b.put(of(.haystack), 37.2, 38.6, 2.0, 0.95);
    b.put(of(.haystack), 31.8, 39.2, 4.1, 0.7);
    b.put(of(.hay), 36.8, 33.8, 0.7, 1);
    b.put(of(.hay), 37.9, 34.6, 2.0, 0.9);
    claim(35, 37, 6);

    for ([_][3]f32{ .{ -66.0, 41.0, 1.0 }, .{ -62.0, -33.0, 0.7 }, .{ 65.5, 22.0, 0.8 } }) |p| {
        if (coastDistance(p[0], p[1]) < 2) continue;

        b.put(of(.pine), p[0], p[1], p[2] * 4, p[2]);
        claim(p[0], p[1], 4);
    }

    for (olives[1..]) |o| {
        if (coastDistance(o[0], o[1]) < 4 or pathDistance(o[0], o[1]) < 3) continue;

        b.put(of(.olive), o[0], o[1], spin(b), o[2]);
        claim(o[0], o[1], 2);
    }

    for ([_][3]f32{ .{ -49.0, 11.0, 0.8 }, .{ -56.0, 37.0, 0.6 }, .{ -25.0, 51.0, 0.7 }, .{ 49.0, 41.5, 0.75 } }) |p| {
        if (buildable(p[0], p[1], 3)) b.put(of(.rbush), p[0], p[1], spin(b), p[2]);
    }
}

const Cover = enum { rocks, wall, spires, scrub };

fn routeCover(b: *Builder) void {
    const spots_ = [_]struct { x: f32, z: f32, yaw: f32, kind: Cover }{
        .{ .x = -21.5, .z = 1.0, .yaw = 0.3, .kind = .rocks },
        .{ .x = -12.5, .z = 11.5, .yaw = 0.75, .kind = .wall },
        .{ .x = -20.5, .z = 26.5, .yaw = 0, .kind = .spires },
        .{ .x = 8.5, .z = 31.5, .yaw = 1.9, .kind = .rocks },
        .{ .x = 8.0, .z = 9.0, .yaw = 1.25, .kind = .rocks },
        .{ .x = 21.5, .z = 5.0, .yaw = 4.0, .kind = .scrub },
        .{ .x = -35.5, .z = 20.0, .yaw = 0.25, .kind = .wall },
        .{ .x = -10.5, .z = 5.5, .yaw = 0.7, .kind = .spires },
        .{ .x = 15.5, .z = 1.0, .yaw = 0.5, .kind = .scrub },
        .{ .x = -64.0, .z = 1.0, .yaw = 1.4, .kind = .rocks },
        .{ .x = 61.5, .z = 20.0, .yaw = 1.9, .kind = .scrub },
        .{ .x = 64.0, .z = -11.0, .yaw = 2.5, .kind = .rocks },
        .{ .x = 64.5, .z = -33.0, .yaw = 0.3, .kind = .spires },
        .{ .x = -54.0, .z = 13.0, .yaw = 5.1, .kind = .rocks },
        .{ .x = -63.5, .z = -9.0, .yaw = 2.2, .kind = .scrub },
        .{ .x = -64.5, .z = -27.0, .yaw = 0, .kind = .spires },
        .{ .x = 34.0, .z = 29.5, .yaw = -0.25, .kind = .wall },
        .{ .x = 46.0, .z = 32.5, .yaw = 1.0, .kind = .spires },
        .{ .x = 63.5, .z = 3.0, .yaw = 0.9, .kind = .rocks },
        .{ .x = 63.0, .z = -23.0, .yaw = 3.3, .kind = .scrub },
        .{ .x = -13.5, .z = 43.0, .yaw = 2.6, .kind = .rocks },
        .{ .x = -2.0, .z = 52.0, .yaw = 1.35, .kind = .wall },
    };

    for (spots_) |s| {
        if (coastDistance(s.x, s.z) < 3 or villageOut(s.x, s.z) < 2.5 or taken(s.x, s.z, 1)) continue;

        const c = @cos(s.yaw);
        const sn = @sin(s.yaw);

        switch (s.kind) {
            .rocks => {
                boulder(b, s.x, s.z, s.yaw, 1.45);
                boulder(b, s.x + c * 2.3, s.z + sn * 2.3, s.yaw + 2.1, 0.8);
                b.put(of(.bush), s.x - c * 1.7 - sn * 0.8, s.z - sn * 1.7 + c * 0.8, s.yaw + 1, 0.9);
            },
            .wall => wallPiece(b, of(.swall), s.x, wd.lowest(s.x, s.z, 1.6) - 0.15, s.z, -s.yaw),
            .spires => {
                b.put(of(.cypress), s.x, s.z, 0.7, 1.15);
                b.put(of(.cypress), s.x + 1.4, s.z + 0.8, 2.9, 0.8);
                boulder(b, s.x - 1.6, s.z + 0.6, 0, 0.7);
            },
            .scrub => {
                b.put(of(.bush), s.x, s.z, s.yaw, 1.5);
                b.put(of(.rbush), s.x + c * 1.8, s.z + sn * 1.8, s.yaw + 2, 0.9);
                boulder(b, s.x - c * 1.6, s.z - sn * 1.6, s.yaw, 0.75);
            },
        }

        claim(s.x, s.z, 3);
    }

    for ([_][3]f32{ .{ -64.0, 19.0, 3 }, .{ -28.0, 29.0, 3 }, .{ -46.0, 54.0, 3 }, .{ 14.0, 44.0, 2 }, .{ 56.0, 54.0, 3 }, .{ 44.0, 4.0, 2 }, .{ 2.0, 4.0, 2 } }) |w| terraceWall(b, w[0], w[1], @intFromFloat(w[2]));
}

fn sprig(b: *Builder, kind: Kind, x: f32, z: f32, scale: f32) void {
    const yaw = spin(b);

    if (coastDistance(x, z) < 1.5 or villageOut(x, z) < 2.5 or pathDistance(x, z) < 2.6 or taken(x, z, 0.5)) return;

    if (z < vz0 + 20 and @abs(x) < quay_end + 2) return;

    if (kind == of(.rock)) boulder(b, x, z, yaw, scale) else b.putAt(kind, vec(x, tr.height(x, z) - 0.05, z), yaw, scale);
}

fn boulder(b: *Builder, x: f32, z: f32, yaw: f32, scale: f32) void {
    b.putAt(of(.rock), vec(x, tr.height(x, z) - 0.34 * scale, z), yaw, scale);
}

fn wildClumps(b: *Builder) void {
    const lim: f32 = api.arena_half;
    var centres: [46][2]f32 = undefined;
    var n: usize = 0;
    var tries: u32 = 0;

    while (n < centres.len and tries < 2400) : (tries += 1) {
        const x = b.rng.range(-lim, lim);
        const z = b.rng.range(-lim, lim);
        const cd = coastDistance(x, z);

        if (cd < 2.5 or villageOut(x, z) < 4 or pathDistance(x, z) < 4 or taken(x, z, 3)) continue;

        if (z < vz0 + 22 and @abs(x) < quay_end + 2) continue;

        const gap = b.rng.range(8.5, 14);
        var crowded = false;

        for (centres[0..n]) |c| {
            if (dist(x, z, c) < gap) crowded = true;
        }

        if (crowded) continue;

        centres[n] = .{ x, z };
        n += 1;

        const turn = spin(b);
        const roll = rnd(b);
        const shore = cd < 9 and tr.height(x, z) < sea_y + 1.8;
        const steep = tr.normal(x, z).y < 0.8;
        const grove = groveMask(x, z) > 0.4;
        const members: u32 = @intFromFloat(b.rng.range(1.6, 5.4));
        var lead: Kind = of(.bush);

        if (steep and roll < 0.4) {
            if (pathDistance(x, z) > 6) crag(b, x, z, turn, b.rng.range(0.65, 1.05));
        } else if (shore or roll > 0.68) {
            sprig(b, of(.rock), x, z, b.rng.range(0.85, 1.4));
            lead = of(.rock);
        } else if (!grove) {
            sprig(b, of(.bush), x, z, b.rng.range(1.25, 1.75));
        }

        var i: u32 = 0;

        while (i < members) : (i += 1) {
            const a = turn + @as(f32, @floatFromInt(i)) * 1.9 + b.rng.range(-0.4, 0.4);
            const r = b.rng.range(1.5, 3.3);
            const kind = if (lead == of(.rock) and i == 0) of(.rock) else if (rnd(b) < 0.3) of(.rbush) else of(.bush);

            sprig(b, kind, x + @cos(a) * r, z + @sin(a) * r, b.rng.range(0.5, 1.05));
        }

        claim(x, z, 2);
    }
}

const Move = struct { kind: K, from: [2]f32, to: [2]f32, scale: f32 = 0, yaw: f32 = 0, y: f32 = 0 };

const moves = [_]Move{
    .{ .kind = .olive, .from = .{ 30.5, 17.5 }, .to = .{ 20.6, 13.6 }, .scale = 1.05 },
    .{ .kind = .olive, .from = .{ 33.0, 12.5 }, .to = .{ 22.9, 9.4 }, .scale = 0.95 },
    .{ .kind = .pine, .from = .{ 17.5, 53.5 }, .to = .{ 9.8, 51.6 }, .scale = 1.15 },
    .{ .kind = .pine, .from = .{ 22.8, 58.0 }, .to = .{ 3.4, 54.4 }, .scale = 1.0 },
    .{ .kind = .rock, .from = .{ 20.4, 50.0 }, .to = .{ 19.4, 32.4 }, .scale = 1.05 },
    .{ .kind = .rock, .from = .{ 14.02, 43.3 }, .to = .{ 17.4, 34.9 }, .scale = 0.62 },
    .{ .kind = .rock, .from = .{ 16.57, 45.3 }, .to = .{ 11.4, 42.4 }, .scale = 0.85 },
    .{ .kind = .bush, .from = .{ 15.46, 35.19 }, .to = .{ 12.6, 38.6 }, .scale = 1.0 },
    .{ .kind = .bush, .from = .{ 13.85, 35.5 }, .to = .{ 30.5, 17.5 }, .scale = 0.5 },
    .{ .kind = .bougain, .from = .{ 30.8, -25.1 }, .to = .{ 28.1, -38.06 }, .scale = 1.15, .yaw = std.math.pi, .y = 4.6 },
    .{ .kind = .bougain, .from = .{ 39.6, -20.7 }, .to = .{ 35.2, -20.7 }, .scale = 1.0, .y = 11.2 },
    .{ .kind = .bougain, .from = .{ -39.6, -20.7 }, .to = .{ -34.6, -20.7 }, .scale = 1.0, .y = 11.2 },
    .{ .kind = .bougain, .from = .{ -13.2, -20.7 }, .to = .{ -8.8, -20.7 }, .scale = 1.0, .y = 11.2 },
};

const bare_vine = [2]f32{ -4.4, -3.1 };

fn rearrange(b: *Builder) void {
    for (b.placed.items, 0..) |p, i| {
        if (p.kind != of(.bougain) or dist(p.pos.x, p.pos.z, bare_vine) > 0.3) continue;

        _ = b.placed.orderedRemove(i);

        break;
    }

    for (moves) |m| {
        for (b.placed.items) |*p| {
            if (p.kind != of(m.kind) or dist(p.pos.x, p.pos.z, m.from) > 0.3) continue;

            const old = p.*;
            const sunk: f32 = if (m.kind == .rock) 0.34 * m.scale else if (m.kind == .bush) 0.05 else 0;

            p.pos = vec(m.to[0], if (m.y != 0) m.y else tr.height(m.to[0], m.to[1]) - sunk, m.to[1]);
            p.scale = m.scale;

            if (m.yaw != 0) p.yaw = m.yaw;

            if (m.y == 0) shiftSolid(b, old.pos, p.pos, m.scale / old.scale);

            break;
        }
    }
}

fn shiftSolid(b: *Builder, from: Vec3, to: Vec3, grow: f32) void {
    for (b.solids.items) |*s| {
        const bb = s.shape.bounds();

        if (dist((bb.min.x + bb.max.x) * 0.5, (bb.min.z + bb.max.z) * 0.5, .{ from.x, from.z }) > 0.35 or bb.max.x - bb.min.x > 4) continue;

        switch (s.shape) {
            .box => |*q| {
                q.min = to.add(q.min.sub(from).scale(grow));
                q.max = to.add(q.max.sub(from).scale(grow));
            },
            .cylinder => |*q| {
                q.base = to.add(q.base.sub(from).scale(grow));
                q.radius *= grow;
                q.height *= grow;
            },
            else => {},
        }

        return;
    }
}

var shade_list: [80]wd.Placement = undefined;

pub fn casters() []const wd.Placement {
    if (!noon or tr.current != .islands) return &.{};

    var n: usize = 0;
    var t: i32 = 1;

    while (t < tiers) : (t += 1) {
        const lz = cellZ(4 + (t - 1) * 2);
        const floor = y0 + @as(f32, @floatFromInt(t)) * tier;
        var c: i32 = 1;

        while (c < cols) : (c += 2) {
            const x = cellX(c);
            const r = hrand(x, lz, 91);

            shade_list[n] = .{ .kind = of(.pine), .pos = vec(x + 5.4 + (r - 0.5) * 3.2, floor - 3.0, lz - 3.0 - r * 0.9), .yaw = r * 19, .scale = 0.86 + 0.26 * hrand(x, lz, 93) };
            n += 1;
        }
    }

    for ([_][4]f32{ .{ 63.5, 1.0, -53.4, 0.98 }, .{ 56.0, 1.0, -52.8, 0.84 }, .{ 14.0, 1.0, -53.0, 0.84 }, .{ -18.0, 1.0, -52.4, 0.88 }, .{ -5.0, 1.0, -53.6, 0.96 }, .{ -31.0, 1.0, -53.2, 0.98 }, .{ 33.0, 1.0, -53.4, 0.92 } }) |q| {
        shade_list[n] = .{ .kind = of(.pine), .pos = vec(q[0], q[1] - 2.9, q[2]), .yaw = q[0], .scale = q[3] };
        n += 1;
    }

    return shade_list[0..n];
}

fn build(b: *Builder) void {
    @memset(&occ, 0);
    wd.kit_loot = .empty;
    spawn_list = .empty;
    spawn_yaw = .empty;
    anchor_list = .empty;
    park_list = .empty;

    medVillage(b);

    for (open_spawns) |p| {
        claim(p[0], p[1], 3);
        claim(p[0] + 3, p[1] + 3, 2);
    }

    windmills(b);
    landmarks(b);
    routeCover(b);
    wildClumps(b);
    rearrange(b);
    api.bed(b, &.{ of(.haystack), of(.hay), of(.boathouse) }, 1);
    api.bed(b, &.{of(.rock)}, 0.45);

    for (open_spawns) |p| {
        spawnAt(b, p[0], tr.height(p[0], p[1]), p[1], std.math.atan2(-p[0], -p[1]));
        loot(b, p[0] + 3, tr.height(p[0] + 3, p[1] + 3), p[1] + 3);
    }
}

fn setSpots(gpa: std.mem.Allocator) void {
    var spawns: std.ArrayList(Vec3) = .empty;
    var yaws: std.ArrayList(f32) = .empty;
    var spots: std.ArrayList(Vec3) = .empty;
    var anchors: std.ArrayList(Vec3) = .empty;
    var parked: std.ArrayList(wd.Spot) = .empty;

    for (wd.kit_loot.items) |p| spots.append(gpa, p) catch {};

    for (spawn_list.items, spawn_yaw.items) |p, y| {
        spawns.append(gpa, p) catch {};
        yaws.append(gpa, y) catch {};
    }

    for (anchor_list.items) |p| anchors.append(gpa, p) catch {};

    for (park_list.items) |p| parked.append(gpa, p) catch {};

    wd.spawns = spawns.toOwnedSlice(gpa) catch &.{};
    wd.spawn_yaws = yaws.toOwnedSlice(gpa) catch &.{};
    wd.weapon_spots = spots.toOwnedSlice(gpa) catch &.{};
    wd.drone_anchors = anchors.toOwnedSlice(gpa) catch &.{};
    wd.vehicle_spots = parked.toOwnedSlice(gpa) catch &.{};
    wd.parkClear(gpa);
}
