const std = @import("std");
const shared = @import("shared");
const server = @import("main.zig");
const auth = @import("auth.zig");
const raceroom = @import("raceroom.zig");
const droneroom = @import("droneroom.zig");
const parry = @import("parry.zig");
const air_salvo = @import("air_salvo.zig");

const c = std.c;
const net = shared.net;
const math = shared.math;
const movement = shared.movement;
const weapons = shared.weapons;
const world = shared.world;
const terrain = shared.terrain;
const geom = shared.geom;
const nav = shared.nav;
const botmind = shared.botmind;
const team = shared.team;
const pointmatch = shared.pointmatch;
const shuttle = shared.badminton;
const swordgame = @import("swordgame.zig");
const survival_rules = shared.survival;
const robots = shared.robots;
const Vec3 = math.Vec3;
const Addr = server.Addr;

extern "c" fn recv(fd: c_int, buf: [*]u8, len: usize, flags: c_int) isize;
extern "c" fn send(fd: c_int, buf: [*]const u8, len: usize, flags: c_int) isize;

const max_hp: f32 = 100;
const regen_delay: f32 = 5;
const regen_rate: f32 = 14;
const human_timeout: f64 = 60;
const room_idle: f64 = 300;
const history = 64;
const bot_reaction: f32 = 0.45;
const push_extra: f32 = 20;
const push_haste: f32 = 1.8;
var chases: nav.Pool(8) = .{ .per_field = 1500, .per_tick = 3000 };

fn bounds() f32 {
    return terrain.play - 4;
}

fn chaseFor(r: *Room, slot: usize) ?*nav.Field {
    return chases.get(@as(u32, r.code) << 8 | @as(u32, @intCast(slot)), if (r.survival != null) nav.robotGoal(r.ents[slot].pos) else nav.goalFor(r.ents[slot].pos), r.tick);
}

var point_fields: nav.Pool(pointmatch.layouts * pointmatch.lanes) = .{ .per_field = 1500, .per_tick = 1500 };
var sides: team.Sides = .{};
var hubs: [4]Vec3 = undefined;
var hub_count: usize = 0;
var hub_fields: nav.Pool(4) = .{ .per_field = 1500, .per_tick = 1500 };

fn prepareHubs() void {
    var spots: [64]Vec3 = undefined;
    var n: usize = 0;

    for (world.weapon_spots) |s| {
        if (n == spots.len) break;

        spots[n] = s;
        n += 1;
    }

    for (world.spawns) |s| {
        if (n == spots.len) break;

        spots[n] = s;
        n += 1;
    }

    hub_count = botmind.pickHubs(spots[0..n], &hubs);
}

fn hubField(r: *Room, hub: u8) ?*nav.Field {
    if (hub >= hub_count) return null;

    return hub_fields.get(hub, nav.goalFor(hubs[hub]), r.tick);
}
const event_ring = 64;
const event_ticks = 12;

const Sample = struct {
    time: u32 = 0,
    pos: Vec3 = .{},
};

pub const Ent = struct {
    used: bool = false,
    bot: bool = false,
    spawned: bool = false,
    name: [net.name_len]u8 = @splat(0),
    acct: u32 = 0,
    addr: Addr = undefined,
    token: u32 = 0,
    nonce: u32 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    grounded: bool = true,
    jetpack: bool = false,
    aiming: bool = false,
    look: u8 = 0,
    colors: u16 = 0,
    weapon: u8 = 0,
    shots: u8 = 0,
    hp: f32 = max_hp,
    alive: bool = true,
    dead_t: f32 = 0,
    since_hurt: f32 = 10,
    kills: u32 = 0,
    deaths: u32 = 0,
    headshots: u32 = 0,
    streak: u32 = 0,
    best_streak: u32 = 0,
    attacker: u8 = net.none,
    warp: u8 = 0,
    joined_at: f64 = 0,
    seen_at: f64 = 0,
    input_at: f64 = 0,
    echo: u32 = 0,
    echo_at: f64 = 0,
    hit_ack: u16 = 0,
    grace: f32 = 0,
    pin_until: f64 = 0,
    hist: [history]Sample = @splat(.{}),
    body: movement.Player = .{ .pos = .{} },
    fire_cd: f32 = 1,
    seen: f32 = 0,
    stuck: f32 = 0,
    foe: u8 = net.none,
    mark: Vec3 = .{},
    mark_t: f32 = 0,
    detour_t: f32 = 0,
    detour_dir: Vec3 = .{},
    replanned: bool = false,
    mag: u16 = 0,
    reload: f32 = 0,
    ride: net.Ride = .{},
    control: air_salvo.Control = .{},
    mind: botmind.Mind = .{},
    way: ?Vec3 = null,
    way_key: usize = 0,
    way_at: u64 = 0,
    loud: f32 = 9,
    ev_ack: u16 = 0,
    ev_known: bool = false,
    scored: bool = false,
    swat: shared.parry.Timed = .{},
    swing: bool = false,
    lag: f32 = 0,
    view: u32 = 0,
    court_seq: ?u16 = null,
    racket: ?u8 = null,
    low: bool = false,
    slide: bool = false,
    whole: f32 = max_hp,
    stagger: f32 = 0,

    pub fn center(e: Ent) Vec3 {
        return e.pos.add(.{ .y = if (e.low) movement.low_height / 2.0 else movement.height / 2.0 });
    }

    pub fn eye(e: Ent) Vec3 {
        return e.pos.add(.{ .y = if (e.low) movement.low_eye else movement.eye_height });
    }
};

const Survival = struct {
    started: u64 = 0,
    spawn_t: f32 = survival_rules.first_rest_s,
    attackers: survival_rules.Attackers = .{},
    level: u16 = 1,
    misses: u8 = 0,
    // Keep a downed player's seat until the next run, even on reconnect.
    fallen: [survival_rules.crew_slots]u32 = @splat(0),

    fn seat(run: *const Survival, r: *const Room, acct: u32) ?usize {
        if (acct != 0) {
            for (run.fallen, 0..) |id, i| {
                if (id == acct) return i;
            }
        }
        for (run.fallen, 0..) |id, i| {
            if (id == 0 and !r.ents[i].used) return i;
        }
        return null;
    }
};

pub fn allowsBadminton(map: u8, rules: u8) bool {
    if (rules != team.bits(.tdm3) or !shared.maps.playable(map)) return false;
    const def = shared.maps.get(@fromBackingInt(@intCast(map))) orelse return false;
    return def.mode == .combat and map != @backingInt(terrain.Map.airspace);
}

pub fn allowsSword(map: u8, rules: u8) bool {
    if (rules != 0 or !shared.maps.playable(map)) return false;

    return shared.swordarena.allowed(@fromBackingInt(@intCast(map)));
}

