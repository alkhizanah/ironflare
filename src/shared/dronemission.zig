const std = @import("std");
const terrain = @import("terrain.zig");
const strike = @import("dronestrike.zig");
const drone = @import("drone.zig");

const Map = terrain.Map;
const Field = strike.Field;

pub const Goal = enum(u8) { convoy, defense, depot, artillery };

pub const Mission = struct {
    name: [:0]const u8,
    goal: Goal,
    seconds: f32,
    foes: u8,
    skill: f32,
    vehicles: u8 = 0,
    tanks: u8 = 0,
    need: u8 = 0,
    sites: u8 = 0,
    fuel: u8 = 0,
    guards: u8 = 0,
    late: f32 = 0,
};

pub const per_map = 4;
pub const maps = [_]Map{ .desert, .islands, .alpine, .construction, .japan, .forest };
pub const lives: u8 = 3;
pub const time_points: u32 = 10;
pub const life_points: u32 = 300;
pub const fast_share: f32 = 0.35;

const base = [per_map]Mission{
    .{ .name = "", .goal = .convoy, .seconds = 210, .foes = 1, .skill = 0.4, .vehicles = 6, .need = 4 },
    .{ .name = "", .goal = .defense, .seconds = 240, .foes = 1, .skill = 0.35, .sites = 3 },
    .{ .name = "", .goal = .depot, .seconds = 180, .foes = 1, .skill = 0.4, .fuel = 6, .guards = 1 },
    .{ .name = "", .goal = .artillery, .seconds = 200, .foes = 1, .skill = 0.35, .sites = 3, .guards = 1 },
};

const titles = [maps.len][per_map][:0]const u8{
    .{ "Dust road convoy", "Sandstorm air defense", "Oasis fuel dump", "Dune battery" },
    .{ "Coast road convoy", "Harbour air defense", "Island fuel depot", "Cliff battery" },
    .{ "Mountain pass convoy", "Summit radar", "Lodge fuel dump", "Ridge battery" },
    .{ "Site road convoy", "Crane yard AA", "Gravel fuel depot", "Quarry battery" },
    .{ "Main road convoy", "Crossroads air defense", "Garden fuel store", "Park battery" },
    .{ "Logging road convoy", "Canopy radar", "Lumber yard fuel", "Clearing battery" },
};

pub fn foeKind(i: usize) u8 {
    return ([_]u8{ drone.kamikaze, drone.racer, drone.heavy, drone.dart, drone.hunter, drone.warhead })[i % 6];
}

pub fn mapIndex(m: Map) usize {
    for (maps, 0..) |x, i| {
        if (x == m) return i;
    }

    return 0;
}

pub fn get(m: Map, i: usize) Mission {
    var out = base[i % per_map];
    const at = mapIndex(m);
    const tier: u8 = @intCast(at);

    out.name = titles[at][i % per_map];
    out.skill = @min(0.9, out.skill + @as(f32, @floatFromInt(tier)) * 0.05);

    switch (out.goal) {
        .convoy => {
            out.vehicles += tier;
            out.need += tier / 2;
            out.tanks = if (tier >= 5) 2 else if (tier >= 2) 1 else 0;
            out.guards = if (tier >= 3) 1 else 0;
        },
        .defense => out.sites = @min(6, out.sites + tier / 2),
        .depot => {
            out.fuel += tier / 2;
            out.guards += tier / 3;
        },
        .artillery => {
            out.sites = @min(5, out.sites + tier / 3);
            out.guards += tier / 4;
        },
    }

    return out;
}

pub fn order(m: Map, i: usize) strike.Order {
    const mission = get(m, i);

    return .{
        .layout = switch (mission.goal) {
            .convoy => .convoy,
            .defense => .defense,
            .depot => .depot,
            .artillery => .artillery,
        },
        .vehicles = mission.vehicles,
        .tanks = mission.tanks,
        .sites = mission.sites,
        .fuel = mission.fuel,
        .guards = mission.guards,
        .seed = @as(u64, mapIndex(m)) * 7919 + (i % per_map) * 104729 + 17,
        .seconds = mission.seconds,
    };
}

fn clock(buf: []u8, seconds: f32) []const u8 {
    const whole: u32 = @intFromFloat(seconds);

    return std.fmt.bufPrint(buf, "{d}:{d:0>2}", .{ whole / 60, whole % 60 }) catch "";
}

pub fn brief(m: Mission, buf: []u8) [:0]const u8 {
    var tb: [16]u8 = undefined;
    const t = clock(&tb, m.seconds);

    return switch (m.goal) {
        .convoy => std.fmt.bufPrintSentinel(buf, "Destroy {d} of {d} convoy vehicles in {s}", .{ m.need, m.vehicles, t }, 0),
        .defense => std.fmt.bufPrintSentinel(buf, "Knock out {d} AA guns in {s}", .{ m.sites, t }, 0),
        .depot => std.fmt.bufPrintSentinel(buf, "Burn {d} fuel tanks in {s}", .{ m.fuel, t }, 0),
        .artillery => std.fmt.bufPrintSentinel(buf, "Silence {d} artillery pieces in {s}", .{ m.sites, t }, 0),
    } catch "";
}

pub fn objectiveKinds(goal: Goal) []const strike.Kind {
    return switch (goal) {
        .convoy => &.{ .truck, .apc, .tank },
        .defense => &.{.aa},
        .depot => &.{.fuel},
        .artillery => &.{.artillery},
    };
}

