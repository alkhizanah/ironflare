const std = @import("std");
const shared = @import("shared");
const gl = @import("skygl.zig");
const jobs = @import("jobs.zig");
const mass = @import("shared").maps.airspace_clouds;

const Vec3 = shared.math.Vec3;

pub const View = struct {
    eye: Vec3,
    forward: Vec3,
    right: Vec3,
    up: Vec3,
    wide: f32,
    tall: f32,
};

pub const Air = [air_count][4]f32;
pub const air_count = 10;

pub const Slot = struct {
    pub const mass: c_uint = 0;
    pub const grain: c_uint = 1;
    pub const cover: c_uint = 2;
    pub const reach: c_uint = 3;
};

pub const sky_lib =
    \\uniform highp vec4 air[10];
    \\vec3 skyTone(vec3 d) {
    \\    float y = max(d.y, 0.0);
    \\    float s = max(dot(d, air[0].xyz), 0.0);
    \\    float s2 = s * s;
    \\    float s8 = s2 * s2 * s2 * s2;
    \\    vec3 c = mix(air[3].rgb, air[2].rgb, 1.0 - exp2(-y * air[2].w));
    \\    return c + air[1].rgb * (0.16 * s2 + 0.3 * s8 * s8);
    \\}
    \\highp float hazeOver(highp float y0, highp float y1, highp float far) {
    \\    highp float a = exp2(-max(y0, 0.0) * air[3].w);
    \\    highp float b = exp2(-max(y1, 0.0) * air[3].w);
    \\    highp float gap = y1 - y0;
    \\    highp float mean = abs(gap) < 40.0 ? a : (a - b) / (gap * air[3].w * 0.6931);
    \\    highp float lap = far * air[1].w;
    \\    return 1.0 - exp2(-far * air[0].w * mean - lap * lap);
    \\}
    \\
;

const pass_vs =
    \\out highp vec2 at;
    \\void main() {
    \\    vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)) * 2.0 - 1.0;
    \\    at = p;
    \\    gl_Position = vec4(p, 0.0, 1.0);
    \\}
    \\
;

