// One closest fixture per ground cell. Unlike a baked lightmap, the stored
// direction and height let walls, moving objects and snow respond separately.
const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const Vec3 = shared.math.Vec3;
const side = 256;
const Pixel = [4]u8;

pub const Source = struct { pos: Vec3, kind: u8 };

pub var found: [160]Source = undefined;
pub var found_n: usize = 0;

fn keep(pos: Vec3, kind: u8) void {
    if (found_n == found.len) return;

    found[found_n] = .{ .pos = pos, .kind = kind };
    found_n += 1;
}

pub const Grid = struct {
    texture: c_uint = 0,
    params: [4]f32 = @splat(0),

    pub fn release(g: *Grid) void {
        if (g.texture != 0) rlgl.rlUnloadTexture(g.texture);
        g.* = .{};
    }

    pub fn build(strength: f32) Grid {
        found_n = 0;

        if (strength == 0) return .{};
        const half = shared.terrain.half + 12;
        const cell = half * (2.0 / @as(f32, side));
        const data = std.heap.page_allocator.alloc(Pixel, side * side) catch return .{};
        defer std.heap.page_allocator.free(data);
        @memset(data, @splat(0));
        var sources: usize = 0;
        for ([_][]const shared.world.Placement{ shared.world.placements, shared.world.scenery }) |group| {
            for (group) |pl| {
                const info = shared.props.info(pl.kind);
                if (info.group != .street and info.group != .building) continue;
                const name = std.fs.path.stem(info.file);
                const h = info.max[1] * pl.scale;
                // Fixture bounds come from the same prop metadata as culling.
                // Open station canopies have two recessed bays under each beam.
                if (std.mem.eql(u8, info.file, "alpine/firepit.glb") and strength >= 1) {
                    var pos = pl.pos;
                    pos.y += 0.78 * pl.scale;
                    stamp(data, half, cell, pos, 6);
                    sources += 1;
                } else if (strength >= 1 and std.mem.startsWith(u8, info.file, "frontier/") and
                    named(name, &.{ "house_1", "house_3", "house_8", "house_11" }))
                {
                    var pos = pl.pos.add(shared.math.flatDir(pl.yaw).scale((info.max[2] - 0.46) * pl.scale));
                    pos.y += 2.42 * pl.scale;
                    stamp(data, half, cell, pos, 5);
                    sources += 1;
                } else if (std.mem.startsWith(u8, info.file, "alpine/") and
                    named(name, &.{ "logcabin", "cabin", "chalet", "washhouse", "ranger", "refuge", "starthut" }))
                {
                    // A recessed porch light faces out from the door, not
                    // through the centre of the roof or the building's back.
                    var pos = pl.pos.add(shared.math.flatDir(pl.yaw).scale((info.max[2] - 0.42) * pl.scale));
                    pos.y += @min(h * 0.61, 2.66 * pl.scale);
                    stamp(data, half, cell, pos, 5);
                    sources += 1;

                    if (strength > 1.2 and std.mem.eql(u8, name, "washhouse")) {
                        const along = shared.math.flatDir(pl.yaw + std.math.pi / 2.0).scale(3.3 * pl.scale);

                        stamp(data, half, cell, pos.add(along), 5);
                        stamp(data, half, cell, pos.sub(along), 5);
                        sources += 2;
                    }
                } else if (named(name, &.{ "lamp", "lantern", "flood", "streetlight", "lamppost", "lights" })) {
                    if (strength < 1 and std.mem.eql(u8, info.file, "alpine/flood.glb")) continue;
                    if (std.mem.eql(u8, std.mem.sliceTo(info.file, 0), "construction/lights.glb")) continue;

                    var pos = pl.pos;
                    pos.y += h * (if (h < 1) @as(f32, 0.52) else 0.92);
                    stamp(data, half, cell, pos, if (h < 1) 1 else if (h < 4) 2 else 3);
                    sources += 1;
                } else if (info.group == .building and named(name, &.{ "base", "top", "shelter", "pavilion" })) {
                    const width = (info.max[0] - info.min[0]) * pl.scale;
                    const depth = (info.max[2] - info.min[2]) * pl.scale;
                    const right = shared.math.flatDir(pl.yaw + std.math.pi / 2.0);
                    const front = shared.math.flatDir(pl.yaw);
                    // Match the pair of cross beams specified in alpinekit/houses.py.
                    const station = std.mem.eql(u8, info.file, "alpine/base.glb");
                    const bay_x = if (station) 3.98 * pl.scale else width * 0.20;
                    const bay_z = if (station) 3.62 * pl.scale else depth * 0.275;
                    for ([_]f32{ -1, 1 }) |x| {
                        for ([_]f32{ -1, 1 }) |z| {
                            var pos = pl.pos.add(right.scale(x * bay_x)).add(front.scale(z * bay_z));
                            pos.y += if (station) 3.06 * pl.scale else @min(3.16 * pl.scale, h * 0.64);
                            stamp(data, half, cell, pos, 4);
                            sources += 1;
                        }
                    }
                }
            }
        }
        if (sources == 0) return .{ .params = .{ 0, 0, 0, strength } };
        const tex = rlgl.rlLoadTexture(data.ptr, side, side, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, 1);
        if (tex == 0) return .{};
        rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_MAG_FILTER, rlgl.RL_TEXTURE_FILTER_NEAREST);
        rlgl.rlTextureParameters(tex, rlgl.RL_TEXTURE_MIN_FILTER, rlgl.RL_TEXTURE_FILTER_NEAREST);
        return .{ .texture = tex, .params = .{ half, cell, 1.0 / cell, strength } };
    }
};

fn named(name: []const u8, list: []const []const u8) bool {
    for (list) |item| if (std.mem.eql(u8, name, item)) return true;
    return false;
}

fn bound(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v), 0, side));
}

fn stamp(data: []Pixel, half: f32, cell: f32, pos: Vec3, kind: u8) void {
    keep(pos, kind);

    const cx = (pos.x + half) / cell;
    const cz = (pos.z + half) / cell;
    const reach = 12 / cell;
    const y: u16 = @intFromFloat(std.math.clamp(@round((pos.y + 128) * 16), 0, 8191));
    for (bound(cz - reach)..bound(cz + reach + 1)) |z| {
        const dz = @round((cz - @as(f32, @floatFromInt(z)) - 0.5) * cell * 10);
        for (bound(cx - reach)..bound(cx + reach + 1)) |x| {
            const dx = @round((cx - @as(f32, @floatFromInt(x)) - 0.5) * cell * 10);
            const d2 = dx * dx + dz * dz;
            if (d2 > 120 * 120) continue;
            const px = &data[z * side + x];
            if (px[3] != 0) {
                const old_x = @as(f32, @floatFromInt(px[0])) - 128;
                const old_z = @as(f32, @floatFromInt(px[1])) - 128;
                if (old_x * old_x + old_z * old_z <= d2) continue;
            }
            px.* = .{ @intFromFloat(dx + 128), @intFromFloat(dz + 128), @truncate(y), (kind << 5) | @as(u8, @intCast(y >> 8)) };
        }
    }
}
