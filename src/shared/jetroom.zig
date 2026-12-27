const std = @import("std");
const net = @import("net.zig");
const jf = @import("jetfight.zig");
const guided = @import("guided.zig");
const Vec3 = @import("math.zig").Vec3;

pub const sizes = [_]u8{ 1, 2, 3, 4, 6, 8 };
pub const goals = [_]u16{ 5, 10, 15, 20, 30 };
pub const results_s = 12;
pub const send_every = 3;
pub const Names = [jf.seats][net.name_len]u8;
const window = 6;
// The ring size divides the 16-bit sequence space, including a wrap at zero.
const ring = 8;
const lane_size = jf.missile_cap / 3;

// Airspace uses the authenticated creation byte in the same way as a race.
pub fn rules(s: jf.Setup) u8 {
    const size = std.mem.indexOfScalar(u8, &sizes, s.per_side) orelse 3;
    const goal = std.mem.indexOfScalar(u16, &goals, s.goal) orelse 3;
    return @intCast((size * goals.len + goal) * 3 + @as(usize, @backingInt(s.level)));
}

pub fn setup(raw: u8) jf.Setup {
    if (raw >= sizes.len * goals.len * 3) return .{};
    return .{ .per_side = sizes[raw / 3 / goals.len], .goal = goals[raw / 3 % goals.len], .level = @fromBackingInt(@intCast(raw % 3)) };
}

fn axis(v: f32) i8 {
    return @intFromFloat(@round(std.math.clamp(v, -1, 1) * 127));
}

fn unaxis(v: i8) f32 {
    return @as(f32, @floatFromInt(@max(v, -127))) / 127;
}

// Toggle bits carry one-shot buttons across dropped input packets. A new
// sequence may change continuous controls without repeating an old tap.
pub const Input = struct {
    seq: u16 = 0,
    kind: u8 = 0,
    order: jf.Order = .{},
    taps: u8 = 0,

    pub fn write(in: Input, w: *net.Writer) void {
        w.u16v(in.seq);
        w.u8v(in.kind);
        const a = in.order.in;
        for ([_]f32{ a.pitch, a.roll, a.yaw, a.push }) |v| w.i8v(axis(v));
        w.u8v((in.taps & 7) | flag(a.hard, 8) | flag(in.order.gun, 16));
    }

    pub fn read(rd: *net.Reader) Input {
        var in: Input = .{ .seq = rd.u16v(), .kind = rd.u8v() };
        in.order.in = .{ .pitch = unaxis(rd.i8v()), .roll = unaxis(rd.i8v()), .yaw = unaxis(rd.i8v()), .push = unaxis(rd.i8v()) };
        const bits = rd.u8v();
        in.order.in.hard = bits & 8 != 0;
        in.order.gun = bits & 16 != 0;
        in.taps = bits & 7;
        if (in.kind >= jf.jets.len) rd.ok = false;
        return in;
    }
};

fn flag(on: bool, mask: u8) u8 {
    return if (on) mask else 0;
}

fn byte(v: f32) u8 {
    return @intFromFloat(@round(std.math.clamp(v, 0, 255)));
}

fn shortVec(w: *net.Writer, v: Vec3, scale: f32) void {
    for ([_]f32{ v.x, v.y, v.z }) |a| w.i16v(@intFromFloat(std.math.clamp(@round(a * scale), -32767, 32767)));
}

fn unvec(rd: *net.Reader, scale: f32) Vec3 {
    const x: f32 = @floatFromInt(rd.i16v());
    const y: f32 = @floatFromInt(rd.i16v());
    const z: f32 = @floatFromInt(rd.i16v());
    return (Vec3{ .x = x, .y = y, .z = z }).scale(1 / scale);
}

fn target(t: guided.Target) u8 {
    return switch (t) {
        .jet => |i| i,
        else => net.none,
    };
}

