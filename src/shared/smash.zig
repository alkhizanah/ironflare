const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
const ramps = @import("ramps.zig");
const solids = @import("solids.zig");
const grid = @import("grid.zig");

const Vec3 = math.Vec3;

pub const lasts: f32 = 2.05;
pub const hard: f32 = 26;
pub const blunt: f32 = 15;
pub const belly: f32 = 12;

const pull: f32 = 22;
const bounce: f32 = 0.24;
const ground_bounce: f32 = 0.3;
const ground_grip: f32 = 0.55;
const wall_grip: f32 = 0.35;
const substeps = 3;
const pitch_cap: f32 = 5.2;
const yaw_cap: f32 = 6.5;
const roll_cap: f32 = 9;

pub const Cause = enum(u8) { wall, landing };

pub const Pose = struct { x: Vec3 = .{ .x = 1 }, y: Vec3 = .{ .y = 1 }, z: Vec3 = .{ .z = 1 } };

pub const Box = struct { hx: f32, hy: f32, hz: f32, ride: f32 };

pub const Hit = struct { at: Vec3 = .{}, n: Vec3 = .{}, force: f32 = 0 };

pub const Smash = struct {
    left: f32 = 0,
    age: f32 = 0,
    cause: Cause = .wall,
    serial: u8 = 0,
    into: f32 = 0,
    n: Vec3 = .{},
    dent: Vec3 = .{},
    push: Vec3 = .{},
    at: Vec3 = .{},
    was: Vec3 = .{},
    vel: Vec3 = .{},
    spin: Vec3 = .{},
    pose: Pose = .{},
    pose_was: Pose = .{},
    first: Hit = .{},
    knock: Hit = .{},
    knocks: u8 = 0,
    scrape: Hit = .{},

    pub fn on(s: *const Smash) bool {
        return s.left > 0;
    }

    pub fn spent(s: *const Smash) bool {
        return s.age > 0 and s.left <= 0;
    }

    pub fn eased(s: *const Smash, alpha: f32) struct { at: Vec3, pose: Pose } {
        const z = s.pose_was.z.lerp(s.pose.z, alpha).normalize();
        const y = s.pose_was.y.lerp(s.pose.y, alpha);
        const x = y.cross(z).normalize();

        return .{ .at = s.was.lerp(s.at, alpha), .pose = .{ .x = x, .y = z.cross(x), .z = z } };
    }

    pub fn origin(s: *const Smash, box: Box) Vec3 {
        return s.at.sub(s.pose.y.scale(box.hy + box.ride));
    }
};

fn soft(v: f32) f32 {
    return std.math.clamp(v * 2.6, -1, 1);
}

pub fn wrecks(speed: f32, into: f32) bool {
    return into > hard or (into > blunt and into > speed * 0.72);
}

pub fn begin(s: *Smash, box: Box, com: Vec3, pose: Pose, vel: Vec3, n: Vec3, into: f32, cause: Cause) void {
    const serial = s.serial +% 1;
    const side = -soft(n.dot(pose.x));
    const along = -soft(n.dot(pose.z));
    const low: f32 = if (cause == .landing) -1 else -0.45;
    const local = Vec3{ .x = box.hx * side, .y = box.hy * low, .z = box.hz * (if (cause == .landing) @as(f32, 1) else along) };
    const arm = pose.x.scale(local.x).add(pose.y.scale(local.y)).add(pose.z.scale(local.z));

    s.* = .{
        .left = lasts,
        .cause = cause,
        .serial = serial,
        .into = into,
        .n = n,
        .dent = local,
        .push = .{ .x = n.dot(pose.x), .y = n.dot(pose.y), .z = n.dot(pose.z) },
        .at = com,
        .was = com,
        .vel = vel,
        .pose = pose,
        .pose_was = pose,
        .first = .{ .at = com.add(arm), .n = n, .force = into },
    };

    if (cause == .landing) {
        strike(s, box, arm, n, ground_bounce, ground_grip);
        s.vel.y = std.math.clamp(s.vel.y, 2.4, 6);
    } else {
        const drag = std.math.clamp(0.82 - into * 0.006, 0.4, 0.8);

        strike(s, box, arm, n, bounce, wall_grip);

        const out = s.vel.dot(n);
        const kept = s.vel.sub(n.scale(out)).scale(drag);

        s.vel = kept.add(n.scale(std.math.clamp(out, 2.2, 6.5)));
        s.vel.y = std.math.clamp(1.8 + into * 0.095, 2.8, 7.4);
        s.spin = s.spin.scale(1.4);
    }

    calm(s);
    clear(s);
}

fn clear(s: *Smash) void {
    for (0..3) |_| {
        const low = Vec3{ .x = s.at.x, .y = s.at.y - 0.7, .z = s.at.z };
        const out = solids.escape(low, 0.35, 1.4) orelse if (solids.overlap(low, 0.15, 1.4) > 0) Vec3{ .y = 0.5 } else return;

        if (solids.crown(low, 1.1)) |y| {
            const seat = Vec3{ .x = low.x, .y = y, .z = low.z };

            if (solids.overlap(seat, 0.35, 1.4) + solids.overlap(seat, 0.15, 1.4) == 0) {
                s.at.y = y + 0.7;
                s.vel.y = @max(s.vel.y, 0);

                return;
            }
        }

        const n = out.normalize();
        const v = s.vel.dot(n);

        s.at = s.at.add(out);

        if (v < 0) s.vel = s.vel.sub(n.scale(v * 1.2));
    }
}

