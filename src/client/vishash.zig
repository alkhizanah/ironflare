const std = @import("std");
const shared = @import("shared");

const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const Vec3 = shared.math.Vec3;

pub const cell_size: f32 = 32;

pub const BattleGrid = struct {
    pub const half: f32 = 1216;
    pub const cell: f32 = 64;
    pub const side: usize = @intFromFloat(2 * half / cell);
    pub const max_height: f32 = 7;

    pub fn active() bool {
        return terrain.current == .battle_island or terrain.current == .battle_volcano;
    }
};

pub fn cellKey(p: Vec3) i64 {
    const cx: i64 = @intFromFloat(@floor(p.x / cell_size));
    const cz: i64 = @intFromFloat(@floor(p.z / cell_size));

    return (cz + 4096) * 8192 + (cx + 4096);
}

pub fn pieces() u64 {
    var h = std.hash.Wyhash.init(7);

    for (world.pieces) |p| {
        const b = p.shape.bounds();

        h.update(std.mem.asBytes(&b));
    }

    const scan = if (shared.maps.current()) |d| d.scan else false;

    if (scan or BattleGrid.active()) {
        const half = if (BattleGrid.active()) BattleGrid.half else terrain.half;

        for (0..65) |i| {
            for (0..65) |j| {
                const x = -half + half * 2 * @as(f32, @floatFromInt(i)) / 64;
                const z = -half + half * 2 * @as(f32, @floatFromInt(j)) / 64;
                const y = @round(terrain.height(x, z) * 4);

                h.update(std.mem.asBytes(&y));
            }
        }
    }

    return h.final();
}

const Placed = struct { count: usize, hash: u64 };

fn placed(gpa: std.mem.Allocator) !Placed {
    var h = std.hash.Wyhash.init(11);
    var count: usize = 0;
    var spots: std.ArrayList(Vec3) = .empty;

    defer spots.deinit(gpa);

    for (0..props.kind_capacity) |i| {
        spots.clearRetainingCapacity();

        for ([_][]const world.Placement{ world.placements, world.scenery }) |group| {
            for (group) |pl| {
                if (@as(usize, @backingInt(pl.kind)) == i) try spots.append(gpa, pl.pos);
            }
        }

        if (spots.items.len == 0) continue;
        if (std.mem.startsWith(u8, props.info(@fromBackingInt(@intCast(i))).file, "prism/glass_pane")) continue;

        std.mem.sort(Vec3, spots.items, {}, struct {
            fn less(_: void, a: Vec3, b: Vec3) bool {
                return cellKey(a) < cellKey(b);
            }
        }.less);

        h.update(std.mem.asBytes(&i));
        h.update(std.mem.sliceAsBytes(spots.items));
        count += spots.items.len;
    }

    return .{ .count = count, .hash = h.final() };
}

const Checked = struct { map: terrain.Map, bin: []const u8, props: ?[]const u8 = null };

const checked = [_]Checked{
    .{ .map = .battle_island, .bin = @embedFile("assets/pvs/battle_island.bin") },
    .{ .map = .battle_volcano, .bin = @embedFile("assets/pvs/battle_volcano.bin") },
    .{ .map = .desert, .bin = @embedFile("assets/pvs/desert.bin"), .props = @embedFile("assets/pvs/desert.props") },
    .{ .map = .islands, .bin = @embedFile("assets/pvs/islands.bin"), .props = @embedFile("assets/pvs/islands.props") },
    .{ .map = .japan, .bin = @embedFile("assets/pvs/japan.bin"), .props = @embedFile("assets/pvs/japan.props") },
    .{ .map = .alpine, .bin = @embedFile("assets/pvs/alpine.bin") },
    .{ .map = .construction, .bin = @embedFile("assets/pvs/construction.bin") },
    .{ .map = .forest, .bin = @embedFile("assets/pvs/forest.bin") },
    .{ .map = .neon, .bin = @embedFile("assets/pvs/neon.bin") },
    .{ .map = .forest_race, .bin = @embedFile("assets/pvs/forest_race.bin") },
    .{ .map = .desert_race, .bin = @embedFile("assets/pvs/desert_race.bin") },
};

test "visibility files match the maps" {
    const gpa = std.heap.page_allocator;
    var stale: usize = 0;

    for (checked) |c| {
        terrain.current = c.map;
        terrain.configure();
        world.build(gpa);

        defer world.reset(gpa);

        if (BattleGrid.active()) {
            @import("wallfit.zig").fit();
            const cells = BattleGrid.side * BattleGrid.side;
            const stride = ((cells + 63) / 64) * 8;

            try std.testing.expectEqual(24 + cells * stride, c.bin.len);
            try std.testing.expectEqual(@as(u32, 0x31535650), std.mem.readInt(u32, c.bin[0..4], .little));
            try std.testing.expectEqual(BattleGrid.side, std.mem.readInt(u32, c.bin[4..8], .little));
            try std.testing.expectEqual(-BattleGrid.half, @as(f32, @bitCast(std.mem.readInt(u32, c.bin[8..12], .little))));
            for (0..cells) |i| {
                const row = c.bin[24 + i * stride ..][0..stride];
                try std.testing.expect(row[i / 8] & (@as(u8, 1) << @intCast(i % 8)) != 0);
            }
        }

        const made_pieces = std.mem.readInt(u32, c.bin[12..16], .little);
        const made_hash = std.mem.readInt(u64, c.bin[16..24], .little);

        if (made_pieces != world.pieces.len or made_hash != pieces()) {
            stale += 1;
            std.debug.print("{s}.bin is out of date ({d} pieces, now {d}): run tools/pvs.sh zig-out {s}\n", .{ @tagName(c.map), made_pieces, world.pieces.len, @tagName(c.map) });
        }

        const seen = c.props orelse continue;
        const now = try placed(gpa);
        const made_count = std.mem.readInt(u32, seen[12..16], .little);
        const made_spots = std.mem.readInt(u64, seen[16..24], .little);

        if (made_count != now.count or made_spots != now.hash) {
            stale += 1;
            std.debug.print("{s}.props is out of date ({d} props, now {d}): run tools/pvs.sh zig-out {s}\n", .{ @tagName(c.map), made_count, now.count, @tagName(c.map) });
        }
    }

    if (stale > 0) return error.StaleVisibilityFiles;
}