fn writePilot(w: *net.Writer, p: *const jf.Fighter) void {
    const s = &p.fly;
    w.u8v(flag(p.alive, 1) | flag(p.bot, 2) | flag(s.burning, 4) | flag(p.order.gun, 8) | flag(p.jammed, 16) | flag(p.lock.full, 32) | flag(s.stalled, 64) | flag(s.spent, 128));
    w.u8v(p.kind);
    shortVec(w, s.pos, 2);
    shortVec(w, s.fwd, 32767);
    shortVec(w, s.up, 32767);
    shortVec(w, s.vel(), 16);
    w.u8v(byte(@ceil(p.hp)));
    w.u8v(@intCast(@min(255, p.kills)));
    w.u8v(@intCast(@min(255, p.deaths)));
    w.u8v(p.want orelse net.none);
    w.u8v(target(p.lock.target));
    w.u8v(byte(p.lock.held * 100));
    w.u8v(byte((if (p.alive) p.since_spawn else p.down_for) * 20));
    w.u8v(byte(s.load * 100));
}

fn telemetry(w: *net.Writer, p: *const jf.Fighter) void {
    const s = &p.fly;
    w.vec(s.pos);
    for ([_]f32{ s.pitch_rate, s.roll_rate, s.yaw_rate, s.g, s.alpha, s.slip, s.push, s.buffet, s.engine, s.burner, p.outside }) |v| w.f32v(v);
    w.u8v(p.racks);
    w.u8v(p.flares);
    w.u8v(byte(p.rack_wait * 30));
    w.u8v(byte(p.launch_wait * 100));
    w.u8v(byte(p.flare_wait * 100));
    w.u8v(byte(p.heat * 240));
    w.u8v(byte(p.hit_mark * 100));
}

pub const Match = struct {
    fight: jf.Fight = .{},
    inputs: [jf.seats]?Input = @splat(null),
    tick: u32 = 0,
    round: u16 = 0,
    tail: u16 = 0,
    count: u8 = 0,
    recent: [ring]jf.Event = undefined,

    pub fn begin(m: *Match, config: jf.Setup) void {
        var s = config;
        s.human = false;
        s.roster = jf.rosterFor(s.seed);
        s.kind = s.roster[0][0];
        m.fight.begin(s);
        for (m.inputs, 0..) |in, i| if (in) |x| {
            m.fight.pilot(i, x.kind);
        };
        m.count = 0;
        m.round +%= 1;
    }

    pub fn input(m: *Match, slot: usize, in: Input) void {
        if (slot >= m.fight.setup.per_side * 2 or in.kind >= jf.jets.len) return;
        const old = m.inputs[slot];
        if (old) |last| {
            if (!net.newer(in.seq, last.seq) or in.kind != last.kind) return;
        } else m.fight.pilot(slot, in.kind);
        const taps = in.taps ^ (if (old) |last| last.taps else 0);
        const order = &m.fight.fighters[slot].order;
        order.in = in.order.in;
        order.gun = in.order.gun;
        order.missile = order.missile or taps & 1 != 0;
        order.flare = order.flare or taps & 2 != 0;
        order.next = order.next or taps & 4 != 0;
        m.inputs[slot] = in;
    }

    pub fn drop(m: *Match, slot: usize) void {
        if (m.inputs[slot] != null) m.fight.pilot(slot, null);
        m.inputs[slot] = null;
    }

    pub fn step(m: *Match) void {
        m.tick +%= 1;
        const f = &m.fight;
        if (f.over and f.over_for >= results_s) {
            var s = f.setup;
            s.seed +%= 1;
            m.begin(s);
        }
        f.event_count = 0;
        f.step(jf.tick);
        for (&f.fighters) |*p| {
            if (p.bot) continue;
            p.order.missile = false;
            p.order.flare = false;
            p.order.next = false;
        }
        for (f.events[0..f.event_count]) |e| {
            m.recent[m.tail % ring] = e;
            m.tail +%= 1;
            m.count = @min(window, m.count + 1);
        }
    }

    pub fn write(m: *const Match, w: *net.Writer, slot: usize, names: ?*const Names) void {
        const f = &m.fight;
        const n = f.setup.per_side * 2;
        w.u32v(m.tick);
        w.u16v(m.round);
        w.u8v(@intCast(slot));
        w.u8v(n);
        w.f32v(f.clock);
        w.u8v(if (f.over) 1 + byte(f.over_for * 10) else 0);
        for (f.score) |s| w.u16v(s);
        for (f.fighters[0..n]) |*p| writePilot(w, p);
        telemetry(w, &f.fighters[slot]);

        // All live missiles normally travel together. At saturation, rotate
        // three disjoint lanes so every missile is refreshed within 150 ms.
        var live: usize = 0;
        for (&f.missiles) |*missile| live += @intFromBool(missile.active);
        const lane: u8 = if (live <= lane_size) 3 else @intCast(m.tick / send_every % 3);
        w.u8v(lane);
        const pos = w.len;
        w.u8v(0);
        for (&f.missiles, 0..) |*missile, k| {
            if (!missile.active or (lane != 3 and k % 3 != lane)) continue;
            w.buf[pos] += 1;
            w.u8v(@intCast(k));
            w.u8v(missile.owner);
            w.u8v(target(missile.target));
            w.u8v(byte(missile.fuel * 40));
            shortVec(w, missile.pos, 2);
            shortVec(w, missile.vel, 16);
        }

        w.u16v(m.tail);
        w.u8v(m.count);
        for (0..m.count) |i| {
            const e = m.recent[(m.tail -% m.count +% @as(u16, @intCast(i))) % ring];
            w.u8v(@as(u8, @backingInt(e.what)) | flag(e.gun, 128));
            w.u8v(e.who);
            w.u8v(e.by orelse net.none);
            w.u8v(if (e.what == .kill) @intFromBool(e.crashed) else e.slot);
            shortVec(w, e.at, 2);
            shortVec(w, e.vel, 16);
        }
        w.u8v(@intFromBool(names != null));
        if (names) |list| for (list[0..n]) |name| w.name(name);
    }
};

