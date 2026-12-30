const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const game_mod = @import("game.zig");
const net = @import("net.zig");
const driving = @import("driving.zig");
const nitro = @import("nitro.zig");
const brawl = @import("brawl.zig");
const race_mod = @import("race.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const fr = @import("frame.zig");
const ui = @import("ui.zig");
const startlights = @import("startlights.zig");
const audio = @import("audio.zig");
const pads = @import("pads.zig");
const leaderboard = @import("leaderboard.zig");

const rr = shared.raceroom;
const race = shared.race;
const vehicle = shared.vehicle;
const wire = shared.net;
const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;

const send_every: f64 = 1.0 / 30.0;
const tag_range: f32 = 140;
const rollback_s: f32 = 1.5;
const gone_progress: f32 = -1e6;

pub var active = false;

var rules: rr.Rules = .{};
var latest: rr.State = .{};
var have = false;
var arrival: f64 = 0;
var fresh = false;
var roster: rr.Roster = .{};
var smooth: [rr.slots]rr.Smooth = @splat(.{});
var offset: f64 = 0;
var have_offset = false;
var ping_ms: f32 = 0;
var send_at: f64 = 0;
var ready = false;
var start_until: f64 = 0;
var phase_seen: ?rr.Phase = null;
var heat_seen: u8 = 0;
var want_kind: u8 = 0;
var me: u8 = 0;
var behind_t: f32 = 0;
var watch_slot: u8 = wire.none;
var phase_at: f64 = 0;
var shots_taken: u8 = 0;
var ready_after: ?f64 = null;
var finish_logged = false;
var lobby_since: f64 = 0;
var watch_shot = false;
var combat_cursor: u32 = 0;
var crash_seen: [race.racer_count]u8 = @splat(0);
var was_out: [race.racer_count]bool = @splat(false);
var doubt: [race.racer_count]f32 = @splat(0);
var combat_at: f64 = 0;
var board_asks: u8 = 0;
var board_at: f64 = 0;

const doubt_s: f32 = 0.6;
const slide_smoke: f32 = 3;
const slow_ping: f32 = 170;
var loadout: rr.Loadout = .{};

pub fn equip(g: *const Game, select_weapon: bool) void {
    loadout.revision +%= 1;
    if (loadout.revision == 0) loadout.revision = 1;

    for (&loadout.guns, g.arsenal.slots) |*weapon, held| {
        weapon.* = if (held) |gun| gun.weapon else wire.none;
    }
    loadout.selected = if (select_weapon and g.arsenal.active < g.arsenal.slots.len) loadout.guns[g.arsenal.active] else wire.none;
}

pub fn reset() void {
    active = false;
    loadout = .{};
    have = false;
    fresh = false;
    roster = .{};
    smooth = @splat(.{});
    have_offset = false;
    ping_ms = 0;
    ready = false;
    start_until = 0;
    phase_seen = null;
    watch_slot = wire.none;
    shots_taken = 0;
    finish_logged = false;
    startlights.held = false;
    brawl.online = false;
    nitro.field.peaceful = false;
}

pub fn configure(byte: u8) void {
    rules = rr.Rules.decode(byte);
    active = true;
    want_kind = if (rules.fits(race_mod.config.player_car)) race_mod.config.player_car else rules.firstKind();
    race_mod.config.player_car = want_kind;
    race_mod.config.laps = rules.laps;
    race_mod.config.difficulty = rules.level;
    nitro.field.peaceful = false;
    brawl.online = true;

    if (std.c.getenv("DF_RACEREADY")) |t| ready_after = std.fmt.parseFloat(f64, std.mem.sliceTo(t, 0)) catch 2;
}

pub fn wanted(g: *const Game, kinds: *[vehicle.count]bool) void {
    kinds.* = @splat(false);
    kinds[want_kind] = true;

    for (g.vehicles[0..race.racer_count]) |v| {
        if (v.wreck < 1e8) kinds[v.kind] = true;
    }
}

pub fn onState(s: rr.State, at: f64) void {
    if (have and s.time <= latest.time) return;

    if (s.echo != 0) {
        const rtt = @as(f32, @floatFromInt(net.clockMs() -% s.echo)) - @as(f32, @floatFromInt(s.held));

        if (rtt >= 0 and rtt < 5000) ping_ms = if (ping_ms == 0) rtt else ping_ms + (rtt - ping_ms) * 0.2;
    }

    const sample = @as(f64, @floatFromInt(s.time)) - at * 1000;

    if (!have_offset or @abs(sample - offset) > 400) {
        offset = sample;
        have_offset = true;
    } else {
        offset += (sample - offset) * 0.08;
    }

    latest = s;
    arrival = at;
    have = true;
    fresh = true;

    for (s.cars[0..s.count]) |c| smooth[c.slot].feed(c.motion, @as(f64, @floatFromInt(s.time)) / 1000);
}

pub fn onRoster(ro: rr.Roster) void {
    roster = ro;
}

fn since() f32 {
    return @floatCast(std.math.clamp(net.wallNow() - arrival, 0, 2));
}

fn serverAge(s: *const rr.State) f32 {
    const now_ms = net.wallNow() * 1000 + offset;
    const age = (now_ms - @as(f64, @floatFromInt(s.time))) + ping_ms / 2;

    return @floatCast(std.math.clamp(age / 1000, 0, 0.5));
}

fn timer(s: *const rr.State) f32 {
    return @max(0, @as(f32, @floatFromInt(s.timer_ds)) / 10 - since());
}

pub fn phase() ?rr.Phase {
    if (!active or !have) return null;

    return latest.phase;
}

pub fn lobbyUp() bool {
    return phase() == .lobby;
}

pub fn ranked() bool {
    return active and rules.ranked;
}

fn entry(slot: u8) ?*const rr.Entry {
    for (roster.entries[0..roster.count]) |*e| {
        if (e.slot == slot) return e;
    }

    return null;
}

pub fn slotName(slot: u8) []const u8 {
    const e = entry(slot) orelse return wire.callsigns[slot % wire.callsigns.len];

    return wire.nameSlice(&e.name);
}

pub fn localName(li: usize) []const u8 {
    return slotName(@intCast(rr.localIndex(li, me)));
}

pub fn racers() u8 {
    if (!active or !have) return race.racer_count;

    var n: u8 = 0;

    for (latest.cars[0..latest.count]) |c| {
        if (c.flags & rr.CarFlag.watching == 0) n += 1;
    }

    return @max(1, n);
}

pub fn position() ?u8 {
    if (!active or !have) return null;
    return latest.position(if (watching()) watch_slot else latest.you);
}

pub fn lapsDown(local_slot: u8) u8 {
    if (!active or !have or latest.phase != .running) return 0;

    const own = myCar() orelse return 0;
    const other = latest.find(@intCast(rr.localIndex(local_slot, me))) orelse return 0;
    if ((own.flags | other.flags) & rr.CarFlag.watching != 0 or own.place > 0 or other.place > 0) return 0;

    return race.nearbyLapsDown(own.progress, other.progress);
}

fn myCar() ?*const rr.Car {
    if (!have) return null;

    return latest.find(me);
}

fn watching() bool {
    const c = myCar() orelse return false;

    return c.flags & rr.CarFlag.watching != 0;
}

fn host() bool {
    const c = myCar() orelse return false;

    return c.flags & rr.CarFlag.host != 0;
}

fn gridCar(g: *Game, li: usize, kind: u8, remote: bool) void {
    const pose = race.gridPose(rr.localIndex(li, me));
    const v = &g.vehicles[li];

    v.* = vehicle.spawn(kind, pose.pos, pose.yaw);
    v.occupied = true;
    v.racing = true;
    v.remote = remote;
    vehicle.settle(v, shared.world.pieces);
    v.prev = v.pos;
    v.nitro = shared.rush.start_fill;
    v.rush = .{ .guard = shared.rush.guard_time };

    const racer = &g.race.racers[li];
    const at = race.route.track.locate(pose.pos);

    racer.reset_pos = pose.pos;
    racer.reset_yaw = pose.yaw;
    racer.hint = at.index;
}

fn park(g: *Game, li: usize) void {
    const v = &g.vehicles[li];

    v.pos = .{ .y = -100 };
    v.prev = v.pos;
    v.wreck = 1e9;
    v.remote = true;
    v.occupied = false;
    v.speed = 0;
    g.race.ignored[li] = true;
    g.race.racers[li].progress = gone_progress;
    g.race.racers[li].finish_place = 0;
    if (li != race.player_slot) brawl.setRemoteLean(li, false, 1);
}

fn kindOf(slot: u8) ?u8 {
    const c = latest.find(slot) orelse return null;

    return c.kind;
}

fn restart(g: *Game) void {
    race_mod.config.player_car = want_kind;
    race_mod.config.laps = rules.laps;
    race_mod.config.difficulty = rules.level;
    g.startRace(race_mod.config);
    combat_cursor = 0;
    g.race.online = true;
    g.race.ignored = @splat(true);
    g.race.ignored[race.player_slot] = false;
    smooth = @splat(.{});
    crash_seen = @splat(0);
    was_out = @splat(false);
    doubt = @splat(0);
    behind_t = 0;
    finish_logged = false;

    for (0..race.racer_count) |li| {
        const slot: u8 = @intCast(rr.localIndex(li, me));

        if (li == race.player_slot) {
            gridCar(g, li, want_kind, false);
        } else if (kindOf(slot)) |k| {
            gridCar(g, li, k, true);
        } else {
            park(g, li);
        }
    }

    equip(g, !g.vehicles[race.player_slot].twoWheeled());
    driving.start(g, race.player_slot);
    driving.place = 0;
    g.yaw = g.vehicles[race.player_slot].yaw;
}

fn log(comptime fmt: []const u8, args: anytype) void {
    std.debug.print("raceonline " ++ fmt ++ "\n", args);
}

fn changed(g: *Game, s: *const rr.State) void {
    const was = phase_seen;

    phase_seen = s.phase;
    phase_at = net.wallNow();
    log("phase {s} heat {d} slot {d} racers {d}", .{ @tagName(s.phase), s.heat, s.you, racers() });

    switch (s.phase) {
        .lobby => {
            ready = rules.ranked;
            lobby_since = net.wallNow();
            restart(g);
        },
        .countdown => restart(g),
        .running => if (was == null or was == .lobby) restart(g),
        .results => {
            ready = false;
            board_asks = 0;
        },
        _ => {},
    }

    heat_seen = s.heat;
}

fn syncPhase(g: *Game, s: *const rr.State) void {
    startlights.held = s.phase == .lobby;

    switch (s.phase) {
        .lobby => {
            g.race.phase = .countdown;
            g.race.countdown = rr.countdown_s;
        },
        .countdown => {
            g.race.phase = .countdown;
            g.race.countdown = timer(s);
        },
        .running => {
            if (g.race.phase == .countdown) {
                g.race.phase = .running;
                g.race.countdown = 0;
                g.race.go_timer = if (s.clock_ms < 1500) 1 else 0;
            }

            g.race.clock = @as(f32, @floatFromInt(s.clock_ms)) / 1000 + serverAge(s);
        },
        .results => g.race.phase = .results,
        _ => {},
    }
}

fn applyMine(g: *Game, s: *const rr.State, dt: f32) void {
    const li = race.player_slot;
    const c = s.find(me) orelse return;
    const racer = &g.race.racers[li];

    if (s.phase == .lobby and g.vehicles[li].kind != want_kind) {
        gridCar(g, li, want_kind, false);
        g.yaw = g.vehicles[li].yaw;
    }

    if (c.flags & rr.CarFlag.watching != 0) return;

    if (c.place > 0 and racer.finish_place == 0) {
        racer.finish_place = c.place;
        racer.finish_time = racer.total;

        if (entry(me)) |e| {
            if (e.finish_ms > 0) racer.finish_time = rr.secondsOf(e.finish_ms);
        }
    }

    if (s.phase != .running or racer.finish_place > 0) {
        behind_t = 0;

        return;
    }

    const server_ahead = c.lap > racer.lap or (c.lap == racer.lap and c.gate > racer.next_gate);
    const local_ahead = racer.lap > c.lap or (racer.lap == c.lap and racer.next_gate > c.gate);

    behind_t = if (local_ahead) behind_t + dt else 0;

    if (server_ahead or behind_t > rollback_s) {
        racer.lap = c.lap;
        racer.next_gate = c.gate;
        behind_t = 0;
    }
}

fn apply(g: *Game, li: usize, c: rr.Car, m: rr.Motion, dt: f32) void {
    const v = &g.vehicles[li];

    if (v.kind != c.kind or !v.alive()) {
        v.* = vehicle.spawn(c.kind, m.pos, m.yaw);
        v.racing = true;
    }

    const two = v.twoWheeled();
    const fell = if (v.grounded) 0 else -v.vy;

    v.remote = true;
    v.occupied = true;
    v.racing = true;
    v.wreck = 0;

    if (m.crash != 0 and m.crash != crash_seen[li] and !v.smash.on()) {
        crash_seen[li] = m.crash;
        vehicle.wreckFrom(v, m.crash_yaw, m.crash_into);
    }

    if (v.smash.on()) {
        if (m.crash != 0 or v.smash.age < 0.3) {
            g.race.racers[li].out = v.smash.left;

            return;
        }

        v.smash.left = 0;
    }

    if (v.smash.spent()) {
        vehicle.calm(v);
        g.race.racers[li].out = 0;
        smooth[c.slot].reset();
    }

    v.pos = m.pos;
    v.prev = m.pos;
    v.yaw = m.yaw;
    v.pitch = m.pitch;
    v.roll = if (two) 0 else m.roll;
    v.lean = if (two) m.roll else 0;
    v.speed = m.speed;
    v.side = m.side;
    v.vy = m.vy;
    v.steer = m.steer;
    v.grounded = c.flags & rr.CarFlag.grounded != 0;
    v.boosting = c.flags & rr.CarFlag.boosting != 0;
    v.drift_dir = if (v.grounded and @abs(m.side) > slide_smoke) std.math.sign(m.side) else 0;

    const tier: shared.rush.Tier = @fromBackingInt(@intCast(m.tier));
    const air: shared.rush.Air = @fromBackingInt(@intCast(m.air));

    if (tier != .off and tier != v.rush.tier) {
        v.rush.serial +%= 1;
        v.rush.since = 0;
    } else {
        v.rush.since += dt;
    }

    if (air != .none and v.rush.air == .none) v.rush.launches +%= 1;
    if (air == .none and v.rush.air != .none) v.rush.lands +%= 1;

    v.rush.tier = tier;
    v.rush.air = air;
    v.rush.roll = m.trick;
    v.rush.roll_prev = m.trick;
    v.rush.spin = m.spin;
    v.rush.spin_prev = m.spin;
    v.rush.whirl_road = if (m.air != 0) 0 else @min(v.rush.whirl_road + dt, 9);
    v.nitro = m.nitro;
    v.spin += m.speed * (if (two) @as(f32, 1) else @cos(m.spin)) * dt / @max(v.spec().wheel, 0.1);
    vehicle.mimic(v, fell, dt);
}

fn targetOf(s: *const rr.State, c: rr.Car) rr.Motion {
    if (s.phase != .running) return c.motion;

    const ahead = @as(f32, @floatFromInt(c.age_ms)) / 1000 + serverAge(s);

    return c.motion.ahead(ahead, smooth[c.slot].turn);
}

fn leader(s: *const rr.State) ?rr.Car {
    var best: ?rr.Car = null;

    for (s.cars[0..s.count]) |c| {
        if (c.slot == me or c.flags & rr.CarFlag.watching != 0) continue;

        if (best == null or c.ahead(best.?)) best = c;
    }

    return best;
}

fn applyOthers(g: *Game, s: *const rr.State, dt: f32) void {
    var seen: [race.racer_count]bool = @splat(false);
    const spectate = watching();
    const target = if (spectate) leader(s) else null;

    watch_slot = if (target) |t| t.slot else wire.none;

    for (s.cars[0..s.count]) |c| {
        if (c.slot == me or c.slot >= race.racer_count) continue;

        const li = rr.localIndex(c.slot, me);

        seen[li] = true;

        if (c.flags & rr.CarFlag.watching != 0) {
            park(g, li);

            continue;
        }

        const shown = smooth[c.slot].step(targetOf(s, c), dt);

        g.race.ignored[li] = true;

        const racer = &g.race.racers[li];

        racer.lap = c.lap;
        racer.next_gate = c.gate;
        racer.progress = c.progress;
        racer.finish_place = c.place;

        if (entry(c.slot)) |e| {
            racer.best_lap = rr.secondsOf(e.best_ms);
            racer.last_lap = rr.secondsOf(e.last_ms);
            racer.finish_time = rr.secondsOf(e.finish_ms);
        }

        if (target != null and target.?.slot == c.slot) {
            apply(g, race.player_slot, c, shown, dt);
            park(g, li);
            g.race.racers[race.player_slot].finish_place = c.place;

            continue;
        }

        apply(g, li, c, shown, dt);
        brawl.setRemoteLean(li, s.phase == .running and c.place == 0 and c.flags & rr.CarFlag.leaning != 0, dt);
    }

    for (0..race.racer_count) |li| {
        if (li == race.player_slot or seen[li]) continue;

        park(g, li);
    }

    if (spectate) {
        g.race.ignored[race.player_slot] = true;

        if (target == null) park(g, race.player_slot);
    } else {
        g.race.ignored[race.player_slot] = false;
        g.vehicles[race.player_slot].remote = false;
    }
}

fn controls(s: *const rr.State) void {
    if (s.phase != .lobby or rules.ranked) return;

    const id = pads.find();
    var flip = rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER);
    var turn: i32 = 0;
    var go = rl.IsKeyPressed(rl.KEY_G);

    if (rl.IsKeyPressed(rl.KEY_Q) or rl.IsKeyPressed(rl.KEY_LEFT)) turn = -1;
    if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_RIGHT)) turn = 1;

    if (id) |p| {
        if (rl.IsGamepadButtonPressed(p, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) flip = true;
        if (rl.IsGamepadButtonPressed(p, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
        if (rl.IsGamepadButtonPressed(p, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
        if (rl.IsGamepadButtonPressed(p, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) go = true;
    }

    flip = flip or lobby_press.ready;
    go = go or lobby_press.start;

    if (lobby_press.ride) turn = 1;

    lobby_press = .{};

    if (ready_after) |after| {
        if (!ready and net.wallNow() - lobby_since > after) flip = true;
    }

    if (flip) {
        ready = !ready;
        audio.ui(.toast);
    }

    if (turn != 0 and !ready) cycle(turn);

    if (go and host()) {
        start_until = net.wallNow() + 1.5;
        audio.ui(.toast);
    }
}

fn cycle(dir: i32) void {
    const class = rules.class();
    const total: i32 = @intCast(race.kindCount(class));
    var at: i32 = 0;

    for (vehicle.specs[0..want_kind]) |spec| {
        if (spec.open and spec.class == class) at += 1;
    }

    want_kind = race.kindOf(class, @intCast(@mod(at + dir, total)));
    race_mod.config.player_car = want_kind;
    audio.ui(.toast);
}

fn send(g: *Game, s: *const rr.State) void {
    const t = net.wallNow();

    if (t - send_at < send_every) return;

    send_at = t;

    const v = g.vehicles[race.player_slot];
    var flags: u8 = 0;

    if (ready and (s.phase == .lobby or (rules.ranked and s.phase == .results))) flags |= rr.InFlag.ready;
    if (t < start_until) flags |= rr.InFlag.start;
    if (v.boosting) flags |= rr.InFlag.boosting;
    if (v.grounded) flags |= rr.InFlag.grounded;
    if (s.phase == .running and g.race.driving() and !v.twoWheeled() and !v.remote and brawl.intents[race.player_slot].lean) flags |= rr.InFlag.leaning;

    const fight = if (s.phase == .running and g.race.driving() and g.race.canDrive(race.player_slot)) brawl.online_input else rr.FightInput{};
    net.sendRace(.{ .time = net.clockMs(), .ping = @intFromFloat(std.math.clamp(ping_ms, 0, 65535)), .flags = flags, .kind = want_kind, .motion = rr.Motion.of(v), .fight = fight, .loadout = loadout });
    brawl.online_input.spend();
}

pub fn frame(g: *Game, dt: f32) void {
    if (!active or !g.racing) return;

    if (!have) {
        g.race.phase = .countdown;
        g.race.countdown = rr.countdown_s;
        startlights.held = true;

        return;
    }

    const s = &latest;

    me = s.you;

    if (phase_seen == null or phase_seen.? != s.phase or s.heat != heat_seen) changed(g, s);

    syncPhase(g, s);
    controls(s);
    applyMine(g, s, dt);
    applyOthers(g, s, dt);
    if (fresh) applyCombat(g, s);
    logFinish(g);
    send(g, s);
    fresh = false;
}

fn local(slot: u8) u8 {
    return if (slot < rr.slots) @intCast(rr.localIndex(slot, me)) else shared.brawl.none;
}

fn told(s: *const rr.State, slot: u8) bool {
    const unseen = @min(s.event_head -% combat_cursor, s.event_count);

    for (s.events[s.event_count - unseen .. s.event_count]) |e| {
        if (e.to == slot and (e.kind == .wrecked or e.kind == .knockout)) return true;
    }

    return false;
}

fn settleWreck(g: *Game, s: *const rr.State, car: rr.Car, li: usize, own: bool, dt: f32) void {
    const v = &g.vehicles[li];
    const racer = &g.race.racers[li];
    const out = car.fight.out;

    defer was_out[li] = out;

    if (own and was_out[li] and !out) {
        v.* = vehicle.spawn(car.kind, car.motion.pos, car.motion.yaw);
        v.racing = true;
        v.occupied = true;
        racer.out = 0;
        g.yaw = v.yaw;
        driving.recenterRace(v.*);
    }

    if (own) g.race.external[li] = out;

    if (out) {
        doubt[li] = 0;

        if (v.smash.on()) return;

        if (!was_out[li]) {
            racer.out = if (told(s, car.slot) and !v.twoWheeled()) shared.brawl.wreck_respawn else race.respawn_time;

            if (!v.rush.wrecked() and !v.twoWheeled() and !told(s, car.slot)) {
                nitro.field.emit(.{ .kind = .wreck, .from = @intCast(li), .to = @intCast(li), .at = v.center(), .vel = v.forward().scale(v.speed * 0.6).add(.{ .y = 4 }), .tier = .orange, .cause = .shot });
            }
        }

        racer.out = @max(0.1, racer.out - dt);

        if (!v.twoWheeled()) v.rush.wreck = 1;

        return;
    }

    if (v.smash.on() or (own and v.smash.spent())) return;

    if (was_out[li]) {
        v.rush.wreck = 0;
        racer.out = 0;
        v.down = 0;
    }

    if (!v.rush.wrecked() and racer.out <= 0) return;

    doubt[li] += dt;

    if (doubt[li] < doubt_s) return;

    doubt[li] = 0;
    v.rush.wreck = 0;
    racer.out = 0;
}

fn applyCombat(g: *Game, s: *const rr.State) void {
    const now = net.wallNow();
    const dt: f32 = @floatCast(std.math.clamp(now - combat_at, 0, 0.2));

    combat_at = now;

    for (s.cars[0..s.count]) |car| {
        if (car.slot >= rr.slots or car.flags & rr.CarFlag.watching != 0) continue;

        const li = rr.localIndex(car.slot, me);
        const own = li == race.player_slot and !watching();
        const f = if (own) &brawl.confirmed else &brawl.field.fighters[li];
        const v = &g.vehicles[li];
        const combat = car.fight;

        if (own) f.owned = s.owned;

        settleWreck(g, s, car, li, own, dt);

        f.out = combat.out;
        f.tool = combat.tool;
        f.health = combat.health;
        f.hull = combat.hull;
        f.reload = combat.reload;
        f.lock = local(combat.lock);
        f.wheel = combat.wheel;
        f.aim_yaw = combat.aim.x;
        f.aim_pitch = combat.aim.y;
        f.side = combat.side;
        f.move = combat.move;
        f.timer = combat.timer;
        f.charge = combat.charge;
        f.heavy = combat.heavy;
        f.target = local(combat.target);
        f.held_by = local(combat.held_by);
        f.spin = combat.spin;

        if (f.tool.gun()) {
            f.owned |= f.tool.bit();
            f.mags[f.tool.weapon()] = combat.mag;
            f.spare[f.tool.weapon()] = combat.spare;
        }

        for (&v.flat, combat.flat) |*remaining, encoded| remaining.* = @as(f32, @floatFromInt(encoded)) / 60;
    }

    const unseen = @min(s.event_head -% combat_cursor, s.event_count);

    combat_cursor = s.event_head;

    if (watching()) return;

    for (s.events[s.event_count - unseen .. s.event_count]) |event| {
        if (event.from >= rr.slots or (event.to >= rr.slots and event.to != shared.brawl.none)) continue;

        var seen = event;

        seen.from = local(event.from);
        seen.to = local(event.to);

        const mine = seen.from == race.player_slot;

        if (mine and brawl.foreseen(seen.kind)) {
            if (seen.kind == .shot) brawl.landed(g, seen);

            continue;
        }

        if (seen.to == race.player_slot and !mine) brawl.field.feel(g.vehicles[0..race.racer_count], seen);

        switch (seen.kind) {
            .rocket => brawl.field.shadowRocket(g.vehicles[0..race.racer_count], seen),
            .blast => brawl.field.endRocket(seen.from, seen.at),
            .wrecked => if (seen.to < rr.slots) nitro.field.emit(.{ .kind = .wreck, .from = seen.from, .to = seen.to, .at = seen.at, .vel = seen.dir, .tier = .orange, .cause = .shot }),
            .knockout => if (seen.to < rr.slots) vehicle.fall(&g.vehicles[seen.to]),
            else => {},
        }

        brawl.field.emit(seen);
    }

    brawl.drain(g);
}

fn logFinish(g: *const Game) void {
    const racer = g.race.racers[race.player_slot];

    if (finish_logged or racer.finish_place == 0 or watching()) return;

    finish_logged = true;
    log("finished place {d} of {d} time {d:.2} best {d:.2}", .{ racer.finish_place, racers(), racer.finish_time, racer.best_lap });
}

const Press = struct { ready: bool = false, start: bool = false, ride: bool = false };

var lobby_press: Press = .{};

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn clockText(buf: []u8, seconds: f32) [:0]const u8 {
    const whole: u32 = @intFromFloat(@ceil(@max(0, seconds)));

    return print(buf, "{d}:{d:0>2}", .{ whole / 60, whole % 60 });
}

fn order(s: *const rr.State, out: *[rr.slots]rr.Car) usize {
    var n: usize = 0;

    for (s.cars[0..s.count]) |c| {
        if (c.flags & rr.CarFlag.watching != 0 and s.phase != .lobby) continue;

        out[n] = c;
        n += 1;
    }

    std.mem.sort(rr.Car, out[0..n], s.phase == .lobby, struct {
        fn before(lobby: bool, a: rr.Car, b: rr.Car) bool {
            if (lobby) {
                const ah = a.flags & rr.CarFlag.bot == 0;
                const bh = b.flags & rr.CarFlag.bot == 0;

                if (ah != bh) return ah;

                return a.slot < b.slot;
            }

            return a.ahead(b);
        }
    }.before);

    return n;
}

pub fn draw(g: *const Game, cam: rl.Camera3D, pad: bool, playing: bool) void {
    if (!active or !have or !g.racing) return;

    const s = &latest;

    if (playing and s.phase != .results) tags(g, cam);

    switch (s.phase) {
        .lobby => if (!rules.ranked) lobbyPanel(s, pad),
        .countdown, .running => banner(g, s),
        else => {},
    }
}

fn tags(g: *const Game, cam: rl.Camera3D) void {
    const eye: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look: Vec3 = .{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };
    const ahead = look.sub(eye).normalize();
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const v = theme.view();

    for (latest.cars[0..latest.count]) |c| {
        if (c.slot == me or c.slot == watch_slot or c.flags & rr.CarFlag.bot != 0 or c.flags & rr.CarFlag.watching != 0) continue;

        const li = rr.localIndex(c.slot, me);
        const car = g.vehicles[li];

        if (!car.alive()) continue;

        const top = car.pos.add(.{ .y = car.spec().height + 0.9 });
        const to = top.sub(eye);
        const dist = to.length();

        if (dist > tag_range or dist < 2 or to.dot(ahead) < 0.2 * dist) continue;

        const p = rl.GetWorldToScreen(.{ .x = top.x, .y = top.y, .z = top.z }, cam);

        if (p.x < 0 or p.x > w or p.y < 0 or p.y > h) continue;

        var buf: [24]u8 = undefined;
        const name = print(&buf, "{s}", .{slotName(c.slot)});
        const size = v.fs(std.math.clamp(26 - dist * 0.08, 15, 24));
        const fade = std.math.clamp((tag_range - dist) / 30, 0, 1);
        const tw = ui.width(theme.bold, name, size);

        ui.outlined(theme.bold, name, @round(p.x - tw / 2), @round(p.y - size), size, theme.fade(kit.cream, fade));
    }
}

fn banner(g: *const Game, s: *const rr.State) void {
    const v = theme.view();
    const u = @min(v.h / 900, v.w / 1500);
    var text: [4][48]u8 = undefined;
    var cells: [3]kit.Cell = undefined;
    var n: usize = 0;
    const racer = g.race.racers[race.player_slot];

    if (s.phase == .running and ping_ms >= slow_ping) {
        cells[n] = .{ .text = print(&text[1], "SLOW CONNECTION  {d} MS", .{@as(u32, @intFromFloat(@round(ping_ms)))}), .dot = kit.red };
        n += 1;
    }

    if (watching()) {
        cells[n] = .{ .text = if (watch_slot != wire.none) print(&text[2], "WATCHING {s}  YOU RACE NEXT", .{slotName(watch_slot)}) else "YOU RACE NEXT", .color = kit.yellow };
        n += 1;
    } else if (racer.finish_place > 0 and s.phase == .running) {
        var left: [16]u8 = undefined;

        cells[n] = .{ .text = print(&text[3], "FINISHED {d} OF {d}  RESULTS IN {s}", .{ racer.finish_place, racers(), clockText(&left, timer(s)) }), .color = kit.yellow };
        n += 1;
    }

    if (n == 0) return;

    const bar = cells[0..n];
    const total = kit.infoWidth(u, bar);

    const y = if (@import("touch.zig").shown) v.h - theme.bottomInset() - 46 * u else v.h - 128 * u;

    kit.infoBar(@round(v.w / 2 - total / 2), @round(y), u, bar);
}

const Status = struct { text: [:0]const u8, color: rl.Color };

fn statusOf(c: rr.Car) Status {
    if (c.flags & rr.CarFlag.bot != 0) return .{ .text = "Ready", .color = kit.muted };
    if (c.flags & rr.CarFlag.ready != 0) return .{ .text = "Ready", .color = kit.yellow };

    return .{ .text = "Not ready", .color = kit.muted };
}

fn lobbyPanel(s: *const rr.State, pad: bool) void {
    var list: [rr.slots]rr.Car = undefined;
    const n = order(s, &list);
    const sc = fr.scale();
    const u = fr.unit();
    const keyed = theme.view().keyed() or pad;
    const hd = fr.head(sc, "RACE LOBBY", 34 * sc, 0);
    const button_h = fr.rowHeight();
    const labels_h: f32 = 13 * sc + 2 * u;
    const foot_h = fr.footGap() + button_h + fr.footPad(sc, true);
    const row_h = 32 * sc;
    const mine = host();
    const pad_keys = [_]fr.SlimItem{ .{ .label = "NOT READY", .key = "A" }, .{ .label = "CHANGE RIDE", .key = "RB" }, .{ .label = "START NOW", .key = "X" } };
    const board_keys = [_]fr.SlimItem{ .{ .label = "NOT READY", .key = "Enter" }, .{ .label = "CHANGE RIDE", .key = "E" }, .{ .label = "START NOW", .key = "G" } };
    const bare = [_]fr.SlimItem{ .{ .label = "NOT READY" }, .{ .label = "CHANGE RIDE" }, .{ .label = "START NOW" } };
    const bw = fr.slimWidth(sc, if (pad) &pad_keys else if (keyed) &board_keys else &bare);
    const r = fr.middle(@max(980 * sc, 3 * bw + 2 * fr.slimGap(sc) + 28 * u), hd.content + labels_h + row_h * @as(f32, @floatFromInt(n)) + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    var note_buf: [96]u8 = undefined;
    var count_ready: u32 = 0;
    var humans: u32 = 0;

    for (list[0..n]) |c| {
        if (c.flags & rr.CarFlag.bot != 0) continue;

        humans += 1;

        if (c.flags & rr.CarFlag.ready != 0) count_ready += 1;
    }

    var left_buf: [16]u8 = undefined;
    var wait_buf: [32]u8 = undefined;
    const wait = if (count_ready > 0 and s.timer_ds > 0) print(&wait_buf, "  STARTS IN {s}", .{clockText(&left_buf, timer(s))}) else "";
    const note = print(&note_buf, "ROOM {d:0>3}   {d} LAP{s}   {d} OF {d} READY{s}", .{ net.code, rules.laps, if (rules.laps == 1) "" else "S", count_ready, humans, wait });

    fr.dim(0.35);
    fr.card(r, sc, 1);

    const title_cy = r.y + hd.title_cy;
    const title_end = fr.title(left + u, title_cy, sc, "RACE LOBBY", 1);
    const note_w = @min(fr.width(theme.bold, note, 16 * sc), right - title_end - 12 * sc);

    fr.text(theme.bold, note, right - note_w, title_cy, 16 * sc, note_w + sc, kit.cream);
    fr.rule(left, right, r.y + hd.rule_y, sc, 1);

    const col_name = left + 24 * sc;
    const col_ride = left + wide * 0.42;
    const col_state = left + wide * 0.74;
    const rows_y = r.y + hd.content + labels_h;

    for ([_][:0]const u8{ "RACER", "RIDE", "STATUS" }, [_]f32{ col_name, col_ride, col_state }) |label, x| {
        fr.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * sc, 13 * sc, wide * 0.2, kit.muted);
    }

    for (list[0..n], 0..) |c, i| {
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(i)), .width = wide, .height = row_h };
        const mid = row.y + row_h / 2;
        const st = statusOf(c);
        var name_buf: [32]u8 = undefined;
        const name = if (c.slot == me) print(&name_buf, "{s} (you)", .{slotName(c.slot)}) else print(&name_buf, "{s}", .{slotName(c.slot)});
        const kind = if (c.slot == me) want_kind else c.kind;

        if (i % 2 == 0) fr.stripe(row, sc, 1);

        if (c.slot == me) fr.selected(.{ .x = row.x, .y = row.y + sc, .width = row.width, .height = row.height - 2 * sc }, sc * 0.55, 1);

        fr.text(theme.bold, name, col_name, mid, 16 * sc, col_ride - col_name - 20 * sc, if (c.flags & rr.CarFlag.bot != 0) kit.muted else kit.cream);
        fr.text(theme.body, vehicle.specs[kind].name, col_ride, mid, 16 * sc, col_state - col_ride - 20 * sc, kit.cream);
        if (c.flags & rr.CarFlag.host != 0 and c.flags & rr.CarFlag.bot == 0) fr.text(theme.bold, "Host", right - 90 * sc, mid, 13 * sc, 80 * sc, kit.muted);
        fr.text(theme.bold, st.text, col_state, mid, 16 * sc, 140 * sc, st.color);
    }

    const button_y = r.y + r.height - fr.footPad(sc, true) - button_h;
    const row = fr.slimRow(3, r.x + r.width / 2, button_y, sc, bw, button_h);
    const labels = [_][:0]const u8{ if (ready) "NOT READY" else "READY", "CHANGE RIDE", if (mine) "START NOW" else "HOST STARTS" };
    const marks = [_]theme.Icon{ .check, .car, .play };

    for (labels, marks, 0..) |label, mark, i| {
        const reach = kit.hit(row[i]);
        const click = theme.press(theme.tag("racelobby", i), reach);
        const hint: [:0]const u8 = if (!keyed) "" else if (pad) ([_][:0]const u8{ "A", "RB", "X" })[i] else ([_][:0]const u8{ "Enter", "E", "G" })[i];
        const dim: f32 = if ((i == 2 and !mine) or (i == 1 and ready)) 0.45 else 1;

        fr.slim(row[i], sc, label, .{ .icon = mark, .key = hint, .primary = i == 0 and !ready, .hover = kit.hovering(reach) }, dim);

        if (click) switch (i) {
            0 => lobby_press.ready = true,
            1 => lobby_press.ride = true,
            else => lobby_press.start = true,
        };
    }
}

pub const Action = enum { none, leave };

pub fn results(g: *const Game, pad: bool) Action {
    _ = g;

    if (!active or !have) return .none;

    if (rules.ranked) return rankedResults(pad);

    const s = &latest;
    var list: [rr.slots]rr.Car = undefined;
    const n = order(s, &list);
    const sc = fr.scale();
    const u = fr.unit();
    const keyed = theme.view().keyed() or pad;
    const hd = fr.head(sc, "RACE RESULTS", 34 * sc, 0);
    const button_h = fr.rowHeight();
    const labels_h: f32 = 13 * sc + 2 * u;
    const foot_h = fr.footGap() + button_h + fr.footPad(sc, true);
    const row_h = 34 * sc;
    const bw = fr.slimWidth(sc, &.{.{ .label = "LEAVE ROOM", .key = "Esc" }});
    const r = fr.middle(1080 * sc, hd.content + labels_h + row_h * @as(f32, @floatFromInt(n)) + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    var note_buf: [64]u8 = undefined;
    var clock_buf: [16]u8 = undefined;
    const note = print(&note_buf, "NEXT RACE IN {s}", .{clockText(&clock_buf, timer(s))});
    var action: Action = .none;

    fr.dim(1);
    fr.card(r, sc, 1);

    const title_cy = r.y + hd.title_cy;
    const title_end = fr.title(left + u, title_cy, sc, "RACE RESULTS", 1);
    const note_w = @min(fr.width(theme.bold, note, 18 * sc), right - title_end);

    fr.text(theme.bold, note, right - note_w, title_cy, 18 * sc, note_w + sc, kit.cream);
    fr.rule(left, right, r.y + hd.rule_y, sc, 1);

    const col_pos = left + 24 * sc;
    const col_name = left + 96 * sc;
    const col_ride = left + wide * 0.4;
    const col_best = left + wide * 0.62;
    const col_total = left + wide * 0.8;
    const rows_y = r.y + hd.content + labels_h;

    for ([_][:0]const u8{ "POS", "RACER", "RIDE", "BEST LAP", "TIME" }, [_]f32{ col_pos, col_name, col_ride, col_best, col_total }) |label, x| {
        fr.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * sc, 13 * sc, wide * 0.2, kit.muted);
    }

    for (list[0..n], 0..) |c, rank| {
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(rank)), .width = wide, .height = row_h };
        const mid = row.y + row_h / 2;
        var pos_buf: [8]u8 = undefined;
        var name_buf: [32]u8 = undefined;
        var best_buf: [32]u8 = undefined;
        var total_buf: [32]u8 = undefined;
        const e = entry(c.slot);
        const best = if (e) |x| @import("hud.zig").raceTime(&best_buf, rr.secondsOf(x.best_ms)) else "--:--.---";
        const total: [:0]const u8 = if (c.place == 0) "DNF" else if (e != null and e.?.finish_ms > 0) @import("hud.zig").raceTime(&total_buf, rr.secondsOf(e.?.finish_ms)) else "-";
        const place = if (c.place > 0) print(&pos_buf, "{d}", .{c.place}) else "-";
        const name = if (c.slot == me) print(&name_buf, "{s} (you)", .{slotName(c.slot)}) else print(&name_buf, "{s}", .{slotName(c.slot)});

        if (rank % 2 == 0) fr.stripe(row, sc, 1);

        if (c.slot == me) fr.selected(.{ .x = row.x, .y = row.y + sc, .width = row.width, .height = row.height - 2 * sc }, sc * 0.55, 1);

        fr.text(theme.bold, place, col_pos, mid, 17 * sc, 50 * sc, kit.muted);
        fr.text(theme.bold, name, col_name, mid, 17 * sc, col_ride - col_name - 20 * sc, kit.cream);
        fr.text(theme.body, vehicle.specs[c.kind].name, col_ride, mid, 16 * sc, col_best - col_ride - 20 * sc, kit.cream);
        fr.text(theme.bold, best, col_best, mid, 17 * sc, col_total - col_best - 20 * sc, kit.cream);
        fr.text(theme.bold, total, col_total, mid, 17 * sc, right - col_total - 16 * sc, if (c.place > 0) kit.cream else kit.muted);
    }

    const button_y = r.y + r.height - fr.footPad(sc, true) - button_h;
    const row = fr.slimRow(1, r.x + r.width / 2, button_y, sc, bw, button_h);
    const reach = kit.hit(row[0]);

    fr.slim(row[0], sc, "LEAVE ROOM", .{ .icon = .home, .key = if (keyed) (if (pad) "B" else "Esc") else "", .hover = kit.hovering(reach) }, 1);

    if (theme.press(theme.tag("raceleave", 0), reach)) action = .leave;

    if (net.wallNow() - phase_at > 0.6) {
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .leave;

        if (pads.find()) |id| {
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .leave;
        }
    }

    return action;
}

fn boardFor(finish_ms: u32) ?*const shared.profile.Board {
    const sort = shared.profile.Sort.ofRace(@tagName(shared.terrain.current)) orelse return null;
    const t = net.wallNow();
    const b = &leaderboard.board;
    const got = board_asks > 0 and leaderboard.state == .ready and b.sort == sort;
    const behind = finish_ms > 0 and (b.you_rank == 0 or b.you.value > finish_ms);
    const again = got and behind and board_asks < 4 and t - board_at > 1;

    if ((board_asks == 0 and t - phase_at > 0.3) or again) {
        leaderboard.fetch(sort, true);
        board_asks += 1;
        board_at = t;
    }

    return if (got and !behind) b else null;
}

fn millisText(buf: []u8, ms: u32) [:0]const u8 {
    var text: [24]u8 = undefined;

    return if (ms == 0) "--:--.---" else print(buf, "{s}", .{shared.profile.raceTime(&text, ms)});
}

fn rankedResults(pad: bool) Action {
    const sc = fr.scale();
    const u = fr.unit();
    const keyed = theme.view().keyed() or pad;
    const hd = fr.head(sc, "RANKED RACE", 34 * sc, 0);
    const button_h = fr.rowHeight();
    const row_h = 46 * sc;
    const time_h = 116 * sc;
    const foot_h = fr.footGap() + button_h + fr.footPad(sc, true);
    const again: fr.SlimItem = .{ .label = "RACE AGAIN", .key = if (pad) "A" else "Enter" };
    const leave: fr.SlimItem = .{ .label = "LEAVE", .key = if (pad) "B" else "Esc" };
    const bw = fr.slimWidth(sc, &.{ again, leave });
    const r = fr.middle(@max(760 * sc, 2 * bw + fr.slimGap(sc) + 28 * u), hd.content + time_h + row_h * 3 + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    const mid = r.x + r.width / 2;
    const e = entry(me);
    const finish_ms = if (e) |x| x.finish_ms else 0;
    const board = boardFor(finish_ms);
    const best = if (board) |b| finish_ms > 0 and b.you.value == finish_ms else false;
    const failed = leaderboard.state == .failed and board_asks > 0;
    const map_name: [:0]const u8 = if (shared.maps.get(shared.terrain.current)) |d| d.name else "";
    var time_buf: [32]u8 = undefined;
    var lap_buf: [32]u8 = undefined;
    var best_buf: [32]u8 = undefined;
    var place_buf: [32]u8 = undefined;
    var action: Action = .none;

    fr.dim(1);
    fr.card(r, sc, 1);

    const title_cy = r.y + hd.title_cy;
    const title_end = fr.title(left + u, title_cy, sc, "RANKED RACE", 1);
    const note_w = @min(fr.width(theme.bold, map_name, 18 * sc), right - title_end);

    fr.text(theme.bold, map_name, right - note_w, title_cy, 18 * sc, note_w + sc, kit.cream);
    fr.rule(left, right, r.y + hd.rule_y, sc, 1);

    const top = r.y + hd.content;

    if (finish_ms == 0 and net.wallNow() - phase_at < 1.5) {
        fr.centred(theme.bold, "Checking your time", mid, top + 58 * sc, 22 * sc, wide, kit.muted);
    } else if (finish_ms > 0) {
        fr.centred(theme.bold, millisText(&time_buf, finish_ms), mid, top + 38 * sc, 44 * sc, wide, if (best) kit.yellow else kit.cream);
        fr.centred(theme.bold, if (best) "New best time" else "Your time", mid, top + 86 * sc, 16 * sc, wide, if (best) kit.yellow else kit.muted);
    } else {
        fr.centred(theme.bold, "This run does not count", mid, top + 38 * sc, 26 * sc, wide, kit.cream);
        fr.centred(theme.body, "The connection dropped during the race", mid, top + 82 * sc, 16 * sc, wide, kit.muted);
    }

    const pending: [:0]const u8 = if (failed) "Not available right now" else "Loading";
    const rows = [_][2][:0]const u8{
        .{ "Best lap", if (e) |x| millisText(&lap_buf, x.best_ms) else "--:--.---" },
        .{ "Best time", if (board) |b| (if (b.you_rank > 0) millisText(&best_buf, b.you.value) else "None yet") else pending },
        .{ "Place", if (board) |b| (if (b.you_rank > 0) print(&place_buf, "{d} of {d}", .{ b.you_rank, b.total }) else "Not ranked yet") else pending },
    };

    for (rows, 0..) |line, i| {
        const row: rl.Rectangle = .{ .x = left, .y = top + time_h + row_h * @as(f32, @floatFromInt(i)), .width = wide, .height = row_h };
        const cy = row.y + row_h / 2;
        const value_w = @min(fr.width(theme.bold, line[1], 18 * sc), wide * 0.6);

        if (i % 2 == 0) fr.stripe(row, sc, 1);

        fr.text(theme.body, line[0], left + 24 * sc, cy, 18 * sc, wide * 0.35, kit.muted);
        fr.text(theme.bold, line[1], right - 24 * sc - value_w, cy, 18 * sc, value_w + sc, kit.cream);
    }

    const row = fr.slimRow(2, mid, r.y + r.height - fr.footPad(sc, true) - button_h, sc, bw, button_h);
    const reach = [_]rl.Rectangle{ kit.hit(row[0]), kit.hit(row[1]) };

    fr.slim(row[0], sc, again.label, .{ .icon = .rotate, .key = if (keyed) again.key else "", .primary = true, .hover = kit.hovering(reach[0]) }, if (ready) 0.45 else 1);
    fr.slim(row[1], sc, leave.label, .{ .icon = .home, .key = if (keyed) leave.key else "", .hover = kit.hovering(reach[1]) }, 1);

    var restart_now = theme.press(theme.tag("rankagain", 0), reach[0]);

    if (theme.press(theme.tag("rankleave", 0), reach[1])) action = .leave;

    if (net.wallNow() - phase_at > 0.6) {
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .leave;
        if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER)) restart_now = true;

        if (pads.find()) |id| {
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .leave;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) restart_now = true;
        }
    }

    if (restart_now and action == .none and !ready) {
        ready = true;
        audio.ui(.toast);
    }

    return action;
}

