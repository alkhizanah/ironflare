// Battle cars share the ship foam texture and the existing transparent spray
// batch. Each stamp records the stern's world-space position and orientation.
// Once deposited, a wave spreads on its own even after the driver turns.
const std = @import("std");
const samtruck = @import("samtruck.zig");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const foam = @import("shipfoam.zig");
const fx = @import("guidedfx.zig");
const pvs = @import("pvs.zig");
const mobile = @import("assets.zig").mobile;
const sound = @import("audio.zig");
const math = shared.math;
const Vec3 = math.Vec3;
const Vehicle = shared.vehicle.Vehicle;
const smooth = shared.terrain.smooth;
const unit = math.clamp01;
const reach: f32 = if (mobile) 102 else 162;
const spray_reach: f32 = if (mobile) 32 else 56;
const capacity = if (mobile) 32 else 48;
const hands = [_]f32{ -1, 1 };

const Stamp = struct {
    at: Vec3,
    right: Vec3,
    born: f32,
    along: f32,
    beam: f32,
    strength: f32,
    turn: f32,
    boost: f32,
    joined: bool,

    fn life(s: Stamp) f32 {
        return 1.30 + 0.93 * s.strength + 0.78 * s.boost;
    }
};

const Bow = struct {
    at: Vec3,
    forward: Vec3,
    right: Vec3,
    length: f32,
    width: f32,
    power: f32,
    turn: f32,
    keel: f32,
    wetted: [2][2]f32, // leading and trailing axle, per side
};

const Trail = struct {
    points: [capacity]Stamp = undefined,
    first: usize = 0,
    len: usize = 0,
    head: ?Stamp = null,
    bow: ?Bow = null,
    run: f32 = 0,
    owed: f32 = 0,
    wet: u4 = 0,
    last_wet: f32 = -1,
    splashed: [4]f32 = @splat(-1),

    fn expire(w: *Trail) void {
        while (w.len != 0) {
            const first = w.points[w.first];
            if (clock - first.born < first.life()) break;
            w.first = (w.first + 1) % capacity;
            w.len -= 1;
        }
    }

    fn deposit(w: *Trail, raw: Stamp, space: f32) void {
        var s = raw;
        if (w.len > 0 and w.head != null) {
            const last = w.points[(w.first + w.len - 1) % capacity];
            const moved = last.at.sub(s.at).flatLength();
            // Never span a respawn, a water jump or an abrupt reversal.
            s.joined = moved < space * 3 + 2 and @abs(last.at.y - s.at.y) < 0.1 and last.right.dot(s.right) > 0.4;
            if (s.joined and moved < space) {
                w.head = s;
                return;
            }
        }
        w.head = s;
        w.points[(w.first + w.len) % capacity] = s;
        if (w.len == capacity) w.first = (w.first + 1) % capacity else w.len += 1;
    }
};

const Drop = struct {
    at: Vec3,
    vel: Vec3,
    age: f32 = 0,
    life: f32,
    size: f32,
    opacity: f32,
    angle: f32,
    floor: f32,
    cell: fx.Cell,
};

var trails: [shared.vehicle.count + samtruck.trucks.len]Trail = @splat(.{});
var drops: [if (mobile) 88 else 224]Drop = undefined;
var count: usize = 0;
var clock: f32 = 0;
var next_sound: f32 = 0;
var dice: u32 = 0x9e34ad1;

pub fn reset() void {
    trails = @splat(.{});
    count = 0;
    clock = 0;
    next_sound = 0;
    dice = 0x9e34ad1;
}

pub fn particleCount() usize {
    return count;
}

pub fn trailCount() usize {
    var total: usize = 0;
    for (&trails) |*w| total += w.len;
    return total;
}

fn random() f32 {
    dice = dice *% 1664525 +% 1013904223;
    return @as(f32, @floatFromInt(dice >> 8)) / 16777216;
}

pub fn advance(dt: f32) void {
    clock += dt;
    var i: usize = 0;
    while (i < count) {
        const d = &drops[i];
        d.age += dt;
        d.at = d.at.add(d.vel.scale(dt));
        d.vel.y -= (if (d.cell == .puff_d) @as(f32, 3.2) else 10.5) * dt;
        if (d.age >= d.life or d.at.y < d.floor) {
            count -= 1;
            drops[i] = drops[count];
        } else i += 1;
    }
}

