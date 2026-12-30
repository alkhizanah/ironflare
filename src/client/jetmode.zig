const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const air = @import("air.zig");
const airsea = @import("airsea.zig");
const clouds = @import("clouds.zig");
const audio = @import("audio.zig");
const haptics = @import("haptics.zig");
const mesh = @import("mesh.zig");
const models_mod = @import("models.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const settings = @import("settings.zig");
const render = @import("render.zig");
const boom = @import("boom.zig");
const fx = @import("guidedfx.zig");
const launchfx = @import("launchfx.zig");
const smoketrail = @import("smoketrail.zig");
const jetart = @import("jetart.zig");
const jetparts = @import("jetparts.zig");
const jetrush = @import("jetrush.zig");
const jetpaint = @import("jetpaint.zig");
const missileart = @import("missileart.zig");
const net = @import("net.zig");
const jetonline = @import("jetonline.zig");

const math = shared.math;
const movement = shared.movement;
const jetfight = shared.jetfight;
const jetflight = shared.jetflight;
const guided = shared.guided;
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub const Scheme = enum { mouse, stick };

pub const Note = struct { text: [96:0]u8 = @splat(0), len: usize = 0, left: f32 = 0, from: u8 = 0 };

pub const Tell = struct { killer: ?u8, dead: u8, left: f32 = 0, gun: bool = false, crashed: bool = false };

const aim_most: f32 = 1.15;
const lens: f32 = 65;
const speed_lens: f32 = 12;
const low_lens: f32 = 4;
const surge_lens: f32 = 8;
const fall_back: f32 = 5.5;
const sound_speed: f32 = 340;
const look_rest: f32 = 1;
const wreck_trail = jetfight.missile_cap;
const jet_trail = wreck_trail + jetfight.seats;
const tip_trail = jet_trail + jetfight.seats;
const debris_trail = tip_trail + jetfight.seats * 2;
const debris_count = fx.trail_count - debris_trail;

pub var active = false;
pub var pending: ?jetfight.Setup = null;
pub var autopilot = false;
pub var fight: jetfight.Fight = .{};
pub var scheme: Scheme = .mouse;
pub var aim: Vec3 = .{ .z = 1 };
pub var shown: View = undefined;
pub var shown_fov: f32 = 80;
pub var notes: [2]Note = @splat(.{});
pub var tells: [4]Tell = @splat(.{ .killer = null, .dead = 0 });
pub var watching = false;
pub var last_loss: ?jetfight.Event = null;
pub var clearance: f32 = 0;
pub var terrain_danger = false;

const Debris = struct { live: bool = false, at: Vec3 = .{}, prev: Vec3 = .{}, vel: Vec3 = .{}, age: f32 = 0, life: f32 = 0, kind: u8 = 0, part: ?u8 = null, fwd: Vec3 = .{ .z = 1 }, up: Vec3 = .{ .y = 1 }, axis: Vec3 = .{ .y = 1 }, spin: f32 = 0 };

var debris: [debris_count]Debris = @splat(.{});
var debris_next: usize = 0;
var last_yaw: f32 = 0;
var gas: f32 = 0;
var brake: f32 = 0;
var held: jetfight.Order = .{};
var tapped: jetfight.Order = .{};
var axes: [2]f32 = .{ 0, 0 };
var barrel: f32 = 0;
var glance: [2]f32 = .{ 0, 0 };
var idle: f32 = 9;
var held_for: [2]f32 = .{ 0, 0 };
var by_keys = false;
var skimmed: [jetfight.seats]f32 = @splat(0);
var chase_dir: Vec3 = .{ .z = 1 };
var cam_dir: Vec3 = .{ .z = 1 };
var cam_up: Vec3 = .{ .y = 1 };
var cam_far: f32 = 22;
var widen: f32 = 0;
var surge: f32 = 0;
var aid: shared.jetaid.Memory = .{};
pub var low_rush: f32 = 0;
var kick: f32 = 0;
var boom_wait: f32 = 0;
var ground: f32 = 0;
var heave: f32 = 0;
var rough: f32 = 0;
pub var felt_g: f32 = 1;
pub var felt_alpha: f32 = 0;
var gone: f32 = 0;
var fresh = true;
var burn_look: [jetfight.seats]f32 = @splat(0);
var gun_sound: f32 = 0;
var alarm: f32 = 0;
var terrain_sample: f32 = 0;
var talk_wait: f32 = 0;
var clock: f32 = 0;
var attacker: ?u8 = null;
var attacked_at: f32 = 0;
var pad_live = false;
var bolts: f32 = 0;

pub fn booked() bool {
    return pending != null or active;
}

pub fn wanted(kind: usize) bool {
    // Late joiners can select any aircraft. Load their existing LODs with
    // the map so an arrival never blocks a flight frame on asset I/O.
    if (net.jet_room) return kind < jetfight.jets.len;
    const s = pending orelse fight.setup;

    if (kind == s.kind) return true;

    for (s.roster) |pair| {
        for (pair) |k| {
            if (k == kind) return true;
        }
    }

    return false;
}

pub fn book(setup: jetfight.Setup) void {
    pending = setup;
    pending.?.roster = jetfight.rosterFor(setup.seed);
}

fn cloudAt(p: Vec3) f32 {
    return clouds.density(p);
}

fn openSea(_: f32, _: f32) f32 {
    return 0;
}

pub fn start(g: *Game, r: *gfx.Renderer) void {
    const setup = pending orelse return;

    pending = null;
    active = true;
    autopilot = (@import("walkcam.zig").setting("DF_JET_AUTO", "debug.df.jetauto") orelse 0) > 0;
    hand_test = std.c.getenv("DF_JET_HAND") != null;
    trick = if (std.c.getenv("DF_JET_TRICK")) |raw| std.meta.stringToEnum(Trick, std.mem.sliceTo(raw, 0)) orelse .none else .none;
    g.bots_off = true;
    g.bots = .{};
    g.player.jetpack = false;
    g.tps = 0;
    g.ads = 0;
    r.clearCombatAir();
    fx.load(std.heap.page_allocator);
    missileart.load();

    if (!airsea.load(std.heap.page_allocator, r.environment.id, r.sun_dir)) std.log.err("jet mode has no sky", .{});

    fight.ground = if (shared.terrain.current == .airspace) shared.maps.airspace.surface else openSea;
    fight.cloud = cloudAt;
    fight.trees = if (shared.terrain.current == .airspace) airsea.trees.touches else null;
    begin(g, setup);
}

pub fn begin(g: *Game, setup: jetfight.Setup) void {
    var s = setup;

    if (autopilot and !net.jet_room) s.human = false;

    fight.begin(s);
    fight.setup = s;
    fx.reset();
    @import("killcam.zig").reset();
    boom.reset();
    launchfx.reset();
    fx.own_trail = jet_trail + jetfight.you;
    debris = @splat(.{});
    notes = @splat(.{});
    tells = @splat(.{ .killer = null, .dead = 0 });
    burn_look = @splat(0);
    clock = 0;
    attacker = null;
    last_loss = null;
    terrain_sample = 0;
    terrain_danger = false;
    last_yaw = g.yaw;
    scheme = if (settings.mouse_jet) .mouse else .stick;
    was = @splat(false);
    g.pitch = 0;
    held = .{};
    tapped = .{};
    snapCamera();
}

pub fn restart(g: *Game) void {
    if (net.jet_room) return;
    var s = fight.setup;

    s.seed +%= 1;
    s.human = !autopilot;
    begin(g, s);
}

pub fn stop() void {
    if (active) {
        airsea.drop();
        missileart.unload();
        fx.drop();
    }

    active = false;
    pending = null;
    autopilot = false;
}

pub fn over() bool {
    return active and fight.over and fight.over_for > 3.5;
}

pub fn me() *jetfight.Fighter {
    return &fight.fighters[jetfight.you];
}

pub fn level() f32 {
    const p = me();

    if (!p.alive) return 0.12;

    return math.clamp01(0.2 + 0.45 * p.fly.engine + 0.35 * burn_look[jetfight.you]);
}

pub fn snapCamera() void {
    fresh = true;
    surge = 0;
    kick = 0;
    boom_wait = 0;
    low_rush = 0;
    aid = .{};
    glance = .{ 0, 0 };
    idle = 9;
    held_for = .{ 0, 0 };
    gone = 0;
    aim = me().fly.fwd;
}

fn turn(v: Vec3, axis: Vec3, a: f32) Vec3 {
    const c = @cos(a);
    const s = @sin(a);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn read(g: *Game, c: Controls, captured: bool, pad: ?c_int, dt: f32) void {
    const swing = std.math.atan2(@sin(g.yaw - last_yaw), @cos(g.yaw - last_yaw));
    const lift = g.pitch;
    const flip: f32 = if (settings.invert_y) -1 else 1;

    g.pitch = 0;
    last_yaw = g.yaw;
    axes = .{ 0, 0 };
    barrel = 0;
    gas = 0;
    brake = 0;
    held = .{};
    watching = false;

    var order: jetfight.Order = .{};
    var looking = false;
    var free_look = false;

    by_keys = false;

    if (captured) {
        const mouse = rl.GetMouseDelta();

        const c_down = rl.IsKeyDown(rl.KEY_C);

        looking = settings.mouse_jet and c_down;
        free_look = pad == null;

        if (!settings.mouse_jet) scheme = .stick else if (!looking and (mouse.x != 0 or mouse.y != 0)) scheme = .mouse;
        if (rl.IsKeyDown(rl.KEY_W) or rl.IsKeyDown(rl.KEY_LEFT_SHIFT)) gas = 1;
        if (rl.IsKeyDown(rl.KEY_S)) brake = 1;
        if (rl.IsKeyDown(rl.KEY_Q)) barrel -= 1;
        if (rl.IsKeyDown(rl.KEY_E)) barrel += 1;
        if (rl.IsKeyDown(rl.KEY_RIGHT) or rl.IsKeyDown(rl.KEY_D)) axes[0] += 1;
        if (rl.IsKeyDown(rl.KEY_LEFT) or rl.IsKeyDown(rl.KEY_A)) axes[0] -= 1;
        if (rl.IsKeyDown(rl.KEY_DOWN) or rl.IsKeyDown(rl.KEY_SPACE)) axes[1] += 1;
        if (rl.IsKeyDown(rl.KEY_UP) or rl.IsKeyDown(rl.KEY_LEFT_CONTROL)) axes[1] -= 1;
        if (axes[0] != 0 or axes[1] != 0) scheme = .stick;

        by_keys = scheme == .stick;

        order.gun = rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT);
        order.missile = rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_RIGHT) or rl.IsKeyPressed(rl.KEY_F);
        order.flare = rl.IsKeyPressed(rl.KEY_X) or rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_MIDDLE);
        order.next = rl.IsKeyPressed(rl.KEY_R) or rl.IsKeyPressed(rl.KEY_TAB);
        watching = c_down and !settings.mouse_jet;
    }

    if (pad) |id| {
        const x = deadened(rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X));
        const y = deadened(rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y));

        if (x != 0 or y != 0) {
            scheme = .stick;
            by_keys = false;
            axes = .{ x, y * flip };
        }

        gas = @max(gas, trigger(id, rl.GAMEPAD_AXIS_RIGHT_TRIGGER));
        brake = @max(brake, trigger(id, rl.GAMEPAD_AXIS_LEFT_TRIGGER));
        order.gun = order.gun or rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1);
        order.missile = order.missile or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1);
        order.flare = order.flare or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT);
        order.next = order.next or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP);
        watching = watching or rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT);
    }

    if (touch.active()) {
        by_keys = false;
        scheme = .stick;

        if (c.right != 0 or c.forward != 0) axes = .{ c.right, -c.forward * flip };
        if (c.boost) gas = 1;
        if (c.jet_descend) brake = 1;

        const missile = c.aim;
        const flare = c.jet_ascend;
        const next = c.enter;

        order.gun = c.fire_down;
        order.missile = missile and !was[0];
        order.flare = flare and !was[1];
        order.next = next and !was[2];
        was = .{ missile, flare, next };
    }

    if (gas > 0.5 and brake > 0.5) {
        held.in.hard = true;
        gas = 0;
    }

    if (hand_test) {
        scheme = .mouse;
        aim = turn(aim, math.up, dt * 0.9 * @sin(clock * 0.45));
        aim = turn(aim, cam_dir.cross(cam_up).normalize(), dt * 0.35 * @cos(clock * 0.8)).normalize();
        order.gun = @mod(clock, 4) < 1;
        order.missile = @mod(clock, 6) < 0.05;
    }

    if (trick != .none) {
        by_keys = false;
        perform();
    }

    if (scheme == .mouse and !looking) {
        aim = turn(aim, cam_up, swing);
        aim = turn(aim, cam_dir.cross(cam_up).normalize(), lift).normalize();
        easeBack(1, dt);
    } else {
        const lively = swing != 0 or lift != 0;

        glance[0] = std.math.atan2(@sin(glance[0] + swing), @cos(glance[0] + swing));
        glance[1] = std.math.clamp(glance[1] + lift, -0.9, 0.9);

        idle = if (order.gun or order.missile) 9 else if (lively) 0 else idle + dt;

        if (!looking) easeBack(if (free_look) math.clamp01((idle - look_rest) * 2.5) else if (lively) 0 else 1, dt);
    }

    held.gun = order.gun;
    tapped.missile = tapped.missile or order.missile;
    tapped.flare = tapped.flare or order.flare;
    tapped.next = tapped.next or order.next;
}

