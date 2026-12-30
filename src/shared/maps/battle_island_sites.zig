const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_island_land.zig");
const look = @import("battle_island_look.zig");
const parts = @import("battle_parts.zig");
const houses = @import("battle_island_town.zig").houses;
const works = @import("battle_works.zig").Works(land, look, houses);

const Frame = parts.Frame;
const Rng = api.Rng;
const Hall = @import("battle_works.zig").Hall;
const Curtain = @import("battle_works.zig").Curtain;

const stand = works.stand;
const at = works.at;
const hall = works.hall;
const crates = works.crates;
const hash = @import("battle_plants.zig").hash;
const lamp = works.lamp;
const sandbags = works.sandbags;
const crane = works.crane;
const tent = works.tent;
const controlTower = works.controlTower;
const rampart = works.rampart;
const bastion = works.bastion;

// Keep both LODs in the same paint batch. Door edges and corner posts retain
// the darker oxide primer where chains have scuffed the finish.
fn container(f: Frame, y: f32, color: [3]f32, open: bool, place: u8) void {
    const ix: i32 = @intFromFloat(f.x * 4);
    const iz: i32 = @intFromFloat(f.z * 4 + y * 17);
    const wear = hash(ix, iz, 310);
    const enamel = api.mix3(color, look.unit, 0.15 * wear);
    const first = parts.list.items.len;
    works.container(f, y, enamel, open, place);

    for (parts.list.items[first..]) |*p| {
        if (p.mat == .metal) {
            p.color = api.mix3(look.iron, look.rust, 0.14 + wear * 0.48);
        } else if (p.mat == .corrugated and p.fine) {
            p.color = api.mix3(enamel, look.rust, 0.08 + wear * 0.24);
        }
    }
}

