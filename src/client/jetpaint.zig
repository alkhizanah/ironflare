const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const mesh = @import("mesh.zig");
const air = @import("air.zig");
const shipped = @import("shippaint.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Basis = mesh.Basis;
const phone = assets.mobile;
const shapes = shared.jetshapes.all;

const vs_src =
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 toJet;
    \\uniform mat4 toShade;
    \\uniform vec3 eye;
    \\uniform vec4 roomLow;
    \\uniform vec3 roomFit;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec3 away;
    \\out vec4 tint;
    \\out vec3 room;
    \\out vec3 lay;
    \\out vec3 spot;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    vec4 world = matModel * vec4(vertexPosition, 1.0);
    \\    away = world.xyz - eye;
    \\    nrm = normalize(mat3(matModel) * vertexNormal);
    \\    tint = vertexColor;
    \\    spot = (toJet * world).xyz;
    \\    vec3 out1 = normalize(mat3(toJet) * nrm);
    \\    room = (spot + out1 * roomLow.w * 1.15 - roomLow.xyz) * roomFit;
    \\    lay = (toShade * vec4(spot + out1 * roomLow.w * 0.35, 1.0)).xyz;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src =
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec3 away;
    \\in vec4 tint;
    \\in vec3 room;
    \\in vec3 lay;
    \\in vec3 spot;
    \\uniform sampler2D texture0;
    \\uniform mediump sampler3D openMap;
    \\uniform mediump sampler2DShadow shadeMap;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 sunDir;
    \\uniform vec3 sunCol;
    \\uniform vec3 skyTop;
    \\uniform vec3 skyLow;
    \\uniform vec3 sea;
    \\uniform vec4 haze;
    \\uniform vec4 shadeFit;
    \\uniform vec3 shares;
    \\uniform vec4 pipe;
    \\out vec4 finalColor;
    \\float sunSeen() {
    \\    if (shadeFit.x < 0.5) return 1.0;
    \\    vec3 q = vec3(lay.xy, min(lay.z, 1.0) - 0.0016);
    \\#ifdef PHONE
    \\    return texture(shadeMap, q);
    \\#else
    \\    vec2 t = shadeFit.yz;
    \\    float s = texture(shadeMap, q + vec3(t.x, t.y * 0.4, 0.0)) + texture(shadeMap, q + vec3(-t.x * 0.4, t.y, 0.0));
    \\    s += texture(shadeMap, q + vec3(-t.x, -t.y * 0.4, 0.0)) + texture(shadeMap, q + vec3(t.x * 0.4, -t.y, 0.0));
    \\    return s * 0.25;
    \\#endif
    \\}
    \\float lobe(float nh, float rough) {
    \\    float a2 = rough * rough * rough * rough;
    \\    float d = nh * nh * (a2 - 1.0) + 1.0;
    \\    return a2 / (3.1416 * d * d);
    \\}
    \\void main() {
    \\    float dist = length(away);
    \\    vec3 v = -away / max(dist, 0.001);
    \\    vec3 n = normalize(nrm);
    \\    if (dot(n, v) < 0.0) n = -n;
    \\    vec4 texel = texture(texture0, uv);
    \\    vec3 paint = pow(texel.rgb * colDiffuse.rgb * tint.rgb, vec3(2.2));
    \\    float lum = dot(paint, vec3(0.3, 0.59, 0.11));
    \\    float pane = 1.0 - step(0.98, colDiffuse.a);
    \\    float wide = dot(pow(texture(texture0, uv, 3.5).rgb * colDiffuse.rgb * tint.rgb, vec3(2.2)), vec3(0.3, 0.59, 0.11));
    \\    paint *= mix(clamp(pow((lum + 0.004) / (wide + 0.004), 1.1), 0.5, 1.35), 1.0, pane);
    \\    vec3 px = dFdx(away);
    \\    vec3 py = dFdy(away);
    \\    vec3 a = cross(py, n);
    \\    vec3 b = cross(n, px);
    \\    float det = dot(px, a);
    \\    float height = sqrt(lum);
    \\    vec3 g = sign(det) * (dFdx(height) * a + dFdy(height) * b) * 0.045;
    \\    float cap = abs(det) * 0.5;
    \\    g *= min(1.0, cap / max(length(g), 1e-9)) * (1.0 - pane) * clamp(1.6 - dist * 0.012, 0.0, 1.0);
    \\    n = normalize(abs(det) * n - g + n * 1e-9);
    \\    float off = length(vec2(abs(spot.x) - pipe.x, spot.y - pipe.y)) / pipe.w;
    \\    float metal = smoothstep(3.2, 0.4, (spot.z - pipe.z) / pipe.w) * smoothstep(1.75, 1.35, off) * (1.0 - pane);
    \\    float band = 0.5 + 0.5 * sin((spot.z - pipe.z) / pipe.w * 4.2);
    \\    paint = mix(paint, max(paint, vec3(0.05)) * mix(vec3(0.95, 0.68, 0.46), vec3(0.58, 0.6, 0.74), band), metal * 0.8);
    \\    float rough = mix(mix(0.36, 0.5, smoothstep(0.02, 0.25, lum)), 0.1, pane);
    \\    rough = mix(rough, 0.32, metal);
    \\    float full = mix(shares.y, n.y > 0.0 ? shares.x : shares.z, abs(n.y));
    \\    float open = mix(clamp(texture(openMap, room).r / full, 0.0, 1.0), 1.0, pane);
    \\    open *= open;
    \\    float seen = mix(sunSeen(), 1.0, pane);
    \\    float nv = max(dot(n, v), 0.0);
    \\    float nl = max(dot(n, sunDir), 0.0);
    \\    float nh = max(dot(n, normalize(sunDir + v)), 0.0);
    \\    float up = n.y * 0.5 + 0.5;
    \\    vec3 fill = mix(sea, mix(skyLow, skyTop, 0.45), smoothstep(0.05, 0.95, up));
    \\    vec3 lit = fill * open + sunCol * nl * seen;
    \\    vec3 r = reflect(-v, n);
    \\    vec3 world = mix(sea, mix(skyLow, skyTop, smoothstep(0.0, 0.75, r.y)), smoothstep(-0.05 - rough * 0.5, 0.05 + rough * 0.5, r.y));
    \\    float edge = pow(1.0 - nv, 5.0);
    \\    float mirror = mix(0.075 + 0.5 * edge * (1.0 - rough), 0.2 + 0.75 * edge, pane);
    \\    mirror = mix(mirror, 0.17, metal) * mix(0.25, 1.0, open);
    \\    float glint = min(lobe(nh, rough), 7.0) * (0.05 + 0.1 * metal + 0.5 * edge) + lobe(nh, 0.68) * 0.035;
    \\    glint = mix(glint, min(lobe(nh, rough), 24.0) * 0.06, pane) * nl * seen;
    \\    vec3 c = paint * lit * (1.0 - mirror * 0.6) + world * mirror + sunCol * glint;
    \\    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    \\    c = mix(c, haze.rgb, 1.0 - exp(-max(dist - 60.0, 0.0) * haze.w));
    \\    finalColor = vec4(c, mix(1.0, clamp(colDiffuse.a + mirror + glint, 0.0, 1.0), pane));
    \\}
;

const names = [_][:0]const u8{ "eye", "sunDir", "sunCol", "skyTop", "skyLow", "sea", "haze", "shadeFit", "shares", "roomLow", "roomFit", "toJet", "toShade", "openMap", "pipe" };
const head = if (phone) "#version 300 es\n#define PHONE\nprecision highp float;\n" else "#version 330\n";
const room_unit = 9;
const shade_map = 10;
const shade_side = if (phone) 768 else 1536;
const fineness = if (phone) 84 else 128;
const nobody = std.math.maxInt(usize);

pub const shade_count = if (phone) 1 else 3;
pub const Body = struct { who: usize, kind: usize, basis: Basis, model: rl.Model, far: f32 = 0 };

var shader: ?rl.Shader = null;
var locs: [names.len]c_int = undefined;
var blank: [2]c_uint = .{ 0, 0 };
var rooms: [air.count]shipped.Room = @splat(.{});
var shades: [shade_count]shipped.Shade = @splat(.{ .owner = nobody });
var bound: ?*const shipped.Shade = null;

fn program() rl.Shader {
    if (shader) |s| return s;

    var made = rl.LoadShaderFromMemory(comptime head ++ vs_src, comptime head ++ fs_src);

    for (names, &locs) |name, *loc| loc.* = rl.GetShaderLocation(made, name.ptr);

    made.locs[@as(usize, @intCast(rl.SHADER_LOC_MAP_DIFFUSE)) + shade_map] = rl.GetShaderLocation(made, "shadeMap");
    blank = gfx.Renderer.depthTarget(4);
    shader = made;

    return made;
}

pub fn learn(kind: usize, body: rl.Model, box: rl.BoundingBox) void {
    shipped.dropRoom(&rooms[kind]);
    rooms[kind] = shipped.survey(&.{.{ .model = body }}, vec(box.min.x, box.min.y, box.min.z), vec(box.max.x, box.max.y, box.max.z), fineness);
}

pub fn forget(kind: usize) void {
    shipped.dropRoom(&rooms[kind]);
}

pub fn keep(out: *[shade_count]Body, n: *usize, body: Body) void {
    var next = body;

    for (out[0..n.*]) |*o| {
        if (next.far < o.far) std.mem.swap(Body, o, &next);
    }

    if (n.* < out.len) {
        out[n.*] = next;
        n.* += 1;
    }
}

pub fn cast(r: *gfx.Renderer, bodies: []const Body) void {
    for (&shades) |*s| {
        const kept = for (bodies) |b| {
            if (b.who == s.owner) break true;
        } else false;

        if (!kept) s.owner = nobody;
    }

    for (bodies) |b| {
        const own = for (&shades) |*s| {
            if (s.owner == b.who) break s;
        } else for (&shades) |*s| {
            if (s.owner == nobody) break s;
        } else continue;
        const d = r.sun_dir;
        const sun = vec(b.basis.x.dot(d), b.basis.y.dot(d), b.basis.z.dot(d));
        const kind: f32 = @floatFromInt(b.kind);
        const room = rooms[b.kind];

        if (own.owner == b.who and own.pose == kind and own.sun.distance(sun) < (if (phone) @as(f32, 0.02) else 0.002)) continue;

        if (room.texture == 0) continue;

        own.owner = b.who;
        own.pose = kind;
        shipped.cast(r, own, sun, room.low, room.low.add(room.size), &.{.{ .model = b.model }});
    }
}

pub fn dropShades() void {
    for (&shades) |*s| {
        shipped.dropShade(s);
        s.owner = nobody;
    }
}

fn linear(c: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = std.math.pow(f32, @max(x, 0), 2.2) * k;

    return out;
}

fn softer(c: [3]f32, k: f32) [3]f32 {
    const grey = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = x + (grey * 1.15 - x) * k;

    return out;
}

pub fn begin(r: *gfx.Renderer, eye: Vec3, bright: f32, soft: f32) void {
    const sh = program();
    const night = r.environment.night;
    const low = softer(linear(r.fog_color, 1), soft);
    const top = softer(linear(r.zenith, 1), soft);
    const sun = linear(r.sun_light, std.math.lerp(bright, bright * 2.45, night));
    const lift = std.math.lerp(1.25, 7, night);
    const glow = [3]f32{ 0.016 * night, 0.026 * night, 0.05 * night };
    var sea: [3]f32 = undefined;

    for (&sea, low, top, [_]f32{ 0.1, 0.17, 0.24 }, [_]f32{ 0.3, 0.26, 0.2 }) |*o, l, t, wet, dry| o.* = (l * 0.6 + t * 0.4) * std.math.lerp(wet, dry, soft) * lift + 0.004 + 0.006 * night;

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

    rl.SetShaderValue(sh, locs[6], &haze, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(sh, locs[8], &shipped.shares, rl.SHADER_UNIFORM_VEC3);

    if (std.c.getenv("DF_JETLIGHT") != null) std.debug.print("jetlight sun {any} low {any} top {any} night {d}\n", .{ r.sun_light, r.fog_color, r.zenith, night });
}

pub fn set(who: ?usize, kind: usize, origin: Vec3, basis: Basis) void {
    const sh = shader.?;
    const room = rooms[kind];
    const k = air.specs[kind].scale;
    const pipe = shapes[kind].pipe;
    const shade = if (who) |w| (for (&shades) |*s| {
        if (s.owner == w) break s;
    } else null) else null;
    const fit: [4]f32 = if (shade) |s| .{ 1, 0.045 / s.metres[0], 0.045 / s.metres[1], 0 } else .{ 0, 0, 0, 0 };
    const low = [4]f32{ room.low.x, room.low.y, room.low.z, room.cell };
    const size = [3]f32{ 1 / @max(room.size.x, 0.01), 1 / @max(room.size.y, 0.01), 1 / @max(room.size.z, 0.01) };
    const small: Basis = .{ .x = basis.x.scale(1 / k), .y = basis.y.scale(1 / k), .z = basis.z.scale(1 / k) };

    rl.SetShaderValue(sh, locs[7], &fit, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(sh, locs[9], &low, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(sh, locs[10], &size, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValueMatrix(sh, locs[11], shipped.undo(origin, small));
    rl.SetShaderValueMatrix(sh, locs[12], if (shade) |s| s.view else mesh.identity);
    gl.bind(room_unit, gl.volume, room.texture);
    gl.bind(0, gl.flat, 0);
    rl.SetShaderValue(sh, locs[13], &@as(c_int, room_unit), rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(sh, locs[14], &pipe, rl.SHADER_UNIFORM_VEC4);
    bound = shade;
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

        const kept = material.maps[shade_map];

        material.shader = shader.?;
        material.maps[shade_map].texture = .{ .id = if (bound) |s| s.target[1] else blank[1], .width = shade_side, .height = shade_side, .mipmaps = 1, .format = 1 };
        rl.DrawMesh(model.meshes[i], material, transform);
        material.maps[shade_map] = kept;
        gfx.draw_calls += 1;
        gfx.draw_tris += @intCast(model.meshes[i].triangleCount);
    }
}

pub fn drop() void {
    if (shader) |s| rl.UnloadShader(s);
    if (blank[0] != 0) gfx.Renderer.freeTarget(blank);

    dropShades();
    blank = .{ 0, 0 };
    shader = null;
}
