const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const carguns = @import("carguns.zig");
const battleaa = @import("battleaa.zig");
const jetarms = @import("jetarms.zig");
const crews = @import("crews.zig");
const driving = @import("driving.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const sortie = @import("sortie.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

pub var on = false;
pub var gaze: ?[2]f32 = null;
pub var parading = false;
var shown: ?usize = null;
var next_kind: u8 = 0;
var shown_for: f32 = 0;
var clock: f32 = 0;
var said: f32 = 0;

fn nearest(g: *const Game, from: Vec3, jets: bool, ground: bool) ?Vec3 {
    var best: ?Vec3 = null;
    var near: f32 = 1e9;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == game_mod.you or battle.mates(game_mod.you, who)) continue;
        if (if (t == .jet) !jets else !ground) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const d = p.distance(from);

        if (d >= near) continue;

        near = d;
        best = p;
    }

    return best;
}

var quarry: shared.guided.Target = .none;
var kept_for: f32 = 0;
var slip: [2]f32 = .{ 0, 0 };
var slip_for: f32 = 0;

fn pick(g: *Game, from: Vec3, reach: f32, jets: bool, ground: bool, dt: f32) ?Vec3 {
    kept_for += dt;

    if (kept_for < 0.4 or (kept_for < 3 and quarry != .none)) if (arms.targetPos(g, quarry)) |p| {
        if (p.distance(from) < reach and (kept_for < 0.4 or arms.sees(from, p))) return lead(g, from, p);
    };

    if (kept_for < 0.4) return null;

    kept_for = 0;
    quarry = .none;

    var near = reach;
    var best: ?Vec3 = null;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == game_mod.you or battle.mates(game_mod.you, who)) continue;
        if (if (t == .jet) !jets else !ground) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const d = p.distance(from);

        if (d >= near or d < 14 or !arms.sees(from, p)) continue;

        near = d;
        best = p;
        quarry = t;
    }

    return lead(g, from, best orelse return null);
}

fn lead(g: *Game, from: Vec3, p: Vec3) Vec3 {
    const d = p.distance(from);

    return p.add(arms.targetVel(g, quarry).scale(@min(0.25, d / 1500)));
}

fn track(g: *Game, from: Vec3, at: Vec3, dt: f32) f32 {
    slip_for -= dt;

    if (slip_for <= 0) {
        slip_for = 0.35;
        slip = .{ (g.rand() - 0.5) * 0.03, (g.rand() - 0.5) * 0.02 };
    }

    const to = at.sub(from);
    const yaw = std.math.atan2(to.x, to.z) + slip[0];
    const pitch = std.math.atan2(to.y, to.flatLength()) + slip[1];
    const off = std.math.atan2(@sin(yaw - g.yaw), @cos(yaw - g.yaw));
    const step = dt * 3;

    g.yaw += std.math.clamp(off * 0.2, -step, step);
    g.pitch += std.math.clamp((pitch - g.pitch) * 0.2, -step, step);

    return @abs(off) + @abs(pitch - g.pitch);
}

fn look(g: *Game, from: Vec3, at: Vec3, dt: f32) f32 {
    const to = at.sub(from);
    const yaw = std.math.atan2(to.x, to.z);
    const pitch = std.math.atan2(to.y, to.flatLength());
    const off = std.math.atan2(@sin(yaw - g.yaw), @cos(yaw - g.yaw));
    const step = dt * 2.2;

    g.yaw += std.math.clamp(off, -step, step);
    g.pitch += std.math.clamp(pitch - g.pitch, -step, step);

    return @abs(off) + @abs(pitch - g.pitch);
}

fn parade(g: *Game, dt: f32) void {
    shown_for += dt;

    const k = shown orelse {
        if (shown_for < 3) return;

        shown = for (air.crafts, 0..) |c, i| {
            if (!c.active) break i;
        } else return;
        shown_for = 0;
        air.fetch(next_kind);
        air.stand(shown.?, next_kind, 0, 0, g.yaw + std.math.pi / 2.0);
        std.debug.print("PARADE {s} at {d:.1}\n", .{ air.specs[next_kind].name, clock });
        next_kind = (next_kind + 1) % @as(u8, @intCast(air.count));

        return;
    };
    const c = &air.crafts[k];
    const ahead = math.flatDir(g.yaw);
    const side = Vec3{ .x = ahead.z, .y = 0, .z = -ahead.x };

    if (shown_for < 1.8) {
        const at = g.player.pos.add(ahead.scale(21));

        return air.stand(k, c.kind, at.x, at.z, g.yaw + std.math.pi / 2.0);
    }

    c.pos = g.player.pos.add(ahead.scale(38)).add(side.scale(-24 + 16 * (shown_for - 1.8))).add(.{ .y = 11 });
    c.prev = c.pos;
    c.vel = side.scale(16);
    c.speed = 40;
    c.grounded = false;

    if (shown_for < 3.6) return;

    arms.hitJet(g, @intCast(k), 1e6);
    shown = null;
    shown_for = 0;
}

