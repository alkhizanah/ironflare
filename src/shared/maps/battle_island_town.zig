const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_island_land.zig");
const look = @import("battle_island_look.zig");
const roads = @import("battle_island_roads.zig");
const parts = @import("battle_parts.zig");
const kit = @import("battle_houses.zig");

pub const houses = kit.Houses(land, roads, look);

const tr = api.terrain;

const Frame = parts.Frame;
const Rng = api.Rng;

pub const tower = [2]f32{ 523, 118 };
pub const square = [4]f32{ 541, 84, 573, 112 };

const first_row: f32 = 489;
const row_gap: f32 = 29;
const row_pairs = 6;
const row_from: f32 = -92;
const row_to: f32 = 206;

pub fn bend(z: f32) f32 {
    return 6 * @sin(z * 0.019 + 0.6) + 2.6 * @sin(z * 0.047 + 2);
}

pub fn lane(x: f32, z: f32) f32 {
    const u = x - first_row - bend(z);

    return u - @floor((u + 6) / row_gap) * row_gap;
}

pub fn floor(x: f32, z: f32, ragged: f32) f32 {
    const u = x - first_row - bend(z);
    const past = @max(@max(-6 - u, u - row_gap * row_pairs + 6), @max(row_from - 4 - z, z - row_to - 6));
    const inside = 1 - tr.smooth(-3, 9, past + ragged * 14);

    if (inside <= 0) return 0;

    const garden = 1 - tr.smooth(1.6, 3.6, @abs(lane(x, z) - 22.5) + ragged * 5);

    return inside * (1 - garden * 0.85);
}

pub fn verge(x: f32, z: f32) f32 {
    const dx = x - 580;
    const dz = z - 50;

    return 1 - tr.smooth(118, 142, @sqrt(dx * dx + dz * dz));
}

pub fn street(x: f32, z: f32) f32 {
    if (z < row_from or z > row_to) return 0;

    return 1 - tr.smooth(2.0, 2.9, @abs(lane(x, z) - 8));
}

pub fn paving(x: f32, z: f32, fine: f32) f32 {
    const u = x - first_row - bend(z);

    if (u < -5 or u > row_gap * row_pairs - 5 or z < row_from - 6 or z > row_to + 8) return 0;

    const off = lane(x, z) - 8;
    const heart = 1 - tr.smooth(30, 62, std.math.hypot(x - 557, z - 96) + fine * 30);
    const wide = 4.0 + 9.2 * heart;
    const ends = tr.smooth(row_from - 6, row_from + 2, z) * (1 - tr.smooth(row_to, row_to + 8, z));

    return (1 - tr.smooth(wide - 0.1, wide + 0.4, @abs(off) + fine * 1.2)) * ends;
}

pub fn alongStreet(pair: usize, z: f32, across: f32) f32 {
    return first_row + bend(z) + @as(f32, @floatFromInt(pair)) * row_gap + across;
}

pub const street_pairs = row_pairs;
pub const street_ends = [2]f32{ row_from, row_to };

fn pickRoof(r: *Rng) kit.Roof {
    const t = r.next();

    return if (t < 0.56) .gable else if (t < 0.76) .flat else .terrace;
}

fn plot(r: *Rng, x: f32, z: f32, q: u2, w: f32, d: f32, floors: u8, roof: kit.Roof, place: u8) kit.House {
    return .{
        .x = x,
        .z = z,
        .q = q,
        .w = w,
        .d = d,
        .floors = floors,
        .roof = roof,
        .wall = @intFromFloat(r.next() * 250),
        .shutter = @intFromFloat(r.next() * 250),
        .place = place,
        .seed = @as(u64, @intFromFloat(r.next() * 16777215)) *% 0x9e37_79b9_7f4a_7c15 +% 77,
    };
}