pub fn harbour() void {
    var r: Rng = .{ .state = 0xd0c_5 };
    const edge: f32 = 800;
    const deck: f32 = 2.6;
    const sea = Frame{ .x = 0, .z = 0, .y = 0 };

    for (0..11) |i| {
        const z0 = 36 + @as(f32, @floatFromInt(i)) * 268 / 11;
        const z1 = z0 + 268.0 / 11.0;
        const salt = hash(@intCast(i), 0, 311);
        const stone = api.mix3(look.quay, .{ 86, 92, 85 }, salt * 0.58);
        const cap = api.mix3(look.slab, .{ 180, 174, 153 }, salt * 0.42);

        parts.owner += 1;
        sea.put(.{ edge - 1.2, -9, z0 }, .{ edge + 1, deck + 0.34, z1 }, .stone, stone, .{});
        sea.put(.{ edge - 1.3, deck + 0.34, z0 + 0.05 }, .{ edge + 1.1, deck + 0.5, z1 - 0.05 }, .concrete, cap, .{});
        sea.put(.{ edge - 1.2, -9, z0 }, .{ edge + 1, deck + 0.5, z1 }, .stone, stone, parts.distant);

        for ([_]f32{ 4, 12, 20 }) |o| {
            const fender = api.mix3(.{ 64, 57, 47 }, look.timber, hash(@intCast(i), @intFromFloat(o), 312));
            sea.put(.{ edge + 1, -1.2, z0 + o - 0.2 }, .{ edge + 1.35, deck + 0.3, z0 + o + 0.2 }, .wood, fender, .{ .solid = false });
            if (o == 12) {
                sea.put(.{ edge - 0.5, deck + 0.5, z0 + o - 0.22 }, .{ edge - 0.06, deck + 1.0, z0 + o + 0.22 }, .dark, look.iron, .{});
                sea.put(.{ edge - 0.62, deck + 0.86, z0 + o - 0.34 }, .{ edge + 0.06, deck + 1.0, z0 + o + 0.34 }, .dark, look.iron, parts.deco);
            }
        }
    }

    for ([_]f32{ 36, 304 }) |z| {
        parts.owner += 1;
        sea.put(.{ 768, -7, z - 1 }, .{ edge + 1, deck + 0.4, z + 1 }, .stone, look.quay, .{});
        sea.put(.{ 768, -7, z - 1 }, .{ edge + 1, deck + 0.4, z + 1 }, .stone, look.quay, parts.distant);
    }

    hall(717, 214, 1, .{ .w = 34, .d = 19, .h = 6.6, .rise = 2.6, .open = 4, .mat = .corrugated, .color = look.shed, .roof = look.tin, .place = 1, .drops = 4 });
    hall(717, 256, 1, .{ .w = 30, .d = 19, .h = 6.2, .rise = 2.4, .open = 3.4, .mat = .plaster, .color = look.depot, .roof = look.rust, .place = 1, .drops = 4 });

    crane(784, 104, look.crane);
    crane(784, 178, look.crane);

    for ([_]f32{ 78, 120, 162 }, 0..) |row, g| {
        for (0..2) |lane| {
            for (0..2) |half| {
                for (0..3) |k| {
                    const x = 739 + @as(f32, @floatFromInt(lane)) * 14 + @as(f32, @floatFromInt(half)) * 2.75;
                    const z = row + @as(f32, @floatFromInt(k)) * 6.6;
                    const luck = r.next();
                    const stack: usize = if (luck < 0.16) 0 else if (luck < 0.5) 1 else if (luck < 0.84) 2 else 3;

                    if (stack == 0) continue;

                    parts.owner += 1;
                    houses.claim(x, z, 1, 6.1, 2.44);

                    const f = Frame{ .x = x, .z = z, .y = land.height(x, z), .q = if (k == 2) 3 else 1 };

                    for (0..stack) |level| {
                        const open = level == 0 and k != 1 and r.next() < 0.5;

                        container(f, 0.12 + @as(f32, @floatFromInt(level)) * 2.68, look.boxes[(@as(usize, @intFromFloat(r.next() * 97)) + g) % look.boxes.len], open, 1);
                    }
                }
            }
        }
    }

    for ([_]f32{ 52, 92, 140, 196, 240, 288 }) |z| lamp(774, z, 1);

    parts.owner += 1;
    sea.put(.{ edge + 1, 2.3, 283 }, .{ 838, 2.5, 287 }, .planks, look.pier, .{});
    sea.put(.{ edge + 1, 2.3, 283 }, .{ 838, 2.5, 287 }, .planks, look.pier, parts.distant);

    for (0..9) |i| {
        const x = edge + 4 + @as(f32, @floatFromInt(i)) * 4.1;

        for ([_]f32{ 283.1, 286.9 }) |z| sea.put(.{ x - 0.17, -14, z - 0.17 }, .{ x + 0.17, if (i % 2 == 0) 3.5 else 2.3, z + 0.17 }, .log, look.pole, .{});

        sea.put(.{ x - 0.12, 2.02, 282.8 }, .{ x + 0.12, 2.3, 287.2 }, .wood, look.timber, parts.deco);
    }

    const floor = Frame{ .x = 0, .z = 0, .y = deck };
    const flush: parts.How = .{ .solid = false };

    parts.owner += 1;

    for ([_]f32{ 778, 790 }) |x| {
        floor.put(.{ x - 0.45, -0.1, 42 }, .{ x + 0.45, 0.02, 298 }, .concrete, look.footing, flush);
        floor.put(.{ x - 0.05, 0, 42 }, .{ x + 0.05, 0.07, 298 }, .metal, look.iron, flush);
    }

    floor.put(.{ 735.4, -0.1, 46 }, .{ 735.9, 0.025, 200 }, .dark, look.gloom, flush);

    for ([_]f32{ 770.6, 734.4 }) |x| {
        for (0..18) |i| {
            const z = 44 + @as(f32, @floatFromInt(i)) * 14;

            if (x < 750 and z > 190) continue;

            floor.put(.{ x - 0.09, -0.1, z }, .{ x + 0.09, 0.02, z + 8 }, .trim, look.hazard, flush);
        }
    }

    for (0..9) |i| {
        const z = 74 + @as(f32, @floatFromInt(i)) * 14.2;

        floor.put(.{ 737, -0.1, z - 0.07 }, .{ 768, 0.018, z + 0.07 }, .trim, look.trim, .{ .solid = false, .fine = true });
    }

    const thin: parts.How = .{ .solid = false, .fine = true };

    for (0..3) |g| {
        const x0 = 704 + @as(f32, @floatFromInt(g)) * 31;

        parts.owner += 1;

        for (0..26) |i| {
            const z = 42 + @as(f32, @floatFromInt(i)) * 10;

            floor.put(.{ x0, -0.1, z - 0.02 }, .{ x0 + 31, 0.011, z + 0.02 }, .dark, look.gloom, thin);
        }

        for (0..3) |i| {
            const x = x0 + 3 + @as(f32, @floatFromInt(i)) * 10.3;

            floor.put(.{ x - 0.02, -0.1, 40 }, .{ x + 0.02, 0.011, 300 }, .dark, look.gloom, thin);
        }

        for (0..7) |_| {
            const x = x0 + r.range(2, 24);
            const z = r.range(44, 288);

            floor.put(.{ x, -0.1, z }, .{ x + r.range(2, 6), 0.013, z + r.range(1.6, 8) }, .concrete, look.patch, thin);
        }
    }

    const heap = at(768, 226, 0);

    parts.owner += 1;
    crates(heap, 0, 0, 0, &r);
    crates(heap, 2.1, 1.0, 0, &r);
    crates(heap, 0.6, 9.5, 0, &r);
    heap.drop(1, 0.1, 3, 1);
}

