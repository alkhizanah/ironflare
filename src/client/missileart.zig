const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const jobs = @import("jobs.zig");
const mesh = @import("mesh.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const vec = math.vec;
const phone = assets.mobile;

pub const Shape = enum { sea, air, ground };

pub const Flight = struct {
    shape: Shape = .ground,
    pos: Vec3,
    along: Vec3,
    turn: f32 = 0,
    scale: f32 = 1,
    steer: Vec3 = .{},
    burn: f32 = 0,
};

pub const missile_tail: f32 = 1.86;
pub const nozzle: std.EnumArray(Shape, f32) = .init(.{ .sea = 0.105, .air = 0.062, .ground = 0.12 });

const every = std.enums.values(Shape);
const shapes = every.len;
const sheets = [_][]const u8{ "c", "n", "m" };
const close_reach: f32 = 14;
const mid_reach: f32 = 60;
const near_reach: f32 = if (phone) 30 else mid_reach;
const steer_most: f32 = 0.38;

const Fin = struct { root: [2]f32, tip: [2]f32, at: f32, reach: f32 };
const Form = struct { hinge: f32, radius: f32, nose: f32, fins: [3]Fin };

const no_fin: Fin = .{ .root = .{ 0, 0 }, .tip = .{ 0, 0 }, .at = 9, .reach = 0 };
const forms: std.EnumArray(Shape, Form) = .init(.{
    .sea = .{
        .hinge = 1.46,
        .radius = 0.17,
        .nose = -2.1,
        .fins = .{
            .{ .root = .{ -0.36, 0.42 }, .tip = .{ 0.04, 0.38 }, .at = 0.166, .reach = 0.32 },
            .{ .root = .{ 0.56, 0.85 }, .tip = .{ 0.71, 0.84 }, .at = 0.172, .reach = 0.17 },
            .{ .root = .{ 1.24, 1.67 }, .tip = .{ 1.47, 1.7 }, .at = 0.17, .reach = 0.31 },
        },
    },
    .air = .{
        .hinge = 1.58,
        .radius = 0.1,
        .nose = -1.815,
        .fins = .{
            .{ .root = .{ -1.3, -0.93 }, .tip = .{ -1.03, -0.95 }, .at = 0.097, .reach = 0.17 },
            .{ .root = .{ -0.12, 1.24 }, .tip = .{ 0.16, 1.22 }, .at = 0.097, .reach = 0.095 },
            .{ .root = .{ 1.45, 1.71 }, .tip = .{ 1.6, 1.74 }, .at = 0.112, .reach = 0.2 },
        },
    },
    .ground = .{
        .hinge = 1.38,
        .radius = 0.185,
        .nose = -0.44,
        .fins = .{
            .{ .root = .{ -0.02, 1.16 }, .tip = .{ 0.92, 1.14 }, .at = 0.181, .reach = 0.2 },
            .{ .root = .{ 1.24, 1.53 }, .tip = .{ 1.33, 1.56 }, .at = 0.194, .reach = 0.25 },
            no_fin,
        },
    },
});

const vs_src =
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform vec4 steer;
    \\uniform vec3 hinge;
    \\out vec2 uv;
    \\out vec3 at;
    \\out vec3 nrm;
    \\void main() {
    \\    vec3 p = vertexPosition;
    \\    vec3 n = vertexNormal;
    \\    float code = vertexColor.r * 255.0 / 40.0;
    \\    if (code > 0.5) {
    \\        int k = int(code + 0.5) - 1;
    \\        float turn = 0.7853982 + 1.5707963 * float(k);
    \\        float angle = k == 0 ? steer.x : k == 1 ? steer.y : k == 2 ? steer.z : steer.w;
    \\        vec3 side = vec3(-sin(turn), cos(turn), 0.0);
    \\        float c = cos(angle);
    \\        float s = sin(angle);
    \\        p.z -= hinge.x;
    \\        float a = dot(p, side);
    \\        float b = dot(n, side);
    \\        p += side * (a * c + p.z * s - a) + vec3(0.0, 0.0, p.z * c - a * s - p.z);
    \\        n += side * (b * c + n.z * s - b) + vec3(0.0, 0.0, n.z * c - b * s - n.z);
    \\        p.z += hinge.x;
    \\    }
    \\    uv = vertexTexCoord;
    \\    at = p;
    \\    nrm = n;
    \\    gl_Position = mvp * vec4(p, 1.0);
    \\}
;

const fs_src =
    \\in vec2 uv;
    \\in vec3 at;
    \\in vec3 nrm;
    \\uniform sampler2D texture0;
    \\uniform sampler2D bumpMap;
    \\uniform sampler2D wearMap;
    \\uniform vec3 eye;
    \\uniform vec3 sunDir;
    \\uniform vec3 up;
    \\uniform vec3 sunCol;
    \\uniform vec3 skyTop;
    \\uniform vec3 skyLow;
    \\uniform vec3 below;
    \\uniform vec4 haze;
    \\uniform vec4 fire;
    \\uniform vec4 fins[3];
    \\uniform vec4 tips[3];
    \\uniform vec3 hinge;
    \\uniform float glass;
    \\out vec4 finalColor;
    \\float lobe(float nh, float a) {
    \\    float d = nh * nh * (a * a - 1.0) + 1.0;
    \\    return a * a / (3.1416 * d * d);
    \\}
    \\vec3 scene(float h, float blur) {
    \\    float w = 0.015 + 0.75 * blur;
    \\    vec3 sky = mix(skyLow * 1.12, skyTop, smoothstep(0.0, 0.8, max(h, 0.0)));
    \\    vec3 sea = below * mix(1.0 + 0.7 * smoothstep(-0.35, 0.0, h), 1.0, blur);
    \\    return mix(sea, sky, smoothstep(-w, w, h));
    \\}
    \\float sunSeen(vec3 p, vec3 n) {
    \\    float seen = 1.0;
    \\    float flat2 = max(dot(sunDir.xy, sunDir.xy), 1e-5);
    \\    float r = length(p.xy);
    \\    if (r > hinge.y * 1.03) {
    \\        float t = -dot(p.xy, sunDir.xy) / flat2;
    \\        float gap = length(p.xy + sunDir.xy * t);
    \\        float z = p.z + sunDir.z * t;
    \\        float past = smoothstep(hinge.y - 0.006, hinge.y + 0.004, gap);
    \\        if (t > 0.0 && z < 1.84 && z > hinge.z) seen = past;
    \\    }
    \\#ifndef PHONE
    \\    p += n * 0.004;
    \\    for (int k = 0; k < 4; k++) {
    \\        float turn = 0.7853982 + 1.5707963 * float(k);
    \\        vec2 outward = vec2(cos(turn), sin(turn));
    \\        vec2 side = vec2(-outward.y, outward.x);
    \\        float slope = dot(sunDir.xy, side);
    \\        float off = dot(p.xy, side);
    \\        if (off * slope > -0.0001) continue;
    \\        float t = -off / slope;
    \\        vec3 q = p + sunDir * t;
    \\        float reach = dot(q.xy, outward);
    \\        if (t < 0.012) continue;
    \\        float soft = 0.003 + 0.012 * t;
    \\        for (int i = 0; i < 3; i++) {
    \\            float f = (reach - tips[i].x) / max(tips[i].y, 0.001);
    \\            float lead = mix(fins[i].x, fins[i].z, f);
    \\            float rear = mix(fins[i].y, fins[i].w, f);
    \\            float in1 = min(min((1.0 - f) * tips[i].y, reach - tips[i].x * 0.9), min(q.z - lead, rear - q.z));
    \\            seen *= 1.0 - smoothstep(-soft, soft, in1) * step(0.01, tips[i].y);
    \\        }
    \\    }
    \\#endif
    \\    return seen;
    \\}
    \\vec3 flame(vec3 p, vec3 n) {
    \\    float heat = 0.0;
    \\    for (int i = 0; i < 2; i++) {
    \\        vec3 to = vec3(0.0, 0.0, i == 0 ? 2.08 : 2.9) - p;
    \\        float far = dot(to, to);
    \\        float face = dot(n, to) * inversesqrt(far);
    \\        heat += pow(max((face + 0.5) / 1.5, 0.0), 1.4) / (0.08 + far + far * far) * (i == 0 ? 1.7 : 3.2);
    \\    }
    \\    return vec3(1.0, 0.42, 0.13) * heat * fire.x * fire.w;
    \\}
    \\void main() {
    \\    vec3 g = normalize(nrm);
    \\    vec3 v = eye - at;
    \\    float dist = length(v);
    \\    v /= max(dist, 0.001);
    \\    if (!gl_FrontFacing) g = -g;
    \\    vec3 n = g;
    \\    vec3 bump = texture(bumpMap, uv).rgb;
    \\    vec3 wear = texture(wearMap, uv).rgb;
    \\    vec3 paint = texture(texture0, uv).rgb;
    \\    paint = pow(paint, vec3(2.2));
    \\    vec3 px = dFdx(at);
    \\    vec3 py = dFdy(at);
    \\    vec2 ux = dFdx(uv);
    \\    vec2 uy = dFdy(uv);
    \\    vec3 a = cross(py, g);
    \\    vec3 b = cross(g, px);
    \\    vec3 tu = a * ux.x + b * uy.x;
    \\    vec3 tv = a * ux.y + b * uy.y;
    \\    float lu = dot(tu, tu);
    \\    float lv = dot(tv, tv);
    \\    vec2 q = bump.rg * 2.0 - 1.0;
    \\    if (glass < 0.5 && lu > 1e-14 && lv > 1e-14) n = normalize(tu * (q.x * inversesqrt(lu)) + tv * (q.y * inversesqrt(lv)) + g * sqrt(max(1.0 - dot(q, q), 0.04)));
    \\    float open = bump.b;
    \\    float metal = wear.g;
    \\    float throat = step(length(at.xy), fire.z) * step(1.5, at.z);
    \\    float rough = clamp(wear.r, 0.1, 1.0);
    \\    vec3 nx = dFdx(n);
    \\    vec3 ny = dFdy(n);
    \\    rough = min(sqrt(rough * rough + min(0.5 * (dot(nx, nx) + dot(ny, ny)), 0.18)), 1.0);
    \\    float nv = clamp(dot(n, v), 0.02, 1.0);
    \\    float nl = max(dot(n, sunDir), 0.0);
    \\    float seen = nl > 0.0 ? sunSeen(at, g) * smoothstep(-0.05, 0.12, dot(g, sunDir)) : 0.0;
    \\    vec3 r = reflect(-v, n);
    \\    vec3 h = normalize(sunDir + v);
    \\    float edge = pow(1.0 - nv, 5.0);
    \\    if (glass > 0.5) {
    \\        vec3 mirror = scene(dot(r, up), 0.0);
    \\        float f = 0.1 + 0.9 * pow(1.0 - nv, 3.2);
    \\        float glint = min(lobe(max(dot(g, h), 0.0), 0.012), 900.0) * 0.05 * nl;
    \\        vec3 c = mirror * f + sunCol * glint + vec3(0.03, 0.022, 0.05) * (0.25 + nv);
    \\        c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\        finalColor = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), clamp(0.26 + f + glint, 0.0, 1.0));
    \\        return;
    \\    }
    \\    vec3 f0 = mix(vec3(0.045), paint, metal);
    \\    vec3 dull = paint * (1.0 - metal);
    \\    float s = rough * rough;
    \\    float high = dot(n, up);
    \\    vec3 fill = mix(below, mix(skyLow, skyTop, 0.55), smoothstep(-0.95, 0.95, high)) * (0.92 + 0.16 * abs(high));
    \\    vec3 lit = fill * open + sunCol * nl * seen;
    \\    lit += flame(at, n) * mix(open, 1.0, 0.4) * (1.0 - 0.75 * throat);
    \\    vec3 f = f0 + (max(vec3(1.0 - rough), f0) - f0) * edge;
    \\    float hidden = clamp(open * open + (open - 0.25) * nv, 0.0, 1.0);
    \\    vec3 c = dull * lit;
    \\    c += scene(dot(normalize(mix(r, n, s * 0.6)), up), s) * f * hidden * (1.0 - 0.35 * s);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float gv = 0.25 / mix(nl * nv * 2.0, nl + nv, s) * 2.0;
    \\    c += sunCol * nl * seen * min(lobe(nh, s) * gv, 14.0) * (f0 + (1.0 - f0) * pow(1.0 - max(dot(v, h), 0.0), 5.0));
    \\    vec3 fr = vec3(0.0, 0.0, 2.3) - at;
    \\    float near = 0.4 / (0.25 + dot(fr, fr));
    \\    fr = normalize(fr);
    \\    c += vec3(1.0, 0.45, 0.16) * f0 * fire.x * fire.w * lobe(max(dot(n, normalize(fr + v)), 0.0), max(s, 0.2)) * max(dot(n, fr) + 0.1, 0.0) * 0.22 * near;
    \\    float deep = clamp((1.86 - at.z) / 0.24, 0.0, 1.0);
    \\    c += mix(vec3(0.5, 0.09, 0.015), vec3(1.5, 0.72, 0.22), deep * deep) * throat * smoothstep(1.86, 1.8, at.z) * fire.x * (0.25 + 1.3 * deep) * (0.35 + 2.2 * dot(paint, vec3(0.6)) * 2.0);
    \\    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    \\    c = mix(c, haze.rgb, 1.0 - exp(-max(dist * fire.y - 60.0, 0.0) * haze.w));
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const head = if (phone) "#version 300 es\n#define PHONE\nprecision highp float;\n" else "#version 330\n";
const names = [_][:0]const u8{ "eye", "sunDir", "up", "sunCol", "skyTop", "skyLow", "below", "haze", "fire", "steer", "hinge", "glass", "fins", "tips" };

