const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");

const Vec3 = shared.math.Vec3;

const vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\uniform vec3 eye;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec3 away;
    \\out vec4 tint;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    away = vec3(matModel * vec4(vertexPosition, 1.0)) - eye;
    \\    nrm = vec3(matNormal * vec4(vertexNormal, 0.0));
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src =
    \\#version 330
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec3 away;
    \\in vec4 tint;
    \\uniform sampler2D texture0;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 sunDir;
    \\uniform vec3 sunCol;
    \\uniform vec3 skyTop;
    \\uniform vec3 skyLow;
    \\uniform vec3 sea;
    \\uniform vec4 haze;
    \\out vec4 finalColor;
    \\void main() {
    \\    float dist = length(away);
    \\    vec3 v = -away / max(dist, 0.001);
    \\    vec3 n = normalize(nrm);
    \\    if (dot(n, v) < 0.0) n = -n;
    \\    vec4 texel = texture(texture0, uv);
    \\    vec3 paint = pow(texel.rgb * colDiffuse.rgb * tint.rgb, vec3(2.2));
    \\    float lum = dot(paint, vec3(0.3, 0.59, 0.11));
    \\    float pane = 1.0 - step(0.98, colDiffuse.a);
    \\    vec3 px = dFdx(away);
    \\    vec3 py = dFdy(away);
    \\    vec3 a = cross(py, n);
    \\    vec3 b = cross(n, px);
    \\    float det = dot(px, a);
    \\    float height = sqrt(lum);
    \\    vec3 g = sign(det) * (dFdx(height) * a + dFdy(height) * b) * 0.035;
    \\    float len = length(g);
    \\    float cap = abs(det) * 0.5;
    \\    g *= min(1.0, cap / max(len, 1e-9)) * (1.0 - pane) * clamp(1.6 - dist * 0.012, 0.0, 1.0);
    \\    n = normalize(abs(det) * n - g + n * 1e-9);
    \\    float rough = mix(mix(0.24, 0.42, smoothstep(0.02, 0.25, lum)), 0.08, pane);
    \\    float nv = max(dot(n, v), 0.0);
    \\    float nl = max(dot(n, sunDir), 0.0);
    \\    vec3 h = normalize(sunDir + v);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float up = n.y * 0.5 + 0.5;
    \\    vec3 fill = mix(sea, mix(skyLow, skyTop, 0.45), smoothstep(0.05, 0.95, up));
    \\    vec3 lit = fill * 0.85 + sunCol * nl;
    \\    vec3 r = reflect(-v, n);
    \\    vec3 world = mix(sea, mix(skyLow, skyTop, smoothstep(0.0, 0.75, r.y)), smoothstep(-0.05 - rough * 0.5, 0.05 + rough * 0.5, r.y));
    \\    float edge = pow(1.0 - nv, 5.0);
    \\    float mirror = mix(0.06 + 0.5 * edge * (1.0 - rough), 0.14 + 0.8 * edge, pane);
    \\    float a2 = rough * rough * rough * rough;
    \\    float d = nh * nh * (a2 - 1.0) + 1.0;
    \\    float glint = min(a2 / (3.1416 * d * d), 24.0) * nl * (0.05 + 0.6 * edge);
    \\    vec3 c = paint * lit * (1.0 - mirror * 0.6) + world * mirror + sunCol * glint;
    \\    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    \\    c = mix(c, haze.rgb, 1.0 - exp(-max(dist - 60.0, 0.0) * haze.w));
    \\    finalColor = vec4(c, mix(1.0, clamp(colDiffuse.a + mirror + glint, 0.0, 1.0), pane));
    \\}
;

const names = [_][:0]const u8{ "eye", "sunDir", "sunCol", "skyTop", "skyLow", "sea", "haze" };

var shader: ?rl.Shader = null;
var locs: [names.len]c_int = undefined;

fn es(comptime src: [:0]const u8) [:0]const u8 {
    return "#version 300 es\nprecision highp float;" ++ src["#version 330".len..];
}

fn program() rl.Shader {
    if (shader) |s| return s;

    const made = if (assets.mobile) rl.LoadShaderFromMemory(comptime es(vs_src), comptime es(fs_src)) else rl.LoadShaderFromMemory(vs_src, fs_src);

    for (names, &locs) |name, *loc| loc.* = rl.GetShaderLocation(made, name.ptr);

    shader = made;

    return made;
}

fn linear(c: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = std.math.pow(f32, @max(x, 0), 2.2) * k;

    return out;
}

pub fn begin(r: *gfx.Renderer, eye: Vec3) void {
    const sh = program();
    const night = r.environment.night;
    const low = linear(r.fog_color, 1);
    const top = linear(r.zenith, 1);
    const sun = linear(r.sun_light, std.math.lerp(9, 22, night));
    const lift = std.math.lerp(1.25, 7, night);
    const glow = [3]f32{ 0.016 * night, 0.026 * night, 0.05 * night };
    var sea: [3]f32 = undefined;

    for (&sea, low, top, [_]f32{ 0.1, 0.17, 0.24 }) |*o, l, t, k| o.* = (l * 0.6 + t * 0.4) * k * lift + 0.004 + 0.006 * night;

    const values = [_][3]f32{
        .{ eye.x, eye.y, eye.z },
        .{ r.sun_dir.x, r.sun_dir.y, r.sun_dir.z },
        sun,
        .{ top[0] * lift + glow[0], top[1] * lift + glow[1], top[2] * lift + glow[2] },
        .{ low[0] * lift + glow[0], low[1] * lift + glow[1], low[2] * lift + glow[2] },
        sea,
    };

    for (values, locs[0..values.len]) |value, loc| rl.SetShaderValue(sh, loc, &value, rl.SHADER_UNIFORM_VEC3);

    const haze = [4]f32{ r.fog_color[0], r.fog_color[1], r.fog_color[2], 0.00012 };

    rl.SetShaderValue(sh, locs[names.len - 1], &haze, rl.SHADER_UNIFORM_VEC4);

    if (std.c.getenv("DF_JETLIGHT") != null) std.debug.print("jetlight sun {any} low {any} top {any} night {d}\n", .{ r.sun_light, r.fog_color, r.zenith, night });
}

pub fn draw(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix) void {
    pass(model, transform, false);

    const clear = for (model.materials[0..@intCast(model.materialCount)]) |m| {
        if (m.maps[0].color.a < 250) break true;
    } else false;

    if (!clear) return;

    r.blend(true);
    rlgl.rlDisableDepthMask();
    pass(model, transform, true);
    r.blend(false);
    rlgl.rlEnableDepthMask();
}

fn pass(model: rl.Model, transform: rl.Matrix, clear: bool) void {
    for (0..@intCast(model.meshCount)) |i| {
        var material = model.materials[@intCast(model.meshMaterial[i])];

        if ((material.maps[0].color.a < 250) != clear) continue;

        material.shader = shader.?;
        rl.DrawMesh(model.meshes[i], material, transform);
    }
}

pub fn drop() void {
    if (shader) |s| rl.UnloadShader(s);

    shader = null;
}
