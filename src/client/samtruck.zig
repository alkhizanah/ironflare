const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const ui = @import("ui.zig");
const touch = @import("touch.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const mips = @import("mips.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const blasts = @import("boom.zig");
const wreckparts = @import("wreckparts.zig");
const aimcam = @import("aimcam.zig");
const balloon = @import("balloon.zig");
const crews = @import("crews.zig");
const missilecam = @import("missilecam.zig");
const haptics = @import("haptics.zig");
const launchfx = @import("launchfx.zig");
const game_mod = @import("game.zig");

const rules = shared.samtruck;
const guided = shared.guided;
const math = shared.math;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub const count = shared.maps.battle.most_berths;

const Part = enum { hull, turret, weapon, wheel, rear };
const part_count = std.enums.values(Part).len;

const Look = struct { lods: [3]?rl.Model = .{ null, null, null } };

const Mount = struct { turret: Vec3, weapon: Vec3 };
const mounts = [_]Mount{
    .{ .turret = vec(0, 1.637, -0.263), .weapon = vec(0, 0.538, 1.595) },
    .{ .turret = vec(-0.013, 2.222, 0.008), .weapon = vec(-0.220, 1.041, -0.913) },
    .{ .turret = vec(0, 1.192, 0.46), .weapon = vec(-0.046, 0.166, 1.297) },
    .{ .turret = vec(0, 1.567, 0.329), .weapon = vec(0.009, 0.234, 1.124) },
    .{ .turret = vec(0, 1.812, -0.809), .weapon = vec(0, 0.119, 0.217) },
    .{ .turret = vec(0, 2.412, 0.36), .weapon = vec(0, 0.223, 0) },
};
const tubes = [_]f32{ 1.12, -0.66, 0.75, -0.29 };
const barrel: f32 = 0.437;
const glow: f32 = 6;
const pods = [_]f32{ 0.58, -0.58, 0.46, -0.46 };

const lod_reach: [2]f32 = if (assets.mobile) .{ 9, 60 } else .{ 42, 130 };
const draw_reach: f32 = 700;
const size: f32 = 6.2;
const enter_reach: f32 = 2.6;
const boom: f32 = 13.5;
const near_boom: f32 = 1.2;
const lens_room: f32 = 2.2;
const look_gap: f32 = 0.1;

pub var trucks: [count]rules.Truck = @splat(.{});
pub var seat: ?usize = null;

const Floats = struct { swell: f32 = 0, was: f32 = 0, pace: f32 = 0 };

var floats: [count]Floats = @splat(.{});
var balloons: ?balloon.Rig = null;

fn inflate(dt: f32) void {
    for (&trucks, &floats) |t, *f| {
        if (!t.active) {
            f.* = .{};

            continue;
        }

        const soon = t.pos.add(t.forward().scale(t.speed * 0.18));
        const level = terrain.waterSurface(soon.x, soon.z);
        const depth = if (level) |y| (if (t.pos.y < y + 3) y - terrain.height(soon.x, soon.z) else 0) else 0;

        f.was = f.swell;
        shared.vehicle.amphibious.spring(&f.swell, &f.pace, shared.vehicle.amphibious.swellFor(depth), 11, dt);
    }
}
pub var place: u8 = 0;

var homes: [count]struct { pos: Vec3, yaw: f32 } = @splat(.{ .pos = .{}, .yaw = 0 });
var looks: [folders.len][part_count]Look = @splat(@splat(.{}));
var rock: [count][2]f32 = @splat(@splat(0));
var rock_rate: [count][2]f32 = @splat(@splat(0));
var loaded = false;
var cam_offset: Vec3 = .{};
var cam_focus: Vec3 = .{};
var cam_ready = false;
var boom_now: f32 = boom;
var boom_want: f32 = boom;
var sight_wait: f32 = 0;
var seen: ?guided.Target = null;
var nope: rules.Trouble = .none;
var nope_left: f32 = 0;

const folders = [_][]const u8{ "battle_tank", "strela", "t12", "abrams", "predator", "rover" };
const model_maps = [_]usize{
    rl.MATERIAL_MAP_ALBEDO,    rl.MATERIAL_MAP_NORMAL,    rl.MATERIAL_MAP_METALNESS,
    rl.MATERIAL_MAP_ROUGHNESS, rl.MATERIAL_MAP_OCCLUSION, rl.MATERIAL_MAP_EMISSION,
};

fn loadPart(kind: rules.Kind, part: Part, suffix: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "cars/{s}/{s}{s}.glb", .{ folders[@backingInt(kind)], @tagName(part), suffix }) catch return null);

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount == 0) return null;

    etc.apply(m, path);

    if (assets.mobile and suffix.len == 0 and ownsTextures(kind, part)) sidecars(m, path);

    if (ownsTextures(kind, part) and suffix.len == 0) {
        if (kind != .strela) {
            for (m.materials[1..@intCast(m.materialCount)]) |material| tankFinish(material);
        } else {
            const maps = m.materials[@intCast(m.meshMaterial[0])].maps;
            maps[rl.MATERIAL_MAP_ROUGHNESS].texture = strelaSheet("finish");
            maps[rl.MATERIAL_MAP_NORMAL].texture = strelaSheet("relief");
            maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.54;
            maps[rl.MATERIAL_MAP_METALNESS].value = 0.04;
        }
    }

    mesh.dropCpu(m);

    return m;
}

fn sidecar(path: []const u8, material: usize, tag: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;
    const file = std.fmt.bufPrintSentinel(&buf, "{s}.m{d}{s}.etc", .{ path[0 .. path.len - 4], material, tag }, 0) catch return null;

    return etc.load(file);
}

