const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const audio = @import("audio.zig");
const battle = @import("battle.zig");
const battleonline = @import("battleonline.zig");
const bench = @import("bench.zig");
const captains = @import("captains.zig");
const downcam = @import("downcam.zig");
const driving = @import("driving.zig");
const fx = @import("guidedfx.zig");
const smoketrail = @import("smoketrail.zig");
const haptics = @import("haptics.zig");
const jethud = @import("jethud.zig");
const jetmode = @import("jetmode.zig");
const jetonline = @import("jetonline.zig");
const kit = @import("kit.zig");
const link = @import("net.zig");
const render = @import("render.zig");
const samtruck = @import("samtruck.zig");
const settings = @import("settings.zig");
const ships = @import("ships.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const guided = shared.guided;
const jetfight = shared.jetfight;
const jetflight = shared.jetflight;
const movement = shared.movement;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;
const View = game_mod.View;

const you = game_mod.you;
const frames = 88;
const spacing: f32 = 1.0 / 70.0;
const window: f32 = 0.95;
const shortest: f32 = 0.16;
const show_for: f32 = 1.5;
const settle: f32 = 1.05;
const hand_back: f32 = 0.45;
const wait_kill: f32 = 0.45;

const Cars = @FieldType(Game, "vehicles");
const Jets = @TypeOf(air.crafts);
const Fleet = @TypeOf(ships.ships);
const Trucks = @TypeOf(samtruck.trucks);
const Shots = @TypeOf(arms.shots);

const Pilot = struct { fly: jetflight.State, alive: bool, gun: bool };

const Ground = struct { cars: Cars, jets: Jets, ships: Fleet, trucks: Trucks, shots: Shots, feet: Vec3 };
const Sky = struct { pilots: [jetfight.seats]Pilot, missiles: [jetfight.missile_cap]guided.Missile };
const Frame = struct { t: f32, time: f32, smoke: f32, world: [@max(@sizeOf(Ground), @sizeOf(Sky))]u8 align(@max(@alignOf(Ground), @alignOf(Sky))) };

const Phase = enum { off, replay, after, back };
const Move = enum { ride, flank, shoulder, pass };
const Pose = struct { eye: Vec3, at: Vec3, lens: f32 };

var ring: [frames]Frame = undefined;
var kept: Ground = undefined;
var kept_sky: Sky = undefined;
var kept_time: f32 = 0;
var next: usize = 0;
var len: usize = 0;
var now: f32 = 0;
var dressed = false;

var phase: Phase = .off;
var move: Move = .ride;
var last_move: usize = 3;
var hand: f32 = 1;
var replay_shot: ?usize = null;
var online = false;
var target: guided.Target = .none;
var from: f32 = 0;
var to: f32 = 0;
var shown: f32 = 0;
var real: f32 = 0;
var shift: Vec3 = .{};
var goal: Vec3 = .{};
var course: Vec3 = .{ .z = 1 };
var side: Vec3 = .{ .x = 1 };
var bulk: f32 = 3;
var last: Pose = .{ .eye = .{}, .at = .{}, .lens = 60 };
var drift: Vec3 = .{};
var hulk: Vec3 = .{};
var hissed = false;
var killer: u8 = 255;
var weapon: [:0]const u8 = "Missile";
var reach: f32 = 0;
var laid: f32 = 0;
var haste: f32 = 1;
var owed: f32 = 0;
pub var sun: Vec3 = .{ .y = 1 };
var mine: ?guided.Target = null;

const Graze = struct { shot: usize, m: guided.Missile, at: f32, end: f32, spot: Vec3 };

var graze: ?Graze = null;

pub fn on() bool {
    return phase != .off;
}

pub fn covers() bool {
    return phase == .replay or phase == .after;
}

pub fn held() bool {
    return phase == .replay;
}

fn wanted() bool {
    return settings.missile_cam and !bench.active;
}

pub fn reset() void {
    phase = .off;
    online = false;
    len = 0;
    next = 0;
    replay_shot = null;
    graze = null;
    mine = null;
    owed = 0;
    dressed = false;
    calm();
}

fn calm() void {
    fx.gaze = null;
    fx.lag = 0;
    fx.film = false;
    smoketrail.lag = 0;
    smoketrail.film = false;
}

fn myRide() ?guided.Target {
    if (jetmode.active) return .{ .jet = jetfight.you };
    if (!battle.active()) return null;
    if (air.seat) |i| return .{ .jet = @intCast(i) };
    if (ships.seat) |i| return .{ .ship = @intCast(i) };
    if (samtruck.seat) |i| return arms.truckTarget(i);
    if (driving.seat) |i| return .{ .vehicle = @intCast(i) };

    return null;
}

fn middleOf(g: *const Game, t: guided.Target) Vec3 {
    if (jetmode.active) return jetmode.fight.fighters[jetfight.you].fly.pos;

    return switch (t) {
        .jet => |k| air.crafts[k].center(),
        .ship => |k| ships.ships[k].middle(),
        .vehicle => |k| if (k >= arms.truck_base) samtruck.trucks[k - arms.truck_base].center() else g.vehicles[k].center(),
        else => g.player.pos,
    };
}

fn sizeOf(g: *const Game, t: guided.Target) f32 {
    if (jetmode.active) return shared.jetshapes.all[jetmode.me().kind].reach();

    return switch (t) {
        .jet => |k| air.crafts[k].spec().radius,
        .ship => |k| @min(15, ships.ships[k].spec().length * 0.3),
        .vehicle => |k| if (k >= arms.truck_base) 4.6 else if (g.vehicles[k].twoWheeled()) 1.5 else 2.6,
        else => 3,
    };
}

fn healthOf(g: *const Game, t: guided.Target) f32 {
    return switch (t) {
        .jet => |k| air.crafts[k].hp,
        .ship => |k| ships.ships[k].hp,
        .vehicle => |k| if (k >= arms.truck_base) samtruck.trucks[k - arms.truck_base].hp else g.vehicles[k].hp,
        else => 1e9,
    };
}

fn groundOf(f: *Frame) *Ground {
    return @ptrCast(&f.world);
}

fn skyOf(f: *Frame) *Sky {
    return @ptrCast(&f.world);
}

fn capture(g: *const Game, s: *Ground) void {
    s.* = .{ .cars = g.vehicles, .jets = air.crafts, .ships = ships.ships, .trucks = samtruck.trucks, .shots = arms.shots, .feet = g.player.pos };
}

fn captureSky(s: *Sky) void {
    for (&s.pilots, &jetmode.fight.fighters) |*out, *p| out.* = .{ .fly = p.fly, .alive = p.alive, .gun = p.order.gun };

    s.missiles = jetmode.fight.missiles;
}

fn stalked() bool {
    if (jetmode.active) {
        for (jetmode.fight.missiles) |m| {
            if (m.active and guided.same(m.target, .{ .jet = jetfight.you })) return true;
        }

        return false;
    }

    for (arms.shots) |s| {
        if (s.m.active and s.m.owner != you) return true;
    }

    return graze != null;
}

var striking = false;

fn finalNote(g: *Game) f32 {
    striking = true;
    note(g);
    striking = false;

    if (len < 2) return now;

    const last_frame = at(len - 1);
    const before = at(len - 2);
    const gap = last_frame.smoke - before.smoke;

    if (gap > 0 and gap < 0.1) last_frame.t = before.t + gap;

    return last_frame.t;
}

fn smokeAt(t: f32) f32 {
    const s = find(t);

    return std.math.lerp(at(s.a).smoke, at(s.b).smoke, s.k);
}

fn note(g: *Game) void {
    if (!stalked()) {
        len = 0;

        return;
    }

    if (len > 0 and now - ring[(next + frames - 1) % frames].t < spacing) return;

    const f = &ring[next];
    const alpha = math.clamp01(g.accumulator / movement.dt);

    f.t = now;
    f.time = g.time;
    f.smoke = smoketrail.stamp() - if (jetmode.active) movement.dt * ((if (striking) @as(f32, 1) else 2) - alpha) else 0;

    if (jetmode.active) {
        const s = skyOf(f);

        captureSky(s);

        for (&s.pilots) |*p| {
            p.fly.pos = p.fly.prev.lerp(p.fly.pos, alpha);
            p.fly.fwd = p.fly.fwd_prev.lerp(p.fly.fwd, alpha).normalize();
            p.fly.up = p.fly.up_prev.lerp(p.fly.up, alpha).normalize();
            still(&p.fly);
        }

        for (&s.missiles) |*m| m.pos = m.pos.sub(m.vel.scale(movement.dt * (1 - alpha)));
    } else {
        const s = groundOf(f);

        capture(g, s);
        ease(s, alpha);
    }

    next = (next + 1) % frames;
    len = @min(len + 1, frames);
}

fn still(s: *jetflight.State) void {
    s.prev = s.pos;
    s.fwd_prev = s.fwd;
    s.up_prev = s.up;
}

fn ease(s: *Ground, alpha: f32) void {
    for (&s.cars) |*v| {
        v.* = v.eased(alpha);
        v.before.set = false;
    }

    for (&s.jets) |*a| {
        const late = if (a.remote or a.grounded) 0 else (alpha - 1) * movement.dt;

        a.pos = a.prev.lerp(a.pos, alpha);
        a.prev = a.pos;
        a.yaw += a.turning * late;
        a.pitch += a.nosing * late;
        a.roll += a.rolling * late;
        a.turning = 0;
        a.nosing = 0;
        a.rolling = 0;
    }

    for (&s.ships) |*b| {
        b.pos = b.prev.lerp(b.pos, alpha);
        b.prev = b.pos;
        b.yaw = b.prev_yaw + turnTo(b.prev_yaw, b.yaw) * alpha;
        b.prev_yaw = b.yaw;
        b.heel = std.math.lerp(b.prev_heel, b.heel, alpha);
        b.prev_heel = b.heel;
        b.trim = std.math.lerp(b.prev_trim, b.trim, alpha);
        b.prev_trim = b.trim;
    }

    for (&s.trucks) |*b| {
        b.pos = b.prev.lerp(b.pos, alpha);
        b.prev = b.pos;
        b.yaw = b.prev_yaw + turnTo(b.prev_yaw, b.yaw) * alpha;
        b.prev_yaw = b.yaw;
    }
}

fn turnTo(a: f32, b: f32) f32 {
    return std.math.atan2(@sin(b - a), @cos(b - a));
}

fn at(i: usize) *Frame {
    return &ring[(next + frames - len + i) % frames];
}

const Spot = struct { a: usize, b: usize, k: f32 };

fn find(t: f32) Spot {
    var i: usize = len - 1;

    while (i > 0 and at(i).t > t) i -= 1;

    const b = @min(i + 1, len - 1);
    const gap = at(b).t - at(i).t;

    return .{ .a = i, .b = b, .k = if (gap > 1e-5) math.clamp01((t - at(i).t) / gap) else 0 };
}

fn middleIn(f: *Frame, t: guided.Target) Vec3 {
    if (jetmode.active) return skyOf(f).pilots[jetfight.you].fly.pos;

    const s = groundOf(f);

    return switch (t) {
        .jet => |k| s.jets[k].center(),
        .ship => |k| s.ships[k].middle(),
        .vehicle => |k| if (k >= arms.truck_base) s.trucks[k - arms.truck_base].center() else s.cars[k].center(),
        else => .{},
    };
}

fn missileIn(f: *Frame, i: usize) guided.Missile {
    return if (jetmode.active) skyOf(f).missiles[i] else groundOf(f).shots[i].m;
}

fn preyAt(t: f32) Vec3 {
    const s = find(t);

    return middleIn(at(s.a), target).lerp(middleIn(at(s.b), target), s.k);
}

fn bent(t: f32) Vec3 {
    const k = fx.eased((t - (to - (to - from) * 0.5)) / ((to - from) * 0.5));

    return shift.scale(k);
}

fn rawAt(t: f32) Vec3 {
    const s = find(t);
    const i = replay_shot.?;
    const a = missileIn(at(s.a), i);
    const b = missileIn(at(s.b), i);

    return if (b.active) a.pos.lerp(b.pos, s.k) else a.pos.add(a.vel.scale((at(s.b).t - at(s.a).t) * s.k));
}

fn missileAt(t: f32) Vec3 {
    return rawAt(t).add(bent(t));
}

fn wayAt(t: f32) Vec3 {
    const a = @max(from, t - 0.05);
    const b = @min(to, a + 0.08);
    const d = missileAt(b).sub(missileAt(@min(a, b - 0.02)));

    return if (d.length() > 0.01) d.normalize() else course;
}

fn named(g: *const Game, m: guided.Missile, i: usize) [:0]const u8 {
    if (jetmode.active) return "Air-to-air missile";
    if (m.kind == .torpedo) return "Torpedo";
    if (arms.shots[i].rocket) return "Rocket";

    return switch (arms.shots[i].from) {
        .jet => "Jet missile",
        .ship => "Ship missile",
        .vehicle => |k| if (k >= arms.truck_base) "Strela missile" else if (g.vehicles[k].twoWheeled()) "Bike missile" else "Car missile",
        else => "Missile",
    };
}

fn begin(g: *Game, i: usize, m: guided.Missile, who: guided.Target, spot: Vec3, end: f32) bool {
    if (len < 6) return false;

    var first: usize = len;

    for (0..len) |k| {
        const old = missileIn(at(k), i);

        if (at(k).t > end) break;

        const leapt = first < len and old.pos.distance(missileIn(at(k - 1), i).pos) > 45;

        if (!old.active or old.owner != m.owner) {
            first = len;
        } else if (first == len or leapt) first = k;
    }

    if (first == len or end - at(first).t < shortest) return false;

    replay_shot = i;
    target = who;
    bulk = sizeOf(g, who);
    from = @max(at(first).t, end - window);
    to = end;
    shown = from;
    real = 0;
    hissed = false;
    killer = m.owner;
    weapon = named(g, m, i);
    shift = .{};

    const prey = preyAt(to);
    const off = rawAt(to).sub(prey);
    const near = if (off.length() > 0.2) off.normalize() else m.vel.normalize().neg();

    goal = switch (who) {
        .ship => spot,
        else => prey.add(near.scale(bulk * 0.3)),
    };
    shift = goal.sub(rawAt(to));
    reach = if (jetmode.active) jetmode.fight.fighters[@min(m.owner, jetfight.seats - 1)].fly.pos.distance(prey) else if (ownerAt(g, m.owner)) |p| p.distance(prey) else 0;

    const rel = preyAt(from).sub(rawAt(from));

    course = if (rel.length() > 1) rel.normalize() else m.vel.normalize();
    side = course.cross(math.up);
    side = if (side.length() < 0.15) vec(1, 0, 0) else side.normalize();
    gather(goal);
    pickMove(g);
    from = @max(from, to - @as(f32, switch (move) {
        .shoulder => 0.62,
        .pass => 0.62,
        else => window,
    }));
    shown = from;
    haste = length() / show_for;
    owed = 0;
    phase = .replay;
    fx.film = true;
    smoketrail.film = true;
    laid = if (jetmode.active) smokeAt(to) else smoketrail.fed(i);
    smoketrail.bend(i, laid, (to - from) * 0.5, shift);
    audio.cue(.low_thump, null, 0.7, 0.8);

    return true;
}

fn ownerAt(g: *const Game, owner: u8) ?Vec3 {
    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const pilot = captains.pilotOf(t) orelse continue;

        if (pilot == owner) return arms.targetPos(g, t);
    }

    return null;
}

