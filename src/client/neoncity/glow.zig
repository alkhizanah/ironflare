const std = @import("std");
const kit = @import("kit.zig");
const dress = @import("dress.zig");

pub const Vertex = extern struct { at: [3]f32, corner: [2]f32, along: [4]i8, c: [4]u8 };

fn sheet(verts: *std.ArrayList(Vertex), list: *std.ArrayList(u16), foot: [3]f32, way: f32, tall: f32, wide: f32, code: i8, c: [3]f32) !void {
    if (verts.items.len > 65000) return;

    const base: u16 = @intCast(verts.items.len);

    for ([_][2]f32{ .{ 0, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ 0, 1 } }) |k| {
        try verts.append(kit.gpa, .{
            .at = .{ foot[0], foot[1] + way * tall * k[0], foot[2] },
            .corner = .{ k[0], k[1] * wide },
            .along = .{ 0, @intFromFloat(way * 127), 0, code },
            .c = .{ @intFromFloat(c[0] * 255), @intFromFloat(c[1] * 255), @intFromFloat(c[2] * 255), @intFromFloat(@min(wide * 100, 255)) },
        });
    }

    for ([_]u16{ 0, 1, 2, 0, 2, 3 }) |i| try list.append(kit.gpa, base + i);
}

pub fn build(verts: *std.ArrayList(Vertex), list: *std.ArrayList(u16)) !void {
    for (dress.lamps.items) |l| {
        if (verts.items.len > 65000) break;
        const broad = l.w * l.h > 8 or (l.w * l.h > 3.2 and @abs(l.normal.x) + @abs(l.normal.z) > 0.5 and l.h < 2.2);
        if (broad and (kit.phone or !l.display)) continue;

        const c = kit.hueOf(l.tone);
        const base: u16 = @intCast(verts.items.len);
        const upright = l.h > l.w * 1.5;
        const half = @max(l.w, l.h) * (if (l.display) @as(f32, 0.41) else 0.5);
        const way = if (upright) l.up else l.along;
        const small = l.w < 0.1 and l.h < 0.1;
        // Large boards get a faint wash across the cabinet. The texture carries
        // the bright halo of each tube so the middle of the sign stays clear.
        const wide = if (kit.phone) 0.34 + 0.12 * @min(l.power, 3) else if (l.display) @min(2.5, 0.76 + 0.58 * @min(l.w, l.h)) else if (small) 0.42 else 0.9 + 0.35 * @min(l.power, 3);
        const strength = if (l.display) @min(0.28, 0.12 + 0.038 * l.power) else if (small) 0.95 else @min(1, 0.25 + 0.20 * l.power);

        for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } }) |k| {
            const p = l.at.add(way.scale(k[0] * (half + wide)));

            try verts.append(kit.gpa, .{
                .at = .{ p.x, p.y, p.z },
                .corner = .{ k[0] * (half + wide), k[1] * wide },
                .along = .{ @intFromFloat(way.x * 127), @intFromFloat(way.y * 127), @intFromFloat(way.z * 127), @intFromFloat(@min(half * 16, 127)) },
                .c = .{ @intFromFloat(c[0] * strength * 255), @intFromFloat(c[1] * strength * 255), @intFromFloat(c[2] * strength * 255), @intFromFloat(@min(wide * 100, 255)) },
            });
        }

        for ([_]u16{ 0, 1, 2, 0, 2, 3 }) |i| try list.append(kit.gpa, base + i);

        if (!kit.phone and l.normal.y < -0.5) try sheet(verts, list, .{ l.at.x, l.at.y, l.at.z }, -1, @min(l.at.y - 0.1, 4.6), 1.5, -32, .{ c[0] * strength, c[1] * strength, c[2] * strength });
    }

    if (kit.phone) return;

    for (dress.steams) |s| try sheet(verts, list, .{ s[0], s[1], s[2] }, 1, s[3], s[4], -16, .{ 0.62, 0.66, 0.72 });
}
