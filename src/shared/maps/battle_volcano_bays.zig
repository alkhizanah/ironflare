const std = @import("std");
const maps = @import("battle_maps.zig");
const land = @import("battle_volcano_land.zig");
const roads = @import("battle_volcano_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const spots = @import("battle_spots.zig");

const Stand = struct { x: f32, z: f32, want: usize, reach: f32 = 120 };

const stands = [_]Stand{
    .{ .x = -470, .z = 440, .want = 3 },
    .{ .x = 660, .z = -330, .want = 3 },
    .{ .x = 40, .z = -784, .want = 3, .reach = 200 },
    .{ .x = -600, .z = 120, .want = 2 },
    .{ .x = 330, .z = -48, .want = 2 },
    .{ .x = -560, .z = -508, .want = 2 },
    .{ .x = 392, .z = 170, .want = 2 },
    .{ .x = -110, .z = 452, .want = 2 },
    .{ .x = 500, .z = 380, .want = 2 },
    .{ .x = -138, .z = -282, .want = 1, .reach = 160 },
    .{ .x = -770, .z = -190, .want = 2 },
    .{ .x = 300, .z = 700, .want = 2 },
    .{ .x = 780, .z = 60, .want = 1 },
    .{ .x = -400, .z = -750, .want = 1 },
    .{ .x = 560, .z = -640, .want = 1 },
    .{ .x = -690, .z = 220, .want = 1 },
};

const verge = roads.half_width + 2.1;
const apart = 9;
const room = 2.3;
const nose = 2.4;

var store: [48]maps.Spot = undefined;
var count: usize = 0;

pub fn all() []const maps.Spot {
    return store[0..count];
}

fn level(x: f32, z: f32, ux: f32, uz: f32) bool {
    const y = land.height(x, z);

    if (y < land.sea_level + 1.2 or land.waterLevel(x, z) > y - 0.6 or land.lava.away(x, z) < 14) return false;

    for ([_][2]f32{ .{ nose, 0 }, .{ -nose, 0 }, .{ 0, 1.2 }, .{ 0, -1.2 } }) |o| {
        const h = land.height(x + ux * o[0] - uz * o[1], z + uz * o[0] + ux * o[1]);

        if (@abs(h - y) > 0.22 * (@abs(o[0]) + @abs(o[1]))) return false;
    }

    return true;
}

fn clear(x: f32, z: f32, blocked: []const [3]f32) bool {
    for (store[0..count]) |s| {
        if (std.math.hypot(s.pos.x - x, s.pos.z - z) < apart) return false;
    }

    for (blocked) |b| {
        if (std.math.hypot(b[0] - x, b[1] - z) < b[2] + room) return false;
    }

    for (beds.list.items) |p| {
        if (std.math.hypot(p.pos.x - x, p.pos.z - z) < 7) return false;
    }

    const y = land.height(x, z);

    for (parts.list.items) |p| {
        if (p.inside or x < p.min.x - room - 0.6 or x > p.max.x + room + 0.6 or z < p.min.z - room - 0.6 or z > p.max.z + room + 0.6) continue;
        if (p.max.y > y + 0.25 and p.min.y < y + 3) return false;
    }

    return true;
}

const Try = struct { x: f32, z: f32, yaw: f32, far: f32 };

fn nearer(_: void, a: Try, b: Try) bool {
    return a.far < b.far;
}

fn fill(s: Stand, blocked: []const [3]f32) void {
    var tries: [256]Try = undefined;
    var n: usize = 0;

    for (roads.roads) |*road| {
        const pts = road.points();

        for (1..@max(pts.len, 2) - 1) |i| {
            const p = pts[i];

            if (std.math.hypot(p.x - s.x, p.z - s.z) > s.reach) continue;

            const dx = pts[i + 1].x - pts[i - 1].x;
            const dz = pts[i + 1].z - pts[i - 1].z;
            const run = @max(0.1, @sqrt(dx * dx + dz * dz));

            for ([_]f32{ 1, -1 }) |side| {
                const ux = side * dx / run;
                const uz = side * dz / run;
                const x = p.x + uz * verge;
                const z = p.z - ux * verge;

                if (n == tries.len or roads.distance(x, z) < verge - 0.5 or !level(x, z, ux, uz)) continue;

                tries[n] = .{ .x = x, .z = z, .yaw = spots.turned(ux, uz), .far = std.math.hypot(x - s.x, z - s.z) };
                n += 1;
            }
        }
    }

    std.mem.sort(Try, tries[0..n], {}, nearer);

    var made: usize = 0;

    for (tries[0..n]) |t| {
        if (made == s.want or count == store.len) return;
        if (!clear(t.x, t.z, blocked)) continue;

        store[count] = .{ .pos = .{ .x = t.x, .y = land.height(t.x, t.z), .z = t.z }, .yaw = t.yaw };
        count += 1;
        made += 1;
    }
}

pub fn find(blocked: []const [3]f32) void {
    count = 0;

    for (stands) |s| fill(s, blocked);
    for (all()) |s| beds.mark(s.pos.x - 4.6, s.pos.z - 4.6, s.pos.x + 4.6, s.pos.z + 4.6);
}
