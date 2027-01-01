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
const boom = @import("boom.zig");
const wreckparts = @import("wreckparts.zig");
const jetarms = @import("jetarms.zig");
const missilecam = @import("missilecam.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const driving = @import("driving.zig");
const haptics = @import("haptics.zig");
const fx = @import("guidedfx.zig");
const worldfx = @import("fx.zig");
const foam = @import("shipfoam.zig");
const wash = @import("shipspray.zig");
const paint = @import("shippaint.zig");
const matlib = @import("matlib.zig");
const game_mod = @import("game.zig");

const rules = shared.ship;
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

const Part = enum { body, gun, barrel, radar };
const Look = struct { lods: [3]?rl.Model = .{ null, null, null } };
const kinds = rules.specs.len;
const parts = std.enums.values(Part).len;

const Shell = struct { active: bool = false, pos: Vec3 = .{}, vel: Vec3 = .{}, life: f32 = 0, by: u8 = 0, owner: u8 = game_mod.you };
const Flak = struct { active: bool = false, pos: Vec3 = .{}, vel: Vec3 = .{}, life: f32 = 0, by: u8 = 0, owner: u8 = game_mod.you };
const Mark = struct { who: guided.Target, at: Vec3, far: f32, time: f32 };
const Ripple = struct { at: Vec3 = .{}, way: Vec3 = .{}, born: f32 = -99, strength: f32 = 0, along: f32 = 0 };
const Wake = struct { points: [wake_count]Ripple = @splat(.{}), next: usize = 0, spray: f32 = 0, mist: f32 = 0, slam: f32 = 0, surge: f32 = 0, run: f32 = 0 };

const fires = [_]f32{ 0.03, -0.2 };
const finish = [kinds][2]f32{ .{ 0.55, 0 }, .{ 0.74, 0.55 } };
const fine = [kinds]usize{ 128, 240 };
const wet = [kinds]f32{ 0.32, 0.85 };
const plates = [kinds]f32{ 3.4, 1.25 };
const glass_line = [kinds]f32{ 1.5, 4.5 };
const shade_reach: f32 = 420;
const chop_side = 128;
const wake_count = 96;
const wake_life: f32 = 18;
const spray_reach: f32 = 700;
const follow_after: f32 = 1.1;
const foam_reach: f32 = 1500;
const shell_speed = rules.shell_speed;
const shell_pull = rules.shell_pull;
const shell_damage: f32 = 240;
const shell_blast: f32 = 13;
const mark_cone: f32 = 0.9;
const ram_least: f32 = 9;
const ram_hurt: f32 = 26;
const mark_on: f32 = 0.9988;
const flak_cone: f32 = 0.985;
const enter_reach: f32 = 5;
const small_hit: f32 = 45;
const armour: f32 = 0.45;
const shore_reach: f32 = 16;
const moor_most: f32 = 260;
const look_gap: f32 = 0.1;
const radar_turn: f32 = 1.1;
const amber = ui.rgba(255, 196, 90, 255);
const soot = rl.Color{ .r = 70, .g = 66, .b = 64, .a = 255 };

pub var ships: [count]rules.Ship = @splat(.{});
pub var seat: ?usize = null;

var homes: [count]struct { kind: rules.Kind, pos: Vec3, yaw: f32 } = @splat(.{ .kind = .patrol, .pos = .{}, .yaw = 0 });
var looks: [kinds][parts]Look = @splat(@splat(.{}));
var rooms: [kinds]paint.Room = @splat(.{});
var shades: [paint.shade_count]paint.Shade = @splat(.{});
var sun: Vec3 = .{ .y = 1 };
var chop: [chop_side * chop_side]f32 = @splat(0);
var sea_time: f32 = 0;
var eager: f32 = 0;
var loaded = false;
var shells: [40]Shell = @splat(.{});
var flaks: [48]Flak = @splat(.{});
var mark: ?Mark = null;
var wakes: [count]Wake = @splat(.{});
var clock: f32 = 0;
var was_aim = false;
var cam_offset: Vec3 = .{};
var cam_focus: Vec3 = .{};
var cam_ready = false;
var cam_yaw: f32 = 0;
var free_look: f32 = 0;
var sight_wait: f32 = 0;
var seen: ?guided.Target = null;
var note: [:0]const u8 = "";
var note_left: f32 = 0;

fn loadPart(dir: []const u8, name: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "cars/{s}/{s}.glb", .{ dir, name }) catch return null);

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount == 0) return null;

    etc.apply(m, path);

    return m;
}

pub fn load() void {
    if (loaded) return;

    loaded = true;
    foam.load();

    for (rules.specs, 0..) |s, i| {
        for (std.enums.values(Part), 0..) |p, j| {
            for (0..3) |k| {
                var name: [32]u8 = undefined;
                const file = if (k == 0) std.fmt.bufPrint(&name, "{s}", .{@tagName(p)}) catch continue else std.fmt.bufPrint(&name, "{s}.lod{d}", .{ @tagName(p), k }) catch continue;
                const m = loadPart(s.dir, file) orelse continue;

                if (j + k > 0) if (looks[i][0].lods[0]) |skin| {
                    for (1..@intCast(@min(m.materialCount, skin.materialCount))) |n| m.materials[n].maps[0].texture = skin.materials[n].maps[0].texture;
                };

                for (1..@intCast(m.materialCount)) |n| {
                    m.materials[n].maps[rl.MATERIAL_MAP_ROUGHNESS].value = finish[i][0];
                    m.materials[n].maps[rl.MATERIAL_MAP_METALNESS].value = finish[i][1];
                }

                mesh.smoothModel(m, 38);
                looks[i][j].lods[k] = m;
            }
        }

        var room: [part_most]paint.Piece = undefined;

        rooms[i] = paint.survey(pieces(rules.spawn(@fromBackingInt(@intCast(i)), .{}, 0), 1, &room), vec(-s.beam * 0.56, -0.4, -s.length * 0.505), vec(s.beam * 0.66, s.top_side, s.length * 0.505), fine[i]);

        for (looks[i][0].lods, 0..) |m, k| {
            torn[i][k] = wreckparts.slice(m orelse continue, breakAt(s), if (s.big) 9.5 else 1.85);
        }

        for (looks[i]) |l| {
            for (l.lods) |m| mesh.dropCpu(m orelse continue);
        }
    }

    stir();
}

fn stir() void {
    var slope: [matlib.size * matlib.size]u8 = undefined;

    matlib.paint(matlib.water_slope_slice, &slope);

    const each = matlib.size / chop_side;

    for (0..chop_side) |y| {
        var run: f32 = 0;
        var mean: f32 = 0;
        var tilt: f32 = 0;
        const row = slope[y * each * matlib.size ..][0..matlib.size];

        for (row) |v| tilt += (@as(f32, @floatFromInt(v)) / 127.5 - 1) / matlib.size;

        for (0..chop_side) |x| {
            for (0..each) |k| run += (@as(f32, @floatFromInt(row[x * each + k])) / 127.5 - 1 - tilt) / matlib.size;

            chop[y * chop_side + x] = run;
            mean += run / chop_side;
        }

        for (chop[y * chop_side ..][0..chop_side]) |*v| v.* -= mean;
    }
}

fn ruffle(x: f32, z: f32) f32 {
    const px = x + 2.6 * @sin(z * 0.071);
    const pz = z + 2.6 * @sin(x * 0.071 + 1.3);
    const u = @mod(px * 0.13 + sea_time * 0.022, 1) * chop_side;
    const v = @mod(pz * 0.17 + sea_time * 0.004, 1) * chop_side;
    const i: usize = @intFromFloat(@min(u, chop_side - 1));
    const j: usize = @intFromFloat(@min(v, chop_side - 1));

    return chop[j * chop_side + i] * 0.2 / 0.13;
}

pub fn waves(x: f32, z: f32) f32 {
    return (rules.swell(x, z, sea_time) + ruffle(x, z)) * math.clamp01((levelAt(x, z) - terrain.height(x, z)) / 6);
}

const part_most = 2 + 2 * rules.mounts;

fn pieces(s: rules.Ship, lod: usize, out: *[part_most]paint.Piece) []const paint.Piece {
    const look = &looks[@backingInt(s.kind)];
    const sp = s.spec();
    const split = look[@backingInt(Part.barrel)].lods[0] != null;
    var n: usize = 0;

    if (pick(look[0], lod)) |m| {
        out[n] = .{ .model = m };
        n += 1;
    }

    for (sp.guns, 0..) |_, k| {
        const a = gun(s, .{}, Basis.world, k);

        if (pick(look[@backingInt(Part.gun)], lod)) |m| {
            out[n] = .{ .model = m, .at = a.base, .basis = if (split) a.ring else a.barrel };
            n += 1;
        }

        if (split) {
            out[n] = .{ .model = pick(look[@backingInt(Part.barrel)], lod).?, .at = a.root, .basis = a.barrel };
            n += 1;
        }
    }

    if (sp.radar_at) |at| if (pick(look[@backingInt(Part.radar)], lod)) |m| {
        out[n] = .{ .model = m, .at = at, .basis = Basis.yawed(@mod(clock * radar_turn, std.math.tau)) };
        n += 1;
    };

    return out[0..n];
}

fn pick(l: Look, lod: usize) ?rl.Model {
    return l.lods[lod] orelse l.lods[0];
}

fn local(b: Basis, v: Vec3) Vec3 {
    return vec(b.x.dot(v), b.y.dot(v), b.z.dot(v));
}

fn aimSum(s: rules.Ship) f32 {
    return s.gun_yaw[0] + s.gun_yaw[1] * 1.7;
}

pub fn shade(r: *gfx.Renderer, eye: Vec3) void {
    if (!loaded) return;

    sun = r.sun_dir;

    var near: [paint.shade_count]usize = @splat(255);
    var far: [paint.shade_count]f32 = @splat(shade_reach);

    for (ships, 0..) |s, i| {
        if (!s.active) continue;

        var d = s.pos.distance(eye) - s.spec().length * 0.5;
        var who = i;

        for (&near, &far) |*n, *f| {
            if (d >= f.*) continue;

            std.mem.swap(usize, n, &who);
            std.mem.swap(f32, f, &d);
        }
    }

    for (&shades) |*h| {
        if (h.owner != 255 and std.mem.indexOfScalar(usize, &near, h.owner) == null) h.owner = 255;
    }

    var worst: f32 = if (assets.mobile) 0.022 else 0.004;
    var chosen: ?*paint.Shade = null;
    var whose: usize = 0;

    for (near) |i| {
        if (i == 255) continue;

        const s = ships[i];
        const toward = local(leaned(s, s.yaw), sun);
        const own = for (&shades) |*h| {
            if (h.owner == i) break h;
        } else null;
        const off = if (own) |h| h.sun.distance(toward) + 0.4 * @abs(h.pose - aimSum(s)) else 10;

        if (off <= worst) continue;

        chosen = own orelse for (&shades) |*h| {
            if (h.owner == 255) break h;
        } else continue;
        worst = off;
        whose = i;
    }

    const h = chosen orelse return;
    const s = ships[whose];
    const sp = s.spec();
    var room: [part_most]paint.Piece = undefined;

    h.owner = whose;
    h.pose = aimSum(s);
    paint.cast(r, h, local(leaned(s, s.yaw), sun), vec(-sp.beam * 0.56, -0.5, -sp.length * 0.505), vec(sp.beam * 0.66, sp.top_side, sp.length * 0.505), pieces(s, if (assets.mobile) 2 else 1, &room));
}

