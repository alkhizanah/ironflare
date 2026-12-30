const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const heap = std.heap.c_allocator;

const city_vs =
    \\layout(location=0) in vec3 position;
    \\layout(location=1) in vec2 chart;
    \\layout(location=2) in vec4 paint;
    \\uniform mat4 mvp;
    \\uniform highp vec4 view;
    \\uniform mediump vec4 dusk;
    \\out mediump vec3 face;
    \\out mediump vec2 gain;
    \\out highp vec2 uv;
    \\void main() {
    \\    vec3 delta = position - view.xyz;
    \\    float d = max(length(delta.xz), 1.0);
    \\    float west = max(dot(delta.xz / d, vec2(-0.80, 0.60)), 0.0);
    \\    west *= west;
    \\    float top = smoothstep(0.0, 200.0, position.y);
    \\    bool cliffs = paint.a > 0.99;
    \\    bool light = !cliffs && paint.a > 0.80;
    \\    float fog = (0.027 + 0.96 * smoothstep(35.0, 945.0, d)) * (1.0 - 0.22 * top);
    \\    vec3 air = mix(dusk.rgb, vec3(0.33,0.292,0.405), west * (0.40 - 0.25 * top) * dusk.w);
    \\    float glass = light || cliffs ? 0.0 : paint.a;
    \\    float base = smoothstep(1.0, 42.0, position.y);
    \\    vec3 c = paint.rgb * (1.0 + glass * (0.41 * top - 0.47 * (1.0 - base)));
    \\    c += glass * (0.034 * top + 0.012 * base) * vec3(0.58,0.80,1.0);
    \\    if (!light) c *= mix(vec3(0.28,0.32,0.43), vec3(0.43,0.51,0.61), dusk.w);
    \\    face = mix(c, air, fog * (light ? 0.85 : 1.0));
    \\    if (cliffs) face = mix(c + west * dusk.w * vec3(0.043,0.016,0.035), air, 0.14 + 0.15 * top);
    \\    gain = vec2(glass, (1.0 - fog) * glass);
    \\    uv = chart;
    \\    vec4 p = mvp * vec4(position, 1.0);
    \\    if (p.w > 440.0) p.z = p.w * (1.0 - 0.00016365 / (1.0 + (p.w - 440.0) * 0.0068));
    \\    gl_Position = p;
    \\}
;

const city_fs =
    \\uniform sampler2D facade;
    \\in mediump vec3 face;
    \\in mediump vec2 gain;
    \\in highp vec2 uv;
    \\out vec4 color;
    \\void main() {
    \\    vec4 room = texture(facade, uv);
    \\    vec3 c = face * (1.0 + (room.a - 0.53) * 2.13 * gain.y) + room.rgb * (1.92 * gain.y);
    \\    color = vec4(c, 1.0);
    \\}
;

const bay_vs =
    \\layout(location=0) in vec3 position;
    \\uniform mat4 mvp;
    \\out highp vec2 world;
    \\void main() {
    \\    vec4 p = mvp * vec4(position,1.0);
    \\    gl_Position = p;
    \\    world = position.xz;
    \\}
;

const bay_fs =
    \\uniform highp vec4 view;
    \\uniform mediump vec4 dusk;
    \\uniform sampler2D tide;
    \\in highp vec2 world;
    \\out vec4 color;
    \\void main() {
    \\    highp vec2 q = world - view.xz;
    \\    highp float run = max(0.25, -q.y);
    \\    highp float strike = (view.z + 445.0) / run;
    \\    highp float left = view.x + q.x * strike;
    \\    highp float height = max(0.0, view.y * (strike - 1.0));
    \\    highp vec2 surf = world * vec2(0.019, 0.087);
    \\    float swell = texture(tide, surf * 0.51 + view.w * vec2(0.008,0.013)).r - 0.5;
    \\    float chop = texture(tide, surf * vec2(1.63, 1.20) + view.w * vec2(-0.012,0.021)).r - 0.5;
    \\    float wave = swell + 0.52 * chop;
    \\    highp float across = clamp(left + wave * (10.0 + min(height * 0.37, 49.0)), -760.0,760.0);
    \\    highp vec2 mirror = vec2(across / 1536.0 + 0.5, clamp((height * (0.93 + wave * 1.10) + chop * 14.0) / 192.0, 0.006, 0.994));
    \\    vec3 lights = textureLod(tide, mirror, 0.85).gba;
    \\    float haze = smoothstep(0.0, 185.0, run);
    \\    float flicker = clamp(0.46 + 1.42 * wave + 0.53 * chop, 0.06, 0.98);
    \\    vec3 sea = mix(vec3(0.008,0.030,0.060), vec3(0.027,0.068,0.130), haze);
    \\    sea += mix(vec3(0.023,0.073,0.134), lights, 1.0 - 0.22 * haze) * flicker;
    \\    sea += vec3(0.047,0.103,0.155) * smoothstep(0.24,0.54,wave);
    \\    color = vec4(sea * mix(vec3(0.56,0.69,0.82), vec3(1.0), dusk.w),1.0);
    \\}
;