fn walled(a: Vec3, b: Vec3) bool {
    const way = b.sub(a);
    const far = way.length();

    if (far < 0.5) return false;

    if (jetmode.active) {
        for (1..9) |i| {
            const p = a.lerp(b, @as(f32, @floatFromInt(i)) / 9);

            if (p.y < jetmode.fight.floorAt(p) + 1) return true;
        }

        return false;
    }

    for (1..9) |i| {
        const p = a.lerp(b, @as(f32, @floatFromInt(i)) / 9);

        if (p.y < arms.floorOf(p)) return true;
    }

    return arms.hits(a, way.scale(1 / far), far - 0.4) != null;
}

fn blocked(m: Move, h: f32) f32 {
    var bad: f32 = 0;

    for ([_]f32{ 0.02, 0.2, 0.4, 0.6, 0.8, 0.98 }) |k| {
        const t = from + (to - from) * k;
        const p = poseOf(m, h, t);
        const flat = @abs(p.at.sub(p.eye).normalize().y);
        const prey = preyAt(t);

        if (walled(p.eye, prey.lerp(p.eye, @min(0.6, bulk / @max(1, prey.distance(p.eye)))))) bad += 0.4 + 1.4 * k;
        if (walled(p.eye, missileAt(t))) bad += 0.6;
        if (p.eye.distance(preyAt(t)) < bulk + 3) bad += 1;
        if (p.eye.y - floorOf(p.eye) < 0.75) bad += 0.3;
        if (flat > 0.94) bad += 0.7;
        if (leafy(p.eye, prey)) bad += 0.6 + k;
        if (leafy(p.eye, missileAt(t))) bad += 0.4;
        if (k > 0.3 and !framed(p, missileAt(t))) bad += 2.2;
        if (k > 0.5 and !framed(p, prey)) bad += 1.5;
    }

    return bad;
}

