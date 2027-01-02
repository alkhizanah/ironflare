const std = @import("std");
const pvs = @import("pvs.zig");
const ridgeline = @import("ridgeline.zig");
const track = @import("track.zig");
const bigground = @import("bigground.zig");
const deepwater = @import("deepwater.zig");
const neoncity = @import("neoncity.zig");
const farshore = @import("farshore.zig");
const camphills = @import("camphills.zig");
const isleforest = @import("isleforest.zig");
const isleturf = @import("isleturf.zig");
const raceside = @import("raceside.zig");
const trackside = @import("trackside.zig");
const occlude = @import("occlude.zig");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const gpuparts = @import("gpuparts.zig");
const mesh = @import("mesh.zig");
const ui = @import("ui.zig");
const game_mod = @import("game.zig");
const models_mod = @import("models.zig");
const gunart = @import("gunart.zig");
const propart = @import("propart.zig");
const cover = @import("cover.zig");
const soldier = @import("soldier.zig");
const fx_mod = @import("fx.zig");
const brawl = @import("brawl.zig");
const brawlart = @import("brawlart.zig");
const nitrofx = @import("nitrofx.zig");
const startlights = @import("startlights.zig");
const nitro = @import("nitro.zig");
const assets = @import("assets.zig");
const groundbake = @import("groundbake.zig");

var fx_state: ?fx_mod.Fx = null;
const vehicleart = @import("vehicleart.zig");
const buggy = @import("buggy.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const battle = @import("battle.zig");
const battlescope = @import("battlescope.zig");
const parachute = @import("parachute.zig");
const arms_mod = @import("arms.zig");
const dronemode = @import("dronemode.zig");
const feel = @import("feel.zig");
const parry = @import("parry.zig");
const racket = @import("racket.zig");
const tennis = @import("tennis.zig");
const swordgrip = @import("swordgrip.zig");
const swordmode = @import("swordmode.zig");
const reload = @import("reload.zig");
const energy = @import("energy.zig");
const sniper = @import("sniper.zig");
const brawlpose = @import("brawlpose.zig");
const settings = @import("settings.zig");
const profile = @import("profile.zig");
const vmhands = @import("vmhands.zig");
const vmkick = @import("kick.zig");
const aimdebug = @import("aimdebug.zig");
const thirdcam = @import("thirdcam.zig");
const jumppadart = @import("jumppadart.zig");
const courtfx = @import("courtfx.zig");

const math = shared.math;
const map = shared.map;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const View = game_mod.View;
const Models = models_mod.Models;

pub var base_fov: f32 = 80;
pub var third_orbit: ?f32 = null;
pub var self_turn: f32 = 0;

fn thirdView(v: View) View {
    var out = v;

    out.eye = v.eye.add(v.shoulder);

    return out;
}

fn headMotion(g: *const Game) feel.Camera {
    if (driving.driving() or air.flying() or dronemode.active) return .{};

    return feel.camera(g.feel, g.bob, settings.head_bob, !g.racing and !g.player.jetpack);
}

pub fn camera(g: *const Game, v: View) rl.Camera3D {
    const c = headMotion(g);
    const away = v.shoulder_distance;
    const eye = v.eye.add(if (away > 0) v.shoulder else v.up.scale(c.y));
    const close: f32 = if (g.racing) brawl.push else 0;
    const car = g.vehicles[shared.race.player_slot];
    const spot = brawl.focus.add(car.forward().scale(-1.9)).add(.{ .y = 1.85 }).add(brawl.outer.scale(0.55));
    var from = if (close > 0.001) eye.lerp(spot, close * 0.9) else eye;
    var at = if (close > 0.001) eye.add(v.forward.scale(brawl.focus.distance(eye))).lerp(brawl.focus, close * 0.9) else eye.add(v.forward);

    if (third_orbit) |turn| {
        if (away > 0) {
            const swung = rotate(v.shoulder.normalize(), v.up, turn);

            from = v.eye.add(swung.scale(3.4));
            at = v.eye.add(.{ .y = -0.6 });
        }
    }

    const aspect = @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(rl.GetScreenHeight(), 1)));
    const lens = base_fov + (thirdcam.fovy(v.shoulder_width, base_fov, aspect, v.shoulder_wide) - base_fov) * v.shoulder_frame;

    return .{
        .position = v3(from),
        .target = v3(at),
        .up = v3(rotate(v.up, v.forward, c.roll * (if (away > 0) @as(f32, 0.35) else 1))),
        .fovy = battlescope.fovy(g, (lens + driving.fov_extra + driving.fov_widen + v.shoulder_fov - close * 12) / g.zoom()),
        .projection = rl.CAMERA_PERSPECTIVE,
    };
}

fn v3(a: Vec3) rl.Vector3 {
    return .{ .x = a.x, .y = a.y, .z = a.z };
}

