const std = @import("std");
const shared = @import("shared");
const gl = @import("skygl.zig");
const jobs = @import("jobs.zig");
const clouds = @import("clouds.zig");
const land = @import("airland.zig");
const places = @import("airplaces.zig");
pub const trees = @import("airtrees.zig");

const Vec3 = shared.math.Vec3;
const Environment = shared.environment;
const mass = shared.maps.airspace_clouds;
const map = shared.maps.airspace;
const View = clouds.View;
const Air = clouds.Air;

pub const clip = [2]f32{ 0.6, 160000 };

const cover_lib =
    \\uniform sampler2D cover;
    \\uniform highp vec4 screen;
    \\vec4 cloudOver() {
    \\    return texture(cover, gl_FragCoord.xy * screen.xy);
    \\}
    \\uniform sampler2D reach;
    \\vec4 cloudAt(highp float dist) {
    \\    vec4 over = cloudOver();
    \\    highp vec2 k = texture(reach, gl_FragCoord.xy * screen.xy).rg / max(over.a, 0.004);
    \\    k = k * k * 52000.0;
    \\    return over * clamp((dist - k.x + 60.0) / (2.0 * max(k.y - k.x, 0.0) + 120.0), 0.0, 1.0);
    \\}
    \\
;

const sky_vs =
    \\uniform highp vec4 lens[4];
    \\out highp vec3 way;
    \\out vec3 tone;
    \\void main() {
    \\    int k = gl_VertexID % 6;
    \\    int cell = gl_VertexID / 6;
    \\    vec2 corner = vec2(k == 1 || k == 2 || k == 4 ? 1.0 : 0.0, k == 2 || k == 4 || k == 5 ? 1.0 : 0.0);
    \\    vec2 p = (vec2(float(cell % 24), float(cell / 24)) + corner) / vec2(12.0, 8.0) - 1.0;
    \\    way = lens[1].xyz + lens[2].xyz * p.x + lens[3].xyz * p.y;
    \\    tone = skyTone(normalize(way));
    \\    gl_Position = vec4(p, 1.0, 1.0);
    \\}
    \\
;

const sky_fs =
    \\in highp vec3 way;
    \\in vec3 tone;
    \\layout(location = 0) out vec4 color;
    \\highp float spin(highp vec3 p) {
    \\    p = fract(p * 0.1031);
    \\    p += dot(p, p.yzx + 33.33);
    \\    return fract((p.x + p.y) * p.z);
    \\}
    \\void main() {
    \\    highp vec3 d = normalize(way);
    \\    vec3 c = tone;
    \\    highp float s = dot(d, air[0].xyz);
    \\    c += air[8].rgb * (smoothstep(air[8].w, air[8].w + 0.00006, s) + exp2((s - 1.0) * 2600.0) * 0.5 + exp2((s - 1.0) * 170.0) * 0.16);
    \\#ifdef STARS
    \\    if (d.y > 0.0) {
    \\        highp vec3 g = d * 190.0;
    \\        highp vec3 k = floor(g);
    \\        float star = spin(k);
    \\        float glow = max(0.0, 1.0 - length(g - k - 0.5) * 3.0);
    \\        c += vec3(0.8, 0.88, 1.0) * glow * step(0.986, star) * fract(star * 913.0) * min(d.y * 4.0, 1.0);
    \\    }
    \\#endif
    \\    highp float dust = fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(0.06711, 0.00584)))) - 0.5;
    \\    vec4 over = cloudOver();
    \\    color = vec4(min(c + dust * 0.006, vec3(1.0)) * (1.0 - over.a) + over.rgb, 1.0);
    \\}
    \\
;

