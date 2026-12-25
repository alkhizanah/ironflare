const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const theme = @import("theme.zig");
const shared = @import("shared");

const vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexTangent;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp, matModel, matNormal;
    \\out vec3 worldPos, normal;
    \\out vec4 tangent, tint;
    \\out highp vec2 uv;
    \\void main() {
    \\    vec4 p = vec4(vertexPosition, 1.0);
    \\    worldPos = (matModel * p).xyz;
    \\    normal = mat3(matNormal) * vertexNormal;
    \\    tangent = vec4(mat3(matModel) * vertexTangent.xyz, vertexTangent.w * sign(determinant(mat3(matModel))));
    \\    uv = vertexTexCoord;
    \\    tint = vertexColor;
    \\    gl_Position = mvp * p;
    \\}
;

const fs =
    \\#version 330
    \\in vec3 worldPos, normal;
    \\in vec4 tangent, tint;
    \\in highp vec2 uv;
    \\uniform sampler2D texture0, normalMap, metalMap, roughMap, aoMap, emissionMap;
    \\uniform vec4 colDiffuse, mapFlags, factors;
    \\uniform vec3 eye, emission;
    \\uniform int viewMode;
    \\out vec4 finalColor;
    \\vec3 decode(vec3 c) {
    \\    return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThanEqual(c, vec3(0.04045)));
    \\}
    \\vec3 encode(vec3 c) {
    \\    c = clamp(c, 0.0, 1.0);
    \\    return mix(1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, c * 12.92, lessThanEqual(c, vec3(0.0031308)));
    \\}
    \\vec3 surfaceNormal(vec3 n) {
    \\    if (mapFlags.x < 0.5) return n;
    \\    vec3 t, b;
    \\    if (factors.w > 0.5) {
    \\        t = normalize(tangent.xyz - n * dot(n, tangent.xyz));
    \\        b = cross(n, t) * tangent.w;
    \\    } else {
    \\        vec3 dx = dFdx(worldPos), dy = dFdy(worldPos);
    \\        vec2 du = dFdx(uv), dv = dFdy(uv);
    \\        vec3 p = cross(dy, n), q = cross(n, dx);
    \\        t = p * du.x + q * dv.x;
    \\        b = p * du.y + q * dv.y;
    \\        float scale = inversesqrt(max(max(dot(t, t), dot(b, b)), 1e-12));
    \\        t *= scale;
    \\        b *= scale;
    \\    }
    \\    vec3 detail = texture(normalMap, uv).rgb * 2.0 - 1.0;
    \\    return normalize(mat3(t, b, n) * vec3(detail.xy * factors.z, detail.z));
    \\}
    \\void main() {
    \\    vec4 texel = texture(texture0, uv);
    \\    if (texel.a * colDiffuse.a < 0.45) discard;
    \\    vec3 albedo = decode(texel.rgb) * colDiffuse.rgb * tint.rgb;
    \\    if (viewMode == 1) {
    \\        finalColor = vec4(encode(albedo), 1.0);
    \\        return;
    \\    }
    \\    vec3 n = surfaceNormal(normalize(gl_FrontFacing ? normal : -normal));
    \\    if (viewMode == 2) {
    \\        finalColor = vec4(n * 0.5 + 0.5, 1.0);
    \\        return;
    \\    }
    \\    float metal = factors.x * (mapFlags.y > 0.5 ? texture(metalMap, uv).r : 1.0);
    \\    float rough = clamp(factors.y * (mapFlags.y > 0.5 ? texture(roughMap, uv).r : 1.0), 0.16, 1.0);
    \\    float ao = mapFlags.z > 0.5 ? texture(aoMap, uv).r : 1.0;
    \\    vec3 v = normalize(eye - worldPos);
    \\    vec3 key = normalize(vec3(-0.48, 0.56, 0.68));
    \\    vec3 h = normalize(v + key);
    \\    float nl = max(dot(n, key), 0.0);
    \\    float nv = max(dot(n, v), 0.001);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float r2 = rough * rough;
    \\    float a2 = r2 * r2;
    \\    float d = nh * nh * (a2 - 1.0) + 1.0;
    \\    float k = (rough + 1.0) * (rough + 1.0) * 0.125;
    \\    vec3 f0 = mix(vec3(0.04), albedo, metal);
    \\    vec3 fresnel = f0 + (1.0 - f0) * pow(1.0 - max(dot(h, v), 0.0), 5.0);
    \\    vec3 spec = fresnel * (a2 / (12.56637 * d * d * mix(nv, 1.0, k) * mix(nl, 1.0, k)));
    \\    vec3 diffuse = albedo * (1.0 - metal);
    \\    vec3 reflected = reflect(-v, n);
    \\    float sky = smoothstep(-0.55 - rough * 0.35, 0.45 + rough * 0.35, reflected.y);
    \\    vec3 indirect = diffuse * mix(0.32, 0.66, n.y * 0.5 + 0.5) + f0 * mix(0.17, 0.61, sky);
    \\    vec3 glow = emission * (mapFlags.w > 0.5 ? decode(texture(emissionMap, uv).rgb) : vec3(1.0));
    \\    vec3 linear = indirect * ao + ((1.0 - fresnel) * diffuse * 0.64 + spec * 1.8) * nl + glow;
    \\    finalColor = vec4(encode(linear), 1.0);
    \\}
