const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const parts = @import("battle_parts.zig");
const t = @import("battle_fjord_timber.zig");
const forms = @import("battle_fjord_forms.zig");
const ledger = @import("battle_fjord_ledger.zig");

const vec = api.vec;
const num = forms.num;
const jag = forms.jag;
const paint = forms.paint;
const seen = forms.seen;
const small = forms.small;

fn owner() void {
    parts.owner += 1;
}

pub const Shape = struct {
    pub const long: f32 = 78;

    pub fn beam(s: f32) f32 {
        const bow = std.math.clamp((s - 0.62) / 0.38, 0, 1);
        const stern = std.math.clamp((0.12 - s) / 0.12, 0, 1);

        return 7.2 * (1 - bow * bow * 0.985) * (1 - 0.32 * stern * stern);
    }

    pub fn deck(s: f32) f32 {
        return 4.4 + 2.6 * std.math.pow(f32, @max(0, s - 0.5) * 2, 2) + 0.9 * std.math.pow(f32, @max(0, 0.3 - s) * 3.3, 2);
    }

    pub fn skin(s: f32, a: f32) [3]f32 {
        const b = beam(s);
        const d = deck(s) + 1.05;
        const flare = 0.62 + 0.38 * std.math.clamp((s - 0.6) / 0.4, 0, 1);
        const up = @abs(a);
        const y = if (up > 0.45) -1.2 + (d + 1.2) * (up - 0.45) / 0.55 else -4.5 + 3.3 * std.math.pow(f32, up / 0.45, 2);
        const spread = if (up > 0.45) 1 - (1 - flare) * 0.25 * (1 - (up - 0.45) / 0.55) else std.math.pow(f32, up / 0.45, 0.6) * (1 - (1 - flare) * 0.25);
        const rake = 3.6 * std.math.clamp((s - 0.86) / 0.14, 0, 1) * std.math.clamp((y + 1) / 8, 0, 1);

        return .{ b * spread * std.math.sign(a), y, (s - 0.5) * long + rake };
    }
};

