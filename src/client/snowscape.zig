const std = @import("std");
const shared = @import("shared");
const assets = @import("assets.zig");
const settings = @import("settings.zig");

const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const alpine = shared.maps.alpine;

const names = [_][]const u8{ "twigs", "straw", "stones", "drift", "spruce", "pine", "boulders", "outcrop", "dwarf" };
const Sort = enum { twigs, straw, stones, drift, spruce, pine, boulders, outcrop, dwarf };

const Mark = struct { sort: Sort, x: f32, z: f32, scale: f32 = 1, yaw: f32 = 0 };

const pictured = [_]Mark{
    .{ .sort = .drift, .x = 59.6, .z = -32.6, .scale = 1.05 },
    .{ .sort = .drift, .x = 62.4, .z = -32.7, .scale = 0.9, .yaw = 3.1 },
    .{ .sort = .drift, .x = -56.6, .z = 0.1, .yaw = 1.6 },
    .{ .sort = .drift, .x = -56.7, .z = 7.4, .yaw = 1.5, .scale = 0.9 },
    .{ .sort = .spruce, .x = 78, .z = -36, .scale = 2.2, .yaw = 0.6 },
    .{ .sort = .spruce, .x = 79, .z = -31, .scale = 2.0, .yaw = 2.3 },
    .{ .sort = .spruce, .x = 78, .z = 24, .scale = 2.1, .yaw = 0.6 },
    .{ .sort = .pine, .x = 79.4, .z = 29, .scale = 1.2, .yaw = 3.0 },
    .{ .sort = .spruce, .x = -79, .z = -36, .scale = 2.0, .yaw = 2.3 },
    .{ .sort = .spruce, .x = -80, .z = -41, .scale = 2.2, .yaw = 4.0 },
    .{ .sort = .spruce, .x = -81, .z = -52, .scale = 1.9, .yaw = 5.7 },
    .{ .sort = .boulders, .x = 77.6, .z = 13.4, .scale = 2.4, .yaw = 5.9 },
    .{ .sort = .boulders, .x = 79, .z = 8.4, .scale = 2.0, .yaw = 2.3 },
    .{ .sort = .boulders, .x = -78.4, .z = -50.4, .scale = 2.0, .yaw = 1.3 },
    .{ .sort = .outcrop, .x = -77.6, .z = 60, .scale = 3.0, .yaw = 5.9 },
    .{ .sort = .stones, .x = 5.2, .z = -72.2, .scale = 0.9 },
    .{ .sort = .twigs, .x = 4.9, .z = -71.4, .scale = 1.1 },
    .{ .sort = .twigs, .x = 6.0, .z = -73.6, .scale = 0.9, .yaw = 2 },
    .{ .sort = .twigs, .x = -57.4, .z = -7.0, .scale = 1.0 },
    .{ .sort = .twigs, .x = -58.4, .z = -6.2, .scale = 0.8, .yaw = 1 },
    .{ .sort = .twigs, .x = -61.0, .z = -4.6, .scale = 1.1, .yaw = 2 },
    .{ .sort = .twigs, .x = -62.1, .z = -4.0, .scale = 1.2, .yaw = 3 },
    .{ .sort = .twigs, .x = -63.2, .z = -3.4, .scale = 1.0, .yaw = 4 },
    .{ .sort = .twigs, .x = -64.0, .z = -2.6, .scale = 1.2, .yaw = 5 },
    .{ .sort = .twigs, .x = -54.8, .z = 40.6, .scale = 1.3 },
    .{ .sort = .twigs, .x = -55.4, .z = 41.4, .scale = 1.2, .yaw = 2 },
    .{ .sort = .twigs, .x = -57.6, .z = 42.4, .scale = 1.4, .yaw = 4 },
    .{ .sort = .twigs, .x = -58.4, .z = 42.0, .scale = 1.2, .yaw = 1 },
    .{ .sort = .twigs, .x = -69.0, .z = 43.4, .scale = 1.3, .yaw = 2 },
    .{ .sort = .twigs, .x = -68.0, .z = 47.6, .scale = 1.4, .yaw = 5 },
    .{ .sort = .stones, .x = -68.0, .z = 41.6, .scale = 0.8 },
    .{ .sort = .stones, .x = -66.2, .z = 38.6, .scale = 0.6, .yaw = 2 },
    .{ .sort = .stones, .x = -69.6, .z = 40.0, .scale = 0.9, .yaw = 4 },
    .{ .sort = .twigs, .x = -66.4, .z = -52.4, .scale = 1.4 },
    .{ .sort = .twigs, .x = -67.4, .z = -53.2, .scale = 1.2, .yaw = 2 },
    .{ .sort = .twigs, .x = -69.4, .z = -55.0, .scale = 1.4, .yaw = 4 },
    .{ .sort = .stones, .x = -66.0, .z = -50.0, .scale = 1.3 },
    .{ .sort = .stones, .x = -72.0, .z = -52.0, .scale = 1.4, .yaw = 2 },
    .{ .sort = .stones, .x = 16.9, .z = 11.0, .scale = 0.9 },
    .{ .sort = .stones, .x = 15.6, .z = 10.2, .scale = 0.8, .yaw = 3 },
    .{ .sort = .stones, .x = 18.4, .z = 12.6, .scale = 0.8, .yaw = 5 },
    .{ .sort = .twigs, .x = 16.6, .z = 12.6, .scale = 0.6 },
    .{ .sort = .twigs, .x = 68.2, .z = 13.8, .scale = 1.2 },
    .{ .sort = .twigs, .x = 69.4, .z = 11.4, .scale = 1.3, .yaw = 2 },
    .{ .sort = .stones, .x = 68.6, .z = 9.6, .scale = 1.3, .yaw = 1 },
};

