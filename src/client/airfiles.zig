const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const mips = @import("mips.zig");
const gl = @import("skygl.zig");

pub const Part = struct {
    spots: []const [3]f32,
    normals: []const [3]f32,
    uvs: []const [2]f32,
    paints: []const [4]u8,
    list: []const u16,
};

pub const Model = struct {
    held: rl.Model,
    parts: [2]Part = undefined,
    count: usize = 0,

    pub fn free(m: Model) void {
        for (0..@intCast(m.held.materialCount)) |k| {
            for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |which| {
                const texture = m.held.materials[k].maps[@intCast(which)].texture;

                if (texture.id != 0 and texture.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(texture);
            }
        }

        rl.UnloadModel(m.held);
    }
};

pub fn model(sub: []const u8) ?Model {
    var buf: [512]u8 = undefined;
    const held = rl.LoadModel(assets.file(&buf, sub).ptr);

    if (held.meshCount == 0) return null;

    var out = Model{ .held = held };

    for (0..@min(@as(usize, @intCast(held.meshCount)), out.parts.len)) |k| {
        const m = held.meshes[k];

        if (m.vertices == null or m.normals == null or m.texcoords == null or m.colors == null or m.indices == null) {
            out.free();

            return null;
        }

        const n: usize = @intCast(m.vertexCount);
        const spots: [*]const [3]f32 = @ptrCast(m.vertices);
        const normals: [*]const [3]f32 = @ptrCast(m.normals);
        const uvs: [*]const [2]f32 = @ptrCast(m.texcoords);
        const paints: [*]const [4]u8 = @ptrCast(m.colors);
        const list: [*]const u16 = @ptrCast(m.indices);

        out.parts[k] = .{ .spots = spots[0..n], .normals = normals[0..n], .uvs = uvs[0..n], .paints = paints[0..n], .list = list[0..@intCast(m.triangleCount * 3)] };
        out.count = k + 1;
    }

    return out;
}

pub fn ground(name: []const u8) gl.Id {
    var sub: [96]u8 = undefined;
    var buf: [512]u8 = undefined;

    gl.bind(0, gl.flat, 0);

    const path = std.fmt.bufPrint(&sub, "textures/terrain/{s}.{s}", .{ name, if (assets.mobile) "etc" else "jpg" }) catch return 0;
    var texture: rl.Texture2D = if (assets.mobile) etc.load(assets.file(&buf, path)) orelse return 0 else rl.LoadTexture(assets.file(&buf, path).ptr);

    if (texture.id == 0) return 0;
    if (texture.mipmaps <= 1) rl.GenTextureMipmaps(&texture);

    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_REPEAT);

    return texture.id;
}

pub fn skins(stem: []const u8, out: []gl.Id) void {
    var sub: [96]u8 = undefined;
    var buf: [512]u8 = undefined;

    gl.bind(0, gl.flat, 0);

    if (assets.mobile) {
        for (out, 1..) |*id, k| {
            const path = std.fmt.bufPrint(&sub, "{s}.m{d}.etc", .{ stem, k }) catch return;
            const texture = etc.load(assets.file(&buf, path)) orelse return;

            id.* = texture.id;
        }

        return;
    }

    const path = std.fmt.bufPrint(&sub, "{s}.glb", .{stem}) catch return;
    const held = rl.LoadModel(assets.file(&buf, path).ptr);

    defer rl.UnloadModel(held);

    for (1..@intCast(held.materialCount)) |k| {
        const maps = held.materials[k].maps;
        const colour = &maps[@intCast(rl.MATERIAL_MAP_ALBEDO)].texture;
        const bumps = maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture;

        if (bumps.id != 0 and bumps.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(bumps);
        if (colour.id == 0 or colour.id == rlgl.rlGetTextureIdDefault() or k > out.len) continue;
        if (colour.mipmaps <= 1) mips.cutout(colour, 0.45);
        if (colour.mipmaps <= 1) rl.GenTextureMipmaps(colour);

        rl.SetTextureFilter(colour.*, rl.TEXTURE_FILTER_TRILINEAR);
        out[k - 1] = colour.id;
    }
}
