const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const cache = @import("materialcache.zig");
const eac = @import("eac.zig");
const glproc = @import("glproc.zig");
const jobs = @import("jobs.zig");
const matlib = @import("matlib.zig");

extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glPixelStorei(name: c_uint, value: c_int) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;

const array: c_uint = 0x8C1A;
const r8: c_uint = 0x8229;
const r11: c_uint = 0x9270;
const red: c_uint = 0x1903;
const unsigned_byte: c_uint = 0x1401;

const size = matlib.size;
const side = matlib.side;
const levels = std.math.log2_int(usize, side) + 1;
const chain = span(false);
const road_cracks = @embedFile("assets/textures/road_cracks.r8");
const road_scan = "tracks/detail.png";
const version = if (assets.mobile) 8 else 9;

fn levelSide(level: usize) usize {
    return side >> @intCast(level);
}

fn levelBytes(small: bool, level: usize) usize {
    const n = levelSide(level);

    return if (small) eac.bytes(n) else n * n;
}

fn span(small: bool) usize {
    var total: usize = 0;

    for (0..levels) |level| total += levelBytes(small, level);

    return total;
}

const Aside = struct {
    pixels: []u8,
    stamp: u64,
    reading: bool,
    hit: bool = false,
    thread: ?std.Thread = null,
    done: std.atomic.Value(bool) = .init(false),

    fn begin(aside: *Aside) void {
        aside.thread = std.Thread.spawn(.{}, run, .{aside}) catch null;

        if (aside.thread == null) aside.run();
    }

    fn run(aside: *Aside) void {
        if (aside.reading) aside.hit = cache.read(aside.pixels, aside.stamp) else cache.write(aside.pixels, aside.stamp);

        aside.done.store(true, .release);
    }

    fn finish(aside: *Aside, beat: *Beat) void {
        const thread = aside.thread orelse return;

        while (!aside.done.load(.acquire)) {
            beat.pace();
            rl.WaitTime(0.004);
        }

        thread.join();
        beat.pace();
    }
};

const Beat = struct {
    last: f64,
    longest: f64 = 0,

    fn pace(beat: *Beat) void {
        beat.longest = @max(beat.longest, rl.GetTime() - beat.last);
        assets.pace();
        beat.last = rl.GetTime();
    }
};

const Work = struct {
    files: [matlib.slices][]const u8 = @splat(&.{}),
    scan: []const u8 = &.{},
    out: []u8,
    small: bool,
    next: std.atomic.Value(usize) = .init(0),
    done: std.atomic.Value(usize) = .init(0),
    failed: std.atomic.Value(bool) = .init(false),

    fn serve(work: *Work) void {
        while (true) {
            const l = work.next.fetchAdd(1, .monotonic);

            if (l >= matlib.slices) return;

            work.run(l);
            _ = work.done.fetchAdd(1, .release);
        }
    }

    fn build(work: *Work, beat: *Beat) void {
        var crew: [16]std.Thread = undefined;
        var hired: usize = 0;

        while (hired < @min(jobs.threads(), crew.len)) : (hired += 1) {
            crew[hired] = std.Thread.spawn(.{}, serve, .{work}) catch break;
        }

        if (hired == 0) work.serve();

        while (work.done.load(.acquire) < matlib.slices) {
            beat.pace();
            rl.WaitTime(0.004);
        }

        for (crew[0..hired]) |thread| thread.join();
    }

    fn run(work: *Work, l: usize) void {
        const stride = span(work.small);
        const out = work.out[l * stride ..][0..stride];
        const pixels = if (work.small) std.heap.page_allocator.alloc(u8, chain) catch {
            work.failed.store(true, .monotonic);
            @memset(out, 0);

            return;
        } else out;

        defer if (work.small) std.heap.page_allocator.free(pixels);

        if (!work.fill(l, pixels)) work.failed.store(true, .monotonic);
        if (!work.small) return;

        var from: usize = 0;
        var to: usize = 0;

        for (0..levels) |level| {
            eac.encode(pixels[from..], levelSide(level), out[to..]);
            from += levelBytes(false, level);
            to += levelBytes(true, level);
        }
    }

    fn fill(work: *const Work, l: usize, pixels: []u8) bool {
        const top = pixels[0 .. side * side];

        if (matlib.sources[l] == .art) {
            const ok = decode(work.files[l], top, matlib.sources[l].art);

            if (!ok) @memset(top, 128);

            shrink(pixels, 1);

            return ok;
        }

        if (matlib.paintWear(l, top)) {
            shrink(pixels, 1);

            return true;
        }

        const half = pixels[side * side ..][0 .. size * size];

        matlib.paint(l, half);

        const race = l == matlib.forest_asphalt_slice or l == matlib.frontier_chipseal_slice;
        const paved = l == matlib.asphalt_layer;
        const ok = !paved or aggregate(half, top, work.scan);

        if (race and !assets.mobile) scanCubic(half, top) else widen(half, top, !assets.mobile and paved and ok);
        shrink(pixels, if (race) 1 else 2);

        return ok;
    }
};