fn rotate(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn rotateBasis(b: Basis, axis: Vec3, angle: f32) Basis {
    return .{ .x = rotate(b.x, axis, angle), .y = rotate(b.y, axis, angle), .z = rotate(b.z, axis, angle) };
}

const Pose = struct {
    origin: Vec3,
    basis: Basis,
};

fn sightHeight(spec: weapons.Spec) f32 {
    return switch (spec.look.optic) {
        .iron => 0.012,
        .dot, .holo => 0.05,
        .scope2 => 0.06,
        .scope4, .scope8, .scope12 => 0.07,
    };
}

fn adsDrop(spec: weapons.Spec, top: ?f32) f32 {
    const sight = sightHeight(spec);

    if (top) |t| return -(t + sight) + ads_lift;

    return -(0.035 + sight);
}

fn easeInOut(t: f32) f32 {
    const k = math.clamp01(t);

    return k * k * (3 - 2 * k);
}

fn turnedTo(way: Vec3, axis: Vec3) Vec3 {
    return way.sub(axis.scale(way.dot(axis))).normalize();
}

fn racketPose(g: *const Game, v: View) Pose {
    const held = racket.grip(g, gfx.sceneLens(scene_fovy), gfx.vmLens());
    const drop: Vec3 = .{ .y = -g.arsenal.switching * 0.8 };
    const b = (racket.Grip{ .hand = held.hand, .blade = fromView(v, held.blade), .face = fromView(v, held.face) }).basis();

    const back = tennis.state.hit_way.scale(-0.35 * tennis.giveOf(game_mod.you).frame);

    return .{ .origin = v.eye.add(fromView(v, held.hand.add(drop))).add(back), .basis = racket.given(b, game_mod.you) };
}

const grip_setback: f32 = 0.055;

var carry: swordgrip.Carry = .{};
var carry_time: f32 = 0;

fn swordPose(g: *const Game, v: View) Pose {
    const weapon = g.arsenal.current().weapon;

    if (racket.used(weapon)) return racketPose(g, v);

    const m = g.melee_state;
    const gone = g.time - carry_time;

    carry_time = g.time;

    if (gone < 0 or gone > 0.25) carry.live = false;

    const held = carry.step(.{
        .knife = weapon == weapons.knife,
        .sprint = g.feel.sprint,
        .arc = if (m.kind == .none) null else m.arc,
        .progress = m.progress(),
        .stagger = if (m.kind == .none) m.stagger else 0,
        .block = m.block,
        .hold = if (m.holding) m.hold else -1,
        .charge = m.charging(),
    }, std.math.clamp(gone, 0, 0.05));
    const frame = swordgrip.Frame.of(v);
    const z = frame.out(held.axis).neg();
    const held_arm = swordgrip.single(frame, frame.at(held.at), z.neg());
    const x = rotate(held_arm.basis.x, z, -held.flat);
    const basis: Basis = .{ .x = x, .y = z.cross(x), .z = z };
    const tremble = if (m.holding and m.kind == .none and m.charging() >= 1) @sin(g.time * 70) * 0.004 else 0;
    const drop = g.arsenal.switching * 0.8;
    const grasp: Vec3 = if (vmhands.haft(weapon)) |h| h.at.add(.{ .z = -grip_setback }) else .{};

    return .{
        .origin = frame.at(held.at.add(.{ .x = tremble, .y = -drop })).sub(local(.{ .origin = .{}, .basis = basis }, grasp)),
        .basis = basis,
    };
}

fn gunPose(g: *const Game, v: View, top: ?f32, art: gunart.Art, rp: ?reload.Pose) ?Pose {
    if (g.dead > 0) return null;

    head_rise = if (v.shoulder_distance > 0) 0 else headMotion(g).y;

    const spec = g.arsenal.spec();

    if (racket.used(g.arsenal.current().weapon)) {
        const held = racketPose(g, v);
        const loose = feel.Offset.mix(.{}, feel.gun(g.feel, g.bob, sprintCarry(spec)), animation_intensity * racket.loose() * 0.6);

        return moved(held, v, loose, held.origin);
    }

    const hold = if (art.stock != null) vmhands.adjusted(g.arsenal.current().weapon) else null;
    const grip = if (hold) |h| h.grip else gripOf(art, spec);
    const hip = if (spec.class == .special) 1 else 1 - g.ads;
    const rest = if (spec.class == .melee) swordPose(g, v) else if (art.stock) |stock| shoulderRest(g, v, top, stock, short_shift.scale(shortness(art)).add(longShift(hold, stock)).add(if (hold) |h| h.hip_shift else .{})) else converge(restPose(g, v, top, g.ads), v, grip, muzzleOf(art, spec), hip);
    const posed = aimedHold(rest, v, art, spec, grip, hip);
    var off = feel.Offset.mix(.{}, feel.gun(g.feel, g.bob, sprintCarry(spec)), animation_intensity);

    // Apply developer offsets after visual muzzle convergence so each axis can be tuned independently.
    off.rise += vm_rotation.x * hip;
    off.tip += vm_rotation.y * hip;
    off.cant += vm_rotation.z * hip;

    if (rp) |p| {
        const open = hip * easeInOut(math.clamp01(@abs(p.gun.cant) / 0.45));

        off = off.add(p.gun);

        if (art.stock != null) {
            const sunk = if (hold) |h| @min(h.hip_shift.y, 0) else 0;

            off = off.add(load_room.scaled(open));
            off.y -= 1.4 * sunk * open;
        } else if (spec.class == .pistol) off = off.add(pistol_flank.scaled(-open));
    }

    if (g.arsenal.switching > 0) off = off.add(draw_tilt.scaled(easeInOut(g.arsenal.switching / draw_time)));

    off = off.add(parry.swat(g));

    if (tossPhase(g)) |t| off = off.add(toss_dip.scaled(@sin(t * std.math.pi)));

    return tuckHands(g, v, art, moved(posed, v, off, local(posed, grip)), rp);
}

fn aimedHold(rest: Pose, v: View, art: gunart.Art, spec: weapons.Spec, grip: Vec3, hip: f32) Pose {
    const flank: feel.Offset = if (art.stock != null) long_flank else switch (spec.class) {
        .pistol => pistol_flank,
        .melee, .special => return rest,
        else => heavy_flank,
    };

    return converge(moved(rest, v, flank.scaled(hip), local(rest, grip)), v, grip, muzzleOf(art, spec), hip);
}

const draw_time: f32 = 0.32;
const draw_tilt: feel.Offset = .{ .rise = -0.5, .cant = 0.3 };
const toss_dip: feel.Offset = .{ .x = 0.03, .y = -0.03, .rise = -0.08, .cant = -0.22 };
const toss_time: f32 = 0.4;
const toss_back: f32 = 0.66;
const cuff_soft: f32 = 0.01;
const cuff_spare: f32 = 0.01;
const aim_slide_max: f32 = 0.09;

fn tossPhase(g: *const Game) ?f32 {
    const t = (weapons.grenade.interval - g.arsenal.throw_cd) / toss_time;

    return if (g.arsenal.throw_cd > 0 and t >= 0 and t < 0.999) t else null;
}

fn past(shown: f32, rate: f32) f32 {
    if (shown <= 0) return 0;

    return if (rate > 0.05) shown / rate else 1e3;
}

fn cuffShown(v: View, hand: Hand, way: Vec3) f32 {
    const cuff = switch (hand.shape) {
        .pistol_r, .cup_l => pistolRim(v, hand),
        else => vmhands.rim(hand.shape),
    };
    const axis = hand.at.basis.x.scale(cuff.axis.x).add(hand.at.basis.y.scale(cuff.axis.y)).add(hand.at.basis.z.scale(cuff.axis.z));
    const at = local(hand.at, cuff.at).sub(v.eye).sub(v.up.scale(head_rise));
    const lens = gfx.vmLens();
    const floor = v.up.add(v.forward.scale((1 + lens.sy) / lens.ky));
    const wall = v.forward.scale((1 - lens.sx) / lens.kx).sub(v.right);
    var least: f32 = 1e3;

    for ([_]Vec3{ floor, wall }) |edge| {
        const rim = edge.sub(axis.scale(edge.dot(axis))).length() * vmhands.rim_radius;

        least = @min(least, past(at.dot(edge) + rim + cuff_spare, -way.dot(edge)));
    }

    return least;
}

fn eased(d: f32) f32 {
    if (d <= -cuff_soft) return 0;

    return if (d < cuff_soft) (d + cuff_soft) * (d + cuff_soft) / (4 * cuff_soft) else d;
}

fn tuckHands(g: *const Game, v: View, art: gunart.Art, pose: Pose, rp: ?reload.Pose) Pose {
    guard_slide = 0;
    grip_sink = 0;

    const weapon = g.arsenal.current().weapon;
    const spec = weapons.specs[weapon];
    const sockets = handLocals(art, spec, weapon);
    const stocked: f32 = if (art.stock != null) 1 - g.ads else 0;
    const kind = if (rp != null and g.arsenal.reloading <= 0 and force_reload == null) reload.Kind.bolt else reload.kind(spec, art.mag != null);
    const hands = handsOn(spec, weapon, pose, sockets.grip, sockets.fore, stocked);
    const carried = if (rp) |p| reloadHand(v, pose, art, weapon, p, kind) else null;
    var left: ?Hand = if (carried) |c| c.hand else hands.left;

    if (kind == .rocket and art.mag != null) {
        if (rocketGrab(pose, art, spec, rp)) |grab| {
            if (left) |*l| l.at.origin = l.at.origin.lerp(grab.at, grab.k);
        }
    }

    if (spec.class == .melee and !racket.used(weapon)) return pose;

    if (spec.class == .melee) {
        const way = v.right.scale(0.5).sub(v.up.scale(0.87));

        return .{ .origin = pose.origin.add(way.scale(eased(cuffShown(v, hands.right, way)))), .basis = pose.basis };
    }

    const down = v.up.neg();
    const back = v.forward.neg();
    const first = down.scale(tuckBy(v, hands.right, left, down) * (1 - g.ads));
    const drop = if (spec.class == .pistol) first.add(down.scale(tuckBy(v, .{ .shape = hands.right.shape, .at = shifted(hands.right.at, first) }, if (left) |l| .{ .shape = l.shape, .at = shifted(l.at, first) } else null, down) * (1 - g.ads))) else first;
    const right: Hand = .{ .shape = hands.right.shape, .at = shifted(hands.right.at, drop) };
    const fore: ?Hand = if (left) |l| .{ .shape = l.shape, .at = shifted(l.at, drop) } else null;

    if (scope_eyepiece != null) {
        guard_slide = if (fore) |l| @min(eased(cuffShown(v, l, back)), guard_slide_max) * @min(1, g.ads * 6) else 0;
        grip_sink = if (spec.class == .pistol) 0 else @min(eased(cuffShown(v, right, down)), grip_sink_max);

        return shifted(pose, drop);
    }

    return shifted(pose, drop.add(back.scale(@min(tuckBy(v, right, fore, back), aim_slide_max) * @min(1, g.ads * 6))));
}

const guard_slide_max: f32 = 0.16;
const grip_sink_max: f32 = 0.04;
var guard_slide: f32 = 0;
var grip_sink: f32 = 0;
var head_rise: f32 = 0;
var fore_drop: f32 = 0;

fn shifted(pose: Pose, by: Vec3) Pose {
    return .{ .origin = pose.origin.add(by), .basis = pose.basis };
}

fn tuckBy(v: View, right: Hand, left: ?Hand, way: Vec3) f32 {
    const most = eased(cuffShown(v, right, way));

    return if (left) |l| @max(most, eased(cuffShown(v, l, way))) else most;
}

fn sprintCarry(spec: weapons.Spec) feel.Carry {
    return switch (spec.class) {
        .melee => feel.tuning.carry_blade,
        .pistol => feel.tuning.carry_hand,
        else => feel.tuning.carry_long,
    };
}

pub const converge_at: f32 = 30;

fn kv(a: Vec3) vmkick.V3 {
    return .{ a.x, a.y, a.z };
}

fn vk(a: vmkick.V3) Vec3 {
    return .{ .x = a[0], .y = a[1], .z = a[2] };
}

fn aimTarget(v: View) Vec3 {
    const at = vmkick.aimPoint(gfx.vmLens(), converge_at);

    return v.eye.add(v.right.scale(at[0])).add(v.up.scale(at[1])).add(v.forward.scale(at[2]));
}

pub var toe_in = true;

fn converge(p: Pose, v: View, grip: Vec3, muzzle: Vec3, weight: f32) Pose {
    if (weight <= 0.001 or !toe_in) return p;

    const target = kv(aimTarget(v));
    const pivot = local(p, grip);
    var full = p;

    for (0..vmkick.toe_passes) |_| {
        const turn = vmkick.toeIn(kv(local(full, muzzle)), kv(full.basis.z.neg()), target);

        full = spin(full, pivot, vk(turn.axis), turn.angle);
    }

    if (weight >= 0.999) return full;

    const turn = vmkick.toeIn(.{ 0, 0, 0 }, kv(p.basis.z.neg()), kv(full.basis.z.neg()));

    return spin(p, pivot, vk(turn.axis), turn.angle * weight);
}

pub fn muzzleOf(art: gunart.Art, spec: weapons.Spec) Vec3 {
    const box = gunBox(art, spec);

    if (spec.class == .launcher) {
        if (art.mag) |m| return .{ .y = m.seat.y, .z = m.seat.z };
    }

    return art.muzzle orelse .{ .y = (box.min.y + box.max.y) * 0.5, .z = box.min.z };
}

fn barrelDebug(v: View, pose: Pose, muzzle: Vec3) void {
    const lens = gfx.vmLens();
    const at = local(pose, muzzle);
    const far = at.add(pose.basis.z.neg().scale(converge_at));
    const a = at.sub(v.eye);
    const b = far.sub(v.eye);

    aimdebug.barrel(vmkick.screen(lens, .{ a.dot(v.right), a.dot(v.up), a.dot(v.forward) }), vmkick.screen(lens, .{ b.dot(v.right), b.dot(v.up), b.dot(v.forward) }));
}

fn moved(p: Pose, v: View, o: feel.Offset, pivot: Vec3) Pose {
    var out = p;

    out = spin(out, pivot, out.basis.z, o.cant);
    out = spin(out, pivot, out.basis.y, o.tip);
    out = spin(out, pivot, out.basis.x, o.rise);
    out = spin(out, v.eye, v.right, o.pitch);
    out = spin(out, v.eye, v.up, o.yaw);
    out = spin(out, v.eye, v.forward, o.roll);
    out.origin = out.origin.add(v.right.scale(o.x)).add(v.up.scale(o.y)).add(v.forward.scale(o.z));

    return out;
}

fn spin(p: Pose, pivot: Vec3, axis: Vec3, angle: f32) Pose {
    if (angle == 0) return p;

    return .{ .origin = pivot.add(rotate(p.origin.sub(pivot), axis, angle)), .basis = rotateBasis(p.basis, axis, angle) };
}

fn local(p: Pose, at: Vec3) Vec3 {
    return p.origin.add(p.basis.x.scale(at.x)).add(p.basis.y.scale(at.y)).add(p.basis.z.scale(at.z));
}

fn gunBox(art: gunart.Art, spec: weapons.Spec) rl.BoundingBox {
    return art.box orelse .{ .min = .{ .x = -0.02, .y = art.bottom, .z = -spec.reach() }, .max = .{ .x = 0.02, .y = art.top, .z = 0.05 } };
}

fn gripOf(art: gunart.Art, spec: weapons.Spec) Vec3 {
    if (art.hand) |h| return h;

    const box = gunBox(art, spec);
    const len = box.max.z - box.min.z;

    return switch (spec.class) {
        .pistol => .{ .y = box.min.y * 0.4, .z = box.max.z - len * 0.25 },
        .melee => .{},
        else => .{ .y = box.min.y * 0.28, .z = box.max.z - len * 0.3 },
    };
}

pub const Held = struct { origin: Vec3, basis: Basis, muzzle: Vec3 };

pub fn raceScale(weapon: u8) f32 {
    return if (weapons.specs[weapon].fire == .rocket) 1.25 else 1;
}

pub fn heldGun(arts: *const [weapons.count]gunart.Art, weapon: u8, hand: Vec3, dir: Vec3) Held {
    const spec = weapons.specs[weapon];
    const art = arts[weapon];
    const box = gunBox(art, spec);
    var grip = gripOf(art, spec);

    if (spec.class == .launcher) grip.y = box.min.y * 0.92;

    const basis = Basis.facing(dir);
    const size = raceScale(weapon);
    const origin = hand.sub(basis.y.scale(grip.y * size)).sub(basis.z.scale(grip.z * size));
    var mouth: Vec3 = .{ .y = (box.min.y + box.max.y) * 0.5, .z = box.min.z };

    if (spec.class == .launcher) {
        if (art.mag) |m| mouth = .{ .y = m.seat.y, .z = m.seat.z };
    }

    return .{ .origin = origin, .basis = basis, .muzzle = local(.{ .origin = origin, .basis = basis }, mouth.scale(size)) };
}

pub const Mounted = struct { held: Held, grip: Vec3, support: Vec3 };

const launcher_grip_at: f32 = 0.44;
const launcher_support_at: f32 = 0.55;
const launcher_grip_drop: f32 = 0.09;
const shoulder_lift = [_]f32{ 0.038, 0.064, 0.054, 0.048, 0.048, 0.048, 0.064, 0.048, 0.062, 0.064 };
const shoulder_out: f32 = 0.08;
const shoulder_rest: f32 = 0.31;

pub fn shoulderGun(arts: *const [weapons.count]gunart.Art, weapon: u8, look: usize, shoulder: Vec3, outward: Vec3, dir: Vec3) Mounted {
    const spec = weapons.specs[weapon];
    const art = arts[weapon];
    const box = gunBox(art, spec);
    const size = raceScale(weapon);
    const bore: f32 = if (art.mag) |m| m.seat.y else (box.min.y + box.max.y) * 0.5;
    const mouth: f32 = if (art.mag) |m| m.seat.z else box.min.z;
    const grip: Vec3 = .{ .y = bore - launcher_grip_drop, .z = box.max.z - (box.max.z - box.min.z) * launcher_grip_at };
    const basis = Basis.facing(dir);
    const rest = shoulder.add(basis.y.scale(shoulder_lift[look % shoulder_lift.len])).add(outward.scale(shoulder_out));
    const origin = rest.sub(basis.y.scale(bore * size)).sub(basis.z.scale((box.max.z - (box.max.z - box.min.z) * shoulder_rest) * size));
    const pose: Pose = .{ .origin = origin, .basis = basis };

    return .{ .held = .{ .origin = origin, .basis = basis, .muzzle = local(pose, (Vec3{ .y = bore, .z = mouth }).scale(size)) }, .grip = local(pose, grip.scale(size)), .support = local(pose, (Vec3{ .y = grip.y + 0.02, .z = box.max.z - (box.max.z - box.min.z) * launcher_support_at }).scale(size)) };
}

pub fn foregripLocal(arts: *const [weapons.count]gunart.Art, weapon: u8) Vec3 {
    const spec = weapons.specs[weapon];
    const box = gunBox(arts[weapon], spec);
    const len = box.max.z - box.min.z;
    const low = box.min.y;
    return switch (spec.class) {
        .pistol => .{ .x = -0.025, .y = low * 0.55, .z = box.max.z - len * 0.32 },
        else => .{ .x = -0.01, .y = low * 0.04, .z = box.min.z + len * 0.3 },
    };
}

pub fn gripLocal(arts: *const [weapons.count]gunart.Art, weapon: u8) Vec3 {
    const spec = weapons.specs[weapon];
    const art = arts[weapon];
    var grip = gripOf(art, spec);

    if (spec.class == .launcher) grip.y = gunBox(art, spec).min.y * 0.92;

    return grip;
}

pub const CarrySockets = struct {
    right: Vec3,
    left: Vec3,
    right_palm: vmhands.Palm,
    left_palm: vmhands.Palm,
    upright: bool,
    stock: ?Vec3,
    sight: Vec3,
};

const palm_seat: Vec3 = .{ .y = -0.055, .z = 0.02 };
const palm_lift: f32 = 0.52;

fn carryPalm(hand: vmhands.Pose, rake: f32) vmhands.Palm {
    const palm = vmhands.palm(hand);
    return .{ .fingers = rotate(palm.fingers, Basis.world.x, rake), .thumb = rotate(palm.thumb, Basis.world.x, rake) };
}

pub fn carrySockets(arts: *const [weapons.count]gunart.Art, weapon: u8) CarrySockets {
    const class = weapons.specs[weapon].class;
    const hold = vmhands.adjusted(weapon);
    const tweak = vmhands.adjustments[weapon];
    const grip = if (hold) |h| h.grip else gripLocal(arts, weapon).add(tweak.grip);
    const fore = if (hold) |h| h.fore else foregripLocal(arts, weapon).add(tweak.fore);
    const h = hold orelse vmhands.Hold{ .grip = grip, .fore = fore, .rake = vmhands.model_rake + tweak.rake, .fore_rake = vmhands.model_rake + tweak.fore_rake };
    const right: vmhands.Pose = switch (class) {
        .melee => .fist_r,
        .launcher => .grip_low_r,
        else => .grip_r,
    };
    const left: vmhands.Pose = switch (class) {
        .pistol => .cup_l,
        .launcher => .guard_l,
        else => if (h.vertical) .vgrip_l else h.support,
    };
    const rake = vmhands.model_rake - h.rake;
    const fore_rake = if (class == .pistol) rake else vmhands.model_rake - h.fore_rake;
    const front = switch (class) {
        .pistol => grip,
        .launcher => fore.add(.{ .x = -0.015, .y = -0.025 }),
        else => fore,
    };
    const clearance: Vec3 = if (left == .guard_l or left == .guard_liner) .{ .x = -0.003, .y = -0.005 } else .{};

    const seat: Vec3 = if (right == .fist_r) .{} else palm_seat;
    const lift: f32 = if (right == .fist_r) 0 else palm_lift;

    return .{
        .right = grip.add(rotate(vmhands.wrist(right).add(seat), Basis.world.x, rake)),
        .left = front.add(rotate(vmhands.wrist(left).add(clearance), Basis.world.x, fore_rake)),
        .right_palm = carryPalm(right, rake + lift),
        .left_palm = carryPalm(left, fore_rake),
        .upright = h.vertical or class == .pistol,
        .stock = arts[weapon].stock,
        .sight = sightLine(arts[weapon]),
    };
}

fn sightLine(art: gunart.Art) Vec3 {
    if (art.irons) |irons| return irons.rear;

    if (art.optic) |o| if (o.kind != gunart.none) return .{ .y = o.eye, .z = gunart.eyepiece(o) };

    return .{ .y = art.top, .z = if (art.box) |box| box.max.z * 0.3 else 0 };
}

pub const CarryReload = struct { hand: Vec3, weight: f32 };

pub fn carryReload(g: *const Game, art: gunart.Art) ?CarryReload {
    const a = g.arsenal;
    const t = g.feel.reloadPhase(a.reloading) orelse return null;
    const spec = a.spec();
    const kind = reload.kind(spec, art.mag != null);
    const p = cellPose(a.current().weapon, art, t) orelse reload.sample(kind, t, g.feel.reload_empty, spec.mag -| a.current().mag);
    const hand = reloadAnchor(kind, art, spec).add(p.item).add(.{ .x = -0.047, .y = -0.039, .z = 0.026 });

    return .{ .hand = hand, .weight = p.hand };
}

pub fn othersReload(weapon: u8, art: gunart.Art, t: f32) CarryReload {
    const spec = weapons.specs[weapon];
    const kind = reload.kind(spec, art.mag != null);
    const p = cellPose(weapon, art, t) orelse reload.sample(kind, t, false, spec.mag);
    const hand = reloadAnchor(kind, art, spec).add(p.item).add(.{ .x = -0.047, .y = -0.039, .z = 0.026 });

    return .{ .hand = hand, .weight = p.hand };
}

pub fn seatedGun(arts: *const [weapons.count]gunart.Art, weapon: u8, hand: Vec3, basis: Basis) Held {
    const grip = gripLocal(arts, weapon).scale(raceScale(weapon));

    return .{ .origin = hand.sub(basis.y.scale(grip.y)).sub(basis.z.scale(grip.z)), .basis = basis, .muzzle = hand };
}

pub fn seatedOffset(o: feel.Offset, shouldered: bool) feel.Offset {
    var out = o;

    if (shouldered) {
        out.x = 0;
        out.y *= 0.15;
        out.z *= 0.25;
        out.tip = 0.3 * std.math.clamp(o.rise / 0.38, 0, 1);
        out.rise *= 0.55;

        return out;
    }

    out.x *= 0.7;
    out.y *= 0.7;
    out.z *= 0.7;

    return out;
}

pub fn offsetGun(held: Held, pivot: Vec3, forward: Vec3, o: feel.Offset) Held {
    const ahead = forward.normalize();
    const right = ahead.cross(.{ .y = 1 }).normalize();
    const view: View = .{ .eye = pivot.sub(ahead.scale(0.3)), .forward = ahead, .right = right, .up = right.cross(ahead), .muzzle = .{} };
    const out = moved(.{ .origin = held.origin, .basis = held.basis }, view, o, pivot);

    return .{ .origin = out.origin, .basis = out.basis, .muzzle = held.muzzle };
}

pub fn reloadSpot(arts: *const [weapons.count]gunart.Art, weapon: u8, held: Held, kind: reload.Kind, p: reload.Pose) Vec3 {
    const art = arts[weapon];

    return local(.{ .origin = held.origin, .basis = held.basis }, reloadAnchor(kind, art, weapons.specs[weapon]).add(p.item).scale(raceScale(weapon)));
}

pub fn reloadPalm(arts: *const [weapons.count]gunart.Art, weapon: u8, held: Held, kind: reload.Kind, p: reload.Pose) Vec3 {
    const item = reloadSpot(arts, weapon, held, kind, p);

    return switch (kind) {
        .rocket => if (arts[weapon].mag != null) item.add(held.basis.z.scale(0.06)).add(held.basis.y.scale(-0.035)) else item.add(held.basis.z.scale(0.2 * rocket_scale)).add(held.basis.y.scale(-0.035)),
        .bolt, .single => item,
        else => item.add(held.basis.y.scale(-0.045)),
    };
}

// Keep a separate magazine, rocket or preview weapon on the same material
// path as the gun it belongs to. Nested calls share the active texture state.
fn beginEquipment(r: *gfx.Renderer, near: bool) bool {
    if (!near or r.phase != .main or r.gun_mr) return false;
    r.gunMaps(true);
    return true;
}

pub fn drawEquipment(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix, near: bool) void {
    const maps = beginEquipment(r, near);
    defer if (maps) r.gunMaps(false);
    r.drawAuthoredModel(model, transform);
}

pub fn drawReloadGun(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, weapon: u8, held: Held, kind: reload.Kind, p: reload.Pose, near: bool) void {
    const art = arts[weapon];
    const size = raceScale(weapon);

    if (!near) return drawGunBare(r, models, arts, weapon, held.origin, held.basis, size, false);

    const maps = beginEquipment(r, true);
    defer if (maps) r.gunMaps(false);
    const pose: Pose = .{ .origin = held.origin, .basis = held.basis };
    const split = if (kind == .single) art.bolt else if (kind == .mag or kind == .pistol or kind == .rocket) art.mag else null;
    const seated = kind == .rocket and reload.rocketSeated(p);

    if (split == null or seated) {
        drawArt(r, models, art, art.body, weapon, held.origin, held.basis, size);
    } else if (split) |part| {
        const moved_by: Vec3 = if (kind == .single) .{ .z = p.slide } else p.item;

        drawArt(r, models, art, part.frame, weapon, held.origin, held.basis, size);

        if (kind != .rocket or p.hand > 0.35) r.drawAuthoredModel(part.part, mesh.transform(local(pose, moved_by.scale(size)), held.basis, size));
    }

    const item = reloadSpot(arts, weapon, held, kind, p);

    if (kind == .rocket and art.mag == null and p.hand > 0.35) r.draw(models.rocket, mesh.transform(item, held.basis, rocket_scale), false);

    if (kind == .shells and p.hand > 0.5) r.draw(models.rocket, mesh.transform(item, held.basis, shell_scale), false);

    if (kind == .single and p.round > 0.5) r.draw(models.rocket, mesh.transform(item.add(held.basis.z.scale(-0.06)).add(held.basis.y.scale(0.012)), held.basis, round_scale), false);
}

pub fn drawLoaded(r: *gfx.Renderer, arts: *const [weapons.count]gunart.Art, weapon: u8, origin: Vec3, basis: Basis, s: f32) void {
    if (weapons.specs[weapon].fire != .rocket) return;

    if (arts[weapon].mag) |m| drawEquipment(r, m.part, mesh.transform(origin, basis, s), gfx.pixelSize(origin, s) >= gunart.near_pixels);
}

pub fn shownScale(weapon: u8) f32 {
    return switch (weapons.specs[weapon].class) {
        .pistol, .melee => 1,
        else => 0.7,
    };
}

pub fn gripDepth(arts: *const [weapons.count]gunart.Art, weapon: u8) f32 {
    const spec = weapons.specs[weapon];

    return -gripOf(arts[weapon], spec).z;
}

fn cellPose(weapon: u8, art: gunart.Art, t: f32) ?reload.Pose {
    if (energy.of(weapon) == null) return null;

    return reload.fluid(reload.kind(weapons.specs[weapon], art.mag != null), t, art.mag != null);
}

fn reloadPose(g: *const Game, art: gunart.Art) ?reload.Pose {
    const a = g.arsenal;
    const spec = a.spec();

    const long = spec.class == .sniper;

    if (force_reload) |t| return if (cellPose(a.current().weapon, art, t)) |p| p else if (long) reload.tilted(t) else reload.sample(reload.kind(spec, art.mag != null), t, false, spec.mag);

    if (g.feel.reloadPhase(a.reloading)) |t| {
        if (cellPose(a.current().weapon, art, t)) |p| return p;
        if (long) return reload.tilted(t);

        const missing = spec.mag -| a.current().mag;

        return reload.sample(reload.kind(spec, art.mag != null), t, g.feel.reload_empty, missing);
    }

    if (!reload.boltAction(spec) or weapons.singleShot(spec) or a.reloading > 0) return null;

    const since = g.sinceShot() orelse return null;
    var p = reload.sample(.bolt, sniper.boltPhase(since) orelse return null, false, 0);

    p.gun = feel.Offset.mix(.{}, p.gun, 1 - g.ads);
    p.hand *= 1 - g.ads;

    return p;
}

// The hip lens sits behind the shoulder plane. Moving the two shoulder
// anchors together preserves reach while reducing near-hand foreshortening.
const eye_relief: f32 = 0.056;
const fps_shoulder: Vec3 = .{ .x = 0.171, .y = -0.146, .z = -0.054 + eye_relief };
const long_flank: feel.Offset = .{ .cant = -0.25 };
const load_room: feel.Offset = .{ .x = -0.05, .y = -0.115, .z = 0.05, .tip = -0.12, .cant = 0.22 };
const pistol_flank: feel.Offset = .{ .cant = -0.13 };
const heavy_flank: feel.Offset = .{ .cant = -0.2 };
const short_shift: Vec3 = .{ .x = -0.05, .y = 0.035, .z = 0.055 };
const support_reach: f32 = 0.515;

fn shortness(art: gunart.Art) f32 {
    const box = art.box orelse return 0;

    return math.clamp01((0.8 - (box.max.z - box.min.z)) / 0.35);
}

fn longShift(hold: ?vmhands.Hold, stock: Vec3) Vec3 {
    const h = hold orelse return .{};
    const reach = stock.z - h.fore.z - h.fps_fore_setback;

    return .{ .y = -h.tuck, .z = -std.math.clamp(reach - support_reach, 0, 0.09) };
}

fn fromView(v: View, p: Vec3) Vec3 {
    return v.right.scale(p.x).add(v.up.scale(p.y)).add(v.forward.scale(p.z));
}

fn shoulderRest(g: *const Game, v: View, top: ?f32, stock: Vec3, shift: Vec3) Pose {
    const a = g.arsenal;
    // The recoil pad sits at the firing shoulder. The bore rises from that
    // contact toward the cheek line, with a slight inward angle across the view.
    var basis: Basis = .{ .x = v.right, .y = v.up, .z = v.forward.neg() };
    basis = rotateBasis(basis, v.up, 0.034);
    basis = rotateBasis(basis, basis.x, 0.033);
    basis = rotateBasis(basis, basis.z, -0.035);
    const shoulder = fps_shoulder.add(vm_position).add(shift).add(.{ .y = -a.switching * 0.8 - 0.095 * thirdcam.eased(v.shoulder_distance / thirdcam.shown_from) });
    const pose: Pose = .{ .origin = v.eye.add(fromView(v, shoulder)).sub(local(.{ .origin = .{}, .basis = basis }, stock)), .basis = basis };
    if (g.ads <= 0.001) return pose;
    if (ads_irons) |sights| return downSights(pose, v, sights, g.ads, a.switching);

    return mixGunPose(pose, restPose(g, v, top, 1), g.ads);
}

fn restPose(g: *const Game, v: View, top: ?f32, ads_amount: f32) Pose {
    const a = g.arsenal;
    const spec = a.spec();
    const ads = if (spec.class == .special or ads_irons != null) 0 else ads_amount;
    const hip = 1 - ads;
    var down = -0.165 + (0.165 + adsDrop(spec, top)) * ads;
    const launcher = spec.class == .launcher;
    var reach: f32 = 0.27;

    if (scope_eyepiece) |ez| reach += (scope_relief + ez - reach) * ads;

    if (spec.class != .pistol) reach += vm_reach * hip;
    if (spec.class != .pistol) down -= vm_down * hip;
    const hip_offset = if (vmhands.holds[a.current().weapon]) |hold| hold.hip_offset.scale(hip) else Vec3{};
    // Frame the receiver from a little farther back in the lens. Grip and
    // forearm geometry remain in the weapon's original model space.
    const mount: Vec3 = switch (spec.class) {
        .launcher => .{ .x = 0.05, .y = -0.04, .z = -0.01 },
        .pistol => .{ .x = -0.01, .y = -0.015, .z = 0.035 },
        .special => .{ .x = 0.02, .y = -0.12, .z = 0.06 },
        else => .{ .x = 0.04, .y = 0.01, .z = 0.105 },
    };
    reach += (mount.z + vm_position.z) * hip;
    down += (mount.y + vm_position.y) * hip;
    reach += hip_offset.z;
    down += hip_offset.y;
    if (spec.class == .shotgun) reach += shotgun_ads_reach * ads;
    reach += ads_back * ads;

    if (spec.class == .pistol) {
        reach += pistol_reach * (1 - ads) + pistol_ads_reach * ads;
        down += pistol_down * (1 - ads);
    }

    if (launcher) {
        reach += launcher_reach * (1 - ads);
        down += launcher_lift * (1 - ads);
    }

    if (a.switching > 0) down -= a.switching * 0.8;
    down -= 0.095 * thirdcam.eased(v.shoulder_distance / thirdcam.shown_from);

    var basis: Basis = .{ .x = v.right, .y = v.up, .z = v.forward.neg() };

    if (spec.class != .melee) {
        basis = rotateBasis(basis, v.up, (if (launcher) launcher_yaw else yaw_side - 0.15) * hip);
        basis = rotateBasis(basis, v.forward, (if (launcher) launcher_roll else roll_side) * hip);
        if (launcher) basis = rotateBasis(basis, v.right, launcher_pitch * hip);
    }

    if (a.swing > 0) {
        const t = a.swing / 0.28;
        const s = @sin(t * std.math.pi);

        basis = rotateBasis(basis, v.up, s * 0.9);
        basis = rotateBasis(basis, v.right, -s * 0.4);
        reach += s * 0.1;
    }

    const side = ((if (launcher) launcher_side else 0.19) + mount.x + vm_position.x) * hip + hip_offset.x;

    const pose: Pose = .{
        .origin = v.eye.add(v.right.scale(side)).add(v.up.scale(down)).add(v.forward.scale(reach)),
        .basis = basis,
    };

    if (ads_irons) |sights| return downSights(pose, v, sights, ads_amount, a.switching);

    return pose;
}

fn downSights(hip: Pose, v: View, sights: gunart.Irons, t: f32, switching: f32) Pose {
    const line = sights.front.sub(sights.rear).normalize();
    const level = line.cross(.{ .y = 1 }).normalize();
    const flat = level.add(level.cross(line).scale(@tan(sights.roll))).normalize();
    const high = flat.cross(line);
    const aim: Basis = .{
        .x = v.right.scale(flat.x).add(v.up.scale(high.x)).add(v.forward.scale(line.x)),
        .y = v.right.scale(flat.y).add(v.up.scale(high.y)).add(v.forward.scale(line.y)),
        .z = v.right.scale(flat.z).add(v.up.scale(high.z)).add(v.forward.scale(line.z)),
    };
    const rear = local(.{ .origin = .{}, .basis = aim }, sights.rear);
    const origin = v.eye.add(v.forward.scale(sights.relief)).sub(rear).add(v.up.scale(-switching * 0.8));
    return mixGunPose(hip, .{ .origin = origin, .basis = aim }, t);
}

fn mixGunPose(a: Pose, b: Pose, t: f32) Pose {
    const z = a.basis.z.lerp(b.basis.z, t).normalize();
    const lean = a.basis.x.lerp(b.basis.x, t);
    const x = lean.sub(z.scale(lean.dot(z))).normalize();

    return .{ .origin = a.origin.lerp(b.origin, t), .basis = .{ .x = x, .y = z.cross(x), .z = z } };
}

pub fn drawGunBare(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, weapon: u8, origin: Vec3, basis: Basis, s: f32, near: bool) void {
    drawBareArt(r, models, arts[weapon], weapon, origin, basis, s, near);
}

pub fn drawRacket(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, slot: usize, origin: Vec3, basis: Basis, near: bool) void {
    const art = gunart.racketFor(slot) orelse arts[weapons.knife];
    if (r.phase == .main) @import("strings.zig").bendInsert(slot, origin, basis, false, near);
    drawBareArt(r, models, art, weapons.knife, origin, basis, 1, near);
}

fn drawBareArt(r: *gfx.Renderer, models: *const Models, art: gunart.Art, weapon: u8, origin: Vec3, basis: Basis, s: f32, near: bool) void {
    const length = if (art.box) |box| box.max.z - box.min.z else 0.5;
    const size = gfx.pixelSize(origin, length * s);
    const lod = if (near and size >= gunart.near_pixels) null else art.lods[if (size >= gunart.middle_pixels) 0 else 1];
    const transform = mesh.transform(origin, basis, s);

    if (lod orelse art.bare orelse art.body) |body| {
        // Rackets and blades also carry packed surface maps. A close racket
        // uses the shared sheet even when its moving insert uses the mid LOD.
        const close = size >= gunart.near_pixels or (near and weapons.isMelee(weapons.specs[weapon]) and size >= gunart.middle_pixels);
        const maps = beginEquipment(r, close and (near or !assets.mobile));
        defer if (maps) r.gunMaps(false);

        if (!drawTurning(r, art, body, weapon, origin, basis, s)) r.drawAuthoredModel(body, transform);
    } else r.draw(models.guns[weapon], transform, true);

    if (size >= gunart.optic_pixels) drawBotOptic(r, art, near and size >= gunart.full_pixels, origin, basis, s);
}

fn drawBotOptic(r: *gfx.Renderer, art: gunart.Art, near: bool, origin: Vec3, basis: Basis, s: f32) void {
    const o = art.optic orelse return;

    if (o.kind == gunart.none) return;

    const far = if (near) null else gunart.optic_lods[o.kind][0];
    const model = far orelse gunart.optic_bare[o.kind] orelse return;
    const at = origin.add(basis.y.scale(o.y * s)).add(basis.z.scale(o.z * s));
    const turned: Basis = .{ .x = basis.x.neg(), .y = basis.y, .z = basis.z.neg() };

    r.drawAuthoredModel(model, mesh.transform(at, turned, o.scale * s));
}

pub var skin: weapons.Rarity = .common;
var cosmetic_finish: ?shared.economy.Skin = null;
pub var yaw_side: f32 = 0.26;
pub var vm_position: Vec3 = .{};
pub const support_roll_start: f32 = 0.52;
pub const support_elbow_start: f32 = -0.3;
pub const support_shoulder_start: Vec3 = .{ .x = 0.05, .y = -0.9, .z = 0.3 };
const support_aim_roll: f32 = 0.32;
const stock_aim_roll: f32 = 0.52;
const stock_aim_drop: f32 = 0.1;
pub var support_roll = support_roll_start;
pub var support_elbow = support_elbow_start;
pub var support_shoulder = support_shoulder_start;
const guard_radius: f32 = 0.024;
pub const pistol_swing_start: f32 = 0.55;
pub const pistol_ads_reach_start: f32 = 0.14;
pub const pistol_shoulder_start: Vec3 = .{ .x = 0.03, .y = -0.7, .z = 0.3 };
pub var pistol_swing = pistol_swing_start;
pub var pistol_ads_reach = pistol_ads_reach_start;
pub var pistol_shoulder = pistol_shoulder_start;
pub var vm_rotation: Vec3 = .{};
pub var animation_intensity: f32 = 1;
pub var show_hands = true;
pub var force_reload: ?f32 = null;
pub var blocky_hands = true;
pub var arm_scale: f32 = 0.85;
pub var r_off: Vec3 = .{};
pub var l_off: Vec3 = .{};
pub var vm_reach: f32 = -0.12;
pub var scope_eyepiece: ?f32 = null;
var optic_see_through = false;
var aim_optic: ?gunart.Mount = null;
pub var scope_relief: f32 = 0.1;
pub var ads_back: f32 = 0;
var ads_slide: f32 = 0;
const scope_near: f32 = 0.05;
var ads_open = false;
var ads_irons: ?gunart.Irons = null;
pub var vm_down: f32 = -0.015;
pub var l_roll: f32 = 0;
pub var melee_tilt: f32 = -1.57;
pub var l_roll_far: f32 = 0;
pub var pistol_reach: f32 = 0.1;
const pistol_ads_slide: f32 = 0.014;
const shotgun_ads_reach: f32 = 0.1;
pub var pistol_down: f32 = 0.03;
pub var roll_side: f32 = -0.05;
pub var ads_lift: f32 = 0;
pub var launcher_reach: f32 = -0.12;
pub var launcher_lift: f32 = 0.07;
pub var launcher_side: f32 = 0.2;
pub var launcher_yaw: f32 = 0.12;
pub var launcher_roll: f32 = -0.03;
pub var launcher_pitch: f32 = -0.18;
pub var grab_ahead: f32 = 0.1;
pub var grab_below: f32 = 0.03;
var left_busy = false;
var rocket_grab: ?Grab = null;
const Grab = struct { at: Vec3, k: f32 };
const rocket_scale: f32 = 0.55;
const shell_scale: f32 = 0.13;
const round_scale: f32 = 0.11;

fn reloadAnchor(kind: reload.Kind, art: gunart.Art, spec: weapons.Spec) Vec3 {
    const box = gunBox(art, spec);
    const len = box.max.z - box.min.z;

    return switch (kind) {
        .mag => if (art.mag) |m| m.seat else .{ .y = box.min.y * 0.6, .z = box.max.z - len * 0.45 },
        .pistol => if (art.mag) |m| m.seat else .{ .y = box.min.y * 0.7, .z = box.max.z - len * 0.25 },
        .rocket => if (art.mag) |m| m.seat else .{ .y = (box.min.y + box.max.y) * 0.5, .z = box.min.z },
        .shells => .{ .y = box.min.y * 0.5, .z = box.max.z - len * 0.42 },
        .bolt => .{ .x = 0.03, .y = box.max.y * 0.45, .z = box.max.z - len * 0.32 },
        .single => if (art.bolt) |b| .{ .x = b.hi.x, .y = b.lo.y + (b.hi.y - b.lo.y) * 0.3, .z = b.hi.z - (b.hi.z - b.lo.z) * 0.12 } else .{ .x = 0.03, .y = box.max.y * 0.45, .z = box.max.z - len * 0.32 },
        .simple => .{},
    };
}

fn rocketRound(pose: Pose, seat: Vec3, p: reload.Pose) Pose {
    const carried: Pose = .{ .origin = local(pose, p.item), .basis = pose.basis };

    return spin(carried, local(carried, seat), pose.basis.x, p.item_pitch);
}

fn rocketGrab(pose: Pose, art: gunart.Art, spec: weapons.Spec, rp: ?reload.Pose) ?Grab {
    const p = rp orelse return null;
    const seat = reloadAnchor(.rocket, art, spec);
    const item = rocketRound(pose, seat, p);
    const k = p.hand * p.hand * (3 - 2 * p.hand);

    return .{ .at = local(item, seat.add(.{ .z = -grab_ahead, .y = -grab_below })), .k = k };
}

const Carried = struct { hand: Hand, stocked: f32, setback: f32 };

fn reloadHold(v: View, pose: Pose, art: gunart.Art, item: Vec3, kind: reload.Kind) Vec3 {
    const down = v.up.neg();

    return switch (kind) {
        .rocket => if (art.mag != null) item.add(pose.basis.z.scale(0.05)).add(down.scale(0.03)).add(v.right.scale(-0.012)) else item.add(pose.basis.z.scale(0.2 * rocket_scale)).add(down.scale(0.035)),
        .bolt, .single => item,
        else => item.add(down.scale(0.045)),
    };
}

fn reloadHand(v: View, pose: Pose, art: gunart.Art, weapon: usize, p: reload.Pose, kind: reload.Kind) ?Carried {
    const spec = weapons.specs[weapon];

    if (p.hand < 0.01 or (kind == .rocket and art.mag != null)) return null;

    const item = local(pose, reloadAnchor(kind, art, spec).add(p.item));
    const k = p.hand * p.hand * (3 - 2 * p.hand);
    const h = vmhands.adjusted(weapon) orelse return null;

    if (kind == .rocket) return .{ .hand = .{ .shape = .guard_l, .at = .{ .origin = local(pose, h.fore).lerp(reloadHold(v, pose, art, item, kind), k), .basis = pose.basis } }, .stocked = 0, .setback = 0 };

    const pistol = spec.class == .pistol;
    const start_shape = if (pistol) vmhands.Pose.cup_l else if (h.vertical) vmhands.Pose.vgrip_l else vmhands.guard(h);
    const anchor: Pose = if (pistol) gripPose(pose, h) else supportPose(pose, h, 0);
    // Both hand poses have different local origins. Interpolate wrists
    // in the same space so the sleeve doesn't jump at the handoff.
    const target: Pose = .{ .origin = item.sub(v.up.scale(0.012)), .basis = pose.basis };
    const shape = if (k < 0.5) start_shape else vmhands.Pose.mag_l;
    const start = local(anchor, vmhands.pivot(start_shape));
    const end = local(target, vmhands.pivot(.mag_l));
    const arc = 4 * k * (1 - k);
    const joint = start.lerp(end, k).add(pose.basis.x.scale(-0.044 * arc)).add(pose.basis.y.scale(-0.042 * arc));
    const basis = mixGunPose(anchor, target, k).basis;
    const origin = joint.sub(local(.{ .origin = .{}, .basis = basis }, vmhands.pivot(shape)));
    const stocked: f32 = if (art.stock != null) gfx.vm_hip * (1 - k) else 0;

    return .{ .hand = .{ .shape = shape, .at = .{ .origin = origin, .basis = basis } }, .stocked = stocked, .setback = if (art.stock != null) h.fps_fore_setback * (1 - k) else 0 };
}

fn reloadItems(r: *gfx.Renderer, models: *const Models, v: View, pose: Pose, art: gunart.Art, weapon: u8, rp: ?reload.Pose, kind: reload.Kind) void {
    const p = rp orelse reload.Pose{};
    const spec = weapons.specs[weapon];
    const item = local(pose, reloadAnchor(kind, art, spec).add(p.item));
    const carried = rp != null and p.hand > 0.05;

    r.setSurface(.{ .roughness = 0.6 });

    if (kind == .rocket and carried and art.mag == null) r.draw(models.rocket, mesh.transform(item, pose.basis, rocket_scale), false);

    if (kind == .shells and p.hand > 0.5) r.draw(models.rocket, mesh.transform(item, pose.basis, shell_scale), false);

    if (kind == .single and p.round > 0.5) r.draw(models.rocket, mesh.transform(item.add(pose.basis.z.scale(-0.06)).add(pose.basis.y.scale(0.012)), pose.basis, round_scale), false);

    if (rp == null or p.hand < 0.01 or !show_hands or rocket_grab != null) return;

    r.setSurface(.{ .roughness = 0.9 });

    if (reloadHand(v, pose, art, weapon, p, kind)) |c| {
        if (viewHandWithStance(r, v, c.hand.shape, c.hand.at.origin, c.hand.at.basis, c.stocked, c.setback)) return;
    }

    const down = v.up.neg();
    const hold = reloadHold(v, pose, art, item, kind);
    const h = vmhands.adjusted(weapon);
    const rest = if (h) |mount| local(pose, if (spec.class == .pistol) mount.grip else mount.fore) else pose.origin.add(v.right.scale(-0.3)).add(down.scale(0.5));
    const hand = rest.lerp(hold, p.hand * p.hand * (3 - 2 * p.hand));
    const elbow = if (kind == .rocket) hand.add(down.scale(0.26)).add(v.right.scale(-0.14)).add(v.forward.scale(-0.3)) else hand.add(down.scale(0.4)).add(v.right.scale(-0.2)).add(v.forward.scale(-0.15));

    if (!blocky_hands) {
        if (armModels()) |am| r.drawModel(am[1], mesh.transform(hand, pose.basis, arm_scale));

        return;
    }

    limb(r, models.block_sleeve, hand.add(elbow.sub(hand).normalize().scale(0.05)), elbow, 0.045);
    r.draw(models.block_glove, mesh.transform(hand, pose.basis, 1.1), false);
}

const skin_colors = [_][3]rl.Color{
    .{ .{ .r = 232, .g = 234, .b = 236, .a = 255 }, .{ .r = 52, .g = 58, .b = 66, .a = 255 }, .{ .r = 255, .g = 40, .b = 170, .a = 255 } },
    .{ .{ .r = 236, .g = 232, .b = 224, .a = 255 }, .{ .r = 48, .g = 52, .b = 58, .a = 255 }, .{ .r = 255, .g = 120, .b = 20, .a = 255 } },
    .{ .{ .r = 225, .g = 232, .b = 238, .a = 255 }, .{ .r = 30, .g = 62, .b = 120, .a = 255 }, .{ .r = 40, .g = 220, .b = 255, .a = 255 } },
    .{ .{ .r = 70, .g = 62, .b = 160, .a = 255 }, .{ .r = 40, .g = 42, .b = 50, .a = 255 }, .{ .r = 150, .g = 255, .b = 40, .a = 255 } },
    .{ .{ .r = 60, .g = 150, .b = 160, .a = 255 }, .{ .r = 44, .g = 48, .b = 54, .a = 255 }, .{ .r = 255, .g = 90, .b = 40, .a = 255 } },
};

fn drawSkinned(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix, weapon: u8) void {
    const tier = @backingInt(skin);

    if (r.phase == .main) if (cosmetic_finish) |finish| {
        if (finish.weapon == weapon) {
            const tint = gunart.finishTint(finish);
            const materials = model.materials[0..@intCast(model.materialCount)];
            var saved: [24]rl.Color = undefined;
            const n = @min(materials.len, saved.len);
            for (materials[0..n], 0..) |*m, i| {
                saved[i] = m.maps[0].color;
                m.maps[0].color = rl.ColorTint(saved[i], tint);
            }
            r.drawAuthoredModel(model, transform);
            for (materials[0..n], 0..) |*m, i| m.maps[0].color = saved[i];
            return;
        }
    };

    if (tier < 9 or r.phase != .main) return r.drawAuthoredModel(model, transform);

    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        if (@import("mips.zig").pictured(m.maps[0].texture.id)) return r.drawAuthoredModel(model, transform);
    }

    const set = skin_colors[(@as(usize, weapon) + tier) % skin_colors.len];
    const mats = model.materials[0..@intCast(model.materialCount)];
    var saved: [24]rl.Color = undefined;
    const n = @min(mats.len, saved.len);

    for (mats[0..n], 0..) |*m, i| {
        saved[i] = m.maps[0].color;

        m.maps[0].color = switch (i % 3) {
            0 => set[0],
            1 => set[1],
            else => set[2],
        };
    }

    r.drawAuthoredModel(model, transform);

    for (mats[0..n], 0..) |*m, i| m.maps[0].color = saved[i];
}

