const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const models = @import("models.zig");
const settings = @import("settings.zig");

const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const maps = shared.maps;
const kit = @import("undergrowth_kit.zig");
const E = kit.E;
const gpa = std.heap.page_allocator;

const Pick = struct { e: E, w: f32 = 1, lo: f32 = 0.8, hi: f32 = 1.15 };

const Bed = struct { mix: []const Pick = &.{}, full: f32 = 0 };

const Garden = struct {
    foot: Bed = .{},
    paved: Bed = .{},
    verge: Bed = .{},
    cliff: Bed = .{},
    tree: Bed = .{},
    rock: Bed = .{},
    edge: Bed = .{},
    bank: Bed = .{},
    open: Bed = .{},
    clump: Clump = .{},
    soil: [5]f32 = .{ 1, 1, 0, 0.35, 0 },
    pace: f32 = 1.3,
    steep: f32 = 1.05,
    dry: f32 = 0.2,
};

const Clump = struct { big: []const Pick = &.{}, small: []const Pick = &.{}, low: []const Pick = &.{}, step: f32 = 0 };

const Swap = struct { file: []const u8, mix: []const Pick, tall: f32 = 1 };

const cell: f32 = 0.5;
const fine = 4;

var list: std.ArrayList(world.Placement) = .empty;
var swaps: []const Swap = &.{};
pub var first: usize = props.kind_capacity;

pub fn replacement(name: []const u8) ?[]const u8 {
    if (first == props.kind_capacity) return null;

    if (terrain.current == .islands) {
        if (std.mem.eql(u8, name, "islands/bush")) return "undergrowth/maquis_b";
        if (std.mem.eql(u8, name, "islands/rbush")) return "undergrowth/maquis_a";
        if (std.mem.eql(u8, name, "islands/shrub")) return "undergrowth/oliveshoot_a";
    }
    if (terrain.current == .desert and std.mem.eql(u8, name, "frontier/shrub")) return "undergrowth/rabbit_b";

    return null;
}

pub fn extra() []const world.Placement {
    return list.items;
}

pub fn tint(model: rl.Model, info: props.Info) bool {
    if (assets.mobile or first == props.kind_capacity or model.materialCount != 3) return false;

    const name = info.file[0..info.file.len -| 4];
    const plant = if (std.mem.startsWith(u8, name, "undergrowth/")) name else replacement(name) orelse return false;

    const stem: [3]u8 = switch (terrain.current) {
        .forest => .{ 146, 144, 131 },
        .forest_race => .{ 112, 114, 108 },
        .battle_island => .{ 150, 151, 145 },
        .battle_volcano => .{ 134, 136, 128 },
        .islands => .{ 192, 185, 164 },
        .desert => .{ 213, 191, 163 },
        .desert_race => .{ 181, 166, 148 },
        else => .{ 154, 151, 144 },
    };
    const leaf: [3]u8 = switch (terrain.current) {
        .islands => if (std.mem.startsWith(u8, plant, "undergrowth/maquis_"))
            .{ 207, 210, 187 }
        else if (std.mem.startsWith(u8, plant, "undergrowth/oliveshoot_"))
            .{ 209, 216, 201 }
        else
            stem,
        .desert_race => if (std.mem.startsWith(u8, plant, "undergrowth/straw_"))
            .{ 193, 174, 147 }
        else
            stem,
        .desert => if (std.mem.startsWith(u8, plant, "undergrowth/sage_"))
            .{ 194, 200, 194 }
        else if (std.mem.startsWith(u8, plant, "undergrowth/rabbit_"))
            .{ 198, 195, 171 }
        else if (std.mem.startsWith(u8, plant, "undergrowth/straw_"))
            .{ 220, 202, 176 }
        else
            stem,
        .forest => .{ 128, 116, 104 },
        .forest_race => if (std.mem.startsWith(u8, plant, "undergrowth/cogon_"))
            .{ 143, 132, 114 }
        else if (std.mem.startsWith(u8, plant, "undergrowth/hazel_"))
            .{ 123, 113, 128 }
        else
            .{ 119, 116, 127 },
        else => stem,
    };

    model.materials[1].maps[0].color = .{ .r = stem[0], .g = stem[1], .b = stem[2], .a = 255 };
    model.materials[2].maps[0].color = .{ .r = leaf[0], .g = leaf[1], .b = leaf[2], .a = 255 };

    const tuft = std.mem.startsWith(u8, plant, "undergrowth/straw_") or std.mem.startsWith(u8, plant, "undergrowth/cogon_");
    const sheltered = racing() or (terrain.current == .islands and tuft);
    const root: f32 = if (terrain.current == .desert_race)
        (if (tuft) 0.52 else 0.70)
    else if (tuft) 0.39 else 0.64;
    const lift: f32 = if (terrain.current == .forest and settings.map_detail < settings.max_map_detail) 153 else 0;

    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        if (model.meshMaterial[i] != 2 or part.colors == null or part.vertexCount <= 4) continue;

        // Bake shelter near the root into each LOD. Model-space heights
        // keep the gradient independent of instance scale and camera distance.
        const vertices: usize = @intCast(part.vertexCount);
        var crown: f32 = 0.05;
        if (sheltered and part.vertices != null) {
            for (0..vertices) |v| crown = @max(crown, part.vertices[v * 3 + 1]);
        }

        for (0..vertices) |v| {
            const rgb = part.colors[v * 4 ..][0..3];
            const rise = if (sheltered and part.vertices != null) terrain.smooth(0.04, 0.72, part.vertices[v * 3 + 1] / crown) else 1;
            const open = std.math.lerp(root, 1, rise);

            for (rgb, [3]f32{ 1.08, 1.14, 1.36 }) |*channel, bounce| {
                const painted: f32 = @floatFromInt(channel.*);
                const dark = 1 - painted / 255;
                const light = painted + lift * dark * dark * dark;
                const shade = 1 - light / 255;

                channel.* = @intFromFloat(light * open * (1 + bounce * shade * shade) + 0.5);
            }
        }

        rl.UpdateMeshBuffer(part, 3, part.colors, part.vertexCount * 4, 0);
    }

    return true;
}

pub fn dress(pl: world.Placement) world.Placement {
    if (swaps.len == 0) return pl;

    const file = std.mem.sliceTo(props.info(pl.kind).file, 0);

    if (terrain.current == .forest and std.mem.eql(u8, file, "forest/lily.glb") and maps.forest.dry(pl.pos.x, pl.pos.z, 0.2)) return grounded(pl);

    for (swaps) |s| {
        if (!std.mem.eql(u8, s.file, file)) continue;

        const p = choose(s.mix, spot(pl.pos.x, pl.pos.z, 3));
        const was = props.info(pl.kind).max[1] * pl.scale * s.tall;
        const now = kit.table[@backingInt(p.e)].max[1];
        var out = pl;

        out.kind = kit.kindOf(p.e);
        out.scale = std.math.clamp(was / now, 0.55, 1.35) * (0.9 + 0.2 * spot(pl.pos.x, pl.pos.z, 4));
        if (terrain.current == .desert_race) out.pos.y -= 0.05 * out.scale;

        return out;
    }

    return pl;
}

fn grounded(pl: world.Placement) world.Placement {
    var out = pl;

    out.kind = kit.kindOf(if (spot(pl.pos.x, pl.pos.z, 5) < 0.6) .dock_b else .dock_a);
    out.pos.y = terrain.height(pl.pos.x, pl.pos.z) - 0.05;
    out.scale = 0.6 + 0.4 * spot(pl.pos.x, pl.pos.z, 6);

    return out;
}

