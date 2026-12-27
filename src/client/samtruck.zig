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
const air = @import("air.zig");
const arms = @import("arms.zig");
const aimcam = @import("aimcam.zig");
const crews = @import("crews.zig");
const missilecam = @import("missilecam.zig");
const haptics = @import("haptics.zig");
const fx = @import("guidedfx.zig");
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

const Part = enum { body, turret, pods, radar, wheel };
const part_count = std.enums.values(Part).len;

const Look = struct { lods: [3]?rl.Model = .{ null, null, null } };

const turret_at = vec(0, 2.3553, -0.1746);
const pods_at = vec(0, 0.54, -0.2682);
const radar_at = vec(0, 1.431, -1.6632);
const tubes = [_][2]f32{ .{ 1.575, 0.166 }, .{ -1.575, 0.166 }, .{ 1.341, 0.166 }, .{ -1.341, 0.166 } };
const tube_front: f32 = 1.72;
const tube_back: f32 = -1.3;

const shadow_detail: f32 = if (assets.mobile) 0 else 24;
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
pub var place: u8 = 0;

var homes: [count]struct { pos: Vec3, yaw: f32 } = @splat(.{ .pos = .{}, .yaw = 0 });
var looks: [part_count]Look = @splat(.{});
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

fn loadPart(name: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "cars/samtruck/{s}.glb", .{name}) catch return null);

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount == 0) return null;

    etc.apply(m, path);

    return m;
}

fn wear(m: rl.Model, from: rl.Model) void {
    const n = @min(m.materialCount, from.materialCount);

    for (1..@intCast(n)) |k| m.materials[k].maps[0].texture = from.materials[k].maps[0].texture;
}

pub fn load() void {
    if (loaded) return;

    loaded = true;

    for (std.enums.values(Part), 0..) |p, i| {
        var name: [32]u8 = undefined;

        for (0..3) |k| {
            const file = if (k == 0) std.fmt.bufPrint(&name, "{s}", .{@tagName(p)}) catch continue else std.fmt.bufPrint(&name, "{s}.lod{d}", .{ @tagName(p), k }) catch continue;
            const m = loadPart(file) orelse continue;
            const skin = if (p == .wheel) looks[i].lods[0] else looks[@backingInt(Part.body)].lods[0];

            if (skin) |s| if (k > 0 or p != .wheel) wear(m, s);

            mesh.smoothModel(m, 38);
            mesh.dropCpu(m);
            looks[i].lods[k] = m;
        }
    }
}

pub fn unload() void {
    for (&looks, 0..) |*l, i| {
        const owner = i == @backingInt(Part.body) or i == @backingInt(Part.wheel);

        for (&l.lods, 0..) |*slot, k| {
            const m = slot.* orelse continue;

            if (owner and k == 0) {
                for (1..@intCast(m.materialCount)) |j| {
                    const t = m.materials[j].maps[0].texture;

                    if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);
                }
            }

            rl.UnloadModel(m);
            slot.* = null;
        }
    }

    loaded = false;
    trucks = @splat(.{});
    seat = null;
}

pub var bare = false;

pub fn ready() bool {
    return bare or looks[@backingInt(Part.body)].lods[0] != null;
}

pub fn put(index: usize, pos: Vec3, yaw: f32) void {
    trucks[index] = rules.spawn(pos, yaw);
    rules.settle(&trucks[index], world.pieces);
    homes[index] = .{ .pos = pos, .yaw = yaw };
}

pub fn reset(i: usize) void {
    put(i, homes[i].pos, homes[i].yaw);
}

pub fn park(g: *Game) void {
    _ = g;

    trucks = @splat(.{});
    seat = null;
    place = 0;
}

pub fn engine() f32 {
    const i = seat orelse return 0;

    return math.clamp01(@abs(trucks[i].speed) / 16);
}

fn basisOf(t: rules.Truck, alpha: f32) Basis {
    const yaw = t.prev_yaw + rules.wrap(t.yaw - t.prev_yaw) * alpha;
    var b = arms.tipped(Basis.yawed(yaw), t.pitch);
    const c = @cos(t.roll);
    const s = @sin(t.roll);

    b = .{ .x = b.x.scale(c).add(b.y.scale(s)), .y = b.y.scale(c).sub(b.x.scale(s)), .z = b.z };

    return b;
}

