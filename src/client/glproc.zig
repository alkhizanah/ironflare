const builtin = @import("builtin");

const windows = builtin.os.tag == .windows;

fn proc(comptime name: []const u8, comptime T: type) *const T {
    if (windows) return @extern(*const *const T, .{ .name = "glad_" ++ name }).*;

    return @extern(*const T, .{ .name = name });
}

var max_anisotropy: ?c_int = null;

fn queryAnisotropy() c_int {
    const get = proc("glGetIntegerv", fn (c_uint, *c_int) callconv(.c) void);
    const ext = proc("glGetStringi", fn (c_uint, c_uint) callconv(.c) ?[*:0]const u8);
    const mem = @import("std").mem;
    var count: c_int = 0;
    get(0x821d, &count);
    for (0..@intCast(@max(count, 0))) |i| {
        const name = mem.span(ext(0x1f03, @intCast(i)) orelse continue);
        if (mem.eql(u8, name, "GL_EXT_texture_filter_anisotropic") or mem.eql(u8, name, "GL_ARB_texture_filter_anisotropic")) {
            var limit: c_int = 1;
            get(0x84ff, &limit);
            return @min(16, limit);
        }
    }
    return 1;
}

pub fn surfaceAnisotropy(target: c_uint) void {
    if (builtin.abi.isAndroid()) return;
    if (max_anisotropy == null) max_anisotropy = queryAnisotropy();
    if (max_anisotropy.? > 1) proc("glTexParameteri", fn (c_uint, c_uint, c_int) callconv(.c) void)(target, 0x84fe, max_anisotropy.?);
}

pub fn lightAnisotropy(target: c_uint) void {
    if (builtin.abi.isAndroid()) return;
    if (max_anisotropy == null) max_anisotropy = queryAnisotropy();
    if (max_anisotropy.? > 1) proc("glTexParameteri", fn (c_uint, c_uint, c_int) callconv(.c) void)(target, 0x84fe, 2);
}

var plain_sampler: c_uint = 0;

pub fn plainSampling(on: bool) void {
    if (builtin.abi.isAndroid()) return;

    if (on and plain_sampler == 0) {
        proc("glGenSamplers", fn (c_int, *c_uint) callconv(.c) void)(1, &plain_sampler);

        for ([_][2]c_int{ .{ 0x2801, 0x2703 }, .{ 0x2800, 0x2601 }, .{ 0x2802, 0x2901 }, .{ 0x2803, 0x2901 } }) |pair| {
            proc("glSamplerParameteri", fn (c_uint, c_uint, c_int) callconv(.c) void)(plain_sampler, @intCast(pair[0]), pair[1]);
        }
    }

    proc("glBindSampler", fn (c_uint, c_uint) callconv(.c) void)(0, if (on) plain_sampler else 0);
}

pub const MipQuery = enum { extension, core, estimate };
var mip_query: ?MipQuery = null;

pub fn mipQuery() MipQuery {
    if (mip_query) |known| return known;
    const get = proc("glGetIntegerv", fn (c_uint, *c_int) callconv(.c) void);
    const ext = proc("glGetStringi", fn (c_uint, c_uint) callconv(.c) ?[*:0]const u8);
    const mem = @import("std").mem;
    var count: c_int = 0;
    get(0x821d, &count);
    for (0..@intCast(@max(count, 0))) |i| {
        const name = mem.span(ext(0x1f03, @intCast(i)) orelse continue);
        if (mem.eql(u8, name, "GL_ARB_texture_query_lod")) {
            mip_query = .extension;
            return .extension;
        }
    }
    var major: c_int = 0;
    get(0x821b, &major);
    mip_query = if (major >= 4) .core else .estimate;
    return mip_query.?;
}

pub fn genQueries(n: c_int, ids: [*]c_uint) void {
    proc("glGenQueries", fn (c_int, [*]c_uint) callconv(.c) void)(n, ids);
}

pub fn deleteQueries(n: c_int, ids: [*]const c_uint) void {
    proc("glDeleteQueries", fn (c_int, [*]const c_uint) callconv(.c) void)(n, ids);
}

pub fn beginQuery(target: c_uint, id: c_uint) void {
    proc("glBeginQuery", fn (c_uint, c_uint) callconv(.c) void)(target, id);
}

