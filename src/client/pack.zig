const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const ahead = @import("ahead.zig");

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
    files: std.StringHashMapUnmanaged([]u8) = .empty,
};

var archive: Archive = .{};
var no_archive: std.StringHashMapUnmanaged(void) = .empty;

pub fn install() void {
    ahead.install();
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
    const normalized = assetPath(path);
    const raw = readFile(normalized.ptr, 0) orelse return null;
    return restoreOwned(normalized, raw, 0);
}

// The APK stores standalone GLBs and most gun/character textures as
// individual zstd frames. Avoid a failed Android asset open for each one.
// Desktop keeps its loose-file override order.
fn preferPacked(path: []const u8) bool {
    return mobile and (std.mem.endsWith(u8, path, ".glb") or
        (std.mem.endsWith(u8, path, ".etc") and (std.mem.startsWith(u8, path, "guns/") or
            std.mem.startsWith(u8, path, "characters/") or std.mem.startsWith(u8, path, "textures/"))));
}

// The map and car loaders keep just one kit open. Its index can answer
// positive lookups without probing the APK again for every mesh and LOD.
fn indexed(path: []const u8) ?*[]u8 {
    if (!mobile or !(std.mem.startsWith(u8, path, "props/") or std.mem.startsWith(u8, path, "cars/"))) return null;
    const n = archive.dir.len;
    if (n == 0 or path.len <= n or path[n] != '/' or !std.mem.startsWith(u8, path, archive.dir)) return null;
    return archive.files.getPtr(path[n + 1 ..]);
}

fn present(path: [:0]const u8) bool {
    const f = openRead(path.ptr) orelse return false;
    _ = fclose(f);
    return true;
}

pub fn exists(relative_path: [:0]const u8) bool {
    const path = assetPath(relative_path);
    if (indexed(path) != null) return true;

    var buf: [1024]u8 = undefined;
    const packed_path = std.fmt.bufPrintSentinel(&buf, "{s}.zst", .{path}, 0) catch return present(path);
    const first = preferPacked(path);
    return present(if (first) packed_path else path) or present(if (first) path else packed_path) or findInArchive(path) != null;
}

fn assetPath(path: [:0]const u8) [:0]const u8 {
    if (!mobile) return path;

    // raylib prefixes relative glTF image paths with "./". Android assets
    // and the in-memory tar index use names relative to the asset root.
    var relative = path;
    while (std.mem.startsWith(u8, relative, "./")) relative = relative[2..];
    return relative;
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

pub fn inflate(compressed: []const u8) ?[]u8 {
    return decompress(compressed, 0);
}

fn openArchive(dir: []const u8) bool {
    if (archive.data.len != 0 and std.mem.eql(u8, archive.dir, dir)) return true;
    if (no_archive.contains(dir)) return false;

    const data = ahead.takeKit(dir) orelse unpackKit(dir) orelse {
        const key = gpa.dupe(u8, dir) catch return false;

        no_archive.put(gpa, key, {}) catch gpa.free(key);

        return false;
    };

    ahead.note(dir, true);
    release();
    archive.data = data;
    archive.dir = gpa.dupe(u8, dir) catch return false;
    indexTar(data);

    return true;
}

pub fn unpackKit(dir: []const u8) ?[]u8 {
    var buf: [1024]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}.tar.zst", .{dir}, 0) catch return null;
    const compressed = readFile(path.ptr, 0) orelse return null;

    defer rl.MemFree(compressed.ptr);

    return decompress(compressed, 0);
}

pub fn fetchLoose(path: [:0]const u8) ?[]u8 {
    return loadLoose(path, 0);
}

fn loadLoose(path: [:0]const u8, extra: usize) ?[]u8 {
    const first = preferPacked(path);

    for ([_]bool{ first, !first }) |compressed| {
        const raw = if (compressed) loadPacked(path.ptr, extra) else readFile(path.ptr, extra);

        if (raw) |data| if (restoreOwned(path, data, extra)) |bytes| return bytes;
    }

    return null;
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

        if (start > data.len or len > data.len - start) return;

        const key = gpa.dupe(u8, entry.name) catch return;

        archive.files.put(gpa, key, data[start .. start + len]) catch return;
    }
}

fn findInArchive(path: []const u8) ?*[]u8 {
    var end = path.len;

    for (0..max_depth) |_| {
        const slash = std.mem.lastIndexOfScalar(u8, path[0..end], '/') orelse return null;

        if (openArchive(path[0..slash])) return archive.files.getPtr(path[slash + 1 ..]);

        end = slash;
    }

    return null;
}

