const std = @import("std");
const api = @import("api.zig");
const environment = @import("../environment.zig");
const land = @import("battle_fjord_land.zig");
const look = @import("battle_fjord_look.zig");
const roads_map = @import("battle_fjord_roads.zig");
const maps = @import("battle_maps.zig");
const places_map = @import("battle_fjord_places.zig");
pub const parts = @import("battle_parts.zig");
pub const plants = @import("battle_fjord_plants.zig");

const tr = api.terrain;

pub const sea_level = land.sea_level;
pub const half = land.half;
pub const play = land.play;
pub const paint_half: f32 = 1152;

pub const places = places_map.places;
pub const runway = places_map.runway;
pub const jets = places_map.jets;
pub const ships = places_map.ships;
pub const trucks = places_map.trucks;
pub const final_zones = places_map.final_zones;
pub const roads = roads_map.roads;
pub const loot = places_map.loot;
pub const cars = places_map.cars;
pub const height = land.height;
pub const ground = look.ground;
pub const fingerprint = land.fingerprint;

const still = "#define FALLS\n#define SLOPE_TILES\n#define PAVE_SCALE 2.1\n#define DR (p+5.*sin(p.yx*.031)+2.2*sin(p.yx*.083))\n#define SEA_A (DR.yx*vec2(.083,.052)+t*.01)\n#define SEA_B (DR*mat2(.16,.07,-.1,.24)+t*.02)\n#define SEA_CALM .55\n#define SHELF 400.\n#define SEA_CLEAR .5\n#define SHELF_TINT(a,b) mix(a,b,smoothstep(5.,34.,off+5.*sa))\n#define STILL_WALL (1.-smoothstep(190.,420.,abs(p.x-20.)))*smoothstep(-640.,-540.,p.y)*smoothstep(900.,420.,p.y)\n#define STILL_SEA 90.\n#define SEA_SKY mix(sky*vec3(.8,.92,1),lit*vec3(.19,.25,.28),(.6-.4*sb)*STILL_WALL*smoothstep(.9,.2,r.y))\n";

pub const battle: maps.Map = .{
    .def = &def,
    .sea_level = sea_level,
    .play = play,
    .paint_half = paint_half,
    .places = &places,
    .runway = runway,
    .jets = &jets,
    .ships = &ships,
    .trucks = &trucks,
    .final_zones = &final_zones,
    .roads = roads,
    .trees = &plants.trees,
    .loot = loot,
    .cars = cars,
    .height = land.height,
    .falls = &places_map.falls,
    .ground = look.ground,
    .wooded = land.wooded,
    .paved = land.paved,
    .roadGap = roads_map.distance,
    .roadNear = roads_map.near,
    .look = .{
        .like = .alpine,
        .cliffs = true,
        .snowfield = true,
        .needles = .{ 0.50, 0.64, 0.92 },
        .facets = 3.4,
        .panes = true,
        .ridges = true,
        .rock = .{ 158, 178, 212 },
        .tree = .{ 172, 204, 232 },
        .noon = .{ .sun = 1.0, .sky = 1.30, .ground = 1.0, .grey = 0.55 },
        .depth = .{ 0.44, 110, 0.07 },
        .haze = 0.00042,
        .sea = .{
            .noon = still ++ "#define SEA_DEEP SHELF_TINT(vec3(.07,.27,.22),vec3(.028,.152,.138))*(1.+.2*sa)\n",
            .dim = still ++ "#define SEA_GLITTER\n#define SEA_DEEP SHELF_TINT(vec3(.05,.21,.17),vec3(.017,.11,.1))\n",
            .shoal = .{ 0.05, 0.21, 0.18 },
            .abyss = .{ 0.008, 0.066, 0.062 },
            .air = air,
        },
        .turf = null,
        .plan = .{ .land = 96, .wood = 52, .line = 130, .yard = 134, .bank = 140, .road = 176 },
    },
};

fn air(id: environment.Id) ?*const [3]f32 {
    return switch (id) {
        .midday => &.{ 0.555, 0.735, 0.90 },
        .overcast => null,
        .dawn => &.{ 0.66, 0.64, 0.76 },
        .golden_hour => &.{ 0.70, 0.54, 0.50 },
        .rainy => &.{ 0.26, 0.31, 0.37 },
        .moonlight => &.{ 0.035, 0.12, 0.23 },
        .aurora => &.{ 0.01, 0.10, 0.17 },
        .galaxy => &.{ 0.09, 0.14, 0.25 },
    };
}

const garage = blk: {
    var all: [@import("../vehicle.zig").count]u8 = undefined;

    for (&all, 0..) |*slot, i| slot.* = i;

    break :blk all;
};

