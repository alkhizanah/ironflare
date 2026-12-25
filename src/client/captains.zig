const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const ships = @import("ships.zig");
const battle = @import("battle.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const game_mod = @import("game.zig");

const rules = shared.ship;
const guided = shared.guided;
const math = shared.math;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;
const you = game_mod.you;

const Captain = struct {
    bot: ?u8 = null,
    called: ?u8 = null,
    call: f32 = 1,
    aboard: f32 = 0,
    think: f32 = 0,
    look: f32 = 0,
    prey: guided.Target = .none,
    foot: ?u8 = null,
    seen: bool = false,
    miss: Vec3 = .{},
    burst: f32 = 0,
    rest: f32 = 2,
    missile: f32 = 10,
    goal: ?Vec3 = null,
    goal_left: f32 = 0,
    heading: f32 = 0,
    hand: f32 = 1,
    slow: f32 = 0,
    blocked: bool = false,
    back: f32 = 0,
    order: rules.Tick = .{},
};

const walk_reach: f32 = 320;
const call_most: f32 = 75;
const lock_need: f32 = 3;
const spread: f32 = 0.055;
const turns = [_]f32{ 0, 0.35, -0.35, 0.7, -0.7, 1.1, -1.1, 1.6, -1.6, 2.2, -2.2, std.math.pi };

pub var on = true;
pub var crew: [ships.count]Captain = @splat(.{});

pub fn clear() void {
    crew = @splat(.{});
}

pub fn manned(i: usize) bool {
    return crew[i].bot != null;
}

pub fn slotOf(i: usize) u8 {
    return crew[i].bot orelse you;
}

pub fn order(i: usize) rules.Tick {
    return crew[i].order;
}

pub fn carries(bot: usize) bool {
    for (crew) |c| {
        if (c.bot) |b| if (b == bot) return true;
    }

    return false;
}

pub fn sit(g: *Game) void {
    for (&crew, 0..) |*c, i| {
        const b = &g.bots.items[c.bot orelse continue];

        b.prev = b.body.pos;
        b.body.pos = ships.ships[i].pos.add(.{ .y = 1.4 });
        b.body.vel = ships.ships[i].vel();
        b.body.grounded = true;
        b.yaw = ships.ships[i].yaw;
        b.input = .{ .yaw = b.yaw };
    }
}

pub fn board(g: *Game, i: usize, bot: u8) void {
    const b = &g.bots.items[bot];

    crew[i] = .{ .bot = bot, .heading = ships.ships[i].yaw, .hand = if (g.rand() < 0.5) 1 else -1 };
    b.riding = true;
    b.seat = null;
    b.input = .{};
}

fn leave(g: *Game, i: usize) void {
    const slot = crew[i].bot orelse return;
    const b = &g.bots.items[slot];

    crew[i] = .{ .call = 45 };
    b.riding = false;

    if (ships.landing(ships.ships[i])) |spot| {
        b.body = shared.movement.Player.spawn(spot);
        b.prev = spot;
    } else battle.rescue(g, slot);
}

pub fn sink(g: *Game, i: usize, from: Vec3) void {
    const slot = crew[i].bot orelse return;

    leave(g, i);

    if (arms.by == you) g.damageBot(slot, 65, from, false) else g.botHurtBot(slot, 65, arms.by);
}

fn whereBot(g: *const Game, slot: u8) ?Vec3 {
    if (slot == you) return if (g.dead <= 0) g.player.pos else null;

    const b = g.bots.items[slot];

    return if (b.alive()) b.body.pos else null;
}

fn walking(g: *const Game, slot: usize) bool {
    const b = g.bots.items[slot];

    return b.alive() and !b.remote and !b.riding and !battle.carried(slot) and battle.state.souls[slot].stage == .ground;
}

fn recruit(g: *Game, i: usize, dt: f32) void {
    const c = &crew[i];
    const s = ships.ships[i];

    c.call -= dt;

    if (c.called) |slot| {
        const soul = &battle.state.souls[slot];

        if (!walking(g, slot) or c.call <= 0 or soul.errand == .run) {
            c.called = null;
            c.call = 20;

            return;
        }

        if (ships.gap(s, g.bots.items[slot].body.pos) < ships.boarding(s) + 2) return board(g, i, slot);

        if (c.goal == null) return;

        soul.errand = .roam;
        soul.item = battle.loot_most;
        soul.lost = 0;
        soul.goal = c.goal.?;

        return;
    }

    if (c.call > 0) return;

    c.call = 1.5 + g.rand();

    const spot = ships.landing(s) orelse return;

    if (!battle.state.storm.now().next.holds(spot.x, spot.z)) return;

    var best = walk_reach;

    for (g.bots.items, 0..) |b, k| {
        if (k >= you or !walking(g, k) or b.weapon == shared.weapons.knife or picked(k)) continue;

        const d = b.body.pos.sub(spot).flatLength();

        if (d > best) continue;

        best = d;
        c.called = @intCast(k);
    }

    if (c.called == null) return;

    c.goal = spot;
    c.call = call_most;
}

fn picked(slot: usize) bool {
    for (crew) |c| {
        if (c.called) |k| if (k == slot) return true;
    }

    return false;
}

fn pilotOf(t: guided.Target) ?u8 {
    return switch (t) {
        .jet => |k| if (air.seat == k) you else null,
        .ship => |k| if (ships.seat == k) you else crew[k].bot,
        .vehicle => |k| if (samtruck.seat) |n| (if (guided.same(arms.truckTarget(n), t)) you else null) else if (driving.seat != null and driving.seat.? == k) you else null,
        else => null,
    };
}

fn worth(t: guided.Target) f32 {
    return switch (t) {
        .ship => 1,
        .jet => 0.75,
        else => 0.6,
    };
}

fn choose(g: *Game, i: usize) void {
    const c = &crew[i];
    const s = ships.ships[i];
    const slot = c.bot.?;
    const from = ships.bridge(s);
    const was = c.prey;
    var best: f32 = 0;

    c.prey = .none;
    c.foot = null;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = pilotOf(t) orelse continue;

        if (who == slot or battle.mates(who, slot) or guided.same(t, .{ .ship = @intCast(i) })) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const score = worth(t) * (1 - p.distance(from) / 950) + (if (guided.same(was, t)) @as(f32, 0.1) else 0);

        if (score <= best) continue;

        best = score;
        c.prey = t;
    }

    if (c.prey == .none) {
        var near: f32 = if (s.spec().big) 420 else 230;

        for (0..you + 1) |k| {
            const who: u8 = @intCast(k);

            if (who == slot or battle.mates(who, slot) or (who != you and !walking(g, who)) or (who == you and (battle.state.souls[you].stage != .ground or air.flying()))) continue;

            const p = whereBot(g, who) orelse continue;
            const d = p.distance(from);

            if (d > near or !arms.sees(from, p.add(.{ .y = 1.2 }))) continue;

            near = d;
            c.foot = who;
        }
    }

    const p = aimed(g, c.*) orelse {
        c.seen = false;

        return;
    };

    c.seen = arms.sees(from, p);
    c.miss = vec(g.rand() - 0.5, (g.rand() - 0.5) * 0.4, g.rand() - 0.5).scale(2 * spread * p.distance(from));
}

