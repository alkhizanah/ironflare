const std = @import("std");
const api = @import("api.zig");
const look = @import("battle_island_look.zig");
const roads = @import("battle_island_roads.zig");

const tr = api.terrain;
const smooth = tr.smooth;
const fbm = tr.fbm;
const lerp = std.math.lerp;

pub const sea_level: f32 = 0;
pub const half = @import("battle_maps.zig").half;
pub const play: f32 = 1750;
pub const facet = @import("battle_ground.zig").facet;

const lands = look.lands;
const bays = look.bays;
const peaks = look.peaks;

const Pad = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, soft: f32, paved: f32 = 0, sx: f32 = 0, sz: f32 = 0 };

pub const runway_pad = Pad{ .x = -430, .z = 560, .hx = 390, .hz = 62, .y = 11, .soft = 90 };

pub const pads = [_]Pad{
    runway_pad,
    .{ .x = -400, .z = 450, .hx = 190, .hz = 62, .y = 11, .soft = 70 },
    .{ .x = 570, .z = 60, .hx = 84, .hz = 150, .y = 16, .soft = 90, .sx = -0.1 },
    .{ .x = 748, .z = 170, .hx = 52, .hz = 134, .y = 2.6, .soft = 34, .paved = 1 },
    .{ .x = -660, .z = -640, .hx = 80, .hz = 66, .y = 44, .soft = 52 },
    .{ .x = 250, .z = 470, .hx = 66, .hz = 54, .y = 14, .soft = 70 },
    .{ .x = -660, .z = 110, .hx = 56, .hz = 56, .y = 5, .soft = 60 },
    .{ .x = -300, .z = 20, .hx = 72, .hz = 62, .y = 34, .soft = 60 },
    .{ .x = 640, .z = -600, .hx = 40, .hz = 40, .y = 32, .soft = 56 },
};

const Basin = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, soft: f32 };

const basins = [_]Basin{
    .{ .x = 950, .z = 170, .hx = 144, .hz = 96, .y = -16, .soft = 130 },
    .{ .x = -850, .z = -960, .hx = 70, .hz = 10, .y = -18, .soft = 120 },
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
    const reach = @max(@abs(x), @abs(z));

    if (reach > 1500) return 900 - hypot(x, z);

    const wx = x + (fbm(x * 0.0042 + 3.1, z * 0.0042 + 9.7) - 0.47) * 210;
    const wz = z + (fbm(x * 0.0042 - 17.3, z * 0.0042 + 31.9) - 0.47) * 210;
    var d: f32 = -4000;

    for (lands) |b| d = smax(d, b.r - hypot(wx - b.x, wz - b.z), 130);

    for (bays) |b| d = smin(d, hypot(wx - b.x, wz - b.z) - b.r, 90);

    d += (fbm(x * 0.017 + 40, z * 0.017 - 12) - 0.47) * 58 * smooth(-400, -120, d);

    return d;
}

pub fn cliff(x: f32, z: f32) f32 {
    const n = fbm(x * 0.0036 + 57, z * 0.0036 - 38) - 0.47;
    var c = smooth(0.0, 0.14, n);

    c = @max(c, 1 - smooth(230, 400, hypot(x + 640, z + 680)));
    c = @max(c, 1 - smooth(150, 300, hypot(x - 660, z + 690)));
    c *= smooth(210, 380, hypot(x - 800, z - 150));
    c *= smooth(260, 420, hypot(x + 800, z - 40));
    c *= smooth(200, 340, hypot(x - 40, z - 900));

    return c;
}

fn shape(x: f32, z: f32) f32 {
    const d = inland(x, z);

    if (d <= 0) {
        const s = -d;
        const rugged = (fbm(x * 0.012 + 19, z * 0.012 + 77) - 0.47) * smooth(60, 260, s);
        const steep = if (s < 420) cliff(x, z) else 0;
        const gentle = -(1.6 * smooth(0, 30, s) + s * 0.055);
        const sheer = -(5 * smooth(0, 14, s) + s * 0.13);
        const shelf = lerp(gentle, sheer, steep);

        return sea_level + @max(shelf, -20 - 26 * smooth(180, 620, s)) + rugged * 13;
    }

    const steep = cliff(x, z);
    const beach = 0.3 * smooth(0, 6, d) + d * 0.052 + 2.4 * smooth(34, 92, d);
    const wall = (16 + 16 * (fbm(x * 0.009 + 8, z * 0.009 + 3))) * (0.55 * smooth(1, 17, d) + 0.45 * smooth(20, 74, d));
    const plain = @min(beach, 6 + 0.012 * d);
    const roll = (fbm(x * 0.0055 + 22, z * 0.0055 - 61) - 0.40) * 34 * smooth(50, 260, d);
    const lumps = (fbm(x * 0.03 + 7, z * 0.03 + 91) - 0.47) * 5.5 * smooth(20, 90, d);
    var h = sea_level + lerp(plain, @max(plain, wall), steep) + @max(roll, -2) + lumps;

    for (peaks) |p| {
        const q = hypot(x - p.x, z - p.z) / p.r;

        if (q >= 1) continue;

        const warp = fbm(x * 0.011 + p.x, z * 0.011 - p.z);
        const crest = 1 - @abs(2 * fbm(x * 0.0085 + 13 + p.h, z * 0.0085 + 5) - 0.94) * 1.5;
        const dome = 1 - smooth(0, 1, q);

        h += p.h * dome * (0.52 + 0.34 * crest + 0.30 * warp) * smooth(10, 160, d);
    }

    return h;
}

