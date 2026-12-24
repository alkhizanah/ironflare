const std = @import("std");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const haptics = @import("haptics.zig");
const audio = @import("audio.zig");
const dronemodels = @import("dronemodels.zig");
const droneweapons = shared.droneweapons;
const dronemode = @import("dronemode.zig");
const dronemissions = @import("dronemissions.zig");
const dronereplay = @import("dronereplay.zig");
const droneonline = @import("droneonline.zig");
const strikeart = @import("strikeart.zig");

const math = shared.math;
const geom = shared.geom;
const drone = shared.drone;
const dronebot = shared.dronebot;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const room = shared.droneroom;
const strike = shared.dronestrike;
const plan = shared.dronemission;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Gun = droneweapons.Gun;
const Missile = droneweapons.Missile;

pub const max_fighters = 12;
pub const feed_size = 5;
pub const match_seconds: f32 = 300;
pub const ground_fire = room.ground_fire;
pub const smoke_reach: f32 = 220;

pub const Phase = enum { off, live, between, over };
pub const Outcome = room.Outcome;

pub const Fighter = struct {
    live: bool = false,
    team: u8 = 0,
    kind: dronemodels.Kind = .racer,
    state: drone.State = .{},
    bot: dronebot.Bot = .{},
    gun: Gun = .{},
    kills: u16 = 0,
    deaths: u16 = 0,
    points: u32 = 0,
    down_for: f32 = 0,
    target: ?u8 = null,
    goal: Vec3 = .{},
    spin: f32 = 0,
    seen: bool = false,
    armor: f32 = 1,
    back: bool = true,
    sacrificed: bool = false,
    out: bool = false,
};

pub const Feed = struct { killer: u8 = 0, victim: u8 = 0, life: f32 = 0, what: ?strike.Kind = null, escaped: bool = false };

pub var fighters: [max_fighters]Fighter = @splat(.{});
pub var count: usize = 1;
pub var phase: Phase = .off;
pub var mode: room.Mode = .free;
pub var left: f32 = 0;
pub var limit: u16 = 0;
pub var scores: [2]u16 = .{ 0, 0 };
pub var wave: u16 = 0;
pub var wave_left: u16 = 0;
pub var lives: u8 = 0;
pub var downs: u8 = 0;
pub var between_for: f32 = 0;
pub var outcome: Outcome = .none;
pub var reason: room.Reason = .none;
pub var feed: [feed_size]Feed = @splat(.{});
pub var feed_count: usize = 0;
pub var missiles: [16]Missile = @splat(.{});
pub var tick_no: u32 = 0;
pub var timed = false;
pub var online = false;
pub var field: strike.Field = .{};
pub var threat: f32 = 0;
pub var over_for: f32 = 0;

const linger: f32 = 1.2;

pub var clock: f32 = 0;

var wave_queue: u16 = 0;
var wave_spawned: u16 = 0;
var side_of: [64]u8 = @splat(0);
var prng = std.Random.DefaultPrng.init(7);
var flyers: [max_fighters]strike.Flyer = @splat(.{});
var smoke_clock: f32 = 0;
var run_out = false;
var run_clock: f32 = 0;
var strike_at: f32 = -1;
var strike_fired: u32 = 0;
var run_side: f32 = 1;
var held = false;
var log_clock: f32 = 0;
var logged_end = false;

fn rand() f32 {
    return prng.random().float(f32);
}

pub fn on() bool {
    return phase != .off;
}

pub fn settled() bool {
    return over() and (mode == .free or over_for > linger);
}

pub fn over() bool {
    return phase == .over;
}

pub fn striking() bool {
    return mode == .missions and field.count > 0;
}

pub fn name(i: usize) []const u8 {
    if (i == ground_fire) return "Ground fire";

    if (i == 0) return "You";

    if (online) return droneonline.nameOf(i);

    return shared.net.callsigns[i % shared.net.callsigns.len];
}

pub fn stateOf(i: usize) *drone.State {
    return if (i == 0) &dronemode.state else &fighters[i].state;
}

pub fn alive(i: usize) bool {
    return fighters[i].live and !stateOf(i).destroyed;
}

pub fn enemy(a: usize, b: usize) bool {
    return a != b and fighters[a].team != fighters[b].team;
}

pub fn kamikaze(i: usize) bool {
    return fighters[i].gun.secondary == .detonate;
}

fn splitSides() void {
    const spawns = world.spawns;
    const n = @min(spawns.len, side_of.len);

    if (n < 2) return;

    var a: usize = 0;
    var b: usize = 1;
    var far: f32 = 0;

    for (0..n) |i| {
        for (i + 1..n) |j| {
            const d = spawns[i].sub(spawns[j]).flatLength();

            if (d <= far) continue;

            far = d;
            a = i;
            b = j;
        }
    }

    const mid = spawns[a].add(spawns[b]).scale(0.5);
    const axis = spawns[b].sub(spawns[a]);

    for (0..n) |i| side_of[i] = if (spawns[i].sub(mid).dot(axis) > 0) 1 else 0;
}

fn clearAbove(at: Vec3) bool {
    return movement.raycast(world.pieces, at.add(.{ .y = 0.6 }), .{ .y = 1 }, dronemode.spawn_height + 2) == null;
}

pub const Spot = struct { pos: Vec3, yaw: f32 };

