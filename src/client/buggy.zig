const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const ride = @import("ride.zig");
const data = @import("buggyrigs.zig");

const vehicle = shared.vehicle;
const terrain = shared.terrain;
const longtravel = shared.longtravel;
const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;

const first = longtravel.first;
const most_parts = 16;
const most_slots = 32;

pub const Loader = *const fn (dir: []const u8, name: []const u8, part: []const u8, body: rl.Model) ?rl.Model;

pub fn is(kind: usize) bool {
    return kind < vehicle.count and longtravel.is(@intCast(kind));
}

pub const Art = struct {
    near: [most_parts]?rl.Model = @splat(null),
    far: [most_parts]?rl.Model = @splat(null),

    pub fn load(dir: []const u8, name: []const u8, kind: usize, body: rl.Model, phone: bool, loader: Loader) Art {
        var a: Art = .{};
        const rig = &data.rigs[kind - first];
        var buf: [48]u8 = undefined;

        for (rig.parts, 0..) |file, i| {
            if (!phone) a.near[i] = loader(dir, name, file, body);

            a.far[i] = loader(dir, name, std.fmt.bufPrint(&buf, "{s}.far", .{file}) catch continue, body);
        }

        return a;
    }

    pub fn each(a: *const Art, use: *const fn (rl.Model) void) void {
        for (a.near ++ a.far) |slot| {
            if (slot) |m| use(m);
        }
    }

    fn count(a: *const Art, i: u8) usize {
        const model = a.part(i, false) orelse return 0;
        var total: usize = 0;

        for (model.meshes[0..@intCast(model.meshCount)]) |m| total += @intCast(m.triangleCount);

        return total;
    }

    pub fn triangles(a: *const Art, kind: usize) usize {
        const rig = &data.rigs[kind - first];
        var total = a.count(rig.wheel) + rig.whips.len * a.count(rig.whip);

        for (rig.axles) |axle| {
            if (axle.beam) |i| total += a.count(i);
            if (axle.tie) |i| total += a.count(i);
            if (axle.shaft) |shaft| total += a.count(shaft.part);

            total += 2 * a.count(axle.knuckle);

            for (axle.links) |link| total += 2 * a.count(link.part);
            for (axle.shock.parts) |i| total += 2 * a.count(i);
        }

        return total;
    }

    pub fn sleeveSavings(a: *const Art, kind: usize) usize {
        var total: usize = 0;
        for (data.rigs[kind - first].axles) |axle| {
            total += 2 * (a.count(axle.shock.parts[1]) + a.count(axle.shock.parts[2]));
        }
        return total;
    }

    fn part(a: *const Art, i: u8, fine: bool) ?rl.Model {
        return if (fine) a.near[i] orelse a.far[i] else a.far[i] orelse a.near[i];
    }
};

const Slot = struct {
    kind: u8 = 255,
    travel: [4]f32 = @splat(0),
    whip: Vec3 = .{},
    whip_v: Vec3 = .{},
    last_v: Vec3 = .{},
    last: f64 = -1,
};

var slots: [most_slots]Slot = @splat(.{});

pub const Stance = struct {
    sleeve_only: bool = false,
    centre: [4]Vec3,
    travel: [4]f32,
    load: [4]f32,
    frame: [4]Basis,
};

fn world(pos: Vec3, basis: Basis, p: Vec3) Vec3 {
    return pos.add(basis.x.scale(p.x)).add(basis.y.scale(p.y)).add(basis.z.scale(p.z));
}

fn turned(p: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return .{ .x = p.x * c + p.z * s, .y = p.y, .z = p.z * c - p.x * s };
}

fn mirrored(p: Vec3, side: f32) Vec3 {
    return .{ .x = p.x * side, .y = p.y, .z = p.z };
}

fn swing(axle: *const data.Axle, travel: f32) Vec3 {
    if (axle.beam != null or axle.links.len == 0) return .{ .y = travel };

    const link = axle.links[0];
    const span = axle.hub.add(link.b).sub(link.a);
    const flat = @sqrt(span.x * span.x + span.z * span.z);
    const drop = span.y + travel;
    const now = @sqrt(@max(link.rest * link.rest - drop * drop, 0.01));
    const k = (now - flat) / flat;

    return .{ .x = span.x * k, .y = travel, .z = span.z * k };
}

