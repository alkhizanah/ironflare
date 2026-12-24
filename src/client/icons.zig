const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gunart = @import("gunart.zig");
const models_mod = @import("models.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");

const weapons = shared.weapons;
const Vec3 = shared.math.Vec3;

pub const icon_w: c_int = if (assets.mobile) 384 else 768;
pub const icon_h: c_int = icon_w / 2;
pub const live_w: c_int = if (assets.mobile) 960 else 1920;
pub const live_h: c_int = live_w / 2;

const vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matNormal;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec4 tint;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    nrm = normalize(vec3(matNormal * vec4(vertexNormal, 0.0)));
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src =
    \\#version 330
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec4 tint;
    \\uniform sampler2D texture0;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 viewDir;
    \\uniform vec3 rimColor;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec4 tex = texture(texture0, uv);
    \\    if (tex.a * colDiffuse.a < 0.3) discard;
    \\    vec3 base = tex.rgb * colDiffuse.rgb * tint.rgb;
    \\    vec3 n = normalize(nrm);
    \\    if (dot(n, viewDir) > 0.0) n = -n;
    \\    vec3 key = normalize(vec3(0.45, 0.8, 0.4));
    \\    vec3 fill = normalize(vec3(-0.6, 0.2, -0.5));
    \\    float k = max(dot(n, key), 0.0);
    \\    float f = max(dot(n, fill), 0.0);
    \\    float sky = n.y * 0.5 + 0.5;
    \\    vec3 h = normalize(key - viewDir);
    \\    float spec = pow(max(dot(n, h), 0.0), 28.0) * 0.35;
    \\    float rim = pow(1.0 - max(dot(n, -viewDir), 0.0), 3.0);
    \\    vec3 lift = max(base, vec3(0.06));
    \\    vec3 col = lift * (0.38 + 0.22 * sky + 0.95 * k + 0.28 * f) + spec + rimColor * rim * 0.75;
    \\    col = col / (col + vec3(0.85)) * 1.75;
    \\    finalColor = vec4(pow(clamp(col, 0.0, 1.0), vec3(0.92)), 1.0);
    \\}
;

const glass_fs_src =
    \\#version 330
    \\in vec3 nrm;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 viewDir;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 n = normalize(nrm);
    \\    float facing = abs(dot(n, viewDir));
    \\    float rim = 1.0 - facing;
    \\    if (dot(n, viewDir) > 0.0) n = -n;
    \\    float lift = reflect(viewDir, n).y;
    \\    float overhead = smoothstep(-0.12, 0.4, lift);
    \\    float card = smoothstep(0.6, 0.7, lift) * (1.0 - smoothstep(0.86, 0.94, lift));
    \\    vec3 smoked = colDiffuse.rgb * 0.075;
    \\    float reflection = 0.09 + 0.55 * rim * rim;
    \\    vec3 reflected = mix(vec3(0.10), vec3(0.56, 0.60, 0.66), overhead) + 0.32 * card;
    \\    finalColor = vec4(sqrt(mix(smoked * smoked, reflected * reflected, reflection)), mix(colDiffuse.a, 1.0, reflection));
    \\}
;

pub fn loadCarGlassShader() rl.Shader {
    return if (assets.mobile) rl.LoadShaderFromMemory(comptime esSource(vs_src), comptime esSource(glass_fs_src)) else rl.LoadShaderFromMemory(vs_src, glass_fs_src);
}

fn esSource(comptime src: [:0]const u8) [:0]const u8 {
    const head = "#version 330";

    return "#version 300 es\nprecision highp float;\nprecision highp sampler2D;" ++ src[head.len..];
}

pub fn loadShader() rl.Shader {
    return if (assets.mobile) rl.LoadShaderFromMemory(comptime esSource(vs_src), comptime esSource(fs_src)) else rl.LoadShaderFromMemory(vs_src, fs_src);
}

