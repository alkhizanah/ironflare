const api = @import("api.zig");
const environment = @import("../environment.zig");
const net = @import("battle_roads.zig");

const terrain = api.terrain;
const Vec3 = api.Vec3;

const all = struct {
    pub const battle_island = @import("battle_island.zig");
    pub const battle_fjord = @import("battle_fjord.zig");
    pub const battle_volcano = @import("battle_volcano.zig");
};

pub const half: f32 = 2048;
pub const most_berths = 8;

pub const Kind = enum { town, harbour, airfield, fort, farm, village, camp, lookout };
pub const Place = struct { name: [:0]const u8, kind: Kind, x: f32, z: f32, radius: f32, risk: f32 };
pub const Loot = struct { pos: Vec3, risk: f32, place: ?u8 = null, inside: bool = false };
pub const Spot = struct { pos: Vec3, yaw: f32, bike: bool = false };
pub const Berth = struct { x: f32, z: f32, yaw: f32 };
pub const Runway = struct { x: f32, z: f32, y: f32, length: f32, width: f32, yaw: f32 };
pub const Road = net.Road;
pub const Near = net.Near;

pub const Form = enum { round, slim, palm, cone };
pub const Crown = struct { u: f32 = 0, v: f32 = 0, w: f32 = 0, h: f32 = 0, reach: f32, base: f32, top: f32, x: f32 = 0, z: f32 = 0, tint: [3]f32 = .{ 0.95, 1, 0.9 }, snow: f32 = 0 };
pub const Tree = struct { prop: api.Kind, form: Form = .round, crown: Crown };

pub const Light = struct { sun: f32 = 1, sky: f32 = 1, ground: f32 = 1, grey: f32 = 0 };

pub const Ground = struct {
    look: [4]f32,
    normal: [4]f32,
    pave: [4]f32,
    scree: bool = false,
    snow_is_sand: bool = true,
    grass_contrast: ?f32 = null,
};

pub const Sea = struct {
    noon: []const u8,
    dim: []const u8,
    shoal: [3]f32,
    abyss: [3]f32,
    air: *const fn (id: environment.Id) ?*const [3]f32,
};

pub const Tint = struct { low: [3]u8, high: [3]u8 };

pub const Turf = struct {
    straw: Tint = .{ .low = .{ 168, 164, 146 }, .high = .{ 250, 250, 238 } },
    blade: Tint = .{ .low = .{ 104, 126, 62 }, .high = .{ 184, 224, 116 } },
    fern: Tint = .{ .low = .{ 120, 124, 96 }, .high = .{ 236, 240, 206 } },
    leaf: Tint = .{ .low = .{ 128, 132, 104 }, .high = .{ 240, 244, 214 } },
    pebble: [3]f32 = .{ 1, 1, 1 },
    herb: Tint = .{ .low = .{ 150, 150, 120 }, .high = .{ 250, 240, 205 } },
    daisies: bool = false,
    cinders: bool = false,
    flowers: f32 = 0.34,
    dry_below: f32 = 0.985,
};

pub const Plan = struct { land: u8 = 70, wood: u8 = 40, line: u8 = 104, yard: u8 = 122, bank: u8 = 120, road: u8 = 150, wall: u8 = 255, contour: f32 = 10 };
pub const Lake = struct { x: f32, z: f32, r: f32, y: f32 };
pub const Fall = struct { x: f32, z: f32, wide: f32 };

pub const Look = struct {
    like: terrain.Map = .islands,
    soil: ?terrain.Map = null,
    ground: ?Ground = null,
    noon: Light,
    night: Light = .{},
    depth: [3]f32,
    haze: f32,
    sea: Sea,
    turf: ?Turf = .{},
    plan: Plan = .{},
    tree_reach: f32 = 380,
    cliffs: bool = false,
    snowfield: bool = false,
    needles: ?[3]f32 = null,
    facets: f32 = 1,
    panes: bool = false,
    ridges: bool = false,
    rock: ?[3]u8 = null,
    tree: ?[3]u8 = null,
};

pub const Map = struct {
    def: *const api.Def,
    sea_level: f32,
    play: f32,
    paint_half: f32,
    places: []const Place,
    runway: ?Runway,
    jets: []const Berth,
    ships: []const Berth,
    trucks: []const Berth,
    final_zones: []const [2]f32,
    roads: []const Road,
    trees: []const Tree,
    loot: *const fn () []const Loot,
    cars: *const fn () []const Spot,
    height: *const fn (x: f32, z: f32) f32,
    ground: *const fn (x: f32, z: f32) api.Rgb,
    wooded: *const fn (x: f32, z: f32) f32,
    paved: *const fn (x: f32, z: f32) f32,
    roadGap: *const fn (x: f32, z: f32) f32,
    roadNear: *const fn (x: f32, z: f32) ?Near,
    waterLevel: ?*const fn (x: f32, z: f32) f32 = null,
    lakes: []const Lake = &.{},
    falls: []const Fall = &.{},
    look: Look,

    pub fn depth(m: *const Map, x: f32, z: f32) f32 {
        return @max(0, m.sea_level - m.height(x, z));
    }

    pub fn onLand(m: *const Map, x: f32, z: f32) bool {
        return m.height(x, z) > m.sea_level + 0.3;
    }

    pub fn walkable(m: *const Map, x: f32, z: f32) bool {
        if (@max(@abs(x), @abs(z)) > m.play - 4) return false;
        if (m.height(x, z) < m.sea_level - 0.8) return false;

        const dx = m.height(x + 2, z) - m.height(x - 2, z);
        const dz = m.height(x, z + 2) - m.height(x, z - 2);

        return dx * dx + dz * dz < 3.6 * 3.6;
    }
};

pub fn get(map: terrain.Map) ?*const Map {
    switch (map) {
        inline else => |t| {
            const name = @tagName(t);

            if (@hasDecl(all, name)) return &@field(all, name).battle;

            return null;
        },
    }
}

pub fn current() ?*const Map {
    return get(terrain.current);
}

pub fn kin(map: terrain.Map) terrain.Map {
    return if (get(map)) |m| m.look.like else map;
}

pub fn seaAir(id: environment.Id) ?*const [3]f32 {
    return switch (id) {
        .midday, .overcast => null,
        .dawn => &.{ 0.73, 0.665, 0.80 },
        .golden_hour => &.{ 0.70, 0.415, 0.415 },
        .rainy => &.{ 0.18, 0.235, 0.285 },
        .moonlight => &.{ 0.035, 0.17, 0.32 },
        .aurora => &.{ 0.01, 0.10, 0.21 },
        .galaxy => &.{ 0.10, 0.16, 0.285 },
    };
}
