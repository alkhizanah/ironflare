const std = @import("std");
const aimcam = @import("aimcam.zig");
const shared = @import("shared");
const rl = @import("raylib");
const game_mod = @import("game.zig");
const landfx = @import("landfx.zig");
const carwindows = @import("carwindows.zig");
const vehicleart = @import("vehicleart.zig");
const buggy = @import("buggy.zig");
const render = @import("render.zig");
const ride = @import("ride.zig");
const brawl = @import("brawl.zig");
const nitro = @import("nitro.zig");
const assets = @import("assets.zig");
const mesh = @import("mesh.zig");
const haptics = @import("haptics.zig");
const speedfeel = @import("speedfeel.zig");
const gfx = @import("gfx.zig");
const speedfx = @import("speedfx.zig");
const arms = @import("arms.zig");
const boom = @import("boom.zig");
const battle = @import("battle.zig");
const crews = @import("crews.zig");
const propnear = @import("propnear.zig");

const vehicle = shared.vehicle;
const movement = shared.movement;
const settings = @import("settings.zig");
const math = shared.math;
const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub var seat: ?usize = null;
pub var place: u8 = 0;
pub var camera: Camera = .chase;
pub var honking: [vehicle.count]bool = @splat(false);
pub var horn_pulse: f32 = 0;

pub const Camera = enum { chase, hood };
pub const max_seats = 4;

var steer_smooth: f32 = 0;
var pilot: shared.steering.Pilot = .{};
var steer_device: shared.steering.Device = if (assets.mobile) .touch else .keys;
pub var autodrive = false;
pub var start_place: u8 = 0;
pub var stress_cars = false;
pub var skip_bikes = false;
pub var vtest = false;
pub var vpace: f32 = 1;
pub var vcircle: f32 = 0;
var vclock: f32 = 0;
var vlast_yaw: f32 = 0;
var vprint: f32 = 0;
pub var autoboost = false;
pub var blast_test: ?usize = null;
var blast_clock: f32 = 0;

var cam_pos: Vec3 = .{};
var cam_focus: Vec3 = .{};
var cam_dir: Vec3 = .{};
var cam_ready = false;
var cam_reach: f32 = 8;
var cam_want: f32 = 8;
var last_yaw: f32 = 0;
var last_pitch: f32 = 0;
var last_heading: f32 = 0;
var look_idle: f32 = 0;
var run_cd: [vehicle.count]f32 = @splat(0);

pub const Hit = struct {
    index: usize,
    t: f32,
};

pub fn drawn(v: vehicle.Vehicle, alpha: f32) vehicle.Vehicle {
    return v.eased(alpha);
}

pub fn eyeNow() Vec3 {
    return cam_pos;
}

pub fn jolt(strength: f32) void {
    cam_shake = @max(cam_shake, strength);
}

pub fn driving() bool {
    return seat != null or arms.riding();
}

pub fn driver() bool {
    return (seat != null and place == 0) or arms.riding();
}

pub fn passenger() bool {
    return seat != null and place > 0;
}

pub fn drives(i: usize) bool {
    return seat == i and place == 0;
}

pub fn seats(v: vehicle.Vehicle) u8 {
    return if (v.spec().length >= 4.6) max_seats else 2;
}

fn seatLocal(v: vehicle.Vehicle, slot: u8) Vec3 {
    if (v.twoWheeled()) return bikeSeat(v, slot);

    if (buggy.is(v.kind)) return buggy.seat(v.kind, slot);

    const s = v.spec();
    const x: f32 = if (slot % 2 == 0) s.seat_x else -s.seat_x;
    const back: f32 = if (slot >= 2) 0.95 else 0;

    return .{ .x = x, .y = s.seat, .z = s.seatZ() - back };
}

fn bikeSeat(v: vehicle.Vehicle, slot: u8) Vec3 {
    const fit = vehicleart.heroes[v.kind].fit;

    return if (slot == 0) fit.saddle else fit.pillion;
}

pub fn riderDrop(v: vehicle.Vehicle) f32 {
    return if (v.twoWheeled() or buggy.is(v.kind)) 0 else 0.82;
}

pub fn riderPoint(v: vehicle.Vehicle, alpha: f32, slot: u8, basis: Basis) Vec3 {
    const pos = v.prev.lerp(v.pos, alpha);
    if (v.twoWheeled()) return pos.add(vehicleart.bikeLift(v, pos));
    if (buggy.is(v.kind)) return vehicleart.shellBase(v, pos, basis);

    var local = seatLocal(v, slot);
    if (v.racing) {
        // Leave room ahead of the hips for the torso and elbows inside the opening.
        if (carwindows.centerZ(v.kind, slot)) |window_z| local.z = window_z - 0.10;
    }

    // Fit the rendered rider to the cab without moving the gameplay seat.
    local.z += vehicleart.heroes[v.kind].rider_forward;
    return pos.add(basis.x.scale(local.x)).add(basis.y.scale(local.y)).add(basis.z.scale(local.z));
}

pub fn riderPose(g: *const Game, i: usize, slot: u8) ?ride.Targets {
    const v = g.vehicles[i];

    if (buggy.is(v.kind)) return buggy.rider(v, slot);
    if (!v.twoWheeled()) return null;

    const hero = vehicleart.heroes[v.kind];
    const fit = hero.fit;
    const turn = vehicleart.barTurn(v);
    const seat_at = bikeSeat(v, slot);

    if (slot != 0) {
        const held = taken(g, i, 0);
        const waist = Vec3{ .x = 0.15, .y = fit.saddle.y + 0.27, .z = fit.saddle.z + 0.18 * @sin(fit.lean) - 0.02 };
        const lap = Vec3{ .x = 0.13, .y = seat_at.y + 0.19, .z = seat_at.z + 0.24 };
        const grip = if (held) waist else lap;

        return .{
            .seat = seat_at,
            .hands = .{ grip, mirrored(grip) },
            .feet = .{ ankle(fit.pillion_peg), ankle(mirrored(fit.pillion_peg)) },
            .toes = .{ 0.12, 0.12 },
            .knees = .{ fit.knee, fit.knee },
            .lean = if (held) 0.32 else 0.18,
            .hold = .waist,
            .act = .{ .hips = .{ .y = -0.07 * ride.crouched(v.rush) } },
        };
    }

    var pose: ride.Targets = .{
        .seat = seat_at,
        .hands = .{ vehicleart.turnedGrip(hero, fit.left, turn), vehicleart.turnedGrip(hero, fit.right orelse mirrored(fit.left), turn) },
        .feet = .{ ankle(fit.peg), ankle(mirrored(fit.peg)) },
        .toes = if (fit.peg.z < -0.2) .{ 0.35, 0.35 } else .{ 0, 0 },
        .knees = .{ fit.knee, fit.knee },
        .lean = fit.lean,
        .hold = .bars,
    };
    const down = std.math.clamp((1.6 - @abs(v.speed)) / 1.2, 0, 1);

    if (down > 0) {
        const level = Basis.yawed(v.yaw);
        const flat = vehicleart.rotateBasis(level, level.z, v.roll);
        const body = vehicleart.bodyBasis(v);
        const spot = flat.x.scale(0.42).add(flat.z.scale(fit.saddle.z + 0.28)).add(.{ .y = 0.095 });
        const ground = Vec3{ .x = spot.dot(body.x), .y = spot.dot(body.y), .z = spot.dot(body.z) };

        pose.feet[0] = pose.feet[0].lerp(ground, down);
        pose.toes[0] *= 1 - down;
        pose.knees[0] = fit.knee + (0.9 - fit.knee) * down;
    }

    var posed = if (g.racing) brawl.posed(i, pose) else pose;

    ride.follow(&posed, v);

    return posed;
}

fn mirrored(p: Vec3) Vec3 {
    return .{ .x = -p.x, .y = p.y, .z = p.z };
}

fn ankle(peg: Vec3) Vec3 {
    return peg.add(.{ .y = 0.09, .z = -0.045 });
}

pub fn seatPoint(v: vehicle.Vehicle, alpha: f32, slot: u8) Vec3 {
    const basis = vehicleart.bodyBasis(v);
    const local = seatLocal(v, slot);
    const base = v.prev.lerp(v.pos, alpha);
    const pos = base.add(vehicleart.bikeLift(v, base));

    return pos.add(basis.x.scale(local.x)).add(basis.y.scale(local.y)).add(basis.z.scale(local.z));
}

pub fn windowSide(slot: u8) f32 {
    return if (slot % 2 == 0) 1 else -1;
}

pub fn canShoot(g: *const Game, dir: Vec3) bool {
    if (arms.riding()) return false;

    const i = seat orelse return true;

    if (place == 0) return false;

    if (g.vehicles[i].twoWheeled()) return pillionClear(g.vehicles[i], dir);

    const side = vehicleart.bodyBasis(g.vehicles[i]).x.scale(windowSide(place));

    return dir.dot(side) > -0.25;
}

