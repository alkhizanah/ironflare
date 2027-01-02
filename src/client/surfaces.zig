const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");

pub const slot: c_int = 21;
const count = 13;
const array: c_uint = 0x8C1A;
const flat: c_uint = 0x0DE1;
const side: c_int = 1024;

var texture: c_uint = 0;
var tried = false;

extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glFramebufferTexture2D(target: c_uint, point: c_uint, kind: c_uint, id: c_uint, level: c_int) callconv(.c) void;
extern fn glFramebufferTextureLayer(target: c_uint, point: c_uint, id: c_uint, level: c_int, layer: c_int) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;
extern fn glGetIntegerv(name: c_uint, out: [*]c_int) callconv(.c) void;
extern fn glIsEnabled(name: c_uint) callconv(.c) u8;
extern fn glEnable(name: c_uint) callconv(.c) void;
extern fn glDisable(name: c_uint) callconv(.c) void;
extern fn glViewport(x: c_int, y: c_int, w: c_int, h: c_int) callconv(.c) void;
extern fn glGenerateMipmap(target: c_uint) callconv(.c) void;
extern fn glDrawArrays(mode: c_uint, first: c_int, n: c_int) callconv(.c) void;

const cover =
    \\#version 330
    \\out vec2 at;
    \\void main() {
    \\    at = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    \\    gl_Position = vec4(at * 2.0 - 1.0, 0.0, 1.0);
    \\}
;

pub fn bind() void {
    if (assets.mobile) return;
    if (!tried) make();

    rlgl.rlActiveTextureSlot(slot);
    glBindTexture(array, texture);
}

