const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const nav = @import("nav.zig");
const movement = @import("movement.zig");
const botmind = @import("botmind.zig");
const points = @import("points.zig");

const Vec3 = math.Vec3;
const Mind = botmind.Mind;

pub const lanes = 5;

const inner_count = 7;
const post_count = 3;
const settle_s: f32 = 7;
const arrive: f32 = 0.7;
const near_home: f32 = 16;
const rush_in: f32 = 24;

pub const Plan = struct {
    zone: points.Zone = .{ .at = .{}, .radius = 1 },
    inner: [inner_count]Vec3 = @splat(.{}),
    posts: [2][post_count]Vec3 = @splat(@splat(.{})),
    flanks: [2][2]Vec3 = @splat(@splat(.{})),
    outlook: [2]f32 = .{ 0, 0 },

    pub fn make(pieces: []const map.Piece, zone: points.Zone, homes: [2]Vec3) Plan {
        var p: Plan = .{ .zone = zone };

        for (&p.inner, 0..) |*spot, i| {
            const reach: f32 = if (i == inner_count - 1) 0 else zone.radius * 0.62;

            spot.* = nearest(zone.at, @as(f32, @floatFromInt(i)) * std.math.tau / (inner_count - 1) + 0.4, reach, 2.5, zone);
        }

        for (0..2) |team| {
            const theirs = bearing(zone.at, homes[1 - team]);
            const ours = bearing(zone.at, homes[team]);

            p.outlook[team] = theirs;

            for (&p.posts[team], [post_count]f32{ 0, 0.95, -0.95 }) |*spot, turn| spot.* = guardPost(pieces, zone, theirs + turn);
            for (&p.flanks[team], [2]f32{ 1.15, -1.15 }) |*spot, turn| spot.* = nearest(zone.at, ours + turn, zone.radius + 11, 6, null);
        }

        return p;
    }

    pub fn lane(p: *const Plan, i: u8) Vec3 {
        return if (i == 0) p.zone.at else p.flanks[(i - 1) / 2][(i - 1) % 2];
    }
};

pub const pack: u8 = 2;
pub const patience_s: f32 = 9;

pub const Muster = struct {
    go: [2]bool = .{ true, true },
    waited: [2]f32 = .{ 0, 0 },

    pub fn update(m: *Muster, home: [2]u8, dt: f32) void {
        for (&m.go, &m.waited, home) |*go, *waited, n| {
            if (n == 0) {
                go.* = false;
                waited.* = 0;

                continue;
            }

            waited.* += dt;

            if (n >= pack or waited.* > patience_s) go.* = true;
        }
    }
};

pub const Duty = struct {
    spot: Vec3,
    lane: ?u8 = null,
    urgent: bool = false,
    stay: bool = false,
};

fn bearing(from: Vec3, to: Vec3) f32 {
    return std.math.atan2(to.x - from.x, to.z - from.z);
}

fn nearest(centre: Vec3, turn: f32, reach: f32, search: f32, within: ?points.Zone) Vec3 {
    const want = centre.add(math.flatDir(turn).scale(reach));
    var ring: f32 = 0;

    while (ring <= search) : (ring += 1) {
        const tries: usize = if (ring == 0) 1 else 8;

        for (0..tries) |k| {
            const off = math.flatDir(@as(f32, @floatFromInt(k)) * std.math.tau / 8).scale(ring);
            const at = nav.floorAt(want.x + off.x, want.z + off.z) orelse continue;

            if (@abs(at.y - centre.y) > points.height) continue;

            if (within) |z| if (!z.holds(at)) continue;

            return at;
        }
    }

    return centre;
}

fn guardPost(pieces: []const map.Piece, zone: points.Zone, turn: f32) Vec3 {
    const eye: Vec3 = .{ .y = movement.eye_height };

    for ([_]f32{ 6, 4, 2, 0 }) |out| {
        const at = nearest(zone.at, turn, zone.radius + out, 2, null);
        const line = zone.at.sub(at);
        const len = line.length();

        if (len < 1) continue;

        if (movement.raycast(pieces, at.add(eye), line.scale(1 / len), len - 0.4) == null) return at;
    }

    return nearest(zone.at, turn, zone.radius * 0.8, 3, zone);
}

pub fn duty(s: *const points.State, p: *const Plan, team: u8, rank: u8, pos: Vec3, waiting: bool, time: f32) Duty {
    if (s.held(team) or (waiting and s.attacking(team))) return .{ .spot = pos, .stay = true };

    const foe = 1 - team;
    const moved: usize = @intFromFloat(@mod(time / settle_s + @as(f32, @floatFromInt(rank)) * 0.37, inner_count * 4));
    const inside = p.inner[(@as(usize, rank) * 3 + team + moved) % inner_count];
    const off = pos.sub(p.zone.at).flatLength();
    const now = s.point();

    if (s.attacking(team)) {
        if (rank >= 3) {
            const way = p.flanks[team][(rank - 3) % 2];
            const left = way.sub(p.zone.at).flatLength();

            if (off > left + 1 and pos.sub(way).flatLength() > 4) return .{ .spot = way, .lane = 1 + team * 2 + (rank - 3) % 2 };
        }

        return .{ .spot = inside, .lane = 0, .urgent = true };
    }

    const alarm = s.on[foe] > 0 or now.progress > 0.01;

    if (alarm) return .{ .spot = inside, .lane = 0, .urgent = true };
    if (rank < 2) return .{ .spot = inside, .lane = 0 };

    return .{ .spot = p.posts[team][(rank - 2 + moved / 2) % post_count], .lane = 0 };
}

