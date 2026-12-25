const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const haptics = @import("haptics.zig");

const rules = shared.battle;
const math = shared.math;
const movement = shared.movement;
const nav = shared.nav;
const routes = shared.routes;
const terrain = shared.terrain;
const weapons = shared.weapons;
const world = shared.world;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Held = game_mod.Held;

const you: usize = game_mod.you;
const knife: u8 = weapons.knife;
const tau = std.math.tau;

pub const loot_most = 512;
pub const board_time: f32 = 1.2;
const reach: f32 = 2.4;
const grab: f32 = 1.3;
const plan_wait: f32 = 12;
const plane_gap: f32 = 46;
const plane_rise: f32 = 11;
const settle_time: f32 = 0.55;
const unseen: f32 = 90;
const wide_play: f32 = 400;
const mourn_time: f32 = 1.5;
const watch_back: f32 = 3.6;
const watch_rise: f32 = 0.3;
const crew_size = 15;

pub const Stage = enum { aboard, falling, ground, out };

const Errand = enum { none, loot, run, roam };

pub const Loot = struct {
    active: bool = false,
    item: rules.Item = .{},
    pos: Vec3 = .{},
    mag: u16 = 0,
    spare: u16 = 0,
    phase: f32 = 0,
};

pub const Soul = struct {
    stage: Stage = .out,
    jump_at: f32 = 0,
    target: Vec3 = .{},
    fall: rules.Fall = .{},
    held: bool = true,
    landed: f32 = 0,
    armour: f32 = 0,
    packs: u8 = 0,
    healing: f32 = 0,
    rank: f32 = 0,
    errand: Errand = .none,
    goal: Vec3 = .{},
    item: usize = loot_most,
    think: f32 = 0,
    way: ?Vec3 = null,
    way_t: f32 = 0,
    mark: Vec3 = .{},
    mark_t: f32 = 0,
    detour: Vec3 = .{},
    detour_t: f32 = 0,
    shun: [8]u16 = @splat(loot_most),
    shun_at: u8 = 0,
    lost: f32 = 0,
    gap: f32 = 0,
};

pub const Toast = struct { text: [:0]const u8 = "", life: f32 = 0 };

pub const State = struct {
    live: bool = false,
    flight: rules.Flight = .{},
    storm: rules.Storm = .{},
    roster: rules.Roster = .{},
    souls: [rules.fighters]Soul = @splat(.{}),
    loot: [loot_most]Loot = @splat(.{}),
    count: usize = 0,
    want: usize = 0,
    tries: usize = 0,
    placed: bool = false,
    briefed: usize = 0,
    waited: f32 = 0,
    near: ?usize = null,
    pulse: f32 = 0,
    ended: f32 = 0,
    finished: bool = false,
    hit_by: u8 = rules.nobody,
    hit_t: f32 = 60,
    storming: bool = false,
    cam_back: f32 = plane_gap,
    cam_rise: f32 = plane_rise,
    cam_pivot: f32 = 0,
    toast: Toast = .{},
    ticks: u64 = 0,
    watch: u8 = rules.nobody,
    gone: f32 = 0,
    lived: f32 = 0,
    lost_t: f32 = 0,
    watch_yaw: f32 = 0,
    watch_pitch: f32 = 0,
    left: bool = false,
};

pub var on = false;
pub var teams = false;
pub var auto = false;
pub var warps: u32 = 0;
pub var state: State = .{};
pub var span: f32 = 100;

var coast: rules.Coast = .{};
var fields: nav.Pool(rules.fighters) = .{ .per_field = 900, .per_tick = 2400 };
var probe: nav.Field = .{};
var probe_at: Vec3 = .{};

pub fn active() bool {
    return on and !game_mod.online;
}

pub fn playing(g: *const Game) bool {
    return active() and state.live and g.match_phase == .live;
}

pub fn me() *Soul {
    return &state.souls[you];
}

pub fn aboard() bool {
    return active() and state.live and me().stage == .aboard;
}

pub fn falling() bool {
    return active() and state.live and me().stage == .falling;
}

pub fn airborne() bool {
    return aboard() or falling();
}

pub fn carried(i: usize) bool {
    if (!active() or !state.live or i >= rules.fighters) return false;

    return state.souls[i].stage == .aboard or state.souls[i].stage == .falling;
}

pub fn mates(a: usize, b: usize) bool {
    return a != b and state.roster.mates(a, b);
}

pub fn watching() bool {
    return active() and state.live and state.watch < you and !state.finished;
}

pub fn follow(turn: i32) void {
    if (!watching()) return;

    var i: i32 = state.watch;

    for (0..rules.fighters) |_| {
        i = @mod(i + turn, rules.fighters);

        if (i == you or !state.roster.standing[@intCast(i)]) continue;

        state.watch = @intCast(i);
        state.lost_t = 0;

        return;
    }
}

pub fn leave() void {
    state.left = true;
}

fn heir(g: *const Game) ?u8 {
    const r = &state.roster;
    const last = if (state.watch < rules.fighters) state.watch else you;

    for (0..you) |i| if (r.standing[i] and r.mates(i, you)) return @intCast(i);

    if (r.by[last] < you and r.standing[r.by[last]]) return r.by[last];

    const at = where(g, last);
    var best: ?u8 = null;
    var least: f32 = 1e9;

    for (0..you) |i| {
        if (!r.standing[i]) continue;

        const far = where(g, i).sub(at).flatLength();

        if (far >= least) continue;

        least = far;
        best = @intCast(i);
    }

    return best;
}

fn observe(g: *const Game, dt: f32) void {
    if (state.roster.standing[you]) {
        state.lived = state.storm.time;

        return;
    }

    state.gone += dt;

    if (state.gone < mourn_time) return;

    const fresh = state.watch >= rules.fighters;

    if (fresh or !state.roster.standing[state.watch]) {
        state.lost_t += dt;

        if (fresh or state.lost_t > mourn_time) {
            const next = heir(g) orelse return;

            state.watch = next;
            state.lost_t = 0;
            state.watch_yaw = g.bots.items[next].yaw;
            state.watch_pitch = 0;
        }
    }

    const b = &g.bots.items[state.watch];
    const swing = @mod(b.yaw - state.watch_yaw + std.math.pi, tau) - std.math.pi;

    state.watch_yaw += swing * (1 - @exp(-dt * 5));
    state.watch_pitch += (std.math.clamp(b.pitch, -0.5, 0.4) - state.watch_pitch) * (1 - @exp(-dt * 4));
}

