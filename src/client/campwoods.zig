const std = @import("std");
const shared = @import("shared");
const hillside = @import("camphills.zig");

const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const camp = shared.maps.forest;
const smooth = terrain.smooth;
const fbm = terrain.fbm;

const play: f32 = 75;
const half: f32 = 100;
const water: f32 = -0.9;

pub const treeFoot = @import("campcrag.zig").foot;

pub fn worn(x: f32, z: f32) f32 {
    const edge = @max(@abs(x), @abs(z));

    if (edge < play + 1 or edge > half) return 0;

    const r: f32 = 3.4;
    var mean: f32 = 0;

    for ([_][2]f32{ .{ 1, 0 }, .{ 0.7, 0.7 }, .{ 0, 1 }, .{ -0.7, 0.7 }, .{ -1, 0 }, .{ -0.7, -0.7 }, .{ 0, -1 }, .{ 0.7, -0.7 } }) |d| mean += terrain.height(x + d[0] * r, z + d[1] * r) / 8;

    return 0.85 * @max(terrain.height(x, z) - mean - 0.25, 0) * smooth(play + 1, play + 5, edge) * (1 - smooth(98.8, 99.9, edge));
}

pub fn pinery(x: f32, z: f32) bool {
    if (x < -64 and z > -72 and z < 24) return true;

    return x > 34 and x < 66 and z < -69;
}

pub const Plant = struct { file: []const u8, x: f32, y: f32, z: f32, yaw: f32, scale: f32 };

fn roomy(x: f32, z: f32, scale: f32) bool {
    if (1 - terrain.normal(x, z).y > 0.70) return false;

    const h = terrain.height(x, z);

    for ([_][2]f32{ .{ 1, 0 }, .{ 0.7, 0.7 }, .{ 0, 1 }, .{ -0.7, 0.7 }, .{ -1, 0 }, .{ -0.7, -0.7 }, .{ 0, -1 }, .{ 0.7, -0.7 } }) |d| {
        const r = 1.7 * scale;

        if (terrain.height(x + d[0] * r, z + d[1] * r) - h > 4.6 * scale) return false;
    }

    return true;
}

pub fn settle(x: f32, z: f32, scale: f32) ?[2]f32 {
    var at = [2]f32{ x, z };

    for (0..9) |_| {
        const edge = @max(@abs(at[0]), @abs(at[1]));

        if (edge < play + 0.8) return null;
        if (roomy(at[0], at[1], scale)) return at;

        const n = terrain.normal(at[0], at[1]);
        const flat = @sqrt(n.x * n.x + n.z * n.z);

        if (flat < 0.05) return null;

        at[0] += n.x / flat * 0.9;
        at[1] += n.z / flat * 0.9;
    }

    return null;
}

fn cliff(x: f32, z: f32, scale: f32) bool {
    if (terrain.normal(x, z).y < 0.30) return true;

    const h = terrain.height(x, z);
    const r = 1.7 * scale;

    for ([_][2]f32{ .{ 1, 0 }, .{ 0, 1 }, .{ -1, 0 }, .{ 0, -1 } }) |d| {
        if (@abs(terrain.height(x + d[0] * r, z + d[1] * r) - h) > 4.2 * scale) return true;
    }

    return false;
}

pub fn gather(gpa: std.mem.Allocator) []Plant {
    var g: Grower = .{ .gpa = gpa };

    g.elders();
    g.belt();
    g.saplings();
    var kept: usize = 0;

    for (g.list.items) |tree| {
        if (cliff(tree.x, tree.z, tree.scale)) continue;

        g.list.items[kept] = tree;
        kept += 1;
    }

    g.list.items.len = kept;
    g.young();
    g.hills();

    return g.list.toOwnedSlice(gpa) catch &.{};
}

