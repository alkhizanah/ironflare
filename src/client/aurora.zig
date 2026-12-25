const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const rm = @import("raymath");
const assets = @import("assets.zig");
const boreal = @import("boreal.zig");
const gfx = @import("gfx.zig");

const head = "#version 330\n";
const one = 1;
const one_minus_source_color = 0x0301;
const add = 0x8006;
const points = 0;
const sized_points = 0x8642;

extern fn glDrawArrays(mode: c_uint, first: c_int, count: c_int) callconv(.c) void;
extern fn glEnable(cap: c_uint) callconv(.c) void;
extern fn glDisable(cap: c_uint) callconv(.c) void;

const sides = 96;
const rings = 10;
const wall_height = 1.36;

const Layer = struct {
    mesh: rl.Mesh,
    material: rl.Material,
    time: c_int,
    heading: c_int,

    fn init(mesh: rl.Mesh, shader: rl.Shader) Layer {
        var material = rl.LoadMaterialDefault();

        material.shader = shader;

        return .{
            .mesh = mesh,
            .material = material,
            .time = rl.GetShaderLocation(shader, "time"),
            .heading = rl.GetShaderLocation(shader, "heading"),
        };
    }

    fn draw(l: *const Layer, at: rl.Matrix, time: f32, heading: [2]f32) void {
        const sh = l.material.shader;

        rl.SetShaderValue(sh, l.time, &time, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(sh, l.heading, &heading, rl.SHADER_UNIFORM_VEC2);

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
        head ++ @embedFile("aurora/veil_vertex.glsl"),
        head ++ @embedFile("aurora/veil_fragment.glsl"),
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
    show.?.curtains.material.maps[rl.MATERIAL_MAP_ALBEDO].texture = veilTexture();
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

fn veilTexture() rl.Texture2D {
    const bytes = @embedFile("baked/aurora.jpg");
    var image = rl.LoadImageFromMemory(".jpg", bytes, bytes.len);

    if (image.data == null) return .{};

    defer rl.UnloadImage(image);

    if (assets.mobile) rl.ImageResize(&image, 4096, 1024);

    var texture = rl.LoadTextureFromImage(image);

    if (texture.id == 0) return .{};

    rl.GenTextureMipmaps(&texture);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);

    if (!assets.mobile) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

    rlgl.rlTextureParameters(texture.id, rlgl.RL_TEXTURE_WRAP_S, rlgl.RL_TEXTURE_WRAP_REPEAT);
    rlgl.rlTextureParameters(texture.id, rlgl.RL_TEXTURE_WRAP_T, rlgl.RL_TEXTURE_WRAP_CLAMP);

    return texture;
}

const Build = struct {
    wall: [(sides + 1) * (rings + 1)][3]f32,
    stars: [boreal.star_count]boreal.Star,
    positions: [boreal.star_count][3]f32,
    traits: [boreal.star_count][2]f32,
    colors: [boreal.star_count][4]u8,

    fn curtainMesh(b: *Build) rl.Mesh {
        const count = sides * rings * 6;
        const indices: *[count]u16 = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf([count]u16)) orelse return std.mem.zeroes(rl.Mesh)));

        for (0..rings + 1) |r| {
            for (0..sides + 1) |s| {
                const turn = @as(f32, @floatFromInt(s)) / sides;

                b.wall[r * (sides + 1) + s] = .{ turn, wall_height * @as(f32, @floatFromInt(r)) / rings, 0 };
            }
        }

        for (0..rings) |r| {
            for (0..sides) |s| {
                const at: u16 = @intCast(r * (sides + 1) + s);
                const over = at + sides + 1;

                indices[(r * sides + s) * 6 ..][0..6].* = .{ at, over, at + 1, at + 1, over, over + 1 };
            }
        }

        var mesh = std.mem.zeroes(rl.Mesh);

        mesh.vertexCount = b.wall.len;
        mesh.triangleCount = count / 3;
        mesh.vertices = @ptrCast(&b.wall);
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