const sea_vs =
    \\layout(location = 0) in highp vec2 spot;
    \\uniform highp mat4 project;
    \\uniform highp vec4 lens[4];
    \\uniform highp vec4 sea[6];
    \\out highp vec2 far;
    \\out highp vec4 fine;
    \\out highp vec2 dark;
    \\out highp vec2 coast;
    \\out vec4 way;
    \\out vec4 mist;
    \\void main() {
    \\    highp vec3 away = vec3(spot.x, -lens[0].y, spot.y);
    \\    highp float dist = length(away);
    \\    highp vec2 p = spot;
    \\    highp vec2 q = vec2(dot(p, vec2(0.8, 0.6)), dot(p, vec2(-0.6, 0.8)));
    \\    far = p * sea[0].z + sea[0].xy;
    \\    fine = vec4(q * sea[1].z + sea[1].xy, p * sea[2].z + sea[2].xy);
    \\    dark = p * sea[3].z + sea[3].xy;
    \\    coast = p * sea[5].z + sea[5].xy;
    \\    way = vec4(away / dist, exp2(-dist * 0.0006));
    \\    highp float lap = dist * air[1].w;
    \\    mist = vec4(skyTone(normalize(vec3(away.x, 0.0, away.z) + vec3(0.0001))), 1.0 - exp2(-dist * sea[4].x - lap * lap));
    \\    gl_Position = project * vec4(away, 1.0);
    \\}
    \\
;

const sea_fs =
    \\in highp vec2 far;
    \\in highp vec4 fine;
    \\in highp vec2 dark;
    \\in highp vec2 coast;
    \\in vec4 way;
    \\in vec4 mist;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D waves;
    \\uniform sampler2D shade;
    \\uniform sampler2D shore;
    \\uniform highp vec4 sea[6];
    \\void main() {
    \\    vec3 d = way.xyz;
    \\    float near = way.w;
    \\    float a = texture(waves, far).w * 2.0 - 1.0;
    \\    vec3 b = texture(waves, fine.xy).xyz * 2.0 - 1.0;
    \\    vec3 c = texture(waves, fine.zw).xyz * 2.0 - 1.0;
    \\    float lit = texture(shade, dark).r;
    \\    float rough = 1.0 + 0.55 * a;
    \\    vec2 g = (vec2(b.x * 0.8 - b.y * 0.6, b.x * 0.6 + b.y * 0.8) * sea[1].w + c.xy * sea[2].w) * rough;
    \\    float e = 1.0 - clamp(dot(g, d.xz) * 0.55 - d.y, 0.03, 1.0);
    \\    float e2 = e * e;
    \\    float fres = 0.02 + 0.72 * e2 * e2 * e;
    \\    float up = clamp(0.12 - d.y, 0.0, 1.0);
    \\    vec3 sky = mix(air[3].rgb, air[2].rgb, up * (2.6 - 1.7 * up));
    \\    vec3 h = air[0].xyz - d;
    \\    vec2 miss = h.xz / h.y + g;
    \\    float spark = exp2(-dot(miss, miss) * mix(19.0, 100.0, near)) * (0.55 + 1.05 * near);
    \\    float crest = clamp((b.z * 0.6 + c.z * 0.5 + a * 0.3 - 0.44) * 1.9, 0.0, 1.0);
    \\    vec3 deep = air[6].rgb * ((1.0 + 0.16 * a + 0.13 * b.z + 0.2 * c.z) * (0.62 + 0.38 * lit));
    \\    float shoal = texture(shore, coast).r;
    \\    vec3 clear = mix(vec3(0.05, 0.42, 0.47), vec3(0.50, 0.70, 0.60), shoal * shoal) * sea[5].w;
    \\    deep = mix(deep, clear * (0.86 + 0.14 * c.z) * (0.62 + 0.38 * lit), shoal * (1.7 - 0.8 * shoal));
    \\    float surf = clamp((shoal - 0.925 + 0.05 * c.z + 0.035 * b.z) * 16.0, 0.0, 1.0);
    \\    deep = mix(deep, air[7].rgb * (0.6 + 0.35 * lit), surf);
    \\    vec3 tone = mix(deep, sky, fres) + air[7].rgb * (crest * crest * (0.16 + 0.2 * lit) * (1.0 + c.x + c.y)) + air[9].rgb * (spark * lit);
    \\    tone = mix(tone, mist.rgb, mist.w);
    \\    vec4 over = cloudOver();
    \\    color = vec4(min(tone, vec3(1.0)) * (1.0 - over.a) + over.rgb, 1.0);
    \\}
    \\
;

const Slot = struct {
    const waves: c_uint = 0;
    const shade: c_uint = 1;
};