fn toss(at: Vec3, vel: Vec3, force: f32, cell: fx.Cell) void {
    if (count == drops.len) return;
    const size: f32 = switch (cell) {
        .streak => 0.012 + 0.029 * random(),
        .splash => 0.13 + 0.23 * random(),
        else => 0.32 + 0.38 * random(),
    };
    drops[count] = .{
        .at = at,
        .vel = vel,
        .life = 0.25 + random() * 0.35,
        .size = size * (0.62 + force * 0.52),
        .opacity = force * switch (cell) {
            .puff_d => @as(f32, 0.12),
            .splash => 0.4 + 0.36 * random(),
            else => 0.5 + 0.45 * random(),
        },
        .angle = (random() - 0.5) * 5.8,
        .floor = at.y - (if (vel.y > 0) @as(f32, 0.09) else 3),
        .cell = cell,
    };
    count += 1;
}

fn entry(v: *const Vehicle, wheel: usize, level: f32, force: f32, velocity: Vec3, share: f32) void {
    var at = v.wheelAt(if (v.twoWheeled()) wheel / 2 else wheel);
    at.y = level + 0.04;
    const away = v.right().scale(hands[wheel % 2]);
    const ahead = v.forward().scale(if (wheel < 2) 1 else -1);
    const pieces: usize = @intFromFloat((3 + force * (if (mobile) @as(f32, 7) else 18)) * share);
    for (0..pieces) |i| {
        const kick = away.scale(0.7 + random() * 4.4).add(ahead.scale(random() * 5 - 1)).add(.{ .y = 1.4 + random() * 6.2 });
        const vel = velocity.scale(0.25 + 0.54 * random()).add(kick.scale(force));
        toss(at.add(away.scale(random() * 0.17)), vel, force, if (i % 3 == 0) .splash else .streak);
    }
    if (clock >= next_sound) {
        sound.waterSplash(at, force);
        next_sound = clock + 0.11;
    }
}

fn spray(w: *Trail, b: Bow, vel: Vec3, dt: f32, fade: f32) void {
    const rate: f32 = if (mobile) 58 else 148;
    const frequency = rate * b.power * fade;
    if (frequency <= 0) return;
    w.owed += @min(dt, 0.08) * frequency;
    while (w.owed >= 1) : (w.owed -= 1) {
        const side: usize = if (random() < 0.5 + 0.18 * b.turn) 1 else 0;
        const stern = random() < 0.26;
        const wet = b.wetted[@intFromBool(stern)][side];
        if (wet < 0.05) continue;

        const hand = hands[side];
        const q = random();
        const along = if (stern) -0.43 else 0.39 - q * 0.49;
        const beam = if (stern) 0.18 + q * 0.29 else 0.32 + 0.21 * @sqrt(q);
        const out = b.right.scale(hand);
        const at = b.at.add(b.forward.scale(along * b.length)).add(out.scale(beam * b.width)).add(.{ .y = 0.06 });
        const force = b.power * wet * (1 + 0.26 * hand * b.turn);
        const blast = (1.9 + random() * 4.2) * force;
        const up = (0.9 + random() * 2.7) * force;
        const drift = vel.scale(0.52 + random() * 0.33).add(out.scale(blast)).add(.{ .y = up });
        const p = random();
        // Stagger births along the boat's path between rendered frames.
        const lag = @min(dt, (w.owed - 1) / frequency);
        toss(at.add(drift.sub(vel).scale(lag)), drift, @min(1.2, force), if (p < 0.53) .streak else if (p < 0.93) .splash else .puff_d);
    }
}

fn touched(mask: u4, wheel: usize) bool {
    return mask & (@as(u4, 1) << @intCast(wheel)) != 0;
}

pub fn haul(n: usize, t: *const shared.samtruck.Truck, eye: Vec3, alpha: f32, dt: f32) void {
    const wet = if (t.active and t.alive()) shared.samtruck.wetness(t.pos) else 0;
    const size = t.kind.dimensions();
    const stand = Vehicle{
        .kind = 0,
        .pos = t.pos,
        .prev = t.prev,
        .yaw = t.yaw,
        .speed = t.speed,
        .remote = true,
        .marine = .{ .contact = if (wet > 0) 15 else 0, .support = wet, .progress = wet, .level = shared.terrain.waterSurface(t.pos.x, t.pos.z) orelse 0 },
    };

    trace(shared.vehicle.count + n, &stand, .{ size.z, size.x }, eye, alpha, dt);
}

