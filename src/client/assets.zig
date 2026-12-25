const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const pack = @import("pack.zig");

pub const mobile = builtin.abi.isAndroid();

pub const legacy_name = "dronefire";
const share = "../share/ironflare";
const legacy_share = "../share/" ++ legacy_name;
var desktop_share: ?[]const u8 = null;
var app_buf: [std.fs.max_path_bytes]u8 = undefined;
var app_len: usize = 0;

pub fn settle() void {
    if (mobile) return;

    const app = std.mem.span(rl.GetApplicationDirectory());

    @memcpy(app_buf[0..app.len], app);
    app_len = app.len;
    _ = installedShare(app_buf[0..app_len]);
    _ = relative("");
}

fn appDir() []const u8 {
    if (app_len == 0) settle();

    return app_buf[0..app_len];
}

fn installedShare(app: []const u8) []const u8 {
    if (builtin.os.tag == .macos) return "../Resources";
    if (desktop_share) |cached| return cached;

    var buf: [std.fs.max_path_bytes]u8 = undefined;
    const new = std.fmt.bufPrintSentinel(&buf, "{s}{s}", .{ app, share }, 0) catch return share;
    const selected = if (rl.DirectoryExists(new.ptr)) share else legacy_share;
    desktop_share = selected;
    return selected;
}

var vehicle_source: ?[]const u8 = null;
pub var tick: ?*const fn () void = null;

pub fn pace() void {
    if (tick) |t| t();
}

pub fn vehicles(dev: bool) bool {
    vehicle_source = null;

    if (present()) return true;
    if (mobile or !dev) return false;

    vehicle_source = if (std.c.getenv("DF_VEHICLES")) |d| std.mem.span(d) else "src/client/assets";

    if (present()) return true;

    vehicle_source = null;

    return false;
}

fn present() bool {
    var buf: [512]u8 = undefined;

    return exists(file(&buf, "cars/CREDITS.txt"));
}

fn fromSource(sub: []const u8) ?[]const u8 {
    if (!std.mem.startsWith(u8, sub, "cars") and !std.mem.startsWith(u8, sub, "air/")) return null;

    return vehicle_source;
}

pub fn dir(buf: []u8, sub: []const u8) []const u8 {
    if (mobile) return sub;
    if (fromSource(sub)) |root| return std.fmt.bufPrint(buf, "{s}/{s}", .{ root, sub }) catch sub;

    const app = appDir();

    return std.fmt.bufPrint(buf, "{s}{s}/{s}", .{ app, installedShare(app), sub }) catch sub;
}

pub fn file(buf: []u8, sub: []const u8) [:0]const u8 {
    if (mobile) return std.fmt.bufPrintSentinel(buf, "{s}", .{sub}, 0) catch "";
    if (fromSource(sub)) |root| return std.fmt.bufPrintSentinel(buf, "{s}/{s}", .{ root, sub }, 0) catch "";

    const app = appDir();

    return std.fmt.bufPrintSentinel(buf, "{s}{s}/{s}", .{ app, installedShare(app), sub }, 0) catch "";
}

pub fn exists(path: [:0]const u8) bool {
    return pack.exists(path);
}

var root_buf: [1024]u8 = undefined;
var root_len: usize = 0;

pub fn relative(path: []const u8) []const u8 {
    if (mobile) return path;

    if (vehicle_source) |root| {
        if (std.mem.startsWith(u8, path, root) and path.len > root.len) return path[root.len + 1 ..];
    }

    if (root_len == 0) root_len = dir(&root_buf, "").len;

    return if (std.mem.startsWith(u8, path, root_buf[0..root_len])) path[root_len..] else path;
}
