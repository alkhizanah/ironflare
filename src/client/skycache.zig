const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");

extern fn glGetError() callconv(.c) c_uint;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, tex: c_uint) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, typ: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, key: c_uint, value: c_int) callconv(.c) void;
extern fn glGenerateMipmap(target: c_uint) callconv(.c) void;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glFramebufferTexture2D(target: c_uint, attach: c_uint, face: c_uint, texture: c_uint, level: c_int) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;
extern fn glGetIntegerv(key: c_uint, value: [*]c_int) callconv(.c) void;
extern fn glIsEnabled(cap: c_uint) callconv(.c) u8;
extern fn glDisable(cap: c_uint) callconv(.c) void;
extern fn glEnable(cap: c_uint) callconv(.c) void;
extern fn glColorMask(r: u8, g: u8, b: u8, a: u8) callconv(.c) void;
extern fn glViewport(x: c_int, y: c_int, w: c_int, h: c_int) callconv(.c) void;
extern fn glDrawArrays(mode: c_uint, first: c_int, count: c_int) callconv(.c) void;

pub const bake_vs =
    \\#version 330
    \\out vec3 dir;
    \\uniform vec3 faceForward, faceRight, faceUp;
    \\void main() {
    \\    vec2 p = vec2(float((gl_VertexID<<1)&2), float(gl_VertexID&2))*2.0-1.0;
    \\    gl_Position = vec4(p, 0.0, 1.0);
    \\    dir = faceForward + faceRight*p.x + faceUp*p.y;
    \\}
;
pub const draw_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\uniform vec2 cubeYaw;
    \\out vec3 dir;
    \\void main() {
    \\    dir = vec3(dot(vertexPosition.xz, cubeYaw), vertexPosition.y, dot(vertexPosition.xz, vec2(-cubeYaw.y, cubeYaw.x)));
    \\    vec4 p = mvp * vec4(vertexPosition, 1.0);
    \\    gl_Position = p.xyww;
    \\}
;
pub const draw_fs =
    \\#version 330
    \\in vec3 dir;
    \\out vec4 finalColor;
    \\uniform mediump samplerCube cachedSky;
    \\uniform vec3 hazeCol;
    \\uniform float skyMode;
    \\void main() {
    \\    vec3 c = texture(cachedSky, dir).rgb;
    \\    if (skyMode > 1.5) c = mix(c, hazeCol, 1.0-smoothstep(-0.01,0.075,normalize(dir).y));
    \\    finalColor = vec4(c, 1.0);
    \\}
;
const face_axes = [6][3][3]f32{
    .{ .{ 1, 0, 0 }, .{ 0, 0, -1 }, .{ 0, -1, 0 } }, .{ .{ -1, 0, 0 }, .{ 0, 0, 1 }, .{ 0, -1, 0 } },
    .{ .{ 0, 1, 0 }, .{ 1, 0, 0 }, .{ 0, 0, 1 } },   .{ .{ 0, -1, 0 }, .{ 1, 0, 0 }, .{ 0, 0, -1 } },
    .{ .{ 0, 0, 1 }, .{ 1, 0, 0 }, .{ 0, -1, 0 } },  .{ .{ 0, 0, -1 }, .{ -1, 0, 0 }, .{ 0, -1, 0 } },
};
const cube: c_uint = 0x8513;
const cube_start = 0x8515;
const draw_fbo: c_uint = 0x8ca9;
const side = 1024;
const draw_framebuffer_binding = 0x8ca6;
const viewport_state = 0x0ba2;
const color_writemask = 0x0c23;
const active_texture = 0x84e0;
const current_program = 0x8b8d;
const cube_binding = 0x8514;
const texture0 = 0x84c0;
const rgba8 = 0x8058;
const rgba = 0x1908;
const unsigned_byte = 0x1401;
const min_filter = 0x2801;
const linear_mipmap_linear = 0x2703;
const mag_filter = 0x2800;
const linear = 0x2601;
const wrap_s = 0x2802;
const wrap_t = 0x2803;
const wrap_r = 0x8072;
const clamp_to_edge = 0x812f;
const color_attachment0 = 0x8ce0;
const framebuffer_complete = 0x8cd5;
const disabled = [_]c_uint{
    0x0b71,
    0x0b44,
    0x0be2,
    0x0c11,
    0x0b90,
    0x0bd0,
};