pub fn airfield() void {
    const tan: Hall = .{ .w = 34, .d = 26, .h = 8.4, .rise = 3.4, .open = 12.5, .mat = .corrugated, .color = look.hangar, .roof = look.hangar_roof, .place = 2, .drops = 4 };

    hall(-556, 408, 0, tan);
    hall(-512, 408, 0, tan);
    hall(-226, 468, 3, tan);
    controlTower(-286, 482, 2);

    hall(-582, 474, 1, .{ .w = 20, .d = 9, .h = 3.3, .rise = 1.3, .open = 1.3, .mat = .plaster, .color = look.depot, .roof = look.rust, .place = 2 });

    const tone = look.walls[0];

    for (0..5) |i| {
        const x0 = -588 + @as(f32, @floatFromInt(i)) * 21;
        const f = at(x0 + 10, 391, 0);

        parts.owner += 1;
        f.put(.{ -10, -1.2, -0.3 }, .{ 10.6, 2.2, 0.3 }, tone.mat, tone.color, .{});
        f.put(.{ -10.1, 2.2, -0.4 }, .{ 10.7, 2.36, 0.4 }, .trim, look.trim, .{ .solid = false });
    }

    for ([_][2]f32{ .{ -478, 440 }, .{ -472, 443 } }, 0..) |p, i| {
        const f = stand(p[0], p[1], if (i == 0) 1 else 3, 6.1, 2.44);

        container(f, 0.1, look.boxes[i], true, 2);
    }

    for ([_]f32{ -427, -383 }) |x| {
        sandbags(x - 0.6, 444, x + 0.6, 460);
        sandbags(x - 7, 436, x + 7, 437.2);
    }

    tent(-300, 408, 0, 2);
    tent(-309, 400, 0, 2);

    hall(-466, 407, 0, .{ .w = 24, .d = 14, .h = 4.6, .rise = 1.9, .open = 4.2, .mat = .corrugated, .color = look.shed, .roof = look.tin, .place = 2 });

    for ([_][4]f32{ .{ -230, 418, 0, 0 }, .{ -230, 421.2, 0, 2 }, .{ -230, 419.6, 2.6, 4 }, .{ -238, 418.4, 0, 1 }, .{ -590, 454, 0, 3 }, .{ -590, 457.4, 0, 0 } }) |c| {
        const f = stand(c[0], c[1], 0, 6.1, 2.44);

        container(f, 0.1 + c[2], look.boxes[@intFromFloat(c[3])], false, 2);
    }

    for ([_]f32{ -532, -488, -444, -352, -306, -262 }) |x| lamp(x, 424.6, 0);

    markings();
}

fn markings() void {
    const floor = Frame{ .x = 0, .z = 0, .y = land.runway_pad.y };
    const thin: parts.How = .{ .solid = false, .fine = true };
    const flush: parts.How = .{ .solid = false };
    const edge = [2]f32{ 424, 486 };

    for (0..12) |g| {
        const x0 = -591 + @as(f32, @floatFromInt(g)) * 31.1666;

        parts.owner += 1;

        for (0..6) |i| {
            const z = edge[0] + 5 + @as(f32, @floatFromInt(i)) * 10.4;

            floor.put(.{ x0, -0.1, z - 0.025 }, .{ x0 + 31.1666, 0.012, z + 0.025 }, .dark, look.gloom, thin);
        }

        for (0..3) |i| {
            const x = x0 + 5.2 + @as(f32, @floatFromInt(i)) * 10.39;

            floor.put(.{ x - 0.025, -0.1, edge[0] }, .{ x + 0.025, 0.012, edge[1] }, .dark, look.gloom, thin);
        }

        floor.put(.{ x0, -0.1, 467.9 }, .{ x0 + 31.1666, 0.02, 468.1 }, .trim, look.hazard, flush);
    }

    for ([_]f32{ -560, -250 }) |x| {
        parts.owner += 1;
        floor.put(.{ x - 0.1, -0.1, 468.1 }, .{ x + 0.1, 0.02, 537 }, .trim, look.hazard, flush);

        for (0..2) |k| {
            const z = 531 + @as(f32, @floatFromInt(k)) * 1.1;

            for (0..8) |i| {
                const at_x = x - 9.2 + @as(f32, @floatFromInt(i)) * 2.4;

                floor.put(.{ at_x, -0.1, z }, .{ at_x + 1.5, 0.02, z + 0.3 }, .trim, look.hazard, thin);
            }
        }
    }

    for ([_]f32{ -427, -383, -340 }) |x| {
        parts.owner += 1;

        for ([_]f32{ -8, 8 }) |o| floor.put(.{ x + o - 0.08, -0.1, 430 }, .{ x + o + 0.08, 0.018, 462 }, .trim, look.trim, thin);

        floor.put(.{ x - 8, -0.1, 429.9 }, .{ x + 8, 0.018, 430.06 }, .trim, look.trim, thin);
    }
}

