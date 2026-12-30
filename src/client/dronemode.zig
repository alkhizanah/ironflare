const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const haptics = @import("haptics.zig");
const dronemodels = @import("dronemodels.zig");
const dronematch = @import("dronematch.zig");
const dronecrash = @import("dronecrash.zig");
const dronereplay = @import("dronereplay.zig");
const dronespec = @import("dronespec.zig");
const dronetitle = @import("dronetitle.zig");
const cfg = @import("dronecfg.zig");
const fpvcam = @import("fpvcam.zig");
const render = @import("render.zig");
const settings = @import("settings.zig");

const math = shared.math;
const drone = shared.drone;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub const Mode = shared.droneroom.Mode;

pub const spawn_height: f32 = 4;
pub const respawn_delay: f32 = 3;

const bank_share: f32 = 1.1;
const bank_cap: f32 = 0.52;
const bank_rate: f32 = 7;
const turn_lean: f32 = 0.012;
const look_lag: f32 = 0.13;
const stick_yaw: f32 = 2.7;
const stick_pitch: f32 = 1.8;
const battery_idle: f32 = 1.0 / 700.0;
const battery_push: f32 = 1.0 / 480.0;
const battery_boost: f32 = 1.0 / 260.0;
const signal_reach: f32 = 260;
const spent_wait: f32 = 1.6;
const auto_turn: f32 = 0.22;
const auto_cruise: f32 = 18;
const chase_back: f32 = 1.05;
const chase_up: f32 = 0.32;
const dive_fov: f32 = 16;
const rush_fov: f32 = 9;
const dive_speed: f32 = 14;

pub var pending: ?Mode = null;
pub var active = false;
pub var mode: Mode = .free;
pub var autopilot = false;
pub var state: drone.State = .{};
pub var input: drone.Input = .{};
pub var down_for: f32 = 0;
pub var kind: dronemodels.Kind = .racer;
pub var chase = false;
pub var orbit: ?f32 = null;
var watch: ?[5]f32 = null;
pub var fire = false;
pub var missile = false;

var aim_was = false;

pub var last_view: ?View = null;

pub const Flight = struct { time: f32 = 0, distance: f32 = 0, top: f32 = 0, high: f32 = 0 };

pub const End = enum { none, crash, battery };

pub var stick: [2]f32 = .{ 0, 0 };
pub var battery: f32 = 1;
pub var signal: f32 = 1;
pub var power: f32 = 0;
pub var flight: Flight = .{};
pub var ended: End = .none;

var look: [2]f32 = .{ 0, 0 };
var seen: [2]f32 = .{ 0, 0 };
var home: Vec3 = .{};
var probe_wait: f32 = 0;
var blocked: f32 = 0;
var light: f32 = 1;
var light_want: f32 = 1;
var sun: Vec3 = .{ .y = 1 };
var idle_for: f32 = 0;
var whirl: f32 = 0;
var bank: f32 = 0;
var spin: f32 = 0;
var widen: f32 = 0;

pub fn start(g: *Game) void {
    cfg.load();
    active = true;
    state.inertia = true;
    mode = pending orelse .free;
    pending = null;
    g.bots_off = true;
    g.bots = .{};
    g.player.jetpack = false;
    g.tps = 0;
    g.ads = 0;

    if (std.c.getenv("DF_DRONE_KIND")) |k| kind = std.meta.stringToEnum(dronemodels.Kind, std.mem.sliceTo(k, 0)) orelse kind;

    chase = std.c.getenv("DF_DRONE_TPS") != null;
    orbit = if (std.c.getenv("DF_DRONE_ORBIT")) |o| std.fmt.parseFloat(f32, std.mem.sliceTo(o, 0)) catch null else null;
    watch = watched();
    if (std.c.getenv("DF_MISSION")) |m| @import("dronemissions.zig").picked = std.fmt.parseInt(usize, std.mem.sliceTo(m, 0), 10) catch 0;

    if (mode == .free) dronemodels.load(kind) else dronemodels.loadAll();
    if (@import("net.zig").drone_room) dronematch.beginOnline(mode) else dronematch.begin(mode);

    respawn(g);
    dronereplay.reset();

    if (titled()) dronetitle.begin();
}

fn titled() bool {
    if (dronematch.online or !cfg.v.title) return false;

    return std.c.getenv("DF_DRONE") == null or std.c.getenv("DF_DRONE_TITLE") != null;
}

