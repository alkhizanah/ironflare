const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const ui = @import("ui.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const etc = @import("etc.zig");
const assets = @import("assets.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const aimcam = @import("aimcam.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const jetarms = @import("jetarms.zig");
const vehicleart = @import("vehicleart.zig");
const haptics = @import("haptics.zig");
const touch = @import("touch.zig");
const fx = @import("guidedfx.zig");
const weaponrow = @import("weaponrow.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const guided = shared.guided;
const movement = shared.movement;
const vehicle = shared.vehicle;
const rules = shared.carguns;
const drums = @import("drums.zig");
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const you = game_mod.you;

const Mount = struct { y: f32, z: f32, x: f32 = 0 };

const mounts = [vehicle.count]Mount{
    .{ .y = 1.11, .z = 0.1 },
    .{ .y = 1.155, .z = -0.1 },
    .{ .y = 1.115, .z = -0.1 },
    .{ .y = 1.2, .z = 0 },
    .{ .y = 1.085, .z = 0.05 },
    .{ .y = 1.15, .z = 0.1 },
    .{ .y = 1.13, .z = 0.1 },
    .{ .y = 1.245, .z = -0.2 },
    .{ .y = 1.23, .z = -0.5 },
    .{ .y = 1.18, .z = 0.1 },
    .{ .y = 1.115, .z = -0.5 },
    .{ .y = 0.98, .z = -0.62 },
    .{ .y = 1, .z = -0.62 },
    .{ .y = 0.85, .z = -0.6 },
    .{ .y = 0.75, .z = -0.62 },
    .{ .y = 0.64, .z = -0.35 },
    .{ .y = 0.86, .z = -0.6 },
    .{ .y = 0.78, .z = -0.62 },
    .{ .y = 1.05, .z = -0.6 },
    .{ .y = 0.92, .z = -0.62 },
    .{ .y = 0.85, .z = -0.62 },
    .{ .y = 1.355, .z = -0.28 },
    .{ .y = 1.02, .z = 0.1 },
    .{ .y = 1.13, .z = -0.25 },
    .{ .y = 1.615, .z = -0.2 },
    .{ .y = 2.05, .z = -0.26, .x = -0.24 },
    .{ .y = 1.665, .z = -0.2 },
    .{ .y = 1.15, .z = -0.08 },
    .{ .y = 1.202, .z = -0.08 },
    .{ .y = 0.89, .z = -1.145 },
};

// Rear axle hardpoints, sampled on the body meshes at x = +/-0.711.
// The open-wheel frames carry the same shoes on a roll-cage crossmember.
const deck_height = [vehicle.count]f32{
    0.895, 0.95, 0.933, 0.935, 0.856, 0.872, 0.904, 1.045, 0.91, 0.975, 0.93,
    0,     0,    0,     0,     0,     0,     0,     0,     0,    0,     1.12,
    0.82,  0.92, 1.676, 2.27,  1.71,  0.938, 0.964, 0.98,
};

fn cage(kind: usize) bool {
    return kind >= 24 and kind <= 26;
}

const seat_lift: f32 = 0.055;
const head_at = vec(0, 0.215, 0);
const tube_x: f32 = rules.missile_span * 0.5;

// Reserve both rows even when a round leaves so firing cannot move the camera.
pub fn rackTop(kind: usize) f32 {
    return mounts[kind].y + seat_lift + head_at.y + rules.railHeight(2) + 0.106;
}
const near_reach: f32 = if (assets.mobile) 14 else 32;
const draw_reach: f32 = 220;
const parked_cone: f32 = 0.05;
const look_gap: f32 = 0.1;
const ray_gap: f32 = 0.05;
const amber = ui.rgba(255, 196, 90, 255);

const Part = enum { seat, yoke, head, arm, single, pair, round, foot, tubes, tube, drum, cartridge };
const Pose = struct { base: Vec3, body: Basis, deck: Vec3, lift: [2]f32, root: Vec3, head: Basis };

pub const Cue = struct { missile: bool = false, own: bool = false, at: Vec3 = .{} };

pub var cues: [16]Cue = @splat(.{});
pub var cue_count: u32 = 0;

pub var racks: [vehicle.count]rules.Rack = @splat(.{});
var banks: [vehicle.count][2]drums.Drum = @splat(@splat(.{}));
var looks: [std.enums.values(Part).len]?rl.Model = @splat(null);
var loaded = false;
var held_aim = false;
var sight_wait: f32 = 0;
var ray_wait: f32 = 0;
var ray_far: f32 = 400;
var seen: ?guided.Target = null;
var recent: f32 = 9;
var riding: ?usize = null;

pub fn load() void {
    if (loaded) return;

    loaded = true;

    for (std.enums.values(Part)) |p| {
        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "cars/launcher/{s}.glb", .{@tagName(p)}) catch continue);

        if (!assets.exists(path)) continue;

        const m = rl.LoadModel(path.ptr);

        if (m.meshCount == 0) continue;

        if (p == .head) etc.apply(m, path);

        mesh.dropCpu(m);
        looks[@backingInt(p)] = m;
    }

    const skin = (looks[@backingInt(Part.head)] orelse return).materials[1].maps[0].texture;

    if (assets.mobile) rl.SetTextureFilter(skin, rl.TEXTURE_FILTER_ANISOTROPIC_4X) else @import("mips.zig").surface(skin);

    for (looks) |m| if (m) |model| {
        for (1..@intCast(model.materialCount)) |k| model.materials[k].maps[0].texture = skin;
    };
}

pub fn unload() void {
    if (looks[@backingInt(Part.head)]) |m| {
        const t = m.materials[1].maps[0].texture;

        if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);
    }

    for (&looks) |*m| {
        if (m.*) |model| rl.UnloadModel(model);

        m.* = null;
    }

    loaded = false;
}