pub fn stand(slot: usize, v: vehicle.Vehicle, pos: Vec3, basis: Basis, level: Basis, ground_at: [4]Vec3, main: bool) Stance {
    const rig = &data.rigs[v.kind - first];
    const s = &slots[slot % most_slots];
    const now = rl.GetTime();
    const fresh = s.kind != v.kind or now - s.last > 0.5 or s.last < 0;
    const dt: f32 = @floatCast(std.math.clamp(now - s.last, 0, 0.05));
    const step = main and now != s.last;
    var out: Stance = undefined;
    out.sleeve_only = false;

    for (0..4) |w| {
        const axle = &rig.axles[w / 2];
        const side: f32 = if (w % 2 == 0) 1 else -1;
        const hub = world(pos, basis, mirrored(axle.hub, side));
        const want = std.math.clamp(ground_at[w].sub(hub).dot(basis.y), -axle.drop, axle.bump);
        const gap = want - s.travel[w];

        if (fresh) s.travel[w] = want else if (step) s.travel[w] += gap * (1 - @exp(-dt * @as(f32, if (gap > 0) 42 else 16)));

        const travel = std.math.clamp(@max(s.travel[w], want - 0.035), -axle.drop, axle.bump);

        out.travel[w] = travel;
        out.centre[w] = world(pos, basis, mirrored(axle.hub.add(swing(axle, travel)), side));
        out.load[w] = if (want <= -axle.drop + 0.02) 0 else 0.09 + 0.3 * std.math.clamp(travel / axle.bump, 0, 1);
    }

    for (0..2) |i| {
        var frame = level;

        if (rig.axles[i].beam != null) {
            frame.x = out.centre[i * 2].sub(out.centre[i * 2 + 1]).normalize();
            frame.y = basis.z.cross(frame.x).normalize();
        } else {
            frame.y = level.y.lerp(basis.y, 0.45).normalize();
            frame.x = frame.y.cross(level.z).normalize();
        }

        frame.z = frame.x.cross(frame.y);
        out.frame[i * 2] = frame;
        out.frame[i * 2 + 1] = frame;
    }

    if (step or fresh) {
        s.kind = v.kind;
        s.last = now;
        wave(s, v, basis, dt, fresh);
    }

    return out;
}

fn wave(s: *Slot, v: vehicle.Vehicle, basis: Basis, dt: f32, fresh: bool) void {
    const vel = v.forward().scale(v.speed).add(.{ .y = if (v.grounded) (v.rush.front_v + v.rush.rear_v) * 0.5 else v.vy });

    if (fresh or dt <= 0) {
        s.whip = .{};
        s.whip_v = .{};
        s.last_v = vel;

        return;
    }

    const push = vel.sub(s.last_v).scale(1 / dt);
    const shove = Vec3{ .x = std.math.clamp(push.dot(basis.x), -40, 40), .z = std.math.clamp(push.dot(basis.z) + push.y * 0.35, -40, 40) };
    const drag = Vec3{ .z = -std.math.clamp(@abs(v.speed) * 0.0052, 0, 0.3) };

    s.last_v = vel;
    s.whip_v = s.whip_v.add(drag.sub(s.whip).scale(95 * dt)).sub(shove.scale(0.32 * dt)).scale(@exp(-2.6 * dt));
    s.whip = s.whip.add(s.whip_v.scale(dt));

    const far = s.whip.length();

    if (far > 0.5) {
        s.whip = s.whip.scale(0.5 / far);
        s.whip_v = s.whip_v.scale(0.6);
    }
}

fn between(a: Vec3, b: Vec3, up: Vec3, rest: f32) rl.Matrix {
    const run = b.sub(a);
    const len = @max(run.length(), 0.001);
    const z = run.scale(1 / len);
    const x = up.cross(z).normalize();
    const y = z.cross(x);

    return mesh.transform(a, .{ .x = x, .y = y, .z = z.scale(len / rest) }, 1);
}

