const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const models_mod = @import("models.zig");
const terrainlib = @import("terrainlib.zig");

pub const Baked = struct {
    color: rl.Texture2D,
    code: rl.Texture2D,
    pave: bool,
};

pub fn key() u64 {
    var h = std.hash.Wyhash.init(0x67726f756e64);
    const e = models_mod.ground_extent;
    const steps = 64;

    h.update(models_mod.ground_pixels);

    for (0..steps + 1) |i| {
        for (0..steps + 1) |j| {
            const x = -e + 2 * e * @as(f32, @floatFromInt(i)) / steps;
            const z = -e + 2 * e * @as(f32, @floatFromInt(j)) / steps;
            const y = shared.terrain.height(x, z);

            h.update(std.mem.asBytes(&y));
        }
    }

    inline for (.{ terrainlib.pick, terrainlib.look, terrainlib.normal, terrainlib.snow, terrainlib.pave, terrainlib.even, terrainlib.scree }) |v| h.update(std.mem.asBytes(&v));

    return h.final();
}

fn path(buf: []u8, ext: []const u8) [:0]const u8 {
    var name: [96]u8 = undefined;
    const sub = std.fmt.bufPrint(&name, "textures/{s}_lit.{s}", .{ @tagName(shared.terrain.current), ext }) catch return "";

    return assets.file(buf, sub);
}

pub fn load() ?Baked {
    var cbuf: [512]u8 = undefined;
    var kbuf: [512]u8 = undefined;
    const color_path = path(&cbuf, "etc");
    const code_path = path(&kbuf, "bin");

    if (!assets.exists(color_path) or !assets.exists(code_path)) return null;

    var size: c_int = 0;
    const raw = rl.LoadFileData(code_path.ptr, &size) orelse return null;

    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];

    if (data.len < 12) return null;

    const n = std.mem.readInt(u32, data[0..4], .little);
    const stored = std.mem.readInt(u64, data[4..12], .little);

    if (n == 0 or data.len != 12 + n * n) return stale();
    if (stored != key()) return stale();

    const color = etc.load(color_path) orelse return null;
    const image: rl.Image = .{ .data = @constCast(data[12..].ptr), .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE };
    var code = rl.LoadTextureFromImage(image);

    if (code.id == 0) {
        rl.UnloadTexture(color);

        return null;
    }

    rl.GenTextureMipmaps(&code);
    rl.SetTextureFilter(code, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(code, rl.TEXTURE_WRAP_CLAMP);
    rl.SetTextureWrap(color, rl.TEXTURE_WRAP_CLAMP);

    return .{ .color = color, .code = code, .pave = hasPave(data[12..], n) };
}

fn hasPave(code: []const u8, n: u32) bool {
    const edge = n / 50;
    const lanes = 16;

    for (edge..n - edge) |row| {
        const line = code[row * n + edge .. (row + 1) * n - edge];
        var i: usize = 0;

        while (i + lanes <= line.len) : (i += lanes) {
            const v: @Vector(lanes, u8) = line[i..][0..lanes].*;

            if (@reduce(.Or, v >= @as(@Vector(lanes, u8), @splat(240)))) return true;
        }

        for (line[i..]) |b| {
            if (b >= 240) return true;
        }
    }

    return false;
}

fn stale() ?Baked {
    rl.TraceLog(rl.LOG_WARNING, "GROUND: baked ground file is stale, baking at load (run tools/rebake.sh)");

    return null;
}

pub fn save(texture: rl.Texture2D, dir: []const u8) void {
    var image = rl.LoadImageFromTexture(texture);

    defer rl.UnloadImage(image);

    if (image.data == null) return;

    rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    const n: usize = @intCast(image.width);
    const pixels: [*]const u8 = @ptrCast(image.data.?);
    var buf: [512]u8 = undefined;
    const raw_path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}_lit.rgba", .{ dir, @tagName(shared.terrain.current) }, 0) catch return;
    const head_len = 12;
    const out = std.heap.page_allocator.alloc(u8, head_len + n * n * 4) catch return;

    defer std.heap.page_allocator.free(out);

    std.mem.writeInt(u32, out[0..4], @intCast(n), .little);
    std.mem.writeInt(u64, out[4..12], key(), .little);
    @memcpy(out[head_len..], pixels[0 .. n * n * 4]);
    _ = rl.SaveFileData(raw_path.ptr, out.ptr, @intCast(out.len));
}
