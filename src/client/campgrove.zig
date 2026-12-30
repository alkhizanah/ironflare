const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const settings = @import("settings.zig");

const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const camp = shared.maps.forest;
const K = camp.K;

const play: f32 = 75;
const water: f32 = -0.9;

var list: std.ArrayList(world.Placement) = .empty;

pub fn extra() []const world.Placement {
    return list.items;
}

pub fn prepare() void {
    list.clearRetainingCapacity();

    if (assets.mobile or terrain.current != .forest or settings.map_detail == 0) return;

    for ([_][*:0]const u8{ "DF_GROUNDGEN", "DF_LITFILE", "DF_LIGHTBAKE", "DF_PROBEBAKE", "DF_PHONEMODELS", "DF_NOWOODS" }) |name| {
        if (std.c.getenv(name) != null) return;
    }

    var g: Grower = .{};

    g.meadow();
    g.pads();
    g.fittings();
    std.log.info("campgrove: {d} stones, lilies and small plants", .{list.items.len});
}

const Grower = struct {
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

    fn add(g: *Grower, e: K, x: f32, y: f32, z: f32, scale: f32) void {
        list.append(std.heap.page_allocator, .{ .kind = camp.kindOf(e), .pos = .{ .x = x, .y = y, .z = z }, .yaw = g.range(0, std.math.tau), .scale = scale }) catch return;
    }

    fn plant(g: *Grower, e: K, x: f32, z: f32, scale: f32) void {
        const steep = 1 - terrain.normal(x, z).y;

        const base: f32 = switch (e) {
            .stone => 0.012 * scale,
            .rock, .boulder => (0.24 + 0.75 * steep) * scale,
            else => 0.05 + 0.6 * steep * scale,
        };

        g.add(e, x, terrain.height(x, z) - base, z, scale);
    }

    fn clear(x: f32, z: f32, room: f32) bool {
        for (world.placements) |pl| {
            const info = props.info(pl.kind);
            const wide = switch (info.group) {
                .ground, .bush => 0.2,
                .tree => 1.2,
                else => 0.5 * pl.scale * @max(info.max[0] - info.min[0], info.max[2] - info.min[2]),
            };
            const dx = pl.pos.x - x;
            const dz = pl.pos.z - z;

            if (dx * dx + dz * dz < (wide + room) * (wide + room)) return false;
        }

        return true;
    }

    fn meadow(g: *Grower) void {
        const step: f32 = 1.5;
        var z: f32 = -play + 2;

        while (z < play - 2) : (z += step) {
            var x: f32 = -play + 2;

            while (x < play - 2) : (x += step) {
                const px = x + g.range(0, step);
                const pz = z + g.range(0, step);
                const luck = g.roll();
                const big = g.roll();
                const h = terrain.height(px, pz);

                if (h < water - 0.22 and h > water - 1.02) {
                    if (luck < 0.32 * terrain.smooth(0.46, 0.6, terrain.fbm(px * 0.11 + 3, pz * 0.11 + 9)) and clear(px, pz, 0.9)) g.add(.lily, px, water + 0.03, pz, 0.2 + 0.2 * big);
                    if (luck > 0.955 and h > water - 0.6 and clear(px, pz, 0.4)) g.plant(.rock, px, pz, 0.35 + 0.35 * big);
                    continue;
                }

                if (h < water - 0.22) continue;

                const path = camp.pathDist(px, pz);

                if (h < water + 1.05) {
                    if (path < 2.6) continue;

                    if (luck < 0.24) {
                        if (!clear(px, pz, 0.4)) continue;

                        g.plant(if (luck < 0.03) .boulder else .rock, px, pz, if (luck < 0.03) 0.24 + 0.14 * big else 0.2 + 0.26 * big);

                        if (luck < 0.11 and h < water + 0.48) {
                            const n = terrain.normal(px, pz);
                            const dx = -n.z * 1.5;
                            const dz = n.x * 1.5;

                            g.plant(.rock, px + dx, pz + dz, 0.14 + 0.09 * big);
                            g.plant(.rock, px - dx * 0.8, pz - dz * 0.8, 0.1 + 0.05 * big);
                        }
                    } else if (luck < 0.37 and h > water + 0.2) {
                        g.plant(.fern, px, pz, 0.7 + 0.5 * big);
                    }

                    continue;
                }

                if (path < 1.9) {
                    if (luck < 0.05 and path > 0.9 and terrain.normal(px, pz).y > 0.99) g.plant(.stone, px, pz, 0.18 + 0.22 * big);
                    continue;
                }

                const bloom = terrain.fbm(px * 0.05 + 13, pz * 0.05 - 9);

                if (luck < 0.020) {
                    if (clear(px, pz, 0.4)) g.plant(if (luck < 0.008 or terrain.normal(px, pz).y < 0.99) .rock else .stone, px, pz, if (luck < 0.008) 0.2 + 0.26 * big else 0.24 + 0.22 * big);
                } else if (luck < 0.020 + 0.075 * terrain.smooth(0.46, 0.6, bloom)) {
                    g.plant(.flower, px, pz, 0.55 + 0.5 * big);
                } else if (luck > 0.988) {
                    if (clear(px, pz, 0.5)) g.plant(.fern, px, pz, 0.7 + 0.5 * big);
                }
            }
        }
    }

    fn pads(g: *Grower) void {
        for ([_][2]f32{ .{ 19.6, 30.6 }, .{ 21.4, 33.4 }, .{ 20.4, 27.8 }, .{ 46.4, 27.6 }, .{ 43.6, 30.4 }, .{ 48.6, 31.6 }, .{ 40.4, 27.4 }, .{ 50.6, 40.2 }, .{ 24.2, 44.6 }, .{ -4.2, -40.6 }, .{ -22.4, -45.2 } }) |c| {
            for (0..14) |_| {
                const turn = g.range(0, std.math.tau);
                const out = 2.1 * @sqrt(g.roll());
                const x = c[0] + @cos(turn) * out;
                const z = c[1] + @sin(turn) * out;

                if (terrain.height(x, z) < water - 0.2) g.add(.lily, x, water + 0.03, z, 0.18 + 0.2 * g.roll());
            }
        }
    }

    fn fittings(g: *Grower) void {
        for (0..42) |i| {
            const turn: f32 = @floatFromInt(i);
            const x = -16 + 32 * @mod(turn * 0.618034, 1);
            const z = 66 + 20 * @mod(turn * 0.754878, 1);
            const slope = 1 - terrain.normal(x, z).y;

            if (slope < 0.045 or slope > 0.2 or camp.pathDist(x, z) < 2.8 or !clear(x, z, 0.65)) continue;

            if (i % 3 == 0) g.plant(.bush, x, z, 0.68 + 0.46 * g.roll()) else g.plant(.rock, x, z, 0.32 + 0.21 * g.roll());
        }

        for (0..70) |_| {
            const x = 24.4 + g.range(-3.8, 3.8);
            const z = -32.3 + g.range(-0.8, 0.8);

            g.add(.branch, x, terrain.height(x, z) + 0.005, z, 0.05 + 0.08 * g.roll());
        }

        for ([_][2]f32{ .{ 33.5, -40.6 }, .{ 27.2, -34.6 }, .{ 24.6, -34.9 }, .{ 8.5, -45.5 }, .{ -24.4, -3.2 }, .{ 37.8, -46.4 }, .{ 13.2, -60.5 } }) |p| g.add(.branch, p[0], terrain.height(p[0], p[1]) - 0.02, p[1], 0.3 + 0.3 * g.roll());
    }
};