const march_fs = std.fmt.comptimePrint(
    \\#define FLOOR {d}.0
    \\#define TOP {d}.0
    \\#define TILE vec3({d}, {d}, {d})
    \\#define SPAN {d}.0
    \\#define INNER {d}.0
    \\
, .{ mass.floor_y, mass.top_y, 1 / mass.tile, 1 / (mass.top_y - mass.floor_y), 1 / mass.tile, mass.inner + mass.outer, mass.inner }) ++
    \\in highp vec2 at;
    \\uniform highp vec4 lens[4];
    \\uniform sampler3D mass;
    \\uniform sampler3D grain;
    \\layout(location = 0) out vec4 light;
    \\layout(location = 1) out vec4 reach;
    \\const float bumps = 150.0;
    \\void main() {
    \\    highp vec3 d = normalize(lens[1].xyz + lens[2].xyz * at.x + lens[3].xyz * at.y);
    \\    highp vec3 eye = lens[0].xyz;
    \\    float rise = abs(d.y) < 1e-4 ? 1e-4 : d.y;
    \\    highp float ta = (FLOOR - eye.y) / rise;
    \\    highp float tb = (TOP - eye.y) / rise;
    \\    highp float t = max(min(ta, tb), 0.0);
    \\    highp float stop = min(max(ta, tb), FAR);
    \\    float through = 1.0;
    \\    float bright = 0.0;
    \\    float open = 0.0;
    \\    highp float mean = 0.0;
    \\    highp float lead = 0.0;
    \\    float last = -1.0;
    \\    float away = 0.0;
    \\    float hop = 0.0;
    \\    for (int i = 0; i < STEPS; i++) {
    \\        if (t >= stop) break;
    \\        highp vec3 p = eye + d * t;
    \\        highp vec3 q = vec3(p.x, p.y - FLOOR, p.z) * TILE;
    \\        vec2 m = textureLod(mass, q.xzy, t * BLUR).rg;
    \\        float gap = m.r * SPAN - INNER;
    \\        float least = (26.0 + t * STRIDE) * (1.0 + float(i) * RUSH);
    \\        if (gap > bumps) {
    \\            hop = away > 0.0 ? away : max(gap - bumps * 0.6, least);
    \\            last = away > 0.0 ? 0.0 : gap;
    \\            away = 0.0;
    \\            t += hop;
    \\            continue;
    \\        }
    \\        float g = textureLod(grain, p * GRAIN, t * BLUR * 2.5).r;
    \\        float edge = gap + (g - 0.35) * bumps;
    \\        if (t < CLOSE && edge < 60.0) edge += (textureLod(grain, p.zxy * GRAIN * 5.3, 0.0).r - 0.42) * 44.0 * (1.0 - t / CLOSE);
    \\        if (edge < 0.0) {
    \\            if (last > 0.0) {
    \\                away = max(hop * edge / (edge - last) - 4.0 - t * 0.003, 0.0);
    \\                t -= away;
    \\                last = 0.0;
    \\                hop = 0.0;
    \\                continue;
    \\            }
    \\            hop = 26.0 + t * 0.0048 + min(-edge * 0.5, 40.0);
    \\            float thick = min(-edge / max(62.0, t * PIXEL), 1.0);
    \\            float a = thick * (1.0 - exp2(-hop * 0.03));
    \\            float w = through * a;
    \\            float h = clamp((p.y - FLOOR - 260.0) * 0.00065, 0.0, 1.0);
    \\            bright += w * m.g * mix(1.08, 0.86, g);
    \\            open += w * (0.55 + 0.35 * h) * mix(1.1, 0.8, g);
    \\            mean += w * t;
    \\            lead += w / ((t + 20.0) * (t + 20.0) * 0.000001);
    \\            through *= 1.0 - a;
    \\            if (through < 0.02) break;
    \\            last = 0.0;
    \\            away = 0.0;
    \\        } else {
    \\            hop = away > 0.0 ? away : clamp(edge * 0.8, least, 260.0);
    \\            last = away > 0.0 ? 0.0 : edge;
    \\            away = 0.0;
    \\        }
    \\        t += hop;
    \\    }
    \\    float alpha = 1.0 - through;
    \\    if (alpha < 0.004) {
    \\        light = vec4(0.0);
    \\        reach = vec4(0.0);
    \\        return;
    \\    }
    \\    mean /= alpha;
    \\    lead = 1000.0 * inversesqrt(lead / alpha) - 20.0;
    \\    float solid = min(alpha * 1.021, 1.0);
    \\    float s = max(dot(d, air[0].xyz), 0.0);
    \\    float s4 = s * s * s * s;
    \\    vec3 tone = air[5].rgb * open + air[4].rgb * bright * (1.0 + s4 * s4 * air[4].w);
    \\    tone += air[1].rgb * s4 * (1.0 - alpha) * alpha * 0.8;
    \\    tone /= alpha;
    \\    float near = clamp(1.0 - mean * 0.004, 0.0, 1.0);
    \\    tone = max(tone, mix(tone, air[5].rgb * 1.05 + air[4].rgb * 0.3, near));
    \\    float haze = hazeOver(eye.y, eye.y + d.y * mean, mean);
    \\    tone = mix(tone, skyTone(d), haze);
    \\    vec3 over = max(tone - 0.76, vec3(0.0));
    \\    tone += 0.24 * (1.0 - exp2(over * -5.0)) - over;
    \\    highp float dust = fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(0.06711, 0.00584)))) - 0.5;
    \\    light = vec4((tone + dust * 0.008) * solid, solid);
    \\    reach = vec4(vec2(sqrt(lead / FAR), sqrt(mean / FAR)) * solid, 0.0, 1.0);
    \\}
    \\
;

pub const far: f32 = 52000;

const Program = struct { id: gl.Id = 0, air: c_int = -1, lens: c_int = -1 };

