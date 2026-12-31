const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");
const gfx = @import("gfx.zig");
const models_mod = @import("models.zig");

const Vec3 = shared.math.Vec3;

pub const levels = 5;
const side = 3584;
const unit: c_int = 22;
const array: c_uint = 0x8C1A;
const finest: f32 = 0.0024;
const pixel: f32 = 0.00155;
const stride = 32;
const slab = 128;
const top: f32 = 600;

const Level = struct {
    at: [2]i32 = .{ 0, 0 },
    ready: bool = false,
    rows: i32 = 0,
};

pub var painting = false;
pub var usable = false;

var texture: c_uint = 0;
var depth: c_uint = 0;
var frame: c_uint = 0;
var set: [levels]Level = @splat(.{});
var seen: Vec3 = .{};

fn behind(k: usize) f32 {
    const t = texel(k);
    const l = set[k];

    return @max(@abs(@as(f32, @floatFromInt(l.at[0])) * t - seen.x), @abs(@as(f32, @floatFromInt(l.at[1])) * t - seen.z)) / t;
}

extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteFramebuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glGenRenderbuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteRenderbuffers(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindRenderbuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glRenderbufferStorage(target: c_uint, format: c_uint, w: c_int, h: c_int) callconv(.c) void;
extern fn glFramebufferRenderbuffer(target: c_uint, slot: c_uint, kind: c_uint, id: c_uint) callconv(.c) void;
extern fn glFramebufferTextureLayer(target: c_uint, slot: c_uint, id: c_uint, level: c_int, layer: c_int) callconv(.c) void;
extern fn glCheckFramebufferStatus(target: c_uint) callconv(.c) c_uint;
extern fn glGetIntegerv(name: c_uint, out: *c_int) callconv(.c) void;

fn texel(k: usize) f32 {
    return finest * @as(f32, @floatFromInt(@as(u32, 1) << @intCast(k)));
}

pub fn wanted() bool {
    return !assets.mobile and gfx.combatMap() and shared.maps.battle.current() == null and std.c.getenv("DF_NOPAGES") == null;
}

pub fn drop() void {
    set = @splat(.{});
    usable = false;
}

pub fn release() void {
    drop();

    if (texture != 0) glDeleteTextures(1, &texture);
    if (depth != 0) glDeleteRenderbuffers(1, &depth);
    if (frame != 0) glDeleteFramebuffers(1, &frame);

    texture = 0;
    depth = 0;
    frame = 0;
}

fn make() bool {
    if (texture != 0) return true;

    rlgl.rlActiveTextureSlot(unit);
    glGenTextures(1, &texture);
    glBindTexture(array, texture);
    glproc.texImage3D(array, 0, 0x8058, side, side, levels, 0, 0x1908, 0x1401, null);
    glTexParameteri(array, 0x2801, 0x2601);
    glTexParameteri(array, 0x2800, 0x2601);
    glTexParameteri(array, 0x2802, 0x2901);
    glTexParameteri(array, 0x2803, 0x2901);
    glTexParameteri(array, 0x813D, 0);
    glTexParameteri(array, 0x84FE, 8);
    rlgl.rlActiveTextureSlot(0);

    glGenRenderbuffers(1, &depth);
    glBindRenderbuffer(0x8D41, depth);
    glRenderbufferStorage(0x8D41, 0x81A6, side, side);
    glBindRenderbuffer(0x8D41, 0);
    glGenFramebuffers(1, &frame);
    glBindFramebuffer(0x8D40, frame);
    glFramebufferRenderbuffer(0x8D40, 0x8D00, 0x8D41, depth);
    glFramebufferTextureLayer(0x8D40, 0x8CE0, texture, 0, 0);

    const ok = glCheckFramebufferStatus(0x8D40) == 0x8CD5;

    glBindFramebuffer(0x8D40, 0);

    if (!ok) release();

    return ok;
}

pub fn bind() void {
    if (texture == 0) return;

    rlgl.rlActiveTextureSlot(unit);
    glBindTexture(array, texture);
}

pub fn attach(sh: rl.Shader) void {
    if (assets.mobile) return;

    const at = rl.GetShaderLocation(sh, "groundPages");

    if (at >= 0) rl.SetShaderValue(sh, at, &unit, rl.SHADER_UNIFORM_INT);
}

pub fn send(sh: rl.Shader) void {
    const at = rl.GetShaderLocation(sh, "pageAt[0]");

    if (at < 0) return;

    var centres: [levels][4]f32 = undefined;
    var first: f32 = levels;

    for (0..levels) |i| {
        const k = levels - 1 - i;

        if (!set[k].ready or behind(k) > stride * 3) break;

        first = @floatFromInt(k);
    }

    var slack: f32 = 0;

    for (set, 0..) |l, k| {
        const t = texel(k);

        if (@as(f32, @floatFromInt(k)) < first) continue;

        for (0..2, [2]f32{ seen.x, seen.z }) |axis, v| slack = @max(slack, @abs(@as(f32, @floatFromInt(l.at[axis])) * t - v) / t);
    }

    for (&centres, 0..) |*c, k| {
        const t = texel(k);

        c.* = .{ seen.x, seen.z, (side / 2 - 8 - slack) * t, 1 / (side * t) };
    }

    if (first >= levels) centres[0][2] = 1e-6;

    const span = [4]f32{ finest, first, levels - 1, 0.125 };

    rl.SetShaderValueV(sh, at, &centres, rl.SHADER_UNIFORM_VEC4, levels);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "pageSpan"), &span, rl.SHADER_UNIFORM_VEC4);
}