fn easeBack(strength: f32, dt: f32) void {
    const k = @exp(-dt * 4.2 * strength);

    for (&glance) |*x| x.* = if (@abs(x.*) < 0.0004) 0 else x.* * k;
}

var was: [3]bool = @splat(false);
var hand_test = false;
var trick: Trick = .none;

const Trick = enum { none, turn, loop, dive, hard, whip, stall };

fn perform() void {
    const s = me().fly;
    const now = clock - 3;

    scheme = .stick;
    axes = .{ 0, 0 };

    if (now < 0) return;

    switch (trick) {
        .none => {},
        .turn => axes[0] = 1,
        .loop => axes[1] = 1,
        .dive => axes[1] = if (now < 9 and s.pos.y > 900 and s.fwd.y > -0.7) -1 else if (s.pos.y < 900 or now > 9) 1 else 0,
        .hard => {
            axes[0] = 1;
            axes[1] = 0.6;
            held.in.hard = true;
        },
        .whip => {
            if (now < 9) brake = 1 else if (now < 11) {
                axes[1] = 1;
                held.in.hard = true;
            } else gas = 1;
        },
        .stall => {
            brake = if (now < 20) 1 else 0;

            if (s.fwd.y < 0.9 and now < 5) axes[1] = 1;
        },
    }
}