var march: Program = .{};
var mass_tex: gl.Id = 0;
var grain_tex: gl.Id = 0;
pub var shade_tex: gl.Id = 0;
var blank: gl.Id = 0;
var targets: [2]gl.Id = @splat(0);
var target: gl.Id = 0;
var size: [2]c_int = @splat(0);
var ready = false;

pub var shrink: f32 = if (gl.mobile) 4 else 2;

fn fillMass(_: *const void, iz: usize) void {
    mass.fillSlice(iz);
}

const Sweep = struct { beam: mass.Beam, layer: usize };

fn sweepRow(s: *const Sweep, iz: usize) void {
    mass.lightRow(s.beam, s.layer, iz);
}

fn fillGrain(out: *const []u8, iy: usize) void {
    mass.grainLayer(out.*, iy);
}

const Making = struct { sun: Vec3, grain: []u8 };

fn make(m: *const Making) void {
    jobs.each(mass.slices, &{}, fillMass);

    var sweep = Sweep{ .beam = mass.beam(m.sun), .layer = mass.layers };

    while (sweep.layer > 0) {
        sweep.layer -= 1;
        jobs.each(mass.side, &sweep, sweepRow);
    }

    jobs.each(mass.grain_layers, &m.grain, fillGrain);
}

pub fn load(gpa: std.mem.Allocator, cover: mass.Cover, sun: Vec3) bool {
    drop();

    if (!mass.prepare(gpa, cover)) return false;

    const grain = gpa.alloc(u8, mass.grain_side * mass.grain_side * mass.grain_layers) catch return false;

    defer gpa.free(grain);

    const making: *const Making = &.{ .sun = sun, .grain = grain };

    gl.aside(making, make);
    mass_tex = gl.genTexture();
    gl.bind(0, gl.volume, mass_tex);
    gl.image3(gl.rg8, mass.side, mass.side, mass.layers, gl.rg, null);

    const slab = 8;
    var from: usize = 0;

    while (from < mass.layers) : (from += slab) {
        gl.bind(0, gl.volume, mass_tex);
        gl.slab3(mass.side, mass.side, @intCast(from), slab, gl.rg, mass.field[from * mass.side * mass.side * 2 ..].ptr);
        gl.bind(0, gl.volume, 0);
        gl.rest();
    }

    gl.bind(0, gl.volume, mass_tex);
    gl.filter(gl.volume, true, true);
    gl.param(gl.volume, 0x2801, 0x2701);
    gl.param(gl.volume, 0x8072, 0x812f);
    gl.mipmaps(gl.volume);
    gl.bind(0, gl.volume, 0);
    gl.rest();

    grain_tex = gl.genTexture();
    gl.bind(0, gl.volume, grain_tex);
    gl.image3(gl.r8, mass.grain_side, mass.grain_side, mass.grain_layers, gl.red, grain.ptr);
    gl.filter(gl.volume, true, true);
    gl.param(gl.volume, 0x2801, 0x2701);
    gl.mipmaps(gl.volume);
    gl.bind(0, gl.volume, 0);

    shade_tex = gl.genTexture();
    gl.bind(0, gl.flat, shade_tex);
    gl.image2(gl.flat, gl.r8, mass.side, mass.side, gl.red, gl.byte, mass.shade.ptr);
    gl.filter(gl.flat, true, true);
    gl.mipmaps(gl.flat);
    gl.bind(0, gl.flat, 0);
    gl.rest();

    const knobs = if (gl.mobile or gl.phone)
        "#define STEPS 72\n#define RUSH 0.02\n#define CLOSE 1300.0\n#define PIXEL 0.0045\n#define BLUR 0.00009\n#define STRIDE 0.008\n#define FAR 52000.0\n#define GRAIN vec3(0.001220703, 0.00137, 0.001220703)\n"
    else
        "#define STEPS 120\n#define RUSH 0.006\n#define CLOSE 5000.0\n#define PIXEL 0.0024\n#define BLUR 0.00003\n#define STRIDE 0.0045\n#define FAR 52000.0\n#define GRAIN vec3(0.001220703, 0.00137, 0.001220703)\n";

    march.id = gl.program(&.{pass_vs}, &.{ knobs, sky_lib, march_fs });

    if (march.id == 0) return false;

    march.air = gl.locate(march.id, "air");
    march.lens = gl.locate(march.id, "lens");
    gl.use(march.id);
    gl.set1i(gl.locate(march.id, "mass"), Slot.mass);
    gl.set1i(gl.locate(march.id, "grain"), Slot.grain);
    gl.use(0);
    blank = gl.genArray();
    ready = true;

    return true;
}