pub fn restart(g: *Game) void {
    if (dronematch.online) return;

    dronematch.begin(mode);
    respawn(g);
}

pub fn stop() void {
    active = false;
    pending = null;
    autopilot = false;
    input = .{};
    down_for = 0;
    bank = 0;
    fire = false;
    missile = false;
    stick = .{ 0, 0 };
    fpvcam.on = false;
    fpvcam.motion = .{};
    dronetitle.stop();
    dronespec.stop();
    dronereplay.reset();
    dronecrash.stop();
    dronematch.stop();
}

pub fn snapLook(g: *const Game) void {
    look = .{ g.yaw, g.pitch };
    seen = look;
}

pub fn fresh(g: *const Game) void {
    dronecrash.stop();
    snapLook(g);
    battery = 1;
    signal = 1;
    blocked = 0;
    probe_wait = 0;
    idle_for = 0;
    whirl = 0;
    flight = .{};
    ended = .none;
    home = state.pos;
    down_for = 0;
    bank = 0;
    widen = 0;
}

fn clearAbove(at: Vec3) bool {
    const from = at.add(.{ .y = 0.6 });

    return movement.raycast(world.pieces, from, .{ .y = 1 }, spawn_height + 2) == null;
}

fn respawn(g: *Game) void {
    var pick: usize = 0;

    for (world.spawns, 0..) |s, i| {
        if (!clearAbove(s)) continue;

        pick = i;

        break;
    }

    const at = if (world.spawns.len > 0) world.spawns[pick] else Vec3{};
    const ground = terrain.height(at.x, at.z);
    const spot = dronematch.spawnSpot(0) orelse dronematch.Spot{ .pos = .{ .x = at.x, .y = @max(at.y, ground) + spawn_height, .z = at.z }, .yaw = if (world.spawn_yaws.len > pick) world.spawn_yaws[pick] else 0 };
    const yaw = spot.yaw;

    drone.reset(&state, spot.pos, yaw);
    dronematch.equipPlayer();
    g.yaw = yaw;
    g.pitch = if (autopilot) -0.12 else 0;
    fresh(g);
    sync(g);
    g.prev_pos = g.player.pos;
}

fn sync(g: *Game) void {
    g.player.pos = state.pos;
    g.player.vel = state.vel;
    g.player.grounded = true;
    g.player.jetpack = false;
}

pub fn altitude() f32 {
    return state.pos.y - drone.radius - (terrain.waterSurface(state.pos.x, state.pos.z) orelse terrain.height(state.pos.x, state.pos.z));
}

pub fn read(c: Controls, captured: bool, pad: ?c_int) void {
    var up: f32 = if (c.jump or c.jet_ascend) 1 else 0;
    var down: f32 = if (c.jet_descend) 1 else 0;
    var boost = c.boost;
    var brake = false;

    if (captured) {
        if (rl.IsKeyDown(rl.KEY_C) or rl.IsKeyDown(rl.KEY_RIGHT_CONTROL)) down = 1;
        if (rl.IsKeyDown(rl.KEY_X)) brake = true;
        if (rl.IsKeyPressed(rl.KEY_V)) chase = !chase;
    }

    if (pad) |id| {
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) up = 1;
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) down = 1;
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_THUMB) or rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) boost = true;
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) brake = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_THUMB)) chase = !chase;
    }

    if (dronespec.on) {
        if (c.fire_down and !fire) dronespec.step(1);
        if (c.aim and !aim_was) dronespec.step(-1);
    }

    fire = c.fire_down;
    missile = c.aim and !aim_was;
    aim_was = c.aim;

    if (captured and rl.IsKeyPressed(rl.KEY_F)) missile = true;

    input = .{
        .forward = std.math.clamp(c.forward, -1, 1),
        .strafe = std.math.clamp(c.right, -1, 1),
        .climb = up - down,
        .boost = boost,
        .brake = brake,
        .follow = cfg.v.climb_look,
    };
}

fn steer(g: *Game, in: *drone.Input) void {
    g.yaw += auto_turn * movement.dt;
    g.pitch = -0.12;
    in.forward = 0.85;
    in.strafe = 0;
    in.climb = if (altitude() < auto_cruise) 0.3 else 0;
}