fn boxOf(t: rules.Truck) arms.Box {
    return .{ .pos = t.pos, .basis = basisOf(t, 1), .half = vec(rules.width * 0.5, 1.35, rules.length * 0.5), .lift = 1.65 };
}

pub fn nearest(g: *const Game) ?usize {
    const at = g.player.pos;

    for (trucks, 0..) |t, i| {
        if (!t.alive() or crews.pilotOf(.truck, i) != null or @import("battleonline.zig").pilotOf(arms.truckTarget(i)) != null) continue;

        const q = arms.within(boxOf(t), at.add(.{ .y = 0.9 }));

        if (@abs(q.x) < rules.width * 0.5 + enter_reach and @abs(q.z) < rules.length * 0.5 + enter_reach and @abs(q.y) < 3) return i;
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
    const out = rules.width * 0.5 + 0.8;
    const spots = [_]Vec3{ b.x.scale(out).add(b.z.scale(2)), b.x.scale(-out).add(b.z.scale(2)), b.x.scale(out).sub(b.z.scale(2)), b.x.scale(-out).sub(b.z.scale(2)), b.z.scale(-rules.length * 0.5 - 1) };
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

        if (mine) rules.aim(t, g.yaw, g.pitch, dt) else if (crews.pilotOf(.truck, i) == null) rules.idle(t, dt);
    }

    if (seat) |i| {
        g.player.pos = trucks[i].pos.add(.{ .y = 1.2 });
        g.player.vel = trucks[i].forward().scale(trucks[i].speed);
        g.player.grounded = true;
    }
}

fn meets(a: rules.Truck, b: rules.Truck) bool {
    const r = rules.width * 0.5;

    for ([_]f32{ 2.7, 0, -2.7 }) |x| {
        for ([_]f32{ 2.7, 0, -2.7 }) |y| {
            if (a.pos.add(a.forward().scale(x)).distance(b.pos.add(b.forward().scale(y))) < r * 2) return true;
        }
    }

    return false;
}

fn muzzleOf(t: rules.Truck, tube: usize, z: f32) struct { at: Vec3, dir: Vec3 } {
    const chassis = basisOf(t, 1);
    const ring = arms.turned(chassis, t.turret);
    const pods = arms.tipped(ring, t.lift);
    const base = arms.placed(arms.placed(t.pos, chassis, turret_at), ring, pods_at);

    return .{ .at = arms.placed(base, pods, vec(tubes[tube][0], tubes[tube][1], z)), .dir = pods.z };
}

