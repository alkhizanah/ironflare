const std = @import("std");
const builtin = @import("builtin");
const info = @import("build_info");
const assets = @import("assets.zig");
const jobs = @import("jobs.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");

pub const mobile = builtin.abi.isAndroid();

fn proc(comptime name: []const u8, comptime T: type) *const T {
    if (builtin.os.tag == .windows) return @extern(*const *const T, .{ .name = "glad_" ++ name }).*;

    return @extern(*const T, .{ .name = name });
}

fn call(comptime name: []const u8, args: anytype, comptime T: type) @typeInfo(T).@"fn".return_type.? {
    return @call(.auto, proc(name, T), args);
}

pub const Id = c_uint;

pub fn rest() void {
    if (assets.tick) |tick| tick();
}

const naps = if (builtin.os.tag == .windows) struct {
    extern "kernel32" fn Sleep(ms: u32) callconv(.winapi) void;

    fn short() void {
        Sleep(1);
    }
} else struct {
    extern "c" fn usleep(us: c_uint) c_int;

    fn short() void {
        _ = usleep(500);
    }
};

pub fn aside(context: anytype, comptime task: fn (@TypeOf(context)) void) void {
    const Side = struct {
        done: std.atomic.Value(bool) = .init(false),
        context: @TypeOf(context),

        fn run(s: *@This()) void {
            jobs.background();
            task(s.context);
            s.done.store(true, .release);
        }
    };
    var side = Side{ .context = context };

    if (!info.threads or !jobs.enabled) return task(context);

    const thread = std.Thread.spawn(.{}, Side.run, .{&side}) catch return task(context);

    while (!side.done.load(.acquire)) {
        rest();
        naps.short();
    }

    thread.join();
}

pub fn genTexture() Id {
    var id: Id = 0;

    call("glGenTextures", .{ 1, &id }, fn (c_int, *Id) callconv(.c) void);

    return id;
}

pub fn dropTexture(id: *Id) void {
    if (id.* != 0) call("glDeleteTextures", .{ 1, id }, fn (c_int, *const Id) callconv(.c) void);

    id.* = 0;
}

pub fn bind(slot: c_uint, target: c_uint, id: Id) void {
    call("glActiveTexture", .{0x84c0 + slot}, fn (c_uint) callconv(.c) void);
    call("glBindTexture", .{ target, id }, fn (c_uint, Id) callconv(.c) void);
}

pub fn param(target: c_uint, key: c_uint, value: c_int) void {
    call("glTexParameteri", .{ target, key, value }, fn (c_uint, c_uint, c_int) callconv(.c) void);
}

pub fn image2(target: c_uint, internal: c_int, w: c_int, h: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) void {
    call("glPixelStorei", .{ 0x0cf5, 1 }, fn (c_uint, c_int) callconv(.c) void);
    call("glTexImage2D", .{ target, 0, internal, w, h, 0, format, kind, data }, fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, ?*const anyopaque) callconv(.c) void);
}

pub fn image3(internal: c_int, w: c_int, h: c_int, d: c_int, format: c_uint, data: ?*const anyopaque) void {
    call("glPixelStorei", .{ 0x0cf5, 1 }, fn (c_uint, c_int) callconv(.c) void);
    call("glTexImage3D", .{ volume, 0, internal, w, h, d, 0, format, 0x1401, data }, fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, ?*const anyopaque) callconv(.c) void);
}

pub fn volumeLevel(level: c_int, internal: c_int, w: c_int, h: c_int, d: c_int, format: c_uint, data: ?*const anyopaque) void {
    call("glPixelStorei", .{ 0x0cf5, 1 }, fn (c_uint, c_int) callconv(.c) void);
    call("glTexImage3D", .{ volume, level, internal, w, h, d, 0, format, 0x1401, data }, fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, ?*const anyopaque) callconv(.c) void);
}

pub fn slab3(w: c_int, h: c_int, from: c_int, d: c_int, format: c_uint, data: *const anyopaque) void {
    call("glPixelStorei", .{ 0x0cf5, 1 }, fn (c_uint, c_int) callconv(.c) void);
    call("glTexSubImage3D", .{ volume, 0, 0, 0, from, w, h, d, format, 0x1401, data }, fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, *const anyopaque) callconv(.c) void);
}

pub fn mipmaps(target: c_uint) void {
    call("glGenerateMipmap", .{target}, fn (c_uint) callconv(.c) void);
}