const Tint = [3]u8;
const ice: Tint = .{ 90, 232, 255 };
const pearl: Tint = .{ 209, 239, 255 };
const amber: Tint = .{ 255, 172, 87 };
const coral: Tint = .{ 255, 104, 114 };
const jade: Tint = .{ 73, 247, 208 };
const marine: Tint = .{ 28, 48, 77 };
const shadow: Tint = .{ 16, 24, 47 };
const tones = [_]Tint{ .{ 31, 62, 87 }, .{ 41, 54, 87 }, .{ 55, 55, 82 }, .{ 49, 73, 106 }, .{ 42, 51, 75 }, .{ 29, 52, 83 } };
const lamps = [_]Tint{ ice, amber, pearl, jade, ice, coral, pearl, amber };
const luminous = 221;
const terrain = 255;
const UV = [2]f32;
const Vertex = extern struct { at: [3]f32, uv: UV, rgb: Tint, material: u8 };
const District = struct { bounds: rl.BoundingBox, first: usize, count: usize };
const Pipeline = struct {
    id: gl.Id = 0,
    matrix: c_int = -1,
    view: c_int = -1,
    dusk: c_int = -1,

    fn load(vs: []const u8, fs: []const u8, name: [:0]const u8) Pipeline {
        const id = gl.program(&.{vs}, &.{fs});
        if (id == 0) return .{};
        gl.use(id);
        gl.set1i(gl.locate(id, name.ptr), 0);
        gl.use(0);
        return .{ .id = id, .matrix = gl.locate(id, "mvp"), .view = gl.locate(id, "view"), .dusk = gl.locate(id, "dusk") };
    }

    fn bind(p: Pipeline, matrix: *const [16]f32, eye: Vec3, page: gl.Id, dusk: [4]f32) void {
        gl.use(p.id);
        gl.setMatrix(p.matrix, matrix);
        const seconds = gfx.clock orelse @as(f32, @floatCast(rl.GetTime()));
        gl.set4(p.view, &.{.{ eye.x, eye.y, eye.z, @mod(seconds, 1000) }});
        gl.set4(p.dusk, &.{dusk});
        gl.bind(0, gl.flat, page);
    }
};
const Scene = struct {
    city: Pipeline = .{},
    bay: Pipeline = .{},
    vao: gl.Id = 0,
    vbo: gl.Id = 0,
    ibo: gl.Id = 0,
    curtain: gl.Id = 0,
    tide: gl.Id = 0,
    blocks: [26]District = undefined,
    count: usize = 0,
};
var scene: Scene = .{};

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 255));
}

fn shade(c: Tint, light: f32) Tint {
    var rgb: Tint = undefined;
    for (&rgb, c) |*v, k| v.* = byte(f(k) * light);
    return rgb;
}

fn blend(a: Tint, b: Tint, k: f32) Tint {
    var rgb: Tint = undefined;
    for (&rgb, a, b) |*v, x, y| v.* = byte(std.math.lerp(f(x), f(y), k));
    return rgb;
}

fn f(n: anytype) f32 {
    return @floatFromInt(n);
}

fn hash(input: usize) u32 {
    var h: u32 = @truncate(input);
    h = (h ^ (h >> 16)) *% 0x7feb352d;
    h = (h ^ (h >> 15)) *% 0x846ca68b;
    return h ^ (h >> 16);
}

fn roll(n: usize) f32 {
    return f(hash(n) & 0xffff) / 65535;
}

fn texture(bytes: []const u8, w: c_int, h: c_int) gl.Id {
    const id = gl.genTexture();
    gl.bind(0, gl.flat, id);
    gl.image2(gl.flat, gl.rgba8, w, h, gl.rgba, gl.byte, bytes.ptr);
    gl.filter(gl.flat, true, true);
    gl.mipmaps(gl.flat);
    gl.bind(0, gl.flat, 0);
    return id;
}

const office_size = if (gl.mobile) 256 else 512;
const room_step: f32 = 16.0 / f(office_size);

fn offices() !gl.Id {
    const pixels = try heap.alloc([4]u8, office_size * office_size);
    defer heap.free(pixels);

    for (pixels, 0..) |*px, i| {
        const x = i % office_size;
        const y = i / office_size;
        const u = x % 16;
        const v = y % 16;
        const floor = y / 16;
        const col = x / 16;
        const group = hash(117 + floor * 67 + col / 3);
        const room = hash(329 + floor * 137 + col);
        const gleam = hash(col * 151 + 28) % 41;
        const lintel = u == 0 or v < 4;
        const mullion = u == 8 and group % 4 != 1;
        const panel: u8 = if (v == 0 or u == 0) 46 else if (v == 3) 176 else if (lintel) 87 else if (mullion) 62 else @intCast(74 + gleam + room % 49 + v * 2 + (if (u == 1) @as(usize, 35) else 0));
        const lamp: Tint = if (group % 10 < 3) .{ 255, 159, 79 } else if (group % 10 < 6) .{ 95, 187, 229 } else .{ 185, 213, 228 };
        const closed = floor % 11 == 6 or floor % 17 == 2;
        const busy = hash(floor + 347 + 29 * (col / 8)) % 7 < 2;
        const occupied = !closed and ((busy and group % 7 < 5 and room % 8 != 0) or (group % 17 < 3 and room % 7 != 0) or room % 39 == 0);
        const blind = v >= 15 - room % 8 and room % 3 == 0;
        const desk = v < 7 and u >= 2 + room % 5 and u <= 8 + room % 6;
        const shade_value: f32 = if (mullion or desk) 0.14 else if (blind) (if (v % 2 == 0) 0.64 else 0.34) else if (v == 14 and u >= 3 and u <= 13) 1.42 else if (v == 15 or v == 4 or u == 1) 0.36 else 0.56 + 0.028 * f(v);
        const jamb = if (u == 1 or u == 15) @as(f32, 0.33) else 1.0;
        const strip = if (v == 13 and u > 2 and u < 13 and group % 3 == 1) @as(f32, 0.48) else 0;
        const radiant = if (lintel or !occupied) 0 else (0.22 + f(group % 71) * 0.011) * (shade_value * jamb + strip);
        const rgb = if (lintel or occupied or mullion) shade(lamp, radiant) else shade(.{ 9, 15, 24 }, (0.16 + f(room % 12) * 0.035) * (f(v) / 16));
        px.* = .{ rgb[0], rgb[1], rgb[2], panel };
    }
    return texture(std.mem.sliceAsBytes(pixels), office_size, office_size);
}

