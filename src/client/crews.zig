const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const carguns = @import("carguns.zig");
const driving = @import("driving.zig");
const captains = @import("captains.zig");
const jetarms = @import("jetarms.zig");
const lava = @import("lava.zig");
const samtruck = @import("samtruck.zig");
const game_mod = @import("game.zig");

const guided = shared.guided;
const math = shared.math;
const movement = shared.movement;
const terrain = shared.terrain;
const vehicle = shared.vehicle;
const world = shared.world;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;
const you = game_mod.you;

pub const Class = enum { jet, truck, car };
const Phase = enum { taxi, roll, climb, hunt, away, rejoin };

const fight_far: f32 = 420;
const car_lock: f32 = 420;
const car_gun: f32 = 170;
const cruise: f32 = 170;
const gun_far: f32 = 760;
const lock_far: f32 = 1150;
const duel_lock_far: f32 = 880;
const lock_need: f32 = 1.8;
const missile_gap: f32 = 12;
const gun_wide: f32 = 0.024;
const run_room: f32 = 900;

const Job = struct {
    bot: ?u8 = null,
    time: f32 = 0,
    phase: Phase = .taxi,
    phase_t: f32 = 0,
    think: f32 = 0,
    look: f32 = 0,
    prey: guided.Target = .none,
    mark: guided.Target = .none,
    foot: ?u8 = null,
    seen: bool = false,
    aim: Vec3 = .{},
    rest: f32 = 2,
    burst: f32 = 0,
    gun_aim: f32 = 0,
    held: f32 = 0,
    missile: f32 = 9,
    rocket: f32 = 4,
    flares: u8 = 2,
    flare: f32 = 0,
    goal: ?Vec3 = null,
    quarry: u8 = shared.battle.nobody,
    face: f32 = 0,
    hand: f32 = 1,
    lead: air.Lead = .{},
    wheel: vehicle.Input = .{},
    road: usize = 0,
    point: usize = 0,
    onward: bool = true,
    slow: f32 = 0,
    stuck: f32 = 0,
    loose: bool = false,
    haul: shared.samtruck.Input = .{},
    back: f32 = 0,
    road_check: f32 = 0,
    road_want: f32 = 0,
    road_turn: f32 = 0,
    road_blocked: bool = false,
    hit_by: ?u8 = null,
    hit_at: f32 = 0,
    rested: f32 = 0,
};

pub var on = true;
var jets: [air.crafts.len]Job = @splat(.{});
var trucks: [samtruck.count]Job = @splat(.{});
var cars: [vehicle.count]Job = @splat(.{});

pub fn clear() void {
    jets = @splat(.{});
    trucks = @splat(.{});
    cars = @splat(.{});
}

fn wrap(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}

fn job(class: Class, i: usize) *Job {
    return switch (class) {
        .jet => &jets[i],
        .truck => &trucks[i],
        .car => &cars[i],
    };
}

pub fn pilotOf(class: Class, i: usize) ?u8 {
    return job(class, i).bot;
}

pub fn lead(i: usize) ?air.Lead {
    return if (jets[i].bot != null) jets[i].lead else null;
}

pub const Attack = enum { locking, lining_up, firing };

pub fn jetAttack(i: usize, target: guided.Target) ?Attack {
    const j = &jets[i];

    if (j.bot == null or j.phase != .hunt or j.foot != null or !guided.same(j.prey, target)) return null;
    if (j.burst > 0) return .firing;
    if (j.held >= 0.35 and j.missile <= 0 and air.crafts[i].missiles > 0) return .locking;
    if (j.gun_aim >= 0.06) return .lining_up;
    return null;
}

pub fn wheel(i: usize) ?vehicle.Input {
    return if (cars[i].bot != null) cars[i].wheel else null;
}

pub fn haul(i: usize) ?shared.samtruck.Input {
    return if (trucks[i].bot != null) trucks[i].haul else null;
}

pub fn carries(bot: usize) bool {
    for ([_][]const Job{ &jets, &trucks, &cars }) |all| {
        for (all) |*j| if (j.bot) |b| if (b == bot) return true;
    }

    return false;
}