pub fn hull(cx: f32, cz: f32) void {
    const rows = 25;
    const cols = 11;
    const long = Shape.long;
    const heel: f32 = 0.085;
    const pose = forms.Pose.turned(vec(cx, 0, cz), 0, 0.066, heel);
    var g: forms.Grid(rows, cols) = .{};

    for (0..rows) |r| {
        const s = num(r) / (rows - 1);
        const b = Shape.beam(s);
        const d = Shape.deck(s) + 1.05;
        const flare = 0.62 + 0.38 * std.math.clamp((s - 0.6) / 0.4, 0, 1);

        for (0..cols) |k| {
            const a = num(k) / (cols - 1) * 2 - 1;
            const up = @abs(a);
            const y = if (up > 0.45) -1.2 + (d + 1.2) * (up - 0.45) / 0.55 else -4.5 + 3.3 * std.math.pow(f32, up / 0.45, 2);
            const spread = if (up > 0.45) 1 - (1 - flare) * 0.25 * (1 - (up - 0.45) / 0.55) else std.math.pow(f32, up / 0.45, 0.6) * (1 - (1 - flare) * 0.25);
            const rake = 3.6 * std.math.clamp((s - 0.86) / 0.14, 0, 1) * std.math.clamp((y + 1) / 8, 0, 1);

            g.p[r][k] = pose.put(.{ b * spread * std.math.sign(a), y, (s - 0.5) * long + rake });

            const streak = jag(r * 13 + k * 5, 101);
            const top = std.math.clamp((y - d + 2.4) / 1.2, 0, 1);
            const low = std.math.clamp((1.9 - g.p[r][k].y) / 1.8, 0, 1);
            var c = api.mix3(.{ 104, 60, 44 }, .{ 74, 46, 38 }, streak);

            c = api.mix3(c, .{ 62, 70, 76 }, top * (0.35 + 0.6 * jag(r * 7 + k, 103)));
            g.c[r][k] = api.mix3(c, .{ 176, 200, 216 }, low * (0.55 + 0.4 * streak));
        }

        if (r >= 9 and r <= 11) {
            for (7..9) |k| g.hole[r][k] = !(r == 11 and k == 8);
        }
    }

    owner();
    t.claim(cx, cz, 0, 18, long + 4);
    ledger.note(.{ .wreck = .{ .at = pose.at, .x = pose.x, .y = pose.y, .z = pose.z } });

    const before = t.swap(.swapped);

    g.lay(null, 1, seen(paint(forms.plate, t.rust)));

    var lining = g;

    for (&lining.c) |*row| {
        for (row) |*c| c.* = .{ 46, 38, 36 };
    }

    var inward: forms.Grid(rows, cols) = lining;

    for (0..rows) |r| {
        for (0..cols) |k| inward.p[r][k] = lining.p[r][k].lerp(pose.put(.{ 0, 1.6, (num(r) / (rows - 1) - 0.5) * long }), 0.02);
    }

    flip(rows, cols, &inward);

    for (9..13) |r| {
        const s = num(r) / (rows - 1) - 0.01;
        var last: ?api.Vec3 = null;

        for (5..cols) |k| {
            const p = lining.p[r][k].lerp(pose.put(.{ 0, 1.6, (s - 0.5) * long }), 0.05);

            if (last) |l| forms.rod(l, p, 0.13, paint(forms.plate, .{ 88, 56, 44 }));

            last = p;
        }
    }

    for ([_]usize{ 0, 1, cols - 2, cols - 1 }) |k| {
        for (0..rows - 1) |r| {
            const inner = k == 1 or k == cols - 2;
            const p = if (inner) g.p[r][k].lerp(g.p[r][if (k == 1) 0 else cols - 1], 0.35) else g.p[r][k];
            const q = if (inner) g.p[r + 1][k].lerp(g.p[r + 1][if (k == 1) 0 else cols - 1], 0.35) else g.p[r + 1][k];

            forms.rod(p, q, if (inner) 0.13 else 0.09, paint(forms.plate, if (inner) .{ 84, 54, 44 } else .{ 58, 48, 46 }));
        }
    }

    for (0..9) |i| {
        const r = 12 + i;

        for ([_]usize{ 1, cols - 2 }) |k| {
            const end: usize = if (k == 1) 0 else cols - 1;
            const p = g.p[r][k].lerp(g.p[r + 1][k], 0.5).lerp(g.p[r][end].lerp(g.p[r + 1][end], 0.5), 0.05);
            const out = pose.x.scale(if (k == 1) -1 else 1);

            forms.tube(8, p.sub(out.scale(0.1)), p.add(out.scale(0.09)), 0.4, 0.36, paint(forms.plate, .{ 74, 60, 54 }));
            forms.disc(8, p.add(out.scale(0.07)), out, 0.3, paint(forms.glass, .{ 34, 42, 48 }));
        }
    }

    for ([_]usize{ 0, cols - 1 }) |end| {
        forms.icicles(g.p[2][end], g.p[11][end], 40 + end);
        forms.icicles(g.p[12][end], g.p[rows - 2][end], 60 + end);
    }

    var floor: forms.Grid(rows - 1, 5) = .{};

    for (0..rows - 1) |r| {
        const s = num(r) / (rows - 1);
        const b = Shape.beam(s) - 0.08;

        for (0..5) |k| {
            const a = num(k) / 2 - 1;

            floor.p[r][k] = pose.put(.{ b * a, Shape.deck(s) + 0.10 * jag(r * 5 + k, 105) + (if (k == 0) @as(f32, 0.42) else if (k == 4) @as(f32, 0.2) else 0), (s - 0.5) * long });
            floor.c[r][k] = if (jag(r * 3 + k, 107) < 0.22 and k > 0 and k < 4) .{ 120, 112, 104 } else t.snow;
        }
    }

    floor.lay(vec(0, 1, 0), 1, seen(paint(forms.drifted, t.snow)));

    for (0..2) |side| {
        const k: f32 = if (side == 0) -1 else 1;
        const col: usize = if (side == 0) 0 else cols - 1;

        for (0..rows - 1) |r| {
            const a = g.p[r][col];
            const b = g.p[r + 1][col];
            const in = pose.x.scale(-k * 0.16);

            forms.flat(.{ a, b, b.add(in), a.add(in) }, vec(0, 1, 0), paint(forms.drifted, t.snow));

            const s0 = num(r) / (rows - 1);
            const s1 = num(r + 1) / (rows - 1);
            const f0 = pose.put(.{ k * (Shape.beam(s0) - 0.16), Shape.deck(s0), (s0 - 0.5) * long });
            const f1 = pose.put(.{ k * (Shape.beam(s1) - 0.16), Shape.deck(s1), (s1 - 0.5) * long });

            forms.flat(.{ f0, f1, b.add(in), a.add(in) }, in, paint(forms.plate, .{ 96, 60, 46 }));
        }
    }

    const house = paint(forms.painted, .{ 170, 164, 150 });

    pose.box(.{ -5.2, 4.2, -33 }, .{ 5.2, 8.9, -18 }, seen(house));
    pose.box(.{ -5.6, 8.9, -33.6 }, .{ 5.6, 9.15, -17.2 }, seen(paint(forms.drifted, t.snow)));
    pose.box(.{ -4.1, 9.1, -30 }, .{ 4.1, 12.3, -20.6 }, seen(shade(house, 1.06)));
    pose.box(.{ -4.6, 12.3, -30.6 }, .{ 4.6, 12.62, -19.8 }, seen(paint(forms.drifted, t.snow)));

    for (0..5) |i| {
        const x = -3.3 + 1.65 * num(i);

        pose.box(.{ x - 0.62, 10.5, -20.64 }, .{ x + 0.62, 11.7, -20.52 }, paint(if (i == 3) forms.smooth else forms.glass, if (i == 3) .{ 24, 26, 30 } else .{ 58, 76, 88 }));
    }

    for (0..4) |i| {
        const z = -31.4 + 3.6 * num(i);

        for ([_]f32{ -5.24, 5.12 }) |x| pose.box(.{ x, 6.4, z - 0.45 }, .{ x + 0.12, 7.4, z + 0.45 }, paint(forms.glass, .{ 40, 50, 58 }));
        for ([_]f32{ -4.14, 4.02 }) |x| {
            if (i > 0) pose.box(.{ x, 10.5, z - 0.7 }, .{ x + 0.12, 11.6, z + 0.7 }, paint(forms.glass, .{ 58, 76, 88 }));
        }
    }

    pose.box(.{ -1.0, 4.4, -18.02 }, .{ 0.1, 6.5, -17.9 }, paint(forms.plate, .{ 60, 52, 48 }));
    forms.tube(10, pose.put(.{ 0, 12.4, -26.5 }), pose.put(.{ 0, 17.2, -27.3 }), 1.5, 1.35, seen(paint(forms.painted, t.barn)));
    forms.tube(10, pose.put(.{ 0, 15.7, -27.05 }), pose.put(.{ 0, 16.5, -27.2 }), 1.53, 1.5, paint(forms.painted, .{ 186, 180, 166 }));
    forms.disc(10, pose.put(.{ 0, 17.2, -27.3 }), pose.y, 1.33, paint(forms.smooth, .{ 28, 26, 26 }));

    const mast = paint(forms.plate, .{ 128, 88, 58 });

    forms.tube(7, pose.put(.{ 0, 4, 2 }), pose.put(.{ 0, 21, 2 }), 0.42, 0.22, seen(mast));
    forms.tube(6, pose.put(.{ 0, 6.2, 2.5 }), pose.put(.{ 2.6, 15.4, 15.5 }), 0.24, 0.13, seen(mast));
    forms.tube(6, pose.put(.{ 0, 6.2, 1.5 }), pose.put(.{ -3.2, 9.6, -13 }), 0.24, 0.13, seen(mast));

    for ([_][6]f32{ .{ 0, 20.6, 2, 2.6, 15.4, 15.5 }, .{ 0, 20.6, 2, 0, 8.0, 42.1 }, .{ 0, 20.6, 2, -6.6, 5.2, 4 }, .{ 0, 20.6, 2, 6.6, 5.2, 4 }, .{ 0, 20.6, 2, -3.2, 9.6, -13 } }) |l| {
        pose.beam(.{ l[0], l[1], l[2] }, .{ l[3], l[4], l[5] }, 0.035, paint(forms.smooth, .{ 60, 50, 44 }));
    }

    for ([_]f32{ -8, 13 }) |z| {
        pose.box(.{ -3, 4.3, z - 3.6 }, .{ 3, 5.35, z + 3.6 }, seen(paint(forms.plate, .{ 108, 66, 48 })));
        pose.box(.{ -2.9, 5.35, z - 3.5 }, .{ 2.6, 5.55, z + 3.4 }, paint(forms.drifted, t.snow));
    }

    forms.tube(8, pose.put(.{ -1.4, 6.3, 30 }), pose.put(.{ 1.4, 6.3, 30 }), 0.55, 0.55, paint(forms.plate, .{ 70, 60, 54 }));

    parts.craft = before;

    const slices = 26;

    for (0..slices) |i| {
        const s = (num(i) + 0.5) / slices;
        const z = cz + (s - 0.5) * long;
        const b = Shape.beam(s);
        const h = long / slices / 2;

        for (0..4) |j| {
            const x = b * (num(j) * 2 - 3) / 4;
            const p = pose.put(.{ x, Shape.deck(s) + 0.04, (s - 0.5) * long });

            forms.mass(p.x - b / 4, -3, z - h, p.x + b / 4, p.y, z + h);
        }

        for ([_]f32{ -1, 1 }) |k| {
            if (k < 0 and s > 0.40 and s < 0.50) continue;

            const p = pose.put(.{ k * b, Shape.deck(s) + 1.05, (s - 0.5) * long });

            forms.mass(p.x - 0.12, -3, z - h, p.x + 0.12, p.y, z + h);
        }
    }

    solid(pose, .{ -5.2, 4.2, -33 }, .{ 5.2, 9.1, -18 });
    solid(pose, .{ -4.1, 9.1, -30 }, .{ 4.1, 12.5, -20.6 });
    solid(pose, .{ -1.4, 12.4, -28.5 }, .{ 1.4, 17, -25.4 });
    solid(pose, .{ -0.4, 4, 1.6 }, .{ 0.4, 20, 2.4 });

    for ([_]f32{ -8, 13 }) |z| solid(pose, .{ -3, 4.2, z - 3.6 }, .{ 3, 5.5, z + 3.6 });

    const gate = pose.put(.{ -Shape.beam(0.45), Shape.deck(0.45), -0.05 * long });
    const reach: f32 = 13;
    var slope: forms.Grid(7, 6) = .{};

    for (0..7) |r| {
        const s = num(r) / 6;

        for (0..6) |k| {
            const a = num(k) / 5 * 2 - 1;
            const x = gate.x + 0.5 - (reach + 0.5) * s;
            const z = gate.z + a * (3.4 + 2.8 * s);
            const crown = gate.y * (1 - s) * (1 - 0.92 * std.math.pow(f32, @abs(a), 4));

            slope.p[r][k] = vec(x, @max(land.height(x, z) - 0.05, crown) + 0.02 + 0.14 * jag(r * 7 + k, 111) * (1 - @abs(a)), z);
            slope.c[r][k] = api.mix3(t.snow, .{ 180, 198, 220 }, @abs(a) * 0.6);
        }
    }

    ledger.note(.{ .drift = .{ .gate = gate, .reach = reach } });

    const plain = t.swap(.swapped);

    slope.lay(vec(0, 1, 0), 1, seen(paint(forms.drifted, t.snow)));
    parts.craft = plain;
    forms.ramp(gate.x - reach, -0.2, gate.z - 3, gate.x + 0.2, gate.y, gate.z + 3, .pos_x);

    for (0..15) |i| {
        const w = num(i) / 15 * std.math.tau;
        const ex = cx + @cos(w) * (9.5 + 3 * jag(i, 115));
        const ez = cz + @sin(w) * (43 + 4 * jag(i, 117));

        if (@abs(ez - gate.z) < 9 and ex < cx) continue;

        forms.iceBlock(ex, ez, 0.8 + 0.9 * jag(i, 119), i * 17 + 3);
    }

    parts.drops.append(std.heap.page_allocator, .{ .pos = pose.put(.{ -3.6, 5, 4 }), .place = 8 }) catch {};
    parts.drops.append(std.heap.page_allocator, .{ .pos = pose.put(.{ 3.6, 5, -14 }), .place = 8 }) catch {};
}

