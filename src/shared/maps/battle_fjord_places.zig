const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const timber = @import("battle_fjord_timber.zig");
const sites = @import("battle_fjord_sites.zig");
const plants = @import("battle_fjord_plants.zig");
const tracks = @import("battle_fjord_tracks.zig");
const ledger = @import("battle_fjord_ledger.zig");

const Berth = maps.Berth;
const half_pi = api.half_pi;

pub const places = [_]maps.Place{
    .{ .name = "Stilt Village", .kind = .village, .x = 150, .z = -370, .radius = 95, .risk = 0.8 },
    .{ .name = "Dam", .kind = .fort, .x = 272, .z = -40, .radius = 80, .risk = 0.75 },
    .{ .name = "Radar Station", .kind = .lookout, .x = -264, .z = 44, .radius = 55, .risk = 0.9 },
    .{ .name = "Airstrip", .kind = .airfield, .x = -560, .z = 470, .radius = 150, .risk = 1.0 },
    .{ .name = "Timber Mill", .kind = .farm, .x = -736, .z = -190, .radius = 85, .risk = 0.55 },
    .{ .name = "Ore Quay", .kind = .harbour, .x = 126, .z = 636, .radius = 105, .risk = 0.95 },
    .{ .name = "Mine", .kind = .camp, .x = 470, .z = 498, .radius = 60, .risk = 0.5 },
    .{ .name = "Lake Cabins", .kind = .village, .x = 784, .z = -42, .radius = 70, .risk = 0.45 },
    .{ .name = "Wreck Bay", .kind = .camp, .x = 700, .z = -600, .radius = 100, .risk = 0.6 },
    .{ .name = "Glacier Camp", .kind = .camp, .x = -160, .z = -740, .radius = 45, .risk = 0.85 },
    .{ .name = "Lighthouse", .kind = .lookout, .x = -262, .z = 948, .radius = 30, .risk = 0.7 },
};

pub const runway = maps.Runway{ .x = land.runway_pad.x, .z = land.runway_pad.z, .y = land.runway_pad.y, .length = 580, .width = 34, .yaw = -half_pi };

pub const jets = [_]Berth{
    .{ .x = -620, .z = 482, .yaw = 0 },
    .{ .x = -582, .z = 482, .yaw = 0 },
    .{ .x = -544, .z = 486, .yaw = 0 },
    .{ .x = -500, .z = 486, .yaw = 0 },
    .{ .x = -662, .z = 484, .yaw = 0 },
    .{ .x = -458, .z = 486, .yaw = 0 },
};

pub const falls = [_]maps.Fall{
    .{ .x = -190, .z = -396, .wide = 11 },
    .{ .x = -204, .z = 248, .wide = 9 },
    .{ .x = -225, .z = 45, .wide = 8 },
    .{ .x = -155, .z = -270, .wide = 7 },
    .{ .x = -190, .z = 332, .wide = 6 },
    .{ .x = 368, .z = 227, .wide = 9 },
    .{ .x = 326, .z = 290, .wide = 6 },
    .{ .x = 382, .z = -459, .wide = 8 },
};

pub const ships = [_]Berth{
    .{ .x = 82, .z = 640, .yaw = 0 },
    .{ .x = 70, .z = -330, .yaw = 3.0 },
    .{ .x = -40, .z = 230, .yaw = 0 },
    .{ .x = 10, .z = 850, .yaw = 0 },
    .{ .x = 56, .z = -60, .yaw = 0 },
};

pub const trucks = [_]Berth{
    .{ .x = -520, .z = 440, .yaw = -1.6 },
    .{ .x = 116, .z = 620, .yaw = 0 },
    .{ .x = 268, .z = -24, .yaw = 3.14 },
    .{ .x = -730, .z = -176, .yaw = half_pi },
    .{ .x = 483, .z = 511, .yaw = 3.14 },
    .{ .x = 785, .z = -38, .yaw = 0 },
    .{ .x = 616, .z = -552, .yaw = half_pi },
    .{ .x = -159, .z = -738, .yaw = 0 },
};

pub const final_zones = [_][2]f32{
    .{ -560, 440 }, .{ -740, -180 }, .{ 560, -60 },  .{ 780, -40 }, .{ 480, 500 },
    .{ 160, -430 }, .{ -30, -512 },  .{ -700, 100 }, .{ 640, -560 }, .{ 672, 296 },
};

fn spare() [jets.len + trucks.len][3]f32 {
    var out: [jets.len + trucks.len][3]f32 = undefined;

    for (jets, 0..) |j, i| out[i] = .{ j.x, j.z, 14 };
    for (trucks, jets.len..) |t, i| out[i] = .{ t.x, t.z, 8 };

    return out;
}

pub fn build(b: *api.Builder) void {
    if (parts.begin(.battle_fjord)) {
        timber.reset();
        ledger.reset();
        tracks.reset();
        beds.reset();
        sites.all();
        plants.plant(&spare());
    }

    parts.solids(b);
    plants.place(b);
}

const spots = @import("battle_spots.zig").Spots(&places, land, roads, timber, 0xf10_4d11);

pub const setSpots = spots.setSpots;

pub fn loot() []const maps.Loot {
    return spots.loot.items;
}

pub fn cars() []const maps.Spot {
    return spots.cars.items;
}
