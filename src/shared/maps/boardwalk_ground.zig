// Static grading of Boardwalk's terrain mesh. Each three-metre grid vertex
// samples the matching survey cell; the terrain faces interpolate its colour.
const std = @import("std");
const api = @import("api.zig");
const colours = @embedFile("circuits/coast_ground.rgb");
const cells = 161;

pub fn sample(x: f32, z: f32) api.Rgb {
    const ix: usize = @intFromFloat(std.math.clamp(@round((x + 240) / 3), 0, cells - 1));
    const iz: usize = @intFromFloat(std.math.clamp(@round((z + 240) / 3), 0, cells - 1));
    return colours[(iz * cells + ix) * 3 ..][0..3].*;
}