fn flip(comptime rows: usize, comptime cols: usize, g: *forms.Grid(rows, cols)) void {
    for (7..15) |r| {
        for (0..cols - 1) |k| {
            const q = [4]api.Vec3{ g.p[r][k], g.p[r][k + 1], g.p[r + 1][k + 1], g.p[r + 1][k] };
            const mid = q[0].lerp(q[2], 0.5);
            const centre = g.p[r][0].lerp(g.p[r][cols - 1], 0.5);

            forms.flat(q, vec(centre.x, 1.5, mid.z).sub(mid), paint(forms.plate, .{ 50, 42, 40 }));
        }
    }
}

fn shade(c: forms.Coat, k: f32) forms.Coat {
    return forms.shaded(c, k);
}

fn solid(pose: forms.Pose, a: [3]f32, b: [3]f32) void {
    const cy = (a[1] + b[1]) / 2;
    const p = pose.put(.{ a[0], cy, a[2] });
    const q = pose.put(.{ b[0], cy, b[2] });
    const low = pose.put(.{ (a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2 });
    const high = pose.put(.{ (a[0] + b[0]) / 2, b[1], (a[2] + b[2]) / 2 });

    forms.mass(@min(p.x, q.x), low.y, @min(p.z, q.z), @max(p.x, q.x), high.y, @max(p.z, q.z));
}

pub fn beacon(x: f32, z: f32) void {
    const y = land.height(x, z);
    const sides = 16;
    const white = paint(forms.smooth, .{ 206, 204, 196 });
    const band = paint(forms.smooth, .{ 134, 46, 38 });

    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .beacon = .{ .at = vec(x, y, z) } });
    owner();
    t.claim(x, z, 0, 11, 11);
    forms.lathe(sides, x, y, z, &.{ .{ 5.2, -3 }, .{ 4.9, 0.9 }, .{ 4.7, 1.15 } }, seen(paint(forms.block, .{ 118, 116, 114 })));
    forms.lathe(sides, x, y, z, &.{ .{ 4.75, 1.13 }, .{ 4.1, 1.42 }, .{ 3.2, 1.3 } }, paint(forms.drifted, t.snow));

    var i: usize = 0;

    while (i < 5) : (i += 1) {
        const y0 = 1.1 + 3.5 * num(i);
        const y1 = y0 + 3.5;

        forms.lathe(sides, x, y, z, &.{ .{ girth(y0), y0 }, .{ girth(y1), y1 } }, seen(if (i == 1 or i == 3) band else white));
    }

    forms.lathe(sides, x, y, z, &.{ .{ girth(18.6), 17.9 }, .{ 3.0, 18.7 }, .{ 3.1, 18.95 }, .{ 1.6, 19.0 } }, seen(paint(forms.painted, .{ 52, 54, 58 })));
    forms.lathe(sides, x, y, z, &.{ .{ 2.75, 18.98 }, .{ 2.2, 19.16 }, .{ 1.6, 19.12 } }, paint(forms.drifted, t.snow));
    forms.lathe(8, x, y, z, &.{ .{ 1.55, 18.9 }, .{ 1.55, 19.6 } }, seen(band));
    forms.lathe(8, x, y, z, &.{ .{ 1.48, 19.6 }, .{ 1.48, 21.7 } }, seen(paint(forms.glass, .{ 96, 124, 138 })));
    forms.lathe(10, x, y, z, &.{ .{ 1.2, 21.68 }, .{ 1.95, 21.6 } }, seen(paint(forms.painted, .{ 60, 60, 62 })));
    forms.lathe(10, x, y, z, &.{ .{ 1.95, 21.6 }, .{ 1.7, 22.0 }, .{ 1.1, 22.7 }, .{ 0.25, 23.1 }, .{ 0.2, 23.7 }, .{ 0.0, 23.9 } }, seen(band));
    forms.lathe(10, x, y, z, &.{ .{ 1.62, 22.16 }, .{ 1.04, 22.86 }, .{ 0.27, 23.2 } }, paint(forms.drifted, t.snow));

    for (0..8) |k| {
        const w = std.math.tau * num(k) / 8;
        const c = @cos(w);
        const s = @sin(w);

        forms.rod(vec(x + c * 1.5, y + 19.6, z + s * 1.5), vec(x + c * 1.5, y + 21.7, z + s * 1.5), 0.05, paint(forms.painted, .{ 60, 60, 62 }));
        forms.rod(vec(x + c * 2.95, y + 18.9, z + s * 2.95), vec(x + c * 2.95, y + 20.0, z + s * 2.95), 0.035, small(paint(forms.painted, .{ 60, 60, 62 })));
    }

    for ([_]f32{ 19.5, 20.0 }) |h| ring(vec(x, y + h, z), 2.95, 0.035, small(paint(forms.painted, .{ 60, 60, 62 })));

    for (0..3) |k| {
        const h = 6.2 + 4.2 * num(k);
        const w = 0.6 + 1.5 * num(k);
        const r = girth(h) + 0.02;
        const pose = forms.Pose.turned(vec(x + @sin(w) * r, y + h, z + @cos(w) * r), w, 0, 0);

        pose.box(.{ -0.42, -0.65, -0.3 }, .{ 0.42, 0.65, 0.05 }, paint(forms.smooth, .{ 176, 172, 162 }));
        pose.box(.{ -0.28, -0.5, -0.2 }, .{ 0.28, 0.5, 0.08 }, paint(forms.glass, .{ 48, 62, 74 }));
        pose.box(.{ -0.46, 0.65, -0.3 }, .{ 0.46, 0.76, 0.12 }, small(paint(forms.drifted, t.snow)));
    }

    const door = forms.Pose.turned(vec(x, y + 1.1, z + girth(2)), 0, 0, 0);

    door.box(.{ -0.85, 0, -0.5 }, .{ 0.85, 2.55, 0.12 }, paint(forms.block, .{ 118, 116, 114 }));
    door.box(.{ -0.6, 0.02, -0.4 }, .{ 0.6, 2.25, 0.16 }, paint(forms.board, .{ 104, 38, 32 }));
    door.box(.{ -1.0, 2.55, -0.5 }, .{ 1.0, 2.76, 0.3 }, paint(forms.drifted, t.snow));
    forms.mass(x - 3.4, y - 3, z - 3.4, x + 3.4, y + 1.2, z + 3.4);
    forms.mass(x - 4.5, y - 3, z - 2, x + 4.5, y + 1.2, z + 2);
    forms.mass(x - 2, y - 3, z - 4.5, x + 2, y + 1.2, z + 4.5);
    forms.mass(x - 2.3, y, z - 2.3, x + 2.3, y + 19, z + 2.3);
    forms.mass(x - 1.3, y + 19, z - 1.3, x + 1.3, y + 23, z + 1.3);
}

