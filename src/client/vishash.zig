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

pub const Mark = struct {
    sum: f64 = 0,
    count: u64 = 0,

    const slack: f64 = 0.25;

    pub fn add(m: *Mark, value: f32) void {
        m.count += 1;

        var mixed = m.count *% 0x9e3779b97f4a7c15;

        mixed = (mixed ^ (mixed >> 30)) *% 0xbf58476d1ce4e5b9;
        mixed = (mixed ^ (mixed >> 27)) *% 0x94d049bb133111eb;
        mixed ^= mixed >> 31;

        const weight = 1 + @as(f64, @floatFromInt(mixed >> 40)) / (1 << 24);

        m.sum += if (mixed & 1 == 0) value * weight else -value * weight;
    }

    pub fn addVec(m: *Mark, v: Vec3) void {
        for ([_]f32{ v.x, v.y, v.z }) |a| m.add(a);
    }

    pub fn stamp(m: Mark) u64 {
        return @bitCast(m.sum);
    }

    pub fn same(a: u64, b: u64) bool {
        return @abs(@as(f64, @bitCast(a)) - @as(f64, @bitCast(b))) < slack;
    }
};

pub fn cellKey(p: Vec3) i64 {
    const cx: i64 = @intFromFloat(@floor(p.x / cell_size));
    const cz: i64 = @intFromFloat(@floor(p.z / cell_size));

    return (cz + 4096) * 8192 + (cx + 4096);
}

pub fn pieces() u64 {
    var mark: Mark = .{};

    for (world.pieces) |p| {
        const b = p.shape.bounds();

        mark.addVec(b.min);
        mark.addVec(b.max);
    }

    const scan = if (shared.maps.current()) |d| d.scan else false;

    if (scan or BattleGrid.active()) {
        const half = if (BattleGrid.active()) BattleGrid.half else terrain.half;

        for (0..65) |i| {
            for (0..65) |j| {
                const x = -half + half * 2 * @as(f32, @floatFromInt(i)) / 64;
                const z = -half + half * 2 * @as(f32, @floatFromInt(j)) / 64;

                mark.add(terrain.height(x, z));
            }
        }
    }

    return mark.stamp();
}

pub const Group = struct { list: []const world.Placement, kept: bool = true };

pub const Roster = struct {
    spots: []const Vec3 = &.{},
    kept: []const u32 = &.{},

    pub fn deinit(r: Roster, gpa: std.mem.Allocator) void {
        gpa.free(r.spots);
        gpa.free(r.kept);
    }
};

pub fn roster(gpa: std.mem.Allocator, groups: []const Group, kind: usize, spot: *const fn (world.Placement) Vec3) !Roster {
    const Item = struct { at: Vec3, kept: bool };

    var items: std.ArrayList(Item) = .empty;

    defer items.deinit(gpa);

    for (groups) |group| {
        for (group.list) |pl| {
            if (@as(usize, @backingInt(pl.kind)) == kind) try items.append(gpa, .{ .at = spot(pl), .kept = group.kept and !pl.extra });
        }
    }

    std.mem.sort(Item, items.items, {}, struct {
        fn less(_: void, a: Item, b: Item) bool {
            return cellKey(a.at) < cellKey(b.at);
        }
    }.less);

    var spots: std.ArrayList(Vec3) = .empty;
    var kept: std.ArrayList(u32) = .empty;

    errdefer spots.deinit(gpa);
    errdefer kept.deinit(gpa);

    for (items.items, 0..) |item, i| {
        try spots.append(gpa, item.at);

        if (item.kept) try kept.append(gpa, @intCast(i));
    }

    return .{ .spots = try spots.toOwnedSlice(gpa), .kept = try kept.toOwnedSlice(gpa) };
}

const Placed = struct { count: usize, hash: u64 };

fn placed(gpa: std.mem.Allocator) !Placed {
    var mark: Mark = .{};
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

        mark.add(@floatFromInt(i * 16));

        for (spots.items) |p| mark.addVec(p);

        count += spots.items.len;
    }

    return .{ .count = count, .hash = mark.stamp() };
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
    .{ .map = .neon_race, .bin = @embedFile("assets/pvs/neon_race.bin") },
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

        if (made_pieces != world.pieces.len or !Mark.same(made_hash, pieces())) {
            stale += 1;
            std.debug.print("{s}.bin is out of date ({d} pieces, now {d}): run tools/pvs.sh zig-out {s}\n", .{ @tagName(c.map), made_pieces, world.pieces.len, @tagName(c.map) });
        }

        const seen = c.props orelse continue;
        const now = try placed(gpa);
        const made_count = std.mem.readInt(u32, seen[12..16], .little);
        const made_spots = std.mem.readInt(u64, seen[16..24], .little);

        if (made_count != now.count or !Mark.same(made_spots, now.hash)) {
            stale += 1;
            std.debug.print("{s}.props is out of date ({d} props, now {d}): run tools/pvs.sh zig-out {s}\n", .{ @tagName(c.map), made_count, now.count, @tagName(c.map) });
        }
    }

    if (stale > 0) return error.StaleVisibilityFiles;
}