fn pillionClear(v: vehicle.Vehicle, dir: Vec3) bool {
    const fwd = v.forward();
    const flat = Vec3{ .x = dir.x, .z = dir.z };
    const len = flat.length();

    if (len < 0.2 or dir.y > 0.45) return true;

    return flat.scale(1 / len).dot(fwd) < 0.93 or dir.y > 0.3;
}

pub fn taken(g: *const Game, i: usize, slot: u8) bool {
    const v = g.vehicles[i];

    if (seat == i and place == slot) return true;

    if (slot == 0 and v.remote and v.occupied) return true;

    for (g.bots.items) |b| {
        const k = b.seat orelse continue;

        if (b.active and b.riding and k == i and b.place == slot) return true;
    }

    return false;
}

fn freeSeat(g: *const Game, i: usize, from: u8) ?u8 {
    const n = seats(g.vehicles[i]);
    var k: u8 = 1;

    while (k <= n) : (k += 1) {
        const slot = (from + k) % n;

        if (!taken(g, i, slot)) return slot;
    }

    return null;
}

pub fn current(g: *const Game) ?vehicle.Vehicle {
    const i = seat orelse return null;

    return g.vehicles[i];
}

pub fn tick(g: *Game, c: Controls) void {
    if (g.racing) return raceTick(g, c);

    vehicle.marine_time = g.time;
    arms.tick(g, c);

    const dt = movement.dt;

    for (&g.vehicles, 0..) |*v, i| {
        if (!v.alive()) continue;

        if (battle.active() and !drives(i) and !v.remote and v.rush.tier != .off) {
            v.rush.tier = .off;
            v.rush.held = false;
            v.boosting = false;
            v.boost_start = 0;
        }
        if (drives(i)) {
            const auto: f32 = if (autodrive) 0.7 else 0;

            var cc = c;

            if (vtest) {
                vclock += dt;
                cc = scripted(vclock, c);
                cc.forward *= vpace;

                if (vcircle > 0) circle(&cc, v.*);

                if (cc.reset) vehicle.reset(v);
                trace(v.*, dt);
            }

            const analog = cc.gas - cc.brake_pedal;
            const push = std.math.clamp(cc.forward + analog, -1, 1);

            const raw = std.math.clamp(cc.right, -1, 1);

            if (vehicle.openRoads()) {
                if (raw != 0) steer_device = cc.steer_from;

                steer_smooth = pilot.shape(raw, steer_device, v.speed, cc.jump, dt);
            } else {
                const curved = std.math.sign(raw) * (0.35 * @abs(raw) + 0.65 * raw * raw);
                const centering = @abs(curved) < @abs(steer_smooth) or curved * steer_smooth < 0;

                steer_smooth = math.approach(steer_smooth, curved, dt * (if (centering) @as(f32, 9) else 4.5));
            }

            const tiered = battle.active();
            const serial = v.rush.serial;
            const boost = if (tiered and !vtest) nitro.takeBoost() else cc.boost;
            vehicle.step(v, .{ .throttle = push + auto, .steer = steer_smooth + auto * 0.4, .brake = cc.jump, .boost = boost or autoboost, .battle_nitro = tiered }, world.pieces, dt);
            if (tiered and serial != v.rush.serial) nitro.boostFeedback(v.rush.tier, null, 1);

            boost_view = v.boosting;
            speedfeel.tick(v.*, dt);
            const afloat = v.marine.progress;
            const skim = afloat * math.clamp01(@abs(v.speed) / 35);
            roll_want = std.math.clamp(v.roll * 0.18, -0.024, 0.024) * skim;
            speed_fov = 1.7 * skim;
            if (tiered and v.boosting) {
                if (v.rush.tier == .shock) speed_fov += nitro.punch(v.rush.since) * (if (camera == .chase) @as(f32, 24) else 6);
                cam_shake = @max(cam_shake, nitro.shake(v.*));
            }
            // Smooth only the chase target. Aiming and the weapon transform stay
            // tied to the actual player pose, including through a water landing.
            if (afloat == 0 or !cam_ready) float_y = v.pos.y;
            float_y += (v.pos.y - float_y) * (1 - @exp(-dt * 9));
            const landing = @min(0.22, v.marine.impact * 0.014);
            const buzz: f32 = if (v.boosting) 0.044 * skim else 0;
            cam_shake = @max(cam_shake * @exp(-dt * 7), v.impact * 0.6, landing, buzz);
        } else if (@import("battleplay.zig").on and @import("seatrial.zig").beside(i)) {
            vehicle.step(v, .{ .throttle = c.forward, .steer = c.right, .boost = c.boost }, world.pieces, dt);
        } else if (crews.wheel(i)) |hands| {
            vehicle.step(v, hands, world.pieces, dt);
        } else if (!v.remote and (@abs(v.speed) > 0.4 or @abs(v.side) > 0.4 or v.vy < -0.8 or v.vy > 0.8 or v.righting > 0 or v.marine.phase != .road or !v.grounded or v.rush.landed > 0)) {
            vehicle.step(v, .{}, world.pieces, dt);
        }
    }

    landfx.tick(g, dt);
    @import("wheelfx.zig").tick(g, dt);
    @import("roost.zig").tick(g, dt);
    collide(g);
    runOver(g);
    ejectFallen(g);

    if (seat) |i| {
        const v = g.vehicles[i];

        g.player.pos = seatPoint(v, 1, place).sub(.{ .y = 0.9 });
        g.player.vel = v.forward().scale(v.speed);
        g.player.grounded = true;
    }
}

pub fn racePush(c: Controls, going: bool) f32 {
    const back = std.math.clamp(-c.forward, 0, 1);
    const brake = @max(if (c.brake_pedal > 0.05) c.brake_pedal else 0, if (back > 0.75) back else 0);

    if (brake > 0) return -brake;

    return if (going) 1 else std.math.clamp(c.forward + c.gas - c.brake_pedal, -1, 1);
}

pub var bot_time: f32 = 0;
pub var race_auto = false;

fn raceTick(g: *Game, c: Controls) void {
    const dt = movement.dt;

    nitro.begin(g);

    for (g.vehicles[0..shared.race.racer_count], 0..) |*v, i| {
        if (!v.alive()) continue;

        if (v.remote) {
            vehicle.tumble(v, world.pieces, dt);

            continue;
        }

        if (drives(i) and !race_auto) {
            const racing = g.race.racing(i) and g.race.canDrive(i);
            const push = racePush(c, racing);

            if (c.right != 0) steer_device = c.steer_from;

            var steer = pilot.shape(c.right, steer_device, v.speed, v.drift_dir != 0, dt);

            if (c.right == 0 and racing and !v.twoWheeled() and v.speed > 0 and brawl.fighter(i).leaning()) {
                steer = shared.racebot.routeSteer(v, g.race.racers[i].route_distance, 0);
            }

            var input: vehicle.Input = .{ .throttle = push, .steer = steer, .brake = c.jump, .assist = shared.steering.feel(steer_device).assist };

            input.racePedal(v, c.right);
            nitro.playerInput(g, &input);
            vehicle.step(v, input, world.pieces, dt);
        } else {
            const t0 = rl.GetTime();
            var input = g.race_bots.drive(&g.race, &g.vehicles, i, dt);

            nitro.botInput(g, i, &input, dt);

            vehicle.step(v, input, world.pieces, dt);
            bot_time += @floatCast(rl.GetTime() - t0);
        }
    }

    g.race_bots.step();
    landfx.tick(g, dt);

    const t2 = rl.GetTime();

    nitro.tick(g, dt);
    bot_time += @floatCast(rl.GetTime() - t2);
    collide(g);

    const t1 = rl.GetTime();

    if (!brawl.disabled) {
        if (brawl.online) brawl.tickOnline(g, c, dt) else brawl.tick(g, c);
    }
    bot_time += @floatCast(rl.GetTime() - t1);

    if (seat) |i| {
        const v = g.vehicles[i];

        boost_view = v.boosting;
        roll_want = v.rush.horizon() + if (v.twoWheeled()) 0 else std.math.clamp(v.yaw_rate * v.speed * 0.0025, -0.05, 0.05);

        speedfeel.tick(v, dt);
        speed_fov = nitro.fov();
        cam_shake = @max(cam_shake * @exp(-dt * 7), @max(v.impact * 0.6, nitro.shake(v)));
        g.player.pos = seatPoint(v, 1, place).sub(.{ .y = 0.9 });
        g.player.vel = v.forward().scale(v.speed);
        g.player.grounded = true;
    }
}

fn ejectFallen(g: *Game) void {
    vehicle.seated = battle.active();

    for (&g.vehicles, 0..) |*v, i| {
        if (!v.twoWheeled()) continue;

        const fallen = v.thrown or (v.remote and @abs(v.roll + v.lean) > 1.0);

        v.thrown = false;

        if (!fallen or seat != i) continue;

        const fling = v.forward().scale(v.speed * 0.6).add(v.right().scale(-v.down_side * 2)).add(.{ .y = 4.5 });

        if (vtest) std.debug.print("VT eject t={d:.2} speed={d:.1} lean={d:.2} down={d:.1}\n", .{ vclock, v.speed, v.lean, v.down });

        exit(g);
        movement.launch(&g.player, fling);
    }
}