;

const channels = [_]struct { slot: c_int, name: [:0]const u8 }{
    .{ .slot = rl.MATERIAL_MAP_NORMAL, .name = "normalMap" },
    .{ .slot = rl.MATERIAL_MAP_METALNESS, .name = "metalMap" },
    .{ .slot = rl.MATERIAL_MAP_ROUGHNESS, .name = "roughMap" },
    .{ .slot = rl.MATERIAL_MAP_OCCLUSION, .name = "aoMap" },
    .{ .slot = rl.MATERIAL_MAP_EMISSION, .name = "emissionMap" },
};

fn member(object: std.json.Value, name: []const u8) std.json.Value {
    return if (object == .object) object.object.get(name) orelse .null else .null;
}

fn number(value: std.json.Value, default: f32) f32 {
    return switch (value) {
        .float => @floatCast(value.float),
        .integer => @floatFromInt(value.integer),
        else => default,
    };
}

fn readMaterials(arena: std.mem.Allocator, path: [:0]const u8) []const std.json.Value {
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return &.{};
    defer rl.UnloadFileData(raw);
    if (size < 20 or !std.mem.eql(u8, raw[0..4], "glTF")) return &.{};
    const len = std.mem.readInt(u32, raw[12..16], .little);
    if (len > size - 20) return &.{};
    const doc = std.json.parseFromSliceLeaky(std.json.Value, arena, raw[20..][0..len], .{ .allocate = .alloc_always }) catch return &.{};
    const materials = member(doc, "materials");
    return if (materials == .array) materials.array.items else &.{};
}

fn triple(name: [:0]const u8, out: *[3]f32) void {
    const value = std.c.getenv(name.ptr) orelse return;
    var it = std.mem.splitScalar(u8, std.mem.span(value), ',');

    for (out) |*o| o.* = std.fmt.parseFloat(f32, it.next() orelse return) catch return;
}

fn setting(name: [:0]const u8, default: f32) f32 {
    const value = std.c.getenv(name.ptr) orelse return default;
    return std.fmt.parseFloat(f32, std.mem.span(value)) catch default;
}

