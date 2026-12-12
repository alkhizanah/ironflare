const std = @import("std");
const pads = @import("pads.zig");
const patch = @import("update_patch.zig");

const Env = pads.Env;
const Arg = pads.Arg;
const Obj = *anyopaque;
const Find = *const fn (Env, [*:0]const u8) callconv(.c) ?Obj;
const GetId = *const fn (Env, Obj, [*:0]const u8, [*:0]const u8) callconv(.c) ?Obj;
const CallObject = *const fn (Env, Obj, Obj, ?[*]const Arg) callconv(.c) ?Obj;
const mime = "application/vnd.android.package-archive";
const package = "package:com.dronefire.game";
const patch_uri = "content://com.dronefire.game.update/" ++ patch.apk_name;

const Session = struct {
    env: Env,
    activity: Obj,

    fn open() !Session {
        const env = pads.threadEnv() orelse return error.AndroidUnavailable;
        const activity = pads.activityObject() orelse return error.AndroidUnavailable;
        if (pads.jni(env, 19, *const fn (Env, i32) callconv(.c) i32)(env, 64) != 0) return error.AndroidUnavailable;
        return .{ .env = env, .activity = activity };
    }

    fn close(s: Session) void {
        _ = pads.failed(s.env);
        _ = pads.jni(s.env, 20, *const fn (Env, ?Obj) callconv(.c) ?Obj)(s.env, null);
    }

    fn string(s: Session, word: [*:0]const u8) !Obj {
        return pads.jni(s.env, 167, Find)(s.env, word) orelse error.AndroidUnavailable;
    }

    fn path(s: Session, allocator: std.mem.Allocator, java_string: Obj) ![]u8 {
        const get = pads.jni(s.env, 169, *const fn (Env, Obj, ?*u8) callconv(.c) ?[*:0]const u8);
        const release = pads.jni(s.env, 170, *const fn (Env, Obj, [*:0]const u8) callconv(.c) void);
        const chars = get(s.env, java_string, null) orelse return error.AndroidUnavailable;
        defer release(s.env, java_string, chars);
        const str = std.mem.span(chars);
        if (!std.fs.path.isAbsolute(str)) return error.AndroidUnavailable;
        return allocator.dupe(u8, str);
    }

    fn class(s: Session, name: [*:0]const u8) !Obj {
        return pads.jni(s.env, 6, Find)(s.env, name) orelse error.AndroidUnavailable;
    }

    fn new(s: Session, name: [*:0]const u8, sig: [*:0]const u8, args: ?[*]const Arg) !Obj {
        const cls = try s.class(name);
        const init = pads.jni(s.env, 33, GetId)(s.env, cls, "<init>", sig) orelse return error.AndroidUnavailable;
        return pads.jni(s.env, 30, CallObject)(s.env, cls, init, args) orelse error.AndroidUnavailable;
    }

    fn method(s: Session, obj: Obj, name: [*:0]const u8, sig: [*:0]const u8) !Obj {
        const cls = pads.jni(s.env, 31, *const fn (Env, Obj) callconv(.c) ?Obj)(s.env, obj) orelse return error.AndroidUnavailable;
        const id = pads.jni(s.env, 33, GetId)(s.env, cls, name, sig);
        if (pads.failed(s.env)) return error.AndroidUnavailable;
        return id orelse error.AndroidUnavailable;
    }

    fn value(s: Session, comptime T: type, obj: Obj, name: [*:0]const u8, sig: [*:0]const u8, args: ?[*]const Arg) !T {
        const id = try s.method(obj, name, sig);
        const index = switch (T) {
            u8 => 39,
            i32 => 51,
            i64 => 54,
            void => 63,
            else => @compileError("Unsupported JNI return type"),
        };
        const result = pads.jni(s.env, index, *const fn (Env, Obj, Obj, ?[*]const Arg) callconv(.c) T)(s.env, obj, id, args);
        if (pads.failed(s.env)) return error.AndroidUnavailable;
        return result;
    }

    fn uri(s: Session, url: [*:0]const u8) !Obj {
        const cls = try s.class("android/net/Uri");
        const parse = pads.jni(s.env, 113, GetId)(s.env, cls, "parse", "(Ljava/lang/String;)Landroid/net/Uri;") orelse return error.AndroidUnavailable;
        return pads.jni(s.env, 116, CallObject)(s.env, cls, parse, &.{.{ .l = try s.string(url) }}) orelse error.AndroidUnavailable;
    }

    fn manager(s: Session) !Obj {
        const name = try s.string("download");
        return pads.ask(s.env, s.activity, "getSystemService", "(Ljava/lang/String;)Ljava/lang/Object;", &.{.{ .l = name }}) orelse error.DownloadManagerUnavailable;
    }

    fn downloadUri(s: Session, id: i64) !Obj {
        return pads.ask(s.env, try s.manager(), "getUriForDownloadedFile", "(J)Landroid/net/Uri;", &.{.{ .j = id }}) orelse error.DownloadUnavailable;
    }

    fn ids(s: Session, id: i64) !Obj {
        const array = pads.jni(s.env, 180, *const fn (Env, i32) callconv(.c) ?Obj)(s.env, 1) orelse return error.AndroidUnavailable;
        pads.jni(s.env, 212, *const fn (Env, Obj, i32, i32, [*]const i64) callconv(.c) void)(s.env, array, 0, 1, &.{id});
        if (pads.failed(s.env)) return error.AndroidUnavailable;
        return array;
    }
};

