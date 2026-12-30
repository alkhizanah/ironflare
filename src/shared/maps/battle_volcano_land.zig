const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const roads = @import("battle_volcano_roads.zig");
pub const lava = @import("battle_volcano_lava.zig");

const tr = api.terrain;
const smooth = tr.smooth;
const fbm = tr.fbm;
const lerp = std.math.lerp;

pub const sea_level: f32 = 0;
pub const half = maps.half;
pub const play: f32 = 1750;
pub const facet: f32 = 4;

const Blob = struct { x: f32, z: f32, r: f32 };

const lands = [_]Blob{
    .{ .x = 0, .z = -200, .r = 750 },
    .{ .x = -560, .z = 360, .r = 330 },
    .{ .x = 110, .z = 460, .r = 350 },
    .{ .x = 560, .z = 400, .r = 330 },
    .{ .x = 700, .z = -230, .r = 330 },
    .{ .x = -270, .z = -800, .r = 250 },
    .{ .x = 330, .z = -800, .r = 250 },
    .{ .x = -700, .z = -220, .r = 250 },
};

const bays = [_]Blob{
    .{ .x = -1010, .z = 130, .r = 250 },
    .{ .x = -260, .z = 860, .r = 230 },
    .{ .x = 380, .z = 930, .r = 130 },
    .{ .x = 1080, .z = 170, .r = 260 },
    .{ .x = 760, .z = -860, .r = 220 },
};

pub const cone = struct {
    pub const x: f32 = lava.pool.x;
    pub const z: f32 = lava.pool.z;
    pub const reach: f32 = 720;
    pub const rim: f32 = 106;
    pub const breach = [2]f32{ 0.300, 0.954 };
};

const Lake = maps.Lake;

pub const crater = struct {
    pub const x: f32 = 560;
    pub const z: f32 = 70;
    pub const ring: f32 = 172;
    pub const y: f32 = 58;
    pub const shore: f32 = 118;
};

pub const cove = struct {
    pub const x: f32 = 850;
    pub const z: f32 = -330;
    pub const r: f32 = 158;
};

pub const pools = [_]Lake{
    .{ .x = 512, .z = 446, .r = 33, .y = 33 },
    .{ .x = 566, .z = 452, .r = 13, .y = 29.5 },
    .{ .x = 546, .z = 494, .r = 19, .y = 25.5 },
    .{ .x = 503, .z = 508, .r = 12, .y = 26.5 },
    .{ .x = 598, .z = 510, .r = 27, .y = 19 },
    .{ .x = 566, .z = 548, .r = 15, .y = 17.5 },
    .{ .x = 640, .z = 560, .r = 17, .y = 11.5 },
    .{ .x = 598, .z = 590, .r = 23, .y = 9.5 },
    .{ .x = 660, .z = 604, .r = 20, .y = 5.5 },
};

pub fn poolEdge(p: Lake, x: f32, z: f32) f32 {
    const n = (fbm(x * 0.036 + p.r, z * 0.036 + 7) - 0.47) * p.r * 0.9;

    return hypot(x - p.x, z - p.z) - p.r * 0.94 + n;
}

pub const lakes = blk: {
    var out: [pools.len + 1]Lake = undefined;

    out[0] = .{ .x = crater.x, .z = crater.z, .r = crater.shore + 40, .y = crater.y };

    for (pools, 1..) |p, i| out[i] = .{ .x = p.x, .z = p.z, .r = p.r * 1.45, .y = p.y };

    break :blk out;
};

pub const Stack = struct { x: f32, z: f32, r: f32, h: f32 };

pub const stacks = [_]Stack{
    .{ .x = -34, .z = 902, .r = 17, .h = 44 },
    .{ .x = -72, .z = 938, .r = 12, .h = 27 },
    .{ .x = 6, .z = 958, .r = 10, .h = 19 },
    .{ .x = 420, .z = 842, .r = 15, .h = 40 },
    .{ .x = 462, .z = 872, .r = 11, .h = 23 },
    .{ .x = 958, .z = 76, .r = 17, .h = 46 },
    .{ .x = 996, .z = 118, .r = 12, .h = 28 },
    .{ .x = -930, .z = 300, .r = 15, .h = 36 },
    .{ .x = -962, .z = 262, .r = 11, .h = 20 },
    .{ .x = -330, .z = 780, .r = 13, .h = 30 },
};