// Swap the local seat with zero exactly once while decoding. All references
// (locks, targets, effects, kills and names) use the same permutation.
pub const State = struct {
    tick: u32 = 0,
    round: u16 = 0,
    seat: u8 = 0,
    n: u8 = 0,
    clock: f32 = 0,
    over: u8 = 0,
    score: [2]u16 = .{ 0, 0 },
    pilots: [jf.seats]jf.Fighter = @splat(.{}),
    lane: u8 = 3,
    missiles: [jf.missile_cap]guided.Missile = @splat(.{}),
    tail: u16 = 0,
    count: u8 = 0,
    events: [window]jf.Event = undefined,
    named: bool = false,
    names: Names = @splat(@splat(0)),

    fn local(s: *const State, k: u8) u8 {
        return if (k == s.seat) 0 else if (k == 0) s.seat else k;
    }

    fn ref(s: *const State, rd: *net.Reader) ?u8 {
        const i = rd.u8v();
        if (i == net.none) return null;
        if (i >= s.n) {
            rd.ok = false;
            return null;
        }
        return s.local(i);
    }

    fn readPilot(s: *State, rd: *net.Reader, k: u8) void {
        const p = &s.pilots[s.local(k)];
        const bits = rd.u8v();
        p.* = .{ .active = true, .alive = bits & 1 != 0, .bot = bits & 2 != 0, .side = @intCast(k % 2), .kind = rd.u8v(), .jammed = bits & 16 != 0 };
        if (p.kind >= jf.jets.len) rd.ok = false;
        p.order.gun = bits & 8 != 0;
        const a = &p.fly;
        a.burning = bits & 4 != 0;
        a.stalled = bits & 64 != 0;
        a.spent = bits & 128 != 0;
        a.pos = unvec(rd, 2);
        a.fwd = unvec(rd, 32767);
        a.up = unvec(rd, 32767);
        const vel = unvec(rd, 16);
        a.speed = vel.length();
        a.path = vel.normalize();
        p.hp = @floatFromInt(rd.u8v());
        p.kills = rd.u8v();
        p.deaths = rd.u8v();
        p.want = s.ref(rd);
        if (s.ref(rd)) |id| p.lock.target = .{ .jet = id };
        p.lock.full = bits & 32 != 0;
        p.lock.held = @as(f32, @floatFromInt(rd.u8v())) / 100;
        const age = @as(f32, @floatFromInt(rd.u8v())) / 20;
        if (p.alive) p.since_spawn = age else p.down_for = age;
        a.load = @as(f32, @floatFromInt(rd.u8v())) / 100;
    }

    pub fn read(s: *State, rd: *net.Reader) void {
        s.tick = rd.u32v();
        s.round = rd.u16v();
        s.seat = rd.u8v();
        s.n = rd.u8v();
        if (s.n > jf.seats or s.seat >= s.n or s.n % 2 != 0) {
            rd.ok = false;
            return;
        }
        s.clock = rd.f32v();
        s.over = rd.u8v();
        for (&s.score) |*score| score.* = rd.u16v();
        for (0..s.n) |k| s.readPilot(rd, @intCast(k));
        const p = &s.pilots[0];
        const a = &p.fly;
        a.pos = rd.vec();
        for ([_]*f32{ &a.pitch_rate, &a.roll_rate, &a.yaw_rate, &a.g, &a.alpha, &a.slip, &a.push, &a.buffet, &a.engine, &a.burner, &p.outside }) |v| v.* = rd.f32v();
        p.racks = rd.u8v();
        p.flares = rd.u8v();
        p.rack_wait = @as(f32, @floatFromInt(rd.u8v())) / 30;
        p.launch_wait = @as(f32, @floatFromInt(rd.u8v())) / 100;
        p.flare_wait = @as(f32, @floatFromInt(rd.u8v())) / 100;
        p.heat = @as(f32, @floatFromInt(rd.u8v())) / 240;
        p.hit_mark = @as(f32, @floatFromInt(rd.u8v())) / 100;

        s.lane = rd.u8v();
        const missiles = rd.u8v();
        if (s.lane > 3 or missiles > lane_size) {
            rd.ok = false;
            return;
        }
        for (&s.missiles) |*m| m.active = false;
        for (0..missiles) |_| {
            const k = rd.u8v();
            if (k >= jf.missile_cap) {
                rd.ok = false;
                return;
            }
            const m = &s.missiles[k];
            m.* = .{ .active = true, .owner = s.ref(rd) orelse 0 };
            if (s.ref(rd)) |i| m.target = .{ .jet = i };
            m.fuel = @as(f32, @floatFromInt(rd.u8v())) / 40;
            m.lived = guided.makeOf(.air).fuel - m.fuel;
            m.pos = unvec(rd, 2);
            m.vel = unvec(rd, 16);
        }
        s.tail = rd.u16v();
        s.count = rd.u8v();
        if (s.count > window) {
            rd.ok = false;
            return;
        }
        for (s.events[0..s.count]) |*e| {
            const bits = rd.u8v();
            if (bits & 127 >= std.enums.values(jf.What).len) {
                rd.ok = false;
                return;
            }
            e.* = .{ .what = @fromBackingInt(@intCast(bits & 127)), .gun = bits & 128 != 0, .who = s.ref(rd) orelse 0, .by = s.ref(rd), .slot = rd.u8v(), .at = unvec(rd, 2), .vel = unvec(rd, 16) };
            if (e.slot >= jf.missile_cap) rd.ok = false;
            if (e.what == .kill) {
                e.crashed = e.slot == 1 or e.by == null;
                e.slot = 0;
            }
        }
        s.named = rd.u8v() != 0;
        if (s.named) for (0..s.n) |i| {
            s.names[s.local(@intCast(i))] = rd.name();
        };
    }
};