const Rect = struct { x0: i32, y0: i32, x1: i32, y1: i32 };

fn paint(r: *gfx.Renderer, k: usize, rect: Rect) void {
    var ty = @divFloor(rect.y0, side);

    while (ty * side < rect.y1) : (ty += 1) {
        var tx = @divFloor(rect.x0, side);

        while (tx * side < rect.x1) : (tx += 1) {
            const x0 = @max(rect.x0, tx * side) - tx * side;
            const x1 = @min(rect.x1, (tx + 1) * side) - tx * side;
            const y0 = @max(rect.y0, ty * side) - ty * side;
            const y1 = @min(rect.y1, (ty + 1) * side) - ty * side;

            if (x1 <= x0 or y1 <= y0) continue;

            tile(r, k, .{ tx, ty }, .{ .x0 = x0, .y0 = y0, .x1 = x1, .y1 = y1 });
        }
    }
}

fn tile(r: *gfx.Renderer, k: usize, at: [2]i32, rect: Rect) void {
    const t = texel(k);
    const wide = t * side;
    const x = @as(f32, @floatFromInt(at[0])) * wide;
    const z = @as(f32, @floatFromInt(at[1])) * wide;

    rlgl.rlDrawRenderBatchActive();
    glFramebufferTextureLayer(0x8D40, 0x8CE0, texture, 0, @intCast(k));
    rlgl.rlEnableScissorTest();
    rlgl.rlScissor(rect.x0, rect.y0, rect.x1 - rect.x0, rect.y1 - rect.y0);
    rlgl.rlClearColor(0, 0, 0, 0);
    rlgl.rlClearScreenBuffers();
    rlgl.rlSetMatrixModelview(.{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 });
    rlgl.rlSetMatrixProjection(.{
        .m0 = 2 / wide,
        .m12 = -1 - 2 * x / wide,
        .m9 = 2 / wide,
        .m13 = -1 - 2 * z / wide,
        .m6 = -1 / top,
        .m15 = 1,
    });

    const lo = [2]f32{ x + @as(f32, @floatFromInt(rect.x0)) * t, z + @as(f32, @floatFromInt(rect.y0)) * t };
    const hi = [2]f32{ x + @as(f32, @floatFromInt(rect.x1)) * t, z + @as(f32, @floatFromInt(rect.y1)) * t };

    for (models_mod.chunks) |c| {
        const fine = c.hi.triangleCount > 0;
        const ground = if (fine) c.hi else c.lo;
        const box = if (fine) c.hi_bounds else c.lo_bounds;

        if (ground.triangleCount == 0) continue;
        if (box.max.x < lo[0] or box.min.x > hi[0] or box.max.z < lo[1] or box.min.z > hi[1]) continue;

        r.drawPage(ground, t / pixel);
    }
}

