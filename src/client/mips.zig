const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");

extern fn glBindTexture(target: c_uint, texture: c_uint) void;
extern fn glTexParameterf(target: c_uint, pname: c_uint, param: f32) void;

pub fn pictured(id: c_uint) bool {
    return id != 0 and id != rlgl.rlGetTextureIdDefault();
}

fn channels(format: c_int) usize {
    return switch (format) {
        rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE => 1,
        rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA => 2,
        rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8 => 3,
        rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 => 4,
        else => 0,
    };
}

pub fn upload(image: rl.Image) rl.Texture2D {
    return uploadChain(image, null);
}

/// Consume a page-allocated base image. The driver owns its own copy once
/// LoadTextureFromImage returns. Reuse the base pages for mip level zero.
pub fn uploadOwned(image: rl.Image, pixels: []u8) rl.Texture2D {
    std.debug.assert(@intFromPtr(image.data) == @intFromPtr(pixels.ptr));
    return uploadChain(image, pixels);
}

fn uploadChain(image: rl.Image, owned: ?[]u8) rl.Texture2D {
    const gpa = std.heap.page_allocator;
    var storage = owned;
    defer if (storage) |buf| gpa.free(buf);

    const n = channels(image.format);

    if (!assets.mobile or n == 0) {
        var texture = rl.LoadTextureFromImage(image);

        if (texture.id != 0) rl.GenTextureMipmaps(&texture);

        return texture;
    }

    var w: usize = @intCast(image.width);
    var h: usize = @intCast(image.height);
    var total: usize = w * h * n;
    var levels: c_int = 1;

    while (w > 1 or h > 1) : (levels += 1) {
        w = @max(1, w / 2);
        h = @max(1, h / 2);
        total += w * h * n;
    }

    w = @intCast(image.width);
    h = @intCast(image.height);
    if (owned) |base| {
        std.debug.assert(base.len == w * h * n);
        // mremap can move the mapping. Only read the new slice after success.
        storage = gpa.remap(base, total) orelse return upload(image);
    } else {
        storage = gpa.alloc(u8, total) catch return rl.LoadTextureFromImage(image);
        @memcpy(storage.?[0 .. w * h * n], @as([*]const u8, @ptrCast(image.data))[0 .. w * h * n]);
    }
    const chain = storage.?;

    var from: usize = 0;

    while (w > 1 or h > 1) {
        const nw = @max(1, w / 2);
        const nh = @max(1, h / 2);
        const to = from + w * h * n;

        for (0..nh) |y| {
            const top = from + @min(y * 2, h - 1) * w * n;
            const low = from + @min(y * 2 + 1, h - 1) * w * n;

            for (0..nw) |x| {
                const left = @min(x * 2, w - 1) * n;
                const right = @min(x * 2 + 1, w - 1) * n;

                for (0..n) |c| {
                    const sum = @as(u32, chain[top + left + c]) + chain[top + right + c] + chain[low + left + c] + chain[low + right + c];

                    chain[to + (y * nw + x) * n + c] = @intCast((sum + 2) / 4);
                }
            }
        }

        from = to;
        w = nw;
        h = nh;
    }

    var full = image;

    full.data = chain.ptr;
    full.mipmaps = levels;

    return rl.LoadTextureFromImage(full);
}

pub fn cutout(texture: *allowzero rl.Texture2D, cut: f32) void {
    var image = rl.LoadImageFromTexture(texture.*);

    if (image.data == null) return;

    defer rl.UnloadImage(image);

    rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
    rl.ImageMipmaps(&image);

    const pixels: [*]u8 = @ptrCast(image.data);
    var w: usize = @intCast(image.width);
    var h: usize = @intCast(image.height);
    var at: usize = 0;
    var target: f32 = 0;

    for (0..@intCast(image.mipmaps)) |level| {
        const count = w * h;
        const alpha = pixels[at..][0 .. count * 4];

        if (level == 0) target = covered(alpha, 1, cut) else if (@min(w, h) >= 4) {
            var low: f32 = 0.25;
            var high: f32 = 8;

            for (0..16) |_| {
                const gain = (low + high) / 2;
                if (covered(alpha, gain, cut) < target) low = gain else high = gain;
            }

            for (0..count) |k| alpha[k * 4 + 3] = @intFromFloat(@min(@as(f32, @floatFromInt(alpha[k * 4 + 3])) * high, 255));
        }

        at += count * 4;
        w = @max(1, w / 2);
        h = @max(1, h / 2);
    }

    const next = rl.LoadTextureFromImage(image);

    if (next.id == 0) return;

    rl.UnloadTexture(texture.*);
    texture.* = next;
}

fn covered(pixels: []const u8, gain: f32, cut: f32) f32 {
    var seen: usize = 0;

    for (0..pixels.len / 4) |k| {
        if (@as(f32, @floatFromInt(pixels[k * 4 + 3])) * gain > cut * 255) seen += 1;
    }

    return @as(f32, @floatFromInt(seen)) / @as(f32, @floatFromInt(pixels.len / 4));
}

pub fn surface(texture: rl.Texture2D) void {
    exact(texture);

    if (!assets.mobile and pictured(texture.id) and texture.mipmaps > 1) @import("texpack.zig").squeeze(texture);
}

pub fn exact(texture: rl.Texture2D) void {
    if (!pictured(texture.id)) return;
    rl.SetTextureFilter(texture, if (texture.mipmaps > 1) rl.TEXTURE_FILTER_TRILINEAR else rl.TEXTURE_FILTER_BILINEAR);
    if (assets.mobile or texture.mipmaps < 2) return;
    glBindTexture(0x0de1, texture.id);
    @import("glproc.zig").surfaceAnisotropy(0x0de1);
    glBindTexture(0x0de1, 0);
}

pub fn relief(texture: rl.Texture2D) void {
    if (assets.mobile or !pictured(texture.id) or texture.mipmaps < 2) return;

    glBindTexture(0x0de1, texture.id);
    @import("glproc.zig").lightAnisotropy(0x0de1);
    glBindTexture(0x0de1, 0);
}

pub fn limit(texture: rl.Texture2D, last: f32) void {
    glBindTexture(0x0DE1, texture.id);
    glTexParameterf(0x0DE1, 0x813D, last);
    glBindTexture(0x0DE1, 0);
}

pub fn load(path: [*c]const u8) rl.Texture2D {
    const image = rl.LoadImage(path);

    if (image.data == null) return std.mem.zeroes(rl.Texture2D);

    defer rl.UnloadImage(image);

    return upload(image);
}

pub fn font(data: []const u8, px: c_int, points: [*c]c_int, count: c_int) rl.Font {
    var out = std.mem.zeroes(rl.Font);

    out.baseSize = px;
    out.glyphPadding = @max(4, @divTrunc(px, 8));
    out.glyphs = rl.LoadFontData(data.ptr, @intCast(data.len), px, points, if (count > 0) count else 95, rl.FONT_DEFAULT, &out.glyphCount);

    if (out.glyphs == null) return rl.GetFontDefault();

    const atlas = rl.GenImageFontAtlas(out.glyphs, &out.recs, out.glyphCount, px, out.glyphPadding, 0);

    defer rl.UnloadImage(atlas);

    if (!assets.mobile) {
        out.texture = rl.LoadTextureFromImage(atlas);
        rl.GenTextureMipmaps(&out.texture);
        glBindTexture(0x0DE1, out.texture.id);
        glTexParameterf(0x0DE1, 0x8501, -0.75);
        glBindTexture(0x0DE1, 0);

        return out;
    }

    out.texture = upload(atlas);

    return out;
}
