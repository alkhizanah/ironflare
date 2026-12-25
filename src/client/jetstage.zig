const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const mesh = @import("mesh.zig");
const theme = @import("theme.zig");
const garagepaint = @import("garagepaint.zig");
const air = @import("air.zig");

const vec = shared.math.vec;
const count = air.count;
const fovy: f32 = 26;

const vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matNormal;
    \\uniform mat4 matModel;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec3 world;
    \\out vec4 tint;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    world = vec3(matModel * vec4(vertexPosition, 1.0));
    \\    nrm = vec3(matNormal * vec4(vertexNormal, 0.0));
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src =
    \\#version 330
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec3 world;
    \\in vec4 tint;
    \\uniform sampler2D texture0;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 eye;
    \\out vec4 finalColor;
    \\const vec3 key = vec3(0.532, 0.774, 0.339);
    \\const vec3 kick = vec3(-0.755, 0.252, -0.604);
    \\vec3 studio(vec3 d, float rough) {
    \\    vec3 c = mix(vec3(0.035, 0.035, 0.045), vec3(0.34, 0.42, 0.55), smoothstep(-0.2, 0.7, d.y));
    \\    float band = (d.y - 0.1) / mix(0.09, 0.42, rough);
    \\    c += vec3(1.05, 0.98, 0.88) * exp(-band * band) * mix(1.0, 0.5, rough);
    \\    c += vec3(4.6, 4.3, 3.8) * smoothstep(0.95 - 0.34 * rough, 1.0, dot(d, key)) * mix(1.0, 0.45, rough);
    \\    c += vec3(1.0, 1.35, 1.9) * smoothstep(0.86 - 0.3 * rough, 1.0, dot(d, kick));
    \\    return c;
    \\}
    \\vec3 raised(vec3 n, float h) {
    \\    vec3 px = dFdx(world);
    \\    vec3 py = dFdy(world);
    \\    vec3 a = cross(py, n);
    \\    vec3 b = cross(n, px);
    \\    float det = dot(px, a);
    \\    vec3 g = sign(det) * (dFdx(h) * a + dFdy(h) * b) * 0.03;
    \\    float len = length(g);
    \\    float cap = abs(det) * 0.55;
    \\    if (len > cap) g *= cap / max(len, 1e-9);
    \\    return normalize(abs(det) * n - g);
    \\}
    \\void main() {
    \\    vec3 n = normalize(nrm);
    \\    vec3 v = normalize(eye - world);
    \\    if (dot(n, v) < 0.0) n = -n;
    \\    vec3 paint = pow(texture(texture0, uv).rgb * colDiffuse.rgb * tint.rgb, vec3(2.2));
    \\    float lum = dot(paint, vec3(0.3, 0.59, 0.11));
    \\    n = raised(n, sqrt(lum));
    \\    float rough = mix(0.16, 0.46, smoothstep(0.015, 0.2, lum));
    \\    float nv = max(dot(n, v), 0.0);
    \\    vec3 h = normalize(key + v);
    \\    float under = mix(0.42, 1.0, smoothstep(-0.9, 0.35, n.y));
    \\    vec3 lit = mix(vec3(0.07, 0.07, 0.08), vec3(0.32, 0.38, 0.5), n.y * 0.5 + 0.5) * under;
    \\    lit += vec3(1.85, 1.72, 1.52) * max(dot(n, key), 0.0);
    \\    lit += vec3(0.4, 0.58, 0.9) * max(dot(n, kick), 0.0);
    \\    float a2 = rough * rough * rough * rough;
    \\    float nh = max(dot(n, h), 0.0);
    \\    float d = nh * nh * (a2 - 1.0) + 1.0;
    \\    float sun = min(a2 / (3.1416 * d * d), 14.0) * max(dot(n, key), 0.0) * 0.16;
    \\    float mirror = 0.055 + 0.75 * pow(1.0 - nv, 5.0) * (1.0 - rough * 0.8);
    \\    vec3 c = paint * lit + studio(reflect(-v, n), rough) * mirror * under + vec3(1.0, 0.95, 0.86) * sun;
    \\    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\    finalColor = vec4(pow(c, vec3(1.0 / 2.2)), 1.0);
    \\}
;

var shader: ?rl.Shader = null;
var eye_loc: c_int = 0;
var bodies: [count]?rl.Model = @splat(null);
var sizes: [count]f32 = @splat(1);
var middles: [count]f32 = @splat(0);
var centers: [count]f32 = @splat(0);
var room: [count][2]f32 = @splat(.{ 0, 0 });
var target: ?rl.RenderTexture2D = null;
var samples: garagepaint.Samples = .{};
var yaw: f32 = 0.7;
var shown: usize = count;
var fade: f32 = 0;

fn es(comptime src: [:0]const u8) [:0]const u8 {
    return "#version 300 es\nprecision highp float;" ++ src["#version 330".len..];
}