pub const Room = struct {
    environment: shared.environment.Id = .midday,
    code: u16,
    ents: [net.max_slots]Ent = @splat(.{}),
    tick: u64 = 0,
    empty_since: f64,
    prng: std.Random.DefaultPrng,
    fill: u8,
    wanted_bots: u8 = 0,
    sniper_only: bool = false,
    trim: bool = false,
    hits_ok: u32 = 0,
    hits_bad: u32 = 0,
    events: [event_ring]net.Event = undefined,
    event_tick: [event_ring]u64 = @splat(0),
    event_total: u32 = 0,
    ground: [net.max_ground]?net.Ride = @splat(null),
    air: [net.max_air]?net.Ride = @splat(null),
    park_cursor: usize = 0,
    park_next: usize = 0,
    minutes: u8 = net.default_minutes,
    phase: net.Phase = .waiting,
    round: u4 = 0,
    phase_end: u64 = 0,
    mode: team.Mode = .ffa,
    battle: ?*const shared.maps.battle.Map = null,
    salvos: air_salvo.Pool = .{},
    score: [2]u16 = .{ 0, 0 },
    points: ?pointmatch.Match = null,
    survival: ?Survival = null,
    badminton: ?shuttle.online.Match = null,
    sword: ?swordgame.Game = null,
    duel: parry.State = .{},

    fn roundTicks(r: Room) u64 {
        return @as(u64, net.matchMinutes(r.minutes)) * 60 * net.tick_hz;
    }

    fn clock(r: Room) net.Clock {
        const left: u64 = switch (r.phase) {
            .live => if (r.survival) |run| r.tick -| run.started else r.phase_end -| r.tick,
            .results => r.phase_end -| r.tick,
            else => r.roundTicks(),
        };

        return .{ .phase = r.phase, .minutes = r.minutes, .round = r.round, .left_ds = @intCast(@min(65535, (left * 10 + net.tick_hz - 1) / net.tick_hz)) };
    }

    fn openBadminton(r: *Room, mode: shuttle.Mode) void {
        r.mode = .tdm3;
        const serial = if (r.badminton) |*m| m.state.serial +% 1 else 0;
        r.badminton = .init(mode, shuttle.placement.locate(mode == .duel, true), r.prng.random().int(u64));
        r.badminton.?.state.serial = serial;
    }

    fn courtInput(r: *Room, m: *shuttle.online.Match, slot: usize, in: net.Input, now: f64, stale: bool) void {
        if (in.flags & net.InFlag.loading != 0 or r.phase == .results) return;
        const e = &r.ents[slot];
        if (stale) return r.courtPress(m, slot, in);
        if (!e.spawned) {
            e.spawned = true;
            e.pos = m.home(slot);
            e.warp +%= 1;
            if (r.phase == .waiting) r.startRound();
        } else {
            const elapsed: f32 = @floatCast(std.math.clamp(now - e.input_at, 0, 0.5));
            if (m.valid(slot, in.pos) and e.pos.distance(in.pos) <= 0.8 + elapsed * 15) {
                e.pos = in.pos;
                e.vel = in.vel;
            } else e.warp +%= 1;
        }
        e.input_at = now;
        e.yaw = in.yaw;
        e.pitch = in.pitch;
        e.grounded = in.flags & net.InFlag.grounded != 0;
        e.weapon = weapons.knife;
        e.racket = net.Racket.requested(in.weapon);
        e.look = shared.characters.normalize(in.look);
        e.colors = in.colors;
        r.courtPress(m, slot, in);
    }

    fn courtPress(r: *Room, m: *shuttle.online.Match, slot: usize, in: net.Input) void {
        const press = in.badminton orelse return;
        const e = &r.ents[slot];
        if (!e.spawned) return;
        if (e.court_seq) |seq| {
            if (!net.newer(press.seq, seq)) return;
        }
        e.court_seq = press.seq;
        m.press(@intCast(slot), e.pos, press);
    }

    fn stepBadminton(r: *Room, m: *shuttle.online.Match, dt: f32) void {
        const n = m.mode.capacity();
        var players: [6]shuttle.online.Player = undefined;
        for (r.ents[0..n], players[0..n]) |e, *p| p.* = .{ .pos = e.pos, .bot = e.bot };
        const winner = m.step(players[0..n], dt);
        const ball = if (m.state.phase == .rally) m.flight.at(m.state.age) else null;
        for (r.ents[0..n], players[0..n], 0..) |*e, p, i| {
            if (!e.bot) continue;
            const way = m.ahead(i);
            const base = std.math.atan2(way.x, way.z);
            e.vel = p.pos.sub(e.pos).scale(1 / dt);
            if (ball) |at| {
                const seen = at.sub(p.pos);
                const side = way.cross(math.up);
                const retreat = m.receiver == @as(u8, @intCast(i)) and m.pending == null and e.vel.dot(way) < -1;
                const offset = if (retreat)
                    std.math.copysign(@as(f32, 1.18), -e.vel.dot(side))
                else
                    std.math.clamp(std.math.atan2(-seen.dot(side), seen.dot(way)), -0.45, 0.45);
                const pitch = std.math.atan2(seen.y - 1.55, @max(0.6, seen.flatLength()));
                e.yaw = turnToward(e.yaw, base + offset, 7 * dt);
                e.pitch += (std.math.clamp(pitch, -0.35, 0.7) - e.pitch) * @min(1, 12 * dt);
            } else {
                e.yaw = base;
                e.pitch = 0;
            }
            e.pos = p.pos;
            e.weapon = weapons.knife;
            e.grounded = true;
        }
        if (winner) |side| {
            r.score[side] += 1;
            if (r.score[side] >= shuttle.goal) r.endRound();
        }
    }

    pub fn openSurvival(r: *Room) void {
        if (shared.maps.battle.get(terrain.current) != null) return;

        r.mode = .ffa;
        r.survival = .{};
    }

    fn clearSurvival(r: *Room) void {
        r.survival = .{};
        r.score = .{ 0, 0 };

        for (r.ents[survival_rules.crew_slots..]) |*e| e.* = .{};
    }

    fn stepSurvival(r: *Room, run: *Survival, dt: f32) void {
        for (r.ents[0..survival_rules.crew_slots]) |e| {
            if (e.used and e.spawned and e.alive) break;
        } else {
            r.endRound();
            return;
        }

        const at = survival_rules.levelAt(r.score[0]);

        if (at != run.level) {
            run.level = at;
            run.spawn_t = @max(run.spawn_t, survival_rules.level_rest_s);
        }

        run.attackers.tick(dt);
        run.spawn_t -= dt;
        if (run.spawn_t > 0) return;

        var living: usize = 0;
        for (r.ents[survival_rules.crew_slots..]) |e| {
            if (e.used and e.alive) living += 1;
        }
        if (living >= survival_rules.crowd(at)) return;

        for (r.ents[survival_rules.crew_slots..][0..survival_rules.crowd(at)], survival_rules.crew_slots..) |*e, i| {
            if (e.used and (e.alive or e.dead_t < robots.return_s)) continue;

            const spot = r.robotSpot(run.misses);

            if (spot == null and nav.ready() and run.misses < robots.patience) {
                run.misses += 1;
                run.spawn_t = robots.retry_s;

                return;
            }

            if (e.used) r.revive(i) else r.addBot();

            if (spot) |p| r.settle(i, p);

            run.misses = 0;
            run.spawn_t = survival_rules.spawn_gap;

            return;
        }
    }

    fn robotSpot(r: *Room, misses: u8) ?Vec3 {
        var crew: [survival_rules.crew_slots]robots.Watcher = undefined;
        var others: [survival_rules.max_enemies]Vec3 = undefined;
        var n: usize = 0;
        var m: usize = 0;
        var who: usize = 0;

        for (r.ents, 0..) |e, i| {
            if (!e.used or !e.alive or !e.spawned) continue;

            if (e.bot) {
                if (m == others.len) continue;

                others[m] = e.pos;
                m += 1;
            } else if (n < crew.len) {
                crew[n] = .{ .pos = e.pos, .look = math.flatDir(e.yaw) };
                who = i;
                n += 1;
            }
        }

        if (n == 0 or !nav.ready()) return null;

        return robots.place(r.prng.random(), crew[0..n], others[0..m], chaseFor(r, who), bounds() - 5, misses);
    }

    fn settle(r: *Room, slot: usize, at: Vec3) void {
        const e = &r.ents[slot];

        e.pos = at;
        e.body = movement.Player.spawn(at);
        e.mark = at;
        e.mark_t = 0;
        r.resetHistory(slot);
    }

    fn equip(r: *Room, slot: usize) void {
        const at = survival_rules.levelAt(r.score[0]);
        const kind = robots.slotKind(slot);
        const e = &r.ents[slot];

        e.look = robots.lookOf(kind);
        e.name = net.nameOf(robots.names[@backingInt(kind)]);
        e.whole = max_hp * robots.health(kind, at);
        e.hp = e.whole;
        e.weapon = if (r.sniper_only) weapons.sniper_only_gun else robots.weapon(r.prng.random(), kind, at);
        e.mag = weapons.specs[e.weapon].mag;
        e.mind.persona = robots.persona(kind, slot);
        e.stagger = 0;
        e.aiming = false;
        e.slide = false;
    }

    fn sturdy(r: *const Room, slot: usize) bool {
        return r.survival != null and r.ents[slot].bot and robots.of(robots.slotKind(slot)).sturdy;
    }

    fn soaked(r: *const Room, from: usize, h: net.Hit) f32 {
        const e = r.ents[h.target];

        if (r.survival == null or !e.bot) return h.amount;

        return robots.soak(robots.slotKind(h.target), h.amount, r.ents[from].pos, e.pos, e.yaw, h.head, h.splash);
    }

    fn stumble(r: *Room, slot: usize, dt: f32) void {
        const b = &r.ents[slot];

        b.stagger -= dt;
        movement.stepBot(&b.body, .{ .yaw = b.yaw }, world.pieces);
        b.pos = b.body.pos;
        b.vel = b.body.vel;
        b.grounded = b.body.grounded;
        b.slide = false;
    }

    pub fn openPoints(r: *Room, mode: shared.points.Mode) void {
        if (std.mem.indexOfScalar(terrain.Map, &shared.pointplaces.maps, terrain.current) == null) return;

        r.mode = .tdm5;
        r.points = .{};
        r.beginPoints(mode, 0);
    }

    fn beginPoints(r: *Room, mode: shared.points.Mode, attackers: u8) void {
        const m = if (r.points) |*p| p else return;

        m.start(mode, attackers);

        if (mode == .hill) return;

        m.state.clock += push_extra;
        m.state.haste = push_haste;
    }

    fn startRound(r: *Room) void {
        r.phase = .live;
        if (r.survival) |*run| {
            run.started = r.tick;
            server.log("room {d}: survival run {d} started", .{ r.code, r.round });
            return;
        }
        r.phase_end = r.tick + r.roundTicks();
        server.log("room {d}: round {d} started, {d} min, {d} humans {d} bots", .{ r.code, r.round, r.minutes, r.humans(), r.bots() });
    }

    fn endRound(r: *Room) void {
        r.phase = .results;
        parry.clear(r);
        r.phase_end = r.tick + @as(u64, @intFromFloat(net.results_s * net.tick_hz));

        for (&r.ents, 0..) |*e, i| {
            if (!e.used or e.bot) continue;

            const score: shared.economy.Score = .{ .kills = e.kills, .deaths = e.deaths, .slot = i };
            var place: u8 = 1;
            for (&r.ents, 0..) |*other, j| {
                if (!other.used or (r.survival != null and other.bot)) continue;
                const other_score: shared.economy.Score = .{ .kills = other.kills, .deaths = other.deaths, .slot = j };
                if (other_score.ahead(score)) place += 1;
            }
            if (r.points) |m| {
                if (m.state.winner) |side| place = if (side == team.of(@intCast(i))) 1 else 2;
            } else if (r.mode.active() and r.score[0] != r.score[1]) place = if (r.score[team.of(@intCast(i))] > r.score[1 - team.of(@intCast(i))]) 1 else 2;
            reportStats(e.*, place);
            e.scored = true;
        }

        server.log("room {d}: round {d} over", .{ r.code, r.round });
    }

    fn restartRound(r: *Room, now: f64) void {
        r.round +%= 1;
        r.salvos = .{};
        r.score = .{ 0, 0 };

        if (r.survival != null) r.clearSurvival();
        if (r.badminton) |*m| r.openBadminton(m.mode);
        if (r.sword) |*s| s.again();
        if (r.points) |m| r.beginPoints(m.mode, @intCast(r.round & 1));

        parry.clear(r);

        for (&r.ents, 0..) |*e, i| {
            if (!e.used) continue;

            e.kills = 0;
            e.deaths = 0;
            e.headshots = 0;
            e.streak = 0;
            e.best_streak = 0;
            e.attacker = net.none;
            e.scored = false;
            e.joined_at = now;
            r.revive(i);
            e.grace = 3;

            if (e.bot) continue;

            if (r.battle != null) {
                e.control = .{};
                e.spawned = false;
                e.ride = .{};
                continue;
            }
            e.pos = r.spawnFor(false, i);
            e.warp +%= 1;
            e.pin_until = now + 1;
            r.resetHistory(i);
        }

        r.startRound();
    }

    pub fn pushEvent(r: *Room, e: net.Event) void {
        const at = r.event_total % event_ring;
        var copy = e;

        copy.seq = @truncate(r.event_total +% 1);
        r.events[at] = copy;
        r.event_tick[at] = r.tick;
        r.event_total +%= 1;
    }

    fn park(r: *Room, ride: net.Ride) void {
        if (!ride.valid() or !ride.carriesCar()) return;

        var rest = ride;

        rest.flags &= ~(net.RideFlag.occupied | net.RideFlag.passenger | net.RideFlag.seat_bits | net.RideFlag.horn);

        const keep: ?net.Ride = if (ride.flags & net.RideFlag.wrecked != 0) null else rest;

        switch (ride.kind) {
            net.RideKind.ground => r.ground[ride.index] = keep,
            else => r.air[ride.index] = keep,
        }
    }

    pub fn rand(r: *Room) f32 {
        return r.prng.random().float(f32);
    }

    pub fn time(r: *const Room) u32 {
        return @intFromFloat(@as(f64, @floatFromInt(r.tick)) * net.tick_ms);
    }

    fn humans(r: Room) u8 {
        var n: u8 = 0;

        for (r.ents) |e| {
            if (e.used and !e.bot) n += 1;
        }

        return n;
    }

    fn expired(r: *Room, t: f64) bool {
        if (r.humans() > 0) {
            r.empty_since = t;

            return false;
        }

        return t - r.empty_since > room_idle;
    }

    fn bots(r: Room) u8 {
        var n: u8 = 0;

        for (r.ents) |e| {
            if (e.used and e.bot) n += 1;
        }

        return n;
    }

    fn limit(r: Room) usize {
        if (r.badminton) |*m| return m.mode.capacity();
        if (r.sword) |*s| return s.capacity();
        return if (r.mode.active()) r.mode.capacity() else r.ents.len;
    }

    fn free(r: *Room) ?u8 {
        const start: usize = if (r.survival != null) survival_rules.crew_slots else 0;
        for (r.ents[start..r.limit()], start..) |e, i| {
            if (!e.used) return @intCast(i);
        }

        return null;
    }

    fn freeIn(r: *Room, side: u8) ?u8 {
        for (r.ents[0..r.limit()], 0..) |e, i| {
            if (!e.used and team.of(@intCast(i)) == side) return @intCast(i);
        }

        return null;
    }

    fn humansOn(r: Room, side: u8) u8 {
        var n: u8 = 0;

        for (r.ents[0..r.limit()], 0..) |e, i| {
            if (e.used and !e.bot and team.of(@intCast(i)) == side) n += 1;
        }

        return n;
    }

    fn pickTeam(r: Room) ?u8 {
        const a = r.humansOn(0);
        const b = r.humansOn(1);
        const room = r.limit() / 2;

        if (a >= room and b >= room) return null;

        if (a >= room) return 1;

        if (b >= room) return 0;

        return if (b < a) 1 else 0;
    }

    fn stepPoints(r: *Room, m: *pointmatch.Match, dt: f32) void {
        var on: [2]u8 = .{ 0, 0 };
        var home: [2]u8 = .{ 0, 0 };

        m.ready(world.pieces);

        for (r.ents, 0..) |e, i| {
            if (!e.used or !e.alive or !e.spawned) continue;

            const side = team.of(@intCast(i));

            if (m.zone.holds(e.pos)) on[side] += 1;
            if (m.nearHome(i, e.pos)) home[side] += 1;
        }

        _ = m.step(dt, on, home);

        r.score = m.state.score();

        if (m.state.phase == .over) return r.endRound();

        r.phase_end = r.tick + 60 * net.tick_hz;
    }

    fn seatAt(r: *Room, slot: usize, now: f64) void {
        const m = if (r.points) |*p| p else return;
        const e = &r.ents[slot];

        m.spawned(slot);

        if (e.bot) return;

        e.pos = m.seat(team.of(@intCast(slot)));
        e.warp +%= 1;
        e.pin_until = now + 1;
        r.resetHistory(slot);
    }

    fn scoreKill(r: *Room, side: u8) void {
        if (r.points != null) return;

        r.score[side & 1] +|= 1;

        const goal = if (r.battle != null) shared.battle.team_goal else r.mode.winScore();
        if (r.phase == .live and r.score[side & 1] >= goal) r.phase_end = r.tick;
    }

    fn spawnPoint(r: *Room, avoid_bots: bool) Vec3 {
        return r.spawnFor(avoid_bots, null);
    }

    fn spawnFor(r: *Room, avoid_bots: bool, self: ?usize) Vec3 {
        if (r.badminton) |*m| return m.home(self orelse 0);
        if (r.sword) |*s| return s.match.home(self orelse 0).pos;
        if (r.points) |*m| return m.seat(team.of(@intCast(self orelse 0)));

        if (world.spawns.len == 0) return .{ .y = 2 };

        const mine: ?u8 = if (r.mode.active() and self != null) team.of(@intCast(self.?)) else null;
        var cand: [64]u16 = undefined;
        var n: usize = 0;

        if (mine) |side| {
            for (sides.list(side)) |i| {
                if (n == cand.len) break;

                cand[n] = i;
                n += 1;
            }
        }

        if (n == 0) {
            for (0..@min(world.spawns.len, cand.len)) |i| {
                cand[n] = @intCast(i);
                n += 1;
            }
        }

        var scores: [64]f32 = undefined;

        for (cand[0..n], 0..) |si, k| {
            const s = world.spawns[si];
            var nearest: f32 = 1e9;

            for (r.ents, 0..) |e, j| {
                if (!e.used or !e.alive or !e.spawned or (e.bot and !avoid_bots)) continue;

                if (mine) |side| {
                    if (team.of(@intCast(j)) == side) continue;
                }

                nearest = @min(nearest, e.pos.distance(s));
            }

            scores[k] = @min(nearest, 80) + r.rand() * 12;
        }

        var best: usize = 0;
        var best_score: f32 = -1e9;
        var checked: u8 = 0;

        while (checked < 3) : (checked += 1) {
            var top: ?usize = null;

            for (scores[0..n], 0..) |v, i| {
                if (v > -1e8 and (top == null or v > scores[top.?])) top = i;
            }

            const i = top orelse break;
            const score = scores[i] - r.exposure(world.spawns[cand[i]], self);

            scores[i] = -1e9;

            if (score > best_score) {
                best_score = score;
                best = i;
            }
        }

        return world.spawns[cand[best]];
    }

    fn exposure(r: *Room, at: Vec3, self: ?usize) f32 {
        const head = at.add(.{ .y = movement.eye_height });
        var cost: f32 = 0;

        for (r.ents, 0..) |e, i| {
            if (!e.used or !e.alive or !e.spawned or i == self) continue;

            if (self) |me| {
                if (r.mode.active() and team.of(@intCast(me)) == team.of(@intCast(i))) continue;
            }

            const to = head.sub(e.eye());
            const d = to.length();

            if (d > 60) continue;

            if (d < 1 or movement.raycast(world.pieces, e.eye(), to.scale(1 / d), d - 0.3) == null) cost += if (e.bot) 12 else 20;
        }

        return cost;
    }

    fn crowded(r: *Room, slot: usize, at: Vec3) bool {
        for (r.ents, 0..) |o, i| {
            if (i == slot or !o.used or !o.alive or !o.spawned) continue;

            if (o.pos.distance(at) < 2) return true;
        }

        return false;
    }

    pub fn addBot(r: *Room) void {
        const slot = r.free() orelse return;
        if (r.badminton) |*m| m.release(slot);
        const at = r.spawnFor(true, slot);
        const weapon = botWeapon(r);
        var e: Ent = .{ .used = true, .bot = true, .spawned = true, .pos = at, .weapon = weapon };
        e.look = shared.characters.bot(slot);
        e.name = net.nameOf(net.callsigns[slot]);
        e.body = movement.Player.spawn(at);
        e.mag = weapons.specs[weapon].mag;
        e.yaw = if (r.points) |*m| m.facing(at) else r.rand() * std.math.pi * 2;
        e.mind = botmind.Mind.init(slot);
        r.ents[slot] = e;
        if (r.survival != null) r.equip(slot);
        r.resetHistory(slot);
    }

    fn engaged(r: *Room, slot: usize) bool {
        const e = r.ents[slot];

        if (!e.alive) return false;

        if (e.foe < r.ents.len and r.ents[e.foe].used and !r.ents[e.foe].bot and e.mind.mode != .roam) return true;
        if (e.attacker < r.ents.len and r.ents[e.attacker].used and !r.ents[e.attacker].bot and e.since_hurt < 5) return true;

        for (r.ents) |o| {
            if (o.used and !o.bot and o.attacker == slot and o.since_hurt < 5) return true;
        }

        return false;
    }

    fn removeBot(r: *Room, force: bool, side: ?u8) bool {
        var pick: ?usize = null;
        var rank: u8 = 3;
        var i: usize = r.ents.len;

        while (i > 0) {
            i -= 1;

            if (!r.ents[i].used or !r.ents[i].bot) continue;

            if (side) |t| {
                if (team.of(@intCast(i)) != t) continue;
            }

            const k: u8 = if (!r.ents[i].alive) 0 else if (!r.engaged(i)) 1 else 2;

            if (k < rank) {
                rank = k;
                pick = i;
            }
        }

        const slot = pick orelse return false;

        if (rank == 2 and !force) return false;

        r.ents[slot] = .{};

        return true;
    }

    fn wantedBots(r: Room) u8 {
        if (r.battle != null) return 0;
        const h = r.humans();
        if (r.sword) |*s| return if (h == 0) 0 else @as(u8, @intCast(s.capacity())) -| h;

        if (r.mode.active()) return if (h == 0) 0 else @as(u8, @intCast(r.limit())) -| h;

        return if (h == 0) 0 else if (r.wanted_bots > 0) r.wanted_bots else r.fill -| h;
    }

    fn balance(r: *Room) void {
        if (r.survival != null) {
            if (r.humans() == 0) {
                r.clearSurvival();
                parry.clear(r);
                r.phase = .waiting;
            }
            return;
        }

        const want = r.wantedBots();
        var b = r.bots();

        r.trim = false;

        while (b > want) : (b -= 1) {
            if (r.removeBot(false, null)) continue;

            r.trim = true;

            break;
        }

        while (b < want and r.free() != null) : (b += 1) r.addBot();
    }

    fn resetHistory(r: *Room, slot: usize) void {
        const e = &r.ents[slot];

        for (&e.hist) |*s| s.* = .{ .time = r.time(), .pos = e.pos };
    }

    pub fn rewind(r: *const Room, slot: usize, at: u32) Vec3 {
        const e = r.ents[slot];
        const now_ms = r.time();
        const t = std.math.clamp(at, now_ms -| 600, now_ms);
        var before: ?Sample = null;
        var after: ?Sample = null;

        for (e.hist) |s| {
            if (s.time <= t and (before == null or s.time > before.?.time)) before = s;
            if (s.time >= t and (after == null or s.time < after.?.time)) after = s;
        }

        const a = before orelse return (after orelse return e.pos).pos;
        const b = after orelse return a.pos;

        if (b.time == a.time) return a.pos;

        const k = @as(f32, @floatFromInt(t - a.time)) / @as(f32, @floatFromInt(b.time - a.time));

        return a.pos.lerp(b.pos, k);
    }

    pub fn damage(r: *Room, slot: usize, amount: f32, from: u8, head: bool) void {
        const e = &r.ents[slot];

        if (r.phase == .results or !e.used or !e.alive or !e.spawned) return;

        if (r.survival != null and from < r.ents.len and from != slot and r.ents[from].bot == e.bot) return;

        if (r.mode.active() and from < r.ents.len and from != slot and !team.hostile(r.mode, from, @intCast(slot))) return;

        if (r.points) |*m| if (from != slot and m.safe(slot)) return;

        const before = e.hp;

        e.hp -= amount;
        e.since_hurt = 0;
        e.attacker = from;

        if (r.survival) |*run| {
            if (e.bot and robots.broke(before, e.hp, e.whole)) {
                e.stagger = robots.of(robots.slotKind(slot)).stagger;
                run.attackers.cancel(slot, e.stagger + 0.4);
            }

            if (e.bot and e.hp <= 0) run.attackers.cancel(slot, 0);
        }

        if (e.bot) e.seen = @max(e.seen, bot_reaction);

        if (e.hp > 0) return;

        e.hp = 0;
        e.alive = false;
        e.jetpack = false;
        e.dead_t = if (r.points != null or r.survival != null) 0 else if (e.bot) net.bot_respawn_s else net.respawn_s;
        if (r.survival) |*run| {
            if (!e.bot) run.fallen[slot] = e.acct;
            e.ride = .{};
        }
        if (r.battle != null) {
            e.dead_t = shared.battle.back_time;
            e.control = .{};
            e.ride = .{};
        }
        e.deaths +|= 1;
        e.streak = 0;

        if (from < r.ents.len and from != slot and r.ents[from].used) {
            const k = &r.ents[from];

            k.kills +|= 1;
            k.streak +|= 1;
            k.best_streak = @max(k.best_streak, k.streak);

            if (head) k.headshots +|= 1;

            if (r.survival != null and e.bot and !k.bot) r.score[0] +|= 1;
            if (r.mode.active()) r.scoreKill(team.of(from));
            if (r.battle != null and !r.mode.active() and k.kills >= shared.battle.solo_goal) r.phase_end = r.tick;
        }

        var a: [net.name_len]u8 = @splat(0);

        if (from < r.ents.len) a = r.ents[from].name;

        server.log("room {d}: {s} downed {s}", .{ r.code, net.nameSlice(&a), net.nameSlice(&e.name) });
    }

    fn hitAllowed(r: *const Room, in: net.Input) bool {
        return !r.sniper_only or in.weapon == weapons.sniper_only_gun;
    }

    fn hitKind(in: net.Input, h: net.Hit) parry.StrikeKind {
        if (h.splash or h.soft or in.ride.kind != net.RideKind.none or in.weapon >= weapons.specs.len) return .other;

        return if (weapons.isMelee(weapons.specs[in.weapon])) .melee else .bullet;
    }

    // Battle shares the infantry health byte. Convert hull damage to a
    // percentage here so a client cannot choose the target's durability.
    fn hullHp(d: net.Ride) f32 {
        return switch (d.kind) {
            net.RideKind.ground => shared.vehicle.specs[d.index].hp,
            net.RideKind.fighter => shared.hangar.hull_hp[d.model],
            net.RideKind.ship => shared.ship.specs[d.index % 2].hp,
            net.RideKind.truck => shared.samtruck.max_hp,
            else => max_hp,
        };
    }

    fn available(r: *const Room, slot: usize, d: net.Ride) bool {
        const map = r.battle orelse return false;
        if (!d.valid() or !d.drives() or d.flags & net.RideFlag.wrecked != 0) return false;
        switch (d.kind) {
            net.RideKind.ground => if (d.index >= shared.vehicle.count) return false,
            net.RideKind.fighter => if (d.index >= map.jets.len and d.index != map.jets.len + slot) return false,
            net.RideKind.ship => if (d.index >= map.ships.len) return false,
            net.RideKind.truck => if (d.index >= map.trucks.len or !shared.samtruck.fielded(d.index)) return false,
            else => return false,
        }
        for (&r.ents, 0..) |*other, i| {
            if (slot == i or !other.used or !other.alive or !other.spawned) continue;
            if (other.ride.kind == d.kind and other.ride.index == d.index) return false;
        }
        return true;
    }

    fn validHit(r: *Room, shooter: usize, h: net.Hit) bool {
        if (h.target >= r.ents.len or h.target == shooter) return false;

        if (r.mode.active() and !team.hostile(r.mode, @intCast(shooter), h.target)) return false;

        const s = r.ents[shooter];
        const t = r.ents[h.target];

        if (!s.alive or !t.used or !t.alive or !t.spawned) return false;
        if (r.survival != null and (!s.spawned or s.bot == t.bot)) return false;

        if (h.hull) {
            if (r.battle == null or !s.spawned or !t.ride.drives() or h.amount <= 0 or h.amount > 2500) return false;
            if (t.ride.kind == net.RideKind.fighter and t.ride.flags & net.RideFlag.grounded == 0 and !air_salvo.clientImpact(s.ride, h.amount)) return false;
            if (h.at.distance(s.pos) > 3000) return false;
            if (!(h.at.distance(t.ride.pos) < 15 or h.at.distance(r.rewind(h.target, h.view)) < 15)) return false;
            return r.ents[shooter].control.impact(s.ride, r.tick, h.amount);
        }
        if (r.battle != null and (!s.spawned or t.ride.drives())) return false;
        if (h.amount <= 0 or h.amount > 400) return false;

        const then = r.rewind(h.target, h.view);
        const now_pos = t.pos;
        const reach: f32 = if (h.splash) 3.5 else 2.4;
        const near_then = h.at.distance(then.add(.{ .y = 1 })) < reach;
        const near_now = h.at.distance(now_pos.add(.{ .y = 1 })) < reach;

        if (!near_then and !near_now) return false;

        if (h.splash) return h.at.distance(s.eye()) < weapons.longest + 10;

        const eye = s.eye();
        const to = h.at.sub(eye);
        const dist = to.length();

        if (dist > weapons.longest + 10) return false;

        if (dist < 1.5) return true;

        const dir = to.scale(1 / dist);
        const wall = movement.raycast(world.pieces, eye, dir, dist);

        if (wall) |w| return w.t > dist - 1.2;

        return true;
    }

    pub fn onInput(r: *Room, slot: usize, addr: Addr, in: net.Input, now: f64) void {
        const e = &r.ents[slot];

        const stale = (e.echo != 0 or e.echo_at != 0) and in.time -% e.echo >= 0x8000_0000;
        if (!stale) {
            e.addr = addr;
            e.seen_at = now;
            e.echo = in.time;
            e.echo_at = now;
            e.view = in.view;
        } else if (r.sword != null) return;

        if (r.badminton) |*m| return r.courtInput(m, slot, in, now, stale);
        if (r.sword) |*s| {
            if (in.flags & net.InFlag.loading != 0) return;
            if (r.phase == .waiting) r.startRound();

            return s.hear(e, slot, in, now, r.time());
        }
        if (r.survival != null and (!e.alive or r.phase == .results)) return;
        if (!stale) parry.hear(e, in.seen, r.time());

        for (in.events[0..in.event_count]) |ev| {
            if (e.ev_known and !net.newer(ev.seq, e.ev_ack)) continue;

            e.ev_ack = ev.seq;
            e.ev_known = true;

            if (r.phase == .results) continue;

            if (ev.kind == .salvo) {
                if (r.battle == null or !e.spawned or !e.alive or !e.ride.drives()) continue;
                if (ev.what > net.Salvo.flare or ev.pos.distance(e.pos) > 80 or ev.vel.length() > 2000) continue;
                air_salvo.relay(r, slot, ev);
                continue;
            }
            if (ev.kind == .swing) {
                parry.press(r, slot, ev.what != 0, ev.at);

                continue;
            }

            if (r.sniper_only) continue;

            if (ev.kind == .claim) {
                parry.claim(r, @intCast(slot), ev, if (in.pos.distance(e.pos) < 3) in.pos else e.pos);

                continue;
            }

            if (!ev.valid()) continue;

            var out = ev;

            out.slot = @intCast(slot);

            if (out.kind == .boom) {
                parry.boomed(r, out.slot, out);

                continue;
            }

            r.pushEvent(out);
            parry.fired(r, out.slot, out);
        }

        for (in.hits[0..in.hit_count]) |h| {
            if (!net.newer(h.id, e.hit_ack)) continue;

            e.hit_ack = h.id;

            if (r.hitAllowed(in) and r.validHit(slot, h)) {
                r.hits_ok += 1;
                if (h.hull) {
                    r.damage(h.target, h.amount * max_hp / hullHp(r.ents[h.target].ride), @intCast(slot), false);
                    continue;
                }
                parry.strike(r, .{ .from = @intCast(slot), .to = h.target, .kind = hitKind(in, h), .amount = r.soaked(slot, h), .head = h.head and !h.splash and !r.sturdy(h.target), .group = 1 << 40 | @as(u64, slot) << 16 | h.id, .shot = h.shot });
            } else {
                r.hits_bad += 1;
            }
        }

        if (stale or in.flags & net.InFlag.loading != 0) return;

        if (r.battle != null) {
            if (r.phase == .results) return;
            if (in.flags & net.InFlag.wrecked != 0) {
                r.damage(slot, max_hp, net.none, false);
                return;
            }
            if (in.flags & net.InFlag.alive == 0) return;
            if (@abs(in.pos.x) > terrain.half + 20 or @abs(in.pos.z) > terrain.half + 20 or in.pos.y < -60 or in.pos.y > 1500) return;
            if (in.ride.kind != net.RideKind.none) {
                if (!r.available(slot, in.ride) or in.pos.distance(in.ride.pos) > 50) return;
            } else if (!e.spawned or !e.alive) return;
            if (!e.alive) {
                if (e.dead_t > 0) return;
                r.revive(slot);
                e.spawned = false;
            }
            if (in.ride.kind != e.ride.kind or in.ride.index != e.ride.index or in.ride.model != e.ride.model) {
                e.control.lock = .{};
                e.control.burst = .{};
                e.control.pair = null;
                e.control.launched = @splat(0);
                e.control.parked = 0;
            }
            e.ride = in.ride;
        } else {
            e.ride = if (in.ride.kind <= net.RideKind.air and in.ride.valid()) in.ride else .{};
        }

        if (r.points != null) e.ride = .{};

        if (r.battle == null and e.ride.kind != net.RideKind.none) r.park(e.ride);

        if (!e.spawned) {
            const taken = r.crowded(slot, in.pos);

            e.spawned = true;
            e.grace = 2;
            e.pos = in.pos;

            if (r.battle == null and (taken or r.mode.active())) {
                e.pos = r.spawnFor(true, slot);
                e.warp +%= 1;
                e.pin_until = now + 1;
            }

            if (r.points) |*m| m.spawned(slot);

            r.resetHistory(slot);

            if (r.phase == .waiting) r.startRound();
        }

        const dt: f32 = @floatCast(@max(0.016, @min(1, now - e.input_at)));

        e.input_at = now;

        const bound = terrain.half + 20;
        const foot_altitude = e.ride.kind == net.RideKind.none and
            (e.pos.y >= 1500 or e.jetpack or in.flags & net.InFlag.jetpack != 0);
        const inside = @abs(in.pos.x) < bound and @abs(in.pos.z) < bound and in.pos.y > -60 and (in.pos.y < 1500 or foot_altitude);

        if (r.points) |*m| {
            if (e.alive and now >= e.pin_until and m.strays(slot, in.pos, 2.5)) r.seatAt(slot, now);
        }

        const moved = in.pos.distance(e.pos);
        var at_spawn = false;

        for (world.spawns) |s| {
            if (s.distance(in.pos) < 2.5) at_spawn = true;
        }

        const pinned = now < e.pin_until and moved > 3;

        if (!pinned) e.pin_until = 0;

        if (pinned) {} else if (inside and (e.grace > 0 or at_spawn or moved < 150 * dt + 4)) {
            e.pos = in.pos;
        } else if (e.alive) {
            e.warp +%= 1;
        }

        e.vel = in.vel;
        e.yaw = in.yaw;
        e.pitch = in.pitch;
        e.weapon = if (r.sniper_only) weapons.sniper_only_gun else if (in.weapon < weapons.specs.len) in.weapon else 0;
        e.aiming = in.flags & net.InFlag.aiming != 0;
        e.grounded = in.flags & net.InFlag.grounded != 0;
        e.jetpack = e.alive and !pinned and inside and e.ride.kind == net.RideKind.none and (in.flags & net.InFlag.jetpack != 0);
        e.low = in.flags & net.InFlag.low != 0 and e.ride.kind == net.RideKind.none;
        e.slide = e.low and in.flags & net.InFlag.slide != 0;
        e.look = shared.characters.normalize(in.look);
        e.colors = in.colors;
        if (in.shots != e.shots) e.loud = 0;

        e.shots = in.shots;

        if (r.survival != null and e.pos.y < movement.kill_y) r.damage(slot, 1e6, net.none, false);
    }

    pub fn join(r: *Room, addr: Addr, name: [net.name_len]u8, acct: u32, nonce: u32, now: f64) ?usize {
        for (r.ents, 0..) |e, i| {
            if (e.used and !e.bot and e.nonce == nonce and e.addr.addr == addr.addr and e.addr.port == addr.port) return i;
        }

        if (r.survival != null and acct != 0) {
            // A fresh login for the same account replaces its transport, not
            // its life, score or teammates. In particular a solo run must not
            // briefly become empty and reset during a reconnect.
            for (&r.ents, 0..) |*e, i| {
                if (!e.used or e.bot or e.acct != acct) continue;

                e.addr = addr;
                e.nonce = nonce;
                e.token = shared.login.seatToken();
                e.seen_at = now;
                e.input_at = now;
                e.echo = 0;
                e.echo_at = 0;
                e.hit_ack = 0;
                e.ev_known = false;
                return i;
            }
        }
        if (acct != 0) evict(acct);

        if (r.humans() >= net.max_humans) return null;

        var slot: usize = 0;

        if (r.survival) |*run| {
            slot = run.seat(r, acct) orelse return null;
        } else if (r.mode.active()) {
            const side = r.pickTeam() orelse return null;

            if (r.freeIn(side) == null and !r.removeBot(true, side)) return null;

            slot = r.freeIn(side) orelse return null;
        } else {
            if (r.free() == null) _ = r.removeBot(true, null);

            slot = r.free() orelse return null;
        }

        var e: Ent = .{ .used = true, .addr = addr, .nonce = nonce, .acct = acct, .joined_at = now, .seen_at = now, .input_at = now, .name = name, .token = shared.login.seatToken() };

        if (e.name[0] == 0) e.name = net.nameOf("Player");

        e.scored = r.phase == .results;
        if (r.survival) |*run| {
            if (run.fallen[slot] != 0 or e.scored) {
                e.alive = false;
                e.spawned = true;
                e.hp = 0;
                e.deaths = @intFromBool(run.fallen[slot] != 0);
            }
        }

        for (r.ents, 0..) |o, i| {
            if (i != slot and o.used and std.mem.eql(u8, &o.name, &e.name)) {
                var buf: [net.name_len]u8 = undefined;
                const base = net.nameSlice(&e.name);
                const label = std.fmt.bufPrint(&buf, "{s} {d}", .{ base[0..@min(base.len, net.name_len - 3)], slot + 1 }) catch base;

                e.name = net.nameOf(label);

                break;
            }
        }

        if (r.badminton) |*m| m.release(slot);
        if (r.battle == null) e.pos = r.spawnFor(false, slot);
        r.ents[slot] = e;
        r.resetHistory(slot);
        r.balance();

        var text: [32]u8 = undefined;

        server.log("room {d}: {s} joined slot {d} from {s}", .{ r.code, net.nameSlice(&e.name), slot, server.addrText(addr, &text) });

        return slot;
    }

    pub fn step(r: *Room, now: f64) void {
        const dt = movement.dt;

        r.tick += 1;

        if ((r.phase == .results or (r.phase == .live and r.survival == null and r.badminton == null and r.sword == null)) and r.tick >= r.phase_end) {
            if (r.phase == .live) r.endRound() else r.restartRound(now);
        }

        if (r.phase == .live) {
            if (r.points) |*m| r.stepPoints(m, dt);
            if (r.battle != null) r.salvos.step(r, now);
        }

        if (r.trim and r.tick % net.tick_hz == 0) r.balance();

        for (&r.ents, 0..) |*e, i| {
            if (!e.used) continue;

            if (!e.bot and now - e.seen_at > human_timeout) {
                server.log("room {d}: {s} timed out", .{ r.code, net.nameSlice(&e.name) });
                reportStats(e.*, 0);
                e.* = .{};
                r.balance();

                continue;
            }

            if (r.phase == .results or r.badminton != null or r.sword != null) continue;

            e.grace = @max(0, e.grace - dt);
            e.since_hurt += dt;
            e.loud += dt;

            if (!e.alive) {
                if (r.survival != null) {
                    e.dead_t += dt;
                    continue;
                }
                if (r.points) |*m| {
                    e.dead_t += dt;

                    if (m.back(i, e.dead_t)) {
                        r.revive(i);
                        r.seatAt(i, now);
                    }

                    continue;
                }

                e.dead_t -= dt;

                if (e.dead_t <= 0 and r.battle == null) r.revive(i);

                continue;
            }

            if (r.battle == null and e.since_hurt > regen_delay and !(r.survival != null and e.bot)) e.hp = @min(max_hp, e.hp + regen_rate * dt);

            if (e.bot) r.thinkBot(i, dt);
        }

        if (r.badminton) |*m| {
            if (r.phase == .live) r.stepBadminton(m, dt);
        } else if (r.sword) |*s| {
            if (s.step(&r.ents, r.phase == .live)) r.endRound();
        } else if (r.phase != .results) parry.step(r);

        if (r.phase == .live) {
            if (r.survival) |*run| r.stepSurvival(run, dt);
        }

        const t = r.time();

        if (r.tick % (net.tick_hz * 10) == 0 and r.hits_ok + r.hits_bad > 0) {
            server.log("room {d}: hits accepted {d}, rejected {d}", .{ r.code, r.hits_ok, r.hits_bad });
            r.hits_ok = 0;
            r.hits_bad = 0;
        }

        for (&r.ents) |*e| {
            if (e.used) e.hist[r.tick % history] = .{ .time = t, .pos = e.pos };
        }
    }

    fn revive(r: *Room, slot: usize) void {
        const e = &r.ents[slot];

        e.alive = true;
        e.hp = max_hp;
        e.since_hurt = 10;
        e.grace = 1.5;
        e.swat = .{};

        if (!e.bot) return;

        if (r.survival) |*run| {
            e.fire_cd = 1;
            e.reload = 0;
            e.warp +%= 1;
            run.attackers.cancel(slot, 0);
        }
        e.pos = r.spawnFor(true, slot);
        e.body = movement.Player.spawn(e.pos);

        if (r.points) |*m| e.yaw = m.facing(e.pos);

        e.weapon = botWeapon(r);
        e.mag = weapons.specs[e.weapon].mag;
        e.seen = 0;
        e.mind.respawn();
        e.way = null;
        if (r.survival != null) r.equip(slot);
        r.resetHistory(slot);
    }

    fn foeOk(r: *Room, slot: usize, i: usize) bool {
        if (i >= r.ents.len or i == slot) return false;

        if (r.survival != null and r.ents[slot].bot == r.ents[i].bot) return false;
        if (!team.hostile(r.mode, @intCast(slot), @intCast(i))) return false;

        const o = r.ents[i];

        return o.used and o.alive and o.spawned;
    }

    fn mateOk(r: *Room, slot: usize, i: usize) bool {
        if (i >= r.ents.len or i == slot or !team.allied(r.mode, @intCast(slot), @intCast(i))) return false;

        const o = r.ents[i];

        return o.used and o.alive and o.spawned;
    }

    fn thinkBot(r: *Room, slot: usize, dt: f32) void {
        const b = &r.ents[slot];

        if (b.stagger > 0) return r.stumble(slot, dt);

        const eye = b.eye();
        const match: ?*pointmatch.Match = if (r.points) |*m| m else null;
        const blind = match != null and match.?.state.phase == .prepare;
        var others: [net.max_slots]botmind.Other = undefined;
        var count: usize = 0;

        for (&r.ents, 0..) |*o, i| {
            if (blind or !r.foeOk(slot, i)) continue;

            others[count] = .{ .slot = @intCast(i), .center = o.center(), .look = math.flatDir(o.yaw), .hp = o.hp / max_hp, .loud = if (o.bot) o.mind.isLoud() else o.loud < botmind.loud_s };
            count += 1;
        }

        var mates: [net.max_slots]botmind.Other = undefined;
        var mate_count: usize = 0;

        if (r.mode.active()) {
            for (&r.ents, 0..) |*o, i| {
                if (i == slot or !o.used or !o.alive or !o.spawned or !team.allied(r.mode, @intCast(slot), @intCast(i))) continue;

                mates[mate_count] = .{ .slot = @intCast(i), .center = o.center(), .look = math.flatDir(o.yaw), .hp = o.hp / max_hp, .loud = false };
                mate_count += 1;
            }
        }

        const had = b.foe;
        const me: botmind.Me = .{
            .mates = mates[0..mate_count],
            .slot = @intCast(slot),
            .pos = b.pos,
            .eye = eye,
            .yaw = b.yaw,
            .hp = b.hp / max_hp,
            .hurt = b.since_hurt,
            .attacker = b.attacker,
            .spec = weapons.specs[b.weapon],
            .mag = b.mag,
            .reloading = b.reload > 0,
            .hubs = hubs[0..hub_count],
        };

        b.mind.update(me, others[0..count], world.pieces, r.prng.random(), dt);

        const duty: ?pointmatch.Duty = if (match) |m| m.order(&b.mind, slot, pointmatch.rankOf(slot), b.pos) else null;

        b.foe = b.mind.foe;

        const target: ?usize = if (b.foe != net.none and r.foeOk(slot, b.foe)) b.foe else null;

        var los = false;
        var dist: f32 = 1e9;

        if (target) |t| {
            const to = r.ents[t].center().sub(eye);

            dist = @max(to.length(), 0.01);
            los = b.foe == had and dist < 70 and movement.raycast(world.pieces, eye, to.scale(1 / dist), dist - 0.5) == null;
        }

        b.seen = if (los) b.seen + dt else @max(0, b.seen - dt * 0.5);

        if (r.survival) |*run| {
            b.aiming = b.seen > 0;
            b.slide = run.attackers.warning(slot);
        }

        var input: movement.Input = .{};
        var chase = b.mind.chase();
        if (r.survival != null and b.mind.mode != .fall_back and (chase == null or !r.foeOk(slot, chase.?))) {
            var nearest: f32 = std.math.inf(f32);
            for (others[0..count]) |o| {
                const distance = o.center.distance(eye);
                if (distance >= nearest) continue;
                nearest = distance;
                chase = o.slot;
            }
        }
        const field = if (duty != null and (duty.?.urgent or chase == null or !r.foeOk(slot, chase.?))) match.?.field(&point_fields, match.?.layout(), duty.?, b.pos, r.tick) else if (chase) |who| (if (r.foeOk(slot, who) and (!los or dist > 24) and (r.survival != null or b.mind.trusts(who, r.ents[who].center()))) chaseFor(r, who) else null) else if (b.mind.escort()) |mate| (if (r.mateOk(slot, mate)) chaseFor(r, mate) else null) else if (b.mind.hubAt()) |h| hubField(r, h) else null;
        const route = if (field) |f| (if (duty != null) r.wayOf(slot, f) else f.toward(b.pos, 2)) else null;

        b.mark_t += dt;

        if (b.pos.distance(b.mark) > 1.5 or b.mind.holding() or (duty != null and pointmatch.resting(&b.mind, duty.?, b.pos))) {
            b.mark = b.pos;
            b.mark_t = 0;
            b.replanned = false;
        }

        b.detour_t = @max(-5, b.detour_t - dt);

        if (nav.ready() and b.mark_t > 2.5 and b.detour_t < -1.1 and !(los and dist < 24) and !(b.mind.mode == .fall_back and b.mind.cover)) {
            b.detour_t = 0.9;
            b.detour_dir = nav.Field.detour(b.pos, r.rand()) orelse math.flatDir(b.yaw + std.math.pi);
            input.jump = true;
        }

        const cut_off = field != null and field.?.valid and !field.?.reaches(b.pos);

        if (nav.ready() and !los and b.mind.mode != .fall_back and !b.replanned and (b.mark_t > 4 or (b.mark_t > 3 and cut_off))) {
            b.mind.replan();
            b.replanned = true;
        }

        if (nav.ready() and !los and b.mind.mode != .fall_back and (b.mark_t > 9 or (b.mark_t > 6 and cut_off))) {
            if (r.watched(slot)) {
                b.mark_t -= 1;
            } else {
                server.log("room {d}: {s} stuck on {s} at {d:.0},{d:.0}, relocated", .{ r.code, net.nameSlice(&b.name), @tagName(terrain.current), b.pos.x, b.pos.z });
                b.pos = (if (r.survival != null) r.robotSpot(robots.patience) else null) orelse r.spawnFor(true, slot);
                b.body = movement.Player.spawn(b.pos);
                b.mark = b.pos;
                b.mark_t = 0;
                b.warp +%= 1;
                r.resetHistory(slot);
            }
        }

        if (b.detour_t > 0) {
            b.yaw = turnToward(b.yaw, std.math.atan2(b.detour_dir.x, b.detour_dir.z), dt * 8);
            input.forward = 1;
        } else {
            const jump = input.jump;

            input = b.mind.steer(me, &b.yaw, &b.pitch, if (los) r.ents[target.?].center() else null, route, dt, r.prng.random());
            input.jump = input.jump or jump;
        }

        if (duty) |d| input = match.?.steer(&b.mind, d, slot, b.pos, &b.yaw, route, input, dt);

        if (b.body.vel.flatLength() < 0.6 and (input.forward != 0 or input.right != 0)) b.stuck += dt else b.stuck = 0;

        if (b.stuck > 0.5) {
            input.jump = true;
            b.mind.strafe = -b.mind.strafe;
            b.mind.roam_t = 0;
            b.stuck = 0;
        }

        if (r.survival != null) input = robots.drive(robots.slotKind(slot), &b.mind, input, if (los) dist else null);

        input.yaw = b.yaw;

        if (botmind.edgeAhead(world.pieces, b.pos, input)) {
            input.forward = 0;
            input.right = 0;
            b.mind.roam_t = 0;
            b.mind.cover = false;
        }

        movement.stepBot(&b.body, input, world.pieces);
        b.pos = b.body.pos;
        b.vel = b.body.vel;
        b.grounded = b.body.grounded;

        if (b.pos.y < movement.kill_y) {
            r.damage(slot, 1e6, @intCast(slot), false);

            return;
        }

        b.fire_cd -= dt;

        if (b.reload > 0) {
            b.reload -= dt;

            if (b.reload <= 0) b.mag = weapons.specs[b.weapon].mag;

            return;
        }

        const spec = weapons.specs[b.weapon];

        if (b.mind.want_reload and b.mag < spec.mag) {
            b.reload = spec.reload * 1.2;

            return;
        }

        const t = target orelse return;

        const reaction = if (r.survival != null) bot_reaction * survival_rules.calm(survival_rules.levelAt(r.score[0])) else bot_reaction;
        if (!los or b.seen < reaction * b.mind.persona.react or b.fire_cd > 0 or !b.mind.aim) return;

        if (!b.mind.scoped(spec)) return;

        if (b.mag == 0) {
            b.reload = spec.reload * 1.2;

            return;
        }

        if (r.survival) |*run| {
            const at = survival_rules.levelAt(r.score[0]);

            if (!run.attackers.allow(slot, at, robots.warning(robots.slotKind(slot), at))) return;
        }

        b.mag -= 1;
        b.fire_cd = botmind.cadence(spec, r.rand());
        b.shots +%= 1;
        b.mind.fired();

        const victim = r.ents[t];
        const aim_at = victim.center();
        const spread = (0.5 + dist * 0.05 + victim.vel.flatLength() * 0.07) * b.mind.loose();
        const lead = botmind.shotPoint(eye, b.yaw, b.pitch, dist);
        var pellet: u8 = 0;

        while (pellet < spec.pellets) : (pellet += 1) {
            const miss: Vec3 = .{ .x = (r.rand() - 0.5) * 2 * spread, .y = (r.rand() - 0.5) * 2 * spread, .z = (r.rand() - 0.5) * 2 * spread };
            const aim = lead.add(miss).sub(eye);
            const len = aim.length();
            const shot_dir = aim.scale(1 / len);
            const wall = movement.raycast(world.pieces, eye, shot_dir, len + 30);
            const reach = if (wall) |h| h.t else len + 30;
            const along = std.math.clamp(aim_at.sub(eye).dot(shot_dir), 0, reach);
            const closest = eye.add(shot_dir.scale(along));

            const struck = closest.distance(aim_at) < 0.5 and along < reach;

            if (spec.blast > 0 and pellet == 0 and (struck or wall != null)) r.botBlast(slot, if (struck) t else null, spec, eye.add(shot_dir.scale(@max(0, (if (struck) along else reach) - 0.2))));

            if (struck) r.botHit(slot, t, spec, along, closest.y - victim.pos.y + (if (victim.low) @as(f32, movement.height - movement.low_height) else 0));
        }
    }

    fn wayOf(r: *Room, slot: usize, f: *const nav.Field) ?Vec3 {
        const b = &r.ents[slot];
        const due = if (b.way) |w| w.sub(b.pos).flatLength() < 0.7 or r.tick - b.way_at > 24 else (r.tick + slot) % 4 == 0;

        if (due or b.way_key != @intFromPtr(f)) {
            b.way = f.ahead(b.pos);
            b.way_key = @intFromPtr(f);
            b.way_at = r.tick;
        }

        const to = (b.way orelse return null).sub(b.pos);

        return if (to.flatLength() < 0.2) null else .{ .x = to.x, .z = to.z };
    }

    fn botBlast(r: *Room, shooter: usize, struck: ?usize, spec: weapons.Spec, at: Vec3) void {
        for (r.ents, 0..) |e, i| {
            if (i == shooter or i == struck or !e.used or !e.alive or !e.spawned) continue;

            const f = weapons.splashFalloff(e.center().distance(at), spec.splash);

            if (f > 0) r.damage(i, spec.blast * weapons.bot_blast * f, @intCast(shooter), false);
        }
    }

    fn botHit(r: *Room, shooter: usize, target: usize, spec: weapons.Spec, dist: f32, rel_y: f32) void {
        const victim = r.ents[target];
        const amount = if (victim.bot) botmind.shotDamage(spec, dist) else botmind.zoneDamage(spec, dist, rel_y, victim.hp);

        if (amount <= 0) return;

        r.ents[shooter].mind.dealt(@intCast(target), amount);
        parry.strike(r, .{ .from = @intCast(shooter), .to = @intCast(target), .kind = .bullet, .amount = amount, .group = 1 << 41 | @as(u64, shooter) << 16 | r.ents[shooter].shots });
    }

    fn watched(r: *Room, slot: usize) bool {
        const at = r.ents[slot].center();

        for (r.ents) |e| {
            if (!e.used or e.bot or !e.alive or !e.spawned) continue;

            const to = at.sub(e.eye());
            const d = to.length();

            if (d < 90 and movement.raycast(world.pieces, e.eye(), to.scale(1 / @max(d, 0.01)), d - 0.5) == null) return true;
        }

        return false;
    }

    fn snapshot(r: *Room, udp: c_int, now: f64) void {
        var s: net.Snapshot = .{ .time = r.time(), .clock = r.clock(), .mode = r.mode, .score = .{ @intCast(@min(255, r.score[0])), @intCast(@min(255, r.score[1])) }, .points = if (r.points) |m| m.state else null };

        if (r.badminton) |*m| s.badminton = m.state;
        if (r.sword) |*w| s.sword = w.update();

        if (r.survival != null) s.score = survival_rules.encodeKills(r.score[0]);

        for (r.ents, 0..) |e, i| {
            if (!e.used or !e.spawned) continue;

            var flags: u16 = if (r.battle != null) net.EntFlag.wide else 0;

            if (e.alive) flags |= net.EntFlag.alive;
            if (e.bot) flags |= net.EntFlag.bot;
            if (e.aiming or (e.bot and e.seen > 0)) flags |= net.EntFlag.aiming;
            if (e.grounded) flags |= net.EntFlag.grounded;
            if (e.jetpack) flags |= net.EntFlag.jetpack;
            if (e.low) flags |= net.EntFlag.low;
            if (e.slide) flags |= net.EntFlag.slide;
            if (e.swing) flags |= net.EntFlag.swing;
            if (e.ride.kind != net.RideKind.none) flags |= net.EntFlag.riding;

            s.ents[s.count] = .{
                .slot = @intCast(i),
                .flags = flags,
                .pos = e.pos,
                .vel = e.vel,
                .yaw = e.yaw,
                .pitch = e.pitch,
                .hp = @intFromFloat(@ceil(std.math.clamp(e.hp, 0, 255))),
                .weapon = e.weapon,
                .shots = e.shots,
                .kills = @truncate(e.kills),
                .deaths = @truncate(e.deaths),
                .attacker = e.attacker,
                .warp = e.warp,
                .ride = e.ride,
            };
            s.count += 1;
        }

        const first = r.event_total -| @min(r.event_total, event_ring);
        var k = first;

        while (k < r.event_total) : (k += 1) {
            if (r.tick - r.event_tick[k % event_ring] > event_ticks) continue;

            if (s.event_count == net.max_events) {
                std.mem.copyForwards(net.Event, s.events[0 .. net.max_events - 1], s.events[1..]);
                s.event_count -= 1;
            }

            s.events[s.event_count] = r.events[k % event_ring];
            s.events[s.event_count].ticks = @intCast(r.tick - r.event_tick[k % event_ring]);
            s.event_count += 1;
        }

        const roster = r.tick % (net.tick_hz / 2) == 0;

        for (r.ents, 0..) |e, i| {
            if (!e.used or e.bot) continue;

            s.you = @intCast(i);
            s.echo = e.echo;
            s.held = @intFromFloat(std.math.clamp((now - e.echo_at) * 1000, 0, 65535));
            s.hit_ack = e.hit_ack;
            if (r.sword) |*g| s.sword.?.done = g.lines[i % g.lines.len].done;

            var w: net.Writer = .{};

            w.start(.{ .kind = .snapshot, .code = r.code, .token = e.token });

            s.write(&w);
            server.sendTo(udp, e.addr, w.bytes());

            if (roster) r.sendRoster(udp, e);
        }

        if (roster) r.park_cursor = r.park_next;
    }

    fn sendRoster(r: *Room, udp: c_int, to: Ent) void {
        var w: net.Writer = .{};
        r.writeRoster(&w, &to);
        server.sendTo(udp, to.addr, w.bytes());
    }

    fn writeRoster(r: *Room, w: *net.Writer, to: *const Ent) void {
        w.start(.{ .kind = .roster, .code = r.code, .token = to.token });
        var count: u8 = 0;

        for (r.ents) |e| {
            if (e.used) count += 1;
        }

        w.u8v(count);

        for (r.ents, 0..) |e, i| {
            if (!e.used) continue;

            const slot: u8 = @intCast(i);
            w.u8v(if (r.badminton != null and to.racket != null) net.Racket.pack(slot, e.racket orelse 0) else slot);
            w.u8v(@intFromBool(e.bot));
            w.name(e.name);
            w.u8v(e.look);
            w.u16v(e.colors);
        }

        var parked: [net.max_parked]net.Ride = undefined;

        r.park_next = r.park_cursor;

        var n: usize = 0;
        const total = net.max_ground + net.max_air;
        var seen: usize = 0;

        while (seen < total and n < parked.len) : (seen += 1) {
            const at = (r.park_cursor + seen) % total;
            const ride = if (at < net.max_ground) r.ground[at] else r.air[at - net.max_ground];

            if (ride) |p| {
                parked[n] = p;
                n += 1;

                if (n == parked.len) r.park_next = (at + 1) % total;
            }
        }

        w.u8v(@intCast(n));

        for (parked[0..n]) |p| p.write(w);
    }
};

