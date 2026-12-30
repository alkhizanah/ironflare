const shared = @import("shared");

const Vec3 = shared.math.Vec3;

pub const Link = struct { part: u8, a: Vec3, b: Vec3, rest: f32, steer: bool = false };
pub const Shock = struct { link: ?u8 = null, at: f32 = 0, lift: f32 = 0, hub: Vec3 = .{}, top: Vec3, rest: f32, seat: [2]f32, parts: [3]u8 };
pub const Shaft = struct { part: u8, from: Vec3, to: Vec3, rest: f32 };
pub const Axle = struct { hub: Vec3, drop: f32, bump: f32, steer: bool, knuckle: u8, links: []const Link, shock: Shock, beam: ?u8 = null, shaft: ?Shaft = null, tie: ?u8 = null };
pub const Rig = struct { parts: []const [:0]const u8, axles: [2]Axle, wheel: u8, wheel_at: Vec3, wheel_tilt: f32, seat: Vec3, whips: []const Vec3 = &.{}, whip: u8 = 0, whip_len: f32 = 0 };

pub const rigs = [_]Rig{
    .{
        .parts = &.{ "rig_armF", "rig_armFu", "rig_tie", "rig_shockF", "rig_rodF", "rig_springF", "rig_hubF", "rig_trail", "rig_toe", "rig_shaft", "rig_shockR", "rig_rodR", "rig_springR", "rig_hubR", "rig_whip", "rig_hand" },
        .axles = .{
            .{
                .hub = .{ .x = 0.9, .y = 0.355, .z = 1.33 },
                .drop = 0.17,
                .bump = 0.21,
                .steer = true,
                .knuckle = 6,
                .links = &.{
                    .{ .part = 0, .a = .{ .x = 0.17, .y = 0.33, .z = 1.33 }, .b = .{ .x = -0.1, .y = -0.075 }, .rest = 0.632 },
                    .{ .part = 1, .a = .{ .x = 0.2, .y = 0.53, .z = 1.33 }, .b = .{ .x = -0.11, .y = 0.105 }, .rest = 0.5941 },
                    .{ .part = 2, .a = .{ .x = 0.17, .y = 0.4, .z = 1.2 }, .b = .{ .x = -0.1, .y = 0.02, .z = -0.12 }, .rest = 0.6306, .steer = true },
                },
                .shock = .{ .link = 0, .at = 0.66, .lift = 0.05, .top = .{ .x = 0.36, .y = 0.86, .z = 1.24 }, .rest = 0.5677, .seat = .{ 0.078, 0.036 }, .parts = .{ 3, 4, 5 } },
            },
            .{
                .hub = .{ .x = 0.87, .y = 0.47, .z = -1.13 },
                .drop = 0.2,
                .bump = 0.24,
                .steer = false,
                .knuckle = 13,
                .links = &.{
                    .{ .part = 7, .a = .{ .x = 0.44, .y = 0.4, .z = -0.3 }, .b = .{ .x = -0.2, .y = -0.02, .z = 0.02 }, .rest = 0.8435 },
                    .{ .part = 8, .a = .{ .x = 0.17, .y = 0.37, .z = -1.2 }, .b = .{ .x = -0.15, .y = -0.09, .z = -0.07 }, .rest = 0.5501 },
                    .{ .part = 8, .a = .{ .x = 0.17, .y = 0.53, .z = -1.2 }, .b = .{ .x = -0.15, .y = 0.09, .z = -0.07 }, .rest = 0.5508 },
                    .{ .part = 9, .a = .{ .x = 0.13, .y = 0.46, .z = -1.13 }, .b = .{ .x = -0.09 }, .rest = 0.6501 },
                },
                .shock = .{ .link = 0, .at = 0.74, .lift = 0.07, .top = .{ .x = 0.47, .y = 1.06, .z = -0.62 }, .rest = 0.6352, .seat = .{ 0.078, 0.036 }, .parts = .{ 10, 11, 12 } },
            },
        },
        .wheel = 15,
        .wheel_at = .{ .x = 0.28, .y = 0.92, .z = 0.36 },
        .wheel_tilt = 0.42,
        .seat = .{ .x = 0.28, .y = 0.44, .z = -0.12 },
        .whips = &.{ .{ .x = 0.4, .y = 1.555, .z = -0.52 }, .{ .x = -0.4, .y = 1.555, .z = -0.52 } },
        .whip = 14,
        .whip_len = 1.25,
    },
    .{
        .parts = &.{ "rig_link", "rig_linku", "rig_shockF", "rig_rodF", "rig_springF", "rig_beam", "rig_prop", "rig_tie", "rig_hubF", "rig_hand" },
        .axles = .{
            .{
                .hub = .{ .x = 0.86, .y = 0.565, .z = 1.24 },
                .drop = 0.2,
                .bump = 0.23,
                .steer = true,
                .knuckle = 8,
                .links = &.{
                    .{ .part = 0, .a = .{ .x = 0.4, .y = 0.72, .z = 0.42 }, .b = .{ .x = -0.3, .y = -0.1, .z = -0.04 }, .rest = 0.8361 },
                    .{ .part = 1, .a = .{ .x = 0.36, .y = 0.9, .z = 0.52 }, .b = .{ .x = -0.66, .y = 0.12, .z = -0.02 }, .rest = 0.7495 },
                },
                .shock = .{ .hub = .{ .x = -0.3, .y = 0.08, .z = 0.06 }, .top = .{ .x = 0.46, .y = 1.23, .z = 1.12 }, .rest = 0.6202, .seat = .{ 0.078, 0.036 }, .parts = .{ 2, 3, 4 } },
                .beam = 5,
                .shaft = .{ .part = 6, .from = .{ .x = 0.1, .y = 0.8, .z = 0.18 }, .to = .{ .x = 0.16, .y = 0.05, .z = -0.2 }, .rest = 0.8817 },
                .tie = 7,
            },
            .{
                .hub = .{ .x = 0.86, .y = 0.565, .z = -1.24 },
                .drop = 0.2,
                .bump = 0.23,
                .steer = false,
                .knuckle = 8,
                .links = &.{
                    .{ .part = 0, .a = .{ .x = 0.4, .y = 0.72, .z = -0.42 }, .b = .{ .x = -0.3, .y = -0.1, .z = 0.04 }, .rest = 0.8361 },
                    .{ .part = 1, .a = .{ .x = 0.36, .y = 0.9, .z = -0.52 }, .b = .{ .x = -0.66, .y = 0.12, .z = 0.02 }, .rest = 0.7495 },
                },
                .shock = .{ .hub = .{ .x = -0.3, .y = 0.08, .z = -0.06 }, .top = .{ .x = 0.46, .y = 1.25, .z = -1.12 }, .rest = 0.6391, .seat = .{ 0.078, 0.036 }, .parts = .{ 2, 3, 4 } },
                .beam = 5,
                .shaft = .{ .part = 6, .from = .{ .y = 0.8, .z = -0.1 }, .to = .{ .x = -0.16, .y = 0.05, .z = 0.2 }, .rest = 0.9713 },
            },
        },
        .wheel = 9,
        .wheel_at = .{ .x = 0.29, .y = 1.38, .z = 0.32 },
        .wheel_tilt = 0.5,
        .seat = .{ .x = 0.29, .y = 0.92, .z = -0.16 },
    },
    .{
        .parts = &.{ "rig_arm", "rig_armu", "rig_tie", "rig_shaft", "rig_shockF", "rig_rodF", "rig_springF", "rig_hubF", "rig_whip", "rig_hand" },
        .axles = .{
            .{
                .hub = .{ .x = 0.9, .y = 0.46, .z = 1.38 },
                .drop = 0.17,
                .bump = 0.2,
                .steer = true,
                .knuckle = 7,
                .links = &.{
                    .{ .part = 0, .a = .{ .x = 0.27, .y = 0.4, .z = 1.38 }, .b = .{ .x = -0.12, .y = -0.085 }, .rest = 0.5106 },
                    .{ .part = 1, .a = .{ .x = 0.32, .y = 0.62, .z = 1.38 }, .b = .{ .x = -0.13, .y = 0.115 }, .rest = 0.4522 },
                    .{ .part = 2, .a = .{ .x = 0.26, .y = 0.48, .z = 1.24 }, .b = .{ .x = -0.12, .y = 0.02, .z = -0.12 }, .rest = 0.5204, .steer = true },
                    .{ .part = 3, .a = .{ .x = 0.18, .y = 0.47, .z = 1.38 }, .b = .{ .x = -0.09 }, .rest = 0.6301 },
                },
                .shock = .{ .link = 0, .at = 0.62, .lift = 0.05, .top = .{ .x = 0.47, .y = 0.99, .z = 1.3 }, .rest = 0.5731, .seat = .{ 0.078, 0.036 }, .parts = .{ 4, 5, 6 } },
            },
            .{
                .hub = .{ .x = 0.9, .y = 0.46, .z = -1.36 },
                .drop = 0.17,
                .bump = 0.2,
                .steer = false,
                .knuckle = 7,
                .links = &.{
                    .{ .part = 0, .a = .{ .x = 0.27, .y = 0.4, .z = -1.36 }, .b = .{ .x = -0.12, .y = -0.085 }, .rest = 0.5106 },
                    .{ .part = 1, .a = .{ .x = 0.32, .y = 0.62, .z = -1.36 }, .b = .{ .x = -0.13, .y = 0.115 }, .rest = 0.4522 },
                    .{ .part = 2, .a = .{ .x = 0.26, .y = 0.48, .z = -1.22 }, .b = .{ .x = -0.12, .y = 0.02, .z = 0.12 }, .rest = 0.5204 },
                    .{ .part = 3, .a = .{ .x = 0.18, .y = 0.47, .z = -1.36 }, .b = .{ .x = -0.09 }, .rest = 0.6301 },
                },
                .shock = .{ .link = 0, .at = 0.62, .lift = 0.05, .top = .{ .x = 0.47, .y = 0.99, .z = -1.28 }, .rest = 0.5731, .seat = .{ 0.078, 0.036 }, .parts = .{ 4, 5, 6 } },
            },
        },
        .wheel = 9,
        .wheel_at = .{ .x = 0.3, .y = 0.97, .z = 0.44 },
        .wheel_tilt = 0.42,
        .seat = .{ .x = 0.3, .y = 0.5, .z = -0.05 },
        .whips = &.{.{ .x = -0.46, .y = 1.62, .z = -0.52 }},
        .whip = 8,
        .whip_len = 1.0,
    },
};
