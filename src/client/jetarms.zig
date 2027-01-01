const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ui = @import("ui.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const missilecam = @import("missilecam.zig");
const bombs = @import("bombs.zig");
const driving = @import("driving.zig");
const touch = @import("touch.zig");
const haptics = @import("haptics.zig");
const fx = @import("guidedfx.zig");
const worldfx = @import("fx.zig");
const jetrush = @import("jetrush.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const guided = shared.guided;
const movement = shared.movement;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const vec = math.vec;
const Game = game_mod.Game;
const Controls = game_mod.Controls;

const gun_reach: f32 = 1100;
const gun_spread: f32 = 0.009;
const lock_reach: f32 = 1900;
const lock_need: f32 = 0.7;
const lock_cone: f32 = 0.9;
const keep_cone: f32 = 0.9;
const help_cone: f32 = 0.11;
const help_bend: f32 = 0.08;
pub const at_ground: guided.Make = .{ .top = 380, .push = 260, .turn = 1.5, .fuel = 8, .view = 1.3, .reach = 3, .drop = 0.26 };
pub const at_jets: guided.Make = .{ .top = 460, .push = 320, .turn = 1.05, .fuel = 6, .view = 1.1, .reach = 6, .drop = 0.26 };
const missile_damage: f32 = 1100;
pub const flare_loads = shared.carguns.flare_loads;
const flare_burst = 5;
const flare_rearm = shared.carguns.flare_rearm;
const fuel_time: f32 = 200;
const refuel_time: f32 = 12;
const refuel_reach: f32 = 260;
const reserve: f32 = 0.36;
const flare_trail = 120;

var lock: guided.Lock = .{};
var side: f32 = 1;
var held_flare = false;
var owner: ?usize = null;
var flares_left: u8 = flare_loads;
var flare_wait: f32 = 0;
var flare_next: usize = 0;

pub var air_flares: [air.crafts.len]shared.carguns.AirFlare = @splat(.{});
pub var flares: [24]guided.Flare = @splat(.{});
pub var fired: ?usize = null;
pub var fuel: [air.crafts.len]f32 = @splat(1);

pub fn reset() void {
    lock = .{};
    owner = null;
    fired = null;
    fuel = @splat(1);
    air_flares = @splat(.{});
    flares = @splat(.{});
    flares_left = flare_loads;
    flare_wait = 0;
}

pub fn locked() bool {
    return lock.full;
}

pub fn weapons(g: *Game, i: usize, c: Controls, pressed: bool, dt: f32) void {
    const a = &air.crafts[i];

    if (owner != i) {
        owner = i;
        lock = .{};
        flares_left = flare_loads;
        flare_wait = 0;
        held_flare = c.trick;
    }

    if (c.fire_down and a.gun_cd <= 0) {
        a.gun_cd = a.spec().gun;
        haptics.play(.aircraft_gun, 1);
        cannon(g, i);
    }

    if (pressed and a.missiles > 0 and a.missile_cd <= 0) {
        haptics.play(.rocket, 0.8);
        launch(g, i);
    }

    if (c.grenade and bombs.drop(i)) haptics.play(.rocket, 0.5);

    if (c.trick and !held_flare and flares_left > 0) {
        flares_left -= 1;
        scatter(g, i);
        if (@import("battle.zig").online()) @import("net.zig").salvo(shared.net.Salvo.flare, 0, a.pos, .{});
        haptics.play(.rocket, 0.3);
    }

    held_flare = c.trick;

    if (!a.grounded) fuel[i] = @max(0, fuel[i] - dt * fuelRate(a.*));

    if (fuel[i] <= 0) glide(a, dt);

    if (flares_left < flare_loads) {
        flare_wait += dt;

        if (flare_wait > flare_rearm) {
            flare_wait = 0;
            flares_left += 1;
        }
    } else flare_wait = 0;

    if (a.missiles < a.spec().missiles) {
        a.reload += dt;

        if (a.reload > 7) {
            a.reload = 0;
            a.missiles += 1;
        }
    }
}

fn glide(a: *air.Craft, dt: f32) void {
    a.throttle = 0;

    if (a.grounded) return;

    const stall = a.spec().stall;
    const most = std.math.clamp((a.speed - stall * 1.15) / stall * 0.8, -0.16, 0.5);

    a.pitch = @min(a.pitch, @max(most, a.pitch - dt * 2.4));
}

fn fuelRate(a: air.Craft) f32 {
    return (0.35 + 0.65 * a.throttle) / fuel_time;
}

fn launch(g: *const Game, i: usize) void {
    const a = &air.crafts[i];
    const b = a.basis();
    const from = a.center().sub(b.y.scale(1.1)).add(b.x.scale(side * a.spec().radius * 0.3));
    const target: guided.Target = if (lock.full) lock.target else .none;
    const jet = target == .jet or target == .none;
    const push = if (target == .none) a.forward().scale(a.speed + 12) else a.vel.add(b.z.scale(6)).sub(b.y.scale(5));
    const m = guided.launchMade(if (jet) .air else .surface, if (jet) at_jets else at_ground, from, push, game_mod.you, target);

    fired = arms.launchAs(m, missile_damage, .{ .jet = @intCast(i) }) orelse return;
    arms.shots[fired.?].kind = .air;
    arms.shots[fired.?].met = true;
    railDust(a.*, from);
    arms.kick(0.5);

    if (target != .none) missilecam.start(g, fired.?, .aim);

    side = -side;
    a.missiles -= 1;
    a.missile_cd = 0.6;
}

pub fn scatter(g: *Game, index: usize) void {
    const a = air.crafts[index];
    air_flares[index].drop(a.center(), a.vel);
    const b = a.basis();

    for (0..flare_burst) |k| {
        const out = (@as(f32, @floatFromInt(k)) - (flare_burst - 1) / 2) * 11;

        fx.cut(flare_trail + flare_next);
        flares[flare_next] = guided.dropFlare(a.center().sub(b.z.scale(a.spec().radius * 0.8)), a.vel.scale(0.78).add(b.x.scale(out * 1.35)).add(b.y.scale(7 - 9 * g.rand())));
        flare_next = (flare_next + 1) % flares.len;
    }
}

pub fn step(dt: f32) void {
    jetrush.step(dt);

    for (air.crafts, &fuel, &air_flares) |a, *f, *decoy| {
        if (a.active) decoy.step(dt) else decoy.* = .{};
        if (!a.active) f.* = 1 else if (a.grounded and a.speed < 8 and atBase(a.pos)) f.* = @min(1, f.* + dt / refuel_time);
    }

    for (&flares, 0..) |*f, i| {
        if (!f.active) continue;

        guided.flareStep(f, dt);

        if (f.active) fx.feed(flare_trail + i, .flare, f.pos, f.vel.scale(0.12), math.clamp01(f.life * 1.4)) else fx.cut(flare_trail + i);
    }
}

fn atBase(p: Vec3) bool {
    const m = shared.maps.battle.current() orelse return true;
    if (m.runway) |r| {
        const offset = p.sub(vec(r.x, r.y, r.z));
        const along = math.flatDir(r.yaw);
        if (@abs(offset.dot(along)) <= r.length * 0.5 + 14 and
            @abs(offset.dot(along.cross(math.up))) <= r.width * 0.5 + 12) return true;
    }
    const spots = m.jets;

    return spots.len == 0 or p.sub(.{ .x = spots[0].x, .z = spots[0].z }).flatLength() < refuel_reach;
}

pub fn returnRunway() ?shared.maps.battle.Runway {
    const i = air.seat orelse return null;
    if (fuel[i] >= reserve) return null;
    const m = shared.maps.battle.current() orelse return null;
    return m.runway;
}

pub fn effects(eye: Vec3) void {
    jetrush.draw(eye, air.shown_alpha);

    for (flares, 0..) |f, i| {
        if (!f.active) continue;

        const d = f.pos.sub(eye).length();
        const flick = fx.flicker(@floatFromInt(i));
        const k = math.clamp01(f.life * 2) * (0.8 + 0.2 * flick);

        fx.light(f.pos, @max(2.2, d * 0.009) * (0.85 + 0.3 * flick), .{ 1, 0.5, 0.2 }, 0.34 * k);
        fx.light(f.pos, @max(0.9, d * 0.0042), .{ 1, 0.78, 0.46 }, 0.8 * k);
        fx.light(f.pos, @max(0.38, d * 0.002), .{ 1, 0.98, 0.92 }, k);
        fx.streak(f.pos.sub(f.vel.scale(0.022)), f.vel.scale(0.024), 0.16, .{ 1, 0.8, 0.5 }, 0.7 * k);
    }
}

pub fn burst(g: *Game, i: usize, line: Vec3) void {
    const a = air.crafts[i];
    const fwd = a.forward();
    const dir = if (line.dot(fwd) > 0.99) line else fwd.lerp(line, 0.3).normalize();

    round(g, a.center().add(a.basis().z.scale(a.spec().radius * 0.7)), dir, gun_reach, i);
}

pub fn loose(i: usize, by: u8, at: guided.Target) bool {
    const a = &air.crafts[i];
    const b = a.basis();
    const jet = at == .jet;
    const from = a.center().sub(b.y.scale(1.1)).add(b.x.scale(side * a.spec().radius * 0.3));
    const m = guided.launchMade(if (jet) .air else .surface, if (jet) at_jets else at_ground, from, a.vel.add(b.z.scale(25)).sub(b.y.scale(5)), by, at);

    const k = arms.launchAs(m, missile_damage, .{ .jet = @intCast(i) }) orelse return false;

    arms.shots[k].kind = .air;
    arms.shots[k].met = true;

    if (from.distance(air.view_eye) < 650) railDust(a.*, from);
    side = -side;
    a.missiles -= 1;
    a.missile_cd = 0.6;

    return true;
}

pub fn railDust(a: air.Craft, from: Vec3) void {
    const b = a.basis();
    for ([_]f32{ 0.4, 1.2, 2.1 }, 0..) |back, i| {
        const k: f32 = @floatFromInt(i);
        fx.puff(.{
            .at = from.sub(b.z.scale(back)),
            .vel = a.vel.scale(0.8).sub(b.y.scale(5 + k * 2)),
            .life = 0.26 + k * 0.11,
            .from = 0.38 + k * 0.16,
            .to = 2.1 + k * 0.65,
            .tint = .{ 0.93, 0.91, 0.87 },
            .late = .{ 0.77, 0.8, 0.84 },
            .alpha = 0.61,
            .shade = 0.62,
            .cell = @fromBackingInt(@as(u8, @intCast(i))),
            .turn = k * 2.4,
            .spin = k - 0.6,
        });
    }
}

pub fn mark(g: *const Game) ?Vec3 {
    return switch (lock.target) {
        .none, .point => null,
        else => arms.targetPos(g, lock.target),
    };
}

fn bent(g: *const Game, a: air.Craft) Vec3 {
    const fwd = a.forward();
    const to = (mark(g) orelse return fwd).sub(a.center().add(a.basis().z.scale(a.spec().radius * 0.7)));

    if (to.length() > gun_reach * 1.1 or guided.angle(fwd, to) > help_cone) return fwd;

    return guided.turned(fwd, to.normalize(), help_bend);
}

fn cannon(g: *Game, i: usize) void {
    const a = air.crafts[i];
    const dir = bent(g, a).add(vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).scale(gun_spread)).normalize();

    round(g, a.center().add(a.basis().z.scale(a.spec().radius * 0.7)), dir, gun_reach, i);
}

pub fn round(g: *Game, from: Vec3, dir: Vec3, far: f32, own: ?usize) void {
    roundPowered(g, from, dir, far, own, 1);
}

pub fn roundPowered(g: *Game, from: Vec3, dir: Vec3, far: f32, own: ?usize, power: f32) void {
    @import("battle.zig").fired(arms.by);

    var t = far;
    var wall = false;

    if (arms.hits(from, dir, t)) |h| {
        t = h.t;
        wall = true;
    }

    var bot: ?usize = null;

    for (g.bots.items, 0..) |b, k| {
        if (!b.alive()) continue;

        if (b.riding or k == arms.by) continue;

        t = shared.geom.raySphere(from, dir, t, b.body.pos.add(.{ .y = 1 }), 0.9) orelse continue;
        bot = k;
    }

    var me = false;

    if (arms.by != game_mod.you and g.dead <= 0 and !arms.riding() and !air.flying() and !driving.driving()) if (shared.geom.raySphere(from, dir, t, g.player.center(), 0.9)) |d| {
        t = d;
        me = true;
    };

    const car = driving.hitVehicle(g, from, dir, t);

    if (car) |h| t = h.t;

    const jet = air.hitCraft(from, dir, t, own);

    if (jet) |h| t = h.t;

    const armed = arms.ray(from, dir, t);

    if (armed) |h| t = h.t;

    const end = from.add(dir.scale(t));
    const sea = arms.waterOn(from, end);

    g.tracers.spawn(.{ .from = from, .to = sea orelse end, .life = 0.09 });
    if (arms.by == game_mod.you) @import("battleonline.zig").trace(from, sea orelse end);

    if (sea) |at| return splashUp(g, at);

    if (armed) |h| {
        arms.shot(g, h, 40 * power, from);
    } else if (jet) |h| {
        arms.hitJet(g, @intCast(h.index), 30 * power);

        if (arms.by == game_mod.you) g.hit_marker = 0.12;
    } else if (car) |h| {
        driving.damage(g, h.index, 40 * power, end);
    } else if (bot) |k| {
        if (arms.by == game_mod.you) g.damageBot(k, 34 * power, end, false) else g.botHurtBot(k, 34 * power, arms.by);

        return;
    } else if (me) {
        g.hit_by = arms.by;
        g.hurt(11 * power, from);

        return;
    } else if (!wall) return;

    if (armed != null or jet != null or car != null) fx.spark(end, .{}) else kick(g, end);
}

fn kick(g: *Game, at: Vec3) void {
    const c = worldfx.inAir(worldfx.dustColor());
    const tint = [3]f32{ c[0] / 255 * 0.72, c[1] / 255 * 0.72, c[2] / 255 * 0.72 };

    g.impacts.spawn(.{ .pos = at, .life = 1.6, .seed = g.rand() });

    for (0..2) |k| {
        const f: f32 = @floatFromInt(k);

        fx.puff(.{ .at = at, .vel = vec((g.rand() - 0.5) * 3, 7 + 9 * g.rand() - f * 4, (g.rand() - 0.5) * 3), .drag = 2.4, .lift = -4, .life = 0.7 + 0.6 * g.rand(), .from = 0.3, .to = 1.6 + g.rand() + f, .tint = tint, .late = tint, .alpha = 0.8, .shade = 0.6, .cell = .puff_b, .turn = g.rand() * 6, .spin = g.rand() - 0.5 });
    }
}

fn splashUp(g: *Game, at: Vec3) void {
    fx.puff(.{ .at = at, .vel = vec(0, 9 + 5 * g.rand(), 0), .drag = 1.4, .lift = -14, .life = 0.8, .from = 0.25, .to = 1.5, .tint = .{ 0.95, 0.98, 1 }, .late = .{ 0.88, 0.93, 0.96 }, .alpha = 0.85, .shade = 0.4, .cell = .puff_b, .turn = g.rand() * 6 });
}

pub fn buildingAhead(from: Vec3, dir: Vec3) ?Vec3 {
    const h = movement.raycast(shared.world.pieces, from, dir, lock_reach) orelse return null;
    const at = from.add(dir.scale(h.t));

    return if (@abs(h.normal.y) < 0.95 and at.y > terrain.height(at.x, at.z) + 1.5 or at.y > terrain.height(at.x, at.z) + 3) at else null;
}

pub fn aim(g: *Game, i: usize, dt: f32) void {
    const a = air.crafts[i];
    const from = a.center();
    const fwd = a.forward();
    var best: ?guided.Target = null;
    var score = lock_cone;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);

        if (guided.same(t, .{ .jet = @intCast(i) })) continue;
        if (@import("battle.zig").active() and t == .jet and !air.crafts[t.jet].grounded) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const to = p.sub(from);
        const d = to.length();

        if (d > lock_reach or d < 12) continue;

        const near = to.dot(fwd) / d + (if (guided.same(t, lock.target)) @as(f32, 0.02) else 0);

        if (near > score) {
            score = near;
            best = t;
        }
    }

    if (best) |t| if (!arms.sees(from, arms.targetPos(g, t).?)) {
        best = null;
    };

    if (best == null) best = building(from, fwd);

    guided.lockStep(&lock, best, lock_need, dt);
}