pub fn capture() void {
    const dir = std.c.getenv("DF_RACESHOTS") orelse return;

    if (!have) return;

    const pid: i64 = if (@import("builtin").os.tag == .windows) std.os.windows.GetCurrentProcessId() else std.c.getpid();
    const s = &latest;
    const in_phase: f64 = net.wallNow() - phase_at;
    const plan = [_]struct { phase: rr.Phase, after: f64, name: []const u8 }{
        .{ .phase = .lobby, .after = 1.2, .name = "lobby" },
        .{ .phase = .countdown, .after = 1.5, .name = "countdown" },
        .{ .phase = .running, .after = 9, .name = "running" },
        .{ .phase = .running, .after = 20, .name = "racing" },
        .{ .phase = .results, .after = 2.5, .name = "results" },
    };

    if (!watch_shot and watching() and s.phase == .running and in_phase > 4) {
        var wbuf: [512]u8 = undefined;
        const wpath = print(&wbuf, "{s}/race-{d}-watching.png", .{ std.mem.sliceTo(dir, 0), pid });

        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(wpath.ptr);
        log("shot {s}", .{wpath});
        watch_shot = true;
    }

    while (rules.ranked and shots_taken < plan.len and @backingInt(plan[shots_taken].phase) < @backingInt(s.phase)) shots_taken += 1;

    if (shots_taken >= plan.len) return;

    const next = plan[shots_taken];

    if (s.phase != next.phase or in_phase < next.after) return;

    var buf: [512]u8 = undefined;
    const path = print(&buf, "{s}/race-{d}-{s}.png", .{ std.mem.sliceTo(dir, 0), pid, next.name });

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(path.ptr);
    log("shot {s}", .{path});
    shots_taken += 1;

    if (shots_taken == plan.len and std.c.getenv("DF_RACEEXIT") != null) {
        net.leave();
        std.c.exit(0);
    }
}

pub fn human(li: usize) bool {
    if (!active or !have) return false;

    const c = latest.find(@intCast(rr.localIndex(li, me))) orelse return false;

    return c.flags & rr.CarFlag.bot == 0;
}