const Bay = struct {
    pixels: [][4]u8,

    fn prepare(b: Bay) void {
        for (b.pixels, 0..) |*px, i| {
            const h = i / 512;
            const s = blend(.{ 38, 65, 95 }, .{ 10, 21, 49 }, f(h) / 128);
            px.* = .{ @truncate(hash(i + 600)), s[0], s[1], s[2] };
        }
    }

    fn mark(b: Bay, x: f32, w: f32, height: f32, body: Tint, light: Tint, seed: usize) void {
        const low: usize = @intFromFloat(std.math.clamp((x - w * 0.5) / 3 + 256, 0, 512));
        const high: usize = @intFromFloat(std.math.clamp((x + w * 0.5) / 3 + 257, 0, 512));
        const rows: usize = @intFromFloat(std.math.clamp(height / 1.5, 0, 127));
        for (low..high) |u| {
            for (0..rows) |v| {
                const glow = (u == low + 1 and seed % 3 == 1) or (v + 2 >= rows and seed % 2 == 0);
                const streak = (v < 4 and hash(u / 2 + seed) % 5 < 2) or hash(u * 97 + v / 3 + seed) % 11 < 2;
                const c = if (glow) light else if (streak) shade(if (u % 5 < 2) amber else if (u % 5 == 2) pearl else ice, 0.62) else shade(body, 0.37);
                b.pixels[v * 512 + u][1..4].* = c;
            }
        }
    }
};

const Builder = struct {
    points: std.ArrayList(Vertex) = .empty,
    indices: std.ArrayList(u16) = .empty,
    start: usize = 0,
    bounds: rl.BoundingBox = empty,

    const empty: rl.BoundingBox = .{ .min = .{ .x = 9999, .y = 9999, .z = 9999 }, .max = .{ .x = -9999, .y = -9999, .z = -9999 } };

    fn release(b: *Builder) void {
        b.points.deinit(heap);
        b.indices.deinit(heap);
    }

    fn block(b: *Builder) void {
        if (b.indices.items.len == b.start) return;
        scene.blocks[scene.count] = .{ .bounds = b.bounds, .first = b.start, .count = b.indices.items.len - b.start };
        scene.count += 1;
        b.start = b.indices.items.len;
        b.bounds = empty;
    }

    fn quad(b: *Builder, p: [4]Vec3, lower: Tint, upper: Tint, kind: u8, cell: f32) void {
        if (b.points.items.len > 65530) return;
        const first: u16 = @intCast(b.points.items.len);
        const u = @floor(p[0].x * 1.3 + p[0].z * 0.6) * room_step;
        const v = @floor(p[0].x * 0.3 + p[0].y * 0.25) * room_step;
        const du = @max(1, @round(p[1].distance(p[0]) / (cell * 0.84))) * room_step;
        const dv = @max(1, @round((p[3].y - p[0].y) / 3.05)) * room_step;
        for (p, 0..) |pt, i| {
            b.bounds.min.x = @min(b.bounds.min.x, pt.x);
            b.bounds.min.y = @min(b.bounds.min.y, pt.y);
            b.bounds.min.z = @min(b.bounds.min.z, pt.z);
            b.bounds.max.x = @max(b.bounds.max.x, pt.x);
            b.bounds.max.y = @max(b.bounds.max.y, pt.y);
            b.bounds.max.z = @max(b.bounds.max.z, pt.z);
            b.points.appendAssumeCapacity(.{
                .at = .{ pt.x, pt.y, pt.z },
                .uv = .{ if (i == 1 or i == 2) u + du else u, if (i > 1) v + dv else v },
                .rgb = if (i > 1) upper else lower,
                .material = kind,
            });
        }
        b.indices.appendSliceAssumeCapacity(&.{ first, first + 1, first + 2, first, first + 2, first + 3 });
    }

    fn panel(b: *Builder, p: [4]Vec3, color: Tint, kind: u8) void {
        b.quad(p, color, color, kind, 3.4);
    }

    fn rail(b: *Builder, a: Vec3, c: Vec3, h: f32, color: Tint, kind: u8) void {
        const rise = vec(0, h, 0);
        b.panel(.{ a, c, c.add(rise), a.add(rise) }, color, kind);
    }
};

const Site = struct {
    center: Vec3,
    side: Vec3,
    back: Vec3,

    fn place(x: f32, z: f32, yaw: f32) Site {
        return .{ .center = vec(x, 0, z), .side = vec(@cos(yaw), 0, @sin(yaw)), .back = vec(-@sin(yaw), 0, @cos(yaw)) };
    }

    fn at(t: Site, x: f32, y: f32, z: f32) Vec3 {
        return t.center.add(t.side.scale(x)).add(t.back.scale(z)).add(vec(0, y, 0));
    }

    fn band(t: Site, b: *Builder, a: Section, c: Section, color: Tint, kind: u8, shape: Shape) void {
        const sides = switch (shape) {
            .plain => @as(usize, 4),
            .cut => 8,
            .round => if (gl.mobile) 10 else 14,
        };
        var left = a.point(t, 0, sides, shape);
        var top = c.point(t, 0, sides, shape);
        const start = left;
        const finish = top;
        for (1..sides + 1) |i| {
            const right = if (i == sides) start else a.point(t, i, sides, shape);
            const end = if (i == sides) finish else c.point(t, i, sides, shape);
            const axis = right.sub(left).normalize();
            const glint = @max(0, -0.76 * axis.z - 0.65 * axis.x);
            const light = glint * glint;
            const sun = if (kind == luminous) color else blend(shade(color, 0.72 + 0.26 * light + 0.22 * @abs(axis.x)), .{ 193, 141, 140 }, 0.17 * light * light);
            const edge = if (kind == luminous or kind == 0) sun else blend(sun, .{ 112, 155, 196 }, 0.13 + 0.10 * light);
            b.quad(.{ left, right, end, top }, sun, edge, kind, if (shape == .round) 2.2 else 2.75);
            left = right;
            top = end;
        }
    }

    fn rim(t: Site, b: *Builder, a: Section, depth: f32, color: Tint, shape: Shape) void {
        t.band(b, a, a.shift(depth, 1, 0), color, luminous, shape);
    }

    fn bar(t: Site, b: *Builder, a: Vec3, c: Vec3, wide: f32, color: Tint) void {
        const pad = t.side.scale(wide * 0.5);
        b.panel(.{ a.sub(pad), a.add(pad), c.add(pad), c.sub(pad) }, color, luminous);
    }
};