pub fn drawGun(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, weapon: u8, origin: Vec3, basis: Basis, s: f32) void {
    const art = arts[weapon];
    const length = if (art.box) |box| box.max.z - box.min.z else 0.5;
    const size = gfx.pixelSize(origin, length * s);
    const lod = if (size >= gunart.near_pixels * 2) null else art.lods[if (size >= gunart.middle_pixels) 0 else 1];

    const maps = beginEquipment(r, size >= gunart.near_pixels);
    defer if (maps) r.gunMaps(false);
    drawArt(r, models, art, lod orelse art.bare orelse art.body, weapon, origin, basis, s);
}

fn drawViewGun(r: *gfx.Renderer, models: *const Models, art: gunart.Art, weapon: u8, pose: Pose, rp: ?reload.Pose, kind: reload.Kind, loaded: bool) void {
    const whole = (if (rp == null and ads_open) art.open else null) orelse art.view orelse art.body;

    if (rp == null and (kind != .rocket or loaded)) {
        if (art.view != null) return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);
    }

    if (kind == .single) {
        const b = art.bolt orelse return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);
        const p = rp orelse return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);

        drawArt(r, models, art, b.frame, weapon, pose.origin, pose.basis, 1);
        drawSkinned(r, b.part, mesh.transform(local(pose, .{ .z = p.slide }), pose.basis, 1), weapon);

        return;
    }

    const mag = art.mag orelse return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);
    if (kind == .rocket) {
        const p = rp orelse return drawArt(r, models, art, if (loaded) whole else mag.frame, weapon, pose.origin, pose.basis, 1);
        if (reload.rocketSeated(p)) return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);

        drawArt(r, models, art, mag.frame, weapon, pose.origin, pose.basis, 1);
        if (p.hand > 0.10) {
            const item = rocketRound(pose, mag.seat, p);
            drawSkinned(r, mag.part, mesh.transform(item.origin, item.basis, 1), weapon);
        }

        return;
    }

    const p = rp orelse return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);
    if (kind != .mag and kind != .pistol) return drawArt(r, models, art, whole, weapon, pose.origin, pose.basis, 1);

    drawArt(r, models, art, mag.frame, weapon, pose.origin, pose.basis, 1);
    drawSkinned(r, mag.part, mesh.transform(local(pose, p.item), pose.basis, 1), weapon);
}

