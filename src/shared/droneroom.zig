const std = @import("std");
const math = @import("math.zig");
const geom = @import("geom.zig");
const net = @import("net.zig");
const drone = @import("drone.zig");
const dronebot = @import("dronebot.zig");
const weapons = @import("droneweapons.zig");
const terrain = @import("terrain.zig");
const world = @import("world.zig");
const movement = @import("movement.zig");
const team = @import("team.zig");
const strike = @import("dronestrike.zig");
const mission = @import("dronemission.zig");

const Vec3 = math.Vec3;
const Writer = net.Writer;
const Reader = net.Reader;

pub const slots = 10;
pub const drone_bit: u8 = net.drone_bit;
pub const rules_drone: u8 = 4;
pub const rules_tdm: u8 = 8;
pub const results_s: f32 = 12;
pub const respawn_s: f32 = 3;
pub const tdm_limit: u8 = 30;
pub const ffa_limit: u8 = 20;
pub const max_shots = 6;
pub const event_ring = 32;
pub const events_sent = 12;
pub const shot_slack: f32 = 4;
pub const server_hit_radius: f32 = 0.8;
pub const spawn_height: f32 = 4;
pub const max_speed: f32 = 45;
pub const human_timeout: f64 = 20;

pub const survival_lives: u8 = 3;
pub const wave_pause: f32 = 4;
pub const first_wave: f32 = 3;
pub const max_wave: u16 = 99;
pub const kamikaze_respawn: f32 = 1.5;
pub const strike_foe_respawn: f32 = 10;
pub const ground_fire: u8 = 254;
pub const nobody: u8 = 255;
pub const target_blast: f32 = 300;
pub const target_reach: f32 = 10;
pub const missile_ground: f32 = 1.5;

pub const Phase = enum(u8) { live, results, _ };
pub const EventKind = enum(u8) { shot, launch, blast, kill, flak, shell, wreck, detonate, _ };
pub const Mode = enum(u8) { free, deathmatch, ffa, survival, missions };
pub const Outcome = enum(u8) { none, won, lost, draw };
pub const Reason = enum(u8) { none, drone_lost, time_out, escaped };
pub const ShotKind = enum(u8) { blaster, missile, detonate };

pub fn modeFrom(v: u8) Mode {
    return if (v < 5) @enumFromInt(v) else .ffa;
}

pub fn createBits(mode: Mode, pick: u8, bots: u8) u8 {
    const low = @min(bots, 15);

    return drone_bit | switch (mode) {
        .ffa => low,
        .deathmatch => team.tdm_bit | low,
        .free => net.sniper_only_bit | 1 | ((pick & 3) << 2),
        .survival => net.sniper_only_bit | 2 | ((pick & 3) << 2),
        .missions => net.sniper_only_bit | 3 | ((pick & 3) << 2),
    };
}

pub fn modeOf(raw: u8) Mode {
    if (raw & net.sniper_only_bit != 0) {
        return switch (raw & 3) {
            1 => .free,
            2 => .survival,
            3 => .missions,
            else => .ffa,
        };
    }

    return if (team.fromBits(raw).active()) .deathmatch else .ffa;
}

pub fn pickOf(raw: u8) u8 {
    return if (raw & net.sniper_only_bit != 0) (raw >> 2) & 3 else 0;
}

pub fn joinByte(mode: Mode, pick: u8) u8 {
    return @intFromEnum(mode) | ((pick & 3) << 4);
}

pub fn joinMode(b: u8) Mode {
    return modeFrom(b & 0x0F);
}

pub fn joinPick(b: u8) u8 {
    return (b >> 4) & 3;
}

pub fn waveSize(wave: u16) u16 {
    return @min(1 + wave + wave / 3, 24);
}

pub fn waveSkill(wave: u16) f32 {
    return @min(0.85, 0.25 + 0.05 * @as(f32, @floatFromInt(wave)));
}

pub fn waveBoss(wave: u16, i: usize) bool {
    return wave % 5 == 0 and i == 0;
}

pub fn waveKind(wave: u16, i: usize) u8 {
    if (waveBoss(wave, i)) return drone.heavy;
    if (wave >= 6 and i % 9 == 8) return drone.warhead;
    if (wave >= 4 and i % 9 == 5) return drone.dart;
    if (wave >= 3 and i % 3 == 2) return drone.kamikaze;
    if (wave >= 4 and i % 5 == 3) return drone.heavy;
    if (wave >= 2 and i % 4 == 1) return drone.hunter;

    return drone.racer;
}

pub const PilotFlag = struct {
    pub const used: u8 = 1;
    pub const bot: u8 = 2;
    pub const destroyed: u8 = 4;
    pub const boosting: u8 = 8;
    pub const out: u8 = 16;
};

pub const InFlag = struct {
    pub const boost: u8 = 1;
    pub const crashed: u8 = 2;
};

pub fn isDrone(bots_byte: u8) bool {
    return bots_byte & drone_bit != 0;
}

fn qv(v: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * 100), -32767, 32767));
}

fn dv(v: i16) f32 {
    return @as(f32, @floatFromInt(v)) / 100;
}

fn qdir(v: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * 32767), -32767, 32767));
}

fn ddir(v: i16) f32 {
    return @as(f32, @floatFromInt(v)) / 32767;
}

fn qsmall(v: f32) i8 {
    return @intFromFloat(std.math.clamp(@round(v * 100), -127, 127));
}

fn dsmall(v: i8) f32 {
    return @as(f32, @floatFromInt(v)) / 100;
}

fn writeVel(w: *Writer, v: Vec3) void {
    w.i16v(qv(v.x));
    w.i16v(qv(v.y));
    w.i16v(qv(v.z));
}

fn readVel(r: *Reader) Vec3 {
    return .{ .x = dv(r.i16v()), .y = dv(r.i16v()), .z = dv(r.i16v()) };
}

pub const Shot = struct {
    seq: u16 = 0,
    kind: ShotKind = .blaster,
    from: Vec3 = .{},
    dir: Vec3 = .{ .z = -1 },

    pub fn write(s: Shot, w: *Writer) void {
        w.u16v(s.seq);
        w.u8v(@intFromEnum(s.kind));
        w.vec(s.from);
        w.i16v(qdir(s.dir.x));
        w.i16v(qdir(s.dir.y));
        w.i16v(qdir(s.dir.z));
    }

    pub fn read(r: *Reader) Shot {
        const seq = r.u16v();
        const raw = r.u8v();
        const from = r.vec();
        const dir: Vec3 = .{ .x = ddir(r.i16v()), .y = ddir(r.i16v()), .z = ddir(r.i16v()) };

        return .{ .seq = seq, .kind = if (raw <= 2) @enumFromInt(raw) else .blaster, .from = from, .dir = dir };
    }
};