const Shape = enum { plain, cut, round };
const Section = struct {
    w: f32,
    d: f32,
    y: f32,
    lean: f32 = 0,

    fn shift(a: Section, rise: f32, factor: f32, move: f32) Section {
        return .{ .w = a.w * factor, .d = a.d * factor, .y = a.y + rise, .lean = a.lean + move };
    }

    fn point(a: Section, t: Site, i: usize, sides: usize, shape: Shape) Vec3 {
        const ring = [_]UV{ .{ -0.70, -1 }, .{ 0.70, -1 }, .{ 1, -0.70 }, .{ 1, 0.70 }, .{ 0.70, 1 }, .{ -0.70, 1 }, .{ -1, 0.70 }, .{ -1, -0.70 } };
        const arc = f(i) * (2 * std.math.pi) / f(sides);
        const pair: UV = switch (shape) {
            .plain => .{ if (i == 0 or i == 3) -1 else 1, if (i < 2) -1 else 1 },
            .cut => ring[i],
            .round => .{ @cos(arc), @sin(arc) },
        };
        return t.at(a.lean + pair[0] * a.w, a.y, pair[1] * a.d);
    }
};

// Original combat-map shells, clipped offline by tools/skyline_blocks.py.
// A record contains tint/material and four signed, normalized XYZ triples.
// Remap their bays to the race atlas, keeping the entire district in one draw.
fn cityBlock(b: *Builder, site: Site, width: f32, depth: f32, height: f32, index: usize, seed: usize) void {
    const data = @embedFile("skyline_blocks.bin");
    var cursor: usize = 0;
    for (0..index) |_| cursor += 1 + @as(usize, data[cursor]) * 28;
    const count = data[cursor];
    cursor += 1;
    const glass = tones[hash(seed + 332) % tones.len];
    for (0..count) |_| {
        const row = data[cursor..][0..28];
        cursor += 28;
        const kind = row[3];
        var pts: [4]Vec3 = undefined;
        for (&pts, 0..) |*point, i| {
            var local: [3]f32 = undefined;
            for (&local, 0..) |*out, k| out.* = f(std.mem.readInt(i16, row[4 + i * 6 + k * 2 ..][0..2], .little)) / 32767.0;
            point.* = site.at(local[0] * width, local[1] * height, local[2] * depth);
        }
        const source = row[0..3].*;
        const axis = pts[1].sub(pts[0]).normalize();
        const west = @max(0, -0.84 * axis.z - 0.54 * axis.x);
        const facing = 0.49 + 0.51 * west + 0.18 * @abs(axis.x);
        const floor = std.math.clamp(pts[0].y / height, 0, 1);
        const face = if (kind == 0) shade(source, 0.46) else blend(glass, source, 0.12);
        const low = shade(face, facing * (0.57 + 0.56 * floor));
        const high = shade(face, facing * (1.18 + 0.21 * floor));
        const light = shade(source, 0.55 + 0.38 * roll(seed + 31));
        if (kind == luminous) {
            b.panel(pts, light, luminous);
        } else b.quad(pts, low, high, kind, 1.6 + roll(seed) * 0.73);
    }
}

fn tower(b: *Builder, s: Site, w: f32, d: f32, h: f32, seed: usize, hero: bool) void {
    if (hero and (seed % 3 != 0 or @abs(s.center.x) < 270)) {
        cityBlock(b, s, w, d, h, 3 + hash(seed + 8) % 4, seed);
        return;
    }
    const paint = shade(tones[hash(seed + 61) % tones.len], 0.69 + roll(seed + 25) * 0.56);
    const glow = lamps[hash(seed + 21) % lamps.len];
    const type_id = seed % 5;
    const outline: Shape = if (!hero) .plain else if (type_id == 2) .round else .cut;
    const foot: Section = .{ .w = w, .d = d, .y = -1 };
    const stem = foot.shift(h + 1, if (hero and type_id == 0) 0.67 else 1, if (hero and type_id == 0) w * 0.37 else 0);
    const mat: u8 = @intCast(93 + hash(seed + 5) % 81);
    if (!hero) {
        s.band(b, foot, stem, paint, mat, .plain);
        if (seed % 4 == 0) s.rim(b, stem, 0.75, shade(glow, 0.62), .plain);
        if (seed % 4 == 1) s.band(b, stem.shift(0, 0.52, 0), stem.shift(5, 0.52, 0), shadow, 0, .plain);
        return;
    }
    const plinth = foot.shift(0, 1.14, 0);
    const balcony = plinth.shift(0.11 * h, 1, 0);
    s.band(b, plinth, balcony, marine, 162, .cut);
    s.band(b, balcony, balcony.shift(0.62, 1, 0), shade(pearl, 0.63), 0, .cut);
    s.band(b, foot.shift(h * 0.105, 1, 0), stem, paint, mat, outline);
    const crown = stem.shift(0, 1.035, 0);
    s.band(b, crown.shift(-3.7, 1, 0), crown, shadow, 0, outline);
    s.rim(b, crown, 0.91, shade(glow, if (seed % 4 == 2) 0.95 else 0.42), outline);
    switch (type_id) {
        0 => {
            const blade = stem.shift(0, 0.88, -w * 0.11);
            const cap = blade.shift(0.20 * h, 0.48, w * 0.36);
            s.band(b, blade, cap, marine, 117, .cut);
            s.rim(b, cap, 1.05, pearl, .cut);
            for ([_]f32{ -0.67, 0.67 }) |slope| {
                s.bar(b, s.at(w * slope, 0.11 * h, -d - 0.13), s.at(stem.lean + slope * stem.w, h - 3, -stem.d - 0.13), 0.86, glow);
            }
        },
        1 => {
            const penthouse = stem.shift(0, 0.69, 0);
            s.band(b, penthouse, penthouse.shift(12.0, 1, 0), marine, 199, .cut);
            s.rim(b, penthouse.shift(12, 1, 0), 0.9, pearl, .cut);
            const mast: Section = .{ .w = 1.45, .d = 1.45, .y = h + 12 };
            s.band(b, mast, mast.shift(h * 0.21, 0.28, 0), pearl, 0, .plain);
            s.rim(b, mast.shift(h * 0.21, 0.59, 0), 1.9, coral, .plain);
        },
        2 => {
            for ([_]f32{ 0.37, 0.60, 0.83 }) |fraction| {
                const sill = foot.shift(fraction * h, 1.026, 0);
                s.band(b, sill, sill.shift(3.2, 1, 0), shadow, 0, .round);
                if (fraction > 0.80 or seed % 7 == 0) s.rim(b, sill.shift(3.2, 1, 0), 0.64, shade(glow, 0.83), .round);
            }
            const hub = stem.shift(0, 0.74, 0);
            s.band(b, hub, hub.shift(7, 1, 0), marine, 145, .round);
        },
        3 => {
            for ([_]f32{ -1, 1 }) |sign| {
                const spire: Section = .{ .w = 0.32 * w, .d = 0.73 * d, .y = h, .lean = sign * w * 0.57 };
                const head = spire.shift(0.24 * h, 0.78, -sign * 0.09 * w);
                s.band(b, spire, head, paint, 118, .cut);
                s.rim(b, head, 1.7, glow, .cut);
                s.bar(b, s.at(sign * 0.65 * w, h * 0.20, -d - 0.15), s.at(sign * 0.65 * w, h, -d - 0.15), 0.82, pearl);
            }
        },
        else => {
            const service: Section = .{ .y = h * 0.62, .w = w * 1.07, .d = d * 1.07 };
            s.band(b, service, service.shift(4.6, 1, 0), marine, 0, .cut);
            s.rim(b, service.shift(4.6, 1, 0), 0.87, glow, .cut);
            const offset = stem.shift(0, 0.74, -0.19 * w);
            const top = offset.shift(0.13 * h, 1, 0);
            s.band(b, offset, top, paint, 182, .cut);
            s.rim(b, top, 0.8, pearl, .cut);
            s.band(b, top.shift(0, 0.61, 0.17 * w), top.shift(0.09 * h, 0.61, 0.17 * w), marine, 98, .plain);
        },
    }
}

