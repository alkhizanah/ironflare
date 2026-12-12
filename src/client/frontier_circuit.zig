const t = @import("shared").terrain;
const palette = @import("palette.zig");
const mesh = @import("mesh.zig");
const api = @import("shared").maps.api;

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

pub fn barrier(zone: api.Zone, side: f32, index: usize, beam: *mesh.Style, post: *mesh.Style, shoulder: *palette.Rgb) void {
    switch (zone) {
        .town => {
            const panel = (index / 5 + @intFromBool(side < 0)) % 4;
            beam.* = .{ .color = if (panel == 0) .{ 118, 58, 42 } else .{ 173, 155, 124 }, .layer = 17 };
            shoulder.* = .{ 138, 118, 93 };
        },
        .yard => {
            beam.* = .{ .color = .{ 105, 77, 60 }, .layer = 27 };
            post.* = .{ .color = .{ 85, 78, 68 }, .layer = 3 };
            shoulder.* = .{ 111, 103, 94 };
        },
        .cut, .crest => {
            beam.* = .{ .color = .{ 135, 137, 125 }, .layer = 3 };
            shoulder.* = .{ 160, 129, 97 };
        },
        else => {},
    }
}
