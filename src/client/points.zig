const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");

const math = shared.math;
const team = shared.team;
const nav = shared.nav;
const rules = shared.points;
const places = shared.pointplaces;
const crew = shared.pointsbot;
const botmind = shared.botmind;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const you = game_mod.you;

pub const Duty = crew.Duty;
pub const Sound = enum { opened, taken, lost, contested, overtime, won, beaten, tick };

const guard_s: f32 = 2;
const call_s: f32 = 2.4;
const idle_push: f32 = 1.5;
const stray: f32 = 1;
const contest_gap_s: f32 = 12;
const home_reach: f32 = 11;

pub const Call = struct {
    text: [:0]const u8 = "",
    side: ?u8 = null,
    left: f32 = 0,
};

pub var on = false;
pub var mode: rules.Mode = .hill;
pub var auto = false;
pub var ghost = false;
pub var first: ?u8 = null;
pub var state: rules.State = .{};
pub var zone: rules.Zone = .{ .at = .{}, .radius = 1 };
pub var stage: u32 = 0;
pub var call: Call = .{};
pub var sound: ?Sound = null;
pub var clock: f32 = 0;

var round: u8 = 0;
var homes: [2]Vec3 = @splat(.{});
var sits: [2][places.squad]Vec3 = @splat(@splat(.{}));
var turn: [2]u8 = .{ 0, 0 };
var plan: crew.Plan = .{};
var planned = false;
var fought_at: f32 = -contest_gap_s;
var lanes: nav.Pool(crew.lanes) = .{ .per_field = 1500, .per_tick = 1500 };
var born: [shared.net.max_slots]f32 = @splat(-guard_s);
var muster: crew.Muster = .{};
var pilot_mind: botmind.Mind = .{};
var pilot_way: ?Vec3 = null;
var pilot_way_t: f32 = 0;
var pilot_fire = false;

pub fn active() bool {
    return on and !game_mod.online;
}

pub fn playing(g: *const Game) bool {
    return active() and !g.racing and g.match_phase == .live;
}

pub fn mine() u8 {
    return team.of(you);
}

pub fn attackersFor(match: u8) u8 {
    return (first orelse mine()) ^ (match & 1);
}

pub fn start() void {
    state = rules.State.init(mode, attackersFor(round));
    round +%= 1;
    clock = 0;
    call = .{};
    fought_at = -contest_gap_s;
    sound = null;
    turn = .{ 0, 0 };
    muster = .{};
    born = @splat(-guard_s);
    pilot_mind = botmind.Mind.init(you);
    pilot_way = null;
    pilot_fire = false;

    settle();
}

pub fn resetRounds() void {
    round = 0;
}

fn settle() void {
    const at = state.active;

    zone = places.zone(mode, at);
    homes[state.attackers] = places.home(mode, at, .attack);
    homes[state.defenders()] = places.home(mode, at, .defend);

    for (&sits, homes) |*s, h| s.* = places.seats(h);

    planned = false;
    stage +%= 1;
}

pub fn seat(side: u8) Vec3 {
    const i = turn[side & 1];

    turn[side & 1] = (i + 1) % places.squad;

    return sits[side & 1][i];
}

pub fn facing(from: Vec3) f32 {
    return std.math.atan2(zone.at.x - from.x, zone.at.z - from.z);
}

pub fn spawned(slot: usize) void {
    if (slot < born.len) born[slot] = clock;
}

pub fn safe(slot: usize) bool {
    if (!active()) return false;
    if (state.phase == .prepare) return true;

    return slot < born.len and clock - born[slot] < guard_s;
}

pub fn back(slot: usize, down: f32) bool {
    return state.fired[team.of(@intCast(slot))] and down >= state.rules().down_s - 0.05;
}

pub fn wait() f32 {
    return state.wait(mine());
}

fn shout(text: [:0]const u8, side: ?u8, noise: Sound) void {
    call = .{ .text = text, .side = side, .left = call_s };
    sound = noise;
}

fn nearHome(slot: usize, pos: Vec3) bool {
    return pos.sub(homes[team.of(@intCast(slot))]).flatLength() < home_reach;
}