const Steel = enum { metal, paintmetal, rustplate };

fn speck(x: usize, y: usize) i32 {
    const h = @as(u32, @intCast(x)) *% 374761393 +% @as(u32, @intCast(y)) *% 668265263;

    return @as(i32, @intCast(((h ^ (h >> 13)) *% 1274126177) >> 28)) - 7;
}

fn finishSteel(kind: Steel, src: []const u8, out: []u8) void {
    for (0..side) |y| {
        const up = ((y + side - 2) % side) * side;
        const down = ((y + 2) % side) * side;

        for (0..side) |x| {
            const i = y * side + x;
            const left = (x + side - 2) % side;
            const right = (x + 2) % side;
            const tone: i32 = src[i];
            const nw: i32 = src[up + left];
            const se: i32 = src[down + right];
            const edge = 4 * tone - nw - se - src[up + right] - src[down + left];
            const slope = se - nw;
            const grain = speck(x, y);
            const relief = switch (kind) {
                .metal => blk: {
                    const u = (2 * x + y + (y & 1)) % side;
                    const v = (2 * y + side - x + (x & 1)) % side;
                    const zinc = speck(u / 8, v / 8);

                    break :blk @divTrunc(edge, 4) + @divTrunc(slope, 2) + @divTrunc(3 * (grain + zinc - 1), 2);
                },
                .paintmetal => blk: {
                    const chip = std.math.clamp((116 - tone) * 3, 0, 34);
                    const lip = std.math.clamp((116 - nw) * 3, 0, 30);

                    break :blk tone - 126 + @divTrunc(edge, 6) + @divTrunc(slope + grain, 2) + lip - chip;
                },
                .rustplate => @divTrunc(tone - 128, 4) + @divTrunc(edge, 10) + @divTrunc(slope, 3) + @divTrunc(grain, 2),
            };

            out[i] = @intCast(std.math.clamp(tone + relief, 60, 190));
        }
    }
}

fn decode(data: []const u8, out: []u8, name: []const u8) bool {
    if (data.len == 0) return false;

    var image = rl.LoadImageFromMemory(".jpg", data.ptr, @intCast(data.len));

    if (image.data == null) return false;

    defer rl.UnloadImage(image);

    if (image.width != side or image.height != side) return false;
    if (image.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE);
    if (image.data == null) return false;

    const gray: [*]const u8 = @ptrCast(image.data);

    if (std.meta.stringToEnum(Steel, name)) |kind| {
        finishSteel(kind, gray[0 .. side * side], out);
    } else {
        @memcpy(out, gray[0 .. side * side]);
    }

    return true;
}

fn grainBand(rgba: [*]const u8, top: []u8) void {
    const row = side * 2 * 4;

    for (0..size * size) |i| {
        const p = (i / size) * 4 * row + (i % size) * 16;
        const start = (i / size) * 2 * side + (i % size) * 2;
        var sample: [4]i32 = undefined;
        var total: i32 = 0;

        for (&sample, 0..) |*dst, j| {
            const at = p + (j / 2) * 2 * row + (j % 2) * 8;
            const sum = @as(i32, rgba[at]) + rgba[at + 4] + rgba[at + row] + rgba[at + row + 4];

            dst.* = @divTrunc(sum + 2, 4);
            total += dst.*;
        }

        const mean = @divTrunc(total + 2, 4);

        for (sample, 0..) |value, j| {
            top[start + (j / 2) * side + j % 2] = @intCast(128 + @divTrunc(value - mean, 2));
        }
    }
}