fn shadeOf(i: usize) ?*const paint.Shade {
    for (&shades) |*h| {
        if (h.owner == i) return h;
    }

    return null;
}

pub fn unload() void {
    for (&torn) |*kind| {
        for (kind) |*slot| {
            for ((slot.* orelse continue).models) |m| wreckparts.dropHalf(m);

            slot.* = null;
        }
    }

    wreckparts.forgetLoose();

    for (&looks) |*kind| {
        for (kind, 0..) |*l, j| {
            for (&l.lods, 0..) |*slot, k| {
                const m = slot.* orelse continue;

                if (j + k == 0) for (1..@intCast(m.materialCount)) |n| {
                    const t = m.materials[n].maps[0].texture;

                    if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);
                };

                rl.UnloadModel(m);
                slot.* = null;
            }
        }
    }

    for (&rooms) |*room| paint.dropRoom(room);
    for (&shades) |*h| paint.dropShade(h);

    paint.drop();
    foam.unload();
    wash.unload();
    loaded = false;
    clear();
}

pub fn clear() void {
    ships = @splat(.{});
    rammed = @splat(-9);
    shells = @splat(.{});
    flaks = @splat(.{});
    mark = null;
    wakes = @splat(.{});
    wash.clear();
    captains.clear();
    seat = null;
}

pub fn levelAt(x: f32, z: f32) f32 {
    return terrain.waterSurface(x, z) orelse if (terrain.sea()) |s| s.level else 0;
}

pub fn put(i: usize, kind: rules.Kind, x: f32, z: f32, yaw: f32) void {
    const at = vec(x, levelAt(x, z), z);

    ships[i] = rules.spawn(kind, at, yaw);
    homes[i] = .{ .kind = kind, .pos = at, .yaw = yaw };
    wakes[i] = .{};
    rammed[i] = -9;
}

fn afloat(i: usize, s: rules.Ship) bool {
    const sp = s.spec();
    const ground: Ground = .{ .me = i };
    const w = ground.water();

    for ([_]f32{ -0.5, -0.38, -0.25, -0.12, 0, 0.12, 0.25, 0.38, 0.5 }) |along| {
        for ([_]f32{ -0.5, 0, 0.5 }) |across| {
            const p = s.pos.add(s.forward().scale(along * sp.length)).add(s.across().scale(across * sp.beam));

            if (w.depth(w.ctx, p.x, p.z) < sp.draft + 0.6 or !w.free(w.ctx, p.add(.{ .y = 0.8 }))) return false;
        }
    }

    return true;
}

fn shove(i: usize, s: rules.Ship, gas: f32) f32 {
    if (gas == 0 or @abs(s.ahead) > 6) return 0;

    const sp = s.spec();
    const ground: Ground = .{ .me = i };
    const w = ground.water();
    var held: [2]bool = .{ false, false };

    for (&held, [_]f32{ 1, -1 }) |*h, hand| {
        for ([_]f32{ 0.4, 0, -0.4 }) |along| {
            const p = s.pos.add(s.forward().scale(along * sp.length)).add(s.across().scale(hand * (sp.beam * 0.5 + 5)));

            if (w.depth(w.ctx, p.x, p.z) < sp.draft or !w.free(w.ctx, p.add(.{ .y = 0.8 }))) h.* = true;
        }
    }

    return if (held[0] == held[1]) 0 else if (held[0]) -1 else 1;
}

pub fn moor(i: usize) void {
    const home = ships[i];

    if (!home.active or !afloat(i, home)) return;

    var best: ?rules.Ship = null;
    var least: f32 = moor_most;

    for ([_]Vec3{ home.across(), home.across().scale(-1), home.forward().scale(-1), home.forward() }) |way| {
        var s = home;
        var slid: f32 = 0;

        while (slid < least) : (slid += 1) {
            var next = s;

            next.pos = home.pos.add(way.scale(slid + 1));
            next.pos.y = levelAt(next.pos.x, next.pos.z);

            if (!afloat(i, next)) break;

            s = next;
        }

        if (slid >= least) continue;

        const spot = landing(s) orelse continue;

        if (gap(s, spot.add(.{ .y = 0.9 })) > boarding(s) - 0.4) continue;

        best = s;
        least = slid;
    }

    const s = best orelse return;

    put(i, s.kind, s.pos.x, s.pos.z, s.yaw);
}

pub fn engine() f32 {
    const i = seat orelse return 0;

    return math.clamp01(@abs(ships[i].ahead) / ships[i].spec().top * 0.8 + @abs(ships[i].throttle) * 0.12 + ships[i].surge * 0.08);
}

pub const Voice = struct { pitch: f32, gain: f32, wind: f32, water: f32, hiss: f32, boost: bool, slam: f32 };

var beached: f32 = 0;
var heard: struct { surging: bool = false, slam: f32 = 0 } = .{};

pub fn voice() ?Voice {
    const i = seat orelse {
        heard = .{};

        return null;
    };
    const s = ships[i];
    const big = s.spec().big;
    const quick = math.clamp01(@abs(s.ahead) / s.spec().top);
    const work = @abs(s.throttle);
    const hit = if (s.slam > heard.slam + 0.15) s.slam else 0;
    const kicked = s.surging and !heard.surging;

    heard = .{ .surging = s.surging, .slam = s.slam };

    return .{
        .pitch = if (big) 0.5 + 0.24 * quick + 0.08 * work + 0.14 * s.surge else 0.82 + 0.5 * quick + 0.1 * work + 0.2 * s.surge,
        .gain = 0.36 + 0.3 * quick + 0.08 * work + 0.1 * s.surge,
        .wind = 0.72 * quick + 0.22 * s.surge,
        .water = 0.25 + 1.5 * quick + 0.4 * s.surge,
        .hiss = (if (big) @as(f32, 0.78) else 0.95) + 0.3 * quick,
        .boost = kicked,
        .slam = hit,
    };
}

pub const Ground = struct {
    me: usize,

    fn depthAt(_: *const anyopaque, x: f32, z: f32) f32 {
        return levelAt(x, z) - terrain.height(x, z);
    }

    fn freeAt(ctx: *const anyopaque, p: Vec3) bool {
        const g: *const Ground = @ptrCast(@alignCast(ctx));

        if (movement.solidAt(world.pieces, p)) return false;

        for (ships, 0..) |o, k| {
            if (k == g.me or !o.active or o.spec().length < ships[g.me].spec().length or o.pos.sub(p).flatLength() > o.spec().length * 0.55) continue;

            const q = arms.within(hull(o), p);
            const half = hull(o).half;

            if (@abs(q.x) < half.x and @abs(q.z) < half.z) return false;
        }

        return true;
    }

    fn waveAt(_: *const anyopaque, x: f32, z: f32) f32 {
        return waves(x, z);
    }

    pub fn water(g: *const Ground) rules.Water {
        return .{ .ctx = g, .depth = depthAt, .free = freeAt, .wave = waveAt };
    }
};

fn leaned(s: rules.Ship, yaw: f32) Basis {
    const b = arms.tipped(Basis.yawed(yaw), s.trim);
    const c = @cos(s.heel);
    const n = @sin(s.heel);

    return .{ .x = b.x.scale(c).add(b.y.scale(n)), .y = b.y.scale(c).sub(b.x.scale(n)), .z = b.z };
}

fn heave(s: rules.Ship) f32 {
    return s.rise * (if (s.rise < 0 and !s.spec().big) @as(f32, 0.2) else 0.6);
}

fn lifted(s: rules.Ship) f32 {
    const sp = s.spec();

    if (sp.big or !s.alive()) return 0;

    return @min(0.8, @max(0, s.trim) * sp.length * 0.3 + @abs(s.heel) * sp.beam * 0.34) * math.clamp01(@abs(s.ahead) / sp.top * 2.5);
}

fn eased(s: rules.Ship, alpha: f32) rules.Ship {
    var out = s;

    out.pos = s.prev.lerp(s.pos, alpha);
    out.yaw = s.prev_yaw + rules.wrap(s.yaw - s.prev_yaw) * alpha;
    out.heel = std.math.lerp(s.prev_heel, s.heel, alpha);
    out.trim = std.math.lerp(s.prev_trim, s.trim, alpha);

    return out;
}

pub fn hull(s: rules.Ship) arms.Box {
    const sp = s.spec();

    return .{ .pos = s.pos, .basis = Basis.yawed(s.yaw), .half = vec(sp.beam * 0.5, (sp.deck + sp.draft) * 0.5, sp.length * 0.5), .lift = (sp.deck - sp.draft) * 0.5 };
}

fn tower(s: rules.Ship) arms.Box {
    const sp = s.spec();
    const tall = (sp.top_side * 0.62 - sp.deck) * 0.5;

    return .{ .pos = s.pos.sub(s.forward().scale(sp.length * 0.04)), .basis = Basis.yawed(s.yaw), .half = vec(sp.beam * 0.36, @max(0.4, tall), sp.length * 0.24), .lift = sp.deck + @max(0.4, tall) };
}

pub fn gap(s: rules.Ship, p: Vec3) f32 {
    var best: f32 = 1e9;

    for ([_]arms.Box{ hull(s), tower(s) }) |b| {
        const q = arms.within(b, p);

        best = @min(best, vec(@max(0, @abs(q.x) - b.half.x), @max(0, @abs(q.y) - b.half.y), @max(0, @abs(q.z) - b.half.z)).length());
    }

    return best;
}

pub fn boarding(s: rules.Ship) f32 {
    return if (s.spec().big) 13 else enter_reach;
}

pub fn nearest(g: *const Game) ?usize {
    const at = g.player.pos.add(.{ .y = 0.9 });

    for (ships, 0..) |s, i| {
        if (s.alive() and !captains.manned(i) and @import("battleonline.zig").pilotOf(.{ .ship = @intCast(i) }) == null and gap(s, at) < boarding(s)) return i;
    }

    return null;
}

pub fn prompt(g: *const Game) bool {
    return seat == null and g.dead <= 0 and !air.flying() and !driving.driving() and nearest(g) != null;
}

pub fn board(g: *Game, i: usize) void {
    seat = i;
    cam_ready = false;
    seen = null;
    was_aim = true;
    g.yaw = ships[i].yaw;
    g.pitch = -0.02;
    cam_yaw = g.yaw;
    free_look = 0;
    eager = 0;
}

fn follow(g: *Game, s: rules.Ship, busy: bool, dt: f32) void {
    const now = s.prev_yaw + rules.wrap(s.yaw - s.prev_yaw) * math.clamp01(g.accumulator / movement.dt);
    // Follow the interpolated bow, including any heading missed while
    // aiming. Leave the gun camera alone while the player is using it.
    if (busy or @abs(rules.wrap(g.yaw - cam_yaw)) > 0.0004) {
        free_look = follow_after;
    } else {
        free_look = @max(0, free_look - dt);
        if (free_look == 0 and (@abs(s.ahead) > 0.5 or @abs(s.spin) > 0.005 or @abs(s.rudder) > 0.01)) {
            const error_yaw = rules.wrap(now - g.yaw);
            const rate: f32 = if (s.spec().big) 5.5 else 8;
            const step = error_yaw * (1 - @exp(-dt * rate));
            g.yaw += std.math.clamp(step, -2.4 * dt, 2.4 * dt);
        }
    }
    cam_yaw = g.yaw;
}