fn watchView(g: *const Game) game_mod.View {
    const b = &g.bots.items[state.watch];
    const alpha = g.accumulator / movement.dt;
    const forward = math.lookDir(state.watch_yaw, state.watch_pitch - 0.2);
    const right = forward.cross(math.up).normalize();
    const up = right.cross(forward);
    const eye = b.prev.lerp(b.body.pos, alpha).add(.{ .y = movement.eye_height });
    const stretch: f32 = if (state.souls[state.watch].stage == .falling) 2.2 else 1;
    const offset = up.scale(watch_rise * stretch).add(right.scale(0.45)).sub(forward.scale(watch_back * stretch));
    const want = offset.length();
    const way = offset.scale(1 / want);
    const block = movement.raycast(world.pieces, eye, way, want + 0.4);
    const far = if (block) |h| @max(0.3, h.t - 0.4) else want;

    return .{
        .eye = eye,
        .forward = forward,
        .right = right,
        .up = up,
        .muzzle = eye.add(forward),
        .shoulder = way.scale(far),
        .shoulder_distance = far,
        .flight_camera = true,
    };
}

pub fn doorOpen() bool {
    return state.flight.doorOpen(&coast);
}

pub fn height(pos: Vec3) f32 {
    return @max(0, pos.y - floorUnder(pos));
}

pub fn dry(x: f32, z: f32) bool {
    const y = terrain.height(x, z);

    if (y < movement.kill_y + 6 or terrain.waterSurface(x, z) != null) return false;

    return !movement.adrift(world.pieces, .{ .x = x, .y = y, .z = z });
}

pub fn wide() bool {
    return active() and terrain.play > wide_play;
}

fn mapped() bool {
    return if (wide()) routes.ready() else nav.ready();
}

fn floorAt(x: f32, z: f32) ?Vec3 {
    return if (wide()) routes.floorAt(x, z) else nav.floorAt(x, z);
}

fn reachable(at: Vec3) bool {
    return if (wide()) routes.beaten(at) else !probe.valid or probe.reaches(at);
}

fn sidestep(at: Vec3, pick: f32) Vec3 {
    const way = if (wide()) routes.detour(at, pick) else nav.Field.detour(at, pick);

    return way orelse math.flatDir(pick * tau);
}

fn footing(at: Vec3) Vec3 {
    for (0..40) |k| {
        const turn = @as(f32, @floatFromInt(k)) * 2.4;
        const out = @as(f32, @floatFromInt(k)) * 0.8;

        if (nav.floorAt(at.x + @sin(turn) * out, at.z + @cos(turn) * out)) |spot| return spot;
    }

    return .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z };
}

pub fn readied() bool {
    if (!wide()) nav.prepare(world.pieces, terrain.play - 4);

    return chart();
}

pub fn chart() bool {
    if (wide()) {
        routes.prepare(world.pieces, span);

        return routes.ready();
    }

    if (nav.ready()) {
        if (!probe.valid and !probe.running) probe_at = footing(probe_at);

        probe.update(probe_at, 6000);
    }

    return nav.ready() and probe.valid;
}

const isles = if (@hasDecl(shared.maps, "battle")) shared.maps.battle else struct {
    const Place = struct { x: f32, z: f32, radius: f32, risk: f32 };
    const Spot = struct { pos: Vec3 };
    const Map = struct { places: []const Place, final_zones: []const [2]f32, loot: *const fn () []const Spot };

    fn get(_: terrain.Map) ?*const Map {
        return null;
    }
};

pub fn islandOf(map: terrain.Map) ?*const isles.Map {
    return isles.get(map);
}

fn dangerAt(at: Vec3) f32 {
    const isle = islandOf(terrain.current) orelse return rules.risk(crowd(at.x, at.z), 5, offRoute(at.x, at.z), span);

    for (isle.places) |p| {
        if ((p.x - at.x) * (p.x - at.x) + (p.z - at.z) * (p.z - at.z) < p.radius * p.radius) return p.risk;
    }

    return 0.15;
}

fn floorUnder(pos: Vec3) f32 {
    const from = pos.add(.{ .y = 0.7 });
    const hit = movement.raycast(world.pieces, from, .{ .y = -1 }, 600) orelse return terrain.height(pos.x, pos.z);

    return from.y - hit.t;
}

fn openSky(pos: Vec3) bool {
    return movement.raycast(world.pieces, pos.add(.{ .y = 1 }), .{ .y = 1 }, 60) == null;
}

fn within(at: Vec3) Vec3 {
    const rim = @min(terrain.play * 0.97, span * 1.4);

    return .{ .x = std.math.clamp(at.x, -rim, rim), .y = at.y, .z = std.math.clamp(at.z, -rim, rim) };
}

fn grounded(x: f32, z: f32) Vec3 {
    if (floorAt(x, z)) |spot| return .{ .x = x, .y = spot.y, .z = z };

    const at = coast.shore(x, z);
    const use: Vec3 = if (coast.away(x, z) <= 0) .{ .x = x, .z = z } else at;

    return .{ .x = use.x, .y = terrain.height(use.x, use.z), .z = use.z };
}

fn rank(weapon: u8, rarity: weapons.Rarity) f32 {
    const base: f32 = switch (weapons.specs[weapon].class) {
        .melee => 0,
        .pistol => 1,
        .smg, .shotgun => 2.2,
        .rifle, .dmr => 3,
        .sniper, .lmg => 3.4,
        else => 2,
    };

    return if (base == 0) 0 else base + 0.4 * @as(f32, @floatFromInt(@backingInt(rarity)));
}

pub fn survey() void {
    coast.survey(terrain.play, dry);
    span = terrain.play;

    if (coast.extent() < span * 0.8) {
        span = coast.extent();
        coast.survey(span, dry);
    }

    probe.valid = false;
    probe_at = coast.shore(0, 0);
}

pub fn start(g: *Game) void {
    const random = g.prng.random();

    routes.refresh();

    survey();

    const heart = probe_at;
    const summit = if (wide()) peak() - 110 else 0;

    state = .{ .live = true, .want = @min(loot_most - 80, rules.lootCount(span)) };
    state.storm = if (lastStand(random)) |at| rules.Storm.towards(random, span, coast.radius(), at) else rules.Storm.plan(random, &coast, span);
    state.flight = rules.Flight.plan(random, &coast, span, @max(summit, @max(0, terrain.height(heart.x, heart.z))));
    state.roster = rules.Roster.open(if (teams) crew_size else rules.fighters, teams);
    for (&g.bots.items, 0..) |*b, i| {
        if (i >= you) continue;

        const s = &state.souls[i];

        if (!state.roster.standing[i]) {
            b.* = .{};
            s.* = .{};

            continue;
        }

        b.* = .{ .weapon = knife, .hp = rules.max_health, .max_hp = rules.max_health, .fire_cd = 1 + g.rand(), .anim = g.rand() * 3 };
        s.* = .{ .stage = .aboard, .target = coast.shore((g.rand() * 2 - 1) * span * 0.8, (g.rand() * 2 - 1) * span * 0.8), .think = g.rand() * 0.5 };
        s.jump_at = jumpTime(s.target, g.rand());
    }

    me().* = .{ .stage = .aboard };
}

fn lastStand(random: std.Random) ?Vec3 {
    const isle = islandOf(terrain.current) orelse return null;

    if (isle.final_zones.len == 0) return null;

    const at = isle.final_zones[random.uintLessThan(usize, isle.final_zones.len)];

    return .{ .x = at[0], .z = at[1] };
}