fn deadened(v: f32) f32 {
    const a = @abs(v);

    return if (a < 0.12) 0 else std.math.sign(v) * std.math.pow(f32, @min(1, (a - 0.12) / 0.86), 1.35);
}

fn trigger(id: c_int, axis: c_int) f32 {
    const v = (rl.GetGamepadAxisMovement(id, axis) + 1) / 2;

    return if (v < 0.08) 0 else v;
}

pub fn tick(g: *Game) void {
    if (@import("killcam.zig").held()) return;

    const p = me();

    if (p.alive) {
        const nose = guided.angle(p.fly.fwd, aim);

        if (nose > aim_most) aim = guided.turned(p.fly.fwd, aim, aim_most);
        if (scheme == .stick) aim = p.fly.fwd;
    }

    if (net.jet_room and autopilot) {
        p.order = shared.jetpilot.think(&fight, jetfight.you, movement.dt);
    } else if (!p.bot) {
        // Apply digital travel once per simulation tick, independent of the
        // display frame rate. Releasing a key never hands the nose to a target.
        var stick = axes;
        if (by_keys) {
            for (&stick, &held_for) |*x, *t| x.* = jetflight.keyAxis(t, x.*, movement.dt);
        } else held_for = .{ 0, 0 };

        const pointing = scheme == .mouse;
        var in: jetflight.Input = .{};

        if (settings.expert_jet) {
            in = if (pointing) jetflight.toward(p.fly, aim, 1.1) else jetflight.stick(p.fly, stick[0], stick[1]);

            if (barrel != 0) in.roll = barrel;

            in.push = gas - brake;
            in.hard = held.in.hard;
            aid = .{};
        } else {
            const help = shared.jetaid.fly(&fight, jetfight.you, .{ .side = stick[0], .pull = stick[1], .pointing = pointing, .aim = aim, .gas = gas, .brake = brake, .roll = barrel, .hard = held.in.hard }, &aid);
            in = help.in;

            if (pointing) aim = swung(aim, help.aim, ease(3.5, movement.dt)).normalize();
        }

        p.order = .{ .in = in, .gun = held.gun, .missile = tapped.missile, .flare = tapped.flare, .next = tapped.next };
    }

    tapped = .{};

    const alive = p.alive;
    const hp = p.hp;
    const speed = p.fly.speed;

    fight.event_count = 0;
    const speed_delta = if (net.jet_room) jetonline.tick(g) else local: {
        fight.step(movement.dt);
        break :local p.fly.speed - speed;
    };
    clock += movement.dt;

    const acceleration = speed_delta / movement.dt;
    const push: f32 = if (!alive or !p.alive) 0 else if (p.fly.burning)
        math.clamp01(acceleration / 48)
    else if (p.fly.braking)
        -math.clamp01(-acceleration / 62)
    else
        0;
    surge += (push - surge) * ease(if (@abs(push) > @abs(surge)) 8 else 4, movement.dt);
    if (p.alive and !alive) snapCamera();

    boom_wait = @max(0, boom_wait - movement.dt);
    kick *= @exp(-movement.dt * 3.4);
    if (alive and p.alive and speed < sound_speed and p.fly.speed >= sound_speed and boom_wait <= 0) {
        boom_wait = 8;
        kick = 1;
        audio.cue(.boom_big, null, 0.5, 0.62);
        haptics.play(.blast, 0.35);
    }

    low_rush = if (alive and p.alive) (1 - shared.terrain.smooth(40, 170, clearance)) * math.clamp01((p.fly.speed - 90) / 160) else 0;

    if (p.hp < hp) {
        g.hurt_flash = 0.3;
        haptics.play(.hurt, 0.35 + (hp - p.hp) / 80);
    }

    for (fight.events[0..fight.event_count]) |e| happen(g, e);

    drift(movement.dt);
    feedTrails();
    fx.step(movement.dt);
    boom.advance(movement.dt);
    launchfx.step(movement.dt);
    rough = math.approach(rough, if (p.alive) math.clamp01(cloudAt(p.fly.pos) * 1.4) else 0, movement.dt * 1.6);
    g.player.pos = p.fly.pos;
    g.player.vel = p.fly.vel();
    g.player.grounded = true;
    g.prev_pos = g.player.pos;
}

fn drift(dt: f32) void {
    for (&debris) |*d| {
        if (!d.live) continue;

        d.age += dt;
        d.prev = d.at;
        d.vel = d.vel.scale(1 - 0.5 * dt);
        d.vel.y -= 26 * dt;
        d.at = d.at.add(d.vel.scale(dt));
        d.fwd = turn(d.fwd, d.axis, d.spin * dt).normalize();
        d.up = turn(d.up, d.axis, d.spin * dt).normalize();

        if (d.age > d.life or d.at.y < 0) {
            if (d.at.y < 0 and d.part != null) boom.drench(d.at, 12);

            d.live = false;
        }
    }
}

fn basisOf(fwd: Vec3, up: Vec3) Basis {
    const x = up.cross(fwd).normalize();

    return .{ .x = x, .y = fwd.cross(x), .z = fwd };
}

fn poseOf(p: *const jetfight.Fighter, alpha: f32) jetart.Pose {
    const s = p.fly;

    return .{ .kind = p.kind, .pos = s.prev.lerp(s.pos, alpha), .basis = basisOf(s.fwd_prev.lerp(s.fwd, alpha).normalize(), s.up_prev.lerp(s.up, alpha).normalize()) };
}

fn shaken(i: usize, pose: jetart.Pose, alpha: f32) jetart.Pose {
    const buffet = fight.fighters[i].fly.buffet;
    const bumps = if (i == jetfight.you) rough else 0;

    if (buffet < 0.02 and bumps < 0.02) return pose;

    const t = clock + movement.dt * alpha + @as(f32, @floatFromInt(i)) * 1.7;
    const rock = buffet * 0.016 * @sin(t * 67) + bumps * 0.013 * (@sin(t * 13.1) + 0.6 * @sin(t * 21.7 + 1));
    const nod = buffet * 0.01 * @sin(t * 53 + 2) + bumps * 0.006 * @sin(t * 17.3 + 0.5);
    const lift = buffet * 0.05 * @sin(t * 59) + bumps * 0.11 * (@sin(t * 9.7) + 0.5 * @sin(t * 19.1 + 2));
    const fwd = turn(pose.basis.z, pose.basis.x, nod).normalize();

    return .{ .kind = pose.kind, .pos = pose.pos.add(pose.basis.y.scale(lift)), .basis = basisOf(fwd, turn(pose.basis.y, pose.basis.z, rock)) };
}