fn sidecars(m: rl.Model, path: []const u8) void {
    for (1..@intCast(m.materialCount)) |j| {
        const maps = m.materials[j].maps;

        if (sidecar(path, j, "r")) |orm| {
            const old = maps[rl.MATERIAL_MAP_OCCLUSION].texture;

            if (mips.pictured(old.id)) rl.UnloadTexture(old);

            maps[rl.MATERIAL_MAP_OCCLUSION].texture = orm;
        }

        if (sidecar(path, j, "e")) |light| {
            const old = maps[rl.MATERIAL_MAP_EMISSION].texture;

            if (mips.pictured(old.id)) rl.UnloadTexture(old);

            maps[rl.MATERIAL_MAP_EMISSION].texture = light;
            maps[rl.MATERIAL_MAP_EMISSION].color = rl.WHITE;
        }
    }
}

fn strelaSheet(comptime name: []const u8) rl.Texture2D {
    var buf: [512]u8 = undefined;
    const t = mips.load(assets.file(&buf, "cars/strela/" ++ name ++ ".png").ptr);
    mips.surface(t);
    return t;
}

// Both tank atlases use the same RGB image for occlusion and metallic-roughness.
// Raylib keeps that image intact in the AO slot, alongside two split copies.
fn tankFinish(material: rl.Material) void {
    const maps = material.maps;
    const orm = &maps[rl.MATERIAL_MAP_OCCLUSION].texture;
    // Scalar fallback for distant, burnt and incomplete models.
    maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.39;
    maps[rl.MATERIAL_MAP_METALNESS].value = 0.04;
    maps[rl.MATERIAL_MAP_EMISSION].value = glow;
    if (!mips.pictured(orm.id) or orm.format == rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) return;
    @import("pbrmat.zig").filtered(orm);
    const rough = maps[rl.MATERIAL_MAP_ROUGHNESS].texture;
    const metal = maps[rl.MATERIAL_MAP_METALNESS].texture;
    if (mips.pictured(rough.id) and rough.id != orm.id) rl.UnloadTexture(rough);
    if (mips.pictured(metal.id) and metal.id != orm.id and metal.id != rough.id) rl.UnloadTexture(metal);
    maps[rl.MATERIAL_MAP_ROUGHNESS].texture = orm.*;
    maps[rl.MATERIAL_MAP_METALNESS].texture = std.mem.zeroes(rl.Texture2D);
    orm.* = std.mem.zeroes(rl.Texture2D);
}

fn ownsTextures(kind: rules.Kind, part: Part) bool {
    return part == .hull or (part == .turret and (kind == .battle_tank or kind == .t12));
}

fn wear(m: rl.Model, from: rl.Model) void {
    const paired = m.materialCount == from.materialCount;

    for (1..@intCast(m.materialCount)) |i| {
        const skin = from.materials[if (paired) i else @intCast(from.meshMaterial[0])];

        for (model_maps) |slot| m.materials[i].maps[slot] = skin.maps[slot];
    }
}

pub fn load() void {
    if (loaded) return;

    loaded = true;

    for (std.enums.values(rules.Kind), &looks) |kind, *parts| {
        for (std.enums.values(Part), parts) |part, *look| {
            const base = loadPart(kind, part, "") orelse continue;
            const source = if (ownsTextures(kind, part))
                base
            else if (ownsTextures(kind, .turret))
                parts[@backingInt(Part.turret)].lods[1] orelse base
            else
                parts[@backingInt(Part.hull)].lods[1] orelse base;

            if (!ownsTextures(kind, part)) wear(base, source);
            look.lods[1] = base;

            if (!assets.mobile) if (loadPart(kind, part, ".pc")) |model| {
                wear(model, source);
                look.lods[0] = model;
            };

            if (loadPart(kind, part, ".lod2")) |model| {
                wear(model, source);
                look.lods[2] = model;
            }
        }
    }
}

pub fn unload() void {
    if (balloons) |rig| rig.unload();

    balloons = null;
    var freed: [64]c_uint = undefined;
    var n: usize = 0;

    for (std.enums.values(rules.Kind), &looks) |kind, *parts| {
        for (std.enums.values(Part), parts) |part, *look| {
            for (&look.lods, 0..) |*slot, k| {
                const m = slot.* orelse continue;

                if (k == 1 and ownsTextures(kind, part)) {
                    for (1..@intCast(m.materialCount)) |j| {
                        for (model_maps) |map| {
                            const t = m.materials[j].maps[map].texture;
                            if (t.id == 0 or t.id == rlgl.rlGetTextureIdDefault() or std.mem.indexOfScalar(c_uint, freed[0..n], t.id) != null) continue;

                            rl.UnloadTexture(t);
                            freed[n] = t.id;
                            n += 1;
                        }
                    }
                }

                rl.UnloadModel(m);
                slot.* = null;
            }
        }
    }

    loaded = false;
    trucks = @splat(.{});
    seat = null;
}

pub var bare = false;

pub fn ready(kind: rules.Kind) bool {
    return bare or looks[@backingInt(kind)][@backingInt(Part.hull)].lods[1] != null;
}

pub fn put(index: usize, pos: Vec3, yaw: f32) void {
    trucks[index] = rules.spawnKind(rules.kindOf(index), pos, yaw);
    rules.settle(&trucks[index], world.pieces);
    homes[index] = .{ .pos = pos, .yaw = yaw };
    tosses[index] = .{};
}

const Toss = struct { on: bool = false, pos: Vec3 = .{}, prev: Vec3 = .{}, vel: Vec3 = .{}, basis: Basis = undefined, axis: Vec3 = .{ .x = 1 }, spin: f32 = 0, rest: f32 = 0 };

