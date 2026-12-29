const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_volcano_land.zig");
const look = @import("battle_volcano_look.zig");
const parts = @import("battle_parts.zig");
const roads = @import("battle_volcano_roads.zig");
const houses = @import("battle_volcano_town.zig").houses;
const works = @import("battle_works.zig").Works(land, look, houses);

const Frame = parts.Frame;
const Rng = api.Rng;
const at = works.at;

fn hall(x: f32, z: f32, q: u2, s: @import("battle_works.zig").Hall) void {
    works.hall(x, z, q, s);

    if (s.mat != .corrugated) return;

    const f = Frame{ .x = x, .z = z, .y = houses.lie(x, z, q, s.w, s.d).high + 0.08, .q = q };
    const back = -s.d / 2;
    const bays = @max(3, @round(s.w / 5.5));
    const pitch = (s.w - 1) / bays;
    const steel = [3]f32{ s.color[0] * 0.72, s.color[1] * 0.72, s.color[2] * 0.74 };
    const loose: parts.How = .{ .solid = false };

    for (0..@as(usize, @intFromFloat(bays)) + 1) |i| {
        const u = -s.w / 2 + 0.5 + number(i) * pitch;

        if (@abs(u - (s.w / 2 - 2.2)) < 1) continue;

        const rib = f.at(u, 0, back);
        const oxide = api.terrain.smooth(0.38, 0.7, api.terrain.fbm(rib.x * 0.12, rib.z * 0.12));

        f.put(.{ u - 0.16, 0.04, back - 0.2 }, .{ u + 0.16, s.h, back }, .metal, api.mix3(steel, look.rust, oxide * 0.58), loose);
    }

    f.put(.{ -s.w / 2, s.h * 0.52, back - 0.12 }, .{ s.w / 2, s.h * 0.52 + 0.22, back }, .metal, steel, loose);
    f.put(.{ -s.w / 2, s.h - 0.16, back - 0.3 }, .{ s.w / 2, s.h + 0.1, back }, .metal, look.iron, loose);
    f.put(.{ -s.w / 2 + 1.6, 0.3, back - 0.24 }, .{ -s.w / 2 + 1.74, s.h - 0.1, back - 0.1 }, .metal, look.iron, loose);
}

fn number(i: usize) f32 {
    return @floatFromInt(i);
}

fn harbour() void {
    const edge = land.quay_pad.x + land.quay_pad.hx;
    const z0 = land.quay_pad.z - land.quay_pad.hz;
    const sea = Frame{ .x = 0, .z = 0, .y = 0 };

    for (0..10) |i| {
        const a = z0 + number(i) * 22.4;
        const block = look.quay(edge, a + 11.2);

        parts.owner += 1;
        sea.put(.{ edge - 2, -12, a }, .{ edge + 1, 3.0, a + 22.4 }, .stone, block, .{});
        sea.put(.{ edge - 2, -12, a }, .{ edge + 1, 3.0, a + 22.4 }, .stone, block, parts.distant);
        sea.put(.{ edge - 0.6, 3.0, a + 11 }, .{ edge - 0.1, 3.6, a + 11.5 }, .metal, look.iron, .{});
        sea.put(.{ edge + 1, -1.2, a + 5 }, .{ edge + 1.35, 2.9, a + 5.4 }, .wood, look.timber, .{ .solid = false });
    }

    hall(664, -396, 1, .{ .w = 34, .d = 19, .h = 6.6, .rise = 2.4, .open = 4, .mat = .corrugated, .color = look.shed, .roof = look.tin, .place = 1, .drops = 4 });
    hall(664, -286, 1, .{ .w = 30, .d = 18, .h = 6.2, .rise = 2.2, .open = 3.6, .mat = .plaster, .color = look.depot, .roof = look.tiles[0], .place = 1, .drops = 4 });
    works.crane(708, -352, look.crane);
    works.crane(708, -286, look.crane);

    var r: Rng = .{ .state = 0x4a_7b0 };

    for ([_]f32{ -428, -318, -262 }) |row| {
        for (0..4) |k| {
            const x = 684 + number(k % 2) * 13;
            const z = row + number(k / 2) * 6.6;
            const f = works.stand(x, z, 0, 6.1, 2.44);

            works.container(f, 0.1, look.boxes[@as(usize, @intFromFloat(r.next() * 4.99))], k == 1, 1);
            if (r.next() < 0.6) works.container(f, 2.78, look.boxes[@as(usize, @intFromFloat(r.next() * 4.99))], false, 1);
        }
    }

    for (0..5) |i| works.lamp(716, -430 + number(i) * 50, 1);
}

