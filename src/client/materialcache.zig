// One derived material array per installation. A missing, stale or partial
// cache is harmless: the renderer can always repaint from the source assets.
const std = @import("std");
const builtin = @import("builtin");
const assets = @import("assets.zig");

fn path(buf: []u8) ?[:0]const u8 {
    if (assets.mobile) return std.fmt.bufPrintSentinel(buf, "/data/data/{s}/cache/matlib.bin", .{@import("programcache.zig").package()}, 0) catch null;

    const windows = builtin.os.tag == .windows;
    const sep = if (windows) "\\" else "/";
    var root_buf: [1024]u8 = undefined;
    const root = if (std.c.getenv(if (windows) "LOCALAPPDATA" else "XDG_CACHE_HOME")) |d|
        std.mem.span(d)
    else if (windows) return null else blk: {
        const home = std.c.getenv("HOME") orelse return null;
        if (home[0] != '/') return null;
        break :blk std.fmt.bufPrintSentinel(&root_buf, "{s}/.cache", .{std.mem.span(home)}, 0) catch return null;
    };
    if (!std.fs.path.isAbsolute(root)) return null;
    var dir_buf: [1100]u8 = undefined;
    const dir = std.fmt.bufPrintSentinel(&dir_buf, "{s}" ++ sep ++ "ironflare", .{root}, 0) catch return null;
    if (windows) {
        _ = _mkdir(dir.ptr);
    } else {
        _ = std.c.mkdir(root.ptr, 0o755);
        _ = std.c.mkdir(dir.ptr, 0o755);
    }
    return std.fmt.bufPrintSentinel(buf, "{s}" ++ sep ++ "matlib.bin", .{dir}, 0) catch null;
}

extern "c" fn _mkdir(dir: [*:0]const u8) c_int;

pub fn read(pixels: []u8, key: u64) bool {
    var buf: [1152]u8 = undefined;
    const file = path(&buf) orelse return false;
    const f = std.c.fopen(file.ptr, "rb") orelse return false;
    defer _ = std.c.fclose(f);

    var header: [2]u64 = undefined;
    if (std.c.fread(std.mem.asBytes(&header).ptr, @sizeOf(@TypeOf(header)), 1, f) != 1 or header[0] != key) return false;
    return std.c.fread(pixels.ptr, 1, pixels.len, f) == pixels.len and
        std.hash.Wyhash.hash(key, pixels) == header[1];
}

pub fn write(pixels: []const u8, key: u64) void {
    var buf: [1152]u8 = undefined;
    const file = path(&buf) orelse return;
    const f = std.c.fopen(file.ptr, "wb") orelse return;
    defer _ = std.c.fclose(f);
    const header = [2]u64{ key, std.hash.Wyhash.hash(key, pixels) };
    _ = std.c.fwrite(std.mem.asBytes(&header).ptr, @sizeOf(@TypeOf(header)), 1, f);
    _ = std.c.fwrite(pixels.ptr, 1, pixels.len, f);
}
