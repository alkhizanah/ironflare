const std = @import("std");
const api = @import("api.zig");

pub const Barrier = enum { cast, masonry };

pub const Fence = enum { wire, board };

pub const Run = struct {
    kind: Fence,
    side: f32,
    first: usize,
    last: usize,
    offset: f32,
};

pub const fences = [_]Run{
    .{ .kind = .wire, .side = -1, .first = 2, .last = 40, .offset = 2.3 },
    .{ .kind = .wire, .side = 1, .first = 14, .last = 62, .offset = 2.3 },
    .{ .kind = .wire, .side = -1, .first = 84, .last = 128, .offset = 2.3 },
    .{ .kind = .wire, .side = 1, .first = 176, .last = 210, .offset = 2.3 },
    .{ .kind = .wire, .side = -1, .first = 226, .last = 276, .offset = 2.3 },
    .{ .kind = .board, .side = 1, .first = 282, .last = 344, .offset = 2.2 },
    .{ .kind = .wire, .side = -1, .first = 306, .last = 372, .offset = 2.3 },
    .{ .kind = .wire, .side = 1, .first = 412, .last = 444, .offset = 2.3 },
    .{ .kind = .board, .side = -1, .first = 432, .last = 492, .offset = 2.2 },
    .{ .kind = .wire, .side = 1, .first = 468, .last = 498, .offset = 2.3 },
};

pub fn fenced(index: usize, side: f32) bool {
    for (fences) |run| {
        if (run.side == side and index + 1 >= run.first and index <= run.last + 1) return true;
    }

    return false;
}

pub const Lamps = struct { side: f32, first: usize, last: usize, every: usize };

pub const lamps = [_]Lamps{
    .{ .side = -1, .first = 216, .last = 276, .every = 15 },
    .{ .side = -1, .first = 436, .last = 472, .every = 18 },
};

pub const Billboard = struct {
    sample: usize,
    side: f32,
    offset: f32,
    half_width: f32 = 4.6,
    height: f32 = 3.5,
    ridge: api.Rgb,
    torn: bool = false,
};

pub const billboards = [_]Billboard{
    .{ .sample = 44, .side = -1, .offset = 8.4, .ridge = .{ 122, 92, 78 }, .torn = true },
    .{ .sample = 64, .side = 1, .offset = 9.2, .half_width = 3.9, .ridge = .{ 92, 104, 108 } },
    .{ .sample = 330, .side = -1, .offset = 10, .ridge = .{ 104, 98, 82 }, .torn = true },
};

pub const pole_count: usize = 28;
pub const pole_height: f32 = 9.4;

pub fn poleSample(samples: usize, n: usize) usize {
    return n * samples / pole_count;
}

pub fn poleSide(index: usize) f32 {
    if (index < 126) return -1;

    if (index < 214) return 1;

    if (index < 296) return -1;

    if (index < 372) return 1;

    return -1;
}

pub fn poleOffset(index: usize) f32 {
    return if (index >= 126 and index < 200) 5.2 else 6.6;
}

pub const pylon_height: f32 = 31;

pub const pylons = [_][2]f32{ .{ 34, -262 }, .{ 16, -188 }, .{ -14, -78 }, .{ -30, 6 }, .{ -30, 84 }, .{ -8, 176 }, .{ 24, 268 } };

pub const overpass = .{ .sample = @as(usize, 152), .half_span = @as(f32, 30.2), .half_width = @as(f32, 4.4), .deck = @as(f32, 8.1), .pier = @as(f32, 12.2) };

pub const conveyor = .{ .sample = @as(usize, 405), .from = [2]f32{ 28.2, 11.2 }, .to = [2]f32{ -20.2, 6.9 }, .legs = [_]f32{ 16.7, -12.8 } };

pub const station = .{ .sample = @as(usize, 451), .side = @as(f32, 1), .offset = @as(f32, 11.5) };

pub const Shack = struct { sample: usize, across: f32, along: f32 = 0, size: [3]f32, wall: api.Rgb, tin: bool = false };