fn atHome(g: *const Game) [2]u8 {
    var n: [2]u8 = .{ 0, 0 };

    if (g.dead <= 0 and nearHome(you, g.player.pos)) n[mine()] += 1;

    for (g.bots.items, 0..) |b, i| {
        if (i < you and b.alive() and nearHome(i, b.body.pos)) n[team.of(@intCast(i))] += 1;
    }

    return n;
}

fn count(g: *const Game) [2]u8 {
    var here: [2]u8 = .{ 0, 0 };

    if (g.dead <= 0 and zone.holds(g.player.pos)) here[mine()] += 1;

    for (g.bots.items, 0..) |b, i| {
        if (i < you and b.alive() and zone.holds(b.body.pos)) here[team.of(@intCast(i))] += 1;
    }

    return here;
}

pub fn tick(g: *Game, dt: f32) void {
    clock += dt;
    call.left = @max(0, call.left - dt);

    if (!planned and nav.ready()) {
        plan = crew.Plan.make(shared.world.pieces, zone, homes);
        planned = true;
    }

    const left = state.prepare;
    const ev = state.step(dt, count(g));

    muster.update(atHome(g), dt);

    if (state.phase == .prepare and left > 0 and left <= 3 and @floor(left) != @floor(state.prepare)) sound = .tick;

    if (ev.taken) |side| {
        shout(if (side == mine()) "POINT TAKEN" else "POINT LOST", side, if (side == mine()) .taken else .lost);

        if (mode == .push and state.phase == .live) settle();
    } else if (ev.overtime) {
        shout("OVERTIME", null, .overtime);
    } else if (ev.contested and call.left <= 0 and clock - fought_at > contest_gap_s) {
        shout("CONTESTED", null, .contested);
        fought_at = clock;
    } else if (ev.opened) {
        shout(if (mode == .hill) "TAKE THE HILL" else if (state.attackers == mine()) "ATTACK" else "DEFEND", mine(), .opened);
    }

    if (ev.won) sound = if (state.winner == mine()) .won else .beaten;

    g.score = state.score();

    if (state.held(mine())) keepIn(g);
}

pub fn finished() bool {
    return state.phase == .over;
}

pub fn verdict() ?[:0]const u8 {
    if (!active()) return null;

    const side = state.winner orelse return null;

    return if (side == mine()) "BLUE TEAM WINS" else "RED TEAM WINS";
}

fn keepIn(g: *Game) void {
    const off = g.player.pos.sub(homes[mine()]).flatLength();

    if (g.dead > 0 or off < places.pen + stray) return;

    g.player.pos = seat(mine());
    g.player.vel = .{};
    g.prev_pos = g.player.pos;
}

pub fn drive(g: *Game, c: *game_mod.Controls) void {
    if (!playing(g)) return;

    if (auto) pilot(g, c);

    if (!state.held(mine())) return;

    c.jetpack = false;

    const ahead = math.flatDir(g.yaw);
    const right = ahead.cross(math.up);
    const way = ahead.scale(c.forward).add(right.scale(c.right));
    const off = g.player.pos.sub(homes[mine()]);
    const far = off.flatLength();

    if (far < places.pen - 1) return;

    const out: Vec3 = .{ .x = off.x / far, .z = off.z / far };
    const leaving = way.dot(out);

    if (leaving <= 0) return;

    const kept = way.sub(out.scale(leaving));

    c.forward = kept.dot(ahead);
    c.right = kept.dot(right);
    c.jump = false;
}

pub fn filter(g: *const Game, c: *game_mod.Controls) void {
    if (!playing(g)) return;

    if (auto) {
        c.fire_down = pilot_fire;
        c.fire_pressed = pilot_fire;
        c.reload = false;
    }

    if (!state.held(mine())) return;

    c.fire_down = false;
    c.fire_pressed = false;
    c.grenade = false;
    c.fireball = false;
}

pub fn sight(list: []const botmind.Other) []const botmind.Other {
    return if (state.phase == .prepare) list[0..0] else list;
}

pub fn order(m: *botmind.Mind, slot: usize, pos: Vec3) Duty {
    if (!planned) return .{ .spot = pos, .stay = true };

    const side = team.of(@intCast(slot));
    const rank: u8 = if (slot == you) places.squad - 1 else @intCast(slot / 2 % places.squad);
    const d = crew.duty(&state, &plan, side, rank, pos, !muster.go[side] and nearHome(slot, pos), clock);

    crew.direct(m, d, &plan, side, pos);

    return d;
}

