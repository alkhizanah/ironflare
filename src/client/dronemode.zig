const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const haptics = @import("haptics.zig");
const dronemodels = @import("dronemodels.zig");
const dronematch = @import("dronematch.zig");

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

const bank_share: f32 = 0.35;
const bank_cap: f32 = 0.21;
const bank_rate: f32 = 6;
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
pub var kind: dronemodels.Kind = .lite;
pub var chase = false;
pub var orbit: ?f32 = null;
var watch: ?[5]f32 = null;
pub var fire = false;
pub var missile = false;

var aim_was = false;

pub var last_view: ?View = null;

var bank: f32 = 0;
var spin: f32 = 0;
var widen: f32 = 0;
var shake: f32 = 0;

pub fn start(g: *Game) void {
    active = true;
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

    dronemodels.load(kind);
    dronemodels.load(.heavy);
    dronemodels.load(.lite);
    dronemodels.load(.kamikaze);
    if (@import("net.zig").drone_room) dronematch.beginOnline(mode) else dronematch.begin(mode);

    respawn(g);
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
    dronematch.stop();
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
    down_for = 0;
    bank = 0;
    widen = 0;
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
    state.yaw = g.yaw;
    state.pitch = g.pitch;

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

    const aim = math.lookDir(g.yaw, g.pitch);
    const side = aim.cross(math.up).normalize();

    dronematch.playerFire(g, shooting, launching, state.pos, aim, side, side.cross(aim));
    dronematch.tick(g, movement.dt);

    if (state.destroyed) {
        down_for += movement.dt;

        if (down_for >= dronematch.respawnDelay() and dronematch.mayRespawn()) respawn(g);
    }

    sync(g);
}

pub fn update(g: *Game, dt: f32) void {
    g.time += dt;
    g.tps = 0;
    g.hit_marker = @max(0, g.hit_marker - dt);
    g.hurt_flash = @max(0, g.hurt_flash - dt);
    g.tracers.age(dt);
    g.impacts.age(dt);
    g.shards.age(dt);
    g.explosions.age(dt);
    g.ageMarks(dt);
    g.popups.age(dt);
    g.trails.age(dt);
    g.puffs.age(dt);
    g.feed.age(dt);
    spin = @mod(spin + dt * (if (state.destroyed) @as(f32, 4) else 40 + state.speed() * 1.5), std.math.tau);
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
    const look = at.sub(from).normalize();
    const side = look.cross(math.up).normalize();

    return .{ .eye = from, .forward = look, .right = side, .up = side.cross(look), .muzzle = from };
}

pub fn view(g: *const Game) ?View {
    if (!active) return null;

    if (watch) |w| {
        if (watchView(w)) |v| return v;
    }

    const alpha = g.accumulator / movement.dt;
    const eye = state.prev.lerp(state.pos, alpha);
    const forward = math.lookDir(g.yaw, std.math.clamp(g.pitch, -drone.look_limit, drone.look_limit));
    const right = forward.cross(math.up).normalize();

    if (orbit) |d| {
        const turn = g.time * 0.35 + 0.6;
        const from = eye.add(.{ .x = @cos(turn) * d, .y = d * 0.45, .z = @sin(turn) * d });
        const look = eye.sub(from).normalize();
        const side = look.cross(math.up).normalize();

        return .{ .eye = from, .forward = look, .right = side, .up = side.cross(look), .muzzle = eye };
    }

    if (state.destroyed) {
        const k = @min(down_for / 0.6, 1);
        const back = math.lookDir(g.yaw, 0);
        const from = eye.sub(back.scale(2 + 6 * k)).add(.{ .y = 1.5 + 6 * k });
        const look = eye.sub(from).normalize();
        const side = look.cross(math.up).normalize();

        return .{ .eye = from, .forward = look, .right = side, .up = side.cross(look), .muzzle = eye };
    }

    if (chase) {
        const flat = math.lookDir(g.yaw, std.math.clamp(g.pitch, -0.6, 0.6));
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

pub fn smooth(raw: View, dt: f32) View {
    const want = std.math.clamp(-state.roll * bank_share, -bank_cap, bank_cap);

    bank += (want - bank) * @min(1, dt * bank_rate);

    const diving = dronematch.kamikaze(0) and !state.destroyed;
    const fast = math.clamp01((state.speed() - dive_speed) / dive_speed);
    const down = math.clamp01(-state.vel.y / @max(state.speed(), 1));
    const want_fov = if (diving) dive_fov * fast * (0.55 + 0.45 * down) else if (state.boosting) rush_fov * fast else 0;

    widen += (want_fov - widen) * @min(1, dt * 5);
    shake = if (diving) fast * fast * 0.012 else 0;

    const jitter = if (shake > 0) @sin(@as(f32, @floatCast(rl.GetTime())) * 61) * shake else 0;
    var out = raw;

    out.up = rotate(raw.up, raw.forward, bank + jitter);
    out.right = raw.forward.cross(out.up).normalize();
    out.shoulder_fov = widen;

    return out;
}

pub fn drawBody(r: *gfx.Renderer, g: *const Game, v: View) void {
    const alpha = g.accumulator / movement.dt;

    if (r.phase == .main) last_view = v;

    dronematch.draw(r, alpha, v.eye);

    if (!dronemodels.ready(kind) or state.destroyed) return;

    const pos = state.prev.lerp(state.pos, alpha);

    if (chase or orbit != null) return dronemodels.drawWorld(r, kind, pos, dronemodels.basis(state), spin, v.eye);

    if (r.phase == .main and watch == null) dronemodels.drawMounted(r, kind, v.eye, .{ .x = v.right, .y = v.up, .z = v.forward.neg() }, spin);
}
