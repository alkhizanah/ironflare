const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const ride = @import("ride.zig");
const audio = @import("audio.zig");
const brawlart = @import("brawlart.zig");
const brawlpose = @import("brawlpose.zig");
const nitrofx = @import("nitrofx.zig");
const weapons = @import("shared").weapons;
const energy = @import("energy.zig");
const haptics = @import("haptics.zig");
const leanlatch = @import("leanlatch.zig");

const Game = game_mod.Game;
const Controls = game_mod.Controls;
const Vec3 = shared.math.Vec3;
const rules = shared.brawl;
const race = shared.race;
const vehicle = shared.vehicle;
const terrain = shared.terrain;

pub var field: rules.Field = .{};
pub var disabled = false;
pub var online = false;
pub var cursor: u32 = 0;
pub var intents: [rules.slots]rules.Intent = @splat(.{});
var aim_camera: ?rl.Camera3D = null;
pub var benchmark_bazooka = false;

pub fn setAimCamera(camera: rl.Camera3D) void {
    aim_camera = camera;
}
pub var lean_view: f32 = 0;
var previous_lean: [rules.slots]f32 = @splat(0);
pub var dealt: f32 = 0;
pub var cam_kick: f32 = 0;
pub var riding_bike = false;
pub var push: f32 = 0;
pub var focus: Vec3 = .{};
pub var outer: Vec3 = .{};
var latched: Controls = .{};
pub var online_input: shared.raceroom.FightInput = .{};

pub fn collect(c: Controls) void {
    latched.fire_pressed = latched.fire_pressed or c.fire_pressed;
    latched.kick = latched.kick or c.kick;
    latched.grab = latched.grab or c.grab;
    latched.block = latched.block or c.block;
    latched.reload = latched.reload or c.throw_gun;
    latched.shoot_pressed = latched.shoot_pressed or c.shoot_pressed;
    latched.next_target = latched.next_target or c.next_target;
    latched.strike = .{ latched.strike[0] or c.strike[0], latched.strike[1] or c.strike[1] };
    latched.select = c.select orelse latched.select;
    latched.cycle = std.math.clamp(latched.cycle + c.cycle, -1, 1);
}

fn take(c: Controls) Controls {
    var out = c;

    out.fire_pressed = latched.fire_pressed;
    out.kick = latched.kick;
    out.grab = latched.grab;
    out.block = latched.block;
    out.reload = latched.reload;
    out.shoot_pressed = latched.shoot_pressed;
    out.next_target = latched.next_target;
    out.strike = latched.strike;
    out.select = latched.select;
    out.cycle = latched.cycle;
    latched = .{};

    return out;
}
pub var taken: f32 = 0;
pub var banner: f32 = 0;
pub var banner_tool: rules.Tool = .fists;
pub var banner_kind: rules.EventKind = .knockout;

pub const Pop = struct { pos: Vec3 = .{}, value: u16 = 0, life: f32 = 0, player: bool = false };

pub var pops: [24]Pop = @splat(.{});

pub const Tumble = struct {
    active: bool = false,
    landed: bool = false,
    prev: Vec3 = .{},
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    age: f32 = 0,
    down: f32 = 0,
    flight: f32 = 1,
    roll: f32 = 0,

    pub fn flip(t: Tumble) f32 {
        const k = shared.math.clamp01(t.age / t.flight);

        return std.math.tau * k;
    }

    pub fn pose(t: Tumble) f32 {
        return if (t.landed) 0.75 + t.down * 2.2 else 0.2 + 0.55 * shared.math.clamp01(t.age / t.flight);
    }
};

pub var tumbles: [rules.slots]Tumble = @splat(.{});

const fall_gravity: f32 = 13;
const gun_warmup: f32 = 9;
const lie_height: f32 = 0.17;

const Bot = struct { cool: f32 = 0, burst: f32 = 0, rest: f32 = 0, threat: bool = false, heavy: f32 = 0, block: f32 = 0, gun: f32 = 0, low: bool = false, draw: ?rules.Tool = null, mark: u8 = 0 };

var bots: [rules.slots]Bot = @splat(.{});
var tick_count: u32 = 0;

pub fn start(g: *Game) void {
    field.init(0x5eed + @as(u32, @intCast(g.race.config.player_car)) * 31, g.vehicles[0..race.racer_count]);
    field.pieces = shared.world.pieces;
    aim_camera = null;

    if (g.vehicles[race.player_slot].twoWheeled()) field.arm(race.player_slot, .bat);

    if (!online) syncLoadout(g, !g.vehicles[race.player_slot].twoWheeled());

    if (benchmark_bazooka) {
        field.give(race.player_slot, rules.boomer, 0);
        field.arm(race.player_slot, rules.boomer);
        field.fighters[race.player_slot].mags[rules.boomer.weapon()] = 1;
    }

    if (std.c.getenv("DF_RACE_ARSENAL") != null) {
        field.arsenal(race.player_slot);

        if (g.vehicles[race.player_slot].twoWheeled()) field.arm(race.player_slot, rules.pistol);
    }

    if (std.c.getenv("DF_BRAWL_TOOL")) |name| {
        if (named(std.mem.sliceTo(name, 0))) |tool| {
            field.arm(race.player_slot, tool);

            if (tool.gun()) field.fighters[race.player_slot].mags[tool.weapon()] = rules.gunSpec(tool).mag;
        }
    }

    if (std.c.getenv("DF_BRAWL_MAG")) |raw| {
        const me = &field.fighters[race.player_slot];

        if (me.tool.gun()) me.mags[me.tool.weapon()] = std.fmt.parseInt(u16, std.mem.sliceTo(raw, 0), 10) catch 0;
    }

    if (std.c.getenv("DF_BRAWL_OWNHULL")) |raw| field.fighters[race.player_slot].hull = std.fmt.parseFloat(f32, std.mem.sliceTo(raw, 0)) catch 1;

    if (std.c.getenv("DF_BRAWL_RELOADING")) |raw| field.fighters[race.player_slot].reload = std.fmt.parseFloat(f32, std.mem.sliceTo(raw, 0)) catch 0;

    cursor = field.event_head;
    intents = @splat(.{});
    bots = @splat(.{});
    pops = @splat(.{});
    lean_view = 0;
    previous_lean = @splat(0);
    lean_latch.reset();
    dealt = 0;
    taken = 0;
    banner = 0;
    tick_count = 0;
    tumbles = @splat(.{});
    rules.knocked = @splat(false);
    brawlpose.reset();
    latched = .{};
    online_input = .{};
    push = 0;

    brawlart.preload();

    if (testing()) {
        for (field.onRoad(), 0..) |p, k| std.debug.print("BRAWL pickup {d} {s} d={d:.0} lateral={d:.1} rail={d:.1} road={d:.1}\n", .{ k, rules.spec(p.tool).name, p.distance, p.lateral, terrain.rail(p.pos.x, p.pos.z), terrain.roadDistance(p.pos.x, p.pos.z) });
    }
}