const Paint = struct {
    id: gl.Id = 0,
    air: c_int = -1,
    lens: c_int = -1,
    screen: c_int = -1,
    project: c_int = -1,
    extra: c_int = -1,

    fn make(vs: []const []const u8, fs: []const []const u8, extra: [*:0]const u8) Paint {
        const id = gl.program(vs, fs);

        if (id == 0) return .{};

        gl.use(id);
        gl.set1i(gl.locate(id, "cover"), clouds.Slot.cover);
        gl.set1i(gl.locate(id, "waves"), Slot.waves);
        gl.set1i(gl.locate(id, "shade"), Slot.shade);
        gl.set1i(gl.locate(id, "shore"), land.Slot.shore);
        gl.use(0);

        return .{ .id = id, .air = gl.locate(id, "air"), .lens = gl.locate(id, "lens"), .screen = gl.locate(id, "screen"), .project = gl.locate(id, "project"), .extra = gl.locate(id, extra) };
    }
};

var sky: Paint = .{};
var water: Paint = .{};
var wave_tex: gl.Id = 0;
var blank: gl.Id = 0;
var disc: gl.Id = 0;
var disc_buffers: [2]gl.Id = @splat(0);
var disc_count: c_int = 0;
pub var air_now: Air = @splat(@splat(0));
var ready = false;

const spokes = 72;
const rings = 26;

fn buildDisc() void {
    var spots: [spokes * rings + 1][2]f32 = undefined;
    var list: [(spokes * (rings - 1) * 2 + spokes) * 3]u16 = undefined;
    var n: usize = 0;

    spots[0] = .{ 0, 0 };

    for (0..rings) |j| {
        const r = 40 * std.math.pow(f32, clip[1] * 0.96 / 40.0, @as(f32, @floatFromInt(j)) / (rings - 1));

        for (0..spokes) |i| {
            const a = std.math.tau * @as(f32, @floatFromInt(i)) / spokes;

            spots[1 + j * spokes + i] = .{ @cos(a) * r, @sin(a) * r };
        }
    }

    for (0..spokes) |i| {
        const k = (i + 1) % spokes;

        for ([_]usize{ 0, 1 + k, 1 + i }) |v| {
            list[n] = @intCast(v);
            n += 1;
        }

        for (0..rings - 1) |j| {
            const a = 1 + j * spokes;
            const b = a + spokes;

            for ([_]usize{ a + i, a + k, b + k, a + i, b + k, b + i }) |v| {
                list[n] = @intCast(v);
                n += 1;
            }
        }
    }

    disc = gl.genArray();
    gl.array(disc);
    disc_buffers[0] = gl.buffer(gl.vertices, std.mem.sliceAsBytes(&spots));
    disc_buffers[1] = gl.buffer(gl.indices, std.mem.sliceAsBytes(list[0..n]));
    gl.attribute(0, 2, 0x1406, false, 8, 0);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);
    disc_count = @intCast(n);
}

const wave_side = 256;
const Ripple = struct { x: f32, z: f32, size: f32, phase: f32 };
const Swell = struct { ripples: [72]Ripple, out: []u8 };