pub fn imageStack(internal: c_int, w: c_int, h: c_int, d: c_int, format: c_uint, data: ?*const anyopaque) void {
    call("glPixelStorei", .{ 0x0cf5, 1 }, fn (c_uint, c_int) callconv(.c) void);
    call("glTexImage3D", .{ stack, 0, internal, w, h, d, 0, format, 0x1401, data }, fn (c_uint, c_int, c_int, c_int, c_int, c_int, c_int, c_uint, c_uint, ?*const anyopaque) callconv(.c) void);
}

pub const flat: c_uint = 0x0de1;
pub const stack: c_uint = 0x8c1a;
pub const volume: c_uint = 0x806f;
pub const byte: c_uint = 0x1401;
pub const red: c_uint = 0x1903;
pub const rg: c_uint = 0x8227;
pub const rgba: c_uint = 0x1908;
pub const r8: c_int = 0x8229;
pub const rg8: c_int = 0x822b;
pub const rgba8: c_int = 0x8058;
pub const rgb10_a2: c_int = 0x8059;
pub const packed_ten: c_uint = 0x8368;

pub fn filter(target: c_uint, mips: bool, repeat: bool) void {
    const edge: c_int = if (repeat) 0x2901 else 0x812f;

    param(target, 0x2801, if (mips) 0x2703 else 0x2601);
    param(target, 0x2800, 0x2601);
    param(target, 0x2802, edge);
    param(target, 0x2803, edge);

    if (target == volume) param(target, 0x8072, if (repeat) 0x2901 else 0x812f);
}

pub fn getInt(key: c_uint) c_int {
    var out: [4]c_int = @splat(0);

    call("glGetIntegerv", .{ key, &out }, fn (c_uint, [*]c_int) callconv(.c) void);

    return out[0];
}

pub fn viewportNow() [4]c_int {
    var out: [4]c_int = @splat(0);

    call("glGetIntegerv", .{ 0x0ba2, &out }, fn (c_uint, [*]c_int) callconv(.c) void);

    return out;
}

pub fn viewport(v: [4]c_int) void {
    call("glViewport", .{ v[0], v[1], v[2], v[3] }, fn (c_int, c_int, c_int, c_int) callconv(.c) void);
}

pub fn frameNow() Id {
    return @intCast(getInt(0x8ca6));
}

pub fn frame(id: Id) void {
    call("glBindFramebuffer", .{ 0x8d40, id }, fn (c_uint, Id) callconv(.c) void);
}

pub fn dropFrame(id: *Id) void {
    if (id.* != 0) call("glDeleteFramebuffers", .{ 1, id }, fn (c_int, *const Id) callconv(.c) void);

    id.* = 0;
}

pub fn frameOf(textures: []const Id) Id {
    var id: Id = 0;
    const slots = [_]c_uint{ 0x8ce0, 0x8ce1 };

    call("glGenFramebuffers", .{ 1, &id }, fn (c_int, *Id) callconv(.c) void);
    frame(id);

    for (textures, 0..) |t, i| call("glFramebufferTexture2D", .{ 0x8d40, slots[i], flat, t, 0 }, fn (c_uint, c_uint, c_uint, Id, c_int) callconv(.c) void);

    call("glDrawBuffers", .{ @as(c_int, @intCast(textures.len)), &slots }, fn (c_int, [*]const c_uint) callconv(.c) void);

    return id;
}

pub fn frameReady() bool {
    return call("glCheckFramebufferStatus", .{0x8d40}, fn (c_uint) callconv(.c) c_uint) == 0x8cd5;
}

pub fn dropColor(n: c_int) void {
    const slots = [_]c_uint{ 0x8ce0, 0x8ce1 };

    if (mobile) call("glInvalidateFramebuffer", .{ 0x8d40, n, &slots }, fn (c_uint, c_int, [*]const c_uint) callconv(.c) void);
}

pub fn enable(cap: c_uint, on: bool) void {
    if (on) call("glEnable", .{cap}, fn (c_uint) callconv(.c) void) else call("glDisable", .{cap}, fn (c_uint) callconv(.c) void);
}

pub fn enabled(cap: c_uint) bool {
    return call("glIsEnabled", .{cap}, fn (c_uint) callconv(.c) u8) != 0;
}

pub fn depthWrites(on: bool) void {
    call("glDepthMask", .{@intFromBool(on)}, fn (u8) callconv(.c) void);
}

pub fn depthTest(func: c_uint) void {
    call("glDepthFunc", .{func}, fn (c_uint) callconv(.c) void);
}

pub const depth_test: c_uint = 0x0b71;
pub const blending: c_uint = 0x0be2;
pub const culling: c_uint = 0x0b44;
pub const scissor: c_uint = 0x0c11;
pub const less_equal: c_uint = 0x0203;

