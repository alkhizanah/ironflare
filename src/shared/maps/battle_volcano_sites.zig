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

fn band(a: api.Vec3, b: api.Vec3, half: f32, color: [3]f32, upright: bool) void {
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    const long = @max(@sqrt(dx * dx + dz * dz), 0.01);
    const r = if (upright) api.vec(0, half, 0) else api.vec(-dz / long * half, 0, dx / long * half);
    const n: [3]i8 = if (upright) .{ @intFromFloat(-dz / long * 126), 0, @intFromFloat(dx / long * 126) } else .{ 0, 127, 0 };
    const q = [4]api.Vec3{ a.add(r), b.add(r), b.sub(r), a.sub(r) };
    var c: [4][3]u8 = undefined;

    for (q, &c) |p, *out| {
        const worn = 0.62 + 0.62 * api.terrain.fbm(p.x * 0.9 + 3, p.z * 0.9);

        for (color, out) |v, *o| o.* = @intFromFloat(std.math.clamp(v * worn, 0, 255));
    }

    parts.cover(.{ .q = q, .n = @splat(n), .c = c, .layer = 5, .fine = true, .near = true, .far = false });
}

fn rope(a: api.Vec3, b: api.Vec3, sag: f32) void {
    var last = a;

    for (1..9) |i| {
        const t = number(i) / 8;
        const next = api.vec(std.math.lerp(a.x, b.x, t), std.math.lerp(a.y, b.y, t) - sag * 4 * t * (1 - t), std.math.lerp(a.z, b.z, t));

        band(last, next, 0.055, look.rope, true);
        band(last, next, 0.055, look.rope, false);
        last = next;
    }
}

fn kerb(pts: []const api.Vec3, t: f32, off: f32) api.Vec3 {
    const i: usize = @min(@as(usize, @intFromFloat(t)), pts.len - 2);
    const f = t - number(i);
    const a = pts[i -| 1];
    const p = pts[i];
    const q = pts[i + 1];
    const d = pts[@min(i + 2, pts.len - 1)];
    const dx = std.math.lerp(q.x - a.x, d.x - p.x, f);
    const dz = std.math.lerp(q.z - a.z, d.z - p.z, f);
    const long = @max(@sqrt(dx * dx + dz * dz), 0.01);
    const x = std.math.lerp(p.x, q.x, f) - dz / long * off;
    const z = std.math.lerp(p.z, q.z, f) + dx / long * off;

    return api.vec(x, land.height(x, z) + 0.05, z);
}

fn roadEdges() void {
    const pad = land.apron_pad;

    for (roads.roads) |*road| {
        if (!road.paved) continue;

        const pts = road.points();

        if (pts.len < 4) continue;

        parts.owner += 1;

        for (0..(pts.len - 1) * 2) |i| {
            const t = number(i) / 2;

            for ([_]f32{ -1, 1 }) |k| {
                const a = kerb(pts, t, k * 3.6);
                const b = kerb(pts, t + 0.5, k * 3.6);
                const out = kerb(pts, t + 0.25, k * 5.1);

                if (roads.distance(out.x, out.z) < 4.5 or land.paved(a.x, a.z) > 0.02 or land.lava.at(a.x, a.z).gap < 5) continue;
                if (@abs(a.x - pad.x) < pad.hx + 4 and @abs(a.z - pad.z) < pad.hz + 2) continue;
                if (api.terrain.fbm(a.x * 0.31, a.z * 0.31) < 0.24) continue;

                band(a, b, 0.09, look.lane, false);
            }
        }
    }
}

fn pillbox(x0: f32, z0: f32, x1: f32, z1: f32) void {
    const f = Frame{ .x = 0, .z = 0, .y = @min(land.height(x0, z0), land.height(x1, z1)) };

    parts.owner += 1;
    f.put(.{ x0, -0.3, z0 }, .{ x1, 0.94, z1 }, .concrete, look.block, .{});
    f.put(.{ x0 + 0.07, 0.94, z0 + 0.07 }, .{ x1 - 0.07, 1.02, z1 - 0.07 }, .concrete, look.block, parts.deco);
    f.put(.{ x0, 0, z0 }, .{ x1, 1, z1 }, .concrete, look.block, parts.distant);
}