const Pad = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, soft: f32, paved: f32 = 0 };

pub const runway_pad = Pad{ .x = 20, .z = -876, .hx = 372, .hz = 34, .y = 13, .soft = 70 };
pub const apron_pad = Pad{ .x = 60, .z = -812, .hx = 170, .hz = 42, .y = 13, .soft = 60 };
pub const quay_pad = Pad{ .x = 684, .z = -330, .hx = 40, .hz = 112, .y = 2.6, .soft = 40, .paved = 1 };
pub const plant_pad = Pad{ .x = -560, .z = -560, .hx = 74, .hz = 58, .y = 26, .soft = 56 };
pub const dome_pad = Pad{ .x = -128, .z = -288, .hx = 25, .hz = 22, .y = 404, .soft = 34 };
pub const mine_pad = Pad{ .x = 318, .z = -58, .hx = 36, .hz = 26, .y = 136, .soft = 34 };
pub const upper_pad = Pad{ .x = 318, .z = -152, .hx = 16, .hz = 12, .y = 172, .soft = 26 };
pub const drying_pad = Pad{ .x = -600, .z = 88, .hx = 40, .hz = 34, .y = 40, .soft = 40 };
pub const grove_pad = Pad{ .x = -800, .z = -230, .hx = 50, .hz = 46, .y = 16, .soft = 50 };
pub const lodge_pad = Pad{ .x = 392, .z = 168, .hx = 26, .hz = 24, .y = 78, .soft = 36 };
pub const west_abutment = Pad{ .x = 92, .z = 440, .hx = 16, .hz = 10, .y = 34, .soft = 22 };
pub const east_abutment = Pad{ .x = 160, .z = 440, .hx = 16, .hz = 10, .y = 34, .soft = 22 };
const west_turn = Pad{ .x = -200, .z = -784, .hx = 10, .hz = 8, .y = 19, .soft = 50 };
const east_turn = Pad{ .x = 300, .z = -784, .hx = 10, .hz = 8, .y = 16, .soft = 50 };
const spring_turn = Pad{ .x = 452, .z = 384, .hx = 12, .hz = 10, .y = 31, .soft = 40 };
const quay_turn = Pad{ .x = -470, .z = 628, .hx = 9, .hz = 7, .y = 2.7, .soft = 14 };

pub const pads = [_]Pad{
    runway_pad, apron_pad, quay_pad, plant_pad, dome_pad, mine_pad, upper_pad, drying_pad, grove_pad, lodge_pad, west_abutment, east_abutment, west_turn, east_turn, spring_turn, quay_turn,
};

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

pub fn inland(x: f32, z: f32) f32 {
    if (@max(@abs(x), @abs(z)) > 1500) return 900 - hypot(x, z);

    const wx = x + (fbm(x * 0.0046 + 63.1, z * 0.0046 + 19.7) - 0.47) * 190;
    const wz = z + (fbm(x * 0.0046 - 47.3, z * 0.0046 + 71.9) - 0.47) * 190;
    var d: f32 = -4000;

    for (lands) |b| d = smax(d, b.r - hypot(wx - b.x, wz - b.z), 110);
    for (bays) |b| d = smin(d, hypot(wx - b.x, wz - b.z) - b.r, 70);

    d = smax(d, 92 - hypot(wx - 246, wz - 812), 30);
    d = smax(d, 60 - hypot(wx - 58, wz - 838), 26);
    d = smax(d, 70 - hypot(wx - 690, wz - 640), 40);
    d += (fbm(x * 0.019 + 40, z * 0.019 - 12) - 0.47) * 62 * smooth(-400, -100, d);

    return d;
}

