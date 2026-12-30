const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");

extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glCompressedTexImage2D(target: c_uint, level: c_int, format: c_uint, w: c_int, h: c_int, border: c_int, size: c_int, data: ?*const anyopaque) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;

const tex_2d: c_uint = 0x0DE1;

pub fn apply(model: rl.Model, path: []const u8) void {
    if (!std.mem.endsWith(u8, path, ".glb")) return;

    const stem = path[0 .. path.len - 4];
    const scenery = !assets.mobile and (std.mem.startsWith(u8, stem, "props/") or std.mem.indexOf(u8, stem, "/props/") != null);
    const sandstone_scan = std.mem.indexOf(u8, stem, "/frontier_study/") != null or
        std.mem.indexOf(u8, stem, "/frontier_sections/") != null;

    for (1..@intCast(model.materialCount)) |j| {
        for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |slot| {
            const map = &model.materials[j].maps[@intCast(slot)];
            const tag: []const u8 = if (slot == rl.MATERIAL_MAP_NORMAL) "n" else "";

            if (assets.mobile) compressed: {
                var buf: [512]u8 = undefined;
                const file = std.fmt.bufPrintSentinel(&buf, "{s}.m{d}{s}.etc", .{ stem, j, tag }, 0) catch break :compressed;

                const texture = load(file) orelse break :compressed;

                if (map.texture.id != 0 and map.texture.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(map.texture);

                map.texture = texture;
                if (sandstone_scan) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
                if (std.mem.indexOf(u8, stem, "/forest_race_road/") != null) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);

                continue;
            }

            const pictured = @import("mips.zig").pictured(map.texture.id);
            const needles = slot == rl.MATERIAL_MAP_ALBEDO and pictured and std.mem.indexOf(u8, stem, "/forest_race_road/") != null;

            if (needles and map.texture.mipmaps <= 1) @import("mips.zig").cutout(&map.texture, 0.45);

            filtered(&map.texture);

            if (pictured and (scenery or sandstone_scan or needles)) {
                rl.SetTextureFilter(map.texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
            }
        }

        if (std.mem.indexOf(u8, stem, "guns/") != null or std.mem.indexOf(u8, stem, "/drone_") != null) emission(&model.materials[j].maps[rl.MATERIAL_MAP_EMISSION], stem, j);
    }
}

fn emission(map: anytype, stem: []const u8, j: usize) void {
    if (!assets.mobile) return filtered(&map.texture);

    var buf: [512]u8 = undefined;
    const file = std.fmt.bufPrintSentinel(&buf, "{s}.m{d}e.etc", .{ stem, j }, 0) catch return;
    const texture = load(file) orelse return;

    if (map.texture.id != 0 and map.texture.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(map.texture);

    map.texture = texture;
}

fn filtered(texture: *allowzero rl.Texture2D) void {
    if (texture.id == 0 or texture.id == rlgl.rlGetTextureIdDefault()) return;

    if (texture.format >= rl.PIXELFORMAT_COMPRESSED_DXT1_RGB) return;

    if (texture.mipmaps <= 1) rl.GenTextureMipmaps(texture);

    rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_TRILINEAR);
}

pub const Header = struct {
    width: u16,
    height: u16,
    mips: u8,
    alpha: bool,
};

pub fn header(data: []const u8) ?Header {
    if (data.len < 10 or !std.mem.eql(u8, data[0..4], "DFE2")) return null;

    return .{
        .width = std.mem.readInt(u16, data[4..6], .little),
        .height = std.mem.readInt(u16, data[6..8], .little),
        .mips = data[8],
        .alpha = data[9] != 0,
    };
}

pub fn level(data: []const u8, index: usize) ?[]const u8 {
    var at: usize = 10;

    for (0..index + 1) |k| {
        if (at + 4 > data.len) return null;

        const n = std.mem.readInt(u32, data[at..][0..4], .little);

        if (at + 4 + n > data.len) return null;

        if (k == index) return data[at + 4 .. at + 4 + n];

        at += 4 + n;
    }

    return null;
}

fn upload(width: c_int, height: c_int, levels: []const []const u8, alpha: bool) ?rl.Texture2D {
    const gl_format: c_uint = if (alpha) 0x9278 else 0x9274;
    var id: c_uint = 0;
    var lw = width;
    var lh = height;

    while (glGetError() != 0) {}

    glGenTextures(1, &id);

    if (id == 0) return null;

    glBindTexture(tex_2d, id);

    for (levels, 0..) |bytes, k| {
        glCompressedTexImage2D(tex_2d, @intCast(k), gl_format, lw, lh, 0, @intCast(bytes.len), bytes.ptr);
        lw = @max(4, @divTrunc(lw, 2));
        lh = @max(4, @divTrunc(lh, 2));
    }

    glTexParameteri(tex_2d, 0x813D, @intCast(levels.len - 1));
    glBindTexture(tex_2d, 0);

    if (glGetError() != 0) {
        rlgl.rlUnloadTexture(id);

        return null;
    }

    const format: c_int = if (alpha) rl.PIXELFORMAT_COMPRESSED_ETC2_EAC_RGBA else rl.PIXELFORMAT_COMPRESSED_ETC2_RGB;
    const texture: rl.Texture2D = .{ .id = id, .width = width, .height = height, .mipmaps = @intCast(levels.len), .format = format };

    rl.SetTextureFilter(texture, if (levels.len > 1) rl.TEXTURE_FILTER_TRILINEAR else rl.TEXTURE_FILTER_BILINEAR);

    return texture;
}

pub fn load(path: [:0]const u8) ?rl.Texture2D {
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return null;

    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];

    if (data.len > 4 and data.len < 256 and std.mem.eql(u8, data[0..4], "DFAL")) {
        var buf: [512]u8 = undefined;
        const name = data[4..];
        const here = std.fs.path.dirname(path) orelse "";
        const dir = if (name[0] == '@') std.fs.path.dirname(here) orelse "" else here;
        const rest = if (name[0] == '@') name[1..] else name;
        const target = std.fmt.bufPrintSentinel(&buf, "{s}/{s}", .{ dir, rest }, 0) catch return null;

        if (std.mem.eql(u8, target, path)) return null;

        return load(target);
    }
    const head = header(data) orelse return null;
    var levels: [16][]const u8 = undefined;
    var n: usize = 0;

    while (n < @min(head.mips, levels.len)) : (n += 1) levels[n] = level(data, n) orelse break;

    if (n == 0) return null;

    return upload(head.width, head.height, levels[0..n], head.alpha);
}

