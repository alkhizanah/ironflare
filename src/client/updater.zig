const std = @import("std");
const builtin = @import("builtin");
const build = @import("build_info");
const rl = @import("raylib");
const settings = @import("settings.zig");
const assets = @import("assets.zig");
const release = @import("update_release.zig");
const patch = @import("update_patch.zig");
const android = @import("update_android.zig");

const mobile = builtin.abi.isAndroid();
const allocator = std.heap.page_allocator;
const asset = if (mobile) "ironflare.apk" else switch (builtin.os.tag) {
    .windows => if (builtin.cpu.arch == .x86_64) "ironflare-windows-x86_64.zip" else "",
    .macos => if (builtin.cpu.arch == .aarch64) "ironflare-macos-arm64.dmg" else "",
    .linux => if (builtin.cpu.arch == .x86_64) "ironflare-linux-x86_64.tar.gz" else "",
    else => "",
};
const script = if (builtin.os.tag == .windows) "install.ps1" else "install.sh";

const State = enum(u8) { idle, checking, current, found, downloading, verifying, fallback, ready, permission, manual, failed };
var state: std.atomic.Value(State) = .init(.idle);
var update: release.Offer = undefined;
var has_update = false;
var received: std.atomic.Value(u64) = .init(0);
var transfer_size: std.atomic.Value(u64) = .init(1);
const Install = struct { root: []const u8, slug: []const u8 };
var desktop: struct { install: Install, stage: []const u8 } = undefined;
var download_id: ?i64 = null;
var applying_delta = false;
var next_poll: f64 = 0;

pub fn label() [:0]const u8 {
    if (asset.len == 0) return "RELEASES";
    return switch (state.load(.acquire)) {
        .idle => "UPDATE",
        .checking => "CHECKING",
        .current => "UP TO DATE",
        .found, .downloading, .fallback => "DOWNLOADING",
        .verifying => "VERIFYING",
        .ready => if (mobile) "INSTALL" else "RESTART",
        .permission => "ALLOW INSTALL",
        .manual => "DOWNLOAD",
        .failed => "RETRY",
    };
}

pub fn progress() ?f32 {
    if (state.load(.acquire) != .downloading) return null;
    const size = transfer_size.load(.monotonic);
    const bytes = @min(received.load(.monotonic), size);
    return @as(f32, @floatFromInt(bytes)) / @as(f32, @floatFromInt(size));
}

pub fn press() void {
    if (asset.len == 0) {
        rl.OpenURL(release.latest);
        return;
    }

    switch (state.load(.acquire)) {
        .idle, .current, .failed => {
            if (mobile) {
                if (download_id) |id| android.remove(id);
                download_id = null;
            }
            received.store(0, .monotonic);
            state.store(.checking, .release);
            const thread = std.Thread.spawn(.{}, check, .{}) catch |err| return fail(err);
            thread.detach();
        },
        .ready, .permission => {
            if (mobile) {
                const id: ?i64 = if (applying_delta) null else download_id orelse return fail(error.DownloadUnavailable);
                const installed = android.install(id) catch |err| {
                    report(err);
                    return;
                };
                state.store(if (installed) .ready else .permission, .release);
            } else {
                installDesktop() catch |err| fail(err);
            }
        },
        .manual => {
            if (has_update) rl.OpenURL(update.full.url);
        },
        else => {},
    }
}

fn report(err: anyerror) void {
    rl.TraceLog(rl.LOG_WARNING, "update: %s", @errorName(err).ptr);
}

fn fail(err: anyerror) void {
    report(err);
    state.store(.failed, .release);
}

fn check() void {
    checkRelease() catch |err| fail(err);
}

fn findUpdate(client: *std.http.Client) !?release.Offer {
    if (mobile) {
        const json = try android.fetchRelease(allocator, release.api);
        defer allocator.free(json);
        return release.fromJson(allocator, json, asset, build.release_number, build.commit);
    }
    return release.check(client, asset, build.release_number, build.commit);
}

