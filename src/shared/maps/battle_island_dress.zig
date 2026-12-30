const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_island_land.zig");
const look = @import("battle_island_look.zig");
const roads = @import("battle_island_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const plants = @import("battle_island_plants.zig");
const town = @import("battle_island_town.zig");
const scene = @import("battle_island_scene.zig");

const tr = api.terrain;
const half_pi = api.half_pi;
const hash = beds.hash;
const add = plants.add;
const hang = plants.hang;
const slope = plants.slope;

const Frame = parts.Frame;
const K = plants.K;

const Body = struct { x0: f32, z0: f32, x1: f32, z1: f32, top: f32 };
const Face = struct { x: f32, top: f32 };

var bodies: std.ArrayList(Body) = .empty;

fn survey() void {
    bodies.clearRetainingCapacity();
    full = .empty;

    for (parts.list.items) |p| {
        if (!p.far and !p.inside and p.shape != .gable) {
            const ground = land.height((p.min.x + p.max.x) / 2, (p.min.z + p.max.z) / 2);

            if (p.max.y > ground + 0.15 and p.min.y < ground + 2.2) fill(p.min.x, p.min.z, p.max.x, p.max.z);
        }

        if (!p.far or p.shape != .box or p.max.y - p.min.y < 2.8) continue;
        if (@min(p.max.x - p.min.x, p.max.z - p.min.z) < 5) continue;

        bodies.append(std.heap.page_allocator, .{ .x0 = p.min.x, .z0 = p.min.z, .x1 = p.max.x, .z1 = p.max.z, .top = p.max.y }) catch return;
    }

    for (parts.doors.items) |d| fill(d.pos.x - 1.2, d.pos.z - 1.2, d.pos.x + 1.2, d.pos.z + 1.2);
    for (plants.placed()) |q| fill(q.pos.x - 0.35, q.pos.z - 0.35, q.pos.x + 0.35, q.pos.z + 0.35);
}

fn faceFrom(x: f32, z: f32, dir: f32, half: f32) ?Face {
    var best: ?Face = null;
    var gap: f32 = 5.4;

    for (bodies.items) |b| {
        if (z - half < b.z0 or z + half > b.z1) continue;

        const at = if (dir > 0) b.x0 else b.x1;
        const off = (at - x) * dir;

        if (off < 0 or off > gap) continue;

        gap = off;
        best = .{ .x = at, .top = b.top };
    }

    return best;
}

const west_edge: f32 = 480;
const north_edge: f32 = -110;
const wide_n = 1200;
const deep_n = 1360;
const fine_px: f32 = 4;

var full: std.bit_set.ArrayBitSet(usize, wide_n * deep_n) = .empty;

fn slot(v: f32, edge: f32, n: usize) usize {
    return @intFromFloat(std.math.clamp((v - edge) * fine_px, 0, @as(f32, @floatFromInt(n - 1))));
}

fn fill(x0: f32, z0: f32, x1: f32, z1: f32) void {
    if (x1 < west_edge or z1 < north_edge or x0 > west_edge + wide_n / fine_px or z0 > north_edge + deep_n / fine_px) return;

    for (slot(z0, north_edge, deep_n)..slot(z1, north_edge, deep_n) + 1) |iz| {
        full.setRangeValue(.{ .start = iz * wide_n + slot(x0, west_edge, wide_n), .end = iz * wide_n + slot(x1, west_edge, wide_n) + 1 }, true);
    }
}

fn filled(x: f32, z: f32, r: f32) bool {
    for (slot(z - r, north_edge, deep_n)..slot(z + r, north_edge, deep_n) + 1) |iz| {
        for (slot(x - r, west_edge, wide_n)..slot(x + r, west_edge, wide_n) + 1) |ix| {
            if (full.isSet(iz * wide_n + ix)) return true;
        }
    }

    return false;
}

fn stand(kind: K, x: f32, z: f32, yaw: f32, scale: f32, sink: f32, foot: f32) void {
    add(kind, x, z, yaw, scale, sink, foot);
    fill(x - foot, z - foot, x + foot, z + foot);
}

fn clear(x: f32, z: f32, r: f32) bool {
    return !filled(x, z, r) and slope(x, z) < 0.4 and roads.distance(x, z) > roads.half_width + 0.6 + r;
}

const pots = [_]K{ .potted, .pot, .geranium, .basil, .jar, .geranium, .potted, .pot };
const small = [_]K{ .potted, .pot, .geranium, .basil, .jar, .geranium, .barrel, .sack, .barrel, .geranium };
const stock = [_]K{ .crates, .barrel, .sack, .barrel, .sack, .crates };

fn cafe(x: f32, z: f32, y: f32, turn: f32, shade: bool) void {
    hang(.kafe, x, y, z, turn, 1.05);

    for ([_]f32{ 0.4, 2.5, 4.4 }, 0..) |a, i| {
        const lean = turn + a;

        if (i == 2 and hash(@intFromFloat(x), @intFromFloat(z), 241) < 0.5) continue;

        hang(.chair, x + @sin(lean) * 0.72, y, z + @cos(lean) * 0.72, lean + std.math.pi, 1.0);
    }

    if (shade) hang(.parasol, x + 0.5, y, z - 0.42, turn, 1.0);

    beds.mark(x - 0.9, z - 0.9, x + 0.9, z + 0.9);
    fill(x - 1, z - 1, x + 1, z + 1);
}

fn streets() void {
    for (0..town.street_pairs) |pair| {
        for ([_]f32{ -1, 1 }, 0..) |dir, side| {
            const lane: i32 = @intCast(pair * 2 + side);
            var z = town.street_ends[0] + 2.4;
            var i: i32 = 0;

            while (z < town.street_ends[1] - 2) : ({
                z += 1.3;
                i += 1;
            }) {
                const middle = town.alongStreet(pair, z, 8);
                const face = faceFrom(middle, z, dir, 0.5) orelse continue;
                const front = face.x - dir * 0.62;
                const pick = hash(i, lane, 201);
                const yaw = -dir * half_pi;

                const roomy = clear(front, z - 0.9, 0.1) and clear(front, z, 0.2) and clear(front, z + 0.9, 0.1);

                if (!roomy) {
                    if (pick < 0.45 and clear(front, z, 0.22)) stand(small[@intFromFloat(hash(i, lane, 206) * 9.99)], front + dir * 0.08, z, hash(i, lane, 207) * 6.28, 0.85 + 0.35 * hash(i, lane, 208), 0.03, 0.2);

                    continue;
                }

                if (pick < 0.20) {
                    for ([_]f32{ -0.95, -0.1, 0.8 }, 0..) |o, k| {
                        const n = i * 4 + @as(i32, @intCast(k));

                        if (hash(n, lane, 202) < 0.22) continue;

                        const kind = pots[@intFromFloat(hash(n, lane, 203) * 7.99)];

                        stand(kind, front + dir * 0.08, z + o, hash(n, lane, 204) * 6.28, 0.85 + 0.35 * hash(n, lane, 205), 0.03, 0.2);
                    }
                } else if (pick < 0.34) {
                    stand(.crates, front - dir * 0.1, z - 0.5, half_pi + (hash(i, lane, 209) - 0.5) * 0.3, 1, 0.03, 0.4);
                    stand(stock[@intFromFloat(hash(i, lane, 210) * 5.99)], front, z + 1.15, hash(i, lane, 211) * 6.28, 1, 0.03, 0.3);
                } else if (pick < 0.44) {
                    stand(.bench, front, z, yaw, 0.95, 0.03, 0.6);
                    stand(.potted, front + dir * 0.05, z + 1.45, 0, 1, 0.03, 0.3);
                } else if (pick < 0.51) {
                    stand(.barrow, front - dir * 0.15, z, hash(i, lane, 212) * 0.8, 1, 0.02, 0.5);
                    stand(.sack, front + dir * 0.1, z + 1.0, hash(i, lane, 213) * 6.28, 1, 0.03, 0.2);
                } else if (pick < 0.70) {
                    stand(.bougain, face.x - dir * 0.2, z, yaw, 0.72 + 0.3 * hash(i, lane, 214), 0.06, 0.4);
                } else if (pick < 0.80) {
                    const x = front - dir * 0.75;

                    if (clear(x, z, 0.6)) cafe(x, z, land.height(x, z), hash(i, lane, 215) * 3, hash(i, lane, 216) < 0.6);
                }
            }

            z = town.street_ends[0] + 6 + @as(f32, @floatFromInt(side)) * 11;

            while (z < town.street_ends[1] - 2) : (z += 22) {
                const middle = town.alongStreet(pair, z, 8);

                for ([_]f32{ 0, 1.5, -1.5, 3, -3 }) |o| {
                    const face = faceFrom(middle, z + o, dir, 0.3) orelse continue;
                    const x = face.x - dir * 0.55;

                    if (!clear(x, z + o, 0.15)) continue;

                    stand(.lamp, x, z + o, if (dir > 0) half_pi else -half_pi, 1.18, 0.04, 0.4);

                    break;
                }
            }
        }

        washing(pair);
    }
}

fn washing(pair: usize) void {
    const line: i32 = @intCast(pair);
    var z = town.street_ends[0] + 5;
    var i: i32 = 0;

    while (z < town.street_ends[1] - 3) : ({
        z += 9.5;
        i += 1;
    }) {
        if (hash(i, line, 221) > 0.62) continue;

        const middle = town.alongStreet(pair, z, 8);
        const west = faceFrom(middle, z, -1, 0.5) orelse continue;
        const east = faceFrom(middle, z, 1, 0.5) orelse continue;
        const y = land.height(middle, z) + 3.6 + 0.7 * hash(i, line, 222);

        if (@min(west.top, east.top) < y + 1.25 or east.x - west.x < 4.2) continue;

        const f = Frame{ .x = 0, .z = 0, .y = 0 };
        const spare = (east.x - west.x - 4.1) / 2;

        parts.owner += 1;
        f.put(.{ west.x - 0.05, y + 1.14, z - 0.014 }, .{ east.x + 0.05, y + 1.17, z + 0.014 }, .dark, look.iron, parts.deco);
        hang(.laundry, (east.x + west.x) / 2 + (hash(i, line, 223) * 2 - 1) * spare * 0.8, y, z, 0, 1);
    }
}

fn square() void {
    const z0 = town.square[1] + 1;
    const z1 = town.square[3] - 1;
    const deep = (town.square[2] - town.square[0]) / 3;

    for (0..3) |k| {
        const x0 = town.square[0] + deep * @as(f32, @floatFromInt(k));
        const y = town.terrace(k);
        const f = Frame{ .x = 0, .z = 0, .y = y };

        parts.owner += 1;

        switch (k) {
            0 => {
                cafe(x0 + 8.0, z1 - 3.6, y, 0.4, true);
                cafe(x0 + 8.2, z1 - 6.8, y, 1.9, false);
                hang(.crates, x0 + 1.6, y, z0 + 8.6, 1.4, 1);
                hang(.sack, x0 + 1.4, y, z0 + 10.1, 0.4, 1);
                hang(.sack, x0 + 2.0, y, z0 + 10.4, 2.1, 1);
                hang(.barrel, x0 + 1.4, y, z1 - 7.6, 0, 1);
                hang(.barrow, x0 + 6.4, y, z0 + 2.4, 0.9, 1);
            },
            1 => {
                cafe(x0 + 3.0, z1 - 3.4, y, 0.2, true);
                cafe(x0 + 6.8, z1 - 4.6, y, 1.2, true);
                cafe(x0 + 3.2, z1 - 7.4, y, 2.2, true);
                bed(f, x0 + 7.6, z0 + 2.4, .lemon);
                hang(.pot, x0 + 1.2, y, z0 + 1.2, 0, 1.1);
                hang(.jar, x0 + 2.2, y, z0 + 1.1, 1, 1.1);
            },
            else => {
                bed(f, x0 + 7.4, z0 + 6.6, .olive);
                bed(f, x0 + 7.4, z1 - 3.6, .palm);
                hang(.bench, x0 + 1.2, y, z0 + 6.4, half_pi, 1);
                hang(.crates, x0 + 7.4, y, z1 - 8.4, 0.2, 1);
                hang(.sack, x0 + 3.0, y, z1 - 6.6, 1.1, 1);
            },
        }

        for ([_][2]f32{ .{ x0 + 0.8, z0 + 0.6 }, .{ x0 + 0.8, z1 - 0.6 }, .{ x0 + deep - 1.1, z0 + 0.6 }, .{ x0 + deep - 1.1, z1 - 0.6 } }, 0..) |p, i| {
            hang(if (i % 2 == 0) .potted else .geranium, p[0], y, p[1], @floatFromInt(i), 1.15);
        }

        hang(.lamp, x0 + deep - 0.9, y, if (k % 2 == 0) z0 + 7.4 else z1 - 7.4, half_pi, 1.2);
    }
}

fn bed(f: Frame, x: f32, z: f32, tree: K) void {
    for ([_]f32{ -1, 1 }) |k| {
        f.put(.{ x - 1.2, 0, z + k * 1.05 - 0.15 }, .{ x + 1.2, 0.46, z + k * 1.05 + 0.15 }, .stone, look.plinth, .{});
        f.put(.{ x + k * 1.05 - 0.15, 0, z - 0.9 }, .{ x + k * 1.05 + 0.15, 0.46, z + 0.9 }, .stone, look.plinth, .{});
    }

    f.put(.{ x - 0.9, 0, z - 0.9 }, .{ x + 0.9, 0.34, z + 0.9 }, .sandbag, look.earth, .{});
    hang(tree, x, f.y + 0.28, z, x * 3, if (tree == .palm) 0.85 else 1.0);
    hang(.geranium, x + 0.6, f.y + 0.3, z - 0.5, 0, 1);
    hang(.basil, x - 0.55, f.y + 0.3, z + 0.5, 1, 1);
}

fn length(kind: K, x: f32, z: f32, yaw: f32, half: f32, sink: f32) void {
    add(kind, x, z, yaw, 1, sink, 0.6);

    const far: f32 = if (half > 1.6) 0.84 else 0.55;

    for ([_]f32{ -far, -0.45, 0.45, far }) |t| {
        const px = x + @cos(yaw) * half * t;
        const pz = z - @sin(yaw) * half * t;

        beds.mark(px - 0.3, pz - 0.3, px + 0.3, pz + 0.3);
    }
}

fn run(kind: K, x0: f32, z0: f32, x1: f32, z1: f32, pace: f32, gaps: f32, salt: u32) void {
    const long = std.math.hypot(x1 - x0, z1 - z0);
    const n: i32 = @intFromFloat(@floor(long / pace));
    const ux = (x1 - x0) / long;
    const uz = (z1 - z0) / long;
    var i: i32 = 0;

    while (i < n) : (i += 1) {
        if (hash(@divFloor(i, 6), n, salt) < gaps) continue;

        const t = (@as(f32, @floatFromInt(i)) + 0.5) * pace;
        const x = x0 + ux * t;
        const z = z0 + uz * t;
        const rise = @abs(land.height(x + ux * 2, z + uz * 2) - land.height(x - ux * 2, z - uz * 2));

        if (land.height(x, z) < 1.5 or rise > 0.9 or beds.taken(x, z, 0.4) or roads.distance(x, z) < roads.half_width + 1.6) continue;

        length(kind, x, z, std.math.atan2(-uz, ux), pace / 2, 0.06 + rise * 0.5);
    }
}

pub fn apron() void {
    const spots = [_]struct { K, f32, f32, f32 }{
        .{ .lights, -596, 424, 1.2 },   .{ .lights, -468, 476, 3.1 },   .{ .lights, -360, 476, 3.1 }, .{ .lights, -214, 440, -1.4 },
        .{ .skip, -592, 446, 1.57 },    .{ .skip, -244, 494, 0.1 },     .{ .blocks, -330, 494, 0 },   .{ .blocks, -334.9, 494, 0 },
        .{ .blocks, -339.8, 494.2, 0 }, .{ .blocks, -596, 508, 0 },     .{ .blocks, -591, 508.2, 0 }, .{ .blocks, -248, 420, 1.57 },
        .{ .drums, -352, 424, 0.6 },    .{ .drums, -349.4, 425.4, 0 },  .{ .pallet, -346, 423, 0.3 }, .{ .pallet, -343.8, 424.6, 1.2 },
        .{ .ibc, -356, 425, 0.1 },      .{ .ibc, -357.6, 424.8, 0 },    .{ .spool, -362, 422, 0.7 },  .{ .crates, -340, 426, 0.4 },
        .{ .timber, -368, 426, 0.2 },   .{ .crates, -520, 470, 0.4 },   .{ .drums, -517, 471.6, 1 },  .{ .pallet, -522.6, 471, 0.8 },
        .{ .crates, -430, 470, 1.2 },   .{ .pallet, -427.6, 471, 0.2 }, .{ .genset, -556, 474, 0 },   .{ .ibc, -552, 474, 0 },
        .{ .spool, -254, 456, 0.3 },    .{ .timber, -256, 480, 1.4 },   .{ .drums, -258, 441, 0.4 },  .{ .crates, -262, 442, 1.0 },
        .{ .sandbags, -380, 486, 0 },   .{ .sandbags, -384.4, 486, 0 }, .{ .sandbags, -478, 486, 0 }, .{ .sandbags, -482.4, 486, 0 },
        .{ .pipes, -604, 470, 1.57 },   .{ .pipes, -330, 420, 0.1 },    .{ .barrel, -300, 470, 0 },   .{ .barrel, -299, 470.8, 0 },
        .{ .bench, -286, 494, 0 },      .{ .bench, -291, 474, 0 },      .{ .crates, -276, 470, 0.7 }, .{ .drums, -480, 434, 0.2 },
        .{ .tank, -326, 428, 0 },       .{ .tank, -322.4, 428, 0 },     .{ .tank, -318.8, 428, 0 },   .{ .tank, -526, 422, 1.57 },
        .{ .barrier, -330, 432, 1.57 }, .{ .barrier, -315, 432, 1.57 }, .{ .barrier, -324, 435, 0 },  .{ .barrier, -319.8, 435, 0 },
        .{ .barrier, -400, 429, 0 },    .{ .barrier, -395.8, 429, 0 },  .{ .pallet, -418, 432, 0.4 }, .{ .crates, -415.6, 431, 1.1 },
        .{ .genset, -462, 446, 1.57 },  .{ .spool, -466, 432, 0.4 },    .{ .ibc, -506, 432, 0 },      .{ .ibc, -507.6, 432.2, 0.1 },
    };

    for (spots) |s| {
        if (beds.taken(s[1], s[2], 0.5) or roads.distance(s[1], s[2]) < roads.half_width + 1.4) continue;

        add(s[0], s[1], s[2], s[3], 1, 0.02, 1);
    }
}

fn cones() void {
    for ([_]f32{ -540, -495, -450, -405 }) |x| {
        for ([_][2]f32{ .{ -9, 463 }, .{ 9, 463 }, .{ -9, 441 }, .{ 9, 441 } }) |o| {
            if (!beds.taken(x + o[0], o[1], 0.2)) add(.cone, x + o[0], o[1], x, 1, 0, 0.2);
        }
    }

    for (0..9) |i| add(.cone, -330 + 1.9 * @as(f32, @floatFromInt(i)), 438.4, 0.4, 1, 0, 0.2);
}

fn windsock(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    parts.owner += 1;
    f.put(.{ -0.5, -0.3, -0.5 }, .{ 0.5, 0.25, 0.5 }, .concrete, look.footing, .{});
    f.put(.{ -0.07, 0.25, -0.07 }, .{ 0.07, 6.6, 0.07 }, .metal, look.trim, .{ .solid = false });

    for (0..5) |i| {
        const k: f32 = @floatFromInt(i);
        const r = 0.42 - 0.055 * k;
        const drop = 0.07 * k * k;

        f.put(.{ 0.1 + k * 0.62, 6.15 - r - drop, -r }, .{ 0.72 + k * 0.62, 6.15 + r - drop, r }, .canvas, if (i % 2 == 0) look.hazard else look.trim, .{ .solid = false });
    }
}

fn airfield() void {
    cones();
    windsock(-404, 520);
    windsock(-690, 520);
    run(.mesh, -480, 393, -210, 393, 4, 0.05, 251);
    run(.mesh, -210, 396, -210, 536, 4, 0.1, 252);
    run(.mesh, -604, 394, -604, 540, 4, 0.1, 253);
    run(.mesh, -800, 634, -340, 634, 4, 0.12, 254);

    parts.owner += 1;

    for (0..16) |i| {
        const x = -830 + 52 * @as(f32, @floatFromInt(i));

        for ([_]f32{ -26, 26 }) |o| marker(x, 560 + o);
    }

    for (0..13) |i| marker(-560 + 24 * @as(f32, @floatFromInt(i)), 526);
}

fn marker(x: f32, z: f32) void {
    const f = Frame{ .x = x, .z = z, .y = land.height(x, z) };

    f.put(.{ -0.16, -0.2, -0.16 }, .{ 0.16, 0.1, 0.16 }, .concrete, look.footing, parts.deco);
    f.put(.{ -0.07, 0.1, -0.07 }, .{ 0.07, 0.4, 0.07 }, .trim, look.hazard, parts.deco);
}

fn roadsides() void {
    for (roads.roads, 0..) |*road, which| {
        const path = road.points();
        const salt: u32 = 300 + @as(u32, @intCast(which)) * 8;

        for ([_]f32{ -1, 1 }, 0..) |side, s| {
            var owed: f32 = 0;
            var walked: f32 = 0;

            for (path[0 .. path.len - 1], path[1..]) |a, b| {
                const dx = b.x - a.x;
                const dz = b.z - a.z;
                const long = @sqrt(dx * dx + dz * dz);

                walked += long;

                if (hash(@intFromFloat(@floor(walked / 46)), @intCast(s), salt) > 0.55) continue;

                owed += long;

                while (owed >= 7.5) {
                    owed -= 7.5;

                    const n: i32 = @intFromFloat(walked * 4);
                    const t = 1 - owed / long;
                    const off = roads.half_width + 4.6 + 8 * hash(n, 7, salt);
                    const x = a.x + dx * t - dz / long * side * off;
                    const z = a.z + dz * t + dx / long * side * off;

                    if (hash(n, 9, salt) < 0.35 or town.verge(x, z) > 0.1 or land.airside(x, z) > 0.4 or land.paved(x, z) > 0 or land.height(x, z) < 2) continue;
                    if (scene.kept(x, z) or roads.distance(x, z) < roads.half_width + 4.1 or beds.taken(x, z, 1.2)) continue;

                    const wooded = land.jungle(x, z) > 0.4;
                    const size = hash(n, 5, salt);
                    const pick = hash(n, 11, salt);
                    const kind: K = if (wooded or pick < 0.45) .oak else if (pick < 0.72) .palm else if (pick < 0.86) .olive else .leafy;

                    add(kind, x, z, hash(n, 3, salt) * 6.28, 0.75 + 0.85 * size, 0.12, if (kind == .leafy) 0 else 1);
                }
            }
        }
    }
}

fn follow(which: []const u8, z0: f32, z1: f32, x0: f32, x1: f32, side: f32, off: f32, pace: f32, comptime set: fn (f32, f32, f32, i32) void) void {
    for (roads.roads) |*road| {
        if (!std.mem.eql(u8, road.name, which)) continue;

        const path = road.points();
        var owed: f32 = 0;
        var n: i32 = 0;

        for (path[0 .. path.len - 1], path[1..]) |a, b| {
            const dx = b.x - a.x;
            const dz = b.z - a.z;
            const long = @sqrt(dx * dx + dz * dz);

            owed += long;

            while (owed >= pace) {
                owed -= pace;
                n += 1;

                const t = 1 - owed / long;
                const x = a.x + dx * t - dz / long * side * off;
                const z = a.z + dz * t + dx / long * side * off;

                if (x < x0 or x > x1 or z < z0 or z > z1) continue;

                set(x, z, std.math.atan2(-dz, dx), n);
            }
        }
    }
}

fn stake(x: f32, z: f32, yaw: f32, n: i32) void {
    if (hash(n, 3, 331) < 0.42) return;

    add(.rail, x, z, yaw + 0.12 * (hash(n, 5, 331) - 0.5), 0.5, 0.05 + 0.1 * hash(n, 7, 331), 0.5);
}

fn drywall(x: f32, z: f32, yaw: f32, n: i32) void {
    if (hash(n, 3, 332) < 0.12) return;

    add(.wall, x, z, yaw, 0.94, 0.16, 1.2);
}

fn dash(x: f32, z: f32, yaw: f32, _: i32) void {
    add(.edging, x, z, yaw, 1, 0, 0);
}

fn trims() void {
    follow("East road", -490, -350, 560, 740, 1, roads.half_width + 2.6, 1.3, stake);
    follow("East road", -520, -492, 560, 740, 1, roads.half_width + 2.8, 3.7, drywall);

    for ([_]f32{ -1, 1 }) |side| follow("North road", -760, -600, 230, 500, side, roads.half_width - 0.3, 0.7, dash);
}

fn strand() void {
    const pace: f32 = 5.4;
    const n: i32 = @intFromFloat(1080 / pace);
    var iz = -n;

    while (iz <= n) : (iz += 1) {
        var ix = -n;

        while (ix <= n) : (ix += 1) {
            const x = (@as(f32, @floatFromInt(ix)) + hash(ix, iz, 291)) * pace;
            const z = (@as(f32, @floatFromInt(iz)) + hash(ix, iz, 292)) * pace;
            const h = land.height(x, z);

            if (h < 2.4 or h > 7 or land.shoreward(x, z) > 66 or roads.distance(x, z) < roads.half_width + 1.5) continue;

            const patch = tr.fbm(x * 0.0243 - z * 0.0139 - 9, z * 0.0243 + x * 0.0139 + 41) - 0.47;
            const fine = tr.fbm(x * 0.0508 + z * 0.0366 + 5, z * 0.0508 - x * 0.0366 + 2) - 0.47;
            const clump = tr.fbm(x * 0.19 + 4, z * 0.23 - 9) - 0.47;

            if (@abs(h - land.sea_level + patch * 3 + fine * 1.4 + clump * 1.6 - 5.1) > 0.55 or slope(x, z) > 0.4) continue;
            if (hash(ix, iz, 293) > 0.75 or land.airside(x, z) > 0.2 or land.paved(x, z) > 0 or beds.taken(x, z, 0.4)) continue;

            const pick = hash(ix, iz, 294);
            const size = hash(ix, iz, 295);
            const yaw = hash(ix, iz, 296) * 6.28;

            if (pick < 0.3) add(.leafy, x, z, yaw, 0.28 + 0.34 * size, 0.05, 0) else if (pick < 0.55) add(.shrub, x, z, yaw, 0.5 + 0.4 * size, 0.05, 0) else add(.shells, x, z, yaw, 0.8 + 0.5 * size, 0.02, 0);
        }
    }
}

fn shore() void {
    const pace: f32 = 6.2;
    const n: i32 = @intFromFloat(1080 / pace);
    var iz = -n;

    while (iz <= n) : (iz += 1) {
        var ix = -n;

        while (ix <= n) : (ix += 1) {
            const x = (@as(f32, @floatFromInt(ix)) + hash(ix, iz, 271)) * pace;
            const z = (@as(f32, @floatFromInt(iz)) + hash(ix, iz, 272)) * pace;
            const h = land.height(x, z);

            const rough = if (h > -1.8 and h < 6.5) scene.rocky(x, z) else 0;

            if (h < -1.8 or h > 3.4 + 3 * rough) continue;
            if (x > 650 and z > 10 and z < 330) continue;

            const reef = tr.smooth(0.50, 0.64, tr.fbm(x * 0.019 + 3, z * 0.019 + 55));
            const want = reef * 0.42 + land.cliff(x, z) * (0.42 + reef * 0.3) + rough;

            if (hash(ix, iz, 273) > want or beds.taken(x, z, 1.5) or roads.distance(x, z) < roads.half_width + 4) continue;

            const pick = hash(ix, iz, 274);
            const size = hash(ix, iz, 275);
            const yaw = hash(ix, iz, 276) * 6.28;
            const sheer = @max(land.cliff(x, z), rough);

            if (sheer > 0.35 and h > -1.2 and h < 3 + 3.5 * rough and pick < 0.72) {
                const gx = land.height(x + 2, z) - land.height(x - 2, z);
                const gz = land.height(x, z + 2) - land.height(x, z - 2);
                const along = std.math.atan2(-gx, -gz) + (size - 0.5) * 0.5;

                add(if (pick < 0.42) .ledge else .shelfrock, x, z, along, 0.8 + 0.6 * size, 0.35 + 0.1 * @sqrt(gx * gx + gz * gz), if (pick < 0.42) 2.4 else 1.6);

                continue;
            }

            if (pick < 0.34) {
                add(.crag, x, z, yaw, 1.5 + 2.1 * size * size, 0.45, 2);
                add(.rock, x + @cos(yaw) * (2.4 + size * 2), z + @sin(yaw) * (2.4 + size * 2), yaw * 1.7, 0.7 + 0.5 * size, 0.25, 0.6);
            } else if (pick < 0.68) add(.rock, x, z, yaw, 0.7 + 1.1 * size, 0.2, 1) else if (pick < 0.94) add(.boulder, x, z, yaw, 0.55 + 0.75 * size, 0.2, 1.4) else add(.outcrop, x, z, yaw, 0.6 + 0.4 * size, 0.6, 1.4);
        }
    }
}

fn hayfields() void {
    for (look.plots, 0..) |p, i| {
        if (p.crop != .stubble) continue;

        const nx: i32 = @intFromFloat(p.hx * 2 / 13);
        const nz: i32 = @intFromFloat(p.hz * 2 / 13);
        const salt: u32 = 281 + @as(u32, @intCast(i));
        var iz: i32 = 0;

        while (iz < nz) : (iz += 1) {
            var ix: i32 = 0;

            while (ix < nx) : (ix += 1) {
                if (hash(ix, iz, salt) > 0.34) continue;

                const x = p.x - p.hx + 7 + 13 * @as(f32, @floatFromInt(ix)) + hash(ix, iz, salt + 20) * 5;
                const z = p.z - p.hz + 7 + 13 * @as(f32, @floatFromInt(iz)) + hash(ix, iz, salt + 40) * 5;

                if (!plants.open(x, z, 1.4)) continue;

                add(if (hash(ix, iz, salt + 60) < 0.55) .haystack else .hay, x, z, hash(ix, iz, salt + 80) * 6.28, 1.05 + 0.3 * hash(ix, iz, salt + 100), 0.05, 1.2);
            }
        }
    }
}

pub fn streetsAndSquare(spare: []const [3]f32) void {
    survey();
    for (spare) |s| fill(s[0] - s[2], s[1] - s[2], s[0] + s[2], s[1] + s[2]);
    streets();
    square();
}

fn frontages() void {
    for (roads.roads, 0..) |*road, which| {
        if (!road.paved) continue;

        const path = road.points();
        const salt: u32 = 400 + @as(u32, @intCast(which)) * 4;

        for ([_]f32{ -1, 1 }, 0..) |side, s| {
            var owed: f32 = 0;
            var n: i32 = 0;

            for (path[0 .. path.len - 1], path[1..]) |a, b| {
                const dx = b.x - a.x;
                const dz = b.z - a.z;
                const long = @sqrt(dx * dx + dz * dz);

                owed += long;

                while (owed >= 3.9) {
                    owed -= 3.9;
                    n += 1;

                    const t = 1 - owed / long;
                    const off = roads.half_width + 3.1;
                    const x = a.x + dx * t - dz / long * side * off;
                    const z = a.z + dz * t + dx / long * side * off;

                    if (hash(@divFloor(n, 3), @intCast(s), salt) < 0.2 or @mod(n, 7) == 3) continue;
                    if (town.verge(x, z) < 0.1 or town.paving(x, z, 0) > 0.02 or land.paved(x, z) > 0) continue;
                    if (roads.distance(x, z) < off - 0.4 or beds.taken(x, z, 0.8)) continue;

                    const rise = @abs(land.height(x + dx / long * 2, z + dz / long * 2) - land.height(x - dx / long * 2, z - dz / long * 2));

                    if (rise > 0.7) continue;

                    length(.wall, x, z, std.math.atan2(-dz, dx), 1.95, 0.1 + rise * 0.5);
                }
            }
        }
    }
}

pub fn outside() void {
    airfield();
    frontages();
    roadsides();
    hayfields();
    shore();
    strand();
    trims();
}
