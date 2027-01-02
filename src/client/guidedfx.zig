const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const rl = @import("raylib");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const trail = @import("smoketrail.zig");

const math = shared.math;
const Vec3 = math.Vec3;

pub const Look = enum { missile, jet_missile, boost, coast, flare, black, damage, tip, debris, shard };

pub const View = struct { eye: Vec3, forward: Vec3, right: Vec3, up: Vec3, sun: Vec3, project: [16]f32, size: [2]f32, far: f32 = 52000, light: [3]f32 = .{ 1, 1, 1 }, clouds: bool = true };

pub const Cell = enum(u8) { puff_a, puff_b, puff_c, puff_d, glow, plume, streak, sheet, jet_envelope, jet_core, jet_nozzle, splash, ring, shard_a, shard_b, shard_c };

pub const Book = enum(u8) { none, burst_a, burst_b, burst_c, burn };

pub const trail_count = 160;

pub var own_trail: usize = trail_count;
pub var lag: f32 = 0;
pub var film = false;

const Bend = struct { id: usize = trail_count, end: f32 = 0, span: f32 = 1, shift: Vec3 = .{} };

var bent: Bend = .{};

pub fn fed(id: usize) f32 {
    return trails[id].fed;
}

pub fn stamp() f32 {
    return clock;
}

pub fn rewind(end: f32, back: f32) void {
    lag = @max(1e-4, clock - end + back);
}

pub fn bend(id: usize, end: f32, span: f32, shift: Vec3) void {
    bent = .{ .id = id, .end = end, .span = @max(span, 0.01), .shift = shift };
}

pub fn eased(v: f32) f32 {
    return smooth(0, 1, v);
}

fn seen() f32 {
    return clock - lag;
}

fn curved(p: Point) Point {
    var out = p;

    out.at = p.at.add(bent.shift.scale(eased((p.born - bent.end + bent.span) / bent.span)));

    return out;
}

const point_count = 128;
const puff_count = if (lean) 1024 else 2048;
const sprite_count = 6144;
const bins = 256;
const cell_px = 128;
const atlas_w = cell_px * 4;
const atlas_h = cell_px * 4;
const book_from = 32;
pub const burst_frames = 32;
pub const burn_frames = 32;
pub const nowhere: f32 = -1e9;
const cells = @typeInfo(Cell).@"enum".field_names.len;

const Shape = struct {
    space: f32,
    life: f32,
    from: f32,
    to: f32,
    grow: f32,
    tint: [3]f32,
    late: [3]f32,
    alpha: f32,
    fade: f32,
    shade: f32,
    heat: f32 = 0,
    heat_for: f32 = 0,
    wild: f32 = 0,
    detail: u32 = 8,
    reach: f32 = 14000,
    blow: f32 = 0,
};

pub var wind: Vec3 = .{};

const lean = assets.mobile;
const fine: u32 = if (lean) 4 else 8;
const corners = 8;
const budget: f32 = 2;

fn shape(look: Look) Shape {
    return switch (look) {
        .missile => .{ .space = 42, .life = 7.5, .from = 1.5, .to = 8.5, .grow = 4.2, .tint = .{ 1, 1, 1 }, .late = .{ 0.93, 0.95, 0.98 }, .alpha = 0.92, .fade = 0.42, .shade = 0.5, .wild = 0.32 },
        .jet_missile => .{ .space = 22, .life = 6, .from = 0.73, .to = 10.5, .grow = 3, .tint = .{ 1, 0.97, 0.91 }, .late = .{ 0.85, 0.89, 0.95 }, .alpha = 0.9, .fade = 0.4, .shade = 0.71, .wild = 0.45, .detail = if (lean) 2 else 4, .blow = 1 },
        .boost => .{ .space = 16, .life = 13, .from = 0.7, .to = 7.6, .grow = 4.4, .tint = .{ 0.97, 0.95, 0.92 }, .late = .{ 0.84, 0.86, 0.9 }, .alpha = 0.9, .fade = 0.25, .shade = 0.78, .heat = 0.85, .heat_for = 0.085, .wild = 0.42, .detail = fine, .reach = 6000, .blow = 1 },
        .coast => .{ .space = 12, .life = 4, .from = 0.2, .to = 1.6, .grow = 3, .tint = .{ 0.6, 0.6, 0.61 }, .late = .{ 0.75, 0.76, 0.78 }, .alpha = 0.3, .fade = 0.1, .shade = 0.6, .wild = 0.4, .detail = 4, .reach = 2500, .blow = 1 },
        .flare => .{ .space = 5, .life = 4.6, .from = 0.3, .to = 2.6, .grow = 3, .tint = .{ 0.98, 0.96, 0.93 }, .late = .{ 0.82, 0.83, 0.86 }, .alpha = 0.62, .fade = 0.15, .shade = 0.6, .heat = 0.9, .heat_for = 0.1, .wild = 0.5, .detail = fine, .reach = 4000, .blow = 1 },
        .shard => .{ .space = 4, .life = 2.4, .from = 0.22, .to = 1.5, .grow = 2.4, .tint = .{ 0.3, 0.28, 0.27 }, .late = .{ 0.55, 0.55, 0.57 }, .alpha = 0.6, .fade = 0.1, .shade = 0.7, .heat = 1, .heat_for = 0.09, .wild = 0.3, .detail = 2, .reach = 2500, .blow = 1 },
        .black => .{ .space = 16, .life = 9, .from = 2.8, .to = 15, .grow = 3.4, .tint = .{ 0.13, 0.12, 0.115 }, .late = .{ 0.34, 0.34, 0.35 }, .alpha = 0.94, .fade = 0.4, .shade = 0.8, .heat = 1, .heat_for = 0.42, .wild = 0.8, .detail = 4, .blow = 0.8 },
        .damage => .{ .space = 22, .life = 2.6, .from = 0.9, .to = 5, .grow = 2, .tint = .{ 0.3, 0.3, 0.31 }, .late = .{ 0.55, 0.56, 0.58 }, .alpha = 0.6, .fade = 0.25, .shade = 0.7, .wild = 0.6, .reach = 5000, .blow = 0.6 },
        .tip => .{ .space = 17, .life = 1.7, .from = 0.13, .to = 0.5, .grow = 1.6, .tint = .{ 1, 1, 1 }, .late = .{ 1, 1, 1 }, .alpha = 0.62, .fade = 0.2, .shade = 0, .detail = 1, .reach = 2600 },
        .debris => .{ .space = 12, .life = 3.4, .from = 0.55, .to = 3.6, .grow = 2.4, .tint = .{ 0.2, 0.19, 0.18 }, .late = .{ 0.42, 0.42, 0.43 }, .alpha = 0.7, .fade = 0.3, .shade = 0.7, .heat = 0.8, .heat_for = 0.12, .wild = 0.6, .detail = 8, .reach = 4500, .blow = 0.6 },
    };
}

const Point = struct { at: Vec3 = .{}, drift: Vec3 = .{}, born: f32 = 0, strength: f32 = 0, joined: bool = false };

const Trail = struct {
    wide: f32 = 1,
    look: Look = .missile,
    points: [point_count]Point = undefined,
    next: u32 = 0,
    len: u32 = 0,
    head: Vec3 = .{},
    fed: f32 = -1,
    strength: f32 = 0,
    broken: bool = true,
};

pub const Puff = struct {
    at: Vec3,
    vel: Vec3,
    drag: f32 = 1.5,
    lift: f32 = 0,
    age: f32 = 0,
    life: f32,
    from: f32,
    to: f32,
    tint: [3]f32,
    late: [3]f32,
    alpha: f32 = 1,
    heat: f32 = 0,
    shade: f32 = 0.7,
    cell: Cell = .puff_a,
    turn: f32 = 0,
    spin: f32 = 0,
    axial: f32 = 0,
    stay: f32 = 0,
    lamp: f32 = 0,
    blow: f32 = 0,
    glow: f32 = 0,
    book: Book = .none,
    first: f32 = 0,
    last: f32 = 47,
    pace: f32 = 0.69,
    flip: bool = false,
    floor: f32 = nowhere,
    tilt: [2]f32 = .{ 0, 0 },
    root: [2]f32 = .{ 0, 0 },
    bounce: f32 = 0,
    hold: f32 = 0.4,
};