fn peak() f32 {
    const side = 64;
    var most: f32 = 0;

    for (0..side * side) |i| {
        const x = (@as(f32, @floatFromInt(i % side)) + 0.5) / side * 2 - 1;
        const z = (@as(f32, @floatFromInt(i / side)) + 0.5) / side * 2 - 1;

        most = @max(most, terrain.height(x * span, z * span));
    }

    return most;
}

fn jumpTime(target: Vec3, jitter: f32) f32 {
    const f = &state.flight;

    return std.math.clamp(f.nearest(target.x, target.z) - 1 + jitter * 1.2, f.open + 0.15 + jitter * 0.8, @max(f.open + 0.2, f.shut - 0.1 - jitter * 0.6));
}

pub fn seat(g: *Game) void {
    if (!state.live) return;

    g.player.pos = state.flight.at(0);
    g.prev_pos = g.player.pos;
    g.yaw = state.flight.heading();
    g.pitch = -0.46;
    g.tps = 0;
    g.arsenal = .{ .slots = @splat(null), .active = game_mod.knife_slot, .previous = game_mod.knife_slot, .grenades = 0 };
    g.arsenal.blade = Held.fresh(knife, .common);
}

fn crowd(x: f32, z: f32) f32 {
    var n: f32 = 0;

    for (world.structures) |s| {
        const dx = @max(0, @max(s.min.x - x, x - s.max.x));
        const dz = @max(0, @max(s.min.z - z, z - s.max.z));

        if (dx * dx + dz * dz < 18 * 18) n += 1;
    }

    return n;
}

fn offRoute(x: f32, z: f32) f32 {
    const f = &state.flight;
    const d = f.to.sub(f.from);
    const len = @max(d.flatLength(), 0.01);

    return @abs((x - f.from.x) * d.z - (z - f.from.z) * d.x) / len;
}

fn candidate(random: std.Random) Vec3 {
    const luck = random.float(f32);

    if (luck < 0.62 and world.structures.len > 0) {
        const s = world.structures[random.uintLessThan(usize, world.structures.len)];
        const across = s.max.x - s.min.x + 5;
        const deep = s.max.z - s.min.z + 5;

        return .{ .x = s.min.x - 2.5 + random.float(f32) * across, .z = s.min.z - 2.5 + random.float(f32) * deep };
    }

    if (islandOf(terrain.current)) |isle| {
        const spots = isle.loot();

        if (luck < 0.86 and spots.len > 0) {
            const at = spots[random.uintLessThan(usize, spots.len)].pos;

            return at.add(.{ .x = (random.float(f32) - 0.5) * 9, .z = (random.float(f32) - 0.5) * 9 });
        }
    }

    if (luck < 0.86 and world.weapon_spots.len > 0) {
        const at = world.weapon_spots[random.uintLessThan(usize, world.weapon_spots.len)];

        return at.add(.{ .x = (random.float(f32) - 0.5) * 5, .z = (random.float(f32) - 0.5) * 5 });
    }

    const rim = span * 0.9;

    return .{ .x = (random.float(f32) * 2 - 1) * rim, .z = (random.float(f32) * 2 - 1) * rim };
}

fn lay(item: rules.Item, pos: Vec3, phase: f32) ?*Loot {
    var pick: ?*Loot = null;

    if (state.count < loot_most) {
        pick = &state.loot[state.count];
        state.count += 1;
    } else for (&state.loot) |*l| {
        if (l.active) continue;

        pick = l;

        break;
    }

    const l = pick orelse return null;
    const mag = weapons.specs[item.weapon].mag;

    l.* = .{ .active = true, .item = item, .pos = pos, .phase = phase };

    if (item.kind == .gun) {
        l.mag = mag;
        l.spare = rules.ammoFor(mag);
    }

    return l;
}

const vetted_most = 704;
var vetted: [vetted_most]Vec3 = undefined;
var vetted_count: usize = 0;
var vetted_tries: usize = 0;
var vetted_map: ?terrain.Map = null;

pub fn vet(random: std.Random, tries: usize) bool {
    if (!wide()) return true;

    if (vetted_map != terrain.current) {
        vetted_map = terrain.current;
        vetted_count = 0;
        vetted_tries = 0;
    }

    for (0..tries) |_| {
        if (vetted_count == vetted_most or vetted_tries > 40000) return true;

        vetted_tries += 1;
        vetted[vetted_count] = placeable(random) orelse continue;
        vetted_count += 1;
    }

    return false;
}

fn placeable(random: std.Random) ?Vec3 {
    const spot = within(candidate(random));
    const at = if (mapped()) floorAt(spot.x, spot.z) orelse return null else grounded(spot.x, spot.z);

    if (coast.away(at.x, at.z) > 0 or movement.solidAt(world.pieces, at.add(.{ .y = 0.1 }))) return null;

    if (!mapped()) return at;

    return if (reachable(at) and (!wide() or routes.reaches(at))) at else null;
}

fn layOut(g: *Game, dt: f32) void {
    const random = g.prng.random();

    if (state.placed) return brief(random);

    state.waited += dt;

    if (!chart() and state.waited < plan_wait) return;

    if (!vet(random, 3)) return;

    var laid: usize = 0;

    for (0..160) |_| {
        if (laid >= 16 or state.count >= state.want or state.tries > 40000) break;

        state.tries += 1;

        const at = if (wide() and vetted_count > 0) vetted[random.uintLessThan(usize, vetted_count)] else placeable(random) orelse continue;

        const spacing: f32 = if (state.tries > 20000) 1.6 else 2.6;
        const close = for (state.loot[0..state.count]) |l| {
            if (l.pos.sub(at).flatLength() < spacing) break true;
        } else false;

        if (close) continue;

        const danger = dangerAt(at);
        const item = if (state.count < rules.fighters + 6) rules.rollGun(random, danger) else rules.roll(random, danger);

        _ = lay(item, at, random.float(f32) * tau);
        laid += 1;
    }

    if (state.count < state.want and state.tries <= 40000) return;

    state.placed = true;
}

fn brief(random: std.Random) void {
    if (state.briefed == you) return;

    const i = state.briefed;
    const s = &state.souls[i];

    state.briefed += 1;

    if (s.stage != .aboard) return;

    const chief = leader(i);

    s.target = if (chief < i and chief != you) nearTo(random, state.souls[chief].target) else landing(random, i) orelse return;
    s.jump_at = @max(state.flight.time + 0.1, if (chief < i) state.souls[chief].jump_at + 0.25 + random.float(f32) * 0.5 else jumpTime(s.target, random.float(f32)));
}

fn leader(i: usize) usize {
    if (state.roster.mates(i, you) and state.roster.standing[you]) return you;

    for (0..rules.fighters) |k| if (state.roster.standing[k] and state.roster.mates(k, i)) return k;

    return i;
}

fn nearTo(random: std.Random, at: Vec3) Vec3 {
    for (0..12) |_| {
        const turn = random.float(f32) * tau;
        const out = 6 + random.float(f32) * 12;
        const spot = floorAt(at.x + @sin(turn) * out, at.z + @cos(turn) * out) orelse continue;

        if (reachable(spot) and openSky(spot)) return spot;
    }

    return at;
}

