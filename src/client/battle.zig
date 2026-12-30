const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const game_mod = @import("game.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const captains = @import("captains.zig");
const downcam = @import("downcam.zig");
const guided = shared.guided;
const sortie = @import("sortie.zig");
const battleplay = @import("battleplay.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const haptics = @import("haptics.zig");
const lava = @import("lava.zig");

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

const you: usize = game_mod.you;

pub const loot_most = 512;
const plane_gap: f32 = 46;
const plane_rise: f32 = 11;
const settle_time: f32 = 0.55;
const wide_play: f32 = 400;
const watch_back: f32 = 3.6;
const watch_rise: f32 = 0.3;
const crew_size = 15;
const spare_time: f32 = 4;
const back_time = rules.back_time;
const pick_time: f32 = 1.4;
const wait_most: f32 = 15;
const count_time: f32 = 3;
pub var guard_time: f32 = 3;
const solo_goal = rules.solo_goal;
const team_goal = rules.team_goal;
const round_time: f32 = 600;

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
    gone: f32 = 0,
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
    ended: f32 = 0,
    finished: bool = false,
    hit_by: u8 = rules.nobody,
    hit_t: f32 = 60,
    cam_sag: f32 = 0,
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
    kills: [rules.fighters]u16 = @splat(0),
    guard: [rules.fighters]f32 = @splat(0),
    deaths: [rules.fighters]u16 = @splat(0),
    picking: bool = false,
    go: bool = false,
    first: bool = true,
    lead_in: f32 = 0,
    clock: f32 = round_time,
    back: f32 = 0,
    taken_by: u8 = rules.nobody,
    sear: f32 = 0,
};

pub var on = false;
pub var teams = false;
pub var auto = false;
pub var state: State = .{};
pub var span: f32 = 100;

var coast: rules.Coast = .{};
var probe: nav.Field = .{};
var probe_at: Vec3 = .{};

pub fn active() bool {
    return on;
}

pub fn online() bool {
    return on and game_mod.online;
}

pub fn openingHints() bool {
    const link = @import("net.zig");
    if (online() and !link.clockKnown()) return true;
    const duration = if (online()) @as(f32, @floatFromInt(shared.net.matchMinutes(link.clock.minutes))) * 60 else round_time;
    return duration - state.clock < 60;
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

pub fn parked() usize {
    return if (shared.maps.battle.current()) |m| m.jets.len else 0;
}

pub fn holding() bool {
    return active() and state.live and (state.first or state.lead_in > 0);
}

pub fn picking() bool {
    return active() and state.live and state.picking and !state.finished;
}

pub fn accept() void {
    state.go = true;
}

pub fn wait() f32 {
    return if (state.first) 0 else @max(0, back_time - state.back);
}

pub fn goal() u16 {
    return if (teams) team_goal else solo_goal;
}

pub fn score(slot: usize) u16 {
    if (!teams) return state.kills[slot];
    if (online() and state.roster.side[slot] < 2) return @import("battleonline.zig").score[state.roster.side[slot]];

    var sum: u16 = 0;

    for (state.kills, 0..) |k, i| {
        if (i == slot or state.roster.mates(i, slot)) sum += k;
    }

    return sum;
}

pub fn rivalScore() u16 {
    var most: u16 = 0;

    for (0..rules.fighters) |i| {
        if (i != you and !mates(you, i) and state.roster.standing[i]) most = @max(most, score(i));
    }

    return most;
}

pub fn placing() u8 {
    var n: u8 = 1;

    for (0..rules.fighters) |i| {
        if (i == you or mates(you, i) or !state.roster.standing[i] or score(i) <= score(you)) continue;

        const counted = for (0..i) |k| {
            if (mates(k, i)) break true;
        } else false;

        n += @intFromBool(!counted);
    }

    return n;
}

pub fn recall(bot: u8) void {
    state.souls[bot] = .{ .stage = .out, .gone = back_time };
}

pub fn wrecked(g: *Game, from: Vec3) void {
    if (!playing(g)) return;
    if (online()) {
        @import("battleonline.zig").wrecked = true;
        return;
    }

    const by = @import("arms.zig").by;

    fired(you);

    if (by != you and by != rules.nobody) g.hit_by = by;

    g.hurt(1e6, from);
}

pub fn spared() bool {
    if (!active() or !state.live) return false;

    const s = me();

    return state.first or state.lead_in > 0 or s.stage != .ground or s.landed < spare_time;
}

pub fn sheltered() bool {
    return spared();
}

pub fn watching() bool {
    return false;
}

pub fn leave() void {
    state.left = true;
}

pub fn doorOpen() bool {
    return state.flight.doorOpen(&coast);
}

pub fn height(pos: Vec3) f32 {
    return @max(0, pos.y - floorUnder(pos));
}

pub fn dry(x: f32, z: f32) bool {
    const y = terrain.height(x, z);

    if (y < movement.kill_y + 6 or terrain.waterSurface(x, z) != null or lava.beside(x, z)) return false;

    return !movement.adrift(world.pieces, .{ .x = x, .y = y, .z = z });
}

pub fn wide() bool {
    return active() and terrain.play > wide_play;
}

fn floorAt(x: f32, z: f32) ?Vec3 {
    return if (wide()) routes.floorAt(x, z) else nav.floorAt(x, z);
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

fn floorUnder(pos: Vec3) f32 {
    const from = pos.add(.{ .y = 0.7 });
    const hit = movement.raycast(world.pieces, from, .{ .y = -1 }, 600) orelse return terrain.height(pos.x, pos.z);

    return from.y - hit.t;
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

    survey();

    const heart = probe_at;
    const summit = if (wide()) peak() - 110 else 0;

    state = .{ .live = true, .placed = true, .picking = !auto };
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

        b.* = .{};
        s.* = .{ .stage = .out, .gone = back_time };
    }

    me().* = .{ .stage = .ground };
    g.parkVehicles();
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

pub fn seat(_: *Game) void {
    if (!state.live) return;

    state.go = auto;

    if (auto or std.c.getenv("DF_KEYTEST") != null) sortie.fromEnv();
}

pub fn step(_: *Game) void {}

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

pub fn bail(g: *Game, i: usize, at: Vec3, vel: Vec3) void {
    const s = &state.souls[i];

    s.stage = .falling;
    s.fall = rules.Fall.leave(at, vel);
    s.held = true;
    s.healing = 0;
    s.target = coast.shore(at.x + vel.x * 2, at.z + vel.z * 2);

    var body = movement.Player.spawn(at);

    body.vel = s.fall.vel;
    body.grounded = false;

    if (i == you) {
        g.player = body;
        g.prev_pos = at;
    } else {
        g.bots.items[i].body = body;
        g.bots.items[i].prev = at;
    }
}

pub fn floorBelow(at: Vec3) f32 {
    return floorUnder(at);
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

pub fn filter(_: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    c.fireball = false;

    if (airborne() or holding()) {
        c.fire_down = false;
        c.fire_pressed = false;
        c.aim = false;
        c.reload = false;
        c.select = null;
        c.cycle = 0;
        c.quick_swap = false;
        c.parry = false;
        c.grenade = false;
        c.throw_gun = false;
    }
}

pub fn hops(g: *const Game, c: game_mod.Controls) bool {
    if (!active() or !c.interact or g.dead > 0 or g.match_phase != .live) return false;

    return me().stage == .ground and (rl.IsKeyPressed(rl.KEY_E) or !(air.flying() or driving.driving() or arms.riding()));
}

pub fn soak(slot: usize, amount: f32) f32 {
    if (!active() or slot >= rules.fighters) return amount;

    return rules.soak(&state.souls[slot].armour, amount);
}

pub fn protect(slot: usize) void {
    if (!active() or slot >= rules.fighters) return;

    state.guard[slot] = guard_time;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);

        if (captains.pilotOf(t) == @as(u8, @intCast(slot))) arms.forget(t);
    }
}

pub fn protected(slot: usize) bool {
    return active() and slot < rules.fighters and state.guard[slot] > 0;
}

pub fn warded(t: guided.Target) bool {
    return if (captains.pilotOf(t)) |slot| protected(slot) else false;
}

pub fn fired(slot: usize) void {
    if (slot < rules.fighters) state.guard[slot] = 0;
}

pub fn struck(by: u8) void {
    state.taken_by = by;
    state.hit_by = by;
    state.hit_t = 0;
}

pub fn scorch(g: *Game, dt: f32) void {
    if (!lava.active() or state.ended > 0) return;

    state.sear += dt;

    if (state.sear < lava.sear_step) return;

    state.sear -= lava.sear_step;

    const was = arms.by;

    arms.by = rules.nobody;
    defer arms.by = was;

    for (g.vehicles, 0..) |v, i| {
        if (v.alive() and lava.touches(v.pos)) driving.damage(g, i, v.spec().hp * lava.sear_share, v.pos);
    }

    for (samtruck.trucks, 0..) |t, i| {
        if (t.active and t.alive() and lava.touches(t.pos)) samtruck.damage(g, i, shared.samtruck.max_hp * lava.sear_share, t.pos);
    }

    if (me().stage == .ground and g.dead <= 0 and !driving.driving() and lava.touches(g.player.pos)) g.hurt(rules.max_health * lava.sear_share, g.player.pos.sub(.{ .y = 1 }));
}

fn reckon(g: *Game) void {
    for (0..rules.fighters) |i| {
        const s = &state.souls[i];

        if (!state.roster.standing[i] or s.stage == .out) continue;

        const b = if (i == you) null else &g.bots.items[i];
        const dead = if (b) |x| x.dead >= 0 or !x.active else g.dead > 0;

        if (!dead) continue;

        const by: usize = if (b) |x| x.attacker else if (state.hit_t < 12) state.taken_by else rules.nobody;

        s.* = .{ .stage = .out };
        state.deaths[i] += 1;

        if (i == you) state.back = 0;

        if (by < rules.fighters and by != i and !mates(by, i)) state.kills[by] += 1;
    }
}

fn enlist(g: *Game, i: usize) bool {
    const b = &g.bots.items[i];
    const kills: u8 = @intCast(@min(255, state.kills[i]));
    const deaths: u8 = @intCast(@min(255, state.deaths[i]));
    const weapon = g.botWeapon();

    b.* = .{ .active = true, .weapon = weapon, .mag = weapons.specs[weapon].mag, .hp = rules.max_health, .max_hp = rules.max_health, .fire_cd = 1 + g.rand(), .anim = g.rand() * 3, .kills = kills, .deaths = deaths };
    b.body = movement.Player.spawn(g.player.pos);

    if (sortie.enlist(g, @intCast(i))) {
        protect(i);

        return true;
    }

    b.active = false;

    return false;
}

pub fn tick(g: *Game, dt: f32) void {
    if (!state.live) return;

    state.ticks += 1;
    state.hit_t += dt;
    state.toast.life = @max(0, state.toast.life - dt);

    if (!state.first and state.lead_in > 0) state.lead_in -= dt;

    if (!holding() and state.ended == 0) state.clock = @max(0, state.clock - dt);

    if (!holding()) for (&state.guard) |*left| {
        left.* = @max(0, left.* - dt);
    };

    battleplay.fell(g, dt);
    downcam.step(dt);
    scorch(g, dt);
    reckon(g);
    aim(dt);

    var tried = false;

    for (0..you) |i| {
        const s = &state.souls[i];

        if (!state.roster.standing[i] or s.stage != .out) continue;

        s.gone += dt;

        if (s.gone < back_time or tried) continue;

        tried = !state.first;

        if (enlist(g, i)) s.* = .{ .stage = .ground };
    }

    const s = me();

    if (s.stage == .ground) s.landed += dt;

    if (s.stage == .out) {
        state.back += dt;

        if (state.back > pick_time and !downcam.busy() and !state.picking and state.ended == 0) state.picking = true;
        if ((auto and !downcam.busy()) or state.back > wait_most) state.go = true;
    }

    if (state.picking or state.go) if (state.go and wait() <= 0 and state.ended == 0 and sortie.deploy(g)) {
        state.picking = false;
        state.go = false;
        me().* = .{ .stage = .ground };
        protect(you);

        if (state.first) state.lead_in = count_time;

        state.first = false;
    };

    if (rivalScore() >= goal() or score(you) >= goal() or state.clock <= 0) state.ended += dt;

    if (state.ended > 2.2) {
        state.finished = true;
        state.picking = false;
    }
}

pub fn finished() bool {
    return state.finished;
}

fn aim(dt: f32) void {
    const s = me();
    const k = 1 - @exp(-dt * 3.2);
    const back: f32 = switch (s.stage) {
        .aboard => plane_gap,
        .falling => 4.2 + 5.2 * s.fall.open() + 1.6 * @min(1, s.fall.vel.length() / 60) * (1 - s.fall.open()),
        else => 0,
    };
    const rise: f32 = switch (s.stage) {
        .aboard => plane_rise,
        .falling => 1.1 + 1.5 * s.fall.open(),
        else => 0,
    };
    const pivot: f32 = if (s.stage == .aboard) 1 else movement.eye_height;
    const pace = if (s.stage == .ground) 1 - @exp(-dt * 9) else k;

    const heave = if (s.stage == .falling and s.fall.canopy) std.math.clamp((s.fall.pull.y - 9.81) * 0.045, -0.6, 1.7) else 0;

    state.cam_sag += (heave - state.cam_sag) * (1 - @exp(-dt * 5));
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

    if (g.dead > 0) return null;

    const s = &state.souls[you];

    if (s.stage == .ground and (s.landed > settle_time or state.cam_back < 0.6)) return null;

    if (s.stage == .out) return null;

    const alpha = g.accumulator / movement.dt;
    const forward = math.lookDir(g.yaw, std.math.clamp(g.pitch, -1.45, 1.3));
    const right = forward.cross(math.up).normalize();
    const up = right.cross(forward);
    const base = if (s.stage == .aboard) planeAt(g) else g.prev_pos.lerp(g.player.pos, alpha);
    const eye = base.add(.{ .y = if (s.stage == .ground) movement.eye_height - g.stoop else state.cam_pivot - state.cam_sag });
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

    const safe = spared();

    for (all) |o| {
        if (o.slot == i or mates(i, o.slot) or state.souls[o.slot].stage != .ground or (safe and o.slot == you)) continue;

        out[n] = o;
        n += 1;
    }

    return out[0..n];
}

fn shun(s: *Soul, i: usize) void {
    s.shun[s.shun_at] = @intCast(@min(i, loot_most));
    s.shun_at = (s.shun_at + 1) % @as(u8, s.shun.len);
}

pub fn steer(_: *Game, _: usize, _: bool, _: f32, _: f32) bool {
    return false;
}

pub fn drive(g: *Game, c: *game_mod.Controls, dt: f32) void {
    if (battleplay.on and active()) battleplay.play(g, c, dt);
    if (holding() or picking()) c.* = .{};
}
