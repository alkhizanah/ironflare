const std = @import("std");
const shared = @import("shared");
const k = @import("craft.zig");
const gear = @import("fjordgear.zig");
const ice = @import("fjordice.zig");

const Vec3 = k.Vec3;
const Tone = k.Tone;
const Set = k.Set;
const v = k.v;
const num = k.num;
const hash = k.hash;
const dim = k.dim;
const blend = k.blend;
const battle = shared.maps.battle;
const parts = shared.maps.battle_parts;
const ledger = shared.maps.battle_fjord_ledger;
const timber = ledger.timber;

const snow: Tone = .{ 210, 221, 233 };
const snow_low = timber.snow_edge;
const trodden: Tone = .{ 184, 203, 217 };
const trodden_low: Tone = .{ 160, 184, 206 };
const damp: Tone = .{ 46, 38, 34 };
const iron: Tone = .{ 44, 45, 48 };
const wood: Tone = .{ 128, 112, 94 };
const hemp: Tone = .{ 158, 136, 102 };

pub const Gap = struct { at: f32, half: f32, low: f32, high: f32, kind: enum { window, door, gate } };
pub const Side = struct { half: f32, tall: f32, pitch: f32, gaps: []const Gap, salt: usize };

pub fn saltOf(x: f32, z: f32) usize {
    return @intFromFloat(@abs(x) * 17 + @abs(z) * 29);
}

pub fn setOf(f: parts.Frame) Set {
    const o = f.at(0, 0, 0);

    return .{ .o = o, .x = f.at(1, 0, 0).sub(o), .z = f.at(0, 0, 1).sub(o) };
}

pub fn ground(x: f32, z: f32) f32 {
    return battle.current().?.height(x, z);
}

pub fn build(w: ledger.Work) void {
    k.base = .{};
    k.stain = null;
    k.layer = k.plaster;

    switch (w) {
        .cabin => |c| cabin(c.of, c.f),
        .hall => |c| hall(c.of, c.f),
        .deck => |c| deck(c.x0, c.x1, c.z0, c.z1, c.top),
        .pile => |c| pile(c.foot, c.top, c.wet),
        .brace => |c| {
            k.layer = k.detail;
            k.round(c.a, c.b, 0.075, 0.065, .{ .sides = 9, .step = 0.5, .lump = 0.1, .salt = saltOf(c.a.x, c.a.z), .caps = wood }, timber.tar);
        },
        .rack => |c| rack(c.f, c.long),
        .boat => |c| boat(c.at, c.yaw, c.keel_up, c.tone),
        .bank => |c| bank(c.a, c.b, c.tall, c.wide),
        .fence => |c| gear.fence(c.a, c.b),
        .container => |c| gear.container(c.f, c.tone, c.top),
        .lumber => |c| gear.lumber(c.f, c.wide, c.tall, c.long),
        .arch => |c| gear.arch(c.f, c.wide, c.long, c.tone),
        .crane => |c| gear.crane(c.at, c.tone),
        .pole => |c| gear.mast(c.at),
        .wire => |c| gear.wire(c.a, c.b, c.sag),
        .cradle => |c| gear.cradle(c.at, c.yaw, c.keel_up),
        .tower => |c| gear.tower(c.f),
        .tank => |c| gear.tank(c.at),
        .tyre => |c| gear.tyre(c.at),
        .bollard => |c| gear.bollard(c.at),
        .girder => |c| gear.girder(c.a, c.b, c.tall, c.wide, c.tone),
        .strut => |c| gear.strut(c.a, c.b, c.r, c.tone),
        .strand => |c| gear.strand(c.a, c.b, c.r),
        .clad => |c| gear.clad(c.f, c.a, c.b, c.tone, c.snow),
        .gallery => |c| gear.gallery(c.a, c.b, c.wide, c.tall, c.tone),
        .kerb => |c| gear.kerb(c.a, c.b, c.na, c.nb, c.ta, c.tb),
        .cast => |c| gear.cast(c.f, c.a, c.b, c.tone, c.snow),
        .flood => |c| gear.flood(c.at, c.yaw),
        .glim => |c| gear.glim(c.at),
        .wreck => |c| @import("fjordwreck.zig").build(.{ .o = c.at, .x = c.x, .y = c.y, .z = c.z }),
        .curtain => |c| ice.curtain(c.z0, c.z1),
        .hut => |c| ice.hut(c.at, c.yaw, c.tone),
        .floe => |c| ice.floe(c.at, c.size, c.salt),
        .dish => |c| gear.dish(c.f, c.wide, c.tall),
        .soffit => |c| gear.soffit(c.a, c.b),
        .rail => |c| gear.rail(c.a, c.b),
        .stake => |c| gear.stake(c.at),
        .bale => |c| gear.bale(c.at, c.yaw),
        .hay => |c| gear.hay(c.a, c.b),
        .logs => |c| gear.logs(c.f, c.layers, c.wide, c.long),
        .tent => |c| gear.tent(c.f, c.tone),
        .beacon => |c| gear.beacon(c.at),
        .radome => |c| gear.radome(c.at, c.r),
        .dam => |c| gear.dam(c.x, c.z0, c.z1, c.spill),
        .wheel => |c| gear.wheel(c.at, c.r),
        .parapet => |c| gear.parapet(c.a, c.b, c.side),
        .edge => |c| gear.quayside(c.z0, c.z1, c.top),
        .drift => |c| gear.drift(c.gate, c.reach),
        .stack => |c| stack(c.f, c.x0, c.x1, c.z, c.tall, c.deep),
    }
}

fn cabin(c: timber.Cabin, f: parts.Frame) void {
    const hw = c.w / 2;
    const hd = c.d / 2;
    const salt = saltOf(f.x, f.z);
    const wall = timber.worn(c.wall, c.x, c.z);
    const door = -hw * 0.42;
    const pane = hw * 0.46;
    const front = [2]Gap{ .{ .at = door, .half = 0.62, .low = 0, .high = 2.25, .kind = .door }, .{ .at = pane, .half = 0.6, .low = 0.95, .high = 2.15, .kind = .window } };
    const back = [1]Gap{.{ .at = 0, .half = 0.7, .low = 0.95, .high = 2.15, .kind = .window }};
    const flank = [2]Gap{ .{ .at = -hd * 0.45, .half = 0.6, .low = 0.95, .high = 2.15, .kind = .window }, .{ .at = hd * 0.45, .half = 0.6, .low = 0.95, .high = 2.15, .kind = .window } };
    const home = setOf(f);

    walls(home, hw, hd, c.tall, c.pitch, c.mat, wall, c.trim, .{ &front, &flank, &back, &flank }, salt, f);
    roof(home, hw, hd, c.tall, c.pitch, c.trim, wall, salt);

    if (c.smoke) chimney(home, hw, hd, c.tall, c.pitch, salt);
    if (c.level == null) {
        for (1..4) |i| {
            const wide = if (i == 2) hw else hd;

            drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% @as(u2, @intCast(i)) }, -wide * 1.06, wide * 1.06, if (i == 2) hd else hw, 1.1 + 0.8 * hash(salt + i, 87), 0.45 + 0.5 * hash(salt + i, 89), salt + i);
        }

        if (!k.fast) footing(home, hw, hd, salt);
    } else if (!k.fast) {
        k.base = home;
        k.layer = k.detail;

        for ([_]f32{ -1, 1 }) |s| {
            k.beam(v(-hw - 0.1, -0.13, s * hd), v(hw + 0.1, -0.13, s * hd), v(0, 1, 0), .{ .w = 0.2, .h = 0.26, .bevel = 0.02, .salt = salt }, timber.tar);
            k.beam(v(s * hw, -0.13, -hd - 0.1), v(s * hw, -0.13, hd + 0.1), v(0, 1, 0), .{ .w = 0.2, .h = 0.26, .bevel = 0.02, .salt = salt + 1 }, timber.tar);
        }
    }

    if (k.fast) return;

    k.base = home.moved(door, 0, hd);
    entry(wall, c.trim, salt, c.level == null, -hw - door);
    k.base = home.moved(0, 0, hd);
    hangings(hw, pane, salt);
}

fn hall(s: timber.Hall, f: parts.Frame) void {
    const hw = s.w / 2;
    const hd = s.d / 2;
    const salt = saltOf(f.x, f.z);
    const wall = timber.worn(s.wall, s.x, s.z);
    const front = [1]Gap{.{ .at = 0, .half = s.open, .low = 0, .high = s.h - 0.7, .kind = .gate }};
    const back = [1]Gap{.{ .at = hw * 0.5, .half = 0.7, .low = 0, .high = 2.35, .kind = .door }};
    var left: [12]Gap = undefined;
    var right: [12]Gap = undefined;
    const bays: usize = @min(left.len, @max(2, k.count(s.d / 5.5)));
    const pitch = s.d / num(bays);

    for (0..bays) |i| {
        left[i] = .{ .at = -hd + pitch * (num(i) + 0.5), .half = pitch * 0.24, .low = s.h * 0.45, .high = s.h * 0.75, .kind = .window };
        right[bays - 1 - i] = left[i];
        right[bays - 1 - i].at = -left[i].at;
    }

    const home = setOf(f);

    walls(home, hw, hd, s.h, s.pitch, s.mat, wall, s.trim, .{ &front, right[0..bays], &back, left[0..bays] }, salt, f);
    roof(home, hw, hd, s.h, s.pitch, s.trim, wall, salt);

    if (s.level == null) {
        for (1..4) |i| {
            const wide = if (i == 2) hw else hd;

            drift(.{ .x = f.x, .z = f.z, .y = f.y, .q = f.q +% @as(u2, @intCast(i)) }, if (i == 2) -wide * 0.19 else -wide * 1.04, wide * 1.04, if (i == 2) hd else hw, 1.1 + 0.8 * hash(salt + i, 87), 0.45 + 0.5 * hash(salt + i, 89), salt + i);
        }
    }

    if (k.fast) return;

    k.base = home.moved(0, 0, hd);
    gate(s.open, s.h - 0.7, hw, wall, s.trim, salt, s.mat);
    hoist(s.h + hw * s.pitch, salt);
    k.base = home;
    gear.interior(hw - 0.3, hd - 0.3, s.h, s.pitch, bays, s.mat == .corrugated or s.mat == .concrete, salt);
}