var list: std.ArrayList(world.Placement) = .empty;

pub fn extra() []const world.Placement {
    return if (assets.mobile) &.{} else list.items;
}

pub fn all() []const world.Placement {
    return list.items;
}

pub fn prepare() void {
    list.clearRetainingCapacity();

    if (terrain.current != .alpine) return;

    for ([_][*:0]const u8{ "DF_GROUNDGEN", "DF_LITFILE", "DF_LIGHTBAKE", "DF_PROBEBAKE", "DF_PHONEMODELS", "DF_NOWOODS" }) |name| {
        if (std.c.getenv(name) != null) return;
    }

    var kinds: [names.len]?props.Kind = @splat(null);
    const def = shared.maps.current() orelse return;

    for (def.props, 0..) |info, i| {
        const file = std.mem.sliceTo(info.file, 0);

        for (names, 0..) |name, k| {
            if (std.mem.startsWith(u8, file, "alpine/") and std.mem.eql(u8, file[7..file.len -| 4], name)) kinds[k] = props.localKind(i);
        }
    }

    var p: Sower = .{ .kinds = kinds };

    for (pictured) |m| p.put(m.sort, m.x, m.z, m.yaw, m.scale);

    p.valley();
    p.heights();
    std.log.info("snowscape: {d} extra pieces", .{list.items.len});
}

fn top(x: f32, z: f32) f32 {
    return terrain.height(x, z) + alpine.crag(x, z);
}

fn lean(x: f32, z: f32) f32 {
    const gx = (top(x + 1.1, z) - top(x - 1.1, z)) / 2.2;
    const gz = (top(x, z + 1.1) - top(x, z - 1.1)) / 2.2;

    return 1 / @sqrt(1 + gx * gx + gz * gz);
}

fn foot(sort: Sort, x: f32, z: f32, scale: f32) f32 {
    const reach: f32 = switch (sort) {
        .spruce, .pine => 0.5,
        .boulders, .outcrop => 0.6,
        else => return std.math.floatMax(f32),
    };
    const middle = top(x, z);
    var low = middle;

    for (0..8) |i| {
        const turn = @as(f32, @floatFromInt(i)) * std.math.tau / 8;

        low = @min(low, top(x + @cos(turn) * reach * scale, z + @sin(turn) * reach * scale));
    }

    return @max(low, middle - 0.9 * scale);
}

fn drop(x: f32, z: f32, reach: f32) f32 {
    var low = top(x, z);
    const middle = low;

    for (0..8) |i| {
        const turn = @as(f32, @floatFromInt(i)) * std.math.tau / 8;

        low = @min(low, top(x + @cos(turn) * reach, z + @sin(turn) * reach));
    }

    return middle - low;
}

fn ledge(x: f32, z: f32, scale: f32) [2]f32 {
    const reach = 0.9 * scale;
    var least = drop(x, z, reach);
    var at = [2]f32{ x, z };

    if (least < 0.8 * scale) return at;

    for ([_]f32{ 1.5, 3 }) |far| {
        for (0..8) |i| {
            const turn = @as(f32, @floatFromInt(i)) * std.math.tau / 8;
            const to = [2]f32{ x + @cos(turn) * far, z + @sin(turn) * far };
            const fall = drop(to[0], to[1], reach);

            if (fall >= least) continue;

            least = fall;
            at = to;
        }
    }

    return at;
}

