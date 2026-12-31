const std = @import("std");
const rl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const battle = @import("battle.zig");
const bigground = @import("bigground.zig");
const driving = @import("driving.zig");
const fxs = @import("fx.zig");
const game_mod = @import("game.zig");
const net = @import("net.zig");
const vehicleart = @import("vehicleart.zig");

const vehicle = shared.vehicle;
const terrain = shared.terrain;
const longtravel = shared.longtravel;
const Vec3 = shared.math.Vec3;

const Soil = enum { sand, turf, stone, mud, snow, road, ash };

const Bit = struct { pos: Vec3 = .{}, prev: Vec3 = .{}, vel: Vec3 = .{}, tint: [3]f32 = .{ 0, 0, 0 }, age: f32 = 9, life: f32 = 1, size: f32 = 0, long: f32 = 1, wet: bool = false, spin: f32 = 0 };
const Look = struct { dust: [3]f32, clod: [2][3]f32, haze: f32, lumps: f32, size: [2]f32, long: f32 = 1 };

const cloud_cap = if (assets.mobile) 16 else 56;
const clod_cap = if (assets.mobile) 20 else 80;
const reach: f32 = 38;
const gravity: f32 = 12;

var clouds: [cloud_cap]Bit = @splat(.{});
var clods: [clod_cap]Bit = @splat(.{});
var next_cloud: usize = 0;
var next_clod: usize = 0;
var owed: [vehicle.count][2]f32 = @splat(.{ 0, 0 });
var speeds: [vehicle.count]f32 = @splat(0);
var pushes: [vehicle.count]f32 = @splat(0);
var aloft: [vehicle.count]f32 = @splat(0);
var seed: u32 = 7;

fn rand() f32 {
    seed = seed *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed >> 8)) / 16777216.0;
}

fn spread(k: f32) f32 {
    return (rand() * 2 - 1) * k;
}

fn look(soil: Soil) Look {
    return switch (soil) {
        .sand => .{ .dust = .{ 208, 176, 132 }, .clod = .{ .{ 190, 154, 108 }, .{ 146, 112, 74 } }, .haze = 1, .lumps = 0.8, .size = .{ 0.02, 0.05 } },
        .turf => .{ .dust = .{ 146, 130, 98 }, .clod = .{ .{ 82, 62, 40 }, .{ 96, 112, 48 } }, .haze = 0.45, .lumps = 1, .size = .{ 0.03, 0.075 }, .long = 1.5 },
        .ash => .{ .dust = .{ 122, 116, 108 }, .clod = .{ .{ 78, 68, 60 }, .{ 48, 43, 40 } }, .haze = 0.8, .lumps = 0.8, .size = .{ 0.025, 0.06 } },
        .stone => .{ .dust = .{ 180, 174, 162 }, .clod = .{ .{ 142, 138, 130 }, .{ 98, 94, 88 } }, .haze = 0.55, .lumps = 0.6, .size = .{ 0.025, 0.06 } },
        .mud => .{ .dust = .{ 104, 86, 64 }, .clod = .{ .{ 66, 50, 34 }, .{ 92, 74, 54 } }, .haze = 0.12, .lumps = 1.3, .size = .{ 0.03, 0.085 }, .long = 2.2 },
        .snow => .{ .dust = .{ 228, 235, 244 }, .clod = .{ .{ 220, 229, 240 }, .{ 190, 202, 218 } }, .haze = 0.9, .lumps = 0.8, .size = .{ 0.03, 0.07 } },
        .road => .{ .dust = .{ 170, 162, 150 }, .clod = .{ .{ 120, 114, 104 }, .{ 90, 84, 76 } }, .haze = 0.2, .lumps = 0.06, .size = .{ 0.015, 0.03 } },
    };
}

fn soilAt(v: vehicle.Vehicle, at: Vec3, racing: bool) Soil {
    if (racing and v.paved) return .road;
    if (net.environment == .rainy) return .mud;

    for ([_][2]f32{ .{ 0, 0 }, .{ 3, 0 }, .{ -3, 0 }, .{ 0, 3 }, .{ 0, -3 } }) |step| {
        const level = terrain.waterSurface(at.x + step[0], at.z + step[1]) orelse continue;

        if (at.y < level + 0.5) return .mud;
    }

    if (racing) return switch (terrain.current) {
        .forest_race => .turf,
        .neon_race => .stone,
        else => .sand,
    };

    return switch (bigground.growthAt(at.x, at.z)) {
        .lawn, .wood => .turf,
        .stony => if (terrain.current == .battle_volcano) .ash else .stone,
        else => if (terrain.current == .battle_volcano) .ash else .sand,
    };
}