fn aimed(g: *const Game, c: Captain) ?Vec3 {
    if (c.foot) |who| return (whereBot(g, who) orelse return null).add(.{ .y = 0.9 });

    return arms.targetPos(g, c.prey);
}

fn motion(g: *const Game, c: Captain) Vec3 {
    if (c.foot) |who| return if (who == you) g.player.vel else g.bots.items[who].body.vel;

    return arms.targetVel(g, c.prey);
}

fn open(i: usize, yaw: f32) bool {
    const s = ships.ships[i];
    const long = s.spec().length;
    const ground: ships.Ground = .{ .me = i };
    const w = ground.water();
    const f = vec(@sin(yaw), 0, @cos(yaw));

    for ([_]f32{ 0.4, 0.75, 1.1, 1.5, 1.9, 2.3 }) |k| {
        const p = s.pos.add(f.scale(k * (long + 14 + @abs(s.ahead) * 1.1)));

        if (w.depth(w.ctx, p.x, p.z) < s.spec().draft + 1 or !w.free(w.ctx, p.add(.{ .y = 0.8 }))) return false;

        for (ships.ships, 0..) |o, n| {
            if (n != i and o.active and o.pos.sub(p).flatLength() < (o.spec().length + s.spec().beam) * 0.55 + 6) return false;
        }
    }

    return true;
}

fn roam(g: *Game, i: usize) ?Vec3 {
    const s = ships.ships[i];
    const ring = battle.state.storm.now().next;

    for (0..14) |_| {
        const turn = g.rand() * std.math.tau;
        const out = @sqrt(g.rand()) * ring.r * 0.9;
        const at = vec(ring.x + @sin(turn) * out, 0, ring.z + @cos(turn) * out);
        const d = at.sub(s.pos).flatLength();

        if (d > 1100 or ships.levelAt(at.x, at.z) - terrain.height(at.x, at.z) < s.spec().draft + 5) continue;

        return at;
    }

    return null;
}

