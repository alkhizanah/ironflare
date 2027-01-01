const std = @import("std");
const math = @import("math.zig");
const rules = @import("swordroom.zig");

const Vec3 = math.Vec3;
const Act = rules.Act;
const Button = rules.Button;
const tick = rules.tick;

pub const Level = enum(u8) { easy, normal, hard };

const Skill = struct {
    react: f32,
    guards: f32,
    perfect: f32,
    dodges: f32,
    wary: f32,
    rest: [2]f32,
    chain: f32,
    feint: f32,
    punish: f32,
    special: f32,
};

fn skill(l: Level) Skill {
    return switch (l) {
        .easy => .{ .react = 0.36, .guards = 0.46, .perfect = 0.03, .dodges = 0.35, .wary = 0.2, .rest = .{ 0.9, 2 }, .chain = 0.45, .feint = 0.03, .punish = 0.45, .special = 0 },
        .normal => .{ .react = 0.25, .guards = 0.72, .perfect = 0.12, .dodges = 0.65, .wary = 0.32, .rest = .{ 0.5, 1.3 }, .chain = 0.68, .feint = 0.12, .punish = 0.8, .special = 0.2 },
        .hard => .{ .react = 0.17, .guards = 0.68, .perfect = 0.26, .dodges = 0.88, .wary = 0.36, .rest = .{ 0.25, 0.8 }, .chain = 0.84, .feint = 0.24, .punish = 1, .special = 0.32 },
    };
}

const Step = enum { circle, hold, in, out };

const Answer = enum { none, block, perfect, dodge, trade };

