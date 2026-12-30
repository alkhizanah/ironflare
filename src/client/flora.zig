const std = @import("std");
const propart = @import("propart.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const strain = @import("strain.zig");
const mesh = @import("mesh.zig");
const mips = @import("mips.zig");
const settings = @import("settings.zig");
const bigground = @import("bigground.zig");
const campwoods = @import("campwoods.zig");
const render = @import("render.zig");

const battle = shared.maps.battle;
const plants = shared.maps.battle_plants;
const Vec3 = shared.math.Vec3;
const smooth = shared.terrain.smooth;
const gpa = std.heap.c_allocator;

const Species = struct {
    file: []const u8,
    stem: []const u8,
    shapes: usize,
    leaf: []const u8,
    bark: []const u8,
    roots: [8]f32,
    centre: Vec3,
    radius: f32,
    tint: [3]u8 = .{ 255, 255, 255 },
    whole: bool = false,
    snow: f32 = 0,
    only: []const u8 = "",
    wood: [3]u8 = .{ 118, 113, 105 },
    grain: f32 = 0.62,
    old: f32 = 0,
    needled: bool = false,
    vary: f32 = 0,
};

const all_species = [_]Species{
    .{
        .file = "camp/tall",
        .stem = "camptall",
        .shapes = 3,
        .leaf = "needle_leaf",
        .bark = "oak_bark",
        .roots = @splat(0.5),
        .centre = .{ .y = 6.4 },
        .radius = 6.9,
        .only = "forest",
        .wood = .{ 96, 98, 104 },
        .needled = true,
        .vary = 1,
        .tint = .{ 142, 126, 98 },
    },
    .{
        .file = "camp/loose",
        .stem = "camploose",
        .shapes = 2,
        .leaf = "hazel_leaf",
        .bark = "oak_bark",
        .roots = @splat(0.5),
        .centre = .{ .y = 4.2 },
        .radius = 4.9,
        .only = "forest",
        .wood = .{ 108, 102, 98 },
        .vary = 0.5,
        .tint = .{ 142, 134, 104 },
    },
    .{
        .file = "camp/fir",
        .stem = "campfir",
        .shapes = 4,
        .leaf = "needle_leaf",
        .bark = "oak_bark",
        .roots = @splat(0.5),
        .centre = .{ .y = 4.55 },
        .radius = 4.85,
        .only = "forest",
        .wood = .{ 78, 80, 86 },
        .needled = true,
        .vary = 1,
        .tint = .{ 112, 106, 108 },
    },
    .{
        .file = "camp/pine",
        .stem = "camppine",
        .shapes = 3,
        .leaf = "needle_leaf",
        .bark = "oak_bark",
        .roots = @splat(0.5),
        .centre = .{ .y = 4.95 },
        .radius = 5.25,
        .only = "forest",
        .wood = .{ 90, 92, 98 },
        .needled = true,
        .vary = 1,
        .tint = .{ 146, 128, 100 },
    },
    .{
        .file = "camp/sapling",
        .stem = "campsap",
        .shapes = 2,
        .leaf = "needle_leaf",
        .bark = "oak_bark",
        .roots = @splat(0.5),
        .centre = .{ .y = 1.5 },
        .radius = 1.75,
        .only = "forest",
        .wood = .{ 78, 80, 86 },
        .needled = true,
        .vary = 1,
        .tint = .{ 112, 106, 108 },
    },
    .{
        .file = "forest/birch.glb",
        .stem = "campbirch",
        .shapes = 3,
        .leaf = "birch_leaf",
        .bark = "birch_bark",
        .roots = .{ 0.524, 0.501, 0.51, 0.472, 0.495, 0.465, 0.492, 0.485 },
        .centre = .{ .y = 3.5 },
        .radius = 3.85,
        .only = "forest",
        .wood = .{ 214, 210, 202 },
        .vary = 0.6,
        .tint = .{ 116, 108, 94 },
    },
    .{
        .file = "forest/maple.glb",
        .stem = "campalder",
        .shapes = 3,
        .leaf = "hazel_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.540, 0.457, 0.544, 0.414, 0.442, 0.518, 0.549, 0.431 },
        .centre = .{ .y = 3.0 },
        .radius = 3.35,
        .only = "forest",
        .wood = .{ 132, 130, 124 },
        .vary = 0.8,
        .tint = .{ 128, 116, 104 },
    },
    .{
        .file = "forest/oak.glb",
        .stem = "oak",
        .shapes = 6,
        .leaf = "quercus_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.418, 0.496, 0.516, 0.485, 0.459, 0.440, 0.481, 0.559 },
        .centre = .{ .y = 3.35 },
        .radius = 3.75,
        .only = "forest",
        .grain = 1.1,
        .old = 0.14,
        .wood = .{ 122, 124, 122 },
        .vary = 0.7,
        .tint = .{ 150, 146, 116 },
    },
    .{
        .file = "forest/oak.glb",
        .stem = "oak",
        .shapes = 6,
        .leaf = "broad_leaf",
        .bark = "olive_bark",
        .grain = 1.1,
        .old = 0.14,
        .wood = .{ 122, 124, 122 },
        .roots = .{ 0.544, 0.482, 0.506, 0.551, 0.431, 0.452, 0.515, 0.572 },
        .centre = .{ .y = 3.35 },
        .radius = 3.75,
        .only = "battle_volcano",
    },
    .{
        .file = "forest/oak.glb",
        .stem = "oak",
        .shapes = 6,
        .leaf = "quercus_leaf",
        .bark = "olive_bark",
        .grain = 1.1,
        .old = 0.14,
        .wood = .{ 122, 124, 122 },
        .roots = .{ 0.418, 0.496, 0.516, 0.485, 0.459, 0.440, 0.481, 0.559 },
        .centre = .{ .y = 3.35 },
        .radius = 3.75,
        .tint = .{ 236, 238, 214 },
    },
    .{
        .file = "islands/pine.glb",
        .stem = "pine",
        .shapes = 3,
        .leaf = "pine_leaf",
        .bark = "pine_bark",
        .roots = .{ 0.537, 0.516, 0.549, 0.475, 0.526, 0.485, 0.575, 0.468 },
        .centre = .{ .y = 3.55 },
        .radius = 3.85,
    },
    .{
        .file = "islands/cypress.glb",
        .stem = "cypress",
        .shapes = 3,
        .leaf = "cypress_leaf",
        .bark = "cypress_bark",
        .roots = .{ 0.518, 0.52, 0.482, 0.502, 0.489, 0.551, 0.449, 0.476 },
        .centre = .{ .y = 4.05 },
        .radius = 4.15,
    },
    .{
        .file = "islands/olive.glb",
        .stem = "olive",
        .shapes = 3,
        .leaf = "olive_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.45, 0.558, 0.466, 0.488, 0.513, 0.461, 0.502, 0.493 },
        .centre = .{ .y = 2.15 },
        .radius = 3.0,
    },
    .{
        .file = "battle/palm.glb",
        .stem = "palm",
        .shapes = 3,
        .leaf = "palm_leaf",
        .bark = "palm_bark",
        .roots = @splat(0.5),
        .centre = .{ .x = 0.6, .y = 4.4 },
        .radius = 4.5,
        .whole = true,
    },
    .{
        .file = "japan/maple.glb",
        .stem = "maple",
        .shapes = 3,
        .leaf = "maple_leaf",
        .bark = "oak_bark",
        .roots = .{ 0.515, 0.542, 0.479, 0.533, 0.498, 0.504, 0.469, 0.503 },
        .centre = .{ .y = 3.4 },
        .radius = 3.8,
        .tint = .{ 171, 151, 161 },
        .wood = .{ 150, 140, 130 },
    },
    .{
        .file = "japan/tree.glb",
        .stem = "acer",
        .shapes = 3,
        .leaf = "acer_leaf",
        .bark = "oak_bark",
        .roots = .{ 0.545, 0.5, 0.532, 0.49, 0.516, 0.523, 0.525, 0.492 },
        .centre = .{ .y = 3.55 },
        .radius = 4.8,
        .tint = .{ 148, 159, 132 },
        .wood = .{ 162, 148, 132 },
    },
    .{
        .file = "japan/cherry.glb",
        .stem = "cherry",
        .shapes = 3,
        .leaf = "cherry_leaf",
        .bark = "oak_bark",
        .roots = .{ 0.548, 0.571, 0.519, 0.596, 0.508, 0.587, 0.559, 0.599 },
        .centre = .{ .y = 3.4 },
        .radius = 4.1,
        .tint = .{ 215, 198, 207 },
        .wood = .{ 104, 94, 90 },
    },
    .{
        .file = "forest/bush.glb",
        .stem = "bush",
        .shapes = 3,
        .leaf = "hazel_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.540, 0.457, 0.544, 0.414, 0.442, 0.518, 0.549, 0.431 },
        .centre = .{ .x = 0, .y = 0.68, .z = 0 },
        .radius = 1.2,
        .tint = .{ 226, 230, 206 },
    },
    .{
        .file = "islands/shrub.glb",
        .stem = "shrub",
        .shapes = 3,
        .leaf = "olive_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.45, 0.558, 0.466, 0.488, 0.513, 0.461, 0.502, 0.493 },
        .centre = .{ .x = 0, .y = 0.68, .z = 0 },
        .radius = 1.15,
    },
    .{
        .file = "islands/rbush.glb",
        .stem = "shrub",
        .shapes = 3,
        .leaf = "oak_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.474, 0.561, 0.458, 0.493, 0.544, 0.489, 0.442, 0.559 },
        .centre = .{ .x = 0, .y = 0.68, .z = 0 },
        .radius = 1.15,
        .tint = .{ 178, 180, 160 },
    },
    .{
        .file = "islands/bougain.glb",
        .stem = "bougain",
        .shapes = 3,
        .leaf = "bougain_leaf",
        .bark = "olive_bark",
        .roots = .{ 0.586, 0.55, 0.383, 0.506, 0.474, 0.505, 0.508, 0.43 },
        .centre = .{ .x = 0, .y = 1.8, .z = 0.1 },
        .radius = 3.0,
        .tint = .{ 200, 170, 206 },
    },
    .{
        .file = "alpine/spruce.glb",
        .stem = "spruce",
        .shapes = 4,
        .leaf = "spruce_leaf",
        .bark = "pine_bark",
        .roots = .{ 0.505, 0.518, 0.508, 0.503, 0.467, 0.527, 0.498, 0.505 },
        .centre = .{ .x = -0.25, .y = 2.95, .z = -0.15 },
        .radius = 3.45,
        .snow = 0.75,
    },
    .{
        .file = "alpine/pine.glb",
        .stem = "fir",
        .shapes = 3,
        .leaf = "spruce_leaf",
        .bark = "pine_bark",
        .roots = .{ 0.505, 0.518, 0.508, 0.503, 0.467, 0.527, 0.498, 0.505 },
        .centre = .{ .x = 0, .y = 4.5, .z = 0 },
        .radius = 4.75,
        .snow = 0.75,
    },
    .{
        .file = "forest/dead.glb",
        .stem = "dead",
        .shapes = 3,
        .leaf = "spruce_leaf",
        .bark = "oak_bark",
        .wood = .{ 150, 148, 144 },
        .roots = .{ 0.505, 0.518, 0.508, 0.503, 0.467, 0.527, 0.498, 0.505 },
        .centre = .{ .y = 2.7 },
        .radius = 2.95,
        .snow = 0.6,
        .only = "battle_fjord",
    },
    .{
        .file = "alpine/dwarf.glb",
        .stem = "dwarf",
        .shapes = 3,
        .leaf = "spruce_leaf",
        .bark = "pine_bark",
        .roots = .{ 0.505, 0.518, 0.508, 0.503, 0.467, 0.527, 0.498, 0.505 },
        .centre = .{ .y = 0.6 },
        .radius = 1.35,
        .snow = 0.75,
    },
};

const max_shapes = 6;
const mesh_levels = 4;
const card_level = mesh_levels;
const level_n = mesh_levels + 1;
const edges = [mesh_levels]f32{ 15, 38, 85, 200 };
const fade_share: f32 = 0.16;
const reach: f32 = 2600;

const Detail = struct { share: f32, grow: f32, long: usize, wide: usize, twig: f32, round: f32 = 0.6, sag: f32 = 0.2, sides: [4]usize, skip: usize, open: bool = false, stem: bool = false };

const details = [mesh_levels]Detail{
    .{ .share = 1, .grow = 1, .long = 3, .wide = 2, .twig = 0, .sides = .{ 18, 12, 7, 4 }, .skip = 1 },
    .{ .share = 0.86, .grow = 1.07, .long = 2, .wide = 1, .twig = 0.011, .sides = .{ 11, 8, 5, 3 }, .skip = 1 },
    .{ .share = 0.45, .grow = 1.42, .long = 1, .wide = 1, .round = 0.9, .twig = 0.022, .sides = .{ 7, 5, 3, 3 }, .skip = 2 },
    .{ .share = 0.22, .grow = 1.95, .long = 1, .wide = 1, .round = 1.4, .twig = 0.045, .sides = .{ 5, 4, 3, 3 }, .skip = 3 },
};

const shade_look: Detail = .{ .share = 0.55, .grow = 1.3, .long = 1, .wide = 1, .round = 0.9, .twig = 0.022, .sides = .{ 7, 5, 3, 3 }, .skip = 2, .open = true };

const needle_details = [mesh_levels]Detail{
    .{ .share = 1, .grow = 1, .long = 2, .wide = 2, .twig = 0, .round = 0.8, .sag = 0.16, .sides = .{ 14, 9, 5, 3 }, .skip = 1 },
    .{ .share = 0.90, .grow = 1.05, .long = 1, .wide = 1, .twig = 0.008, .round = 0.9, .sides = .{ 9, 7, 4, 3 }, .skip = 1 },
    .{ .share = 0.56, .grow = 1.27, .long = 1, .wide = 1, .round = 1.1, .twig = 0.018, .sides = .{ 6, 5, 3, 3 }, .skip = 2 },
    .{ .share = 0.30, .grow = 1.62, .long = 1, .wide = 1, .round = 1.5, .twig = 0.04, .sides = .{ 5, 4, 3, 3 }, .skip = 3 },
};

const frond_details = [mesh_levels]Detail{
    .{ .share = 1, .grow = 1, .long = 6, .wide = 4, .twig = 0, .sides = .{ 20, 20, 20, 20 }, .skip = 1 },
    .{ .share = 1, .grow = 1, .long = 3, .wide = 2, .twig = 0, .sides = .{ 11, 11, 11, 11 }, .skip = 2 },
    .{ .share = 1, .grow = 1, .long = 2, .wide = 2, .twig = 0, .sides = .{ 7, 7, 7, 7 }, .skip = 4 },
    .{ .share = 1, .grow = 1, .long = 1, .wide = 1, .twig = 0, .sides = .{ 5, 5, 5, 5 }, .skip = 8 },
};

const fern_look: Detail = .{ .share = 1, .grow = 1, .long = 5, .wide = 2, .twig = 0, .sag = 0.62, .sides = .{ 3, 3, 3, 3 }, .skip = 1 };
const fern_species: Species = .{ .file = "", .stem = "fern", .shapes = 1, .leaf = "fern_leaf", .bark = "olive_bark", .roots = .{ 0.502, 0.51, 0.476, 0.491, 0.485, 0.515, 0.522, 0.49 }, .centre = .{}, .radius = 1 };

const Node = extern struct { p: [3]i16 align(1), r: u16 align(1), parent: u16 align(1), ao: u8, pad: u8 };
const Leaf = extern struct { p: [3]i16 align(1), d: [3]i8, n: [3]i8, o: [3]i8, s: u8, ao: u8, tile: u8, rank: u8, pad: u8 };

const Shape = struct { levels: [mesh_levels]?rl.Model = @splat(null), shade: ?rl.Model = null, albedo: rl.Texture2D = std.mem.zeroes(rl.Texture2D), relief: rl.Texture2D = std.mem.zeroes(rl.Texture2D) };
const Stand = struct { shapes: [max_shapes]Shape = @splat(.{}), n: usize = 0, leaf: [2]rl.Texture2D = @splat(std.mem.zeroes(rl.Texture2D)), bark: [2]rl.Texture2D = @splat(std.mem.zeroes(rl.Texture2D)) };

const Draft = struct { species: u8, shape: u8, looks: usize = 0, parts: [mesh_levels + 1][2]rl.Mesh = undefined };
const Tree = struct { m: [16]f32, species: u8, shape: u8 };
const Cell = struct { start: u32 = 0, count: u32 = 0, low: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, high: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 } };
const Order = struct { gap: f32, cell: u32 };
const Bin = struct { start: u32 = 0, count: u32 = 0 };

