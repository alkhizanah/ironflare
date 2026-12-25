const std = @import("std");
const shared = @import("shared");

const props = shared.props;
const terrain = shared.terrain;
const world = shared.world;
const Vec3 = shared.math.Vec3;

const cell: f32 = 16;
const max_side: usize = 512;
const pad: f32 = 1;
const gpa = std.heap.page_allocator;

var laid: struct { ptr: usize = 0, len: usize = 0, map: ?terrain.Map = null } = .{};
var usable = false;
var min_x: f32 = 0;
var min_z: f32 = 0;
var nx: usize = 0;
var nz: usize = 0;
var starts: []u32 = &.{};
var items: []u32 = &.{};
var room: []u32 = &.{};
var seen: std.DynamicBitSetUnmanaged = .{};

fn blocks(pl: world.Placement) bool {
    const info = props.info(pl.kind);

    return switch (info.group) {
        .bush, .ground, .road, .street, .car => false,
        else => !info.foliage,
    };
}

fn reachOf(pl: world.Placement) f32 {
    const info = props.info(pl.kind);
    const ex = @max(@abs(info.min[0]), @abs(info.max[0])) * pl.scale;
    const ez = @max(@abs(info.min[2]), @abs(info.max[2])) * pl.scale;

    return @sqrt(ex * ex + ez * ez) + pad * std.math.sqrt2;
}

fn column(at: f32, origin: f32, n: usize) usize {
    return @intFromFloat(std.math.clamp(@floor((at - origin) / cell), 0, @as(f32, @floatFromInt(n - 1))));
}

fn release() void {
    gpa.free(starts);
    gpa.free(items);
    gpa.free(room);
    seen.deinit(gpa);
    starts = &.{};
    items = &.{};
    room = &.{};
    seen = .{};
    usable = false;
}

fn build(all: []const world.Placement) !void {
    if (all.len == 0) return;

    var lo_x: f32 = 1e9;
    var lo_z: f32 = 1e9;
    var hi_x: f32 = -1e9;
    var hi_z: f32 = -1e9;

    for (all) |pl| {
        if (!blocks(pl)) continue;

        const r = reachOf(pl);

        lo_x = @min(lo_x, pl.pos.x - r);
        lo_z = @min(lo_z, pl.pos.z - r);
        hi_x = @max(hi_x, pl.pos.x + r);
        hi_z = @max(hi_z, pl.pos.z + r);
    }

    if (hi_x < lo_x) {
        lo_x = 0;
        lo_z = 0;
        hi_x = 1;
        hi_z = 1;
    }

    min_x = lo_x;
    min_z = lo_z;
    nx = @min(max_side, @as(usize, @intFromFloat(@ceil((hi_x - lo_x) / cell))));
    nz = @min(max_side, @as(usize, @intFromFloat(@ceil((hi_z - lo_z) / cell))));
    starts = try gpa.alloc(u32, nx * nz + 1);
    @memset(starts, 0);
    seen = try .initEmpty(gpa, all.len);
    room = try gpa.alloc(u32, all.len);

    for ([_]bool{ false, true }) |filling| {
        for (all, 0..) |pl, i| {
            if (!blocks(pl)) continue;

            const r = reachOf(pl);

            for (column(pl.pos.z - r, min_z, nz)..column(pl.pos.z + r, min_z, nz) + 1) |z| {
                for (column(pl.pos.x - r, min_x, nx)..column(pl.pos.x + r, min_x, nx) + 1) |x| {
                    const c = z * nx + x;

                    if (filling) items[starts[c]] = @intCast(i);

                    starts[c] += 1;
                }
            }
        }

        if (!filling) {
            var total: u32 = 0;

            for (starts) |*s| {
                const count = s.*;

                s.* = total;
                total += count;
            }

            items = try gpa.alloc(u32, total);
        } else {
            std.mem.copyBackwards(u32, starts[1..], starts[0 .. starts.len - 1]);
            starts[0] = 0;
        }
    }

    usable = true;
}

fn ready() bool {
    const all = world.placements;

    if (laid.ptr != @intFromPtr(all.ptr) or laid.len != all.len or laid.map != terrain.current) {
        release();
        laid = .{ .ptr = @intFromPtr(all.ptr), .len = all.len, .map = terrain.current };
        build(all) catch release();
    }

    return usable;
}

pub const Near = struct {
    idx: ?[]const u32,
    i: usize = 0,

    pub fn next(it: *Near) ?world.Placement {
        const n = if (it.idx) |idx| idx.len else world.placements.len;

        if (it.i >= n) return null;

        defer it.i += 1;

        return world.placements[if (it.idx) |idx| idx[it.i] else it.i];
    }
};

pub fn around(a: Vec3, b: Vec3) Near {
    if (!ready()) return .{ .idx = null };

    var n: usize = 0;

    for (column(@min(a.z, b.z), min_z, nz)..column(@max(a.z, b.z), min_z, nz) + 1) |z| {
        for (column(@min(a.x, b.x), min_x, nx)..column(@max(a.x, b.x), min_x, nx) + 1) |x| {
            const c = z * nx + x;

            for (items[starts[c]..starts[c + 1]]) |i| {
                if (seen.isSet(i)) continue;

                seen.set(i);
                room[n] = i;
                n += 1;
            }
        }
    }

    for (room[0..n]) |i| seen.unset(i);

    return .{ .idx = room[0..n] };
}