pub fn darken() void {
    call("glBlendFuncSeparate", .{ 0, 0x0300, 0, 1 }, fn (c_uint, c_uint, c_uint, c_uint) callconv(.c) void);
}

pub fn blendNormal() void {
    call("glBlendFunc", .{ 0x0302, 0x0303 }, fn (c_uint, c_uint) callconv(.c) void);
}

pub fn drawFrom(first: c_int, n: c_int) void {
    call("glDrawArrays", .{ 0x0004, first, n }, fn (c_uint, c_int, c_int) callconv(.c) void);
}

pub fn use(id: Id) void {
    call("glUseProgram", .{id}, fn (Id) callconv(.c) void);
}

pub fn locate(id: Id, name: [*:0]const u8) c_int {
    return call("glGetUniformLocation", .{ id, name }, fn (Id, [*:0]const u8) callconv(.c) c_int);
}

pub fn set1i(loc: c_int, v: c_int) void {
    call("glUniform1i", .{ loc, v }, fn (c_int, c_int) callconv(.c) void);
}

pub fn set3(loc: c_int, v: []const [3]f32) void {
    call("glUniform3fv", .{ loc, @as(c_int, @intCast(v.len)), v.ptr }, fn (c_int, c_int, [*]const [3]f32) callconv(.c) void);
}

pub fn set4(loc: c_int, v: []const [4]f32) void {
    call("glUniform4fv", .{ loc, @as(c_int, @intCast(v.len)), v.ptr }, fn (c_int, c_int, [*]const [4]f32) callconv(.c) void);
}

pub fn setMatrix(loc: c_int, m: *const [16]f32) void {
    call("glUniformMatrix4fv", .{ loc, 1, 0, m }, fn (c_int, c_int, u8, *const [16]f32) callconv(.c) void);
}

pub fn genArray() Id {
    var id: Id = 0;

    call("glGenVertexArrays", .{ 1, &id }, fn (c_int, *Id) callconv(.c) void);

    return id;
}

pub fn dropArray(id: *Id) void {
    if (id.* != 0) call("glDeleteVertexArrays", .{ 1, id }, fn (c_int, *const Id) callconv(.c) void);

    id.* = 0;
}

pub fn array(id: Id) void {
    call("glBindVertexArray", .{id}, fn (Id) callconv(.c) void);
}

pub fn buffer(target: c_uint, bytes: []const u8) Id {
    var id: Id = 0;

    call("glGenBuffers", .{ 1, &id }, fn (c_int, *Id) callconv(.c) void);
    call("glBindBuffer", .{ target, id }, fn (c_uint, Id) callconv(.c) void);
    call("glBufferData", .{ target, @as(isize, @intCast(bytes.len)), bytes.ptr, 0x88e4 }, fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void);

    return id;
}

pub fn bindBuffer(target: c_uint, id: Id) void {
    call("glBindBuffer", .{ target, id }, fn (c_uint, Id) callconv(.c) void);
}

pub fn dropBuffer(id: *Id) void {
    if (id.* != 0) call("glDeleteBuffers", .{ 1, id }, fn (c_int, *const Id) callconv(.c) void);

    id.* = 0;
}

pub const vertices: c_uint = 0x8892;
pub const indices: c_uint = 0x8893;

pub fn attribute(slot: c_uint, size: c_int, kind: c_uint, normal: bool, stride: c_int, offset: usize) void {
    call("glEnableVertexAttribArray", .{slot}, fn (c_uint) callconv(.c) void);
    call("glVertexAttribPointer", .{ slot, size, kind, @intFromBool(normal), stride, offset }, fn (c_uint, c_int, c_uint, u8, c_int, usize) callconv(.c) void);
}

pub fn divisor(slot: c_uint, n: c_uint) void {
    call("glVertexAttribDivisor", .{ slot, n }, fn (c_uint, c_uint) callconv(.c) void);
}

pub fn drawArrays(n: c_int) void {
    call("glDrawArrays", .{ 0x0004, 0, n }, fn (c_uint, c_int, c_int) callconv(.c) void);
}

pub fn drawElements(first: usize, n: c_int, wide: bool) void {
    const size: usize = if (wide) 4 else 2;

    call("glDrawElements", .{ 0x0004, n, @as(c_uint, if (wide) 0x1405 else 0x1403), first * size }, fn (c_uint, c_int, c_uint, usize) callconv(.c) void);
}

pub fn drawInstanced(n: c_int, times: c_int) void {
    call("glDrawElementsInstanced", .{ 0x0004, n, 0x1403, 0, times }, fn (c_uint, c_int, c_uint, usize, c_int) callconv(.c) void);
}

