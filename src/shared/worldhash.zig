const std = @import("std");
const terrain = @import("terrain.zig");
const world = @import("world.zig");

fn feed(h: *std.hash.Wyhash, value: anytype) void {
    const T = @TypeOf(value);

    switch (@typeInfo(T)) {
        .float, .int, .bool => h.update(std.mem.asBytes(&value)),
        .@"enum" => feed(h, @backingInt(value)),
        .array => for (value) |v| feed(h, v),
        .@"struct" => |s| inline for (s.field_names) |f| {
            if (comptime !std.mem.eql(u8, f, "skin")) feed(h, @field(value, f));
        },
        .@"union" => switch (value) {
            inline else => |v, tag| {
                feed(h, @backingInt(tag));
                feed(h, v);
            },
        },
        .pointer => |p| if (p.size == .slice) {
            feed(h, value.len);

            for (value) |v| feed(h, v);
        } else feed(h, value.*),
        .optional => if (value) |v| feed(h, v) else feed(h, @as(u8, 0)),
        else => @compileError("worldhash: " ++ @typeName(T)),
    }
}

pub const Hashes = struct {
    placements: u64,
    pieces: u64,
    spots: u64,
    ground: u64,
};

pub fn hashes() Hashes {
    var p = std.hash.Wyhash.init(0);
    var c = std.hash.Wyhash.init(0);
    var s = std.hash.Wyhash.init(0);
    var g = std.hash.Wyhash.init(0);

    feed(&p, world.placements);
    feed(&c, world.pieces);
    feed(&s, world.spawns);
    feed(&s, world.spawn_yaws);
    feed(&s, world.drone_anchors);
    feed(&s, world.weapon_spots);
    feed(&s, world.vehicle_spots);
    feed(&s, world.capture_points);

    var z: f32 = -terrain.half;

    while (z <= terrain.half) : (z += 3.7) {
        var x: f32 = -terrain.half;

        while (x <= terrain.half) : (x += 3.7) feed(&g, terrain.height(x, z));
    }

    return .{ .placements = p.final(), .pieces = c.final(), .spots = s.final(), .ground = g.final() };
}