pub const Input = struct {
    time: u32 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    tilt: f32 = 0,
    flags: u8 = 0,
    life: u8 = 0,
    kind: u8 = 0,
    shot_count: u8 = 0,
    shots: [max_shots]Shot = @splat(.{}),

    pub fn write(in: Input, w: *Writer) void {
        w.u32v(in.time);
        w.vec(in.pos);
        writeVel(w, in.vel);
        w.u16v(net.qyaw(in.yaw));
        w.i8v(net.qpitch(in.pitch));
        w.i8v(qsmall(in.roll));
        w.i8v(qsmall(in.tilt));
        w.u8v(in.flags);
        w.u8v(in.life);
        w.u8v(in.kind);
        w.u8v(in.shot_count);

        for (in.shots[0..@min(in.shot_count, max_shots)]) |s| s.write(w);
    }

    pub fn read(r: *Reader) Input {
        var in: Input = .{};

        in.time = r.u32v();
        in.pos = r.vec();
        in.vel = readVel(r);
        in.yaw = net.dyaw(r.u16v());
        in.pitch = net.dpitch(r.i8v());
        in.roll = dsmall(r.i8v());
        in.tilt = dsmall(r.i8v());
        in.flags = r.u8v();
        in.life = r.u8v();
        in.kind = r.u8v();
        in.shot_count = @min(r.u8v(), max_shots);

        for (in.shots[0..in.shot_count]) |*s| s.* = Shot.read(r);

        return in;
    }
};

pub const Pilot = struct {
    slot: u8 = 0,
    flags: u8 = 0,
    team: u8 = 0,
    kind: u8 = 0,
    life: u8 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    tilt: f32 = 0,
    health: u8 = 0,
    shield: u8 = 0,
    kills: u8 = 0,
    deaths: u8 = 0,
    points: u16 = 0,

    pub fn write(p: Pilot, w: *Writer) void {
        w.u8v(p.slot);
        w.u8v(p.flags);
        w.u8v(p.team);
        w.u8v(p.kind);
        w.u8v(p.life);
        w.vec(p.pos);
        writeVel(w, p.vel);
        w.u16v(net.qyaw(p.yaw));
        w.i8v(net.qpitch(p.pitch));
        w.i8v(qsmall(p.roll));
        w.i8v(qsmall(p.tilt));
        w.u8v(p.health);
        w.u8v(p.shield);
        w.u8v(p.kills);
        w.u8v(p.deaths);
        w.u16v(p.points);
    }

    pub fn read(r: *Reader) Pilot {
        var p: Pilot = .{};

        p.slot = r.u8v();
        p.flags = r.u8v();
        p.team = r.u8v();
        p.kind = r.u8v();
        p.life = r.u8v();
        p.pos = r.vec();
        p.vel = readVel(r);
        p.yaw = net.dyaw(r.u16v());
        p.pitch = net.dpitch(r.i8v());
        p.roll = dsmall(r.i8v());
        p.tilt = dsmall(r.i8v());
        p.health = r.u8v();
        p.shield = r.u8v();
        p.kills = r.u8v();
        p.deaths = r.u8v();
        p.points = r.u16v();

        return p;
    }
};

pub const Event = struct {
    id: u16 = 0,
    kind: EventKind = .shot,
    a: u8 = 0,
    b: u8 = 0,
    from: Vec3 = .{},
    to: Vec3 = .{},

    pub fn write(e: Event, w: *Writer) void {
        w.u16v(e.id);
        w.u8v(@backingInt(e.kind));
        w.u8v(e.a);
        w.u8v(e.b);
        w.vec(e.from);
        w.vec(e.to);
    }

    pub fn read(r: *Reader) Event {
        var e: Event = .{};

        e.id = r.u16v();
        e.kind = @fromBackingInt(r.u8v());
        e.a = r.u8v();
        e.b = r.u8v();
        e.from = r.vec();
        e.to = r.vec();

        return e;
    }
};

pub const Strike = struct {
    escaped: u8 = 0,
    score: u16 = 0,
    count: u8 = 0,
    targets: [strike.max_targets]strike.NetTarget = @splat(.{}),

    pub fn write(s: *const Strike, w: *Writer) void {
        w.u8v(s.escaped);
        w.u16v(s.score);
        w.u8v(s.count);

        for (s.targets[0..s.count]) |t| {
            w.u8v(t.kind);
            w.u8v(t.flags);
            w.u8v(t.hp);
            w.i16v(t.x);
            w.i16v(t.y);
            w.i16v(t.z);
            w.u8v(t.yaw);
            w.u8v(t.aim_yaw);
            w.i8v(t.aim_pitch);
        }
    }

    pub fn read(r: *Reader, s: *Strike) void {
        s.escaped = r.u8v();
        s.score = r.u16v();
        s.count = @min(r.u8v(), strike.max_targets);

        for (s.targets[0..s.count]) |*t| {
            t.kind = r.u8v();
            t.flags = r.u8v();
            t.hp = r.u8v();
            t.x = r.i16v();
            t.y = r.i16v();
            t.z = r.i16v();
            t.yaw = r.u8v();
            t.aim_yaw = r.u8v();
            t.aim_pitch = r.i8v();
        }
    }
};

