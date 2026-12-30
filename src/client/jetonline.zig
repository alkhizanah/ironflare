const std = @import("std");
const shared = @import("shared");
const net = @import("net.zig");
const mode = @import("jetmode.zig");
const Game = @import("game.zig").Game;
const jf = shared.jetfight;
const jr = shared.jetroom;
const Vec3 = shared.math.Vec3;

var states: [2]jr.State = @splat(.{});
var newest: u1 = 0;
var have = false;
var changed = false;
var played: ?u16 = null;
var tail: u16 = 0;
var names: [jf.seats][shared.net.name_len:0]u8 = @splat(@splat(0));
var correction: [jf.seats]Vec3 = @splat(.{});
var command: jr.Input = .{};
var until_send: f32 = 0;
var gap: f32 = 0;
var waiting: ?jr.State = null;

pub fn reset() void {
    waiting = null;
    have = false;
    changed = false;
    played = null;
    names = @splat(@splat(0));
    correction = @splat(.{});
    command = .{};
    until_send = 0;
    gap = 0;
}

pub fn configure(raw: u8, selected: ?jf.Setup) void {
    reset();
    var config = jr.setup(raw);
    if (mode.active) {
        config.kind = mode.fight.setup.kind;
        mode.fight.setup = config;
    } else {
        if (selected) |choice| config.kind = choice.kind;
        mode.book(config);
    }
}

pub fn name(i: usize) ?[:0]const u8 {
    if (names[i][0] == 0) return null;
    return std.mem.sliceTo(&names[i], 0);
}

pub fn onState(rd: *shared.net.Reader, now: f64) void {
    _ = now;
    const next = 1 - newest;
    const s = &states[next];
    s.read(rd);
    if (!rd.ok or s.seat != net.slot or s.n != mode.fight.setup.per_side * 2 or s.pilots[0].bot) return;
    if (have and s.tick <= states[newest].tick) return;
    if (s.named) {
        for (s.names, &names) |src, *dest| @memcpy(dest[0..shared.net.name_len], &src);
    }
    newest = next;
    changed = true;
    have = true;
    gap = 0;
}

fn felled(s: *const jr.State) ?u8 {
    if (played != s.round or !mode.me().alive) return null;

    var blow: ?u8 = null;

    for (s.events[0..s.count], 0..) |e, i| {
        const id = s.tail -% s.count +% @as(u16, @intCast(i + 1));

        if (!shared.net.newer(id, tail) or e.who != jf.you) continue;

        switch (e.what) {
            .blast => blow = e.slot,
            .kill => return if (e.gun or e.crashed) null else blow,
            else => {},
        }
    }

    return null;
}

pub fn release(g: *Game) void {
    const s = waiting orelse return;

    waiting = null;
    apply(g, &mode.fight, &s);
}

fn apply(g: *Game, f: *jf.Fight, s: *const jr.State) void {
    const fresh = played != s.round;
    if (fresh) {
        mode.begin(g, f.setup);
        played = s.round;
        tail = s.tail;
    }
    f.clock = s.clock;
    f.over = s.over > 0;
    f.over_for = @as(f32, @floatFromInt(s.over -| 1)) / 10;
    f.score = s.score;
    for (f.fighters[0..s.n], s.pilots[0..s.n], 0..) |*p, *incoming, i| {
        const old = p.fly;
        const wait = p.gun_wait;
        const mind = p.mind;
        const jump = fresh or p.alive != incoming.alive or p.kind != incoming.kind or old.pos.distance(incoming.fly.pos) > 180;
        p.* = incoming.*;
        if (i == jf.you) {
            p.order = command.order;
            if (!jump) p.mind = mind;
        }
        const a = &p.fly;
        if (jump or !p.alive) {
            correction[i] = .{};
            if (i == jf.you and p.alive) mode.snapCamera();
        } else {
            // Spread a small position correction over the next simulation ticks.
            // Keep the local nose responsive while following the server's rates.
            correction[i] = a.pos.sub(old.pos);
            a.pos = old.pos;
            if (i == jf.you) {
                a.fwd = old.fwd.lerp(a.fwd, 0.28).normalize();
                a.up = old.up.lerp(a.up, 0.28).normalize();
            }
            p.gun_wait = wait;
        }
        a.prev = a.pos;
        a.fwd_prev = a.fwd;
        a.up_prev = a.up;
    }
    for (s.events[0..s.count], 0..) |e, i| {
        const id = s.tail -% s.count +% @as(u16, @intCast(i + 1));
        if (shared.net.newer(id, tail)) f.presentEvent(e);
    }
    tail = s.tail;
    for (&f.missiles, &s.missiles, 0..) |*m, *incoming, i| {
        if (s.lane == 3 or i % 3 == s.lane) m.* = incoming.*;
    }
}

pub fn tick(g: *Game) f32 {
    const f = &mode.fight;
    const order = mode.me().order;
    command.order = order;
    if (order.missile) command.taps ^= 1;
    if (order.flare) command.taps ^= 2;
    if (order.next) command.taps ^= 4;
    if (order.missile or order.flare or order.next) until_send = 0;
    if (changed) {
        changed = false;

        if (felled(&states[newest])) |slot| if (@import("killcam.zig").gripOnline(g, slot)) {
            waiting = states[newest];

            return 0;
        };

        apply(g, f, &states[newest]);
    }
    if (!have or gap > 0.3) return 0;
    gap += jf.tick;
    const speed = mode.me().fly.speed;
    f.present(jf.tick);
    for (&f.fighters, &correction) |*p, *delta| {
        if (!p.active or !p.alive) continue;
        const shift = delta.scale(0.36);
        p.fly.pos = p.fly.pos.add(shift);
        delta.* = delta.sub(shift);
    }

    return mode.me().fly.speed - speed;
}

pub fn frame(_: *Game, dt: f32) void {
    if (!mode.active) return;
    until_send -= dt;
    if (until_send > 0) return;
    until_send = @max(0, until_send + 1.0 / 30.0);
    command.kind = mode.fight.setup.kind;
    command.seq +%= 1;
    net.jetSend(command);
}