pub fn syncLoadout(g: *const Game, hold: bool) void {
    const slot = race.player_slot;

    for (g.arsenal.slots) |owned| {
        const h = owned orelse continue;
        const tool = rules.Tool.fromWeapon(h.weapon);

        if (tool.gun()) field.give(slot, tool, 0);
    }

    if (!hold or g.arsenal.active >= g.arsenal.slots.len) return;

    const current = g.arsenal.slots[g.arsenal.active] orelse return;
    const tool = rules.Tool.fromWeapon(current.weapon);

    if (tool.gun()) field.arm(slot, tool);
}

pub fn focusGun(g: *Game) ?u8 {
    const tool = field.fighters[race.player_slot].tool;
    var first: ?u8 = null;

    for (g.arsenal.slots, 0..) |owned, k| {
        const h = owned orelse continue;

        if (first == null) first = @intCast(k);

        if (tool.gun() and rules.Tool.fromWeapon(h.weapon) == tool) {
            g.arsenal.active = @intCast(k);

            return h.weapon;
        }
    }

    const live = g.arsenal.active < g.arsenal.slots.len and g.arsenal.slots[g.arsenal.active] != null;

    if (!live) g.arsenal.active = first orelse 0;

    const kept = g.arsenal.slots[g.arsenal.active] orelse return null;

    return kept.weapon;
}

pub fn dropReplaced(g: *const Game, old: ?u8) void {
    const weapon = old orelse return;

    for (g.arsenal.slots) |owned| {
        const h = owned orelse continue;

        if (h.weapon == weapon) return;
    }

    const tool = rules.Tool.fromWeapon(weapon);

    if (tool.gun()) field.fighters[race.player_slot].owned &= ~tool.bit();
}

fn named(text: []const u8) ?rules.Tool {
    if (std.meta.stringToEnum(enum { fists, bat, chain, axe, hammer, sword }, text)) |t| return @fromBackingInt(@intCast(@backingInt(t)));

    for (rules.gun_list) |t| {
        if (std.ascii.eqlIgnoreCase(rules.spec(t).name, text)) return t;
    }

    return null;
}

pub var lean_latch: leanlatch.Latch = .{};

pub fn feedLean(down: bool) void {
    lean_latch.feed(down);
}

fn leanCleared(g: *const Game, slot: usize) bool {
    const car = g.vehicles[slot];

    return !g.race.driving() or g.race.crashed(slot) or !car.alive() or car.down > 0 or car.thrown or driving.seat != slot or driving.place != 0;
}

pub fn riderLean(slot: usize, alpha: f32) f32 {
    return previous_lean[slot] + (field.fighters[slot].lean - previous_lean[slot]) * alpha;
}

pub fn tickOnline(g: *Game, c: Controls, dt: f32) void {
    const input = take(c);
    playerIntent(g, input);
    const intent = intents[race.player_slot];
    const FightInput = shared.raceroom.FightInput;

    online_input.flags &= ~@as(u8, FightInput.fire);
    if (intent.fire) online_input.flags |= FightInput.fire;
    if ((!riding_bike and input.fire_pressed) or (riding_bike and intent.fire and input.shoot_pressed)) online_input.flags |= FightInput.tap;
    if (intent.reload) online_input.flags |= FightInput.reload;
    if (intent.next_target) online_input.flags |= FightInput.target;
    if (intent.cycle != 0) online_input.cycle = intent.cycle;
    if (intent.select) |selection| online_input.select = selection;
    online_input.angles(intent.aim_yaw, intent.aim_pitch);

    const slot = race.player_slot;
    const car = g.vehicles[slot];
    const f = &field.fighters[slot];
    const clear = car.remote or car.twoWheeled() or leanCleared(g, slot) or !g.race.canDrive(slot);

    previous_lean[slot] = f.lean;
    f.updateLean(!clear and intent.lean, dt);
}

pub fn setRemoteLean(slot: usize, leaning: bool, dt: f32) void {
    const f = &field.fighters[slot];
    f.updateLean(leaning, dt);
    previous_lean[slot] = f.lean;
}

pub fn fighter(slot: usize) rules.Fighter {
    return field.fighters[slot];
}

pub fn bikeAimPoint(g: *const Game) Vec3 {
    const i = race.player_slot;
    const alpha = g.accumulator / shared.movement.dt;
    const car = g.vehicles[i].eased(alpha);

    if (field.aimPoint(&g.vehicles, i)) |point| {
        const target = g.vehicles[field.fighters[i].lock];

        return point.add(target.prev.lerp(target.pos, alpha).sub(target.pos));
    }

    return field.muzzleOf(car, i).add(car.forward().scale(rules.gunSpec(field.fighters[i].tool).range));
}

pub fn tick(g: *Game, c: Controls) void {
    const dt = shared.movement.dt;
    const cars = g.vehicles[0..race.racer_count];

    tick_count +%= 1;
    var fresh = take(c);
    if (benchmark_bazooka) benchmarkInput(g, &fresh);

    playerIntent(g, if (testing()) scripted(g, fresh) else fresh);
    if (benchmark_bazooka) intents[race.player_slot].lean = true;

    for (0..race.racer_count) |i| {
        if (i != race.player_slot) botIntent(g, i, dt);
    }

    for (&previous_lean, &field.fighters) |*prev, *f| prev.* = f.lean;
    field.step(&g.race, cars, &intents, dt);

    warnBots(g);
    drain(g);
    tumble(g, dt);
}

fn benchmarkInput(g: *Game, c: *Controls) void {
    const car = g.vehicles[race.player_slot];
    const forward = car.forward();
    var at = car.center().add(forward.scale(35));
    var nearest: f32 = 90;

    for (g.vehicles[0..race.racer_count], 0..) |rival, slot| {
        if (slot == race.player_slot or g.race.crashed(slot) or !rival.alive()) continue;

        const delta = rival.center().sub(car.pos);
        const gap = delta.length();
        if (gap >= nearest or delta.dot(forward) < 2) continue;

        nearest = gap;
        at = rival.center();
    }

    const eye = if (aim_camera) |cam| Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z } else car.center();
    const delta = at.sub(eye);
    g.yaw = std.math.atan2(delta.x, delta.z);
    g.pitch = std.math.atan2(delta.y, delta.flatLength());
    c.fire_down = true;
}