fn aggregate(pixels: []u8, top: []u8, source: []const u8) bool {
    if (source.len == 0) return false;

    var image = rl.LoadImageFromMemory(".png", source.ptr, @intCast(source.len));

    if (image.data == null) return false;

    defer rl.UnloadImage(image);

    rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    if (image.data == null or image.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) return false;

    if (!assets.mobile and image.width == side * 2 and image.height == side * 2) {
        grainBand(@ptrCast(image.data), top);
    } else if (!assets.mobile) {
        @memset(top, 128);
    }

    rl.ImageResize(&image, size, size);

    if (image.data == null or image.width != size or image.height != size) return false;

    const rgba: [*]const u8 = @ptrCast(image.data);

    for (pixels, 0..) |*dst, i| {
        const grit: i32 = rgba[i * 4];
        const sharp: i32 = std.math.clamp(128 + @divTrunc((grit - 128) * 7, 5), 0, 255);
        const mixed: i32 = @divTrunc(sharp * 5 + @as(i32, dst.*) * 3, 8);
        const crack: i32 = road_cracks[i];

        dst.* = @intCast(@max(0, mixed - @divTrunc(mixed * crack, 255 * 2)));
    }

    return true;
}

fn scanTaps(i: usize) [4]usize {
    const mid = i / 2;
    const step = if (i % 2 == 0) size - 1 else 1;

    return .{ (mid + size - step) % size, mid, (mid + step) % size, (mid + 2 * step) % size };
}

fn scanCubic(source: []const u8, top: []u8) void {
    const weights = [_]i32{ -9, 111, 29, -3 };

    for (0..side) |y| {
        const rows = scanTaps(y);

        for (0..side) |x| {
            const cols = scanTaps(x);
            var sum: i32 = 0;

            for (rows, weights) |row, wy| {
                var part: i32 = 0;

                for (cols, weights) |col, wx| part += wx * @as(i32, source[row * size + col]);
                sum += wy * part;
            }

            top[y * side + x] = @intCast(std.math.clamp(@divTrunc(sum + 8192, 16384), 0, 255));
        }
    }
}

fn widen(source: []const u8, out: []u8, grain: bool) void {
    for (0..side) |y| {
        const near_y = y / 2;
        const far_y = (near_y + (if (y % 2 == 0) size - 1 else 1)) % size;

        for (0..side) |x| {
            const near_x = x / 2;
            const far_x = (near_x + (if (x % 2 == 0) size - 1 else 1)) % size;
            const near = @as(u32, source[near_y * size + near_x]) * 3 + source[near_y * size + far_x];
            const far = @as(u32, source[far_y * size + near_x]) * 3 + source[far_y * size + far_x];

            const i = y * side + x;
            const value: i32 = @intCast((near * 3 + far + 8) / 16);
            const delta = if (grain) @as(i32, out[i]) - 128 else 0;

            out[i] = @intCast(std.math.clamp(value + delta, 0, 255));
        }
    }
}

fn shrink(pixels: []u8, first: usize) void {
    var at: usize = 0;

    for (0..levels - 1) |level| {
        const n = levelSide(level);
        const next = at + n * n;
        const half = n / 2;

        if (level + 1 >= first) {
            for (0..half) |y| {
                const upper = pixels[at + y * 2 * n ..][0..n];
                const lower = pixels[at + (y * 2 + 1) * n ..][0..n];

                for (0..half) |x| {
                    const sum = @as(u32, upper[x * 2]) + upper[x * 2 + 1] + lower[x * 2] + lower[x * 2 + 1];

                    pixels[next + y * half + x] = @intCast((sum + 2) / 4);
                }
            }
        }

        at = next;
    }
}

const Road = enum { asphalt, chipseal };

const streak_length = 36;
const streak_gain = 2.13;
var road_pixels: [2][chain]u8 = undefined;
var road_kept = false;
var streaks: [2]c_uint = @splat(0);

