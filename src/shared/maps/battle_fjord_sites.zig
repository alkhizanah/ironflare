const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const parts = @import("battle_parts.zig");
const t = @import("battle_fjord_timber.zig");
const forms = @import("battle_fjord_forms.zig");
const works = @import("battle_fjord_works.zig");
const ledger = @import("battle_fjord_ledger.zig");
const yards = @import("battle_fjord_yards.zig");
const steel = @import("battle_fjord_steel.zig");

const vec = api.vec;
const paint = forms.paint;
const small = forms.small;

const Frame = parts.Frame;
const world = Frame{ .x = 0, .z = 0, .y = 0 };

pub const deck_y: f32 = 42;
pub const crest_y: f32 = 68;
pub const quay_y: f32 = 3.5;

fn num(i: usize) f32 {
    return @floatFromInt(i);
}

fn owner() void {
    parts.owner += 1;
}

pub fn shoreX(z: f32) f32 {
    var x: f32 = 40;

    while (x < 260 and land.height(x, z) < 0.6) x += 1;

    return x;
}

fn piles(x0: f32, x1: f32, z0: f32, z1: f32, top: f32, gap: f32) void {
    const nx: usize = @max(1, @as(usize, @intFromFloat(@round((x1 - x0) / gap))));
    const nz: usize = @max(1, @as(usize, @intFromFloat(@round((z1 - z0) / gap))));
    const before = t.swap(.swapped);

    defer parts.craft = before;

    for (0..nx + 1) |i| {
        for (0..nz + 1) |j| {
            const x = x0 + (x1 - x0) * num(i) / num(nx);
            const z = z0 + (z1 - z0) * num(j) / num(nz);
            const foot = @max(-14, land.height(x, z) - 0.6);

            if (foot > top - 0.4) continue;

            const wet = land.height(x, z) < 0.6;
            ledger.note(.{ .pile = .{ .foot = vec(x, foot, z), .top = top, .wet = wet } });
            forms.tubeEnds(6, vec(x, foot, z), vec(x, top, z), 0.19, 0.17, forms.seen(paint(forms.bark, t.piling(x, z))), if (wet) t.soaked else t.tar);
            forms.mass(x - 0.17, foot, z - 0.17, x + 0.17, top, z + 0.17);

            if (wet) forms.lathe(6, x, 0, z, &.{ .{ 0.34, -0.05 }, .{ 0.24, 0.1 }, .{ 0.19, 0.18 } }, small(paint(forms.smooth, .{ 150, 172, 186 })));
            if (i < nx and j % 2 == 0 and top - foot > 1.6) {
                const x2 = x0 + (x1 - x0) * num(i + 1) / num(nx);

                ledger.note(.{ .brace = .{ .a = vec(x, @max(foot + 0.7, 0.4), z), .b = vec(x2, top - 0.25, z) } });
                forms.rod(vec(x, @max(foot + 0.7, 0.4), z), vec(x2, top - 0.25, z), 0.07, paint(forms.grain, t.tar));
            }
        }
    }
}

fn planking(x0: f32, x1: f32, z0: f32, z1: f32, top: f32) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .deck = .{ .x0 = x0, .x1 = x1, .z0 = z0, .z1 = z1, .top = top } });
    owner();
    t.both(world, .{ x0, top - 0.22, z0 }, .{ x1, top, z1 }, if (x1 - x0 < z1 - z0) .wood else .planks, t.decking(x0, z0));
    forms.icicles(vec(x0, top - 0.2, z0), vec(x0, top - 0.2, z1), @intFromFloat(@abs(z0)));

    if (x1 - x0 < 5 and z1 - z0 > 5) {
        const heap = 0.55;

        forms.flat(.{ vec(x0, top + 0.05, z0), vec(x0 + heap, top + 0.02, z0), vec(x0 + heap, top + 0.02, z1), vec(x0, top + 0.13, z1) }, vec(0, 1, 0), paint(forms.drifted, t.snow));
    }

    piles(x0 + 0.3, x1 - 0.3, z0 + 0.3, z1 - 0.3, top - 0.2, 4.4);
}

fn rack(x: f32, z: f32, long: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };
    const n: usize = @intFromFloat(@round(long / 3));
    const pole = forms.seen(paint(forms.grain, t.grey_wood));

    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .rack = .{ .f = f, .long = long } });
    owner();
    t.claim(x, z, 0, 5, long);

    for (0..n + 1) |i| {
        const cz = -long / 2 + long * num(i) / num(n);

        for ([_]f32{ -1, 1 }) |k| forms.tube(5, f.at(k * 2.3, -0.3, cz), f.at(-k * 0.35, 4.6, cz + 0.1 * k), 0.1, 0.07, pole);

        forms.mass(x - 2.2, f.y, z + cz - 0.12, x - 1.4, f.y + 1.6, z + cz + 0.12);
        forms.mass(x + 1.4, f.y, z + cz - 0.12, x + 2.2, f.y + 1.6, z + cz + 0.12);
    }

    for ([_][2]f32{ .{ 0, 4.1 }, .{ -0.75, 2.95 }, .{ 0.75, 2.95 }, .{ -1.45, 1.6 }, .{ 1.45, 1.6 } }, 0..) |p, j| {
        const a = f.at(p[0], p[1], -long / 2 - 0.5);
        const b = f.at(p[0], p[1], long / 2 + 0.5);

        forms.tube(5, a, b, 0.07, 0.06, pole);

        for (0..@as(usize, @intFromFloat(long * 1.6))) |i| {
            if (forms.jag(i + j * 40, 301) < 0.35) continue;

            const q = a.lerp(b, (num(i) + 0.5) / @floor(long * 1.6));
            const drop = 0.4 + 0.35 * forms.jag(i + j * 40, 303);

            forms.twoSided(.{ q, q.add(vec(0, 0, 0.16)), q.add(vec(0.05, -drop, 0.13)), q.add(vec(0.05, -drop, 0.03)) }, small(paint(forms.grain, api.mix3(.{ 150, 128, 98 }, .{ 176, 160, 134 }, forms.jag(i, 305)))));
        }
    }
}