const missile_scale: f32 = 0.8;
const ignition_delay: f32 = 0.037;

fn missileAt(m: guided.Missile, alpha: f32) Vec3 {
    return m.pos.sub(m.vel.scale(movement.dt * (1 - alpha)));
}

fn missileNozzle(at: Vec3, forward: Vec3) Vec3 {
    return at.sub(forward.scale(missileart.missile_tail * missile_scale));
}

fn feedTrails() void {
    for (fight.missiles, 0..) |m, i| {
        if (!m.active or m.lived < ignition_delay) continue;

        const at = missileNozzle(m.pos, m.vel.normalize());

        if (m.lived - ignition_delay < movement.dt) {
            smoketrail.cut(i);
            launchfx.kick(.jet, at, m.vel.normalize().neg(), m.vel, 1, m.owner == jetfight.you);
        }

        if (!m.burning()) {
            const left = @exp(m.fuel * 2.2);

            smoketrail.feed(i, .jet, at, m.vel, 0.12 + 0.5 * left, 0.3 + 0.45 * left, 1);

            continue;
        }

        const end = math.clamp01(m.fuel / 0.5);
        const early = 1 - math.clamp01((m.lived - 1.1) / 0.8);

        smoketrail.feed(i, .jet, at, m.vel, (0.35 + 0.65 * end) * (0.84 + 0.16 * early), (0.55 + 0.45 * end) * (0.86 + 0.34 * early), 1);
        launchfx.shed(.jet, at, m.vel, 1.2, end, movement.dt);
        launchfx.hum(.jet, at, m.vel, 0.4 + 0.6 * end);
    }

    for (&fight.fighters, 0..) |*p, i| {
        const burn: f32 = if (p.alive and p.fly.burning) 1 else 0;

        burn_look[i] = math.approach(burn_look[i], burn, movement.dt * 5);

        if (!p.active or !p.alive) continue;

        const pose = poseOf(p, 1);
        const hard = math.clamp01((p.fly.load - 0.4) / 0.4);

        if (hard > 0.05 and p.fly.pos.sub(eye()).length() < 3200) {
            fx.feed(tip_trail + i * 2, .tip, jetart.tip(pose, 1), .{}, hard);
            fx.feed(tip_trail + i * 2 + 1, .tip, jetart.tip(pose, -1), .{}, hard);
        }

        if (p.smoking()) fx.feed(jet_trail + i, if (p.aflame()) .black else .damage, jetart.rear(pose), p.fly.vel().scale(0.04), if (p.aflame()) 0.75 else 1);
    }

    for (&fight.fighters, &skimmed) |*p, *far| {
        if (!p.active or !p.alive or p.fly.pos.y > 400) continue;

        const land = fight.ground(p.fly.pos.x, p.fly.pos.z);
        const side = p.fly.right();

        jetrush.kickUp(far, p.fly.pos, p.fly.vel(), vec(side.x, 0, side.z), @max(0, land), land <= 0.5, 17, 75, movement.dt);
    }

    for (fight.wrecks, 0..) |w, i| {
        if (w.active) fx.feed(wreck_trail + i, .black, w.pos, w.vel.scale(0.05), 1);
    }

    for (debris, 0..) |d, i| {
        if (d.live) fx.feed(debris_trail + i, .debris, d.at, .{}, 1);
    }

    for (fight.flares) |f| {
        if (!f.active) continue;

        bolts += 1;

        if (@mod(bolts, 3) != 0) continue;

        fx.puff(.{ .at = f.pos, .vel = f.vel.scale(0.15), .drag = 1.2, .life = 1.7, .from = 0.6, .to = 3.6, .tint = .{ 1, 0.98, 0.95 }, .late = .{ 0.92, 0.93, 0.95 }, .alpha = 0.62, .heat = 0.25, .shade = 0.4, .cell = @fromBackingInt(@as(u8, @intFromFloat(@mod(bolts, 4)))), .turn = bolts });
    }
}

fn throwOff(at: Vec3, vel: Vec3, kind: u8, part: ?u8, fwd: Vec3, up: Vec3, push: f32) void {
    const d = &debris[debris_next];
    const out = vec(fight.roll() - 0.5, fight.roll() - 0.35, fight.roll() - 0.5).normalize();

    debris_next = (debris_next + 1) % debris_count;
    d.* = .{ .live = true, .at = at, .prev = at, .vel = vel.add(out.scale(push * (0.5 + fight.roll()))), .life = if (part != null) 14 else 2.4 + 2 * fight.roll(), .kind = kind, .part = part, .fwd = fwd, .up = up, .axis = out, .spin = 2 + fight.roll() * 5 };
}

fn eye() Vec3 {
    return if (fresh) me().fly.pos else shown.eye;
}

fn hear(clip: audio.Clip, at: Vec3, loud: f32, reach: f32, pitch: f32) void {
    const d = at.sub(eye()).length();
    const k = loud / (1 + (d / reach) * (d / reach));

    if (k > 0.03) audio.cue(clip, null, @min(1, k), pitch);
}

pub fn recentAttacker() ?u8 {
    return if (clock - attacked_at < 3.5) attacker else null;
}