const gun_vs_src =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec3 at;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    nrm = vec3(matNormal * vec4(vertexNormal, 0.0));
    \\    at = vec3(matModel * vec4(vertexPosition, 1.0));
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const gun_fs_src =
    \\#version 330
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec3 at;
    \\uniform sampler2D texture0;
    \\uniform sampler2D normalMap;
    \\uniform sampler2D surfaceMap;
    \\uniform sampler2D occlusionMap;
    \\uniform sampler2D emissionMap;
    \\uniform vec4 colDiffuse;
    \\uniform vec4 has;
    \\uniform vec2 plain;
    \\uniform vec3 emissive;
    \\uniform vec3 viewDir;
    \\uniform vec3 wash;
    \\out vec4 finalColor;
    \\vec3 toLinear(vec3 c) { return c * (c * (c * 0.305306011 + 0.682171111) + 0.012522878); }
    \\vec3 toDisplay(vec3 c) { return max(1.055 * pow(max(c, vec3(0.0)), vec3(0.416666667)) - 0.055, vec3(0.0)); }
    \\float panel(vec3 r, vec3 way, vec2 size, float rough) {
    \\    float ahead = dot(r, way);
    \\    if (ahead <= 0.02) return 0.0;
    \\    vec3 side = normalize(cross(vec3(0.0, 1.0, 0.13), way));
    \\    vec2 p = abs(vec2(dot(r, side), dot(r, cross(way, side)))) / ahead;
    \\    float soft = 0.05 + 1.5 * rough * rough;
    \\    vec2 m = smoothstep(size + soft, size - min(vec2(soft), size), p);
    \\    return m.x * m.y / (1.0 + 2.2 * rough * rough);
    \\}
    \\vec3 studio(vec3 r, float rough) {
    \\    vec3 sky = mix(vec3(0.050, 0.053, 0.060), vec3(0.52, 0.55, 0.60), smoothstep(-0.35 - 0.6 * rough, 0.9, r.y));
    \\    sky += vec3(6.4, 6.2, 5.9) * panel(r, normalize(vec3(-0.30, 0.86, 0.42)), vec2(1.05, 0.34), rough);
    \\    sky += vec3(3.0, 3.2, 3.6) * panel(r, normalize(vec3(0.86, 0.22, 0.46)), vec2(0.20, 0.9), rough);
    \\    sky += vec3(2.4, 2.4, 2.5) * panel(r, normalize(vec3(-0.74, 0.10, 0.66)), vec2(0.14, 0.8), rough);
    \\    return sky;
    \\}
    \\void main() {
    \\    vec4 tex = texture(texture0, uv);
    \\    if (tex.a * colDiffuse.a < 0.3) discard;
    \\    vec3 n = normalize(nrm);
    \\    if (dot(n, viewDir) > 0.0) n = -n;
    \\    if (has.x > 0.5) {
    \\        vec3 dp1 = dFdx(at) * 2048.0;
    \\        vec3 dp2 = dFdy(at) * 2048.0;
    \\        vec2 du1 = dFdx(uv) * 2048.0;
    \\        vec2 du2 = dFdy(uv) * 2048.0;
    \\        vec3 p2 = cross(dp2, n);
    \\        vec3 p1 = cross(n, dp1);
    \\        vec3 tt = p2 * du1.x + p1 * du2.x;
    \\        vec3 bb = p2 * du1.y + p1 * du2.y;
    \\        float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-8));
    \\        vec3 nm = texture(normalMap, uv).xyz * 2.0 - 1.0;
    \\        if (nm.z > -0.4) n = normalize((tt * nm.x + bb * nm.y) * im + n * nm.z);
    \\    }
    \\    vec3 alb = toLinear(tex.rgb * colDiffuse.rgb);
    \\    vec2 surface = has.y > 0.5 ? texture(surfaceMap, uv).gb : plain;
    \\    float ao = has.z > 0.5 ? texture(occlusionMap, uv).r : 1.0;
    \\    float rough = clamp(surface.x, 0.08, 1.0);
    \\    float metal = surface.y;
    \\    vec3 across = normalize(cross(viewDir, vec3(0.0, 1.0, 0.0)));
    \\    vec3 rise = cross(across, viewDir);
    \\    vec3 v = vec3(0.0, 0.0, 1.0);
    \\    n = vec3(dot(n, across), dot(n, rise), -dot(n, viewDir));
    \\    float nv = max(n.z, 0.001);
    \\    vec3 f0 = mix(vec3(0.04), alb, metal);
    \\    vec4 q = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
    \\    float a004 = min(q.x * q.x, exp2(-9.28 * nv)) * q.x + q.y;
    \\    vec2 ab = vec2(-1.04, 1.04) * a004 + q.zw;
    \\    vec3 fss = f0 * ab.x + ab.y;
    \\    vec3 light = mix(vec3(0.18, 0.18, 0.20), vec3(0.70, 0.72, 0.77), n.y * 0.5 + 0.5) * ao;
    \\    light += vec3(2.25, 2.18, 2.06) * max(dot(n, normalize(vec3(-0.30, 0.86, 0.42))), 0.0) * mix(ao, 1.0, 0.4);
    \\    light += vec3(0.75, 0.79, 0.90) * max(dot(n, normalize(vec3(0.76, 0.22, 0.56))), 0.0) * ao;
    \\    float open = clamp(pow(nv + ao, exp2(-16.0 * rough * rough - 1.0)) - 1.0 + ao, 0.0, 1.0);
    \\    vec3 c = alb * (1.0 - metal) * (1.0 - fss) * light + studio(reflect(-v, n), rough) * fss * open;
    \\    c *= wash;
    \\    if (has.w > 0.5) c += 1.6 * (1.0 - exp(-3.0 * emissive * toLinear(texture(emissionMap, uv).rgb)));
    \\    float peak = max(c.r, max(c.g, c.b));
    \\    if (peak > 0.76) {
    \\        float top = 1.0 - 0.0576 / (peak - 0.52);
    \\        c *= top / peak;
    \\        c = mix(vec3(top), c, 1.0 / (0.15 * (peak - top) + 1.0));
    \\    }
    \\    finalColor = vec4(toDisplay(c), 1.0);
    \\}
