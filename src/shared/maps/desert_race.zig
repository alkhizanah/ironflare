const api = @import("api.zig");
const circuit = @import("circuits.zig").desert;

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.palette = palette: {
        var p = d.palette;
        p.fog = 0.0009;
        p.fog_start = 70;
        p.haze = 0.14;
        break :palette p;
    };
    break :blk d;
};