fn village() void {
    const top: f32 = 2.7;
    const shades = [_][3]f32{ t.red, t.red, t.ochre, t.red, t.barn, t.red, t.ochre, t.red, t.red, t.cream, t.barn, t.red };
    var z: f32 = -452;

    for (shades, 0..) |shade, i| {
        const wide = 6.4 + 1.3 * @mod(num(i) * 0.618, 1);
        const mid = z + wide / 2;
        const shore = shoreX(mid);
        const deep = 8.2 + 2.6 * @mod(num(i) * 0.37, 1);
        const x = shore - deep / 2 - 0.4 - 3.4 * @mod(num(i) * 0.53, 1);

        if (roads.distance(x, mid) > 13 and x > 60) {
            _ = t.cabin(.{ .x = x, .z = mid, .q = if (i % 3 == 1) 1 else 3, .w = wide, .d = deep, .tall = if (i % 4 == 2) 4.6 else 3, .wall = shade, .trim = if (i % 5 == 2) t.barn else t.white, .level = top + 0.05, .place = 0 });
            owner();
            piles(x - deep / 2 + 0.3, x + deep / 2 - 0.3, z + 0.3, z + wide - 0.3, top - 0.1, 3.2);
            planking(x - deep / 2 - 3.2, x - deep / 2, z - 0.8, z + wide + 0.8, top);
            planking(x + deep / 2, shore + 5, mid - 1.1, mid + 1.1, top);

            if (i % 3 == 0) planking(x - deep / 2 - 15, x - deep / 2 - 3.2, mid - 1.2, mid + 1.2, top - 0.5);
        }

        z += wide + 3.4;
    }

    const big = shoreX(-318);

    _ = t.hall(.{ .x = big - 15, .z = -318, .q = 3, .w = 13, .d = 22, .h = 5.4, .pitch = 0.7, .open = 2, .wall = t.ochre, .level = top + 0.05, .place = 0, .drops = 5 });
    owner();
    piles(big - 26, big - 5, -324, -312, top - 0.1, 3.6);
    planking(big - 32, big - 26, -327, -309, top);
    planking(big - 5, big + 6, -320, -316, top);

    for ([_][2]f32{ .{ 196, -444 }, .{ 200, -426 }, .{ 197, -406 }, .{ 201, -386 } }, 0..) |p, i| {
        _ = t.cabin(.{ .x = p[0], .z = p[1], .q = 3, .w = 7.4, .d = 8, .wall = shades[(i * 5 + 1) % shades.len], .place = 0 });
    }

    rack(118, -470, 15);
    rack(126, -478, 12);
    rack(134, -470, 12);
}

