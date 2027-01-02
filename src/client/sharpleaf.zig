const std = @import("std");
const assets = @import("assets.zig");
const mips = @import("mips.zig");
const rl = @import("raylib");

const other_sheets = [_][]const u8{ "daisy.ph", "wrack.ph", "yellow.ph", "sage_b.ph", "straw.ph", "shells.ph" };

pub fn apply(model: rl.Model, dir: []const u8, stem: []const u8) void {
    if (assets.mobile or !std.mem.endsWith(u8, stem, ".ph")) return;

    for (other_sheets) |name| {
        if (std.mem.endsWith(u8, stem, name)) return;
    }

    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.hd.glb", .{ dir, stem[0 .. stem.len - 3] }, 0) catch return;

    if (!assets.exists(path)) return;

    var size: c_int = 0;
    const data = rl.LoadFileData(path.ptr, &size) orelse return;

    defer rl.UnloadFileData(data);

    const image = firstPicture(data[0..@intCast(size)]) orelse return;

    defer rl.UnloadImage(image);

    var old: c_uint = 0;

    for (model.materials[0..@intCast(model.materialCount)]) |material| {
        const map = material.maps[rl.MATERIAL_MAP_ALBEDO];

        if (mips.pictured(map.texture.id) and map.texture.width < image.width) old = map.texture.id;
    }

    if (old == 0) return;

    const texture = rl.LoadTextureFromImage(image);

    if (texture.id == 0) return;

    var last: rl.Texture2D = undefined;

    for (model.materials[0..@intCast(model.materialCount)]) |material| {
        const map = &material.maps[rl.MATERIAL_MAP_ALBEDO];

        if (map.texture.id != old) continue;

        last = map.texture;
        map.texture = texture;
    }

    rl.UnloadTexture(last);
}

fn firstPicture(data: []const u8) ?rl.Image {
    if (data.len < 28 or !std.mem.eql(u8, data[0..4], "glTF")) return null;

    const head = std.mem.readInt(u32, data[12..16], .little);

    if (20 + @as(usize, head) + 8 > data.len) return null;

    const parsed = std.json.parseFromSlice(std.json.Value, std.heap.c_allocator, data[20..][0..head], .{}) catch return null;

    defer parsed.deinit();

    const pictures = parsed.value.object.get("images") orelse return null;
    const views = parsed.value.object.get("bufferViews") orelse return null;

    if (pictures != .array or views != .array or pictures.array.items.len == 0) return null;

    const at = whole(pictures.array.items[0], "bufferView") orelse return null;

    if (at >= views.array.items.len) return null;

    const view = views.array.items[at];
    const start = 28 + @as(usize, head) + (whole(view, "byteOffset") orelse 0);
    const len = whole(view, "byteLength") orelse return null;

    if (start + len > data.len) return null;

    const bytes = data[start..][0..len];
    const kind: [:0]const u8 = if (bytes.len > 2 and bytes[0] == 0xFF and bytes[1] == 0xD8) ".jpg" else ".png";
    const image = rl.LoadImageFromMemory(kind.ptr, bytes.ptr, @intCast(bytes.len));

    return if (image.data == null) null else image;
}

fn whole(owner: std.json.Value, name: []const u8) ?usize {
    if (owner != .object) return null;

    const value = owner.object.get(name) orelse return null;

    return if (value == .integer and value.integer >= 0) @intCast(value.integer) else null;
}
