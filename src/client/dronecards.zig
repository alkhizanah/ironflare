const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const mips = @import("mips.zig");
const assets = @import("assets.zig");
const dronemodels = @import("dronemodels.zig");

const Kind = dronemodels.Kind;

pub const order = [_]Kind{ .racer, .hunter, .heavy, .kamikaze, .dart, .warhead };

var pictures: [order.len]?rl.Texture2D = @splat(null);
var crops: [order.len]rl.Rectangle = undefined;
var loaded = false;

fn note(kind: Kind) [:0]const u8 {
    return switch (kind) {
        .racer => "Fast, light guns",
        .hunter => "Long range guns",
        .heavy => "Slow, strong hull",
        .kamikaze => "Ram, balanced",
        .dart => "Ram, fastest",
        .warhead => "Ram, biggest blast",
    };
}

pub fn at(kind: Kind) usize {
    return std.mem.indexOfScalar(Kind, &order, kind) orelse 0;
}

pub fn next(kind: Kind, dir: i32) Kind {
    return order[@intCast(@mod(@as(i32, @intCast(at(kind))) + dir, @as(i32, order.len)))];
}

pub fn open() void {
    if (loaded) return;

    loaded = true;

    for (order, &pictures, &crops) |kind, *slot, *crop| {
        var sub: [64]u8 = undefined;
        var buf: [640]u8 = undefined;
        const name = std.fmt.bufPrint(&sub, "ui/drones/{s}.png", .{@tagName(kind)}) catch continue;
        const image = rl.LoadImage(assets.file(&buf, name).ptr);

        if (image.data == null) continue;

        defer rl.UnloadImage(image);

        const tex = mips.upload(image);

        if (tex.id == 0) continue;

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
        slot.* = tex;
        crop.* = rl.GetImageAlphaBorder(image, 0.04);
    }
}

pub fn close() void {
    for (&pictures) |*slot| {
        if (slot.*) |tex| rl.UnloadTexture(tex);

        slot.* = null;
    }

    loaded = false;
}

pub fn draw(i: usize, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const kind = order[i];
    const path = frame.chamfer(frame.box(r), @splat(10 * s));
    const lift: f32 = if (on) 0.07 else if (hover) 0.035 else 0;
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.yellow, lift);
    const foot = 58 * s;
    const pad = 12 * s;

    slant.fill(path, .solid(theme.fade(face, a)));
    picture(i, .{ .x = r.x + pad, .y = r.y + pad, .width = r.width - pad * 2, .height = r.height - foot - pad }, a);
    frame.outline(path, if (on) @max(2, 3 * s) else 1.5 * s, theme.fade(if (on) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), a));
    frame.text(theme.bold, dronemodels.label(kind), r.x + 14 * s, r.y + r.height - 38 * s, 17 * s, r.width - 28 * s, theme.fade(kit.cream, a));
    frame.text(theme.body, note(kind), r.x + 14 * s, r.y + r.height - 18 * s, 12 * s, r.width - 28 * s, theme.fade(kit.muted, a));
}

fn picture(i: usize, r: rl.Rectangle, a: f32) void {
    const tex = pictures[i] orelse return;
    const crop = crops[i];

    if (crop.width <= 0 or crop.height <= 0) return;

    const k = @min(r.width / crop.width, r.height / crop.height);
    const w = @round(crop.width * k);
    const h = @round(crop.height * k);
    const spot: rl.Rectangle = .{ .x = @round(r.x + (r.width - w) / 2), .y = @round(r.y + (r.height - h) / 2), .width = w, .height = h };

    rl.DrawTexturePro(tex, crop, spot, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, a));
}
