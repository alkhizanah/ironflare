const std = @import("std");

const tables = [16][8]i16{
    .{ -3, -6, -9, -15, 2, 5, 8, 14 },
    .{ -3, -7, -10, -13, 2, 6, 9, 12 },
    .{ -2, -5, -8, -13, 1, 4, 7, 12 },
    .{ -2, -4, -6, -13, 1, 3, 5, 12 },
    .{ -3, -6, -8, -12, 2, 5, 7, 11 },
    .{ -3, -7, -9, -11, 2, 6, 8, 10 },
    .{ -4, -7, -8, -11, 3, 6, 7, 10 },
    .{ -3, -5, -8, -11, 2, 4, 7, 10 },
    .{ -2, -6, -8, -10, 1, 5, 7, 9 },
    .{ -2, -5, -8, -10, 1, 4, 7, 9 },
    .{ -2, -4, -8, -10, 1, 3, 7, 9 },
    .{ -2, -5, -7, -10, 1, 4, 6, 9 },
    .{ -3, -4, -7, -10, 2, 3, 6, 9 },
    .{ -1, -2, -3, -10, 0, 1, 2, 9 },
    .{ -4, -6, -8, -9, 3, 5, 7, 8 },
    .{ -3, -5, -7, -9, 2, 4, 6, 8 },
};
const flat_table = 13;
const flat_code = 4;

const Block = @Vector(16, i16);
const Wide = @Vector(16, i32);

fn steps(base: i16, gain: i16, table: usize) [8]i16 {
    var out: [8]i16 = undefined;

    for (tables[table], &out) |offset, *value| value.* = std.math.clamp(base + offset * gain, 0, 255);

    return out;
}

fn block(pixels: [16]i16) [8]u8 {
    const p: Block = pixels;
    const low = @reduce(.Min, p);
    const high = @reduce(.Max, p);
    var base = low;
    var gain: i16 = 1;
    var table: usize = flat_table;

    if (low != high) {
        var least: i32 = std.math.maxInt(i32);

        for (tables, 0..) |offsets, t| {
            const reach = offsets[7] - offsets[3];
            const g = std.math.clamp(@divTrunc(high - low + @divTrunc(reach, 2), reach), 1, 15);
            const b = std.math.clamp(@divTrunc(low + high + g + 1, 2), 0, 255);
            var near: Block = @splat(255);

            for (steps(b, g, t)) |value| near = @min(near, @as(Block, @intCast(@abs(p - @as(Block, @splat(value))))));

            const wide: Wide = near;
            const miss = @reduce(.Add, wide * wide);

            if (miss < least) {
                least = miss;
                base = b;
                gain = g;
                table = t;
            }
        }
    }

    const values = steps(base, gain, table);
    var codes: u48 = 0;

    for (pixels) |pixel| {
        var pick: usize = flat_code;

        for (values, 0..) |value, k| {
            if (@abs(pixel - value) < @abs(pixel - values[pick])) pick = k;
        }

        codes = (codes << 3) | @as(u48, @intCast(pick));
    }

    var out: [8]u8 = undefined;

    out[0] = @intCast(base);
    out[1] = @as(u8, @intCast(gain)) << 4 | @as(u8, @intCast(table));
    std.mem.writeInt(u48, out[2..8], codes, .big);

    return out;
}

pub fn bytes(side: usize) usize {
    const across = @max(side / 4, 1);

    return across * across * 8;
}

pub fn rows(pixels: []const u8, side: usize, out: []u8, from: usize, to: usize) void {
    const across = @max(side / 4, 1);

    for (from..to) |by| {
        for (0..across) |bx| {
            var cell: [16]i16 = undefined;

            for (&cell, 0..) |*value, i| value.* = pixels[@min(by * 4 + i % 4, side - 1) * side + @min(bx * 4 + i / 4, side - 1)];

            out[(by * across + bx) * 8 ..][0..8].* = block(cell);
        }
    }
}

pub fn encode(pixels: []const u8, side: usize, out: []u8) void {
    rows(pixels, side, out, 0, @max(side / 4, 1));
}