pub const State = struct {
    time: u32 = 0,
    phase: Phase = .live,
    mode: Mode = .ffa,
    pick: u8 = 0,
    left_ds: u16 = 0,
    scores: [2]u8 = .{ 0, 0 },
    limit: u8 = 0,
    you: u8 = 0,
    ack: u16 = 0,
    wave: u8 = 0,
    foes: u8 = 0,
    lives: u8 = 0,
    downs: u8 = 0,
    outcome: Outcome = .none,
    reason: Reason = .none,
    count: u8 = 0,
    pilots: [slots]Pilot = @splat(.{}),
    event_count: u8 = 0,
    events: [events_sent]Event = @splat(.{}),
    named: bool = false,
    names: [slots][net.name_len]u8 = @splat(@splat(0)),
    has_strike: bool = false,
    strike: Strike = .{},

    pub fn write(s: *const State, w: *Writer) void {
        w.u32v(s.time);
        w.u8v(@backingInt(s.phase));
        w.u8v(@intFromEnum(s.mode));
        w.u8v(s.pick);
        w.u16v(s.left_ds);
        w.u8v(s.scores[0]);
        w.u8v(s.scores[1]);
        w.u8v(s.limit);
        w.u8v(s.you);
        w.u16v(s.ack);
        w.u8v(s.wave);
        w.u8v(s.foes);
        w.u8v(s.lives);
        w.u8v(s.downs);
        w.u8v(@intFromEnum(s.outcome));
        w.u8v(@intFromEnum(s.reason));
        w.u8v(s.count);

        for (s.pilots[0..s.count]) |p| p.write(w);

        w.u8v(s.event_count);

        for (s.events[0..s.event_count]) |e| e.write(w);

        w.u8v(@intFromBool(s.named) | (@as(u8, @intFromBool(s.has_strike)) << 1));

        if (s.named) {
            for (s.names) |n| w.name(n);
        }

        if (s.has_strike) s.strike.write(w);
    }

    pub fn read(r: *Reader, s: *State) void {
        s.time = r.u32v();
        s.phase = @fromBackingInt(r.u8v());
        s.mode = modeFrom(r.u8v());
        s.pick = r.u8v();
        s.left_ds = r.u16v();
        s.scores = .{ r.u8v(), r.u8v() };
        s.limit = r.u8v();
        s.you = r.u8v();
        s.ack = r.u16v();
        s.wave = r.u8v();
        s.foes = r.u8v();
        s.lives = r.u8v();
        s.downs = r.u8v();

        const outcome = r.u8v();
        const reason = r.u8v();

        s.outcome = if (outcome <= 3) @enumFromInt(outcome) else .none;
        s.reason = if (reason <= 3) @enumFromInt(reason) else .none;
        s.count = @min(r.u8v(), slots);

        for (s.pilots[0..s.count]) |*p| p.* = Pilot.read(r);

        s.event_count = @min(r.u8v(), events_sent);

        for (s.events[0..s.event_count]) |*e| e.* = Event.read(r);

        const extra = r.u8v();

        s.named = extra & 1 != 0;
        s.has_strike = extra & 2 != 0;

        if (s.named) {
            for (&s.names) |*n| n.* = r.name();
        }

        if (s.has_strike) Strike.read(r, &s.strike);
    }
};

pub const Seat = struct {
    used: bool = false,
    human: bool = false,
    team: u8 = 0,
    kind: u8 = 0,
    life: u8 = 0,
    state: drone.State = .{},
    bot: dronebot.Bot = .{},
    gun: weapons.Gun = .{},
    kills: u8 = 0,
    deaths: u8 = 0,
    points: u16 = 0,
    down_for: f32 = 0,
    target: ?u8 = null,
    goal: Vec3 = .{},
    last_seq: u16 = 0,
    name: [net.name_len]u8 = @splat(0),
    lives: u8 = 0,
    out: bool = false,
    back: bool = true,
    sacrificed: bool = false,
    armor: f32 = 1,
    wave_bot: bool = false,
};

