const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");

const vehicle = shared.vehicle;
const Vec3 = shared.math.Vec3;

extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenRenderbuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteRenderbuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindRenderbuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glRenderbufferStorageMultisample(target: c_uint, samples: c_int, format: c_uint, w: c_int, h: c_int) callconv(.c) void;
extern fn glFramebufferRenderbuffer(target: c_uint, attachment: c_uint, rb_target: c_uint, rb: c_uint) callconv(.c) void;
extern fn glBlitFramebuffer(sx0: c_int, sy0: c_int, sx1: c_int, sy1: c_int, dx0: c_int, dy0: c_int, dx1: c_int, dy1: c_int, mask: c_uint, filt: c_uint) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;

const gl_framebuffer: c_uint = 0x8D40;
const gl_read_framebuffer: c_uint = 0x8CA8;
const gl_draw_framebuffer: c_uint = 0x8CA9;
const gl_renderbuffer: c_uint = 0x8D41;
const gl_color_attachment0: c_uint = 0x8CE0;
const gl_depth_attachment: c_uint = 0x8D00;
const gl_rgba8: c_uint = 0x8058;
const gl_depth_component24: c_uint = 0x81A6;
const gl_color_buffer_bit: c_uint = 0x4000;
const gl_nearest: c_uint = 0x2600;
const gl_framebuffer_complete: c_uint = 0x8CD5;

pub const Samples = struct {
    fbo: c_uint = 0,
    color: c_uint = 0,
    depth: c_uint = 0,
    w: c_int = 0,
    h: c_int = 0,
    failed: bool = false,

    pub fn begin(s: *Samples, w: c_int, h: c_int) void {
        if (s.failed) return;

        if (s.w != w or s.h != h) {
            s.release();
            glGenFramebuffers(1, &s.fbo);
            glBindFramebuffer(gl_framebuffer, s.fbo);
            glGenRenderbuffers(1, &s.color);
            glBindRenderbuffer(gl_renderbuffer, s.color);
            glRenderbufferStorageMultisample(gl_renderbuffer, 4, gl_rgba8, w, h);
            glFramebufferRenderbuffer(gl_framebuffer, gl_color_attachment0, gl_renderbuffer, s.color);
            glGenRenderbuffers(1, &s.depth);
            glBindRenderbuffer(gl_renderbuffer, s.depth);
            glRenderbufferStorageMultisample(gl_renderbuffer, 4, gl_depth_component24, w, h);
            glFramebufferRenderbuffer(gl_framebuffer, gl_depth_attachment, gl_renderbuffer, s.depth);
            glBindRenderbuffer(gl_renderbuffer, 0);
            s.w = w;
            s.h = h;
        }

        glBindFramebuffer(gl_framebuffer, s.fbo);

        if (glCheckFramebufferStatus(gl_framebuffer) != gl_framebuffer_complete) {
            s.release();
            s.failed = true;
        }
    }

    pub fn resolve(s: *Samples, to: c_uint) void {
        if (s.fbo == 0) return;

        glBindFramebuffer(gl_read_framebuffer, s.fbo);
        glBindFramebuffer(gl_draw_framebuffer, to);
        glBlitFramebuffer(0, 0, s.w, s.h, 0, 0, s.w, s.h, gl_color_buffer_bit, gl_nearest);
        glBindFramebuffer(gl_framebuffer, to);
    }

    pub fn release(s: *Samples) void {
        if (s.fbo != 0) glDeleteFramebuffers(1, &s.fbo);
        if (s.color != 0) glDeleteRenderbuffers(1, &s.color);
        if (s.depth != 0) glDeleteRenderbuffers(1, &s.depth);

        s.* = .{};
    }
};

const vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\out highp vec3 wrapPoint;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\out vec2 uv;
    \\out vec3 world;
    \\out vec3 nrm;
    \\out vec4 tint;
    \\void main() {
    \\    wrapPoint = vertexPosition;
    \\    uv = vertexTexCoord;
    \\    world = vec3(matModel * vec4(vertexPosition, 1.0));
    \\    nrm = vec3(matNormal * vec4(vertexNormal, 0.0));
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const floor_vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\out vec3 world;
    \\void main() {
    \\    world = vertexPosition;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src = "#version 330\n" ++ @import("livery.zig").shader ++ @embedFile("garagepaint.glsl");
const floor_fs_src = "#version 330\n#define FLOOR\n" ++ @embedFile("garagepaint.glsl");

fn es(comptime src: [:0]const u8) [:0]const u8 {
    return "#version 300 es\nprecision highp float;\nprecision highp sampler2D;" ++ src["#version 330".len..];
}

fn load(comptime vs: [:0]const u8, comptime fs: [:0]const u8, comptime define: []const u8) rl.Shader {
    if (assets.mobile) return rl.LoadShaderFromMemory(comptime es(vs), comptime es(fs));

    if (std.c.getenv("DF_GARAGEFS")) |path| {
        if (rl.LoadFileText(path)) |text| {
            defer rl.UnloadFileText(text);

            var buf: [32768]u8 = undefined;
            const joined = std.fmt.bufPrintSentinel(&buf, "#version 330\n" ++ define ++ "\n{s}", .{std.mem.span(text)}, 0) catch return rl.LoadShaderFromMemory(vs, fs);

            return rl.LoadShaderFromMemory(vs, joined);
        }
    }

    return rl.LoadShaderFromMemory(vs, fs);
}

const Look = struct { under: f32 = -1, coat: f32 = 1, exposure: f32 = 1, metal: f32 = 2, drama: f32 = 0, pane: f32 = 0 };

const looks = std.StaticStringMap(Look).initComptime(.{
    .{ "trevita", Look{ .under = 0.82, .exposure = 0.67 } },
    .{ "vesper", Look{ .under = 0.3, .exposure = 0.9 } },
    .{ "strada", Look{ .under = 0.4, .exposure = 0.9 } },
    .{ "vayanne", Look{ .under = 0.28, .exposure = 0.61 } },
    .{ "supercargt", Look{ .coat = 0.145, .metal = 1, .exposure = 1.25 } },
    .{ "zerouno", Look{ .under = 0.48, .exposure = 1.1 } },
    .{ "veneno", Look{ .under = 0.82, .exposure = 0.7 } },
    .{ "cinnabar", Look{ .under = 0.82, .exposure = 1.0 } },
    .{ "veloce", Look{ .under = 0.86, .exposure = 1.0 } },
    .{ "longtail", Look{ .under = 0.94, .exposure = 1.1 } },
    .{ "biomanta", Look{ .under = 0.90, .exposure = 1.03 } },
    .{ "zonda", Look{ .under = 0.82, .exposure = 0.92 } },
    .{ "p918", Look{ .metal = 1, .drama = 1 } },
    .{ "chiron", Look{ .under = 0.82 } },
    .{ "cslhommage", Look{ .under = 0.18, .exposure = 0.94 } },
    .{ "w1", Look{ .coat = 0.7, .metal = 1, .drama = 0.7, .exposure = 0.62 } },
    .{ "venomf5", Look{ .under = 0.82, .exposure = 0.75 } },
    .{ "gsxr750", Look{ .drama = 0.75, .exposure = 0.74 } },
    .{ "xdiavel", Look{ .drama = 0.8, .exposure = 0.78 } },
    .{ "iron883", Look{ .drama = 0.8, .exposure = 0.95 } },
    .{ "dt125", Look{ .drama = 0.6, .exposure = 0.8 } },
    .{ "fatboy", Look{ .drama = 0.4, .exposure = 0.8 } },
    .{ "sx125", Look{ .drama = 0.7, .exposure = 0.78 } },
    .{ "fz16", Look{ .drama = 0.4, .exposure = 0.68 } },
    .{ "nightrod", Look{ .drama = 0.4, .pane = 2, .exposure = 0.85 } },
});

pub const Paint = struct {
    wrap: c_int,
    finish: @import("livery.zig").Finish = .{},
    shader: rl.Shader,
    eye: c_int,
    look: c_int,
    coat: c_int,
    mode: c_int,
    drama: c_int,
    pane: c_int,

    pub fn init() Paint {
        const sh = load(vs_src, fs_src, "");

        return .{
            .shader = sh,
            .eye = rl.GetShaderLocation(sh, "eye"),
            .look = rl.GetShaderLocation(sh, "look"),
            .wrap = rl.GetShaderLocation(sh, "wrapFit"),
            .coat = rl.GetShaderLocation(sh, "coat"),
            .mode = rl.GetShaderLocation(sh, "mode"),
            .drama = rl.GetShaderLocation(sh, "drama"),
            .pane = rl.GetShaderLocation(sh, "pane"),
        };
    }

    pub fn begin(p: Paint, eye: Vec3, name: []const u8) void {
        const at = [3]f32{ eye.x, eye.y, eye.z };
        const l: Look = looks.get(name) orelse .{};
        const packed_look = [4]f32{ l.under, l.coat, l.exposure, l.metal };

        rl.SetShaderValue(p.shader, p.eye, &at, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(p.shader, p.look, &packed_look, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(p.shader, p.drama, &l.drama, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(p.shader, p.pane, &l.pane, rl.SHADER_UNIFORM_FLOAT);
    }

    pub fn material(p: Paint, m: *rl.Material, maps: gfx.CarMaps, index: c_int, object_normals: bool) void {
        const fit = p.finish.value(index);
        rl.SetShaderValue(p.shader, p.wrap, &fit, rl.SHADER_UNIFORM_VEC4);
        const coat = maps.coatFor(index);
        const tangent = maps.tangentFor(index) > 0.5;
        const mode = [2]f32{ if (tangent) 1 else if (object_normals) 2 else 0, 0 };

        rl.SetShaderValue(p.shader, p.coat, &coat, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(p.shader, p.mode, &mode, rl.SHADER_UNIFORM_VEC2);
        m.shader = p.shader;
        m.maps[rl.MATERIAL_MAP_METALNESS].texture = maps.maskFor(index);
        m.maps[rl.MATERIAL_MAP_NORMAL].texture = maps.normalFor(index);
    }

    pub fn overlay(p: Paint, m: *rl.Material, glow: bool) void {
        const mode = [2]f32{ 0, if (glow) 2 else 1 };

        rl.SetShaderValue(p.shader, p.mode, &mode, rl.SHADER_UNIFORM_VEC2);
        m.shader = p.shader;
    }
};

pub const Floor = struct {
    shader: rl.Shader,
    body: c_int,
    axles: c_int,

    pub fn init() Floor {
        const sh = load(floor_vs_src, floor_fs_src, "#define FLOOR");

        return .{ .shader = sh, .body = rl.GetShaderLocation(sh, "body"), .axles = rl.GetShaderLocation(sh, "axles") };
    }

    pub fn draw(f: Floor, spec: vehicle.Spec, radius: f32, front: Vec3, rear: Vec3) void {
        const body = [4]f32{ spec.width * 0.5, spec.length * 0.5, radius, if (spec.class == .bike) 1 else 0 };
        const axles = [4]f32{ @abs(front.x), front.z, @abs(rear.x), rear.z };
        const reach = radius * 1.02;

        rl.SetShaderValue(f.shader, f.body, &body, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(f.shader, f.axles, &axles, rl.SHADER_UNIFORM_VEC4);
        rlgl.rlDrawRenderBatchActive();
        rl.BeginShaderMode(f.shader);
        rlgl.rlBegin(rlgl.RL_TRIANGLES);
        rlgl.rlColor4ub(255, 255, 255, 255);

        for ([_][2]f32{ .{ -1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ -1, -1 }, .{ 1, 1 }, .{ 1, -1 } }) |c| rlgl.rlVertex3f(c[0] * reach, 0, c[1] * reach);

        rlgl.rlEnd();
        rlgl.rlDrawRenderBatchActive();
        rl.EndShaderMode();
    }
};