fn hangarDoor(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = houses.lie(x, z, 2, 32, 22).high + 0.08, .q = 2 };
    const dark = look.iron;
    const loose: parts.How = .{ .solid = false, .fine = true };

    parts.owner += 1;
    f.put(.{ 8.8, 0.16, 10.28 }, .{ 11.9, 7.35, 10.4 }, .corrugated, look.zinc, .{});
    f.put(.{ 11.9, 0.16, 10.28 }, .{ 15.4, 7.35, 10.4 }, .corrugated, look.zinc, .{ .solid = false });
    f.put(.{ 8.14, 0.04, 11.02 }, .{ 15.4, 7.5, 11.08 }, .corrugated, look.zinc, .{ .solid = false });
    f.put(.{ -12, 6.95, 10.6 }, .{ 12, 7.55, 11.05 }, .metal, look.girder, .{ .solid = false });
    f.put(.{ 7.78, 0.04, 10.62 }, .{ 8.14, 7.5, 10.68 }, .metal, look.girder, .{});
    f.put(.{ 7.78, 0.04, 10.94 }, .{ 8.14, 7.5, 11.0 }, .metal, look.girder, .{});
    f.put(.{ 7.94, 0.04, 10.68 }, .{ 7.98, 7.5, 10.94 }, .metal, look.girder, .{});
    f.put(.{ 7.62, 0.04, 10.5 }, .{ 8.3, 0.08, 11.12 }, .metal, dark, loose);

    for ([_][2]f32{ .{ 7.7, 10.56 }, .{ 8.2, 10.56 }, .{ 7.7, 11.04 }, .{ 8.2, 11.04 } }) |b| f.put(.{ b[0] - 0.03, 0.08, b[1] - 0.03 }, .{ b[0] + 0.03, 0.15, b[1] + 0.03 }, .metal, look.rust, loose);

    for ([_]f32{ 1.35, 2.75, 4.3 }) |y| f.put(.{ 8.14, y, 10.72 }, .{ 12, y + 0.12, 10.8 }, .metal, look.girder, loose);

    f.put(.{ 8.14, 2.87, 10.74 }, .{ 9.5, 4.2, 10.8 }, .metal, look.girder, .{ .shape = .slope, .rise = .neg_x, .solid = false, .fine = true });
    f.put(.{ 8.14, 1.47, 10.74 }, .{ 9.5, 2.75, 10.8 }, .metal, look.girder, .{ .shape = .slope, .rise = .pos_x, .solid = false, .fine = true });

    f.put(.{ -12, 0.02, 10.17 }, .{ 12.4, 0.05, 10.2 }, .metal, look.rust, loose);
    f.put(.{ -12, 0.02, 10.06 }, .{ 12.4, 0.05, 10.09 }, .metal, look.rust, loose);
    f.put(.{ -12, 0.02, 10.09 }, .{ 12.4, 0.024, 10.17 }, .dark, look.gloom, loose);
    f.put(.{ -12, 0.03, 10.27 }, .{ 12, 0.055, 10.31 }, .metal, look.rust, loose);
    f.put(.{ -12, 0.03, 10.37 }, .{ 12, 0.055, 10.41 }, .metal, look.rust, loose);
    f.put(.{ -13, -0.4, 11 }, .{ 13, 0.02, 14.2 }, .concrete, look.slab, .{ .solid = false });

    for ([_]f32{ -6.5, 0, 6.5 }) |j| f.put(.{ j - 0.05, 0.02, 11 }, .{ j + 0.05, 0.026, 14.2 }, .dark, look.gloom, loose);

    for (0..13) |i| band(f.at(-13 + number(i) * 2, 0.034, 11.9), f.at(-11 + number(i) * 2, 0.034, 11.9), 0.11, look.lane, false);
    for (0..5) |i| {
        const u = -14.6 + number(i) * 0.96;

        f.put(.{ u, 0.04, -10.6 }, .{ u + 0.9, 1.95, -10.05 }, .metal, .{ 92, 108, 104 }, .{ .inside = true });
    }

    f.put(.{ -8.5, 0.82, -10.6 }, .{ -3.5, 0.92, -9.7 }, .planks, look.timber, .{ .inside = true });
    for ([_]f32{ -8.4, -3.7 }) |u| f.put(.{ u, 0.04, -10.5 }, .{ u + 0.12, 0.82, -9.8 }, .wood, look.timber, .{ .inside = true });
}

fn arbour(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    parts.owner += 1;

    for ([_]f32{ -3, 0, 3 }) |a| {
        for ([_]f32{ -2, 2 }) |c| f.put(.{ a - 0.1, -0.4, c - 0.1 }, .{ a + 0.1, 2.9, c + 0.1 }, .wood, look.timber, .{});
        f.put(.{ a - 0.07, 3.05, -2.5 }, .{ a + 0.07, 3.2, 2.5 }, .wood, look.timber, .{ .solid = false });
    }

    for ([_]f32{ -2, 2 }) |c| f.put(.{ -3.6, 2.9, c - 0.08 }, .{ 3.6, 3.06, c + 0.08 }, .wood, look.timber, .{ .solid = false });
}