const grenade_scale = 1.8;
const courtball = @import("courtball.zig");

fn drawGrenade(r: *gfx.Renderer, models: *const Models, at: Vec3, basis: Basis, scale: f32) void {
    const near = gfx.pixelSize(at, 0.1 * scale) >= 40;
    const model = (if (near) gunart.grenade[0] else gunart.grenade[1] orelse gunart.grenade[0]) orelse return r.draw(models.grenade, mesh.transform(at, basis, 1), true);
    const seated = at.sub(.{ .y = 0.12 - 0.045 * scale });

    r.drawAuthoredModel(model, mesh.transform(seated, basis, scale));
}

fn drawRocket(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, p: game_mod.Projectile) void {
    drawRocketAt(r, models, arts, p.shown(), p.heading, p.spin);
}

pub fn drawRocketAt(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, at: Vec3, heading: Vec3, spin_angle: f32) void {
    const facing = Basis.facing(heading);
    const basis = rotateBasis(facing, facing.z, spin_angle);
    const mag = arts[comptime weapons.indexOf("Bazooka")].mag orelse return r.draw(models.rocket, mesh.transform(at, facing, 1), true);
    const seat = mag.seat;
    const head = at.sub(basis.x.scale(seat.x)).sub(basis.y.scale(seat.y)).sub(basis.z.scale(seat.z));

    if (!gfx.sphereVisible(at, 0.6)) return;

    drawEquipment(r, mag.part, mesh.transform(head, basis, 1), gfx.pixelSize(at, 0.6) >= gunart.middle_pixels);
    r.draw(models.rocket_motor, mesh.transform(at, basis, 1), false);
}

pub var barrel_turn: f32 = 0;
pub var own_muzzle: ?Vec3 = null;

fn drawTurning(r: *gfx.Renderer, art: gunart.Art, body: rl.Model, weapon: u8, origin: Vec3, basis: Basis, s: f32) bool {
    if (barrel_turn == 0) return false;

    for (art.turning) |slot| {
        const t = slot orelse continue;

        if (t.whole != body.meshes) continue;

        const turned = rotateBasis(basis, basis.z, barrel_turn);
        const hub = origin.add(basis.x.scale(t.axis.x * s)).add(basis.y.scale(t.axis.y * s));
        const at = hub.sub(turned.x.scale(t.axis.x * s)).sub(turned.y.scale(t.axis.y * s));

        drawSkinned(r, t.frame, mesh.transform(origin, basis, s), weapon);
        drawSkinned(r, t.part, mesh.transform(at, turned, s), weapon);

        return true;
    }

    return false;
}

fn drawArt(r: *gfx.Renderer, models: *const Models, art: gunart.Art, shown: ?rl.Model, weapon: u8, origin: Vec3, basis: Basis, s: f32) void {
    const body = shown orelse {
        r.draw(models.guns[weapon], mesh.transform(origin, basis, s), true);

        return;
    };

    const optic_first = r.drawing_viewmodel and r.phase == .main;

    if (optic_first) drawOptic(r, art, origin, basis, s);
    if (!drawTurning(r, art, body, weapon, origin, basis, s)) drawSkinned(r, body, mesh.transform(origin, basis, s), weapon);

    if (art.extra) |extra| {
        const at = origin.add(basis.x.scale(extra.offset.x * s)).add(basis.y.scale(extra.offset.y * s)).add(basis.z.scale(extra.offset.z * s));

        r.drawAuthoredModel(extra.model, mesh.transform(at, basis, s));
    }

    if (!optic_first) drawOptic(r, art, origin, basis, s);
}

fn scopeSetup(art: gunart.Art) void {
    scope_eyepiece = null;

    const o = art.optic orelse return;

    if (o.kind == gunart.none) return;

    scope_eyepiece = gunart.eyepiece(o);
    scope_relief = gunart.relief(o);
}

fn drawOptic(r: *gfx.Renderer, art: gunart.Art, origin: Vec3, basis: Basis, s: f32) void {
    const o = aim_optic orelse art.optic orelse return;

    if (o.kind == gunart.none) return;

    const model = (if (optic_see_through) gunart.optic_open[o.kind] else gunart.optic_models[o.kind]) orelse return;
    const at = origin.add(basis.y.scale(o.y * s)).add(basis.z.scale(o.z * s));
    const turned: Basis = .{ .x = basis.x.neg(), .y = basis.y, .z = basis.z.neg() };

    r.drawAuthoredModel(model, mesh.transform(at, turned, o.scale * s));
}

fn limb(r: *gfx.Renderer, m: rl.Mesh, a: Vec3, b: Vec3, radius: f32) void {
    const d = b.sub(a);
    const len = d.length();

    if (len < 1e-4) return;

    const y = d.scale(1 / len);
    const ref: Vec3 = if (@abs(y.y) > 0.9) .{ .x = 1 } else .{ .y = 1 };
    const x = ref.cross(y).normalize();
    const z = x.cross(y);
    const t: rl.Matrix = .{
        .m0 = x.x * radius,
        .m1 = x.y * radius,
        .m2 = x.z * radius,
        .m4 = d.x,
        .m5 = d.y,
        .m6 = d.z,
        .m8 = z.x * radius,
        .m9 = z.y * radius,
        .m10 = z.z * radius,
        .m12 = a.x,
        .m13 = a.y,
        .m14 = a.z,
        .m15 = 1,
    };

    r.draw(m, t, false);
}

var hand_models: ?[2]rl.Model = null;
var arm_models: ?[2]rl.Model = null;
var arm_tried = false;

fn armModels() ?[2]rl.Model {
    if (arm_models) |h| return h;

    if (arm_tried) return null;

    arm_tried = true;

    var a: [512]u8 = undefined;
    var b: [512]u8 = undefined;
    const right = rl.LoadModel(assets.file(&a, "characters/arm_r.glb").ptr);
    const left = rl.LoadModel(assets.file(&b, "characters/arm_l.glb").ptr);

    if (right.meshCount == 0 or left.meshCount == 0) return null;

    arm_models = .{ right, left };

    return arm_models;
}

fn handModels() ?[2]rl.Model {
    if (hand_models) |h| return h;

    var a: [512]u8 = undefined;
    var b: [512]u8 = undefined;
    const right = rl.LoadModel(assets.file(&a, "characters/hand_r.glb").ptr);
    const left = rl.LoadModel(assets.file(&b, "characters/hand_l.glb").ptr);

    if (right.meshCount == 0 or left.meshCount == 0) return null;

    hand_models = .{ right, left };

    return hand_models;
}

fn arm(r: *gfx.Renderer, models: *const Models, shoulder: Vec3, hand: Vec3, out: Vec3, down: Vec3, glove_basis: Basis) void {
    _ = shoulder;
    _ = out;
    _ = down;
    r.draw(models.glove, mesh.transform(hand, glove_basis, 0.85), false);
}

fn basisPoint(basis: Basis, delta: Vec3) Vec3 {
    return .{ .x = delta.dot(basis.x), .y = delta.dot(basis.y), .z = delta.dot(basis.z) };
}

fn shieldHand(r: *gfx.Renderer, v: View, shield: @import("swordanim.zig").Shield, kind: @import("swordfx.zig").ShieldKind) void {
    const face = shield.face.normalize();
    const side = shield.up.cross(face).normalize();
    const up = face.cross(side);
    const buckler = kind == .buckler;
    const socket = switch (kind) {
        .round => shield.at.sub(side.scale(0.115)).sub(face.scale(0.028)),
        .tall => shield.at.sub(side.scale(0.115)).sub(face.scale(0.018)),
        .buckler => shield.at.sub(face.scale(0.021)),
    };
    const bar = if (buckler) side else up;
    const back = rotate(face.neg(), bar, if (buckler) -0.848 else -1.30);
    const across = bar.cross(back);
    const basis = rotateBasis(.{ .x = across, .y = bar, .z = back }, across, -vmhands.model_rake);
    const origin = socket.add(bar.scale(if (buckler) 0.052 else 0.070));
    const shoulder = v.eye.add(fromView(v, .{ .x = -0.255, .y = -0.4, .z = 0.015 }));
    const pole = if (buckler) side.scale(0.44).sub(up) else side.add(up.scale(0.82));
    _ = vmhands.draw(r, .vgrip_l, mesh.transform(origin, basis, 1), basisPoint(basis, shoulder.sub(origin)), basisPoint(basis, pole), 0, if (buckler) 0.60 else 0.36);
}

fn swordHands(r: *gfx.Renderer, g: *const Game, v: View) void {
    const fx = @import("swordfx.zig");
    const slot = swordmode.you;
    const b = fx.displayBlade(g, slot) orelse return;
    const axis = b.tip.sub(b.hilt).normalize();
    const frame = swordgrip.Frame.of(v);
    r.setSurface(.{ .roughness = 0.9 });
    // Keep the local grip and blade in front of close shields, preserving
    // depth between the fingers, the guard and the weapon itself.
    const depth = @import("glproc.zig").depthRange;
    depth(0, 0.94);
    defer depth(0, 1);
    const right = swordgrip.leading(frame, b.hilt, axis, swordmode.steelOf(slot));

    _ = vmhands.drawReached(r, right.pose, mesh.transform(right.at, right.basis, 1), right.bones());

    if (b.shield) |shield| {
        shieldHand(r, v, shield, fx.worn[slot]);
    } else {
        const left = swordgrip.trailing(frame, b.hilt, axis);

        _ = vmhands.drawReached(r, left.pose, mesh.transform(left.at, left.basis, 1), left.bones());
    }
    const maps_on = r.gun_mr;
    r.forged_metal = true;
    defer r.forged_metal = false;
    if (!maps_on) r.gunMaps(true);
    defer if (!maps_on) r.gunMaps(false);
    _ = fx.drawSword(r, slot, b.hilt, b.tip, b.edge);
    if (b.shield) |shield| fx.drawShield(r, slot, shield.at, shield.face, shield.up);
}

fn viewHand(r: *gfx.Renderer, v: View, hand: vmhands.Pose, origin: Vec3, basis: Basis) bool {
    return viewHandWithStance(r, v, hand, origin, basis, 0, 0);
}

fn viewHandWithStance(r: *gfx.Renderer, v: View, hand: vmhands.Pose, origin: Vec3, basis: Basis, stocked: f32, fore_setback: f32) bool {
    const left = vmhands.left(hand);
    const side: f32 = if (left) -1 else 1;
    const neutral: Vec3 = if (left) .{ .x = 0.1, .y = -0.9, .z = -0.12 } else .{ .x = 0.19, .y = -0.44, .z = -0.12 };
    // The support shoulder leads the firing shoulder by the turn of the
    // chest. Its pivot stays near the chest so the elbow can open naturally.
    const brace: Vec3 = if (left) support_shoulder else .{ .x = 0.2, .y = -0.45, .z = -0.206 + eye_relief };
    // As the support hand draws back on the guard, the shoulder draws
    // back with it to maintain a comfortable elbow bend.
    const shoulder = v.eye.add(fromView(v, neutral.lerp(brace, stocked).sub(.{ .z = 0.84 * fore_setback })));
    const tucked: Vec3 = if (left) .{ .x = support_elbow, .y = -1, .z = 0.1 } else .{ .x = 0.3, .y = -1, .z = 0.1 };
    const elbow_pole = fromView(v, (Vec3{ .x = side * 0.3, .y = -1 }).lerp(tucked, stocked));

    const follow = if (left) vmhands.support_swing else if (hand == .fist_r) vmhands.fist_swing else vmhands.swing;

    return vmhands.draw(r, hand, mesh.transform(origin, basis, 1), basisPoint(basis, shoulder.sub(origin)), basisPoint(basis, elbow_pole), stocked, follow);
}

fn viewLowHand(r: *gfx.Renderer, v: View, hand: vmhands.Pose, origin: Vec3, basis: Basis) bool {
    const shoulder = v.eye.add(fromView(v, .{ .x = 0.3, .y = -0.9, .z = -0.1 }));
    const pole = fromView(v, .{ .x = 0.3, .y = -1 });

    return vmhands.draw(r, hand, mesh.transform(origin, basis, 1), basisPoint(basis, shoulder.sub(origin)), basisPoint(basis, pole), 0, 0.9);
}

fn viewPistolHand(r: *gfx.Renderer, v: View, hand: vmhands.Pose, origin: Vec3, basis: Basis) bool {
    const reach = pistolReach(v, .{ .shape = hand, .at = .{ .origin = origin, .basis = basis } });

    return vmhands.draw(r, hand, mesh.transform(origin, basis, 1), reach.shoulder, reach.pole, 0, pistol_swing);
}

const Reach = struct { shoulder: Vec3, pole: Vec3 };

fn pistolReach(v: View, hand: Hand) Reach {
    const side: f32 = if (vmhands.left(hand.shape)) -1 else 1;
    const shoulder = v.eye.add(fromView(v, .{ .x = 0.02 + side * pistol_shoulder.x, .y = pistol_shoulder.y, .z = pistol_shoulder.z }));
    const pole = fromView(v, .{ .x = side * 0.05, .y = -1, .z = 0.2 });

    return .{ .shoulder = basisPoint(hand.at.basis, shoulder.sub(hand.at.origin)), .pole = basisPoint(hand.at.basis, pole) };
}

fn pistolRim(v: View, hand: Hand) vmhands.Rim {
    const reach = pistolReach(v, hand);

    return vmhands.bentRim(hand.shape, reach.shoulder, reach.pole, 0, pistol_swing);
}

fn supportPose(pose: Pose, h: vmhands.Hold, aim: f32) Pose {
    const roll = support_roll + @as(f32, if (h.stock) stock_aim_roll else support_aim_roll) * aim;
    // Rotate around the authored palm contact. The wrist can follow the
    // forearm while the fingers stay registered to the moving model.
    var basis = rotateBasis(pose.basis, pose.basis.x, vmhands.model_rake - h.fore_rake);
    if (!h.vertical) basis = rotateBasis(basis, basis.y, -0.095);

    const at = h.fore.add(.{ .x = 0.012, .y = 0.012, .z = h.fps_fore_setback + if (h.stock) 0.09 * aim else 0 });
    const core: Vec3 = .{ .y = guard_radius };
    const rolled = core.sub(rotate(core, .{ .z = 1 }, roll));

    return .{ .origin = local(pose, at.add(rolled)), .basis = rotateBasis(basis, pose.basis.z, roll) };
}

const Hand = struct { shape: vmhands.Pose, at: Pose };
const Hands = struct { right: Hand, left: ?Hand = null };
const Sockets = struct { grip: Vec3, fore: Vec3 };

fn gripPose(pose: Pose, h: vmhands.Hold) Pose {
    const slid = h.grip.add(.{ .y = -ads_slide, .z = ads_slide * @tan(h.rake) });

    return .{ .origin = local(pose, slid), .basis = rotateBasis(pose.basis, pose.basis.x, vmhands.model_rake - h.rake) };
}

fn handsOn(spec: weapons.Spec, weapon: usize, pose: Pose, grip_local: Vec3, fore_local: Vec3, stocked: f32) Hands {
    const tweak = vmhands.adjustments[weapon];

    if (spec.class == .melee and !racket.used(weapon)) {
        const basis = rotateBasis(pose.basis, pose.basis.x, swordgrip.fist_tilt);
        const centre = local(pose, if (vmhands.haft(weapon)) |h| h.at.add(tweak.grip) else grip_local.add(tweak.grip).add(.{ .y = 0.01 }));

        return .{ .right = .{ .shape = .fist_r, .at = .{ .origin = centre.sub(local(.{ .origin = .{}, .basis = basis }, swordgrip.fist_centre)), .basis = basis } } };
    }

    if (spec.class == .melee) return .{ .right = .{ .shape = .fist_r, .at = .{ .origin = local(pose, grip_local.add(tweak.grip)), .basis = rotateBasis(pose.basis, pose.basis.x, -tweak.rake) } } };

    const h = vmhands.adjusted(weapon) orelse vmhands.Hold{
        .grip = grip_local.add(tweak.grip),
        .fore = fore_local.add(tweak.fore),
        .rake = vmhands.model_rake + tweak.rake,
        .fore_rake = vmhands.model_rake + tweak.fore_rake,
    };

    if (spec.class == .launcher) return .{
        .right = .{ .shape = .grip_low_r, .at = .{ .origin = local(pose, h.grip), .basis = rotateBasis(pose.basis, pose.basis.x, vmhands.model_rake - h.rake) } },
        .left = .{ .shape = vmhands.guard(h), .at = supportPose(pose, h, 0) },
    };

    var right = gripPose(pose, h);

    if (spec.class == .pistol) return .{ .right = .{ .shape = .pistol_r, .at = right }, .left = .{ .shape = .cup_l, .at = right } };

    if (h.stock) right.origin = right.origin.sub(pose.basis.y.scale(stock_aim_drop * (1 - stocked)));

    const held: Hand = .{ .shape = if (h.under != null) .grip_r else vmhands.grip(h), .at = right };

    if (h.under) |at| {
        var low = h;

        low.fore = at;
        low.vertical = false;
        low.fore_rake = 0.28;

        return .{ .right = held, .left = .{ .shape = .guard_l, .at = supportPose(pose, low, 0.5) } };
    }

    if (h.vertical) return .{ .right = held, .left = .{ .shape = .vgrip_l, .at = .{ .origin = local(pose, h.fore), .basis = rotateBasis(pose.basis, pose.basis.x, vmhands.model_rake - h.fore_rake) } } };

    return .{ .right = held, .left = .{ .shape = vmhands.guard(h), .at = supportPose(pose, h, 1 - stocked) } };
}