fn circle(c: *Controls, v: vehicle.Vehicle) void {
    c.forward = if (vclock < 1.2 or v.speed < vcircle) 0.6 else 0;
    c.right = if (vclock < 1.2) 0 else 0.8;
    c.jump = false;
    c.reset = false;
}

fn scripted(t: f32, base: Controls) Controls {
    var c = base;

    c.forward = 0;
    c.right = 0;
    c.jump = false;
    c.gas = 0;
    c.brake_pedal = 0;

    if (t < 3) {
        c.forward = 1;
    } else if (t < 5) {
        c.forward = 1;
        c.right = 1;
    } else if (t < 6.5) {
        c.forward = 1;
        c.right = -1;
    } else if (t < 8) {
        c.forward = 0.6;
        c.right = 1;
        c.jump = true;
    } else if (t < 9) {
        c.forward = 0.8;
        c.right = -0.6;
    } else if (t < 12) {
        c.forward = 1;
    } else if (t < 14) {
        c.forward = -1;
    }

    c.reset = t >= 14.5 and t < 14.52;

    return c;
}

fn trace(v: vehicle.Vehicle, dt: f32) void {
    vprint += dt;

    if (vprint < 0.25) return;

    const rate = std.math.atan2(@sin(v.yaw - vlast_yaw), @cos(v.yaw - vlast_yaw)) / vprint;
    const ground = terrain.height(v.pos.x, v.pos.z);

    std.debug.print("VT t={d:.2} spd={d:.2} side={d:.2} yawr={d:.2} pitch={d:.3} roll={d:.3} lean={d:.2} wheelie={d:.2} down={d:.1} y-terr={d:.2} vy={d:.2} gnd={} pos={d:.1},{d:.1}\n", .{ vclock, v.speed, v.side, rate, v.pitch, v.roll, v.lean, v.wheelie, v.down, v.pos.y - ground, v.vy, v.grounded, v.pos.x, v.pos.z });
    vlast_yaw = v.yaw;
    vprint = 0;
}

fn extent(v: vehicle.Vehicle, n: Vec3) f32 {
    const s = v.spec();

    return @abs(n.dot(v.nose())) * s.length * 0.46 + @abs(n.dot(v.flank())) * s.width * 0.48;
}

fn velocityOf(v: vehicle.Vehicle) Vec3 {
    return v.forward().scale(v.speed).add(v.right().scale(v.side));
}

fn setVelocity(v: *vehicle.Vehicle, vel: Vec3) void {
    v.speed = vel.dot(v.forward());
    v.side = vel.dot(v.right());
}

fn collide(g: *Game) void {
    for (&g.vehicles, 0..) |*a, i| {
        if (!a.alive() or a.rush.wrecked()) continue;

        for (g.vehicles[i + 1 ..], i + 1..) |*b, j| {
            if (!b.alive() or b.rush.wrecked()) continue;

            const d = b.pos.sub(a.pos);
            const flat = Vec3{ .x = d.x, .z = d.z };
            const dist = flat.length();
            const reach = (a.spec().length + b.spec().length) * 0.5;

            if (dist >= reach or dist < 0.001 or @abs(d.y) > 2) continue;

            const n = flat.scale(1 / dist);
            const overlap = extent(a.*, n) + extent(b.*, n) - dist;

            if (overlap <= 0) continue;

            if (a.remote and b.remote) continue;
            if (g.racing and shared.rush.ghosting(a, b)) continue;

            const ma = vehicle.massOf(a.*);
            const mb = vehicle.massOf(b.*);
            const wa: f32 = if (a.remote) 0 else if (b.remote) 1 else mb / (ma + mb);
            const wb: f32 = if (b.remote) 0 else if (a.remote) 1 else ma / (ma + mb);

            a.pos = a.pos.sub(n.scale(overlap * wa));
            b.pos = b.pos.add(n.scale(overlap * wb));

            const va = velocityOf(a.*);
            const vb = velocityOf(b.*);
            const closing = va.sub(vb).dot(n);

            if (closing <= 0) continue;

            const impulse = closing * 1.2;

            if (!a.remote) setVelocity(a, va.sub(n.scale(impulse * wa)));
            if (!b.remote) setVelocity(b, vb.add(n.scale(impulse * wb)));

            if (closing > 2.5) {
                if (!a.remote) vehicle.hit(a, closing * wa * 2, b.forward().dot(a.right()) * closing);
                if (!b.remote) vehicle.hit(b, -closing * wb * 2, a.forward().dot(b.right()) * closing);
            }

            if (!g.racing and closing > 6) {
                const first = driverOf(i);
                const second = driverOf(j);

                harm(g, i, closing * 6 * wa * 2, a.pos.add(n.scale(extent(a.*, n))), second);
                harm(g, j, closing * 6 * wb * 2, b.pos.sub(n.scale(extent(b.*, n))), first);
            }
        }
    }
}

fn runOver(g: *Game) void {
    for (g.vehicles, 0..) |v, i| {
        run_cd[i] = @max(0, run_cd[i] - movement.dt);

        if (!v.alive() or v.remote or @abs(v.speed) < 4 or run_cd[i] > 0) continue;

        const fwd = v.forward();
        const half = v.spec().length * 0.5;
        const wide = v.spec().width * 0.5 + 0.35;

        for (g.bots.items, 0..) |b, k| {
            if (!b.alive()) continue;

            const rel = b.body.pos.sub(v.pos);
            const along = rel.dot(fwd);
            const across = @abs(rel.dot(v.right()));

            if (@abs(along) > half + 0.3 or across > wide or @abs(rel.y) > 1.5) continue;

            if (crews.pilotOf(.car, i)) |by| {
                if (by == k or b.riding) continue;

                g.botHurtBot(k, @abs(v.speed) * 9, by);
            } else g.damageBot(k, @abs(v.speed) * 9, b.chest(), false);

            movement.launch(&g.bots.items[k].body, fwd.scale(v.speed * 0.6).add(.{ .y = 5 }));
            run_cd[i] = 0.15;
        }
    }
}

fn shove(walker: *movement.Player, v: vehicle.Vehicle) void {
    const s = v.spec();
    const f = v.forward();
    const r = v.right();
    const rel = walker.pos.sub(v.pos);
    const top = v.pos.y + s.height * 0.8;
    const along = rel.dot(f);
    const across = rel.dot(r);
    const half_l = s.length * 0.46 + movement.radius;
    const half_w = s.width * 0.46 + movement.radius;

    if (@abs(along) >= half_l or @abs(across) >= half_w) return;

    if (walker.pos.y > top - 0.35) {
        if (walker.vel.y <= 0 and walker.pos.y < top + 0.2) {
            walker.pos.y = top;
            walker.vel.y = 0;
            walker.grounded = true;
        }

        return;
    }

    if (walker.pos.y + 1.6 < v.pos.y) return;

    const dl = half_l - @abs(along);
    const dw = half_w - @abs(across);

    if (dw < dl) {
        walker.pos = walker.pos.add(r.scale(dw * std.math.sign(across + 0.0001)));
        walker.vel = walker.vel.sub(r.scale(walker.vel.dot(r)));
    } else {
        walker.pos = walker.pos.add(f.scale(dl * std.math.sign(along + 0.0001)));
        walker.vel = walker.vel.sub(f.scale(walker.vel.dot(f)));
    }
}

pub fn solid(g: *Game) void {
    arms.solid(g);

    for (g.vehicles, 0..) |v, i| {
        if (!v.alive()) continue;

        if (seat != i and g.dead <= 0) shove(&g.player, v);

        for (&g.bots.items) |*b| {
            if (b.alive()) shove(&b.body, v);
        }
    }
}