pub fn cliff(x: f32, z: f32) f32 {
    const n = fbm(x * 0.0042 + 157, z * 0.0042 - 38) - 0.47;
    var c = smooth(0.02, 0.14, n);

    c = @max(c, 1 - smooth(300, 460, hypot(x - 860, z + 330)));
    c = @max(c, 1 - smooth(120, 230, boxGap(x, z, -560, 480, 160, 120)));
    c *= smooth(150, 300, hypot(x - 150, z - 830));
    c *= smooth(170, 330, hypot(x + 860, z - 60));
    c *= smooth(60, 190, hypot(x - 680, z - 640));

    return c;
}

fn boxGap(x: f32, z: f32, cx: f32, cz: f32, hx: f32, hz: f32) f32 {
    return hypot(@max(@abs(x - cx) - hx, 0), @max(@abs(z - cz) - hz, 0));
}

fn padGap(p: Pad, x: f32, z: f32) f32 {
    return boxGap(x, z, p.x, p.z, p.hx, p.hz);
}

pub fn padMask(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (pads) |p| {
        const gap = padGap(p, x, z);

        if (gap > 30) continue;

        const ragged = (fbm(x * 0.045 + 3, z * 0.045 + 8) - 0.35) * 40;

        m = @max(m, 1 - smooth(0, 12, gap - @max(ragged, 0)));
    }

    return m;
}

pub fn paved(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (pads) |p| {
        if (p.paved > 0) m = @max(m, p.paved * (1 - smooth(0, 3, padGap(p, x, z))));
    }

    return m;
}

pub fn tea(x: f32, z: f32) f32 {
    const n = (fbm(x * 0.012 + 11, z * 0.012 + 47) - 0.47) * 0.5;
    const q = hypot((x + 474) / 196, (z - 78) / 172) + n;

    return 1 - smooth(0.86, 1.0, q);
}

pub const tea_step: f32 = 4;

pub fn teaRow(x: f32, z: f32) f32 {
    return hypot(x - cone.x, z - cone.z) + (fbm(x * 0.006 + 17, z * 0.006 + 29) - 0.47) * 120;
}

pub fn ravine(x: f32, z: f32) f32 {
    const dx = x - cone.x + (fbm(x * 0.0085 + 14, z * 0.0085 + 52) - 0.47) * 190;
    const dz = z - cone.z + (fbm(x * 0.0085 - 71, z * 0.0085 + 26) - 0.47) * 190;
    const r = @max(1, hypot(dx, dz));
    const n = fbm(dx / r * 4.6 + 30 + r * 0.0011, dz / r * 4.6 + 12 - r * 0.0009);
    const fine = fbm(dx / r * 11 + 7 + r * 0.003, dz / r * 11 + 60);

    return std.math.clamp(@abs(2 * n - 0.94) * 2.3, 0, 1) * 0.72 + std.math.clamp(@abs(2 * fine - 0.94) * 2.2, 0, 1) * 0.28;
}

pub fn crease(x: f32, z: f32) f32 {
    const dx = x - cone.x + (fbm(x * 0.017 + 3, z * 0.017 + 71) - 0.47) * 70;
    const dz = z - cone.z + (fbm(x * 0.017 - 38, z * 0.017 + 9) - 0.47) * 70;
    const r = @max(1, hypot(dx, dz));
    const n = fbm(dx / r * 13 + 44 + r * 0.004, dz / r * 13 + 25);

    return std.math.clamp(@abs(2 * n - 0.94) * 2.6, 0, 1);
}

fn seared(x: f32, z: f32) f32 {
    return smooth(24, 118, lava.channel(x, z));
}

fn coneHeight(r: f32) f32 {
    const q = 1 - r / cone.reach;

    return if (q <= 0) 0 else 540 * std.math.pow(f32, q, 1.5);
}