fn building(from: Vec3, fwd: Vec3) ?guided.Target {
    if (lock.target == .point) {
        const to = lock.target.point.sub(from);

        if (to.length() > 60 and to.normalize().dot(fwd) > keep_cone + 0.07) return lock.target;
    }

    return if (buildingAhead(from, fwd)) |p| .{ .point = p } else null;
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D, x: f32, base: f32, u: f32) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const i = air.seat orelse return;
    const a = air.crafts[i];
    const amber = ui.rgba(255, 196, 90, 255);

    const gas = fuel[i];
    const low = gas < reserve;
    const refueling = gas < 0.99 and a.grounded and a.speed < 8 and atBase(a.pos);

    ui.text(font, "FUEL", x + 150 * u, base + 3 * u, 12 * u, if (low) ui.red else ui.fade(ui.white, 0.6));
    ui.bar(x + 184 * u, base + 5 * u, 88 * u, 6 * u, fuel[i], if (low) ui.red else amber);

    if (low or refueling) recovery(font, cam, a, gas, w, h, u);

    if (!low and !refueling and a.grounded and a.speed < a.spec().stall and gas > 0) {
        var line_buf: [64]u8 = undefined;
        const gas_key = @import("binds.zig").bare(.plane_fast, @import("theme.zig").pad_live);
        const line: [:0]const u8 = if (touch.shown) "Push the throttle up to take off" else std.fmt.bufPrintSentinel(&line_buf, "Hold {s} to take off", .{gas_key}, 0) catch "";
        const long = ui.width(font, line, 26 * u);

        ui.card((w - long) / 2 - 18 * u, h * 0.19 - 11 * u, long + 36 * u, 48 * u, 1);
        ui.text(font, line, (w - long) / 2, h * 0.19, 26 * u, ui.white);
    }

    bombs.marker(g, cam, u);

    const fwd = a.forward();
    const ahead = a.center().add(fwd.scale(400));
    const eye = vec(cam.position.x, cam.position.y, cam.position.z);
    const look = vec(cam.target.x, cam.target.y, cam.target.z).sub(eye);
    const ready = ui.rgba(120, 246, 168, 255);

    if (ahead.sub(eye).dot(look) > 0) {
        const nose = rl.GetWorldToScreen(.{ .x = ahead.x, .y = ahead.y, .z = ahead.z }, cam);
        rl.DrawCircleLinesV(nose, 8 * u, ui.fade(ui.white, 0.86));
        rl.DrawLineEx(ui.v2(nose.x - 17 * u, nose.y), ui.v2(nose.x - 10 * u, nose.y), 1.8 * u, ui.white);
        rl.DrawLineEx(ui.v2(nose.x + 10 * u, nose.y), ui.v2(nose.x + 17 * u, nose.y), 1.8 * u, ui.white);
        rl.DrawCircleV(nose, 1.8 * u, ui.white);
    }

    if (!@import("battleaa.zig").tracking() and lock.target != .none) if (arms.targetPos(g, lock.target)) |p| {
        if (p.sub(eye).dot(look) > 0) {
            const s = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
            if (s.x > 12 * u and s.x < w - 12 * u and s.y > 0 and s.y < h) {
                const progress = math.clamp01(lock.held / lock_need);
                const box = (42 - 16 * progress) * u;
                const ink = if (lock.full) ready else amber;
                const caption = if (lock.full) "MSL LOCK" else "MSL ACQUIRE";
                corners(s, box, 2.5 * u, ink);
                ui.text(font, caption, s.x - ui.width(font, caption, 16 * u) / 2, s.y + box + 6 * u, 16 * u, ink);
                if (!lock.full) ui.bar(s.x - box, s.y - box - 7 * u, box * 2, 3 * u, progress, ink);

                const muzzle = a.center().add(fwd.scale(a.spec().radius * 0.7));
                const range = p.distance(muzzle);
                if (lock.target == .jet and range < gun_reach) {
                    // Battle cannon rounds are hitscan. Show the actual assisted line.
                    const gun = bent(g, a);
                    const trace = muzzle.add(gun.scale(range));
                    const pip = rl.GetWorldToScreen(.{ .x = trace.x, .y = trace.y, .z = trace.z }, cam);
                    const radius = air.crafts[lock.target.jet].spec().radius * 0.40;
                    const gun_ink = if (shared.geom.raySphere(muzzle, gun, gun_reach, p, radius) != null) ready else ui.white;
                    rl.DrawPolyLines(pip, 4, 7 * u, 0, gun_ink);
                    ui.text(font, "GUN", pip.x + 10 * u, pip.y - 7 * u, 13 * u, gun_ink);
                }
            }
        }
    };

    warning(font, cam, i, w, h, u);
}