fn landing(random: std.Random, who: usize) ?Vec3 {
    var best: ?Vec3 = null;
    var most: f32 = -1e9;

    for (0..40) |_| {
        if (state.count == 0) return null;

        const l = state.loot[random.uintLessThan(usize, state.count)];

        if (l.item.kind != .gun) continue;

        const at = clearing(l.pos) orelse continue;
        var apart: f32 = 60;

        for (0..you) |i| {
            if (i != who and state.souls[i].target.y > -90) apart = @min(apart, state.souls[i].target.sub(at).flatLength());
        }

        const score = @min(apart, 40) + rank(l.item.weapon, l.item.rarity) * 4 - offRoute(at.x, at.z) * 0.12 - @max(0, offRoute(at.x, at.z) - rules.glide(rules.Flight.height(span)) * 0.6) * 0.6 + random.float(f32) * 14;

        if (score <= most) continue;

        most = score;
        best = at;
    }

    return best;
}

fn clearing(pos: Vec3) ?Vec3 {
    if (openSky(pos)) return pos;

    for ([_]f32{ 4, 7, 10 }) |out| {
        for (0..8) |k| {
            const turn = @as(f32, @floatFromInt(k)) * tau / 8;
            const at = floorAt(pos.x + @sin(turn) * out, pos.z + @cos(turn) * out) orelse continue;

            if (openSky(at) and coast.away(at.x, at.z) <= 0) return at;
        }
    }

    return null;
}

pub fn step(g: *Game) void {
    if (!playing(g)) return;

    state.flight.time += movement.dt;

    const plane = state.flight.at(state.flight.time);

    for (&g.bots.items, 0..) |*b, i| {
        if (i >= you) continue;

        const s = &state.souls[i];

        if (teams and s.stage == .aboard and state.roster.mates(i, you)) mirror(g, i);

        if (s.stage == .aboard and (state.flight.time >= s.jump_at and doorOpen() or state.flight.time >= state.flight.shut)) {
            s.stage = .falling;
            s.fall = rules.Fall.leave(plane.add(.{ .y = -2 }), state.flight.velocity());
            b.active = true;
            b.body = movement.Player.spawn(s.fall.pos);
            b.prev = s.fall.pos;
            b.yaw = state.flight.heading();
        } else if (s.stage == .falling and b.alive()) {
            if (teams) shepherd(g, i);

            const to = s.target.sub(b.body.pos);
            const far = to.flatLength();
            const yaw = std.math.atan2(to.x, to.z);

            b.prev = b.body.pos;

            if (far > 2) b.yaw = shared.botmind.turnToward(b.yaw, yaw, movement.dt * 1.8);

            drop(s, &b.body, .{ .yaw = yaw, .forward = std.math.clamp(far / 7, 0, 1) });
        }
    }
}

fn mirror(g: *Game, i: usize) void {
    const s = &state.souls[i];
    const lead = me();

    if (lead.stage == .aboard) {
        s.jump_at = 1e9;

        return;
    }

    if (s.jump_at < 1e8) return;

    const ahead = math.flatDir(g.yaw).scale(rules.glide(rules.Flight.height(span)) * 0.45);
    const at = coast.shore(g.player.pos.x + ahead.x, g.player.pos.z + ahead.z);

    s.target = nearTo(g.prng.random(), at);
    s.jump_at = state.flight.time + 0.2 + 0.35 * @as(f32, @floatFromInt(you - i));
}

fn shepherd(g: *Game, i: usize) void {
    const s = &state.souls[i];

    if (s.stage != .falling or !state.roster.mates(i, you) or me().stage != .ground) return;

    if (s.target.sub(g.player.pos).flatLength() > 30) s.target = nearTo(g.prng.random(), g.player.pos);
}

pub fn fly(g: *Game, input: movement.Input) void {
    const s = me();
    const pressed = input.jump and !s.held;

    s.held = input.jump;

    if (s.stage == .aboard) {
        const now = state.flight.time + movement.dt;

        g.player.pos = state.flight.at(now);
        g.player.vel = state.flight.velocity();
        g.player.grounded = false;

        if ((pressed and doorOpen()) or now >= state.flight.shut) {
            s.stage = .falling;
            s.fall = rules.Fall.leave(g.player.pos.add(.{ .y = -2 }), g.player.vel);
            g.player.pos = s.fall.pos;
            haptics.play(.launch, 0.5);
        }

        return;
    }

    const opened = s.fall.canopy;

    drop(s, &g.player, .{ .yaw = g.yaw, .forward = input.forward, .right = input.right, .open = pressed });

    if (s.fall.canopy and !opened) haptics.play(.launch, 0.8);

    if (s.stage == .ground) haptics.landing(4);
}

fn drop(s: *Soul, body: *movement.Player, steer_by: rules.Steer) void {
    const was = s.fall.pos;
    const floor = floorUnder(was);

    s.fall.step(&coast, floor, steer_by, movement.dt);

    var next = within(s.fall.pos);

    if (movement.solidAt(world.pieces, next.add(.{ .y = 0.4 }))) {
        const along: Vec3 = .{ .x = next.x, .y = next.y, .z = was.z };
        const across: Vec3 = .{ .x = was.x, .y = next.y, .z = next.z };

        next = if (!movement.solidAt(world.pieces, along.add(.{ .y = 0.4 }))) along else if (!movement.solidAt(world.pieces, across.add(.{ .y = 0.4 }))) across else .{ .x = was.x, .y = next.y, .z = was.z };
    }

    const under = floorUnder(.{ .x = next.x, .y = @max(next.y, was.y), .z = next.z });

    if (next.y <= under + 0.03) {
        s.stage = .ground;
        s.landed = 0;
        body.* = movement.Player.spawn(.{ .x = next.x, .y = under + 0.02, .z = next.z });
        body.vel = .{ .x = s.fall.vel.x * 0.4, .z = s.fall.vel.z * 0.4 };
        s.fall.pos = body.pos;

        return;
    }

    s.fall.pos = next;
    body.pos = next;
    body.vel = s.fall.vel;
    body.grounded = false;
}

pub fn rescue(g: *Game, i: usize) void {
    const at = if (i == you) g.player.pos else g.bots.items[i].body.pos;
    const home = coast.shore(at.x, at.z);
    const spot = grounded(home.x, home.z).add(.{ .y = 0.1 });

    if (i == you) {
        g.player = movement.Player.spawn(spot);
        g.prev_pos = spot;
    } else {
        g.bots.items[i].body = movement.Player.spawn(spot);
        g.bots.items[i].prev = spot;
    }
}