const cell_size: f32 = 40;
const across = 60;

var stands: [all_species.len]Stand = @splat(.{});
var trees: []Tree = &.{};
var cells: []Cell = &.{};
var seen: []Order = &.{};
var stage: [][16]f32 = &.{};
var levels_of: []u8 = &.{};
var vbos: [3]c_uint = @splat(0);
var vbo_now: usize = 0;
var card: ?rl.Model = null;
var ready = false;
var broken = false;
var asked = false;

pub fn off() bool {
    if (!on or (shared.terrain.current != .battle_island and !gardens())) return true;
    // Keep the unbounded botanical study available to artists. Normal play
    // uses the budgeted GLBs, including their authored distance LODs.
    if (!asked and ((strain.weak and shared.terrain.current != .forest) or std.c.getenv("DF_PHONEMODELS") != null or (std.c.getenv("DF_RICHFLORA") == null and !gardens()))) broken = true;

    asked = true;

    return broken;
}
var drafts: [all_species.len * max_shapes]Draft = undefined;
var draft_n: usize = 0;
var draft_next: std.atomic.Value(usize) = .init(0);
var crew: [6]?std.Thread = @splat(null);
pub var triangles: u64 = 0;

pub const on = !assets.mobile;

fn speciesOf(file: []const u8) ?usize {
    for (all_species, 0..) |s, i| {
        if (s.only.len > 0 and !std.mem.eql(u8, s.only, @tagName(shared.terrain.current))) continue;
        if (std.mem.eql(u8, s.file, file)) return i;
    }

    return null;
}

pub fn gardens() bool {
    return shared.terrain.current == .japan or shared.terrain.current == .forest;
}

pub fn owns(info: shared.props.Info) bool {
    return !off() and (battle.current() != null or gardens()) and (speciesOf(info.file) != null or camped(info.file) != null);
}

const Mix = struct { fir: f32 = 0, pine: f32 = 0, sapling: bool = false, trio: bool = false };