pub fn note(bot: usize) [:0]const u8 {
    for (&jets) |*j| if (j.bot != null and j.bot.? == bot) return switch (j.phase) {
        .taxi => "taxi",
        .roll => "roll",
        .climb => "climb",
        .hunt => if (j.prey != .none or j.foot != null) "attack" else "search",
        .away => "away",
        .rejoin => "rejoining",
    };

    for ([_][]const Job{ &trucks, &cars }) |all| for (all) |*j| if (j.bot != null and j.bot.? == bot) return if (j.back > 0) "reverse" else if (j.loose) "chase" else if (j.prey != .none or j.foot != null) "road, prey" else "road";

    return "";
}

pub fn evict(g: *Game, class: Class, i: usize) ?u8 {
    const bot = release(g, class, i) orelse return null;

    g.bots.items[bot].active = false;

    return bot;
}

pub fn board(g: *Game, class: Class, i: usize, bot: u8) void {
    const b = &g.bots.items[bot];
    const j = job(class, i);

    j.* = .{ .bot = bot, .hand = if (g.rand() < 0.5) 1 else -1 };
    b.riding = true;
    b.seat = null;
    b.input = .{};

    switch (class) {
        .jet => j.lead = .{ .yaw = air.crafts[i].yaw },
        .truck => joinRoad(j, samtruck.trucks[i].pos, samtruck.trucks[i].forward()),
        .car => {
            b.seat = @intCast(i);
            b.place = 0;
            g.vehicles[i].occupied = true;
            joinRoad(j, g.vehicles[i].pos, g.vehicles[i].forward());
        },
    }
}

fn release(g: *Game, class: Class, i: usize) ?u8 {
    const j = job(class, i);
    const bot = j.bot orelse return null;
    const b = &g.bots.items[bot];

    j.* = .{ .rested = if (class == .jet) 5 else 12 };
    b.riding = false;
    b.seat = null;

    if (class == .car) g.vehicles[i].occupied = false;

    return bot;
}

pub fn hit(class: Class, i: usize) void {
    const j = job(class, i);
    const bot = j.bot orelse return;

    if (bot == arms.by or arms.by == shared.battle.nobody) return;

    j.hit_by = arms.by;
    j.hit_at = j.time;
}

pub fn downed(g: *Game, class: Class, i: usize) void {
    const j = job(class, i);
    const bot = j.bot orelse return;
    const by = if (j.time - j.hit_at < 12) j.hit_by orelse bot else bot;
    const from = switch (class) {
        .jet => air.crafts[i].center(),
        .truck => samtruck.trucks[i].center(),
        .car => g.vehicles[i].center(),
    };

    _ = release(g, class, i);

    if (by == you) g.damageBot(bot, 1e6, from, false) else g.botHurtBot(bot, 1e6, by);
}

pub fn sit(g: *Game) void {
    for (&jets, 0..) |*j, i| if (j.bot) |b| place(g, b, air.crafts[i].center().sub(.{ .y = 0.9 }), air.crafts[i].vel, air.crafts[i].yaw);
    for (&trucks, 0..) |*j, i| if (j.bot) |b| place(g, b, samtruck.trucks[i].pos.add(.{ .y = 1.2 }), .{}, samtruck.trucks[i].yaw);

    for (cars[0..g.vehicles.len], 0..) |*j, i| if (j.bot) |b| {
        const v = g.vehicles[i];

        place(g, b, driving.seatPoint(v, 1, 0).sub(.{ .y = 0.9 }), v.forward().scale(v.speed), v.yaw);
    };
}

fn place(g: *Game, bot: u8, at: Vec3, vel: Vec3, yaw: f32) void {
    const b = &g.bots.items[bot];

    b.prev = b.body.pos;
    b.body.pos = at;
    b.body.vel = vel;
    b.body.grounded = true;
    b.yaw = yaw;
    b.input = .{ .yaw = yaw };
}

pub fn step(g: *Game, dt: f32) void {
    if (!on or !battle.active() or !battle.playing(g) or battle.holding()) return;

    for (&jets, 0..) |*j, i| if (ready(g, j, .jet, i, dt)) pilot(g, i, dt);
    for (&trucks, 0..) |*j, i| if (ready(g, j, .truck, i, dt)) gunner(g, i, dt);
    for (cars[0..g.vehicles.len], 0..) |*j, i| if (ready(g, j, .car, i, dt)) chauffeur(g, i, dt);
}

