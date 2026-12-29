const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_volcano_land.zig");
const look = @import("battle_volcano_look.zig");
const roads = @import("battle_volcano_roads.zig");
const parts = @import("battle_parts.zig");
const kit = @import("battle_houses.zig");

pub const houses = kit.Houses(land, roads, look);

const Frame = parts.Frame;
const Rng = api.Rng;

fn Sunk(comptime depth: f32) type {
    return struct {
        pub const sea_level = land.sea_level;

        pub fn height(x: f32, z: f32) f32 {
            return land.height(x, z) - depth;
        }
    };
}

const village_look = struct {
    pub const walls = [_]parts.Wall{
        .{ .mat = .plaster, .color = .{ 112, 106, 98 } },
        .{ .mat = .stone, .color = .{ 74, 73, 77 } },
        .{ .mat = .plaster, .color = .{ 98, 88, 80 } },
    };
    pub const tiles = [_][3]f32{ .{ 38, 38, 43 }, .{ 32, 34, 40 }, .{ 44, 40, 42 } };
    pub const shutters = [_][3]f32{ .{ 92, 84, 70 }, .{ 74, 88, 78 } };
    pub const floors = look.floors;
    pub const cloth = look.cloth;
    pub const plinth = look.plinth;
    pub const trim = [3]f32{ 104, 99, 92 };
    pub const timber = look.timber;
    pub const iron = look.iron;
    pub const unit = look.unit;
    pub const screed = look.screed;
    pub const hollow = look.hollow;
};

const buried = [_]type{ kit.Houses(Sunk(3.6), roads, village_look), kit.Houses(Sunk(4.9), roads, village_look), kit.Houses(Sunk(6.3), roads, village_look) };

pub var village: std.ArrayList(kit.House) = .empty;
pub var gardens: std.ArrayList([2]f32) = .empty;

fn bury(comptime depth: usize, h: kit.House) bool {
    if (houses.covered(h.x, h.z, @max(h.w, h.d) / 2 + 3) or !buried[depth].raise(h, 5)) return false;

    houses.claim(h.x, h.z, h.q, h.w + 1, h.d + 1);
    village.append(std.heap.page_allocator, h) catch {};

    return true;
}