pub fn field(d: Duty, pos: Vec3, frame: u64) ?*nav.Field {
    if (!planned) return null;

    const lane = crew.direction(d, &plan, pos) orelse return null;

    return lanes.get(stage *% crew.lanes +% lane, nav.goalFor(plan.lane(lane)), frame);
}

pub fn steer(m: *botmind.Mind, d: Duty, slot: usize, pos: Vec3, yaw: *f32, route: ?Vec3, given: movement.Input, dt: f32) movement.Input {
    if (!planned) return .{ .yaw = yaw.* };

    if (m.mode == .roam and crew.arrived(d, pos)) {
        crew.watch(m, &plan, team.of(@intCast(slot)), yaw, clock, dt);

        return .{ .yaw = yaw.* };
    }

    var in = given;

    in.yaw = yaw.*;

    return crew.press(m, d, &plan, pos, route, in);
}

pub fn resting(m: *const botmind.Mind, d: Duty, pos: Vec3) bool {
    return m.mode == .roam and crew.arrived(d, pos);
}

fn pilot(g: *Game, c: *game_mod.Controls) void {
    const dt = 1.0 / 60.0;

    pilot_fire = false;
    c.* = .{};

    if (g.dead > 0) {
        pilot_mind.respawn();

        return;
    }

    var foes: [places.squad]botmind.Other = undefined;
    var n: usize = 0;

    for (g.bots.items, 0..) |b, i| {
        if (i >= you or !b.alive() or team.of(@intCast(i)) == mine() or n == foes.len) continue;

        foes[n] = .{ .slot = @intCast(i), .center = b.body.center(), .look = math.flatDir(b.yaw), .hp = b.hp / b.max_hp, .loud = b.mind.isLoud() };
        n += 1;
    }

    const held = g.arsenal.held();
    const pos = g.player.pos;
    const eye = g.player.eye();
    const me: botmind.Me = .{ .slot = you, .pos = pos, .eye = eye, .yaw = g.yaw, .hp = g.hp / 100, .hurt = g.since_hurt, .attacker = botmind.none, .spec = g.arsenal.spec(), .mag = held.mag, .reloading = g.arsenal.reloading > 0 };
    const rng = g.prng.random();

    pilot_mind.update(me, sight(foes[0..n]), shared.world.pieces, rng, dt);

    const d = order(&pilot_mind, you, pos);

    pilot_way_t -= dt;

    if (field(d, pos, @intFromFloat(clock * 60))) |f| {
        if (pilot_way_t <= 0 or pilot_way == null or pilot_way.?.sub(pos).flatLength() < 0.7) {
            pilot_way = f.ahead(pos);
            pilot_way_t = 0.4;
        }
    } else pilot_way = null;

    const route: ?Vec3 = if (pilot_way) |w| .{ .x = w.x - pos.x, .z = w.z - pos.z } else null;
    const target = if (pilot_mind.foe < you) g.foeAt(pilot_mind.foe) else null;
    const seen = if (target) |t| t.distance(eye) < 70 and movement.raycast(shared.world.pieces, eye, t.sub(eye).normalize(), t.distance(eye) - 0.5) == null else false;
    var in = pilot_mind.steer(me, &g.yaw, &g.pitch, if (seen) target else null, route, dt, rng);

    in = steer(&pilot_mind, d, you, pos, &g.yaw, route, in, dt);

    c.forward = in.forward;
    c.right = in.right;
    c.jump = in.jump or (g.player.vel.flatLength() < 0.4 and @abs(in.forward) + @abs(in.right) > idle_push * 0.5);
    c.sprint = in.sprint;
    pilot_fire = seen and pilot_mind.aim;
}

test "points alternate who attacks and hold spawns safe while preparing" {
    try std.testing.expectEqual(mine(), attackersFor(0));
    try std.testing.expectEqual(1 - mine(), attackersFor(1));

    on = true;

    defer on = false;

    state = rules.State.init(.push, mine());

    try std.testing.expect(safe(3));

    state.phase = .live;
    clock = 10;
    born = @splat(9);

    try std.testing.expect(safe(3));

    clock = 12;

    try std.testing.expect(!safe(3));
}