fn recovery(font: rl.Font, cam: rl.Camera3D, a: air.Craft, gas: f32, w: f32, h: f32, u: f32) void {
    const amber = ui.rgba(255, 196, 90, 255);
    const parked = a.grounded and atBase(a.pos);
    const runway = returnRunway();
    const at = if (runway) |r| vec(r.x, r.y + 1, r.z) else a.pos;
    const offset = at.sub(a.pos);
    const distance: u32 = @intFromFloat(@round(offset.flatLength()));
    const turn = std.math.atan2(offset.x, offset.z) * std.math.deg_per_rad;
    const heading: u32 = @as(u32, @intFromFloat(@round(@mod(turn, 360)))) % 360;
    var buf: [96]u8 = undefined;
    const label = text: {
        if (parked) break :text if (a.speed < 8) "REFUELING" else "STOP TO REFUEL";
        if (runway == null) break :text if (gas == 0) "FUEL EMPTY  /  GLIDE DOWN" else "LOW FUEL";
        if (gas == 0) break :text std.fmt.bufPrintSentinel(&buf, "FUEL EMPTY  /  RUNWAY HDG {d:0>3}  {d} m", .{ heading, distance }, 0) catch return;
        const remaining: u32 = @intFromFloat(@ceil(gas / fuelRate(a)));
        break :text std.fmt.bufPrintSentinel(&buf, "LOW FUEL {d}s  /  RUNWAY HDG {d:0>3}  {d} m", .{ remaining, heading, distance }, 0) catch return;
    };
    const y = h * 0.12;
    const size = 22 * u;
    const wide = ui.width(font, label, size);
    ui.card((w - wide) / 2 - 14 * u, y - 8 * u, wide + 28 * u, 38 * u, 1);
    ui.text(font, label, (w - wide) / 2, y, size, if (parked) ui.white else if (gas < 0.16) ui.red else amber);

    if (runway == null or parked) return;
    const eye = vec(cam.position.x, cam.position.y, cam.position.z);
    const ahead = vec(cam.target.x, cam.target.y, cam.target.z).sub(eye);
    if (at.sub(eye).dot(ahead) <= 0) return;
    const p = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);
    if (p.x < w * 0.12 or p.x > w * 0.88 or p.y < h * 0.22 or p.y > h * 0.80) return;
    corners(p, 12 * u, 2 * u, amber);
    ui.text(font, "RUNWAY", p.x - ui.width(font, "RUNWAY", 16 * u) / 2, p.y + 15 * u, 16 * u, amber);
}

