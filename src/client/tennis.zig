const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const parry = @import("parry.zig");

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
pub const net_height: f32 = 1.1;
pub const goal: u16 = 7;
pub const ball_radius: f32 = 0.24;

const gravity: f32 = 14;
const serve_wait: f32 = 1.6;
const point_wait: f32 = 1.7;
const reach: f32 = 3.1;
const slowest: f32 = 1.75;
const quickest: f32 = 0.72;
const quicken: f32 = 0.93;
const blast: f32 = 4.5;
const inset: f32 = 1.3;
const widths = [_]f32{ 8, 6.5, 5 };
const near_net: f32 = 3.2;
const near_side: f32 = 0.6;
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

pub const State = struct {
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
    will: bool = false,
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

    state = .{ .court = found_court, .server = if (g.rand() < 0.5) 0 else 1 };
}

pub fn flightTime(hits: u16) f32 {
    return @max(quickest, slowest * std.math.pow(f32, quicken, @floatFromInt(hits)));
}

pub fn arc(from: Vec3, to: Vec3, seconds: f32) Vec3 {
    const d = to.sub(from);

    return .{ .x = d.x / seconds, .y = d.y / seconds + gravity * seconds / 2, .z = d.z / seconds };
}

fn clearsNet(from: Vec3, to: Vec3, seconds: f32) bool {
    const c = state.court;
    const a = c.local(from)[1];
    const b = c.local(to)[1];

    if (a * b >= 0) return true;

    const t = a / (a - b) * seconds;
    const v = arc(from, to, seconds);

    return from.y + v.y * t - gravity * t * t / 2 > c.at.y + net_height + 0.5;
}

fn lobTime(from: Vec3, to: Vec3, hits: u16) f32 {
    var t = flightTime(hits);

    for (0..12) |_| {
        if (clearsNet(from, to, t)) break;

        t += 0.08;
    }

    return t;
}

fn send(p: *Projectile, to: Vec3, by: u8, seconds: f32) void {
    const side = team.of(by);

    p.vel = arc(p.pos, to, seconds);
    p.owner = if (by == game_mod.you) game_mod.local_owner else by;
    p.live = true;
    p.boom = null;
    p.leg = 0;
    state.hitter = side;
    state.landing = to;
    state.due = seconds;
    state.flight = seconds;
    state.asked = false;
    state.phase = .rally;
}

fn ownerSlot(owner: u8) u8 {
    return if (owner == game_mod.local_owner) game_mod.you else owner;
}