pub fn stationAt(i: usize, at: Vec3, yaw: f32) void {
    ships[i] = rules.spawn(ships[i].kind, vec(at.x, levelAt(at.x, at.z), at.z), yaw);
    wakes[i] = .{};
    rammed[i] = -9;
}

pub fn reset(i: usize) void {
    const h = homes[i];

    put(i, h.kind, h.pos.x, h.pos.z, h.yaw);
}

pub fn landing(s: rules.Ship) ?Vec3 {
    const sp = s.spec();
    var r = sp.beam * 0.5 + 1.2;

    while (r < sp.beam * 0.5 + shore_reach) : (r += 1.4) {
        for ([_]f32{ 0, 0.18, -0.18, 0.36, -0.36, 0.5, -0.5 }) |along| {
            for ([_]f32{ 1, -1 }) |hand| {
                const end = @abs(along) == 0.5;
                const past = if (end) std.math.sign(along) * (r - sp.beam * 0.5) else 0;
                const at = s.pos.add(s.across().scale(if (end) 0 else hand * r)).add(s.forward().scale(along * sp.length + past));
                const down = movement.raycast(world.pieces, at.add(.{ .y = 7 }), vec(0, -1, 0), 9);
                const floor = if (down) |h| at.y + 7 - h.t else terrain.height(at.x, at.z);

                if (floor < levelAt(at.x, at.z) + 0.15) continue;

                const p = vec(at.x, floor + 0.15, at.z);

                if (!movement.solidAt(world.pieces, p.add(.{ .y = 0.6 }))) return p;
            }
        }
    }

    return null;
}

fn step_off(g: *Game, spot: Vec3) void {
    const i = seat orelse return;

    seat = null;
    ships[i].lock = .{};
    g.player = movement.Player.spawn(spot);
    g.prev_pos = spot;
}

pub fn exit(g: *Game) void {
    const i = seat orelse return;
    const spot = landing(ships[i]) orelse {
        step_off(g, ships[i].pos.add(.{ .y = 1 }));

        if (battle.active()) battle.rescue(g, game_mod.you);

        return;
    };

    step_off(g, spot);
}

fn hurry(c: Controls, dt: f32) bool {
    eager = if (touch.shown and c.forward > 0.97) eager + dt else 0;

    return c.boost or eager > 1.2;
}

fn helm(c: Controls) rules.Tick {
    var order = if (c.steer_from == .keys) rules.Tick{ .ahead = c.forward, .turn = c.right } else rules.steer(c.forward, c.right);

    order.ahead = std.math.clamp(order.ahead + c.gas - c.brake_pedal, -1, 1);
    order.turn = std.math.clamp(order.turn, -1, 1);

    return order;
}

pub fn tick(g: *Game, c: Controls) void {
    const dt = movement.dt;

    sea_time = g.time;

    for (&ships, 0..) |*s, i| {
        if (!s.active or @import("battleonline.zig").pilotOf(.{ .ship = @intCast(i) }) != null) continue;

        if (s.hp <= 0) {
            const gone = 1 - s.wreck / rules.wreck_time;

            s.prev = s.pos;
            s.prev_yaw = s.yaw;
            s.prev_heel = s.heel;
            s.prev_trim = s.trim;
            s.clock += dt;
            s.pos.y = levelAt(s.pos.x, s.pos.z) + s.spec().float - s.spec().sink * 1.6 * gone * gone;
            s.heel = math.approach(s.heel, if (s.list < 0) @as(f32, -0.5) else 0.5, dt * 0.05);
            s.trim = math.approach(s.trim, 0.3, dt * 0.028);

            continue;
        }

        const mine = seat == i;
        const ground: Ground = .{ .me = i };

        var order = if (mine) helm(c) else captains.order(i);

        if (mine) order.boost = hurry(c, dt);

        order.push = shove(i, s.*, order.ahead);
        rules.step(s, ground.water(), order, dt);
        s.pos.y = levelAt(s.pos.x, s.pos.z) + s.spec().float + heave(s.*) + lifted(s.*) - s.crippled() * rules.settle_most * s.spec().draft;
    }

    ram(g);
}

var rammed: [count]f32 = @splat(-9);

fn remote(i: usize) bool {
    return @import("battleonline.zig").pilotOf(.{ .ship = @intCast(i) }) != null;
}

fn ram(g: *Game) void {
    for (&ships, 0..) |*s, i| {
        if (!s.active or !s.alive()) continue;

        for (&ships, 0..) |*o, k| {
            if (k == i or !o.active or !o.alive() or o.spec().length >= s.spec().length) continue;

            const hit = rules.contact(s.*, o.*) orelse continue;
            const push = hit.shift;
            const into = hit.closing;

            if (!remote(i) and into > ram_least and sea_time - rammed[k] > 1.5) {
                const was = arms.by;
                const mine = captains.pilotOf(.{ .ship = @intCast(i) });
                const theirs = captains.pilotOf(.{ .ship = @intCast(k) });

                rammed[k] = sea_time;
                s.ahead *= 0.9;
                s.slam = @max(s.slam, 0.6);
                kick(g, o.*, levelAt(o.pos.x, o.pos.z));
                if (mine) |slot| {
                    arms.by = slot;

                    if (theirs == null or (slot != theirs.? and !battle.mates(slot, theirs.?))) damage(g, k, into * ram_hurt, s.pos);

                    arms.by = was;
                }
            }

            if (!o.alive() or remote(k)) continue;

            const at = o.pos;
            const lane: Ground = .{ .me = k };

            o.pos = o.pos.add(push);

            if (rules.fits(o.*, lane.water())) {
                const impulse = push.normalize().scale(into * 0.72);

                o.ahead += impulse.dot(o.forward());
                o.side += impulse.dot(o.across());

                continue;
            }

            o.pos = at;

            if (remote(i)) continue;

            s.pos = s.prev;
            s.yaw = s.prev_yaw;
            s.ahead *= 0.3;
        }
    }
}

pub fn sit(g: *Game) void {
    captains.sit(g);

    const i = seat orelse return;

    g.player.pos = ships[i].pos.add(.{ .y = 1.4 });
    g.player.vel = ships[i].vel();
    g.player.grounded = true;
}

pub fn update(g: *Game, dt: f32, c: Controls) bool {
    var used = false;

    clock += dt;
    note_left = @max(0, note_left - dt);

    for (&ships, 0..) |*s, i| {
        if (!s.active) continue;

        trail(g, i, dt);

        if (s.hp > 0) {
            rules.arm(s, dt);
            smoke(s.*);

            if (seat != i and !captains.manned(i)) s.lock = .{};

            continue;
        }

        s.wreck -= dt;

        const wide = girth(s.*);
        const turned = leaned(s.*, s.yaw);

        for (fires, 0..) |z, n| {
            if (n > 0 and !s.spec().big) break;

            const at = arms.placed(s.pos, turned, vec(0, s.spec().deck + 0.6, z * s.spec().length));

            if (at.y < levelAt(at.x, at.z) + 0.4) continue;

            arms.smoulder(at, wide);
        }

        churn(g, s.*, dt);
        founder(g, s.*, dt);

        if (s.wreck <= 0) put(i, homes[i].kind, homes[i].pos.x, homes[i].pos.z, homes[i].yaw);
    }

    fly(g, dt);
    flyFlak(g, dt);
    captains.step(g, dt);

    if (seat) |k| {
        const own = ships[k];
        const quick = math.clamp01(@abs(own.ahead) / own.spec().top);

        beached = if (own.aground() and @abs(own.ahead) < 3) beached + dt else 0;
        wash.step(vec(own.pos.x, 0, own.pos.z), own.vel(), nearSea(own), quick, math.clamp01((quick - 0.86) * 5) * 0.4 + 0.45 * own.surge + 1.2 * own.slam, dt);
    }

    if (c.enter and g.dead <= 0 and !air.flying()) {
        if (seat) |i| {
            if (landing(ships[i])) |spot| {
                step_off(g, spot);
            } else say("Get close to land to step off");

            used = true;
        } else if (!driving.driving()) if (nearest(g)) |i| {
            board(g, i);
            used = true;
        };
    }

    const i = seat orelse return used;
    const s = &ships[i];

    follow(g, s.*, c.fire_down or c.aim or c.turret, dt);

    const eye = view(g).?;

    sight(g, s, eye, dt);
    track(g, s.*, eye);

    const target = ranged(eye);

    point(s, target, dt);
    guided.lockStep(&s.lock, seen, rules.lock_need, dt);

    if (c.fire_down) fire(g, i, target);
    if (c.turret and !battle.holding()) flak(g, i, flakAim(g, s.*, eye), 0.02);

    if (c.aim and !was_aim) launch(g, i);

    was_aim = c.aim;

    return used;
}

fn nearSea(s: rules.Ship) f32 {
    return if (s.spec().big) 95 else 38;
}

fn say(text: [:0]const u8) void {
    note = text;
    note_left = 2;
}

fn reachOf(v: View) f32 {
    var reach: f32 = 1200;

    if (arms.hits(v.eye, v.forward, reach)) |h| reach = h.t;

    if (v.forward.y < -0.001) {
        const flat = (v.eye.y - levelAt(v.eye.x, v.eye.z)) / -v.forward.y;

        if (flat > 0) reach = @min(reach, flat);
    }

    return @max(20, reach);
}

pub const Aim = struct { ring: Basis, barrel: Basis, base: Vec3, root: Vec3 };

pub fn gun(s: rules.Ship, pos: Vec3, b: Basis, k: usize) Aim {
    const sp = s.spec();
    const m = sp.guns[k];
    const ring = arms.turned(b, m.rest + s.gun_yaw[k]);
    const base = arms.placed(pos, b, m.at);
    const barrel = arms.tipped(ring, s.gun_lift[k]);

    return .{ .ring = ring, .barrel = barrel, .base = base, .root = arms.placed(base, ring, sp.gun_up).sub(barrel.z.scale(s.kick[k] * (if (sp.big) @as(f32, 0.95) else 0.1))) };
}

fn gunNow(s: rules.Ship, k: usize) Aim {
    return gun(s, s.pos, leaned(s, s.yaw), k);
}

fn laid(s: rules.Ship, k: usize, target: Vec3) struct { yaw: f32, lift: f32 } {
    const to = target.sub(gunNow(s, k).root);
    const flat = to.flatLength();
    const lift = if (s.spec().big) rules.lob(flat, to.y).lift else std.math.atan2(to.y, flat);
    const dir = vec(to.x, flat * @tan(lift), to.z);
    const b = leaned(s, s.yaw);
    const x = dir.dot(b.x);
    const z = dir.dot(b.z);

    return .{ .yaw = s.yaw + std.math.atan2(x, z), .lift = std.math.atan2(dir.dot(b.y), std.math.hypot(x, z)) };
}

pub fn point(s: *rules.Ship, target: Vec3, dt: f32) void {
    for (s.spec().guns, 0..) |_, k| {
        const way = laid(s.*, k, target);

        rules.aim(s, k, way.yaw, way.lift, dt);
    }
}