pub fn drive(i: usize, raw: *const Vehicle, eye: Vec3, alpha: f32, dt: f32) void {
    trace(i, raw, .{ raw.spec().length, raw.spec().width }, eye, alpha, dt);
}

fn trace(i: usize, raw: *const Vehicle, size: [2]f32, eye: Vec3, alpha: f32, dt: f32) void {
    const w = &trails[i];
    const m = raw.marine;
    if (m.contact == 0 and m.support == 0 and w.wet == 0 and w.len == 0 and w.bow == null and clock - w.last_wet >= 0.38) return;
    w.expire();
    w.bow = null;
    const level = m.level;
    const old = w.wet;
    w.wet = m.contact;
    const delta = raw.pos.sub(eye);
    const d2 = delta.dot(delta);
    if (!raw.alive() or d2 > reach * reach) {
        w.head = null;
        w.last_wet = -1;
        return;
    }
    const near = d2 < spray_reach * spray_reach;
    if (m.contact == 0 and m.support <= 0) {
        w.head = null;
        // Water briefly runs off the tires on takeoff or while climbing out.
        if (near and clock - w.last_wet < 0.38 and random() < dt * 17) {
            const at = raw.wheelAt(@intFromFloat(random() * @as(f32, if (raw.twoWheeled()) 2 else 4)));
            toss(at.add(.{ .y = -0.16 }), raw.forward().scale(raw.speed * 0.78).add(.{ .y = raw.vy * 0.8 - 0.6 }), 0.56, .streak);
        }
        return;
    }

    w.last_wet = clock;
    const v = raw.eased(alpha);
    const reverse = v.speed < -0.1;
    const dir: f32 = if (reverse) -1 else 1;
    const right = v.right();
    const forward = v.forward().scale(dir);
    const velocity = v.forward().scale(v.speed).add(right.scale(v.side));
    const speed = velocity.flatLength();
    // Leave capacity for a local landing in the middle of a convoy.
    // Only thin new droplets, never pop existing spray or cut a wake.
    const usage = @as(f32, @floatFromInt(count)) / drops.len;
    const share: f32 = if (@import("driving.zig").seat == i) 1 else 1 - smooth(0.37, 0.87, usage);
    const hit = unit(speed * 0.027 + m.impact * 0.071);
    if (near and hit > 0.03) {
        for (0..4) |wheel| {
            if (!touched(m.contact & ~old, wheel) or clock - w.splashed[wheel] < 0.18) continue;
            w.splashed[wheel] = clock;
            entry(&v, wheel, level, 0.24 + hit * 0.76, velocity, share);
        }
    }

    const planing = smooth(0.5, 34, speed);
    const power = (planing * 0.68 + smooth(0.3, 10, speed) * 0.32) * (1 + 0.25 * v.exhaust_heat);
    const at = Vec3{ .x = v.pos.x, .y = level, .z = v.pos.z };
    const turn = std.math.clamp(0.1 * v.side - dir * v.yaw_rate * 0.65, -1, 1);
    var bow = Bow{
        .at = at,
        .forward = forward,
        .right = right,
        .length = size[0],
        .width = size[1],
        .power = power,
        .turn = turn,
        .keel = v.marine.progress * v.marine.support,
        .wetted = undefined,
    };
    for (&bow.wetted, 0..) |*row, axle| {
        const first = (if (reverse) 1 - axle else axle) * 2;
        for (row, 0..) |*wet, side| {
            wet.* = if (touched(m.contact, first + side)) 0.55 + 0.45 * m.support else smooth(0.6, 1, m.support);
        }
    }
    w.bow = bow;
    w.run += speed * dt;
    if (near and power > 0.025) spray(w, bow, velocity, dt, share * (1 - smooth(0.08, 1, d2 / (spray_reach * spray_reach))));

    const stern = (bow.wetted[1][0] + bow.wetted[1][1]) * 0.5;
    if (stern * power < 0.025) {
        w.head = null;
        return;
    }
    const space = (0.36 + speed * (if (mobile) @as(f32, 0.094) else 0.061)) * (if (near) @as(f32, 1) else 1.65);
    w.deposit(.{
        .at = at.sub(forward.scale(size[0] * 0.39)),
        .right = right.scale(dir),
        .born = clock,
        .along = w.run,
        .beam = size[1],
        .strength = stern * power,
        .turn = turn * dir,
        .boost = v.exhaust_heat,
        .joined = false,
    }, space);
}

