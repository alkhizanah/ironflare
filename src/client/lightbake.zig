const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const models = @import("models.zig");
const mips = @import("mips.zig");
const propart = @import("propart.zig");
const render = @import("render.zig");

const Vec3 = shared.math.Vec3;

// Offline integration only. More samples leave the runtime texture layout unchanged.
const directions = 512;
const depth_res: c_int = 4096;
const lowest: f32 = 0.06;
const land_top = 44;
const face_res: c_int = 256;
const max_probes = 16;
const ao_look = [3]f32{ 1, 0, 1 };
const vol_layers = 8;
const vol_height: f32 = 32;
const vol_spacing: f32 = 0.75;
const vol_cap = 384;
const vol_lift: f32 = 0.35;
const gi_dirs = 768;
const gi_res: c_int = 2048;
const gi_amb: f32 = 0.75;
const gi_cap: f32 = 1.5;
const sky_look = [4]f32{ 1, vol_lift, 0, gi_cap };
pub const vol_slot: c_int = 10;
pub const base_slot: c_int = 9;
const gl_texture_3d: c_uint = 0x806F;
const gl_texture_2d: c_uint = 0x0DE1;
const rm = @import("raymath");

pub const glsl =
    \\uniform highp sampler3D skyVol;
    \\uniform highp sampler2D skyBase;
    \\uniform vec4 skyLook;
    \\#ifdef VERTEX_SKY
    \\in mediump vec4 skyAt;
    \\#endif
    \\float skyVis(vec3 n) {
    \\#ifdef WALL_VERTEX
    \\    return wallIrr.w;
    \\#elif defined(VERTEX_SKY)
    \\    if (groundXf.z < 0.5) return 1.0;
    \\    return mix(1.0, clamp(2.0 * skyAt.r + 3.0 * dot(skyAt.gba - 0.5, n), 0.0, skyLook.w), skyLook.x);
    \\#else
    \\#ifndef CHUNK_LIT
    \\    if (groundXf.z < 0.5) return 1.0;
    \\#endif
    \\    highp vec3 p = worldPos + n * skyLook.y;
    \\    highp vec2 uv = (p.xz + groundXf.x) * groundXf.y;
    \\    highp float h = p.y - textureLod(skyBase, uv, 0.0).r;
    \\    vec4 s = textureLod(skyVol, vec3(uv, sqrt(clamp(h * 0.03125, 0.0, 1.0))), 0.0);
    \\    return mix(1.0, clamp(2.0 * s.r + 3.0 * dot(s.gba - 0.5, n), 0.0, skyLook.w), skyLook.x);
    \\#endif
    \\}
    \\
;

pub const vertex_decl =
    \\#ifdef VERTEX_SKY
    \\uniform mediump vec4 skyLook;
    \\uniform highp vec3 groundXf;
    \\uniform highp sampler2D skyBase;
    \\uniform highp sampler3D skyVol;
    \\out mediump vec4 skyAt;
    \\#endif
    \\
;

pub const vertex_body =
    \\#ifdef VERTEX_SKY
    \\    skyAt = vec4(0.5);
    \\    if (groundXf.z >= 0.5) {
    \\        highp vec3 skyPos = worldPos + worldNormal * skyLook.y;
    \\        highp vec2 skyUv = (skyPos.xz + groundXf.x) * groundXf.y;
    \\        highp float skyRise = skyPos.y - textureLod(skyBase, skyUv, 0.0).r;
    \\        skyAt = textureLod(skyVol, vec3(skyUv, sqrt(clamp(skyRise * 0.03125, 0.0, 1.0))), 0.0);
    \\    }
    \\#endif
    \\
;

pub const glsl_apply =
    \\#if defined(WALL_VERTEX) || defined(PACKED_VIEW) || defined(CHUNK_LIT) || defined(LIT_LEAF) || defined(HAND_SKIN) || (defined(LIT_PROP) && !defined(FRONTIER_STATIC_ROCK))
    \\    // With initial occlusion 1, min(1, gi) * max(gi, 1) is gi.
    \\    bakedOcc = skyVis(n);
    \\#else
    \\    float gi = skyVis(n);
    \\    bakedOcc = min(bakedOcc, gi) * max(gi, 1.0);
    \\#endif
    \\
;