pub const Brain = struct {
    level: Level = .normal,
    random: std.Random.DefaultPrng = .init(1),
    seen: u8 = 0,
    react: f32 = 0,
    answer: Answer = .none,
    pending: bool = false,
    tap: u8 = 0,
    tap_t: f32 = 0,
    rest: f32 = 0.6,
    step: Step = .circle,
    step_t: f32 = 0,
    idle: bool = true,
    side: f32 = 1,
    pace: f32 = 0.6,
    range: f32 = 2.8,
    block_t: f32 = 0,
    block_wait: f32 = 0,
    charge_t: f32 = 0,
    charge_to: f32 = 0,
    feints: bool = false,
    cuts: u8 = 0,
    pressed: u8 = 255,
    dodge: [2]f32 = .{ 0, -1 },
    dodge_t: f32 = 0,
    foe_blocks: f32 = 0,
    lunge: bool = false,
    slams: bool = false,

    pub fn init(level: Level, seed: u64) Brain {
        return .{ .level = level, .random = .init(seed) };
    }

    fn roll(b: *Brain) f32 {
        return b.random.random().float(f32);
    }

    fn between(b: *Brain, r: [2]f32) f32 {
        return std.math.lerp(r[0], r[1], b.roll());
    }

    fn pause(b: *Brain, s: Skill) f32 {
        const luck = b.roll();

        if (luck < 0.24) return b.between(.{ 0.08, 0.35 });
        if (luck < 0.76) return b.between(s.rest);

        return b.between(.{ s.rest[1], s.rest[1] + 1.5 });
    }

    fn part(b: *Brain, reach: f32) void {
        if (b.roll() < 0.55) return;

        b.step = .out;
        b.step_t = b.between(.{ 0.5, 0.9 });
        b.range = reach + b.between(.{ 0.6, 1.4 });
        b.pace = 0.5;
        b.rest = @max(b.rest, b.step_t + b.between(.{ 0, 1.2 }));
    }

    fn tread(b: *Brain, o: *const rules.Fighter, right: Vec3, reach: f32) void {
        const before = b.step;
        const luck = b.roll();

        b.step = if (before == .in) .out else if (luck < 0.6) .circle else if (luck < 0.82) .in else if (luck < 0.93) .out else .hold;

        if (b.step == .hold and before == .hold) b.step = .circle;

        const drift = o.flat.dot(right);

        if (@abs(drift) > 0.7 and b.roll() < 0.75) b.side = if (drift > 0) -1 else 1 else if (b.roll() < 0.38) b.side = -b.side;

        switch (b.step) {
            .circle => {
                b.step_t = b.between(.{ 1.1, 3 });
                b.range = reach + b.between(.{ 0.35, 1.2 });
                b.pace = b.between(.{ 0.56, 0.82 });
            },
            .hold => {
                b.step_t = b.between(.{ 0.2, 0.45 });
                b.pace = 0;
            },
            .in => {
                b.step_t = b.between(.{ 0.35, 0.6 });
                b.range = reach - 0.15;
                b.pace = 0.35;

                if (b.roll() < 0.4) b.rest = @min(b.rest, 0.3);
            },
            .out => {
                b.step_t = b.between(.{ 0.45, 0.9 });
                b.range = reach + b.between(.{ 1.2, 1.9 });
                b.pace = 0.45;
            },
        }
    }

    fn hit(b: *Brain, button: u8) void {
        b.tap = button;
        b.tap_t = 0.05;
    }

    pub fn think(b: *Brain, m: *const rules.Match, slot: usize) rules.Input {
        const f = &m.fighters[slot];
        const s = skill(b.level);

        b.tap_t -= tick;
        b.rest -= tick;
        b.step_t -= tick;
        b.block_t -= tick;
        b.block_wait -= tick;
        b.dodge_t -= tick;

        if (f.foe == rules.none or !f.alive()) {
            if (!f.alive()) return .{};
            var closest: f32 = std.math.inf(f32);
            var bearing = f.yaw;
            for (&m.fighters, 0..) |*other, j| {
                if (j == slot or !other.alive()) continue;
                const delta = other.body.pos.sub(f.body.pos);
                const distance = delta.flatLength();
                if (distance >= closest) continue;
                closest = distance;
                bearing = std.math.atan2(delta.x, delta.z);
            }

            return .of(0, if (std.math.isFinite(closest) and closest > 2) 1 else 0, bearing, 0);
        }

        const o = &m.fighters[f.foe];
        const to = o.body.pos.sub(f.body.pos);
        const far = to.flatLength();
        const yaw = std.math.atan2(to.x, to.z);
        const reach = f.spacing() + 0.75;
        const right = math.flatDir(yaw).cross(math.up);

        if (f.act == .idle and !b.idle and b.cuts == 0) b.part(reach);
        if (b.step_t <= 0) b.tread(o, right, reach);

        b.idle = f.act == .idle;

        b.foe_blocks += ((if (o.act.guards()) @as(f32, 1) else 0) - b.foe_blocks) * 0.02;
        b.watch(o, far, s);

        const crowd = nearby(m, slot);

        var ahead: f32 = std.math.clamp((far - b.range) * 1.6, -0.75, 1);
        var side = b.side * b.pace;
        var held: u8 = 0;

        if (m.phase != .fight) return .of(0, 0, yaw, 0);

        const open = o.act.helpless() and o.act != .hurt and o.act != .fall;

        if (b.react <= 0 and b.pending) b.reply(o, far);

        if (open and far < 4.5 and b.charge_t <= 0 and !f.act.helpless()) {
            ahead = if (far > reach - 0.4) 1 else 0;
            side = 0;

            if (b.pressed != o.serial and far < reach + 0.4) {
                b.pressed = o.serial;
                b.cuts = if (b.roll() < s.punish) 3 else 0;
                if (o.act == .broken and b.roll() < s.punish + 0.15) b.cuts = 1;
                b.rest = 0.1;
                b.block_t = 0;
            }
        }

        if (f.act == .idle and b.cuts == 0 and b.rest <= 0 and b.block_t <= 0 and !o.sheltered()) {
            if (crowd >= 2 and f.affords(.spincut) and b.roll() < s.special * 1.6) {
                b.hit(Button.special);
                b.rest = b.pause(s);

                return .of(0, 0, yaw, Button.special);
            }

            b.commit(f, o, far, reach, s);
        }

        if (b.lunge and f.act == .dodge and f.t > 0.11) {
            b.lunge = false;
            b.hit(Button.attack);
        }

        if (b.slams and !f.body.grounded and f.body.vel.y < 4) {
            b.slams = false;
            b.hit(Button.special);
        }

        if (f.act.helpless()) {
            b.lunge = false;
            b.slams = false;
        }

        if (b.cuts > 0) {
            ahead = if (far > reach - 0.3) 1 else 0;
            side *= 0.2;

            const spec = rules.spec(f.kit, f.act);
            const ready = if (f.act == .idle or f.act.guards()) far < reach + 0.5 else f.act.cuts() and f.t > spec.chain - 0.12 and f.t < spec.chain + 0.1;

            if (f.act == .idle and f.run and far < 4.4 and far > 2.6 and b.tap_t <= -0.05) {
                b.hit(Button.attack);
                b.cuts = 1;
            } else if (ready and b.tap_t <= -0.05) {
                b.hit(Button.attack);
                b.cuts -= 1;
                if (b.cuts == 0) b.rest = b.pause(s) + 0.4;
            }

            if (f.act.helpless()) {
                b.cuts = 0;
                b.rest = b.pause(s) * 0.5;
            }
        }

        if (b.charge_t > 0) {
            b.charge_t -= tick;
            held |= Button.heavy;
            ahead = if (far > reach - 0.3) 0.9 else 0;
            side *= 0.3;

            if (f.act.helpless()) b.charge_t = 0;

            if (b.charge_t <= 0 and b.feints and f.act == .charge) {
                held &= ~Button.heavy;
                b.hit(Button.dodge);
                b.dodge = .{ b.side, 0.4 };
                b.dodge_t = 0.1;
                b.rest = 0.3;
                b.cuts = 2;
            }
        }

        if (b.block_t > 0) {
            held |= Button.block;
            ahead *= 0.4;
        }

        if (b.tap_t > 0) held |= b.tap;
        if (b.tap_t > 0 and b.tap == Button.special and f.body.grounded and b.dodge_t <= 0) ahead = @max(ahead, 0.8);

        if (b.dodge_t > 0) {
            side = b.dodge[0];
            ahead = b.dodge[1];
        }

        return .of(side, ahead, yaw, held);
    }

    fn watch(b: *Brain, o: *const rules.Fighter, far: f32, s: Skill) void {
        b.react -= tick;

        if (o.serial == b.seen) return;

        b.seen = o.serial;
        b.pending = false;

        if (!(o.act.strikes() or o.act == .charge) or far > 5) return;

        if (b.block_t > 0.05 and !o.red and o.act.cuts() and o.act != .heavy and b.roll() < s.guards + 0.25) {
            b.block_t = @max(b.block_t, 0.5);

            return;
        }

        b.pending = true;
        b.react = s.react * (0.75 + 0.5 * b.roll());

        const luck = b.roll();

        b.answer = switch (o.act) {
            .charge => .none,
            .heavy, .slam => if (luck < s.dodges) .dodge else .none,
            .bash => if (luck < s.dodges * 0.7) .dodge else .none,
            else => if (luck < s.perfect) .perfect else if (luck < s.perfect + s.guards * 0.72) .block else if (luck < s.perfect + s.guards) .dodge else if (luck > 0.95) .trade else .none,
        };

        if (o.act == .charge) {
            b.react += 0.12;
            b.answer = if (luck < s.dodges * 0.4) .trade else .none;
        }

        if (o.act == .heavy and o.red) b.react *= 0.35;
    }

    fn reply(b: *Brain, o: *const rules.Fighter, far: f32) void {
        const spec = rules.spec(o.kit, o.act);
        const due = spec.aim - o.t;

        if (o.act == .charge) {
            b.pending = false;
            if (b.answer == .trade and far < 2.8) b.cuts = 1;

            return;
        }

        switch (b.answer) {
            .none => b.pending = false,
            .block => {
                b.pending = false;
                b.cuts = 0;
                b.charge_t = 0;
                b.block_t = 0.45 + 0.4 * b.roll();
            },
            .perfect => {
                if (due > 0.12) return;

                b.pending = false;
                b.cuts = 0;
                b.block_t = 0.22;
            },
            .dodge => {
                if (due > 0.16) return;

                b.pending = false;
                b.cuts = 0;
                b.charge_t = 0;
                b.block_t = 0;
                b.hit(Button.dodge);
                b.dodge_t = 0.1;
                b.dodge = if (b.roll() < 0.4) .{ 0, -1 } else .{ b.side, 0.15 };
                b.rest = 0.15;
            },
            .trade => {
                b.pending = false;
                b.cuts = 1;
            },
        }
    }

    fn nearby(m: *const rules.Match, slot: usize) usize {
        var n: usize = 0;

        for (&m.fighters, 0..) |*o, i| {
            if (i != slot and o.alive() and o.body.pos.sub(m.fighters[slot].body.pos).flatLength() < 2.2) n += 1;
        }

        return n;
    }

    fn trick(b: *Brain, f: *const rules.Fighter, far: f32, reach: f32) bool {
        if (far > 3 and far < 6.2 and f.affords(.dashcut)) {
            b.hit(Button.dodge);
            b.dodge = .{ 0, 1 };
            b.dodge_t = 0.2;
            b.lunge = true;

            return true;
        }

        if (far > 2.4 and far < 4.6 and f.affords(.slam)) {
            b.hit(Button.jump);
            b.slams = true;

            return true;
        }

        if (far < reach + 0.3 and f.affords(.risecut)) {
            b.hit(Button.special);
            b.cuts = 0;

            return true;
        }

        return false;
    }

    fn commit(b: *Brain, f: *const rules.Fighter, o: *const rules.Fighter, far: f32, reach: f32, s: Skill) void {
        const pick = b.roll();

        b.rest = b.pause(s);

        if (far < 3.2 and pick < s.wary) {
            if (b.block_wait <= 0) b.block_t = b.between(.{ 0.35, 0.9 });

            b.block_wait = 1.2;

            return;
        }

        if (b.roll() < s.special and b.trick(f, far, reach)) {
            b.rest += 0.8;

            return;
        }

        if (o.act.guards() and far < reach + 0.6 and pick < s.wary + 0.35) {
            if (b.roll() < 0.6) return b.hit(Button.bash);

            b.charge_t = b.between(.{ 0.75, 0.88 });
            b.feints = false;

            return;
        }

        if (pick > 1 - s.feint) {
            b.charge_t = b.between(.{ 0.3, 0.55 });
            b.feints = true;

            return;
        }

        if (pick > 0.84 - s.feint) {
            b.charge_t = b.between(.{ 0.3, 0.86 });
            b.feints = false;

            return;
        }

        if (far > 2.6 and far < 4 and pick > 0.78 - s.feint) {
            b.hit(Button.jump);
            b.cuts = 1;

            return;
        }

        b.cuts = 1;

        while (b.cuts < 4 and b.roll() < s.chain) b.cuts += 1;
    }
};

