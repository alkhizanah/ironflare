const std = @import("std");
const shared = @import("shared");
const k = @import("craft.zig");
const house = @import("fjordcraft.zig");

const Vec3 = k.Vec3;
const Tone = k.Tone;
const Set = k.Set;
const v = k.v;
const num = k.num;
const hash = k.hash;
const dim = k.dim;
const blend = k.blend;
const parts = shared.maps.battle_parts;
const ledger = shared.maps.battle_fjord_ledger;
const timber = ledger.timber;

const snow: Tone = .{ 224, 232, 243 };
const iron: Tone = .{ 44, 45, 48 };
const steel: Tone = .{ 104, 108, 112 };
const hemp: Tone = .{ 158, 136, 102 };
const wood: Tone = .{ 128, 112, 94 };

const up = v(0, 1, 0);

pub fn fence(a: Vec3, b: Vec3) void {
    const salt = house.saltOf(a.x, a.z);
    const pole: Tone = .{ 124, 116, 106 };
    const along = b.sub(a);

    k.base = .{};
    k.layer = k.detail;

    if (k.fast) {
        for ([_]f32{ 0.45, 0.9 }) |h| k.beam(a.add(v(0, h, 0)), b.add(v(0, h, 0)), up, .{ .w = 0.05, .h = 0.16 }, pole);

        return;
    }

    const flat = v(along.x, 0, along.z).normalize();
    const side = v(-flat.z, 0, flat.x);

    for ([_]f32{ -0.07, 0.07 }) |o| {
        const at = a.add(side.scale(o));

        k.round(at.add(v(0, -0.3, 0)), at.add(v(0.04 * (hash(salt, 3) - 0.5), 1.42 + 0.12 * hash(salt, 5), 0)), 0.034, 0.026, .{ .sides = 8, .lump = 0.16, .salt = salt, .caps = wood, .fade = 0.3 }, pole);
    }

    for (0..8) |i| {
        const id = salt + i * 13;
        const s = (num(i) + 0.4 * hash(id, 7)) / 8;
        const foot = a.add(along.scale(s - 0.62)).add(v(0, 0.0 + 0.08 * hash(id, 9), 0));
        const head = a.add(along.scale(s + 0.66)).add(v(0, 1.16 + 0.14 * hash(id, 11), 0)).add(side.scale(0.03 * (hash(id, 13) - 0.5)));

        k.round(foot, head, 0.036, 0.022, .{ .sides = 7, .step = 0.4, .lump = 0.18, .salt = id, .caps = .{ 170, 146, 112 }, .fade = 0.34 }, dim(pole, 0.82 + 0.3 * hash(id, 15)));

    }

    if (!k.coarse) {
        k.layer = k.cloth;

        for ([_]f32{ 0.34, 0.68, 1.02 }) |h| k.coil(a.add(v(0, h, 0)), v(0, 1, 0).add(flat.scale(0.3)), 0.108, 0.009, 3, hemp);

        k.layer = k.detail;
    }

    k.layer = k.plaster;
    k.base = facing(a.lerp(b, 0.5), flat);
    k.pillow(v(0, -0.06, 0), .{ .w = 0.7, .d = along.length() * 0.96, .h = 0.22 + 0.2 * hash(salt, 17), .salt = salt, .rows = 10, .cols = 22, .edge = 2.2, .ragged = 0.2 });
}

fn facing(o: Vec3, ahead: Vec3) Set {
    return .{ .o = o, .x = v(ahead.z, 0, -ahead.x), .z = ahead };
}

const Rib = struct {
    wide: f32,
    high: f32,
    deep: f32,
    pitch: f32,
    rows: usize,
    cols: usize,
    c: Tone,
    seed: f32,

    pub fn at(q: Rib, i: usize, j: usize) k.Knot {
        const x = -q.wide / 2 + q.wide * num(j) / num(q.cols - 1);
        const y = q.high * num(i) / num(q.rows - 1);
        const p = @mod(x / q.pitch + 0.25, 1);
        const ramp = std.math.clamp(if (p < 0.5) p * 8 - 0.5 else 4.5 - (p - 0.5) * 8, 0, 1);
        const dent = 0.02 * @max(0, k.rough(v(x * 0.8 + q.seed, y * 0.9, q.seed)) - 0.25);
        const drip = k.noise(v(x * 9 + q.seed, y * 0.7, 2));
        const worn = @max(0, k.rough(v(x * 2.3 + q.seed, y * 1.4, 5)) - 0.22 + 0.4 * @max(0, 0.35 - y));

        return .{ .p = v(x, y, (ramp - 1) * q.deep - dent), .c = blend(dim(q.c, (0.84 + 0.16 * ramp) * (0.95 + 0.09 * drip)), .{ 116, 70, 46 }, worn * 1.6) };
    }
};

fn ribbed(wide: f32, high: f32, c: Tone, seed: f32) void {
    const pitch: f32 = 0.276;
    const rows: usize = if (k.coarse) 3 else 9;
    const cols = k.count(wide / pitch * if (k.coarse) @as(f32, 4) else 8) + 1;

    k.weave(rows, cols, v(0, 0, 1), Rib{ .wide = wide, .high = high, .deep = 0.036, .pitch = pitch, .rows = rows, .cols = cols, .c = c, .seed = seed });
}

pub fn container(f: parts.Frame, tone: Tone, top: bool) void {
    const w: f32 = 2.44;
    const h: f32 = 2.6;
    const l: f32 = 6.06;
    const home = house.setOf(f);
    const salt = house.saltOf(f.x, f.z + f.y * 3);
    const edge = dim(tone, 0.86);

    k.base = home;

    if (k.fast) {
        k.layer = k.corrugated;
        k.bar(.{ -w / 2, 0, -l / 2 }, .{ w / 2, h, l / 2 }, .{ .w = 0, .h = 0 }, tone);

        if (top) {
            k.layer = k.plaster;
            k.bar(.{ -w / 2, h, -l / 2 }, .{ w / 2, h + 0.14, l / 2 }, .{ .w = 0, .h = 0 }, snow);
        }

        return;
    }

    k.layer = k.metal;

    for ([_]f32{ -1, 1 }) |x| {
        for ([_]f32{ -1, 1 }) |z| {
            k.bar(.{ x * w / 2 - 0.075 - 0.075 * x, 0.1, z * l / 2 - 0.075 - 0.075 * z }, .{ x * w / 2 + 0.075 - 0.075 * x, h - 0.1, z * l / 2 + 0.075 - 0.075 * z }, .{ .w = 0, .h = 0, .bevel = 0.014, .salt = salt }, edge);

            for ([_]f32{ 0, h - 0.118 }) |y| k.bar(.{ x * w / 2 - 0.09 - 0.086 * x, y, z * l / 2 - 0.09 - 0.086 * z }, .{ x * w / 2 + 0.09 - 0.086 * x, y + 0.118, z * l / 2 + 0.09 - 0.086 * z }, .{ .w = 0, .h = 0, .bevel = 0.012, .salt = salt }, dim(edge, 0.7));
        }

        for ([_]f32{ 0.06, h - 0.06 }) |y| {
            k.beam(v(x * (w / 2 - 0.04), y, -l / 2), v(x * (w / 2 - 0.04), y, l / 2), up, .{ .w = 0.07, .h = 0.1, .bevel = 0.01, .salt = salt }, edge);
            k.beam(v(-w / 2, y, x * (l / 2 - 0.04)), v(w / 2, y, x * (l / 2 - 0.04)), up, .{ .w = 0.07, .h = 0.1, .bevel = 0.01, .salt = salt }, edge);
        }
    }

    for ([_]f32{ 1, 3 }, 0..) |q, i| {
        k.base = home.yawed(q * std.math.pi / 2.0).moved(0, 0.08, w / 2 - 0.012);
        ribbed(l - 0.24, h - 0.16, tone, num(salt % 173) + num(i) * 31);
    }

    k.base = home.yawed(std.math.pi).moved(0, 0.08, l / 2 - 0.012);
    ribbed(w - 0.24, h - 0.16, tone, num(salt % 179) + 9);
    k.base = home.moved(0, 0, l / 2);

    for ([_]f32{ -1, 1 }) |s| {
        const wide = w / 2 - 0.16;

        k.bar(.{ @min(s * 0.012, s * wide), 0.13, -0.05 }, .{ @max(s * 0.012, s * wide), h - 0.13, -0.018 }, .{ .w = 0, .h = 0, .bevel = 0.01, .salt = salt }, dim(tone, 0.95));

        for ([_]f32{ 0.5, 1.1, 1.75 }) |y| k.bar(.{ @min(s * 0.09, s * (wide - 0.08)), y, -0.018 }, .{ @max(s * 0.09, s * (wide - 0.08)), y + 0.32, 0.0 }, .{ .w = 0, .h = 0, .bevel = 0.012, .salt = salt }, tone);

        for ([_]f32{ 0.22, 0.74 }) |t| {
            const x = s * wide * t;

            k.round(v(x, 0.06, 0.032), v(x, h - 0.06, 0.032), 0.017, 0.017, .{ .sides = 9, .step = 0.6 }, .{ 128, 128, 126 });

            for ([_]f32{ 0.12, 0.8, 1.7, h - 0.12 }) |y| k.bar(.{ x - 0.04, y - 0.03, -0.01 }, .{ x + 0.04, y + 0.03, 0.055 }, .{ .w = 0, .h = 0, .bevel = 0.008 }, edge);

            k.beam(v(x, 1.12, 0.055), v(x + s * 0.34, 1.06, 0.055), up, .{ .w = 0.014, .h = 0.035, .bevel = 0.004 }, .{ 128, 128, 126 });
        }

        for ([_]f32{ 0.4, 0.95, 1.6, 2.2 }) |y| k.round(v(s * (wide + 0.02), y - 0.06, 0.012), v(s * (wide + 0.02), y + 0.06, 0.012), 0.022, 0.022, .{ .sides = 8, .caps = iron }, edge);
    }

    k.base = home;
    k.layer = k.metal;
    k.flat(.{ v(-w / 2 + 0.05, h - 0.03, -l / 2 + 0.05), v(w / 2 - 0.05, h - 0.03, -l / 2 + 0.05), v(w / 2 - 0.05, h - 0.03, l / 2 - 0.05), v(-w / 2 + 0.05, h - 0.03, l / 2 - 0.05) }, up, dim(tone, 0.8));

    if (!top) return;

    k.layer = k.plaster;
    k.pillow(v(0, h - 0.035, 0), .{ .w = w * 1.02, .d = l * 1.01, .h = 0.22 + 0.1 * hash(salt, 3), .salt = salt, .rows = 26, .cols = 54, .edge = 9, .ragged = 0.02 });
    icicles(v(w / 2 + 0.01, h - 0.02, -l / 2), v(w / 2 + 0.01, h - 0.02, l / 2), salt, 26);
}

pub fn icicles(a: Vec3, b: Vec3, salt: usize, n: usize) void {
    k.layer = k.plaster;

    for (0..n) |i| {
        if (hash(salt + i, 21) < 0.45) continue;

        const long = 0.05 + 0.36 * hash(salt + i, 23) * hash(salt + i, 25);

        k.icicle(a.lerp(b, (num(i) + hash(salt + i, 27)) / num(n)), long, 0.01 + long * 0.045, salt + i);
    }
}

pub fn lumber(f: parts.Frame, wide: f32, tall: f32, long: f32) void {
    const salt = house.saltOf(f.x, f.z);
    const pine: Tone = .{ 184, 146, 98 };

    k.base = house.setOf(f);
    k.layer = k.detail;

    if (k.fast) {
        k.bar(.{ -wide / 2, 0, -long / 2 }, .{ wide / 2, tall, long / 2 }, .{ .w = 0, .h = 0 }, pine);
        k.layer = k.plaster;
        k.bar(.{ -wide / 2, tall, -long / 2 }, .{ wide / 2, tall + 0.14, long / 2 }, .{ .w = 0, .h = 0 }, snow);

        return;
    }

    for ([_]f32{ -0.36, 0, 0.36 }) |t| k.bar(.{ -wide / 2, 0, long * t - 0.05 }, .{ wide / 2, 0.1, long * t + 0.05 }, .{ .w = 0, .h = 0, .bevel = 0.008 }, timber.tar);

    const layers = k.count((tall - 0.1) / 0.062);
    const cols = k.count(wide / 0.185);

    for (0..layers) |i| {
        const y = 0.1 + (tall - 0.1) * (num(i) + 0.5) / num(layers);
        const lath = i % 5 == 4;

        for (0..cols) |j| {
            const id = salt + i * 53 + j;
            const deep = i > 1 and i + 2 < layers and j > 0 and j + 1 < cols;

            if (deep) continue;

            const x = -wide / 2 + wide * (num(j) + 0.5) / num(cols);
            const slip = 0.05 * (hash(id, 31) - 0.5);

            k.beam(v(x, y, -long / 2 + slip), v(x, y, long / 2 + slip * 1.4), up, .{ .w = wide / num(cols) - 0.008, .h = (tall - 0.1) / num(layers) - if (lath) @as(f32, 0.026) else 0.006, .bevel = 0.005, .step = 1.4, .wander = 0.002, .salt = id, .fade = 0.2 }, blend(pine, .{ 206, 176, 128 }, hash(id, 33)));
        }

        if (deepEnds(i, layers)) for (1..cols - 1) |j| {
            const id = salt + i * 53 + j;
            const x = -wide / 2 + wide * (num(j) + 0.5) / num(cols);

            for ([_]f32{ -1, 1 }) |e| k.bar(.{ x - wide / num(cols) / 2 + 0.004, y - 0.027, @min(e * long / 2, e * (long / 2 - 0.3)) + 0.03 * (hash(id, 35) - 0.5) }, .{ x + wide / num(cols) / 2 - 0.004, y + 0.027, @max(e * long / 2, e * (long / 2 - 0.3)) + 0.03 * (hash(id, 35) - 0.5) }, .{ .w = 0, .h = 0, .bevel = 0.004, .step = 2, .salt = id, .fade = 0.24 }, blend(.{ 196, 156, 104 }, .{ 216, 186, 138 }, hash(id, 37)));
        };
    }

    k.layer = k.metal;

    for ([_]f32{ -0.3, 0.3 }) |t| {
        for ([_]f32{ -1, 1 }) |s| k.bar(.{ s * wide / 2 - 0.004, 0.08, long * t - 0.016 }, .{ s * wide / 2 + 0.004, tall + 0.004, long * t + 0.016 }, .{ .w = 0, .h = 0, .bevel = 0.001 }, iron);

        k.bar(.{ -wide / 2, tall, long * t - 0.016 }, .{ wide / 2, tall + 0.006, long * t + 0.016 }, .{ .w = 0, .h = 0, .bevel = 0.001 }, iron);
    }

    k.layer = k.plaster;
    k.pillow(v(0, tall - 0.01, 0), .{ .w = wide * 1.03, .d = long * 1.01, .h = 0.24, .salt = salt, .rows = 22, .cols = 44, .edge = 7, .ragged = 0.04 });
}

fn deepEnds(i: usize, layers: usize) bool {
    return i > 1 and i + 2 < layers;
}

const Vault = struct {
    r: f32,
    long: f32,
    rows: usize,
    cols: usize,
    c: Tone,
    seed: f32,

    pub fn at(q: Vault, i: usize, j: usize) k.Knot {
        const a = std.math.pi * num(j) / num(q.cols - 1);
        const z = -q.long / 2 + q.long * num(i) / num(q.rows - 1);
        const wave = @sin(z / 0.2 * std.math.tau);
        const seam: f32 = if (@mod(z + 0.02, 1.6) < 0.1) 0.012 else 0;
        const r = q.r + 0.02 * wave + seam + 0.02 * k.noise(v(a * 3, z * 0.6, q.seed));
        const rusty = @max(0, k.rough(v(a * 4 + q.seed, z * 1.1, 3)) - 0.18) * 1.5;
        const damp = std.math.clamp(1 - @sin(a) * 2.4, 0, 1);

        return .{ .p = v(@cos(a) * r, @sin(a) * r, z), .c = blend(dim(q.c, (0.88 + 0.12 * wave) * (1 - 0.3 * damp) * (0.94 + 0.12 * k.noise(v(a * 9, z * 0.5, q.seed)))), .{ 112, 72, 50 }, rusty) };
    }
};

const Lid = struct {
    r: f32,
    long: f32,
    rows: usize,
    cols: usize,
    seed: f32,

    pub fn at(q: Lid, i: usize, j: usize) k.Knot {
        const t = num(j) / num(q.cols - 1) * 2 - 1;
        const s = num(i) / num(q.rows - 1) * 2 - 1;
        const z = s * (q.long / 2 + 0.06);
        const reach = 0.86 * (1 + 0.14 * k.noise(v(z * 0.8 + q.seed, @as(f32, if (t < 0) 1 else 6), 2)));
        const a = std.math.pi / 2.0 + t * reach;
        const full = std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(t), 7)) * @max(0, 1 - std.math.pow(f32, @abs(s), 26)), 0.45);
        const r = q.r + 0.0 + 0.36 * full * (1 + 0.24 * k.noise(v(a * 2 + q.seed, z * 0.6, 1)) - 0.3 * @abs(t));

        return .{ .p = v(@cos(a) * r, @sin(a) * r, z), .c = blend(.{ 182, 201, 226 }, snow, full * 1.1) };
    }
};

