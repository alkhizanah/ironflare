const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const mips = @import("mips.zig");
const assets = @import("assets.zig");
const air = @import("air.zig");

var pictures: [air.count]?rl.Texture2D = @splat(null);
var crops: [air.count]rl.Rectangle = @splat(.{ .x = 0, .y = 0, .width = 0, .height = 0 });

pub fn open() void {
    for (@import("shared").jetfight.fleet) |kind| {
        if (pictures[kind] != null) continue;

        var sub: [64]u8 = undefined;
        var buf: [640]u8 = undefined;
        const name = std.fmt.bufPrint(&sub, "ui/jets/{s}.png", .{air.specs[kind].dir}) catch continue;
        const image = rl.LoadImage(assets.file(&buf, name).ptr);

        if (image.data == null) continue;

        defer rl.UnloadImage(image);

        const tex = mips.upload(image);

        if (tex.id == 0) continue;

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
        pictures[kind] = tex;
        crops[kind] = rl.GetImageAlphaBorder(image, 0.04);
    }
}

pub fn close() void {
    for (&pictures) |*slot| {
        if (slot.*) |tex| rl.UnloadTexture(tex);

        slot.* = null;
    }
}

pub fn draw(kind: usize, r: rl.Rectangle, a: f32) void {
    const tex = pictures[kind] orelse return;
    const crop = crops[kind];

    if (crop.width <= 0 or crop.height <= 0) return;

    const k = @min(r.width / crop.width, r.height / crop.height);
    const w = @round(crop.width * k);
    const h = @round(crop.height * k);
    const spot: rl.Rectangle = .{ .x = @round(r.x + (r.width - w) / 2), .y = @round(r.y + (r.height - h) / 2), .width = w, .height = h };

    rl.DrawTexturePro(tex, crop, spot, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, a));
}