fn ready(g: *Game, j: *Job, class: Class, i: usize, dt: f32) bool {
    j.rested = @max(0, j.rested - dt);

    const bot = j.bot orelse return false;

    if (!g.bots.items[bot].alive()) {
        _ = release(g, class, i);

        return false;
    }

    j.time += dt;
    j.phase_t += dt;
    j.think -= dt;
    j.look -= dt;

    return true;
}

fn body(g: *const Game, who: u8) ?Vec3 {
    if (who == you) return if (g.dead <= 0) g.player.pos else null;

    const b = g.bots.items[who];

    return if (b.alive()) b.body.pos else null;
}

fn spotOf(g: *const Game, j: *const Job) ?Vec3 {
    if (j.foot) |who| return (body(g, who) orelse return null).add(.{ .y = 0.9 });

    return arms.targetPos(g, j.prey);
}

fn paceOf(g: *const Game, j: *const Job) Vec3 {
    if (j.foot) |who| return if (who == you) g.player.vel else g.bots.items[who].body.vel;

    return arms.targetVel(g, j.prey);
}

fn afoot(g: *const Game, who: u8) bool {
    if (who != you) return captains.walking(g, who);

    return !battle.sheltered() and battle.me().stage == .ground and g.dead <= 0 and !air.flying() and !driving.driving();
}

fn choose(g: *Game, i: usize) void {
    const j = &jets[i];
    const slot = j.bot.?;
    const from = air.crafts[i].center();
    const was = j.prey;
    var best: f32 = 0;

    j.prey = .none;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == slot or battle.mates(who, slot)) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const worth: f32 = switch (t) {
            .jet => 1,
            .ship => 1.15,
            else => 0.75,
        };
        const score = worth * (1 - p.distance(from) / 2200) + (if (guided.same(was, t)) @as(f32, 0.25) else 0);

        if (score <= best) continue;

        best = score;
        j.prey = t;
    }

    if (j.prey != .none) {
        if (!guided.same(was, j.prey)) {
            j.look = 0;
            j.gun_aim = 0;
            j.held = 0;
            j.burst = 0;
        }
        j.foot = null;

        return;
    }

    if (j.foot) |who| if (afoot(g, who)) if (body(g, who)) |p| if (p.distance(from) < 1300) return;

    j.foot = null;

    var near: f32 = 900;

    for (0..you + 1) |k| {
        const who: u8 = @intCast(k);

        if (who == slot or battle.mates(who, slot) or !afoot(g, who)) continue;

        const d = (body(g, who) orelse continue).distance(from) * (0.6 + 0.8 * g.rand());

        if (d > near) continue;

        near = d;
        j.foot = who;
    }
}

fn wander(g: *Game, from: Vec3) Vec3 {
    const m = shared.maps.battle.current() orelse return .{};
    const last: f32 = @floatFromInt(m.places.len -| 1);

    for (0..6) |_| {
        const p = m.places[@intFromFloat(@round(g.rand() * last))];
        const at = vec(p.x + (g.rand() - 0.5) * 160, 0, p.z + (g.rand() - 0.5) * 160);

        if (at.sub(from).flatLength() > 450) return at;
    }

    return .{};
}

fn turnTo(j: *Job, phase: Phase) void {
    j.gun_aim = 0;
    j.phase = phase;
    j.phase_t = 0;
}

fn above(a: air.Craft) f32 {
    const ahead = a.pos.add(a.vel.scale(2.2));

    return a.pos.y - @max(@max(terrain.height(a.pos.x, a.pos.z), terrain.height(ahead.x, ahead.z)), 0);
}

fn level(low: f32) f32 {
    return std.math.clamp((cruise - low) * 0.006, -0.25, 0.35);
}

fn takeOff(g: *Game, i: usize, strip: shared.maps.battle.Runway) void {
    const j = &jets[i];
    const a = &air.crafts[i];
    const along = math.flatDir(strip.yaw);
    const rel = a.pos.sub(vec(strip.x, 0, strip.z));
    const far = rel.x * along.x + rel.z * along.z;
    const across = vec(rel.x - along.x * far, 0, rel.z - along.z * far);

    if (a.grounded and j.time > 40) return recallFar(g, .jet, i);

    switch (j.phase) {
        .taxi => {
            j.lead = .{ .yaw = std.math.atan2(-across.x, -across.z), .throttle = 0.35, .pace = 11 };

            if (across.flatLength() > 21) return;

            j.face = if (far > 0) strip.yaw + std.math.pi else strip.yaw;
            turnTo(j, .roll);
        },
        .roll => {
            const off = @abs(wrap(j.face - a.yaw));

            j.lead = if (off > 0.12) .{ .yaw = j.face, .throttle = 0.35, .pace = 9 } else .{ .yaw = j.face, .pitch = if (a.speed > a.spec().stall * 1.25) 0.2 else 0, .throttle = 1 };

            if (!a.grounded) turnTo(j, .climb);
        },
        else => {
            j.lead = .{ .yaw = j.face, .pitch = 0.32, .throttle = 1 };

            if (above(a.*) > 95 or j.phase_t > 9) turnTo(j, .hunt);
        },
    }
}