const Sprite = extern struct { center: [4]f32, axis: [4]f32, tint: [4]u8, extra: [4]u8, more: [4]u8 = .{ 0, 254, 128, 128 } };

var trails: [trail_count]Trail = @splat(.{});
var puffs: [puff_count]Puff = undefined;
var puff_live: usize = 0;
var sprites: [sprite_count]Sprite = undefined;
var sorted: [sprite_count]Sprite = undefined;
var keys: [sprite_count]u8 = undefined;
var used: usize = 0;
var clock: f32 = 0;
var dice: u32 = 0x9e3779b9;
var eye: Vec3 = .{};

var program: gl.Id = 0;
var near_program: gl.Id = 0;
var rims: [cells * corners / 2][4]f32 = undefined;
var near_locs: [5]c_int = @splat(-1);
var mask_program: gl.Id = 0;
var atlas: gl.Id = 0;
var book: gl.Id = 0;
var array: gl.Id = 0;
var stream: gl.Id = 0;
var quads: gl.Id = 0;
var blank: gl.Id = 0;
var locs: [5]c_int = @splat(-1);
var mask_locs: [4]c_int = @splat(-1);
pub var ready = false;

const over_lib =
    \\uniform sampler2D cover;
    \\uniform sampler2D reach;
    \\uniform highp vec4 screen;
    \\vec4 cloudAt(highp float dist) {
    \\    highp vec2 p = gl_FragCoord.xy * screen.xy;
    \\    vec4 over = texture(cover, p);
    \\    if (over.a < 0.004) return vec4(0.0);
    \\    highp vec2 far = texture(reach, p).rg / max(over.a, 0.004);
    \\    far = far * far * screen.z;
    \\    return over * smoothstep(far.x, far.y * 1.12 + 60.0, dist);
    \\}
    \\
;

const open_lib =
    \\vec4 cloudAt(highp float dist) {
    \\    return vec4(0.0);
    \\}
    \\
;

const square_lib =
    \\vec2 cornerOf(float cell) {
    \\    return vec2(gl_VertexID == 1 || gl_VertexID == 2 ? 1.0 : -1.0, gl_VertexID >= 2 ? 1.0 : -1.0);
    \\}
    \\
;

const rim_lib =
    \\uniform vec4 rims[64];
    \\vec2 cornerOf(float cell) {
    \\    int i = int(cell) * 8 + gl_VertexID;
    \\    vec4 two = rims[i / 2];
    \\    return (i & 1) == 0 ? two.xy : two.zw;
    \\}
    \\
;

const vs =
    \\layout(location = 0) in highp vec4 center;
    \\layout(location = 1) in highp vec4 axis;
    \\layout(location = 2) in vec4 tint;
    \\layout(location = 3) in vec4 extra;
    \\layout(location = 4) in vec4 more;
    \\uniform highp mat4 project;
    \\uniform highp vec4 view[4];
    \\out highp vec3 uvd;
    \\#ifndef GL_ES
    \\out highp vec2 later;
    \\#endif
    \\out float low;
    \\out vec4 ink;
    \\flat out vec4 look;
    \\flat out vec4 turn;
    \\highp vec2 leaf(float n, highp vec2 at) {
    \\    if (n < 96.0) return (vec2(mod(n, 8.0), floor(n / 8.0)) + at) * vec2(0.125, 1.0 / 14.0);
    \\    n -= 96.0;
    \\    return (vec2(mod(n, 16.0), 12.0 + floor(n / 16.0)) + at) * vec2(0.0625, 1.0 / 14.0);
    \\}
    \\void main() {
    \\    highp vec3 p = center.xyz;
    \\    float cell = floor(extra.x * 255.0 + 0.5);
    \\    bool paged = cell > 31.5;
    \\    vec2 c = paged ? vec2(gl_VertexID == 1 || gl_VertexID == 2 ? 1.0 : -1.0, gl_VertexID >= 2 ? 1.0 : -1.0) : cornerOf(cell);
    \\    vec2 at = c * 0.5 + 0.5;
    \\    float side = cell > 31.5 && extra.w > 0.5 ? -1.0 : 1.0;
    \\    if (paged) c.x *= side * (cell > 127.5 ? 0.42 : 1.0);
    \\    vec2 spin = axis.w > 1000.0 ? vec2(1.0, 0.0) : vec2(cos(axis.w), sin(axis.w));
    \\    if (dot(axis.xyz, axis.xyz) > 0.0001) {
    \\        highp vec3 across = normalize(cross(axis.xyz, p) + vec3(0.00001));
    \\        if (axis.w > 1000.0) across = normalize(vec3(mod(axis.w, 256.0), mod(floor(axis.w / 256.0), 256.0), floor(axis.w / 65536.0)) - 127.5);
    \\        p += axis.xyz * c.y + across * c.x * center.w;
    \\        spin = vec2(1.0, 0.0);
    \\    } else {
    \\        vec2 q = vec2(c.x * spin.x - c.y * spin.y, c.x * spin.y + c.y * spin.x) * center.w;
    \\        p += view[0].xyz * q.x + view[1].xyz * q.y;
    \\    }
    \\    low = more.y > 0.99 ? 4.0 : (more.y * 2.0 - 1.0 + (p.y - center.y - dot(more.zw * 3.984375 - 2.0, p.xz - center.xz)) / center.w) * 5.0;
    \\    uvd = vec3((vec2(mod(cell, 4.0), floor(cell / 4.0)) + at) * 0.25, length(p));
    \\    if (paged) {
    \\        at = vec2(at.x, 1.0 - at.y) * 0.985 + 0.0075;
    \\        uvd.xy = leaf(cell - 32.0, at);
    \\    }
    \\#ifndef GL_ES
    \\    later = paged ? leaf(cell == 159.0 ? 96.0 : cell == 63.0 || cell == 95.0 || cell == 127.0 ? cell - 32.0 : cell - 31.0, at) : uvd.xy;
    \\#endif
    \\    ink = tint;
    \\    look = paged ? vec4(extra.xyz, 0.0) : extra;
    \\    turn = vec4(spin, side, paged ? more.x : -1.0);
    \\    gl_Position = project * vec4(p, 1.0);
    \\}
    \\
;