fn dropTargets() void {
    gl.dropFrame(&target);

    for (&targets) |*t| gl.dropTexture(t);

    size = @splat(0);
}

pub fn drop() void {
    ready = false;
    dropTargets();
    gl.dropTexture(&mass_tex);
    gl.dropTexture(&grain_tex);
    gl.dropTexture(&shade_tex);
    gl.dropArray(&blank);
    gl.dropProgram(&march.id);
}

fn ensure(w: c_int, h: c_int) bool {
    if (size[0] == w and size[1] == h) return true;

    dropTargets();

    for (&targets, [_]c_int{ gl.rgba8, gl.rgb10_a2 }, [_]c_uint{ gl.byte, gl.packed_ten }) |*t, internal, kind| {
        t.* = gl.genTexture();
        gl.bind(0, gl.flat, t.*);
        gl.image2(gl.flat, internal, w, h, gl.rgba, kind, null);
        gl.filter(gl.flat, false, false);
    }

    gl.bind(0, gl.flat, 0);
    target = gl.frameOf(&targets);
    size = .{ w, h };

    return gl.frameReady();
}

fn three(v: Vec3, w: f32) [4]f32 {
    return .{ v.x, v.y, v.z, w };
}

pub fn near(eye: Vec3, period: f32) Vec3 {
    const x = @as(f64, eye.x) - @floor(@as(f64, eye.x) / period) * period;
    const z = @as(f64, eye.z) - @floor(@as(f64, eye.z) / period) * period;

    return .{ .x = @floatCast(x), .y = eye.y, .z = @floatCast(z) };
}

pub fn pass(view: View, air: *const Air, w: c_int, h: c_int) void {
    if (!ready) return;

    const old = gl.frameNow();
    const seen = gl.viewportNow();
    const cw: c_int = @intFromFloat(@ceil(@as(f32, @floatFromInt(w)) / shrink));
    const ch: c_int = @intFromFloat(@ceil(@as(f32, @floatFromInt(h)) / shrink));

    if (!ensure(cw, ch)) return gl.frame(old);

    const flags = [_]c_uint{ gl.depth_test, gl.blending, gl.culling, gl.scissor };
    var kept: [flags.len]bool = undefined;

    for (flags, &kept) |f, *k| {
        k.* = gl.enabled(f);
        gl.enable(f, false);
    }

    gl.frame(target);
    gl.dropColor(2);
    gl.viewport(.{ 0, 0, cw, ch });
    gl.use(march.id);
    gl.set4(march.air, air);
    gl.set4(march.lens, &.{ three(near(view.eye, mass.tile), 0), three(view.forward, 0), three(view.right.scale(view.wide), 0), three(view.up.scale(view.tall), 0) });
    gl.bind(Slot.mass, gl.volume, mass_tex);
    gl.bind(Slot.grain, gl.volume, grain_tex);
    gl.array(blank);
    gl.drawArrays(3);
    gl.array(0);
    gl.bind(Slot.grain, gl.volume, 0);
    gl.bind(Slot.mass, gl.volume, 0);
    gl.use(0);

    for (flags, kept) |f, k| gl.enable(f, k);

    gl.frame(old);
    gl.viewport(seen);
}

pub fn bindCover() void {
    gl.bind(Slot.cover, gl.flat, targets[0]);
    gl.bind(Slot.reach, gl.flat, targets[1]);
    gl.bind(0, gl.flat, 0);
}

pub fn density(p: Vec3) f32 {
    return mass.density(p);
}

pub fn veil(from: Vec3, to: Vec3) f32 {
    return mass.veil(from, to);
}