const Sower = struct {
    kinds: [names.len]?props.Kind,
    dice: u32 = 0x2f6e_2b1,

    fn roll(p: *Sower) f32 {
        p.dice ^= p.dice << 13;
        p.dice ^= p.dice >> 17;
        p.dice ^= p.dice << 5;

        return @as(f32, @floatFromInt(p.dice & 0xffff)) / 65535;
    }

    fn put(p: *Sower, sort: Sort, x: f32, z: f32, yaw: f32, scale: f32) void {
        const kind = p.kinds[@backingInt(sort)] orelse return;
        const n = terrain.normal(x, z);
        const slope = @sqrt(@max(1 - n.y * n.y, 0)) / @max(n.y, 0.3);
        const wide: f32 = switch (sort) {
            .drift => 0.5,
            .stones => 0.35,
            .boulders, .outcrop => 0.9,
            .spruce, .pine => 0.25,
            else => 0.2,
        };

        list.append(std.heap.page_allocator, .{
            .kind = kind,
            .pos = .{ .x = x, .y = @min(top(x, z) - slope * wide * scale, foot(sort, x, z, scale)) - 0.02, .z = z },
            .yaw = yaw,
            .scale = scale,
        }) catch return;
    }

    fn valley(p: *Sower) void {
        const step: f32 = 2.6;
        const count: usize = @intFromFloat(@floor(152 / step));

        for (0..count) |j| {
            for (0..count) |i| {
                const x = -76 + (@as(f32, @floatFromInt(i)) + p.roll()) * step;
                const z = -76 + (@as(f32, @floatFromInt(j)) + p.roll()) * step;
                const luck = p.roll();
                const pick = p.roll();
                const size = p.roll();
                const yaw = p.roll() * std.math.tau;
                const rough = 1 - terrain.normal(x, z).y;
                const patch = terrain.smooth(0.44, 0.62, terrain.fbm(x * 0.052 - 13, z * 0.052 + 27));
                const verge = 1 - terrain.smooth(1, 6, alpine.roadGap(x, z));
                const wild = @min(0.07 + 0.6 * patch + 1.8 * rough + 0.25 * verge, 0.8);

                if (luck > wild * 0.62 or !alpine.openSnow(x, z, 0.5)) continue;

                if (pick < 0.34) {
                    p.put(.twigs, x, z, yaw, 0.6 + 0.75 * size);
                } else if (pick < 0.62) {
                    p.put(.straw, x, z, yaw, 0.7 + 0.7 * size);
                } else {
                    p.put(.stones, x, z, yaw, 0.45 + 0.85 * size * size);
                }
            }
        }
    }

    fn heights(p: *Sower) void {
        const step: f32 = 4.4;
        const count: usize = @intFromFloat(@floor(222 / step));

        for (0..count) |j| {
            for (0..count) |i| {
                const x = -111 + (@as(f32, @floatFromInt(i)) + p.roll()) * step;
                const z = -111 + (@as(f32, @floatFromInt(j)) + p.roll()) * step;
                const luck = p.roll();
                const pick = p.roll();
                const size = p.roll();
                const yaw = p.roll() * std.math.tau;
                const out = @max(@abs(x), @abs(z));

                if (out < 76.5 or alpine.roadGap(x, z) < 6) continue;

                const steep = 1 - lean(x, z);
                const stand = terrain.smooth(0.40, 0.60, terrain.fbm(x * 0.034 + 51, z * 0.034 - 8));
                const low = 1 - 0.55 * terrain.smooth(92, 108, out);

                if (steep < 0.34 and luck < 0.06 + 0.52 * stand * low) {
                    const scale = if (pick < 0.80) 1.1 + 1.1 * size else 0.75 + 0.45 * size;
                    const at = ledge(x, z, scale);

                    p.put(if (pick < 0.80) .spruce else .pine, at[0], at[1], yaw, scale);
                } else if (steep < 0.5 and luck > 0.90) {
                    if (pick < 0.6) p.put(.boulders, x, z, yaw, 1.0 + 1.8 * size) else p.put(.outcrop, x, z, yaw, 1.0 + 1.8 * size);
                } else if (steep < 0.4 and luck > 0.72) p.put(.twigs, x, z, yaw, 0.9 + 0.8 * size);
            }
        }
    }
};
