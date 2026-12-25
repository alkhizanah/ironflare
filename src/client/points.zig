const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");

const math = shared.math;
const team = shared.team;
const nav = shared.nav;
const rules = shared.points;
const places = shared.pointplaces;
const pointmatch = shared.pointmatch;
const botmind = shared.botmind;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const you = game_mod.you;

pub const Duty = pointmatch.Duty;
pub const Sound = enum { opened, taken, lost, contested, overtime, won, beaten, tick };

const call_s: f32 = 2.4;
const idle_push: f32 = 1.5;
const stray: f32 = 1;
const contest_gap_s: f32 = 12;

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
pub var m: pointmatch.Match = .{};
pub var call: Call = .{};
pub var sound: ?Sound = null;

var round: u8 = 0;
var fought_at: f32 = -contest_gap_s;
var lanes: nav.Pool(pointmatch.lanes) = .{ .per_field = 1500, .per_tick = 1500 };
var pilot_mind: botmind.Mind = .{};
var pilot_way: ?Vec3 = null;
var pilot_way_t: f32 = 0;
var pilot_fire = false;
var wired = false;
var known = false;
var built: usize = 0;
var landing: ?Vec3 = null;

pub fn active() bool {
    return on and wired == game_mod.online;
}

pub fn playing(g: *const Game) bool {
    if (!active() or g.racing) return false;

    return if (wired) m.state.phase != .over else g.match_phase == .live;
}

pub fn mine() u8 {
    return team.of(game_mod.my_slot);
}

pub fn attackersFor(match: u8) u8 {
    return (first orelse mine()) ^ (match & 1);
}

pub fn start() void {
    m.start(mode, attackersFor(round));
    round +%= 1;
    fresh();
}

fn fresh() void {
    call = .{};
    fought_at = -contest_gap_s;
    sound = null;
    pilot_mind = botmind.Mind.init(you);
    pilot_way = null;
    pilot_fire = false;
}

pub fn resetRounds() void {
    round = 0;
}

pub fn seat(side: u8) Vec3 {
    if (wired) if (landing) |at| return at;

    return m.seat(side);
}

pub fn facing(from: Vec3) f32 {
    return m.facing(from);
}

pub fn spawned(slot: usize) void {
    m.spawned(slot);
}

pub fn safe(slot: usize) bool {
    return active() and m.safe(slot);
}

pub fn back(slot: usize, down: f32) bool {
    return m.back(slot, down);
}

pub fn wait() f32 {
    return m.state.wait(mine());
}

fn shout(text: [:0]const u8, side: ?u8, noise: Sound) void {
    call = .{ .text = text, .side = side, .left = call_s };
    sound = noise;
}

const Crowd = struct { on: [2]u8 = .{ 0, 0 }, home: [2]u8 = .{ 0, 0 } };

fn crowd(g: *const Game) Crowd {
    var n: Crowd = .{};

    if (g.dead <= 0) {
        n.on[mine()] += @intFromBool(m.zone.holds(g.player.pos));
        n.home[mine()] += @intFromBool(m.nearHome(you, g.player.pos));
    }

    for (g.bots.items, 0..) |b, i| {
        if (i >= you or !b.alive()) continue;

        n.on[team.of(@intCast(i))] += @intFromBool(m.zone.holds(b.body.pos));
        n.home[team.of(@intCast(i))] += @intFromBool(m.nearHome(i, b.body.pos));
    }

    return n;
}

pub fn tick(g: *Game, dt: f32) void {
    call.left = @max(0, call.left - dt);
    m.ready(shared.world.pieces);

    const n = crowd(g);
    const left = m.state.prepare;

    announce(m.step(dt, n.on, n.home), left);

    g.score = m.state.score();

    if (m.state.held(mine())) keepIn(g);
}

fn announce(ev: rules.Events, left: f32) void {
    const s = &m.state;

    if (s.phase == .prepare and left > 0 and left <= 3 and @floor(left) != @floor(s.prepare)) sound = .tick;

    if (ev.taken) |side| {
        shout(if (side == mine()) "POINT TAKEN" else "POINT LOST", side, if (side == mine()) .taken else .lost);
    } else if (ev.overtime) {
        shout("OVERTIME", null, .overtime);
    } else if (ev.contested and call.left <= 0 and m.clock - fought_at > contest_gap_s) {
        shout("CONTESTED", null, .contested);
        fought_at = m.clock;
    } else if (ev.opened) {
        shout(if (mode == .hill) "TAKE THE HILL" else if (s.attackers == mine()) "ATTACK" else "DEFEND", mine(), .opened);
    }

    if (ev.won) sound = if (s.winner == mine()) .won else .beaten;
}

pub fn enter(play: ?rules.Mode) void {
    leave();

    const picked = play orelse {
        on = false;

        return;
    };

    wired = true;
    on = true;
    mode = picked;
    m.start(picked, 0);
    known = false;
    built = 0;
    auto = std.c.getenv("DF_POINTSAUTO") != null;
    fresh();
}

