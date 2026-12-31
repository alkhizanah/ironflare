const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");

const slot: c_int = 23;
const side = 512;
const target: c_uint = 0x8C1A;

extern fn glActiveTexture(unit: c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;

var texture: c_uint = 0;

fn seed(x: i32, y: i32) u32 {
    var k = @as(u32, @bitCast(x)) *% 374761393 +% @as(u32, @bitCast(y)) *% 668265263;
    k = (k ^ (k >> 13)) *% 1274126177;

    return k ^ (k >> 16);
}

fn signed(i: usize) i32 {
    const v: i32 = @intCast(i & (side - 1));

    return if (v < side / 2) v else v - side;
}

fn level(x: usize, y: usize) u8 {
    const h = seed(signed(x), signed(y)) & 1023;

    return @intCast((h * 255 + 511) / 1023);
}

fn make() void {
    const pixels = std.heap.c_allocator.alloc([4]u8, side * side * 2) catch return;
    defer std.heap.c_allocator.free(pixels);

    for (0..side) |y| {
        for (0..side) |x| {
            pixels[y * side + x] = .{ level(x, y), level(x + 1, y), level(x, y + 1), level(x + 1, y + 1) };
            pixels[(side + y) * side + x] = @bitCast(std.mem.nativeToLittle(u32, seed(signed(x), signed(y))));
        }
    }

    glGenTextures(1, &texture);
    glActiveTexture(0x84C0 + slot);
    glBindTexture(target, texture);
    glproc.texImage3D(target, 0, 0x8058, side, side, 2, 0, 0x1908, 0x1401, pixels.ptr);
    glTexParameteri(target, 0x2801, 0x2600);
    glTexParameteri(target, 0x2800, 0x2600);
    glTexParameteri(target, 0x2802, 0x2901);
    glTexParameteri(target, 0x2803, 0x2901);
    glActiveTexture(0x84C0);
}

pub fn attach(sh: rl.Shader) void {
    if (assets.mobile) return;

    const location = rl.GetShaderLocation(sh, "noiseLib");

    if (location < 0) return;
    if (texture == 0) make();

    rl.SetShaderValue(sh, location, &slot, rl.SHADER_UNIFORM_INT);
}
