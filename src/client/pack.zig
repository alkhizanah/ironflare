const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");

const mobile = builtin.abi.isAndroid();
const gpa = std.heap.c_allocator;

const File = opaque {};

extern fn __wrap_fopen(name: [*:0]const u8, mode: [*:0]const u8) ?*File;
extern fn fopen(name: [*:0]const u8, mode: [*:0]const u8) ?*File;
extern fn fclose(handle: *File) c_int;
extern fn fread(ptr: [*]u8, size: usize, n: usize, handle: *File) usize;
extern fn fseek(handle: *File, offset: c_long, whence: c_int) c_int;
extern fn ftell(handle: *File) c_long;
extern fn ZSTD_getFrameContentSize(src: [*]const u8, size: usize) c_ulonglong;
extern fn ZSTD_decompress(dst: [*]u8, capacity: usize, src: [*]const u8, size: usize) usize;
extern fn ZSTD_isError(code: usize) c_uint;

const zstd_unknown: c_ulonglong = std.math.maxInt(c_ulonglong) - 1;

const seek_set = 0;
const seek_end = 2;
const max_depth = 4;

const Archive = struct {
    dir: []u8 = &.{},
    data: []u8 = &.{},
    files: std.StringHashMapUnmanaged([]const u8) = .empty,
};

var archive: Archive = .{};
var no_archive: std.StringHashMapUnmanaged(void) = .empty;

pub fn install() void {
    rl.SetLoadFileDataCallback(&loadData);
    rl.SetLoadFileTextCallback(&loadText);
}

pub fn release() void {
    var it = archive.files.keyIterator();

    while (it.next()) |key| gpa.free(key.*);

    archive.files.deinit(gpa);
    if (archive.data.len != 0) rl.MemFree(archive.data.ptr);
    gpa.free(archive.dir);
    archive = .{};
}

pub fn readLoose(path: [:0]const u8) ?[]u8 {
    return readFile(path.ptr, 0);
}

pub fn exists(path: [:0]const u8) bool {
    if (openRead(path.ptr)) |f| {
        _ = fclose(f);

        return true;
    }

    var buf: [1024]u8 = undefined;
    const packed_path = std.fmt.bufPrintSentinel(&buf, "{s}.zst", .{path}, 0) catch return false;

    if (openRead(packed_path.ptr)) |f| {
        _ = fclose(f);

        return true;
    }

    return findInArchive(path) != null;
}

fn openRead(path: [*:0]const u8) ?*File {
    if (mobile) return __wrap_fopen(path, "rb");

    return fopen(path, "rb");
}

fn readFile(path: [*:0]const u8, extra: usize) ?[]u8 {
    const f = openRead(path) orelse return null;

    defer _ = fclose(f);

    if (fseek(f, 0, seek_end) != 0) return null;

    const size = ftell(f);

    if (size < 0 or fseek(f, 0, seek_set) != 0) return null;

    const len: usize = @intCast(size);
    const out = rlAlloc(len + extra) orelse return null;

    if (fread(out.ptr, 1, len, f) != len) {
        rl.MemFree(out.ptr);

        return null;
    }

    return out;
}

fn rlAlloc(len: usize) ?[]u8 {
    const ptr: [*]u8 = @ptrCast(rl.MemAlloc(@intCast(@max(len, 1))) orelse return null);

    return ptr[0..len];
}

fn decompress(compressed: []const u8, extra: usize) ?[]u8 {
    const size = ZSTD_getFrameContentSize(compressed.ptr, compressed.len);

    if (size >= zstd_unknown) return null;

    const len: usize = @intCast(size);
    const out = rlAlloc(len + extra) orelse return null;
    const written = ZSTD_decompress(out.ptr, len, compressed.ptr, compressed.len);

    if (ZSTD_isError(written) != 0 or written != len) {
        rl.MemFree(out.ptr);

        return null;
    }

    return out;
}

fn openArchive(dir: []const u8) bool {
    if (archive.data.len != 0 and std.mem.eql(u8, archive.dir, dir)) return true;
    if (no_archive.contains(dir)) return false;

    var buf: [1024]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}.tar.zst", .{dir}, 0) catch return false;
    const compressed = readFile(path.ptr, 0) orelse {
        const key = gpa.dupe(u8, dir) catch return false;

        no_archive.put(gpa, key, {}) catch gpa.free(key);

        return false;
    };

    defer rl.MemFree(compressed.ptr);

    const data = decompress(compressed, 0) orelse return false;

    release();
    archive.data = data;
    archive.dir = gpa.dupe(u8, dir) catch return false;
    indexTar(data);

    return true;
}

fn indexTar(data: []u8) void {
    var in: std.Io.Reader = .fixed(data);
    var name_buf: [std.fs.max_path_bytes]u8 = undefined;
    var link_buf: [std.fs.max_path_bytes]u8 = undefined;
    var it: std.tar.Iterator = .init(&in, .{ .file_name_buffer = &name_buf, .link_name_buffer = &link_buf });

    while (it.next() catch null) |entry| {
        if (entry.kind != .file) continue;

        const start = in.seek;
        const len: usize = @intCast(entry.size);

        if (start + len > data.len) return;

        const key = gpa.dupe(u8, entry.name) catch return;

        archive.files.put(gpa, key, data[start .. start + len]) catch return;
    }
}

fn findInArchive(path: []const u8) ?[]const u8 {
    var end = path.len;

    for (0..max_depth) |_| {
        const slash = std.mem.lastIndexOfScalar(u8, path[0..end], '/') orelse return null;

        if (openArchive(path[0..slash])) return archive.files.get(path[slash + 1 ..]);

        end = slash;
    }

    return null;
}

fn load(path: [*:0]const u8, extra: usize) ?[]u8 {
    if (readFile(path, extra)) |loose| return loose;
    if (loadPacked(path, extra)) |unpacked| return unpacked;

    const bytes = findInArchive(std.mem.span(path)) orelse return null;
    const out = rlAlloc(bytes.len + extra) orelse return null;

    @memcpy(out[0..bytes.len], bytes);

    return out;
}

fn loadPacked(path: [*:0]const u8, extra: usize) ?[]u8 {
    var buf: [1024]u8 = undefined;
    const packed_path = std.fmt.bufPrintSentinel(&buf, "{s}.zst", .{path}, 0) catch return null;
    const compressed = readFile(packed_path.ptr, 0) orelse return null;

    defer rl.MemFree(compressed.ptr);

    return decompress(compressed, extra);
}

fn loadData(path: [*c]const u8, size: [*c]c_int) callconv(.c) [*c]u8 {
    size.* = 0;

    if (path == null) return null;

    const data = load(path, 0) orelse return null;

    size.* = @intCast(data.len);

    return data.ptr;
}

fn loadText(path: [*c]const u8) callconv(.c) [*c]u8 {
    if (path == null) return null;

    const data = load(path, 1) orelse return null;

    data[data.len - 1] = 0;

    return data.ptr;
}
