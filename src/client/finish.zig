const std = @import("std");
const rl = @import("raylib");

pub const Class = enum(u8) { matte, metal, rust, painted_metal, painted_wood, wood, stone, glass, plaster, concrete, clay, cloth, straw, snow, wood_across, painted_wood_across };

pub const lowest_alpha: u8 = 248;

pub fn alpha(class: Class) u8 {
    return 255 - @as(u8, @backingInt(class));
}

const Cell = struct { x: f32, y: f32, w: f32, h: f32, class: Class };

const frontier_cells = [_]Cell{
    .{ .x = 0, .y = 0, .w = 512, .h = 384, .class = .wood },
    .{ .x = 512, .y = 0, .w = 512, .h = 384, .class = .painted_wood },
    .{ .x = 1024, .y = 0, .w = 512, .h = 384, .class = .painted_wood },
    .{ .x = 1536, .y = 0, .w = 512, .h = 384, .class = .painted_wood },
    .{ .x = 0, .y = 384, .w = 512, .h = 384, .class = .stone },
    .{ .x = 512, .y = 384, .w = 512, .h = 384, .class = .stone },
    .{ .x = 1024, .y = 384, .w = 512, .h = 384, .class = .wood },
    .{ .x = 1536, .y = 384, .w = 512, .h = 384, .class = .metal },
    .{ .x = 0, .y = 768, .w = 512, .h = 384, .class = .stone },
    .{ .x = 512, .y = 768, .w = 512, .h = 384, .class = .stone },
    .{ .x = 1024, .y = 768, .w = 512, .h = 192, .class = .stone },
    .{ .x = 1024, .y = 960, .w = 512, .h = 192, .class = .wood },
    .{ .x = 512, .y = 1152, .w = 512, .h = 384, .class = .glass },
    .{ .x = 1024, .y = 1280, .w = 512, .h = 256, .class = .stone },
    .{ .x = 1536, .y = 1152, .w = 512, .h = 384, .class = .rust },
    .{ .x = 0, .y = 1536, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 512, .y = 1536, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 1024, .y = 1536, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 1536, .y = 1536, .w = 512, .h = 256, .class = .wood },
    .{ .x = 1024, .y = 1664, .w = 512, .h = 64, .class = .wood },
    .{ .x = 1024, .y = 1728, .w = 512, .h = 64, .class = .rust },
    .{ .x = 0, .y = 1792, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 512, .y = 1792, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 1024, .y = 1792, .w = 512, .h = 128, .class = .painted_wood },
    .{ .x = 0, .y = 1920, .w = 1536, .h = 128, .class = .wood },
    .{ .x = 1536, .y = 1792, .w = 224, .h = 156, .class = .stone },
    .{ .x = 1824, .y = 1792, .w = 224, .h = 156, .class = .painted_wood },
    .{ .x = 1536, .y = 1952, .w = 256, .h = 96, .class = .painted_wood },
    .{ .x = 1792, .y = 1952, .w = 256, .h = 96, .class = .wood },
};

const alpine_cells = [_]Cell{
    .{ .x = 0, .y = 0, .w = 128, .h = 96, .class = .stone },
    .{ .x = 128, .y = 0, .w = 288, .h = 96, .class = .wood },
    .{ .x = 416, .y = 0, .w = 96, .h = 96, .class = .wood },
    .{ .x = 0, .y = 96, .w = 384, .h = 96, .class = .stone },
    .{ .x = 384, .y = 96, .w = 128, .h = 96, .class = .painted_metal },
    .{ .x = 0, .y = 192, .w = 128, .h = 96, .class = .stone },
    .{ .x = 320, .y = 192, .w = 64, .h = 48, .class = .stone },
    .{ .x = 320, .y = 240, .w = 64, .h = 48, .class = .glass },
    .{ .x = 384, .y = 192, .w = 128, .h = 96, .class = .glass },
    .{ .x = 128, .y = 288, .w = 64, .h = 96, .class = .painted_wood },
    .{ .x = 192, .y = 288, .w = 128, .h = 64, .class = .painted_metal },
    .{ .x = 320, .y = 288, .w = 64, .h = 96, .class = .painted_metal },
    .{ .x = 384, .y = 288, .w = 128, .h = 48, .class = .wood },
    .{ .x = 384, .y = 336, .w = 64, .h = 48, .class = .glass },
    .{ .x = 0, .y = 352, .w = 128, .h = 32, .class = .wood },
    .{ .x = 0, .y = 384, .w = 512, .h = 128, .class = .wood },
};