fn camped(file: []const u8) ?Mix {
    if (shared.terrain.current != .forest) return null;
    if (std.mem.eql(u8, file, "forest/pine.glb")) return .{ .fir = 0.62, .pine = 0.38 };
    if (std.mem.eql(u8, file, "forest/pines.glb")) return .{ .fir = 0.55, .pine = 0.45, .trio = true };
    if (std.mem.eql(u8, file, "forest/young.glb")) return .{ .sapling = true };

    return null;
}

fn campRoots(out: *std.ArrayList(Root), mix: Mix, m: rl.Matrix) !void {
    if (mix.sapling) return out.append(gpa, rooted(m, speciesOf("camp/sapling").?));

    const lofty = campwoods.pinery(m.m12, m.m14);
    const loose = !mix.trio and @abs(m.m12 + 32) < 0.5 and @abs(m.m14 - 52) < 0.5;
    const fir = speciesOf("camp/fir").?;
    const pine = speciesOf(if (loose) "camp/loose" else if (lofty or jitter(m.m12, m.m14, 8) < 0.4) "camp/tall" else "camp/pine").?;
    const share = if (m.m13 > 18) 0 else if (loose) 1 else if (lofty) 0.85 else mix.pine;
    const spots = [3][3]f32{ .{ 0, 0.03, 1 }, .{ -1.35, 0.75, 0.80 }, .{ 1.15, -0.85, 0.64 } };

    for (spots[0..if (mix.trio) 3 else 1], 0..) |s, k| {
        var one = m;

        one.m12 += (m.m0 * s[0] + m.m8 * s[1]);
        one.m14 += (m.m2 * s[0] + m.m10 * s[1]);

        if (k > 0) {
            const old = @sqrt(m.m0 * m.m0 + m.m1 * m.m1 + m.m2 * m.m2);

            one.m13 = @min(one.m13, shared.terrain.height(one.m12, one.m14) - 0.05 * old);
        }

        inline for (.{ "m0", "m1", "m2", "m4", "m5", "m6", "m8", "m9", "m10" }) |f| @field(one, f) *= s[2];

        try out.append(gpa, rooted(one, if (jitter(one.m12, one.m14, 7) < share) pine else fir));
    }
}

fn standing(m: rl.Matrix) ?rl.Matrix {
    if (shared.terrain.current != .forest or @max(@abs(m.m12), @abs(m.m14)) < 76) return m;

    const size = @sqrt(m.m0 * m.m0 + m.m1 * m.m1 + m.m2 * m.m2);
    const at = campwoods.settle(m.m12, m.m14, size) orelse return null;
    const p = campwoods.treeFoot(at[0], at[1]);
    var moved = m;

    moved.m12 = p.x;
    moved.m13 = p.y - 0.3 * size;
    moved.m14 = p.z;

    return moved;
}

fn camper(p: campwoods.Plant) ?Root {
    return rooted(mesh.transform(.{ .x = p.x, .y = p.y, .z = p.z }, mesh.Basis.yawed(p.yaw), p.scale), speciesOf(p.file) orelse return null);
}

fn jitter(x: f32, z: f32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

const Sheet = struct {
    pos: std.ArrayList(f32) = .empty,
    nrm: std.ArrayList(f32) = .empty,
    uvs: std.ArrayList(f32) = .empty,
    col: std.ArrayList(u8) = .empty,
    idx: std.ArrayList(u16) = .empty,

    fn vertex(s: *Sheet, p: Vec3, n: Vec3, u: f32, v: f32, c: [4]u8) !void {
        try s.pos.appendSlice(gpa, &.{ p.x, p.y, p.z });
        try s.nrm.appendSlice(gpa, &.{ n.x, n.y, n.z });
        try s.uvs.appendSlice(gpa, &.{ u, v });
        try s.col.appendSlice(gpa, &c);
    }

    fn count(s: *const Sheet) usize {
        return s.pos.items.len / 3;
    }

    fn quad(s: *Sheet, a: usize, b: usize, c: usize, d: usize) !void {
        for ([_]usize{ a, b, c, a, c, d }) |k| try s.idx.append(gpa, @intCast(k));
    }

    fn keep(comptime T: type, list: *std.ArrayList(T)) ?[*]T {
        const to: [*]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(list.items.len * @sizeOf(T))) orelse return null));

        @memcpy(to[0..list.items.len], list.items);
        list.deinit(gpa);

        return to;
    }

    fn finish(s: *Sheet) rl.Mesh {
        var m = std.mem.zeroes(rl.Mesh);

        m.vertexCount = @intCast(s.count());
        m.triangleCount = @intCast(s.idx.items.len / 3);
        m.vertices = keep(f32, &s.pos) orelse null;
        m.normals = keep(f32, &s.nrm) orelse null;
        m.texcoords = keep(f32, &s.uvs) orelse null;
        m.colors = keep(u8, &s.col) orelse null;
        m.indices = keep(u16, &s.idx) orelse null;

        return m;
    }
};

fn unpack3(v: [3]i8) Vec3 {
    return .{ .x = @as(f32, @floatFromInt(v[0])) / 127, .y = @as(f32, @floatFromInt(v[1])) / 127, .z = @as(f32, @floatFromInt(v[2])) / 127 };
}

fn place(v: [3]i16) Vec3 {
    return .{ .x = @as(f32, @floatFromInt(v[0])) / 2048, .y = @as(f32, @floatFromInt(v[1])) / 2048, .z = @as(f32, @floatFromInt(v[2])) / 2048 };
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255);
}

fn parted(p: Vec3) bool {
    const a = @sin(p.x * 2.3 + 1.7 * @sin(p.z * 1.6 + 0.4));
    const b = @sin(p.z * 2.5 + 1.5 * @sin(p.x * 1.9 + 2.1));
    const c = @sin(p.y * 2.1 + p.x * 0.9 - p.z * 0.7);

    return a + b + 0.8 * c > 0.35;
}

fn leaves(list: []align(1) const Leaf, look: Detail, roots: [8]f32) !rl.Mesh {
    var s: Sheet = .{};
    const used: usize = @intFromFloat(@as(f32, @floatFromInt(list.len)) * look.share);

    for (list[0..used], 0..) |l, i| {
        if (look.open and parted(place(l.p))) continue;

        const y = unpack3(l.d).normalize();
        const n = unpack3(l.n).normalize();
        const x = y.cross(n).normalize();
        const out = unpack3(l.o).normalize();
        const size = @as(f32, @floatFromInt(l.s)) / 255 * look.grow;
        const tile: usize = l.tile & 7;
        const flip: f32 = if (i % 2 == 0) 1 else -1;
        const root = place(l.p).sub(y.scale(size * (look.grow - 1) * 0.32));
        const first = s.count();
        const phase = byte(jitter(root.x, root.z, 3));
        const bright = byte(0.5 + (jitter(root.x, root.y, 5) - 0.5) * 0.6 / look.round);

        for (0..look.long + 1) |j| {
            const t = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(look.long));

            for (0..look.wide + 1) |k| {
                const across_t = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(look.wide));
                const w = across_t - roots[tile];
                const sag = -look.sag * t * t + (if (look.wide > 1) -0.5 * w * w else -0.06);
                const p = root.add(y.scale(size * t)).add(x.scale(size * w * flip)).add(n.scale(size * sag));
                const round = out.scale(look.round).add(n.scale(0.6)).add(x.scale(w * flip * 0.54 / look.round)).add(y.scale((t - 0.4) * 0.6)).normalize();
                const u = (@as(f32, @floatFromInt(tile % 4)) + 0.006 + across_t * 0.988) / 4;
                const v = (@as(f32, @floatFromInt(tile / 4)) + 0.994 - t * 0.988) / 2;
                const ao = @as(f32, @floatFromInt(l.ao)) / 255;

                try s.vertex(p, round, u, v, .{ byte(ao * (0.82 + 0.3 * t)), byte(t), phase, bright });
            }
        }

        const row = look.wide + 1;

        for (0..look.long) |j| {
            for (0..look.wide) |k| {
                const a = first + j * row + k;

                try s.quad(a, a + 1, a + row + 1, a + row);
            }
        }
    }

    return s.finish();
}

const Spot = struct { p: Vec3, r: f32, ao: f32 };
const relief_side = 256;

fn depthAt(relief: ?[]const u8, u: f32, v: f32) f32 {
    const map = relief orelse return 0;
    const x: usize = @intFromFloat(@mod(u, 1) * (relief_side - 0.001));
    const y: usize = @intFromFloat(@mod(v, 1) * (relief_side - 0.001));

    return @as(f32, @floatFromInt(map[y * relief_side + x])) / 255 - 0.5;
}

fn radiusOf(node: anytype) f32 {
    return @as(f32, @floatFromInt(node.r)) / 32768;
}