const Look = struct {
    close: ?rl.Model = null,
    near: ?rl.Model = null,
    far: ?rl.Model = null,
    sheets: [sheets.len]rl.Texture2D = @splat(.{ .id = 0, .width = 0, .height = 0, .mipmaps = 0, .format = 0 }),
};

var looks: [shapes]Look = @splat(.{});
var shader: ?rl.Shader = null;
var locs: [names.len]c_int = undefined;
var ready = false;

pub fn diameter(shape: Shape, scale: f32) f32 {
    return 2 * forms.getPtrConst(shape).radius * scale;
}

pub fn shapeOf(from: anytype, rocket: bool) Shape {
    if (rocket) return .ground;

    return switch (from) {
        .ship => .sea,
        .jet => .air,
        else => .ground,
    };
}

fn model(shape: []const u8, tag: []const u8) ?rl.Model {
    var sub: [96]u8 = undefined;
    var buf: [1024]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(&sub, "supply/missiles/{s}{s}.glb", .{ shape, tag }) catch return null);

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount > 0) return m;

    rl.UnloadModel(m);

    return null;
}

const Pictures = struct {
    images: [shapes * sheets.len]rl.Image = undefined,

    fn one(p: *Pictures, i: usize) void {
        var sub: [96]u8 = undefined;
        var buf: [1024]u8 = undefined;
        const shape = @tagName(every[i / sheets.len]);
        const path = assets.file(&buf, std.fmt.bufPrint(&sub, "supply/missiles/{s}.{s}.pc.jpg", .{ shape, sheets[i % sheets.len] }) catch return);

        p.images[i] = rl.LoadImage(path.ptr);

        if (p.images[i].data != null) rl.ImageMipmaps(&p.images[i]);
    }

    fn read(p: *Pictures) void {
        jobs.each(p.images.len, p, one);
    }
};