pub fn park(g: *const Game) void {
    banks = @splat(@splat(.{}));
    for (&racks, g.vehicles) |*r, v| r.* = rules.full(v.kind);

    held_aim = false;
    seen = null;
    recent = 9;
    riding = null;
}

pub fn armed(g: *const Game) ?usize {
    const i = driving.seat orelse return null;

    return if (arms.live() and !g.racing and driving.place == 0 and g.dead <= 0 and !arms.riding() and g.vehicles[i].alive()) i else null;
}

pub fn busy() bool {
    const i = riding orelse return false;

    return @import("battlescope.zig").active() or @import("battleaa.zig").tracking() or recent < 1.6 or racks[i].lock.held > 0.15;
}

pub fn ready(i: usize) bool {
    return arms.live() and i < racks.len and racks[i].ready();
}

pub fn aimFor(i: usize, dir: Vec3) void {
    if (i < racks.len) rules.aim(&racks[i], dir);
}

pub fn roomFor(count: u8) bool {
    var free: u8 = 0;
    for (&arms.shots) |*shot| {
        if (shot.m.active) continue;
        free += 1;
        if (free >= count) return true;
    }
    return false;
}

pub fn fireFor(g: *Game, i: usize, owner: u8, at: guided.Target, dir: Vec3) bool {
    if (!ready(i) or !g.vehicles[i].alive()) return false;

    const v = g.vehicles[i];
    const source: guided.Target = .{ .vehicle = @intCast(i) };
    if (!roomFor(rules.pair_count) or guided.same(source, at)) return false;
    const send_pair = owner == you and battle.online();
    if (send_pair and !@import("net.zig").roomForPair()) return false;

    const pose = poseOf(v, i, 1);
    const bike = v.twoWheeled();
    const center = arms.placed(pose.root, pose.head, vec(0, rules.railHeight(racks[i].rounds), 0));
    const heading = arms.targetPos(g, at) orelse pose.root.add(dir.scale(500));
    const way = if (at == .none) dir.normalize() else guided.lead(center, rules.make.top, heading, arms.targetVel(g, at)).sub(center).normalize();
    const long: f32 = 0.56;
    const speed = v.forward().scale(v.speed);

    if (!rules.fire(&racks[i])) return false;
    rules.aim(&racks[i], way);

    for ([_]f32{ -tube_x, tube_x }) |x| {
        const root = center.add(pose.head.x.scale(x));
        const m = guided.launchMade(.air, rules.make, root.add(way.scale(long + 0.5)), way.scale(48 + @max(0, speed.dot(way))), owner, at);
        const k = arms.launchAs(m, rules.paired_damage, source) orelse unreachable;
        release(k, root, speed, pose, i, x > 0, bike, false, owner == you);

        arms.shots[k].blast_scale = 0.5;
    }
    if (send_pair) @import("net.zig").groupPair();

    shove(&g.vehicles[i], way);
    cue(.{ .missile = true, .own = owner == you, .at = center });

    if (owner == you) {
        haptics.play(.rocket, 0.9);
        driving.jolt(0.5);
    }

    return true;
}