var tosses: [count]Toss = @splat(.{});
var next_barrel: [count]u1 = @splat(0);

fn pop(g: *Game, i: usize) void {
    const t = trucks[i];
    const b = basisOf(t, 1);
    const turn = g.rand() * std.math.tau;
    const out = vec(@cos(turn), 0, @sin(turn));

    tosses[i] = .{ .on = true, .pos = arms.placed(t.pos, b, mounts[@backingInt(t.kind)].turret), .vel = out.scale(3 + 2 * g.rand()).add(.{ .y = 12 + 4 * g.rand() }), .basis = arms.turned(b, t.turret), .axis = vec(out.z, 0.25, -out.x).normalize(), .spin = 1.7 + 1.3 * g.rand() };
    tosses[i].prev = tosses[i].pos;

    for ([_]f32{ 0.9, 2.2, 3.8, 6 }) |wait| blasts.after(t.center().add(vec((g.rand() - 0.5) * 2, 0.8, (g.rand() - 0.5) * 3)), 1.4 + 1.8 * g.rand(), wait + g.rand());
}

fn tumble(g: *Game, i: usize, dt: f32) void {
    const t = trucks[i];
    const o = &tosses[i];
    const age = rules.wreck_time - t.wreck;

    if (age < 1.7 and g.rand() < dt * (if (assets.mobile) @as(f32, 22) else 55)) {
        const b = basisOf(t, 1);

        blasts.gush(arms.placed(t.pos, b, mounts[@backingInt(t.kind)].turret), b.y, 1.15 - 0.5 * age / 1.7);
    }

    if (!o.on) return;

    o.prev = o.pos;

    const n = shared.terrain.normal(o.pos.x, o.pos.z);
    const soil = arms.floorOf(o.pos);

    if (o.rest > 0) {
        o.rest += dt;

        const up = o.basis.y.scale(if (o.basis.y.dot(n) < 0) -1 else 1);
        const turn = up.cross(n);
        const off = turn.length();

        if (off > 0.12) o.basis = wreckparts.spun(o.basis, turn.scale(1 / off), dt * @min(3, o.rest * 6));

        o.pos.y = math.approach(o.pos.y, soil + (if (o.basis.y.dot(n) < 0) @as(f32, 0.85) else 0.05), dt * 2);

        return;
    }

    o.vel.y -= 13 * dt;
    o.pos = o.pos.add(o.vel.scale(dt));
    o.basis = wreckparts.spun(o.basis, o.axis, o.spin * dt);

    if (age < 2.6 and g.rand() < dt * (if (assets.mobile) @as(f32, 10) else 26)) blasts.lick(o.pos, o.vel, 0.7);

    if (o.pos.y > soil + 0.55 or o.vel.y > 0) return;

    blasts.scuff(vec(o.pos.x, soil, o.pos.z), 1.5);
    g.blastShake(o.pos, 1.5);
    o.pos.y = soil + 0.55;

    if (o.vel.y > -4) {
        o.rest = 0.01;

        return;
    }

    o.vel = vec(o.vel.x * 0.5, -o.vel.y * 0.22, o.vel.z * 0.5);
    o.spin *= 0.35;
}

pub fn reset(i: usize) void {
    put(i, homes[i].pos, homes[i].yaw);
}

pub fn park(g: *Game) void {
    _ = g;

    trucks = @splat(.{});
    rock = @splat(@splat(0));
    rock_rate = @splat(@splat(0));
    seat = null;
    place = 0;
}

pub fn cannonSelected() bool {
    return if (seat) |i| trucks[i].kind.cannon() else false;
}

pub fn engine() f32 {
    const i = seat orelse return 0;

    return math.clamp01(@abs(trucks[i].speed) / 16);
}

fn basisOf(t: rules.Truck, alpha: f32) Basis {
    const yaw = t.prev_yaw + rules.wrap(t.yaw - t.prev_yaw) * alpha;
    var b = arms.tipped(Basis.yawed(yaw), t.pitch + t.nod);
    const c = @cos(t.roll);
    const s = @sin(t.roll);

    b = .{ .x = b.x.scale(c).add(b.y.scale(s)), .y = b.y.scale(c).sub(b.x.scale(s)), .z = b.z };

    return b;
}

fn rocked(b: Basis, lean: [2]f32) Basis {
    const up = arms.tipped(b, lean[0]);
    const c = @cos(lean[1]);
    const s = @sin(lean[1]);

    return .{ .x = up.x.scale(c).add(up.y.scale(s)), .y = up.y.scale(c).sub(up.x.scale(s)), .z = up.z };
}

fn boxOf(t: rules.Truck) arms.Box {
    const dims = t.kind.dimensions();
    return .{ .pos = t.pos, .basis = basisOf(t, 1), .half = dims.scale(0.5), .lift = dims.y * 0.5 };
}

pub fn nearest(g: *const Game) ?usize {
    const at = g.player.pos;

    for (trucks, 0..) |t, i| {
        if (!t.alive() or crews.pilotOf(.truck, i) != null or @import("battleonline.zig").pilotOf(arms.truckTarget(i)) != null) continue;

        const box = boxOf(t);
        const q = arms.within(box, at.add(.{ .y = 0.9 }));

        if (@abs(q.x) < box.half.x + enter_reach and @abs(q.z) < box.half.z + enter_reach and @abs(q.y) < 3) return i;
    }

    return null;
}

pub fn enter(g: *Game, i: usize) void {
    seat = i;
    place = 0;
    cam_ready = false;
    boom_now = boom;
    seen = null;
    g.yaw = trucks[i].yaw;
    g.pitch = 0.02;
}