pub const Match = struct {
    seats: [slots]Seat = @splat(.{}),
    mode: Mode = .ffa,
    pick: u8 = 0,
    limit: u8 = tdm_limit,
    wanted_bots: u8 = slots,
    phase: Phase = .live,
    seconds: f32 = 300,
    left: f32 = 300,
    results_left: f32 = 0,
    scores: [2]u8 = .{ 0, 0 },
    events: [event_ring]Event = @splat(.{}),
    event_next: u16 = 1,
    missiles: [16]weapons.Missile = @splat(.{}),
    tick: u32 = 0,
    prng: std.Random.DefaultPrng = std.Random.DefaultPrng.init(1),
    side_of: [64]u8 = @splat(0),
    wave: u16 = 0,
    held: bool = false,
    wave_left: u16 = 0,
    wave_queue: u16 = 0,
    wave_spawned: u16 = 0,
    between: f32 = 0,
    downs: u8 = 0,
    outcome: Outcome = .none,
    reason: Reason = .none,
    field: strike.Field = .{},
    flyers: [slots]strike.Flyer = @splat(.{}),

    pub fn init(mode: Mode, pick: u8, bots: u8, minutes: u8, seed: u64) Match {
        var m: Match = .{ .mode = mode, .pick = pick & 3, .limit = if (mode == .deathmatch) tdm_limit else ffa_limit, .wanted_bots = bots, .seconds = @as(f32, @floatFromInt(@max(minutes, 1))) * 60, .prng = std.Random.DefaultPrng.init(seed) };

        m.left = m.seconds;
        m.splitSides();
        m.begin();

        return m;
    }

    pub fn tdm(m: *const Match) bool {
        return m.mode == .deathmatch;
    }

    pub fn coop(m: *const Match) bool {
        return m.mode == .survival or m.mode == .missions;
    }

    fn combat(m: *const Match) bool {
        return m.mode == .ffa or m.mode == .deathmatch;
    }

    fn timed(m: *const Match) bool {
        return m.combat() or m.mode == .missions;
    }

    pub fn job(m: *const Match) mission.Mission {
        return mission.get(terrain.current, m.pick);
    }

    fn rand(m: *Match) f32 {
        return m.prng.random().float(f32);
    }

    fn splitSides(m: *Match) void {
        const spawns = world.spawns;
        const n = @min(spawns.len, m.side_of.len);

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

        for (0..n) |i| m.side_of[i] = if (spawns[i].sub(mid).dot(axis) > 0) 1 else 0;
    }

    pub fn enemy(m: *const Match, a: usize, b: usize) bool {
        return a != b and m.seats[a].team != m.seats[b].team;
    }

    pub fn alive(m: *const Match, i: usize) bool {
        return m.seats[i].used and !m.seats[i].state.destroyed;
    }

    fn humans(m: *const Match) usize {
        var n: usize = 0;

        for (m.seats) |s| {
            if (s.used and s.human) n += 1;
        }

        return n;
    }

    fn teamFor(m: *const Match, slot: usize) u8 {
        if (m.mode == .ffa) return @intCast(slot);

        if (!m.tdm()) return if (m.seats[slot].human) 0 else 1;

        var count = [2]u8{ 0, 0 };

        for (m.seats, 0..) |s, i| {
            if (s.used and i != slot) count[s.team] += 1;
        }

        return if (count[1] < count[0]) 1 else 0;
    }

    fn spot(m: *Match, i: usize) struct { pos: Vec3, yaw: f32 } {
        const spawns = world.spawns;
        const n = @min(spawns.len, m.side_of.len);

        if (n == 0) return .{ .pos = .{ .y = 10 }, .yaw = 0 };

        var best: usize = 0;
        var best_score: f32 = -1;
        const focus = m.mode == .missions and m.field.count > 0;

        for (0..n) |k| {
            if (m.tdm() and m.side_of[k] != m.seats[i].team) continue;

            var near: f32 = 200;

            for (0..slots) |e| {
                if (!m.enemy(i, e) or !m.alive(e)) continue;

                near = @min(near, m.seats[e].state.pos.sub(spawns[k]).flatLength());
            }

            if (focus and m.seats[i].team == 0) near = 200 - @abs(spawns[k].sub(m.field.focus).flatLength() - 85);

            const score = near + m.rand() * 12;

            if (score <= best_score) continue;

            best_score = score;
            best = k;
        }

        const at = spawns[best];
        const turn = @as(f32, @floatFromInt(i)) * 2.4;
        const pos: Vec3 = .{ .x = at.x + @cos(turn) * 2, .y = @max(at.y, terrain.height(at.x, at.z)) + spawn_height + @as(f32, @floatFromInt(i % 3)), .z = at.z + @sin(turn) * 2 };
        var yaw = if (world.spawn_yaws.len > best) world.spawn_yaws[best] else 0;

        if (focus and m.seats[i].team == 0) {
            const to = m.field.focus.sub(pos);

            yaw = std.math.atan2(to.x, to.z);
        }

        return .{ .pos = pos, .yaw = yaw };
    }

    fn place(m: *Match, i: usize) void {
        const s = &m.seats[i];
        const p = m.spot(i);

        drone.reset(&s.state, p.pos, p.yaw);
        drone.equip(&s.state, s.kind);
        s.down_for = 0;
        s.target = null;
        s.goal = p.pos;
        s.gun = weapons.Gun.of(s.kind);
        s.sacrificed = false;
        s.life +%= 1;
    }

    fn freeSeat(m: *const Match) ?usize {
        for (m.seats, 0..) |s, i| {
            if (!s.used) return i;
        }

        return null;
    }

    fn addBot(m: *Match, team_id: u8, kind: u8, skill: f32) ?usize {
        const k = m.freeSeat() orelse return null;

        m.seats[k] = .{ .used = true, .kind = kind, .bot = dronebot.Bot.init(skill, k), .name = net.nameOf(net.callsigns[k % net.callsigns.len]), .team = team_id };
        m.place(k);

        return k;
    }

    fn begin(m: *Match) void {
        m.phase = .live;
        m.scores = .{ 0, 0 };
        m.missiles = @splat(.{});
        m.wave = 0;
        m.wave_left = 0;
        m.wave_queue = 0;
        m.wave_spawned = 0;
        m.between = 0;
        m.downs = 0;
        m.outcome = .none;
        m.reason = .none;
        m.left = m.seconds;
        m.field = .{};

        for (&m.seats) |*s| {
            if (s.used and !s.human and !m.combat()) s.* = .{};
        }

        for (&m.seats, 0..) |*s, i| {
            if (!s.used) continue;

            s.kills = 0;
            s.deaths = 0;
            s.points = 0;
            s.out = false;
            s.lives = if (m.mode == .survival) survival_lives else if (m.mode == .missions) mission.lives else 0;
            s.team = m.teamFor(i);
        }

        switch (m.mode) {
            .survival => m.between = first_wave,
            .missions => {
                const job_now = m.job();

                strike.setup(std.heap.page_allocator, &m.field, mission.order(terrain.current, m.pick));
                m.left = job_now.seconds;

                m.held = job_now.late > 0 and job_now.foes > 1;

                for (0..job_now.foes) |k| {
                    if (k == 0 or !m.held) _ = m.addBot(1, mission.foeKind(k), job_now.skill);
                }
            },
            .free => m.left = 0,
            else => m.fill(),
        }

        for (&m.seats, 0..) |*s, i| {
            if (s.used and s.human) m.place(i);
        }
    }

    pub fn addHuman(m: *Match, name: [net.name_len]u8) ?usize {
        var slot: ?usize = m.freeSeat();

        if (slot == null) {
            for (m.seats, 0..) |s, i| {
                if (s.used and !s.human) {
                    slot = i;

                    break;
                }
            }
        }

        const i = slot orelse return null;
        const was = m.seats[i];

        if (was.used and !was.human and m.mode == .survival and was.wave_bot and !was.state.destroyed) m.wave_queue += 1;

        m.seats[i] = .{ .used = true, .human = true, .name = name, .kind = drone.racer };
        m.seats[i].team = m.teamFor(i);
        m.seats[i].lives = if (m.mode == .survival) survival_lives else if (m.mode == .missions) mission.lives else 0;
        m.place(i);

        if (m.combat()) m.fill();

        return i;
    }

    pub fn remove(m: *Match, i: usize) void {
        m.seats[i] = .{};

        if (m.combat()) m.fill();
    }

    pub fn fill(m: *Match) void {
        if (!m.combat()) return;

        const want = @min(@as(usize, slots), m.humans() + m.wanted_bots);
        var have: usize = 0;

        for (m.seats) |s| {
            if (s.used) have += 1;
        }

        var i: usize = slots;

        while (have > want and i > 0) {
            i -= 1;

            if (m.seats[i].used and !m.seats[i].human) {
                m.seats[i] = .{};
                have -= 1;
            }
        }

        for (0..slots) |k| {
            if (have >= want) break;
            if (m.seats[k].used) continue;

            const skill = 0.45 + m.rand() * 0.3;

            m.seats[k] = .{ .used = true, .kind = drone.botClass(k), .bot = dronebot.Bot.init(skill, k), .name = net.nameOf(net.callsigns[k % net.callsigns.len]) };
            m.seats[k].team = m.teamFor(k);
            m.place(k);
            have += 1;
        }
    }

    fn emit(m: *Match, e: Event) void {
        var out = e;

        out.id = m.event_next;
        m.event_next +%= 1;

        if (m.event_next == 0) m.event_next = 1;

        m.events[out.id % event_ring] = out;
    }

    fn killed(m: *Match, victim: usize, killer: u8) void {
        const s = &m.seats[victim];

        s.deaths +|= 1;
        s.down_for = 0;

        if (killer < slots and killer != victim and m.enemy(killer, victim)) {
            m.seats[killer].kills +|= 1;

            if (m.tdm()) m.scores[m.seats[killer].team] +|= 1;
        }

        m.emit(.{ .kind = .kill, .a = killer, .b = @intCast(victim), .from = s.state.pos, .to = s.state.pos });

        if (s.human and m.coop() and !s.sacrificed) {
            s.lives -|= 1;
            m.downs +|= 1;

            if (s.lives == 0) s.out = true;
        }

        if (!s.human) {
            s.back = switch (m.mode) {
                .survival => false,
                else => true,
            };

            if (m.mode == .survival and s.team == 1) m.wave_left -|= 1;
        }
    }

    fn damage(m: *Match, victim: usize, attacker: u8, amount: f32) void {
        const s = &m.seats[victim];

        if (!m.alive(victim)) return;

        const bot_hit = attacker < slots and !m.seats[attacker].human;
        const bot_mult = if (m.mode == .missions) weapons.strike_bot_scale else weapons.bot_scale;
        const scaled = (if (bot_hit or attacker == ground_fire) amount * (if (attacker == ground_fire) @as(f32, 1) else bot_mult) else amount) * s.armor;

        if (drone.damage(&s.state, scaled)) m.killed(victim, attacker);
    }

    fn credit(m: *Match, by: usize, before: u32) void {
        if (by >= slots) return;

        const gained = m.field.score -| before;

        m.seats[by].points +|= @intCast(@min(gained, 65535));
    }

    fn hitGround(m: *Match, i: usize, at: usize, amount: f32) void {
        const before = m.field.score;

        _ = m.field.damage(at, amount, @intCast(i));
        m.credit(i, before);
    }

    fn shoot(m: *Match, i: usize, from: Vec3, dir: Vec3, radius: f32) void {
        const range = drone.class(m.seats[i].kind).reach;
        var t = weapons.wall(from, dir, range);
        var who: ?usize = null;
        var ground: ?usize = null;

        for (0..slots) |k| {
            if (!m.enemy(i, k) or !m.alive(k)) continue;

            const hit = geom.raySphere(from, dir, t, m.seats[k].state.pos, radius) orelse continue;

            t = hit;
            who = k;
        }

        if (m.mode == .missions and m.seats[i].team == 0) {
            if (m.field.ray(from, dir, t)) |h| {
                t = h.t;
                who = null;
                ground = h.i;
            }
        }

        const end = from.add(dir.scale(t));
        const amount = weapons.blaster_damage * drone.class(m.seats[i].kind).damage;

        m.emit(.{ .kind = .shot, .a = @intCast(i), .b = if (who) |k| @intCast(k) else nobody, .from = from, .to = end });

        if (who) |k| m.damage(k, @intCast(i), amount);
        if (ground) |g| m.hitGround(i, g, amount);
    }

    fn launch(m: *Match, i: usize, from: Vec3, dir: Vec3) void {
        var target: ?u8 = null;
        var best: f32 = weapons.missile_lock;

        for (0..slots) |k| {
            if (!m.enemy(i, k) or !m.alive(k)) continue;

            const to = m.seats[k].state.pos.sub(from);
            const d = to.length();

            if (d > 90 or d < 1e-3) continue;

            const off = std.math.acos(std.math.clamp(dir.dot(to.scale(1 / d)), -1, 1));

            if (off >= best) continue;

            best = off;
            target = @intCast(k);
        }

        for (&m.missiles) |*ms| {
            if (ms.active) continue;

            ms.* = .{ .active = true, .pos = from.add(dir.scale(0.6)), .vel = dir.scale(weapons.missile_speed), .owner = @intCast(i), .target = target, .life = weapons.missile_life };
            m.emit(.{ .kind = .launch, .a = @intCast(i), .from = from, .to = from.add(dir) });

            return;
        }
    }

    fn blow(m: *Match, ms: *weapons.Missile, at: Vec3, direct: ?usize) void {
        ms.active = false;
        m.emit(.{ .kind = .blast, .a = ms.owner, .from = at, .to = at });

        if (direct) |k| m.damage(k, ms.owner, weapons.missile_damage);

        for (0..slots) |k| {
            if (direct != null and direct.? == k) continue;
            if (!m.enemy(ms.owner, k) or !m.alive(k)) continue;

            const d = m.seats[k].state.pos.sub(at).length();

            if (d >= weapons.missile_splash) continue;

            m.damage(k, ms.owner, weapons.missile_damage * (1 - 0.6 * d / weapons.missile_splash));
        }

        if (m.mode == .missions and m.seats[ms.owner].team == 0) {
            const before = m.field.score;

            m.field.splash(at, weapons.missile_splash + 1, weapons.missile_damage * missile_ground, ms.owner);
            m.credit(ms.owner, before);
        }
    }

    pub fn detonate(m: *Match, i: usize) void {
        const s = &m.seats[i];

        if (!m.alive(i)) return;

        const at = s.state.pos;

        m.emit(.{ .kind = .detonate, .a = @intCast(i), .from = at, .to = at });

        for (0..slots) |k| {
            if (!m.enemy(i, k) or !m.alive(k)) continue;

            const amount = weapons.blastAt(s.kind, m.seats[k].state.pos.sub(at).length());

            if (amount > 0) m.damage(k, @intCast(i), amount);
        }

        if (m.mode == .missions and s.team == 0) {
            const before = m.field.score;

            m.field.splash(at, target_reach, target_blast * weapons.blastScale(s.kind), @intCast(i));
            m.credit(i, before);
        }

        s.sacrificed = true;
        s.state.destroyed = true;
        s.state.health = 0;
        m.killed(i, @intCast(i));
    }

    fn flyMissiles(m: *Match, dt: f32) void {
        for (&m.missiles) |*ms| {
            if (!ms.active) continue;

            ms.life -= dt;

            if (ms.life <= 0) {
                m.blow(ms, ms.pos, null);

                continue;
            }

            if (ms.target) |t| {
                if (m.alive(t)) weapons.steer(ms, m.seats[t].state.pos, dt) else ms.target = null;
            }

            const delta = ms.vel.scale(dt);
            const len = delta.length();
            const dir = delta.scale(1 / @max(len, 1e-4));
            var t = weapons.wall(ms.pos, dir, len);
            var who: ?usize = null;

            for (0..slots) |k| {
                if (!m.enemy(ms.owner, k) or !m.alive(k)) continue;

                const hit = geom.raySphere(ms.pos, dir, t, m.seats[k].state.pos, weapons.hit_radius + 0.3) orelse continue;

                t = hit;
                who = k;
            }

            if (m.mode == .missions and m.seats[ms.owner].team == 0) {
                if (m.field.ray(ms.pos, dir, t)) |h| {
                    t = h.t;
                    who = null;
                }
            }

            if (who != null or t < len) {
                m.blow(ms, ms.pos.add(dir.scale(t)), who);

                continue;
            }

            ms.pos = ms.pos.add(delta);
        }
    }

    fn nearestEnemy(m: *const Match, i: usize) ?u8 {
        const from = m.seats[i].state.pos;
        var best: ?u8 = null;
        var near: f32 = std.math.inf(f32);

        for (0..slots) |k| {
            if (!m.enemy(i, k) or !m.alive(k)) continue;

            const d = m.seats[k].state.pos.sub(from).length();

            if (d >= near) continue;

            near = d;
            best = @intCast(k);
        }

        return best;
    }

    fn botStep(m: *Match, i: usize, dt: f32) void {
        const f = &m.seats[i];
        const s = &f.state;

        if ((m.tick + @as(u32, @intCast(i))) % 15 == 0 or (f.target != null and !m.alive(f.target.?))) f.target = m.nearestEnemy(i);

        if (f.gun.secondary == .detonate) {
            if (f.target) |t| {
                const out = dronebot.ram(&f.bot, s, m.seats[t].state.pos, m.tick);

                drone.step(s, out.input, dt);

                if (s.destroyed) return m.killed(i, @intCast(i));

                if (out.fire) m.detonate(i);

                return;
            }
        }

        const fighting = f.target != null;

        if (!fighting and f.goal.sub(s.pos).flatLength() < 6 and world.spawns.len > 0) {
            const k = @as(usize, @intFromFloat(m.rand() * @as(f32, @floatFromInt(world.spawns.len)))) % world.spawns.len;

            f.goal = world.spawns[k].add(.{ .y = 8 + m.rand() * 10 });

            if (m.mode == .missions and m.field.count > 0 and m.rand() < 0.6) f.goal = m.field.focus.add(.{ .x = (m.rand() - 0.5) * 40, .y = 12 + m.rand() * 10, .z = (m.rand() - 0.5) * 40 });
        }

        const goal = if (f.target) |t| m.seats[t].state.pos else f.goal;
        const out = dronebot.think(&f.bot, s, goal, fighting, m.tick, dt);

        drone.step(s, out.input, dt);

        if (s.destroyed) return m.killed(i, @intCast(i));

        f.gun.cool(dt, out.fire);

        const t = f.target orelse return;
        const to = m.seats[t].state.pos.sub(s.pos);
        const d = to.length();

        if (d < 1e-3) return;

        const toward = to.scale(1 / d);

        if (out.fire and f.gun.trigger()) {
            const err = 0.012 + (1 - f.bot.skill) * 0.05;
            const dir = toward.add(.{ .x = (m.rand() - 0.5) * 2 * err, .y = (m.rand() - 0.5) * 2 * err, .z = (m.rand() - 0.5) * 2 * err }).normalize();

            m.shoot(i, s.pos.add(dir.scale(0.45)), dir, weapons.hit_radius);
        }

        if (d > 10 and d < 45 and f.bot.clear_shot and s.aim().dot(toward) > 0.9 and m.rand() < 0.006 and f.gun.launch()) m.launch(i, s.pos, toward);
    }

    pub fn input(m: *Match, i: usize, in: Input) void {
        const f = &m.seats[i];

        if (!f.used or !f.human) return;

        const kind = in.kind % drone.class_count;

        if (kind != f.kind) {
            const share = drone.life(&f.state);

            f.kind = kind;
            f.gun = weapons.Gun.of(kind);
            drone.equip(&f.state, kind);
            f.state.health = f.state.hull_max * share;
            f.state.shield = 0;
        }

        for (in.shots[0..in.shot_count]) |shot| {
            if (!net.newer(shot.seq, f.last_seq)) continue;

            f.last_seq = shot.seq;

            if (!m.alive(i) or m.phase != .live or in.life != f.life) continue;
            if (shot.from.sub(f.state.pos).length() > shot_slack) continue;

            const len = shot.dir.length();

            if (len < 0.5) continue;

            const dir = shot.dir.scale(1 / len);

            switch (shot.kind) {
                .detonate => if (f.gun.secondary == .detonate) m.detonate(i),
                .missile => if (f.gun.secondary == .missile and f.gun.launch()) m.launch(i, shot.from, dir),
                .blaster => if (f.gun.secondary == .missile and f.gun.wait <= 0.03) {
                    f.gun.wait = f.gun.gap * 0.8;
                    m.shoot(i, shot.from, dir, server_hit_radius);
                },
            }
        }

        if (in.life != f.life or f.state.destroyed) return;

        if (in.flags & InFlag.crashed != 0) {
            f.state.destroyed = true;
            f.state.health = 0;
            m.killed(i, @intCast(i));

            return;
        }

        const s = &f.state;

        if (!inside(in.pos)) return;

        s.prev = s.pos;
        s.pos = in.pos;
        s.vel = if (in.vel.length() > max_speed) in.vel.normalize().scale(max_speed) else in.vel;
        s.yaw = in.yaw;
        s.pitch = in.pitch;
        s.roll = in.roll;
        s.tilt = in.tilt;
        s.boosting = in.flags & InFlag.boost != 0;
    }

    fn mayRespawn(m: *const Match, i: usize) bool {
        const s = &m.seats[i];

        if (s.human) return !m.coop() or s.lives > 0;

        return s.back;
    }

    fn joinLate(m: *Match) void {
        const job_now = m.job();

        if (job_now.seconds - m.left < job_now.late) return;

        m.held = false;

        for (1..job_now.foes) |k| _ = m.addBot(1, mission.foeKind(k), job_now.skill);
    }

    fn nextWave(m: *Match) void {
        m.wave = @min(m.wave + 1, max_wave);
        m.wave_left = waveSize(m.wave);
        m.wave_queue = m.wave_left;
        m.wave_spawned = 0;
        m.between = 0;
    }

    fn spawnWave(m: *Match) void {
        while (m.wave_queue > 0) {
            const k = m.freeSeat() orelse return;
            const n = m.wave_spawned;
            const boss = waveBoss(m.wave, n);

            m.seats[k] = .{ .used = true, .kind = waveKind(m.wave, n), .bot = dronebot.Bot.init(if (boss) 0.9 else waveSkill(m.wave), k), .name = net.nameOf(net.callsigns[k % net.callsigns.len]), .team = 1, .back = false, .wave_bot = true, .armor = if (boss) 0.5 else 1 };
            m.place(k);
            m.wave_queue -= 1;
            m.wave_spawned += 1;
        }
    }

    fn waveCleared(m: *Match) void {
        m.between = wave_pause;

        for (&m.seats, 0..) |*s, i| {
            if (!s.used or !s.human) continue;

            if (s.out) {
                s.out = false;
                s.lives = 1;
                m.place(i);

                continue;
            }

            if (!s.state.destroyed) s.state.health = @min(s.state.hull_max, s.state.health + s.state.hull_max * 0.5);
        }
    }

    fn flyerList(m: *Match) []const strike.Flyer {
        for (&m.flyers, m.seats) |*fl, s| fl.* = .{ .pos = s.state.pos, .vel = s.state.vel, .alive = s.used and !s.state.destroyed, .hostile = s.used and s.team == 0 };

        return &m.flyers;
    }

    fn groundStep(m: *Match, dt: f32) void {
        m.field.step(dt, m.flyerList());

        for (m.field.drain()) |e| {
            switch (e.kind) {
                .tracer => m.emit(.{ .kind = .flak, .a = e.target, .b = nobody, .from = e.from, .to = e.to }),
                .shell => m.emit(.{ .kind = .shell, .a = e.target, .from = e.from, .to = e.to }),
                .hit => if (e.victim < slots) m.damage(e.victim, ground_fire, e.damage),
                .blast => {
                    m.emit(.{ .kind = .blast, .a = nobody, .b = e.target, .from = e.from, .to = e.from.add(.{ .y = e.radius }) });

                    for (0..slots) |k| {
                        if (!m.alive(k) or m.seats[k].team != 0) continue;

                        const d = m.seats[k].state.pos.sub(e.from).length();

                        if (d < e.radius) m.damage(k, ground_fire, e.damage * (1 - 0.6 * d / e.radius));
                    }
                },
                .wreck => m.emit(.{ .kind = .wreck, .a = e.by, .b = e.target, .from = e.from, .to = e.from }),
                else => {},
            }
        }
    }

    fn humansOut(m: *const Match) bool {
        var any = false;

        for (m.seats) |s| {
            if (!s.used or !s.human) continue;

            any = true;

            if (!s.out or s.down_for < 1.5) return false;
        }

        return any;
    }

    fn over(m: *Match) bool {
        switch (m.mode) {
            .free => return false,
            .survival => {
                if (!m.humansOut()) return false;

                m.outcome = .lost;
                m.reason = .drone_lost;

                return true;
            },
            .missions => {
                const job_now = m.job();

                if (mission.won(&m.field, job_now)) {
                    m.outcome = .won;
                } else if (m.humansOut()) {
                    m.outcome = .lost;
                    m.reason = .drone_lost;
                } else if (mission.lostConvoy(&m.field, job_now)) {
                    m.outcome = .lost;
                    m.reason = .escaped;
                } else if (m.left <= 0) {
                    m.outcome = .lost;
                    m.reason = .time_out;
                } else return false;

                return true;
            },
            else => {
                if (m.left <= 0) return true;

                if (m.tdm()) return m.scores[0] >= m.limit or m.scores[1] >= m.limit;

                for (m.seats) |s| {
                    if (s.used and s.kills >= m.limit) return true;
                }

                return false;
            },
        }
    }

    pub fn step(m: *Match, dt: f32) void {
        m.tick +%= 1;

        if (m.phase == .results) {
            m.results_left -= dt;

            if (m.results_left <= 0) m.begin();

            return;
        }

        if (m.timed()) m.left = @max(0, m.left - dt);

        if (m.mode == .missions and m.phase == .live and m.held) m.joinLate();

        if (m.mode == .survival) {
            if (m.between > 0) {
                m.between -= dt;

                if (m.between <= 0) m.nextWave();
            } else {
                m.spawnWave();
            }
        }

        for (&m.seats, 0..) |*f, i| {
            if (!f.used) continue;

            const s = &f.state;

            if (s.destroyed) {
                f.down_for += dt;

                if (!f.human) drone.step(s, .{}, dt);

                const wait = if (f.sacrificed) kamikaze_respawn else if (!f.human and m.mode == .missions) strike_foe_respawn else respawn_s;

                if (f.down_for >= wait and m.mayRespawn(i)) {
                    m.place(i);
                } else if (!f.human and !f.back and f.down_for > 1.5) {
                    f.* = .{};
                }

                continue;
            }

            f.gun.cool(dt, false);

            if (f.human) {
                s.calm += dt;

                if (s.calm >= drone.shield_delay) s.shield = @min(s.shield_max, s.shield + drone.shield_regen * dt);
            } else {
                m.botStep(i, dt);
            }
        }

        m.flyMissiles(dt);

        if (m.mode == .missions) m.groundStep(dt);

        if (m.mode == .survival and m.between <= 0 and m.wave > 0 and m.wave_left == 0) m.waveCleared();

        if (m.over()) {
            m.phase = .results;
            m.results_left = results_s;
        }
    }

    pub fn state(m: *const Match, you: usize, time: u32, named: bool) State {
        const shown = if (m.phase == .results) m.results_left else if (m.mode == .survival) m.between else m.left;
        var s: State = .{ .time = time, .phase = m.phase, .mode = m.mode, .pick = m.pick, .left_ds = @intFromFloat(@min(65535, @max(0, shown * 10))), .scores = m.scores, .limit = m.limit, .you = @intCast(you), .ack = m.seats[you].last_seq, .named = named, .wave = @intCast(@min(m.wave, 255)), .foes = @intCast(@min(m.wave_left, 255)), .lives = m.seats[you].lives, .downs = m.downs, .outcome = m.outcome, .reason = m.reason };

        for (m.seats, 0..) |f, i| {
            if (!f.used) continue;

            const st = f.state;
            var flags: u8 = PilotFlag.used;

            if (!f.human) flags |= PilotFlag.bot;
            if (st.destroyed) flags |= PilotFlag.destroyed;
            if (st.boosting) flags |= PilotFlag.boosting;
            if (f.out) flags |= PilotFlag.out;

            s.pilots[s.count] = .{ .slot = @intCast(i), .flags = flags, .team = f.team, .kind = f.kind, .life = f.life, .pos = st.pos, .vel = st.vel, .yaw = st.yaw, .pitch = st.pitch, .roll = st.roll, .tilt = st.tilt, .health = @intFromFloat(@ceil(std.math.clamp(st.health, 0, 255))), .shield = @intFromFloat(@ceil(std.math.clamp(st.shield, 0, 255))), .kills = f.kills, .deaths = f.deaths, .points = f.points };
            s.count += 1;
        }

        const newest = m.event_next -% 1;
        var id = newest;

        while (s.event_count < events_sent and id != 0) : (id -%= 1) {
            const e = m.events[id % event_ring];

            if (e.id != id) break;

            s.events[s.event_count] = e;
            s.event_count += 1;

            if (newest -% id >= event_ring - 1) break;
        }

        if (named) {
            for (m.seats, 0..) |f, i| s.names[i] = f.name;
        } else if (m.mode == .missions) {
            s.has_strike = true;
            s.strike.escaped = @intCast(@min(m.field.escaped, 255));
            s.strike.score = @intCast(@min(m.field.score, 65535));
            s.strike.count = @intCast(m.field.count);

            for (m.field.targets[0..m.field.count], 0..) |*t, k| s.strike.targets[k] = strike.pack(t);
        }

        return s;
    }
};