pub fn prepare() void {
    list.clearRetainingCapacity();
    swaps = &.{};
    first = props.kind_capacity;

    if (assets.mobile or std.c.getenv("DF_PHONEMODELS") != null) return;

    for ([_][*:0]const u8{ "DF_GROUNDGEN", "DF_LITFILE", "DF_LIGHTBAKE", "DF_PROBEBAKE", "DF_SEENGEN" }) |name| {
        if (std.c.getenv(name) != null) return;
    }

    const garden = gardenOf() orelse return;
    const map = maps.current() orelse return;

    if (!kit.install(map.props)) return;

    first = kit.first();
    swaps = swapsOf();

    if (arena() and models.ground_extent <= 0) return;

    var g: Grower = .{ .garden = garden, .thin = if (settings.map_detail == 0) 0.35 else if (settings.map_detail == 1) 0.7 else 1 };

    if (!g.begin()) return;

    defer g.end();

    g.reserve();
    if (racing()) {
        g.roadside();
    } else {
        g.anchors();
        g.clumps();
        g.sweep();
        if (terrain.current == .desert and maps.stage == null) g.mineVerge();
        if (terrain.current == .islands and maps.stage == null) g.meadowEdges();
    }

    if (arena() or racing()) shadeRoots();
}

fn shadeRoots() void {
    var texture = models.ground_map orelse return;
    const n = models.ground_n;

    if (n == 0 or models.ground_extent <= 0) return;

    const density = @as(f32, @floatFromInt(n)) / (2 * models.ground_extent);
    const shadow = gpa.alloc(u8, n * n) catch return;
    defer gpa.free(shadow);
    @memset(shadow, 0);

    for ([_][]const world.Placement{ world.placements, world.scenery, extra() }) |group| {
        for (group) |placed| {
            const pl = dress(placed);
            const info = props.info(pl.kind);
            const herb = info.group == .ground and std.mem.startsWith(u8, info.file, "undergrowth/");

            if (!herb and info.group != .bush and info.group != .tree and info.group != .rock) continue;

            const width = (info.max[0] - info.min[0]) * pl.scale;
            const depth = (info.max[2] - info.min[2]) * pl.scale;
            const height = (info.max[1] - info.min[1]) * pl.scale;
            const rock = info.group == .rock;

            if (rock and (height < 0.14 or @min(width, depth) < 0.22 or @max(width, depth) > 6)) continue;
            if (@abs(pl.pos.y - terrain.height(pl.pos.x, pl.pos.z)) > 0.65) continue;

            const trunk = info.group == .tree;
            const falloff: f32 = if (rock) 0.7 else if (herb) 0.44 else 0.55;
            const limit: f32 = if (rock) 2.4 else if (herb) 0.65 else 1.5;
            const r_x = @max(std.math.clamp(width * falloff, 0.18, limit) * density, 1.15);
            const r_z = @max(std.math.clamp(depth * falloff, 0.18, limit) * density, 1.15);
            const radius = @max(r_x, r_z);
            const c = @cos(pl.yaw);
            const s = @sin(pl.yaw);
            const xx = c / r_x;
            const xz = -s / r_x;
            const zx = s / r_z;
            const zz = c / r_z;
            const x = (pl.pos.x + models.ground_extent) * density - 0.5;
            const z = (pl.pos.z + models.ground_extent) * density - 0.5;
            const max: f32 = @floatFromInt(n);
            const x0: usize = @intFromFloat(std.math.clamp(@ceil(x - radius), 0, max));
            const x1: usize = @intFromFloat(std.math.clamp(@floor(x + radius) + 1, 0, max));
            const z0: usize = @intFromFloat(std.math.clamp(@ceil(z - radius), 0, max));
            const z1: usize = @intFromFloat(std.math.clamp(@floor(z + radius) + 1, 0, max));
            const amount: f32 = if (rock) 46 else if (trunk) 49 else if (herb) 53 else 72;

            for (z0..z1) |row| {
                const dz = @as(f32, @floatFromInt(row)) - z;

                for (x0..x1) |col| {
                    const dx = @as(f32, @floatFromInt(col)) - x;
                    const u = dx * xx + dz * xz;
                    const v = dx * zx + dz * zz;
                    const w = @max(0, 1 - (u * u + v * v));
                    const i = row * n + col;
                    shadow[i] = @max(shadow[i], @as(u8, @intFromFloat(w * w * amount)));
                }
            }
        }
    }

    const pixels = gpa.dupe(u8, models.ground_pixels) catch return;
    defer gpa.free(pixels);

    for (shadow, 0..) |shade, i| {
        if (shade == 0) continue;

        const rgb = pixels[4 * i ..][0..3];

        for (rgb) |*v| v.* = @intCast((@as(u16, v.*) * (255 - shade) + 127) / 255);
    }

    rl.UpdateTexture(texture, pixels.ptr);
    rl.GenTextureMipmaps(&texture);
}

fn arena() bool {
    return switch (terrain.current) {
        .forest, .islands, .desert => true,
        else => false,
    };
}

fn racing() bool {
    return terrain.current == .forest_race or terrain.current == .desert_race;
}

