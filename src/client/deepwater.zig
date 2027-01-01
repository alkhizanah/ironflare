const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const strain = @import("strain.zig");
const glproc = @import("glproc.zig");
const gfx = @import("gfx.zig");
const occlude = @import("occlude.zig");
const pvs = @import("pvs.zig");

pub const fs = @embedFile("deepwater.glsl");

const colour_slot = 20;
const depth_slot = 21;
const gl_texture_2d = 0x0DE1;
const gl_framebuffer = 0x8D40;
const gl_read_framebuffer = 0x8CA8;
const gl_draw_framebuffer = 0x8CA9;
const gl_scissor_test = 0x0C11;

const DepthFormat = struct { internal: c_int, format: c_uint, kind: c_uint };

const depth_formats = [_]DepthFormat{
    .{ .internal = 0x88F0, .format = 0x84F9, .kind = 0x84FA },
    .{ .internal = 0x81A6, .format = 0x1902, .kind = 0x1405 },
    .{ .internal = 0x8CAC, .format = 0x1902, .kind = 0x1406 },
    .{ .internal = 0x8CAD, .format = 0x84F9, .kind = 0x8DAD },
    .{ .internal = 0x81A5, .format = 0x1902, .kind = 0x1403 },
};

extern fn glGetIntegerv(name: c_uint, value: [*]c_int) callconv(.c) void;
extern fn glIsEnabled(cap: c_uint) callconv(.c) u8;
extern fn glGetError() callconv(.c) c_uint;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;
extern fn glFramebufferTexture2D(target: c_uint, attachment: c_uint, tex_target: c_uint, tex: c_uint, level: c_int) callconv(.c) void;
extern fn glBlitFramebuffer(sx0: c_int, sy0: c_int, sx1: c_int, sy1: c_int, dx0: c_int, dy0: c_int, dx1: c_int, dy1: c_int, mask: c_uint, filt: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, v: c_int) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;

var fbo: c_uint = 0;
var colour: c_uint = 0;
var depth: c_uint = 0;
var size: [2]c_int = .{ 0, 0 };
var picked: [2]?usize = .{ null, null };
var refused = false;
var fresh = false;

const Sheet = struct { mesh: rl.Mesh, place: rl.Matrix };

var sheets: [4]Sheet = undefined;
var sheet_n: usize = 0;
var known: [4]Sheet = undefined;
var known_n: usize = 0;
var queries: [3]c_uint = @splat(0);
var turn: usize = 0;

pub fn note(m: rl.Mesh, place_at: rl.Matrix) void {
    if (sheet_n == sheets.len) return;

    sheets[sheet_n] = .{ .mesh = m, .place = place_at };
    sheet_n += 1;
}

fn probe(material: rl.Material) ?c_uint {
    if (!strain.modest or known_n == 0) return null;
    if (queries[0] == 0) glproc.genQueries(queries.len, &queries);

    const id = queries[turn];

    turn = (turn + 1) % queries.len;

    rlgl.rlColorMask(false, false, false, false);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    glproc.beginQuery(0x8C2F, id);

    for (known[0..known_n]) |sheet| rl.DrawMesh(sheet.mesh, material, sheet.place);

    glproc.endQuery(0x8C2F);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    rlgl.rlColorMask(true, true, true, true);

    return id;
}

pub fn on() bool {
    return !assets.mobile and !strain.weak and shared.terrain.sea() != null;
}

pub fn place() u8 {
    return switch (shared.terrain.current) {
        .battle_island => 1,
        .battle_volcano => 2,
        .islands => 4,
        .desert => 5,
        .forest => 6,
        .forest_race, .desert_race => 7,
        else => 8,
    };
}

pub fn dull(id: anytype) f32 {
    return switch (id) {
        .overcast => 0.8,
        .rainy => 0.9,
        .moonlight => 0.45,
        .aurora, .galaxy => 0.65,
        else => 0,
    };
}

fn inView() bool {
    // The Low surface shader blends to the charted sea by 120 m.
    // When a 128 m neighbourhood is dry, neither scene texture can be used.
    if (strain.plain and !@import("bigground.zig").nearSea(gfx.cullEye())) return false;
    const basins: []const [3]f32 = switch (shared.terrain.current) {
        .desert => &.{.{ -58, 57, 30 }},
        .japan => &.{.{ -24, -29, 22 }},
        .forest => &.{ .{ 36, 38, 32 }, .{ 18, -12, 30 }, .{ -30, -59, 34 }, .{ -54, -98, 26 } },
        else => return true,
    };
    const level = (shared.terrain.sea() orelse return false).level;

    for (basins) |b| {
        const at: shared.math.Vec3 = .{ .x = b[0], .y = level, .z = b[1] };

        if (gfx.sphereVisible(at, b[2]) and pvs.visible(gfx.cullEye(), at, b[2]) and !occlude.around(at, b[2], 1, 1.5)) return true;
    }

    return false;
}