fn knot(x: usize, z: usize, period: usize, salt: u32) f32 {
    var h: u32 = @intCast((x % period) * 7919 + (z % period) * 104729);

    h = (h +% salt) *% 2654435761;
    h ^= h >> 15;
    h *%= 2246822519;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn gust(i: usize, j: usize) f32 {
    var sum: f32 = 0;
    var size: f32 = 0.5;

    for ([_]usize{ 5, 11, 23, 47 }) |period| {
        const x = @as(f32, @floatFromInt(i)) / wave_side * @as(f32, @floatFromInt(period));
        const z = @as(f32, @floatFromInt(j)) / wave_side * @as(f32, @floatFromInt(period));
        const xi: usize = @intFromFloat(x);
        const zi: usize = @intFromFloat(z);
        const fx = shared.terrain.smooth(0, 1, x - @floor(x));
        const fz = shared.terrain.smooth(0, 1, z - @floor(z));
        const top = std.math.lerp(knot(xi, zi, period, 5), knot(xi + 1, zi, period, 5), fx);
        const low = std.math.lerp(knot(xi, zi + 1, period, 5), knot(xi + 1, zi + 1, period, 5), fx);

        sum += (std.math.lerp(top, low, fz) * 2 - 1) * size;
        size *= 0.55;
    }

    return std.math.clamp(sum * 1.25, -1, 1);
}

fn waveRow(s: *const Swell, j: usize) void {
    const v = @as(f32, @floatFromInt(j)) / wave_side * std.math.tau;

    for (0..wave_side) |i| {
        const u = @as(f32, @floatFromInt(i)) / wave_side * std.math.tau;
        var h: f32 = 0;
        var gx: f32 = 0;
        var gz: f32 = 0;

        for (s.ripples) |r| {
            const t = r.x * u + r.z * v + r.phase;
            const c = @cos(t);

            h += r.size * @sin(t);
            gx += r.size * r.x * c;
            gz += r.size * r.z * c;
        }

        const lift = std.math.clamp(h * 0.26, -1, 1);
        const peak = lift * @abs(lift) * 0.4 + lift * 0.6;
        const out = s.out[(j * wave_side + i) * 4 ..][0..4];

        for (out, [4]f32{ gx * 0.034, gz * 0.034, peak, gust(i, j) }) |*o, q| o.* = @intFromFloat(std.math.clamp(q * 0.5 + 0.5, 0, 1) * 255);
    }
}

fn makeWaves(s: *Swell) void {
    jobs.each(wave_side, s, waveRow);
}

fn buildWaves(gpa: std.mem.Allocator) bool {
    const out = gpa.alloc(u8, wave_side * wave_side * 4) catch return false;

    defer gpa.free(out);

    var s = Swell{ .ripples = undefined, .out = out };
    var seed: u32 = 77;

    for (&s.ripples, 0..) |*r, i| {
        var roll: [4]f32 = undefined;

        for (&roll) |*v| {
            seed = seed *% 1664525 +% 1013904223;
            v.* = @as(f32, @floatFromInt(seed >> 8)) / 16777216;
        }

        const k = 2.5 * std.math.pow(f32, 22, (@as(f32, @floatFromInt(i)) + roll[0]) / s.ripples.len);
        const a = 0.7 + (roll[1] + roll[2] - 1) * 1.7;

        r.* = .{ .x = @round(@cos(a) * k), .z = @round(@sin(a) * k), .size = 2.6 / std.math.pow(f32, k, 0.92), .phase = roll[3] * std.math.tau };
    }

    gl.aside(&s, makeWaves);
    wave_tex = gl.genTexture();
    gl.bind(0, gl.flat, wave_tex);
    gl.image2(gl.flat, gl.rgba8, wave_side, wave_side, gl.rgba, gl.byte, out.ptr);
    gl.filter(gl.flat, true, true);
    gl.mipmaps(gl.flat);

    @import("glproc.zig").surfaceAnisotropy(gl.flat);

    gl.bind(0, gl.flat, 0);

    return true;
}

fn times(c: [3]f32, k: f32) [3]f32 {
    return .{ c[0] * k, c[1] * k, c[2] * k };
}

fn mixed(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k };
}

fn four(c: [3]f32, w: f32) [4]f32 {
    return .{ c[0], c[1], c[2], w };
}

pub fn airFor(id: Environment.Id, sun: Vec3) Air {
    const p = id.definition();
    const day = id == .midday;
    const grey = p.clouds > 0.9;
    const top: [3]f32 = if (day) .{ 0.070, 0.218, 0.487 } else if (id == .dawn) .{ 0.24, 0.42, 0.66 } else p.top;
    const rim: [3]f32 = if (day) .{ 0.785, 0.832, 0.899 } else if (id == .dawn) .{ 0.90, 0.79, 0.73 } else p.rim;
    const strong = @max(p.direct[0], @max(p.direct[1], p.direct[2]));
    const warm = times(p.direct, 1 / strong);
    const power: f32 = if (p.night > 0) 0.36 else if (grey) 0.34 else 0.62;
    const fill: [3]f32 = if (day) .{ 0.53, 0.60, 0.70 } else if (grey) times(rim, 0.86) else if (p.night > 0) mixed(times(rim, 0.6), .{ 0.10, 0.14, 0.22 }, 0.5) else mixed(times(mixed(top, rim, 0.5), 0.72), .{ 0.42, 0.42, 0.46 }, 0.4);
    const deep: [3]f32 = if (day) .{ 0.018, 0.108, 0.20 } else if (id == .golden_hour or id == .dawn) .{ 0.05, 0.10, 0.155 } else mixed(times(top, 0.32), times(rim, 0.14), 0.4);
    const glow: f32 = if (p.night > 0) 0.07 else if (grey) 0.03 else if (day) 0.34 else 0.62;
    const disk: f32 = if (grey) 0 else 1;

    return .{
        .{ sun.x, sun.y, sun.z, 1.0 / 15000.0 },
        four(times(warm, glow), 1.0 / 62000.0),
        four(top, 5.5),
        four(rim, 1.0 / 1700.0),
        four(times(warm, power), if (grey) 0.1 else 0.55),
        four(fill, 0),
        four(deep, 0),
        four(times(mixed(rim, .{ 1, 1, 1 }, 0.5), if (p.night > 0) 0.25 else 0.8), p.night),
        four(times(warm, disk), if (p.night > 0) 0.99994 else 0.99985),
        four(times(warm, if (p.night > 0) 0.4 else if (grey) 0.05 else 1.15), 0),
    };
}