const fs =
    \\in highp vec3 uvd;
    \\#ifndef GL_ES
    \\in highp vec2 later;
    \\#endif
    \\in float low;
    \\in vec4 ink;
    \\flat in vec4 look;
    \\flat in vec4 turn;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D atlas;
    \\uniform sampler2D book;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    vec4 t;
    \\    bool paged = turn.w > -0.5;
    \\    if (paged) {
    \\#ifndef GL_ES
    \\        t = mix(texture(book, uvd.xy), texture(book, later), turn.w);
    \\#else
    \\        t = texture(book, uvd.xy);
    \\#endif
    \\    } else t = texture(atlas, uvd.xy);
    \\    float a = t.a * ink.a * clamp(low * 0.5 - 0.7 * (1.0 - t.g), 0.0, 1.0);
    \\    vec2 n = (t.rg * 2.0 - 1.0) * vec2(turn.z, 1.0);
    \\    n = vec2(n.x * turn.x - n.y * turn.y, n.x * turn.y + n.y * turn.x);
    \\    float lit = clamp(0.5 + 0.62 * dot(n, view[2].xy) + 0.22 * view[2].z, 0.0, 1.0);
    \\    vec3 dim = paged ? mix(vec3(0.17, 0.19, 0.24), vec3(1.6, 1.47, 1.3), clamp(0.18 + 0.94 * (0.84 * dot(n, view[2].xy) + sqrt(max(0.0, 1.0 - dot(n, n))) * view[2].z), 0.0, 1.0)) * (0.35 + 0.65 * min(1.0, t.b * 2.5)) : mix(vec3(0.52, 0.58, 0.68), vec3(1.08, 1.05, 1.0), lit);
    \\    vec3 c = ink.rgb * mix(vec3(1.0), dim, look.z) * mix(view[3].rgb, vec3(1.0), look.w);
    \\    float h = clamp(look.y * (paged ? 1.667 * t.b - 0.667 : 0.52 + 1.05 * t.b), 0.0, 1.0);
    \\    vec3 fire = vec3(1.0, 0.86, 0.6) * smoothstep(0.62, 1.0, h) + vec3(1.0, 0.42, 0.08) * smoothstep(0.12, 0.62, h) + vec3(0.42, 0.06, 0.01) * smoothstep(0.0, 0.25, h);
    \\    if (paged) {
    \\        float g = h * h;
    \\        fire = vec3(min(1.0, 1.7 * h), 0.98 * g * sqrt(h), 0.82 * g * g * g * h);
    \\        if (look.x > 0.5) {
    \\            float heat = smoothstep(0.05, 0.90, h);
    \\            fire = mix(vec3(0.72, 0.14, 0.024), vec3(1.0, 0.52, 0.065), smoothstep(0.0, 0.48, heat));
    \\            fire = mix(fire, vec3(1.0, 0.965, 0.61), smoothstep(0.36, 0.96, heat));
    \\            a *= 0.56 + 0.44 * smoothstep(0.01, 0.32, h);
    \\        }
    \\        c += vec3(0.2, 0.045, 0.008) * look.y * look.y * (1.0 - min(0.8, 2.0 * t.b));
    \\    }
    \\    float pure = step(0.99, look.w);
    \\    c = mix(c, fire, smoothstep(paged ? 0.0 : 0.02, 0.41, h) * (1.0 - pure));
    \\    vec4 o = vec4(min(c, vec3(1.0)) * a, a * (1.0 - look.w));
    \\    vec4 over = cloudAt(uvd.z);
    \\    color = vec4(o.rgb * (1.0 - over.a), o.a * (1.0 - over.a));
    \\}
    \\
;

const mask_vs =
    \\uniform highp mat4 project;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    vec2 c = vec2(gl_VertexID == 1 || gl_VertexID == 2 || gl_VertexID == 4 ? 1.0 : -1.0, gl_VertexID == 2 || gl_VertexID == 4 || gl_VertexID == 5 ? 1.0 : -1.0);
    \\    highp vec3 p = view[3].xyz + (view[0].xyz * c.x + view[1].xyz * c.y) * view[3].w;
    \\    gl_Position = project * vec4(p, 1.0);
    \\}
    \\
;

const mask_fs =
    \\layout(location = 0) out vec4 color;
    \\uniform highp vec4 view[4];
    \\void main() {
    \\    color = cloudAt(length(view[3].xyz) - view[3].w);
    \\}
    \\
;

fn proc(comptime name: []const u8, comptime T: type) *const T {
    if (@import("builtin").os.tag == .windows) return @extern(*const *const T, .{ .name = "glad_" ++ name }).*;

    return @extern(*const T, .{ .name = name });
}

fn blendOver(on: bool) void {
    proc("glBlendFunc", fn (c_uint, c_uint) callconv(.c) void)(if (on) 1 else 0x0302, 0x0303);
}

fn refill(bytes: []const u8) void {
    gl.bindBuffer(gl.vertices, stream);
    proc("glBufferData", fn (c_uint, isize, ?*const anyopaque, c_uint) callconv(.c) void)(gl.vertices, sprite_count * @sizeOf(Sprite), null, 0x88e0);
    proc("glBufferSubData", fn (c_uint, isize, isize, ?*const anyopaque) callconv(.c) void)(gl.vertices, 0, @intCast(bytes.len), bytes.ptr);
}

pub fn load(gpa: std.mem.Allocator) void {
    if (ready) return;

    trail.load(gpa);

    const corner_lib = if (lean) rim_lib else square_lib;

    book = openBook();
    program = gl.program(&.{ corner_lib, vs }, &.{ over_lib, fs });
    near_program = if (lean) gl.program(&.{ corner_lib, vs }, &.{ open_lib, fs }) else 0;
    mask_program = gl.program(&.{mask_vs}, &.{ over_lib, mask_fs });

    if (program == 0 or mask_program == 0) return;

    gl.use(program);
    gl.set1i(gl.locate(program, "atlas"), 0);
    gl.set1i(gl.locate(program, "book"), 1);
    gl.set1i(gl.locate(program, "cover"), 2);
    gl.set1i(gl.locate(program, "reach"), 3);

    for ([_][*:0]const u8{ "project", "view", "screen" }, 0..) |name, i| {
        locs[i] = gl.locate(program, name);
        mask_locs[i] = gl.locate(mask_program, name);
    }

    if (near_program != 0) {
        gl.use(near_program);
        gl.set1i(gl.locate(near_program, "atlas"), 0);
        gl.set1i(gl.locate(near_program, "book"), 1);

        for ([_][*:0]const u8{ "project", "view", "screen" }, 0..) |name, i| near_locs[i] = gl.locate(near_program, name);
    }

    gl.use(mask_program);
    gl.set1i(gl.locate(mask_program, "cover"), 2);
    gl.set1i(gl.locate(mask_program, "reach"), 3);
    gl.use(0);

    const pixels = gpa.alloc(u8, atlas_w * atlas_h * 4) catch return;

    defer gpa.free(pixels);

    gl.aside(pixels, paintAtlas);

    if (lean) {
        traceRims(pixels);

        for ([_]gl.Id{ program, near_program }) |id| {
            if (id == 0) continue;

            gl.use(id);
            gl.set4(gl.locate(id, "rims"), &rims);
        }

        gl.use(0);
    }

    atlas = gl.genTexture();
    gl.bind(0, gl.flat, atlas);
    gl.image2(gl.flat, gl.rgba8, atlas_w, atlas_h, gl.rgba, gl.byte, pixels.ptr);
    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, false);
    gl.param(gl.flat, 0x813d, 4);
    gl.bind(0, gl.flat, 0);
    blank = gl.genArray();
    array = gl.genArray();
    gl.array(array);
    stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(sprites[0..1]));

    const wide = @sizeOf(Sprite);

    gl.attribute(0, 4, 0x1406, false, wide, 0);
    gl.attribute(1, 4, 0x1406, false, wide, 16);
    gl.attribute(2, 4, gl.byte, true, wide, 32);
    gl.attribute(3, 4, gl.byte, true, wide, 36);
    gl.attribute(4, 4, gl.byte, true, wide, 40);

    for (0..5) |i| gl.divisor(@intCast(i), 1);

    quads = gl.buffer(gl.indices, std.mem.sliceAsBytes(&fan));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
    ready = true;
    reset();
}

fn openBook() gl.Id {
    var name: [512]u8 = undefined;
    var size: c_int = 0;
    const raw = rl.LoadFileData(assets.file(&name, if (lean) "textures/blast.etc" else "textures/blast.bc7").ptr, &size) orelse return 0;

    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];
    const head = etc.header(data) orelse return 0;
    const fault = proc("glGetError", fn () callconv(.c) c_uint);
    const send = proc("glCompressedTexImage2D", fn (c_uint, c_int, c_uint, c_int, c_int, c_int, c_int, ?*const anyopaque) callconv(.c) void);
    var id = gl.genTexture();
    var w: c_int = head.width;
    var h: c_int = head.height;

    for (0..8) |_| {
        if (fault() == 0) break;
    }

    gl.bind(0, gl.flat, id);

    for (0..head.mips) |k| {
        const bytes = etc.level(data, k) orelse break;

        send(gl.flat, @intCast(k), if (lean) 0x9278 else 0x8e8c, w, h, 0, @intCast(bytes.len), bytes.ptr);
        w = @max(1, @divTrunc(w, 2));
        h = @max(1, @divTrunc(h, 2));
    }

    gl.filter(gl.flat, true, false);
    gl.param(gl.flat, 0x813d, head.mips - 1);
    gl.bind(0, gl.flat, 0);

    if (fault() != 0) gl.dropTexture(&id);

    return id;
}