fn canopy(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.quay_pad.y };

    parts.owner += 1;

    for ([_]f32{ -3.4, 3.4 }) |a| {
        for ([_]f32{ -1.8, 1.8 }) |c| f.put(.{ a - 0.07, 0, c - 0.07 }, .{ a + 0.07, 2.9, c + 0.07 }, .metal, look.iron, .{});
        f.put(.{ a - 0.05, 2.78, -1.8 }, .{ a + 0.05, 2.9, 1.8 }, .metal, look.iron, .{ .solid = false });
    }

    f.put(.{ -3.8, 2.9, -2.2 }, .{ 3.8, 3.02, 2.2 }, .corrugated, look.zinc, .{});
    f.put(.{ -3.4, 1.0, 1.76 }, .{ 3.4, 1.08, 1.84 }, .metal, look.iron, .{ .solid = false, .fine = true });
    f.put(.{ -2.4, 0.02, -0.9 }, .{ -0.8, 1.35, 0.7 }, .metal, look.zinc, .{});
    f.put(.{ 0.4, 0.02, -0.7 }, .{ 1.5, 1.1, 0.4 }, .metal, .{ 52, 84, 116 }, .{});
}

fn harbour() void {
    const edge = land.quay_pad.x + land.quay_pad.hx;
    const z0 = land.quay_pad.z - land.quay_pad.hz;
    const sea = Frame{ .x = 0, .z = 0, .y = 0 };

    for (0..10) |i| {
        const a = z0 + number(i) * 22.4;
        const block = look.pour(edge, a + 11.2);

        parts.owner += 1;
        sea.put(.{ edge - 2, -12, a }, .{ edge + 1, 2.72, a + 22.4 }, .concrete, block, .{});
        sea.put(.{ edge - 2, -12, a }, .{ edge + 1, 2.72, a + 22.4 }, .concrete, block, parts.distant);
        sea.put(.{ edge - 5.4, 2.2, a + 0.03 }, .{ edge - 2, 2.67, a + 22.37 }, .concrete, block, .{ .solid = false });
        sea.put(.{ edge + 0.7, 2.72, a + 0.03 }, .{ edge + 1.02, 2.86, a + 22.37 }, .concrete, look.slab, parts.deco);

        for ([_]f32{ 1.6, 11.4 }) |o| sea.put(.{ edge + 1, 0.2, a + o }, .{ edge + 1.42, 2.45, a + o + 0.55 }, .dark, look.rubber, .{ .solid = false });
        const pitch = 22.4 / 6.0;
        for (0..6) |k| band(api.vec(edge - 1.2, 2.738, a + number(k) * pitch), api.vec(edge - 1.2, 2.738, a + number(k + 1) * pitch), 0.1, look.lane, false);

        sea.put(.{ edge + 1, -1.2, a + 5 }, .{ edge + 1.35, 2.9, a + 5.4 }, .wood, look.timber, .{ .solid = false });
    }

    hall(664, -396, 1, .{ .w = 34, .d = 19, .h = 6.6, .rise = 2.4, .open = 4, .mat = .corrugated, .color = look.shed, .roof = look.tin, .place = 1, .drops = 4 });
    hall(664, -286, 1, .{ .w = 30, .d = 18, .h = 6.2, .rise = 2.2, .open = 3.6, .mat = .plaster, .color = look.depot, .roof = look.tiles[0], .place = 1, .drops = 4 });
    for ([_]f32{ -352, -286 }) |z| {
        works.crane(708, z, look.crane);

        const crane = Frame{ .x = 708, .y = land.quay_pad.y + 0.08, .z = z };

        for ([_]f32{ -2.61, 2.61 }) |side| {
            for ([_]f32{ -14.9, -13.1, -11.3 }) |x| {
                crane.put(.{ x, 22.44, side - 0.04 }, .{ x + 1.55, 23.59, side + 0.04 }, .dark, look.iron, parts.deco);
            }
            crane.put(.{ -15.65, 24.28, side - 0.14 }, .{ -8.85, 24.48, side + 0.14 }, .metal, look.crane, parts.deco);
        }

        crane.put(.{ -8.99, 22.44, -2.26 }, .{ -8.94, 23.59, 2.26 }, .dark, look.iron, parts.deco);
        crane.put(.{ -8.93, 22.44, -0.08 }, .{ -8.90, 23.59, 0.08 }, .metal, look.unit, parts.deco);
        crane.put(.{ 16.9, 19.97, 1.6 }, .{ 19.5, 20.22, 4.5 }, .metal, look.iron, parts.deco);
        crane.put(.{ 17.5, 20.2, 2.24 }, .{ 18.9, 21.42, 2.46 }, .metal, look.crane, parts.deco);

        for ([_]f32{ -6, 6 }) |a| {
            for ([_]f32{ -4.6, 4.6 }) |c| {
                for (0..4) |s| {
                    const from = z + c - 1.34 + number(s) * 0.67;

                    sea.put(.{ 708 + a - 0.84, 2.6, from }, .{ 708 + a + 0.84, 3.68, from + 0.67 }, .metal, if (s % 2 == 0) look.hazard else look.rubber, parts.deco);
                }
            }
        }
    }

    canopy(687, -338);
    canopy(690, -232);

    rope(api.vec(729.6, 4.6, -330), api.vec(723, 3.3, -346.8), 0.8);
    rope(api.vec(728.2, 3.9, -288), api.vec(723, 3.3, -279.6), 0.4);

    parts.owner += 1;
    sea.put(.{ edge + 1, 2.05, -440.4 }, .{ edge + 30, 2.3, -437.2 }, .planks, look.pier, .{});
    sea.put(.{ edge + 1, 2.05, -440.4 }, .{ edge + 30, 2.3, -437.2 }, .planks, look.pier, parts.distant);

    for (0..7) |i| {
        for ([_]f32{ -440.2, -437.4 }) |z| sea.put(.{ edge + 3 + number(i) * 4.4, -16, z - 0.16 }, .{ edge + 3.32 + number(i) * 4.4, 2.75, z + 0.16 }, .wood, look.timber, .{});
    }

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

fn stripe(x0: f32, x1: f32, z: f32, half: f32) void {
    const y = land.runway_pad.y + 0.025;
    const q = [4]api.Vec3{ api.vec(x0, y, z - half), api.vec(x0, y, z + half), api.vec(x1, y, z + half), api.vec(x1, y, z - half) };
    var c: [4]api.Rgb = undefined;
    for (q, &c) |p, *out| out.* = api.shade(look.paint.line, 0.82 + 0.26 * api.terrain.fbm(p.x * 0.9 + 3, p.z * 0.9));
    parts.cover(.{ .q = q, .n = @splat(.{ 0, 127, 0 }), .c = c, .layer = 1, .fine = false, .near = false, .far = true, .runway = true });
}

fn runwayPaint() void {
    const run = @import("battle_volcano_places.zig").runway;
    const hx = run.length / 2;
    const step = run.length / 10;

    for ([_]f32{ -1, 1 }) |side| {
        for (0..10) |i| {
            const x = run.x - hx + step * number(i);
            stripe(x, x + step, run.z + side * (run.width / 2 - 1.8), 0.7);
        }
        for ([_]f32{ -1, 1 }) |end| {
            const mid = run.x + end * (hx - 21);
            for (0..4) |i| stripe(mid - 13, mid + 13, run.z + side * (4.5 + 3.6 * number(i)), 0.9);
        }
    }
    for (0..14) |i| {
        const x = run.x + (number(i) - 7) * 44;
        stripe(@max(run.x - hx + 60, x), x + 24, run.z, 0.8);
    }
}

fn airstrip() void {
    runwayPaint();
    const shed: @import("battle_works.zig").Hall = .{ .w = 32, .d = 22, .h = 8.2, .rise = 3.2, .open = 12, .mat = .corrugated, .color = look.hangar, .roof = look.hangar_roof, .place = 2, .drops = 4 };

    hall(-80, -803, 2, shed);
    hall(-36, -803, 2, shed);
    hall(136, -804, 2, .{ .w = 26, .d = 14, .h = 4.4, .rise = 1.8, .open = 2.4, .mat = .plaster, .color = look.depot, .roof = look.tiles[1], .place = 2, .drops = 4 });
    works.controlTower(96, -806, 2);
    works.watchtower(214, -800, 3, 5, 2);
    works.watchtower(-104, -846, 1, 5, 2);

    for ([_]f32{ 8, 52 }) |x| {
        pillbox(x - 0.55, -838, x + 0.55, -831.6);
        pillbox(x - 0.55, -830.4, x + 0.55, -824);
        pillbox(x - 6, -818, x - 0.4, -816.9);
        pillbox(x + 0.4, -818, x + 6, -816.9);
    }

    pillbox(-41, -844, -34.4, -842.9);
    hangarDoor(-36, -803);
    arbour(165, -806);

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
    roadEdges();
}