fn walls(home: Set, hw: f32, hd: f32, tall: f32, pitch: f32, mat: parts.Mat, wall: Tone, trim: Tone, gaps: [4][]const Gap, salt: usize, f: parts.Frame) void {
    for (gaps, 0..) |list, i| {
        const end = i % 2 == 0;
        const half = if (end) hw else hd;
        const side = Side{ .half = half, .tall = tall, .pitch = if (end) pitch else 0, .gaps = list, .salt = salt * 5 + i };
        const face = home.yawed(num(i) * std.math.pi / 2).moved(0, 0, if (end) hd else hw);

        k.base = face;
        k.stain = .{ .low = 0, .high = 0.7, .c = damp, .k = 0.62 };

        if (k.fast) {
            plain(side, mat, wall, trim);
            k.stain = null;
        } else {
            switch (mat) {
                .log => logs(side, wall, end),
                .corrugated => sheeting(side, wall),
                .concrete => cast(side, wall),
                else => siding(side, wall),
            }

            k.stain = null;

            if (mat != .log) corners(side, trim);
        }

        for (list, 0..) |g, j| {
            const lit = glassFor(f, i, g.at);

            if (k.fast) {
                hole(g, trim, lit);
                continue;
            }

            k.base = face;
            casing(g, trim, side.salt * 7 + j);

            if (g.kind == .window) window(g, trim, lit, side.salt * 7 + j);
        }
    }
}

fn glassFor(f: parts.Frame, i: usize, at: f32) Tone {
    const kind: f32 = ([4]f32{ 0, 3, 1, 2 })[i];
    const own = if (i == 1 or i == 2) -at else at;
    const home = ledger.forms.spot(f.x + own * 1.7, f.z + 5.3 * kind, 97);

    return if (home > 0.34) .{ 56, 78, 100 } else .{ 54, 64, 72 };
}

fn topAt(s: Side, x: f32) f32 {
    return s.tall + @max(0, s.half - @abs(x)) * s.pitch + if (s.pitch > 0) 0.03 else @as(f32, -0.03);
}

const Cut = struct { a: f32, b: f32 };

fn cuts(s: Side, x: f32, reach: f32, low: f32, high: f32, buf: *[6]Cut) []Cut {
    var n: usize = 0;
    var from = low;

    for (s.gaps) |g| {
        if (@abs(x - g.at) > g.half + reach) continue;

        const a = g.low - 0.1;
        const b = g.high + 0.1;

        if (a > from + 0.05) {
            buf[n] = .{ .a = from, .b = a };
            n += 1;
        }

        from = @max(from, b);
    }

    if (high > from + 0.04) {
        buf[n] = .{ .a = from, .b = high };
        n += 1;
    }

    return buf[0..n];
}

pub fn siding(s: Side, wall: Tone) void {
    const n = k.count(s.half * 2 / 0.2);
    const wide = s.half * 2 / num(n);
    var buf: [6]Cut = undefined;

    k.layer = k.detail;

    for (0..n) |i| {
        const x = -s.half + wide * (num(i) + 0.5);
        const salt = s.salt * 131 + i;
        const fade = hash(salt, 3);
        const tone = dim(blend(wall, timber.grey_wood, 0.16 * fade * fade), 0.87 + 0.24 * fade);

        for (cuts(s, x, 0.1, 0.02 + 0.03 * hash(salt, 5), topAt(s, x), &buf)) |c| {
            k.beam(v(x, c.a, 0.006), v(x, c.b, 0.006), v(0, 0, 1), .{ .w = wide * 0.84, .h = 0.024, .bevel = 0.005, .step = 0.6, .wander = 0.003, .fade = 0.16, .salt = salt }, dim(tone, 0.8));
        }

        if (i == 0) continue;

        const y = x - wide / 2;

        for (cuts(s, y, 0.07, 0.04 * hash(salt, 6), topAt(s, y), &buf)) |c| {
            const lean = 0.004 * (hash(salt, 9) - 0.5);

            k.beam(v(y - lean, c.a, 0.03), v(y + lean, c.b, 0.03), v(0, 0, 1), .{ .w = 0.105 + 0.012 * hash(salt, 8), .h = 0.03, .bevel = 0.007, .step = 0.45, .wander = 0.004, .fade = 0.2, .salt = salt + 7000 }, dim(tone, 1.06));

            for ([_]f32{ 0.16, 0.84 }) |t| nail(v(y, c.a + (c.b - c.a) * t, 0.046), salt);
        }
    }
}

fn nail(at: Vec3, salt: usize) void {
    if (k.coarse) return;

    k.round(at.sub(v(0, 0, 0.006)), at.add(v(0, 0, 0.003)), 0.007, 0.006, .{ .sides = 5, .step = 1, .caps = .{ 70, 56, 48 }, .salt = salt }, iron);
}

fn logs(s: Side, wall: Tone, end: bool) void {
    const high: f32 = 0.235;
    const n = k.count((s.tall + s.half * s.pitch) / high) + 1;

    k.layer = k.detail;

    for (0..n) |i| {
        const y = high * (num(i) + if (end) @as(f32, 0.5) else 0.02) + 0.06;
        const short = if (y > s.tall) (y - s.tall + 0.1) / @max(0.01, s.pitch) else -0.24;
        const reach = s.half - short;

        if (reach < 0.2 or (s.pitch == 0 and y > s.tall)) break;

        var from = -reach;
        const salt = s.salt * 97 + i;

        for (s.gaps) |g| {
            if (y < g.low - 0.08 or y > g.high + 0.08) continue;

            log(from, g.at - g.half - 0.07, y, salt, wall);
            from = g.at + g.half + 0.07;
        }

        log(from, reach, y, salt + 1, wall);
    }
}

fn log(a: f32, b: f32, y: f32, salt: usize, wall: Tone) void {
    if (b - a < 0.05) return;

    k.round(v(a, y, 0.01), v(b, y, 0.01), 0.138, 0.13, .{ .sides = 12, .step = 0.3, .lump = 0.07, .salt = salt, .caps = .{ 158, 126, 88 }, .fade = 0.34 }, dim(wall, 0.84 + 0.3 * hash(salt, 3)));
}

fn sheeting(s: Side, wall: Tone) void {
    const wave: f32 = 0.26;
    const deep: f32 = if (k.coarse) 0.3 else 1;
    const Sheet = struct {
        x0: f32,
        x1: f32,
        y0: f32,
        s: Side,
        y1: f32,
        rows: usize,
        cols: usize,
        c: Tone,
        deep: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const x = q.x0 + (q.x1 - q.x0) * num(j) / num(q.cols - 1);
            const t = num(i) / num(q.rows - 1);
            const lid = @min(q.y1, topAt(q.s, x));
            const y = q.y0 + (@max(lid, q.y0 + 0.001) - q.y0) * t;
            const w = @sin(x / wave * std.math.tau);
            const dent = 0.012 * k.rough(v(x * 0.9, y * 0.9, num(q.s.salt % 91)));
            const streak = 0.9 + 0.12 * k.noise(v(x * 7, y * 0.5, 3)) + 0.08 * k.noise(v(x * 1.1, y * 1.3, 8));

            return .{ .p = v(x, y, 0.03 + 0.019 * w * q.deep + dent + 0.006 * (1 - t)), .c = dim(q.c, streak * (0.9 + 0.1 * w * q.deep)) };
        }
    };
    var buf: [6]Cut = undefined;
    var x = -s.half;

    k.layer = k.metal;

    while (x < s.half - 0.02) {
        const sheet = @min(0.9, s.half - x);
        var to = x + sheet;

        for (s.gaps) |g| {
            for ([_]f32{ g.at - g.half - 0.05, g.at + g.half + 0.05 }) |e| {
                if (e > x + 0.03 and e < to) to = e;
            }
        }

        const mid = (x + to) / 2;
        const top = @max(topAt(s, x), topAt(s, to));

        for (cuts(s, mid, 0.04, 0, top, &buf)) |c| {
            var y = c.a;

            while (y < c.b - 0.02) {
                const next = if (c.b - y < 3) c.b else y + 2.4;
                const down = k.count((next - y) / if (k.coarse) @as(f32, 2) else 0.8) + 2;
                const wide = k.count((to - x) / wave * if (k.coarse) @as(f32, 4) else 6) + 1;

                k.weave(down, wide, v(0, 0, 1), Sheet{ .x0 = x, .x1 = to, .y0 = y, .y1 = next, .s = s, .rows = down, .cols = wide, .deep = deep, .c = dim(wall, 0.9 + 0.16 * hash(@intFromFloat(@abs(x * 11 + y * 37) + num(s.salt % 1000)), 3)) });
                y = next;
            }
        }

        x = to;
    }
}

fn cast(s: Side, wall: Tone) void {
    const n = k.count(s.half * 2 / 1.5);
    const wide = s.half * 2 / num(n);
    var buf: [6]Cut = undefined;

    k.layer = k.detail;

    for (0..n) |i| {
        const pieces = 6;

        for (0..pieces) |j| {
            const w = wide / pieces;
            const x = -s.half + wide * num(i) + w * (num(j) + 0.5);

            for (cuts(s, x, w / 2, 0, topAt(s, x), &buf)) |c| k.beam(v(x, c.a, 0.012), v(x, c.b, 0.012), v(0, 0, 1), .{ .w = w - (if (j == 0) @as(f32, 0.02) else 0.003), .h = 0.03 + 0.004 * hash(s.salt + i * 9 + j, 4), .bevel = 0.004, .step = 0.5, .wander = 0.002, .fade = 0.12, .salt = s.salt + i * 9 + j }, wall);
        }
    }
}

pub fn corners(s: Side, trim: Tone) void {
    k.layer = k.detail;

    for ([_]f32{ -1, 1 }) |e| {
        k.beam(v(e * (s.half - 0.06), 0, 0.05), v(e * (s.half - 0.06), s.tall + 0.06, 0.05), v(0, 0, 1), .{ .w = 0.2, .h = 0.05, .bevel = 0.009, .step = 0.4, .wander = 0.003, .salt = s.salt + 77 }, trim);
    }
}

pub fn casing(g: Gap, trim: Tone, salt: usize) void {
    const b: f32 = 0.14;
    const z: f32 = 0.055;

    k.layer = k.detail;

    for ([_]f32{ -1, 1 }) |e| k.beam(v(g.at + e * (g.half + b / 2), @max(0.02, g.low - 0.02), z), v(g.at + e * (g.half + b / 2), g.high, z), v(0, 0, 1), .{ .w = b, .h = 0.05, .bevel = 0.01, .step = 0.3, .wander = 0.002, .salt = salt }, trim);

    k.beam(v(g.at - g.half - b - 0.03, g.high + 0.08, z + 0.004), v(g.at + g.half + b + 0.03, g.high + 0.08, z + 0.004), v(0, 1, 0), .{ .w = 0.058, .h = 0.16, .bevel = 0.01, .salt = salt + 2 }, trim);
    k.beam(v(g.at - g.half - b - 0.07, g.high + 0.175, z + 0.03), v(g.at + g.half + b + 0.07, g.high + 0.175, z + 0.03), v(0, 1, 0.12), .{ .w = 0.13, .h = 0.028, .bevel = 0.008, .salt = salt + 3 }, trim);
    k.layer = k.plaster;
    k.pillow(v(g.at, g.high + 0.185, z + 0.03), .{ .w = (g.half + b) * 2 + 0.1, .d = 0.14, .h = 0.05 + 0.04 * hash(salt, 61), .salt = salt, .rows = 22, .cols = 7, .edge = 6 });

    if (g.kind != .window) return;

    k.layer = k.detail;
    k.beam(v(g.at - g.half - b - 0.05, g.low - 0.045, 0.07), v(g.at + g.half + b + 0.05, g.low - 0.045, 0.07), v(0, 1, 0.1), .{ .w = 0.15, .h = 0.045, .bevel = 0.01, .salt = salt + 4 }, trim);
    k.beam(v(g.at - g.half - b, g.low - 0.13, 0.05), v(g.at + g.half + b, g.low - 0.13, 0.05), v(0, 1, 0), .{ .w = 0.04, .h = 0.12, .bevel = 0.008, .salt = salt + 5 }, trim);
    k.layer = k.plaster;
    k.pillow(v(g.at + 0.04, g.low - 0.024, 0.065), .{ .w = g.half * 2 * (0.8 + 0.3 * hash(salt, 63)), .d = 0.15, .h = 0.07 + 0.05 * hash(salt, 65), .salt = salt + 5, .rows = 24, .cols = 8, .edge = 5 });
}