pub fn spawnSpot(i: usize) ?Spot {
    if (phase == .off) return null;

    const spawns = world.spawns;
    const n = @min(spawns.len, side_of.len);

    if (n == 0) return null;

    var best: ?usize = null;
    var best_score: f32 = -1;
    const focus = striking() and fighters[i].team == 0;

    for (0..n) |k| {
        if (mode == .deathmatch and side_of[k] != fighters[i].team) continue;
        if (!clearAbove(spawns[k])) continue;

        var near: f32 = 200;

        for (0..count) |e| {
            if (!enemy(i, e) or !alive(e)) continue;

            near = @min(near, stateOf(e).pos.sub(spawns[k]).flatLength());
        }

        if (focus) near = 200 - @abs(spawns[k].sub(field.focus).flatLength() - 85);

        const score = near + rand() * 12;

        if (score <= best_score) continue;

        best_score = score;
        best = k;
    }

    const k = best orelse @as(usize, @intFromFloat(rand() * @as(f32, @floatFromInt(n)))) % n;
    const at = spawns[k];
    const ground = terrain.height(at.x, at.z);
    const spread: f32 = if (i == 0) 0 else 2.5;
    const turn = @as(f32, @floatFromInt(i)) * 2.4;
    const pos: Vec3 = .{ .x = at.x + @cos(turn) * spread, .y = @max(at.y, ground) + dronemode.spawn_height + @as(f32, @floatFromInt(i % 3)), .z = at.z + @sin(turn) * spread };
    var yaw = if (world.spawn_yaws.len > k) world.spawn_yaws[k] else 0;

    if (focus) {
        const to = field.focus.sub(pos);

        yaw = std.math.atan2(to.x, to.z);
    }

    return .{ .pos = pos, .yaw = yaw };
}

fn placeBot(i: usize) void {
    const f = &fighters[i];
    const spot = spawnSpot(i) orelse Spot{ .pos = .{ .y = 10 }, .yaw = 0 };

    drone.reset(&f.state, spot.pos, spot.yaw);
    drone.equip(&f.state, dronemodels.code(f.kind));
    f.down_for = 0;
    f.target = null;
    f.goal = spot.pos;
    f.gun = Gun.of(dronemodels.code(f.kind));
    f.sacrificed = false;
}

fn addBot(i: usize, team: u8, kind: u8, skill: f32) void {
    fighters[i] = .{ .live = true, .team = team, .kind = dronemodels.fromCode(kind), .bot = dronebot.Bot.init(skill, i) };
    placeBot(i);
}

pub fn equipPlayer() void {
    const c = dronemodels.code(dronemode.kind);

    fighters[0].kind = dronemode.kind;
    fighters[0].gun = Gun.of(c);
    fighters[0].sacrificed = false;
    drone.equip(&dronemode.state, c);
}

fn reset() void {
    fighters = @splat(.{});
    missiles = @splat(.{});
    feed_count = 0;
    scores = .{ 0, 0 };
    wave = 0;
    wave_left = 0;
    wave_queue = 0;
    wave_spawned = 0;
    lives = 0;
    downs = 0;
    tick_no = 0;
    outcome = .none;
    reason = .none;
    timed = false;
    count = 1;
    threat = 0;
    logged_end = false;
    log_clock = 0;
    clock = 0;
    field = .{};
    prng = std.Random.DefaultPrng.init(7);
    fighters[0] = .{ .live = true, .team = 0, .kind = dronemode.kind, .bot = dronebot.Bot.init(1, 0), .gun = Gun.of(dronemodels.code(dronemode.kind)) };
    phase = .off;
    dronemissions.fail_reason = "";
    dronemissions.result = .{};
    dronemissions.record = false;
    splitSides();
}

pub fn begin(want: room.Mode) void {
    mode = want;
    reset();

    switch (want) {
        .free => return,
        .missions => {
            const m = dronemissions.current();

            strike.setup(std.heap.page_allocator, &field, plan.order(terrain.current, dronemissions.picked));
            strikeart.prepare(&field);
            phase = .live;
            timed = true;
            left = m.seconds;
            lives = plan.lives;
            count = 1 + @as(usize, m.foes);
            held = m.late > 0 and count > 2;

            for (1..count) |i| {
                if (i == 1 or !held) addBot(i, 1, plan.foeKind(i - 1), m.skill);
            }
        },
        .deathmatch => {
            phase = .live;
            count = 10;
            limit = 25;
            timed = true;
            left = match_seconds;

            for (1..count) |i| addBot(i, if (i < 5) 0 else 1, drone.botClass(i), 0.45 + rand() * 0.3);
        },
        .ffa => {
            phase = .live;
            count = 8;
            limit = 15;
            timed = true;
            left = match_seconds;

            for (1..count) |i| addBot(i, @intCast(i), drone.botClass(i), 0.4 + rand() * 0.35);
        },
        .survival => {
            phase = .between;
            between_for = room.first_wave;
            lives = room.survival_lives;
            count = 1;
        },
    }
}

pub fn mayRespawn() bool {
    if (online or phase == .over) return false;

    if (mode == .survival or mode == .missions) return lives > 0;

    return true;
}

pub fn respawnDelay() f32 {
    return if (fighters[0].sacrificed) room.kamikaze_respawn else dronemode.respawn_delay;
}

pub fn stop() void {
    phase = .off;
    count = 1;
    online = false;
    field = .{};
}

pub fn beginOnline(want: room.Mode) void {
    mode = want;
    reset();
    online = true;
    phase = .live;
    timed = want != .free and want != .survival;
    left = match_seconds;
    limit = if (want == .deathmatch) room.tdm_limit else room.ffa_limit;
    droneonline.reset();
}

pub fn blast(g: *Game, at: Vec3) void {
    g.explosions.spawn(.{ .pos = at, .radius = 1.8, .life = 0.9, .total = 0.9, .fire = true });
    audio.cue(.boom_big, at, 1.2, 1.1 + rand() * 0.15);

    for (0..4) |k| {
        const a = @as(f32, @floatFromInt(k)) * 1.57 + rand();

        g.puffs.spawn(.{ .pos = at, .vel = .{ .x = @cos(a) * 1.5, .y = 1.2, .z = @sin(a) * 1.5 }, .life = 1.6, .total = 1.6, .size = 0.4, .grow = 3, .shade = 70 });
    }
}