fn turnToward(current: f32, target: f32, max_step: f32) f32 {
    const tau = std.math.pi * 2;
    const diff = @mod(target - current + std.math.pi, tau) - std.math.pi;

    return current + std.math.clamp(diff, -max_step, max_step);
}

fn botWeapon(r: *Room) u8 {
    if (r.sniper_only) return weapons.sniper_only_gun;

    var tries: u32 = 0;

    while (tries < 40) : (tries += 1) {
        const i = r.prng.random().uintLessThan(u8, @intCast(weapons.specs.len));
        const s = weapons.specs[i];

        if (s.look.optic == .scope12 and r.rand() > 0.3) continue;

        if (s.fire == .hitscan and !weapons.isMelee(s) and s.spinup == 0) return i;
    }

    return 0;
}

var rooms: [1000]?*Room = @splat(null);
var udp_fd: c_int = -1;
var master_fd: c_int = -1;
var fill_to: u8 = net.bot_fill;
var seed_rng: std.Random.DefaultPrng = undefined;

fn joined(addr: Addr, r: *Room, slot: usize, nonce: u32) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .joined, .code = r.code, .token = r.ents[slot].token });

    w.u8v(@intCast(slot));
    w.u8v(@backingInt(terrain.current));
    w.u8v(@backingInt(r.environment));
    w.u32v(nonce);
    r.clock().write(&w);
    w.u8v(@intFromBool(r.sniper_only));
    w.u8v(if (r.survival != null) survival_rules.play_byte else if (r.badminton) |*m| @backingInt(m.mode) else if (r.sword) |*s| shared.swordnet.playOf(s.match.mode) else net.playByte(if (r.points) |m| m.mode else null));
    server.sendTo(udp_fd, addr, w.bytes());
}

