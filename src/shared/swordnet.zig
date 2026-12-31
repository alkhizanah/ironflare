const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const net = @import("net.zig");
const rules = @import("swordroom.zig");

const Vec3 = math.Vec3;
const Input = rules.Input;
const Match = rules.Match;
const Fighter = rules.Fighter;

pub const tag = 0x5d;
pub const play_duel: u8 = 6;
pub const play_brawl: u8 = 7;
pub const sent_most = 8;
pub const history = 64;
const queue_most = 5;
const events_most = 12;
const ahead_most = 30;

pub fn modeOf(play: u8) ?rules.Mode {
    return switch (play) {
        play_duel => .duel,
        play_brawl => .brawl,
        else => null,
    };
}

pub fn playOf(mode: rules.Mode) u8 {
    return if (mode == .duel) play_duel else play_brawl;
}

fn writeInput(in: Input, w: anytype) void {
    w.i8v(in.x);
    w.i8v(in.z);
    w.u16v(in.yaw);
    w.u8v(in.held);
}

fn readInput(r: anytype) Input {
    return .{ .x = std.math.clamp(r.i8v(), -100, 100), .z = std.math.clamp(r.i8v(), -100, 100), .yaw = r.u16v(), .held = r.u8v() };
}

pub const Keys = struct {
    last: u16 = 0,
    kit: rules.Kit = .shield,
    weapon: u8 = 0,
    count: u8 = 0,
    list: [sent_most]Input = @splat(.{}),

    pub fn write(k: Keys, w: anytype) void {
        w.u16v(k.last);
        w.u8v(@backingInt(k.kit));
        w.u8v(k.weapon);
        w.u8v(k.count);

        for (k.list[0..k.count]) |in| writeInput(in, w);
    }

    pub fn read(r: anytype) Keys {
        var k: Keys = .{ .last = r.u16v() };

        k.kit = if (r.u8v() == 1) .long else .shield;
        k.weapon = r.u8v();
        k.count = r.u8v();

        if (k.count > sent_most) {
            r.ok = false;
            k.count = 0;
        }

        for (k.list[0..k.count]) |*in| in.* = readInput(r);

        return k;
    }
};

pub const Line = struct {
    queue: [queue_most * 2]Input = @splat(.{}),
    count: usize = 0,
    last: u16 = 0,
    done: u16 = 0,
    now: Input = .{},
    live: bool = false,

    pub fn hear(l: *Line, k: Keys) void {
        if (k.count == 0) return;

        if (!l.live) {
            l.live = true;
            l.last = k.last -% 1;
            l.done = l.last;
        }

        const fresh = k.last -% l.last;

        if (fresh == 0 or fresh >= 0x8000) return;

        const n = @min(@as(usize, fresh), k.count);

        for (k.list[k.count - n .. k.count]) |in| {
            if (l.count == l.queue.len) l.drop();

            l.queue[l.count] = in;
            l.count += 1;
        }

        l.last = k.last;
        l.done = l.last -% @as(u16, @intCast(l.count));
    }

    fn drop(l: *Line) void {
        const held = l.queue[0].held;

        std.mem.copyForwards(Input, l.queue[0 .. l.count - 1], l.queue[1..l.count]);
        l.count -= 1;
        l.queue[0].held |= held & ~rules.Button.block;
    }

    pub fn next(l: *Line) Input {
        while (l.count > queue_most) l.drop();

        if (l.count > 0) {
            l.now = l.queue[0];
            std.mem.copyForwards(Input, l.queue[0 .. l.count - 1], l.queue[1..l.count]);
            l.count -= 1;
        }

        l.done = l.last -% @as(u16, @intCast(l.count));

        return l.now;
    }
};

fn short(v: f32, unit: f32) i16 {
    return @trunc(std.math.clamp(@round(v / unit), -32767, 32767));
}

fn long(v: i16, unit: f32) f32 {
    return @as(f32, @floatFromInt(v)) * unit;
}

fn time16(v: f32) u16 {
    return @trunc(std.math.clamp(@round(v * 2000), 0, 65535));
}

