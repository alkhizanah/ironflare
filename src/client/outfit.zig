const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const etc = @import("etc.zig");

pub const slot = 2;
const map_count = 12;

const Skin = struct { albedo: rl.Texture2D, relief: rl.Texture2D };

var skin: ?Skin = null;

pub fn add(lod: *rl.Model, dir: []const u8, name: []const u8, level: usize) bool {
    var buf: [512]u8 = undefined;
    const path = (if (level == 0)
        std.fmt.bufPrintSentinel(&buf, "{s}/{s}.gear.glb", .{ dir, name }, 0)
    else
        std.fmt.bufPrintSentinel(&buf, "{s}/{s}.gear.lod{d}.glb", .{ dir, name, level }, 0)) catch return false;

    if (lod.meshCount != 1 or lod.materialCount != slot or !assets.exists(path)) return false;

    const maps = shared(dir) orelse return false;

    assets.pace();

    const kit = rl.LoadModel(path.ptr);

    if (kit.meshCount != 2 or kit.meshes[0].boneIndices == null or kit.meshes[1].boneIndices == null) {
        rl.UnloadModel(kit);

        return false;
    }

    const meshes = grown(rl.Mesh, lod.meshes, 1, 3);
    const materials = grown(rl.Material, lod.materials, slot, slot + 1);
    const picks = grown(c_int, lod.meshMaterial, 1, 3);
    const own = grown(rl.MaterialMap, materials[1].maps, map_count, map_count);

    own[rl.MATERIAL_MAP_ALBEDO].texture = maps.albedo;
    own[rl.MATERIAL_MAP_NORMAL].texture = maps.relief;
    materials[slot] = materials[1];
    materials[slot].maps = own;
    meshes[1..3].* = kit.meshes[0..2].*;
    picks[1..3].* = .{ slot, slot };
    lod.meshes = meshes;
    lod.materials = materials;
    lod.meshMaterial = picks;
    lod.meshCount = 3;
    lod.materialCount = slot + 1;

    return true;
}

pub fn unpacked(model: rl.Model) rl.Model {
    var out = model;

    if (out.meshCount == 3 and out.materialCount == slot + 1) out.meshCount = 2;

    return out;
}

pub fn calm(name: []const u8) f32 {
    const table = .{ .{ "blue_summit", 0.65 }, .{ "echo", 0.55 }, .{ "mint_cyclist", 0.45 } };

    inline for (table) |row| {
        if (std.mem.eql(u8, name, row[0])) return row[1];
    }

    return 0;
}

fn grown(comptime T: type, from: [*c]T, count: usize, room: usize) [*c]T {
    const memory: [*c]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(room * @sizeOf(T))).?));

    @memcpy(memory[0..count], from[0..count]);

    return memory;
}

fn shared(dir: []const u8) ?Skin {
    if (skin) |ready| return ready;

    const albedo = picture(dir, "gear") orelse return null;
    const relief = picture(dir, "gear.normal") orelse return null;

    skin = .{ .albedo = albedo, .relief = relief };

    return skin;
}

fn picture(dir: []const u8, name: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.{s}", .{ dir, name, if (assets.mobile) "etc" else "jpg" }, 0) catch return null;

    if (assets.mobile) return etc.load(path);
    if (!assets.exists(path)) return null;

    var texture = rl.LoadTexture(path.ptr);

    if (texture.id == 0) return null;

    rl.GenTextureMipmaps(&texture);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

    return texture;
}
