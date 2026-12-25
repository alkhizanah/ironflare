const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const nav = @import("nav.zig");
const net = @import("net.zig");
const team = @import("team.zig");
const movement = @import("movement.zig");
const botmind = @import("botmind.zig");
const rules = @import("points.zig");
const places = @import("pointplaces.zig");
const crew = @import("pointsbot.zig");

const Vec3 = math.Vec3;

pub const Duty = crew.Duty;
pub const lanes = crew.lanes;
pub const layouts = (rules.max_points + 1) * 2;

const guard_s: f32 = 2;
const home_reach: f32 = 11;

pub const Match = struct {
    mode: rules.Mode = .hill,
    state: rules.State = .{},
    zone: rules.Zone = .{ .at = .{}, .radius = 1 },
    stage: u32 = 0,
    clock: f32 = 0,
    homes: [2]Vec3 = @splat(.{}),
    sits: [2][places.squad]Vec3 = @splat(@splat(.{})),
    turn: [2]u8 = .{ 0, 0 },
    plan: crew.Plan = .{},
    planned: bool = false,
    born: [net.max_slots]f32 = @splat(-guard_s),
    muster: crew.Muster = .{},

    pub fn start(m: *Match, mode: rules.Mode, attackers: u8) void {
        m.* = .{ .mode = mode, .state = rules.State.init(mode, attackers), .stage = m.stage };
        m.settle();
    }

    pub fn settle(m: *Match) void {
        const at = m.state.active;

        m.zone = places.zone(m.mode, at);
        m.homes[m.state.attackers] = places.home(m.mode, at, .attack);
        m.homes[m.state.defenders()] = places.home(m.mode, at, .defend);

        for (&m.sits, m.homes) |*s, h| s.* = places.seats(h);

        m.planned = false;
        m.stage +%= 1;
    }

    pub fn ready(m: *Match, pieces: []const map.Piece) void {
        if (m.planned or !nav.ready()) return;

        m.plan = crew.Plan.make(pieces, m.zone, m.homes);
        m.planned = true;
    }

    pub fn step(m: *Match, dt: f32, on: [2]u8, home: [2]u8) rules.Events {
        m.clock += dt;

        const ev = m.state.step(dt, on);

        m.muster.update(home, dt);

        if (ev.taken != null and m.mode == .push and m.state.phase == .live) m.settle();

        return ev;
    }

    pub fn layout(m: *const Match) u32 {
        const spot: u32 = if (m.mode == .hill) rules.max_points else m.state.active;

        return spot * 2 + m.state.attackers;
    }

    pub fn seat(m: *Match, side: u8) Vec3 {
        const i = m.turn[side & 1];

        m.turn[side & 1] = (i + 1) % places.squad;

        return m.sits[side & 1][i];
    }

    pub fn facing(m: *const Match, from: Vec3) f32 {
        return std.math.atan2(m.zone.at.x - from.x, m.zone.at.z - from.z);
    }

    pub fn spawned(m: *Match, slot: usize) void {
        if (slot < m.born.len) m.born[slot] = m.clock;
    }

    pub fn safe(m: *const Match, slot: usize) bool {
        if (m.state.phase == .prepare) return true;

        return slot < m.born.len and m.clock - m.born[slot] < guard_s;
    }

    pub fn back(m: *const Match, slot: usize, down: f32) bool {
        return m.state.fired[team.of(@intCast(slot))] and down >= m.state.rules().down_s - 0.05;
    }

    pub fn nearHome(m: *const Match, slot: usize, pos: Vec3) bool {
        return m.away(slot, pos) < home_reach;
    }

    pub fn away(m: *const Match, slot: usize, pos: Vec3) f32 {
        return pos.sub(m.homes[team.of(@intCast(slot))]).flatLength();
    }

    pub fn strays(m: *const Match, slot: usize, pos: Vec3, slack: f32) bool {
        return m.state.held(team.of(@intCast(slot))) and m.away(slot, pos) > places.pen + slack;
    }

    pub fn order(m: *const Match, mind: *botmind.Mind, slot: usize, rank: u8, pos: Vec3) Duty {
        if (!m.planned) return .{ .spot = pos, .stay = true };

        const side = team.of(@intCast(slot));
        const d = crew.duty(&m.state, &m.plan, side, rank, pos, !m.muster.go[side] and m.nearHome(slot, pos), m.clock);

        crew.direct(mind, d, &m.plan, side, pos);

        return d;
    }

    pub fn field(m: *const Match, pool: anytype, base: u32, d: Duty, pos: Vec3, tick: u64) ?*nav.Field {
        if (!m.planned) return null;

        const lane = crew.direction(d, &m.plan, pos) orelse return null;

        return pool.get(base *% lanes +% lane, nav.goalFor(m.plan.lane(lane)), tick);
    }

    pub fn steer(m: *const Match, mind: *botmind.Mind, d: Duty, slot: usize, pos: Vec3, yaw: *f32, route: ?Vec3, given: movement.Input, dt: f32) movement.Input {
        if (!m.planned) return .{ .yaw = yaw.* };

        if (resting(mind, d, pos)) {
            crew.watch(mind, &m.plan, team.of(@intCast(slot)), yaw, m.clock, dt);

            return .{ .yaw = yaw.* };
        }

        var in = given;

        in.yaw = yaw.*;

        return crew.press(mind, d, &m.plan, pos, route, in);
    }
};

pub fn rankOf(slot: usize) u8 {
    return @intCast(slot / 2 % places.squad);
}

pub fn resting(mind: *const botmind.Mind, d: Duty, pos: Vec3) bool {
    return mind.mode == .roam and crew.arrived(d, pos);
}

test "points spawns are safe while preparing and for two seconds after a spawn" {
    var m: Match = .{ .mode = .push, .state = rules.State.init(.push, 1) };

    try std.testing.expect(m.safe(3));

    m.state.phase = .live;
    m.clock = 10;
    m.born = @splat(9);

    try std.testing.expect(m.safe(3));

    m.clock = 12;

    try std.testing.expect(!m.safe(3));
}

test "points path keys never mix two layouts" {
    var seen: [layouts]bool = @splat(false);

    for ([_]rules.Mode{ .hill, .push }) |mode| {
        for (0..2) |attackers| {
            var m: Match = .{ .mode = mode, .state = rules.State.init(mode, @intCast(attackers)) };
            const stages: usize = if (mode == .hill) 1 else rules.max_points;

            for (0..stages) |i| {
                m.state.active = @intCast(i);

                try std.testing.expect(!seen[m.layout()]);

                seen[m.layout()] = true;
            }
        }
    }
}