pub fn fire(g: *Game, i: usize, target: Vec3) void {
    const s = &ships[i];

    for (s.spec().guns, 0..) |_, k| {
        const way = laid(s.*, k, target);

        if ((if (s.spec().big) rules.settled(s.*, k, way.yaw) and @abs(way.lift - s.gun_lift[k]) < 0.02 else rules.bears(s.*, k, way.yaw)) and rules.takeRound(s, k)) {
            shoot(g, i, k);
            rules.recoil(s, k);
        }
    }
}

pub fn shellTime(s: rules.Ship, far: f32) f32 {
    return if (s.spec().big) rules.lob(far, 0).time else far / 900;
}

fn leadOn(g: *const Game, t: guided.Target, from: Vec3, s: ?rules.Ship) ?Mark {
    const middle_at = arms.targetPos(g, t) orelse return null;
    const low: f32 = if (s != null and t == .ship) ships[t.ship].spec().deck * 0.65 else 0;
    const p = middle_at.sub(.{ .y = low });
    const v = arms.targetVel(g, t);
    var at = p;
    var time: f32 = 0;

    for (0..3) |_| {
        time = if (s) |own| shellTime(own, at.distance(from)) else at.distance(from) / rules.flak_speed;
        at = p.add(v.scale(time));
    }

    return .{ .who = t, .at = at, .far = p.distance(from), .time = time };
}

fn track(g: *const Game, s: rules.Ship, eye: View) void {
    var best = mark_cone;
    var who: ?guided.Target = null;
    const was: guided.Target = if (mark) |m| m.who else .none;

    mark = null;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);

        if (guided.same(t, .{ .ship = @intCast(seat.?) }) or !fair(s, g, t)) continue;

        const near = arms.targetPos(g, t).?.sub(eye.eye).normalize().dot(eye.forward) + (if (guided.same(t, was)) @as(f32, 0.01) else 0);

        if (near < best) continue;

        best = near;
        who = t;
    }

    const t = who orelse return;

    mark = leadOn(g, t, gunNow(s, 0).root, if (t == .jet) null else s);
}

fn ranged(eye: View) Vec3 {
    if (mark) |m| {
        const to = m.at.sub(eye.eye);
        const near = to.normalize().dot(eye.forward);

        if (near > mark_on) return m.at;
        if (near > 0.994) return eye.eye.add(eye.forward.scale(to.length()));
    }

    return eye.eye.add(eye.forward.scale(reachOf(eye)));
}

fn flakAim(g: *const Game, s: rules.Ship, eye: View) Vec3 {
    var best = flak_cone;
    var at = ranged(eye);

    for (0..air.crafts.len) |k| {
        const t: guided.Target = .{ .jet = @intCast(k) };
        const p = arms.targetPos(g, t) orelse continue;

        if (air.crafts[k].grounded or p.distance(s.pos) > rules.flak_reach) continue;

        const m = leadOn(g, t, bridge(s), null).?;
        const near = @max(p.sub(eye.eye).normalize().dot(eye.forward), m.at.sub(eye.eye).normalize().dot(eye.forward));

        if (near < best) continue;

        best = near;
        at = m.at;
    }

    return at;
}

pub fn flak(g: *Game, i: usize, target: Vec3, spread: f32) void {
    const s = &ships[i];

    if (!rules.takeFlak(s)) return;

    battle.fired(captains.slotOf(i));

    const from = arms.placed(s.pos, leaned(s.*, s.yaw), s.spec().flak_at[@intFromBool(s.flak_side)]);
    const to = target.sub(from);
    const dir = to.normalize().add(vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(spread)).normalize();

    fx.spark(from.add(dir.scale(1.4)), s.vel());

    if (seat == i) {
        g.shots +%= 1;
        haptics.play(.aircraft_gun, 0.7);
    }

    for (&flaks) |*q| {
        if (q.active) continue;

        q.* = .{ .active = true, .pos = from.add(dir.scale(1.4)), .vel = dir.scale(rules.flak_speed), .life = std.math.clamp(to.length() + 40, 200, rules.flak_reach) / rules.flak_speed, .by = @intCast(i), .owner = captains.slotOf(i) };

        break;
    }
}

fn puffUp(g: *Game, at: Vec3) void {
    fx.puff(.{ .at = at, .vel = .{}, .life = 0.1, .from = 1.2, .to = 3.4, .tint = .{ 1, 0.8, 0.45 }, .late = .{ 1, 0.5, 0.2 }, .shade = 0, .cell = .glow });
    fx.puff(.{ .at = at, .vel = vec(1.5, 0.6, 0.4), .drag = 0.6, .life = 1.5 + 0.7 * g.rand(), .from = 1.1, .to = 3.1 + g.rand(), .tint = .{ 0.12, 0.115, 0.11 }, .late = .{ 0.36, 0.36, 0.37 }, .shade = 0.8, .alpha = 0.8, .cell = .puff_b, .turn = g.rand() * 6 });
}

fn burstFlak(g: *Game, q: *Flak, before: Vec3, len: f32, dir: Vec3) bool {
    for (&air.crafts, 0..) |*a, k| {
        if (!a.alive() or a.grounded or a.remote) continue;

        const who = captains.pilotOf(.{ .jet = @intCast(k) });

        if (who) |w| if (w == q.owner or battle.mates(w, q.owner)) continue;

        const to = a.center().sub(before);
        const spot = before.add(dir.scale(std.math.clamp(to.dot(dir), 0, len)));
        const off = @max(0, spot.distance(a.center()) - a.spec().radius * 0.4);

        if (off > rules.flak_near) continue;

        puffUp(g, spot);
        arms.hitJet(g, @intCast(k), rules.flak_damage * (1 - 0.7 * off / rules.flak_near));

        if (q.owner == game_mod.you) g.hit_marker = 0.12;

        return true;
    }

    for (&arms.shots) |*m| {
        if (!m.m.active or !guided.same(m.m.target, .{ .ship = q.by })) continue;

        const spot = before.add(dir.scale(std.math.clamp(m.m.pos.sub(before).dot(dir), 0, len)));

        if (spot.distance(m.m.pos) > 6) continue;

        m.m.active = false;
        arms.fireball(g, m.m.pos, m.m.vel.scale(0.15), 3);

        return true;
    }

    return false;
}

fn flyFlak(g: *Game, dt: f32) void {
    for (&flaks) |*q| {
        if (!q.active) continue;

        const before = q.pos;
        const dir = q.vel.normalize();
        const len = rules.flak_speed * dt;

        q.pos = q.pos.add(q.vel.scale(dt));
        q.life -= dt;
        arms.by = q.owner;

        defer arms.by = game_mod.you;

        if (burstFlak(g, q, before, len, dir)) {
            q.active = false;

            continue;
        }

        if (arms.hits(before, dir, len) != null or arms.waterOn(before, q.pos) != null) {
            q.active = false;
            fx.spark(q.pos, .{});

            continue;
        }

        if (q.life > 0) continue;

        q.active = false;
        puffUp(g, q.pos);
    }
}

pub fn gunLoad(i: usize) f32 {
    const s = ships[i];

    return if (s.spec().big) 1 - math.clamp01(@max(s.gun_wait[0], s.gun_wait[1]) / s.spec().gun_gap) else 1;
}

fn girth(s: rules.Ship) f32 {
    return if (s.spec().big) 1 else 0.45;
}

fn smoke(s: rules.Ship) void {
    const weak = math.clamp01((s.hurt() - 0.3) / 0.6);

    if (weak <= 0) return;

    if (weak > 0.45) smokeAt(s, weak, fires[0]);

    smokeAt(s, weak, fires[1]);
}

fn smokeAt(s: rules.Ship, weak: f32, spot: f32) void {
    const at = arms.placed(s.pos, leaned(s, s.yaw), vec(0, s.spec().deck + 0.6, spot * s.spec().length));

    if (weak > 0.4) arms.smoulder(at, girth(s) * (0.35 + 0.45 * weak) * (if (!s.spec().big and seat != null and s.pos.distance(ships[seat.?].pos) < 1) @as(f32, 0.55) else 1)) else arms.burn(at, girth(s) * weak);
}

fn churn(g: *Game, s: rules.Ship, dt: f32) void {
    const sp = s.spec();
    const level = levelAt(s.pos.x, s.pos.z);
    const top = s.pos.y + sp.top_side - level;

    if (top < -1 or s.pos.y + sp.deck > level + 0.6) return;

    for (0..2) |_| {
        if (g.rand() > dt * 26) continue;

        const hand: f32 = if (g.rand() < 0.5) 1 else -1;
        const at = vec(s.pos.x, level + 0.1, s.pos.z).add(s.forward().scale((g.rand() - 0.5) * sp.length)).add(s.across().scale(hand * sp.beam * (0.2 + 0.45 * g.rand())));

        fx.puff(.{ .at = at, .vel = s.across().scale(hand * (0.6 + 1.4 * g.rand())).add(.{ .y = 1.5 + 2.6 * g.rand() }), .drag = 0.9, .lift = -6, .life = 0.8 + 0.6 * g.rand(), .from = 0.4, .to = 0.9 + sp.beam * 0.17 * g.rand(), .tint = white(1), .late = white(0.96), .alpha = 0.8, .shade = 0, .cell = .splash, .turn = 1.4 * (g.rand() - 0.5) });
    }
}

fn shoot(g: *Game, i: usize, k: usize) void {
    const s = &ships[i];
    const sp = s.spec();
    const a = gunNow(s.*, k);
    const side: f32 = if (s.gun_side) 1 else -1;
    const front = a.root.add(a.barrel.z.scale(sp.gun_long)).add(a.barrel.x.scale(if (sp.big) 0 else side * sp.gun_apart));
    const dir = a.barrel.z;
    const mine = seat == i;

    battle.fired(captains.slotOf(i));

    if (mine) {
        g.shots +%= 1;
        haptics.play(if (sp.big) .rocket else .aircraft_gun, 0.8);
    }

    if (!sp.big) {
        arms.by = captains.slotOf(i);
        jetarms.round(g, front, dir.add(vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(0.012)).normalize(), 900, null);
        arms.by = game_mod.you;
        fx.spark(front, s.vel());

        return;
    }

    if (mine) arms.kick(0.3);

    fx.puff(.{ .at = front.add(dir.scale(1.2)), .vel = s.vel(), .life = 0.17, .from = 3.4, .to = 9, .tint = .{ 1, 0.86, 0.6 }, .late = .{ 1, 0.5, 0.2 }, .shade = 0, .cell = .glow });

    for (0..3) |_| fx.puff(.{ .at = front, .vel = dir.scale(26 + 22 * g.rand()).add(s.vel()), .drag = 7, .lift = 1, .life = 0.3 + 0.15 * g.rand(), .from = 1.1, .to = 4.2, .tint = .{ 0.4, 0.3, 0.22 }, .late = .{ 0.25, 0.24, 0.23 }, .heat = 1, .shade = 0.3, .cell = .puff_c, .turn = g.rand() * 6 });

    for (0..if (assets.mobile) 5 else 9) |n| {
        const out = vec(g.rand() - 0.5, 0.35 * g.rand(), g.rand() - 0.5).scale(5);

        fx.puff(.{ .at = front, .vel = dir.scale(5 + 5 * @as(f32, @floatFromInt(n))).add(out).add(s.vel().scale(0.4)), .drag = 2.2, .lift = 0.5, .life = 1.5 + 1.1 * g.rand(), .from = 1.3, .to = 5.6 + 2.4 * g.rand(), .tint = .{ 0.52, 0.5, 0.47 }, .late = .{ 0.76, 0.76, 0.77 }, .heat = 0.2, .alpha = 0.6, .shade = 0.55, .cell = if (n % 2 == 0) .puff_a else .puff_b, .turn = g.rand() * 6, .spin = g.rand() - 0.5, .blow = 0.5 });
    }

    for ([_]f32{ -1, 1 }) |hand| {
        const off = vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(0.009);

        for (&shells) |*q| {
            if (q.active) continue;

            q.* = .{ .active = true, .pos = front.add(a.barrel.x.scale(hand * sp.gun_apart)), .vel = dir.add(off).normalize().scale(shell_speed), .life = 12, .by = @intCast(i), .owner = captains.slotOf(i) };

            break;
        }
    }
}