pub fn arch(f: parts.Frame, wide: f32, long: f32, tone: Tone) void {
    const r = wide / 2;
    const home = house.setOf(f);
    const salt = house.saltOf(f.x, f.z);
    const rows: usize = if (k.fast) 2 else if (k.coarse) k.count(long / 0.1) + 1 else k.count(long / 0.05) + 1;
    const cols: usize = if (k.fast) 9 else if (k.coarse) 19 else 37;

    k.base = home;
    k.layer = k.metal;
    k.weave(rows, cols, up, Vault{ .r = r, .long = long, .rows = rows, .cols = cols, .c = tone, .seed = num(salt % 311) });
    k.layer = k.plaster;

    const lid_rows: usize = if (k.fast) 4 else k.mesh(90);
    const lid_cols: usize = if (k.fast) 5 else k.mesh(34);

    k.weave(lid_rows, lid_cols, up, Lid{ .r = r, .long = long, .rows = lid_rows, .cols = lid_cols, .seed = num(salt % 97) });

    for ([_]f32{ 0, 1 }) |e| {
        k.base = home.yawed(e * std.math.pi).moved(0, 0, long / 2 - 0.12);
        k.layer = k.detail;

        const n: usize = if (k.fast) 8 else k.count(wide / 0.19);

        for (0..n) |i| {
            const x = -r + wide * (num(i) + 0.5) / num(n);
            const h = @sqrt(@max(0.01, r * r - x * x)) - 0.03;
            const low: f32 = if (e == 0 and @abs(x) < 1.4) 2.6 else 0;

            if (h > low) k.beam(v(x, low, 0), v(x, h, 0), v(0, 0, 1), .{ .w = wide / num(n) - 0.006, .h = 0.05, .bevel = 0.006, .step = 0.8, .salt = salt + i, .fade = 0.2 }, dim(tone, 0.72 + 0.12 * hash(salt + i, 41)));
        }

        if (k.fast) {
            if (e == 0) k.bar(.{ -1.4, 0, -0.02 }, .{ 1.4, 2.6, 0.04 }, .{ .w = 0, .h = 0 }, timber.signal);

            continue;
        }

        k.layer = k.metal;

        const ribs: usize = 28;

        for (0..ribs) |i| {
            const a = std.math.pi * num(i) / num(ribs);
            const b = std.math.pi * num(i + 1) / num(ribs);

            k.beam(v(@cos(a) * r, @sin(a) * r, 0.12), v(@cos(b) * r, @sin(b) * r, 0.12), v(0, 0, 1), .{ .w = 0.08, .h = 0.09, .bevel = 0.01, .ends = false }, steel);
        }

        if (e == 1) continue;

        k.layer = k.detail;

        for ([_]f32{ -1, 1 }) |s| {
            for (0..7) |i| {
                const x = s * 1.38 * (num(i) + 0.5) / 7;

                k.beam(v(x, 0.05, -0.01), v(x, 2.56, -0.01), v(0, 0, 1), .{ .w = 0.188, .h = 0.045, .bevel = 0.007, .step = 0.6, .salt = salt + i }, dim(timber.signal, 0.84 + 0.2 * hash(salt + i, 43)));
            }

            for ([_]f32{ 0.35, 1.3, 2.3 }) |y| k.beam(v(s * 0.03, y, 0.03), v(s * 1.34, y, 0.03), up, .{ .w = 0.035, .h = 0.15, .bevel = 0.008 }, dim(timber.signal, 0.8));

            k.beam(v(s * 0.05, 0.45, 0.032), v(s * 1.32, 1.24, 0.032), up, .{ .w = 0.03, .h = 0.13, .bevel = 0.008 }, dim(timber.signal, 0.76));
            k.beam(v(s * 1.46, 0, 0.02), v(s * 1.46, 2.7, 0.02), v(0, 0, 1), .{ .w = 0.12, .h = 0.09, .bevel = 0.01 }, timber.white);
        }

        k.beam(v(-1.52, 2.68, 0.02), v(1.52, 2.68, 0.02), up, .{ .w = 0.1, .h = 0.14, .bevel = 0.01 }, timber.white);

        for ([_]f32{ -2.6, 2.6 }) |x| house.proudWindow(.{ .at = x, .half = 0.5, .low = 1.1, .high = 2, .kind = .window }, timber.white, .{ 56, 78, 100 }, salt, 0.09);

        k.layer = k.metal;
        k.round(v(0.6, r - 0.4, -2), v(0.6, r + 1.1, -2), 0.13, 0.13, .{ .sides = 14, .step = 0.3 }, .{ 88, 84, 82 });
        k.round(v(0.6, r + 1.18, -2), v(0.6, r + 1.3, -2), 0.22, 0.02, .{ .sides = 14, .step = 0.1 }, .{ 88, 84, 82 });
    }
}

fn truss(a: Vec3, b: Vec3, wide: Vec3, tall: Vec3, taper: f32, bays: usize, thick: f32, c: Tone) void {
    const at = struct {
        fn at(p: Vec3, q: Vec3, w: Vec3, t: Vec3, end: f32, s: f32, x: f32, y: f32) Vec3 {
            const shrink = 1 + (end - 1) * s;

            return p.lerp(q, s).add(w.scale(x * shrink)).add(t.scale(y * shrink));
        }
    }.at;
    const ways = [4][2]f32{ .{ -0.5, -0.5 }, .{ 0.5, -0.5 }, .{ 0.5, 0.5 }, .{ -0.5, 0.5 } };

    for (ways) |w| k.beam(at(a, b, wide, tall, taper, 0, w[0], w[1]), at(a, b, wide, tall, taper, 1, w[0], w[1]), tall, .{ .w = thick * 1.5, .h = thick * 1.5, .bevel = 0.012, .step = 1.2, .fade = 0.16 }, c);

    for (0..bays) |i| {
        const s = num(i) / num(bays);
        const e = num(i + 1) / num(bays);

        for (0..4) |j| {
            const p = ways[j];
            const q = ways[(j + 1) % 4];
            const flip = (i + j) % 2 == 0;
            const from = at(a, b, wide, tall, taper, s, p[0], p[1]);
            const to = at(a, b, wide, tall, taper, e, q[0], q[1]);
            const from2 = at(a, b, wide, tall, taper, s, q[0], q[1]);
            const to2 = at(a, b, wide, tall, taper, e, p[0], p[1]);

            k.round(if (flip) from else from2, if (flip) to else to2, thick * 0.5, thick * 0.5, .{ .sides = 7, .step = 1.5, .salt = i * 4 + j }, c);
            k.round(from, from2, thick * 0.42, thick * 0.42, .{ .sides = 6, .step = 1.5, .salt = i }, c);
        }
    }
}

pub fn railing(points: []const Vec3, high: f32, c: Tone) void {
    for (points[1..], points[0 .. points.len - 1]) |b, a| {
        const n = k.count(b.sub(a).length() / 1.1);

        for (0..n + 1) |i| {
            const p = a.lerp(b, num(i) / num(n));

            k.round(p, p.add(v(0, high, 0)), 0.02, 0.02, .{ .sides = 8, .step = 1 }, c);
        }

        for ([_]f32{ 0.5, 1 }) |t| k.round(a.add(v(0, high * t, 0)), b.add(v(0, high * t, 0)), 0.02, 0.02, .{ .sides = 8, .step = 1 }, c);

        k.beam(a.add(v(0, 0.06, 0)), b.add(v(0, 0.06, 0)), up, .{ .w = 0.012, .h = 0.12, .bevel = 0.002 }, c);
    }
}

pub fn crane(at: Vec3, tone: Tone) void {
    const home = Set{ .o = at };
    const deep = dim(tone, 0.8);

    k.base = home;
    k.layer = k.metal;

    if (k.fast) {
        for ([_]f32{ -6.6, 6.6 }) |x| for ([_]f32{ -4.5, 4.5 }) |z| k.bar(.{ x - 0.42, 0, z - 0.42 }, .{ x + 0.42, 7.2, z + 0.42 }, .{ .w = 0, .h = 0 }, tone);
        for ([_]f32{ -4.5, 4.5 }) |z| k.bar(.{ -7.1, 7.2, z - 0.5 }, .{ 7.1, 8.3, z + 0.5 }, .{ .w = 0, .h = 0 }, tone);

        k.bar(.{ -2.6, 7.3, -4.1 }, .{ 2.6, 8.9, 4.1 }, .{ .w = 0, .h = 0 }, tone);
        k.layer = k.corrugated;
        k.bar(.{ -1.6, 9.4, -1.9 }, .{ 5.4, 13, 1.9 }, .{ .w = 0, .h = 0 }, tone);
        k.layer = k.metal;

        for ([_]f32{ -0.9, 0.9 }) |s| {
            k.round(v(-1.4, 11, s), v(-25, 25.6, s * 0.3), 0.22, 0.18, .{}, tone);
            k.round(v(2.2, 13, s), v(0.4, 20.4, s * 0.4), 0.17, 0.17, .{}, tone);
        }

        return;
    }

    for ([_]f32{ -6.6, 6.6 }) |x| {
        for ([_]f32{ -4.5, 4.5 }) |z| {
            k.beam(v(x, 1.0, z), v(x, 7.3, z), v(0, 0, 1), .{ .w = 0.7, .h = 0.78, .bevel = 0.05, .step = 1, .wander = 0, .fade = 0.1 }, tone);

            for ([_]f32{ 1.2, 3.2, 5.2, 7.1 }) |y| k.bar(.{ x - 0.4, y, z - 0.44 }, .{ x + 0.4, y + 0.07, z + 0.44 }, .{ .w = 0, .h = 0, .bevel = 0.01 }, deep);

            k.bar(.{ x - 0.3, 0.42, z - 1.1 }, .{ x + 0.3, 1.02, z + 1.1 }, .{ .w = 0, .h = 0, .bevel = 0.05 }, deep);

            for ([_]f32{ -0.7, 0.7 }) |o| {
                k.round(v(x - 0.12, 0.3, z + o), v(x + 0.12, 0.3, z + o), 0.3, 0.3, .{ .sides = 26, .caps = steel }, steel);
                k.round(v(x - 0.36, 0.34, z + o), v(x + 0.36, 0.34, z + o), 0.09, 0.09, .{ .sides = 12, .caps = iron }, iron);
            }
        }

        k.beam(v(x, 7.75, -4.9), v(x, 7.75, 4.9), up, .{ .w = 0.62, .h = 0.9, .bevel = 0.04, .step = 1 }, tone);
        k.round(v(x, 1.5, -4.2), v(x, 6.9, 4.2), 0.1, 0.1, .{ .sides = 12, .step = 1 }, tone);
        k.round(v(x, 1.5, 4.2), v(x, 6.9, -4.2), 0.1, 0.1, .{ .sides = 12, .step = 1 }, tone);
    }

    for ([_]f32{ -4.5, 4.5 }) |z| {
        k.beam(v(-7.1, 7.75, z), v(7.1, 7.75, z), up, .{ .w = 0.8, .h = 1.1, .bevel = 0.05, .step = 1 }, tone);

        for (0..14) |i| k.bar(.{ -6.9 + 1.02 * num(i), 7.22, z - 0.43 }, .{ -6.86 + 1.02 * num(i), 8.28, z + 0.43 }, .{ .w = 0, .h = 0, .bevel = 0.006 }, deep);
    }

    k.bar(.{ -3.1, 8.22, -4.3 }, .{ 3.1, 8.36, 4.3 }, .{ .w = 0, .h = 0, .bevel = 0.02 }, deep);
    railing(&.{ v(-3, 8.36, -4.2), v(3, 8.36, -4.2), v(3, 8.36, 4.2), v(-3, 8.36, 4.2), v(-3, 8.36, -4.2) }, 1.05, .{ 188, 160, 60 });
    k.round(v(0, 8.3, 0), v(0, 9.3, 0), 1.5, 1.5, .{ .sides = 40, .step = 0.5 }, deep);
    k.round(v(0, 9.18, 0), v(0, 9.42, 0), 1.9, 1.9, .{ .sides = 44, .caps = deep }, steel);

    for (0..24) |i| {
        const a = std.math.tau * num(i) / 24;

        k.round(v(@cos(a) * 1.7, 9.4, @sin(a) * 1.7), v(@cos(a) * 1.7, 9.47, @sin(a) * 1.7), 0.045, 0.045, .{ .sides = 6, .caps = iron }, iron);
    }

    ladderway(v(6.6, 0.4, 5.05), 7.8);

    const cabin = home.moved(1.9, 9.42, 0);

    for (0..4) |i| {
        const end = i % 2 == 1;
        const wide: f32 = if (end) 3.76 else 7;

        k.layer = k.metal;
        k.base = cabin.yawed(num(i) * std.math.pi / 2).moved(0, 0, if (end) 3.5 else 1.9);
        ribbed(wide, 3.56, tone, num(i) * 17);

        for ([_]f32{ -1, 1 }) |s| k.bar(.{ s * wide / 2 - 0.07, 0, -0.04 }, .{ s * wide / 2 + 0.07, 3.6, 0.06 }, .{ .w = 0, .h = 0, .bevel = 0.012 }, deep);

        if (end) {
            for ([_]f32{ -0.9, 0.9 }) |x| louvre(x, 1.4, deep);
        } else for ([_]f32{ -2.2, 0.4 }) |x| louvre(x, 1.6, deep);
    }

    k.base = cabin;
    k.layer = k.metal;
    k.bar(.{ -3.62, 3.54, -2.02 }, .{ 3.62, 3.64, 2.02 }, .{ .w = 0, .h = 0, .bevel = 0.02 }, deep);
    k.layer = k.plaster;
    k.pillow(v(0, 3.62, 0), .{ .w = 7.3, .d = 4.1, .h = 0.34, .rows = 48, .cols = 30, .edge = 9, .ragged = 0.02 });
    icicles(v(-3.6, 3.55, 2.03), v(3.6, 3.55, 2.03), 5, 40);
    k.base = home.moved(-2.6, 9.7, 1.2);
    k.layer = k.metal;
    k.bar(.{ -0.95, -0.1, -0.95 }, .{ 0.95, 0.75, 0.95 }, .{ .w = 0, .h = 0, .bevel = 0.04 }, .{ 198, 192, 176 });
    k.bar(.{ -1.0, 2.2, -1.0 }, .{ 1.0, 2.36, 1.0 }, .{ .w = 0, .h = 0, .bevel = 0.04 }, .{ 198, 192, 176 });

    for ([_]f32{ -0.9, 0, 0.9 }) |x| {
        for ([_]f32{ -0.9, 0.9 }) |z| k.beam(v(x, 0.7, z), v(x, 2.25, z), v(0, 0, 1), .{ .w = 0.07, .h = 0.07, .bevel = 0.01 }, .{ 60, 62, 64 });
    }

    k.layer = k.glass;
    k.bar(.{ -0.88, 0.75, -0.88 }, .{ 0.88, 2.2, 0.88 }, .{ .w = 0, .h = 0, .bevel = 0.01 }, .{ 54, 72, 84 });
    k.layer = k.plaster;
    k.pillow(v(0, 2.35, 0), .{ .w = 2.0, .d = 2.0, .h = 0.2, .rows = 20, .cols = 20 });
    k.base = home;
    k.layer = k.metal;
    truss(v(-1.4, 11.1, 0), v(-25, 25.6, 0), v(0, 0, 1.9), v(0.75, 1.2, 0), 0.32, 15, 0.13, tone);

    for ([_]f32{ -0.8, 0.8 }) |s| {
        k.beam(v(2.4, 13, s * 1.5), v(0.4, 20.4, s * 0.5), v(0, 0, 1), .{ .w = 0.24, .h = 0.24, .bevel = 0.02, .step = 1 }, tone);
        k.beam(v(-1.2, 13, s * 1.5), v(0.4, 20.4, s * 0.5), v(0, 0, 1), .{ .w = 0.2, .h = 0.2, .bevel = 0.02, .step = 1 }, tone);
        k.round(v(0.4, 20.3, s * 0.4), v(-24.4, 25.9, s * 0.22), 0.028, 0.028, .{ .sides = 6, .step = 2, .sag = 0.2 }, iron);
        k.round(v(0.4, 20.3, s * 0.4), v(5, 13, s * 1.1), 0.04, 0.04, .{ .sides = 6, .step = 2 }, iron);
    }

    for (0..5) |i| {
        const t = (num(i) + 0.6) / 5.4;

        k.beam(v(1.8 - 1.4 * t, 13 + 7.4 * t, -1.15 + 0.7 * t), v(1.8 - 1.4 * t, 13 + 7.4 * t, 1.15 - 0.7 * t), up, .{ .w = 0.12, .h = 0.12, .bevel = 0.012 }, tone);
    }

    k.round(v(-24.9, 25.9, -0.24), v(-24.9, 25.9, 0.24), 0.5, 0.5, .{ .sides = 30, .caps = deep }, steel);
    k.round(v(0.4, 20.45, -0.6), v(0.4, 20.45, 0.6), 0.32, 0.32, .{ .sides = 24, .caps = deep }, steel);

    for ([_]f32{ -0.13, 0.13 }) |z| k.round(v(-25.3, 25.7, z), v(-25.3, 10.4, z), 0.02, 0.02, .{ .sides = 6, .step = 4 }, iron);

    k.bar(.{ -25.58, 9.5, -0.24 }, .{ -25.02, 10.5, 0.24 }, .{ .w = 0, .h = 0, .bevel = 0.05 }, .{ 188, 148, 46 });
    k.round(v(-25.3, 9.55, 0), v(-25.3, 9.1, 0), 0.06, 0.06, .{ .sides = 10 }, steel);

    var hook: [10]Vec3 = undefined;

    for (&hook, 0..) |*p, i| {
        const a = std.math.pi * (0.5 - 1.45 * num(i) / 9);

        p.* = v(-25.3 + @cos(a) * 0.26, 8.84 + @sin(a) * 0.26, 0);
    }

    k.cord(&hook, 0.06, 10, steel);
}

fn louvre(x: f32, y: f32, c: Tone) void {
    k.bar(.{ x - 0.55, y - 0.05, 0 }, .{ x + 0.55, y + 1.05, 0.05 }, .{ .w = 0, .h = 0, .bevel = 0.01 }, c);

    for (0..9) |i| k.beam(v(x - 0.48, y + 0.06 + 0.11 * num(i), 0.07), v(x + 0.48, y + 0.06 + 0.11 * num(i), 0.07), v(0, 1, 1).normalize(), .{ .w = 0.1, .h = 0.012, .bevel = 0.003 }, dim(c, 0.7));
}