fn refuse(addr: Addr, code: u16, reason: net.Reason, nonce: u32) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .reject, .code = code });

    w.u8v(@backingInt(reason));
    w.u32v(nonce);
    server.sendTo(udp_fd, addr, w.bytes());
}

fn closeRoom(code: u16) void {
    const r = rooms[code] orelse return;

    std.heap.page_allocator.destroy(r);
    rooms[code] = null;

    const msg = [3]u8{ 'x', @truncate(code), @truncate(code >> 8) };

    _ = send(master_fd, &msg, msg.len, c.MSG.DONTWAIT);
    server.log("room {d} expired", .{code});
}

fn reportStats(e: Ent, place: u8) void {
    if (e.bot or e.acct == 0 or e.scored) return;

    var result = sessionOf(e);
    result.place = place;
    const msg = result.encode(e.acct);

    _ = send(master_fd, &msg, msg.len, c.MSG.DONTWAIT);
}

fn evict(acct: u32) void {
    for (rooms) |maybe| {
        const r = maybe orelse continue;
        var gone = false;

        for (&r.ents) |*e| {
            if (!e.used or e.bot or e.acct != acct) continue;

            server.log("room {d}: {s} replaced by a new login", .{ r.code, net.nameSlice(&e.name) });
            reportStats(e.*, 0);
            e.* = .{};
            gone = true;
        }

        if (gone) r.balance();
    }
}

fn sessionOf(e: Ent) auth.Session {
    const played = std.math.clamp(e.seen_at - e.joined_at, 0, 30 * 24 * 3600);

    return .{ .kills = e.kills, .deaths = e.deaths, .headshots = e.headshots, .best_streak = e.best_streak, .seconds = @intFromFloat(played) };
}

fn findByToken(r: *Room, token: u32) ?usize {
    for (r.ents, 0..) |e, i| {
        if (e.used and !e.bot and e.token == token) return i;
    }

    return null;
}

fn onPacket(addr: Addr, data: []const u8, now: f64) void {
    var rd: net.Reader = .{ .data = data };
    const h = rd.header() orelse return;

    if (h.code >= rooms.len) return;

    switch (h.kind) {
        .create => {
            const requested = rd.u8v();
            const nonce = rd.u32v();
            if (requested != @backingInt(terrain.current) or !shared.maps.roomAllowed(requested)) return refuse(addr, h.code, .bad_map, nonce);

            const name = rd.name();
            const acct = rd.u32v();
            const minutes = net.matchMinutes(rd.u8v());
            const raw = rd.u8v();
            const environment = shared.environment.Id.fromByte(rd.u8v());
            const play_byte = rd.u8v();
            const play = net.playOf(play_byte);
            const court_mode = shared.badminton.Mode.fromByte(play_byte);
            const sword_mode = shared.swordnet.modeOf(play_byte);
            if ((play_byte > survival_rules.play_byte and (sword_mode == null or !allowsSword(@backingInt(terrain.current), raw))) or (court_mode != null and !allowsBadminton(@backingInt(terrain.current), raw)))
                return refuse(addr, h.code, .bad_map, nonce);
            if (play_byte == survival_rules.play_byte) {
                const map = shared.maps.get(terrain.current) orelse return refuse(addr, h.code, .bad_map, nonce);
                if (map.mode != .combat or raw & ~net.sniper_only_bit != 0) return refuse(addr, h.code, .bad_map, nonce);
            }
            const wanted = net.roomBots(raw);
            const battle_map = shared.maps.battle.current();
            if (battle_map != null and (play_byte != 0 or (raw != 0 and raw != team.bits(.tdm3))))
                return refuse(addr, h.code, .bad_map, nonce);

            if (shared.droneroom.isDrone(raw) or droneroom.has(h.code)) {
                if (!droneroom.create(udp_fd, h.code, addr, name, acct, nonce, minutes, raw, environment, now)) refuse(addr, h.code, .full, nonce);

                return;
            }

            if (rooms[h.code] == null) {
                const r = std.heap.page_allocator.create(Room) catch return refuse(addr, 0, .busy, nonce);

                r.* = .{ .code = h.code, .environment = environment, .empty_since = now, .prng = std.Random.DefaultPrng.init(seed_rng.random().int(u64)), .fill = fill_to, .minutes = minutes, .wanted_bots = wanted, .sniper_only = net.roomSniperOnly(raw), .mode = net.roomMode(raw) };
                r.battle = battle_map;
                rooms[h.code] = r;

                if (play) |mode| r.openPoints(mode);
                if (play_byte == survival_rules.play_byte) r.openSurvival();
                if (court_mode) |mode| r.openBadminton(mode);
                if (sword_mode) |mode| r.sword = .init(mode, terrain.current, r.prng.random().int(u64));
            }

            const r = rooms[h.code].?;
            const slot = r.join(addr, name, acct, nonce, now) orelse return refuse(addr, h.code, .full, nonce);

            joined(addr, r, slot, nonce);
        },
        .join => {
            const name = rd.name();
            const nonce = rd.u32v();
            const acct = rd.u32v();

            if (droneroom.has(h.code)) {
                if (!droneroom.join(udp_fd, h.code, addr, name, acct, nonce, now)) refuse(addr, h.code, .full, nonce);

                return;
            }

            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, nonce);
            const slot = r.join(addr, name, acct, nonce, now) orelse return refuse(addr, h.code, .full, nonce);

            joined(addr, r, slot, nonce);
        },
        .input => {
            if (droneroom.has(h.code)) {
                if (!droneroom.keep(h.code, h.token, addr, now)) refuse(addr, h.code, .no_room, 0);

                return;
            }

            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, 0);
            const slot = findByToken(r, h.token) orelse return refuse(addr, h.code, .no_room, 0);
            const in = net.Input.read(&rd);

            if (!rd.ok) return;

            r.onInput(slot, addr, in, now);
        },
        .drone_input => if (!droneroom.input(h.code, h.token, addr, &rd, now)) refuse(addr, h.code, .no_room, 0),
        .leave => {
            if (droneroom.has(h.code)) return droneroom.leave(h.code, h.token);

            const r = rooms[h.code] orelse return;
            const slot = findByToken(r, h.token) orelse return;

            server.log("room {d}: {s} left", .{ r.code, net.nameSlice(&r.ents[slot].name) });
            reportStats(r.ents[slot], 0);
            r.ents[slot] = .{};
            r.balance();
        },
        else => {},
    }
}

pub fn worker(map: terrain.Map, udp: c_int, fd: c_int, fill: u8) void {
    if (map == .airspace) return @import("jetroom.zig").worker(map, udp, fd);
    if (shared.raceroom.isRaceMap(map)) return raceroom.worker(map, udp, fd);

    udp_fd = udp;
    master_fd = fd;
    fill_to = fill;
    seed_rng = std.Random.DefaultPrng.init(@intFromFloat(server.now() * 1e6));
    terrain.current = map;
    terrain.configure();
    world.build(std.heap.page_allocator);

    const nav_start = server.now();

    if (shared.maps.battle.current() == null) {
        while (!nav.ready()) nav.prepare(world.pieces, bounds());
        prepareHubs();
        sides = team.Sides.build(world.spawns);
    }
    server.log("world {s} ready: {d} pieces, {d} spawns, walk grid {d:.0} ms", .{ @tagName(map), world.pieces.len, world.spawns.len, (server.now() - nav_start) * 1000 });

    const tick: f64 = 1.0 / @as(f64, net.tick_hz);
    var next = server.now();

    while (true) {
        const now = server.now();
        const wait: c_int = @intFromFloat(@max(0, (next - now) * 1000));
        var fds = [_]c.pollfd{.{ .fd = fd, .events = c.POLL.IN, .revents = 0 }};

        if (c.poll(&fds, 1, wait) > 0) {
            if (fds[0].revents & (c.POLL.HUP | c.POLL.ERR) != 0) c._exit(0);

            var count: u32 = 0;

            while (count < 512) : (count += 1) {
                var buf: [net.max_packet + @sizeOf(Addr)]u8 = undefined;
                const n = recv(fd, &buf, buf.len, c.MSG.DONTWAIT);

                if (n == 0) c._exit(0);

                if (n < @as(isize, @sizeOf(Addr))) break;

                var addr: Addr = undefined;

                @memcpy(std.mem.asBytes(&addr), buf[0..@sizeOf(Addr)]);
                onPacket(addr, buf[@sizeOf(Addr)..@intCast(n)], server.now());
            }
        }

        var steps: u32 = 0;

        while (server.now() >= next and steps < 10) : (steps += 1) {
            next += tick;

            const t = server.now();

            for (&rooms, 0..) |*slot, code| {
                const r = slot.* orelse continue;

                r.step(t);

                if (r.tick % net.snapshot_every == 0) r.snapshot(udp, t);

                if (r.expired(t)) closeRoom(@intCast(code));
            }

            droneroom.step(udp, master_fd, @floatCast(tick), t);
        }

        if (server.now() > next + 1) next = server.now();
    }
}

test "rewind" {
    var r: Room = .{ .code = 1, .empty_since = 0, .prng = std.Random.DefaultPrng.init(1), .fill = 0 };

    r.ents[0].used = true;

    var i: u64 = 0;

    while (i < 30) : (i += 1) {
        r.tick = i;
        r.ents[0].hist[i % history] = .{ .time = r.time(), .pos = .{ .x = @floatFromInt(i) } };
    }

    r.ents[0].pos = .{ .x = 29 };

    const p = r.rewind(0, r.time() - 100);

    try std.testing.expect(@abs(p.x - 23) < 0.2);
}

test "a lag compensated hit lands for every interpolation buffer the client may report" {
    const r = try testRoom(17, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 91, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 92, 2, 0).?;
    const speed: f32 = 0.04;

    enter(r, a, 0);
    enter(r, b, 0);

    var i: u64 = 40;

    while (i <= 120) : (i += 1) {
        r.tick = i;
        r.ents[b].hist[i % history] = .{ .time = r.time(), .pos = .{ .x = speed * @as(f32, @floatFromInt(r.time())), .y = 0 } };
    }

    r.ents[b].pos = .{ .x = speed * @as(f32, @floatFromInt(r.time())) };

    const buffers = [_]u32{ 50, 90, 130, 130, 110, 90, 70, 67, 50 };

    for (buffers) |buffer| {
        const view = r.time() - buffer;
        const seen: Vec3 = .{ .x = speed * @as(f32, @floatFromInt(view)) };
        var claim: net.Hit = .{ .id = 1, .target = @intCast(b), .amount = 10, .at = seen.add(.{ .y = 1 }), .head = false, .splash = false, .view = view };

        r.ents[a].pos = seen.add(.{ .z = 1 });

        try std.testing.expect(r.validHit(a, claim));

        claim.view = r.time() - 130 - 40;
        claim.at = (Vec3{ .x = speed * @as(f32, @floatFromInt(r.time() - 90)), .y = 1 });
        r.ents[a].pos = claim.at.sub(.{ .y = 1 }).add(.{ .z = 1 });

        try std.testing.expect(!r.validHit(a, claim));
    }
}

test "a hit counts anywhere inside the longest gun's range and never past it" {
    const r = try testRoom(17, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 91, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 92, 2, 0).?;

    enter(r, a, 0);
    enter(r, b, 0);
    r.ents[b].pos = .{ .y = 300 };
    r.resetHistory(b);

    for ([_]bool{ false, true }) |splash| {
        for ([_]f32{ 100, 455, weapons.longest - 1, weapons.longest + 60 }) |far| {
            const claim: net.Hit = .{ .id = 1, .target = @intCast(b), .amount = 10, .at = r.ents[b].pos.add(.{ .y = 1 }), .head = false, .splash = splash, .view = r.time() };

            r.ents[a].pos = r.ents[b].pos.add(.{ .z = far });

            try std.testing.expectEqual(far < weapons.longest, r.validHit(a, claim));
        }
    }
}

test "session counters do not wrap and streaks reset on death" {
    var r: Room = .{ .code = 1, .empty_since = 0, .prng = std.Random.DefaultPrng.init(1), .fill = 0 };

    r.ents[0] = .{ .used = true, .spawned = true, .acct = 9, .joined_at = 100, .seen_at = 400 };
    r.ents[1] = .{ .used = true, .spawned = true, .bot = true };

    var i: u32 = 0;

    while (i < 300) : (i += 1) {
        r.ents[1].alive = true;
        r.ents[1].hp = max_hp;
        r.damage(1, 500, 0, i % 3 == 0);
    }

    r.damage(0, 500, 1, false);
    r.ents[0].alive = true;
    r.ents[0].hp = max_hp;
    r.ents[1].alive = true;
    r.ents[1].hp = max_hp;
    r.damage(1, 500, 0, false);

    const s = sessionOf(r.ents[0]);

    try std.testing.expectEqual(@as(u32, 301), s.kills);
    try std.testing.expectEqual(@as(u32, 1), s.deaths);
    try std.testing.expectEqual(@as(u32, 100), s.headshots);
    try std.testing.expectEqual(@as(u32, 300), s.best_streak);
    try std.testing.expectEqual(@as(u32, 1), r.ents[0].streak);
    try std.testing.expectEqual(@as(u32, 300), s.seconds);
}

test "a second login of the same account replaces the old slot" {
    const r = try std.testing.allocator.create(Room);

    defer std.testing.allocator.destroy(r);

    r.* = .{ .code = 5, .empty_since = 0, .prng = std.Random.DefaultPrng.init(2), .fill = 0 };
    rooms[5] = r;

    defer rooms[5] = null;

    const a: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const b: Addr = .{ .port = 2000, .addr = 0x0100007f };
    const first = r.join(a, net.nameOf("Alpha"), 7, 11, 1).?;

    try std.testing.expectEqual(first, r.join(a, net.nameOf("Alpha"), 7, 11, 2).?);

    const other = r.join(a, net.nameOf("Bravo"), 8, 12, 3).?;

    r.ents[first].kills = 3;

    const second = r.join(b, net.nameOf("Alpha"), 7, 13, 4).?;

    try std.testing.expectEqual(@as(u8, 2), r.humans());
    try std.testing.expect(r.ents[other].used);
    try std.testing.expectEqualStrings("Alpha", net.nameSlice(&r.ents[second].name));
    try std.testing.expectEqual(@as(u32, 0), r.ents[second].kills);

    var alphas: u32 = 0;

    for (r.ents) |e| {
        if (e.used and e.acct == 7) alphas += 1;
    }

    try std.testing.expectEqual(@as(u32, 1), alphas);
}

fn testRoom(code: u16, minutes: u8) !*Room {
    const r = try std.testing.allocator.create(Room);

    r.* = .{ .code = code, .empty_since = 0, .prng = std.Random.DefaultPrng.init(code), .fill = 0, .minutes = minutes };
    rooms[code] = r;

    return r;
}

fn dropTestRoom(r: *Room) void {
    rooms[r.code] = null;
    std.testing.allocator.destroy(r);
}

fn enter(r: *Room, slot: usize, now: f64) void {
    r.onInput(slot, r.ents[slot].addr, .{ .time = 1, .pos = .{ .y = 2 } }, now);
}

test "reordered inputs keep the latest pose but still acknowledge a pending hit" {
    const r = try testRoom(755, 10);
    defer dropTestRoom(r);
    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const i = r.join(addr, net.nameOf("Pilot"), 0, 1, 0).?;
    r.onInput(i, addr, .{ .time = 80, .view = 63, .pos = .{ .x = 2, .y = 2 } }, 1);
    var old: net.Input = .{ .time = 60, .view = 40, .pos = .{ .x = 1, .y = 2 }, .hit_count = 1 };
    old.hits[0] = .{ .id = 1, .target = 1, .amount = 10, .at = .{}, .head = false, .splash = false, .view = 40 };
    r.onInput(i, .{ .port = 2000, .addr = addr.addr }, old, 2);
    const e = &r.ents[i];
    try std.testing.expectEqual(80, e.echo);
    try std.testing.expectEqual(63, e.view);
    try std.testing.expectEqual(1000, e.addr.port);
    try std.testing.expectEqual(2, e.pos.x);
    try std.testing.expectEqual(1, e.hit_ack);
}

test "survival room create uses the combat play byte and preserves large totals through results" {
    const old_map = terrain.current;
    defer terrain.current = old_map;
    terrain.current = .forest;

    const code = 754;
    const addr: Addr = .{ .port = 3200, .addr = 0x0100007f };
    seed_rng = std.Random.DefaultPrng.init(9701);
    for ([_]u8{ team.bits(.tdm5), net.sniper_only_bit }) |rules| {
        var request: net.Writer = .{};
        request.start(.{ .kind = .create, .code = code });
        request.u8v(@backingInt(terrain.current));
        request.u32v(42);
        request.name(net.nameOf("Crew"));
        request.u32v(0);
        request.u8v(10);
        request.u8v(rules);
        request.u8v(@backingInt(shared.environment.Id.midday));
        request.u8v(survival_rules.play_byte);
        onPacket(addr, request.bytes(), 0);
        if (rules != net.sniper_only_bit) try std.testing.expect(rooms[code] == null);
    }

    const r = rooms[code].?;
    defer {
        rooms[code] = null;
        std.heap.page_allocator.destroy(r);
    }
    try std.testing.expect(r.survival != null and r.sniper_only);
    enter(r, 0, 0);
    r.score[0] = 830;
    r.damage(0, 100, net.none, false);
    r.step(0.1);

    const s: net.Snapshot = .{ .clock = r.clock(), .score = survival_rules.encodeKills(r.score[0]) };
    var w: net.Writer = .{};
    s.write(&w);
    var reader: net.Reader = .{ .data = w.bytes() };
    const decoded = net.Snapshot.read(&reader);
    try std.testing.expect(reader.ok);
    try std.testing.expectEqual(net.Phase.results, decoded.clock.phase);
    try std.testing.expectEqual(830, survival_rules.decodeKills(decoded.score));
}

