const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");

const Json = std.json.Value;

const Source = struct {
    root: Json,
    dir: []const u8,
    bin: []const u8,
    buffers: [4][]const u8 = .{ &.{}, &.{}, &.{}, &.{} },
};

fn get(v: Json, name: []const u8) ?Json {
    return if (v == .object) v.object.get(name) else null;
}

fn num(v: ?Json, default: f32) f32 {
    const x = v orelse return default;

    return switch (x) {
        .float => |f| @floatCast(f),
        .integer => |n| @floatFromInt(n),
        else => default,
    };
}

fn index(v: ?Json) ?usize {
    const x = v orelse return null;

    return if (x == .integer and x.integer >= 0) @intCast(x.integer) else null;
}

fn textureImage(src: *const Source, ref: ?Json, arena: std.mem.Allocator) ?rl.Image {
    const tex_index = index(get(ref orelse return null, "index")) orelse return null;
    const textures = get(src.root, "textures") orelse return null;

    if (textures != .array or tex_index >= textures.array.items.len) return null;

    const img_index = index(get(textures.array.items[tex_index], "source")) orelse return null;
    const images = get(src.root, "images") orelse return null;

    if (images != .array or img_index >= images.array.items.len) return null;

    const image = images.array.items[img_index];

    if (get(image, "uri")) |uri| if (uri == .string) {
        const file = std.fmt.allocPrintSentinel(arena, "{s}/{s}", .{ src.dir, uri.string }, 0) catch return null;
        const im = rl.LoadImage(file.ptr);

        return if (im.data != null) im else null;
    };

    const view_index = index(get(image, "bufferView")) orelse return null;
    const views = get(src.root, "bufferViews") orelse return null;

    if (views != .array or view_index >= views.array.items.len) return null;

    const view = views.array.items[view_index];
    const buffer: usize = index(get(view, "buffer")) orelse 0;
    const data = if (src.bin.len > 0 and buffer == 0) src.bin else if (buffer < src.buffers.len) src.buffers[buffer] else return null;
    const offset: usize = index(get(view, "byteOffset")) orelse 0;
    const length: usize = index(get(view, "byteLength")) orelse return null;

    if (offset + length > data.len) return null;

    const mime = if (get(image, "mimeType")) |m| (if (m == .string) m.string else "") else "";
    const kind: [:0]const u8 = if (std.mem.eql(u8, mime, "image/png")) ".png" else ".jpg";
    const im = rl.LoadImageFromMemory(kind.ptr, data[offset..].ptr, @intCast(length));

    return if (im.data != null) im else null;
}

fn drop(map: *rl.MaterialMap) void {
    if (map.texture.id > 0 and map.texture.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(map.texture);

    map.texture = std.mem.zeroes(rl.Texture2D);
}

pub fn filtered(texture: *allowzero rl.Texture2D) void {
    if (texture.id == 0 or texture.id == rlgl.rlGetTextureIdDefault()) return;

    if (texture.mipmaps <= 1 and texture.format < rl.PIXELFORMAT_COMPRESSED_DXT1_RGB) rl.GenTextureMipmaps(texture);

    rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_TRILINEAR);
}

fn channel(im: ?rl.Image, x: c_int, y: c_int, w: c_int, h: c_int, c: usize) f32 {
    const image = im orelse return 1;
    const sx = @divTrunc(x * image.width, w);
    const sy = @divTrunc(y * image.height, h);
    const col = rl.GetImageColor(image, sx, sy);
    const v: u8 = switch (c) {
        0 => col.r,
        1 => col.g,
        else => col.b,
    };

    return @as(f32, @floatFromInt(v)) / 255;
}