const Pane = struct {
    x0: f32,
    y0: f32,
    x1: f32,
    y1: f32,
    z: f32,
    c: Tone,

    pub fn at(q: Pane, i: usize, j: usize) k.Knot {
        const x = q.x0 + (q.x1 - q.x0) * num(j) / 5;
        const y = q.y0 + (q.y1 - q.y0) * num(i) / 5;

        return .{ .p = v(x, y, q.z + 0.004 * k.noise(v(x * 5 + q.x0 * 9, y * 5, q.y0 * 7))), .c = q.c };
    }
};

pub fn proudWindow(g: Gap, trim: Tone, lit: Tone, salt: usize, out: f32) void {
    const keep = k.base;

    defer k.base = keep;
    k.base = keep.moved(0, 0, out);
    window(g, trim, lit, salt);
}

fn window(g: Gap, trim: Tone, lit: Tone, salt: usize) void {
    const z: f32 = -0.07;
    const across = @max(2, k.count(g.half * 2 / 0.62));
    const up = @max(3, k.count((g.high - g.low) / 0.42));
    const r: f32 = 0.055;

    k.layer = k.detail;

    for ([_]f32{ -1, 1 }) |e| {
        k.bar(.{ @min(e * g.half, e * (g.half - 0.012)) + g.at, g.low, -0.12 }, .{ @max(e * g.half, e * (g.half - 0.012)) + g.at, g.high, 0.04 }, .{ .w = 0, .h = 0, .bevel = 0.002, .salt = salt }, dim(trim, 0.8));
        k.beam(v(g.at + e * (g.half - r / 2), g.low, z), v(g.at + e * (g.half - r / 2), g.high, z), v(0, 0, 1), .{ .w = r, .h = 0.05, .bevel = 0.008, .salt = salt + 1 }, trim);
    }

    for ([_]f32{ g.low + r / 2, g.high - r / 2 }) |y| k.beam(v(g.at - g.half, y, z), v(g.at + g.half, y, z), v(0, 1, 0), .{ .w = 0.05, .h = r, .bevel = 0.008, .salt = salt + 2 }, trim);
    for (1..across) |i| {
        const x = g.at - g.half + g.half * 2 * num(i) / num(across);

        k.beam(v(x, g.low, z), v(x, g.high, z), v(0, 0, 1), .{ .w = if (across % 2 == 0 and i == across / 2) 0.06 else 0.03, .h = 0.045, .bevel = 0.007, .salt = salt + i }, trim);
    }

    for (1..up) |i| {
        const y = g.low + (g.high - g.low) * num(i) / num(up);

        k.beam(v(g.at - g.half, y, z), v(g.at + g.half, y, z), v(0, 1, 0), .{ .w = 0.04, .h = 0.028, .bevel = 0.006, .salt = salt + i + 9 }, trim);
    }

    k.layer = k.glass;

    for (0..across) |i| {
        for (0..up) |j| {
            const x0 = g.at - g.half + g.half * 2 * num(i) / num(across);
            const y0 = g.low + (g.high - g.low) * num(j) / num(up);

            k.weave(6, 6, v(0, 0, 1), Pane{ .x0 = x0, .x1 = x0 + g.half * 2 / num(across), .y0 = y0, .y1 = y0 + (g.high - g.low) / num(up), .z = z - 0.012, .c = lit });
        }
    }

    k.layer = k.plaster;

    for (0..across) |i| {
        for (0..up) |j| {
            if (hash(salt * 7 + i * 5 + j, 67) < 0.3) continue;

            const x0 = g.at - g.half + g.half * 2 * (num(i) + 0.5) / num(across);

            k.pillow(v(x0, g.low + (g.high - g.low) * num(j) / num(up) + 0.012, z + 0.012), .{ .w = g.half * 2 / num(across) - 0.03, .d = 0.026, .h = 0.012 + 0.03 * hash(salt + i + j * 7, 69), .salt = salt + i * 3 + j, .rows = 9, .cols = 4 });
        }
    }
}

pub fn plain(s: Side, mat: parts.Mat, wall: Tone, trim: Tone) void {
    const z: f32 = 0.035;
    const c = dim(wall, 0.92);
    const out = v(0, 0, 1);
    const h = s.half;

    k.layer = switch (mat) {
        .log => k.bark,
        .corrugated => k.corrugated,
        .concrete => k.concrete,
        else => k.planks,
    };
    k.flat(.{ v(-h, 0, z), v(h, 0, z), v(h, s.tall, z), v(-h, s.tall, z) }, out, c);

    if (s.pitch > 0) k.flat(.{ v(-h, s.tall, z), v(h, s.tall, z), v(0, s.tall + h * s.pitch, z), v(0, s.tall + h * s.pitch, z) }, out, c);
    if (mat == .log) return;

    k.layer = k.detail;

    for ([_]f32{ -1, 1 }) |e| k.flat(.{ v(e * h, 0, z + 0.03), v(e * (h - 0.16), 0, z + 0.03), v(e * (h - 0.16), s.tall, z + 0.03), v(e * h, s.tall, z + 0.03) }, out, trim);
}

pub fn hole(g: Gap, trim: Tone, lit: Tone) void {
    const out = v(0, 0, 1);

    k.layer = k.detail;
    k.flat(.{ v(g.at - g.half - 0.14, @max(0, g.low - 0.16), 0.08), v(g.at + g.half + 0.14, @max(0, g.low - 0.16), 0.08), v(g.at + g.half + 0.14, g.high + 0.16, 0.08), v(g.at - g.half - 0.14, g.high + 0.16, 0.08) }, out, trim);
    k.layer = if (g.kind == .window) k.glass else k.detail;
    k.flat(.{ v(g.at - g.half, g.low, 0.12), v(g.at + g.half, g.low, 0.12), v(g.at + g.half, g.high, 0.12), v(g.at - g.half, g.high, 0.12) }, out, if (g.kind == .window) lit else .{ 30, 30, 33 });
}

const over: f32 = 0.45;

const Load = struct {
    left: f32,
    right: f32,
    ridge: f32,
    pitch: f32,
    deep: f32,
    rows: usize,
    cols: usize,
    seed: f32,
    thick: f32,

    pub fn at(q: Load, i: usize, j: usize) k.Knot {
        const s = Load.crowd(num(i) / num(q.rows - 1));
        const t = Load.crowd(num(j) / num(q.cols - 1));
        const reach = if (t < 0) q.left else q.right;
        const z = s * q.deep;
        const fray = 1 + 0.035 * k.noise(v(z * 0.9 + q.seed, if (t < 0) 2.5 else 7.5, 1)) + 0.012 * k.noise(v(z * 3.1, q.seed, t));
        const o = t * reach * fray;
        const edge = @max(0, 1 - std.math.pow(f32, @abs(t), 16));
        const tail = @max(0, 1 - std.math.pow(f32, @abs(s), 22));
        const full = std.math.pow(f32, edge, 0.42) * std.math.pow(f32, tail, 0.42);
        const swell = 1 + 0.26 * k.noise(v(o * 0.42 + q.seed, z * 0.36, 4)) + 0.10 * k.noise(v(o * 1.7, z * 1.4, q.seed)) + 0.025 * k.noise(v(o * 6, z * 6, q.seed));
        const slide = 0.82 + 0.3 * std.math.pow(f32, @abs(t), 2);
        const bend = 0.10 * std.math.pow(f32, @abs(t), 9);
        const ridge = q.ridge - (@sqrt(o * o + 0.09) - 0.3) * q.pitch;
        const y = ridge + q.thick * full * swell * slide - bend * (1 - full) - (1 - full) * 0.02;

        return .{ .p = v(o + @as(f32, std.math.sign(t)) * 0.05 * (1 - full) * -1, y, z * (1 + 0.012 * k.noise(v(o * 1.3, q.seed, s)))), .c = blend(snow_low, snow, 0.1 + full * (0.36 + swell * 0.55)) };
    }

    fn crowd(t: f32) f32 {
        const q = t * 2 - 1;

        return @as(f32, std.math.sign(q)) * (1 - std.math.pow(f32, 1 - @abs(q), 1.7));
    }
};