pub fn refill(id: Id, bytes: []const u8) void {
    bindBuffer(vertices, id);
    call("glBufferData", .{ vertices, @as(isize, @intCast(bytes.len)), bytes.ptr, 0x88e0 }, fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void);
}

pub fn blendMode(from: c_uint, to: c_uint) void {
    call("glBlendFunc", .{ from, to }, fn (c_uint, c_uint) callconv(.c) void);
}

pub fn blendAdd() void {
    call("glBlendFunc", .{ 1, 1 }, fn (c_uint, c_uint) callconv(.c) void);
}

fn compile(kind: c_uint, parts: []const []const u8) ?Id {
    const id = call("glCreateShader", .{kind}, fn (c_uint) callconv(.c) Id);
    var texts: [8][*]const u8 = undefined;
    var sizes: [8]c_int = undefined;

    for (parts, 0..) |p, i| {
        texts[i] = p.ptr;
        sizes[i] = @intCast(p.len);
    }

    call("glShaderSource", .{ id, @as(c_int, @intCast(parts.len)), &texts, &sizes }, fn (Id, c_int, [*]const [*]const u8, [*]const c_int) callconv(.c) void);
    call("glCompileShader", .{id}, fn (Id) callconv(.c) void);

    var good: c_int = 0;

    call("glGetShaderiv", .{ id, 0x8b81, &good }, fn (Id, c_uint, *c_int) callconv(.c) void);

    if (good != 0) return id;

    var log: [2048]u8 = undefined;
    var len: c_int = 0;

    call("glGetShaderInfoLog", .{ id, log.len, &len, &log }, fn (Id, c_int, *c_int, [*]u8) callconv(.c) void);
    std.log.err("sky shader: {s}", .{log[0..@intCast(@max(0, len))]});

    return null;
}

const es_vertex = "#version 300 es\nprecision highp float;\n#define PHONE\n";
const es_pixel = "#version 300 es\nprecision mediump float;\nprecision highp int;\nprecision mediump sampler2D;\nprecision mediump sampler3D;\n#define PHONE\n";
const core_head = "#version 330\n";

pub var phone = false;
pub var es = mobile;

fn stored(vs: []const []const u8, fs: []const []const u8) Id {
    const gpa = std.heap.c_allocator;
    const v = joined(gpa, es_vertex, vs) catch return 0;

    defer gpa.free(v);

    const f = joined(gpa, es_pixel, fs) catch return 0;

    defer gpa.free(f);

    const made = @import("programcache.zig").load(v, f);

    if (made.id == rlgl.rlGetShaderIdDefault()) return 0;

    rl.MemFree(made.locs);

    return made.id;
}

fn joined(gpa: std.mem.Allocator, head: []const u8, parts: []const []const u8) ![:0]u8 {
    var len = head.len;

    for (parts) |p| len += p.len;

    const out = try gpa.allocSentinel(u8, len, 0);
    var at = head.len;

    @memcpy(out[0..at], head);

    for (parts) |p| {
        @memcpy(out[at..][0..p.len], p);
        at += p.len;
    }

    return out;
}

pub fn program(vs: []const []const u8, fs: []const []const u8) Id {
    if (mobile) return stored(vs, fs);

    var parts: [8][]const u8 = undefined;

    parts[0] = if (es) es_vertex else core_head;
    @memcpy(parts[1 .. vs.len + 1], vs);

    const v = compile(0x8b31, parts[0 .. vs.len + 1]) orelse return 0;

    parts[0] = if (es) es_pixel else core_head;
    @memcpy(parts[1 .. fs.len + 1], fs);

    rest();

    const f = compile(0x8b30, parts[0 .. fs.len + 1]) orelse return 0;

    rest();

    const id = call("glCreateProgram", .{}, fn () callconv(.c) Id);

    call("glAttachShader", .{ id, v }, fn (Id, Id) callconv(.c) void);
    call("glAttachShader", .{ id, f }, fn (Id, Id) callconv(.c) void);
    call("glLinkProgram", .{id}, fn (Id) callconv(.c) void);
    call("glDeleteShader", .{v}, fn (Id) callconv(.c) void);
    call("glDeleteShader", .{f}, fn (Id) callconv(.c) void);

    var good: c_int = 0;

    call("glGetProgramiv", .{ id, 0x8b82, &good }, fn (Id, c_uint, *c_int) callconv(.c) void);

    rest();

    if (good != 0) return id;

    std.log.err("sky shader did not link", .{});

    return 0;
}

pub fn dropProgram(id: *Id) void {
    if (id.* != 0) call("glDeleteProgram", .{id.*}, fn (Id) callconv(.c) void);

    id.* = 0;
}
