const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
const movement = @import("movement.zig");
const jumppads = @import("jumppads.zig");
const world = @import("world.zig");
const nav = @import("nav.zig");
const grid = @import("grid.zig");
const points = @import("points.zig");

const Vec3 = math.Vec3;
const Zone = points.Zone;

pub const maps = [_]terrain.Map{ .desert, .islands, .alpine, .construction, .japan, .forest, .neon };
pub const squad = 5;
pub const pen: f32 = 7;

const Flat = [2]f32;

const Layout = struct {
    hill: Flat,
    corners: [2]Flat,
    points: [points.max_points]Flat,
    attack: [points.max_points]Flat,
    defend: [points.max_points]Flat,
};

const desert: Layout = .{
    .hill = .{ 0, -10 },
    .corners = .{ .{ -18, 27 }, .{ 13, -50 } },
    .points = .{ .{ 16, 4 }, .{ -13, -8 }, .{ -10, -45 } },
    .attack = .{ .{ 41, 35 }, .{ 27, -6 }, .{ -26, -12 } },
    .defend = .{ .{ 5, -26 }, .{ -22, -32 }, .{ 15, -66 } },
};

const islands: Layout = .{
    .hill = .{ -6, 24 },
    .corners = .{ .{ -42, 7 }, .{ 29, 49 } },
    .points = .{ .{ 20, 44 }, .{ -6, 24 }, .{ -16, -2 } },
    .attack = .{ .{ 60, 24 }, .{ 27, 49 }, .{ 6, 40 } },
    .defend = .{ .{ -10, 38 }, .{ -30, 11 }, .{ -50, -14 } },
};

const alpine: Layout = .{
    .hill = .{ 2, 11 },
    .corners = .{ .{ -40, 25 }, .{ 43, -2 } },
    .points = .{ .{ 36, -9 }, .{ 2, 11 }, .{ -40, 30 } },
    .attack = .{ .{ 67, -36 }, .{ 35, -12 }, .{ -4, 11 } },
    .defend = .{ .{ 9, 13 }, .{ -28, 23 }, .{ -50, 65 } },
};

const construction: Layout = .{
    .hill = .{ -2, 7 },
    .corners = .{ .{ -42, 13 }, .{ 39, -10 } },
    .points = .{ .{ -22, -37 }, .{ -2, 7 }, .{ -48, 9 } },
    .attack = .{ .{ 12, -60 }, .{ 7, -30 }, .{ -8, 3 } },
    .defend = .{ .{ -12, -6 }, .{ -28, 30 }, .{ -62, 41 } },
};

const japan: Layout = .{
    .hill = .{ 4, -3 },
    .corners = .{ .{ -32, -14 }, .{ 37, -18 } },
    .points = .{ .{ -19, -20 }, .{ 4, -3 }, .{ 22, 25 } },
    .attack = .{ .{ -58, -26 }, .{ -38, -20 }, .{ 3, -10 } },
    .defend = .{ .{ 9, -4 }, .{ 33, 19 }, .{ 21, 57 } },
};

const forest: Layout = .{
    .hill = .{ -8, 3 },
    .corners = .{ .{ -24, 45 }, .{ 13, -36 } },
    .points = .{ .{ 42, -2 }, .{ -8, 3 }, .{ -13, 34 } },
    .attack = .{ .{ 60, -36 }, .{ 21, -28 }, .{ -30, -2 } },
    .defend = .{ .{ 8, -12 }, .{ -20, 33 }, .{ 7, 63 } },
};

const neon: Layout = .{
    .hill = .{ 1, 20 },
    .corners = .{ .{ -44, 25 }, .{ 37, 37 } },
    .points = .{ .{ 42, 28 }, .{ 2, 21 }, .{ -38, -4 } },
    .attack = .{ .{ 46, -18.5 }, .{ 37, 11.5 }, .{ -14, 22 } },
    .defend = .{ .{ 7, 38.5 }, .{ -39.5, 25 }, .{ -11, -42.5 } },
};

const hill_radius: f32 = 7;
const push_radius: f32 = 6.5;

fn layout() Layout {
    return switch (terrain.current) {
        .islands => islands,
        .alpine => alpine,
        .construction => construction,
        .japan => japan,
        .forest => forest,
        .neon => neon,
        else => desert,
    };
}