// Keep server-validated projectile spacing and aim separate from the
// visual feed. Only an accepted launch empties a physical drum socket.
fn release(k: usize, original: Vec3, motion: Vec3, pose: Pose, i: usize, right: bool, bike: bool, shell: bool, own: bool) void {
    const shot = &arms.shots[k];
    shot.size = if (shell) 0.45 else 0.55;
    shot.rocket = shell;
    const axis = pose.head.z;
    var root = original;
    shot.right_rail = right;
    if (!bike) {
        const drum = &banks[i][@intFromBool(right)];
        shot.socket = drum.offset(right, shell);
        root = arms.placed(pivot(pose, right), pose.head, shot.socket);
        drum.launch(shell);
        shot.drum = true;
    }
    const front = root.add(axis.scale(if (bike) 0.66 else drums.nose));
    const rear = root.sub(axis.scale(if (bike) 0.596 else drums.tail));
    arms.loose(k, if (shell) .shell else if (bike) .bike else .car, front, rear, axis, motion, own);
}

// Resolve against the same interpolated suspension and turret as draw().
// At speed even one tick of extrapolation can skip the entire launch rail.
pub fn liveRail(g: *const Game, i: usize, alpha: f32, right: bool, shell: bool, socket: Vec3) ?struct { tail: Vec3, dir: Vec3 } {
    if (i >= g.vehicles.len) return null;
    const v = g.vehicles[i];
    if (!v.alive()) return null;
    const p = poseOf(v, i, alpha);
    const bike = v.twoWheeled();
    const local = if (!bike) socket else if (shell) vec(0, 0.01, 0) else vec(if (right) tube_x else -tube_x, rules.railHeight(1), 0);
    const at = arms.placed(if (bike) p.root else pivot(p, right), p.head, local);
    return .{ .tail = at.sub(p.head.z.scale(if (bike) 0.596 else drums.tail)), .dir = p.head.z };
}

pub fn releaseAir(g: *const Game, i: usize, k: usize, n: u8, bank: u8) void {
    const v = g.vehicles[i];
    const p = poseOf(v, i, 1);
    const root = arms.placed(p.root, p.head, vec(if (n == 0) -tube_x else tube_x, rules.railHeight(bank), 0));
    release(k, root, v.forward().scale(v.speed), p, i, n != 0, v.twoWheeled(), false, true);
}

// The relay carries the physics spawn, not the render pose. Recover the
// sender's rail instead of spawning an already airborne model on spectators.
pub fn remoteRelease(g: *const Game, i: usize, k: usize, ordinal: u8) void {
    if (i >= g.vehicles.len or !g.vehicles[i].alive()) return;
    const v = g.vehicles[i];
    const m = arms.shots[k].m;
    const way = m.vel.normalize();
    const motion = v.forward().scale(v.speed);
    const rack = &racks[i];
    const shell = ordinal == 0 and m.target == .none and m.vel.length() >= rules.shell_speed - 1 and m.vel.sub(motion).length() >= 75;
    if (shell) {
        _ = rules.shoot(rack);
    } else if (rack.ready()) {
        // Both missiles belong to one charge, including staggered AA volleys.
        _ = rules.fire(rack);
    }
    rules.aim(rack, way);
    const p = poseOf(v, i, 1);
    const axis = if (ordinal != 0) p.head.z else way;
    const clearance: f32 = if (shell) (if (v.twoWheeled()) 1 else 1.1) else if (ordinal != 0) 1.1 else 1.06;
    const origin = m.pos.sub(axis.scale(clearance));
    const right = if (ordinal > 0) ordinal == 2 else if (shell and !v.twoWheeled()) origin.sub(p.deck).dot(p.body.x) > 0 else origin.sub(p.root).dot(p.head.x) > 0;
    var visual = p;
    if (v.twoWheeled()) visual.head.z = axis;
    release(k, origin, motion, visual, i, right, v.twoWheeled(), shell, false);
}