pub fn girth(h: f32) f32 {
    const s = std.math.clamp((h - 1.1) / 17.5, 0, 1);

    return 3.15 - 1.5 * s + 0.35 * s * s;
}

pub fn ring(at: api.Vec3, r: f32, thick: f32, c: forms.Coat) void {
    const n = 12;

    for (0..n) |i| {
        const a = std.math.tau * num(i) / n;
        const b = std.math.tau * num(i + 1) / n;

        forms.rod(at.add(vec(@cos(a) * r, 0, @sin(a) * r)), at.add(vec(@cos(b) * r, 0, @sin(b) * r)), thick, c);
    }
}

pub fn radome(x: f32, z: f32, r: f32) void {
    const y = land.height(x, z);
    const lift = 4.4 + r * 0.72;
    const sides = 14;
    var profile: [9][2]f32 = undefined;

    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .radome = .{ .at = vec(x, y, z), .r = r } });
    owner();
    t.claim(x, z, 0, r * 2, r * 2);

    for (&profile, 0..) |*p, i| {
        const a = -0.8 + (std.math.pi / 2.0 + 0.8) * num(i) / 8;

        p.* = .{ r * @cos(a), lift + r * @sin(a) };
    }

    profile[8][0] = 0.01;
    forms.lathe(sides, x, y, z, &.{ .{ r * 0.86, -2 }, .{ r * 0.82, 4.2 }, .{ r * 0.94, 4.4 }, .{ r * 0.94, 4.75 }, .{ r * 0.7, 4.8 } }, seen(paint(forms.cast, .{ 138, 138, 134 })));
    forms.lathe(sides, x, y, z, profile[0..7], seen(paint(forms.smooth, .{ 204, 208, 210 })));
    forms.lathe(sides, x, y, z, profile[6..9], seen(paint(forms.drifted, t.snow)));

    for (0..sides) |i| {
        const a = std.math.tau * num(i) / sides;

        for (0..7) |k| {
            const b = std.math.tau * (num(i) + if ((i + k) % 2 == 0) @as(f32, 0) else 0) / sides;
            const p = vec(x + @cos(a) * profile[k][0] * 1.004, y + profile[k][1], z + @sin(a) * profile[k][0] * 1.004);
            const q = vec(x + @cos(b) * profile[k + 1][0] * 1.004, y + profile[k + 1][1], z + @sin(b) * profile[k + 1][0] * 1.004);

            forms.rod(p, q, 0.09, seen(paint(forms.painted, .{ 132, 141, 148 })));
        }
    }

    const door = forms.Pose.turned(vec(x, y, z + r * 0.84), 0, 0, 0);

    door.box(.{ -0.7, 0, -0.4 }, .{ 0.7, 2.3, 0.1 }, paint(forms.painted, .{ 74, 86, 92 }));
    door.box(.{ -0.9, 2.3, -0.4 }, .{ 0.9, 2.5, 0.5 }, paint(forms.drifted, t.snow));

    for ([_]f32{ 0.62, 0.86 }) |k| {
        const o = @sqrt(1 - k * k);

        forms.mass(x - r * 0.9 * k, y - 2, z - r * 0.9 * o, x + r * 0.9 * k, y + lift + r * 0.7, z + r * 0.9 * o);
        forms.mass(x - r * 0.9 * o, y - 2, z - r * 0.9 * k, x + r * 0.9 * o, y + lift + r * 0.7, z + r * 0.9 * k);
    }
}

