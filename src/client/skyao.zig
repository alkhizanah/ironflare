const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const models = @import("models.zig");
const mips = @import("mips.zig");
const mesh = @import("mesh.zig");
const lightbake = @import("lightbake.zig");

const Vec3 = shared.math.Vec3;

const directions = 12;
const depth_res: c_int = 1024;
const lowest: f32 = 0.2;
const unit: c_int = 10;
const blur = 2;
const land_top = 44;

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
    \\    gl_Position = vec4(vertexPosition.x / extent, vertexPosition.z / extent, 0.0, 1.0);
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
    \\uniform float weight;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec3 n = normalize(worldNormal);
    \\    float ndl = max(dot(n, lightDir), 0.0);
    \\    vec4 lp = lightVP * vec4(worldPos + n * 0.15 + lightDir * 0.1, 1.0);
    \\    vec3 sp = lp.xyz / lp.w * 0.5 + 0.5;
    \\    float ref = sp.z - 0.0008;
    \\    float o = texel * 1.5;
    \\    float lit = texture(shadowMap, vec3(sp.xy + vec2(-0.4, -1.2) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(1.2, -0.4) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(0.4, 1.2) * o, ref));
    \\    lit += texture(shadowMap, vec3(sp.xy + vec2(-1.2, 0.4) * o, ref));
    \\    if (sp.x < 0.0 || sp.y < 0.0 || sp.x > 1.0 || sp.y > 1.0) lit = 4.0;
    \\    float w = ndl * weight;
    \\    finalColor = vec4(lit * 0.25 * w, 0.0, w, 1.0);
    \\}
;

pub fn bake(r: *gfx.Renderer, strength: f32, ctx: anytype, comptime drawStatics: anytype) void {
    const n = models.ground_n;

    if (n == 0 or models.chunks.len == 0) return;

    if (lightbake.ground(r, strength, ctx, drawStatics)) return;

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
        .weight = rl.GetShaderLocation(sh, "weight"),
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

    r.static_size = depth_res;
    r.coarse = true;

    defer {
        r.static_size = had_size;
        r.coarse = false;
        _ = r.swapStatic(kept);
        gfx.Renderer.freeTarget(own);
        r.static_texel = had_texel;
        r.static_metres = had_metres;
        r.static_range = had_range;
    }

    rl.BeginTextureMode(rt);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
    rl.EndTextureMode();

    for (0..directions) |i| {
        const dir = spiral(i);

        r.sun_dir = dir;
        r.beginStatic(.{}, extent * 2);
        drawStatics(r, ctx);
        r.endShadow();
        accumulate(r, rt, material, locs, extent, dir);
        assets.pace();
    }

    r.sun_dir = sun;
    r.static_shadow = had_static;
    r.light_vp = had_vp;

    var img = rl.LoadImageFromTexture(rt.texture);

    defer rl.UnloadImage(img);

    if (img.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) rl.ImageFormat(&img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    apply(r, img, n, strength);
}

fn spiral(i: usize) Vec3 {
    const f: f32 = @floatFromInt(i);
    const y = 1 - (f + 0.5) / directions * (1 - lowest);
    const ring = @sqrt(1 - y * y);
    const phi = f * 2.39996323;

    return .{ .x = ring * @cos(phi), .y = y, .z = ring * @sin(phi) };
}

fn accumulate(r: *gfx.Renderer, rt: rl.RenderTexture2D, material: rl.Material, locs: anytype, extent: f32, dir: Vec3) void {
    const sh = material.shader;
    const d = [3]f32{ dir.x, dir.y, dir.z };
    const weight: f32 = 1.0 / @as(f32, directions);
    const map_unit = unit;

    rl.BeginTextureMode(rt);
    rlgl.rlDisableDepthTest();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlEnableColorBlend();
    rl.BeginBlendMode(rl.BLEND_ADD_COLORS);
    rlgl.rlEnableShader(sh.id);
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlEnableTexture(r.static_depth);
    rlgl.rlSetUniform(locs.map, &map_unit, rl.SHADER_UNIFORM_INT, 1);
    rl.SetShaderValue(sh, locs.extent, &extent, rl.SHADER_UNIFORM_FLOAT);
    rl.SetShaderValueMatrix(sh, locs.vp, r.light_vp);
    rl.SetShaderValue(sh, locs.dir, &d, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(sh, locs.texel, &r.static_texel, rl.SHADER_UNIFORM_FLOAT);
    rl.SetShaderValue(sh, locs.weight, &weight, rl.SHADER_UNIFORM_FLOAT);

    for (models.chunks) |c| {
        rl.DrawMesh(if (c.hi.triangleCount > 0) c.hi else c.lo, material, mesh.identity);
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlDisableTexture();
    rlgl.rlActiveTextureSlot(0);
    rl.EndBlendMode();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthTest();
    rl.EndTextureMode();
}

fn apply(r: *gfx.Renderer, img: rl.Image, n: usize, strength: f32) void {
    const gpa = std.heap.page_allocator;
    const px: [*]const u8 = @ptrCast(img.data orelse return);
    const vis = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(vis);

    const tmp = gpa.alloc(f32, n * n) catch return;

    defer gpa.free(tmp);

    const out = gpa.alloc(u8, n * n * 4) catch return;

    defer gpa.free(out);

    for (0..n * n) |i| {
        const total: f32 = @floatFromInt(px[i * 4 + 2]);
        const open: f32 = @floatFromInt(px[i * 4]);

        vis[i] = if (total < 1) 1 else @min(open / total, 1);
    }

    smooth(vis, tmp, n);

    for (0..n * n) |i| {
        const ao = 1 - (1 - vis[i]) * strength;

        const shore = models.ground_pixels[i * 4 + 3];

        @memcpy(out[i * 4 .. i * 4 + 3], models.ground_pixels[i * 4 .. i * 4 + 3]);
        out[i * 4 + 3] = if (shore < land_top) @intFromFloat(@round(ao * (land_top - 1))) else shore;
    }

    if (std.c.getenv("DF_AODUMP")) |p| dump(p, out, n);

    const tex = mips.upload(.{ .data = out.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });

    if (tex.id == 0) return;

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);

    if (models.ground_map) |old| rl.UnloadTexture(old);

    models.ground_map = tex;
    r.setGroundAo(tex);
}

fn smooth(v: []f32, tmp: []f32, n: usize) void {
    for (0..n) |row| {
        for (0..n) |col| {
            var sum: f32 = 0;
            var count: f32 = 0;
            const lo = col -| blur;
            const hi = @min(n - 1, col + blur);

            for (lo..hi + 1) |c| {
                sum += v[row * n + c];
                count += 1;
            }

            tmp[row * n + col] = sum / count;
        }
    }

    for (0..n) |row| {
        for (0..n) |col| {
            var sum: f32 = 0;
            var count: f32 = 0;
            const lo = row -| blur;
            const hi = @min(n - 1, row + blur);

            for (lo..hi + 1) |r| {
                sum += tmp[r * n + col];
                count += 1;
            }

            v[row * n + col] = sum / count;
        }
    }
}

fn dump(path: [*:0]const u8, out: []const u8, n: usize) void {
    const gpa = std.heap.page_allocator;
    const grey = gpa.alloc(u8, n * n) catch return;

    defer gpa.free(grey);

    for (grey, 0..) |*g, i| g.* = @intCast(@min(@as(u32, out[i * 4 + 3]) * 255 / (land_top - 1), 255));

    _ = rl.ExportImage(.{ .data = grey.ptr, .width = @intCast(n), .height = @intCast(n), .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE }, path);
}
