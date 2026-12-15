const api = @import("api.zig");
const forest = @import("forest.zig");
const kit = @import("forest_kit.zig");
const circuit = @import("circuits.zig").forest;

const race_props = blk: {
    var table: [circuit.def.props.len]api.Info = circuit.def.props[0..circuit.def.props.len].*;
    for ([_]kit.K{ .pine, .pines, .oak, .birch, .young, .maple }) |kind| {
        table[@backingInt(kind)].impostor_pixels = 100;
    }
    // Forest Camp's trail uses the imported tapered conifer. Combat forests keep their own tree kit.
    var pine = &table[@backingInt(kit.K.pine)];
    pine.file = "forest/pine_hp.glb";
    pine.min = .{ -2.664, 0, -2.745 };
    pine.max = .{ 2.779, 9.05, 2.656 };
    pine.mid_lod_tolerance = 2.1;
    table[@backingInt(kit.K.pines)].mid_lod_tolerance = 1.9;
    break :blk table;
};

const race_look: api.Look = .{ .on = true, .contrast = 0.28, .sat = 0.92, .gamma = 0.86, .vignette = 0.12, .lift = .{ 0.006, 0.006, 0.008 }, .glow = 0.15, .shadow = .{ 0, 0.008, 0.016 }, .high = .{ 0.04, 0.025, 0 }, .gloss = 0.8, .wet = 0.8, .rim = 0.5 };

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.name = "Forest Camp";
    d.props = &race_props;
    d.backdrop = .{ 66, 88, 84 };
    d.palette = palette: {
        var p = forest.race_palette;
        p.fog_color = .{ 0.60, 0.69, 0.80 };
        p.fog = 0.0022;
        p.fog_start = 60;
        p.sun_dir = .{ 0.32, 0.17, 0.93 };
        p.sun_elevation = 0.36;
        p.sky_fill = .{ 0.38, 0.45, 0.52 };
        p.ground_fill = .{ 0.36, 0.39, 0.35 };
        p.sun_light = .{ 1.40, 1.28, 1.08 };
        p.grade_tint = .{ 0.98, 0.99, 1.05 };
        p.zenith = .{ 0.13, 0.30, 0.50 };
        p.haze = 0.14;
        p.grade_sat = 0.92;
        p.look = race_look;
        break :palette p;
    };
    break :blk d;
};