pub fn billboard(x: f32, z: f32, q: u2, wide: f32, tall: f32) void {
    const f = parts.Frame{ .x = x, .z = z, .y = land.height(x, z) - 0.2, .q = q };
    const rows = 7;
    const cols = 11;
    const face = paint(forms.painted, .{ 188, 190, 186 });
    const strut = paint(forms.painted, .{ 104, 110, 112 });
    var g: forms.Grid(rows, cols) = .{};

    owner();
    t.claim(x, z, q, wide, 8);
    ledger.note(.{ .dish = .{ .f = f, .wide = wide, .tall = tall } });

    const before = t.swap(.swapped);

    defer parts.craft = before;

    for (0..rows) |r| {
        const v = num(r) / (rows - 1);

        for (0..cols) |k| {
            const u = num(k) / (cols - 1) * 2 - 1;

            g.p[r][k] = f.at(u * wide / 2, 2 + (tall - 2) * v, 1.9 * u * u + 2.3 * (v - 0.25) * (v - 0.25));
            g.c[r][k] = shade(face, 0.86 + 0.16 * jag(r * 11 + k, 121) - 0.14 * (1 - v)).color;
        }
    }

    const front = f.at(0, 0, 1).sub(f.at(0, 0, 0));

    g.lay(front, 1, seen(face));

    for (&g.c) |*row| {
        for (row) |*c| c.* = .{ 96, 104, 108 };
    }

    g.lay(front.neg(), 2, seen(paint(forms.painted, .{ 96, 104, 108 })));

    for (0..rows - 1) |r| {
        for ([_]usize{ 0, cols - 1 }) |k| forms.rod(g.p[r][k], g.p[r + 1][k], 0.09, strut);
    }

    for (0..cols - 1) |k| {
        for ([_]usize{ 0, rows - 1 }) |r| forms.rod(g.p[r][k], g.p[r][k + 1], 0.09, strut);
    }

    var i: usize = 0;

    while (i < cols) : (i += 2) {
        const u = num(i) / (cols - 1) * 2 - 1;
        const base = f.at(u * wide / 2, 0.4, -3.4);
        const mid = g.p[3][i].add(front.scale(-0.1));
        const head = g.p[rows - 1][i].add(front.scale(-0.1));
        const foot = g.p[0][i].add(front.scale(-0.1));

        forms.rod(f.at(u * wide / 2, 0.3, 0), foot, 0.14, seen(strut));
        forms.rod(base, head, 0.11, seen(strut));
        forms.rod(base, mid, 0.08, strut);
        forms.rod(base, foot, 0.07, strut);

        if (i + 2 < cols) {
            const next = f.at((num(i + 2) / (cols - 1) * 2 - 1) * wide / 2, 0.4, -3.4);

            forms.rod(base, next, 0.06, strut);
            forms.rod(base.lerp(head, 0.5), next, 0.05, strut);
        }
    }

    for (0..cols - 1) |k| {
        const a = g.p[rows - 1][k];
        const b = g.p[rows - 1][k + 1];
        const up = vec(0, 0.22, 0);
        const back = front.scale(-0.35);

        forms.flat(.{ a.add(up), b.add(up), b.add(back), a.add(back) }, vec(0, 1, 0), paint(forms.drifted, t.snow));
        forms.flat(.{ a, b, b.add(up), a.add(up) }, front, small(paint(forms.drifted, t.snow)));
    }

    forms.icicles(g.p[0][0], g.p[0][cols - 1], @intFromFloat(@abs(x)));

    const horn = f.at(0, 2.4, 8.2);

    forms.rod(f.at(-1.2, 0.2, 7.6), horn, 0.08, strut);
    forms.rod(f.at(1.2, 0.2, 7.6), horn, 0.08, strut);
    forms.tube(6, horn, horn.add(f.at(0, 0.9, -1.6).sub(f.at(0, 0, 0))), 0.18, 0.5, paint(forms.painted, t.signal));
    f.put(.{ -wide / 2 - 0.5, -1.4, -4 }, .{ wide / 2 + 0.5, 0.35, 0.8 }, .concrete, t.concrete, .{});

    const span = f.span(.{ -wide / 2, 0, -0.4 }, .{ wide / 2, tall, 1.2 });

    forms.mass(span[0].x, span[0].y, span[0].z, span[1].x, span[1].y, span[1].z);
}

