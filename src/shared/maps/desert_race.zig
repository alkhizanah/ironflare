const api = @import("api.zig");
const sandstone = @import("frontier_sandstone.zig");
const circuit = @import("circuits.zig").desert;

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.build = sandstone.build;
    d.backdrop = .{ 150, 136, 124 };
    d.palette = palette: {
        var p = d.palette;
        p.sun_tint = .{ 1.08, 1.0, 0.92 };
        p.sun_light = .{ 0.84, 0.775, 0.69 };
        p.sky_fill = .{ 0.63, 0.67, 0.73 };
        p.ground_fill = .{ 0.59, 0.555, 0.51 };
        p.shade_tint = .{ 0.98, 0.98, 0.95 };
        p.fog = 0.00105;
        p.fog_start = 96;
        p.fog_color = .{ 0.66, 0.65, 0.65 };
        p.haze = 0.065;
        p.grade_sat = 1.33;
        p.aerial = .{ 0, 0, 0, 0 };
        p.sky_blend = 0;
        p.sun_disk = 0.16;
        p.look.contrast = 0.36;
        p.look.sat = 0.64;
        p.look.vignette = 0.22;
        p.look.shadow = .{ -0.003, 0.002, 0.006 };
        p.look.high = .{ 0.02, 0.014, 0.004 };
        break :palette p;
    };
    break :blk d;
};