fn wood(nodes: []align(1) const Node, look: Detail, tone: [3]u8, weft: f32, relief: ?[]const u8) !rl.Mesh {
    var s: Sheet = .{};
    const n = nodes.len;
    const next = try gpa.alloc(u32, n);

    defer gpa.free(next);

    @memset(next, 0);

    for (1..n) |i| {
        const up: usize = nodes[i].parent;

        if (next[up] == 0 or nodes[i].r > nodes[next[up]].r) next[up] = @intCast(i);
    }

    for (1..n) |i| {
        const from: usize = nodes[i].parent;

        if (from != 0 and next[from] == i) continue;
        if (radiusOf(nodes[i]) < look.twig) continue;

        const trunk = from == 0;
        const thick = radiusOf(nodes[i]);
        const origin = place(nodes[from].p);
        const host = radiusOf(nodes[from]);
        const dense = trunk and relief != null and look.long > 2;
        var spots: [1400]Spot = undefined;
        var len: usize = 1;
        var at: usize = i;
        var step: usize = 0;

        spots[0] = .{ .p = origin, .r = if (trunk) thick else @min(thick, host) * 0.5, .ao = @as(f32, @floatFromInt(nodes[from].ao)) / 255 };

        while (at != 0 and len + 6 < spots.len) {
            const node = nodes[at];
            const r = radiusOf(node);
            const p = place(node.p);
            const ao = @as(f32, @floatFromInt(node.ao)) / 255;
            const ahead = next[at];
            const last = ahead == 0 or (radiusOf(nodes[ahead]) < look.twig and !(trunk and look.stem));
            const away = p.sub(origin).length();

            step += 1;

            const close = !trunk and away < host * 0.9;
            const wanted = last or step <= 3 or step % look.skip == 0 or (trunk and p.y < 0.9 and look.skip < 3);

            if (wanted and (!close or last)) {
                if (!trunk and len == 1) {
                    const heading = p.sub(origin).normalize();

                    spots[len] = .{ .p = origin.add(heading.scale(@min(host * 0.9, away * 0.95))), .r = @min(r * 1.5, @max(host * 0.96, r)), .ao = ao };
                    len += 1;
                }

                const swell = if (trunk) 1 else 1 + 0.42 * @exp(-@max(away - host, 0) / (thick * 1.3));

                if (dense and p.y < 1.45) {
                    const before = spots[len - 1];

                    for (1..3) |k| {
                        const t = @as(f32, @floatFromInt(k)) / 3;

                        spots[len] = .{ .p = before.p.add(p.sub(before.p).scale(t)), .r = before.r + (r - before.r) * t, .ao = before.ao + (ao - before.ao) * t };
                        len += 1;
                    }
                }

                spots[len] = .{ .p = p, .r = if (last) r * 0.6 else @min(r * swell, @max(host * 0.96, r)), .ao = ao };
                len += 1;
            }

            if (last) break;

            at = ahead;
        }

        if (len < 2) continue;

        const sides = if (dense) 56 else look.sides[if (thick > 0.09) 0 else if (thick > 0.045) 1 else if (thick > 0.018) 2 else 3];
        const wraps = @max(1, @round(thick * std.math.tau / weft));
        const pitch = std.math.clamp(thick * std.math.tau / wraps, 0.24, weft);
        var side: Vec3 = .{ .x = 1 };
        var along: f32 = jitter(origin.x, origin.z + thick, 9);

        for (spots[0..len], 0..) |spot, k| {
            const p = spot.p;
            const dir = spots[@min(k + 1, len - 1)].p.sub(spots[k -| 1].p).normalize();

            side = side.sub(dir.scale(side.dot(dir)));
            if (side.length() < 0.05) side = dir.cross(.{ .z = 1 });
            side = side.normalize();

            const turn = dir.cross(side);
            const first = s.count();
            const ao = 0.35 + 0.65 * @sqrt(spot.ao);
            const foot = std.math.clamp(1 - p.y / 0.8, 0, 1);
            const deep: f32 = if (dense) 0.05 * std.math.clamp((1.4 - p.y) / 0.4, 0, 1) else 0;

            if (k > 0) along += p.sub(spots[k - 1].p).length() / pitch;

            for (0..sides + 1) |c| {
                const share = @as(f32, @floatFromInt(c)) / @as(f32, @floatFromInt(sides));
                const angle = share * std.math.tau;
                const out = side.scale(@cos(angle)).add(turn.scale(@sin(angle)));
                const bulge = 1 + foot * foot * (0.20 * @sin(angle * 5 + 0.7) + 0.10 * @sin(angle * 3 + 2.1)) + (if (thick > 0.09) 0.04 * @sin(angle * 3 + p.y * 2.3) else 0);
                const shade = ao * (0.55 + 0.45 * smooth(-0.1, 0.5, p.y));
                const u = share * wraps;

                try s.vertex(p.add(out.scale(spot.r * bulge + deep * depthAt(relief, u, along))), out, u, along, .{ tone[0], tone[1], tone[2], byte(shade) });
            }

            if (k > 0) {
                const prior = first - (sides + 1);

                for (0..sides) |c| try s.quad(prior + c, first + c, first + c + 1, prior + c + 1);
            }
        }
    }

    return s.finish();
}

fn pair(bark: rl.Mesh, leaf: rl.Mesh, stand: *const Stand, tint: [3]u8) rl.Model {
    var model = std.mem.zeroes(rl.Model);

    model.transform = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 };
    model.meshCount = 2;
    model.materialCount = 2;
    model.meshes = @ptrCast(@alignCast(rl.MemAlloc(2 * @sizeOf(rl.Mesh))));
    model.materials = @ptrCast(@alignCast(rl.MemAlloc(2 * @sizeOf(rl.Material))));
    model.meshMaterial = @ptrCast(@alignCast(rl.MemAlloc(2 * @sizeOf(c_int))));
    model.meshes[0] = bark;
    model.meshes[1] = leaf;

    for (0..2) |i| rl.UploadMesh(&model.meshes[i], false);

    for (0..2) |i| {
        model.meshMaterial[i] = @intCast(i);
        model.materials[i] = rl.LoadMaterialDefault();
        if (i == 1) model.materials[i].maps[0].color = .{ .r = tint[0], .g = tint[1], .b = tint[2], .a = 255 };
        model.materials[i].maps[0].texture = if (i == 0) stand.bark[0] else stand.leaf[0];
        model.materials[i].maps[@intCast(rl.MATERIAL_MAP_NORMAL)].texture = if (i == 0) stand.bark[1] else stand.leaf[1];
    }

    mesh.dropCpu(model);

    return model;
}

const Pic = struct {
    path: [512]u8 = undefined,
    name: []const u8 = "",
    tail: []const u8 = "",
    image: rl.Image = std.mem.zeroes(rl.Image),
    texture: rl.Texture2D = std.mem.zeroes(rl.Texture2D),
    worker: ?std.Thread = null,

    fn sheet(p: *const Pic) bool {
        return std.mem.endsWith(u8, p.name, "_leaf");
    }
};

var pics: [64]Pic = @splat(.{});
var pic_n: usize = 0;

fn wantPicture(name: []const u8, tail: []const u8) void {
    for (pics[0..pic_n]) |p| {
        if (std.mem.eql(u8, p.name, name) and std.mem.eql(u8, p.tail, tail)) return;
    }

    if (pic_n == pics.len) return;

    const p = &pics[pic_n];
    var sub: [128]u8 = undefined;

    p.* = .{ .name = name, .tail = tail };
    _ = assets.file(&p.path, std.fmt.bufPrint(&sub, "flora/{s}{s}", .{ name, tail }) catch return);
    pic_n += 1;
    p.worker = std.Thread.spawn(.{}, readPicture, .{p}) catch null;

    if (p.worker == null) readPicture(p);
}

fn readPicture(p: *Pic) void {
    const at: [*:0]const u8 = @ptrCast(&p.path);

    p.image = rl.LoadImage(at);

    if (p.image.data == null) return;

    const cut = p.sheet() and std.mem.endsWith(u8, p.tail, ".png");

    if (cut) rl.ImageFormat(&p.image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);

    rl.ImageMipmaps(&p.image);

    if (cut) evenCover(&p.image, 115, !std.mem.eql(u8, p.name, "cherry_leaf"));
}

fn grain(x: usize, y: usize, side: usize, cells_n: usize, salt: u32) f32 {
    const t = (@as(f32, @floatFromInt(x % side)) + 0.5) / @as(f32, @floatFromInt(side)) * @as(f32, @floatFromInt(cells_n));
    const v = (@as(f32, @floatFromInt(y % side)) + 0.5) / @as(f32, @floatFromInt(side)) * @as(f32, @floatFromInt(cells_n));
    const ox: f32 = @floatFromInt(x / side * cells_n);
    const oy: f32 = @floatFromInt(y / side * cells_n);
    const a = @floor(t - 0.5);
    const b = @floor(v - 0.5);
    const f = smooth(0, 1, t - 0.5 - a);
    const g = smooth(0, 1, v - 0.5 - b);
    const top = std.math.lerp(jitter(ox + a, oy + b, salt), jitter(ox + a + 1, oy + b, salt), f);
    const low = std.math.lerp(jitter(ox + a, oy + b + 1, salt), jitter(ox + a + 1, oy + b + 1, salt), f);

    return std.math.lerp(top, low, g);
}

fn ragged(part: []u8, w: usize, level: usize) void {
    const side = w / 4;

    if (side < 8) return;

    const force: f32 = switch (level) {
        2 => 0.35,
        3 => 0.7,
        else => 1,
    };

    for (0..part.len / 4) |k| {
        const px = part[k * 4 ..][0..4];

        if (px[3] < 8) continue;

        const x = k % w;
        const y = k / w;
        const n = 0.55 * grain(x, y, side, 7, 31) + 0.45 * grain(x, y, side, 13, 47) - 0.5;
        const light = 1 + force * 1.5 * (0.5 * grain(x, y, side, 6, 71) + 0.5 * grain(x, y, side, 13, 93) - 0.5);

        for (px[0..3]) |*c| c.* = @intFromFloat(std.math.clamp(@as(f32, @floatFromInt(c.*)) * light, 0, 255));

        px[3] = @intFromFloat(std.math.clamp(@as(f32, @floatFromInt(px[3])) + force * 420 * n, 0, 255));
    }
}

