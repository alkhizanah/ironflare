const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const fx = @import("fx.zig");

const math = shared.math;
const Vec3 = math.Vec3;

const wide = 128;
const tall = 256;

pub const Side = struct { left: Vec3, right: Vec3, along: f32, alpha: f32 };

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
        const bend = 0.05 * @sin(v * std.math.tau * 2 + u * 5) + 0.03 * @sin(v * std.math.tau * 5 - u * 9);
        const coarse = 1 - soft(0.02, 0.5, cells(u + bend * 1.6, v + bend * 0.5, 9, 18, 1));
        const fine = 1 - soft(0, 0.55, cells(u - bend * 1.3, v, 21, 42, 2));
        const patch = soft(0.3, 0.75, 0.5 + 0.28 * @sin(v * std.math.tau * 3 + u * 11) + 0.24 * @sin(v * std.math.tau * 7 - u * 17 + 2));
        const off = @abs(u * 2 - 1);
        const edge = 1 - soft(0.62 + 0.3 * patch * fine, 1, off);
        const churn = soft(0.95, 0.1, off) * (0.45 + 0.55 * patch);
        const holes = 0.35 + 0.65 * soft(0.2, 0.62, 0.5 + 0.3 * @sin(v * std.math.tau * 5 + u * 7 + 3 * bend) + 0.26 * @sin(v * std.math.tau * 9 - u * 13));
        const a = edge * holes * math.clamp01(coarse * (0.4 + 0.5 * fine) + churn * (0.4 + 0.55 * fine));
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

fn corner(p: Vec3, u: f32, s: Side) void {
    rlgl.rlColor4ub(tone[0], tone[1], tone[2], @intFromFloat(255 * math.clamp01(s.alpha)));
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