pub const ice_steps = [_][2]f32{ .{ -3.0, 60.5 }, .{ -5.9, 60.7 }, .{ -7.0, 58.4 }, .{ -7.4, 53.5 }, .{ -8.0, 50.6 }, .{ -10.0, 48.6 }, .{ -10.6, 41 }, .{ -11.2, 33.4 }, .{ -13.8, 30.6 }, .{ -15.0, 26 }, .{ -16.6, 20.4 }, .{ -24, 13.2 } };

pub fn curtain(z0: f32, z1: f32) void {
    const rows = 12;
    const cols = 25;
    const steps: [rows][2]f32 = ice_steps;
    var g: forms.Grid(rows, cols) = .{};

    for (0..rows) |r| {
        for (0..cols) |k| {
            const s = num(k) / (cols - 1);
            const z = z0 + (z1 - z0) * s;
            const edge = std.math.clamp(@min(s, 1 - s) * 9, 0, 1);
            const fold = 0.5 + 0.5 * @sin(num(k) * 2.2 + 1.3 * @sin(num(r) * 0.35 + num(k) * 0.3));
            const bulge = if (r == 0) 0 else (fold * 1.7 + 1.5 * jag(k * 3 + r / 3, 131)) * edge * (0.45 + 0.55 * num(r) / rows);
            const x = land.arch(z) + steps[r][0] - bulge - (if (r == rows - 1) 3.5 * jag(k, 133) else 0);
            const y = if (r == rows - 1) land.height(x, z) - 0.15 else if (r == rows - 2) @max(steps[r][1], land.height(x, z) + 1.2) else steps[r][1] + 0.7 * jag(k * 5 + r, 135);

            g.p[r][k] = vec(x, y, z + (jag(k * 7 + r, 137) - 0.5) * 0.7 * edge);

            const deep = 1 - fold;
            const c = api.mix3(.{ 186, 212, 228 }, .{ 92, 156, 196 }, std.math.clamp(deep * 0.9 + 0.35 * jag(k + r * 9, 139) - 0.12, 0, 1));

            g.c[r][k] = if (r <= 1 or r == rows - 1 or r == 5 or r == 8) api.mix3(c, t.snow, 0.55) else c;
        }
    }

    owner();
    ledger.note(.{ .curtain = .{ .z0 = z0, .z1 = z1 } });

    const before = t.swap(.swapped);

    defer parts.craft = before;
    g.lay(vec(-1, 0.35, 0), 1, seen(paint(forms.smooth, t.frozen)));

    for ([_]usize{ 4, 7 }) |r| {
        for (0..cols - 1) |k| {
            if (k == 0 or k == cols - 2) continue;

            for (0..2) |j| {
                const salt = r * 31 + k * 5 + j;
                const p = g.p[r + 1][k].lerp(g.p[r + 1][k + 1], jag(salt, 141)).add(vec(-0.25 - 0.5 * jag(salt, 143), 0.4, 0));
                const drop = 2 + 5.5 * jag(salt, 145);

                forms.tube(5, p, p.sub(vec(0.15, drop, 0)), 0.22 + 0.3 * jag(salt, 147), 0.02, paint(forms.smooth, api.mix3(.{ 190, 216, 230 }, .{ 120, 176, 208 }, jag(salt, 149))));
            }
        }
    }

    for (0..6) |i| {
        const a = z0 + (z1 - z0) * num(i) / 6;
        const b = z0 + (z1 - z0) * num(i + 1) / 6;
        const x = land.arch((a + b) / 2);

        forms.mass(x - 14.5, 8, a, x - 6, 30.6, b);
        forms.mass(x - 9.5, 30, a, x - 6, 50.6, b);
    }
}

