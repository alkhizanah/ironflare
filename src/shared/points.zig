const std = @import("std");
const Vec3 = @import("math.zig").Vec3;

pub const Mode = enum(u8) { hill, push };
pub const Phase = enum(u8) { prepare, live, over };

pub const max_points = 3;
pub const height: f32 = 2.6;
pub const crowd_cap: u8 = 3;
pub const kept_steps: f32 = 3;

pub const Rules = struct {
    points: u8,
    prepare_s: f32,
    capture_s: f32,
    decay_s: f32,
    rush_decay_s: f32,
    clock_s: f32,
    bonus_s: f32 = 0,
    hold_s: f32 = 0,
    regroup_s: f32 = 0,
    grace_s: f32 = 0,
    waves: [2]f32,
    down_s: f32 = 3,
};

pub const hill: Rules = .{ .points = 1, .prepare_s = 5, .capture_s = 8, .decay_s = 20, .rush_decay_s = 5, .clock_s = 300, .hold_s = 120, .waves = .{ 4, 8 } };
pub const push: Rules = .{ .points = 3, .prepare_s = 15, .capture_s = 12, .decay_s = 30, .rush_decay_s = 30, .clock_s = 120, .bonus_s = 75, .regroup_s = 8, .grace_s = 3, .waves = .{ 4, 10 } };

pub const Zone = struct {
    at: Vec3,
    radius: f32,

    pub fn holds(z: Zone, pos: Vec3) bool {
        const x = pos.x - z.at.x;
        const y = pos.y - z.at.y;
        const d = pos.z - z.at.z;

        return x * x + d * d <= z.radius * z.radius and @abs(y) <= height;
    }
};

pub const Point = struct {
    owner: ?u8 = null,
    taker: ?u8 = null,
    progress: f32 = 0,
    contested: bool = false,
};

pub const Events = struct {
    opened: bool = false,
    taken: ?u8 = null,
    contested: bool = false,
    overtime: bool = false,
    won: bool = false,
};

pub fn rate(on: u8) f32 {
    var sum: f32 = 0;

    for (0..@min(on, crowd_cap)) |i| sum += 1 / @as(f32, @floatFromInt(i + 1));

    return sum;
}