pub fn fetchRelease(allocator: std.mem.Allocator, url: [:0]const u8) ![]u8 {
    const s = try Session.open();
    defer s.close();

    const remote = try s.new("java/net/URL", "(Ljava/lang/String;)V", &.{.{ .l = try s.string(url) }});
    const connection = pads.ask(s.env, remote, "openConnection", "()Ljava/net/URLConnection;", null) orelse return error.ReleaseCheckFailed;
    defer s.value(void, connection, "disconnect", "()V", null) catch {};
    try s.value(void, connection, "setConnectTimeout", "(I)V", &.{.{ .i = 15_000 }});
    try s.value(void, connection, "setReadTimeout", "(I)V", &.{.{ .i = 15_000 }});
    try s.value(void, connection, "setInstanceFollowRedirects", "(Z)V", &.{.{ .j = 0 }});
    try s.value(void, connection, "setRequestProperty", "(Ljava/lang/String;Ljava/lang/String;)V", &.{
        .{ .l = try s.string("User-Agent") }, .{ .l = try s.string("Ironflare-Updater") },
    });
    if (try s.value(i32, connection, "getResponseCode", "()I", null) != 200) return error.ReleaseCheckFailed;

    const stream = pads.ask(s.env, connection, "getInputStream", "()Ljava/io/InputStream;", null) orelse return error.ReleaseCheckFailed;
    defer s.value(void, stream, "close", "()V", null) catch {};

    const buffer = pads.jni(s.env, 176, *const fn (Env, i32) callconv(.c) ?Obj)(s.env, 8192) orelse return error.OutOfMemory;
    const method = try s.method(stream, "read", "([B)I");
    const read = pads.jni(s.env, 51, *const fn (Env, Obj, Obj, ?[*]const Arg) callconv(.c) i32);
    const copy = pads.jni(s.env, 200, *const fn (Env, Obj, i32, i32, [*]u8) callconv(.c) void);
    var json: std.ArrayList(u8) = .empty;
    errdefer json.deinit(allocator);
    while (true) {
        const count = read(s.env, stream, method, &.{.{ .l = buffer }});
        if (pads.failed(s.env)) return error.ReleaseCheckFailed;
        if (count < 0) break;
        const size: usize = @intCast(count);
        if (json.items.len + size > 2 << 20) return error.InvalidRelease;
        const chunk = try json.addManyAsSlice(allocator, size);
        copy(s.env, buffer, 0, count, chunk.ptr);
        if (pads.failed(s.env)) return error.ReleaseCheckFailed;
    }
    return json.toOwnedSlice(allocator);
}

pub fn enqueue(url: [:0]const u8, filename: [:0]const u8, incremental: bool) !i64 {
    const s = try Session.open();
    defer s.close();
    const cls = "android/app/DownloadManager$Request";
    const req_sig = "Landroid/app/DownloadManager$Request;";
    const req = try s.new(cls, "(Landroid/net/Uri;)V", &.{.{ .l = try s.uri(url) }});
    _ = pads.ask(s.env, req, "setDestinationInExternalFilesDir", "(Landroid/content/Context;Ljava/lang/String;Ljava/lang/String;)" ++ req_sig, &.{
        .{ .l = s.activity }, .{ .l = try s.string("Download") }, .{ .l = try s.string(filename) },
    }) orelse return error.DownloadUnavailable;
    const kind = if (incremental) "application/octet-stream" else mime;
    _ = pads.ask(s.env, req, "setMimeType", "(Ljava/lang/String;)" ++ req_sig, &.{.{ .l = try s.string(kind) }}) orelse return error.DownloadUnavailable;
    _ = pads.ask(s.env, req, "setTitle", "(Ljava/lang/CharSequence;)" ++ req_sig, &.{.{ .l = try s.string("Ironflare update") }}) orelse return error.DownloadUnavailable;
    return s.value(i64, try s.manager(), "enqueue", "(" ++ req_sig ++ ")J", &.{.{ .l = req }});
}

