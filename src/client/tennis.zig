const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const parry = @import("parry.zig");
const touch = @import("touch.zig");

const math = shared.math;
const movement = shared.movement;
const world = shared.world;
const rules = shared.parry;
const team = shared.team;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Projectile = game_mod.Projectile;

pub const half_length: f32 = 13;
pub var half_width: f32 = widths[0];
pub const net_height: f32 = 1.55;
pub const net_drop: f32 = 0.76;
pub const short_line: f32 = 0.295;
pub const long_line: f32 = 0.885;
pub const single_line: f32 = 0.85;
pub const goal: u16 = 7;
pub const ball_radius: f32 = 0.24;

const gravity: f32 = 14;
const drag: f32 = 1.15;
const serve_wait: f32 = 1.6;
const point_wait: f32 = 1.7;
const reach: f32 = 2.7;
const slowest: f32 = 1.75;
const quickest: f32 = 0.95;
const quicken: f32 = 0.955;
const blast: f32 = 4.5;
const inset: f32 = 1.3;
const widths = [_]f32{ 8, 6.5, 5 };
const near_net: f32 = 2.2;
const near_side: f32 = 0.6;
const net_room: f32 = 0.35;
const roughest: f32 = 0.5;
const headroom: f32 = 11;
const stride: f32 = 4;
const turns = 6;

pub const floor_across = 8;
pub const floor_along = 14;

pub const Court = struct {
    at: Vec3 = .{},
    along: Vec3 = .{ .z = 1 },
    across: Vec3 = .{ .x = 1 },

    pub fn spot(c: Court, x: f32, z: f32) Vec3 {
        return c.at.add(c.across.scale(x)).add(c.along.scale(z));
    }

    pub fn local(c: Court, p: Vec3) [2]f32 {
        const d = p.sub(c.at);

        return .{ d.dot(c.across), d.dot(c.along) };
    }

    pub fn sideOf(c: Court, p: Vec3) u8 {
        return if (c.local(p)[1] < 0) 0 else 1;
    }

    pub fn holds(c: Court, p: Vec3) bool {
        const l = c.local(p);

        return @abs(l[0]) <= half_width and @abs(l[1]) <= half_length;
    }
};

pub const Phase = enum { serve, rally, point };

pub const Shot = enum { drive, lob, drop, smash };
pub const Grade = enum { perfect, good, early, late };

const meet_depth: f32 = 1.35;
const dwell: f32 = 0.035;
const again_s: f32 = 0.1;
const ready_s: f32 = 0.15;
const early_click_s: f32 = 0.15;
const perfect_s: f32 = 0.055;
const good_s: f32 = 0.12;
const touch_ease: f32 = 1.35;
const lob_s: f32 = 2.2;
const drop_s: f32 = 1.3;
const meet_up: f32 = 1.6;
const toss_off: f32 = 0.42;
const toss_s: f32 = 0.16;
const serve_short: f32 = 4.8;
const serve_deep: f32 = 10;
const idle_wait: f32 = 5;
const serve_think: f32 = 0.35;
pub const call_s: f32 = 0.9;

pub const Strike = struct {
    active: bool = false,
    by: u8 = 0,
    t: f32 = 0,
    span: f32 = 0.08,
    err: f32 = 0,
    from: Vec3 = .{},
    spot: Vec3 = .{},
};

pub const State = struct {
    strike: Strike = .{},
    own_spot: Vec3 = .{ .x = 0.1, .z = 1 },
    own_age: f32 = 9,
    lift: f32 = 0,
    lean: f32 = 0,
    hit_by: usize = 255,
    hit_at: Vec3 = .{},
    hit_age: f32 = 9,
    pressing: bool = false,
    clicked: ?Shot = null,
    click_t: f32 = 0,
    serve_now: bool = false,
    swing_now: bool = false,
    drew: Shot = .drive,
    power: f32 = 0,
    inside: f32 = 0,
    grade: Grade = .good,
    call_t: f32 = 9,
    said: [:0]const u8 = "",
    kmh: f32 = 0,
    shot: Shot = .drive,
    force: f32 = 0,
    weak: bool = false,
    stand: Vec3 = .{},
    tossing: bool = false,
    toss_t: f32 = 0,
    slip: f32 = 0,
    court: Court = .{},
    phase: Phase = .serve,
    wait: f32 = serve_wait,
    server: u8 = 0,
    hitter: u8 = 0,
    hits: u16 = 0,
    best: u16 = 0,
    landing: Vec3 = .{},
    due: f32 = 0,
    flight: f32 = 1,
    winner: u8 = 0,
    chaser: [2]u8 = @splat(0),
    asked: bool = false,
    whiff: bool = false,
};

pub var on = false;
pub var auto = false;
pub var duel = false;
pub var state: State = .{};
pub var spread: f32 = 0;
var found_court: Court = .{};
var court_map: ?shared.terrain.Map = null;
var court_duel = false;
var floor: [floor_along + 1][floor_across + 1]f32 = @splat(@splat(0));

pub fn active() bool {
    return on and !game_mod.online;
}

pub fn teamSize() usize {
    return if (duel) 1 else 3;
}

pub fn playing(g: *const Game) bool {
    return active() and !g.racing and g.match_phase == .live;
}

fn sign(side: u8) f32 {
    return if (side == 0) -1 else 1;
}