fn vmArms(r: *gfx.Renderer, v: View, spec: weapons.Spec, weapon: usize, pose: Pose, grip_local: Vec3, fore_local: Vec3, stocked: f32) bool {
    r.setSurface(.{ .roughness = 0.9 });

    const hands = handsOn(spec, weapon, pose, grip_local, fore_local, stocked);
    const right: Hand = .{ .shape = hands.right.shape, .at = shifted(hands.right.at, v.up.scale(-grip_sink)) };
    const setback = if (vmhands.adjusted(weapon)) |h| h.fps_fore_setback else 0;
    const under = if (vmhands.adjusted(weapon)) |h| h.under != null else false;
    const upright = if (vmhands.adjusted(weapon)) |h| h.vertical else false;

    switch (spec.class) {
        .melee => {
            if (racket.used(weapon)) return viewHand(r, v, right.shape, right.at.origin, right.at.basis);

            const haft = vmhands.haft(weapon);
            const along: Vec3 = if (haft) |h| h.along else .{ .z = -1 };
            const held_arm = swordgrip.single(swordgrip.Frame.of(v), local(right.at, swordgrip.fist_centre), local(.{ .origin = .{}, .basis = pose.basis }, along));
            const palm = local(.{ .origin = held_arm.at, .basis = held_arm.basis }, if (haft) |h| h.seat else .{});

            return vmhands.drawReached(r, held_arm.pose, mesh.transform(palm, held_arm.basis, 1), held_arm.bones());
        },
        .launcher => {
            if (!viewHand(r, v, right.shape, right.at.origin, right.at.basis)) return false;

            const left = hands.left orelse return true;
            const origin = (if (rocket_grab) |gb| left.at.origin.lerp(gb.at, gb.k) else left.at.origin).sub(v.up.scale(fore_drop));

            if (!left_busy) _ = viewHandWithStance(r, v, left.shape, origin, left.at.basis, 1, setback);
        },
        .pistol => {
            if (!viewPistolHand(r, v, right.shape, right.at.origin, right.at.basis)) return false;

            const left = hands.left orelse return true;

            if (!left_busy) _ = viewPistolHand(r, v, left.shape, left.at.origin.sub(v.up.scale(fore_drop)), left.at.basis);
        },
        else => {
            const shown = if (under) viewLowHand(r, v, right.shape, right.at.origin, right.at.basis) else viewHandWithStance(r, v, right.shape, right.at.origin, right.at.basis, stocked, 0);

            if (!shown) return false;

            const left = hands.left orelse return true;

            if (!left_busy) _ = viewHandWithStance(r, v, left.shape, left.at.origin.sub(v.forward.scale(guard_slide)).sub(v.up.scale(fore_drop)), left.at.basis, if (under) 1 else stocked, if (under or upright) 0 else setback);
        },
    }

    return true;
}

fn handLocals(art: gunart.Art, spec: weapons.Spec, weapon: usize) Sockets {
    const box: rl.BoundingBox = art.box orelse .{ .min = .{ .x = -0.02, .y = art.bottom, .z = -spec.reach() }, .max = .{ .x = 0.02, .y = art.top, .z = 0.05 } };
    const len = box.max.z - box.min.z;
    const low = box.min.y;

    return .{
        .grip = switch (spec.class) {
            .pistol => .{ .x = -0.008, .y = low * 0.4, .z = box.max.z - len * 0.25 },
            .melee => vmhands.hilt(weapon).add(.{ .y = -0.01, .z = @min(0.06, box.max.z * 0.5) }),
            else => .{ .x = -0.012, .y = low * 0.28, .z = box.max.z - len * 0.3 },
        },
        .fore = switch (spec.class) {
            .pistol => .{ .x = -0.025, .y = low * 0.55, .z = box.max.z - len * 0.32 },
            else => .{ .x = -0.01, .y = low * 0.04, .z = box.min.z + len * 0.3 },
        },
    };
}

const toss_fingers = [2]Vec3{ .{ .x = 0.05, .y = 0.98, .z = -0.2 }, .{ .x = 0.2, .y = 0.5, .z = 0.84 } };
const toss_wrist = [2]Vec3{ .{ .x = -0.17, .y = -0.2, .z = 0.34 }, .{ .x = -0.05, .y = -0.2, .z = 0.46 } };
const toss_sink: f32 = 0.3;

fn aimedHand(shape: vmhands.Pose, wrist: Vec3, fingers: Vec3, thumb: Vec3) Hand {
    const palm = vmhands.palm(shape);
    const side = turnedTo(palm.thumb, palm.fingers);
    const face = palm.fingers.cross(side);
    const f = fingers.normalize();
    const t = turnedTo(thumb, f);
    const n = f.cross(t);
    const basis: Basis = .{
        .x = f.scale(palm.fingers.x).add(t.scale(side.x)).add(n.scale(face.x)),
        .y = f.scale(palm.fingers.y).add(t.scale(side.y)).add(n.scale(face.y)),
        .z = f.scale(palm.fingers.z).add(t.scale(side.z)).add(n.scale(face.z)),
    };

    return .{ .shape = shape, .at = .{ .origin = wrist.sub(local(.{ .origin = .{}, .basis = basis }, vmhands.pivot(shape))), .basis = basis } };
}

fn tossHand(r: *gfx.Renderer, v: View, t: f32) void {
    const whip = easeInOut(t / 0.4);
    const fall = easeInOut((t - 0.3) / 0.36);
    const wrist = v.eye.add(fromView(v, toss_wrist[0].lerp(toss_wrist[1], whip)));
    const hand = aimedHand(.vgrip_l, wrist, fromView(v, toss_fingers[0].lerp(toss_fingers[1], whip)), v.right.add(v.forward.scale(0.5)));
    const down = v.up.neg();
    const low = eased(cuffShown(v, hand, down)) + 0.012 + toss_sink * (fall + 0.5 * (1 - easeInOut(t / 0.16)));

    r.setSurface(.{ .roughness = 0.9 });
    _ = viewHand(r, v, hand.shape, hand.at.origin.add(down.scale(low)), hand.at.basis);
}

fn arms(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, g: *const Game, v: View, pose: Pose) void {
    const held = g.arsenal.current();
    const spec = held.spec();
    const art = arts[held.weapon];
    const down = v.up.neg();
    const box: rl.BoundingBox = art.box orelse .{ .min = .{ .x = -0.02, .y = art.bottom, .z = -spec.reach() }, .max = .{ .x = 0.02, .y = art.top, .z = 0.05 } };
    const len = box.max.z - box.min.z;
    const sockets = handLocals(art, spec, held.weapon);
    const grip_local = sockets.grip;
    const fore_local = sockets.fore;
    const at = struct {
        fn p(o: Vec3, b: Basis, l: Vec3) Vec3 {
            return o.add(b.x.scale(l.x)).add(b.y.scale(l.y)).add(b.z.scale(l.z));
        }
    }.p;
    const right_hand = at(pose.origin, pose.basis, grip_local);
    const left_hand = at(pose.origin, pose.basis, fore_local);
    const right_shoulder = v.eye.add(v.right.scale(0.26)).add(down.scale(0.4)).add(v.forward.scale(-0.04));
    const left_shoulder = v.eye.add(v.right.scale(-0.2)).add(down.scale(0.4)).add(v.forward.scale(0.02));
    const glove_r: Basis = .{ .x = pose.basis.x, .y = pose.basis.y, .z = pose.basis.z };
    const glove_l = Basis{ .x = pose.basis.y.neg(), .y = pose.basis.x, .z = pose.basis.z };

    fore_drop = 0;

    if (tossPhase(g)) |t| {
        if (t < toss_back) tossHand(r, v, t);

        fore_drop = toss_sink * (1 - easeInOut((t - toss_back) / (1 - toss_back)));
    }

    if (vmArms(r, v, spec, held.weapon, pose, grip_local, fore_local, if (art.stock != null) 1 - g.ads else 0)) return;

    if (blocky_hands) {
        const kb: f32 = if (spec.class == .pistol) 0.85 else 1;
        const gr = at(right_hand, pose.basis, .{ .y = -0.015, .z = 0.015 }).add(down.scale(0.03 * g.ads));
        const er = gr.add(down.scale(0.4)).add(pose.basis.z.scale(0.35)).add(v.right.scale(0.3));

        r.setSurface(.{ .roughness = 0.9 });

        limb(r, models.block_sleeve, gr.add(er.sub(gr).normalize().scale(0.05)), er, 0.06);
        r.draw(models.block_glove, mesh.transform(gr, pose.basis, kb * 1.2), false);

        return;
    }

    if (armModels()) |am| {
        r.setSurface(.{ .roughness = 0.9 });
        const ro: Vec3 = switch (spec.class) {
            .pistol => .{ .y = 0.05 - 0.03 * g.ads, .z = 0.04 },
            .melee => .{ .y = -0.02, .z = -0.03 - 0.07 * math.clamp01((len - 0.35) / 0.6) },
            else => .{ .y = 0.018, .z = 0.058 },
        };
        const lo: Vec3 = .{ .y = 0.005 - 0.035 * g.ads, .z = -0.02 * g.ads };

        const rs: f32 = if (spec.class == .pistol) arm_scale * (0.92 - 0.12 * g.ads) else arm_scale;

        const rb = if (spec.class == .melee) rotateBasis(pose.basis, pose.basis.x, melee_tilt) else pose.basis;

        r.drawModel(am[0], mesh.transform(at(right_hand, pose.basis, ro.add(r_off)), rb, rs));

        if (spec.class != .melee and spec.class != .pistol and !left_busy) {
            const reach_fwd = math.clamp01((-fore_local.z - 0.25) / 0.35);
            const lb = rotateBasis(pose.basis, pose.basis.z, (l_roll + l_roll_far * reach_fwd) * (1 - g.ads));

            r.drawModel(am[1], mesh.transform(at(left_hand, pose.basis, lo.add(l_off)), lb, arm_scale));
        }

        return;
    }

    if (handModels()) |hands| {
        const k: f32 = if (spec.class == .pistol) 0.9 else std.math.clamp((box.max.y - box.min.y) / 0.19, 0.7, 1.0) * 1.05;

        const cuff_r = at(right_hand, pose.basis, .{ .x = 0.004 * k, .y = -0.062 * k, .z = 0.05 * k });
        const end_r = cuff_r.add(down.scale(0.5)).add(pose.basis.z.scale(0.22)).add(v.right.scale(0.06));

        const sleeves = spec.class != .melee and g.ads < 0.3;

        r.setSurface(.{ .roughness = 0.9 });

        if (sleeves) limb(r, models.sleeve, cuff_r, end_r, 0.045);

        r.drawModel(hands[0], mesh.transform(right_hand, pose.basis, k));

        if (spec.class != .melee and spec.class != .pistol) {
            const cuff_l = at(left_hand, pose.basis, .{ .x = -0.015 * k, .y = -0.075 * k, .z = 0.065 * k });
            const end_l = cuff_l.add(down.scale(0.6)).add(pose.basis.z.scale(0.18)).add(v.right.scale(-0.05));

            r.setSurface(.{ .roughness = 0.9 });

            if (sleeves) limb(r, models.sleeve, cuff_l, end_l, 0.043);

            r.drawModel(hands[1], mesh.transform(left_hand, pose.basis, k));
        }

        return;
    }

    arm(r, models, right_shoulder, right_hand, v.right, down, glove_r);

    if (spec.class != .melee) arm(r, models, left_shoulder, left_hand, v.right.neg(), down, glove_l);
}

const Bed = struct { fine: bool = false, melting: bool = false, began: f32 = 0, drawn: u32 = 0 };
const BedGhost = struct { index: u16 = 0, fine: bool = false, distant: bool = false, rising: bool = false, share: f32 = 0 };
const bed_melt: f32 = 0.5;
var beds: [512]Bed = @splat(.{});
var bed_ghosts: [48]BedGhost = undefined;
var bed_ghost_n: usize = 0;
var bed_frame: u32 = 0;
var bed_eye: Vec3 = .{};

fn fineBed(c: *const models_mod.Chunk, index: usize, gap: f32, now: f32) bool {
    const b = &beds[index];
    const edge = chunk_near + c.r;
    const fresh = b.drawn == 0 or bed_frame -% b.drawn > 8;

    b.drawn = bed_frame;

    if (fresh or assets.mobile or c.hi.triangleCount == 0) {
        b.fine = gap < edge and c.hi.triangleCount > 0;
        b.melting = false;

        return b.fine;
    }

    if (b.melting and (now - b.began >= bed_melt or now < b.began)) b.melting = false;

    const want = gap < edge + if (b.fine) @as(f32, 4) else 0;

    if (!b.melting and want != b.fine and bed_ghost_n < bed_ghosts.len) {
        b.fine = want;
        b.melting = true;
        b.began = now;
    }

    if (!b.melting or bed_ghost_n == bed_ghosts.len) return b.fine;

    const along = (now - b.began) / bed_melt * 2;
    const rising = along < 1;

    bed_ghosts[bed_ghost_n] = .{
        .index = @intCast(index),
        .fine = if (rising) b.fine else !b.fine,
        .distant = gap - c.r > frontier_bake_distance,
        .rising = rising,
        .share = shared.terrain.smooth(0, 1, if (rising) along else 2 - along),
    };
    bed_ghost_n += 1;

    return if (rising) !b.fine else b.fine;
}

fn meltBeds(r: *gfx.Renderer) void {
    if (r.phase != .main or bed_ghost_n == 0) return;

    const glproc = @import("glproc.zig");

    r.setDetailMode(0);
    r.setPropDetail(false);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    r.blend(true);
    r.beginWorldBatch();

    for (bed_ghosts[0..bed_ghost_n]) |g| {
        const c = &models_mod.chunks[g.index];
        const ground = if (g.fine) c.hi else c.lo;
        const bounds = if (g.fine) c.hi_bounds else c.lo_bounds;

        if (ground.triangleCount == 0 or !gfx.boxVisible(bounds)) continue;

        glproc.blendShare(g.share);
        glproc.depthLean(if (g.rising) -1 else 1);
        r.drawTerrain(ground, mesh.identity, true, bounds.min.y, c.wet or !dry_skip, c.outside_study, g.distant, gfx.castTouches(bounds));
    }

    glproc.blendShare(null);
    glproc.depthLean(0);
    r.endWorldBatch();
    r.blend(false);
    bed_ghost_n = 0;
}

fn drawChunks(r: *gfx.Renderer, v: View) void {
    if (track.active()) return track.draw(r, v.eye);
    if (bigground.active()) return bigground.draw(r, v.eye);
    if (neoncity.active()) return neoncity.draw(r, v.eye);

    const fwd = Vec3{ .x = v.forward.x, .z = v.forward.z };
    const flen = fwd.length();
    const f = if (flen > 0.01) fwd.scale(1 / flen) else Vec3{ .z = 1 };
    const shadow = r.phase == .shadow;
    const visibility = if (shadow) pvs.View{} else pvs.fromEye(v.eye);
    const test_ridges = !shadow and propart.use_ridge and gfx.matchesCullEye(v.eye);
    const hills = !shadow and ridgeline.active();

    if (hills) ridgeline.look(v.eye);

    const Entry = struct {
        key: f32,
        dist: f32,
        index: u16,
        ground_visible: bool,
        fine: bool,

        fn less(_: void, a: @This(), b: @This()) bool {
            return a.key < b.key;
        }
    };
    var order: [512]Entry = undefined;
    var n: usize = 0;
    const clock: f32 = gfx.clock orelse @floatCast(rl.GetTime());

    if (!shadow) {
        const leap = v.eye.sub(bed_eye);

        bed_eye = v.eye;
        bed_frame +%= if (leap.dot(leap) > propart.melt_leap * propart.melt_leap) 16 else 1;
        bed_ghost_n = 0;
    }

    for (models_mod.chunks[0..@min(models_mod.chunks.len, order.len)], 0..) |*c, i| {
        const d = Vec3{ .x = c.cx - v.eye.x, .z = c.cz - v.eye.z };
        const key = d.dot(d);
        if (key > 760 * 760) continue;
        const dist = @sqrt(key);
        if (shadow) {
            if (dist > @max(200, propart.Props.shadow_reach) + c.r) continue;
        } else {
            if (flen > 0.9 and dist > c.r * 1.2 and d.scale(1 / dist).dot(f) < -0.35) continue;
            if (!gfx.sphereVisible(.{ .x = c.cx, .y = 20, .z = c.cz }, c.r + 45)) continue;
            if (!visibility.visible(.{ .x = c.cx, .z = c.cz }, c.r)) continue;
        }

        // Reject empty terrain-only chunks before sorting. The coarse
        // sphere also covers tall structures and extends beyond the mesh.
        const hi = if (shadow) dist < chunk_near + c.r and c.hi.triangleCount > 0 else fineBed(c, i, dist, clock);
        const land = if (hi) c.hi_bounds else c.lo_bounds;
        const ground_visible = on(4096) and (hi or c.lo.triangleCount > 0) and gfx.boxVisible(land) and !(hills and ridgeline.hides(land));
        if (!ground_visible and (c.things_n == 0 or dist >= chunk_things + c.r)) continue;

        order[n] = .{ .key = key, .dist = dist, .index = @intCast(i), .ground_visible = ground_visible, .fine = hi };
        n += 1;
    }

    std.mem.sort(Entry, order[0..n], {}, Entry.less);

    var deco = false;

    defer if (deco) r.setDeco(false);
    r.beginWorldBatch();
    defer r.endWorldBatch();

    for (order[0..n]) |entry| {
        const ci = entry.index;
        const c = &models_mod.chunks[ci];
        const dist = entry.dist;
        const near = dist < chunk_near + c.r;
        const hi = entry.fine;
        // Only already submitted fine terrain can hide a distant mesh.
        // Keep the fine patches themselves and all shadow passes intact.
        const behind_ridge = test_ridges and !near and !hi;

        const ground = if (hi) c.hi else c.lo;
        const bounds = if (hi) c.hi_bounds else c.lo_bounds;

        // On the mobile circuits the opaque road is the first split mesh.
        // Populate depth before shading the terrain it covers. Paint and
        // roadside details keep their normal ordering after the terrain.
        const draw_things = c.things_n > 0 and dist < chunk_things + c.r;
        const road_first = !shadow and draw_things and c.road_surface;
        if (road_first and gfx.boxVisible(c.things_bounds[0]) and !(behind_ridge and propart.ridgeHidesBox(v.eye, c.things_bounds[0]))) {
            if (!deco) {
                r.setDeco(true);
                deco = true;
            }
            r.drawRoadSurface(c.things[0], mesh.identity, dist < 220 + c.r, c.things_bounds[0]);
        }

        const slabs_first = !shadow and shared.terrain.current == .japan;

        for ([_]bool{ !slabs_first, slabs_first }) |terrain_turn| {
            if (terrain_turn) {
                if (entry.ground_visible and !(behind_ridge and propart.ridgeHidesBox(v.eye, bounds))) {
                    r.drawTerrain(ground, mesh.identity, near, bounds.min.y, c.wet or !dry_skip, c.outside_study, dist - c.r > frontier_bake_distance, gfx.castTouches(bounds));
                    if (hi and propart.use_ridge and c.whole and ci < models_mod.ridge_sections.len) {
                        propart.addRidge(v.eye, bounds, &models_mod.ridge_sections[ci]);
                    }
                }

                continue;
            }

            if (draw_things) {
                const first: usize = @intFromBool(road_first);
                for (c.things[first..c.things_n], c.things_bounds[first..c.things_n], first..) |m, piece, i| {
                    if (!gfx.boxVisible(piece) or (behind_ridge and propart.ridgeHidesBox(v.eye, piece)) or (hills and ridgeline.hides(piece))) continue;

                    if (!deco) {
                        r.setDeco(true);
                        deco = true;
                    }

                    const cast = shadow or dist < 220 + c.r;
                    const structure = assets.mobile and r.road_surface != null and gfx.combatMap() and !c.painted[i] and !c.logged[i];
                    const road = i == 0 and c.road_surface;
                    if (assets.mobile and !road and (structure or c.roadside[i]) and r.drawStaticChunk(m, piece)) continue;
                    if (road or structure)
                        r.drawRoadSurface(m, mesh.identity, cast, piece)
                    else if (assets.mobile and c.roadside[i])
                        r.drawRoadside(m, mesh.identity, cast)
                    else
                        r.draw(m, mesh.identity, cast);
                }
            }
        }
    }
}

