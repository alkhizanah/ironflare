const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");

const slot: c_int = 23;
const side = 512;
const target: c_uint = 0x8C1A;
const mips_slot: c_int = 40;
const mips_side = 512;
const mips_cells = 64;
const swell_slot: c_int = 18;
const swell_cells = side;
const swell_steps = 4;
const swell_side = swell_cells * swell_steps;

extern fn glActiveTexture(unit: c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;

var texture: c_uint = 0;
var mips: c_uint = 0;
var swell_table: c_uint = 0;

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

fn folded(i: usize) usize {
    const k = i % mips_cells;

    return if (k < mips_cells / 2) k else k + side - mips_cells;
}

fn corner(x: usize, y: usize) f32 {
    return @as(f32, @floatFromInt(level(folded(x), folded(y)))) / 255;
}

fn squeezed(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255 + 0.5);
}

fn makeMips() void {
    const pixels = std.heap.c_allocator.alloc([4]u8, mips_side * mips_side) catch return;
    defer std.heap.c_allocator.free(pixels);

    const per = mips_side / mips_cells;
    var ease: [per]f32 = undefined;
    var slope: [per]f32 = undefined;

    for (&ease, &slope, 0..) |*u, *du, i| {
        const f = @as(f32, @floatFromInt(i)) / per;

        u.* = f * f * f * (f * (f * 6 - 15) + 10);
        du.* = 30 * f * f * (f * (f - 2) + 1);
    }

    for (0..mips_cells) |cy| {
        for (0..mips_cells) |cx| {
            const a = corner(cx, cy);
            const b = corner(cx + 1, cy);
            const c = corner(cx, cy + 1);
            const e = a - b - c + corner(cx + 1, cy + 1);

            for (ease, slope, 0..) |v, dv, j| {
                const row = (cy * per + j) * mips_side + cx * per;

                for (ease, slope, pixels[row..][0..per]) |u, du, *out| {
                    out.* = .{
                        squeezed(a + (b - a) * u + (c - a) * v + e * u * v),
                        squeezed(du * (b - a + e * v) / 3.75 + 0.5),
                        squeezed(dv * (c - a + e * u) / 3.75 + 0.5),
                        255,
                    };
                }
            }
        }
    }

    glGenTextures(1, &mips);
    glActiveTexture(0x84C0 + mips_slot);
    glBindTexture(0x0DE1, mips);
    glTexImage2D(0x0DE1, 0, 0x8058, mips_side, mips_side, 0, 0x1908, 0x1401, pixels.ptr);
    glproc.generateMipmap(0x0DE1);

    for ([_][2]c_int{ .{ 0x2801, 0x2703 }, .{ 0x2800, 0x2601 }, .{ 0x2802, 0x2901 }, .{ 0x2803, 0x2901 } }) |pair| glTexParameteri(0x0DE1, @intCast(pair[0]), pair[1]);

    glActiveTexture(0x84C0);
}

fn cellValue(x: usize, y: usize) f32 {
    return @as(f32, @floatFromInt(level(x & (side - 1), y & (side - 1)))) / 255;
}

fn packed10(v: f32) u32 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 1023 + 0.5);
}

fn makeSwell() void {
    const pixels = std.heap.c_allocator.alloc(u32, swell_side * swell_side) catch return;
    defer std.heap.c_allocator.free(pixels);

    var ease: [swell_steps]f32 = undefined;
    var rate: [swell_steps]f32 = undefined;

    for (&ease, &rate, 0..) |*u, *du, i| {
        const f = @as(f32, @floatFromInt(i)) / swell_steps;

        u.* = f * f * f * (f * (f * 6 - 15) + 10);
        du.* = 30 * f * f * (f * (f - 2) + 1);
    }

    for (0..swell_cells) |cy| {
        for (0..swell_cells) |cx| {
            const a = cellValue(cx, cy);
            const b = cellValue(cx + 1, cy) - a;
            const c = cellValue(cx, cy + 1) - a;
            const e = cellValue(cx + 1, cy + 1) - a - b - c;

            for (ease, rate, 0..) |v, dv, j| {
                const row = pixels[(cy * swell_steps + j) * swell_side + cx * swell_steps ..][0..swell_steps];

                for (row, ease, rate) |*texel, u, du| {
                    texel.* = packed10(a + b * u + c * v + e * u * v) | packed10(du * (b + e * v) * 0.25 + 0.5) << 10 | packed10(dv * (c + e * u) * 0.25 + 0.5) << 20;
                }
            }
        }
    }

    glGenTextures(1, &swell_table);
    glActiveTexture(0x84C0 + swell_slot);
    glBindTexture(0x0DE1, swell_table);
    glTexImage2D(0x0DE1, 0, 0x8059, swell_side, swell_side, 0, 0x1908, 0x8368, pixels.ptr);
    glTexParameteri(0x0DE1, 0x2801, 0x2601);
    glTexParameteri(0x0DE1, 0x2800, 0x2601);
    glTexParameteri(0x0DE1, 0x2802, 0x2901);
    glTexParameteri(0x0DE1, 0x2803, 0x2901);
    glActiveTexture(0x84C0);
}

pub fn attach(sh: rl.Shader) void {
    if (assets.mobile) return;

    const near = rl.GetShaderLocation(sh, "swellMips");

    if (near >= 0) {
        if (mips == 0) makeMips();

        rl.SetShaderValue(sh, near, &mips_slot, rl.SHADER_UNIFORM_INT);
    }

    const table = rl.GetShaderLocation(sh, "swellLib");

    if (table >= 0) {
        if (swell_table == 0) makeSwell();

        rl.SetShaderValue(sh, table, &swell_slot, rl.SHADER_UNIFORM_INT);
    }

    const location = rl.GetShaderLocation(sh, "noiseLib");

    if (location < 0) return;
    if (texture == 0) make();

    rl.SetShaderValue(sh, location, &slot, rl.SHADER_UNIFORM_INT);
}