pub fn corners(s: rl.Vector2, box: f32, thick: f32, ink: rl.Color) void {
    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sy| {
            const at = ui.v2(s.x + sx * box, s.y + sy * box);

            rl.DrawLineEx(at, ui.v2(at.x - sx * box * 0.55, at.y), thick, ink);
            rl.DrawLineEx(at, ui.v2(at.x, at.y - sy * box * 0.55), thick, ink);
        }
    }
}

fn warning(font: rl.Font, cam: rl.Camera3D, i: usize, w: f32, h: f32, u: f32) void {
    const danger = arms.threat(i) orelse return;

    const range: f32 = if (danger.volley) 465 else 420;
    const hint: [:0]const u8 = if (danger.distance > range)
        ""
    else if (flares_left == 0 or (danger.volley and air_flares[i].decoy.active and guided.flare_life - air_flares[i].decoy.life < 0.95))
        "Turn hard"
    else if (!danger.volley)
        "Drop flares"
    else if (touch.shown or @import("theme.zig").pad_live)
        "Drop flares and turn hard"
    else
        "X  Flares  /  Turn hard";
    alert(font, cam, air.crafts[i].center(), danger, hint, w, h, u);
}

pub fn warn(font: rl.Font, cam: rl.Camera3D, at: Vec3, danger: arms.Threat, w: f32, h: f32, u: f32) void {
    alert(font, cam, at, danger, "", w, h, u);
}