pub fn tick(g: *Game) void {
    if (dronetitle.up) return dronetitle.tick(g);

    var in = input;
    var shooting = fire;
    var launching = missile;

    missile = false;

    if (autopilot and orbit == null) {
        if (dronematch.phase == .live) {
            shooting = dronematch.pilot(g, &in);
            launching = shooting and dronematch.tick_no % 200 == 0;
        } else steer(g, &in);
    }

    if (dronematch.over()) {
        in = .{ .brake = true };
        shooting = false;
        launching = false;
    }

    in.yaw = 0;
    in.pitch = 0;
    g.pitch = std.math.clamp(g.pitch, -drone.look_limit, drone.look_limit);
    state.yaw = look[0];
    state.pitch = look[1];
    state.spent = battery <= 0;

    const was = state.destroyed;
    const shield = state.shield;
    const health = state.health;

    drone.step(&state, in, movement.dt);

    const lost = (shield - state.shield) + (health - state.health);

    if (lost > 0) {
        g.hurt_flash = 0.3;
        haptics.play(.hurt, 0.3 + lost / 60);
    }

    if (state.destroyed and !was and !dronematch.crashed(g)) dronematch.killed(g, 0, 0);

    if (!state.destroyed) travelled(in, movement.dt);

    const aim = math.lookDir(look[0], look[1]);
    const side = aim.cross(math.up).normalize();

    dronematch.playerFire(g, shooting, launching, state.pos, aim, side, side.cross(aim));
    dronematch.tick(g, movement.dt);

    if (state.destroyed and !dronecrash.on) dronecrash.begin(g, &state, kind, cockpit(), dronematch.fighters[0].sacrificed);

    if (!state.destroyed and dronecrash.on) fresh(g);

    if (!dronereplay.playing) dronecrash.step(g, &state, movement.dt);

    dronereplay.record(look, bank);

    if (state.destroyed) {
        down_for += movement.dt;

        if (solo()) {
            if (down_for >= dronecrash.card_after) finish(.crash);
        } else if (down_for >= dronematch.respawnDelay() and dronematch.mayRespawn()) respawn(g);
    } else if (solo() and state.spent and altitude() < 0.25 and state.speed() < 1) {
        idle_for += movement.dt;

        if (idle_for >= spent_wait) finish(.battery);
    }

    sync(g);

    if (dronereplay.playing) g.player.pos = dronereplay.listener();
}

fn solo() bool {
    return mode == .free and !dronematch.online;
}

fn finish(why: End) void {
    if (ended != .none) return;

    ended = why;
    dronematch.phase = .over;
}

fn cockpit() @import("mesh.zig").Basis {
    if (last_view) |v| return .{ .x = v.right, .y = v.up, .z = v.forward.neg() };

    return dronemodels.basis(state);
}

fn travelled(in: drone.Input, dt: f32) void {
    const push = @min(1, @abs(in.forward) + @abs(in.strafe) * 0.7 + @max(0, in.climb));

    flight.time += dt;
    flight.distance += state.speed() * dt;
    flight.top = @max(flight.top, state.speed());
    flight.high = @max(flight.high, altitude());
    battery = @max(0, battery - dt * (battery_idle + battery_push * push + @as(f32, if (state.boosting) battery_boost else 0)));

    const heave = 0.32 + 0.4 * push + std.math.clamp(state.push.y / 30, -0.2, 0.25) + @as(f32, if (state.boosting) 0.25 else 0);
    const want = if (state.spent) 0.22 else std.math.clamp(heave, 0.12, 1);

    power += (want - power) * @min(1, dt / drone.motor_lag);
    probe_wait -= dt;

    if (probe_wait > 0) return;

    probe_wait = 0.2;
    probe();
}

