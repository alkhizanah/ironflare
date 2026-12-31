// Swatches are sRGB byte values. The supplied grayscale masks are linear coverage.
const std = @import("std");
pub const Id = enum(u8) { glacier, copper, jade, arc, solar };
pub const Profile = struct {
    base: [3]f32,
    glow: f32,
    silk: []const u8,
    effect: Id,
    pub fn emission(p: Profile, white: f32) [3]f32 {
        var result = p.base;
        for (&result) |*n| n.* = std.math.lerp(n.*, 255, white);
        return result;
    }
};
fn color(comptime id: Id, swatch: [3]f32, intensity: f32) Profile {
    return .{ .base = swatch, .glow = intensity, .effect = id, .silk = @embedFile("courtdata/silk_" ++ @tagName(id) ++ ".png") };
}
pub const profiles = [_]Profile{
    color(.glacier, .{ 99, 224, 255 }, 0.63),
    color(.copper, .{ 255, 147, 58 }, 0.70),
    color(.jade, .{ 76, 245, 192 }, 0.64),
    color(.arc, .{ 176, 154, 255 }, 0.72),
    color(.solar, .{ 255, 203, 119 }, 0.66),
};
pub const trail = struct {
    pub const gap = 1.41;
    pub const length = 5.8;
    pub const half_width = 1.25;
    pub const loop = std.math.pi / 2.0;
    pub const fade = 0.125;
};
pub fn profile(id: Id) Profile {
    return profiles[@backingInt(id)];
}
pub fn rgb(id: Id) [3]f32 {
    return profile(id).base;
}
pub fn forStrike(index: u16) Id {
    return @fromBackingInt(@as(u8, @intCast(index % profiles.len)));
}
pub var legacy = false;
pub var trace = false;
pub fn configure() void {
    legacy = if (std.c.getenv("DF_COURTLEGACY")) |val| val[0] == '1' else false;
    trace = std.c.getenv("DF_COURTTRACE") != null;
}
test "authoritative shot numbers rotate through the five swatches" {
    for (profiles, 0..) |p, i| {
        try std.testing.expectEqual(p.effect, forStrike(@intCast(i + 5)));
        try std.testing.expectEqual(p.effect, forStrike(@intCast(i)));
    }
}