pub fn home(slot: u8) Vec3 {
    const row: f32 = @floatFromInt(slot / 2 % 3);
    const mine = slot == game_mod.you;
    const out = half_width * 0.575;
    const x: f32 = if (mine or duel) 0 else if (row == 0) -out else if (row == 1) out else 0;
    const z: f32 = if (mine or duel) 9.2 else if (row == 2) 9.6 else 6.6;

    return state.court.spot(x, z * sign(team.of(slot)));
}

pub fn facing(side: u8) f32 {
    const way = state.court.along.scale(-sign(side));

    return std.math.atan2(way.x, way.z);
}

fn floorAt(x: f32, z: f32, near: f32) ?f32 {
    const top = near + 6;
    const down = movement.raycast(world.pieces, .{ .x = x, .y = top, .z = z }, .{ .y = -1 }, 12) orelse return null;

    return top - down.t;
}

fn rough(court: Court, limit: f32) ?struct { spread: f32, mean: f32 } {
    var low: f32 = 1e9;
    var high: f32 = -1e9;
    var sum: f32 = 0;
    var n: f32 = 0;

    for (0..5) |i| {
        for (0..7) |j| {
            const x = (@as(f32, @floatFromInt(i)) / 2 - 1) * (half_width + 1);
            const z = (@as(f32, @floatFromInt(j)) / 3 - 1) * (half_length + 1);
            const p = court.spot(x, z);
            const y = floorAt(p.x, p.z, court.at.y) orelse return null;

            if (wet(p.x, p.z, y)) return null;

            low = @min(low, y);
            high = @max(high, y);
            sum += y;
            n += 1;

            if (high - low > limit) return null;
            if (movement.raycast(world.pieces, .{ .x = p.x, .y = y + 0.4, .z = p.z }, math.up, headroom) != null) return null;
        }
    }

    const mean = sum / n;

    for (0..5) |i| {
        const x = (@as(f32, @floatFromInt(i)) / 2 - 1) * half_width;

        for ([_]f32{ 0.6, 1.6 }) |up| {
            const from = court.spot(x, -half_length).add(.{ .y = mean - court.at.y + up });

            if (movement.raycast(world.pieces, from, court.along, half_length * 2) != null) return null;
        }
    }

    for (0..7) |j| {
        const z = (@as(f32, @floatFromInt(j)) / 3 - 1) * half_length;
        const from = court.spot(-half_width, z).add(.{ .y = mean - court.at.y + 1 });

        if (movement.raycast(world.pieces, from, court.across, half_width * 2) != null) return null;
    }

    return .{ .spread = high - low, .mean = mean };
}

fn measure(court: Court) void {
    for (&floor, 0..) |*row, j| {
        for (row, 0..) |*y, i| {
            const p = floorSpot(court, i, j);

            y.* = floorAt(p.x, p.z, court.at.y) orelse court.at.y;
        }
    }
}

pub fn ground(x: f32, z: f32) Vec3 {
    const u = std.math.clamp((x / half_width + 1) / 2 * floor_across, 0, floor_across - 0.001);
    const v = std.math.clamp((z / half_length + 1) / 2 * floor_along, 0, floor_along - 0.001);
    const i: usize = @intFromFloat(u);
    const j: usize = @intFromFloat(v);
    const fu = u - @floor(u);
    const fv = v - @floor(v);

    return corner(i, j).lerp(corner(i + 1, j), fu).lerp(corner(i, j + 1).lerp(corner(i + 1, j + 1), fu), fv);
}

fn floorSpot(court: Court, i: usize, j: usize) Vec3 {
    const x = (@as(f32, @floatFromInt(i)) / floor_across * 2 - 1) * half_width;
    const z = (@as(f32, @floatFromInt(j)) / floor_along * 2 - 1) * half_length;

    return court.spot(x, z);
}

pub fn corner(i: usize, j: usize) Vec3 {
    const p = floorSpot(state.court, i, j);

    return .{ .x = p.x, .y = floor[j][i], .z = p.z };
}

fn wet(x: f32, z: f32, y: f32) bool {
    return if (shared.terrain.waterSurface(x, z)) |w| w > y - 0.3 else false;
}

const Search = struct {
    best: ?Court = null,
    least: f32,

    fn look(s: *Search, x: f32, z: f32, near: f32) void {
        const y = floorAt(x, z, near) orelse return;

        if (wet(x, z, y)) return;

        for (0..turns) |t| {
            const along = math.flatDir(@as(f32, @floatFromInt(t)) / turns * std.math.pi);
            const court: Court = .{ .at = .{ .x = x, .y = y, .z = z }, .along = along, .across = math.up.cross(along).normalize() };
            const found = rough(court, s.least) orelse continue;

            s.least = found.spread;
            s.best = court;
            s.best.?.at.y = found.mean;

            if (s.done()) return;
        }
    }

    fn done(s: Search) bool {
        return s.least < 0.03;
    }
};

pub fn findCourt(limit: f32) ?Court {
    var s: Search = .{ .least = limit };

    for (world.spawns) |p| {
        s.look(p.x, p.z, p.y);

        if (s.done()) break;
    }

    const steps: i32 = @intFromFloat((shared.terrain.play - half_length) / stride);
    var ring: i32 = 0;

    while (ring <= steps and !s.done()) : (ring += 1) {
        var i = -ring;

        while (i <= ring) : (i += 1) {
            var j = -ring;

            while (j <= ring) : (j += if (@abs(i) == ring or ring == 0) 1 else 2 * ring) {
                const x = @as(f32, @floatFromInt(i)) * stride;
                const z = @as(f32, @floatFromInt(j)) * stride;

                s.look(x, z, shared.terrain.height(x, z));

                if (s.done()) break;
            }

            if (s.done()) break;
        }
    }

    spread = s.least;

    return s.best;
}

