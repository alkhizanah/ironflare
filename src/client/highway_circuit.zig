const t = @import("shared").terrain;
const palette = @import("palette.zig");
const mesh = @import("mesh.zig");

pub fn paving(x: f32, z: f32, across: f32, width: f32, wear: f32) palette.Rgb {
    const pits = (1 - t.smooth(-160, -126, x)) * (1 - t.smooth(65, 110, @abs(z)));
    const sunbleached = t.smooth(38, 147, z);
    const dust = t.smooth(0.50, 1, @abs(across) / width) * (0.29 + 0.28 * sunbleached);
    const chipseal = [3]f32{ 82 + 8 * sunbleached - 10 * pits, 82 + 6 * sunbleached - 7 * pits, 80 + 4 * sunbleached - 4 * pits };
    const shoulder = [3]f32{ 143, 130, 111 };
    var color: palette.Rgb = undefined;
    for (&color, chipseal, shoulder) |*channel, stone, dirt| {
        channel.* = @intFromFloat((stone + (dirt - stone) * dust) * (0.91 + 0.19 * wear));
    }
    return color;
}

pub fn barrier(x: f32, z: f32, side: f32, index: usize, beam: *mesh.Style, post: *mesh.Style, shoulder: *palette.Rgb) void {
    if (z < -102 and x < 79) {
        // The motel straight uses faded turquoise enamel and cream sections.
        const accent = (index / 7 + @intFromBool(side < 0)) % 4 == 0;
        beam.* = .{ .color = if (accent) .{ 88, 128, 125 } else .{ 179, 169, 146 }, .layer = 15 };
        shoulder.* = .{ 141, 136, 123 };
    } else if (x < -135) {
        beam.* = .{ .color = .{ 135, 138, 135 }, .layer = 3 };
        post.* = .{ .color = .{ 113, 94, 78 }, .layer = 27 };
        shoulder.* = .{ 132, 127, 117 };
    } else {
        beam.* = .{ .color = .{ 158, 152, 133 }, .layer = 3 };
        shoulder.* = .{ 166, 145, 119 };
    }
}