test "survival room shares kills, keeps one life across reconnects and restarts after a wipe" {
    const r = try testRoom(752, 10);
    defer dropTestRoom(r);

    r.openSurvival();
    r.fill = 12;
    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const a = r.join(addr, net.nameOf("Alpha"), 101, 1, 0).?;
    const b = r.join(addr, net.nameOf("Bravo"), 102, 2, 0).?;
    try std.testing.expectEqual(0, r.bots());
    enter(r, a, 0);
    enter(r, b, 0);
    r.step(0.1);
    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(0, r.bots());
    r.tick += r.roundTicks();
    r.survival.?.spawn_t = 0;
    r.step(0.2);
    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(1, r.bots());

    const enemy = survival_rules.crew_slots;
    try std.testing.expectEqual(weapons.Class.pistol, weapons.specs[r.ents[enemy].weapon].class);
    try std.testing.expectApproxEqAbs(@as(f32, 65), r.ents[enemy].hp, 0.01);
    r.damage(b, 200, @intCast(a), false);
    try std.testing.expect(r.ents[b].alive);
    r.addBot();
    try std.testing.expect(!r.foeOk(enemy, enemy + 1));
    try std.testing.expect(r.foeOk(enemy, a));
    r.damage(enemy, 200, enemy + 1, false);
    try std.testing.expect(r.ents[enemy].alive);
    r.damage(enemy, 200, @intCast(a), false);
    try std.testing.expectEqual(1, r.score[0]);
    r.damage(a, 200, enemy + 1, false);
    try std.testing.expect(!r.ents[a].alive);
    const back = r.join(addr, net.nameOf("Alpha"), 101, 3, 0.3).?;
    try std.testing.expectEqual(a, back);
    try std.testing.expectEqual(0, r.ents[back].echo);
    try std.testing.expect(!r.ents[back].alive);
    try std.testing.expectEqual(1, r.ents[back].kills);

    r.ents[enemy + 1] = .{};
    r.ents[back].dead_t = net.respawn_s + 1;
    r.step(0.4);
    try std.testing.expect(!r.ents[back].alive);
    try std.testing.expectEqual(net.Phase.live, r.phase);
    r.ents[b].pin_until = 0;
    r.onInput(b, addr, .{ .time = 2, .pos = .{ .y = movement.kill_y - 1 } }, 0.5);
    r.step(0.5);
    try std.testing.expectEqual(net.Phase.results, r.phase);
    try std.testing.expectEqual(1, r.score[0]);
    r.tick = r.phase_end;
    r.step(0.6);
    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(0, r.score[0]);
    try std.testing.expectEqual(0, r.bots());
    try std.testing.expect(r.ents[a].alive and r.ents[b].alive);
}

test "survival room reserves bot capacity and respects sniper rules while difficulty increases" {
    const r = try testRoom(753, 10);
    defer dropTestRoom(r);
    r.openSurvival();
    r.sniper_only = true;
    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    for (0..survival_rules.crew_slots) |i| {
        const n: u32 = @intCast(i + 1);
        const slot = r.join(addr, net.nameOf("Player"), 0, n, 0).?;
        try std.testing.expectEqual(i, slot);
    }
    try std.testing.expect(r.join(addr, net.nameOf("Extra"), 0, 99, 0) == null);
    enter(r, 0, 0);
    r.score[0] = 300;
    for (0..survival_rules.max_enemies + 1) |_| r.stepSurvival(&r.survival.?, 4);
    try std.testing.expectEqual(survival_rules.max_enemies, r.bots());
    for (r.ents[survival_rules.crew_slots..], survival_rules.crew_slots..) |e, i| {
        try std.testing.expectEqual(weapons.sniper_only_gun, e.weapon);
        try std.testing.expectApproxEqAbs(150 * robots.of(robots.slotKind(i)).hp, e.hp, 0.01);
        try std.testing.expectEqual(robots.slotKind(i), robots.kindOf(e.look).?);
    }
}

test "the clock waits for the first player, then the round expires into results and restarts fresh" {
    const r = try testRoom(7, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 21, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 22, 2, 0).?;

    r.step(0);
    r.step(0);

    try std.testing.expectEqual(net.Phase.waiting, r.clock().phase);
    try std.testing.expectEqual(@as(u16, 6000), r.clock().left_ds);

    enter(r, a, 0);
    enter(r, b, 0);

    try std.testing.expectEqual(net.Phase.live, r.phase);

    r.damage(b, 500, @intCast(a), true);

    try std.testing.expectEqual(@as(u32, 1), r.ents[a].kills);

    const total = r.roundTicks();
    var t: u64 = 0;

    while (t < total - 1) : (t += 1) r.step(0);

    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(@as(u16, 1), r.clock().left_ds);

    r.step(0);

    try std.testing.expectEqual(net.Phase.results, r.phase);
    try std.testing.expectEqual(@as(u16, 150), r.clock().left_ds);
    try std.testing.expect(r.ents[a].scored);

    r.ents[b].alive = true;
    r.ents[b].hp = max_hp;
    r.damage(b, 500, @intCast(a), false);

    try std.testing.expectEqual(@as(u32, 1), r.ents[a].kills);
    try std.testing.expect(r.ents[b].alive);

    var k: u32 = 0;

    while (k < 15 * net.tick_hz) : (k += 1) r.step(5);

    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(@as(u4, 1), r.round);
    try std.testing.expectEqual(@as(u32, 0), r.ents[a].kills);
    try std.testing.expectEqual(@as(u32, 0), r.ents[b].deaths);
    try std.testing.expect(!r.ents[a].scored);
    try std.testing.expectEqual(@as(f64, 5), r.ents[a].joined_at);
    try std.testing.expectEqual(@as(u8, 1), r.ents[a].warp);
    try std.testing.expectEqual(@as(u16, 6000), r.clock().left_ds);
}

test "a late joiner sees the room's remaining time" {
    const r = try testRoom(8, 15);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 31, 1, 0).?;

    enter(r, a, 0);

    var t: u32 = 0;

    while (t < 90 * net.tick_hz) : (t += 1) r.step(0);

    const late = r.join(.{ .port = 2000, .addr = 0x0100007f }, net.nameOf("Late"), 32, 2, 0).?;
    const k = r.clock();

    try std.testing.expect(late != a);
    try std.testing.expectEqual(net.Phase.live, k.phase);
    try std.testing.expectEqual(@as(u8, 15), k.minutes);
    try std.testing.expectEqual(@as(u16, (15 * 60 - 90) * 10), k.left_ds);

    enter(r, late, 0);

    try std.testing.expectEqual(@as(u16, (15 * 60 - 90) * 10), r.clock().left_ds);

    r.phase_end = r.tick + 1;
    r.step(0);

    const during = r.join(.{ .port = 3000, .addr = 0x0100007f }, net.nameOf("Third"), 33, 3, 0).?;

    try std.testing.expect(r.ents[during].scored);
}

test "a stale Fjord host cannot start a room on another Battle map" {
    const old_map = terrain.current;
    defer terrain.current = old_map;
    terrain.current = .battle_island;

    const code = 799;
    var w: net.Writer = .{};
    w.start(.{ .kind = .create, .code = code });
    w.u8v(20);
    w.u32v(41);
    w.name(net.nameOf("Maker"));
    w.u32v(0);
    w.u8v(10);
    onPacket(.{ .port = 4000, .addr = 0x0100007f }, w.bytes(), 0);
    try std.testing.expect(rooms[code] == null);
}

test "create clamps the requested match length to 10, 15 or 20 minutes" {
    const old_map = terrain.current;
    defer terrain.current = old_map;
    terrain.current = .forest;

    const asks = [_]u8{ 0, 10, 14, 15, 19, 20, 60, 255 };
    const want = [_]u8{ 10, 10, 15, 15, 20, 20, 20, 20 };

    for (asks, want, 0..) |ask, expected, i| {
        const code: u16 = @intCast(600 + i);
        var w: net.Writer = .{};

        w.start(.{ .kind = .create, .code = code });
        w.u8v(@backingInt(terrain.current));
        w.u32v(@intCast(i + 1));
        w.name(net.nameOf("Maker"));
        w.u32v(0);
        w.u8v(ask);
        onPacket(.{ .port = 4000, .addr = 0x0100007f }, w.bytes(), 0);

        const r = rooms[code].?;

        defer {
            rooms[code] = null;
            std.heap.page_allocator.destroy(r);
        }

        try std.testing.expectEqual(expected, r.minutes);
        try std.testing.expectEqual(@as(u16, @as(u16, expected) * 600), r.clock().left_ds);
    }
}

test "a room gets as many bots as it asked for, and only while a human is in it" {
    const old_map = terrain.current;
    defer terrain.current = old_map;
    terrain.current = .forest;

    const asks = [_]?u8{ null, 0, 1 };

    for (asks, 0..) |ask, i| {
        const code: u16 = @intCast(620 + i);
        const addr: Addr = .{ .port = @intCast(5000 + i), .addr = 0x0100007f };
        var w: net.Writer = .{};

        w.start(.{ .kind = .create, .code = code });
        w.u8v(@backingInt(terrain.current));
        w.u32v(@intCast(i + 1));
        w.name(net.nameOf("Maker"));
        w.u32v(0);
        w.u8v(10);

        if (ask) |b| w.u8v(b);

        onPacket(addr, w.bytes(), 0);

        const r = rooms[code].?;

        defer {
            rooms[code] = null;
            std.heap.page_allocator.destroy(r);
        }

        const asked = (ask orelse 0) > 0;
        const count = @min(ask orelse 0, net.max_room_bots);
        const want: u8 = if (asked) count else r.fill - 1;

        try std.testing.expectEqual(want, r.bots());

        if (!asked) continue;

        var joiners: u16 = 0;

        while (joiners < net.max_humans - 1) : (joiners += 1) {
            _ = r.join(.{ .port = 6000 + joiners, .addr = 0x0100007f }, net.nameOf("Friend"), 0, 100 + joiners, 0).?;

            try std.testing.expectEqual(@min(count, net.max_slots - r.humans()), r.bots());
        }

        try std.testing.expectEqual(net.max_humans, r.humans());

        for (&r.ents) |*e| {
            if (!e.used or e.bot) continue;

            var leave: net.Writer = .{};

            leave.start(.{ .kind = .leave, .code = code, .token = e.token });
            onPacket(e.addr, leave.bytes(), 0);
        }

        try std.testing.expectEqual(@as(u8, 0), r.humans());
        try std.testing.expectEqual(@as(u8, 0), r.bots());
    }
}

test "a bot hit removes the same health as a human body hit at the same range" {
    const r = try testRoom(11, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 51, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 52, 2, 0).?;
    var id: u16 = 0;

    enter(r, a, 0);
    enter(r, b, 0);

    for (weapons.specs) |spec| {
        if (spec.fire != .hitscan or weapons.isMelee(spec)) continue;

        for ([_]f32{ spec.range * 0.25, spec.range * 0.75, spec.range + 1 }) |dist| {
            r.ents[b].hp = 1000;
            r.botHit(a, b, spec, dist, 0.3);

            const by_bot = 1000 - r.ents[b].hp;
            const amount = weapons.bodyHit(spec, weapons.gunDamage(spec, .common, 1), dist);
            var w: net.Writer = .{};

            id += 1;
            (net.Hit{ .id = id, .target = @intCast(b), .amount = amount, .at = r.ents[b].pos.add(.{ .y = 1 }), .head = false, .splash = false, .view = r.time() }).write(&w);

            var rd: net.Reader = .{ .data = w.bytes() };
            var in: net.Input = .{ .time = 1 + id, .pos = r.ents[a].pos };

            in.hits[0] = net.Hit.read(&rd);
            in.hit_count = 1;
            r.ents[b].hp = 1000;
            r.onInput(a, r.ents[a].addr, in, 0);

            try std.testing.expectApproxEqAbs(by_bot, 1000 - r.ents[b].hp, 0.101);
        }
    }
}

test "a bot's heavy laser hurts everyone near the blast but not the bot or the one it already hit" {
    const r = try testRoom(12, 10);

    defer dropTestRoom(r);

    const shooter = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 61, 1, 0).?;
    const struck = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 62, 2, 0).?;
    const bystander = r.join(.{ .port = 1002, .addr = 0x0100007f }, net.nameOf("Cedar"), 63, 3, 0).?;
    const spec = weapons.specs[comptime weapons.indexOf("Zenith")];

    for ([_]usize{ shooter, struck, bystander }) |slot| {
        enter(r, slot, 0);
        r.ents[slot].pos = r.ents[shooter].pos;
        r.ents[slot].hp = 1000;
    }

    r.botBlast(shooter, struck, spec, r.ents[shooter].center());

    try std.testing.expectEqual(@as(f32, 1000), r.ents[shooter].hp);
    try std.testing.expectEqual(@as(f32, 1000), r.ents[struck].hp);
    try std.testing.expectApproxEqAbs(1000 - spec.blast * weapons.bot_blast, r.ents[bystander].hp, 0.01);
}

test "a sniper only room forces the sniper and refuses other weapons, hits from them and projectile events" {
    const r = try testRoom(61, 10);

    defer dropTestRoom(r);

    r.sniper_only = true;

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 31, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 32, 2, 0).?;
    const rifle = comptime weapons.indexOf("Liner");

    enter(r, a, 0);
    enter(r, b, 0);

    var in: net.Input = .{ .time = 2, .pos = r.ents[a].pos, .weapon = rifle };

    in.hits[0] = .{ .id = 1, .target = @intCast(b), .amount = 20, .at = r.ents[b].pos.add(.{ .y = 1 }), .head = false, .splash = false, .view = r.time() };
    in.hit_count = 1;
    in.events[0] = .{ .seq = 1, .kind = .fire, .pos = r.ents[a].pos };
    in.event_count = 1;

    const before = r.ents[b].hp;
    const events = r.event_total;

    r.onInput(a, r.ents[a].addr, in, 0.1);

    try std.testing.expectEqual(weapons.sniper_only_gun, r.ents[a].weapon);
    try std.testing.expectEqual(before, r.ents[b].hp);
    try std.testing.expectEqual(events, r.event_total);

    in.time = 3;
    in.weapon = weapons.sniper_only_gun;
    in.hits[0].id = 2;
    in.event_count = 0;
    r.onInput(a, r.ents[a].addr, in, 0.2);

    try std.testing.expectEqual(weapons.sniper_only_gun, r.ents[a].weapon);
    try std.testing.expect(r.ents[b].hp < before);

    for (0..8) |_| r.addBot();

    for (r.ents) |e| {
        if (e.used and e.bot) try std.testing.expectEqual(weapons.sniper_only_gun, e.weapon);
    }
}

test "a normal room keeps the chosen weapon and accepts its hits" {
    const r = try testRoom(62, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 33, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 34, 2, 0).?;
    const rifle = comptime weapons.indexOf("Liner");

    enter(r, a, 0);
    enter(r, b, 0);

    var in: net.Input = .{ .time = 2, .pos = r.ents[a].pos, .weapon = rifle };

    in.hits[0] = .{ .id = 1, .target = @intCast(b), .amount = 20, .at = r.ents[b].pos.add(.{ .y = 1 }), .head = false, .splash = false, .view = r.time() };
    in.hit_count = 1;

    const before = r.ents[b].hp;

    r.onInput(a, r.ents[a].addr, in, 0.1);

    try std.testing.expectEqual(rifle, r.ents[a].weapon);
    try std.testing.expect(r.ents[b].hp < before);
}

test "one sniper torso or head hit downs a full health player and scores the kill" {
    const r = try testRoom(12, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 61, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 62, 2, 0).?;
    var id: u16 = 0;
    var snipers: u32 = 0;

    enter(r, a, 0);
    enter(r, b, 0);

    for (weapons.specs) |spec| {
        if (spec.class != .sniper) continue;

        snipers += 1;

        for ([_]f32{ 1, spec.range * 0.5 + 1, spec.range }) |dist| {
            for ([_]weapons.Zone{ .torso, .head, .legs }) |zone| {
                r.ents[b].alive = true;
                r.ents[b].hp = max_hp;

                const kills = r.ents[a].kills;
                const heads = r.ents[a].headshots;
                const amount = weapons.zoneHit(spec, weapons.gunDamage(spec, .common, 1), dist, zone, max_hp);
                var w: net.Writer = .{};

                id += 1;
                (net.Hit{ .id = id, .target = @intCast(b), .amount = amount, .at = r.ents[b].pos.add(.{ .y = 1 }), .head = zone == .head, .splash = false, .view = r.time() }).write(&w);

                var rd: net.Reader = .{ .data = w.bytes() };
                var in: net.Input = .{ .time = 1 + id, .pos = r.ents[a].pos };

                in.hits[0] = net.Hit.read(&rd);
                in.hit_count = 1;
                r.onInput(a, r.ents[a].addr, in, 0);

                if (!weapons.lethal(spec, zone)) {
                    try std.testing.expect(r.ents[b].alive == (weapons.bodyHit(spec, weapons.gunDamage(spec, .common, 1), dist) < max_hp));
                    r.ents[a].kills = kills;

                    continue;
                }

                try std.testing.expect(!r.ents[b].alive);
                try std.testing.expectEqual(kills + 1, r.ents[a].kills);
                try std.testing.expectEqual(heads + @intFromBool(zone == .head), r.ents[a].headshots);
            }
        }
    }

    try std.testing.expect(snipers >= 3);
}

test "a sniper bot aims up before it fires and one torso hit downs a human, a rifle bot does not" {
    world.reset(std.heap.page_allocator);

    for ([_]u8{ comptime weapons.indexOf("Ranger"), comptime weapons.indexOf("Liner") }) |weapon| {
        const s = try sceneRoom(40);

        defer dropTestRoom(s.r);

        const r = s.r;
        const at: Vec3 = .{ .x = 0, .y = terrain.height(0, 0), .z = 0 };
        const far: Vec3 = .{ .x = 0, .y = terrain.height(0, 23), .z = 23 };
        const b = placeBot(r, at, far);
        var t: f32 = 0;
        var first: f32 = -1;
        var shots = r.ents[b].shots;
        var downed: u32 = 0;

        r.ents[b].weapon = weapon;
        r.ents[b].mag = weapons.specs[weapon].mag;

        while (t < 180) : (t += movement.dt) {
            placeHuman(r, s.h, far);
            r.ents[s.h].loud = 0;
            sceneStep(r, s.h, t);

            if (r.ents[b].shots != shots) {
                shots = r.ents[b].shots;

                if (first < 0) first = t;
            }

            if (!r.ents[s.h].alive) downed += 1;
        }

        try std.testing.expect(first >= 0);

        if (weapons.specs[weapon].class == .sniper) {
            try std.testing.expect(first >= botmind.scope_s);
            try std.testing.expect(downed > 0);
        } else {
            try std.testing.expectEqual(@as(u32, 0), downed);
        }
    }
}

test "a Ranger leg hit leaves a full health player standing" {
    const r = try testRoom(13, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 71, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 72, 2, 0).?;
    const ranger = weapons.specs[comptime weapons.indexOf("Ranger")];
    var w: net.Writer = .{};

    enter(r, a, 0);
    enter(r, b, 0);
    (net.Hit{ .id = 1, .target = @intCast(b), .amount = weapons.zoneHit(ranger, weapons.gunDamage(ranger, .common, 1), 80, .legs, max_hp), .at = r.ents[b].pos.add(.{ .y = 1 }), .head = false, .splash = false, .view = r.time() }).write(&w);

    var rd: net.Reader = .{ .data = w.bytes() };
    var in: net.Input = .{ .time = 2, .pos = r.ents[a].pos };

    in.hits[0] = net.Hit.read(&rd);
    in.hit_count = 1;
    r.onInput(a, r.ents[a].addr, in, 0);

    try std.testing.expect(r.ents[b].alive);
    try std.testing.expectApproxEqAbs(@as(f32, 2), r.ents[b].hp, 0.01);
}

const KillTally = struct {
    hits: u32 = 0,
    kills: u32 = 0,
    early: u32 = 0,
    missed: u32 = 0,
    cue_ms: f64 = 0,
};