pub fn tank(x: f32, z: f32) void {
    const y = land.height(x, z);
    const shell = paint(forms.painted, .{ 190, 190, 184 });

    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .tank = .{ .at = vec(x, y, z) } });
    owner();
    t.claim(x, z, 0, 5, 12);
    forms.tube(12, vec(x, y + 2.4, z - 4.6), vec(x, y + 2.4, z + 4.6), 1.6, 1.6, seen(shell));

    for ([_]f32{ -1, 1 }) |k| {
        forms.tube(12, vec(x, y + 2.4, z + k * 4.6), vec(x, y + 2.4, z + k * 5.05), 1.6, 1.1, seen(shade(shell, 0.92)));
        forms.disc(12, vec(x, y + 2.4, z + k * 5.05), vec(0, 0, k), 1.1, seen(shade(shell, 0.86)));
        forms.tube(12, vec(x, y + 2.4, z + k * 2.9 - 0.12), vec(x, y + 2.4, z + k * 2.9 + 0.12), 1.63, 1.63, paint(forms.painted, t.signal));
        parts.add(.{ .min = vec(x - 1.3, y - 0.6, z + k * 3 - 0.35), .max = vec(x + 1.3, y + 1.3, z + k * 3 + 0.35), .mat = .concrete, .color = t.concrete });
    }

    var g: forms.Grid(6, 5) = .{};

    for (0..6) |r| {
        for (0..5) |k| {
            const a = (num(k) / 4 - 0.5) * 1.7;
            const lift = 1.62 + 0.24 * @cos(a * 1.8) * (0.8 + 0.4 * jag(r, 151));

            g.p[r][k] = vec(x + @sin(a) * lift, y + 2.4 + @cos(a) * lift, z + (num(r) / 5 - 0.5) * 9);
            g.c[r][k] = t.snow;
        }
    }

    g.lay(vec(0, 1, 0), 1, paint(forms.drifted, t.snow));
    forms.rod(vec(x + 1.9, y, z - 0.25), vec(x + 1.5, y + 4, z - 0.25), 0.04, small(paint(forms.painted, t.steel)));
    forms.rod(vec(x + 1.9, y, z + 0.25), vec(x + 1.5, y + 4, z + 0.25), 0.04, small(paint(forms.painted, t.steel)));

    for (0..9) |i| forms.rod(vec(x + 1.9 - 0.04 * num(i), y + 0.4 + 0.42 * num(i), z - 0.25), vec(x + 1.9 - 0.04 * num(i), y + 0.4 + 0.42 * num(i), z + 0.25), 0.03, small(paint(forms.painted, t.steel)));

    forms.mass(x - 1.6, y + 0.8, z - 5, x + 1.6, y + 4, z + 5);
}

