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
    if (1 - terrain.normal(x, z).y > 0.37) return false;

    const h = terrain.height(x, z);

    for ([_][2]f32{ .{ 1, 0 }, .{ 0.7, 0.7 }, .{ 0, 1 }, .{ -0.7, 0.7 }, .{ -1, 0 }, .{ -0.7, -0.7 }, .{ 0, -1 }, .{ 0.7, -0.7 } }) |d| {
        const r = 1.7 * scale;

        if (terrain.height(x + d[0] * r, z + d[1] * r) - h > 2.5 * scale) return false;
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

pub fn gather(gpa: std.mem.Allocator) []Plant {
    var g: Grower = .{ .gpa = gpa };

    g.elders();
    g.belt();
    g.saplings();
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

            if (dx * dx + dz * dz < 1.7) return;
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
        for ([_][3]f32{ .{ 33.6, -76.2, 1.42 }, .{ 36.9, -76.3, 1.30 }, .{ 43.9, -79.4, 1.18 }, .{ 53.6, -77.0, 1.22 }, .{ 55.2, -78.1, 1.08 } }) |e| g.plant("camp/tall", e[0], e[1], e[2], -0.8);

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
                const front = smooth(-86, -78, px);

                if (px > -75.8 or luck > 0.86 or fbm(px * 0.10 + 3, pz * 0.10 - 6) < 0.34) continue;

                if (pick < 0.62) {
                    g.tree("camp/tall", px, pz, 1.12 + 0.42 * big, 1.2);
                } else if (pick < 0.62 + 0.30 * front) {
                    g.tree(if (big < 0.45) "forest/birch.glb" else "forest/maple.glb", px, pz, 0.95 + 0.75 * big, 0.8);
                } else {
                    g.tree("camp/fir", px, pz, 0.85 + 0.55 * big, 1.2);
                }
            }
        }
    }

    fn belt(g: *Grower) void {
        const step: f32 = 2.9;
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

                if (h < water + 0.7 or steep > 0.60) continue;

                const foot = smooth(22, 9, h);
                const thick = smooth(0.30, 0.56, fbm(px * 0.045 + 31, pz * 0.045 - 12));
                const chance = (0.26 + 0.90 * foot) * (0.66 + 0.65 * thick) * (1 - 0.40 * smooth(0.36, 0.58, steep));

                const glade = smooth(0.35, 0.47, fbm(px * 0.115 - 40, pz * 0.115 + 27));

                if (luck > chance * (0.10 + 0.90 * glade) or !clear(px, pz, 1.0)) continue;

                const front = 1 - smooth(play + 3, play + 11, edge);
                const leafy = foot > 0.35 and fbm(px * 0.06 - 8, pz * 0.06 + 21) > 0.47 - 0.14 * front;

                if (leafy and pick < 0.78) {
                    const birch = pick < 0.40;

                    g.tree(if (birch) "forest/birch.glb" else "forest/maple.glb", px, pz, 1.15 + 1.05 * big, 1.4);
                } else {
                    const crest = 1 - foot;

                    const lofty = foot > 0.45 and @mod(pick * 13, 1) < 0.42;

                    if (lofty) {
                        g.tree("camp/tall", px, pz, 0.95 + 0.50 * big, 1.4);
                    } else {
                        g.tree(if (h < 18 and pick < 0.44 + 0.36 * crest) "camp/pine" else "camp/fir", px, pz, (0.66 + 0.80 * big) * (1 - 0.25 * crest) * (1 + 0.50 * foot), 1.6);
                    }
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

                if (edge > play + 1 and pick < 0.30) g.plant("camp/sapling", px, pz, 0.5 + 0.7 * big, 0.5);
            }
        }
    }

    fn hills(g: *Grower) void {
        for (hillside.ridges[0..2], [_]usize{ 1500, 1100 }, 0..) |r, wanted, k| {
            for (0..wanted) |_| {
                const a = g.range(0, std.math.tau);
                const t = 0.30 + 0.70 * @sqrt(g.roll());
                const big = g.roll();
                const pick = g.roll();

                if (!hillside.wooded(r, a, t)) continue;

                const p = hillside.treeBase(r, a, t);

                const scale = (0.85 + 0.65 * big) * (1 + 0.35 * @as(f32, @floatFromInt(k)));
                const high = t > 0.77;
                const file = if (pick < 0.62 or high) "camp/fir" else if (pick < 0.84) "camp/pine" else "forest/maple.glb";

                g.add(file, p.x, p.y - scale * (0.6 + 0.7 * smooth(0.65, 0.95, t)), p.z, scale);
            }
        }
    }
};