const forest_cells = [_]Cell{
    .{ .x = 0, .y = 0, .w = 256, .h = 64, .class = .rust },
    .{ .x = 256, .y = 0, .w = 256, .h = 80, .class = .rust },
    .{ .x = 256, .y = 80, .w = 256, .h = 48, .class = .painted_metal },
    .{ .x = 0, .y = 64, .w = 128, .h = 64, .class = .rust },
    .{ .x = 128, .y = 64, .w = 128, .h = 64, .class = .rust },
    .{ .x = 0, .y = 192, .w = 64, .h = 32, .class = .painted_metal },
    .{ .x = 192, .y = 192, .w = 64, .h = 64, .class = .rust },
    .{ .x = 256, .y = 128, .w = 128, .h = 128, .class = .rust },
    .{ .x = 384, .y = 128, .w = 128, .h = 128, .class = .rust },
};

const islands_cells = [_]Cell{
    .{ .x = 0, .y = 0, .w = 128, .h = 128, .class = .stone },
    .{ .x = 256, .y = 0, .w = 128, .h = 128, .class = .stone },
    .{ .x = 384, .y = 0, .w = 66, .h = 74, .class = .wood },
    .{ .x = 384, .y = 106, .w = 128, .h = 22, .class = .painted_wood },
    .{ .x = 256, .y = 128, .w = 36, .h = 64, .class = .painted_wood },
    .{ .x = 292, .y = 128, .w = 28, .h = 32, .class = .wood },
    .{ .x = 292, .y = 160, .w = 28, .h = 32, .class = .painted_metal },
    .{ .x = 320, .y = 128, .w = 64, .h = 64, .class = .painted_wood },
    .{ .x = 468, .y = 170, .w = 36, .h = 58, .class = .glass },
    .{ .x = 422, .y = 224, .w = 42, .h = 26, .class = .painted_metal },
    .{ .x = 64, .y = 256, .w = 64, .h = 36, .class = .metal },
    .{ .x = 32, .y = 292, .w = 32, .h = 28, .class = .glass },
    .{ .x = 64, .y = 292, .w = 64, .h = 28, .class = .painted_metal },
    .{ .x = 128, .y = 256, .w = 64, .h = 64, .class = .wood },
    .{ .x = 192, .y = 256, .w = 64, .h = 64, .class = .stone },
    .{ .x = 256, .y = 256, .w = 64, .h = 64, .class = .stone },
    .{ .x = 448, .y = 256, .w = 64, .h = 64, .class = .wood },
};

const Atlas = struct { prefix: []const u8, size: [2]f32, cells: []const Cell };

const atlases = [_]Atlas{
    .{ .prefix = "frontier/", .size = .{ 2048, 2048 }, .cells = &frontier_cells },
    .{ .prefix = "alpine/", .size = .{ 512, 512 }, .cells = &alpine_cells },
    .{ .prefix = "forest/", .size = .{ 512, 256 }, .cells = &forest_cells },
    .{ .prefix = "islands/", .size = .{ 512, 320 }, .cells = &islands_cells },
};

fn cellClass(atlas: Atlas, u: f32, v: f32) Class {
    const x = u * atlas.size[0];
    const y = v * atlas.size[1];

    for (atlas.cells) |c| {
        if (x >= c.x and x < c.x + c.w and y >= c.y and y < c.y + c.h) return c.class;
    }

    return .matte;
}

// Each Frontier house has a separate painted atlas. These bounds follow
// the UV islands of the actual painted sheets, independent of texture size.
// Leave blank space, hardware, signs and small shared islands unclassified.
fn region(x0: f32, y0: f32, x1: f32, y1: f32, class: Class) Cell {
    return .{ .x = x0, .y = y0, .w = x1 - x0, .h = y1 - y0, .class = class };
}