fn beyond(g: *const Game, slot: usize, at: Vec3) f32 {
    const t = &shared.race.route.track;
    const on = t.project(at, g.race.racers[slot].hint, 14);
    const sample = t.at(on.index);

    return @max(-on.lateral - sample.left, on.lateral - sample.width_right) + 0.4;
}

fn throwRider(g: *Game, slot: usize, away: Vec3) void {
    const car = g.vehicles[slot];
    const from = car.pos.add(.{ .y = car.spec().seat + 0.25 });
    const vel = car.forward().scale(car.speed * 0.65).add(away.scale(3.4)).add(.{ .y = 3.8 });
    const height = @max(0, from.y - terrain.height(from.x, from.z) - lie_height);
    const flight = (vel.y + @sqrt(vel.y * vel.y + 2 * fall_gravity * height)) / fall_gravity;

    tumbles[slot] = .{ .active = true, .prev = from, .pos = from, .vel = vel, .yaw = car.yaw, .flight = @max(flight, 0.3) };
}

fn tumble(g: *Game, dt: f32) void {
    for (g.vehicles[0..race.racer_count], 0..) |*car, slot| {
        if (!car.twoWheeled() or !car.thrown) continue;

        car.thrown = false;

        if (!tumbles[slot].active) throwRider(g, slot, car.right().scale(-car.down_side));
    }

    for (&tumbles, 0..) |*t, slot| {
        if (!t.active) continue;

        const car = g.vehicles[slot];

        if (!g.race.crashed(slot) and car.down <= 0 and car.righting <= 0) {
            t.active = false;

            continue;
        }

        t.age += dt;
        t.prev = t.pos;
        t.vel.y -= fall_gravity * dt;

        var next = t.pos.add(t.vel.scale(dt));

        if (beyond(g, slot, next) > @max(0, beyond(g, slot, t.pos))) {
            next.x = t.pos.x;
            next.z = t.pos.z;
            t.vel.x *= -0.25;
            t.vel.z *= -0.25;
        }

        const floor = terrain.height(next.x, next.z) + lie_height;

        if (next.y <= floor) {
            next.y = floor;

            if (!t.landed) audio.tumbled(next, -t.vel.y / 6);

            t.landed = true;
            t.vel.y = if (t.vel.y < -4) -t.vel.y * 0.2 else 0;
        }

        t.pos = next;

        if (!t.landed) continue;

        t.down += dt;

        const speed = t.vel.flatLength();

        if (next.y - floor < 0.05 and speed > 0.01) {
            const k = @max(0, speed - dt * (4 + speed * 1.6)) / speed;

            t.vel.x *= k;
            t.vel.z *= k;
        }

        const rest = @ceil(t.roll / std.math.tau - 0.12) * std.math.tau;

        if (speed > 5) t.roll += @min(11, speed * 0.75) * dt else t.roll += (rest - t.roll) * @min(1, dt * 6);
    }
}

fn playerIntent(g: *Game, c: Controls) void {
    const slot = race.player_slot;
    const car = g.vehicles[slot];
    const in = &intents[slot];
    const rel = std.math.atan2(@sin(g.yaw - car.yaw), @cos(g.yaw - car.yaw));
    const look_side = @sin(rel);
    const steer_side = -c.right;

    in.* = .{};

    if (!driving.drives(slot)) return;

    if (car.twoWheeled()) {
        const f = field.fighters[slot];
        const gun = f.tool.gun();
        const trigger = c.shoot or c.shoot_pressed;
        const left = !(gun and trigger);
        const aimed: f32 = if (left and (c.strike[0] or c.strike_down[0])) 1 else if (c.strike[1] or c.strike_down[1]) -1 else 0;

        in.attack = (left and c.strike[0]) or c.strike[1];
        in.attack_held = (left and c.strike_down[0]) or c.strike_down[1];
        in.kick = c.kick;
        in.grab = c.grab or (!gun and c.shoot_pressed and !c.strike[0]);
        in.block = c.block;
        in.fire = gun and trigger;
        in.reload = c.reload;
        in.select = c.select;
        in.cycle = @intCast(std.math.clamp(c.cycle, -1, 1));
        in.next_target = c.next_target;
        in.aim_yaw = rel;
        in.aim_pitch = g.pitch;
        in.side = if (aimed != 0) aimed else if (@abs(look_side) > 0.3) look_side else if (@abs(steer_side) > 0.3) steer_side else 0;

        if (f.move == .grab) in.grab = c.grab or c.shoot_pressed;

        if (f.held_by != rules.none) in.block = c.block or c.grab or c.shoot_pressed;

        return;
    }

    in.lean = lean_latch.step(leanCleared(g, slot)) or driving.aim_test != null;
    in.fire = c.fire_down or c.shoot;
    in.aim_yaw = rel;
    in.aim_pitch = g.pitch;
    in.reload = c.reload;
    in.select = c.select;
    in.cycle = @intCast(std.math.clamp(c.cycle, -1, 1));

    const f = field.fighters[slot];
    const dt = shared.movement.dt;
    if (f.tool == rules.boomer and in.fire and f.lean >= 0.8 and f.shot <= dt and f.reload <= dt) if (aim_camera) |cam| {
        const eye: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
        const target: Vec3 = .{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };
        in.rocket_aim = field.rocketAimPoint(g.vehicles[0..race.racer_count], slot, eye, target.sub(eye).normalize());
    };
}

