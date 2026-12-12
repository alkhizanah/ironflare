const std = @import("std");

const Io = std.Io;
const Allocator = std.mem.Allocator;

const png_signature = "\x89PNG\r\n\x1a\n";

const Png = struct {
    width: usize,
    height: usize,
    bpp: usize,
    color: u8,
    raw: []u8,
};

fn inflate(arena: Allocator, data: []const u8) ![]u8 {
    var in: Io.Reader = .fixed(data);
    const window = try arena.alloc(u8, std.compress.flate.max_window_len);
    var d: std.compress.flate.Decompress = .init(&in, .zlib, window);

    return d.reader.allocRemaining(arena, .unlimited);
}

fn deflate(arena: Allocator, data: []const u8) ![]u8 {
    var out: Io.Writer.Allocating = try .initCapacity(arena, data.len + 64);
    const window = try arena.alloc(u8, std.compress.flate.max_window_len);
    var c: std.compress.flate.Compress = try .init(&out.writer, window, .zlib, .best);

    try c.writer.writeAll(data);
    try c.finish();

    return out.written();
}

fn paeth(a: u8, b: u8, c: u8) u8 {
    const p: i16 = @as(i16, a) + b - c;
    const pa = @abs(p - a);
    const pb = @abs(p - b);
    const pc = @abs(p - c);

    if (pa <= pb and pa <= pc) return a;
    if (pb <= pc) return b;

    return c;
}

fn decodePng(arena: Allocator, data: []const u8) !Png {
    if (data.len < 8 or !std.mem.eql(u8, data[0..8], png_signature)) return error.NotPng;

    var at: usize = 8;
    var idat: std.ArrayList(u8) = .empty;
    var png: Png = undefined;
    var have_header = false;

    while (at + 12 <= data.len) {
        const len = std.mem.readInt(u32, data[at..][0..4], .big);
        const n = len;
        const kind = data[at + 4 .. at + 8];

        if (at + 12 + n > data.len) return error.BadPng;

        const body = data[at + 8 .. at + 8 + n];

        if (std.mem.eql(u8, kind, "IHDR")) {
            if (body.len != 13 or body[8] != 8 or body[10] != 0 or body[11] != 0 or body[12] != 0) return error.UnsupportedPng;

            png.width = std.mem.readInt(u32, body[0..4], .big);
            png.height = std.mem.readInt(u32, body[4..8], .big);
            png.color = body[9];
            png.bpp = switch (body[9]) {
                0, 3 => 1,
                4 => 2,
                2 => 3,
                6 => 4,
                else => return error.UnsupportedPng,
            };
            have_header = true;
        } else if (std.mem.eql(u8, kind, "IDAT")) {
            try idat.appendSlice(arena, body);
        }

        at += 12 + n;
    }

    if (!have_header) return error.BadPng;

    const stream = try inflate(arena, idat.items);
    const row = png.width * png.bpp;

    if (stream.len != (row + 1) * png.height) return error.BadPng;

    png.raw = try arena.alloc(u8, row * png.height);

    for (0..png.height) |y| {
        const f = stream[y * (row + 1)];
        const src = stream[y * (row + 1) + 1 ..][0..row];
        const dst = png.raw[y * row ..][0..row];
        const prev: ?[]const u8 = if (y > 0) png.raw[(y - 1) * row ..][0..row] else null;

        for (dst, src, 0..) |*d, x, i| {
            const a: u8 = if (i >= png.bpp) dst[i - png.bpp] else 0;
            const b: u8 = if (prev) |p| p[i] else 0;
            const c: u8 = if (prev != null and i >= png.bpp) prev.?[i - png.bpp] else 0;

            d.* = switch (f) {
                0 => x,
                1 => x +% a,
                2 => x +% b,
                3 => x +% @as(u8, @intCast((@as(u16, a) + b) / 2)),
                4 => x +% paeth(a, b, c),
                else => return error.BadPng,
            };
        }
    }

    return png;
}

fn filterRows(arena: Allocator, png: Png) ![]u8 {
    const row = png.width * png.bpp;
    const out = try arena.alloc(u8, (row + 1) * png.height);
    const trial = try arena.alloc(u8, row);

    for (0..png.height) |y| {
        const cur = png.raw[y * row ..][0..row];
        const prev: ?[]const u8 = if (y > 0) png.raw[(y - 1) * row ..][0..row] else null;
        const dst = out[y * (row + 1) ..][0 .. row + 1];
        var best_cost: u64 = std.math.maxInt(u64);
        const filters: []const u8 = if (png.color == 3) &.{0} else &.{ 0, 1, 2, 3, 4 };

        for (filters) |f| {
            var cost: u64 = 0;

            for (trial, cur, 0..) |*t, x, i| {
                const a: u8 = if (i >= png.bpp) cur[i - png.bpp] else 0;
                const b: u8 = if (prev) |p| p[i] else 0;
                const c: u8 = if (prev != null and i >= png.bpp) prev.?[i - png.bpp] else 0;

                t.* = switch (f) {
                    0 => x,
                    1 => x -% a,
                    2 => x -% b,
                    3 => x -% @as(u8, @intCast((@as(u16, a) + b) / 2)),
                    else => x -% paeth(a, b, c),
                };
                cost += @abs(@as(i8, @bitCast(t.*)));
            }

            if (cost < best_cost) {
                best_cost = cost;
                dst[0] = f;
                @memcpy(dst[1..], trial);
            }
        }
    }

    return out;
}

fn putChunk(list: *std.ArrayList(u8), arena: Allocator, kind: []const u8, body: []const u8) !void {
    var b: [4]u8 = undefined;
    var crc: std.hash.Crc32 = .init();

    std.mem.writeInt(u32, &b, @intCast(body.len), .big);
    try list.appendSlice(arena, &b);
    try list.appendSlice(arena, kind);
    try list.appendSlice(arena, body);
    crc.update(kind);
    crc.update(body);
    std.mem.writeInt(u32, &b, crc.final(), .big);
    try list.appendSlice(arena, &b);
}

pub fn crunch(arena: Allocator, data: []const u8) !?[]const u8 {
    const png = try decodePng(arena, data);
    const idat = try deflate(arena, try filterRows(arena, png));
    var out: std.ArrayList(u8) = .empty;
    var at: usize = 8;
    var wrote = false;

    try out.appendSlice(arena, png_signature);

    while (at + 12 <= data.len) {
        const n = std.mem.readInt(u32, data[at..][0..4], .big);
        const kind = data[at + 4 .. at + 8];
        const body = data[at + 8 .. at + 8 + n];

        at += 12 + n;

        if (std.mem.eql(u8, kind, "IDAT")) {
            if (!wrote) try putChunk(&out, arena, "IDAT", idat);

            wrote = true;

            continue;
        }

        try putChunk(&out, arena, kind, body);
    }

    if (out.items.len >= data.len) return null;

    const check = try decodePng(arena, out.items);

    if (!std.mem.eql(u8, check.raw, png.raw)) return error.Mismatch;

    return out.items;
}
