const std = @import("std");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const game_mod = @import("game.zig");

const math = shared.math;
const guided = shared.guided;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;

const Frame = struct { back: f32, up: f32, aim: f32 };

const show_time: f32 = 2.6;
const sink_time: f32 = 4;
const show_most: f32 = 9;
const room: f32 = 2.5;
const drift: f32 = 0.05;
const follow: f32 = 2.4;
const turns = [_]f32{ 0, 0.35, -0.35, 0.7, -0.7, 1.1, -1.1, 1.6, -1.6, 2.2, -2.2, std.math.pi };

var on = false;
var fresh = false;
var target: guided.Target = .none;
var age: f32 = 0;
var rest: f32 = 0;
var last: ?View = null;
var spot: Vec3 = .{};
var pace: Vec3 = .{};
var eye: Vec3 = .{};
var look: Vec3 = .{ .z = 1 };
var bearing: f32 = 0;
var picked = false;

pub fn mark(g: *const Game, t: guided.Target) void {
    if (!battle.playing(g)) return;

    battle.fired(game_mod.you);
    target = t;
    on = true;
    fresh = true;
    picked = false;
    age = 0;
    rest = 0;
    pace = .{};
}

pub fn reset() void {
    on = false;
    last = null;
}

pub fn step(dt: f32) void {
    if (!on) return;

    age += dt;
    rest = if (tumbling()) 0 else rest + dt;
}

pub fn hasten(dt: f32) void {
    age += dt;
    rest += dt;
}

pub fn busy() bool {
    return on and rest < (if (target == .ship) sink_time else show_time) and age < show_most;
}

fn tumbling() bool {
    return target == .jet and arms.falling(target.jet) != null;
}

fn framed() Frame {
    return switch (target) {
        .jet => .{ .back = 27, .up = 9, .aim = 3 },
        .ship => |k| .{ .back = 21 + ships.ships[k].spec().length * 0.62, .up = 7 + ships.ships[k].spec().length * 0.16, .aim = 3 + ships.ships[k].spec().length * 0.05 },
        .vehicle => |k| if (k >= arms.truck_base) .{ .back = 24, .up = 8, .aim = 2.5 } else .{ .back = 20, .up = 6.5, .aim = 1.8 },
        else => .{ .back = 20, .up = 7, .aim = 2 },
    };
}

fn where(g: *const Game) ?Vec3 {
    const alpha = g.accumulator / movement.dt;

    return switch (target) {
        .jet => |k| if (air.crafts[k].active and air.crafts[k].hp <= 0) air.crafts[k].prev.lerp(air.crafts[k].pos, alpha) else null,
        .ship => |k| if (ships.ships[k].hp <= 0 and fresh) .{ .x = ships.ships[k].pos.x, .y = ships.levelAt(ships.ships[k].pos.x, ships.ships[k].pos.z) + ships.ships[k].spec().deck, .z = ships.ships[k].pos.z } else null,
        .vehicle => |k| if (k >= arms.truck_base) (if (samtruck.trucks[k - arms.truck_base].hp <= 0) samtruck.trucks[k - arms.truck_base].center() else null) else if (k < g.vehicles.len and !g.vehicles[k].alive()) g.vehicles[k].center() else null,
        else => null,
    };
}

fn goalAt(turn: f32, f: Frame) Vec3 {
    const way = math.flatDir(bearing + turn);
    var p = spot.add(way.scale(f.back)).add(.{ .y = f.up });

    p.y = @max(p.y, arms.floorOf(p) + room);

    return p;
}

fn clear(from: Vec3, to: Vec3) f32 {
    const way = to.sub(from);
    const len = way.length();

    if (len < 0.01) return 1;

    return if (arms.hits(from, way.scale(1 / len), len)) |h| h.t / len else 1;
}

fn pick(f: Frame) void {
    const heart = spot.add(.{ .y = f.aim });
    var most: f32 = 0;
    var best: f32 = 0;

    for (turns) |t| {
        const free = clear(heart, goalAt(t, f));

        if (free <= most + 0.05) continue;

        most = free;
        best = t;

        if (free >= 1) break;
    }

    bearing += best;
    picked = true;
}

pub fn take(g: *const Game, raw: View, dt: f32) View {
    if (on and !fresh and g.dead <= 0) on = false;

    if (!on or g.dead <= 0) {
        last = raw;

        return raw;
    }

    const f = framed();

    if (fresh) {
        const from = last orelse raw;

        spot = where(g) orelse g.player.pos;
        fresh = false;
        eye = from.eye;
        look = from.forward;

        const off = eye.sub(spot);

        bearing = if (off.flatLength() > 2) std.math.atan2(off.x, off.z) else std.math.atan2(-look.x, -look.z);

        if (target == .ship) bearing += 0.85;
    }

    const now = where(g) orelse spot;
    const moved = now.sub(spot);

    if (dt > 1e-4) {
        const speed = if (moved.length() < 60) moved.scale(1 / dt) else Vec3{};

        pace = pace.lerp(speed, 1 - @exp(-dt * 10));
    }

    if (moved.length() < 60) spot = now;

    spot.y = @max(spot.y, arms.floorOf(spot));

    if (tumbling()) {
        if (pace.flatLength() > 8) {
            const want = std.math.atan2(-pace.x, -pace.z);

            bearing += std.math.atan2(@sin(want - bearing), @cos(want - bearing)) * (1 - @exp(-dt * 2));
        }
    } else {
        if (!picked) pick(f);

        bearing += drift * dt;
    }

    const heart = spot.add(.{ .y = f.aim });

    eye = eye.add(pace.scale(dt)).lerp(goalAt(0, f), 1 - @exp(-dt * follow));
    eye.y = @max(eye.y, arms.floorOf(eye) + room * 0.8);
    look = look.lerp(heart.sub(eye).normalize(), 1 - @exp(-dt * 6)).normalize();

    const free = clear(heart, eye);
    const at = if (free < 1) heart.add(eye.sub(heart).scale(free * 0.92)) else eye;
    const right = look.cross(math.up).normalize();

    return .{ .eye = at, .forward = look, .right = right, .up = right.cross(look), .muzzle = at.add(look) };
}