pub const State = struct {
    mode: Mode = .hill,
    phase: Phase = .prepare,
    attackers: u8 = 0,
    active: u8 = 0,
    points: [max_points]Point = @splat(.{}),
    prepare: f32 = 0,
    clock: f32 = 0,
    regroup: f32 = 0,
    grace: f32 = 0,
    hold: [2]f32 = .{ 0, 0 },
    on: [2]u8 = .{ 0, 0 },
    wave: [2]f32 = .{ 0, 0 },
    fired: [2]bool = .{ false, false },
    overtime: bool = false,
    winner: ?u8 = null,
    haste: f32 = 1,

    pub fn init(mode: Mode, attackers: u8) State {
        var s: State = .{ .mode = mode, .attackers = attackers & 1 };
        const r = s.rules();

        s.prepare = r.prepare_s;
        s.clock = r.clock_s;
        s.grace = r.grace_s;

        for (&s.wave, 0..) |*w, team| w.* = s.waveOf(@intCast(team));

        if (mode == .push) {
            for (&s.points) |*p| p.owner = s.defenders();
        }

        return s;
    }

    pub fn rules(s: *const State) Rules {
        return if (s.mode == .hill) hill else push;
    }

    pub fn defenders(s: *const State) u8 {
        return 1 - s.attackers;
    }

    pub fn point(s: *const State) Point {
        return s.points[@min(s.active, max_points - 1)];
    }

    pub fn open(s: *const State) bool {
        return s.phase == .live and s.regroup <= 0;
    }

    pub fn held(s: *const State, team: u8) bool {
        return s.phase == .prepare and (s.mode == .hill or team == s.attackers);
    }

    pub fn attacking(s: *const State, team: u8) bool {
        return s.point().owner != team;
    }

    pub fn captured(s: *const State) u8 {
        return if (s.mode == .push) @min(s.active, push.points) else 0;
    }

    pub fn waveOf(s: *const State, team: u8) f32 {
        const waves = s.rules().waves;

        return if (s.point().owner == team) waves[1] else waves[0];
    }

    pub fn wait(s: *const State, team: u8) f32 {
        const need = s.rules().down_s;
        var due = s.wave[team & 1];

        while (due < need) due += s.waveOf(team & 1);

        return due;
    }

    pub fn score(s: *const State) [2]u16 {
        if (s.mode == .hill) return .{ @intFromFloat(s.hold[0]), @intFromFloat(s.hold[1]) };

        var out: [2]u16 = .{ 0, 0 };

        out[s.attackers] = s.captured();
        out[s.defenders()] = push.points - s.captured();

        return out;
    }

    pub fn goal(s: *const State) u16 {
        return if (s.mode == .hill) @intFromFloat(hill.hold_s) else push.points;
    }

    pub fn step(s: *State, dt: f32, on: [2]u8) Events {
        var ev: Events = .{};

        s.on = on;
        s.beat(dt);

        switch (s.phase) {
            .over => return ev,
            .prepare => {
                s.prepare -= dt;

                if (s.prepare > 0) return ev;

                s.prepare = 0;
                s.phase = .live;
                ev.opened = true;

                return ev;
            },
            .live => {},
        }

        if (s.regroup > 0) {
            s.regroup -= dt;
            s.on = .{ 0, 0 };

            if (s.regroup <= 0) ev.opened = true;

            return ev;
        }

        const p = &s.points[s.active];
        const fought = on[0] > 0 and on[1] > 0;

        ev.contested = fought and !p.contested;
        p.contested = fought;

        if (!fought) ev.taken = s.claim(p, on, dt);

        s.clock = @max(0, s.clock - dt);

        const was = s.overtime;

        if (s.mode == .hill) s.keepHill(p, on, dt) else s.keepPush(p, on, dt, ev.taken != null);

        ev.overtime = s.overtime and !was;
        ev.won = s.phase == .over;

        return ev;
    }

    fn beat(s: *State, dt: f32) void {
        for (&s.wave, &s.fired, 0..) |*w, *f, team| {
            w.* -= dt;
            f.* = w.* <= 0;

            if (f.*) w.* += s.waveOf(@intCast(team));
        }
    }

    fn claim(s: *State, p: *Point, on: [2]u8, dt: f32) ?u8 {
        const r = s.rules();

        if (on[0] == 0 and on[1] == 0) {
            s.lose(p, dt / if (s.overtime) r.rush_decay_s else r.decay_s);

            return null;
        }

        const side: u8 = if (on[0] > 0) 0 else 1;
        const gain = rate(on[side]) * dt / r.capture_s;

        if (p.owner == side or (s.mode == .push and side != s.attackers)) {
            s.lose(p, gain);

            return null;
        }

        if (p.taker != side and p.progress > 0) {
            s.lose(p, gain);

            return null;
        }

        p.taker = side;
        p.progress += gain * s.haste;

        if (p.progress < 1) return null;

        p.* = .{ .owner = side };

        return side;
    }

    fn lose(s: *const State, p: *Point, amount: f32) void {
        const kept = if (s.mode == .push) @floor(p.progress * kept_steps + 1e-4) / kept_steps else 0;

        p.progress = @max(kept, p.progress - amount);

        if (p.progress <= 0) p.taker = null;
    }

    fn keepHill(s: *State, p: *const Point, on: [2]u8, dt: f32) void {
        if (p.owner) |team| {
            const threatened = on[1 - team] > 0 or p.progress > 0;
            const next = s.hold[team] + dt;

            if (next < hill.hold_s) {
                s.hold[team] = next;
                s.overtime = false;
            } else if (threatened) {
                s.hold[team] = hill.hold_s - 0.01;
                s.overtime = true;
            } else {
                s.hold[team] = hill.hold_s;

                return s.finish(team);
            }
        }

        if (s.clock > 0) return;

        const lead: ?u8 = if (s.hold[0] > s.hold[1]) 0 else if (s.hold[1] > s.hold[0]) 1 else null;
        const team = lead orelse {
            s.overtime = true;

            return;
        };

        if (on[1 - team] == 0 and (p.owner == team or p.progress <= 0)) return s.finish(team);

        s.overtime = true;
    }

    fn keepPush(s: *State, p: *const Point, on: [2]u8, dt: f32, taken: bool) void {
        _ = p;

        if (taken) {
            s.active += 1;
            s.overtime = false;
            s.grace = push.grace_s;

            if (s.active >= push.points) return s.finish(s.attackers);

            s.clock += push.bonus_s;
            s.regroup = push.regroup_s;

            for (&s.wave) |*w| w.* = push.down_s;

            return;
        }

        if (s.clock > 0) return;

        s.overtime = s.overtime or on[s.attackers] > 0;
        s.grace = if (on[s.attackers] > 0) push.grace_s else s.grace - dt;

        if (!s.overtime or s.grace <= 0) s.finish(s.defenders());
    }

    fn finish(s: *State, team: u8) void {
        s.phase = .over;
        s.winner = team;
        s.overtime = false;
    }
};