fn roof(home: Set, hw: f32, hd: f32, tall: f32, pitch: f32, trim: Tone, wall: Tone, salt: usize) void {
    const f_salt: usize = @intFromFloat(@abs(home.o.x) * 7 + @abs(home.o.z) * 3);
    const slid = 0.12 + 0.2 * ledger.forms.jag(f_salt, 81);
    const out = hw + over;
    const ridge = tall + hw * pitch;
    const deep = hd + over;
    const span = out * @sqrt(1 + pitch * pitch);
    const load = Load{
        .left = out + 0.07,
        .right = out * (1 - slid),
        .ridge = ridge + 0.02,
        .pitch = pitch,
        .deep = deep + 0.05,
        .rows = if (k.fast) k.count(deep * 2 / 0.9) + 3 else @min(120, k.mesh(k.count(deep * 2 / 0.17))),
        .cols = if (k.fast) 9 else @min(110, k.mesh(k.count(span * 2 / 0.14))),
        .seed = num(salt % 7919) * 0.37,
        .thick = 0.3 + 0.12 * hash(salt, 71),
    };

    k.base = home;
    k.layer = ledger.forms.drifted;
    k.weave(load.rows, load.cols, v(0, 1, 0), load);
    k.layer = k.detail;

    for ([_]f32{ -1, 1 }) |e| {
        for ([_]f32{ -1, 1 }) |s| {
            const eave = v(s * out, tall - over * pitch - 0.05, e * (deep + 0.03));
            const peak = v(0, ridge - 0.05, e * (deep + 0.03));

            k.beam(eave, peak, v(0, 1, 0), .{ .w = 0.04, .h = 0.22, .bevel = 0.009, .step = 0.5, .salt = salt }, trim);

            if (!k.fast) k.beam(eave.add(v(0, 0.08, e * 0.032)), peak.add(v(0, 0.08, e * 0.032)), v(0, 1, 0), .{ .w = 0.026, .h = 0.09, .bevel = 0.007, .step = 0.6, .salt = salt + 1 }, trim);
        }
    }

    if (k.fast) return;

    for ([_]f32{ -1, 1 }) |s| {
        const n = k.count(deep * 2 / 0.62);
        const foot = tall - over * pitch;

        for (0..n + 1) |i| {
            const z = -deep + 0.12 + (deep * 2 - 0.24) * num(i) / num(n);

            k.beam(v(s * (hw - 0.05), tall - 0.12 + 0.05 * pitch, z), v(s * (out - 0.04), foot - 0.12, z), v(0, 1, 0), .{ .w = 0.07, .h = 0.13, .bevel = 0.007, .salt = salt + i }, dim(trim, 0.86));
        }

        k.beam(v(s * (out - 0.02), foot - 0.05, -deep), v(s * (out - 0.02), foot - 0.05, deep), v(0, 1, 0), .{ .w = 0.03, .h = 0.17, .bevel = 0.007, .step = 0.7, .salt = salt + 40 }, trim);
        gutter(v(s * (out + 0.065), foot - 0.02, 0), deep, hw, s, salt);
        fringe(v(s * (out + 0.03), foot - 0.02, 0), deep, salt + if (s < 0) @as(usize, 500) else 0, if (s < 0) 1 else 0.6);

        const boards = 5;

        for (0..boards) |i| {
            const t = (num(i) + 0.5) / boards;
            const x = s * (hw + (out - hw) * t);

            k.beam(v(x, tall - 0.03 - (over * t) * pitch, -deep), v(x, tall - 0.03 - (over * t) * pitch, deep), v(s * pitch, 1, 0).normalize(), .{ .w = over / boards * 1.2, .h = 0.02, .bevel = 0.003, .step = 0.9, .salt = salt + i + 60 }, dim(wall, 0.55));
        }
    }

    slates(out, load.right, ridge, pitch, deep, salt);
}

fn gutter(lip: Vec3, deep: f32, hw: f32, s: f32, salt: usize) void {
    const Trough = struct {
        o: Vec3,
        deep: f32,
        r: f32,
        rows: usize,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const a = std.math.pi * (1 + num(j) / 8);
            const t = num(i) / num(q.rows - 1) * 2 - 1;

            return .{ .p = q.o.add(v(@cos(a) * q.r, @sin(a) * q.r + 0.01 * k.noise(v(t * 5, 1, 1)), t * q.deep)), .c = dim(.{ 92, 94, 98 }, 0.86 + 0.2 * k.noise(v(t * 9, num(j), 2))) };
        }
    };
    const rows = k.count(deep * 2 / 0.4) + 1;

    k.layer = k.metal;
    k.weave(rows, 9, v(0, -1, 0), Trough{ .o = lip, .deep = deep, .r = 0.065, .rows = rows });
    k.weave(rows, 9, v(0, 1, 0), Trough{ .o = lip, .deep = deep, .r = 0.06, .rows = rows });

    const brackets = k.count(deep * 2 / 0.9);

    for (0..brackets + 1) |i| {
        const z = -deep + 0.1 + (deep * 2 - 0.2) * num(i) / num(brackets);
        var points: [6]Vec3 = undefined;

        for (&points, 0..) |*p, j| {
            const a = std.math.pi * (1 + num(j) / 5);

            p.* = lip.add(v(@cos(a) * 0.072, @sin(a) * 0.072, z));
        }

        k.cord(&points, 0.007, 5, iron);
    }

    const z = deep - 0.5;
    const drop = [_]Vec3{ lip.add(v(0, -0.06, z)), lip.add(v(0, -0.16, z)), v(s * (hw + 0.1), lip.y - 0.42, z - 0.15), v(s * (hw + 0.1), lip.y - 1.4, z - 0.15), v(s * (hw + 0.1), 0.3, z - 0.15), v(s * (hw + 0.2), 0.16, z - 0.15) };

    for (drop[1..], drop[0 .. drop.len - 1]) |b, a| k.round(a, b, 0.042, 0.042, .{ .sides = 12, .step = 0.4, .salt = salt }, .{ 92, 94, 98 });

    k.layer = k.detail;
}

fn fringe(at: Vec3, deep: f32, salt: usize, much: f32) void {
    const n = k.count(deep * 2 / 0.075);

    k.layer = k.plaster;

    for (0..n) |i| {
        const z = -deep + deep * 2 * (num(i) + hash(salt + i, 73)) / num(n);
        const bunch = 0.5 + 0.5 * k.noise(v(z * 1.1, num(salt % 577), 5));

        if (hash(salt + i, 75) > 0.72 * much + 0.1) continue;

        const long = 0.05 + (0.62 * bunch * bunch + 0.1) * std.math.pow(f32, hash(salt + i, 77), 1.6) * much;

        k.icicle(at.add(v(0.02 * (hash(salt + i, 78) - 0.5), -0.045, z)), long, 0.012 + long * 0.045, salt + i);
    }

    k.layer = k.detail;
}

fn slates(out: f32, from: f32, ridge: f32, pitch: f32, deep: f32, salt: usize) void {
    const course: f32 = 0.2;
    const rows = k.count((out - from) / course) + 2;
    const up = v(pitch, 1, 0).normalize();
    const n = k.count(deep * 2 / 0.27);

    k.layer = k.detail;

    for (0..rows) |i| {
        const low = out + 0.05 - num(i) * course;

        for (0..n + 1) |j| {
            const id = salt * 7 + i * 211 + j;
            const z = -deep + (num(j) + if (i % 2 == 0) @as(f32, 0) else 0.5) * deep * 2 / num(n);

            if (z > deep + 0.05) continue;

            const lift = 0.045 + 0.006 * hash(id, 79);
            const a = v(low + 0.012 * hash(id, 80), ridge - low * pitch + lift, z);
            const b = v(low - course * 1.5, ridge - (low - course * 1.5) * pitch + 0.012, z);

            k.beam(a, b, up, .{ .w = 0.262, .h = 0.016, .bevel = 0.004, .step = 2, .fade = 0.3, .salt = id, .ends = true }, blend(.{ 62, 66, 74 }, .{ 88, 88, 92 }, hash(id, 81)));
        }
    }
}

fn chimney(home: Set, hw: f32, hd: f32, tall: f32, pitch: f32, salt: usize) void {
    const x0 = hw * 0.28;
    const z0 = -hd * 0.5 - 0.36;
    const top = tall + hw * pitch + 0.7;
    const foot = tall + hw * pitch - (x0 + 0.7) * pitch - 0.1;

    k.base = home;
    k.layer = k.detail;

    if (k.fast) {
        k.layer = k.stone;
        k.bar(.{ x0, foot, z0 }, .{ x0 + 0.7, top, z0 + 0.72 }, .{ .w = 0, .h = 0 }, .{ 122, 96, 84 });
        k.layer = k.plaster;
        k.bar(.{ x0 - 0.08, top, z0 - 0.08 }, .{ x0 + 0.78, top + 0.18, z0 + 0.8 }, .{ .w = 0, .h = 0 }, snow);

        return;
    }

    k.bar(.{ x0 + 0.015, foot, z0 + 0.015 }, .{ x0 + 0.685, top, z0 + 0.705 }, .{ .w = 0, .h = 0, .bevel = 0.004 }, .{ 150, 144, 136 });

    const courses = k.count((top - foot) / 0.078);

    for (0..4) |side| {
        k.base = home.moved(x0 + 0.35, 0, z0 + 0.36).yawed(num(side) * std.math.pi / 2);

        for (0..courses) |i| {
            const y = foot + (top - foot) * (num(i) + 0.5) / num(courses);

            for (0..3) |j| {
                const id = salt + side * 991 + i * 13 + j;
                const shift: f32 = if ((i + side) % 2 == 0) 0 else 0.115;
                const a = @max(-0.36, -0.36 + 0.235 * num(j) + shift);
                const b = @min(0.36, -0.36 + 0.235 * num(j) + shift + 0.223);

                if (b - a < 0.04) continue;

                k.beam(v(a, y, 0.35 + 0.006 * hash(id, 83)), v(b, y, 0.35 + 0.006 * hash(id, 84)), v(0, 1, 0), .{ .w = 0.03, .h = 0.066, .bevel = 0.006, .step = 0.12, .wander = 0.003, .salt = id, .fade = 0.2 }, blend(.{ 118, 62, 46 }, .{ 148, 92, 70 }, hash(id, 85)));
            }
        }
    }

    k.base = home;
    k.bar(.{ x0 - 0.07, top - 0.02, z0 - 0.07 }, .{ x0 + 0.77, top + 0.07, z0 + 0.79 }, .{ .w = 0, .h = 0, .bevel = 0.02, .step = 0.2, .wander = 0.006 }, .{ 142, 140, 136 });

    for ([_]f32{ 0.2, 0.52 }) |o| k.round(v(x0 + 0.35, top + 0.06, z0 + o), v(x0 + 0.35, top + 0.42, z0 + o), 0.115, 0.095, .{ .sides = 16, .step = 0.1, .salt = salt, .caps = .{ 24, 22, 22 } }, .{ 138, 80, 58 });

    k.layer = k.plaster;
    k.pillow(v(x0 + 0.35, top + 0.06, z0 + 0.36), .{ .w = 0.84, .d = 0.86, .h = 0.17, .salt = salt, .rows = 20, .cols = 20 });
}

fn footing(home: Set, hw: f32, hd: f32, salt: usize) void {
    k.layer = k.stone;

    for (0..4) |i| {
        const half = if (i % 2 == 0) hw else hd;
        const n = k.count(half * 2 / 0.42);

        k.base = home.yawed(num(i) * std.math.pi / 2).moved(0, 0, if (i % 2 == 0) hd else hw);

        for (0..2) |row| {
            for (0..n) |j| {
                const id = salt + i * 301 + j * 7 + row * 53;
                const x = -half + half * 2 * (num(j) + 0.5 + 0.3 * num(row)) / num(n);
                const at = v(x, -0.12 - 0.27 * num(row), 0.03);
                const w = k.base.pt(at);

                if (ground(w.x, w.z) > w.y + 0.2) continue;

                k.boulder(at, .{ .r = v(0.23, 0.15 + 0.03 * hash(id, 91), 0.12), .salt = id, .c = .{ 104, 104, 108 }, .rows = 8, .cols = 11 });
            }
        }
    }
}

