const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");
const gfx = @import("gfx.zig");
const models_mod = @import("models.zig");
const settings = @import("settings.zig");
const strain = @import("strain.zig");

const Vec3 = shared.math.Vec3;

pub const levels = 7;
var used: usize = levels;
var side: i32 = 3584;
const unit: c_int = 22;
const array: c_uint = 0x8C1A;
var finest: f32 = 0.0024;
const pixel: f32 = 0.00178;
const stride = 32;
var half: i32 = 1792;
const refill: i64 = 240 * 1024;
const top: f32 = 600;

const Rect = struct {
    x0: i32 = 0,
    y0: i32 = 0,
    x1: i32 = 0,
    y1: i32 = 0,

    fn eql(a: Rect, b: Rect) bool {
        return a.x0 == b.x0 and a.y0 == b.y0 and a.x1 == b.x1 and a.y1 == b.y1;
    }

    fn within(a: Rect, b: Rect) Rect {
        return .{ .x0 = @max(a.x0, b.x0), .y0 = @max(a.y0, b.y0), .x1 = @min(a.x1, b.x1), .y1 = @min(a.y1, b.y1) };
    }

    fn empty(a: Rect) bool {
        return a.x1 <= a.x0 or a.y1 <= a.y0;
    }

    fn area(a: Rect) i64 {
        return if (a.empty()) 0 else @as(i64, a.x1 - a.x0) * (a.y1 - a.y0);
    }
};

const Level = struct {
    kept: Rect = .{},
    full: bool = false,
    rest: bool = false,
};

pub var painting = false;
pub var usable = false;

var texture: c_uint = 0;
var depth: c_uint = 0;
var frame: c_uint = 0;
var set: [levels]Level = @splat(.{});
var seen: Vec3 = .{};
var pace: f32 = 0;

fn tooFast(k: usize) bool {
    const speed = pace / texel(k);
    const limit: f32 = 130;

    return speed > if (set[k].rest) limit * 0.7 else limit;
}

fn extent(k: usize) f32 {
    const t = texel(k);
    const b = set[k].kept;

    if (b.empty()) return 0;

    const x = seen.x / t;
    const z = seen.z / t;

    return @min(@min(x - @as(f32, @floatFromInt(b.x0)), @as(f32, @floatFromInt(b.x1)) - x), @min(z - @as(f32, @floatFromInt(b.y0)), @as(f32, @floatFromInt(b.y1)) - z));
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
    if (assets.mobile or std.c.getenv("DF_NOPAGES") != null) return false;
    if (shared.maps.battle.current() == null) return gfx.combatMap();

    return settings.map_detail < settings.max_map_detail and !strain.plain;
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
    glproc.texImage3D(array, 0, 0x8058, side, side, @intCast(used), 0, 0x1908, 0x1401, null);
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

    const whole: f32 = @floatFromInt(half - stride * 4);
    var centres: [levels][4]f32 = undefined;
    var first: f32 = @floatFromInt(used);
    var room: f32 = @floatFromInt(half);
    var near: f32 = 1e6;

    for (0..used) |i| {
        const k = used - 1 - i;
        const reach = extent(k);

        if (reach < stride * 2) break;

        first = @floatFromInt(k);

        if (reach < whole) {
            near = (reach - stride) * texel(k);

            break;
        }

        room = @min(room, reach);
    }

    for (&centres, 0..) |*c, k| {
        const t = texel(k);

        c.* = .{ seen.x, seen.z, (room - 8) * t, 1 / (@as(f32, @floatFromInt(side)) * t) };
    }

    if (first >= @as(f32, @floatFromInt(used))) centres[0][2] = 1e-6;

    const span = [4]f32{ finest, first, @floatFromInt(used - 1), near };

    rl.SetShaderValueV(sh, at, &centres, rl.SHADER_UNIFORM_VEC4, levels);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "pageSpan"), &span, rl.SHADER_UNIFORM_VEC4);
}