fn spot(x: f32, z: f32, salt: u32) f32 {
    const a: u32 = @bitCast(@as(i32, @intFromFloat(@round(x * 16))));
    const b: u32 = @bitCast(@as(i32, @intFromFloat(@round(z * 16))));
    var h = a *% 0x9e3779b1 ^ b *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn choose(mix: []const Pick, roll: f32) Pick {
    var whole: f32 = 0;

    for (mix) |p| whole += p.w;

    var left = roll * whole;

    for (mix) |p| {
        left -= p.w;

        if (left <= 0) return p;
    }

    return mix[mix.len - 1];
}

const camp_leafy = [_]Pick{
    .{ .e = .currant_a, .w = 1.2, .lo = 0.62, .hi = 0.9 },
    .{ .e = .currant_c, .w = 1.0, .lo = 0.75, .hi = 1.1 },
    .{ .e = .hazel_a, .w = 0.9, .lo = 0.55, .hi = 0.8 },
    .{ .e = .hazel_c, .w = 0.8, .lo = 0.6, .hi = 0.88 },
    .{ .e = .bramble_a, .w = 0.8, .lo = 0.6, .hi = 0.88 },
    .{ .e = .willow_b, .w = 0.8, .lo = 0.65, .hi = 0.95 },
    .{ .e = .hazel_b, .w = 0.4, .lo = 0.52, .hi = 0.72 },
    .{ .e = .currant_b, .w = 0.5, .lo = 0.58, .hi = 0.8 },
};
const camp_foot = [_]Pick{
    .{ .e = .currant_c, .w = 1.3, .lo = 0.62, .hi = 1.0 },
    .{ .e = .currant_a, .w = 0.8, .lo = 0.52, .hi = 0.78 },
    .{ .e = .hazel_c, .w = 0.7, .lo = 0.46, .hi = 0.7 },
    .{ .e = .nettle_b, .w = 1.2, .lo = 0.7, .hi = 1.1 },
    .{ .e = .nettle_a, .w = 0.7, .lo = 0.65, .hi = 0.95 },
    .{ .e = .dock_b, .w = 0.7, .lo = 0.6, .hi = 0.9 },
    .{ .e = .bramble_b, .w = 0.6, .lo = 0.48, .hi = 0.7 },
    .{ .e = .cogon_b, .w = 0.7, .lo = 0.55, .hi = 0.85 },
    .{ .e = .heath_b, .w = 0.8, .lo = 0.8, .hi = 1.2 },
    .{ .e = .frond_b, .w = 0.25, .lo = 0.7, .hi = 1.0 },
};
const camp_tree = [_]Pick{
    .{ .e = .heath_a, .w = 1.4, .lo = 0.75, .hi = 1.15 },
    .{ .e = .heath_b, .w = 1.4, .lo = 0.8, .hi = 1.25 },
    .{ .e = .bracken_a, .w = 0.8, .lo = 0.75, .hi = 1.1 },
    .{ .e = .bracken_b, .w = 0.8, .lo = 0.8, .hi = 1.15 },
    .{ .e = .frond_a, .w = 0.35, .lo = 0.7, .hi = 1.0 },
    .{ .e = .currant_c, .w = 0.7, .lo = 0.6, .hi = 0.95 },
    .{ .e = .hazel_c, .w = 0.4, .lo = 0.42, .hi = 0.65 },
    .{ .e = .sprout_a, .w = 0.35, .lo = 0.55, .hi = 0.95 },
    .{ .e = .nettle_b, .w = 0.4, .lo = 0.7, .hi = 1.0 },
};
const camp_low = [_]Pick{
    .{ .e = .heath_b, .w = 1.2, .lo = 0.75, .hi = 1.2 },
    .{ .e = .nettle_b, .w = 1.0, .lo = 0.6, .hi = 1.0 },
    .{ .e = .dock_b, .w = 1.0, .lo = 0.6, .hi = 0.9 },
    .{ .e = .cogon_b, .w = 1.2, .lo = 0.5, .hi = 0.8 },
    .{ .e = .bracken_b, .w = 0.3, .lo = 0.7, .hi = 1.0 },
    .{ .e = .dock_a, .w = 0.3, .lo = 0.45, .hi = 0.65 },
};
const camp_fern = [_]Pick{
    .{ .e = .nettle_b, .w = 1.0, .lo = 0.8, .hi = 1.2 },
    .{ .e = .heath_a, .w = 1.2, .lo = 0.8, .hi = 1.2 },
    .{ .e = .currant_c, .w = 1.0, .lo = 0.6, .hi = 0.95 },
    .{ .e = .bracken_a, .w = 0.7, .lo = 0.8, .hi = 1.15 },
    .{ .e = .bracken_b, .w = 0.6, .lo = 0.9, .hi = 1.25 },
    .{ .e = .frond_a, .w = 0.4, .lo = 0.7, .hi = 1.05 },
    .{ .e = .frond_c, .w = 0.25, .lo = 0.7, .hi = 0.95 },
    .{ .e = .dock_b, .w = 0.5, .lo = 0.7, .hi = 1.0 },
    .{ .e = .bramble_b, .w = 0.6, .lo = 0.5, .hi = 0.75 },
};
const camp_big = [_]Pick{
    .{ .e = .hazel_b, .w = 1.1, .lo = 0.85, .hi = 1.25 },
    .{ .e = .hazel_a, .w = 1.0, .lo = 0.95, .hi = 1.35 },
    .{ .e = .currant_b, .w = 1.0, .lo = 0.9, .hi = 1.25 },
    .{ .e = .willow_a, .w = 0.7, .lo = 0.9, .hi = 1.35 },
    .{ .e = .sprout_b, .w = 0.5, .lo = 0.8, .hi = 1.15 },
};
const camp_small = [_]Pick{
    .{ .e = .currant_c, .w = 1.2, .lo = 0.5, .hi = 0.95 },
    .{ .e = .hazel_c, .w = 1.0, .lo = 0.45, .hi = 0.9 },
    .{ .e = .bramble_a, .w = 0.9, .lo = 0.5, .hi = 0.9 },
    .{ .e = .bramble_b, .w = 0.9, .lo = 0.5, .hi = 0.9 },
    .{ .e = .willow_b, .w = 0.7, .lo = 0.5, .hi = 0.95 },
    .{ .e = .sprout_a, .w = 0.4, .lo = 0.45, .hi = 0.9 },
};
const camp_carpet = [_]Pick{
    .{ .e = .heath_a, .w = 1.3, .lo = 0.7, .hi = 1.4 },
    .{ .e = .heath_b, .w = 1.3, .lo = 0.7, .hi = 1.4 },
    .{ .e = .bracken_a, .w = 0.7, .lo = 0.6, .hi = 1.05 },
    .{ .e = .bracken_b, .w = 0.9, .lo = 0.6, .hi = 1.1 },
    .{ .e = .cogon_b, .w = 1.0, .lo = 0.5, .hi = 0.95 },
    .{ .e = .nettle_b, .w = 0.9, .lo = 0.6, .hi = 1.15 },
};
const isle_leafy = [_]Pick{
    .{ .e = .seagrape_a, .w = 1.0, .lo = 0.6, .hi = 0.95 },
    .{ .e = .seagrape_c, .w = 1.1, .lo = 0.7, .hi = 1.05 },
    .{ .e = .seagrape_b, .w = 0.5, .lo = 0.6, .hi = 0.9 },
    .{ .e = .hazel_c, .w = 0.7, .lo = 0.75, .hi = 1.1 },
};
const isle_small = [_]Pick{
    .{ .e = .seagrape_c, .w = 1.0, .lo = 0.5, .hi = 0.85 },
    .{ .e = .cogon_a, .w = 1.0, .lo = 0.7, .hi = 1.05 },
    .{ .e = .bramble_b, .w = 0.6, .lo = 0.6, .hi = 0.95 },
    .{ .e = .taro_b, .w = 0.5, .lo = 0.8, .hi = 1.1 },
};
const isle_shade = [_]Pick{
    .{ .e = .taro_a, .w = 0.7, .lo = 0.7, .hi = 1.05 },
    .{ .e = .taro_b, .w = 1.2, .lo = 0.75, .hi = 1.15 },
    .{ .e = .frond_c, .w = 1.0, .lo = 0.8, .hi = 1.2 },
    .{ .e = .palmlet_a, .w = 0.8, .lo = 0.6, .hi = 1.0 },
    .{ .e = .seagrape_c, .w = 0.7, .lo = 0.55, .hi = 0.9 },
};
const isle_meadow = [_]Pick{
    .{ .e = .cogon_b, .w = 3.0, .lo = 0.4, .hi = 0.6 },
    .{ .e = .seagrape_c, .w = 1.0, .lo = 0.5, .hi = 0.85 },
    .{ .e = .seagrape_a, .w = 0.35, .lo = 0.5, .hi = 0.8 },
    .{ .e = .palmlet_a, .w = 0.25, .lo = 0.5, .hi = 0.8 },
    .{ .e = .hazel_a, .w = 0.2, .lo = 0.6, .hi = 0.85 },
};
const isle_grand = [_]Pick{
    .{ .e = .plantain_a, .w = 1.0, .lo = 0.85, .hi = 1.2 },
    .{ .e = .plantain_b, .w = 0.8, .lo = 0.85, .hi = 1.2 },
};

const scrub_foot = [_]Pick{
    .{ .e = .sage_a, .w = 1.0, .lo = 0.55, .hi = 0.9 },
    .{ .e = .sage_c, .w = 1.2, .lo = 0.6, .hi = 1.0 },
    .{ .e = .rabbit_a, .w = 0.8, .lo = 0.5, .hi = 0.85 },
    .{ .e = .straw_a, .w = 1.6, .lo = 0.7, .hi = 1.1 },
    .{ .e = .straw_b, .w = 1.6, .lo = 0.7, .hi = 1.2 },
};
const scrub_cliff = [_]Pick{
    .{ .e = .sage_a, .w = 1.2, .lo = 0.65, .hi = 1.05 },
    .{ .e = .sage_b, .w = 0.7, .lo = 0.65, .hi = 0.95 },
    .{ .e = .rabbit_a, .w = 1.0, .lo = 0.65, .hi = 1.05 },
    .{ .e = .rabbit_b, .w = 0.6, .lo = 0.7, .hi = 1.0 },
    .{ .e = .thorn_a, .w = 0.7, .lo = 0.6, .hi = 0.95 },
    .{ .e = .straw_a, .w = 1.0, .lo = 0.75, .hi = 1.15 },
    .{ .e = .pear_a, .w = 0.35, .lo = 0.9, .hi = 1.35 },
    .{ .e = .pear_b, .w = 0.25, .lo = 0.9, .hi = 1.3 },
};
const scrub_open = [_]Pick{
    .{ .e = .sage_c, .w = 1.0, .lo = 0.55, .hi = 0.95 },
    .{ .e = .sage_a, .w = 0.4, .lo = 0.55, .hi = 0.8 },
    .{ .e = .rabbit_a, .w = 0.5, .lo = 0.5, .hi = 0.8 },
    .{ .e = .straw_a, .w = 1.0, .lo = 0.65, .hi = 1.0 },
    .{ .e = .straw_b, .w = 1.8, .lo = 0.7, .hi = 1.15 },
    .{ .e = .pear_b, .w = 0.12, .lo = 0.8, .hi = 1.1 },
};
const scrub_road = [_]Pick{
    .{ .e = .sage_a, .w = 1.0, .lo = 0.65, .hi = 1.1 },
    .{ .e = .sage_b, .w = 0.5, .lo = 0.7, .hi = 1.05 },
    .{ .e = .rabbit_a, .w = 1.2, .lo = 0.65, .hi = 1.1 },
    .{ .e = .rabbit_b, .w = 0.6, .lo = 0.7, .hi = 1.05 },
    .{ .e = .thorn_b, .w = 0.4, .lo = 0.7, .hi = 1.1 },
    .{ .e = .straw_a, .w = 2.0, .lo = 0.75, .hi = 1.2 },
    .{ .e = .pear_a, .w = 0.2, .lo = 1.0, .hi = 1.4 },
};
const wood_road = [_]Pick{
    .{ .e = .hazel_a, .w = 0.8, .lo = 0.7, .hi = 1.1 },
    .{ .e = .hazel_b, .w = 0.6, .lo = 0.7, .hi = 1.1 },
    .{ .e = .hazel_c, .w = 1.0, .lo = 0.65, .hi = 1.1 },
    .{ .e = .bramble_a, .w = 1.0, .lo = 0.7, .hi = 1.1 },
    .{ .e = .bramble_b, .w = 0.8, .lo = 0.7, .hi = 1.1 },
    .{ .e = .dock_a, .w = 1.0, .lo = 0.8, .hi = 1.2 },
    .{ .e = .frond_c, .w = 0.9, .lo = 0.8, .hi = 1.2 },
    .{ .e = .cogon_a, .w = 1.2, .lo = 0.6, .hi = 0.95 },
    .{ .e = .sprout_a, .w = 0.3, .lo = 0.8, .hi = 1.3 },
};
const coast_hill = [_]Pick{
    .{ .e = .maquis_a, .w = 1.2, .lo = 0.6, .hi = 1.0 },
    .{ .e = .maquis_b, .w = 0.5, .lo = 0.6, .hi = 0.9 },
    .{ .e = .maquis_c, .w = 1.3, .lo = 0.7, .hi = 1.1 },
    .{ .e = .lavender_a, .w = 0.7, .lo = 0.8, .hi = 1.15 },
    .{ .e = .oliveshoot_a, .w = 0.4, .lo = 0.6, .hi = 0.95 },
    .{ .e = .straw_b, .w = 0.9, .lo = 0.7, .hi = 1.1 },
};
const coast_foot = [_]Pick{
    .{ .e = .weed_a, .w = 1.2, .lo = 0.6, .hi = 1.0 },
    .{ .e = .weed_b, .w = 1.6, .lo = 0.7, .hi = 1.2 },
    .{ .e = .lavender_a, .w = 0.7, .lo = 0.7, .hi = 1.0 },
    .{ .e = .lavender_b, .w = 0.8, .lo = 0.8, .hi = 1.2 },
    .{ .e = .maquis_c, .w = 0.6, .lo = 0.5, .hi = 0.8 },
};
const coast_pots = [_]Pick{
    .{ .e = .pot_a, .w = 1.6, .lo = 0.85, .hi = 1.2 },
    .{ .e = .pot_b, .w = 0.8, .lo = 0.8, .hi = 1.05 },
    .{ .e = .weed_b, .w = 2.0, .lo = 0.5, .hi = 0.8 },
};
const ash_leafy = [_]Pick{
    .{ .e = .seagrape_a, .w = 0.9, .lo = 0.6, .hi = 1.0 },
    .{ .e = .seagrape_b, .w = 0.5, .lo = 0.6, .hi = 0.95 },
    .{ .e = .seagrape_c, .w = 0.9, .lo = 0.65, .hi = 1.05 },
    .{ .e = .maquis_a, .w = 0.9, .lo = 0.65, .hi = 1.1 },
    .{ .e = .maquis_c, .w = 0.9, .lo = 0.7, .hi = 1.15 },
};
const ash_open = [_]Pick{
    .{ .e = .maquis_a, .w = 0.8, .lo = 0.6, .hi = 1.0 },
    .{ .e = .maquis_c, .w = 1.2, .lo = 0.7, .hi = 1.1 },
    .{ .e = .seagrape_c, .w = 0.8, .lo = 0.6, .hi = 1.0 },
    .{ .e = .cogon_a, .w = 1.0, .lo = 0.65, .hi = 1.0 },
    .{ .e = .straw_a, .w = 0.7, .lo = 0.8, .hi = 1.2 },
};

fn gardenOf() ?Garden {
    return switch (terrain.current) {
        .forest => .{
            .foot = .{ .mix = &camp_foot, .full = 0.5 },
            .tree = .{ .mix = &camp_tree, .full = 0.5 },
            .rock = .{ .mix = &camp_low, .full = 0.4 },
            .edge = .{ .mix = &camp_low, .full = 0.14 },
            .open = .{ .mix = &camp_low, .full = 0.012 },
            .clump = .{ .big = &camp_big, .small = &camp_small, .low = &camp_carpet, .step = 7.5 },
            .soil = .{ 0.8, 1, 0, 0.5, 0.3 },
        },
        .battle_island => .{
            .foot = .{ .mix = &isle_small, .full = 0.55 },
            .cliff = .{ .mix = &isle_leafy, .full = 0.5 },
            .tree = .{ .mix = &isle_shade, .full = 0.4 },
            .rock = .{ .mix = &isle_small, .full = 0.6 },
            .bank = .{ .mix = &isle_leafy, .full = 0.3 },
            .open = .{ .mix = &isle_meadow, .full = 0.025 },
            .pace = 7.6,
        },
        .battle_volcano => .{
            .foot = .{ .mix = &isle_small, .full = 0.5 },
            .cliff = .{ .mix = &ash_leafy, .full = 0.5 },
            .tree = .{ .mix = &isle_shade, .full = 0.3 },
            .rock = .{ .mix = &ash_leafy, .full = 0.6 },
            .bank = .{ .mix = &ash_open, .full = 0.26 },
            .open = .{ .mix = &ash_open, .full = 0.15 },
            .pace = 7.6,
        },
        .desert => .{
            .foot = .{ .mix = &scrub_foot, .full = 0.4 },
            .cliff = .{ .mix = &scrub_cliff, .full = 0.5 },
            .tree = .{ .mix = &scrub_open, .full = 0.4 },
            .rock = .{ .mix = &scrub_cliff, .full = 0.5 },
            .bank = .{ .mix = &scrub_cliff, .full = 0.2 },
            .open = .{ .mix = &scrub_open, .full = 0.035 },
            .soil = .{ 0, 1, 1, 0.5, 0.3 },
        },
        .islands => .{
            .foot = .{ .mix = &coast_foot, .full = 0.45 },
            .paved = .{ .mix = &coast_pots, .full = 0.13 },
            .cliff = .{ .mix = &coast_hill, .full = 0.5 },
            .tree = .{ .mix = &coast_hill, .full = 0.35 },
            .rock = .{ .mix = &coast_hill, .full = 0.4 },
            .bank = .{ .mix = &coast_hill, .full = 0.16 },
            .open = .{ .mix = &coast_hill, .full = 0.035 },
            .soil = .{ 0, 1, 0.8, 0.7, 0.2 },
            .dry = 0.6,
        },
        .forest_race => .{ .verge = .{ .mix = &wood_road, .full = 0.62 } },
        .desert_race => .{ .verge = .{ .mix = &scrub_road, .full = 0.42 } },
        else => null,
    };
}

fn swapsOf() []const Swap {
    return switch (terrain.current) {
        .forest => &[_]Swap{ .{ .file = "forest/bush.glb", .mix = &camp_leafy }, .{ .file = "forest/fern.glb", .mix = &camp_fern, .tall = 0.8 } },
        .battle_island, .battle_volcano => &[_]Swap{
            .{ .file = "forest/bush.glb", .mix = &isle_leafy },
            .{ .file = "battle/bush.glb", .mix = &isle_leafy },
            .{ .file = "islands/bush.glb", .mix = &isle_leafy },
            .{ .file = "islands/rbush.glb", .mix = &isle_leafy },
            .{ .file = "battle/rbush.glb", .mix = &isle_leafy },
            .{ .file = "islands/shrub.glb", .mix = &isle_small },
            .{ .file = "battle/shrub.glb", .mix = &isle_small },
            .{ .file = "battle/leafy.glb", .mix = &isle_shade },
            .{ .file = "battle/banana.glb", .mix = &isle_grand },
        },
        .forest_race => &[_]Swap{.{ .file = "forest_race_road/scrub.glb", .mix = wood_road[0..5], .tall = 1.05 }},
        .desert_race => &[_]Swap{
            .{ .file = "desert_race_road/sage_b.glb", .mix = scrub_road[0..5] },
            .{ .file = "desert_race_road/straw.glb", .mix = scrub_road[5..6], .tall = 1.15 },
        },
        else => &.{},
    };
}

const biomes = struct {
    const forest = @embedFile("cover_biomes/forest.png");
    const islands = @embedFile("cover_biomes/islands.png");
    const desert = @embedFile("cover_biomes/desert.png");
};

const Grower = struct {
    garden: Garden,
    thin: f32 = 1,
    dice: u32 = 0x51f2_9b3d,
    half: f32 = 0,
    solid: []u8 = &.{},
    solid_n: usize = 0,
    grown: []u8 = &.{},
    grown_n: usize = 0,
    biome: ?rl.Image = null,
    reach: f32 = 0,

    fn begin(g: *Grower) bool {
        g.half = @min(terrain.half, 1100) - 2;
        g.grown_n = @intFromFloat(g.half * 2 / cell);
        g.grown = gpa.alloc(u8, g.grown_n * g.grown_n) catch return false;
        @memset(g.grown, 0);

        if (!arena()) return true;

        g.solid_n = @intFromFloat(g.half * 2 * fine);
        g.solid = gpa.alloc(u8, g.solid_n * g.solid_n) catch {
            gpa.free(g.grown);
            return false;
        };
        @memset(g.solid, 0);

        for (world.pieces) |p| {
            const b = p.shape.bounds();

            if ((b.max.x - b.min.x) * (b.max.z - b.min.z) > 6000) continue;

            const y = terrain.height((b.min.x + b.max.x) * 0.5, (b.min.z + b.max.z) * 0.5);

            if (b.max.y < y + 0.35 or b.min.y > y + 1.6) continue;

            g.fill(g.solid, g.solid_n, fine, b.min.x, b.min.z, b.max.x, b.max.z);
        }

        const png: []const u8 = switch (terrain.current) {
            .forest => biomes.forest,
            .islands => biomes.islands,
            .desert => biomes.desert,
            else => unreachable,
        };
        const image = rl.LoadImageFromMemory(".png", png.ptr, @intCast(png.len));

        if (image.data == null) {
            g.end();
            return false;
        }

        g.biome = image;

        g.reach = if (models.ground_extent > 0) models.ground_extent else terrain.half;

        return true;
    }

    fn end(g: *Grower) void {
        gpa.free(g.grown);
        if (g.solid.len > 0) gpa.free(g.solid);
        if (g.biome) |image| rl.UnloadImage(image);
    }

    fn fill(g: *Grower, map: []u8, n: usize, per: f32, x0: f32, z0: f32, x1: f32, z1: f32) void {
        const top: f32 = @floatFromInt(n - 1);
        const a: usize = @intFromFloat(std.math.clamp((x0 + g.half) * per, 0, top));
        const b: usize = @intFromFloat(std.math.clamp((x1 + g.half) * per, 0, top));
        const c: usize = @intFromFloat(std.math.clamp((z0 + g.half) * per, 0, top));
        const d: usize = @intFromFloat(std.math.clamp((z1 + g.half) * per, 0, top));

        for (c..d + 1) |j| @memset(map[j * n + a .. j * n + b + 1], 1);
    }

    fn read(g: *const Grower, map: []const u8, n: usize, per: f32, x: f32, z: f32) bool {
        const u = (x + g.half) * per;
        const v = (z + g.half) * per;
        const top: f32 = @floatFromInt(n);

        if (u < 0 or v < 0 or u >= top or v >= top) return true;

        return map[@as(usize, @intFromFloat(v)) * n + @as(usize, @intFromFloat(u))] != 0;
    }

    fn walled(g: *const Grower, x: f32, z: f32) bool {
        if (g.solid.len > 0) return g.read(g.solid, g.solid_n, fine, x, z);

        return !racing() and maps.battle_plants.taken(x, z, 0.1);
    }

    fn roll(g: *Grower) f32 {
        g.dice ^= g.dice << 13;
        g.dice ^= g.dice >> 17;
        g.dice ^= g.dice << 5;

        return @as(f32, @floatFromInt(g.dice & 0xffffff)) / 16777216.0;
    }

    fn soil(g: *const Grower, x: f32, z: f32) f32 {
        const image = g.biome orelse return if (racing()) 1 else wild(x, z);
        const n: f32 = @floatFromInt(image.width);
        const u = (x + g.reach) / (2 * g.reach) * n;
        const v = (z + g.reach) / (2 * g.reach) * n;

        if (u < 0 or v < 0 or u >= n or v >= n) return g.garden.soil[0];

        const pixels: [*]const u8 = @ptrCast(image.data.?);
        const kind = pixels[@as(usize, @intFromFloat(v)) * @as(usize, @intCast(image.width)) + @as(usize, @intFromFloat(u))];

        return g.garden.soil[@min(kind, 4)];
    }

    fn reserve(g: *Grower) void {
        for ([_][]const Vec3{ world.spawns, world.weapon_spots }) |spots| {
            for (spots) |p| g.fill(g.grown, g.grown_n, 1 / cell, p.x - 1.4, p.z - 1.4, p.x + 1.4, p.z + 1.4);
        }

        for (world.vehicle_spots) |s| g.fill(g.grown, g.grown_n, 1 / cell, s.pos.x - 3, s.pos.z - 3, s.pos.x + 3, s.pos.z + 3);

        for (world.placements) |pl| {
            const info = props.info(pl.kind);
            const r: f32 = switch (info.group) {
                .bush => 0.55 * pl.scale,
                .tree => 0.35,
                else => if (std.mem.eql(u8, info.file, "islands/steps.glb")) 4.6 * pl.scale else if (racing()) 0.5 * pl.scale * @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) else continue,
            };

            g.fill(g.grown, g.grown_n, 1 / cell, pl.pos.x - r, pl.pos.z - r, pl.pos.x + r, pl.pos.z + r);
        }
    }

    fn slopeAt(x: f32, z: f32) f32 {
        const n = terrain.normal(x, z);

        return @sqrt(n.x * n.x + n.z * n.z) / @max(n.y, 0.05);
    }

    fn sow(g: *Grower, bed: Bed, x: f32, z: f32, boost: f32) bool {
        if (bed.full == 0) return false;

        const drift = terrain.smooth(0.36, 0.60, terrain.fbm(x * 0.13 + 31, z * 0.13 - 17));
        const chance = bed.full * boost * g.thin * (0.12 + 0.88 * drift);

        if (g.roll() > chance) return false;

        return g.plant(choose(bed.mix, g.roll()), x, z, 0.62 + 0.38 * drift, null);
    }

    fn plant(g: *Grower, p: Pick, x: f32, z: f32, vigour: f32, along: ?f32) bool {
        const info = kit.table[@backingInt(p.e)];
        const size = (p.lo + (p.hi - p.lo) * g.roll()) * (0.8 + 0.2 * vigour);
        const wide = 0.5 * size * @min(info.max[0] - info.min[0], info.max[2] - info.min[2]);

        if (@max(@abs(x), @abs(z)) > g.half - 1 or g.read(g.grown, g.grown_n, 1 / cell, x, z) or g.walled(x, z)) return false;

        const y = terrain.height(x, z);
        const s = slopeAt(x, z);

        if (s > g.garden.steep) return false;
        if (terrain.current == .desert and (terrain.townMask(x, z) > 0.35 or terrain.roadDistance(x, z) < terrain.road_half + 2)) return false;
        if (terrain.current == .islands and (maps.islands.villageMask(x, z) > 0.5 or maps.islands.pathDistance(x, z) < 1.65)) return false;

        if (terrain.sea()) |sea| {
            if (sea.offshore(x, z) > 0 and y < sea.level + g.garden.dry) return false;
        }

        if (terrain.current == .forest and size * info.max[1] > 0.7) {
            const inward = 1 - 3 / @max(@sqrt(x * x + z * z), 3);

            if (y - terrain.height(x * inward, z * inward) > 2.2) return false;
        }

        const tuft = p.e == .cogon_a or p.e == .straw_a or p.e == .straw_b;
        const spread = @max(@max(-info.min[0], info.max[0]), @max(-info.min[2], info.max[2]));

        if (racing() and !tuft and terrain.roadDistance(x, z) < 8.64 + size * spread) return false;

        const laid = potted(p.e);

        if (laid and s > 0.12 or !laid and along == null and g.roll() > g.soil(x, z)) return false;

        const room = wide * 0.52;

        g.fill(g.grown, g.grown_n, 1 / cell, x - room, z - room, x + room, z + room);
        list.append(gpa, .{ .kind = kit.kindOf(p.e), .pos = .{ .x = x, .y = if (laid) y else y - 0.03 - 0.06 * size - s * wide * 0.32, .z = z }, .yaw = g.roll() * std.math.tau, .scale = size }) catch return false;

        return true;
    }

    fn anchors(g: *Grower) void {
        for (world.placements) |pl| {
            const info = props.info(pl.kind);
            const w = 0.5 * pl.scale * @max(info.max[0] - info.min[0], info.max[2] - info.min[2]);
            const y = terrain.height(pl.pos.x, pl.pos.z);

            if (pl.pos.y > y + 2 or w < 0.25) continue;

            switch (info.group) {
                .tree => if (g.garden.clump.step > 0) g.lean(pl) else g.ring(g.garden.tree, pl, 0.5, 1.7, 5),
                .rock => g.ring(g.garden.rock, pl, w * 0.86, w * 1.12 + 0.2, @intFromFloat(std.math.clamp(w * 5, 3, 14))),
                .building => g.wallFoot(pl, info),
                else => if (w > 1.2 and info.max[1] * pl.scale > 1.7) g.wallFoot(pl, info) else if (w > 0.6) g.ring(g.garden.rock, pl, w * 0.8, w * 1.1 + 0.25, 4),
            }
        }

        if (!arena()) {
            for (maps.battle_plants.list.items, 0..) |tree, i| {
                if (i % 3 != 0) continue;

                g.ring(g.garden.tree, .{ .kind = @fromBackingInt(0), .pos = tree.pos, .yaw = 0, .scale = tree.scale }, 0.9, 3.2, 2);
            }
        }
    }

    fn lean(g: *Grower, pl: world.Placement) void {
        if (g.roll() > 0.45) return;

        const turn = g.roll() * std.math.tau;
        const tries: usize = @intFromFloat(2 + 4 * g.roll());

        for (0..tries) |_| {
            const a = turn + 1.1 * (g.roll() + g.roll() - 1);
            const r = 0.5 + 1.5 * g.roll();

            _ = g.sow(g.garden.tree, pl.pos.x + @cos(a) * r, pl.pos.z + @sin(a) * r, 1.4);
        }
    }

    fn clumps(g: *Grower) void {
        const c = g.garden.clump;

        if (c.step == 0) return;

        const n: usize = @intFromFloat(2 * g.half / c.step);

        for (0..n) |j| {
            for (0..n) |i| {
                const x = -g.half + (@as(f32, @floatFromInt(i)) + g.roll()) * c.step;
                const z = -g.half + (@as(f32, @floatFromInt(j)) + g.roll()) * c.step;
                const luck = g.roll() / @max(g.thin, 0.01);
                const vigour = 0.6 + 0.4 * g.roll();
                const lush = terrain.smooth(0.40, 0.62, terrain.fbm(x * 0.06 + 31, z * 0.06 - 17));
                const slope = slopeAt(x, z);

                if (slope > g.garden.steep) continue;

                const up = terrain.normal(x, z);
                const flat = @max(@sqrt(up.x * up.x + up.z * up.z), 0.001);
                const foot = slope > 0.12 and slopeAt(x - up.x / flat * 3, z - up.z / flat * 3) > 1.0;

                if (foot) {
                    if (luck < 0.25 + 0.6 * lush) g.clump(x, z, vigour, true);
                } else if (slope > 0.24) {
                    if (luck < 0.10 * lush) g.clump(x, z, vigour, true) else if (luck < 0.18 + 0.5 * lush) g.clump(x, z, vigour, false);
                }
            }
        }
    }

    fn clump(g: *Grower, x: f32, z: f32, vigour: f32, tall: bool) void {
        const c = g.garden.clump;
        const wide = 1.0 + 1.6 * g.roll();
        const turn = g.roll() * std.math.tau;

        if (tall) {
            const lead = choose(c.big, g.roll());
            const bigs: usize = @intFromFloat(1 + 2.4 * g.roll() * vigour);
            const smalls: usize = @intFromFloat(1 + 4 * g.roll() * vigour);
            const near = [_]Pick{ choose(c.small, g.roll()), choose(c.small, g.roll()) };

            for (0..bigs) |k| g.strew(if (k == 0 or g.roll() < 0.6) lead else choose(c.big, g.roll()), x, z, turn, if (k == 0) 0 else 0.5 * wide, if (k == 0) 0.2 else 1.1 * wide);
            for (0..smalls) |k| g.strew(near[k % 2], x, z, turn, 0.6 * wide, 1.7 * wide);
        }

        const lows: usize = @intFromFloat((if (tall) @as(f32, 2) else 4) + 6 * g.roll() * vigour);
        const carpet = [_]Pick{ choose(c.low, g.roll()), choose(c.low, g.roll()), choose(c.low, g.roll()) };

        for (0..lows) |k| g.strew(carpet[k % 3], x, z, turn, if (tall) 0.9 * wide else 0, 2.1 * wide);
    }

    fn strew(g: *Grower, p: Pick, x: f32, z: f32, turn: f32, near: f32, far: f32) void {
        const a = g.roll() * std.math.tau;
        const r = near + (far - near) * g.roll();
        const u = @cos(a) * r * 1.35;
        const v = @sin(a) * r * 0.75;
        const px = x + u * @cos(turn) - v * @sin(turn);
        const pz = z + u * @sin(turn) + v * @cos(turn);

        if (trailNear(px, pz)) return;

        _ = g.plant(p, px, pz, 1 - 0.7 * r / @max(far, 0.1), null);
    }

    fn ring(g: *Grower, bed: Bed, pl: world.Placement, near: f32, far: f32, tries: usize) void {
        if (bed.full == 0) return;

        for (0..tries) |_| {
            const a = g.roll() * std.math.tau;
            const r = near + (far - near) * g.roll();

            _ = g.sow(bed, pl.pos.x + @cos(a) * r, pl.pos.z + @sin(a) * r, 1);
        }
    }

    fn wallFoot(g: *Grower, pl: world.Placement, info: props.Info) void {
        const bed = g.garden.foot;

        if (bed.full == 0) return;

        const c = @cos(pl.yaw);
        const s = @sin(pl.yaw);
        const x0 = info.min[0] * pl.scale;
        const x1 = info.max[0] * pl.scale;
        const z0 = info.min[2] * pl.scale;
        const z1 = info.max[2] * pl.scale;

        for (0..4) |side| {
            const across = side < 2;
            const span = if (across) x1 - x0 else z1 - z0;
            const steps: usize = @intFromFloat(span / 0.75);

            for (0..steps) |k| {
                const t = (@as(f32, @floatFromInt(k)) + g.roll()) * 0.75;
                const out: f32 = if (side % 2 == 0) -1 else 1;
                var gap: f32 = -0.5;
                var hit = false;

                while (gap < 2.6) : (gap += 0.2) {
                    const lx = if (across) x0 + t else (if (out < 0) x0 + gap else x1 - gap);
                    const lz = if (across) (if (out < 0) z0 + gap else z1 - gap) else z0 + t;

                    if (g.walled(pl.pos.x + lx * c + lz * s, pl.pos.z - lx * s + lz * c)) {
                        hit = true;
                        break;
                    }
                }

                if (!hit) continue;

                gap -= 0.42 + 0.5 * g.roll();

                const lx = if (across) x0 + t else (if (out < 0) x0 + gap else x1 - gap);
                const lz = if (across) (if (out < 0) z0 + gap else z1 - gap) else z0 + t;

                const x = pl.pos.x + lx * c + lz * s;
                const z = pl.pos.z - lx * s + lz * c;
                const soil_here = g.soil(x, z);
                const drift = terrain.smooth(0.36, 0.60, terrain.fbm(x * 0.13 + 31, z * 0.13 - 17));
                const paved = soil_here == 0;
                const from = if (paved) g.garden.paved else bed;

                if (from.full == 0 or g.roll() > from.full * g.thin * (0.12 + 0.88 * drift) * (if (paved) 1 else soil_here)) continue;

                _ = g.plant(choose(from.mix, g.roll()), x, z, 0.62 + 0.38 * drift, if (across) pl.yaw else pl.yaw + std.math.pi * 0.5);
            }
        }
    }

    fn roadside(g: *Grower) void {
        const def = maps.current() orelse return;
        const route = def.route orelse return;
        const n = route.samples.len;

        for (route.samples, 0..) |sample, i| {
            if (sample.zone == .town) continue;

            const a = route.samples[(i + n - 1) % n];
            const c = route.samples[(i + 1) % n];
            const run = @max(@sqrt((c.x - a.x) * (c.x - a.x) + (c.z - a.z) * (c.z - a.z)), 0.01);
            const tx = (c.x - a.x) / run;
            const tz = (c.z - a.z) / run;

            for ([_]f32{ -1, 1 }) |side| {
                for (0..3) |row| {
                    const gap = 1.3 + 2.2 * (@as(f32, @floatFromInt(row)) + g.roll());
                    const off = side * (8.6 + gap);
                    const drift = g.roll() * 2 - 1;
                    const x = sample.x + tz * off + tx * drift;
                    const z = sample.z - tx * off + tz * drift;

                    if (terrain.roadDistance(x, z) < 7 + gap or terrain.height(x, z) < def.floor_y + 0.8) continue;

                    _ = g.sow(g.garden.verge, x, z, 1 - 0.22 * @as(f32, @floatFromInt(row)));
                }
            }
        }
    }

    fn meadowEdges(g: *Grower) void {
        const stubble = Pick{ .e = .straw_b, .lo = 0.68, .hi = 1.1 };

        for (0..list.items.len) |i| {
            const bush = list.items[i];

            if (bush.kind != kit.kindOf(.maquis_a) and bush.kind != kit.kindOf(.maquis_b) and bush.kind != kit.kindOf(.maquis_c)) continue;
            if (bush.pos.z < -4 or spot(bush.pos.x, bush.pos.z, 47) > 0.42) continue;

            const yaw = bush.yaw;
            const drift = 1.2 + 4.5 * g.roll();
            const x = bush.pos.x + @cos(yaw) * drift;
            const z = bush.pos.z + @sin(yaw) * drift;

            if (!g.plant(stubble, x, z, 1, null)) continue;

            const tuft = list.pop().?;
            list.items[i] = tuft;
            g.strew(stubble, x, z, yaw + 0.7, 0.6, 1.5);
            g.strew(stubble, x, z, yaw - 0.9, 0.6, 1.8);
        }

        const grass = Pick{ .e = .cogon_b, .lo = 0.43, .hi = 0.71 };
        const count = list.items.len;
        var donor: usize = 0;

        for (world.placements) |pl| {
            if (!std.mem.eql(u8, props.info(pl.kind).file, "islands/haystack.glb")) continue;

            for (0..16) |k| {
                if (spot(pl.pos.x, pl.pos.z, @intCast(52 + k)) > g.thin) continue;

                while (donor < count) : (donor += 1) {
                    const bush = list.items[donor];
                    if (bush.pos.z < -4 or spot(bush.pos.x, bush.pos.z, 48) > 0.45) continue;
                    if (bush.kind == kit.kindOf(.maquis_a) or bush.kind == kit.kindOf(.maquis_b) or bush.kind == kit.kindOf(.maquis_c)) break;
                }
                if (donor == count) return;

                const yaw = pl.yaw + 2.39996 * @as(f32, @floatFromInt(k));
                const drift = 2 + 6.7 * g.roll();
                const x = pl.pos.x + @cos(yaw) * drift;
                const z = pl.pos.z + @sin(yaw) * drift;

                if (!g.plant(grass, x, z, 1, null)) continue;

                const tuft = list.pop().?;
                list.items[donor] = tuft;
                donor += 1;
                g.strew(stubble, x, z, yaw, 0.55, 1.1);
                g.strew(stubble, x, z, yaw, 0.8, 1.5);
            }
        }
    }

    fn mineVerge(g: *Grower) void {
        if (list.items.len == 0) return;

        const Form = enum { sage, grass, gravel };
        const bend = [_]struct { f32, f32, Form, f32 }{
            .{ -39.88, -56.24, .sage, 0.88 },
            .{ -38.80, -56.43, .sage, 0.80 },
            .{ -37.89, -56.04, .sage, 0.74 },
            .{ -39.44, -55.57, .grass, 0.62 },
            .{ -38.42, -55.38, .grass, 0.51 },
            .{ -40.69, -55.70, .grass, 0.70 },
            .{ -40.07, -55.41, .grass, 0.80 },
            .{ -39.22, -57.54, .grass, 0.62 },
            .{ -38.39, -57.92, .sage, 0.73 },
            .{ -37.32, -58.41, .sage, 0.65 },
            .{ -36.61, -58.68, .grass, 0.81 },
            .{ -35.53, -58.32, .grass, 0.59 },
            .{ -33.72, -55.26, .sage, 0.61 },
            .{ -32.85, -55.79, .sage, 0.79 },
            .{ -31.73, -55.42, .sage, 0.68 },
            .{ -32.39, -55.01, .grass, 0.59 },
            .{ -31.29, -54.98, .grass, 0.72 },
            .{ -30.45, -55.65, .grass, 0.53 },
            .{ -30.17, -56.37, .sage, 0.82 },
            .{ -29.14, -56.73, .sage, 0.72 },
            .{ -28.35, -55.79, .grass, 0.64 },
            .{ -26.03, -57.25, .sage, 0.81 },
            .{ -25.21, -57.61, .grass, 0.76 },
            .{ -23.81, -56.75, .sage, 0.69 },
            .{ -22.84, -56.51, .grass, 0.77 },
            .{ -40.36, -54.47, .gravel, 0.60 },
            .{ -37.67, -54.32, .gravel, 0.52 },
            .{ -33.16, -54.52, .gravel, 0.67 },
            .{ -29.24, -54.74, .gravel, 0.62 },
        };

        for (bend) |site| {
            const x, const z, const form, const cap = site;
            if (spot(x, z, 33) > g.thin or g.walled(x, z) or g.read(g.grown, g.grown_n, 1 / cell, x, z)) continue;

            const slope = slopeAt(x, z);
            const lane = z + 51.6 + 0.8 * @sin(x * 0.075 + 1);

            if (slope > 1.15 or lane > -3.1 or terrain.townMask(x, z) > 0.35 or terrain.roadDistance(x, z) < terrain.road_half + 2) continue;
            if (form == .gravel and slope > 0.36) continue;

            const start: usize = @intFromFloat(spot(x, z, 41) * @as(f32, @floatFromInt(list.items.len)));

            for (0..list.items.len) |j| {
                const donor = &list.items[(start + j) % list.items.len];
                if (@max(@abs(donor.pos.x), @abs(donor.pos.z)) < 62) continue;

                const k = donor.kind;
                const matches = switch (form) {
                    .sage => k == kit.kindOf(.sage_a) or k == kit.kindOf(.sage_b) or k == kit.kindOf(.sage_c),
                    .grass => k == kit.kindOf(.straw_a) or k == kit.kindOf(.straw_b),
                    .gravel => k == kit.kindOf(.pear_a),
                };
                if (!matches) continue;

                const size = @min(donor.scale, cap);
                const sink = if (form == .gravel) 0.44 * slope else 0.08 + 0.20 * slope;
                const room = size * @as(f32, if (form == .sage) 0.34 else 0.18);

                donor.* = .{
                    .kind = if (form == .gravel) kit.kindOf(.verge_gravel) else k,
                    .pos = .{ .x = x, .y = terrain.height(x, z) - size * sink, .z = z },
                    .yaw = spot(x, z, 49) * std.math.tau,
                    .scale = size,
                };
                g.fill(g.grown, g.grown_n, 1 / cell, x - room, z - room, x + room, z + room);
                break;
            }
        }
    }

    fn sweep(g: *Grower) void {
        const step = g.garden.pace;
        const n: usize = @intFromFloat(2 * g.half / step);

        for (0..n) |j| {
            for (0..n) |i| {
                const x = -g.half + (@as(f32, @floatFromInt(i)) + g.roll()) * step;
                const z = -g.half + (@as(f32, @floatFromInt(j)) + g.roll()) * step;

                if (g.soil(x, z) == 0) continue;

                const up = terrain.normal(x, z);
                const here = @sqrt(up.x * up.x + up.z * up.z) / @max(up.y, 0.05);

                if (here > g.garden.steep) continue;

                const flat = @max(@sqrt(up.x * up.x + up.z * up.z), 0.001);
                const above = slopeAt(x - up.x / flat * 2.6, z - up.z / flat * 2.6);

                if (above > 1.05 and g.garden.cliff.full > 0) {
                    _ = g.sow(g.garden.cliff, x, z, 1);
                } else if (here > 0.26 and g.garden.bank.full > 0) {
                    _ = g.sow(g.garden.bank, x, z, terrain.smooth(0.20, 0.42, here));
                } else if (g.garden.edge.full > 0 and trailed(x, z)) {
                    _ = g.sow(g.garden.edge, x, z, 1);
                } else {
                    _ = g.sow(g.garden.open, x, z, 1);
                }
            }
        }
    }
};