fn bridge() void {
    const from: f32 = -184;
    const to: f32 = 70;
    const z0: f32 = 435.4;
    const z1: f32 = 444.6;
    const left: f32 = -134;
    const right: f32 = 20;
    const n = 26;

    for (0..n) |i| {
        const a = from + (to - from) * num(i) / n;
        const b = from + (to - from) * num(i + 1) / n;

        owner();
        t.both(world, .{ a, deck_y - 0.7, z0 }, .{ b, deck_y + 0.02, z1 }, .concrete, t.concrete);
        world.put(.{ a, deck_y + 0.02, 436.6 }, .{ b, deck_y + 0.05, 443.4 }, .concrete, .{ 98, 101, 106 }, .{ .solid = false });

        ledger.note(.{ .soffit = .{ .a = vec(a, deck_y - 0.7, (z0 + z1) / 2), .b = vec(b, deck_y - 0.7, (z0 + z1) / 2) } });

        for ([_]f32{ z0, z1 - 0.3 }) |z| {
            steel.girder(world, .{ a, deck_y - 2.3, z }, .{ b, deck_y - 1.9, z + 0.3 }, t.steel);

            const before = t.swap(.swapped);

            ledger.note(.{ .parapet = .{ .a = vec(a, deck_y, z + 0.06), .b = vec(b, deck_y, z + 0.06), .side = if (z > 440) 1 else -1 } });
            world.put(.{ a, deck_y + 0.02, z }, .{ b, deck_y + 1.1, z + 0.12 }, .metal, t.steel, .{ .fine = true });
            parts.craft = before;
            steel.girder(world, .{ a, deck_y - 2, z }, .{ a + 0.35, deck_y - 0.6, z + 0.3 }, t.steel);
        }
    }

    for ([_]f32{ left, right }) |x| {
        owner();

        for ([_]f32{ z0 - 2.4, z1 + 0.2 }) |z| {
            steel.cast(world, .{ x - 1.7, -34, z }, .{ x + 1.7, deck_y - 2.4, z + 2.2 }, t.pale_concrete, true);
            steel.cast(world, .{ x - 1.25, deck_y - 2.4, z + 0.1 }, .{ x + 1.25, 84, z + 2.1 }, t.pale_concrete, true);
        }

        for ([_]f32{ deck_y - 4.6, 64, 81 }) |y| steel.cast(world, .{ x - 1.1, y, z0 - 0.3 }, .{ x + 1.1, y + 2.2, z1 + 0.3 }, t.pale_concrete, true);
    }

    const Line = struct { x0: f32, y0: f32, x1: f32, y1: f32 };
    var lines: [28]Line = undefined;
    var count: usize = 0;

    for (0..18) |i| {
        const a = num(i) / 9 - 1;
        const b = num(i + 1) / 9 - 1;
        const mid = (left + right) / 2;
        const span = (right - left) / 2;

        lines[count] = .{ .x0 = mid + a * span, .y0 = 46 + 37 * a * a, .x1 = mid + b * span, .y1 = 46 + 37 * b * b };
        count += 1;
    }

    for (0..5) |i| {
        const a = num(i) / 5;
        const b = num(i + 1) / 5;

        lines[count] = .{ .x0 = left - (left - from) * b, .y0 = 83 - 40 * b, .x1 = left - (left - from) * a, .y1 = 83 - 40 * a };
        lines[count + 1] = .{ .x0 = right + (to - right) * a, .y0 = 83 - 40 * a, .x1 = right + (to - right) * b, .y1 = 83 - 40 * b };
        count += 2;
    }

    for ([_]f32{ z0 - 1.4, z1 + 1.1 }) |z| {
        for (lines[0..count]) |l| {
            owner();

            const before = t.swap(.swapped);

            defer parts.craft = before;
            steel.cable(vec(l.x0, l.y0 + 0.16, z + 0.16), vec(l.x1, l.y1 + 0.16, z + 0.16), 0.17);
            world.put(.{ l.x0, @min(l.y0, l.y1), z }, .{ l.x1, @max(l.y0, l.y1), z + 0.32 }, .metal, t.iron, .{ .shape = .slope, .rise = if (l.y1 > l.y0) .pos_x else .neg_x, .solid = false });

            const low = @min(l.y0, l.y1);

            if (low > deck_y + 1) steel.cable(vec(l.x1, deck_y - 0.4, z + 0.15), vec(l.x1, l.y1 + 0.1, z + 0.15), 0.045);
            if (low > deck_y + 1) world.put(.{ l.x1 - 0.05, deck_y - 0.4, z + 0.1 }, .{ l.x1 + 0.05, l.y1, z + 0.2 }, .metal, t.iron, .{ .solid = false });
        }
    }
}

const arch = land.arch;

fn dam() void {
    const n = 18;

    for (0..n) |i| {
        const z0 = -110 + 142 * num(i) / n;
        const z1 = -110 + 142 * num(i + 1) / n;
        const x = arch((z0 + z1) / 2);
        const spill = i >= 7 and i <= 10;
        const before = t.swap(.swapped);

        defer parts.craft = before;
        ledger.note(.{ .dam = .{ .x = x, .z0 = z0, .z1 = z1, .spill = spill } });
        owner();
        t.both(world, .{ x - 13, 6, z0 }, .{ x + 1, 30, z1 }, .concrete, t.concrete);
        t.both(world, .{ x - 9, 30, z0 }, .{ x + 1, 50, z1 }, .concrete, t.concrete);
        t.both(world, .{ x - 6, 50, z0 }, .{ x + 1, if (spill) 60 else 66.6, z1 }, .concrete, t.concrete);
        t.both(world, .{ x - 7, 66.6, z0 }, .{ x + 1.6, crest_y, z1 }, .concrete, t.pale_concrete);
        t.both(world, .{ x - 7, crest_y, z0 }, .{ x - 6.6, crest_y + 1.1, z1 }, .concrete, t.pale_concrete);
        t.both(world, .{ x + 1.2, crest_y, z0 }, .{ x + 1.6, crest_y + 1.1, z1 }, .concrete, t.pale_concrete);
        world.put(.{ x - 7.7, 6, z0 - 0.6 }, .{ x - 6, 66.6, z0 + 0.6 }, .concrete, t.pale_concrete, .{});
        world.put(.{ x - 7.7, 6, z0 - 0.6 }, .{ x - 6, 66.6, z0 + 0.6 }, .concrete, t.pale_concrete, parts.distant);
    }

    works.curtain(-55, -23);
    _ = t.hall(.{ .x = 252, .z = -64, .q = 0, .w = 15, .d = 21, .h = 7, .pitch = 0.2, .open = 2.6, .mat = .concrete, .wall = t.pale_concrete, .trim = t.steel, .place = 1, .drops = 4 });
    _ = t.cabin(.{ .x = 312, .z = -118, .q = 0, .w = 7, .d = 7, .mat = .concrete, .wall = t.pale_concrete, .trim = t.steel, .place = 1, .smoke = false });
}