fn botIntent(g: *Game, i: usize, dt: f32) void {
    const b = &bots[i];
    const car = g.vehicles[i];
    const in = &intents[i];
    const f = field.fighters[i];

    in.* = .{};

    b.cool = @max(0, b.cool - dt);
    b.burst = @max(0, b.burst - dt);
    b.rest = @max(0, b.rest - dt);

    if (testing() and i == 9 and std.c.getenv("DF_BRAWL_DEFLECT") != null) {
        const player = field.fighters[race.player_slot];

        in.block = player.move == .swing and player.timer > 0.05 and player.timer < 0.08;
        in.side = -1;

        return;
    }

    if (testing() and i == 9 and selfTest(g.race.clock)) {
        in.attack = true;
        in.side = -1;

        return;
    }

    if (testing() and i == 9 and std.c.getenv("DF_BRAWL_PASSIVE") != null) {
        if (f.held_by != rules.none and std.c.getenv("DF_BRAWL_STRUGGLE") != null) in.block = tick_count % 8 == 0;

        return;
    }

    if (b.block > 0) {
        b.block -= dt;

        if (b.block <= 0) in.block = true;
    }

    const want = g.race_bots.attackWant(&g.race, &g.vehicles, i);

    if (car.twoWheeled() and (want == null or f.tool == .fists)) seekWeapon(g, i, f.melee);

    if (car.twoWheeled() and gunIntent(g, i, want != null, dt)) return;

    if (!car.twoWheeled()) {
        if (b.burst <= 0 and b.rest <= 0 and g.race.clock >= gun_warmup) {
            if (if (want) |a| @as(u8, @intCast(a.slot)) else driveBy(g, i)) |mark| {
                b.mark = mark;
                b.burst = 1.2 + roll(i, 3) * 1.3;
                choose(g, i, g.vehicles[mark].pos.distance(car.pos));
            }
        }

        if (b.draw) |tool| in.draw = tool;

        if (b.burst <= 0) return;

        const rel = g.vehicles[b.mark].center().sub(rules.windowMuzzle(car));
        const flat = @sqrt(rel.x * rel.x + rel.z * rel.z);

        in.aim_yaw = std.math.atan2(rel.x, rel.z) - car.yaw + (roll(i, 4) - 0.5) * 0.12;
        in.aim_pitch = std.math.atan2(rel.y, @max(flat, 0.1)) - (if (b.low) @as(f32, 0.12) else 0);
        in.lean = true;
        in.fire = f.lean > 0.85 and (f.target != rules.none or f.lock != rules.none);

        if (f.tool == b.draw) b.draw = null;

        if (b.burst <= dt) b.rest = (if (f.tool == rules.boomer) @as(f32, 8) else 1.5) + roll(i, 5) * 2;

        return;
    }

    const a = want orelse return;

    if (b.heavy > 0) {
        b.heavy -= dt;
        in.attack_held = true;
    }

    if (f.held_by != rules.none) {
        const rate: f32 = switch (g.race.config.difficulty) {
            .easy => 1.6,
            .normal => 2.4,
            .hard => 3.4,
        };

        in.block = roll(i, 14) < rate * dt;

        return;
    }

    if (b.cool > 0 or f.busy()) return;

    const pace = switch (g.race.config.difficulty) {
        .easy => @as(f32, 1.3),
        .normal => 0.85,
        .hard => 0.55,
    };

    b.cool = pace * (0.7 + roll(i, 1) * 0.6);
    in.side = -a.side;

    const pick = roll(i, 2);
    const close = @abs(g.vehicles[a.slot].pos.sub(car.pos).dot(car.right())) < rules.kick_reach + 0.3;

    if (close and pick < 0.2) {
        in.kick = true;
    } else if (close and pick < 0.33) {
        in.grab = true;
    } else {
        in.attack = true;

        if (roll(i, 8) < 0.3) {
            b.heavy = rules.spec(f.tool).windup + 0.3 + roll(i, 9) * 0.4;
            in.attack_held = true;
        }
    }

    if (f.move == .grab) {
        in.attack = roll(i, 6) < 0.3;
        in.grab = roll(i, 13) < 0.15;
    }
}

fn gunIntent(g: *Game, i: usize, close: bool, dt: f32) bool {
    const b = &bots[i];
    const f = field.fighters[i];
    const in = &intents[i];
    const level = g.race.config.difficulty;
    const reaction: f32 = switch (level) {
        .easy => 0.9,
        .normal => 0.55,
        .hard => 0.3,
    };

    if (!f.tool.gun()) {
        b.gun = 0;

        if (close or b.rest > 0 or f.busy() or g.race.clock < gun_warmup) return false;

        const will: f32 = switch (level) {
            .easy => 0.25,
            .normal => 0.45,
            .hard => 0.65,
        };
        const range = prey(g, i) orelse return false;

        b.rest = 2.5;

        if (roll(i, 11) > will) return false;

        choose(g, i, range);

        const tool = b.draw orelse return false;

        in.draw = tool;

        return true;
    }

    b.gun += dt;

    if (close or b.gun > 7 or !f.loaded(f.tool)) {
        b.rest = 4 + roll(i, 12) * 4;
        in.select = @backingInt(rules.categoryOf(if (f.has(f.melee)) f.melee else .fists));

        return !close;
    }

    const stats = rules.gunSpec(f.tool);

    in.aim_pitch = if (b.low) -0.4 else 0;

    if (f.lock == rules.none or f.lock_time < reaction) {
        b.burst = 0;

        return true;
    }

    b.burst += dt;

    const cycle: f32 = switch (level) {
        .easy => 1.9,
        .normal => 1.4,
        .hard => 1.0,
    };

    in.fire = @mod(b.burst, cycle + stats.spinup) < 0.5 + stats.spinup;

    if (stats.rocket and f.shot > 0) b.gun = 8;

    return true;
}

fn choose(g: *Game, i: usize, range: f32) void {
    const b = &bots[i];
    const f = field.fighters[i];
    const level = g.race.config.difficulty;
    var best: f32 = 0;
    var found: ?rules.Tool = null;

    for (rules.gun_list, 0..) |t, k| {
        if (!f.loaded(t)) continue;

        const s = rules.gunSpec(t);
        var score: f32 = if (range > s.range) 0.05 else if (s.pellets > 1) (if (range < 12) @as(f32, 2.5) else 0.4) else if (s.spread < 0.012) (if (range > 22) @as(f32, 2) else 0.6) else if (t == rules.pistol) 0.8 else 1.4;

        if (s.rocket) score = if (level != .easy and range > 12 and roll(i, 21) < 0.2) 6 else 0;

        score *= 0.6 + roll(i, 40 + @as(u32, @intCast(k))) * 0.8;

        if (score > best) {
            best = score;
            found = t;
        }
    }

    b.draw = found;
    b.low = roll(i, 22) < switch (level) {
        .easy => @as(f32, 0),
        .normal => 0.15,
        .hard => 0.25,
    };
}

fn driveBy(g: *Game, i: usize) ?u8 {
    const car = g.vehicles[i];
    const will: f32 = switch (g.race.config.difficulty) {
        .easy => 0.25,
        .normal => 0.45,
        .hard => 0.65,
    };
    var best: f32 = 30;
    var found: ?u8 = null;

    for (g.vehicles[0..race.racer_count], 0..) |other, j| {
        if (j == i or g.race.crashed(j)) continue;

        const rel = other.pos.sub(car.pos);
        const d = rel.flatLength();
        const yaw = std.math.atan2(rel.x, rel.z) - car.yaw;
        const wrapped = std.math.atan2(@sin(yaw), @cos(yaw));

        if (d < 4 or d >= best or rules.botArc(wrapped) != wrapped) continue;

        best = d;
        found = @intCast(j);
    }

    if (found == null) return null;

    if (roll(i, 24) < will) return found;

    bots[i].rest = 3 + roll(i, 25) * 3;

    return null;
}

