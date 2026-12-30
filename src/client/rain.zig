const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const rlgl = @import("rlgl");
const pvs = @import("pvs.zig");
const Vec3 = shared.math.Vec3;

// A small rolling grid in world metres. Only entering cells query the
// collision grid. Conservative roof coverage also protects the edge of eaves.
const side = 19;
const Streak = struct {
    x: f32,
    z: f32,
    size: f32,
    phase: f32,
    drift: f32,
};
const Cell = struct {
    x: i32 = std.math.minInt(i32),
    z: i32 = 0,
    top: f32 = 0,
    drops: [17]Streak = undefined,
};
var cells: [side * side]Cell = @splat(.{});

pub fn reset() void {
    cells = @splat(.{});
}

fn column(ix: i32, iz: i32, x: f32, z: f32) *const Cell {
    const cell = &cells[@intCast(@mod(iz, side) * side + @mod(ix, side))];
    if (cell.x != ix or cell.z != iz) {
        const rect = shared.geom.Rect{ .min_x = x - 1, .max_x = x + 1, .min_z = z - 1, .max_z = z + 1 };
        var near = shared.grid.rect(shared.world.pieces, rect);
        var top = shared.terrain.height(x, z);
        while (near.next()) |part| top = @max(top, part.shape.topOver(rect) orelse continue);
        cell.* = .{ .x = ix, .z = iz, .top = top };
        // Only the wrap height and wind offset vary during a cell's lifetime.
        var seed = @as(u32, @bitCast(ix)) *% 0x9e3779b9 ^ @as(u32, @bitCast(iz)) *% 0x85ebca6b;
        for (&cell.drops) |*streak| {
            const px = x + random(&seed) * 1.52 - 0.76;
            const pz = z + random(&seed) * 1.96 - 0.98;
            const size = random(&seed);
            const phase = random(&seed) * 16;
            streak.* = .{ .x = px, .z = pz, .size = size, .phase = phase, .drift = 0.024 + 0.003 * random(&seed) };
        }
    }
    return cell;
}

fn random(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;
    return @as(f32, @floatFromInt(seed.* >> 8)) / 16777216;
}

// Draw into the existing blended particle batch with depth testing. Lines
// need no triangle geometry or depth copy, even on the direct GLES path.
pub fn draw(eye: Vec3, time: f32) void {
    const view = pvs.fromEye(eye);
    const woodland = shared.terrain.current == .forest_race;
    const opacity: f32 = if (woodland) 0.44 else 1;
    const shutter: f32 = if (woodland) 0.54 else 1;
    const start_x = @as(i32, @intFromFloat(@floor(eye.x / 2))) - side / 2;
    const start_z = @as(i32, @intFromFloat(@floor(eye.z / 2))) - side / 2;
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlBegin(rlgl.RL_LINES);
    for (0..side) |row| {
        const iz = start_z + @as(i32, @intCast(row));
        const z = @as(f32, @floatFromInt(iz)) * 2 + 1;
        for (0..side) |col| {
            const ix = start_x + @as(i32, @intCast(col));
            const x = @as(f32, @floatFromInt(ix)) * 2 + 1;
            const d2 = (x - eye.x) * (x - eye.x) + (z - eye.z) * (z - eye.z);
            const center = Vec3{ .x = x, .y = eye.y + 2, .z = z };
            if (d2 >= 324) continue;
            // Each column is only two metres wide. Bound the vertical wrap
            // interval and the longest tail before generating its 17 streaks.
            if (!gfx.boxVisible(.{
                .min = .{ .x = x - 1, .y = eye.y - 6, .z = z - 1 },
                .max = .{ .x = x + 1, .y = eye.y + 10.75, .z = z + 1 },
            }) or !view.visible(center, 1.5)) continue;
            const cell = column(ix, iz, x, z);
            const top = cell.top;
            if (top > eye.y + 10) continue;
            // Limit near-camera streaks and blend distant cells out before culling.
            const reach = shutter * @min(1, 0.43 + d2 * 0.032);
            const fade = opacity * @min(1, (324 - d2) * 0.006) * (1 - d2 * 0.0011);
            for (&cell.drops) |drop| {
                const size = drop.size;
                const t = drop.phase - time * (8 + 4 * size);
                const pz = drop.z;
                const y = t - @floor((t - eye.y + 6) / 16) * 16;
                // Tilt and displacement follow a world-space breeze. Keep the
                // whole trajectory inside the footprint tested for shelter.
                const drift = drop.drift;
                if (y <= top) continue;
                const px = drop.x + std.math.clamp(top + 8 - y, -8, 8) * drift;
                if ((px - eye.x) * (px - eye.x) + (pz - eye.z) * (pz - eye.z) < 1.4) continue;
                const tip = Vec3{ .x = px, .y = y, .z = pz };
                if (!gfx.sphereVisible(tip, 0.75)) continue;
                rlgl.rlColor4ub(198, 219, 239, @intFromFloat((68 + size * 128) * fade));
                rlgl.rlVertex3f(px, y, pz);
                rlgl.rlColor4ub(184, 212, 241, 0);
                const length = (0.22 + size * 0.5) * reach;
                rlgl.rlVertex3f(px - length * drift, y + length, pz);
            }
        }
    }
    rlgl.rlEnd();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableDepthMask();
}
