const std = @import("std");
const math = @import("math.zig");
const movement = @import("movement.zig");
const world = @import("world.zig");
const shuttle = @import("badminton.zig");
const Vec3 = math.Vec3;

const cam_back: f32 = 3.7;
var half_length = shuttle.squad.half_length;
var half_width = shuttle.squad.half_width;
var spread: f32 = 0;
var picky: u2 = 3;
var both_ends = false;
const roughest: f32 = 0.5;
const headroom: f32 = 9;
const stride: f32 = 4;
const turns = 6;

pub const Court = struct {
    at: Vec3 = .{},
    along: Vec3 = .{ .z = 1 },
    across: Vec3 = .{ .x = 1 },

    pub fn spot(c: Court, x: f32, z: f32) Vec3 {
        return c.at.add(c.across.scale(x)).add(c.along.scale(z));
    }

    pub fn local(c: Court, p: Vec3) [2]f32 {
        const d = p.sub(c.at);

        return .{ d.dot(c.across), d.dot(c.along) };
    }

    pub fn sideOf(c: Court, p: Vec3) u8 {
        return if (c.local(p)[1] < 0) 0 else 1;
    }

    pub fn holds(c: Court, p: Vec3, size: shuttle.Size) bool {
        const l = c.local(p);

        return @abs(l[0]) <= size.half_width and @abs(l[1]) <= size.half_length;
    }
};

pub fn floorAt(x: f32, z: f32, near: f32) ?f32 {
    const top = near + 6;
    const down = movement.raycast(world.pieces, .{ .x = x, .y = top, .z = z }, .{ .y = -1 }, 12) orelse return null;

    return top - down.t;
}

fn rough(court: Court, limit: f32) ?struct { spread: f32, mean: f32 } {
    var low: f32 = 1e9;
    var high: f32 = -1e9;
    var sum: f32 = 0;
    var n: f32 = 0;

    for (0..5) |i| {
        for (0..7) |j| {
            const x = (@as(f32, @floatFromInt(i)) / 2 - 1) * (half_width + 1);
            const z = (@as(f32, @floatFromInt(j)) / 3 - 1) * (half_length + 1);
            const p = court.spot(x, z);
            const y = floorAt(p.x, p.z, court.at.y) orelse return null;

            if (wet(p.x, p.z, y)) return null;

            low = @min(low, y);
            high = @max(high, y);
            sum += y;
            n += 1;

            if (high - low > limit) return null;
            if (movement.raycast(world.pieces, .{ .x = p.x, .y = y + 0.4, .z = p.z }, math.up, headroom) != null) return null;
        }
    }

    const mean = sum / n;

    for (0..5) |i| {
        const x = (@as(f32, @floatFromInt(i)) / 2 - 1) * half_width;

        for ([_]f32{ 0.6, 1.6 }) |up| {
            const from = court.spot(x, -half_length).add(.{ .y = mean - court.at.y + up });

            if (movement.raycast(world.pieces, from, court.along, half_length * 2) != null) return null;
        }
    }

    for (0..7) |j| {
        const z = (@as(f32, @floatFromInt(j)) / 3 - 1) * half_length;
        const from = court.spot(-half_width, z).add(.{ .y = mean - court.at.y + 1 });

        if (movement.raycast(world.pieces, from, court.across, half_width * 2) != null) return null;
    }

    if (picky > 0 and blocked(court, half_width + 1, half_length + 1, mean, high + 0.06)) return null;
    if (picky > 1 and blocked(cameraStrip(court, 1), half_width * 0.95, cam_back / 2 + 0.6, mean, mean + 0.8)) return null;
    if (both_ends and picky > 1 and blocked(cameraStrip(court, -1), half_width * 0.95, cam_back / 2 + 0.6, mean, mean + 0.8)) return null;
    if (picky > 1 and shaded(court, mean)) return null;
    if (picky > 2 and overgrown(court, mean)) return null;

    return .{ .spread = high - low, .mean = mean };
}

