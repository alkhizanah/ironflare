const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");

const slot: c_int = 31;
const side = 1024;
const cells = 64;

extern fn glActiveTexture(unit: c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;

var texture: c_uint = 0;

fn chance(x: u32, y: u32) f32 {
    var k = x *% 374761393 +% y *% 668265263;
    k = (k ^ (k >> 13)) *% 1274126177;

    return @as(f32, @floatFromInt((k ^ (k >> 16)) & 1023)) / 1023;
}

fn ease(t: f32) f32 {
    return t * t * (3 - 2 * t);
}

fn drift(x: f32, y: f32, period: u32, shift: u32) f32 {
    const ix: u32 = @intFromFloat(@floor(x));
    const iy: u32 = @intFromFloat(@floor(y));
    const u = ease(x - @floor(x));
    const v = ease(y - @floor(y));
    const x0 = (ix + shift) % period;
    const x1 = (ix + shift + 1) % period;
    const y0 = (iy + shift) % period;
    const y1 = (iy + shift + 1) % period;
    const top = chance(x0, y0) * (1 - u) + chance(x1, y0) * u;
    const low = chance(x0, y1) * (1 - u) + chance(x1, y1) * u;

    return top * (1 - v) + low * v;
}

fn make() void {
    const pixels = std.heap.c_allocator.alloc(u8, side * side) catch return;
    defer std.heap.c_allocator.free(pixels);

    for (0..side) |j| {
        for (0..side) |i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) * cells / side;
            const y = (@as(f32, @floatFromInt(j)) + 0.5) * cells / side;
            const leaves = drift(x, y, cells, 0) * 0.5 + drift(x * 3, y * 3, cells * 3, 9) * 0.5;
            const open = ease(std.math.clamp((leaves - 0.46) / 0.22, 0, 1));

            pixels[j * side + i] = @intFromFloat(open * 255 + 0.5);
        }
    }

    texture = rlgl.rlLoadTexture(pixels.ptr, side, side, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE, 1);

    var levels: c_int = 1;
    rlgl.rlGenTextureMipmaps(texture, side, side, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE, &levels);
    glActiveTexture(0x84C0 + slot);
    glBindTexture(0x0DE1, texture);

    for ([_][2]c_int{ .{ 0x2801, 0x2703 }, .{ 0x2800, 0x2601 }, .{ 0x2802, 0x2901 }, .{ 0x2803, 0x2901 } }) |pair| glTexParameteri(0x0DE1, @intCast(pair[0]), pair[1]);

    glproc.surfaceAnisotropy(0x0DE1);
    glActiveTexture(0x84C0);
}

pub fn attach(sh: rl.Shader) void {
    if (assets.mobile) return;

    const location = rl.GetShaderLocation(sh, "leafGaps");

    if (location < 0) return;
    if (texture == 0) make();

    rl.SetShaderValue(sh, location, &slot, rl.SHADER_UNIFORM_INT);
}
