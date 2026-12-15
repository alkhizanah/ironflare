const api = @import("api.zig");
const sandstone = @import("frontier_sandstone.zig");
const circuit = @import("circuits.zig").desert;

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.build = sandstone.build;
    d.backdrop = .{ 146, 99, 82 };
    d.palette = palette: {
        var p = d.palette;
        p.sun_tint = .{ 1.08, 1.0, 0.92 };
        p.sun_light = .{ 0.77, 0.71, 0.63 };
        p.sky_fill = .{ 0.62, 0.65, 0.69 };
        p.ground_fill = .{ 0.60, 0.54, 0.48 };
        p.shade_tint = .{ 0.96, 0.98, 1.0 };
        p.fog = 0;
        p.fog_start = 78;
        p.fog_color = .{ 0.63, 0.62, 0.61 };
        p.haze = 0;
        p.aerial = .{ 0, 0, 0, 0 };
        p.sky_blend = 0;
        p.sun_disk = 0.16;
        p.look.sat = 0.86;
        p.look.shadow = .{ 0, 0.002, 0.004 };
        p.look.high = .{ 0.024, 0.014, 0.006 };
        break :palette p;
    };
    break :blk d;
};