fn mast(x: f32, z: f32, tall: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    owner();
    t.claim(x, z, 0, 3, 3);

    const n: usize = @intFromFloat(@round(tall / 4));

    for (0..n) |i| {
        const a = tall * num(i) / num(n);
        const b = tall * num(i + 1) / num(n);
        const w = 1.3 - 0.9 * num(i) / num(n);
        const shade = if (i % 2 == 0) t.signal else t.white;

        for ([_]f32{ -1, 1 }) |k| {
            for ([_]f32{ -1, 1 }) |c| steel.girder(f, .{ k * w - 0.09, a, c * w - 0.09 }, .{ k * w + 0.09, b, c * w + 0.09 }, shade);

            steel.strip(f, .{ -w, b - 0.1, k * w - 0.06 }, .{ w, b + 0.02, k * w + 0.06 }, shade, .{ .solid = false });
            steel.strip(f, .{ k * w - 0.06, b - 0.1, -w }, .{ k * w + 0.06, b + 0.02, w }, shade, .{ .solid = false });
            const climbs = (i % 2 == 0) == (k > 0);
            const before = t.swap(.swapped);

            defer parts.craft = before;
            ledger.note(.{ .strut = .{ .a = f.at(if (climbs) -w else w, a, k * w), .b = f.at(if (climbs) w else -w, b, k * w), .r = 0.035, .tone = shade } });
            ledger.note(.{ .strut = .{ .a = f.at(k * w, a, if (climbs) -w else w), .b = f.at(k * w, b, if (climbs) w else -w), .r = 0.035, .tone = shade } });
            f.put(.{ -w, a, k * w - 0.04 }, .{ w, b, k * w + 0.04 }, .metal, shade, .{ .shape = .slope, .rise = if (climbs) .pos_x else .neg_x, .solid = false, .fine = true });
        }
    }
}

fn radar() void {
    works.radome(-281, 24, 6.2);
    works.billboard(-279, 48, 3, 17, 16);
    works.billboard(-251, 62, 1, 15, 14);
    mast(-266, 72, 32);
    _ = t.hall(.{ .x = -259, .z = 38, .q = 0, .w = 9, .d = 22, .h = 3.8, .pitch = 0.18, .open = 1.1, .mat = .concrete, .wall = t.pale_concrete, .trim = t.steel, .place = 2, .drops = 5 });
    _ = t.cabin(.{ .x = -252, .z = 14, .q = 0, .w = 6, .d = 6, .wall = t.barn, .place = 2 });
}

pub const shelters = [_][2]f32{ .{ 214, 152 }, .{ 20, -52 }, .{ -214, -272 } };

fn galleries() void {
    const cliff = roads.roads[0].points();

    for (shelters) |span| {
        for (cliff[1..], cliff[0 .. cliff.len - 1]) |b, a| {
            const mid = (a.z + b.z) / 2;

            if (mid > span[0] or mid < span[1]) continue;

            const x = (a.x + b.x) / 2;
            const y = (a.y + b.y) / 2;
            const z0 = @min(a.z, b.z) - 0.5;
            const z1 = @max(a.z, b.z) + 0.5;
            const f = Frame{ .x = x, .z = 0, .y = y };

            owner();
            t.both(f, .{ -8.4, 5.3, z0 }, .{ 5.6, 6.2, z1 }, .concrete, t.pale_concrete);
            f.put(.{ -8.2, 6.2, z0 }, .{ 4.9, 6.75, z1 }, .plaster, t.slab, .{ .solid = false });
            f.put(.{ -8.2, 6.2, z0 }, .{ 4.9, 6.75, z1 }, .plaster, t.slab, parts.distant);
            forms.icicles(f.at(5.5, 5.35, z0), f.at(5.5, 5.35, z1), @intFromFloat(@abs(mid)));
            ledger.note(.{ .cast = .{ .f = f, .a = .{ -8.4, -1.5, z0 + 0.5 }, .b = .{ -5.6, 5.3, z1 - 0.5 }, .tone = t.concrete, .snow = false } });
            ledger.note(.{ .cast = .{ .f = f, .a = .{ 4.6, -4, z0 + 0.5 }, .b = .{ 5.5, 0.7, z1 - 0.5 }, .tone = t.concrete, .snow = true } });

            for ([_]f32{ -0.25, 0.25 }) |o| ledger.note(.{ .cast = .{ .f = f, .a = .{ -5.62, 4.55, mid + o * (z1 - z0) - 0.22 }, .b = .{ 4.8, 5.32, mid + o * (z1 - z0) + 0.22 }, .tone = t.pale_concrete, .snow = false } });

            steel.cast(f, .{ 4.7, -4, mid - 0.45 }, .{ 5.5, 5.3, mid + 0.45 }, t.pale_concrete, false);

            const before = t.swap(.swapped);

            defer parts.craft = before;
            t.both(f, .{ -8.4, -1.5, z0 }, .{ -5.6, 5.3, z1 }, .concrete, t.concrete);
            t.both(f, .{ 4.6, -4, z0 }, .{ 5.5, 0.7, z1 }, .concrete, t.concrete);
        }
    }
}