;

const GunLocs = struct {
    view: c_int,
    has: c_int,
    plain: c_int,
    emissive: c_int,
};

const gun_maps = .{
    .{ rl.SHADER_LOC_MAP_ALBEDO, "texture0" },
    .{ rl.SHADER_LOC_MAP_NORMAL, "normalMap" },
    .{ rl.SHADER_LOC_MAP_ROUGHNESS, "surfaceMap" },
    .{ rl.SHADER_LOC_MAP_OCCLUSION, "occlusionMap" },
    .{ rl.SHADER_LOC_MAP_EMISSION, "emissionMap" },
};

fn loadGunShader() rl.Shader {
    const sh = if (assets.mobile) rl.LoadShaderFromMemory(comptime esSource(gun_vs_src), comptime esSource(gun_fs_src)) else rl.LoadShaderFromMemory(gun_vs_src, gun_fs_src);

    if (sh.id == rlgl.rlGetShaderIdDefault()) return sh;

    inline for ([_]c_int{ rl.SHADER_LOC_MAP_METALNESS, rl.SHADER_LOC_MAP_HEIGHT }) |slot| sh.locs[@intCast(slot)] = -1;
    inline for (gun_maps) |map| sh.locs[@intCast(map[0])] = rl.GetShaderLocation(sh, map[1]);

    const plain_wash = [3]f32{ 1, 1, 1 };

    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "wash"), &plain_wash, rl.SHADER_UNIFORM_VEC3);

    return sh;
}

fn gunLocs(sh: rl.Shader) GunLocs {
    return .{
        .view = rl.GetShaderLocation(sh, "viewDir"),
        .has = rl.GetShaderLocation(sh, "has"),
        .plain = rl.GetShaderLocation(sh, "plain"),
        .emissive = rl.GetShaderLocation(sh, "emissive"),
    };
}

const Studio = struct { shader: rl.Shader, locs: GunLocs, wash: c_int };

var studio: ?Studio = null;