pub fn coverFor(id: Environment.Id) mass.Cover {
    return switch (id) {
        .overcast => .closed,
        .rainy => .closed,
        else => .broken,
    };
}

fn lampPower(id: Environment.Id) f32 {
    if (id.definition().night > 0) return 1;

    return switch (id) {
        .midday => 0,
        .dawn, .golden_hour => 0.55,
        else => 0.7,
    };
}

pub fn smokeLight() [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, air_now[4][0..3], air_now[5][0..3], [_]f32{ 1.12, 1.16, 1.2 }) |*o, beam, fill, full| o.* = @min((beam + fill) / full, 1);

    return out;
}

fn groundLight(from: clouds.Air, night: bool) clouds.Air {
    var out = from;
    var sum: f32 = 0;

    for (from[4][0..3], from[5][0..3], [_]f32{ 0.3, 0.55, 0.15 }) |d, s, k| sum += k * (s * 0.57 + d / 0.62 * 1.02 * @max(from[0][1], 0));

    const lift = std.math.pow(f32, @max(1.0 / @max(sum, 0.05), 1), @as(f32, if (night) 0.42 else 0.6));

    for (out[4][0..3], out[5][0..3]) |*d, *s| {
        d.* *= lift;
        s.* *= lift;
    }

    return out;
}

pub fn load(gpa: std.mem.Allocator, id: Environment.Id, sun: Vec3) bool {
    drop();
    air_now = airFor(id, sun);

    if (!clouds.load(gpa, coverFor(id), sun)) return false;
    if (!buildWaves(gpa)) return false;

    const ground = groundLight(air_now, id.definition().night > 0);

    if (!land.load(std.heap.page_allocator, &ground, cover_lib)) return false;
    if (!places.load(std.heap.page_allocator, &ground, cover_lib, land.shade_ratio, std.math.clamp(id.definition().night, 0, 1), lampPower(id))) return false;

    gl.rest();
    trees.load(&ground);
    gl.rest();
    sky = Paint.make(&.{ clouds.sky_lib, sky_vs }, &.{ if (id.definition().night > 0) "#define STARS\n" else "\n", clouds.sky_lib, cover_lib, sky_fs }, "none");
    gl.rest();
    water = Paint.make(&.{ clouds.sky_lib, sea_vs }, &.{ clouds.sky_lib, cover_lib, sea_fs }, "sea");

    if (sky.id == 0 or water.id == 0) return false;

    blank = gl.genArray();
    buildDisc();
    ready = true;

    return true;
}

pub fn drop() void {
    ready = false;
    clouds.drop();
    land.drop(std.heap.page_allocator);
    places.drop();
    trees.drop();
    gl.dropTexture(&wave_tex);
    gl.dropProgram(&sky.id);
    gl.dropProgram(&water.id);
    gl.dropArray(&blank);
    gl.dropArray(&disc);

    for (&disc_buffers) |*b| gl.dropBuffer(b);
}

fn shift(at: f64, k: f64) f32 {
    const v = at * k;

    return @floatCast(v - @floor(v));
}