fn calm(s: *Smash) void {
    const p = pitch_cap * std.math.tanh(s.spin.dot(s.pose.x) / pitch_cap);
    const y = yaw_cap * std.math.tanh(s.spin.dot(s.pose.y) / yaw_cap);
    const r = roll_cap * std.math.tanh(s.spin.dot(s.pose.z) / roll_cap);

    s.spin = s.pose.x.scale(p).add(s.pose.y.scale(y)).add(s.pose.z.scale(r));
}

fn ease(s: *const Smash, box: Box, v: Vec3) Vec3 {
    const ix = 3 / (box.hy * box.hy + box.hz * box.hz);
    const iy = 3 / (box.hx * box.hx + box.hz * box.hz);
    const iz = 3 / (box.hx * box.hx + box.hy * box.hy) * 0.6;

    return s.pose.x.scale(v.dot(s.pose.x) * ix).add(s.pose.y.scale(v.dot(s.pose.y) * iy)).add(s.pose.z.scale(v.dot(s.pose.z) * iz));
}

fn strike(s: *Smash, box: Box, arm: Vec3, n: Vec3, spring: f32, grip: f32) void {
    const v = s.vel.add(s.spin.cross(arm));
    const into = v.dot(n);

    if (into >= 0) return;

    const twist = arm.cross(n);
    const heft = 1 + ease(s, box, twist).cross(arm).dot(n);
    const j = -(1 + (if (into < -1.2) spring else 0)) * into / heft;
    const slide = v.sub(n.scale(into));
    const pace = slide.length();
    var push = n.scale(j);

    if (pace > 0.05) {
        const t = slide.scale(1 / pace);
        const load = 1 + ease(s, box, arm.cross(t)).cross(arm).dot(t);

        push = push.sub(t.scale(@min(pace / load, j * grip)));
    }

    s.vel = s.vel.add(push);
    s.spin = s.spin.add(ease(s, box, arm.cross(push)));
}

fn floorAt(p: Vec3) f32 {
    const soil = @max(terrain.height(p.x, p.z), solids.crown(p, 0.6) orelse -1e9);

    return if (ramps.height(p.x, p.z, p.y + 0.6)) |deck| @max(deck, soil) else soil;
}

fn walled(pieces: []const map.Piece, p: Vec3) bool {
    const box: @import("geom.zig").Rect = .{ .min_x = p.x - 0.15, .max_x = p.x + 0.15, .min_z = p.z - 0.15, .max_z = p.z + 0.15 };
    var close = grid.rect(pieces, box);

    while (close.next()) |pc| {
        const top = pc.shape.topOver(box) orelse continue;

        if (top > p.y and pc.shape.bottom() < p.y) return true;
    }

    return false;
}

fn railNormal(p: Vec3) Vec3 {
    const e: f32 = 0.25;
    const n = Vec3{ .x = terrain.rail(p.x + e, p.z) - terrain.rail(p.x - e, p.z), .z = terrain.rail(p.x, p.z + e) - terrain.rail(p.x, p.z - e) };

    return n.normalize();
}

pub fn step(s: *Smash, box: Box, pieces: []const map.Piece, dt: f32) f32 {
    var jolt: f32 = 0;

    s.was = s.at;
    s.pose_was = s.pose;
    s.age += dt;
    s.left = @max(0, s.left - dt);
    s.scrape.force = 0;

    const h = dt / @as(f32, substeps);

    for (0..substeps) |_| {
        s.vel.y -= pull * h;

        const from = s.at;

        s.at = s.at.add(s.vel.scale(h));
        turn(s, h);
        jolt = @max(jolt, walls(s, box, pieces, from));
        jolt = @max(jolt, ground(s, box));
    }

    clear(s);

    if (jolt > 2.2) {
        s.knock.force = jolt;
        s.knocks +%= 1;
    }

    return jolt;
}

fn turn(s: *Smash, h: f32) void {
    const w = s.spin.scale(h);

    s.pose.z = s.pose.z.add(w.cross(s.pose.z)).normalize();
    s.pose.y = s.pose.y.add(w.cross(s.pose.y));
    s.pose.x = s.pose.y.cross(s.pose.z).normalize();
    s.pose.y = s.pose.z.cross(s.pose.x);
}

const corners = [_][3]f32{
    .{ -1, -1, -1 },    .{ 1, -1, -1 },    .{ -1, -1, 1 },     .{ 1, -1, 1 },
    .{ -0.8, 1, -0.5 }, .{ 0.8, 1, -0.5 }, .{ -0.8, 1, 0.35 }, .{ 0.8, 1, 0.35 },
};

