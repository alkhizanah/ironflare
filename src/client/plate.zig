const std = @import("std");
const rl = @import("raylib");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const jpeg = @import("jpeg.zig");
const theme = @import("theme.zig");
const diorama = @import("diorama.zig");

pub const Shot = struct {
    anchor: rl.Vector2,
    pitch: f32,

    pub fn footAngle(shot: Shot) f32 {
        return std.math.atan((shot.anchor.y - 0.5) / focal) + shot.pitch;
    }
};

pub const yard: Shot = .{ .anchor = .{ .x = 0.301, .y = 0.847 }, .pitch = -0.063 };
pub const street: Shot = .{ .anchor = .{ .x = 0.301, .y = 0.7 }, .pitch = 0.06 };

const aspect: f32 = 2.4;
pub const focal: f32 = 1.7437;

var texture: ?rl.Texture2D = null;
var home_shader: ?rl.Shader = null;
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
    if (home_shader) |shader| rl.UnloadShader(shader);
    home_shader = null;
    diorama.release();
}

pub fn place(w: f32, h: f32, feet: rl.Vector2, shot: Shot) rl.Rectangle {
    const anchor = shot.anchor;
    var tall = @max(h, feet.x / (anchor.x * aspect));

    tall = @max(tall, (w - feet.x) / ((1 - anchor.x) * aspect));
    tall = @max(tall, @max(feet.y / anchor.y, (h - feet.y) / (1 - anchor.y)));

    return .{ .x = feet.x - anchor.x * aspect * tall, .y = feet.y - anchor.y * tall, .width = aspect * tall, .height = tall };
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

// Grade the Construction plate in its texture draw. Screen coordinates keep the
// edge falloff around the operator as the plate crops on different displays.
const home_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\out highp vec2 uv;
    \\out vec2 screen;
    \\out float opacity;
    \\void main() {
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\    uv = vertexTexCoord;
    \\    screen = gl_Position.xy * vec2(0.5, -0.5) + 0.5;
    \\    opacity = vertexColor.a;
    \\}
;

const home_fs =
    \\#version 330
    \\in highp vec2 uv;
    \\in vec2 screen;
    \\in float opacity;
    \\uniform sampler2D texture0;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 source = texture(texture0, uv).rgb;
    \\    vec3 color = (source - 0.30) * 1.32 + 0.30;
    \\    vec2 edge = (screen - vec2(0.55, 0.47)) * vec2(1.4, 1.2);
    \\    float light = 0.61 + 0.22 * smoothstep(0.075, 0.27, screen.y);
    \\    light -= (0.21 + 0.25 * screen.x) * smoothstep(0.60, 0.85, screen.y) + 0.13 * dot(edge, edge);
    \\    color *= light;
    \\    vec2 cloud = (screen - vec2(0.62, 0.31)) * vec2(3.1, 6.0);
    \\    float haze = max(1.0 - dot(cloud, cloud), 0.0) * smoothstep(0.015, 0.075, source.r - source.g);
    \\    color += haze * 0.057;
    \\    finalColor = vec4(color, opacity);
    \\}
;

pub fn home(dst: rl.Rectangle, a: f32) void {
    const t = image(.home) orelse return;
    const tw: f32 = @floatFromInt(t.width);
    const th: f32 = @floatFromInt(t.height);
    const tint = theme.fade(rl.WHITE, a);
    if (home_shader == null) home_shader = gfx.mediumShader(home_vs, home_fs);
    rl.BeginShaderMode(home_shader.?);
    defer rl.EndShaderMode();

    // Raise the horizon while keeping the whole foreground covered on wide screens.
    const horizon = 0.68;
    const seam = 0.628;
    rl.DrawTexturePro(t, .{ .x = 0, .y = 0, .width = tw, .height = th * horizon }, .{ .x = dst.x, .y = dst.y, .width = dst.width, .height = dst.height * seam }, .{ .x = 0, .y = 0 }, 0, tint);
    rl.DrawTexturePro(t, .{ .x = 0, .y = th * horizon, .width = tw, .height = th * (1 - horizon) }, .{ .x = dst.x, .y = dst.y + dst.height * seam, .width = dst.width, .height = dst.height * (1 - seam) }, .{ .x = 0, .y = 0 }, 0, tint);
}

fn paint(dst: rl.Rectangle, tint: rl.Color, which: Source) void {
    const t = image(which) orelse return;
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(t.width), .height = @floatFromInt(t.height) };

    rl.DrawTexturePro(t, src, dst, .{ .x = 0, .y = 0 }, 0, tint);
}
