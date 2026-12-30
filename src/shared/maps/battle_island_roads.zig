const town = [2]f32{ 500, 60 };
const quay = [2]f32{ 720, 60 };
const middle = [2]f32{ 60, 160 };
const airfield = [2]f32{ -330, 452 };
const beach = [2]f32{ -640, 110 };
const camp = [2]f32{ -300, 74 };
const fort = [2]f32{ -590, -610 };
const farm = [2]f32{ 250, 430 };
const point = [2]f32{ 640, -590 };

const net = @import("battle_roads.zig");

pub const lines = [_]net.Line{
    .{ .name = "Town road", .paved = true, .via = &.{ town, .{ 420, 40 }, .{ 300, 90 }, .{ 170, 110 }, middle } },
    .{ .name = "Valley road", .paved = true, .via = &.{ middle, .{ -30, 250 }, .{ -110, 330 }, .{ -230, 380 }, airfield } },
    .{ .name = "West road", .paved = true, .via = &.{ airfield, .{ -450, 376 }, .{ -550, 290 }, .{ -620, 200 }, beach } },
    .{ .name = "Fort road", .paved = true, .via = &.{ beach, .{ -640, 0 }, .{ -604, -84 }, .{ -561, -132 }, .{ -546, -178 }, .{ -563, -212 }, .{ -573, -250 }, .{ -572, -300 }, .{ -590, -440 }, fort } },
    .{ .name = "Farm road", .via = &.{ .{ -30, 250 }, .{ 60, 300 }, .{ 170, 320 }, .{ 230, 370 }, farm } },
    .{ .name = "South road", .paved = true, .via = &.{ farm, .{ 320, 380 }, .{ 440, 370 }, .{ 540, 320 }, .{ 600, 240 }, .{ 690, 130 }, quay } },
    .{ .name = "Harbour street", .paved = true, .via = &.{ town, .{ 560, 10 }, .{ 600, 60 }, .{ 650, 20 }, quay } },
    .{ .name = "East road", .paved = true, .via = &.{ town, .{ 500, -80 }, .{ 540, -210 }, .{ 620, -340 }, .{ 660, -470 }, point } },
    .{ .name = "North road", .paved = true, .via = &.{ point, .{ 520, -690 }, .{ 390, -700 }, .{ 240, -660 }, .{ 70, -690 }, .{ -110, -650 }, .{ -260, -560 }, .{ -410, -540 }, fort } },
    .{ .name = "Camp track", .via = &.{ middle, .{ -60, 130 }, .{ -170, 120 }, camp, .{ -400, 60 }, .{ -500, -50 }, .{ -561, -132 } } },
    .{ .name = "Cape track", .via = &.{ .{ 440, 370 }, .{ 520, 440 }, .{ 620, 500 }, .{ 720, 580 } } },
};

pub const half_width = net.half_width;

const laid = net.Net(&lines);

pub const roads = &laid.roads;
pub const prepare = laid.prepare;
pub const distance = laid.distance;
pub const near = laid.near;
pub const pavedAt = laid.pavedAt;
pub const bed = laid.bed;