pub fn airMuzzle(g: *const Game, i: usize, n: u8, rounds: u8) Vec3 {
    const v = g.vehicles[i];
    const pose = poseOf(v, i, 1);
    const tube: f32 = if (n == 0) -tube_x else tube_x;
    return arms.placed(pose.root, pose.head, vec(tube, rules.railHeight(rounds), 1.1));
}

pub fn primed(i: usize) bool {
    return arms.live() and i < racks.len and racks[i].loaded();
}

fn pivot(p: Pose, right: bool) Vec3 {
    return arms.placed(p.deck, p.body, vec(drums.spread * drums.sign(right), p.lift[@intFromBool(right)], 0));
}

fn barrel(p: Pose, i: usize, bike: bool, right: bool) Vec3 {
    if (bike) return arms.placed(p.root, p.head, vec(0, 0.01, 0));
    return arms.placed(pivot(p, right), p.head, banks[i][@intFromBool(right)].offset(right, true));
}
pub fn bazookaBore(v: vehicle.Vehicle, i: usize) Vec3 {
    return barrel(poseOf(v, i, 1), i, v.twoWheeled(), racks[i].right_barrel);
}

pub fn rocketFor(g: *Game, i: usize, owner: u8, dir: Vec3) bool {
    if (!primed(i) or !g.vehicles[i].alive()) return false;

    const v = g.vehicles[i];
    const pose = poseOf(v, i, 1);
    const root = barrel(pose, i, v.twoWheeled(), racks[i].right_barrel);
    const way = dir.normalize();
    const mouth = root.add(way.scale(if (v.twoWheeled()) 1 else 1.1));
    const speed = v.forward().scale(v.speed);
    const pace = rules.shell_speed + @max(0, speed.dot(way));
    const m = guided.launchMade(.air, rules.shell, mouth, way.scale(pace), owner, .none);
    const k = arms.launchAs(m, rules.shell_damage, .{ .vehicle = @intCast(i) }) orelse return false;
    const own = owner == you;

    _ = rules.shoot(&racks[i]);
    rules.aim(&racks[i], way);
    release(k, root, speed, pose, i, !racks[i].right_barrel, v.twoWheeled(), true, own);
    shove(&g.vehicles[i], way);
    cue(.{ .missile = true, .own = own, .at = root });

    if (own) {
        haptics.play(.rocket, 0.8);
        driving.jolt(0.45);
    }

    return true;
}

pub fn sprayFor(g: *Game, i: usize, owner: u8, dir: Vec3) void {
    if (!arms.live() or i >= racks.len or !g.vehicles[i].alive() or !rules.spray(&racks[i])) return;

    const v = g.vehicles[i];
    const pose = poseOf(v, i, 1);
    const from = arms.placed(pose.root, pose.head, if (v.twoWheeled()) vec(-0.075, 0.018, 0.47) else vec(0, -0.004, 0.63));
    const loose = vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(rules.gun_spread);

    rules.aim(&racks[i], dir);
    fx.puff(.{ .at = from.add(dir.scale(0.12)), .vel = v.forward().scale(v.speed).add(dir.scale(6)), .life = 0.05, .from = 0.22, .to = 0.42, .tint = .{ 1, 0.88, 0.6 }, .late = .{ 1, 0.62, 0.28 }, .shade = 0, .cell = .glow });
    round(g, i, owner, from, dir.add(loose).normalize());
    cue(.{ .own = owner == you, .at = from });

    if (owner == you) haptics.play(.aircraft_gun, 0.5);
}

fn cue(c: Cue) void {
    cues[cue_count % cues.len] = c;
    cue_count +%= 1;
}

// Resolve parallax at the selected muzzle, never against the chassis up
// vector. On a bank that vector can point sideways by tens of degrees.
pub fn converged(origin: Vec3, at: Vec3, look: Vec3) Vec3 {
    const to = at.sub(origin);
    return if (to.dot(look) > 0.2) to.normalize() else look;
}

fn shove(v: *vehicle.Vehicle, way: Vec3) void {
    v.speed -= way.dot(v.forward()) * 0.6;
    v.rush.front_v -= 0.16;
    v.rush.rear_v -= 0.24;
}