fn column(g: *Game, at: Vec3, tall: f32) void {
    @import("boom.zig").drench(at, tall * 0.8);

    for (0..if (assets.mobile) 6 else 16) |_| {
        const turn = g.rand() * std.math.tau;
        const wide = 2 + 7 * g.rand();

        spatter(g, at, vec(@cos(turn) * wide, tall * (0.5 + 0.7 * g.rand()), @sin(turn) * wide), 2.4, 1);
    }
}

fn fly(g: *Game, dt: f32) void {
    for (&shells) |*q| {
        if (!q.active) continue;

        const before = q.pos;

        q.vel.y -= shell_pull * dt;
        q.pos = q.pos.add(q.vel.scale(dt));
        q.life -= dt;

        if (q.life <= 0) q.active = false;

        const way = q.pos.sub(before);
        const len = way.length();

        if (len < 1e-4) continue;

        const dir = way.scale(1 / len);
        const owner = g.blast_by;

        arms.by = q.owner;

        if (q.owner != game_mod.you) g.blast_by = q.owner;

        defer {
            arms.by = game_mod.you;
            g.blast_by = owner;
        }

        var t: ?f32 = if (arms.hits(before, dir, len)) |h| h.t else null;

        const sea = arms.waterOn(before, q.pos);
        var struck = false;

        if (sea) |p| t = @min(t orelse len, p.distance(before));
        if (driving.hitVehicle(g, before, dir, t orelse len)) |h| t = h.t;
        if (air.hitCraft(before, dir, t orelse len, null)) |h| {
            t = h.t;
            arms.hitJet(g, @intCast(h.index), shell_damage);
            if (q.owner == game_mod.you) g.hit_marker = 0.15;
        }

        if (arms.ray(before, dir, t orelse len)) |h| if (!(h.ship and h.index == q.by)) {
            t = h.t;
            struck = true;
            arms.shot(g, h, shell_damage, before);
        };

        const at = before.add(dir.scale(@max(0, (t orelse continue) - 0.3)));

        q.active = false;

        const splashed = if (sea) |p| p.distance(at) < 1 else false;

        if (!splashed) @import("boom.zig").thrust = dir;

        if (splashed) column(g, sea.?, 21) else arms.groundBlast(g, at, 5.5);
        if (!struck) arms.splash(g, at, shell_blast, shell_damage * 0.6);

        g.explode(at, shell_blast, shell_damage, 14);
        arms.shrink(g, at);
    }
}

fn sight(g: *const Game, s: *const rules.Ship, eye: View, dt: f32) void {
    sight_wait -= dt;

    if (sight_wait > 0) return;

    sight_wait = look_gap;
    seen = null;

    var best = rules.lock_cone;
    var at: Vec3 = .{};

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);

        if (battle.active() and t == .jet and !air.crafts[t.jet].grounded) continue;
        if (guided.same(t, .{ .ship = @intCast(seat.?) }) or !fair(s.*, g, t)) continue;

        const p = arms.targetPos(g, t).?;
        const near = p.sub(eye.eye).normalize().dot(eye.forward) + (if (guided.same(t, s.lock.target)) @as(f32, 0.012) else 0);

        if (near < best) continue;

        best = near;
        at = p;
        seen = t;
    }

    if (seen != null and !arms.sees(bridge(s.*), at)) seen = null;

    if (seen == null) seen = building(s.*, eye);
}

pub fn bridge(s: rules.Ship) Vec3 {
    return s.pos.add(.{ .y = s.spec().top_side * 0.6 });
}

pub fn fair(s: rules.Ship, g: *const Game, t: guided.Target) bool {
    const p = arms.targetPos(g, t) orelse return false;
    const d = p.distance(bridge(s));

    return switch (t) {
        .jet => |k| !air.crafts[k].grounded and d < rules.lock_reach and d > 60,
        else => d < rules.strike_reach and d > 45,
    };
}

fn building(s: rules.Ship, eye: View) ?guided.Target {
    const from = bridge(s);

    if (s.lock.target == .point) if (s.lock.target.point.sub(eye.eye).normalize().dot(eye.forward) > 0.996) return s.lock.target;

    const p = jetarms.buildingAhead(eye.eye, eye.forward) orelse return null;
    const d = p.distance(from);

    return if (d > 45 and d < rules.strike_reach and arms.sees(from, p)) .{ .point = p } else null;
}

pub fn airMuzzle(i: usize, n: u8) Vec3 {
    const s = ships[i];
    return arms.placed(s.pos, leaned(s, s.yaw), s.spec().launch_at[n % 2]).add(.{ .y = 1 });
}

pub fn launch(g: *Game, i: usize) void {
    const s = &ships[i];

    const mine = seat == i;

    if (mine and s.missiles == 0) return say("Missiles reloading");

    if (mine and !s.lock.full) return say("Keep a target in the ring to lock on");

    const target = s.lock.target;

    if (!rules.takeMissile(s)) return;

    s.rail = !s.rail;

    const at = arms.placed(s.pos, leaned(s.*, s.yaw), s.spec().launch_at[@intFromBool(s.rail)]);
    const spot = arms.targetPos(g, target) orelse return;
    const moving = arms.targetVel(g, target);
    const jet = target == .jet;
    const to = guided.lead(at, rules.lead_speed, spot, moving).sub(at);
    const dir = vec(to.x, 0, to.z).normalize().scale(0.1).add(.{ .y = 1 }).normalize();
    var make = if (jet) rules.make else rules.strike;

    make.climb = if (s.spec().big) 0.42 else 0.3;
    make.tip = 2.5;

    const k = arms.launchAs(guided.launchMade(if (jet) .air else .surface, make, at.add(dir.scale(1)), dir.scale(30).add(s.vel()), captains.slotOf(i), target), rules.missile_damage, .{ .ship = @intCast(i) }) orelse return;

    arms.leave(k, if (s.spec().big) .cell else .sea, at, s.vel(), if (s.spec().big) 1 else 0.7);

    const hand: f32 = if (s.rail) 1 else -1;

    s.heel_rate += hand * (if (s.spec().big) @as(f32, 0.022) else 0.06);
    s.trim_rate += if (s.spec().big) 0.006 else 0.02;

    if (mine) {
        arms.kick(if (s.spec().big) 0.7 else 1);
        missilecam.start(g, k, .aim);
        haptics.play(.rocket, 1);
        g.shots +%= 1;
    }
}

pub fn alive(i: usize) bool {
    return i < count and ships[i].alive();
}

pub fn middle(i: usize) ?Vec3 {
    return if (alive(i)) ships[i].middle() else null;
}

pub fn velocity(i: usize) Vec3 {
    return if (i < count) ships[i].vel() else .{};
}

pub fn damage(g: *Game, i: usize, raw: f32, from: Vec3) void {
    const s = &ships[i];
    const amount = if (s.spec().big and raw < small_hit) raw * armour else raw;

    if (!s.alive()) return;
    if (@import("battleonline.zig").strike(.{ .ship = @intCast(i) }, amount)) return;
    if (raw < 1e5 and @import("battle.zig").warded(.{ .ship = @intCast(i) })) return;

    if (seat == i) {
        const to = from.sub(s.pos);

        haptics.playFrom(.hurt, 0.3 + amount / 200, haptics.bearing(to.x, to.z, g.yaw) * 0.8);
    }

    if (amount > small_hit) s.list = if (from.sub(s.pos).dot(s.across()) > 0) -1 else 1;

    if (s.hp > amount) {
        s.hp -= amount;

        return;
    }

    s.hp = 0;
    s.wreck = rules.wreck_time;
    s.ahead = 0;
    s.side = 0;

    const mid = s.pos.add(.{ .y = s.spec().deck });
    const wide = s.spec().length;

    arms.fireball(g, mid.add(.{ .y = 2 }), .{ .y = 6 }, @min(15, 5 + wide * 0.16));

    if (s.spec().big) for ([_]f32{ -0.3, 0.27 }) |k| arms.fireball(g, mid.add(s.forward().scale(wide * k)), .{ .y = 5 }, 8);

    if (seat == i) {
        @import("downcam.zig").mark(g, .{ .ship = @intCast(i) });
        haptics.play(.wreck, 1);
        exit(g);

        const was = g.hit_by;

        if (arms.by != game_mod.you) g.hit_by = arms.by;

        if (@import("battle.zig").online()) @import("battle.zig").wrecked(g, from) else g.hurt(1e6, from);
        g.hit_by = was;
    }

    scatter(g, s.*);

    for ([_]f32{ 0.8, 2.6, 4.5, 7 }, 0..) |wait, k| {
        const along = (g.rand() - 0.5) * wide * 0.6;

        boom.after(mid.add(s.forward().scale(along)).add(.{ .y = 1.5 }), if (s.spec().big) 3.5 + 3 * g.rand() else 1.6, wait + g.rand());

        if (s.spec().big and k < 3) boom.drench(vec(mid.x, levelAt(mid.x, mid.z), mid.z).add(s.forward().scale(along)).add(s.across().scale((if (k % 2 == 0) @as(f32, 1) else -1) * s.spec().beam * 0.75)), 14 + 8 * g.rand());
    }

    captains.sink(g, i, from);

    g.explode(mid, 9, 0, 14);
    arms.shrink(g, mid);
}

pub fn absorb(g: *Game, i: usize, amount: f32, from: Vec3) void {
    if (amount < small_hit) damage(g, i, amount, from);
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    for (ships, 0..) |s, i| {
        if (!s.alive()) continue;

        const hurt = rules.blastOn(gap(s, at), radius, amount);

        if (hurt > 0) damage(g, i, hurt, at);
    }
}

pub fn ray(origin: Vec3, dir: Vec3, limit: f32) ?arms.Hit {
    var best: ?arms.Hit = null;
    var reach = limit;

    for (ships, 0..) |s, i| {
        if (!s.active or (seat == i and arms.by == game_mod.you)) continue;

        for ([_]arms.Box{ hull(s), tower(s) }) |b| {
            var h = arms.boxRay(b, origin, dir, reach) orelse continue;

            h.index = i;
            h.ship = true;
            reach = h.t;
            best = h;
        }
    }

    return best;
}

pub fn solid(g: *Game) void {
    for (ships) |s| {
        if (!s.active) continue;

        const b = hull(s);
        const near = s.spec().length * 0.5 + 6;

        if (seat == null and g.dead <= 0 and !air.flying() and g.player.pos.distance(s.pos) < near) _ = arms.shove(&g.player, b);

        for (&g.bots.items) |*bot| {
            if (bot.alive() and !bot.riding and bot.body.pos.distance(s.pos) < near) _ = arms.shove(&bot.body, b);
        }
    }
}

