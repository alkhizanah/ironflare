const std = @import("std");
const api = @import("api.zig");
const form = @import("battle_fjord_shape.zig");
const roads = @import("battle_fjord_roads.zig");

const tr = api.terrain;
const smooth = tr.smooth;
const fbm = tr.fbm;
const lerp = std.math.lerp;

pub const sea_level: f32 = 0;
pub const half = @import("battle_maps.zig").half;
pub const play: f32 = 1750;
pub const facet = @import("battle_ground.zig").facet;
pub const lake_level = form.lake_level;
pub const runway_pad = form.runway_pad;

fn hypot(x: f32, z: f32) f32 {
    return @sqrt(x * x + z * z);
}

fn smax(a: f32, b: f32, k: f32) f32 {
    const h = std.math.clamp(0.5 + 0.5 * (a - b) / k, 0, 1);

    return lerp(b, a, h) + k * h * (1 - h);
}

fn smin(a: f32, b: f32, k: f32) f32 {
    return -smax(-a, -b, k);
}

fn drift(x: f32, z: f32, scale: f32, seed: f32) f32 {
    return fbm(x * scale + seed, z * scale - seed * 1.7) - 0.47;
}

fn lattice(x: f32, z: f32, salt: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iz: i32 = @intFromFloat(@floor(z));
    const fx = x - @floor(x);
    const fz = z - @floor(z);
    const ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10);
    const uz = fz * fz * fz * (fz * (fz * 6 - 15) + 10);

    return lerp(lerp(hash(ix, iz, salt), hash(ix + 1, iz, salt), ux), lerp(hash(ix, iz + 1, salt), hash(ix + 1, iz + 1, salt), ux), uz) - 0.5;
}

pub fn roll(x: f32, z: f32, scale: f32, salt: u32) f32 {
    const px = x * scale;
    const pz = z * scale;

    return 0.75 * lattice(px, pz, salt) + 0.25 * lattice(px * 1.93 + 0.4 * pz, pz * 1.93 - 0.4 * px, salt + 1);
}

const Along = struct { gap: f32, y: f32, wide: f32, t: f32 };