pub fn fort() void {
    const x0: f32 = -734;
    const x1: f32 = -606;
    const z0: f32 = -700;
    const z1: f32 = -581;

    rampart(.{ .x0 = x0, .z0 = z0, .x1 = x1, .z1 = z0 }, 1);
    rampart(.{ .x0 = x0, .z0 = z1, .x1 = x1, .z1 = z1 }, -1);
    rampart(.{ .x0 = x0, .z0 = z0, .x1 = x0, .z1 = z1 }, 1);
    rampart(.{ .x0 = x1, .z0 = z0, .x1 = x1, .z1 = z1, .gate = -610 }, -1);
    bastion(x0, z0, 5.2, 9.5);
    bastion(x0, z1, 4.6, 6.4);
    bastion(x1, z0, 4.6, 6.4);
    bastion(x1, z1, 4.2, 6.4);
    bastion(x1, -602.6, 2, 6.8);
    bastion(x1, -617.4, 2, 6.8);

    for ([_][3]f32{ .{ -676, z0 + 1.7, 0 }, .{ -664, z1 - 1.7, 2 } }) |s| {
        const f = at(s[0], s[1], @intFromFloat(s[2]));

        parts.owner += 1;
        f.put(.{ -4, -0.4, 0 }, .{ 1, 3.1, 1.5 }, .stone, look.plinth, .{ .shape = .steps, .rise = .pos_x });
    }

    _ = houses.raise(.{ .x = -654, .z = -636, .q = 1, .w = 14, .d = 10, .floors = 2, .roof = .flat, .wall = 0, .shutter = 2, .place = 3, .seed = 0xf0_17 }, 1);
    hall(-664, -596, 2, .{ .w = 24, .d = 9, .h = 3.6, .rise = 1.4, .open = 1.5, .mat = .stone, .color = look.walls[4].color, .roof = look.rust, .place = 3, .drops = 4 });
    hall(-622, -662, 3, .{ .w = 18, .d = 9, .h = 3.6, .rise = 1.4, .open = 1.5, .mat = .plaster, .color = look.depot, .roof = look.rust, .place = 3, .drops = 3 });

    sandbags(-712, -680, -710.8, -664);
    sandbags(-712, -628, -710.8, -612);
    sandbags(-638, -696.4, -622, -695.2);
    sandbags(-688, -646.6, -678, -645.4);

    for ([_][2]f32{ .{ -690, -650 }, .{ -642, -676 } }) |p| {
        const f = stand(p[0], p[1], 0, 6.1, 2.44);

        container(f, 0.1, look.boxes[3], true, 3);
    }

    var r: Rng = .{ .state = 0xf0_27 };
    const f = at(-684, -604, 0);

    parts.owner += 1;
    crates(f, 0, 0, 0, &r);
    crates(f, 2.2, 0.6, 0, &r);
    f.drop(1, 0.1, 2.6, 3);
}