fn prey(g: *const Game, i: usize) ?f32 {
    const car = g.vehicles[i];

    for (g.vehicles[0..race.racer_count], 0..) |other, j| {
        if (j == i or g.race.crashed(j)) continue;

        const rel = other.pos.sub(car.pos);
        const d = rel.flatLength();

        if (d > 5 and d < 40 and rel.dot(car.forward()) > d * 0.5) return d;
    }

    return null;
}

fn seekWeapon(g: *Game, i: usize, have: rules.Tool) void {
    const length = shared.race.route.track.length;
    const here = g.race.racers[i].route_distance;

    const armed = field.fighters[i].guns() > 1;

    for (field.onRoad()) |p| {
        if (!p.ready()) continue;
        if (p.tool.gun()) {
            if (armed or field.fighters[i].has(p.tool)) continue;
        } else if (have != .fists and rules.spec(p.tool).damage <= rules.spec(have).damage) continue;

        const ahead = @mod(p.distance - here, length);

        if (ahead < 4 or ahead > 45) continue;

        return g.race_bots.seek(i, p.lateral, 0.4);
    }
}

fn warnBots(g: *Game) void {
    var hit: [rules.slots]?usize = @splat(null);

    for (field.fighters, 0..) |a, i| {
        const marked = if (a.tool.gun()) a.lock else a.target;

        if (marked == rules.none or marked >= rules.slots) continue;

        const winding = (a.move == .swing or a.move == .kick) and a.timer < a.contactAt() * 0.55;
        const aiming = a.tool.gun() and (a.lean > 0.5 or (a.shot > 0 and a.lock_time > 0.2));

        if (winding or aiming) hit[marked] = i;
    }

    for (&bots, 0..) |*b, t| {
        if (t == race.player_slot) continue;

        const from = hit[t] orelse {
            b.threat = false;

            continue;
        };

        if (b.threat) continue;

        b.threat = true;

        const guard: f32 = switch (g.race.config.difficulty) {
            .easy => 0.08,
            .normal => 0.22,
            .hard => 0.42,
        };
        const a = field.fighters[from];

        if (g.vehicles[t].twoWheeled() and a.move != .none and roll(t, 7) < guard) {
            b.block = @max(0.02, a.contactAt() - a.timer - 0.16);

            continue;
        }

        const rel = g.vehicles[from].pos.sub(g.vehicles[t].pos);
        const side: f32 = if (rel.dot(g.vehicles[t].right()) >= 0) -1 else 1;

        g.race_bots.dodge(t, side, 0.6);
    }
}