pub fn update(g: *Game, dt: f32, c: Controls) void {
    if (g.racing) return updateRace(g, dt, c);

    for (&g.vehicles, 0..) |*v, i| {
        if (!v.alive()) {
            if (v.wreck > vehicle.wreck_time) continue;

            const before = v.wreck;

            v.wreck -= dt;

            if (v.wreck > vehicle.wreck_time - 1.6 and @floor(before * 5) != @floor(v.wreck * 5)) {
                const jitter = Vec3{ .x = (g.rand() - 0.5) * v.spec().width, .y = g.rand() * v.spec().height, .z = (g.rand() - 0.5) * v.spec().length * 0.8 };

                const vent = v.center().add(v.right().scale(jitter.x * 0.72)).add(v.forward().scale(jitter.z)).add(.{ .y = jitter.y * 0.30 });
                arms.burn(vent, 1);
            }

            if (v.wreck > vehicle.wreck_time - 9 and g.rand() < dt * 15) arms.burn(v.center().add(v.forward().scale((g.rand() - 0.5) * v.spec().length * 0.5)).add(.{ .y = 0.3 }), math.clamp01((v.wreck - vehicle.wreck_time + 9) / 9));

            if (v.wreck <= 0) {
                v.* = vehicle.spawn(v.kind, v.home, v.home_yaw);
                vehicle.settle(v, world.pieces);
            }

            continue;
        }

        if (battle.active() and !v.twoWheeled()) {
            const target: f32 = if (v.boosting) 1 else 0;
            v.exhaust_heat = math.approach(v.exhaust_heat, target, dt * (if (v.boosting) @as(f32, 11) else 6));
        }
        v.since_hurt += dt;

        if (v.since_hurt > vehicle.regen_delay) v.hp = @min(v.spec().hp, v.hp + v.spec().hp * vehicle.regen_rate * dt);

        _ = i;
    }

    if (blast_test) |k| {
        blast_clock += dt;

        if (blast_clock > 3 and k < g.vehicles.len) {
            damage(g, k, 1e6, g.vehicles[k].pos);
            blast_test = null;
        }
    }

    if (c.enter and g.dead <= 0) {
        if (seat != null) exit(g) else enter(g);
    }

    if (c.seat) |want| {
        if (seat != null and g.dead <= 0) move(g, want);
    }

    if (seat) |k| {
        if (drives(k)) honking[k] = c.horn;
    }

    const i = seat orelse {
        lean = 0;
        lean_hold = 0;

        return;
    };

    if (place == 0) {
        if (c.reset or c.reload) vehicle.reset(&g.vehicles[i]);

        if (c.camera) camera = if (camera == .chase) .hood else .chase;
    }

    const shooting = place > 0 and canShoot(g, math.lookDir(g.yaw, g.pitch)) and (lean_test or g.ads > 0.3 or g.arsenal.flash > 0 or c.fire_down);

    lean_hold = if (shooting) 1 else @max(0, lean_hold - dt);
    lean += ((if (lean_hold > 0) @as(f32, 1) else 0) - lean) * (1 - @exp(-dt * (if (lean_hold > 0) @as(f32, 9) else 5)));

    const v = g.vehicles[i];
    const turned = @abs(g.yaw - last_yaw) > 0.0005;

    look_idle = if (turned) 0 else look_idle + dt;

    if (place == 0 and look_idle > 1.2 and @abs(v.speed) > 3 and !@import("carguns.zig").busy()) {
        const open = vehicle.openRoads();
        const want = if (open or v.speed < 0) chaseYaw(v) else v.yaw;
        const diff = std.math.atan2(@sin(want - g.yaw), @cos(want - g.yaw));
        const rate: f32 = if (open) chase_follow * ramp((look_idle - 1.2) / chase_return) else 2.5;

        g.yaw += diff * @min(1, dt * rate);
        g.pitch += (followPitch() - g.pitch) * @min(1, dt * 2);
    }

    last_yaw = g.yaw;
}

const chase_idle: f32 = 0.7;
const race_idle: f32 = 2;
const race_look_up: f32 = 0.22;
const race_low_orbit: f32 = -0.19;
const tilt_highest: f32 = -0.42;
const tilt_lowest: f32 = -0.12;
var tilt_moved = false;
var tilt_unsaved = false;
const chase_follow: f32 = 4.5;
const chase_return: f32 = 0.9;
const chase_course: f32 = 0.6;
const chase_lead: f32 = 0.1;
const drift_look: f32 = 0.13;
const drift_ease: f32 = 3.5;
var drift_view: f32 = 0;
const whirl_tilt: f32 = 0.12;
const whirl_low: f32 = 0.45;
var whirl_view: f32 = 0;

fn ramp(x: f32) f32 {
    const u = math.clamp01(x);

    return u * u * (3 - 2 * u);
}

pub fn followPitch() f32 {
    return if (camera == .chase) std.math.clamp(settings.race_tilt, tilt_highest, tilt_lowest) else -0.12;
}

fn keepTilt(g: *const Game) void {
    if (!tilt_moved) return;

    tilt_moved = false;
    settings.race_tilt = std.math.clamp(g.pitch, tilt_highest, tilt_lowest);
    tilt_unsaved = true;
}

fn saveTilt() void {
    if (!tilt_unsaved) return;

    tilt_unsaved = false;

    if (std.c.getenv("DF_TEST") == null) settings.save();
}

fn chaseYaw(v: vehicle.Vehicle) f32 {
    if (v.speed < 0) return v.yaw + std.math.pi;

    const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
    const course = std.math.atan2(vel.x, vel.z);
    const slip = std.math.atan2(@sin(course - v.yaw), @cos(course - v.yaw));

    return v.yaw + slip * chase_course - std.math.clamp(v.yaw_rate * chase_lead, -0.14, 0.14);
}

fn updateRace(g: *Game, dt: f32, c: Controls) void {
    const i = seat orelse return;

    if (drives(i)) honking[i] = c.horn or horn_pulse > 0;

    horn_pulse = @max(0, horn_pulse - dt);

    if (place == 0 and c.camera) camera = if (camera == .chase) .hood else .chase;

    const v = g.vehicles[i].eased(g.accumulator / movement.dt);
    const leaning = place == 0 and brawl.fighter(i).leaning();

    if (look_test) |l| {
        if (g.time >= l[0]) {
            g.yaw += l[1];
            g.pitch += l[2];
            look_test = null;
        }
    }

    const turned = @abs(g.yaw - last_yaw) > 0.0015 or @abs(g.pitch - last_pitch) > 0.0015;
    var heading = chaseYaw(v);

    look_idle = if (turned) 0 else look_idle + dt;

    if (camera == .chase and place == 0 and !leaning) {
        g.pitch = @min(g.pitch, race_look_up);

        if (@abs(g.pitch - last_pitch) > 0.0015) tilt_moved = true;

        if (look_idle > race_idle) keepTilt(g);

        if (look_idle <= race_idle and v.speed > 3) {
            const delta = std.math.atan2(@sin(heading - last_heading), @cos(heading - last_heading));
            const limit = vehicle.racephys.yaw_cap * dt;
            const follow = std.math.clamp(delta, -limit, limit);

            g.yaw += follow;
            heading -= delta - follow;
        }
    }

    last_heading = heading;

    const slip = std.math.atan2(@abs(v.side), @max(@abs(v.speed), 4));
    const swing = if (v.drift_dir != 0) v.drift_dir * math.clamp01(slip / 0.45) else 0;

    drift_view += (swing - drift_view) * @min(1, dt * drift_ease);
    const off_course = @min(@abs(v.rush.spin), std.math.tau - @abs(v.rush.spin));
    const height = if (v.grounded) 0 else v.pos.y - terrain.height(v.pos.x, v.pos.z);
    const look = if (v.twoWheeled()) 0 else if (v.whirling() and !v.grounded) 1 else whirl_low * @max(ramp(off_course / 1.4), ramp((height - 2.5) / 3.5));

    whirl_view += (look - whirl_view) * @min(1, dt * @as(f32, if (!v.grounded) 4.5 else if (look > whirl_view) 12 else 6));

    if (place == 0 and look_idle > race_idle and @abs(v.speed) > 3 and !leaning) {
        const want = heading - drift_view * drift_look;
        const diff = std.math.atan2(@sin(want - g.yaw), @cos(want - g.yaw));

        const eased = ramp((look_idle - race_idle) / chase_return);

        const follow = chase_follow + 1.5 * speedfeel.raceFlow() * (1 - @abs(drift_view));
        g.yaw += diff * (1 - @exp(-dt * follow * eased));
        g.pitch += (followPitch() - g.pitch) * @min(1, dt * 2 * eased);
    }

    if (aim_test) |a| {
        g.yaw = v.yaw + a[0];
        g.pitch = a[1];
    }

    last_yaw = g.yaw;
    last_pitch = g.pitch;
}

fn restFov() f32 {
    return -render.base_fov * speedfx.chase_narrow;
}

pub fn resetRace() void {
    saveTilt();
    tilt_moved = false;
    seat = null;
    place = 0;
    camera = .chase;
    steer_smooth = 0;
    pilot = .{};
    honking = @splat(false);
    cam_ready = false;
    cam_reach = 8;
    cam_shake = 0;
    fov_extra = restFov();
    fov_widen = 0;
    speed_fov = 0;
    cam_roll = 0;
    roll_want = 0;
    boost_view = false;
    look_idle = 0;
    drift_view = 0;
    whirl_view = 0;
    lean = 0;
    lean_hold = 0;
    speedfeel.reset();
    landfx.reset();
}

pub fn recenterRace(v: vehicle.Vehicle) void {
    steer_smooth = 0;
    pilot = .{};
    cam_ready = false;
    cam_reach = 8;
    cam_shake = 0;
    fov_extra = if (camera == .chase) restFov() else 0;
    fov_widen = 0;
    speed_fov = 0;
    cam_roll = 0;
    roll_want = 0;
    boost_view = false;
    look_idle = 0;
    drift_view = 0;
    whirl_view = 0;
    last_yaw = v.yaw;
    last_heading = v.yaw;
    last_pitch = followPitch();
    speedfeel.reset();
    landfx.reset();
}