pub fn drop() void {
    ready = false;
    trail.drop();
    gl.dropTexture(&atlas);
    gl.dropTexture(&book);
    gl.dropProgram(&program);
    gl.dropProgram(&near_program);
    gl.dropProgram(&mask_program);
    gl.dropArray(&array);
    gl.dropArray(&blank);
    gl.dropBuffer(&stream);
    gl.dropBuffer(&quads);
}

pub fn reset() void {
    trail.reset();

    for (&trails) |*t| {
        t.len = 0;
        t.fed = -1;
        t.broken = true;
    }

    puff_live = 0;
    used = 0;
    clock = 0;
    lag = 0;
    film = false;
    bent = .{};
    wind = .{};
}

fn lattice(x: i32, y: i32, period: i32, seed: u32) f32 {
    const a: u32 = @bitCast(@mod(x, period));
    const b: u32 = @bitCast(@mod(y, period));

    return hash(a *% 374761393 +% b *% 668265263 +% seed *% 2246822519);
}

fn hash(n: u32) f32 {
    var h = n;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;
    h = h *% 2654435769;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216;
}

fn noise(x: f32, y: f32, period: i32, seed: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    const fx = x - @floor(x);
    const fy = y - @floor(y);
    const u = fx * fx * (3 - 2 * fx);
    const v = fy * fy * (3 - 2 * fy);
    const top = std.math.lerp(lattice(ix, iy, period, seed), lattice(ix + 1, iy, period, seed), u);
    const low = std.math.lerp(lattice(ix, iy + 1, period, seed), lattice(ix + 1, iy + 1, period, seed), u);

    return std.math.lerp(top, low, v);
}

fn layered(x: f32, y: f32, period: i32, seed: u32) f32 {
    var sum: f32 = 0;
    var part: f32 = 0.5;
    var k: f32 = 1;
    var p = period;

    for (0..4) |i| {
        sum += part * noise(x * k, y * k, p, seed +% @as(u32, @intCast(i)) * 71);
        k *= 2;
        p *= 2;
        part *= 0.5;
    }

    return sum / 0.9375;
}

fn blob(u: f32, v: f32, seed: u32) f32 {
    var top: f32 = 0;

    for (0..13) |i| {
        const k = seed *% 97 +% @as(u32, @intCast(i)) *% 13;
        const a = hash(k) * std.math.tau;
        const d = if (i == 0) 0 else 0.16 + 0.42 * hash(k + 1);
        const size = if (i == 0) 0.6 else 0.2 + 0.2 * hash(k + 2);
        const dx = (u - @cos(a) * d) / size;
        const dy = (v - @sin(a) * d) / size;
        const left = 1 - dx * dx - dy * dy;

        if (left > 0) top = @max(top, @sqrt(left) * size);
    }

    const rough = layered((u + 1) * 3.2, (v + 1) * 3.2, 64, seed) - 0.5;

    return top + rough * 0.3 * @min(1, top * 5);
}

fn smooth(a: f32, b: f32, v: f32) f32 {
    const k = math.clamp01((v - a) / (b - a));

    return k * k * (3 - 2 * k);
}

fn byteOf(v: f32) u8 {
    return @intFromFloat(math.clamp01(v) * 255);
}

fn paintAtlas(out: []u8) void {
    for (0..atlas_h) |py| {
        for (0..atlas_w) |px| {
            const cell = px / cell_px + py / cell_px * 4;
            const u = (@as(f32, @floatFromInt(px % cell_px)) + 0.5) / cell_px * 2 - 1;
            const v = (@as(f32, @floatFromInt(py % cell_px)) + 0.5) / cell_px * 2 - 1;
            const d = @sqrt(u * u + v * v);
            const o = out[(py * atlas_w + px) * 4 ..][0..4];

            switch (cell) {
                0...3 => {
                    const seed: u32 = @intCast(cell * 5 + 3);
                    const e: f32 = 0.035;
                    const h = blob(u, v, seed);
                    const nx = (blob(u - e, v, seed) - blob(u + e, v, seed)) / (2 * e);
                    const ny = (blob(u, v - e, seed) - blob(u, v + e, seed)) / (2 * e);
                    const nl = 1 / @sqrt(nx * nx + ny * ny + 0.7);
                    const edge = 1 - smooth(0.74, 0.97, d);

                    o.* = .{ byteOf(0.5 + 0.5 * nx * nl), byteOf(0.5 + 0.5 * ny * nl), byteOf(smooth(0.18, 0.62, h) * (0.2 + 1.3 * layered((u + 1) * 4, (v + 1) * 4, 64, seed + 40))), byteOf(smooth(0.0, 0.5, h) * edge) };
                },
                4 => {
                    const k = @max(0, 1 - d);

                    o.* = .{ 128, 128, byteOf(k), byteOf(k * k * 0.75 + smooth(0.72, 1, k) * 0.6) };
                },
                5 => {
                    const along = (v + 1) * 0.5;
                    const wide = 0.62 * (1 - along * 0.72) + 0.05;
                    const across = @abs(u) / wide;
                    const rings = 0.72 + 0.28 * @cos(along * 27) * (1 - along);
                    const body = @max(0, 1 - across * across);
                    const core = std.math.pow(f32, body, 1.5) * (1 - smooth(0.35, 1, along)) * smooth(0, 0.05, along);

                    o.* = .{ 128, 128, byteOf(core * rings), byteOf(core * rings) };
                },
                6 => {
                    const across = @max(0, 1 - u * u * 1.6);
                    const along = smooth(-1, 0.6, v) * (1 - smooth(0.8, 1, v));

                    o.* = .{ 128, 128, byteOf(across * along), byteOf(std.math.pow(f32, across, 1.5) * along) };
                },
                7 => {
                    const across = @max(0, 1 - u * u * 1.05);
                    const wisps = layered((u + 1) * 1.6, (v + 1) * 0.7, 64, 91);
                    const ends = smooth(-1, -0.7, v) * (1 - smooth(0.7, 1, v));

                    o.* = .{ byteOf(0.5 + u * 0.3), byteOf(0.62), byteOf(across), byteOf(across * (0.4 + 0.6 * across) * ends * (0.62 + 0.38 * smooth(0.25, 0.65, wisps))) };
                },
                8, 9 => {
                    const core = cell == 9;
                    const along = (v + 1) * 0.5;
                    const swirl = layered((u + 1) * 1.7, along * 6, 64, 179);
                    const wander = (swirl - 0.46) * along * (if (core) @as(f32, 0.065) else 0.24);
                    const width = if (core) 0.83 - along * 0.40 else 0.83 + 0.13 * smooth(0, 0.22, along) - 0.6 * along * along;
                    const across = @abs(u - wander) / width;
                    const edge = 1 - smooth(if (core) 0.03 else 0.14, 1, across);
                    const cell_wave = 0.5 + 0.5 * @cos((along - 0.045 - 0.055 * across) * (33 - 4 * along));
                    const compression = 0.68 + 0.32 * cell_wave * cell_wave;
                    const ends = smooth(0.0, 0.045, along) * (1 - smooth(if (core) 0.15 else 0.22, 0.98, along));
                    const grain = std.math.lerp(1, 0.29 + 0.95 * swirl, if (core) 0.25 else 0.20 + 0.7 * along);
                    const alpha = ends * edge * (if (core) compression * grain else grain * (0.9 + 0.1 * compression));

                    o.* = .{ 128, 128, byteOf(alpha), byteOf(alpha) };
                },
                10 => {
                    const hot = 1 - smooth(0.08, 0.7, d);
                    const lip = smooth(0.46, 0.69, d) * (1 - smooth(0.75, 0.92, d));
                    const broken = layered((u + 1) * 3, (v + 1) * 3, 64, 521);
                    const alpha = (0.94 * hot + 0.38 * lip) * (0.67 + 0.42 * broken);

                    o.* = .{ 128, 128, byteOf(alpha), byteOf(alpha) };
                },
                11 => {
                    const du = u + 0.5 * (layered((u + 1) * 1.5, (v + 1) * 1.5, 64, 603) - 0.5);
                    const dv = v + 0.5 * (layered((u + 1) * 1.5, (v + 1) * 1.5, 64, 617) - 0.5);
                    const away = @sqrt(du * du + dv * dv);
                    const drops = layered((u + 1) * 12, (v + 1) * 9, 64, 641);
                    const ropes = 1 - @abs(2 * layered((u + 1) * 5.5, (v + 1) * 3.2, 64, 691) - 1);
                    const least = 0.44 + 0.36 * away;
                    const wet = smooth(least, least + 0.24, 0.68 * drops + 0.32 * ropes) * (0.9 - 0.3 * away);
                    const haze = 0.35 * drops * (1 - smooth(0, 0.8, away));

                    o.* = .{ 128, 128, 0, byteOf((wet + haze) * (1 - smooth(0.8, 1, d))) };
                },
                12 => {
                    const broken = layered((u + 1) * 5, (v + 1) * 5, 64, 733);
                    const wall = smooth(0.52, 0.86, d) * (1 - smooth(0.88, 0.99, d));
                    const alpha = wall * (0.45 + 0.9 * broken);

                    o.* = .{ byteOf(0.5 + u * 0.4), byteOf(0.5 + v * 0.4), byteOf(alpha), byteOf(alpha) };
                },
                13...15 => {
                    const seed: u32 = @intCast(cell * 31);
                    const turn = std.math.atan2(v, u) / std.math.tau + 0.5;
                    const k = turn * 7;
                    const a = hash(seed +% @as(u32, @intFromFloat(@floor(k))) % 7);
                    const b = hash(seed +% (@as(u32, @intFromFloat(@floor(k))) + 1) % 7);
                    const reach = (0.34 + 0.6 * (a + (b - a) * (k - @floor(k)))) * (0.55 + 0.45 * @abs(@cos(turn * std.math.tau + hash(seed + 9) * 6)));
                    const tone = 0.35 + 0.5 * hash(seed +% @as(u32, @intFromFloat(@floor(k))) % 7 + 40);

                    o.* = .{ byteOf(tone), byteOf(0.4 + 0.3 * a), 128, byteOf(1 - smooth(reach * 0.88, reach, d)) };
                },
                else => o.* = .{ 128, 128, 0, 0 },
            }
        }
    }
}