pub fn town() void {
    var r: Rng = .{ .state = 0x70_0170_1701 };

    bellTower();
    houses.claim((square[0] + square[2]) / 2, (square[1] + square[3]) / 2, 0, square[2] - square[0], square[3] - square[1]);
    marketSquare(&r);
    houses.claim(660, 112, 0, 15, 15);
    townHall();
    fishMarket(&r);
    lighthouse();

    for (0..row_pairs) |pair| {
        for (0..2) |half| {
            const row = first_row + @as(f32, @floatFromInt(pair)) * row_gap + @as(f32, @floatFromInt(half)) * 16;
            var z: f32 = row_from + r.range(0, 8);
            var since: f32 = 0;

            while (z < row_to) {
                const size = r.next();
                const w = if (size < 0.2) r.range(5.8, 7.2) else if (size < 0.86) r.range(7.2, 11.6) else r.range(12.4, 15.4);
                const d = r.range(7.4, 9.8);
                const at = z + w / 2;
                const mid = row + bend(at);
                const core = 1 - tr.smooth(34, 130, std.math.hypot(mid - 557, at - 96));
                const t = r.next() + core * 0.3 - 0.12;
                const floors: u8 = if (t < 0.4) 1 else if (t < 0.88) 2 else 3;
                const open = r.next() < 0.52 - core * 0.30;
                const back: f32 = if (half == 0) -1 else 1;
                const h = plot(&r, mid + back * (@max(0, d - 8.6) / 2 + r.range(-0.4, 0.5)), at, if (half == 0) 1 else 3, w, d, floors, pickRoof(&r), 0);

                if (!open) _ = houses.raise(h, 0.35);

                since += w;

                const alley = since > 30 or r.next() < 0.3;

                if (alley) since = 0;

                z += w + if (alley) r.range(3.6, 6.5) else if (r.next() < 0.72) r.range(0.38, 0.5) else r.range(2.1, 2.9);
            }
        }
    }
}

pub fn village() void {
    var r: Rng = .{ .state = 0x5ea_51de };
    var made: usize = 0;
    var tries: usize = 0;

    while (made < 11 and tries < 300) : (tries += 1) {
        const x = -660 + r.range(-52, 52);
        const z = 110 + r.range(-54, 54);
        const t = r.next();
        const h = plot(&r, x, z, @intFromFloat(r.next() * 3.99), r.range(6.8, 9.8), r.range(7.7, 8.8), if (t < 0.7) 1 else 2, pickRoof(&r), 5);

        if (houses.raise(h, 4.5)) made += 1;
    }
}

pub fn farm() void {
    var r: Rng = .{ .state = 0xfa_4404 };

    for ([_][5]f32{ .{ 232, 452, 1, 12.0, 9.0 }, .{ 270, 446, 3, 9.0, 8.2 }, .{ 262, 498, 2, 8.4, 8.0 }, .{ 226, 496, 0, 7.6, 7.8 } }, 0..) |s, i| {
        _ = houses.raise(plot(&r, s[0], s[1], @intFromFloat(s[2]), s[3], s[4], if (i == 0) 2 else 1, .gable, 4), 2);
    }

    for ([_][3]f32{ .{ 105, 330, 1 }, .{ 415, 335, 3 }, .{ -90, 292, 2 }, .{ -506, -84, 1 }, .{ 566, -246, 3 }, .{ 330, -716, 0 }, .{ -30, 196, 0 }, .{ 640, 474, 3 } }) |s| {
        for (0..12) |k| {
            const reach = 5 * @as(f32, @floatFromInt(k));

            if (houses.raise(plot(&r, s[0] + r.range(-1, 1) * reach, s[1] + r.range(-1, 1) * reach, @intFromFloat(s[2]), r.range(7.4, 10), r.range(7.8, 8.8), if (r.next() < 0.5) 1 else 2, .gable, 255), 3)) break;
        }
    }
}

const Hut = struct { x: f32, z: f32, q: u2, w: f32, d: f32, floors: u8 };

const huts = [_]Hut{
    .{ .x = -606, .z = -164, .q = 1, .w = 10.4, .d = 8.6, .floors = 2 },
    .{ .x = -624, .z = -150, .q = 2, .w = 6.8, .d = 7.6, .floors = 1 },
    .{ .x = -642, .z = -162, .q = 1, .w = 6.4, .d = 7.6, .floors = 1 },
    .{ .x = -660, .z = -176, .q = 2, .w = 7.0, .d = 7.6, .floors = 1 },
    .{ .x = -676, .z = -160, .q = 3, .w = 6.6, .d = 7.6, .floors = 1 },
    .{ .x = -40, .z = 706, .q = 2, .w = 6.8, .d = 7.6, .floors = 1 },
    .{ .x = 38, .z = 356, .q = 0, .w = 8.4, .d = 8.0, .floors = 2 },
    .{ .x = 22, .z = 340, .q = 1, .w = 6.8, .d = 7.6, .floors = 1 },
    .{ .x = 92, .z = 408, .q = 0, .w = 7.2, .d = 7.6, .floors = 1 },
};

pub fn cottages() void {
    var r: Rng = .{ .state = 0x5ce_4e07 };

    for (huts) |h| {
        for (0..14) |k| {
            const reach = 1.4 * @as(f32, @floatFromInt(k));

            if (houses.raise(plot(&r, h.x + r.range(-1, 1) * reach, h.z + r.range(-1, 1) * reach, h.q, h.w, h.d, h.floors, .gable, 255), 3)) break;
        }
    }
}