fn glare(m: Move, h: f32) f32 {
    const p = poseOf(m, h, to - (to - from) * 0.3);
    const line = p.at.sub(p.eye);
    const flat = vec(line.x, 0, line.z).normalize();
    const light = vec(sun.x, 0, sun.z);

    if (light.length() < 0.05) return 0;

    return @abs(flat.dot(light.normalize()) - 0.25);
}

fn pickMove(g: *Game) void {
    const all = [_]Move{ .ride, .flank, .shoulder, .flank, .ride, .pass };
    const first: f32 = if (g.rand() < 0.5) 1 else -1;
    var least: f32 = 1e9;
    var chosen: usize = last_move;

    for (1..all.len + 1) |n| {
        const k = (last_move + n) % all.len;
        const low = @abs(course.y) < 0.26;
        var clean = false;

        if (!low and (all[k] == .shoulder or all[k] == .pass)) continue;

        for ([_]f32{ first, -first }) |h| {
            const bad = blocked(all[k], h);
            const cost = bad + 0.25 * glare(all[k], h);

            clean = clean or bad <= 0.85;

            if (cost >= least) continue;

            least = cost;
            chosen = k;
            move = all[k];
            hand = h;
        }

        if (clean) break;
    }

    last_move = chosen;
}

fn floorOf(p: Vec3) f32 {
    return if (jetmode.active) jetmode.fight.floorAt(p) else arms.floorOf(p);
}