fn band(at: Vec3, out: Vec3, width: f32, uv: f32, opacity: f32) foam.Side {
    const half = out.scale(width);
    return .{ .left = at.sub(half), .right = at.add(half), .along = uv, .alpha = opacity };
}

fn ribbon(w: *const Trail, eye: Vec3, view: pvs.View) void {
    var previous: ?[3]foam.Side = null;
    const n = w.len + @as(usize, @intFromBool(w.head != null));
    for (0..n) |i| {
        const s = if (i == w.len) w.head.? else w.points[(w.first + i) % capacity];
        const age = clock - s.born;
        const t = age / s.life();
        const d = eye.distance(s.at);
        const spread = s.beam * 0.52 + age * (2.6 + 4.95 * s.strength + 0.55 * s.boost) / (1 + 0.24 * age);
        const radius = spread + 3;
        if (t >= 1 or d > reach or !gfx.sphereVisible(s.at, radius) or !view.visible(s.at, radius)) {
            previous = null;
            continue;
        }
        // Taper the ends of every separate run. The first wet rear axle
        // and the last stamp before a jump otherwise leave a square edge.
        const end = if (i + 1 < w.len) !w.points[(w.first + i + 1) % capacity].joined else w.head == null;
        const k: f32 = if (!s.joined or end) 0 else s.strength * smooth(0, 1.8, w.run - s.along) * (1 - smooth(0.56 * reach, reach, d)) * (1 - t);
        const at = s.at.add(.{ .y = 0.024 + d * 0.00075 });
        const along = s.along / (s.beam * 2.1);
        var rows: [3]foam.Side = undefined;
        rows[0] = band(at, s.right, s.beam * (0.50 + 0.56 * t), along, k * (1 - t) * 0.82);
        if (s.boost > 0.01 and age < 0.12) rows[0].tint = foam.reflected(s.boost * (1 - smooth(0, 0.12, age)));
        for (hands, 0..) |side, j| {
            const push = 1 + s.turn * side * 0.22;
            const center = at.add(s.right.scale(side * spread * push));
            const width = (0.34 + 0.32 * s.strength + 0.56 * age) * push;
            rows[j + 1] = band(center, s.right, width, along * 1.36 + 0.74 * side, k * push * (0.63 + 0.22 * t));
        }
        if (previous) |past| {
            if (s.joined) {
                for (past, rows) |a, b| foam.strip(a, b);
            }
        }
        previous = rows;
    }
}