pub fn filter(g: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    const s = me();

    const heal = c.horn or c.throw_gun;

    c.throw_gun = false;
    c.grenade = false;
    c.fireball = false;

    if (c.fire_pressed or c.reload or c.cycle != 0 or c.quick_swap) s.healing = 0;

    if (airborne() or s.healing > 0) {
        c.fire_down = false;
        c.fire_pressed = false;
        c.aim = false;
        c.reload = false;
        c.select = null;
        c.cycle = 0;
        c.quick_swap = false;
        c.parry = false;
    }

    const held = g.arsenal.current();

    if (held.weapon != knife and held.reserve == 0) {
        c.reload = false;

        if (held.mag == 0) {
            if (c.fire_pressed) haptics.play(.dry, 0.6);

            c.fire_down = false;
            c.fire_pressed = false;
        }
    }

    if (g.dead > 0 or s.stage != .ground or g.match_phase != .live) return;

    if (heal and s.healing <= 0 and s.packs > 0 and g.hp < rules.max_health - 1) {
        s.healing = rules.heal_time;
        g.ads = 0;
    }

    if (c.interact) if (state.near) |i| pickUp(g, i);
}

pub fn refill(held: *Held, full: u16) void {
    held.mag = rules.reloadFrom(full, held.mag, &held.reserve);
}

fn findNear(g: *const Game) void {
    state.near = null;

    if (me().stage != .ground or g.dead > 0) return;

    const at = g.player.center();
    const look = math.flatDir(g.yaw);
    var best: f32 = 1e9;

    for (state.loot[0..state.count], 0..) |l, i| {
        if (!l.active) continue;

        const to = l.pos.sub(at);

        if (@abs(to.x) > reach or @abs(to.z) > reach or @abs(to.y) > 2.2) continue;

        const far = to.flatLength();

        if (far > reach) continue;

        const score = far - 0.8 * (to.x * look.x + to.z * look.z) / @max(far, 0.3);

        if (score >= best) continue;

        best = score;
        state.near = i;
    }
}

pub fn wants(i: usize, item: rules.Item, armed: bool) bool {
    const s = &state.souls[i];

    return switch (item.kind) {
        .gun => true,
        .ammo => armed,
        .heal => s.packs < rules.max_packs,
        .armour => s.armour < rules.plate(item.rarity),
    };
}

fn say(text: [:0]const u8) void {
    state.toast = .{ .text = text, .life = 1.8 };
}

fn armedPlayer(g: *const Game) bool {
    for (g.arsenal.slots) |s| {
        if (s != null) return true;
    }

    return false;
}

fn pickUp(g: *Game, i: usize) void {
    const l = &state.loot[i];
    const s = me();
    const a = &g.arsenal;

    if (!l.active) return;

    if (!wants(you, l.item, armedPlayer(g))) return say(switch (l.item.kind) {
        .ammo => "FIND A GUN FIRST",
        .heal => "MEDKITS FULL",
        else => "ARMOUR FULL",
    });

    switch (l.item.kind) {
        .gun => {
            const held: Held = .{ .weapon = l.item.weapon, .rarity = l.item.rarity, .mag = l.mag, .reserve = l.spare };
            var slot: u8 = if (a.active < rules.gun_limit) a.active else 0;

            for (a.slots[0..rules.gun_limit], 0..) |have, k| {
                if (have != null) continue;

                slot = @intCast(k);

                break;
            }

            const old = a.slots[slot];

            a.slots[slot] = held;
            a.reloading = 0;
            a.equip(slot);
            g.feed.spawn(.{ .kind = .weapon, .weapon = held.weapon, .rarity = held.rarity, .life = 2.5 });
            l.active = false;

            if (old) |o| {
                if (lay(.{ .kind = .gun, .weapon = o.weapon, .rarity = o.rarity }, l.pos, l.phase)) |left| {
                    left.mag = o.mag;
                    left.spare = o.reserve;
                }
            }
        },
        .ammo => {
            for (a.slots[0..rules.gun_limit]) |*have| {
                if (have.*) |*h| h.reserve = @min(999, h.reserve + rules.ammoFor(h.spec().mag));
            }

            say("AMMO");
        },
        .heal => {
            s.packs += 1;
            say("MEDKIT");
        },
        .armour => {
            s.armour = rules.plate(l.item.rarity);
            say(if (l.item.rarity == .common) "LIGHT ARMOUR" else "HEAVY ARMOUR");
        },
    }

    l.active = false;
    haptics.play(.pickup, 1);
}

pub fn soak(slot: usize, amount: f32) f32 {
    if (!active() or state.storming or slot >= rules.fighters) return amount;

    return rules.soak(&state.souls[slot].armour, amount);
}

pub fn struck(by: u8) void {
    if (state.storming) return;

    state.hit_by = by;
    state.hit_t = 0;
}

fn where(g: *const Game, i: usize) Vec3 {
    return if (i == you) g.player.pos else g.bots.items[i].body.pos;
}

fn weather(g: *Game, dt: f32) void {
    state.pulse += dt;

    if (state.pulse < 1) return;

    state.pulse -= 1;

    const now = state.storm.now();

    if (state.roster.over()) return;

    state.storming = true;
    defer state.storming = false;

    for (0..rules.fighters) |i| {
        if (!state.roster.standing[i] or state.souls[i].stage == .aboard) continue;

        const at = where(g, i);

        if (now.circle.holds(at.x, at.z)) continue;

        if (i == you) {
            if (g.dead > 0) continue;

            if (state.hit_t > 8) state.hit_by = rules.nobody;

            g.hit_by = state.hit_by;
            g.hurt(now.damage, .{ .x = now.circle.x, .y = at.y, .z = now.circle.z });

            continue;
        }

        const b = &g.bots.items[i];

        if (!b.alive()) continue;

        b.hp -= now.damage;

        if (b.hp > 0) continue;

        if (b.hurt_t > 8) b.attacker = rules.nobody;

        b.dead = 0;
        b.anim = 0;
        b.deaths +|= 1;

        if (b.attacker < rules.fighters and b.attacker != i) {
            if (b.attacker == you) g.kills += 1 else g.bots.items[b.attacker].kills +|= 1;
        }

        if (game_mod.on_kill) |f| f(b.attacker, @intCast(i));
    }
}

fn spill(g: *Game, i: usize) void {
    const s = &state.souls[i];
    const at = where(g, i);
    const floor = floorUnder(at.add(.{ .y = 0.4 }));

    if (at.y - floor > 30 or coast.away(at.x, at.z) > 0) return;

    const base: Vec3 = .{ .x = at.x, .y = floor, .z = at.z };
    const turn = g.rand() * tau;
    var n: f32 = 0;

    const slip = struct {
        fn aside(b: Vec3, t: f32, k: f32) Vec3 {
            const spot = b.add(.{ .x = @sin(t + k * 1.7), .z = @cos(t + k * 1.7) });

            return if (movement.solidAt(world.pieces, spot.add(.{ .y = 0.1 }))) b else .{ .x = spot.x, .y = floorUnder(spot), .z = spot.z };
        }
    }.aside;

    if (i == you) {
        for (g.arsenal.slots[0..rules.gun_limit]) |have| {
            const h = have orelse continue;
            const l = lay(.{ .kind = .gun, .weapon = h.weapon, .rarity = h.rarity }, slip(base, turn, n), turn) orelse continue;

            l.mag = h.mag;
            l.spare = h.reserve;
            n += 1;
        }
    } else if (g.bots.items[i].weapon != knife) {
        _ = lay(.{ .kind = .gun, .weapon = g.bots.items[i].weapon, .rarity = .common }, slip(base, turn, n), turn);
        _ = lay(.{ .kind = .ammo }, slip(base, turn, 1), turn);
        n = 2;
    }

    if (s.packs > 0) _ = lay(.{ .kind = .heal }, slip(base, turn, n), turn);
}