pub fn tyre(x: f32, y: f32, z: f32) void {
    const n = 10;
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .tyre = .{ .at = vec(x, y, z) } });

    const rubber = paint(forms.smooth, .{ 38, 38, 40 });

    for (0..n) |i| {
        const a = std.math.tau * num(i) / n;
        const b = std.math.tau * num(i + 1) / n;
        const p = vec(x, y + @cos(a) * 0.52, z + @sin(a) * 0.52);
        const q = vec(x, y + @cos(b) * 0.52, z + @sin(b) * 0.52);

        forms.tube(5, p, q, 0.2, 0.2, rubber);
    }

    forms.rod(vec(x, y + 0.6, z), vec(x + 0.5, y + 1.6, z), 0.03, small(paint(forms.smooth, .{ 120, 108, 88 })));
}

pub fn bollard(x: f32, y: f32, z: f32) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .bollard = .{ .at = vec(x, y, z) } });
    forms.lathe(8, x, y, z, &.{ .{ 0.42, 0 }, .{ 0.4, 0.08 }, .{ 0.2, 0.14 }, .{ 0.18, 0.5 }, .{ 0.32, 0.58 }, .{ 0.3, 0.7 } }, paint(forms.plate, .{ 70, 60, 56 }));
    forms.lathe(8, x, y, z, &.{ .{ 0.31, 0.7 }, .{ 0.22, 0.8 }, .{ 0.01, 0.83 } }, paint(forms.drifted, t.snow));
    forms.mass(x - 0.35, y, z - 0.35, x + 0.35, y + 0.75, z + 0.35);
}

pub fn hut(x: f32, z: f32, yaw: f32, tone: [3]f32) void {
    const y = land.height(x, z);
    const pose = forms.Pose.turned(vec(x, y, z), yaw, 0, 0);
    const wood = paint(forms.board, tone);

    owner();
    t.claim(x, z, 0, 3.6, 3.6);
    ledger.note(.{ .hut = .{ .at = vec(x, y, z), .yaw = yaw, .tone = tone } });

    const before = t.swap(.swapped);

    defer parts.craft = before;
    pose.box(.{ -1.1, 0.14, -1.35 }, .{ 1.1, 2.15, 1.35 }, seen(wood));
    pose.box(.{ -1.25, 0, -1.6 }, .{ -1.0, 0.16, 1.7 }, paint(forms.grain, t.grey_wood));
    pose.box(.{ 1.0, 0, -1.6 }, .{ 1.25, 0.16, 1.7 }, paint(forms.grain, t.grey_wood));
    pose.box(.{ -0.42, 0.2, 1.33 }, .{ 0.42, 1.95, 1.41 }, paint(forms.board, forms.shaded(wood, 0.62).color));
    pose.box(.{ -1.14, 1.2, -0.35 }, .{ -1.09, 1.7, 0.35 }, paint(forms.glass, .{ 60, 76, 88 }));
    pose.box(.{ 1.09, 1.2, -0.35 }, .{ 1.14, 1.7, 0.35 }, paint(forms.glass, .{ 60, 76, 88 }));

    var g: forms.Grid(4, 5) = .{};

    for (0..4) |r| {
        for (0..5) |k| {
            const u = num(k) / 4 * 2 - 1;

            g.p[r][k] = pose.put(.{ u * 1.34, 2.5 - 0.36 * @abs(u) + 0.16 * (1 - u * u), (num(r) / 3 * 2 - 1) * 1.6 });
            g.c[r][k] = t.snow;
        }
    }

    g.lay(vec(0, 1, 0), 1, seen(paint(forms.drifted, t.snow)));

    for ([_]f32{ -1.6, 1.6 }) |e| {
        for (0..4) |k| {
            const p = g.p[if (e < 0) 0 else 3];
            const low = pose.put(.{ (num(k) / 2 - 1) * 1.34, 2.05, e });
            const next = pose.put(.{ (num(k + 1) / 2 - 1) * 1.34, 2.05, e });

            forms.flat(.{ low, next, p[k + 1], p[k] }, pose.z.scale(e), paint(forms.drifted, .{ 186, 202, 222 }));
        }
    }

    for ([_]usize{ 0, 4 }) |k| {
        for (0..3) |r| {
            const drop = vec(0, 0.32, 0);

            forms.flat(.{ g.p[r][k], g.p[r + 1][k], g.p[r + 1][k].sub(drop), g.p[r][k].sub(drop) }, pose.x.scale(if (k == 0) -1 else 1), paint(forms.drifted, .{ 180, 198, 220 }));
        }
    }

    forms.tube(7, pose.put(.{ 0.6, 2.2, -0.8 }), pose.put(.{ 0.6, 3.2, -0.8 }), 0.1, 0.1, paint(forms.plate, .{ 60, 56, 54 }));
    forms.mass(x - 1.25, y, z - 1.25, x + 1.25, y + 2.3, z + 1.25);
}