fn happen(g: *Game, e: jetfight.Event) void {
    const mine = e.who == jetfight.you;
    const by_me = e.by != null and e.by.? == jetfight.you;

    if (mine and (e.what == .hit or e.what == .blast)) {
        attacker = e.by;
        attacked_at = clock;
    }

    switch (e.what) {
        .launch => {
            fx.cut(e.slot);
            hear(.gun_boomer, e.at, if (mine) 0.75 else 0.7, 260, 0.82);
            if (mine or e.at.distance(eye()) < 650) {
                // The release haze drifts with the wing. The brighter ignition
                // follows the missile nozzle once the missile clears the rail.
                const p = &fight.fighters[e.who];
                const wake = p.fly.vel().scale(0.8);
                for ([_]f32{ 0.3, 0.85, 1.5 }, 0..) |back, i| {
                    const side: f32 = @floatFromInt(i);
                    fx.puff(.{
                        .at = e.at.sub(p.fly.fwd.scale(back)),
                        .vel = wake.sub(p.fly.up.scale(7 + side * 2.1)).add(p.fly.right().scale(side * 2 - 1.5)),
                        .life = 0.27 + side * 0.09,
                        .from = 0.38 + side * 0.14,
                        .to = 2.2 + side * 0.6,
                        .tint = .{ 0.93, 0.91, 0.87 },
                        .late = .{ 0.77, 0.8, 0.84 },
                        .alpha = 0.61,
                        .shade = 0.62,
                        .cell = @fromBackingInt(@as(u8, @intCast(i))),
                        .turn = side * 2.4,
                        .spin = side - 0.6,
                    });
                }
            }

            if (mine) haptics.play(.rocket, 0.6);
        },
        .hit => {
            fx.spark(e.at, e.vel);

            if (by_me) audio.cue(.hitmark, null, 0.6, 1);
            if (mine) audio.cue(.hit_metal, null, 0.8, 0.8);
        },
        .blast => {
            boom.go(e.at, e.vel.scale(0.5), 6);
            hear(.boom_big, e.at, 1, 700, 1.05);

            for (0..4) |_| throwOff(e.at, e.vel.scale(0.8), 0, null, .{ .z = 1 }, .{ .y = 1 }, 70);

            if (by_me) audio.cue(.headshot, null, 0.7, 1);
        },
        .fizzle => {
            fx.puff(.{ .at = e.at, .vel = .{}, .life = 0.7, .from = 1.6, .to = 6, .tint = .{ 0.9, 0.9, 0.9 }, .late = .{ 0.8, 0.8, 0.82 }, .heat = 0.7, .alpha = 0.7 });
        },
        .kill => {
            boom.go(e.at, e.vel.scale(0.5), 12);
            hear(.boom_big, e.at, 1, 1100, 0.78);

            for (0..7) |_| throwOff(e.at, e.vel.scale(0.85), 0, null, .{ .z = 1 }, .{ .y = 1 }, 95);

            tell(e);

            if (mine) {
                last_loss = e;
                haptics.play(.blast_big, 1);
            } else if (by_me) {
                haptics.play(.blast, 0.5);
                g.hit_marker = 0.4;
            }
        },
        .tear => {
            const w = fight.wrecks[e.who];

            boom.go(e.at, e.vel.scale(0.5), 9);
            hear(.boom_big, e.at, 0.9, 900, 0.9);

            for (0..jetparts.count) |i| throwOff(w.pos, w.vel, w.kind, @intCast(i), w.fwd, w.up, if (i == 3) 14 else 34);
        },
        .flare => hear(.fireball, e.at, 0.5, 200, 1.5),
        .splash => {
            boom.drench(vec(e.at.x, 1, e.at.z), 34);
            hear(.boom_big, e.at, 0.7, 600, 0.6);
        },
        .respawn => {
            if (mine) {
                attacker = null;
                last_loss = null;
                terrain_sample = 0;
                snapCamera();
            }
        },
        .over => {},
    }
}

fn tell(e: jetfight.Event) void {
    var i: usize = tells.len - 1;

    while (i > 0) : (i -= 1) tells[i] = tells[i - 1];

    tells[0] = .{ .killer = e.by, .dead = e.who, .left = 6, .gun = e.gun, .crashed = e.crashed };

    const by = e.by orelse return;
    const side = fight.fighters[jetfight.you].side;
    const lines = [_][]const u8{ "Splash one.", "Good hit, one falling.", "Bandit down.", "One less to worry about.", "That one is finished." };
    const losses = [_][]const u8{ "I am hit, going down.", "Losing it, ejecting.", "They got me." };

    if (fight.fighters[e.who].side == side and e.who != jetfight.you) {
        say(e.who, losses[@min(losses.len - 1, @as(usize, @intFromFloat(fight.roll() * losses.len)))]);
    } else if (fight.fighters[by].side == side and by != jetfight.you) {
        say(by, lines[@min(lines.len - 1, @as(usize, @intFromFloat(fight.roll() * lines.len)))]);
    }
}

fn say(from: u8, text: []const u8) void {
    if (talk_wait > 0) return;

    talk_wait = 4;
    notes[1] = notes[0];
    notes[0] = .{ .from = from, .left = 4.5, .len = text.len };
    @memcpy(notes[0].text[0..text.len], text);
    notes[0].text[text.len] = 0;
}

pub fn update(g: *Game, dt: f32) void {
    const p = me();

    g.time += dt;
    g.tps = 0;
    g.hit_marker = @max(0, g.hit_marker - dt);
    g.hurt_flash = @max(0, g.hurt_flash - dt);
    talk_wait = @max(0, talk_wait - dt);

    for (&notes) |*n| n.left = @max(0, n.left - dt);
    for (&tells) |*t| t.left = @max(0, t.left - dt);

    terrain_sample -= dt;
    if (p.alive and terrain_sample <= 0) {
        terrain_sample = 0.075;
        clearance = @max(0, p.fly.pos.y - fight.floorAt(p.fly.pos));
        const danger = fight.terrainAhead(p.fly.pos, p.fly.vel());
        if (danger and !terrain_danger) audio.cue(.ui_error, null, 0.56, 0.75);
        terrain_danger = danger;
    } else if (!p.alive) terrain_danger = false;

    gun_sound -= dt;

    const firing = p.alive and p.order.gun and !p.jammed and !fight.over;

    if (firing and gun_sound <= 0) {
        gun_sound = 0.1;
        audio.cue(.gun_spinner, null, 0.55, 0.86);
        haptics.play(.aircraft_gun, 0.35);
    }

    if (p.alive and fight.threat(jetfight.you) != null) {
        alarm -= dt;

        if (alarm <= 0) {
            const t = fight.threat(jetfight.you).?;

            alarm = std.math.clamp(t.seconds * 0.16, 0.12, 0.5);
            audio.cue(.ui_error, null, 0.42 + 0.16 * (1 - math.clamp01(t.seconds / 3.5)), 1 + 0.5 * (1 - math.clamp01(t.seconds / 3.5)));
        }

        if (talk_wait <= 0 and fight.setup.per_side > 1) {
            for (fight.fighters, 0..) |f, i| {
                if (i == jetfight.you or !f.active or !f.alive or f.side != p.side) continue;

                say(@intCast(i), "Missile on you, break hard!");

                break;
            }
        }
    } else alarm = 0;
}

pub fn view(g: *const Game) ?View {
    if (!active) return null;

    frameAt(g);

    const pose = poseOf(me(), shown_alpha);

    if (fresh) return .{ .eye = pose.pos.sub(pose.basis.z.scale(24)), .forward = pose.basis.z, .right = pose.basis.x.neg(), .up = pose.basis.y, .muzzle = pose.pos };

    return shown;
}

fn ease(rate: f32, dt: f32) f32 {
    return 1 - @exp(-rate * dt);
}

fn swung(from: Vec3, to: Vec3, k: f32) Vec3 {
    return guided.turned(from, to, guided.angle(from, to) * k);
}