fn pilot(g: *Game, i: usize, dt: f32) void {
    const j = &jets[i];
    const a = &air.crafts[i];

    if (!a.alive()) return;

    if (j.phase != .hunt and j.phase != .away and j.phase != .rejoin) {
        const m = shared.maps.battle.current() orelse return;

        return takeOff(g, i, m.runway orelse return);
    }

    if (j.think <= 0) {
        j.think = 0.7 + 0.3 * g.rand();
        choose(g, i);
    }

    j.flare = @max(0, j.flare - dt);

    if (arms.threat(i)) |t| if (t.distance < 600 and j.flares > 0 and j.flare <= 0) {
        j.flares -= 1;
        j.flare = 5;
        j.hand = -j.hand;
        jetarms.scatter(g, i);
        turnTo(j, .away);
    };

    const low = above(a.*);
    const target = spotOf(g, j);

    if (j.phase == .rejoin) {
        // Clear the merge and bank back while the other jet is still nearby.
        j.lead = .{ .yaw = j.face, .pitch = level(low), .throttle = 0.58 };
        const room = if (target) |p| p.distance(a.pos) else 1e9;
        if (j.phase_t < 1.6 and room < 440) return;
        turnTo(j, .hunt);
        return;
    }

    if (j.phase == .away) {
        const d = if (target) |p| p.distance(a.pos) else 1e9;

        if (j.phase_t <= dt) j.face = a.yaw + 0.9 * j.hand;

        j.lead = .{ .yaw = j.face, .pitch = if (low < 150) 0.42 else 0.05, .throttle = 1 };

        if (j.phase_t > 2.5 and (d > run_room or j.phase_t > 7)) turnTo(j, .hunt);

        return;
    }

    const p = target orelse {
        j.gun_aim = 0;
        if (j.goal == null or j.goal.?.sub(a.pos).flatLength() < 220 or j.phase_t > 40) {
            j.goal = wander(g, a.pos);
            j.phase_t = 0;
        }

        const to = j.goal.?.sub(a.pos);

        j.lead = .{ .yaw = std.math.atan2(to.x, to.z), .pitch = level(low), .throttle = 0.62 };

        return;
    };

    const flying = j.foot == null and j.prey == .jet and !air.crafts[j.prey.jet].grounded;
    const d = p.distance(a.center());
    const line = p.sub(a.center());
    const yaw = std.math.atan2(line.x, line.z);
    const pitch = std.math.atan2(line.y, line.flatLength());

    if (flying and d < 140) {
        j.hand = if (a.forward().cross(line).y < 0) 1 else -1;
        j.face = a.yaw + 0.85 * j.hand;
        j.burst = 0;
        j.held = 0;
        turnTo(j, .rejoin);
        return;
    }

    if (!flying and (d < 320 or low < 60)) {
        if (g.rand() < 0.5) j.hand = -j.hand;

        turnTo(j, .away);

        return;
    }

    j.lead = if (!flying and d > 820) .{ .yaw = yaw, .pitch = level(low), .throttle = 0.9 } else .{ .yaw = yaw, .pitch = std.math.clamp(pitch, -0.75, 0.6), .throttle = if (!flying) 0.6 else if (d < 220) 0.55 else 1 };

    if (j.look <= 0) {
        j.look = 0.25;
        j.seen = arms.sees(a.center(), p);
        j.aim = vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(d * gun_wide);
    }

    const facing = a.forward().dot(line.normalize());

    j.rest -= dt;
    j.missile -= dt;

    const lining_up = j.rest <= 0 and j.seen and d < gun_far and facing > 0.965;
    j.gun_aim = if (flying and lining_up) j.gun_aim + dt else 0;

    if (j.burst > 0) {
        j.burst -= dt;

        if (j.burst <= 0) j.rest = 0.8 + 1.2 * g.rand();
    } else if (lining_up and facing > 0.985 and (!flying or j.gun_aim >= 0.45)) j.burst = 0.7 + 0.8 * g.rand();

    if (j.burst > 0 and a.gun_cd <= 0) {
        a.gun_cd = a.spec().gun;
        arms.by = j.bot.?;
        jetarms.burst(g, i, line.add(j.aim).normalize());
        arms.by = you;
    }

    const missile_reach = if (flying) duel_lock_far else lock_far;
    j.held = if (a.missiles > 0 and j.missile <= 0 and j.foot == null and j.seen and d < missile_reach and facing > 0.92) j.held + dt else 0;

    if (j.held < lock_need or j.missile > 0 or a.missiles == 0) return;

    if (jetarms.loose(i, j.bot.?, j.prey)) {
        j.missile = missile_gap * (1 + 0.6 * g.rand());
        j.held = 0;
    }
}

