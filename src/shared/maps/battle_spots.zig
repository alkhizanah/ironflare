const std = @import("std");
const api = @import("api.zig");
const maps = @import("battle_maps.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");

const wd = api.world;
const Vec3 = api.Vec3;

pub fn turned(x: f32, z: f32) f32 {
    return @round(std.math.atan2(x, z) * 512) / 512;
}

pub fn Spots(comptime places: []const maps.Place, comptime land: type, comptime roads: type, comptime houses: type, comptime seed: u64) type {
    return struct {
        pub var loot: std.ArrayList(maps.Loot) = .empty;
        pub var cars: std.ArrayList(maps.Spot) = .empty;

        fn ground(x: f32, z: f32) Vec3 {
            return .{ .x = x, .y = land.height(x, z), .z = z };
        }

        const indoor = 200;

        fn addIndoor(gpa: std.mem.Allocator, r: *wd.Rng) void {
            const all = parts.drops.items;

            for (all, 0..) |d, i| {
                const left = all.len - i;
                const want = indoor -| loot.items.len;

                if (r.next() * @as(f32, @floatFromInt(left)) >= @as(f32, @floatFromInt(want))) continue;

                const known = d.place < places.len;

                loot.append(gpa, .{
                    .pos = d.pos,
                    .risk = if (known) places[d.place].risk else 0.25,
                    .place = if (known) d.place else null,
                    .inside = true,
                }) catch return;
            }
        }

        fn addLoot(gpa: std.mem.Allocator, r: *wd.Rng) void {
            addIndoor(gpa, r);

            for (places, 0..) |p, n| {
                const housed = p.kind == .town or p.kind == .village or p.kind == .farm;
                const want: usize = @intFromFloat(p.radius * @as(f32, if (housed) 0.05 else 0.07));
                var made: usize = 0;
                var tries: usize = 0;

                while (made < want and tries < 400) : (tries += 1) {
                    const ox = r.range(-1, 1);
                    const oz = r.range(-1, 1);

                    if (ox * ox + oz * oz > 1) continue;

                    const x = p.x + ox * p.radius;
                    const z = p.z + oz * p.radius;

                    if (land.height(x, z) < land.sea_level + 1 or roads.distance(x, z) < roads.half_width + 1) continue;
                    if (houses.covered(x, z, 0.8) or beds.taken(x, z, 0.6)) continue;

                    loot.append(gpa, .{ .pos = ground(x, z), .risk = p.risk, .place = @intCast(n) }) catch return;
                    made += 1;
                }
            }

            var tries: usize = 0;

            while (loot.items.len < 300 and tries < 4000) : (tries += 1) {
                const x = r.range(-980, 980);
                const z = r.range(-980, 980);
                const h = land.height(x, z);

                if (h < land.sea_level + 1.5 or h > 90 or (houses.covered(x, z, 0.8) or beds.taken(x, z, 0.6))) continue;

                const dx = land.height(x + 2, z) - land.height(x - 2, z);
                const dz = land.height(x, z + 2) - land.height(x, z - 2);

                if (dx * dx + dz * dz > 1.6 * 1.6) continue;

                loot.append(gpa, .{ .pos = ground(x, z), .risk = 0.15 }) catch return;
            }
        }

        fn addCars(gpa: std.mem.Allocator) void {
            for (roads.roads, 0..) |*road, k| {
                const pts = road.points();
                var i: usize = 14 + (k * 7) % 11;

                while (i + 8 < pts.len) : (i += 30) {
                    const a = pts[i];
                    const c = pts[i + 1];
                    const run = @sqrt((c.x - a.x) * (c.x - a.x) + (c.z - a.z) * (c.z - a.z));
                    const ux = (c.x - a.x) / run;
                    const uz = (c.z - a.z) / run;
                    const yaw = turned(ux, uz);
                    const lane: f32 = if ((i / 30) % 2 == 0) 2.1 else -2.1;
                    const at = ground(a.x + uz * lane, a.z - ux * lane);

                    if (houses.covered(at.x, at.z, 2.4) or beds.taken(at.x, at.z, 1.2)) continue;

                    cars.append(gpa, .{ .pos = at, .yaw = if (lane > 0) yaw else yaw + std.math.pi, .bike = (i / 30 + k) % 3 == 2 }) catch return;
                }
            }
        }

        pub fn setSpots(gpa: std.mem.Allocator) void {
            var r: wd.Rng = .{ .state = seed };

            loot.clearRetainingCapacity();
            cars.clearRetainingCapacity();
            addLoot(gpa, &r);
            addCars(gpa);

            var spawns: std.ArrayList(Vec3) = .empty;
            var yaws: std.ArrayList(f32) = .empty;
            var spots: std.ArrayList(Vec3) = .empty;
            var anchors: std.ArrayList(Vec3) = .empty;
            var parked: std.ArrayList(wd.Spot) = .empty;

            for (loot.items, 0..) |l, i| {
                if (i % 4 == 0) spots.append(gpa, l.pos) catch {};

                if (i % 9 == 0) {
                    spawns.append(gpa, l.pos) catch {};
                    yaws.append(gpa, turned(-l.pos.x, -l.pos.z)) catch {};
                }

                if (i % 12 == 0) anchors.append(gpa, l.pos.add(.{ .y = 14 })) catch {};
            }

            for (cars.items) |c| parked.append(gpa, .{ .pos = c.pos, .yaw = c.yaw }) catch {};

            wd.spawns = spawns.toOwnedSlice(gpa) catch &.{};
            wd.spawn_yaws = yaws.toOwnedSlice(gpa) catch &.{};
            wd.weapon_spots = spots.toOwnedSlice(gpa) catch &.{};
            wd.drone_anchors = anchors.toOwnedSlice(gpa) catch &.{};
            wd.vehicle_spots = parked.toOwnedSlice(gpa) catch &.{};
        }
    };
}