fn shaded(court: Court, mean: f32) bool {
    for ([_][]const world.Placement{ world.placements, world.scenery }) |group| {
        for (group) |pl| {
            const info = @import("props.zig").info(pl.kind);

            if (info.group != .tree and (!info.foliage or info.group == .ground)) continue;
            if (pl.pos.y + info.max[1] * pl.scale < mean + 1.3 or pl.pos.y + info.min[1] * pl.scale > mean + 5) continue;

            const r = @max(@max(-info.min[0], info.max[0]), @max(-info.min[2], info.max[2])) * pl.scale + 0.4;
            const at = court.local(pl.pos);
            const back = if (both_ends) @abs(at[1]) else at[1];

            if (@abs(at[0]) < half_width + 0.7 + r and back > -(half_length + 0.3 + r) and back < half_length + cam_back + 1.2 + r) return true;
        }
    }

    return false;
}

fn cameraStrip(court: Court, side: f32) Court {
    var strip = court;

    strip.at = court.spot(0, (half_length + 0.6 + cam_back / 2) * side);

    return strip;
}

fn blocked(court: Court, wide: f32, long: f32, mean: f32, low: f32) bool {
    var near = @import("grid.zig").rect(world.pieces, @import("geom.zig").Rect.around(court.at, @sqrt(wide * wide + long * long)));

    while (near.next()) |piece| {
        const b = piece.shape.bounds();

        if (b.max.y < low or b.min.y > mean + 4.2) continue;

        const half = b.max.sub(b.min).scale(0.5);
        const from = b.min.add(half).sub(court.at);

        if (@abs(from.x) > half.x + wide * @abs(court.across.x) + long * @abs(court.along.x)) continue;
        if (@abs(from.z) > half.z + wide * @abs(court.across.z) + long * @abs(court.along.z)) continue;
        if (@abs(from.x * court.across.x + from.z * court.across.z) > wide + half.x * @abs(court.across.x) + half.z * @abs(court.across.z)) continue;
        if (@abs(from.x * court.along.x + from.z * court.along.z) > long + half.x * @abs(court.along.x) + half.z * @abs(court.along.z)) continue;

        return true;
    }

    return false;
}

fn overgrown(court: Court, mean: f32) bool {
    for (world.placements) |pl| {
        const l = court.local(pl.pos);

        if (@abs(l[0]) > 20 or @abs(l[1]) > 30) continue;

        const info = @import("props.zig").info(pl.kind);

        if (info.collide != .none and !info.foliage) continue;

        const wide = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;
        const top = pl.pos.y + info.max[1] * pl.scale - mean;

        if (!info.foliage and wide > 6) continue;
        if (top < 0.45 or pl.pos.y + info.min[1] * pl.scale > mean + 5) continue;

        const reach = wide * 0.42;
        const back = if (both_ends) @abs(l[1]) else l[1];

        if (@abs(l[0]) > half_width + 0.6 + reach) continue;
        if (back < -(half_length + 0.6 + reach) or back > half_length + (if (top > 1.3) cam_back + 1.2 else 0.6) + reach) continue;

        return true;
    }

    return false;
}

fn wet(x: f32, z: f32, y: f32) bool {
    return if (@import("terrain.zig").waterSurface(x, z)) |w| w > y - 0.3 else false;
}

const Search = struct {
    best: ?Court = null,
    least: f32,

    fn look(s: *Search, x: f32, z: f32, near: f32) void {
        const y = floorAt(x, z, near) orelse return;

        if (wet(x, z, y)) return;

        for (0..turns) |t| {
            const along = math.flatDir(@as(f32, @floatFromInt(t)) / turns * std.math.pi);

            if (s.tried(x, y, z, along)) return;
            if (!both_ends and picky > 1 and s.tried(x, y, z, along.scale(-1))) return;
        }
    }

    fn tried(s: *Search, x: f32, y: f32, z: f32, along: Vec3) bool {
        const court: Court = .{ .at = .{ .x = x, .y = y, .z = z }, .along = along, .across = math.up.cross(along).normalize() };
        const found = rough(court, s.least) orelse return false;

        s.least = found.spread;
        s.best = court;
        s.best.?.at.y = found.mean;

        return s.done();
    }

    fn done(s: Search) bool {
        return s.least < 0.03;
    }
};