pub fn drift(f: parts.Frame, x0: f32, x1: f32, wall: f32, reach: f32, tall: f32, salt: usize) void {
    const Lee = struct {
        f: parts.Frame,
        x0: f32,
        x1: f32,
        wall: f32,
        reach: f32,
        tall: f32,
        rows: usize,
        cols: usize,
        seed: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const s = num(i) / num(q.rows - 1);
            const t = num(j) / num(q.cols - 1);
            const x = q.x0 + (q.x1 - q.x0) * s;
            const wane = std.math.pow(f32, @sin(std.math.pi * s), 0.7) * (0.8 + 0.3 * k.noise(v(x * 0.7 + q.seed, 1, 1)));
            const o = q.wall + 0.02 + q.reach * t * (0.55 + 0.45 * wane);
            const lip = std.math.pow(f32, 1 - t, 1.7) * (1 + 0.32 * @sin(@min(1, t * 5) * std.math.pi) * -0.5);
            var p = q.f.at(x, 0, o);

            p.y = ground(p.x, p.z) - 0.05 * t - 0.1 * std.math.clamp(1.6 * t - 0.6, 0, 1) - 0.16 * @max(0, 1 - s * 14) - 0.16 * @max(0, 1 - (1 - s) * 14) + q.tall * wane * lip * (1 + 0.14 * k.noise(v(p.x * 2.1, q.seed, p.z * 2.1))) + 0.02 * k.noise(v(p.x * 5, 2, p.z * 5)) * (1 - t);

            return .{ .p = p, .c = blend(snow, snow_low, if (t < 0.12) 0.8 - t * 5 else 0.1 + 0.25 * t) };
        }
    };
    const rows = if (k.fast) 7 else k.mesh(k.count((x1 - x0) / 0.16) + 1);
    const cols: usize = if (k.fast) 4 else k.mesh(14);

    k.base = .{};
    k.layer = ledger.forms.drifted;
    k.weave(rows, cols, v(0, 1, 0), Lee{ .f = f, .x0 = x0, .x1 = x1, .wall = wall, .reach = reach, .tall = tall, .rows = rows, .cols = cols, .seed = num(salt % 1013) * 1.9 });
}

fn entry(wall: Tone, trim: Tone, salt: usize, low: bool, corner: f32) void {
    const keep = k.base;
    const leaf: f32 = 1.16;
    const shade = if (hash(salt, 95) < 0.5) dim(wall, 0.62) else blend(.{ 44, 76, 78 }, .{ 52, 70, 48 }, hash(salt, 96));

    k.layer = k.detail;

    if (corner < -0.62 - leaf + 0.1) {
        k.base = keep.moved(-0.66, 0, 0.1).yawed(-0.12);

        for (0..6) |i| {
            const x = -leaf + leaf * (num(i) + 0.5) / 6;

            k.beam(v(x, 0.1, 0), v(x, 2.16, 0), v(0, 0, 1), .{ .w = leaf / 6 - 0.008, .h = 0.036, .bevel = 0.007, .step = 0.4, .salt = salt + i }, dim(shade, 0.9 + 0.2 * hash(salt + i, 97)));
        }

        for ([_]f32{ 0.42, 1.18, 1.92 }) |y| k.beam(v(-leaf + 0.05, y, 0.032), v(-0.05, y, 0.032), v(0, 1, 0), .{ .w = 0.03, .h = 0.14, .bevel = 0.008, .salt = salt }, dim(shade, 0.86));

        k.layer = k.metal;

        for ([_]f32{ 0.42, 1.92 }) |y| {
            k.beam(v(-0.74, y, 0.052), v(0.03, y, 0.052), v(0, 1, 0), .{ .w = 0.008, .h = 0.04, .bevel = 0.002 }, iron);
            k.round(v(0.03, y - 0.05, 0.05), v(0.03, y + 0.05, 0.05), 0.016, 0.016, .{ .sides = 8, .caps = iron }, iron);

            for (0..4) |i| k.round(v(-0.66 + 0.18 * num(i), y, 0.054), v(-0.66 + 0.18 * num(i), y, 0.064), 0.012, 0.009, .{ .sides = 7, .caps = iron }, iron);
        }

        k.round(v(-leaf + 0.14, 1.02, 0.09), v(-leaf + 0.14, 1.2, 0.09), 0.011, 0.011, .{ .sides = 8 }, iron);
        k.round(v(-leaf + 0.14, 1.02, 0.04), v(-leaf + 0.14, 1.02, 0.095), 0.011, 0.011, .{ .sides = 8 }, iron);
        k.round(v(-leaf + 0.14, 1.2, 0.04), v(-leaf + 0.14, 1.2, 0.095), 0.011, 0.011, .{ .sides = 8 }, iron);
    }

    k.base = keep;
    k.layer = k.detail;

    const y: f32 = 2.62;

    for ([_]f32{ -1, 1 }) |e| {
        k.beam(v(e * 0.72, y - 0.5, 0.06), v(e * 0.72, y + 0.24, 0.06), v(0, 0, 1), .{ .w = 0.08, .h = 0.07, .bevel = 0.01, .salt = salt }, trim);
        k.beam(v(e * 0.72, y - 0.42, 0.08), v(e * 0.72, y - 0.02, 0.76), v(0, 1, 0), .{ .w = 0.07, .h = 0.07, .bevel = 0.01, .step = 0.2, .salt = salt + 1 }, trim);
        k.beam(v(e * 0.72, y + 0.2, 0.05), v(e * 0.72, y - 0.04, 0.92), v(0, 1, 0), .{ .w = 0.07, .h = 0.08, .bevel = 0.01, .salt = salt + 2 }, trim);
    }

    for (0..7) |i| {
        const t = num(i) / 6;

        k.beam(v(-0.92, y + 0.25 - 0.25 * t, 0.06 + 0.86 * t), v(0.92, y + 0.25 - 0.25 * t, 0.06 + 0.86 * t), v(0, 1, 0.28), .{ .w = 0.15, .h = 0.024, .bevel = 0.006, .step = 0.5, .salt = salt + i }, dim(wood, 0.8 + 0.2 * hash(salt + i, 98)));
    }

    k.layer = k.plaster;
    k.base = keep.moved(0, y + 0.14, 0.5).pitched(-0.28);
    k.pillow(v(0, 0, 0), .{ .w = 1.94, .d = 1.0, .h = 0.24, .salt = salt, .rows = 34, .cols = 20, .edge = 7 });
    k.base = keep;

    for (0..22) |i| {
        if (hash(salt + i, 99) < 0.4) continue;

        const long = 0.05 + 0.26 * hash(salt + i, 100) * hash(salt + i, 101);

        k.icicle(v(-0.9 + 1.8 * (num(i) + hash(salt + i, 102)) / 22, y - 0.02, 0.94), long, 0.012 + long * 0.05, salt + i);
    }

    if (low) {
        k.layer = k.stone;
        k.boulder(v(0, -0.02, 0.5), .{ .r = v(0.92, 0.11, 0.46), .salt = salt, .c = .{ 118, 118, 122 }, .rows = 11, .cols = 27, .square = 0.85, .lump = 0.05 });
    }

    lantern(v(0.98, 2.0, 0.1), salt);
}

fn lantern(at: Vec3, salt: usize) void {
    k.layer = k.metal;
    k.round(at.add(v(0, 0.2, -0.04)), at.add(v(0, 0.24, 0.17)), 0.011, 0.011, .{ .sides = 8, .step = 0.06 }, iron);
    k.round(at.add(v(0, 0.24, 0.16)), at.add(v(0, 0.12, 0.16)), 0.004, 0.004, .{ .sides = 5 }, iron);
    k.round(at.add(v(0, 0.06, 0.16)), at.add(v(0, 0.13, 0.16)), 0.085, 0.02, .{ .sides = 16, .step = 0.03 }, iron);
    k.round(at.add(v(0, -0.17, 0.16)), at.add(v(0, -0.14, 0.16)), 0.075, 0.07, .{ .sides = 16, .caps = iron }, iron);

    for (0..4) |i| {
        const a = std.math.tau * (num(i) + 0.5) / 4;

        k.round(at.add(v(@cos(a) * 0.062, -0.14, 0.16 + @sin(a) * 0.062)), at.add(v(@cos(a) * 0.062, 0.06, 0.16 + @sin(a) * 0.062)), 0.005, 0.005, .{ .sides = 5 }, iron);
    }

    k.layer = k.glass;
    k.round(at.add(v(0, -0.14, 0.16)), at.add(v(0, 0.06, 0.16)), 0.05, 0.05, .{ .sides = 14, .step = 0.05, .salt = salt, .fade = 0 }, .{ 56, 78, 100 });
}

fn hangings(hw: f32, pane: f32, salt: usize) void {
    const x = (pane - 0.75 + (-hw * 0.42 + 0.62)) / 2;

    if (hash(salt, 111) < 0.6 and hw > 3.3) {
        k.layer = k.cloth;
        k.round(v(x, 1.72, 0.04), v(x, 1.74, 0.14), 0.014, 0.012, .{ .sides = 7 }, iron);

        for (0..4) |i| k.coil(v(x, 1.52, 0.07 + 0.012 * num(i % 2)), v(0.03 * num(i), 0.02, 1), 0.17 - 0.012 * num(i), 0.012, 1, dim(hemp, 0.8 + 0.1 * num(i % 3)));
    }

    if (hash(salt, 113) < 0.6) {
        const lean = hw - 0.42;

        k.layer = k.detail;

        for (0..2) |i| {
            const o = lean - 0.12 * num(i);

            k.round(v(o, 0.05, 0.42), v(o - 0.06, 2.2, 0.09), 0.02, 0.022, .{ .sides = 9, .step = 0.3, .salt = salt + i }, .{ 164, 138, 100 });
            k.beam(v(o - 0.06, 2.18, 0.09), v(o - 0.075, 2.72, 0.05), v(0, 0, 1), .{ .w = 0.12, .h = 0.022, .bevel = 0.008, .step = 0.1, .salt = salt }, .{ 170, 146, 108 });
        }
    } else {
        for (0..5) |i| {
            const at = v(hw - 0.5 + 0.16 * hash(salt + i, 115), 1.9 - 0.27 * num(i), 0.17);

            k.layer = k.plaster;
            k.boulder(at, .{ .r = v(0.12, 0.13, 0.12), .salt = salt + i, .c = ([3]Tone{ .{ 178, 74, 38 }, .{ 196, 186, 160 }, .{ 82, 112, 104 } })[i % 3], .rows = 12, .cols = 17, .square = 0, .lump = 0.03 });
        }

        k.layer = k.cloth;
        k.slung(v(hw - 0.42, 2.1, 0.1), v(hw - 0.4, 0.76, 0.1), 0, 0.012, hemp);
    }
}