fn time8(v: f32) u8 {
    return @trunc(std.math.clamp(@round(v / rules.tick), 0, 255));
}

fn angle(v: f32) u16 {
    return @truncate(@as(u32, @trunc(@round(@mod(v / std.math.tau, 1) * 65536))));
}

fn turn(v: u16) f32 {
    return rules.wrap(@as(f32, @floatFromInt(v)) / 65536 * std.math.tau);
}

fn enumOf(comptime E: type, r: anytype) E {
    const v = r.u8v();

    if (v < @typeInfo(E).@"enum".field_names.len) return @fromBackingInt(@intCast(v));

    r.ok = false;

    return @fromBackingInt(0);
}

const Bits = packed struct(u8) { bot: bool, long: bool, red: bool, run: bool, walled: bool, grounded: bool, still: bool, wide: bool = false };

fn widePosition(off: Vec3) bool {
    return @max(@abs(off.x), @abs(off.y), @abs(off.z)) > 32.76;
}

fn writeOffset(off: Vec3, wide: bool, w: anytype) void {
    const unit: f32 = if (wide) 0.01 else 0.001;
    for ([_]f32{ off.x, off.y, off.z }) |v| w.i16v(short(v, unit));
}

fn readOffset(wide: bool, r: anytype) Vec3 {
    const unit: f32 = if (wide) 0.01 else 0.001;
    return .{ .x = long(r.i16v(), unit), .y = long(r.i16v(), unit), .z = long(r.i16v(), unit) };
}

fn writeFighter(f: *const Fighter, at: Vec3, w: anytype) void {
    const off = f.body.pos.sub(at);
    const bits: Bits = .{ .wide = widePosition(off), .bot = f.bot, .long = f.kit == .long, .red = f.red, .run = f.run, .walled = f.walled, .grounded = f.body.grounded, .still = f.way.length() < 0.5 };

    w.u8v(@bitCast(bits));
    w.u8v(f.weapon);
    w.u8v(@backingInt(f.act));
    w.u8v(@backingInt(f.prev));
    w.u8v(@backingInt(f.combo));
    w.u16v(time16(f.t));
    w.u16v(time16(f.prev_t));
    w.u16v(time16(f.since));
    w.u8v(f.serial);

    writeOffset(off, bits.wide, w);

    for ([_]f32{ f.body.vel.y, f.flat.x, f.flat.z, f.push.x, f.push.z }) |v| w.i16v(short(v, 0.001));

    w.u16v(angle(f.yaw));
    w.u16v(angle(f.dir));
    w.u16v(angle(std.math.atan2(f.way.x, f.way.z)));
    w.u8v(f.foe);
    w.u16v(@trunc(@round(std.math.clamp(f.hp, 0, 100) * 100)));
    w.u16v(@trunc(@round(std.math.clamp(f.guard, 0, 100) * 100)));
    w.u8v(@trunc(@round(math.clamp01(f.charge) * 255)));
    w.u8v(@trunc(@round(std.math.clamp(f.drive, 0, 2) * 100)));
    w.u8v(f.held);
    w.u8v(f.want);
    w.u8v(f.mark);
    w.u8v(f.lands);

    for ([_]f32{ f.guard_wait, f.freeze, f.slow, f.open, f.want_t, f.attack_t, f.block_t, f.block_gap, f.combo_t, f.dead_t, f.grace }) |v| w.u8v(time8(v));

    w.u8v(f.wins);
    w.u8v(f.kills);
    w.u8v(f.deaths);
}

