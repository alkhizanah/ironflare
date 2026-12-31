const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const fx = @import("fx.zig");
const assets = @import("assets.zig");

const math = shared.math;
const Vec3 = math.Vec3;

const wide = if (assets.mobile) 128 else 256;
const tall = wide * 2;

pub const Side = struct { left: Vec3, right: Vec3, along: f32, alpha: f32, tint: ?[3]u8 = null };

var texture: ?rl.Texture2D = null;
var tone: [3]u8 = .{ 255, 255, 255 };

fn dice(x: i32, y: i32, seed: u32) f32 {
    var h = @as(u32, @bitCast(x)) *% 374761393 +% @as(u32, @bitCast(y)) *% 668265263 +% seed *% 2246822519;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535;
}

fn cells(u: f32, v: f32, across: i32, down: i32, seed: u32) f32 {
    const x = u * @as(f32, @floatFromInt(across));
    const y = v * @as(f32, @floatFromInt(down));
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    var a: f32 = 9;
    var b: f32 = 9;

    for ([_]i32{ -1, 0, 1 }) |dy| {
        for ([_]i32{ -1, 0, 1 }) |dx| {
            const cx = @mod(ix + dx, across);
            const cy = @mod(iy + dy, down);
            const px = @as(f32, @floatFromInt(ix + dx)) + 0.12 + 0.76 * dice(cx, cy, seed);
            const py = @as(f32, @floatFromInt(iy + dy)) + 0.12 + 0.76 * dice(cx, cy, seed + 7);
            const d = std.math.hypot(px - x, py - y);

            if (d < a) {
                b = a;
                a = d;
            } else b = @min(b, d);
        }
    }

    return b - a;
}

fn noise(u: f32, v: f32, across: i32, down: i32, seed: u32) f32 {
    const x = u * @as(f32, @floatFromInt(across));
    const y = v * @as(f32, @floatFromInt(down));
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    const kx = soft(0, 1, x - @floor(x));
    const ky = soft(0, 1, y - @floor(y));
    const left = @mod(ix, across);
    const right = @mod(ix + 1, across);
    const low = @mod(iy, down);
    const high = @mod(iy + 1, down);
    const a = dice(left, low, seed) * (1 - kx) + dice(right, low, seed) * kx;
    const b = dice(left, high, seed) * (1 - kx) + dice(right, high, seed) * kx;

    return a * (1 - ky) + b * ky - 0.5;
}

fn soft(from: f32, to: f32, v: f32) f32 {
    const k = math.clamp01((v - from) / (to - from));

    return k * k * (3 - 2 * k);
}

pub fn load() void {
    if (texture != null) return;

    var pixels: [wide * tall]rl.Color = undefined;

    for (&pixels, 0..) |*p, i| {
        const u = (@as(f32, @floatFromInt(i % wide)) + 0.5) / wide;
        const v = (@as(f32, @floatFromInt(i / wide)) + 0.5) / tall;
        const x = u + noise(u, v, 5, 10, 11) * 0.22 + noise(u, v, 13, 26, 12) * 0.09 + noise(u, v, 31, 62, 14) * 0.03;
        const y = v + noise(u, v, 5, 10, 15) * 0.12 + noise(u, v, 13, 26, 16) * 0.05 + noise(u, v, 31, 62, 17) * 0.016;
        const coarse = 1 - soft(0, 0.42, cells(x, y, 8, 14, 1));
        const fine = 1 - soft(0, 0.5, cells(u - (x - u) * 0.8, y, 19, 36, 2));
        const grain = 1 - soft(0, 0.6, cells(u + y - v, v - (x - u) * 0.4, 43, 84, 3));
        const patch = soft(0.32, 0.68, 0.5 + noise(x, y, 4, 9, 21) * 0.6 + noise(u, v, 11, 24, 22) * 0.4);
        const off = @abs(u * 2 - 1);
        const edge = 1 - soft(0.5 + 0.4 * patch * fine + 0.1 * grain, 1, off);
        const churn = soft(1, 0.15, off) * (0.25 + 0.75 * patch);
        const lace = coarse * (0.25 + 0.45 * fine + 0.3 * grain) * (0.35 + 0.65 * patch);
        const a = edge * math.clamp01(1.15 * (lace + churn * (0.3 + 0.4 * fine + 0.3 * grain) * (0.55 + 0.45 * grain)));
        const shade: u8 = @intFromFloat(218 + 37 * math.clamp01(fine * 0.6 + coarse * 0.5));

        p.* = .{ .r = shade, .g = shade, .b = 255, .a = @intFromFloat(255 * a) };
    }

    const image: rl.Image = .{ .data = &pixels, .width = wide, .height = tall, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    var made = rl.LoadTextureFromImage(image);

    rl.GenTextureMipmaps(&made);
    rl.SetTextureFilter(made, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(made, rl.TEXTURE_WRAP_REPEAT);
    texture = made;
}

pub fn unload() void {
    if (texture) |t| rl.UnloadTexture(t);

    texture = null;
}

pub fn begin() bool {
    const t = texture orelse return false;
    const c = fx.inAir(.{ 255, 255, 255 });

    for (&tone, c) |*o, v| o.* = @intFromFloat(std.math.clamp(v, 0, 255));

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlSetTexture(t.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    return true;
}

pub fn end() void {
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    gfx.draw_calls += 1;
}

pub fn reflected(blue: f32) [3]u8 {
    return .{
        @intFromFloat(@as(f32, @floatFromInt(tone[0])) * (1 - 0.76 * blue)),
        @intFromFloat(@as(f32, @floatFromInt(tone[1])) * (1 - 0.26 * blue)),
        tone[2],
    };
}

fn corner(p: Vec3, u: f32, s: Side) void {
    const rgb = s.tint orelse tone;
    rlgl.rlColor4ub(rgb[0], rgb[1], rgb[2], @intFromFloat(255 * math.clamp01(s.alpha)));
    rlgl.rlTexCoord2f(u, s.along);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

pub fn strip(a: Side, b: Side) void {
    if (a.alpha < 0.01 and b.alpha < 0.01) return;

    corner(a.left, 0, a);
    corner(a.right, 1, a);
    corner(b.right, 1, b);
    corner(b.left, 0, b);
    gfx.draw_tris += 2;
}