fn evenCover(image: *rl.Image, cut_at: usize, rough: bool) void {
    const pixels: [*]u8 = @ptrCast(image.data);
    var w: usize = @intCast(image.width);
    var h: usize = @intCast(image.height);
    var at: usize = 0;
    var share: f32 = 0;

    for (0..@intCast(image.mipmaps)) |level| {
        const count = w * h;
        const part = pixels[at..][0 .. count * 4];

        if (rough and level > 1) ragged(part, w, level);

        var tally: [256]u32 = @splat(0);

        for (0..count) |k| tally[part[k * 4 + 3]] += 1;

        var cut: usize = 256;
        var above: u32 = 0;

        if (level == 0) {
            for (tally[cut_at..]) |n| above += n;
            share = @as(f32, @floatFromInt(above)) / @as(f32, @floatFromInt(count));
        } else if (@min(w, h) >= 4) {
            const need = share * @as(f32, @floatFromInt(count));

            while (cut > 15 and @as(f32, @floatFromInt(above)) < need) {
                cut -= 1;
                above += tally[cut];
            }

            const gain = @as(f32, @floatFromInt(cut_at)) / @as(f32, @floatFromInt(cut));

            for (0..count) |k| part[k * 4 + 3] = @intFromFloat(@min(@as(f32, @floatFromInt(part[k * 4 + 3])) * gain, 255));
        }

        at += count * 4;
        w = @max(1, w / 2);
        h = @max(1, h / 2);
    }
}

fn picture(name: []const u8, tail: []const u8) rl.Texture2D {
    for (pics[0..pic_n]) |*p| {
        if (!std.mem.eql(u8, p.name, name) or !std.mem.eql(u8, p.tail, tail)) continue;

        if (p.worker) |worker| worker.join();

        p.worker = null;

        if (p.image.data != null) {
            p.texture = rl.LoadTextureFromImage(p.image);
            rl.UnloadImage(p.image);
            p.image = std.mem.zeroes(rl.Image);
            rl.SetTextureFilter(p.texture, rl.TEXTURE_FILTER_ANISOTROPIC_8X);
            if (p.sheet()) mips.limit(p.texture, 5);
            rl.SetTextureWrap(p.texture, if (p.sheet()) rl.TEXTURE_WRAP_CLAMP else rl.TEXTURE_WRAP_REPEAT);
        }

        return p.texture;
    }

    return std.mem.zeroes(rl.Texture2D);
}

fn heights(name: []const u8) ?rl.Image {
    var sub: [128]u8 = undefined;
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(&sub, "flora/{s}_h.png", .{name}) catch return null);

    if (!rl.FileExists(path.ptr)) return null;

    const image = rl.LoadImage(path.ptr);

    if (image.data == null) return null;
    if (image.width == relief_side and image.height == relief_side and image.format == rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) return image;

    rl.UnloadImage(image);

    return null;
}

fn wantSpecies(s: Species) void {
    wantPicture(s.leaf, ".png");
    wantPicture(s.leaf, "_n.jpg");
    wantPicture(s.bark, ".jpg");
    wantPicture(s.bark, "_n.jpg");
}

pub fn prepare() void {
    if (off()) return;
    if (battle.current() == null and !gardens()) return;

    var used: [all_species.len]bool = @splat(false);

    for (shared.world.placements) |p| used[speciesOf(shared.props.info(p.kind).file) orelse continue] = true;

    if (shared.terrain.current == .forest) {
        for (all_species, 0..) |s, i| {
            if (std.mem.eql(u8, s.only, "forest")) used[i] = true;
        }
    }

    draftAll(used);

    if (battle.current() != null) {
        wantSpecies(fern_species);
        wantPicture("litter_leaf", ".png");
        wantPicture("litter_leaf", "_n.jpg");
    }
}

fn draftAll(used: [all_species.len]bool) void {
    draft_n = 0;
    draft_next.store(0, .monotonic);

    for (all_species, used, 0..) |s, wanted, i| {
        if (!wanted or stands[i].n > 0) continue;

        wantSpecies(s);

        for (0..s.shapes) |k| {
            drafts[draft_n] = .{ .species = @intCast(i), .shape = @intCast(k) };
            draft_n += 1;
        }
    }

    for (&crew) |*worker| {
        if (draft_n > 0) worker.* = std.Thread.spawn(.{}, draftSome, .{}) catch null;
    }
}

fn draftSome() void {
    while (true) {
        const at = draft_next.fetchAdd(1, .monotonic);

        if (at >= draft_n) return;

        sketch(&drafts[at]) catch {};
    }
}

fn finishDrafts() void {
    draftSome();

    for (&crew) |*worker| {
        if (worker.*) |thread| thread.join();

        worker.* = null;
    }
}

fn sketch(d: *Draft) !void {
    const s = all_species[d.species];
    var sub: [128]u8 = undefined;
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, try std.fmt.bufPrint(&sub, "flora/{s}{d}.flora", .{ s.stem, d.shape }));
    var size: c_int = 0;
    const data = rl.LoadFileData(path.ptr, &size);

    if (data == null) return;

    defer rl.UnloadFileData(data);

    const plant = split(data[0..@intCast(size)]) orelse return;
    const height = heights(s.bark);

    defer if (height) |image| rl.UnloadImage(image);

    const relief: ?[]const u8 = if (height) |image| @as([*]const u8, @ptrCast(image.data))[0 .. relief_side * relief_side] else null;

    for ((if (s.whole) frond_details else if (s.needled) needle_details else details) ++ [_]Detail{if (s.whole) frond_details[1] else shade_look}, 0..) |look, level| {
        var tall = look;

        tall.stem = s.vary > 0;
        d.parts[level] = .{ try wood(plant.nodes, tall, s.wood, s.grain, relief), try leaves(plant.cards, look, s.roots) };
        d.looks = level + 1;
    }
}

fn raise(d: *Draft) bool {
    const s = all_species[d.species];
    const stand = &stands[d.species];

    if (d.looks != mesh_levels + 1) return false;

    stand.leaf = .{ picture(s.leaf, ".png"), picture(s.leaf, "_n.jpg") };
    stand.bark = .{ picture(s.bark, ".jpg"), picture(s.bark, "_n.jpg") };

    if (stand.leaf[0].id == 0 or stand.bark[0].id == 0) return false;

    const shape = &stand.shapes[d.shape];

    for (&d.parts, 0..) |*part, level| {
        const model = pair(part[0], part[1], stand, s.tint);

        if (level == mesh_levels) shape.shade = model else shape.levels[level] = model;
    }

    stand.n = @max(stand.n, d.shape + 1);

    return true;
}

pub fn fern() ?rl.Model {
    if (off()) return null;

    const s = fern_species;

    wantPicture(s.leaf, ".png");
    wantPicture(s.leaf, "_n.jpg");
    wantPicture(s.bark, ".jpg");
    wantPicture(s.bark, "_n.jpg");

    const stand: Stand = .{ .leaf = .{ picture(s.leaf, ".png"), picture(s.leaf, "_n.jpg") }, .bark = .{ picture(s.bark, ".jpg"), picture(s.bark, "_n.jpg") } };

    if (stand.leaf[0].id == 0) return null;

    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, "flora/fern0.flora");
    var size: c_int = 0;
    const data = rl.LoadFileData(path.ptr, &size);

    if (data == null) return null;

    defer rl.UnloadFileData(data);

    const plant = split(data[0..@intCast(size)]) orelse return null;
    const model = pair(wood(plant.nodes, fern_look, s.wood, 0.62, null) catch return null, leaves(plant.cards, fern_look, s.roots) catch return null, &stand, s.tint);

    return model;
}

fn flat(s: *Sheet, at: Vec3, turn: f32, size: f32, tile: usize, cuts: usize, tilt: Vec3, curl: f32) !void {
    const x: Vec3 = (Vec3{ .x = @cos(turn), .y = tilt.x, .z = @sin(turn) }).normalize();
    const y: Vec3 = (Vec3{ .x = -@sin(turn), .y = tilt.z, .z = @cos(turn) }).normalize();
    const n = y.cross(x).normalize();
    const first = s.count();
    const tone = [4]u8{ 215, 0, byte(jitter(at.x, at.z, 3)), byte(0.5 + (jitter(at.x, at.z, 5) - 0.5) * 0.7) };

    for (0..cuts + 1) |j| {
        const b = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(cuts));

        for (0..cuts + 1) |k| {
            const a = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(cuts));
            const rise = curl * ((a - 0.5) * (a - 0.5) + (b - 0.5) * (b - 0.5) * 0.6);
            const p = at.add(x.scale((a - 0.5) * size)).add(y.scale((b - 0.5) * size)).add(n.scale(rise * size));

            try s.vertex(p, n.sub(x.scale((a - 0.5) * curl)).normalize(), (@as(f32, @floatFromInt(tile % 4)) + 0.01 + a * 0.98) / 4, (@as(f32, @floatFromInt(tile / 4)) + 0.99 - b * 0.98) / 2, tone);
        }
    }

    for (0..cuts) |j| {
        for (0..cuts) |k| {
            const q = first + j * (cuts + 1) + k;

            try s.quad(q, q + 1, q + cuts + 2, q + cuts + 1);
        }
    }
}