fn widestCourt() ?Court {
    for ([_]f32{ roughest, 1.5, 3 }) |limit| {
        for (if (duel) widths[widths.len - 1 ..] else &widths) |w| {
            half_width = w;

            if (findCourt(limit)) |c| return c;
        }
    }

    half_width = if (duel) widths[widths.len - 1] else widths[0];

    return null;
}

pub fn start(g: *Game) void {
    const map = shared.terrain.current;

    if (court_map != map or court_duel != duel) {
        found_court = widestCourt() orelse .{ .at = .{ .y = shared.terrain.height(0, 0) } };
        court_map = map;
        court_duel = duel;
        measure(found_court);
    }

    state = .{ .court = found_court, .server = if (auto) team.of(game_mod.you) else if (g.rand() < 0.5) 0 else 1 };
}

pub fn flightTime(hits: u16) f32 {
    return @max(quickest, slowest * std.math.pow(f32, quicken, @floatFromInt(hits)));
}

fn carryOf(seconds: f32) f32 {
    return (1 - @exp(-drag * seconds)) / drag;
}

pub fn arc(from: Vec3, to: Vec3, seconds: f32) Vec3 {
    const d = to.sub(from);
    const k = carryOf(seconds);

    return .{ .x = d.x / k, .y = (d.y + gravity / drag * (seconds - k)) / k, .z = d.z / k };
}

fn moved(vel: Vec3, seconds: f32) Vec3 {
    const k = carryOf(seconds);

    return .{ .x = vel.x * k, .y = vel.y * k - gravity / drag * (seconds - k), .z = vel.z * k };
}

fn slowing(vel: Vec3, seconds: f32) Vec3 {
    const k = @exp(-drag * seconds);

    return .{ .x = vel.x * k, .y = (vel.y + gravity / drag) * k - gravity / drag, .z = vel.z * k };
}

fn clearsNet(from: Vec3, to: Vec3, seconds: f32) bool {
    const c = state.court;
    const a = c.local(from)[1];
    const b = c.local(to)[1];

    if (a * b >= 0) return true;

    const t = -@log(1 - drag * carryOf(seconds) * a / (a - b)) / drag;

    return from.y + moved(arc(from, to, seconds), t).y > c.at.y + net_height + net_room;
}

fn clearTime(from: Vec3, to: Vec3, base: f32) f32 {
    var t = base;

    for (0..24) |_| {
        if (clearsNet(from, to, t)) break;

        t += 0.06;
    }

    return t;
}

fn flightOf(shot: Shot, hits: u16, power: f32, grade: Grade) f32 {
    const timing: f32 = switch (grade) {
        .perfect => 0.88,
        .good => 1,
        .early, .late => 1.22,
    };

    return switch (shot) {
        .drive => @max(0.85, flightTime(hits) * (1.08 - 0.3 * power) * timing),
        .smash => @max(0.7, flightTime(hits) * (0.74 - 0.12 * power) * timing),
        .lob => lob_s - 0.15 * power,
        .drop => drop_s,
    };
}

fn standFor(from: Vec3, to: Vec3, seconds: f32) Vec3 {
    const vel = arc(from, to, seconds);
    var t = seconds;

    while (t > seconds * 0.3 and from.y + moved(vel, t).y < to.y + meet_up) t -= 1.0 / 120.0;

    const at = from.add(moved(vel, t));
    const flat: Vec3 = .{ .x = vel.x, .z = vel.z };

    return Vec3.add(.{ .x = at.x, .y = to.y, .z = at.z }, flat.normalize().scale(meet_depth));
}

const Plan = struct { to: Vec3, stand: Vec3, seconds: f32 };

fn planned(from: Vec3, want: Vec3, base: f32) Plan {
    const side = sign(state.court.sideOf(want));
    var to = want;
    var seconds = base;
    var stand = want;

    for (0..3) |_| {
        seconds = clearTime(from, to, base);
        stand = standFor(from, to, seconds);

        const at = state.court.local(stand);
        const land = state.court.local(to);
        const deep = @max(0, at[1] * side - (half_length - 0.4));
        const wide = @max(0, @abs(at[0]) - (half_width - 0.3)) * std.math.sign(at[0]);

        if (deep == 0 and wide == 0) break;

        to = state.court.spot(land[0] - wide, @max(near_net, land[1] * side - deep) * side);
    }

    return .{ .to = to, .stand = stand, .seconds = seconds };
}

fn send(p: *Projectile, want: Vec3, by: u8, shot: Shot, base: f32) void {
    const side = team.of(by);
    const plan = planned(p.pos, want, base);

    p.vel = arc(p.pos, plan.to, plan.seconds);
    p.owner = if (by == game_mod.you) game_mod.local_owner else by;
    p.live = true;
    p.boom = null;
    p.leg = 0;
    state.hitter = side;
    state.shot = shot;
    state.tossing = false;
    state.landing = plan.to;
    state.stand = plan.stand;
    state.due = plan.seconds;
    state.flight = plan.seconds;
    state.asked = false;
    state.whiff = false;
    state.inside = 0;
    state.phase = .rally;
}