const fan = if (lean) [_]u16{ 0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5, 0, 5, 6, 0, 6, 7 } else [_]u16{ 0, 1, 2, 0, 2, 3 };

fn traceRims(pixels: []const u8) void {
    for (0..cells) |cell| {
        var reach: [corners]f32 = @splat(0);

        for (0..cell_px) |y| {
            for (0..cell_px) |x| {
                const px = (cell / 4 * cell_px + y) * atlas_w + cell % 4 * cell_px + x;

                if (pixels[px * 4 + 3] < 4) continue;

                const u = (@as(f32, @floatFromInt(x)) + 0.5) / cell_px * 2 - 1;
                const v = (@as(f32, @floatFromInt(y)) + 0.5) / cell_px * 2 - 1;

                for (&reach, 0..) |*r, i| {
                    const way = compass(i);

                    r.* = @max(r.*, u * way[0] + v * way[1] + 0.03);
                }
            }
        }

        for (0..corners) |i| {
            const a = compass(i);
            const b = compass(i + 1);
            const area = a[0] * b[1] - a[1] * b[0];
            const p = reach[i];
            const q = reach[(i + 1) % corners];
            const n = cell * corners + i;

            rims[n / 2][n % 2 * 2] = std.math.clamp((p * b[1] - q * a[1]) / area, -1, 1);
            rims[n / 2][n % 2 * 2 + 1] = std.math.clamp((a[0] * q - b[0] * p) / area, -1, 1);
        }
    }
}

fn compass(i: usize) [2]f32 {
    const turn = @as(f32, @floatFromInt(i)) / corners * std.math.tau;

    return .{ @cos(turn), @sin(turn) };
}

fn onScreen(mid: f32, half: f32) f32 {
    return @max(0, @min(1, mid + half) - @max(-1, mid - half)) * 0.5;
}

fn covers(s: *const Sprite, m: *const [16]f32) f32 {
    const c = s.center;

    if (s.axis[0] != 0 or s.axis[1] != 0 or s.axis[2] != 0) return 0;

    const w = m[3] * c[0] + m[7] * c[1] + m[11] * c[2] + m[15];

    if (w < 0.1) return 0;

    const x = (m[0] * c[0] + m[4] * c[1] + m[8] * c[2] + m[12]) / w;
    const y = (m[1] * c[0] + m[5] * c[1] + m[9] * c[2] + m[13]) / w;
    const wide = @sqrt(m[0] * m[0] + m[4] * m[4] + m[8] * m[8]) * c[3] / w;
    const tall = @sqrt(m[1] * m[1] + m[5] * m[5] + m[9] * m[9]) * c[3] / w;

    return onScreen(x, wide) * onScreen(y, tall) * 0.7;
}

fn thin(m: *const [16]f32) void {
    for (0..3) |_| {
        var sum: f32 = 0;

        for (sprites[0..used]) |*s| sum += covers(s, m);

        covered = sum;

        if (sum <= budget) return;

        const less = @max(0.6, @sqrt(budget / sum));

        for (sprites[0..used]) |*s| s.center[3] *= 1 + (less - 1) * smooth(0.01, 0.12, covers(s, m));
    }
}

pub var covered: f32 = 0;

pub fn now() f32 {
    return clock;
}

pub fn luck() f32 {
    dice = dice *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(dice >> 8)) / 16777216;
}

fn swing() f32 {
    return luck() * 2 - 1;
}

fn anyWay() Vec3 {
    const v = Vec3{ .x = swing(), .y = swing(), .z = swing() };

    return if (v.length() < 0.05) .{ .y = 1 } else v.normalize();
}

pub fn feed(id: usize, look: Look, at: Vec3, drift: Vec3, strength: f32) void {
    if (id >= trail_count) return;

    const t = &trails[id];
    const space = shape(look).space;

    if (t.look != look or clock - t.fed > 0.2 or t.len == 0) t.broken = true;

    t.look = look;
    t.fed = clock;
    t.head = at;
    t.strength = strength;

    if (t.broken) {
        push(t, .{ .at = at, .drift = drift, .born = clock, .strength = strength });
        t.broken = false;

        return;
    }

    var last = t.points[(t.next + point_count - 1) % point_count];
    var gap = at.sub(last.at);
    var d = gap.length();
    var guard: usize = 0;

    while (d >= space and guard < 24) : (guard += 1) {
        const k = space / d;

        last = .{ .at = last.at.add(gap.scale(k)), .drift = drift, .born = last.born + (clock - last.born) * k, .strength = last.strength + (strength - last.strength) * k, .joined = true };
        push(t, last);
        gap = at.sub(last.at);
        d = gap.length();
    }
}

pub fn widen(id: usize, wide: f32) void {
    if (id < trail_count) trails[id].wide = wide;
}

pub fn cut(id: usize) void {
    if (id < trail_count) trails[id].broken = true;
}

fn push(t: *Trail, p: Point) void {
    t.points[t.next % point_count] = p;
    t.next = (t.next + 1) % (point_count * 4096);
    t.len = @min(t.len + 1, point_count);
}

var ground: f32 = nowhere;
pub var tilt: [2]f32 = .{ 0, 0 };

fn steep(k: f32) u8 {
    return @intFromFloat(std.math.clamp(128 + 64 * k, 0, 255));
}

fn sunk(p: Puff) f32 {
    tilt = p.tilt;

    if (p.floor == nowhere) return nowhere;

    return p.floor + p.tilt[0] * (p.at.x - p.root[0]) + p.tilt[1] * (p.at.z - p.root[1]);
}