fn mountain(base: f32, x: f32, z: f32) f32 {
    const dx = x - cone.x;
    const dz = z - cone.z;
    const r = hypot(dx, dz);

    if (r > cone.reach) return base;

    const turn = [2]f32{ dx / @max(r, 1), dz / @max(r, 1) };
    const crest = fbm(turn[0] * 2.3 + 81, turn[1] * 2.3 + 17) - 0.47;
    const tooth = fbm(turn[0] * 7 + 21, turn[1] * 7 + 57) - 0.47;
    const spike = fbm(turn[0] * 17 + 5, turn[1] * 17 + 93) - 0.47;
    const edge = cone.rim + crest * 34 + tooth * 14 + spike * 8;
    const gullies = smooth(edge + 20, edge + 150, r) * (1 - smooth(430, 640, r)) * (1 - 0.8 * tea(x, z));
    const spur = smooth(0, 0.6, ravine(x, z));
    const free = 0.12 + 0.88 * seared(x, z);
    const west = 1 - 0.8 * smooth(0.45, 0.8, -turn[0]);
    var h = base * smooth(0, 380, r) + coneHeight(@max(r, edge)) + (spur - 0.75) * 38 * gullies * free;

    if (gullies > 0) h += (crease(x, z) - 0.62) * 22 * gullies * free * west * smooth(90, 330, r);

    h += (crest * 70 + tooth * 40 + spike * 24) * (1 - smooth(edge, edge + 130, r));

    const along = dx * cone.breach[0] + dz * cone.breach[1];
    const across = -dx * cone.breach[1] + dz * cone.breach[0] + (fbm(along * 0.02 + 4, 9) - 0.47) * 26;

    if (r < edge + 4) {
        const bowl = lerp(lava.pool.y - 3, h, smooth(lava.pool.r + 6, edge + 2, r + (fbm(x * 0.05, z * 0.05) - 0.47) * 14));

        h = @min(h, bowl);
    }

    if (along > 0 and along < 250) {
        const wall = @max(0, @abs(across) - 30 - 10 * smooth(0, 220, along));

        h = @min(h, lava.pool.y + 1.5 - along * 0.05 + wall * 1.35);
    }

    return h;
}

fn oldCrater(base: f32, x: f32, z: f32) f32 {
    const dx = x - crater.x;
    const dz = z - crater.z;
    const r = hypot(dx, dz);

    if (r > 400) return base;

    const turn = [2]f32{ dx / @max(r, 1), dz / @max(r, 1) };
    const wave = fbm(turn[0] * 2.1 + 5, turn[1] * 2.1 + 33) - 0.47;
    const tall = 100 + 26 * turn[0] - 10 * turn[1] + wave * 70;
    const edge = crater.ring + wave * 40;

    if (r > edge) {
        const q = 1 - (r - edge) / 215;
        const flank = if (q <= 0) -20 else tall * std.math.pow(f32, q, 1.4) + (fbm(turn[0] * 6 + 3, turn[1] * 6 + r * 0.003) - 0.47) * 22 * q * (1 - q) * 4;

        return smax(base, flank, 14);
    }

    const near = (fbm(x * 0.011 + 9, z * 0.011 + 2) - 0.47) * 74 + (fbm(x * 0.04 + 9, z * 0.04 + 2) - 0.47) * 12;
    const floor = crater.y - 1 - 13 * (1 - smooth(20, crater.shore, r + near)) + 3 * smooth(crater.shore - 4, crater.shore + 14, r + near);

    return lerp(floor, tall, std.math.pow(f32, smooth(crater.shore + 6, edge + 4, r + near * 0.7), 1.2));
}

pub fn natural(x: f32, z: f32) f32 {
    return shape(x, z);
}