fn boxGap(x: f32, z: f32, cx: f32, cz: f32, hx: f32, hz: f32) f32 {
    return hypot(@max(@abs(x - cx) - hx, 0), @max(@abs(z - cz) - hz, 0));
}

fn padAt(p: Pad, x: f32, z: f32) f32 {
    return p.y + std.math.clamp(x - p.x, -p.hx, p.hx) * p.sx + std.math.clamp(z - p.z, -p.hz, p.hz) * p.sz;
}

pub fn padMask(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (pads) |p| {
        const gap = boxGap(x, z, p.x, p.z, p.hx, p.hz);

        if (gap > 34) continue;

        const ragged = (fbm(x * 0.045 + 3, z * 0.045 + 8) - 0.35) * 46;

        m = @max(m, 1 - smooth(0, 12, gap - @max(ragged, 0)));
    }

    return m;
}

pub fn airside(x: f32, z: f32) f32 {
    const gap = @min(boxGap(x, z, -430, 560, 400, 70), boxGap(x, z, -400, 450, 196, 66));

    if (gap > 26) return 0;

    return 1 - smooth(0, 26, gap + (fbm(x * 0.05 + 9, z * 0.05 + 2) - 0.47) * 40);
}

pub const aprons = [_][4]f32{ .{ -404, 455, 187, 31 }, .{ -560, 512, 10, 28 }, .{ -250, 512, 10, 28 } };

pub fn paved(x: f32, z: f32) f32 {
    var m: f32 = 0;

    for (aprons) |a| m = @max(m, 1 - smooth(-0.3, 0.5, boxGap(x, z, a[0], a[1], a[2], a[3])));

    for (pads) |p| {
        if (p.paved > 0) m = @max(m, p.paved * (1 - smooth(0, 3, boxGap(x, z, p.x, p.z, p.hx, p.hz))));
    }

    return m;
}

pub fn graded(x: f32, z: f32) f32 {
    var h = shape(x, z);

    for (pads) |p| {
        const gap = boxGap(x, z, p.x, p.z, p.hx, p.hz);

        if (gap < p.soft) h = lerp(h, padAt(p, x, z), 1 - smooth(0, p.soft, gap));
    }

    return h;
}

fn runwayGap(x: f32, z: f32) f32 {
    return boxGap(x, z, runway_pad.x, runway_pad.z, runway_pad.hx, runway_pad.hz);
}

fn padLevel(x: f32, z: f32) ?f32 {
    for (pads) |p| {
        if (@abs(x - p.x) <= p.hx and @abs(z - p.z) <= p.hz) return padAt(p, x, z);
    }

    return null;
}

const Cut = struct { gap: f32, wide: f32, y: f32 };