fn gate(half: f32, high: f32, hw: f32, wall: Tone, trim: Tone, salt: usize, mat: parts.Mat) void {
    const room = hw - half - 0.25;
    const wide = @min(half + 0.06, room);

    k.layer = k.metal;
    k.beam(v(-hw + 0.1, high + 0.26, 0.14), v(hw - 0.1, high + 0.26, 0.14), v(0, 1, 0), .{ .w = 0.05, .h = 0.09, .bevel = 0.008 }, iron);

    if (wide < 0.6) return;

    for ([_]f32{ -1, 1 }) |e| {
        const from = e * (half + 0.08);
        const n = k.count(wide / 0.16);
        const tone = if (mat == .planks) dim(wall, 0.7) else dim(trim, 0.8);

        k.layer = k.detail;

        for (0..n) |i| {
            const x = from + e * wide * (num(i) + 0.5) / num(n);

            k.beam(v(x, 0.12, 0.12), v(x, high + 0.12, 0.12), v(0, 0, 1), .{ .w = wide / num(n) - 0.008, .h = 0.034, .bevel = 0.006, .step = 0.5, .salt = salt + i }, dim(tone, 0.88 + 0.2 * hash(salt + i, 121)));
        }

        for ([_]f32{ 0.3, high * 0.5, high - 0.1 }) |y| k.beam(v(from, y, 0.155), v(from + e * wide, y, 0.155), v(0, 1, 0), .{ .w = 0.036, .h = 0.17, .bevel = 0.009, .salt = salt }, dim(tone, 0.86));

        k.beam(v(from, 0.36, 0.158), v(from + e * wide, high * 0.5 - 0.06, 0.158), v(0, 1, 0), .{ .w = 0.032, .h = 0.15, .bevel = 0.009, .salt = salt }, dim(tone, 0.82));
        k.beam(v(from, high * 0.5 + 0.06, 0.158), v(from + e * wide, high - 0.16, 0.158), v(0, 1, 0), .{ .w = 0.032, .h = 0.15, .bevel = 0.009, .salt = salt }, dim(tone, 0.82));
        k.layer = k.metal;

        for ([_]f32{ 0.2, 0.8 }) |t| {
            const x = from + e * wide * t;

            k.round(v(x, high + 0.3, 0.17), v(x, high + 0.3, 0.2), 0.08, 0.08, .{ .sides = 18, .caps = iron }, iron);
            k.beam(v(x, high - 0.16, 0.185), v(x, high + 0.3, 0.185), v(0, 0, 1), .{ .w = 0.05, .h = 0.012, .bevel = 0.003 }, iron);
        }
    }
}

fn hoist(top: f32, salt: usize) void {
    const y = top - 0.55;

    k.layer = k.detail;
    k.beam(v(0, y, -0.1), v(0, y, 1.5), v(0, 1, 0), .{ .w = 0.16, .h = 0.2, .bevel = 0.02, .salt = salt }, timber.tar);
    k.beam(v(0, y - 0.7, 0.05), v(0, y - 0.1, 0.95), v(0, 1, 0), .{ .w = 0.1, .h = 0.11, .bevel = 0.014, .salt = salt }, timber.tar);
    k.layer = k.metal;
    k.round(v(-0.045, y - 0.3, 1.32), v(0.045, y - 0.3, 1.32), 0.11, 0.11, .{ .sides = 20, .caps = iron }, .{ 74, 70, 66 });

    for ([_]f32{ -0.06, 0.06 }) |x| k.beam(v(x, y - 0.42, 1.32), v(x, y - 0.08, 1.32), v(0, 0, 1), .{ .w = 0.014, .h = 0.08, .bevel = 0.003 }, iron);

    k.layer = k.cloth;
    k.round(v(0, y - 0.3, 1.43), v(0.03, y - 2.4, 1.43), 0.014, 0.014, .{ .sides = 7, .step = 0.2 }, hemp);
    k.layer = k.metal;
    k.coil(v(0.03, y - 2.52, 1.43), v(0, 0, 1), 0.07, 0.014, 1, iron);
    k.layer = k.plaster;
    k.pillow(v(0, y + 0.1, 0.8), .{ .w = 0.2, .d = 1.4, .h = 0.1, .salt = salt, .rows = 7, .cols = 26 });
}

fn deck(x0: f32, x1: f32, z0: f32, z1: f32, top: f32) void {
    const across = x1 - x0 < z1 - z0;
    const wide = if (across) x1 - x0 else z1 - z0;
    const long = if (across) z1 - z0 else x1 - x0;
    const salt = saltOf(x0, z0);
    const boards = timber.decking(x0, z0);

    k.base = if (across) .{ .o = v((x0 + x1) / 2, top, (z0 + z1) / 2) } else .{ .o = v((x0 + x1) / 2, top, (z0 + z1) / 2), .x = v(0, 0, 1), .z = v(1, 0, 0) };
    k.layer = k.detail;

    if (k.fast) {
        k.layer = if (across) 4 else k.planks;
        k.bar(.{ -wide / 2, -0.22, -long / 2 }, .{ wide / 2, 0, long / 2 }, .{ .w = 0, .h = 0 }, boards);

        return;
    }

    const n = k.count(long / 0.2);
    const pieces = k.count(wide / 4.2);

    for (0..n) |i| {
        const z = -long / 2 + long * (num(i) + 0.5) / num(n);

        for (0..pieces) |j| {
            const id = salt + i * 17 + j;
            const a = -wide / 2 + wide * num(j) / num(pieces) + (if (j == 0) -0.05 * hash(id, 131) else 0.006);
            const b = -wide / 2 + wide * num(j + 1) / num(pieces) + (if (j == pieces - 1) 0.05 * hash(id, 132) else 0);
            const lift = 0.008 * (hash(id, 133) - 0.6);
            const rim = @abs(z) / long;
            const tone = blend(dim(boards, 0.82 + 0.34 * hash(id, 134)), snow_low, (0.08 + 0.56 * rim) * hash(id, 135));

            k.beam(v(a, -0.027 + lift, z + 0.004 * (hash(id, 136) - 0.5)), v(b, -0.027 + 0.008 * (hash(id, 137) - 0.6), z), v(0.02 * (hash(id, 138) - 0.5), 1, 0.03 * (hash(id, 139) - 0.5)).normalize(), .{ .w = long / num(n) - 0.014 - 0.008 * hash(id, 140), .h = 0.05, .bevel = 0.009, .step = 0.5, .wander = 0.004, .fade = 0.24, .salt = id }, tone);

            if (!k.coarse) for ([_]f32{ a + 0.14, b - 0.14 }) |x| for ([_]f32{ -0.045, 0.045 }) |o| {
                k.round(v(x, -0.004, z + o), v(x, 0.001 + lift, z + o), 0.008, 0.007, .{ .sides = 5, .step = 1, .caps = .{ 78, 60, 50 } }, iron);
            };
        }
    }

    const runs = k.count(wide / 1.3);

    for (0..runs + 1) |i| {
        const x = -wide / 2 + 0.1 + (wide - 0.2) * num(i) / num(runs);

        k.beam(v(x, -0.16, -long / 2), v(x, -0.16, long / 2), v(0, 1, 0), .{ .w = 0.13, .h = 0.2, .bevel = 0.014, .step = 0.8, .salt = salt + i }, timber.tar);
    }

    for ([_]f32{ -1, 1 }) |e| {
        const x = e * (wide / 2 - 0.1);

        if (wide > 1.9 and long > 4) {
            k.beam(v(x, 0.12, -long / 2 + 0.1), v(x, 0.12, long / 2 - 0.1), v(0, 1, 0), .{ .w = 0.15, .h = 0.14, .bevel = 0.018, .step = 0.5, .wander = 0.006, .salt = salt + 9 }, blend(timber.tar, wood, 0.4));

            for (0..k.count(long / 1.6)) |i| {
                const z = -long / 2 + 0.3 + 1.6 * num(i);

                if (z < long / 2 - 0.2) k.bar(.{ x - 0.07, 0, z - 0.12 }, .{ x + 0.07, 0.055, z + 0.12 }, .{ .w = 0, .h = 0, .bevel = 0.008 }, timber.tar);
            }

            k.layer = k.plaster;

            var z = -long / 2 + 0.4;
            var i: usize = 0;

            while (z < long / 2 - 0.8) : (i += 1) {
                const run = @min(long / 2 - 0.2 - z, 0.8 + 2.2 * hash(salt + i, 141));

                k.pillow(v(x, 0.185, z + run / 2), .{ .w = 0.17, .d = run, .h = 0.09 + 0.05 * hash(salt + i, 142), .salt = salt + i, .rows = 8, .cols = k.count(run / 0.07) + 4, .edge = 7 });
                z += run + 0.3 + 0.9 * hash(salt + i, 143);
            }

            k.layer = k.detail;
        }
    }

    k.layer = k.plaster;

    for (0..k.count(wide * long / 9)) |i| {
        const w = 0.8 + 1.6 * hash(salt + i, 145);
        const d = 0.6 + 1.5 * hash(salt + i, 146);
        const x = (hash(salt + i, 147) - 0.5) * @max(0, wide - w);
        const z = (hash(salt + i, 148) - 0.5) * @max(0, long - d);

        k.pillow(v(x, -0.012, z), .{ .w = @min(w, wide), .d = d, .h = 0.035 + 0.06 * hash(salt + i, 149), .salt = salt + i * 3, .rows = 24, .cols = 24, .ragged = 0.34, .edge = 2.4 });
    }

    fringe(v(-wide / 2, -0.03, 0), long / 2, salt + 900, 0.7);
    fringe(v(wide / 2, -0.03, 0), long / 2, salt + 1900, 0.5);

    if (long > 7) {
        k.layer = k.cloth;

        for (0..5) |i| k.coil(v(wide / 2 - 0.6, 0.02 + 0.022 * num(i), long / 2 - 0.8), v(0.03, 1, 0.02 * num(i)), 0.3 - 0.018 * num(i), 0.014, 1, dim(hemp, 0.8 + 0.1 * num(i % 3)));

        ladder(v(-wide / 2 - 0.05, 0.4, long * 0.22), top + 1.6);
    }
}

fn ladder(at: Vec3, deep: f32) void {
    k.layer = k.metal;

    for ([_]f32{ -0.22, 0.22 }) |o| k.round(at.add(v(0, -deep, o)), at.add(v(0, 0.02, o)), 0.022, 0.022, .{ .sides = 9, .step = 0.6, .caps = iron }, .{ 92, 74, 60 });
    for (0..k.count(deep / 0.28)) |i| k.round(at.add(v(0, -0.1 - 0.28 * num(i), -0.22)), at.add(v(0, -0.1 - 0.28 * num(i), 0.22)), 0.015, 0.015, .{ .sides = 8, .step = 0.3 }, .{ 92, 74, 60 });
}

