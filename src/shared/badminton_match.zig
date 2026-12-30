// The room owns rackets, scoring and shuttle physics. Inputs are repeated until
// the next stroke, so neither a lost packet nor a retransmit changes the rally.
const std = @import("std");
const math = @import("math.zig");
const shuttle = @import("badminton.zig");
const Vec3 = math.Vec3;
const Layout = shuttle.placement.Layout;

pub const Phase = enum { serve, rally, point };
pub const Verdict = enum { in, out, net };
pub const tag = 0xb7;
pub const point_wait: f32 = 1.9;

fn readEnum(comptime E: type, r: anytype) E {
    const v = r.u8v();
    if (v < @typeInfo(E).@"enum".field_names.len) return @fromBackingInt(@intCast(v));
    r.ok = false;
    return @fromBackingInt(0);
}

pub const Press = struct {
    seq: u16,
    serial: u16,
    button: shuttle.Button,
    x: i8 = 0,
    z: i8 = 0,
    sight: bool = false,

    pub fn write(p: Press, w: anytype) void {
        w.u16v(p.seq);
        w.u16v(p.serial);
        w.u8v(@as(u8, @backingInt(p.button)) | if (p.sight) @as(u8, 0x80) else 0);
        w.i8v(p.x);
        w.i8v(p.z);
    }

    pub fn read(r: anytype) Press {
        const seq = r.u16v();
        const serial = r.u16v();
        const flags = r.u8v();
        if (flags & 0x7c != 0) r.ok = false;
        return .{ .seq = seq, .serial = serial, .button = @fromBackingInt(@truncate(flags)), .sight = flags & 0x80 != 0, .x = r.i8v(), .z = r.i8v() };
    }
};

// A late joiner can reconstruct the entire trajectory from a single datagram.
pub const Update = struct {
    layout: Layout = .{},
    phase: Phase = .serve,
    serial: u16 = 0,
    server: u8 = 0,
    by: u8 = 0,
    hits: u16 = 0,
    age: f32 = 0,
    from: Vec3 = .{},
    to: Vec3 = .{},
    shot: shuttle.Shot = .drive,
    grade: shuttle.Grade = .good,
    stroke: shuttle.Stroke = .low_forehand,
    verdict: Verdict = .in,

    pub fn write(u: Update, w: anytype) void {
        w.vec(u.layout.court.at);
        w.f32v(u.layout.court.along.x);
        w.f32v(u.layout.court.along.z);
        w.f32v(u.layout.width);
        w.f32v(u.layout.length);
        w.f32v(u.layout.spread);
        w.u8v(@backingInt(u.phase));
        w.u16v(u.serial);
        w.u8v(u.server);
        w.u8v(u.by);
        w.u16v(u.hits);
        w.f32v(u.age);
        w.vec(u.from);
        w.vec(u.to);
        w.u8v(@backingInt(u.shot));
        w.u8v(@backingInt(u.grade));
        w.u8v(@backingInt(u.stroke));
        w.u8v(@backingInt(u.verdict));
    }

    pub fn read(r: anytype) Update {
        var u: Update = .{};
        const l = &u.layout;
        l.court.at = r.vec();
        l.court.along = .{ .x = r.f32v(), .z = r.f32v() };
        l.court.across = math.up.cross(l.court.along);
        l.width = r.f32v();
        l.length = r.f32v();
        l.spread = r.f32v();
        u.phase = readEnum(Phase, r);
        u.serial = r.u16v();
        u.server = r.u8v();
        u.by = r.u8v();
        u.hits = r.u16v();
        u.age = r.f32v();
        u.from = r.vec();
        u.to = r.vec();
        u.shot = readEnum(shuttle.Shot, r);
        u.grade = readEnum(shuttle.Grade, r);
        u.stroke = readEnum(shuttle.Stroke, r);
        u.verdict = readEnum(Verdict, r);
        if (u.server >= 6 or u.by >= 6 or u.age < 0 or u.age > 10 or l.width < 1 or l.width > 5 or
            l.length < 5 or l.length > 8 or l.spread < 0 or l.spread > 3 or
            @abs(l.court.along.length() - 1) > 0.001 or l.court.at.length() > 4096 or
            (u.phase != .serve and (u.from.distance(l.court.at) > 24 or u.to.distance(l.court.at) > 20))) r.ok = false;
        return u;
    }

    pub fn flight(u: Update) shuttle.Flight {
        const c = u.layout.court;
        const path = u.to.sub(u.from);
        const net_far = @abs(c.local(u.from)[1]) * path.flatLength() / @max(0.01, @abs(path.dot(c.along)));
        if (u.verdict == .net) return shuttle.short(u.shot, u.from, c.at.y, u.to, net_far, u.hits);
        return shuttle.send(u.shot, u.from, c.at.y, u.to, net_far, u.hits, u.grade, 0);
    }
};