fn gunner(g: *Game, i: usize, dt: f32) void {
    const j = &trucks[i];
    const t = &samtruck.trucks[i];
    const slot = j.bot.?;
    const cannon = t.kind == .battle_tank;

    if (!t.alive()) return;

    if (j.stuck > 3) return recallFar(g, .truck, i);

    const me: guided.Target = arms.truckTarget(i);
    const hands = drive(g, j, t.pos, t.yaw, t.speed, dt, 11, me);
    const from = t.center();

    if (j.look <= 0) {
        const was = j.mark;
        var best: f32 = 0;

        j.look = 0.5;
        j.mark = .none;

        for (0..arms.target_count) |k| {
            const at = arms.targetAt(k);
            const who = captains.pilotOf(at) orelse continue;

            if (who == slot or guided.same(at, me) or battle.mates(who, slot)) continue;

            const p = arms.targetPos(g, at) orelse continue;
            const flying = at == .jet and !air.crafts[at.jet].grounded;
            if (cannon and flying) continue;

            const reach: f32 = if (cannon) 510 else if (flying) shared.samtruck.lock_far * 0.8 else 620;
            const d = p.distance(from);
            const score = (if (flying) @as(f32, 1.4) else 1) * (1 - d / reach) + (if (guided.same(was, at)) @as(f32, 0.25) else 0);

            if (score <= best or d < shared.samtruck.lock_near or !arms.sees(from, p)) continue;

            best = score;
            j.mark = at;
        }
    }

    j.missile -= dt;
    j.haul = .{ .throttle = hands.throttle, .steer = hands.steer, .brake = hands.brake };

    const p = arms.targetPos(g, j.mark) orelse {
        t.lock = .{};

        return shared.samtruck.aim(t, t.yaw + 0.6 * @sin(j.time * 0.35), 0.35, dt * 0.35);
    };
    const to = p.sub(from);

    const yaw = std.math.atan2(to.x, to.z);
    const pitch = std.math.atan2(to.y, to.flatLength());

    if (cannon) {
        if (!shared.samtruck.trackCannon(t, yaw, pitch, dt).aligned) return;
    } else {
        shared.samtruck.aim(t, yaw, @max(0.12, pitch), dt);
        if (j.mark == .jet and j.back <= 0 and !j.road_blocked and j.missile <= 0 and t.rounds > 0) {
            j.haul.throttle = @min(j.haul.throttle, 0.27);
        }
        guided.lockStep(&t.lock, j.mark, shared.samtruck.lock_need * 1.5, dt);
    }

    if (j.missile > 0 or shared.samtruck.trouble(t.*, true) != .none) return;

    j.missile = if (cannon) 3.8 + 2 * g.rand() else 9 + 8 * g.rand();
    samtruck.launchFor(g, i, slot);
}

fn recallFar(g: *Game, class: Class, i: usize) void {
    const at = switch (class) {
        .jet => air.crafts[i].pos,
        .truck => samtruck.trucks[i].pos,
        .car => g.vehicles[i].pos,
    };

    job(class, i).stuck = 0;

    const line = at.sub(g.player.pos);
    const d = line.flatLength();
    const seen = line.normalize().dot(math.flatDir(g.yaw)) > 0.3 and d < 260;

    if (d < 40 or seen) {
        const from = at.add(.{ .y = 1 });

        const was = arms.by;

        arms.by = shared.battle.nobody;
        defer arms.by = was;

        switch (class) {
            .car => driving.damage(g, i, 1e6, from),
            .truck => samtruck.damage(g, i, 1e6, from),
            .jet => {},
        }

        return;
    }

    battle.recall(evict(g, class, i) orelse return);
}

