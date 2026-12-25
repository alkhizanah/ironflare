const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const land = @import("battle_volcano_land.zig");
const roads = @import("battle_volcano_roads.zig");
const town = @import("battle_volcano_town.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");

const tr = api.terrain;

pub const K = enum { oak, pine, cypress, olive, palm, bush, shrub, rbush, rock, crag, boulder, barrel, crates, drums, pallet, spool, ibc, timber, pipes, sandbags, genset, columns_a, columns_b, steps, stack_a, stack_b, crust_a, crust_b, dome, pipe_run, pipe_gate, pipe_turn, separators, silencer, cooling, well, cableway };
const kit = api.Kit(K);

pub const trees = [_]maps.Tree{
    .{ .prop = kit.of(.oak), .crown = .{ .u = 0.25, .v = 0.29, .w = 0.21, .h = 0.26, .reach = 3.5, .base = 0.6, .top = 7.2 } },
    .{ .prop = kit.of(.pine), .crown = .{ .u = 0.25, .v = 0.19, .w = 0.17, .h = 0.13, .reach = 3.5, .base = 4.4, .top = 7.0 } },
    .{ .prop = kit.of(.cypress), .form = .slim, .crown = .{ .u = 0.25, .v = 0.40, .w = 0.17, .h = 0.34, .reach = 0.95, .base = 1.2, .top = 8.0 } },
    .{ .prop = kit.of(.olive), .crown = .{ .u = 0.25, .v = 0.33, .w = 0.18, .h = 0.26, .reach = 2.5, .base = 1.7, .top = 4.2 } },
    .{ .prop = kit.of(.palm), .form = .palm, .crown = .{ .reach = 3, .base = 5.6, .top = 8.8 } },
};