fn bellTower() void {
    const half: f32 = 4.2;
    const wall: f32 = 0.7;
    const floors = 2;
    const high: f32 = 4;
    const ground = houses.lie(tower[0], tower[1], 1, half * 2, half * 2);
    const f = Frame{ .x = tower[0], .z = tower[1], .y = ground.high + 0.14, .q = 1 };
    const stone = look.walls[4];

    houses.claim(tower[0], tower[1], 1, half * 2 + 3, half * 2 + 3);
    parts.owner += 1;
    f.put(.{ -half, 0, -half }, .{ half, high * floors, half }, stone.mat, stone.color, parts.distant);
    f.put(.{ -half - 0.35, ground.low - f.y - 1, -half - 0.35 }, .{ half + 0.35, 0, half + 0.35 }, .stone, look.plinth, .{});
    f.door(0, 0, half);
    f.put(.{ -1.3, ground.low - f.y - 0.4, half + 0.35 }, .{ 1.3, 0, half + 0.35 + 2.4 }, .stone, look.plinth, .{ .shape = .steps, .rise = .neg_z });

    for (0..floors) |s| {
        const y = @as(f32, @floatFromInt(s)) * high;
        const top = s + 1 == floors;

        for (0..4) |side| {
            const along_x = side < 2;
            const length = if (along_x) half * 2 else half * 2 - wall * 2;
            const across: f32 = (half - wall / 2) * @as(f32, if (side % 2 == 0) 1 else -1);
            const door = s == 0 and side == 0;
            const pair = [2]parts.Gap{ .{ .at = -1.25, .half = 0.42, .low = 1.0, .high = 2.9 }, .{ .at = 1.25, .half = 0.42, .low = 1.0, .high = 2.9 } };
            const gate = [1]parts.Gap{if (door) .{ .at = 0, .half = 0.8, .low = 0, .high = 2.6 } else .{ .at = 0, .half = 1.6, .low = 1.0, .high = 3.3 }};
            const gaps: []const parts.Gap = if (door or top) &gate else if (s == 0) &.{} else &pair;
            const out: f32 = if (side % 2 == 0) 1 else -1;

            parts.wall(f, along_x, -length / 2, length / 2, across, wall, y, y + high, gaps, stone.mat, stone.color);

            for (gaps) |g| {
                houses.hollow(f, along_x, out * half, out, y, g);

                if (!door) houses.surround(f, along_x, out * half, out, y, g);
            }
        }

        f.room(.{ -half + wall, y, -half + wall }, .{ half - wall, y + high - 0.2, half - wall });

        const inner = half - wall;
        const flip = s % 2 == 1;
        const run: f32 = 5.4;
        const wide: f32 = 1.3;
        const x0: f32 = if (flip) inner - wide else -inner;
        const z0: f32 = if (flip) -inner else inner - run;

        if (!top) {
            f.put(.{ x0, y, z0 }, .{ x0 + wide, y + high, z0 + run }, .stone, look.plinth, .{ .shape = .steps, .rise = if (flip) .pos_z else .neg_z, .inside = true });

            const keep: f32 = 1.0;
            const a = if (flip) -inner else -inner + wide;
            const cut = if (flip) [2]f32{ z0 + keep, z0 + run } else [2]f32{ z0, z0 + run - keep };

            f.put(.{ a, y + high - 0.2, -inner }, .{ a + inner * 2 - wide, y + high, inner }, .planks, look.timber, .{ .inside = true });
            f.put(.{ x0, y + high - 0.2, -inner }, .{ x0 + wide, y + high, cut[0] }, .planks, look.timber, .{ .inside = true });
            f.put(.{ x0, y + high - 0.2, cut[1] }, .{ x0 + wide, y + high, inner }, .planks, look.timber, .{ .inside = true });
        }

        f.put(.{ -half - 0.14, y + high - 0.16, -half - 0.14 }, .{ half + 0.14, y + high + 0.14, half + 0.14 }, .trim, look.trim, .{ .solid = false, .fine = !top });

        if (s % 2 == 1 or top) f.drop(0.6, y + 0.05, 0, 0);
    }

    const roof = high * floors;

    for ([_]f32{ -1, 1 }) |a| {
        for ([_]f32{ -1, 1 }) |c| {
            f.put(.{ a * half - 0.55 + a * 0.12, 0, c * half - 0.55 + c * 0.12 }, .{ a * half + 0.55 + a * 0.12, roof, c * half + 0.55 + c * 0.12 }, .stone, look.plinth, .{ .solid = false });
            f.put(.{ a * 1.75 - 0.25, roof, c * 1.75 - 0.25 }, .{ a * 1.75 + 0.25, roof + 3.2, c * 1.75 + 0.25 }, .stone, stone.color, .{});
        }
    }

    f.put(.{ -2.25, roof + 3.2, -2.25 }, .{ 2.25, roof + 3.55, 2.25 }, .stone, look.plinth, .{});
    f.put(.{ -1.9, roof + 3.55, -1.9 }, .{ 1.9, roof + 4.3, 1.9 }, .stone, stone.color, .{});
    f.put(.{ -2.25, roof + 0.4, -2.25 }, .{ 2.25, roof + 4.2, 2.25 }, .stone, stone.color, parts.distant);

    f.put(.{ -half, roof - 0.2, -half }, .{ half, roof + 0.05, half }, .screed, look.screed, .{});

    for ([_]f32{ -1, 1 }) |k| {
        f.put(.{ -half, roof, @min(k * half, k * (half - 0.4)) }, .{ half, roof + 0.5, @max(k * half, k * (half - 0.4)) }, stone.mat, stone.color, .{});
        f.put(.{ @min(k * half, k * (half - 0.4)), roof, -half + 0.4 }, .{ @max(k * half, k * (half - 0.4)), roof + 0.5, half - 0.4 }, stone.mat, stone.color, .{});

        for (0..4) |i| {
            const a = -half + 0.45 + @as(f32, @floatFromInt(i)) * (half * 2 - 0.9) / 3;

            f.put(.{ a - 0.45, roof + 0.5, @min(k * half, k * (half - 0.4)) }, .{ a + 0.45, roof + 1.15, @max(k * half, k * (half - 0.4)) }, stone.mat, stone.color, .{});
            if (i > 0 and i < 3) f.put(.{ @min(k * half, k * (half - 0.4)), roof + 0.5, a - 0.45 }, .{ @max(k * half, k * (half - 0.4)), roof + 1.15, a + 0.45 }, stone.mat, stone.color, .{});
        }
    }
}

