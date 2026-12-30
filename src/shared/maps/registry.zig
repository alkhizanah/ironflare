const terrain = @import("../terrain.zig");
const props = @import("../props.zig");
pub const api = @import("api.zig");
pub const desert_roadside = @import("desert_race_roadside.zig");
pub const construction = @import("construction.zig");
pub const desert = @import("desert.zig");
pub const alpine = @import("alpine.zig");
pub const islands = @import("islands.zig");
pub const japan = @import("japan.zig");
pub const forest = @import("forest.zig");
pub const neon = @import("neon.zig");
pub const neon_race = @import("neon_race.zig");
pub const forest_race = @import("forest_race.zig");
pub const airspace_clouds = @import("airspace_clouds.zig");
pub const airspace = @import("airspace.zig");
pub const airspace_places = @import("airspace_places.zig");
pub const battle_island = @import("battle_island.zig");
pub const battle_fjord = @import("battle_fjord.zig");
pub const battle_volcano = @import("battle_volcano.zig");
pub const battle = @import("battle_maps.zig");
pub const battle_parts = @import("battle_parts.zig");
pub const battle_fjord_ledger = @import("battle_fjord_ledger.zig");
pub const battle_plants = @import("battle_plants.zig");

pub const Def = api.Def;
pub const Mode = api.Mode;
pub const default_cars = api.default_cars;
pub const PlaneSlot = api.PlaneSlot;
pub const Palette = api.Palette;
pub const Scatter = api.Scatter;
pub const Sea = api.Sea;
pub const Footing = api.Footing;

const all = struct {
    pub const desert = @import("desert.zig");
    pub const islands = @import("islands.zig");
    pub const alpine = @import("alpine.zig");
    pub const construction = @import("construction.zig");
    pub const japan = @import("japan.zig");
    pub const forest = @import("forest.zig");
    pub const forest_race = @import("forest_race.zig");
    pub const desert_race = @import("desert_race.zig");
    pub const airspace = @import("airspace.zig");
    pub const battle_island = @import("battle_island.zig");
    pub const battle_fjord = @import("battle_fjord.zig");
    pub const battle_volcano = @import("battle_volcano.zig");
    pub const neon = @import("neon.zig");
    pub const neon_race = @import("neon_race.zig");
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

pub fn playable(index: u8) bool {
    if (index >= @typeInfo(terrain.Map).@"enum".field_names.len) return false;

    const d = get(@fromBackingInt(@intCast(index))) orelse return false;

    return d.ready;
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
