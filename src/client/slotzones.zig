const std = @import("std");

pub const Box = struct { x: f32, y: f32, w: f32, h: f32 };

pub const Zones = struct { prev: Box, next: Box, open: Box };

pub const Hit = enum { none, prev, next, open };

pub fn zones(slot: Box, free: f32, tall: f32) Zones {
    const w = free / 2;
    const y = slot.y + (slot.h - tall) / 2;

    return .{
        .prev = .{ .x = slot.x - free, .y = y, .w = w, .h = tall },
        .next = .{ .x = slot.x - w, .y = y, .w = w, .h = tall },
        .open = slot,
    };
}

fn inside(b: Box, x: f32, y: f32) bool {
    return x >= b.x and x < b.x + b.w and y >= b.y and y < b.y + b.h;
}

pub fn hit(z: Zones, x: f32, y: f32, chevrons: bool) Hit {
    if (inside(z.open, x, y)) return .open;

    if (!chevrons) return .none;

    if (inside(z.prev, x, y)) return .prev;

    if (inside(z.next, x, y)) return .next;

    return .none;
}

pub fn swapWith(ids: []const ?u8, at: usize, id: u8) ?usize {
    for (ids, 0..) |other, k| {
        if (k != at and other != null and other.? == id) return k;
    }

    return null;
}

pub fn placeGun(comptime T: type, slots: []?T, at: usize, fresh: T) void {
    if (slots[at]) |held| {
        if (held.weapon == fresh.weapon) return;
    }

    for (slots, 0..) |other, k| {
        if (k != at and other != null and other.?.weapon == fresh.weapon) slots[k] = slots[at];
    }

    slots[at] = fresh;
}

const TestHeld = struct { weapon: u8, mag: u16, reserve: u16 };

test "picked gun takes the tapped slot with a full magazine, swapping or filling" {
    var slots = [_]?TestHeld{ .{ .weapon = 5, .mag = 1, .reserve = 2 }, .{ .weapon = 7, .mag = 3, .reserve = 4 }, null, null };

    placeGun(TestHeld, &slots, 0, .{ .weapon = 9, .mag = 30, .reserve = 90 });
    try std.testing.expectEqual(@as(u8, 9), slots[0].?.weapon);
    try std.testing.expectEqual(@as(u16, 30), slots[0].?.mag);
    try std.testing.expectEqual(@as(u16, 90), slots[0].?.reserve);
    try std.testing.expectEqual(@as(u8, 7), slots[1].?.weapon);

    placeGun(TestHeld, &slots, 0, .{ .weapon = 7, .mag = 20, .reserve = 60 });
    try std.testing.expectEqual(@as(u8, 7), slots[0].?.weapon);
    try std.testing.expectEqual(@as(u16, 20), slots[0].?.mag);
    try std.testing.expectEqual(@as(u8, 9), slots[1].?.weapon);
    try std.testing.expectEqual(@as(u16, 30), slots[1].?.mag);

    placeGun(TestHeld, &slots, 2, .{ .weapon = 4, .mag = 8, .reserve = 16 });
    try std.testing.expectEqual(@as(u8, 4), slots[2].?.weapon);
}

test "picking the gun already in the slot keeps its ammo" {
    var slots = [_]?TestHeld{ .{ .weapon = 5, .mag = 1, .reserve = 2 }, null, null, null };

    placeGun(TestHeld, &slots, 0, .{ .weapon = 5, .mag = 30, .reserve = 90 });
    try std.testing.expectEqual(@as(u16, 1), slots[0].?.mag);
}

test "picked gun swaps with its other slot, fills empties, ignores itself" {
    const ids = [_]?u8{ 5, 7, null, 9 };

    try std.testing.expectEqual(@as(?usize, 1), swapWith(&ids, 0, 7));
    try std.testing.expectEqual(@as(?usize, null), swapWith(&ids, 1, 7));
    try std.testing.expectEqual(@as(?usize, null), swapWith(&ids, 2, 4));
    try std.testing.expectEqual(@as(?usize, 3), swapWith(&ids, 2, 9));
}

test "centre opens, sides cycle, outside is none" {
    const z = zones(.{ .x = 100, .y = 50, .w = 60, .h = 30 }, 40, 36);

    try std.testing.expectEqual(Hit.open, hit(z, 130, 65, true));
    try std.testing.expectEqual(Hit.next, hit(z, 90, 65, true));
    try std.testing.expectEqual(Hit.prev, hit(z, 70, 65, true));
    try std.testing.expectEqual(Hit.none, hit(z, 50, 65, true));
    try std.testing.expectEqual(Hit.none, hit(z, 90, 65, false));
}

test "chevrons never overlap the slot or each other" {
    const z = zones(.{ .x = 100, .y = 50, .w = 60, .h = 30 }, 40, 36);

    try std.testing.expect(z.prev.x + z.prev.w <= z.next.x);
    try std.testing.expect(z.next.x + z.next.w <= z.open.x);
    try std.testing.expect(z.prev.h >= 36);
}