pub fn drain(g: *Game) void {
    var it = field.eventsSince(cursor);

    while (it.next()) |e| {
        const mine = e.from == race.player_slot;
        const me = e.to == race.player_slot;

        if (testing() and e.kind != .pellet) std.debug.print("BRAWL t={d:.2} {s} from={d} to={d} tool={s} amount={d:.1} hp_to={d:.0} hull_to={d:.2} wheel={d}\n", .{ g.race.clock, @tagName(e.kind), e.from, e.to, rules.spec(e.tool).name, e.amount, if (e.to < rules.slots) field.fighters[e.to].health else -1, if (e.to < rules.slots) field.fighters[e.to].hull else -1, e.wheel });

        audio.fight(e);

        switch (e.kind) {
            .hit, .impact, .throw => {
                const heavy = e.heavy or e.amount >= 20 or e.kind == .throw;
                const blade = e.tool == .sword or e.tool == .axe;
                const spray = e.dir.scale(2.5).add(g.vehicles[e.to].forward().scale(g.vehicles[e.to].speed * 0.8));

                brawlpose.burst(e.at.sub(e.dir.scale(0.25)), spray, if (heavy) 26 else 14, !blade or heavy, field.event_head);
                brawlpose.react(e.to, if (heavy) .hit_heavy else .hit_light, sideOf(g, e.to, e.from));

                if (heavy) {
                    brawlpose.hitStop(e.from, 0.085);
                    brawlpose.hitStop(e.to, 0.06);
                }

                pop(e.at, e.amount, mine);

                if (mine) {
                    dealt = 0.18;
                    driving.cam_shake = @max(driving.cam_shake, if (heavy) @as(f32, 0.34) else 0.18);
                    cam_kick = sideOf(g, e.from, e.to) * (if (heavy) @as(f32, 1) else @as(f32, 0.5));
                    haptics.play(if (heavy) .hit_heavy else .hit_light, 1);
                }

                if (me) {
                    taken = 0.3;
                    driving.cam_shake = @max(driving.cam_shake, if (heavy) @as(f32, 0.45) else 0.25);
                    cam_kick = -sideOf(g, e.to, e.from) * (if (heavy) @as(f32, 1) else 0.6);
                    haptics.playFrom(if (heavy) .hurt_heavy else .hurt, 0.9, feltSide(g, e.from));
                }
            },
            .block => {
                brawlpose.burst(e.at, g.vehicles[e.to].forward().scale(g.vehicles[e.to].speed * 0.8), 22, true, field.event_head);
                brawlpose.hitStop(e.from, 0.06);
                brawlpose.hitStop(e.to, 0.06);

                if (mine or me) {
                    driving.cam_shake = @max(driving.cam_shake, 0.24);
                    haptics.playFrom(if (me) .parry else .blocked, 1, feltSide(g, if (me) e.from else e.to));
                }
            },
            .shot => {
                const mouth = if (g.vehicles[e.from].twoWheeled()) brawlpose.fired(e.from) orelse e.at else e.at;
                const stats = rules.gunSpec(e.tool);
                const heft = std.math.clamp(stats.wobble * 4, 0.15, 1);

                brawlpose.recoil(e.from);
                g.tracers.spawn(.{ .from = mouth, .to = e.dir, .life = energy.shotLife(e.tool.weapon(), 0.07, mouth.distance(e.dir)), .gun = e.tool.weapon() });

                if (shared.weapons.specs[e.tool.weapon()].blast > 0 and (e.to != rules.none or shared.movement.raycast(shared.world.pieces, e.dir.add(.{ .y = 0.4 }), shared.math.up.neg(), 1) != null)) g.laserBlast(e.tool.weapon(), e.dir, mouth);

                if (mine) {
                    haptics.play(shotFeel(e.tool), 1);

                    if (stats.wobble > 0.1) driving.cam_shake = @max(driving.cam_shake, heft * 0.22);
                }

                if (e.to != rules.none) {
                    brawlpose.burst(e.dir, .{}, if (stats.wobble > 0.1) 18 else 8, true, field.event_head);
                    brawlpose.react(e.to, if (stats.wobble > 0.2) .hit_heavy else .hit_light, sideOf(g, e.to, e.from));
                    if (e.amount > 0 and mine) pop(e.dir, e.amount, true);

                    if (mine) dealt = 0.12;

                    if (me) {
                        taken = 0.2;
                        haptics.playFrom(.hurt, 0.45 + heft * 0.5, feltSide(g, e.from));
                        driving.cam_shake = @max(driving.cam_shake, heft * 0.3);
                    }
                }
            },
            .pellet => {
                const mouth = if (g.vehicles[e.from].twoWheeled()) brawlpose.fired(e.from) orelse e.at else e.at;

                g.tracers.spawn(.{ .from = mouth, .to = e.dir, .life = 0.06 });

                if (e.to != rules.none) brawlpose.burst(e.dir, .{}, 3, true, field.event_head +% e.to);
            },
            .rocket => {
                if (benchmark_bazooka and mine) rl.TraceLog(rl.LOG_INFO, "benchmark Bazooka fired at race time %.2f", @as(f64, g.race.clock));
                brawlpose.recoil(e.from);
                brawlpose.burst(e.at.sub(e.dir.scale(0.9)), g.vehicles[e.from].forward().scale(g.vehicles[e.from].speed).sub(e.dir.scale(7)), 24, true, field.event_head);

                if (mine) {
                    driving.cam_shake = @max(driving.cam_shake, 0.35);
                    haptics.play(.rocket, 1);
                }
            },
            .blast => {
                if (e.to == rules.none) nitrofx.explode(e.at, .{}, 0.8);

                const to = e.at.sub(g.vehicles[race.player_slot].pos);
                const gap = to.length();

                haptics.blast(3.5, gap, haptics.bearing(to.x, to.z, g.yaw));

                if (gap < 28) {
                    const k = 1 - gap / 28;

                    driving.cam_shake = @max(driving.cam_shake, 0.65 * k);
                }
            },
            .wrecked => {
                if (benchmark_bazooka and mine) rl.TraceLog(rl.LOG_INFO, "benchmark Bazooka wreck at race time %.2f", @as(f64, g.race.clock));
                if (me) {
                    taken = 0.45;
                    driving.cam_shake = @max(driving.cam_shake, 0.7);
                    haptics.play(.wreck, 1);
                }

                if (mine and !me) {
                    dealt = 0.3;
                    haptics.play(.knockdown, 1);
                }
            },
            .tyre => {
                brawlpose.burst(e.at, g.vehicles[e.to].forward().scale(g.vehicles[e.to].speed * 0.8).add(.{ .y = 2 }), 20, false, field.event_head +% e.wheel);

                if (mine) dealt = 0.2;

                if (me) {
                    taken = 0.2;
                    driving.cam_shake = @max(driving.cam_shake, 0.4);
                    haptics.playFrom(.tyre_pop, 1, haptics.bearing(e.at.x - g.vehicles[e.to].pos.x, e.at.z - g.vehicles[e.to].pos.z, g.yaw));
                } else {
                    const rel = g.vehicles[e.from].pos.sub(g.vehicles[e.to].pos);

                    g.race_bots.dodge(e.to, if (rel.dot(g.vehicles[e.to].right()) >= 0) -1 else 1, 0.7);
                    bots[e.to].rest = 0;
                }
            },
            .slam => {
                const rel = g.vehicles[e.to].forward().scale(g.vehicles[e.to].speed * 0.8);

                brawlpose.burst(e.at.add(.{ .y = -0.35 }), rel, 28, true, field.event_head);
                brawlpose.react(e.to, .slammed, sideOf(g, e.to, e.from));
                brawlpose.hitStop(e.from, 0.09);
                brawlpose.hitStop(e.to, 0.07);
                pop(e.at, e.amount, mine);

                if (mine or me) {
                    driving.cam_shake = @max(driving.cam_shake, 0.45);
                    haptics.playFrom(if (me) .hurt_heavy else .hit_heavy, 1, feltSide(g, if (me) e.from else e.to));
                }
            },
            .escape => {
                brawlpose.react(e.to, .hit_light, sideOf(g, e.to, e.from));

                if (mine or me) haptics.play(.escape, 1);
            },
            .choke => {
                if (mine) haptics.play(.choke_give, 1);
                if (me) haptics.play(.choke_take, 1);
            },
            .knockout => {
                brawlpose.burst(e.at, e.dir.scale(4), 34, true, field.event_head);
                g.race.crash(e.to);

                if (g.vehicles[e.to].twoWheeled() and g.race.crashed(e.to)) throwRider(g, e.to, e.dir);

                if (mine or me) {
                    banner = 1.6;
                    banner_kind = .knockout;
                    banner_tool = e.tool;
                    driving.cam_shake = @max(driving.cam_shake, 0.5);
                    haptics.play(if (me) .death else .knockdown, 1);
                }
            },
            .disarm, .pickup => {
                if (mine) {
                    banner = if (e.kind == .pickup) 1.2 else 1.6;
                    banner_kind = e.kind;
                    banner_tool = e.tool;

                    haptics.play(.pickup, 1);
                }

                if (me and e.kind == .disarm) haptics.play(.disarm, 1);
            },
            .whoosh => if (mine) haptics.play(if (e.amount > 0) .swing_heavy else .swing, 1),
            .grab => if (mine or me) haptics.play(.grab, 1),
            .swing, .kick, .miss => {},
        }
    }

    cursor = field.event_head;
}

fn feltSide(g: *const Game, other: usize) f32 {
    if (other >= rules.slots) return 0;

    const rel = g.vehicles[other].pos.sub(g.vehicles[race.player_slot].pos);

    return haptics.bearing(rel.x, rel.z, g.yaw);
}

fn shotFeel(tool: rules.Tool) haptics.Kind {
    const spec = weapons.specs[tool.weapon()];

    return switch (spec.class) {
        .pistol => if (spec.damage >= 40) .magnum else .pistol,
        .smg => .smg,
        .dmr => .dmr,
        .sniper => .sniper,
        .shotgun => .shotgun,
        .lmg => .lmg,
        .special => .spinner,
        .launcher => .rocket,
        .rifle, .melee => .rifle,
    };
}