fn snap(v: f32, t: f32) i32 {
    return @as(i32, @intFromFloat(@round(v / (t * stride)))) * stride;
}

pub fn update(r: *gfx.Renderer, eye: Vec3, budget: usize) void {
    if (!wanted() or !r.canPage()) {
        usable = false;

        return;
    }

    if (!make()) return;

    seen = eye;

    var left: i64 = @intCast(budget);
    var open = false;
    var had: c_int = 0;
    const post = r.post;

    glGetIntegerv(0x8CA6, &had);

    for (0..levels) |i| {
        const k = levels - 1 - i;
        const l = &set[k];
        const t = texel(k);
        const next = [2]i32{ snap(eye.x, t), snap(eye.z, t) };
        const dx = next[0] - l.at[0];
        const dy = next[1] - l.at[1];

        if (l.ready and dx == 0 and dy == 0) continue;
        if (left <= 0) break;

        if (!open) {
            open = true;
            painting = true;
            r.post = false;
            glBindFramebuffer(0x8D40, frame);
            rlgl.rlViewport(0, 0, side, side);
            rlgl.rlEnableScissorTest();
            rlgl.rlScissor(0, 0, 1, 1);
            r.begin(.{ .position = .{ .x = eye.x, .y = eye.y, .z = eye.z }, .target = .{ .x = eye.x + 1, .y = eye.y, .z = eye.z }, .up = .{ .x = 0, .y = 1, .z = 0 }, .fovy = 60, .projection = rl.CAMERA_PERSPECTIVE }, r.sea_time);
            rlgl.rlDisableColorBlend();
            rlgl.rlDisableBackfaceCulling();
        }

        if (!l.ready or @abs(dx) >= side / 2 or @abs(dy) >= side / 2) {
            if (l.ready or l.rows == 0) l.* = .{ .at = next };

            while (l.rows < side and left > 0) : (l.rows += slab) {
                const y = l.at[1] - side / 2 + l.rows;

                paint(r, k, .{ .x0 = l.at[0] - side / 2, .y0 = y, .x1 = l.at[0] + side / 2, .y1 = y + slab });
                left -= side * slab;
            }

            l.ready = l.rows >= side;

            continue;
        }

        const box = Rect{ .x0 = next[0] - side / 2, .y0 = next[1] - side / 2, .x1 = next[0] + side / 2, .y1 = next[1] + side / 2 };

        if (dx > 0) paint(r, k, .{ .x0 = box.x1 - dx, .y0 = box.y0, .x1 = box.x1, .y1 = box.y1 });
        if (dx < 0) paint(r, k, .{ .x0 = box.x0, .y0 = box.y0, .x1 = box.x0 - dx, .y1 = box.y1 });
        if (dy > 0) paint(r, k, .{ .x0 = box.x0, .y0 = box.y1 - dy, .x1 = box.x1, .y1 = box.y1 });
        if (dy < 0) paint(r, k, .{ .x0 = box.x0, .y0 = box.y0, .x1 = box.x1, .y1 = box.y0 - dy });

        left -= side * @as(i64, @intCast(@abs(dx) + @abs(dy)));
        l.at = next;
    }

    painting = false;
    usable = set[levels - 1].ready;

    if (!open) return;

    rlgl.rlDisableScissorTest();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableColorBlend();
    r.end();
    r.post = post;
    glBindFramebuffer(0x8D40, @intCast(had));
    rlgl.rlViewport(0, 0, rl.GetRenderWidth(), rl.GetRenderHeight());
}