pub fn remove(id: i64) void {
    const s = Session.open() catch return;
    defer s.close();
    _ = s.value(i32, s.manager() catch return, "remove", "([J)I", &.{.{ .l = s.ids(id) catch return }}) catch return;
}

pub const Download = struct { received: u64, file: ?std.Io.File = null };

pub fn poll(id: i64) !Download {
    const s = try Session.open();
    defer s.close();

    const query = try s.new("android/app/DownloadManager$Query", "()V", null);
    _ = pads.ask(s.env, query, "setFilterById", "([J)Landroid/app/DownloadManager$Query;", &.{.{ .l = try s.ids(id) }}) orelse return error.DownloadUnavailable;
    const cursor = pads.ask(s.env, try s.manager(), "query", "(Landroid/app/DownloadManager$Query;)Landroid/database/Cursor;", &.{.{ .l = query }}) orelse return error.DownloadUnavailable;
    defer s.value(void, cursor, "close", "()V", null) catch {};
    if (try s.value(u8, cursor, "moveToFirst", "()Z", null) == 0) return error.DownloadUnavailable;
    const bytes = try s.value(i32, cursor, "getColumnIndexOrThrow", "(Ljava/lang/String;)I", &.{.{ .l = try s.string("bytes_so_far") }});
    const received: u64 = @intCast(@max(0, try s.value(i64, cursor, "getLong", "(I)J", &.{.{ .i = bytes }})));
    const index = try s.value(i32, cursor, "getColumnIndexOrThrow", "(Ljava/lang/String;)I", &.{.{ .l = try s.string("status") }});
    switch (try s.value(i32, cursor, "getInt", "(I)I", &.{.{ .i = index }})) {
        1, 2, 4 => return .{ .received = received }, // Pending, running, or paused.
        8 => {},
        else => return error.DownloadFailed,
    }

    const parcel = pads.ask(s.env, try s.manager(), "openDownloadedFile", "(J)Landroid/os/ParcelFileDescriptor;", &.{.{ .j = id }}) orelse return error.DownloadUnavailable;
    defer s.value(void, parcel, "close", "()V", null) catch {};
    const fd = try s.value(i32, parcel, "detachFd", "()I", null);
    if (fd < 0) return error.DownloadUnavailable;
    return .{ .received = received, .file = .{ .handle = fd, .flags = .{ .nonblocking = false } } };
}

pub fn patchPaths(allocator: std.mem.Allocator) !struct { base: []u8, cache: []u8 } {
    const s = try Session.open();
    defer s.close();
    const base = pads.ask(s.env, s.activity, "getPackageCodePath", "()Ljava/lang/String;", null) orelse return error.AndroidUnavailable;
    const dir = pads.ask(s.env, s.activity, "getCacheDir", "()Ljava/io/File;", null) orelse return error.AndroidUnavailable;
    const cache = pads.ask(s.env, dir, "getAbsolutePath", "()Ljava/lang/String;", null) orelse return error.AndroidUnavailable;
    const installed = try s.path(allocator, base);
    errdefer allocator.free(installed);
    return .{ .base = installed, .cache = try s.path(allocator, cache) };
}

// False means the system opened the installation permission screen.
pub fn install(id: ?i64) !bool {
    const s = try Session.open();
    defer s.close();
    const manager = pads.ask(s.env, s.activity, "getPackageManager", "()Landroid/content/pm/PackageManager;", null) orelse return error.AndroidUnavailable;
    const allowed = s.value(u8, manager, "canRequestPackageInstalls", "()Z", null) catch 1; // Android 7 uses a device-wide setting.
    const action = if (allowed == 0) "android.settings.MANAGE_UNKNOWN_APP_SOURCES" else "android.intent.action.VIEW";
    const intent = try s.new("android/content/Intent", "(Ljava/lang/String;)V", &.{.{ .l = try s.string(action) }});

    if (allowed == 0) {
        _ = pads.ask(s.env, intent, "setData", "(Landroid/net/Uri;)Landroid/content/Intent;", &.{.{ .l = try s.uri(package) }}) orelse return error.AndroidUnavailable;
    } else {
        _ = pads.ask(s.env, intent, "setDataAndType", "(Landroid/net/Uri;Ljava/lang/String;)Landroid/content/Intent;", &.{
            .{ .l = if (id) |download| try s.downloadUri(download) else try s.uri(patch_uri) },
            .{ .l = try s.string(mime) },
        }) orelse return error.AndroidUnavailable;
        _ = pads.ask(s.env, intent, "addFlags", "(I)Landroid/content/Intent;", &.{.{ .i = 1 }}) orelse return error.AndroidUnavailable;
    }

    try s.value(void, s.activity, "startActivity", "(Landroid/content/Intent;)V", &.{.{ .l = intent }});
    return allowed != 0;
}
