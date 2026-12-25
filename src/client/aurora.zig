const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const rm = @import("raymath");
const assets = @import("assets.zig");
const boreal = @import("boreal.zig");
const gfx = @import("gfx.zig");
const look = @import("look.zig");

const head = "#version 330\n";
const one = 1;
const one_minus_source_color = 0x0301;
const add = 0x8006;
const points = 0;
const sized_points = 0x8642;

extern fn glDrawArrays(mode: c_uint, first: c_int, count: c_int) callconv(.c) void;
extern fn glEnable(cap: c_uint) callconv(.c) void;
extern fn glDisable(cap: c_uint) callconv(.c) void;

const tones = [5][3]f32{
    .{ 0.25, 1, 0.33 },
    .{ 0.04, 0.92, 0.7 },
    .{ 0.48, 0.28, 0.88 },
    .{ 0.72, 0.16, 0.66 },
    .{ 1, 0.1, 0.5 },
};

fn palette(rich: f32) [5][3]f32 {
    var out = tones;

    for (&out) |*tone| {
        const grey = 0.2126 * tone[0] + 0.7152 * tone[1] + 0.0722 * tone[2];

        for (tone) |*channel| channel.* = grey + (channel.* - grey) * rich;
    }

    return out;
}

const Layer = struct {
    mesh: rl.Mesh,
    material: rl.Material,
    time: c_int,
    heading: c_int,
    tint: c_int,

    fn init(mesh: rl.Mesh, shader: rl.Shader) Layer {
        var material = rl.LoadMaterialDefault();

        material.shader = shader;

        return .{
            .mesh = mesh,
            .material = material,
            .time = rl.GetShaderLocation(shader, "time"),
            .heading = rl.GetShaderLocation(shader, "heading"),
            .tint = rl.GetShaderLocation(shader, "tint"),
        };
    }

    fn draw(l: *const Layer, at: rl.Matrix, time: f32, heading: [2]f32) void {
        const sh = l.material.shader;

        rl.SetShaderValue(sh, l.time, &time, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(sh, l.heading, &heading, rl.SHADER_UNIFORM_VEC2);

        if (l.tint >= 0) {
            const tint = palette(if (look.current().on) 1.5 else 1);

            rl.SetShaderValueV(sh, l.tint, &tint, rl.SHADER_UNIFORM_VEC3, tint.len);
        }

        if (l.mesh.indices != null) return rl.DrawMesh(l.mesh, l.material, at);

        const model = gfx.asMat(rm.Matrix, at);
        const view = gfx.asMat(rm.Matrix, rlgl.rlGetMatrixModelview());
        const projection = gfx.asMat(rm.Matrix, rlgl.rlGetMatrixProjection());

        rlgl.rlEnableShader(sh.id);
        rlgl.rlSetUniformMatrix(sh.locs[@intCast(rl.SHADER_LOC_MATRIX_MVP)], gfx.asMat(rlgl.Matrix, rm.MatrixMultiply(rm.MatrixMultiply(model, view), projection)));

        if (!assets.mobile) glEnable(sized_points);

        _ = rlgl.rlEnableVertexArray(l.mesh.vaoId);
        glDrawArrays(points, 0, l.mesh.vertexCount);
        rlgl.rlDisableVertexArray();

        if (!assets.mobile) glDisable(sized_points);

        rlgl.rlDisableShader();
    }

    fn release(l: *const Layer) void {
        rl.UnloadMesh(l.mesh);
        rl.UnloadMaterial(l.material);
    }
};

const Show = struct { stars: Layer, curtains: Layer };

var show: ?Show = null;

pub fn load() void {
    if (show != null) return;

    const curtain_shader = gfx.mediumShader(
        head ++ @embedFile("aurora/ribbon_vertex.glsl"),
        head ++ @embedFile("aurora/ribbon_fragment.glsl"),
    );
    const star_shader = gfx.mediumShader(
        head ++ @embedFile("aurora/star_vertex.glsl"),
        head ++ @embedFile("aurora/star_fragment.glsl"),
    );
    const fallback = rlgl.rlGetShaderIdDefault();

    if (curtain_shader.id == 0 or curtain_shader.id == fallback or star_shader.id == 0 or star_shader.id == fallback) return;

    const sky = std.heap.c_allocator.create(Build) catch return;

    defer std.heap.c_allocator.destroy(sky);

    show = .{
        .stars = .init(sky.starMesh(), star_shader),
        .curtains = .init(sky.curtainMesh(), curtain_shader),
    };
    show.?.curtains.material.maps[rl.MATERIAL_MAP_ALBEDO].texture = sky.rayTexture();
}

pub fn release() void {
    const s = show orelse return;

    s.stars.release();
    s.curtains.release();
    show = null;
}

pub fn draw(at: rl.Matrix, sun: [3]f32, time: f32) void {
    const s = if (show) |*s| s else return;
    const flat = @max(@sqrt(sun[0] * sun[0] + sun[2] * sun[2]), 0.0001);
    const heading = [2]f32{ sun[0] / flat, sun[2] / flat };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableColorBlend();
    rlgl.rlSetBlendFactors(one, one_minus_source_color, add);
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_CUSTOM);

    s.stars.draw(at, time, heading);
    s.curtains.draw(at, time, heading);

    rlgl.rlSetBlendMode(rlgl.RL_BLEND_ALPHA);
    rlgl.rlDisableColorBlend();
}

