const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const glproc = @import("glproc.zig");
const ground = @import("surfaces.zig");

extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexParameteri(target: c_uint, name: c_uint, value: c_int) callconv(.c) void;
extern fn glGetError() callconv(.c) c_uint;

const tex_array: c_uint = 0x8C1A;
const max_materials = 5;

const Material = enum {
    forest_crag,
    rock_limestone,
    rock_quarry,
    rock_mossy,
    forest_race_rock,
    forest_race_wall,
    forest_rock,
    grass,
    forest_grass,
    forest_meadow,
    forest_turf,
    forest_lawn,
    snow,
    alpine_snow,
    alpine_track,
    alpine_mud,
    gravel,
    sand,
    frontier_sand,
    frontier_cliff,
    frontier_racewall,
    frontier_town,
    frontier_dust,
    dry_ground,
    forest_floor,
    dirt,
    forest_soil,
    forest_litter,
    lava_rope,
    lava_wall,

    fn contrast(m: Material) f32 {
        return switch (m) {
            .grass => 0.76,
            .forest_grass => 0.8,
            .forest_meadow => if (shared.maps.forest.hour == .day) 1 else 0.7,
            .forest_lawn => 0.93,
            .forest_turf => if (shared.maps.forest.hour == .day or shared.terrain.current == .forest_race) 0.95 else 0.62,
            .snow => 0.64,
            .alpine_snow => 0.47,
            .rock_quarry => 1,
            .alpine_track => 0.42,
            .alpine_mud => 1,
            .forest_litter => if (shared.maps.forest.hour == .day) 1 else 0.6,
            .forest_crag => if (shared.maps.forest.hour == .day) 0.62 else 0.5,
            .forest_rock => if (shared.maps.forest.hour == .day) 0.92 else 0.62,
            .sand, .frontier_sand => 0.8,
            .frontier_cliff => 0.5,
            .frontier_town => 0.82,
            .frontier_dust => 0.67,
            .gravel, .dirt, .forest_soil, .dry_ground => 0.9,
            else => 1,
        };
    }

    fn mean(m: Material) [3]f32 {
        return switch (m) {
            .rock_limestone => .{ 0.5511, 0.5473, 0.5368 },
            .lava_rope => .{ 0.269, 0.2606, 0.2544 },
            .lava_wall => .{ 0.2201, 0.2155, 0.2119 },
            .rock_quarry => .{ 0.3898, 0.3882, 0.3802 },
            .rock_mossy => .{ 0.4614, 0.4481, 0.3821 },
            .forest_race_rock => if (shared.maps.forest_race.dusk) .{ 0.285, 0.2843, 0.2772 } else if (shared.maps.forest_race.noon) .{ 0.3832, 0.3822, 0.3726 } else .{ 0.255, 0.2543, 0.248 },
            .forest_rock => .{ 0.2872, 0.2434, 0.1748 },
            .forest_crag => .{ 0.186, 0.1855, 0.184 },
            .forest_turf, .forest_lawn => if (shared.terrain.current == .forest and shared.maps.forest.hour == .day) .{ 0.3775, 0.4282, 0.205 } else .{ 0.3775, 0.4282, 0.1893 },
            .grass, .forest_grass, .forest_meadow => .{ 0.3775, 0.4282, 0.1893 },
            .snow => .{ 0.7806, 0.7865, 0.79 },
            .forest_race_wall => .{ 0.5, 0.5, 0.44 },
            .alpine_snow, .alpine_track => .{ 0.7197, 0.7348, 0.7548 },
            .alpine_mud => .{ 0.583, 0.478, 0.3 },
            .gravel => .{ 0.5727, 0.5125, 0.408 },
            .sand => .{ 0.6461, 0.5844, 0.437 },
            .frontier_cliff => .{ 0.6000, 0.4784, 0.4353 },
            .frontier_racewall => .{ 0.4373, 0.3039, 0.2414 },
            .frontier_town => .{ 0.5746, 0.4292, 0.2857 },
            .frontier_sand => .{ 0.5371, 0.4229, 0.3159 },
            // Compensate for the dry soil scan’s occlusion at 10/15 detail.
            .frontier_dust => .{ 0.532, 0.425, 0.299 },
            .dry_ground => .{ 0.5834, 0.452, 0.3061 },
            .forest_floor => .{ 0.5079, 0.3722, 0.2315 },
            .dirt => .{ 0.7138, 0.5505, 0.3881 },
            .forest_soil => if (shared.maps.forest.hour == .day) .{ 0.7138, 0.5505, 0.3881 } else .{ 1.15, 0.885, 0.63 },
            .forest_litter => if (shared.maps.forest.hour == .day) .{ 0.5079, 0.3722, 0.2315 } else .{ 0.8, 0.55, 0.32 },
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
        .alpine => .{ .rock = .rock_quarry, .grass = .alpine_track, .dirt = .gravel, .sand = .snow, .snow = .alpine_snow, .scree = 3, .ground_tile = 3.4, .macro_mix = 0.08, .ground_normal = 0.34, .rock_tile = 10.5, .rock_normal = 1.12, .grey_rock = 1, .snow_cap = .{ 0.86, 0.89, 0.93, 1 }, .steep = .{ 0.58, 0.79 }, .crunch = 1.14 },
        .desert => .{ .rock = .frontier_cliff, .grass = .frontier_dust, .dirt = .frontier_dust, .sand = .frontier_dust, .snow = .frontier_dust, .rock_tile = 14.25, .ground_tile = 2.45, .keep = 0.02, .rock_normal = if (shared.maps.desert.rain) 0.26 else 0.3, .ground_normal = 0.83, .grey_rock = 1, .scree = 1, .macro_mix = 0.27 },
        .desert_race => .{ .rock = .frontier_racewall, .grass = .frontier_sand, .dirt = .frontier_sand, .sand = .frontier_sand, .snow = .frontier_sand, .rock_tile = 6.5, .ground_tile = 8, .even = .{ 0, 0, 0, 1 } },
        .islands => .{ .rock = .rock_limestone, .grass = .grass, .dirt = .grass, .sand = .sand, .snow = .sand, .scree = 2, .ground_tile = 2.1, .ground_normal = 1.0, .macro_mix = 0.6 },
        // A racing cut exposes the same fractured stone through the scree.
        // Reuse layer zero on the aprons instead of the smooth dirt tile.
        .forest_race => .{ .rock = .forest_race_rock, .grass = if (shared.maps.forest_race.noon) .forest_turf else .grass, .dirt = .forest_floor, .sand = .dirt, .snow = .snow, .rock_tile = 17, .ground_tile = 3.6, .keep = 0.12, .rock_normal = 0.70, .grey_rock = 1, .ground_normal = if (shared.maps.forest_race.noon) 1.2 else 0.65, .macro_mix = if (shared.maps.forest_race.noon) 0.9 else 0.59, .scree = null, .steep = .{ 0.54, 0.76 }, .paint_blur = -0.63 },
        .forest => .{ .rock = .forest_rock, .grass = if (shared.maps.forest.hour == .day) .forest_lawn else .forest_turf, .dirt = if (shared.maps.forest.hour == .day) .dry_ground else .forest_litter, .sand = if (shared.maps.forest.hour == .day) .dry_ground else .forest_soil, .snow = .snow, .rock_tile = 13, .ground_tile = 2.05, .rock_normal = 0.34, .grey_rock = 1, .macro = 0.28, .ground_normal = 0.88, .macro_mix = if (shared.maps.forest.hour == .day) 0.24 else 0.2, .scree = null },
        .construction => .{ .rock = .dry_ground, .grass = .dry_ground, .dirt = .dry_ground, .sand = .dry_ground, .snow = .gravel, .steep = .{ -1.2, 0.3 }, .rock_normal = if (shared.maps.construction.noon) 1.0 else 0.75, .macro_mix = if (shared.maps.construction.noon) 0.45 else 0.25 },
        .japan => .{ .rock = .rock_mossy, .grass = .forest_grass, .dirt = .gravel, .sand = .sand, .snow = .gravel, .pave = .{ 2, 3, 1, 0 }, .ground_tile = 1.3, .ground_normal = 1.05, .macro_mix = 0.2, .crunch = 1.25 },
        .battle_volcano => .{ .rock = .forest_crag, .grass = .forest_turf, .dirt = .lava_rope, .sand = .sand, .snow = .lava_wall, .scree = 1, .rock_tile = 11, .rock_normal = 1, .ground_tile = 3.2, .macro_mix = 0.6, .steep = .{ 0.42, 0.66 } },
        .battle_island => .{ .rock = .rock_limestone, .grass = .forest_turf, .dirt = .dry_ground, .sand = .sand, .snow = .sand },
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
    const set = setFor(if (shared.maps.battle.get(map)) |b| b.look.soil orelse map else map);

    if (texture != 0 and loaded_set != null and std.meta.eql(loaded_set.?, set)) return;

    unload();

    var mats: [max_materials + 1]Material = undefined;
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

    if (!assets.mobile and map == .forest_race) {
        std.debug.assert(count == max_materials);
        mats[count] = .forest_race_wall;
        count += 1;
    }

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
    if (assets.mobile) glTexParameteri(tex_array, 0x84FE, 4) else @import("glproc.zig").surfaceAnisotropy(tex_array);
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
    const file: Material = switch (m) {
        .alpine_track => if (layer == 0) .alpine_snow else m,
        .forest_meadow, .forest_turf, .forest_lawn => if (layer == 0) m else .forest_grass,
        .alpine_mud, .frontier_dust => .dry_ground,
        .frontier_racewall => if (layer == 0) m else .frontier_cliff,
        .forest_soil => .dirt,
        .forest_rock => if (layer == 0) m else .forest_crag,
        .forest_litter => .forest_floor,
        else => m,
    };

    return std.fmt.bufPrint(buf, "textures/terrain/{s}_{c}.{s}", .{ @tagName(file), @as(u8, if (layer == 0) 'a' else 'n'), ext });
}

fn drawn(m: Material) ?ground.Kind {
    if (assets.mobile) return null;

    return switch (m) {
        .alpine_snow, .snow => .snow,
        .alpine_track => .trodden,
        .gravel => .gravel,
        .dry_ground, .alpine_mud, .frontier_dust => .earth,
        .dirt, .forest_soil => .dirt,
        .sand => .sand,
        else => null,
    };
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

        if (drawn(mats[layer / 2]) != null and pixels.len > 0) continue;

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

    var jobs: [max_materials + 1]ground.Job = undefined;
    var wanted: usize = 0;

    for (mats, 0..) |m, k| if (drawn(m)) |kind| {
        jobs[wanted] = .{ .kind = kind, .layer = @intCast(k * 2), .mean = m.mean() };
        wanted += 1;
    };

    if (wanted > 0 and !ground.draw(texture, side, jobs[0..wanted])) return false;

    glBindTexture(tex_array, texture);
    glproc.generateMipmap(tex_array);
    @import("texpack.zig").squeezeArray(texture, side, @intCast(layers));

    return true;
}

fn knob(name: [*:0]const u8, fallback: f32) f32 {
    const spec = std.c.getenv(name) orelse return fallback;

    return std.fmt.parseFloat(f32, std.mem.sliceTo(spec, 0)) catch fallback;
}