fn etched(shape: []const u8, sheet: []const u8) ?rl.Texture2D {
    var sub: [96]u8 = undefined;
    var buf: [1024]u8 = undefined;

    return etc.load(assets.file(&buf, std.fmt.bufPrint(&sub, "supply/missiles/{s}.{s}.etc", .{ shape, sheet }) catch return null));
}

pub fn load() void {
    if (ready) return;

    ready = true;

    for (every, 0..) |shape, i| {
        looks[i].close = if (phone) null else model(@tagName(shape), ".pc");
        looks[i].near = model(@tagName(shape), "");
        looks[i].far = model(@tagName(shape), ".far");
        gl.rest();
    }

    if (phone) {
        for (every, 0..) |shape, i| {
            for (&looks[i].sheets, sheets) |*t, s| {
                if (etched(@tagName(shape), s)) |made| t.* = made;
            }
        }
    } else {
        var pictures: Pictures = .{};

        gl.aside(&pictures, Pictures.read);

        for (pictures.images, 0..) |image, i| {
            if (image.data == null) continue;

            const t = rl.LoadTextureFromImage(image);

            rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);
            rl.SetTextureFilter(t, rl.TEXTURE_FILTER_ANISOTROPIC_8X);
            rl.UnloadImage(image);
            looks[i / sheets.len].sheets[i % sheets.len] = t;
            gl.rest();
        }
    }

    var made = rl.LoadShaderFromMemory(comptime head ++ vs_src, comptime head ++ fs_src);

    for (names, &locs) |name, *loc| loc.* = rl.GetShaderLocation(made, name.ptr);

    made.locs[@as(usize, @intCast(rl.SHADER_LOC_MAP_DIFFUSE)) + 1] = rl.GetShaderLocation(made, "bumpMap");
    made.locs[@as(usize, @intCast(rl.SHADER_LOC_MAP_DIFFUSE)) + 2] = rl.GetShaderLocation(made, "wearMap");
    shader = made;
}

