// A tile can omit the vertical skirts at the tail of its shared index buffer
// only when it meets four rendered neighbours sampled at exactly its own LOD.
// The input is one complete quadtree level, in row-major order.
pub fn surrounded(level: []const bool, width: usize, index: usize) bool {
    if (index < width or index + width >= level.len) return false;
    const column = index % width;
    return column != 0 and column + 1 < width and
        level[index - 1] and level[index + 1] and
        level[index - width] and level[index + width];
}

const std = @import("std");

test "skirt neighbours do not wrap at a row boundary" {
    const level: [25]bool = @splat(true);
    for (0..25) |i| {
        const interior = i / 5 > 0 and i / 5 < 4 and i % 5 > 0 and i % 5 < 4;
        try std.testing.expectEqual(interior, surrounded(&level, 5, i));
    }
}

test "missing, culled or differently sampled neighbours retain the skirt" {
    var level: [16]bool = @splat(true);
    for ([_]usize{ 1, 4, 6, 9 }) |adjacent| {
        level[adjacent] = false;
        try std.testing.expect(!surrounded(&level, 4, 5));
        level[adjacent] = true;
    }
    level[0] = false;
    try std.testing.expect(surrounded(&level, 4, 5));
}
