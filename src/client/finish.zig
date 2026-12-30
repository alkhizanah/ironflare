const std = @import("std");
const rl = @import("raylib");

pub const Class = enum(u8) { matte, metal, rust, painted_metal, painted_wood, wood, stone, glass };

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

// Painted props have their own UV charts. Only classify known surfaces,
// never infer a finish from a position on one of the legacy atlases.
const painted_finishes = std.StaticStringMap(Class).initComptime(.{
    .{ "alpine/boulders.glb", .stone },
    .{ "alpine/cordwood.glb", .wood },
    .{ "alpine/logs.glb", .wood },
    .{ "alpine/outcrop.glb", .stone },
    .{ "alpine/rope.glb", .metal },
    .{ "alpine/slab.glb", .stone },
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
