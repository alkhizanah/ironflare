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
    \\void main() {
    \\    vec3 n = normalize(nrm);
    \\    vec3 v = normalize(eye - world);
    \\    if (dot(n, v) < 0.0) n = -n;
    \\    vec3 paint = pow(texture(texture0, uv).rgb * colDiffuse.rgb * tint.rgb, vec3(2.2));
    \\    vec3 key = normalize(vec3(0.55, 0.8, 0.35));
    \\    vec3 kick = normalize(vec3(-0.75, 0.25, -0.6));
    \\    float up = n.y * 0.5 + 0.5;
    \\    vec3 lit = mix(vec3(0.16, 0.15, 0.15), vec3(0.55, 0.62, 0.74), up);
    \\    lit += vec3(2.5, 2.35, 2.1) * max(dot(n, key), 0.0);
    \\    lit += vec3(0.5, 0.65, 0.9) * max(dot(n, kick), 0.0);
    \\    float gloss = pow(max(dot(n, normalize(key + v)), 0.0), 42.0) * 0.55;
    \\    float edge = pow(1.0 - max(dot(n, v), 0.0), 4.0) * 0.22;
    \\    vec3 c = paint * lit + vec3(1.0, 0.96, 0.9) * gloss + vec3(0.6, 0.72, 0.9) * edge;
    \\    c = c * (1.0 + c * 0.12) / (1.0 + c * 0.62);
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