fn townHall() void {
    const x: f32 = 557;
    const z: f32 = 72;
    const w: f32 = 19;
    const d: f32 = 9.4;
    const wall: u8 = 3;

    if (!houses.raise(.{ .x = x, .z = z, .q = 0, .w = w, .d = d, .floors = 2, .roof = .gable, .wall = wall, .shutter = 0, .place = 0, .seed = 0x7044 }, 0.1)) return;

    const ground = houses.lie(x, z, 0, w, d);
    const f = Frame{ .x = x, .z = z, .y = ground.high + 0.14 };
    const front = d / 2;
    const deep: f32 = 3.2;
    const foot = land.height(x + w / 2, z + front + deep) - f.y - 0.8;
    const tone = look.walls[wall];
    const half = w / 2 - 0.4;
    const bays = 5;
    const pitch = (half * 2 - 0.7) / @as(f32, bays);

    parts.owner += 1;
    f.put(.{ -half - 0.3, foot, front }, .{ half + 0.3, -0.02, front + deep + 0.3 }, .stone, look.slabs, .{});
    f.put(.{ -half - 0.3, kit.storey - 0.36, front }, .{ half + 0.3, kit.storey, front + deep + 0.15 }, .trim, look.trim, .{});
    f.put(.{ -half, kit.storey - 0.8, front + deep - 0.6 }, .{ half, kit.storey - 0.36, front + deep }, tone.mat, tone.color, .{});
    f.put(.{ -half, 0, front + deep - 0.5 }, .{ half, kit.storey, front + deep }, .dark, look.hollow, parts.distant);

    for (0..bays + 1) |i| {
        const at = -half + 0.35 + pitch * @as(f32, @floatFromInt(i));
        const z0 = front + deep - 0.65;

        f.put(.{ at - 0.35, 0, z0 }, .{ at + 0.35, kit.storey - 0.8, z0 + 0.65 }, tone.mat, tone.color, .{});
        f.put(.{ at - 0.45, 0, z0 - 0.08 }, .{ at + 0.45, 0.45, z0 + 0.75 }, .stone, look.plinth, .{ .solid = false });
        f.put(.{ at - 0.45, kit.storey - 1.05, z0 - 0.08 }, .{ at + 0.45, kit.storey - 0.8, z0 + 0.75 }, .trim, look.trim, .{ .solid = false });
        f.put(.{ at - 0.28, kit.storey, front + deep - 0.3 }, .{ at + 0.28, kit.storey + 1.05, front + deep + 0.1 }, tone.mat, tone.color, .{});

        if (i == bays) continue;

        f.put(.{ at + 0.28, kit.storey + 0.88, front + deep - 0.2 }, .{ at + pitch - 0.28, kit.storey + 1.02, front + deep }, .trim, look.trim, .{});

        for (0..6) |k| {
            const p = at + 0.28 + (pitch - 0.56) * (@as(f32, @floatFromInt(k)) + 0.5) / 6;

            f.put(.{ p - 0.06, kit.storey, front + deep - 0.16 }, .{ p + 0.06, kit.storey + 0.88, front + deep - 0.04 }, .trim, look.trim, parts.deco);
        }
    }

    const fall = -(land.height(x, z + front + deep + 2) - f.y);

    if (fall > 0.2) f.put(.{ -half, -fall - 0.2, front + deep + 0.3 }, .{ half, -0.02, front + deep + 0.3 + fall * 1.7 }, .stone, look.plinth, .{ .shape = .steps, .rise = .neg_z });

    const ridge = kit.storey * 2 + 1.9;

    parts.owner += 1;
    f.put(.{ -1.7, kit.storey * 2, -1.7 }, .{ 1.7, ridge + 1.3, 1.7 }, tone.mat, tone.color, .{});
    f.put(.{ -1.95, ridge + 1.3, -1.95 }, .{ 1.95, ridge + 1.55, 1.95 }, .trim, look.trim, .{});

    for ([_]f32{ -1, 1 }) |a| {
        for ([_]f32{ -1, 1 }) |c| f.put(.{ a * 1.3 - 0.22, ridge + 1.55, c * 1.3 - 0.22 }, .{ a * 1.3 + 0.22, ridge + 3.9, c * 1.3 + 0.22 }, tone.mat, tone.color, .{});
    }

    f.put(.{ -1.85, ridge + 3.9, -1.85 }, .{ 1.85, ridge + 4.2, 1.85 }, .trim, look.trim, .{});
    f.put(.{ -1.7, ridge + 4.2, 0 }, .{ 1.7, ridge + 5.1, 1.75 }, .tile, look.tiles[2], .{ .shape = .slope, .rise = .neg_z });
    f.put(.{ -1.7, ridge + 4.2, -1.75 }, .{ 1.7, ridge + 5.1, 0 }, .tile, look.tiles[2], .{ .shape = .slope, .rise = .pos_z });
    f.put(.{ -1.6, ridge + 1.5, -1.6 }, .{ 1.6, ridge + 4, 1.6 }, tone.mat, tone.color, parts.distant);
    f.drop(0, 0.05, front + 1.6, 0);
}