test "online jets round trip every team size, goal and difficulty" {
    for (sizes) |n| for (goals) |g| for (std.enums.values(jf.Level)) |l| {
        const s = setup(rules(.{ .per_side = n, .goal = g, .level = l }));
        try std.testing.expect(s.per_side == n and s.goal == g and s.level == l);
    };
}

test "online jets full room snapshot fits with names, combat events and every missile lane" {
    var m: Match = .{};
    m.begin(.{ .per_side = 8 });
    m.input(15, .{ .kind = 4 });
    m.fight.fighters[15].want = 0;
    m.fight.fighters[0].lock = .{ .target = .{ .jet = 15 }, .full = true, .held = 0.85 };
    for (&m.fight.missiles) |*b| b.* = guided.launch(.air, .{ .x = 9000 }, .{ .z = 900 }, 0, .{ .jet = 15 });
    m.count = window;
    m.tail = window;
    for (&m.recent) |*e| e.* = .{ .what = .kill, .who = 0, .by = 15, .crashed = true };
    var names: Names = @splat(net.nameOf("Bot"));
    names[15] = net.nameOf("Pilot");
    for (0..3) |lane| {
        m.tick = @intCast(lane * send_every);
        var w: net.Writer = .{};
        w.start(.{ .kind = .jet_state });
        m.write(&w, 15, &names);
        try std.testing.expect(w.len < net.max_packet);
        var rd: net.Reader = .{ .data = w.bytes() };
        _ = rd.header().?;
        var s: State = .{};
        s.read(&rd);
        try std.testing.expect(rd.ok and rd.at == w.len);
        try std.testing.expect(s.pilots[0].kind == 4 and s.pilots[0].side == 1 and s.pilots[0].want == 15);
        try std.testing.expect(s.pilots[15].lock.target.jet == 0 and s.events[0].by == 0 and s.events[0].who == 15 and s.events[0].crashed);
        try std.testing.expectEqualStrings("Pilot", net.nameSlice(&s.names[0]));
        try std.testing.expect(s.missiles[lane].pos.x == 9000 and s.missiles[lane].target.jet == 0);
        rd = .{ .data = w.bytes()[net.header_len .. w.len - 1] };
        s.read(&rd);
        try std.testing.expect(!rd.ok);
    }
}