fn packOrm(mr: ?rl.Image, occ: ?rl.Image, rough: f32, metal: f32, occ_strength: f32) ?rl.Texture2D {
    const base = mr orelse occ orelse return null;
    const w = base.width;
    const h = base.height;
    const pixels = std.heap.page_allocator.alloc(u8, @intCast(w * h * 4)) catch return null;

    defer std.heap.page_allocator.free(pixels);

    var mr_rgba = if (mr) |m| rl.ImageCopy(m) else null;
    var occ_rgba = if (occ) |o| rl.ImageCopy(o) else null;

    defer if (mr_rgba) |m| rl.UnloadImage(m);
    defer if (occ_rgba) |o| rl.UnloadImage(o);

    if (mr_rgba) |*m| rl.ImageFormat(m, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
    if (occ_rgba) |*o| {
        rl.ImageFormat(o, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
        if (o.width != w or o.height != h) rl.ImageResize(o, w, h);
    }

    const mr_px: ?[*]const u8 = if (mr_rgba) |m| @ptrCast(m.data) else null;
    const occ_px: ?[*]const u8 = if (occ_rgba) |o| @ptrCast(o.data) else null;
    const n: usize = @intCast(w * h);

    for (0..n) |i| {
        const o: f32 = if (occ_px) |p| @as(f32, @floatFromInt(p[i * 4])) / 255 else 1;
        const r: f32 = if (mr_px) |p| @as(f32, @floatFromInt(p[i * 4 + 1])) / 255 else 1;
        const m: f32 = if (mr_px) |p| @as(f32, @floatFromInt(p[i * 4 + 2])) / 255 else 1;

        pixels[i * 4] = @intFromFloat(std.math.clamp(1 + (o - 1) * occ_strength, 0, 1) * 255);
        pixels[i * 4 + 1] = @intFromFloat(std.math.clamp(r * rough, 0, 1) * 255);
        pixels[i * 4 + 2] = @intFromFloat(std.math.clamp(m * metal, 0, 1) * 255);
        pixels[i * 4 + 3] = 255;
    }

    const image: rl.Image = .{ .data = pixels.ptr, .width = w, .height = h, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    var texture = rl.LoadTextureFromImage(image);

    if (texture.id == 0) return null;

    filtered(&texture);

    return texture;
}

pub fn apply(model: rl.Model, path: [:0]const u8) void {
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return;

    defer rl.UnloadFileData(raw);

    const bytes = raw[0..@intCast(size)];
    var arena_state = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer arena_state.deinit();

    const arena = arena_state.allocator();
    const glb = bytes.len >= 20 and std.mem.eql(u8, bytes[0..4], "glTF");
    var json_text: []const u8 = bytes;
    var bin: []const u8 = &.{};

    if (glb) {
        const json_len = std.mem.readInt(u32, bytes[12..16], .little);

        if (20 + json_len > bytes.len) return;

        json_text = bytes[20 .. 20 + json_len];

        const at = 20 + json_len;

        if (at + 8 <= bytes.len) {
            const bin_len = std.mem.readInt(u32, bytes[at..][0..4], .little);

            if (at + 8 + bin_len <= bytes.len) bin = bytes[at + 8 .. at + 8 + bin_len];
        }
    }

    const root = std.json.parseFromSliceLeaky(Json, arena, json_text, .{}) catch return;
    var src: Source = .{ .root = root, .dir = std.fs.path.dirname(path) orelse ".", .bin = bin };

    if (!glb) if (get(root, "buffers")) |buffers| if (buffers == .array) {
        for (buffers.array.items, 0..) |b, k| {
            if (k >= src.buffers.len) break;

            const uri = get(b, "uri") orelse continue;

            if (uri != .string) continue;

            const file = std.fmt.allocPrintSentinel(arena, "{s}/{s}", .{ src.dir, uri.string }, 0) catch continue;
            var n: c_int = 0;
            const data = rl.LoadFileData(file.ptr, &n) orelse continue;

            src.buffers[k] = arena.dupe(u8, data[0..@intCast(n)]) catch &.{};
            rl.UnloadFileData(data);
        }
    };

    const materials = get(root, "materials") orelse return;

    if (materials != .array) return;

    for (materials.array.items, 1..) |item, j| {
        if (j >= @as(usize, @intCast(model.materialCount))) break;

        const maps = model.materials[j].maps;
        const pbr = get(item, "pbrMetallicRoughness");
        const rough = num(if (pbr) |p| get(p, "roughnessFactor") else null, 1);
        const metal = num(if (pbr) |p| get(p, "metallicFactor") else null, 1);
        const mr_ref = if (pbr) |p| get(p, "metallicRoughnessTexture") else null;
        const occ_ref = get(item, "occlusionTexture");
        const occ_strength = num(if (occ_ref) |o| get(o, "strength") else null, 1);

        maps[rl.MATERIAL_MAP_ROUGHNESS].value = rough;
        maps[rl.MATERIAL_MAP_METALNESS].value = metal;

        if (mr_ref != null or occ_ref != null) {
            const mr = textureImage(&src, mr_ref, arena);
            const occ = textureImage(&src, occ_ref, arena);

            defer if (mr) |m| rl.UnloadImage(m);
            defer if (occ) |o| rl.UnloadImage(o);

            if (packOrm(mr, occ, rough, metal, occ_strength)) |orm| {
                drop(&maps[rl.MATERIAL_MAP_ROUGHNESS]);
                drop(&maps[rl.MATERIAL_MAP_METALNESS]);
                drop(&maps[rl.MATERIAL_MAP_OCCLUSION]);
                maps[rl.MATERIAL_MAP_ROUGHNESS].texture = orm;
            }
        }

        if (get(item, "emissiveFactor")) |e| if (e == .array and e.array.items.len == 3) {
            const strength = num(if (get(item, "extensions")) |x| (if (get(x, "KHR_materials_emissive_strength")) |k| get(k, "emissiveStrength") else null) else null, 1);
            const em = &maps[rl.MATERIAL_MAP_EMISSION];

            em.color = .{
                .r = @intFromFloat(std.math.clamp(num(e.array.items[0], 0), 0, 1) * 255),
                .g = @intFromFloat(std.math.clamp(num(e.array.items[1], 0), 0, 1) * 255),
                .b = @intFromFloat(std.math.clamp(num(e.array.items[2], 0), 0, 1) * 255),
                .a = 255,
            };
            em.value = strength;
        };

        for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL, rl.MATERIAL_MAP_EMISSION }) |slot| filtered(&maps[@intCast(slot)].texture);
    }
}