pub fn exit(g: *Game) void {
    const i = seat orelse return;
    const t = trucks[i];
    const b = basisOf(t, 1);
    const dims = t.kind.dimensions();
    const out = dims.x * 0.5 + 0.8;
    const spots = [_]Vec3{ b.x.scale(out).add(b.z.scale(2)), b.x.scale(-out).add(b.z.scale(2)), b.x.scale(out).sub(b.z.scale(2)), b.x.scale(-out).sub(b.z.scale(2)), b.z.scale(-dims.z * 0.5 - 1) };
    var spot = t.pos.add(.{ .y = 3.8 });

    for (spots) |s| {
        var p = t.pos.add(s);

        p.y = @max(p.y, terrain.height(p.x, p.z)) + 0.15;

        if (terrain.waterSurface(p.x, p.z) != null or movement.solidAt(world.pieces, p)) continue;

        spot = p;

        break;
    }

    seat = null;
    place = 0;
    trucks[i].lock = .{};
    g.player = movement.Player.spawn(spot);
    g.prev_pos = spot;
}

pub fn tick(g: *Game, c: Controls) void {
    const dt = movement.dt;

    defer inflate(dt);

    for (&trucks, 0..) |*t, i| {
        if (!t.alive() or @import("battleonline.zig").pilotOf(arms.truckTarget(i)) != null) continue;

        const mine = seat == i;
        const drives = mine and place == 0;
        const gas = c.forward + c.gas - c.brake_pedal;
        const before = t.pos;

        if (!mine and crews.haul(i) == null and t.speed == 0 and t.fall == 0 and @abs(t.steer) < 0.001) {
            t.prev = t.pos;
            t.prev_yaw = t.yaw;
            t.parked += dt;
        } else {
            rules.drive(t, if (crews.haul(i)) |h| h else .{ .throttle = if (drives) gas else 0, .steer = if (drives) c.right else 0, .brake = (drives and c.jump) or !mine }, world.pieces, dt);
        }

        for (trucks, 0..) |o, k| {
            if (k == i or !o.active or o.pos.distance(t.pos) > rules.length) continue;

            if (o.pos.distance(t.pos) < o.pos.distance(before) and meets(t.*, o)) {
                t.pos = before;
                t.yaw = t.prev_yaw;
                t.speed = 0;
            }
        }

        if (mine and t.kind.cannon()) {
            const target = rules.trackCannon(t, g.yaw, g.pitch, dt);
            if (@import("battlescope.zig").active()) g.pitch = target.pitch;
        } else if (mine) {
            rules.aim(t, g.yaw, g.pitch, dt);
        } else if (crews.pilotOf(.truck, i) == null) rules.idle(t, dt);
    }

    if (seat) |i| {
        g.player.pos = trucks[i].pos.add(.{ .y = 1.2 });
        g.player.vel = trucks[i].forward().scale(trucks[i].speed);
        g.player.grounded = true;
    }
}

fn meets(a: rules.Truck, b: rules.Truck) bool {
    const first = a.kind.dimensions();
    const second = b.kind.dimensions();
    const r = (first.x + second.x) * 0.5;

    for ([_]f32{ -0.34, 0, 0.34 }) |x| {
        for ([_]f32{ -0.34, 0, 0.34 }) |y| {
            if (a.pos.add(a.forward().scale(x * first.z)).distance(b.pos.add(b.forward().scale(y * second.z))) < r) return true;
        }
    }

    return false;
}

fn muzzleOf(t: rules.Truck, tube: usize, rear: bool) struct { at: Vec3, dir: Vec3 } {
    const chassis = basisOf(t, 1);
    const ring = arms.turned(chassis, t.turret);
    const weapon = arms.tipped(ring, t.lift);
    const mount = mounts[@backingInt(t.kind)];
    const base = arms.placed(arms.placed(t.pos, chassis, mount.turret), ring, mount.weapon);
    const nozzle = switch (t.kind) {
        .abrams => vec(-0.02, 0, 4.15),
        .predator => vec(if (tube == 0) 0.17 else -0.17, 0, 2.07),
        .rover => vec(pods[tube], 0.24, if (rear) -0.8 else 1.5),
        .battle_tank => vec(0, 0, 4.19),
        .strela => vec(tubes[tube], -0.075, if (rear) -1.02 else 1.12),
        .t12 => vec(if (tube == 0) barrel else -barrel, -0.023, 3.63),
    };

    return .{ .at = arms.placed(base, weapon, nozzle), .dir = weapon.z };
}

pub fn volleyOrigin(i: usize) Vec3 {
    const t = trucks[i];
    const muzzle = muzzleOf(t, 0, false);
    const center = muzzle.at.add(muzzleOf(t, 1, false).at).scale(0.5);
    return center.add(muzzle.dir.scale(0.6));
}

pub fn releaseSalvo(i: usize, k: usize, n: usize) void {
    if (i >= trucks.len or !trucks[i].alive() or trucks[i].kind.cannon()) return;
    // Match the inner pair, then the outer pair, to the four tubes.
    const tube = ([_]usize{ 3, 2, 1, 0 })[n];
    const front = muzzleOf(trucks[i], tube, false);
    const rear = muzzleOf(trucks[i], tube, true);
    const shot = &arms.shots[k];
    shot.kind = .strela;
    shot.met = true;
    shot.rail = front.dir;
    shot.root = rear.at;
    shot.root_vel = velocity(i);
    launchfx.fire(.strela, front.at, rear.at, front.dir, shot.root_vel, 1, seat == i);
}