fn checkRelease() !void {
    var runtime = std.Io.Threaded.init(allocator, .{});
    defer runtime.deinit();
    const io = runtime.io();
    var client: std.http.Client = .{ .allocator = allocator, .io = io };
    defer client.deinit();

    if (has_update) update.deinit(allocator);
    has_update = false;
    update = (try findUpdate(&client)) orelse {
        state.store(.current, .release);
        return;
    };
    has_update = true;

    if (mobile) {
        state.store(.found, .release);
        return;
    }

    const install = installRoot(io) catch |err| return manual(err);
    errdefer allocator.free(install.root);
    const parent = if (builtin.os.tag == .macos) std.fs.path.dirname(install.root) orelse return error.InvalidInstall else install.root;
    std.Io.Dir.accessAbsolute(io, parent, .{ .write = true }) catch |err| {
        allocator.free(install.root);
        return manual(err);
    };
    const suffix = randomSuffix(io);
    var name: [48]u8 = undefined;
    const folder = try std.fmt.bufPrint(&name, ".ironflare-download-{s}", .{suffix});
    const stage = try std.fs.path.join(allocator, &.{ parent, folder });
    errdefer allocator.free(stage);
    const perm: std.Io.Dir.Permissions = if (builtin.os.tag == .windows) .default_dir else .fromMode(0o700);
    try std.Io.Dir.createDirAbsolute(io, stage, perm);
    errdefer std.Io.Dir.cwd().deleteTree(io, stage) catch {};

    const dir = try std.Io.Dir.openDirAbsolute(io, stage, .{});
    defer dir.close(io);
    const incremental = if (update.patch) |delta| incremental: {
        stageDesktopDelta(&client, dir, install, delta) catch |err| {
            report(err);
            dir.deleteTree(io, "payload") catch {};
            break :incremental false;
        };
        break :incremental true;
    } else false;
    if (!incremental) {
        const file = try downloadDesktop(&client, dir, asset, update.full);
        file.close(io);
    }
    const helper = if (builtin.os.tag == .windows) @embedFile("update_windows.ps1") else @embedFile("update_unix.sh");
    try dir.writeFile(io, .{ .sub_path = script, .data = helper, .flags = .{ .exclusive = true } });

    desktop = .{ .install = install, .stage = stage };
    state.store(.ready, .release);
}

fn beginDownload(artifact: release.Update) void {
    received.store(0, .monotonic);
    transfer_size.store(artifact.size, .monotonic);
    state.store(.downloading, .release);
}

fn downloadDesktop(client: *std.http.Client, dir: std.Io.Dir, name: []const u8, artifact: release.Update) !std.Io.File {
    const file = try dir.createFile(client.io, name, .{ .exclusive = true, .read = true });
    errdefer file.close(client.io);
    beginDownload(artifact);
    try release.download(client, file, artifact, &received);
    state.store(.verifying, .release);
    try release.verify(file, client.io, artifact);
    return file;
}

fn stageDesktopDelta(client: *std.http.Client, dir: std.Io.Dir, install: Install, delta: release.Update) !void {
    const io = client.io;
    defer dir.deleteFile(io, "delta.gz") catch {};
    const file = try downloadDesktop(client, dir, "delta.gz", delta);
    defer file.close(io);
    const base = try std.Io.Dir.openDirAbsolute(io, install.root, .{});
    defer base.close(io);
    try dir.createDir(io, "payload", .default_dir);
    const output = try dir.openDir(io, "payload", .{});
    defer output.close(io);
    var buffer: [16 * 1024]u8 = undefined;
    var window: [std.compress.flate.max_window_len]u8 = undefined;
    var source = file.reader(io, &buffer);
    var gzip = std.compress.flate.Decompress.init(&source.interface, .gzip, &window);
    try patch.applyTree(&gzip.reader, base, output, io, install.slug);
    const executable = switch (builtin.os.tag) {
        .windows => "bin/ironflare.exe",
        .macos => "Contents/MacOS/ironflare",
        else => "bin/ironflare",
    };
    try output.access(io, executable, .{});
    if (builtin.os.tag != .macos) {
        const content = try output.openDir(io, "share/ironflare", .{});
        content.close(io);
    }
}

fn manual(err: anyerror) void {
    report(err);
    state.store(.manual, .release);
}

fn randomSuffix(io: std.Io) [16]u8 {
    var bytes: [8]u8 = undefined;
    io.random(&bytes);
    return std.fmt.bytesToHex(bytes, .lower);
}

fn installRoot(io: std.Io) !Install {
    const exe = try std.process.executablePathAlloc(io, allocator);
    defer allocator.free(exe);

    const ext = if (builtin.os.tag == .windows) ".exe" else "";
    const basename = std.fs.path.basename(exe);
    const slug = if (std.mem.eql(u8, basename, "ironflare" ++ ext))
        "ironflare"
    else if (std.mem.eql(u8, basename, assets.legacy_name ++ ext))
        assets.legacy_name
    else
        return error.InvalidInstall;
    const bin = std.fs.path.dirname(exe) orelse return error.InvalidInstall;
    const parent = std.fs.path.dirname(bin) orelse return error.InvalidInstall;
    if (builtin.os.tag == .macos) {
        if (!std.mem.eql(u8, std.fs.path.basename(bin), "MacOS") or !std.mem.eql(u8, std.fs.path.basename(parent), "Contents")) return error.InvalidInstall;
        const app = std.fs.path.dirname(parent) orelse return error.InvalidInstall;
        if (!std.mem.endsWith(u8, app, ".app")) return error.InvalidInstall;
        return .{ .root = try allocator.dupe(u8, app), .slug = slug };
    }

    if (!std.mem.eql(u8, std.fs.path.basename(bin), "bin")) return error.InvalidInstall;
    const content = try std.fs.path.join(allocator, &.{ parent, "share", slug });
    defer allocator.free(content);
    try std.Io.Dir.accessAbsolute(io, content, .{ .write = true });
    try std.Io.Dir.accessAbsolute(io, bin, .{ .write = true });
    return .{ .root = try allocator.dupe(u8, parent), .slug = slug };
}

