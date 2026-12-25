const std = @import("std");
const shared = @import("shared");

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;

pub const Murk = struct { color: [3]f32, density: f32, aerial: [4]f32, sun: [3]f32 };

pub var murk: ?Murk = null;

const sight: f32 = 0.024;

pub fn dive(eye: Vec3, sky: [3]f32) void {
    murk = null;

    const map = battle.current() orelse return;

    if (eye.y >= map.sea_level - 0.02) return;

    const down = shared.terrain.smooth(0, 34, map.sea_level - eye.y);
    const day = std.math.clamp((sky[0] * 0.3 + sky[1] * 0.59 + sky[2] * 0.11 - @max(0, sky[0] - sky[2]) * 0.6) / 0.55, 0.10, 1);
    var color: [3]f32 = undefined;

    for (&color, map.look.sea.shoal, map.look.sea.abyss) |*c, a, b| c.* = (a + (b - a) * down) * day;

    murk = .{ .color = color, .density = sight / (0.55 * 2.15), .aerial = .{ 0, 0, 0, 1 }, .sun = .{ 0.34 - 0.30 * down, 0.62 - 0.42 * down, 0.66 - 0.36 * down } };
}

pub fn air(id: shared.environment.Id) ?*const [3]f32 {
    if (murk) |*m| return &m.color;

    const map = battle.current() orelse return null;

    return map.look.sea.air(id);
}

pub fn filter(light: [3]f32) [3]f32 {
    const m = murk orelse return light;
    var out: [3]f32 = undefined;

    for (&out, light, m.sun) |*o, l, k| o.* = l * k;

    return out;
}

pub fn clear() @import("raylib").Color {
    const m = murk orelse return .{ .r = 0, .g = 0, .b = 0, .a = 255 };
    var out: [3]u8 = undefined;

    for (&out, m.color) |*o, c| o.* = @intFromFloat(std.math.clamp(c, 0, 1) * 255);

    return .{ .r = out[0], .g = out[1], .b = out[2], .a = 255 };
}
