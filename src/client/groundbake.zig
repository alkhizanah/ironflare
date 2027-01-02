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
    expanded_chroma: bool = false,
};

const Kind = enum {
    terrain,
    road,

    fn stem(kind: Kind) []const u8 {
        return if (kind == .road) "road_lit" else "lit";
    }
};

pub fn key() u64 {
    var h = std.hash.Wyhash.init(0x67726f756e64);
    const e = models_mod.ground_extent;
    const steps = 64;

    if (shared.terrain.current == .desert_race) {
        const n = 256;
        const sample = std.heap.page_allocator.alloc(u8, n * n * 4) catch return 0;
        defer std.heap.page_allocator.free(sample);

        models_mod.groundSample(sample, n);
        h.update(sample);
    } else h.update(models_mod.ground_pixels);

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

fn path(buf: []u8, kind: Kind, ext: []const u8) [:0]const u8 {
    var name: [96]u8 = undefined;
    const sub = std.fmt.bufPrint(&name, "textures/{s}_{s}.{s}", .{ @tagName(shared.terrain.current), kind.stem(), ext }) catch return "";

    return assets.file(buf, sub);
}

pub fn warmth() f32 {
    return if (shared.terrain.current == .desert) 0.3 else 0;
}

pub fn load(with_code: bool) ?Baked {
    return loadKind(.terrain, with_code);
}

pub fn loadRoad() ?rl.Texture2D {
    const bake = loadKind(.road, false) orelse return null;
    return bake.color;
}

fn loadKind(kind: Kind, with_code: bool) ?Baked {
    var cbuf: [512]u8 = undefined;
    var kbuf: [512]u8 = undefined;
    const color_path = path(&cbuf, kind, "etc");
    const code_path = path(&kbuf, kind, "bin");

    if (!assets.exists(color_path) or !assets.exists(code_path)) return null;

    var size: c_int = 0;
    const raw = rl.LoadFileData(code_path.ptr, &size) orelse return null;

    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];

    if (data.len < 12) return null;

    // The high bit marks the 3x chroma transform in tools/rebake.py.
    const header = std.mem.readInt(u32, data[0..4], .little);
    const expanded = header >> 31 != 0;
    const n = header & 0x7fffffff;
    if (expanded and (!with_code or (terrainlib.normal[2] >= 1 and warmth() == 0))) return stale();
    const stored = std.mem.readInt(u64, data[4..12], .little);

    const payload = if (kind == .road) @as(usize, 0) else @as(usize, n) * n;
    if (n == 0 or data.len != 12 + payload) return stale();

    const wanted = key();

    if (stored != wanted) {
        rl.TraceLog(rl.LOG_WARNING, "GROUND: %s was baked for %016llx, this build needs %016llx", code_path.ptr, @as(c_ulonglong, stored), @as(c_ulonglong, wanted));

        return stale();
    }

    const color = etc.load(color_path) orelse return null;

    rl.SetTextureWrap(color, rl.TEXTURE_WRAP_CLAMP);

    if (!with_code) return .{ .color = color, .code = .{} };

    const image: rl.Image = .{ .data = @constCast(data[12..].ptr), .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE };
    const code = rl.LoadTextureFromImage(image);

    if (code.id == 0) {
        rl.UnloadTexture(color);

        return null;
    }

    rl.SetTextureFilter(code, rl.TEXTURE_FILTER_POINT);
    rl.SetTextureWrap(code, rl.TEXTURE_WRAP_CLAMP);

    return .{ .color = color, .code = code, .expanded_chroma = expanded };
}

fn stale() ?Baked {
    rl.TraceLog(rl.LOG_WARNING, "GROUND: baked ground file is stale (run tools/rebake.sh)");

    return null;
}

pub fn save(texture: rl.Texture2D, dir: []const u8) void {
    saveKind(texture, dir, .terrain);
}

pub fn saveRoad(texture: rl.Texture2D, dir: []const u8) void {
    saveKind(texture, dir, .road);
}

fn saveKind(texture: rl.Texture2D, dir: []const u8, kind: Kind) void {
    var image = rl.LoadImageFromTexture(texture);

    defer rl.UnloadImage(image);

    if (image.data == null) return;

    rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    const n: usize = @intCast(image.width);
    const pixels: [*]const u8 = @ptrCast(image.data.?);
    var buf: [512]u8 = undefined;
    const raw_path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}_{s}.rgba", .{ dir, @tagName(shared.terrain.current), kind.stem() }, 0) catch return;
    const head_len = 12;
    const out = std.heap.page_allocator.alloc(u8, head_len + n * n * 4) catch return;

    defer std.heap.page_allocator.free(out);

    std.mem.writeInt(u32, out[0..4], @intCast(n), .little);
    std.mem.writeInt(u64, out[4..12], key(), .little);
    @memcpy(out[head_len..], pixels[0 .. n * n * 4]);
    _ = rl.SaveFileData(raw_path.ptr, out.ptr, @intCast(out.len));
}
