const weapons = @import("weapons.zig");

pub const level_unit = 100;
pub const online_top_three = 50;
pub const offline_top_three = 30;

pub fn placementCoins(place: u8) u32 {
    return switch (place) {
        1 => 500,
        2, 3 => 200,
        else => 0,
    };
}

pub fn combatCoins(kills: u32, place: u8) u32 {
    return kills *| 100 +| placementCoins(place);
}

pub const Score = struct {
    kills: u32,
    deaths: u32,
    slot: usize,

    pub fn ahead(a: Score, b: Score) bool {
        if (a.kills != b.kills) return a.kills > b.kills;
        if (a.deaths != b.deaths) return a.deaths < b.deaths;
        return a.slot < b.slot;
    }
};

pub const Skin = struct {
    name: [:0]const u8,
    weapon: u8,
    price: u32,
    tint: [3]u8,
};

// Persisted IDs are indices into this catalogue. Append new finishes.
pub const skins = [_]Skin{
    .{ .name = "Graphite", .weapon = weapons.indexOf("Liner"), .price = 1000, .tint = .{ 129, 138, 151 } },
    .{ .name = "Sand Ceramic", .weapon = weapons.indexOf("Scout Carbine"), .price = 1600, .tint = .{ 245, 213, 163 } },
    .{ .name = "Brushed Steel", .weapon = weapons.indexOf("Buzz"), .price = 2200, .tint = .{ 215, 229, 249 } },
};

pub const Purchase = enum(u8) { none, bought, owned, insufficient, unavailable };

pub fn owns(bits: u32, id: usize) bool {
    return id < skins.len and bits & bit(id) != 0;
}

pub fn bit(id: usize) u32 {
    return @as(u32, 1) << @as(u5, @intCast(id));
}

test "first place takes the larger bonus and missing a podium earns only kill coins" {
    const testing = @import("std").testing;
    try testing.expectEqual(@as(u32, 800), combatCoins(3, 1));
    try testing.expectEqual(@as(u32, 500), combatCoins(3, 3));
    try testing.expectEqual(@as(u32, 300), combatCoins(3, 0));
}