pub const def: api.Def = .{
    .name = "Battle Fjord",
    .mode = .battle,
    .note = "A frozen fjord between rock walls and a glacier",
    .tint = .{ 92, 128, 158 },
    .half = half,
    .play = play,
    .facet = land.facet,
    .car_top = 1e9,
    .cars = &garage,
    .configure = land.prepare,
    .height = land.height,
    .ground = look.ground,
    .road = roads_map.distance,
    .flat = flat,
    .water = water,
    .sea = .{ .level = sea_level, .offshore = land.offshore, .open = true },
    .layers = true,
    .uv_scale = 64,
    .street_contrast = 1.2,
    .build = build,
    .props = &plants.table,
    .spots = places_map.setSpots,
    .runway = .{ runway.x, runway.z, runway.length / 2, runway.width / 2 },
    .aircraft = true,
    .palette = look.palette,
    .backdrop = look.backdrop,
    .grip = 0.78,
    .scatter = look.scatter,
};

pub fn depth(x: f32, z: f32) f32 {
    return battle.depth(x, z);
}

pub fn onLand(x: f32, z: f32) bool {
    return battle.onLand(x, z);
}

pub fn walkable(x: f32, z: f32) bool {
    return battle.walkable(x, z);
}

fn water(x: f32, z: f32) bool {
    return land.height(x, z) < sea_level;
}

fn flat(x: f32, z: f32) f32 {
    return @max(land.padMask(x, z), 1 - tr.smooth(roads_map.half_width, roads_map.half_width + 6, roads_map.distance(x, z)));
}

fn build(b: *api.Builder) void {
    places_map.build(b);
}

test {
    _ = land;
    _ = roads_map;
    _ = places_map;
}

test "battle fjord keeps its spots on ground and in deep water" {
    const previous = tr.current;
    defer {
        tr.current = previous;
        tr.configure();
    }

    tr.current = .battle_fjord;
    tr.configure();

    for (places) |p| {
        std.testing.expect(onLand(p.x, p.z)) catch |err| {
            std.debug.print("place {s} at {d:.0},{d:.0} height {d:.1}\n", .{ p.name, p.x, p.z, height(p.x, p.z) });

            return err;
        };
    }

    for (final_zones) |f| {
        std.testing.expect(onLand(f[0], f[1]) and walkable(f[0], f[1])) catch |err| {
            std.debug.print("final zone {d:.0},{d:.0} height {d:.1}\n", .{ f[0], f[1], height(f[0], f[1]) });

            return err;
        };
    }

    for (ships) |s| {
        for ([_][2]f32{ .{ 0, 0 }, .{ 40, 0 }, .{ -40, 0 } }) |o| {
            const x = s.x + @sin(s.yaw) * o[0];
            const z = s.z + @cos(s.yaw) * o[0];

            std.testing.expect(depth(x, z) >= 12) catch |err| {
                std.debug.print("ship {d:.0},{d:.0} depth {d:.1}\n", .{ x, z, depth(x, z) });

                return err;
            };
        }
    }

    for (jets) |j| try std.testing.expectApproxEqAbs(runway.y, height(j.x, j.z), 0.05);

    for (trucks) |t| {
        std.testing.expect(walkable(t.x, t.z)) catch |err| {
            std.debug.print("truck {d:.0},{d:.0}\n", .{ t.x, t.z });

            return err;
        };
    }
}

test "battle fjord runway is flat and the edge of play is deep sea" {
    land.prepare();

    var t: f32 = -runway.length / 2;

    while (t <= runway.length / 2) : (t += 7) {
        for ([_]f32{ -runway.width / 2, 0, runway.width / 2 }) |s| try std.testing.expectApproxEqAbs(runway.y, height(runway.x + t, runway.z + s), 0.02);
    }

    var a: f32 = -half + 4;

    while (a < half - 4) : (a += 60) {
        for ([_][2]f32{ .{ a, half - 8 }, .{ a, -half + 8 }, .{ half - 8, a }, .{ -half + 8, a }, .{ a, play }, .{ -play, a } }) |p| {
            std.testing.expect(depth(p[0], p[1]) > 30) catch |err| {
                std.debug.print("edge {d:.0},{d:.0} depth {d:.1}\n", .{ p[0], p[1], depth(p[0], p[1]) });

                return err;
            };
        }
    }
}

test "battle fjord roads are dry, gentle and join up" {
    land.prepare();

    for (roads_map.roads) |*road| {
        const pts = road.points();

        try std.testing.expect(pts.len > 8);

        for (pts[1..], pts[0 .. pts.len - 1]) |p, q| {
            const run = @sqrt((p.x - q.x) * (p.x - q.x) + (p.z - q.z) * (p.z - q.z));

            try std.testing.expect(p.y > sea_level + 1);
            std.testing.expect(@abs(p.y - q.y) <= run * 0.22) catch |err| {
                std.debug.print("{s} grade {d:.2} at {d:.0},{d:.0}\n", .{ road.name, @abs(p.y - q.y) / run, p.x, p.z });

                return err;
            };
            std.testing.expect(@abs(height(p.x, p.z) - p.y) < 0.9) catch |err| {
                std.debug.print("{s} ground {d:.2} road {d:.2} at {d:.0},{d:.0}\n", .{ road.name, height(p.x, p.z), p.y, p.x, p.z });

                return err;
            };
        }
    }
}

test "battle fjord sea text fits the shader define buffer" {
    try std.testing.expect(battle.look.sea.noon.len <= 650);
    try std.testing.expect(battle.look.sea.dim.len <= 650);
}