fn pile(foot: Vec3, top: f32, wet: bool) void {
    const salt = saltOf(foot.x, foot.z);
    const lean = v(0.05 * (hash(salt, 151) - 0.5), 0, 0.05 * (hash(salt, 152) - 0.5));
    const low = @max(foot.y, -2.5);

    k.layer = k.detail;
    if (wet) k.stain = .{ .low = 0.3, .high = 1.0, .c = timber.soaked, .k = 0.92 };
    k.round(v(foot.x, low, foot.z).add(lean), v(foot.x, top, foot.z), 0.2, 0.17, .{ .sides = 16, .step = 0.22, .lump = 0.09, .salt = salt, .fade = 0.4, .caps = wood }, timber.piling(foot.x, foot.z));
    k.stain = null;

    if (k.fast) return;

    k.layer = k.metal;
    k.round(v(foot.x, top - 0.42, foot.z), v(foot.x, top - 0.36, foot.z), 0.185, 0.185, .{ .sides = 16 }, .{ 82, 62, 50 });

    if (!wet) return;

    k.layer = k.plaster;
    k.boulder(v(foot.x, 0.03, foot.z), .{ .r = v(0.36, 0.1, 0.36), .salt = salt, .c = .{ 168, 196, 212 }, .rows = 10, .cols = 21, .square = 0, .lump = 0.24 });

    for (0..7) |i| {
        const a = std.math.tau * hash(salt + i, 154);

        k.boulder(v(foot.x + @cos(a) * 0.19, 0.22 + 0.5 * hash(salt + i, 155), foot.z + @sin(a) * 0.19), .{ .r = v(0.05, 0.09 + 0.08 * hash(salt + i, 156), 0.05), .salt = salt + i, .c = .{ 188, 212, 226 }, .rows = 7, .cols = 9, .square = 0 });
    }
}

fn net(a: Vec3, b: Vec3, tall: f32, salt: usize) void {
    const cell: f32 = if (k.coarse) 0.32 else 0.16;
    const n = k.count(b.sub(a).length() / cell);
    const m = k.count(tall / cell);
    const Drape = struct {
        a: Vec3,
        b: Vec3,
        tall: f32,
        n: usize,
        m: usize,
        seed: f32,

        fn at(q: @This(), i: usize, j: usize) Vec3 {
            const s = num(i) / num(q.n);
            const t = num(j) / num(q.m);

            return q.a.lerp(q.b, s + 0.012 * k.noise(v(s * 9, t * 5, q.seed))).add(v(0.16 * t * k.noise(v(s * 6 + q.seed, t * 2, 1)) + 0.06 * @sin(s * 23 + q.seed) * t, -q.tall * t * (0.86 + 0.2 * k.noise(v(s * 4, q.seed, 3))), 0));
        }
    };
    const d = Drape{ .a = a, .b = b, .tall = tall, .n = n, .m = m, .seed = num(salt % 733) * 1.3 };
    const tone: Tone = ([3]Tone{ .{ 92, 112, 98 }, .{ 128, 104, 74 }, .{ 84, 96, 112 } })[salt % 3];

    k.layer = k.cloth;

    const thread: f32 = if (k.coarse) 0.008 else 0.0045;

    for (0..n) |i| {
        for (0..m) |j| {
            if ((i + j) % 2 == 0) {
                k.round(d.at(i, j), d.at(i + 1, j + 1), thread, thread, .{ .sides = 3, .step = 9, .fade = 0 }, tone);
            } else k.round(d.at(i + 1, j), d.at(i, j + 1), thread, thread, .{ .sides = 3, .step = 9, .fade = 0 }, tone);
        }
    }

    k.layer = k.plaster;

    for (0..n / 3) |i| {
        const p = d.at(i * 3 + 1, m);

        k.boulder(p, .{ .r = v(0.045, 0.045, 0.06), .salt = salt + i, .c = .{ 186, 120, 62 }, .rows = 7, .cols = 9, .square = 0, .lump = 0.02 });
    }
}

fn rack(f: parts.Frame, long: f32) void {
    const n = k.count(long / 3);
    const pole: Tone = .{ 118, 108, 96 };
    const rails = [_][2]f32{ .{ 0, 4.1 }, .{ -0.75, 2.95 }, .{ 0.75, 2.95 }, .{ -1.45, 1.6 }, .{ 1.45, 1.6 } };
    const salt = saltOf(f.x, f.z);

    k.base = setOf(f);

    for (0..n + 1) |i| {
        const z = -long / 2 + long * num(i) / num(n);

        k.layer = k.detail;

        for ([_]f32{ -1, 1 }) |e| k.round(v(e * 2.3, -0.4, z), v(-e * 0.35, 4.6, z + 0.1 * e), 0.1, 0.065, .{ .sides = 12, .step = 0.25, .lump = 0.12, .salt = salt + i * 2 + (if (e > 0) @as(usize, 1) else 0), .caps = .{ 164, 142, 108 }, .fade = 0.3 }, pole);

        if (k.fast) continue;

        k.layer = k.cloth;

        for (rails) |r| k.coil(v(r[0], r[1], z - 0.05), v(0.2, 0.3, 1), 0.105, 0.012, 5, hemp);

        k.layer = k.plaster;
        for ([_]f32{ -2.2, 2.2 }) |x| k.pillow(v(x, -0.02, z), .{ .w = 0.9, .d = 0.8, .h = 0.24, .salt = salt + i, .rows = 14, .cols = 14, .edge = 2 });
    }

    for (rails, 0..) |r, i| {
        k.layer = k.detail;
        k.round(v(r[0], r[1], -long / 2 - 0.5), v(r[0], r[1], long / 2 + 0.5), 0.07, 0.055, .{ .sides = 11, .step = 0.3, .lump = 0.13, .salt = salt + i + 50, .caps = .{ 164, 142, 108 }, .fade = 0.3, .sag = 0.05 }, pole);

        if (k.fast) continue;

        k.layer = k.plaster;

        for (0..3) |j| {
            const run = 0.8 + 1.6 * hash(salt + i * 9 + j, 161);
            const z = -long / 2 + 0.6 + (long - 3) * hash(salt + i * 9 + j, 162);

            k.pillow(v(r[0], r[1] + 0.045, z + run / 2), .{ .w = 0.1, .d = run, .h = 0.07, .salt = salt + i + j, .rows = 7, .cols = 24, .edge = 6 });
        }

        for (0..n) |j| {
            if (hash(salt + i * 11 + j, 163) < 0.35) continue;

            const z = -long / 2 + long * num(j) / num(n);

            net(v(r[0], r[1] - 0.05, z + 0.25), v(r[0], r[1] - 0.05, z + long / num(n) - 0.25), if (i == 0) 1.0 else 1.15, salt + i * 11 + j);
        }
    }
}

const Hull = struct {
    const long: f32 = 5.4;

    fn at(s: f32, a: f32) Vec3 {
        const beam = 0.92 * @sqrt(@max(0.0001, 1 - std.math.pow(f32, @abs(s * 2 - 0.86) / 1.16, 2.6)));
        const sheer = 0.62 + 0.34 * (s * 2 - 0.8) * (s * 2 - 0.8);
        const rocker = 0.10 * (s * 2 - 1) * (s * 2 - 1);
        const m = @abs(a);

        return v(beam * @as(f32, std.math.sign(a)) * std.math.pow(f32, m, 0.62), rocker + (sheer - rocker) * std.math.pow(f32, m, 2.2), (s - 0.5) * long);
    }

    fn out(s: f32, a: f32) Vec3 {
        const e: f32 = 0.004;
        const along = at(@min(1, s + e), a).sub(at(@max(0, s - e), a));
        const over_ = at(s, @min(1, a + e)).sub(at(s, @max(-1, a - e)));
        const n = along.cross(over_).neg();

        if (n.length() < 1e-9) return v(0, -1, 0);

        const q = n.normalize();

        return if (q.dot(at(s, a).sub(v(0, 0.7, (s - 0.5) * long))) < 0) q.neg() else q;
    }
};

const Strake = struct {
    a0: f32,
    a1: f32,
    side: f32,
    lift: [2]f32,
    c: Tone,
    rows: usize,
    salt: usize,

    pub fn at(q: Strake, i: usize, j: usize) k.Knot {
        const s = 0.004 + 0.992 * num(i) / num(q.rows - 1);
        const t = num(j) / 3;
        const a = q.side * (q.a0 + (q.a1 - q.a0) * t);
        const lift = q.lift[0] + (q.lift[1] - q.lift[0]) * t + 0.0015 * k.noise(v(s * 30, num(q.salt % 97), t));
        const p = Hull.at(s, a);
        const wear = 0.84 + 0.2 * k.noise(v(s * 22, t * 1.5, num(q.salt % 89))) + 0.12 * hash(q.salt, 171);

        return .{ .p = p.add(Hull.out(s, a).scale(lift)), .c = blend(dim(q.c, wear), .{ 128, 116, 102 }, 0.55 * @max(0, k.rough(v(s * 40, a * 12, num(q.salt % 61))) - 0.1) * 2) };
    }
};