pub fn ladderway(at: Vec3, tall: f32) void {
    for ([_]f32{ -0.24, 0.24 }) |o| k.round(at.add(v(o, 0, 0)), at.add(v(o, tall + 1, 0)), 0.024, 0.024, .{ .sides = 8, .step = 2 }, steel);
    for (0..k.count(tall / 0.3)) |i| k.round(at.add(v(-0.24, 0.3 * num(i) + 0.2, 0)), at.add(v(0.24, 0.3 * num(i) + 0.2, 0)), 0.014, 0.014, .{ .sides = 6, .step = 1 }, steel);

    if (k.coarse) return;

    for (0..k.count((tall - 2.4) / 0.8)) |i| {
        var hoop: [9]Vec3 = undefined;

        for (&hoop, 0..) |*p, j| {
            const a = std.math.pi * num(j) / 8;

            p.* = at.add(v(@cos(a) * 0.36, 2.4 + 0.8 * num(i), @sin(a) * 0.7));
        }

        k.cord(&hoop, 0.015, 5, steel);
    }

    for ([_]f32{ 0.25, 0.5, 0.75 }) |t| {
        const a = std.math.pi * t;

        k.round(at.add(v(@cos(a) * 0.36, 2.4, @sin(a) * 0.7)), at.add(v(@cos(a) * 0.36, tall + 0.6, @sin(a) * 0.7)), 0.012, 0.012, .{ .sides = 5, .step = 2 }, steel);
    }
}

pub fn mast(at: Vec3) void {
    const salt = house.saltOf(at.x, at.z);

    k.base = .{ .o = at };
    k.layer = k.detail;
    k.round(v(0, -0.5, 0), v(0.04, 8.7, 0), 0.17, 0.115, .{ .sides = 14, .step = 0.5, .lump = 0.06, .salt = salt, .caps = wood, .fade = 0.36 }, .{ 78, 66, 56 });
    k.beam(v(-1.1, 8, 0.13), v(1.1, 8, 0.13), up, .{ .w = 0.1, .h = 0.12, .bevel = 0.01, .salt = salt }, .{ 88, 76, 64 });

    if (k.fast) return;

    k.layer = k.metal;

    for ([_]f32{ -1, 1 }) |s| k.beam(v(s * 0.62, 7.95, 0.14), v(s * 0.08, 7.3, 0.14), v(0, 0, 1), .{ .w = 0.04, .h = 0.012, .bevel = 0.002 }, iron);

    for ([_]f32{ -0.9, 0, 0.9 }) |x| {
        const foot: f32 = if (x == 0) 8.62 else 8.06;

        k.round(v(x, foot, 0.1), v(x, foot + 0.1, 0.1), 0.012, 0.012, .{ .sides = 6 }, iron);

        for (0..3) |i| k.round(v(x, foot + 0.08 + 0.05 * num(i), 0.1), v(x, foot + 0.125 + 0.05 * num(i), 0.1), 0.055, 0.038, .{ .sides = 14, .step = 0.02, .caps = .{ 92, 66, 52 } }, .{ 104, 72, 56 });
    }

    for (0..9) |i| k.round(v(if (i % 2 == 0) 0.12 else -0.12, 3 + 0.45 * num(i), 0), v(if (i % 2 == 0) 0.32 else -0.32, 3 + 0.45 * num(i), 0), 0.012, 0.012, .{ .sides = 5, .caps = iron }, iron);

    k.layer = k.plaster;
    k.pillow(v(0, 8.05, 0.13), .{ .w = 2.0, .d = 0.1, .h = 0.07, .salt = salt, .rows = 30, .cols = 6 });
    k.mound(v(0.05, -0.05, 0), 0.8, 0.32, salt, 0.24, null);
}

pub fn wire(a: Vec3, b: Vec3, sag: f32) void {
    k.base = .{};
    k.layer = k.metal;

    if (k.fast) return;

    const n = 14;

    for (0..n) |i| {
        const s = num(i) / n;
        const e = num(i + 1) / n;

        k.round(a.lerp(b, s).add(v(0, -4 * sag * s * (1 - s), 0)), a.lerp(b, e).add(v(0, -4 * sag * e * (1 - e), 0)), 0.013, 0.013, .{ .sides = 4, .step = 9, .fade = 0 }, .{ 34, 34, 36 });
    }
}

pub fn cradle(at: Vec3, yaw: f32, keel_up: bool) void {
    if (k.fast or keel_up) return;

    const salt = house.saltOf(at.x, at.z);

    k.base = (Set{ .o = at }).yawed(yaw);
    k.layer = k.detail;

    for ([_]f32{ -1.5, 1.4 }) |z| {
        k.beam(v(-1.2, 0.06, z), v(1.2, 0.06, z), up, .{ .w = 0.16, .h = 0.16, .bevel = 0.016, .salt = salt }, timber.tar);

        for ([_]f32{ -1, 1 }) |s| {
            k.beam(v(s * 1.12, 0.1, z), v(s * 0.74, 0.74, z), v(0, 0, 1), .{ .w = 0.1, .h = 0.1, .bevel = 0.012, .salt = salt }, wood);
            k.layer = k.cloth;
            k.boulder(v(s * 0.74, 0.66, z), .{ .r = v(0.07, 0.15, 0.12), .salt = salt, .c = hemp, .rows = 8, .cols = 11, .square = 0.3, .lump = 0.08 });
            k.layer = k.detail;
        }
    }

    for ([_]f32{ -0.62, 0.62 }) |x| k.beam(v(x, -0.03, -2.1), v(x, -0.03, 2.1), up, .{ .w = 0.12, .h = 0.12, .bevel = 0.014, .salt = salt + 3 }, timber.tar);
}

pub fn tower(f: parts.Frame) void {
    const home = house.setOf(f);
    const salt = house.saltOf(f.x, f.z);
    const paint: Tone = .{ 142, 50, 40 };
    const window = house.Gap{ .at = -1.7, .half = 0.6, .low = 5.1, .high = 6.6, .kind = .window };
    var other = window;

    other.at = 1.7;

    var low = window;

    low.low = 1.2;
    low.high = 2.6;

    const door = house.Gap{ .at = 1.7, .half = 0.6, .low = 0, .high = 2.25, .kind = .door };
    const faces = [4][3]house.Gap{ .{ low, door, window }, .{ window, other, low }, .{ window, other, low }, .{ window, other, low } };

    for (faces, 0..) |list, i| {
        var gaps: [4]house.Gap = undefined;
        const n: usize = if (i == 0) 4 else 3;

        if (i == 0) gaps = .{ list[0], list[1], list[2], other } else gaps[0..3].* = .{ list[2], list[0], list[1] };

        k.base = home.yawed(num(i) * std.math.pi / 2).moved(0, 0, 4);

        const side = house.Side{ .half = 4, .tall = 9, .pitch = 0, .gaps = gaps[0..n], .salt = salt + i * 7 };

        if (k.fast) {
            house.plain(side, .planks, paint, timber.white);

            for (gaps[0..n]) |g| house.hole(g, timber.white, .{ 56, 78, 100 });
        } else {
            house.siding(side, paint);
            house.corners(side, timber.white);
            k.layer = k.detail;

            for ([_]f32{ 3.4, 0.14 }) |y| k.beam(v(-4.05, y, 0.06), v(4.05, y, 0.06), up, .{ .w = 0.07, .h = 0.24, .bevel = 0.01 }, timber.white);

            for (gaps[0..n], 0..) |g, j| {
                house.casing(g, timber.white, salt + i * 9 + j);

                if (g.kind == .window) house.proudWindow(g, timber.white, .{ 56, 78, 100 }, salt + i * 5 + j, 0.09) else {
                    for (0..7) |b| {
                        const x = g.at - g.half + g.half * 2 * (num(b) + 0.5) / 7;

                        k.layer = k.detail;
                        k.beam(v(x, 0.03, 0.03), v(x, g.high, 0.03), v(0, 0, 1), .{ .w = 0.165, .h = 0.05, .bevel = 0.007, .salt = salt + b }, .{ 60, 84, 78 });
                    }

                    k.layer = k.metal;
                    k.round(v(g.at + 0.42, 1.1, 0.1), v(g.at + 0.42, 1.1, 0.14), 0.035, 0.035, .{ .sides = 12, .caps = steel }, steel);
                }
            }
        }
    }

    k.base = home;
    k.layer = k.detail;

    const slab: Tone = .{ 148, 150, 150 };

    k.bar(.{ -4.8, 9, -4.8 }, .{ 4.8, 9.3, 4.8 }, .{ .w = 0, .h = 0, .bevel = 0.03, .step = 0.8 }, slab);
    k.bar(.{ -4.35, 12.1, -4.35 }, .{ 4.35, 12.42, 4.35 }, .{ .w = 0, .h = 0, .bevel = 0.03 }, timber.white);
    k.layer = k.glass;
    k.base = home;

    if (k.fast) {
        k.bar(.{ -3.7, 10, -3.7 }, .{ 3.7, 12.1, 3.7 }, .{ .w = 0, .h = 0 }, .{ 58, 82, 94 });
        k.layer = k.detail;
        k.bar(.{ -3.7, 9.3, -3.7 }, .{ 3.7, 10, 3.7 }, .{ .w = 0, .h = 0 }, paint);
        k.layer = k.plaster;
        k.bar(.{ -4.2, 12.4, -4.2 }, .{ 4.2, 12.72, 4.2 }, .{ .w = 0, .h = 0 }, snow);

        return;
    }

    for (0..4) |i| {
        const side = home.yawed(num(i) * std.math.pi / 2);

        k.base = side.moved(0, 9.3, 3.66);
        k.layer = k.detail;

        for (0..37) |b| {
            const x = -3.7 + 7.4 * (num(b) + 0.5) / 37;

            k.beam(v(x, 0, 0), v(x, 0.7, 0), v(0, 0, 1), .{ .w = 0.19, .h = 0.05, .bevel = 0.007, .salt = salt + b, .fade = 0.2 }, dim(paint, 0.9 + 0.16 * hash(salt + b, 51)));
        }

        k.beam(v(-3.8, 0.73, 0.05), v(3.8, 0.73, 0.05), up, .{ .w = 0.2, .h = 0.07, .bevel = 0.012 }, timber.white);

        for (0..7) |b| {
            const x = -3.66 + 7.32 * num(b) / 6;

            k.beam(v(x, 0.74, 0.02), v(x, 2.82, 0.32), v(0, 0, 1), .{ .w = 0.1, .h = 0.12, .bevel = 0.014 }, timber.white);

            if (b == 6) continue;

            k.layer = k.glass;
            k.quad(.{ v(x + 0.05, 0.76, 0), v(x + 1.17, 0.76, 0), v(x + 1.17, 2.82, 0.3), v(x + 0.05, 2.82, 0.3) }, @splat(v(0, -0.143, 0.99)), @splat(.{ 58, 82, 94 }));
            k.layer = k.detail;
            k.beam(v(x, 1.44, 0.12), v(x + 1.22, 1.44, 0.12), up, .{ .w = 0.05, .h = 0.05, .bevel = 0.008 }, timber.white);
        }

        k.base = side;
        k.layer = k.metal;
        railing(&.{ v(-4.7, 9.3, 4.7), v(4.7, 9.3, 4.7) }, 1.05, .{ 196, 196, 190 });
        k.layer = k.detail;

        for (0..6) |b| {
            const x = -3.8 + 7.6 * num(b) / 5;

            k.beam(v(x, 8.2, 4.04), v(x, 8.94, 4.68), up, .{ .w = 0.12, .h = 0.14, .bevel = 0.014 }, timber.white);
        }

        icicles(v(-4.8, 9.02, 4.82), v(4.8, 9.02, 4.82), salt + i * 77, 60);
        icicles(v(-4.35, 12.12, 4.37), v(4.35, 12.12, 4.37), salt + i * 97, 60);
        k.layer = k.plaster;
        k.pillow(v(1.1, 9.28, 4.3), .{ .w = 6.4, .d = 0.8, .h = 0.16, .salt = salt + i, .rows = 44, .cols = 12, .edge = 3, .ragged = 0.2 });

        if (i > 0) house.drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% @as(u2, @intCast(i)) }, -4.2, 4.2, 4, 1.6, 0.8, salt + i);
    }

    k.base = home;
    k.layer = k.plaster;
    k.pillow(v(0, 12.4, 0), .{ .w = 8.8, .d = 8.8, .h = 0.42, .salt = salt, .rows = 60, .cols = 60, .edge = 10, .ragged = 0.015 });
    k.layer = k.metal;
    truss(v(-2.4, 12.4, -2.4), v(-2.4, 18.6, -2.4), v(0.42, 0, 0), v(0, 0, 0.42), 0.5, 12, 0.035, .{ 178, 74, 44 });
    k.round(v(-2.4, 18.6, -2.4), v(-2.4, 21, -2.4), 0.03, 0.012, .{ .sides = 8, .step = 1 }, steel);

    for ([_][2]f32{ .{ 2.6, 2.4 }, .{ 1.4, -2.8 }, .{ -0.6, 2.9 } }, 0..) |p, i| k.round(v(p[0], 12.4, p[1]), v(p[0], 15.4 + num(i), p[1]), 0.026, 0.01, .{ .sides = 8, .step = 1 }, steel);

    const Dish = struct {
        pub fn at(_: @This(), i: usize, j: usize) k.Knot {
            const r = 0.62 * num(i) / 7;
            const a = std.math.tau * num(j % 24) / 24;

            return .{ .p = v(@cos(a) * r, @sin(a) * r, r * r * 0.6), .c = .{ 190, 190, 186 } };
        }
    };

    k.base = home.moved(2.2, 13.6, -1.2).yawed(2.4).pitched(0.5);
    k.weave(8, 25, v(0, 0, 1), Dish{});
    k.round(v(0, 0, 0), v(0, 0, 0.5), 0.015, 0.03, .{ .sides = 8 }, steel);
    k.base = home;
    k.round(v(2.2, 12.4, -1.2), v(2.2, 13.5, -1.2), 0.05, 0.05, .{ .sides = 10 }, steel);
}

pub fn tank(spot: Vec3) void {
    const salt = house.saltOf(spot.x, spot.z);
    const white: Tone = .{ 196, 196, 188 };
    const Shell = struct {
        rows: usize,
        cols: usize,

        const outline = [_][2]f32{ .{ -5.12, 0.02 }, .{ -5.08, 0.6 }, .{ -4.96, 1.1 }, .{ -4.78, 1.44 }, .{ -4.55, 1.6 }, .{ -2.9, 1.6 }, .{ -2.88, 1.612 }, .{ -2.84, 1.6 }, .{ -1, 1.6 }, .{ 0, 1.6 }, .{ 0.02, 1.612 }, .{ 0.06, 1.6 }, .{ 2.84, 1.6 }, .{ 2.88, 1.612 }, .{ 2.9, 1.6 }, .{ 4.55, 1.6 }, .{ 4.78, 1.44 }, .{ 4.96, 1.1 }, .{ 5.08, 0.6 }, .{ 5.12, 0.02 } };

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const p = outline[i];
            const a = std.math.tau * num(j % (q.cols - 1)) / num(q.cols - 1);
            const streak = k.noise(v(p[0] * 3, a * 0.8, 4)) * @max(0, 0.6 - @sin(a));

            return .{ .p = v(@cos(a) * p[1], @sin(a) * p[1], p[0]), .c = blend(dim(white, 0.88 + 0.12 * @max(0, @sin(a) + 0.4)), .{ 134, 88, 60 }, streak * 0.5) };
        }
    };

    k.base = .{ .o = spot.add(v(0, 2.4, 0)) };
    k.layer = k.metal;

    const cols: usize = if (k.fast) 9 else k.mesh(40);

    k.weave(Shell.outline.len, cols, null, Shell{ .rows = Shell.outline.len, .cols = cols });

    for ([_]f32{ -2.9, 2.9 }) |z| k.round(v(0, 0, z - 0.12), v(0, 0, z + 0.12), 1.63, 1.63, .{ .sides = 40 }, timber.signal);

    k.layer = k.plaster;
    k.pillow(v(0, 1.3, 0), .{ .w = 2.3, .d = 9.2, .h = 0.62, .salt = salt, .rows = 26, .cols = 60, .edge = 2.6, .ragged = 0.05 });

    if (k.fast) return;

    k.layer = k.metal;
    k.round(v(0, 1.4, 1.2), v(0, 2.16, 1.2), 0.34, 0.34, .{ .sides = 22, .caps = white }, white);
    k.base = .{ .o = spot };
    ladderway(v(1.86, 0, 0), 4.2);

    for ([_]f32{ -1, 1 }) |s| {
        k.round(v(-1.2, 1, s * 5.3), v(-1.2, 2.2, s * 5.3), 0.05, 0.05, .{ .sides = 10 }, .{ 158, 60, 44 });
        k.round(v(-1.2, 1, s * 5.3), v(0, 1, s * 4.8), 0.05, 0.05, .{ .sides = 10 }, .{ 158, 60, 44 });
        k.coil(v(-1.2, 1.5, s * 5.38), v(0, 0, 1), 0.14, 0.014, 1, .{ 158, 60, 44 });
    }
}

pub fn tyre(spot: Vec3) void {
    const salt = house.saltOf(spot.x, spot.z);
    const Ring = struct {
        rows: usize,
        cols: usize,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const a = std.math.tau * num(i) / num(q.rows - 1);
            const b = std.math.tau * num(j) / num(q.cols - 1);
            const flat = std.math.clamp(@cos(b) * 1.5, -1, 1);
            const tread: f32 = if (@cos(b) > 0.7 and i % 2 == 0) 0.014 else 0;
            const r = 0.52 + flat * 0.17 + tread;

            return .{ .p = v(@sin(b) * 0.15, @cos(a) * r, @sin(a) * r), .c = dim(.{ 46, 46, 48 }, 0.8 + 0.3 * @max(0, @cos(b))) };
        }
    };

    k.base = .{ .o = spot };
    k.layer = k.detail;

    const rows: usize = if (k.fast) 9 else if (k.coarse) 25 else 57;
    const cols: usize = if (k.fast) 5 else if (k.coarse) 7 else 13;

    k.weaveRound(rows, cols, Ring{ .rows = rows, .cols = cols });

    if (k.fast) return;

    k.layer = k.metal;

    for ([_]f32{ -0.2, 0.2 }) |z| {
        for (0..9) |i| k.coil(v(0.02 + 0.03 * num(i), 0.6 + 0.11 * num(i), z * (1 - num(i) / 12)), if (i % 2 == 0) v(1, 0, 0) else v(0, 0, 1), 0.052, 0.011, 1, .{ 86, 66, 54 });
    }

    k.layer = k.plaster;
    k.pillow(v(0, 0.66, 0), .{ .w = 0.26, .d = 0.8, .h = 0.12, .salt = salt, .rows = 9, .cols = 18, .edge = 2.4 });
}