fn paint(r: *gfx.Renderer, k: usize, rect: Rect) void {
    if (rect.empty()) return;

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
    const wide = t * @as(f32, @floatFromInt(side));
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

    if (shared.maps.battle.current() != null) return @import("bigground.zig").drawPage(r, lo, hi, t / pixel);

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

fn suit(detail: i32) void {
    const want: i32 = if (detail >= settings.max_map_detail) 3584 else if (detail > 0) 2560 else 1792;

    const grain: f32 = if (shared.maps.battle.current() != null) 0.0024 else 0.0024 * 3584 / @as(f32, @floatFromInt(want));

    if (finest != grain) {
        drop();
        finest = grain;
    }

    const count: usize = if (shared.maps.battle.current() != null) 5 else levels;

    if (side == want and used == count) return;

    release();
    used = count;
    side = want;
    half = @divExact(want, 2);
}

pub fn trim() void {
    if (!wanted()) release();
}

pub fn update(r: *gfx.Renderer, eye: Vec3, budget: usize) void {
    if (!wanted() or !r.canPage()) {
        usable = false;

        return;
    }

    suit(@intCast(settings.map_detail));

    if (!make()) return;

    const moved = @min(@max(@abs(eye.x - seen.x), @abs(eye.z - seen.z)), 1);

    pace += (moved - pace) * 0.12;
    seen = eye;

    var left: i64 = @intCast(budget);
    var open = false;
    var had: c_int = 0;
    const post = r.post;

    glGetIntegerv(0x8CA6, &had);

    for (0..used) |i| {
        const k = used - 1 - i;
        const l = &set[k];
        const t = texel(k);

        if (usable and k + 1 < used and tooFast(k)) {
            l.* = .{ .rest = true };

            continue;
        }

        l.rest = false;

        const at = [2]i32{ snap(eye.x, t), snap(eye.z, t) };
        const window = Rect{ .x0 = at[0] - half, .y0 = at[1] - half, .x1 = at[0] + half, .y1 = at[1] + half };

        if (l.full and l.kept.eql(window)) continue;
        if (left <= 0) break;

        var kept = l.kept.within(window);

        var close = @min(@min(at[0] - kept.x0, kept.x1 - at[0]), @min(at[1] - kept.y0, kept.y1 - at[1]));

        if (kept.empty() or close <= 0) {
            kept = .{ .x0 = at[0], .y0 = at[1], .x1 = at[0], .y1 = at[1] };
            close = 0;
            l.full = false;
        }

        var goal = window;

        if (usable and !l.full) {
            close = @divFloor(close, stride) * stride;

            const ahead: i64 = @as(i64, @intFromFloat(@ceil(pace / (t * stride)))) * stride;
            const grow: i32 = @intCast(@max(@divFloor(@divFloor(refill, @max(close, stride * 4) * 8), stride), 1) * stride + ahead);
            const h = close + grow;

            goal = (Rect{ .x0 = @min(kept.x0, at[0] - h), .y0 = @min(kept.y0, at[1] - h), .x1 = @max(kept.x1, at[0] + h), .y1 = @max(kept.y1, at[1] + h) }).within(window);
        }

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

        if (kept.empty()) {
            paint(r, k, goal);
        } else {
            paint(r, k, .{ .x0 = goal.x0, .y0 = kept.y0, .x1 = kept.x0, .y1 = kept.y1 });
            paint(r, k, .{ .x0 = kept.x1, .y0 = kept.y0, .x1 = goal.x1, .y1 = kept.y1 });
            paint(r, k, .{ .x0 = goal.x0, .y0 = goal.y0, .x1 = goal.x1, .y1 = kept.y0 });
            paint(r, k, .{ .x0 = goal.x0, .y0 = kept.y1, .x1 = goal.x1, .y1 = goal.y1 });
        }

        left -= goal.area() - kept.area();
        l.kept = goal;
        l.full = goal.eql(window);

        if (!l.full) break;
    }

    painting = false;
    usable = usable or set[used - 1].full;

    if (!open) return;

    rlgl.rlDisableScissorTest();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableColorBlend();
    r.end();
    r.post = post;
    glBindFramebuffer(0x8D40, @intCast(had));
    rlgl.rlViewport(0, 0, rl.GetRenderWidth(), rl.GetRenderHeight());
}