fn killCueSim(r: *Room, a: usize, b: usize, third: usize, rtt_ms: f64, seed: u64) KillTally {
    const Pending = struct { tick: u64, amount: f32, head: bool, guess: bool, by: usize };
    var prng = std.Random.DefaultPrng.init(seed);
    const rng = prng.random();
    const one_way: u64 = @intFromFloat(@round(rtt_ms / 2 / net.tick_ms));
    const interp: u64 = @intFromFloat(@round(110 / net.tick_ms));
    var tally: KillTally = .{};
    var guns: [64]weapons.Spec = undefined;
    var gun_count: usize = 0;

    for (weapons.specs) |spec| {
        if (spec.fire != .hitscan or weapons.isMelee(spec) or gun_count == guns.len) continue;

        guns[gun_count] = spec;
        gun_count += 1;
    }

    for (0..3000) |_| {
        const spec = guns[rng.uintLessThan(usize, gun_count)];
        const dist = 5 + rng.float(f32) * @min(60, spec.range);
        const contested = rng.float(f32) < 0.35;
        var seen: [400]u8 = undefined;
        var queue: [256]Pending = undefined;
        var queued: usize = 0;
        var next_fire: f32 = rng.float(f32) * spec.interval;
        var next_third: f32 = rng.float(f32) * 0.3;
        var tick: u64 = 0;

        r.phase = .live;
        r.phase_end = r.tick + 100000;
        r.ents[b].alive = true;
        r.ents[b].hp = 5 + rng.float(f32) * 95;
        r.ents[b].since_hurt = rng.float(f32) * 8;
        r.ents[a].alive = true;
        r.ents[third].alive = true;

        while (tick < seen.len) : (tick += 1) {
            if (tick % net.snapshot_every == 0 or tick == 0) {
                seen[tick] = if (r.ents[b].alive) @intFromFloat(@ceil(std.math.clamp(r.ents[b].hp, 0, 255))) else 0;
            } else seen[tick] = seen[tick - 1];

            const now_s: f32 = @as(f32, @floatFromInt(tick)) / net.tick_hz;
            const look = tick -| (one_way + interp);
            const hp_seen = seen[look];

            if (hp_seen > 0 and now_s >= next_fire and queued + spec.pellets < queue.len) {
                next_fire += spec.interval;

                const head = spec.pellets == 1 and rng.float(f32) < 0.15;
                const amount = weapons.bodyHit(spec, weapons.gunDamage(spec, .common, 1), dist);

                for (0..spec.pellets) |_| {
                    queue[queued] = .{ .tick = tick + one_way, .amount = amount, .head = head, .guess = head or amount >= @as(f32, @floatFromInt(hp_seen)), .by = a };
                    queued += 1;
                }
            }

            if (contested and now_s >= next_third and queued < queue.len) {
                next_third += 0.1;
                queue[queued] = .{ .tick = tick + one_way, .amount = 15, .head = false, .guess = false, .by = third };
                queued += 1;
            }

            var i: usize = 0;

            while (i < queued) {
                const p = queue[i];

                if (p.tick != tick) {
                    i += 1;

                    continue;
                }

                queue[i] = queue[queued - 1];
                queued -= 1;

                const was_alive = r.ents[b].alive;
                const amount = if (p.head) @max(p.amount, r.ents[b].hp) else p.amount;

                if (was_alive) r.damage(b, amount, @intCast(p.by), p.head);

                if (p.by != a) continue;

                const killed = was_alive and !r.ents[b].alive;

                tally.hits += 1;

                if (killed) {
                    tally.kills += 1;
                    tally.cue_ms += rtt_ms + net.tick_ms * @as(f64, @floatFromInt(net.snapshot_every)) / 2;
                }

                if (p.guess and !killed) tally.early += 1;
                if (!p.guess and killed) tally.missed += 1;
            }

            r.step(0);

            if (!r.ents[b].alive and queued == 0) break;
        }
    }

    return tally;
}

test "local kill guesses against the server at several round trips" {
    const r = try testRoom(13, 20);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 61, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 62, 2, 0).?;
    const c3 = r.join(.{ .port = 1002, .addr = 0x0100007f }, net.nameOf("Charlie"), 63, 3, 0).?;

    enter(r, a, 0);
    enter(r, b, 0);
    enter(r, c3, 0);

    std.debug.print("\n[killcue] rtt_ms hits kills false_kill_cues missed_kill_cues confirmed_cue_delay_ms\n", .{});

    for ([_]f64{ 0, 50, 100, 200 }) |rtt| {
        const t = killCueSim(r, a, b, c3, rtt, 42);
        const kills: f64 = @floatFromInt(@max(1, t.kills));

        std.debug.print("[killcue] {d:>4} {d:>6} {d:>5} {d:>5} ({d:.1}% of kills) {d:>5} ({d:.1}%) {d:.0}\n", .{ rtt, t.hits, t.kills, t.early, @as(f64, @floatFromInt(t.early)) * 100 / kills, t.missed, @as(f64, @floatFromInt(t.missed)) * 100 / kills, t.cue_ms / kills });

        try std.testing.expect(t.kills > 0);
    }
}

test "two players entering on the same spot are moved apart" {
    var spots = [_]Vec3{ .{ .y = 2 }, .{ .x = 40, .y = 2 } };
    const kept = world.spawns;

    world.spawns = &spots;

    defer world.spawns = kept;

    const r = try testRoom(9, 10);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 41, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 42, 2, 0).?;

    enter(r, a, 0);
    enter(r, b, 0);

    try std.testing.expect(r.ents[a].pos.distance(r.ents[b].pos) > 2);
    try std.testing.expectEqual(@as(u8, 0), r.ents[a].warp);
    try std.testing.expectEqual(@as(u8, 1), r.ents[b].warp);

    r.onInput(b, r.ents[b].addr, .{ .time = 2, .pos = .{ .y = 2 } }, 0.1);

    try std.testing.expect(r.ents[a].pos.distance(r.ents[b].pos) > 2);

    r.onInput(b, r.ents[b].addr, .{ .time = 3, .pos = .{ .x = 40.5, .y = 2 } }, 0.2);

    try std.testing.expectEqual(@as(f32, 40.5), r.ents[b].pos.x);
    try std.testing.expectEqual(@as(f64, 0), r.ents[b].pin_until);
}

const Sim = struct {
    kills: [net.max_slots]u32 = @splat(0),
    bot: [net.max_slots]bool = @splat(false),
    human_ticks: u64 = 0,
    foe_ticks: u64 = 0,
    low: u32 = 0,
    low_lived: u32 = 0,
    recovered: u32 = 0,
    warps: u32 = 0,
    rays: u64 = 0,
    ticks: u64 = 0,
    cost: f64 = 0,
    worst: f64 = 0,
    human_deaths: u32 = 0,
    bot_deaths: u32 = 0,
    bots: u32 = 0,
    hits: u32 = 0,
    human_hits: u32 = 0,
    repicks: u32 = 0,
    respawn_picks: u32 = 0,
    reload_ticks: u32 = 0,
    reload_exposed: u32 = 0,
    tally: botmind.Mind.Tally = .{},
    sights: u32 = 0,
    first_hit: Times = .{},
    to_kill: Times = .{},
};

const Times = struct {
    all: [16384]f32 = undefined,
    n: usize = 0,

    fn add(t: *Times, v: f64) void {
        if (t.n == t.all.len) return;

        t.all[t.n] = @floatCast(v);
        t.n += 1;
    }

    fn merge(t: *Times, o: Times) void {
        for (o.all[0..o.n]) |v| t.add(v);
    }

    fn mean(t: Times) f64 {
        var sum: f64 = 0;

        for (t.all[0..t.n]) |v| sum += v;

        return sum / @as(f64, @floatFromInt(@max(1, t.n)));
    }

    fn at(t: *Times, q: f64) f64 {
        if (t.n == 0) return 0;

        std.mem.sort(f32, t.all[0..t.n], {}, std.sort.asc(f32));

        return t.all[@intFromFloat(@as(f64, @floatFromInt(t.n - 1)) * q)];
    }
};

const Pair = struct {
    since: f64 = -1,
    seen: f64 = -100,
    landed: bool = false,
    first: f64 = -1,
    last: f64 = -100,
    killed: f64 = -100,
};

fn sighted(r: *Room, a: usize, v: usize) bool {
    const from = r.ents[a].eye();
    const to = r.ents[v].center().sub(from);
    const d = @max(to.length(), 0.01);

    if (d >= botmind.sight) return false;

    const flat = to.flatLength();
    const fwd = math.flatDir(r.ents[a].yaw);

    if (d >= 10 and flat > 0.01 and (to.x * fwd.x + to.z * fwd.z) / flat <= 0.25) return false;

    return movement.raycast(world.pieces, from, to.scale(1 / d), d - 0.5) == null;
}

fn simMap(map: terrain.Map, seconds: u32, code: u16, sim: *Sim) !void {
    terrain.current = map;
    terrain.configure();
    world.reset(std.heap.page_allocator);
    world.build(std.heap.page_allocator);

    while (!nav.ready()) nav.prepare(world.pieces, bounds());

    prepareHubs();

    const r = try testRoom(code, 20);

    defer dropTestRoom(r);

    if (std.c.getenv("DF_BOTSEED")) |text| r.prng = std.Random.DefaultPrng.init(code + 1000 * try std.fmt.parseInt(u64, std.mem.span(text), 10));

    const h = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Human"), 1, 1, 0).?;

    enter(r, h, 0);
    r.ents[h].pos = r.spawnPoint(false);
    r.ents[h].body = movement.Player.spawn(r.ents[h].pos);
    r.ents[h].weapon = botWeapon(r);
    r.ents[h].mag = weapons.specs[r.ents[h].weapon].mag;
    r.ents[h].mind = botmind.Mind.init(h);

    while (r.free() != null) r.addBot();

    var low_at: [net.max_slots]f64 = @splat(-1);
    var was_low: [net.max_slots]bool = @splat(false);
    var warp: [net.max_slots]u8 = @splat(0);
    var pairs: [net.max_slots][net.max_slots]Pair = @splat(@splat(.{}));
    var hp: [net.max_slots]f32 = @splat(max_hp);
    var alive: [net.max_slots]bool = @splat(true);
    var back: [net.max_slots]f64 = @splat(-100);
    var tick: u64 = 0;
    const total: u64 = @as(u64, seconds) * net.tick_hz;

    while (tick < total) : (tick += 1) {
        const now = @as(f64, @floatFromInt(tick)) / net.tick_hz;

        r.ents[h].seen_at = now;

        for (&r.ents, 0..) |*e, i| {
            hp[i] = e.hp;
            alive[i] = e.alive;
        }

        const start = server.now();

        r.step(now);

        const cost = server.now() - start;

        if (r.ents[h].alive and r.phase == .live) {
            r.thinkBot(h, movement.dt);

            if (r.ents[h].mind.isLoud()) r.ents[h].loud = 0;
        }

        if (r.ents[h].alive and !alive[h]) {
            const at = r.spawnPoint(false);

            r.ents[h].pos = at;
            r.ents[h].body = movement.Player.spawn(at);
            r.ents[h].weapon = botWeapon(r);
            r.ents[h].mag = weapons.specs[r.ents[h].weapon].mag;
            r.ents[h].reload = 0;
            r.ents[h].mind.respawn();
        }

        for (&r.ents, 0..) |*v, j| {
            if (!v.used) continue;

            if (v.alive and !alive[j]) {
                back[j] = now;

                for (0..net.max_slots) |a| {
                    pairs[a][j].since = -1;
                    pairs[a][j].seen = -100;
                    pairs[a][j].first = -1;
                }

                continue;
            }

            const hurt = alive[j] and (!v.alive or v.hp < hp[j] - 0.01);
            const a: usize = v.attacker;

            if (!hurt or a >= net.max_slots or a == j) continue;

            const p = &pairs[a][j];

            sim.hits += 1;

            if (j == h) sim.human_hits += 1;

            if (p.first < 0 or now - p.last > 5) {
                p.first = now;

                if (now - back[j] < 8 and now - p.killed < 20) sim.repicks += 1;

                if (now - back[j] < 8) sim.respawn_picks += 1;
            }

            p.last = now;

            if (p.since >= 0 and !p.landed) {
                p.landed = true;
                sim.first_hit.add(now - p.since);
            }

            if (!v.alive) {
                sim.to_kill.add(now - p.first);
                p.killed = now;
            }
        }

        if (tick % 4 == 0) {
            for (0..net.max_slots) |a| {
                if (!r.ents[a].used or !r.ents[a].alive or r.ents[a].reload <= 0) continue;

                sim.reload_ticks += 1;

                for (0..net.max_slots) |j| {
                    if (a == j or !r.ents[j].used or !r.ents[j].alive or !sighted(r, j, a)) continue;

                    sim.reload_exposed += 1;

                    break;
                }
            }

            for (0..net.max_slots) |a| {
                if (a == h or !r.ents[a].used or !r.ents[a].alive) continue;

                for (0..net.max_slots) |j| {
                    if (a == j or !r.ents[j].used or !r.ents[j].alive or !sighted(r, a, j)) continue;

                    const p = &pairs[a][j];

                    if (p.since < 0 or now - p.seen > 3) {
                        p.since = now;
                        p.landed = false;
                        sim.sights += 1;
                    }

                    p.seen = now;
                }
            }
        }

        sim.ticks += 1;
        sim.cost += cost;
        sim.worst = @max(sim.worst, cost);

        for (&r.ents, 0..) |*e, i| {
            if (!e.used or !e.bot) continue;

            if (e.warp != warp[i]) sim.warps += 1;

            warp[i] = e.warp;

            if (!e.alive) {
                low_at[i] = -1;
                was_low[i] = false;

                continue;
            }

            if (e.foe != net.none) {
                sim.foe_ticks += 1;

                if (e.foe == h) sim.human_ticks += 1;
            }

            if (e.hp < 35) {
                was_low[i] = true;
            } else if (was_low[i] and e.hp >= 70) {
                sim.recovered += 1;
                was_low[i] = false;
            }

            if (low_at[i] < 0 and e.hp < 35) {
                low_at[i] = now;
                sim.low += 1;
            } else if (low_at[i] >= 0 and now - low_at[i] > 8) {
                sim.low_lived += 1;
                low_at[i] = -1;
            }
        }
    }

    for (&r.ents, 0..) |*e, i| {
        if (!e.used) continue;

        if (e.bot) {
            sim.kills[i] += e.kills;
            sim.bot[i] = true;
            sim.rays += e.mind.rays;

            inline for (@typeInfo(botmind.Mind.Tally).@"struct".field_names) |f| @field(sim.tally, f) += @field(e.mind.tally, f);
            sim.bot_deaths += e.deaths;
            sim.bots += 1;
        } else sim.human_deaths += e.deaths;
    }
}

fn share(part: anytype, whole: anytype) f64 {
    return @as(f64, @floatFromInt(part)) * 100 / @as(f64, @floatFromInt(@max(1, whole)));
}

test "bot sim" {
    const seconds_text = std.c.getenv("DF_BOTSIM") orelse return error.SkipZigTest;
    const seconds = std.fmt.parseInt(u32, std.mem.span(seconds_text), 10) catch 180;
    const maps = [_]terrain.Map{ .facility, .construction, .japan, .forest, .desert };

    defer botmind.retreats = true;

    const sums = try std.testing.allocator.create([2]Sim);

    defer std.testing.allocator.destroy(sums);

    sums.* = @splat(.{});

    var all_kills: [2]u32 = @splat(0);
    const sim = try std.testing.allocator.create(Sim);

    defer std.testing.allocator.destroy(sim);

    for (0..maps.len * 2) |n| {
        const map = maps[n / 2];
        sim.* = .{};

        botmind.retreats = n % 2 == 1;

        try simMap(map, seconds, @intCast(700 + n / 2), sim);

        var lo: u32 = 1 << 30;
        var hi: u32 = 0;
        var sum: u32 = 0;

        for (sim.kills, sim.bot) |k, bot| {
            if (!bot) continue;

            lo = @min(lo, k);
            hi = @max(hi, k);
            sum += k;
        }

        std.debug.print("{s} retreat {}: kills {d} (per bot {d} to {d}), human deaths {d}, human targeted {d:.1}% (chance {d:.1}%), fell under 35 hp {d}, alive 8 s later {d:.0}%, healed back to 70 {d}, warps {d}, step {d:.3} ms avg {d:.3} ms worst, sight rays {d:.1} per tick\n", .{
            @tagName(map),
            botmind.retreats,
            sum,
            lo,
            hi,
            sim.human_deaths,
            share(sim.human_ticks, sim.foe_ticks),
            100.0 / @as(f64, net.max_slots - 1),
            sim.low,
            share(sim.low_lived, sim.low),
            sim.recovered,
            sim.warps,
            sim.cost * 1000 / @as(f64, @floatFromInt(sim.ticks)),
            sim.worst * 1000,
            @as(f64, @floatFromInt(sim.rays)) / @as(f64, @floatFromInt(sim.ticks)),
        });

        const s = &sums[n % 2];

        all_kills[n % 2] += sum;
        s.human_ticks += sim.human_ticks;
        s.foe_ticks += sim.foe_ticks;
        s.low += sim.low;
        s.low_lived += sim.low_lived;
        s.recovered += sim.recovered;
        s.human_deaths += sim.human_deaths;
        s.bot_deaths += sim.bot_deaths;
        s.bots += sim.bots;
        s.hits += sim.hits;
        s.human_hits += sim.human_hits;
        s.repicks += sim.repicks;
        s.respawn_picks += sim.respawn_picks;
        s.sights += sim.sights;
        s.reload_ticks += sim.reload_ticks;
        s.reload_exposed += sim.reload_exposed;
        s.warps += sim.warps;

        inline for (@typeInfo(botmind.Mind.Tally).@"struct".field_names) |f| @field(s.tally, f) += @field(sim.tally, f);
        s.first_hit.merge(sim.first_hit);
        s.to_kill.merge(sim.to_kill);
    }

    for (sums, 0..) |*s, n| {
        const minutes = @as(f64, @floatFromInt(seconds)) / 60 * @as(f64, @floatFromInt(maps.len));

        std.debug.print("TOTAL retreat {}: sight to first hit p10 {d:.2} s p25 {d:.2} s mean {d:.2} s median {d:.2} s (sightings that led to a hit {d:.1}% of {d}), time to kill mean {d:.2} s median {d:.2} s, bot kills per minute {d:.1}, fell under 35 hp {d} alive 8 s later {d:.1}% healed to 70 {d}, human targeted {d:.1}% hit share {d:.1}% (chance {d:.1}%), human deaths {d} vs mean bot {d:.1}, respawn re-pick by own killer {d:.2}% of engagements, any fresh spawn hit {d:.1}%\n", .{
            n == 1,
            s.first_hit.at(0.1),
            s.first_hit.at(0.25),
            s.first_hit.mean(),
            s.first_hit.at(0.5),
            share(s.first_hit.n, s.sights),
            s.sights,
            s.to_kill.mean(),
            s.to_kill.at(0.5),
            @as(f64, @floatFromInt(all_kills[n])) / minutes,
            s.low,
            share(s.low_lived, s.low),
            s.recovered,
            share(s.human_ticks, s.foe_ticks),
            share(s.human_hits, s.hits),
            100.0 / @as(f64, net.max_slots - 1),
            s.human_deaths,
            @as(f64, @floatFromInt(s.bot_deaths)) / @as(f64, @floatFromInt(@max(1, s.bots))),
            share(s.repicks, s.to_kill.n + s.first_hit.n),
            share(s.respawn_picks, s.to_kill.n + s.first_hit.n),
        });
        std.debug.print("TACTICS retreat {}: warps {d}, replans {d}, reloads seen by an enemy {d:.1}% of reload time, holds {d}, peeks {d}, failed peeks {d}, same peek failed twice {d}, rotates {d}, pushes {d}, disengages {d}\n", .{
            n == 1,
            s.warps,
            s.tally.replans,
            share(s.reload_exposed, s.reload_ticks),
            s.tally.holds,
            s.tally.peeks,
            s.tally.failed_peeks,
            s.tally.repeat_peeks,
            s.tally.rotates,
            s.tally.pushes,
            s.tally.disengages,
        });
    }
}

const Scene = struct {
    trials: u32 = 0,
    first_hit: Times = .{},
    dealt: f64 = 0,
    shots: u32 = 0,
    skewed: u32 = 0,
    leak: u32 = 0,
    blind: u32 = 0,
    pull_goal: f64 = 0,
    pull_pos: f64 = 0,
    found: u32 = 0,
    lived: u32 = 0,
    broke: Times = .{},
    switched: Times = .{},
    flips: u32 = 0,
};

fn ground(x: f32, z: f32) ?Vec3 {
    const p: Vec3 = .{ .x = x, .y = terrain.height(x, z), .z = z };

    if (movement.solidAt(world.pieces, p) or movement.adrift(world.pieces, p) or p.y < movement.kill_y + 6) return null;

    return p;
}

fn eyeClear(a: Vec3, b: Vec3) bool {
    const from = a.add(.{ .y = movement.eye_height });
    const to = b.add(.{ .y = movement.height / 2 }).sub(from);
    const d = @max(to.length(), 0.01);

    return movement.raycast(world.pieces, from, to.scale(1 / d), d - 0.5) == null;
}

fn somewhere(rng: std.Random) ?Vec3 {
    const span = terrain.play * 0.7;

    return ground((rng.float(f32) * 2 - 1) * span, (rng.float(f32) * 2 - 1) * span);
}

fn near(rng: std.Random, from: Vec3, lo: f32, hi: f32) ?Vec3 {
    const ang = rng.float(f32) * std.math.tau;
    const d = lo + rng.float(f32) * (hi - lo);
    const p = ground(from.x + @sin(ang) * d, from.z + @cos(ang) * d) orelse return null;

    if (@abs(p.y - from.y) > 2.5) return null;

    return p;
}

fn sceneRoom(code: u16) !struct { r: *Room, h: usize } {
    const r = try testRoom(code, 20);
    const h = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Human"), 1, 1, 0).?;

    enter(r, h, 0);
    r.phase = .live;
    r.phase_end = 1 << 40;

    return .{ .r = r, .h = h };
}

fn placeBot(r: *Room, at: Vec3, face: Vec3) usize {
    r.addBot();

    var slot: usize = 0;

    for (r.ents, 0..) |e, i| {
        if (e.used and e.bot) slot = i;
    }

    const b = &r.ents[slot];
    const to = face.sub(at);

    b.pos = at;
    b.body = movement.Player.spawn(at);
    b.yaw = std.math.atan2(to.x, to.z);
    b.weapon = comptime weapons.indexOf("Liner");
    b.mag = weapons.specs[b.weapon].mag;
    r.resetHistory(slot);

    return slot;
}