fn joinRoad(j: *Job, pos: Vec3, dir: Vec3) void {
    const m = shared.maps.battle.current() orelse return;
    const near = m.roadNear(pos.x, pos.z) orelse return;
    var best: f32 = 1e9;

    j.road = near.road;
    j.onward = math.flatDir(near.yaw).dot(dir) >= 0;

    for (m.roads[near.road].points(), 0..) |p, k| {
        const d = p.sub(pos).flatLength();

        if (d >= best) continue;

        best = d;
        j.point = k;
    }
}

fn follow(g: *Game, j: *Job, at: Vec3, ahead: f32) ?Vec3 {
    const m = shared.maps.battle.current() orelse return null;

    if (j.road >= m.roads.len) return null;

    for (0..6) |_| {
        const pts = m.roads[j.road].points();

        if (pts.len < 2) return null;

        j.point = @min(j.point, pts.len - 1);

        if (pts[j.point].sub(at).flatLength() > ahead) return pts[j.point];

        if (if (j.onward) j.point + 1 < pts.len else j.point > 0) {
            if (j.onward) j.point += 1 else j.point -= 1;

            continue;
        }

        fork(g, j, m.roads, pts[j.point]);
    }

    return m.roads[j.road].points()[j.point];
}

fn fork(g: *Game, j: *Job, roads: []const shared.maps.battle.Road, end: Vec3) void {
    if (!join(g, j, roads, end, 18) and !(lava.active() and join(g, j, roads, end, 90))) j.onward = !j.onward;
}

fn join(g: *Game, j: *Job, roads: []const shared.maps.battle.Road, end: Vec3, reach: f32) bool {
    const old = j.road;
    const goal = j.goal orelse end;
    var best: f32 = 1e9;

    for (roads, 0..) |*r, k| {
        if (k == old) continue;

        const pts = r.points();
        var near: usize = 0;
        var gap: f32 = reach;

        for (pts, 0..) |p, n| {
            const d = p.sub(end).flatLength();

            if (d >= gap) continue;

            gap = d;
            near = n;
        }

        if (gap >= reach) continue;

        for ([_]bool{ true, false }) |onward| {
            const far = if (onward) @min(near + 14, pts.len - 1) else near -| 14;

            if (far == near or (if (onward) far - near else near - far) < 3) continue;

            const score = pts[far].sub(goal).flatLength() * (0.8 + 0.4 * g.rand());

            if (score >= best) continue;

            best = score;
            j.road = k;
            j.point = near;
            j.onward = onward;
        }
    }

    return best < 1e8;
}

fn hunters(j: *const Job, who: u8) usize {
    var n: usize = 0;

    for ([_][]const Job{ &trucks, &cars }) |all| for (all) |*o| {
        n += @intFromBool(o != j and o.bot != null and o.quarry == who);
    };

    return n;
}

fn hunt(g: *Game, j: *Job, from: Vec3, me: guided.Target) void {
    const slot = j.bot.?;
    const was = j.prey;
    const was_foot = j.foot;
    var best: f32 = 0;
    var near: f32 = 1e9;

    j.prey = .none;
    j.foot = null;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == slot or guided.same(t, me) or battle.mates(who, slot)) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const d = p.distance(from);

        const pull = d * (1 + 0.6 * @as(f32, @floatFromInt(@min(6, hunters(j, who)))));

        if (pull < near and t != .jet and t != .ship) {
            near = pull;
            j.goal = p;
            j.quarry = who;
        }

        const score = (if (t == .jet) @as(f32, 0.5) else 1) * (1 - d / fight_far) + (if (guided.same(was, t)) @as(f32, 0.2) else 0);

        if (score <= best) continue;

        best = score;
        j.prey = t;
    }

    for (0..you + 1) |k| {
        const who: u8 = @intCast(k);

        if (who == slot or battle.mates(who, slot) or !afoot(g, who)) continue;

        const d = (body(g, who) orelse continue).distance(from);
        const score = 0.8 * (1 - d / 160) + (if (was_foot == who) @as(f32, 0.2) else 0);

        if (score <= best) continue;

        best = score;
        j.prey = .none;
        j.foot = who;
    }

    const eye = from.add(.{ .y = 1.7 });

    j.seen = if (spotOf(g, j)) |p| arms.sees(eye, p) else false;
}

