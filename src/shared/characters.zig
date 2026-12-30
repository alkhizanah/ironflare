const std = @import("std");

pub const wire_ids = [_]u8{ 0, 2, 4, 5, 6, 7, 8, 9 };

const positions = blk: {
    var table: [wire_ids[wire_ids.len - 1] + 1]u8 = @splat(0);
    for (wire_ids, 0..) |id, i| table[id] = @intCast(i);
    break :blk table;
};

pub fn index(id: u8) u8 {
    return if (id < positions.len) positions[id] else 0;
}

pub fn normalize(id: u8) u8 {
    return wire_ids[index(id)];
}

pub fn bot(slot: usize) u8 {
    return wire_ids[slot % wire_ids.len];
}

test "active characters keep their original IDs and fill bot seats in order" {
    for (0..256) |i| {
        const id: u8 = @intCast(i);
        const expected = switch (id) {
            0, 2, 4...9 => id,
            else => 0,
        };
        try std.testing.expectEqual(expected, normalize(id));
        try std.testing.expectEqual(expected, wire_ids[index(id)]);
        try std.testing.expectEqual(i % wire_ids.len, index(bot(i)));
    }
}