const Place = struct { car: usize, slot: u8 };

pub fn offered(g: *const Game) ?Place {
    const at = g.player.center();
    var best: ?Place = null;
    var best_d: f32 = 1e9;

    for (g.vehicles, 0..) |v, i| {
        if (!v.alive() or !vehicle.usableBy(at, v)) continue;

        if (!battle.active() and !vehicle.inView(at, g.yaw, v)) continue;

        if (crews.pilotOf(.car, i)) |by| if (!battle.mates(by, game_mod.you)) continue;

        const slot = freeSeat(g, i, seats(v) - 1) orelse continue;
        const d = at.distance(v.pos);

        if (d < best_d) {
            best_d = d;
            best = .{ .car = i, .slot = slot };
        }
    }

    return best;
}

fn enter(g: *Game) void {
    const spot = offered(g) orelse return;

    board(g, spot.car, spot.slot);
}

pub fn take(g: *Game, i: usize) void {
    g.yaw = g.vehicles[i].yaw;
    g.pitch = followPitch();
    board(g, i, 0);
}

pub fn set(g: *Game, i: usize, at: Vec3, yaw: f32) bool {
    const was = g.vehicles[i];

    if (tryPark(g, i, at, yaw, 1)) return true;

    g.vehicles[i] = was;

    return false;
}

fn board(g: *Game, i: usize, slot: u8) void {
    nitro.resetBoost();
    seat = i;
    place = slot;
    pilot = .{};
    speedfeel.reset();
    landfx.reset();
    boost_view = false;
    speed_fov = 0;
    float_y = g.vehicles[i].pos.y;
    roll_want = 0;
    honking[i] = false;

    if (slot == 0) g.vehicles[i].occupied = true;

    cam_ready = false;
    last_yaw = g.yaw;
    look_idle = 0;
}

fn move(g: *Game, want: u8) void {
    const i = seat orelse return;
    const n = seats(g.vehicles[i]);
    const slot = if (want < max_seats) want else freeSeat(g, i, place) orelse return;

    if (slot >= n or slot == place or taken(g, i, slot)) return;

    if (place == 0) {
        g.vehicles[i].occupied = false;
        honking[i] = false;
    }

    board(g, i, slot);
}

pub fn exit(g: *Game) void {
    const i = seat orelse return;
    const v = &g.vehicles[i];
    const basis = vehicleart.bodyBasis(v.*);
    const side = basis.x.scale((v.spec().width * 0.5 + 0.9) * windowSide(place));
    const door = v.pos.add(v.forward().scale(seatLocal(v.*, place).z));
    const options = [_]Vec3{ door.add(side), door.sub(side), v.pos.sub(v.forward().scale(v.spec().length * 0.5 + 1)), v.pos.add(.{ .y = v.spec().height + 0.3 }) };
    var spot = options[options.len - 1];

    for (options[0 .. options.len - 1]) |o| {
        const p = Vec3{ .x = o.x, .y = @max(o.y, terrain.height(o.x, o.z)) + 0.1, .z = o.z };

        if (!movement.solidAt(world.pieces, p)) {
            spot = p;
            break;
        }
    }

    if (place == 0) {
        v.occupied = false;
        honking[i] = false;
    }

    seat = null;
    place = 0;
    boost_view = false;
    speed_fov = 0;
    roll_want = 0;
    fov_extra = 0;
    fov_widen = 0;
    g.player.pos = spot;
    g.prev_pos = spot;
    g.player.vel = v.forward().scale(v.speed * 0.5);
}

pub fn view(g: *const Game) ?View {
    if (arms.view(g)) |v| return v;

    const i = seat orelse return null;
    const alpha = g.accumulator / movement.dt;
    const v = g.vehicles[i].eased(alpha);
    if (@import("battleplay.zig").on) if (@import("seatrial.zig").inspect(v)) |shot| {
        cam_focus = shot.eye.add(shot.forward.scale(5));
        return shot;
    };
    const s = v.spec();
    const pos = if (g.racing) v.pos.sub(shared.rush.swayed(v, alpha)) else v.pos;
    const out = if (g.racing and place == 0 and !v.twoWheeled()) brawl.lean_view else 0;
    const aim_limit = shared.brawl.aim_pitch_limit;
    const above = if (camera == .chase and place == 0) whirl_view * (1 - out) else 0;
    const dive: f32 = if (g.racing and camera == .chase and place == 0) nitro.dive() * (1 - out) else 0;
    const gunner = place == 0 and !g.racing and arms.live();
    const aim = if (gunner) aimcam.aimed(g.pitch) else std.math.clamp(g.pitch + g.recoil + dive - whirl_tilt * above, -0.7 - (aim_limit - 0.7) * out, 0.6 + (aim_limit - 0.6) * out);
    const high = gunner and camera == .chase;
    const pitch = if (high) aimcam.orbit(aim - 0.08) + 0.08 else aim;
    const roof_view = high and !v.twoWheeled() and battle.active();
    // Pitch the framing down slightly to keep the rear bumper in view.
    // The HUD and weapon convergence continue to project the same aim ray.
    const framing: f32 = if (roof_view) 0.074 * (1 - math.clamp01(@abs(aim))) else 0;
    const dir = if (gunner) math.lookDir(g.yaw, if (high) aimcam.tilt(aim) - framing else aim) else math.lookDir(g.yaw + g.recoil_yaw, aim);
    var target = pos.add(.{ .y = if (v.twoWheeled()) @max(s.height, 1.4) * 0.5 + 0.4 else (s.height * 0.55 + 0.3) * (1 - out) + (s.height + 0.66) * out }).add(brawl.windowSide(v).scale(out * (s.width * 0.5 + 0.15))).add(v.forward().scale(-out * 0.3)).sub(.{ .y = landfx.dip(alpha) });

    if (gunner) target.y += if (v.twoWheeled()) 0.6 else 0.62;
    if (roof_view) target.y = @max(target.y, pos.y + @import("carguns.zig").rackTop(v.kind) + 0.13);

    if (v.marine.progress > 0 and camera == .chase and place == 0) {
        const wet = v.marine.progress;
        const ahead = math.clamp01(v.speed / 42) * math.clamp01(dir.dot(v.forward()));
        // Leave space below the transom for the folded wheels and spray.
        const drop: f32 = if (roof_view) 0 else 0.12;
        target.y += wet * (std.math.clamp(float_y - pos.y, -0.18, 0.18) - drop);
        target = target.add(v.forward().scale(0.19 * wet * ahead));
    }

    if (g.racing and i < brawl.tumbles.len and brawl.tumbles[i].active) {
        const thrown = brawl.tumbles[i];

        target = target.lerp(thrown.prev.lerp(thrown.pos, alpha).add(.{ .y = 0.5 }), math.clamp01(thrown.age * 2.5) * 0.7);
    }

    const driver_view = place == 0;
    const chase = driver_view and camera == .chase;
    const settle: f32 = if (chase) speedfeel.cruise() * (1 - out) else 0;
    const lens: f32 = if (chase) 1 else 0.5;
    fov_widen = if (driver_view) speedfeel.fov() * lens * (1 - out) * @min(1, 85 / render.base_fov) else 0;
    const flow: f32 = if (g.racing and chase) speedfeel.raceFlow() * (1 - out) * (1 - above) else 0;
    if (g.racing and chase) fov_widen = 0;
    gfx.speed_blur = if (!driver_view) 0 else if (g.racing) speedfeel.raceBlur() * (1 - out) else if (battle.active()) speedfeel.blur() else 0;

    // Keep the rear camera at its calibrated distance through acceleration.
    // Ground flow and camera height convey speed while the car stays in frame.
    const rest_fov = render.base_fov * (1 - speedfx.chase_narrow);
    const follow = if (g.racing and chase)
        chaseDistance(s, rest_fov)
    else
        chaseDistance(s, rest_fov + settle * speedfx.fov_speed) * (if (v.twoWheeled()) 1 - 0.08 * settle else 1);
    const surge: f32 = if (chase and !g.racing) speedfeel.pullback() + (if (high) aimcam.back(aim) else 0) else 0;
    const air: f32 = if (g.racing) nitro.airborne() else 0;
    const room: f32 = if (!shared.longtravel.is(v.kind)) 1 else if (g.racing) 1.06 else 1.16;
    const keel_room: f32 = if (chase) 0.30 * v.marine.progress else 0;
    const full_dist = (follow * room + surge + keel_room) * (1 + speedfx.air_back * air * (1 - above)) * (1 - out) + 3.3 * out;
    const tilt_down: f32 = if (driver_view) 0.08 - 0.015 * settle - 0.090 * flow else 0.14;
    const orbit = math.lookDir(g.yaw + (if (g.racing) nitro.swayYaw() else 0), if (g.racing and chase) std.math.lerp(@min(pitch - tilt_down, race_low_orbit + 0.043 * flow), pitch - tilt_down, out) else pitch - tilt_down);
    const dist = if (out > 0.05 and orbit.y > 0.2) @min(full_dist, @max(1.4, (target.y - terrain.height(target.x, target.z) - 0.6) / orbit.y)) else full_dist;
    var reach = clearReach(g.time, target, orbit, dist);

    cam_want = reach;
    reach = @min(reach, cam_reach);

    var eye = target.sub(orbit.scale(reach));

    eye.y = @max(eye.y, clearOfBody(v, pos, target, eye.y, reach));

    if (g.racing) eye.y -= nitro.drop() - nitro.raise();
    cam_focus = target;

    const edge = terrain.play - 1;

    eye.x = std.math.clamp(eye.x, -edge, edge);
    eye.z = std.math.clamp(eye.z, -edge, edge);
    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 0.5);

    if (place == 0 and camera == .hood) eye = if (g.racing) driverEye(v, alpha).add(brawl.windowSide(v).scale(out * (s.width * 0.5 - 0.1))).add(.{ .y = out * 0.3 }) else hoodEye(v, alpha);

    if (place == 0 and camera == .hood) eye = eye.add(vehicleart.bodyBasis(v).y.scale(v.rush.squash_prev + (v.rush.squash - v.rush.squash_prev) * alpha));

    const flat_right = dir.cross(math.up).normalize();
    const swung: f32 = if (g.racing and place == 0 and i == shared.race.player_slot) brawl.cam_kick else 0;
    const tilt = (if (v.twoWheeled()) leanRoll(v, dir) else 0) + swung * 0.022;

    eye = eye.add(brawl.windowSide(v).scale(swung * 0.09));
    const right = flat_right.scale(@cos(tilt)).add(dir.cross(flat_right).scale(@sin(tilt)));
    const up = right.cross(dir);

    return .{
        .eye = eye,
        .forward = dir,
        .right = right,
        .up = up,
        .muzzle = seatPoint(v, 1, place).add(.{ .y = 0.55 }).add(dir.scale(0.6)),
        .shoulder_fov = if (high) aimcam.widen(aim) else 0,
    };
}

