const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const route = @import("race_route.zig");

const Vec3 = math.Vec3;

pub const Kind = enum(u8) { jump, barrel };

pub const Spot = struct { distance: f32, lateral: f32, kind: Kind, side: f32 = 1, clear: f32 };

pub const Ramp = struct {
    kind: Kind = .jump,
    origin: Vec3 = .{},
    fwd: Vec3 = .{},
    right: Vec3 = .{},
    distance: f32 = 0,
    lateral: f32 = 0,
    length: f32 = 10,
    width: f32 = 5,
    rise: f32 = 1.5,
    side: f32 = 1,
    clear: f32 = 60,

    pub fn local(r: Ramp, x: f32, z: f32) [2]f32 {
        const dx = x - r.origin.x;
        const dz = z - r.origin.z;

        return .{ dx * r.fwd.x + dz * r.fwd.z, dx * r.right.x + dz * r.right.z };
    }

    pub fn point(r: Ramp, s: f32, u: f32) Vec3 {
        const p = r.origin.add(r.fwd.scale(s)).add(r.right.scale(u));

        return .{ .x = p.x, .y = terrain.height(p.x, p.z) + r.lift(s, u), .z = p.z };
    }

    pub fn kindIndex(r: Ramp) usize {
        return @intFromFloat(@max(0, r.distance / 40));
    }

    pub fn twist(r: Ramp, u: f32) f32 {
        if (r.kind == .jump) return 1;

        const k = std.math.clamp(u / (r.width * 0.5), -1, 1) * r.side;

        return 1 + 0.8 * k;
    }

    pub fn lift(r: Ramp, s: f32, u: f32) f32 {
        if (s <= 0) return 0;

        if (s > r.length) return (r.rise + (s - r.length) * r.slope(u)) * r.twist(u);

        const t = s / r.length;

        return r.rise * t * @sqrt(t) * r.twist(u);
    }

    pub fn deck(r: Ramp, x: f32, z: f32) f32 {
        const q = r.local(x, z);

        if (@abs(q[1]) > r.width * 0.5 or q[0] < 0) return 0;

        return r.lift(@min(q[0], r.length), q[1]);
    }

    pub fn slope(r: Ramp, u: f32) f32 {
        _ = u;

        return r.rise * 1.5 / r.length;
    }
};

pub const overhang: f32 = 1.9;
pub const max = 10;

pub var list: [max]Ramp = @splat(.{});
pub var count: usize = 0;
var loaded: terrain.Map = .facility;

const forest_camp = [_]Spot{
    .{ .distance = 36, .lateral = -3.6, .kind = .jump, .clear = 84 },
    .{ .distance = 156, .lateral = 3.6, .kind = .barrel, .side = 1, .clear = 100 },
};

const frontier_road = [_]Spot{
    .{ .distance = 306, .lateral = 4, .kind = .barrel, .side = 1, .clear = 85 },
    .{ .distance = 468, .lateral = 4, .kind = .jump, .clear = 110 },
    .{ .distance = 840, .lateral = 4, .kind = .jump, .clear = 110 },
};

pub fn spots(map: terrain.Map) []const Spot {
    return switch (map) {
        .forest_race => &forest_camp,
        .desert_race => &frontier_road,
        else => &.{},
    };
}

pub fn load(map: terrain.Map) void {
    count = 0;
    loaded = map;

    if (route.track.count == 0) return;

    for (spots(map)) |s| {
        if (count >= max) break;

        list[count] = place(s);
        count += 1;
    }
}

pub fn place(s: Spot) Ramp {
    const length: f32 = 9.5;
    const start = route.track.point(s.distance, s.lateral);
    const end = route.track.point(s.distance + length, s.lateral);
    const d = Vec3{ .x = end.x - start.x, .z = end.z - start.z };
    const len = @max(d.length(), 0.01);
    const fwd = d.scale(1 / len);

    return .{
        .kind = s.kind,
        .origin = .{ .x = start.x, .y = terrain.height(start.x, start.z), .z = start.z },
        .fwd = fwd,
        .right = fwd.cross(math.up),
        .distance = s.distance,
        .lateral = s.lateral,
        .length = length,
        .width = 5.2,
        .rise = if (s.kind == .jump) 2.05 else 1.9,
        .side = s.side,
        .clear = s.clear,
    };
}

pub fn clear() void {
    count = 0;
}

pub fn active() []const Ramp {
    return if (loaded == terrain.current) list[0..count] else &.{};
}

pub fn under(x: f32, z: f32) bool {
    for (active()) |r| {
        const q = r.local(x, z);

        if (q[0] > -2.5 and q[0] < r.length + overhang and @abs(q[1]) < r.width * 0.5 + 0.1) return true;
    }

    return false;
}

pub fn height(x: f32, z: f32, from: f32) ?f32 {
    for (active()) |r| {
        const dx = x - r.origin.x;
        const dz = z - r.origin.z;

        if (dx * dx + dz * dz > (r.length + overhang + r.width) * (r.length + overhang + r.width)) continue;

        const q = r.local(x, z);

        if (q[0] < 0 or q[0] > r.length + overhang or @abs(q[1]) > r.width * 0.5 + 0.1) continue;

        const ground = terrain.height(x, z);
        const top = ground + r.lift(q[0], q[1]);
        const back = @max(q[0] - deck_reach, 0);

        if (ground + @min(r.lift(back, q[1]), r.lift(back, 0)) > from + step_up) continue;

        return top;
    }

    return null;
}

pub fn entry(x: f32, z: f32) f32 {
    for (active()) |r| {
        const q = r.local(x, z);

        if (q[0] >= 0 and q[0] <= r.length + overhang and @abs(q[1]) <= r.width * 0.5 + 0.1) return math.clamp01(q[0] / 4);
    }

    return 1;
}

const step_up: f32 = 0.62;
const deck_reach: f32 = 2;

pub fn blocked(prev: Vec3, next: Vec3, half: f32) bool {
    for (active()) |r| {
        const b = r.local(next.x, next.z);
        const edge = r.width * 0.5 + half * 0.7;

        if (b[0] < 0.4 or b[0] > r.length + 0.3 or @abs(b[1]) >= edge) continue;

        const a = r.local(prev.x, prev.z);

        if (a[0] > 0 and @abs(a[1]) < edge) continue;

        const inner = std.math.clamp(b[1], -r.width * 0.5, r.width * 0.5);

        if (terrain.height(next.x, next.z) + r.lift(b[0], inner) > prev.y + 0.34) return true;
    }

    return false;
}

pub fn launched(prev: Vec3, pos: Vec3) ?*const Ramp {
    for (active()) |*r| {
        const a = r.local(prev.x, prev.z);
        const b = r.local(pos.x, pos.z);

        if (a[0] >= r.length - 0.2 or b[0] < r.length - 0.2) continue;

        if (@abs(b[1]) > r.width * 0.5 + 0.35 or b[0] > r.length + overhang + 1.5) continue;

        if (pos.y < terrain.height(pos.x, pos.z) + r.lift(r.length, b[1]) * 0.45) continue;

        return r;
    }

    return null;
}

test "ramps rise from the road to their lip" {
    const r: Ramp = .{ .fwd = .{ .z = 1 }, .right = .{ .x = -1 }, .length = 10, .rise = 2 };

    try std.testing.expectEqual(@as(f32, 0), r.lift(0, 0));
    try std.testing.expectApproxEqAbs(@as(f32, 2), r.lift(10, 0), 1e-5);
    try std.testing.expect(r.lift(5, 0) < 1);
}