pub fn bigBlast(g: *Game, at: Vec3, radius: f32) void {
    dronereplay.note(.{ .what = .blast, .pos = at, .size = radius });
    g.explosions.spawn(.{ .pos = at, .radius = radius, .life = 1.2, .total = 1.2, .fire = true });
    audio.cue(.boom_big, at, 1.5, 0.85 + rand() * 0.1);
    audio.cue(.fire_blast, at, 1.0, 1);

    for (0..9) |k| {
        const a = @as(f32, @floatFromInt(k)) * 0.7 + rand();
        const up = 1.5 + rand() * 2.5;

        g.puffs.spawn(.{ .pos = at.add(.{ .y = 0.5 }), .vel = .{ .x = @cos(a) * radius * 0.6, .y = up, .z = @sin(a) * radius * 0.6 }, .life = 2.6, .total = 2.6, .size = radius * 0.3, .grow = 2.5, .shade = 55, .rise = 0.6 });
    }

    const me = stateOf(0).pos.sub(at).length();

    if (me < radius * 4) haptics.play(.wreck, 0.6 * (1 - me / (radius * 4)));
}

pub fn noteKill(killer: usize, victim: usize) void {
    dronereplay.note(.{ .what = .kill, .pos = stateOf(victim).pos, .who = @intCast(@min(victim, 255)), .by = @intCast(@min(killer, 255)) });
    pushFeed(.{ .killer = @intCast(@min(killer, 255)), .victim = @intCast(victim), .life = 5 });
}

pub fn noteWreck(by: usize, what: strike.Kind) void {
    pushFeed(.{ .killer = @intCast(@min(by, 255)), .victim = 0, .life = 5, .what = what });
}

pub fn finishOnline() void {
    switch (mode) {
        .deathmatch => {
            const mine = fighters[0].team;
            const theirs = 1 - mine;

            outcome = if (scores[mine] > scores[theirs]) .won else if (scores[mine] < scores[theirs]) .lost else .draw;
        },
        .ffa => outcome = if (rank(0) == 1) .won else .lost,
        .survival => dronemissions.survived(wave -| 1),
        .missions => settleMission(),
        .free => {},
    }

    phase = .over;
}

fn settleMission() void {
    const m = dronemissions.current();
    const won = outcome == .won;

    dronemissions.fail_reason = switch (reason) {
        .drone_lost => "All drones lost",
        .time_out => "Out of time",
        .escaped => "The convoy got through",
        .none => "",
    };

    dronemissions.finish(plan.score(&field, m, won, left, lives, downs));
}

fn nearestEnemy(i: usize) ?u8 {
    const from = stateOf(i).pos;
    var best: ?u8 = null;
    var near: f32 = std.math.inf(f32);

    for (0..count) |k| {
        if (!enemy(i, k) or !alive(k)) continue;

        const d = stateOf(k).pos.sub(from).length();

        if (d >= near) continue;

        near = d;
        best = @intCast(k);
    }

    return best;
}

fn wander(f: *Fighter) void {
    const spawns = world.spawns;

    if (striking() and rand() < 0.6) {
        f.goal = field.focus.add(.{ .x = (rand() - 0.5) * 40, .y = 12 + rand() * 10, .z = (rand() - 0.5) * 40 });

        return;
    }

    if (spawns.len == 0) return;

    const k = @as(usize, @intFromFloat(rand() * @as(f32, @floatFromInt(spawns.len)))) % spawns.len;

    f.goal = spawns[k].add(.{ .y = 8 + rand() * 10 });
}

fn pushFeed(e: Feed) void {
    if (feed_count == feed_size) {
        std.mem.copyForwards(Feed, feed[0 .. feed_size - 1], feed[1..feed_size]);
        feed_count -= 1;
    }

    feed[feed_count] = e;
    feed_count += 1;
}

fn ageFeed(dt: f32) void {
    for (feed[0..feed_count]) |*e| e.life -= dt;

    while (feed_count > 0 and feed[0].life <= 0) {
        std.mem.copyForwards(Feed, feed[0 .. feed_count - 1], feed[1..feed_count]);
        feed_count -= 1;
    }
}

pub fn killed(g: *Game, victim: usize, killer: usize) void {
    const s = stateOf(victim);
    const self_blast = fighters[victim].sacrificed;

    if (!self_blast) {
        g.explosions.spawn(.{ .pos = s.pos, .radius = 1.8, .life = 0.9, .total = 0.9, .fire = true });
        audio.cue(.boom_big, if (victim == 0) null else s.pos, if (victim == 0) 0.9 else 1.2, 1.1 + rand() * 0.15);

        if (victim != 0) for (0..4) |k| {
            const a = @as(f32, @floatFromInt(k)) * 1.57 + rand();

            g.puffs.spawn(.{ .pos = s.pos, .vel = .{ .x = @cos(a) * 1.5, .y = 1.2, .z = @sin(a) * 1.5 }, .life = 1.6, .total = 1.6, .size = 0.4, .grow = 3, .shade = 70 });
        };
    }

    if (victim == 0) {
        haptics.play(.wreck, 1);
        dronemode.down_for = 0;

        if (std.c.getenv("DF_TEST") != null) std.debug.print("DRONE DOWN killer={d} pilots={d} blast={}\n", .{ killer, count, self_blast });
    }

    if (phase == .off or online) return;

    fighters[victim].deaths += 1;
    fighters[victim].down_for = 0;

    if (killer < count and killer != victim and enemy(killer, victim)) {
        fighters[killer].kills += 1;

        if (mode == .deathmatch) scores[fighters[killer].team] += 1;
    }

    noteKill(killer, victim);

    if (victim == 0 and (mode == .survival or mode == .missions) and !self_blast) {
        lives -|= 1;
        downs +|= 1;
    }

    if (victim != 0 and mode == .survival) {
        fighters[victim].back = false;

        if (fighters[victim].team == 1) wave_left -|= 1;
    }
}

