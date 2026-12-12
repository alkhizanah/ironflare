const std = @import("std");
const builtin = @import("builtin");
const release = @import("update_release.zig");
const Io = std.Io;
const Sha256 = std.crypto.hash.sha2.Sha256;

pub const apk_name = "ironflare-update.apk";
const max_records = 65_536;

fn expect(input: *Io.Reader, magic: []const u8) !void {
    var header: [8]u8 = undefined;
    try input.readSliceAll(&header);
    if (!std.mem.eql(u8, &header, magic)) return error.InvalidPatch;
}

fn end(input: *Io.Reader) !void {
    if (input.takeByte()) |_| {
        return error.InvalidPatch;
    } else |err| {
        if (err != error.EndOfStream) return err;
    }
}

fn copyBytes(input: *Io.Reader, output: Io.File, io: Io, size: u64, hash: *Sha256) !void {
    var buf: [64 * 1024]u8 = undefined;
    var left = size;
    while (left > 0) {
        const chunk = buf[0..@min(left, buf.len)];
        try input.readSliceAll(chunk);
        try output.writeStreamingAll(io, chunk);
        hash.update(chunk);
        left -= chunk.len;
    }
}

fn checkHash(hash: *Sha256, expected: [32]u8) !void {
    const actual = hash.finalResult();
    if (!std.mem.eql(u8, &actual, &expected)) return error.IntegrityCheckFailed;
}

pub fn applyApk(input: *Io.Reader, base: Io.File, output: Io.File, io: Io, target: release.Update) !void {
    try expect(input, "IFAPK001");
    const count = try input.takeInt(u32, .little);
    if (count == 0 or count > max_records) return error.InvalidPatch;
    const base_size = try base.length(io);
    var left = target.size;
    var hash = Sha256.init(.{});
    var buffer: [64 * 1024]u8 = undefined;
    for (0..count) |_| {
        const op = try input.takeByte();
        const size = try input.takeInt(u32, .little);
        if (size == 0 or size > left) return error.InvalidPatch;
        left -= size;
        switch (op) {
            0 => {
                var offset: u64 = try input.takeInt(u32, .little);
                if (offset + size > base_size) return error.InvalidPatch;
                var remaining: u32 = size;
                while (remaining > 0) {
                    const chunk = buffer[0..@min(remaining, buffer.len)];
                    if (try base.readPositionalAll(io, chunk, offset) != chunk.len) return error.WrongSize;
                    try output.writeStreamingAll(io, chunk);
                    hash.update(chunk);
                    offset += chunk.len;
                    remaining -= @intCast(chunk.len);
                }
            },
            1 => try copyBytes(input, output, io, size, &hash),
            else => return error.InvalidPatch,
        }
    }
    if (left != 0) return error.WrongSize;
    try end(input);
    try checkHash(&hash, target.digest);
    try output.sync(io);
}

fn validPath(path: []const u8) bool {
    var parts = std.mem.splitScalar(u8, path, '/');
    while (parts.next()) |part| {
        if (part.len == 0 or part[part.len - 1] == ' ' or part[part.len - 1] == '.') return false;
        for (part) |ch| if (ch < 32 or ch >= 127 or std.mem.indexOfScalar(u8, "\\:\"<>|?*", ch) != null) return false;
        const stem = part[0 .. std.mem.indexOfScalar(u8, part, '.') orelse part.len];
        for ([_][]const u8{ "con", "prn", "aux", "nul" }) |reserved| {
            if (std.ascii.eqlIgnoreCase(stem, reserved)) return false;
        }
        if (stem.len == 4 and std.ascii.isDigit(stem[3]) and
            (std.ascii.eqlIgnoreCase(stem[0..3], "com") or std.ascii.eqlIgnoreCase(stem[0..3], "lpt"))) return false;
    }
    return path.len != 0;
}