fn ownerSlot(owner: u8) u8 {
    return if (owner == game_mod.local_owner) game_mod.you else owner;
}

fn within(x: f32, z: f32, side: u8) Vec3 {
    const wide = half_width - inset;

    return state.court.spot(std.math.clamp(x, -wide, wide), std.math.clamp(@abs(z), near_net, half_length - 3) * sign(side));
}

fn aimed(g: *const Game) Vec3 {
    const c = state.court;
    const from = c.local(g.player.pos);
    const way = math.flatDir(g.yaw);
    const x = way.dot(c.across);
    const z = way.dot(c.along);
    const other = 1 - team.of(game_mod.you);
    const ahead = z * sign(other);
    const deep = std.math.clamp(8.2 + g.pitch * 16, near_net, half_length - inset);

    if (ahead < 0.15) return within(from[0] + std.math.sign(x) * half_width, deep, other);

    return within(from[0] + x / ahead * (@abs(from[1]) + deep), deep, other);
}

fn ballOf(g: *Game) ?*Projectile {
    for (&g.projectiles.items) |*p| {
        if (p.active and p.ball) return p;
    }

    return null;
}

pub fn ball(g: *const Game) ?Projectile {
    for (g.projectiles.items) |p| {
        if (p.active and p.ball) return p;
    }

    return null;
}

fn botAim(g: *Game, side: u8, shot: Shot) Vec3 {
    const other = 1 - side;
    const x = (g.rand() - 0.5) * 2 * half_width;

    if (shot == .drop) return within(x, near_net + g.rand(), other);
    if (shot == .lob) return within(x, half_length - 3, other);

    if (other == team.of(game_mod.you) and g.rand() < 0.35) {
        const at = state.court.local(g.player.pos);

        return within(at[0] + (g.rand() - 0.5) * 5, @abs(at[1]) - 3 + (g.rand() - 0.5) * 3, other);
    }

    return within(x, 5 + g.rand() * 5, other);
}

fn floaty() bool {
    return state.phase == .rally and (state.shot == .lob or state.weak);
}

fn botShot(g: *Game) Shot {
    const roll = g.rand();

    if (floaty() and roll < 0.75) return .smash;

    return if (roll < 0.12) .lob else if (roll < 0.2) .drop else .drive;
}

fn botGrade(g: *Game) Grade {
    const sharp: f32 = switch (game_mod.difficulty) {
        .easy => 0.06,
        .normal => 0.16,
        .hard => 0.32,
    };
    const roll = g.rand();

    return if (roll < sharp) .perfect else if (roll < 0.8) .good else if (roll < 0.9) .early else .late;
}

fn serving(slot: usize) bool {
    return state.phase == .serve and slot == serverSlot();
}

fn serverSlot() usize {
    return if (state.server == team.of(game_mod.you)) game_mod.you else state.server;
}

fn hands(g: *const Game, slot: usize) struct { eye: Vec3, yaw: f32 } {
    if (slot == game_mod.you) return .{ .eye = g.player.eye(), .yaw = g.yaw };

    const b = g.bots.items[slot];

    return .{ .eye = b.chest().add(.{ .y = 0.45 }), .yaw = b.yaw };
}

fn heldAt(g: *const Game, by: usize) Vec3 {
    const at = hands(g, by);

    return at.eye.add(math.flatDir(at.yaw).scale(meet_depth * 0.9)).add(.{ .y = -toss_off });
}

fn toss(g: *Game) void {
    const by = serverSlot();

    g.projectiles.spawn(.{ .kind = .grenade, .ball = true, .pos = heldAt(g, by), .vel = .{}, .life = 60, .gravity = gravity, .splash = blast, .damage = 0, .knockback = 9, .owner = @intCast(by), .live = true });
    state.tossing = true;
    state.toss_t = 0;
    state.serve_now = false;
    state.swing_now = by == game_mod.you;
    state.hitter = team.of(@intCast(by));
    state.hits = 0;
    state.shot = .drive;
}

fn tossed(g: *Game, p: *Projectile, dt: f32) void {
    const by = serverSlot();
    const own = by == game_mod.you;

    state.toss_t += dt;
    p.pos = heldAt(g, by).sub(.{ .y = gravity * state.toss_t * state.toss_t / 2 });

    if (state.toss_t < toss_s + (if (own) 0 else serve_think + state.slip)) return;

    if (own) {
        _ = g.parry.swat.take(.grenade);
    } else {
        parry.botSwing(g, by);
        parry.botTook(g, by);
    }

    strike(g, p, @intCast(by), 0);
}

fn point(g: *Game, p: *Projectile, at: Vec3) void {
    p.active = false;
    state.winner = if (state.court.holds(at)) 1 - state.court.sideOf(at) else 1 - state.hitter;
    state.server = state.winner;
    state.phase = .point;
    state.tossing = false;
    state.wait = point_wait;
    state.best = @max(state.best, state.hits);
    g.score[state.winner] += 1;
    g.explode(at.add(.{ .y = 0.15 }), blast, 0, 9);
}