pub const Player = struct { pos: Vec3 = .{}, bot: bool = false };
const Swing = struct { slot: u8, press: Press, meet: shuttle.Contact, grade: shuttle.Grade };

pub const Match = struct {
    mode: shuttle.Mode,
    state: Update,
    flight: shuttle.Flight = .{},
    pending: ?Swing = null,
    cooldown: [6]f32 = @splat(0),
    rotation: [2]u8 = .{ 0, 1 },
    receiver: ?u8 = null,
    receiver_checked: bool = false,
    interception: ?shuttle.Contact = null,
    random: std.Random.DefaultPrng,

    pub fn init(mode: shuttle.Mode, layout: Layout, seed: u64) Match {
        return .{ .mode = mode, .state = .{ .layout = layout }, .random = std.Random.DefaultPrng.init(seed) };
    }

    pub fn home(m: *const Match, slot: usize) Vec3 {
        const l = m.state.layout;
        const x: f32 = switch (slot / 2) {
            1 => -0.55,
            2 => 0.55,
            else => 0,
        };
        const z: f32 = if (m.mode == .duel) 0.56 else if (slot < 2) 0.7 else 0.42;
        return l.court.spot(x * l.width, z * l.length * (if (slot & 1 == 0) @as(f32, -1) else 1));
    }

    pub fn ahead(m: *const Match, slot: usize) Vec3 {
        return m.state.layout.court.along.scale(if (slot & 1 == 0) 1 else -1);
    }

    pub fn valid(m: *const Match, slot: usize, pos: Vec3) bool {
        const l = m.state.layout;
        const at = l.court.local(pos);
        return l.court.sideOf(pos) == slot & 1 and @abs(at[0]) <= l.width + 1.5 and
            @abs(at[1]) >= 0.35 and @abs(at[1]) <= l.length + 1.7 and @abs(pos.y - l.court.at.y) < l.spread + 2;
    }

    pub fn release(m: *Match, slot: usize) void {
        if (m.pending) |s| {
            if (s.slot == slot) m.pending = null;
        }
        m.cooldown[slot] = 0;
        m.receiver_checked = false;
    }

    pub fn press(m: *Match, slot: u8, pos: Vec3, p: Press) void {
        const u = &m.state;
        if (slot >= m.mode.capacity() or p.serial != u.serial or m.cooldown[slot] > 0 or
            !m.valid(slot, pos) or m.pending != null) return;
        const way = m.ahead(slot);
        const c = u.layout.court;
        switch (u.phase) {
            .serve => {
                if (slot != u.server) return;
                const from = pos.add(way.scale(@min(0.62, @abs(c.local(pos)[1]) - 0.15))).add(way.cross(math.up).scale(0.12));
                m.pending = .{ .slot = slot, .press = p, .grade = .good, .meet = .{ .t = u.age + 0.24, .at = .{ .x = from.x, .y = c.at.y + 0.98, .z = from.z }, .stand = pos, .stroke = .low_forehand, .slide = 0 } };
            },
            .rally => {
                if ((slot & 1) == (u.by & 1) or u.verdict == .net) return;
                m.cooldown[slot] = 0.28;
                // Allow a small late packet window, still requiring the actual
                // shuttle and the player's lunge envelope to meet.
                var ask: shuttle.Asking = .{ .body = pos, .sight = p.sight, .ahead = way, .net = c.at, .from = @max(0, u.age - 0.06), .now = u.age - 0.06, .until = u.age + 0.42, .want = if (p.button == .smash) 2.72 else 0 };
                const meet = shuttle.contact(&m.flight, ask) orelse blk: {
                    if (ask.want == 0) return;
                    ask.want = 0;
                    break :blk shuttle.contact(&m.flight, ask) orelse return;
                };
                m.pending = .{ .slot = slot, .press = p, .grade = shuttle.gradeOf(u.age + 0.1 - meet.t, 1.35), .meet = meet };
            },
            .point => {},
        }
    }

    fn strike(m: *Match, s: Swing) void {
        const u = &m.state;
        const l = u.layout;
        const c = l.court;
        const serve = u.phase == .serve;
        const height = s.meet.at.y - c.at.y;
        const shot = if (serve) shuttle.serveShot(s.press.button) else shuttle.shotFor(s.press.button, height, @abs(c.local(s.meet.at)[1]));
        const way = m.ahead(s.slot);
        const x = std.math.clamp(@as(f32, @floatFromInt(s.press.x)) / 127 * l.width, 0.45 - l.width, l.width - 0.45);
        const steer = @as(f32, @floatFromInt(s.press.z)) / 127;
        const z = std.math.clamp(shuttle.aimDepth(shot, l.length, steer, s.grade, serve), 1.05, l.length - 0.45);
        u.* = .{ .layout = l, .phase = .rally, .serial = u.serial +% 1, .server = u.server, .by = s.slot, .hits = u.hits +| 1, .from = s.meet.at, .to = c.at.add(way.scale(z)).add(c.across.scale(x)), .grade = s.grade, .stroke = s.meet.stroke, .shot = shot, .verdict = if (!serve and shuttle.netted(shot, height, s.grade)) .net else .in };
        m.pending = null;
        m.receiver_checked = false;
        m.flight = u.flight();
    }

    fn bots(m: *Match, players: []Player, dt: f32) void {
        const u = &m.state;
        const rally = u.phase == .rally and u.verdict != .net;
        const landing = if (rally) m.flight.landing() else Vec3{};
        const react = 0.16;
        if (rally and !m.receiver_checked) {
            m.receiver_checked = true;
            m.receiver = null;
            m.interception = null;
            var best: f32 = 100;
            for (players, 0..) |p, i| {
                if ((i & 1) == (u.by & 1)) continue;
                const meet = shuttle.intercept(&m.flight, u.shot, p.pos, m.ahead(i), u.layout.court.at, @max(react, u.age));
                const d = shuttle.receiveCost(meet, p.pos, landing, !p.bot);
                if (d >= best) continue;
                best = d;
                m.receiver = if (p.bot) @intCast(i) else null;
                m.interception = meet;
            }
        }
        for (players, 0..) |*p, i| {
            if (!p.bot) continue;
            const receive = rally and m.receiver == @as(u8, @intCast(i));
            const incoming = (i & 1) != (u.by & 1);
            if (rally and incoming and u.age < react) continue;
            const base = m.home(i);
            var dest = if (rally) shuttle.cover(u.layout.court, base, landing, u.layout.length, incoming) else base;
            if (receive) dest = if (m.interception) |c| c.stand else landing;
            const swinging = if (m.pending) |s| s.slot == i else false;
            if (swinging) dest = m.pending.?.meet.stand;
            dest.y = u.layout.court.at.y;
            const dist = dest.distance(p.pos);
            const speed = if (swinging) shuttle.lunge_speed else shuttle.court_speed;
            p.pos = p.pos.lerp(dest, @min(1, speed * dt / @max(dist, 0.001)));
            if (!receive or m.pending != null or m.cooldown[i] > 0) continue;
            const meet = m.interception orelse continue;
            if (u.age < meet.t - shuttle.swing_s) continue;
            const rng = m.random.random();
            const high = meet.at.y - m.flight.floor > 2;
            const roll = rng.float(f32);
            const button: shuttle.Button = if (high and roll < 0.34) .smash else if (roll < 0.51) .drop else if (roll < 0.75) .clear else .drive;
            m.press(@intCast(i), p.pos, .{ .seq = 0, .serial = u.serial, .button = button, .x = rng.intRangeAtMost(i8, -108, 108) });
            if (m.pending) |*s| {
                if (rng.float(f32) < 0.1) {
                    s.press.button = .drop;
                    s.grade = .late;
                }
            }
        }
    }

    // Returns a side once, on the tick a point is awarded.
    pub fn step(m: *Match, players: []Player, dt: f32) ?u8 {
        const u = &m.state;
        u.age += dt;
        for (&m.cooldown) |*t| t.* = @max(0, t.* - dt);
        m.bots(players, dt);
        if (m.pending) |s| {
            if (u.age >= s.meet.t) {
                m.strike(s);
                return null;
            }
        }
        switch (u.phase) {
            .serve => {
                const p = players[u.server];
                if (u.age > (if (p.bot) @as(f32, 1.4) else 6))
                    m.press(u.server, p.pos, .{ .seq = 0, .serial = u.serial, .button = .clear });
            },
            .rally => {
                if (u.age < m.flight.lasts()) return null;
                const l = u.layout.court.local(m.flight.landing());
                if (u.verdict != .net and (@abs(l[0]) > u.layout.width + 0.08 or @abs(l[1]) > u.layout.length + 0.08))
                    u.verdict = .out;
                const winner = (u.by & 1) ^ @as(u8, @intFromBool(u.verdict != .in));
                if ((u.server & 1) != winner) m.rotation[winner] = (m.rotation[winner] + 2) % m.mode.capacity();
                u.server = m.rotation[winner];
                u.phase = .point;
                u.age = 0;
                return winner;
            },
            .point => if (u.age >= point_wait) {
                u.* = .{ .layout = u.layout, .server = u.server, .serial = u.serial +% 1 };
            },
        }
        return null;
    }
};