pub fn camp() void {
    const x0: f32 = -356;
    const x1: f32 = -238;
    const z0: f32 = -38;
    const z1: f32 = 60;

    for ([_]Curtain{ .{ .x0 = x0, .z0 = z0, .x1 = x1, .z1 = z0 }, .{ .x0 = x0, .z0 = z1, .x1 = x1, .z1 = z1, .gate = -300 }, .{ .x0 = x0, .z0 = z0, .x1 = x0, .z1 = z1, .gate = 6 }, .{ .x0 = x1, .z0 = z0, .x1 = x1, .z1 = z1 } }) |c| {
        const along_x = c.x1 - c.x0 > c.z1 - c.z0;
        const length = if (along_x) c.x1 - c.x0 else c.z1 - c.z0;
        const n: usize = @intFromFloat(@round(length / 6));
        const step = length / @as(f32, @floatFromInt(n));

        for (0..n) |i| {
            const mid = (@as(f32, @floatFromInt(i)) + 0.5) * step;
            const x = if (along_x) c.x0 + mid else c.x0;
            const z = if (along_x) c.z0 else c.z0 + mid;

            if (c.gate) |g| if (@abs((if (along_x) x else z) - g) < 5) continue;

            const f = at(x, z, if (along_x) 0 else 1);

            if (i % 4 == 0) parts.owner += 1;

            f.put(.{ -step / 2 + 0.14, -1.6, -0.12 }, .{ step / 2 - 0.14, 3, 0.12 }, .concrete, look.panel, .{});
            f.put(.{ -step / 2 - 0.16, -1.6, -0.2 }, .{ -step / 2 + 0.16, 3.2, 0.2 }, .concrete, look.footing, .{});
            f.put(.{ -step / 2 + 0.14, 3, -0.17 }, .{ step / 2 - 0.14, 3.12, 0.17 }, .concrete, look.footing, .{ .solid = false, .fine = true });
            f.put(.{ -step / 2, -1.6, -0.12 }, .{ step / 2, 3, 0.12 }, .concrete, look.panel, parts.distant);
        }
    }

    for ([_]f32{ -26, 34 }) |z| hall(-342, z, 1, .{ .w = 18, .d = 8.4, .h = 3.3, .rise = 1.3, .open = 1.3, .mat = .plaster, .color = look.depot, .roof = look.rust, .place = 6, .drops = 3 });

    hall(-252, -14, 3, .{ .w = 24, .d = 12, .h = 4.4, .rise = 1.8, .open = 2.4, .mat = .corrugated, .color = look.shed, .roof = look.tin, .place = 6, .drops = 4 });
    catwalk();

    for ([_][4]f32{ .{ -322, 8, -314, 9.2 }, .{ -310, 16, -302, 17.2 }, .{ -296, 6, -288, 7.2 }, .{ -284, 18, -276, 19.2 }, .{ -318, 34, -310, 35.2 }, .{ -290, 36, -282, 37.2 } }) |s| sandbags(s[0], s[1], s[2], s[3]);

    for ([_][3]f32{ .{ -306, 26, 0 }, .{ -294, 27, 0 }, .{ -300, -2, 1 }, .{ -280, 4, 1 } }) |p| {
        const f = at(p[0], p[1], @intFromFloat(p[2]));

        parts.owner += 1;
        f.put(.{ -2.4, -0.3, -0.09 }, .{ 2.4, 2.1, 0.09 }, .planks, look.timber, .{});

        for ([_]f32{ -2.3, 0, 2.3 }) |x| f.put(.{ x - 0.11, -0.4, -0.2 }, .{ x + 0.11, 2.3, 0.2 }, .wood, look.pole, .{ .solid = false });
    }

    for ([_][3]f32{ .{ -252, 26, 0 }, .{ -252, 32, 2 }, .{ -262, 48, 1 } }, 0..) |p, i| {
        const f = stand(p[0], p[1], @intFromFloat(p[2]), 6.1, 2.44);

        container(f, 0.1, look.boxes[(i * 2) % look.boxes.len], i != 1, 6);
    }

    tent(-278, 48, 0, 6);
    tent(-326, 48, 0, 6);
    drill();
}

