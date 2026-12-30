const std = @import("std");
const rl = @import("raylib");

const side: usize = 1024;
const lens: f32 = 0.78;
const lip: f32 = 0.806;
const body: f32 = 0.945;
const rim: f32 = 0.985;
const max_sway: f32 = 0.022;

var texture: ?rl.Texture2D = null;
var sway_x: f32 = 0;
var sway_y: f32 = 0;
var last_yaw: f32 = 0;
var last_pitch: f32 = 0;
var seeded = false;

pub const Frame = struct {
    cx: f32,
    cy: f32,
    h: f32,
    u: f32,
    k: f32,
    yaw: f32,
    pitch: f32,
    speed: f32,
    steady: bool,
    time: f32,
    dt: f32,
};

fn smooth(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

fn grain(x: usize, y: usize) f32 {
    var n: u32 = @truncate(x * 73856093 ^ y * 19349663);

    n = (n ^ (n >> 13)) *% 1274126177;
    n ^= n >> 16;

    return @as(f32, @floatFromInt(n & 255)) / 255 - 0.5;
}

fn px(out: []u8, x: usize, y: usize) void {
    const half: f32 = @as(f32, side) / 2;
    const fx = (@as(f32, @floatFromInt(x)) + 0.5 - half) / half;
    const fy = (@as(f32, @floatFromInt(y)) + 0.5 - half) / half;
    const r = @sqrt(fx * fx + fy * fy);
    const light = std.math.clamp(-(fx + fy) * 0.7071 / @max(r, 0.001), -1, 1);
    const edge = 1.6 / half;
    const noise = grain(x, y);
    var c: [3]f32 = .{ 3, 4, 5 };
    var a: f32 = 255;

    if (r < lens + edge) {
        const dark = 0.5 * std.math.pow(f32, smooth(lens * 0.85, lens, r), 1.6);
        const tint = 0.0001;
        const total = tint + dark * (1 - tint);
        const open = 1 - smooth(lens - edge, lens + edge, r);
        const rgb: [3]f32 = .{ 70, 120, 110 };

        a = 255 * total * open + 255 * (1 - open);

        if (open > 0.999) {
            c = .{ rgb[0] * tint / total, rgb[1] * tint / total, rgb[2] * tint / total };
        } else {
            const mix = open;

            for (0..3) |i| c[i] = (rgb[i] * tint / total) * mix + 14 * (1 - mix);
        }
    } else if (r < lip) {
        const t = (r - lens) / (lip - lens);
        const l = 20 + 46 * (1 - t) + 14 * light * (1 - t);

        c = .{ l, l + 1, l + 2 };
    } else if (r < body) {
        const t = (r - lip) / (body - lip);
        const base = 13 + 9 * (1 - smooth(0, 0.5, t)) + 5 * light * (1 - t) + 3 * smooth(0.5, 1, t) * light;
        const groove = 3 * @exp(-std.math.pow(f32, (t - 0.5) * 9, 2));
        const l = base - groove + noise * 2.4;

        c = .{ l, l + 0.6, l + 1.4 };
    } else if (r < rim) {
        const t = (r - body) / (rim - body);
        const l = (11 + 26 * (1 - t) * (0.55 + 0.45 * light)) * (1 - smooth(0.5, 1, t));

        c = .{ l + 3, l + 3.5, l + 4.5 };
    }

    out[0] = @intFromFloat(std.math.clamp(c[0], 0, 255));
    out[1] = @intFromFloat(std.math.clamp(c[1], 0, 255));
    out[2] = @intFromFloat(std.math.clamp(c[2], 0, 255));
    out[3] = @intFromFloat(std.math.clamp(a, 0, 255));
}

fn build() ?rl.Texture2D {
    const pixels = std.heap.c_allocator.alloc(u8, side * side * 4) catch return null;

    defer std.heap.c_allocator.free(pixels);

    for (0..side) |y| {
        for (0..side) |x| px(pixels[(y * side + x) * 4 ..][0..4], x, y);
    }

    const image: rl.Image = .{ .data = pixels.ptr, .width = side, .height = side, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const t = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);

    return t;
}

fn wrap(a: f32) f32 {
    return a - std.math.tau * @round(a / std.math.tau);
}

fn step(f: Frame) void {
    if (!seeded) {
        last_yaw = f.yaw;
        last_pitch = f.pitch;
        seeded = true;
    }

    const dyaw = wrap(f.yaw - last_yaw);
    const dpitch = f.pitch - last_pitch;

    last_yaw = f.yaw;
    last_pitch = f.pitch;

    const keep = @exp(-f.dt * 7);

    sway_x = std.math.clamp(sway_x * keep + std.math.clamp(dyaw * 0.9, -0.012, 0.012), -max_sway, max_sway);
    sway_y = std.math.clamp(sway_y * keep + std.math.clamp(-dpitch * 0.9, -0.012, 0.012), -max_sway, max_sway);
}

pub fn offset(f: Frame) rl.Vector2 {
    step(f);

    const calm: f32 = if (f.steady) 0.25 else 1;
    const bob = std.math.clamp(f.speed / 6, 0, 1);
    const dx = (@sin(f.time * 1.1) * 0.0016 + @sin(f.time * 9.0) * 0.003 * bob) * calm;
    const dy = (@cos(f.time * 0.8) * 0.002 + @sin(f.time * 18.0) * 0.0035 * bob) * calm;

    return .{ .x = (sway_x + dx) * f.h, .y = (sway_y + dy) * f.h };
}

pub fn lensRadius(h: f32) f32 {
    return lens * h / 2;
}

pub fn housing(f: Frame, off: rl.Vector2) void {
    if (texture == null) texture = build();

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const s = f.h;
    const x = f.cx - s / 2 + off.x;
    const y = f.cy - s / 2 + off.y;
    const black = rl.Color{ .r = 3, .g = 4, .b = 5, .a = @intFromFloat(255 * f.k) };

    if (texture) |t| {
        const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = side, .height = side };
        const dst: rl.Rectangle = .{ .x = x, .y = y, .width = s, .height = s };
        const tint = rl.Color{ .r = 255, .g = 255, .b = 255, .a = black.a };

        rl.DrawTexturePro(t, src, dst, .{ .x = 0, .y = 0 }, 0, tint);
    }

    rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = x + 1, .height = f.h }, black);
    rl.DrawRectangleRec(.{ .x = x + s - 1, .y = 0, .width = w - x - s + 1, .height = f.h }, black);
    rl.DrawRectangleRec(.{ .x = x, .y = 0, .width = s, .height = @max(0, y + 1) }, black);
    rl.DrawRectangleRec(.{ .x = x, .y = y + s - 1, .width = s, .height = @max(0, f.h - y - s + 1) }, black);
}