fn stand(pieces: []const map.Piece, at: Flat) ?Vec3 {
    var pos: Vec3 = .{ .x = at[0], .y = terrain.height(at[0], at[1]), .z = at[1] };

    for (0..4) |_| {
        if (!movement.solidAt(pieces, pos)) break;

        pos.y += movement.step_height * 0.5;
    } else return null;

    return if (movement.adrift(pieces, pos)) null else pos;
}

fn ground(at: Flat) Vec3 {
    return stand(world.pieces, at) orelse .{ .x = at[0], .y = terrain.height(at[0], at[1]), .z = at[1] };
}

pub fn zone(mode: points.Mode, stage: u8) Zone {
    const l = layout();

    if (mode == .hill) return .{ .at = ground(l.hill), .radius = hill_radius };

    return .{ .at = ground(l.points[@min(stage, points.max_points - 1)]), .radius = push_radius };
}

pub const Side = enum { attack, defend };

pub fn home(mode: points.Mode, stage: u8, side: Side) Vec3 {
    const l = layout();
    const i = @min(stage, points.max_points - 1);

    if (mode == .hill) return ground(l.corners[@backingInt(side)]);

    return ground(if (side == .attack) l.attack[i] else l.defend[i]);
}

pub fn seats(centre: Vec3) [squad]Vec3 {
    var out: [squad]Vec3 = @splat(centre);
    var n: usize = 0;

    for (0..3) |lap| {
        const reach = 2.4 + 1.6 * @as(f32, @floatFromInt(lap));

        for (0..8) |k| {
            if (n == squad) return out;

            const a = (@as(f32, @floatFromInt(k)) + 0.5 * @as(f32, @floatFromInt(lap))) * std.math.tau / 8;
            const at = stand(world.pieces, .{ centre.x + @sin(a) * reach, centre.z + @cos(a) * reach }) orelse continue;

            if (@abs(at.y - centre.y) > 1.6 or !clear(centre, at)) continue;

            for (out[0..n]) |o| {
                if (o.sub(at).flatLength() < 1.6) break;
            } else {
                out[n] = at;
                n += 1;
            }
        }
    }

    return out;
}

fn clear(from: Vec3, to: Vec3) bool {
    const eye: Vec3 = .{ .y = 1 };
    const way = to.sub(from);
    const len = way.length();

    return len < 0.1 or movement.raycast(world.pieces, from.add(eye), way.scale(1 / len), len) == null;
}

fn load(m: terrain.Map) void {
    const gpa = std.heap.page_allocator;

    terrain.current = m;
    terrain.configure();
    world.reset(gpa);
    world.build(gpa);
    grid.reset();
    nav.prepare(world.pieces, terrain.play - 4);

    while (!nav.ready()) nav.prepare(world.pieces, terrain.play - 4);
}

fn settle(goal: Vec3) nav.Field {
    var f: nav.Field = .{};

    for (0..40) |_| f.update(goal, 100_000);

    return f;
}

fn walk(f: *const nav.Field, from: Vec3) ?f32 {
    if (!f.reaches(from)) return null;

    var at = from;
    var len: f32 = 0;

    for (0..400) |_| {
        const step = f.toward(at, 1) orelse break;
        const next = nav.floorAt(at.x + step.x, at.z + step.z) orelse break;

        len += next.sub(at).flatLength();
        at = next;
    }

    return len;
}

fn ways(z: Zone, f: *const nav.Field) u32 {
    var hits: u32 = 0;

    for (0..8) |k| {
        const a = @as(f32, @floatFromInt(k)) * std.math.tau / 8;
        const reach = z.radius + 5;

        for ([_]f32{ -0.3, 0, 0.3 }) |bend| {
            const at = nav.floorAt(z.at.x + @sin(a + bend) * reach, z.at.z + @cos(a + bend) * reach) orelse continue;

            if ((walk(f, at) orelse 1e9) > reach * 1.7) continue;

            hits += 1;

            break;
        }
    }

    return hits;
}

