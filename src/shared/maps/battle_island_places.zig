const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const land = @import("battle_island_land.zig");
const roads = @import("battle_island_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const town = @import("battle_island_town.zig");
const sites = @import("battle_island_sites.zig");
const plants = @import("battle_island_plants.zig");

const Berth = maps.Berth;
const half_pi = api.half_pi;

pub const places = [_]maps.Place{
    .{ .name = "Town", .kind = .town, .x = 570, .z = 60, .radius = 140, .risk = 0.85 },
    .{ .name = "Harbour", .kind = .harbour, .x = 748, .z = 170, .radius = 120, .risk = 0.9 },
    .{ .name = "Airfield", .kind = .airfield, .x = -400, .z = 500, .radius = 230, .risk = 1.0 },
    .{ .name = "Fort", .kind = .fort, .x = -660, .z = -640, .radius = 90, .risk = 1.0 },
    .{ .name = "Farm", .kind = .farm, .x = 250, .z = 470, .radius = 95, .risk = 0.4 },
    .{ .name = "Beach Village", .kind = .village, .x = -660, .z = 110, .radius = 70, .risk = 0.45 },
    .{ .name = "Training Camp", .kind = .camp, .x = -300, .z = 20, .radius = 80, .risk = 0.95 },
    .{ .name = "North Point", .kind = .lookout, .x = 640, .z = -600, .radius = 55, .risk = 0.35 },
};

pub const runway = maps.Runway{ .x = land.runway_pad.x, .z = land.runway_pad.z, .y = land.runway_pad.y, .length = 740, .width = 44, .yaw = half_pi };

pub const jets = [_]Berth{
    .{ .x = -540, .z = 452, .yaw = 0 },
    .{ .x = -495, .z = 452, .yaw = 0 },
    .{ .x = -450, .z = 452, .yaw = 0 },
    .{ .x = -405, .z = 452, .yaw = 0 },
};

pub const ships = [_]Berth{
    .{ .x = 850, .z = 110, .yaw = 0 },
    .{ .x = 850, .z = 235, .yaw = 0 },
    .{ .x = 930, .z = 170, .yaw = half_pi },
    .{ .x = -850, .z = -960, .yaw = -half_pi },
};

pub const trucks = [_]Berth{
    .{ .x = -700, .z = -672, .yaw = -2.4 },
    .{ .x = -700, .z = -620, .yaw = -1.6 },
    .{ .x = -630, .z = -690, .yaw = 3.14 },
    .{ .x = 660, .z = 112, .yaw = half_pi },
    .{ .x = -350, .z = 452, .yaw = 0 },
    .{ .x = -262, .z = 34, .yaw = 0 },
    .{ .x = -625, .z = 140, .yaw = half_pi },
    .{ .x = 232, .z = 430, .yaw = 0 },
};

pub const final_zones = [_][2]f32{
    .{ 540, 40 },   .{ 250, 460 },   .{ -400, 500 }, .{ 60, 180 },
    .{ -600, 110 }, .{ -630, -600 }, .{ 380, 200 },  .{ -200, 330 },
    .{ 620, -580 }, .{ -300, 20 },
};

fn spare() [jets.len + trucks.len + 1][3]f32 {
    var out: [jets.len + trucks.len + 1][3]f32 = undefined;

    for (jets, 0..) |j, i| out[i] = .{ j.x, j.z, 14 };
    for (trucks, jets.len..) |t, i| out[i] = .{ t.x, t.z, 8 };

    out[out.len - 1] = .{ town.tower[0], town.tower[1], 8 };

    return out;
}

pub fn build(b: *api.Builder) void {
    if (parts.begin(.battle_island)) {
        town.houses.reset();
        beds.reset();
        town.town();
        town.village();
        town.farm();
        town.cottages();
        sites.all();
        plants.plant(&spare());
    }

    parts.solids(b);
    plants.place(b);
}

const spots = @import("battle_spots.zig").Spots(&places, land, roads, town.houses, 0xba77_1e15_1a4d);

pub const setSpots = spots.setSpots;

pub fn loot() []const maps.Loot {
    return spots.loot.items;
}

pub fn cars() []const maps.Spot {
    return spots.cars.items;
}