fn round(g: *Game, i: usize, owner: u8, from: Vec3, dir: Vec3) void {
    @import("battle.zig").fired(owner);

    const was = arms.by;
    var t = rules.gun_reach;
    var wall: ?shared.geom.Hit = null;

    arms.by = owner;
    defer arms.by = was;

    if (arms.hits(from, dir, t)) |h| {
        t = h.t;
        wall = h;
    }

    var body: ?usize = null;

    for (g.bots.items, 0..) |b, k| {
        if (!b.alive() or b.riding or k == owner or b.body.pos.sub(from).dot(dir) > t + 2) continue;

        t = shared.geom.raySphere(from, dir, t, b.body.pos.add(.{ .y = 1 }), 0.8) orelse continue;
        body = k;
    }

    var me = false;

    if (owner != you and g.dead <= 0 and !arms.riding() and !air.flying() and !driving.driving()) if (shared.geom.raySphere(from, dir, t, g.player.center(), 0.8)) |d| {
        t = d;
        me = true;
    };

    const car = driving.rayVehicles(g, from, dir, t, i);

    if (car) |h| t = h.t;

    const jet = air.hitCraft(from, dir, t, null);

    if (jet) |h| t = h.t;

    const big = arms.ray(from, dir, t);

    if (big) |h| t = h.t;

    const end = from.add(dir.scale(t));

    const low = owner == you and driving.camera == .hood;
    const start = if (low) driving.eyeNow().add(dir.scale(3)).add(g.vehicles[i].right().scale(0.9)).add(.{ .y = -0.55 }) else from;

    g.tracers.spawn(.{ .from = start, .to = end, .life = 0.07 });
    if (owner == you) @import("battleonline.zig").trace(from, end);

    if (big) |h| arms.shot(g, h, rules.kindOf(g.vehicles[i].kind).gun, from) else if (jet) |h| {
        arms.hitJet(g, @intCast(h.index), rules.kindOf(g.vehicles[i].kind).gun);

        if (owner == you) g.hit_marker = 0.12;
    } else if (car) |h| {
        driving.damage(g, h.index, rules.kindOf(g.vehicles[i].kind).gun, end);

        if (owner == you) g.hit_marker = 0.12;
    } else if (me) {
        g.hit_by = owner;
        g.hurt(rules.kindOf(g.vehicles[i].kind).gun, from);

        return;
    } else if (body) |k| {
        if (owner == you) g.damageBot(k, rules.kindOf(g.vehicles[i].kind).gun, end, false) else g.botHurtBot(k, rules.kindOf(g.vehicles[i].kind).gun, owner);

        return;
    } else {
        const h = wall orelse return;

        g.impacts.spawn(.{ .pos = end, .life = 1.6, .seed = g.rand(), .normal = h.normal });
        fx.puff(.{ .at = end, .vel = h.normal.scale(3 + 2 * g.rand()), .drag = 3, .lift = -1, .life = 0.5 + 0.3 * g.rand(), .from = 0.14, .to = 0.7, .tint = .{ 0.55, 0.5, 0.43 }, .late = .{ 0.6, 0.56, 0.5 }, .alpha = 0.6, .shade = 0.5, .cell = .puff_b, .turn = g.rand() * 6 });

        return;
    }

    fx.spark(end, .{});
}

fn poseOf(raw: vehicle.Vehicle, i: usize, alpha: f32) Pose {
    const m = mounts[raw.kind];
    const r = racks[i];
    const shell = vehicleart.shellPose(raw, alpha);
    const bike = raw.twoWheeled();
    const base = arms.placed(shell.pos, shell.basis, vec(m.x, m.y + (if (bike) @as(f32, 0) else seat_lift), m.z));
    const ring = arms.turned(shell.basis, if (bike) std.math.clamp(r.turn, -0.12, 0.12) else r.turn);
    const head = arms.tipped(ring, r.lift);
    const root = if (bike) base else arms.placed(base, ring, head_at);

    const deck = arms.placed(shell.pos, shell.basis, vec(0, deck_height[raw.kind], if (cage(raw.kind)) -0.255 else -1.364));
    // The pivots stay on their own fenders when aiming across the car.
    // Extend the posts as the drum tails swing down or in over the canopy.
    const side = ring.z.dot(shell.basis.x);
    const pitch = head.z.dot(shell.basis.y);
    const cross = @abs(side);
    const rise = @max(0, mounts[raw.kind].y - deck_height[raw.kind] + 0.04);
    const height = 0.267 + rise * shared.terrain.smooth(0.07, 0.65, cross) + 0.38 * @abs(pitch);
    var lift = [2]f32{ height, height };
    // At broadside the inboard tube fires over its opposite number. Allow
    // for the outermost socket, casing, and the downward limit of the sight.
    const gap = @max(0, 0.55 - 2 * drums.spread * pitch);
    lift[@intFromBool(side < 0)] += gap * shared.terrain.smooth(0.795, 0.936, cross);
    return .{ .base = base, .body = shell.basis, .deck = deck, .lift = lift, .root = root.sub(head.z.scale(0.07 * r.punch * r.punch)), .head = head };
}