pub fn damage(g: *Game, victim: usize, attacker: usize, amount: f32, from: Vec3) void {
    const s = stateOf(victim);

    if (online or s.destroyed or !fighters[victim].live) return;

    const bot_shot = attacker != 0 and attacker < count;
    const bot_mult = if (mode == .missions) droneweapons.strike_bot_scale else droneweapons.bot_scale;
    const scaled = (if (bot_shot) amount * bot_mult else amount) * fighters[victim].armor;
    const dead = drone.damage(s, scaled);

    if (attacker == 0) {
        g.hit_marker = if (dead) 0.35 else 0.15;
        audio.cue(.hitmark, null, 0.45, 1.05);
    }

    if (victim == 0) {
        const to = from.sub(s.pos);

        g.hurt_flash = 0.4;
        audio.cue(.hurt, null, 0.35, 1.2);
        g.hurt_dir = std.math.atan2(to.x, to.z) - g.yaw;
        haptics.play(.hurt, 0.3 + scaled / 40);
    }

    if (dead) killed(g, victim, attacker);
}

fn hitGround(g: *Game, i: usize, at: usize, amount: f32, where: Vec3) void {
    const before = field.score;
    const was = field.targets[at].active();

    _ = field.damage(at, amount, @intCast(i));
    fighters[i].points += field.score -| before;

    if (i == 0 and was) {
        g.hit_marker = if (field.targets[at].dead) 0.35 else 0.15;
        audio.cue(.hitmark, null, 0.35, 0.9);
    }

    g.impacts.spawn(.{ .pos = where, .life = 1.2, .seed = rand() });
}

fn splashGround(i: usize, at: Vec3, radius: f32, amount: f32) void {
    const before = field.score;

    field.splash(at, radius, amount, @intCast(i));
    fighters[i].points += field.score -| before;
}

pub fn shoot(g: *Game, i: usize, from: Vec3, dir: Vec3, muzzle: Vec3) void {
    const class = drone.class(dronemodels.code(fighters[i].kind));
    const range = class.reach;
    var t = droneweapons.wall(from, dir, range);
    var who: ?usize = null;
    var ground: ?usize = null;

    for (0..count) |k| {
        if (!enemy(i, k) or !alive(k)) continue;

        const hit = geom.raySphere(from, dir, t, stateOf(k).pos, droneweapons.hit_radius) orelse continue;

        t = hit;
        who = k;
    }

    if (striking() and fighters[i].team == 0) {
        if (field.ray(from, dir, t)) |h| {
            t = h.t;
            who = null;
            ground = h.i;
        }
    }

    const end = from.add(dir.scale(t));

    if (online and i == 0) droneonline.shot(.blaster, from, dir);

    g.tracers.spawn(.{ .from = muzzle, .to = end, .life = 0.06 });
    dronereplay.trace(muzzle, end);
    audio.cue(.drone_zap, if (i == 0) null else muzzle, if (i == 0) 0.35 else 0.7, 0.95 + rand() * 0.1);

    if (online) {
        if (who == null and t < range) g.impacts.spawn(.{ .pos = end, .life = 1.2, .seed = rand() });

        return;
    }

    const amount = droneweapons.blaster_damage * class.damage;

    if (who) |k| {
        damage(g, k, i, amount, from);
    } else if (ground) |k| {
        hitGround(g, i, k, amount, end);
    } else if (t < range) {
        g.impacts.spawn(.{ .pos = end, .life = 1.2, .seed = rand() });
    }
}

pub fn launch(i: usize, from: Vec3, dir: Vec3) void {
    var target: ?u8 = null;
    var best: f32 = droneweapons.missile_lock;

    for (0..count) |k| {
        if (!enemy(i, k) or !alive(k)) continue;

        const to = stateOf(k).pos.sub(from);
        const d = to.length();

        if (d > 90 or d < 1e-3) continue;

        const off = std.math.acos(std.math.clamp(dir.dot(to.scale(1 / d)), -1, 1));

        if (off >= best) continue;

        best = off;
        target = @intCast(k);
    }

    audio.cue(.drone_launch, if (i == 0) null else from, 0.7, 1);

    for (&missiles) |*m| {
        if (m.active) continue;

        m.* = .{ .active = true, .pos = from.add(dir.scale(0.6)), .vel = dir.scale(droneweapons.missile_speed), .owner = @intCast(i), .target = target, .life = droneweapons.missile_life };

        return;
    }
}

pub fn detonate(g: *Game, i: usize) void {
    const s = stateOf(i);
    const at = s.pos;
    const code = dronemodels.code(fighters[i].kind);

    bigBlast(g, at, 4.5 * drone.class(code).burst / drone.class(drone.kamikaze).burst);

    if (i == 0) haptics.play(.wreck, 1);

    fighters[i].sacrificed = true;

    if (online and i == 0) {
        droneonline.shot(.detonate, at, math.lookDir(g.yaw, g.pitch));
        s.destroyed = true;
        s.health = 0;
        dronemode.down_for = 0;

        return;
    }

    if (online) return;

    for (0..count) |k| {
        if (!enemy(i, k) or !alive(k)) continue;

        const amount = droneweapons.blastAt(code, stateOf(k).pos.sub(at).length());

        if (amount > 0) damage(g, k, i, amount, at);
    }

    if (striking() and fighters[i].team == 0) splashGround(i, at, room.target_reach, room.target_blast * droneweapons.blastScale(code));

    s.destroyed = true;
    s.health = 0;
    killed(g, i, i);
}