fn fishMarket(r: *Rng) void {
    const x: f32 = 716;
    const z: f32 = 140;
    const hx: f32 = 7;
    const hz: f32 = 14;
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };
    const eave: f32 = 4.1;
    const up: f32 = 2.7;

    houses.claim(x, z, 0, hx * 2 + 2, hz * 2 + 2);
    parts.owner += 1;
    f.put(.{ -hx, -0.6, -hz }, .{ hx, 0.16, hz }, .stone, look.slabs, .{});

    for ([_]f32{ -1, 1 }) |k| {
        for (0..6) |i| {
            const at = -hz + 0.6 + (hz * 2 - 1.2) * @as(f32, @floatFromInt(i)) / 5;

            f.put(.{ k * (hx - 0.6) - 0.24, 0.16, at - 0.24 }, .{ k * (hx - 0.6) + 0.24, 0.9, at + 0.24 }, .stone, look.plinth, .{});
            f.put(.{ k * (hx - 0.6) - 0.13, 0.9, at - 0.13 }, .{ k * (hx - 0.6) + 0.13, eave, at + 0.13 }, .wood, look.timber, .{});

            if (k > 0) {
                f.put(.{ -hx + 0.4, eave - 0.34, at - 0.1 }, .{ hx - 0.4, eave - 0.06, at + 0.1 }, .wood, look.timber, .{ .solid = false });
                f.put(.{ -0.1, eave, at - 0.1 }, .{ 0.1, eave + up - 0.5, at + 0.1 }, .wood, look.timber, .{ .solid = false, .fine = true });
            }
        }

        f.put(.{ k * (hx - 0.6) - 0.12, eave - 0.08, -hz + 0.2 }, .{ k * (hx - 0.6) + 0.12, eave + 0.2, hz - 0.2 }, .wood, look.timber, .{ .solid = false });
        f.put(.{ @min(0, k * (hx + 0.7)), eave - 0.1, -hz - 0.7 }, .{ @max(0, k * (hx + 0.7)), eave + up, hz + 0.7 }, .tile, look.tiles[2], .{ .shape = .slope, .rise = if (k > 0) .neg_x else .pos_x });
        f.put(.{ -hx + 0.6, eave, @min(k * hz, k * (hz - 0.2)) }, .{ hx - 0.6, eave + up * 0.9, @max(k * hz, k * (hz - 0.2)) }, .planks, look.timber, .{ .shape = .gable, .rise = .pos_x, .solid = false });
    }

    f.put(.{ -0.9, eave + up - 0.1, -hz + 2 }, .{ 0.9, eave + up + 0.75, hz - 2 }, .planks, look.timber, .{ .solid = false });
    f.put(.{ -1.4, eave + up + 0.75, -hz + 1.6 }, .{ 1.4, eave + up + 0.95, hz - 1.6 }, .corrugated, look.tin, .{});

    for ([_][2]f32{ .{ -3.3, -9.5 }, .{ 3.3, -9 }, .{ -3.2, -3.2 }, .{ 3.4, 2.6 }, .{ -3.4, 8.6 }, .{ 3.3, 9.4 } }) |c| {
        counter(.{ .x = f.x, .z = f.z, .y = f.y + 0.16 }, c[0], c[1], r);
    }

    f.drop(0, 0.2, -5.5, 1);
    f.drop(-0.4, 0.2, 5.5, 1);
}

