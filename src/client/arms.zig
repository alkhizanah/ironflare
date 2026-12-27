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
const ships = @import("ships.zig");
const captains = @import("captains.zig");
const crews = @import("crews.zig");
const missilecam = @import("missilecam.zig");
const missileart = @import("missileart.zig");
const bombs = @import("bombs.zig");
const jetarms = @import("jetarms.zig");
const worldfx = @import("fx.zig");
const game_mod = @import("game.zig");
const battle = @import("battle.zig");
const fx = @import("guidedfx.zig");
const haptics = @import("haptics.zig");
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
    from: guided.Target = .none,
    flare: ?u8 = null,
    size: f32 = 1,
    vent: f32 = 0,
    root: Vec3 = .{},
    root_vel: Vec3 = .{},
    lit: bool = false,
    rocket: bool = false,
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

const Blast = struct { at: Vec3 = .{}, vel: Vec3 = .{}, size: f32 = 0, seed: f32 = 0, age: f32 = blast_life };

const blast_life: f32 = 4.2;
const lean = @import("assets.zig").mobile;
const blast_lobes = if (lean) 6 else 9;

var blasts: [10]Blast = @splat(.{});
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
    if ((!live() and !lava.active()) or clear != 0) return;

    samtruck.load();
    carguns.load();
    ships.load();
    bombs.load();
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
    blasts = @splat(.{});
    chips = @splat(.{});
    jolt_age = 9;
    fx.reset();
    bombs.reset();
    jetarms.reset();
    missilecam.reset();
    @import("downcam.zig").reset();
    samtruck.park(g);
    carguns.park(g);
    ships.clear();
    crews.clear();

    const m = shared.maps.battle.current() orelse return;

    if (!live()) return;

    standJets(m);

    for (m.trucks, 0..) |b, i| {
        if (i >= samtruck.count) break;
        if (!samtruck.ready(shared.samtruck.kindOf(i))) continue;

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

    for (&blasts) |*b| b.age = @min(b.age + dt, blast_life);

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

pub fn leave(k: usize, at: Vec3, vel: Vec3, size: f32) void {
    const s = &shots[k];

    s.vent = vent_time;
    s.root = at;
    s.root_vel = vel;
    s.size = 0.75 + 0.55 * size;
    fx.hatch(at, vel, size);
}

pub fn loose(k: usize, at: Vec3, back: Vec3, vel: Vec3, size: f32) void {
    shots[k].size = size;
    shots[k].lit = true;
    fx.ignite(at, back, vel, 0.72 * size);
}

fn chip(g: *Game, at: Vec3, vel: Vec3) void {
    fx.cut(chip_trail + chip_next);
    chips[chip_next] = .{ .active = true, .pos = at, .vel = vel, .life = 1.1 + 1.5 * g.rand() };
    chip_next = (chip_next + 1) % chips.len;
}

fn shards(dt: f32) void {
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

    alarm_wait = 0.16 + 0.8 * math.clamp01(danger.distance / 800);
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
    r.firing_light = if (live()) samtruck.firingLight(eye) else @splat(0);
    if (!live()) return;

    ships.shade(r, eye);
    air.shade(r, eye);
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, alpha: f32) void {
    if (!live()) return;

    samtruck.draw(r, eye, alpha);
    ships.draw(r, eye, alpha);

    bombs.draw(r);

    for (pieces) |p| {
        if (!p.active or !gfx.sphereVisible(p.center, 9)) continue;

        jetparts.draw(r, p.kind, p.part, placed(p.center, p.basis, wingAt(p.kind, p.part).neg()), p.basis, air.specs[p.kind].scale);
    }

    if (r.phase == .shadow) return;

    for (shots) |s| {
        if (!s.m.active or !gfx.sphereVisible(s.m.pos, 3) or s.m.pos.distance(eye) > missile_seen) continue;

        missileart.draw(r, s.m.pos, s.m.vel.normalize(), s.m.lived * 0.7, s.size);
    }
}

pub fn effects(r: *gfx.Renderer, v: View) void {
    if ((!live() and !lava.active()) or r.phase != .main) return;

    ships.surface(v.eye);
    fx.collect(v.eye);
    lava.steam(@floatCast(@mod(rl.GetTime(), 8160)));

    for (shots, 0..) |s, k| {
        if (!s.m.active or !s.m.lit()) continue;

        const back = s.m.vel.normalize().neg();
        const at = s.m.pos.add(back.scale(missileart.missile_tail * s.size));

        if (missilecam.ridden() == k) {
            fx.plume(at, back.scale(2.6), 0.24, .{ 1, 0.62, 0.3 }, 0.8);
            fx.light(at, 0.42, .{ 1, 0.8, 0.5 }, 0.8);

            continue;
        }

        const end = math.clamp01(s.m.fuel / sputter);
        const cough = if (end < 1) 0.45 + 0.55 * fx.flicker(@floatFromInt(k * 3)) else 1;

        fx.motor(at, back, s.size, (0.25 + 0.75 * end) * cough, @max(0, s.m.lived - s.m.made().drop), @floatFromInt(k));
    }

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

    for (blasts) |b| {
        if (b.age < blast_life) drawBlast(b, v.eye);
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
    @import("battle.zig").fired(m.owner);

    for (&shots, 0..) |*s, i| {
        if (s.m.active) continue;

        s.* = .{ .m = m, .damage = amount, .from = from };
        if (battle.online() and m.owner == game_mod.you) @import("battleonline.zig").launch(m);
        fx.cut(i);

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

pub const Threat = struct { pos: Vec3, distance: f32, owner: u8 };

pub fn threat(jet: usize) ?Threat {
    return threatTo(.{ .jet = @intCast(jet) }, air.crafts[jet].center());
}

pub fn threatTo(who: guided.Target, at: Vec3) ?Threat {
    var best: ?Threat = null;

    for (shots) |s| {
        if (!s.m.active or s.m.fooled or !guided.same(s.m.target, who)) continue;

        if (!s.m.burning() or !s.m.tipping() and guided.angle(s.m.vel, at.sub(s.m.pos)) > s.m.made().view) continue;

        const d = s.m.pos.distance(at);

        if (best == null or d < best.?.distance) best = .{ .pos = s.m.pos, .distance = d, .owner = s.m.owner };
    }

    return best;
}

fn fly(g: *Game, dt: f32) void {
    for (&shots, 0..) |*s, i| {
        const m = &s.m;

        if (!m.active) continue;

        const owner = g.blast_by;

        by = m.owner;

        if (by != game_mod.you) g.blast_by = by;

        defer {
            by = game_mod.you;
            g.blast_by = owner;
        }

        const before = m.pos;

        if (guided.fooled(m.*, &jetarms.flares, targetPos(g, m.target) orelse m.pos)) |k| {
            m.fooled = true;
            s.flare = @intCast(k);
        }

        if (s.flare) |k| {
            const f = jetarms.flares[k];

            if (f.active) m.target = .{ .point = f.pos } else s.flare = null;
        }

        const at = targetPos(g, m.target);
        const moving = targetVel(g, m.target);

        guided.step(m, at, moving, dt);

        if (battle.online() and m.owner != game_mod.you) {
            // The shooter reports damage. Remote missiles only supply trails,
            // incoming warnings and countermeasure cues.
            if (!m.active or (at != null and guided.struck(m.*, at.?, moving, jet_size, dt)) or m.pos.y <= floorOf(m.pos)) {
                m.active = false;
                fireball(g, before, m.vel.scale(0.1), 3);
            } else fx.feed(i, if (m.lit()) .boost else .coast, m.pos, .{}, 0.55);
            continue;
        }

        if (!m.active) {
            fireball(g, before, m.vel.scale(0.2), 3.2 * @min(1, s.size));
            g.explode(before, 3, 0, 0);
            shrink(g, before);

            continue;
        }

        if (at) |p| if (guided.struck(m.*, p, moving, jet_size, dt)) {
            burst(g, s, m.pos.lerp(p, 0.5));
            strike(g, m.target, s.damage, m.pos);

            continue;
        };

        const way = m.pos.sub(before);
        const len = way.length();

        if (len > 1e-4 and (s.rocket or m.lived > 0.6)) if (ray(before, way.scale(1 / len), len)) |h| if (!(h.ship and guided.same(s.from, .{ .ship = @intCast(h.index) }))) {
            const spot = before.add(way.scale(h.t / len));

            burst(g, s, spot);
            strike(g, if (h.ship) .{ .ship = @intCast(h.index) } else .{ .vehicle = @intCast(truck_base + h.index) }, if (s.rocket) shared.carguns.shell_heavy else s.damage, spot);

            continue;
        };

        if (s.rocket and len > 1e-4) if (air.hitCraft(before, way.scale(1 / len), len, null)) |h| {
            const spot = before.add(way.scale(h.t / len));

            burst(g, s, spot);
            strike(g, .{ .jet = @intCast(h.index) }, shared.carguns.shell_jet, spot);

            continue;
        };

        if (len > 1e-4) if (driving.rayVehicles(g, before, way.scale(1 / len), len, ownCar(s.from))) |h| {
            const spot = before.add(way.scale(h.t / len));

            burst(g, s, spot);
            strike(g, .{ .vehicle = @intCast(h.index) }, s.damage, spot);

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

        const tail = m.pos.sub(m.vel.normalize().scale((missileart.missile_tail + 0.5) * s.size));

        fx.widen(i, @min(1, 0.3 + 0.7 * s.size));

        if (m.lit() and !s.lit) {
            s.lit = true;

            if (m.made().drop > 0) fx.ignite(tail, m.vel.normalize().neg(), m.vel, s.size);
        }

        if (s.vent > 0) {
            s.vent -= dt;
            s.root = s.root.add(s.root_vel.scale(dt));
            fx.vent(s.root, s.root_vel, s.size, math.clamp01(s.vent / vent_time));
        }

        if (m.lit()) fx.feed(i, .boost, tail, m.vel.scale(-0.03), thick * (0.35 + 0.65 * math.clamp01(m.fuel / sputter))) else if (!m.burning()) fx.feed(i, .coast, tail, .{}, thick);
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

fn cloudCell(i: usize) fx.Cell {
    return @fromBackingInt(@as(u8, @intCast(i % 4)));
}

pub fn fireball(g: *Game, at: Vec3, vel: Vec3, size: f32) void {
    var slot: *Blast = &blasts[0];

    for (&blasts) |*b| {
        if (b.age >= blast_life) {
            slot = b;

            break;
        }

        if (b.age > slot.age) slot = b;
    }

    slot.* = .{ .at = at, .vel = vel, .size = size, .seed = g.rand(), .age = 0 };

    if (size > 6) for (0..7) |_| {
        const out = anyWay(g);

        chip(g, at.add(out.scale(size * 0.3)), vel.add(out.scale(size * (2.6 + 3.4 * g.rand()))).add(.{ .y = size * 0.5 }));
    };

    for (0..@intFromFloat(@min(if (lean) 4 else 10, size))) |i| {
        const out = anyWay(g);

        fx.puff(.{ .at = at.add(out.scale(size * 0.5)), .vel = vel.scale(0.5).add(out.scale(size * (0.5 + 0.9 * g.rand()))), .drag = 1.3, .lift = 0.25, .life = if (lean) 3 + 1.5 * g.rand() else 5 + 4 * g.rand(), .from = size * 0.35, .to = size * (0.8 + 0.5 * g.rand()), .tint = .{ 0.2, 0.19, 0.185 }, .late = .{ 0.46, 0.46, 0.48 }, .alpha = 0.6, .shade = 0.85, .cell = cloudCell(i), .turn = g.rand() * 6, .spin = (g.rand() * 2 - 1) * 0.3, .blow = 1 });
    }

    for (0..14) |_| {
        const out = anyWay(g);

        fx.puff(.{ .at = at.add(out.scale(size * 0.5)), .vel = vel.add(out.scale(size * (4 + 7 * g.rand()))), .drag = 1.5, .lift = -16, .life = 0.6 + 0.8 * g.rand(), .from = size * 0.03, .to = size * 0.008, .tint = .{ 1, 0.82, 0.48 }, .late = .{ 1, 0.4, 0.12 }, .shade = 0, .cell = .streak, .axial = 0.05 });
    }
}

pub fn shrink(g: *Game, at: Vec3) void {
    for (&g.explosions.items) |*e| {
        if (e.active and e.pos.distance(at) < 0.01) e.radius = @min(e.radius, 2);
    }
}

fn fade(from: f32, to: f32, v: f32) f32 {
    const k = math.clamp01((v - from) / (to - from));

    return k * k * (3 - 2 * k);
}

fn hash(seed: f32, k: f32) f32 {
    const v = @sin(seed * 91.7 + k * 12.9898) * 43758.547;

    return v - @floor(v);
}

fn drawBlast(b: Blast, eye: Vec3) void {
    const a = b.age;
    const grow = 1 - @exp(-a * 6);
    const at = b.at.add(b.vel.scale((1 - @exp(-a * 1.7)) / 1.7)).add(.{ .y = b.size * 0.09 * a });
    const to = eye.sub(at);
    const toward = to.normalize();
    const lens = at.add(toward.scale(@min(b.size * 1.6, to.length() * 0.5)));

    for (0..blast_lobes) |i| {
        const k: f32 = @floatFromInt(i);
        const y = 1 - 2 * (k + 0.5) / blast_lobes;
        const turn = k * 2.39996 + b.seed * std.math.tau;
        const ring = @sqrt(1 - y * y);
        const r = hash(b.seed, k);
        const out = Vec3{ .x = ring * @cos(turn), .y = y, .z = ring * @sin(turn) };
        const half = b.size * (0.42 + 0.44 * grow + 0.07 * a) * (0.85 + 0.3 * r);
        const heat = math.clamp01(1.25 - a / (0.62 + 0.3 * r));
        const tone = 0.1 + 0.2 * math.clamp01(a / 3.2);
        const alpha = 0.96 * (1 - fade(blast_life * 0.42, blast_life, a));

        fx.put(at.add(out.scale(b.size * (0.14 + 0.44 * grow + 0.05 * a))), half, .{}, turn + (r - 0.5) * a * 0.7, .{ tone, tone * 0.97, tone * 0.95, alpha }, cloudCell(i), heat, 0.75 * (1 - heat), 0);
    }

    if (a < 0.13) fx.light(lens, b.size * (2.2 + a * 9), .{ 1, 0.94, 0.78 }, 1 - a / 0.13);

    if (a < 0.75) fx.light(lens, b.size * (if (lean) 0.7 + 0.3 * grow else 1.05 + 0.55 * grow), .{ 1, 0.58, 0.2 }, 0.85 * (1 - a / 0.75));
}

pub fn burn(g: *Game, at: Vec3, strength: f32) void {
    if (strength > 0.35) fx.puff(.{ .at = at, .vel = .{ .x = 0.3, .y = 2.2 + g.rand() }, .drag = 0.6, .lift = 1.5, .life = 0.5 + 0.35 * g.rand(), .from = 0.5, .to = 1.1 * strength, .tint = .{ 0.2, 0.16, 0.13 }, .late = .{ 0.1, 0.1, 0.1 }, .heat = 1, .shade = 0.3, .cell = cloudCell(@intFromFloat(g.rand() * 3.9)), .turn = g.rand() * 6, .spin = g.rand() * 2 - 1 });

    fx.puff(.{ .at = at.add(.{ .y = 0.7 }), .vel = .{ .x = 0.9 + 0.4 * g.rand(), .y = 3 + 1.4 * g.rand(), .z = 0.3 * g.rand() }, .drag = 0.12, .lift = 0.2, .life = 3.4 + 2.2 * g.rand(), .from = 0.7, .to = 2.4 + 1.8 * strength, .tint = .{ 0.1, 0.095, 0.09 }, .late = .{ 0.3, 0.3, 0.31 }, .shade = 0.8, .alpha = 0.35 + 0.5 * strength, .cell = cloudCell(@intFromFloat(g.rand() * 3.9)), .turn = g.rand() * 6, .spin = (g.rand() * 2 - 1) * 0.4 });
}

pub fn smoulder(g: *Game, at: Vec3, size: f32) void {
    const off = Vec3{ .x = (g.rand() - 0.5) * 3 * size, .z = (g.rand() - 0.5) * 3 * size };
    const wind = Vec3{ .x = 2.4 + 0.5 * g.rand(), .y = 6.5 + 1.5 * g.rand(), .z = 0.8 };

    fx.puff(.{ .at = at.add(off), .vel = .{ .x = 0.6, .y = 4 + 2 * g.rand() }, .drag = 0.6, .lift = 1.5, .life = 0.7 + 0.4 * g.rand(), .from = 2.2 * size, .to = 3.4 * size, .tint = .{ 0.22, 0.17, 0.13 }, .late = .{ 0.1, 0.1, 0.1 }, .heat = 1, .shade = 0.3, .cell = cloudCell(@intFromFloat(g.rand() * 3.9)), .turn = g.rand() * 6, .spin = g.rand() * 2 - 1 });
    fx.puff(.{ .at = at.add(off).add(.{ .y = 2.2 * size }), .vel = wind.scale(0.55 + 0.45 * size), .drag = 0.16, .lift = 0.2, .life = 4.2 + 1.2 * g.rand(), .from = 2.6 * size, .to = 9.5 * size, .tint = .{ 0.085, 0.08, 0.078 }, .late = .{ 0.27, 0.27, 0.28 }, .shade = 0.8, .alpha = 0.8, .cell = cloudCell(@intFromFloat(g.rand() * 3.9)), .turn = g.rand() * 6, .spin = (g.rand() * 2 - 1) * 0.3 });
}

fn burst(g: *Game, s: *Shot, at: Vec3) void {
    s.m.active = false;

    const big = 0.4 + 0.6 * @min(1, s.size);

    if (at.y - floorOf(at) < 7) groundBlast(g, at, 9 * big) else fireball(g, at, s.m.vel.scale(0.12), 11 * big);

    g.explode(at, 6, 130, 12);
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

const ring_puffs = if (lean) 9 else 26;
const ring_start = if (lean) 0.5 else 0.3;
const clods = if (lean) 5 else 12;

pub fn groundBlast(g: *Game, at: Vec3, size: f32) void {
    const wet = (shared.terrain.waterSurface(at.x, at.z) orelse -1e9) > shared.terrain.height(at.x, at.z);
    const low = at.y - floorOf(at) < 3;
    const dust = worldfx.inAir(worldfx.dustColor());
    const soil: [3]f32 = if (wet) .{ 0.93, 0.96, 0.98 } else .{ dust[0] / 255 * 0.62, dust[1] / 255 * 0.62, dust[2] / 255 * 0.62 };
    const base = Vec3{ .x = at.x, .y = floorOf(at) + size * 0.06, .z = at.z };

    fireball(g, at.add(.{ .y = size * 0.45 }), .{ .y = size * 0.5 }, size);

    if (wet and low) fx.plunge(base, size * 0.55);

    for (0..ring_puffs) |i| {
        const turn = (@as(f32, @floatFromInt(i)) + g.rand() * 0.7) / ring_puffs * std.math.tau;
        const out = Vec3{ .x = @cos(turn), .y = 0.05, .z = @sin(turn) };

        fx.puff(.{ .at = base.add(out.scale(size * ring_start)), .vel = out.scale(size * 5.4), .drag = 3.1, .lift = 0.7, .life = if (lean) 1.5 + 0.4 * g.rand() else 1.5 + 0.7 * g.rand(), .from = size * 0.12, .to = size * ((if (lean) 0.4 else 0.46) + 0.16 * g.rand()), .tint = soil, .late = soil, .alpha = if (wet and !low) 0.3 else if (lean) 0.85 else 0.62, .shade = if (wet) 0.25 else 0.55, .cell = cloudCell(i), .turn = g.rand() * 6, .spin = g.rand() - 0.5 });
    }

    if (wet) return;

    for (0..clods) |i| {
        const turn = g.rand() * std.math.tau;
        const out = Vec3{ .x = @cos(turn) * (0.15 + 0.45 * g.rand()), .y = 1, .z = @sin(turn) * (0.15 + 0.45 * g.rand()) };

        fx.puff(.{ .at = base, .vel = out.scale(size * (1.6 + 2.2 * g.rand())), .drag = 0.8, .lift = -18, .life = if (lean) 1.5 + 0.5 * g.rand() else 1.5 + g.rand(), .from = size * 0.1, .to = size * (if (lean) 0.24 + 0.14 * g.rand() else 0.3 + 0.2 * g.rand()), .tint = .{ soil[0] * 0.6, soil[1] * 0.56, soil[2] * 0.52 }, .late = soil, .alpha = 0.9, .shade = 0.75, .cell = cloudCell(i), .turn = g.rand() * 6, .spin = g.rand() * 2 - 1 });
    }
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

    if (a.grounded and a.speed < 12) return fireball(g, at.add(.{ .y = 1 }), .{ .y = 7 }, 7);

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

    if (at.y > floorOf(at) - 0.5) burn(g, at, math.clamp01(a.wreck / 9));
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

            if (g.rand() < dt * 6) burn(g, p.center, 0.7 * math.clamp01(1 - p.down / piece_rest));

            if (p.down > piece_rest) p.active = false;

            continue;
        }

        p.vel.y -= fall_pull * dt;
        p.vel = p.vel.scale(@exp(-dt * 0.35));
        p.center = p.center.add(p.vel.scale(dt));

        const turn = p.spin * dt;

        p.basis = .{ .x = rolled(p.basis.x, p.axis, turn), .y = rolled(p.basis.y, p.axis, turn), .z = rolled(p.basis.z, p.axis, turn) };

        if (p.age < 6) fx.feed(piece_trail + i, .black, p.center, p.vel.scale(0.05), 0.55);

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
            fireball(g, f.pos.add(.{ .y = 2 }), .{ .y = 12 }, 11);
            g.explode(f.pos.add(.{ .y = 1 }), 9, 120, 14);

            continue;
        }

        c.prev = c.pos;
        c.pos = f.pos;
        fx.feed(fall_trail + i, .black, c.center(), f.vel.scale(0.05), 1);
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