fn apart(eye: Vec3, prey: Vec3, least: f32) Vec3 {
    const d = eye.sub(prey);
    const far = d.length();

    if (far >= least) return eye;

    const way = if (far > 0.1) d.scale(1 / far) else course.neg();

    return prey.add(way.scale(least));
}

fn lean(way: Vec3, most: f32) Vec3 {
    const ahead = math.up.cross(side).normalize();
    const flat = way.flatLength();
    var out = vec(way.x, 0, way.z);

    if (flat < 0.5) out = out.add(ahead.scale(0.5 - flat));

    out = out.normalize().scale(@sqrt(1 - @min(most * most, way.y * way.y)));
    out.y = std.math.clamp(way.y, -most, most);

    return out;
}

fn between(eye: Vec3, shot: Vec3, prey: Vec3) Vec3 {
    return shot.sub(eye).normalize().add(prey.sub(eye).normalize()).normalize().scale(20);
}

fn framed(p: Pose, spot: Vec3) bool {
    const forward = p.at.sub(p.eye).normalize();
    const right = forward.cross(math.up).normalize();
    const up = right.cross(forward);
    const line = spot.sub(p.eye);
    const deep = line.dot(forward);
    const tall = @tan(p.lens * std.math.pi / 360.0);

    return deep > 0.5 and @abs(line.dot(right)) < deep * tall * 1.68 and @abs(line.dot(up)) < deep * tall * 0.78;
}

const Leaf = struct { at: Vec3, wide: f32, tall: f32 };

var leaves: [320]Leaf = undefined;
var leaf_count: usize = 0;

fn gather(spot: Vec3) void {
    leaf_count = 0;

    if (jetmode.active) return;

    const trees = @import("bigground.zig").map().trees;

    for (shared.maps.battle_plants.list.items) |p| {
        if (leaf_count == leaves.len) return;
        if (p.kind >= trees.len) continue;

        const dx = p.pos.x - spot.x;
        const dz = p.pos.z - spot.z;

        if (dx * dx + dz * dz > 75 * 75) continue;

        const c = trees[p.kind].crown;

        leaves[leaf_count] = .{ .at = p.pos.add(.{ .y = (c.base + c.top) * 0.5 * p.scale }), .wide = c.reach * p.scale + 0.8, .tall = @max(0.5, (c.top - c.base) * 0.5 * p.scale) + 0.8 };
        leaf_count += 1;
    }
}

fn leafy(a: Vec3, b: Vec3) bool {
    for (leaves[0..leaf_count]) |l| {
        const squash = vec(1 / l.wide, 1 / l.tall, 1 / l.wide);
        const from_leaf = a.sub(l.at).mul(squash);
        const way = b.sub(a).mul(squash);
        const k = math.clamp01(-from_leaf.dot(way) / @max(1e-4, way.dot(way)));

        if (from_leaf.add(way.scale(k)).length() < 1) return true;
    }

    return false;
}

fn tumble(p: *Pose, shot: Vec3, prey: Vec3, from_side: Vec3, swing: f32, steep: f32) void {
    const span = std.math.lerp(9, bulk * 0.8 + 24, swing);
    const eye = vec(shot.x, @max(shot.y, prey.y) + span * 0.36, shot.z).add(from_side.scale(span));
    const to_shot = shot.sub(eye).normalize();
    const to_prey = prey.sub(eye).normalize();
    const turn = std.math.acos(std.math.clamp(to_shot.dot(to_prey), -1, 1));
    const aim = to_shot.lerp(to_prey, @min(0.5, 0.27 / @max(0.05, turn))).normalize();

    p.at = p.at.lerp(eye.add(aim.scale(20)), steep);
    p.eye = p.eye.lerp(eye, steep);
    p.lens = std.math.lerp(p.lens, 58, steep);
}