fn texture(levels: c_int, mag: c_int, min: c_int) c_uint {
    var id: c_uint = 0;

    glGenTextures(1, &id);
    glBindTexture(gl_texture_2d, id);
    glTexParameteri(gl_texture_2d, 0x2800, mag);
    glTexParameteri(gl_texture_2d, 0x2801, min);
    glTexParameteri(gl_texture_2d, 0x2802, 0x812F);
    glTexParameteri(gl_texture_2d, 0x2803, 0x812F);
    glTexParameteri(gl_texture_2d, 0x813D, levels - 1);

    return id;
}

fn useDepth(k: usize) void {
    const f = depth_formats[k];

    glBindTexture(gl_texture_2d, depth);
    glTexImage2D(gl_texture_2d, 0, f.internal, size[0], size[1], 0, f.format, f.kind, null);
    glFramebufferTexture2D(gl_draw_framebuffer, 0x8D00, gl_texture_2d, depth, 0);
}

fn copyDepth(w: c_int, h: c_int) void {
    glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, 0x0100, 0x2600);
}

fn matchDepth(w: c_int, h: c_int) ?usize {
    while (glGetError() != 0) {}

    for (depth_formats, 0..) |_, k| {
        useDepth(k);

        if (glCheckFramebufferStatus(gl_draw_framebuffer) != 0x8CD5) continue;

        copyDepth(w, h);

        if (glGetError() == 0) return k;
    }

    return null;
}

pub fn capture(material: rl.Material) void {
    fresh = false;
    known = sheets;
    known_n = sheet_n;
    sheet_n = 0;

    if (!on() or refused or !inView()) return;

    rlgl.rlDrawRenderBatchActive();

    const asked = if (size[0] != 0 and (picked[0] != null or picked[1] != null)) probe(material) else null;

    if (asked) |id| glproc.beginConditionalRender(id);

    defer if (asked != null) glproc.endConditionalRender();

    var view: [4]c_int = @splat(0);
    var from: [1]c_int = .{0};

    glGetIntegerv(0x0BA2, &view);
    glGetIntegerv(0x8CA6, &from);

    const w = view[2];
    const h = view[3];
    const source: c_uint = @intCast(from[0]);
    const kind: usize = if (source == 0) 0 else 1;
    const boxed = glIsEnabled(gl_scissor_test) != 0;

    if (w < 8 or h < 8) return;
    if (boxed) rlgl.rlDisableScissorTest();

    rlgl.rlActiveTextureSlot(colour_slot);

    if (fbo == 0) {
        glGenFramebuffers(1, &fbo);
        colour = texture(5, 0x2601, 0x2703);
        depth = texture(1, 0x2600, 0x2600);
    }

    glBindFramebuffer(gl_read_framebuffer, source);
    glBindFramebuffer(gl_draw_framebuffer, fbo);

    if (size[0] != w or size[1] != h) {
        size = .{ w, h };
        glBindTexture(gl_texture_2d, colour);
        glTexImage2D(gl_texture_2d, 0, 0x8058, w, h, 0, 0x1908, 0x1401, null);
        glFramebufferTexture2D(gl_draw_framebuffer, 0x8CE0, gl_texture_2d, colour, 0);
        picked = .{ null, null };
    }

    if (picked[kind]) |k| {
        if (picked[1 - kind]) |other| {
            if (other != k) picked[1 - kind] = null;
        }

        copyDepth(w, h);
    } else {
        picked = .{ null, null };
        picked[kind] = matchDepth(w, h);
    }

    if (picked[kind] == null) {
        std.log.warn("water keeps the plain look: the scene depth cannot be copied", .{});
        refused = true;
    } else {
        glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, 0x4000, 0x2600);
        fresh = true;
    }

    glBindFramebuffer(gl_framebuffer, source);

    if (boxed) rlgl.rlEnableScissorTest();

    glBindTexture(gl_texture_2d, colour);
    if (fresh) glproc.generateMipmap(gl_texture_2d);

    rlgl.rlActiveTextureSlot(depth_slot);
    glBindTexture(gl_texture_2d, depth);
    rlgl.rlActiveTextureSlot(0);
}

pub fn drop() void {
    fresh = false;
}

pub fn send(sh: rl.Shader, view: rlgl.Matrix) void {
    const near: f32 = @floatCast(rlgl.rlGetCullDistanceNear());
    const far: f32 = @floatCast(rlgl.rlGetCullDistanceFar());
    const clip = [4]f32{ near, far, if (fresh) 1 else 0, if (strain.plain) 1 else 0 };
    const slots = [2]c_int{ colour_slot, depth_slot };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableShader(sh.id);
    rlgl.rlSetUniformMatrix(rl.GetShaderLocation(sh, "seaView"), view);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "seaClip"), &clip, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "seaScene"), &slots[0], rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "seaDepth"), &slots[1], rl.SHADER_UNIFORM_INT);
}