fn alert(font: rl.Font, cam: rl.Camera3D, at: Vec3, danger: arms.Threat, hint: [:0]const u8, w: f32, h: f32, u: f32) void {
    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look = (Vec3{ .x = cam.target.x - eye.x, .y = cam.target.y - eye.y, .z = cam.target.z - eye.z }).normalize();
    const right = look.cross(math.up).normalize();
    const up = right.cross(look);
    const to = danger.pos.sub(at).normalize();
    const across = to.dot(right);
    const high = if (to.dot(look) < 0 and @abs(to.dot(up)) < 0.35) -@max(0.35, @abs(to.dot(up))) else to.dot(up);
    const turn = std.math.atan2(-high, across);
    const near = 1 - math.clamp01(danger.distance / 700);
    const beat = 0.5 + 0.5 * @sin(@as(f32, @floatCast(rl.GetTime())) * (6 + 8 * near));
    const mid = ui.v2(w / 2, h / 2);
    const r = (150 - 26 * near) * u;
    const half = 0.2 + 0.3 * near;
    const deg = 180.0 / std.math.pi;
    const ink = ui.fade(ui.red, 0.72 + 0.28 * beat);

    rl.DrawRing(mid, r, r + (3 + 4 * near) * u, (turn - half) * deg, (turn + half) * deg, 24, ink);

    const out = ui.v2(@cos(turn), @sin(turn));
    const tip = r + (36 + 5 * beat) * u;
    const foot = r + 13 * u;

    rl.DrawTriangle(ui.v2(mid.x + out.x * tip, mid.y + out.y * tip), ui.v2(mid.x + out.x * foot + out.y * 9 * u, mid.y + out.y * foot - out.x * 9 * u), ui.v2(mid.x + out.x * foot - out.y * 9 * u, mid.y + out.y * foot + out.x * 9 * u), ink);

    if (danger.pos.sub(eye).dot(look) > 0) {
        const s = rl.GetWorldToScreen(.{ .x = danger.pos.x, .y = danger.pos.y, .z = danger.pos.z }, cam);

        if (s.x > 0 and s.x < w and s.y > 0 and s.y < h) corners(s, (15 + 9 * near) * u, 2 * u, ink);
    }

    var buf: [96]u8 = undefined;
    const metres = @as(u32, @intFromFloat(danger.distance / 10)) * 10;
    const name = if (@import("battle.zig").active() and danger.owner < shared.net.max_slots) @import("net.zig").slotName(danger.owner) else "";
    const text = if (danger.count > 1)
        std.fmt.bufPrintSentinel(&buf, "{d} missiles  /  {d} m", .{ danger.count, metres }, 0) catch return
    else if (name.len > 0)
        std.fmt.bufPrintSentinel(&buf, "Missile from {s}  /  {d} m", .{ name, metres }, 0) catch return
    else
        std.fmt.bufPrintSentinel(&buf, "Missile {d} m", .{metres}, 0) catch return;
    const wide = @max(ui.width(font, text, 22 * u), ui.width(font, hint, 16 * u));
    const top = h * 0.2;
    const tall: f32 = if (hint.len > 0) 58 else 36;

    ui.card((w - wide) / 2 - 14 * u, top - 8 * u, wide + 28 * u, tall * u, 1);
    ui.text(font, text, (w - ui.width(font, text, 22 * u)) / 2, top, 22 * u, ui.red);

    if (hint.len > 0) ui.text(font, hint, (w - ui.width(font, hint, 16 * u)) / 2, top + 26 * u, 16 * u, ui.white);
}

pub fn flaresLeft() u8 {
    return flares_left;
}