fn peaks(b: *Builder, radius: f32, phase: usize, foot: Tint, crest: Tint) void {
    const sections = 208;
    var prev: Vec3 = undefined;
    for (0..sections + 1) |index| {
        const k = index % sections;
        const yaw = f(k) * (2 * std.math.pi / f(sections));
        const lift = 0.50 + 0.25 * @sin(yaw * 5 + f(phase)) + 0.14 * @cos(yaw * 13 + f(phase)) + 0.09 * @sin(yaw * 23.0 - f(phase));
        const d = radius * (0.92 + 0.06 * @sin(yaw * 7));
        const h = (0.024 + 0.124 * lift + 0.02 * roll(k + phase)) * radius;
        const next = vec(@cos(yaw) * d, h, @sin(yaw) * d);
        if (index != 0) {
            const high = blend(foot, crest, 0.73 + 0.25 * roll(k + phase));
            b.quad(.{ vec(prev.x, -28, prev.z), vec(next.x, -28, next.z), next, prev }, foot, high, terrain, 1);
        }
        prev = next;
    }
}

fn transit(b: *Builder, s: Site, length: f32, height: f32, glow: Tint) void {
    var prev = s.at(0, height, 0);
    const n: usize = @intFromFloat(@ceil(length / 38));
    for (0..n + 1) |i| {
        const u = f(i) / f(n);
        const next = s.at(length * u, height + 5.0 * @sin(u * std.math.pi), -8 * @sin(u * std.math.pi));
        if (i > 0) {
            b.rail(prev, next, 3.3, shadow, 0);
            b.rail(prev.add(vec(0, 3.26, 0)), next.add(vec(0, 3.26, 0)), 0.51, shade(glow, 0.78), luminous);
            b.rail(prev.add(vec(0, -0.58, 0)), next.add(vec(0, -0.58, 0)), 0.70, marine, 0);
        }
        const side = s.side.scale(1.08);
        const base = vec(next.x, -1, next.z);
        b.panel(.{ base.sub(side), base.add(side), next.add(side.scale(1.45)), next.sub(side.scale(1.45)) }, marine, 0);
        const fork = next.sub(vec(0, 8, 0));
        for ([_]f32{ -1, 1 }) |sign| {
            b.panel(.{ fork, fork.add(side.scale(sign)), next.add(side.scale(6.2 * sign)), next.add(side.scale(4.5 * sign)) }, marine, 0);
        }
        if (i == n / 2) {
            const train = next.add(vec(0, 3.88, 0));
            b.rail(train.sub(side.scale(18)), train.add(side.scale(17)), 3.1, pearl, 0);
            b.rail(train.sub(side.scale(18)).add(vec(0, 0.73, 0.2)), train.add(side.scale(17)).add(vec(0, 0.73, 0.2)), 1.61, shadow, 0);
            for (0..12) |j| {
                const door = train.add(side.scale(f(j) * 2.88 - 17.5)).add(vec(0, 0.9, 0.40));
                b.rail(door, door.add(side.scale(2.23)), 1.23, if (j % 4 != 0) amber else ice, luminous);
            }
        }
        prev = next;
    }
}

fn gateway(b: *Builder, s: Site, h: f32, wide: f32, light: Tint) void {
    for ([_]f32{ -1, 1 }) |sign| {
        const leg: Section = .{ .y = -1, .w = 16, .d = 19, .lean = sign * wide };
        const bend = leg.shift(h * 0.68, 0.81, -sign * 3);
        const tip = bend.shift(h * 0.32, 0.87, -sign * (wide - 13));
        s.band(b, leg, bend, .{ 46, 69, 95 }, 149, .cut);
        s.band(b, bend, tip, .{ 40, 55, 87 }, 117, .cut);
        s.rim(b, bend.shift(-2, 1.02, 0), 0.98, shade(pearl, 0.60), .cut);
        for ([_]f32{ -1, 1 }) |side| {
            const a = s.at(leg.lean + 0.58 * leg.w * sign, 6, (leg.d + 0.11) * side);
            const c = s.at(bend.lean + 0.58 * bend.w * sign, bend.y, (bend.d + 0.11) * side);
            const e = s.at(tip.lean + 0.58 * tip.w * sign, tip.y, (tip.d + 0.11) * side);
            s.bar(b, a, c, 1.10, shade(light, 0.72));
            s.bar(b, c, e, 1.10, shade(light, 0.78));
        }
    }
    const cap: Section = .{ .y = h - 5, .w = 24, .d = 17 };
    s.band(b, cap, cap.shift(7, 1, 0), marine, 154, .cut);
    s.rim(b, cap.shift(7, 1, 0), 1.6, light, .cut);
    const deck: Section = .{ .y = h * 0.52, .w = wide, .d = 8 };
    s.band(b, deck, deck.shift(6.8, 1, 0), shadow, 198, .plain);
    s.rim(b, deck.shift(6.8, 1, 0), 0.95, amber, .plain);
}