pub fn drawStudio(model: rl.Model, transform: rl.Matrix, toward: Vec3, wash: [3]f32) void {
    if (studio == null) {
        const sh = loadGunShader();

        studio = .{ .shader = sh, .locs = gunLocs(sh), .wash = rl.GetShaderLocation(sh, "wash") };
    }

    const s = studio.?;
    const way = [3]f32{ toward.x, toward.y, toward.z };

    rl.SetShaderValue(s.shader, s.locs.view, &way, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(s.shader, s.wash, &wash, rl.SHADER_UNIFORM_VEC3);
    drawWith(s.shader, s.locs, model, transform);
}

fn mapped(map: rl.MaterialMap) bool {
    return map.texture.id > 1 and map.texture.id != rlgl.rlGetTextureIdDefault();
}

fn yes(on: bool) f32 {
    return if (on) 1 else 0;
}

fn surface(shader: rl.Shader, locs: GunLocs, m: rl.Material) void {
    const glow = m.maps[rl.MATERIAL_MAP_EMISSION];
    const gain: f32 = @as(f32, if (glow.value > 0) glow.value else 1) / 255;
    const emissive = [3]f32{ @as(f32, @floatFromInt(glow.color.r)) * gain, @as(f32, @floatFromInt(glow.color.g)) * gain, @as(f32, @floatFromInt(glow.color.b)) * gain };
    const lit = emissive[0] + emissive[1] + emissive[2] > 0 and mapped(glow);
    const has = [4]f32{ yes(mapped(m.maps[rl.MATERIAL_MAP_NORMAL])), yes(mapped(m.maps[rl.MATERIAL_MAP_ROUGHNESS])), yes(mapped(m.maps[rl.MATERIAL_MAP_OCCLUSION])), yes(lit) };
    const plain = [2]f32{ m.maps[rl.MATERIAL_MAP_ROUGHNESS].value, m.maps[rl.MATERIAL_MAP_METALNESS].value };

    rl.SetShaderValue(shader, locs.has, &has, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(shader, locs.plain, &plain, rl.SHADER_UNIFORM_VEC2);
    rl.SetShaderValue(shader, locs.emissive, &emissive, rl.SHADER_UNIFORM_VEC3);
}

fn drawWith(shader: rl.Shader, locs: GunLocs, model: rl.Model, transform: rl.Matrix) void {
    var k: usize = 0;

    while (k < @as(usize, @intCast(model.meshCount))) : (k += 1) {
        var m = model.materials[@intCast(model.meshMaterial[k])];

        m.shader = shader;
        surface(shader, locs, m);
        rl.DrawMesh(model.meshes[k], m, transform);
    }
}

pub const Icons = struct {
    tex: [weapons.count]rl.RenderTexture2D,
    live: rl.RenderTexture2D,
    shader: rl.Shader,
    locs: GunLocs,
    arts: *const [weapons.count]gunart.Art,
    models: ?*const models_mod.Models,

    pub fn init(arts: *const [weapons.count]gunart.Art, models: ?*const models_mod.Models) Icons {
        const sh = loadGunShader();
        const icons: Icons = .{
            .tex = std.mem.zeroes([weapons.count]rl.RenderTexture2D),
            .live = rl.LoadRenderTexture(live_w, live_h),
            .shader = sh,
            .locs = gunLocs(sh),
            .arts = arts,
            .models = models,
        };

        return icons;
    }

    pub fn prepare(icons: *Icons, weapon: u8) void {
        const t = &icons.tex[weapon];
        if (t.id != 0) return;

        t.* = rl.LoadRenderTexture(icon_w, icon_h);
        icons.render(t, weapon, 0.42, 0.18);
    }

    pub fn build(arts: *const [weapons.count]gunart.Art, models: ?*const models_mod.Models) Icons {
        var icons = init(arts, models);

        for (0..weapons.count) |i| {
            icons.prepare(@intCast(i));
            assets.pace();
        }

        return icons;
    }

    pub fn unload(icons: Icons) void {
        for (icons.tex) |t| if (t.id != 0) rl.UnloadRenderTexture(t);

        rl.UnloadRenderTexture(icons.live);
        rl.UnloadShader(icons.shader);
    }

    pub fn renderLive(icons: *const Icons, weapon: u8, yaw: f32) void {
        var live = icons.live;

        icons.render(&live, weapon, yaw, 0.2);
    }

    fn render(icons: *const Icons, target: *rl.RenderTexture2D, weapon: u8, yaw: f32, pitch: f32) void {
        const art = icons.arts[weapon];
        const forward = Vec3{ .x = -@cos(yaw) * @cos(pitch), .y = -@sin(pitch), .z = @sin(yaw) * @cos(pitch) };
        const right = forward.cross(Vec3{ .y = 1 }).normalize();
        const up = right.cross(forward).normalize();
        var lo = [2]f32{ 1e9, 1e9 };
        var hi = [2]f32{ -1e9, -1e9 };
        var center = Vec3{};

        if (art.box) |box| {
            center = .{ .x = (box.min.x + box.max.x) / 2, .y = (box.min.y + box.max.y) / 2, .z = (box.min.z + box.max.z) / 2 };

            for (0..8) |c| {
                const p = Vec3{ .x = if (c & 1 != 0) box.max.x else box.min.x, .y = if (c & 2 != 0) box.max.y else box.min.y, .z = if (c & 4 != 0) box.max.z else box.min.z };
                const d = p.sub(center);
                const px = d.dot(right);
                const py = d.dot(up);

                lo = .{ @min(lo[0], px), @min(lo[1], py) };
                hi = .{ @max(hi[0], px), @max(hi[1], py) };
            }
        } else {
            const s = weapons.specs[weapon];
            const reach = @max(0.25, s.reach() + s.look.stock + 0.1);

            center = .{ .z = -s.look.barrel * 0.5 };
            lo = .{ -reach * 0.55, -reach * 0.2 };
            hi = .{ reach * 0.55, reach * 0.2 };
        }

        const aspect = @as(f32, @floatFromInt(target.texture.width)) / @as(f32, @floatFromInt(target.texture.height));
        const span = @max(hi[1] - lo[1], (hi[0] - lo[0]) / aspect) * 1.12;
        const aim = center.add(right.scale((lo[0] + hi[0]) / 2)).add(up.scale((lo[1] + hi[1]) / 2));
        const eye = aim.sub(forward.scale(6));
        const cam: rl.Camera3D = .{
            .position = .{ .x = eye.x, .y = eye.y, .z = eye.z },
            .target = .{ .x = aim.x, .y = aim.y, .z = aim.z },
            .up = .{ .x = up.x, .y = up.y, .z = up.z },
            .fovy = span,
            .projection = rl.CAMERA_ORTHOGRAPHIC,
        };
        const vd = [3]f32{ forward.x, forward.y, forward.z };

        rl.SetShaderValue(icons.shader, icons.locs.view, &vd, rl.SHADER_UNIFORM_VEC3);
        rl.BeginTextureMode(target.*);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
        rl.BeginMode3D(cam);
        rlgl.rlEnableDepthTest();
        rlgl.rlDisableBackfaceCulling();

        if (art.body) |body| {
            icons.drawLit(body, mesh.identity);

            if (art.extra) |extra| icons.drawLit(extra.model, mesh.transform(extra.offset, mesh.Basis.world, 1));
        } else if (icons.models) |models| {
            var m = rl.LoadMaterialDefault();

            m.shader = icons.shader;
            m.maps[0].color = .{ .r = 90, .g = 96, .b = 104, .a = 255 };
            surface(icons.shader, icons.locs, m);
            rl.DrawMesh(models.guns[weapon], m, mesh.identity);
        }

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableBackfaceCulling();
        rl.EndMode3D();
        rl.EndTextureMode();
        rl.GenTextureMipmaps(&target.texture);
        rl.SetTextureFilter(target.texture, rl.TEXTURE_FILTER_TRILINEAR);
    }

    fn drawLit(icons: *const Icons, model: rl.Model, transform: rl.Matrix) void {
        drawWith(icons.shader, icons.locs, model, transform);
    }
};

pub fn power(s: weapons.Spec, rarity: u8) u32 {
    const dmg = s.damage * @as(f32, @floatFromInt(@max(s.pellets, 1))) * weapons.rarity_damage[rarity];
    const rate = 1 / @max(s.interval, 0.01);
    const v = dmg * @sqrt(@min(rate, 25)) * 12;

    return @intFromFloat(std.math.clamp(v, 60, 1999));
}