pub const Tally = struct { done: u16, total: u16 };

pub fn tally(f: *const Field, m: Mission) Tally {
    var out: Tally = .{ .done = 0, .total = 0 };

    for (objectiveKinds(m.goal)) |k| {
        out.done += f.destroyed[@intFromEnum(k)];
        out.total += f.placed[@intFromEnum(k)];
    }

    if (m.goal == .convoy) out.total = @min(out.total, m.need);

    return out;
}

pub fn won(f: *const Field, m: Mission) bool {
    const t = tally(f, m);

    return t.total > 0 and t.done >= t.total;
}

pub fn lostConvoy(f: *const Field, m: Mission) bool {
    if (m.goal != .convoy) return false;

    var placed: u16 = 0;

    for (objectiveKinds(.convoy)) |k| placed += f.placed[@intFromEnum(k)];

    const spare = placed -| @min(placed, m.need);

    return f.escaped > spare;
}

pub fn objective(f: *const Field, m: Mission, buf: []u8) [:0]const u8 {
    const t = tally(f, m);

    return switch (m.goal) {
        .convoy => std.fmt.bufPrintSentinel(buf, "Convoy destroyed {d}/{d}  Escaped {d}", .{ t.done, t.total, f.escaped }, 0),
        .defense => std.fmt.bufPrintSentinel(buf, "Air defense down {d}/{d}", .{ t.done, t.total }, 0),
        .depot => std.fmt.bufPrintSentinel(buf, "Depot burning {d}/{d}", .{ t.done, t.total }, 0),
        .artillery => std.fmt.bufPrintSentinel(buf, "Battery silenced {d}/{d}", .{ t.done, t.total }, 0),
    } catch "";
}

pub const Result = struct {
    targets: u32 = 0,
    time: u32 = 0,
    lives: u32 = 0,
    total: u32 = 0,
    stars: u8 = 0,
    fast: bool = false,
    clean: bool = false,
};

pub fn score(f: *const Field, m: Mission, completed: bool, seconds_left: f32, lives_left: u8, lost: u8) Result {
    var r: Result = .{ .targets = f.score };

    if (completed) {
        r.time = @as(u32, @intFromFloat(@max(0, seconds_left))) * time_points;
        r.lives = @as(u32, lives_left) * life_points;
        r.fast = seconds_left >= m.seconds * fast_share;
        r.clean = lost == 0;
        r.stars = 1 + @as(u8, @intFromBool(r.fast)) + @as(u8, @intFromBool(r.clean));
    }

    r.total = r.targets + r.time + r.lives;

    return r;
}

const testing = std.testing;

test "every map has four distinct ground missions with their own names" {
    for (maps) |m| {
        var goals: [per_map]Goal = undefined;

        for (0..per_map) |i| {
            const a = get(m, i);

            goals[i] = a.goal;

            for (0..i) |j| try testing.expect(!std.mem.eql(u8, a.name, get(m, j).name));
        }

        try testing.expectEqual([per_map]Goal{ .convoy, .defense, .depot, .artillery }, goals);
    }
}

test "convoy missions are won by kills and lost by escapes" {
    var f: Field = .{};
    const m = get(.desert, 0);

    f.placed[@intFromEnum(strike.Kind.truck)] = m.vehicles;

    try testing.expect(!won(&f, m));

    f.destroyed[@intFromEnum(strike.Kind.truck)] = m.need;

    try testing.expect(won(&f, m));

    f.destroyed[@intFromEnum(strike.Kind.truck)] = 0;
    f.escaped = m.vehicles - m.need + 1;

    try testing.expect(lostConvoy(&f, m));
}

test "stars reward speed and a clean run" {
    var f: Field = .{ .score = 900 };
    const m = get(.desert, 1);

    try testing.expectEqual(@as(u8, 3), score(&f, m, true, m.seconds * 0.6, 3, 0).stars);
    try testing.expectEqual(@as(u8, 2), score(&f, m, true, m.seconds * 0.6, 2, 1).stars);
    try testing.expectEqual(@as(u8, 1), score(&f, m, true, 5, 1, 2).stars);
    try testing.expectEqual(@as(u8, 0), score(&f, m, false, 5, 0, 3).stars);
    try testing.expect(score(&f, m, true, 60, 3, 0).total > 900);
}

test "every map holds every target its missions ask for" {
    const world = @import("world.zig");
    const gpa = std.heap.page_allocator;
    const before = terrain.current;
    const f = try testing.allocator.create(Field);

    defer testing.allocator.destroy(f);
    defer {
        terrain.current = before;
        terrain.configure();
    }

    for (maps) |m| {
        terrain.current = m;
        terrain.configure();
        world.reset(gpa);
        world.build(gpa);

        for (0..per_map) |i| {
            const mission = get(m, i);
            const wanted = switch (mission.goal) {
                .convoy => mission.need,
                .defense, .artillery => mission.sites,
                .depot => mission.fuel,
            };

            f.* = .{};
            strike.setup(gpa, f, order(m, i));

            try testing.expectEqual(@as(u16, wanted), tally(f, mission).total);

            if (mission.goal == .convoy) try testing.expect(f.depart + (f.route.len - @as(f32, @floatFromInt(mission.vehicles)) * strike.convoy_gap) / f.speed > 60);
        }
    }
}