fn placeHuman(r: *Room, h: usize, at: Vec3) void {
    r.ents[h].pos = at;
    r.ents[h].body = movement.Player.spawn(at);
    r.ents[h].hp = max_hp;
    r.ents[h].alive = true;
    r.ents[h].vel = .{};
}

fn yawError(b: Ent, at: Vec3) f32 {
    const to = at.sub(b.eye()).normalize();

    return std.math.acos(std.math.clamp(math.lookDir(b.yaw, b.pitch).dot(to), -1, 1));
}

fn duelScene(rng: std.Random, code: u16, out: *Scene) !void {
    const a = somewhere(rng) orelse return;
    const hp = near(rng, a, 7, 10) orelse return;

    if (!eyeClear(a, hp) or !eyeClear(hp, a)) return;

    const s = try sceneRoom(code);

    defer dropTestRoom(s.r);

    const r = s.r;
    const b = placeBot(r, a, hp);
    const side = flatSide(hp.sub(a));
    var t: f32 = 0;
    var shots = r.ents[b].shots;
    var hit = false;

    out.trials += 1;

    while (t < 6) : (t += movement.dt) {
        const sway = @sin(t * 2.2) * 2.5;
        const at = hp.add(side.scale(sway));

        r.ents[s.h].pos = at;
        r.ents[s.h].vel = side.scale(@cos(t * 2.2) * 5.5);
        r.ents[s.h].loud = 0;
        r.ents[s.h].hp = max_hp;
        sceneStep(r, s.h, t);

        if (r.ents[b].shots != shots) {
            shots = r.ents[b].shots;
            out.shots += 1;

            if (yawError(r.ents[b], r.ents[s.h].center()) > 0.17) out.skewed += 1;
        }

        if (r.ents[s.h].hp < max_hp - 0.01) {
            out.dealt += max_hp - r.ents[s.h].hp;

            if (!hit) out.first_hit.add(t);

            hit = true;
        }
    }
}

fn rotateScene(rng: std.Random, code: u16, out: *Scene) !void {
    const a = somewhere(rng) orelse return;
    const h1 = near(rng, a, 12, 20) orelse return;
    const h2 = near(rng, h1, 18, 30) orelse return;

    if (!eyeClear(a, h1) or eyeClear(a, h2) or h2.sub(a).flatLength() < 10) return;

    const s = try sceneRoom(code);

    defer dropTestRoom(s.r);

    const r = s.r;
    const b = placeBot(r, a, h1);
    const axis = flatSide(h1.sub(a));
    const off = h2.sub(h1);
    const mirror = h1.add(off.sub(axis.scale(2 * (off.x * axis.x + off.z * axis.z))));
    const decoy = ground(mirror.x, mirror.z) orelse return;

    if (eyeClear(a, decoy) or @abs(decoy.y - h2.y) > 2.5) return;

    var t: f32 = 0;
    var found = false;

    placeHuman(r, s.h, h1);
    out.trials += 1;

    while (t < 16) : (t += movement.dt) {
        const hidden = t > 2;

        if (hidden) {
            r.ents[s.h].pos = h2;
        } else {
            r.ents[s.h].loud = 0;

            if (@mod(t, 0.5) < movement.dt) r.damage(b, 4, @intCast(s.h), false);
        }

        r.ents[s.h].hp = max_hp;
        sceneStep(r, s.h, t);

        if (!r.ents[b].alive) break;

        if (!hidden) continue;

        const m = r.ents[b].mind;

        if (m.sees(@intCast(s.h))) found = true;

        if (found or m.known[s.h].age < 2) continue;

        out.blind += 1;
        out.pull_goal += m.goal.sub(decoy).flatLength() - m.goal.sub(h2).flatLength();
        out.pull_pos += r.ents[b].pos.sub(decoy).flatLength() - r.ents[b].pos.sub(h2).flatLength();

        if (m.goal.sub(h2).flatLength() < 6 and m.goal.sub(h1).flatLength() > 6) out.leak += 1;
    }

    if (found) out.found += 1;
}

fn woundedScene(rng: std.Random, code: u16, out: *Scene) !void {
    const a = somewhere(rng) orelse return;
    const hp = near(rng, a, 12, 18) orelse return;

    if (!eyeClear(a, hp) or !eyeClear(hp, a)) return;

    const s = try sceneRoom(code);

    defer dropTestRoom(s.r);

    const r = s.r;
    const b = placeBot(r, a, hp);
    var t: f32 = 0;
    var broke = false;

    placeHuman(r, s.h, hp);
    r.ents[b].hp = 30;
    r.ents[b].since_hurt = 0;
    r.ents[b].attacker = @intCast(s.h);
    out.trials += 1;

    while (t < 6) : (t += movement.dt) {
        const clear = eyeClear(hp, r.ents[b].pos);

        r.ents[s.h].hp = max_hp;

        if (clear) {
            r.ents[s.h].loud = 0;

            if (@mod(t, 0.45) < movement.dt and t > 0.6) r.damage(b, 6, @intCast(s.h), false);
        } else if (!broke) {
            broke = true;
            out.broke.add(t);
        }

        sceneStep(r, s.h, t);

        if (!r.ents[b].alive) return;
    }

    out.lived += 1;
}

fn thirdScene(rng: std.Random, code: u16, out: *Scene) !void {
    const a = somewhere(rng) orelse return;
    const bp = near(rng, a, 12, 18) orelse return;
    const cp = near(rng, a, 9, 14) orelse return;

    if (!eyeClear(a, bp) or !eyeClear(bp, a) or !eyeClear(cp, a) or !eyeClear(a, cp) or cp.sub(bp).flatLength() < 8) return;

    const s = try sceneRoom(code);

    defer dropTestRoom(s.r);

    const r = s.r;
    const one = placeBot(r, a, bp);
    const two = placeBot(r, bp, a);
    var t: f32 = 0;
    var last = r.ents[one].foe;
    var switched = false;

    placeHuman(r, s.h, cp.add(.{ .y = -50 }));
    out.trials += 1;

    while (t < 8) : (t += movement.dt) {
        r.ents[one].hp = @max(r.ents[one].hp, 40);
        r.ents[two].hp = @max(r.ents[two].hp, 40);

        if (t > 2) {
            r.ents[s.h].pos = cp;
            r.ents[s.h].hp = max_hp;
            r.ents[s.h].loud = 0;

            if (@mod(t, 0.35) < movement.dt and eyeClear(cp, r.ents[one].pos)) r.damage(one, 5, @intCast(s.h), false);
        } else {
            r.ents[s.h].alive = false;
        }

        if (t > 2 and !r.ents[s.h].alive) r.ents[s.h].alive = true;

        sceneStep(r, s.h, t);

        const foe = r.ents[one].foe;

        if (foe != last and t > 2) out.flips += 1;

        last = foe;

        if (!switched and t > 2 and foe == s.h) {
            switched = true;
            out.switched.add(t - 2);
        }
    }
}

fn sceneStep(r: *Room, h: usize, t: f32) void {
    r.ents[h].seen_at = t;
    r.step(t);
}

fn flatSide(v: Vec3) Vec3 {
    const l = @max(v.flatLength(), 0.001);

    return .{ .x = v.z / l, .z = -v.x / l };
}

test "bot sim scenes" {
    const text = std.c.getenv("DF_BOTSCENE") orelse return error.SkipZigTest;
    const per = std.fmt.parseInt(u32, std.mem.span(text), 10) catch 40;
    const maps = [_]terrain.Map{ .facility, .construction, .japan, .forest, .desert };
    const scenes = try std.testing.allocator.create([4]Scene);

    defer std.testing.allocator.destroy(scenes);

    scenes.* = @splat(.{});

    for (maps, 0..) |map, mi| {
        terrain.current = map;
        terrain.configure();
        world.reset(std.heap.page_allocator);
        world.build(std.heap.page_allocator);

        while (!nav.ready()) nav.prepare(world.pieces, bounds());

        prepareScene();

        var prng = std.Random.DefaultPrng.init(9000 + mi);
        const rng = prng.random();
        var tries: u32 = 0;

        while (tries < per * 40 and (scenes[0].trials < per * (mi + 1) or scenes[1].trials < per * (mi + 1) or scenes[2].trials < per * (mi + 1) or scenes[3].trials < per * (mi + 1))) : (tries += 1) {
            const code: u16 = @intCast(800 + tries % 100);

            switch (tries % 4) {
                0 => if (scenes[0].trials < per * (mi + 1)) try duelScene(rng, code, &scenes[0]),
                1 => if (scenes[1].trials < per * (mi + 1)) try rotateScene(rng, code, &scenes[1]),
                2 => if (scenes[2].trials < per * (mi + 1)) try woundedScene(rng, code, &scenes[2]),
                else => if (scenes[3].trials < per * (mi + 1)) try thirdScene(rng, code, &scenes[3]),
            }
        }
    }

    const d = &scenes[0];
    const o = &scenes[1];
    const w = &scenes[2];
    const x = &scenes[3];

    std.debug.print("SCENE close duel ({d} trials, 7 to 10 m, target strafing): first hit median {d:.2} s, hit in 6 s {d:.0}%, damage per trial {d:.0}, shots {d}, shots fired with the visible aim more than 10 deg off the target {d:.1}%\n", .{ d.trials, d.first_hit.at(0.5), share(d.first_hit.n, d.trials), d.dealt / @as(f64, @floatFromInt(@max(1, d.trials))), d.shots, share(d.skewed, d.shots) });
    std.debug.print("SCENE player rotates out of sight ({d} trials): bot goal on the hidden player while it had no fresh clue {d:.1}% of blind time, pull toward the true hiding spot over its mirror image: goal {d:.2} m, body {d:.2} m, found by sight within 14 s {d:.0}%\n", .{ o.trials, share(o.leak, o.blind), o.pull_goal / @as(f64, @floatFromInt(@max(1, o.blind))), o.pull_pos / @as(f64, @floatFromInt(@max(1, o.blind))), share(o.found, o.trials) });
    std.debug.print("SCENE wounded bot at 30 hp under fire ({d} trials): alive after 6 s {d:.0}%, broke line of sight median {d:.2} s ({d:.0}% of trials)\n", .{ w.trials, share(w.lived, w.trials), w.broke.at(0.5), share(w.broke.n, w.trials) });
    std.debug.print("SCENE third player joins a duel and shoots ({d} trials): switched to the shooter {d:.0}%, median {d:.2} s, target flips per trial {d:.2}\n", .{ x.trials, share(x.switched.n, x.trials), x.switched.at(0.5), @as(f64, @floatFromInt(x.flips)) / @as(f64, @floatFromInt(@max(1, x.trials))) });
}

fn prepareScene() void {
    prepareHubs();
}

test "lobby fill retires dead and idle bots before one a player is fighting" {
    const r = try testRoom(14, 20);

    defer dropTestRoom(r);

    r.wanted_bots = net.max_slots - 1;

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 71, 1, 0).?;

    enter(r, a, 0);

    try std.testing.expectEqual(@as(u8, net.max_slots - 1), r.bots());

    var fighting: usize = net.max_slots;
    var dead: usize = net.max_slots;

    for (r.ents, 0..) |e, i| {
        if (!e.used or !e.bot) continue;

        if (fighting == net.max_slots) fighting = i else if (dead == net.max_slots) dead = i;
    }

    r.ents[a].attacker = @intCast(fighting);
    r.ents[a].since_hurt = 0;
    r.ents[dead].alive = false;

    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 72, 2, 0).?;

    try std.testing.expectEqual(dead, b);
    try std.testing.expect(r.ents[fighting].used and r.ents[fighting].bot);

    r.wanted_bots = 2;
    r.balance();

    try std.testing.expect(r.ents[fighting].used and r.ents[fighting].bot);
    try std.testing.expectEqual(@as(u8, 2), r.bots());

    r.wanted_bots = 0;
    r.fill = 1;
    r.balance();

    try std.testing.expect(r.ents[fighting].used and r.ents[fighting].bot);
    try std.testing.expect(r.trim);

    r.ents[a].since_hurt = 10;
    r.ents[a].attacker = net.none;
    r.ents[fighting].foe = net.none;
    r.ents[fighting].mind.mode = .roam;
    r.tick = net.tick_hz - 1;
    r.ents[a].seen_at = 0;
    r.ents[b].seen_at = 0;
    r.step(0);

    try std.testing.expect(!r.ents[fighting].used);
    try std.testing.expect(!r.trim);
}

test "a silent player keeps the slot for a minute and returns to it" {
    const r = try testRoom(7, 10);

    defer dropTestRoom(r);

    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const slot = r.join(addr, @as([net.name_len]u8, @splat(0)), 0, 1, 0) orelse return error.TestUnexpectedResult;
    const token = r.ents[slot].token;

    enter(r, slot, 0);

    var t: f64 = 0;

    while (t < 30) : (t += 1.0 / 30.0) r.step(t);

    try std.testing.expect(r.ents[slot].used);
    try std.testing.expect(!r.expired(30));

    enter(r, slot, 30);
    r.step(30.04);

    try std.testing.expect(r.ents[slot].used);
    try std.testing.expectEqual(token, r.ents[slot].token);
    try std.testing.expectEqual(@as(u8, 1), r.humans());
}

test "a room whose players all went quiet stays open and rejoinable" {
    const r = try testRoom(8, 10);

    defer dropTestRoom(r);

    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    _ = r.join(addr, @as([net.name_len]u8, @splat(0)), 0, 1, 0) orelse return error.TestUnexpectedResult;

    try std.testing.expect(!r.expired(10));

    r.ents[0] = .{};

    try std.testing.expect(!r.expired(10 + room_idle - 1));
    try std.testing.expect(r.expired(10 + room_idle + 1));
}

fn tdmRoom(code: u16, mode: team.Mode) !*Room {
    const r = try testRoom(code, 10);

    r.mode = mode;

    return r;
}

test "character IDs stay stable for players and bots across combat, badminton and sword rooms" {
    const Mode = enum { combat, badminton, sword };
    for (std.enums.values(Mode)) |mode| {
        const r = try tdmRoom(753, if (mode == .sword) .ffa else .tdm3);
        defer dropTestRoom(r);
        switch (mode) {
            .combat => {},
            .badminton => r.badminton = .init(.squad, .{}, 5),
            .sword => r.sword = .init(.duel, terrain.current, 5),
        }
        const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
        const me = r.join(addr, net.nameOf("Player"), 0, 1, 0).?;
        try std.testing.expect(r.bots() > 0);
        for (r.ents, 0..) |e, slot| {
            if (e.bot) try std.testing.expectEqual(shared.characters.bot(slot), e.look);
        }
        for ([_]u8{ 2, 1, 8, 3, 9, 10, 255 }, [_]u8{ 2, 0, 8, 0, 9, 0, 0 }, 1..) |id, expected, tick| {
            r.onInput(me, addr, .{ .time = @intCast(tick), .look = id, .colors = 0x123 }, @floatFromInt(tick));
            try std.testing.expectEqual(expected, r.ents[me].look);
            try std.testing.expectEqual(0x123, r.ents[me].colors);
        }
    }
}

test "a team room puts two humans on opposite teams and fills the rest with bots" {
    const r = try tdmRoom(31, .tdm3);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 41, 1, 0).?;
    const b = r.join(.{ .port = 1001, .addr = 0x0100007f }, net.nameOf("Bravo"), 42, 2, 0).?;

    try std.testing.expect(team.of(@intCast(a)) != team.of(@intCast(b)));

    var count = [2]u8{ 0, 0 };

    for (r.ents[0..6], 0..) |e, i| {
        try std.testing.expect(e.used);
        count[team.of(@intCast(i))] += 1;
    }

    try std.testing.expectEqual([2]u8{ 3, 3 }, count);

    for (r.ents[6..]) |e| try std.testing.expect(!e.used);

    try std.testing.expectEqual(@as(u8, 2), r.humans());
    try std.testing.expectEqual(@as(u8, 4), r.bots());
}

test "teammates cannot hurt each other and enemy kills score for the killer's team" {
    const r = try tdmRoom(32, .tdm3);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 41, 1, 0).?;

    enter(r, a, 0);

    var mate: ?usize = null;
    var foe: ?usize = null;

    for (r.ents, 0..) |e, i| {
        if (!e.used or i == a) continue;

        if (team.of(@intCast(i)) == team.of(@intCast(a))) mate = i else foe = i;
    }

    const m = mate.?;
    const f = foe.?;

    r.damage(m, 500, @intCast(a), false);

    try std.testing.expect(r.ents[m].alive);
    try std.testing.expectEqual(@as(f32, 100), r.ents[m].hp);
    try std.testing.expectEqual(@as(u16, 0), r.score[0] + r.score[1]);

    r.damage(f, 500, @intCast(a), false);

    try std.testing.expect(!r.ents[f].alive);
    try std.testing.expectEqual(@as(u16, 1), r.score[team.of(@intCast(a))]);
    try std.testing.expectEqual(@as(u32, 1), r.ents[a].kills);
}

test "a team round ends as soon as a team reaches the score to win, then restarts at zero" {
    const r = try tdmRoom(33, .tdm3);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 41, 1, 0).?;

    enter(r, a, 0);
    r.step(0);

    try std.testing.expectEqual(net.Phase.live, r.phase);

    const side = team.of(@intCast(a));
    const goal = r.mode.winScore();

    for (0..goal) |_| {
        for (&r.ents, 0..) |*e, i| {
            if (e.used and team.of(@intCast(i)) != side) {
                e.alive = true;
                e.hp = 100;
                e.spawned = true;
                r.damage(i, 500, @intCast(a), false);

                break;
            }
        }
    }

    try std.testing.expectEqual(goal, r.score[side]);

    r.step(0);

    try std.testing.expectEqual(net.Phase.results, r.phase);

    r.tick = r.phase_end;
    r.step(1);

    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(@as(u16, 0), r.score[0] + r.score[1]);
}

test "bots in a team room only target the other team" {
    const r = try tdmRoom(34, .tdm5);

    defer dropTestRoom(r);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 41, 1, 0).?;

    enter(r, a, 0);

    for (r.ents[0..10], 0..) |e, i| {
        if (!e.used) continue;

        for (r.ents[0..10], 0..) |o, j| {
            if (!o.used or !o.alive or !o.spawned) continue;

            try std.testing.expectEqual(team.of(@intCast(i)) != team.of(@intCast(j)), r.foeOk(i, j));
        }
    }
}

fn pointsWorld(map: terrain.Map) void {
    terrain.current = map;
    terrain.configure();
    world.reset(std.heap.page_allocator);
    world.build(std.heap.page_allocator);

    nav.prepare(world.pieces, bounds());

    while (!nav.ready()) nav.prepare(world.pieces, bounds());

    prepareHubs();
    sides = team.Sides.build(world.spawns);
}

fn walkIn(r: *Room, slot: usize, pos: Vec3, now: f64) void {
    r.onInput(slot, r.ents[slot].addr, .{ .time = 1, .pos = pos }, now);
}

test "a points room holds the attackers, keeps everyone safe while preparing and sends the state" {
    const was = terrain.current;

    defer {
        terrain.current = was;
        terrain.configure();
        world.reset(std.heap.page_allocator);
    }

    terrain.current = .desert;
    terrain.configure();

    const r = try testRoom(41, 10);

    defer dropTestRoom(r);

    r.openPoints(.push);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 71, 1, 0).?;
    const m = &r.points.?;

    try std.testing.expectEqual(@as(u8, 9), r.bots());
    try std.testing.expectEqual(team.of(@intCast(a)), m.state.attackers);

    walkIn(r, a, .{ .y = 2 }, 0);

    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expect(m.away(a, r.ents[a].pos) < shared.pointplaces.pen);

    const warp = r.ents[a].warp;

    walkIn(r, a, m.zone.at, 2);

    try std.testing.expect(r.ents[a].warp != warp);
    try std.testing.expect(m.away(a, r.ents[a].pos) < shared.pointplaces.pen);

    r.damage(a, 500, 1, false);

    try std.testing.expect(r.ents[a].alive);

    var now: f64 = 3.5;

    m.state.prepare = 0.01;
    r.step(now);

    try std.testing.expectEqual(shared.points.Phase.live, m.state.phase);

    m.clock = 10;
    m.born = @splat(0);
    r.damage(a, 500, 1, false);

    try std.testing.expect(!r.ents[a].alive);
    try std.testing.expectEqual([2]u16{ 0, 3 }, r.score);

    const seated = r.ents[a].warp;
    var waited: f32 = 0;

    while (!r.ents[a].alive and waited < 12) : (waited += movement.dt) {
        now += movement.dt;
        r.ents[a].seen_at = now;
        r.step(now);
    }

    try std.testing.expect(r.ents[a].alive and waited > 2.9);
    try std.testing.expect(r.ents[a].warp != seated);
    try std.testing.expect(m.away(a, r.ents[a].pos) < shared.pointplaces.pen);
    try std.testing.expect(m.safe(a));
}