pub fn show(path: [:0]const u8, mode: []const u8) void {
    const hidden: c_int = if (std.c.getenv("DF_HIDDEN") != null) rl.FLAG_WINDOW_HIDDEN else 0;
    rl.SetConfigFlags(@intCast(rl.FLAG_MSAA_4X_HINT | hidden));
    rl.InitWindow(@intFromFloat(setting("DF_VIEW_W", 1280)), @intFromFloat(setting("DF_VIEW_H", 720)), "Ironflare material preview");
    defer rl.CloseWindow();
    rl.SetTargetFPS(60);

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);
    defer arena.deinit();
    const authored = readMaterials(arena.allocator(), path);
    const model = rl.LoadModel(path.ptr);
    defer rl.UnloadModel(model);
    @import("etc.zig").apply(model, path);
    const before = std.c.getenv("DF_VIEW_BEFORE") != null;
    if (std.mem.eql(u8, mode, "game") and !before) @import("pbrmat.zig").apply(model, path);
    for (model.materials[0..@intCast(model.materialCount)]) |mat| {
        const albedo = &mat.maps[rl.MATERIAL_MAP_ALBEDO].texture;

        if (albedo.id > 1 and albedo.mipmaps <= 1 and albedo.format < rl.PIXELFORMAT_COMPRESSED_DXT1_RGB) rl.GenTextureMipmaps(albedo);
        if (albedo.id > 1) rl.SetTextureFilter(albedo.*, rl.TEXTURE_FILTER_TRILINEAR);

        for (channels) |channel| {
            const tex = &mat.maps[@intCast(channel.slot)].texture;
            if (tex.id <= 1) continue;
            if (tex.mipmaps <= 1) rl.GenTextureMipmaps(tex);
            rl.SetTextureFilter(tex.*, rl.TEXTURE_FILTER_TRILINEAR);
        }
    }

    const shader = gfx.shader(vs, fs);
    defer rl.UnloadShader(shader);
    for (channels) |channel|
        shader.locs[@intCast(rl.SHADER_LOC_MAP_ALBEDO + channel.slot)] = rl.GetShaderLocation(shader, channel.name);
    const eye = rl.GetShaderLocation(shader, "eye");
    const flags = rl.GetShaderLocation(shader, "mapFlags");
    const factors = rl.GetShaderLocation(shader, "factors");
    const emission = rl.GetShaderLocation(shader, "emission");
    const view: c_int = if (std.mem.eql(u8, mode, "albedo")) 1 else if (std.mem.eql(u8, mode, "normals")) 2 else 0;
    rl.SetShaderValue(shader, rl.GetShaderLocation(shader, "viewMode"), &view, rl.SHADER_UNIFORM_INT);

    var sky_path: [512]u8 = undefined;
    var game = if (std.mem.eql(u8, mode, "game")) game: {
        var r = gfx.Renderer.init(@import("assets.zig").file(&sky_path, "sky/sky.hdr"), .{});
        r.sun_dir = (shared.math.Vec3{ .x = -0.48, .y = 0.56, .z = 0.68 }).normalize();
        r.sun_light = .{ 0.74, 0.74, 0.74 };
        r.sky_fill = .{ 0.72, 0.72, 0.72 };
        r.ground_fill = .{ 0.50, 0.50, 0.50 };
        r.fog = 0;
        r.keep_color = true;

        const map_name = std.c.getenv("DF_VIEW_MAP") orelse "islands";

        if (std.meta.stringToEnum(shared.terrain.Map, std.mem.span(map_name))) |m| {
            shared.terrain.current = m;
            if (shared.maps.get(m)) |d| r.applyPalette(d.palette);
            r.fog = 0;
        }

        triple("DF_VIEW_SUNLIGHT", &r.sun_light);
        triple("DF_VIEW_SKYFILL", &r.sky_fill);
        triple("DF_VIEW_GROUNDFILL", &r.ground_fill);
        if (std.c.getenv("DF_VIEW_ENV")) |env| gfx.Renderer.usePhoto(std.mem.span(env), setting("DF_VIEW_ENV_SUN", 0.5));

        if (std.c.getenv("DF_VIEW_SUN") != null) {
            const yaw = setting("DF_VIEW_SUN", 0);
            const up = setting("DF_VIEW_SUN_UP", 0.6);

            r.sun_dir = (shared.math.Vec3{ .x = @cos(up) * @cos(yaw), .y = @sin(up), .z = @cos(up) * @sin(yaw) }).normalize();
        }

        break :game r;
    } else null;

    const box = rl.GetModelBoundingBox(model);
    const raw_span = @max(box.max.y - box.min.y, box.max.x - box.min.x, box.max.z - box.min.z);
    if (raw_span <= 0) return;
    const scale = if (std.c.getenv("DF_VIEW_SIZE") != null) setting("DF_VIEW_SIZE", 5) / raw_span else if (raw_span > 40) 5 / raw_span else 1;
    const span = raw_span * scale;
    const target: rl.Vector3 = .{
        .x = (box.min.x + box.max.x) * 0.5 * scale + setting("DF_VIEW_SHIFT_X", 0) * span,
        .y = (box.min.y + box.max.y) * 0.5 * scale + setting("DF_VIEW_HEIGHT", 0) * span,
        .z = (box.min.z + box.max.z) * 0.5 * scale + setting("DF_VIEW_SHIFT_Z", 0) * span,
    };
    const fovy = setting("DF_VIEW_FOV", 34);
    var angle = setting("DF_VIEW_YAW", 0.20);
    var elevation = setting("DF_VIEW_PITCH", 0.08);
    var dist = span * setting("DF_VIEW_DISTANCE", 1.95);
    while (!rl.WindowShouldClose()) {
        if (rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT)) {
            const delta = rl.GetMouseDelta();
            angle -= delta.x * 0.008;
            elevation = std.math.clamp(elevation + delta.y * 0.008, -1.3, 1.3);
        }
        dist = std.math.clamp(dist * @exp(-rl.GetMouseWheelMove() * 0.12), span * 0.35, span * 6);
        const horizontal = dist * @cos(elevation);
        const cam: rl.Camera3D = .{
            .position = .{ .x = target.x + horizontal * @sin(angle), .y = target.y + dist * @sin(elevation), .z = target.z + horizontal * @cos(angle) },
            .target = target,
            .up = .{ .y = 1 },
            .fovy = fovy,
            .projection = rl.CAMERA_PERSPECTIVE,
        };
        rl.BeginDrawing();
        var bg = [3]f32{ 114, 116, 119 };
        triple("DF_VIEW_BG", &bg);
        rl.ClearBackground(.{ .r = @intFromFloat(bg[0]), .g = @intFromFloat(bg[1]), .b = @intFromFloat(bg[2]), .a = 255 });
        if (game) |*renderer| {
            const eye_at = shared.math.Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
            const look_at = (shared.math.Vec3{ .x = target.x - cam.position.x, .y = target.y - cam.position.y, .z = target.z - cam.position.z }).normalize();
            renderer.beginDynamic(eye_at, look_at, null);
            renderer.drawAuthoredModel(model, mesh.transform(.{}, mesh.Basis.world, scale));
            renderer.endShadow();
            renderer.begin(cam, 0);
            renderer.gunMaps(!before);
            renderer.drawAuthoredModel(model, mesh.transform(.{}, mesh.Basis.world, scale));
            renderer.gunMaps(false);
            renderer.end();
        } else {
            rl.BeginMode3D(cam);
            rlgl.rlDisableBackfaceCulling();
            rl.SetShaderValue(shader, eye, &cam.position, rl.SHADER_UNIFORM_VEC3);
            for (model.meshes[0..@intCast(model.meshCount)], 0..) |m, i| {
                const index: usize = @intCast(model.meshMaterial[i]);
                var mat = model.materials[index];
                mat.shader = shader;
                const material = if (index > 0 and index <= authored.len) authored[index - 1] else .null;
                const pbr = member(material, "pbrMetallicRoughness");
                const enabled = [4]f32{
                    @floatFromInt(@intFromBool(mat.maps[rl.MATERIAL_MAP_NORMAL].texture.id > 1)),
                    @floatFromInt(@intFromBool(mat.maps[rl.MATERIAL_MAP_METALNESS].texture.id > 1)),
                    @floatFromInt(@intFromBool(mat.maps[rl.MATERIAL_MAP_OCCLUSION].texture.id > 1)),
                    @floatFromInt(@intFromBool(mat.maps[rl.MATERIAL_MAP_EMISSION].texture.id > 1)),
                };
                const properties = [4]f32{
                    number(member(pbr, "metallicFactor"), if (pbr != .null) 1 else 0),
                    number(member(pbr, "roughnessFactor"), 1),
                    number(member(member(material, "normalTexture"), "scale"), 1),
                    @floatFromInt(@intFromBool(m.tangents != null)),
                };
                const authored_emission = member(material, "emissiveFactor");
                var glow: [3]f32 = @splat(0);
                if (authored_emission == .array and authored_emission.array.items.len == 3) {
                    for (&glow, authored_emission.array.items) |*channel, value| channel.* = number(value, 0);
                }
                rl.SetShaderValue(shader, flags, &enabled, rl.SHADER_UNIFORM_VEC4);
                rl.SetShaderValue(shader, factors, &properties, rl.SHADER_UNIFORM_VEC4);
                rl.SetShaderValue(shader, emission, &glow, rl.SHADER_UNIFORM_VEC3);
                rl.DrawMesh(m, mat, mesh.transform(.{}, mesh.Basis.world, scale));
            }
            rlgl.rlEnableBackfaceCulling();
            rl.EndMode3D();
        }
        if (game) |*renderer| if (std.c.getenv("DF_SHOT") != null) {
            const look = renderer.pbrLook(gfx.light_look[1]);
            std.debug.print("VIEW eye {d:.4} {d:.4} {d:.4} target {d:.4} {d:.4} {d:.4} fovy {d:.2} sun {d:.4} {d:.4} {d:.4} light {d:.4} {d:.4} {d:.4} gain {d:.4} look {d:.4} yaw {d:.4} ground {d:.4} {d:.4} {d:.4} sky {s} scale {d:.6}\n", .{
                cam.position.x,     cam.position.y,     cam.position.z,          target.x,                target.y,                target.z,               fovy,
                renderer.sun_dir.x, renderer.sun_dir.y, renderer.sun_dir.z,      renderer.sun_light[0],   renderer.sun_light[1],   renderer.sun_light[2],  look[0],
                gfx.light_look[1],  renderer.envYaw(),  renderer.ground_fill[0], renderer.ground_fill[1], renderer.ground_fill[2], gfx.Renderer.skyName(), scale,
            });
        };
        if (std.c.getenv("DF_SHOT")) |file| {
            rlgl.rlDrawRenderBatchActive();
            theme.screenshot(file);
            rl.EndDrawing();
            return;
        }
        rl.EndDrawing();
    }
}