fn installDesktop() !void {
    const environ: std.process.Environ = .{ .block = if (builtin.os.tag == .windows)
        .global
    else
        .{ .slice = std.mem.span(std.c.environ) } };
    var runtime = std.Io.Threaded.init(allocator, .{ .environ = environ });
    defer runtime.deinit();
    const helper = try std.fs.path.join(allocator, &.{ desktop.stage, script });
    defer allocator.free(helper);

    const pid: i64 = if (builtin.os.tag == .windows) std.os.windows.GetCurrentProcessId() else std.c.getpid();
    var pid_buf: [24]u8 = undefined;
    const parent = try std.fmt.bufPrint(&pid_buf, "{d}", .{pid});
    const argv: []const []const u8 = if (builtin.os.tag == .windows)
        &.{ "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", helper, desktop.install.root, desktop.stage, parent, desktop.install.slug }
    else
        &.{ "/bin/sh", helper, desktop.install.root, desktop.stage, parent, desktop.install.slug };
    settings.save();
    const child = try std.process.spawn(runtime.io(), .{
        .argv = argv,
        .stdin = .ignore,
        .stdout = .ignore,
        .stderr = .ignore,
        .create_no_window = true,
    });
    if (builtin.os.tag == .windows) {
        std.os.windows.CloseHandle(child.id.?);
        std.os.windows.CloseHandle(child.thread_handle);
    }
    std.c.exit(0);
}

pub fn tick() void {
    if (!mobile) return;
    const phase = state.load(.acquire);
    switch (phase) {
        .found, .fallback => {
            applying_delta = phase == .found and update.patch != null;
            const artifact = if (applying_delta) update.patch.? else update.full;
            if (download_id) |id| android.remove(id);
            download_id = null;
            var runtime = std.Io.Threaded.init(allocator, .{});
            defer runtime.deinit();
            const suffix = randomSuffix(runtime.io());
            var name: [40]u8 = undefined;
            const ext = if (applying_delta) "delta" else "apk";
            const filename = std.fmt.bufPrintSentinel(&name, "ironflare-{s}.{s}", .{ suffix, ext }, 0) catch unreachable;
            download_id = android.enqueue(artifact.url, filename, applying_delta) catch |err| return androidDownloadFailed(err, applying_delta);
            next_poll = rl.GetTime() + 1;
            beginDownload(artifact);
        },
        .downloading => {
            const now = rl.GetTime();
            if (now < next_poll) return;
            next_poll = now + 1;
            const id = download_id orelse return fail(error.DownloadUnavailable);
            const download = android.poll(id) catch |err| return androidDownloadFailed(err, applying_delta);
            received.store(download.received, .monotonic);
            const file = download.file orelse return;
            state.store(.verifying, .release);
            const thread = std.Thread.spawn(.{}, verifyAndroid, .{ file, id, applying_delta }) catch |err| {
                _ = std.c.close(file.handle);
                return fail(err);
            };
            thread.detach();
        },
        else => {},
    }
}

fn androidDownloadFailed(err: anyerror, incremental: bool) void {
    if (!incremental) return fail(err);
    report(err);
    state.store(.fallback, .release);
}

fn verifyAndroid(file: std.Io.File, id: i64, incremental: bool) void {
    var runtime = std.Io.Threaded.init(allocator, .{});
    defer runtime.deinit();
    const io = runtime.io();
    const result = if (incremental)
        stageAndroidDelta(file, io)
    else
        release.verify(file, io, update.full);
    file.close(io);
    result catch |err| return androidDownloadFailed(err, incremental);
    if (incremental) android.remove(id);
    state.store(.ready, .release);
}

fn stageAndroidDelta(file: std.Io.File, io: std.Io) !void {
    try release.verify(file, io, update.patch.?);
    const paths = try android.patchPaths(allocator);
    defer allocator.free(paths.base);
    defer allocator.free(paths.cache);
    const installed = try std.Io.Dir.openFileAbsolute(io, paths.base, .{});
    defer installed.close(io);
    const cache = try std.Io.Dir.openDirAbsolute(io, paths.cache, .{});
    defer cache.close(io);
    const temporary = "ironflare-update.part";
    errdefer cache.deleteFile(io, temporary) catch {};
    {
        const output = try cache.createFile(io, temporary, .{ .permissions = .fromMode(0o600) });
        defer output.close(io);
        var buffer: [16 * 1024]u8 = undefined;
        var window: [std.compress.flate.max_window_len]u8 = undefined;
        var source = file.reader(io, &buffer);
        var gzip = std.compress.flate.Decompress.init(&source.interface, .gzip, &window);
        try patch.applyApk(&gzip.reader, installed, output, io, update.full);
    }
    try cache.rename(temporary, cache, patch.apk_name, io);
}
