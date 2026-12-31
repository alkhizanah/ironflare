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
    \\#ifndef GL_ES
    \\layout(location=3) in vec2 axis;
    \\out vec3 paneRay;
    \\#endif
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
    \\    float fog = (0.008 + 0.91 * smoothstep(36.0, 720.0, d)) * (1.0 - 0.22 * top);
    \\    vec3 air = mix(dusk.rgb, vec3(0.54,0.346,0.345), west * (0.54 - 0.27 * top) * dusk.w);
    \\#ifndef GL_ES
    \\    // Street-level mist carries the coloured sky between successive blocks.
    \\    float veil = smoothstep(14.0, 240.0, d) * (1.0 - smoothstep(8.0, 118.0, position.y));
    \\    air += mix(vec3(0.085,0.048,0.18),vec3(0.47,0.095,0.045),west) * veil;
    \\    fog += (1.0 - fog) * 0.39 * veil;
    \\#endif
    \\    float glass = light || cliffs ? 0.0 : paint.a;
    \\    float base = smoothstep(1.0, 42.0, position.y);
    \\    vec3 c = paint.rgb * (1.0 + glass * (0.41 * top - 0.47 * (1.0 - base)));
    \\    c += glass * (0.034 * top + 0.012 * base) * vec3(0.58,0.80,1.0);
    \\    if (!light) c *= mix(vec3(0.28,0.32,0.43), vec3(0.32,0.36,0.46), dusk.w);
    \\#ifndef GL_ES
    \\    // Approximate the reflected horizon using the pane orientation and viewing angle.
    \\    vec2 ray = delta.xz / d;
    \\    vec2 n = axis * 2.0 - 1.0;
    \\    paneRay = vec3(dot(delta.xz, vec2(-n.y, n.x)), delta.y, dot(delta.xz, n));
    \\    vec2 mirror = reflect(ray, n);
    \\    float rim = 1.0 - min(abs(dot(n,ray)),1.0);
    \\    float sunset = smoothstep(0.58, 1.0, dot(mirror, vec2(-0.80,0.60))) * dusk.w;
    \\    vec3 reflected = mix(vec3(0.05,0.106,0.194), vec3(0.38,0.176,0.121), sunset);
    \\    c += glass * reflected * (0.13 + 0.32 * base + 0.54 * rim * rim);
    \\#endif
    \\    face = mix(light ? c * 1.56 : c, air, fog * (light ? 0.73 : 1.0));
    \\    if (cliffs) face = mix(c + west * dusk.w * vec3(0.043,0.016,0.035), air, 0.93 - 0.56 * top);
    \\    // Tag the ground projection in the unused first gain component.
    \\    bool spill = abs(paint.a * 255.0 - 220.0) < 0.5;
    \\    gain = spill ? vec2(-1.0, 1.0 - fog) : vec2(glass, (1.0 - 0.83 * fog) * glass);
    \\    uv = chart;
    \\    vec4 p = mvp * vec4(position, 1.0);
    \\    if (p.w > 440.0) p.z = p.w * (1.0 - 0.00016365 / (1.0 + (p.w - 440.0) * 0.0068));
    \\    gl_Position = p;
    \\}
;