pub const table = [_]api.Info{
    .{ .file = "forest/oak.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.457, 0.000, -2.239 }, .max = .{ 2.457, 6.638, 2.239 } },
    .{ .file = "islands/pine.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -3.670, 0.000, -3.224 }, .max = .{ 3.670, 6.975, 3.224 } },
    .{ .file = "islands/cypress.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -0.667, 0.000, -0.670 }, .max = .{ 0.667, 8.000, 0.670 } },
    .{ .file = "islands/olive.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.962, 0.000, -1.854 }, .max = .{ 2.962, 4.248, 1.854 } },
    .{ .file = "battle/palm.glb", .scale = 1.00, .collide = .trunk, .group = .tree, .foliage = false, .min = .{ -2.400, 0.000, -2.600 }, .max = .{ 3.750, 8.850, 2.600 } },
    .{ .file = "forest/bush.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.611, 0.000, -1.036 }, .max = .{ 1.611, 1.358, 1.036 } },
    .{ .file = "islands/shrub.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.659, 0.000, -0.653 }, .max = .{ 0.659, 1.349, 0.653 } },
    .{ .file = "islands/rbush.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.204, 0.000, -0.823 }, .max = .{ 1.204, 1.189, 0.823 } },
    .{ .file = "islands/rock.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -1.202, 0.000, -0.866 }, .max = .{ 1.202, 1.542, 0.866 } },
    .{ .file = "islands/outcrop.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -2.000, 0.000, -2.000 }, .max = .{ 2.000, 3.275, 2.000 } },
    .{ .file = "forest/boulder.glb", .scale = 1.00, .collide = .box, .group = .rock, .foliage = false, .min = .{ -2.644, 0.000, -1.503 }, .max = .{ 2.644, 1.527, 1.503 } },
    .{ .file = "islands/barrel.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.444, 0.000, -0.444 }, .max = .{ 0.444, 0.920, 0.444 } },
    .{ .file = "islands/crates.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.235, 0.000, -0.502 }, .max = .{ 1.373, 0.840, 0.420 } },
    .{ .file = "construction/drums.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.100, 0.000, -1.100 }, .max = .{ 1.100, 1.020, 1.100 } },
    .{ .file = "construction/pallet.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.600, 0.000, -0.500 }, .max = .{ 0.600, 1.088, 0.500 } },
    .{ .file = "construction/spool.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.700, 0.000, -0.850 }, .max = .{ 0.700, 1.700, 0.850 } },
    .{ .file = "construction/ibc.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -0.600, 0.000, -0.501 }, .max = .{ 0.600, 1.160, 0.501 } },
    .{ .file = "construction/timber.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.134, 0.000, -1.030 }, .max = .{ 2.139, 0.950, 1.030 } },
    .{ .file = "construction/pipes.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.820, 0.000, -1.200 }, .max = .{ 1.820, 2.190, 1.170 } },
    .{ .file = "construction/sandbags.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.000, 0.000, -0.304 }, .max = .{ 2.000, 1.200, 0.304 } },
    .{ .file = "construction/genset.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -1.250, 0.000, -0.513 }, .max = .{ 1.250, 1.864, 0.513 } },
    .{ .file = "volcano/columns_a.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -5.668, -12.000, -7.253 }, .max = .{ 5.700, 12.266, 1.844 } },
    .{ .file = "volcano/columns_b.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -5.770, -12.000, -6.700 }, .max = .{ 5.789, 12.357, 2.331 } },
    .{ .file = "volcano/steps.glb", .scale = 1.00, .collide = .none, .group = .rock, .foliage = false, .min = .{ -4.865, -6.000, -3.467 }, .max = .{ 4.850, 3.395, 3.489 } },
    .{ .file = "volcano/stack_a.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -12.321, -23.000, -12.818 }, .max = .{ 12.287, 35.883, 12.654 } },
    .{ .file = "volcano/stack_b.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -11.584, -23.000, -11.913 }, .max = .{ 11.630, 29.902, 11.843 } },
    .{ .file = "volcano/crust_a.glb", .scale = 1.00, .collide = .none, .group = .rock, .foliage = false, .min = .{ -3.178, -0.600, -3.107 }, .max = .{ 4.409, 1.481, 3.221 } },
    .{ .file = "volcano/crust_b.glb", .scale = 1.00, .collide = .none, .group = .rock, .foliage = false, .min = .{ -4.354, -0.600, -3.434 }, .max = .{ 4.437, 1.260, 3.406 } },
    .{ .file = "volcano/dome.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -7.750, 0.000, -7.750 }, .max = .{ 7.750, 9.269, 7.921 } },
    .{ .file = "volcano/pipe_run.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -6.000, -2.200, -1.350 }, .max = .{ 6.000, 1.946, 1.350 } },
    .{ .file = "volcano/pipe_gate.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -9.000, -2.200, -1.350 }, .max = .{ 9.000, 6.609, 1.350 } },
    .{ .file = "volcano/pipe_turn.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -3.056, -2.200, -1.026 }, .max = .{ 1.026, 1.909, 3.056 } },
    .{ .file = "volcano/separators.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -4.600, -2.200, -2.400 }, .max = .{ 4.600, 10.485, 2.400 } },
    .{ .file = "volcano/silencer.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -3.200, -2.200, -3.400 }, .max = .{ 3.200, 5.900, 1.900 } },
    .{ .file = "volcano/cooling.glb", .scale = 1.00, .collide = .box, .group = .building, .foliage = false, .min = .{ -15.400, -2.400, -5.600 }, .max = .{ 15.400, 10.100, 5.600 } },
    .{ .file = "volcano/well.glb", .scale = 1.00, .collide = .box, .group = .street, .foliage = false, .min = .{ -2.200, -1.800, -2.200 }, .max = .{ 2.200, 3.620, 2.200 } },
    .{ .file = "volcano/cableway.glb", .scale = 1.00, .collide = .none, .group = .building, .foliage = false, .min = .{ -2.840, -36.817, -89.900 }, .max = .{ 2.840, 49.469, 113.900 } },
};

const bed = beds.Bed(K, land);
const Cell = beds.Cell;
const hash = beds.hash;
const mark = beds.mark;
const slope = bed.slope;
const add = bed.add;
const grid = bed.grid;

const half_pi = api.half_pi;

fn wall(b: *api.Builder, x: f32, y: f32, z: f32, radius: f32, height: f32) void {
    b.solid(.{ .cylinder = .{ .base = api.vec(x, y, z), .radius = radius, .height = height } });
}

fn beam(b: *api.Builder, x: f32, y: f32, z: f32, along_x: bool, half: f32, high: f32) void {
    const hx: f32 = if (along_x) half else 1.1;
    const hz: f32 = if (along_x) 1.1 else half;

    b.solid(.{ .box = .{ .min = api.vec(x - hx, y, z - hz), .max = api.vec(x + hx, y + high, z + hz) } });
}

pub fn place(b: *api.Builder) void {
    bed.place(b);

    for (beds.list.items) |p| {
        const s = p.scale;
        const at = p.pos;
        const side = [2]f32{ @cos(p.yaw), -@sin(p.yaw) };

        switch (@as(K, @fromBackingInt(@intCast(p.kind)))) {
            .columns_a, .columns_b => for ([_]f32{ -3.6, 0, 3.6 }) |o| {
                wall(b, at.x + side[0] * o * s, at.y - 7 * s, at.z + side[1] * o * s, 1.9 * s, 17 * s);
                wall(b, at.x + (side[0] * o + side[1] * 4.2) * s, at.y - 7 * s, at.z + (side[1] * o - side[0] * 4.2) * s, 2.3 * s, 18.2 * s);
            },
            .stack_a, .stack_b => wall(b, at.x, at.y - 9 * s, at.z, 7.6 * s, 29 * s),
            .steps => {
                wall(b, at.x, at.y - 1, at.z, 3.3 * s, 1 + 1.3 * s);
                wall(b, at.x, at.y - 1, at.z, 1.7 * s, 1 + 2.2 * s);
            },
            .cableway => for (@import("battle_volcano_sites.zig").cable_stops) |stop| {
                b.solid(.{ .box = .{ .min = api.vec(at.x - 1.3, at.y + stop[1] - 2, at.z + stop[0] - 1.3), .max = api.vec(at.x + 1.3, at.y + stop[1] + 8, at.z + stop[0] + 1.3) } });
            },
            .crust_a, .crust_b => wall(b, at.x, at.y - 0.6, at.z, 2.7 * s, 0.6 + 1.45 * s),
            .pipe_gate => {
                const flat = @abs(side[0]) > 0.7;

                for ([_]f32{ -7.2, 7.2 }) |o| beam(b, at.x + side[0] * o, at.y, at.z + side[1] * o, flat, 1.8, 1.95);
                for ([_]f32{ -5.4, 5.4 }) |o| beam(b, at.x + side[0] * o, at.y, at.z + side[1] * o, flat, 0.5, 6.6);

                beam(b, at.x, at.y + 5.7, at.z, flat, 5.6, 0.95);
            },
            else => {},
        }
    }
}

fn fix(kind: K, x: f32, z: f32, y: f32, yaw: f32, scale: f32, hx: f32, hz: f32) void {
    beds.list.append(std.heap.page_allocator, .{ .kind = @backingInt(kind), .pos = .{ .x = x, .y = y, .z = z }, .yaw = yaw, .scale = scale }) catch return;
    mark(x - hx, z - hz, x + hx, z + hz);
}

fn powerPlant() void {
    const y = land.plant_pad.y;

    fix(.cooling, -585, -540, y, 0, 1, 16.5, 7);
    fix(.separators, -553.5, -546, y, 0, 1, 5, 3);
    fix(.separators, -581, -557, y, 0, 1, 5, 3);
    fix(.silencer, -598.4, -572, y, 3 * half_pi, 1, 4, 4);
    fix(.pipe_gate, -538, -546, y, 0, 1, 9.4, 2);
    fix(.well, -479, -546, y, 0, 1, 3, 3);

    for ([_]f32{ -523, -511, -499, -487 }) |x| fix(.pipe_run, x, -546, y, 0, 1, 6, 1.6);
    for ([_]f32{ -589, -577 }) |x| fix(.pipe_run, x + 2, -572, y, 0, 1, 6, 1.6);

    fix(.pipe_turn, -566, -572, y, 0, 1, 3.2, 3.2);
    fix(.pipe_run, -566, -563, y, half_pi, 1, 1.6, 6);
    fix(.pipe_run, -566, -551, y, half_pi, 1, 1.6, 6);
    fix(.pipe_turn, -566, -542, y, 3 * half_pi, 1, 3.2, 3.2);

    for ([_][3]f32{ .{ -470, -500, 0.3 }, .{ -458, -528, 1.1 }, .{ -690, -520, 2 } }) |w| {
        if (!beds.taken(w[0], w[1], 2.4)) fix(.well, w[0], w[1], land.height(w[0], w[1]), w[2], 1, 3, 3);
    }
}

fn cableway() void {
    const seat = @import("battle_volcano_sites.zig").cable_seat;

    fix(.cableway, seat[0], seat[2], seat[1], 0, 1, 2, 2);
}

fn observatory() void {
    const seat = @import("battle_volcano_sites.zig").domeSeat();

    fix(.dome, seat[0], seat[2], seat[1], 0.7, 1, 9, 9);
}

fn seaStacks() void {
    for (land.stacks, 0..) |s, i| {
        const scale = @round(s.h / 34 * 64) / 64;

        fix(if (i % 3 == 1) .stack_b else .stack_a, s.x, s.z, 0, @as(f32, @floatFromInt(i)) * 1.9, scale, 9 * scale, 9 * scale);
    }
}

fn buriedWalls() void {
    for (town.village.items, 0..) |h, n| {
        const across = h.q % 2 == 0;
        const hx = (if (across) h.w else h.d) / 2;
        const hz = (if (across) h.d else h.w) / 2;
        const up = [2]f32{ if (land.height(h.x - 9, h.z) > land.height(h.x + 9, h.z)) -1 else 1, if (land.height(h.x, h.z - 9) > land.height(h.x, h.z + 9)) -1 else 1 };
        const spots = [_][2]f32{
            .{ up[0] * (hx + 1.5), -hz * 0.45 }, .{ up[0] * (hx + 1.8), hz * 0.6 },
            .{ -hx * 0.5, up[1] * (hz + 1.4) },  .{ hx * 0.55, up[1] * (hz + 1.7) },
            .{ up[0] * hx, up[1] * hz },         .{ -up[0] * (hx + 0.9), up[1] * hz * 0.7 },
        };

        for (spots, 0..) |s, i| {
            const k: i32 = @intCast(n * 8 + i);
            const x = h.x + s[0];
            const z = h.z + s[1];

            if (roads.distance(x, z) < roads.half_width + 3.6 or hash(k, 1, 90) < 0.12) continue;

            const size = 1.0 + 0.6 * hash(k, 2, 91);

            const kind: K = if (hash(k, 3, 92) < 0.5) .crust_a else .crust_b;
            const yaw = hash(k, 4, 93) * 6.28;
            const need = lifted(kind, x, z, yaw, size) + 0.06;

            if (need < 1.1) add(kind, x, z, yaw, size, @max(0.1, need), 2.6);
        }
    }
}

const Coast = struct { x: f32, z: f32, room: f32 };

var coast: std.ArrayList(Coast) = .empty;

fn edge(x: f32, z: f32, cove: bool) f32 {
    return if (cove) land.height(x, z) + 2 else land.inland(x, z);
}

fn clearShelves() void {
    for (beds.list.items) |p| {
        if (p.kind != @backingInt(K.columns_a) and p.kind != @backingInt(K.columns_b)) continue;

        const x = p.pos.x - @sin(p.yaw) * 2.5 * p.scale;
        const z = p.pos.z - @cos(p.yaw) * 2.5 * p.scale;
        const half = 5.2 * p.scale;

        mark(x - half, z - half, x + half, z + half);
    }
}

fn columns(c: Cell) void {
    const cove = std.math.hypot(c.x - land.cove.x, c.z - land.cove.z) < 330;

    if (!cove and (land.height(c.x, c.z) > 15 or land.cliff(c.x, c.z) < 0.45)) return;
    if (cove and (land.height(c.x, c.z) > 26 or land.height(c.x, c.z) < -14)) return;

    var x = c.x;
    var z = c.z;
    var out: [2]f32 = undefined;

    for (0..3) |_| {
        const d = edge(x, z, cove);
        const gx = (edge(x + 4, z, cove) - edge(x - 4, z, cove)) / 8;
        const gz = (edge(x, z + 4, cove) - edge(x, z - 4, cove)) / 8;
        const g = @max(0.2, @sqrt(gx * gx + gz * gz));

        if (@abs(d) > 40) return;

        out = .{ -gx / g, -gz / g };
        x += out[0] * std.math.clamp((d - 4) / g, -12, 12);
        z += out[1] * std.math.clamp((d - 4) / g, -12, 12);
    }

    if (@abs(edge(x, z, cove) - 4) > 5 or land.paved(x, z) > 0.02 or land.town(x, z) > 0.05) return;

    const behind = @max(land.height(x - out[0] * 9, z - out[1] * 9), land.height(x - out[0] * 14, z - out[1] * 14));

    if (behind < 7.5) return;

    const scale = std.math.clamp(behind / 14, 0.75, 1.9) * (0.92 + 0.16 * hash(c.ix, c.iz, 41));
    var y = behind - 11.4 * scale + 1.6 * (hash(c.ix, c.iz, 42) - 0.4);
    var back: f32 = 0;

    while (back < 16 and land.height(x - out[0] * back, z - out[1] * back) < y + 10.6 * scale) back += 0.5;

    const pull = std.math.clamp(back - 5.4 * scale, 0, 7);

    x -= out[0] * pull;
    z -= out[1] * pull;

    if (roads.distance(x - out[0] * 6.4 * scale, z - out[1] * 6.4 * scale) < roads.half_width + 2.4) return;

    for ([_]f32{ -4.4, 0, 4.4 }) |across| {
        for ([_]f32{ 4.2, 6.2 }) |deep| {
            const px = x - (out[0] * deep - out[1] * across) * scale;
            const pz = z - (out[1] * deep + out[0] * across) * scale;

            y = @min(y, land.height(px, pz) + 0.3 - 11.4 * scale);
        }
    }

    if (y + 11.4 * scale < 4.5) return;

    const room = 4.7 * scale;

    for (coast.items) |o| {
        if ((o.x - x) * (o.x - x) + (o.z - z) * (o.z - z) < (o.room + room) * (o.room + room)) return;
    }

    if (beds.taken(x, z, 3) or roads.distance(x, z) < 14 or land.lava.at(x, z).gap < 14) return;

    coast.append(std.heap.page_allocator, .{ .x = x, .z = z, .room = room }) catch return;

    fix(if (hash(c.ix, c.iz, 43) < 0.5) .columns_a else .columns_b, x, z, y, std.math.atan2(out[0], out[1]) + 0.24 * (hash(c.ix, c.iz, 44) - 0.5), @round(scale * 64) / 64, 3, 3);
}

fn yards() void {
    const list = [_]struct { K, f32, f32, f32 }{
        .{ .drums, 676, -368, 0.2 },  .{ .pallet, 680, -372, 1 },     .{ .spool, 716, -400, 0.4 },   .{ .ibc, 676, -304, 0 },
        .{ .timber, 700, -238, 0.1 }, .{ .crates, 718, -320, 1.5 },   .{ .barrel, 720, -324, 0 },    .{ .genset, 716, -270, 1.57 },
        .{ .drums, -58, -788, 0 },    .{ .genset, 116, -790, 0 },     .{ .ibc, 60, -796, 0.3 },      .{ .pallet, 64, -800, 0 },
        .{ .sandbags, 180, -836, 0 }, .{ .sandbags, 100, -838, 0 },   .{ .pipes, -606, -520, 0 },    .{ .pipes, -496, -570, 1.57 },
        .{ .drums, -548, -606, 0 },   .{ .genset, -506, -578, 1.57 }, .{ .spool, -622, -556, 0 },    .{ .ibc, -550, -572, 0.2 },
        .{ .timber, 306, -48, 0.5 },  .{ .barrel, 330, -50, 0 },      .{ .drums, 296, -88, 0 },      .{ .crates, 344, -58, 1 },
        .{ .crates, -588, 96, 0 },    .{ .barrel, -584, 94, 0 },      .{ .barrel, -628, 94, 1 },     .{ .crates, 600, 482, 0.4 },
        .{ .timber, 380, 184, 0.2 },  .{ .barrel, 384, 158, 0 },      .{ .crates, -794, -216, 0.5 }, .{ .crates, -128, -272, 0 },
    };

    for (list) |s| {
        var best = [3]f32{ s[1], s[2], lifted(s[0], s[1], s[2], s[3], 1) };

        if (best[2] > 0.12) {
            for (0..24) |i| {
                const a = @as(f32, @floatFromInt(i)) * 0.785;
                const d = 2 + 2 * @as(f32, @floatFromInt(i / 8));
                const x = s[1] + @cos(a) * d;
                const z = s[2] + @sin(a) * d;
                const up = lifted(s[0], x, z, s[3], 1);

                if (up < best[2] - 0.02 and !beds.taken(x, z, 0.9) and roads.distance(x, z) > roads.half_width + 1.5) best = .{ x, z, up };
            }
        }

        if (!beds.taken(best[0], best[1], 0.9)) add(s[0], best[0], best[1], s[3], 1, 0.02 + best[2], 1.2);
    }
}

fn footprints(spare: []const [3]f32) void {
    const pad = land.runway_pad;

    mark(pad.x - pad.hx, pad.z - 30, pad.x + pad.hx, pad.z + 30);
    mark(-112, -856, 232, -770);

    for (parts.list.items) |p| {
        if (p.inside or p.shape == .gable) continue;
        if (p.min.y > land.height((p.min.x + p.max.x) / 2, (p.min.z + p.max.z) / 2) + 6) continue;

        mark(p.min.x - 0.4, p.min.z - 0.4, p.max.x + 0.4, p.max.z + 0.4);
    }

    for (parts.rooms.items) |r| mark(r.min.x, r.min.z, r.max.x, r.max.z);
    powerPlant();
    observatory();
    cableway();
    seaStacks();
    buriedWalls();
    yards();
    for (parts.doors.items) |d| mark(d.pos.x - 2.4, d.pos.z - 2.4, d.pos.x + 2.4, d.pos.z + 2.4);
    for (spare) |s| mark(s[0] - s[2], s[1] - s[2], s[0] + s[2], s[1] + s[2]);
    @import("battle_volcano_bays.zig").find(spare);
}

fn open(x: f32, z: f32, r: f32) bool {
    if (beds.taken(x, z, r) or roads.distance(x, z) < roads.half_width + 1.2 + r or land.paved(x, z) > 0.02) return false;
    if (land.lava.at(x, z).gap < 5 + r or land.town(x, z) > 0.2) return false;

    for (land.lakes) |l| {
        if (std.math.hypot(x - l.x, z - l.z) < l.r + 3 + r and land.height(x, z) < l.y + 1.6) return false;
    }

    return true;
}

fn forest(c: Cell) void {
    const f = land.forest(c.x, c.z);

    if (f < 0.05 or hash(c.ix, c.iz, 3) > f * 0.70) return;

    const s = slope(c.x, c.z);

    if (s > 1.15 or !open(c.x, c.z, 1.6)) return;

    const h = land.height(c.x, c.z);
    const wet = tr.fbm(c.x * 0.017 + 7, c.z * 0.017 + 4);
    const high = hash(c.ix, c.iz, 4);
    const yaw = hash(c.ix, c.iz, 5) * 6.28;
    const low = (1 - tr.smooth(16, 62, h)) * tr.smooth(0.42, 0.56, wet);

    if (hash(c.ix, c.iz, 6) < low * 0.8) add(.palm, c.x, c.z, yaw, 1.1 + 0.6 * high, 0.15, 1) else add(.oak, c.x, c.z, yaw, (0.66 + 0.34 * f) * (1.7 + 0.9 * high * high), 0.15 + s * 0.4, 1);
}

fn grove(c: Cell) void {
    const near = 1 - tr.smooth(70, 130, std.math.hypot(c.x + 800, c.z + 230));
    const shore = (1 - tr.smooth(4, 16, land.height(c.x, c.z))) * tr.smooth(0.52, 0.64, tr.fbm(c.x * 0.02 + 31, c.z * 0.02 + 9)) * tr.smooth(0.1, 0.4, land.lush(c.x, c.z));

    if (hash(c.ix, c.iz, 73) > @max(near * 0.62, shore * 0.4) or slope(c.x, c.z) > 0.6 or !open(c.x, c.z, 1)) return;

    add(.palm, c.x, c.z, hash(c.ix, c.iz, 74) * 6.28, 0.9 + 0.65 * hash(c.ix, c.iz, 75), 0.12, 1);
}

fn brush(c: Cell) void {
    const green = land.lush(c.x, c.z);

    if (green < 0.12 or land.tea(c.x, c.z) > 0.1) return;

    const patch = tr.smooth(0.42, 0.66, tr.fbm(c.x * 0.034 + 5, c.z * 0.034 + 71));

    if (hash(c.ix, c.iz, 23) > (0.10 + patch * 0.42) * green or !open(c.x, c.z, 0.9)) return;

    const s = slope(c.x, c.z);

    if (s > 1.2) return;

    const pick = hash(c.ix, c.iz, 24);
    const size = 0.75 + 0.75 * hash(c.ix, c.iz, 25);

    add(if (pick < 0.62) .bush else .shrub, c.x, c.z, hash(c.ix, c.iz, 26) * 6.28, size, 0.1 + s * 0.3, 0);
}

fn lifted(kind: K, x: f32, z: f32, yaw: f32, size: f32) f32 {
    const box = table[@backingInt(kind)];
    const c = @cos(yaw) * size;
    const s = @sin(yaw) * size;
    const floor = land.height(x, z) + box.min[1] * size;
    var most: f32 = 0;

    for ([_]f32{ -0.85, -0.45, 0, 0.45, 0.85 }) |u| {
        for ([_]f32{ -0.85, -0.45, 0, 0.45, 0.85 }) |v| {
            if (u * u + v * v > 0.8) continue;

            const lx = u * (if (u < 0) -box.min[0] else box.max[0]);
            const lz = v * (if (v < 0) -box.min[2] else box.max[2]);

            most = @max(most, floor - tr.height(x + lx * c + lz * s, z - lx * s + lz * c));
        }
    }

    return most;
}

fn bedded(kind: K, c: Cell, yaw: f32, size: f32, sink: f32, wide: f32, most: f32, clear: f32) void {
    const drop = slope(c.x, c.z) * wide;

    if (drop > most) return;

    const deep = (sink + drop) * size;
    const need = lifted(kind, c.x, c.z, yaw, size) + 0.06;

    if (need > deep + 0.6 * size) return;

    add(kind, c.x, c.z, yaw, size, @max(deep, need), clear);
}

fn stones(c: Cell) void {
    const s = slope(c.x, c.z);
    const patch = tr.smooth(0.50, 0.68, tr.fbm(c.x * 0.027 + 91, c.z * 0.027 + 13));
    const flow = land.oldLava(c.x, c.z);
    const bare = 1 - tr.smooth(0.1, 0.5, land.lush(c.x, c.z));

    if (hash(c.ix, c.iz, 33) > tr.smooth(0.6, 1.1, s) * 0.3 + patch * 0.32 * bare + flow * 0.34 or !open(c.x, c.z, 2.4) or land.tea(c.x, c.z) > 0.1) return;

    const pick = hash(c.ix, c.iz, 34);
    const size = hash(c.ix, c.iz, 35);
    const yaw = hash(c.ix, c.iz, 36) * 6.28;

    if (s > 1.3) return;

    if (flow > 0.3 and pick < 0.72) return bedded(if (pick < 0.36) .crust_a else .crust_b, c, yaw, 0.55 + 0.85 * size, 0.15, 3.5, 1.4, 3);
    if (hash(c.ix, c.iz, 37) < 0.2 and s < 0.5) return bedded(.steps, c, yaw, 0.55 + 0.75 * size, 0.2, 3.9, 3.2, 3.6);
    if (s > 0.85) return;

    if (pick < 0.3) bedded(.crag, c, yaw, 0.6 + 1.1 * size * size, 0.4, 1.8, 2.0, 2) else if (pick < 0.6) bedded(.rock, c, yaw, 0.8 + 1.3 * size, 0.25, 1.1, 1.0, 1.2) else bedded(.boulder, c, yaw, 0.7 + 1.0 * size, 0.25, 2.2, 0.9, 1.6);
}

fn rubble(c: Cell, r: f32) bool {
    return beds.taken(c.x, c.z, r) or roads.distance(c.x, c.z) < roads.half_width + 1.4 + r or land.paved(c.x, c.z) > 0.02 or land.town(c.x, c.z) > 0.2;
}

fn banks() void {
    for (&land.lava.arms, 0..) |*arm, k| {
        const nodes = arm.nodes();

        if (nodes.len < 3) continue;

        for (1..nodes.len - 1) |i| {
            const n = nodes[i];

            if (n.roofed) continue;

            const dx = nodes[i + 1].x - nodes[i - 1].x;
            const dz = nodes[i + 1].z - nodes[i - 1].z;
            const len = @max(0.1, @sqrt(dx * dx + dz * dz));

            for (0..6) |t| {
                const ix: i32 = @intCast(k * 1000 + i);
                const iz: i32 = @intCast(t);
                const far = hash(ix, iz, 101);
                const flank: f32 = if (t % 2 == 0) 1 else -1;
                const out = flank * (n.wide + 2.2 + 17 * far * far);
                const along = (hash(ix, iz, 102) - 0.5) * 6;
                const c: Cell = .{ .ix = ix, .iz = iz, .x = n.x - dz / len * out + dx / len * along, .z = n.z + dx / len * out + dz / len * along };
                const size = hash(ix, iz, 103);
                const pick = hash(ix, iz, 104);
                const yaw = hash(ix, iz, 105) * 6.28;
                const room: f32 = if (pick < 0.42) 1.6 else 0.7;

                if (hash(ix, iz, 106) < 0.24 or land.height(c.x, c.z) < 1.2 or land.lava.at(c.x, c.z).gap < 0.8 + room or rubble(c, room)) continue;

                if (pick < 0.42) bedded(if (pick < 0.21) .crust_a else .crust_b, c, yaw, 0.32 + 0.42 * size, 0.12, 3.2, 1.6, 1.5) else if (pick < 0.86) bedded(.rock, c, yaw, 0.3 + 0.75 * size * size, 0.22, 1.1, 1.1, 0.7) else bedded(.crag, c, yaw, 0.35 + 0.5 * size, 0.4, 1.8, 1.6, 1.2);
            }
        }
    }
}

fn strand(c: Cell) void {
    const h = land.height(c.x, c.z);

    if (h > 7.5 or land.inland(c.x, c.z) > 60 or land.waterLevel(c.x, c.z) != 0) return;

    const clump = tr.smooth(0.46, 0.64, tr.fbm(c.x * 0.045 + 17, c.z * 0.045 + 53));
    const dry = tr.smooth(2.6, 4.6, h);
    const pick = hash(c.ix, c.iz, 112);
    const size = hash(c.ix, c.iz, 113);
    const yaw = hash(c.ix, c.iz, 114) * 6.28;

    if (hash(c.ix, c.iz, 111) > 0.05 + 0.44 * clump or slope(c.x, c.z) > 0.55 or land.lava.at(c.x, c.z).gap < 4 or rubble(c, 0.8)) return;

    if (pick < 0.5 * dry) return add(if (pick < 0.3 * dry) .shrub else .bush, c.x, c.z, yaw, 0.5 + 0.5 * size, 0.08, 0);
    if (pick > 0.93 and clump > 0.5) return bedded(.steps, c, yaw, 0.4 + 0.35 * size, 0.25, 3.9, 2, 2.4);
    if (pick > 0.8) return bedded(.boulder, c, yaw, 0.35 + 0.6 * size, 0.3, 2.2, 0.9, 1.4);

    bedded(.rock, c, yaw, 0.28 + 0.8 * size * size, 0.24, 1.1, 1, 0.7);
}

fn gardens() void {
    for (town.gardens.items, 0..) |g, n| {
        const ix: i32 = @intCast(n);
        const pick = hash(ix, 0, 121);

        if (!beds.taken(g[0], g[1], 0.5)) add(if (pick < 0.4) .cypress else if (pick < 0.72) .olive else .palm, g[0], g[1], pick * 40, 0.85 + 0.4 * hash(ix, 1, 122), 0.12, 0.8);

        for ([_][2]f32{ .{ -1.7, 1.5 }, .{ 1.6, 1.9 }, .{ 0.3, -2.2 } }, 0..) |o, i| {
            const iz: i32 = @intCast(i);
            const x = g[0] + o[0];
            const z = g[1] + o[1];

            if (!beds.taken(x, z, 0.4)) add(if (hash(ix, iz, 123) < 0.5) .rbush else .bush, x, z, hash(ix, iz, 124) * 6.28, 0.5 + 0.35 * hash(ix, iz, 125), 0.06, 0);
        }
    }
}

pub fn plant(spare: []const [3]f32) void {
    coast.clearRetainingCapacity();
    footprints(spare);
    gardens();
    grid(9, 51, columns);
    clearShelves();
    banks();
    grid(5.2, 111, strand);
    grid(13, 31, stones);
    grid(6.4, 71, grove);
    grid(7.4, 1, forest);
    grid(6.8, 21, brush);
}