const house_charts = std.StaticStringMap([]const Cell).initComptime(.{
    .{ "frontier/house_0.glb", &.{
        region(0, 0, 2, 0.63, .stone),
        region(0.01, 0.64, 0.17, 0.85, .wood),
        region(0.39, 0.64, 0.48, 0.77, .glass),
        region(0.48, 0.64, 0.66, 0.77, .painted_wood),
        region(0.67, 0.64, 0.83, 0.77, .glass),
    } },
    .{ "frontier/house_1.glb", &.{
        region(0, 0, 0.29, 0.28, .rust),
        region(0, 0.28, 0.78, 0.52, .painted_wood),
        region(0.79, 0.20, 0.99, 0.35, .glass),
        region(0, 0.65, 0.54, 0.76, .wood),
        region(0, 0.76, 0.49, 0.86, .painted_wood),
        region(0, 0.86, 0.69, 1, .wood),
    } },
    .{ "frontier/house_3.glb", &.{
        region(0, 0, 0.32, 0.30, .rust),
        region(0, 0.30, 0.90, 0.565, .painted_wood),
        region(0.14, 0.57, 0.41, 0.72, .glass),
        region(0.42, 0.57, 1, 0.69, .wood),
        region(0, 0.85, 0.79, 1, .wood),
    } },
    .{ "frontier/house_4.glb", &.{
        region(0, 0, 1, 0.27, .stone),
        region(0, 0.27, 0.15, 0.53, .wood),
        region(0.20, 0.48, 0.35, 0.63, .glass),
        region(0.36, 0.48, 0.82, 0.62, .rust),
        region(0.84, 0.48, 0.94, 0.59, .glass),
        region(0.36, 0.62, 0.74, 0.73, .stone),
        region(0, 0.74, 0.92, 0.79, .stone),
        region(0, 0.80, 0.97, 0.89, .wood),
    } },
    .{ "frontier/house_6.glb", &.{
        region(0, 0, 0.81, 0.24, .painted_wood),
        region(0, 0.24, 0.92, 0.45, .wood),
        region(0.27, 0.45, 0.76, 0.63, .painted_wood),
        region(0.77, 0.46, 0.86, 0.59, .glass),
        region(0.77, 0.60, 0.95, 0.73, .glass),
        region(0, 0.66, 0.20, 0.76, .stone),
        region(0, 0.86, 0.70, 1, .wood),
    } },
    .{ "frontier/house_7.glb", &.{
        region(0, 0, 0.79, 0.28, .painted_wood),
        region(0, 0.29, 0.80, 0.48, .wood),
        region(0.81, 0.26, 0.96, 0.42, .glass),
        region(0, 0.49, 0.12, 0.62, .glass),
        region(0.13, 0.49, 0.70, 0.62, .wood),
        region(0, 0.70, 0.73, 0.85, .wood),
    } },
    .{ "frontier/house_8.glb", &.{
        region(0, 0, 0.17, 0.31, .stone),
        region(0.18, 0, 0.74, 0.31, .painted_wood),
        region(0.18, 0.32, 0.55, 0.58, .rust),
        region(0.67, 0.46, 0.79, 0.57, .glass),
        region(0, 0.59, 0.49, 0.73, .rust),
        region(0, 0.83, 0.62, 0.91, .wood),
    } },
    .{ "frontier/house_10.glb", &.{
        region(0, 0, 0.71, 0.34, .wood),
        region(0, 0.35, 0.95, 0.60, .wood),
        region(0, 0.61, 0.28, 0.83, .painted_wood),
        region(0.40, 0.61, 0.51, 0.73, .glass),
        region(0.58, 0.61, 0.66, 0.71, .glass),
        region(0, 0.85, 0.80, 1, .wood),
    } },
    .{ "frontier/house_11.glb", &.{
        region(0, 0, 0.51, 0.38, .painted_wood),
        region(0.52, 0, 0.94, 0.27, .rust),
        region(0.65, 0.28, 0.75, 0.38, .glass),
        region(0.84, 0.28, 0.94, 0.37, .glass),
        region(0, 0.53, 0.51, 0.66, .wood),
        region(0, 0.68, 0.55, 0.78, .painted_wood),
        region(0, 0.79, 0.44, 0.86, .stone),
        region(0, 0.87, 0.58, 1, .wood),
    } },
});

