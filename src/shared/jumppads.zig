const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
const movement = @import("movement.zig");

const Vec3 = math.Vec3;

pub const half: f32 = 1.25;
pub const reach: f32 = 1.05;
pub const steer: f32 = 3;
pub const max_ticks: u32 = 420;

pub const Pad = struct {
    x: f32,
    y: f32,
    z: f32,
    up: f32,
    land: [3]f32,

    pub fn pos(p: Pad) Vec3 {
        return .{ .x = p.x, .y = p.y, .z = p.z };
    }

    pub fn landing(p: Pad) Vec3 {
        return .{ .x = p.land[0], .y = p.land[1], .z = p.land[2] };
    }

    pub fn yaw(p: Pad) f32 {
        return std.math.atan2(p.land[0] - p.x, p.land[2] - p.z);
    }

    pub fn dir(p: Pad) Vec3 {
        return math.flatDir(p.yaw());
    }

    pub fn velocity(p: Pad, from: Vec3) Vec3 {
        const ticks: f32 = @floatFromInt(ticksTo(p.up, p.land[1] - from.y));
        const time = ticks * movement.dt;

        return .{ .x = (p.land[0] - from.x) / time, .y = p.up, .z = (p.land[2] - from.z) / time };
    }
};

pub fn ticksTo(up: f32, rise: f32) u32 {
    var y: f32 = 0;
    var v = up;
    var n: u32 = 0;

    while (n < max_ticks) {
        n += 1;
        v = @max(v - movement.gravity * movement.dt, -movement.max_fall);

        const dy = v * movement.dt;

        if (dy <= 0 and y + dy <= rise) return n;

        y += dy;
    }

    return max_ticks;
}

const desert = [_]Pad{
    .{ .x = -9, .y = 0, .z = 9, .up = 19.57, .land = .{ -20, 6.5, 7 } },
    .{ .x = -11, .y = 0, .z = -23, .up = 19.57, .land = .{ -20, 6.5, -17 } },
    .{ .x = 33, .y = 0, .z = 9, .up = 19.57, .land = .{ 41.5, 6.5, 16 } },
    .{ .x = -33, .y = 0, .z = 30.5, .up = 18, .land = .{ -23, 6.16, 33.5 } },
};
const islands = [_]Pad{
    .{ .x = 5, .y = 17.72, .z = 3, .up = 15.68, .land = .{ 7, 21.1, -9.5 } },
    .{ .x = -41, .y = 1.3, .z = -55, .up = 15.56, .land = .{ -41, 4.6, -44 } },
    .{ .x = 45, .y = 7.9, .z = -29, .up = 19.68, .land = .{ 44.5, 14.5, -14 } },
    .{ .x = -41, .y = 11.2, .z = -21, .up = 19.68, .land = .{ -41, 17.8, -5 } },
};
const alpine = [_]Pad{
    .{ .x = -3, .y = 0.41, .z = -1, .up = 17.43, .land = .{ 1, 0.63, -24.5 } },
    .{ .x = 19, .y = 0.65, .z = -23, .up = 20.33, .land = .{ 19, 0.66, -47 } },
    .{ .x = -31, .y = 0.59, .z = -9, .up = 22.48, .land = .{ -35, 1.53, 14.5 } },
    .{ .x = -11, .y = 3.34, .z = 31, .up = 16.05, .land = .{ 11.5, 2.33, 23.5 } },
};
const coast = [_]Pad{
    .{ .x = -5, .y = 3.2, .z = 3, .up = 20.78, .land = .{ -0.5, 10.81, 13 } },
    .{ .x = 23, .y = 3.2, .z = 5, .up = 20.78, .land = .{ 13, 10.81, 13 } },
    .{ .x = 51, .y = 3.2, .z = 3, .up = 20.29, .land = .{ 50.5, 10.35, 14.5 } },
    .{ .x = 41, .y = 4.21, .z = 35, .up = 19.76, .land = .{ 50.5, 10.88, 29.5 } },
};
const construction = [_]Pad{
    .{ .x = 53, .y = 0.05, .z = 41, .up = 20.29, .land = .{ 53.5, 7.2, 52 } },
    .{ .x = -55, .y = 0, .z = -53, .up = 19.88, .land = .{ -53, 6.78, -63.5 } },
    .{ .x = -45, .y = 0, .z = -5, .up = 18.02, .land = .{ -54.5, 5.17, 1 } },
    .{ .x = 31, .y = -7, .z = -27, .up = 20.17, .land = .{ 35.5, 0.04, -17 } },
};
const japan = [_]Pad{
    .{ .x = -15, .y = 0, .z = 7, .up = 16.47, .land = .{ -23, 3.97, 14.5 } },
    .{ .x = -43, .y = 0, .z = -7, .up = 16.47, .land = .{ -50, 3.97, -15.5 } },
    .{ .x = -3, .y = 0, .z = -51, .up = 16.47, .land = .{ -9.5, 3.97, -60.5 } },
    .{ .x = 25, .y = 0, .z = -55, .up = 16.47, .land = .{ 31, 3.97, -63.5 } },
};
const forest = [_]Pad{
    .{ .x = -33, .y = 0.53, .z = 41, .up = 18.48, .land = .{ -38, 6.09, 35.5 } },
    .{ .x = -17, .y = 0.72, .z = 65, .up = 16.9, .land = .{ -5, 5.01, 56.5 } },
    .{ .x = -1, .y = 0.3, .z = -9, .up = 16.4, .land = .{ -17, 0.69, 8.5 } },
    .{ .x = -13, .y = 0.45, .z = 17, .up = 16.19, .land = .{ -14, 0.57, -6.5 } },
};
const racing = [_]Pad{
    .{ .x = -11, .y = -0.2, .z = 3, .up = 20.22, .land = .{ -15.5, 6.89, 13 } },
    .{ .x = 25, .y = -0.16, .z = -5, .up = 20.17, .land = .{ 31, 6.89, -14 } },
    .{ .x = 37, .y = -0.18, .z = -31, .up = 20.38, .land = .{ 26.5, 7.06, -33.5 } },
    .{ .x = 53, .y = -0.05, .z = 9, .up = 20.38, .land = .{ 44.5, 7.18, 16 } },
};
const lab = [_]Pad{
    .{ .x = 1, .y = 0, .z = 35, .up = 21.49, .land = .{ 1, 8.3, 49 } },
    .{ .x = -29, .y = 0, .z = 49, .up = 21.49, .land = .{ -15.5, 8.3, 50.5 } },
    .{ .x = 41, .y = 0, .z = -57, .up = 21.13, .land = .{ 52, 7.95, -57.5 } },
    .{ .x = -53, .y = 0, .z = -23, .up = 21.49, .land = .{ -62, 8.3, -12.5 } },
};