pub fn returned(g: *Game, p: *Projectile, by: u8, to: Vec3, shot: Shot, power: f32, grade: Grade) void {
    const own = by == game_mod.you;
    const first = state.phase == .serve;

    if (!first) state.hits += 1;

    send(p, to, by, shot, flightOf(shot, state.hits, power, grade));
    p.rally = @intCast(@min(255, state.hits));
    state.weak = !first and (grade == .early or grade == .late);
    state.force = @min(1, power * 0.6 + @as(f32, if (grade == .perfect) 0.3 else 0) + @as(f32, if (shot == .smash) 0.3 else 0));

    if (first) state.hits = 1;

    parry.rang(g, p.*, own);

    if (!own) return;

    state.grade = if (first) .good else grade;
    state.said = named(shot, grade, first);
    state.call_t = 0;
    state.kmh = p.vel.length() * 3.6;
    g.parry.hold = 0.045 + 0.075 * state.force;
    g.melee_state.shake = @max(g.melee_state.shake, 0.07 + 0.2 * state.force);
}

fn ease() f32 {
    return if (touch.shown) touch_ease else 1;
}

pub fn gradeOf(err: f32, wider: f32) Grade {
    if (@abs(err) < perfect_s * wider) return .perfect;
    if (@abs(err) < good_s * wider) return .good;

    return if (err < 0) .early else .late;
}

fn ideal(vel: Vec3) f32 {
    return std.math.clamp((reach - meet_depth) / @max(6, vel.length()), 0.06, 0.18);
}

const Entry = struct { t: f32, at: Vec3, vel: Vec3 };

fn entry(g: *const Game) ?Entry {
    if (state.phase != .rally or state.hitter == team.of(game_mod.you) or state.strike.active) return null;

    const p = ball(g) orelse return null;
    const body = g.player.center();
    const dt = 1.0 / 60.0;
    var at = p.pos;
    var vel = p.vel;
    var t: f32 = 0;

    while (t < state.due) : (t += dt) {
        const step = vel.scale(dt);

        if (canReach(body, at, step)) return .{ .t = if (t == 0) -state.inside else t, .at = at, .vel = vel };

        at = at.add(moved(vel, dt));
        vel = slowing(vel, dt);
    }

    return null;
}

pub fn arrival(g: *const Game) ?f32 {
    const e = entry(g) orelse return null;

    return e.t + ideal(e.vel);
}

fn ownTarget(g: *const Game, shot: Shot, err: f32, grade: Grade) Vec3 {
    const other = 1 - team.of(game_mod.you);
    const first = state.phase == .serve;
    const to = state.court.local(aimed(g));
    const pull: f32 = if (grade == .early or grade == .late) std.math.sign(err) * (1.2 + 9 * @min(0.2, @abs(err))) else 0;
    const right = math.flatDir(g.yaw).cross(math.up).dot(state.court.across);
    const depth = switch (shot) {
        .drop => near_net,
        .lob => half_length - 3,
        else => if (first) std.math.clamp(@abs(to[1]), serve_short, serve_deep) else @abs(to[1]),
    };

    return within(to[0] + pull * right, depth, other);
}

fn canReach(body: Vec3, p: Vec3, travel: Vec3) bool {
    const len = travel.dot(travel);
    const k = if (len < 1e-9) 0 else math.clamp01(body.sub(p).dot(travel) / len);

    return p.add(travel.scale(k)).distance(body) <= reach;
}

fn viewed(g: *const Game, p: Vec3) Vec3 {
    const ahead = math.lookDir(g.yaw, g.pitch);
    const right = ahead.cross(math.up).normalize();
    const d = p.sub(g.player.eye());

    return .{ .x = d.dot(right), .y = d.dot(right.cross(ahead)), .z = d.dot(ahead) };
}

fn meeting(g: *const Game, by: u8, spot: Vec3) Vec3 {
    if (by != game_mod.you) {
        const b = g.bots.items[by];
        const ahead = math.flatDir(b.yaw);

        return b.chest().add(ahead.scale(spot.z)).add(ahead.cross(math.up).scale(spot.x)).add(math.up.scale(spot.y));
    }

    const ahead = math.lookDir(g.yaw, g.pitch);
    const right = ahead.cross(math.up).normalize();

    return g.player.eye().add(ahead.scale(spot.z).add(right.scale(spot.x)).add(right.cross(ahead).scale(spot.y)).scale(meet_depth));
}

fn meetSpot(g: *const Game, by: u8, p: Vec3) Vec3 {
    if (by != game_mod.you) {
        const b = g.bots.items[by];
        const ahead = math.flatDir(b.yaw);
        const d = p.sub(b.chest());

        return .{ .x = std.math.clamp(d.dot(ahead.cross(math.up)), -0.55, 0.6), .y = std.math.clamp(d.y, -0.2, 0.75), .z = 0.85 };
    }

    const at = viewed(g, p);
    const off = @max(at.z, 0.9);

    return .{ .x = std.math.clamp(at.x / off, -0.6, 0.65), .y = std.math.clamp(at.y / off, -0.25, 0.32), .z = 1 };
}

pub fn expected(g: *const Game) Vec3 {
    const e = entry(g) orelse return .{ .x = 0.3, .z = 1 };

    return meetSpot(g, game_mod.you, e.at.add(e.vel.scale(ideal(e.vel))));
}

fn strike(g: *const Game, p: *const Projectile, by: u8, err: f32) void {
    const spot = meetSpot(g, by, p.pos);
    const to = meeting(g, by, spot);

    state.strike = .{ .active = true, .by = by, .err = err, .from = p.pos, .spot = spot, .span = std.math.clamp(p.pos.distance(to) / @max(p.vel.length(), 1), 0.05, 0.12) };
    state.hit_at = to;
}

