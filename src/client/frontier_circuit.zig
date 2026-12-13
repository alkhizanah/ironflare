const std = @import("std");
const shared = @import("shared");
const t = shared.terrain;
const palette = @import("palette.zig");
const mesh = @import("mesh.zig");
const api = shared.maps.api;

pub fn paving(x: f32, z: f32, across: f32, width: f32, wear: f32) palette.Rgb {
    const mine = (1 - t.smooth(-154, -102, x)) * t.smooth(-75, -24, z);
    const canyon = t.smooth(42, 150, x);
    const dust = t.smooth(0.45, 1, @abs(across) / width) * (0.39 + canyon * 0.34);
    const chipseal = [3]f32{ 76 + 13 * mine, 78 + 3 * mine, 79 - 5 * mine };
    const sand = [3]f32{ 144 + 6 * canyon, 121 - 9 * mine, 93 - 7 * mine };
    var color: palette.Rgb = undefined;
    for (&color, chipseal, sand) |*channel, stone, dirt| {
        channel.* = @intFromFloat((stone + (dirt - stone) * dust) * (0.88 + wear * 0.23));
    }
    return color;
}

pub fn barrier(zone: api.Zone, side: f32) bool {
    return switch (zone) {
        .cut => side < 0,
        .crest => side > 0,
        else => false,
    };
}

pub const beam: mesh.Style = .{ .color = .{ 128, 130, 120 }, .layer = 3 };
pub const post: mesh.Style = .{ .color = .{ 92, 89, 79 }, .layer = 3 };

const sediment: [3]f32 = blk: {
    var fields = std.mem.tokenizeAny(u8, @embedFile("baked/frontier_sediment.txt"), " \n");
    var rgb: [3]f32 = undefined;
    for (&rgb) |*channel| channel.* = @floatFromInt(std.fmt.parseInt(u8, fields.next().?, 10) catch unreachable);
    break :blk rgb;
};

const SedimentGrid = struct {
    pixels: []u8,
    size: usize,
    extent: f32,
    step: f32,

    fn pixel(g: SedimentGrid, p: f32) usize {
        return @intFromFloat(std.math.clamp((p + g.extent) / g.step, 0, @as(f32, @floatFromInt(g.size))));
    }

    fn position(g: SedimentGrid, i: usize) f32 {
        return (@as(f32, @floatFromInt(i)) + 0.5) * g.step - g.extent;
    }

    fn paint(g: SedimentGrid, i: usize, j: usize, rgb: [3]f32, blend: f32) void {
        const at = (j * g.size + i) * 4;
        for (g.pixels[at..][0..3], rgb) |*channel, tone| {
            channel.* = @intFromFloat(std.math.clamp(std.math.lerp(@as(f32, @floatFromInt(channel.*)), tone, blend), 0, 255));
        }
    }
};

pub fn bakeSediment(pixels: []u8, size: usize, extent: f32) void {
    const grid: SedimentGrid = .{ .pixels = pixels, .size = size, .extent = extent, .step = 2 * extent / @as(f32, @floatFromInt(size)) };
    const wash: [3]f32 = .{ sediment[0] + 3, sediment[1] + 5, sediment[2] + 5 };
    for (grid.pixel(-173)..grid.pixel(-68)) |j| {
        const z = grid.position(j);
        const across = 1 - t.smooth(29, 52, @abs(z + 120));
        for (grid.pixel(47)..grid.pixel(157)) |i| {
            const x = grid.position(i);
            const along = t.smooth(47, 70, x) * (1 - t.smooth(132, 157, x));
            grid.paint(i, j, wash, along * across);
        }
    }

    for (shared.world.placements) |prop| {
        const info = shared.props.info(prop.kind);
        if (info.group != .rock) continue;
        const opening = std.mem.startsWith(u8, info.file, "frontier_bend/") and prop.pos.x > 52 and prop.pos.x < 117 and prop.pos.z > -145 and prop.pos.z < -91;
        if (opening or info.max[1] * prop.scale > 3) deposit(grid, prop, info, opening);
    }
}

fn deposit(grid: SedimentGrid, prop: shared.world.Placement, info: shared.props.Info, opening: bool) void {
    const s = @sin(prop.yaw);
    const c = @cos(prop.yaw);
    const half_x = (info.max[0] - info.min[0]) * prop.scale * 0.5;
    const half_z = (info.max[2] - info.min[2]) * prop.scale * 0.5;
    const mid_x = (info.min[0] + info.max[0]) * prop.scale * 0.5;
    const mid_z = (info.min[2] + info.max[2]) * prop.scale * 0.5;
    const x = prop.pos.x + mid_x * c + mid_z * s;
    const z = prop.pos.z - mid_x * s + mid_z * c;
    const apron = std.math.clamp(half_z * 0.77 + 1.8, 1.8, 5.0);
    const range_x = @abs(c) * half_x + @abs(s) * half_z + apron;
    const range_z = @abs(s) * half_x + @abs(c) * half_z + apron;
    const grit: [3]f32 = .{ sediment[0] + 1, sediment[1] - 2, sediment[2] - 4 };

    for (grid.pixel(z - range_z)..grid.pixel(z + range_z)) |j| {
        const dz = grid.position(j) - z;
        for (grid.pixel(x - range_x)..grid.pixel(x + range_x)) |i| {
            const dx = grid.position(i) - x;
            const lx = @max(@abs(dx * c - dz * s) - half_x * 0.87, 0);
            const lz = @max(@abs(dx * s + dz * c) - half_z * 0.71, 0);
            const breakup = (t.fbm(grid.position(i) * 0.53, grid.position(j) * 0.69) - 0.5) * apron;
            const edge = @sqrt(lx * lx + lz * lz) + breakup;
            const weight = 1 - t.smooth(apron * 0.18, apron, edge);
            if (opening) {
                grid.paint(i, j, grit, weight * 0.84);
            } else {
                const at = (j * grid.size + i) * 4;
                const sand: [3]f32 = .{ 8, 4, -2 };
                for (grid.pixels[at..][0..3], sand) |*channel, shift| {
                    channel.* = @intFromFloat(std.math.clamp(@as(f32, @floatFromInt(channel.*)) + shift * weight, 0, 255));
                }
            }
        }
    }
}

// This local height texture uses the same triangulated terrain as the map.
pub const contact_origin = [2]f32{ 10.0, -176.0 };
pub const contact_span = [2]f32{ 151.0, 108.0 };
pub const contact_height = [2]f32{ 1.0, 24.0 };

pub fn bakeContactHeights(pixels: []u8, side: usize) void {
    const scale = @as(f32, @floatFromInt(side));
    for (pixels, 0..) |*height, i| {
        const x = (@as(f32, @floatFromInt(i % side)) + 0.5) / scale;
        const z = (@as(f32, @floatFromInt(i / side)) + 0.5) / scale;
        const y = t.height(contact_origin[0] + x * contact_span[0], contact_origin[1] + z * contact_span[1]);
        height.* = @intFromFloat(@round(255 * std.math.clamp((y - contact_height[0]) / contact_height[1], 0, 1)));
    }
}

pub fn rockUsesSediment(info: shared.props.Info) bool {
    return info.group == .rock and (std.mem.startsWith(u8, info.file, "frontier_bend/") or std.mem.startsWith(u8, info.file, "frontier_study/"));
}