pub fn clock(i: usize, k: rules.Kind, dt: f32) void {
    const rack = &racks[i];
    const prior = rack.rounds;
    rules.clock(rack, k, dt);
    for (&banks[i]) |*drum| drum.tick(dt, rack.rounds > prior);
}

pub fn update(g: *Game, dt: f32, c: Controls) void {
    recent += dt;

    const mine = armed(g);

    if (mine != riding) {
        riding = mine;
        held_aim = c.aim;
        seen = null;
        ray_wait = 0;
        sight_wait = 0;
        recent = 9;

        for (&racks) |*r| r.lock = .{};
    }

    if (mine) |i| drive(g, i, dt, c);

    held_aim = c.aim;

    for (&racks, g.vehicles, 0..) |*r, v, i| {
        if (!v.alive()) {
            banks[i] = @splat(.{});
            r.* = rules.full(v.kind);

            continue;
        }

        const k = rules.kindOf(v.kind);

        clock(i, k, dt);

        if (r.aimed <= 0 and @abs(r.turn) < 0.002 and @abs(r.lift) < 0.002) continue;

        const b = vehicleart.bodyBasis(v);

        rules.swing(r, k, vec(r.want.dot(b.x), r.want.dot(b.y), r.want.dot(b.z)), dt);
    }
}

fn drive(g: *Game, i: usize, dt: f32, c: Controls) void {
    g.pitch = aimcam.aimed(g.pitch);

    const r = &racks[i];
    const eye = driving.last_eye;
    const look = math.lookDir(g.yaw, g.pitch);
    const v = g.vehicles[i];
    const pose = poseOf(v, i, 1);
    const root = pose.root;

    ray_wait -= dt;

    const trigger = (c.fire_down and r.loaded()) or (c.aim and !held_aim) or (c.turret and r.canSpray());
    if (ray_wait <= 0 or trigger) {
        ray_wait = ray_gap;
        ray_far = aimedAt(g, i, eye, look);
    }

    sight_wait -= dt;

    if (sight_wait <= 0) {
        sight_wait = look_gap;
        seen = sight(g, i, eye, look, root);
    }

    guided.lockStep(&r.lock, seen, rules.lock_time, dt);

    const target = eye.add(look.scale(ray_far));
    const way = converged(root, target, look);

    rules.aim(r, way);

    if (battle.holding()) return;

    if (c.fire_down) {
        recent = 0;

        if (r.loaded()) {
            const bore = barrel(pose, i, v.twoWheeled(), r.right_barrel);
            const shot = converged(bore, target, look);
            if (!rocketFor(g, i, you, shot)) weaponrow.say("Bazooka jammed, fire again", .{});
            if (std.c.getenv("DF_RAILTRACE") != null) std.debug.print("BAZOOKA {d:.3} speed {d:.2} bank {d:.2} target {d:.2} error {d:.5}m\n", .{ g.time, v.speed, v.bank(), ray_far, shot.cross(target.sub(bore)).length() });
        }
    }

    if (c.turret) {
        recent = 0;

        if (r.hot) weaponrow.say("Machine gun too hot, let it cool", .{}) else {
            const bore = arms.placed(root, pose.head, if (v.twoWheeled()) vec(-0.075, 0.018, 0.47) else vec(0, -0.004, 0.63));
            sprayFor(g, i, you, converged(bore, target, look));
        }
    }

    if (!c.aim or held_aim) return;

    recent = 0;

    const wait = r.missileWait(rules.kindOf(g.vehicles[i].kind));
    if (wait > 0) return weaponrow.reloading(wait);

    const center = arms.placed(root, pose.head, vec(0, rules.railHeight(r.rounds), 0));
    const sent = fireFor(g, i, you, if (r.lock.full) r.lock.target else .none, converged(center, target, look));
    if (sent and std.c.getenv("DF_RAILTRACE") != null) std.debug.print("SALVO {d:.3} remaining {d} target {d:.1}\n", .{ g.time, r.rounds, ray_far });
}