fn follow(path: []const form.Reach, x: f32, z: f32) Along {
    var best: Along = .{ .gap = 1e6, .y = 0, .wide = 1, .t = 0 };

    for (path[1..], path[0 .. path.len - 1], 0..) |b, a, i| {
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        const t = std.math.clamp(((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz), 0, 1);
        const wide = lerp(a.wide, b.wide, t);
        const gap = hypot(a.x + dx * t - x, a.z + dz * t - z) - wide;

        if (gap < best.gap) best = .{ .gap = gap, .wide = wide, .y = lerp(a.y, b.y, t), .t = @as(f32, @floatFromInt(i)) + t };
    }

    return best;
}

pub fn arm(x: f32, z: f32) f32 {
    if (z > 1500 or z < -640 or @abs(x) > 700) return 1000;

    const swell = drift(x, z, 0.009, 4.1) * 44 + drift(x, z, 0.034, 9.2) * 15;

    return follow(&form.arm, x, z).gap + swell * smooth(-520, -380, z);
}

pub fn coast(x: f32, z: f32) f32 {
    if (@max(@abs(x), @abs(z)) > 1500) return 900 - hypot(x, z);

    const wx = x + drift(x, z, 0.0046, 3.1) * 190;
    const wz = z + drift(x, z, 0.0046, 17.3) * 190;
    var d: f32 = -4000;

    for (form.lands) |b| d = smax(d, b.r - hypot(wx - b.x, wz - b.z), 110);
    for (form.bays) |b| d = smin(d, hypot(wx - b.x, wz - b.z) - b.r, 70);

    d += drift(x, z, 0.019, 40) * 62 * smooth(-360, -100, d);

    for (form.skerries) |b| d = @max(d, b.r - hypot(x - b.x, z - b.z) + drift(x, z, 0.05, 7.7) * 30);

    return d;
}

pub fn shoreward(x: f32, z: f32) f32 {
    return smin(coast(x, z), arm(x, z), 24);
}

fn ridge(path: []const form.Crest, x: f32, z: f32, near: f32, away: f32, notch: f32) f32 {
    var best: f32 = 0;

    for (path[1..], path[0 .. path.len - 1]) |b, a| {
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        const run = dx * dx + dz * dz;
        const t = std.math.clamp(((x - a.x) * dx + (z - a.z) * dz) / run, 0, 1);
        const ox = x - a.x - dx * t;
        const oz = z - a.z - dz * t;
        const hand = (ox * dz - oz * dx) / @sqrt(run);
        const wide = lerp(near, away, smooth(-60, 60, hand));
        const q = hypot(ox, oz) / wide;

        if (q >= 1) continue;

        const k = 1.055 - @sqrt(q * q + 0.0085) * 1.055;
        const tall = lerp(a.h, b.h, t * t * (3 - 2 * t)) * (1 + notch);

        best = @max(best, tall * k * (0.42 + 0.58 * k));
    }

    return best;
}

fn massif(x: f32, z: f32) f32 {
    const wx = x + roll(x, z, 0.0085, 401) * 64;
    const wz = z + roll(x, z, 0.0085, 411) * 64;
    const notch = roll(x, z, 0.0098, 421) * 0.50 + roll(x, z, 0.021, 431) * 0.13;
    var h = ridge(&form.west, wx, wz, 270, 470, notch);

    h = smax(h, ridge(&form.south, wx, wz, 330, 260, notch), 18);
    h = smax(h, ridge(&form.horn, wx, wz, 340, 270, notch), 18);
    h = smax(h, ridge(&form.outer, wx, wz, 190, 190, notch), 14);

    for (form.knolls) |b| {
        const q = hypot(wx - b.x + drift(x, z, 0.015, 33) * 90, (wz - b.z + drift(x, z, 0.015, 77) * 90) * 1.35) / b.r;

        if (q < 1) h = smax(h, b.r * 0.42 * (1 - q * q) * (1 - q * q), 6);
    }

    return h;
}

fn wave(cycles: f32) [2]f32 {
    const t = cycles - @floor(cycles + 0.5);
    const u = @abs(t) * 4;
    const c = if (u < 1) 1 - u * u * (1.2234 - 0.2234 * u * u) else -(1 - (2 - u) * (2 - u) * (1.2234 - 0.2234 * (2 - u) * (2 - u)));
    const s = 8 * t * (1 - 2 * @abs(t));

    return .{ c, s };
}

fn hash(x: i32, z: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn gully(x: f32, z: f32, turn: [2]f32, cell: f32, salt: u32) [3]f32 {
    const px = x / cell;
    const pz = z / cell;
    const ix: i32 = @intFromFloat(@floor(px));
    const iz: i32 = @intFromFloat(@floor(pz));
    var sum: [3]f32 = .{ 0, 0, 0 };
    var weight: f32 = 0;
    var j: i32 = -1;

    while (j <= 1) : (j += 1) {
        var i: i32 = -1;

        while (i <= 1) : (i += 1) {
            const cx = @as(f32, @floatFromInt(ix + i)) + 0.5 + 0.8 * (hash(ix + i, iz + j, salt) - 0.5);
            const cz = @as(f32, @floatFromInt(iz + j)) + 0.5 + 0.8 * (hash(ix + i, iz + j, salt + 1) - 0.5);
            const dx = px - cx;
            const dz = pz - cz;
            const fall = @max(0, 1 - (dx * dx + dz * dz) / 1.7);
            const w = fall * fall * fall;
            const p = wave(dx * turn[0] + dz * turn[1] + hash(ix + i, iz + j, salt + 2) * 0.35);

            sum[0] += p[0] * w;
            sum[1] -= p[1] * w * turn[0] * 6.2832;
            sum[2] -= p[1] * w * turn[1] * 6.2832;
            weight += w;
        }
    }

    const k = 1 / @max(weight, 0.001);

    return .{ sum[0] * k, sum[1] * k / cell, sum[2] * k / cell };
}

const Rock = struct { h: f32, steep: f32 };

fn carved(x: f32, z: f32) Rock {
    const e: f32 = 12;
    const base = massif(x, z);

    if (base < 6) return .{ .h = base, .steep = 0 };

    var gx = (massif(x + e, z) - massif(x - e, z)) / (2 * e);
    var gz = (massif(x, z + e) - massif(x, z - e)) / (2 * e);
    const calm = 0.2 + 0.8 * smooth(10, 170, lakeGap(x, z));
    var h = base;
    var cell: f32 = 140;
    var amp: f32 = 18 * smooth(6, 100, base) + 18 * smooth(90, 220, base);

    for (0..4) |o| {
        const steep = @sqrt(gx * gx + gz * gz);
        const k = 1.25 / (steep + 0.22);
        const g = gully(x, z, .{ -gz * k, gx * k }, cell, 11 + @as(u32, @intCast(o)) * 7);
        const force = calm * amp * smooth(0.12, 0.6, steep);

        h += force * (g[0] - 0.12);
        gx += force * g[1];
        gz += force * g[2];
        amp *= 0.40;
        cell *= 0.5;
    }

    return .{ .h = h, .steep = @sqrt(gx * gx + gz * gz) };
}

fn shelf(at: f32, thick: f32) f32 {
    const step = at / thick - @floor(at / thick);

    return thick * (smooth(0.26, 0.84, step) - step);
}

fn bedded(h: f32, steep: f32, x: f32, z: f32) f32 {
    const force = smooth(0.55, 1.15, steep) * smooth(5, 16, h);

    if (force <= 0) return h;

    const wide = h + x * 0.15 - z * 0.11 + roll(x, z, 0.0062, 501) * 46;
    const thin = h + x * 0.12 - z * 0.13 + roll(x, z, 0.011, 505) * 30;
    const kept = smooth(-0.34, 0.12, roll(x, z, 0.0125, 511));
    const cut = smooth(-0.10, 0.30, roll(x, z, 0.017, 515));

    return h + force * (shelf(wide, 41) * 0.80 * kept + shelf(thin, 15) * 0.55 * cut);
}

pub const Ice = struct { gap: f32, y: f32, down: f32, side: f32 };

fn flow(z: f32) form.Reach {
    const path = &form.ice;

    if (z <= path[0].z) return path[0];

    for (path[1..], 0..) |b, i| {
        if (z > b.z) continue;

        const a = path[i];
        const before = path[i -| 1];
        const after = path[@min(i + 2, path.len - 1)];
        const t = (z - a.z) / (b.z - a.z);

        return .{
            .x = curve(before.x, a.x, b.x, after.x, t),
            .z = z,
            .wide = curve(before.wide, a.wide, b.wide, after.wide, t),
            .y = curve(before.y, a.y, b.y, after.y, t),
        };
    }

    return path[path.len - 1];
}

fn curve(a: f32, b: f32, c: f32, d: f32, t: f32) f32 {
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

pub fn glacier(x: f32, z: f32) Ice {
    if (z > -440 or @abs(x) > 460) return .{ .gap = 1000, .y = 0, .down = 0, .side = 0 };

    const mid = flow(z).x;
    const off = x + drift(x, z, 0.02, 61) * 18 - mid;
    const at = flow(z + 0.0011 * off * off);
    const snout = -540 - z + 3 + drift(x, z, 0.03, 13) * 26 - 0.0016 * (x + 28) * (x + 28);

    return .{
        .gap = @max((@abs(off) - at.wide) * 0.93, -snout),
        .y = at.y,
        .down = smooth(-730, -650, z + 0.0011 * off * off),
        .side = off / at.wide,
    };
}

fn iceTop(at: Ice, x: f32, z: f32) f32 {
    const dome = 11 * (1 - @min(1, at.side * at.side));
    const bend = z + 0.0024 * (x + 46) * (x + 46);
    const crack = wave(bend / 23 + drift(x, z, 0.026, 88) * 1.9)[0];
    const slab = wave((x * 0.8 + z * 0.3) / 27 + drift(x, z, 0.02, 34) * 2)[0];

    return at.y + dome - 5 + at.down * (3.4 * crack + 2.6 * slab) + (1 - at.down) * 0.4 * crack + drift(x, z, 0.012, 71) * 9;
}

pub fn lakeGap(x: f32, z: f32) f32 {
    if (x < 200 or x > 960 or @abs(z) > 420) return 1000;

    return follow(&form.lake, x, z).gap + roll(x, z, 0.017, 441) * 44 * smooth(330, 420, x);
}

fn iceField(x: f32, z: f32) f32 {
    const mouth = hypot((x - 800) * 0.92, z + 640) - 176;
    const bay = -mouth + drift(x, z, 0.0075, 5) * 230 + drift(x, z, 0.03, 65) * 40;
    const hole = hypot(x - 742, z + 742) - 34 + drift(x, z, 0.03, 25) * 30;

    return @min(bay, hole);
}

pub fn seaIce(x: f32, z: f32) f32 {
    if (z > -380) return -40;

    const whole = iceField(x, z) - 40;
    const spread = smooth(-150, 30, whole) * 0.85;
    const calved = smooth(-70, 10, 40 - @abs(z + 470) - 0.004 * (x + 14) * (x + 14)) * 0.42;
    const chance = @max(spread, calved);

    if (whole > 12) return whole;
    if (chance < 0.02) return @max(whole, -40);

    const size: f32 = if (x > 300) 38 else 22;
    const px = x / size + drift(x, z, 0.02, 91) * 0.8;
    const pz = z / size + drift(x, z, 0.02, 47) * 0.8;
    const ix: i32 = @intFromFloat(@floor(px));
    const iz: i32 = @intFromFloat(@floor(pz));
    var first: f32 = 9;
    var second: f32 = 9;
    var pick: f32 = 0;
    var j: i32 = -1;

    while (j <= 1) : (j += 1) {
        var i: i32 = -1;

        while (i <= 1) : (i += 1) {
            const dx = @as(f32, @floatFromInt(ix + i)) + 0.15 + 0.7 * hash(ix + i, iz + j, 301) - px;
            const dz = @as(f32, @floatFromInt(iz + j)) + 0.15 + 0.7 * hash(ix + i, iz + j, 302) - pz;
            const d = hypot(dx, dz);

            if (d < first) {
                second = first;
                first = d;
                pick = hash(ix + i, iz + j, 303);
            } else if (d < second) second = d;
        }
    }

    const floe = if (pick < chance) (second - first) * size * 0.5 - 2.5 - 5 * (1 - chance) * pick else -40;

    return @max(whole, floe);
}

fn seabed(x: f32, z: f32, d: f32, g: f32) f32 {
    const s = @max(0, -d);
    const rough = drift(x, z, 0.013, 19) * smooth(40, 200, s) * 12;
    const gentle = -(1.8 * smooth(0, 14, s) + s * 0.07);
    var h = @max(gentle, -20 - 26 * smooth(180, 620, s)) + rough;

    if (g < 0) h = @min(h, -(4 * smooth(0, 6, -g) + @min(44, -g * 0.95)));

    return h;
}

fn wallCap(g: f32, x: f32, z: f32) f32 {
    const sheer = 1.5 + 2.6 * smooth(-0.16, 0.16, drift(x, z, 0.0085, 29));
    const foot = 6 + 16 * smooth(-0.1, 0.2, drift(x, z, 0.012, 73));

    return 1.2 + 0.34 * @min(g, foot) + sheer * @max(0, g - foot);
}

fn lowland(x: f32, z: f32, d: f32) f32 {
    const knoll = drift(x, z, 0.021, 33);
    const lumps = @max(0, knoll) * 26 * smooth(2, 26, d) + @max(0, drift(x, z, 0.055, 12)) * 7 * smooth(1, 14, d);
    const plain = 0.5 * smooth(0, 5, d) + @min(d * 0.05, 9 + d * 0.022);

    return plain + lumps * (1 - 0.6 * smooth(120, 300, d)) + drift(x, z, 0.0058, 61) * 26 * smooth(80, 280, d);
}

pub fn shape(x: f32, z: f32) f32 {
    const d0 = coast(x, z);
    const g = arm(x, z);
    const d = smin(d0, g, 24);

    if (d <= 0) return sea_level + seabed(x, z, d, g);

    const rock = carved(x, z);
    const mass = rock.h;
    const lift = smooth(4, 150, d0);
    var h = smax(lowland(x, z, d), mass * (0.12 + 0.88 * lift) - 6, 14);
    const lg = lakeGap(x, z);

    if (lg < 260) {
        const bank = lake_level + 1.2 + @max(0, drift(x, z, 0.02, 90)) * 9 * smooth(0, 30, lg);

        h = lerp(@max(h, bank), h, smooth(34, 250, lg));
        h = smin(h, lake_level + 2 + @max(0, lg) * 0.5 + 0.011 * @max(0, lg) * @max(0, lg), 10);
    }

    var steep = rock.steep * lift;

    if (g < 420) {
        const cut = g + roll(x, z, 0.043, 521) * 15 * smooth(4, 26, g);
        const cap = wallCap(cut, x, z);

        steep = lerp(steep, 2, smooth(14, -14, h - cap));
        h = smin(h, cap, 10);
    }

    h = bedded(h, steep * smooth(6, 60, lg), x, z);

    const ice = glacier(x, z);

    if (ice.gap < 160) {
        const top = iceTop(ice, x, z);

        if (z < -556) h = smax(h, top - 9 - 0.2 * @max(0, ice.gap) - 0.011 * @max(0, ice.gap) * @max(0, ice.gap), 10);

        h = smin(h, top + 1 + @max(0, ice.gap) * 1.5, 8);
        h = lerp(top, h, smooth(-3, 3, ice.gap));
    }

    return h;
}

fn boxGap(x: f32, z: f32, p: anytype) f32 {
    return hypot(@max(@abs(x - p.x) - p.hx, 0), @max(@abs(z - p.z) - p.hz, 0));
}

pub fn padMask(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (form.pads) |p| {
        const gap = boxGap(x, z, p);

        if (gap < 14) m = @max(m, 1 - smooth(0, 12, gap));
    }

    return m;
}

pub fn bare(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (form.pads) |p| {
        if (p.bare > 0) m = @max(m, p.bare * (1 - smooth(0, 14, boxGap(x, z, p) + drift(x, z, 0.06, 3) * 14)));
    }

    return m;
}

pub fn paved(x: f32, z: f32) f32 {
    _ = x;
    _ = z;

    return 0;
}

pub fn graded(x: f32, z: f32) f32 {
    var h = shape(x, z);

    for (form.pads) |p| {
        const gap = boxGap(x, z, p);

        if (gap < p.soft) h = lerp(h, p.y, 1 - smooth(0, p.soft, gap));
    }

    h = @min(h, gorge(x, z));

    return if (x < arch(z) - 4 and @abs(z + 39) < 74) h else lerp(lake_level, h, smooth(-3, 3, lakeGap(x, z)));
}

pub fn arch(z: f32) f32 {
    const k = (z + 39) / 66;

    return 300 + 11 * (1 - k * k);
}

fn gorge(x: f32, z: f32) f32 {
    if (x < 236 or @abs(z + 39) > 74 or x > arch(z) - 5) return 1000;

    return 20 + 2.6 * @max(0, @abs(z + 39) - 36);
}

fn padLevel(x: f32, z: f32) ?f32 {
    for (form.pads) |p| {
        if (@abs(x - p.x) <= p.hx and @abs(z - p.z) <= p.hz) return p.y;
    }

    return null;
}

fn sculpt(x: f32, z: f32) f32 {
    var h = graded(x, z);

    if (roads.bed(x, z)) |r| h = lerp(h, r.y, r.weight * smooth(0, 10, boxGap(x, z, runway_pad)));

    for (form.basins) |b| {
        const gap = boxGap(x, z, b);

        if (gap < b.soft) h = @min(h, lerp(b.y, 6, @min(1, gap / b.soft)));
    }

    if (h < 0.42) {
        const floe = seaIce(x, z);

        h = @max(h, @min(0.42, floe * @as(f32, if (floe > 0) 0.32 else 3)));
    }

    return h;
}

fn floor(x: f32, z: f32) f32 {
    const h = graded(x, z);

    if (@abs(x) > 260 or @abs(z) > 420) return h;

    return @max(h, if (x < 0) @as(f32, 13) else 6);
}

fn layRoads() void {
    roads.prepare(floor, padLevel);
}

const field = @import("battle_ground.zig").Field(sculpt, layRoads);

pub const prepare = field.prepare;
pub const height = field.height;
pub const fingerprint = field.fingerprint;

pub fn offshore(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < sea_level) return @min(1200, 0.01 + (sea_level - h) * 6);

    return -(h - sea_level) * 4 - 0.01;
}

pub fn wooded(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < 3 or h > 156) return 0;

    const e: f32 = 5;
    const dx = height(x + e, z) - height(x - e, z);
    const dz = height(x, z + e) - height(x, z - e);
    const steep = @sqrt(dx * dx + dz * dz) / (2 * e);
    const band = smooth(4, 14, h) * (1 - smooth(92, 150, h + drift(x, z, 0.02, 8) * 60));
    const clump = smooth(-0.13, 0.05, drift(x, z, 0.0095, 52) + drift(x, z, 0.03, 27) * 0.5);

    return band * clump * (1 - smooth(0.78, 1.12, steep)) * smooth(8, 30, lakeGap(x, z)) * (1 - padMask(x, z)) * smooth(6, 40, glacier(x, z).gap);
}