fn readFighter(at: Vec3, r: anytype) Fighter {
    const bits: Bits = @bitCast(r.u8v());
    var f: Fighter = .{ .used = true, .bot = bits.bot, .kit = if (bits.long) .long else .shield, .red = bits.red, .run = bits.run, .walled = bits.walled };

    f.body.grounded = bits.grounded;
    f.weapon = r.u8v();
    f.act = enumOf(rules.Act, r);
    f.prev = enumOf(rules.Act, r);
    f.combo = enumOf(rules.Act, r);
    f.t = @as(f32, @floatFromInt(r.u16v())) / 2000;
    f.was = f.t;
    f.prev_t = @as(f32, @floatFromInt(r.u16v())) / 2000;
    f.since = @as(f32, @floatFromInt(r.u16v())) / 2000;
    f.serial = r.u8v();
    f.body.pos = at.add(readOffset(bits.wide, r));
    f.from = f.body.pos;
    f.body.vel.y = long(r.i16v(), 0.001);
    f.flat = .{ .x = long(r.i16v(), 0.001), .z = long(r.i16v(), 0.001) };
    f.push = .{ .x = long(r.i16v(), 0.001), .z = long(r.i16v(), 0.001) };
    f.yaw = turn(r.u16v());
    f.dir = turn(r.u16v());

    const way = turn(r.u16v());

    f.way = if (bits.still) .{} else math.flatDir(way);
    f.foe = r.u8v();

    if (f.foe >= rules.max_fighters) f.foe = rules.none;

    f.hp = @as(f32, @floatFromInt(@min(10000, r.u16v()))) / 100;
    f.guard = @as(f32, @floatFromInt(@min(10000, r.u16v()))) / 100;
    f.charge = @as(f32, @floatFromInt(r.u8v())) / 255;
    f.drive = @as(f32, @floatFromInt(r.u8v())) / 100;
    f.held = r.u8v();
    f.want = r.u8v();
    f.mark = r.u8v();
    f.lands = r.u8v();

    for ([_]*f32{ &f.guard_wait, &f.freeze, &f.slow, &f.open, &f.want_t, &f.attack_t, &f.block_t, &f.block_gap, &f.combo_t, &f.dead_t, &f.grace }) |p| p.* = @as(f32, @floatFromInt(r.u8v())) * rules.tick;

    f.wins = r.u8v();
    f.kills = r.u8v();
    f.deaths = r.u8v();

    return f;
}

fn writeEvent(e: rules.Event, at: Vec3, w: anytype) void {
    const off = e.at.sub(at);

    const wide = widePosition(off);
    w.u8v(@as(u8, @backingInt(e.kind)) | if (wide) @as(u8, 128) else 0);
    w.u8v(e.by);
    w.u8v(e.to);
    w.u8v(@backingInt(e.act));
    w.u8v(@as(u8, @trunc(@round(math.clamp01(e.strength) * 127))) | if (e.red) @as(u8, 128) else 0);
    w.u8v(e.serial);

    writeOffset(off, wide, w);

    for ([_]f32{ e.dir.x, e.dir.y, e.dir.z }) |v| w.i8v(@trunc(std.math.clamp(@round(v * 127), -127, 127)));
}

fn readEvent(at: Vec3, r: anytype) rules.Event {
    const raw = r.u8v();
    const kind = raw & 127;
    if (kind >= @typeInfo(rules.Kind).@"enum".field_names.len) r.ok = false;
    var e: rules.Event = .{ .kind = if (r.ok) @fromBackingInt(@intCast(kind)) else .swing };

    e.by = r.u8v();
    e.to = r.u8v();
    e.act = enumOf(rules.Act, r);

    const power = r.u8v();

    e.strength = @as(f32, @floatFromInt(power & 127)) / 127;
    e.red = power & 128 != 0;
    e.serial = r.u8v();
    e.at = at.add(readOffset(raw & 128 != 0, r));
    e.dir = .{ .x = @as(f32, @floatFromInt(r.i8v())) / 127, .y = @as(f32, @floatFromInt(r.i8v())) / 127, .z = @as(f32, @floatFromInt(r.i8v())) / 127 };

    return e;
}