pub fn bollard(spot: Vec3) void {
    const Iron = struct {
        cols: usize,

        const outline = [_][2]f32{ .{ 0.46, 0 }, .{ 0.46, 0.05 }, .{ 0.4, 0.07 }, .{ 0.27, 0.1 }, .{ 0.21, 0.18 }, .{ 0.19, 0.32 }, .{ 0.2, 0.44 }, .{ 0.27, 0.52 }, .{ 0.33, 0.57 }, .{ 0.34, 0.63 }, .{ 0.31, 0.69 }, .{ 0.2, 0.73 }, .{ 0.002, 0.745 } };

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const p = outline[i];
            const a = std.math.tau * num(j % (q.cols - 1)) / num(q.cols - 1);

            return .{ .p = v(@cos(a) * p[0], p[1], @sin(a) * p[0]), .c = blend(.{ 66, 58, 56 }, .{ 126, 78, 52 }, 0.5 + 0.6 * k.noise(v(@cos(a) * 3, p[1] * 5, @sin(a) * 3))) };
        }
    };
    const salt = house.saltOf(spot.x, spot.z);
    const cols: usize = if (k.fast) 7 else k.mesh(28);

    k.base = .{ .o = spot };
    k.layer = k.metal;
    k.weave(Iron.outline.len, cols, null, Iron{ .cols = cols });
    k.layer = k.plaster;
    k.pillow(v(0, 0.7, 0), .{ .w = 0.6, .d = 0.6, .h = 0.16, .salt = salt, .rows = 14, .cols = 14, .edge = 2.4 });

    if (k.fast) return;

    k.layer = k.metal;

    for (0..8) |i| {
        const a = std.math.tau * num(i) / 8;

        k.round(v(@cos(a) * 0.38, 0.05, @sin(a) * 0.38), v(@cos(a) * 0.38, 0.1, @sin(a) * 0.38), 0.03, 0.03, .{ .sides = 6, .caps = iron }, iron);
    }

    k.layer = k.cloth;

    for (0..4) |i| k.coil(v(0, 0.22 + 0.055 * num(i), 0), v(0.05, 1, 0.03 * num(i % 2)), 0.235, 0.028, 1, dim(hemp, 0.8 + 0.1 * num(i % 3)));

    k.slung(v(0.1, 0.36, 0.22), v(-0.4, 0.05, 1.4), 0.1, 0.028, hemp);
    k.slung(v(-0.4, 0.05, 1.4), v(-1.15, 0.0, 2.0), 0.02, 0.028, hemp);
    k.slung(v(-1.22, -0.02, 2.02), v(-1.5, -3.6, 2.5), 0.02, 0.028, hemp);

    for (0..5) |i| k.coil(v(1.1, 0.03 + 0.045 * num(i), 0.7), v(0.03, 1, 0.02 * num(i)), 0.42 - 0.03 * num(i), 0.027, 1, dim(hemp, 0.8 + 0.1 * num(i % 3)));
}

pub fn quayside(z0: f32, z1: f32, top: f32) void {
    if (k.fast) return;

    const salt = house.saltOf(7, z0);
    const long = z1 - z0;

    k.base = .{ .o = v(91, top, (z0 + z1) / 2) };
    k.layer = k.detail;
    k.beam(v(0.18, 0.09, -long / 2), v(0.18, 0.09, long / 2 - 0.5), up, .{ .w = 0.3, .h = 0.26, .bevel = 0.03, .step = 0.6, .wander = 0.006, .salt = salt, .fade = 0.2 }, blend(timber.tar, wood, 0.35));

    for (0..k.count(long / 2.7)) |i| {
        const z = -long / 2 + 1.2 + 2.7 * num(i);

        k.beam(v(-0.13, -3.4, z), v(-0.13, 0.02, z), v(0, 0, 1), .{ .w = 0.3, .h = 0.26, .bevel = 0.03, .step = 0.5, .wander = 0.01, .salt = salt + i, .fade = 0.26 }, timber.tar);
        k.layer = k.metal;

        for ([_]f32{ -0.5, -1.7, -2.9 }) |y| k.round(v(-0.28, y, z), v(-0.25, y, z), 0.045, 0.045, .{ .sides = 8, .caps = .{ 104, 70, 52 } }, iron);

        k.layer = k.detail;
    }

    for ([_]f32{ -0.75, -2.0 }) |y| k.beam(v(-0.1, y, -long / 2), v(-0.1, y, long / 2), up, .{ .w = 0.18, .h = 0.26, .bevel = 0.02, .step = 0.8, .salt = salt + 40 }, timber.tar);

    k.layer = k.metal;

    for ([_]f32{ -0.26, 0.26 }) |o| k.round(v(-0.36, -3.9, long * 0.31 + o), v(-0.36, 0.0, long * 0.31 + o), 0.028, 0.028, .{ .sides = 9, .step = 1 }, .{ 108, 74, 54 });
    for (0..13) |i| k.round(v(-0.36, -0.2 - 0.29 * num(i), long * 0.31 - 0.26), v(-0.36, -0.2 - 0.29 * num(i), long * 0.31 + 0.26), 0.017, 0.017, .{ .sides = 7, .step = 1 }, .{ 108, 74, 54 });

    k.layer = k.plaster;

    var z = -long / 2;
    var i: usize = 0;

    while (z < long / 2 - 1.2) : (i += 1) {
        const run = @min(long / 2 - 0.5 - z, 1.4 + 3.6 * hash(salt + i, 61));

        k.pillow(v(0.2, 0.2, z + run / 2), .{ .w = 0.36, .d = run, .h = 0.1 + 0.1 * hash(salt + i, 63), .salt = salt + i, .rows = 10, .cols = k.count(run / 0.12) + 5, .edge = 6 });
        z += run + 0.2 + 1.1 * hash(salt + i, 65);
    }

    k.layer = k.plaster;

    for ([_]f32{ 5.4, 18.6 }, 0..) |x, r| {
        for (0..5) |j| {
            const id = salt + r * 50 + j;
            const run = 1 + 2.6 * hash(id, 67);

            k.base = .{ .o = v(91 + x + if (hash(id, 69) < 0.5) @as(f32, -0.2) else 0.2, top - 0.01, z0 + long * hash(id, 71)) };
            k.pillow(v(0, 0, 0), .{ .w = 0.34, .d = run, .h = 0.07 + 0.05 * hash(id, 75), .salt = id, .rows = 9, .cols = k.count(run * 9) + 5, .edge = 2.4, .ragged = 0.2 });
        }
    }

    k.base = .{ .o = v(91, top, (z0 + z1) / 2) };

    icicles(v(-0.26, -0.88, -long / 2), v(-0.26, -0.88, long / 2), salt, 110);
}

pub fn girder(a: Vec3, b: Vec3, tall: Vec3, wide: f32, tone: Tone) void {
    const h = tall.length();
    const axis = b.sub(a);
    const long = axis.length();

    if (long < 0.01 or h < 0.01) return;

    const dir = axis.scale(1 / long);
    const up_ = tall.scale(1 / h);
    const side = dir.cross(up_);
    const salt = house.saltOf(a.x + a.y, b.z + b.y);
    const thick = std.math.clamp(@min(h, wide) * 0.09, 0.012, 0.06);

    k.base = .{};
    k.layer = k.metal;

    if (k.fast or @min(h, wide) < 0.14) {
        k.beam(a, b, up_, .{ .w = wide, .h = h, .bevel = if (k.fast) 0 else 0.008, .step = 2 }, tone);

        return;
    }

    const plate = k.Beam{ .w = wide, .h = thick, .bevel = 0.006, .step = 1.2, .salt = salt, .fade = 0.1 };

    for ([_]f32{ -0.5, 0.5 }) |s| k.beam(a.add(up_.scale(s * (h - thick))), b.add(up_.scale(s * (h - thick))), up_, plate, tone);

    const heavy = @min(h, wide) > 0.55;

    if (heavy) {
        for ([_]f32{ -0.36, 0.36 }) |s| k.beam(a.add(side.scale(s * wide)), b.add(side.scale(s * wide)), up_, .{ .w = thick, .h = h - thick * 2, .bevel = 0, .step = 1.2, .salt = salt + 3, .fade = 0.14 }, dim(tone, 0.94));
    } else k.beam(a, b, up_, .{ .w = thick, .h = h - thick * 2, .bevel = 0, .step = 1.2, .salt = salt + 3, .fade = 0.14 }, dim(tone, 0.92));

    const ribs = k.count(long / @max(0.9, h * 1.6));

    for (0..ribs + 1) |i| {
        const at = a.add(dir.scale(thick / 2 + (long - thick) * num(i) / num(ribs)));

        for ([_]f32{ -1, 1 }) |s| {
            const inner: f32 = if (heavy) 0.36 else 0.04;
            const m = at.add(side.scale(s * wide * (inner + 0.49) / 2));

            k.beam(m.sub(up_.scale(h / 2 - thick)), m.add(up_.scale(h / 2 - thick)), dir, .{ .w = wide * (0.49 - inner), .h = thick * 0.7, .bevel = 0, .step = 3 }, dim(tone, 0.86));
        }

        if (k.coarse) continue;

        for ([_]f32{ -1, 1 }) |s| {
            for ([_]f32{ -0.34, 0.34 }) |o| {
                for ([_]f32{ -0.07, 0.07 }) |d| {
                    const p = at.add(up_.scale(s * h / 2)).add(side.scale(o * wide)).add(dir.scale(d));

                    k.round(p, p.add(up_.scale(s * 0.018)), 0.024, 0.012, .{ .sides = 6, .step = 1, .caps = dim(tone, 0.8) }, dim(tone, 0.8));
                }
            }
        }
    }
}

pub fn strut(a: Vec3, b: Vec3, r: f32, tone: Tone) void {
    k.base = .{};
    k.layer = k.metal;

    if (k.fast) {
        k.round(a, b, r, r, .{ .sides = 4, .step = 99 }, tone);

        return;
    }

    k.round(a, b, r, r, .{ .sides = if (k.coarse) 8 else 14, .step = 1, .fade = 0.12 }, tone);

    if (r < 0.08) return;

    const dir = b.sub(a).normalize();

    for ([_]Vec3{ a.add(dir.scale(0.5)), b.sub(dir.scale(0.5)) }) |p| k.round(p.sub(dir.scale(0.04)), p.add(dir.scale(0.04)), r * 1.7, r * 1.7, .{ .sides = 14, .caps = dim(tone, 0.8) }, dim(tone, 0.85));
}

pub fn strand(a: Vec3, b: Vec3, r: f32) void {
    k.base = .{};
    k.layer = k.metal;
    k.round(a, b, r, r, .{ .sides = if (k.fast) 4 else if (k.coarse) 7 else 12, .step = 2.5, .fade = 0 }, .{ 62, 64, 68 });

    if (k.fast or r < 0.1) return;

    const dir = b.sub(a).normalize();

    for ([_]Vec3{ a, b }) |p| k.round(p.sub(dir.scale(0.28)), p.add(dir.scale(0.28)), r * 1.5, r * 1.5, .{ .sides = 14, .caps = steel }, steel);
}

pub fn wheel(hub: Vec3, r: f32) void {
    k.base = .{ .o = hub };
    k.layer = k.metal;

    const n: usize = if (k.fast) 12 else if (k.coarse) 24 else 48;

    for (0..n) |i| {
        const a = std.math.tau * num(i) / num(n);
        const b = std.math.tau * num(i + 1) / num(n);

        for ([_]f32{ -0.13, 0.13 }) |x| k.beam(v(x, @cos(a) * r, @sin(a) * r), v(x, @cos(b) * r, @sin(b) * r), v(1, 0, 0), .{ .w = 0.2, .h = 0.05, .bevel = 0.008, .ends = false }, iron);

        k.beam(v(0, @cos(a) * (r - 0.06), @sin(a) * (r - 0.06)), v(0, @cos(b) * (r - 0.06), @sin(b) * (r - 0.06)), v(1, 0, 0), .{ .w = 0.08, .h = 0.24, .bevel = 0.008, .ends = false }, .{ 96, 78, 66 });
    }

    for (0..8) |i| {
        const a = std.math.tau * num(i) / 8;

        k.beam(v(0, 0, 0), v(0, @cos(a) * (r - 0.05), @sin(a) * (r - 0.05)), v(1, 0, 0), .{ .w = 0.12, .h = 0.09, .bevel = 0.01 }, iron);
    }

    k.round(v(-0.34, 0, 0), v(0.34, 0, 0), 0.24, 0.24, .{ .sides = 20, .caps = steel }, iron);
    k.beam(v(0, -2.2, -2.2), v(0, -0.1, 0), v(1, 0, 0), .{ .w = 0.26, .h = 0.3, .bevel = 0.02 }, iron);
    k.beam(v(0, -2.2, 2.2), v(0, -0.1, 0), v(1, 0, 0), .{ .w = 0.26, .h = 0.3, .bevel = 0.02 }, iron);
}

pub fn parapet(a: Vec3, b: Vec3, side: f32) void {
    const paint: Tone = .{ 122, 130, 136 };
    const along = b.sub(a);
    const n = k.count(along.length() / 1.6);

    k.base = .{};
    k.layer = k.metal;

    if (k.fast) {
        for ([_]f32{ 0.5, 1.06 }) |y| k.beam(a.add(v(0, y, 0)), b.add(v(0, y, 0)), up, .{ .w = 0.06, .h = 0.09 }, paint);
        for (0..n / 2 + 1) |i| k.beam(a.add(along.scale(num(i * 2) / num(n))), a.add(along.scale(num(i * 2) / num(n))).add(v(0, 1.08, 0)), v(0, 0, 1), .{ .w = 0.09, .h = 0.09 }, paint);

        return;
    }

    for (0..n) |i| {
        const p = a.add(along.scale(num(i) / num(n)));

        k.beam(p, p.add(v(0, 1.08, side * 0.05)), v(0, 0, 1), .{ .w = 0.09, .h = 0.09, .bevel = 0.008 }, paint);
        k.bar(.{ p.x - 0.13, p.y + 0.02, p.z - 0.13 }, .{ p.x + 0.13, p.y + 0.05, p.z + 0.13 }, .{ .w = 0, .h = 0, .bevel = 0.004 }, dim(paint, 0.8));

        if (k.coarse) continue;

        for (0..12) |j| {
            const q = p.add(along.scale((num(j) + 0.5) / 12 / num(n)));

            k.round(q.add(v(0, 0.16, 0)), q.add(v(0, 0.98, 0)), 0.01, 0.01, .{ .sides = 5, .step = 1 }, paint);
        }
    }

    for ([_]f32{ 0.15, 0.99 }) |y| k.beam(a.add(v(0, y, 0)), b.add(v(0, y, 0)), up, .{ .w = 0.04, .h = 0.05, .bevel = 0.005 }, paint);

    k.round(a.add(v(0, 1.11, side * 0.05)), b.add(v(0, 1.11, side * 0.05)), 0.045, 0.045, .{ .sides = 12, .step = 2 }, paint);
    k.beam(a.add(v(0, 0.62, -side * 0.28)), b.add(v(0, 0.62, -side * 0.28)), up, .{ .w = 0.05, .h = 0.3, .bevel = 0.02, .step = 2 }, .{ 168, 172, 174 });

    for (0..n) |i| {
        const p = a.add(along.scale(num(i) / num(n)));

        k.beam(p.add(v(0, 0.62, 0)), p.add(v(0, 0.62, -side * 0.26)), up, .{ .w = 0.08, .h = 0.12, .bevel = 0.006 }, dim(paint, 0.86));
    }

    k.layer = k.plaster;
    k.base = facing(a.lerp(b, 0.5).add(v(0, 0.03, -side * 0.42)), along.normalize());
    k.pillow(v(0, 0, 0), .{ .w = 0.95, .d = along.length() * 1.02, .h = 0.2, .salt = house.saltOf(a.x, a.z), .rows = 12, .cols = 46, .edge = 6, .ragged = 0.2 });
}