fn stick(s: *Sheet, salt: u32) !void {
    const x = (jitter(0.3, 0.7, salt) - 0.5) * 0.8;
    const z = (jitter(0.1, 0.9, salt) - 0.5) * 0.8;
    var turn = jitter(0.5, 0.2, salt) * std.math.tau;
    const long = 0.16 + 0.3 * jitter(0.8, 0.4, salt);
    const thick = 0.004 + 0.006 * jitter(0.2, 0.6, salt);
    var p: Vec3 = .{ .x = x, .y = 0.012, .z = z };
    const first = s.count();

    for (0..4) |j| {
        const dir: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const r = thick * (1 - 0.22 * @as(f32, @floatFromInt(j)));

        for (0..5) |c| {
            const angle = @as(f32, @floatFromInt(c)) / 4 * std.math.tau;
            const out = (Vec3{ .y = 1 }).scale(@cos(angle)).add((Vec3{ .x = -dir.z, .z = dir.x }).scale(@sin(angle)));

            try s.vertex(p.add(out.scale(r)), out, @as(f32, @floatFromInt(c)) / 16, @as(f32, @floatFromInt(j)) * 0.2, .{ 104, 96, 88, 210 });
        }

        if (j > 0) {
            for (0..4) |c| try s.quad(first + (j - 1) * 5 + c, first + j * 5 + c, first + j * 5 + c + 1, first + (j - 1) * 5 + c + 1);
        }

        p = p.add(dir.scale(long / 3)).add(.{ .y = 0.012 * (jitter(p.x, p.z, salt) - 0.4) });
        turn += (jitter(p.z, p.x, salt) - 0.5) * 0.7;
    }
}

pub const litter_sets = 3;

pub fn litter(set: usize, near: bool) ?rl.Model {
    if (off()) return null;

    wantPicture("litter_leaf", ".png");
    wantPicture("litter_leaf", "_n.jpg");
    wantPicture("olive_bark", ".jpg");
    wantPicture("olive_bark", "_n.jpg");

    const stand: Stand = .{ .leaf = .{ picture("litter_leaf", ".png"), picture("litter_leaf", "_n.jpg") }, .bark = .{ picture("olive_bark", ".jpg"), picture("olive_bark", "_n.jpg") } };

    if (stand.leaf[0].id == 0) return null;

    var cards: Sheet = .{};
    var sticks: Sheet = .{};
    const salt: u32 = @intCast(set * 100 + 11);

    for (0..7) |k| {
        const key = salt + @as(u32, @intCast(k)) * 7;
        const roll = jitter(0.4, 0.6, key + 1);
        const tile: usize = if (k < 4) @intFromFloat(roll * 2.999) else if (k == 4) 3 else if (k == 5) 4 else 5;
        const size = if (tile == 4) 0.3 + 0.25 * roll else if (tile == 5) 0.35 else 0.55 + 0.3 * roll;

        flat(&cards, .{ .x = (jitter(0.1, 0.2, key) - 0.5) * 0.9, .y = 0.016 + 0.005 * @as(f32, @floatFromInt(k)), .z = (jitter(0.3, 0.1, key) - 0.5) * 0.9 }, jitter(0.7, 0.3, key) * std.math.tau, size, tile, 1, .{}, 0) catch return null;
    }

    if (near) {
        for (0..14) |k| {
            const key = salt + 60 + @as(u32, @intCast(k)) * 5;

            flat(&cards, .{ .x = (jitter(0.1, 0.2, key) - 0.5) * 0.95, .y = 0.035 + 0.03 * jitter(0.6, 0.2, key), .z = (jitter(0.3, 0.1, key) - 0.5) * 0.95 }, jitter(0.7, 0.3, key) * std.math.tau, 0.06 + 0.05 * jitter(0.9, 0.3, key), 6 + k % 2, 2, .{ .x = (jitter(0.2, 0.8, key) - 0.5) * 0.9, .z = (jitter(0.8, 0.8, key) - 0.5) * 0.9 }, 0.35 + 0.6 * jitter(0.5, 0.5, key)) catch return null;
        }
    }

    for (0..if (near) 4 else 1) |k| stick(&sticks, salt + 200 + @as(u32, @intCast(k))) catch return null;

    const model = pair(sticks.finish(), cards.finish(), &stand, .{ 255, 255, 255 });

    return model;
}

const Plant = struct { nodes: []align(1) const Node, cards: []align(1) const Leaf };

fn split(bytes: []const u8) ?Plant {
    if (bytes.len < 12 or !std.mem.eql(u8, bytes[0..4], "FLR1")) return null;

    const node_n = std.mem.readInt(u32, bytes[4..8], .little);
    const leaf_n = std.mem.readInt(u32, bytes[8..12], .little);

    return .{
        .nodes = std.mem.bytesAsSlice(Node, bytes[12..][0 .. node_n * @sizeOf(Node)]),
        .cards = std.mem.bytesAsSlice(Leaf, bytes[12 + node_n * @sizeOf(Node) ..][0 .. leaf_n * @sizeOf(Leaf)]),
    };
}

const frames = 8;
const frame_px = 128;

fn frameDir(ix: usize, iy: usize) Vec3 {
    const ex = @as(f32, @floatFromInt(ix)) / (frames - 1) * 2 - 1;
    const ey = @as(f32, @floatFromInt(iy)) / (frames - 1) * 2 - 1;
    const px = (ex + ey) / 2;
    const pz = (ex - ey) / 2;

    return (Vec3{ .x = px, .y = 1 - @abs(px) - @abs(pz), .z = pz }).normalize();
}

const bake_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexColor;
    \\uniform mat4 mvp;
    \\out vec2 uv;
    \\out vec3 normal;
    \\out vec4 tint;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    normal = vertexNormal;
    \\    tint = vertexColor;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;
const bake_fs =
    \\#version 330
    \\in vec2 uv;
    \\in vec3 normal;
    \\in vec4 tint;
    \\uniform sampler2D texture0;
    \\uniform vec2 kind;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec4 t = texture(texture0, uv);
    \\    if (t.a < 0.4) discard;
    \\    if (kind.x < 0.5) finalColor = vec4(t.rgb * (kind.y > 0.5 ? vec3(0.65 + 0.70 * tint.a) : vec3(0.8)), 1.0);
    \\    else finalColor = vec4(normalize(normal) * 0.5 + 0.5, max(kind.y > 0.5 ? tint.r : tint.r * 0.5, 0.02));
    \\}
;
const shrink_fs =
    \\#version 330
    \\in vec2 fragTexCoord;
    \\uniform sampler2D texture0;
    \\uniform float solid;
    \\out vec4 finalColor;
    \\void main() {
    \\    ivec2 p = ivec2(gl_FragCoord.xy) * 2;
    \\    vec4 s = vec4(0.0);
    \\    float w = 0.0;
    \\    for (int i = 0; i < 4; i++) {
    \\        vec4 t = texelFetch(texture0, p + ivec2(i & 1, i >> 1), 0);
    \\        float k = t.a > 0.004 ? 1.0 : 0.0;
    \\        s += t * k;
    \\        w += k;
    \\    }
    \\    if (w < 0.5) {
    \\        float best = 1e9;
    \\        for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
    \\            vec4 t = texelFetch(texture0, p + ivec2(x, y) * 7, 0);
    \\            float d = float(x * x + y * y);
    \\            if (t.a > 0.004 && d < best) { best = d; s = t; }
    \\        }
    \\        finalColor = solid > 0.5 ? s : vec4(best < 1e8 ? s.rgb : vec3(0.16, 0.22, 0.09), 0.0);
    \\        return;
    \\    }
    \\    s /= w;
    \\    finalColor = solid > 0.5 ? s : vec4(s.rgb, w * 0.25);
    \\}
;

var bake_sh: ?rl.Shader = null;
var shrink_sh: ?rl.Shader = null;

const Cut = struct { small: rl.RenderTexture = std.mem.zeroes(rl.RenderTexture), image: rl.Image = std.mem.zeroes(rl.Image), worker: ?std.Thread = null };

fn trim(cut: *Cut) void {
    rl.ImageMipmaps(&cut.image);
    evenCover(&cut.image, 115, false);
}

fn bakeCards(list: []const Draft) void {
    const cuts = gpa.alloc(Cut, list.len) catch return;

    defer gpa.free(cuts);

    for (cuts) |*cut| cut.* = .{};

    const big = rl.LoadRenderTexture(frames * frame_px * 2, frames * frame_px * 2);

    if (big.id == 0) return;

    defer rl.UnloadRenderTexture(big);

    const lag = 8;

    for (0..list.len + lag) |i| {
        if (i < list.len) cuts[i].small = bakeCard(big, all_species[list[i].species], &stands[list[i].species].shapes[list[i].shape]);
        if (i >= lag) readCard(&cuts[i - lag]);
    }

    for (list, cuts) |d, *cut| {
        if (cut.worker) |worker| worker.join();
        if (cut.image.data == null) continue;

        const t = rl.LoadTextureFromImage(cut.image);

        rl.UnloadImage(cut.image);
        rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
        mips.limit(t, 4);
        stands[d.species].shapes[d.shape].albedo = t;
    }
}