pub fn roadBlocked(pos: Vec3, yaw: f32, far: f32, half_width: f32) bool {
    return pathBlocked(pos, yaw, far, half_width, false);
}

fn pathBlocked(pos: Vec3, yaw: f32, far: f32, half_width: f32, amphibious: bool) bool {
    const dir = math.flatDir(yaw);
    const eye = pos.add(.{ .y = 0.9 });

    for ([_]f32{ 0, -1, 1 }) |side| {
        if (movement.raycast(world.pieces, eye.add(vec(dir.z, 0, -dir.x).scale(side * half_width)), dir, far) != null) return true;
    }

    var last = pos.y;

    for ([_]f32{ 0.35, 0.7, 1 }) |k| {
        const p = pos.add(dir.scale(far * k));
        var y = terrain.tread(p.x, p.z);

        if (lava.closes(p.x, p.z) and terrain.footing(p.x, p.z) != .deck) return true;
        if (terrain.waterSurface(p.x, p.z)) |surface| {
            if (amphibious) {
                y = @max(y, surface);
            } else if (y < surface - 0.45 and terrain.footing(p.x, p.z) != .deck) return true;
        }

        if (@abs(y - last) > far * 0.35 * 0.55) return true;

        last = y;
    }

    return false;
}

const Hands = struct { throttle: f32 = 0, steer: f32 = 0, brake: bool = false };

fn drive(g: *Game, j: *Job, pos: Vec3, yaw: f32, speed: f32, dt: f32, most: f32, me: guided.Target) Hands {
    if (j.think <= 0) {
        j.think = 0.4 + 0.2 * g.rand();
        hunt(g, j, pos, me);
    }

    const prey = spotOf(g, j);
    const close = if (prey) |p| j.seen and j.prey != .jet and j.prey != .ship and p.sub(pos).flatLength() < 130 else false;
    var aim: Vec3 = pos;
    var top = most;

    if (close) {
        const p = prey.?.add(paceOf(g, j).scale(0.5));
        const to = p.sub(pos);
        const d = to.flatLength();

        aim = if (j.foot != null or d > 48) p else p.add(vec(to.z, 0, -to.x).scale(j.hand * 26 / @max(d, 1)));
        top = most * 0.8;

        if (!j.loose) {
            j.loose = true;
            j.hand = if (g.rand() < 0.5) 1 else -1;
        }
    } else {
        if (j.loose) {
            j.loose = false;
            joinRoad(j, pos, math.flatDir(yaw));
        }

        aim = follow(g, j, pos, 9 + @abs(speed) * 0.55) orelse return .{ .brake = true };
    }

    const to = aim.sub(pos);
    const want = std.math.atan2(to.x, to.z);
    const armor = me == .vehicle and me.vehicle >= arms.truck_base;
    const half_width: f32 = if (armor) 1.5 else 1.05;
    j.road_check -= dt;

    if (j.road_check <= 0 or @abs(wrap(want - j.road_want)) > 0.55) {
        j.road_check = 0.17;
        j.road_want = want;
        j.road_turn = 0;
        j.road_blocked = true;
        const far = 8 + @abs(speed) * 0.65;
        for ([_]f32{ 0, 0.32, -0.32, 0.7, -0.7, 1.15, -1.15 }) |turn| {
            const floating = me == .vehicle and me.vehicle < g.vehicles.len and !g.vehicles[me.vehicle].twoWheeled();
            if (pathBlocked(pos, want + turn * j.hand, far, half_width, floating)) continue;
            j.road_turn = turn * j.hand;
            j.road_blocked = false;
            break;
        }
    }
    if (j.road_blocked) top = 0 else if (@abs(j.road_turn) > 0.3) top = @min(top, if (armor) @as(f32, 7) else 12);

    const off = wrap(want + j.road_turn - yaw);

    j.slow = if (@abs(speed) < 1.5 and j.time > 3) j.slow + dt else 0;

    if (j.slow > 1.8) {
        j.back = if (armor) 2.1 else 1.55;
        j.slow = 0;
        j.stuck += 1;
        j.hand = -j.hand;
    }

    j.stuck = @max(0, j.stuck - dt * @as(f32, if (@abs(speed) > 6) 0.3 else 0.02));

    if (j.back > 0) {
        j.back -= dt;
        if (j.back <= 0) {
            j.road_check = 0;
            joinRoad(j, pos, math.flatDir(yaw));
        }
        return .{ .throttle = -1, .steer = if (@abs(off) > 0.15) (if (off > 0) 1 else -1) else j.hand };
    }

    if (j.road_blocked) return .{ .brake = true };
    const pace: f32 = if (@abs(off) > 0.5) 8 else if (@abs(off) > 0.2) @min(top, 15) else top;

    return .{ .throttle = std.math.clamp((pace - speed) * 0.35, -1, 1), .steer = std.math.clamp(-off * 2.2, -1, 1) };
}