const Build = struct {
    pixels: [boreal.ray_width * boreal.ray_height][4]u8,
    ribbon: [boreal.ribbon_vertices][3]f32,
    stars: [boreal.star_count]boreal.Star,
    positions: [boreal.star_count][3]f32,
    traits: [boreal.star_count][2]f32,
    colors: [boreal.star_count][4]u8,

    fn rayTexture(b: *Build) rl.Texture2D {
        boreal.rays(&b.pixels);

        var texture = rl.LoadTextureFromImage(.{
            .data = &b.pixels,
            .width = boreal.ray_width,
            .height = boreal.ray_height,
            .mipmaps = 1,
            .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8,
        });

        rl.GenTextureMipmaps(&texture);
        rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);

        if (!assets.mobile) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

        rlgl.rlTextureParameters(texture.id, rlgl.RL_TEXTURE_WRAP_S, rlgl.RL_TEXTURE_WRAP_REPEAT);
        rlgl.rlTextureParameters(texture.id, rlgl.RL_TEXTURE_WRAP_T, rlgl.RL_TEXTURE_WRAP_CLAMP);

        return texture;
    }

    fn curtainMesh(b: *Build) rl.Mesh {
        const indices: *[boreal.ribbon_indices]u16 = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf([boreal.ribbon_indices]u16)) orelse return std.mem.zeroes(rl.Mesh)));

        boreal.ribbon(&b.ribbon, indices);

        var mesh = std.mem.zeroes(rl.Mesh);

        mesh.vertexCount = boreal.ribbon_vertices;
        mesh.triangleCount = boreal.ribbon_indices / 3;
        mesh.vertices = @ptrCast(&b.ribbon);
        mesh.indices = indices;
        rl.UploadMesh(&mesh, false);
        mesh.vertices = null;

        return mesh;
    }

    fn starMesh(b: *Build) rl.Mesh {
        boreal.stars(&b.stars);

        for (b.stars, 0..) |s, i| {
            b.positions[i] = s.position;
            b.traits[i] = .{ s.size, s.seed };
            b.colors[i] = .{ @round(s.color[0] * 255), @round(s.color[1] * 255), @round(s.color[2] * 255), 255 };
        }

        var mesh = std.mem.zeroes(rl.Mesh);

        mesh.vertexCount = boreal.star_count;
        mesh.vertices = @ptrCast(&b.positions);
        mesh.texcoords = @ptrCast(&b.traits);
        mesh.colors = @ptrCast(&b.colors);
        rl.UploadMesh(&mesh, false);
        mesh.vertices = null;
        mesh.texcoords = null;
        mesh.colors = null;

        return mesh;
    }
};
