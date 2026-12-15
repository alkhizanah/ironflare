const std = @import("std");
const Vec3 = @import("math.zig").Vec3;

// Settings and room protocol IDs. Preserve day, evening and overcast (0..2).
pub const Id = enum(u8) {
    midday = 0,
    golden_hour = 1,
    overcast = 2,
    dawn = 3,
    rainy = 4,
    moonlight = 5,
    aurora = 6,
    galaxy = 7,

    pub fn fromByte(value: u8) Id {
        return std.enums.fromInt(Id, value) orelse .midday;
    }

    pub fn named(key: []const u8) ?Id {
        if (std.mem.eql(u8, key, "day")) return .midday;
        if (std.mem.eql(u8, key, "evening")) return .golden_hour;
        return std.meta.stringToEnum(Id, key);
    }

    fn index(id: Id) usize {
        for (choices, 0..) |p, i| if (p.id == id) return i;
        unreachable;
    }

    pub fn definition(id: Id) *const Preset {
        return &choices[id.index()];
    }

    pub fn step(id: Id, forward: bool) Id {
        return choices[(id.index() + @as(usize, if (forward) 1 else choices.len - 1)) % choices.len].id;
    }
};

pub const Color = [3]f32;
pub const Light = struct {
    // World +Y up, unit direction from the surface to the source.
    direction: Vec3,
    // Encoded like the scene palette. Lighting decodes to linear once.
    sun: Color,
    sky: Color,
    ground: Color,
    zenith: Color,
    horizon: Color,
};

pub const Preset = struct {
    id: Id,
    label: [:0]const u8,
    // Signed radians. A negative angle reverses the scene's solar azimuth.
    angle: f32 = 0,
    direct: Color = @splat(1),
    fill: Color = @splat(1),
    // Display RGB for the sky. Sky illumination uses a separate linear gain.
    top: Color = @splat(0),
    rim: Color = @splat(0),
    ambient: f32 = 1,
    clouds: f32 = 0,
    night: f32 = 0,
    curtain: f32 = 0,
    rain: f32 = 0,
    dust: f32 = 0,
    sunset: f32 = 0,
    lamps: f32 = 0,

    pub fn resolve(p: Preset, scene: Light) Light {
        if (p.id == .midday) return scene;
        const flat = Vec3{ .x = scene.direction.x, .z = scene.direction.z };
        const axis = if (flat.length() < 0.0001) Vec3{ .x = 1 } else flat.normalize();
        var light = scene;
        light.direction = axis.scale(@cos(p.angle) * std.math.sign(p.angle));
        light.direction.y = @sin(@abs(p.angle));
        const lum = scene.sun[0] * 0.2126 + scene.sun[1] * 0.7152 + scene.sun[2] * 0.0722;
        for (0..3) |i| {
            light.sun[i] = p.direct[i] * lum;
            light.sky[i] *= p.fill[i];
            light.ground[i] *= p.fill[i];
        }
        light.zenith = p.top;
        light.horizon = p.rim;
        return light;
    }
};