fn shape(x: f32, z: f32) f32 {
    const d = inland(x, z);

    if (d <= 0) {
        const s = -d;
        const rugged = (fbm(x * 0.012 + 19, z * 0.012 + 77) - 0.47) * smooth(60, 260, s);
        const steep = if (s < 420) cliff(x, z) else 0;
        const gentle = -(1.5 * smooth(0, 30, s) + s * 0.06);
        const sheer = -(5 * smooth(0, 14, s) + s * 0.14);

        return sea_level + @max(lerp(gentle, sheer, steep), -21 - 26 * smooth(180, 620, s)) + rugged * 13;
    }

    const steep = cliff(x, z);
    const beach = 0.3 * smooth(0, 6, d) + d * 0.05 + 2.2 * smooth(40, 96, d);
    const wall = (20 + 22 * (fbm(x * 0.009 + 8, z * 0.009 + 3))) * (0.62 * smooth(1, 15, d) + 0.38 * smooth(20, 70, d));
    const plain = @min(beach, 6 + 0.014 * d);
    const roll = (fbm(x * 0.006 + 122, z * 0.006 - 61) - 0.40) * 26 * smooth(50, 240, d);
    const lumps = (fbm(x * 0.03 + 7, z * 0.03 + 91) - 0.47) * 6 * smooth(20, 90, d);
    var h = sea_level + lerp(plain, @max(plain, wall), steep) + @max(roll, -2) + lumps;

    h = lerp(h, mountain(h, x, z), smooth(0, 120, d));
    h = oldCrater(h, x, z);
    h += oldFlow(x, z) * smooth(10, 60, d);

    return h;
}

const Flow = struct { a: [2]f32, b: [2]f32, wide: f32 };

const flows = [_]Flow{
    .{ .a = .{ 90, -560 }, .b = .{ 150, -740 }, .wide = 46 },
    .{ .a = .{ 330, -420 }, .b = .{ 500, -560 }, .wide = 52 },
    .{ .a = .{ 420, -250 }, .b = .{ 610, -160 }, .wide = 40 },
    .{ .a = .{ 200, 170 }, .b = .{ 300, 380 }, .wide = 44 },
    .{ .a = .{ 300, 380 }, .b = .{ 330, 610 }, .wide = 58 },
    .{ .a = .{ -60, 190 }, .b = .{ -120, 340 }, .wide = 40 },
    .{ .a = .{ -120, 340 }, .b = .{ -150, 500 }, .wide = 92 },
    .{ .a = .{ -390, -520 }, .b = .{ -480, -700 }, .wide = 44 },
};

pub fn oldLava(x: f32, z: f32) f32 {
    var best: f32 = 0;

    for (flows) |f| {
        const dx = f.b[0] - f.a[0];
        const dz = f.b[1] - f.a[1];
        const raw = ((x - f.a[0]) * dx + (z - f.a[1]) * dz) / (dx * dx + dz * dz);
        const t = std.math.clamp(raw, 0, 1);
        const gap = hypot(f.a[0] + dx * t - x, f.a[1] + dz * t - z);

        if (gap > f.wide * 1.7) continue;

        const n = (fbm(x * 0.022 + 61, z * 0.022 + 14) - 0.47) * 1.5;

        best = @max(best, 1 - smooth(0.72, 1.0, gap / f.wide + n));
    }

    return best;
}

fn oldFlow(x: f32, z: f32) f32 {
    const on = oldLava(x, z);

    if (on <= 0) return 0;

    const ropes = fbm(x * 0.05 + 3, z * 0.05 + 8) - 0.47;

    return on * (3.6 + ropes * 7);
}

pub fn town(x: f32, z: f32) f32 {
    const n = (fbm(x * 0.021 + 90, z * 0.021 + 4) - 0.47) * 54;

    const gap = boxGap(x, z, -560, 634, 138, 164);

    return 1 - smooth(0, 46, gap + n * smooth(0, 18, gap));
}

pub const row_deep: f32 = 16;
pub const row_rise: f32 = 5.8;
pub const quay_deep: f32 = 24;

pub fn seaward(x: f32, z: f32) f32 {
    const u = (x + 560) / 140;

    return 640 + 15 * u * u - z;
}

pub fn terrace(x: f32, z: f32) f32 {
    const s = seaward(x, z);
    const bend = (fbm(x * 0.024 + 5, s * 0.012 + 61) - 0.47) * 34;

    return s + bend * smooth(quay_deep - 2, quay_deep + 26, s);
}