fn waveSlot(eye: Vec3, size: f32, turned: bool, time: f32, drift: [2]f32, strength: f32) [4]f32 {
    const k: f64 = 1 / @as(f64, size);
    const x: f64 = if (turned) @as(f64, eye.x) * 0.8 + @as(f64, eye.z) * 0.6 else eye.x;
    const z: f64 = if (turned) @as(f64, eye.x) * -0.6 + @as(f64, eye.z) * 0.8 else eye.z;

    return .{ shift(x + @as(f64, drift[0]) * time, k), shift(z + @as(f64, drift[1]) * time, k), @floatCast(k), strength };
}

fn useful(p: Paint, view: View, size: [2]f32) void {
    gl.use(p.id);
    gl.set4(p.air, &air_now);
    gl.set4(p.lens, &.{ .{ view.eye.x, view.eye.y, view.eye.z, 0 }, .{ view.forward.x, view.forward.y, view.forward.z, 0 }, vecOf(view.right.scale(view.wide)), vecOf(view.up.scale(view.tall)) });
    gl.set4(p.screen, &.{.{ 1 / size[0], 1 / size[1], 0, 0 }});
}

fn vecOf(v: Vec3) [4]f32 {
    return .{ v.x, v.y, v.z, 0 };
}

pub fn prepass(view: View, w: c_int, h: c_int) void {
    if (ready) clouds.pass(view, &air_now, w, h);
}

pub fn paint(view: View, project: *const [16]f32, size: [2]f32, time: f32) void {
    if (!ready) return;

    const flags = [_]c_uint{ gl.blending, gl.culling, gl.depth_test };
    var kept: [flags.len]bool = undefined;

    for (flags, &kept, [_]bool{ false, false, true }) |f, *k, want| {
        k.* = gl.enabled(f);
        gl.enable(f, want);
    }

    clouds.bindCover();
    gl.depthTest(gl.less_equal);
    _ = places.paint(.solid, view, project, &air_now, size);
    trees.paint(view, project);
    land.paint(view, project, &air_now, size);
    _ = places.paint(.shadow, view, project, &air_now, size);
    useful(water, view, size);
    gl.setMatrix(water.project, project);

    const eye = view.eye;
    const s = Vec3{ .x = air_now[0][0], .y = @max(air_now[0][1], 0.2), .z = air_now[0][2] };
    const lift = mass.floor_y / s.y;
    const low = @exp2(-@max(eye.y, 0) * air_now[3][3]);
    const mean = if (eye.y < 40) 1 else (1 - low) / (eye.y * air_now[3][3] * 0.6931);

    gl.set4(water.extra, &.{
        waveSlot(eye, 6100, false, time, .{ 9, 4 }, 0),
        waveSlot(eye, 1130, true, time, .{ 9, 3 }, 0.2),
        waveSlot(eye, 104, false, time, .{ 4.1, 1.9 }, 0.27),
        .{ shift(@as(f64, eye.x) + s.x * lift, 1 / @as(f64, mass.tile)), shift(@as(f64, eye.z) + s.z * lift, 1 / @as(f64, mass.tile)), 1 / mass.tile, 0 },
        .{ air_now[0][3] * mean, 0, 0, 0 },
        .{ (eye.x + map.reach + 20) / (2 * map.reach), (eye.z + map.reach + 20) / (2 * map.reach), 1 / (2 * map.reach), @max(air_now[4][0], air_now[4][1]) / 0.62 },
    });
    gl.bind(Slot.shade, gl.flat, clouds.shade_tex);
    gl.bind(Slot.waves, gl.flat, wave_tex);
    gl.bind(land.Slot.shore, gl.flat, land.shore_tex);
    gl.array(disc);
    gl.drawElements(0, disc_count, false);
    useful(sky, view, size);
    gl.depthWrites(false);
    gl.array(blank);
    gl.drawArrays(24 * 16 * 6);
    gl.array(0);
    gl.depthWrites(true);
    places.shine(view, project, &air_now, size);
    gl.bind(land.Slot.shore, gl.flat, 0);
    gl.bind(Slot.shade, gl.flat, 0);
    gl.bind(clouds.Slot.cover, gl.flat, 0);
    gl.bind(clouds.Slot.reach, gl.flat, 0);
    gl.bind(0, gl.flat, 0);
    gl.use(0);

    for (flags, kept) |f, k| gl.enable(f, k);
}