fn ready(kind: usize) bool {
    if (bodies[kind] != null) return true;

    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "air/{s}/body.glb", .{air.specs[kind].dir}) catch return false);

    if (!assets.exists(path)) return false;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return false;

    etc.apply(model, path);

    const box = rl.GetModelBoundingBox(model);

    middles[kind] = (box.max.z + box.min.z) / 2;
    centers[kind] = (box.max.y + box.min.y) / 2;
    measure(kind, model);

    if (assets.mobile) mesh.smoothModel(model, 38);

    mesh.dropCpu(model);
    bodies[kind] = model;

    return true;
}

fn measure(kind: usize, model: rl.Model) void {
    const half = @tan(fovy * std.math.pi / 360.0) * 0.96;
    const tilt = vec(0, 0.42, 0.9).normalize();
    var wide: f32 = 0;
    var near: f32 = 0;
    var far: f32 = 0;

    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        for (0..@intCast(m.vertexCount)) |i| {
            const out = std.math.hypot(m.vertices[i * 3], m.vertices[i * 3 + 2] - middles[kind]);
            const y = m.vertices[i * 3 + 1] - centers[kind];

            wide = @max(wide, out);
            near = @max(near, (out * tilt.y - y * tilt.z) / half + out * tilt.z + y * tilt.y);
            far = @max(far, (out * tilt.y + y * tilt.z) / half - out * tilt.z + y * tilt.y);
        }
    }

    sizes[kind] = wide;
    room[kind] = .{ (near + far) / 2, (near - far) / 2 * half };
}

fn render(kind: usize, to: rl.RenderTexture2D) void {
    const sh = shader orelse make: {
        const made = if (assets.mobile) rl.LoadShaderFromMemory(comptime es(vs_src), comptime es(fs_src)) else rl.LoadShaderFromMemory(vs_src, fs_src);

        eye_loc = rl.GetShaderLocation(made, "eye");
        shader = made;

        break :make made;
    };
    const wide: f32 = @floatFromInt(to.texture.width);
    const tall: f32 = @floatFromInt(to.texture.height);
    const half = @tan(fovy * std.math.pi / 360.0);
    const reach = @max(room[kind][0], sizes[kind] / (half * wide / tall) * 1.04);
    const back = vec(@sin(yaw) * 0.9, 0.42, @cos(yaw) * 0.9).normalize();
    const aim = back.cross(vec(@cos(yaw), 0, -@sin(yaw))).normalize().scale(-room[kind][1]);
    const eye = aim.add(back.scale(reach));
    const at = [3]f32{ eye.x, eye.y, eye.z };
    const model = bodies[kind].?;

    rl.SetShaderValue(sh, eye_loc, &at, rl.SHADER_UNIFORM_VEC3);
    rl.BeginTextureMode(to);
    samples.begin(to.texture.width, to.texture.height);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
    rl.BeginMode3D(.{
        .position = .{ .x = eye.x, .y = eye.y, .z = eye.z },
        .target = .{ .x = aim.x, .y = aim.y, .z = aim.z },
        .up = .{ .x = 0, .y = 1, .z = 0 },
        .fovy = fovy,
        .projection = rl.CAMERA_PERSPECTIVE,
    });
    rlgl.rlEnableDepthTest();
    rlgl.rlDisableBackfaceCulling();

    for (0..@intCast(model.meshCount)) |i| {
        var m = model.materials[@intCast(model.meshMaterial[i])];

        m.shader = sh;
        rl.DrawMesh(model.meshes[i], m, mesh.transform(vec(0, -centers[kind], -middles[kind]), mesh.Basis.world, 1));
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rl.EndMode3D();
    @import("main.zig").dropDepth(false);
    samples.resolve(to.id);
    rl.EndTextureMode();
}

pub fn draw(kind: usize, r: rl.Rectangle, dt: f32, alpha: f32) void {
    if (kind != shown) {
        shown = kind;
        fade = 0;
        yaw = 0.7;
    }

    yaw += dt * 0.32;
    fade = @min(1, fade + dt * 5);

    if (!ready(kind)) return;

    const w: c_int = @intFromFloat(@min(2048, @round(r.width) * (if (assets.mobile) @as(f32, 1) else 1.5)));
    const h: c_int = @intFromFloat(@round(@as(f32, @floatFromInt(w)) * r.height / r.width));

    if (target) |t| {
        if (t.texture.width != w or t.texture.height != h) {
            rl.UnloadRenderTexture(t);
            target = null;
        }
    }

    if (target == null) {
        target = rl.LoadRenderTexture(w, h);
        rl.SetTextureFilter(target.?.texture, rl.TEXTURE_FILTER_BILINEAR);
    }

    render(kind, target.?);
    rl.DrawTexturePro(target.?.texture, .{ .x = 0, .y = 0, .width = @floatFromInt(w), .height = -@as(f32, @floatFromInt(h)) }, r, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, alpha * fade));
}

pub fn release() void {
    for (&bodies) |*slot| {
        if (slot.*) |m| air.dropModel(m);

        slot.* = null;
    }

    if (target) |t| rl.UnloadRenderTexture(t);
    if (shader) |s| rl.UnloadShader(s);

    target = null;
    shader = null;
    shown = count;
    samples.release();
}
