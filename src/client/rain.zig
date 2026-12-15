const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const rlgl = @import("rlgl");
const pvs = @import("pvs.zig");
const Vec3 = shared.math.Vec3;

// A small rolling grid in world metres. Only entering cells query the
// collision grid. Conservative roof coverage also protects the edge of eaves.
const side = 19;
const Cell = struct {
    x: i32 = std.math.minInt(i32),
    z: i32 = 0,
    top: f32 = 0,
};
var cells: [side * side]Cell = @splat(.{});

pub fn reset() void {
    cells = @splat(.{});
}

fn roof(ix: i32, iz: i32, x: f32, z: f32) f32 {
    const cell = &cells[@intCast(@mod(iz, side) * side + @mod(ix, side))];
    if (cell.x != ix or cell.z != iz) {
        const rect = shared.geom.Rect{ .min_x = x - 1, .max_x = x + 1, .min_z = z - 1, .max_z = z + 1 };
        var near = shared.grid.rect(shared.world.pieces, rect);
        var top = shared.terrain.height(x, z);
        while (near.next()) |part| top = @max(top, part.shape.topOver(rect) orelse continue);
        cell.* = .{ .x = ix, .z = iz, .top = top };
    }
    return cell.top;
}

fn random(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;
    return @as(f32, @floatFromInt(seed.* >> 8)) / 16777216;
}

// Draw into the existing blended particle batch with depth testing. Lines
// need no triangle geometry or depth copy, even on the direct GLES path.
pub fn draw(eye: Vec3, time: f32) void {
    const view = pvs.fromEye(eye);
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
            if (d2 >= 324 or !gfx.sphereVisible(center, 8.3) or !view.visible(center, 1.5)) continue;
            const top = roof(ix, iz, x, z);
            if (top > eye.y + 10) continue;
            const fade = @min(1, (324 - d2) * 0.007);
            var seed = @as(u32, @bitCast(ix)) *% 0x9e3779b9 ^ @as(u32, @bitCast(iz)) *% 0x85ebca6b;
            for (0..17) |_| {
                const base_x = x + random(&seed) * 1.52 - 0.76;
                const pz = z + random(&seed) * 1.96 - 0.98;
                const size = random(&seed);
                const t = random(&seed) * 16 - time * (8 + 4 * size);
                const y = t - @floor((t - eye.y + 6) / 16) * 16;
                // Tilt and displacement follow a world-space breeze. Keep the
                // whole trajectory inside the footprint tested for shelter.
                const drift = 0.018 + 0.004 * random(&seed);
                const px = base_x + std.math.clamp(top + 8 - y, -8, 8) * drift;
                if (y <= top or (px - eye.x) * (px - eye.x) + (pz - eye.z) * (pz - eye.z) < 1.4) continue;
                const tip = Vec3{ .x = px, .y = y, .z = pz };
                if (!gfx.sphereVisible(tip, 0.36)) continue;
                rlgl.rlColor4ub(206, 228, 246, @intFromFloat((40 + size * 73) * fade));
                rlgl.rlVertex3f(px, y, pz);
                rlgl.rlColor4ub(184, 212, 241, 0);
                const length = 0.12 + size * 0.23;
                rlgl.rlVertex3f(px - length * drift, y + length, pz);
            }
        }
    }
    rlgl.rlEnd();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableDepthMask();
}