fn townHeight(x: f32, z: f32) f32 {
    const s = terrace(x, z);

    if (s < 0) return @max(-14, s * 0.9 - 2);
    if (s < quay_deep) return 2.6;

    const k = (s - quay_deep) / row_deep;
    const n = @min(@floor(k), 9);
    const f = if (k > 10) 1 else k - n;

    return 2.6 + (n + std.math.clamp((f - 0.62) / 0.38, 0, 1)) * row_rise;
}

pub fn graded(x: f32, z: f32) f32 {
    var h = shape(x, z);
    const cultivated = tea(x, z);

    if (cultivated > 0) {
        const calm = 26 + coneHeight(teaRow(x, z)) * 0.92 + 9 * smooth(-420, -640, x);
        const k = calm / tea_step;
        const f = k - @floor(k);

        h = lerp(h, tea_step * (@floor(k) + smooth(0.58, 1, f)), cultivated);
    }

    const settled = town(x, z);

    if (settled > 0) h = lerp(h, townHeight(x, z), settled);

    for (pads) |p| {
        const gap = padGap(p, x, z);

        if (gap < p.soft) h = lerp(h, p.y, 1 - smooth(0, p.soft, gap));
    }

    return h;
}

fn padLevel(x: f32, z: f32) ?f32 {
    for (pads) |p| {
        if (@abs(x - p.x) <= p.hx and @abs(z - p.z) <= p.hz) return p.y;
    }

    return null;
}

fn harbour(base: f32, x: f32, z: f32) f32 {
    const around = hypot(x - cove.x, z - cove.z);

    if (around > 560) return base;

    const r = around + (fbm(x * 0.02 + 6, z * 0.02 + 1) - 0.47) * 30;
    const turn = (x - cove.x) / @max(around, 1);
    const crest = 40 + 34 * (fbm(x * 0.013 + 44, z * 0.013 + 70) - 0.47) - 16 * smooth(0.3, 0.9, turn);
    const q = @abs(r - cove.r - 50) / (62 + 22 * smooth(0, 60, r - cove.r - 50));
    var h = @max(base, if (q < 1.6) lerp(crest, -22, smooth(0.35, 1.5, q)) else base);

    if (r < cove.r + 24) h = @min(h, lerp(-19, 30, smooth(cove.r - 46, cove.r + 24, r)));

    const mouth = boxGap(x, z, cove.x + 280, cove.z + 34, 270, 54) + (fbm(x * 0.011, z * 0.011) - 0.47) * 70;

    if (mouth < 90) h = @min(h, lerp(-19, 34, smooth(0, 90, mouth)));

    const quay = padGap(quay_pad, x, z);

    if (quay == 0) return quay_pad.y;

    if (x > quay_pad.x + quay_pad.hx) {
        const off = @max(@abs(z - quay_pad.z) - quay_pad.hz, 0);

        h = @min(h, lerp(-18, h, smooth(4, 40, off)));
    }

    return h;
}

fn springs(base: f32, x: f32, z: f32) f32 {
    if (x < 420 or x > 740 or z < 370 or z > 690) return base;

    const run = (x - 480) * 0.66 + (z - 420) * 0.75;
    const bed = 37 - 0.15 * run + (fbm(x * 0.04, z * 0.04) - 0.47) * 3;
    const inside = 1 - smooth(0, 60, boxGap(x, z, 580, 524, 96, 92));
    var h = lerp(base, bed, inside);

    for (pools) |p| {
        const gap = poolEdge(p, x, z);

        if (gap > 14) continue;

        const rim = p.y + 0.5;

        h = if (gap < 0) p.y - @min(2.4, 0.3 - gap * 0.16) else lerp(rim, h, smooth(5, 14, gap));
    }

    for (pools) |p| {
        const gap = poolEdge(p, x, z);

        if (gap > 0 and gap < 5) h = @max(h, p.y + 0.5);
    }

    return h;
}