fn carry(g: *Game, p: *Projectile, dt: f32) void {
    const s = &state.strike;

    s.t += dt;

    const to = meeting(g, s.by, s.spot);

    state.hit_at = to;
    p.pos = s.from.lerp(to, math.clamp01(s.t / s.span));

    if (s.t < s.span) return;

    const own = s.by == game_mod.you;

    s.active = false;
    state.hit_by = s.by;
    state.hit_age = -dwell;

    if (own) {
        state.own_spot = s.spot;
        state.own_age = -dwell;
    }

    if (own) {
        const grade = gradeOf(s.err, ease());
        const shot: Shot = if (state.drew == .drive and floaty()) .smash else state.drew;

        state.power = powerOf(grade);

        return returned(g, p, s.by, ownTarget(g, shot, s.err, grade), shot, state.power, grade);
    }

    const first = state.phase == .serve;
    const shot: Shot = if (first) .drive else botShot(g);
    const want = botAim(g, team.of(s.by), shot);
    const aim = if (first) within(state.court.local(want)[0], std.math.lerp(serve_short, serve_deep, g.rand()), 1 - team.of(s.by)) else want;

    returned(g, p, s.by, aim, shot, 0.2 + 0.6 * g.rand(), botGrade(g));
}

fn powerOf(grade: Grade) f32 {
    return switch (grade) {
        .perfect => 1,
        .good => 0.65,
        .early, .late => 0.3,
    };
}

pub fn closing(g: *const Game) f32 {
    const t = arrival(g) orelse return 0;

    return 1 - math.clamp01((t - 0.15) / 0.4);
}

fn ready(g: *const Game, dt: f32) void {
    if (state.strike.active and state.strike.by == game_mod.you) return;

    const left: f32 = if (expected(g).x > -0.12) 0 else 1;
    const most = dt / ready_s;

    state.lift += std.math.clamp(closing(g) - state.lift, -most, most);
    state.lean += std.math.clamp(left - state.lean, -most, most);
}

pub fn fly(g: *Game, p: *Projectile, dt: f32) void {
    p.spin += dt * 9;

    if (state.strike.active) return carry(g, p, dt);
    if (state.tossing) return tossed(g, p, dt);

    p.lived += dt;
    p.leg += dt;
    state.due = @max(0, state.due - dt);

    const travel = p.vel.scale(dt);
    const side = 1 - state.hitter;

    if (side == team.of(game_mod.you) and g.dead <= 0 and canReach(g.player.center(), p.pos, travel)) {
        if (g.parry.swat.openFor(.grenade)) {
            const err = state.inside - g.parry.swat.age - ideal(p.vel);

            _ = g.parry.swat.take(.grenade);

            return strike(g, p, game_mod.you, err);
        }

        state.inside += dt;
    }

    for (g.bots.items, 0..) |b, i| {
        if (state.whiff or !b.alive() or i >= game_mod.you or team.of(@intCast(i)) != side) continue;
        if (!parry.botOpen(g, i) or !canReach(b.body.center(), p.pos, travel)) continue;

        parry.botTook(g, i);
        strike(g, p, @intCast(i), 0);

        return;
    }

    const step = moved(p.vel, dt);

    p.vel = slowing(p.vel, dt);

    const len = step.length();

    if (len < 1e-6) return;

    const dir = step.scale(1 / len);

    if (movement.raycast(world.pieces, p.pos, dir, len + 0.08)) |hit| {
        const at = p.pos.add(dir.scale(@max(0, hit.t - 0.05)));

        point(g, p, at);

        return;
    }

    p.pos = p.pos.add(step);

    if (p.pos.y < state.court.at.y - 4) point(g, p, p.pos);
}

pub fn returnChance(hits: u16) f32 {
    const base: f32 = switch (game_mod.difficulty) {
        .easy => 0.82,
        .normal => 0.955,
        .hard => 0.985,
    };

    return @max(0.45, base - 0.012 * @as(f32, @floatFromInt(hits)));
}

fn pickChasers(g: *const Game) void {
    for (0..2) |side| {
        var nearest: f32 = 1e9;

        for (g.bots.items, 0..) |b, i| {
            if (!b.alive() or i >= game_mod.you or team.of(@intCast(i)) != side) continue;

            const d = b.body.pos.sub(state.stand).flatLength();

            if (d >= nearest) continue;

            nearest = d;
            state.chaser[side] = @intCast(i);
        }
    }
}

fn playerHasIt(g: *const Game, side: u8, bot: Vec3) bool {
    if (side != team.of(game_mod.you) or g.dead > 0) return false;

    const mine = g.player.pos.sub(state.stand).flatLength();

    return mine < 4.2 or mine < bot.sub(state.stand).flatLength() * 0.8;
}