fn potted(e: E) bool {
    return switch (e) {
        .pot_a, .pot_b => true,
        else => false,
    };
}

fn trailed(x: f32, z: f32) bool {
    if (terrain.current != .forest) return false;

    const d = maps.forest.trailDist(x, z);

    return d > 1.7 and d < 3.1;
}

fn trailNear(x: f32, z: f32) bool {
    return terrain.current == .forest and maps.forest.trailDist(x, z) < 2.0;
}

fn wild(x: f32, z: f32) f32 {
    if (terrain.current == .battle_island) {
        const land = maps.battle_island.land;

        if (land.height(x, z) < 2.2 or land.airside(x, z) > 0.01 or land.field(x, z).on > 0 or !maps.battle_island.plants.open(x, z, 0.4)) return 0;

        return 1;
    }

    const land = maps.battle_volcano.landscape;
    const roads = maps.battle_volcano.roads_map;

    if (land.natural(x, z) < 2.4 or land.paved(x, z) > 0.02 or land.lava.at(x, z).gap < 12 or roads.distance(x, z) < roads.half_width + 1.4 or maps.battle_plants.taken(x, z, 0.4)) return 0;

    return terrain.smooth(0.15, 0.55, land.lush(x, z)) * (1 - land.ashfall(x, z));
}
