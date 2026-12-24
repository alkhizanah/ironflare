// Optional Linux desktop fast path. Use the stable TurboJPEG C ABI without
// adding a required shared library to the game package.
const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const mips = @import("mips.zig");

const Handle = *anyopaque;
const Api = struct {
    tjInitDecompress: *const fn () callconv(.c) ?Handle,
    tjDestroy: *const fn (Handle) callconv(.c) c_int,
    tjDecompressHeader3: *const fn (Handle, [*]const u8, c_ulong, *c_int, *c_int, *c_int, *c_int) callconv(.c) c_int,
    tjDecompress2: *const fn (Handle, [*]const u8, c_ulong, [*]u8, c_int, c_int, c_int, c_int, c_int) callconv(.c) c_int,

    fn load() ?Api {
        if (builtin.os.tag != .linux or builtin.abi.isAndroid()) return null;
        const lib = std.c.dlopen("libturbojpeg.so.0", .{ .LAZY = true }) orelse return null;
        var table: Api = undefined;
        inline for (@typeInfo(Api).@"struct".field_names) |name| {
            const sym = std.c.dlsym(lib, name) orelse {
                _ = std.c.dlclose(lib);
                return null;
            };
            @field(table, name) = @ptrCast(@alignCast(sym));
        }
        return table;
    }
};

var checked = false;
var api: ?Api = null;

pub const Job = struct {
    handle: Handle,
    image: rl.Image,

    // Resolve the library and reserve the output on the loading thread.
    // This keeps large, short-lived RGB buffers out of worker malloc arenas.
    pub fn prepare(bytes: []const u8) ?Job {
        if (!checked) {
            checked = true;
            api = Api.load();
        }
        const lib = api orelse return null;
        const handle = lib.tjInitDecompress() orelse return null;
        var width: c_int = 0;
        var height: c_int = 0;
        var subsampling: c_int = 0;
        var space: c_int = 0;
        if (lib.tjDecompressHeader3(handle, bytes.ptr, @intCast(bytes.len), &width, &height, &subsampling, &space) == 0 and
            width > 0 and width <= 4096 and height > 0 and height <= 2048 and (space == 0 or space == 1))
        {
            if (rl.MemAlloc(@intCast(width * height * 3))) |pixels| return .{
                .handle = handle,
                .image = .{ .data = pixels, .width = width, .height = height, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8 },
            };
        }
        _ = lib.tjDestroy(handle);
        return null;
    }

    pub fn decode(job: Job, bytes: []const u8) ?rl.Image {
        const lib = api.?;
        defer _ = lib.tjDestroy(job.handle);
        const rgb = 0;
        const accurate_dct = 4096;
        const img = job.image;
        if (lib.tjDecompress2(job.handle, bytes.ptr, @intCast(bytes.len), @ptrCast(img.data.?), img.width, 0, img.height, rgb, accurate_dct) == 0) return img;
        rl.UnloadImage(img);
        return null;
    }
};

// Menu backgrounds and map previews live outside models. Keep the normal
// mipmap path and decode from the same bytes if TurboJPEG is unavailable.
pub fn loadTexture(path: [:0]const u8) rl.Texture2D {
    if (builtin.os.tag != .linux or builtin.abi.isAndroid()) return mips.load(path.ptr);

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size);
    if (raw == null) return std.mem.zeroes(rl.Texture2D);
    defer rl.UnloadFileData(raw);

    if (size <= 0) return std.mem.zeroes(rl.Texture2D);
    const bytes = raw[0..@intCast(size)];
    const fast = if (Job.prepare(bytes)) |job| job.decode(bytes) else null;
    const image = fast orelse rl.LoadImageFromMemory(".jpg", raw, size);
    if (image.data == null) return std.mem.zeroes(rl.Texture2D);
    defer rl.UnloadImage(image);

    return mips.upload(image);
}