pub fn update(g: *Game, dt: f32, c: Controls) bool {
    var used = false;

    nope_left = @max(0, nope_left - dt);

    for (&rock, &rock_rate) |*lean, *rate| {
        for (lean, rate) |*x, *v| {
            v.* += (-52 * x.* - 5.2 * v.*) * dt;
            x.* += v.* * dt;
        }
    }

    for (&trucks, 0..) |*t, i| {
        if (!t.active) continue;

        if (t.hp > 0) {
            const gap = t.gap;
            rules.clock(t, dt);

            if (seat == i and t.kind.cannon()) {
                const audio = @import("audio.zig");
                const open = rules.cannon_gap * 0.5;

                if (gap > open and t.gap <= open) audio.cue(.bolt_open, null, 0.65, 0.68);
                if (gap > 0 and t.gap <= 0) audio.cue(.bolt_close, null, 0.8, 0.64);
            }

            if (seat != i and crews.pilotOf(.truck, i) == null) t.lock = .{};

            continue;
        }

        t.wreck -= dt;
        tumble(g, i, dt);

        if (g.rand() < dt * 9) arms.burn(t.pos.add(vec((g.rand() - 0.5) * 1.6, 1.9 + g.rand() * 0.6, 0)).add(t.forward().scale((g.rand() - 0.6) * 4)), math.clamp01(t.wreck / rules.wreck_time * 1.5 - 0.2));

        if (t.wreck <= 0) put(i, homes[i].pos, homes[i].yaw);
    }

    if (c.enter and g.dead <= 0 and !air.flying()) {
        if (seat != null) {
            exit(g);
            used = true;
        } else if (nearest(g)) |i| {
            enter(g, i);
            used = true;
        }
    }

    const i = seat orelse return used;
    const t = &trucks[i];

    if (c.seat) |want| {
        place = if (want < 2) want else 1 - place;
    }

    if (!t.kind.cannon() and @import("battle.zig").active()) {
        t.lock = .{};
        if (c.fire_pressed and !@import("battleaa.zig").tracking()) {
            nope = .locking;
            nope_left = 1.4;
        }
        return used;
    }

    if (!t.kind.cannon()) {
        sight(g, t, dt);
        guided.lockStep(&t.lock, seen, rules.lock_need, dt);
    }

    if (t.kind.cannon()) {
        if ((c.fire_down or c.fire_pressed) and !@import("battle.zig").holding()) shoot(g, i, game_mod.you);
    } else if (c.fire_pressed) {
        const why = rules.trouble(t.*, place == 1);

        if (why == .none) shoot(g, i, game_mod.you) else {
            nope = why;
            nope_left = 1.4;
        }
    }

    return used;
}

fn sight(g: *const Game, t: *const rules.Truck, dt: f32) void {
    sight_wait -= dt;

    if (sight_wait > 0) return;

    sight_wait = look_gap;
    seen = null;

    const from = t.pos.add(.{ .y = 3.4 });
    const look = math.lookDir(g.yaw, g.pitch);
    var least: f32 = 1e9;
    var at: Vec3 = .{};

    for (air.crafts, 0..) |a, k| {
        if (!a.alive() or a.grounded) continue;

        const off = rules.sees(from, look, a.center()) orelse continue;

        if (off >= least) continue;

        least = off;
        at = a.center();
        seen = .{ .jet = @intCast(k) };
    }

    if (seen == null) return;

    const to = at.sub(from);
    const len = to.length();

    if (arms.hits(from, to.scale(1 / len), len - 6) != null) seen = null;
}

pub fn launchFor(g: *Game, i: usize, owner: u8) void {
    shoot(g, i, owner);
}

fn shoot(g: *Game, i: usize, owner: u8) void {
    const t = &trucks[i];

    if (t.kind.cannon()) {
        if (!rules.fireCannon(t)) return;

        const muzzle = muzzleOf(t.*, next_barrel[i], false);
        const by = arms.by;

        next_barrel[i] ^= 1;
        arms.by = owner;
        defer arms.by = by;
        @import("jetarms.zig").roundPowered(g, muzzle.at, muzzle.dir, 680, null, 5);
        launchfx.gun(muzzle.at.add(muzzle.dir.scale(0.2)), muzzle.dir);
        rock_rate[i][0] += 0.42 * @cos(t.turret);
        rock_rate[i][1] -= 0.42 * @sin(t.turret);
        @import("audio.zig").cue(.gun_boomer, muzzle.at, 0.86, 0.78);

        if (owner == game_mod.you) {
            arms.kick(0.55);
            haptics.play(.rocket, 0.7);
            g.shots +%= 1;
        }

        return;
    }

    if (@import("battle.zig").active() and (t.lock.target == .jet or t.lock.target == .ship)) {
        if (!@import("carguns.zig").roomFor(shared.carguns.ground_count)) return;
        const at = arms.targetPos(g, t.lock.target) orelse return;
        const from = volleyOrigin(i);
        const dir = at.sub(from).normalize();
        _ = rules.fire(t, from, dir, owner, place == 1 or owner != game_mod.you) orelse return;
        @import("battleaa.zig").launchGround(g, arms.truckTarget(i), owner, t.lock.target, from, dir, rules.damage);
        t.recoil = 1;
        return;
    }
    const tube = @min(tubes.len - 1, rules.max_rounds - t.rounds);
    const front = muzzleOf(t.*, tube, false);
    const back = muzzleOf(t.*, tube, true);
    const m = rules.fire(t, front.at, front.dir, owner, place == 1 or owner != game_mod.you) orelse return;

    const shot = arms.launchAs(m, rules.damage, arms.truckTarget(i)) orelse {
        t.rounds += 1;
        t.gap = 0;
        return;
    };

    if (owner == game_mod.you) {
        arms.kick(1);
        missilecam.start(g, shot, .fire);
        haptics.play(.rocket, 1);
        g.shots +%= 1;
    }

    arms.loose(shot, .strela, front.at, back.at, front.dir, .{}, false);
    t.recoil = 1;

    const swing = @sin(t.turret);

    rock_rate[i][0] += 0.34 * @cos(t.turret);
    rock_rate[i][1] -= 0.3 * swing;
}