pub fn tick(g: *const game_mod.Game, dt: f32) void {
    if (!g.racing and !battle.active()) return;

    age(&clouds, dt, 1.5, -0.25, false);
    age(&clods, dt, 0.25, gravity, true);

    for (&g.vehicles, 0..) |*v, i| {
        if (!longtravel.is(v.kind)) continue;

        const own = driving.seat == i;
        const gain = (v.speed - speeds[i]) / @max(dt, 0.001);

        speeds[i] = v.speed;
        pushes[i] += (std.math.clamp(gain, 0, 20) - pushes[i]) * @min(1, dt * 9);

        if (!v.alive()) continue;
        if (!own and (assets.mobile or v.pos.distance(g.player.pos) > reach)) continue;

        if (v.marine.contact != 0 or v.marine.support > 0) {
            aloft[i] = 0;
            continue;
        }
        if (!v.grounded) {
            aloft[i] += dt;

            continue;
        }

        if (aloft[i] > 0.28) thump(v.*, @min(1, aloft[i] * 0.9), g.racing);

        aloft[i] = 0;
        throwBack(v.*, i, own, dt, g.racing);
    }
}

fn age(bits: []Bit, dt: f32, drag: f32, fall: f32, lands: bool) void {
    for (bits) |*b| {
        if (b.age >= b.life) continue;

        b.age += dt;
        b.prev = b.pos;
        b.vel = b.vel.scale(@exp(-drag * dt)).add(.{ .y = -fall * dt });
        b.pos = b.pos.add(b.vel.scale(dt));

        if (!lands or b.vel.y > 0) continue;

        const floor = terrain.height(b.pos.x, b.pos.z) + 0.015;

        if (b.pos.y > floor) continue;

        b.pos.y = floor;

        if (b.wet or b.vel.y > -1.2) {
            b.vel = .{};
        } else {
            b.vel = .{ .x = b.vel.x * 0.45, .y = -b.vel.y * 0.3, .z = b.vel.z * 0.45 };
        }
    }
}

fn throwBack(v: vehicle.Vehicle, i: usize, own: bool, dt: f32, racing: bool) void {
    const speed = @abs(v.speed);
    const digging = shared.math.clamp01(pushes[i] / 11);
    const sliding = shared.math.clamp01((@abs(v.side) - 0.8) / 7);
    const rolling = shared.math.clamp01((speed - 4) / 30);
    const force = @min(1.4, digging * 0.95 + sliding * 0.9 + rolling * 0.42 + @as(f32, if (v.boosting) 0.3 else 0));

    if (force < 0.05) return;

    const soil = soilAt(v, v.pos.sub(v.forward().scale(1.2)), racing);
    const l = look(soil);
    const thin: f32 = if (assets.mobile) 0.2 else if (own) 1 else 0.4;

    owed[i][0] += force * 30 * thin * dt;
    owed[i][1] += force * 88 * thin * dt;

    const fwd = v.forward();
    const right = v.right();
    const carried = fwd.scale(v.speed).add(right.scale(v.side));

    while (owed[i][0] >= 1) : (owed[i][0] -= 1) {
        const front = rand() < 0.24;
        const w: usize = (if (front) @as(usize, 0) else 2) + @intFromBool(rand() < 0.5);
        const at = patch(v, w);

        if (rand() > l.haze) continue;

        const life = 0.7 + 0.8 * force * rand() + 0.3;
        const vel = carried.scale(0.38).sub(fwd.scale(2 + 4 * digging * rand())).add(right.scale(spread(1.2 + sliding * 2))).add(.{ .y = 0.8 + 1.9 * force * rand() });

        puff(.{ .pos = at, .prev = at, .vel = vel, .tint = l.dust, .age = 0, .life = life, .size = (0.42 + 0.42 * force + rand() * 0.2) * @as(f32, if (front) 0.8 else 1), .long = (0.5 + 0.35 * l.haze) * @as(f32, if (front) 0.6 else 1) });
    }

    while (owed[i][1] >= 1) : (owed[i][1] -= 1) {
        const at = patch(v, if (rand() < 0.5) 2 else 3);

        if (rand() > l.lumps) continue;

        const shade = 0.72 + rand() * 0.42;
        const tint = l.clod[if (rand() < 0.55) 0 else 1];
        const kick = (3 + 6.5 * rand()) * (0.45 + 0.75 * force);
        const rise = (1.6 + 4.4 * rand()) * (0.55 + 0.6 * force);
        const vel = carried.scale(0.5).sub(fwd.scale(kick)).add(right.scale(spread(0.8 + sliding * 2.6) - std.math.clamp(v.side, -6, 6) * 0.25)).add(.{ .y = rise });

        clod(.{ .pos = at, .prev = at, .vel = vel, .tint = .{ tint[0] * shade, tint[1] * shade, tint[2] * shade }, .age = 0, .life = 0.7 + rand() * 0.6, .spin = rand() * 6.3, .size = l.size[0] + (l.size[1] - l.size[0]) * rand() * rand(), .long = l.long, .wet = soil == .mud });
    }
}