test "badminton online validates the server, side and rally, then awards one point" {
    var m = Match.init(.duel, .{}, 17);
    var players = [_]Player{ .{ .pos = m.home(0) }, .{ .pos = m.home(1) } };
    const serve: Press = .{ .seq = 1, .serial = 0, .button = .clear };
    m.press(1, players[1].pos, serve);
    m.press(0, players[1].pos, serve);
    try std.testing.expect(m.pending == null);
    m.press(0, players[0].pos, serve);
    for (0..16) |_| _ = m.step(&players, shuttle.tick);
    try std.testing.expect(m.state.phase == .rally and m.state.hits == 1);
    m.press(1, players[1].pos, serve);
    try std.testing.expect(m.pending == null);
    var points: u8 = 0;
    for (0..225) |_| {
        if (m.step(&players, shuttle.tick)) |winner| {
            points += 1;
            try std.testing.expectEqual(@as(u8, 0), winner);
        }
    }
    try std.testing.expectEqual(@as(u8, 1), points);
}

test "badminton online bots fill both teams and play through service changes" {
    var m = Match.init(.squad, .{}, 571);
    var players: [6]Player = undefined;
    for (&players, 0..) |*p, i| p.* = .{ .bot = true, .pos = m.home(i) };
    var points: u8 = 0;
    var returned = false;
    for (0..3600) |_| {
        if (m.step(&players, shuttle.tick)) |_| points += 1;
        if (m.state.hits > 1) returned = true;
        try std.testing.expect(m.state.server < 6);
    }
    try std.testing.expect(points > 1 and returned);
}

