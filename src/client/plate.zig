const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const jpeg = @import("jpeg.zig");
const theme = @import("theme.zig");
const diorama = @import("diorama.zig");

pub const Shot = struct {
    anchor: rl.Vector2,
    pitch: f32,
    ratio: f32 = aspect,

    pub fn footAngle(shot: Shot) f32 {
        return std.math.atan((shot.anchor.y - 0.5) / focal) + shot.pitch;
    }
};

pub const yard: Shot = .{ .anchor = .{ .x = 0.415, .y = 0.734375 }, .pitch = 0.03, .ratio = 16.0 / 9.0 };
pub const street: Shot = .{ .anchor = .{ .x = 0.301, .y = 0.7 }, .pitch = 0.06 };

const aspect: f32 = 2.4;
pub const focal: f32 = 1.7437;

var texture: ?rl.Texture2D = null;
var soft_texture: ?rl.Texture2D = null;
var soft_tried = false;
var modes_texture: ?rl.Texture2D = null;
var modes_tried = false;
const Source = enum { home, background };
var source: ?Source = null;

fn open(which: Source) ?rl.Texture2D {
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const path = assets.file(&buf, if (which == .home) "ui/menu/home.etc" else "ui/menu/background.etc");

        if (etc.load(path)) |t| return t;
    }

    const t = jpeg.loadTexture(assets.file(&buf, if (which == .home) "ui/menu/home.jpg" else "ui/menu/background.jpg"));

    if (t.id == 0) return null;

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);

    return t;
}

fn image(which: Source) ?rl.Texture2D {
    if (source != which) {
        drop();
        source = which;
        texture = open(which) orelse if (which == .home) open(.background) else null;

        if (texture) |t| rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    }

    return texture;
}

pub fn drop() void {
    if (texture) |t| rl.UnloadTexture(t);

    texture = null;
    source = null;
}

pub fn unload() void {
    drop();

    for ([_]*?rl.Texture2D{ &soft_texture, &modes_texture, &duel_texture }, [_]*bool{ &soft_tried, &modes_tried, &duel_tried }) |t, tried| {
        if (t.*) |held| rl.UnloadTexture(held);

        t.* = null;
        tried.* = false;
    }

    diorama.release();
}

pub fn place(w: f32, h: f32, feet: rl.Vector2, shot: Shot) rl.Rectangle {
    const anchor = shot.anchor;
    var tall = @max(h, feet.x / (anchor.x * shot.ratio));

    tall = @max(tall, (w - feet.x) / ((1 - anchor.x) * shot.ratio));
    tall = @max(tall, @max(feet.y / anchor.y, (h - feet.y) / (1 - anchor.y)));

    return .{ .x = feet.x - anchor.x * shot.ratio * tall, .y = feet.y - anchor.y * tall, .width = shot.ratio * tall, .height = tall };
}

pub fn around(w: f32, h: f32, feet: rl.Vector2, least: f32, shot: Shot) rl.Rectangle {
    const anchor = shot.anchor;
    const sides = @max(feet.x / (anchor.x * aspect), (w - feet.x) / ((1 - anchor.x) * aspect));
    const tall = @max(least, @max(@max(sides, (h - feet.y) / (1 - anchor.y)), @min(h, feet.y) / anchor.y));

    return .{ .x = feet.x - anchor.x * aspect * tall, .y = feet.y - anchor.y * tall, .width = aspect * tall, .height = tall };
}

pub fn draw(dst: rl.Rectangle, a: f32) void {
    diorama.step();

    if (!diorama.live()) picture(dst, a);
}

pub fn picture(dst: rl.Rectangle, a: f32) void {
    paint(dst, theme.fade(rl.WHITE, a), .background);
}

pub fn home(dst: rl.Rectangle, a: f32) void {
    paint(dst, theme.fade(rl.WHITE, a), .home);
}

fn extra(slot: *?rl.Texture2D, tried: *bool, name: [:0]const u8) ?rl.Texture2D {
    if (tried.*) return slot.*;

    tried.* = true;

    var buf: [512]u8 = undefined;
    const t = jpeg.loadTexture(assets.file(&buf, name));

    if (t.id == 0) return null;

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    slot.* = t;

    return t;
}

pub fn soft() ?rl.Texture2D {
    return extra(&soft_texture, &soft_tried, "ui/menu/home_soft.jpg");
}

var duel_texture: ?rl.Texture2D = null;
var duel_tried = false;

pub fn duel() ?rl.Texture2D {
    return extra(&duel_texture, &duel_tried, "ui/menu/sword.jpg");
}

pub fn modes() ?rl.Texture2D {
    return extra(&modes_texture, &modes_tried, "ui/menu/modes.jpg");
}

fn paint(dst: rl.Rectangle, tint: rl.Color, which: Source) void {
    const t = image(which) orelse return;
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(t.width), .height = @floatFromInt(t.height) };

    rl.DrawTexturePro(t, src, dst, .{ .x = 0, .y = 0 }, 0, tint);
}