const city_fs =
    \\uniform sampler2D facade;
    \\#ifndef GL_ES
    \\in vec3 paneRay;
    \\float band(float delta, float width, float footprint) {
    \\    return 1.0 - smoothstep(width - footprint, width + footprint, abs(delta));
    \\}
    \\#endif
    \\in mediump vec3 face;
    \\in mediump vec2 gain;
    \\in highp vec2 uv;
    \\out vec4 color;
    \\void main() {
    \\#ifdef GL_ES
    \\    vec4 room = texture(facade, uv);
    \\#else
    \\    vec2 texel = uv * 512.0;
    \\    vec2 span = fwidth(texel);
    \\    vec2 sharpen = smoothstep(vec2(0.3), vec2(0.9), span);
    \\    vec2 blend = fract(texel - 0.5);
    \\    vec2 sampleUV = uv.x > 0.75 ? uv : (texel + (smoothstep(0.10, 0.90, blend) - blend) * (1.0 - sharpen)) / 512.0;
    \\    vec4 room = textureGrad(facade, sampleUV, dFdx(uv), dFdy(uv));
    \\#endif
    \\    vec3 c = face * (1.0 + (room.a - 0.53) * 2.13 * gain.y) + room.rgb * (3.06 * gain.y);
    \\    // The last quarter of the atlas holds the rotated shop rows.
    \\    // A bay spans 5/64 of this page on both desktop and phone.
    \\    vec2 bay = (uv.yx - vec2(0.0, 0.75)) * 12.8;
    \\    vec2 cell = fract(bay);
    \\    vec2 aa = max(fwidth(bay), vec2(0.001));
    \\    if (gain.x < 0.0) {
    \\        // Reuse the actual windows across the walkway, including the
    \\        // shuttered bays. Keep the curb and the shop threshold dark.
    \\        float reach = smoothstep(0.015, 0.21, cell.y) * (1.0 - smoothstep(0.28, 0.98, cell.y));
    \\        c = face + room.rgb * (0.57 * reach * gain.y);
    \\    } else if (abs(gain.x - 0.75686) < 0.001 && bay.x < 10.0) {
    \\        // Keep steel edges on the surface of the glass while the
    \\        // interior behind them stays diffused by the pane.
    \\        float resolved = 1.0 - smoothstep(0.018, 0.067, max(aa.x, aa.y));
    \\#ifdef GL_ES
    \\        vec2 edge = min(cell, 1.0 - cell);
    \\        float side = smoothstep(0.022 - aa.x, 0.022 + aa.x, edge.x);
    \\        float rail = abs(cell.y - 0.755);
    \\        float opening = side * smoothstep(0.015 - aa.y, 0.015 + aa.y, rail);
    \\        float bevel = 1.0 - smoothstep(0.003, 0.011 + aa.x, abs(cell.x - 0.025));
    \\        float sill = 1.0 - smoothstep(0.002, 0.009 + aa.y, abs(cell.y - 0.771));
    \\        vec3 steel = vec3(0.042,0.062,0.085) + vec3(0.16,0.21,0.26) * (bevel + sill);
    \\        c = mix(c, steel, (1.0 - opening) * resolved);
    \\#else
    \\        if (resolved > 0.0) {
    \\            vec2 p = cell * 40.0 - 0.5;
    \\            vec2 w = max(aa * 21.0, vec2(0.055));
    \\            float bayID = floor(bay.x);
    \\            bool shut = mod(bayID + 2.0 * floor(bay.y), 7.0) == 1.0;
    \\            bool door = mod(bayID, 5.0) == 2.0;
    \\            float x = abs(p.x - 20.0);
    \\            float jamb = max(18.7 - x, 0.0);
    \\            float bar = min(abs(p.y - 30.0), abs(p.y - 2.5));
    \\            float frame = max(band(jamb, 0.68, w.x), band(bar, 0.61, w.y));
    \\            float lip = band(jamb - 0.46, 0.125, w.x) + band(bar - 0.43, 0.11, w.y);
    \\            vec3 detail = c;
    \\            if (shut) {
    \\                float fold = fract(p.y * 0.25 + 0.5) * 4.0 - 2.0;
    \\                detail += vec3(0.047, 0.059, 0.071) * (0.55 + 0.17 * fold);
    \\                detail *= 1.0 - 0.71 * band(fold, 0.26, w.y);
    \\                detail += vec3(0.092, 0.105, 0.133) * band(fold - 0.41, 0.12, w.y);
    \\            } else {
    \\                vec2 reflectedUV = paneRay.xy / max(abs(paneRay.z), 1.0);
    \\                reflectedUV.x += 0.008 * sign(p.x - 20.0);
    \\                vec2 streetUV = vec2(0.37,0.39) + vec2(-0.128,0.14) * reflectedUV;
    \\                streetUV.x = clamp(streetUV.x, 0.032, 0.71);
    \\                vec3 opposite = textureLod(facade, streetUV, clamp(1.0 + log2(max(w.x,w.y)), 0.0, 3.0)).rgb;
    \\                float grazing = 1.0 - abs(paneRay.z) * inversesqrt(max(dot(paneRay, paneRay), 1.0));
    \\                float pane = smoothstep(2.0, 4.0, p.y) * (1.0 - smoothstep(28.8, 30.0, p.y));
    \\                detail += pane * (vec3(0.016,0.028,0.048) + opposite * (0.21 + 0.45 * grazing));
    \\                if (door) {
    \\                    float railD = abs(p.y - 25.0);
    \\                    frame = max(frame, max(band(x, 0.63, w.x), band(railD, 0.42, w.y)) * step(p.y,30.0));
    \\                    lip += band(p.x - 20.49, 0.12, w.x) + band(p.y - 25.34, 0.095, w.y);
    \\                    float grip = band(x - 2.0, 0.42, w.x) * band(p.y - 12.5, 3.76, w.y);
    \\                    detail = mix(detail, vec3(1.19,1.10,0.93), grip);
    \\                } else if (room.a > 0.85) {
    \\                    float row = floor(p.y * 0.125);
    \\                    float shelf = p.y - row * 8.0;
    \\                    float slot = (p.x - 4.8) * 0.39;
    \\                    float seed = fract((floor(slot) + 7.0 * row + bayID) * 0.618034);
    \\                    float width = 0.55 + 0.36 * fract(seed * 7.1);
    \\                    float height = 2.6 + 2.6 * seed;
    \\                    float itemX = (fract(slot) - 0.5) * 2.56;
    \\                    float pack = band(itemX, width, w.x) * band(shelf - 0.5 - 0.5 * height, 0.5 * height, w.y);
    \\                    vec3 boxes = vec3(0.037,0.047,0.066) + detail * (0.08 + 0.34 * fract(5.1 * seed));
    \\                    boxes += detail * (0.29 * band(shelf - height + 0.6, 0.19, w.y));
    \\                    boxes += vec3(0.064,0.065,0.078) * band(itemX + width - 0.19, 0.105, w.x);
    \\                    detail = mix(detail, boxes, pack);
    \\                    float board = min(shelf, 8.0 - shelf);
    \\                    detail = mix(detail, vec3(0.048,0.044,0.064), band(board, 0.48, w.y));
    \\                    detail += vec3(0.53,0.29,0.22) * band(shelf - 0.32, 0.13, w.y);
    \\                } else if (p.y < 15.0) {
    \\                    float counter = band(x, 14.4, w.x) * band(p.y - 5.2, 4.3, w.y);
    \\                    float till = band(p.x - 12.0, 2.24, w.x) * band(p.y - 10.9, 1.47, w.y);
    \\                    vec3 cabinet = vec3(0.044,0.054,0.082) + detail * 0.09;
    \\                    cabinet += vec3(0.16,0.12,0.10) * band(p.y - 9.2, 0.14, w.y);
    \\                    detail = mix(detail, cabinet, max(counter, till));
    \\                }
    \\                float strip = band(x, 14.64, w.x) * band(p.y - 33.5, 0.61, w.y);
    \\                detail = mix(detail, vec3(1.44,1.32,1.19), strip);
    \\            }
    \\            vec3 trim = vec3(0.028,0.041,0.060) + vec3(0.125,0.153,0.179) * lip;
    \\            c = mix(c, mix(detail, trim, frame), resolved);
    \\        }
    \\    } else if (abs(gain.x - 0.47451) < 0.001 && max(span.x, span.y) < 0.85) {
    \\        vec2 p = mod(texel - 0.5 + 8.0, 16.0) - 8.0;
    \\        vec2 w = max(span * 0.54, vec2(0.045));
    \\        float edge = max(band(p.x, 0.43, w.x), band(p.y, 0.39, w.y));
    \\        edge = max(edge, band(abs(p.x) - 8.0, 0.19, w.x) * smoothstep(3.5,4.1,mod(p.y,16.0)));
    \\        float rim = band(p.x - 0.46, 0.11, w.x) + band(p.y - 3.23, 0.11, w.y);
    \\        vec3 join = mix(c, vec3(0.015,0.025,0.047), edge) + vec3(0.066,0.084,0.109) * rim;
    \\        c = mix(c, join, 1.0 - smoothstep(0.33,0.85,max(span.x,span.y)));
    \\#endif
    \\    }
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
// Integer room boundaries and 1/512 texel steps are exactly representable
// as half floats. Fit the pane direction in the existing desktop stride.
const Chart = [2]if (gl.mobile) f32 else f16;
fn chartCoord(u: f32, v: f32) Chart {
    return .{ @floatCast(u), @floatCast(v) };
}

const Vertex = extern struct {
    at: [3]f32,
    uv: Chart,
    rgb: Tint,
    material: u8,
    normal: [if (gl.mobile) 0 else 2]u8,
};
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
    blocks: [64]District = undefined,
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

const shop_lamps = [_]Tint{ .{ 255, 70, 32 }, .{ 20, 175, 255 }, .{ 254, 34, 147 } };
// Rotate storefronts into a dedicated strip. Towers can wrap vertically
// without ever picking up a shopfront or poster on an office floor.
const shop_size = office_size * 5 / 64;
const shop_start = office_size * 3 / 4;
const shop_count = 10;

fn shopAtlas(pixels: [][4]u8) void {
    for (shop_lamps, 0..) |neon, id| {
        const start = shop_start + id * shop_size;
        for (0..shop_size) |v| {
            for (0..shop_count * shop_size) |u| {
                // Work in 40x40 design units even on the smaller mobile page.
                const x = f(u % shop_size) * (@as(f32, 40.0) / shop_size);
                const y = f(v) * (@as(f32, 40.0) / shop_size);
                const bay = u / shop_size;
                const key = hash(713 * id + bay / 2 + 43);
                const closed = (bay + 2 * id) % 7 == 1;
                const entry = bay % 5 == 2;
                const frame = x < 1.5 or x > 38 or y < 3 or y > 37 or y == 30 or (entry and (x == 20 or y == 25));
                const handle = entry and !closed and y > 8 and y < 17 and @abs(x - 20) == 2;
                const strip = !closed and y >= 33 and y <= 34 and x > 5 and x < 35;
                const lamp = !closed and !entry and key % 3 != 1 and (x == 10 or x == 30) and y >= 23 and y <= 29;
                const aisle = @min(x, 40 - x);
                const reveal = @min(aisle, @min(38 - y, y)) * 0.09;
                const back = if (key % 5 == 0 or bay % 5 == 2) Tint{ 255, 167, 87 } else blend(neon, pearl, 0.10);
                const shelf = !entry and (key + bay) % 3 == 1 and aisle > 4 and y < 23;
                const stock = y < 9 + f(hash(u / 4 + id) % 7) and aisle > 5 and !entry;
                const ceiling = y > 25 + 0.34 * @min(aisle, 12);
                const pool = 0.36 + 0.30 * f(key % 5) / 4;
                var power = pool * @min(1, reveal + 0.15) * (0.49 + 0.02 * y);
                if (gl.mobile) {
                    if (ceiling) power *= 0.42;
                } else {
                    power *= 1.0 - 0.67 * shared.terrain.smooth(23.0 + aisle * 0.22, 29.0 + aisle * 0.22, y);
                }
                if (gl.mobile and stock) power *= 0.13;
                if (shelf and gl.mobile) {
                    const item = hash(u / 3 + v / 8);
                    const silhouette = @mod(y, 8) < 2 + f(item % 5);
                    power = if (@mod(y, 8) < 1) 0.42 else if (silhouette) 0.032 + 0.016 * f(item % 5) else 0.26;
                }
                if (closed) power = if (@mod(y, 4) == 0) 0.046 else 0.015;
                if (!gl.mobile and shelf) power *= 0.62 + 0.035 * @mod(y, 8);
                if (lamp) power = if (y <= 24) 0.90 else 0.026;
                if (frame) power = if (x == 1 or y == 2) 0.078 else 0.009;
                const light = if (strip or handle) blend(pearl, neon, 0.39) else if (frame or (shelf and @mod(y, 8) < 1)) neon else back;
                const c = shade(light, if (strip or handle) 0.94 else power);
                pixels[u * office_size + start + v] = .{ c[0], c[1], c[2], if (frame) 31 else if (closed) 112 else if (!gl.mobile and shelf) 243 else 176 };
            }
        }
        for (0..2 * shop_size) |v| {
            for (0..shop_size) |u| {
                const x = (f(u) + 0.5) * (@as(f32, 16.0) / shop_size) - 8;
                const y = (f(v) + 0.5) * (@as(f32, 16.0) / shop_size) - 19;
                const radius = x * x + y * y;
                const disk = switch (id) {
                    0 => radius <= 31 and (y > 0 or @mod(y, 3) > 0.82),
                    1 => @abs(radius - 21) < 6 or @abs(y - 0.62 * x) < 0.61,
                    else => @abs(@abs(x) + @abs(0.67 * y) - 5.4) < 0.74 or radius < 6,
                };
                // A luminous wordmark below each pictogram, baked into the
                // same poster tile as the edge tube and reflected glow.
                const word = [_][3][5]u8{
                    .{ .{ 7, 4, 7, 1, 7 }, .{ 5, 5, 5, 5, 7 }, .{ 5, 7, 7, 7, 5 } }, // SUN
                    .{ .{ 7, 2, 2, 2, 7 }, .{ 7, 5, 5, 5, 7 }, .{ 5, 7, 7, 7, 5 } }, // ION
                    .{ .{ 7, 5, 5, 5, 7 }, .{ 5, 5, 2, 5, 5 }, .{ 7, 2, 2, 2, 7 } }, // OXI
                };
                const col: usize = @intFromFloat(@max(0, x + 5.5));
                const row: usize = @intFromFloat(@max(0, @floor(-y - 7)));
                const letter = y <= -7 and row < 5 and x >= -5.5 and col < 11 and
                    col % 4 < 3 and word[id][col / 4][row] & (@as(u8, 4) >> @intCast(col % 4)) != 0;
                const wave = @abs(y + 14.5) < 0.55 or @abs(@abs(x) - 6.45) < 0.34 or @abs(y - 9.55) < 0.44;
                const rim = @abs(x) > 7.2 or y < -17.6 or y > 11.6;
                const c = if (rim) shadow else if (letter) pearl else if (disk) blend(pearl, amber, 0.11 + 0.29 * f(v) / shop_size) else if (wave) shade(neon, 0.83) else shade(neon, 0.056 + 0.46 / (1.0 + radius * 0.038));
                pixels[((shop_count * shop_size) + v) * office_size + start + u] = .{ c[0], c[1], c[2], 108 };
            }
        }
    }
}

fn offices() !gl.Id {
    const pixels = try heap.alloc([4]u8, office_size * office_size);
    defer heap.free(pixels);

    for (pixels, 0..) |*px, i| {
        const x = i % office_size;
        const y = i / office_size;
        if (x >= shop_start and x < shop_start + shop_lamps.len * shop_size and y < (shop_count + 2) * shop_size) continue;
        const u = x % 16;
        const v = y % 16;
        const floor = y / 16;
        const col = x / 16;
        // Mix individual apartments with long office floors. Keep the
        // light temperature coherent across each occupied suite.
        const suite = if (floor % 5 < 2) col else col / 3;
        const group = hash(117 + floor * 67 + suite);
        const room = hash(329 + floor * 137 + col);
        const gleam = hash(col * 151 + 28) % 41;
        const lintel = u == 0 or v < 4;
        const mullion = u == 8 and group % 4 != 1;
        const panel: u8 = if (v == 0 or u == 0) 46 else if (v == 3) 176 else if (lintel) 87 else if (mullion) 62 else @intCast(74 + gleam + room % 49 + v * 2 + (if (u == 1) @as(usize, 35) else 0));
        const lamp: Tint = if (group % 10 < 4) .{ 255, 154, 68 } else if (group % 10 < 6) .{ 78, 162, 255 } else .{ 198, 216, 237 };
        const closed = floor % 11 == 6 or floor % 17 == 2;
        const busy = hash(floor + 347 + 29 * (col / 8)) % 7 < 2;
        const occupied = !closed and ((busy and group % 7 < 4 and room % 8 != 0) or (group % 17 < 2 and room % 7 != 0) or room % 39 == 0);
        const blind = v >= 15 - room % 8 and room % 3 == 0;
        const desk = v < 7 and u >= 2 + room % 5 and u <= 8 + room % 6;
        const shade_value: f32 = if (mullion or desk) 0.14 else if (blind) (if (v % 2 == 0) 0.64 else 0.34) else if (v == 14 and u >= 3 and u <= 13) 1.42 else if (v == 15 or v == 4 or u == 1) 0.36 else 0.56 + 0.028 * f(v);
        const jamb = if (u == 1 or u == 15) @as(f32, 0.33) else 1.0;
        const strip = if (v == 13 and u > 2 and u < 13 and group % 3 == 1) @as(f32, 0.48) else 0;
        const radiant = if (lintel or !occupied) 0 else (0.21 + f(room % 61) * 0.017) * (shade_value * jamb + strip);
        const rgb = if (lintel or occupied or mullion) shade(lamp, radiant) else shade(.{ 9, 15, 24 }, (0.16 + f(room % 12) * 0.035) * (f(v) / 16));
        px.* = .{ rgb[0], rgb[1], rgb[2], panel };
    }
    shopAtlas(pixels);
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
        // Leave a full bay of guard texels against the sign strip at both ends.
        const columns = shop_start / 16 - 2;
        const bays = std.math.clamp(@round(p[1].distance(p[0]) / (cell * 0.84)), 1, columns);
        const u = (1 + @mod(@floor(p[0].x * 1.3 + p[0].z * 0.6), columns + 1 - bays)) * room_step;
        const v = @floor(p[0].x * 0.3 + p[0].y * 0.25) * room_step;
        const du = bays * room_step;
        const floor_height: f32 = if (kind == 167) 3.55 else if (kind < 120) 2.85 else 3.15;
        const dv = @max(1, @round((p[3].y - p[0].y) / floor_height)) * room_step;
        const axis = p[1].sub(p[0]).normalize();
        const normal = if (gl.mobile) [0]u8{} else [2]u8{ byte(128 + 127 * axis.z), byte(128 - 127 * axis.x) };
        for (p, 0..) |pt, i| {
            b.bounds.min.x = @min(b.bounds.min.x, pt.x);
            b.bounds.min.y = @min(b.bounds.min.y, pt.y);
            b.bounds.min.z = @min(b.bounds.min.z, pt.z);
            b.bounds.max.x = @max(b.bounds.max.x, pt.x);
            b.bounds.max.y = @max(b.bounds.max.y, pt.y);
            b.bounds.max.z = @max(b.bounds.max.z, pt.z);
            b.points.appendAssumeCapacity(.{
                .at = .{ pt.x, pt.y, pt.z },
                .uv = chartCoord(if (i == 1 or i == 2) u + du else u, if (i > 1) v + dv else v),
                .rgb = if (i > 1) upper else lower,
                .material = kind,
                .normal = normal,
            });
        }
        b.indices.appendSliceAssumeCapacity(&.{ first, first + 1, first + 2, first, first + 2, first + 3 });
    }

    fn display(b: *Builder, p: [4]Vec3, id: usize, poster: bool, span: f32) void {
        const start = b.points.items.len;
        b.quad(p, shadow, shade(shop_lamps[id], 0.34), 193, 1);
        const start_x = shop_start + f(id) * shop_size;
        const span_px = span * shop_size;
        const start_y = if (poster) shop_count * shop_size else @floor((shop_count - span) * 0.5) * shop_size;
        for (b.points.items[start..], 0..) |*pt, i| {
            const x = if (i == 1 or i == 2) span_px - 0.55 else 0.55;
            const y = if (i > 1) (if (poster) @as(f32, 2) else 1) * shop_size - 0.55 else 0.55;
            pt.uv = chartCoord((start_x + if (poster) x else y) / office_size, (start_y + if (poster) y else x) / office_size);
        }
    }

    fn panel(b: *Builder, p: [4]Vec3, color: Tint, kind: u8) void {
        b.quad(p, color, color, kind, 3.4);
    }

    fn rail(b: *Builder, a: Vec3, c: Vec3, h: f32, color: Tint, kind: u8) void {
        const rise = vec(0, h, 0);
        b.panel(.{ a, c, c.add(rise), a.add(rise) }, color, kind);
    }
};