fn armOf(s: *const Smash, box: Box, c: [3]f32) Vec3 {
    return s.pose.x.scale(c[0] * box.hx).add(s.pose.y.scale(c[1] * box.hy)).add(s.pose.z.scale(c[2] * box.hz));
}

fn ground(s: *Smash, box: Box) f32 {
    var jolt: f32 = 0;
    var deep: f32 = 0;
    var touching = false;

    for (corners) |c| {
        const arm = armOf(s, box, c);
        const p = s.at.add(arm);
        const pen = floorAt(p) - p.y;

        if (pen <= 0) continue;

        const n = if (p.y > terrain.height(p.x, p.z) + 0.3) math.up else terrain.normal(p.x, p.z);
        const v = s.vel.add(s.spin.cross(arm));
        const into = -v.dot(n);
        const slide = v.add(n.scale(into)).length();

        deep = @max(deep, pen);
        touching = true;

        if (into > jolt) {
            jolt = into;
            s.knock.at = p;
            s.knock.n = n;
        }

        if (slide > 3 and slide > s.scrape.force) s.scrape = .{ .at = p, .n = v, .force = slide };

        strike(s, box, arm, n, ground_bounce, ground_grip);
    }

    if (deep > 0) s.at.y += deep * 0.7;

    if (touching) {
        s.spin = s.spin.scale(0.988).add(topple(s.pose.z, 0.3, 30)).add(topple(s.pose.x, 0.55, if (box.hx > box.hy) 16 else 0));
        s.vel.x *= 0.996;
        s.vel.z *= 0.996;
    }

    return jolt;
}

fn topple(axis: Vec3, steady: f32, pace: f32) Vec3 {
    const lift = @abs(axis.y) - steady;
    const flat = Vec3{ .x = axis.x, .z = axis.z };

    if (lift <= 0 or flat.length() < 1e-4) return .{};

    return axis.cross(flat.normalize()).normalize().scale(pace * (0.35 + lift) / 180);
}

fn walls(s: *Smash, box: Box, pieces: []const map.Piece, from: Vec3) f32 {
    var jolt: f32 = 0;

    for (corners) |c| {
        const arm = armOf(s, box, c);
        const p = s.at.add(arm);
        const gap = terrain.rail(p.x, p.z);

        if (gap >= 0 or gap < -3 or p.y > terrain.height(p.x, p.z) + 1.3) continue;

        const n = railNormal(p);

        jolt = @max(jolt, bump(s, box, arm, p, n));
        s.at = s.at.add(n.scale(@min(-gap, 0.4)));
    }

    const core = terrain.rail(s.at.x, s.at.z);

    if (core < box.hx and core > -6) {
        const n = railNormal(s.at);

        s.at = s.at.add(n.scale(box.hx - core));

        const v = s.vel.dot(n);

        if (v < 0) s.vel = s.vel.sub(n.scale(v * 1.2));
    }

    for (solids.fencesNear(s.at)) |k| {
        const gap = solids.fenceGap(k, from, s.at) orelse continue;

        if (gap.room >= box.hx) continue;

        jolt = @max(jolt, bump(s, box, gap.n.scale(-box.hx), s.at.sub(gap.n.scale(box.hx)), gap.n));
        s.at = s.at.add(gap.n.scale(box.hx - gap.room));
    }

    clear(s);

    const feet = Vec3{ .x = s.at.x, .y = s.at.y - box.hx, .z = s.at.z };
    const old = Vec3{ .x = from.x, .y = feet.y, .z = from.z };

    if (!solids.blocked(old, feet, box.hx * 1.15, box.hx * 2) and !walled(pieces, s.at)) return jolt;

    var out: Vec3 = .{};

    for (0..8) |k| {
        const angle = @as(f32, @floatFromInt(k)) * std.math.pi / 4.0;
        const dir = Vec3{ .x = @cos(angle), .z = @sin(angle) };

        if (solids.overlap(feet.add(dir.scale(0.9)), box.hx, box.hx * 2) == 0 and !walled(pieces, s.at.add(dir.scale(0.9)))) out = out.add(dir);
    }

    const flat = Vec3{ .x = s.vel.x, .z = s.vel.z };
    const n = if (out.length() > 0.2) out.normalize() else if (flat.length() > 0.1) flat.normalize().scale(-1) else return jolt;

    jolt = @max(jolt, bump(s, box, n.scale(-box.hx), s.at.sub(n.scale(box.hx)), n));
    s.at.x = from.x + n.x * 0.05;
    s.at.z = from.z + n.z * 0.05;

    const v = s.vel.dot(n);

    if (v < 0) s.vel = s.vel.sub(n.scale(v * 1.2));

    return jolt;
}

fn bump(s: *Smash, box: Box, arm: Vec3, p: Vec3, n: Vec3) f32 {
    const v = s.vel.add(s.spin.cross(arm));
    const into = -v.dot(n);

    if (into <= 0) return 0;

    strike(s, box, arm, n, bounce, wall_grip);
    s.knock.at = p;
    s.knock.n = n;

    return into;
}