fn drill() void {
    var r: Rng = .{ .state = 0xca_3b };
    const f = at(-300, -13, 0);
    const flush: parts.How = .{ .solid = false };

    parts.owner += 1;
    f.put(.{ -17, -0.5, -5 }, .{ 17, 0.06, 5 }, .concrete, look.slab, .{});

    for (0..5) |i| {
        const x = -13.6 + @as(f32, @floatFromInt(i)) * 6.8;

        f.put(.{ x - 0.06, 0, -4.6 }, .{ x + 0.06, 0.075, 4.6 }, .trim, look.trim, .{ .solid = false, .fine = true });
    }

    for ([_]f32{ -4.7, 4.7 }) |z| f.put(.{ -16.6, 0, z - 0.08 }, .{ 16.6, 0.075, z + 0.08 }, .trim, look.hazard, flush);

    const shade = at(-318, 23, 0);

    parts.owner += 1;

    for ([_][2]f32{ .{ -5, -3.4 }, .{ 5, -3.4 }, .{ -5, 3.4 }, .{ 5, 3.4 }, .{ 0, -3.4 }, .{ 0, 3.4 } }) |c| shade.put(.{ c[0] - 0.08, -0.4, c[1] - 0.08 }, .{ c[0] + 0.08, 3.1, c[1] + 0.08 }, .log, look.pole, .{});

    shade.put(.{ -5.5, 2.7, 0 }, .{ 5.5, 3.3, 3.9 }, .canvas, look.tent, .{ .shape = .slope, .rise = .neg_z, .solid = false });
    shade.put(.{ -5.5, 2.7, -3.9 }, .{ 5.5, 3.3, 0 }, .canvas, look.tent, .{ .shape = .slope, .rise = .pos_z, .solid = false });
    crates(shade, -3.2, -1, 0, &r);
    crates(shade, 2.6, 1.2, 0, &r);
    shade.drop(0, 0.05, 0, 6);

    const wall = at(-264, 14, 1);

    parts.owner += 1;
    wall.put(.{ -4.6, -0.4, -0.16 }, .{ -0.3, 2.5, 0.16 }, .log, look.pole, .{});
    wall.put(.{ 0.3, -0.4, -0.16 }, .{ 4.6, 1.5, 0.16 }, .log, look.pole, .{});

    for ([_]f32{ -4.6, -0.3, 0.3, 4.6 }) |x| wall.put(.{ x - 0.14, -0.4, -0.2 }, .{ x + 0.14, if (x < 0) 2.8 else 1.8, 0.2 }, .log, look.timber, .{ .solid = false });

    const range = at(-318, -4, 0);

    parts.owner += 1;

    for (0..6) |i| {
        const x = -7.5 + @as(f32, @floatFromInt(i)) * 2.6;

        range.put(.{ x - 0.05, -0.3, -0.05 }, .{ x + 0.05, 0.8, 0.05 }, .wood, look.pole, .{ .solid = false });
        range.put(.{ x - 0.3, 0.8, -0.04 }, .{ x + 0.3, 1.75, 0.04 }, .planks, look.crate, .{});
        range.put(.{ x - 0.17, 1.12, 0.04 }, .{ x + 0.17, 1.46, 0.055 }, .trim, look.crane, parts.deco);
    }
}

fn catwalk() void {
    const high: f32 = 3.2;
    const z: f32 = -25;

    for (0..4) |i| {
        const x = -318 + @as(f32, @floatFromInt(i)) * 12;
        const f = at(x, z, 0);

        parts.owner += 1;
        f.put(.{ -6, high - 0.12, -1.1 }, .{ 6, high, 1.1 }, .metal, look.girder, .{});
        f.put(.{ -6, high - 0.12, -1.1 }, .{ 6, high, 1.1 }, .metal, look.girder, parts.distant);

        for ([_]f32{ -1, 1 }) |k| {
            f.put(.{ -6, high + 0.95, k * 1.06 - 0.03 }, .{ 6, high + 1.02, k * 1.06 + 0.03 }, .metal, look.hazard, .{ .solid = false });
            f.put(.{ -6, high + 0.45, k * 1.06 - 0.02 }, .{ 6, high + 0.49, k * 1.06 + 0.02 }, .metal, look.iron, parts.deco);

            for ([_]f32{ -5.4, 0, 5.4 }) |p| {
                f.put(.{ p - 0.08, -0.4, k * 1.0 - 0.08 }, .{ p + 0.08, high - 0.12, k * 1.0 + 0.08 }, .metal, look.girder, .{});
                f.put(.{ p - 0.03, high, k * 1.06 - 0.03 }, .{ p + 0.03, high + 1, k * 1.06 + 0.03 }, .metal, look.iron, parts.deco);
            }
        }
    }

    for ([_][2]f32{ .{ -330, 1 }, .{ -270, 3 } }) |s| {
        const f = at(s[0], z, 0);

        parts.owner += 1;

        if (s[1] == 1) f.put(.{ 0.6, -0.1, -0.9 }, .{ 6, high, 0.9 }, .metal, look.girder, .{ .shape = .steps, .rise = .pos_x }) else f.put(.{ -6, -0.1, -0.9 }, .{ -0.6, high, 0.9 }, .metal, look.girder, .{ .shape = .steps, .rise = .neg_x });
    }

    at(-300, z, 0).drop(0, high + 0.04, 0, 6);
}