const Result = struct { wins: [2]u32 = .{ 0, 0 }, ticks: u32 = 0, rounds: u32 = 0, kinds: [15]u32 = @splat(0), stuck: u32 = 0 };

fn play(levels: [2]Level, kits: [2]rules.Kit, seed: u64) Result {
    const ground = @import("terrain.zig").height(0, 0);
    var m = rules.Match.init(.duel, .{ .at = .{ .y = ground } });
    var brains = [2]Brain{ .init(levels[0], seed), .init(levels[1], seed ^ 0x9e37) };
    var in: [rules.max_fighters]rules.Input = @splat(.{});
    var out: Result = .{};
    var read: u16 = 0;

    for (kits, 0..) |k, i| m.seat(i, k, 0, true);

    m.begin();

    while (m.phase != .done and out.ticks < 60 * 900) : (out.ticks += 1) {
        for (&brains, 0..) |*b, i| in[i] = b.think(&m, i);

        m.step(&in, &.{});

        while (read != m.total) : (read +%= 1) out.kinds[@backingInt(m.events[read % rules.event_ring].kind)] += 1;
    }

    out.wins = .{ m.fighters[0].wins, m.fighters[1].wins };
    out.rounds = m.round;

    return out;
}

const chatty = false;

test "sword bots: every pairing finishes and better bots win more" {
    const pairs = [_][2]Level{ .{ .easy, .easy }, .{ .normal, .normal }, .{ .hard, .hard }, .{ .hard, .normal }, .{ .normal, .easy }, .{ .hard, .easy } };

    for (pairs, 0..) |p, n| {
        var sum: Result = .{};

        for (0..24) |i| {
            const swap = i & 1 == 1;
            const kits: [2]rules.Kit = if (i & 2 == 0) .{ .shield, .shield } else .{ .shield, .long };
            const r = play(if (swap) .{ p[1], p[0] } else p, kits, i * 77 + 5);

            try std.testing.expectEqual(rules.duel_goal, @max(r.wins[0], r.wins[1]));

            sum.wins[0] += r.wins[@intFromBool(swap)];
            sum.wins[1] += r.wins[@intFromBool(!swap)];
            sum.ticks += r.ticks;
            sum.rounds += r.rounds;

            for (&sum.kinds, r.kinds) |*a, b| a.* += b;
        }

        if (chatty) {
            const rounds: f32 = @floatFromInt(sum.rounds);

            std.debug.print("{s} {s}: rounds {d}:{d}, {d:.1} s a round;", .{ @tagName(p[0]), @tagName(p[1]), sum.wins[0], sum.wins[1], @as(f32, @floatFromInt(sum.ticks)) / 60 / rounds });

            for (sum.kinds, 0..) |k, i| std.debug.print(" {s} {d:.1}", .{ @tagName(@as(rules.Kind, @fromBackingInt(@intCast(i)))), @as(f32, @floatFromInt(k)) / rounds });

            std.debug.print("\n", .{});
        }

        if (n >= 3) try std.testing.expect(sum.wins[0] > sum.wins[1]);
    }
}