fn district(b: *Builder, s: Site, span: f32, count: usize, seed: usize, height: f32, far: bool, bay: ?Bay) void {
    const spacing = span / f(count);
    for (0..count) |i| {
        const k = seed + i * 223;
        const width = spacing * (0.25 + 0.19 * roll(k + 7));
        const centre = (f(i) + 0.5) * spacing;
        const p = s.at(centre, 0, spacing * (roll(k + 8) - 0.5));
        const angle = if (@abs(s.side.z) > 0.5) @as(f32, std.math.pi / 2.0) else 0;
        const place = Site.place(p.x, p.z, angle + (roll(k + 79) - 0.5) * 0.59);
        const rise = height * (0.32 + 0.37 * roll(k + 24) + 0.45 * roll(k + 15) * roll(k + 33));
        const hero = !far and (i % 3 == 0 or rise > 0.73 * height);
        tower(b, place, width, width * (0.68 + roll(k + 12) * 0.41), rise, k, hero);
        if (bay) |water| water.mark(p.x, width * 2, rise, tones[hash(k + 61) % tones.len], lamps[hash(k + 21) % lamps.len], k);
    }
    b.block();
}

fn roof(b: *Builder, site: Site, section: Section, c: Tint) void {
    b.panel(.{ section.point(site, 0, 4, .plain), section.point(site, 1, 4, .plain), section.point(site, 2, 4, .plain), section.point(site, 3, 4, .plain) }, c, 0);
}

fn podium(b: *Builder, x: f32, z: f32, width: f32, depth: f32, h: f32, seed: usize) void {
    const s = Site.place(x, z, (roll(seed + 31) - 0.5) * 0.34);
    if (seed % 4 != 1) {
        // The setback towers sit on the existing lots and never enlarge
        // their footprint into the carriageway.
        cityBlock(b, s, width, depth, h * (1.18 + 0.56 * roll(seed + 517)), hash(seed + 193) % 3, seed);
        return;
    }
    const light = lamps[hash(seed + 9) % lamps.len];
    const glass = tones[hash(seed + 17) % tones.len];
    const body = if (seed % 3 == 1) Tint{ 108, 92, 102 } else if (seed % 3 == 2) Tint{ 104, 122, 141 } else Tint{ 50, 63, 91 };
    const foot: Section = .{ .y = 0, .w = width, .d = depth };
    const lobby = foot.shift(7.3, 1, 0);
    const trim = lobby.shift(0, 1.036, 0);
    const roofline = foot.shift(h, 1, 0);
    s.band(b, foot, lobby, shadow, 196, .plain);
    s.band(b, trim, trim.shift(1.12, 1, 0), body, 0, .plain);
    s.rim(b, trim.shift(-0.34, 1, 0), 0.35, shade(light, 0.53), .plain);
    s.band(b, lobby.shift(0.95, 1, 0), roofline, glass, 94, .plain);
    s.band(b, roofline, roofline.shift(1.48, 1, 0), body, 0, .plain);
    roof(b, s, roofline.shift(1.48, 1, 0), marine);
    const flip: f32 = if (seed % 2 == 1) 1 else -1;
    const suite = roofline.shift(1.48, 0.67, flip * width * 0.24);
    const terrace = suite.shift(3.5 + 6.0 * roll(seed + 400), 1, 0);
    s.band(b, suite, terrace, body, 146, .plain);
    s.rim(b, terrace, 0.45, if (seed % 5 == 0) light else shade(pearl, 0.28), .plain);
    roof(b, s, terrace.shift(0.48, 1, 0), shadow);
    const vent: Section = .{ .w = 0.23 * width, .d = 0.38 * depth, .y = terrace.y + 0.45, .lean = suite.lean + 0.13 * width };
    const tank = vent.shift(2.7 + 1.9 * roll(seed + 824), 1, 0);
    s.band(b, vent, tank, shadow, 0, .plain);
    roof(b, s, tank, body);
    if (seed % 3 == 0) {
        const mast: Section = .{ .w = 0.37, .d = 0.37, .y = tank.y, .lean = tank.lean };
        const tip = mast.shift(5.6 + 4.2 * roll(seed + 881), 0.72, 0);
        s.band(b, mast, tip, pearl, 0, .plain);
        s.rim(b, tip.shift(0, 1.93, 0), 0.62, coral, .plain);
    }
    for ([_]f32{ -1, 1 }) |face| {
        const front = (depth + 0.08) * face;
        const awning = s.at(-width, h - 1.08, front);
        b.rail(awning, awning.add(s.side.scale(width * 2)), 1.08, shadow, 0);
        for (0..4) |j| {
            const offset = width * (f(j) / 3.0 * 1.91 - 0.955);
            const start = s.at(offset, 8.0, front);
            const end = s.at(offset, h, front);
            const pad = s.side.scale(0.51);
            b.panel(.{ start.sub(pad), start.add(pad), end.add(pad), end.sub(pad) }, body, 0);
        }
        if (seed % 2 == 0) {
            const panel = s.at(width * -0.84, 9.5, front + 0.1 * face);
            b.rail(panel, panel.add(s.side.scale(width * 0.46)), 0.43, light, luminous);
        }
    }
}