fn reusePath(path: []const u8, slug: []const u8, buf: []u8) ![]const u8 {
    if (std.mem.eql(u8, slug, "ironflare")) return path;
    for ([_][]const u8{ "bin/", "share/", "Contents/MacOS/" }) |parent| {
        if (std.mem.startsWith(u8, path, parent) and std.mem.startsWith(u8, path[parent.len..], "ironflare")) {
            return std.fmt.bufPrint(buf, "{s}{s}{s}", .{ parent, slug, path[parent.len + "ironflare".len ..] });
        }
    }
    return path;
}

pub fn applyTree(input: *Io.Reader, base: Io.Dir, stage: Io.Dir, io: Io, slug: []const u8) !void {
    try expect(input, "IFTREE01");
    const count = try input.takeInt(u32, .little);
    if (count == 0 or count > max_records) return error.InvalidPatch;
    var left: u64 = release.max_asset;
    var name: [1024]u8 = undefined;
    var legacy: [1024]u8 = undefined;
    for (0..count) |_| {
        const flags = try input.takeByte();
        const path_len = try input.takeInt(u16, .little);
        const size = try input.takeInt(u32, .little);
        if (flags > 3 or path_len == 0 or path_len > name.len or size > left) return error.InvalidPatch;
        left -= size;
        var digest: [32]u8 = undefined;
        try input.readSliceAll(&digest);
        const path = name[0..path_len];
        try input.readSliceAll(path);
        if (!validPath(path)) return error.InvalidPatch;
        if (std.fs.path.dirname(path)) |parent| try stage.createDirPath(io, parent);
        const permissions: Io.File.Permissions = if (builtin.os.tag == .windows)
            .default_file
        else
            .fromMode(if (flags & 2 != 0) 0o755 else 0o644);
        const out = try stage.createFile(io, path, .{ .exclusive = true, .permissions = permissions });
        defer out.close(io);
        var hash = Sha256.init(.{});
        if (flags & 1 != 0) {
            try copyBytes(input, out, io, size, &hash);
        } else {
            const file = try base.openFile(io, try reusePath(path, slug, &legacy), .{});
            defer file.close(io);
            if (try file.length(io) != size) return error.WrongSize;
            var reader = file.readerStreaming(io, &.{});
            try copyBytes(&reader.interface, out, io, size, &hash);
        }
        try checkHash(&hash, digest);
    }
    try end(input);
}

test "update paths cannot escape staging or name Windows devices" {
    try std.testing.expect(validPath("share/ironflare/cars/Exhaust 2.glb"));
    try std.testing.expect(validPath("Contents/_CodeSignature/CodeResources"));
    for ([_][]const u8{ "", "../foo", "/abs", "foo/../../bar", "bin\\ironflare", "D:boot", "share//game", "share/con.txt", "share/file.", "share/LPT1" }) |path| {
        try std.testing.expect(!validPath(path));
    }
}

test "APK patch reuses old byte ranges and requires the target checksum" {
    const io = std.testing.io;
    var temp = std.testing.tmpDir(.{});
    defer temp.cleanup();
    try temp.dir.writeFile(io, .{ .sub_path = "old", .data = "abcXYZ" });
    const base = try temp.dir.openFile(io, "old", .{});
    defer base.close(io);
    const out = try temp.dir.createFile(io, "new", .{ .read = true });
    defer out.close(io);
    const data = "IFAPK001\x02\x00\x00\x00\x00\x03\x00\x00\x00\x03\x00\x00\x00\x01\x02\x00\x00\x00!!";
    var input: Io.Reader = .fixed(data);
    var digest: [32]u8 = undefined;
    Sha256.hash("XYZ!!", &digest, .{});
    var target = release.Update{ .url = "", .size = 5, .digest = digest };
    try applyApk(&input, base, out, io, target);
    try release.verify(out, io, target);
    input = .fixed(data);
    target.digest[0] ^= 1;
    try std.testing.expectError(error.IntegrityCheckFailed, applyApk(&input, base, out, io, target));
}