fn quay() void {
    const n = 13;
    const z0: f32 = 534;
    const z1: f32 = 746;

    for (0..n) |i| {
        const a = z0 + (z1 - z0) * num(i) / n;
        const b = z0 + (z1 - z0) * num(i + 1) / n;

        owner();
        t.both(world, .{ 91, -15, a }, .{ 93, quay_y, b }, .concrete, t.concrete);
        t.both(world, .{ 91, quay_y - 0.9, a }, .{ 114, quay_y, b }, .concrete, t.pale_concrete);

        for ([_]f32{ 0.25, 0.75 }) |k| world.put(.{ 90.5, -1.4, a + (b - a) * k - 0.25 }, .{ 91, quay_y - 0.2, a + (b - a) * k + 0.25 }, .wood, t.tar, .{ .solid = false });

        works.bollard(92.2, quay_y, (a + b) / 2);
        ledger.note(.{ .edge = .{ .z0 = a, .z1 = b, .top = quay_y } });

        for ([_]f32{ 0.08, 0.5, 0.92 }) |k| works.tyre(90.72, 1.9, a + (b - a) * k);

        const before = t.swap(.swapped);

        defer parts.craft = before;
        forms.icicles(vec(90.98, quay_y - 0.88, a), vec(90.98, quay_y - 0.88, b), i * 7);
        forms.flat(.{ vec(91, quay_y + 0.10, a), vec(91.9, quay_y + 0.02, a), vec(91.9, quay_y + 0.02, b), vec(91, quay_y + 0.12, b) }, vec(0, 1, 0), paint(forms.drifted, t.snow));

        for ([_]f32{ 96.4, 109.6 }) |x| {
            ledger.note(.{ .rail = .{ .a = vec(x, quay_y, a), .b = vec(x, quay_y, b) } });
            world.put(.{ x - 0.05, quay_y, a }, .{ x + 0.05, quay_y + 0.09, b }, .metal, t.rust, parts.deco);
        }
    }

    owner();
    t.claim(103, 604, 0, 12, 14);

    for ([_]f32{ 98, 108 }) |x| {
        for ([_]f32{ 598, 610 }) |z| steel.girder(world, .{ x - 0.6, quay_y, z - 0.6 }, .{ x + 0.6, 27, z + 0.6 }, t.rust);
    }

    for ([_]f32{ 12, 20, 27 }) |y| steel.girder(world, .{ 97, y, 597 }, .{ 109, y + 0.7, 611 }, t.rust);

    for ([_][2]f32{ .{ quay_y, 12 }, .{ 12.7, 20 }, .{ 20.7, 27 } }, 0..) |y, k| {
        const lean = k % 2 == 0;

        for ([_]f32{ 598, 610 }) |z| steel.strut(vec(if (lean) 98 else 108, y[0], z), vec(if (lean) 108 else 98, y[1], z), 0.2, forms.seen(paint(forms.plate, t.rust)), t.rust);
        for ([_]f32{ 98, 108 }) |x| steel.strut(vec(x, y[0], if (lean) 598 else 610), vec(x, y[1], if (lean) 610 else 598), 0.2, forms.seen(paint(forms.plate, t.rust)), t.rust);
    }

    steel.clad(world, .{ 96, 27.7, 599 }, .{ 111, 34, 609 }, t.rust, .{});
    const roof = t.swap(.swapped);

    world.put(.{ 95.6, 34, 598.6 }, .{ 111.4, 34.5, 609.4 }, .plaster, t.slab, .{ .solid = false });
    world.put(.{ 95.6, 34, 598.6 }, .{ 111.4, 34.5, 609.4 }, .plaster, t.slab, parts.distant);
    parts.craft = roof;

    for (0..5) |i| {
        const a = 97 - 5.6 * num(i);

        owner();

        const before = t.swap(.swapped);

        defer parts.craft = before;
        ledger.note(.{ .gallery = .{ .a = vec(a - 5.6, 25.7 - 1.5 * num(i), 604), .b = vec(a, 27.2 - 1.5 * num(i), 604), .wide = 3.6, .tall = 1.5, .tone = t.rust } });
        world.put(.{ a - 5.6, 25 - 1.5 * num(i), 602 }, .{ a, 26.5 - 1.5 * num(i), 606 }, .metal, t.rust, .{ .shape = .slope, .rise = .pos_x });
    }

    owner();
    steel.clad(world, .{ 68.4, 11, 602.6 }, .{ 71, 20, 605.4 }, t.iron, .{});

    const legs = 15;
    const x0: f32 = 111;
    const x1: f32 = 248;
    const foot: f32 = 29;
    const head: f32 = 56;

    for (0..legs) |i| {
        const a = x0 + (x1 - x0) * num(i) / legs;
        const b = x0 + (x1 - x0) * num(i + 1) / legs;
        const ya = foot + (head - foot) * num(i) / legs;
        const yb = foot + (head - foot) * num(i + 1) / legs;

        owner();

        const before = t.swap(.swapped);

        ledger.note(.{ .gallery = .{ .a = vec(a, ya, 604), .b = vec(b, yb, 604), .wide = 4.8, .tall = 3, .tone = t.rust } });

        for ([_][3]f32{ .{ 0, 601.6, 606.4 }, .{ 2.9, 601.3, 606.7 } }) |s| {
            world.put(.{ a, ya + s[0], s[1] }, .{ b, yb + s[0], s[2] }, .corrugated, if (s[0] > 1) t.tin else t.rust, .{ .shape = .slope, .rise = .pos_x });
        }

        for ([_]f32{ 601.6, 606.2 }) |z| {
            for ([_]f32{ 0.7, 1.4, 2.1 }) |lift| world.put(.{ a, ya + lift, z }, .{ b, yb + lift, z + 0.2 }, .metal, t.rust, .{ .shape = .slope, .rise = .pos_x, .solid = false });
        }

        parts.craft = before;

        if (i % 2 == 1) {
            const ground = land.height(a, 604);

            for ([_]f32{ 601.7, 606.3 }) |z| {
                const base = land.height(a, z);
                var low = base;

                for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 } }) |c| low = @min(low, land.height(a + c[0], z + c[1]));

                steel.girder(world, .{ a - 0.35, base - 1, z - 0.35 }, .{ a + 0.35, ya, z + 0.35 }, t.rust);
                t.both(world, .{ a - 0.75, low - 1, z - 0.75 }, .{ a + 0.75, base + 0.45, z + 0.75 }, .concrete, t.concrete);
            }

            steel.strut(vec(a, ground, 601.7), vec(a, (ground + ya) / 2, 606.3), 0.13, paint(forms.plate, t.rust), t.rust);
            steel.strut(vec(a, (ground + ya) / 2, 606.3), vec(a, ya, 601.7), 0.13, paint(forms.plate, t.rust), t.rust);
            steel.girder(world, .{ a - 0.2, (ground + ya) / 2, 601.7 }, .{ a + 0.2, (ground + ya) / 2 + 0.4, 606.3 }, t.rust);
        }
    }

    owner();

    const outer = t.swap(.swapped);

    defer parts.craft = outer;

    const belt = forms.distantOnly(paint(forms.plate, t.rust));
    const near_low = vec(x0, foot, 601.5);
    const near_high = vec(x1, head, 601.5);
    const over = vec(0, 3.1, 0);
    const wide = vec(0, 0, 5);

    forms.flat(.{ near_low, near_high, near_high.add(over), near_low.add(over) }, vec(0, 0, -1), belt);
    forms.flat(.{ near_low.add(wide), near_high.add(wide), near_high.add(wide).add(over), near_low.add(wide).add(over) }, vec(0, 0, 1), belt);
    forms.flat(.{ near_low.add(over), near_high.add(over), near_high.add(wide).add(over), near_low.add(wide).add(over) }, vec(0, 1, 0), forms.distantOnly(paint(forms.plate, t.tin)));
    forms.flat(.{ near_low, near_high, near_high.add(wide), near_low.add(wide) }, vec(0, -1, 0), belt);

    parts.craft = outer;

    const top = land.height(256, 604);

    owner();
    t.claim(256, 604, 0, 18, 18);
    steel.clad(world, .{ 247, top - 2, 595 }, .{ 265, 62, 613 }, t.rust, .{});
    steel.clad(world, .{ 249, 62, 597 }, .{ 260, 70, 609 }, t.tin, .{});
    _ = t.swap(.swapped);
    world.put(.{ 246.8, 62, 594.8 }, .{ 265.2, 62.5, 613.2 }, .plaster, t.slab, parts.distant);
    world.put(.{ 246.8, 62, 594.8 }, .{ 265.2, 62.5, 613.2 }, .plaster, t.slab, .{ .solid = false });
    parts.craft = roof;

    _ = t.hall(.{ .x = 142, .z = 566, .q = 3, .w = 22, .d = 26, .h = 9, .pitch = 0.5, .open = 4, .mat = .corrugated, .wall = t.rust, .cover = t.tin, .trim = t.iron, .place = 5, .drops = 6 });
    _ = t.hall(.{ .x = 144, .z = 664, .q = 3, .w = 16, .d = 22, .h = 6, .pitch = 0.5, .open = 3, .wall = t.barn, .place = 5, .drops = 5 });
    _ = t.cabin(.{ .x = 120, .z = 712, .q = 3, .w = 8, .d = 9, .wall = t.ochre, .place = 5 });

    _ = t.hall(.{ .x = 454, .z = 520, .q = 2, .w = 18, .d = 24, .h = 8, .pitch = 0.5, .open = 3.4, .mat = .corrugated, .wall = t.rust, .cover = t.tin, .trim = t.iron, .place = 6, .drops = 5 });
    _ = t.cabin(.{ .x = 500, .z = 524, .q = 2, .w = 8, .d = 10, .wall = t.ochre, .place = 6 });
    _ = t.cabin(.{ .x = 486, .z = 474, .q = 0, .w = 7, .d = 9, .wall = t.barn, .place = 6 });
    headframe(436, 480);
}

