const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const mips = @import("mips.zig");

const max_materials = 32;
const max_tiles = 8;

const Layout = struct {
    slot: [max_materials]?usize = @splat(null),
    owner: [max_tiles]usize = @splat(0),
    white: ?usize = null,
    count: usize = 0,
    cols: usize = 1,
    rows: usize = 1,
    texel: f32 = 0,
    inset: [2]f32 = .{ 0, 0 },
};

fn textured(m: rl.Material) bool {
    const id = m.maps[0].texture.id;

    return id != 0 and id != rlgl.rlGetTextureIdDefault();
}

fn hidden(m: rl.Material) bool {
    return m.maps[0].color.a < 115;
}

fn uvInside(m: rl.Mesh) bool {
    if (m.texcoords == null) return false;

    for (m.texcoords[0..@intCast(m.vertexCount * 2)]) |t| {
        if (t < -0.01 or t > 1.01) return false;
    }

    return true;
}

fn plan(model: rl.Model) ?Layout {
    var layout: Layout = .{};
    var needs_white = false;

    if (model.materialCount > max_materials) return null;

    for (0..@intCast(model.meshCount)) |i| {
        const j: usize = @intCast(model.meshMaterial[i]);
        const mat = model.materials[j];

        if (hidden(mat)) continue;

        if (!textured(mat)) {
            needs_white = true;

            continue;
        }

        if (!uvInside(model.meshes[i])) return null;

        if (layout.slot[j] != null) continue;

        if (layout.count == max_tiles) return null;

        layout.slot[j] = layout.count;
        layout.owner[layout.count] = j;
        layout.count += 1;
    }

    if (layout.count == 0) return layout;

    if (layout.count == 1 and !needs_white) return layout;

    if (needs_white) {
        if (layout.count == max_tiles) return null;

        layout.white = layout.count;
        layout.count += 1;
    }

    layout.cols = if (layout.count <= 2) layout.count else if (layout.count <= 4) 2 else if (layout.count <= 6) 3 else 4;
    layout.rows = (layout.count + layout.cols - 1) / layout.cols;

    return layout;
}

fn mobileAtlas(model: rl.Model, layout: Layout, stem: []const u8) ?rl.Texture2D {
    var names: [max_tiles][512]u8 = undefined;
    var files: [max_tiles]?[:0]const u8 = @splat(null);

    for (0..layout.count) |s| {
        if (layout.white == s) continue;

        const j = layout.owner[s];

        if (model.materials[j].maps[0].texture.format != rl.PIXELFORMAT_COMPRESSED_ETC2_RGB and model.materials[j].maps[0].texture.format != rl.PIXELFORMAT_COMPRESSED_ETC2_EAC_RGBA) return null;

        const file = std.fmt.bufPrintSentinel(&names[s], "{s}.m{d}.etc", .{ stem, j }, 0) catch return null;

        if (!assets.exists(file)) return null;

        files[s] = file;
    }

    return etc.atlas(.{ .files = files[0..layout.count], .cols = layout.cols, .rows = layout.rows });
}

fn desktopAtlas(model: rl.Model, layout: Layout) ?rl.Texture2D {
    const first = model.materials[layout.owner[0]].maps[0].texture;
    const tile_w: usize = @intCast(first.width);
    const tile_h: usize = @intCast(first.height);
    const pad: usize = if (@min(tile_w, tile_h) >= 128) 4 else 1;
    const stride = tile_w + pad * 2;
    const height = tile_h + pad * 2;
    const width = stride * layout.cols;
    const atlas = rl.GenImageColor(@intCast(width), @intCast(height * layout.rows), rl.WHITE);

    defer rl.UnloadImage(atlas);

    const out: [*]u8 = @ptrCast(atlas.data);

    for (0..layout.count) |s| {
        if (layout.white == s) continue;

        const texture = model.materials[layout.owner[s]].maps[0].texture;

        if (texture.width != first.width or texture.height != first.height) return null;

        var image = rl.LoadImageFromTexture(texture);

        defer rl.UnloadImage(image);

        if (image.data == null) return null;

        rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

        const src: [*]const u8 = @ptrCast(image.data);
        const x0 = (s % layout.cols) * stride;
        const y0 = (s / layout.cols) * height;

        for (0..height) |y| {
            const sy = @min(y -| pad, tile_h - 1);
            const row = out[((y0 + y) * width + x0) * 4 ..][0 .. stride * 4];
            const pixels = src[sy * tile_w * 4 ..][0 .. tile_w * 4];
            @memcpy(row[pad * 4 ..][0 .. tile_w * 4], pixels);
            for (0..pad) |x| {
                @memcpy(row[x * 4 ..][0..4], pixels[0..4]);
                @memcpy(row[(stride - 1 - x) * 4 ..][0..4], pixels[pixels.len - 4 ..]);
            }
        }
    }

    const texture = mips.upload(atlas);

    if (texture.id == 0) return null;

    mips.surface(texture);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);

    return texture;
}

fn tileUv(layout: Layout, slot: usize, u: f32, v: f32) [2]f32 {
    const col: f32 = @floatFromInt(slot % layout.cols);
    const row: f32 = @floatFromInt(slot / layout.cols);
    const cols: f32 = @floatFromInt(layout.cols);
    const rows: f32 = @floatFromInt(layout.rows);
    if (!assets.mobile) {
        const x, const y = layout.inset;
        return .{ (col + x + std.math.clamp(u, 0, 1) * (1 - 2 * x)) / cols, (row + y + std.math.clamp(v, 0, 1) * (1 - 2 * y)) / rows };
    }
    const edge = layout.texel * 0.5;

    return .{ (col + std.math.clamp(u, edge, 1 - edge)) / cols, (row + std.math.clamp(v, edge, 1 - edge)) / rows };
}

