const std = @import("std");

pub const Health = struct {
    previous: ?u8 = null,

    pub fn update(h: *Health, hp: u8, attacker: u8, player: u8) bool {
        const before = h.previous orelse hp;

        h.previous = hp;

        // A claim acknowledgment only says the server processed the claim.
        // Show a hit when a new snapshot attributes a health drop to us.
        return hp < before and attacker == player;
    }
};

test "only new damage attributed by the server produces feedback" {
    var health: Health = .{};
    const check = std.testing.expect;

    try check(!health.update(100, 255, 3));
    try check(!health.update(100, 3, 3));
    try check(!health.update(80, 4, 3));
    try check(health.update(60, 3, 3));
    try check(!health.update(60, 3, 3));
    try check(!health.update(100, 255, 3));
    health = .{};
    try check(!health.update(40, 3, 3));
}