test "sword bots: circle each other between exchanges and never attack in rhythm" {
    const ground = @import("terrain.zig").height(0, 0);
    var m = rules.Match.init(.duel, .{ .at = .{ .y = ground } });
    var brains = [2]Brain{ .init(.normal, 11), .init(.normal, 29) };
    var in: [rules.max_fighters]rules.Input = @splat(.{});
    var apart: u32 = 0;
    var still: u32 = 0;
    var turned: f32 = 0;
    var angle: f32 = 0;
    var starts: [64]u32 = undefined;
    var n: usize = 0;
    var serial: u8 = 0;

    for (0..2) |i| m.seat(i, if (i == 0) .shield else .long, 0, true);

    m.begin();

    for (0..60 * 60) |t| {
        for (&brains, 0..) |*b, i| in[i] = b.think(&m, i);

        m.step(&in, &.{});

        const a = &m.fighters[0];
        const o = &m.fighters[1];
        const to = o.body.pos.sub(a.body.pos);
        const now = std.math.atan2(to.x, to.z);

        if (m.phase == .fight and a.act == .idle and o.act == .idle and to.flatLength() > 2.2) {
            apart += 1;
            if (a.flat.length() < 0.4 and o.flat.length() < 0.4) still += 1;
            turned += @abs(rules.wrap(now - angle));
        }

        angle = now;

        if (a.serial != serial) {
            serial = a.serial;
            if ((a.act.cuts() or a.act == .charge) and n < starts.len) {
                starts[n] = @intCast(t);
                n += 1;
            }
        }
    }

    if (chatty) std.debug.print("apart {d:.1} s, still {d}%, turned {d:.1} turns, {d} attacks\n", .{ @as(f32, @floatFromInt(apart)) / 60, still * 100 / @max(apart, 1), turned / std.math.tau, n });

    try std.testing.expect(apart > 300);
    try std.testing.expect(still * 8 < apart);
    try std.testing.expect(turned > std.math.tau);

    var short: u32 = 0;
    var long: u32 = 0;

    for (starts[1..n], starts[0 .. n - 1]) |b, a| {
        if (b - a < 50) short += 1;
        if (b - a > 130) long += 1;
    }

    try std.testing.expect(short > 2 and long > 2);
}