pub fn inside(p: Vec3) bool {
    const edge = terrain.half + 2;

    return @abs(p.x) <= edge and @abs(p.z) <= edge and p.y > -20 and p.y < 200 and std.math.isFinite(p.x) and std.math.isFinite(p.y) and std.math.isFinite(p.z);
}

test {
    _ = strike;
    _ = mission;
    _ = weapons;
}

test "drone input round trips with shots" {
    var in: Input = .{ .time = 9, .pos = .{ .x = 3, .y = 12, .z = -4 }, .vel = .{ .x = 1.5 }, .yaw = 1, .pitch = 0.3, .flags = InFlag.boost, .life = 2, .kind = 1, .shot_count = 2 };

    in.shots[0] = .{ .seq = 5, .from = .{ .x = 1 }, .dir = .{ .z = -1 } };
    in.shots[1] = .{ .seq = 6, .kind = .detonate, .from = .{ .y = 2 }, .dir = .{ .x = 1 } };

    var w: Writer = .{};

    w.start(.{ .kind = .input, .code = 1, .token = 1 });
    in.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Input.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(@as(u8, 2), out.shot_count);
    try std.testing.expectEqual(ShotKind.detonate, out.shots[1].kind);
    try std.testing.expectApproxEqAbs(@as(f32, 1), out.shots[1].dir.x, 1e-3);
    try std.testing.expectApproxEqAbs(@as(f32, 12), out.pos.y, 1e-3);
}