const Batch = struct {
    list: [most_parts][8]rl.Matrix = undefined,
    count: [most_parts]u8 = @splat(0),

    fn add(b: *Batch, part: u8, m: rl.Matrix) void {
        if (b.count[part] >= 8) return;

        b.list[part][b.count[part]] = m;
        b.count[part] += 1;
    }
};

pub const Pen = *const fn (context: *anyopaque, model: rl.Model, copies: []const rl.Matrix) void;

pub fn turnOf(v: vehicle.Vehicle) f32 {
    return std.math.clamp(-v.steer * 3.1, -2.2, 2.2);
}

fn handBasis(rig: *const data.Rig, basis: Basis) Basis {
    const c = @cos(rig.wheel_tilt);
    const s = @sin(rig.wheel_tilt);

    return .{
        .x = basis.x.neg(),
        .y = basis.y.scale(c).add(basis.z.scale(s)),
        .z = basis.y.scale(s).sub(basis.z.scale(c)),
    };
}

pub fn draw(a: *const Art, kind: usize, slot: usize, pos: Vec3, basis: Basis, stance: Stance, steer: f32, turn: f32, fine: bool, context: *anyopaque, pen: Pen) void {
    const rig = &data.rigs[kind - first];
    const s = &slots[slot % most_slots];
    var b: Batch = .{};

    for (0..2) |i| {
        const axle = &rig.axles[i];
        const beam_basis = stance.frame[i * 2];
        const left = stance.centre[i * 2];
        const right = stance.centre[i * 2 + 1];
        const middle = left.add(right).scale(0.5);

        if (axle.beam) |part| {
            const flip: f32 = if (i == 0) 1 else -1;

            b.add(part, mesh.transform(middle, .{ .x = beam_basis.x.scale(flip), .y = beam_basis.y, .z = beam_basis.z.scale(flip) }, 1));

            if (axle.shaft) |shaft| b.add(shaft.part, between(world(pos, basis, shaft.from), world(middle, beam_basis, shaft.to), basis.y, shaft.rest));

            if (axle.tie) |part_tie| {
                const slide = -steer * 0.17;

                b.add(part_tie, between(world(middle, beam_basis, .{ .x = 0.7 + slide, .y = 0.02, .z = 0.17 }), world(middle, beam_basis, .{ .x = -0.7 + slide, .y = 0.02, .z = 0.17 }), basis.y, 1.4));
            }
        }

        for (0..2) |k| {
            const side: f32 = if (k == 0) 1 else -1;
            const hub = stance.centre[i * 2 + k];
            const lock: f32 = if (axle.steer) -steer else 0;
            var foot: Vec3 = hub;

            for (axle.links, 0..) |link, n| {
                const inner = world(pos, basis, mirrored(link.a, side));
                const reach = mirrored(link.b, side);
                const outer = world(hub, beam_basis, if (link.steer) turned(reach, lock) else reach);

                b.add(link.part, between(inner, outer, basis.y, link.rest));

                if (axle.shock.link) |on| {
                    if (on == n) foot = inner.lerp(outer, axle.shock.at).add(basis.y.scale(axle.shock.lift));
                }
            }

            const shock = &axle.shock;

            if (shock.link == null) foot = world(hub, beam_basis, mirrored(shock.hub, side));

            const top = world(pos, basis, mirrored(shock.top, side));
            const run = foot.sub(top);
            const long = @max(run.length(), 0.01);
            const way = run.scale(1 / long);
            const coil = shock.rest - shock.seat[0] - shock.seat[1];

            if (stance.sleeve_only) {
                // On mobile the single outer sleeve spans the shock in marine
                // mode. The stock sleeve mesh ends at 60% of resting travel.
                b.add(shock.parts[0], between(top, foot, basis.z, 0.60 * shock.rest));
            } else {
                b.add(shock.parts[0], between(top, foot, basis.z, long));
                b.add(shock.parts[1], between(foot, top, basis.z, long));
                b.add(shock.parts[2], between(top.add(way.scale(shock.seat[0])), foot.sub(way.scale(shock.seat[1])), basis.z, coil));
            }

            var knuckle = beam_basis;

            if (lock != 0) {
                knuckle.x = world(.{}, beam_basis, turned(.{ .x = 1 }, lock));
                knuckle.z = world(.{}, beam_basis, turned(.{ .z = 1 }, lock));
            }

            b.add(axle.knuckle, mesh.transform(hub, .{ .x = knuckle.x.scale(side), .y = knuckle.y, .z = knuckle.z.scale(side) }, 1));
        }
    }

    const hands = handBasis(rig, basis);
    const c = @cos(turn);
    const sn = @sin(turn);

    b.add(rig.wheel, mesh.transform(world(pos, basis, rig.wheel_at), .{ .x = hands.x.scale(c).add(hands.y.scale(sn)), .y = hands.y.scale(c).sub(hands.x.scale(sn)), .z = hands.z }, 1));

    for (rig.whips, 0..) |at, k| {
        const foot = world(pos, basis, at);
        const sway = s.whip.scale(if (k == 0) 1 else 0.93);
        const tip = foot.add(basis.y.scale(rig.whip_len)).add(basis.x.scale(sway.x * rig.whip_len)).add(basis.z.scale((sway.z - 0.1) * rig.whip_len));

        b.add(rig.whip, between(foot, tip, basis.z, rig.whip_len));
    }

    for (0..rig.parts.len) |i| {
        const model = a.part(@intCast(i), fine) orelse continue;
        var from: usize = 0;

        while (from < b.count[i]) : (from += 4) pen(context, model, b.list[i][from..@min(from + 4, b.count[i])]);
    }
}

