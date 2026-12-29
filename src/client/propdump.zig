//! Opt-in desktop inspection of final CPU-side environment meshes. Set
//! DF_DETAIL_DIR to a fresh capture root for each revision. Concurrent map
//! captures share the first copy of a given (detail, file) pair.
const std = @import("std");
const rl = @import("raylib");
const io = std.Io.Threaded.global_single_threaded.io();

pub fn save(model: rl.Model, file: []const u8, detail: u8) void {
    if (@import("assets.zig").mobile) return;
    const dir = std.mem.span(std.c.getenv("DF_DETAIL_DIR") orelse return);
    if (dir.len == 0 or model.meshCount <= 0 or model.meshes == null) return;
    dump(model, file, detail, dir) catch |err| {
        std.debug.print("prop dump {s} failed ({s})\n", .{ file, @errorName(err) });
    };
}

fn dump(model: rl.Model, file: []const u8, detail: u8, dir: []const u8) !void {
    if (file.len == 0 or std.fs.path.isAbsolute(file) or std.mem.indexOf(u8, file, "..") != null) return error.InvalidModelName;
    var buf: [4096]u8 = undefined;
    const path = try std.fmt.bufPrint(&buf, "{s}/{d}/{s}.mesh", .{ dir, detail, file });
    const cwd = std.Io.Dir.cwd();
    try cwd.createDirPath(io, std.fs.path.dirname(path) orelse return error.InvalidModelName);
    const out = cwd.createFile(io, path, .{ .exclusive = true }) catch |err| switch (err) {
        error.PathAlreadyExists => return,
        else => return err,
    };
    errdefer cwd.deleteFile(io, path) catch {};
    defer out.close(io);

    // Native-endian u32 headers and tightly packed Raylib attribute arrays.
    const count: u32 = @intCast(model.meshCount);
    try out.writeStreamingAll(io, "IFM1");
    try out.writeStreamingAll(io, std.mem.asBytes(&count));
    for (model.meshes[0..count], 0..) |part, i| {
        if (part.vertices == null or part.vertexCount <= 0 or part.triangleCount < 0) return error.MissingVertices;
        const n: usize = @intCast(part.vertexCount);
        const t: usize = @intCast(part.triangleCount);
        if (part.indices == null and 3 * t > n) return error.MissingIndices;
        const flags: u32 = @as(u32, @intFromBool(part.normals != null)) |
            (@as(u32, @intFromBool(part.texcoords != null)) << 1) |
            (@as(u32, @intFromBool(part.colors != null)) << 2) |
            (@as(u32, @intFromBool(part.indices != null)) << 3);
        const header = [4]u32{
            @intCast(n), @intCast(t), flags, if (model.meshMaterial != null) @intCast(model.meshMaterial[i]) else 0,
        };
        try out.writeStreamingAll(io, std.mem.asBytes(&header));
        try out.writeStreamingAll(io, std.mem.sliceAsBytes(part.vertices[0 .. 3 * n]));
        if (part.normals != null) try out.writeStreamingAll(io, std.mem.sliceAsBytes(part.normals[0 .. 3 * n]));
        if (part.texcoords != null) try out.writeStreamingAll(io, std.mem.sliceAsBytes(part.texcoords[0 .. 2 * n]));
        if (part.colors != null) try out.writeStreamingAll(io, part.colors[0 .. 4 * n]);
        if (part.indices != null) try out.writeStreamingAll(io, std.mem.sliceAsBytes(part.indices[0 .. 3 * t]));
    }
}