pub fn view(g: *const Game) ?View {
    const i = seat orelse return null;
    const s = ships[i];
    const sp = s.spec();
    const alpha = g.accumulator / movement.dt;
    const now = s.prev.lerp(s.pos, alpha);
    const level = levelAt(now.x, now.z);
    const pos = vec(now.x, level + sp.float + (now.y - level - sp.float) * 0.35, now.z);
    const quick = math.clamp01(@abs(s.ahead) / sp.top);
    const fast = quick * quick * (3 - 2 * quick);
    const pitch = std.math.clamp(g.pitch, -0.75, 1.25);
    const dir = math.lookDir(g.yaw, pitch);
    const flat = dir.cross(math.up).normalize();
    const bank = std.math.clamp(-s.spin * quick * (if (sp.big) @as(f32, 0.055) else 0.034), -0.07, 0.07);
    const right = flat.scale(@cos(bank)).sub(flat.cross(dir).scale(@sin(bank)));
    const muzzle = gunNow(s, 0).root;
    const tall: f32 = if (sp.big) @as(f32, 14.5) - 4.5 * fast else 4.3 - 0.9 * fast;
    const target = pos.add(.{ .y = tall + (if (sp.big) @as(f32, 6) else 1.4) * math.clamp01(pitch) });
    const back = math.lookDir(g.yaw, std.math.clamp(pitch * 0.55 - 0.19 + (if (sp.big) @as(f32, 0.1) else 0.085) * fast, -0.62, 0.05)).neg();
    const far = (if (sp.big) @as(f32, 82) else 16.5) * (1 - 0.04 * fast + 0.05 * s.surge);
    const wall = if (movement.raycast(world.pieces, target, back, far)) |hit| hit.t else far;
    var eye = target.add(back.scale(@max(sp.length * 0.3, wall - 1.5)));

    eye.y -= s.slam * s.slam * (if (sp.big) @as(f32, 0.5) else 0.16);
    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 1);
    eye.y = @max(eye.y, level + 1.1);
    cam_focus = target;

    return .{ .eye = eye, .forward = dir, .right = right, .up = right.cross(dir), .muzzle = muzzle, .shoulder_fov = (if (sp.big) @as(f32, 10) else 12) * fast + 8 * s.surge };
}

pub fn smooth(raw: View, dt: f32) View {
    const offset = raw.eye.sub(cam_focus);

    if (!cam_ready) {
        cam_offset = offset;
        cam_ready = true;
    }

    cam_offset = cam_offset.lerp(offset, 1 - @exp(-dt * 17));

    var out = raw;

    out.eye = cam_focus.add(cam_offset);
    out.eye.y = @max(out.eye.y, terrain.height(out.eye.x, out.eye.z) + 0.8);

    return out;
}

fn breakAt(sp: rules.Spec) f32 {
    return if (sp.big) -2 else 0.4;
}

fn breakWait(sp: rules.Spec) f32 {
    return if (sp.big) 1.6 else 0.35;
}

var torn: [kinds][3]?wreckparts.Cut = @splat(@splat(null));

fn scatter(g: *Game, s: rules.Ship) void {
    const cut = torn[@backingInt(s.kind)][1] orelse torn[@backingInt(s.kind)][0] orelse return;
    const b = leaned(s, s.yaw);
    const big = s.spec().big;
    const side: f32 = if (g.rand() < 0.5) 1 else -1;

    if (cut.models[2].meshCount > 0) wreckparts.fling(cut.models[2], cut.mid[2], cut.half[2], s.pos, b, s.vel().scale(0.5).add(s.across().scale(side * (if (big) @as(f32, 4) else 5))).add(.{ .y = if (big) 11 else 12 }), side * (if (big) @as(f32, 0.7) else 2.6), 3);

    var room: [part_most]paint.Piece = undefined;

    for (pieces(s, 1, &room)[1..], 0..) |p, k| {
        if (big and k > 1 and k + 1 < pieces(s, 1, &room).len - 1) continue;

        const away = if (k % 2 == 0) side else -side;
        const wide: f32 = if (big) 1.8 else 0.6;

        wreckparts.fling(p.model, .{}, vec(wide * 0.6, wide * 0.5, wide), arms.placed(s.pos, b, p.at), joined(b, p.basis), s.vel().scale(0.4).add(s.across().scale(-away * (5 + 4 * g.rand()))).add(s.forward().scale((g.rand() - 0.5) * 8)).add(.{ .y = 9 + 5 * g.rand() }), away * (2 + 3 * g.rand()), 2.5);
    }
}

const Half = struct { pos: Vec3, basis: Basis };

fn broken(s: rules.Ship, b: Basis, front: bool) Half {
    const age = rules.wreck_time - s.wreck;
    const break_at = breakAt(s.spec());
    const break_wait = breakWait(s.spec());
    const part = math.clamp01((age - break_wait) / (if (s.spec().big) @as(f32, 11) else 6));
    const k = part * part * (3 - 2 * part);
    const snap = math.clamp01((age - break_wait) / 0.5);
    const lift = snap * 0.045 + k * (if (front) @as(f32, 0.62) else 0.42);
    var half = arms.tipped(b, if (front) lift else -lift);
    const roll = k * (if (front) @as(f32, 0.2) else -0.34);
    const c = @cos(roll);
    const n = @sin(roll);

    half = .{ .x = half.x.scale(c).add(half.y.scale(n)), .y = half.y.scale(c).sub(half.x.scale(n)), .z = half.z };

    const hinge = arms.placed(s.pos, b, vec(0, 0, break_at)).add(b.z.scale((if (front) @as(f32, 1) else -1) * (0.5 * snap + 3.5 * k) * (if (s.spec().big) @as(f32, 1) else 0.4))).sub(.{ .y = 1.2 * k });

    return .{ .pos = hinge.sub(half.z.scale(break_at)), .basis = half };
}

fn drawBroken(r: *gfx.Renderer, s: rules.Ship, lod: usize, b: Basis) bool {
    const halves = torn[@backingInt(s.kind)][lod] orelse torn[@backingInt(s.kind)][0] orelse return false;
    const break_at = breakAt(s.spec());
    const front = broken(s, b, true);
    const back = broken(s, b, false);

    rlgl.rlDisableBackfaceCulling();
    drawPart(r, halves.models[0], front.pos, front.basis, true);
    drawPart(r, halves.models[1], back.pos, back.basis, true);
    rlgl.rlEnableBackfaceCulling();

    if (!s.spec().big) return true;

    var room: [part_most]paint.Piece = undefined;
    const list = pieces(s, lod, &room);

    for (list[1..], 0..) |p, k| {
        if (k < 2 or k + 2 == list.len) continue;

        const half = if (p.at.z > break_at) front else back;

        drawPart(r, p.model, arms.placed(half.pos, half.basis, p.at), joined(half.basis, p.basis), true);
    }

    return true;
}

fn founder(g: *Game, s: rules.Ship, dt: f32) void {
    const sp = s.spec();
    const age = rules.wreck_time - s.wreck;
    const level = levelAt(s.pos.x, s.pos.z);
    const mid = arms.placed(s.pos, leaned(s, s.yaw), vec(0, 0, breakAt(sp)));
    const break_wait = breakWait(sp);

    if (sp.big and age >= break_wait and age - dt < break_wait) {
        boom.go(vec(mid.x, level + 4, mid.z), .{ .y = 4 }, 9);
        boom.drench(vec(mid.x, level, mid.z).add(s.across().scale(sp.beam * 0.8)), 26);
        boom.drench(vec(mid.x, level, mid.z).sub(s.across().scale(sp.beam * 0.8)), 22);
        @import("audio.zig").cue(.boom_big, mid, 2, 0.72);
        g.blastShake(mid, 14);
    }

    if (age > 14 or g.rand() > dt * (if (sp.big) @as(f32, if (assets.mobile) 7 else 18) else 7)) return;

    const spot = vec(mid.x, level + 0.3, mid.z).add(s.forward().scale((g.rand() - 0.5) * sp.length * 0.22)).add(s.across().scale((g.rand() - 0.5) * sp.beam * 1.5));

    boom.steam(spot, (if (sp.big) @as(f32, 3.2) else 1.3) * (0.7 + 0.6 * g.rand()));
}

fn drawPart(r: *gfx.Renderer, m: rl.Model, at: Vec3, b: Basis, burnt: bool) void {
    if (r.phase != .main) return r.drawModelLit(m, mesh.transform(at, b, 1));

    const tint = &m.materials[@intCast(m.materialCount - 1)].maps[0].color;
    const kept = tint.*;

    if (burnt) tint.* = soot;

    paint.draw(m, mesh.transform(at, b, 1));
    tint.* = kept;
}

fn joined(b: Basis, own: Basis) Basis {
    return .{ .x = arms.placed(.{}, b, own.x), .y = arms.placed(.{}, b, own.y), .z = arms.placed(.{}, b, own.z) };
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, alpha: f32) void {
    const shadow = r.phase == .shadow;
    var ready = shadow;

    if (r.skip) return;

    for (ships, 0..) |raw, i| {
        if (!raw.active) continue;

        const s = eased(raw, alpha);
        const k = @backingInt(s.kind);
        const sp = s.spec();
        const d = s.pos.distance(eye);

        if (d > 600 + sp.length * 33 or (shadow and (d > 110 or !gfx.inDynamic(s.pos, sp.length / 2)))) continue;

        if (!shadow and !gfx.sphereVisible(s.pos.add(.{ .y = sp.top_side * 0.3 }), sp.length * 0.56)) continue;

        const lod: usize = if (shadow) 2 else if (d < 25 + sp.length * 1.9 or @import("killcam.zig").starring(s.pos)) 0 else if (d < 75 + sp.length * 5.4) 1 else 2;
        const b = leaned(s, s.yaw);

        if (!ready) {
            paint.begin(r, eye);
            ready = true;
        }

        if (!shadow) paint.ship(rooms[k], shadeOf(i), paint.undo(s.pos, b), .{ .deck = glass_line[k], .level = levelAt(s.pos.x, s.pos.z), .wet = wet[k], .plate = plates[k] });

        if (!s.alive() and drawBroken(r, s, lod, b)) continue;

        var room: [part_most]paint.Piece = undefined;

        for (pieces(s, lod, &room)) |p| drawPart(r, p.model, arms.placed(s.pos, b, p.at), joined(b, p.basis), !s.alive());
    }
}

const far_ships = [_]struct { kind: rules.Kind, at: Vec3, yaw: f32 }{
    .{ .kind = .frigate, .at = .{ .x = 1330, .z = 520 }, .yaw = 0.9 },
    .{ .kind = .frigate, .at = .{ .x = -714, .z = 1269 }, .yaw = 1.5 },
    .{ .kind = .patrol, .at = .{ .x = -520, .z = 1190 }, .yaw = 1.4 },
    .{ .kind = .patrol, .at = .{ .x = -930, .z = 1240 }, .yaw = 0.3 },
    .{ .kind = .frigate, .at = .{ .x = 760, .z = -1080 }, .yaw = 2.2 },
};