fn airstrip() void {
    const shed: @import("battle_works.zig").Hall = .{ .w = 32, .d = 22, .h = 8.2, .rise = 3.2, .open = 12, .mat = .corrugated, .color = look.hangar, .roof = look.hangar_roof, .place = 2, .drops = 4 };

    hall(-80, -803, 2, shed);
    hall(-36, -803, 2, shed);
    hall(136, -804, 2, .{ .w = 26, .d = 14, .h = 4.4, .rise = 1.8, .open = 2.4, .mat = .plaster, .color = look.depot, .roof = look.tiles[1], .place = 2, .drops = 4 });
    works.controlTower(96, -806, 2);
    works.watchtower(214, -800, 3, 5, 2);
    works.watchtower(-104, -846, 1, 5, 2);

    for ([_]f32{ 8, 52 }) |x| {
        works.sandbags(x - 0.6, -838, x + 0.6, -824);
        works.sandbags(x - 6, -818, x + 6, -816.8);
    }

    works.tent(20, -800, 0, 2);
    works.tent(30, -800, 0, 2);
}

fn powerPlant() void {
    hall(-590, -586, 0, .{ .w = 30, .d = 20, .h = 9, .rise = 1.6, .open = 4, .mat = .corrugated, .color = look.depot, .roof = look.tin, .place = 5, .drops = 4 });
    hall(-530, -590, 0, .{ .w = 24, .d = 16, .h = 6, .rise = 1.4, .open = 3, .mat = .concrete, .color = look.panel, .roof = look.tin, .place = 5, .drops = 4 });

    works.watchtower(-494, -612, 3, 5.4, 5);
    works.sandbags(-576, -524, -566, -522.8);
    works.sandbags(-540, -526, -538.8, -514);
}

fn sulphurMine() void {
    hall(300, -68, 1, .{ .w = 22, .d = 14, .h = 6.4, .rise = 2.6, .open = 3, .mat = .corrugated, .color = look.rust, .roof = look.rust, .place = 4, .drops = 4 });
    hall(338, -72, 3, .{ .w = 16, .d = 9, .h = 3.6, .rise = 1.6, .open = 1.5, .mat = .planks, .color = look.bleached, .roof = look.rust, .place = 4, .drops = 3 });

    const f = works.stand(318, -38, 0, 6, 6);

    for ([_]f32{ -2.4, 2.4 }) |x| {
        for ([_]f32{ -2.4, 2.4 }) |z| f.put(.{ x - 0.25, -1, z - 0.25 }, .{ x + 0.25, 12, z + 0.25 }, .wood, look.timber, .{});
    }

    f.put(.{ -3, 11.6, -3 }, .{ 3, 12.2, 3 }, .planks, look.timber, .{});
    f.put(.{ -2.6, 12.2, -2.6 }, .{ 2.6, 15, 2.6 }, .corrugated, look.rust, .{});
    f.put(.{ -3, -1, -3 }, .{ 3, 15, 3 }, .corrugated, look.rust, parts.distant);
    works.watchtower(318, -156, 2, 6, 4);
    cableway();
}

pub const cable_seat = [3]f32{ 326, 136, -62 };
pub const cable_stops = [_][2]f32{ .{ -88, 36 }, .{ -46, 31.9 }, .{ 0, 0 }, .{ 54, -20.5 }, .{ 112, -33.8 } };

fn cableway() void {
    for (cable_stops) |stop| _ = works.stand(cable_seat[0], cable_seat[2] + stop[0], 0, 3.8, 3.8);
}

const dome_rise: f32 = 5.2;

pub fn domeSeat() [3]f32 {
    const p = land.dome_pad;

    return .{ p.x - 8, p.y + 0.08 + dome_rise, p.z - 4 };
}