fn lowerCity(b: *Builder) void {
    const blocks = [_][5]f32{
        .{ -242, -166, 17, 15, 21 }, .{ -193, -162, 19, 12, 33 }, .{ -149, -167, 16, 11, 17 },
        .{ -65, -164, 17, 15, 36 },  .{ -22, -168, 16, 13, 23 },  .{ 21, -162, 18, 13, 18 },
        .{ 102, -166, 22, 12, 29 },  .{ 147, -168, 16, 13, 19 },  .{ 205, -163, 26, 15, 31 },
        .{ -241, 116, 22, 16, 24 },  .{ -190, 117, 21, 14, 16 },  .{ -145, 102, 14, 10, 31 },
        .{ 157, 101, 18, 15, 34 },   .{ 197, 108, 15, 17, 19 },   .{ 250, 143, 25, 11, 23 },
        .{ 170, 153, 21, 12, 17 },   .{ 111, 90, 14, 10, 20 },    .{ 214, -13, 14, 16, 14 },
        .{ -402, -168, 18, 21, 28 }, .{ -398, -112, 15, 17, 17 }, .{ -373, -22, 21, 17, 38 },
        .{ -322, -27, 21, 17, 23 },  .{ -401, 50, 18, 21, 21 },   .{ -405, 106, 17, 22, 35 },
        .{ -396, 157, 16, 14, 18 },  .{ -399, 217, 21, 18, 26 },  .{ -330, 280, 21, 19, 24 },
        .{ -277, 282, 20, 17, 38 },  .{ -223, 285, 22, 16, 21 },  .{ -169, 285, 21, 15, 14 },
        .{ -102, 245, 21, 18, 23 },  .{ -46, 223, 25, 14, 28 },   .{ 13, 234, 15, 18, 18 },
        .{ -56, 289, 21, 20, 44 },   .{ 42, 278, 20, 17, 23 },    .{ 116, 317, 18, 14, 21 },
        .{ 160, 314, 16, 18, 36 },   .{ 212, 317, 21, 17, 18 },   .{ 258, 308, 17, 15, 25 },
        .{ 393, -146, 16, 14, 24 },  .{ 403, -94, 21, 15, 18 },   .{ 395, 91, 16, 15, 31 },
        .{ 400, 144, 17, 23, 22 },   .{ 358, 235, 16, 20, 19 },   .{ 327, 280, 15, 16, 14 },
    };
    for (blocks, 0..) |p, i| {
        if (i == 9 or i == 18 or i == 26 or i == 35) b.block();
        podium(b, p[0], p[1], p[2], p[3], p[4], i * 17 + 41);
    }
    b.block();
}

fn wharf(b: *Builder) void {
    for (0..63) |i| {
        const x = f(i) * 24 - 756;
        const base = vec(x, -1, -432);
        const span = vec(24, 0, 0);
        const lintel = base.add(vec(0, 7.1, 0));
        b.rail(base, base.add(span), 7.2, shadow, 0);
        b.rail(lintel, lintel.add(span), 1.67, marine, 0);
        b.rail(lintel.add(vec(0, 1.65, 0)), lintel.add(vec(24, 1.65, 0)), 0.38, shade(ice, 0.44), luminous);
        const bank = vec(x + 1.4, 2, -431.2);
        b.rail(bank, bank.add(vec(21.2, 0, 0)), 3.1, .{ 15, 41, 59 }, 189);
        const light = if (i % 7 < 3) amber else if (i % 7 == 6) jade else pearl;
        b.rail(bank.add(vec(0, 2.85, 0.14)), bank.add(vec(14.8, 2.85, 0.14)), 0.46, light, luminous);
        const pier = vec(x - 0.3, 0, -430.8);
        b.rail(pier, pier.add(vec(2.7, 0, 0)), 7.8, marine, 0);
        if (i % 3 == 1) {
            const post = vec(x + 0.7, 7.7, -431);
            b.rail(post, post.add(vec(0.5, 0, 0)), 3.9, shadow, 0);
            b.rail(post.add(vec(-0.36, 3.8, 0)), post.add(vec(0.86, 3.8, 0)), 0.77, light, luminous);
        }
    }
}

fn outerApron(b: *Builder) void {
    const paving: Tint = .{ 37, 42, 62 };
    for (0..12) |i| {
        const x = -1080 + f(i) * 180;
        for (0..8) |j| {
            if (i >= 4 and i < 8 and j < 3) continue;
            const z = -256 + f(j) * 172;
            b.panel(.{ vec(x, -2, z), vec(x + 180, -2, z), vec(x + 180, -2, z + 172), vec(x, -2, z + 172) }, paving, 0);
        }
    }
}