fn probe() void {
    const mast = home.add(.{ .y = 5 });
    const to = state.pos.sub(mast);
    const far = to.length();
    const hidden = far > 4 and movement.raycast(world.pieces, mast, to.scale(1 / far), far - 0.5) != null;
    const roofed = movement.raycast(world.pieces, state.pos, .{ .y = 1 }, 14) != null;
    const ahead = math.lookDir(look[0], look[1]);
    const glare = std.math.pow(f32, math.clamp01(ahead.dot(sun)), 5);
    const bright = if (glare > 0.05 and movement.raycast(world.pieces, state.pos, sun, 60) == null) glare else 0;
    const sky = math.clamp01((ahead.y + 0.25) / 0.9);

    blocked = if (hidden) 0.32 else 0;

    const reach = std.math.pow(f32, math.clamp01(far / signal_reach), 1.6) * 0.8;
    const low = 0.1 * math.clamp01(1 - altitude() / 3) * math.clamp01(far / 40);

    signal += (std.math.clamp(1 - reach - blocked - low, 0.06, 1) - signal) * 0.35;
    light_want = 1 - 0.13 * sky - 0.34 * bright + @as(f32, if (roofed) 0.28 else 0);
}

fn follow(g: *Game, dt: f32) void {
    if (state.destroyed) return;

    const upside: f32 = if (settings.invert_y) -1 else 1;

    g.yaw -= stick[0] * stick_yaw * cfg.v.look_sens * dt;
    g.pitch = std.math.clamp(g.pitch - stick[1] * upside * stick_pitch * cfg.v.look_sens * dt, -drone.look_limit, drone.look_limit);
    stick = .{ 0, 0 };

    const lag = look_lag * cfg.v.smoothing;
    const k = if (lag < 0.004) 1 else 1 - @exp(-dt / lag);

    look[0] += (g.yaw - look[0]) * k;
    look[1] += (g.pitch - look[1]) * k;
}

pub fn update(g: *Game, real: f32) void {
    if (dronetitle.up) {
        g.time += real;

        return dronetitle.update(real);
    }

    if (dronematch.settled()) dronereplay.offer(g);

    dronereplay.step(g, real);
    dronespec.update(g, real);

    const dt = real * dronereplay.pace();

    follow(g, dt);
    g.time += dt;
    g.tps = 0;
    g.hit_marker = @max(0, g.hit_marker - dt);
    g.hurt_flash = @max(0, g.hurt_flash - dt);
    g.tracers.age(dt);
    g.impacts.age(dt);
    g.shards.age(dt);
    g.explosions.age(dt);
    @import("boom.zig").step(g, dt);
    g.ageMarks(dt);
    g.popups.age(dt);
    g.trails.age(dt);
    g.puffs.age(dt);
    g.feed.age(dt);
    whirl = if (state.destroyed) 0 else @min(1, whirl + dt * 1.6);
    spin = @mod(spin + dt * (if (whirl < 0.5) 8 + 60 * whirl else 13 + 16 * power), std.math.tau);
    light += (light_want - light) * @min(1, dt * @as(f32, if (light_want < light) 4 else 1.6));
}

fn watched() ?[5]f32 {
    const raw = std.c.getenv("DF_DRONE_WATCH") orelse return null;
    var out = [5]f32{ 0, 9, 0.6, 3, 1e9 };
    var parts = std.mem.splitScalar(u8, std.mem.sliceTo(raw, 0), ',');

    for (&out) |*v| v.* = std.fmt.parseFloat(f32, parts.next() orelse break) catch v.*;

    return out;
}

fn watchView(w: [5]f32) ?View {
    const i: usize = @intFromFloat(@max(0, w[0]));

    if (i >= dronematch.field.count) return null;

    const t = &dronematch.field.targets[i];

    if (dronematch.clock > w[4] and t.active()) _ = dronematch.field.damage(i, t.hp, 0);

    const at = t.center();
    const from = at.add(math.flatDir(t.yaw + w[2]).scale(w[1])).add(.{ .y = w[3] });
    const toward = at.sub(from).normalize();
    const side = toward.cross(math.up).normalize();

    return .{ .eye = from, .forward = toward, .right = side, .up = side.cross(toward), .muzzle = from };
}