pub fn leave() void {
    if (!wired) return;

    wired = false;
    on = false;
    landing = null;
}

pub fn hear(told: ?rules.State) void {
    if (!wired) return;

    const s = told orelse return;
    const was = m.state;
    const again = was.phase == .over and s.phase != .over;
    const moved = again or s.active != was.active or s.attackers != was.attackers;
    const first_time = !known;

    m.state = s;
    known = true;

    if (again) {
        m.clock = 0;
        fresh();
    }

    if (moved and s.phase != .over) m.settle();

    if (!first_time) announce(rules.between(was, s), was.prepare);
}

pub fn pass(g: *Game, dt: f32) void {
    if (!wired) return;

    const pieces = shared.world.pieces;

    if (built != @intFromPtr(pieces.ptr)) {
        built = @intFromPtr(pieces.ptr);
        m.settle();
    }

    if (auto) {
        nav.prepare(pieces, shared.terrain.play - 4);
        m.ready(pieces);
    }

    m.clock += dt;
    call.left = @max(0, call.left - dt);
    g.score = m.state.score();

    if (m.state.held(mine())) keepIn(g);
}

pub fn land(at: Vec3) void {
    if (wired) landing = at;
}

pub fn wake(g: *Game, alive: bool) void {
    if (!active() or g.dead <= 0) return;

    g.dead = if (alive) @min(g.dead, 0.001) else @max(g.dead, 0.2);
    g.banner = if (alive) 0 else @max(g.banner, 0.5);
}

pub fn roomLine() ?[:0]const u8 {
    if (!wired) return null;

    return if (mode == .hill) "King of the Hill, 5v5" else "Control Points, 5v5";
}

pub fn finished() bool {
    return m.state.phase == .over;
}

pub fn verdict() ?[:0]const u8 {
    if (!active()) return null;

    const side = m.state.winner orelse return null;

    return if (side == mine()) "BLUE TEAM WINS" else "RED TEAM WINS";
}

fn keepIn(g: *Game) void {
    if (g.dead > 0 or !m.strays(game_mod.my_slot, g.player.pos, stray)) return;

    g.player.pos = seat(mine());
    g.player.vel = .{};
    g.prev_pos = g.player.pos;
}

pub fn drive(g: *Game, c: *game_mod.Controls) void {
    if (!playing(g)) return;

    if (auto) pilot(g, c);

    if (!m.state.held(mine())) return;

    c.jetpack = false;

    const ahead = math.flatDir(g.yaw);
    const right = ahead.cross(math.up);
    const way = ahead.scale(c.forward).add(right.scale(c.right));
    const off = g.player.pos.sub(m.homes[mine()]);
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

    if (!m.state.held(mine())) return;

    c.fire_down = false;
    c.fire_pressed = false;
    c.grenade = false;
    c.fireball = false;
}

pub fn sight(list: []const botmind.Other) []const botmind.Other {
    return if (m.state.phase == .prepare) list[0..0] else list;
}

pub fn order(mind: *botmind.Mind, slot: usize, pos: Vec3) Duty {
    return m.order(mind, slot, if (slot == you) places.squad - 1 else pointmatch.rankOf(slot), pos);
}

pub fn field(d: Duty, pos: Vec3, frame: u64) ?*nav.Field {
    return m.field(&lanes, m.stage, d, pos, frame);
}

pub fn steer(mind: *botmind.Mind, d: Duty, slot: usize, pos: Vec3, yaw: *f32, route: ?Vec3, given: movement.Input, dt: f32) movement.Input {
    return m.steer(mind, d, slot, pos, yaw, route, given, dt);
}

pub const resting = pointmatch.resting;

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
        if (i >= shared.net.max_slots or i == game_mod.my_slot or !b.alive() or team.of(@intCast(i)) == mine() or n == foes.len) continue;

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

    if (field(d, pos, @intFromFloat(m.clock * 60))) |f| {
        if (pilot_way_t <= 0 or pilot_way == null or pilot_way.?.sub(pos).flatLength() < 0.7) {
            pilot_way = f.ahead(pos);
            pilot_way_t = 0.4;
        }
    } else pilot_way = null;

    const route: ?Vec3 = if (pilot_way) |w| .{ .x = w.x - pos.x, .z = w.z - pos.z } else null;
    const target: ?Vec3 = for (foes[0..n]) |foe| {
        if (foe.slot == pilot_mind.foe) break foe.center;
    } else null;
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

    m = .{ .mode = .push, .state = rules.State.init(.push, mine()) };

    try std.testing.expect(safe(3));

    m.state.phase = .live;
    m.clock = 12;
    m.born = @splat(9);

    try std.testing.expect(!safe(3));
}