fn build(b: *Builder, bay: Bay) void {
    b.panel(.{ vec(-1240, 0, -255), vec(1240, 0, -255), vec(1240, 0, -705), vec(-1240, 0, -705) }, marine, 0);
    b.block();
    outerApron(b);
    peaks(b, 1680, 180, .{ 131, 155, 184 }, .{ 109, 128, 168 });
    peaks(b, 1190, 92, .{ 100, 121, 151 }, .{ 69, 85, 126 });
    b.block();

    district(b, Site.place(-820, -683, 0), 1640, 43, 1021, 148, true, bay);
    district(b, Site.place(-639, -532, 0), 1278, 29, 2123, 147, true, bay);
    district(b, Site.place(-610, 567, 0), 1220, 27, 3214, 115, true, null);
    district(b, Site.place(658, -432, std.math.pi / 2.0), 920, 23, 4410, 147, true, null);
    district(b, Site.place(-676, -458, std.math.pi / 2.0), 931, 22, 5300, 145, true, null);

    district(b, Site.place(-655, -467, 0), 441, 10, 6621, 122, false, bay);
    district(b, Site.place(-166, -465, 0), 251, 6, 7902, 81, false, bay);
    district(b, Site.place(246, -476, 0), 390, 10, 8004, 133, false, bay);
    gateway(b, Site.place(166, -463, 0.04), 165, 39, ice);
    tower(b, Site.place(-209, -452, 0.18), 18, 16, 143, 42, true);
    bay.mark(127, 32, 165, marine, ice, 2);
    bay.mark(205, 32, 165, marine, ice, 6);
    bay.mark(-209, 36, 143, marine, lamps[hash(63) % lamps.len], 42);
    wharf(b);
    transit(b, Site.place(-388, -426, 0), 727, 15.5, ice);
    b.block();

    district(b, Site.place(502, -402, std.math.pi / 2.0), 382, 8, 9344, 133, false, null);
    district(b, Site.place(-502, -390, std.math.pi / 2.0), 729, 14, 9871, 149, false, null);
    district(b, Site.place(-432, 393, 0), 603, 13, 2141, 130, false, null);
    gateway(b, Site.place(465, -207, std.math.pi / 2.0), 122, 32, pearl);
    tower(b, Site.place(476, -285, 1.76), 15, 19, 160, 161, true);
    tower(b, Site.place(464, 50, 1.35), 26, 22, 169, 34, true);
    tower(b, Site.place(487, 134, 1.64), 29, 19, 111, 47, true);
    tower(b, Site.place(497, 207, 1.5), 20, 22, 89, 23, true);
    transit(b, Site.place(432, -313, std.math.pi / 2.0), 432, 22, amber);
    b.block();

    gateway(b, Site.place(-456, 178, std.math.pi / 2.0), 155, 34, amber);
    tower(b, Site.place(-455, 255, 1.37), 24, 19, 87, 12, true);
    tower(b, Site.place(-447, 107, 1.76), 14, 18, 103, 8, true);
    transit(b, Site.place(-423, -220, std.math.pi / 2.0), 465, 24, pearl);
    b.block();

    tower(b, Site.place(181, -107, -0.3), 17, 16, 84, 92, true);
    tower(b, Site.place(230, -70, 0.2), 19, 17, 142, 48, true);
    tower(b, Site.place(188, -32, 0.3), 14, 18, 117, 89, true);
    tower(b, Site.place(233, 15, -0.32), 22, 21, 86, 12, true);
    tower(b, Site.place(183, 54, 0.2), 17, 17, 71, 66, true);
    tower(b, Site.place(237, 91, 0.3), 14, 15, 112, 75, true);
    transit(b, Site.place(152, -124, std.math.pi / 2.0), 201, 19.5, jade);
    b.block();

    tower(b, Site.place(-201, -31, 0.22), 16, 15, 71, 43, true);
    tower(b, Site.place(-151, -24, -0.08), 18, 14, 95, 127, true);
    tower(b, Site.place(-103, -36, -0.16), 16, 15, 123, 39, true);
    tower(b, Site.place(-53, -26, 0.04), 19, 17, 68, 71, true);
    transit(b, Site.place(-215, -6, 0), 179, 18.0, amber);
    b.block();
    lowerCity(b);
}

fn prepare() !void {
    var builder: Builder = .{};
    defer builder.release();
    try builder.points.ensureTotalCapacityPrecise(heap, 65536);
    try builder.indices.ensureTotalCapacityPrecise(heap, 98304);
    const bay = Bay{ .pixels = try heap.alloc([4]u8, 512 * 128) };
    defer heap.free(bay.pixels);
    bay.prepare();
    build(&builder, bay);
    scene.curtain = try offices();
    scene.tide = texture(std.mem.sliceAsBytes(bay.pixels), 512, 128);
    scene.vao = gl.genArray();
    gl.array(scene.vao);
    scene.vbo = gl.buffer(gl.vertices, std.mem.sliceAsBytes(builder.points.items));
    scene.ibo = gl.buffer(gl.indices, std.mem.sliceAsBytes(builder.indices.items));
    gl.attribute(0, 3, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "at"));
    gl.attribute(1, 2, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "uv"));
    gl.attribute(2, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "rgb"));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
}

pub fn init() void {
    if (scene.vao != 0) return;
    scene.city = Pipeline.load(city_vs, city_fs, "facade");
    scene.bay = Pipeline.load(bay_vs, bay_fs, "tide");
    if (scene.city.id == 0 or scene.bay.id == 0) return deinit();
    prepare() catch deinit();
}

pub fn deinit() void {
    gl.dropArray(&scene.vao);
    gl.dropBuffer(&scene.ibo);
    gl.dropBuffer(&scene.vbo);
    gl.dropProgram(&scene.city.id);
    gl.dropProgram(&scene.bay.id);
    gl.dropTexture(&scene.tide);
    gl.dropTexture(&scene.curtain);
    scene = .{};
}

fn emit(block: District) void {
    gl.drawElements(block.first, @intCast(block.count), false);
    gfx.draw_calls += 1;
    gfx.draw_tris += block.count / 3;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (scene.vao == 0 or r.phase == .shadow) return;
    rlgl.rlDrawRenderBatchActive();
    const m = gfx.viewProjectionGl();
    const matrix = [16]f32{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
    gl.enable(gl.culling, false);
    gl.depthTest(gl.less_equal);
    gl.array(scene.vao);
    const rim = r.environment.rim;
    const dusk: [4]f32 = switch (r.environment.id) {
        .moonlight, .aurora, .galaxy => .{ rim[0], rim[1], rim[2], std.math.clamp((rim[2] - 0.20) * 7.7, 0, 1) },
        .rainy => .{ 0.26, 0.31, 0.40, 0.23 },
        .overcast => .{ 0.44, 0.50, 0.58, 0.54 },
        .dawn => .{ 0.49, 0.49, 0.64, 0.87 },
        else => .{ 0.149, 0.224, 0.330, 1.0 },
    };
    scene.city.bind(&matrix, eye, scene.curtain, dusk);
    var i = scene.count;
    while (i > 1) {
        i -= 1;
        const region = scene.blocks[i];
        if (gfx.boxVisible(region.bounds)) emit(region);
    }
    if (gfx.boxVisible(scene.blocks[0].bounds)) {
        scene.bay.bind(&matrix, eye, scene.tide, dusk);
        emit(scene.blocks[0]);
    }
    gl.array(0);
    gl.bind(0, gl.flat, 0);
    gl.use(0);
    gl.enable(gl.culling, true);
}