pub fn tiltAt(at: Vec3) [2]f32 {
    const h = shared.terrain.height(at.x, at.z);

    if ((shared.terrain.waterSurface(at.x, at.z) orelse nowhere) > h) return .{ 0, 0 };

    return .{ std.math.clamp((shared.terrain.height(at.x + 1, at.z) - h), -1.9, 1.9), std.math.clamp((shared.terrain.height(at.x, at.z + 1) - h), -1.9, 1.9) };
}

pub fn floorAt(at: Vec3, reach: f32) f32 {
    const floor = @max(shared.terrain.height(at.x, at.z), shared.terrain.waterSurface(at.x, at.z) orelse nowhere);

    return if (at.y - floor > reach * 2 + 6 or at.y < floor - reach) nowhere else floor;
}

pub fn puff(given: Puff) void {
    var p = given;

    if (p.axial == 0 and p.bounce == 0) {
        const floor = floorAt(p.at, p.to);

        if (floor != nowhere) {
            p.floor = floor;
            p.tilt = tiltAt(p.at);
            p.root = .{ p.at.x, p.at.z };
        }
    }

    if (puff_live == puff_count) {
        puffs[@intFromFloat(luck() * (puff_count - 1))] = p;

        return;
    }

    puffs[puff_live] = p;
    puff_live += 1;
}

fn open(at: Vec3, age: f32) f32 {
    if (film) return smooth(1.5, 9, at.sub(eye).length());

    return 1 - smooth(0.5, 1.7, age) * (1 - smooth(34, 95, at.sub(eye).length()));
}

fn snug(half: f32, d: f32, room: f32) f32 {
    return @min(half * (0.35 + 0.65 * room), @max(0.5, d * 0.17));
}

fn gust(at: Vec3) Vec3 {
    const a = @sin(at.z * 0.043 + at.y * 0.031 + clock * 0.5);
    const b = @sin(at.x * 0.051 - at.y * 0.027 + clock * 0.63);

    return .{ .x = wind.x + 1.5 * a, .y = 0.5 + 0.9 * @sin(at.x * 0.037 + at.z * 0.029 + 1.7), .z = wind.z + 1.5 * b };
}

pub fn flicker(seed: f32) f32 {
    return 0.5 + 0.28 * @sin(seen() * 71 + seed * 5.1) + 0.22 * @sin(seen() * 117 + seed * 2.3);
}

pub fn step(dt: f32) void {
    clock += dt;
    trail.wind = wind;
    trail.step(dt);

    const windy = wind.x != 0 or wind.z != 0;

    for (&trails) |*t| {
        const s = shape(t.look);
        const life = s.life;
        const blow = s.blow;

        while (t.len > 0 and clock - t.points[(t.next + point_count - t.len) % point_count].born > life) t.len -= 1;

        for (0..t.len) |i| {
            const p = &t.points[(t.next + point_count - 1 - i) % point_count];

            p.at = p.at.add(p.drift.scale(dt * @exp(-(clock - p.born) * 1.4)));

            if (windy and blow > 0) p.at = p.at.add(gust(p.at).scale(blow * dt * @min(1, (clock - p.born) * 0.7)));
        }
    }

    var i: usize = 0;

    while (i < puff_live) {
        const p = &puffs[i];

        p.age += dt;

        if (p.age < 0) {
            i += 1;

            continue;
        }

        if (p.age >= p.life) {
            puff_live -= 1;
            puffs[i] = puffs[puff_live];

            continue;
        }

        p.vel = p.vel.scale(@exp(-p.drag * dt));
        p.vel.y += p.lift * dt;
        p.at = p.at.add(p.vel.scale(dt));

        if (p.bounce > 0 and p.at.y < p.floor and p.vel.y < 0) {
            p.at.y = p.floor;
            p.vel = .{ .x = p.vel.x * 0.62, .y = -p.vel.y * p.bounce, .z = p.vel.z * 0.62 };
        }

        if (p.blow > 0) p.at = p.at.add(gust(p.at).scale(p.blow * dt * @min(1, p.age * 0.8)));

        p.turn += p.spin * dt;
        i += 1;
    }
}

pub fn spark(at: Vec3, vel: Vec3) void {
    puff(.{ .at = at, .vel = vel, .drag = 0.4, .life = 0.1, .from = 1.3, .to = 2.6, .tint = .{ 1, 0.85, 0.55 }, .late = .{ 1, 0.6, 0.3 }, .shade = 0, .cell = .glow });

    for (0..3) |i| {
        const out = anyWay();

        puff(.{ .at = at, .vel = vel.add(out.scale(30 + 60 * luck())), .drag = 1.4, .life = 0.18 + 0.2 * luck(), .from = 0.1, .to = 0.03, .tint = .{ 1, 0.85, 0.55 }, .late = .{ 1, 0.5, 0.2 }, .shade = 0, .cell = .streak, .axial = 0.03 });

        if (i == 0) puff(.{ .at = at, .vel = vel.scale(0.7), .drag = 2, .life = 0.7, .from = 0.8, .to = 3, .tint = .{ 0.4, 0.4, 0.4 }, .late = .{ 0.6, 0.6, 0.62 }, .alpha = 0.55, .cell = .puff_b, .turn = luck() * 6 });
    }
}

pub var gaze: ?[2]Vec3 = null;

pub fn parted(at: Vec3, r: f32) f32 {
    const line = gaze orelse return 1;
    const way = line[1].sub(line[0]);
    const k = at.sub(line[0]).dot(way) / @max(0.01, way.dot(way));

    if (k <= 0 or k >= 0.94) return 1;

    return std.math.lerp(0.08, 1, smooth(r * 0.45, r * 1.4 + 1.5, at.distance(line[0].add(way.scale(k)))));
}

pub fn put(at: Vec3, whole: f32, axis: Vec3, turn: f32, tint: [4]f32, cell: Cell, heat: f32, shade: f32, glow: f32) void {
    if (gaze == null or heat > 0) return lay(at, whole, axis, turn, tint, cell, heat, shade, glow);

    lay(at, whole, axis, turn, .{ tint[0], tint[1], tint[2], tint[3] * parted(at, whole) }, cell, heat, shade, glow);
}

fn lay(at: Vec3, whole: f32, axis: Vec3, turn: f32, tint: [4]f32, cell: Cell, heat: f32, shade: f32, glow: f32) void {
    if (used == sprite_count or tint[3] <= 0.004) return;

    const size = whole + axis.length();

    if (!gfx.sphereVisible(at, size)) return;

    const rel = at.sub(eye);
    const d = rel.length();
    const round = @backingInt(cell) < 4 and axis.length() == 0;
    const half = if (lean and round) @min(whole, @max(0.5, d * 0.42)) else whole;
    const near = if (heat > 0) math.clamp01((d - half * 0.9) / (half * 0.9 + 3)) else math.clamp01((d - half * 0.55) / (half * 0.7 + 1));

    if (near <= 0) return;

    sprites[used] = .{
        .center = .{ rel.x, rel.y, rel.z, half },
        .axis = .{ axis.x, axis.y, axis.z, turn },
        .tint = .{ byteOf(tint[0]), byteOf(tint[1]), byteOf(tint[2]), byteOf(tint[3] * near) },
        .extra = .{ @backingInt(cell), byteOf(heat), byteOf(shade), byteOf(@max(glow, 0.9 * heat * (1 - near))) },
        .more = .{ 0, if (ground == nowhere) 254 else byteOf(math.clamp01(0.5 + 0.5 * (at.y - ground) / half)), steep(tilt[0]), steep(tilt[1]) },
    };
    keys[used] = @intFromFloat(std.math.clamp(@log2(@max(1, d)) * 18, 0, bins - 1));
    used += 1;
}