fn aimedAt(g: *Game, i: usize, eye: Vec3, look: Vec3) f32 {
    var t = rules.reach;

    if (arms.hits(eye, look, t)) |h| t = h.t;

    if (driving.rayVehicles(g, eye, look, t, i)) |h| t = h.t;

    if (arms.ray(eye, look, t)) |h| t = h.t;

    if (air.hitCraft(eye, look, t, null)) |h| t = h.t;

    return t;
}

fn sight(g: *const Game, i: usize, eye: Vec3, look: Vec3, from: Vec3) ?guided.Target {
    var best: ?guided.Target = null;
    var least: f32 = 1e9;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);

        if (guided.same(t, .{ .vehicle = @intCast(i) })) continue;
        if (battle.active() and t == .jet and !air.crafts[t.jet].grounded) continue;

        if (captains.pilotOf(t)) |who| if (battle.mates(you, who)) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const parked = switch (t) {
            .vehicle => |n| n < g.vehicles.len and !g.vehicles[n].occupied,
            .jet => |n| air.crafts[n].grounded and captains.pilotOf(t) == null,
            else => false,
        };
        const wide = rules.sees(eye, look, p, rules.reach) orelse continue;

        if (parked and wide > parked_cone) continue;

        const off = wide + (if (parked) @as(f32, 0.1) else 0) - (if (guided.same(t, racks[i].lock.target)) @as(f32, 0.04) else 0);

        if (off >= least) continue;

        least = off;
        best = t;
    }

    for (g.bots.items, 0..) |b, k| {
        if (!b.alive() or b.riding or battle.mates(you, k)) continue;

        const off = (rules.sees(eye, look, b.chest(), rules.lock_foot) orelse continue) + 0.03;

        if (off >= least) continue;

        least = off;
        best = .{ .soldier = @intCast(k) };
    }

    const t = best orelse return null;

    return if (arms.sees(from, arms.targetPos(g, t) orelse return null)) t else null;
}

fn show(r: *gfx.Renderer, p: Part, at: Vec3, b: Basis) void {
    if (looks[@backingInt(p)]) |m| r.drawModelLit(m, mesh.transform(at, b, 1));
}

// The same projectile is used on the rack and during ejection. Keep the
// combined drum mesh for the steady state, including distant vehicles.
pub fn departing(r: *gfx.Renderer, tail: Vec3, dir: Vec3, wide: bool) bool {
    const part: Part = if (wide) .cartridge else .round;
    if (looks[@backingInt(part)] == null) return false;
    const center = tail.add(dir.scale(if (wide) drums.tail else 0.596));
    // The rack GLB points along local +Z. Basis.facing uses -Z as forward.
    show(r, part, center, Basis.facing(dir.neg()));
    return true;
}