fn chaseDistance(s: vehicle.Spec, fov: f32) f32 {
    if (s.class == .bike) return 2 + s.length * 0.8;

    const aspect = std.math.clamp(@as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight()))), 1.2, 2.4);
    const half = @tan(fov * std.math.pi / 360.0) * aspect;

    return s.length * 0.5 + s.width / (2 * speedfx.chase_width * half);
}

fn clearOfBody(v: vehicle.Vehicle, pos: Vec3, target: Vec3, eye_y: f32, reach: f32) f32 {
    const s = v.spec();
    const need: f32 = if (v.twoWheeled()) 1.4 else s.length * 0.5 + 0.6;
    const close = math.clamp01(need - reach);

    if (close == 0) return eye_y;

    var roof = pos.y + (if (v.twoWheeled()) @max(s.height, 1.5) else s.height) + 0.3;

    if (movement.raycast(world.pieces, target, math.up, roof - target.y + 0.2)) |hit| roof = target.y + hit.t - 0.2;

    return eye_y + (roof - eye_y) * close;
}

pub const lean_roll_max: f32 = 0.14;

fn leanRoll(v: vehicle.Vehicle, dir: Vec3) f32 {
    const facing = std.math.clamp(dir.dot(v.forward()), -1, 1);

    return std.math.clamp(v.lean * 0.3, -lean_roll_max, lean_roll_max) * facing;
}

fn driverEye(v: vehicle.Vehicle, alpha: f32) Vec3 {
    return seatPoint(v, alpha, 0).add(vehicleart.bodyBasis(v).y.scale(0.62));
}

fn hoodEye(v: vehicle.Vehicle, alpha: f32) Vec3 {
    if (v.twoWheeled()) return seatPoint(v, alpha, 0).add(vehicleart.bodyBasis(v).y.scale(0.78));

    const s = v.spec();
    const basis = vehicleart.bodyBasis(v);
    const pos = v.prev.lerp(v.pos, alpha);

    return pos.add(basis.y.scale(s.height * 0.9)).add(v.forward().scale(s.length * 0.2));
}

const max_lag: f32 = 0.1;
var cam_time: f32 = 0;
pub var cam_shake: f32 = 0;
pub var last_eye: Vec3 = .{};
pub var fov_extra: f32 = 0;
pub var fov_widen: f32 = 0;
pub var boost_view = false;
var float_y: f32 = 0;
var speed_fov: f32 = 0;
var cam_roll: f32 = 0;
var fov_trim: f32 = 0;
var roll_want: f32 = 0;
pub var lean: f32 = 0;
pub var lean_test = false;
pub var aim_test: ?[2]f32 = null;
pub var look_test: ?[3]f32 = null;
var lean_hold: f32 = 0;

const Sweep = struct {
    time: f32,
    target: Vec3,
    orbit: Vec3,
    dist: f32,
    map: terrain.Map,
    pieces: usize,
};

var sweep: ?Sweep = null;
var sweep_reach: f32 = 0;

fn clearReach(time: f32, target: Vec3, orbit: Vec3, dist: f32) f32 {
    const now: Sweep = .{ .time = time, .target = target, .orbit = orbit, .dist = dist, .map = terrain.current, .pieces = @intFromPtr(world.pieces.ptr) };

    if (sweep) |last| if (std.meta.eql(last, now)) return sweep_reach;

    var reach = dist;

    if (movement.raycast(world.pieces, target, orbit.scale(-1), dist)) |hit| reach = @max(1.2, hit.t - 0.3);

    if (propHit(target, orbit.scale(-1), reach)) |t| reach = @max(1.2, t - 0.4);

    var tries: usize = 0;

    const open = !insideProp(target, 0.9);

    while (open and tries < 16 and reach > 1.2 and insideProp(target.sub(orbit.scale(reach)), 0.9)) : (tries += 1) reach = @max(1.2, reach - 0.45);

    sweep = now;
    sweep_reach = reach;

    return reach;
}

fn propHit(origin: Vec3, dir: Vec3, limit: f32) ?f32 {
    var best: ?f32 = null;
    var reach = limit;

    var near = propnear.around(origin, origin.add(dir.scale(limit)));

    while (near.next()) |pl| {
        const info = props.info(pl.kind);

        switch (info.group) {
            .bush, .ground, .road, .street, .car => continue,
            else => {},
        }

        if (info.foliage or (battle.active() and info.group == .tree and info.collide == .trunk)) continue;

        const s = pl.scale;
        const lo_y = pl.pos.y + info.min[1] * s;
        const hi_y = pl.pos.y + info.max[1] * s;

        if (hi_y - lo_y < 1.4) continue;

        const ex = @max(@abs(info.min[0]), @abs(info.max[0])) * s;
        const ez = @max(@abs(info.min[2]), @abs(info.max[2])) * s;
        const r = @sqrt(ex * ex + ez * ez);
        const dx = pl.pos.x - origin.x;
        const dz = pl.pos.z - origin.z;
        const far = reach + r;

        if (dx * dx + dz * dz > far * far) continue;

        const lo = [3]f32{ info.min[0] * s, lo_y, info.min[2] * s };
        const hi = [3]f32{ info.max[0] * s, hi_y, info.max[2] * s };
        var hit_t: ?f32 = null;

        for ([_]f32{ 1, -1 }) |sign| {
            const c = @cos(pl.yaw * sign);
            const sn = @sin(pl.yaw * sign);
            const ox = origin.x - pl.pos.x;
            const oz = origin.z - pl.pos.z;
            const o = [3]f32{ ox * c - oz * sn, origin.y, ox * sn + oz * c };
            const d = [3]f32{ dir.x * c - dir.z * sn, dir.y, dir.x * sn + dir.z * c };

            if (slab(o, d, lo, hi, reach)) |t| hit_t = if (hit_t) |h| @min(h, t) else t;
        }

        const t = hit_t orelse continue;

        if (t < reach) {
            reach = t;
            best = t;
        }
    }

    return best;
}