fn blow(g: *Game, m: *Missile, at: Vec3, direct: ?usize) void {
    m.active = false;

    g.explosions.spawn(.{ .pos = at, .radius = 2.6, .life = 0.8, .total = 0.8, .fire = true });
    audio.cue(if (rand() < 0.5) .boom1 else .boom2, at, 1.1, 1);

    if (online) return;

    if (direct) |k| damage(g, k, m.owner, droneweapons.missile_damage, at);

    for (0..count) |k| {
        if (direct != null and direct.? == k) continue;
        if (!enemy(m.owner, k) or !alive(k)) continue;

        const d = stateOf(k).pos.sub(at).length();

        if (d >= droneweapons.missile_splash) continue;

        damage(g, k, m.owner, droneweapons.missile_damage * (1 - 0.6 * d / droneweapons.missile_splash), at);
    }

    if (striking() and fighters[m.owner].team == 0) {
        const before = field.score;

        splashGround(m.owner, at, droneweapons.missile_splash + 1, droneweapons.missile_damage * room.missile_ground);

        if (m.owner == 0 and field.score > before) g.hit_marker = 0.35;
    }

    const me = stateOf(0).pos.sub(at).length();

    if (me < 12) haptics.play(.wreck, 0.4 * (1 - me / 12));
}

fn flyMissiles(g: *Game, dt: f32) void {
    for (&missiles) |*m| {
        if (!m.active) continue;

        m.life -= dt;

        if (m.life <= 0) {
            blow(g, m, m.pos, null);

            continue;
        }

        if (m.target) |t| {
            if (alive(t)) droneweapons.steer(m, stateOf(t).pos, dt) else m.target = null;
        }

        const step = m.vel.scale(dt);
        const len = step.length();
        const dir = step.scale(1 / @max(len, 1e-4));
        var t = droneweapons.wall(m.pos, dir, len);
        var who: ?usize = null;

        for (0..count) |k| {
            if (!enemy(m.owner, k) or !alive(k)) continue;

            const hit = geom.raySphere(m.pos, dir, t, stateOf(k).pos, droneweapons.hit_radius + 0.2) orelse continue;

            t = hit;
            who = k;
        }

        if (striking() and fighters[m.owner].team == 0) {
            if (field.ray(m.pos, dir, t)) |h| {
                t = h.t;
                who = null;
            }
        }

        if (who != null or t < len) {
            blow(g, m, m.pos.add(dir.scale(t)), who);

            continue;
        }

        m.pos = m.pos.add(step);
        g.tracers.spawn(.{ .from = m.pos.sub(dir.scale(1.4)), .to = m.pos, .life = dt * 1.5 });
        dronereplay.trace(m.pos.sub(dir.scale(1.4)), m.pos);
        m.smoke -= dt;

        if (m.smoke <= 0) {
            m.smoke = 0.035;
            g.puffs.spawn(.{ .pos = m.pos.sub(dir.scale(0.5)), .life = 0.7, .total = 0.7, .size = 0.12, .grow = 2.2, .shade = 210, .rise = 0.2 });
        }
    }
}

fn botTick(g: *Game, i: usize, dt: f32) void {
    const f = &fighters[i];

    if (!f.live) return;

    const s = &f.state;

    if (s.destroyed) {
        drone.step(s, .{}, dt);
        f.down_for += dt;

        const wait = if (f.sacrificed) room.kamikaze_respawn else if (mode == .missions) room.strike_foe_respawn else dronemode.respawn_delay;

        if (!f.back) {
            if (f.down_for > 1.5) f.live = false;
        } else if (f.down_for >= wait and phase == .live) {
            placeBot(i);
        }

        return;
    }

    f.spin = @mod(f.spin + dt * (40 + s.speed() * 1.5), std.math.tau);

    if (phase != .live) {
        drone.step(s, .{ .brake = true }, dt);

        return;
    }

    if ((tick_no + @as(u32, @intCast(i))) % 15 == 0 or (f.target != null and !alive(f.target.?))) f.target = nearestEnemy(i);

    if (kamikaze(i)) {
        if (f.target) |t| {
            const out = dronebot.ram(&f.bot, s, stateOf(t).pos, tick_no);

            drone.step(s, out.input, dt);

            if (s.destroyed) return killed(g, i, i);

            if (out.fire) detonate(g, i);

            return;
        }
    }

    const fighting = f.target != null;

    if (!fighting and f.goal.sub(s.pos).flatLength() < 6) wander(f);

    const goal = if (f.target) |t| stateOf(t).pos else f.goal;
    const out = dronebot.think(&f.bot, s, goal, fighting, tick_no, dt);

    drone.step(s, out.input, dt);

    if (s.destroyed) return killed(g, i, i);

    f.gun.cool(dt, out.fire);

    const t = f.target orelse return;
    const to = stateOf(t).pos.sub(s.pos);
    const d = to.length();

    if (d < 1e-3) return;

    const toward = to.scale(1 / d);

    if (out.fire and f.gun.trigger()) {
        const err = 0.012 + (1 - f.bot.skill) * 0.05;
        const dir = toward.add(.{ .x = (rand() - 0.5) * 2 * err, .y = (rand() - 0.5) * 2 * err, .z = (rand() - 0.5) * 2 * err }).normalize();
        const side = s.right().scale(if (f.gun.side) @as(f32, 0.14) else -0.14);

        shoot(g, i, s.pos.add(dir.scale(0.45)), dir, s.pos.add(side).add(dir.scale(0.3)));
    }

    if (d > 10 and d < 45 and f.bot.clear_shot and s.aim().dot(toward) > 0.9 and rand() < 0.006 and f.gun.launch()) launch(i, s.pos, toward);
}