pub fn between(was: State, now: State) Events {
    if (was.phase == .over and now.phase != .over) return .{};

    var ev: Events = .{ .won = now.phase == .over and was.phase != .over };

    for (was.points, now.points) |a, b| {
        if (a.owner != b.owner) ev.taken = b.owner;
    }

    ev.opened = now.open() and !was.open() and !ev.won;
    ev.overtime = now.overtime and !was.overtime;
    ev.contested = now.point().contested and !was.point().contested;

    return ev;
}

pub const wire_len = 14;

fn sideByte(side: ?u8) u8 {
    return if (side) |s| (s & 1) + 1 else 0;
}

fn byteSide(b: u8) ?u8 {
    return if (b == 1 or b == 2) b - 1 else null;
}

fn tenths(comptime T: type, v: f32) T {
    return @intFromFloat(std.math.clamp(@ceil(v * 10), 0, std.math.maxInt(T)));
}

fn whole(v: anytype) f32 {
    return @as(f32, @floatFromInt(v)) / 10;
}

pub fn write(s: *const State, w: anytype) void {
    const p = s.point();

    w.u8v(@backingInt(s.mode) | @backingInt(s.phase) << 1 | s.attackers << 3 | @as(u8, @intFromBool(s.overtime)) << 4 | @as(u8, @intFromBool(p.contested)) << 5 | sideByte(s.winner) << 6);
    w.u8v(s.active | sideByte(p.taker) << 2 | sideByte(p.owner) << 4);
    w.u8v(@min(s.on[0], 15) | @as(u8, @min(s.on[1], 15)) << 4);
    w.u8v(@intFromFloat(@round(std.math.clamp(p.progress, 0, 1) * 255)));
    w.u8v(tenths(u8, s.prepare));
    w.u8v(tenths(u8, s.regroup));
    w.u16v(tenths(u16, s.clock));

    for (s.hold) |v| w.u16v(@intFromFloat(std.math.clamp(@floor(v * 10), 0, 65535)));
    for (s.wave) |v| w.u8v(tenths(u8, v));
}

pub fn read(r: anytype) State {
    const a = r.u8v();
    const b = r.u8v();
    const on = r.u8v();
    var s = State.init(if (a & 1 == 0) .hill else .push, a >> 3 & 1);

    s.phase = switch (a >> 1 & 3) {
        0 => .prepare,
        1 => .live,
        else => .over,
    };
    s.overtime = a & 0x10 != 0;
    s.winner = byteSide(a >> 6);
    s.active = @min(b & 3, s.rules().points);
    s.on = .{ on & 15, on >> 4 };

    if (s.mode == .push) {
        for (s.points[0..s.active]) |*p| p.owner = s.attackers;
    }

    const p = &s.points[@min(s.active, max_points - 1)];

    p.* = .{ .owner = byteSide(b >> 4 & 3), .taker = byteSide(b >> 2 & 3), .contested = a & 0x20 != 0 };
    p.progress = @as(f32, @floatFromInt(r.u8v())) / 255;
    s.prepare = whole(r.u8v());
    s.regroup = whole(r.u8v());
    s.clock = whole(r.u16v());

    for (&s.hold) |*v| v.* = whole(r.u16v());
    for (&s.wave) |*v| v.* = whole(r.u8v());

    return s;
}

const dt_test: f32 = 1.0 / 60.0;

fn run(s: *State, seconds: f32, on: [2]u8) Events {
    var all: Events = .{};
    var t: f32 = 0;

    while (t < seconds) : (t += dt_test) {
        const ev = s.step(dt_test, on);

        all.opened = all.opened or ev.opened;
        all.contested = all.contested or ev.contested;
        all.overtime = all.overtime or ev.overtime;
        all.won = all.won or ev.won;

        if (ev.taken) |team| all.taken = team;
    }

    return all;
}