const Grower = struct {
    gpa: std.mem.Allocator,
    list: std.ArrayList(Plant) = .empty,
    dice: u32 = 0x2f6e_2b1d,

    fn roll(g: *Grower) f32 {
        g.dice ^= g.dice << 13;
        g.dice ^= g.dice >> 17;
        g.dice ^= g.dice << 5;

        return @as(f32, @floatFromInt(g.dice & 0xffff)) / 65535;
    }

    fn range(g: *Grower, lo: f32, hi: f32) f32 {
        return lo + (hi - lo) * g.roll();
    }

    fn add(g: *Grower, file: []const u8, x: f32, y: f32, z: f32, scale: f32) void {
        g.list.append(g.gpa, .{ .file = file, .x = x, .y = y, .z = z, .yaw = g.range(0, std.math.tau), .scale = scale }) catch return;
    }

    fn plant(g: *Grower, file: []const u8, x: f32, z: f32, scale: f32, sink: f32) void {
        const steep = 1 - terrain.normal(x, z).y;

        const at = treeFoot(x, z);

        g.add(file, at.x, at.y - 0.15 * scale - steep * @max(0.8, sink), at.z, scale);
    }

    fn tree(g: *Grower, file: []const u8, x: f32, z: f32, scale: f32, sink: f32) void {
        const at = settle(x, z, scale) orelse return;

        if (!clear(at[0], at[1], 1.0)) return;

        for (g.list.items) |other| {
            const dx = other.x - at[0];
            const dz = other.z - at[1];

            if (dx * dx + dz * dz < 4.4) return;
        }

        g.plant(file, at[0], at[1], scale, sink);
    }

    fn clear(x: f32, z: f32, room: f32) bool {
        for (world.placements) |pl| {
            const info = props.info(pl.kind);
            const wide = switch (info.group) {
                .ground, .bush => 0.2,
                .tree => 1.0,
                else => 0.5 * pl.scale * @max(info.max[0] - info.min[0], info.max[2] - info.min[2]),
            };
            const dx = pl.pos.x - x;
            const dz = pl.pos.z - z;

            if (dx * dx + dz * dz < (wide + room) * (wide + room)) return false;
        }

        return true;
    }

    fn elders(g: *Grower) void {
        g.plant("camp/sapling", 33.6, -76.2, 1.17, 0.9);
        g.plant("camp/tall", 36.9, -76.3, 1.26, 1.3);
        g.plant("camp/sapling", 43.9, -79.4, 0.89, 0.9);
        g.plant("camp/tall", 53.6, -77.0, 1.12, 1.3);
        g.plant("camp/sapling", 55.2, -78.1, 1.05, 0.9);

        const step: f32 = 3.0;
        var z: f32 = -72;

        while (z < 24) : (z += step) {
            var x: f32 = -91;

            while (x < -76) : (x += step) {
                const px = x + g.range(0, step * 0.9);
                const pz = z + g.range(0, step * 0.9);
                const luck = g.roll();
                const pick = g.roll();
                const big = g.roll();
                if (px > -75.8 or luck > 0.74 or fbm(px * 0.08 + 3, pz * 0.08 - 6) < 0.39) continue;

                const front = smooth(-86, -78, px);
                const tall = pick < 0.84 - 0.62 * front;
                g.tree(if (tall) "camp/tall" else "camp/fir", px, pz, 1.04 + 0.28 * big, 1.2);
            }
        }
    }

    fn belt(g: *Grower) void {
        const step: f32 = 2.8;
        var z: f32 = -half + 2;

        while (z < half - 2) : (z += step) {
            var x: f32 = -half + 2;

            while (x < half - 2) : (x += step) {
                const px = x + g.range(0, step * 0.85);
                const pz = z + g.range(0, step * 0.85);
                const luck = g.roll();
                const pick = g.roll();
                const big = g.roll();
                const edge = @max(@abs(px), @abs(pz));

                if (edge < play + 1.2 or edge > half - 2 or (px < -76 and px > -91 and pz > -72 and pz < 24)) continue;

                const steep = 1 - terrain.normal(px, pz).y;
                const h = terrain.height(px, pz);

                if (h < water + 0.7 or steep > 0.74) continue;

                const foot = smooth(46, 9, h);
                const thick = smooth(0.30, 0.56, fbm(px * 0.045 + 31, pz * 0.045 - 12));
                const chance = (0.50 + 0.66 * foot) * (0.74 + 0.50 * thick);

                const glade = smooth(0.36, 0.52, fbm(px * 0.07 - 40, pz * 0.07 + 27));

                if (luck > chance * (0.58 + 0.42 * glade) or !clear(px, pz, 1.0)) continue;

                const front = 1 - smooth(play + 3, play + 11, edge);
                const stand = fbm(px * 0.036 - 8, pz * 0.036 + 21);
                const leafy = foot > 0.7 and stand > 0.62 - 0.08 * front;
                const tall = foot > 0.54 and stand < 0.42 - 0.06 * front;
                const spruce = h > 15 or stand > 0.48 + 0.06 * (pick - 0.5);
                const size = (0.78 + 0.35 * foot + 0.26 * big) * (1 - 0.14 * front);
                if (leafy) {
                    g.tree(if (stand > 0.63) "forest/birch.glb" else "forest/maple.glb", px, pz, 1.22 * size, 1.4);
                } else if (tall) {
                    g.tree("camp/tall", px, pz, size, 1.4);
                } else {
                    g.tree(if (spruce) "camp/fir" else "camp/pine", px, pz, size, 1.6);
                }
            }
        }
    }

    fn saplings(g: *Grower) void {
        const step: f32 = 1.6;
        var z: f32 = -half + 3;

        while (z < half - 3) : (z += step) {
            var x: f32 = -half + 3;

            while (x < half - 3) : (x += step) {
                const px = x + g.range(0, step);
                const pz = z + g.range(0, step);
                const luck = g.roll();
                const big = g.roll();
                const pick = g.roll();
                const edge = @max(@abs(px), @abs(pz));

                if (edge < play - 2.5 or edge > half - 3) continue;

                const steep = 1 - terrain.normal(px, pz).y;
                const h = terrain.height(px, pz);

                if (h < water + 0.7 or steep > 0.54) continue;

                const foot = smooth(20, 8, h);
                const patch = smooth(0.34, 0.58, fbm(px * 0.075 - 14, pz * 0.075 + 5));
                const chance = (0.12 + 0.80 * foot) * (0.42 + 0.85 * patch) * (1 - 0.60 * smooth(0.32, 0.52, steep));

                if (luck > chance or !clear(px, pz, 0.4)) continue;

                if (edge > play + 1 and patch > 0.48 and pick < 0.22) g.tree("camp/sapling", px, pz, 0.68 + 0.43 * big, 0.5);
            }
        }
    }

    fn young(g: *Grower) void {
        const grown = g.list.items.len;
        const step: f32 = 1.9;
        var z: f32 = -half + 2;

        while (z < half - 2) : (z += step) {
            var x: f32 = -half + 2;

            next: while (x < half - 2) : (x += step) {
                const px = x + g.range(0, step * 0.9);
                const pz = z + g.range(0, step * 0.9);
                const luck = g.roll();
                const big = g.roll();
                const pick = g.roll();
                const edge = @max(@abs(px), @abs(pz));

                if (edge < play - 1.5 or edge > half - 2) continue;

                const h = terrain.height(px, pz);
                const steep = 1 - terrain.normal(px, pz).y;
                const drift = smooth(0.34, 0.60, fbm(px * 0.11 + 17, pz * 0.11 - 9));

                if (h < water + 0.9 or steep > 0.82 or luck > 0.30 + 0.50 * drift or !clear(px, pz, 0.6)) continue;

                for (g.list.items[0..grown]) |other| {
                    const dx = other.x - px;
                    const dz = other.z - pz;

                    if (dx * dx + dz * dz < 1.3) continue :next;
                }

                g.plant(if (pick < 0.7) "camp/fir" else "camp/pine", px, pz, (0.30 + 0.34 * big * big) * (0.55 + 0.45 * smooth(play - 1.5, play + 3, edge)), 0.5);
            }
        }
    }

    fn hills(g: *Grower) void {
        for (hillside.ridges[0..2], [_]usize{ 1900, 1250 }, 0..) |r, wanted, k| {
            for (0..wanted) |_| {
                const a = g.range(0, std.math.tau);
                const t = 0.30 + 0.70 * @sqrt(g.roll());
                const big = g.roll();
                const pick = g.roll();

                const p = hillside.treeBase(r, a, t);

                const stand = fbm(p.x * 0.027, p.z * 0.027);
                const scale = (0.92 + 0.31 * big) * (1 + 0.22 * @as(f32, @floatFromInt(k))) * (1 - 0.25 * smooth(0.62, 0.95, t));
                const file = if (stand + pick * 0.06 > 0.46 or t > 0.74) "camp/fir" else "camp/pine";

                g.add(file, p.x, p.y - scale * (0.6 + 0.7 * smooth(0.65, 0.95, t)), p.z, scale);
            }
        }
    }
};