pub fn bakeGround(r: *gfx.Renderer) void {
    const e = models_mod.ground_extent;
    const started = rl.GetTime();
    const generate = std.c.getenv("DF_GROUNDGEN");
    const frontier = @import("terrainlib.zig").even[3] > 0.5;

    if (!bigground.active() or bigground.relight) r.dropGround();

    if (models_mod.ground_n == 0 or e <= 0 or (if (bigground.active()) !bigground.relight else models_mod.chunks.len == 0) or (@import("walkcam.zig").setting("DF_NOBAKE", "debug.df.nobake") orelse 0) > 0) return;
    if (frontier and !r.canBakeFrontier(generate != null)) return;

    if (r.environment.id == .midday and (assets.mobile or std.c.getenv("DF_LITFILE") != null) and generate == null) {
        if (groundbake.load(!frontier)) |b| {
            r.useGroundLit(b.color, b.code, b.expanded_chroma);
            groundTime("loaded", started);

            return;
        }
    }
    const cam: rl.Camera3D = .{ .position = .{ .x = 0, .y = if (bigground.active()) @max(400, bigground.peak() + 60) else 400, .z = 0 }, .target = .{ .x = 0, .y = 0, .z = 0 }, .up = .{ .x = 0, .y = 0, .z = -1 }, .fovy = e * 2, .projection = rl.CAMERA_ORTHOGRAPHIC };
    const had_post = r.post;

    r.post = false;
    defer r.post = had_post;

    const bed = models_mod.racewayBed();

    defer if (bed) |m| rl.UnloadMesh(m);

    if (r.beginRoadBake()) |receiver| {
        // Match tools/rebake.py's road color resolution. Keep only the
        // mipmapped color texture after this pass, never a CPU copy.
        const road = rl.LoadRenderTexture(1024, 1024);
        if (road.id != 0 and road.texture.id != 0 and rlgl.rlFramebufferComplete(road.id)) {
            drawGroundBake(r, cam, road, bed, true);
            r.endRoadBake(receiver, finishGroundBake(road));
        } else {
            if (road.id != 0) rl.UnloadRenderTexture(road);
            r.endRoadBake(receiver, .{});
        }
    }

    if (frontier and generate == null and (!assets.mobile or !r.canBakeFrontier(true))) return;
    // Frontier's receiver only needs the same color map as the packaged
    // bake. Other maps keep the full resolution classifier in alpha.
    const high = !assets.mobile and generate == null and !frontier and !bigground.active() and gfx.combatMap();
    const size = if (frontier and generate == null) 1024 else if (high) r.static_size else ground_lit_size;
    const target = rl.LoadRenderTexture(size, size);
    if (target.id == 0) return;
    if (target.texture.id == 0 or !rlgl.rlFramebufferComplete(target.id)) {
        rl.UnloadRenderTexture(target);
        return;
    }

    r.ground_bake = .baking;
    const pools = @import("lampwash.zig").wanted(r);
    const lamp_grid = r.lamps.params;

    if (pools) r.lamps.params[2] = 0;

    drawGroundBake(r, cam, target, bed, false);
    r.lamps.params = lamp_grid;

    if (bigground.active()) @import("lava.zig").glow(r, cam, target);
    if (pools) @import("lampwash.zig").pour(target, cam);

    if (generate) |dir| {
        const folder = std.mem.sliceTo(dir, 0);
        groundbake.save(target.texture, folder);

        if (r.bakingRoad()) {
            drawGroundBake(r, cam, target, bed, true);
            groundbake.saveRoad(target.texture, folder);
        }

        std.process.exit(0);
    }

    const color = finishGroundBake(target);
    r.useGroundLit(color, if (frontier) .{} else color, false);
    groundTime("baked", started);
}

fn finishGroundBake(target: rl.RenderTexture2D) rl.Texture2D {
    // The framebuffer owns the temporary depth buffer. Detach color before
    // releasing it so the receiver can own just the mip chain.
    rlgl.rlFramebufferAttach(target.id, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rlgl.rlUnloadFramebuffer(target.id);
    var color = target.texture;
    rl.GenTextureMipmaps(&color);
    rl.SetTextureFilter(color, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(color, rl.TEXTURE_WRAP_CLAMP);
    return color;
}

fn drawGroundBake(r: *gfx.Renderer, cam: rl.Camera3D, target: rl.RenderTexture2D, bed: ?rl.Mesh, road: bool) void {
    rl.BeginTextureMode(target);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });
    r.begin(cam, 0);
    rlgl.rlDisableColorBlend();

    if (shared.terrain.current == .alpine and !road) {
        const stretch = models_mod.ground_extent / shared.terrain.half;

        rlgl.rlDisableDepthMask();
        drawBakeChunks(r, .{ .m0 = stretch, .m5 = 1, .m10 = stretch, .m15 = 1 }, road);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthMask();
    }

    drawBakeChunks(r, mesh.identity, road);

    if (bed) |m| {
        if (road)
            r.drawRoadSurface(m, mesh.identity, false, null)
        else
            r.drawTerrain(m, mesh.identity, true, 0, !dry_skip, false, false, true);
    }

    rlgl.rlEnableColorBlend();
    r.end();
    rl.EndTextureMode();
}

fn drawBakeChunks(r: *gfx.Renderer, transform: rl.Matrix, road: bool) void {
    if (bigground.active()) return bigground.drawBake(r);

    for (models_mod.chunks) |c| {
        const hi = c.hi.triangleCount > 0;
        const ground = if (hi) c.hi else c.lo;
        const bounds = if (hi) c.hi_bounds else c.lo_bounds;

        if (ground.triangleCount == 0) continue;

        if (road)
            r.drawRoadSurface(ground, transform, false, null)
        else
            r.drawTerrain(ground, transform, true, bounds.min.y, c.wet or !dry_skip, false, false, true);
    }
}

fn groundTime(how: []const u8, started: f64) void {
    var line: [96]u8 = undefined;

    rlgl.rlDrawRenderBatchActive();
    glFinish();

    const text = std.fmt.bufPrintSentinel(&line, "GROUND: {s} {s} in {d:.1} ms", .{ how, @tagName(shared.terrain.current), (rl.GetTime() - started) * 1000 }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, text.ptr);
}

extern fn glFinish() callconv(.c) void;

const ground_lit_size: c_int = 2048;

fn dust(eye: Vec3, t: f32) void {
    const cur = shared.terrain.current;

    if (cur != .facility and cur != .conquest) return;

    const inside = indoors(eye);
    const span: f32 = if (inside) 18 else 26;
    const col: rl.Color = if (inside) .{ .r = 236, .g = 228, .b = 204, .a = 150 } else .{ .r = 214, .g = 198, .b = 160, .a = 130 };

    for (0..70) |i| {
        const f: f32 = @floatFromInt(i);
        const hx = @abs(@mod(@sin(f * 12.9898) * 43758.5453, 1.0));
        const hz = @abs(@mod(@sin(f * 78.233) * 24634.634, 1.0));
        const hy = @abs(@mod(@sin(f * 39.425) * 14325.159, 1.0));
        const x = eye.x - span / 2 + @mod(hx * span + t * (0.35 + hy * 0.4) - eye.x, span);
        const z = eye.z - span / 2 + @mod(hz * span + t * 0.15 - eye.z, span);
        const y = eye.y - 1.2 + @mod(hy * 5 + @sin(t * 0.6 + f) * 0.3, 5);
        const sz: f32 = 0.025 + hy * 0.02;

        rl.DrawCubeV(.{ .x = x, .y = y, .z = z }, .{ .x = sz, .y = sz, .z = sz }, col);
    }
}

fn indoors(eye: Vec3) bool {
    for (shared.world.hangar_zones[0..shared.world.hangar_count]) |h| {
        if (@abs(eye.x - h[0]) < 13.6 and @abs(eye.z - h[1]) < 9.4 and eye.y < h[2] + 9.5) return true;
    }

    return shared.terrain.current == .facility and @abs(eye.x) < 56 and @abs(eye.z) < 44 and eye.y < 17;
}

pub const Panorama = View;

pub fn statics(r: *gfx.Renderer, models: anytype, scenery: *propart.Props, v: View) void {
    scenery.draw(r, v.eye, v.forward);
    r.setDeco(true);
    r.draw(models.world, mesh.identity, true);

    for (models_mod.extraMeshes()) |em| r.draw(em, mesh.identity, true);

    r.setDeco(false);

    if (shared.terrain.current != .courtyard) drawChunks(r, v);
}

pub fn groundCasters(r: *gfx.Renderer, models: anytype, v: View) void {
    r.setDeco(true);
    r.draw(models.world, mesh.identity, true);

    for (models_mod.extraMeshes()) |em| r.draw(em, mesh.identity, true);

    r.setDeco(false);
    drawChunks(r, v);
}

pub fn panorama(r: *gfx.Renderer, set: models_mod.Scenery, scenery: *propart.Props, v: View) void {
    sceneryView(r, set, scenery, v, false);
}

pub fn sceneryView(r: *gfx.Renderer, set: models_mod.Scenery, scenery: *propart.Props, v: View, comptime reflect_water: bool) void {
    r.ambientBoost(1);
    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
    r.setPropDetail(true);

    if (on(4)) scenery.draw(r, v.eye, v.forward);

    r.setPropDetail(false);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    r.setDeco(true);

    if (on(16) and !neoncity.active()) {
        r.draw(set.world, mesh.identity, true);

        for (models_mod.extraMeshes()) |em| r.draw(em, mesh.identity, true);
    }

    r.setDeco(false);

    if (on(2)) drawChunks(r, v);

    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
    r.setPropDetail(true);

    if (on(4)) scenery.drawFootings(r, v.eye, v.forward);

    if (on(8)) raceside.draw(r, v.eye);

    r.setPropDetail(false);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    if (reflect_water and r.phase == .main and !neoncity.active()) r.captureSea() else deepwater.drop();
    drawBackdrop(r, set.backdrop, scenery);

    if (on(4)) scenery.drawGlass(r, v.eye, v.forward);
}

fn drawMelts(r: *gfx.Renderer, scenery: *propart.Props, where: propart.Props.Where) void {
    meltBeds(r);
    if (where != .dry) raceside.drawMelts(r);

    scenery.drawMelts(r, where);
}

fn drawBackdrop(r: *gfx.Renderer, backdrop: rl.Mesh, scenery: *propart.Props) void {
    const shore = shared.terrain.sea() != null and !neoncity.active() and !bigground.active();

    defer if (!shore) drawMelts(r, scenery, .all);

    if (shared.terrain.current == .neon_race) {
        if (on(1)) r.drawSky();
        if (on(256) and r.phase != .shadow) @import("skyline.zig").draw(r, gfx.cullEye());
        return;
    }

    if (neoncity.active()) return neoncity.backdrop(r, gfx.cullEye());

    if (shared.terrain.sea() == null) {
        if (on(256)) r.draw(backdrop, mesh.identity, false);
        if (on(1)) r.drawSky();
        return;
    }

    if (bigground.active() and r.phase != .shadow) return bigground.backdrop(r, gfx.cullEye(), on(1), on(256));
    if (on(256)) farshore.draw(r);
    if (on(256)) camphills.draw(r);
    if (on(1)) r.drawSky();

    drawMelts(r, scenery, .wet);

    defer scenery.drawMelts(r, .dry);

    if (!on(256) or r.phase == .shadow) return;

    // Resolve over the opaque bed, feet and wheels, leaving the original
    // scene depth available to transparent effects and the shoreline.
    r.setSea(true);
    r.blend(true);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    if (deepwater.on()) r.drawOpenSea(backdrop, mesh.identity) else r.draw(backdrop, mesh.identity, false);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    r.blend(false);
    r.setSea(false);
}

pub var clean_shot = false;
pub var chunk_near: f32 = 140;
const frontier_bake_distance: f32 = 85;
pub var dry_skip = false;
pub var chunk_things: f32 = 480;

pub var part_ms: [7]f32 = @splat(0);
pub var test_models: [6]?rl.Model = @splat(null);
pub var test_spots: [6]rl.Matrix = undefined;
pub var test_authored = false;
pub var skip: u32 = 0;

const race_gun = weapons.indexOf("Nine");
var race_tracks: [shared.race.racer_count]soldier.Track = @splat(.{ .clip = .drive, .prev = .drive });
var race_aim: [shared.race.racer_count][3]f32 = @splat(.{ 0, 0, 0 });

const Leaner = struct { seat: Vec3, body: Basis, brace: f32 };

fn leanOut(cars: *const vehicleart.Art, car: shared.vehicle.Vehicle, basis: Basis, seat: Vec3, slot: u8, amount: f32, dir: Vec3) Leaner {
    const k = amount * amount * (3 - 2 * amount);
    const s = car.spec();
    const side = driving.windowSide(slot);
    const turn = std.math.atan2(dir.dot(basis.x), dir.dot(basis.z));
    const sill = @import("carwindows.zig").sillHeight(car.kind, slot) orelse s.height * 0.7;
    const edge = if (cars.models[car.kind]) |art| art.windows.sillEdge(slot) else null;
    // Keep the hip joint inside by about half a pelvis so the outer hip rests against the door.
    const out = (edge orelse s.width * 0.42) - 0.14 - 0.36;
    const rise = sill + 0.04 - s.seat;

    // Lift onto the sill before rotating the torso through the open window.
    const reach = k * k * (2 - k);
    var body = rotateBasis(basis, basis.z, -side * 0.68 * reach);
    body = rotateBasis(body, basis.y, (side * 0.18 - @sin(turn) * 0.3) * k);

    return .{
        .seat = seat.add(basis.x.scale(side * out * reach)).add(basis.y.scale(rise * k)).add(basis.z.scale(0.04 * reach)),
        .body = body,
        .brace = side * easeInOut((reach - 0.42) / 0.58),
    };
}

fn windowOpening(g: *const Game, slot: usize) vehicleart.Opening {
    if (driving.seat == slot) return .{ .seat = driving.place, .amount = driving.lean };
    if (g.racing and slot < shared.race.racer_count and !g.race.crashed(slot)) return .{ .amount = brawl.riderLean(slot, g.accumulator / movement.dt) };
    return .{};
}

fn raceRiders(r: *gfx.Renderer, rig: *soldier.Rig, kit: soldier.Kit, models: *const Models, arts: *const [weapons.count]gunart.Art, cars: *const vehicleart.Art, g: *const Game, eye: Vec3, dt: f32) void {
    const alpha = g.accumulator / movement.dt;
    const keep_track = rig.rider;
    const keep = .{ rig.aim_w, rig.aim_yaw, rig.aim_pitch };

    for (g.vehicles[0..shared.race.racer_count], 0..) |raw, i| {
        const car = raw.eased(alpha);
        const two = car.twoWheeled();
        const airy = two or buggy.is(car.kind);
        const exposed = airy or vehicleart.heroes[car.kind].open_roof;

        if (two and brawl.tumbles[i].active) {
            const t = brawl.tumbles[i];
            const at = t.prev.lerp(t.pos, alpha);
            const gap = at.sub(eye).length();
            const limit: f32 = if (r.phase == .shadow) 30 else 90;

            const visible = if (r.phase == .shadow) gfx.inDynamic(at, 3) else gap < 4 or gfx.sphereVisible(at, 1.4);
            if (gap < limit and visible) {
                const flat = Basis.yawed(t.yaw);
                const look = if (driving.seat == i) settings.character else soldier.lookOf(g.bots.items[i], i);
                const colors = if (driving.seat == i) settings.outfit() else soldier.colorsOf(g.bots.items[i], i);

                soldier.drawThrown(r, rig, kit, look, colors, at, rotateBasis(flat, flat.x, t.flip()), t.pose(), t.roll);

                if (r.phase == .main) vehicleart.riderShadow(at, t.yaw);
            }
        }

        if (driving.seat == i or !car.alive() or g.race.crashed(i) or (two and brawl.tumbles[i].active)) continue;

        const f = brawl.fighter(i);
        const lean = brawl.riderLean(i, alpha);
        const gap = car.pos.sub(eye).length();
        const limit: f32 = if (r.phase == .shadow) 30 else if (exposed or lean > 0.05) 90 else 30;

        if (gap > limit or (r.phase == .shadow and !gfx.inDynamic(car.pos, 4))) continue;

        if (gap > 4 and r.phase != .shadow and !gfx.sphereVisible(car.pos.add(.{ .y = 1 }), 2)) continue;

        const basis = vehicleart.bodyBasis(car);

        if (!exposed and lean <= 0.01 and gap > 9 and car.pos.sub(eye).dot(basis.z) > gap * 0.94) continue;

        var seat_at = driving.riderPoint(car, alpha, 0, basis);
        var body = basis;
        var brace: f32 = 0;
        var aim: ?Vec3 = null;

        if (!airy and lean > 0.01) {
            const dir = shared.math.lookDir(car.yaw + f.aim_yaw, f.aim_pitch);
            const pose = leanOut(cars, car, basis, seat_at, 0, lean, dir);

            seat_at = pose.seat;
            body = pose.body;
            brace = pose.brace;

            if (lean > 0.3) aim = dir;
        } else if (airy and !two and lean > 0.3) {
            aim = shared.math.lookDir(car.yaw + f.aim_yaw, f.aim_pitch);
        }

        nitro.pose(car, alpha, &seat_at, &body);

        rig.rider = race_tracks[i];
        rig.aim_w = race_aim[i][0];
        rig.aim_yaw = race_aim[i][1];
        rig.aim_pitch = race_aim[i][2];
        const carried: u8 = if (f.tool.gun()) f.tool.weapon() else race_gun;

        brawlart.loaded = f.rounds() > 0;
        brawlart.job = if (two) null else brawlpose.reloadJob(f);
        brawlart.racing = true;
        defer brawlart.racing = false;

        soldier.drawRider(r, rig, kit, models, arts, soldier.lookOf(g.bots.items[i], i), soldier.colorsOf(g.bots.items[i], i), seat_at.sub(.{ .y = vehicleart.sag(car) }), body, driving.riderDrop(car), driving.riderPose(g, i, 0), carried, aim, f.shot / 0.16, brace, dt);
        race_tracks[i] = rig.rider;
        race_aim[i] = .{ rig.aim_w, rig.aim_yaw, rig.aim_pitch };

        if (two) brawlart.draw(r, i, rig.grips, body);
    }

    if (r.phase == .main) vehicleart.flushShadows(r);

    rig.rider = keep_track;
    rig.aim_w = keep[0];
    rig.aim_yaw = keep[1];
    rig.aim_pitch = keep[2];
}