fn reckon(g: *Game) void {
    for (0..rules.fighters) |i| {
        if (!state.roster.standing[i]) continue;

        const dead = if (i == you) g.dead > 0 else g.bots.items[i].dead >= 0 and g.bots.items[i].active;

        if (!dead) continue;

        const by = if (i == you) state.hit_by else g.bots.items[i].attacker;

        if (!state.roster.fall(i, by)) continue;

        state.souls[i].stage = .out;
        spill(g, i);
    }
}

pub fn tick(g: *Game, dt: f32) void {
    if (!state.live) return;

    state.storm.time += dt;
    state.ticks += 1;
    state.hit_t += dt;
    state.toast.life = @max(0, state.toast.life - dt);

    if (wide()) routes.think(state.ticks);

    layOut(g, dt);
    weather(g, dt);
    reckon(g);
    findNear(g);
    aim(dt);
    stroll(g);

    const s = me();

    if (s.stage == .ground) s.landed += dt;

    if (s.healing > 0 and g.dead <= 0) {
        s.healing -= dt;

        if (s.healing <= 0) {
            s.packs -|= 1;
            g.hp = @min(rules.max_health, g.hp + rules.heal_health);
            haptics.play(.pickup, 0.8);
        }
    }

    observe(g, dt);

    if (state.roster.over()) state.ended += dt;

    if (state.ended > 2.2 or state.left) state.finished = true;
}

fn stroll(g: *Game) void {
    const s = me();

    if (s.stage != .ground or g.dead > 0) return;

    const armed = armedPlayer(g);
    const i = state.near orelse return;
    const l = state.loot[i];

    if (l.item.kind == .gun or !wants(you, l.item, armed)) return;

    if (l.pos.sub(g.player.pos).flatLength() < 1) pickUp(g, i);
}

pub fn finished() bool {
    return state.finished;
}

pub fn won() bool {
    return state.roster.placing(you) == 1 and state.roster.over();
}

fn aim(dt: f32) void {
    const s = me();
    const k = 1 - @exp(-dt * 3.2);
    const back: f32 = switch (s.stage) {
        .aboard => plane_gap,
        .falling => 5.6 + 4.4 * s.fall.bloom,
        else => 0,
    };
    const rise: f32 = switch (s.stage) {
        .aboard => plane_rise,
        .falling => 0.9 + 1.9 * s.fall.bloom,
        else => 0,
    };
    const pivot: f32 = if (s.stage == .aboard) 1 else movement.eye_height;
    const pace = if (s.stage == .ground) 1 - @exp(-dt * 9) else k;

    state.cam_back += (back - state.cam_back) * pace;
    state.cam_rise += (rise - state.cam_rise) * pace;
    state.cam_pivot += (pivot - state.cam_pivot) * k;
}

pub fn planeAt(g: *const Game) Vec3 {
    const alpha = g.accumulator / movement.dt;

    return state.flight.at(state.flight.time - movement.dt * (1 - alpha));
}

pub fn view(g: *const Game) ?game_mod.View {
    if (!active() or !state.live) return null;

    if (watching()) return watchView(g);

    if (g.dead > 0) return null;

    const s = &state.souls[you];

    if (s.stage == .ground and (s.landed > settle_time or state.cam_back < 0.6)) return null;

    if (s.stage == .out) return null;

    const alpha = g.accumulator / movement.dt;
    const forward = math.lookDir(g.yaw, std.math.clamp(g.pitch, -1.45, 1.3));
    const right = forward.cross(math.up).normalize();
    const up = right.cross(forward);
    const base = if (s.stage == .aboard) planeAt(g) else g.prev_pos.lerp(g.player.pos, alpha);
    const eye = base.add(.{ .y = if (s.stage == .ground) movement.eye_height else state.cam_pivot });
    const offset = up.scale(state.cam_rise).sub(forward.scale(state.cam_back));
    const want = @max(offset.length(), 0.01);
    const way = offset.scale(1 / want);
    const block = if (s.stage == .aboard) null else movement.raycast(world.pieces, eye, way, want + 0.4);
    const far = if (block) |h| @max(0.3, h.t - 0.4) else want;

    return .{
        .eye = eye,
        .forward = forward,
        .right = right,
        .up = up,
        .muzzle = eye.add(forward),
        .shoulder = way.scale(far),
        .shoulder_distance = far,
        .flight_camera = true,
    };
}

pub fn foes(i: usize, all: []const shared.botmind.Other, out: []shared.botmind.Other) []const shared.botmind.Other {
    var n: usize = 0;

    for (all) |o| {
        if (o.slot == i or mates(i, o.slot) or state.souls[o.slot].stage != .ground) continue;

        out[n] = o;
        n += 1;
    }

    return out[0..n];
}

fn shunned(s: *const Soul, i: usize) bool {
    return std.mem.indexOfScalar(u16, &s.shun, @intCast(i)) != null;
}

fn shun(s: *Soul, i: usize) void {
    s.shun[s.shun_at] = @intCast(@min(i, loot_most));
    s.shun_at = (s.shun_at + 1) % @as(u8, s.shun.len);
}

fn refuge(g: *Game, at: Vec3, ring: rules.Circle) Vec3 {
    const to: Vec3 = .{ .x = at.x - ring.x, .z = at.z - ring.z };
    const len = @max(to.flatLength(), 0.01);

    for (0..12) |k| {
        const share = 0.35 + 0.35 * g.rand();
        const swing = (g.rand() - 0.5) * @as(f32, @floatFromInt(k)) * 0.5;
        const turn = std.math.atan2(to.x, to.z) + swing;
        const out = @min(len, ring.r * share);
        const spot = floorAt(ring.x + @sin(turn) * out, ring.z + @cos(turn) * out) orelse continue;

        if (reachable(spot)) return spot;
    }

    return grounded(ring.x, ring.z);
}