pub fn middle(i: usize) ?Vec3 {
    return if (i < count and trucks[i].alive()) trucks[i].center() else null;
}

pub fn velocity(i: usize) Vec3 {
    return if (i < count) trucks[i].pos.sub(trucks[i].prev).scale(1 / movement.dt) else .{};
}

pub fn damage(g: *Game, i: usize, amount: f32, from: Vec3) void {
    const t = &trucks[i];

    if (!t.alive()) return;
    if (@import("battleonline.zig").strike(arms.truckTarget(i), amount)) return;
    if (amount < 1e5 and @import("battle.zig").warded(arms.truckTarget(i))) return;

    t.hp -= amount;
    crews.hit(.truck, i);

    if (seat == i) {
        const to = from.sub(t.pos);

        haptics.playFrom(.hurt, 0.3 + amount / 90, haptics.bearing(to.x, to.z, g.yaw) * 0.8);
    }

    if (t.hp > 0) return;

    t.hp = 0;
    t.wreck = rules.wreck_time;
    t.speed = 0;

    if (seat == i) {
        @import("downcam.zig").mark(g, arms.truckTarget(i));
        haptics.play(.wreck, 1);
        exit(g);
        @import("battle.zig").wrecked(g, from);
    } else crews.downed(g, .truck, i);

    g.explode(t.center(), 7, 110, 14);
    arms.shrink(g, t.center());
    arms.groundBlast(g, t.center().add(.{ .y = 1 }), 6);
    pop(g, i);
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    for (trucks, 0..) |t, i| {
        if (!t.alive()) continue;

        const box = boxOf(t);
        const q = arms.within(box, at);
        const gap = vec(@max(0, @abs(q.x) - box.half.x), @max(0, @abs(q.y) - box.half.y), @max(0, @abs(q.z) - box.half.z)).length();

        if (gap < radius) damage(g, i, amount * 1.3 * (1 - gap / radius), at);
    }
}

pub fn ray(origin: Vec3, dir: Vec3, limit: f32) ?arms.Hit {
    var best: ?arms.Hit = null;
    var reach = limit;

    for (trucks, 0..) |t, i| {
        if (!t.active or seat == i) continue;

        var h = arms.boxRay(boxOf(t), origin, dir, reach) orelse continue;

        h.index = i;
        reach = h.t;
        best = h;
    }

    return best;
}

pub fn solid(g: *Game) void {
    for (trucks, 0..) |t, i| {
        if (!t.active) continue;

        const b = boxOf(t);

        if (seat == null and g.dead <= 0 and !air.flying() and g.player.pos.distance(t.pos) < 9) _ = arms.shove(&g.player, b);

        for (&g.bots.items, 0..) |*bot, k| {
            if (!bot.alive() or bot.riding or bot.body.pos.distance(t.pos) > 9) continue;

            if (arms.shove(&bot.body, b) and seat == i and @abs(t.speed) > 5) g.damageBot(k, @abs(t.speed) * 14, bot.body.pos, false);
        }

        for (&g.vehicles) |*v| {
            if (!v.alive() or v.remote or v.pos.distance(t.pos) > 10) continue;

            const s = v.spec();

            for ([_]f32{ 0, s.length * 0.33, -s.length * 0.33 }) |o| {
                const push = arms.pushOut(b, v.pos.add(v.forward().scale(o)).add(.{ .y = 0.3 }), s.width * 0.45, 1) orelse continue;
                const len = push.length();

                v.pos = v.pos.add(push);

                if (len < 1e-4) continue;

                const n = push.scale(1 / len);
                const vel = v.forward().scale(v.speed).add(v.right().scale(v.side));
                const into = vel.sub(t.forward().scale(t.speed)).dot(n);

                if (into >= 0) continue;

                const kept = vel.sub(n.scale(into));

                v.speed = kept.dot(v.forward());
                v.side = kept.dot(v.right());
            }
        }
    }
}

pub fn view(g: *const Game) ?View {
    const i = seat orelse return null;
    const t = trucks[i];
    const alpha = g.accumulator / movement.dt;
    const pos = t.prev.lerp(t.pos, alpha);
    const pitch = std.math.clamp(g.pitch, -0.55, 1.25);
    const dir = math.lookDir(g.yaw, aimcam.tilt(pitch));
    const target = pos.add(.{ .y = 4.3 + 1.1 * math.clamp01(pitch) });
    const back = math.lookDir(g.yaw, std.math.clamp(pitch * 0.45 - 0.14, -0.6, 0.06)).neg();
    var reach = boom;

    const wide = back.cross(math.up).normalize().scale(lens_room);

    for ([_]Vec3{ .{}, wide, wide.neg(), .{ .y = lens_room * 0.6 }, .{ .y = -lens_room * 0.6 } }) |o| {
        const way = back.scale(boom).add(o);
        const len = way.length();

        if (movement.raycast(world.pieces, target, way.scale(1 / len), len)) |h| reach = @min(reach, @max(near_boom, h.t - 0.5));
    }

    boom_want = reach;
    reach = @min(reach, boom_now);

    var eye = target.add(back.scale(reach));

    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 0.9);
    cam_focus = target;

    const right = dir.cross(math.up).normalize();

    return .{ .eye = eye, .forward = dir, .right = right, .up = right.cross(dir), .muzzle = muzzleOf(t, 0, false).at, .shoulder_fov = aimcam.widen(pitch) };
}

