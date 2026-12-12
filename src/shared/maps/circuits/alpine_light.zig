const api = @import("../api.zig");

pub fn light(base: api.Palette) api.Palette {
    var p = base;
    p.fog = base.fog * 0.7;
    p.haze = 0.46;
    p.sun_dir = .{ -0.62, 0.42, 0.66 };
    p.sun_light = .{ 1.15, 1.05, 0.92 };
    p.sky_fill = .{ 0.74, 0.75, 0.78 };
    p.ground_fill = .{ 0.72, 0.72, 0.73 };
    p.amb_sky = .{ 0.95, 0.97, 1.05 };
    p.amb_ground = .{ 0.92, 0.93, 0.96 };
    p.shade_tint = .{ 0.98, 0.99, 1.02 };
    return p;
}