pub const Params = struct {
    photo: c_uint,
    saturation: f32,
    tint: [3]f32,
    clouds: f32,
    bake_yaw: f32,
};
var cached: ?Params = null;
var texture: c_uint = 0;

pub fn release() void {
    if (texture != 0) glDeleteTextures(1, &texture);
    texture = 0;
    cached = null;
}

pub const Programs = struct {
    bake: rl.Shader,
    draw: rl.Shader,
    axes: [3]c_int,
    tint: c_int,
    saturation: c_int,
    yaw: c_int,
    bake_yaw: c_int,
    weather: c_int,
    haze: c_int,
    mode: c_int,
    slot: c_int,
    photo_slot: c_int,

    pub fn init(bake: rl.Shader, draw: rl.Shader, slot: c_int, photo_slot: c_int) Programs {
        const one: f32 = 1;
        rl.SetShaderValue(bake, rl.GetShaderLocation(bake, "photoSky"), &photo_slot, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(bake, rl.GetShaderLocation(bake, "cloudTex"), &slot, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(bake, rl.GetShaderLocation(bake, "skyMode"), &one, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(draw, rl.GetShaderLocation(draw, "cachedSky"), &slot, rl.SHADER_UNIFORM_INT);
        return .{
            .bake = bake,
            .draw = draw,
            .axes = .{
                rl.GetShaderLocation(bake, "faceForward"),
                rl.GetShaderLocation(bake, "faceRight"),
                rl.GetShaderLocation(bake, "faceUp"),
            },
            .tint = rl.GetShaderLocation(bake, "gradeTint"),
            .saturation = rl.GetShaderLocation(bake, "gradeSat"),
            .yaw = rl.GetShaderLocation(draw, "cubeYaw"),
            .bake_yaw = rl.GetShaderLocation(bake, "photoYaw"),
            .weather = rl.GetShaderLocation(bake, "weather"),
            .haze = rl.GetShaderLocation(draw, "hazeCol"),
            .mode = rl.GetShaderLocation(draw, "skyMode"),
            .slot = slot,
            .photo_slot = photo_slot,
        };
    }

    pub fn select(p: Programs, params: Params, yaw: f32, haze: [3]f32, mode: f32) bool {
        if (cached == null or !std.meta.eql(cached.?, params)) {
            cached = params;
            if (!p.regenerate(params)) {
                if (texture != 0) glDeleteTextures(1, &texture);
                texture = 0;
            }
        }
        if (texture == 0) return false;
        const turn = yaw - params.bake_yaw;
        const rotation = [2]f32{ @cos(turn), @sin(turn) };
        rlgl.rlEnableShader(p.draw.id);
        rlgl.rlSetUniform(p.yaw, &rotation, rl.SHADER_UNIFORM_VEC2, 1);
        rlgl.rlSetUniform(p.haze, &haze, rl.SHADER_UNIFORM_VEC3, 1);
        rlgl.rlSetUniform(p.mode, &mode, rl.SHADER_UNIFORM_FLOAT, 1);
        rlgl.rlActiveTextureSlot(p.slot);
        glBindTexture(cube, texture);
        rlgl.rlActiveTextureSlot(0);
        return true;
    }

    fn regenerate(p: Programs, params: Params) bool {
        rlgl.rlDrawRenderBatchActive();
        var previous_fbo = [_]c_int{0};
        var viewport: [4]c_int = @splat(0);
        var mask: [4]c_int = @splat(0);
        var active = [_]c_int{0};
        var old_shader = [_]c_int{0};
        glGetIntegerv(draw_framebuffer_binding, &previous_fbo);
        glGetIntegerv(viewport_state, &viewport);
        glGetIntegerv(color_writemask, &mask);
        glGetIntegerv(active_texture, &active);
        glGetIntegerv(current_program, &old_shader);
        // Do not depend on the texture left bound by earlier setup work.
        rlgl.rlActiveTextureSlot(p.photo_slot);
        var previous_photo = [_]c_int{0};
        glGetIntegerv(0x8069, &previous_photo); // GL_TEXTURE_BINDING_2D
        rlgl.rlEnableTexture(params.photo);
        rlgl.rlActiveTextureSlot(p.slot);
        var previous_cube = [_]c_int{0};
        glGetIntegerv(cube_binding, &previous_cube);
        var flags: [disabled.len]u8 = undefined;
        for (disabled, &flags) |cap, *on| {
            on.* = glIsEnabled(cap);
            glDisable(cap);
        }
        glColorMask(1, 1, 1, 1);
        defer {
            glBindFramebuffer(draw_fbo, @intCast(previous_fbo[0]));
            glViewport(viewport[0], viewport[1], viewport[2], viewport[3]);
            glColorMask(@intCast(mask[0]), @intCast(mask[1]), @intCast(mask[2]), @intCast(mask[3]));
            for (disabled, flags) |cap, on| if (on != 0) glEnable(cap);
            glBindTexture(cube, @intCast(previous_cube[0]));
            rlgl.rlActiveTextureSlot(p.photo_slot);
            rlgl.rlEnableTexture(@intCast(previous_photo[0]));
            rlgl.rlActiveTextureSlot(active[0] - texture0);
            rlgl.rlEnableShader(@intCast(old_shader[0]));
        }
        const first = texture == 0;
        if (first) glGenTextures(1, &texture);
        if (texture == 0) return false;
        glBindTexture(cube, texture);
        if (first) {
            for (0..6) |k| glTexImage2D(cube_start + @as(c_uint, @intCast(k)), 0, rgba8, side, side, 0, rgba, unsigned_byte, null);
            glTexParameteri(cube, min_filter, linear_mipmap_linear);
            glTexParameteri(cube, mag_filter, linear);
            for ([_]c_uint{ wrap_s, wrap_t, wrap_r }) |key| glTexParameteri(cube, key, clamp_to_edge);
        }
        var fbo: c_uint = 0;
        glGenFramebuffers(1, &fbo);
        if (fbo == 0) return false;
        defer glDeleteFramebuffers(1, &fbo);
        glBindFramebuffer(draw_fbo, fbo);
        glViewport(0, 0, side, side);
        rlgl.rlEnableShader(p.bake.id);
        const weather = [4]f32{ params.clouds, 0, 0, 0 };
        rlgl.rlSetUniform(p.bake_yaw, &params.bake_yaw, rl.SHADER_UNIFORM_FLOAT, 1);
        rlgl.rlSetUniform(p.weather, &weather, rl.SHADER_UNIFORM_VEC4, 1);
        rlgl.rlSetUniform(p.tint, &params.tint, rl.SHADER_UNIFORM_VEC3, 1);
        rlgl.rlSetUniform(p.saturation, &params.saturation, rl.SHADER_UNIFORM_FLOAT, 1);
        for (face_axes, 0..) |basis, k| {
            glFramebufferTexture2D(draw_fbo, color_attachment0, cube_start + @as(c_uint, @intCast(k)), texture, 0);
            if (glCheckFramebufferStatus(draw_fbo) != framebuffer_complete) return false;
            for (p.axes, basis) |loc, axis| rlgl.rlSetUniform(loc, &axis, rl.SHADER_UNIFORM_VEC3, 1);
            glDrawArrays(0x0004, 0, 3);
        }
        glBindFramebuffer(draw_fbo, @intCast(previous_fbo[0]));
        glGenerateMipmap(cube);
        return glGetError() == 0;
    }
};