fn poseOf(m: Move, h: f32, t: f32) Pose {
    const k = math.clamp01((t - from) / @max(0.01, to - from));
    const prey = preyAt(t);
    const shot = missileAt(t);
    const true_way = wayAt(t);
    const way = lean(true_way, 0.66);
    const steep = fx.eased((@abs(course.y) - 0.62) / 0.12);
    const ahead = lean(course, 0);
    const out = side.scale(h);
    const swing = fx.eased(k);
    var p: Pose = undefined;

    switch (m) {
        .ride => {
            p.eye = shot.sub(way.scale(std.math.lerp(8.5, 6.5, swing))).add(out.scale(std.math.lerp(4.2, 2.9, swing))).add(.{ .y = std.math.lerp(2.6, 1.7, swing) });
            p.eye = apart(p.eye, prey, bulk * 1.5 + 17);
            p.at = shot.add(way.scale(16)).lerp(prey, fx.eased(k * 1.5));
            p.lens = std.math.lerp(66, 50, swing);

            if (steep > 0) tumble(&p, shot, prey, ahead.neg().add(out.scale(0.6)).normalize(), swing, steep);
        },
        .flank => {
            const round = fx.eased((k - 0.06) / 0.44);

            p.eye = shot.add(out.scale(std.math.lerp(3.6, 2.7, round))).add(way.scale(std.math.lerp(3.4, -6, round))).add(.{ .y = std.math.lerp(0.35, 1.4, round) });
            p.eye = apart(p.eye, prey, bulk * 1.5 + 17);
            p.at = shot.sub(way.scale(0.6)).lerp(prey, fx.eased((k - 0.3) / 0.45));
            p.lens = std.math.lerp(58, 50, swing);

            if (steep > 0) tumble(&p, shot, prey, out, swing, steep);
        },
        .shoulder => {
            p.eye = prey.add(ahead.scale(bulk * 1.05 + 11 + 2 * swing)).add(out.scale(bulk * 0.62 + 2.4)).add(.{ .y = bulk * 0.3 + 3 + 0.7 * swing });
            p.at = p.eye.add(between(p.eye, shot, prey));
            p.lens = std.math.lerp(50, 43, swing);
        },
        .pass => {
            p.eye = prey.add(ahead.scale(bulk + 12)).add(out.scale(bulk * 0.9 + 13)).add(.{ .y = bulk * 0.35 + 4 + 1.5 * swing });
            p.at = p.eye.add(between(p.eye, shot, prey));
            p.lens = std.math.lerp(54, 44, swing);
        },
    }

    if (!jetmode.active or p.eye.y < 200) p.eye.y = @max(p.eye.y, floorOf(p.eye) + (if (jetmode.active or target == .jet or target == .ship) @as(f32, 3) else 2.4));

    p.eye = clearOf(switch (m) {
        .ride, .flank => shot,
        else => prey.add(.{ .y = bulk * 0.4 + 1 }),
    }, p.eye);

    return p;
}

fn length() f32 {
    const steps = 40;
    const each = (to - from) / steps;
    var sum: f32 = 0;

    for (0..steps) |i| sum += each / rate((@as(f32, @floatFromInt(i)) + 0.5) * each);

    return sum;
}

fn rate(left: f32) f32 {
    const slow: f32 = switch (move) {
        .pass, .shoulder => 0.15,
        else => 0.18,
    };

    return std.math.lerp(slow, 1, fx.eased((left - 0.04) / 0.36));
}

pub fn watch(g: *Game, who: guided.Target) bool {
    if (phase != .off or jetmode.active or !wanted() or battle.online() or g.dead > 0) return false;
    const own = myRide() orelse return false;
    if (!guided.same(own, who) or battle.warded(who)) return false;

    note(g);
    return true;
}

pub fn fatal(g: *Game, i: usize, who: guided.Target, spot: Vec3) void {
    if (g.dead <= 0 or phase != .off) return;
    if (begin(g, i, arms.shots[i].m, who, spot, now)) online = false;
}

pub fn grazed(g: *Game, i: usize, before: Vec3) bool {
    if (!wanted() or graze != null or phase != .off) return false;

    const own = myRide() orelse return false;
    const m = arms.shots[i].m;

    if (!guided.same(m.target, own) or healthOf(g, own) > strengthOf(m) * 1.05) return false;

    graze = .{ .shot = i, .m = m, .at = now, .end = now, .spot = before };
    note(g);

    return true;
}

fn strengthOf(m: guided.Missile) f32 {
    return if (m.made().top < 200 and m.kind == .air) shared.carguns.damage else shared.samtruck.damage;
}

pub fn fell(g: *Game, by: u8) bool {
    if (!wanted() or phase != .off) return false;

    const own = mine orelse return false;

    if (graze) |z| {
        graze = null;

        if (z.m.owner == by and begin(g, z.shot, z.m, own, z.spot, z.end)) {
            online = true;

            return true;
        }
    }

    var best: ?usize = null;
    var near: f32 = 260;

    for (arms.shots, 0..) |s, i| {
        if (!s.m.active or s.m.owner != by or !guided.same(s.m.target, own)) continue;

        const d = s.m.pos.distance(middleOf(g, own));

        if (d < near) {
            near = d;
            best = i;
        }
    }

    const i = best orelse return false;

    note(g);

    if (!begin(g, i, arms.shots[i].m, own, middleOf(g, own), now)) return false;

    online = true;

    return true;
}

fn grip(slot: u8) bool {
    const g = playing orelse return false;

    if (!wanted() or phase != .off or g.accumulator > 0.2) return false;

    const end = finalNote(g);

    return begin(g, slot, jetmode.fight.missiles[slot], .{ .jet = jetfight.you }, jetmode.me().fly.pos, end);
}

var playing: ?*Game = null;

pub fn gripOnline(g: *Game, slot: u8) bool {
    if (!wanted() or phase != .off) return false;

    const m = jetmode.fight.missiles[slot];

    note(g);

    if (!begin(g, slot, m, .{ .jet = jetfight.you }, jetmode.me().fly.pos, now)) return false;

    online = true;

    return true;
}