pub fn findCourt(limit: f32) ?Court {
    var s: Search = .{ .least = limit };

    for (world.spawns) |p| {
        s.look(p.x, p.z, p.y);

        if (s.done()) break;
    }

    const steps: i32 = @intFromFloat((@import("terrain.zig").play - half_length) / stride);
    var ring: i32 = 0;

    while (ring <= steps and !s.done()) : (ring += 1) {
        var i = -ring;

        while (i <= ring) : (i += 1) {
            var j = -ring;

            while (j <= ring) : (j += if (@abs(i) == ring or ring == 0) 1 else 2 * ring) {
                const x = @as(f32, @floatFromInt(i)) * stride;
                const z = @as(f32, @floatFromInt(j)) * stride;

                s.look(x, z, @import("terrain.zig").height(x, z));

                if (s.done()) break;
            }

            if (s.done()) break;
        }
    }

    spread = s.least;

    return s.best;
}

const wide_sizes = [_]f32{ 1, 0.86, 0.78 };
const slim_sizes = [_]f32{ 0.7, 0.65, 0.6 };
const plaza: [2]f32 = .{ 46, -54 };

fn plazaCourt(size: shuttle.Size) ?Court {
    if (@import("terrain.zig").current != .islands) return null;

    for ([_]u2{ 3, 2 }) |care| {
        picky = care;

        for (wide_sizes ++ slim_sizes) |k| {
            half_width = size.half_width * k;

            var s: Search = .{ .least = roughest };

            s.look(plaza[0], plaza[1], @import("terrain.zig").height(plaza[0], plaza[1]));

            if (s.best) |c| {
                spread = s.least;

                return c;
            }
        }
    }

    return null;
}

fn sizedCourt(size: shuttle.Size, sizes: []const f32, care: u2, limit: f32) ?Court {
    picky = care;

    for (sizes) |k| {
        half_width = size.half_width * k;

        if (findCourt(limit)) |c| return c;
    }

    return null;
}

fn widestCourt(duel: bool) ?Court {
    const size = if (duel) shuttle.single else shuttle.squad;

    half_length = shuttle.single.half_length;

    if (plazaCourt(size)) |c| return c;

    for ([_][]const f32{ &wide_sizes, &slim_sizes }, [_]f32{ size.half_length, shuttle.single.half_length }) |sizes, long| {
        half_length = long;

        for ([_]u2{ 3, 2, 1 }) |care| {
            for ([_]f32{ 0.12, roughest }) |limit| {
                if (sizedCourt(size, sizes, care, limit)) |c| return c;
            }
        }
    }

    half_length = size.half_length;

    for ([_]f32{ roughest, 1.5, 3 }) |limit| {
        for ([_]u2{ 1, 0 }) |care| {
            if (sizedCourt(size, &wide_sizes, care, limit)) |c| return c;
        }
    }

    half_width = size.half_width;

    return null;
}

pub const Layout = struct {
    court: Court = .{},
    width: f32 = shuttle.squad.half_width,
    length: f32 = shuttle.squad.half_length,
    spread: f32 = 0,
};

// Each server worker hosts one map. Reuse the same search as local play.
var cached_map: ?@import("terrain.zig").Map = null;
var cache: [2]?Layout = @splat(null);

pub fn locate(duel: bool, online: bool) Layout {
    const terrain = @import("terrain.zig");
    if (cached_map != terrain.current or online != both_ends) {
        both_ends = online;
        cache = @splat(null);
        cached_map = terrain.current;
    }
    const entry = &cache[@intFromBool(duel)];
    if (entry.* == null) {
        const court = widestCourt(duel) orelse Court{ .at = .{ .y = terrain.height(0, 0) } };
        entry.* = .{ .court = court, .length = half_length, .width = half_width, .spread = spread };
    }
    return entry.*.?;
}
