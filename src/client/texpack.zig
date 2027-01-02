const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const glproc = @import("glproc.zig");

extern fn glGetIntegerv(name: c_uint, out: *c_int) callconv(.c) void;
extern fn glIsEnabled(cap: c_uint) callconv(.c) u8;
extern fn glEnable(cap: c_uint) callconv(.c) void;
extern fn glDisable(cap: c_uint) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glActiveTexture(unit: c_uint) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glCompressedTexImage2D(target: c_uint, level: c_int, format: c_uint, w: c_int, h: c_int, border: c_int, size: c_int, data: ?*const anyopaque) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glGenFramebuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindFramebuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glFramebufferTexture2D(target: c_uint, slot: c_uint, kind: c_uint, id: c_uint, level: c_int) callconv(.c) void;
extern fn glGenBuffers(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindBuffer(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glBufferData(target: c_uint, size: isize, data: ?*const anyopaque, usage: c_uint) callconv(.c) void;
extern fn glReadPixels(x: c_int, y: c_int, w: c_int, h: c_int, format: c_uint, kind: c_uint, out: ?*anyopaque) callconv(.c) void;
extern fn glGenVertexArrays(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindVertexArray(id: c_uint) callconv(.c) void;
extern fn glDrawArrays(mode: c_uint, first: c_int, count: c_int) callconv(.c) void;
extern fn glViewport(x: c_int, y: c_int, w: c_int, h: c_int) callconv(.c) void;
extern fn glUseProgram(id: c_uint) callconv(.c) void;
extern fn glUniform1i(location: c_int, value: c_int) callconv(.c) void;
extern fn glColorMask(r: u8, g: u8, b: u8, a: u8) callconv(.c) void;

const flat: c_uint = 0x0DE1;
const stack: c_uint = 0x8C1A;
const bc7: c_uint = 0x8E8C;
const pack_buffer: c_uint = 0x88EB;
const unpack_buffer: c_uint = 0x88EC;
const drawn: c_uint = 0x8CA9;
const read: c_uint = 0x8CA8;
const smallest = 64;

const vertex =
    \\#version 330
    \\void main() {
    \\    gl_Position = vec4(vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4.0 - 1.0, 0.0, 1.0);
    \\}
;

const fragment =
    \\uniform int level;
    \\out uvec4 block;
    \\vec4 px[16];
    \\int pick[16];
    \\const float weight[16] = float[16](0.0, 4.0, 9.0, 13.0, 17.0, 21.0, 26.0, 30.0, 34.0, 38.0, 43.0, 47.0, 51.0, 55.0, 60.0, 64.0);
    \\void quantise(vec4 e, bool solid, out uvec4 q, out uint p) {
    \\    vec4 a = clamp(floor(e * 0.5 + 0.5), 0.0, 127.0);
    \\    vec4 b = clamp(floor((e - 1.0) * 0.5 + 0.5), 0.0, 127.0);
    \\    vec4 da = a * 2.0 - e;
    \\    vec4 db = b * 2.0 + 1.0 - e;
    \\    bool odd = solid || dot(db, db) < dot(da, da);
    \\    q = uvec4(odd ? b : a);
    \\    p = odd ? 1u : 0u;
    \\}
    \\float choose(vec4 a, vec4 b, out int found[16]) {
    \\    vec4 span = b - a;
    \\    float size = max(dot(span, span), 1e-4);
    \\    float total = 0.0;
    \\    for (int i = 0; i < 16; i++) {
    \\        int k = int(clamp(floor(dot(px[i] - a, span) / size * 15.0 + 0.5), 0.0, 15.0));
    \\        vec4 off = floor(mix(a, b, weight[k] / 64.0) + 0.5) - px[i];
    \\        found[i] = k;
    \\        total += dot(off, off);
    \\    }
    \\    return total;
    \\}
    \\uint words[4];
    \\void put(uint value, int at, int count) {
    \\    int w = at >> 5;
    \\    int s = at & 31;
    \\    words[w] |= value << uint(s);
    \\    if (s + count > 32) words[w + 1] |= value >> uint(32 - s);
    \\}
    \\void main() {
    \\    ivec2 size = textureSize(source, level).xy;
    \\    ivec2 home = ivec2(gl_FragCoord.xy) * 4;
    \\    vec4 mean = vec4(0.0);
    \\    float least = 255.0;
    \\    for (int i = 0; i < 16; i++) {
    \\        px[i] = floor(grab(min(home + ivec2(i & 3, i >> 2), size - 1)) * 255.0 + 0.5);
    \\        mean += px[i];
    \\        least = min(least, px[i].a);
    \\    }
    \\    mean /= 16.0;
    \\    bool solid = least > 254.5;
    \\    mat4 spread = mat4(0.0);
    \\    for (int i = 0; i < 16; i++) {
    \\        vec4 d = px[i] - mean;
    \\        spread += outerProduct(d, d);
    \\    }
    \\    vec4 axis = spread[0];
    \\    for (int i = 1; i < 4; i++) {
    \\        if (dot(spread[i], spread[i]) > dot(axis, axis)) axis = spread[i];
    \\    }
    \\    axis = dot(axis, axis) > 1e-6 ? normalize(axis) : vec4(0.5);
    \\    for (int i = 0; i < 4; i++) {
    \\        vec4 next = spread * axis;
    \\        axis = dot(next, next) > 1e-6 ? normalize(next) : axis;
    \\    }
    \\    float low = 1e9;
    \\    float high = -1e9;
    \\    for (int i = 0; i < 16; i++) {
    \\        float t = dot(px[i] - mean, axis);
    \\        low = min(low, t);
    \\        high = max(high, t);
    \\    }
    \\    vec4 from = clamp(mean + axis * low, 0.0, 255.0);
    \\    vec4 to = clamp(mean + axis * high, 0.0, 255.0);
    \\    uvec4 best0 = uvec4(0u), best1 = uvec4(0u);
    \\    uint odd0 = 0u, odd1 = 0u;
    \\    float best = 1e20;
    \\    for (int round = 0; round < 2; round++) {
    \\        uvec4 q0, q1;
    \\        uint p0, p1;
    \\        int found[16];
    \\        quantise(from, solid, q0, p0);
    \\        quantise(to, solid, q1, p1);
    \\        float missed = choose(vec4(q0 * 2u + p0), vec4(q1 * 2u + p1), found);
    \\        if (missed < best) {
    \\            best = missed;
    \\            best0 = q0;
    \\            best1 = q1;
    \\            odd0 = p0;
    \\            odd1 = p1;
    \\            for (int i = 0; i < 16; i++) pick[i] = found[i];
    \\        }
    \\        float aa = 0.0, ab = 0.0, bb = 0.0;
    \\        vec4 ax = vec4(0.0), bx = vec4(0.0);
    \\        for (int i = 0; i < 16; i++) {
    \\            float w = weight[found[i]] / 64.0;
    \\            float v = 1.0 - w;
    \\            aa += v * v;
    \\            ab += v * w;
    \\            bb += w * w;
    \\            ax += v * px[i];
    \\            bx += w * px[i];
    \\        }
    \\        float det = aa * bb - ab * ab;
    \\        if (abs(det) < 1e-4) break;
    \\        from = clamp((ax * bb - bx * ab) / det, 0.0, 255.0);
    \\        to = clamp((bx * aa - ax * ab) / det, 0.0, 255.0);
    \\    }
    \\    if (pick[0] > 7) {
    \\        uvec4 q = best0;
    \\        best0 = best1;
    \\        best1 = q;
    \\        uint p = odd0;
    \\        odd0 = odd1;
    \\        odd1 = p;
    \\        for (int i = 0; i < 16; i++) pick[i] = 15 - pick[i];
    \\    }
    \\    for (int i = 0; i < 4; i++) words[i] = 0u;
    \\    put(64u, 0, 7);
    \\    for (int i = 0; i < 4; i++) {
    \\        put(best0[i], 7 + i * 14, 7);
    \\        put(best1[i], 14 + i * 14, 7);
    \\    }
    \\    put(odd0, 63, 1);
    \\    put(odd1, 64, 1);
    \\    put(uint(pick[0]), 65, 3);
    \\    for (int i = 1; i < 16; i++) put(uint(pick[i]), 64 + i * 4, 4);
    \\    block = uvec4(words[0], words[1], words[2], words[3]);
    \\}
;

const flat_head = "#version 330\nuniform sampler2D source;\n#define grab(p) texelFetch(source, p, level)\n";
const stack_head = "#version 330\nuniform sampler2DArray source;\nuniform int layer;\n#define grab(p) texelFetch(source, ivec3(p, layer), level)\n";

const Pass = struct {
    program: rl.Shader,
    level: c_int,
    layer: c_int,
};

const State = enum { unknown, ready, missing };

var state: State = .unknown;
var passes: [2]Pass = undefined;
var frame: c_uint = 0;
var target: c_uint = 0;
var buffer: c_uint = 0;
var points: c_uint = 0;
var target_size = [2]c_int{ 0, 0 };

fn prepare() bool {
    if (state != .unknown) return state == .ready;

    state = .missing;

    if (assets.mobile) return false;

    for ([_][*:0]const u8{ "DF_NOPACK", "DF_PROBEBAKE", "DF_LIGHTBAKE", "DF_GROUNDGEN" }) |name| {
        if (std.c.getenv(name) != null) return false;
    }

    const nothing: [16]u8 = @splat(0);
    var trial: c_uint = 0;

    while (glGetError() != 0) {}

    glGenTextures(1, &trial);
    glBindTexture(flat, trial);
    glCompressedTexImage2D(flat, 0, bc7, 4, 4, 0, 16, &nothing);

    const refused = glGetError() != 0;

    glBindTexture(flat, 0);
    glDeleteTextures(1, &trial);

    if (refused) return false;

    for (&passes, [_][:0]const u8{ flat_head ++ fragment, stack_head ++ fragment }) |*pass, text| {
        const program = rl.LoadShaderFromMemory(vertex, text.ptr);

        if (program.id == 0 or program.id == rlgl.rlGetShaderIdDefault()) return false;

        pass.* = .{ .program = program, .level = rl.GetShaderLocation(program, "level"), .layer = rl.GetShaderLocation(program, "layer") };
    }

    glGenFramebuffers(1, &frame);
    glGenTextures(1, &target);
    glGenBuffers(1, &buffer);
    glGenVertexArrays(1, &points);
    state = .ready;

    return true;
}

fn across(side: c_int, level: c_int) c_int {
    return @max(1, side >> @intCast(level));
}

fn blocks(side: c_int, level: c_int) c_int {
    return @divTrunc(across(side, level) + 3, 4);
}

const Shape = struct {
    kind: c_uint,
    id: c_uint,
    width: c_int,
    height: c_int,
    layers: c_int,
    levels: c_int,

    fn bytes(s: Shape, level: c_int) c_int {
        return blocks(s.width, level) * blocks(s.height, level) * 16;
    }
};

pub fn squeeze(texture: rl.Texture2D) void {
    if (assets.mobile or texture.id == 0 or texture.id == rlgl.rlGetTextureIdDefault()) return;
    if (texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 and texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8) return;
    if (texture.width < smallest or texture.height < smallest) return;

    pack(.{ .kind = flat, .id = texture.id, .width = texture.width, .height = texture.height, .layers = 1, .levels = texture.mipmaps });
}

pub fn squeezeArray(id: c_uint, side: c_int, layers: c_int) void {
    if (assets.mobile or id == 0 or side < smallest) return;

    pack(.{ .kind = stack, .id = id, .width = side, .height = side, .layers = layers, .levels = std.math.log2_int(u32, @intCast(side)) + 1 });
}

fn pack(s: Shape) void {
    var held: c_int = 0;

    rlgl.rlDrawRenderBatchActive();
    glBindTexture(s.kind, s.id);
    glGetTexLevelParameteriv(s.kind, 0, 0x1003, &held);

    if (held == bc7 or !prepare()) {
        glBindTexture(s.kind, 0);

        return;
    }

    const caps = [_]c_uint{ 0x0BE2, 0x0B71, 0x0B44, 0x0C11, 0x809E };
    var was: [caps.len]bool = undefined;
    var draw_frame: c_int = 0;
    var read_frame: c_int = 0;
    var used: c_int = 0;
    var view: [4]c_int = undefined;

    for (caps, &was) |cap, *w| {
        w.* = glIsEnabled(cap) != 0;
        glDisable(cap);
    }

    glGetIntegerv(0x8CA6, &draw_frame);
    glGetIntegerv(0x8CAA, &read_frame);
    glGetIntegerv(0x8B8D, &used);
    glGetIntegerv(0x0BA2, @ptrCast(&view));

    const wide = blocks(s.width, 0);
    const tall = blocks(s.height, 0);

    glActiveTexture(0x84C0);

    if (wide > target_size[0] or tall > target_size[1]) {
        target_size = .{ @max(wide, target_size[0]), @max(tall, target_size[1]) };
        glBindTexture(flat, target);
        glTexImage2D(flat, 0, 0x8D70, target_size[0], target_size[1], 0, 0x8D99, 0x1405, null);
        glTexParameteri(flat, 0x2801, 0x2600);
        glTexParameteri(flat, 0x2800, 0x2600);
        glTexParameteri(flat, 0x813D, 0);
    }

    const pass = &passes[if (s.kind == stack) 1 else 0];

    glBindFramebuffer(drawn, frame);
    glBindFramebuffer(read, frame);
    glFramebufferTexture2D(drawn, 0x8CE0, flat, target, 0);
    glColorMask(1, 1, 1, 1);
    glUseProgram(pass.program.id);
    glBindVertexArray(points);
    glBindTexture(flat, 0);
    glBindTexture(s.kind, s.id);

    var size: usize = 0;

    for (0..@intCast(s.levels)) |k| size += @intCast(s.bytes(@intCast(k)) * s.layers);

    glBindBuffer(pack_buffer, buffer);
    glBufferData(pack_buffer, @intCast(size), null, 0x88EA);

    var at: usize = 0;

    for (0..@intCast(s.levels)) |k| {
        const w = blocks(s.width, @intCast(k));
        const h = blocks(s.height, @intCast(k));

        glViewport(0, 0, w, h);
        glUniform1i(pass.level, @intCast(k));

        for (0..@intCast(s.layers)) |layer| {
            glUniform1i(pass.layer, @intCast(layer));
            glDrawArrays(4, 0, 3);
            glReadPixels(0, 0, w, h, 0x8D99, 0x1405, @ptrFromInt(at));
            at += @intCast(s.bytes(@intCast(k)));
        }
    }

    glBindBuffer(pack_buffer, 0);
    glBindBuffer(unpack_buffer, buffer);
    at = 0;

    for (0..@intCast(s.levels)) |k| {
        const level: c_int = @intCast(k);
        const bytes = s.bytes(level) * s.layers;
        const w = across(s.width, level);
        const h = across(s.height, level);

        if (s.kind == stack) glproc.compressedTexImage3D(stack, level, bc7, w, h, s.layers, bytes, @ptrFromInt(at)) else glCompressedTexImage2D(flat, level, bc7, w, h, 0, bytes, @ptrFromInt(at));

        at += @intCast(bytes);
    }

    glBindBuffer(unpack_buffer, 0);
    glBindTexture(s.kind, 0);
    glBindVertexArray(0);
    glUseProgram(@intCast(used));
    glBindFramebuffer(drawn, @intCast(draw_frame));
    glBindFramebuffer(read, @intCast(read_frame));
    glViewport(view[0], view[1], view[2], view[3]);

    for (caps, was) |cap, w| {
        if (w) glEnable(cap);
    }
}

extern fn glGetTexLevelParameteriv(target: c_uint, level: c_int, name: c_uint, out: *c_int) callconv(.c) void;