fn readCard(cut: *Cut) void {
    if (cut.small.id == 0) return;

    cut.image = rl.LoadImageFromTexture(cut.small.texture);
    rl.UnloadRenderTexture(cut.small);

    if (cut.image.data == null) return;

    rl.ImageFormat(&cut.image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
    cut.worker = std.Thread.spawn(.{}, trim, .{cut}) catch null;

    if (cut.worker == null) trim(cut);
}

fn bakeCard(big: rl.RenderTexture, s: Species, shape: *Shape) rl.RenderTexture {
    var out = std.mem.zeroes(rl.RenderTexture);
    const model = shape.levels[2] orelse return out;
    const side = frames * frame_px;

    if (bake_sh == null) bake_sh = gfx.shader(bake_vs, bake_fs);
    if (shrink_sh == null) shrink_sh = rl.LoadShaderFromMemory(null, shrink_fs);

    const sh = bake_sh.?;
    const kind_loc = rl.GetShaderLocation(sh, "kind");

    for (0..2) |pass| {
        rl.BeginTextureMode(big);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthTest();
        rlgl.rlDisableColorBlend();
        rlgl.rlDisableBackfaceCulling();

        for (0..frames * frames) |f| {
            const dir = frameDir(f % frames, f / frames);
            const right = if (dir.y > 0.999) Vec3{ .x = 1 } else (Vec3{ .y = 1 }).cross(dir).normalize();
            const up = dir.cross(right);
            const c = s.centre;
            const k = 1 / s.radius;

            rlgl.rlViewport(@intCast(f % frames * frame_px * 2), @intCast(f / frames * frame_px * 2), frame_px * 2, frame_px * 2);

            const mvp: rl.Matrix = .{
                .m0 = right.x * k,
                .m4 = right.y * k,
                .m8 = right.z * k,
                .m12 = -right.dot(c) * k,
                .m1 = up.x * k,
                .m5 = up.y * k,
                .m9 = up.z * k,
                .m13 = -up.dot(c) * k,
                .m2 = -dir.x * k,
                .m6 = -dir.y * k,
                .m10 = -dir.z * k,
                .m14 = dir.dot(c) * k,
                .m15 = 1,
            };

            for (0..2) |m| {
                var material = model.materials[m];
                const flags = [2]f32{ @floatFromInt(pass), @floatFromInt(m) };

                material.shader = sh;
                rl.SetShaderValue(sh, kind_loc, &flags, rl.SHADER_UNIFORM_VEC2);
                rlgl.rlMatrixMode(rlgl.RL_PROJECTION);
                rlgl.rlLoadIdentity();
                rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);
                rlgl.rlLoadIdentity();
                rl.DrawMesh(model.meshes[m], material, mvp);
            }
        }

        rlgl.rlEnableBackfaceCulling();
        rlgl.rlEnableColorBlend();
        rlgl.rlDisableDepthTest();
        rl.EndTextureMode();

        const small = rl.LoadRenderTexture(side, side);

        if (small.id == 0) return out;

        const solid: f32 = @floatFromInt(pass);

        rl.SetShaderValue(shrink_sh.?, rl.GetShaderLocation(shrink_sh.?, "solid"), &solid, rl.SHADER_UNIFORM_FLOAT);
        rl.BeginTextureMode(small);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
        rl.BeginShaderMode(shrink_sh.?);
        rlgl.rlDisableColorBlend();
        rl.DrawTexturePro(big.texture, .{ .x = 0, .y = 0, .width = side * 2, .height = side * 2 }, .{ .x = 0, .y = 0, .width = side, .height = side }, .{ .x = 0, .y = 0 }, 0, rl.WHITE);
        rl.EndShaderMode();
        rlgl.rlEnableColorBlend();
        rl.EndTextureMode();

        if (pass == 1) {
            var form = small.texture;

            rl.GenTextureMipmaps(&form);
            rl.SetTextureFilter(form, rl.TEXTURE_FILTER_TRILINEAR);
            rl.SetTextureWrap(form, rl.TEXTURE_WRAP_CLAMP);
            mips.limit(form, 4);
            rlgl.rlUnloadFramebuffer(small.id);
            shape.relief = form;

            continue;
        }

        out = small;
    }

    return out;
}

fn column(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / cell_size) + across / 2, 0, across - 1));
}

var old_from: [all_species.len]f32 = @splat(1e9);

fn rankScales(roots: []const Root) void {
    for (all_species, 0..) |s, kind| {
        old_from[kind] = 1e9;

        if (s.old == 0) continue;

        var tally: [256]u32 = @splat(0);
        var total: f32 = 0;

        for (roots) |*t| {
            if (t.kind != kind) continue;

            tally[@intFromFloat(std.math.clamp(scaleOf(&t.m) * 64, 0, 255))] += 1;
            total += 1;
        }

        var above: f32 = 0;
        var step: usize = 256;

        while (step > 0 and above < total * s.old) {
            step -= 1;
            above += @floatFromInt(tally[step]);
        }

        old_from[kind] = @as(f32, @floatFromInt(step)) / 64;
    }
}

fn shapeAt(kind: usize, roll: f32, scale: f32) u8 {
    const n: f32 = @floatFromInt(stands[kind].n);

    if (all_species[kind].old == 0 or n < 2) return @intFromFloat(roll * n * 0.9999);
    if (scale >= old_from[kind]) return 0;

    return @intFromFloat(1 + roll * (n - 1) * 0.9999);
}

const Root = struct { m: [16]f32, kind: u8 };

fn rooted(m: rl.Matrix, kind: usize) Root {
    return .{ .m = .{ m.m0, m.m1, m.m2, all_species[kind].snow, m.m4, m.m5, m.m6, 0.02 + 0.96 * jitter(m.m12, m.m14, 1), m.m8, m.m9, m.m10, if (all_species[kind].vary == 0) 0 else -all_species[kind].vary * (0.01 + 0.99 * jitter(m.m12, m.m14, 6)), m.m12, m.m13, m.m14, 1 }, .kind = @intCast(kind) };
}

fn gatherRoots(scenery: ?*const propart.Props) std.ArrayList(Root) {
    var out: std.ArrayList(Root) = .empty;

    if (gardens()) {
        const p = scenery orelse return out;

        for (&p.slots, 0..) |*slot, i| {
            if (slot.count == 0) continue;

            const file = shared.props.info(@fromBackingInt(@intCast(i))).file;

            if (camped(file)) |mix| {
                for (slot.all[0..slot.count]) |m| campRoots(&out, mix, standing(m) orelse continue) catch return out;

                continue;
            }

            const kind = speciesOf(file) orelse continue;

            for (slot.all[0..slot.count]) |m| out.append(gpa, rooted(standing(m) orelse continue, kind)) catch return out;
        }

        if (shared.terrain.current == .forest) {
            const more = campwoods.gather(gpa);

            defer gpa.free(more);

            for (more) |plant| out.append(gpa, camper(plant) orelse continue) catch return out;
        }

        return out;
    }

    for (plants.list.items) |p| {
        const kind = speciesOf(shared.props.info(shared.props.localKind(p.kind)).file) orelse continue;

        out.append(gpa, rooted(mesh.transform(p.pos, mesh.Basis.yawed(p.yaw), p.scale), kind)) catch return out;
    }

    return out;
}

pub fn load(scenery: ?*const propart.Props) void {
    if (ready or off()) return;
    if (battle.current() == null and !gardens()) return;

    var roots = gatherRoots(scenery);

    defer roots.deinit(gpa);

    if (roots.items.len == 0) return;

    const started = rl.GetTime();

    if (draft_n == 0) {
        var used: [all_species.len]bool = @splat(false);

        for (roots.items) |t| used[t.kind] = true;

        draftAll(used);
    }

    finishDrafts();

    const drafted = rl.GetTime();

    for (drafts[0..draft_n]) |*d| {
        if (raise(d)) continue;

        std.debug.print("flora {s}{d} did not load, {d} meshes\n", .{ all_species[d.species].stem, d.shape, d.looks });
        broken = true;
        draft_n = 0;

        return;
    }

    const raised = rl.GetTime();

    bakeCards(drafts[0..draft_n]);
    draft_n = 0;

    const carded = rl.GetTime();

    rankScales(roots.items);

    const total = roots.items.len;

    trees = gpa.alloc(Tree, total) catch return;
    stage = gpa.alloc([16]f32, total * 2) catch return;
    cells = gpa.alloc(Cell, across * across) catch return;
    seen = gpa.alloc(Order, across * across) catch return;

    for (cells) |*c| c.* = .{};
    for (roots.items) |t| cells[column(t.m[14]) * across + column(t.m[12])].count += 1;

    var at: u32 = 0;

    for (cells) |*c| {
        c.start = at;
        at += c.count;
        c.count = 0;
    }

    for (roots.items) |t| {
        const c = &cells[column(t.m[14]) * across + column(t.m[12])];
        const pos: Vec3 = .{ .x = t.m[12], .y = t.m[13], .z = t.m[14] };
        const wide = all_species[t.kind].radius * scaleOf(&t.m);

        trees[c.start + c.count] = .{
            .m = t.m,
            .species = t.kind,
            .shape = shapeAt(t.kind, jitter(pos.x, pos.z, 2), scaleOf(&t.m)),
        };
        c.count += 1;
        c.low = .{ .x = @min(c.low.x, pos.x - wide), .y = @min(c.low.y, pos.y), .z = @min(c.low.z, pos.z - wide) };
        c.high = .{ .x = @max(c.high.x, pos.x + wide), .y = @max(c.high.y, pos.y + wide * 2), .z = @max(c.high.z, pos.z + wide) };
    }

    for (&vbos) |*v| v.* = rlgl.rlLoadVertexBuffer(null, @intCast(stage.len * 64), true);

    if (card == null) card = cardModel();

    ready = true;
    std.debug.print("flora {d} trees in {d:.0} ms (meshes {d:.0}, upload {d:.0}, cards {d:.0})\n", .{ total, (rl.GetTime() - started) * 1000, (drafted - started) * 1000, (raised - drafted) * 1000, (carded - raised) * 1000 });
}

