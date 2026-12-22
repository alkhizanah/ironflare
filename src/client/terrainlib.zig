const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const glproc = @import("glproc.zig");

extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;

const tex_array: c_uint = 0x8C1A;
const max_materials = 5;

const Material = enum {
    rock_sandstone,
    rock_limestone,
    rock_quarry,
    rock_mossy,
    rock_cliff,
    forest_race_rock,
    grass,
    snow,
    gravel,
    sand,
    frontier_sand,
    dry_ground,
    forest_floor,
    dirt,

    fn contrast(m: Material) f32 {
        return switch (m) {
            .grass => 0.76,
            .snow => 0.64,
            .sand, .frontier_sand => 0.8,
            .gravel, .dirt, .dry_ground => 0.9,
            else => 1,
        };
    }

    fn mean(m: Material) [3]f32 {
        return switch (m) {
            .rock_sandstone => .{ 0.486, 0.3233, 0.194 },
            .rock_limestone => .{ 0.5511, 0.5473, 0.5368 },
            .rock_quarry => .{ 0.3898, 0.3882, 0.3802 },
            .rock_mossy => .{ 0.4614, 0.4481, 0.3821 },
            .rock_cliff => .{ 0.3278, 0.3349, 0.318 },
            .forest_race_rock => .{ 0.3832, 0.3822, 0.3726 },
            .grass => .{ 0.3775, 0.4282, 0.1893 },
            .snow => .{ 0.7806, 0.7865, 0.79 },
            .gravel => .{ 0.5727, 0.5125, 0.408 },
            .sand => .{ 0.6461, 0.5844, 0.437 },
            .frontier_sand => .{ 0.6032, 0.4517, 0.3222 },
            .dry_ground => .{ 0.5834, 0.452, 0.3061 },
            .forest_floor => .{ 0.5079, 0.3722, 0.2315 },
            .dirt => .{ 0.7138, 0.5505, 0.3881 },
        };
    }
};

const Set = struct {
    rock: Material,
    grass: Material,
    dirt: Material,
    sand: Material,
    snow: Material,
    rock_tile: f32 = 7,
    ground_tile: f32 = 2.6,
    macro: f32 = 0.25,
    keep: f32 = 0.12,
    rock_normal: f32 = 1.1,
    ground_normal: f32 = 0.8,
    macro_mix: f32 = 0.45,
    grey_rock: f32 = 0,
    snow_cap: [4]f32 = .{ 0, 0, 0, 0 },
    pave: [4]f32 = .{ 0.1, 0.2, 0, 0 },
    even: [4]f32 = .{ 0, 0, 0, 0 },
    scree: ?usize = 1,
    steep: [2]f32 = .{ 0.5, 0.68 },
    paint_blur: f32 = 0,
    crunch: f32 = 1,
};

fn setFor(map: shared.terrain.Map) Set {
    return switch (map) {
        .alpine => .{ .rock = .rock_quarry, .grass = .grass, .dirt = .gravel, .sand = .gravel, .snow = .snow, .rock_tile = 10, .rock_normal = 0.80, .grey_rock = 1, .snow_cap = .{ 0.86, 0.89, 0.93, 1 }, .steep = .{ 0.58, 0.79 }, .crunch = 1.6 },
        .desert => .{ .rock = .rock_sandstone, .grass = .dry_ground, .dirt = .sand, .sand = .sand, .snow = .sand, .rock_tile = 9, .rock_normal = 0.83, .even = .{ 0.85, 1, 0.5, 0 }, .scree = 0 },
        .desert_race => .{ .rock = .rock_sandstone, .grass = .dry_ground, .dirt = .gravel, .sand = .frontier_sand, .snow = .dirt, .rock_tile = 6.5, .ground_tile = 2.8, .even = .{ 0, 0, 0, 1 } },
        .islands => .{ .rock = .rock_limestone, .grass = .grass, .dirt = .dirt, .sand = .sand, .snow = .sand },
        // A racing cut exposes the same fractured stone through the scree.
        // Reuse layer zero on the aprons instead of the smooth dirt tile.
        .forest_race => .{ .rock = .forest_race_rock, .grass = .grass, .dirt = .forest_floor, .sand = .dirt, .snow = .snow, .rock_tile = 8.5, .ground_tile = 3.6, .rock_normal = 0.91, .grey_rock = 1, .ground_normal = 0.65, .macro_mix = 0.59, .scree = null, .steep = .{ 0.54, 0.76 }, .paint_blur = -0.63 },
        .forest => .{ .rock = .rock_cliff, .grass = .grass, .dirt = .forest_floor, .sand = .dirt, .snow = .snow, .rock_tile = 11, .rock_normal = 0.83, .grey_rock = 1, .ground_normal = 0.50, .macro_mix = 0.34, .scree = 2 },
        .construction => .{ .rock = .rock_quarry, .grass = .grass, .dirt = .dry_ground, .sand = .sand, .snow = .gravel },
        .japan => .{ .rock = .rock_mossy, .grass = .grass, .dirt = .gravel, .sand = .sand, .snow = .gravel, .pave = .{ 2, 3, 1, 0 } },
        else => .{ .rock = .rock_limestone, .grass = .grass, .dirt = .dirt, .sand = .sand, .snow = .snow },
    };
}

pub var texture: c_uint = 0;
pub var pick = [4]f32{ 2, 2, 2, 2 };
pub var look = [4]f32{ 1, 1, 0.13, 0.25 };
pub var normal = [4]f32{ 1, 1, 1, 0.45 };
pub var snow = [4]f32{ 0, 0, 0, 0 };
pub var crunch: f32 = 1;
pub var pave = [4]f32{ 0.1, 0.2, 0, 0 };
pub var even = [4]f32{ 0, 0, 0, 0 };
pub var scree = [4]f32{ 2, 0.5, 0.68, 0 };
pub var means: [max_materials][4]f32 = @splat(.{ 0.5, 0.5, 0.5, 1 });