fn linear(c: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = std.math.pow(f32, @max(x, 0), 2.2) * k;

    return out;
}

fn softer(c: [3]f32, k: f32) [3]f32 {
    const grey = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = x + (grey * 1.1 - x) * k;

    return out;
}

fn held(c: [3]f32, most: f32) [3]f32 {
    const k = @min(1, most / @max(c[0] * 0.21 + c[1] * 0.72 + c[2] * 0.07, 0.001));

    return .{ c[0] * k, c[1] * k, c[2] * k };
}

fn local(b: Basis, v: Vec3) [3]f32 {
    return .{ b.x.dot(v), b.y.dot(v), b.z.dot(v) };
}

fn put(which: comptime_int, value: anytype) void {
    const kind: c_int = switch (@typeInfo(@TypeOf(value)).array.len) {
        3 => rl.SHADER_UNIFORM_VEC3,
        4 => rl.SHADER_UNIFORM_VEC4,
        else => rl.SHADER_UNIFORM_FLOAT,
    };

    rl.SetShaderValue(shader.?, locs[which], &value, kind);
}

fn light(r: *gfx.Renderer, dry: f32) void {
    const night = r.environment.night;
    const low = softer(linear(r.fog_color, 1), 0.35);
    const top = softer(linear(r.zenith, 1), 0.25);
    const lift = std.math.lerp(1.2, 6.5, night);
    const glow = [3]f32{ 0.016 * night, 0.026 * night, 0.05 * night };
    var below: [3]f32 = undefined;

    for (&below, low, top, [_]f32{ 0.13, 0.21, 0.27 }, [_]f32{ 0.34, 0.29, 0.21 }) |*o, l, t, wet, earth| o.* = (l * 0.6 + t * 0.4) * std.math.lerp(wet, earth, dry) * lift + 0.004 + 0.006 * night;

    put(3, held(linear(r.sun_light, std.math.lerp(2.7, 6.6, night)), std.math.lerp(1.3, 2.4, math.clamp01(r.sun_dir.y * 1.8))));
    put(4, [3]f32{ top[0] * lift + glow[0], top[1] * lift + glow[1], top[2] * lift + glow[2] });
    put(5, [3]f32{ low[0] * lift + glow[0], low[1] * lift + glow[1], low[2] * lift + glow[2] });
    put(6, below);
    put(7, [4]f32{ r.fog_color[0], r.fog_color[1], r.fog_color[2], 0.00012 });
}