fn insideProp(p: Vec3, margin: f32) bool {
    var near = propnear.around(p, p);

    while (near.next()) |pl| {
        const info = props.info(pl.kind);

        switch (info.group) {
            .bush, .ground, .road, .street, .car => continue,
            else => {},
        }

        if (info.foliage or (battle.active() and info.group == .tree and info.collide == .trunk)) continue;

        const s = pl.scale;
        const lo_y = pl.pos.y + info.min[1] * s - margin;
        const hi_y = pl.pos.y + info.max[1] * s + margin;

        if (hi_y - lo_y < 1.4 + margin * 2 or p.y < lo_y or p.y > hi_y) continue;

        const ex = @max(@abs(info.min[0]), @abs(info.max[0])) * s + margin;
        const ez = @max(@abs(info.min[2]), @abs(info.max[2])) * s + margin;
        const dx = p.x - pl.pos.x;
        const dz = p.z - pl.pos.z;

        if (dx * dx + dz * dz > ex * ex + ez * ez) continue;

        for ([_]f32{ 1, -1 }) |sign| {
            const c = @cos(pl.yaw * sign);
            const sn = @sin(pl.yaw * sign);
            const lx = dx * c - dz * sn;
            const lz = dx * sn + dz * c;

            if (lx > info.min[0] * s - margin and lx < info.max[0] * s + margin and lz > info.min[2] * s - margin and lz < info.max[2] * s + margin) return true;
        }
    }

    return false;
}

fn slab(o: [3]f32, d: [3]f32, lo: [3]f32, hi: [3]f32, limit: f32) ?f32 {
    var t0: f32 = 0;
    var t1: f32 = limit;

    for (0..3) |k| {
        if (@abs(d[k]) < 1e-6) {
            if (o[k] < lo[k] or o[k] > hi[k]) return null;

            continue;
        }

        const inv = 1 / d[k];
        var a = (lo[k] - o[k]) * inv;
        var b = (hi[k] - o[k]) * inv;

        if (a > b) {
            const tmp = a;

            a = b;
            b = tmp;
        }

        t0 = @max(t0, a);
        t1 = @min(t1, b);

        if (t0 > t1) return null;
    }

    if (t0 <= 0) return null;

    return t0;
}

pub fn smooth(raw: View, dt: f32) View {
    if (arms.riding()) return arms.smooth(raw, dt);

    const offset = raw.eye.sub(cam_focus);
    const length = offset.length();
    const attached = place == 0 and camera == .hood;

    if (!cam_ready or attached or length < 0.01) {
        cam_dir = if (length < 0.01) cam_dir else offset.scale(1 / length);
        cam_ready = true;
    } else {
        const raw_dir = offset.scale(1 / length);
        const blended = cam_dir.lerp(raw_dir, 1 - @exp(-dt * speedfx.cam_blend));
        const eased = if (blended.length() > 0.05) blended.normalize() else raw_dir;
        const behind = std.math.acos(std.math.clamp(eased.dot(raw_dir), -1, 1));

        cam_dir = if (behind > max_lag) raw_dir.lerp(eased, max_lag / behind).normalize() else eased;
    }

    cam_pos = if (attached) raw.eye else cam_focus.add(cam_dir.scale(length));

    if (!attached) cam_pos.y = @max(cam_pos.y, terrain.height(cam_pos.x, cam_pos.z) + 0.5);

    cam_time += dt;
    const narrow = if (attached) 0 else render.base_fov * speedfx.chase_narrow;
    const steady_chase = @import("race.zig").active and place == 0 and camera == .chase;
    const want_fov = if (steady_chase) -narrow else (if (boost_view) speedfx.boost_fov else 0) + speed_fov - narrow;

    fov_extra += fov_trim;
    fov_extra += (want_fov - fov_extra) * (1 - @exp(-dt * (if (nitro.snapping()) @as(f32, 60) else if (boost_view) @as(f32, 9) else 3)));

    if (cam_want < cam_reach) cam_reach = cam_want else cam_reach += (cam_want - cam_reach) * (1 - @exp(-dt * (if (nitro.snapping()) @as(f32, 22) else 3.7)));

    var out = raw;

    cam_roll += (roll_want - cam_roll) * @min(1, dt * 4);

    fov_trim = if (attached) 0 else @sin(cam_time * speedfx.shake_fov_rate) * cam_shake * speedfx.fov_wobble;
    fov_extra += fov_trim;
    fov_trim = -fov_trim;

    const roll = cam_roll + nitro.swayRoll() + (if (attached) 0 else @sin(cam_time * speedfx.shake_roll_rate + 0.7) * cam_shake * speedfx.shake_roll);

    if (@abs(roll) > 0.0005 and !attached) {
        const c = @cos(roll);
        const sn = @sin(roll);

        out.right = raw.right.scale(c).add(raw.up.scale(sn));
        out.up = raw.up.scale(c).sub(raw.right.scale(sn));
    }

    out.eye = cam_pos.add(.{ .x = @sin(cam_time * speedfx.shake_rate_x) * cam_shake * speedfx.shake_move, .y = @sin(cam_time * speedfx.shake_rate_y + 1.1) * cam_shake * speedfx.shake_move * 0.7, .z = @sin(cam_time * speedfx.shake_rate_z + 2.3) * cam_shake * speedfx.shake_move });

    last_eye = out.eye;

    return out;
}

pub fn hitVehicle(g: *const Game, origin: Vec3, dir: Vec3, limit: f32) ?Hit {
    return rayVehicles(g, origin, dir, limit, seat);
}

pub fn rayVehicles(g: *const Game, origin: Vec3, dir: Vec3, limit: f32, skip: ?usize) ?Hit {
    var best: ?Hit = null;
    var reach = limit;

    for (g.vehicles, 0..) |v, i| {
        if (!v.alive() or skip == i) continue;

        const s = v.spec();
        const f = v.forward();
        const r = v.right();
        const rel = origin.sub(v.pos);
        const o = [3]f32{ rel.dot(r), rel.y, rel.dot(f) };
        const d = [3]f32{ dir.dot(r), dir.y, dir.dot(f) };
        const lo = [3]f32{ -s.width * 0.5, 0.1, -s.length * 0.5 };
        const hi = [3]f32{ s.width * 0.5, s.height, s.length * 0.5 };
        var t0: f32 = 0;
        var t1: f32 = reach;
        var miss = false;

        for (0..3) |k| {
            if (@abs(d[k]) < 1e-6) {
                if (o[k] < lo[k] or o[k] > hi[k]) miss = true;

                continue;
            }

            var a = (lo[k] - o[k]) / d[k];
            var b = (hi[k] - o[k]) / d[k];

            if (a > b) std.mem.swap(f32, &a, &b);

            t0 = @max(t0, a);
            t1 = @min(t1, b);
        }

        if (miss or t0 > t1) continue;

        reach = t0;
        best = .{ .index = i, .t = t0 };
    }

    return best;
}

fn driverOf(i: usize) u8 {
    if (seat == i) return game_mod.you;

    return crews.pilotOf(.car, i) orelse shared.battle.nobody;
}

pub fn harm(g: *Game, i: usize, amount: f32, at: Vec3, who: u8) void {
    const was = arms.by;

    arms.by = who;
    defer arms.by = was;

    damage(g, i, amount, at);
}

pub fn damage(g: *Game, i: usize, amount: f32, at: Vec3) void {
    const v = &g.vehicles[i];

    if (!v.alive()) return;

    if (@import("battleonline.zig").strike(.{ .vehicle = @intCast(i) }, amount)) return;
    if ((seat != i and !arms.live()) or v.remote) return;
    if (amount < 1e5 and battle.warded(.{ .vehicle = @intCast(i) })) return;

    v.hp -= amount;
    v.since_hurt = 0;
    crews.hit(.car, i);

    const to = at.sub(g.player.center());

    if (seat == i) haptics.playFrom(.hurt, 0.3 + amount / 70, haptics.bearing(to.x, to.z, g.yaw) * 0.8);

    if (v.hp > 0) return;

    v.hp = 0;
    v.wreck = vehicle.wreck_time;

    const blast = v.center();

    if (seat == i) {
        @import("downcam.zig").mark(g, .{ .vehicle = @intCast(i) });
        haptics.play(.wreck, 1);
        exit(g);
        movement.launch(&g.player, v.right().scale(-4).add(.{ .y = 7 }));
        battle.wrecked(g, at);
    } else crews.downed(g, .car, i);

    g.explode(blast, 6, 90, 12);
    burstApart(g, i);
    v.speed = 0;
}

fn burstApart(g: *Game, i: usize) void {
    const v = &g.vehicles[i];
    const at = v.center();
    const size: f32 = if (v.twoWheeled()) 2.7 else 4.4;

    arms.shrink(g, at);
    arms.groundBlast(g, at.add(.{ .y = 0.5 }), size);
    @import("wreckparts.zig").scatter(g, i, 1);

    for ([_]f32{ 0.55, 1.7, 3.6 }, 0..) |wait, k| {
        if (k > 0 and v.twoWheeled()) break;

        boom.after(at.add(v.forward().scale((g.rand() - 0.5) * v.spec().length * 0.8)).add(.{ .y = 0.4 }), size * (0.3 + 0.2 * g.rand()), wait + 0.8 * g.rand());
    }
}