fn keepRoads(pixels: []const u8, small: bool) void {
    for ([_]usize{ matlib.forest_asphalt_slice, matlib.frontier_chipseal_slice }, &road_pixels) |l, *out| {
        const top = out[0 .. side * side];
        if (small) scanCubic(matlib.sources[l].scan, top) else @memcpy(top, pixels[l * chain ..][0 .. side * side]);
    }

    road_kept = true;
}

pub fn streak(road: Road) c_uint {
    const i = @backingInt(road);

    if (streaks[i] != 0 or !road_kept) return streaks[i];

    // Integrate the exposure once in road space. Repeating a 36-texel
    // shutter at every mip doubled its length at each distance transition.
    var line: [side]u8 = undefined;
    for (0..side) |y| {
        const row = road_pixels[i][y * side ..][0..side];
        for (0..side) |x| {
            var sum: u32 = 0;
            for (0..streak_length) |j| {
                const tap = (x + side + j - streak_length / 2) % side;
                sum += @as(u32, row[tap]) + row[(tap + 1) % side];
            }
            const mean = @as(f32, @floatFromInt(sum)) / (2 * streak_length);
            line[x] = @intFromFloat(std.math.clamp(127.5 + (mean - 127.5) * streak_gain + 0.5, 0, 255));
        }
        @memcpy(row, &line);
    }
    shrink(&road_pixels[i], 1);

    glGenTextures(1, &streaks[i]);
    glBindTexture(0x0DE1, streaks[i]);
    glPixelStorei(0x0CF5, 1);
    var at: usize = 0;

    for (0..levels) |level| {
        const n: c_int = @intCast(levelSide(level));

        glTexImage2D(0x0DE1, @intCast(level), r8, n, n, 0, red, unsigned_byte, road_pixels[i][at..].ptr);
        at += @intCast(n * n);
    }

    glPixelStorei(0x0CF5, 4);
    glTexParameteri(0x0DE1, 0x2802, 0x2901);
    glTexParameteri(0x0DE1, 0x2803, 0x2901);
    glTexParameteri(0x0DE1, 0x2800, 0x2601);
    glTexParameteri(0x0DE1, 0x2801, 0x2703);
    glTexParameteri(0x0DE1, 0x813D, levels - 1);

    return streaks[i];
}

fn compressed() bool {
    return assets.mobile or std.c.getenv("DF_EAC") != null;
}

fn read(name: [:0]const u8) []const u8 {
    var len: c_int = 0;
    const raw = rl.LoadFileData(name.ptr, &len);

    if (raw == null) return &.{};

    if (len <= 0) {
        rl.UnloadFileData(raw);

        return &.{};
    }

    return raw[0..@intCast(len)];
}

fn release(data: []const u8) void {
    if (data.len > 0) rl.UnloadFileData(@constCast(data.ptr));
}

pub fn load() c_uint {
    const began = rl.GetTime();
    var beat = Beat{ .last = began };

    const small = compressed();
    const pixels = std.heap.page_allocator.alloc(u8, span(small) * matlib.slices) catch return 0;

    defer std.heap.page_allocator.free(pixels);

    var work = Work{ .out = pixels, .small = small };
    var path: [1024]u8 = undefined;
    var key = std.hash.Wyhash.init(matlib.key() +% version * 2 +% @intFromBool(small));

    defer {
        for (work.files) |data| release(data);

        release(work.scan);
    }

    work.scan = read(assets.file(&path, road_scan));
    key.update(work.scan);
    key.update(road_cracks);

    for (matlib.sources, &work.files) |source, *data| {
        if (source != .art) continue;

        var name: [64]u8 = undefined;

        data.* = read(assets.file(&path, std.fmt.bufPrint(&name, "textures/matlib/{s}.jpg", .{source.art}) catch continue));
        key.update(std.mem.asBytes(&data.len));
        key.update(data.*);
        beat.pace();
    }

    beat.pace();

    const stamp = key.final();
    var saved = Aside{ .pixels = pixels, .stamp = stamp, .reading = true };

    saved.begin();
    saved.finish(&beat);

    const hit = saved.hit;

    if (!hit) work.build(&beat);

    const ready = rl.GetTime();
    const broken = work.failed.load(.monotonic);

    beat.pace();

    var store = Aside{ .pixels = pixels, .stamp = stamp, .reading = false };

    if (!hit and !broken) store.begin();

    if (!assets.mobile) keepRoads(pixels, small);

    const id = upload(pixels, small, &beat);

    store.finish(&beat);

    const source: [*:0]const u8 = if (hit) "cached" else if (broken) "built with a source missing" else "built";

    rl.TraceLog(rl.LOG_INFO, "materials: %s in %.0f ms, stored and uploaded in %.0f ms, longest pause %.0f ms, %d threads", source, (ready - began) * 1000, (rl.GetTime() - ready) * 1000, beat.longest * 1000, @as(c_int, @intCast(jobs.threads())));

    return id;
}