// Painted props have their own UV charts. Only classify known surfaces,
// never infer a finish from a position on one of the legacy atlases.
const painted_finishes = std.StaticStringMap(Class).initComptime(.{
    .{ "alpine/boulders.glb", .stone },
    .{ "alpine/cairn.glb", .stone },
    .{ "alpine/cordwood.glb", .wood },
    .{ "alpine/logs.glb", .wood },
    .{ "alpine/outcrop.glb", .stone },
    .{ "alpine/rope.glb", .metal },
    .{ "alpine/slab.glb", .stone },
    .{ "construction/barrier.glb", .painted_metal },
    .{ "construction/blocks.glb", .stone },
    .{ "construction/box_blue.glb", .painted_metal },
    .{ "construction/box_green.glb", .painted_metal },
    .{ "construction/box_red.glb", .painted_metal },
    .{ "construction/core.glb", .stone },
    .{ "construction/crane.glb", .painted_metal },
    .{ "construction/fence.glb", .metal },
    .{ "construction/framebay.glb", .rust },
    .{ "construction/genset.glb", .painted_metal },
    .{ "construction/pilewall.glb", .rust },
    .{ "construction/pipes.glb", .stone },
    .{ "construction/precast.glb", .stone },
    .{ "construction/rebar.glb", .rust },
    .{ "construction/sign.glb", .painted_metal },
    .{ "construction/silo.glb", .painted_metal },
    .{ "construction/skip.glb", .painted_metal },
    .{ "construction/timber.glb", .wood },
    .{ "construction/vault.glb", .painted_metal },
    .{ "forest/bench.glb", .wood },
    .{ "forest/boulder.glb", .stone },
    .{ "forest/cordwood.glb", .wood },
    .{ "forest/dock.glb", .wood },
    .{ "forest/fence.glb", .wood },
    .{ "forest/firewood.glb", .wood },
    .{ "forest/rack.glb", .wood },
    .{ "forest/rock.glb", .stone },
    .{ "forest/spire.glb", .stone },
    .{ "forest/table.glb", .wood },
    .{ "frontier/bench.glb", .wood },
    .{ "frontier/fence.glb", .wood },
    .{ "frontier/mesa_0.glb", .stone },
    .{ "frontier/mesa_1.glb", .stone },
    .{ "frontier/mesa_2.glb", .stone },
    .{ "frontier/pillar.glb", .stone },
    .{ "frontier/rock_0.glb", .stone },
    .{ "frontier/rock_1.glb", .stone },
    .{ "frontier/rock_2.glb", .stone },
    .{ "frontier/rock_3.glb", .stone },
    .{ "frontier/rock_4.glb", .stone },
    .{ "islands/block.glb", .stone },
    .{ "islands/crates.glb", .wood },
    .{ "islands/quay.glb", .stone },
    .{ "islands/stair.glb", .stone },
    .{ "islands/swall.glb", .stone },
    .{ "islands/tank.glb", .metal },
    .{ "japan/ac.glb", .painted_metal },
    .{ "japan/bikerack.glb", .metal },
    .{ "japan/blockwall.glb", .stone },
    .{ "japan/crate.glb", .wood },
    .{ "japan/firewood.glb", .wood },
    .{ "japan/guardrail.glb", .metal },
    .{ "japan/meter.glb", .painted_metal },
    .{ "japan/postbox.glb", .painted_metal },
    .{ "japan/rock.glb", .stone },
    .{ "japan/shutter.glb", .painted_metal },
    .{ "japan/stonefence.glb", .stone },
    .{ "japan/toolshed.glb", .painted_metal },
    .{ "volcano/columns_a.glb", .stone },
    .{ "volcano/columns_b.glb", .stone },
    .{ "volcano/crust_a.glb", .stone },
    .{ "volcano/crust_b.glb", .stone },
    .{ "volcano/dome.glb", .painted_metal },
    .{ "volcano/stack_a.glb", .stone },
    .{ "volcano/stack_b.glb", .stone },
    .{ "volcano/steps.glb", .stone },
});

pub fn assignPainted(model: rl.Model, file: []const u8) void {
    if (house_charts.get(file)) |cells| {
        return fill(model, .{ .prefix = file, .size = .{ 1, 1 }, .cells = cells });
    }
    const class = painted_finishes.get(file) orelse return;
    const alpine = std.mem.startsWith(u8, file, "alpine/");
    for (model.meshes[0..@intCast(model.meshCount)], 0..) |part, i| {
        // Alpine's additional material is the snow cap.
        if (part.colors == null or (alpine and model.meshMaterial[i] != 1)) continue;
        var changed = false;
        for (0..@as(usize, @intCast(part.vertexCount))) |v| {
            const tag = &part.colors[v * 4 + 3];
            if (tag.* != 255) continue;
            tag.* = alpha(class);
            changed = true;
        }
        if (changed) rl.UpdateMeshBuffer(part, 3, part.colors, part.vertexCount * 4, 0);
    }
}

pub fn assign(model: rl.Model, file: []const u8) void {
    for (atlases) |atlas| {
        if (std.mem.startsWith(u8, file, atlas.prefix)) return fill(model, atlas);
    }
}

fn fill(model: rl.Model, atlas: Atlas) void {
    for (model.meshes[0..@intCast(model.meshCount)]) |part| {
        if (part.colors == null or part.texcoords == null) continue;

        const count: usize = @intCast(part.triangleCount);
        var changed = false;

        for (0..count) |t| {
            var corner: [3]usize = undefined;
            var u: f32 = 0;
            var v: f32 = 0;

            for (&corner, 0..) |*at, k| {
                at.* = if (part.indices != null) part.indices[t * 3 + k] else t * 3 + k;
                u += part.texcoords[at.* * 2] / 3;
                v += part.texcoords[at.* * 2 + 1] / 3;
            }

            const class = cellClass(atlas, u, v);

            if (class == .matte) continue;

            for (corner) |at| {
                if (part.colors[at * 4 + 3] != 255) continue;

                part.colors[at * 4 + 3] = alpha(class);
                changed = true;
            }
        }

        if (changed) rl.UpdateMeshBuffer(part, 3, part.colors, part.vertexCount * 4, 0);
    }
}