fn observatory() void {
    const p = land.dome_pad;
    const f = works.stand(p.x - 8, p.z - 4, 0, 18, 18);

    f.put(.{ -9, -2, -9 }, .{ 9, 0.1, 9 }, .concrete, look.slab, .{});
    f.put(.{ -8, -2, -8 }, .{ 8, dome_rise, 8 }, .plaster, look.dome, parts.distant);
    f.door(0, 0.1, 8);

    const door = [_]parts.Gap{ .{ .at = -4.6, .half = 0.7, .low = 1.0, .high = 2.7 }, .{ .at = 0, .half = 1.2, .low = 0, .high = 2.7 }, .{ .at = 4.6, .half = 0.7, .low = 1.0, .high = 2.7 } };
    const lights = [_]parts.Gap{ .{ .at = -4.6, .half = 0.7, .low = 1.0, .high = 2.7 }, .{ .at = 0, .half = 0.7, .low = 1.0, .high = 2.7 }, .{ .at = 4.6, .half = 0.7, .low = 1.0, .high = 2.7 } };

    for ([_]f32{ -1, 1 }) |k| {
        parts.wall(f, true, -8, 8, k * 7.85, 0.3, 0.1, 4.6, if (k > 0) &door else &lights, .plaster, look.dome);
        parts.wall(f, false, -7.7, 7.7, k * 7.85, 0.3, 0.1, 4.6, &lights, .plaster, look.dome);

        for ([_]f32{ -8.0, -2.4, 2.4, 8.0 }) |o| {
            f.put(.{ o - 0.28, -0.6, @min(k * 7.95, k * 8.2) }, .{ o + 0.28, 4.6, @max(k * 7.95, k * 8.2) }, .stone, look.basalt[2], .{ .solid = false });
            f.put(.{ @min(k * 7.95, k * 8.2), -0.6, o - 0.28 }, .{ @max(k * 7.95, k * 8.2), 4.6, o + 0.28 }, .stone, look.basalt[2], .{ .solid = false });
        }
    }

    f.room(.{ -7.7, 0.1, -7.7 }, .{ 7.7, 4.6, 7.7 });
    f.drop(3, 0.14, 2, 9);
    f.drop(-4, 0.14, -3, 9);
    f.put(.{ -8.6, 4.6, -8.6 }, .{ 8.6, dome_rise, 8.6 }, .trim, look.trim, .{});

    hall(p.x + 13, p.z + 6, 3, .{ .w = 14, .d = 9, .h = 3.6, .rise = 1.2, .open = 1.4, .mat = .stone, .color = look.plinth, .roof = look.tiles[1], .place = 9, .drops = 3 });
    works.sandbags(p.x - 2, p.z + 17, p.x + 8, p.z + 18.2);
}

fn tea() void {
    hall(-610, 82, 0, .{ .w = 34, .d = 13, .h = 6.2, .rise = 3.4, .open = 2.6, .mat = .planks, .color = look.cedar, .roof = look.tiles[2], .place = 3, .drops = 6 });
    hall(-574, 70, 1, .{ .w = 14, .d = 9, .h = 3.6, .rise = 1.8, .open = 1.5, .mat = .stone, .color = look.plinth, .roof = look.tiles[1], .place = 3, .drops = 3 });

    for (0..5) |i| {
        const f = at(-616 + number(i) * 7, 104, 0);

        parts.owner += 1;
        f.put(.{ -2.6, 0.7, -1.4 }, .{ 2.6, 0.82, 1.4 }, .planks, look.bleached, .{});
        f.put(.{ -2.4, 0.82, -1.2 }, .{ 2.4, 0.92, 1.2 }, .canvas, .{ 86, 98, 48 }, .{ .solid = false });

        for ([_]f32{ -2.3, 2.3 }) |x| f.put(.{ x - 0.08, -0.4, -1.2 }, .{ x + 0.08, 0.7, 1.2 }, .wood, look.timber, .{ .fine = true });
    }
}

fn lodge() void {
    hall(392, 168, 1, .{ .w = 18, .d = 11, .h = 4.2, .rise = 2.8, .open = 1.6, .mat = .log, .color = look.cedar, .roof = look.tiles[2], .place = 6, .drops = 4 });
    works.watchtower(410, 150, 1, 5, 6);
}