fn build(model: rl.Model, layout: Layout, atlas: bool) ?rl.Mesh {
    var verts: usize = 0;
    var tris: usize = 0;

    for (0..@intCast(model.meshCount)) |i| {
        const m = model.meshes[i];

        if (hidden(model.materials[@intCast(model.meshMaterial[i])])) continue;

        if (m.vertices == null or m.normals == null or m.boneIndices != null) return null;

        verts += @intCast(m.vertexCount);
        tris += @intCast(m.triangleCount);
    }

    if (verts == 0 or verts > 65535) return null;

    var out: rl.Mesh = std.mem.zeroes(rl.Mesh);

    out.vertexCount = @intCast(verts);
    out.triangleCount = @intCast(tris);
    out.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 2 * 4))));
    out.colors = @ptrCast(rl.MemAlloc(@intCast(verts * 4)));
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 3 * 2))));

    var vbase: usize = 0;
    var ibase: usize = 0;

    for (0..@intCast(model.meshCount)) |i| {
        const m = model.meshes[i];
        const j: usize = @intCast(model.meshMaterial[i]);
        const c = model.materials[j].maps[0].color;

        if (hidden(model.materials[j])) continue;

        const vc: usize = @intCast(m.vertexCount);

        @memcpy(out.vertices[vbase * 3 .. (vbase + vc) * 3], m.vertices[0 .. vc * 3]);
        @memcpy(out.normals[vbase * 3 .. (vbase + vc) * 3], m.normals[0 .. vc * 3]);

        for (0..vc) |v| {
            const uv: [2]f32 = if (m.texcoords != null) .{ m.texcoords[v * 2], m.texcoords[v * 2 + 1] } else .{ 0.5, 0.5 };
            const at = if (!atlas) uv else if (layout.slot[j]) |s| tileUv(layout, s, uv[0], uv[1]) else tileUv(layout, layout.white.?, 0.5, 0.5);
            const src: [4]u8 = if (m.colors != null) m.colors[v * 4 ..][0..4].* else .{ 255, 255, 255, 255 };

            out.texcoords[(vbase + v) * 2] = at[0];
            out.texcoords[(vbase + v) * 2 + 1] = at[1];
            out.colors[(vbase + v) * 4] = @intCast(@as(u32, src[0]) * c.r / 255);
            out.colors[(vbase + v) * 4 + 1] = @intCast(@as(u32, src[1]) * c.g / 255);
            out.colors[(vbase + v) * 4 + 2] = @intCast(@as(u32, src[2]) * c.b / 255);
            out.colors[(vbase + v) * 4 + 3] = 255;
        }

        const tc: usize = @intCast(m.triangleCount);

        for (0..tc * 3) |k| {
            const idx: usize = if (m.indices != null) m.indices[k] else k;

            out.indices[ibase + k] = @intCast(vbase + idx);
        }

        vbase += vc;
        ibase += tc * 3;
    }

    rl.UploadMesh(&out, false);

    return out;
}

pub fn one(model: rl.Model, stem: []const u8) rl.Model {
    if (model.meshCount < 2) return model;

    const layout = plan(model) orelse return model;
    const shared_texture: ?rl.Texture2D = if (layout.count == 1) model.materials[layout.owner[0]].maps[0].texture else null;
    const atlas: ?rl.Texture2D = if (layout.count < 2) null else if (assets.mobile) mobileAtlas(model, layout, stem) else desktopAtlas(model, layout);

    if (layout.count >= 2 and atlas == null) return model;

    var tiled = layout;

    if (atlas) |a| {
        tiled.texel = @as(f32, @floatFromInt(layout.cols)) / @as(f32, @floatFromInt(a.width));
        if (!assets.mobile) {
            const first = model.materials[layout.owner[0]].maps[0].texture;
            const u = @as(f32, @floatFromInt(first.width)) * tiled.texel;
            const v = @as(f32, @floatFromInt(first.height * @as(c_int, @intCast(layout.rows)))) / @as(f32, @floatFromInt(a.height));
            tiled.inset = .{ (1 - u) * 0.5, (1 - v) * 0.5 };
        }
    }

    const merged = build(model, tiled, atlas != null) orelse {
        if (atlas) |a| rl.UnloadTexture(a);

        return model;
    };
    var material = rl.LoadMaterialDefault();
    const look = model.materials[if (layout.count > 0) layout.owner[0] else @intCast(model.meshMaterial[0])];

    material.maps[rl.MATERIAL_MAP_ROUGHNESS].value = look.maps[rl.MATERIAL_MAP_ROUGHNESS].value;
    material.maps[rl.MATERIAL_MAP_METALNESS].value = look.maps[rl.MATERIAL_MAP_METALNESS].value;

    if (atlas orelse shared_texture) |t| material.maps[0].texture = t;

    var result = model;

    result.meshCount = 1;
    result.materialCount = 2;
    result.meshes = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf(rl.Mesh))));
    result.materials = @ptrCast(@alignCast(rl.MemAlloc(2 * @sizeOf(rl.Material))));
    result.meshMaterial = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf(c_int))));
    result.meshes[0] = merged;
    result.materials[0] = rl.LoadMaterialDefault();
    result.materials[1] = material;
    result.meshMaterial[0] = 1;

    return result;
}
