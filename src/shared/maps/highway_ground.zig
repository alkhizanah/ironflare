const std = @import("std");
const api = @import("api.zig");

const colors = @embedFile("circuits/highway_ground.rgb");
const side = 161;

pub fn sample(x: f32, z: f32) api.Rgb {
    const i: usize = @intFromFloat(std.math.clamp(@round((x + 240) / 3), 0, side - 1));
    const j: usize = @intFromFloat(std.math.clamp(@round((z + 240) / 3), 0, side - 1));
    const at = (j * side + i) * 3;
    return colors[at..][0..3].*;
}