pub fn direct(m: *Mind, d: Duty, p: *const Plan, team: u8, pos: Vec3) void {
    const near_zone = near_home + p.zone.radius;

    if (m.mode == .hunt or m.mode == .fight) {
        const known = m.known[m.foe].pos;
        const wanted = known.sub(p.zone.at).flatLength() < near_zone or known.sub(pos).flatLength() < 12;

        if (m.mode == .hunt and (!wanted or d.urgent) and m.mode_t > 1.2) {
            m.known[m.foe].searched = true;
            m.foe = botmind.none;
            m.mode = .roam;
            m.tactic = .duel;
        }
    }

    if (m.mode == .fall_back and d.urgent and m.mode_t > 2.5) {
        m.mode = .roam;
        m.brave = 4;
    }

    if (m.mode != .roam) return;

    m.goal = d.spot;
    m.roam_t = 1;
    m.roam_slot = botmind.none;
    m.escort_slot = botmind.none;
    m.hub = botmind.none;
    _ = team;
}

pub fn direction(d: Duty, p: *const Plan, pos: Vec3) ?u8 {
    const lane = d.lane orelse return null;
    const goal = p.lane(lane);
    const near: f32 = if (lane == 0) p.zone.radius + 7 else 3;

    if (goal.sub(pos).flatLength() < near and nav.free(pos, flat(d.spot.sub(pos)), @min(6, d.spot.sub(pos).flatLength()))) return null;

    return lane;
}

pub fn arrived(d: Duty, pos: Vec3) bool {
    return d.stay or d.spot.sub(pos).flatLength() < arrive;
}

pub fn watch(m: *Mind, p: *const Plan, team: u8, yaw: *f32, time: f32, dt: f32) void {
    const sweep = @sin(time * 0.55 + m.persona.patience * 9) * 0.8;

    m.turnTo(yaw, math.flatDir(p.outlook[team] + sweep), dt, 2.2);
}

pub fn press(m: *Mind, d: Duty, p: *const Plan, pos: Vec3, route: ?Vec3, given: movement.Input) movement.Input {
    if (d.stay) return .{ .yaw = given.yaw };

    if (m.mode == .roam or m.mode == .fall_back) return given;

    const ahead = math.flatDir(given.yaw);
    const right = ahead.cross(math.up);
    const wish = ahead.scale(given.forward).add(right.scale(given.right));
    const off = pos.sub(p.zone.at);
    const far = off.flatLength();
    var way = wish;

    if (d.urgent and far < p.zone.radius) {
        const out = flat(off);
        const leaving = wish.dot(out);

        if (far > p.zone.radius - 1.6 and leaving > -0.2) way = wish.sub(out.scale(leaving + 0.55));
    } else if (d.urgent) {
        const to = flat(route orelse d.spot.sub(pos));
        const weight: f32 = if (far < rush_in or m.mode_t > 2.5) 0.9 else 0.4;

        way = wish.scale(1 - weight * 0.6).add(to.scale(weight));
    } else {
        const back = d.spot.sub(pos);

        if (back.flatLength() > 7) way = wish.scale(0.5).add(flat(route orelse back).scale(0.7));
    }

    const len = way.flatLength();

    if (len > 1) way = way.scale(1 / len);
    if (len > 0.1 and !nav.free(pos, flat(way), 1.2)) return given;

    var out = given;

    out.forward = std.math.clamp(way.dot(ahead), -1, 1);
    out.right = std.math.clamp(way.dot(right), -1, 1);

    return out;
}

fn flat(v: Vec3) Vec3 {
    const len = v.flatLength();

    return if (len > 0.001) .{ .x = v.x / len, .z = v.z / len } else .{};
}

test "points bots attack from three sides and guard what they own" {
    var p: Plan = .{ .zone = .{ .at = .{}, .radius = 6 } };

    p.flanks[0] = .{ .{ .x = 17 }, .{ .x = -17 } };

    var s = points.State.init(.push, 0);
    const from: Vec3 = .{ .z = 50 };

    try std.testing.expect(duty(&s, &p, 0, 0, from, false, 0).stay);
    try std.testing.expect(!duty(&s, &p, 1, 0, from, false, 0).stay);

    s.phase = .live;

    try std.testing.expectEqual(@as(?u8, 0), duty(&s, &p, 0, 0, from, false, 0).lane);
    try std.testing.expectEqual(@as(?u8, 1), duty(&s, &p, 0, 3, from, false, 0).lane);
    try std.testing.expectEqual(@as(?u8, 2), duty(&s, &p, 0, 4, from, false, 0).lane);
    try std.testing.expect(duty(&s, &p, 0, 4, .{ .x = -5 }, false, 0).urgent);
    try std.testing.expect(!duty(&s, &p, 1, 1, from, false, 0).urgent);

    try std.testing.expect(duty(&s, &p, 0, 0, from, true, 0).stay);
    try std.testing.expect(!duty(&s, &p, 1, 0, from, true, 0).stay);

    s.on = .{ 1, 0 };

    try std.testing.expect(duty(&s, &p, 1, 4, from, false, 0).urgent);
}

test "a respawned squad waits for company but not for ever" {
    var m: Muster = .{};

    m.update(.{ 0, 1 }, 0.1);

    try std.testing.expect(!m.go[0] and m.go[1]);

    m.update(.{ 1, 0 }, 0.1);

    try std.testing.expect(!m.go[0] and !m.go[1]);

    m.update(.{ pack, 1 }, 0.1);

    try std.testing.expect(m.go[0] and !m.go[1]);

    for (0..100) |_| m.update(.{ 0, 1 }, 0.1);

    try std.testing.expect(m.go[1]);
}