fn sideOf(g: *const Game, self: usize, other: usize) f32 {
    const rel = g.vehicles[other].pos.sub(g.vehicles[self].pos);

    return if (rel.dot(rules.lateral(g.vehicles[self])) >= 0) 1 else -1;
}

fn pop(at: Vec3, amount: f32, mine: bool) void {
    var best: usize = 0;
    var best_life: f32 = 1e9;

    for (pops, 0..) |p, k| {
        if (p.life < best_life) {
            best_life = p.life;
            best = k;
        }
    }

    pops[best] = .{ .pos = at.add(.{ .y = 0.4 }), .value = @intFromFloat(@max(1, @round(amount))), .life = 0.8, .player = mine };
}

pub fn update(g: *Game, dt: f32) void {
    g.tracers.age(dt);
    g.explosions.age(dt);
    g.ageMarks(dt);
    dealt = @max(0, dealt - dt);
    cam_kick *= @exp(-dt * 9);
    riding_bike = g.racing and g.vehicles[race.player_slot].twoWheeled();

    const ahead = std.math.clamp(g.accumulator, 0, shared.movement.dt);

    brawlpose.update(&field, g.vehicles[0..race.racer_count], ahead, g.accumulator / shared.movement.dt, dt);

    if (testing() and std.c.getenv("DF_BRAWL_CLEAR") != null) {
        for (0..race.racer_count) |i| {
            const gap = brawlpose.clearance(i) orelse continue;

            if (field.holding(i)) std.debug.print("CLEAR t={d:.2} a={d} v={d} upper={d:.1} fore={d:.1} hand={d:.1}\n", .{ g.race.clock, i, field.fighters[i].target, gap[0] * 100, gap[1] * 100, gap[2] * 100 });
        }
    }

    for (g.vehicles[0..race.racer_count], 0..) |*car, i| car.show_roll = if (car.twoWheeled()) -brawlpose.roll(i) else 0;
    taken = @max(0, taken - dt);
    banner = @max(0, banner - dt);

    for (&pops) |*p| {
        if (p.life <= 0) continue;

        p.life -= dt;
        p.pos.y += dt * 1.2;
    }

    const want = riderLean(race.player_slot, ahead / shared.movement.dt);

    lean_view += (want - lean_view) * (1 - @exp(-dt * 14));
    if ((want == 0 or want == 1) and @abs(want - lean_view) < 0.0001) lean_view = want;
    driving.lean = if (driving.driver() and !riding_bike) lean_view else 0;

    const me = field.fighters[race.player_slot];
    const locked: f32 = if (field.holding(race.player_slot) or me.held_by != rules.none) 1 else 0;

    push += (locked - push) * @min(1, dt * 5);

    if (locked > 0) {
        const holder: usize = if (me.held_by != rules.none) me.held_by else race.player_slot;
        const victim: usize = if (me.held_by != rules.none) race.player_slot else me.target;
        const alpha = g.accumulator / shared.movement.dt;
        const a = g.vehicles[holder].prev.lerp(g.vehicles[holder].pos, alpha);
        const b = g.vehicles[victim].prev.lerp(g.vehicles[victim].pos, alpha);

        focus = a.lerp(b, 0.6).add(.{ .y = rules.riderAt(g.vehicles[holder]).y - g.vehicles[holder].pos.y });
        outer = b.sub(a).normalize();
    } else {
        focus = focus.add(g.vehicles[race.player_slot].pos.sub(g.vehicles[race.player_slot].prev));
    }
}

fn roll(i: usize, k: u32) f32 {
    var x: u32 = @as(u32, @intCast(i)) *% 0x9E3779B1 ^ tick_count *% 0x85EBCA77 ^ k *% 0xC2B2AE35;

    x ^= x >> 15;
    x *%= 0x2C1B3C6D;
    x ^= x >> 13;

    return @as(f32, @floatFromInt(x & 0xFFFF)) / 65535.0;
}

pub const Held = struct { tool: rules.Tool, hand: usize, dir: Vec3, carried: bool, side: f32 };

pub fn posed(slot: usize, base: ride.Targets) ride.Targets {
    return brawlpose.posed(slot, base);
}

pub fn held(slot: usize, basis_x: Vec3, basis_y: Vec3, basis_z: Vec3) ?Held {
    if (slot >= rules.slots) return null;

    const f = field.fighters[slot];
    const tool = if (f.tool.gun()) f.melee else f.tool;

    if (tool == .fists or f.out) return null;

    const g = brawlpose.grip(slot);
    const swung = g.held and !f.tool.gun();
    const local = if (swung) g.dir else Vec3{ .x = g.side * 0.62, .y = 0.76, .z = -0.12 };
    const n = local.normalize();

    return .{ .tool = tool, .hand = g.hand, .dir = basis_x.scale(n.x).add(basis_y.scale(n.y)).add(basis_z.scale(n.z)).normalize(), .carried = !swung, .side = g.side };
}

pub fn windowSide(v: vehicle.Vehicle) Vec3 {
    return rules.lateral(v);
}

var test_mode: ?bool = null;
var strip_frame: u32 = 0;

pub fn fixedStep() ?f32 {
    if (!testing()) return null;

    const step = envFloat("DF_BRAWL_STEP", 0);

    return if (step > 0) step else null;
}

fn testing() bool {
    if (test_mode == null) test_mode = std.c.getenv("DF_BRAWL_TEST") != null;

    return test_mode.?;
}

fn envFloat(name: [*:0]const u8, fallback: f32) f32 {
    const raw = std.c.getenv(name) orelse return fallback;

    return std.fmt.parseFloat(f32, std.mem.sliceTo(raw, 0)) catch fallback;
}

fn selfTest(t: f32) bool {
    return std.c.getenv("DF_BRAWL_SELF") != null and t > 0.9 and t < 1.6;
}