pub fn steer(g: *Game, slot: usize, dt: f32) void {
    const b = &g.bots.items[slot];
    const side = team.of(@intCast(slot));
    const incoming = state.phase == .rally and state.hitter != side;
    const chasing = incoming and state.chaser[side] == slot and !playerHasIt(g, side, b.body.pos);
    const goal_at = if (chasing) state.stand else home(@intCast(slot));
    const to = goal_at.sub(b.body.pos);
    const far = to.flatLength();
    const look = if (ball(g)) |p| p.pos.sub(b.body.pos) else state.court.spot(0, 0).sub(b.body.pos);
    const want = if (look.flatLength() > 0.6) std.math.atan2(look.x, look.z) else facing(side);

    const turn = @mod(want - b.yaw + std.math.pi, std.math.tau) - std.math.pi;

    b.yaw += std.math.clamp(turn, -9 * dt, 9 * dt);
    b.pitch = 0;
    b.hp = b.max_hp;

    const ahead = math.flatDir(b.yaw);
    const right = ahead.cross(math.up);
    const way = if (far > 0.35) to.scale(1 / @max(far, 1)) else Vec3{};

    b.input = .{ .yaw = b.yaw, .forward = way.dot(ahead), .right = way.dot(right) };

    if (!chasing or state.asked) return;

    const p = ball(g) orelse return;

    if (!canReach(b.body.center(), p.pos, p.vel.scale(0.04))) return;

    state.asked = true;

    state.whiff = g.rand() >= returnChance(state.hits) - 0.07 * state.force;
    parry.botSwing(g, slot);
}

pub fn tick(g: *Game, dt: f32) void {
    g.hp = game_mod.max_hp;
    state.own_age += dt;
    state.hit_age += dt;
    state.call_t += dt;

    state.click_t += dt;

    keepSide(g);
    ready(g, dt);

    switch (state.phase) {
        .serve => {
            state.wait -= dt;

            if (state.tossing or state.strike.active or state.wait > 0) return;

            if (serverSlot() == game_mod.you) {
                if (state.serve_now or state.wait < -idle_wait) toss(g);
            } else {
                state.slip = g.rand() * 0.3;
                toss(g);
            }
        },
        .rally => {
            pickChasers(g);

            if (ball(g) == null) {
                state.phase = .serve;
                state.wait = serve_wait;
            }
        },
        .point => {
            state.wait -= dt;

            if (state.wait > 0) return;

            state.phase = .serve;
            state.wait = serve_wait * 0.6;
        },
    }
}

pub fn finished(g: *const Game) bool {
    return state.phase == .point and state.wait < point_wait * 0.4 and @max(g.score[0], g.score[1]) >= goal;
}

fn autoplay(g: *Game, c: *game_mod.Controls) void {
    const side = team.of(game_mod.you);
    const mine = state.phase == .rally and state.hitter != side and state.stand.sub(g.player.pos).flatLength() < 9;
    const to = (if (mine) state.stand else home(game_mod.you)).sub(g.player.pos);
    const ahead = math.flatDir(g.yaw);
    const way = if (to.flatLength() > 0.3) to.scale(1 / @max(1, to.flatLength())) else Vec3{};
    const miss = (@as(f32, @floatFromInt((state.hits * 7 + g.score[0] * 5 + g.score[1] * 3) % 11)) / 10 - 0.5) * 0.3;

    c.forward = way.dot(ahead);
    c.right = way.dot(ahead.cross(math.up));
    c.fire_pressed = false;
    c.aim = false;
    c.parry = false;
    c.fire_down = if (serving(game_mod.you)) state.wait <= 0 and !state.tossing else if (arrival(g)) |t| t < 0.02 + miss else false;
}

pub fn drive(g: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    c.jetpack = false;

    if (auto and playing(g)) autoplay(g, c);
}

fn keepSide(g: *Game) void {
    const court = state.court;
    const side = sign(team.of(game_mod.you));
    const at = court.local(g.player.pos);
    const over = near_side - at[1] * side;

    if (over <= 0 or @abs(at[0]) > half_width + 1.5) return;

    g.player.pos = g.player.pos.add(court.along.scale(over * side));

    const into = g.player.vel.dot(court.along) * side;

    if (into < 0) g.player.vel = g.player.vel.sub(court.along.scale(into * side));
}

pub fn filter(g: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    if (auto and playing(g)) autoplay(g, c);

    const held: ?Shot = if (c.fire_down or c.fire_pressed) .drive else if (c.aim) .lob else if (c.parry) .drop else null;
    const swat = &g.parry.swat;

    if (held) |shot| if (!state.pressing) {
        state.clicked = shot;
        state.click_t = 0;
    };

    state.pressing = held != null;
    swat.rest = @min(swat.rest, @max(0, shared.parry.swing_s + again_s - swat.age));
    c.parry = state.swing_now;
    state.swing_now = false;

    if (state.clicked) |shot| {
        if (serving(game_mod.you) and !state.tossing and !state.strike.active) {
            state.drew = shot;
            state.serve_now = true;
            state.clicked = null;
        } else if (state.click_t > early_click_s) {
            state.clicked = null;
        } else if (swat.rest <= 0) {
            state.drew = shot;
            state.clicked = null;
            c.parry = true;
        }
    }

    c.fire_down = false;
    c.fire_pressed = false;
    c.grenade = false;
    c.throw_gun = false;
    c.fireball = false;
    c.aim = false;
}

pub fn title(g: *const Game) ?struct { text: [:0]const u8, mine: bool } {
    if (!playing(g)) return null;

    const us = team.of(game_mod.you);

    return switch (state.phase) {
        .serve => .{ .text = if (state.server == us) "YOUR SERVE" else "THEIR SERVE", .mine = state.server == us },
        .point => .{ .text = if (state.winner == us) "POINT" else "POINT LOST", .mine = state.winner == us },
        .rally => null,
    };
}

pub fn help(g: *const Game) ?[:0]const u8 {
    return if (playing(g) and serving(game_mod.you) and !state.tossing) "LOOK UP FOR A LONG SERVE   DOWN FOR A SHORT ONE" else null;
}