fn load(raw_path: [*:0]const u8, extra: usize) ?[]u8 {
    const path = assetPath(std.mem.span(raw_path));
    const entry = indexed(path) orelse blk: {
        if (extra == 0) if (ahead.take(path)) |data| return data;

        if (loadLoose(path, extra)) |data| {
            if (extra == 0) ahead.note(path, false);

            return data;
        }

        break :blk findInArchive(path) orelse return null;
    };
    const bytes = restoreAsset(path, entry.*) orelse return null;
    entry.* = bytes;
    const out = rlAlloc(bytes.len + extra) orelse return null;

    @memcpy(out[0..bytes.len], bytes);

    return out;
}

fn restoreOwned(path: []const u8, raw: []u8, extra: usize) ?[]u8 {
    const restored = restoreAsset(path, raw[0 .. raw.len - extra]) orelse {
        rl.MemFree(raw.ptr);
        return null;
    };
    return raw[0 .. restored.len + extra];
}

const index_chunk = 512;
const padding_flag: u32 = 1 << 31;

pub fn restoreAsset(path: []const u8, data: []u8) ?[]u8 {
    if (!std.mem.endsWith(u8, path, ".glb")) return data;
    const padded = std.mem.startsWith(u8, data, "DFI2");
    if (!padded and !std.mem.startsWith(u8, data, "DFI1")) return data;
    if (data.len < 28 or std.mem.readInt(u32, data[4..8], .little) != 2) return null;

    const length: usize = std.mem.readInt(u32, data[8..12], .little);
    if (length < 28 or length >= data.len or (data.len - length) % 8 != 0) return null;

    const json_size: usize = std.mem.readInt(u32, data[12..16], .little);
    if (json_size > length - 28 or json_size % 4 != 0 or !std.mem.eql(u8, data[16..20], "JSON")) return null;

    const bin_head = 20 + json_size;
    const bin_start = bin_head + 8;
    if (!std.mem.eql(u8, data[bin_head + 4 .. bin_start], "BIN\x00") or
        std.mem.readInt(u32, data[bin_head..][0..4], .little) != length - bin_start) return null;

    // Validate the complete table before touching any bytes. Sorted,
    // non-overlapping ranges must lie entirely within the GLB binary chunk.
    const table = data[length..];
    var end = bin_start;
    var found_padding = false;

    for (0..table.len / 8) |i| {
        const row = table[i * 8 ..][0..8];
        const offset: usize = std.mem.readInt(u32, row[0..4], .little);
        const entry = std.mem.readInt(u32, row[4..8], .little);
        const padding = entry & padding_flag != 0;
        if (padding and !padded) return null;

        const count: usize = entry & ~padding_flag;
        const stride: usize = if (padding) 8 else 2;
        if (offset < end or offset > length or offset % 2 != 0 or
            count < 128 or count > (length - offset) / stride) return null;

        end = offset + stride * count;
        if (padding) {
            if (!std.mem.allEqual(u8, data[offset + count * 6 .. end], 0)) return null;
            found_padding = true;
        }
    }

    if (padded and !found_padding) return null;

    for (0..table.len / 8) |i| {
        const row = table[i * 8 ..][0..8];
        const offset: usize = std.mem.readInt(u32, row[0..4], .little);
        const entry = std.mem.readInt(u32, row[4..8], .little);
        const count: usize = entry & ~padding_flag;

        if (entry & padding_flag != 0) {
            restorePadding(data[offset..][0 .. 8 * count]);
        } else {
            restoreIndices(data[offset..][0 .. 2 * count]);
        }
    }

    @memcpy(data[0..4], "glTF");
    return data[0..length];
}

fn restorePadding(data: []u8) void {
    // Move backwards so each widened vertex stays clear of unread components.
    var i = data.len / 8;
    while (i > 0) {
        i -= 1;
        const xyz = data[i * 6 ..][0..6].*;
        const vertex = data[i * 8 ..][0..8];
        @memcpy(vertex[0..6], &xyz);
        vertex[6..8].* = .{ 0, 0 };
    }
}

fn restoreIndices(data: []u8) void {
    var scratch: [index_chunk * 2]u8 = undefined;
    var previous: u16 = 0;
    var offset: usize = 0;

    while (offset < data.len) {
        const count: usize = @min(index_chunk, (data.len - offset) / 2);
        const size = 2 * count;
        const block = data[offset..][0..size];
        @memcpy(scratch[0..size], block);

        for (0..count) |i| {
            const zigzag = @as(u16, scratch[i]) | (@as(u16, scratch[count + i]) << 8);
            const delta = (zigzag >> 1) ^ (0 -% (zigzag & 1));
            previous +%= delta;
            std.mem.writeInt(u16, block[2 * i ..][0..2], previous, .little);
        }

        offset += size;
    }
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
