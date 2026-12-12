const std = @import("std");
const terrain = @import("terrain.zig");
const props = @import("props.zig");
const world = @import("world.zig");

const cell: f32 = 8;
const side: usize = 80;
const mass_rise: f32 = 0.36;
const prop_rise: f32 = 0.2;

const Patch = struct {
    x: f32 = 0,
    z: f32 = 0,
    c: f32 = 1,
    s: f32 = 0,
    lo_x: f32,
    hi_x: f32,
    lo_z: f32,
    hi_z: f32,
    top: f32,

    fn covers(p: Patch, x: f32, z: f32) bool {
        const dx = x - p.x;
        const dz = z - p.z;
        const lx = dx * p.c - dz * p.s;
        const lz = dx * p.s + dz * p.c;

        return lx >= p.lo_x and lx <= p.hi_x and lz >= p.lo_z and lz <= p.hi_z;
    }
};

var patches: []Patch = &.{};
var starts: []u32 = &.{};
var items: []u32 = &.{};

pub fn reset(gpa: std.mem.Allocator) void {
    gpa.free(patches);
    gpa.free(starts);
    gpa.free(items);
    patches = &.{};
    starts = &.{};
    items = &.{};
}

fn column(v: f32) usize {
    const half: f32 = cell * side / 2;
    const last: f32 = side - 1;

    return @intFromFloat(std.math.clamp(@floor((v + half) / cell), 0, last));
}

fn range(p: Patch) [4]usize {
    const rx = @max(@abs(p.lo_x), @abs(p.hi_x));
    const rz = @max(@abs(p.lo_z), @abs(p.hi_z));
    const ex = @abs(p.c) * rx + @abs(p.s) * rz;
    const ez = @abs(p.s) * rx + @abs(p.c) * rz;

    if (p.x == 0 and p.z == 0 and p.s == 0) return .{ column(p.lo_x), column(p.hi_x), column(p.lo_z), column(p.hi_z) };

    return .{ column(p.x - ex), column(p.x + ex), column(p.z - ez), column(p.z + ez) };
}

pub fn build(gpa: std.mem.Allocator) void {
    reset(gpa);

    var found: std.ArrayList(Patch) = .empty;

    defer found.deinit(gpa);

    for (world.structures) |s| {
        switch (s.tone) {
            .blob, .blob_soft, .marking, .paint_line, .scuff, .f_stain, .f_line => continue,
            else => {},
        }

        const rise = s.max.y - terrain.height((s.min.x + s.max.x) * 0.5, (s.min.z + s.max.z) * 0.5);

        if (rise <= 0 or rise > mass_rise or s.max.y - s.min.y > mass_rise) continue;

        found.append(gpa, .{ .lo_x = s.min.x, .hi_x = s.max.x, .lo_z = s.min.z, .hi_z = s.max.z, .top = s.max.y }) catch return;
    }

    for (world.placements) |pl| {
        const info = props.info(pl.kind);

        if (info.collide != .none or info.foliage) continue;

        const w = (info.max[0] - info.min[0]) * pl.scale;
        const d = (info.max[2] - info.min[2]) * pl.scale;
        const top = pl.pos.y + info.max[1] * pl.scale;
        const rise = top - terrain.height(pl.pos.x, pl.pos.z);

        if ((info.max[1] - info.min[1]) * pl.scale > prop_rise or w * d < 3 or rise <= 0 or rise > prop_rise) continue;

        found.append(gpa, .{ .x = pl.pos.x, .z = pl.pos.z, .c = @cos(pl.yaw), .s = @sin(pl.yaw), .lo_x = info.min[0] * pl.scale, .hi_x = info.max[0] * pl.scale, .lo_z = info.min[2] * pl.scale, .hi_z = info.max[2] * pl.scale, .top = top }) catch return;
    }

    patches = found.toOwnedSlice(gpa) catch return;

    const counts = gpa.alloc(u32, side * side + 1) catch return;

    @memset(counts, 0);

    for (patches) |p| {
        const r = range(p);

        for (r[2]..r[3] + 1) |z| {
            for (r[0]..r[1] + 1) |x| counts[z * side + x + 1] += 1;
        }
    }

    for (1..counts.len) |i| counts[i] += counts[i - 1];

    const list = gpa.alloc(u32, counts[counts.len - 1]) catch return gpa.free(counts);
    var fill: [side * side]u32 = undefined;

    @memcpy(&fill, counts[0 .. side * side]);

    for (patches, 0..) |p, i| {
        const r = range(p);

        for (r[2]..r[3] + 1) |z| {
            for (r[0]..r[1] + 1) |x| {
                list[fill[z * side + x]] = @intCast(i);
                fill[z * side + x] += 1;
            }
        }
    }

    starts = counts;
    items = list;
}

pub fn height(x: f32, z: f32, ceiling: f32) ?f32 {
    if (starts.len == 0) return null;

    const at = column(z) * side + column(x);
    var best: ?f32 = null;

    for (items[starts[at]..starts[at + 1]]) |i| {
        const p = patches[i];

        if (p.top <= ceiling and p.top > (best orelse -1e9) and p.covers(x, z)) best = p.top;
    }

    return best;
}
