const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const land = @import("battle_volcano_land.zig");
const roads = @import("battle_volcano_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const town = @import("battle_volcano_town.zig");
const sites = @import("battle_volcano_sites.zig");
const plants = @import("battle_volcano_plants.zig");
const bays = @import("battle_volcano_bays.zig");

const Berth = maps.Berth;
const half_pi = api.half_pi;

pub const places = [_]maps.Place{
    .{ .name = "Cliff Town", .kind = .town, .x = -560, .z = 560, .radius = 120, .risk = 0.9 },
    .{ .name = "Harbour", .kind = .harbour, .x = 684, .z = -330, .radius = 105, .risk = 0.9 },
    .{ .name = "Airstrip", .kind = .airfield, .x = 60, .z = -820, .radius = 190, .risk = 1.0 },
    .{ .name = "Tea Terraces", .kind = .farm, .x = -560, .z = 88, .radius = 95, .risk = 0.5 },
    .{ .name = "Sulphur Mine", .kind = .camp, .x = 318, .z = -70, .radius = 60, .risk = 0.8 },
    .{ .name = "Power Plant", .kind = .fort, .x = -560, .z = -560, .radius = 90, .risk = 0.95 },
    .{ .name = "Crater Lake", .kind = .lookout, .x = 392, .z = 168, .radius = 45, .risk = 0.4 },
    .{ .name = "Buried Village", .kind = .village, .x = -135, .z = 420, .radius = 85, .risk = 0.6 },
    .{ .name = "Hot Springs", .kind = .village, .x = 570, .z = 475, .radius = 90, .risk = 0.55 },
    .{ .name = "Observatory", .kind = .lookout, .x = -128, .z = -288, .radius = 30, .risk = 0.7 },
    .{ .name = "Palm Grove", .kind = .farm, .x = -800, .z = -230, .radius = 70, .risk = 0.35 },
};

pub const runway = maps.Runway{ .x = land.runway_pad.x, .z = land.runway_pad.z, .y = land.runway_pad.y, .length = 720, .width = 44, .yaw = half_pi };

pub const jets = [_]Berth{
    .{ .x = -60, .z = -832, .yaw = 3.14159 },
    .{ .x = -15, .z = -832, .yaw = 3.14159 },
    .{ .x = 30, .z = -832, .yaw = 3.14159 },
    .{ .x = 75, .z = -832, .yaw = 3.14159 },
};

pub const ships = [_]Berth{
    .{ .x = 752, .z = -370, .yaw = 0 },
    .{ .x = 796, .z = -300, .yaw = 0 },
    .{ .x = 1120, .z = -300, .yaw = half_pi },
    .{ .x = -420, .z = 960, .yaw = -half_pi },
};

pub const trucks = [_]Berth{
    .{ .x = -617, .z = -596, .yaw = -2.4 },
    .{ .x = -500, .z = -590, .yaw = 2.4 },
    .{ .x = 196, .z = -826, .yaw = half_pi },
    .{ .x = 672, .z = -244, .yaw = 0 },
};

pub const final_zones = [_][2]f32{
    .{ -430, 380 }, .{ -135, 420 }, .{ 560, 390 },  .{ 230, 480 },
    .{ -748, 170 }, .{ -720, -240 }, .{ -540, -540 }, .{ 60, -800 },
    .{ 640, -440 }, .{ 300, 330 },
};

fn spare() [jets.len + trucks.len][3]f32 {
    var out: [jets.len + trucks.len][3]f32 = undefined;

    for (jets, 0..) |j, i| out[i] = .{ j.x, j.z, 14 };
    for (trucks, jets.len..) |t, i| out[i] = .{ t.x, t.z, 8 };

    return out;
}

pub fn build(b: *api.Builder) void {
    if (parts.begin(.battle_volcano)) {
        town.reset();
        beds.reset();
        town.all();
        sites.all();
        town.dig();
        plants.plant(&spare());
    }

    parts.solids(b);
    plants.place(b);
}

const spots = @import("battle_spots.zig").Spots(&places, land, roads, town.houses, 0x1a7a_5ea_c0a57);

const enough = @import("../vehicle.zig").count + 3;

pub fn setSpots(gpa: std.mem.Allocator) void {
    spots.setSpots(gpa);

    const wd = api.world;
    const lanes = wd.vehicle_spots;
    var parked: std.ArrayList(wd.Spot) = .empty;

    for (bays.all()) |s| parked.append(gpa, .{ .pos = s.pos, .yaw = s.yaw }) catch return;
    for (lanes[0..@min(lanes.len, enough -| parked.items.len)]) |s| parked.append(gpa, s) catch return;

    wd.vehicle_spots = parked.toOwnedSlice(gpa) catch return;
    gpa.free(lanes);
}

pub fn loot() []const maps.Loot {
    return spots.loot.items;
}

pub fn cars() []const maps.Spot {
    return if (bays.all().len > 0) bays.all() else spots.cars.items;
}