pub fn pace(g: *Game, dt: f32, live: f32) f32 {
    playing = g;

    switch (phase) {
        .replay => {
            if (battle.online() and live > 0) arms.carry(g, live);

            return 0;
        },
        .after => {
            const slowed = dt * std.math.lerp(0.2, 1, fx.eased((real - 0.2) / 0.65));

            owed += dt - slowed;

            return slowed;
        },
        else => return dt,
    }
}

fn skipRect() rl.Rectangle {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = @min(h / 1080, w / 1500);
    const width = 196 * s;
    const height = @min(0.12 * h, @max(44, 64 * s));

    return .{ .x = w - 56 * s - width, .y = h - @max(0.0425 * h + height * 0.5, height + 5 * s), .width = width, .height = height };
}

fn skipped() bool {
    if (rl.IsKeyPressed(rl.KEY_SPACE) or rl.IsKeyPressed(rl.KEY_ENTER)) return true;
    if (rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and (touch.shown or rl.CheckCollisionPointRec(rl.GetMousePosition(), skipRect()))) return true;
    if (@import("pads.zig").find()) |id| return rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN);

    return false;
}

fn skip(g: *Game) void {
    if (phase == .replay) {
        shown = to;
        land(g);
    }
    phase = .off;
    len = 0;
    if (!jetmode.active and battle.active() and g.dead > 0) {
        downcam.reset();
        battle.state.picking = !battle.auto;
    }
}

fn land(g: *Game) void {
    calm();
    last = poseOf(move, hand, to);
    hulk = preyAt(to);
    drift = preyAt(to).sub(preyAt(@max(from, to - 0.1))).scale(1 / @max(0.02, to - @max(from, to - 0.1)));
    planRetreat();
    phase = .after;
    owed += real;
    real = 0;

    if (jetmode.active) {
        if (online) jetonline.release(g) else jetmode.fight.due = @intCast(replay_shot.?);

        online = false;
        replay_shot = null;

        return;
    }

    replay_shot = null;
    if (!online) return;

    online = false;

    const f = groundOf(at(find(to).a));

    switch (target) {
        .jet => |k| air.crafts[k] = keep(air.crafts[k], f.jets[k]),
        .ship => |k| ships.ships[k] = keep(ships.ships[k], f.ships[k]),
        .vehicle => |k| if (k >= arms.truck_base) {
            samtruck.trucks[k - arms.truck_base] = keep(samtruck.trucks[k - arms.truck_base], f.trucks[k - arms.truck_base]);
        } else {
            g.vehicles[k] = keep(g.vehicles[k], f.cars[k]);
        },
        else => {},
    }

    battleonline.down(g);
    arms.fireball(g, goal, drift.scale(0.3), 4);
    battle.state.picking = false;
}

fn keep(live: anytype, old: @TypeOf(live)) @TypeOf(live) {
    var out = old;

    out.hp = @max(1, live.hp);

    return out;
}

fn wreckAt(g: *const Game) Vec3 {
    if (jetmode.active) {
        const w = jetmode.fight.wrecks[jetfight.you];

        return if (w.active) w.prev.lerp(w.pos, math.clamp01(g.accumulator / movement.dt)) else hulk;
    }

    return switch (target) {
        .jet => |k| if (arms.falling(k) != null) air.crafts[k].prev.lerp(air.crafts[k].pos, math.clamp01(g.accumulator / movement.dt)) else hulk,
        else => middleOf(g, target),
    };
}

fn finish() void {
    if (battle.online() and battle.me().stage == .out) battle.state.picking = !battle.auto;

    phase = .back;
    real = 0;
}

pub fn frame(g: *Game, dt: f32) void {
    undress(g);
    playing = g;
    jetmode.fight.grip = grip;
    now += dt;
    repay();

    if (phase == .off) {
        if (wanted()) if (myRide()) |own| {
            mine = own;

            if (g.dead <= 0) note(g);
        };

        if (graze) |z| if (now - z.at > wait_kill) {
            graze = null;
            arms.fireball(g, if (mine) |t| middleOf(g, t) else z.spot, z.m.vel.scale(0.1), 3);
        };

        return;
    }

    if (!jetmode.active and !battle.active()) return reset();

    real += dt;

    if (phase != .replay and alive(g)) {
        phase = .off;
        len = 0;

        return;
    }

    switch (phase) {
        .replay => {
            if (dt > 0 and skipped()) return skip(g);

            shown = @min(to, shown + dt * rate(to - shown) * haste);

            if (!hissed and to - shown < 0.32) {
                hissed = true;
                audio.cue(.whizz, null, 0.95, 0.62);
            }

            if (shown >= to - 1e-4) land(g);
        },
        .after => {
            if (dt > 0 and skipped()) return skip(g);
            if (real > settle) finish();
        },
        .back => if (real > hand_back) {
            phase = .off;
            len = 0;
        },
        .off => {},
    }
}

var retreat: f32 = 1;

fn planRetreat() void {
    const away = last.eye.sub(goal);
    const flat = vec(away.x, away.y * 0.4, away.z);
    const way = if (flat.length() > 0.5) flat.normalize() else course.neg();
    const room = roomOf();

    for ([_]f32{ 1, 0.7, 0.4, 0.15 }) |k| {
        retreat = k;

        const eye = last.eye.add(way.scale(room * k)).add(.{ .y = room * 0.36 * k });
        const mid = last.eye.lerp(eye, 0.5);

        if (!leafy(eye, goal) and !leafy(mid, goal) and !walled(goal.add(.{ .y = 2.5 }), eye)) return;
    }
}

fn blastOf() f32 {
    return 8 + bulk * 0.55;
}

fn roomOf() f32 {
    return std.math.clamp(blastOf() * 2 - last.eye.distance(goal), 3, 34);
}