pub const shacks = [_]Shack{
    .{ .sample = 451, .across = 31.2, .size = .{ 5.2, 3.7, 8.5 }, .wall = .{ 176, 158, 130 } },
    .{ .sample = 440, .across = 22.2, .size = .{ 4.2, 3.3, 5.4 }, .wall = .{ 150, 132, 112 }, .tin = true },
    .{ .sample = 462, .across = 24.2, .size = .{ 3.9, 3.0, 5.2 }, .wall = .{ 168, 146, 118 } },
    .{ .sample = 444, .across = -23.2, .size = .{ 4.6, 3.6, 6.2 }, .wall = .{ 158, 146, 126 } },
    .{ .sample = 457, .across = -26.2, .size = .{ 5.6, 4.6, 7.8 }, .wall = .{ 134, 120, 106 }, .tin = true },
    .{ .sample = 28, .across = -34.2, .size = .{ 5.0, 4.0, 7.0 }, .wall = .{ 142, 126, 108 }, .tin = true },
    .{ .sample = 358, .across = -25.2, .size = .{ 4.4, 3.4, 6.0 }, .wall = .{ 164, 146, 122 } },
};

const Spot = struct { x: f32, z: f32, yaw: f32 };

fn spotAt(route: *const api.Route, index: usize, across: f32, along: f32) Spot {
    const samples = route.samples;
    const n = samples.len;
    const here = samples[index % n];
    const prev = samples[(index + n - 1) % n];
    const next = samples[(index + 1) % n];
    const f = api.vec(next.x - prev.x, 0, next.z - prev.z).normalize();

    return .{ .x = here.x + f.z * across + f.x * along, .z = here.z - f.x * across + f.z * along, .yaw = std.math.atan2(f.x, f.z) };
}

pub fn reserved(route: *const api.Route, index: usize, across: f32, radius: f32) bool {
    const half = @min(route.samples[index].left, route.samples[index].right);

    if (index + 5 > station.sample and index < station.sample + 6 and across * station.side > 0 and @abs(across) < half + station.offset + 7 + radius) return true;

    for (shacks) |shack| {
        const gap = @abs(@as(f32, @floatFromInt(index)) - @as(f32, @floatFromInt(shack.sample))) * route.spacing;

        if (gap < shack.size[2] + radius and @abs(across - shack.across) < shack.size[0] + radius) return true;
    }

    return false;
}

fn block(b: *api.Builder, spot: Spot, half_x: f32, half_z: f32, tall: f32) void {
    const r = api.world.rotBox(spot.x, spot.z, spot.yaw, -half_x, -half_z, half_x, half_z);
    const y = api.terrain.height(spot.x, spot.z);

    api.box(b, r[0], y - 1, r[1], r[2], y + tall, r[3]);
}

pub fn solids(b: *api.Builder, route: *const api.Route) void {
    const samples = route.samples;

    for (shacks) |shack| block(b, spotAt(route, shack.sample, shack.across, shack.along), shack.size[0], shack.size[2], shack.size[1]);

    const canopy = station.side * (samples[station.sample].left + station.offset - 1);

    for ([_]f32{ -4.2, -2.1, 2.1, 4.2 }) |z| block(b, spotAt(route, station.sample, canopy, z), 0.45, 0.45, 2);

    for ([_]f32{ -0.6, 0.6 }) |z| block(b, spotAt(route, overpass.sample, overpass.pier, z * overpass.half_width), 0.55, 0.55, 5);

    for (conveyor.legs) |x| {
        for ([_]f32{ -2.3, 2.3 }) |z| block(b, spotAt(route, conveyor.sample, x, z), 0.45, 0.45, 2);
    }

    block(b, spotAt(route, conveyor.sample, conveyor.to[0] - 1.6, 0), 2.6, 2.6, 5);

    for (pylons) |spot| {
        const y = api.terrain.height(spot[0], spot[1]);
        api.box(b, spot[0] - 3, y - 1, spot[1] - 3, spot[0] + 3, y + 6, spot[1] + 3);
    }
}

pub fn guarded(zone: api.Zone, side: f32) bool {
    return switch (zone) {
        .cut => side < 0,
        .shelf, .crest => side > 0,
        else => false,
    };
}

pub fn barrier(zone: api.Zone) ?Barrier {
    return switch (zone) {
        .cut => .cast,
        .crest => .masonry,
        else => null,
    };
}