const white_block = [8]u8{ 0xff, 0xff, 0xff, 0, 0, 0, 0, 0 };
const opaque_block = [8]u8{ 0xff, 0x10, 0x92, 0x49, 0x24, 0x92, 0x49, 0x24 };

pub const Tiles = struct {
    files: []const ?[:0]const u8,
    cols: usize,
    rows: usize,
};

pub fn atlas(tiles: Tiles) ?rl.Texture2D {
    const gpa = std.heap.page_allocator;
    var raws: [8]?[]u8 = @splat(null);
    var heads: [8]?Header = @splat(null);
    var size: ?Header = null;
    var alpha = false;

    if (tiles.files.len > raws.len) return null;

    defer for (raws) |raw| {
        if (raw) |r| rl.UnloadFileData(r.ptr);
    };

    for (tiles.files, 0..) |file, i| {
        const path = file orelse continue;
        var n: c_int = 0;
        const raw = rl.LoadFileData(path.ptr, &n) orelse return null;

        raws[i] = raw[0..@intCast(n)];

        const head = header(raws[i].?) orelse return null;
        const first = size orelse head;

        if (head.width != first.width or head.height != first.height) return null;

        heads[i] = head;
        size = first;
        alpha = alpha or head.alpha;
    }

    const tile = size orelse return null;
    var count: usize = 0;

    while (count < 8 and (tile.width >> @intCast(count)) >= 4 and (tile.height >> @intCast(count)) >= 4) count += 1;

    for (heads) |h| {
        if (h) |head| count = @min(count, head.mips);
    }

    if (count == 0) return null;

    const block: usize = if (alpha) 16 else 8;
    var levels: [8][]u8 = undefined;
    var made: usize = 0;

    defer for (levels[0..made]) |l| gpa.free(l);

    for (0..count) |k| {
        const tile_w = @as(usize, tile.width >> @intCast(k)) / 4;
        const tile_h = @as(usize, tile.height >> @intCast(k)) / 4;
        const row = tile_w * tiles.cols;
        const out = gpa.alloc(u8, row * tile_h * tiles.rows * block) catch return null;

        levels[k] = out;
        made += 1;
        @memset(out, 0);

        for (0..tiles.files.len) |i| {
            const src = if (raws[i]) |raw| level(raw, k) orelse return null else null;
            const src_alpha = if (heads[i]) |h| h.alpha else false;
            const src_block: usize = if (src_alpha) 16 else 8;
            const x0 = (i % tiles.cols) * tile_w;
            const y0 = (i / tiles.cols) * tile_h;

            for (0..tile_h) |by| {
                for (0..tile_w) |bx| {
                    const dst = out[((y0 + by) * row + x0 + bx) * block ..][0..block];

                    if (src) |data| {
                        const from = data[(by * tile_w + bx) * src_block ..][0..src_block];

                        if (src_alpha or !alpha) {
                            @memcpy(dst, from);
                        } else {
                            @memcpy(dst[0..8], &opaque_block);
                            @memcpy(dst[8..16], from);
                        }
                    } else if (alpha) {
                        @memcpy(dst[0..8], &opaque_block);
                        @memcpy(dst[8..16], &white_block);
                    } else {
                        @memcpy(dst, &white_block);
                    }
                }
            }
        }
    }

    var views: [8][]const u8 = undefined;

    for (levels[0..count], 0..) |l, k| views[k] = l;

    const texture = upload(@intCast(@as(usize, tile.width) * tiles.cols), @intCast(@as(usize, tile.height) * tiles.rows), views[0..count], alpha) orelse return null;

    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);

    return texture;
}