fn headframe(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    owner();
    t.claim(x, z, 0, 9, 9);

    for ([_]f32{ -1, 1 }) |a| {
        for ([_]f32{ -1, 1 }) |c| steel.girder(f, .{ a * 3.4 - 0.4, -1, c * 3.4 - 0.4 }, .{ a * 3.4 + 0.4, 26, c * 3.4 + 0.4 }, t.rust);

        for ([_]f32{ 8, 17, 25.4 }) |y| {
            steel.girder(f, .{ -3.4, y, a * 3.4 - 0.25 }, .{ 3.4, y + 0.6, a * 3.4 + 0.25 }, t.rust);
            steel.girder(f, .{ a * 3.4 - 0.25, y, -3.4 }, .{ a * 3.4 + 0.25, y + 0.6, 3.4 }, t.rust);
        }
    }

    steel.girder(f, .{ -2.6, 26, -4.4 }, .{ 2.6, 27, 4.4 }, t.iron);

    for ([_][2]f32{ .{ -1, 8 }, .{ 8.6, 17 }, .{ 17.6, 25.4 } }, 0..) |y, i| {
        const s: f32 = if (i % 2 == 0) 3.4 else -3.4;

        for ([_]f32{ -3.4, 3.4 }) |e| {
            steel.strut(f.at(-s, y[0], e), f.at(s, y[1], e), 0.14, forms.seen(paint(forms.plate, t.rust)), t.rust);
            steel.strut(f.at(e, y[0], s), f.at(e, y[1], -s), 0.14, forms.seen(paint(forms.plate, t.rust)), t.rust);
        }
    }

    for ([_]f32{ -1.1, 1.1 }) |e| {
        const hub = f.at(e, 29.2, 0);
        const before = t.swap(.swapped);

        defer parts.craft = before;
        ledger.note(.{ .wheel = .{ .at = hub, .r = 1.9 } });

        for (0..14) |i| {
            const a = std.math.tau * num(i) / 14;
            const b = std.math.tau * num(i + 1) / 14;
            const p = f.at(e, 29.2 + @cos(a) * 1.9, @sin(a) * 1.9);

            forms.rod(p, f.at(e, 29.2 + @cos(b) * 1.9, @sin(b) * 1.9), 0.13, forms.seen(paint(forms.painted, t.iron)));

            if (i % 2 == 0) forms.rod(hub, p, 0.05, paint(forms.painted, t.iron));
        }

        for ([_]f32{ -1, 1 }) |k| forms.rod(f.at(e, 27, k * 2.2), hub, 0.13, forms.seen(paint(forms.painted, t.iron)));
    }
}