fn facesCourse(point: Vec3, edge: Vec3) bool {
    const camera_x = 383;
    const camera_z = 290;
    return edge.z * point.x - edge.x * point.z < camera_x * @abs(edge.z) + camera_z * @abs(edge.x);
}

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
            if (a.w != c.w or a.d != c.d or a.lean != c.lean or facesCourse(left, axis)) {
                b.quad(.{ left, right, end, top }, sun, edge, kind, if (shape == .round) 2.2 else 2.75);
            }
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
fn blockCoord(data: []const u8, offset: usize, component: usize) f32 {
    return f(std.mem.readInt(i16, data[offset + 4 + component * 2 ..][0..2], .little)) / 32767.0;
}

fn cityBlock(b: *Builder, site: Site, width: f32, depth: f32, height: f32, index: usize, seed: usize) void {
    const data = @embedFile("skyline_blocks.bin");
    var cursor: usize = 0;
    for (0..index) |_| cursor += 1 + @as(usize, data[cursor]) * 28;
    const count = data[cursor];
    cursor += 1;
    const glass = tones[hash(seed + 332) % tones.len];
    var pane: usize = 0;
    var chamfered = false;
    var shell: Section = undefined;
    var previous_top: f32 = 0;
    var previous_right: f32 = 0;
    for (0..count) |_| {
        const row = data[cursor..][0..28];
        cursor += 28;
        const kind = row[3];
        // The far modules omit narrow corner trims. Each glass tier is
        // stored as four walls (+Z, +X, -Z, -X). Intersect adjacent planes
        // to close their corners, and bridge the seams under the crown.
        if (kind == 167 and pane == 0) {
            // Two tiers retain their beveled corner panels between the windows.
            chamfered = data[cursor + 3] != 167;
            const skip: usize = if (chamfered) 56 else 28;
            const right = blockCoord(data, cursor - 28 + skip, 0) * width;
            const left = blockCoord(data, cursor - 28 + 3 * skip, 0) * width;
            const bottom = blockCoord(row, 0, 1) * height;
            shell = .{ .w = (right - left) * 0.5, .lean = (right + left) * 0.5, .d = blockCoord(row, 0, 2) * depth, .y = previous_top };
            if (bottom > 0 and right > previous_right + 0.25 * width) roof(b, site, shell, shadow);
            previous_right = right;
            previous_top = blockCoord(row, 12, 1) * height;
        }
        var pts: [4]Vec3 = undefined;
        for (&pts, 0..) |*point, i| {
            if (kind == 167 and !chamfered) {
                const corner = (7 - pane - @as(usize, @intFromBool(i == 1 or i == 2))) % 4;
                point.* = shell.point(site, corner, 4, .plain);
                if (i >= 2) point.y = previous_top;
                continue;
            }
            var local: [3]f32 = undefined;
            for (&local, 0..) |*out, k| out.* = blockCoord(row, i * 6, k);
            point.* = site.at(local[0] * width, local[1] * height, local[2] * depth);
        }
        if (kind == 167) pane = (pane + 1) % 4;
        const source = row[0..3].*;
        const axis = pts[1].sub(pts[0]).normalize();
        if (kind == 167 and !facesCourse(pts[0], axis.neg())) continue;
        const west = @max(0, -0.84 * axis.z - 0.54 * axis.x);
        const facing = 0.40 + 0.61 * west + 0.22 * @abs(axis.x);
        const floor = std.math.clamp(pts[0].y / height, 0, 1);
        const face = if (kind == 0) shade(source, 0.46) else blend(glass, source, 0.12);
        const low = shade(face, facing * (0.48 + 0.44 * floor));
        const high = shade(face, facing * (1.33 + 0.28 * floor));
        const light = blend(source, lamps[hash(seed + 31) % lamps.len], 0.68);
        if (kind == luminous) {
            b.panel(pts, light, luminous);
        } else if (kind == 0 and pts[1].distance(pts[0]) > 8 and @abs(pts[3].y - pts[0].y) >= 10) {
            // Broad service cores get narrow, low-transmission glazing.
            b.quad(pts, low, high, 61, 1.8);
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
        if (index == 7 * sections / 12 or index == 11 * sections / 12) b.block();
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
    roof(b, s, deck, shadow);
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

const arcades = [_][6]f32{
    .{ -225, -202, 0, 23, 13, 11 },
    .{ -111, -198, 0, 23, 15, 18 },
    .{ -29, -206, 0, 28, 14, 12 },
    .{ 43, -198, 0, 25, 15, 21 },
    .{ 109, -208, 0, 29, 20, 11 },
    .{ 181, -204, 0, 31, 19, 16 },
    .{ 258, -165, 0.7, 19, 15, 10 },
    .{ 47, -132, 3.1416, 25, 10, 14 },
    .{ -71, -132, 3.1416, 32, 11, 13 },
    .{ 108, 156, 3.89, 19, 18, 13 },
    .{ 56, 120, 3.7, 15, 15, 16 },
    .{ -72, 112, 3.1416, 27, 17, 14 },
    .{ -127, 127, 2.6, 20, 12, 10 },
    .{ -289, 138, 4.71, 24, 16, 14 },
    .{ -26, 73, 0, 23, 12, 13 },
    .{ 68, 66, -0.27, 21, 13, 12 },
    .{ -353, 122, 1.57, 31, 16, 13 },
    .{ -359, 54, 1.57, 25, 16, 20 },
    .{ -303, 9, 2.61, 22, 13, 15 },
    .{ -231, 8, 3.1416, 29, 17, 13 },
    .{ -137, 10, 3.1416, 31, 12, 12 },
    .{ -63, 13, 3.1416, 28, 15, 15 },
    .{ -180, -67, 0, 27, 14, 10 },
    .{ -270, -44, 0.62, 24, 16, 17 },
    .{ -335, -72, 0.97, 24, 13, 17 },
    .{ -356, -157, 1.57, 24, 20, 10 },
    .{ -182, 239, 0, 26, 17, 13 },
    .{ -246, 242, 0, 23, 20, 15 },
    .{ 354, -115, 4.71, 29, 17, 16 },
    .{ 360, 113, 4.71, 36, 11, 12 },
    .{ 294, 259, -0.72, 16, 11, 18 },
    .{ 233, 270, 0, 29, 15, 14 },
    .{ 159, 270, 0, 30, 21, 10 },
    .{ 92, 274, 0.71, 13, 10, 16 },
};

fn shopColor(lot: [6]f32, seed: usize) usize {
    const district_id: usize = if (lot[1] < -120) 1 else if (lot[0] < -70) 0 else 2;
    return if (seed % 4 == 1) (district_id + 1) % shop_lamps.len else district_id;
}

// Sample the actual shop rows once at each asphalt edge. Positive values
// carry the warm shop light, negative values carry the harbour blue.
pub fn arcadeSpill(at: Vec3) u8 {
    var light: f32 = 0;
    for (arcades, 0..) |lot, i| {
        const dx = at.x - lot[0];
        const dz = at.z - lot[1];
        if (dx * dx + dz * dz > 58 * 58) continue;
        const site = Site.place(lot[0], lot[1], lot[2]);
        const delta = at.sub(site.center);
        const front = -delta.dot(site.back);
        if (front <= 0 or front >= 34) continue;
        const x = delta.dot(site.side);
        const end = shared.terrain.smooth(lot[3] - 6, lot[3] + 3, @abs(x));
        const entry = (roll(i + 6) - 0.5) * lot[3];
        const focus = 1.0 - shared.terrain.smooth(0, 9, @abs(x - entry));
        const amount = (1.0 - end) * (1.0 - shared.terrain.smooth(6, 34, front)) * (0.54 + 0.46 * focus);
        if (amount > @abs(light)) light = if (shopColor(lot, i) == 1) -amount else amount;
    }
    return byte(128 + 127 * light);
}

fn arcade(b: *Builder, lot: [6]f32, seed: usize) void {
    const s = Site.place(lot[0], lot[1], lot[2]);
    const w = lot[3];
    const d = lot[4];
    const h = lot[5] + 3;
    const id = shopColor(lot, seed);
    const neon = if (seed % 5 == 0) amber else shop_lamps[id];
    const stone = blend(tones[hash(seed + 139) % tones.len], neon, 0.19);
    const base: Section = .{ .y = 2.9, .w = w, .d = d * 0.5 };
    const top = base.shift(h - base.y, 1, 0);
    var block = s;
    block.center = s.at(0, 0, d * 0.5);
    block.band(b, base, top, stone, 121, .plain);
    roof(b, block, top, .{ 45, 57, 78 });

    const canopy = 6.85 + roll(seed + 150) * 0.74;
    const trim = blend(stone, .{ 134, 154, 170 }, 0.23);
    const bays: usize = if (w > 24) 5 else 3;
    for (1..bays) |j| {
        const x = w * (2 * f(j) / f(bays) - 1);
        const r: f32 = if (seed % 3 == 0) 0.49 else 0.23;
        const plinth = canopy + 0.23;
        b.quad(.{ s.at(x - r, plinth, -0.36), s.at(x + r, plinth, -0.36), s.at(x + r, h, -0.36), s.at(x - r, h, -0.36) }, shadow, trim, 0, 1);
    }
    b.rail(s.at(-w, h - 0.68, -0.41), s.at(w, h - 0.68, -0.41), 0.74, trim, 0);
    if (seed % 3 != 0) {
        const upper: Section = .{ .y = h, .w = w * (0.35 + 0.25 * roll(seed + 542)), .d = d * 0.34, .lean = if (seed % 2 == 0) w * 0.32 else -w * 0.32 };
        const parapet = upper.shift(2.6 + 3.6 * roll(seed + 656), 1, 0);
        block.band(b, upper, parapet, marine, 109, .plain);
        roof(b, block, parapet, .{ 63, 72, 92 });
    }
    const underside = blend(.{ 34, 39, 57 }, neon, 0.68);
    const edge = -1.78 - roll(seed + 854);
    const left = s.at(-w, canopy, edge);
    const right = s.at(w, canopy, edge);
    b.display(.{ s.at(-w, 3.0, -0.09), s.at(w, 3.0, -0.09), s.at(w, canopy, -0.09), s.at(-w, canopy, -0.09) }, id, false, @min(shop_count, @round(w * 0.5)));
    b.quad(.{ left, right, s.at(w, canopy, 0), s.at(-w, canopy, 0) }, shadow, underside, 0, 1);
    b.rail(left, right, 0.68, blend(marine, neon, 0.24), 0);
    b.rail(s.at(-w, canopy + 0.68, edge), s.at(w, canopy + 0.68, edge), 0.14, shade(neon, 0.81), luminous);
    const entrance = (roll(seed + 6) - 0.5) * w;
    const span = w * (0.105 + 0.245 * roll(seed + 981));
    b.rail(s.at(entrance - span, canopy + 0.09, edge - 0.04), s.at(entrance + span, canopy + 0.09, edge - 0.04), 0.19, neon, luminous);
    // Two existing pavement quads share the storefront's texel span.
    // One strip below each half replaces the old triangles of solid light.
    const outer = edge - 8.2;
    const pane_count = @min(shop_count, @round(w * 0.5));
    const row = @floor((shop_count - pane_count) * 0.5) * shop_size;
    const start_x = shop_start + f(id) * shop_size;
    for (0..2) |half| {
        const x0: f32 = if (half == 0) -w else 0;
        const x1 = x0 + w;
        const start = b.points.items.len;
        b.quad(.{ s.at(x0, 3.05, -0.11), s.at(x1, 3.05, -0.11), s.at(x1, 3.05, outer), s.at(x0, 3.05, outer) }, .{ 14, 19, 32 }, .{ 13, 18, 32 }, 220, 1);
        for (b.points.items[start..], 0..) |*pt, k| {
            const part = f(half + @as(usize, @intFromBool(k == 1 or k == 2))) * 0.5;
            const height: f32 = if (k < 2) 0.55 else shop_size - 0.55;
            pt.uv = chartCoord((start_x + height) / office_size, (row + 0.55 + part * (pane_count * shop_size - 1.1)) / office_size);
        }
    }
    for ([_]f32{ -1, 1 }) |sign| {
        const jamb = sign * (w - 0.79);
        b.rail(s.at(jamb - 0.38, 3, edge + 0.33), s.at(jamb + 0.38, 3, edge + 0.33), canopy - 3, stone, 0);
    }
    if (seed % 3 == 0) return;
    const fin = if (seed % 2 == 0) w - 1.7 else -w + 1.7;
    const lower = canopy + 0.86;
    const rise = @min(h - lower - 0.47, 9.4);
    // Both approaches see the illuminated face. Keep the 2:1 artwork
    // undistorted even when a low parapet shortens the sign.
    const tip = -0.04 - 0.5 * (rise - 0.16);
    const near = fin - 0.075;
    const far = fin + 0.075;
    b.rail(s.at(near, lower, tip), s.at(far, lower, tip), rise, shade(neon, 0.82), luminous);
    for ([_]f32{ near, far }) |x| {
        const z0: f32 = if (x == near) tip else -0.04;
        const z1: f32 = if (x == near) -0.04 else tip;
        b.display(.{ s.at(x, lower + 0.08, z0), s.at(x, lower + 0.08, z1), s.at(x, lower + rise - 0.08, z1), s.at(x, lower + rise - 0.08, z0) }, id, true, 1);
    }
}

fn lightbox(b: *Builder, s: Site, id: usize) void {
    const light = shop_lamps[id];
    b.display(.{ s.at(-1.05, 3, 0), s.at(1.05, 3, 0), s.at(1.05, 7.1, 0), s.at(-1.05, 7.1, 0) }, id, true, 1);
    for ([_]f32{ -1, 1 }) |sign| {
        const x = 1.05 * sign;
        b.rail(s.at(x, 3, 0), s.at(x, 3, 0.39), 4.1, marine, 0);
    }
    b.quad(.{ s.at(-2.3, 3.032, -4.2), s.at(2.3, 3.032, -4.2), s.at(0.95, 3.032, 0), s.at(-0.95, 3.032, 0) }, .{ 14, 20, 36 }, shade(light, 0.35), luminous, 1);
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
        if (i % 2 == 0) b.block();
        podium(b, p[0], p[1], p[2], p[3], p[4], i * 17 + 41);
    }
    for (arcades, 0..) |lot, i| {
        if (i % 2 == 0) b.block();
        arcade(b, lot, i);
        switch (i) {
            3 => lightbox(b, Site.place(46, -219.5, -1.85), 1),
            16 => lightbox(b, Site.place(-314.5, 113.7, 2.85), 0),
            18 => lightbox(b, Site.place(-276.8, 56.7, -2.2), 2),
            20 => lightbox(b, Site.place(-95.4, 23.5, -1.18), 0),
            22 => lightbox(b, Site.place(-107.4, -81.5, 1.96), 2),
            32 => lightbox(b, Site.place(168.3, 223.3, 1.39), 1),
            else => {},
        }
    }
    b.block();
}

fn wharf(b: *Builder) void {
    for (0..63) |i| {
        const x = f(i) * 24 - 756;
        if (i % 3 == 0) {
            const base = vec(x, -1, -432);
            const span = vec(72, 0, 0);
            const lintel = base.add(vec(0, 7.1, 0));
            b.rail(base, base.add(span), 7.2, shadow, 0);
            b.rail(lintel, lintel.add(span), 1.67, marine, 0);
            b.rail(lintel.add(vec(0, 1.65, 0)), lintel.add(vec(72, 1.65, 0)), 0.38, shade(ice, 0.44), luminous);
        }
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
    for (0..6) |i| {
        // Merge pairs of flat underlay tiles to fund the cantilever soffits.
        const x = -1080 + f(i) * 360;
        for (0..8) |j| {
            if (i >= 2 and i < 4 and j < 3) continue;
            const z = -256 + f(j) * 172;
            b.panel(.{ vec(x, -2, z), vec(x + 360, -2, z), vec(x + 360, -2, z + 172), vec(x, -2, z + 172) }, paving, 0);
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
    gl.attribute(1, 2, if (gl.mobile) 0x1406 else 0x140B, false, @sizeOf(Vertex), @offsetOf(Vertex, "uv"));
    gl.attribute(2, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "rgb"));
    if (!gl.mobile) gl.attribute(3, 2, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "normal"));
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
        else => .{ 0.226, 0.248, 0.347, 1.0 },
    };
    scene.city.bind(&matrix, eye, scene.curtain, dusk);
    var range: ?District = null;
    var i = scene.count;
    while (i > 1) {
        i -= 1;
        const region = scene.blocks[i];
        if (!gfx.boxVisible(region.bounds)) continue;
        if (range) |*run| {
            if (region.first + region.count == run.first and i > 1) {
                run.first = region.first;
                run.count += region.count;
                continue;
            }
            emit(run.*);
        }
        range = region;
    }
    if (range) |run| emit(run);
    if (gfx.boxVisible(scene.blocks[0].bounds)) {
        scene.bay.bind(&matrix, eye, scene.tide, dusk);
        emit(scene.blocks[0]);
    }
    gl.array(0);
    gl.bind(0, gl.flat, 0);
    gl.use(0);
    gl.enable(gl.culling, true);
}