pub fn horizon(r: *gfx.Renderer, eye: Vec3) void {
    if (assets.mobile or r.phase != .main or r.skip or terrain.current != .battle_island) return;

    var ready = false;

    for (far_ships) |f| {
        const s = rules.spawn(f.kind, f.at, f.yaw);
        const k = @backingInt(s.kind);
        const sp = s.spec();

        if (!gfx.sphereVisible(s.pos.add(.{ .y = sp.top_side * 0.3 }), sp.length * 0.56)) continue;

        if (!ready) {
            paint.begin(r, eye);
            ready = true;
        }

        const b = leaned(s, s.yaw);
        var room: [part_most]paint.Piece = undefined;

        paint.ship(rooms[k], null, paint.undo(s.pos, b), .{ .deck = glass_line[k], .level = 0, .wet = wet[k], .plate = plates[k] });

        for (pieces(s, 2, &room)) |p| drawPart(r, p.model, arms.placed(s.pos, b, p.at), joined(b, p.basis), false);
    }
}

fn white(shine: f32) [3]f32 {
    const c = worldfx.inAir(.{ 0.94, 0.98, 1 });

    return .{ c[0] * shine, c[1] * shine, c[2] * shine };
}

fn trail(g: *Game, i: usize, dt: f32) void {
    const s = &ships[i];
    const w = &wakes[i];
    const sp = s.spec();
    const level = levelAt(s.pos.x, s.pos.z);
    const quick = @abs(s.ahead);
    const f = s.forward();
    const stern = vec(s.pos.x, level + 0.12, s.pos.z).sub(f.scale(sp.length * 0.42 * std.math.sign(s.ahead + 0.01)));
    const last = w.points[(w.next + wake_count - 1) % wake_count];
    const space = (if (sp.big) @as(f32, 11.7) else 5) * (1 + 0.7 * quick / sp.top);

    if (s.alive() and quick > 0.8 and stern.sub(last.at).flatLength() > space) {
        w.points[w.next] = .{ .at = stern, .way = f, .born = clock, .strength = math.clamp01(quick / sp.top * 1.25), .along = last.along + stern.sub(last.at).flatLength() };
        w.next = (w.next + 1) % wake_count;
    }

    if (s.slam > w.slam + 0.15) burst(g, s.*, level);

    if (s.surge > 0.02 and w.surge <= 0.02) kick(g, s.*, level);

    w.slam = s.slam;
    w.surge = s.surge;
    w.run = @mod(w.run + s.ahead * dt, 4096);
    w.spray += dt * quick / sp.top * (if (g.player.pos.distance(s.pos) > spray_reach) @as(f32, 0) else if (assets.mobile) @as(f32, 54) else if (sp.big) @as(f32, 430) else 260) * (1 + 0.7 * s.surge);

    if (s.alive()) mist(g, s.*, w, level, dt);

    while (w.spray > 1) : (w.spray -= 1) {
        const hand: f32 = if (g.rand() < 0.5) 1 else -1;

        const lift = @min(1.25, quick / sp.top);
        const fore = g.rand() * g.rand();
        const big = 0.55 + sp.beam * (if (sp.big) @as(f32, 0.17) else 0.1);

        if (g.rand() < 0.3 * lift) {
            const tail = vec(s.pos.x, level + 0.15, s.pos.z).sub(f.scale(sp.length * 0.49)).add(s.across().scale(hand * sp.beam * 0.36 * g.rand()));
            const up = (2 + (if (sp.big) @as(f32, 3) else 4.5) * g.rand()) * lift;

            spatter(g, tail, s.vel().scale(0.5).add(s.across().scale(hand * g.rand() * 2.2)).add(.{ .y = up }), big * 0.85, lift);

            continue;
        }

        const at = vec(s.pos.x, level + 0.12, s.pos.z).add(f.scale(sp.length * (0.475 - 0.24 * fore))).add(s.across().scale(hand * sp.beam * (0.08 + 0.42 * @min(1, @sqrt(fore * 1.3)))));
        const out = (2.6 + 5.4 * g.rand()) * (if (sp.big) @as(f32, 1.35) else 1) * lift;
        const up = (1.6 + (if (sp.big) @as(f32, 13) else 4.8) * g.rand() * (1 - 0.6 * fore)) * lift;

        spatter(g, at, s.vel().scale(0.8).add(s.across().scale(hand * out)).add(.{ .y = up }), big, lift);
    }
}

fn spatter(g: *Game, at: Vec3, vel: Vec3, size: f32, strength: f32) void {
    const life = 0.4 + 0.5 * g.rand();

    if (g.rand() < 0.55) return fx.puff(.{ .at = at, .vel = vel, .drag = 0.7, .lift = -9.8, .life = life, .from = size * 0.03, .to = size * (0.035 + 0.03 * g.rand()), .tint = white(1), .late = white(0.85), .alpha = @min(1, 0.95 * strength), .shade = 0, .cell = .streak, .axial = 0.006 });

    const to = size * (0.5 + 0.65 * g.rand());

    fx.puff(.{ .at = at.add(.{ .y = to * 0.3 }), .vel = vel, .drag = 0.5, .lift = -9, .life = life * 0.75, .from = to * 0.3, .to = to, .tint = white(1), .late = white(0.95), .alpha = @min(0.85, 0.75 * strength), .shade = 0, .cell = .splash, .turn = 1.4 * (g.rand() - 0.5) });
}

fn mist(g: *Game, s: rules.Ship, w: *Wake, level: f32, dt: f32) void {
    const sp = s.spec();
    const quick = math.clamp01((@abs(s.ahead) / sp.top - 0.35) / 0.65);

    if (quick <= 0 or g.player.pos.distance(s.pos) > spray_reach * 0.6) return;

    w.mist += dt * (if (assets.mobile) @as(f32, 5) else 30) * (quick + 0.6 * s.surge + s.slam);

    while (w.mist > 1) : (w.mist -= 1) {
        const hand: f32 = if (g.rand() < 0.5) 1 else -1;
        const fore = 0.44 - 0.22 * g.rand();
        const at = vec(s.pos.x, level + sp.beam * 0.12, s.pos.z).add(s.forward().scale(sp.length * fore)).add(s.across().scale(hand * sp.beam * (0.2 + 0.3 * g.rand())));
        const out = s.across().scale(hand * (1 + 3 * g.rand()) * quick);
        const size = sp.beam * (0.26 + 0.24 * g.rand()) * 0.6;

        const soft = g.rand() < 0.35;

        fx.puff(.{ .at = at, .vel = s.vel().scale(0.72).add(out).add(.{ .y = (if (sp.big) @as(f32, 6) else 3) * (0.5 + 0.7 * g.rand()) * quick }), .drag = 0.9, .lift = -3.4, .life = 0.35 + 0.35 * g.rand(), .from = size * 0.4, .to = size * 1.5, .tint = white(1), .late = white(0.97), .alpha = (if (soft) @as(f32, 0.14) else 0.6) * quick, .shade = if (soft) 0.12 else 0, .cell = if (soft) .puff_d else .splash, .turn = if (soft) g.rand() * 6 else 1.4 * (g.rand() - 0.5), .blow = 0.4 });
    }
}

fn kick(g: *Game, s: rules.Ship, level: f32) void {
    const sp = s.spec();
    const stern = vec(s.pos.x, level + 0.1, s.pos.z).sub(s.forward().scale(sp.length * 0.48));

    for (0..if (assets.mobile) 14 else 46) |_| {
        const out = s.across().scale((g.rand() - 0.5) * (5 + sp.beam));
        const at = stern.add(s.across().scale((g.rand() - 0.5) * sp.beam * 0.7));

        spatter(g, at, s.vel().scale(0.25 + 0.3 * g.rand()).add(out).add(.{ .y = (4 + 7 * g.rand()) * (if (sp.big) @as(f32, 1.35) else 1) }), 0.9 + sp.beam * 0.2, 1);
    }
}

fn burst(g: *Game, s: rules.Ship, level: f32) void {
    const sp = s.spec();
    const f = s.forward();
    const quick = math.clamp01(@abs(s.ahead) / sp.top);
    const size = 0.7 + sp.beam * 0.16;

    for (0..if (assets.mobile) 20 else 72) |n| {
        const hand: f32 = if (n % 2 == 0) 1 else -1;
        const fore = g.rand();
        const at = vec(s.pos.x, level + 0.2, s.pos.z).add(f.scale(sp.length * (0.46 - 0.2 * fore))).add(s.across().scale(hand * sp.beam * (0.16 + 0.34 * fore)));
        const out = s.across().scale(hand * (3 + 4 * g.rand() + sp.beam * 0.25));

        spatter(g, at, s.vel().scale(0.6).add(out).add(.{ .y = (3 + 5.5 * g.rand()) * (0.6 + s.slam * 0.6) + sp.beam * 0.3 * g.rand() }), size * 1.25, 0.5 + 0.7 * quick);
    }
}

fn edge(at: Vec3, side: Vec3, half: f32, along: f32, alpha: f32, eye: Vec3) foam.Side {
    const up = 0.05 + @min(0.8, at.distance(eye) * 0.0011);

    return .{ .left = at.add(side.scale(half)).add(.{ .y = up }), .right = at.sub(side.scale(half)).add(.{ .y = up }), .along = along, .alpha = alpha };
}

fn pool(i: usize, eye: Vec3) void {
    const s = ships[i];
    const sp = s.spec();
    const d = s.pos.distance(eye);

    if (!s.active or d > shade_reach + sp.length or !gfx.sphereVisible(s.pos, sp.length)) return;

    const level = levelAt(s.pos.x, s.pos.z);
    const yawed = Basis.yawed(s.yaw);
    const toward = local(yawed, sun);
    const slide = vec(toward.x, 0, toward.z).scale(-1 / @max(0.16, sun.y));
    const tall = sp.top_side * 0.95;
    const low = vec(@min(0, slide.x * tall) - sp.beam * 0.5 - 2.5, 0, @min(0, slide.z * tall) - sp.length * 0.5 - 2.5);
    const high = vec(@max(0, slide.x * tall) + sp.beam * 0.5 + 2.5, 0, @max(0, slide.z * tall) + sp.length * 0.5 + 2.5);
    const mid = arms.placed(vec(s.pos.x, level + 0.03 + @min(0.7, d * 0.001), s.pos.z), yawed, low.add(high).scale(0.5));
    var at = mesh.transform(mid, .{ .x = yawed.x.scale(high.x - low.x), .y = yawed.y, .z = yawed.z.scale(high.z - low.z) }, 1);

    at.m15 = 1;
    paint.pool(shadeOf(i), at, paint.undo(s.pos, leaned(s, s.yaw)), .{ sp.beam * 0.44, sp.length * 0.48 }, worldfx.inAir(.{ 0.015, 0.07, 0.115 }), if (sp.big) 4.5 else 1.8);
}