test "online jets authority applies controls once, respawns, restarts, and fills vacated seats" {
    var m: Match = .{};
    m.begin(.{ .per_side = 1 });
    const in: Input = .{ .seq = 9, .kind = 1, .taps = 2, .order = .{ .gun = true, .in = .{ .push = 1 } } };
    var w: net.Writer = .{};
    in.write(&w);
    var rd: net.Reader = .{ .data = w.bytes() };
    m.input(0, Input.read(&rd));
    m.input(1, .{ .kind = 4 });
    const p = &m.fight.fighters[0];
    const start = p.fly.pos;
    m.step();
    try std.testing.expect(p.fly.pos.z > start.z and p.flares == p.jet().flares - 1 and m.fight.bullets[0].active);
    m.input(0, in);
    m.input(0, .{ .seq = 8 });
    try std.testing.expect(!p.order.flare and p.order.gun and p.kind == 1);
    p.since_spawn = 10;
    m.fight.hurt(0, 1000, 1, false);
    try std.testing.expect(!p.alive and m.fight.score[1] == 1);
    for (0..305) |_| m.step();
    try std.testing.expect(p.alive);
    m.fight.over = true;
    m.fight.over_for = results_s;
    m.step();
    try std.testing.expect(!m.fight.over and !p.bot and p.kind == 1 and m.fight.score[1] == 0);
    m.drop(0);
    try std.testing.expect(p.bot and m.inputs[0] == null);
}

test "online jets hit and award a kill from controls alone across a sequence wrap" {
    var m: Match = .{};
    m.begin(.{ .per_side = 1 });
    m.input(0, .{ .seq = 65535 });
    m.input(1, .{});
    const a = &m.fight.fighters[0];
    const b = &m.fight.fighters[1];
    a.since_spawn = 5;
    b.since_spawn = 5;
    b.fly = a.fly;
    b.fly.pos.z += 150;
    b.hp = 1;
    m.tail = 65535;
    m.input(0, .{ .seq = 0, .order = .{ .gun = true } });
    for (0..20) |_| m.step();
    try std.testing.expect(!b.alive and a.kills == 1 and m.fight.score[0] == 1);
    var w: net.Writer = .{};
    m.write(&w, 1, null);
    var rd: net.Reader = .{ .data = w.bytes() };
    var s: State = .{};
    s.read(&rd);
    try std.testing.expect(rd.ok and s.count >= 2);
    try std.testing.expect(s.events[0].what == .hit and s.events[1].what == .kill and s.events[1].who == 0 and s.events[1].by == 1);
}

test "online jets reject out-of-range aircraft and partial input" {
    var w: net.Writer = .{};
    (Input{ .kind = jf.jets.len }).write(&w);
    var rd: net.Reader = .{ .data = w.bytes() };
    _ = Input.read(&rd);
    try std.testing.expect(!rd.ok);
    w.buf[2] = 0;
    rd = .{ .data = w.bytes()[0 .. w.len - 1] };
    _ = Input.read(&rd);
    try std.testing.expect(!rd.ok);
}