fn choose(g: *Game, i: usize, at: Vec3, armed: bool) void {
    const s = &state.souls[i];
    const now = state.storm.now();
    const out = now.circle.past(at.x, at.z);
    const next = now.next.past(at.x, at.z);
    const walk = @max(0, next) / 5;
    const hurry = next > 0 and (now.closing or now.left < walk + (if (armed) @as(f32, 14) else 5));

    if (out > -1 or hurry) {
        if (s.errand != .run or now.next.past(s.goal.x, s.goal.z) > 0) {
            s.errand = .run;
            s.goal = refuge(g, at, now.next);
            s.item = loot_most;
            s.lost = 0;
        }

        return;
    }

    if (s.errand == .run and next > -0.5 and s.goal.sub(at).flatLength() > 2) return;

    if (teams and armed) {
        const chief = leader(i);
        const home = where(g, chief);

        if (chief != i and state.souls[chief].stage == .ground and home.sub(at).flatLength() > 26) {
            if (s.errand == .roam and s.goal.sub(home).flatLength() < 14) return;

            s.errand = .roam;
            s.item = loot_most;
            s.lost = 0;
            s.goal = nearTo(g.prng.random(), home);

            return;
        }
    }

    var best: usize = loot_most;
    var most: f32 = if (armed) 2 else -1e9;

    if (state.placed) for (state.loot[0..state.count], 0..) |l, k| {
        if (!l.active or l.item.kind == .ammo or !wants(i, l.item, armed)) continue;

        const far = l.pos.sub(at).flatLength() + @abs(l.pos.y - at.y) * 2;

        if (armed and far > 45) continue;

        const worth: f32 = switch (l.item.kind) {
            .gun => if (!armed) 60 else (rank(l.item.weapon, l.item.rarity) - s.rank) * 14 - 4,
            .heal => 22 - 5 * @as(f32, @floatFromInt(s.packs)),
            .armour => (rules.plate(l.item.rarity) - s.armour) * 0.4,
            .ammo => 0,
        };
        const score = worth - far - @as(f32, if (now.next.holds(l.pos.x, l.pos.z)) 0 else 14);

        if (score <= most or worth <= 0 or shunned(s, k) or !now.circle.holds(l.pos.x, l.pos.z)) continue;

        most = score;
        best = k;
    };

    if (best < loot_most) {
        if (s.item != best) s.lost = 0;

        s.errand = .loot;
        s.item = best;
        s.goal = state.loot[best].pos;

        return;
    }

    if (s.errand == .roam and s.goal.sub(at).flatLength() > 2.5 and now.next.holds(s.goal.x, s.goal.z)) return;

    s.errand = .roam;
    s.item = loot_most;
    s.lost = 0;
    s.goal = at;

    for (0..10) |_| {
        const turn = g.rand() * tau;
        const out_by = @sqrt(g.rand()) * now.next.r * 0.85;
        const spot = floorAt(now.next.x + @sin(turn) * out_by, now.next.z + @cos(turn) * out_by) orelse continue;

        if (!reachable(spot)) continue;

        s.goal = spot;

        break;
    }
}

fn take(g: *Game, i: usize) void {
    const s = &state.souls[i];
    const l = &state.loot[s.item];
    const b = &g.bots.items[i];

    switch (l.item.kind) {
        .gun => {
            if (b.weapon != knife) _ = lay(.{ .kind = .gun, .weapon = b.weapon }, l.pos.add(.{ .x = 0.6 }), l.phase);

            b.weapon = l.item.weapon;
            b.mag = weapons.specs[b.weapon].mag;
            b.reload = 0;
            b.fire_cd = 0.5;
            b.pitch = 0;
            s.rank = rank(b.weapon, l.item.rarity);
        },
        .heal => s.packs += 1,
        .armour => s.armour = rules.plate(l.item.rarity),
        .ammo => {},
    }

    l.active = false;
    s.item = loot_most;
    s.errand = .none;
    s.think = 0;
}

fn head(g: *Game, i: usize, dt: f32) void {
    const b = &g.bots.items[i];
    const s = &state.souls[i];
    const at = b.body.pos;
    const to = s.goal.sub(at);
    const far = to.flatLength();
    var input: movement.Input = .{ .yaw = b.yaw, .sprint = s.errand == .run or b.weapon == knife };

    if (s.lost == 0 or s.goal.sub(at).flatLength() < s.gap - 8) {
        s.gap = s.goal.sub(at).flatLength();
        s.lost = 0;
    }

    s.mark_t += dt;
    s.lost += dt;
    s.way_t -= dt;
    s.detour_t -= dt;

    if (at.sub(s.mark).length() > 1.4) {
        s.mark = at;
        s.mark_t = 0;
    }

    const level = @abs(to.y) < 1.8;

    if (far < 1 and level) {
        s.mark_t = 0;
        b.input = .{ .yaw = b.yaw };

        return;
    }

    if (s.mark_t > 1.6 and s.detour_t < -1) {
        s.detour = sidestep(at, g.rand());
        s.detour_t = 0.8;
        input.jump = true;
    }

    if (s.mark_t > 7 or s.lost > 45) {
        if (s.item < loot_most) shun(s, s.item);

        s.errand = .none;
        s.item = loot_most;
        s.lost = 0;

        if (s.mark_t > 7) unstick(g, i);

        s.mark_t = 0;
        s.think = 0;
    }

    const field = if (wide()) null else fields.get(@intCast(i), nav.goalFor(s.goal), state.ticks);

    if (s.way_t <= 0 or (s.way != null and s.way.?.sub(at).flatLength() < 0.7)) {
        s.way = if (field) |f| f.ahead(at) else if (wide()) routes.toward(i, at, s.goal) else null;
        s.way_t = 0.3;

        if (wide() and at.sub(g.player.pos).flatLength() > unseen and routes.trapped(i)) unstick(g, i);
    }

    const course = if (s.detour_t > 0) s.detour else if (s.way) |w| (if (far < 1.8 and level) to else w.sub(at)) else to;

    b.mind.turnTo(&b.yaw, course, dt, 9);
    b.pitch *= @exp(-dt * 6);

    const heading = math.flatDir(b.yaw);
    const flat = @max(course.flatLength(), 0.01);
    const facing = (heading.x * course.x + heading.z * course.z) / flat;

    input.yaw = b.yaw;
    input.forward = if (facing > 0.2) 1 else 0.25;

    const peek = at.add(heading.scale(1.5));

    if (!dry(peek.x, peek.z) and movement.adrift(world.pieces, peek)) {
        input.forward = 0;

        if (s.detour_t <= 0) s.mark_t += dt * 3;
    }

    b.input = input;
}

fn unstick(g: *Game, i: usize) void {
    const b = &g.bots.items[i];
    const at = b.body.pos;

    for ([_]f32{ 2, 3.5, 5, 8, 14 }) |out| {
        const from = g.rand() * tau;

        for (0..10) |k| {
            const turn = from + @as(f32, @floatFromInt(k)) * tau / 10;
            const spot = floorAt(at.x + @sin(turn) * out, at.z + @cos(turn) * out) orelse continue;

            if (!reachable(spot)) continue;

            b.body = movement.Player.spawn(spot);
            b.prev = spot;
            warps += 1;

            return;
        }
    }
}

fn loadGun(b: *game_mod.Bot, dt: f32) void {
    const spec = weapons.specs[b.weapon];

    if (b.weapon == knife) return;

    b.fire_cd -= dt;

    if (b.reload > 0) {
        b.reload -= dt;

        if (b.reload <= 0) b.mag = spec.mag;
    } else if (b.mag < spec.mag / 2 + 1) b.reload = spec.reload * 1.2;
}