fn alive(g: *const Game) bool {
    if (jetmode.active) return jetmode.me().alive and replay_shot == null and jetmode.fight.due == null;

    return replay_shot == null and g.dead <= 0 and myRide() != null and real > 0.1;
}

fn repay() void {
    if (owed <= 0 or phase == .replay or phase == .after) return;

    if (jetmode.active) {
        if (jetmode.me().alive) return;

        jetmode.me().down_for += owed;
    } else {
        if (battle.me().stage != .out) return;

        battle.state.back += owed;
        downcam.hasten(owed);
    }

    owed = 0;
}

fn clearOf(anchor: Vec3, eye: Vec3) Vec3 {
    const way = eye.sub(anchor);
    const far = way.length();

    if (far < 0.5 or jetmode.active) return eye;

    const h = arms.hits(anchor, way.scale(1 / far), far + 0.5) orelse return eye;

    return anchor.add(way.scale(@max(0.4, h.t - 0.6) / far));
}

fn afterPose(g: *const Game) Pose {
    const spot = wreckAt(g);
    const away = last.eye.sub(goal);
    const flat = vec(away.x, away.y * 0.4, away.z);
    const way = if (flat.length() > 0.5) flat.normalize() else course.neg();
    const pull = (1 - @exp(-real * 2.4)) * retreat;
    const flown = spot.sub(hulk);
    const room = roomOf();
    const jolt = 0.4 * @exp(-real * 6);
    var p = last;

    p.eye = last.eye.add(way.scale(room * pull)).add(.{ .y = room * 0.36 * pull }).add(flown.scale(0.86));
    p.eye = p.eye.add(vec(@sin(real * 47), @sin(real * 58 + 1), @sin(real * 51 + 2)).scale(jolt));
    p.eye.y = @max(p.eye.y, floorOf(p.eye) + 1.4);
    p.at = last.at.lerp(goal, fx.eased(real * 5)).lerp(spot, fx.eased(real * 1.2));
    p.lens = std.math.lerp(last.lens, std.math.clamp(2 * std.math.atan(blastOf() / (0.62 * @max(1, p.eye.distance(goal)))) * std.math.deg_per_rad, 24, 58), fx.eased(real * 3.5));

    p.eye = clearOf(spot.add(.{ .y = 2.5 }), p.eye);

    return p;
}

fn look(p: Pose, raw: View) View {
    var out: View = .{ .eye = p.eye, .forward = raw.forward, .right = raw.right, .up = raw.up, .muzzle = p.eye };
    const line = p.at.sub(p.eye);

    if (line.length() > 0.05) out.forward = line.normalize();

    out.forward.y = std.math.clamp(out.forward.y, -0.94, 0.94);
    out.forward = out.forward.normalize();

    if (out.forward.y < -0.7) out.forward = vec(out.forward.x, 0, out.forward.z).normalize().scale(0.714).add(.{ .y = -0.7 });

    out.right = out.forward.cross(math.up).normalize();
    out.up = out.right.cross(out.forward);
    out.shoulder_fov = p.lens - render.base_fov - driving.fov_extra - driving.fov_widen;
    out.flight_camera = true;

    return out;
}

var held_view: View = undefined;

pub fn take(g: *Game, raw: View) View {
    part();

    if (phase == .off) return raw;

    var out = raw;

    switch (phase) {
        .replay => {
            dress(g);
            if (jetmode.active) smoketrail.rewind(smokeAt(shown), 0) else smoketrail.rewind(laid, to - shown);
            fx.lag = smoketrail.lag;
            out = look(poseOf(move, hand, shown), raw);
        },
        .after => {
            out = look(afterPose(g), raw);
            held_view = out;
        },
        .back => {
            const k = fx.eased(real / hand_back);

            out = raw;
            out.eye = held_view.eye.lerp(raw.eye, k);
            out.forward = held_view.forward.lerp(raw.forward, k).normalize();
            out.right = out.forward.cross(held_view.up.lerp(raw.up, k).normalize()).normalize();
            out.up = out.right.cross(out.forward);
            out.shoulder_fov = std.math.lerp(held_view.shoulder_fov, raw.shoulder_fov, k);
            out.flight_camera = true;
        },
        .off => {},
    }

    if (jetmode.active) {
        jetmode.shown = out;
        jetmode.shown_fov = render.base_fov + out.shoulder_fov;
    }

    return out;
}

fn blend(a: anytype, b: @TypeOf(a), k: f32) @TypeOf(a) {
    var out = a;

    if (a.pos.distance(b.pos) > 40) return b;

    out.pos = a.pos.lerp(b.pos, k);
    out.prev = out.pos;
    out.yaw = a.yaw + turnTo(a.yaw, b.yaw) * k;
    out.pitch = a.pitch + turnTo(a.pitch, b.pitch) * k;
    out.roll = a.roll + turnTo(a.roll, b.roll) * k;

    return out;
}