pub fn draw(r: *gfx.Renderer, raw: vehicle.Vehicle, i: usize, alpha: f32, dist: f32) void {
    if (!loaded or !arms.live() or raw.racing or !raw.alive() or dist > draw_reach) return;

    const p = poseOf(raw, i, alpha);
    const far = r.phase == .shadow or dist > near_reach;

    r.setSurface(.{ .roughness = 0.46, .metallic = 0.3 });
    defer r.setSurface(.{ .roughness = 0.5 });

    if (raw.twoWheeled()) {
        if (far) return show(r, .tube, p.root, p.head);

        show(r, .arm, p.base, p.body);
        show(r, .single, p.root, p.head);

        if (racks[i].rounds > 0) show(r, .pair, arms.placed(p.root, p.head, vec(0, rules.railHeight(1), 0)), p.head);

        return;
    }

    if (cage(raw.kind)) show(r, .yoke, p.deck, p.body);
    if (!far) show(r, .seat, p.deck, p.body);
    for (banks[i], 0..) |drum, side| {
        const right = side != 0;
        const at = pivot(p, right);
        if (p.lift[side] > 0.30) {
            var post = p.body;
            post.y = post.y.scale(p.lift[side] - 0.21);
            show(r, .foot, at.sub(p.body.y.scale(p.lift[side])), post);
        }
        const angle = drums.sign(right) * (if (far) drums.cant else drum.angle());
        const c = @cos(angle);
        const s = @sin(angle);
        const basis = Basis{
            .x = p.head.x.scale(c).add(p.head.y.scale(s)),
            .y = p.head.y.scale(c).sub(p.head.x.scale(s)),
            .z = p.head.z,
        };
        if (far or drum.idle()) {
            show(r, if (far) .tubes else .drum, at, basis);
            continue;
        }
        show(r, .head, at, basis);
        for (0..4) |slot| {
            const feed = drum.loaded(@intCast(slot), racks[i].reload);
            if (feed == 0) continue;
            const local = drums.socket(right, @as(f32, @floatFromInt(slot)) * (std.math.pi / 2.0));
            const seated = arms.placed(at, basis, local);
            show(r, .cartridge, seated.sub(p.head.z.scale(0.19 * (1 - feed))), basis);
        }
    }
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    const i = armed(g) orelse return;
    const r = racks[i];
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const mid = aimcam.place(cam, g.yaw, aimcam.aimed(g.pitch));
    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look = Vec3{ .x = cam.target.x - eye.x, .y = cam.target.y - eye.y, .z = cam.target.z - eye.z };

    // Leave the projectile and its target visible through the centre.
    const gap = @max(5, 7 * u);
    const outer = gap + @max(4, 6 * u);
    const ink_width = @max(1, 1.45 * u);
    for ([_]rl.Vector2{ .{ .x = -1, .y = 0 }, .{ .x = 1, .y = 0 }, .{ .x = 0, .y = -1 }, .{ .x = 0, .y = 1 } }) |axis| {
        const a = rl.Vector2{ .x = mid.x + gap * axis.x, .y = mid.y + gap * axis.y };
        const b = rl.Vector2{ .x = mid.x + outer * axis.x, .y = mid.y + outer * axis.y };
        rl.DrawLineEx(a, b, ink_width + 1.5, ui.fade(rl.BLACK, 0.42));
        rl.DrawLineEx(a, b, ink_width, ui.fade(ui.white, 0.91));
    }

    if (!@import("battleaa.zig").tracking() and r.lock.target != .none) if (arms.targetPos(g, r.lock.target)) |p| if (p.sub(eye).dot(look) > 0) {
        const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
        const box = (44 - 18 * math.clamp01(r.lock.held / rules.lock_time)) * u;
        const ink = if (r.lock.full) ui.red else amber;
        var buf: [32]u8 = undefined;
        const far = std.fmt.bufPrintSentinel(&buf, "{d} m", .{@as(u32, @intFromFloat(p.distance(eye)))}, 0) catch return;

        jetarms.corners(at, box, 2.5 * u, ink);
        ui.text(font, far, at.x + box + 8 * u, at.y - 8 * u, 15 * u, ink);

        if (r.lock.full) ui.text(font, "LOCK", at.x - ui.width(font, "LOCK", 16 * u) / 2, at.y + box + 4 * u, 16 * u, ink);
    };

    const middle = g.vehicles[i].center();

    if (arms.threatTo(.{ .vehicle = @intCast(i) }, middle)) |danger| jetarms.warn(font, cam, middle, danger, w, h, u);
}

test "twin drums: both broadside launch paths clear the opposite housing" {
    const saved = racks[0];
    defer racks[0] = saved;
    const car = vehicle.spawn(27, vec(0, 0, 0), 0);
    for ([_]bool{ false, true }) |right| {
        for ([_]f32{ -0.09, 0, 0.21, 0.55 }) |pitch| {
            racks[0] = rules.full(car.kind);
            racks[0].turn = drums.sign(right) * (std.math.pi / 2.0);
            racks[0].lift = pitch;
            const p = poseOf(car, 0, 1);
            const along = pivot(p, right).sub(pivot(p, !right));
            // 0.254 housing + 0.149 socket orbit + 0.092 rocket.
            try std.testing.expect(along.cross(p.head.z).length() > 0.495);
        }
    }
}