fn mill() void {
    _ = t.hall(.{ .x = -760, .z = -214, .q = 0, .w = 20, .d = 44, .h = 7, .pitch = 0.6, .open = 4, .wall = t.barn, .place = 4, .drops = 8 });
    _ = t.hall(.{ .x = -722, .z = -232, .q = 1, .w = 14, .d = 26, .h = 5.4, .pitch = 0.6, .open = 3, .wall = t.pine, .place = 4, .drops = 4 });
    _ = t.hall(.{ .x = -716, .z = -196, .q = 1, .w = 12, .d = 20, .h = 5, .pitch = 0.6, .open = 3, .wall = t.pine, .place = 4, .drops = 4 });
    _ = t.cabin(.{ .x = -776, .z = -160, .q = 1, .w = 8, .d = 10, .wall = t.ochre, .place = 4 });

    const f = Frame{ .x = -784, .z = -238, .y = land.height(-784, -238) };

    owner();
    t.claim(-784, -238, 0, 7, 7);
    forms.lathe(8, f.x, f.y, f.z, &.{ .{ 2.9, -1 }, .{ 2.8, 2.2 }, .{ 2.1, 2.7 } }, forms.seen(paint(forms.block, .{ 112, 108, 104 })));
    forms.lathe(8, f.x, f.y, f.z, &.{ .{ 2.05, 2.6 }, .{ 1.35, 30 }, .{ 1.6, 30.4 }, .{ 1.6, 31.4 }, .{ 1.1, 31.45 } }, forms.seen(paint(forms.block, .{ 116, 78, 64 })));

    for ([_]f32{ 10, 19, 27 }) |y| forms.lathe(8, f.x, f.y, f.z, &.{ .{ 2.12 - y * 0.026, y }, .{ 2.11 - y * 0.026, y + 0.3 } }, paint(forms.plate, t.iron));

    forms.mass(f.x - 2, f.y - 1, f.z - 2, f.x + 2, f.y + 31, f.z + 2);

    for ([_][5]f32{ .{ -700, -160, 4, 7, 10 }, .{ -684, -166, 3, 6, 9 }, .{ -702, -146, 3, 7, 10 }, .{ -684, -148, 4, 6, 9 }, .{ -690, -214, 4, 7, 10 }, .{ -740, -146, 3, 6, 8 }, .{ -690, -230, 3, 6, 9 } }) |p| {
        forms.logPile(p[0], p[1], true, @intFromFloat(p[2]), @intFromFloat(p[3]), p[4]);
    }
}

fn airstrip() void {
    _ = t.hall(.{ .x = -620, .z = 456, .q = 0, .w = 26, .d = 30, .h = 7, .pitch = 0.42, .open = 9.6, .mat = .corrugated, .wall = t.tin, .cover = t.steel, .trim = t.signal, .place = 3, .drops = 5 });
    _ = t.hall(.{ .x = -582, .z = 456, .q = 0, .w = 26, .d = 30, .h = 7, .pitch = 0.42, .open = 9.6, .mat = .corrugated, .wall = t.tin, .cover = t.steel, .trim = t.signal, .place = 3, .drops = 5 });

    const f = t.stand(-540, 462, 0, 9, 9);
    const before = t.swap(.swapped);

    ledger.note(.{ .tower = .{ .f = f } });

    t.both(f, .{ -4, -1, -4 }, .{ 4, 9, 4 }, .planks, t.red);
    f.put(.{ -4.8, 9, -4.8 }, .{ 4.8, 9.3, 4.8 }, .concrete, t.pale_concrete, .{});
    t.both(f, .{ -3.7, 9.3, -3.7 }, .{ 3.7, 10, 3.7 }, .planks, t.red);
    steel.girder(f, .{ -4.3, 12.1, -4.3 }, .{ 4.3, 12.4, 4.3 }, t.steel);
    forms.mass(f.x - 3.7, f.y + 10, f.z - 3.7, f.x + 3.7, f.y + 12.1, f.z + 3.7);

    const cab = forms.Pose{ .at = vec(f.x, f.y, f.z) };

    cab.box(.{ -4.1, 12.4, -4.1 }, .{ 4.1, 12.72, 4.1 }, forms.seen(paint(forms.drifted, t.snow)));

    for (0..4) |side| {
        const a = parts.Frame{ .x = f.x, .z = f.z, .y = f.y, .q = @intCast(side) };

        for (0..4) |i| {
            const x0 = -3.6 + 1.8 * num(i);

            forms.flat(.{ a.at(x0 + 0.08, 10, 3.6), a.at(x0 + 1.72, 10, 3.6), a.at(x0 + 1.72, 12.1, 3.95), a.at(x0 + 0.08, 12.1, 3.95) }, a.at(0, 0, 1).sub(a.at(0, 0, 0)), forms.seen(paint(forms.glass, .{ 62, 86, 98 })));
            forms.rod(a.at(x0, 10, 3.62), a.at(x0, 12.1, 3.98), 0.07, paint(forms.painted, t.steel));
        }

        forms.rod(a.at(-4.7, 10.3, 4.7), a.at(4.7, 10.3, 4.7), 0.04, small(paint(forms.painted, t.steel)));

        for (0..6) |i| forms.rod(a.at(-4.7 + 1.88 * num(i), 9.3, 4.7), a.at(-4.7 + 1.88 * num(i), 10.3, 4.7), 0.035, small(paint(forms.painted, t.steel)));
        for ([_]f32{ -1.6, 1.6 }) |x| {
            forms.flat(.{ a.at(x - 0.6, 5.2, 4.03), a.at(x + 0.6, 5.2, 4.03), a.at(x + 0.6, 6.6, 4.03), a.at(x - 0.6, 6.6, 4.03) }, a.at(0, 0, 1).sub(a.at(0, 0, 0)), forms.seen(paint(forms.glass, .{ 58, 76, 88 })));
            forms.rod(a.at(x - 0.7, 5.1, 4.05), a.at(x + 0.7, 5.1, 4.05), 0.08, paint(forms.grain, t.white));
            forms.rod(a.at(x - 0.7, 6.7, 4.05), a.at(x + 0.7, 6.7, 4.05), 0.08, paint(forms.grain, t.white));
        }
        if (side > 0) forms.drift(a, -4.1, 4.1, 3.95, 1.5, 0.8);
        forms.icicles(a.at(-4.8, 9.0, 4.8), a.at(4.8, 9.0, 4.8), side * 9);
    }

    parts.craft = before;
    _ = t.cabin(.{ .x = -500, .z = 429, .q = 0, .w = 8, .d = 11, .wall = t.red, .place = 3 });
    mast(-486, 436, 18);

    for ([_]f32{ -462, -454 }) |x| works.tank(x, 442);

    for (0..12) |i| {
        const x = land.runway_pad.x - 290 + 580 * num(i) / 11;

        for ([_]f32{ 502.4, 537.6 }) |z| {
            const y = land.height(x, z);

            forms.rod(vec(x, y - 0.2, z), vec(x, y + 1.5, z), 0.05, paint(forms.painted, t.signal));
            forms.tube(6, vec(x, y + 1.35, z), vec(x, y + 1.6, z), 0.11, 0.09, paint(forms.smooth, t.lamp));
        }
    }
}

