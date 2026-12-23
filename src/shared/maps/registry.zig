const terrain = @import("../terrain.zig");
const props = @import("../props.zig");
pub const api = @import("api.zig");
pub const desert_roadside = @import("desert_race_roadside.zig");
pub const construction = @import("construction.zig");
pub const desert = @import("desert.zig");
pub const islands = @import("islands.zig");
pub const japan = @import("japan.zig");
pub const forest = @import("forest.zig");
pub const forest_race = @import("forest_race.zig");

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
    pub const construction = @import("construction.zig");
    pub const japan = @import("japan.zig");
    pub const forest = @import("forest.zig");
    pub const forest_race = @import("forest_race.zig");
    pub const desert_race = @import("desert_race.zig");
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

pub fn currentPalette() ?Palette {
    const d = current() orelse return null;

    return d.palette;
}

pub fn activate() void {
    const d = current() orelse {
        props.local = &.{};

        return;
    };

    props.local = d.props;
}