const gi_shade = std.fmt.comptimePrint("const float AMB = {d:.3};\n", .{gi_amb}) ++
    \\uniform highp sampler2DShadow sunMap;
    \\uniform highp mat4 sunVP;
    \\uniform vec3 sunDir;
    \\uniform vec3 sunLin;
    \\uniform vec3 rayDir;
    \\uniform highp sampler2DShadow sheet;
    \\uniform highp vec2 look;
    \\uniform vec3 irrSH[9];
    \\out vec4 finalColor;
    \\vec3 irr(vec3 n) {
    \\    vec3 c = irrSH[0] + irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z + irrSH[4] * (n.x * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\    return max(c, vec3(0.0));
    \\}
    \\void shade(highp vec3 wp, vec3 nrm, vec3 alb) {
    \\    if (texture(sheet, vec3(gl_FragCoord.xy / look.x, gl_FragCoord.z + look.y)) > 0.5) discard;
    \\    vec3 n = normalize(nrm);
    \\    float face = dot(n, rayDir) <= 0.0 ? 1.0 : 0.5;
    \\    if (face < 0.75) n = -n;
    \\    float ndl = max(dot(n, sunDir), 0.0);
    \\    highp vec4 lp = sunVP * vec4(wp + n * 0.15 + sunDir * 0.1, 1.0);
    \\    highp vec3 sp = lp.xyz / lp.w * 0.5 + 0.5;
    \\    float lit = texture(sunMap, vec3(sp.xy, sp.z - 0.0005));
    \\    if (sp.x < 0.0 || sp.y < 0.0 || sp.x > 1.0 || sp.y > 1.0) lit = 1.0;
    \\    vec3 a = pow(clamp(alb, 0.0, 1.0), vec3(2.2));
    \\    finalColor = vec4(a * (sunLin * ndl * lit + irr(n) * AMB), face);
    \\}
    \\
;

const gi_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\out highp vec3 wp;
    \\out vec3 wn;
    \\out vec2 uv;
    \\out vec4 col;
    \\void main() {
    \\    wp = (matModel * vec4(vertexPosition, 1.0)).xyz;
    \\    wn = mat3(matModel) * vertexNormal;
    \\    uv = vertexTexCoord;
    \\    col = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const gi_inst_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\in mat4 instanceTransform;
    \\uniform mat4 mvp;
    \\out highp vec3 wp;
    \\out vec3 wn;
    \\out vec2 uv;
    \\out vec4 col;
    \\void main() {
    \\    wp = (instanceTransform * vec4(vertexPosition, 1.0)).xyz;
    \\    wn = mat3(instanceTransform) * vertexNormal;
    \\    uv = vertexTexCoord;
    \\    col = vertexColor;
    \\    gl_Position = mvp * vec4(wp, 1.0);
    \\}
;

const gi_in =
    \\#version 330
    \\in highp vec3 wp;
    \\in vec3 wn;
    \\in vec2 uv;
    \\in vec4 col;
    \\
;

const gi_solid_fs = gi_in ++ gi_shade ++
    \\void main() {
    \\    shade(wp, wn, col.rgb);
    \\}
;

const gi_inst_fs = gi_in ++ "uniform sampler2D texture0;\nuniform vec4 colDiffuse;\n" ++ gi_shade ++
    \\void main() {
    \\    vec4 t = texture(texture0, uv);
    \\    if (t.a * colDiffuse.a < 0.45) discard;
    \\    shade(wp, wn, col.rgb * t.rgb * colDiffuse.rgb);
    \\}
;

const gi_land_fs = gi_in ++ "uniform sampler2D texture0;\nuniform float extent;\n" ++ gi_shade ++
    \\void main() {
    \\    shade(wp, wn, texture(texture0, (wp.xz + extent) / (2.0 * extent)).rgb);
    \\}
;

const gi_sheet_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\uniform float lift;
    \\void main() {
    \\    gl_Position = mvp * vec4(vertexPosition + vec3(0.0, lift, 0.0), 1.0);
    \\}
;

const gi_sheet_fs =
    \\#version 330
    \\out vec4 finalColor;
    \\void main() {
    \\    finalColor = vec4(1.0);
    \\}
;

const gi_gather_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\void main() {
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const gi_gather_fs =
    \\#version 330
    \\uniform highp sampler2D baseMap;
    \\uniform highp sampler2D scene;
    \\uniform highp mat4 viewVP;
    \\uniform highp vec4 grid;
    \\uniform vec3 rayDir;
    \\uniform vec3 irrSH[9];
    \\out vec4 finalColor;
    \\vec3 irr(vec3 n) {
    \\    vec3 c = irrSH[0] + irrSH[1] * n.x + irrSH[2] * n.y + irrSH[3] * n.z + irrSH[4] * (n.x * n.z) + irrSH[5] * (n.x * n.y) + irrSH[6] * (n.y * n.z) + irrSH[7] * (3.0 * n.y * n.y - 1.0) + irrSH[8] * (n.x * n.x - n.z * n.z);
    \\    return max(c, vec3(0.0));
    \\}
    \\void main() {
    \\    ivec2 px = ivec2(gl_FragCoord.xy);
    \\    highp float base = texelFetch(baseMap, px, 0).r;
    \\    highp vec2 xz = (vec2(px) + 0.5) / grid.y * 2.0 * grid.x - grid.x;
    \\    highp vec4 lp = viewVP * vec4(xz.x, base + grid.z, xz.y, 1.0);
    \\    highp vec2 sp = clamp(lp.xy / lp.w * 0.5 + 0.5, 0.0, 0.9999);
    \\    vec4 s = texelFetch(scene, ivec2(sp * grid.w), 0);
    \\    bool hit = s.a > 0.25;
    \\    vec3 l = hit ? s.rgb : irr(rayDir);
    \\    float back = hit && s.a < 0.75 ? 1.0 : 0.0;
    \\    float open = !hit && rayDir.y > 0.0 ? 1.0 : 0.0;
    \\    finalColor = vec4(dot(l, vec3(0.2126, 0.7152, 0.0722)), back, open, 1.0);
    \\}
;

const vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\uniform float extent;
    \\out vec3 worldPos;
    \\out vec3 worldNormal;
    \\void main() {
    \\    worldPos = vertexPosition;
    \\    worldNormal = vertexNormal;
    \\    gl_Position = vec4(vertexPosition.x / extent, vertexPosition.z / extent, clamp(-vertexPosition.y / 400.0, -1.0, 1.0), 1.0);
    \\}
;

const fs =
    \\#version 330
    \\in vec3 worldPos;
    \\in vec3 worldNormal;
    \\uniform highp sampler2DShadow shadowMap;
    \\uniform mat4 lightVP;
    \\uniform vec3 lightDir;
    \\uniform float texel;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 n = normalize(worldNormal);
    \\    if (n.y < 0.0) n = -n;
    \\    float ndl = max(dot(n, lightDir), 0.0);
    \\    vec4 lp = lightVP * vec4(worldPos + n * 0.2 + lightDir * 0.3, 1.0);
    \\    vec3 sp = lp.xyz / lp.w * 0.5 + 0.5;
    \\    float ref = sp.z - 0.0006;
    \\    float o = texel * 1.2;
    \\    float lit = texture(shadowMap, vec3(sp.xy + vec2(-0.4, -1.2) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(1.2, -0.4) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(0.4, 1.2) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(-1.2, 0.4) * o, ref));
    \\    if (sp.x < 0.0 || sp.y < 0.0 || sp.x > 1.0 || sp.y > 1.0) lit = 4.0;
    \\    finalColor = vec4(lit * 0.25 * ndl, ndl, 0.0, 1.0);
    \\}
;

extern fn glDepthFunc(func: c_uint) callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, v: c_int) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;
extern fn glPixelStorei(name: c_uint, v: c_int) callconv(.c) void;
const glTexImage3D = @import("glproc.zig").texImage3D;

var vol_tex: c_uint = 0;
var base_tex: c_uint = 0;
var blank_vol: c_uint = 0;
var blank_base: c_uint = 0;

pub var probe_count: usize = 0;
pub var off = false;
var probe_at: [max_probes]Vec3 = undefined;
var probe_tex: [max_probes]rl.Texture2D = undefined;
var probe_map: ?shared.terrain.Map = null;

fn disabled() bool {
    return @import("walkcam.zig").setting("DF_NOBAKE", "debug.df.nobake") != null;
}

fn mapName() []const u8 {
    return @tagName(shared.terrain.current);
}

fn trackPath(buf: []u8, suffix: []const u8) [:0]const u8 {
    var sub: [128]u8 = undefined;
    const name = std.fmt.bufPrint(&sub, "tracks/{s}{s}", .{ mapName(), suffix }) catch return "";

    return assets.file(buf, name);
}

pub fn ground(r: *gfx.Renderer, strength: f32, ctx: anytype, comptime drawStatics: anytype) bool {
    const n = models.ground_n;

    off = disabled();

    if (off or n == 0 or models.ground_pixels.len < n * n * 4) return false;

    const gpa = std.heap.page_allocator;
    const vis = gpa.alloc(f32, n * n) catch return false;

    defer gpa.free(vis);

    dropVolume();

    if (std.c.getenv("DF_LIGHTBAKE")) |dir| {
        bake(r, vis, n, ctx, drawStatics, std.mem.sliceTo(dir, 0));
        save(std.mem.sliceTo(dir, 0), vis, n);
    } else if (!load(vis, n)) {
        return false;
    } else {
        loadVolume();
    }

    apply(r, vis, n, strength);

    return true;
}

fn volSize() usize {
    const want: usize = @intFromFloat(@ceil(models.ground_extent * 2 / vol_spacing));

    const cap: usize = if (shared.terrain.current == .desert_race) 288 else vol_cap;

    return @min(cap, want + want % 2);
}

fn bakeBase(n: usize, out: []f32) void {
    const e = models.ground_extent;
    const s: f32 = @floatFromInt(n);

    for (0..n) |row| {
        for (0..n) |col| {
            const x = (@as(f32, @floatFromInt(col)) + 0.5) / s * 2 * e - e;
            const z = (@as(f32, @floatFromInt(row)) + 0.5) / s * 2 * e - e;

            out[row * n + col] = shared.terrain.height(x, z);
        }
    }
}

extern fn glReadPixels(x: c_int, y: c_int, w: c_int, h: c_int, format: c_uint, kind: c_uint, data: ?*anyopaque) callconv(.c) void;
extern fn glFrontFace(mode: c_uint) callconv(.c) void;
extern fn glClearColor(r: f32, g: f32, b: f32, a: f32) callconv(.c) void;
extern fn glClear(mask: c_uint) callconv(.c) void;
extern fn glDepthMask(on: u8) callconv(.c) void;

const sun_unit: c_int = 12;
const sheet_unit: c_int = 13;
const scene_unit: c_int = 12;
const height_unit: c_int = 13;

const Shade = struct {
    sh: rl.Shader,
    sun_map: c_int,
    sun_vp: c_int,
    sun_dir: c_int,
    sun_lin: c_int,
    ray: c_int,
    sheet: c_int,
    look: c_int,
    irr: c_int,

    fn load(sh: rl.Shader) Shade {
        return .{
            .sh = sh,
            .sun_map = rl.GetShaderLocation(sh, "sunMap"),
            .sun_vp = rl.GetShaderLocation(sh, "sunVP"),
            .sun_dir = rl.GetShaderLocation(sh, "sunDir"),
            .sun_lin = rl.GetShaderLocation(sh, "sunLin"),
            .ray = rl.GetShaderLocation(sh, "rayDir"),
            .sheet = rl.GetShaderLocation(sh, "sheet"),
            .look = rl.GetShaderLocation(sh, "look"),
            .irr = rl.GetShaderLocation(sh, "irrSH"),
        };
    }

    fn set(s: Shade, light: *const Light, ray: Vec3, eps: f32) void {
        const su = sun_unit;
        const hu = sheet_unit;
        const d = [3]f32{ ray.x, ray.y, ray.z };
        const look = [2]f32{ @floatFromInt(gi_res), eps };

        rl.SetShaderValue(s.sh, s.sun_map, &su, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(s.sh, s.sheet, &hu, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValueMatrix(s.sh, s.sun_vp, light.vp);
        rl.SetShaderValue(s.sh, s.sun_dir, &light.dir, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(s.sh, s.sun_lin, &light.lin, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(s.sh, s.ray, &d, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(s.sh, s.look, &look, rl.SHADER_UNIFORM_VEC2);
        rl.SetShaderValueV(s.sh, s.irr, &light.irr, rl.SHADER_UNIFORM_VEC3, 9);
    }
};

const Light = struct {
    vp: rl.Matrix,
    dir: [3]f32,
    lin: [3]f32,
    irr: [9][3]f32,
    map: c_uint,
};

const View = struct {
    view: rl.Matrix,
    proj: rl.Matrix,
    vp: rl.Matrix,
    eps: f32,
};

fn asRl(m: anytype) rl.Matrix {
    return std.mem.bytesToValue(rl.Matrix, &std.mem.toBytes(m));
}

fn asGl(m: rl.Matrix) rlgl.Matrix {
    return std.mem.bytesToValue(rlgl.Matrix, &std.mem.toBytes(m));
}

fn fib(i: usize) Vec3 {
    const f: f32 = @floatFromInt(i);
    const y = 1 - 2 * (f + 0.5) / @as(f32, gi_dirs);
    const ring = @sqrt(@max(1 - y * y, 0));
    const phi = f * 2.39996323;

    return .{ .x = ring * @cos(phi), .y = y, .z = ring * @sin(phi) };
}

const GiBake = struct {
    n: usize,
    lo: f32,
    hi: f32,
    base: rl.Texture2D,
    grid: rl.Mesh,
    sheet_mat: rl.Material,
    solid_mat: rl.Material,
    land_mat: rl.Material,
    solid: Shade,
    inst: Shade,
    land: Shade,
    gather: rl.Shader,
    lift_loc: c_int,
    sheet: [2]c_uint,
    scene_fbo: c_uint,
    scene_tex: c_uint,
    scene_depth: c_uint,
    out_fbo: c_uint,
    out_tex: c_uint,
    acc: []f32,
    px: []f32,

    fn init() ?GiBake {
        const gpa = std.heap.page_allocator;
        const n = volSize();

        if (n < 4 or models.ground_map == null) return null;

        const heights = gpa.alloc(f32, n * n) catch return null;

        defer gpa.free(heights);

        bakeBase(n, heights);

        var lo: f32 = std.math.floatMax(f32);
        var hi: f32 = -std.math.floatMax(f32);

        for (heights) |h| {
            lo = @min(lo, h);
            hi = @max(hi, h);
        }

        const verts = gpa.alloc(f32, (n - 1) * (n - 1) * 18) catch return null;

        defer gpa.free(verts);

        const acc = gpa.alloc(f32, n * n * vol_layers * 6) catch return null;
        const px = gpa.alloc(f32, n * n * 4) catch {
            gpa.free(acc);

            return null;
        };
        @memset(acc, 0);

        const base = rl.LoadTextureFromImage(.{ .data = heights.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R32 });

        rl.SetTextureFilter(base, rl.TEXTURE_FILTER_POINT);

        const e = models.ground_extent;
        const s: f32 = @floatFromInt(n);
        var k: usize = 0;

        for (0..n - 1) |row| {
            for (0..n - 1) |col| {
                const quad = [6][2]usize{ .{ col, row }, .{ col, row + 1 }, .{ col + 1, row }, .{ col + 1, row }, .{ col, row + 1 }, .{ col + 1, row + 1 } };

                for (quad) |q| {
                    verts[k] = (@as(f32, @floatFromInt(q[0])) + 0.5) / s * 2 * e - e;
                    verts[k + 1] = heights[q[1] * n + q[0]];
                    verts[k + 2] = (@as(f32, @floatFromInt(q[1])) + 0.5) / s * 2 * e - e;
                    k += 3;
                }
            }
        }

        var grid = std.mem.zeroes(rl.Mesh);

        grid.vertexCount = @intCast((n - 1) * (n - 1) * 6);
        grid.triangleCount = @intCast((n - 1) * (n - 1) * 2);
        grid.vertices = verts.ptr;
        rl.UploadMesh(&grid, false);
        grid.vertices = null;

        const sheet_sh = gfx.shader(gi_sheet_vs, gi_sheet_fs);
        const solid_sh = gfx.shader(gi_vs, gi_solid_fs);
        var inst_sh = gfx.shader(gi_inst_vs, gi_inst_fs);
        const land_sh = gfx.shader(gi_vs, gi_land_fs);
        const gather = gfx.shader(gi_gather_vs, gi_gather_fs);

        inst_sh.locs[@intCast(rl.SHADER_LOC_VERTEX_INSTANCETRANSFORM)] = rl.GetShaderLocationAttrib(inst_sh, "instanceTransform");

        var sheet_mat = rl.LoadMaterialDefault();
        var solid_mat = rl.LoadMaterialDefault();
        var land_mat = rl.LoadMaterialDefault();

        sheet_mat.shader = sheet_sh;
        solid_mat.shader = solid_sh;
        land_mat.shader = land_sh;
        land_mat.maps[0].texture = models.ground_map.?;

        const extent = e;

        rl.SetShaderValue(land_sh, rl.GetShaderLocation(land_sh, "extent"), &extent, rl.SHADER_UNIFORM_FLOAT);

        const scene_fbo = rlgl.rlLoadFramebuffer();
        const scene_tex = rlgl.rlLoadTexture(null, gi_res, gi_res, rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16, 1);
        const scene_depth = rlgl.rlLoadTextureDepth(gi_res, gi_res, true);

        rlgl.rlFramebufferAttach(scene_fbo, scene_tex, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
        rlgl.rlFramebufferAttach(scene_fbo, scene_depth, rlgl.RL_ATTACHMENT_DEPTH, rlgl.RL_ATTACHMENT_RENDERBUFFER, 0);

        if (!rlgl.rlFramebufferComplete(scene_fbo)) std.log.err("gi scene target incomplete", .{});

        const out_fbo = rlgl.rlLoadFramebuffer();
        const out_tex = rlgl.rlLoadTexture(null, @intCast(n), @intCast(n), rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32, 1);

        rlgl.rlFramebufferAttach(out_fbo, out_tex, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);

        if (!rlgl.rlFramebufferComplete(out_fbo)) std.log.err("gi gather target incomplete", .{});

        rlgl.rlDisableFramebuffer();

        return .{
            .n = n,
            .lo = lo,
            .hi = hi,
            .base = base,
            .grid = grid,
            .sheet_mat = sheet_mat,
            .solid_mat = solid_mat,
            .land_mat = land_mat,
            .solid = Shade.load(solid_sh),
            .inst = Shade.load(inst_sh),
            .land = Shade.load(land_sh),
            .gather = gather,
            .lift_loc = rl.GetShaderLocation(sheet_sh, "lift"),
            .sheet = gfx.Renderer.depthTarget(gi_res),
            .scene_fbo = scene_fbo,
            .scene_tex = scene_tex,
            .scene_depth = scene_depth,
            .out_fbo = out_fbo,
            .out_tex = out_tex,
            .acc = acc,
            .px = px,
        };
    }

    fn deinit(g: *GiBake) void {
        const gpa = std.heap.page_allocator;

        rl.UnloadTexture(g.base);
        rl.UnloadMesh(g.grid);
        rl.UnloadMaterial(g.sheet_mat);
        rl.UnloadMaterial(g.solid_mat);
        g.land_mat.maps[0].texture = std.mem.zeroes(rl.Texture2D);
        rl.UnloadMaterial(g.land_mat);
        rl.UnloadShader(g.inst.sh);
        rl.UnloadShader(g.gather);
        gfx.Renderer.freeTarget(g.sheet);
        rlgl.rlUnloadFramebuffer(g.scene_fbo);
        rlgl.rlUnloadTexture(g.scene_tex);
        rlgl.rlUnloadFramebuffer(g.out_fbo);
        rlgl.rlUnloadTexture(g.out_tex);
        gpa.free(g.acc);
        gpa.free(g.px);
    }

    fn view(g: *const GiBake, u: Vec3) View {
        const e = models.ground_extent;
        const up: Vec3 = if (@abs(u.y) > 0.97) .{ .z = 1 } else .{ .y = 1 };
        const side = u.cross(up).normalize();
        const lift = side.cross(u);
        const mid = Vec3{ .y = (g.lo + g.hi) / 2 + 18 };
        const reach = @sqrt(2 * e * e + (g.hi - g.lo + 44) * (g.hi - g.lo + 44) / 4) + 30;
        const eye = mid.sub(u.scale(reach));
        var hw: f32 = 0;
        var hh: f32 = 0;
        var near: f32 = std.math.floatMax(f32);
        var far: f32 = 0;

        for (0..8) |k| {
            const p = Vec3{
                .x = if (k & 1 == 0) -e else e,
                .y = if (k & 2 == 0) g.lo - 2 else g.hi + 42,
                .z = if (k & 4 == 0) -e else e,
            };
            const d = p.sub(mid);

            hw = @max(hw, @abs(d.dot(side)));
            hh = @max(hh, @abs(d.dot(lift)));
            near = @min(near, p.sub(eye).dot(u));
            far = @max(far, p.sub(eye).dot(u));
        }

        const v = rm.MatrixLookAt(.{ .x = eye.x, .y = eye.y, .z = eye.z }, .{ .x = mid.x, .y = mid.y, .z = mid.z }, .{ .x = lift.x, .y = lift.y, .z = lift.z });
        const z0 = @max(near - 4, 0.5);
        const z1 = far + 4;
        const p = rm.MatrixOrtho(-hw - 1, hw + 1, -hh - 1, hh + 1, z0, z1);

        return .{ .view = asRl(v), .proj = asRl(p), .vp = asRl(rm.MatrixMultiply(v, p)), .eps = 0.04 / (z1 - z0) };
    }

    fn matrices(v: View) void {
        rlgl.rlSetMatrixProjection(asGl(v.proj));
        rlgl.rlSetMatrixModelview(asGl(v.view));
    }

    fn pass(g: *GiBake, r: *gfx.Renderer, ctx: anytype, comptime drawStatics: anytype, light: *const Light, u: Vec3, v: View, layer: usize) void {
        const t = (@as(f32, @floatFromInt(layer)) + 0.5) / vol_layers;
        const lift = vol_height * t * t;
        const identity = @import("mesh.zig").identity;

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableFramebuffer(g.sheet[0]);
        rlgl.rlViewport(0, 0, gi_res, gi_res);
        glDepthMask(1);
        glClear(0x100);
        rlgl.rlEnableDepthTest();
        rlgl.rlDisableBackfaceCulling();
        matrices(v);
        rl.SetShaderValue(g.sheet_mat.shader, g.lift_loc, &lift, rl.SHADER_UNIFORM_FLOAT);
        rl.DrawMesh(g.grid, g.sheet_mat, identity);
        rlgl.rlDrawRenderBatchActive();

        rlgl.rlEnableFramebuffer(g.scene_fbo);
        rlgl.rlViewport(0, 0, gi_res, gi_res);
        glClearColor(0, 0, 0, 0);
        glClear(0x4100);
        rlgl.rlEnableDepthTest();
        rlgl.rlDisableColorBlend();
        rlgl.rlActiveTextureSlot(sun_unit);
        rlgl.rlEnableTexture(light.map);
        rlgl.rlActiveTextureSlot(sheet_unit);
        rlgl.rlEnableTexture(g.sheet[1]);
        rlgl.rlActiveTextureSlot(0);

        for ([_]Shade{ g.solid, g.inst, g.land }) |s| s.set(light, u, v.eps);

        matrices(v);
        rlgl.rlDisableBackfaceCulling();

        for (models.chunks) |c| {
            rl.DrawMesh(if (c.hi.triangleCount > 0) c.hi else c.lo, g.land_mat, identity);

            for (c.things[0..c.things_n]) |m| {
                if (m.triangleCount > 0) rl.DrawMesh(m, g.solid_mat, identity);
            }
        }

        rlgl.rlDrawRenderBatchActive();

        const chunks = models.chunks;
        const depth_shader = r.depth_material.shader;
        const depth_inst = r.depth_inst;
        const phase = r.phase;

        models.chunks = &.{};
        r.depth_material.shader = g.solid.sh;
        r.depth_inst = g.inst.sh;
        r.phase = .shadow;
        r.skip = false;

        for ([2]c_uint{ 0x0901, 0x0900 }) |front| {
            glFrontFace(front);
            matrices(v);
            drawStatics(r, ctx);
            rlgl.rlDrawRenderBatchActive();
        }

        glFrontFace(0x0901);
        models.chunks = chunks;
        r.depth_material.shader = depth_shader;
        r.depth_inst = depth_inst;
        r.phase = phase;

        rlgl.rlActiveTextureSlot(sun_unit);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(sheet_unit);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(0);

        const n: c_int = @intCast(g.n);
        const grid = [4]f32{ models.ground_extent, @floatFromInt(g.n), lift, @floatFromInt(gi_res) };
        const d = [3]f32{ u.x, u.y, u.z };
        const scu = scene_unit;
        const hgu = height_unit;
        const target: rl.RenderTexture2D = .{
            .id = g.out_fbo,
            .texture = .{ .id = g.out_tex, .width = n, .height = n, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32 },
            .depth = std.mem.zeroes(rl.Texture2D),
        };

        rl.BeginTextureMode(target);
        rlgl.rlDisableDepthTest();
        rl.BeginShaderMode(g.gather);
        rlgl.rlActiveTextureSlot(scene_unit);
        rlgl.rlEnableTexture(g.scene_tex);
        rlgl.rlActiveTextureSlot(height_unit);
        rlgl.rlEnableTexture(g.base.id);
        rlgl.rlActiveTextureSlot(0);
        rl.SetShaderValue(g.gather, rl.GetShaderLocation(g.gather, "scene"), &scu, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(g.gather, rl.GetShaderLocation(g.gather, "baseMap"), &hgu, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValueMatrix(g.gather, rl.GetShaderLocation(g.gather, "viewVP"), v.vp);
        rl.SetShaderValue(g.gather, rl.GetShaderLocation(g.gather, "grid"), &grid, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(g.gather, rl.GetShaderLocation(g.gather, "rayDir"), &d, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValueV(g.gather, rl.GetShaderLocation(g.gather, "irrSH"), &light.irr, rl.SHADER_UNIFORM_VEC3, 9);
        rl.DrawRectangle(0, 0, n, n, rl.WHITE);
        rlgl.rlDrawRenderBatchActive();
        glReadPixels(0, 0, n, n, 0x1908, 0x1406, g.px.ptr);
        rl.EndShaderMode();
        rlgl.rlActiveTextureSlot(scene_unit);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(height_unit);
        rlgl.rlDisableTexture();
        rlgl.rlActiveTextureSlot(0);
        rlgl.rlEnableColorBlend();
        rlgl.rlEnableDepthTest();
        rl.EndTextureMode();

        const plane = g.n * g.n;
        const acc = g.acc[layer * plane * 6 ..][0 .. plane * 6];

        for (0..plane) |k| {
            const l = g.px[k * 4];
            const a = acc[k * 6 ..][0..6];

            a[0] += l;
            a[1] += l * u.x;
            a[2] += l * u.y;
            a[3] += l * u.z;
            a[4] += g.px[k * 4 + 1];
            a[5] += g.px[k * 4 + 2];
        }
    }

    fn finish(g: *GiBake, dir: []const u8) void {
        const gpa = std.heap.page_allocator;
        const n = g.n;
        const plane = n * n;
        const total = plane * vol_layers;
        const dirs: f32 = gi_dirs;
        var up: f32 = 0;

        for (0..gi_dirs) |i| {
            if (fib(i).y > 0) up += 1;
        }

        const energy = gpa.alloc(f32, total * 6) catch return;

        defer gpa.free(energy);

        for (0..total) |k| {
            const a = g.acc[k * 6 ..][0..6];
            const s = a[0] / dirs;

            for (0..3) |c| {
                const v = 2 * a[1 + c] / dirs;

                energy[k * 6 + c * 2] = @max(s + v, 0.0001);
                energy[k * 6 + c * 2 + 1] = @max(s - v, 0.0001);
            }
        }

        var refs: [6]f32 = undefined;
        const sample = gpa.alloc(f32, plane) catch return;

        defer gpa.free(sample);

        var picked: usize = 0;
        var need: f32 = 0.97;

        while (picked < 64 and need > 0.5) : (need -= 0.05) {
            picked = 0;

            for (0..plane) |k| {
                const cell = plane + k;

                if (g.acc[cell * 6 + 5] / up >= need) picked += 1;
            }
        }

        need += 0.05;

        for (&refs, 0..) |*ref, axis| {
            var m: usize = 0;

            for (0..plane) |k| {
                const cell = plane + k;

                if (g.acc[cell * 6 + 5] / up < need) continue;

                sample[m] = energy[cell * 6 + axis];
                m += 1;
            }

            if (m == 0) {
                ref.* = 1;
                continue;
            }

            std.mem.sort(f32, sample[0..m], {}, std.sort.asc(f32));
            ref.* = sample[m / 2];
        }

        std.log.err("gi ref {d} open cells at {d:.2}: {d:.3} {d:.3} {d:.3} {d:.3} {d:.3} {d:.3}", .{ picked, need, refs[0], refs[1], refs[2], refs[3], refs[4], refs[5] });

        const out = gpa.alloc(f32, total * 4) catch return;

        defer gpa.free(out);

        const filled = gpa.alloc(bool, total) catch return;

        defer gpa.free(filled);

        var hist: [8]usize = @splat(0);

        for (0..total) |k| {
            var m: [6]f32 = undefined;

            for (&m, 0..) |*v, axis| v.* = std.math.clamp(energy[k * 6 + axis] / refs[axis], 0, gi_cap);

            out[k * 4] = (m[0] + m[1] + m[2] + m[3] + m[4] + m[5]) / 6;
            out[k * 4 + 1] = (m[0] - m[1]) / 2;
            out[k * 4 + 2] = (m[2] - m[3]) / 2;
            out[k * 4 + 3] = (m[4] - m[5]) / 2;

            if (shared.terrain.current == .japan) {
                const reach = out[k * 4] * 0.72;

                for (out[k * 4 + 1 ..][0..3]) |*v| v.* = std.math.clamp(v.*, -reach, reach);
            }

            filled[k] = g.acc[k * 6 + 4] / dirs < 0.45;

            if (filled[k] and k < plane * 2) hist[@min(7, @as(usize, @intFromFloat(out[k * 4] * 4)))] += 1;
        }

        std.log.err("gi m0 histogram (low layers, quarter steps): {any}", .{hist});

        dilate(out, filled, n);

        const rgba = gpa.alloc(u8, total * 4) catch return;

        defer gpa.free(rgba);

        for (0..total) |k| {
            rgba[k * 4] = toByte(out[k * 4] / 2);

            for (1..4) |c| rgba[k * 4 + c] = toByte(out[k * 4 + c] / 3 + 0.5);
        }

        var buf: [1024]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.sky.png", .{ dir, mapName() }, 0) catch return;

        _ = rl.ExportImage(.{ .data = rgba.ptr, .width = @intCast(n), .height = @intCast(n * vol_layers), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 }, path.ptr);
        upload(rgba, n);
    }
};

fn giBake(r: *gfx.Renderer, ctx: anytype, comptime drawStatics: anytype, dir_out: []const u8, sun: Vec3) void {
    var g = GiBake.init() orelse return;

    defer g.deinit();

    r.sun_dir = sun;
    r.beginStatic(.{}, models.ground_extent * 2);
    drawStatics(r, ctx);
    r.endShadow();

    const look1 = gfx.light_look[1];
    const pbr = r.pbrLook(look1);
    var light: Light = .{
        .vp = r.light_vp,
        .dir = .{ sun.x, sun.y, sun.z },
        .lin = undefined,
        .irr = r.irradiance(pbr, look1),
        .map = r.static_depth,
    };

    for (&light.lin, r.sun_light) |*l, c| l.* = std.math.pow(f32, @max(c * look1, 0), 2.2) * pbr[0];

    const started = rl.GetTime();

    for (0..gi_dirs) |i| {
        const u = fib(i);
        const v = g.view(u);

        for (0..vol_layers) |layer| g.pass(r, ctx, drawStatics, &light, u, v, layer);

        assets.pace();
    }

    rlgl.rlDisableFramebuffer();
    rlgl.rlViewport(0, 0, rl.GetRenderWidth(), rl.GetRenderHeight());
    rlgl.rlEnableBackfaceCulling();
    std.log.err("gi bake {d} directions in {d:.0} ms", .{ gi_dirs, (rl.GetTime() - started) * 1000 });
    g.finish(dir_out);
}

fn toByte(v: f32) u8 {
    return @intFromFloat(@round(std.math.clamp(v, 0, 1) * 255));
}

fn dilate(out: []f32, filled: []bool, n: usize) void {
    const gpa = std.heap.page_allocator;
    const next = gpa.alloc(bool, filled.len) catch return;

    defer gpa.free(next);

    for (0..12) |_| {
        @memcpy(next, filled);

        var grew = false;

        for (0..vol_layers) |layer| {
            for (0..n) |row| {
                for (0..n) |col| {
                    const k = (layer * n + row) * n + col;

                    if (filled[k]) continue;

                    var sum = [4]f32{ 0, 0, 0, 0 };
                    var count: f32 = 0;
                    const around = [4][2]i32{ .{ -1, 0 }, .{ 1, 0 }, .{ 0, -1 }, .{ 0, 1 } };

                    for (around) |o| {
                        const c = @as(i32, @intCast(col)) + o[0];
                        const rr = @as(i32, @intCast(row)) + o[1];

                        if (c < 0 or rr < 0 or c >= n or rr >= n) continue;

                        const j = (layer * n + @as(usize, @intCast(rr))) * n + @as(usize, @intCast(c));

                        if (!filled[j]) continue;

                        for (0..4) |q| sum[q] += out[j * 4 + q];

                        count += 1;
                    }

                    if (count == 0) continue;

                    for (0..4) |q| out[k * 4 + q] = sum[q] / count;

                    next[k] = true;
                    grew = true;
                }
            }
        }

        @memcpy(filled, next);

        if (!grew) break;
    }

    var layer: usize = vol_layers;

    while (layer > 0) {
        layer -= 1;

        for (0..n * n) |i| {
            const k = layer * n * n + i;

            if (filled[k]) continue;

            if (layer + 1 < vol_layers) {
                @memcpy(out[k * 4 .. k * 4 + 4], out[(k + n * n) * 4 .. (k + n * n) * 4 + 4]);
            } else {
                @memcpy(out[k * 4 .. k * 4 + 4], &[4]f32{ 1, 0, 0, 0 });
            }

            filled[k] = true;
        }
    }
}

fn upload(rgba: []const u8, n: usize) void {
    const gpa = std.heap.page_allocator;
    const heights = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(heights);

    bakeBase(n, heights);

    const half = gpa.alloc(f16, n * n) catch return;

    defer gpa.free(half);

    for (half, heights) |*o, v| o.* = @floatCast(v);

    dropVolume();
    glPixelStorei(0x0CF5, 1);
    glGenTextures(1, &vol_tex);
    glBindTexture(gl_texture_3d, vol_tex);
    glTexImage3D(gl_texture_3d, 0, 0x8058, @intCast(n), @intCast(n), vol_layers, 0, 0x1908, 0x1401, rgba.ptr);
    clampLinear(gl_texture_3d);
    glBindTexture(gl_texture_3d, 0);
    glGenTextures(1, &base_tex);
    glBindTexture(gl_texture_2d, base_tex);
    glTexImage2D(gl_texture_2d, 0, 0x822D, @intCast(n), @intCast(n), 0, 0x1903, 0x140B, half.ptr);
    clampLinear(gl_texture_2d);
    glBindTexture(gl_texture_2d, 0);
    glPixelStorei(0x0CF5, 4);
}

fn clampLinear(target: c_uint) void {
    glTexParameteri(target, 0x2801, 0x2601);
    glTexParameteri(target, 0x2800, 0x2601);
    glTexParameteri(target, 0x2802, 0x812F);
    glTexParameteri(target, 0x2803, 0x812F);

    if (target == gl_texture_3d) glTexParameteri(target, 0x8072, 0x812F);
}

fn loadVolume() void {
    var buf: [1024]u8 = undefined;
    const path = trackPath(&buf, ".sky.png");

    if (path.len == 0 or !assets.exists(path)) return;

    var img = rl.LoadImage(path.ptr);

    if (img.data == null) return;

    defer rl.UnloadImage(img);

    if (img.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) rl.ImageFormat(&img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    const n: usize = @intCast(img.width);

    if (n == 0 or @as(usize, @intCast(img.height)) != n * vol_layers) return;

    const px: [*]u8 = @ptrCast(img.data.?);
    const texels = px[0 .. n * n * vol_layers * 4];

    if (legacy(texels)) relink(texels);

    upload(texels, n);
}

fn legacy(texels: []const u8) bool {
    var k: usize = 0;

    while (k < texels.len) : (k += 4) {
        if (texels[k] > 200) return true;
    }

    return false;
}

fn oldVis(t: []const u8, axis: usize, sign: f32) f32 {
    const r = @as(f32, @floatFromInt(t[0])) / 255;
    const d = @as(f32, @floatFromInt(t[1 + axis])) / 255 - 0.5;
    const u = 1 - std.math.clamp(r + 2 * sign * d, 0, 1);

    return 1 - u * u;
}

fn relink(texels: []u8) void {
    var k: usize = 0;

    while (k < texels.len) : (k += 4) {
        const t = texels[k .. k + 4];
        var m: [6]f32 = undefined;

        for (0..3) |axis| {
            m[axis * 2] = oldVis(t, axis, 1);
            m[axis * 2 + 1] = oldVis(t, axis, -1);
        }

        const m0 = (m[0] + m[1] + m[2] + m[3] + m[4] + m[5]) / 6;

        t[0] = toByte(m0 / 2);

        for (0..3) |axis| t[1 + axis] = toByte((m[axis * 2] - m[axis * 2 + 1]) / 6 + 0.5);
    }
}

fn dropVolume() void {
    if (vol_tex != 0) glDeleteTextures(1, &vol_tex);
    if (base_tex != 0) glDeleteTextures(1, &base_tex);

    vol_tex = 0;
    base_tex = 0;
}

fn blanks() void {
    if (blank_vol != 0) return;

    const open = [4]u8{ 128, 128, 128, 128 };
    const flat = [1]f16{0};

    glPixelStorei(0x0CF5, 1);
    glGenTextures(1, &blank_vol);
    glBindTexture(gl_texture_3d, blank_vol);
    glTexImage3D(gl_texture_3d, 0, 0x8058, 1, 1, 1, 0, 0x1908, 0x1401, &open);
    clampLinear(gl_texture_3d);
    glBindTexture(gl_texture_3d, 0);
    glGenTextures(1, &blank_base);
    glBindTexture(gl_texture_2d, blank_base);
    glTexImage2D(gl_texture_2d, 0, 0x822D, 1, 1, 0, 0x1903, 0x140B, &flat);
    clampLinear(gl_texture_2d);
    glBindTexture(gl_texture_2d, 0);
    glPixelStorei(0x0CF5, 4);
}

pub fn attach(sh: rl.Shader) void {
    if (sh.id == 0) return;

    var look = sky_look;

    if (std.c.getenv("DF_SKYK")) |spec| {
        var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

        for (&look) |*l| l.* = std.fmt.parseFloat(f32, it.next() orelse break) catch l.*;
    }

    const vol_unit = vol_slot;
    const base_unit = base_slot;

    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "skyVol"), &vol_unit, rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "skyBase"), &base_unit, rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "skyLook"), &look, rl.SHADER_UNIFORM_VEC4);
}

pub fn bind() void {
    blanks();

    const live = !off and vol_tex != 0;

    rlgl.rlActiveTextureSlot(vol_slot);
    glBindTexture(gl_texture_3d, if (live) vol_tex else blank_vol);
    rlgl.rlActiveTextureSlot(base_slot);
    glBindTexture(gl_texture_2d, if (live) base_tex else blank_base);
    rlgl.rlActiveTextureSlot(0);
}

fn spiral(i: usize) Vec3 {
    const f: f32 = @floatFromInt(i);
    const y = 1 - (f + 0.5) / directions * (1 - lowest);
    const ring = @sqrt(1 - y * y);
    const phi = f * 2.39996323;

    return .{ .x = ring * @cos(phi), .y = y, .z = ring * @sin(phi) };
}

fn bake(r: *gfx.Renderer, vis: []f32, n: usize, ctx: anytype, comptime drawStatics: anytype, dir_out: []const u8) void {
    const gpa = std.heap.page_allocator;
    const open = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(open);

    const total = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(total);

    @memset(open, 0);
    @memset(total, 0);

    const extent = models.ground_extent;
    const sh = gfx.shader(vs, fs);
    const rt = rl.LoadRenderTexture(@intCast(n), @intCast(n));

    defer rl.UnloadRenderTexture(rt);

    var material = rl.LoadMaterialDefault();

    material.shader = sh;

    defer rl.UnloadMaterial(material);

    const locs = .{
        .extent = rl.GetShaderLocation(sh, "extent"),
        .map = rl.GetShaderLocation(sh, "shadowMap"),
        .vp = rl.GetShaderLocation(sh, "lightVP"),
        .dir = rl.GetShaderLocation(sh, "lightDir"),
        .texel = rl.GetShaderLocation(sh, "texel"),
    };
    const sun = r.sun_dir;
    const had_static = r.static_shadow;
    const had_vp = r.light_vp;
    const had_texel = r.static_texel;
    const had_metres = r.static_metres;
    const had_range = r.static_range;
    const own = gfx.Renderer.depthTarget(depth_res);
    const kept = r.swapStatic(own);
    const had_size = r.static_size;
    const had_reach = propart.Props.shadow_reach;
    const had_bush = propart.Props.shadow_bush;

    r.static_size = depth_res;
    propart.Props.shadow_reach = extent * 3;
    propart.Props.shadow_bush = extent * 3;

    defer {
        r.static_size = had_size;
        _ = r.swapStatic(kept);
        gfx.Renderer.freeTarget(own);
        r.static_texel = had_texel;
        r.static_metres = had_metres;
        r.static_range = had_range;
        r.sun_dir = sun;
        r.static_shadow = had_static;
        r.light_vp = had_vp;
        propart.Props.shadow_reach = had_reach;
        propart.Props.shadow_bush = had_bush;
    }

    for (0..directions) |i| {
        const dir = spiral(i);

        r.sun_dir = dir;
        r.beginStatic(.{}, extent * 2);
        drawStatics(r, ctx);
        r.endShadow();
        receive(r, rt, material, locs, extent, dir);

        var img = rl.LoadImageFromTexture(rt.texture);

        defer rl.UnloadImage(img);

        if (img.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) rl.ImageFormat(&img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

        const px: [*]const u8 = @ptrCast(img.data orelse continue);

        for (0..n * n) |k| {
            open[k] += @floatFromInt(px[k * 4]);
            total[k] += @floatFromInt(px[k * 4 + 1]);
        }

        assets.pace();
    }

    if (std.c.getenv("DF_NOGI") == null) giBake(r, ctx, drawStatics, dir_out, sun);

    for (vis, open, total) |*v, o, t| v.* = if (t < 1) 1 else @min(o / t, 1);

    soften(vis, n);
}

fn receive(r: *gfx.Renderer, rt: rl.RenderTexture2D, material: rl.Material, locs: anytype, extent: f32, dir: Vec3) void {
    const sh = material.shader;
    const d = [3]f32{ dir.x, dir.y, dir.z };
    const unit: c_int = 10;

    rl.BeginTextureMode(rt);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
    rlgl.rlEnableDepthTest();
    rlgl.rlEnableDepthMask();
    glDepthFunc(0x0201);
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlDisableColorBlend();
    rlgl.rlEnableShader(sh.id);
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlEnableTexture(r.static_depth);
    rlgl.rlSetUniform(locs.map, &unit, rl.SHADER_UNIFORM_INT, 1);
    rl.SetShaderValue(sh, locs.extent, &extent, rl.SHADER_UNIFORM_FLOAT);
    rl.SetShaderValueMatrix(sh, locs.vp, r.light_vp);
    rl.SetShaderValue(sh, locs.dir, &d, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(sh, locs.texel, &r.static_texel, rl.SHADER_UNIFORM_FLOAT);

    const identity = @import("mesh.zig").identity;

    for (models.chunks) |c| {
        rl.DrawMesh(if (c.hi.triangleCount > 0) c.hi else c.lo, material, identity);

        for (c.things[0..c.things_n]) |m| {
            if (m.triangleCount > 0) rl.DrawMesh(m, material, identity);
        }
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlDisableTexture();
    rlgl.rlActiveTextureSlot(0);
    glDepthFunc(0x0203);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableColorBlend();
    rl.EndTextureMode();
}

fn soften(v: []f32, n: usize) void {
    const gpa = std.heap.page_allocator;
    const tmp = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(tmp);

    const w = [3]f32{ 0.25, 0.5, 0.25 };

    for (0..n) |row| {
        for (0..n) |col| {
            var sum: f32 = 0;

            for (0..3) |k| sum += v[row * n + @min(n - 1, (col + k) -| 1)] * w[k];

            tmp[row * n + col] = sum;
        }
    }

    for (0..n) |row| {
        for (0..n) |col| {
            var sum: f32 = 0;

            for (0..3) |k| sum += tmp[@min(n - 1, (row + k) -| 1) * n + col] * w[k];

            v[row * n + col] = sum;
        }
    }
}

fn save(dir: []const u8, vis: []const f32, n: usize) void {
    const gpa = std.heap.page_allocator;
    const grey = gpa.alloc(u8, n * n) catch return;

    defer gpa.free(grey);

    for (grey, vis) |*g, v| g.* = @intFromFloat(@round(std.math.clamp(v, 0, 1) * 255));

    var buf: [1024]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.ao.png", .{ dir, mapName() }, 0) catch return;

    _ = rl.ExportImage(.{ .data = grey.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE }, path.ptr);
}

fn load(vis: []f32, n: usize) bool {
    var buf: [1024]u8 = undefined;
    const path = trackPath(&buf, ".ao.png");

    if (path.len == 0 or !assets.exists(path)) return false;

    var img = rl.LoadImage(path.ptr);

    if (img.data == null) return false;

    defer rl.UnloadImage(img);

    if (img.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) rl.ImageFormat(&img, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE);

    const w: usize = @intCast(img.width);
    const h: usize = @intCast(img.height);
    const px: [*]const u8 = @ptrCast(img.data.?);

    for (0..n) |row| {
        const fy = (@as(f32, @floatFromInt(row)) + 0.5) * @as(f32, @floatFromInt(h)) / @as(f32, @floatFromInt(n)) - 0.5;
        const y0: usize = @intFromFloat(std.math.clamp(@floor(fy), 0, @as(f32, @floatFromInt(h - 1))));
        const y1 = @min(h - 1, y0 + 1);
        const ty = std.math.clamp(fy - @as(f32, @floatFromInt(y0)), 0, 1);

        for (0..n) |col| {
            const fx = (@as(f32, @floatFromInt(col)) + 0.5) * @as(f32, @floatFromInt(w)) / @as(f32, @floatFromInt(n)) - 0.5;
            const x0: usize = @intFromFloat(std.math.clamp(@floor(fx), 0, @as(f32, @floatFromInt(w - 1))));
            const x1 = @min(w - 1, x0 + 1);
            const tx = std.math.clamp(fx - @as(f32, @floatFromInt(x0)), 0, 1);
            const a = std.math.lerp(@as(f32, @floatFromInt(px[y0 * w + x0])), @as(f32, @floatFromInt(px[y0 * w + x1])), tx);
            const b = std.math.lerp(@as(f32, @floatFromInt(px[y1 * w + x0])), @as(f32, @floatFromInt(px[y1 * w + x1])), tx);

            vis[row * n + col] = std.math.lerp(a, b, ty) / 255;
        }
    }

    return true;
}

fn apply(r: *gfx.Renderer, vis: []const f32, n: usize, strength: f32) void {
    const gpa = std.heap.page_allocator;
    const out = gpa.alloc(u8, n * n * 4) catch return;

    defer gpa.free(out);

    var look = ao_look;

    if (std.c.getenv("DF_AOK")) |spec| {
        var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

        for (&look) |*l| l.* = std.fmt.parseFloat(f32, it.next() orelse break) catch l.*;
    }

    for (0..n * n) |i| {
        const open = 1 - (1 - vis[i]) * (1 - vis[i]);
        const v = std.math.pow(f32, std.math.clamp((open - look[1]) / (look[2] - look[1]), 0, 1), look[0]);
        const ao = 1 - (1 - v) * @min(strength * 1.3, 1);
        const shore = models.ground_pixels[i * 4 + 3];

        @memcpy(out[i * 4 .. i * 4 + 3], models.ground_pixels[i * 4 .. i * 4 + 3]);
        out[i * 4 + 3] = if (shore < land_top) @intFromFloat(@round(ao * (land_top - 1))) else shore;
    }

    const tex = mips.upload(.{ .data = out.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });

    if (tex.id == 0) return;

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);

    if (models.ground_map) |old| rl.UnloadTexture(old);

    models.ground_map = tex;
    r.setGroundAo(tex);
}

pub fn loadProbes() void {
    if (probe_map == shared.terrain.current) return;

    unloadProbes();
    probe_map = shared.terrain.current;

    off = disabled();

    if (off or @import("walkcam.zig").setting("DF_NOPROBE", "debug.df.noprobe") != null) return;

    var buf: [1024]u8 = undefined;
    const list = trackPath(&buf, ".probes");

    if (list.len == 0 or !assets.exists(list)) return;

    var size: c_int = 0;
    const raw = rl.LoadFileData(list.ptr, &size) orelse return;

    defer rl.UnloadFileData(raw);

    var lines = std.mem.tokenizeAny(u8, raw[0..@intCast(size)], "\r\n");

    while (lines.next()) |line| {
        if (probe_count >= max_probes) break;

        var it = std.mem.tokenizeAny(u8, line, " ,");
        var v: [3]f32 = undefined;

        for (&v) |*c| c.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

        var pbuf: [1024]u8 = undefined;
        var suffix: [32]u8 = undefined;
        const sfx = std.fmt.bufPrint(&suffix, ".probe{d}.jpg", .{probe_count}) catch break;
        const path = trackPath(&pbuf, sfx);

        if (!assets.exists(path)) break;

        const tex = mips.load(path.ptr);

        if (tex.id == 0) break;

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
        probe_at[probe_count] = .{ .x = v[0], .y = v[1], .z = v[2] };
        probe_tex[probe_count] = tex;
        probe_count += 1;
    }
}

pub fn unloadProbes() void {
    for (probe_tex[0..probe_count]) |t| rl.UnloadTexture(t);

    probe_count = 0;
    probe_map = null;
}

pub fn probeFor(eye: Vec3) c_uint {
    if (probe_count == 0) return 0;

    var best: usize = 0;
    var gap: f32 = std.math.floatMax(f32);

    for (probe_at[0..probe_count], 0..) |p, i| {
        const d = p.sub(eye);
        const g = d.x * d.x + d.z * d.z + 4 * d.y * d.y;

        if (g < gap) {
            gap = g;
            best = i;
        }
    }

    return probe_tex[best].id;
}

const Face = struct { dir: Vec3, up: Vec3, name: []const u8 };

const faces = [6]Face{
    .{ .dir = .{ .x = 1 }, .up = .{ .y = 1 }, .name = "px" },
    .{ .dir = .{ .x = -1 }, .up = .{ .y = 1 }, .name = "nx" },
    .{ .dir = .{ .y = 1 }, .up = .{ .z = 1 }, .name = "py" },
    .{ .dir = .{ .y = -1 }, .up = .{ .z = 1 }, .name = "ny" },
    .{ .dir = .{ .z = 1 }, .up = .{ .y = 1 }, .name = "pz" },
    .{ .dir = .{ .z = -1 }, .up = .{ .y = 1 }, .name = "nz" },
};

fn probePoints(out: []Vec3) usize {
    const t = &shared.race.route.track;
    const want = @min(out.len, @as(usize, @intCast(if (std.c.getenv("DF_PROBES")) |s| std.fmt.parseInt(u8, std.mem.sliceTo(s, 0), 10) catch 8 else 8)));

    if (t.count > 8) {
        for (0..want) |i| {
            const s = t.at(i * t.count / want);

            out[i] = s.pos.add(.{ .y = 1.1 });
        }

        return want;
    }

    const play = if (shared.maps.current()) |d| d.play else 75;
    var k: usize = 0;

    for (0..3) |a| {
        for (0..3) |b| {
            if (k >= out.len) break;

            const x = (@as(f32, @floatFromInt(a)) - 1) * play * 0.5;
            const z = (@as(f32, @floatFromInt(b)) - 1) * play * 0.5;

            out[k] = .{ .x = x, .y = shared.terrain.height(x, z) + 2, .z = z };
            k += 1;
        }
    }

    return k;
}

pub fn bakeProbes(r: *gfx.Renderer, world: rl.Mesh, backdrop: rl.Mesh, scenery: *propart.Props, dir: []const u8) void {
    const set: models.Scenery = .{ .world = world, .backdrop = backdrop, .sky = backdrop };

    r.post = false;
    r.render_scale = 1;
    r.dyn_on = false;
    r.car_on = false;

    var points: [max_probes]Vec3 = undefined;
    const count = probePoints(&points);
    const rt = rl.LoadRenderTexture(face_res, face_res);

    defer rl.UnloadRenderTexture(rt);

    var list: [4096]u8 = undefined;
    var used: usize = 0;

    for (points[0..count], 0..) |p, i| {
        const line = std.fmt.bufPrint(list[used..], "{d:.2} {d:.2} {d:.2}\n", .{ p.x, p.y, p.z }) catch break;

        used += line.len;

        for (faces) |f| {
            const cam: rl.Camera3D = .{
                .position = .{ .x = p.x, .y = p.y, .z = p.z },
                .target = .{ .x = p.x + f.dir.x, .y = p.y + f.dir.y, .z = p.z + f.dir.z },
                .up = .{ .x = f.up.x, .y = f.up.y, .z = f.up.z },
                .fovy = 90,
                .projection = rl.CAMERA_PERSPECTIVE,
            };

            for (0..2) |_| {
                rl.BeginTextureMode(rt);
                rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });
                r.begin(cam, 0);
                render.panorama(r, set, scenery, .{ .eye = p, .forward = f.dir, .right = f.dir.cross(f.up).normalize(), .up = f.up, .muzzle = p });
                r.end();
                rl.EndTextureMode();
            }

            var img = rl.LoadImageFromTexture(rt.texture);

            defer rl.UnloadImage(img);

            rl.ImageFlipVertical(&img);

            var buf: [1024]u8 = undefined;
            const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}_p{d}_{s}.png", .{ dir, mapName(), i, f.name }, 0) catch continue;

            _ = rl.ExportImage(img, path.ptr);
        }
    }

    var buf: [1024]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.probes", .{ dir, mapName() }, 0) catch return;

    _ = rl.SaveFileData(path.ptr, &list, @intCast(used));
}