pub fn page(at: Vec3, whole: f32, turn: f32, tint: [4]f32, sheet_of: Book, frame: f32, heat: f32, shade: f32, flip: bool, floor: f32) void {
    if (used == sprite_count or tint[3] <= 0.004 or !gfx.sphereVisible(at, whole * 1.2)) return;

    if (book == 0) return put(at, whole * 0.8, .{}, turn, tint, .puff_a, heat * (if (sheet_of == .burn) 0.8 else math.clamp01(1 - frame / 20)), shade, 0);

    const rel = at.sub(eye);
    const d = rel.length();
    const near = math.clamp01((d - whole * 0.35) / (whole * 0.5 + 1)) * (if (heat > 0) @as(f32, 1) else parted(at, whole));

    if (near <= 0) return;

    const spot = if (sheet_of == .burn) frame else 31 * std.math.pow(f32, math.clamp01(frame / 47), 0.625);
    const leaf: f32 = @floor(spot);
    const from: f32 = switch (sheet_of) {
        .none, .burst_a => 0,
        .burst_b => burst_frames,
        .burst_c => burst_frames * 2,
        .burn => burst_frames * 3,
    };
    const top: f32 = if (sheet_of == .burn) burn_frames - 1 else burst_frames - 1;
    const rest = if (floor == nowhere) 1 else math.clamp01(0.5 + 0.5 * (at.y - floor) / whole);

    sprites[used] = .{
        .center = .{ rel.x, rel.y, rel.z, whole },
        .axis = .{ 0, 0, 0, turn },
        .tint = .{ byteOf(tint[0]), byteOf(tint[1]), byteOf(tint[2]), byteOf(tint[3] * near) },
        .extra = .{ @intFromFloat(book_from + from + std.math.clamp(leaf, 0, top)), byteOf(heat), byteOf(shade), if (flip) 255 else 0 },
        .more = .{ byteOf(spot - leaf), byteOf(rest), steep(tilt[0]), steep(tilt[1]) },
    };
    keys[used] = @intFromFloat(std.math.clamp(@log2(@max(1, d)) * 18, 0, bins - 1));
    used += 1;
}

pub fn flatRing(at: Vec3, along: Vec3, across: Vec3, radius: f32, tint: [3]f32, alpha: f32) void {
    put(at, radius, along.scale(radius), packedSide(across), .{ tint[0], tint[1], tint[2], alpha }, .ring, 0, 0.35, 0);
}

fn packedSide(side: Vec3) f32 {
    const s = side.normalize();

    return @floor((s.z + 1) * 127.4) * 65536 + @floor((s.y + 1) * 127.4) * 256 + @floor((s.x + 1) * 127.4);
}

pub fn jetNozzle(at: Vec3, up: Vec3, side: Vec3, radius: f32, heat: f32) void {
    put(at, radius, up.scale(radius), packedSide(side), .{ 1, 0.63 + 0.36 * heat, 0.24 + 0.72 * heat, 0.16 + 0.78 * heat }, .jet_nozzle, 0, 0, 0.86);
}

pub fn sheet(at: Vec3, axis: Vec3, side: Vec3, half: f32, tint: [3]f32, alpha: f32, shade: f32) void {
    put(at, half, axis, packedSide(side), .{ tint[0], tint[1], tint[2], alpha }, .sheet, 0, shade, 0);
}

pub fn putOver(at: Vec3, whole: f32, turn: f32, tint: [4]f32, cell: Cell, shade: f32, floor: f32) void {
    ground = floor;
    tilt = .{ 0, 0 };
    put(at, whole, .{}, turn, tint, cell, 0, shade, 0);
    ground = nowhere;
}

pub fn lightOver(at: Vec3, size: f32, tint: [3]f32, alpha: f32, floor: f32) void {
    ground = floor;
    light(at, size, tint, alpha);
    ground = nowhere;
}

pub fn light(at: Vec3, size: f32, tint: [3]f32, alpha: f32) void {
    put(at, size, .{}, 0, .{ tint[0], tint[1], tint[2], alpha }, .glow, 0, 0, 1);
}

pub fn pool(at: Vec3, span: f32, tint: [3]f32, alpha: f32) void {
    put(at, span, .{ .x = span }, packedSide(.{ .z = 1 }), .{ tint[0], tint[1], tint[2], alpha }, .glow, 0, 0, 1);
}

pub fn streak(at: Vec3, axis: Vec3, half: f32, tint: [3]f32, alpha: f32) void {
    const least = at.sub(eye).length() * 0.0011;

    put(at, @max(half, least), axis, 0, .{ tint[0], tint[1], tint[2], alpha * @min(1, half / least * 1.6) }, .streak, 0, 0, 1);
}

pub fn plume(from: Vec3, axis: Vec3, half: f32, tint: [3]f32, alpha: f32) void {
    put(from.add(axis.scale(0.5)), half, axis.scale(0.5), 0, .{ tint[0], tint[1], tint[2], alpha }, .plume, 0, 0, 1);
}