pub fn gallery(a: Vec3, b: Vec3, wide: f32, tall: f32, tone: Tone) void {
    const axis = b.sub(a);
    const long = axis.length();
    const dir = axis.scale(1 / long);
    const side = v(-dir.z, 0, dir.x).normalize();
    const rise = side.cross(dir);
    const salt = house.saltOf(a.x, a.y);
    const h = wide / 2;
    const at = struct {
        fn at(o: Vec3, d: Vec3, s: Vec3, r: Vec3, t: f32, x: f32, y: f32) Vec3 {
            return o.add(d.scale(t)).add(s.scale(x)).add(r.scale(y));
        }
    }.at;

    k.base = .{};
    k.layer = k.metal;

    for ([_]f32{ -1, 1 }) |x| {
        for ([_]f32{ 0.1, tall - 0.1 }) |y| k.beam(at(a, dir, side, rise, 0, x * h, y), at(a, dir, side, rise, long, x * h, y), rise, .{ .w = 0.2, .h = 0.24, .bevel = if (k.fast) 0 else 0.016, .step = 2 }, tone);
    }

    if (k.fast) {
        for ([_]f32{ -1, 1 }) |x| k.flat(.{ at(a, dir, side, rise, 0, x * h, 0), at(a, dir, side, rise, long, x * h, 0), at(a, dir, side, rise, long, x * h, tall), at(a, dir, side, rise, 0, x * h, tall) }, side.scale(x), dim(tone, 0.8));

        k.flat(.{ at(a, dir, side, rise, 0, -h, 0), at(a, dir, side, rise, long, -h, 0), at(a, dir, side, rise, long, h, 0), at(a, dir, side, rise, 0, h, 0) }, rise.scale(-1), dim(tone, 0.7));
    }

    const cover = Rib{ .wide = long, .high = 1.7, .deep = 0.03, .pitch = 0.25, .rows = if (k.coarse) 3 else 7, .cols = k.count(long / 0.25 * if (k.coarse) @as(f32, 4) else 8) + 1, .c = .{ 132, 138, 142 }, .seed = num(salt % 91) };

    if (!k.fast) {
        const bays = k.count(long / 2.3);

        for (0..bays) |i| {
            const s = long * num(i) / num(bays);
            const e = long * num(i + 1) / num(bays);

            for ([_]f32{ -1, 1 }) |x| {
                k.beam(at(a, dir, side, rise, s, x * h, 0.2), at(a, dir, side, rise, s, x * h, tall - 0.2), dir, .{ .w = 0.14, .h = 0.14, .bevel = 0.012 }, tone);
                k.beam(at(a, dir, side, rise, s, x * h, if (i % 2 == 0) 0.2 else tall - 0.2), at(a, dir, side, rise, e, x * h, if (i % 2 == 0) tall - 0.2 else 0.2), side, .{ .w = 0.1, .h = 0.1, .bevel = 0.01 }, dim(tone, 0.94));

                const g = at(a, dir, side, rise, s, x * (h + 0.11), tall - 0.24);

                k.beam(g.sub(dir.scale(0.26)), g.add(dir.scale(0.26)), rise, .{ .w = 0.02, .h = 0.4, .bevel = 0.004 }, dim(tone, 0.84));
            }

            k.beam(at(a, dir, side, rise, s, -h, 0.02), at(a, dir, side, rise, s, h, 0.02), rise, .{ .w = 0.16, .h = 0.2, .bevel = 0.012 }, dim(tone, 0.86));

            if (!k.coarse) {
                k.round(at(a, dir, side, rise, s + 0.6, -h * 0.42, 0.62), at(a, dir, side, rise, s + 0.6, h * 0.42, 0.62), 0.09, 0.09, .{ .sides = 12, .caps = steel }, iron);

                for (0..12) |j| k.beam(at(a, dir, side, rise, s + (e - s) * num(j) / 12, h * 0.46, 0.16), at(a, dir, side, rise, s + (e - s) * num(j) / 12, h * 0.96, 0.16), rise, .{ .w = 0.12, .h = 0.03, .bevel = 0.003 }, steel);
            }
        }

        k.beam(at(a, dir, side, rise, 0, 0, 0.74), at(a, dir, side, rise, long, 0, 0.74), rise, .{ .w = wide * 0.4, .h = 0.05, .bevel = 0.006, .step = 1 }, .{ 40, 40, 42 });
        k.beam(at(a, dir, side, rise, 0, h * 0.7, 1.15), at(a, dir, side, rise, long, h * 0.7, 1.15), rise, .{ .w = 0.04, .h = 0.05, .bevel = 0.005 }, .{ 176, 146, 56 });

        k.layer = k.corrugated;

        for ([_]f32{ -1, 1 }) |x| {
            k.base = .{ .o = at(a, dir, side, rise, long / 2, x * (h + 0.05), tall * 0.42), .x = dir.scale(x), .y = rise, .z = side.scale(x) };

            var panel = cover;

            panel.high = tall * 0.6;
            panel.c = dim(tone, 0.95);
            k.weave(panel.rows, panel.cols, v(0, 0, 1), panel);
        }
    }

    const lid: f32 = 0.32;
    const slant = @sqrt((h + 0.25) * (h + 0.25) + lid * lid * h * h);

    for ([_]f32{ -1, 1 }) |x| {
        const down = side.scale(x * (h + 0.25) / slant).add(rise.scale(-lid * h / slant));
        const out = down.cross(dir).scale(-x);

        k.base = .{ .o = at(a, dir, side, rise, long / 2, x * (h + 0.25), tall), .x = dir.scale(-x), .y = down.scale(-1), .z = out };
        k.layer = k.corrugated;

        var sheet = cover;

        sheet.high = slant;

        if (k.fast) sheet.rows = 2;
        if (k.fast) sheet.cols = 2;

        k.weave(sheet.rows, sheet.cols, v(0, 0, 1), sheet);
    }

    k.layer = k.plaster;
    k.base = .{ .o = at(a, dir, side, rise, long / 2, 0, tall + lid * h * 0.62), .x = side, .y = rise, .z = dir };
    k.pillow(v(0, 0, 0), .{ .w = wide * 0.86, .d = long * 1.015, .h = 0.42, .salt = salt, .rows = if (k.fast) 5 else 24, .cols = if (k.fast) 6 else 60, .edge = 6, .ragged = 0.12 });
}

pub fn clad(f: parts.Frame, a: [3]f32, b: [3]f32, tone: Tone, topped: bool) void {
    const home = house.setOf(f);
    const wide = b[0] - a[0];
    const tall = b[1] - a[1];
    const deep = b[2] - a[2];
    const mid = home.moved((a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2);
    const salt = house.saltOf(f.x + a[0], f.z + a[2]);
    const trim = dim(tone, 0.72);

    for (0..4) |i| {
        const end = i % 2 == 1;
        const run = if (end) deep else wide;

        k.base = mid.yawed(num(i) * std.math.pi / 2).moved(0, 0, (if (end) wide else deep) / 2);

        if (k.fast) {
            k.layer = k.corrugated;
            k.flat(.{ v(-run / 2, 0, 0), v(run / 2, 0, 0), v(run / 2, tall, 0), v(-run / 2, tall, 0) }, v(0, 0, 1), tone);

            continue;
        }

        const courses = k.count(tall / 3.4);
        const high = tall / num(courses);
        const keep = k.base;

        for (0..courses) |c| {
            k.base = keep.moved(0, high * num(c), 0);
            k.layer = k.metal;
            ribbed(run, high, blend(tone, dim(tone, 0.8), hash(salt + c * 7 + i, 81)), num((salt + c * 31 + i * 7) % 997));

            if (c > 0) k.bar(.{ -run / 2, -0.09, 0 }, .{ run / 2, 0.05, 0.045 }, .{ .w = 0, .h = 0, .bevel = 0.008, .step = 2 }, trim);
            if (c == 0 or tall < 5 or wide < 5) continue;

            for (0..k.count(run / 4.4)) |j| {
                if (hash(salt + c * 13 + j * 5 + i, 83) < 0.35) continue;

                const x = -run / 2 + run * (num(j) + 0.5) / num(k.count(run / 4.4));

                house.proudWindow(.{ .at = x, .half = 0.75, .low = high * 0.32, .high = high * 0.72, .kind = .window }, trim, .{ 62, 78, 90 }, salt + j, 0.06);
            }
        }

        k.base = keep;
        k.layer = k.metal;

        for ([_]f32{ -1, 1 }) |s| k.bar(.{ s * run / 2 - 0.12, 0, -0.1 }, .{ s * run / 2 + 0.12, tall, 0.06 }, .{ .w = 0, .h = 0, .bevel = 0.012, .step = 2 }, trim);

        k.bar(.{ -run / 2 - 0.12, tall - 0.24, -0.1 }, .{ run / 2 + 0.12, tall + 0.06, 0.12 }, .{ .w = 0, .h = 0, .bevel = 0.02, .step = 2 }, trim);
        k.bar(.{ -run / 2 - 0.05, -0.05, -0.1 }, .{ run / 2 + 0.05, 0.22, 0.08 }, .{ .w = 0, .h = 0, .bevel = 0.02, .step = 2 }, trim);
        icicles(v(-run / 2, tall - 0.22, 0.13), v(run / 2, tall - 0.22, 0.13), salt + i * 31, k.count(run * 5));
    }

    k.base = mid;
    k.layer = k.metal;

    for ([_]f32{ 0, tall }) |y| k.flat(.{ v(-wide / 2, y, -deep / 2), v(wide / 2, y, -deep / 2), v(wide / 2, y, deep / 2), v(-wide / 2, y, deep / 2) }, v(0, if (y > 0) 1 else -1, 0), dim(tone, 0.6));

    if (!topped) return;

    k.layer = k.plaster;
    k.pillow(v(0, tall - 0.02, 0), .{ .w = wide * 1.03, .d = deep * 1.03, .h = 0.52, .salt = salt, .rows = if (k.fast) 5 else k.count(wide * 5) + 6, .cols = if (k.fast) 5 else k.count(deep * 5) + 6, .edge = 12, .ragged = 0.012 });
}

pub fn stake(at: Vec3) void {
    if (k.fast) return;

    const salt = house.saltOf(at.x, at.z);
    const lean = v(0.12 * (hash(salt, 91) - 0.5), 1, 0.12 * (hash(salt, 93) - 0.5));

    k.base = .{ .o = at };
    k.layer = k.detail;
    k.round(v(0, -0.2, 0), lean.scale(1.5), 0.022, 0.02, .{ .sides = 8, .step = 0.5, .salt = salt }, .{ 176, 60, 36 });
    k.layer = k.metal;
    k.round(lean.scale(1.28), lean.scale(1.44), 0.026, 0.026, .{ .sides = 10, .caps = snow }, .{ 214, 216, 212 });
}

pub fn bale(spot: Vec3, yaw: f32) void {
    const salt = house.saltOf(spot.x, spot.z);
    const Film = struct {
        rows: usize,
        cols: usize,
        seed: f32,

        const outline = [_][2]f32{ .{ -0.6, 0.02 }, .{ -0.62, 0.3 }, .{ -0.61, 0.5 }, .{ -0.55, 0.61 }, .{ -0.44, 0.66 }, .{ -0.3, 0.67 }, .{ -0.15, 0.675 }, .{ 0, 0.67 }, .{ 0.15, 0.675 }, .{ 0.3, 0.67 }, .{ 0.44, 0.66 }, .{ 0.55, 0.61 }, .{ 0.61, 0.5 }, .{ 0.62, 0.3 }, .{ 0.6, 0.02 } };

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const p = outline[i];
            const a = std.math.tau * num(j % (q.cols - 1)) / num(q.cols - 1);
            const crease = @abs(k.noise(v(a * 7 + q.seed, p[0] * 2 + a * 1.3, q.seed))) + 0.5 * @abs(k.noise(v(a * 15, p[0] * 5, q.seed)));
            const r = p[1] * (1 - 0.035 * crease);
            const sag = @max(-0.62, @sin(a) * r * 0.96);

            return .{ .p = v(@cos(a) * r * 1.02, sag, p[0]), .c = dim(.{ 208, 213, 216 }, 0.92 - 0.24 * crease + 0.1 * @sin(a)) };
        }
    };

    k.base = (Set{ .o = spot.add(v(0, 0.62, 0)) }).yawed(yaw);
    k.layer = k.plaster;

    const cols: usize = if (k.fast) 9 else if (k.coarse) 19 else 45;

    k.weave(Film.outline.len, cols, null, Film{ .rows = Film.outline.len, .cols = cols, .seed = num(salt % 401) });
    k.pillow(v(0, 0.56, 0), .{ .w = 0.86, .d = 1.14, .h = 0.2, .salt = salt, .rows = if (k.fast) 4 else 16, .cols = if (k.fast) 4 else 20, .edge = 2.6, .ragged = 0.1 });

    if (k.fast) return;

    k.base = .{ .o = spot };
    k.mound(v(0, -0.05, 0), 1.1, 0.3, salt + 9, 0.16, null);
}

pub fn hay(a: Vec3, b: Vec3) void {
    const along = b.sub(a);
    const long = along.length();
    const flat = v(along.x, 0, along.z).normalize();
    const salt = house.saltOf(a.x, a.z);
    const straw: Tone = .{ 158, 132, 82 };
    const Thatch = struct {
        long: f32,
        rows: usize,
        cols: usize,
        seed: f32,
        face: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const t = num(i) / num(q.rows - 1);
            const z = q.long * (num(j) / num(q.cols - 1) - 0.5);
            const fray = k.noise(v(z * 21 + q.seed, t * 2.6, 3 + q.face)) * 0.05 + k.noise(v(z * 5, t * 7 + q.seed, q.face)) * 0.06;
            const lap = @mod(t * 4.99, 1);
            const hem = if (i == 0) 0.16 * k.noise(v(z * 14, q.seed, q.face)) else 0;
            const top = 1.72 + 0.07 * k.noise(v(z * 1.4, q.seed, 1));

            return .{ .p = v(q.face * (0.09 + 0.12 * (1 - lap) * @min(1, (1 - t) * 6) + fray), 0.42 + hem + (top - 0.42) * t, z), .c = dim(straw, (0.62 + 0.42 * (1 - lap)) * (1 + 1.6 * fray)) };
        }
    };

    k.base = facing(a.lerp(b, 0.5), flat);
    k.layer = k.cloth;

    for ([_]f32{ -1, 1 }) |face| {
        const rows: usize = if (k.fast) 2 else if (k.coarse) 11 else 31;
        const cols: usize = if (k.fast) 2 else k.count(long * if (k.coarse) @as(f32, 7) else 26) + 1;

        k.weave(rows, cols, v(face, 0, 0), Thatch{ .long = long, .rows = rows, .cols = cols, .seed = num(salt % 211), .face = face });
    }

    k.layer = k.detail;

    const posts = k.count(long / 1.7);

    for (0..posts + 1) |i| {
        const z = long * (num(i) / num(posts) - 0.5);

        k.round(v(0, -0.3, z), v(0.05 * (hash(salt + i, 95) - 0.5), 2.0, z), 0.05, 0.036, .{ .sides = if (k.fast) 4 else 10, .lump = 0.14, .salt = salt + i, .caps = wood }, .{ 126, 116, 104 });
    }

    k.layer = k.plaster;
    k.pillow(v(0, 1.68, 0), .{ .w = 0.42, .d = long * 1.01, .h = 0.17, .salt = salt, .rows = if (k.fast) 4 else 10, .cols = if (k.fast) 4 else k.count(long * 6), .edge = 3, .ragged = 0.14 });

    if (!k.fast) k.pillow(v(0, -0.06, 0), .{ .w = 1.3, .d = long * 1.06, .h = 0.28, .salt = salt + 5, .rows = 14, .cols = k.count(long * 4), .edge = 2.4, .ragged = 0.16 });
}

pub fn logs(f: parts.Frame, layers: usize, wide: usize, long: f32) void {
    const r: f32 = 0.36;
    const top = r + num(layers - 1) * r * 1.74 + r * 0.6;

    k.base = house.setOf(f);
    k.layer = k.detail;

    for (0..layers) |i| {
        const n = wide - i;

        for (0..n) |j| {
            const id = i * 31 + j * 7 + @as(usize, @intFromFloat(@abs(f.x) + @abs(f.z)));
            const buried = i + 1 < layers and i > 0 and j > 0 and j + 1 < n;

            if (k.fast and buried) continue;

            const jag = ledger.forms.jag;
            const g = r * (0.86 + 0.24 * jag(id, 61));
            const c = (num(j) - num(n - 1) / 2) * r * 2.02;
            const y = r + num(i) * r * 1.74;
            const a = v(-long / 2 + 0.7 * jag(id, 63), y, c);
            const b = v(long / 2 - 0.7 * jag(id, 65), y, c);
            const bark = blend(.{ 78, 66, 56 }, .{ 116, 98, 80 }, jag(id, 67));
            const cut = blend(.{ 178, 144, 102 }, .{ 202, 176, 134 }, jag(id, 69));

            k.round(a, b, g, g * 0.93, .{ .sides = if (k.fast) 6 else if (k.coarse) 10 else 22, .step = if (k.fast) 99 else if (k.coarse) 2 else 0.28, .lump = 0.09, .salt = id, .caps = cut, .fade = 0.3 }, bark);

            if (k.fast) continue;

            for ([_]f32{ -1, 1 }) |e| {
                const end = if (e < 0) a else b;
                const size = if (e < 0) g else g * 0.93;
                const rings: usize = if (k.coarse) 1 else 4;

                for (0..rings) |q| k.coil(end.add(v(e * 0.004, 0, 0)), v(e, 0, 0), size * (0.24 + 0.2 * num(q)), 0.006, 1, dim(cut, 0.78));
            }
        }
    }

    k.layer = k.plaster;
    k.pillow(v(0, top - 0.24, 0), .{ .w = long - 1.4, .d = num(wide - layers + 1) * r * 2 + 0.5, .h = 0.55, .rows = if (k.fast) 5 else 54, .cols = if (k.fast) 5 else 26, .edge = 4, .ragged = 0.08, .salt = house.saltOf(f.x, f.z) });

    if (k.fast) return;

    for ([_]f32{ -1, 1 }) |e| k.pillow(v(0, -0.02, e * (num(wide) * r + 0.2)), .{ .w = long * 1.04, .d = 1.7, .h = 0.5, .rows = 40, .cols = 14, .edge = 2.6, .ragged = 0.14, .salt = house.saltOf(f.x + e, f.z) });

    k.layer = k.detail;

    for ([_]f32{ -0.32, 0.32 }) |t| {
        for ([_]f32{ -1, 1 }) |e| k.round(v(long * t, -0.3, e * (num(wide) * r + 0.14)), v(long * t, 1.7, e * (num(wide) * r + 0.06)), 0.07, 0.055, .{ .sides = 10, .lump = 0.12, .caps = wood }, .{ 120, 104, 86 });
    }
}