pub fn reset() void {
    houses.reset();
    village.clearRetainingCapacity();
    gardens.clearRetainingCapacity();

    inline for (buried) |b| b.reset();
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

fn level(x: f32, s: f32) f32 {
    const shore = land.seaward(x, 0);
    var z = shore - s;

    for (0..6) |_| z += (land.terrace(x, z) - s) * 0.8;

    return z;
}

fn climb(x: f32, row: f32) void {
    const s0 = land.quay_deep + land.row_deep * row + land.row_deep * 0.62 - 1.6;
    const run = land.row_deep * 0.38 + 2.2;
    const z1 = level(x, s0);
    const z0 = z1 - run;

    if (land.town(x, z0) < 0.9 or land.town(x, z1) < 0.9) return;

    const low = land.height(x, z1 + 0.6);
    const high = land.height(x, z0 - 0.6);

    if (high - low < 3 or high - low > 8) return;

    const f = Frame{ .x = x, .z = z0, .y = low };

    parts.owner += 1;
    f.put(.{ -1.5, 0, 0 }, .{ 1.5, high - low + 0.05, run }, .stone, look.slab, .{ .shape = .steps, .rise = .neg_z });

    for ([_]f32{ -1, 1 }) |k| f.put(.{ k * 1.72 - 0.22, -1, 0 }, .{ k * 1.72 + 0.22, high - low + 0.7, run * 0.35 }, .plaster, look.trim, .{});

    houses.claim(x, (z0 + z1) / 2, 0, 4.4, run + 3);
}

fn garden(x: f32, z: f32) void {
    houses.claim(x, z, 0, 5.4, 6.4);
    gardens.append(std.heap.page_allocator, .{ x, z }) catch {};
}

fn stories(r: *Rng) u8 {
    const t = r.next();

    return if (t < 0.36) 1 else if (t < 0.70) 2 else if (t < 0.92) 3 else 4;
}

fn cliffTown() void {
    var r: Rng = .{ .state = 0xc11f_f70 };
    const rows = 8;

    for (0..rows) |n| {
        const row: f32 = @floatFromInt(n);

        for (0..6) |i| climb(-652 + @as(f32, @floatFromInt(i)) * 37 + (row - @floor(row / 2) * 2) * 15 + r.range(-3, 3), row);
    }

    for (0..rows) |n| {
        const row: f32 = @floatFromInt(n);
        var x: f32 = -682 + r.range(0, 5);

        while (x < -436) {
            const w = if (r.next() < 0.35) r.range(5.6, 7.2) else r.range(7.4, 11.2);
            const d = r.range(6.6, 7.4);
            const at = x + w / 2;
            const t = r.next();
            const z = level(at, land.quay_deep + land.row_deep * row + r.range(1.7, 3.2) + d / 2);
            const roof: kit.Roof = if (t < 0.40) .terrace else if (t < 0.72) .flat else .gable;

            if (land.town(at, z) > 0.95) {
                if (houses.raise(plot(&r, at, z, 0, w, d, stories(&r), roof, 0), 0.3)) x += w - 1.4;
            }

            if (r.next() < 0.17) {
                const plot_x = x + 4.4;
                const plot_z = level(plot_x, land.quay_deep + land.row_deep * row + 5.4);

                if (land.town(plot_x, plot_z) > 0.95 and !houses.covered(plot_x, plot_z, 2.8)) {
                    garden(plot_x, plot_z);
                    x += 5.6;
                }
            }

            x += 1.4 + r.range(0.3, 1.3);
        }
    }

    for (0..1400) |_| {
        const x = r.range(-690, -430);
        const z = level(x, r.range(26, 158));
        const q: u2 = if (r.next() < 0.5) 0 else if (r.next() < 0.5) 1 else 3;

        if (land.town(x, z) < 0.95) continue;

        _ = houses.raise(plot(&r, x, z, q, r.range(5.2, 8.4), r.range(5.4, 6.8), if (r.next() < 0.6) 1 else 2, if (r.next() < 0.6) .flat else .gable, 0), 0.3);
    }
}

fn quayside() void {
    var i: f32 = 0;

    while (i < 24) : (i += 1) {
        const x = -668 + i * 9.6;

        if (land.town(x, level(x, 4)) < 0.9) continue;

        const z = level(x, 1.5);
        const block = look.quay(x, z);

        parts.owner += 1;
        (Frame{ .x = x, .z = z, .y = 0 }).put(.{ -4.9, -6, -2 }, .{ 4.9, 2.9, 2.6 }, .stone, block, .{});
        (Frame{ .x = x, .z = z, .y = 0 }).put(.{ -4.9, -6, -2 }, .{ 4.9, 2.9, 2.6 }, .stone, block, parts.distant);
        (Frame{ .x = x, .z = z, .y = 0 }).put(.{ -0.3, 2.9, 1.7 }, .{ 0.3, 3.5, 2.2 }, .metal, look.iron, .{ .fine = true });
    }

    for ([_]f32{ -610, -520 }) |x| {
        const z = level(x, 0);

        parts.owner += 1;
        (Frame{ .x = x, .z = z, .y = 0 }).put(.{ -1.7, 2.2, 0 }, .{ 1.7, 2.5, 38 }, .planks, look.pier, .{});
        (Frame{ .x = x, .z = z, .y = 0 }).put(.{ -1.7, 2.2, 0 }, .{ 1.7, 2.5, 38 }, .planks, look.pier, parts.distant);

        for (0..6) |k| {
            const pz = 4 + @as(f32, @floatFromInt(k)) * 6.4;

            for ([_]f32{ -1.6, 1.6 }) |px| (Frame{ .x = x, .z = z, .y = 0 }).put(.{ px - 0.16, -9, pz - 0.16 }, .{ px + 0.16, 3.4, pz + 0.16 }, .log, look.pole, .{});
        }
    }
}

fn buriedVillage() void {
    var r: Rng = .{ .state = 0xb0_41ed };
    var made: usize = 0;
    var tries: usize = 0;

    while (made < 21 and tries < 1500) : (tries += 1) {
        const x = -135 + r.range(-78, 78);
        const z = 410 + r.range(-78, 84);

        if (land.oldLava(x, z) < 0.7) continue;

        const w = r.range(7.4, 10.4);
        const d = r.range(7.6, 8.8);
        const q: u2 = @intFromFloat(r.next() * 3.99);

        const h = plot(&r, x, z, q, w, d, 2, .gable, 7);
        const done = switch (made % 5) {
            0, 2 => bury(0, h),
            1, 4 => bury(1, h),
            else => bury(2, h),
        };

        if (done) made += 1;
    }

    made = 0;
    tries = 0;

    while (made < 6 and tries < 300) : (tries += 1) {
        const x = -135 + r.range(-130, 130);
        const z = 420 + r.range(-110, 110);

        if (land.oldLava(x, z) > 0.05 or land.lava.at(x, z).gap < 40) continue;
        if (houses.raise(plot(&r, x, z, @intFromFloat(r.next() * 3.99), r.range(7, 9), 7.8, 1, .gable, 7), 6)) made += 1;
    }
}

fn hamlets() void {
    var r: Rng = .{ .state = 0x7ea_90 };

    for ([_][4]f32{ .{ -560, 108, 3, 3 }, .{ -642, 64, 1, 3 }, .{ -520, 6, 0, 3 }, .{ -412, 176, 0, 3 }, .{ 432, 420, 0, 8 }, .{ 648, 470, 2, 8 }, .{ 700, 520, 3, 8 }, .{ 470, 540, 1, 8 }, .{ 540, 620, 0, 8 }, .{ 640, -190, 1, 1 }, .{ -300, 420, 0, 7 }, .{ 330, 470, 0, 8 }, .{ -690, -330, 1, 5 }, .{ -390, -770, 0, 2 }, .{ 540, -650, 3, 1 }, .{ 790, 170, 3, 8 } }) |s| {
        for (0..14) |_| {
            const x = s[0] + r.range(-7, 7);
            const z = s[1] + r.range(-7, 7);

            if (houses.raise(plot(&r, x, z, @intFromFloat(s[2]), r.range(7.6, 11), 8, if (r.next() < 0.6) 1 else 2, .gable, @intFromFloat(s[3])), 2)) break;
        }
    }
}

pub fn all() void {
    cliffTown();
    quayside();
    buriedVillage();
    hamlets();
}

pub fn dig() void {
    var n: usize = 0;

    for (parts.drops.items) |d| {
        if (d.pos.y < land.height(d.pos.x, d.pos.z) - 0.4) continue;

        parts.drops.items[n] = d;
        n += 1;
    }

    parts.drops.shrinkRetainingCapacity(n);
}