fn cardModel() ?rl.Model {
    var s: Sheet = .{};

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } }) |c| s.vertex(.{ .x = c[0], .y = c[1] }, .{ .y = 1 }, c[0] * 0.5 + 0.5, c[1] * 0.5 + 0.5, .{ 255, 0, 0, 128 }) catch return null;
    s.quad(0, 1, 2, 3) catch return null;

    var m = s.finish();

    rl.UploadMesh(&m, false);

    return rl.LoadModelFromMesh(m);
}

pub fn unload() void {
    if (!on) return;

    gpa.free(trees);
    gpa.free(stage);
    gpa.free(cells);
    gpa.free(seen);
    trees = &.{};
    stage = &.{};
    cells = &.{};
    seen = &.{};

    for (&vbos) |*v| {
        if (v.* != 0) rlgl.rlUnloadVertexBuffer(v.*);

        v.* = 0;
    }

    ready = false;
}

const Pick = struct { level: u8, blend: f32 };

fn zoomOf(fovy: f32) f32 {
    const wide = @tan(render.base_fov * std.math.pi / 360) / @tan(fovy * std.math.pi / 360);

    return 1 + std.math.clamp(wide - 1, 0, 3) * smooth(1.3, 2, wide);
}

fn pick(gap: f32, size: f32, zoom: f32) Pick {
    const d = gap / (size * zoom);

    for (edges, 0..) |edge, level| {
        if (d >= edge) continue;

        const from = edge * (1 - fade_share);

        return .{ .level = @intCast(level), .blend = if (d <= from) 0 else (d - from) / (edge - from) };
    }

    return .{ .level = card_level, .blend = 0 };
}

const bin_n = all_species.len * max_shapes * level_n;

fn binOf(tree: *const Tree, level: usize) usize {
    return (level * all_species.len + tree.species) * max_shapes + tree.shape;
}

fn nearer(_: void, a: Order, b: Order) bool {
    return a.gap < b.gap;
}

fn scaleOf(m: *const [16]f32) f32 {
    return m[5];
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!on or r.phase == .shadow) return;
    if (!ready) load(null);
    if (!ready) return;

    var seen_n: usize = 0;

    for (cells, 0..) |*c, i| {
        if (c.count == 0) continue;

        const half = c.high.sub(c.low).scale(0.5);
        const middle = c.low.add(half);

        if (!gfx.sphereVisible(middle, half.length())) continue;

        seen[seen_n] = .{ .gap = middle.sub(eye).length() - half.length(), .cell = @intCast(i) };
        seen_n += 1;
    }

    std.mem.sort(Order, seen[0..seen_n], {}, nearer);

    const lean: f32 = if (strain.weak) 0.5 else 1;
    const zoom = if (shared.terrain.current == .forest) zoomOf(r.cam_fovy) else 1;
    var bins: [bin_n]Bin = @splat(.{});
    var placed: [bin_n]u32 = @splat(0);

    for (0..2) |pass| {
        for (seen[0..seen_n]) |o| {
            const c = &cells[o.cell];

            for (trees[c.start..][0..c.count]) |*tree| {
                const s = &all_species[tree.species];
                const scale = scaleOf(&tree.m);
                const middle: Vec3 = .{ .x = tree.m[12], .y = tree.m[13] + s.centre.y * scale, .z = tree.m[14] };
                const gap = middle.sub(eye).length();

                if (gap > reach or !gfx.sphereVisible(middle, s.radius * scale)) continue;

                const want = pick(gap - 0.5 * s.radius * scale, std.math.clamp(s.radius * scale / 8.6, 0.3, 1.25) * settings.view_dist * lean, zoom);
                const near = binOf(tree, want.level);
                const tiny = 1 - smooth(gap * 0.0022 / zoom, gap * 0.0034 / zoom, s.radius * scale);

                if (tiny >= 1) continue;

                if (pass == 0) {
                    bins[near].count += 1;
                    if (want.blend > 0) bins[binOf(tree, want.level + 1)].count += 1;

                    continue;
                }

                const blend = std.math.clamp(want.blend, 0.004, 0.996);
                const slot = &stage[bins[near].start + placed[near]];

                slot.* = tree.m;
                placed[near] += 1;

                if (tiny > 0) slot[15] = 1 - std.math.clamp(tiny, 0.004, 0.996);
                if (want.blend <= 0) continue;

                slot[15] = 1 - blend;

                const far = binOf(tree, want.level + 1);
                const other = &stage[bins[far].start + placed[far]];

                other.* = tree.m;
                other[15] = blend - 1;
                placed[far] += 1;
            }
        }

        if (pass == 0) {
            var at: u32 = 0;

            for (&bins) |*b| {
                b.start = at;
                at += b.count;
            }

            if (at == 0) return;
        }
    }

    const used = bins[bin_n - 1].start + bins[bin_n - 1].count;

    vbo_now = (vbo_now + 1) % vbos.len;
    gfx.stream(vbos[vbo_now], stage.ptr, used * 64);
    triangles = 0;
    r.setSway(1);
    r.setMatId(-1);
    r.setLayered(0);
    r.flora_zoom = zoom;
    r.floraOn();

    const saved = gfx.clock;

    defer gfx.clock = saved;

    gfx.clock = saved orelse @floatCast(rl.GetTime());
    r.flora_lay = 1;
    rlgl.rlColorMask(false, false, false, false);
    drawBins(r, &bins, .cutout);
    rlgl.rlColorMask(true, true, true, true);
    r.flora_lay = 0;
    drawBins(r, &bins, .opaque_mesh);
    glDepthFunc(0x0202);
    glDepthMask(0);
    drawBins(r, &bins, .cutout);
    glDepthFunc(0x0203);
    glDepthMask(1);
    r.floraOff();
    r.setSway(0);
}

extern fn glDepthFunc(func: c_uint) callconv(.c) void;
extern fn glDepthMask(flag: u8) callconv(.c) void;

fn drawBins(r: *gfx.Renderer, bins: *const [bin_n]Bin, part: gfx.Renderer.PropSurface) void {
    for (bins, 0..) |b, i| {
        if (b.count == 0) continue;

        const level = i / (all_species.len * max_shapes);
        const kind = i / max_shapes % all_species.len;
        const shape = &stands[kind].shapes[i % max_shapes];

        if (level == card_level) {
            if (part == .cutout) drawCard(r, kind, shape, b);

            continue;
        }

        const model = shape.levels[level] orelse continue;

        r.drawPropRange(model, vbos[vbo_now], b.start, b.count, true, part, true, null);

        if (r.flora_lay == 0) triangles += @as(u64, @intCast(model.meshes[if (part == .cutout) 1 else 0].triangleCount)) * b.count;
    }
}

fn drawCard(r: *gfx.Renderer, kind: usize, shape: *const Shape, b: Bin) void {
    const s = &all_species[kind];
    var model = card orelse return;
    var maps: [12]rl.MaterialMap = @splat(std.mem.zeroes(rl.MaterialMap));
    var material = model.materials[0];

    maps[0] = .{ .texture = shape.albedo, .color = .{ .r = s.tint[0], .g = s.tint[1], .b = s.tint[2], .a = 255 }, .value = 0 };
    maps[@intCast(rl.MATERIAL_MAP_NORMAL)] = .{ .texture = shape.relief, .color = rl.WHITE, .value = 0 };
    material.maps = &maps;
    model.materials = @ptrCast(&material);
    r.floraCard(.{ s.centre.x, s.centre.y, s.centre.z, s.radius });
    r.drawPropRange(model, vbos[vbo_now], b.start, b.count, true, .all, true, null);
    r.floraCard(null);

    if (r.flora_lay == 0) triangles += 2 * b.count;
}

const lots = all_species.len * max_shapes;

fn casts(tree: *const Tree, eye: Vec3, outer: f32) bool {
    if (shared.terrain.current == .forest and @max(@abs(tree.m[12]), @abs(tree.m[14])) > 104) return false;

    const dx = tree.m[12] - eye.x;
    const dz = tree.m[14] - eye.z;

    return dx * dx + dz * dz <= outer * outer;
}

pub fn cast(r: *gfx.Renderer, eye: Vec3, outer: f32) void {
    if (!on) return;
    if (!ready) load(null);
    if (!ready) return;

    var counts: [lots]u32 = @splat(0);
    var starts: [lots]u32 = undefined;

    for (trees) |*tree| {
        if (!casts(tree, eye, outer)) continue;

        counts[@as(usize, tree.species) * max_shapes + tree.shape] += 1;
    }

    var used: u32 = 0;

    for (&starts, counts) |*start, count| {
        start.* = used;
        used += count;
    }

    if (used == 0) return;

    var next = starts;

    for (trees) |*tree| {
        if (!casts(tree, eye, outer)) continue;
        const lot = @as(usize, tree.species) * max_shapes + tree.shape;
        const slot = &stage[next[lot]];

        slot.* = tree.m;

        for ([_]usize{ 3, 7, 11 }) |k| slot[k] = 0;

        slot[15] = 1;
        next[lot] += 1;
    }

    vbo_now = (vbo_now + 1) % vbos.len;
    rlgl.rlUpdateVertexBuffer(vbos[vbo_now], stage.ptr, @intCast(used * 64), 0);

    for (starts, counts, 0..) |start, count, lot| {
        if (count == 0) continue;

        const kind = lot / max_shapes;

        r.drawPropRange(stands[kind].shapes[lot % max_shapes].shade.?, vbos[vbo_now], start, count, true, .all, false, null);
    }
}