fn drawSoldiers(r: *gfx.Renderer, rig: *soldier.Rig, kit: soldier.Kit, models: *const Models, arts: *const [weapons.count]gunart.Art, g: *const Game, eye: Vec3, me: ?game_mod.Bot, show_self: bool, weapon_aim: ?Vec3) void {
    @call(.never_inline, soldier.draw, .{ r, rig, kit, models, arts, g, eye, me, show_self, weapon_aim, g.accumulator / movement.dt });

    vehicleart.eye = eye;

    if (r.phase == .main) vehicleart.flushShadows(r);
}

pub fn updateGaits(rig: *soldier.Rig, g: *const Game, dt: f32) void {
    if (on(32)) soldier.updateGaits(rig, g, selfOf(g), dt);
}

fn selfOf(g: *const Game) ?game_mod.Bot {
    if (g.racing or driving.driving() or air.flying() or dronemode.active or battle.aboard() or g.dead > 0) return null;

    const a = g.arsenal;

    return .{
        .active = true,
        .body = g.player,
        .human = true,
        .prev = g.prev_pos,
        .yaw = g.yaw + self_turn,
        .pitch = g.pitch + g.recoil,
        .weapon = if (swordmode.active()) swordmode.weapon(swordmode.you) else a.current().weapon,
        .dead = if (swordmode.active()) swordmode.fallen(swordmode.you) else -1,
        .turn = a.turn,
        .reload = if (a.reloading > 0) a.reloading else 0,
        .shot = a.flash,
        .seen = if (g.shoulder_aim or a.swing > 0) 1 else 0,
        .look = settings.character,
        .colors = settings.outfit(),
    };
}

fn on(bit: u32) bool {
    return skip & bit == 0;
}
var part_t: f64 = 0;
pub var part_tris: [7]u64 = @splat(0);
pub var rider_tris: u64 = 0;
pub var car_tris: u64 = 0;
var part_tris_at: u64 = 0;

fn mark(i: usize) void {
    const now = rl.GetTime();

    if (i > 0) {
        part_ms[i - 1] += @floatCast(now - part_t);
        part_tris[i - 1] += gfx.draw_tris -| part_tris_at;
    }

    part_t = now;
    part_tris_at = gfx.draw_tris;

    if (i > 0 and i < 7) gpuparts.cut(([7]gpuparts.Part{ .start, .world, .props, .forest, .cars, .soldiers, .effects })[i]);
}

fn riderHidden(r: *const gfx.Renderer, car: shared.vehicle.Vehicle, eye: Vec3, racing: bool) bool {
    const dist = car.pos.distance(eye);

    if (r.phase == .shadow) return dist > 80 or !gfx.inDynamic(car.pos, 3);

    if (dist > @as(f32, if (racing) 650 else 220)) return true;

    if (dist > 6 and (!gfx.sphereVisible(car.pos, 6) or !pvs.visible(eye, car.pos, 4))) return true;

    return dist > 8 and r.phase == .main and occlude.around(car.pos, 7, 2, 6);
}

fn nearestCars(g: *const Game, eye: Vec3) [shared.vehicle.count]usize {
    var order: [shared.vehicle.count]usize = undefined;
    var gaps: [shared.vehicle.count]f32 = undefined;

    for (g.vehicles, 0..) |car, i| {
        const away = car.pos.sub(eye);
        const gap = away.dot(away);
        var at = i;

        while (at > 0 and gaps[at - 1] > gap) : (at -= 1) {
            gaps[at] = gaps[at - 1];
            order[at] = order[at - 1];
        }

        gaps[at] = gap;
        order[at] = i;
    }

    return order;
}

pub fn headlights(r: *const gfx.Renderer, g: *const Game, eye: Vec3) void {
    gfx.headlamps = @splat(@splat(0));
    const level = vehicleart.lampLevel(r);
    if (level <= 0 or (!g.racing and !battle.active())) return;

    var count: usize = 0;
    const order = nearestCars(g, eye);
    for (0..order.len + 1) |j| {
        const i = if (j == 0) driving.seat orelse continue else order[j - 1];
        if (j > 0 and driving.seat == i) continue;
        const car = &g.vehicles[i];
        if (!car.occupied or !car.alive() or car.rush.wrecked() or car.rush.air != .none) continue;
        const away = car.pos.sub(eye);
        if (away.dot(away) > 80 * 80) continue;

        const shown = car.eased(g.accumulator / movement.dt);
        const spec = shown.spec();
        const axis = shown.nose();
        const grade = std.math.clamp(if (shown.remote) shown.pitch else shown.ground_pitch, -0.45, 0.45);
        const front = spec.length * 0.46;
        const lamp = shown.pos.add(axis.scale(front));
        const high = std.math.clamp(spec.height * 0.46, 0.55, 0.92);
        const strength = level * (if (j == 0) @as(f32, 1) else 0.72);
        gfx.headlamps[count] = .{ lamp.x, lamp.y + high + front * grade, lamp.z, strength };
        gfx.headlamps[count + 1] = .{ axis.x, grade, axis.z, spec.width * 0.64 };
        count += 2;
        if (count == gfx.headlamps.len) break;
    }
}

// The player's opaque chassis covers the most expensive part of the ground.
// Reserve this ordering for the normal chase pass. Keep wrecks, cockpit,
// secondary views, weapons and blended glass on their original path.
fn stageDriver(r: *const gfx.Renderer, g: *const Game, v: View) bool {
    if (r.phase != .main or r.skip or g.racing or (if (assets.mobile) !bigground.active() else !battle.active()) or !on(1024) or
        driving.camera != .chase or driving.place != 0 or nitrofx.pass != .all or !gfx.matchesCullEye(v.eye) or
        dronemode.active or air.flying() or gpuparts.plain()) return false;
    const car = driving.current(g) orelse return false;
    return car.alive() and !car.twoWheeled() and !car.smash.on() and !car.rush.wrecked() and car.pos.distance(v.eye) <= @as(f32, if (assets.mobile) 16 else 8);
}

const VehiclePass = enum { ordinary, driver, remaining };

fn drawVehicles(r: *gfx.Renderer, cars: *const vehicleart.Art, g: *const Game, v: View, panes: ?*vehicleart.Panes, pass: VehiclePass) void {
    const casting = r.phase == .shadow;
    vehicleart.eye = v.eye;
    vehicleart.soft_on = on(2048);

    if (r.phase == .main and pass != .remaining) vehicleart.rank(&g.vehicles);
    if (r.phase == .main and ridgeline.active()) ridgeline.look(v.eye);

    const cars_from = gfx.draw_tris;

    if (vehicleart.warm_pending and r.phase == .main) vehicleart.warm(r, cars);

    const driver = [_]usize{driving.seat orelse 0};
    const order: []const usize = if (pass == .driver) &driver else &nearestCars(g, v.eye);
    for (order) |car_i| {
        if (!on(1024)) break;

        const car = g.vehicles[car_i];

        if (g.racing and driving.camera == .hood and driving.place == 0 and driving.seat == car_i) continue;

        if (nitrofx.pass == .world and r.phase == .main and car_i == driving.seat) continue;

        const to = car.pos.sub(v.eye);
        const dist = to.length();
        const limit: f32 = if (r.phase == .shadow) 80 else if (g.racing) 650 else 220;

        if (dist > limit or (casting and !gfx.inDynamic(car.pos, 3))) continue;

        if (dist > 6 and r.phase != .shadow and (!gfx.sphereVisible(car.pos, 6) or !pvs.visible(v.eye, car.pos, 4))) continue;

        if (dist > 40 and r.phase == .main and ridgeline.active() and ridgeline.buries(car.pos.add(.{ .y = 1 }), 4)) continue;

        if (dist > 8 and r.phase == .main and occlude.around(car.pos, 7, 2, 6)) continue;

        vehicleart.draw_slot = car_i;
        r.standAt(car.pos.add(.{ .y = 1 }));
        if (!assets.mobile and g.racing and r.phase == .main and car.occupied and dist < 60) r.carMotion(&car, car_i == driving.seat, g.accumulator / movement.dt);
        const shown = if (g.racing) nitrofx.showBurningCar(car, car_i) else car;
        if (pass == .remaining and car_i == driving.seat) {
            panes.?.draw(r, cars);
        } else {
            vehicleart.drawBody(r, cars, shown, g.accumulator / movement.dt, windowOpening(g, car_i), if (car.racing or pass == .driver) panes else null);
        }
        if (pass == .driver) continue;
        @import("carguns.zig").draw(r, car, car_i, g.accumulator / movement.dt, dist);
    }

    if (pass != .driver) @import("wreckparts.zig").draw(r, cars, v.eye, g.accumulator / movement.dt);

    if (r.phase == .main) car_tris += gfx.draw_tris -| cars_from;
}

pub fn scene(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, scenery: *propart.Props, rig: *soldier.Rig, kit: soldier.Kit, cars: *const vehicleart.Art, g: *const Game, view: View, rider_aim: Vec3, dt: f32) void {
    if (@import("jetmode.zig").active) return @import("jetmode.zig").scene(r, models, g);

    mark(0);

    if (r.phase == .main) vehicleart.stepBrakes(dt);

    const third = view.thirdPerson();
    const v = if (view.shoulder_distance > 0) thirdView(view) else view;

    const casting = r.phase == .shadow;

    // On mobile the opaque foreground can reject covered scene fragments
    // in the same depth attachment. Keep blended effects after the world.
    const handheld = !casting and !dronemode.active and !driving.driving() and !air.flying() and
        !clean_shot and on(64) and g.scopeCover() < 1 and !third and !swordmode.active();
    const early = (gfx.combatMap() or !assets.mobile and bigground.active()) and !gpuparts.plain() and r.phase == .main and
        !r.in_post and !g.racing and handheld and !aimdebug.on and g.arsenal.spec().class != .launcher;
    var pending_flash: ?Vec3 = null;
    if (early) {
        const projection = rlgl.rlGetMatrixProjection();
        feel.muzzle_seen = null;
        pending_flash = drawForeground(r, models, arts, g, v, true);
        r.resumeWorld(projection);
        mark(7);
    }

    // Only the opaque cars write depth here. Contact shadows and windows
    // still need the world underneath, and keep their usual late pass.
    var panes: vehicleart.Panes = .{};
    const early_cars = g.racing and r.phase == .main and
        (shared.terrain.current == .forest_race or shared.terrain.current == .desert_race or shared.terrain.current == .neon_race);
    const driver_first = stageDriver(r, g, v);
    if (early_cars or driver_first) {
        r.setDetailMode(0);
        r.setSurface(.{ .roughness = 0.5 });
        r.setSheen(0.75);
        drawVehicles(r, cars, g, v, &panes, if (driver_first) .driver else .ordinary);
        r.setSheen(0);
        mark(4);
    }
    propart.beginRidge(g.racing and r.phase == .main and !r.skip and on(2) and gfx.matchesCullEye(v.eye) and !rlgl.rlIsStereoRenderEnabled());
    defer propart.use_ridge = false;
    const props_after_ground = assets.mobile and g.racing and (shared.terrain.current == .desert_race or shared.terrain.current == .forest_race or shared.terrain.current == .neon_race);

    r.ambientBoost(if (indoors(v.eye)) 1.8 else 1);
    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
    r.setPropDetail(true);
    if (on(4) and !casting and !props_after_ground) scenery.draw(r, v.eye, v.forward);

    for (test_models, test_spots) |m, at| {
        if (m) |model| {
            if (test_authored) {
                r.fillBoost(gfx.vehicle_fill);
                r.gunMaps(true);
                r.drawAuthoredModel(model, at);
                r.gunMaps(false);
                r.fillBoost(1);
            } else r.drawModel(model, at);
        }
    }
    mark(2);
    const crowns = on(4) and bigground.active();
    const crowns_late = crowns and assets.mobile and !casting and isleforest.behind(v.eye);
    if (crowns and !crowns_late) isleforest.draw(r, v.eye, scenery);
    if (crowns and !casting) @import("flora.zig").draw(r, v.eye);
    if (on(8) and !casting) @import("blades.zig").draw(r, v.eye);
    if (on(8)) if (bigground.active()) isleturf.draw(r, v.eye) else cover.draw(r, v.eye);
    if (on(8)) raceside.draw(r, v.eye);
    mark(3);
    r.setPropDetail(false);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    r.setDeco(true);

    if (on(16) and !casting and !neoncity.active()) r.draw(models.world, mesh.identity, true);

    if (!casting and !neoncity.active()) {
        for (models_mod.extraMeshes()) |em| r.draw(em, mesh.identity, true);
    }

    r.setDeco(false);

    if (shared.terrain.current != .courtyard and on(2) and !casting) drawChunks(r, v);

    if (crowns_late) {
        r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
        r.setPropDetail(true);
        isleforest.draw(r, v.eye, scenery);
        r.setPropDetail(false);
        r.setSurface(.{ .roughness = 1, .metallic = 0 });
    }

    if (casting and on(2)) trackside.drawShadow(r);

    if (on(4) and !casting) {
        r.setDetailMode(0);
        r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
        r.setPropDetail(true);
        if (props_after_ground) {
            mark(1);
            scenery.draw(r, v.eye, v.forward);
            mark(2);
        }
        scenery.drawFootings(r, v.eye, v.forward);
        r.setPropDetail(false);
    }

    mark(1);
    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.5 });

    for (g.drops.items) |d| {
        if (!d.active) continue;

        const gap = d.pos.sub(v.eye).length();

        if (casting and !gfx.inDynamic(d.pos, 1)) continue;

        if (gap > 90 or (gap > 3 and !casting and (!gfx.sphereVisible(d.pos, 1.5) or !pvs.visible(v.eye, d.pos, 1)))) continue;

        if (r.phase == .main and gap > 3 and occlude.around(d.pos, 2.5, 1.5, 6)) continue;

        const bob: Vec3 = .{ .y = @sin(d.phase * 1.3) * 0.08 };

        const near = gap < 40;

        skin = if (near) d.held.rarity else .common;
        drawGun(r, models, arts, d.held.weapon, d.pos.add(bob), Basis.yawed(d.phase), 1.6 * shownScale(d.held.weapon));
        skin = .common;

        if (near) r.draw(models.beams[@backingInt(d.held.rarity)], mesh.transform(d.pos, Basis.world, 1), false);
    }

    if (!g.racing) jumppadart.solid(r, v.eye);

    courtfx.solid(r, g);

    if (g.racing and !brawl.disabled) {
        brawlart.pickups(r, models, arts, v.eye, g.time);
        brawlart.rockets(r, models, arts, g.accumulator, g.time);
    }

    r.setSheen(0.75);

    air.view_eye = v.eye;
    const late_from = gfx.draw_tris;
    if (early_cars) panes.draw(r, cars) else drawVehicles(r, cars, g, v, if (driver_first) &panes else null, if (driver_first) .remaining else .ordinary);

    if (r.phase == .main) {
        const shadows_from = if (early_cars) late_from else gfx.draw_tris;
        vehicleart.flushShadows(r);
        car_tris += gfx.draw_tris -| shadows_from;
    }

    if (g.racing) nitrofx.solid(r, cars, g, v.eye);

    air.draw(r, models, g.accumulator / movement.dt);
    parachute.draw(r, g, v.eye);
    arms_mod.draw(r, g, v.eye, g.accumulator / movement.dt);
    r.setSheen(0);

    if (driving.current(g)) |raw| {
        const alpha = g.accumulator / movement.dt;
        const car = raw.eased(alpha);
        const basis = vehicleart.bodyBasis(car);
        const aiming = g.ads > 0.3 or g.arsenal.flash > 0 or driving.lean > 0.3;
        const s = car.spec();
        const drop = driving.riderDrop(car);
        var seat_at = driving.riderPoint(car, alpha, driving.place, basis);
        var body = basis;
        var brace: f32 = 0;

        const leaning = driving.lean > 0.01 and !car.twoWheeled() and !buggy.is(car.kind);

        if (g.racing and leaning) {
            const pose = leanOut(cars, car, basis, seat_at, driving.place, driving.lean, rider_aim);

            seat_at = pose.seat;
            body = pose.body;
            brace = pose.brace;
        } else if (leaning) {
            const k = driving.lean;
            const k2 = k * k * (3 - 2 * k);
            const side = driving.windowSide(driving.place);
            const out = side * (s.width * 0.5 + 0.05) - s.seat_x * side;
            const flat = Vec3{ .x = rider_aim.x, .z = rider_aim.z };
            const turn = std.math.atan2(flat.dot(basis.x), flat.dot(basis.z));

            seat_at = seat_at.add(basis.x.scale(out * k2)).add(basis.y.scale(@max(0.42, s.height * 0.3) * k2));
            body = rotateBasis(body, basis.z, -side * 0.55 * k2);
            body = rotateBasis(body, basis.y, -turn * 0.7 * k2);
        }

        nitro.pose(car, alpha, &seat_at, &body);

        const thrown = g.racing and car.twoWheeled() and (g.race.crashed(driving.seat.?) or brawl.tumbles[driving.seat.?].active);
        const show_rider = !thrown and !car.rush.wrecked() and !(g.racing and driving.place == 0 and driving.camera == .hood);

        const mine = brawl.fighter(driving.seat.?);
        const held_gun = if (!g.racing) g.arsenal.current().weapon else if (mine.tool.gun()) mine.tool.weapon() else race_gun;
        const kick = if (g.racing) mine.shot / 0.16 else g.arsenal.flash / 0.05;

        brawlart.loaded = g.racing and mine.rounds() > 0;
        brawlart.job = if (g.racing and !car.twoWheeled()) brawlpose.reloadJob(mine) else null;
        brawlart.racing = g.racing;
        defer brawlart.racing = false;

        if (show_rider and std.c.getenv("DF_NORIDER") == null) {
            soldier.drawRider(r, rig, kit, models, arts, settings.character, settings.outfit(), seat_at, body, drop, driving.riderPose(g, driving.seat.?, driving.place), held_gun, if (aiming) rider_aim else null, kick, brace, dt);

            if (g.racing and car.twoWheeled()) brawlart.draw(r, driving.seat.?, rig.grips, body);
        }
    }

    const riders_from = gfx.draw_tris;

    if (g.racing and !brawl.disabled) raceRiders(r, rig, kit, models, arts, cars, g, v.eye, dt);

    if (r.phase == .main) rider_tris += gfx.draw_tris -| riders_from;

    const aim_w = rig.aim_w;
    const aim_yaw = rig.aim_yaw;
    const aim_pitch = rig.aim_pitch;

    for (g.bots.items, 0..) |b, i| {
        if (!b.active or !b.riding) continue;

        const k = b.seat orelse continue;

        if (k >= g.vehicles.len) continue;

        const car = g.vehicles[k];

        if (riderHidden(r, car, v.eye, g.racing)) continue;

        const basis = vehicleart.bodyBasis(car);
        const seat_at = driving.riderPoint(car, 1, b.place, basis).add(basis.y.scale(car.rush.squash));

        rig.aim_w = 0;
        soldier.drawRider(r, rig, kit, models, arts, soldier.lookOf(b, i), soldier.colorsOf(b, i), seat_at, basis, driving.riderDrop(car), driving.riderPose(g, k, b.place), b.weapon, null, 0, 0, 0);
    }

    rig.aim_w = aim_w;
    rig.aim_yaw = aim_yaw;
    rig.aim_pitch = aim_pitch;

    r.setSurface(.{ .roughness = 0.7 });
    mark(4);
    if (r.phase == .main) fx_mod.resetJetpacks();
    const show_self = thirdcam.visible(view.shoulder_distance) or (casting and swordmode.firstPerson());
    if (r.phase == .main) own_muzzle = null;
    if (on(32)) drawSoldiers(r, rig, kit, models, arts, g, v.eye, selfOf(g), show_self, view.shoulderWeaponAim());
    if (r.phase == .main and swordmode.firstPerson() and !clean_shot and on(64)) swordHands(r, g, view);
    if (r.phase == .main) feel.body_muzzle = if (own_muzzle) |m| m.sub(view.eye) else null;
    mark(5);
    r.setSurface(.{ .roughness = 0.5 });

    if (!casting and tennis.active()) courtfx.collapse(r, .{ .eye = v.eye, .up = v.up, .right = v.right, .forward = v.forward });
    for (g.projectiles.items) |p| {
        if (!p.active) continue;

        switch (p.kind) {
            .rocket => drawRocket(r, models, arts, p),
            .grenade => if (!p.ball)
                drawGrenade(r, models, p.pos, Basis.yawed(p.spin), grenade_scale)
            else if (casting)
                r.draw(models.orb, mesh.transform(p.pos, Basis.world, courtball.radius / 0.16), true)
            else
                courtball.draw(r, p.pos, v.eye, v.forward, v.up),
            .orb => r.draw(models.orb, mesh.transform(p.pos, Basis.world, 1), true),
            .fireball => {},
            .gun => if (p.item) |item| drawGun(r, models, arts, item.weapon, p.pos, rotateBasis(Basis.facing(p.heading), Basis.facing(p.heading).x, p.spin * 1.5), 1.4 * shownScale(item.weapon)),
        }
    }

    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });

    if (casting) return;
    if (r.phase == .main and !neoncity.active()) r.captureSea() else deepwater.drop();
    drawBackdrop(r, models.backdrop, scenery);
    gpuparts.cut(.backdrop);
    scenery.drawGlass(r, v.eye, v.forward);
    neoncity.glow(r, v.eye);

    if (fx_state == null) fx_state = fx_mod.Fx.init();

    r.blend(true);
    fx_mod.rocket_smoke = on(1024);
    if (handheld and r.phase == .main and tennis.active() and racket.used(g.arsenal.current().weapon)) {
        scene_fovy = r.cam_fovy;
        const held = racketPose(g, v);
        @import("swing.zig").swept(game_mod.you, held.origin, racket.bladeOf(held.basis), g.time);
    }
    fx_state.?.draw(r, g, .{ .right = v.right, .up = v.up, .eye = v.eye, .forward = v.forward, .muzzle = v.muzzle });
    arms_mod.effects(r, g, v, g.accumulator / movement.dt);

    if (r.phase == .main) if (own_muzzle) |at| fx_state.?.bodyFlash(.{ .right = v.right, .up = v.up, .eye = v.eye, .forward = v.forward, .muzzle = at }, g);

    if (r.phase == .main and on(256) and shared.terrain.sea() != null) @import("waterfx.zig").draw(r);
    if (r.phase != .shadow and r.environment.rain > 0) @import("rain.zig").draw(v.eye, g.time);
    if (r.phase != .shadow) dust(v.eye, g.time);
    r.blend(false);
    @import("swordfx.zig").draw(r, g, .{ .eye = v.eye, .right = v.right, .up = v.up, .forward = v.forward });

    if (r.phase == .main) vehicleart.flushGlows(r);

    if (g.racing) startlights.gantry(r, &g.race, v.eye);

    if (g.racing) nitrofx.glow(r, cars, g, .{ .eye = v.eye, .forward = v.forward, .right = v.right, .up = v.up });
    mark(6);

    if (early) {
        if (pending_flash) |at| {
            r.viewmodelProjection();
            drawFlash(r, g, v, at);
        }

        heldStrings(r, v);

        return;
    }

    if (r.phase == .main) feel.muzzle_seen = null;

    gfx.vm_hip = 0;

    if (g.racing and on(64) and !clean_shot and r.phase != .shadow) leanGun(r, models, arts, g, v);

    if (dronemode.active) {
        if (!clean_shot and on(64)) dronemode.drawBody(r, g, v);

        r.blend(true);
        fx_state.?.droneParts(r, .{ .right = v.right, .up = v.up, .eye = v.eye, .forward = v.forward, .muzzle = v.muzzle });
        r.blend(false);

        return;
    }

    if (!handheld) return;

    _ = drawForeground(r, models, arts, g, v, false);
}