pub fn lookout() void {
    const first = parts.list.items.len;

    bastion(662, -580, 3.6, 7.6);

    for (parts.list.items[first..]) |*p| p.color = api.mix3(p.color, .{ 190, 172, 140 }, 0.7);

    const f = at(662, -580, 0);

    parts.owner += 1;
    f.put(.{ -3.6, -0.4, 3.6 }, .{ 5.8, 7.6, 5.2 }, .stone, look.plinth, .{ .shape = .steps, .rise = .neg_x });
    f.drop(0, 7.66, 0, 7);

    _ = houses.raise(.{ .x = 628, .z = -624, .q = 0, .w = 9, .d = 8, .floors = 1, .roof = .gable, .wall = 1, .shutter = 0, .place = 7, .seed = 0x100c }, 1);

    sandbags(642, -640, 654, -638.8);
}

const linepaint = [3]f32{ 206, 203, 192 };

fn stripe(x0: f32, z0: f32, x1: f32, z1: f32) void {
    const y = land.runway_pad.y;

    parts.add(.{ .shape = .box, .min = .{ .x = x0, .y = y - 0.1, .z = z0 }, .max = .{ .x = x1, .y = y + 0.025, .z = z1 }, .rise = .pos_x, .mat = .trim, .color = linepaint, .solid = false, .fine = false, .inside = false, .far = false });
}

fn threshold() void {
    const run = @import("battle_island_places.zig").runway;

    parts.owner += 1;

    for ([_]f32{ -1, 1 }) |end| {
        const tip = run.x + end * (run.length / 2 - 7);

        for ([_]f32{ -1, 1 }) |hand| {
            for (0..4) |i| {
                const mid = run.z + hand * (4.4 + 4.1 * @as(f32, @floatFromInt(i)));

                stripe(@min(tip, tip - end * 27), mid - 1.15, @max(tip, tip - end * 27), mid + 1.15);
            }

            const aim = run.x + end * (run.length / 2 - 92);

            stripe(@min(aim, aim - end * 30), run.z + hand * 8.5 - 2, @max(aim, aim - end * 30), run.z + hand * 8.5 + 2);
        }
    }

    for (0..14) |i| {
        const x = run.x - 292 + 44 * @as(f32, @floatFromInt(i));

        stripe(x, run.z - 0.45, x + 22, run.z + 0.45);
    }
}

fn post(x: f32, z: f32, wide: f32, tall: f32, color: [3]f32, mat: parts.Mat) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    f.put(.{ -wide, -0.4, -wide }, .{ wide, tall, wide }, mat, color, parts.deco);
}

fn cabin(x: f32, z: f32, q: u2) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z), .q = q };
    const wall = [3]f32{ 172, 160, 140 };

    if (houses.covered(x, z, 5)) return;

    houses.claim(x, z, q, 5, 5);
    parts.owner += 1;
    f.put(.{ -2.3, -1.4, -2.1 }, .{ 2.3, 2.7, 2.1 }, .stone, wall, .{});
    f.put(.{ -2.5, 2.7, -2.3 }, .{ 2.5, 2.95, 2.3 }, .screed, .{ 158, 150, 134 }, .{});
    f.put(.{ -0.5, 0, 2.1 }, .{ 0.5, 2, 2.14 }, .dark, .{ 40, 36, 32 }, .{ .solid = false });
    f.put(.{ -0.65, 2, 2.1 }, .{ 0.65, 2.18, 2.2 }, .wood, look.pole, .{ .solid = false });
    f.put(.{ -2.34, 1.2, -0.4 }, .{ -2.3, 1.9, 0.4 }, .dark, .{ 40, 36, 32 }, .{ .solid = false });
    f.put(.{ -2.3, -1.4, -2.1 }, .{ 2.3, 2.9, 2.1 }, .stone, wall, parts.distant);
}