var demo: Job = .{};
var demo_at: Vec3 = .{};

pub fn chase(g: *Game, i: usize, dt: f32) Hands {
    const v = g.vehicles[i];

    if (demo.bot == null or v.pos.distance(demo_at) > 25) {
        demo = .{ .bot = you };
        joinRoad(&demo, v.pos, v.forward());
    }

    demo_at = v.pos;
    demo.think -= dt;
    demo.time += dt;

    return drive(g, &demo, v.pos, v.yaw, v.speed, dt, 24, .{ .vehicle = @intCast(i) });
}

pub fn jammed() bool {
    if (demo.stuck < 2) return false;

    demo.stuck = 0;

    return true;
}

fn chauffeur(g: *Game, i: usize, dt: f32) void {
    const j = &cars[i];
    const v = g.vehicles[i];

    if (!v.alive()) return;

    const wet = terrain.waterSurface(v.pos.x, v.pos.z) != null and terrain.height(v.pos.x, v.pos.z) < v.pos.y - 1;

    if (wet and v.twoWheeled()) return driving.harm(g, i, 1e6, v.pos, shared.battle.nobody);
    if (j.stuck > 3) return recallFar(g, .car, i);

    const hands = drive(g, j, v.pos, v.yaw, v.speed, dt, if (v.twoWheeled()) 22 else 26, .{ .vehicle = @intCast(i) });

    j.wheel = .{ .throttle = hands.throttle, .steer = hands.steer, .brake = hands.brake };
    shootCar(g, i, dt);
}

fn shootCar(g: *Game, i: usize, dt: f32) void {
    const j = &cars[i];
    const v = g.vehicles[i];
    const p = spotOf(g, j) orelse return;
    const from = v.center().add(.{ .y = 0.8 });
    const d = p.distance(from);
    const line = p.add(paceOf(g, j).scale(@min(0.8, d / 500))).sub(from);

    if (j.look <= 0) {
        j.look = 0.3;
        j.aim = vec(g.rand() - 0.5, (g.rand() - 0.5) * 0.4, g.rand() - 0.5).scale(d * 0.05);
    }

    const dir = line.add(j.aim).normalize();

    carguns.aimFor(i, dir);
    j.missile -= dt;
    j.rocket -= dt;
    j.held = if (j.seen and d < car_lock) j.held + dt else 0;

    if (j.burst > 0) {
        j.burst -= dt;

        if (j.burst <= 0) j.rest = 0.7 + 1.1 * g.rand();
    } else {
        j.rest -= dt;

        if (j.rest <= 0 and j.seen and d < car_gun) j.burst = 0.8 + 0.8 * g.rand();
    }

    if (j.burst > 0 and j.seen) carguns.sprayFor(g, i, j.bot.?, dir);

    if (j.seen and j.held > 0.7 and j.rocket <= 0 and d > 12 and d < car_gun and carguns.primed(i)) {
        const ahead = p.add(paceOf(g, j).scale(d / shared.carguns.shell_speed)).sub(from).add(j.aim.scale(0.6)).normalize();

        if (carguns.rocketFor(g, i, j.bot.?, ahead)) j.rocket = 2.8 + 2.6 * g.rand();
    }

    if (j.held < 1.6 or j.missile > 0 or d < 14 or !carguns.ready(i)) return;

    if (!carguns.fireFor(g, i, j.bot.?, j.prey, dir)) return;

    j.held = 0;
    j.missile = 6 + 6 * g.rand();
}