var scene_fovy: f32 = 70;

fn heldStrings(r: *gfx.Renderer, v: View) void {
    const strings = @import("strings.zig");

    if (!strings.waiting(.held)) return;

    r.viewmodelProjection();
    r.blend(true);
    rlgl.rlDisableDepthMask();
    strings.finish(r, v.eye, .held);
    rlgl.rlEnableDepthMask();
    rlgl.rlEnableBackfaceCulling();
    r.blend(false);
}

fn drawFlash(r: *gfx.Renderer, g: *const Game, v: View, at: Vec3) void {
    r.blend(true);
    fx_state.?.flash(.{ .right = v.right, .up = v.up, .eye = v.eye, .forward = v.forward, .muzzle = at }, g);
    r.blend(false);
}

fn drawForeground(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, g: *const Game, v: View, early: bool) ?Vec3 {
    var pending_flash: ?Vec3 = null;
    gfx.vm_hip = 1 - g.ads;
    r.clearDepth();
    r.standAt(v.eye);
    r.ambientBoost(if (indoors(v.eye)) 2.1 else 1.35);
    r.setSurface(.{ .roughness = 0.53, .metallic = 0.10 });

    scene_fovy = r.cam_fovy;

    const held_art = if (racket.used(g.arsenal.current().weapon)) gunart.racketFor(game_mod.you) orelse arts[weapons.knife] else arts[g.arsenal.current().weapon];
    var aim_art = held_art;

    if (held_art.optic) |o| aim_art.optic = gunart.aimed(o);

    const sight_top: ?f32 = if (aim_art.optic) |o| o.eye - sightHeight(g.arsenal.spec()) else if (held_art.body != null) held_art.top else null;

    scopeSetup(aim_art);
    ads_back = held_art.back;
    ads_irons = held_art.irons;
    ads_open = g.ads > 0.35;
    ads_slide = if (g.arsenal.spec().class == .pistol) pistol_ads_slide * g.ads else 0;

    if (g.arsenal.spec().class == .special) scope_eyepiece = null;

    gfx.vm_near = if (scope_eyepiece != null) 0.02 + @max(0, scope_relief - 0.035) * math.clamp01((g.ads - 0.4) / 0.4) else if (held_art.open != null) std.math.lerp(0.02, scope_near, math.clamp01((g.ads - 0.4) / 0.4)) else 0.02;
    r.viewmodelProjection();

    const rp = reloadPose(g, held_art);
    const shown = gunPose(g, v, sight_top, held_art, rp);

    if (shown) |pose| {
        const a = g.arsenal;
        const held = a.current();
        const spec = held.spec();
        const kind = if (rp != null and a.reloading <= 0 and force_reload == null) reload.Kind.bolt else reload.kind(spec, held_art.mag != null);

        gunart.hold(arts, held.weapon, if (a.slots[a.previous]) |p| p.weapon else null);
        skin = held.rarity;
        r.setSheen(0);
        r.gunMaps(true);
        optic_see_through = g.ads > 0.5;
        aim_optic = if (g.ads > 0.5) aim_art.optic else null;
        cosmetic_finish = profile.equippedFinish(held.weapon);
        barrel_turn = a.turn;
        if (racket.used(held.weapon)) @import("strings.zig").bendInsert(game_mod.you, pose.origin, pose.basis, true, true);
        drawViewGun(r, models, held_art, held.weapon, pose, rp, kind, held.mag > 0);

        if (racket.used(held.weapon)) @import("strings.zig").draw(r, game_mod.you, pose.origin, pose.basis, true);
        if (!early) heldStrings(r, v);

        barrel_turn = 0;
        r.gunMaps(false);
        cosmetic_finish = null;
        aim_optic = null;
        optic_see_through = false;
        skin = .common;
        r.setSurface(.{ .roughness = 0.85 });
        r.setSheen(0.20);
        rocket_grab = if (kind == .rocket and held_art.mag != null) rocketGrab(pose, held_art, spec, rp) else null;
        left_busy = (tossPhase(g) orelse 1) < toss_back or (if (rp) |p| p.hand >= 0.01 and rocket_grab == null else false);
        if (show_hands) arms(r, models, arts, g, v, pose);
        reloadItems(r, models, v, pose, held_art, held.weapon, rp, kind);
        r.setSheen(0);

        if (r.phase == .main) {
            const muzzle_at = muzzleOf(held_art, spec);
            const muzzle = local(pose, muzzle_at);
            const e = muzzle.sub(v.eye);
            const seen = vmkick.reproject(gfx.vmLens(), gfx.sceneLens(r.cam_fovy), .{ e.dot(v.right), e.dot(v.up), e.dot(v.forward) });

            if (spec.class != .melee) feel.muzzle_seen = vk(seen);

            feel.barrel_dir = pose.basis.z.neg();

            if (aimdebug.on) barrelDebug(v, pose, muzzle_at);

            if (!early) {
                drawFlash(r, g, v, muzzle);
            } else if (g.arsenal.flash > 0 or g.stream.glow(g.arsenal.current().weapon) > 0.01) {
                pending_flash = muzzle;
            }
        }

        r.setSurface(.{ .roughness = 0.5, .metallic = 0.08 });

        if (spec.class != .melee and arts[held.weapon].body == null) {
            const band_at = pose.origin.add(pose.basis.x.scale(0.022)).add(pose.basis.y.scale(-0.004));

            r.draw(models.bands[@backingInt(held.rarity)], mesh.transform(band_at, pose.basis, 1), false);
        }
    }
    return pending_flash;
}

fn leanGun(r: *gfx.Renderer, models: *const Models, arts: *const [weapons.count]gunart.Art, g: *const Game, v: View) void {
    if (driving.camera != .hood or driving.place != 0 or driving.lean <= 0.05) return;

    const car = driving.current(g) orelse return;
    const slot = shared.race.player_slot;

    if (car.twoWheeled() or g.race.crashed(slot) or g.race.phase == .results) return;

    const f = brawl.fighter(slot);

    if (!f.tool.gun()) return;

    const weapon = f.tool.weapon();
    const spec = weapons.specs[weapon];
    const stats = shared.brawl.gunSpec(f.tool);
    const art = arts[weapon];
    const pistol = spec.class == .pistol;
    const launcher = spec.class == .launcher;
    const k = driving.lean * driving.lean * (3 - 2 * driving.lean);
    const kick = math.clamp01(f.shot / @min(stats.interval, 0.3)) * (if (stats.burst > 1 or stats.interval > 0.3) @as(f32, if (stats.interval - f.shot < 0.3) 1 else 0) else 1);
    const job = brawlpose.reloadJob(f);
    const heft = std.math.clamp(0.6 + stats.wobble * 5, 0.7, 2.2);
    var down: f32 = -0.165 - (1 - k) * 0.3;
    var reach: f32 = 0.27 - kick * 0.04 * heft;
    var side: f32 = 0.17;

    if (pistol) {
        down += pistol_down;
        reach += pistol_reach;
        side = 0.15;
    } else {
        down -= vm_down;
        reach += vm_reach;
    }

    if (launcher) {
        down += launcher_lift;
        reach += launcher_reach;
        side = launcher_side;
    }

    var basis: Basis = .{ .x = v.right, .y = v.up, .z = v.forward.neg() };

    basis = rotateBasis(basis, v.right, kick * 0.12 * heft);
    basis = rotateBasis(basis, v.up, if (launcher) launcher_yaw else yaw_side * 0.5);
    basis = rotateBasis(basis, v.forward, if (launcher) launcher_roll else roll_side);

    if (launcher) basis = rotateBasis(basis, v.right, launcher_pitch);

    const rest: Pose = .{ .origin = v.eye.add(v.right.scale(side)).add(v.up.scale(down)).add(v.forward.scale(reach)), .basis = basis };
    const box = gunBox(art, spec);
    var grip: Vec3 = gripOf(art, spec);

    if (pistol) grip.x = -0.008;

    const rp: ?reload.Pose = if (job) |j| j.pose else null;
    const kind = if (job) |j| j.kind else reload.kind(spec, art.mag != null);
    const pose = if (rp) |p| moved(rest, v, p.gun, local(rest, grip)) else rest;

    r.clearDepth();
    gfx.vm_near = 0.02;
    r.viewmodelProjection();
    r.ambientBoost(1.35);
    r.setSurface(.{ .roughness = 0.5, .metallic = 0.08 });
    r.setSheen(0.64);
    skin = .common;
    ads_slide = 0;
    rocket_grab = if (kind == .rocket and art.mag != null) rocketGrab(pose, art, spec, rp) else null;
    left_busy = if (rp) |p| p.hand >= 0.01 and rocket_grab == null else false;
    barrel_turn = brawlpose.barrelTurn(shared.race.player_slot);
    drawViewGun(r, models, art, weapon, pose, rp, kind, f.mags[weapon] > 0);
    barrel_turn = 0;

    r.setSurface(.{ .roughness = 0.85 });
    r.setSheen(0.20);

    guard_slide = 0;
    grip_sink = 0;
    fore_drop = 0;

    if (show_hands) _ = vmArms(r, v, spec, weapon, pose, grip, foregripLocal(arts, weapon), 0);

    reloadItems(r, models, v, pose, art, weapon, rp, kind);
    rocket_grab = null;
    left_busy = false;
    r.setSheen(0);

    if (r.phase == .main and kick > 0.6) {
        r.blend(true);

        const tip = local(pose, .{ .y = (box.min.y + box.max.y) * 0.5 + 0.02, .z = box.min.z - 0.02 });

        r.draw(models.orb, mesh.transform(tip, pose.basis, 0.22 * (kick - 0.5)), false);
        r.blend(false);
    }
}

const Projector = struct {
    cam: rl.Camera3D,
    eye: Vec3,
    forward: Vec3,
    focal: f32,

    fn init(cam: rl.Camera3D, v: View) Projector {
        const h: f32 = @floatFromInt(rl.GetScreenHeight());

        return .{
            .cam = cam,
            .eye = v.eye,
            .forward = v.forward,
            .focal = h * 0.5 / @tan(cam.fovy * 0.5 * std.math.pi / 180),
        };
    }

    fn depth(p: Projector, at: Vec3) f32 {
        return at.sub(p.eye).dot(p.forward);
    }

    fn point(p: Projector, at: Vec3) ?rl.Vector2 {
        if (p.depth(at) < 0.1) return null;

        return rl.GetWorldToScreen(v3(at), p.cam);
    }

    fn visible(p: Projector, at: Vec3) ?rl.Vector2 {
        const screen = p.point(at) orelse return null;
        const to = at.sub(p.eye);
        const dist = to.length();

        if (dist > 0.4) {
            if (movement.raycast(shared.world.pieces, p.eye, to.scale(1 / dist), dist - 0.35) != null) return null;
        }

        return screen;
    }

    fn pixels(p: Projector, at: Vec3, size: f32) f32 {
        return size * p.focal / @max(0.1, p.depth(at));
    }
};

pub fn overlay(g: *const Game, v: View, cam: rl.Camera3D, font: rl.Font) void {
    battlescope.draw(g, cam, font);

    const pr = Projector.init(cam, v);
    const u: f32 = @as(f32, @floatFromInt(rl.GetScreenHeight())) / 900;

    for (g.vehicles, 0..) |car, i| {
        if (!car.alive() or car.hp >= car.spec().hp or driving.seat == i) continue;

        const p = pr.visible(car.pos.add(.{ .y = car.spec().height + 0.6 })) orelse continue;
        const w = 80 * u;

        ui.bar(p.x - w / 2, p.y, w, 8 * u, math.clamp01(car.hp / car.spec().hp), ui.rgba(255, 196, 90, 255));
    }

    var buf: [16]u8 = undefined;

    for (g.popups.items) |pop| {
        if (!pop.active) continue;

        const p = pr.visible(pop.pos) orelse continue;
        const str = std.mem.printSentinel(&buf, "{d}", .{pop.value}, 0) catch continue;
        const size = 30 * u;

        ui.outlined(font, str, p.x - ui.width(font, str, size) / 2, p.y, size, ui.fade(ui.white, pop.life * 2));
    }
}

pub fn carCasters(r: *gfx.Renderer, cars: *const vehicleart.Art, g: *const Game) void {
    const alpha = g.accumulator / movement.dt;

    vehicleart.body_only = true;

    defer vehicleart.body_only = false;

    for (g.vehicles, 0..) |car, car_i| {
        if (!gfx.inCarBox(car.pos, 3)) continue;

        vehicleart.draw_slot = car_i;
        vehicleart.draw(r, cars, car, alpha);
    }
}

pub fn racerSpots(g: *const Game) [shared.race.racer_count]Vec3 {
    const alpha = g.accumulator / movement.dt;
    var spots: [shared.race.racer_count]Vec3 = undefined;

    for (g.vehicles[0..shared.race.racer_count], &spots) |car, *spot| spot.* = car.prev.lerp(car.pos, alpha).add(.{ .y = 0.6 });

    return spots;
}

pub fn raceBodyShadows(r: *gfx.Renderer, cars: *const vehicleart.Art, g: *const Game) void {
    const alpha = g.accumulator / movement.dt;
    vehicleart.body_only = true;
    defer vehicleart.body_only = false;

    for (g.vehicles[0..shared.race.racer_count], 0..) |car, i| {
        if (!gfx.inDynamic(car.pos, 3)) continue;
        if (driving.camera == .hood and driving.place == 0 and driving.seat == i) continue;

        vehicleart.draw_slot = i;
        vehicleart.draw(r, cars, car, alpha);
    }
}

pub fn hero(r: *gfx.Renderer, cars: *const vehicleart.Art, g: *const Game, v: View) void {
    const seat = driving.seat orelse return;

    vehicleart.draw_slot = seat;
    vehicleart.drawOccupied(r, cars, g.vehicles[seat], g.accumulator / movement.dt, windowOpening(g, seat));
    vehicleart.flushShadows(r);
    vehicleart.flushGlows(r);
    nitrofx.glow(r, cars, g, .{ .eye = v.eye, .forward = v.forward, .right = v.right, .up = v.up });
}