pub fn tent(f: parts.Frame, tone: Tone) void {
    const wide: f32 = 2.3;
    const tall: f32 = 2.35;
    const long: f32 = 6.2;
    const salt = house.saltOf(f.x, f.z);
    const home = house.setOf(f);
    const Skin = struct {
        rows: usize,
        cols: usize,
        c: Tone,
        seed: f32,
        inset: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const s = num(i) / num(q.rows - 1);
            const a = std.math.pi * num(j) / num(q.cols - 1);
            const bay = @abs(@sin(s * std.math.pi * 3));
            const slack = 1 - 0.06 * std.math.pow(f32, bay, 0.8);
            const fold = 0.014 * k.noise(v(a * 5 + s * 9, s * 26 + q.seed, q.seed)) + 0.01 * k.noise(v(a * 17, s * 9 + q.seed, 3));
            const x = @cos(a) * (wide * slack + fold - q.inset);
            const y = @max(0.0, @sin(a) * (tall * slack + fold - q.inset)) - 0.05;
            const damp = std.math.clamp(1 - y * 1.6, 0, 1);

            return .{ .p = v(x, y, (s - 0.5) * long), .c = dim(q.c, (0.8 + 0.2 * (1 - bay * 0.6) + 3 * fold) * (1 - 0.1 * damp)) };
        }
    };
    const Load = struct {
        rows: usize,
        cols: usize,
        seed: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const s = num(i) / num(q.rows - 1);
            const o = num(j) / num(q.cols - 1) * 2 - 1;
            const wave = @sin(s * std.math.pi * 3);
            const bay = wave * wave;
            const a = std.math.pi / 2.0 + o * (0.5 + 0.2 * bay + 0.22 * k.noise(v(s * 9, q.seed, if (o < 0) 1 else 5)));
            const end = @min(1, @min(s, 1 - s) * 14);
            const deep = 0.17 * @sqrt(@max(0, 1 - o * o)) * end * (0.45 + 0.55 * bay) * (1 + 0.5 * k.noise(v(s * 13, a * 3, q.seed)));
            const slack = 1 - 0.06 * std.math.pow(f32, bay, 0.4);
            const lift = deep - 0.03;

            return .{ .p = v(@cos(a) * (wide * slack + lift), @sin(a) * (tall * slack + lift) - 0.05, (s - 0.5) * long * 0.99), .c = blend(.{ 166, 189, 209 }, .{ 186, 204, 218 }, deep * 9) };
        }
    };
    const rows: usize = if (k.fast) 4 else if (k.coarse) 19 else 73;
    const cols: usize = if (k.fast) 7 else if (k.coarse) 17 else 45;

    k.base = home;
    k.layer = k.cloth;
    k.weave(rows, cols, v(0, 1, 0), Skin{ .rows = rows, .cols = cols, .c = tone, .seed = num(salt % 97), .inset = 0 });
    k.weave(rows, cols, v(0, -1, 0), Skin{ .rows = rows, .cols = cols, .c = dim(tone, 0.62), .seed = num(salt % 97), .inset = 0.03 });

    for (0..cols - 1) |j| {
        const a = std.math.pi * num(j) / num(cols - 1);
        const b = std.math.pi * num(j + 1) / num(cols - 1);

        k.flat(.{ v(0, 0, -long / 2), v(@cos(a) * wide, @sin(a) * tall - 0.05, -long / 2), v(@cos(b) * wide, @sin(b) * tall - 0.05, -long / 2), v(0, 0, -long / 2) }, v(0, 0, -1), dim(tone, 0.86));
    }

    for ([_]f32{ -1, 1 }) |e| {
        for ([_]f32{ 1, -1 }) |face| k.flat(.{ v(e * wide * 0.93, 0, long / 2), v(e * wide * 0.38, 0, long / 2 + 0.28), v(e * wide * 0.3, tall * 0.86, long / 2), v(e * wide * 0.72, tall * 0.62, long / 2) }, v(0, 0, face), dim(tone, 0.88));
    }

    k.layer = k.plaster;

    const deep: usize = if (k.fast) 7 else if (k.coarse) 37 else 109;
    const over: usize = if (k.fast) 5 else if (k.coarse) 13 else 31;

    k.weave(deep, over, v(0, 1, 0), Load{ .rows = deep, .cols = over, .seed = num(salt % 89) });

    if (k.fast) return;

    k.layer = k.metal;

    for (0..4) |i| {
        const z = long * (num(i) / 3 - 0.5);
        var hoop: [15]Vec3 = undefined;

        for (&hoop, 0..) |*p, j| {
            const a = std.math.pi * num(j) / 14;

            p.* = v(@cos(a) * (wide + 0.02), @sin(a) * (tall + 0.02) - 0.05, z);
        }

        k.cord(&hoop, 0.02, 7, .{ 96, 98, 100 });
    }

    k.layer = k.cloth;

    for ([_]f32{ -1, 1 }) |e| {
        for (0..4) |i| {
            const z = long * (num(i) / 3 - 0.5);

            k.slung(v(e * wide * 0.75, tall * 0.66, z), v(e * (wide + 1.5), 0, z * 1.12), 0.02, 0.008, .{ 206, 200, 176 });
            k.round(v(e * (wide + 1.5), -0.1, z * 1.12), v(e * (wide + 1.56), 0.24, z * 1.12), 0.018, 0.018, .{ .sides = 6, .caps = steel }, steel);
        }

        house.drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% if (e < 0) @as(u2, 3) else 1 }, -long / 2 - 0.2, long / 2, wide - 0.25, 0.9, 0.55, salt);
    }
}

fn spun(outline: []const [2]f32, sides: usize, c: Tone, rough: f32, seed: f32) void {
    const Spin = struct {
        outline: []const [2]f32,
        rows: usize,
        cols: usize,
        c: Tone,
        rough: f32,
        seed: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const p = q.outline[i];
            const a = std.math.tau * num(j % (q.cols - 1)) / num(q.cols - 1);
            const n = k.noise(v(@cos(a) * 4 + q.seed, p[1] * 1.3, @sin(a) * 4));
            const streak = k.noise(v(@cos(a) * 9 + q.seed, p[1] * 0.25, @sin(a) * 9));

            return .{ .p = v(@cos(a) * (p[0] + q.rough * n), p[1], @sin(a) * (p[0] + q.rough * n)), .c = dim(q.c, 0.95 + 0.08 * n + 0.1 * streak) };
        }
    };

    k.weave(outline.len, sides + 1, null, Spin{ .outline = outline, .rows = outline.len, .cols = sides + 1, .c = c, .rough = rough, .seed = seed });
}

fn girth(h: f32) f32 {
    return ledger.girth(h);
}

pub fn beacon(at: Vec3) void {
    const white: Tone = .{ 206, 204, 196 };
    const red: Tone = .{ 134, 46, 38 };
    const dark: Tone = .{ 56, 58, 62 };
    const sides: usize = if (k.fast) 12 else if (k.coarse) 32 else 72;

    k.base = .{ .o = at };
    k.layer = k.stone;
    spun(&.{ .{ 5.2, -3 }, .{ 5.02, 0.2 }, .{ 4.9, 0.9 }, .{ 4.7, 1.15 }, .{ 3.1, 1.16 } }, sides, .{ 118, 116, 114 }, 0.03, 3);

    if (!k.fast) {
        for (0..3) |c| {
            const n: usize = 30;

            for (0..n) |i| {
                const a = std.math.tau * (num(i) + 0.5 * num(c % 2)) / num(n);

                k.boulder(v(@cos(a) * 4.92, -0.15 + 0.42 * num(c), @sin(a) * 4.92), .{ .r = v(0.5, 0.21, 0.5), .salt = i + c * 37, .c = .{ 122, 120, 118 }, .rows = 7, .cols = 10, .square = 0.7, .lump = 0.08 });
            }
        }
    }

    k.layer = k.plaster;

    for (0..5) |i| {
        const low = 1.1 + 3.5 * num(i);
        var ringed: [9][2]f32 = undefined;

        for (&ringed, 0..) |*p, j| p.* = .{ girth(low + 3.5 * num(j) / 8), low + 3.5 * num(j) / 8 };

        spun(if (k.fast) &.{ ringed[0], ringed[8] } else &ringed, sides, if (i == 1 or i == 3) red else white, 0.012, num(i));

        if (!k.fast) spun(&.{ .{ girth(low) - 0.02, low - 0.08 }, .{ girth(low) + 0.045, low - 0.05 }, .{ girth(low) + 0.045, low + 0.05 }, .{ girth(low) - 0.02, low + 0.08 } }, sides, dim(white, 0.9), 0, 5);
    }

    k.layer = k.metal;
    spun(&.{ .{ girth(18.2), 17.8 }, .{ 2.5, 18.2 }, .{ 2.95, 18.62 }, .{ 3.1, 18.7 }, .{ 3.1, 18.95 }, .{ 1.5, 18.98 } }, sides, dark, 0, 1);
    spun(&.{ .{ 1.55, 18.9 }, .{ 1.55, 19.6 }, .{ 1.6, 19.62 }, .{ 1.6, 19.7 }, .{ 1.45, 19.72 } }, sides / 2, red, 0, 1);
    spun(&.{ .{ 1.5, 21.6 }, .{ 1.95, 21.6 }, .{ 1.95, 21.7 }, .{ 1.72, 22.0 }, .{ 1.42, 22.4 }, .{ 1.1, 22.7 }, .{ 0.62, 22.96 }, .{ 0.25, 23.1 }, .{ 0.24, 23.3 }, .{ 0.32, 23.45 }, .{ 0.24, 23.62 }, .{ 0.02, 23.9 } }, sides / 2, red, 0, 1);
    k.layer = k.glass;
    spun(&.{ .{ 1.46, 19.7 }, .{ 1.46, 21.65 } }, 16, .{ 96, 124, 138 }, 0, 1);
    k.layer = k.plaster;
    spun(&.{ .{ 2.86, 18.95 }, .{ 2.6, 19.12 }, .{ 2.1, 19.18 }, .{ 1.56, 19.12 } }, sides, .{ 212, 221, 234 }, 0.05, 9);
    spun(&.{ .{ 1.7, 22.03 }, .{ 1.5, 22.4 }, .{ 1.1, 22.82 }, .{ 0.6, 23.08 }, .{ 0.24, 23.2 } }, sides / 2, .{ 212, 221, 234 }, 0.03, 9);

    if (k.fast) return;

    k.layer = k.glass;
    spun(&.{ .{ 0.02, 19.9 }, .{ 0.3, 20 }, .{ 0.42, 20.2 }, .{ 0.36, 20.34 }, .{ 0.5, 20.5 }, .{ 0.54, 20.7 }, .{ 0.5, 20.9 }, .{ 0.36, 21.06 }, .{ 0.42, 21.2 }, .{ 0.3, 21.4 }, .{ 0.02, 21.5 } }, 28, .{ 214, 206, 168 }, 0, 2);
    k.layer = k.metal;

    for (0..16) |i| {
        const a = std.math.tau * num(i) / 16;
        const c = @cos(a);
        const s = @sin(a);

        k.round(v(c * 1.5, 19.6, s * 1.5), v(c * 1.5, 21.7, s * 1.5), 0.04, 0.04, .{ .sides = 8, .step = 2 }, dark);
        k.beam(v(c * 1.9, 17.9, s * 1.9), v(c * 2.9, 18.62, s * 2.9), up, .{ .w = 0.1, .h = 0.16, .bevel = 0.012 }, dark);
    }

    for (0..40) |i| {
        const a = std.math.tau * num(i) / 40;
        const b = std.math.tau * num(i + 1) / 40;

        k.round(v(@cos(a) * 2.95, 18.9, @sin(a) * 2.95), v(@cos(a) * 2.95, 20, @sin(a) * 2.95), 0.02, 0.02, .{ .sides = 6, .step = 2 }, dark);

        for ([_]f32{ 19.3, 19.65, 20 }) |y| k.round(v(@cos(a) * 2.95, y, @sin(a) * 2.95), v(@cos(b) * 2.95, y, @sin(b) * 2.95), 0.024, 0.024, .{ .sides = 7, .step = 2 }, dark);
    }

    for ([_]f32{ 20.3, 21 }) |y| k.coil(v(0, y, 0), up, 1.5, 0.03, 1, dark);

    for (0..3) |i| {
        const h = 6.2 + 4.2 * num(i);
        const w = 0.6 + 1.5 * num(i);

        k.base = (Set{ .o = at.add(v(@sin(w) * girth(h), h - 0.6, @cos(w) * girth(h))) }).yawed(w);

        const gap = house.Gap{ .at = 0, .half = 0.36, .low = 0, .high = 1.2, .kind = .window };

        house.casing(gap, .{ 176, 172, 162 }, i);
        house.proudWindow(gap, .{ 176, 172, 162 }, .{ 48, 62, 74 }, i, 0.08);
    }

    k.base = .{ .o = at.add(v(0, 1.15, girth(2))) };
    k.layer = k.detail;

    for (0..6) |i| k.beam(v(-0.6 + 0.2 * num(i) + 0.1, 0, 0.12), v(-0.6 + 0.2 * num(i) + 0.1, 2.25, 0.12), v(0, 0, 1), .{ .w = 0.19, .h = 0.06, .bevel = 0.008, .salt = i }, .{ 104, 38, 32 });
    for ([_]f32{ -0.72, 0.72 }) |x| k.beam(v(x, 0, 0.08), v(x, 2.4, 0.08), v(0, 0, 1), .{ .w = 0.2, .h = 0.3, .bevel = 0.02 }, .{ 150, 148, 142 });

    k.beam(v(-0.95, 2.44, 0.12), v(0.95, 2.44, 0.12), up, .{ .w = 0.46, .h = 0.22, .bevel = 0.02 }, .{ 150, 148, 142 });
    k.layer = k.plaster;
    k.pillow(v(0, 2.54, 0.12), .{ .w = 1.9, .d = 0.5, .h = 0.16, .rows = 22, .cols = 10 });
}

pub fn radome(at: Vec3, r: f32) void {
    const lift = 4.4 + r * 0.72;
    const sides: usize = if (k.fast) 14 else if (k.coarse) 28 else 84;
    const shell: Tone = .{ 200, 204, 206 };

    k.base = .{ .o = at };
    k.layer = k.detail;
    spun(&.{ .{ r * 0.86, -2 }, .{ r * 0.82, 4.2 }, .{ r * 0.94, 4.4 }, .{ r * 0.94, 4.75 }, .{ r * 0.7, 4.8 } }, sides, .{ 138, 138, 134 }, 0, 2);
    k.layer = k.plaster;

    var dome: [25][2]f32 = undefined;
    const n: usize = if (k.fast) 9 else 25;

    for (dome[0..n], 0..) |*p, i| {
        const a = -0.8 + (std.math.pi / 2.0 + 0.8) * num(i) / num(n - 1);

        p.* = .{ @max(0.01, r * @cos(a)), lift + r * @sin(a) };
    }

    const cap = n * 7 / 10;

    spun(dome[0 .. cap + 1], sides, shell, 0, 4);

    for (dome[cap..n]) |*p| p.* = .{ p[0] * 1.012, p[1] + 0.05 };

    spun(dome[cap..n], sides, .{ 212, 221, 234 }, 0.03, 6);

    if (k.fast) return;

    k.layer = k.metal;

    const seams = 14;

    for (0..8) |row| {
        const a0 = -0.76 + 1.9 * num(row) / 8;
        const a1 = -0.76 + 1.9 * num(row + 1) / 8;

        for (0..seams) |j| {
            const off = 0.5 * num(row % 2);
            const w = std.math.tau * (num(j) + off) / seams;
            const p = v(@cos(a0) * @cos(w) * r, lift + @sin(a0) * r, @cos(a0) * @sin(w) * r);

            for ([_]f32{ -0.5, 0.5 }) |s| {
                const q = std.math.tau * (num(j) + off + s) / seams;
                const e = v(@cos(a1) * @cos(q) * r, lift + @sin(a1) * r, @cos(a1) * @sin(q) * r);
                const m = p.lerp(e, 0.5).sub(v(0, lift, 0)).normalize().scale(r * 1.003).add(v(0, lift, 0));

                k.round(p.sub(v(0, lift, 0)).scale(1.003).add(v(0, lift, 0)), m, 0.035, 0.035, .{ .sides = 6, .step = 3 }, .{ 158, 164, 168 });
                k.round(m, e.sub(v(0, lift, 0)).scale(1.003).add(v(0, lift, 0)), 0.035, 0.035, .{ .sides = 6, .step = 3 }, .{ 158, 164, 168 });
            }
        }
    }

    for (0..40) |j| {
        const a = std.math.tau * num(j) / 40;
        const b = std.math.tau * num(j + 1) / 40;

        k.round(v(@cos(a) * r * 0.92, 4.75, @sin(a) * r * 0.92), v(@cos(a) * r * 0.92, 5.75, @sin(a) * r * 0.92), 0.02, 0.02, .{ .sides = 6, .step = 2 }, steel);

        for ([_]f32{ 5.25, 5.75 }) |y| k.round(v(@cos(a) * r * 0.92, y, @sin(a) * r * 0.92), v(@cos(b) * r * 0.92, y, @sin(b) * r * 0.92), 0.02, 0.02, .{ .sides = 6, .step = 2 }, steel);
    }

    k.base = .{ .o = at.add(v(0, 0, r * 0.84)) };
    k.bar(.{ -0.7, 0, -0.2 }, .{ 0.7, 2.3, 0.06 }, .{ .w = 0, .h = 0, .bevel = 0.02 }, .{ 74, 86, 92 });
    k.round(v(0.45, 1, 0.06), v(0.45, 1, 0.12), 0.05, 0.05, .{ .sides = 12, .caps = steel }, steel);
    k.layer = k.plaster;
    k.pillow(v(0, 2.3, 0.1), .{ .w = 1.8, .d = 0.9, .h = 0.2, .rows = 20, .cols = 12 });
}

const Pour = struct {
    wide: f32,
    cols: usize,
    seed: f32,
    c: Tone,
    y: f32,
    marks: []const [2]f32,

    pub fn at(q: Pour, i: usize, j: usize) k.Knot {
        const x = -q.wide / 2 + q.wide * num(j) / num(q.cols - 1);
        const y = q.marks[i][0];
        const seam = q.marks[i][1];
        const run = std.math.clamp(1.3 * k.noise(v(x * 1.7 + q.seed, (q.y + y) * 0.05, 7)) + 0.05, 0, 1);
        const lime = std.math.clamp(k.noise(v(x * 2.9 + q.seed, (q.y + y) * 0.09, 17)) - 0.3, 0, 1);
        const mottle = 0.96 + 0.1 * k.noise(v(x * 0.7 + q.seed, (q.y + y) * 0.7, 27)) + 0.07 * k.noise(v(x * 4.1, (q.y + y) * 4.1, 31));
        const course = 0.95 + 0.09 * hash(@intFromFloat(@floor((q.y + y - 0.001) / 2.4) + 40), @intFromFloat(@floor(@abs(q.seed)) + 3));

        return .{ .p = v(x, y, 0.008 * k.noise(v(x * 0.6 + q.seed, y * 0.8, 1)) - 0.035 * seam), .c = blend(blend(dim(q.c, course * mottle * (1 - 0.4 * seam)), .{ 88, 87, 82 }, run * 0.6), .{ 196, 200, 200 }, lime * 0.8) };
    }
};

