const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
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

        const p = nearest(g, a.pos, true, true) orelse return;
        const off = look(g, a.center(), p, dt);

        if (low < 130) g.pitch = @max(g.pitch, 0.1);

        c.fire_down = off < 0.12;
        c.aim = pulse and off < 0.3;
    } else if (ships.seat) |i| {
        const from = ships.ships[i].pos.add(.{ .y = 6 });

        c.forward = 0.6;

        const off = look(g, from, nearest(g, from, true, true) orelse return, dt);

        c.fire_down = off < 0.1;
        c.aim = pulse and off < 0.2;
    } else if (samtruck.seat) |i| {
        const from = samtruck.trucks[i].pos.add(.{ .y = 3 });
        const off = look(g, from, nearest(g, from, true, false) orelse return, dt);

        c.fire_down = pulse and off < 0.12;
        c.fire_pressed = c.fire_down;
    } else if (driving.driver()) {
        const i = driving.seat.?;
        const hands = crews.chase(g, i, dt);
        const from = g.vehicles[i].center().add(.{ .y = 1 });

        c.forward = hands.throttle;
        c.right = hands.steer;
        c.reset = crews.jammed();

        const off = look(g, from, nearest(g, from, false, true) orelse return, dt);

        c.fire_down = off < 0.1;
        c.aim = pulse and off < 0.2;
    }
}
