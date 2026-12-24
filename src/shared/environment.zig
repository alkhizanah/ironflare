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
    // Rotate around the horizon independently of the solar elevation.
    azimuth: f32 = 0,
    direct: Color = @splat(1),
    fill: Color = @splat(1),
    // Display RGB for the sky. Sky illumination uses a separate linear gain.
    top: Color = @splat(0),
    rim: Color = @splat(0),
    ambient: f32 = 1,
    glow: Color = @splat(0),
    clouds: f32 = 0,
    night: f32 = 0,
    curtain: f32 = 0,
    rain: f32 = 0,
    dust: f32 = 0,
    sunset: f32 = 0,
    lamps: f32 = 0,

    pub fn resolve(p: Preset, scene: Light) Light {
        if (p.id == .midday and p.azimuth == 0) return scene;
        const flat = Vec3{ .x = scene.direction.x, .z = scene.direction.z };
        const axis = if (flat.length() < 0.0001) Vec3{ .x = 1 } else flat.normalize();
        var light = scene;
        const c = @cos(p.azimuth);
        const s = @sin(p.azimuth);
        const source = Vec3{ .x = axis.x * c + axis.z * s, .z = axis.z * c - axis.x * s };

        if (p.id == .midday) {
            light.direction = source.scale(@sqrt(@max(0, 1 - scene.direction.y * scene.direction.y)));
            light.direction.y = scene.direction.y;

            return light;
        }

        light.direction = source.scale(@cos(p.angle) * std.math.sign(p.angle));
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
    .{ .id = .dawn, .label = "Dawn", .angle = 0.17, .azimuth = -0.1425, .direct = .{ 1.46, 1.13, 0.88 }, .fill = .{ 1.1, 1.1, 1.04 }, .top = .{ 0.36, 0.53, 0.83 }, .rim = .{ 0.7383, 0.8917, 0.7762 }, .ambient = 0.517, .clouds = 0.40, .glow = .{ 0.085, 0.1155, 0.0987 } },
    .{ .id = .midday, .label = "Midday", .clouds = 0.22 },
    .{ .id = .golden_hour, .label = "Golden Hour", .angle = 0.12, .azimuth = 1.0375, .direct = .{ 2.0, 1.32, 0.78 }, .fill = .{ 0.92, 1.05, 1.1 }, .top = .{ 0.18, 0.28, 0.51 }, .rim = .{ 0.85, 0.62, 0.44 }, .ambient = 0.52, .glow = .{ 0.5, 0.34, 0.16 }, .clouds = 0.50, .sunset = 1 },
    .{ .id = .overcast, .label = "Overcast", .angle = 0.86, .direct = .{ 0.2, 0.215, 0.235 }, .fill = .{ 0.965, 0.98, 1.0 }, .top = .{ 0.36, 0.385, 0.42 }, .rim = .{ 0.56, 0.58, 0.6 }, .ambient = 0.8705, .clouds = 1, .glow = .{ 0.062, 0.064, 0.068 } },
    .{ .id = .rainy, .label = "Rainy", .angle = 0.42, .azimuth = -0.2125, .direct = .{ 0.5, 0.52, 0.58 }, .fill = .{ 1.0, 1.03, 1.07 }, .top = .{ 0.095, 0.135, 0.18 }, .rim = .{ 0.379, 0.3904, 0.3919 }, .ambient = 0.9738, .clouds = 1, .rain = 1, .lamps = 0.62, .glow = .{ 0.0291, 0.0354, 0.0266 } },
    .{ .id = .moonlight, .label = "Moonlight", .angle = 0.39, .direct = .{ 0.56, 0.67, 0.84 }, .fill = .{ 0.64, 0.75, 0.88 }, .top = .{ 0.0017, 0.0171, 0.0862 }, .rim = .{ 0.05, 0.2, 0.36 }, .ambient = 0.5, .night = 1, .lamps = 1.14, .glow = .{ 0.0165, 0.0198, 0.02 } },
    .{ .id = .aurora, .label = "Aurora", .angle = 0.39, .direct = .{ 0.42, 0.55, 0.62 }, .fill = .{ 0.6, 0.79, 0.86 }, .top = .{ 0.03, 0.046, 0.14 }, .rim = .{ 0.1179, 0.1528, 0.2967 }, .ambient = 0.324, .night = 1, .curtain = 1, .lamps = 1.8, .glow = .{ 0.0177, 0.0423, 0.0224 } },
    .{ .id = .galaxy, .label = "Galaxy", .angle = 0.48, .direct = .{ 0.32, 0.375, 0.49 }, .fill = .{ 0.92, 1.01, 1.16 }, .top = .{ 0.020, 0.043, 0.098 }, .rim = .{ 0.112, 0.2, 0.3476 }, .ambient = 0.1942, .night = 1, .dust = 1, .lamps = 0.55, .glow = .{ 0.033, 0.0341, 0.0273 } },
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
    try std.testing.expect(Id.dawn.definition().resolve(scene).direction.dot(Id.golden_hour.definition().resolve(scene).direction) < 0.5);
}