pub fn smooth(raw: View, dt: f32) View {
    const offset = raw.eye.sub(cam_focus);

    boom_now = if (boom_want < boom_now) boom_want else boom_now + (boom_want - boom_now) * (1 - @exp(-dt * 3));

    if (!cam_ready) {
        cam_offset = offset;
        cam_ready = true;
    }

    const long = offset.length();
    const eased = cam_offset.lerp(offset, 1 - @exp(-dt * 16));

    cam_offset = if (eased.length() > 0.05 and long > 0.05) eased.normalize().scale(@min(long, eased.length())) else offset;

    var out = raw;

    out.eye = cam_focus.add(cam_offset);
    out.eye.y = @max(out.eye.y, terrain.height(out.eye.x, out.eye.z) + 0.8);

    return out;
}

fn drawPart(r: *gfx.Renderer, parts: *const [part_count]Look, p: Part, lod: usize, at: Vec3, b: Basis, burnt: bool, authored: bool) void {
    const l = &parts[@backingInt(p)];
    const m = l.lods[lod] orelse l.lods[1] orelse return;
    const transform = mesh.transform(at, b, 1);

    if (authored) return r.drawAuthoredModel(m, transform);
    if (!burnt) return r.drawModelLit(m, transform);

    var kept: [6]rl.Color = undefined;
    const n = @min(kept.len, @as(usize, @intCast(m.materialCount)));

    for (0..n) |i| {
        kept[i] = m.materials[i].maps[0].color;
        m.materials[i].maps[0].color = soot;
    }

    r.drawModelLit(m, transform);

    for (0..n) |i| m.materials[i].maps[0].color = kept[i];
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, alpha: f32) void {
    const shadow = r.phase == .shadow;

    for (trucks, 0..) |t, which| {
        if (!t.active) continue;

        const pos = t.prev.lerp(t.pos, alpha);
        const d = pos.distance(eye);

        if (d > draw_reach or (shadow and (d > 60 or !gfx.inDynamic(pos, size)))) continue;

        if (!shadow and !gfx.sphereVisible(pos.add(.{ .y = 2 }), size)) continue;

        const lod: usize = if (shadow) 2 else if (d < lod_reach[0] or @import("killcam.zig").starring(pos)) 0 else if (d < lod_reach[1]) 1 else 2;
        const b = rocked(basisOf(t, alpha), rock[which]);
        const burnt = !t.alive();
        const toss = &tosses[which];
        const loose = burnt and toss.on;
        const ring = if (loose) toss.basis else arms.turned(b, t.turret);
        const weapon = arms.tipped(ring, t.lift);
        const mount = mounts[@backingInt(t.kind)];
        const turret = if (loose) toss.prev.lerp(toss.pos, alpha) else arms.placed(pos, b, mount.turret);
        const kick = weapon.z.scale(t.recoil * t.recoil * @as(f32, switch (t.kind) {
            .predator => 0.16,
            .strela, .rover => 0.1,
            else => 0.44,
        }));
        const parts = &looks[@backingInt(t.kind)];
        const authored = r.phase == .main and !burnt and lod < 2;
        const enable_maps = authored and !r.gun_mr;
        if (enable_maps) r.gunMaps(true);
        defer if (enable_maps) r.gunMaps(false);

        r.armour = authored;
        defer r.armour = false;

        drawPart(r, parts, .hull, lod, pos, b, burnt, authored);
        drawPart(r, parts, .turret, lod, turret, ring, burnt, authored);
        drawPart(r, parts, .weapon, lod, arms.placed(turret, ring, mount.weapon).sub(kick), weapon, burnt, authored);

        if (!t.kind.wheeled() or (shadow and d > 24)) continue;

        const swell = std.math.lerp(floats[which].was, floats[which].swell, alpha);
        var fat: [4]rl.Matrix = undefined;
        var n_fat: usize = 0;

        defer if (n_fat > 0) {
            if (balloons == null) balloons = balloon.Rig.init();

            balloons.?.draw(r, fat[0..n_fat], !shadow and d < 38);
        };

        for (t.kind.contacts(), t.kind.radii(), 0..) |z, radius, a| {
            const wheel: Part = if (a == 1 and parts[@backingInt(Part.rear)].lods[1] != null) .rear else .wheel;
            const rolled = t.rolled * rules.wheel_radius / radius;
            const steer = if (a == 0) -t.steer else 0;

            for ([_]f32{ 1, -1 }) |side| {
                const facing = arms.turned(b, steer + (if (side < 0) @as(f32, std.math.pi) else 0));
                var at = arms.placed(pos, b, vec(side * t.kind.wheelSide(), radius, z));

                if (swell > 0) {
                    const low = balloon.droop((radius * (2 + shared.vehicle.amphibious.growth) - t.kind.sink() + 0.06) * swell, radius, at, b.y.y);

                    at = at.sub(b.y.scale(low));
                    fat[n_fat] = balloon.pose(.{ .centre = at, .basis = arms.tipped(facing, -rolled * side), .radius = radius, .half = if (t.kind == .rover) 0.4 else 0.19, .swell = swell, .droop = low, .outward = 1 });
                    n_fat += 1;

                    if (swell > balloon.covered) continue;
                }

                const hidden = eye.sub(at).dot(b.x) * side < 0;

                drawPart(r, parts, wheel, if (hidden) @min(lod + 1, 2) else lod, at, arms.tipped(facing, -rolled * side), burnt, authored and (!hidden or lod == 0));
            }
        }
    }
}

