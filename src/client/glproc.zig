const builtin = @import("builtin");

const windows = builtin.os.tag == .windows;

fn proc(comptime name: []const u8, comptime T: type) *const T {
    if (windows) return @extern(*const *const T, .{ .name = "glad_" ++ name }).*;

    return @extern(*const T, .{ .name = name });
}

pub fn genQueries(n: c_int, ids: [*]c_uint) void {
    proc("glGenQueries", fn (c_int, [*]c_uint) callconv(.c) void)(n, ids);
}

pub fn beginQuery(target: c_uint, id: c_uint) void {
    proc("glBeginQuery", fn (c_uint, c_uint) callconv(.c) void)(target, id);
}

pub fn endQuery(target: c_uint) void {
    proc("glEndQuery", fn (c_uint) callconv(.c) void)(target);
}

pub fn getQueryObjectuiv(id: c_uint, pname: c_uint, out: *c_uint) void {
    proc("glGetQueryObjectuiv", fn (c_uint, c_uint, *c_uint) callconv(.c) void)(id, pname, out);
}

pub fn bindBuffer(target: c_uint, id: c_uint) void {
    proc("glBindBuffer", fn (c_uint, c_uint) callconv(.c) void)(target, id);
}

pub fn bufferData(target: c_uint, size: isize, data: ?*const anyopaque, usage: c_uint) void {
    proc("glBufferData", fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void)(target, size, data, usage);
}

pub fn texImage3D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, d: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) void {
    proc("glTexImage3D", fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, ?*const anyopaque) callconv(.c) void)(target, level, internal, w, h, d, border, format, kind, data);
}

pub fn texSubImage3D(target: c_uint, level: c_int, x: c_int, y: c_int, z: c_int, width: c_int, height: c_int, depth: c_int, format: c_uint, pixel_type: c_uint, pixels: *const anyopaque) void {
    proc("glTexSubImage3D", fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, *const anyopaque) callconv(.c) void)(target, level, x, y, z, width, height, depth, format, pixel_type, pixels);
}

pub fn texStorage3D(target: c_uint, levels: c_int, internal: c_uint, w: c_int, h: c_int, d: c_int) void {
    proc("glTexStorage3D", fn (c_uint, c_int, c_uint, c_int, c_int, c_int) callconv(.c) void)(target, levels, internal, w, h, d);
}

pub fn compressedTexSubImage3D(target: c_uint, level: c_int, layer: c_int, w: c_int, h: c_int, d: c_int, format: c_uint, size: c_int, data: ?*const anyopaque) void {
    proc("glCompressedTexSubImage3D", fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_int, ?*const anyopaque) callconv(.c) void)(target, level, 0, 0, layer, w, h, d, format, size, data);
}

pub fn generateMipmap(target: c_uint) void {
    proc("glGenerateMipmap", fn (c_uint) callconv(.c) void)(target);
}

pub fn genSamplers(n: c_int, ids: [*]c_uint) void {
    proc("glGenSamplers", fn (c_int, [*]c_uint) callconv(.c) void)(n, ids);
}

pub fn bindSampler(unit: c_uint, id: c_uint) void {
    proc("glBindSampler", fn (c_uint, c_uint) callconv(.c) void)(unit, id);
}

pub fn samplerParameteri(id: c_uint, name: c_uint, value: c_int) void {
    proc("glSamplerParameteri", fn (c_uint, c_uint, c_int) callconv(.c) void)(id, name, value);
}

pub fn depthRange(near: f32, far: f32) void {
    if (builtin.abi.isAndroid()) return proc("glDepthRangef", fn (f32, f32) callconv(.c) void)(near, far);

    proc("glDepthRange", fn (f64, f64) callconv(.c) void)(near, far);
}