fn upload(pixels: []const u8, small: bool, beat: *Beat) c_uint {
    var id: c_uint = 0;

    while (glGetError() != 0) {}

    glGenTextures(1, &id);
    glBindTexture(array, id);
    glPixelStorei(0x0CF5, 1);

    if (small) {
        glproc.texStorage3D(array, levels, r11, side, side, matlib.slices);
    } else for (0..levels) |level| {
        const n: c_int = @intCast(levelSide(level));

        glproc.texImage3D(array, @intCast(level), r8, n, n, matlib.slices, 0, red, unsigned_byte, null);
    }

    var at: usize = 0;
    var failed: c_uint = 0;

    for (0..matlib.slices) |l| {
        for (0..levels) |level| {
            const n: c_int = @intCast(levelSide(level));
            const data = pixels[at..][0..levelBytes(small, level)];

            if (small) {
                glproc.compressedTexSubImage3D(array, @intCast(level), @intCast(l), n, n, 1, r11, @intCast(data.len), data.ptr);
            } else {
                glproc.texSubImage3D(array, @intCast(level), 0, 0, @intCast(l), n, n, 1, red, unsigned_byte, data.ptr);
            }

            at += data.len;
        }

        if (l % 5 == 4) {
            glPixelStorei(0x0CF5, 4);
            glBindTexture(array, 0);

            if (failed == 0) failed = glGetError();

            beat.pace();

            while (glGetError() != 0) {}

            glBindTexture(array, id);
            glPixelStorei(0x0CF5, 1);
        }
    }

    glTexParameteri(array, 0x2802, 0x2901);
    glTexParameteri(array, 0x2803, 0x2901);
    glTexParameteri(array, 0x2800, 0x2601);
    glTexParameteri(array, 0x2801, 0x2703);
    glTexParameteri(array, 0x813D, levels - 1);

    if (failed == 0) failed = glGetError();

    if (assets.mobile) glTexParameteri(array, 0x84FE, 4) else @import("glproc.zig").surfaceAnisotropy(array);
    _ = glGetError();
    glPixelStorei(0x0CF5, 4);
    glBindTexture(array, 0);

    if (failed != 0) {
        rl.TraceLog(rl.LOG_WARNING, "materials: upload failed 0x%x", failed);
        rlgl.rlUnloadTexture(id);

        return 0;
    }

    return id;
}

const Top = struct {
    pixels: []const u8,
    out: []u8,

    const parts = 16;

    fn run(top: *Top, index: usize) void {
        const tall = side / 4 / parts;

        eac.rows(top.pixels, side, top.out, index * tall, (index + 1) * tall);
    }
};

pub fn putTop(l: usize, source: *const [size * size]u8) void {
    const pixels = std.heap.page_allocator.alloc(u8, side * side) catch return;

    defer std.heap.page_allocator.free(pixels);

    widen(source, pixels, false);

    if (!compressed()) {
        glproc.texSubImage3D(array, 0, 0, 0, @intCast(l), side, side, 1, red, unsigned_byte, pixels.ptr);

        return;
    }

    const blocks = std.heap.page_allocator.alloc(u8, eac.bytes(side)) catch return;

    defer std.heap.page_allocator.free(blocks);

    var top = Top{ .pixels = pixels, .out = blocks };

    jobs.each(Top.parts, &top, Top.run);
    glproc.compressedTexSubImage3D(array, 0, @intCast(l), side, side, 1, r11, @intCast(blocks.len), blocks.ptr);
}