fn counter(f: Frame, x: f32, z: f32, r: *Rng) void {
    f.put(.{ x - 0.6, 0, z - 1.5 }, .{ x + 0.6, 0.86, z + 1.5 }, .stone, look.plinth, .{});
    f.put(.{ x - 0.72, 0.86, z - 1.62 }, .{ x + 0.72, 0.96, z + 1.62 }, .trim, look.trim, .{ .solid = false });

    for (0..4) |i| {
        const at = z - 1.14 + @as(f32, @floatFromInt(i)) * 0.76;

        if (r.next() < 0.25) continue;

        f.put(.{ x - 0.5, 0.96, at - 0.32 }, .{ x + 0.5, 1.14, at + 0.32 }, .wood, look.crate, parts.deco);
        f.put(.{ x - 0.44, 1.14, at - 0.26 }, .{ x + 0.44, 1.18, at + 0.26 }, .sandbag, r.pick([3]f32, &look.wares), parts.deco);
    }
}

fn lighthouse() void {
    const x: f32 = 868;
    const z: f32 = 438;
    const under = houses.lie(x, z, 0, 9, 9);
    const f = Frame{ .x = x, .z = z, .y = under.high + 0.5 };
    const low = under.low - f.y - 1;
    const tone = look.walls[3];
    const levels = 5;
    const high: f32 = 4.2;

    houses.claim(x, z, 0, 12, 12);
    parts.owner += 1;
    f.put(.{ -4.4, low, -4.4 }, .{ 4.4, 0, 4.4 }, .stone, look.plinth, .{});
    f.put(.{ -1.2, low, 4.4 }, .{ 1.2, 0, 4.4 + @max(1, (f.y - land.height(x, z + 6)) * 1.7) }, .stone, look.plinth, .{ .shape = .steps, .rise = .neg_z });
    f.door(0, 0, 3.1);

    for (0..levels) |s| {
        const half = 3.1 - 0.28 * @as(f32, @floatFromInt(s));
        const y = high * @as(f32, @floatFromInt(s));
        const wall: f32 = 0.5;

        for (0..4) |side| {
            const along_x = side < 2;
            const out: f32 = if (side % 2 == 0) 1 else -1;
            const length = if (along_x) half * 2 else half * 2 - wall * 2;
            const gap: parts.Gap = if (s == 0 and side == 0) .{ .at = 0, .half = 0.75, .low = 0, .high = 2.5 } else .{ .at = 0, .half = 0.42, .low = 1.5, .high = 2.9 };
            const open = (s + side) % 2 == 0;
            const gaps: []const parts.Gap = if (open) &.{gap} else &.{};

            parts.wall(f, along_x, -length / 2, length / 2, out * (half - wall / 2), wall, y, y + high, gaps, tone.mat, tone.color);

            if (open) houses.hollow(f, along_x, out * half, out, y, gap);
            if (open and s > 0) houses.surround(f, along_x, out * half, out, y, gap);
        }

        f.put(.{ -half - 0.12, y + high - 0.2, -half - 0.12 }, .{ half + 0.12, y + high + 0.06, half + 0.12 }, .trim, look.trim, .{ .solid = false });
        f.put(.{ -half, y, -half }, .{ half, y + high, half }, tone.mat, tone.color, parts.distant);

        const inner = half - wall;
        const flip = s % 2 == 1;
        const wide: f32 = 1.05;
        const x0: f32 = if (flip) inner - wide else -inner;

        f.room(.{ -inner, y, -inner }, .{ inner, y + high - 0.2, inner });
        f.put(.{ x0, y, -inner + 0.1 }, .{ x0 + wide, y + high, inner - 0.1 }, .stone, look.plinth, .{ .shape = .steps, .rise = if (flip) .pos_z else .neg_z, .inside = true });
        f.put(.{ if (flip) -inner else -inner + wide, y + high - 0.18, -inner }, .{ if (flip) inner - wide else inner, y + high, inner }, .planks, look.timber, .{ .inside = true });

        if (s % 2 == 0) f.drop(if (flip) -0.6 else 0.6, y + 0.05, 0, 255);
    }

    const top = high * levels;
    const deck: f32 = 2.75;

    f.put(.{ -deck, top - 0.05, -deck }, .{ -1.55, top + 0.18, deck }, .trim, look.trim, .{});
    f.put(.{ -0.5, top - 0.05, -deck }, .{ deck, top + 0.18, deck }, .trim, look.trim, .{});
    f.put(.{ -1.55, top - 0.05, -deck }, .{ -0.5, top + 0.18, -1.55 }, .trim, look.trim, .{});

    for ([_]f32{ -1, 1 }) |k| {
        f.put(.{ -deck, top + 1.1, @min(k * deck, k * (deck - 0.08)) }, .{ deck, top + 1.18, @max(k * deck, k * (deck - 0.08)) }, .metal, look.iron, .{});
        f.put(.{ @min(k * deck, k * (deck - 0.08)), top + 1.1, -deck }, .{ @max(k * deck, k * (deck - 0.08)), top + 1.18, deck }, .metal, look.iron, .{});

        for (0..9) |i| {
            const at = -deck + 0.04 + (deck * 2 - 0.08) * @as(f32, @floatFromInt(i)) / 8;

            f.put(.{ at - 0.03, top + 0.18, @min(k * deck, k * (deck - 0.06)) }, .{ at + 0.03, top + 1.1, @max(k * deck, k * (deck - 0.06)) }, .metal, look.iron, parts.deco);
            f.put(.{ @min(k * deck, k * (deck - 0.06)), top + 0.18, at - 0.03 }, .{ @max(k * deck, k * (deck - 0.06)), top + 1.1, at + 0.03 }, .metal, look.iron, parts.deco);
        }

        for ([_]f32{ -1, 1 }) |a| f.put(.{ a * 1.1 + 0.35 - 0.09, top + 0.18, k * 1.1 - 0.09 }, .{ a * 1.1 + 0.35 + 0.09, top + 2.9, k * 1.1 + 0.09 }, .metal, look.iron, .{});
    }

    f.put(.{ 0.05, top + 0.18, -0.3 }, .{ 0.65, top + 1.2, 0.3 }, .metal, look.iron, .{});
    f.put(.{ -0.05, top + 1.2, -0.4 }, .{ 0.75, top + 2.2, 0.4 }, .trim, .{ 232, 226, 204 }, .{ .solid = false });
    f.put(.{ -1.1, top + 2.9, -1.45 }, .{ 1.8, top + 3.1, 1.45 }, .metal, look.crane, .{});
    f.put(.{ -1.0, top + 3.1, 0 }, .{ 1.7, top + 4.1, 1.35 }, .metal, look.crane, .{ .shape = .slope, .rise = .neg_z });
    f.put(.{ -1.0, top + 3.1, -1.35 }, .{ 1.7, top + 4.1, 0 }, .metal, look.crane, .{ .shape = .slope, .rise = .pos_z });
    f.put(.{ -1.0, top + 0.2, -1.2 }, .{ 1.7, top + 3, 1.2 }, .dark, look.iron, parts.distant);
}