test "badminton online reachable human returns work and the previous hitter cannot hit twice" {
    var m = Match.init(.duel, .{}, 92);
    var players = [_]Player{ .{ .pos = m.home(0) }, .{ .pos = m.home(1) } };
    m.press(0, players[0].pos, .{ .seq = 1, .serial = 0, .button = .clear });
    for (0..16) |_| _ = m.step(&players, shuttle.tick);
    const reply: Press = .{ .seq = 2, .serial = m.state.serial, .button = .drive };
    m.press(0, players[0].pos, reply);
    try std.testing.expect(m.pending == null);
    // Wait until the same contact window the local game uses for a return.
    players[1].pos = m.flight.landing();
    const meet = shuttle.contact(&m.flight, .{
        .body = players[1].pos,
        .ahead = m.ahead(1),
        .net = m.state.layout.court.at,
        .from = 0,
        .now = 0,
    }).?;
    while (m.state.age < meet.t - shuttle.swing_s) _ = m.step(&players, shuttle.tick);
    m.press(1, players[1].pos, reply);
    try std.testing.expect(m.pending != null);
    for (0..28) |_| _ = m.step(&players, shuttle.tick);
    try std.testing.expect(m.state.phase == .rally and m.state.hits == 2 and m.state.by == 1);
    try std.testing.expect(m.state.layout.court.sideOf(m.flight.landing()) == 0);
    m.press(0, players[0].pos, reply);
    try std.testing.expect(m.pending == null);
}

test "badminton receivers move behind deep clears on both sides and recover after contact" {
    const court: shuttle.placement.Court = .{ .at = .{ .x = 20, .y = 4, .z = 55 }, .along = .{ .x = 1 }, .across = .{ .z = -1 } };
    for ([_]u8{ 0, 1 }) |receiver| {
        var m = Match.init(.duel, .{ .court = court, .width = 2.85, .length = 6.7 }, 83);
        var players = [_]Player{ .{ .pos = m.home(0) }, .{ .pos = m.home(1) } };
        const sign: f32 = if (receiver == 0) -1 else 1;
        const p = &players[receiver];
        p.* = .{ .bot = true, .pos = court.spot(0, 1.1 * sign) };
        m.state.phase = .rally;
        m.state.by = receiver ^ 1;
        m.state.from = court.spot(-1, -4 * sign).add(.{ .y = 2.2 });
        m.state.to = court.spot(1.95, 6.25 * sign);
        m.state.shot = .clear;
        m.state.hits = 1;
        m.flight = m.state.flight();
        for (0..180) |_| {
            try std.testing.expect(m.step(&players, shuttle.tick) == null);
            try std.testing.expect(m.valid(receiver, p.pos));
            if (m.state.hits == 2) break;
        }
        try std.testing.expectEqual(@as(u16, 2), m.state.hits);
        try std.testing.expectEqual(receiver, m.state.by);
        const at = court.local(m.state.from);
        const feet = court.local(p.pos);
        try std.testing.expect(feet[1] * sign > 5);
        try std.testing.expect((feet[1] - at[1]) * sign > 0.15);
        try std.testing.expect(m.state.from.y - court.at.y > 1.8);
        for (0..9) |_| _ = m.step(&players, shuttle.tick);
        try std.testing.expect(court.local(p.pos)[1] * sign < feet[1] * sign - 0.4);
    }
}