fn rocks(base: f32, x: f32, z: f32) f32 {
    var h = base;

    for (stacks) |s| {
        const q = hypot(x - s.x, z - s.z) / (s.h * 0.25);

        if (q < 1.2) h = @max(h, lerp(s.h * 0.62, -8, smooth(0.1, 1.0, q)));
    }

    return h;
}

pub fn headland(x: f32, z: f32) f32 {
    const gap = hypot(x + 780, z - 370);

    return if (gap > 260) 0 else 1 - smooth(120, 205, gap + (fbm(x * 0.012 + 6, z * 0.012 + 40) - 0.47) * 70);
}

fn mounds(base: f32, x: f32, z: f32) f32 {
    var h = base;
    const knoll = hypot(x - 318, z - 806) / 50;

    if (knoll < 1.5) {
        const n = fbm(x * 0.045 + 8, z * 0.045 + 31) - 0.47;
        const lump = fbm(x * 0.13 + 2, z * 0.13 + 5) - 0.47;
        const rise = -7 + 16 * (1 - smooth(0.12, 1, knoll + n * 0.7)) + lump * 5;

        if (rise > h) h = lerp(h, rise, smooth(8, 24, lava.at(x, z).gap));
    }

    const flat = hypot((x - 398) / 1.5, z - 758) / 64;

    if (flat < 1.6 and h < 6) {
        const n = fbm(x * 0.03 + 28, z * 0.03 + 13) - 0.47;
        const lump = fbm(x * 0.1 + 4, z * 0.1 + 6) - 0.47;

        h = @max(h, -9 + 14.6 * (1 - smooth(0.62, 1.35, flat + n * 0.8)) + lump * 3.2);
    }

    const dry = hypot((x - 336) / 1.4, z - 722) / 66;

    if (dry < 1 and h < 3 and h > -6) h = @max(h, lerp(h, 2.5 + (fbm(x * 0.06 + 4, z * 0.06 + 12) - 0.47) * 2, (1 - smooth(0.72, 1, dry)) * smooth(8, 20, lava.at(x, z).gap)));

    const shoal = hypot((x - 337) / 1.3, z - 972) / 22;

    if (shoal < 1.6) {
        const n = fbm(x * 0.07 + 18, z * 0.07 + 3) - 0.47;
        const lump = fbm(x * 0.17 + 7, z * 0.17 + 9) - 0.47;

        h = @max(h, -13 + 17.6 * (1 - smooth(0.35, 1.2, shoal + n * 0.9)) + lump * 3.4);
    }

    return h;
}

pub fn shoreward(x: f32, z: f32) f32 {
    return inland(x, z);
}

fn moulded(x: f32, z: f32) f32 {
    return springs(harbour(graded(x, z), x, z), x, z);
}

fn sculpt(x: f32, z: f32) f32 {
    var h = moulded(x, z);

    const road = roads.bed(x, z);

    if (road) |r| h = lerp(h, r.y, r.weight * smooth(0, 10, padGap(runway_pad, x, z)));

    if (padGap(quay_pad, x, z) == 0) h = quay_pad.y;

    const river = lava.at(x, z);

    if (river.gap < 44) {
        if (river.roofed) {
            h = lerp(h, @max(h, river.y + 3.4), 1 - smooth(0, 30, river.gap));
        } else if (river.gap < 0) {
            h = @min(if (h < -3) h else river.y, river.y - 2.2 * smooth(0, 5, -river.gap) - 0.2);
        } else {
            const kept = @max(1 - smooth(0, 6, padGap(west_abutment, x, z)), 1 - smooth(0, 6, padGap(east_abutment, x, z)));
            const firm = if (road) |r| r.weight * smooth(6, 16, river.gap) else 0;
            const brow = 1 - smooth(24, 50, hypot(x - 54, z - 118));
            const levee = river.y + (2.4 - 5.4 * brow) * smooth(0, 6, river.gap) + (fbm(x * 0.07, z * 0.07) - 0.47) * 2;

            h = lerp(levee, h, @max(@max(smooth(7, 44, river.gap), @max(kept, firm)), 1 - smooth(-7, 1.5, h))) - 3.4 * brow * smooth(4, 12, river.gap) * (1 - smooth(24, 44, river.gap));
        }
    }

    const lake = hypot(x - lava.pool.x, z - lava.pool.z);

    if (lake < lava.pool.r) h = lava.pool.y - 3;

    return mounds(rocks(h, x, z), x, z);
}