pub fn view(g: *const Game) ?View {
    if (!active) return null;

    if (dronetitle.up) return dronetitle.view();
    if (dronereplay.playing) return dronereplay.view();
    if (dronespec.on) return dronespec.view();

    if (watch) |w| {
        if (watchView(w)) |v| return v;
    }

    const alpha = g.accumulator / movement.dt;
    const eye = state.prev.lerp(state.pos, alpha);
    const forward = math.lookDir(look[0], std.math.clamp(look[1], -drone.look_limit, drone.look_limit));
    const right = forward.cross(math.up).normalize();

    if (orbit) |d| {
        const turn = g.time * 0.35 + 0.6;
        const from = eye.add(.{ .x = @cos(turn) * d, .y = d * 0.45, .z = @sin(turn) * d });
        const toward = eye.sub(from).normalize();
        const side = toward.cross(math.up).normalize();

        return .{ .eye = from, .forward = toward, .right = side, .up = side.cross(toward), .muzzle = eye };
    }

    if (dronecrash.on) return dronecrash.view(eye);

    if (chase) {
        const flat = math.lookDir(look[0], std.math.clamp(look[1], -0.6, 0.6));
        const from = eye.sub(flat.scale(chase_back)).add(.{ .y = chase_up });
        const side = flat.cross(math.up).normalize();

        return .{ .eye = from, .forward = flat, .right = side, .up = side.cross(flat), .muzzle = eye.add(flat.scale(0.6)) };
    }

    return .{
        .eye = eye,
        .forward = forward,
        .right = right,
        .up = right.cross(forward),
        .muzzle = eye.add(forward.scale(0.6)),
    };
}

fn rotate(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn firstPerson() bool {
    if (dronetitle.up or dronespec.on) return false;
    if (dronereplay.playing) return dronereplay.firstPerson();

    return !chase and orbit == null and watch == null and !dronecrash.outside();
}

pub fn smooth(raw: View, dt: f32) View {
    if (dronetitle.up) return dronetitle.finish(raw);
    if (dronereplay.playing) return dronereplay.finish(raw, dt);

    const step = @max(dt, 1e-4);
    const rate: [2]f32 = .{ (look[0] - seen[0]) / step, (look[1] - seen[1]) / step };

    seen = look;
    fpvcam.on = firstPerson();

    var out = raw;

    if (dronecrash.on) {
        fpvcam.motion = .{ .gain = dronecrash.gain() * (1 + 1.6 * dronecrash.flash()), .signal = signal, .static = dronecrash.static() };
        out.shoulder_fov = if (fpvcam.on) fpvcam.fovy(0) - render.base_fov else -30;

        return out;
    }

    const lean = -state.roll * bank_share - rate[0] * state.speed() * turn_lean;
    const want = std.math.clamp(lean, -1, 1) * cfg.v.bank;

    bank += (std.math.clamp(want, -bank_cap, bank_cap) - bank) * @min(1, dt * bank_rate);

    const diving = dronematch.kamikaze(0) and !state.destroyed;
    const fast = math.clamp01((state.speed() - dive_speed) / dive_speed);
    const down = math.clamp01(-state.vel.y / @max(state.speed(), 1));
    const want_fov = if (diving) dive_fov * fast * (0.55 + 0.45 * down) else if (state.boosting) rush_fov * fast else 0;

    widen += (want_fov - widen) * @min(1, dt * 5);
    fpvcam.motion = .{
        .yaw = std.math.clamp(rate[0], -6, 6),
        .pitch = std.math.clamp(rate[1], -6, 6),
        .rush = math.clamp01((state.speed() - 9) / 22),
        .throttle = power,
        .gain = 1 + (light - 1) * cfg.v.exposure * 0.5,
        .signal = signal,
    };

    out.up = rotate(raw.up, raw.forward, bank);
    out.right = raw.forward.cross(out.up).normalize();
    out.shoulder_fov = if (fpvcam.on) fpvcam.fovy(widen) - render.base_fov else widen;

    return out;
}

pub fn drawBody(r: *gfx.Renderer, g: *const Game, v: View) void {
    const alpha = g.accumulator / movement.dt;

    if (r.phase == .main) last_view = v;

    sun = r.sun_dir;

    if (dronetitle.up) return dronetitle.draw(r, v);
    if (dronereplay.playing) return dronereplay.draw(r, v);

    dronematch.draw(r, alpha, v.eye);

    const pos = state.prev.lerp(state.pos, alpha);

    dronecrash.draw(r, pos, v.eye);

    if (!dronemodels.ready(kind) or state.destroyed) return;

    if (chase or orbit != null) return dronemodels.drawArmed(r, kind, pos, dronemodels.basis(state), spin, dronematch.fighters[0].gun.missile_wait <= 0, v.eye);

    if (r.phase == .main and watch == null) dronemodels.drawMounted(r, kind, v.eye, .{ .x = v.right, .y = v.up, .z = v.forward.neg() }, .{ .spin = spin, .whirl = whirl });
}