test "a points round ends for the team that won and the next one swaps the attackers" {
    const was = terrain.current;

    defer {
        terrain.current = was;
        terrain.configure();
        world.reset(std.heap.page_allocator);
    }

    terrain.current = .japan;
    terrain.configure();

    const r = try testRoom(42, 10);

    defer dropTestRoom(r);

    r.openPoints(.push);

    const a = r.join(.{ .port = 1000, .addr = 0x0100007f }, net.nameOf("Alpha"), 72, 1, 0).?;

    enter(r, a, 0);

    const m = &r.points.?;
    const first = m.state.attackers;

    m.state.phase = .live;
    m.state.active = 2;
    m.state.clock = 0.001;
    m.state.points[0].owner = first;
    m.state.points[1].owner = first;

    var now: f64 = 0;
    var ticks: u32 = 0;

    while (r.phase == .live and ticks < 600) : (ticks += 1) {
        now += movement.dt;
        r.step(now);
    }

    try std.testing.expectEqual(net.Phase.results, r.phase);
    try std.testing.expectEqual(@as(?u8, 1 - first), m.state.winner);
    try std.testing.expect(r.ents[a].scored);

    r.phase_end = r.tick;
    r.step(now + 0.1);

    try std.testing.expectEqual(net.Phase.live, r.phase);
    try std.testing.expectEqual(1 - first, r.points.?.state.attackers);
    try std.testing.expectEqual(shared.points.Phase.prepare, r.points.?.state.phase);
    try std.testing.expectEqual(@as(u8, 0), r.points.?.state.active);
}

test "bot sim points rooms" {
    const text = std.c.getenv("DF_POINTSROOM") orelse return error.SkipZigTest;
    const games = std.fmt.parseInt(u32, std.mem.span(text), 10) catch 4;

    for (shared.pointplaces.maps) |map| {
        pointsWorld(map);

        for ([_]shared.points.Mode{ .hill, .push }) |mode| {
            var won: u32 = 0;
            var seconds: f32 = 0;
            var taken: u32 = 0;
            var kills: u32 = 0;
            var moved: u32 = 0;
            var ticks: u64 = 0;
            const began = server.now();

            for (0..games) |i| {
                const r = try testRoom(@intCast(60 + i), 10);

                defer dropTestRoom(r);

                r.openPoints(mode);
                r.beginPoints(mode, @intCast(i & 1));
                r.prng = std.Random.DefaultPrng.init(300 + i);

                for (0..10) |_| r.addBot();

                r.startRound();

                const m = &r.points.?;
                var warps: [net.max_slots]u8 = @splat(0);
                var state = m.state;
                var now: f64 = 0;

                while (r.phase == .live and now < 900) : (now += movement.dt) {
                    r.step(now);
                    ticks += 1;

                    if (shared.points.between(state, m.state).taken != null) taken += 1;

                    state = m.state;
                }

                for (r.ents, &warps) |e, *w| {
                    moved += e.warp -% w.*;
                    kills += e.kills;
                }

                try std.testing.expect(m.state.winner != null);

                if (m.state.winner == m.state.attackers) won += 1;

                seconds += m.clock;
            }

            const n: f32 = @floatFromInt(games);

            std.debug.print("room {s:12} {s} {d} games: first side won {d}, {d:.0} s, captures {d:.1}, kills {d:.0}, relocated {d}, {d:.3} ms a tick\n", .{ @tagName(map), @tagName(mode), games, won, seconds / n, @as(f32, @floatFromInt(taken)) / n, @as(f32, @floatFromInt(kills)) / n, moved, (server.now() - began) * 1000 / @as(f64, @floatFromInt(ticks)) });
        }
    }
}

test "Battle room relays both amphibious axles and preserves the boosting driver's claim" {
    const r = try testRoom(79, 10);
    defer dropTestRoom(r);
    r.battle = shared.maps.battle.get(.battle_island).?;
    const half = terrain.half;
    defer terrain.half = half;
    terrain.half = shared.maps.battle.half;
    const driver = r.join(.{ .port = 9100, .addr = 0x0100007f }, net.nameOf("Driver"), 0, 1, 0).?;
    const other = r.join(.{ .port = 9101, .addr = 0x0100007f }, net.nameOf("Observer"), 0, 2, 0).?;
    var ride: net.Ride = .{ .kind = net.RideKind.ground, .index = 0, .pos = .{ .x = 910, .y = 0.22, .z = -340 }, .flags = net.RideFlag.occupied | net.RideFlag.boosting };
    for ([_][2]f32{ .{ 0, 0 }, .{ 0.8, 0.2 }, .{ 1, 1 }, .{ 0.2, 0.8 }, .{ 0, 0 } }, 1..) |folds, tick| {
        ride.setFolds(folds[0], folds[1]);
        const command: net.Input = .{ .time = @intCast(tick), .pos = ride.pos, .flags = net.InFlag.alive, .ride = ride };
        var request: net.Writer = .{};
        command.write(&request);
        var rd: net.Reader = .{ .data = request.bytes() };
        const input = net.Input.read(&rd);
        try std.testing.expect(rd.ok);
        r.onInput(driver, r.ents[driver].addr, input, @as(f64, @floatFromInt(tick)) / 60);
        const car = r.ents[driver].ride;
        try std.testing.expect(!r.available(other, ride));
        var snapshot: net.Snapshot = .{ .count = 1, .you = @intCast(other) };
        snapshot.ents[0] = .{ .slot = @intCast(driver), .flags = net.EntFlag.riding | net.EntFlag.wide, .ride = car, .pos = car.pos };
        var packet: net.Writer = .{};
        snapshot.write(&packet);
        var view: net.Reader = .{ .data = packet.bytes() };
        const seen = net.Snapshot.read(&view).ents[0].ride;
        try std.testing.expect(view.ok and seen.drives());
        try std.testing.expectEqual(ride.flags, seen.flags);
        try std.testing.expectEqual(ride.pos, seen.pos);
        try std.testing.expectEqual(folds, seen.folds());
    }
}

test "battle room reserves rides, scores hull damage once, and waits for redeployment" {
    const r = try testRoom(78, 10);
    defer dropTestRoom(r);
    r.battle = shared.maps.battle.get(.battle_volcano).?;
    r.fill = 12;
    r.mode = .tdm3;
    const a = r.join(.{ .port = 9100, .addr = 0x0100007f }, net.nameOf("Pilot"), 0, 1, 0).?;
    const b = r.join(.{ .port = 9101, .addr = 0x0100007f }, net.nameOf("Driver"), 0, 2, 0).?;
    try std.testing.expectEqual(@as(u8, 0), r.bots());
    const jet: net.Ride = .{ .kind = net.RideKind.fighter, .index = @intCast(r.battle.?.jets.len + a), .model = 2, .flags = net.RideFlag.occupied };
    const truck: net.Ride = .{ .kind = net.RideKind.truck, .index = 0, .flags = net.RideFlag.occupied };
    const drive: net.Input = .{ .flags = net.InFlag.alive, .ride = truck };
    var fly: net.Input = .{ .flags = net.InFlag.alive, .ride = jet };
    r.onInput(b, r.ents[b].addr, drive, 0);
    r.onInput(a, r.ents[a].addr, drive, 0);
    try std.testing.expect(!r.ents[a].spawned);
    r.onInput(a, r.ents[a].addr, fly, 0);
    try std.testing.expect(r.ents[a].spawned and r.ents[b].spawned);
    try std.testing.expectEqual(net.Phase.live, r.phase);
    fly.hit_count = 1;
    fly.hits[0] = .{ .id = 1, .target = @intCast(b), .amount = shared.samtruck.max_hp / 2, .at = .{}, .head = false, .splash = false, .view = 0, .hull = true };
    r.onInput(a, r.ents[a].addr, fly, 1);
    r.onInput(a, r.ents[a].addr, fly, 1);
    try std.testing.expectEqual(@as(f32, 50), r.ents[b].hp);
    fly.hits[0].id = 2;
    r.onInput(a, r.ents[a].addr, fly, 2);
    try std.testing.expect(!r.ents[b].alive);
    try std.testing.expectEqual(@as(u16, 1), r.score[team.of(@intCast(a))]);
    r.onInput(b, r.ents[b].addr, drive, 2);
    try std.testing.expect(!r.ents[b].alive);
    r.ents[b].dead_t = 0;
    r.onInput(b, r.ents[b].addr, drive, 6);
    try std.testing.expect(r.ents[b].alive and r.ents[b].ride.kind == net.RideKind.truck);
    r.onInput(b, r.ents[b].addr, .{ .flags = net.InFlag.wrecked }, 7);
    try std.testing.expect(!r.ents[b].alive);
    try std.testing.expectEqual(@as(u16, 1), r.score[team.of(@intCast(a))]);
    r.restartRound(8);
    try std.testing.expect(!r.ents[a].spawned and !r.ents[b].spawned);
    try std.testing.expectEqual(net.RideKind.none, r.ents[a].ride.kind);
}

test "badminton room limits creation to ordinary combat courts and team rules" {
    const rules = team.bits(.tdm3);
    for (shared.pointplaces.maps) |map| try std.testing.expect(allowsBadminton(@backingInt(map), rules));
    for ([_]terrain.Map{ .airspace, .battle_island, .desert_race }) |map| try std.testing.expect(!allowsBadminton(@backingInt(map), rules));
    for ([_]u8{ 0, rules | net.sniper_only_bit, rules | net.drone_bit, rules | 1 }) |bits|
        try std.testing.expect(!allowsBadminton(@backingInt(terrain.Map.forest), bits));
}

test "badminton room only packs racket styles for opted-in recipients" {
    const r = try tdmRoom(754, .tdm3);
    defer dropTestRoom(r);
    r.badminton = .init(.squad, .{}, 5);
    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const a = r.join(addr, net.nameOf("Iris"), 0, 1, 0).?;
    const b = r.join(addr, net.nameOf("Legacy"), 0, 2, 0).?;
    const classic = r.join(addr, net.nameOf("Classic"), 0, 3, 0).?;
    r.onInput(a, addr, .{ .time = 100, .weapon = net.Racket.offer(5), .colors = 0x0abc }, 0);
    r.onInput(a, addr, .{ .time = 90, .weapon = net.Racket.offer(2) }, 0.1);
    r.onInput(b, addr, .{ .weapon = weapons.knife }, 0);
    r.onInput(classic, addr, .{ .weapon = net.Racket.offer(0) }, 0);
    try std.testing.expectEqual(weapons.knife, r.ents[a].weapon);
    try std.testing.expectEqual(5, r.ents[a].racket.?);
    try std.testing.expect(r.ents[b].racket == null);
    var modern: net.Writer = .{};
    var old: net.Writer = .{};
    r.writeRoster(&modern, &r.ents[classic]);
    r.writeRoster(&old, &r.ents[b]);
    try std.testing.expectEqual(old.len, modern.len);
    var legacy: net.Reader = .{ .data = old.bytes() };
    var current: net.Reader = .{ .data = modern.bytes() };
    try std.testing.expectEqual(r.ents[classic].token, current.header().?.token);
    try std.testing.expectEqual(r.ents[b].token, legacy.header().?.token);
    try std.testing.expectEqual(6, current.u8v());
    try std.testing.expectEqual(6, legacy.u8v());
    for (0..6) |slot| {
        const raw = current.u8v();
        try std.testing.expectEqual(slot, legacy.u8v());
        try std.testing.expectEqual(slot, net.Racket.slotOf(raw));
        try std.testing.expectEqual(@as(u8, if (slot == a) 5 else 0), net.Racket.styleOf(raw));
        try std.testing.expectEqual(legacy.u8v(), current.u8v());
        try std.testing.expectEqual(legacy.name(), current.name());
        try std.testing.expectEqual(legacy.u8v(), current.u8v());
        try std.testing.expectEqual(legacy.u16v(), current.u16v());
    }
    try std.testing.expectEqual(0, current.u8v());
    try std.testing.expectEqual(0, legacy.u8v());
    try std.testing.expect(current.ok and legacy.ok and current.at == modern.len and legacy.at == old.len);
    r.onInput(a, addr, .{ .time = 110, .weapon = 0xd6 }, 0.2);
    try std.testing.expect(r.ents[a].racket == null);
}

test "badminton room bots turn and look up while retreating for a lob" {
    const r = try tdmRoom(758, .tdm3);
    defer dropTestRoom(r);
    var m: shuttle.online.Match = .init(.duel, .{}, 83);
    m.state.phase = .rally;
    m.state.by = 1;
    m.state.from = .{ .x = 0.4, .y = 2.1, .z = 4 };
    m.state.to = .{ .x = 2, .z = -6.9 };
    m.state.shot = .clear;
    m.flight = m.state.flight();
    const bot = &r.ents[0];
    bot.pos = .{ .z = -1.1 };
    bot.bot = true;
    bot.yaw = 0;
    bot.pitch = 0;
    for (0..27) |_| r.stepBadminton(&m, shuttle.tick);
    try std.testing.expect(bot.pos.z < -2);
    try std.testing.expect(bot.yaw > 0.6 and bot.yaw < 1.3);
    try std.testing.expect(bot.pitch > 0.15);
    for (0..120) |_| {
        r.stepBadminton(&m, shuttle.tick);
        if (m.state.by == 0) break;
    }
    try std.testing.expect(m.state.by == 0);
    try std.testing.expect(@abs(bot.yaw) < 0.5);
}

test "badminton room fills 1v1 and 3v3 seats, rejects combat and ends at seven" {
    for ([_]shuttle.Mode{ .duel, .squad }) |mode| {
        const r = try tdmRoom(754, .tdm3);
        defer dropTestRoom(r);
        r.badminton = .init(mode, .{}, 5);
        const n = mode.capacity();
        const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
        for (0..n) |i| {
            const seat = r.join(addr, net.nameOf("Player"), 0, @intCast(i + 1), 0).?;
            try std.testing.expectEqual(i & 1, seat & 1);
            try std.testing.expectEqual(n - i - 1, r.bots());
            enter(r, seat, 0);
        }
        try std.testing.expect(r.join(addr, net.nameOf("Extra"), 0, 100, 0) == null);
        try std.testing.expectEqual(n, r.humans());
        var in: net.Input = .{ .pos = r.ents[0].pos, .badminton = .{ .seq = 1, .serial = 0, .button = .drive }, .hit_count = 1 };
        in.hits[0] = .{ .id = 1, .target = 1, .amount = 100, .at = r.ents[1].pos, .head = false, .splash = false, .view = 0 };
        r.score[0] = shuttle.goal - 1;
        r.onInput(0, addr, in, 0.05);
        r.onInput(0, addr, in, 0.06);
        try std.testing.expectEqual(@as(f32, 100), r.ents[1].hp);
        try std.testing.expect(r.badminton.?.pending != null);
        for (0..240) |_| r.step(1);
        try std.testing.expect(r.phase == .results and r.score[0] == shuttle.goal);
    }
}

test "sword room: only allowed maps and plain rules" {
    try std.testing.expect(allowsSword(@backingInt(terrain.Map.alpine), 0));
    try std.testing.expect(!allowsSword(@backingInt(terrain.Map.airspace), 0));
    try std.testing.expect(!allowsSword(@backingInt(terrain.Map.alpine), team.bits(.tdm3)));
}

test "sword room: fills seats, plays a duel to three and starts again" {
    const r = try tdmRoom(755, .ffa);
    defer dropTestRoom(r);

    r.sword = .init(.duel, terrain.current, 5);

    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const other: Addr = .{ .port = 1001, .addr = 0x0100007f };
    const a = r.join(addr, net.nameOf("One"), 41, 1, 0).?;

    try std.testing.expectEqual(@as(u8, 1), r.bots());

    var guess: [2]shared.swordnet.Guess = .{ .{ .you = @intCast(a), .live = true }, .{ .live = true } };
    var brain: shared.swordbot.Brain = .init(.hard, 3);
    var tick: u32 = 0;
    var ended: ?u32 = null;
    var b: ?usize = null;

    while (tick < 60 * 240) : (tick += 1) {
        const now = @as(f64, @floatFromInt(tick)) / 60;

        if (tick == 60 * 5) {
            b = r.join(other, net.nameOf("Two"), 42, 2, now).?;
            guess[1].you = @intCast(b.?);

            try std.testing.expectEqual(@as(u8, 0), r.bots());
            try std.testing.expect(r.join(.{ .port = 1002, .addr = 0x0100007f }, net.nameOf("Three"), 43, 3, now) == null);
        }

        for (&guess, 0..) |*g, i| {
            const slot = if (i == 0) a else b orelse continue;

            g.tick +%= 1;
            g.mine[g.tick % shared.swordnet.history] = if (i == 0) brain.think(&r.sword.?.match, slot) else .{};

            var in: net.Input = .{ .seen = r.time(), .sword = g.keys(.long, 0), .hit_count = 1 };
            in.hits[0] = .{ .id = @intCast(tick + 1), .target = @intCast(1 - slot), .amount = 100, .at = .{}, .head = false, .splash = false, .view = 0 };
            r.onInput(slot, if (i == 0) addr else other, in, now);
        }

        r.step(now);

        if (r.phase == .results and ended == null) {
            ended = tick;

            try std.testing.expectEqual(@as(u32, 3), r.ents[a].kills);
        }

        if (ended != null and r.phase == .live) break;
    }

    try std.testing.expect(ended != null);
    try std.testing.expect(r.phase == .live and r.sword.?.match.fighters[a].wins == 0);

    for (0..5) |_| r.step(@as(f64, @floatFromInt(tick)) / 60);

    try std.testing.expect(r.sword.?.match.phase == .intro and r.sword.?.match.fighters[a].kit == .long);
}

test "sword room: eight seats in free for all and a snapshot that fits a packet" {
    const r = try tdmRoom(756, .ffa);
    defer dropTestRoom(r);

    r.sword = .init(.brawl, terrain.current, 5);

    const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
    const a = r.join(addr, net.nameOf("One"), 41, 1, 0).?;

    try std.testing.expectEqual(@as(u8, 7), r.bots());

    for (1..60 * 20) |tick| {
        const now = @as(f64, @floatFromInt(tick)) / 60;

        r.onInput(a, addr, .{ .seen = r.time(), .sword = .{ .last = @truncate(tick), .count = 1 } }, now);
        r.step(now);
    }

    const m = &r.sword.?.match;
    var kills: u32 = 0;

    for (&m.fighters) |*f| {
        try std.testing.expect(f.used);
        kills += f.kills;
    }

    try std.testing.expect(kills > 0);

    var w: net.Writer = .{};
    const s: net.Snapshot = .{ .sword = r.sword.?.update() };

    s.write(&w);

    try std.testing.expect(w.len + 8 * 40 < net.max_packet);
}

test "robots spawn out of sight, warn before they shoot and reach the crew" {
    const old_map = terrain.current;

    defer terrain.current = old_map;

    for ([_]terrain.Map{ .japan, .desert, .alpine }, 0..) |map, mi| {
        terrain.current = map;
        terrain.configure();
        world.reset(std.heap.page_allocator);
        world.build(std.heap.page_allocator);

        while (!nav.ready()) nav.prepare(world.pieces, bounds());

        prepareHubs();

        const r = try testRoom(760, 20);

        defer dropTestRoom(r);

        r.openSurvival();

        const addr: Addr = .{ .port = 1000, .addr = 0x0100007f };
        const h = r.join(addr, net.nameOf("Human"), 1, 1, 0).?;

        enter(r, h, 0);
        r.ents[h].pos = world.spawns[mi % world.spawns.len];

        var was: [net.max_slots]bool = @splat(false);
        var met: [net.max_slots]bool = @splat(false);
        var faced: [net.max_slots]f32 = @splat(0);
        var shots: [net.max_slots]u8 = @splat(0);
        var warned: [net.max_slots]f64 = @splat(-100);
        var spawned: u32 = 0;
        var open: u32 = 0;
        var close: u32 = 0;
        var blunt: u32 = 0;
        var fired: u32 = 0;
        var arrived: u32 = 0;
        var most: u32 = 0;
        var tick: u64 = 0;

        while (tick < 15 * 60 * net.tick_hz and survival_rules.levelAt(r.score[0]) < 11) : (tick += 1) {
            const now = @as(f64, @floatFromInt(tick)) / net.tick_hz;
            const me = &r.ents[h];

            me.seen_at = now;
            me.hp = max_hp;
            me.yaw += 0.6 / @as(f32, net.tick_hz);
            r.step(now);

            var living: u32 = 0;

            for (survival_rules.crew_slots..net.max_slots) |i| {
                const e = r.ents[i];
                const up = e.used and e.alive;

                if (up and !was[i]) {
                    const gap = e.pos.distance(me.pos);

                    spawned += 1;
                    met[i] = false;
                    faced[i] = 0;
                    shots[i] = e.shots;

                    if (gap < 24) close += 1;
                    if (robotSeen(me.eye(), e.pos)) open += 1;
                }

                was[i] = up;

                if (!up) continue;

                living += 1;

                if (r.survival.?.attackers.warning(i)) warned[i] = now;

                if (e.shots != shots[i]) {
                    fired += 1;
                    shots[i] = e.shots;

                    if (now - warned[i] > survival_rules.attack_s + 0.2) blunt += 1;
                }

                const seen = robotSeen(me.eye(), e.pos);

                if (!met[i] and (seen or e.pos.distance(me.pos) < 12)) {
                    met[i] = true;
                    arrived += 1;
                }

                if (seen) faced[i] += 1.0 / @as(f32, net.tick_hz);

                if (faced[i] > 2.5) r.damage(i, 1000, @intCast(h), false);
            }

            most = @max(most, living);
        }

        try std.testing.expect(survival_rules.levelAt(r.score[0]) >= 11);
        try std.testing.expect(most <= survival_rules.max_enemies);
        try std.testing.expectEqual(0, close);
        try std.testing.expect(open * 10 <= spawned);
        try std.testing.expectEqual(0, blunt);
        try std.testing.expect(fired > 5);
        try std.testing.expect(arrived * 2 > spawned);
    }
}

fn robotSeen(eye: Vec3, at: Vec3) bool {
    const to = at.add(.{ .y = 1.5 }).sub(eye);
    const d = @max(to.length(), 0.01);

    return d < 100 and movement.raycast(world.pieces, eye, to.scale(1 / d), d - 0.4) == null;
}
