const std = @import("std");
const api = @import("api.zig");

const bytes = @embedFile("circuits/neon_course.bin");
const count: usize = std.mem.readInt(u32, bytes[4..8], .little);
const grid_at = 16 + count * 8;
const zones_at = grid_at + 11 * 12 + 4;
const field_at = zones_at + count;
const cell = 15;
const span = 56;
pub const half: f32 = 420;
pub const road_y: f32 = 3;
pub const width = number(12);
pub const rail_offset = width + 1.55;
pub const length = @as(f32, @floatFromInt(count)) * number(8);

fn number(start: usize) f32 {
    return @bitCast(std.mem.readInt(u32, bytes[start..][0..4], .little));
}

const samples = blk: {
    @setEvalBranchQuota(400000);
    std.debug.assert(std.mem.eql(u8, bytes[0..4], "RCE1"));
    std.debug.assert(std.mem.eql(u8, bytes[zones_at - 4 .. zones_at], "ZONE"));
    std.debug.assert(bytes.len == field_at + span * span * 2);
    var out: [count]api.RouteSample = undefined;

    for (&out, 0..) |*s, i| {
        s.* = .{ .x = number(16 + i * 8), .z = number(20 + i * 8), .left = width, .right = width, .zone = @fromBackingInt(@intCast(bytes[zones_at + i])) };
    }
    break :blk out;
};

pub const route: api.Route = .{
    .samples = &samples,
    .spacing = number(8),
    .grid = blk: {
        var slots: [11]api.GridSlot = undefined;

        for (&slots, 0..) |*slot, i| {
            const addr = grid_at + i * 12;

            slot.* = .{ .x = number(addr), .z = number(addr + 4), .yaw = number(addr + 8) };
        }
        break :blk slots;
    },
};

pub const Frame = struct { at: api.Vec3, along: api.Vec3, right: api.Vec3 };

fn point(i: usize) api.Vec3 {
    const s = samples[i % count];

    return api.vec(s.x, road_y, s.z);
}

pub fn frame(distance: f32) Frame {
    const f = @mod(distance, length) / route.spacing;
    const i = @min(@as(usize, @intFromFloat(f)), count - 1);
    const k = f - @as(f32, @floatFromInt(i));
    const a = point(i);
    const b = point(i + 1);
    const along = b.sub(point(i + count - 1)).lerp(point(i + 2).sub(a), k).normalize();

    return .{ .at = a.lerp(b, k), .along = along, .right = api.vec(along.z, 0, -along.x) };
}

fn bin(value: f32) usize {
    return @intFromFloat(std.math.clamp((value + half) / cell, 0, span - 1));
}

pub fn road(x: f32, z: f32) f32 {
    const index = field_at + (bin(z) * span + bin(x)) * 2;
    const near: usize = std.mem.readInt(u16, bytes[index..][0..2], .little);
    var best: f32 = std.math.inf(f32);
    var a = samples[(near + count - 9) % count];

    for (0..18) |k| {
        const b = samples[(near + count - 8 + k) % count];
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        const t = std.math.clamp(((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz), 0, 1);
        const u = x - a.x - t * dx;
        const v = z - a.z - t * dz;

        best = @min(best, u * u + v * v);
        a = b;
    }

    return @sqrt(best);
}

fn pavement(x: f32, z: f32) f32 {
    return @max(0, road(x, z) - width + api.terrain.road_half);
}

fn rail(x: f32, z: f32) f32 {
    return rail_offset - road(x, z);
}

fn height(_: f32, z: f32) f32 {
    return if (z < -255) -3 else road_y;
}

fn ground(x: f32, z: f32) api.Rgb {
    if (z < -255) return .{ 11, 20, 40 };

    const grain = api.terrain.fbm(x * 0.32, z * 0.32);

    return api.shade(.{ 51, 56, 72 }, 0.88 + grain * 0.22);
}

fn spots(gpa: std.mem.Allocator) void {
    const starts = gpa.alloc(api.Vec3, route.grid.len) catch return;
    const yaws = gpa.alloc(f32, route.grid.len) catch {
        gpa.free(starts);
        return;
    };

    for (route.grid, starts, yaws) |slot, *start, *yaw| {
        start.* = api.vec(slot.x, road_y, slot.z);
        yaw.* = slot.yaw;
    }

    api.world.spawns = starts;
    api.world.spawn_yaws = yaws;
    api.world.weapon_spots = &.{};
    api.world.drone_anchors = &.{};
    api.world.vehicle_spots = &.{};
}

fn build(_: *api.Builder) void {}

pub const def: api.Def = .{
    .name = "Skyline Circuit",
    .note = "Waterfront sprint, tunnel, boulevard S and the terminal hairpins",
    .tint = .{ 68, 202, 236 },
    .mode = .racing,
    .route = &route,
    .layers = true,
    .half = half,
    .play = half - 12,
    .facet = 3,
    .height = height,
    .ground = ground,
    .road = pavement,
    .rail = rail,
    .spots = spots,
    .build = build,
    .palette = .{
        .sun_dir = .{ -0.75, 0.18, 0.64 },
        .sun_tint = .{ 0.82, 0.93, 1.14 },
        .sun_light = .{ 0.65, 0.53, 0.47 },
        .sky_fill = .{ 0.54, 0.6, 0.84 },
        .ground_fill = .{ 0.39, 0.37, 0.46 },
        .fog = 0.0037,
        .fog_start = 35,
        .fog_color = .{ 0.15, 0.23, 0.34 },
        .grade_sat = 1,
        .grade_tint = .{ 1, 1, 1 },
        .haze = 0.07,
        .look = .{ .on = true, .contrast = 0.105, .sat = 0.935, .gamma = 1.02, .vignette = 0.117, .glow = 0.19 },
    },
    .backdrop = .{ 36, 44, 81 },
    .floor_y = -3,
    .grip = 0.90,
    .paved = true,
    .scatter = .{ .enabled = false },
};

test "Skyline Circuit grid and guardrails match the road ribbon" {
    for (route.grid, 0..) |slot, i| {
        const pos = api.vec(slot.x, road_y, slot.z);

        try std.testing.expect(slot.x < samples[0].x);
        try std.testing.expectApproxEqAbs(api.half_pi, slot.yaw, 0.001);
        try std.testing.expect(road(slot.x, slot.z) < width - 3);

        for (route.grid[0..i]) |other| try std.testing.expect(pos.distance(api.vec(other.x, road_y, other.z)) > 5.5);
    }

    for (0..count) |i| {
        const f = frame(@as(f32, @floatFromInt(i)) * route.spacing);

        try std.testing.expectApproxEqAbs(@as(f32, 0), road(f.at.x, f.at.z), 0.002);
        for ([_]f32{ -1, 1 }) |side| {
            const line = f.at.add(f.right.scale(width * side));
            const wall = f.at.add(f.right.scale(rail_offset * side));

            try std.testing.expectApproxEqAbs(api.terrain.road_half, pavement(line.x, line.z), 0.005);
            try std.testing.expectApproxEqAbs(@as(f32, 0), rail(wall.x, wall.z), 0.005);
            try std.testing.expectEqual(road_y, height(wall.x, wall.z));
        }
    }
}
