const std = @import("std");
const api = @import("api.zig");
const math = @import("../math.zig");

pub fn Field(comptime path: []const u8) type {
    return struct {
        const bytes = @embedFile(path);
        const count: usize = std.mem.readInt(u32, bytes[4..8], .little);
        const half: f32 = @bitCast(std.mem.readInt(u32, bytes[8..12], .little));
        const step: f32 = @bitCast(std.mem.readInt(u32, bytes[12..16], .little));
        const heights_at: usize = 16;
        const edges_at: usize = heights_at + count * count * 4;
        const posts_at: usize = edges_at + count * count * 4;
        const post_count: usize = std.mem.readInt(u32, bytes[posts_at..][0..4], .little);
        const rail_at: usize = posts_at + 4 + post_count * 16;
        const has_rail = bytes.len >= rail_at + 16 and std.mem.eql(u8, bytes[rail_at..][0..4], "RAIL");
        const rail_count: usize = if (has_rail) std.mem.readInt(u32, bytes[rail_at + 4 ..][0..4], .little) else 0;
        const rail_half: f32 = if (has_rail) @bitCast(std.mem.readInt(u32, bytes[rail_at + 8 ..][0..4], .little)) else 0;
        const rail_step: f32 = if (has_rail) @bitCast(std.mem.readInt(u32, bytes[rail_at + 12 ..][0..4], .little)) else 1;
        const rail_data: usize = rail_at + 16;

        fn railValue(i: usize, j: usize) f32 {
            const at = rail_data + (j * rail_count + i) * 2;
            const cm: i16 = @bitCast(std.mem.readInt(u16, bytes[at..][0..2], .little));

            return @as(f32, @floatFromInt(cm)) * 0.01;
        }

        pub fn rail(x: f32, z: f32) f32 {
            if (!has_rail) return 99;

            const top: f32 = @floatFromInt(rail_count - 1);
            const gx = (x + rail_half) / rail_step;
            const gz = (z + rail_half) / rail_step;

            if (gx < 0 or gz < 0 or gx >= top or gz >= top) return 99;

            const i: usize = @intFromFloat(gx);
            const j: usize = @intFromFloat(gz);
            const fx = gx - @as(f32, @floatFromInt(i));
            const fz = gz - @as(f32, @floatFromInt(j));
            var corners = [4]f32{ railValue(i, j), railValue(i + 1, j), railValue(i, j + 1), railValue(i + 1, j + 1) };
            var known: f32 = 0;
            var sum: f32 = 0;

            for (corners) |v| {
                if (v > 50) continue;

                known += 1;
                sum += v;
            }

            if (known == 0) return 99;

            const fill: f32 = if (sum / known > 1.25) 4 else -1.5 - rail_step;

            for (&corners) |*v| {
                if (v.* > 50) v.* = fill;
            }

            const a = corners[0];
            const b = corners[1];
            const c = corners[2];
            const d = corners[3];

            return (a + (b - a) * fx) * (1 - fz) + (c + (d - c) * fx) * fz;
        }

        fn value(base: usize, i: usize, j: usize) f32 {
            const at = base + (j * count + i) * 4;

            return @bitCast(std.mem.readInt(u32, bytes[at..][0..4], .little));
        }

        fn sample(base: usize, x: f32, z: f32) f32 {
            const top: f32 = @floatFromInt(count - 1);
            const gx = std.math.clamp((x + half) / step, 0, top - 0.001);
            const gz = std.math.clamp((z + half) / step, 0, top - 0.001);
            const i: usize = @intFromFloat(gx);
            const j: usize = @intFromFloat(gz);
            const fx = gx - @as(f32, @floatFromInt(i));
            const fz = gz - @as(f32, @floatFromInt(j));
            const h00 = value(base, i, j);
            const h11 = value(base, i + 1, j + 1);

            if (fz > fx) {
                const h01 = value(base, i, j + 1);

                return h00 + (h11 - h01) * fx + (h01 - h00) * fz;
            }

            const h10 = value(base, i + 1, j);

            return h00 + (h10 - h00) * fx + (h11 - h10) * fz;
        }

        pub fn height(x: f32, z: f32) f32 {
            return sample(heights_at, x, z);
        }

        pub fn edge(x: f32, z: f32) f32 {
            return sample(edges_at, x, z);
        }

        pub fn road(x: f32, z: f32) f32 {
            return @max(edge(x, z) + 7, 0);
        }

        pub fn build(b: *api.Builder) void {
            for (0..post_count) |k| {
                const at = posts_at + 4 + k * 16;
                const x: f32 = @bitCast(std.mem.readInt(u32, bytes[at..][0..4], .little));
                const z: f32 = @bitCast(std.mem.readInt(u32, bytes[at + 4 ..][0..4], .little));
                const y: f32 = @bitCast(std.mem.readInt(u32, bytes[at + 8 ..][0..4], .little));
                const r: f32 = @bitCast(std.mem.readInt(u32, bytes[at + 12 ..][0..4], .little));

                b.solid(.{ .cylinder = .{ .base = math.vec(x, y, z), .radius = r, .height = 1.8 } });
            }
        }
    };
}
