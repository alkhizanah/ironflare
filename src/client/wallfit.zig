const std = @import("std");
const shared = @import("shared");

const map = shared.map;
const props = shared.props;
const world = shared.world;

const gpa = std.heap.page_allocator;
const slab: f32 = 0.6;
const most: usize = 16;
const skew: f32 = 0.08;

fn key(x: f32, z: f32) u64 {
    const a: u32 = @bitCast(@as(i32, @intFromFloat(@round(x * 50))));
    const b: u32 = @bitCast(@as(i32, @intFromFloat(@round(z * 50))));

    return (@as(u64, a) << 32) | b;
}

pub fn fit() void {
    var index: std.AutoHashMap(u64, usize) = .init(gpa);
    defer index.deinit();

    for (world.pieces, 0..) |p, i| switch (p.shape) {
        .box => |b| index.put(key((b.min.x + b.max.x) / 2, (b.min.z + b.max.z) / 2), i) catch return,
        else => {},
    };

    var out: std.ArrayList(map.Piece) = .empty;

    out.appendSlice(gpa, world.pieces) catch return;

    for (world.placements) |pl| {
        const info = props.info(pl.kind);

        if (info.collide != .box or info.group == .rock) continue;

        const s = pl.scale;
        const wide = (info.max[0] - info.min[0]) * s;
        const deep = (info.max[2] - info.min[2]) * s;
        const long = @max(wide, deep);
        const thin = @min(wide, deep);

        if (long < 1.5 or long < thin * 2) continue;

        const c = @cos(pl.yaw);
        const sn = @sin(pl.yaw);

        if (@min(@abs(c), @abs(sn)) < skew) continue;

        const cx = (info.max[0] + info.min[0]) * 0.5 * s;
        const cz = (info.max[2] + info.min[2]) * 0.5 * s;
        const x = pl.pos.x + cx * c + cz * sn;
        const z = pl.pos.z - cx * sn + cz * c;
        const at = index.get(key(x, z)) orelse continue;
        const old = out.items[at];
        const box = old.shape.box;
        const n: usize = @min(most, @as(usize, @intFromFloat(@ceil(long / slab))));
        const part = long / @as(f32, @floatFromInt(n));
        const along: [2]f32 = if (wide >= deep) .{ c, -sn } else .{ sn, c };
        const hx = part * 0.5 * @abs(along[0]) + thin * 0.5 * @abs(along[1]);
        const hz = part * 0.5 * @abs(along[1]) + thin * 0.5 * @abs(along[0]);

        for (0..n) |k| {
            const t = (@as(f32, @floatFromInt(k)) + 0.5) * part - long * 0.5;
            var piece = old;

            piece.shape = .{ .box = .{
                .min = .{ .x = x + along[0] * t - hx, .y = box.min.y, .z = z + along[1] * t - hz },
                .max = .{ .x = x + along[0] * t + hx, .y = box.max.y, .z = z + along[1] * t + hz },
            } };

            if (k == 0) out.items[at] = piece else out.append(gpa, piece) catch return;
        }
    }

    const next = out.toOwnedSlice(gpa) catch return;

    gpa.free(world.pieces);
    world.pieces = next;
    shared.grid.reset();
}