fn nextWave() void {
    wave = @min(wave + 1, room.max_wave);
    wave_left = room.waveSize(wave);
    wave_queue = wave_left;
    wave_spawned = 0;
    phase = .live;
    audio.cue(.ui_toast, null, 0.8, 0.8);
}

fn spawnWave() void {
    while (wave_queue > 0) {
        var slot: ?usize = null;

        for (1..max_fighters) |k| {
            if (!fighters[k].live) {
                slot = k;

                break;
            }
        }

        const k = slot orelse return;
        const boss = room.waveBoss(wave, wave_spawned);

        addBot(k, 1, room.waveKind(wave, wave_spawned), if (boss) 0.9 else room.waveSkill(wave));
        fighters[k].back = false;
        fighters[k].armor = if (boss) 0.5 else 1;
        count = @max(count, k + 1);
        wave_queue -= 1;
        wave_spawned += 1;
    }
}

fn checkEnd() void {
    switch (mode) {
        .deathmatch => {
            if (scores[0] < limit and scores[1] < limit and left > 0) return;

            outcome = if (scores[0] > scores[1]) .won else if (scores[0] < scores[1]) .lost else .draw;
        },
        .ffa => {
            var top: u16 = 0;

            for (fighters[1..count]) |f| top = @max(top, f.kills);

            const mine = fighters[0].kills;

            if (mine < limit and top < limit and left > 0) return;

            outcome = if (mine > top) .won else if (mine == top) .draw else .lost;
        },
        .survival => {
            if (phase == .live and wave_left == 0 and wave_queue == 0) {
                phase = .between;
                between_for = room.wave_pause;

                const s = stateOf(0);

                if (!s.destroyed) s.health = @min(s.hull_max, s.health + s.hull_max * 0.5);

                return;
            }

            if (lives > 0 or !stateOf(0).destroyed or dronemode.down_for < 1.5) return;

            outcome = .lost;
            reason = .drone_lost;
            dronemissions.survived(wave -| 1);
        },
        .missions => {
            const m = dronemissions.current();

            if (plan.won(&field, m)) {
                outcome = .won;
            } else if (lives == 0 and stateOf(0).destroyed and dronemode.down_for >= 1.5) {
                outcome = .lost;
                reason = .drone_lost;
            } else if (plan.lostConvoy(&field, m)) {
                outcome = .lost;
                reason = .escaped;
            } else if (left <= 0) {
                outcome = .lost;
                reason = .time_out;
            } else return;

            settleMission();
        },
        .free => return,
    }

    phase = .over;
}

fn look() void {
    if (count < 2) return;

    const i = 1 + tick_no % @as(u32, @intCast(count - 1));
    const f = &fighters[i];

    if (!enemy(0, i)) {
        f.seen = true;

        return;
    }

    const from = stateOf(0).pos;
    const to = f.state.pos.sub(from);
    const d = to.length();

    if (d < 1e-3) return;

    f.seen = droneweapons.wall(from, to.scale(1 / d), d) >= d - 0.8;
}

fn flyerList() []const strike.Flyer {
    for (0..max_fighters) |i| {
        const live = i < count and alive(i);

        flyers[i] = .{ .pos = stateOf(i).pos, .vel = stateOf(i).vel, .alive = live, .hostile = live and fighters[i].team == 0 };
    }

    return &flyers;
}

pub fn groundEvent(g: *Game, e: strike.Event) void {
    switch (e.kind) {
        .tracer => {
            g.tracers.spawn(.{ .from = e.from, .to = e.to, .life = 0.05 });
            dronereplay.trace(e.from, e.to);

            const near = e.from.sub(stateOf(0).pos).length();

            if (near < 140) audio.cue(.drone_zap, e.from, 0.5, 0.55 + rand() * 0.05);
        },
        .shell => {
            g.explosions.spawn(.{ .pos = e.from, .radius = 0.9, .life = 0.25, .total = 0.25, .fire = true });
            audio.cue(.low_thump, e.from, 1.2, 0.8);
        },
        .hit => if (e.victim < count) damage(g, e.victim, ground_fire, e.damage, e.from),
        .blast => {
            bigBlast(g, e.from, @max(2, e.radius * 0.6));

            if (online) return;

            for (0..count) |k| {
                if (!alive(k) or fighters[k].team != 0) continue;

                const d = stateOf(k).pos.sub(e.from).length();

                if (d < e.radius) damage(g, k, ground_fire, e.damage * (1 - 0.6 * d / e.radius), e.from);
            }
        },
        .wreck => {
            const t = &field.targets[e.target];

            bigBlast(g, e.from, @max(2.5, e.radius));
            noteWreck(e.by, t.kind);
            dronereplay.note(.{ .what = .wreck, .pos = e.from, .by = @intCast(@min(e.by, 255)) });

            if (e.by == 0 and !online) g.popups.spawn(.{ .pos = e.from.add(.{ .y = 2 }), .value = strike.spec(t.kind).points, .life = 1.2 });
        },
        .disabled => {
            for (0..3) |_| g.puffs.spawn(.{ .pos = e.from, .vel = .{ .y = 1.5 }, .life = 2, .total = 2, .size = 0.6, .grow = 2.5, .shade = 60, .rise = 0.5 });
        },
        .escape => {
            pushFeed(.{ .killer = 0, .victim = 0, .life = 5, .what = field.targets[e.target].kind, .escaped = true });
            audio.cue(.ui_error, null, 0.6, 1);
        },
    }
}