pub fn endQuery(target: c_uint) void {
    proc("glEndQuery", fn (c_uint) callconv(.c) void)(target);
}

pub fn beginConditionalRender(id: c_uint) void {
    proc("glBeginConditionalRender", fn (c_uint, c_uint) callconv(.c) void)(id, 0x8E13);
}

pub fn endConditionalRender() void {
    proc("glEndConditionalRender", fn () callconv(.c) void)();
}

pub fn getQueryObjectuiv(id: c_uint, pname: c_uint, out: *c_uint) void {
    proc("glGetQueryObjectuiv", fn (c_uint, c_uint, *c_uint) callconv(.c) void)(id, pname, out);
}

pub fn depthLean(lean: f32) void {
    const switchTo = if (lean != 0) proc("glEnable", fn (c_uint) callconv(.c) void) else proc("glDisable", fn (c_uint) callconv(.c) void);

    switchTo(0x8037);
    proc("glPolygonOffset", fn (f32, f32) callconv(.c) void)(lean * 0.1, lean * 16);
}

pub fn blendShare(share: ?f32) void {
    if (share) |a| proc("glBlendColor", fn (f32, f32, f32, f32) callconv(.c) void)(a, a, a, a);

    proc("glBlendFunc", fn (c_uint, c_uint) callconv(.c) void)(if (share != null) 0x8003 else 0x0302, if (share != null) 0x8004 else 0x0303);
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

pub fn compressedTexImage3D(target: c_uint, level: c_int, format: c_uint, w: c_int, h: c_int, d: c_int, size: c_int, data: ?*const anyopaque) void {
    proc("glCompressedTexImage3D", fn (c_uint, c_int, c_uint, c_int, c_int, c_int, c_int, c_int, ?*const anyopaque) callconv(.c) void)(target, level, format, w, h, d, 0, size, data);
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

extern fn dlopen(name: [*:0]const u8, flags: c_int) ?*anyopaque;
extern fn dlsym(handle: ?*anyopaque, name: [*:0]const u8) ?*const anyopaque;

const orphan = struct {
    const max = 128;

    var lib: ?*anyopaque = null;
    var ids: [max]c_uint = @splat(0);
    var sizes: [max]isize = @splat(0);
    var count: usize = 0;
    var array_bound: c_uint = 0;

    fn real(comptime name: [:0]const u8, comptime F: type) *const F {
        const slot = struct {
            const symbol = name;
            var ptr: ?*const F = null;
        };

        if (slot.ptr) |p| return p;

        if (lib == null) lib = dlopen("libGLESv3.so", 2);

        slot.ptr = @ptrCast(@alignCast(dlsym(lib, slot.symbol) orelse @panic(name)));

        return slot.ptr.?;
    }

    fn sizeOf(id: c_uint) isize {
        for (ids[0..count], sizes[0..count]) |known, size| {
            if (known == id) return size;
        }

        return 0;
    }

    fn bindBuffer(target: c_uint, id: c_uint) callconv(.c) void {
        if (target == 0x8892) array_bound = id;

        real("glBindBuffer", fn (c_uint, c_uint) callconv(.c) void)(target, id);
    }

    fn bufferSubData(target: c_uint, offset: isize, size: isize, data: ?*const anyopaque) callconv(.c) void {
        if (target == 0x8892 and offset == 0 and array_bound != 0 and count > 0) {
            const full = sizeOf(array_bound);

            if (full >= size and full > 0) real("glBufferData", fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void)(target, full, null, 0x88E8);
        }

        real("glBufferSubData", fn (c_uint, isize, isize, ?*const anyopaque) callconv(.c) void)(target, offset, size, data);
    }
};

pub fn orphanOnUpload(id: c_uint, size: isize) void {
    if (orphan.count == orphan.max or id == 0) return;

    orphan.ids[orphan.count] = id;
    orphan.sizes[orphan.count] = size;
    orphan.count += 1;
}

comptime {
    if (builtin.abi.isAndroid()) {
        @export(&orphan.bindBuffer, .{ .name = "glBindBuffer", .visibility = .hidden });
        @export(&orphan.bufferSubData, .{ .name = "glBufferSubData", .visibility = .hidden });
    }
}