fn pour(wide: f32, high: f32, seed: f32, y: f32, c: Tone) void {
    var marks: [400][2]f32 = undefined;
    var n: usize = 0;
    const gap: f32 = if (k.fast) 99 else if (k.coarse) 1.2 else 0.24;
    var at: f32 = 0;
    var next = 2.4 - @mod(y, 2.4);

    marks[0] = .{ 0, 0 };
    n = 1;

    while (at < high - 0.001 and n + 6 < marks.len) {
        const stop = if (k.fast) high else @min(high, next);
        const steps = k.count((stop - at) / gap);

        for (1..steps) |i| {
            marks[n] = .{ at + (stop - at) * num(i) / num(steps), 0 };
            n += 1;
        }

        if (stop < high - 0.06) {
            for ([_][2]f32{ .{ -0.022, 0 }, .{ -0.012, 1 }, .{ 0.012, 1 }, .{ 0.022, 0 } }) |m| {
                marks[n] = .{ stop + m[0], m[1] };
                n += 1;
            }
        }

        at = stop;
        next += 2.4;
    }

    marks[n] = .{ high, 0 };
    n += 1;

    const cols: usize = if (k.fast) 2 else k.count(wide / if (k.coarse) @as(f32, 1) else 0.26) + 1;
    const keep = k.layer;

    k.layer = k.plaster;
    k.weave(n, cols, v(0, 0, 1), Pour{ .wide = wide, .cols = cols, .seed = seed, .c = c, .y = y, .marks = marks[0..n] });
    k.layer = keep;

    if (k.fast or k.coarse or wide < 1.2) return;

    for (0..k.count(high / 2.4)) |r| {
        const hole = 1.2 + 2.4 * num(r) - @mod(y, 2.4);

        if (hole < 0.2 or hole > high - 0.2) continue;

        for (0..k.count(wide / 1.2)) |j| {
            const x = -wide / 2 + wide * (num(j) + 0.5) / num(k.count(wide / 1.2));

            k.round(v(x, hole, -0.02), v(x, hole, 0.012), 0.034, 0.03, .{ .sides = 10, .step = 1, .caps = .{ 78, 77, 74 } }, dim(c, 0.86));
        }
    }
}

pub fn dam(x: f32, z0: f32, z1: f32, spill: bool) void {
    const grey: Tone = .{ 142, 142, 138 };
    const pale: Tone = .{ 164, 163, 158 };
    const crest = ledger.dam_crest;
    const wide = z1 - z0;
    const mid = (z0 + z1) / 2;
    const top: f32 = if (spill) 60 else 66.6;
    const steps = [_][4]f32{ .{ -13, 1, 6, 30 }, .{ -9, 1, 30, 50 }, .{ -6, 1, 50, top }, .{ -7, 1.6, 66.6, crest } };

    k.layer = k.detail;

    for (steps, 0..) |s, i| {
        const tone = if (i == 3) pale else grey;

        for ([_]f32{ -1, 1 }) |side| {
            k.base = (Set{ .o = v(x + if (side < 0) s[0] else s[1], s[2], mid) }).yawed(side * std.math.pi / 2.0);

            if (side > 0 and !k.fast) {
                const keep = k.coarse;

                k.coarse = true;
                pour(wide, s[3] - s[2], z0 * 0.37, s[2], tone);
                k.coarse = keep;
            } else pour(wide, s[3] - s[2], z0 * 0.37 + 9, s[2], tone);
        }

        k.base = .{};
        k.flat(.{ v(x + s[0], s[3], z0), v(x + s[1], s[3], z0), v(x + s[1], s[3], z1), v(x + s[0], s[3], z1) }, up, tone);

        if (i > 1) k.flat(.{ v(x + s[0], s[2], z0), v(x + s[1], s[2], z0), v(x + s[1], s[2], z1), v(x + s[0], s[2], z1) }, v(0, -1, 0), dim(tone, 0.6));
        if (i > 1) for ([_]f32{ z0, z1 }) |z| k.flat(.{ v(x + s[0], s[2], z), v(x + s[1], s[2], z), v(x + s[1], s[3], z), v(x + s[0], s[3], z) }, v(0, 0, if (z == z0) -1 else 1), dim(tone, 0.85));

        if (i < 2) {
            k.layer = k.plaster;
            k.base = .{ .o = v(x + (s[0] + steps[i + 1][0]) / 2, s[3] - 0.03, mid) };
            k.pillow(v(0, 0, 0), .{ .w = steps[i + 1][0] - s[0] + 0.2, .d = wide * 1.01, .h = 0.7, .salt = house.saltOf(x, z0) + i, .rows = if (k.fast) 4 else 24, .cols = if (k.fast) 4 else 50, .edge = 8, .ragged = 0.06 });

            if (!k.fast) {
                k.base = .{};
                icicles(v(x + s[0] - 0.06, s[3], z0), v(x + s[0] - 0.06, s[3], z1), house.saltOf(x, z0) + i, 44);
            }

            k.layer = k.detail;
        }
    }

    k.base = .{};
    k.bar(.{ x - 7.7, 6, z0 - 0.6 }, .{ x - 6, 66.6, z0 + 0.6 }, .{ .w = 0, .h = 0, .bevel = if (k.fast) 0 else 0.06, .step = 2.4, .salt = 7, .fade = 0.2 }, pale);

    if (!k.fast) k.bar(.{ x - 7.95, 63.4, z0 - 0.85 }, .{ x - 5.9, 66.5, z0 + 0.85 }, .{ .w = 0, .h = 0, .bevel = 0.1, .step = 1 }, dim(pale, 1.04));

    for ([_]f32{ -6.8, 1.4 }) |o| {
        k.bar(.{ x + o - 0.2, crest, z0 }, .{ x + o + 0.2, crest + 1.0, z1 }, .{ .w = 0, .h = 0, .bevel = if (k.fast) 0 else 0.03, .step = 1.2, .salt = 3 }, pale);
        k.bar(.{ x + o - 0.28, crest + 0.96, z0 }, .{ x + o + 0.28, crest + 1.12, z1 }, .{ .w = 0, .h = 0, .bevel = if (k.fast) 0 else 0.03, .step = 1.2 }, dim(pale, 1.05));

        if (k.fast) continue;

        k.layer = k.plaster;
        k.pillow(v(x + o, crest + 1.1, mid), .{ .w = 0.56, .d = wide, .h = 0.16, .salt = house.saltOf(x + o, z0), .rows = 9, .cols = 50, .edge = 8 });
        k.layer = k.detail;
    }

    if (k.fast) return;

    k.layer = k.metal;
    k.round(v(x - 7.1, crest + 1, z0), v(x - 7.1, crest + 4.6, z0), 0.07, 0.05, .{ .sides = 12, .step = 1 }, steel);
    k.round(v(x - 7.1, crest + 4.6, z0), v(x - 5.8, crest + 5.1, z0), 0.045, 0.045, .{ .sides = 10, .step = 1 }, steel);
    k.bar(.{ x - 6.1, crest + 4.96, z0 - 0.12 }, .{ x - 5.5, crest + 5.1, z0 + 0.12 }, .{ .w = 0, .h = 0, .bevel = 0.03 }, .{ 70, 74, 78 });
}

pub fn rail(a: Vec3, b: Vec3) void {
    const rust: Tone = .{ 112, 82, 64 };

    k.base = .{};
    k.layer = k.metal;

    if (k.fast) return;

    k.beam(a.add(v(0, 0.012, 0)), b.add(v(0, 0.012, 0)), up, .{ .w = 0.2, .h = 0.024, .bevel = 0.004, .step = 1 }, rust);
    k.beam(a.add(v(0, 0.05, 0)), b.add(v(0, 0.05, 0)), up, .{ .w = 0.03, .h = 0.07, .bevel = 0, .step = 2 }, rust);
    k.beam(a.add(v(0, 0.1, 0)), b.add(v(0, 0.1, 0)), up, .{ .w = 0.085, .h = 0.05, .bevel = 0.01, .step = 1 }, .{ 138, 136, 134 });

    const n = k.count(b.sub(a).length() / 0.7);

    for (0..n) |i| {
        const p = a.lerp(b, (num(i) + 0.5) / num(n));

        for ([_]f32{ -1, 1 }) |s| {
            k.bar(.{ p.x + s * 0.09 - 0.045, p.y, p.z - 0.05 }, .{ p.x + s * 0.09 + 0.045, p.y + 0.045, p.z + 0.05 }, .{ .w = 0, .h = 0, .bevel = 0.006 }, dim(rust, 0.8));

            if (!k.coarse) k.round(p.add(v(s * 0.1, 0.04, 0)), p.add(v(s * 0.1, 0.075, 0)), 0.018, 0.018, .{ .sides = 6, .caps = iron }, iron);
        }
    }
}

const Ridge = struct {
    a: [2]f32,
    b: [2]f32,
    na: [2]f32,
    nb: [2]f32,
    ta: f32,
    tb: f32,
    rows: usize,

    const across = [_]f32{ -0.62, -0.5, -0.36, -0.22, -0.08, 0.08, 0.26, 0.46, 0.7, 0.98, 1.3, 1.65, 2.0, 2.4 };
    const lift = [_]f32{ -0.12, 0.14, 0.5, 0.84, 1.0, 1.02, 0.94, 0.8, 0.62, 0.44, 0.28, 0.14, 0.04, -0.12 };

    pub fn at(q: Ridge, i: usize, j: usize) k.Knot {
        const s = num(i) / num(q.rows - 1);
        const ease = s * s * (3 - 2 * s);
        const n = [2]f32{ q.na[0] + (q.nb[0] - q.na[0]) * s, q.na[1] + (q.nb[1] - q.na[1]) * s };
        const x0 = q.a[0] + (q.b[0] - q.a[0]) * s;
        const z0 = q.a[1] + (q.b[1] - q.a[1]) * s;
        const tall = q.ta + (q.tb - q.ta) * ease;
        const body = tall * (0.86 + 0.34 * k.noise(v(x0 * 0.55, 1, z0 * 0.55)) + 0.24 * k.noise(v(x0 * 1.7, 2, z0 * 1.7)));
        const size = @min(1, tall * 3.2);
        const u = across[j] * (0.5 + 0.5 * size) * (0.9 + 0.3 * k.noise(v(x0 * 0.4, 5, z0 * 0.4))) + 0.12 * k.noise(v(x0 * 1.1, 8, z0 * 1.1));
        const x = x0 + n[0] * u;
        const z = z0 + n[1] * u;
        const crust = k.noise(v(x * 3.1, 4, z * 3.1)) * 0.6 + k.noise(v(x * 7.3, 9, z * 7.3)) * 0.4;
        const bump = if (lift[j] > 0) 0.05 * crust * size * (if (across[j] < 0.3) @as(f32, 1.5) else 0.7) else 0;
        const cut = std.math.clamp((0.1 - across[j]) * 2.2, 0, 1);
        const grime = std.math.clamp(cut * (0.5 + 0.9 * k.noise(v(x * 1.9, 12, z * 1.9))), 0, 1);
        const y = house.ground(x, z);

        return .{ .p = v(x, y + lift[j] * body + bump - if (tall < 0.02) @as(f32, 0.08) else 0, z), .c = blend(dim(.{ 184, 204, 217 }, 0.95 + 0.1 * crust), .{ 168, 164, 156 }, grime * 0.62) };
    }
};

pub fn kerb(a: [2]f32, b: [2]f32, na: [2]f32, nb: [2]f32, ta: f32, tb: f32) void {
    if (k.fast) return;

    const long = std.math.hypot(b[0] - a[0], b[1] - a[1]);
    const rows = k.count(long / if (k.coarse) @as(f32, 0.5) else 0.16) + 1;
    const salt = house.saltOf(a[0], a[1]);

    k.base = .{};
    k.layer = k.plaster;
    k.weave(rows, Ridge.across.len, up, Ridge{ .a = a, .b = b, .na = na, .nb = nb, .ta = ta, .tb = tb, .rows = rows });

    for (0..k.count(long * if (k.coarse) @as(f32, 0.5) else 2.2)) |i| {
        const s = hash(salt + i, 201);
        const o = -0.45 - 0.75 * hash(salt + i, 203) * hash(salt + i, 204);
        const size = (0.03 + 0.1 * hash(salt + i, 205) * hash(salt + i, 207)) * @min(1, (ta + tb) * 2);
        const x = a[0] + (b[0] - a[0]) * s + (na[0] + nb[0]) / 2 * o;
        const z = a[1] + (b[1] - a[1]) * s + (na[1] + nb[1]) / 2 * o;

        if (size < 0.02) continue;

        k.boulder(v(x, house.ground(x, z) + size * 0.45, z), .{ .r = v(size * 1.25, size * 0.85, size), .salt = salt + i, .c = .{ 196, 202, 210 }, .rows = 6, .cols = 8, .square = 0.6, .lump = 0.3 });
    }
}

const Drift = struct {
    gate: Vec3,
    reach: f32,
    rows: usize,
    cols: usize,

    pub fn at(q: Drift, i: usize, j: usize) k.Knot {
        const s = num(i) / num(q.rows - 1);
        const t = num(j) / num(q.cols - 1) * 2 - 1;
        const x = q.gate.x + 0.5 - (q.reach + 1.6) * s;
        const climb = @max(0, @min(1, 1 - (q.gate.x - x) / q.reach));
        const ease = climb * climb * (3 - 2 * climb);
        const crown = q.gate.y * (0.92 * climb + 0.08 * ease);
        const skirt = 0.9 + 1.25 * crown;
        const bend = k.noise(v(s * 3.1, if (t < 0) 2 else 7, 4));
        const across = @abs(t) * (3.1 + skirt * (1 + 0.35 * bend));
        const z = q.gate.z + std.math.sign(t) * across;
        const floor = house.ground(x, z);
        const fall = std.math.clamp((across - 2.7) / (skirt * (1 + 0.35 * bend) + 0.4), 0, 1);
        const body = 1 - fall * fall * (3 - 2 * fall);
        const lump = 0.09 * k.noise(v(x * 0.7, 3, z * 0.7)) + 0.035 * k.noise(v(x * 2.3, 6, z * 2.3)) + 0.012 * k.noise(v(x * 7, 1, z * 7));
        const path = std.math.clamp(1.2 - across * 0.9, 0, 1) * (0.5 + 0.5 * k.noise(v(x * 2.6, 9, z * 2.6)));
        const rim: f32 = if (@abs(t) > 0.985 or i + 1 == q.rows) -0.1 else 0.01;
        const y = floor + @max(0, crown - floor) * body + (lump - 0.07 * path) * body + rim;

        return .{ .p = v(x, y, z), .c = blend(blend(.{ 168, 188, 208 }, .{ 190, 206, 219 }, 0.35 + 0.5 * body + 2 * lump), .{ 158, 176, 194 }, path * 0.7) };
    }
};

pub fn drift(gate: Vec3, reach: f32) void {
    const rows: usize = if (k.fast) 8 else if (k.coarse) 28 else 110;
    const cols: usize = if (k.fast) 9 else if (k.coarse) 25 else 100;

    k.base = .{};
    k.layer = k.plaster;
    k.weave(rows, cols, up, Drift{ .gate = gate, .reach = reach, .rows = rows, .cols = cols });
}

pub fn cast(f: parts.Frame, a: [3]f32, b: [3]f32, tone: Tone, topped: bool) void {
    const low = @max(a[1], -3 - f.y);
    const wide = b[0] - a[0];
    const deep = b[2] - a[2];
    const home = house.setOf(f).moved((a[0] + b[0]) / 2, 0, (a[2] + b[2]) / 2);
    const salt = house.saltOf(f.x + a[0], f.z + a[2]);
    const seed = num(salt % 499) * 0.61;

    k.layer = k.detail;

    for (0..4) |i| {
        const run = if (i % 2 == 1) deep else wide;
        const out = (if (i % 2 == 1) wide else deep) / 2;
        var y = low;

        while (y < b[1] - 0.01) {
            const to = if (b[1] - y < 16) b[1] else y + 9.6;

            k.base = home.yawed(num(i) * std.math.pi / 2).moved(0, y, out);
            pour(run, to - y, seed + num(i) * 13, y - low, tone);
            y = to;
        }
    }

    k.base = home;

    for ([_]f32{ low, b[1] }) |y| k.flat(.{ v(-wide / 2, y, -deep / 2), v(wide / 2, y, -deep / 2), v(wide / 2, y, deep / 2), v(-wide / 2, y, deep / 2) }, v(0, if (y == low) -1 else 1, 0), dim(tone, if (y == low) 0.62 else 0.96));

    if (k.fast) return;

    const soft = @min(0.09, @min(wide, deep) * 0.12);

    for ([_]f32{ -1, 1 }) |sx| for ([_]f32{ -1, 1 }) |sz| k.round(v(sx * (wide / 2 - soft * 0.6), low, sz * (deep / 2 - soft * 0.6)), v(sx * (wide / 2 - soft * 0.6), b[1], sz * (deep / 2 - soft * 0.6)), soft, soft, .{ .sides = 10, .step = 2.4 }, dim(tone, 1.03));

    if (!topped) return;

    k.layer = k.plaster;
    k.pillow(v(0, b[1] - 0.02, 0), .{ .w = wide * 1.02, .d = deep * 1.02, .h = 0.34, .salt = salt, .rows = k.count(wide * 6) + 8, .cols = k.count(deep * 6) + 8, .edge = if (@max(wide, deep) > 5) 26 else 7, .ragged = 0.02 });
}

pub fn soffit(a: Vec3, b: Vec3) void {
    const long = b.x - a.x;
    const half: f32 = 4.6;
    const paint: Tone = .{ 96, 104, 110 };
    const bays: usize = 4;

    if (k.fast) return;

    for (0..bays) |i| {
        const x = a.x + long * (num(i) + 0.5) / num(bays);
        const next = x + long / num(bays);

        girder(v(x, a.y - 0.62, a.z - half), v(x, a.y - 0.62, a.z + half), v(0, 1.2, 0), 0.34, paint);

        for ([_]f32{ -1, 1 }) |s| strut(v(x + 0.24, a.y - 1.3, a.z + s * (half - 0.35)), v(x + 0.24, a.y - 0.5, a.z + s * (half - 1.5)), 0.05, paint);

        if (i % 2 == 0) {
            strut(v(x, a.y - 1.28, a.z - half + 0.4), v(next, a.y - 1.28, a.z + half - 0.4), 0.055, paint);
            strut(v(x, a.y - 1.4, a.z + half - 0.4), v(next, a.y - 1.4, a.z - half + 0.4), 0.055, paint);
        }
    }

    for ([_]f32{ -3, -1, 1, 3 }) |o| girder(v(a.x, a.y - 0.3, a.z + o), v(b.x, a.y - 0.3, a.z + o), v(0, 0.56, 0), 0.24, dim(paint, 0.92));

    k.base = .{};
    k.layer = k.metal;
    k.round(v(a.x, a.y - 0.85, a.z + 2), v(b.x, a.y - 0.85, a.z + 2), 0.11, 0.11, .{ .sides = 12, .step = 1.2 }, .{ 88, 92, 94 });
    k.round(v(a.x + 1, a.y + 0.1, a.z - half + 0.25), v(a.x + 1, a.y - 1.4, a.z - half + 0.25), 0.07, 0.07, .{ .sides = 10, .step = 0.5 }, .{ 92, 80, 70 });

    const salt = house.saltOf(a.x, a.z);

    for ([_]f32{ -1, 1 }) |s| icicles(v(a.x, a.y + 0.01, a.z + s * half), v(b.x, a.y + 0.01, a.z + s * half), salt, 70);
}