pub fn smooth(raw: View, dt: f32) View {
    const g_alpha = shown_alpha;
    const p = me();
    var pose = poseOf(p, g_alpha);
    const w = fight.wrecks[jetfight.you];
    const lost = !p.alive;

    if (lost and w.active) pose.pos = w.prev.lerp(w.pos, g_alpha);
    if (lost and !w.active) pose.pos = last_at;

    last_at = pose.pos;

    const fwd = pose.basis.z;
    const spin = p.fly.pitch_rate;
    const lead = if (scheme == .mouse and !p.bot) aim else fwd.add(pose.basis.y.scale(spin * 0.17)).sub(pose.basis.x.scale(p.fly.yaw_rate * 0.16)).normalize();

    const reset = fresh;
    if (fresh) {
        chase_dir = fwd;
        cam_dir = fwd;
        cam_up = math.up.sub(fwd.scale(fwd.y));
        cam_up = if (cam_up.length() < 0.05) pose.basis.y else cam_up.normalize();
        heave = 0;
        felt_g = p.fly.g;
        felt_alpha = p.fly.alpha;
        fresh = false;
    }

    const strain = if (lost) 0 else std.math.clamp((p.fly.g - 1) / p.jet().flight.limit, -0.4, 1.2);

    heave += (strain - heave) * ease(3.2, dt);
    felt_g += (p.fly.g - felt_g) * ease(9, dt);
    felt_alpha += (p.fly.alpha - felt_alpha) * ease(9, dt);

    if (!lost) {
        const trail = 0.6 * math.clamp01(p.fly.speed / 90) * math.clamp01(p.fly.path.dot(fwd) * 2);

        chase_dir = swung(chase_dir, fwd.lerp(p.fly.path, trail).normalize(), ease(10, dt)).normalize();

        const before = cam_dir;

        cam_dir = swung(cam_dir, lead, ease(if (scheme == .mouse and !p.bot) 16 else 11, dt)).normalize();

        const axis = before.cross(cam_dir);
        const moved = std.math.asin(std.math.clamp(axis.length(), -1, 1));

        if (moved > 1e-6) cam_up = turn(cam_up, axis.normalize(), moved);

        // Keep some horizon for orientation, but let the player ride the
        // bank. Near vertical the transported camera follows the airframe.
        const flat = math.clamp01((1 - @abs(cam_dir.y)) * 4);
        const follow: f32 = if (scheme == .mouse and !p.bot) 0.32 else 0.59;
        const sky = math.up.sub(cam_dir.scale(cam_dir.y));
        const wing = pose.basis.y.sub(cam_dir.scale(pose.basis.y.dot(cam_dir)));
        const want = wing.scale(follow).add(sky.scale((1 - follow) * flat));
        if (want.length() > 0.08) {
            const roll = std.math.atan2(cam_dir.dot(cam_up.cross(want)), cam_up.dot(want));
            cam_up = turn(cam_up, cam_dir, roll * ease(6, dt));
        }
    }

    cam_up = cam_up.sub(cam_dir.scale(cam_up.dot(cam_dir))).normalize();

    const size = @max(6.8, shared.jetshapes.all[p.kind].reach() * 0.86);
    const far_want = size * (1.69 + 0.32 * math.clamp01(felt_alpha * 1.6)) + 5.9 + (if (lost) @as(f32, 34) else 0);
    const flight = p.jet().flight;
    const pace = (p.fly.speed - flight.cruise) / (flight.burn - flight.cruise);
    const lens_want = speed_lens * std.math.clamp(pace, -0.22, 1) + low_lens * low_rush + surge_lens * @max(0, surge) + 4 * @min(0, surge) + 3 * kick;

    cam_far = if (reset) far_want else std.math.lerp(cam_far, far_want, ease(3.5, dt));
    widen = if (reset) lens_want else std.math.lerp(widen, lens_want, ease(4, dt));

    var look = cam_dir;
    var up = cam_up;
    var back = chase_dir.lerp(cam_dir, if (scheme == .mouse and !p.bot) 0.4 else 0.25).normalize();

    if (glance[0] != 0 or glance[1] != 0) {
        look = turn(look, up, glance[0]);
        look = turn(look, look.cross(up).normalize(), glance[1]).normalize();
        back = look;
        up = up.sub(look.scale(up.dot(look))).normalize();
    }

    gone += ((if (lost) @as(f32, 1) else 0) - gone) * ease(1.9, dt);

    if (!lost) gone = 0;

    if (gone > 0.001) {
        const aside = cam_dir.cross(cam_up).normalize();

        back = back.lerp(chase_dir.scale(0.1).add(aside.scale(0.9)).sub(up.scale(0.3)), gone).normalize();
        look = look.lerp(back, gone).normalize();
        up = up.sub(look.scale(up.dot(look))).normalize();
    }

    if (watching and !lost and p.want != null) {
        const o = fight.fighters[p.want.?].fly;
        const to = o.prev.lerp(o.pos, g_alpha).sub(pose.pos).normalize();

        look = to;
        back = to;
        up = math.up.sub(to.scale(to.y));
        up = if (up.length() < 0.05) cam_up else up.normalize();
    }

    ground = if (shared.terrain.current == .airspace) @max(0, shared.terrain.height(pose.pos.x, pose.pos.z)) else 0;
    const calm = 1 - math.clamp01(@max(@abs(glance[0]), @abs(glance[1])) / 0.4);
    const chase = if (lost or watching) 0 else calm;
    // Give the moving ground some screen space on a level low pass.
    const skim = (1 - shared.terrain.smooth(90, 650, pose.pos.y - ground)) * (1 - math.clamp01(@abs(look.y) * 3));
    look = look.sub(up.scale(skim * chase * 0.14)).normalize();

    const right = look.cross(up).normalize();
    up = right.cross(look);
    var out = raw;

    const pullback = fall_back * @max(0, surge) + 1.8 * @min(0, surge) + 1.6 * kick;
    out.eye = pose.pos.sub(back.scale(cam_far + pullback * chase)).add(up.scale(size * (0.5 + skim * chase * 0.14)));

    if (gone < 0.001 and !watching and calm > 0) {
        const plain = out.eye;

        out.eye = out.eye.sub(pose.basis.y.scale(size * 0.22 * heave));

        const to = pose.pos.sub(out.eye);
        const depth = @max(1, to.dot(look));
        const tall = @tan((lens + widen) * std.math.pi / 360.0);
        const low = -to.dot(up) / depth - tall * 0.48;
        const side = to.dot(right) / depth;
        const wide = @abs(side) - tall * 0.62;

        if (low > 0) out.eye = out.eye.sub(up.scale(low * depth));
        if (wide > 0) out.eye = out.eye.add(right.scale(wide * depth * std.math.sign(side)));

        const room = tall * 0.82;
        const broad = room * @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight())));
        const first = spill(p.kind, pose, out.eye, look, right, up, broad, room);

        out.eye = out.eye.add(right.scale(slide(first[0], first[1]))).add(up.scale(slide(first[2], first[3])));

        const rest = spill(p.kind, pose, out.eye, look, right, up, broad, room);

        out.eye = out.eye.sub(look.scale(@max(0, @max(@max(rest[0], rest[1]) / broad, @max(rest[2], rest[3]) / room))));
        out.eye = plain.lerp(out.eye, calm);
    }

    const floor = if (shared.terrain.current == .airspace and out.eye.y - ground < 75) @max(0, shared.terrain.height(out.eye.x, out.eye.z)) else 0;
    out.eye.y = @max(floor + 3, out.eye.y);
    out.forward = look;
    out.right = right;
    out.up = right.cross(look);
    out.muzzle = pose.pos;
    out.shoulder_fov = lens + widen - render.base_fov;
    out.flight_camera = true;
    shown = out;
    shown_fov = lens + widen;

    return out;
}