fn named(shot: Shot, grade: Grade, first: bool) [:0]const u8 {
    if (first) return "SERVE";

    return switch (grade) {
        .perfect => switch (shot) {
            .smash => "PERFECT SMASH",
            .lob => "PERFECT CLEAR",
            .drop => "PERFECT DROP",
            .drive => "PERFECT DRIVE",
        },
        .good => switch (shot) {
            .smash => "SMASH",
            .lob => "CLEAR",
            .drop => "DROP",
            .drive => "DRIVE",
        },
        .early => "TOO EARLY",
        .late => "TOO LATE",
    };
}

pub fn call(g: *const Game) ?struct { text: [:0]const u8, grade: Grade, kmh: f32, alpha: f32 } {
    if (!playing(g) or state.call_t >= call_s) return null;

    return .{ .text = state.said, .grade = state.grade, .kmh = state.kmh, .alpha = math.clamp01((call_s - state.call_t) * 4) };
}

pub fn urgent(g: *const Game) f32 {
    if (state.phase != .rally or state.hitter == team.of(game_mod.you)) return 0;

    const near = g.player.pos.sub(state.stand).flatLength();

    return math.clamp01(1 - (near - 3) / 3);
}

test "a lob lands where it is aimed and clears the net" {
    state = .{};

    const from = state.court.spot(3, -10).add(.{ .y = 1.2 });

    for (0..20) |n| {
        const to = within(-4, 8, 1);
        const seconds = clearTime(from, to, flightOf(.drive, @intCast(n), 1, .perfect));

        try std.testing.expect(clearsNet(from, to, seconds));

        var at = from;
        var vel = arc(from, to, seconds);
        const dt = seconds / 2000;

        for (0..2000) |_| {
            at = at.add(moved(vel, dt));
            vel = slowing(vel, dt);
        }

        try std.testing.expect(at.distance(to) < 0.1);
    }
}

test "rallies get faster and bots miss more, inside their limits" {
    for (0..60) |i| {
        const n: u16 = @intCast(i);

        try std.testing.expect(flightTime(n + 1) <= flightTime(n));
        try std.testing.expect(flightTime(n) >= quickest);
        try std.testing.expect(returnChance(n + 1) <= returnChance(n));
        try std.testing.expect(returnChance(n) >= 0.45);
    }
}

test "the side a ball lands on loses the point and players stand on their own side" {
    state = .{};

    try std.testing.expectEqual(@as(u8, 0), state.court.sideOf(state.court.spot(1, -4)));
    try std.testing.expectEqual(@as(u8, 1), state.court.sideOf(state.court.spot(1, 4)));

    for (0..6) |i| {
        const slot: u8 = @intCast(i);

        try std.testing.expectEqual(team.of(slot), state.court.sideOf(home(slot)));
        try std.testing.expect(state.court.holds(home(slot)));
    }
}

test "every shot comes down inside the court where a player can hit it out of the air" {
    state = .{};

    for (widths) |w| {
        half_width = w;
        defer half_width = widths[0];

        for ([_]Shot{ .drive, .lob, .drop, .smash }) |shot| {
            for (0..20) |n| {
                const from = state.court.spot((@as(f32, @floatFromInt(n % 4)) / 3 - 0.5) * w, -9).add(.{ .y = 1.4 });
                const plan = planned(from, within(if (n % 2 == 0) w else -w, 10, 1), flightOf(shot, @intCast(n), 1, .perfect));

                try std.testing.expect(clearsNet(from, plan.to, plan.seconds));
                try std.testing.expect(state.court.holds(plan.to));
                try std.testing.expect(state.court.holds(plan.stand));

                for ([_]Vec3{ plan.to, plan.stand }) |feet| {
                    var at = from;
                    var vel = arc(from, plan.to, plan.seconds);
                    var met = false;

                    for (0..@intFromFloat(plan.seconds * 60)) |_| {
                        met = met or canReach(feet.add(.{ .y = 0.9 }), at, moved(vel, 1.0 / 60.0));
                        at = at.add(moved(vel, 1.0 / 60.0));
                        vel = slowing(vel, 1.0 / 60.0);
                    }

                    try std.testing.expect(met);
                }

                try std.testing.expect(plan.seconds > 0.6);
            }
        }
    }
}

test "a serve from anywhere up to the net goes over it and lands inside" {
    state = .{};

    for (0..20) |n| {
        const back = near_side + @as(f32, @floatFromInt(n)) * 0.5;
        const from = state.court.spot(1, -back).add(.{ .y = 1.4 });

        for ([_]Shot{ .drive, .lob, .drop }) |shot| {
            const plan = planned(from, within(-2, if (shot == .drop) near_net else serve_deep, 1), flightOf(shot, 0, 1, .perfect));

            try std.testing.expect(clearsNet(from, plan.to, plan.seconds));
            try std.testing.expect(state.court.holds(plan.to));
        }
    }
}

test "timing is graded early, perfect and late, and touch gets more room" {
    try std.testing.expectEqual(Grade.perfect, gradeOf(0.02, 1));
    try std.testing.expectEqual(Grade.good, gradeOf(-0.08, 1));
    try std.testing.expectEqual(Grade.early, gradeOf(-0.15, 1));
    try std.testing.expectEqual(Grade.late, gradeOf(0.15, 1));
    try std.testing.expectEqual(Grade.good, gradeOf(0.15, touch_ease));
}