pub fn update(g: *Game, dt: f32, c: Controls) bool {
    var used = false;

    nope_left = @max(0, nope_left - dt);

    for (&trucks, 0..) |*t, i| {
        if (!t.active) continue;

        if (t.hp > 0) {
            rules.clock(t, dt);

            if (seat != i and crews.pilotOf(.truck, i) == null) t.lock = .{};

            continue;
        }

        t.wreck -= dt;

        if (g.rand() < dt * 9) arms.burn(g, t.pos.add(vec((g.rand() - 0.5) * 1.6, 1.9 + g.rand() * 0.6, 0)).add(t.forward().scale((g.rand() - 0.6) * 4)), math.clamp01(t.wreck / rules.wreck_time * 1.5 - 0.2));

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

    sight(g, t, dt);
    guided.lockStep(&t.lock, seen, rules.lock_need, dt);

    if (c.fire_pressed) {
        const why = rules.trouble(t.*, place == 1);

        if (why == .none) shoot(g, t, game_mod.you) else {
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
    shoot(g, &trucks[i], owner);
}

fn shoot(g: *Game, t: *rules.Truck, owner: u8) void {
    const tube = @min(tubes.len - 1, rules.max_rounds - t.rounds);
    const front = muzzleOf(t.*, tube, tube_front);
    const back = muzzleOf(t.*, tube, tube_back);
    const m = rules.fire(t, front.at, front.dir, owner, place == 1 or owner != game_mod.you) orelse return;

    const shot = arms.launchAs(m, rules.damage, .none) orelse return;

    if (owner == game_mod.you) {
        arms.kick(1);
        missilecam.start(g, shot, .fire);
        haptics.play(.rocket, 1);
        g.shots +%= 1;
    }

    fx.wash(back.at, front.dir.neg(), .{});
    fx.ignite(front.at, front.dir.neg(), .{}, 0.7);
}

pub fn middle(i: usize) ?Vec3 {
    return if (i < count and trucks[i].alive()) trucks[i].pos.add(.{ .y = 1.7 }) else null;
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

    arms.fireball(g, t.center().add(.{ .y = 1 }), .{ .y = 9 }, 6);
    g.explode(t.center(), 7, 110, 14);
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    for (trucks, 0..) |t, i| {
        if (!t.alive()) continue;

        const q = arms.within(boxOf(t), at);
        const gap = vec(@max(0, @abs(q.x) - rules.width * 0.5), @max(0, @abs(q.y) - 1.35), @max(0, @abs(q.z) - rules.length * 0.5)).length();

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

    return .{ .eye = eye, .forward = dir, .right = right, .up = right.cross(dir), .muzzle = muzzleOf(t, 0, tube_front).at, .shoulder_fov = aimcam.widen(pitch) };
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

fn drawPart(r: *gfx.Renderer, p: Part, lod: usize, at: Vec3, b: Basis, burnt: bool) void {
    const l = looks[@backingInt(p)];
    const m = l.lods[lod] orelse l.lods[0] orelse return;

    if (!burnt) return r.drawModelLit(m, mesh.transform(at, b, 1));

    var kept: [6]rl.Color = undefined;
    const n = @min(kept.len, @as(usize, @intCast(m.materialCount)));

    for (0..n) |i| {
        kept[i] = m.materials[i].maps[0].color;
        m.materials[i].maps[0].color = soot;
    }

    r.drawModelLit(m, mesh.transform(at, b, 1));

    for (0..n) |i| m.materials[i].maps[0].color = kept[i];
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, alpha: f32) void {
    const shadow = r.phase == .shadow;

    for (trucks) |t| {
        if (!t.active) continue;

        const pos = t.prev.lerp(t.pos, alpha);
        const d = pos.distance(eye);

        if (d > draw_reach or (shadow and (d > 60 or !gfx.inDynamic(pos, size)))) continue;

        if (!shadow and !gfx.sphereVisible(pos.add(.{ .y = 2 }), size)) continue;

        const lod: usize = if (shadow) 2 else if (d < lod_reach[0]) 0 else if (d < lod_reach[1]) 1 else 2;
        const b = basisOf(t, alpha);
        const burnt = !t.alive();
        const ring = arms.turned(b, t.turret);
        const pods = arms.tipped(ring, t.lift);
        const turret = arms.placed(pos, b, turret_at);

        drawPart(r, .body, lod, arms.placed(pos, b, vec(0, 0, 0)), b, burnt);
        drawPart(r, .turret, lod, turret, ring, burnt);
        drawPart(r, .pods, lod, arms.placed(turret, ring, pods_at), pods, burnt);

        if (shadow and d > shadow_detail) continue;

        drawPart(r, .radar, lod, arms.placed(turret, ring, radar_at), arms.turned(ring, t.radar), burnt);

        for (rules.axles, 0..) |z, a| {
            const steer = if (a == 0) -t.steer else 0;

            for ([_]f32{ 1, -1 }) |side| {
                const facing = arms.turned(b, steer + (if (side < 0) @as(f32, std.math.pi) else 0));
                const at = arms.placed(pos, b, vec(side * rules.wheel_side, rules.wheel_radius, z));
                const hidden = eye.sub(at).dot(b.x) * side < 0;

                drawPart(r, .wheel, if (hidden) @min(lod + 1, 2) else lod, at, arms.tipped(facing, -t.rolled * side), burnt);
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

    if (prompt(g)) {
        const keys: []const u8 = if (touch.shown) "" else if (@import("theme.zig").pad_live) "Y  " else "F  ";
        const msg = std.fmt.bufPrintSentinel(&buf, "{s}Drive {s}", .{ keys, rules.name }, 0) catch return;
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
    ui.text(font, rules.name, x + 84 * u, base - 38 * u, 18 * u, ui.fade(ui.white, 0.85));
    ui.bar(x + 84 * u, base - 12 * u, 200 * u, 7 * u, math.clamp01(t.hp / rules.max_hp), if (t.hp < rules.max_hp * 0.3) ui.red else amber);

    const mid = aimcam.place(cam, g.yaw, std.math.clamp(g.pitch, -0.55, 1.25));
    const line = ui.fade(ui.white, 0.85);

    rl.DrawCircleLinesV(mid, 30 * u, line);
    rl.DrawCircleV(mid, 2.2 * u, line);

    for (air.crafts, 0..) |a, k| {
        if (!a.alive() or a.grounded) continue;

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