fn scripted(g: *Game, c: Controls) Controls {
    var out = c;
    const t = g.race.clock;
    const car = &g.vehicles[race.player_slot];
    const beside = 9;

    const hold = std.c.getenv("DF_BRAWL_HOLD") != null and g.vehicles[beside].down <= 0 and !g.race.crashed(beside) and field.fighters[beside].held_by == rules.none and !(std.c.getenv("DF_BRAWL_CHOKE") != null and t > 0.9);

    if ((t > 0.3 and t < 0.32 + shared.movement.dt) or (t > 0.3 and hold)) {
        const other = &g.vehicles[beside];

        other.pos = car.pos.add(rules.lateral(car.*).scale(envFloat("DF_BRAWL_GAP", 1.3)));
        other.prev = other.pos;
        other.yaw = car.yaw;
        other.speed = car.speed;

        if (std.c.getenv("DF_BRAWL_WEAK") != null and t < 0.32 + shared.movement.dt) field.fighters[beside].health = 12;
    }

    if (std.c.getenv("DF_BRAWL_FIRE")) |raw| {
        const tool = named(std.mem.sliceTo(raw, 0)) orelse rules.pistol;
        const mine = &field.fighters[race.player_slot];

        if (t > 0.3 and t < 0.32 + shared.movement.dt) {
            field.give(race.player_slot, tool, 0);
            field.arm(race.player_slot, tool);
            mine.mags[tool.weapon()] = rules.gunSpec(tool).mag;
            mine.spare[tool.weapon()] = rules.arsenal_spare;
        }

        const other = &g.vehicles[beside];
        if (t > 0.3 and !g.race.crashed(beside) and std.c.getenv("DF_BRAWL_FREE") == null) {
            other.pos = car.pos.add(rules.lateral(car.*).scale(envFloat("DF_BRAWL_GAP", 3))).add(car.forward().scale(envFloat("DF_BRAWL_AHEAD", 7)));
            other.prev = other.pos;
            other.yaw = car.yaw;
            other.speed = car.speed;
            field.fighters[beside].hull = @min(field.fighters[beside].hull, envFloat("DF_BRAWL_HULL", 1));
        }

        out.shoot = t > envFloat("DF_BRAWL_SHOOT", 1.0);
        out.fire_down = out.shoot;
        out.aim = !car.twoWheeled();

        const to = other.center().sub(car.pos);

        g.yaw = if (car.twoWheeled()) car.yaw + envFloat("DF_BRAWL_ORBIT", 0) else std.math.atan2(to.x, to.z);
        g.pitch = if (std.c.getenv("DF_BRAWL_LOW") != null) -0.4 else -0.05;

        return out;
    }

    if (std.c.getenv("DF_BRAWL_GUN") != null) {
        if (t > 0.3 and t < 0.32 + shared.movement.dt) {
            field.arm(race.player_slot, .bat);
            field.give(race.player_slot, rules.pistol, 0);
            field.give(race.player_slot, rules.smg, 0);
            field.fighters[race.player_slot].mags[rules.pistol.weapon()] = 5;
        }

        if (t > 0.3) {
            const ahead_at = &g.vehicles[beside];

            ahead_at.pos = car.pos.add(rules.lateral(car.*).scale(envFloat("DF_BRAWL_GAP", 3))).add(car.forward().scale(envFloat("DF_BRAWL_AHEAD", 6)));
            ahead_at.prev = ahead_at.pos;
            ahead_at.yaw = car.yaw;
            ahead_at.speed = car.speed;
            field.fighters[beside].health = 100;
        }

        if ((t > 0.8 and t < 0.82) or (t > 4.6 and t < 4.62)) out.select = 2;

        out.shoot = (t > 1.4 and t < 3.4) or (t > 5.1 and t < 5.9);

        if (t > 6.4 and t < 6.42) out.select = 0;

        return out;
    }

    if (std.c.getenv("DF_BRAWL_PICKUP") != null and field.pickup_count > 0 and t > 0.3 and field.pickups[0].ready()) {
        const ahead = @max(0, envFloat("DF_BRAWL_PICKUP", 24) - (t - 0.3) * 12);
        const at = car.pos.add(car.forward().scale(ahead));

        if (t < 0.32 + shared.movement.dt) {
            field.pickups[0].tool = .axe;
            field.arm(race.player_slot, .fists);
            field.arm(beside, .hammer);
        }

        field.pickups[0].pos = .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z };
    }

    if (selfTest(t)) {
        field.fighters[race.player_slot].health = @min(field.fighters[race.player_slot].health, 4);
        out.fire_pressed = false;
    }

    if (std.c.getenv("DF_BRAWL_SWITCH") != null) {
        if (t > 0.3 and t < 0.32 + shared.movement.dt) {
            for ([_]rules.Tool{ .hammer, .sword, .axe, rules.smg, .bat }) |tool| field.give(race.player_slot, tool, 0);

            field.arm(race.player_slot, .bat);
        }

        const presses = [_]u8{ 0, 1, 1, 1, 2, 2, 3, 0 };

        for (presses, 0..) |k, n| {
            const when = 1.0 + 0.55 * @as(f32, @floatFromInt(n));

            if (t >= when and t < when + shared.movement.dt * 1.01) out.select = k;
        }

        out.strike[1] = t >= 5.6 and t < 5.6 + shared.movement.dt * 1.01;

        return out;
    }

    if (std.c.getenv("DF_BRAWL_CHOKE")) |mode| {
        const finish = std.mem.sliceTo(mode, 0);

        out.grab = (t > 1.0 and t < 1.02) or (std.mem.eql(u8, finish, "throw") and t > 2.5 and t < 2.52);
        out.strike[0] = std.mem.eql(u8, finish, "slam") and t > 2.5 and t < 2.52;

        if (t > 0.3 and t < 2.5) field.fighters[beside].health = @max(field.fighters[beside].health, 60);

        return out;
    }

    const cycle = @mod(t, 6.0);
    const at = struct {
        fn hit(x: f32, mark: f32) bool {
            return x >= mark and x < mark + shared.movement.dt * 1.01;
        }
    }.hit;

    if (car.twoWheeled()) {
        out.strike[0] = at(cycle, 1.0) or at(cycle, 4.4);
        out.strike_down[0] = out.strike[0] or (cycle >= 4.4 and cycle < 5.1);
        out.kick = at(cycle, 2.2);
        out.grab = at(cycle, 3.2);
    } else {
        out.aim = cycle > 0.8 and cycle < 4.5;
        out.fire_down = cycle > 1.3 and cycle < 4.4;
        g.yaw = car.yaw + envFloat("DF_BRAWL_AIM", 1.35);
        g.pitch = -0.05;
    }

    return out;
}

pub fn capture(g: *const Game) void {
    const dir = std.c.getenv("DF_BRAWL_STRIP") orelse return;
    const from = envFloat("DF_BRAWL_FROM", 1);
    const to = envFloat("DF_BRAWL_TO", 3);
    const t = g.race.clock;

    if (t < from) return;

    if (t > to) std.c.exit(0);

    strip_frame += 1;

    if (strip_frame % @as(u32, @intFromFloat(envFloat("DF_BRAWL_EVERY", 4))) != 0) return;

    var buf: [256]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/f{d:0>4}.png", .{ std.mem.sliceTo(dir, 0), strip_frame }, 0) catch return;

    rlgl.rlDrawRenderBatchActive();
    rl.TakeScreenshot(path);
}