fn wanted(g: *Game, i: usize, dt: f32) ?f32 {
    const c = &crew[i];
    const s = ships.ships[i];
    const big = s.spec().big;
    const now = battle.state.storm.now();
    const outside = now.next.past(s.pos.x, s.pos.z) > -15 and (now.closing or now.left < 40);

    c.goal_left -= dt;

    if (!outside) if (aimed(g, c.*)) |p| {
        const to = p.sub(s.pos);
        const d = to.flatLength();
        const face = std.math.atan2(to.x, to.z);
        const keep: f32 = if (big) 260 else 120;

        return if (d > keep * 1.3) face else if (d < keep * 0.65) face + 2.3 * c.hand else face + 1.45 * c.hand;
    };

    if (c.goal == null or c.goal_left <= 0 or c.goal.?.sub(s.pos).flatLength() < s.spec().length + 25) {
        c.goal = roam(g, i);
        c.goal_left = 50;
    }

    if (c.goal == null and outside) return null;

    const goal = c.goal orelse vec(now.next.x, 0, now.next.z);
    const to = goal.sub(s.pos);

    return std.math.atan2(to.x, to.z);
}

fn steer(g: *Game, i: usize, dt: f32) void {
    const c = &crew[i];
    const s = ships.ships[i];

    c.look -= dt;

    if (c.look <= 0) {
        c.look = 0.3;

        const want = wanted(g, i, 0.3) orelse return leave(g, i);
        var pick: ?f32 = null;

        for (turns) |t| {
            if (!open(i, want + t * c.hand)) continue;

            pick = want + t * c.hand;

            break;
        }

        c.heading = pick orelse want;
        c.blocked = !open(i, s.yaw);
    }

    c.slow = if (@abs(s.ahead) < 0.7) c.slow + dt else 0;

    if (c.slow > 5 or (s.aground() and c.back <= 0 and c.slow > 1.5)) {
        c.back = 5;
        c.slow = 0;
        c.hand = -c.hand;
    }

    if (c.back > 0) {
        c.back -= dt;
        c.order = .{ .ahead = -1, .turn = 0.5 * c.hand };

        return;
    }

    const off = rules.wrap(c.heading - s.yaw);

    if (c.blocked and @abs(off) > 0.2) {
        c.slow = 0;
        c.order = .{ .ahead = if (s.ahead > 0.8) -0.7 else 0.02, .turn = std.math.clamp(-off * 1.7, -1, 1) };

        return;
    }

    c.order = .{ .ahead = if (@abs(off) > 1.4) 0.4 else if (@abs(off) > 0.7) 0.6 else 0.85, .turn = std.math.clamp(-off * 1.7, -1, 1) };
}

fn fight(g: *Game, i: usize, dt: f32) void {
    const c = &crew[i];
    const s = &ships.ships[i];

    c.rest -= dt;
    c.missile -= dt;

    const spot = aimed(g, c.*) orelse {
        s.lock = .{};

        return;
    };
    const d = spot.distance(ships.bridge(s.*));
    const at = spot.add(motion(g, c.*).scale(ships.shellTime(s.*, d))).add(c.miss);

    c.miss = c.miss.scale(@exp(-dt * 0.35));
    ships.point(s, at, dt);

    if (c.burst > 0) {
        c.burst -= dt;

        if (c.burst <= 0) c.rest = if (s.spec().big) 1.4 + 1.6 * g.rand() else 1 + 1.4 * g.rand();
    } else if (c.rest <= 0 and c.seen and d < @as(f32, if (s.spec().big) 700 else 260)) c.burst = if (s.spec().big) 3.6 else 0.9 + 0.7 * g.rand();

    if (c.burst > 0 and c.seen) ships.fire(g, i, at);

    const lockable = c.foot == null and c.seen and ships.fair(s.*, g, c.prey);

    guided.lockStep(&s.lock, if (lockable) c.prey else null, lock_need, dt);

    if (c.missile > 0 or !s.lock.full) return;

    ships.launch(g, i);
    c.missile = 14 + 7 * g.rand();
}

pub fn step(g: *Game, dt: f32) void {
    if (!on or !battle.active() or !battle.playing(g)) return;

    for (&crew, 0..) |*c, i| {
        const s = ships.ships[i];

        if (!s.alive() or ships.seat == i) {
            if (c.bot == null) c.* = .{ .call = 6 };

            continue;
        }

        const slot = c.bot orelse {
            recruit(g, i, dt);

            continue;
        };

        if (!g.bots.items[slot].alive()) {
            g.bots.items[slot].riding = false;
            c.* = .{ .call = 30 };

            continue;
        }

        c.aboard += dt;
        c.think -= dt;

        if (c.think <= 0) {
            c.think = 0.6 + 0.3 * g.rand();
            choose(g, i);
        }

        steer(g, i, dt);

        if (c.bot != null) fight(g, i, dt);
    }
}