pub const Update = struct {
    match: Match = .{},
    inputs: [rules.max_fighters]Input = @splat(.{}),
    done: u16 = 0,
    received_events: u8 = events_most,

    pub fn write(u: *const Update, w: anytype) void {
        const m = &u.match;

        w.u16v(u.done);
        w.u8v(@backingInt(m.mode));
        w.u8v(@backingInt(m.phase));
        w.u16v(@trunc(std.math.clamp(@round(m.phase_t * 200), 0, 65535)));
        w.u8v(m.round);
        w.u8v(m.winner);
        w.u16v(@truncate(m.frame));
        w.vec(m.arena.at);
        w.f32v(m.arena.radius);
        w.f32v(m.arena.yaw);

        var mask: u8 = 0;

        for (&m.fighters, 0..) |*f, i| {
            if (f.used) mask |= @as(u8, 1) << @intCast(i);
        }

        w.u8v(mask);

        for (&m.fighters, u.inputs, m.late) |*f, in, late| {
            if (!f.used) continue;

            writeFighter(f, m.arena.at, w);
            writeInput(in, w);
            w.u8v(@trunc(std.math.clamp(@round(late * 1000), 0, 255)));
        }

        const n: u16 = @min(m.total, @as(u16, if (m.mode == .duel) events_most else events_most - 4));

        w.u16v(m.total);
        w.u8v(@intCast(n));

        for (0..n) |k| writeEvent(m.events[(m.total -% n +% @as(u16, @intCast(k))) % rules.event_ring], m.arena.at, w);
    }

    pub fn read(r: anytype) Update {
        var u: Update = .{ .done = r.u16v() };
        const m = &u.match;

        m.mode = enumOf(rules.Mode, r);
        m.phase = enumOf(rules.Phase, r);
        m.phase_t = @as(f32, @floatFromInt(r.u16v())) / 200;
        m.round = r.u8v();
        m.winner = r.u8v();
        m.frame = r.u16v();
        m.arena = .{ .at = r.vec(), .radius = r.f32v(), .yaw = r.f32v() };

        if (m.arena.radius < 4 or m.arena.radius > 40 or m.arena.at.length() > 4096) r.ok = false;

        const mask = r.u8v();

        for (&m.fighters, &u.inputs, 0..) |*f, *in, i| {
            if (mask & @as(u8, 1) << @intCast(i) == 0) continue;

            f.* = readFighter(m.arena.at, r);
            in.* = readInput(r);
            m.late[i] = @as(f32, @floatFromInt(r.u8v())) / 1000;
        }

        m.total = r.u16v();

        const n = @min(r.u8v(), rules.event_ring);
        u.received_events = n;

        for (0..n) |k| {
            const seq = m.total -% n +% @as(u16, @intCast(k));
            const e = &m.events[seq % rules.event_ring];

            e.* = readEvent(m.arena.at, r);
            e.seq = seq;
        }

        return u;
    }
};

const Mark = struct { kind: rules.Kind, by: u8, to: u8, serial: u8, left: f32 = 0 };