pub fn surface(eye: Vec3) void {
    if (eye.y < levelAt(eye.x, eye.z)) return;

    for (0..count) |i| pool(i, eye);

    if (!foam.begin()) return;

    defer foam.end();
    @import("carwake.zig").surface(eye);

    if (seat) |i| {
        const s = ships[i];

        wash.surface(eye, levelAt(s.pos.x, s.pos.z), math.clamp01(@abs(s.ahead) / s.spec().top), nearSea(s));
    }

    for (ships, wakes) |s, w| {
        if (!s.active or s.pos.distance(eye) > foam_reach) continue;

        const sp = s.spec();
        const beam = sp.beam;
        const level = levelAt(s.pos.x, s.pos.z);
        const near_by = 1 - s.pos.distance(eye) / foam_reach;
        const power = math.clamp01(@abs(s.ahead) / sp.top * 1.25);
        const scale = 1 / (beam * 2.6);
        var past: ?[3]foam.Side = null;

        for (0..wake_count + 1) |n| {
            const newest = w.points[(w.next + wake_count - 1) % wake_count];
            const f = s.forward();
            const stern = vec(s.pos.x, level, s.pos.z).sub(f.scale(sp.length * 0.4));
            const p = if (n < wake_count) w.points[(w.next + n) % wake_count] else Ripple{ .at = stern, .way = f, .born = clock, .strength = power, .along = newest.along + stern.sub(newest.at).flatLength() };
            const age = clock - p.born;

            if (age > wake_life) {
                past = null;

                continue;
            }

            const k = age / wake_life;
            const side = p.way.cross(math.up).normalize();
            const at = vec(p.at.x, level, p.at.z);
            const out = beam * 0.42 + (3.5 + beam * 2.4) * (1 - @exp(-age * 0.42)) + age * 0.5;
            const rows = [3]foam.Side{
                edge(at, side, beam * (0.52 + 1.1 * k), p.along * scale, p.strength * near_by * std.math.pow(f32, 1 - k, 1.6), eye),
                edge(at.add(side.scale(out)), side, beam * 0.16 + age * 0.3, p.along * scale * 1.4, 0.75 * p.strength * near_by * (1 - k) * @min(1, 0.35 + age), eye),
                edge(at.sub(side.scale(out)), side, beam * 0.16 + age * 0.3, p.along * scale * 1.4 + 0.37, 0.75 * p.strength * near_by * (1 - k) * @min(1, 0.35 + age), eye),
            };

            if (past) |old| if (p.at.distance(eye) < foam_reach and rows[0].along - old[0].along < sp.length * scale) {
                for (old, rows) |a, b| foam.strip(a, b);
            };

            past = rows;
        }

        const f = s.forward();
        const r = s.across();
        const rest: f32 = if (s.alive()) 0.22 else 0.7 * math.clamp01(1.4 - (rules.wreck_time - s.wreck) / 12);
        const strong = @max(rest, power);

        for ([_]f32{ 1, -1 }) |hand| {
            var old: ?foam.Side = null;

            for (0..8) |n| {
                const q = @as(f32, @floatFromInt(n)) / 7;
                const z = 0.47 - 0.89 * q;
                const wide = beam * 0.5 * @min(1, @sqrt(q * 2.6));
                const reach = beam * (0.08 + (0.14 + 0.38 * q) * strong);
                const at = vec(s.pos.x, level, s.pos.z).add(f.scale(z * sp.length)).add(r.scale(hand * (wide + reach * 0.45)));
                var now = edge(at, r.scale(hand), reach, (w.run * 0.35 - z * sp.length) * scale * 1.6, 0.98 * strong * near_by * @min(1, q * 9) * math.clamp01((1 - q) * 2.6), eye);

                now.right.y += power * beam * 0.26 * @exp(-q * 4);

                if (old) |a| foam.strip(a, now);

                old = now;
            }

            if (power < 0.05) continue;

            old = null;

            for (0..9) |n| {
                const q = @as(f32, @floatFromInt(n)) / 8;
                const z = 0.45 - 0.62 * q;
                const wide = beam * 0.5 * @min(1, @sqrt(q * 2.6 + 0.02));
                const arch = @sin(@min(1, q * 1.25) * std.math.pi) * power * (1 + 0.35 * s.surge);
                const foot = vec(s.pos.x, level + 0.03, s.pos.z).add(f.scale(z * sp.length)).add(r.scale(hand * wide));
                const lip = foot.add(r.scale(hand * beam * (0.1 + 0.42 * q + 0.16 * arch))).add(.{ .y = beam * (if (sp.big) @as(f32, 0.52) else 0.38) * arch });
                const now: foam.Side = .{ .left = foot, .right = lip, .along = (w.run * 0.8 - z * sp.length) * scale * 1.8, .alpha = 0.9 * arch * near_by };

                if (old) |a| foam.strip(a, now);

                old = now;
            }

            old = null;

            for (0..9) |n| {
                const q = @as(f32, @floatFromInt(n)) / 8;
                const z = 0.475 - 0.7 * q;
                const out = beam * (0.5 * @min(1, @sqrt(q * 2.9)) + 0.05 + 0.95 * q * q);
                const half = beam * (0.1 + 0.26 * q);
                const at = vec(s.pos.x, level, s.pos.z).add(f.scale(z * sp.length)).add(r.scale(hand * (out + half * 0.5)));
                var now = edge(at, r.scale(hand), half, (w.run * 0.5 - z * sp.length) * scale * 1.3, 0.95 * power * near_by * @min(1, q * 10 + 0.35) * (1 - q), eye);

                now.right.y += power * beam * 0.16 * @exp(-q * 4);

                if (old) |a| foam.strip(a, now);

                old = now;
            }
        }
    }
}

pub fn effects(eye: Vec3) void {
    @import("carwake.zig").effects(eye);
    for (shells) |q| {
        if (!q.active) continue;

        const d = q.pos.distance(eye);

        fx.streak(q.pos, q.vel.scale(0.03), @max(0.24, d * 0.0018), .{ 1, 0.72, 0.36 }, 1);
        fx.light(q.pos, @max(0.7, d * 0.004), .{ 1, 0.6, 0.25 }, 0.8);
    }

    for (flaks) |q| {
        if (!q.active) continue;

        fx.streak(q.pos, q.vel.scale(0.012), @max(0.1, q.pos.distance(eye) * 0.0012), .{ 1, 0.85, 0.5 }, 0.95);
    }
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    var buf: [96]u8 = undefined;

    if (prompt(g)) {
        const s = ships[nearest(g).?];
        const key: [:0]const u8 = if (touch.shown) "" else @import("binds.zig").key(.foot_enter, @import("theme.zig").pad_live);
        const msg = std.fmt.bufPrintSentinel(&buf, "{s}{s}Sail {s}", .{ key, if (key.len > 0) "  " else "", s.spec().name }, 0) catch return;
        const wide = ui.width(font, msg, 22 * u);

        ui.card((w - wide) / 2 - 14 * u, h * 0.62 - 9 * u, wide + 28 * u, 40 * u, 1);
        ui.text(font, msg, (w - wide) / 2, h * 0.62, 22 * u, ui.white);
    }

    const i = seat orelse return;
    const s = ships[i];
    const sp = s.spec();
    const mid = ui.v2(w / 2, h / 2);

    wash.glaze(w, h);

    const pads = if (touch.shown) touch.layout(w, h) else null;
    const x = if (pads) |l| l.stick.x + l.base + 30 * u else 36 * u;
    const base = if (pads) |l| @min(l.stick.y + l.base, h - 20 * u) - 46 * u else h - 130 * u;
    const kmh = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(@abs(s.ahead) * 3.6))}, 0) catch return;

    ui.card(x - 14 * u, base - 50 * u, 312 * u, 84 * u, 1);
    ui.text(font, kmh, x, base - 40 * u, 40 * u, ui.white);
    ui.text(font, "KM/H", x, base + 6 * u, 13 * u, ui.fade(ui.white, 0.6));
    ui.text(font, sp.name, x + 84 * u, base - 38 * u, 18 * u, ui.fade(ui.white, 0.85));
    ui.bar(x + 84 * u, base - 12 * u, 200 * u, 7 * u, math.clamp01(s.hp / sp.hp), if (s.hp < sp.hp * 0.3) ui.red else amber);

    ui.bar(x + 84 * u, base + 10 * u, 200 * u, 6 * u, s.fuel, if (s.surging) ui.white else ui.blue);

    rl.DrawCircleLinesV(mid, 30 * u, ui.fade(ui.white, 0.85));
    rl.DrawCircleV(mid, 2.2 * u, ui.fade(ui.white, 0.85));

    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look = math.lookDir(g.yaw, g.pitch);

    const gaze: View = .{ .eye = eye, .forward = look, .right = .{}, .up = .{}, .muzzle = .{} };
    const aimed = ranged(gaze);

    for (sp.guns, 0..) |_, k| {
        if (sp.guns.len > 1 and !rules.bears(s, k, g.yaw)) continue;

        const a = gunNow(s, k);
        const far = if (sp.big) aimed.distance(a.root) else @min(500, reachOf(gaze));
        const fall = if (sp.big) 0.5 * shell_pull * (far / shell_speed) * (far / shell_speed) else 0;
        const p = a.root.add(a.barrel.z.scale(far)).sub(.{ .y = fall });

        if (p.sub(eye).dot(look) <= 0) continue;

        const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);

        rl.DrawLineEx(ui.v2(at.x - 9 * u, at.y), ui.v2(at.x + 9 * u, at.y), 2 * u, amber);
        rl.DrawLineEx(ui.v2(at.x, at.y - 9 * u), ui.v2(at.x, at.y + 9 * u), 2 * u, amber);
    }

    if (mark) |m| if (m.at.sub(eye).dot(look) > 0) {
        const at = rl.GetWorldToScreen(.{ .x = m.at.x, .y = m.at.y, .z = m.at.z }, cam);
        const on = m.at.sub(eye).normalize().dot(look) > mark_on;
        const ink = if (on) ui.red else amber;
        const metres = std.fmt.bufPrintSentinel(&buf, "{d} m", .{@as(u32, @intFromFloat(m.far))}, 0) catch return;

        if (arms.targetPos(g, m.who)) |p| if (p.sub(eye).dot(look) > 0) {
            const from = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
            const away = std.math.hypot(at.x - from.x, at.y - from.y);

            if (away > 16 * u) {
                const k = 1 - 13 * u / away;

                rl.DrawLineEx(from, ui.v2(from.x + (at.x - from.x) * k, from.y + (at.y - from.y) * k), 2 * u, ui.fade(ink, 0.65));
            }
        };

        rl.DrawRing(at, 10 * u, 13 * u, 0, 360, 32, ink);
        rl.DrawCircleV(at, 3 * u, ink);

        if (on) rl.DrawRing(mid, 28.5 * u, 31.5 * u, 0, 360, 40, ui.red);

        ui.text(font, metres, at.x + 20 * u, at.y - 9 * u, 18 * u, ui.white);
    };

    if (!@import("battleaa.zig").tracking() and s.lock.target != .none) if (arms.targetPos(g, s.lock.target)) |p| if (p.sub(eye).dot(look) > 0) {
        const at = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
        const box = (44 - 18 * math.clamp01(s.lock.held / rules.lock_need)) * u;

        jetarms.corners(at, box, 2.5 * u, if (s.lock.full) ui.red else amber);

        if (s.lock.full) ui.text(font, "LOCK", at.x - ui.width(font, "LOCK", 16 * u) / 2, at.y + box + 4 * u, 16 * u, ui.red);
    };

    if (arms.threatTo(.{ .ship = @intCast(i) }, s.middle())) |danger| return jetarms.warn(font, cam, s.middle(), danger, w, h, u);

    const line: [:0]const u8 = if (note_left > 0) note else if (beached > 1.2) "Aground, back off" else "";

    if (line.len > 0) {
        const wide = ui.width(font, line, 20 * u);
        const top = h * 0.2;

        ui.card((w - wide) / 2 - 14 * u, top - 9 * u, wide + 28 * u, 38 * u, 1);
        ui.text(font, line, (w - wide) / 2, top, 20 * u, amber);
    }
}