fn thump(v: vehicle.Vehicle, force: f32, racing: bool) void {
    const per: usize = if (assets.mobile) 2 else 7;
    const soil = soilAt(v, v.pos, racing);
    const l = look(soil);

    for (0..4) |w| {
        const at = patch(v, w);
        const ahead = v.forward().scale(v.speed * 0.45);

        for (0..per) |k| {
            const turn = (@as(f32, @floatFromInt(k)) + rand()) * std.math.tau / @as(f32, @floatFromInt(per));
            const out = Vec3{ .x = @cos(turn), .z = @sin(turn) };

            if (rand() < l.haze + 0.25) puff(.{ .pos = at, .prev = at, .vel = ahead.add(out.scale(1.6 + 3.4 * force)).add(.{ .y = 0.6 + rand() }), .tint = l.dust, .age = 0, .life = 0.7 + 0.5 * rand(), .size = 0.45 + 0.5 * force, .long = 0.5 + 0.3 * l.haze });

            if (soil == .road) continue;

            const tint = l.clod[k % 2];

            clod(.{ .pos = at, .prev = at, .vel = ahead.add(out.scale(1.5 + 3 * rand())).add(.{ .y = 1.5 + 3.4 * force * rand() }), .tint = tint, .age = 0, .life = 0.7 + rand() * 0.4, .spin = rand() * 6.3, .size = l.size[0] + (l.size[1] - l.size[0]) * rand(), .long = l.long, .wet = soil == .mud });
        }
    }
}

fn patch(v: vehicle.Vehicle, w: usize) Vec3 {
    const axle = vehicle.axles[v.kind][w / 2];
    const side: f32 = if (w % 2 == 0) axle.x else -axle.x;
    const at = v.pos.add(v.right().scale(side + spread(0.12))).add(v.forward().scale(axle.z - axle.y * 0.45));

    return .{ .x = at.x, .y = @max(terrain.height(at.x, at.z), v.pos.y - 0.5) + 0.06, .z = at.z };
}

fn puff(b: Bit) void {
    clouds[next_cloud] = b;
    next_cloud = (next_cloud + 1) % cloud_cap;
}

fn clod(b: Bit) void {
    clods[next_clod] = b;
    next_clod = (next_clod + 1) % clod_cap;
}

pub fn clear() void {
    clouds = @splat(.{});
    clods = @splat(.{});
    aloft = @splat(0);
}

pub fn draw(fx: fxs.Fx, v: fxs.View, g: *const game_mod.Game) void {
    if (!g.racing and !battle.active()) return;

    const alpha = shared.math.clamp01(g.accumulator / shared.movement.dt);
    var cloud = fx;

    cloud.soft = fx.billow;

    for (&clouds) |*b| {
        if (b.age >= b.life) continue;

        const t = b.age / b.life;
        const at = b.prev.lerp(b.pos, alpha);
        const size = b.size * (1 + 3 * t * (2 - t) * 0.8);
        const near = std.math.clamp((at.distance(v.eye) - size * 0.5 - 0.6) / 1.6, 0, 1);

        fxs.sprite(cloud, v, at.add(.{ .y = size * 0.25 }), size, fxs.inAir(b.tint), std.math.clamp(b.age * 9, 0, 1) * (1 - t) * (1 - t) * b.long * near);
    }

    for (&clods) |*b| {
        if (b.age >= b.life) continue;

        const at = b.prev.lerp(b.pos, alpha);
        const fade = std.math.clamp((b.life - b.age) * 6, 0, 1) * std.math.clamp((at.distance(v.eye) - 0.8) / 0.8, 0, 1);

        lump(v, b, at, fade);
    }

    if (g.racing or battle.active()) return;

    for (&g.vehicles) |*car| {
        if (!longtravel.is(car.kind) or !car.alive() or !car.boosting) continue;

        const basis = vehicleart.bodyBasis(car.*);
        const pos = car.prev.lerp(car.pos, alpha);
        const pipe = pipes[car.kind - longtravel.first];
        const blown = shared.math.clamp01(@abs(car.speed) / 26);

        for ([_]f32{ 1, -1 }, 0..) |side, i| {
            const tip = pos.add(basis.x.scale(pipe.at.x * side)).add(basis.y.scale(pipe.at.y)).add(basis.z.scale(pipe.at.z));
            const way = basis.y.scale(pipe.rise * (1 - 0.55 * blown)).sub(basis.z).normalize();

            flame(fx, v, tip, way, 0.85 + 0.5 * blown, g.time, @floatFromInt(i));
        }
    }
}

const Pipe = struct { at: Vec3, rise: f32 = 0 };