fn smoke(g: *Game, dt: f32) void {
    smoke_clock -= dt;

    if (smoke_clock > 0) return;

    smoke_clock = 0.12;

    const me = stateOf(0).pos;

    for (field.targets[0..field.count]) |*t| {
        if (!t.used or t.escaped) continue;
        if (!t.dead and !t.disabled) continue;
        if (t.dead and t.burn > strike.burn_time) continue;
        if (t.pos.sub(me).length() > smoke_reach) continue;

        const r = strike.spec(t.kind).radius;
        const at = t.center().add(.{ .x = (rand() - 0.5) * r, .y = r * 0.3, .z = (rand() - 0.5) * r });
        const fresh = t.dead and t.burn < 14;

        g.puffs.spawn(.{ .pos = at, .vel = .{ .x = (rand() - 0.5) * 0.6, .y = 2 + rand(), .z = (rand() - 0.5) * 0.6 }, .life = 4, .total = 4, .size = r * 0.35, .grow = 3.2, .shade = if (t.dead) 38 else 90, .rise = 0.8 });

        if (fresh and rand() < 0.5) g.puffs.spawn(.{ .pos = at.sub(.{ .y = r * 0.2 }), .vel = .{ .y = 1.2 }, .life = 0.6, .total = 0.6, .size = r * 0.25, .grow = 1.2, .shade = 255, .rise = 0.4, .hot = true });
    }

    for (field.shells) |sh| {
        if (!sh.active) continue;

        g.puffs.spawn(.{ .pos = sh.pos, .life = 0.8, .total = 0.8, .size = 0.15, .grow = 2, .shade = 200, .rise = 0.1 });
    }
}

fn trackShells(g: *Game, dt: f32) void {
    for (field.shells) |sh| {
        if (!sh.active) continue;

        g.tracers.spawn(.{ .from = sh.pos.sub(sh.vel.scale(dt * 2)), .to = sh.pos, .life = dt * 1.5 });
    }
}

fn threatLevel() f32 {
    if (!striking() or stateOf(0).destroyed) return 0;

    const me = stateOf(0).pos;
    var worst: f32 = 0;

    for (field.targets[0..field.count]) |*t| {
        if (!t.active()) continue;

        const s = strike.spec(t.kind);

        if (s.range <= 0) continue;

        const reach = s.range;
        const d = t.center().sub(me).length();

        if (d < reach) worst = @max(worst, if (t.seen > 0.3 or online) @as(f32, 1) else 0.5);
    }

    return worst;
}

pub fn groundTick(g: *Game, dt: f32) void {
    if (!striking()) return;

    if (!online) {
        field.step(dt, flyerList());

        for (field.drain()) |e| groundEvent(g, e);
    }

    trackShells(g, dt);
    smoke(g, dt);
    threat = threatLevel();
}

fn report(dt: f32) void {
    if (std.c.getenv("DF_TEST") == null) return;

    log_clock += dt;

    const kills = fighters[0].kills;
    const t = if (field.count > 0) plan.tally(&field, dronemissions.current()) else plan.Tally{ .done = 0, .total = 0 };

    if (phase == .over and !logged_end) {
        logged_end = true;
        std.debug.print("DRONE END mode={s} online={} outcome={s} reason={s} kills={d} deaths={d} wave={d} lives={d} targets={d}/{d} escaped={d} score={d} stars={d} best_wave={d}\n", .{ @tagName(mode), online, @tagName(outcome), @tagName(reason), kills, fighters[0].deaths, wave, lives, t.done, t.total, field.escaped, dronemissions.result.total, dronemissions.result.stars, dronemissions.best_wave });
    }

    if (log_clock < 5) return;

    log_clock = 0;
    std.debug.print("STRIKE d={d:.0} fired={d} run_out={}\n", .{ strike_at, strike_fired, run_out });
    std.debug.print("DRONE t={d:.0} mode={s} online={} phase={s} pilots={d} kills={d} deaths={d} scores={d}/{d} wave={d} foes={d} lives={d} targets={d}/{d} escaped={d} hull={d:.0} threat={d:.1} pos={d:.0},{d:.0},{d:.0}\n", .{ left, @tagName(mode), online, @tagName(phase), count, kills, fighters[0].deaths, scores[0], scores[1], wave, wave_left, lives, t.done, t.total, field.escaped, dronemode.state.health, threat, dronemode.state.pos.x, dronemode.state.pos.y, dronemode.state.pos.z });
}

pub fn tick(g: *Game, dt: f32) void {
    clock += movement.dt;

    if (phase == .off) {
        flyMissiles(g, dt);

        return;
    }

    tick_no +%= 1;
    ageFeed(dt);
    report(dt);
    over_for = if (phase == .over) over_for + movement.dt else 0;

    if (online) {
        flyMissiles(g, dt);
        groundTick(g, dt);

        return;
    }

    switch (phase) {
        .over => {
            if (!settled()) for (1..count) |i| botTick(g, i, dt);

            return;
        },
        .off => return,
        .between => {
            between_for -= dt;

            if (between_for <= 0 and mode == .survival) nextWave();
        },
        .live => if (timed) {
            left = @max(0, left - dt);
        },
    }

    if (mode == .survival and phase == .live) spawnWave();

    if (mode == .missions and phase == .live and held) joinLate();

    for (1..count) |i| botTick(g, i, dt);

    flyMissiles(g, dt);
    groundTick(g, dt);
    look();
    checkEnd();
}

fn joinLate() void {
    const m = dronemissions.current();

    if (m.seconds - left < m.late) return;

    held = false;

    for (2..count) |i| addBot(i, 1, plan.foeKind(i - 1), m.skill);
}

fn rammed() bool {
    const me = stateOf(0).pos;

    for (1..count) |k| {
        if (!enemy(0, k) or !alive(k)) continue;

        if (stateOf(k).pos.sub(me).length() < droneweapons.ram_reach) return true;
    }

    return striking() and field.near(me, 0.4) != null;
}