fn inletAt(x: f32, z: f32) Cut {
    var best: Cut = .{ .gap = 1000, .wide = 1, .y = 0 };

    if (@abs(x - 90) > 260 or z < 300 or z > 1100) return best;

    const wx = x + (fbm(x * 0.012 + 5, z * 0.012 + 44) - 0.47) * 46;

    for (look.inlet[1..], look.inlet[0 .. look.inlet.len - 1]) |b, a| {
        const dx = b[0] - a[0];
        const dz = b[1] - a[1];
        const t = std.math.clamp(((wx - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1);
        const wide = lerp(a[2], b[2], t);
        const gap = hypot(a[0] + dx * t - wx, a[1] + dz * t - z) - wide;

        if (gap < best.gap) best = .{ .gap = gap, .wide = wide, .y = lerp(a[3], b[3], t) };
    }

    return best;
}

pub fn shoreward(x: f32, z: f32) f32 {
    return @min(inland(x, z), inletAt(x, z).gap * 1.6 + 40);
}

fn seaward(x: f32, z: f32) ?[2]f32 {
    if (x < -330 or x > 100 or z < 440 or z > 900) return null;

    const gap = boxGap(x, z, -430, 500, 372, 86);

    if (gap <= 0) return null;

    const weight = smooth(-330, -230, x) * (1 - smooth(64, 100, x)) * smooth(440, 520, z);

    return .{ weight, 11.2 - gap * 0.118 - 0.9 * (fbm(x * 0.03 + 7, z * 0.03 + 91) - 0.47) * smooth(4, 30, gap) };
}

fn sculpt(x: f32, z: f32) f32 {
    var h = graded(x, z);

    if (seaward(x, z)) |s| h = lerp(h, @min(h, s[1]), s[0]);

    const cut = inletAt(x, z);

    if (cut.gap < 60) {
        const bank = if (cut.gap < 0) cut.y * smooth(0, 0.7, -cut.gap / cut.wide) + 0.2 else 0.2 + cut.gap * 0.09 + 26 * smooth(8, 60, cut.gap);

        h = @min(h, bank);
    }

    if (roads.bed(x, z)) |r| {
        h = lerp(h, r.y, r.weight * smooth(0, 10, runwayGap(x, z)));
    }

    for (basins) |b| {
        const gap = boxGap(x, z, b.x, b.z, b.hx, b.hz);

        if (gap < b.soft) h = @min(h, lerp(b.y, 9, @min(1, gap / b.soft)) + (fbm(x * 0.02, z * 0.02) - 0.47) * 6);
    }

    const quay = boxGap(x, z, 748, 170, 52, 134);

    if (quay == 0) h = 2.6;

    return h;
}

fn lay() void {
    roads.prepare(graded, padLevel);
}

const field_map = @import("battle_ground.zig").Field(sculpt, lay);

pub const prepare = field_map.prepare;
pub const height = field_map.height;
pub const fingerprint = field_map.fingerprint;

pub fn offshore(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < sea_level) return @min(1200, 0.01 + (sea_level - h) * 6);

    return -(h - sea_level) * 4 - 0.01;
}

pub fn jungle(x: f32, z: f32) f32 {
    const h = height(x, z);
    const n = fbm(x * 0.0052 + 31, z * 0.0052 + 63) - 0.47;
    const inner = smooth(40, 330, shoreward(x, z) + n * 330);
    const arid = 1 - smooth(0, 200, boxGap(x, z, -430, 530, 300, 60));
    const sunny = 1 - smooth(20, 170, boxGap(x, z, 620, 90, 90, 140));

    return inner * (1 - 0.85 * arid) * (1 - 0.8 * sunny) * smooth(2, 9, h);
}

const scars = [_][4]f32{
    .{ 398, -566, 44, 17 },
    .{ 442, -521, 17, 33 },
    .{ 402, -120, 26, 13 },
    .{ 372, -196, 21, 12 },
    .{ -281, 718, 9, 13 },
    .{ -281, 725, 10, 12 },
    .{ -282, 736, 11, 11 },
    .{ -286, 750, 11, 13 },
    .{ -296, 772, 10, 16 },
};

pub fn scar(x: f32, z: f32) f32 {
    var most: f32 = 0;

    for (scars) |s| {
        const out = std.math.hypot((x - s[0]) / s[2], (z - s[1]) / s[3]);

        if (out < 1.7) most = @max(most, 1 - smooth(0.82, 1.02, out + (fbm(x * 0.09 + 3, z * 0.09 + 27) - 0.47) * 0.9));
    }

    return most;
}

pub fn forest(x: f32, z: f32) f32 {
    const h = height(x, z);

    if (h < 5 or h > 190 or scar(x, z) > 0.35) return 0;

    const n = fbm(x * 0.0066 + 88, z * 0.0066 + 19) - 0.47;
    const open = smooth(0, 14, roads.distance(x, z) - 6);

    return smooth(0.31, 0.55, jungle(x, z) + n * 0.8 + 0.14 * smooth(34, 80, h)) * smooth(23, 43, h + n * 30) * (1 - padMask(x, z)) * open * (1 - field(x, z).on);
}

pub const Field = struct { on: f32, color: [3]f32 };

pub fn field(x: f32, z: f32) Field {
    for (look.plots) |p| {
        const gap = boxGap(x, z, p.x, p.z, p.hx, p.hz);

        if (gap >= 3) continue;

        const row = 0.94 + 0.06 * @sin(x * 2.1);

        return .{ .on = 1 - smooth(0, 3, gap), .color = .{ p.color[0] * row, p.color[1] * row, p.color[2] * row } };
    }

    return .{ .on = 0, .color = .{ 0, 0, 0 } };
}