test "a full drone state fits one packet with names or with a full strike field" {
    for ([_]bool{ true, false }) |named| {
        var s: State = .{ .count = slots, .event_count = events_sent, .named = named, .has_strike = !named, .mode = .missions };

        s.strike.count = strike.max_targets;

        var w: Writer = .{};

        w.start(.{ .kind = .snapshot, .code = 1, .token = 1 });
        s.write(&w);

        try std.testing.expect(w.len <= net.max_packet);

        var r: Reader = .{ .data = w.bytes() };

        _ = r.header().?;

        var out: State = .{};

        State.read(&r, &out);

        try std.testing.expect(r.ok);
        try std.testing.expectEqual(@as(u8, slots), out.count);
        try std.testing.expectEqual(!named, out.has_strike);
        try std.testing.expectEqual(Mode.missions, out.mode);
    }
}

test "room bits carry every drone mode and the mission through the gate" {
    for (std.enums.values(Mode)) |mode| {
        for (0..4) |pick| {
            const raw = createBits(mode, @intCast(pick), 6);
            const gate = net.roomBots(raw) | (if (net.roomSniperOnly(raw)) net.sniper_only_bit else 0) | team.bits(net.roomMode(raw)) | drone_bit;

            try std.testing.expect(isDrone(gate));
            try std.testing.expectEqual(mode, modeOf(gate));

            if (mode == .survival or mode == .missions or mode == .free) try std.testing.expectEqual(@as(u8, @intCast(pick)), pickOf(gate));

            try std.testing.expectEqual(mode, joinMode(joinByte(mode, @intCast(pick))));
        }
    }
}