pub fn interior(hw: f32, hd: f32, tall: f32, pitch: f32, bays: usize, framed: bool, salt: usize) void {
    const home = k.base;
    const tone: Tone = if (framed) .{ 112, 118, 122 } else .{ 134, 104, 76 };
    const post: f32 = if (framed) 0.2 else 0.24;
    const crown = tall + hw * pitch - 0.42;
    const eave = tall - 0.32;

    k.layer = if (framed) k.metal else k.detail;

    for (0..bays + 1) |i| {
        const z = -hd + 0.2 + (2 * hd - 0.4) * num(i) / num(bays);

        for ([_]f32{ -1, 1 }) |s| {
            k.beam(v(s * (hw - 0.1), 0, z), v(s * (hw - 0.1), eave, z), v(0, 0, 1), .{ .w = post, .h = post, .bevel = 0.014, .step = 1, .salt = salt + i, .fade = 0.2 }, tone);
            k.beam(v(s * (hw - 0.05), eave, z), v(0, crown, z), v(0, 0, 1), .{ .w = post * 1.2, .h = post * 0.8, .bevel = 0.014, .step = 1.2, .salt = salt + i + 9, .fade = 0.2 }, tone);
            k.beam(v(s * (hw - 0.1), eave - 1.1, z), v(s * (hw - 1.3), eave + 1.2 * pitch - 0.1, z), v(0, 0, 1), .{ .w = post * 0.6, .h = post * 0.5, .bevel = 0.01, .step = 1, .salt = salt + i + 19 }, tone);
        }

        if (i == 0 or i == bays) continue;

        k.beam(v(-hw, eave, z), v(hw, eave, z), up, .{ .w = post * 0.7, .h = post, .bevel = 0.012, .step = 1, .salt = salt + i + 29, .fade = 0.2 }, dim(tone, 0.94));

        for ([_]f32{ -0.5, 0, 0.5 }) |s| k.beam(v(s * hw, eave, z), v(s * hw, crown - @abs(s) * (crown - eave), z), v(0, 0, 1), .{ .w = post * 0.5, .h = post * 0.5, .bevel = 0.01, .step = 1 }, dim(tone, 0.94));

        for ([_]f32{ -0.42, 0.42 }) |s| lamp(v(s * hw, eave - 0.1, z), home);

        k.base = home;
        k.layer = if (framed) k.metal else k.detail;
    }

    for ([_]f32{ -1, 1 }) |s| {
        for (0..5) |j| {
            const t = (num(j) + 0.5) / 5;

            k.beam(v(s * hw * (1 - t), eave + (crown - eave) * t + 0.14, -hd), v(s * hw * (1 - t), eave + (crown - eave) * t + 0.14, hd), up, .{ .w = 0.1, .h = 0.14, .bevel = 0.01, .step = 1.4, .salt = salt + j, .fade = 0.2 }, dim(tone, 0.86));
        }

        for ([_]f32{ 0.2, 0.4, 0.8 }) |t| k.beam(v(s * (hw + 0.02), tall * t, -hd), v(s * (hw + 0.02), tall * t, hd), up, .{ .w = 0.1, .h = 0.12, .bevel = 0.01, .step = 1.4, .salt = salt + 50, .fade = 0.2 }, dim(tone, 0.9));
    }

    k.layer = k.detail;

    for (0..3) |i| {
        const z = -hd + (2 * hd) * (num(i) + 0.72) / 3.4;
        const s: f32 = if (i % 2 == 0) -1 else 1;

        k.base = home.moved(s * (hw - 0.02), 0, z).yawed(-s * std.math.pi / 2.0);
        rackOf(salt + i * 7);
    }

    k.base = home;
}

fn lamp(at: Vec3, home: Set) void {
    k.base = home;
    k.layer = k.metal;
    k.round(at, at.add(v(0, -0.5, 0)), 0.012, 0.012, .{ .sides = 6, .step = 1 }, iron);
    k.round(at.add(v(0, -0.5, 0)), at.add(v(0, -0.62, 0)), 0.05, 0.08, .{ .sides = 14, .step = 0.1 }, .{ 64, 84, 78 });
    k.round(at.add(v(0, -0.62, 0)), at.add(v(0, -0.78, 0)), 0.08, 0.27, .{ .sides = 20, .step = 0.05, .caps = .{ 238, 226, 190 } }, .{ 64, 84, 78 });
}

fn rackOf(salt: usize) void {
    k.layer = k.detail;
    k.bar(.{ -1.3, 1.0, 0 }, .{ 1.3, 2.05, 0.03 }, .{ .w = 0, .h = 0, .bevel = 0.006, .step = 0.6, .salt = salt }, .{ 146, 122, 92 });

    for ([_]f32{ 0.98, 2.06 }) |y| k.bar(.{ -1.34, y - 0.03, 0 }, .{ 1.34, y + 0.03, 0.06 }, .{ .w = 0, .h = 0, .bevel = 0.008, .salt = salt }, .{ 122, 98, 72 });

    k.layer = k.metal;

    for (0..9) |i| {
        const x = -1.12 + 0.28 * num(i);
        const long = 0.24 + 0.46 * hash(salt + i, 251);
        const grip: Tone = ([_]Tone{ .{ 168, 52, 40 }, .{ 196, 150, 48 }, .{ 58, 82, 104 }, .{ 116, 84, 58 } })[(salt + i) % 4];

        k.round(v(x, 1.92, 0.03), v(x, 1.92, 0.09), 0.008, 0.008, .{ .sides = 6, .step = 1 }, iron);
        k.round(v(x, 1.92, 0.065), v(x, 1.92 - long * 0.5, 0.065), 0.013, 0.013, .{ .sides = 8, .step = 0.3 }, steel);
        k.round(v(x, 1.92 - long * 0.5, 0.065), v(x, 1.92 - long, 0.065), 0.02, 0.018, .{ .sides = 9, .step = 0.2 }, grip);
        k.bar(.{ x - 0.05, 1.89, 0.045 }, .{ x + 0.05, 1.95, 0.085 }, .{ .w = 0, .h = 0, .bevel = 0.008 }, steel);
    }

    k.layer = k.detail;

    for (0..3) |j| k.coil(v(1.75, 1.6 - 0.02 * num(j), 0.08 + 0.05 * num(j)), v(0, 0, 1), 0.26, 0.022, 1, .{ 176, 92, 40 });

    k.round(v(-1.7, 0.1, 0.1), v(-1.7, 0.72, 0.1), 0.085, 0.085, .{ .sides = 16, .step = 0.2, .caps = .{ 150, 36, 30 } }, .{ 176, 40, 32 });
    k.round(v(-1.7, 0.72, 0.1), v(-1.7, 0.84, 0.1), 0.05, 0.02, .{ .sides = 12, .step = 0.1 }, iron);
}

pub fn flood(at: Vec3, yaw: f32) void {
    const salt = house.saltOf(at.x, at.z);

    k.base = (Set{ .o = at }).yawed(yaw);
    k.layer = k.metal;
    k.round(v(0, -0.4, 0), v(0, 11.1, 0), 0.15, 0.085, .{ .sides = if (k.fast) 5 else 18, .step = 0.6, .salt = salt }, .{ 122, 128, 132 });

    if (k.fast) {
        k.bar(.{ -0.95, 10.8, -0.1 }, .{ 0.95, 11.25, 0.25 }, .{ .w = 0, .h = 0, .bevel = 0 }, iron);

        return;
    }

    k.bar(.{ -0.26, 0, -0.26 }, .{ 0.26, 0.03, 0.26 }, .{ .w = 0, .h = 0, .bevel = 0.006 }, steel);
    k.bar(.{ -0.09, 0.8, 0.1 }, .{ 0.09, 1.25, 0.19 }, .{ .w = 0, .h = 0, .bevel = 0.012 }, .{ 104, 110, 108 });

    for ([_]f32{ -1, 1 }) |sx| for ([_]f32{ -1, 1 }) |sz| k.round(v(sx * 0.2, 0.03, sz * 0.2), v(sx * 0.2, 0.08, sz * 0.2), 0.026, 0.026, .{ .sides = 6, .caps = iron }, iron);

    k.bar(.{ -1.05, 10.9, -0.05 }, .{ 1.05, 11.0, 0.05 }, .{ .w = 0, .h = 0, .bevel = 0.01 }, steel);
    k.bar(.{ -0.75, 10.35, -0.04 }, .{ 0.75, 10.43, 0.04 }, .{ .w = 0, .h = 0, .bevel = 0.01 }, steel);

    const crown = k.base;

    for ([_][2]f32{ .{ -0.8, 11.0 }, .{ 0, 11.0 }, .{ 0.8, 11.0 }, .{ -0.45, 10.43 }, .{ 0.45, 10.43 } }) |p| {
        const down = v(0, -0.55, 0.83);

        k.base = crown.moved(p[0], p[1] + 0.22, 0.12);
        k.layer = k.metal;
        k.beam(v(0, 0, 0), down.scale(0.2), up, .{ .w = 0.46, .h = 0.34, .bevel = 0.02, .step = 1 }, .{ 58, 62, 66 });
        k.beam(down.scale(0.2), down.scale(0.23), up, .{ .w = 0.4, .h = 0.28, .bevel = 0.006, .step = 1 }, .{ 226, 228, 222 });
        for ([_]f32{ -0.26, 0.26 }) |x| k.bar(.{ x - 0.015, -0.24, -0.02 }, .{ x + 0.015, 0.06, 0.1 }, .{ .w = 0, .h = 0, .bevel = 0.004 }, steel);
        k.layer = k.plaster;
        k.pillow(v(0, 0.13, 0.04), .{ .w = 0.44, .d = 0.24, .h = 0.09, .salt = salt, .rows = 10, .cols = 8, .edge = 3 });
    }

    k.base = .{ .o = at };
    k.mound(v(0, -0.04, 0), 0.7, 0.2, salt, 0.2, null);
}

pub fn glim(at: Vec3) void {
    if (k.fast) return;

    k.base = .{ .o = at };
    k.layer = k.metal;
    k.round(v(0, -0.1, 0), v(0, 0.34, 0), 0.03, 0.03, .{ .sides = 10, .step = 0.2 }, .{ 208, 150, 40 });
    k.round(v(0, 0.34, 0), v(0, 0.4, 0), 0.085, 0.085, .{ .sides = 16, .step = 0.1, .caps = iron }, .{ 208, 150, 40 });
    k.round(v(0, 0.4, 0), v(0, 0.53, 0), 0.07, 0.045, .{ .sides = 16, .step = 0.04, .caps = .{ 236, 238, 232 } }, .{ 232, 234, 226 });
    k.mound(v(0, -0.03, 0), 0.4, 0.1, house.saltOf(at.x, at.z), 0.2, null);
}

fn bowl(wide: f32, tall: f32, u: f32, t: f32) Vec3 {
    return v(u * wide / 2, 2 + (tall - 2) * t, 1.9 * u * u + 2.3 * (t - 0.25) * (t - 0.25));
}

const Pan = struct {
    wide: f32,
    tall: f32,
    u0: f32,
    u1: f32,
    t0: f32,
    t1: f32,
    rows: usize,
    cols: usize,
    back: f32,
    c: Tone,
    seed: f32,

    pub fn at(q: Pan, i: usize, j: usize) k.Knot {
        const u = q.u0 + (q.u1 - q.u0) * num(j) / num(q.cols - 1);
        const t = q.t0 + (q.t1 - q.t0) * num(i) / num(q.rows - 1);
        const p = bowl(q.wide, q.tall, u, t);
        const run = std.math.clamp(1.4 * k.noise(v(p.x * 2.1 + q.seed, p.y * 0.25, 3)), 0, 1);

        return .{ .p = p.add(v(0, 0, 0.012 * k.noise(v(p.x, p.y, q.seed)) - q.back)), .c = blend(dim(q.c, 0.93 + 0.12 * k.noise(v(p.x * 0.8, p.y * 0.8, 6))), .{ 134, 120, 104 }, run * 0.45) };
    }
};

pub fn dish(f: parts.Frame, wide: f32, tall: f32) void {
    const home = house.setOf(f);
    const face: Tone = .{ 184, 187, 184 };
    const frame: Tone = .{ 104, 110, 112 };
    const across: usize = if (k.fast) 5 else 8;
    const high: usize = if (k.fast) 3 else 6;
    const salt = house.saltOf(f.x, f.z);

    for (0..high) |r| {
        for (0..across) |c| {
            const rows: usize = if (k.fast) 2 else if (k.coarse) 5 else 14;
            const seam: f32 = if (k.fast) 0 else 0.0016;

            k.base = home;
            k.layer = k.metal;

            for ([_]f32{ 0, 0.06 }) |back| k.weave(rows, rows, v(0, 0, if (back > 0) -1 else 1), Pan{ .wide = wide, .tall = tall, .u0 = num(c) / num(across) * 2 - 1 + seam, .u1 = num(c + 1) / num(across) * 2 - 1 - seam, .t0 = num(r) / num(high) + seam, .t1 = num(r + 1) / num(high) - seam, .rows = rows, .cols = rows, .back = back, .c = dim(if (back > 0) frame else face, 0.95 + 0.07 * hash(salt + r * 9 + c, 3)), .seed = num(salt % 97) + num(r * 3 + c) });
        }
    }

    if (k.fast) return;

    const Local = struct {
        fn bar(at: Set, a: Vec3, b: Vec3, r: f32, c: Tone) void {
            strut(at.o.add(at.x.scale(a.x)).add(at.y.scale(a.y)).add(at.z.scale(a.z)), at.o.add(at.x.scale(b.x)).add(at.y.scale(b.y)).add(at.z.scale(b.z)), r, c);
        }
    };

    for (0..high + 1) |r| for (0..across * 2) |c| Local.bar(home, bowl(wide, tall, num(c) / num(across) - 1, num(r) / num(high)).sub(v(0, 0, 0.12)), bowl(wide, tall, num(c + 1) / num(across) - 1, num(r) / num(high)).sub(v(0, 0, 0.12)), if (r == 0 or r == high) 0.075 else 0.05, frame);
    for (0..across + 1) |c| for (0..high * 2) |r| Local.bar(home, bowl(wide, tall, num(c) / num(across) * 2 - 1, num(r) / num(high * 2)).sub(v(0, 0, 0.12)), bowl(wide, tall, num(c) / num(across) * 2 - 1, num(r + 1) / num(high * 2)).sub(v(0, 0, 0.12)), 0.06, frame);

    for (0..6) |i| {
        const u = num(i) / 5 * 2 - 1;
        const rear = v(u * wide / 2, 0.4, -3.4);
        const foot = bowl(wide, tall, u, 0).sub(v(0, 0, 0.12));
        const head = bowl(wide, tall, u, 1).sub(v(0, 0, 0.12));
        const mid = bowl(wide, tall, u, 0.5).sub(v(0, 0, 0.12));

        Local.bar(home, v(u * wide / 2, 0.3, 0), foot, 0.14, frame);
        Local.bar(home, rear, head, 0.11, frame);
        Local.bar(home, rear, mid, 0.09, frame);
        Local.bar(home, rear, foot, 0.08, frame);
        Local.bar(home, rear.lerp(head, 0.5), mid, 0.06, frame);
        Local.bar(home, rear.lerp(head, 0.75), bowl(wide, tall, u, 0.75).sub(v(0, 0, 0.12)), 0.05, frame);
        Local.bar(home, rear.lerp(head, 0.75), mid, 0.05, frame);

        if (i == 5) continue;

        const next = v((num(i + 1) / 5 * 2 - 1) * wide / 2, 0.4, -3.4);
        const crown = bowl(wide, tall, num(i + 1) / 5 * 2 - 1, 1).sub(v(0, 0, 0.12));

        Local.bar(home, rear, next, 0.06, frame);
        Local.bar(home, rear.lerp(head, 0.5), next.lerp(crown, 0.5), 0.06, frame);
        Local.bar(home, rear, next.lerp(crown, 0.5), 0.05, frame);
        Local.bar(home, rear.lerp(head, 0.5), next, 0.05, frame);
    }

    const horn = v(0, 2.4, 8.2);

    for ([_]f32{ -1.2, 1.2 }) |x| Local.bar(home, v(x, 0.2, 7.6), horn, 0.08, frame);

    k.base = home;
    k.layer = k.metal;
    k.round(horn, horn.add(v(0, 0.9, -1.6)), 0.18, 0.5, .{ .sides = 26, .step = 0.2, .caps = .{ 52, 54, 58 } }, .{ 196, 74, 34 });
    k.round(horn.sub(v(0, 0.2, -0.36)), horn, 0.14, 0.18, .{ .sides = 18, .step = 0.2, .caps = iron }, iron);
    icicles(bowl(wide, tall, -1, 0), bowl(wide, tall, 0, 0).sub(v(0, 0, 0)), salt, 40);
    icicles(bowl(wide, tall, 0, 0), bowl(wide, tall, 1, 0), salt + 60, 40);

    for (0..across * 2) |c| {
        const p = bowl(wide, tall, num(c) / num(across) - 1, 1);
        const q = bowl(wide, tall, num(c + 1) / num(across) - 1, 1);
        const m = p.lerp(q, 0.5);

        k.base = home.moved(m.x, m.y + 0.02, m.z - 0.08);
        k.layer = k.plaster;
        k.pillow(v(0, 0, 0), .{ .w = q.x - p.x + 0.12, .d = 0.42, .h = 0.2, .salt = salt + c, .rows = 14, .cols = 12, .edge = 6 });
    }

    cast(f, .{ -wide / 2 - 0.5, -1.4, -4 }, .{ wide / 2 + 0.5, 0.35, 0.8 }, .{ 146, 146, 142 }, false);
}