fn before() void {
    lava.prepare(graded, sea_level);
    roads.prepare(moulded, padLevel);
}

const field = @import("battle_ground.zig").Field(sculpt, before);

pub const prepare = field.prepare;
pub const height = field.height;
pub const fingerprint = field.fingerprint;

pub fn waterLevel(x: f32, z: f32) f32 {
    for (lakes) |l| {
        const dx = x - l.x;
        const dz = z - l.z;

        if (dx * dx + dz * dz < l.r * l.r) return l.y;
    }

    return sea_level;
}

pub fn offshore(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < sea_level) return @min(1200, 0.01 + (sea_level - h) * 6);

    return -(h - sea_level) * 4 - 0.01;
}

pub fn ashfall(x: f32, z: f32) f32 {
    const gap = boxGap(x, z, 10, -930, 440, 112) + (fbm(x * 0.011 + 12, z * 0.011 + 88) - 0.47) * 130;

    return 1 - smooth(14, 74, gap);
}

pub fn lush(x: f32, z: f32) f32 {
    const h = height(x, z);
    const n = fbm(x * 0.0056 + 231, z * 0.0056 + 63) - 0.47;
    const west = smooth(260, -340, x + z * 0.10 + n * 640);
    const ring = 1 - smooth(110, 330, hypot(x - crater.x, z - crater.z) + n * 220);
    const north = 0.85 * smooth(-420, -640, z + n * 300);
    const low = (1 - smooth(88, 205, h + n * 150 - 46 * west)) * (1 - 0.88 * headland(x, z));
    const kipuka = 1 - smooth(20, 52, boxGap(x, z, 128, 706, 14, 44) + n * 60);

    const seat = 1 - smooth(11, 24, hypot(x - 349, z - 286) + n * 26);

    return @max(@max(@max(@max(west, ring), north) * low * smooth(3, 10, h), kipuka * smooth(2, 5, h)) * (1 - oldLava(x, z)), seat) * (1 - lava.heat(x, z)) * (1 - ashfall(x, z));
}

pub fn shoulders(x: f32, z: f32) f32 {
    const r = hypot(x - cone.x, z - cone.z);

    if (r < 190 or r > 760) return 0;

    const h = height(x, z);
    const n = fbm(x * 0.013 + 51, z * 0.013 + 7) - 0.47;
    const fine = fbm(x * 0.06 - 8, z * 0.06 + 33) - 0.47;
    const climb = 1 - smooth(150, 330, h + n * 260);
    const ridge = smooth(0.14, 0.56, crease(x, z) + n * 0.7 + fine * 0.9);

    return climb * ridge * smooth(14, 60, h) * smooth(60, 170, lava.channel(x, z) + n * 90) * (1 - oldLava(x, z)) * (1 - ashfall(x, z)) * (1 - tea(x, z)) * 0.92;
}

pub fn forest(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < 4 or h > 190) return 0;

    const n = fbm(x * 0.0074 + 88, z * 0.0074 + 219) - 0.47;
    const open = smooth(0, 14, roads.distance(x, z) - 6);

    return smooth(0.50, 0.80, lush(x, z) + n * 0.95) * smooth(14, 34, h + n * 22) * (1 - headland(x, z)) * (1 - padMask(x, z)) * open * (1 - smooth(0, 0.2, tea(x, z))) * (1 - smooth(0, 0.3, town(x, z))) * smooth(24, 40, hypot(x - 354, z - 276));
}