const soot = rl.Color{ .r = 62, .g = 56, .b = 52, .a = 255 };
const amber = ui.rgba(255, 196, 90, 255);

pub fn prompt(g: *const Game) bool {
    return seat == null and g.dead <= 0 and !air.flying() and nearest(g) != null;
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    var buf: [96]u8 = undefined;

    if (if (prompt(g)) nearest(g) else null) |near| {
        const key: [:0]const u8 = if (touch.shown) "" else @import("binds.zig").key(.foot_enter, @import("theme.zig").pad_live);
        const msg = std.fmt.bufPrintSentinel(&buf, "{s}{s}Drive {s}", .{ key, if (key.len > 0) "  " else "", trucks[near].kind.name() }, 0) catch return;
        const wide = ui.width(font, msg, 22 * u);

        ui.card((w - wide) / 2 - 14 * u, h * 0.62 - 9 * u, wide + 28 * u, 40 * u, 1);
        ui.text(font, msg, (w - wide) / 2, h * 0.62, 22 * u, ui.white);
    }

    const i = seat orelse return;
    const t = trucks[i];
    const pads = if (touch.shown) touch.layout(w, h) else null;
    const x = if (pads) |l| l.stick.x + l.base + 30 * u else 36 * u;
    const base = if (pads) |l| @min(l.stick.y + l.base, h - 46 * u) - 20 * u else h - 130 * u;
    const kmh = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(@abs(t.speed) * 3.6))}, 0) catch return;

    ui.card(x - 14 * u, base - 50 * u, 312 * u, 84 * u, 1);
    ui.text(font, kmh, x, base - 40 * u, 40 * u, ui.white);
    ui.text(font, "KM/H", x, base + 6 * u, 13 * u, ui.fade(ui.white, 0.6));
    ui.text(font, t.kind.name(), x + 84 * u, base - 38 * u, 18 * u, ui.fade(ui.white, 0.85));
    ui.bar(x + 84 * u, base - 12 * u, 200 * u, 7 * u, math.clamp01(t.hp / rules.max_hp), if (t.hp < rules.max_hp * 0.3) ui.red else amber);

    const mid = aimcam.place(cam, g.yaw, std.math.clamp(g.pitch, if (t.kind.cannon()) @as(f32, -1.25) else -0.55, 1.25));

    if (t.kind.cannon()) {
        const muzzle = muzzleOf(t, 0, false);
        const point = muzzle.at.add(muzzle.dir.scale(300));
        const at = rl.GetWorldToScreen(.{ .x = point.x, .y = point.y, .z = point.z }, cam);
        const ink = if (t.gap > 0) amber else ui.white;
        const fill = 1 - t.gap / rules.cannon_gap;

        rl.DrawCircleLinesV(mid, 19 * u, ui.fade(ui.white, 0.38));
        rl.DrawCircleLinesV(at, 8 * u, ink);
        ui.bar(mid.x - 26 * u, mid.y + 26 * u, 52 * u, 3 * u, math.clamp01(fill), ink);

        if (middle(i)) |center| if (arms.threatTo(arms.truckTarget(i), center)) |danger| @import("jetarms.zig").warn(font, cam, center, danger, w, h, u);
        return;
    }
    const line = ui.fade(ui.white, 0.85);

    rl.DrawCircleLinesV(mid, 30 * u, line);
    rl.DrawCircleV(mid, 2.2 * u, line);

    for (air.crafts, 0..) |a, k| {
        if (!a.alive() or a.grounded) continue;
        if (@import("battle.zig").active() and (@import("battleaa.zig").tracking() or !@import("battleaa.zig").hostile(@intCast(k)))) continue;

        const p = a.center();
        const to = p.sub(.{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z });
        const d = to.length();

        if (d > rules.lock_far or to.dot(math.lookDir(g.yaw, g.pitch)) < d * 0.3) continue;

        const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
        const held = guided.same(t.lock.target, .{ .jet = @intCast(k) });
        const share = if (held) math.clamp01(t.lock.held / rules.lock_need) else 0;
        const tint = if (held and t.lock.full) ui.red else if (held) amber else ui.fade(ui.white, 0.7);
        const r = (24 - 6 * share) * u;

        rl.DrawRectangleLinesEx(.{ .x = at.x - r, .y = at.y - r, .width = r * 2, .height = r * 2 }, @max(1, 1.6 * u), tint);

        if (held and !t.lock.full) ui.bar(at.x - r, at.y + r + 5 * u, r * 2, 4 * u, share, amber);

        const far = std.fmt.bufPrintSentinel(&buf, "{d} m", .{@as(u32, @intFromFloat(d))}, 0) catch continue;

        ui.text(font, far, at.x + 38 * u, at.y - 8 * u, 15 * u, tint);
    }

    if (middle(i)) |at| if (arms.threatTo(arms.truckTarget(i), at)) |danger| @import("jetarms.zig").warn(font, cam, at, danger, w, h, u);

    const why = if (nope_left > 0) nope else if (t.lock.full) rules.trouble(t, place == 1) else .none;
    const line_text: [:0]const u8 = switch (why) {
        .moving => "Stop to shoot",
        .empty => "Missiles reloading",
        .locking => "Keep a jet in the ring to lock on",
        .waiting => "",
        .none => if (t.lock.full) "Locked" else "",
    };

    if (line_text.len == 0) return;

    const s = 22 * u;

    ui.text(font, line_text, (w - ui.width(font, line_text, s)) / 2, h / 2 + 46 * u, s, if (why == .none) ui.red else amber);
}