fn boat(spot: Vec3, yaw: f32, keel_up: bool, tone: Tone) void {
    const salt = saltOf(spot.x, spot.z);
    const posed = (Set{ .o = spot }).yawed(yaw).rolled(if (keel_up) 0 else 0.16);

    k.base = if (keel_up) posed.then(.{ .x = v(-1, 0, 0), .y = v(0, -1, 0) }) else posed;
    k.layer = k.detail;

    const strakes: usize = if (k.fast) 2 else 7;
    const rows: usize = if (k.fast) 8 else k.mesh(36);

    for ([_]f32{ -1, 1 }) |side| {
        for (0..strakes) |i| {
            const a0 = num(i) / num(strakes);
            const a1 = num(i + 1) / num(strakes) + if (k.fast) @as(f32, 0) else 0.02;
            const id = salt + i * 3 + (if (side > 0) @as(usize, 100) else 0);
            const skin: Tone = if (i + 1 == strakes) .{ 192, 184, 166 } else tone;
            const lap: f32 = if (k.fast) 0 else 0.018;

            k.weave(rows, 4, v(side * 0.5, -0.5, 0), Strake{ .a0 = a0, .a1 = @min(1, a1), .side = side, .lift = .{ lap, 0.002 }, .c = skin, .rows = rows, .salt = id });
            k.weave(rows, 4, v(-side * 0.5, 0.8, 0), Strake{ .a0 = a0, .a1 = @min(1, a1), .side = side, .lift = .{ -0.012, -0.014 }, .c = .{ 134, 110, 82 }, .rows = rows, .salt = id + 7 });

            if (!k.fast) k.weave(rows, 4, v(0, -1, 0), Strake{ .a0 = a0, .a1 = a0 + 0.001, .side = side, .lift = .{ 0.019, -0.004 }, .c = dim(skin, 0.5), .rows = rows, .salt = id });
        }
    }

    const Rail = struct {
        fn along(a: f32, lift: f32, s: k.Beam, c: Tone) void {
            for (0..18) |i| {
                const s0 = 0.006 + 0.988 * num(i) / 18;
                const s1 = 0.006 + 0.988 * num(i + 1) / 18;

                k.beam(Hull.at(s0, a).add(v(0, lift, 0)), Hull.at(s1, a).add(v(0, lift, 0)), v(0, 1, 0), s, c);
            }
        }
    };

    if (k.fast) return;

    for ([_]f32{ -1, 1 }) |a| Rail.along(a, 0, .{ .w = 0.07, .h = 0.045, .bevel = 0.012, .step = 1, .salt = salt, .ends = false }, .{ 142, 116, 82 });

    Rail.along(0, -0.035, .{ .w = 0.05, .h = 0.1, .bevel = 0.01, .step = 1, .salt = salt, .ends = false }, .{ 96, 78, 62 });

    for ([_]f32{ 0.004, 0.996 }) |s| k.beam(Hull.at(s, 0).add(v(0, -0.08, 0)), Hull.at(s, 1).mul(v(0, 1, 1)).add(v(0, 0.14, if (s < 0.5) -0.05 else 0.05)), v(0, 0, 1), .{ .w = 0.06, .h = 0.09, .bevel = 0.014, .step = 0.15, .salt = salt }, .{ 112, 90, 68 });
    for (1..12) |i| {
        const s = num(i) / 12;

        for (0..12) |j| {
            const a0 = (num(j) / 12 * 2 - 1) * 0.98;
            const a1 = (num(j + 1) / 12 * 2 - 1) * 0.98;

            k.beam(Hull.at(s, a0).sub(Hull.out(s, a0).scale(0.026)), Hull.at(s, a1).sub(Hull.out(s, a1).scale(0.026)), v(0, 0, 1), .{ .w = 0.028, .h = 0.035, .bevel = 0.006, .step = 1, .salt = salt + i, .ends = false }, .{ 122, 98, 72 });
        }
    }

    if (keel_up) {
        k.base = posed;

        for ([_]f32{ -1.4, 1.3 }) |z| {
            k.round(v(-1.05, -0.78, z), v(1.05, -0.78, z), 0.08, 0.075, .{ .sides = 11, .lump = 0.1, .salt = salt, .caps = wood }, .{ 104, 88, 72 });

            for ([_]f32{ -0.8, 0.8 }) |x| k.round(v(x, -1.1, z - 0.1), v(x, -0.72, z), 0.07, 0.06, .{ .sides = 10, .lump = 0.1, .salt = salt + 1, .caps = wood }, .{ 104, 88, 72 });
        }

        k.layer = k.plaster;
        const Coat = struct {
            seed: f32,

            pub fn at(q: @This(), i: usize, j: usize) k.Knot {
                const s = 0.1 + 0.8 * num(i) / 39;
                const t = num(j) / 17 * 2 - 1;
                const cover = 0.5 * (1 + 0.3 * k.noise(v(s * 9, q.seed, 1)));
                const p = Hull.at(s, t * cover);
                const full = std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(t), 5)) * @max(0, 1 - std.math.pow(f32, @abs(num(i) / 39 * 2 - 1), 8)), 0.45);

                return .{ .p = v(p.x, -p.y + 0.02 + 0.13 * full * (1 + 0.3 * k.noise(v(s * 11, t * 2, q.seed))), p.z), .c = blend(snow_low, snow, full * 1.1) };
            }
        };

        k.weave(40, 18, v(0, 1, 0), Coat{ .seed = num(salt % 503) });

        return;
    }

    for ([_]f32{ 0.25, 0.5, 0.74 }, 0..) |s, i| {
        const w = Hull.at(s, 0.75).x;

        k.beam(v(-w, 0.42, (s - 0.5) * Hull.long), v(w, 0.42, (s - 0.5) * Hull.long), v(0, 1, 0), .{ .w = 0.24, .h = 0.035, .bevel = 0.009, .step = 0.3, .salt = salt + i }, .{ 156, 130, 96 });
        k.layer = k.plaster;
        k.pillow(v(0, 0.435, (s - 0.5) * Hull.long), .{ .w = w * 1.6, .d = 0.24, .h = 0.08, .salt = salt + i, .rows = 20, .cols = 10 });
        k.layer = k.detail;
    }

    for ([_]f32{ -0.3, 0.24 }) |x| {
        k.round(v(x, 0.5, -1.9), v(x * 0.8, 0.52, 1.1), 0.022, 0.024, .{ .sides = 9, .step = 0.3 }, .{ 172, 146, 108 });
        k.beam(v(x * 0.8, 0.52, 1.1), v(x * 0.78, 0.53, 1.8), v(0, 1, 0), .{ .w = 0.13, .h = 0.022, .bevel = 0.008, .step = 0.12 }, .{ 172, 146, 108 });
    }

    k.layer = k.plaster;
    k.pillow(v(0, 0.1, -0.1), .{ .w = 1.0, .d = 3.7, .h = 0.14, .salt = salt, .rows = 20, .cols = 40, .edge = 2.2, .ragged = 0.2 });
}

fn bank(a: [2]f32, b: [2]f32, tall: f32, wide: f32) void {
    const Mound = struct {
        a: [2]f32,
        b: [2]f32,
        side: [2]f32,
        long: f32,
        tall: f32,
        wide: f32,
        rows: usize,
        cols: usize,
        seed: f32,

        pub fn at(q: @This(), i: usize, j: usize) k.Knot {
            const s = num(i) / num(q.rows - 1);
            const t = num(j) / num(q.cols - 1) * 2 - 1;
            const mid = s * 2 - 1;
            const body = std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(mid), 3.4)), 0.62);
            const sway = 0.3 * q.wide * k.noise(v(s * q.long * 0.35 + q.seed, 3, 1));
            const o = t * q.wide * 2.1 * (0.5 + 0.5 * body) + sway;
            const x = q.a[0] + (q.b[0] - q.a[0]) * s + q.side[0] * o;
            const z = q.a[1] + (q.b[1] - q.a[1]) * s + q.side[1] * o;
            const lean = t - 0.16;
            const bell = @max(0, 1 - lean * lean * (if (lean > 0) @as(f32, 1.42) else 0.75)) / (1 + 2.6 * lean * lean);
            const hump = bell * bell * (3 - 2 * bell);
            const lump = 1 + 0.24 * k.noise(v(x * 0.8 + q.seed, 1, z * 0.8)) + 0.09 * k.noise(v(x * 2.4, q.seed, z * 2.4)) + 0.03 * k.noise(v(x * 7, 5, z * 7));
            const high = q.tall * body * hump * lump;
            const skirt: f32 = if (@abs(t) > 0.97 or @abs(mid) > 0.985) -0.12 else -0.02;

            return .{ .p = v(x, ground(x, z) + high + skirt * (1 - hump * body), z), .c = blend(trodden_low, trodden, 0.3 + 0.8 * hump * body) };
        }
    };
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];
    const long = @sqrt(dx * dx + dz * dz);
    const rows = if (k.fast) 9 else k.mesh(k.count(long / 0.15) + 6);
    const cols: usize = if (k.fast) 7 else k.mesh(k.count(wide * 2.9 / 0.15) + 4);
    const tail = [2]f32{ dx / long * 0.5, dz / long * 0.5 };

    k.layer = ledger.forms.drifted;
    k.weave(rows, cols, v(0, 1, 0), Mound{ .a = .{ a[0] - tail[0], a[1] - tail[1] }, .b = .{ b[0] + tail[0], b[1] + tail[1] }, .side = .{ -dz / long, dx / long }, .long = long + 1, .tall = tall, .wide = wide, .rows = rows, .cols = cols, .seed = num(saltOf(a[0], a[1]) % 2011) * 0.7 });

    if (k.fast) return;

    const salt = saltOf(a[0], a[1]);

    for (0..k.count(long * wide * if (k.coarse) @as(f32, 1.1) else 2.4)) |i| {
        const s = hash(salt + i, 191);
        const o = (hash(salt + i, 192) - 0.5) * 2.7 * wide * (0.5 + 0.5 * @sin(std.math.pi * s));
        const x = a[0] + dx * s - dz / long * o;
        const z = a[1] + dz * s + dx / long * o;
        const off = @abs(o) / wide;
        const size = 0.05 + 0.17 * hash(salt + i, 193) * hash(salt + i, 194);
        const high = tall * std.math.pow(f32, @max(0, 1 - off * off * 0.7), 1.6) * std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(s * 2 - 1), 3.4)), 0.62);

        k.boulder(v(x, ground(x, z) + high * 0.94 + size * 0.2, z), .{ .r = v(size * 1.2, size * 0.86, size), .salt = salt + i, .c = trodden, .rows = 7, .cols = 9, .square = 0.5, .lump = 0.24 });
    }
}

fn stack(f: parts.Frame, x0: f32, x1: f32, z: f32, tall: f32, deep: f32) void {
    const salt = saltOf(f.x + x0, f.z);
    const r: f32 = 0.068;

    k.base = setOf(f);
    k.layer = k.detail;

    if (k.fast) {
        k.layer = k.bark;
        k.bar(.{ x0, -0.2, z }, .{ x1, tall, z + deep }, .{ .w = 0, .h = 0 }, .{ 138, 112, 84 });

        return;
    }

    const rows = k.count((tall + 0.2) / (r * 1.8));

    for (0..rows) |j| {
        const y = -0.2 + r + num(j) * r * 1.8;
        const n = k.count((x1 - x0) / (r * 2.08));

        for (0..n) |i| {
            const id = salt + j * 97 + i;
            const x = x0 + r * 2.08 * (num(i) + if (j % 2 == 0) @as(f32, 0.5) else 0.96) + 0.012 * (hash(id, 181) - 0.5);

            if (x > x1 - r * 0.5) continue;

            const size = r * (0.86 + 0.28 * hash(id, 182));
            const end = z + deep + 0.07 * (hash(id, 183) - 0.6);
            const split = hash(id, 184) < 0.55;

            k.round(v(x, y, end), v(x, y, z + 0.04), size, size, .{ .sides = if (split) 5 else 11, .step = 0.25, .lump = if (split) 0.3 else 0.08, .salt = id, .caps = blend(.{ 152, 116, 76 }, .{ 200, 166, 118 }, hash(id, 185)), .fade = 0.35 }, if (split) blend(.{ 148, 116, 80 }, .{ 118, 88, 62 }, hash(id, 186)) else blend(.{ 70, 58, 50 }, .{ 126, 110, 96 }, hash(id, 187)));
        }
    }

    for ([_]f32{ x0 - 0.05, x1 + 0.05 }) |x| {
        for ([_]f32{ z + 0.09, z + deep - 0.06 }) |o| k.round(v(x, -0.4, o), v(x, tall + 0.16, o), 0.036, 0.03, .{ .sides = 9, .lump = 0.1, .salt = salt, .caps = wood }, .{ 112, 96, 78 });
    }

    k.layer = k.plaster;
    k.pillow(v((x0 + x1) / 2, tall - 0.04, z + deep / 2 + 0.01), .{ .w = x1 - x0 + 0.1, .d = deep + 0.1, .h = 0.2, .salt = salt, .rows = k.count((x1 - x0) / 0.07), .cols = 16, .edge = 5 });
}