fn landing() void {
    const f = Frame{ .x = -464, .z = 874, .y = 1.55 };

    parts.owner += 1;
    houses.claim(-464, 895, 0, 4.2, 44);
    f.put(.{ -1.6, -0.32, 0 }, .{ 1.6, 0, 40 }, .planks, look.pier, .{});
    f.put(.{ -1.6, -0.46, 0 }, .{ 1.6, 0, 40 }, .planks, look.pier, parts.distant);

    for (0..8) |i| {
        const z = 4.2 + @as(f32, @floatFromInt(i)) * 5;

        for ([_]f32{ -1.55, 1.55 }) |x| {
            const high: f32 = if (i == 6 and x > 0) 5.2 else if (i % 3 == 1) 0.75 else 0.22;

            f.put(.{ x - 0.14, -6, z - 0.14 }, .{ x + 0.14, high, z + 0.14 }, .wood, look.pole, .{});
        }

        f.put(.{ -1.74, -0.58, z - 0.13 }, .{ 1.74, -0.32, z + 0.13 }, .wood, look.timber, parts.deco);
    }

    f.put(.{ 0.46, 4.8, 34.12 }, .{ 1.6, 5.02, 34.44 }, .metal, look.iron, parts.deco);
    f.put(.{ 0.46, 4.5, 34.13 }, .{ 0.79, 4.8, 34.43 }, .metal, look.unit, parts.deco);
}

fn wreck() void {
    const f = Frame{ .x = 922, .z = -292, .y = 0, .q = 0 };
    const burnt = [3]f32{ 52, 47, 44 };

    parts.owner += 1;
    f.put(.{ -4, -4, -17 }, .{ 4, 2.6, 13 }, .metal, burnt, .{});
    f.put(.{ -2.8, -4, 13 }, .{ 2.8, 3.1, 17 }, .metal, burnt, .{});
    f.put(.{ -1.4, -4, 17 }, .{ 1.4, 3.7, 20 }, .metal, look.rust, .{});
    f.put(.{ -2.9, 2.6, -14 }, .{ 2.9, 6.4, -6 }, .metal, look.iron, .{});
    f.put(.{ -2.1, 6.4, -12.6 }, .{ 2.1, 8.6, -8 }, .metal, burnt, .{});
    f.put(.{ -0.16, 8.6, -10.4 }, .{ 0.16, 14.8, -10.1 }, .metal, look.iron, .{ .solid = false });
    f.put(.{ -3.1, 2.6, 1 }, .{ 3.1, 3.5, 9 }, .metal, look.rust, .{});
    f.put(.{ -4, -4, -17 }, .{ 4, 2.6, 17 }, .metal, burnt, parts.distant);
    f.put(.{ -2.9, 2.6, -14 }, .{ 2.9, 8, -6 }, .metal, burnt, parts.distant);
}

fn verges() void {
    const roads = @import("battle_island_roads.zig");

    parts.owner += 1;

    for ([_][4]f32{ .{ -597, -207, -611, -243 }, .{ -597, -207, -652, -196 } }) |l| {
        const long = std.math.hypot(l[2] - l[0], l[3] - l[1]);
        const n: usize = @intFromFloat(long / 3.1);

        for (0..n + 1) |i| {
            const t = @as(f32, @floatFromInt(i)) * 3.1 / long;
            const x = std.math.lerp(l[0], l[2], t);
            const z = std.math.lerp(l[1], l[3], t);

            if (roads.distance(x, z) > roads.half_width + 1.2) post(x, z, 0.06, 1.15 + 0.12 * hash(@intCast(i), 4, 320), look.pole, .wood);
        }
    }

    for (roads.roads) |*road| {
        if (!road.paved) continue;

        const path = road.points();
        var owed: f32 = 0;

        for (path[0 .. path.len - 1], path[1..]) |a, b| {
            const dx = b.x - a.x;
            const dz = b.z - a.z;
            const long = @sqrt(dx * dx + dz * dz);

            owed += long;

            while (owed >= 11) {
                owed -= 11;

                const t = 1 - owed / long;
                const x = a.x + dx * t;
                const z = a.z + dz * t;
                const px = -dz / long * (roads.half_width + 0.9);
                const pz = dx / long * (roads.half_width + 0.9);
                const left = land.height(x + px * 2.4, z + pz * 2.4);
                const right = land.height(x - px * 2.4, z - pz * 2.4);
                const here = land.height(x, z);

                if ((@min(left, right) > here - 1.6 and !(x > 430 and x < 545 and z < -640)) or houses.covered(x, z, 8)) continue;

                const s: f32 = if (left < right) 1 else -1;

                if (roads.distance(x + px * s, z + pz * s) > roads.half_width + 0.5) post(x + px * s, z + pz * s, 0.09, 0.72, linepaint, .trim);
            }
        }
    }
}

pub fn all() void {
    harbour();
    airfield();
    fort();
    camp();
    lookout();
    threshold();
    verges();
    wreck();
    landing();
    cabin(-262, -704, 3);
    cabin(-341.5, 726, 2);
}
