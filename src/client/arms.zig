const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const air = @import("air.zig");
const jetparts = @import("jetparts.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const carguns = @import("carguns.zig");
const weaponrow = @import("weaponrow.zig");
const lava = @import("lava.zig");
const isleair = @import("isleair.zig");
const ships = @import("ships.zig");
const captains = @import("captains.zig");
const crews = @import("crews.zig");
const missilecam = @import("missilecam.zig");
const missileart = @import("missileart.zig");
const boom = @import("boom.zig");
const bombs = @import("bombs.zig");
const jetarms = @import("jetarms.zig");
const worldfx = @import("fx.zig");
const game_mod = @import("game.zig");
const battle = @import("battle.zig");
const fx = @import("guidedfx.zig");
const launchfx = @import("launchfx.zig");
const smoketrail = @import("smoketrail.zig");
const haptics = @import("haptics.zig");
const audio = @import("audio.zig");
const killcam = @import("killcam.zig");
const gl = @import("skygl.zig");
const rlgl = @import("rlgl");

const math = shared.math;
const guided = shared.guided;
const movement = shared.movement;
const world = shared.world;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

const Shot = struct {
    m: guided.Missile = .{},
    damage: f32 = 0,
    blast_scale: f32 = 1,
    from: guided.Target = .none,
    flare: ?u8 = null,
    size: f32 = 1,
    vent: f32 = 0,
    root: Vec3 = .{},
    root_vel: Vec3 = .{},
    rail: ?Vec3 = null,
    staggered: bool = false,
    right_rail: bool = false,
    reserve_rail: bool = false,
    lit: bool = false,
    rocket: bool = false,
    air_salvo: bool = false,
    kind: ?smoketrail.Kind = null,
    met: bool = false,
    out: bool = false,
    steer: Vec3 = .{},
};

const Chip = struct { active: bool = false, pos: Vec3 = .{}, vel: Vec3 = .{}, age: f32 = 0, life: f32 = 1 };

const jet_size: f32 = 3;
const missile_seen: f32 = 700;
pub const truck_base = 200;
const jet_kinds = 4;
const car_count = @typeInfo(@FieldType(Game, "vehicles")).array.len;

pub const target_count = air.crafts.len + car_count + samtruck.count + ships.count;

const fall_trail = 32;
const fall_pull: f32 = 13;
const climb_drag: f32 = 0.9;
const fall_most: f32 = 14;

pub var on = false;
pub var by: u8 = game_mod.you;
pub var hangar: ?[jet_kinds]u8 = null;
pub var shots: [24]Shot = @splat(.{});

const Fall = struct {
    active: bool = false,
    jet: u8 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    spin: f32 = 0,
    age: f32 = 0,
    lost: u8 = 0,
};

const Piece = struct {
    active: bool = false,
    kind: u8 = 0,
    part: u8 = 0,
    center: Vec3 = .{},
    vel: Vec3 = .{},
    basis: Basis = undefined,
    axis: Vec3 = .{ .x = 1 },
    spin: f32 = 0,
    age: f32 = 0,
    down: f32 = 0,
};

const piece_rest: f32 = 9;
const piece_trail = fall_trail + 6;
const piece_most: f32 = 12;
const chip_trail = 64;
const hurt_trail = 96;
const vent_time: f32 = 0.6;
const sputter: f32 = 0.5;

const lean = @import("assets.zig").mobile;

var clear: gl.Id = 0;
var falls: [6]Fall = @splat(.{});
var broke: [air.crafts.len]u8 = @splat(0);
var chips: [28]Chip = @splat(.{});
var chip_next: usize = 0;
var jolt: f32 = 0;
var jolt_age: f32 = 9;
var alarm_wait: f32 = 0;
var pieces: [6]Piece = @splat(.{});

pub fn live() bool {
    return on or battle.active();
}

pub fn load() void {
    if (clear != 0) return;

    if (live() or lava.active() or isleair.active()) {
        samtruck.load();
        carguns.load();
        ships.load();
        bombs.load();
        missileart.load();
    }

    fx.load(std.heap.page_allocator);

    const none = [_]u8{ 0, 0, 0, 0 };

    clear = gl.genTexture();
    gl.bind(0, gl.flat, clear);
    gl.image2(gl.flat, gl.rgba8, 1, 1, gl.rgba, gl.byte, &none);
    gl.filter(gl.flat, false, false);
    gl.bind(0, gl.flat, 0);
}

pub fn unload() void {
    missileart.unload();
    launchfx.unload();

    if (clear != 0) {
        fx.drop();
        gl.dropTexture(&clear);
    }

    samtruck.unload();
    carguns.unload();
    ships.unload();
    bombs.unload();
    hangar = null;
    shots = @splat(.{});
}

pub fn park(g: *Game) void {
    shots = @splat(.{});
    falls = @splat(.{});
    broke = @splat(0);
    pieces = @splat(.{});
    boom.reset();
    chips = @splat(.{});
    jolt_age = 9;
    fx.reset();
    launchfx.reset();
    bombs.reset();
    jetarms.reset();
    @import("battleaa.zig").reset();
    missilecam.reset();
    killcam.reset();
    @import("downcam.zig").reset();
    samtruck.park(g);
    ships.clear();
    crews.clear();

    const m = shared.maps.battle.current() orelse return;

    if (!live()) return;

    standJets(m);

    for (m.trucks, 0..) |b, i| {
        if (i >= samtruck.count) break;
        if (!shared.samtruck.fielded(i) or !samtruck.ready(shared.samtruck.kindOf(i))) continue;

        samtruck.put(i, .{ .x = b.x, .y = shared.terrain.height(b.x, b.z), .z = b.z }, b.yaw);
    }

    for (m.ships, 0..) |b, i| {
        if (i >= ships.count) break;

        ships.put(i, if (i % 2 == 0) .patrol else .frigate, b.x, b.z, b.yaw);
        ships.moor(i);
    }
}

pub fn hosting() bool {
    return live() and shared.maps.battle.current() != null;
}

pub fn hangared(kind: usize) bool {
    if (hangar == null) {
        var kinds = shared.jetfight.fleet;

        for (0..kinds.len) |i| {
            const pick: usize = @intCast(rl.GetRandomValue(@intCast(i), @intCast(kinds.len - 1)));

            std.mem.swap(u8, &kinds[i], &kinds[pick]);
        }

        var out: [jet_kinds]u8 = undefined;

        for (&out, 0..) |*k, i| k.* = kinds[i % kinds.len];

        hangar = out;
    }

    return std.mem.indexOfScalar(u8, &hangar.?, @intCast(kind)) != null;
}

fn standJets(m: *const shared.maps.battle.Map) void {
    const kinds = hangar orelse return;

    for (&air.crafts) |*c| c.active = false;

    for (m.jets, 0..) |b, i| {
        if (i >= air.crafts.len) break;

        air.stand(i, kinds[i % kinds.len], b.x, b.z, b.yaw);
    }
}

pub fn riding() bool {
    return live() and (samtruck.seat != null or ships.seat != null);
}

pub fn engine() ?f32 {
    if (!riding()) return null;

    return if (ships.seat != null) ships.engine() else samtruck.engine();
}

pub fn exit(g: *Game) void {
    if (ships.seat != null) ships.exit(g) else samtruck.exit(g);
}

pub fn carries(bot: usize) bool {
    return live() and (captains.carries(bot) or crews.carries(bot));
}

pub fn sailing() bool {
    return live() and ships.seat != null;
}

pub fn tick(g: *Game, c: Controls) void {
    if (!live()) return;

    const idle: Controls = .{};

    samtruck.tick(g, if (ships.seat != null) idle else c);
    ships.tick(g, c);
    ships.sit(g);
    crews.sit(g);
}

pub fn update(g: *Game, dt: f32, c: Controls) bool {
    if (!live()) return false;

    const used = if (ships.seat != null) blk: {
        var quiet = c;

        quiet.enter = false;
        _ = samtruck.update(g, dt, quiet);

        break :blk ships.update(g, dt, c);
    } else blk: {
        const first = samtruck.update(g, dt, c);
        var rest = c;

        if (first or samtruck.seat != null) rest.enter = false;

        break :blk ships.update(g, dt, rest) or first;
    };

    weaponrow.step(g, dt, c);
    carguns.update(g, dt, c);
    crews.step(g, dt);

    const breeze = shared.battle.wind(.{}, g.time);

    fx.wind = .{ .x = breeze.x, .z = breeze.z };
    jolt_age += dt;
    bombs.step(g, dt);
    jetarms.step(dt);
    fly(g, dt);
    shards(dt);
    smoke();
    alarm(g, dt);
    missilecam.step(g, c, dt);
    drop(g, dt);
    tumble(g, dt);
    fx.step(dt);
    launchfx.step(dt);

    return used or riding();
}

pub fn view(g: *const Game) ?View {
    if (!riding()) return null;

    return if (ships.seat != null) ships.view(g) else samtruck.view(g);
}

pub fn smooth(raw: View, dt: f32) View {
    return jolted(if (ships.seat != null) ships.smooth(raw, dt) else samtruck.smooth(raw, dt));
}

pub fn kick(strength: f32) void {
    jolt = strength;
    jolt_age = 0;
}

fn jolted(v: View) View {
    if (jolt_age > 0.7) return v;

    const k = jolt * @exp(-jolt_age * 7);
    var out = v;

    out.eye = v.eye.sub(v.forward.scale(0.55 * k)).add(v.up.scale(0.3 * k * @cos(jolt_age * 34))).add(v.right.scale(0.12 * k * @sin(jolt_age * 27)));

    return out;
}

pub fn leave(k: usize, kind: smoketrail.Kind, at: Vec3, vel: Vec3, size: f32) void {
    const s = &shots[k];

    s.kind = kind;
    s.met = true;
    s.vent = if (kind == .cell) vent_time else 0.24;
    s.root = at;
    s.root_vel = vel;
    s.size = 0.75 + 0.55 * size;
    launchfx.cell(at, vel, size, kind == .cell);
}

pub fn loose(k: usize, kind: smoketrail.Kind, front: Vec3, rear: Vec3, dir: Vec3, vel: Vec3, own: bool) void {
    shots[k].kind = kind;
    shots[k].met = true;
    if (kind == .car or kind == .bike or kind == .shell) {
        shots[k].rail = dir;
        shots[k].root = rear;
        shots[k].root_vel = vel;
    }
    launchfx.fire(kind, front, rear, dir, vel, 1, own);
}

fn kindOf(g: *const Game, s: *const Shot) smoketrail.Kind {
    if (s.kind) |k| return k;

    if (s.rocket) return .shell;

    return switch (s.from) {
        .vehicle => |k| if (k >= truck_base) .strela else if (k < g.vehicles.len and g.vehicles[k].twoWheeled()) .bike else .car,
        .ship => |k| if (k < ships.count and ships.ships[k].spec().big) .cell else .sea,
        else => .air,
    };
}

fn meet(g: *const Game, s: *Shot) void {
    const kind = kindOf(g, s);
    const dir = s.m.vel.normalize();

    s.met = true;
    s.kind = kind;

    switch (kind) {
        .car, .bike, .shell, .strela => {
            s.size = switch (kind) {
                .car => 0.55,
                .bike => 0.42,
                .shell => 0.45,
                else => 1,
            };

            const rear = s.m.pos.sub(dir.scale(missileart.missile_tail * s.size + 0.4));

            launchfx.fire(kind, s.m.pos, rear, dir, .{}, 1, false);
        },
        .sea, .cell => {
            s.size = if (kind == .cell) 1.3 else 1.135;
            s.vent = if (kind == .cell) vent_time else 0.24;
            s.root = s.m.pos;
            launchfx.cell(s.m.pos, .{}, if (kind == .cell) 1 else 0.7, kind == .cell);
        },
        .air, .jet => {},
    }
}

const FlightPose = struct {
    at: Vec3,
    dir: Vec3,

    fn exhaust(p: FlightPose, scale: f32) Vec3 {
        return p.at.sub(p.dir.scale(missileart.missile_tail * scale));
    }
};

fn flightPose(g: *const Game, s: *const Shot, alpha: f32) FlightPose {
    const current_pose = FlightPose{ .at = s.m.pos, .dir = s.m.vel.normalize() };
    var rail = s.rail orelse return current_pose;
    // A short powered slide along the actual bore, then blend continuously
    // onto the authoritative trajectory. Trail and nozzle use this same pose.
    const duration: f32 = if (s.rocket) 0.232 else 0.305;
    if (s.m.lived >= duration) return current_pose;

    const slide: f32 = if (s.rocket) 0.110 else 0.140;
    const t = math.clamp01((s.m.lived - slide) / (duration - slide));
    const u = t * t * (3 - 2 * t);
    const along = s.m.lived / slide;
    const length: f32 = if (s.staggered) @import("rails.zig").nose + @import("rails.zig").tail else 1.256;
    const travel = length * (if (along < 1) along * along else 1 + 2 * (along - 1));
    var tail = s.root.add(s.root_vel.scale(s.m.lived));
    if (s.from == .vehicle) {
        if (carguns.liveSocket(g, s.from.vehicle, alpha, s.right_rail, s.rocket, s.reserve_rail)) |mount| {
            rail = mount.dir;
            tail = mount.tail;
            if (s.staggered) {
                const lift = @import("rails.zig").clearance(mount.inward, rail.dot(mount.up), s.rocket, travel);
                tail = tail.add(mount.up.scale(lift));
            }
        }
    }
    const start = tail.add(rail.scale(missileart.missile_tail * s.size + travel));
    return .{ .at = start.lerp(current_pose.at, u), .dir = rail.lerp(current_pose.dir, u).normalize() };
}

test "Staggered rails: ejection follows the visible rack even above 200 km/h" {
    const g = try std.testing.allocator.create(Game);
    defer std.testing.allocator.destroy(g);
    const saved = carguns.racks[0];
    defer carguns.racks[0] = saved;
    carguns.racks[0] = shared.carguns.full(0);
    const car = &g.vehicles[0];
    car.* = shared.vehicle.spawn(0, math.vec(10, 3, 40), 0);
    car.speed = 66;
    car.prev = car.pos.sub(car.forward().scale(car.speed * movement.dt));
    for ([_]bool{ true, false }) |rocket| {
        var s = Shot{ .from = .{ .vehicle = 0 }, .rail = car.forward(), .rocket = rocket, .staggered = true };
        s.m.vel = car.forward().scale(130);
        s.m.pos = car.pos.add(car.forward().scale(20));
        s.root_vel = car.forward().scale(car.speed);
        s.root = carguns.liveRail(g, 0, 1, false, rocket).?.tail;
        s.m.lived = movement.dt;
        const slide: f32 = if (rocket) 0.110 else 0.140;
        const distance = (@import("rails.zig").nose + @import("rails.zig").tail) * (movement.dt / slide) * (movement.dt / slide);
        for ([_]f32{ 0, 0.5, 1 }) |alpha| {
            const mount = carguns.liveRail(g, 0, alpha, false, rocket).?;
            const at = flightPose(g, &s, alpha).exhaust(s.size);
            try std.testing.expect(at.distance(mount.tail.add(mount.dir.scale(distance))) < 0.001);
        }
        s.m.lived = 0.32;
        try std.testing.expectEqual(s.m.pos, flightPose(g, &s, 0).at);
    }
}

pub fn heatOf(s: Shot) f32 {
    const kind = s.kind orelse return 0;

    if (!s.m.active or !s.m.burning() or s.m.lived < @max(s.m.made().drop, launchfx.delayOf(kind))) return 0;

    const end = math.clamp01(s.m.fuel / sputter);

    return (0.25 + 0.75 * end) * (if (end < 1) 0.45 + 0.55 * fx.flicker(s.m.lived) else 1);
}

fn blaze(g: *const Game, s: *Shot, i: usize, own: bool, thick: f32, dt: f32) void {
    const m = &s.m;

    if (!s.met) meet(g, s);

    const kind = kindOf(g, s);
    const style = smoketrail.styleOf(kind);
    const wait = @max(m.made().drop, launchfx.delayOf(kind));
    const pose = flightPose(g, s, 1);
    const back = pose.dir.neg();
    const tail = pose.exhaust(s.size);
    const lit = m.burning() and m.lived >= wait;
    const density: f32 = if (s.air_salvo) thick * 0.54 else thick;
    const width: f32 = if (s.air_salvo) 0.64 else 1;

    if (lit and !s.lit) {
        s.lit = true;

        if (wait > 0 and s.rail == null) launchfx.kick(kind, tail, back, m.vel, 1, own);
    }

    if (s.vent > 0) {
        s.vent -= dt;
        s.root = s.root.add(s.root_vel.scale(dt));
        launchfx.vent(s.root, s.root_vel, s.size, math.clamp01(s.vent / vent_time), kind == .cell);
    }

    if (lit) {
        const end = math.clamp01(m.fuel / sputter);
        const early = 1 - math.clamp01((m.lived - wait - style.flame.boost * 0.7) / (style.flame.boost * 0.5));

        smoketrail.feed(i, kind, tail, m.vel, density * (0.35 + 0.65 * end) * (0.84 + 0.16 * early), width * (0.55 + 0.45 * end) * (0.86 + 0.34 * early), 1);
        launchfx.shed(kind, tail, m.vel, s.size, end, dt);
        launchfx.hum(kind, tail, m.vel, (0.4 + 0.6 * end) * (0.8 + 0.2 * early));
    } else if (!m.burning()) {
        if (!s.out) launchfx.die(tail, m.vel, s.size);

        s.out = true;
        const left = @exp(m.fuel * 2.2);

        smoketrail.feed(i, kind, tail, m.vel, density * (0.12 + 0.5 * left), width * (0.3 + 0.45 * left), 1);
    } else if (m.made().drop == 0 and s.vent <= 0) smoketrail.feed(i, kind, tail, m.vel, density * 0.6, width * 0.8, 1);
}

fn chip(g: *Game, at: Vec3, vel: Vec3) void {
    fx.cut(chip_trail + chip_next);
    chips[chip_next] = .{ .active = true, .pos = at, .vel = vel, .life = 1.1 + 1.5 * g.rand() };
    chip_next = (chip_next + 1) % chips.len;
}

pub fn shards(dt: f32) void {
    for (&chips, 0..) |*c, i| {
        if (!c.active) continue;

        c.age += dt;
        c.vel = c.vel.scale(@exp(-dt * 0.9));
        c.vel.y -= 9.8 * dt;
        c.pos = c.pos.add(c.vel.scale(dt));

        if (c.age > c.life or c.pos.y < floorOf(c.pos)) c.active = false else fx.feed(chip_trail + i, .shard, c.pos, .{}, 1 - c.age / c.life * 0.7);
    }
}

fn alarm(g: *const Game, dt: f32) void {
    const who: guided.Target = if (air.seat) |i| .{ .jet = @intCast(i) } else if (ships.seat) |i| .{ .ship = @intCast(i) } else if (samtruck.seat) |i| truckTarget(i) else if (driving.seat) |i| .{ .vehicle = @intCast(i) } else return;
    const danger = threatTo(who, targetPos(g, who) orelse return) orelse {
        alarm_wait = 0;

        return;
    };

    alarm_wait -= dt;

    if (alarm_wait > 0) return;

    const close = 1 - math.clamp01(danger.distance / 800);

    alarm_wait = 0.1 + 0.86 * (1 - close);
    audio.cue(.ui_error, null, 0.34 + 0.24 * close, 0.95 + 0.6 * close);
    haptics.play(.bolt_close, 0.5);
}

fn smoke() void {
    for (&air.crafts, 0..) |*a, i| {
        if (!a.alive() or a.grounded) continue;

        const left = a.hp / a.spec().hp;

        if (left < 0.6) fx.feed(hurt_trail + i, if (left < 0.3) .black else .damage, a.center().sub(a.forward().scale(a.spec().radius * 0.45)), a.vel.scale(0.05), if (left < 0.3) 0.6 else 1);
    }
}

pub fn shade(r: *gfx.Renderer, eye: Vec3) void {
    r.firing_light = if (live()) launchfx.lightNow(eye) else @splat(0);
    boom.shine(&r.firing_light, eye);

    if (!live()) return;

    ships.shade(r, eye);
    air.shade(r, eye);
}

pub fn draw(r: *gfx.Renderer, g: *const Game, eye: Vec3, alpha: f32) void {
    ships.horizon(r, eye);

    if (!live()) return;

    samtruck.draw(r, eye, alpha);
    ships.draw(r, eye, alpha);

    bombs.draw(r);

    if (r.phase == .main) launchfx.draw(r, eye);

    for (pieces) |p| {
        if (!p.active or !gfx.sphereVisible(p.center, 9)) continue;

        jetparts.burnt = p.down > 0 or p.age > 0.5;
        defer jetparts.burnt = false;

        jetparts.draw(r, p.kind, p.part, placed(p.center, p.basis, wingAt(p.kind, p.part).neg()), p.basis, air.specs[p.kind].scale);
    }

    if (r.phase == .shadow) return;

    for (shots) |s| {
        if (!s.m.active) continue;
        const pose = flightPose(g, &s, alpha);
        if (!gfx.sphereVisible(pose.at, 3) or pose.at.distance(eye) > missile_seen) continue;
        // A rail round used to turn into the much larger generic missile
        // mid-flight. Keep its own body and nozzle through to impact.
        if (s.rail != null and s.kind != .strela and carguns.departing(r, pose.exhaust(s.size), pose.dir, s.staggered, s.right_rail, eye)) continue;
        missileart.fly(r, .{ .shape = missileart.shapeOf(s.from, s.rocket), .pos = pose.at, .along = pose.dir, .turn = s.m.lived * 0.7, .scale = s.size, .steer = s.steer, .burn = heatOf(s) }, eye);
    }
}

pub fn effects(r: *gfx.Renderer, g: *const Game, v: View, alpha: f32) void {
    if (clear == 0 or r.phase != .main) return;

    ships.surface(v.eye);
    launchfx.night = r.environment.id.definition().night;
    fx.collect(v.eye);
    boom.collect(v.eye);
    lava.steam(@floatCast(@mod(rl.GetTime(), 8160)));
    isleair.drift(@floatCast(@mod(rl.GetTime(), 8160)));
    smoketrail.collect(v.eye, fx.own_trail);

    for (shots, 0..) |s, k| {
        const kind = s.kind orelse continue;
        const wait = @max(s.m.made().drop, launchfx.delayOf(kind));

        if (!s.m.active or !s.m.burning()) continue;

        const pose = flightPose(g, &s, alpha);
        const back = pose.dir.neg();
        const at = pose.exhaust(s.size);
        if (s.rail != null and s.m.lived < 0.48 and at.distance(v.eye) > 1.2) {
            const ignition = math.clamp01(s.m.lived / 0.045);
            const fade = math.clamp01((0.48 - s.m.lived) / 0.24);
            const scale = @max(s.size, @min(1.25, at.distance(v.eye) * 0.035)) * (0.72 + 0.5 * ignition);
            fx.plume(at, back.scale((0.44 + 1.7 * ignition) * scale), 0.17 * scale, .{ 1, 0.69, 0.28 }, fade);
            fx.light(at, 0.21 * scale, .{ 1, 0.94, 0.74 }, fade);
            fx.light(at, 0.64 * scale, .{ 1, 0.32, 0.055 }, 0.46 * fade);
        }
        if (s.m.lived < wait) continue;

        const diameter = missileart.diameter(missileart.shapeOf(s.from, s.rocket), s.size);

        if (missilecam.ridden() == k) {
            fx.plume(at, back.scale(2.6), @min(diameter, 0.24), .{ 1, 0.62, 0.3 }, 0.8);
            fx.light(at, @min(diameter, 0.42), .{ 1, 0.8, 0.5 }, 0.8);

            continue;
        }

        const end = math.clamp01(s.m.fuel / sputter);
        const cough = if (end < 1) 0.45 + 0.55 * fx.flicker(@floatFromInt(k * 3)) else 1;

        if (s.air_salvo and !s.m.fooled) {
            const heat = math.clamp01(1 - (s.m.lived - wait) * 1.8);
            const d = at.distance(v.eye);
            if (d > 12 and d < 1400) {
                const core = @max(diameter * 0.48, d * 0.00125);
                const pulse = (0.82 + 0.18 * fx.flicker(@floatFromInt(k))) * end;
                fx.streak(at.add(back.scale(1.6)), back.scale(1.75 + heat * 1.7), core, .{ 1, 0.85, 0.56 }, pulse);
                fx.light(at, core * (2.8 + 1.5 * heat), .{ 1, 0.46, 0.16 }, pulse * (0.3 + 0.24 * heat));
            }
        }
        launchfx.motor(kind, at, back, diameter, (0.25 + 0.75 * end) * cough, s.m.lived - wait, @floatFromInt(k), v.eye);
    }

    launchfx.show(v.eye);

    jetarms.effects(v.eye);
    ships.effects(v.eye);

    for (chips) |c| {
        if (!c.active) continue;

        const k = 1 - c.age / c.life;

        fx.streak(c.pos.sub(c.vel.scale(0.02)), c.vel.scale(0.026), 0.14, .{ 1, 0.62, 0.26 }, k);
        fx.light(c.pos, 0.55, .{ 1, 0.55, 0.2 }, 0.8 * k * k);
    }

    for (falls) |f| {
        if (f.active) fx.light(f.pos.add(.{ .y = 1 }), 5, .{ 1, 0.5, 0.18 }, 0.75);
    }

    for (pieces) |p| {
        if (p.active and p.age < 6) fx.light(p.center, 2.6, .{ 1, 0.55, 0.2 }, 0.8 * (1 - p.age / 6));
    }

    if (fx.drawn() == 0) return;

    rlgl.rlDrawRenderBatchActive();

    const seen = gl.viewportNow();
    const held = [2]c_int{ bound(2), bound(3) };

    gl.bind(2, gl.flat, clear);
    gl.bind(3, gl.flat, clear);
    fx.draw(.{ .eye = v.eye, .forward = v.forward, .right = v.right, .up = v.up, .sun = r.sun_dir, .project = turnOnly(), .size = .{ @floatFromInt(seen[2]), @floatFromInt(seen[3]) }, .light = smokeLight(r.environment.id), .clouds = false });
    gl.bind(2, gl.flat, @intCast(held[0]));
    gl.bind(3, gl.flat, @intCast(held[1]));
    gl.enable(gl.blending, true);
    rlgl.rlActiveTextureSlot(0);
}

fn bound(slot: c_uint) c_int {
    rlgl.rlActiveTextureSlot(@intCast(slot));

    return gl.getInt(0x8069);
}

fn turnOnly() [16]f32 {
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

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    if (!live()) return;

    if (missilecam.riding()) return missilecam.hud(g, font, cam);

    if (ships.seat == null) samtruck.hud(g, font, cam);
    if (samtruck.seat == null) ships.hud(g, font, cam);

    carguns.hud(g, font, cam);
    @import("battleaa.zig").hud(g, font, cam);
    weaponrow.hud(g, font, @floatFromInt(rl.GetScreenWidth()), @floatFromInt(rl.GetScreenHeight()));
}

pub fn solid(g: *Game) void {
    if (!live()) return;

    samtruck.solid(g);
    ships.solid(g);
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    if (!live()) return;

    samtruck.splash(g, at, radius, amount);
    ships.splash(g, at, radius, amount);
}

pub fn absorb(g: *Game, amount: f32, from: Vec3) bool {
    if (!riding()) return false;

    if (ships.seat) |i| {
        ships.absorb(g, i, amount, from);

        return true;
    }

    samtruck.damage(g, samtruck.seat.?, amount, from);

    return true;
}

pub const Hit = struct { index: usize, t: f32, normal: Vec3, ship: bool = false };

pub fn ray(origin: Vec3, dir: Vec3, limit: f32) ?Hit {
    if (!live()) return null;

    const truck = samtruck.ray(origin, dir, limit);

    return ships.ray(origin, dir, if (truck) |h| h.t else limit) orelse truck;
}

pub fn block(origin: Vec3, dir: Vec3, len: f32, wall: ?shared.geom.Hit) ?shared.geom.Hit {
    const h = ray(origin, dir, if (wall) |w| w.t else len) orelse return wall;

    return .{ .t = h.t, .normal = h.normal };
}

pub fn shot(g: *Game, h: Hit, amount: f32, from: Vec3) void {
    if (h.ship) ships.damage(g, h.index, amount, from) else samtruck.damage(g, h.index, amount, from);

    if (by == game_mod.you) g.hit_marker = 0.12;
}

pub fn near(g: *const Game) bool {
    return riding() or (live() and (samtruck.prompt(g) or ships.prompt(g)));
}

pub fn covers(g: *const Game) bool {
    return riding() or near(g);
}

pub fn launch(m: guided.Missile, amount: f32) bool {
    return launchAs(m, amount, .none) != null;
}

pub fn launchAs(m: guided.Missile, amount: f32, from: guided.Target) ?usize {
    return insert(m, amount, from, .ordinary);
}

pub fn launchVolley(m: guided.Missile, amount: f32, from: guided.Target, ordinal: u8) ?usize {
    return insert(m, amount, from, .{ .staggered = ordinal });
}

pub fn launchGround(m: guided.Missile, amount: f32, from: guided.Target) usize {
    return insert(m, amount, from, .ground) orelse unreachable;
}

const Launch = union(enum) { ordinary, staggered: u8, ground };

fn insert(m: guided.Missile, amount: f32, from: guided.Target, mode: Launch) ?usize {
    @import("battle.zig").fired(m.owner);

    for (&shots, 0..) |*s, i| {
        if (s.m.active) continue;

        s.* = .{ .m = m, .damage = amount, .from = from, .air_salvo = mode != .ordinary };
        if (battle.online() and m.owner == game_mod.you) switch (mode) {
            .ordinary => @import("battleonline.zig").launch(m),
            .staggered => |n| @import("net.zig").airSalvo(m.target.jet, m.pos, m.vel, n),
            .ground => {},
        };
        smoketrail.cut(i);

        return i;
    }

    return null;
}

pub fn targetAt(k: usize) guided.Target {
    if (k < air.crafts.len) return .{ .jet = @intCast(k) };

    const car = k - air.crafts.len;

    if (car < car_count) return .{ .vehicle = @intCast(car) };

    if (car < car_count + samtruck.count) return .{ .vehicle = @intCast(truck_base + car - car_count) };

    return .{ .ship = @intCast(car - car_count - samtruck.count) };
}

pub fn truckTarget(k: usize) guided.Target {
    return .{ .vehicle = @intCast(truck_base + k) };
}

pub fn sees(from: Vec3, to: Vec3) bool {
    const way = to.sub(from);
    const len = way.length();

    return len < 6 or hits(from, way.scale(1 / len), len - 5) == null;
}

pub fn under(g: *const Game, at: Vec3, radius: f32) bool {
    for (air.crafts.len..target_count) |k| {
        const p = targetPos(g, targetAt(k)) orelse continue;

        if (p.sub(at).flatLength() < radius and @abs(p.y - at.y) < 10) return true;
    }

    return false;
}

pub fn waterOn(from: Vec3, to: Vec3) ?Vec3 {
    const sea = shared.terrain.sea() orelse return null;

    if (from.y <= sea.level or to.y >= sea.level) return null;

    const at = from.lerp(to, (from.y - sea.level) / (from.y - to.y));

    return if (shared.terrain.waterSurface(at.x, at.z) != null) at else null;
}

pub fn forget(t: guided.Target) void {
    for (&shots) |*s| {
        if (s.m.active and guided.same(s.m.target, t)) s.m.target = .none;
    }
}

pub fn targetPos(g: *const Game, t: guided.Target) ?Vec3 {
    if (@import("battle.zig").warded(t)) return null;

    return switch (t) {
        .jet => |k| if (k < air.crafts.len and air.crafts[k].alive()) air.crafts[k].center() else null,
        .vehicle => |k| if (k >= truck_base) samtruck.middle(k - truck_base) else if (k < g.vehicles.len and g.vehicles[k].alive()) g.vehicles[k].center() else null,
        .ship => |k| ships.middle(k),
        .soldier => |k| soldierAt(g, k),
        .point => |p| p,
        else => null,
    };
}

fn soldierAt(g: *const Game, k: usize) ?Vec3 {
    if (k == game_mod.you) return if (g.dead <= 0 and !driving.driving() and !air.flying()) g.player.center() else null;

    if (k >= g.bots.items.len) return null;

    const b = g.bots.items[k];

    return if (b.alive() and !b.riding) b.chest() else null;
}

pub fn targetVel(g: *const Game, t: guided.Target) Vec3 {
    return switch (t) {
        .jet => |k| if (k < air.crafts.len) air.crafts[k].vel else .{},
        .vehicle => |k| if (k >= truck_base) samtruck.velocity(k - truck_base) else if (k < g.vehicles.len) g.vehicles[k].forward().scale(g.vehicles[k].speed) else .{},
        .ship => |k| ships.velocity(k),
        .soldier => |k| if (k == game_mod.you) g.player.vel else if (k < g.bots.items.len) g.bots.items[k].body.vel else .{},
        else => .{},
    };
}

pub fn hits(from: Vec3, dir: Vec3, len: f32) ?shared.geom.Hit {
    const h = movement.raycast(world.pieces, from, dir, len) orelse return null;
    const at = from.add(dir.scale(h.t));

    if (@max(@abs(at.x), @abs(at.z)) < shared.terrain.play + 4) return h;

    const t = shared.terrain.raycast(from, dir, len) orelse return null;
    const ground = from.add(dir.scale(t));

    return .{ .t = t, .normal = shared.terrain.normal(ground.x, ground.z) };
}

pub fn hunted(t: guided.Target) bool {
    for (shots) |s| {
        if (s.m.active and !s.m.fooled and guided.same(s.m.target, t)) return true;
    }

    return false;
}

pub const Threat = struct { pos: Vec3, distance: f32, owner: u8, count: usize = 1, volley: bool = false };

pub fn threat(jet: usize) ?Threat {
    return threatTo(.{ .jet = @intCast(jet) }, air.crafts[jet].center());
}

pub fn threatTo(who: guided.Target, at: Vec3) ?Threat {
    var best: ?Threat = null;
    var count: usize = 0;

    for (shots) |s| {
        if (!s.m.active or s.m.fooled or !guided.same(s.m.target, who)) continue;

        if (!s.m.burning() or !s.m.tipping() and guided.angle(s.m.vel, at.sub(s.m.pos)) > s.m.made().view) continue;

        const d = s.m.pos.distance(at);

        count += 1;
        if (best == null or d < best.?.distance) best = .{ .pos = s.m.pos, .distance = d, .owner = s.m.owner, .volley = s.air_salvo };
    }

    if (best) |*t| t.count = count;
    return best;
}

pub fn carry(g: *Game, dt: f32) void {
    own_only = true;
    fly(g, dt);
    own_only = false;
}

var own_only = false;

fn fly(g: *Game, dt: f32) void {
    for (&shots, 0..) |*s, i| {
        const m = &s.m;

        if (!m.active or (own_only and m.owner != game_mod.you)) continue;

        const owner = g.blast_by;

        by = m.owner;

        if (by != game_mod.you) g.blast_by = by;

        defer {
            by = game_mod.you;
            g.blast_by = owner;
        }

        const before = m.pos;

        if (s.air_salvo) {
            if (m.target == .jet and m.target.jet < air.crafts.len) {
                const jet = m.target.jet;
                const a = air.crafts[jet];
                _ = jetarms.air_flares[jet].divert(m, a.center(), a.vel);
            }
        } else if (guided.fooled(m.*, &jetarms.flares, targetPos(g, m.target) orelse m.pos)) |k| {
            m.fooled = true;
            s.flare = @intCast(k);
        }

        if (s.flare) |k| {
            const f = jetarms.flares[k];

            if (f.active) m.target = .{ .point = f.pos } else s.flare = null;
        }

        const at = targetPos(g, m.target);
        const moving = targetVel(g, m.target);

        const heading = m.vel.normalize();

        guided.step(m, at, moving, dt);
        s.steer = s.steer.lerp(m.vel.normalize().sub(heading).scale(1 / @max(dt, 1e-4)), 1 - @exp(-9 * dt));

        if (s.air_salvo or (battle.online() and m.owner != game_mod.you)) {
            const segment = m.pos.sub(before);
            const distance = segment.length();
            const blocked = s.air_salvo and distance > 0.001 and movement.raycast(world.pieces, before, segment.scale(1 / distance), distance) != null;
            const met = m.active and !blocked and at != null and guided.struck(m.*, at.?, moving, jet_size, dt);
            const lost = s.air_salvo and (at == null or (m.target == .jet and air.crafts[m.target.jet].grounded));

            if (!m.active or blocked or lost or met or m.pos.y <= floorOf(m.pos)) {
                const hit = met and !lost and !m.fooled;
                const kept = hit and m.owner != game_mod.you and killcam.grazed(g, i, before);
                if (hit and !battle.online() and (m.target == .jet or m.target == .ship)) strike(g, m.target, s.damage, m.pos);

                m.active = false;

                if (!kept) fireball(g, before, m.vel.scale(0.1), 3);
            } else blaze(g, s, i, false, 1, dt);
            continue;
        }

        if (!m.active) {
            fireball(g, before, m.vel.scale(0.2), 3.2 * @min(1, s.size));
            g.explode(before, 3, 0, 0);
            shrink(g, before);

            continue;
        }

        if (at) |p| if (guided.struck(m.*, p, moving, jet_size, dt)) {
            impact(g, i, m.target, s.damage, m.pos.lerp(p, 0.5), m.pos);

            continue;
        };

        const way = m.pos.sub(before);
        const len = way.length();

        if (len > 1e-4 and (s.rocket or m.lived > 0.6)) if (ray(before, way.scale(1 / len), len)) |h| if (!(h.ship and guided.same(s.from, .{ .ship = @intCast(h.index) }))) {
            const spot = before.add(way.scale(h.t / len));

            const hull: guided.Target = if (h.ship) .{ .ship = @intCast(h.index) } else .{ .vehicle = @intCast(truck_base + h.index) };
            const dealt = if (s.rocket) shared.carguns.shell_heavy else s.damage;

            impact(g, i, hull, dealt, spot, spot);

            continue;
        };

        if (s.rocket and len > 1e-4) if (air.hitCraft(before, way.scale(1 / len), len, null)) |h| {
            const spot = before.add(way.scale(h.t / len));

            impact(g, i, .{ .jet = @intCast(h.index) }, shared.carguns.shell_jet, spot, spot);

            continue;
        };

        if (len > 1e-4) if (driving.rayVehicles(g, before, way.scale(1 / len), len, ownCar(s.from))) |h| {
            const spot = before.add(way.scale(h.t / len));

            impact(g, i, .{ .vehicle = @intCast(h.index) }, s.damage, spot, spot);

            continue;
        };

        if (len > 1e-4) if (hits(before, way.scale(1 / len), len)) |h| {
            burst(g, s, before.add(way.scale(@max(0, h.t - 0.2) / len)));

            continue;
        };

        if (shared.terrain.waterSurface(m.pos.x, m.pos.z)) |level| if (m.pos.y < level) {
            burst(g, s, m.pos);

            continue;
        };

        if (missilecam.ridden() == i) fx.own_trail = i else if (fx.own_trail == i) fx.own_trail = std.math.maxInt(usize);

        const own = if (air.seat) |k| guided.same(s.from, .{ .jet = @intCast(k) }) else false;
        const roof = if (carguns.armed(g)) |k| guided.same(s.from, .{ .vehicle = @intCast(k) }) else false;
        const thick = if (own) std.math.clamp((m.pos.distance(air.crafts[air.seat.?].pos) - 30) / 1400, 0.04, 0.22) else if (roof) std.math.clamp((m.pos.distance(driving.eyeNow()) - 8) / 110, 0.16, 0.75) else 1;

        blaze(g, s, i, own or roof, thick, dt);
    }
}

fn ownCar(from: guided.Target) ?usize {
    return switch (from) {
        .vehicle => |k| if (k < truck_base) k else null,
        else => null,
    };
}

fn anyWay(g: *Game) Vec3 {
    const y = g.rand() * 2 - 1;
    const a = g.rand() * std.math.tau;
    const r = @sqrt(1 - y * y);

    return .{ .x = r * @cos(a), .y = y, .z = r * @sin(a) };
}

pub fn fireball(g: *Game, at: Vec3, vel: Vec3, size: f32) void {
    comets(g, at, vel, size);
    boom.go(at, vel, size);
}

pub fn comets(g: *Game, at: Vec3, vel: Vec3, size: f32) void {
    if (size < 4) return;

    for (0..if (lean) 4 else 7) |_| {
        const out = anyWay(g);

        chip(g, at.add(out.scale(size * 0.3)), vel.add(out.scale(size * (2.6 + 3.4 * g.rand()))).add(.{ .y = size * 0.7 }));
    }
}

pub fn shrink(g: *Game, at: Vec3) void {
    for (&g.explosions.items) |*e| {
        if (!e.active or e.own or e.pos.distance(at) >= 0.01) continue;

        e.own = true;
        e.loud = e.radius;
        e.radius = @min(e.radius, 2);
    }
}

pub fn burn(at: Vec3, strength: f32) void {
    boom.flame(at, 0.7 + 0.75 * strength, math.clamp01(strength * 1.3), 1);
}

pub fn smoulder(at: Vec3, size: f32) void {
    boom.flame(at, 3.4 * size, 1, 1.35);
}

fn burst(g: *Game, s: *Shot, at: Vec3) void {
    s.m.active = false;
    boom.thrust = if (s.m.vel.length() > 1) s.m.vel.normalize() else .{};

    const big = 0.4 + 0.6 * @min(1, s.size);

    if (at.y - floorOf(at) < 7) groundBlast(g, at, 9 * big) else fireball(g, at, s.m.vel.scale(0.12), 11 * big);

    g.explode(at, 6, 130 * s.blast_scale, 12 * s.blast_scale);
    shrink(g, at);

    if (s.rocket) shoveAround(g, at);
}

fn shoveAround(g: *Game, at: Vec3) void {
    for (&g.vehicles, 0..) |*v, i| {
        if (!v.alive() or v.remote or @import("battle.zig").warded(.{ .vehicle = @intCast(i) })) continue;

        const off = v.center().sub(at);
        const f = shared.weapons.splashFalloff(off.length(), 7);

        if (f <= 0) continue;

        const way = Vec3{ .x = off.x, .z = off.z };
        const flat = if (way.length() > 0.2) way.normalize() else v.forward();

        v.speed += flat.dot(v.forward()) * 6 * f;
        v.side += flat.dot(v.right()) * 5 * f;
    }
}

pub fn floorOf(p: Vec3) f32 {
    return @max(shared.terrain.height(p.x, p.z), shared.terrain.waterSurface(p.x, p.z) orelse -1e9);
}

pub fn groundBlast(g: *Game, at: Vec3, size: f32) void {
    comets(g, at, .{ .y = size * 0.5 }, size);
    g.scorch(at, size * 1.9, @import("energy.zig").bullet);

    for (0..2) |_| {
        const a = g.rand() * std.math.tau;

        g.scorch(at.add(.{ .x = @cos(a) * size * 0.75, .z = @sin(a) * size * 0.75 }), size * (0.7 + 0.5 * g.rand()), @import("energy.zig").bullet);
    }

    boom.go(.{ .x = at.x, .y = @min(at.y, floorOf(at) + size * 0.85), .z = at.z }, .{ .y = size * 0.4 }, size);
}

fn impact(g: *Game, i: usize, target: guided.Target, amount: f32, blast: Vec3, hit: Vec3) void {
    const watching = killcam.watch(g, target);
    burst(g, &shots[i], blast);
    strike(g, target, amount, hit);

    if (watching and g.dead > 0) killcam.fatal(g, i, target, blast);
}

fn strike(g: *Game, t: guided.Target, amount: f32, at: Vec3) void {
    switch (t) {
        .jet => |k| hitJet(g, k, amount),
        .vehicle => |k| if (k >= truck_base) samtruck.damage(g, k - truck_base, amount, at) else driving.damage(g, k, amount, at),
        .ship => |k| ships.damage(g, k, amount, at),
        .soldier => |k| if (k == game_mod.you) {
            g.hit_by = by;
            g.hurt(amount, at);
        } else if (by == game_mod.you) g.damageBot(k, amount, at, false) else g.botHurtBot(k, amount, by),
        else => {},
    }

    if (by == game_mod.you) g.hit_marker = 0.2;
}

pub fn hitJet(g: *Game, k: u8, amount: f32) void {
    const before = air.crafts[k];

    midair = before.alive() and !before.grounded;
    air.damage(g, k, amount);
    midair = false;

    if (!before.alive() or before.grounded or air.crafts[k].hp > 0) return;

    for (&falls) |*f| {
        if (f.active) continue;

        f.* = .{ .active = true, .jet = k, .pos = before.pos, .vel = before.vel, .yaw = before.yaw, .pitch = before.pitch, .roll = before.roll, .spin = 1 };
        f.lost = if (g.rand() < 0.5) 0 else 1;
        f.spin = if (f.lost == 0) 1 else -1;
        shed(g, before, f.lost);
        broke[k] = @as(u8, 1) << @intCast(f.lost);
        air.crafts[k].pos = before.pos;
        air.crafts[k].prev = before.pos;

        return;
    }
}

var midair = false;

pub fn crash(g: *Game, i: usize, at: Vec3) void {
    const a = air.crafts[i];

    broke[i] = 0;

    if (midair) return fireball(g, at, a.vel.scale(0.1), 5);

    if (a.grounded and a.speed < 12) {
        const part: u8 = if (g.rand() < 0.5) 0 else 1;
        var torn = a;

        torn.vel = .{ .y = 1.5 };
        shed(g, torn, part);
        broke[i] = @as(u8, 1) << @intCast(part);

        return fireball(g, at.add(.{ .y = 1 }), .{ .y = 7 }, 7);
    }

    if (at.y - floorOf(at) > 9) return fireball(g, at, a.vel.scale(0.1), 8);

    groundBlast(g, at, 7.5);

    var flung = a;

    flung.pos.y = floorOf(a.pos) + 2;
    flung.vel = .{ .x = a.vel.x * 0.16, .y = 4, .z = a.vel.z * 0.16 };
    flung.pitch = 0;
    flung.roll = 0;

    for ([_]u8{ 0, 1 }) |part| shed(g, flung, part);

    broke[i] = 3;
}

pub fn wreckage(g: *Game, i: usize, dt: f32) void {
    const a = air.crafts[i];

    if (falling(i) != null or a.wreck <= 0 or g.rand() > dt * 16) return;

    const at = a.center().add(a.forward().scale((g.rand() - 0.5) * a.spec().radius * 0.8));

    if (at.y > floorOf(at) - 0.5) burn(at, math.clamp01(a.wreck / 9));
}

fn wingAt(kind: usize, part: u8) Vec3 {
    const s = air.specs[kind];

    return .{ .x = s.radius * 0.36 * (if (part == 0) @as(f32, 1) else -1), .y = s.height * 0.4, .z = -s.radius * 0.12 };
}

fn shed(g: *Game, a: air.Craft, part: u8) void {
    if (!jetparts.ready(a.kind)) return;

    const b = a.basis();
    const hand: f32 = if (part == 0) 1 else -1;

    for (&pieces) |*p| {
        if (p.active) continue;

        const at = placed(a.pos, b, wingAt(a.kind, part));

        p.* = .{ .active = true, .kind = a.kind, .part = part, .center = at, .vel = a.vel.scale(0.72).add(b.x.scale(hand * (9 + 6 * g.rand()))).add(b.y.scale(7 + 8 * g.rand())), .basis = b, .axis = b.z.add(b.x.scale(0.35 * (g.rand() - 0.5))).normalize(), .spin = hand * (3 + 2.5 * g.rand()) };

        return;
    }
}

fn rolled(v: Vec3, axis: Vec3, turn: f32) Vec3 {
    const c = @cos(turn);

    return v.scale(c).add(axis.cross(v).scale(@sin(turn))).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn tumble(g: *Game, dt: f32) void {
    for (&pieces, 0..) |*p, i| {
        if (!p.active) continue;

        p.age += dt;

        if (p.down > 0) {
            p.down += dt;

            if (g.rand() < dt * 9) burn(p.center, 0.7 * math.clamp01(1 - p.down / piece_rest));

            if (p.down > piece_rest) p.active = false;

            continue;
        }

        p.vel.y -= fall_pull * dt;
        p.vel = p.vel.scale(@exp(-dt * 0.35));
        p.center = p.center.add(p.vel.scale(dt));

        const turn = p.spin * dt;

        p.basis = .{ .x = rolled(p.basis.x, p.axis, turn), .y = rolled(p.basis.y, p.axis, turn), .z = rolled(p.basis.z, p.axis, turn) };

        if (p.age < 6) fx.feed(piece_trail + i, .black, p.center, p.vel.scale(0.05), 0.55);
        if (p.age < 5 and g.rand() < dt * (if (lean) @as(f32, 7) else 16)) boom.lick(p.center, p.vel, 0.8);

        const soil = floorOf(p.center);

        if (p.center.y > soil and p.age < piece_most) continue;

        const wet = shared.terrain.waterSurface(p.center.x, p.center.z) != null;

        p.active = !wet and p.age < piece_most;

        if (p.center.y > soil + 1) continue;

        p.center.y = soil + 0.35;
        p.down = 0.01;
        groundBlast(g, p.center, 2.6);
    }
}

pub fn drawTorn(r: *gfx.Renderer, jet: usize, pos: Vec3, b: Basis) bool {
    const kind = air.crafts[jet].kind;

    if (!jetparts.ready(kind)) return false;

    if (broke[jet] == 0) return false;

    jetparts.burnt = falling(jet) == null;
    defer jetparts.burnt = false;

    for (0..jetparts.count) |k| {
        if (broke[jet] & (@as(u8, 1) << @intCast(k)) == 0) jetparts.draw(r, kind, k, pos, b, air.specs[kind].scale);
    }

    return true;
}

fn drop(g: *Game, dt: f32) void {
    for (&falls, 0..) |*f, i| {
        if (!f.active) continue;

        const c = &air.crafts[f.jet];

        if (c.hp > 0 or !c.active) {
            f.active = false;

            continue;
        }

        f.age += dt;
        f.vel.y -= fall_pull * dt;
        f.vel = f.vel.scale(@exp(-dt * (if (f.vel.y > 0) climb_drag else 0.12)));

        const before = f.pos;

        f.pos = f.pos.add(f.vel.scale(dt));
        f.roll += f.spin * dt * (1.4 + @min(f.age, 2) * 1.1);
        f.pitch = math.approach(f.pitch, std.math.atan2(f.vel.y, f.vel.flatLength()), dt * 0.9);

        const way = f.pos.sub(before);
        const len = way.length();
        const soil = @max(shared.terrain.height(f.pos.x, f.pos.z), shared.terrain.waterSurface(f.pos.x, f.pos.z) orelse -1e9);
        const wall = if (len > 1e-4) hits(before, way.scale(1 / len), len) else null;

        c.wreck = @max(c.wreck, 11);

        if (wall != null or f.pos.y <= soil or f.age > fall_most) {
            if (wall == null) f.pos.y = soil;

            c.pos = f.pos;
            c.prev = f.pos;
            f.active = false;
            fireball(g, f.pos.add(.{ .y = 2 }), .{ .x = f.vel.x * 0.25, .y = 9, .z = f.vel.z * 0.25 }, 11);
            g.explode(f.pos.add(.{ .y = 1 }), 9, 120, 14);
            shrink(g, f.pos.add(.{ .y = 1 }));

            var flung = c.*;

            flung.pos.y += 2;
            flung.vel = .{ .x = f.vel.x * 0.3, .y = 5, .z = f.vel.z * 0.3 };
            shed(g, flung, 1 - f.lost);
            broke[f.jet] = 3;

            for ([_]f32{ 0.7, 1.9, 4 }) |wait| boom.after(f.pos.add(.{ .x = (g.rand() - 0.5) * 8, .y = 1, .z = (g.rand() - 0.5) * 8 }), 2 + 2 * g.rand(), wait + g.rand());

            continue;
        }

        c.prev = c.pos;
        c.pos = f.pos;
        fx.feed(fall_trail + i, .black, c.center(), f.vel.scale(0.05), 1);

        if (g.rand() < dt * (if (lean) @as(f32, 14) else 34)) boom.lick(placed(f.pos, c.basis(), wingAt(c.kind, f.lost).scale(0.55)), f.vel, 1.5);
    }
}

pub const Pose = struct { yaw: f32, pitch: f32, roll: f32 };

pub fn falling(jet: usize) ?Pose {
    for (falls) |f| {
        if (f.active and f.jet == jet) return .{ .yaw = f.yaw, .pitch = f.pitch, .roll = f.roll };
    }

    return null;
}

pub const Box = struct { pos: Vec3, basis: Basis, half: Vec3, lift: f32 };

pub fn within(b: Box, p: Vec3) Vec3 {
    const rel = p.sub(b.pos);

    return math.vec(rel.dot(b.basis.x), rel.dot(b.basis.y) - b.lift, rel.dot(b.basis.z));
}

pub fn boxRay(b: Box, origin: Vec3, dir: Vec3, limit: f32) ?Hit {
    if (shared.geom.raySphere(origin, dir, limit, b.pos.add(b.basis.y.scale(b.lift)), b.half.length()) == null) return null;

    const o3 = within(b, origin);
    const o = [3]f32{ o3.x, o3.y, o3.z };
    const d = [3]f32{ dir.dot(b.basis.x), dir.dot(b.basis.y), dir.dot(b.basis.z) };
    const half = [3]f32{ b.half.x, b.half.y, b.half.z };
    const axes = [3]Vec3{ b.basis.x, b.basis.y, b.basis.z };
    var t0: f32 = 0;
    var t1 = limit;
    var normal = dir.neg();

    for (0..3) |k| {
        if (@abs(d[k]) < 1e-6) {
            if (@abs(o[k]) > half[k]) return null;

            continue;
        }

        const side: f32 = if (d[k] > 0) 1 else -1;
        const entry = (-side * half[k] - o[k]) / d[k];

        if (entry > t0) {
            t0 = entry;
            normal = axes[k].scale(-side);
        }

        t1 = @min(t1, (side * half[k] - o[k]) / d[k]);
    }

    return if (t0 > t1) null else .{ .index = 0, .t = t0, .normal = normal };
}

pub fn pushOut(b: Box, p: Vec3, r: f32, tall: f32) ?Vec3 {
    const q = within(b, p);
    const x = b.half.x + r;
    const z = b.half.z + r;

    if (@abs(q.x) >= x or @abs(q.z) >= z or q.y >= b.half.y or q.y + tall <= -b.half.y) return null;

    const dx = x - @abs(q.x);
    const dz = z - @abs(q.z);
    const way = if (dx < dz) b.basis.x.scale(std.math.sign(q.x + 1e-6) * dx) else b.basis.z.scale(std.math.sign(q.z + 1e-6) * dz);

    return math.vec(way.x, 0, way.z);
}

pub fn shove(walker: *movement.Player, b: Box) bool {
    const push = pushOut(b, walker.pos, movement.radius, movement.height) orelse return false;
    const len = push.length();

    walker.pos = walker.pos.add(push);

    if (len > 1e-4) {
        const n = push.scale(1 / len);
        const into = walker.vel.dot(n);

        if (into < 0) walker.vel = walker.vel.sub(n.scale(into));
    }

    return true;
}

pub fn turned(b: Basis, yaw: f32) Basis {
    const c = @cos(yaw);
    const s = @sin(yaw);

    return .{ .x = b.x.scale(c).sub(b.z.scale(s)), .y = b.y, .z = b.z.scale(c).add(b.x.scale(s)) };
}

pub fn tipped(b: Basis, up: f32) Basis {
    const c = @cos(up);
    const s = @sin(up);

    return .{ .x = b.x, .y = b.y.scale(c).sub(b.z.scale(s)), .z = b.z.scale(c).add(b.y.scale(s)) };
}

fn smokeLight(id: shared.environment.Id) [3]f32 {
    const d = id.definition();

    if (d.night > 0) return .{ 0.25, 0.3, 0.38 };
    if (d.rain > 0) return .{ 0.56, 0.59, 0.63 };

    var out: [3]f32 = undefined;
    var most: f32 = 0;

    for (&out, d.direct, d.fill) |*o, sun, sky| {
        o.* = 0.4 * sun + 0.6 * sky;
        most = @max(most, o.*);
    }

    for (&out) |*o| o.* /= @max(most, 1);

    return out;
}

pub fn placed(at: Vec3, b: Basis, p: Vec3) Vec3 {
    return at.add(b.x.scale(p.x)).add(b.y.scale(p.y)).add(b.z.scale(p.z));
}