fn started(mode: Mode) State {
    var s = State.init(mode, 0);

    _ = run(&s, s.rules().prepare_s + 0.1, .{ 0, 0 });

    return s;
}

test "points events survive the trip as changes between two states" {
    for ([_]Mode{ .hill, .push }) |mode| {
        var s = State.init(mode, 0);
        var heard: Events = .{};
        var t: f32 = 0;

        while (s.phase != .over and t < 900) : (t += 2 * dt_test) {
            const was = s;
            const on: [2]u8 = if (@mod(t, 9) < 3) .{ 1, 1 } else .{ 2, 0 };
            const a = s.step(dt_test, on);
            const b = s.step(dt_test, on);
            const ev = between(was, s);

            try std.testing.expectEqual(a.taken orelse b.taken, ev.taken);
            try std.testing.expectEqual(a.opened or b.opened, ev.opened);
            try std.testing.expectEqual(a.contested or b.contested, ev.contested);
            try std.testing.expectEqual(a.overtime or b.overtime, ev.overtime);
            try std.testing.expectEqual(a.won or b.won, ev.won);

            heard.opened = heard.opened or ev.opened;
            heard.contested = heard.contested or ev.contested;
            heard.won = heard.won or ev.won;

            if (ev.taken) |side| heard.taken = side;
        }

        try std.testing.expect(heard.opened and heard.contested and heard.won);
        try std.testing.expectEqual(@as(?u8, 0), heard.taken);
        try std.testing.expectEqual(@as(?u8, 0), s.winner);
    }
}

test "points open after the preparation, and only the right team is held" {
    var s = State.init(.push, 1);

    try std.testing.expect(s.held(1) and !s.held(0));
    try std.testing.expect(!run(&s, 14.5, .{ 1, 5 }).opened);
    try std.testing.expectEqual(@as(f32, 0), s.points[0].progress);
    try std.testing.expect(run(&s, 1, .{ 0, 0 }).opened);
    try std.testing.expect(!s.held(1));

    const h = State.init(.hill, 0);

    try std.testing.expect(h.held(0) and h.held(1));
}

test "points fill faster with more people, up to three" {
    try std.testing.expectApproxEqAbs(@as(f32, 1), rate(1), 0.001);
    try std.testing.expectApproxEqAbs(@as(f32, 1.5), rate(2), 0.001);
    try std.testing.expectApproxEqAbs(rate(3), rate(5), 0.001);

    var one = started(.hill);
    var two = started(.hill);

    try std.testing.expectEqual(@as(?u8, null), run(&one, 7.8, .{ 1, 0 }).taken);
    try std.testing.expectEqual(@as(?u8, 0), run(&one, 0.4, .{ 1, 0 }).taken);
    try std.testing.expectEqual(@as(?u8, 0), run(&two, 5.5, .{ 2, 0 }).taken);
}

test "points freeze while both teams stand on them" {
    var s = started(.hill);

    _ = run(&s, 4, .{ 1, 0 });

    const was = s.point().progress;

    try std.testing.expect(run(&s, 5, .{ 3, 1 }).contested);
    try std.testing.expectEqual(was, s.point().progress);
    try std.testing.expect(s.point().contested);
}

test "points on the hill drain when left alone and must be undone by the other team first" {
    var s = started(.hill);

    _ = run(&s, 4, .{ 1, 0 });
    _ = run(&s, 5, .{ 0, 0 });

    try std.testing.expectApproxEqAbs(@as(f32, 0.25), s.point().progress, 0.01);
    try std.testing.expectEqual(@as(?u8, 0), s.point().taker);

    _ = run(&s, 1, .{ 0, 1 });

    try std.testing.expectEqual(@as(?u8, 0), s.point().taker);

    _ = run(&s, 3, .{ 0, 1 });

    try std.testing.expectEqual(@as(?u8, 1), s.point().taker);
}

test "points keep every finished third in the attack mode" {
    var s = started(.push);

    _ = run(&s, 14 * 0.5, .{ 1, 0 });
    _ = run(&s, 60, .{ 0, 2 });

    try std.testing.expectApproxEqAbs(@as(f32, 1.0 / 3.0), s.point().progress, 0.02);
}

