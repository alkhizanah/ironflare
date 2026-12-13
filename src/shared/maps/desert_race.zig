const api = @import("api.zig");
const sandstone = @import("frontier_sandstone.zig");
const circuit = @import("circuits.zig").desert;

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.build = sandstone.build;
    d.ground = ground;
    d.backdrop = .{ 196, 183, 153 };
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

fn ground(x: f32, z: f32) api.Rgb {
    const t = api.terrain;
    const land = circuit.def;
    const original = land.ground(x, z);
    const distance = land.road.?(x, z) - 7;
    if (distance < 0.3 or distance > 85) return original;

    const height = land.height(x, z);
    const grade = t.normal(x, z).y;
    const basin = t.fbm(x * 0.099 + z * 0.060, z * 0.072 - height * 0.022);
    const crust = t.fbm(x * 0.45 + height * 0.11, z * 0.38 + 9.6);
    const margin = 1 - t.smooth(2.0, 10.7 + basin * 4.0, distance);
    const stone = t.smooth(0.36, 0.67, basin + (crust - 0.5) * 0.38);
    const shelf = (1 - t.smooth(0.68, 0.96, grade)) * t.smooth(4, 18, distance) * stone;
    const fade = 1 - t.smooth(58, 85, distance);
    const eye = [3]f32{
        @floatFromInt(original[0]), @floatFromInt(original[1]), @floatFromInt(original[2]),
    };
    const fan = api.mix3(.{ 125, 109, 85 }, .{ 169, 151, 119 }, crust);
    const apron = api.mix3(eye, fan, margin * (0.33 + stone * 0.36));
    return api.shade(apron, 1 + fade * ((stone - 0.5) * 0.15 - shelf * 0.12));
}