pub const Guess = struct {
    match: Match = .{},
    inputs: [rules.max_fighters]Input = @splat(.{}),
    mine: [history]Input = @splat(.{}),
    tick: u16 = 0,
    you: u8 = 0,
    live: bool = false,
    frame: u16 = 0,
    read: u16 = 0,
    marks: [48]Mark = @splat(.{ .kind = .swing, .by = 0, .to = 0, .serial = 0 }),
    mark_at: usize = 0,
    fresh: [16]rules.Event = undefined,
    fresh_count: usize = 0,

    pub fn step(g: *Guess, in: Input, pieces: []const map.Piece) void {
        g.tick +%= 1;
        g.mine[g.tick % history] = in;
        g.inputs[g.you] = in;

        for (&g.marks) |*m| m.left -= rules.tick;

        const from = g.match.total;

        g.match.step(&g.inputs, pieces);
        g.collect(&g.match, from, false);
    }

    pub fn accept(g: *Guess, u: *const Update, pieces: []const map.Piece) void {
        const age = @as(u16, @truncate(u.match.frame)) -% g.frame;

        if (g.live and (age == 0 or age >= 0x8000)) return;

        if (!g.live) g.read = u.match.total;

        g.frame = @truncate(u.match.frame);

        const late = u.match.total -% g.read;

        g.collect(&u.match, u.match.total -% @min(late, u.received_events), true);
        g.read = u.match.total;
        g.match = u.match;
        g.inputs = u.inputs;
        g.live = true;

        var back = g.tick -% u.done;

        if (back >= 0x8000) back = 0;

        back = @min(back, ahead_most);

        while (back > 0) : (back -= 1) {
            g.inputs[g.you] = g.mine[(g.tick -% (back - 1)) % history];

            const from = g.match.total;

            g.match.step(&g.inputs, pieces);
            g.collect(&g.match, from, false);
        }
    }

    fn collect(g: *Guess, m: *const Match, from: u16, sure: bool) void {
        var at = from;

        while (at != m.total) : (at +%= 1) {
            const e = m.events[at % rules.event_ring];

            // Keep motion prediction responsive. Damage sound, cloth and blade
            // tint must wait for the server, including during resimulation.
            if (!sure and (e.kind == .round or e.kind == .fall or e.kind == .hit or e.kind == .finisher)) continue;
            if (g.known(e)) continue;

            g.marks[g.mark_at] = .{ .kind = e.kind, .by = e.by, .to = e.to, .serial = e.serial, .left = 1.5 };
            g.mark_at = (g.mark_at + 1) % g.marks.len;

            if (g.fresh_count == g.fresh.len) continue;

            g.fresh[g.fresh_count] = e;
            g.fresh_count += 1;
        }
    }

    fn known(g: *const Guess, e: rules.Event) bool {
        if (e.kind == .finisher or e.kind == .round) {
            for (g.marks) |m| {
                if (m.left > 1.2 and m.kind == e.kind and m.by == e.by) return true;
            }

            return false;
        }

        for (g.marks) |m| {
            if (m.left > 0 and m.kind == e.kind and m.by == e.by and m.to == e.to and m.serial == e.serial) return true;
        }

        return false;
    }

    pub fn keys(g: *const Guess, kit: rules.Kit, weapon: u8) Keys {
        var k: Keys = .{ .last = g.tick, .kit = kit, .weapon = weapon, .count = sent_most };

        for (&k.list, 0..) |*in, i| in.* = g.mine[(g.tick -% @as(u16, @intCast(sent_most - 1 - i))) % history];

        return k;
    }
};

const chatty = false;

test "sword net: a queued diagonal cut keeps its direction across a snapshot" {
    var u: Update = .{};
    u.match = Match.init(.duel, .{ .at = .{ .y = @import("terrain.zig").height(0, 0) } });
    for (0..2) |i| u.match.seat(i, .shield, 0, false);
    u.match.begin();
    while (u.match.phase != .fight) u.match.step(&u.inputs, &.{});
    u.inputs[0] = .of(0, 1, 0, rules.Button.attack);
    u.match.step(&u.inputs, &.{});
    u.inputs[0] = .{};
    for (0..13) |_| u.match.step(&u.inputs, &.{});
    u.inputs[0] = .of(1, -1, 0.24, rules.Button.attack);
    const expected = u.inputs[0].way().normalize();
    u.match.step(&u.inputs, &.{});
    u.inputs[0] = .{};
    var w: net.Writer = .{};
    u.write(&w);
    var r: net.Reader = .{ .data = w.bytes() };
    var copy = Update.read(&r);
    try std.testing.expect(r.ok and r.at == w.len);
    for (0..19) |_| {
        u.match.step(&u.inputs, &.{});
        copy.match.step(&copy.inputs, &.{});
    }
    for ([_]*const Match{ &u.match, &copy.match }) |m| {
        const f = m.fighters[0];
        try std.testing.expectEqual(rules.Act.light2, f.act);
        try std.testing.expect(f.way.dot(expected) > 0.99);
    }
}