fn pass(m: rl.Model, part: usize, look: *const Look, at: rl.Matrix) void {
    var material = m.materials[0];
    const kept = [3]rl.Texture2D{ material.maps[0].texture, material.maps[1].texture, material.maps[2].texture };

    for (look.sheets, 0..) |t, i| material.maps[i].texture = t;

    material.shader = shader.?;
    rl.DrawMesh(m.meshes[part], material, at);

    for (kept, 0..) |t, i| material.maps[i].texture = t;

    gfx.draw_calls += 1;
    gfx.draw_tris += @intCast(m.meshes[part].triangleCount);
}

pub fn fly(r: *gfx.Renderer, f: Flight, eye: Vec3) void {
    load();

    const look = &looks[@backingInt(f.shape)];
    const form = forms.getPtrConst(f.shape);
    const far = eye.distance(f.pos) / @max(f.scale, 0.05);
    const m = (if (far < close_reach) look.close else null) orelse
        (if (far < near_reach) look.near else null) orelse look.far orelse look.near orelse return;
    const b = Basis.facing(f.along);
    const c = @cos(f.turn);
    const s = @sin(f.turn);
    const spun: Basis = .{ .x = b.x.scale(c).add(b.y.scale(s)), .y = b.y.scale(c).sub(b.x.scale(s)), .z = b.z };
    const seen = local(spun, eye.sub(f.pos).scale(1 / f.scale));
    const pull = local(spun, f.steer);
    var turned: [4]f32 = undefined;

    for (&turned, 0..) |*t, i| {
        const around = std.math.pi / 4.0 + std.math.pi / 2.0 * @as(f32, @floatFromInt(i));

        t.* = std.math.clamp((pull[1] * @cos(around) - pull[0] * @sin(around)) * 0.3, -steer_most, steer_most);
    }

    var fins: [3][4]f32 = undefined;
    var tips: [3][4]f32 = undefined;

    for (form.fins, &fins, &tips) |fin, *a, *t| {
        a.* = .{ fin.root[0], fin.root[1], fin.tip[0], fin.tip[1] };
        t.* = .{ fin.at, fin.reach, 0, 0 };
    }

    light(r, if (f.shape == .ground) 0.8 else 0.12);
    put(0, seen);
    put(1, local(spun, r.sun_dir));
    put(2, [3]f32{ spun.x.y, spun.y.y, spun.z.y });
    put(8, [4]f32{ f.burn, f.scale, nozzle.get(f.shape) + 0.006, std.math.lerp(0.6, 1, r.environment.night) });
    put(9, turned);
    put(10, [3]f32{ form.hinge, form.radius, form.nose });
    put(11, [1]f32{0});
    rl.SetShaderValueV(shader.?, locs[12], &fins, rl.SHADER_UNIFORM_VEC4, fins.len);
    rl.SetShaderValueV(shader.?, locs[13], &tips, rl.SHADER_UNIFORM_VEC4, tips.len);

    const at = mesh.transform(f.pos, spun, f.scale);

    pass(m, 0, look, at);

    if (m.meshCount < 2) return;

    put(11, [1]f32{1});
    r.blend(true);
    rlgl.rlDisableDepthMask();
    pass(m, 1, look, at);
    r.blend(false);
    rlgl.rlEnableDepthMask();
}

pub fn draw(r: *gfx.Renderer, pos: Vec3, along: Vec3, turn: f32, scale: f32) void {
    fly(r, .{ .pos = pos, .along = along, .turn = turn, .scale = scale, .burn = 0.7 }, pos.add(vec(0, 0, 30)));
}

pub fn unload() void {
    for (&looks) |*look| {
        for ([_]*?rl.Model{ &look.close, &look.near, &look.far }) |m| {
            if (m.*) |old| rl.UnloadModel(old);
        }

        for (look.sheets) |t| {
            if (t.id != 0) rl.UnloadTexture(t);
        }

        look.* = .{};
    }

    if (shader) |s| rl.UnloadShader(s);

    shader = null;
    ready = false;
}