const test_spawns = [_]Vec3{
    .{ .x = -60, .z = -40 }, .{ .x = -50, .z = 30 }, .{ .x = -20, .z = -60 }, .{ .x = 0, .z = 50 },
    .{ .x = 20, .z = -30 },  .{ .x = 40, .z = 40 },  .{ .x = 60, .z = -50 },  .{ .x = 70, .z = 10 },
};

fn flatWorld() void {
    terrain.current = .facility;
    world.pieces = &.{};
    world.spawns = @constCast(&test_spawns);
}

test "survival waves grow, fill free seats and end when the pilot runs out of lives" {
    flatWorld();

    var m = Match.init(.survival, 0, 0, 5, 9);
    const me = m.addHuman(net.nameOf("Pilot")).?;
    const dt: f32 = 1.0 / 60.0;

    for (0..60 * 4) |_| m.step(dt);

    try std.testing.expectEqual(@as(u16, 1), m.wave);

    var bots: usize = 0;

    for (m.seats) |s| {
        if (s.used and !s.human) bots += 1;
    }

    try std.testing.expectEqual(@as(usize, waveSize(1)), bots);

    for (&m.seats, 0..) |*s, i| {
        if (!s.used or s.human) continue;

        s.state.destroyed = true;
        m.killed(i, @intCast(me));
    }

    for (0..60 * 2) |_| m.step(dt);

    try std.testing.expect(m.between > 0 or m.wave == 2);

    for (0..60 * 6) |_| m.step(dt);

    try std.testing.expectEqual(@as(u16, 2), m.wave);
    try std.testing.expect(waveSize(10) > waveSize(2));

    for (0..survival_lives) |_| {
        m.seats[me].state.destroyed = true;
        m.killed(me, ground_fire);

        for (0..60 * 3 + 12) |_| m.step(dt);
    }

    try std.testing.expectEqual(Phase.results, m.phase);
    try std.testing.expectEqual(Outcome.lost, m.outcome);
}