test "sword net: a full match survives the wire and fits a packet" {
    var m = Match.init(.brawl, .{ .at = .{ .x = 25, .y = @import("terrain.zig").height(25, -39), .z = -39 } });
    var brains: [rules.max_fighters]@import("swordbot.zig").Brain = undefined;
    var u: Update = .{};

    for (&brains, 0..) |*b, i| {
        m.seat(i, if (i % 2 == 0) .shield else .long, 0, true);
        b.* = .init(.hard, i);
    }

    m.begin();

    for (0..900) |_| {
        for (&brains, 0..) |*b, i| u.inputs[i] = b.think(&m, i);

        m.step(&u.inputs, &.{});
    }

    u.match = m;

    var w: net.Writer = .{};

    u.write(&w);

    if (chatty) std.debug.print("brawl packet {d} bytes\n", .{w.len});

    try std.testing.expect(w.len < 900);

    var r: net.Reader = .{ .data = w.bytes() };
    const out = Update.read(&r);

    try std.testing.expect(r.ok and r.at == w.len);

    for (&m.fighters, &out.match.fighters) |*a, *b| {
        try std.testing.expectEqual(a.act, b.act);
        try std.testing.expectApproxEqAbs(a.t, b.t, 0.001);
        try std.testing.expect(a.body.pos.distance(b.body.pos) < 0.002);
        try std.testing.expectApproxEqAbs(a.hp, b.hp, 0.01);
    }
}

const Wire = struct { at: usize, bytes: [net.max_packet]u8 = undefined, len: usize = 0 };

test "sword net: two players at 100 ms ping agree with the server" {
    const lag = 3;
    const bots = @import("swordbot.zig");
    const gpa = std.testing.allocator;
    var up: [2]std.ArrayList(Wire) = @splat(.empty);
    var down: [2]std.ArrayList(Wire) = @splat(.empty);

    defer for (&up, &down) |*a, *b| {
        a.deinit(gpa);
        b.deinit(gpa);
    };

    var random: std.Random.DefaultPrng = .init(3);
    var server = Match.init(.duel, .{ .at = .{ .y = @import("terrain.zig").height(0, 0) } });
    var lines: [2]Line = @splat(.{});
    var guess: [2]Guess = .{ .{ .you = 0 }, .{ .you = 1 } };
    var brains = [2]bots.Brain{ .init(.normal, 11), .init(.hard, 12) };
    var inputs: [rules.max_fighters]Input = @splat(.{});
    var worst: f32 = 0;
    var sum: f32 = 0;
    var seen: f32 = 0;
    var shown = [2]u32{ 0, 0 };
    var real: u32 = 0;
    var tick: usize = 0;

    server.seat(0, .shield, 0, false);
    server.seat(1, .long, 0, false);
    server.begin();

    while (tick < 60 * 90 and server.phase != .done) : (tick += 1) {
        for (&guess, 0..) |*g, i| {
            while (down[i].items.len > 0 and down[i].items[0].at <= tick) {
                const wire = down[i].orderedRemove(0);
                var r: net.Reader = .{ .data = wire.bytes[0..wire.len] };
                const u = Update.read(&r);

                try std.testing.expect(r.ok);

                const was = g.match.fighters[i].body.pos;
                const before = g.match.fighters[i].alive();

                g.accept(&u, &.{});

                const jump = g.match.fighters[i].body.pos.distance(was);

                if (tick > 60 and before and g.match.phase == .fight and g.match.phase_t > 0.3) {
                    worst = @max(worst, jump);
                    sum += jump;
                    seen += 1;
                }
            }

            if (!g.live) {
                g.step(.{}, &.{});
            } else g.step(brains[i].think(&g.match, i), &.{});

            for (g.fresh[0..g.fresh_count]) |e| {
                if (e.kind == .hit or e.kind == .block or e.kind == .perfect or e.kind == .clash) shown[i] += 1;
            }

            g.fresh_count = 0;

            if (random.random().float(f32) < 0.03) continue;

            const wire = try up[i].addOne(gpa);
            var w: net.Writer = .{};

            wire.* = .{ .at = tick + lag };
            g.keys(server.fighters[i].kit, 0).write(&w);
            wire.len = w.len;
            @memcpy(wire.bytes[0..w.len], w.bytes());
        }

        for (&lines, 0..) |*l, i| {
            while (up[i].items.len > 0 and up[i].items[0].at <= tick) {
                const wire = up[i].orderedRemove(0);
                var r: net.Reader = .{ .data = wire.bytes[0..wire.len] };

                l.hear(Keys.read(&r));
            }

            inputs[i] = l.next();
        }

        const from = server.total;

        server.step(&inputs, &.{});

        var at = from;

        while (at != server.total) : (at +%= 1) {
            const k = server.events[at % rules.event_ring].kind;

            if (k == .hit or k == .block or k == .perfect or k == .clash) real += 1;
        }

        if (tick % 2 != 0) continue;

        for (&down, 0..) |*list, i| {
            if (random.random().float(f32) < 0.03) continue;

            const wire = try list.addOne(gpa);
            var w: net.Writer = .{};
            const u: Update = .{ .match = server, .inputs = inputs, .done = lines[i].done };

            wire.* = .{ .at = tick + lag };
            u.write(&w);
            wire.len = w.len;
            @memcpy(wire.bytes[0..w.len], w.bytes());
        }
    }

    if (chatty) std.debug.print("ping 100 ms, 3% loss: own body corrected {d:.3} m on average, {d:.2} at most; contacts {d}, shown {d} and {d}; rounds {d}:{d} in {d} s\n", .{ sum / seen, worst, real, shown[0], shown[1], server.fighters[0].wins, server.fighters[1].wins, tick / 60 });

    try std.testing.expect(sum / seen < 0.05);
}