pub fn forMap(m: terrain.Map) []const Pad {
    return switch (m) {
        .desert => &desert,
        .islands => &islands,
        .alpine => &alpine,
        .coast => &coast,
        .construction => &construction,
        .japan => &japan,
        .forest => &forest,
        .racing => &racing,
        .lab => &lab,
        else => &.{},
    };
}

pub fn list() []const Pad {
    return forMap(terrain.current);
}

pub fn under(at: Vec3) ?usize {
    for (list(), 0..) |p, i| {
        if (@abs(at.y - p.y) > 0.6) continue;

        const d = p.dir();
        const off: Vec3 = .{ .x = at.x - p.x, .z = at.z - p.z };
        const along = off.x * d.x + off.z * d.z;
        const side = off.x * d.z - off.z * d.x;

        if (@abs(along) <= reach and @abs(side) <= reach) return i;
    }

    return null;
}

pub const Flight = struct {
    at: Vec3,
    landed: bool,
    clipped: bool,
    ticks: u32,
};

pub fn fly(pieces: []const map.Piece, pad: Pad, start: Vec3, forward: f32, right: f32) Flight {
    var p = movement.Player.spawn(start);
    const input: movement.Input = .{ .forward = forward, .right = right, .yaw = pad.yaw() };

    p.vel = pad.velocity(start);
    p.boost = true;

    var n: u32 = 0;
    var clipped = false;

    while (n < max_ticks) : (n += 1) {
        movement.step(&p, input, pieces);

        if (movement.solidAt(pieces, p.pos)) clipped = true;

        if (p.grounded) return .{ .at = p.pos, .landed = true, .clipped = clipped, .ticks = n + 1 };
    }

    return .{ .at = p.pos, .landed = false, .clipped = clipped, .ticks = n };
}