fn make() void {
    tried = true;

    const began = rl.GetTime();
    const paint = rl.LoadShaderFromMemory(cover, "#version 330\n" ++ @embedFile("surfacenoise.fs") ++ @embedFile("surfaces.fs"));
    const relief = rl.LoadShaderFromMemory(cover, "#version 330\n" ++ @embedFile("surfacerelief.fs"));

    defer rl.UnloadShader(paint);
    defer rl.UnloadShader(relief);

    const plain = rlgl.rlGetShaderIdDefault();

    if (paint.id == 0 or paint.id == plain or relief.id == 0 or relief.id == plain) return;

    var state = Held.take();

    defer state.give();

    var heights: c_uint = 0;
    var frame: c_uint = 0;

    rlgl.rlActiveTextureSlot(slot);
    glGenTextures(1, &heights);
    glBindTexture(flat, heights);
    glTexImage2D(flat, 0, 0x881A, side, side, 0, 0x1908, 0x1406, null);
    glTexParameteri(flat, 0x2801, 0x2600);
    glTexParameteri(flat, 0x2800, 0x2600);

    glGenTextures(1, &texture);
    glBindTexture(array, texture);
    glproc.texImage3D(array, 0, 0x8058, side, side, count, 0, 0x1908, 0x1401, null);
    glTexParameteri(array, 0x2801, 0x2703);
    glTexParameteri(array, 0x2800, 0x2601);
    glTexParameteri(array, 0x2802, 0x2901);
    glTexParameteri(array, 0x2803, 0x2901);
    glGenFramebuffers(1, &frame);
    glBindFramebuffer(0x8D40, frame);
    glViewport(0, 0, side, side);

    const vao = rlgl.rlLoadVertexArray();
    var ok = true;

    for (0..count) |i| {
        const kind: c_int = @intCast(i);

        _ = rlgl.rlEnableVertexArray(vao);
        glBindTexture(flat, heights);
        glFramebufferTexture2D(0x8D40, 0x8CE0, flat, heights, 0);
        ok = ok and glCheckFramebufferStatus(0x8D40) == 0x8CD5;
        rl.SetShaderValue(paint, rl.GetShaderLocation(paint, "kind"), &kind, rl.SHADER_UNIFORM_INT);
        rlgl.rlEnableShader(paint.id);
        glDrawArrays(4, 0, 3);

        glFramebufferTextureLayer(0x8D40, 0x8CE0, texture, 0, kind);
        ok = ok and glCheckFramebufferStatus(0x8D40) == 0x8CD5;
        rl.SetShaderValue(relief, rl.GetShaderLocation(relief, "kind"), &kind, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(relief, rl.GetShaderLocation(relief, "heights"), &slot, rl.SHADER_UNIFORM_INT);
        rlgl.rlEnableShader(relief.id);
        glDrawArrays(4, 0, 3);
    }

    glBindTexture(array, texture);
    glproc.generateMipmap(array);
    glproc.lightAnisotropy(array);
    glBindTexture(flat, 0);
    glDeleteFramebuffers(1, &frame);
    glDeleteTextures(1, &heights);

    rlgl.rlUnloadVertexArray(vao);
    if (!ok) {
        glDeleteTextures(1, &texture);
        texture = 0;
        rl.TraceLog(rl.LOG_WARNING, "surfaces: could not be drawn");

        return;
    }

    @import("texpack.zig").squeezeArray(texture, side, count);
    rl.TraceLog(rl.LOG_INFO, "surfaces: %d drawn in %.0f ms", @as(c_int, count), (rl.GetTime() - began) * 1000);
}

const switches = [_]c_uint{ 0x0B71, 0x0BE2, 0x0B44, 0x0C11 };

const Held = struct {
    view: [4]c_int,
    frame: c_int,
    vao: c_int,
    on: [switches.len]bool,

    fn take() Held {
        var held: Held = undefined;

        glGetIntegerv(0x0BA2, &held.view);
        glGetIntegerv(0x8CA6, @ptrCast(&held.frame));
        glGetIntegerv(0x85B5, @ptrCast(&held.vao));

        for (switches, &held.on) |name, *on| {
            on.* = glIsEnabled(name) != 0;
            glDisable(name);
        }

        return held;
    }

    fn give(held: *const Held) void {
        rlgl.rlDisableShader();
        glBindFramebuffer(0x8D40, @intCast(held.frame));

        if (held.vao != 0) _ = rlgl.rlEnableVertexArray(@intCast(held.vao)) else rlgl.rlDisableVertexArray();

        glViewport(held.view[0], held.view[1], held.view[2], held.view[3]);

        for (switches, held.on) |name, on| if (on) glEnable(name);

        rlgl.rlActiveTextureSlot(0);
    }
};

pub const Kind = enum(c_int) {
    snow,
    trodden,
    gravel,
    earth,
    dirt,
    sand,

    fn span(kind: Kind) f32 {
        return switch (kind) {
            .snow, .trodden => 3.4,
            .gravel => 2.2,
            .earth, .dirt => 2.5,
            .sand => 2.6,
        };
    }

    fn rest(kind: Kind) f32 {
        return switch (kind) {
            .snow, .trodden => 0.99,
            .gravel => 0.91,
            .earth => 0.49,
            .dirt => 0.93,
            .sand => 0.89,
        };
    }
};

pub const Job = struct { kind: Kind, layer: c_int, mean: [3]f32 };

pub fn draw(target: c_uint, size: c_int, jobs: []const Job) bool {
    const began = rl.GetTime();
    const paint = rl.LoadShaderFromMemory(cover, "#version 330\n" ++ @embedFile("surfacenoise.fs") ++ @embedFile("earth.fs"));
    const split = rl.LoadShaderFromMemory(cover, "#version 330\n" ++ @embedFile("earthlayer.fs"));

    defer rl.UnloadShader(paint);
    defer rl.UnloadShader(split);

    const ready = rl.GetTime();
    const plain = rlgl.rlGetShaderIdDefault();

    if (paint.id == 0 or paint.id == plain or split.id == 0 or split.id == plain) return false;

    var state = Held.take();

    defer state.give();

    var heights: c_uint = 0;
    var frame: c_uint = 0;

    rlgl.rlActiveTextureSlot(slot);
    glGenTextures(1, &heights);
    glBindTexture(flat, heights);
    glTexImage2D(flat, 0, 0x8814, size, size, 0, 0x1908, 0x1406, null);
    glTexParameteri(flat, 0x2801, 0x2703);
    glTexParameteri(flat, 0x2800, 0x2601);
    glGenFramebuffers(1, &frame);
    glBindFramebuffer(0x8D40, frame);
    glViewport(0, 0, size, size);

    const vao = rlgl.rlLoadVertexArray();
    var ok = true;

    for (jobs) |job| {
        const kind: c_int = @intFromEnum(job.kind);
        const span = job.kind.span();
        const rest = job.kind.rest();

        _ = rlgl.rlEnableVertexArray(vao);
        glFramebufferTexture2D(0x8D40, 0x8CE0, flat, heights, 0);
        ok = ok and glCheckFramebufferStatus(0x8D40) == 0x8CD5;
        rl.SetShaderValue(paint, rl.GetShaderLocation(paint, "kind"), &kind, rl.SHADER_UNIFORM_INT);
        rlgl.rlEnableShader(paint.id);
        glDrawArrays(4, 0, 3);
        rlgl.rlActiveTextureSlot(slot);
        glBindTexture(flat, heights);
        glGenerateMipmap(flat);

        rl.SetShaderValue(split, rl.GetShaderLocation(split, "heights"), &slot, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(split, rl.GetShaderLocation(split, "mean"), &job.mean, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(split, rl.GetShaderLocation(split, "span"), &span, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(split, rl.GetShaderLocation(split, "rest"), &rest, rl.SHADER_UNIFORM_FLOAT);

        for (0..2) |half| {
            const part: c_int = @intCast(half);

            glFramebufferTextureLayer(0x8D40, 0x8CE0, target, 0, job.layer + part);
            ok = ok and glCheckFramebufferStatus(0x8D40) == 0x8CD5;
            rl.SetShaderValue(split, rl.GetShaderLocation(split, "part"), &part, rl.SHADER_UNIFORM_INT);
            rlgl.rlEnableShader(split.id);
            glDrawArrays(4, 0, 3);
        }
    }

    glBindTexture(flat, 0);
    glDeleteFramebuffers(1, &frame);
    glDeleteTextures(1, &heights);
    rlgl.rlUnloadVertexArray(vao);
    rl.TraceLog(rl.LOG_INFO, "ground: %d drawn in %.0f ms, %.0f ms of it building the shader", @as(c_int, @intCast(jobs.len)), (rl.GetTime() - began) * 1000, (ready - began) * 1000);

    return ok;
}