fn slide(more: f32, less: f32) f32 {
    if (more > less) return @max(0, @min(more, (more - less) / 2));

    return -@max(0, @min(less, (less - more) / 2));
}

fn spill(kind: u8, pose: anytype, from: Vec3, look: Vec3, right: Vec3, upward: Vec3, broad: f32, room: f32) [4]f32 {
    const s = shared.jetshapes.all[kind];
    const mid = air.middleOf(kind);
    const points = [_][3]f32{
        .{ s.tip[0], s.tip[1], s.tip[2] },
        .{ -s.tip[0], s.tip[1], s.tip[2] },
        .{ 0, s.wing_y, s.nose },
        .{ 0, s.wing_y, s.tail },
        .{ 0, s.high, s.tail },
        .{ 0, s.low, 0 },
    };
    var out: [4]f32 = @splat(-1e9);

    for (points) |q| {
        const at = pose.pos.add(pose.basis.x.scale(q[0] * s.scale)).add(pose.basis.y.scale(q[1] * s.scale - mid)).add(pose.basis.z.scale(q[2] * s.scale)).sub(from);
        const depth = @max(1, at.dot(look));
        const x = at.dot(right);
        const y = at.dot(upward);

        out[0] = @max(out[0], x - broad * depth);
        out[1] = @max(out[1], -x - broad * depth);
        out[2] = @max(out[2], y - room * depth);
        out[3] = @max(out[3], -y - room * depth);
    }

    return out;
}

var last_at: Vec3 = .{};
pub var shown_alpha: f32 = 0;

pub fn frameAt(g: *const Game) void {
    shown_alpha = math.clamp01(g.accumulator / movement.dt);
}

pub fn planes() ?[2]f32 {
    return if (active) airsea.clip else null;
}

fn skyView(size: [2]f32) clouds.View {
    const tall = @tan(shown_fov * std.math.pi / 360);

    return .{ .eye = shown.eye, .forward = shown.forward, .right = shown.right, .up = shown.up, .wide = tall * size[0] / size[1], .tall = tall };
}

pub fn prepass(w: c_int, h: c_int) void {
    if (!active) return;

    airsea.prepass(skyView(.{ @floatFromInt(w), @floatFromInt(h) }), w, h);
}

