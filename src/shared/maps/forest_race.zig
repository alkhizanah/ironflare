const api = @import("api.zig");
const forest = @import("forest.zig");
const kit = @import("forest_kit.zig");
const circuit = @import("circuits.zig").forest;
const dress = @import("forest_race_dress.zig");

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

const all_props = race_props ++ dress.props;

fn build(b: *api.Builder) void {
    dress.build(b, circuit.def.route.?, circuit.def.half, circuit.def.floor_y, race_props.len);
}

fn ground(x: f32, z: f32) api.Rgb {
    const base = circuit.def.ground(x, z);
    const lawn: [3]f32 = .{ @floatFromInt(base[0]), @floatFromInt(base[1]), @floatFromInt(base[2]) };
    const grain = api.terrain.fbm(x * 0.21 + 3, z * 0.23);
    const needles = api.mix3(.{ 58, 52, 38 }, .{ 84, 69, 48 }, grain);
    return api.shade(api.mix3(lawn, needles, dress.litter(x, z)), 1);
}

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.name = "Forest Camp";
    d.props = &all_props;
    d.build = build;
    d.ground = ground;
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
        p.sun_light = .{ 1.48, 1.37, 1.20 };
        p.grade_tint = .{ 0.99, 1.0, 1.02 };
        p.zenith = .{ 0.13, 0.30, 0.50 };
        p.haze = 0.14;
        p.grade_sat = 0.92;
        p.look = race_look;
        break :palette p;
    };
    break :blk d;
};