pub fn wreckRemote(g: *Game, i: usize) void {
    const v = &g.vehicles[i];

    if (!v.alive()) return;

    if (seat == i) {
        exit(g);
        movement.launch(&g.player, v.right().scale(-4).add(.{ .y = 7 }));
    }

    v.hp = 0;
    v.wreck = vehicle.wreck_time;
    v.speed = 0;
    v.occupied = false;
    v.remote = false;
    g.explosions.spawn(.{ .pos = v.center(), .radius = 6, .life = 1.8, .total = 1.8 });
    burstApart(g, i);
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    arms.splash(g, at, radius, amount);

    for (g.vehicles, 0..) |v, i| {
        if (!v.alive()) continue;

        const f = weapons.splashFalloff(v.center().distance(at), radius + v.spec().length * 0.3);

        if (f <= 0) continue;

        g.vehicles[i].vy += 3 * f;
        damage(g, i, amount * f * 1.4, at);
    }
}

pub fn absorb(g: *Game, amount: f32, from: Vec3) bool {
    if (arms.absorb(g, amount, from)) return true;

    const i = seat orelse return false;

    if (place > 0 or g.vehicles[i].twoWheeled()) return false;

    damage(g, i, amount, from);

    return seat != null;
}

pub fn start(g: *Game, index: usize) void {
    if (index >= g.vehicles.len) return;

    const v = g.vehicles[index];

    g.player.pos = v.pos.sub(v.right().scale(v.spec().width * 0.5 + 0.6));
    g.prev_pos = g.player.pos;
    g.yaw = v.yaw;
    g.pitch = followPitch();
    last_pitch = g.pitch;
    g.bots_off = true;

    if (vtest and std.c.getenv("DF_VYAW") != null) {
        const v2 = &g.vehicles[index];
        const off = std.fmt.parseFloat(f32, std.mem.sliceTo(std.c.getenv("DF_VYAW").?, 0)) catch 0;

        v2.yaw += off;
        vehicle.settle(v2, world.pieces);
        g.yaw = v2.yaw;
    } else if (vtest) {
        const r = terrain.runway;
        const v2 = &g.vehicles[index];

        v2.pos = .{ .x = r[0] - r[2] + 12, .y = terrain.height(r[0] - r[2] + 12, r[1]), .z = r[1] };
        v2.yaw = std.math.pi * 0.5;
        vehicle.settle(v2, world.pieces);
        g.player.pos = v2.pos.sub(v2.right().scale(2));
        g.prev_pos = g.player.pos;
        g.yaw = v2.yaw;
    }

    if (g.vehicles[index].alive()) board(g, index, @min(start_place, seats(g.vehicles[index]) - 1));

    if (std.c.getenv("DF_PILLION")) |t| {
        const look = std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch 0;
        const at = g.vehicles[index].pos;

        g.bots.items[0] = .{ .active = true, .remote = true, .riding = true, .seat = @intCast(index), .place = if (place == 0) 1 else 0, .look = look, .body = movement.Player.spawn(at), .prev = at };
    }
}

pub fn putAway(g: *Game) void {
    for (&g.vehicles, 0..) |*v, i| {
        v.* = vehicle.spawn(@intCast(i), .{ .y = -100 }, 0);
        v.wreck = 1e9;
    }
}

pub fn park(g: *Game) void {
    const spots = world.vehicle_spots;

    putAway(g);

    const listed: []const u8 = if (shared.maps.current()) |d| d.cars else &shared.maps.default_cars;
    const stress = stress_cars;

    if (stress) {
        for (0..g.vehicles.len) |i| {
            const fi: f32 = @floatFromInt(i / 2);
            const lane: f32 = if (i % 2 == 0) -4 else 4;

            _ = tryPark(g, i, .{ .x = -36 + fi * 10, .y = terrain.height(-36 + fi * 10, 54 + lane), .z = 54 + lane }, std.math.pi * 0.5, 1);
        }
    }

    for (0..g.vehicles.len) |i| {
        if (stress or std.mem.indexOfScalar(u8, listed, @intCast(i)) == null) continue;

        if (skip_bikes and vehicle.specs[i].class == .bike) continue;

        var tried: [256]bool = @splat(false);

        while (farthestSpot(g, spots, &tried)) |s| {
            tried[s] = true;

            if (tryPark(g, i, spots[s].pos, spots[s].yaw, 1)) break;
        }

        if (g.vehicles[i].wreck > 1e8) parkNearSpot(g, i, spots);
    }

    if (std.c.getenv("DF_PARKLOG") != null) {
        for (g.vehicles) |v| {
            if (v.wreck < 1e8) std.debug.print("park {s} at {d:.1} {d:.1} {d:.1} yaw {d:.2}\n", .{ v.spec().name, v.pos.x, v.pos.y, v.pos.z, v.yaw });
        }

        std.debug.print("park spots={d}\n", .{spots.len});
    }

    seat = null;
    place = 0;
    honking = @splat(false);
}

fn onRunway(p: Vec3) bool {
    const r = terrain.runway;
    const strip = if (shared.maps.current()) |d| d.runway != null else false;

    return strip and @abs(p.x - r[0]) < r[2] + 4 and @abs(p.z - r[1]) < r[3] + 4;
}

fn tryPark(g: *Game, i: usize, pos: Vec3, yaw: f32, steepest: f32) bool {
    if (onRunway(pos)) return false;

    const v = &g.vehicles[i];

    v.* = vehicle.spawn(@intCast(i), pos, yaw);
    vehicle.settle(v, world.pieces);

    if (@abs(v.pos.y - pos.y) < 1.2 and @abs(v.pitch) < steepest and @abs(v.roll) < steepest and clearOfProps(v.*) and free(v.*) and apart(g, i) and @import("air.zig").clearOf(v.pos, v.spec().length * 0.5 + 0.5)) {
        v.home = v.pos;

        return true;
    }

    v.* = vehicle.spawn(@intCast(i), .{ .y = -100 }, 0);
    v.wreck = 1e9;

    return false;
}

fn parkNearSpot(g: *Game, i: usize, spots: []const world.Spot) void {
    for ([_]f32{ 8, 12, 17, 23, 30 }) |reach| {
        var tried: [256]bool = @splat(false);

        while (farthestSpot(g, spots, &tried)) |s| {
            tried[s] = true;

            const spot = spots[s];

            for (0..8) |k| {
                const angle = spot.yaw + @as(f32, @floatFromInt(k)) * std.math.pi * 0.25;
                var pos = spot.pos.add(math.flatDir(angle).scale(reach));

                if (@max(@abs(pos.x), @abs(pos.z)) > terrain.play - 6) continue;

                pos.y = @max(terrain.height(pos.x, pos.z), spot.pos.y);

                for ([_]f32{ spot.yaw, angle, angle + std.math.pi * 0.5 }) |yaw| {
                    if (tryPark(g, i, pos, yaw, 0.2)) return;
                }
            }
        }
    }
}

fn farthestSpot(g: *const Game, spots: []const world.Spot, tried: *const [256]bool) ?usize {
    var best: ?usize = null;
    var best_gap: f32 = -1;

    for (spots[0..@min(spots.len, tried.len)], 0..) |spot, s| {
        if (tried[s]) continue;

        var gap: f32 = 1e9;

        for (g.vehicles) |v| {
            if (v.wreck < 1e8) gap = @min(gap, v.pos.sub(spot.pos).flatLength());
        }

        if (gap > best_gap) {
            best_gap = gap;
            best = s;
        }
    }

    return best;
}

fn apart(g: *const Game, i: usize) bool {
    const parked = g.vehicles[i];

    for (g.vehicles, 0..) |other, k| {
        if (k == i or other.wreck > 1e8) continue;

        if (other.pos.sub(parked.pos).flatLength() < (parked.spec().length + other.spec().length) * 0.5 + 1.5) return false;
    }

    return true;
}

pub fn clearOfProps(v: vehicle.Vehicle) bool {
    const s = v.spec();
    const reach = s.length * 0.5 + 0.4;

    for (world.placements) |p| {
        const info = shared.props.info(p.kind);

        if (info.group == .ground or info.group == .road) continue;

        if (info.max[1] * p.scale < 0.35) continue;

        const dx = p.pos.x - v.pos.x;
        const dz = p.pos.z - v.pos.z;
        const near = if (info.group == .tree) 0.8 else @max(@max(@abs(info.min[0]), info.max[0]), @max(@abs(info.min[2]), info.max[2])) * p.scale * 0.8;
        const lim = reach + near;

        if (dx * dx + dz * dz > lim * lim) continue;

        const fx = @sin(v.yaw);
        const fz = @cos(v.yaw);
        const along = dx * fx + dz * fz;
        const across = -dx * fz + dz * fx;

        if (@abs(along) < s.length * 0.5 + 0.3 + near and @abs(across) < s.width * 0.5 + 0.3 + near) return false;
    }

    return true;
}

fn free(parked: vehicle.Vehicle) bool {
    for ([_]f32{ 1, -1 }) |dir| {
        var v = parked;
        var t: usize = 0;

        while (t < 60) : (t += 1) vehicle.step(&v, .{ .throttle = dir }, world.pieces, movement.dt);

        if (v.pos.sub(parked.pos).flatLength() > 1.2) return true;
    }

    return false;
}
