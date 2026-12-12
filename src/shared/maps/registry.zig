const terrain = @import("../terrain.zig");
const props = @import("../props.zig");
const circuits = @import("circuits.zig");
pub const suburb_circuit = @import("circuits/suburb.zig");
pub const api = @import("api.zig");
pub const lab_circuit = @import("lab_circuit.zig");

pub const Def = api.Def;
pub const Mode = api.Mode;
pub const default_cars = api.default_cars;
pub const PlaneSlot = api.PlaneSlot;
pub const Palette = api.Palette;
pub const Scatter = api.Scatter;
pub const Sea = api.Sea;

const all = struct {
    pub const desert = @import("desert.zig");
    pub const islands = @import("islands.zig");
    pub const alpine = @import("alpine.zig");
    pub const coast = @import("coast.zig");
    pub const construction = @import("construction.zig");
    pub const japan = @import("japan.zig");
    pub const forest = @import("forest.zig");
    pub const racing = @import("racing.zig");
    pub const lab = @import("lab.zig");
    pub const scifi = @import("scifi.zig");
    pub const forest_race = @import("forest_race.zig");
    pub const desert_race = circuits.desert;
    pub const islands_race = circuits.islands;
    pub const alpine_race = circuits.alpine;
    pub const coast_race = circuits.coast;
    pub const construction_race = circuits.construction;
    pub const japan_race = circuits.japan;
    pub const highway_race = circuits.racing;
    pub const lab_race = circuits.lab;
};

pub fn get(m: terrain.Map) ?*const Def {
    switch (m) {
        inline else => |t| {
            const name = @tagName(t);

            if (@hasDecl(all, name)) return &@field(all, name).def;

            return null;
        },
    }
}

pub var stage: ?*const Def = null;

pub fn current() ?*const Def {
    return stage orelse get(terrain.current);
}

pub fn currentPalette(racing: bool) ?Palette {
    const d = current() orelse return null;

    return if (d == &all.racing.def and !racing) all.racing.combat_palette else d.palette;
}

pub fn activate() void {
    const d = current() orelse {
        props.local = &.{};

        return;
    };

    props.local = d.props;
}