fn dress(g: *Game) void {
    if (dressed) return;

    const s = find(shown);
    const a = at(s.a);
    const b = at(s.b);

    dressed = true;
    kept_time = g.time;
    g.time = std.math.lerp(a.time, b.time, s.k);

    if (jetmode.active) {
        captureSky(&kept_sky);

        const one = skyOf(a);
        const two = skyOf(b);

        for (&jetmode.fight.fighters, one.pilots, two.pilots) |*p, x, y| {
            p.fly = x.fly;
            p.fly.pos = if (x.fly.pos.distance(y.fly.pos) < 60) x.fly.pos.lerp(y.fly.pos, s.k) else x.fly.pos;
            p.fly.fwd = x.fly.fwd.lerp(y.fly.fwd, s.k).normalize();
            p.fly.up = x.fly.up.lerp(y.fly.up, s.k).normalize();
            still(&p.fly);
            p.alive = x.alive;
            p.order.gun = x.gun;
        }

        const late = movement.dt * (1 - math.clamp01(g.accumulator / movement.dt));

        for (&jetmode.fight.missiles, one.missiles, two.missiles, 0..) |*m, x, y, i| {
            m.* = x;

            if (y.active and y.lived >= x.lived) m.pos = x.pos.lerp(y.pos, s.k);
            if (i == replay_shot.?) swoop(m);

            m.pos = m.pos.add(m.vel.scale(late));
        }

        return;
    }

    capture(g, &kept);

    const one = groundOf(a);
    const two = groundOf(b);

    for (&g.vehicles, one.cars, two.cars) |*v, x, y| {
        v.* = blend(x, y, s.k);
        v.spin = std.math.lerp(x.spin, y.spin, s.k);
        v.lean = std.math.lerp(x.lean, y.lean, s.k);
    }

    for (&air.crafts, one.jets, two.jets) |*v, x, y| v.* = blend(x, y, s.k);

    for (&samtruck.trucks, one.trucks, two.trucks) |*v, x, y| {
        v.* = blend(x, y, s.k);
        v.prev_yaw = v.yaw;
    }

    for (&ships.ships, one.ships, two.ships) |*v, x, y| {
        v.* = x;
        v.pos = x.pos.lerp(y.pos, s.k);
        v.prev = v.pos;
        v.yaw = x.yaw + turnTo(x.yaw, y.yaw) * s.k;
        v.prev_yaw = v.yaw;
        v.heel = std.math.lerp(x.heel, y.heel, s.k);
        v.prev_heel = v.heel;
        v.trim = std.math.lerp(x.trim, y.trim, s.k);
        v.prev_trim = v.trim;
    }

    for (&arms.shots, one.shots, two.shots, 0..) |*v, x, y, i| {
        v.* = x;

        if (y.m.active and y.m.lived >= x.m.lived) v.m.pos = x.m.pos.lerp(y.m.pos, s.k);
        if (i == replay_shot.?) swoop(&v.m);
    }

    g.player.pos = one.feet.lerp(two.feet, s.k);
}

fn swoop(m: *guided.Missile) void {
    const speed = m.vel.length();

    m.active = true;
    m.pos = missileAt(shown);
    m.vel = wayAt(shown).scale(speed);
}

pub fn undress(g: *Game) void {
    if (!dressed) return;

    dressed = false;
    g.time = kept_time;

    if (jetmode.active) {
        for (&jetmode.fight.fighters, kept_sky.pilots) |*p, x| {
            p.fly = x.fly;
            p.alive = x.alive;
            p.order.gun = x.gun;
        }

        jetmode.fight.missiles = kept_sky.missiles;

        return;
    }

    g.vehicles = kept.cars;
    air.crafts = kept.jets;
    ships.ships = kept.ships;
    samtruck.trucks = kept.trucks;
    arms.shots = kept.shots;
    g.player.pos = kept.feet;
}

pub fn draw(_: *const Game) void {
    if (render.clean_shot or phase == .back) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = @min(h / 1080, w / 1500);
    const open = if (phase == .after) 1 - fx.eased((real - settle + 0.35) / 0.35) else fx.eased(real / 0.22);
    const band = h * 0.085 * open;
    var buf: [96]u8 = undefined;

    rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = w, .height = band }, rl.BLACK);
    rl.DrawRectangleRec(.{ .x = 0, .y = h - band + 1, .width = w, .height = band }, rl.BLACK);

    const name = if (jetmode.active) jethud.pilotName(@min(killer, jetfight.seats - 1)) else link.slotName(killer);
    const who = std.fmt.bufPrintSentinel(&buf, "{s}", .{name}, 0) catch return;
    const x = 56 * s;
    const mid = h - h * 0.085 / 2;

    words(theme.bold, who, x, mid - 14 * s, 28 * s, kit.cream, open);

    var second: [96]u8 = undefined;
    const what = if (reach > 20) std.fmt.bufPrintSentinel(&second, "{s}, {d} m", .{ weapon, @as(u32, @intFromFloat(reach / 10)) * 10 }, 0) catch return else std.fmt.bufPrintSentinel(&second, "{s}", .{weapon}, 0) catch return;

    words(theme.body, what, x + rl.MeasureTextEx(theme.bold, who.ptr, 28 * s, 0).x + 18 * s, mid - 11 * s, 22 * s, kit.muted, open);

    const rect = skipRect();
    const hot = !touch.shown and rl.CheckCollisionPointRec(rl.GetMousePosition(), rect);
    const label: [:0]const u8 = if (touch.shown) "SKIP" else if (theme.pad_live) "SKIP   [A]" else "SKIP   [SPACE]";
    const size = (if (touch.shown) @as(f32, 28) else 21) * s;
    const wide = rl.MeasureTextEx(theme.bold, label.ptr, size, 0).x;
    rl.DrawRectangleRounded(rect, 0.22, 5, theme.fade(if (hot) kit.cream else kit.yellow, open));
    words(theme.bold, label, rect.x + (rect.width - wide) * 0.5, rect.y + (rect.height - size) * 0.5, size, kit.dusk, open);
}

fn words(font: rl.Font, line: [:0]const u8, x: f32, y: f32, size: f32, ink: rl.Color, alpha: f32) void {
    rl.DrawTextEx(font, line.ptr, .{ .x = x, .y = y }, size, 0, theme.fade(ink, alpha));
}

pub fn starring(spot: Vec3) bool {
    if (phase != .replay and phase != .after) return false;

    return spot.distance(if (phase == .replay) preyAt(shown) else goal) < 7 + bulk;
}

fn part() void {
    fx.gaze = null;

    if (phase != .replay) return;

    const p = poseOf(move, hand, shown);

    fx.gaze = .{ if (move == .ride or move == .flank) missileAt(shown) else p.eye, preyAt(shown) };
}
