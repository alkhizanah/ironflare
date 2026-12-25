const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const ui = @import("ui.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const game_mod = @import("game.zig");

const rules = shared.bombs;
const math = shared.math;
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const Game = game_mod.Game;

const ring_points = 36;

pub var racks: [air.crafts.len]rules.Rack = @splat(.{});
pub var bombs: [16]rules.Bomb = @splat(.{});

var shape: ?rl.Mesh = null;

pub fn load() void {
    if (shape == null) shape = build();
}

pub fn unload() void {
    if (shape) |m| rl.UnloadMesh(m);

    shape = null;
}

pub fn reset() void {
    racks = @splat(.{});
    bombs = @splat(.{});
}

fn build() rl.Mesh {
    var b: mesh.Builder = .{};
    const outline = [_][2]f32{ .{ 1.2, 0.03 }, .{ 1.12, 0.09 }, .{ 0.95, 0.16 }, .{ 0.68, 0.215 }, .{ 0.3, 0.235 }, .{ -0.2, 0.23 }, .{ -0.55, 0.195 }, .{ -0.85, 0.135 }, .{ -1.05, 0.1 } };
    const sides = 14;

    for (outline[0 .. outline.len - 1], outline[1..], 0..) |a, c, i| {
        b.paint(if (i == 2) .yellow else if (i < 2) .dark else .olive);

        const lean = (c[1] - a[1]) / (a[0] - c[0]);

        for (0..sides) |k| {
            const t0 = @as(f32, @floatFromInt(k)) / sides * std.math.tau;
            const t1 = @as(f32, @floatFromInt(k + 1)) / sides * std.math.tau;
            const n0 = vec(@cos(t0), @sin(t0), lean).normalize();
            const n1 = vec(@cos(t1), @sin(t1), lean).normalize();
            const p0 = vec(@cos(t0) * a[1], @sin(t0) * a[1], a[0]);
            const p1 = vec(@cos(t1) * a[1], @sin(t1) * a[1], a[0]);
            const q0 = vec(@cos(t0) * c[1], @sin(t0) * c[1], c[0]);
            const q1 = vec(@cos(t1) * c[1], @sin(t1) * c[1], c[0]);

            b.tri(p0, p1, q1, n0, n1, n1, n0.add(n1));
            b.tri(p0, q1, q0, n0, n1, n0, n0.add(n1));
        }
    }

    b.paint(.steel);
    b.cylinder(vec(0, 0, -1.05), vec(0, 0, -1.12), 0.1, sides, true);

    for (0..4) |k| {
        const turn = (@as(f32, @floatFromInt(k)) + 0.5) * std.math.pi / 2;
        const out = vec(@cos(turn), @sin(turn), 0);

        b.box(out.scale(0.2).add(vec(0, 0, -0.98)), .{ .x = out, .y = vec(-out.y, out.x, 0), .z = vec(0, 0, 1) }, vec(0.13, 0.012, 0.19));
    }

    return b.finish();
}

fn velocity(a: air.Craft) Vec3 {
    return a.vel.sub(a.basis().y.scale(rules.push_off));
}

fn belly(a: air.Craft) Vec3 {
    return a.center().sub(a.basis().y.scale(1.4));
}

pub fn drop(i: usize) bool {
    const a = air.crafts[i];

    if (a.grounded) return false;

    for (&bombs) |*b| {
        if (b.active) continue;

        if (!racks[i].take()) return false;

        b.* = .{ .active = true, .from = belly(a), .vel = velocity(a), .owner = @intCast(i) };

        if (captains.pilotOf(.{ .jet = @intCast(i) })) |who| battle.fired(who);

        return true;
    }

    return false;
}

pub fn step(g: *Game, dt: f32) void {
    for (&racks) |*r| r.step(dt);

    for (&bombs) |*b| {
        if (!b.active) continue;

        const before = b.pos();

        b.age += dt;

        const after = b.pos();
        const way = after.sub(before);
        const len = way.length();

        if (len < 1e-4) continue;

        const dir = way.scale(1 / len);
        const wall = arms.hits(before, dir, len);
        const met = arms.ray(before, dir, if (wall) |h| h.t else len);
        const t = if (met) |h| h.t else if (wall) |h| h.t else null;

        if (t) |d| {
            land(g, b, before.add(dir.scale(@max(0, d - 0.3))));

            continue;
        }

        if (shared.terrain.waterSurface(after.x, after.z)) |sea| if (after.y < sea) {
            land(g, b, vec(after.x, sea, after.z));

            continue;
        };

        if (b.age > rules.longest * 1.5) b.active = false;
    }
}

fn land(g: *Game, b: *rules.Bomb, at: Vec3) void {
    b.active = false;
    arms.groundBlast(g, at, 13);
    g.explode(at, rules.radius, rules.damage, 22);
    arms.shrink(g, at);
}

pub fn draw(r: *gfx.Renderer) void {
    const m = shape orelse return;

    for (bombs) |b| {
        if (!b.active) continue;

        const at = b.pos();

        if (gfx.sphereVisible(at, 2)) r.draw(m, mesh.transform(at, Basis.facing(b.moving().normalize()), 1.25), true);
    }
}

fn floorAt(x: f32, z: f32) f32 {
    return @max(shared.terrain.height(x, z), shared.terrain.waterSurface(x, z) orelse -1e9);
}

pub fn marker(g: *const Game, cam: rl.Camera3D, u: f32) void {
    const i = air.seat orelse return;
    const a = air.crafts[i];

    if (a.grounded or !a.alive()) return;

    var shown = a;

    shown.pos = a.prev.lerp(a.pos, g.accumulator / shared.movement.dt);

    const mark = rules.landing(belly(shown), velocity(shown), floorAt) orelse return;
    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const look = Vec3{ .x = cam.target.x - eye.x, .y = cam.target.y - eye.y, .z = cam.target.z - eye.z };

    if (mark.pos.sub(eye).dot(look) <= 0) return;

    const full = racks[i].left > 0;
    const ink = if (!full) ui.fade(ui.white, 0.35) else if (arms.under(g, mark.pos, rules.radius)) ui.red else ui.rgba(255, 196, 90, 255);
    var last: ?rl.Vector2 = null;

    for (0..ring_points + 1) |k| {
        const turn = @as(f32, @floatFromInt(k % ring_points)) / ring_points * std.math.tau;
        const x = mark.pos.x + @cos(turn) * rules.radius;
        const z = mark.pos.z + @sin(turn) * rules.radius;
        const p = Vec3{ .x = x, .y = floorAt(x, z) + 0.4, .z = z };

        if (p.sub(eye).dot(look) <= 0) {
            last = null;

            continue;
        }

        const s = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);

        if (last) |l| {
            rl.DrawLineEx(l, s, 5 * u, ui.rgba(18, 21, 27, 110));
            rl.DrawLineEx(l, s, 2.5 * u, ink);
        }

        last = s;
    }

    const mid = rl.GetWorldToScreen(.{ .x = mark.pos.x, .y = mark.pos.y + 0.4, .z = mark.pos.z }, cam);

    rl.DrawCircleV(mid, 5.5 * u, ui.rgba(18, 21, 27, 110));
    rl.DrawCircleV(mid, 4 * u, ink);
}
