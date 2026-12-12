const std = @import("std");

const Allocator = std.mem.Allocator;

fn luminance(p: [4]u8) f32 {
    if (p[3] == 0) return 0;

    const f = std.math.ldexp(@as(f32, 1), @as(i32, p[3]) - 136);

    return (@as(f32, @floatFromInt(p[0])) * 0.2126 + @as(f32, @floatFromInt(p[1])) * 0.7152 + @as(f32, @floatFromInt(p[2])) * 0.0722) * f;
}

pub fn shrink(arena: Allocator, data: []const u8, factor: usize) ![]const u8 {
    var at: usize = 0;
    var width: usize = 0;
    var height: usize = 0;

    while (at < data.len) {
        const end = std.mem.indexOfScalarPos(u8, data, at, '\n') orelse return error.BadHdr;
        const line = data[at..end];

        at = end + 1;

        if (std.mem.startsWith(u8, line, "-Y ")) {
            var it = std.mem.tokenizeScalar(u8, line, ' ');

            _ = it.next();
            height = try std.fmt.parseInt(usize, it.next() orelse return error.BadHdr, 10);

            if (!std.mem.eql(u8, it.next() orelse "", "+X")) return error.BadHdr;

            width = try std.fmt.parseInt(usize, it.next() orelse return error.BadHdr, 10);

            break;
        }
    }

    if (width == 0 or height == 0 or width % factor != 0 or height % factor != 0) return error.BadHdr;

    const pixels = try arena.alloc([4]u8, width * height);

    for (0..height) |y| {
        const row = pixels[y * width ..][0..width];

        if (at + 4 <= data.len and data[at] == 2 and data[at + 1] == 2 and (data[at + 2] & 0x80) == 0) {
            if ((@as(usize, data[at + 2]) << 8 | data[at + 3]) != width) return error.BadHdr;

            at += 4;

            for (0..4) |c| {
                var x: usize = 0;

                while (x < width) {
                    if (at >= data.len) return error.BadHdr;

                    var n: usize = data[at];

                    at += 1;

                    if (n > 128) {
                        n -= 128;

                        if (at >= data.len or x + n > width) return error.BadHdr;

                        for (0..n) |i| row[x + i][c] = data[at];

                        at += 1;
                    } else {
                        if (n == 0 or at + n > data.len or x + n > width) return error.BadHdr;

                        for (0..n) |i| row[x + i][c] = data[at + i];

                        at += n;
                    }

                    x += n;
                }
            }
        } else {
            if (at + width * 4 > data.len) return error.BadHdr;

            for (row, 0..) |*p, x| p.* = data[at + x * 4 ..][0..4].*;

            at += width * 4;
        }
    }

    if (pixels[0][0] == 2 and pixels[0][1] == 2 and pixels[0][2] < 128) return error.AmbiguousHdr;

    const w = width / factor;
    const h = height / factor;
    const head = try std.fmt.allocPrint(arena, "#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {d} +X {d}\n", .{ h, w });
    var out: std.ArrayList(u8) = try .initCapacity(arena, head.len + w * h * 4);

    out.appendSliceAssumeCapacity(head);

    for (0..h) |by| {
        for (0..w) |bx| {
            var best = pixels[by * factor * width + bx * factor];
            var best_lum = luminance(best);

            for (0..factor) |dy| {
                for (0..factor) |dx| {
                    const p = pixels[(by * factor + dy) * width + bx * factor + dx];
                    const l = luminance(p);

                    if (l > best_lum) {
                        best = p;
                        best_lum = l;
                    }
                }
            }

            out.appendSliceAssumeCapacity(&best);
        }
    }

    return out.items;
}