pub fn parked(kind: usize) Stance {
    const rig = &data.rigs[kind - first];
    var out: Stance = .{ .centre = undefined, .travel = @splat(0), .load = @splat(0), .frame = @splat(Basis.world) };

    for (0..4) |w| out.centre[w] = mirrored(rig.axles[w / 2].hub, if (w % 2 == 0) 1 else -1);

    return out;
}

pub fn seat(kind: u8, place: u8) Vec3 {
    const at = data.rigs[kind - first].seat;

    return mirrored(at, if (place % 2 == 0) 1 else -1);
}

pub fn rider(v: vehicle.Vehicle, place: u8) ride.Targets {
    const rig = &data.rigs[v.kind - first];
    const at = seat(v.kind, place).add(.{ .y = 0.055, .z = 0.03 });
    const front = rig.wheel_at.z;
    const low = rig.seat.y;
    const squash = std.math.clamp(-v.rush.squash / 0.2, -0.6, 1);
    const sway = std.math.clamp(v.body_roll * 1.6, -0.14, 0.14);
    var pose: ride.Targets = .{
        .seat = at,
        .hands = undefined,
        .feet = undefined,
        .toes = .{ -0.5, -0.5 },
        .knees = .{ 0.28, 0.28 },
        .lean = -0.2 + 0.12 * @max(squash, 0),
        .hold = if (place == 0) .wheel else .waist,
        .act = .{ .hips = .{ .y = -0.03 * squash }, .head = .{ if (place == 0) -std.math.clamp(v.steer * 0.7, -0.4, 0.4) else 0, 0.12 + 0.12 * @max(squash, 0) }, .tilt = -sway },
    };

    for (0..2) |i| {
        const side: f32 = if (i == 0) 1 else -1;

        pose.feet[i] = .{ .x = at.x * 0.62 + side * 0.065, .y = low - 0.05, .z = front + 0.35 };

        if (place == 0) {
            const hands = handBasis(rig, Basis.world);
            const angle = (if (i == 0) std.math.pi - 0.22 else @as(f32, 0.22)) + std.math.clamp(turnOf(v), -1.15, 1.15);
            const r: f32 = 0.152;

            pose.hands[i] = rig.wheel_at.add(hands.x.scale(@cos(angle) * r)).add(hands.y.scale(@sin(angle) * r));
            pose.grips[i] = hands.x.scale(-@sin(angle)).add(hands.y.scale(@cos(angle))).scale(-side);
        } else {
            pose.hands[i] = .{ .x = at.x + side * 0.17, .y = low + 0.2, .z = at.z + 0.32 };
        }
    }

    return pose;
}