pub const choices = [_]Preset{
    .{ .id = .dawn, .label = "Dawn", .angle = 0.185, .direct = .{ 1.17, 0.82, 0.72 }, .fill = .{ 0.89, 0.89, 1.05 }, .top = .{ 0.32, 0.48, 0.74 }, .rim = .{ 1.0, 0.80, 0.68 }, .ambient = 0.75, .clouds = 0.40 },
    .{ .id = .midday, .label = "Midday", .clouds = 0.22 },
    .{ .id = .golden_hour, .label = "Golden Hour", .angle = -0.22, .direct = .{ 1.29, 0.87, 0.51 }, .fill = .{ 0.92, 0.82, 1.00 }, .top = .{ 0.17, 0.25, 0.46 }, .rim = .{ 1.0, 0.63, 0.23 }, .ambient = 0.60, .clouds = 0.50, .sunset = 1 },
    .{ .id = .overcast, .label = "Overcast", .angle = 0.86, .direct = .{ 0.18, 0.185, 0.19 }, .fill = .{ 0.95, 0.96, 1.01 }, .top = .{ 0.215, 0.228, 0.245 }, .rim = .{ 0.451, 0.467, 0.478 }, .ambient = 0.99, .clouds = 1 },
    .{ .id = .rainy, .label = "Rainy", .angle = 0.72, .direct = .{ 0.19, 0.22, 0.255 }, .fill = .{ 0.83, 0.91, 0.97 }, .top = .{ 0.095, 0.135, 0.18 }, .rim = .{ 0.43, 0.50, 0.56 }, .ambient = 0.87, .clouds = 1, .rain = 1, .lamps = 0.46 },
    .{ .id = .moonlight, .label = "Moonlight", .angle = 0.39, .direct = .{ 0.40, 0.52, 0.68 }, .fill = .{ 0.74, 0.81, 0.96 }, .top = .{ 0.022, 0.049, 0.122 }, .rim = .{ 0.15, 0.235, 0.355 }, .ambient = 0.36, .night = 1, .lamps = 1 },
    .{ .id = .aurora, .label = "Aurora", .angle = 0.39, .direct = .{ 0.32, 0.47, 0.57 }, .fill = .{ 0.69, 0.81, 0.90 }, .top = .{ 0.03, 0.046, 0.14 }, .rim = .{ 0.10, 0.22, 0.31 }, .ambient = 0.34, .night = 1, .curtain = 1, .lamps = 1 },
    .{ .id = .galaxy, .label = "Galaxy", .angle = 0.48, .direct = .{ 0.28, 0.335, 0.45 }, .fill = .{ 0.73, 0.76, 0.93 }, .top = .{ 0.020, 0.043, 0.098 }, .rim = .{ 0.125, 0.192, 0.31 }, .ambient = 0.32, .night = 1, .dust = 1, .lamps = 0.72 },
};

test "IDs survive reordering, invalid saves and legacy debug names" {
    const expect = std.testing.expectEqual;
    var id: Id = .dawn;
    for ([_]u8{ 3, 0, 1, 2, 4, 5, 6, 7 }) |byte| {
        try expect(byte, @backingInt(id));
        try expect(id, Id.fromByte(byte));
        try expect(id, id.step(true).step(false));
        id = id.step(true);
    }
    try expect(Id.dawn, id);
    for (8..256) |raw| try expect(Id.midday, Id.fromByte(@intCast(raw)));
    try expect(Id.midday, Id.named("day").?);
    try expect(Id.golden_hour, Id.named("evening").?);
}

test "session resolution uses the untouched scene, including vertical light" {
    const scene = Light{ .direction = .{ .x = 0.6, .y = 0.8 }, .sun = @splat(0.8), .sky = @splat(0.7), .ground = @splat(0.45), .zenith = @splat(0.56), .horizon = @splat(0.8) };
    for (choices) |p| {
        const light = p.resolve(scene);
        try std.testing.expectApproxEqAbs(@as(f32, 1), light.direction.length(), 0.00001);
        try std.testing.expect(light.direction.y > 0);
        try std.testing.expectEqual(p.id == .rainy, p.rain > 0);
        try std.testing.expectEqualDeep(scene, Id.midday.definition().resolve(scene));
        try std.testing.expectEqual(p.id == .galaxy, p.dust > 0);
        try std.testing.expectEqual(p.id == .aurora, p.curtain > 0);
        try std.testing.expectEqual(p.id == .moonlight or p.id == .aurora or p.id == .galaxy, p.night > 0);
        var vertical = scene;
        vertical.direction = .{ .y = 1 };
        try std.testing.expectApproxEqAbs(@as(f32, 1), p.resolve(vertical).direction.length(), 0.00001);
    }
    try std.testing.expect(Id.dawn.definition().resolve(scene).direction.x * Id.golden_hour.definition().resolve(scene).direction.x < 0);
}