fn mixed(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn drawTrail(t: *const Trail, id: usize) void {
    if (t.len < 2) return;

    const s = shape(t.look);
    var i: u32 = t.len;

    while (i >= 2) : (i -= 1) {
        const a = t.points[(t.next + point_count - i) % point_count];
        const b = t.points[(t.next + point_count - i + 1) % point_count];

        if (b.joined) segment(t, s, a, b, (t.next + point_count - i) % point_count, id);
    }

    const last = t.points[(t.next + point_count - 1) % point_count];

    if (lag > 0 or clock - t.fed < 0.05) segment(t, s, last, .{ .at = t.head, .born = if (lag > 0) t.fed else clock, .strength = t.strength, .joined = true }, (t.next + point_count - 1) % point_count, id);
}

fn segment(t: *const Trail, s: Shape, from: Point, to: Point, index: u32, id: usize) void {
    if (lag > 0 and from.born >= seen()) return;

    var a = from;
    var b = to;

    if (lag > 0) {
        if (id == bent.id) {
            a = curved(a);
            b = curved(b);
        }

        if (b.born > seen()) {
            const k = (seen() - a.born) / @max(1e-4, b.born - a.born);

            b.at = a.at.lerp(b.at, k);
            b.strength = a.strength + (b.strength - a.strength) * k;
            b.born = seen();
        }
    }

    const span = b.at.sub(a.at);
    const mid = a.at.add(span.scale(0.5));
    const d = mid.sub(eye).length();

    if (d > s.reach or !gfx.sphereVisible(mid, span.length() * 0.5 + s.to)) return;

    if (t.look == .tip) {
        const age = seen() - (a.born + b.born) * 0.5;
        const k = math.clamp01(age / s.life);
        const alpha = s.alpha * (a.strength + b.strength) * 0.5 * (1 - k) * math.clamp01((s.reach - d) / 600);
        const half = @max(s.from + (s.to - s.from) * k, d * 0.0007);

        put(mid, half, span.scale(0.53), 0, .{ 1, 1, 1, alpha }, .sheet, 0, 0, 0);

        return;
    }

    const step_want = @max(s.space / @as(f32, @floatFromInt(s.detail)), d * 0.008);
    var pieces: u32 = 1;

    while (pieces < s.detail and s.space / @as(f32, @floatFromInt(pieces)) > step_want * 1.42) pieces *= 2;

    var skip: u32 = 1;

    while (@as(f32, @floatFromInt(skip)) * s.space * 1.42 < step_want and skip < 8) skip *= 2;

    if (index % skip != 0) return;

    const length = span.length();
    const real = @min(pieces, @max(1, @as(u32, @intFromFloat(@ceil(length / s.space * @as(f32, @floatFromInt(pieces)))))));
    const far = @min(1, (s.reach - d) / (s.reach * 0.15));
    const stride = s.space / @as(f32, @floatFromInt(pieces));
    const along = if (length > 0.01) span.scale(1 / length) else Vec3{ .y = 1 };

    for (0..real) |n| {
        const k = (@as(f32, @floatFromInt(n)) + 0.5) / @as(f32, @floatFromInt(pieces));

        if (k > 1) break;

        const age = seen() - (a.born + (b.born - a.born) * k);

        if (age > s.life) continue;

        const seed = index *% 64 +% @as(u32, @intCast(n * (s.detail / pieces))) +% @as(u32, @intCast(id)) *% 9176;
        const r0 = hash(seed);
        const r1 = hash(seed +% 77);
        const r2 = hash(seed +% 154);
        const grown = 1 - @exp(-age * 2.6 / s.grow);
        const cover: f32 = if (skip > 1) @floatFromInt(skip) else @floatFromInt(s.detail / pieces);
        const room = if (t.look == .boost) open(a.at.add(span.scale(k)), age) else 1;

        if (room < 0.04) continue;

        const full = (s.from + (s.to - s.from) * grown) * t.wide * (0.8 + 0.45 * r0) * (1 + 0.16 * @log2(cover));
        const half = if (t.look == .boost) snug(full, d, room) else full;
        const off = Vec3{ .x = r0 - 0.5, .y = r1 - 0.5, .z = r2 - 0.5 };
        const at = a.at.add(span.scale(k)).add(off.scale(half * s.wild * 1.3));
        const strength = a.strength + (b.strength - a.strength) * k;
        const fade = 1 - smooth(s.fade, 1, age / s.life);
        const fresh = math.clamp01(age * 14);
        const tint = mixed(s.tint, s.late, math.clamp01(age / s.life * 1.6));
        const heat = if (s.heat_for > 0) s.heat * math.clamp01(1 - age / s.heat_for) else 0;
        const clear = if (id == own_trail and !film) smooth(45, 130, d) else room;
        const alpha = s.alpha * strength * fade * far * clear * (0.35 + 0.65 * fresh);
        const cell: Cell = @fromBackingInt(@as(u8, @intFromFloat(r2 * 3.99)));

        if (t.look == .black or t.look == .damage or t.look == .debris) {
            const warm = if (s.heat_for > 0) math.clamp01(1 - age / (s.heat_for * 2.2)) else 0;
            const frame = 34 - 28 * warm + 9 * age / s.life;

            page(at, half * 1.2, r1 * std.math.tau, .{ tint[0], tint[1], tint[2], alpha }, @fromBackingInt(@as(u8, @intFromFloat(1 + r2 * 2.99))), frame, 0.95 * @sqrt(warm), 1, r0 < 0.5, nowhere);

            continue;
        }

        const joined = s.blow == 1 and half < stride * 1.05 and @abs(at.sub(eye).normalize().dot(along)) < 0.94;
        const axis = if (joined) along.scale(@max(half, stride * 1.15) * (if (r0 > 0.5) @as(f32, 1) else -1)) else Vec3{};

        put(at, half, axis, if (joined) 0 else r1 * std.math.tau, .{ tint[0], tint[1], tint[2], alpha }, cell, heat, s.shade, 0);
    }
}

pub fn collect(from: Vec3) void {
    used = 0;
    eye = from;

    for (&trails, 0..) |*t, i| drawTrail(t, i);

    for (puffs[0..puff_live]) |live| {
        if (live.age < lag) continue;

        var p = live;

        if (lag > 0) {
            p.age -= lag;
            p.at = p.at.sub(p.vel.scale(lag));
        }

        const k = p.age / p.life;
        const room = if (p.blow > 0) @max(p.stay, open(p.at, p.age)) else 1;

        if (room < 0.04) continue;

        const full = p.from + (p.to - p.from) * (1 - (1 - k) * (1 - k));
        const size = if (p.blow > 0) snug(full, p.at.sub(eye).length(), @max(room, @min(1, p.stay * 2))) else full;
        const near = if (p.lamp > 0) math.clamp01(1 - p.age / p.lamp) else 0;
        const tint = mixed(mixed(p.tint, p.late, @min(1, k * 1.5)), .{ 1, 0.88, 0.58 }, @min(1, near * 2.2));
        const lit = p.cell == .glow or p.cell == .streak;
        const alpha = p.alpha * (if (lit) 1 - k else 1 - smooth(p.hold, 1, k)) * room;

        if (p.book != .none) {
            const frame = if (p.book == .burn) @mod(p.first + p.age * 27, burn_frames) else p.first + (p.last - p.first) * std.math.pow(f32, k, p.pace);

            page(p.at, size, p.turn, .{ tint[0], tint[1], tint[2], alpha * math.clamp01(0.4 + p.age * 12) }, p.book, frame, if (p.book == .burn) p.heat else @min(1, p.heat * (1 - smooth(0.2, 0.65, k)) * (1 + 0.2 * @exp(-p.age * 22))), p.shade, p.flip, sunk(p));

            continue;
        }

        ground = if (p.axial > 0) nowhere else sunk(p);
        put(p.at, size, if (p.axial > 0) p.vel.scale(p.axial) else .{}, p.turn, .{ tint[0], tint[1], tint[2], alpha }, p.cell, p.heat * math.clamp01(1 - if (p.glow > 0) p.age / p.glow else k * 1.35), p.shade * (1 - 0.8 * near), if (lit) 1 else 0.75 * near);
        ground = nowhere;
    }
}

pub fn drawn() usize {
    return used + trail.drawn();
}

fn frameOf(id: gl.Id, at: *const [5]c_int, v: View, last: [4]f32) void {
    gl.use(id);
    gl.setMatrix(at[0], &v.project);
    gl.set4(at[1], &.{ .{ v.right.x, v.right.y, v.right.z, 0 }, .{ v.up.x, v.up.y, v.up.z, 0 }, .{ v.sun.dot(v.right), v.sun.dot(v.up), -v.sun.dot(v.forward), 0 }, last });
    gl.set4(at[2], &.{.{ 1 / v.size[0], 1 / v.size[1], v.far, 0 }});
}

pub fn veil(v: View, spots: []const [4]f32) void {
    if (!ready or spots.len == 0) return;

    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.depthWrites(false);
    gl.depthTest(0x0204);
    blendOver(true);
    gl.array(blank);

    for (spots) |s| {
        const rel = Vec3{ .x = s[0] - v.eye.x, .y = s[1] - v.eye.y, .z = s[2] - v.eye.z };
        const behind = rel.add(v.forward.scale(s[3]));

        frameOf(mask_program, &.{ mask_locs[0], mask_locs[1], mask_locs[2], -1, -1 }, v, .{ behind.x, behind.y, behind.z, s[3] * 1.3 });
        gl.drawArrays(6);
    }

    restore();
}

fn restore() void {
    gl.array(0);
    blendOver(false);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(true);
    gl.enable(gl.blending, false);
    gl.enable(gl.culling, true);
    gl.use(0);
}

pub fn draw(v: View) void {
    if (!ready or drawn() == 0) return;

    const smoke = trail.View{ .project = v.project, .sun = v.sun, .light = v.light, .size = v.size, .far = v.far, .clouds = v.clouds };

    if (lean and !v.clouds) thin(&v.project);

    var counts: [bins + 1]u32 = @splat(0);

    for (keys[0..used]) |k| counts[bins - 1 - @as(usize, k) + 1] += 1;
    for (1..bins + 1) |i| counts[i] += counts[i - 1];

    for (sprites[0..used], keys[0..used]) |s, k| {
        const slot = &counts[bins - 1 - @as(usize, k)];

        sorted[slot.*] = s;
        slot.* += 1;
    }

    refill(std.mem.sliceAsBytes(sorted[0..used]));
    gl.enable(gl.blending, true);
    gl.enable(gl.culling, false);
    gl.enable(gl.depth_test, true);
    gl.depthTest(gl.less_equal);
    gl.depthWrites(false);
    blendOver(true);
    trail.draw(smoke);

    if (near_program != 0 and !v.clouds)
        frameOf(near_program, &near_locs, v, .{ v.light[0], v.light[1], v.light[2], 0 })
    else
        frameOf(program, &locs, v, .{ v.light[0], v.light[1], v.light[2], 0 });

    const lent = held(1);

    gl.bind(1, gl.flat, book);
    gl.bind(0, gl.flat, atlas);
    gl.array(array);
    gl.drawInstanced(fan.len, @intCast(used));
    trail.burn(smoke);
    restore();
    gl.bind(1, gl.flat, lent);
    gl.bindBuffer(gl.vertices, 0);
    gl.bind(0, gl.flat, 0);
}

fn held(slot: c_uint) gl.Id {
    proc("glActiveTexture", fn (c_uint) callconv(.c) void)(0x84c0 + slot);

    return @intCast(gl.getInt(0x8069));
}
