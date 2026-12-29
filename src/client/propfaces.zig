// Some exported kit parts repeat faces. Work on their final index streams at
// load time, after AO and detail passes that depend on the original ordering.
const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");

const affected = std.StaticStringMap(void).initComptime(.{
    .{"alpine/lookout.glb"},      .{"alpine/pylon.glb"},       .{"alpine/top.glb"},
    .{"construction/cabins.glb"}, .{"construction/frame.glb"}, .{"construction/tower.glb"},
    .{"construction/tower2.glb"}, .{"forest/logcabin.glb"},    .{"forest/lookout.glb"},
    .{"forest/porch.glb"},        .{"frontier_ph/slab.glb"},   .{"japan/corner.glb"},
    .{"japan/shop2.glb"},         .{"japan/tower.glb"},        .{"japan/wide.glb"},
});

fn same(a: [3]u16, b: [3]u16) bool {
    // A cyclic rotation preserves winding. Reflections can be intentional backs.
    return (a[0] == b[0] and a[1] == b[1] and a[2] == b[2]) or
        (a[0] == b[1] and a[1] == b[2] and a[2] == b[0]) or
        (a[0] == b[2] and a[1] == b[0] and a[2] == b[1]);
}

fn dedup(indices: []u16, next: []u16) usize {
    const end = std.math.maxInt(u16);
    var heads: [2048]u16 = @splat(end);
    var kept: usize = 0;
    faces: for (0..indices.len / 3) |i| {
        const tri = indices[3 * i ..][0..3].*;
        // Every rotation has the same sum. Look up the retained triangles,
        // never indices in the part of the buffer about to be overwritten.
        const bucket = (@as(usize, tri[0]) + tri[1] + tri[2]) % heads.len;
        var id: usize = heads[bucket];
        while (id != end) : (id = next[id]) {
            if (same(tri, indices[3 * id ..][0..3].*)) continue :faces;
        }
        next[kept] = heads[bucket];
        heads[bucket] = @intCast(kept);
        if (kept != i) indices[3 * kept ..][0..3].* = tri;
        kept += 1;
    }
    return kept;
}

pub fn compact(model: rl.Model, file: []const u8) void {
    if (!affected.has(file)) return;
    for (model.meshes[0..@intCast(model.meshCount)]) |*part| {
        if (part.indices == null or part.triangleCount < 2 or part.triangleCount > std.math.maxInt(u16)) continue;
        const count: usize = @intCast(part.triangleCount);
        const next = std.heap.page_allocator.alloc(u16, count) catch continue;
        defer std.heap.page_allocator.free(next);
        const kept = dedup(part.indices[0 .. 3 * count], next);
        if (kept == count) continue;
        part.triangleCount = @intCast(kept);
        const slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES;
        if (part.vboId != null and part.vboId[slot] != 0)
            rl.UpdateMeshBuffer(part.*, slot, part.indices, @intCast(kept * 3 * @sizeOf(u16)), 0);
    }
}

test "keep stable face order, back faces, and unrelated hash collisions" {
    var indices = [_]u16{ 5, 2, 8, 2, 8, 5, 4, 3, 8, 5, 8, 2, 8, 5, 2, 4, 3, 8, 2, 8, 5 };
    var next: [indices.len / 3]u16 = undefined;
    const kept = dedup(&indices, &next);
    try std.testing.expectEqual(@as(usize, 3), kept);
    try std.testing.expectEqualSlices(u16, &.{ 5, 2, 8, 4, 3, 8, 5, 8, 2 }, indices[0 .. 3 * kept]);
}
