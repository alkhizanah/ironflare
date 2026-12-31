const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const nitrofx = @import("nitrofx.zig");
const fx = @import("fx.zig");

const vehicle = shared.vehicle;
const terrain = shared.terrain;
const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;

const Seen = struct { bumps: u8 = 0, wait: f32 = 0, force: f32 = 0, axle: usize = 0 };

const reach: f32 = 70;
const quiet: f32 = 0.2;
const dip_rate: f32 = 6;
const dip_kick: f32 = 0.9;

var seen: [vehicle.count]Seen = @splat(.{});
var dip_now: f32 = 0;
var dip_was: f32 = 0;
var dip_speed: f32 = 0;

pub fn reset() void {
    @import("roost.zig").clear();
    seen = @splat(.{});
    dip_now = 0;
    dip_was = 0;
    dip_speed = 0;
}

pub fn tick(g: *Game, dt: f32) void {
    dip_was = dip_now;
    dip_speed -= (dip_rate * dip_now + 2 * dip_speed) * dip_rate * dt;
    dip_now += dip_speed * dt;

    for (&seen, &g.vehicles, 0..) |*s, *v, i| {
        if (s.wait > 0) {
            s.wait -= dt;

            if (s.wait <= 0 and v.grounded) kickUp(g, v.*, s.axle, s.force * 0.8, driving.seat == i);
        }

        const r = &v.rush;

        if (r.bumps == s.bumps) continue;

        s.bumps = r.bumps;

        if (!v.alive() or r.landed < vehicle.landing_time - 0.1) continue;

        if (driving.seat == i) dip_speed = @max(dip_speed, r.force * dip_kick);

        if (r.force < quiet or v.pos.distance(g.player.pos) > reach) continue;

        const axle: usize = r.first;

        kickUp(g, v.*, axle, r.force, driving.seat == i);
        s.* = .{ .bumps = r.bumps, .wait = @max(r.second, 0.03), .force = r.force, .axle = 1 - axle };
    }
}

pub fn dip(alpha: f32) f32 {
    return dip_was + (dip_now - dip_was) * alpha;
}

fn spread(g: *Game, k: f32) f32 {
    return (g.rand() - 0.5) * 2 * k;
}

fn kickUp(g: *Game, v: vehicle.Vehicle, axle: usize, force: f32, own: bool) void {
    if (v.marine.contact != 0 or v.marine.support > 0) return;
    const two = v.twoWheeled();
    const tint: [3]f32 = if (v.paved) .{ 214, 210, 204 } else if (terrain.current == .desert) .{ 206, 154, 122 } else fx.dustColor();
    const wheels: usize = if (two) 1 else 2;
    const count: usize = if (own and force > 0.6) 2 else 1;

    for (0..wheels) |k| {
        const wheel = v.wheelAt(if (two) axle else axle * 2 + k);
        const side: f32 = if (two) 0 else if (k == 0) -1 else 1;
        const at = Vec3{ .x = wheel.x, .y = @max(terrain.height(wheel.x, wheel.z), v.pos.y - 0.4) + 0.12, .z = wheel.z };

        for (0..count) |_| {
            const out = v.right().scale((side * 1.6 + spread(g, 1.2)) * (0.5 + force));
            const vel = v.forward().scale(v.speed * (0.12 + g.rand() * 0.16)).add(out).add(.{ .y = (0.5 + g.rand() * 0.9) * (0.4 + force) });
            const life = 0.45 + g.rand() * 0.25 + force * 0.35;
            const from = at.add(.{ .x = spread(g, 0.15), .z = spread(g, 0.15) });
            const size = 0.35 + force * 0.35;

            if (v.racing) {
                nitrofx.landPuff(from, vel, life, size * 1.2, 1.4 + force * 2.2, tint, 0.3 + force * 0.4);
            } else {
                g.puffs.spawn(.{ .pos = from, .vel = vel, .life = life, .total = life, .size = size * 1.3, .grow = 2 + force * 2.6, .shade = if (v.paved) 0.8 else 0.74, .tint = tint, .alpha = 0.46 + force * 0.24, .drag = 2.6, .rise = 0.2 });
            }
        }
    }
}