test "sword net: positions and contact events survive a crossing of the map" {
    const at = Vec3{ .x = 56, .z = -38 };
    const far = Vec3{ .x = -91.723, .y = 12.6, .z = 97.127 };
    var w: net.Writer = .{};
    var f: Fighter = .{ .used = true };
    f.body.pos = far;
    writeFighter(&f, at, &w);
    writeEvent(.{ .kind = .clash, .at = far }, at, &w);
    var r: net.Reader = .{ .data = w.bytes() };
    const seen = readFighter(at, &r);
    const event = readEvent(at, &r);
    try std.testing.expect(r.ok and r.at == w.len);
    try std.testing.expect(seen.body.pos.distance(far) < 0.009);
    try std.testing.expect(event.at.distance(far) < 0.009 and event.kind == .clash);
}

test "sword net: a delayed brawl snapshot only plays contacts on the wire" {
    var u: Update = .{};
    u.match.mode = .brawl;
    u.match.frame = 42;
    for (0..13) |i| u.match.emit(.{
        .kind = .clash,
        .by = @intCast(i % rules.max_fighters),
        .to = @intCast((i + 1) % rules.max_fighters),
        .at = .{ .x = @floatFromInt(i) },
    });
    var w: net.Writer = .{};
    u.write(&w);
    var r: net.Reader = .{ .data = w.bytes() };
    const decoded = Update.read(&r);
    try std.testing.expect(r.ok and r.at == w.len);

    var client: Guess = .{ .live = true, .frame = 30, .read = 1 };
    client.accept(&decoded, &.{});
    try std.testing.expectEqual(@as(usize, 8), client.fresh_count);
    for (client.fresh[0..client.fresh_count], 5..) |event, seq| {
        try std.testing.expectEqual(rules.Kind.clash, event.kind);
        try std.testing.expectEqual(seq, event.seq);
    }
    client.accept(&decoded, &.{});
    try std.testing.expectEqual(@as(usize, 8), client.fresh_count);
}

test "sword net: body contact requires confirmation and resimulation cannot replay it" {
    var g: Guess = .{};
    var m: Match = .{};
    m.emit(.{ .kind = .hit, .by = 0, .to = 1, .strength = 0.7 });
    m.emit(.{ .kind = .finisher, .by = 1, .to = 0, .strength = 1 });
    g.collect(&m, 0, false);
    try std.testing.expectEqual(0, g.fresh_count);
    g.collect(&m, 0, true);
    try std.testing.expectEqual(2, g.fresh_count);
    g.collect(&m, 0, false);
    g.collect(&m, 0, true);
    try std.testing.expectEqual(2, g.fresh_count);
}