fn projection() [16]f32 {
    var m = rlgl.rlGetMatrixModelview();

    m.m12 = 0;
    m.m13 = 0;
    m.m14 = 0;

    const p = rlgl.rlGetMatrixProjection();
    const a = [16]f32{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
    const b = [16]f32{ p.m0, p.m1, p.m2, p.m3, p.m4, p.m5, p.m6, p.m7, p.m8, p.m9, p.m10, p.m11, p.m12, p.m13, p.m14, p.m15 };
    var out: [16]f32 = undefined;

    for (0..4) |c| {
        for (0..4) |r| {
            var sum: f32 = 0;

            for (0..4) |k| sum += a[c * 4 + k] * b[k * 4 + r];

            out[c * 4 + r] = sum;
        }
    }

    return out;
}

pub fn shade(r: *gfx.Renderer) void {
    var near: [jetpaint.shade_count]jetpaint.Body = undefined;
    var n: usize = 0;

    for (&fight.fighters, 0..) |*p, i| {
        if (!p.active or !p.alive) continue;

        const d = if (i == jetfight.you) 0 else p.fly.pos.sub(shown.eye).length();

        if (d > 160) continue;

        const model = air.casterOf(p.kind) orelse continue;

        jetpaint.keep(&near, &n, .{ .who = i, .kind = p.kind, .basis = poseOf(p, 1).basis, .model = model, .far = d });
    }

    jetpaint.cast(r, near[0..n]);
}

pub fn scene(r: *gfx.Renderer, _: *const models_mod.Models, g: *const Game) void {
    if (r.phase != .main) return;

    const alpha = math.clamp01(g.accumulator / movement.dt);
    const from = shown.eye;
    const seen = @import("skygl.zig").viewportNow();
    const size = [2]f32{ @floatFromInt(seen[2]), @floatFromInt(seen[3]) };
    const project = projection();
    var spots: [jetfight.seats * 2 + debris_count][4]f32 = undefined;
    var hidden: usize = 0;

    r.setDetailMode(0);
    r.setSheen(0.75);
    r.ambientBoost(1.35);
    jetpaint.begin(r, from, 9, 0.15);

    for (&fight.fighters, 0..) |*p, i| {
        if (!p.active or !p.alive or i == jetfight.you) continue;

        const pose = shaken(i, poseOf(p, alpha), alpha);

        air.drawBody(r, i, p.kind, pose.pos, pose.basis, from);

        if (gfx.sphereVisible(pose.pos, 12)) {
            spots[hidden] = .{ pose.pos.x, pose.pos.y, pose.pos.z, air.specs[p.kind].radius * 1.15 };
            hidden += 1;
        }
    }

    for (fight.wrecks) |w| {
        if (!w.active or w.torn) continue;

        const at = w.prev.lerp(w.pos, alpha);

        air.drawBody(r, null, w.kind, at, basisOf(w.fwd, w.up), from);

        if (gfx.sphereVisible(at, 12)) {
            spots[hidden] = .{ at.x, at.y, at.z, 11 };
            hidden += 1;
        }
    }

    for (debris) |d| {
        const part = d.part orelse continue;

        if (!d.live or d.at.sub(from).length() > 5000 or !gfx.sphereVisible(d.at, 9)) continue;

        const at = d.prev.lerp(d.at, alpha);
        const b = basisOf(d.fwd, d.up);

        jetparts.draw(r, d.kind, part, at.sub(b.y.scale(air.middleOf(d.kind))), b, air.specs[d.kind].scale);
        spots[hidden] = .{ at.x, at.y, at.z, 10 };
        hidden += 1;
    }

    for (fight.missiles) |m| {
        if (!m.active) continue;

        const at = missileAt(m, alpha);

        if (at.distance(from) < 700 and gfx.sphereVisible(at, 4)) missileart.fly(r, .{ .shape = .air, .pos = at, .along = m.vel.normalize(), .turn = m.lived * 0.7, .scale = missile_scale, .burn = if (m.burning()) 1 else 0 }, from);
    }

    rlgl.rlDrawRenderBatchActive();
    airsea.paint(skyView(size), &project, size, clock);

    const v: fx.View = .{ .eye = from, .forward = shown.forward, .right = shown.right, .up = shown.up, .sun = r.sun_dir, .project = project, .size = size, .far = clouds.far, .light = airsea.smokeLight() };

    launchfx.night = r.environment.id.definition().night;
    clouds.bindCover();
    fx.veil(v, spots[0..hidden]);
    collect(alpha, from);

    const p = me();

    if (p.alive) {
        const pose = shaken(jetfight.you, poseOf(p, alpha), alpha);

        for ([_]c_int{ 3, 2, 1, 0 }) |slot| {
            rlgl.rlActiveTextureSlot(slot);
            rlgl.rlDisableTexture();
        }

        rlgl.rlEnableDepthTest();
        air.drawBody(r, jetfight.you, p.kind, pose.pos, pose.basis, from);
        rlgl.rlDrawRenderBatchActive();
        clouds.bindCover();
    }

    fx.draw(v);
    r.setSheen(0);
    r.ambientBoost(1);
    rlgl.rlActiveTextureSlot(0);
}

fn collect(alpha: f32, from: Vec3) void {
    fx.collect(from);
    boom.collect(from);

    const own = me();

    if (own.alive) {
        const rush = shared.terrain.smooth(95, 385, own.fly.speed) + 0.28 * @max(0, surge);
        jetrush.passing(from, own.fly.vel(), rush, ground, .{ .wide = 1350, .size = 32, .low = 150 });
    }

    for (&fight.fighters, 0..) |*p, i| {
        if (!p.active or !p.alive) continue;

        const pose = shaken(i, poseOf(p, alpha), alpha);
        const d = pose.pos.sub(from).length();

        if (!gfx.sphereVisible(pose.pos, 30)) continue;

        jetart.engines(pose, p.fly.engine, burn_look[i], clock, d);
        jetart.vapour(pose, p.fly.load, clock, d);

        if (i == jetfight.you and p.smoking()) jetart.hurt(pose, clock, p.aflame());

        if (p.order.gun and !p.jammed and p.gun_wait > 0.02 and d < 2500) fx.light(pose.pos.add(pose.basis.z.scale(shared.jetshapes.all[p.kind].front())).sub(pose.basis.y.scale(0.5)), 1.1, .{ 1, 0.8, 0.45 }, 0.7);
    }

    for (fight.bullets) |b| {
        if (!b.active) continue;

        const at = b.prev.lerp(b.pos, alpha);

        fx.streak(at, b.vel.scale(0.0065), 0.13, .{ 1, 0.84, 0.5 }, 0.95);
    }

    for (fight.missiles, 0..) |m, k| {
        if (!m.active or !m.burning() or m.lived - movement.dt * (1 - alpha) < ignition_delay) continue;

        smoketrail.headAt(k, missileNozzle(missileAt(m, alpha), m.vel.normalize()));
    }

    smoketrail.collect(from, smoketrail.trail_count);

    for (fight.missiles) |m| {
        if (!m.active or !m.burning()) continue;

        const age = m.lived - movement.dt * (1 - alpha);
        if (age < ignition_delay) continue;

        const axis = m.vel.normalize();
        const at = missileNozzle(missileAt(m, alpha), axis);
        const burning = age - ignition_delay;
        const power = math.clamp01(burning / 0.06);

        launchfx.motor(.jet, at, axis.neg(), missileart.diameter(.air, missile_scale), power * (0.25 + 0.75 * math.clamp01(m.fuel / 0.5)), burning, @floatFromInt(m.owner), from);
    }

    launchfx.show(from);

    for (fight.flares) |f| {
        if (!f.active) continue;

        const d = f.pos.sub(from).length();

        fx.light(f.pos, @max(1.1, d * 0.004), .{ 1, 0.9, 0.72 }, 1);
        fx.light(f.pos, @max(3.4, d * 0.011), .{ 1, 0.55, 0.25 }, 0.4);
    }
}

pub fn project2(p: Vec3, w: f32, h: f32) ?[3]f32 {
    const rel = p.sub(shown.eye);
    const z = rel.dot(shown.forward);

    if (z < 1) return null;

    const k = h * 0.5 / @tan(shown_fov * std.math.pi / 360) / z;

    return .{ w / 2 + rel.dot(shown.right) * k, h / 2 - rel.dot(shown.up) * k, z };
}

pub fn alphaPos(i: usize) Vec3 {
    const s = fight.fighters[i].fly;

    return s.prev.lerp(s.pos, shown_alpha);
}

pub fn env() void {
    const raw = std.c.getenv("DF_JETS") orelse return;
    var setup: jetfight.Setup = .{};
    var it = std.mem.splitScalar(u8, std.mem.sliceTo(raw, 0), ',');

    setup.kind = jetfight.fleet[(std.fmt.parseInt(u8, it.next() orelse "0", 10) catch 0) % jetfight.fleet.len];
    setup.per_side = std.math.clamp(std.fmt.parseInt(u8, it.next() orelse "4", 10) catch 4, 1, 8);
    setup.level = std.meta.stringToEnum(jetfight.Level, it.next() orelse "normal") orelse .normal;
    setup.seed = std.fmt.parseInt(u32, it.next() orelse "7", 10) catch 7;
    setup.goal = std.math.clamp(std.fmt.parseInt(u16, it.next() orelse "20", 10) catch 20, 1, 99);
    book(setup);
}

var snapped: u32 = 0;
var ticked: u32 = 0;
var logged: f32 = 0;

pub fn capture() void {
    if (!active) return;

    const raw = std.c.getenv("DF_JETREC") orelse return;
    const dir = std.mem.sliceTo(std.c.getenv("DF_RECDIR") orelse return, 0);
    var it = std.mem.splitScalar(u8, std.mem.sliceTo(raw, 0), ',');
    const begin_at = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;
    const every = std.fmt.parseFloat(f32, it.next() orelse "1") catch 1;
    const count = std.fmt.parseInt(u32, it.next() orelse "10", 10) catch 10;

    ticked += 1;

    if (trick != .none and @divFloor(clock, 0.25) != logged) {
        const s = me().fly;

        logged = @divFloor(clock, 0.25);
        std.debug.print("FLY t={d:.2} kmh={d:.0} y={d:.0} g={d:.1} aoa={d:.0} bank={d:.0} nose={d:.0} path={d:.0}\n", .{ clock, s.speed * 3.6, s.pos.y, s.g, s.alpha * std.math.deg_per_rad, s.bank() * std.math.deg_per_rad, std.math.asin(std.math.clamp(s.fwd.y, -1, 1)) * std.math.deg_per_rad, std.math.asin(std.math.clamp(s.path.y, -1, 1)) * std.math.deg_per_rad });
    }

    if (clock < begin_at + every * @as(f32, @floatFromInt(snapped))) return;

    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/j{d:0>4}.png", .{ dir, snapped }, 0) catch return;
    const p = me();

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(path.ptr);
    std.debug.print("JET {d} t={d:.1} kmh={d:.0} y={d:.0} g={d:.1} aoa={d:.0} load={d:.2} alive={} move={s} score={d}-{d} sprites={d} fps={d}\n", .{ snapped, clock, p.fly.speed * 3.6, p.fly.pos.y, p.fly.g, p.fly.alpha * std.math.deg_per_rad, p.fly.load, p.alive, @tagName(p.mind.move), fight.score[0], fight.score[1], fx.drawn(), rl.GetFPS() });
    snapped += 1;

    if (snapped >= count) std.c.exit(0);
}