test "points on the hill pay only their owner and the longest hold wins" {
    var s = started(.hill);

    _ = run(&s, 6, .{ 2, 0 });
    try std.testing.expectEqual(@as(?u8, 0), s.point().owner);

    _ = run(&s, 30, .{ 1, 1 });
    try std.testing.expect(s.hold[0] > 29 and s.hold[1] == 0);

    const end = run(&s, hill.hold_s - 28, .{ 1, 0 });

    try std.testing.expect(end.won and !end.overtime);
    try std.testing.expectEqual(@as(?u8, 0), s.winner);
    try std.testing.expectEqual([2]u16{ @intFromFloat(hill.hold_s), 0 }, s.score());
}

test "points on the hill go to overtime while the other team fights for them" {
    var s = started(.hill);

    _ = run(&s, 6, .{ 2, 0 });

    try std.testing.expect(run(&s, hill.hold_s + 10, .{ 1, 1 }).overtime);
    try std.testing.expectEqual(@as(?u8, null), s.winner);

    try std.testing.expectEqual(@as(?u8, 1), run(&s, 9, .{ 0, 1 }).taken);
    try std.testing.expect(s.hold[0] < hill.hold_s);

    try std.testing.expect(run(&s, hill.hold_s + 10, .{ 0, 0 }).won);
    try std.testing.expectEqual(@as(?u8, 1), s.winner);
}

test "points on the hill are decided by the longer hold when the clock runs out" {
    var s = started(.hill);

    _ = run(&s, 6, .{ 2, 0 });
    _ = run(&s, 20, .{ 1, 0 });
    _ = run(&s, 6, .{ 0, 3 });
    s.clock = 0.5;

    try std.testing.expect(run(&s, 12, .{ 0, 0 }).won);
    try std.testing.expectEqual(@as(?u8, 0), s.winner);
}

test "points taken by the attackers add time, move on and never come back" {
    var s = started(.push);
    const before = s.clock;
    const ev = run(&s, 8, .{ 3, 0 });

    try std.testing.expectEqual(@as(?u8, 0), ev.taken);
    try std.testing.expectEqual(@as(u8, 1), s.active);
    try std.testing.expect(s.clock > before + push.bonus_s - 9);
    try std.testing.expect(!s.open());

    _ = run(&s, 60, .{ 0, 5 });

    try std.testing.expectEqual(@as(?u8, 0), s.points[0].owner);
    try std.testing.expectEqual([2]u16{ 1, 2 }, s.score());

    _ = run(&s, 9, .{ 3, 0 });
    _ = run(&s, 9, .{ 0, 0 });

    try std.testing.expect(run(&s, 9, .{ 3, 0 }).won);
    try std.testing.expectEqual(@as(?u8, 0), s.winner);
    try std.testing.expectEqual([2]u16{ 3, 0 }, s.score());
}

test "points hold for the defenders when time is up, unless an attacker is still on them" {
    var s = started(.push);

    try std.testing.expect(run(&s, 121, .{ 0, 1 }).won);
    try std.testing.expectEqual(@as(?u8, 1), s.winner);

    var late = started(.push);

    try std.testing.expect(run(&late, 130, .{ 1, 1 }).overtime);
    try std.testing.expectEqual(@as(?u8, null), late.winner);

    _ = run(&late, 2, .{ 0, 1 });
    try std.testing.expectEqual(@as(?u8, null), late.winner);

    _ = run(&late, 1.5, .{ 0, 1 });
    try std.testing.expectEqual(@as(?u8, 1), late.winner);
}

test "points send people back in waves, slower for the team that holds" {
    var s = started(.push);
    const quick = s.wait(0);
    const slow = s.wait(1);

    try std.testing.expect(quick >= push.down_s and quick <= push.down_s + push.waves[0]);
    try std.testing.expect(slow >= push.down_s and slow <= push.down_s + push.waves[1]);

    var fired: [2]u32 = .{ 0, 0 };

    for (0..60 * 60) |_| {
        _ = s.step(dt_test, .{ 0, 1 });

        for (0..2) |team| fired[team] += @intFromBool(s.fired[team]);
    }

    try std.testing.expect(fired[0] > fired[1]);
}

test "points only count people on the ground of the zone" {
    const z: Zone = .{ .at = .{ .x = 3, .y = 1, .z = -2 }, .radius = 6 };

    try std.testing.expect(z.holds(.{ .x = 8, .y = 1, .z = -2 }));
    try std.testing.expect(!z.holds(.{ .x = 9.5, .y = 1, .z = -2 }));
    try std.testing.expect(!z.holds(.{ .x = 3, .y = 5, .z = -2 }));
}