fn marketSquare(r: *Rng) void {
    const terraces = 3;
    const deep = (square[2] - square[0]) / terraces;
    const z0 = square[1] + 1;
    const z1 = square[3] - 1;
    const mid = (z0 + z1) / 2;

    parts.owner += 1;

    for (0..terraces) |k| {
        const x0 = square[0] + deep * @as(f32, @floatFromInt(k));
        const x1 = x0 + deep;
        const f = Frame{ .x = 0, .z = 0, .y = level(x0, z0, z1) + 0.12 };
        const next = level(x1, z0, z1) + 0.12 - f.y;
        const foot = land.height(x1, mid) - f.y - 1.2;

        f.put(.{ x0, foot, z0 }, .{ x1, 0, z1 }, .paving, look.flags, .{});
        f.put(.{ x1 - 0.35, 0, z0 }, .{ x1, 0.48, mid - 4.5 }, .stone, look.plinth, .{});
        f.put(.{ x1 - 0.35, 0, mid + 4.5 }, .{ x1, 0.48, z1 }, .stone, look.plinth, .{});

        const drop = if (k + 1 == terraces) land.height(x1 + 2, mid) - f.y - 0.1 else next;

        f.put(.{ x1, drop, mid - 4.5 }, .{ x1 + 2.2, 0, mid + 4.5 }, .stone, look.slabs, .{ .shape = .steps, .rise = .neg_x });

        switch (k) {
            0 => {
                stall(f, x0 + 3.6, z0 + 4.5, r);
                stall(f, x0 + 3.6, z1 - 4.5, r);
                stall(f, x0 + 7.6, z0 + 9, r);
            },
            1 => well(f, x0 + 5.4, z0 + 5.2),
            else => {
                bench(f, x0 + 4, z0 + 3);
                bench(f, x0 + 4, z1 - 3);
                stall(f, x0 + 5, z1 - 8, r);
            },
        }
    }
}