fn standing(z: Zone) f32 {
    var good: f32 = 0;
    var all: f32 = 0;
    var x = -z.radius;

    while (x <= z.radius) : (x += 1) {
        var d = -z.radius;

        while (d <= z.radius) : (d += 1) {
            if (x * x + d * d > z.radius * z.radius) continue;

            all += 1;

            const at = nav.floorAt(z.at.x + x, z.at.z + d) orelse continue;

            if (z.holds(at) and !wet(at)) good += 1;
        }
    }

    return good / all;
}

fn wet(at: Vec3) bool {
    const level = terrain.waterSurface(at.x, at.z) orelse return false;

    return at.y < level;
}

fn exposed(a: [squad]Vec3, b: [squad]Vec3) bool {
    for (a) |from| {
        for (b) |to| {
            const eye = from.add(.{ .y = movement.eye_height });

            for ([_]f32{ 0.9, 1.6 }) |up| {
                const line = to.add(.{ .y = up }).sub(eye);
                const len = line.length();

                if (movement.raycast(world.pieces, eye, line.scale(1 / len), len - 0.3) == null) return true;
            }
        }
    }

    return false;
}

fn padNear(at: Vec3, reach: f32) bool {
    for (jumppads.list()) |p| {
        if (p.pos().sub(at).flatLength() < reach or p.landing().sub(at).flatLength() < reach and @abs(p.landing().y - at.y) < 2) return true;
    }

    return false;
}

test "points and spawns sit on open, dry, walkable ground on every combat map" {
    const loud = std.c.getenv("DF_POINTSLOG") != null;
    var bad: u32 = 0;

    for (maps) |m| {
        load(m);

        for ([_]points.Mode{ .hill, .push }) |mode| {
            const stages: u8 = if (mode == .hill) 1 else points.max_points;

            for (0..stages) |i| {
                const stage: u8 = @intCast(i);
                const z = zone(mode, stage);
                var f = settle(z.at);
                const homes = [2]Vec3{ home(mode, stage, .attack), home(mode, stage, .defend) };
                const sits = [2][squad]Vec3{ seats(homes[0]), seats(homes[1]) };
                var len: [2]f32 = .{ 0, 0 };
                var fine = standing(z) > 0.7 and ways(z, &f) >= 3 and !padNear(z.at, z.radius + 1.5) and !wet(z.at);

                for (sits, homes, &len) |sit, h, *d| {
                    d.* = walk(&f, h) orelse 1e9;
                    fine = fine and d.* > 24 and d.* < 75 and !padNear(h, 5);

                    for (sit, 0..) |at, k| {
                        fine = fine and f.reaches(at) and !movement.solidAt(world.pieces, at) and !wet(at);

                        for (sit[0..k]) |o| fine = fine and o.sub(at).flatLength() > 1.5;
                    }
                }

                const seen = exposed(sits[0], sits[1]);

                fine = fine and !seen and (mode == .push or @abs(len[0] - len[1]) < 7);

                if (loud or !fine) std.debug.print("{s} {s} {d}: at {d:.1},{d:.1},{d:.1} standing {d:.2} ways {d} walk {d:.0}/{d:.0} seen {} pad {} zone in sight {}/{} {s}\n", .{ @tagName(m), @tagName(mode), i, z.at.x, z.at.y, z.at.z, standing(z), ways(z, &f), len[0], len[1], seen, padNear(z.at, z.radius + 1.5), exposed(sits[0], @splat(z.at)), exposed(sits[1], @splat(z.at)), if (fine) "" else "BAD" });

                bad += @intFromBool(!fine);
            }
        }
    }

    try std.testing.expectEqual(@as(u32, 0), bad);
}

test "points move both homes forward with every capture and keep the hill corners fixed" {
    for (maps) |m| {
        terrain.current = m;

        for (0..2) |stage| {
            const now: u8 = @intCast(stage);
            const next = now + 1;

            try std.testing.expect(zone(.push, now).at.sub(zone(.push, next).at).flatLength() > push_radius * 2);

            for ([_]Side{ .attack, .defend }) |side| {
                try std.testing.expect(home(.push, now, side).sub(home(.push, next, side)).flatLength() > pen);
            }

            for ([_]Side{ .attack, .defend }) |side| {
                try std.testing.expectEqual(home(.hill, 0, side), home(.hill, next, side));
            }
        }
    }
}