fn cabins() void {
    const spots = [_][3]f32{ .{ 770, -92, 3 }, .{ 768, -70, 3 }, .{ 772, -46, 3 }, .{ 768, -22, 3 }, .{ 772, 4, 3 }, .{ 798, -80, 3 }, .{ 802, -56, 2 }, .{ 800, -30, 3 }, .{ 800, -6, 0 } };

    for (spots, 0..) |p, i| {
        _ = t.cabin(.{ .x = p[0], .z = p[1], .q = @intFromFloat(p[2]), .w = 7 + num(i % 3) * 0.8, .d = 9 + num(i % 2), .pitch = 0.62, .mat = .log, .wall = if (i % 3 == 0) t.tar else t.pine, .trim = if (i % 2 == 0) t.barn else t.cream, .place = 7 });
    }

    owner();
    t.both(world, .{ 700, 64.2, -44 }, .{ 742, 64.6, -41.6 }, .planks, t.grey_wood);

    for (0..8) |i| world.put(.{ 702 + num(i) * 5, 63, -44.2 }, .{ 702.3 + num(i) * 5, 65.4, -43.9 }, .log, t.tar, .{});
}

fn wreck() void {
    works.hull(806, -636);
    _ = t.cabin(.{ .x = 622, .z = -572, .q = 1, .w = 7, .d = 9, .wall = t.ochre, .place = 8 });
    _ = t.cabin(.{ .x = 640, .z = -582, .q = 0, .w = 7, .d = 8, .wall = t.red, .place = 8 });
    _ = t.cabin(.{ .x = 662, .z = -566, .q = 1, .w = 7, .d = 9, .wall = t.barn, .place = 8 });
}

fn camp() void {
    // Keep the Ice Road and Glacier Trail junction open to armor in both directions.
    for ([_][3]f32{ .{ -182, -725, 0 }, .{ -159, -733, 0 }, .{ -148, -752, 3 }, .{ -146, -738, 3 }, .{ -170, -724, 2 } }) |p| {
        forms.tent(p[0], p[1], @intFromFloat(p[2]), t.signal, 9);
    }

    for ([_][3]f32{ .{ -172, -744, 1 }, .{ -164, -712, 0 } }, 0..) |p, i| {
        const f = t.stand(p[0], p[1], @intFromFloat(p[2]), 6.1, 2.44);

        steel.clad(f, .{ -3.05, 0, -1.22 }, .{ 3.05, 2.6, 1.22 }, if (i == 0) t.white else t.signal, .{});

        const before = t.swap(.swapped);

        f.put(.{ -3, 2.6, -1.2 }, .{ 3, 2.85, 1.2 }, .plaster, t.slab, .{ .solid = false });
        parts.craft = before;
    }

    mast(-150, -716, 16);
}

fn lighthouse() void {
    works.beacon(-262, 948);
    _ = t.cabin(.{ .x = -250, .z = 960, .q = 0, .w = 6, .d = 7, .wall = t.red, .place = 10 });
}

pub fn all() void {
    village();
    bridge();
    dam();
    radar();
    galleries();
    quay();
    mill();
    airstrip();
    cabins();
    wreck();
    camp();
    lighthouse();
    yards.build();
}