fn within(x: f32, z: f32, side: u8) Vec3 {
    const wide = half_width - inset;

    return state.court.spot(std.math.clamp(x, -wide, wide), std.math.clamp(@abs(z), near_net, half_length - inset) * sign(side));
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

fn botAim(g: *Game, side: u8) Vec3 {
    const other = 1 - side;

    if (other == team.of(game_mod.you) and g.rand() < 0.45) {
        const at = state.court.local(g.player.pos);

        return within(at[0] + (g.rand() - 0.5) * 5, @abs(at[1]) + (g.rand() - 0.5) * 3, other);
    }

    return within((g.rand() - 0.5) * 2 * half_width, near_net + g.rand() * (half_length - inset - near_net), other);
}

fn serve(g: *Game) void {
    const c = state.court;
    const side = state.server;
    const from = c.spot(0, half_length * 0.75 * sign(side)).add(.{ .y = 1.5 });
    const to = if (side == team.of(game_mod.you)) within((g.rand() - 0.5) * 8, 8, 1 - side) else within((g.rand() - 0.5) * 4, 8.6, 1 - side);
    const by: u8 = if (side == team.of(game_mod.you)) game_mod.you else side;

    g.projectiles.spawn(.{ .kind = .grenade, .ball = true, .pos = from, .life = 60, .gravity = gravity, .splash = blast, .damage = 0, .knockback = 9, .owner = by, .live = true });

    const p = ballOf(g) orelse return;

    state.hits = 0;
    send(p, to, by, slowest);
}

fn point(g: *Game, p: *Projectile, at: Vec3) void {
    p.active = false;
    state.winner = if (state.court.holds(at)) 1 - state.court.sideOf(at) else 1 - state.hitter;
    state.server = 1 - state.winner;
    state.phase = .point;
    state.wait = point_wait;
    state.best = @max(state.best, state.hits);
    g.score[state.winner] += 1;
    g.explode(at.add(.{ .y = 0.15 }), blast, 0, 9);
}

pub fn returned(g: *Game, p: *Projectile, by: u8, to: Vec3) void {
    state.hits += 1;

    const seconds = lobTime(p.pos, to, state.hits);

    send(p, to, by, seconds);
    p.rally = @intCast(@min(255, state.hits));
    parry.rang(g, p.*, by == game_mod.you);
}

fn canReach(body: Vec3, p: Vec3, travel: Vec3) bool {
    const len = travel.dot(travel);
    const k = if (len < 1e-9) 0 else math.clamp01(body.sub(p).dot(travel) / len);

    return p.add(travel.scale(k)).distance(body) <= reach;
}

pub fn fly(g: *Game, p: *Projectile, dt: f32) void {
    p.spin += dt * 9;
    p.lived += dt;
    p.leg += dt;
    state.due = @max(0, state.due - dt);

    const travel = p.vel.scale(dt);
    const side = 1 - state.hitter;

    if (side == team.of(game_mod.you) and g.dead <= 0 and g.parry.swat.openFor(.grenade) and canReach(g.player.center(), p.pos, travel)) {
        _ = g.parry.swat.take(.grenade);
        returned(g, p, game_mod.you, aimed(g));

        return;
    }

    for (g.bots.items, 0..) |b, i| {
        if (!b.alive() or i >= game_mod.you or team.of(@intCast(i)) != side) continue;
        if (!parry.botOpen(g, i) or !canReach(b.body.center(), p.pos, travel)) continue;

        parry.botTook(g, i);
        returned(g, p, @intCast(i), botAim(g, side));

        return;
    }

    p.vel.y -= gravity * dt;

    const step = p.vel.scale(dt);
    const len = step.length();

    if (len < 1e-6) return;

    const dir = step.scale(1 / len);

    if (movement.raycast(world.pieces, p.pos, dir, len + 0.08)) |hit| return point(g, p, p.pos.add(dir.scale(@max(0, hit.t - 0.05))));

    p.pos = p.pos.add(step);

    if (p.pos.y < state.court.at.y - 4) point(g, p, p.pos);
}

pub fn returnChance(hits: u16) f32 {
    const base: f32 = switch (game_mod.difficulty) {
        .easy => 0.8,
        .normal => 0.88,
        .hard => 0.94,
    };

    return @max(0.45, base - 0.025 * @as(f32, @floatFromInt(hits)));
}

fn pickChasers(g: *const Game) void {
    for (0..2) |side| {
        var nearest: f32 = 1e9;

        for (g.bots.items, 0..) |b, i| {
            if (!b.alive() or i >= game_mod.you or team.of(@intCast(i)) != side) continue;

            const d = b.body.pos.sub(state.landing).flatLength();

            if (d >= nearest) continue;

            nearest = d;
            state.chaser[side] = @intCast(i);
        }
    }
}

fn playerHasIt(g: *const Game, side: u8, bot: Vec3) bool {
    if (side != team.of(game_mod.you) or g.dead > 0) return false;

    const mine = g.player.pos.sub(state.landing).flatLength();

    return mine < 4.2 or mine < bot.sub(state.landing).flatLength() * 0.8;
}

pub fn steer(g: *Game, slot: usize, dt: f32) void {
    const b = &g.bots.items[slot];
    const side = team.of(@intCast(slot));
    const incoming = state.phase == .rally and state.hitter != side;
    const chasing = incoming and state.chaser[side] == slot and !playerHasIt(g, side, b.body.pos);
    const goal_at = if (chasing) state.landing else home(@intCast(slot));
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

    if (state.due > 0.32 or !canReach(b.body.center(), p.pos, p.vel.scale(0.1))) return;

    state.asked = true;

    if (g.rand() < returnChance(state.hits)) parry.botSwing(g, slot);
}

pub fn tick(g: *Game, dt: f32) void {
    g.hp = game_mod.max_hp;
    keepSide(g);

    switch (state.phase) {
        .serve => {
            state.wait -= dt;

            if (state.wait <= 0) serve(g);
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
    const p = ball(g) orelse return;
    const side = team.of(game_mod.you);
    const mine = state.phase == .rally and state.hitter != side and state.landing.sub(g.player.pos).flatLength() < 9;
    const to = (if (mine) state.landing else home(game_mod.you)).sub(g.player.pos);
    const ahead = math.flatDir(g.yaw);
    const way = if (to.flatLength() > 0.4) to.scale(1 / @max(1, to.flatLength())) else Vec3{};

    c.forward = way.dot(ahead);
    c.right = way.dot(ahead.cross(math.up));
    c.fire_pressed = mine and state.due < 0.3 and canReach(g.player.center(), p.pos, p.vel.scale(0.1));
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

    if (c.fire_pressed) c.parry = true;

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

pub fn urgent(g: *const Game) f32 {
    if (state.phase != .rally or state.hitter == team.of(game_mod.you)) return 0;

    const near = g.player.pos.sub(state.landing).flatLength();

    return math.clamp01(1 - (near - 3) / 3);
}

test "a lob lands where it is aimed and clears the net" {
    state = .{};

    const from = state.court.spot(3, -10).add(.{ .y = 1.2 });

    for (0..20) |n| {
        const to = within(-4, 8, 1);
        const seconds = lobTime(from, to, @intCast(n));

        try std.testing.expect(clearsNet(from, to, seconds));

        var at = from;
        var vel = arc(from, to, seconds);
        const dt = seconds / 2000;

        for (0..2000) |_| {
            vel.y -= gravity * dt;
            at = at.add(vel.scale(dt));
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