var loaded_set: ?Set = null;

pub fn load(map: shared.terrain.Map) void {
    const set = setFor(map);

    if (texture != 0 and loaded_set != null and std.meta.eql(loaded_set.?, set)) return;

    unload();

    var mats: [max_materials]Material = undefined;
    var count: usize = 1;

    mats[0] = set.rock;

    const classes = [4]Material{ set.grass, set.dirt, set.sand, set.snow };

    for (classes, 0..) |m, k| {
        const at = std.mem.indexOfScalar(Material, mats[0..count], m) orelse blk: {
            mats[count] = m;
            count += 1;

            break :blk count - 1;
        };

        pick[k] = @floatFromInt(at * 2);
    }

    for (mats[0..count], 0..) |m, k| {
        const c = m.mean();

        means[k] = .{ c[0], c[1], c[2], m.contrast() };
    }

    look = .{ 1 / set.rock_tile, 1 / set.ground_tile, set.macro, set.keep };
    normal = .{ set.rock_normal, knob("DF_GNRM", set.ground_normal), set.grey_rock, knob("DF_GMAC", set.macro_mix) };
    snow = set.snow_cap;
    crunch = set.crunch;
    pave = set.pave;
    even = .{ knob("DF_GEVEN", set.even[0]), knob("DF_GPEB", set.even[1]), set.even[2], set.even[3] };
    scree = .{ if (set.scree) |k| pick[k] else 0, knob("DF_STEEPLO", set.steep[0]), knob("DF_STEEPHI", set.steep[1]), set.paint_blur };

    const ok = if (assets.mobile) compressed(mats[0..count]) else plain(mats[0..count]);

    if (!ok) {
        unload();

        return;
    }

    glBindTexture(tex_array, texture);
    glTexParameteri(tex_array, 0x2801, 0x2703);
    glTexParameteri(tex_array, 0x2800, 0x2601);
    glTexParameteri(tex_array, 0x2802, 0x2901);
    glTexParameteri(tex_array, 0x2803, 0x2901);
    glTexParameteri(tex_array, 0x84FE, 4);
    glBindTexture(tex_array, 0);

    while (glGetError() != 0) {}

    loaded_set = set;
}

pub fn unload() void {
    if (texture != 0) rlgl.rlUnloadTexture(texture);

    texture = 0;
    loaded_set = null;
}

fn layerName(buf: []u8, m: Material, layer: usize, ext: []const u8) ![]const u8 {
    return std.fmt.bufPrint(buf, "textures/terrain/{s}_{c}.{s}", .{ @tagName(m), @as(u8, if (layer == 0) 'a' else 'n'), ext });
}

fn compressed(mats: []const Material) bool {
    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;
    const layers: c_int = @intCast(mats.len * 2);

    for (mats, 0..) |m, mi| {
        for (0..2) |half| {
            assets.pace();

            const sub = layerName(&name, m, half, "etc") catch return false;
            var size: c_int = 0;
            const raw = rl.LoadFileData(assets.file(&buf, sub).ptr, &size) orelse return false;

            defer rl.UnloadFileData(raw);

            const data = raw[0..@intCast(size)];
            const head = etc.header(data) orelse return false;
            const format: c_uint = if (head.alpha) 0x9278 else 0x9274;

            if (texture == 0) {
                glGenTextures(1, &texture);
                glBindTexture(tex_array, texture);
                glproc.texStorage3D(tex_array, head.mips, format, head.width, head.height, layers);
            }

            var w: c_int = head.width;
            var h: c_int = head.height;

            for (0..head.mips) |mip| {
                const bytes = etc.level(data, mip) orelse return false;

                glproc.compressedTexSubImage3D(tex_array, @intCast(mip), @intCast(mi * 2 + half), w, h, 1, format, @intCast(bytes.len), bytes.ptr);
                w = @max(1, @divTrunc(w, 2));
                h = @max(1, @divTrunc(h, 2));
            }
        }
    }

    return texture != 0;
}

fn plain(mats: []const Material) bool {
    const gpa = std.heap.page_allocator;
    var name: [96]u8 = undefined;
    var buf: [512]u8 = undefined;
    var pixels: []u8 = &.{};
    var side: c_int = 0;
    const layers = mats.len * 2;

    defer if (pixels.len > 0) gpa.free(pixels);

    for (0..layers) |layer| {
        assets.pace();

        const sub = layerName(&name, mats[layer / 2], layer % 2, "jpg") catch return false;
        var image = rl.LoadImage(assets.file(&buf, sub).ptr);

        if (image.data == null) return false;

        defer rl.UnloadImage(image);

        rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

        const bytes: usize = @intCast(image.width * image.height * 4);

        if (pixels.len == 0) {
            side = image.width;
            pixels = gpa.alloc(u8, bytes * layers) catch return false;
        }

        if (image.width != side or image.height != side) return false;

        const source: [*]const u8 = @ptrCast(image.data);

        @memcpy(pixels[layer * bytes ..][0..bytes], source[0..bytes]);
    }

    glGenTextures(1, &texture);
    glBindTexture(tex_array, texture);
    glproc.texImage3D(tex_array, 0, 0x8058, side, side, @intCast(layers), 0, 0x1908, 0x1401, pixels.ptr);
    glproc.generateMipmap(tex_array);

    return true;
}

fn knob(name: [*:0]const u8, fallback: f32) f32 {
    const spec = std.c.getenv(name) orelse return fallback;

    return std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch fallback;
}