test "co-op strike plants targets, scores pilot kills and finishes the mission" {
    flatWorld();

    var m = Match.init(.missions, 3, 0, 5, 4);
    const me = m.addHuman(net.nameOf("Pilot")).?;

    try std.testing.expect(m.field.count > 0);
    try std.testing.expect(m.left > 0);

    for (m.field.targets[0..m.field.count], 0..) |t, k| {
        if (t.kind == .artillery) m.hitGround(me, k, 10000);
    }

    try std.testing.expect(m.seats[me].points > 0);

    m.step(1.0 / 60.0);

    try std.testing.expectEqual(Phase.results, m.phase);
    try std.testing.expectEqual(Outcome.won, m.outcome);

    const snap = m.state(me, 0, false);

    try std.testing.expect(snap.has_strike);
    try std.testing.expectEqual(@as(u8, @intCast(m.field.count)), snap.strike.count);
}

test "a kamikaze pilot detonates, hurts enemies in reach and comes back quickly" {
    flatWorld();

    var m = Match.init(.ffa, 0, 0, 5, 2);
    const a = m.addHuman(net.nameOf("A")).?;
    const b = m.addHuman(net.nameOf("B")).?;
    var in: Input = .{ .kind = drone.kamikaze, .life = m.seats[a].life, .pos = m.seats[a].state.pos };

    m.input(a, in);
    m.seats[b].state.pos = m.seats[a].state.pos.add(.{ .x = 2 });

    const before = drone.life(&m.seats[b].state);

    in.shot_count = 1;
    in.shots[0] = .{ .seq = 1, .kind = .detonate, .from = m.seats[a].state.pos, .dir = .{ .z = 1 } };
    m.input(a, in);

    try std.testing.expect(m.seats[a].state.destroyed);
    try std.testing.expect(drone.life(&m.seats[b].state) < before);

    for (0..@as(usize, @intFromFloat(kamikaze_respawn * 60)) + 2) |_| m.step(1.0 / 60.0);

    try std.testing.expect(!m.seats[a].state.destroyed);
}

test "free flight rooms have no bots and never end" {
    flatWorld();

    var m = Match.init(.free, 0, 9, 1, 3);

    _ = m.addHuman(net.nameOf("A")).?;

    for (0..60 * 90) |_| m.step(1.0 / 60.0);

    try std.testing.expectEqual(Phase.live, m.phase);

    var bots: usize = 0;

    for (m.seats) |s| {
        if (s.used and !s.human) bots += 1;
    }

    try std.testing.expectEqual(@as(usize, 0), bots);
}