fn springs() void {
    hall(612, 470, 2, .{ .w = 22, .d = 11, .h = 4.2, .rise = 2.6, .open = 2.2, .mat = .planks, .color = look.cedar, .roof = look.tiles[0], .place = 8, .drops = 4 });

    for ([_][3]f32{ .{ 528, 446, 22 }, .{ 540, 506, 16 }, .{ 566, 566, 14 }, .{ 614, 524, 18 }, .{ 616, 600, 20 } }) |b| {
        const f = at(b[0], b[1], 0);

        parts.owner += 1;
        f.put(.{ -1.4, 0.35, -b[2] / 2 }, .{ 1.4, 0.5, b[2] / 2 }, .planks, look.bleached, .{});

        for ([_]f32{ -1.3, 1.3 }) |x| f.put(.{ x - 0.06, 1.3, -b[2] / 2 }, .{ x + 0.06, 1.4, b[2] / 2 }, .wood, look.timber, .{ .fine = true });

        for (0..5) |i| {
            const z = -b[2] / 2 + b[2] * number(i) / 4;

            for ([_]f32{ -1.3, 1.3 }) |x| f.put(.{ x - 0.07, -2.4, z - 0.07 }, .{ x + 0.07, 1.4, z + 0.07 }, .wood, look.timber, .{ .fine = true });
        }
    }
}

fn grove() void {
    for ([_][3]f32{ .{ -800, -230, 1 }, .{ -820, -250, 0 }, .{ -780, -212, 2 }, .{ -816, -206, 0 }, .{ -776, -252, 3 } }) |h| {
        hall(h[0], h[1], @intFromFloat(h[2]), .{ .w = 9, .d = 7, .h = 2.9, .rise = 2.8, .open = 1.2, .mat = .planks, .color = look.bleached, .roof = .{ 150, 128, 84 }, .place = 10, .drops = 2 });
    }
}

pub const Deck = struct { z: f32, x0: f32, x1: f32, half: f32, y: f32 };

var deck_store: [4]Deck = undefined;
var deck_count: usize = 0;

pub fn decks() []const Deck {
    return deck_store[0..deck_count];
}

fn span(z: f32, x0: f32, x1: f32, half: f32, y: f32) void {
    deck_store[deck_count] = .{ .z = z, .x0 = x0, .x1 = x1, .half = half, .y = y + 0.03 };
    deck_count += 1;

    const f = Frame{ .x = 0, .z = z, .y = 0 };
    const n: usize = @intFromFloat(@max(2, @round((x1 - x0) / 9)));

    parts.owner += 1;
    f.put(.{ x0, y - 1.3, -half }, .{ x1, y, half }, .stone, look.plinth, .{});
    f.put(.{ x0, y - 1.3, -half }, .{ x1, y + 0.9, half }, .stone, look.plinth, parts.distant);
    f.put(.{ x0, y, -half + 0.5 }, .{ x1, y + 0.03, half - 0.5 }, .paving, look.slab, .{ .solid = false });

    for ([_]f32{ -1, 1 }) |k| {
        f.put(.{ x0 - 2, y - 1.6, @min(k * half, k * (half + 0.5)) }, .{ x1 + 2, y + 0.95, @max(k * half, k * (half + 0.5)) }, .stone, look.basalt[2], .{});
        f.put(.{ x0 - 2, y + 0.95, @min(k * (half - 0.1), k * (half + 0.6)) }, .{ x1 + 2, y + 1.1, @max(k * (half - 0.1), k * (half + 0.6)) }, .trim, look.slab, .{ .solid = false });
    }

    for (0..n + 1) |i| {
        const x = x0 + (x1 - x0) * number(i) / number(n);
        const river = land.lava.at(x, z);

        if (river.gap < 1.5) continue;

        const scorched = 1 - api.terrain.smooth(2, 19, river.gap);
        const pier = api.mix3(look.basalt[2], look.paint.scoria, scorched);

        f.put(.{ x - 1.1, land.height(x, z) - 4, -half + 0.2 }, .{ x + 1.1, y - 1.2, half - 0.2 }, .stone, pier, .{});
    }
}

fn crossing(z: f32, middle: f32) void {
    var x0 = middle;
    var x1 = middle;

    while (land.lava.at(x0, z).gap < 5) x0 -= 1;
    while (land.lava.at(x1, z).gap < 5) x1 += 1;

    span(z, x0 - 2, x1 + 2, 2.2, @max(land.height(x0 - 2, z), land.height(x1 + 2, z)) + 0.15);
}

fn bridges() void {
    deck_count = 0;
    span(440, 100, 152, 5.2, land.west_abutment.y + 0.1);
    crossing(700, 92);
    crossing(700, 220);
}

pub fn all() void {
    harbour();
    airstrip();
    powerPlant();
    sulphurMine();
    observatory();
    tea();
    lodge();
    springs();
    grove();
    bridges();
}