pub fn terrace(k: usize) f32 {
    const deep = (square[2] - square[0]) / 3;

    return level(square[0] + deep * @as(f32, @floatFromInt(k)), square[1] + 1, square[3] - 1) + 0.12;
}

fn level(x: f32, z0: f32, z1: f32) f32 {
    return @max(land.height(x, z0), @max(land.height(x, z1), land.height(x, (z0 + z1) / 2)));
}

fn stall(f: Frame, x: f32, z: f32, r: *Rng) void {
    const cloth = r.pick([3]f32, &look.stalls);

    for ([_][2]f32{ .{ -1.3, -0.9 }, .{ 1.3, -0.9 }, .{ -1.3, 0.9 }, .{ 1.3, 0.9 } }) |c| {
        const tall: f32 = if (c[1] < 0) 2.75 else 2.2;

        f.put(.{ x + c[0] - 0.05, 0, z + c[1] - 0.05 }, .{ x + c[0] + 0.05, tall, z + c[1] + 0.05 }, .wood, look.timber, .{});
    }

    f.put(.{ x - 1.55, 2.15, z - 1.1 }, .{ x + 1.55, 2.85, z + 1.25 }, .canvas, cloth, .{ .shape = .slope, .rise = .neg_z, .solid = false });
    f.put(.{ x - 1.2, 0.8, z - 0.4 }, .{ x + 1.2, 0.88, z + 0.6 }, .planks, look.timber, .{});
    f.put(.{ x - 1.15, 0, z - 0.35 }, .{ x + 1.15, 0.8, z - 0.27 }, .planks, look.timber, .{ .fine = true });
    f.put(.{ x - 1.15, 0, z + 0.47 }, .{ x + 1.15, 0.8, z + 0.55 }, .planks, look.timber, .{ .fine = true });

    for (0..3) |i| {
        const cx = x - 0.8 + @as(f32, @floatFromInt(i)) * 0.8;
        const tint = r.pick([3]f32, &look.wares);

        f.put(.{ cx - 0.3, 0.88, z - 0.25 }, .{ cx + 0.3, 1.06, z + 0.4 }, .wood, look.crate, parts.deco);
        f.put(.{ cx - 0.25, 1.06, z - 0.2 }, .{ cx + 0.25, 1.12, z + 0.35 }, .sandbag, tint, parts.deco);
    }
}

fn well(f: Frame, x: f32, z: f32) void {
    for ([_]f32{ -1, 1 }) |k| {
        f.put(.{ x + k * 1.05 - 0.2, 0, z - 1.25 }, .{ x + k * 1.05 + 0.2, 0.9, z + 1.25 }, .stone, look.plinth, .{});
        f.put(.{ x - 0.85, 0, z + k * 1.05 - 0.2 }, .{ x + 0.85, 0.9, z + k * 1.05 + 0.2 }, .stone, look.plinth, .{});
        f.put(.{ x + k * 1.05 - 0.09, 0.9, z - 0.09 }, .{ x + k * 1.05 + 0.09, 2.6, z + 0.09 }, .wood, look.timber, .{});
    }

    f.put(.{ x - 0.85, 0, z - 0.85 }, .{ x + 0.85, 0.35, z + 0.85 }, .dark, look.iron, .{});
    f.put(.{ x - 1.05, 2.3, z - 0.06 }, .{ x + 1.05, 2.42, z + 0.06 }, .wood, look.timber, .{ .solid = false });
    f.put(.{ x - 1.5, 2.5, z }, .{ x + 1.5, 3.1, z + 1.1 }, .tile, look.tiles[0], .{ .shape = .slope, .rise = .neg_z, .solid = false });
    f.put(.{ x - 1.5, 2.5, z - 1.1 }, .{ x + 1.5, 3.1, z }, .tile, look.tiles[0], .{ .shape = .slope, .rise = .pos_z, .solid = false });
}

fn bench(f: Frame, x: f32, z: f32) void {
    f.put(.{ x - 1.1, 0, z - 0.25 }, .{ x + 1.1, 0.45, z + 0.25 }, .stone, look.plinth, .{});
}