pub fn playerFire(g: *Game, blaster: bool, missile: bool, eye: Vec3, aim: Vec3, right: Vec3, up: Vec3) void {
    const f = &fighters[0];

    f.gun.cool(movement.dt, blaster);

    if (phase == .over or dronemode.state.destroyed) return;

    if (f.gun.secondary == .detonate) {
        if (blaster or missile or rammed()) detonate(g, 0);

        return;
    }

    if (blaster and f.gun.trigger()) {
        const side: f32 = if (f.gun.side) 0.12 else -0.12;
        const muzzle = eye.add(aim.scale(0.45)).add(right.scale(side)).sub(up.scale(0.1));

        shoot(g, 0, eye, aim, muzzle);
    }

    if (missile and f.gun.launch()) {
        if (online) droneonline.shot(.missile, eye.sub(up.scale(0.12)), aim);

        launch(0, eye.sub(up.scale(0.12)), aim);
    }
}

pub fn crashed(g: *Game) bool {
    if (fighters[0].gun.secondary != .detonate or phase == .over) return false;

    dronemode.state.destroyed = false;
    dronemode.state.health = 1;
    detonate(g, 0);

    return true;
}

fn strikeGoal(s: *const drone.State) ?Vec3 {
    if (!striking()) return null;

    var best: ?Vec3 = null;
    var near: f32 = std.math.inf(f32);

    for (field.targets[0..field.count]) |*t| {
        if (!t.active()) continue;

        const d = t.pos.sub(s.pos).flatLength();

        if (d >= near) continue;

        near = d;
        best = t.center();
    }

    return best;
}

pub fn pilot(g: *Game, in: *drone.Input) bool {
    const f = &fighters[0];
    const s = &dronemode.state;
    const dt = movement.dt;

    if (tick_no % 15 == 0 or (f.target != null and !alive(f.target.?))) f.target = nearestEnemy(0);

    const ground = strikeGoal(s);
    var goal = if (f.target) |t| stateOf(t).pos else f.goal;
    var fighting = f.target != null;
    var on_ground = false;

    if (ground) |at| {
        if (f.target == null) {
            const off = s.pos.sub(at);
            const away = Vec3{ .x = off.x, .z = off.z };
            const span = away.length();

            on_ground = true;
            fighting = false;

            run_clock += dt;

            if (run_out and (span > 85 or run_clock > 3)) run_out = false;

            if (!run_out and span < 32) {
                run_out = true;
                run_clock = 0;
                run_side = -run_side;
            }

            if (kamikaze(0)) {
                goal = at;
            } else if (run_out) {
                const back = away.scale(1 / @max(span, 1e-3));
                const side = Vec3{ .x = -back.z, .z = back.x };

                goal = at.add(back.add(side.scale(run_side)).normalize().scale(95)).add(.{ .y = 22 });
            } else {
                goal = at.add(.{ .y = 10 });
            }
        }
    }

    if (!fighting and ground == null and f.goal.sub(s.pos).flatLength() < 6) wander(f);

    const out = if (kamikaze(0)) dronebot.ram(&f.bot, s, goal, tick_no) else dronebot.think(&f.bot, s, goal, fighting, tick_no, dt);

    g.yaw += std.math.clamp(out.input.yaw, -1, 1) * drone.yaw_rate * dt;
    g.pitch += std.math.clamp(out.input.pitch, -1, 1) * drone.look_rate * dt;
    in.* = out.input;
    in.yaw = 0;
    in.pitch = 0;

    strike_at = if (ground) |at| (if (on_ground) at.sub(s.pos).length() else -at.sub(s.pos).length()) else 0;

    if (on_ground and !kamikaze(0)) {
        if (run_out) return false;

        const to = ground.?.sub(s.pos);
        const d = to.length();
        const dir = to.scale(1 / @max(d, 1e-3));
        const turn = std.math.atan2(dir.x, dir.z) - g.yaw;
        const wrapped = std.math.atan2(@sin(turn), @cos(turn));
        const tilt = std.math.asin(std.math.clamp(dir.y, -1, 1)) - g.pitch;

        g.yaw += std.math.clamp(wrapped, -drone.yaw_rate * dt, drone.yaw_rate * dt);
        g.pitch += std.math.clamp(tilt, -drone.look_rate * dt, drone.look_rate * dt);

        const firing = d < drone.class(dronemodels.code(fighters[0].kind)).reach * 0.95 and math.lookDir(g.yaw, g.pitch).dot(dir) > 0.97;

        if (firing) strike_fired +%= 1;

        return firing;
    }

    return out.fire;
}

pub fn draw(r: *gfx.Renderer, alpha: f32, eye: Vec3) void {
    if (phase == .off) return;

    for (1..count) |i| {
        if (!alive(i)) continue;

        const f = &fighters[i];
        const pos = f.state.prev.lerp(f.state.pos, alpha);

        dronemodels.drawArmed(r, f.kind, pos, dronemodels.basis(f.state), f.spin, f.gun.missile_wait <= 0, eye);
    }

    for (&missiles) |*m| {
        if (!m.active or !gfx.sphereVisible(m.pos, 0.4)) continue;

        const nose = m.vel.normalize();
        const side = nose.cross(math.up).normalize();

        dronemodels.drawBomb(r, fighters[m.owner].kind, m.pos, .{ .x = side, .y = side.cross(nose), .z = nose.neg() });
    }

    if (field.count > 0) strikeart.draw(r, &field, eye);
}

pub fn rank(i: usize) usize {
    var place: usize = 1;

    for (0..count) |k| {
        if (k == i or !fighters[k].live) continue;
        if (fighters[k].kills > fighters[i].kills or (fighters[k].kills == fighters[i].kills and fighters[k].deaths < fighters[i].deaths)) place += 1;
    }

    return place;
}