var fell_at: ?f32 = null;
var fell_read = false;
var fell_clock: f32 = 0;

pub fn fell(g: *Game, dt: f32) void {
    if (!fell_read) {
        fell_read = true;

        if (std.c.getenv("DF_FELL")) |raw| fell_at = std.fmt.parseFloat(f32, std.mem.sliceTo(raw, 0)) catch null;
    }

    const at = fell_at orelse return;

    fell_clock += dt;

    if (fell_clock < at) return;

    fell_at = null;

    const was = arms.by;

    arms.by = 0;
    defer arms.by = was;

    battle.fired(game_mod.you);

    if (air.seat) |i| arms.hitJet(g, @intCast(i), 9e4) else if (ships.seat) |i| ships.damage(g, i, 9.9e4, ships.ships[i].pos.add(ships.ships[i].across().scale(20))) else if (samtruck.seat) |i| samtruck.damage(g, i, 9e4, samtruck.trucks[i].pos.add(.{ .x = 5 })) else if (driving.seat) |i| driving.damage(g, i, 9e4, g.vehicles[i].pos.add(.{ .x = 5 }));
}

pub fn play(g: *Game, c: *game_mod.Controls, dt: f32) void {
    clock += dt;

    if (clock - said > 20) {
        said = clock;
        std.debug.print("BATTLE {d:.0}s left, place {d}, kills {d}, deaths {d}, in {s}, at {d:.0} {d:.0} {d:.0}\n", .{ battle.state.clock, battle.placing(), battle.state.kills[game_mod.you], battle.state.deaths[game_mod.you], @tagName(sortie.choice.class), g.player.pos.x, g.player.pos.y, g.player.pos.z });
    }

    c.* = .{};

    if (battle.picking()) {
        if (battle.wait() <= 0 and battle.state.ticks % 90 == 89) battle.accept();

        return;
    }

    if (@import("seatrial.zig").run(g, c)) return;
    if (parading) parade(g, dt);

    const pulse = @mod(clock, 1.2) < 0.25;

    if (gaze) |v| {
        g.yaw = v[0];
        g.pitch = v[1];

        return;
    }

    if (air.seat) |i| {
        const a = air.crafts[i];
        const low = a.pos.y - terrain.height(a.pos.x, a.pos.z);

        c.forward = 1;

        if (a.grounded or low < 90) {
            g.pitch = math.approach(g.pitch, if (a.speed > 45) 0.32 else 0, dt);

            return;
        }

        const p = pick(g, a.center(), 1600, true, true, dt) orelse nearest(g, a.pos, true, true) orelse return;
        const off = track(g, a.center(), p, dt);

        if (low < 130) g.pitch = @max(g.pitch, 0.1);

        c.fire_down = off < 0.08 and p.distance(a.pos) < 700;
        c.aim = pulse and (jetarms.locked() or battleaa.locked());
        c.trick = pulse and arms.hunted(.{ .jet = @intCast(i) });
    } else if (ships.seat) |i| {
        const from = eyeOf(g, ships.ships[i].pos.add(.{ .y = 6 }));

        c.forward = 0.6;

        const off = track(g, from, pick(g, from, 1200, true, true, dt) orelse return, dt);

        c.fire_down = off < 0.08;
        c.aim = pulse and (ships.ships[i].lock.full or battleaa.locked());
    } else if (samtruck.seat) |i| {
        const cannon = samtruck.trucks[i].kind == .battle_tank;
        const from = eyeOf(g, samtruck.trucks[i].pos.add(.{ .y = 3 }));

        const off = track(g, from, pick(g, from, if (cannon) 650 else 1500, !cannon, cannon, dt) orelse return, dt);

        c.fire_down = pulse and (if (cannon) off < 0.06 else battleaa.locked());
        c.fire_pressed = c.fire_down;
    } else if (driving.driver()) {
        const i = driving.seat.?;
        const hands = crews.chase(g, i, dt);
        const from = driving.eyeNow();

        c.forward = hands.throttle;
        c.right = hands.steer;
        c.reset = crews.jammed();

        const p = pick(g, from, 500, true, true, dt) orelse return;
        const off = track(g, from, p, dt);

        c.fire_down = off < 0.07 and p.distance(from) < 260;
        c.turret = c.fire_down;
        c.aim = pulse and (carguns.racks[i].lock.full or battleaa.locked());
    }
}

fn eyeOf(g: *const Game, fallback: Vec3) Vec3 {
    return if (arms.view(g)) |v| v.eye else fallback;
}