fn crest(w: *const Trail, b: Bow, eye: Vec3, view: pvs.View) void {
    const d = eye.distance(b.at);
    if (d > reach or !gfx.sphereVisible(b.at, 6) or !view.visible(b.at, 6)) return;
    const near = d < spray_reach;
    const steps: usize = if (!near) 4 else if (mobile) 7 else 10;
    const fade = 1 - smooth(reach * 0.56, reach, d);
    // Keep a soft, cool contact patch on the surface beneath the keel even
    // when the seabed is too deep to receive the original road shadow.
    if (b.keel > 0 and near) {
        var prev: foam.Side = undefined;
        for ([_]f32{ -1, -0.7, 0, 0.7, 1 }, 0..) |along, i| {
            const center = b.at.add(b.forward.scale(along * b.length * 0.54)).add(.{ .y = 0.016 + d * 0.00065 });
            var patch = band(center, b.right, b.width * (0.63 - 0.21 * along * along), 0.3 + 0.15 * along, 0.26 * b.keel * (1 - along * along) * (1 - smooth(spray_reach * 0.7, spray_reach, d)));
            patch.tint = .{ 8, 31, 46 };
            if (i > 0) foam.strip(prev, patch);
            prev = patch;
        }
    }
    for (hands, 0..) |hand, j| {
        const out = b.right.scale(hand);
        const thrust = b.power * (1 + 0.27 * hand * b.turn);
        const chop = @sin(clock * 3.4 + hand * 1.4);
        const edge = b.at.add(.{ .y = 0.026 + d * 0.00075 });
        var last: foam.Side = undefined;
        var lip: foam.Side = undefined;
        var ring: foam.Side = undefined;

        for (0..steps + 1) |index| {
            const q = @as(f32, @floatFromInt(index)) / @as(f32, @floatFromInt(steps));
            const rear = smooth(0.25, 0.75, q);
            const wet = b.wetted[0][j] * (1 - rear) + b.wetted[1][j] * rear;
            const opacity = fade * wet * smooth(0, 0.15, q) * (1 - smooth(0.83, 1, q));
            const along = (0.47 - 0.95 * q) * b.length;
            const beam = b.width * (0.23 + 0.27 * smooth(0, 0.39, q) + thrust * 0.15 * q);
            const base = edge.add(b.forward.scale(along)).add(out.scale(beam));
            const u = (w.run * 0.79 - along) * 0.31 + hand * 0.38 + clock * 0.09;
            const contact = band(base, out, 0.17 + 0.04 * chop + (0.24 + 0.37 * q) * thrust, u, opacity * (0.25 + 0.56 * thrust));
            if (index > 0) foam.strip(last, contact);
            last = contact;
            if (!near) continue;

            // A thin tongue climbs up at the bow and curls back into the
            // water. The two sides respond independently to slip and yaw.
            if (thrust > 0.04) {
                const curve = @max(0, 1 - (q - 0.4) * (q - 0.4) * 6.25) * thrust;
                const height = curve * (0.43 + 0.06 * chop) * (1.18 - q);
                const span = 0.14 + (0.23 + q * 1.16) * thrust;
                const now = foam.Side{
                    .left = base.sub(out.scale(0.09)),
                    .right = base.add(out.scale(span)).add(.{ .y = height }).sub(b.forward.scale(height * 0.74)),
                    .along = u * 1.44,
                    .alpha = opacity * 0.88 * curve,
                };
                if (index > 0) foam.strip(lip, now);
                lip = now;
            }
            if (thrust < 0.4) {
                const phase = @mod(clock * 0.65 + hand * 0.16, 1);
                const off = base.add(out.scale(0.12 + 0.68 * phase));
                const wave = band(off, out, 0.062 + 0.066 * phase, u + 0.18, opacity * 0.22 * (1 - thrust * 2.5) * (4 * phase * (1 - phase)));
                if (index > 0) foam.strip(ring, wave);
                ring = wave;
            }
        }
    }
}

// Called inside the ship foam pass. Do not bind another texture per car.
pub fn surface(eye: Vec3) void {
    var view: ?pvs.View = null;
    for (&trails) |*w| {
        if (w.len == 0 and w.bow == null) continue;
        if (view == null) view = pvs.fromEye(eye);
        if (w.len > 0) ribbon(w, eye, view.?);
        if (w.bow) |b| crest(w, b, eye, view.?);
    }
}

// Queue droplets into the same sorted sprite batch as ship spray. No
// terrain raycasts or shared gameplay random numbers per particle.
pub fn effects(eye: Vec3) void {
    if (count == 0) return;
    const view = pvs.fromEye(eye);
    const light = @import("fx.zig").inAir(.{ 0.92, 0.98, 1 });
    for (drops[0..count]) |d| {
        if (eye.distance(d.at) > spray_reach or !view.visible(d.at, d.size)) continue;
        const t = d.age / d.life;
        const mist = d.cell != .streak;
        const fade = (1 - smooth(0.16, 1, t)) * smooth(0, 0.045, t);
        const size = d.size * (if (mist) 0.4 + 1.15 * t else 1.0 - t * 0.32);
        const axis = if (mist) Vec3{} else d.vel.scale(0.004);
        fx.put(d.at, size, axis, d.angle + 0.38 * t, .{ light[0], light[1], light[2], d.opacity * fade }, d.cell, 0, 0.08, 0);
    }
}
