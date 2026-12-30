const std = @import("std");
const terrain = @import("terrain.zig");
const rules = @import("swordroom.zig");
const environment = @import("environment.zig");

pub const maps = [_]terrain.Map{ .japan, .alpine, .desert, .neon, .islands, .forest };

pub fn allowed(map: terrain.Map) bool {
    return std.mem.indexOfScalar(terrain.Map, &maps, map) != null;
}

pub fn light(map: terrain.Map) environment.Id {
    return switch (map) {
        .alpine => .moonlight,
        .neon => .rainy,
        else => .golden_hour,
    };
}

pub fn of(map: terrain.Map, mode: rules.Mode) rules.Arena {
    if (mode == .duel) switch (map) {
        .japan => return .{ .at = .{ .x = -18.6, .y = 0, .z = -19.6 }, .radius = 6, .yaw = 3.35 },
        else => {},
    };

    return switch (map) {
        .japan => .{ .at = .{ .x = 3, .y = 0, .z = -1 }, .radius = 10, .yaw = 0.4 },
        .alpine => .{ .at = .{ .x = 56, .y = 0.1, .z = -6 }, .radius = 10, .yaw = 0.6 },
        .desert => .{ .at = .{ .x = 0, .y = 0, .z = 0 }, .radius = 10, .yaw = 0.2 },
        .islands => .{ .at = .{ .x = -23, .y = 17.4, .z = 0 }, .radius = 8, .yaw = 1.57 },
        .forest => .{ .at = .{ .x = 1, .y = 0.2, .z = 21 }, .radius = 12, .yaw = 0.8 },
        .neon => .{ .at = .{ .x = 26, .y = 0, .z = -38 }, .radius = 7, .yaw = 0 },
        else => .{ .at = .{ .y = terrain.height(0, 0) } },
    };
}