pub fn steer(g: *Game, i: usize, los: bool, dist: f32, dt: f32) bool {
    if (!active()) return false;

    const b = &g.bots.items[i];
    const s = &state.souls[i];

    if (s.stage != .ground) {
        b.input = .{ .yaw = b.yaw };

        return true;
    }

    const at = b.body.pos;
    const armed = b.weapon != knife;
    const now = state.storm.now();
    const out = now.circle.past(at.x, at.z);

    if (b.hurt_t < 0.3) s.healing = 0;

    if (los and dist < @as(f32, if (armed) 62 else 4.5) and out < 10) {
        s.healing = 0;

        return false;
    }

    if (armed and b.hurt_t < 1.2 and out < 0) return false;

    if (armed and out < -4 and s.errand != .run and (b.mind.mode == .fight or b.mind.mode == .hunt) and b.mind.mode_t < 9) return false;

    loadGun(b, dt);

    if (s.healing > 0) {
        s.healing -= dt;
        b.input = .{ .yaw = b.yaw };

        if (s.healing <= 0) {
            s.packs -|= 1;
            b.hp = @min(b.max_hp, b.hp + rules.heal_health);
        }

        return true;
    }

    if (s.packs > 0 and b.hp < b.max_hp * 0.62 and b.hurt_t > 2.5 and out < -2) {
        s.healing = rules.heal_time;

        return true;
    }

    if (s.item < loot_most) {
        const l = state.loot[s.item];

        if (!l.active) {
            s.item = loot_most;
            s.errand = .none;
            s.think = 0;
        } else if (l.pos.sub(at).flatLength() < grab and @abs(l.pos.y - at.y) < 1.8) take(g, i);
    }

    s.think -= dt;

    if (s.think <= 0) {
        choose(g, i, at, armed);
        s.think = 0.45 + 0.2 * g.rand();
    }

    head(g, i, dt);

    return true;
}

pub fn drive(g: *Game, c: *game_mod.Controls, dt: f32) void {
    if (!auto or !playing(g) or g.dead > 0) return;

    const s = me();

    c.* = .{};

    if (s.stage == .aboard) {
        if (s.jump_at <= 0 and state.placed) {
            s.target = landing(g.prng.random(), you) orelse coast.shore(0, 0);
            s.jump_at = @max(state.flight.open + 0.2, jumpTime(s.target, 0.5));
        }

        c.jump = s.jump_at > 0 and state.flight.time >= s.jump_at and @mod(state.flight.time, 0.4) < 0.2;

        return;
    }

    const at = g.player.pos;

    if (s.stage == .falling) {
        const to = s.target.sub(at);

        g.yaw = shared.botmind.turnToward(g.yaw, std.math.atan2(to.x, to.z), dt * 1.5);
        g.pitch += (-0.35 - g.pitch) * @min(1, dt * 2);
        c.forward = std.math.clamp(to.flatLength() / 7, 0, 1);

        return;
    }

    const armed = armedPlayer(g);

    if (armed and g.arsenal.active == game_mod.knife_slot) c.select = if (g.arsenal.slots[0] != null) 0 else 1;

    const eye = g.player.eye();
    var foe: ?Vec3 = null;
    var near: f32 = if (armed) 55 else 4;

    for (g.bots.items, 0..) |b, i| {
        if (i >= you or !b.alive() or state.souls[i].stage != .ground or mates(you, i)) continue;

        const to = b.chest().sub(eye);
        const far = to.length();

        if (far >= near or movement.raycast(world.pieces, eye, to.scale(1 / @max(far, 0.01)), far - 0.3) != null) continue;

        near = far;
        foe = b.chest();
    }

    if (foe) |spot| {
        const to = spot.sub(eye);
        const yaw = std.math.atan2(to.x, to.z);
        const pitch = std.math.atan2(to.y, to.flatLength());
        const swing = @mod(yaw - g.yaw + std.math.pi, tau) - std.math.pi;

        g.yaw += std.math.clamp(swing, -dt * 7, dt * 7);
        g.pitch += std.math.clamp(pitch - g.pitch, -dt * 5, dt * 5);
        c.right = if (@mod(g.time, 1.8) < 0.9) 1 else -1;
        c.forward = if (near > 25 or !armed) 1 else 0;

        if (@abs(swing) < 0.06 + 0.4 / near) {
            c.fire_down = true;
            c.fire_pressed = @mod(g.time, 0.3) < 0.15;
        }

        return;
    }

    if (s.healing > 0) return;

    if (g.hp < 60 and s.packs > 0 and g.since_hurt > 2) {
        c.horn = true;

        return;
    }

    const held = g.arsenal.current();

    if (armed and held.weapon != knife and held.mag < held.spec().mag / 2 and held.reserve > 0) c.reload = true;

    if (s.item < loot_most) {
        const l = state.loot[s.item];

        if (!l.active) {
            s.item = loot_most;
            s.errand = .none;
            s.think = 0;
        } else if (l.pos.sub(at).flatLength() < 1.6 and state.near != null) c.interact = true;
    }

    s.think -= dt;

    if (s.think <= 0) {
        if (armed) s.rank = rank(held.weapon, held.rarity);

        choose(g, you, at, armed);
        s.think = 0.5;
    }

    if (s.lost == 0 or s.goal.sub(at).flatLength() < s.gap - 8) {
        s.gap = s.goal.sub(at).flatLength();
        s.lost = 0;
    }

    s.mark_t += dt;
    s.lost += dt;
    s.way_t -= dt;
    s.detour_t -= dt;

    if (at.sub(s.mark).length() > 1.4) {
        s.mark = at;
        s.mark_t = 0;
    }

    const to = s.goal.sub(at);

    const level = @abs(to.y) < 1.8;

    if (to.flatLength() < 0.8 and level) {
        s.mark_t = 0;

        return;
    }

    if (s.mark_t > 1.6 and s.detour_t < -1) {
        s.detour = sidestep(at, g.rand());
        s.detour_t = 0.8;
        c.jump = true;
    }

    if (s.mark_t > 7 or s.lost > 45) {
        if (s.item < loot_most) shun(s, s.item);

        s.errand = .none;
        s.item = loot_most;
        s.lost = 0;
        s.mark_t = 0;
        s.think = 0;
    }

    const field = if (wide()) null else fields.get(you, nav.goalFor(s.goal), state.ticks);

    if (s.way_t <= 0) {
        s.way = if (field) |f| f.ahead(at) else if (wide()) routes.toward(you, at, s.goal) else null;
        s.way_t = 0.2;
    }

    const course = if (s.detour_t > 0) s.detour else if (s.way) |w| (if (to.flatLength() < 1.8 and level) to else w.sub(at)) else to;

    g.yaw = shared.botmind.turnToward(g.yaw, std.math.atan2(course.x, course.z), dt * 5);
    g.pitch += (-0.06 - g.pitch) * @min(1, dt * 4);
    c.forward = 1;
    c.sprint = true;
}