const pipes = [_]Pipe{
    .{ .at = .{ .x = 0.21, .y = 1.14, .z = -1.83 }, .rise = 1.6 },
    .{ .at = .{ .x = 0.34, .y = 0.9, .z = -1.64 } },
    .{ .at = .{ .x = 0.445, .y = 0.8, .z = -1.97 }, .rise = 0.1 },
};

fn flame(fx: fxs.Fx, v: fxs.View, tip: Vec3, way: Vec3, long: f32, t: f32, phase: f32) void {
    const flick = 0.9 + 0.07 * @sin(t * 63 + phase * 2.1) + 0.05 * @sin(t * 97 + phase * 4);
    const sway = v.right.scale(@sin(t * 41 + phase * 3) * 0.03);
    const mid = tip.add(way.scale(long * 0.42 * flick));
    const end = tip.add(way.scale(long * flick)).add(sway);
    const near = std.math.clamp((tip.distance(v.eye) - 1.2) / 1.5, 0, 1);

    tongue(fx, v, tip, mid, .{ 0.2, 0.27 }, .{ 64, 116, 255 }, .{ 0.75 * near, 0.55 * near });
    tongue(fx, v, mid, end, .{ 0.27, 0.03 }, .{ 58, 84, 235 }, .{ 0.55 * near, 0 });
    tongue(fx, v, tip, mid, .{ 0.13, 0.12 }, .{ 196, 224, 255 }, .{ 0.95 * near, 0.8 * near });
    tongue(fx, v, mid, mid.lerp(end, 0.6), .{ 0.12, 0.02 }, .{ 150, 196, 255 }, .{ 0.8 * near, 0 });
    fxs.sprite(fx, v, tip, 0.34 * flick, .{ 120, 170, 255 }, 0.5 * near);
}

fn tongue(fx: fxs.Fx, v: fxs.View, a: Vec3, b: Vec3, wide: [2]f32, tint: [3]f32, alpha: [2]f32) void {
    const along = b.sub(a).normalize();
    const ends = [2]Vec3{ a, b };
    var side: [2]Vec3 = undefined;

    for (&side, ends, wide) |*s, end, w| s.* = along.cross(v.eye.sub(end)).normalize().scale(w * 0.5);

    rl.rlSetTexture(fx.soft.id);
    rl.rlBegin(rl.RL_QUADS);

    for ([_]usize{ 0, 0, 1, 1 }, [_]f32{ 0, 1, 1, 0 }) |k, across| {
        const p = ends[k].add(side[k].scale(across * 2 - 1));

        rl.rlColor4ub(@intFromFloat(tint[0]), @intFromFloat(tint[1]), @intFromFloat(tint[2]), @intFromFloat(std.math.clamp(alpha[k], 0, 1) * 255));
        rl.rlTexCoord2f(0.5, across);
        rl.rlVertex3f(p.x, p.y, p.z);
    }

    rl.rlEnd();
    rl.rlSetTexture(0);
}

fn lump(v: fxs.View, b: *const Bit, at: Vec3, fade: f32) void {
    const tint = fxs.inAir(b.tint);
    const turn = b.spin + b.age * (if (b.vel.length() > 0.3) 9 + 5 * @sin(b.spin * 7) else 0);
    const alpha: u8 = @intFromFloat(fade * 255);
    const run = b.vel.scale(0.0035 * b.long);
    var rim: [5]Vec3 = undefined;

    if (alpha < 3) return;

    for (&rim, 0..) |*p, i| {
        const k: f32 = @floatFromInt(i);
        const a = turn + k * std.math.tau / 5.0;
        const r = b.size * (1.05 + 0.42 * @sin(b.spin * 5 + k * 2.4));

        p.* = at.add(v.right.scale(@cos(a) * r)).add(v.up.scale(@sin(a) * r * 0.82));

        if (p.sub(at).dot(run) < 0) p.* = p.sub(run);
    }

    const heart = at.add(v.up.scale(b.size * 0.3)).add(v.right.scale(b.size * 0.16));

    rl.rlSetTexture(0);
    rl.rlBegin(rl.RL_TRIANGLES);

    for (0..5) |i| {
        const p = rim[i];
        const q = rim[(i + 1) % 5];
        const lift = p.add(q).scale(0.5).sub(at).dot(v.up) / @max(b.size, 0.001);
        const lit = std.math.clamp(0.86 + lift * 0.4, 0.42, 1.3);

        rl.rlColor4ub(@intFromFloat(@min(255, tint[0] * lit)), @intFromFloat(@min(255, tint[1] * lit)), @intFromFloat(@min(255, tint[2] * lit)), alpha);
        rl.rlVertex3f(heart.x, heart.y, heart.z);
        rl.rlVertex3f(p.x, p.y, p.z);
        rl.rlVertex3f(q.x, q.y, q.z);
    }

    rl.rlEnd();
}
