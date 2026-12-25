const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const game_mod = @import("game.zig");
const strikeart = @import("strikeart.zig");
const dronemodels = @import("dronemodels.zig");
const dronematch = @import("dronematch.zig");
const fpvcam = @import("fpvcam.zig");
const render = @import("render.zig");

const math = shared.math;
const drone = shared.drone;
const strike = shared.dronestrike;
const terrain = shared.terrain;
const movement = shared.movement;
const world = shared.world;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const View = game_mod.View;

pub const rate: f32 = movement.tick_rate / 2;
pub const seats = dronematch.max_fighters;
pub const no_gap: f32 = 99;

const seconds = 45;
const depth = seconds * 30;
const ground_every = 3;
const ground_depth = depth / ground_every;
const jump_reach: f32 = 6;

pub const Pose = struct { pos: Vec3 = .{}, x: [3]i16 = .{ 0, 0, 0 }, z: [3]i16 = .{ 0, 0, 0 }, kind: u8 = 0, shown: bool = false, whole: bool = true };

pub const Own = struct { at: f32 = 0, look: [2]f32 = .{ 0, 0 }, bank: f32 = 0, power: f32 = 0, speed: f32 = 0, gap: f32 = no_gap, signal: f32 = 1 };

pub const Cam = enum { fpv, chase, tripod, orbit, high, duel };

pub const Foe = struct { who: u8 = 255, pos: Vec3 = .{}, at: f32 = -1 };

pub const Rig = struct { cam: Cam = .chase, place: Vec3 = .{}, turn: f32 = 0, from: f32 = 0, hot: f32 = -1, foe: Foe = .{}, tight: bool = false };

pub var poses: [depth][seats]Pose = undefined;
pub var owns: [depth]Own = undefined;
pub var clock: f32 = 0;

var taken: usize = 0;
var ticks: u32 = 0;
var ground: [ground_depth][strike.max_targets]strike.NetTarget = undefined;
var ground_count: usize = 0;
var stage: strike.Field = .{};
var burnt: [strike.max_targets]f32 = @splat(0);
var fov: f32 = 60;

pub const bytes = @sizeOf(@TypeOf(poses)) + @sizeOf(@TypeOf(owns)) + @sizeOf(@TypeOf(ground)) + @sizeOf(strike.Field);

fn short(v: f32) i16 {
    return @intFromFloat(std.math.clamp(v, -1, 1) * 32767);
}

fn pack(v: Vec3) [3]i16 {
    return .{ short(v.x), short(v.y), short(v.z) };
}

fn unpack(v: [3]i16) Vec3 {
    return .{ .x = @as(f32, @floatFromInt(v[0])) / 32767, .y = @as(f32, @floatFromInt(v[1])) / 32767, .z = @as(f32, @floatFromInt(v[2])) / 32767 };
}

pub fn wipe() void {
    taken = 0;
    ticks = 0;
    clock = 0;
    ground_count = 0;
}

pub fn turn() bool {
    ticks +%= 1;
    clock += movement.dt;

    return ticks % 2 == 0;
}

pub fn put(own: Own) void {
    const row = taken % depth;

    poses[row] = @splat(.{});
    owns[row] = own;
    owns[row].at = clock;
    taken += 1;
}

pub fn seat(i: usize, at: Vec3, b: Basis, kind: dronemodels.Kind, whole: bool) void {
    poses[(taken - 1) % depth][i] = .{ .pos = at, .x = pack(b.x), .z = pack(b.z), .kind = @backingInt(kind), .shown = true, .whole = whole };
}

pub fn targets(f: *const strike.Field) void {
    ground_count = f.count;

    if (f.count == 0 or (taken - 1) % ground_every != 0) return;

    const row = &ground[(taken - 1) % depth / ground_every];

    for (f.targets[0..f.count], row[0..f.count]) |*t, *out| out.* = strike.pack(t);
}

pub fn samples() usize {
    return @min(taken, depth);
}

pub fn sample(i: usize) *const Own {
    return &owns[(taken - samples() + i) % depth];
}

pub fn dead(i: usize) bool {
    return !poses[(taken - samples() + i) % depth][0].whole;
}

pub fn firstAt() f32 {
    return if (taken == 0) 0 else sample(0).at;
}

pub fn lastAt() f32 {
    return if (taken == 0) 0 else sample(samples() - 1).at;
}

const Spot = struct { i: [4]usize, k: f32 };

fn locate(at: f32) Spot {
    const n = samples();
    const base = taken - n;
    const t = std.math.clamp((at - firstAt()) * rate, 0, @as(f32, @floatFromInt(n - 1)));
    const i: usize = @intFromFloat(@floor(t));

    return .{ .i = .{ (base + (i -| 1)) % depth, (base + i) % depth, (base + @min(i + 1, n - 1)) % depth, (base + @min(i + 2, n - 1)) % depth }, .k = t - @floor(t) };
}

pub fn mixed(a: f32, b: f32, k: f32) f32 {
    return a + (b - a) * k;
}

fn curve(a: f32, b: f32, c: f32, d: f32, k: f32) f32 {
    return b + 0.5 * k * (c - a + k * (2 * a - 5 * b + 4 * c - d + k * (3 * (b - c) + d - a)));
}

fn near(a: Pose, b: Pose) bool {
    return a.shown and b.shown and a.pos.sub(b.pos).length() < jump_reach;
}

fn glide(s: Spot, who: usize) Vec3 {
    const b = poses[s.i[1]][who];
    var a = poses[s.i[0]][who];
    var c = poses[s.i[2]][who];
    var d = poses[s.i[3]][who];

    if (!near(b, c)) return b.pos;
    if (!near(a, b)) a = b;
    if (!near(c, d)) d = c;
    if (!c.shown) c = b;

    return .{ .x = curve(a.pos.x, b.pos.x, c.pos.x, d.pos.x, s.k), .y = curve(a.pos.y, b.pos.y, c.pos.y, d.pos.y, s.k), .z = curve(a.pos.z, b.pos.z, c.pos.z, d.pos.z, s.k) };
}

pub fn posAt(at: f32) Vec3 {
    return glide(locate(at), 0);
}

pub fn seatAt(who: usize, at: f32) ?Vec3 {
    const s = locate(at);

    return if (poses[s.i[1]][who].shown) glide(s, who) else null;
}

pub fn foeAt(foe: Foe, at: f32) Vec3 {
    if (foe.who >= seats or at >= foe.at) return foe.pos;

    return seatAt(foe.who, at) orelse foe.pos;
}

pub fn foeSince(foe: Foe, from: f32) f32 {
    if (foe.who >= seats) return from;

    var at = foe.at - 1.5 / rate;
    var last = seatAt(foe.who, at) orelse return from;

    while (at > from) {
        const was = seatAt(foe.who, at - 1 / rate) orelse break;

        if (was.sub(last).length() > jump_reach) break;

        last = was;
        at -= 1 / rate;
    }

    return @max(from, at);
}

fn steady(foe: Foe, at: f32) Vec3 {
    var sum: Vec3 = .{};

    for (0..7) |i| sum = sum.add(foeAt(foe, at + (@as(f32, @floatFromInt(i)) - 3) * 0.08));

    return sum.scale(1.0 / 7.0);
}

pub fn ownAt(at: f32) Own {
    const s = locate(at);
    const o = [4]Own{ owns[s.i[0]], owns[s.i[1]], owns[s.i[2]], owns[s.i[3]] };
    const b = o[1];
    const c = if (near(poses[s.i[1]][0], poses[s.i[2]][0])) o[2] else b;
    var look: [2]f32 = undefined;

    for (&look, 0..) |*v, j| v.* = if (@abs(o[0].look[j] - c.look[j]) > 1 or @abs(o[3].look[j] - c.look[j]) > 1) mixed(b.look[j], c.look[j], s.k) else curve(o[0].look[j], b.look[j], c.look[j], o[3].look[j], s.k);

    return .{ .at = at, .look = look, .bank = mixed(b.bank, c.bank, s.k), .power = mixed(b.power, c.power, s.k), .speed = mixed(b.speed, c.speed, s.k), .gap = @min(b.gap, c.gap), .signal = mixed(b.signal, c.signal, s.k) };
}

fn basisOf(a: Pose, b: Pose, k: f32) Basis {
    const z = unpack(a.z).lerp(unpack(b.z), k).normalize();
    const side = unpack(a.x).lerp(unpack(b.x), k);
    const y = z.cross(side).normalize();

    return .{ .x = y.cross(z), .y = y, .z = z };
}

pub fn bodyAt(at: f32) Basis {
    const s = locate(at);
    const a = poses[s.i[1]][0];

    return basisOf(a, if (near(a, poses[s.i[2]][0])) poses[s.i[2]][0] else a, s.k);
}

pub fn wholeAt(at: f32) bool {
    return poses[locate(at).i[1]][0].whole;
}

pub fn kindAt(at: f32) dronemodels.Kind {
    return @fromBackingInt(@intCast(poses[locate(at).i[1]][0].kind));
}

pub fn heading(at: f32) Vec3 {
    const d = posAt(at + 0.12).sub(posAt(at - 0.2));

    if (d.length() < 0.05) return math.lookDir(ownAt(at).look[0], 0);

    return d.normalize();
}

pub fn stretch(hot: f32, before: f32, after: f32) [2]f32 {
    const n = samples();
    const mid: usize = @intFromFloat(std.math.clamp((hot - firstAt()) * rate, 0, @as(f32, @floatFromInt(n - 1))));
    const back: usize = @intFromFloat(before * rate);
    const on: usize = @intFromFloat(after * rate);
    const base = taken - n;
    var a = mid;
    var b = mid;

    while (a > 0 and mid - a < back and near(poses[(base + a - 1) % depth][0], poses[(base + a) % depth][0])) a -= 1;

    while (b + 1 < n and b - mid < on and near(poses[(base + b) % depth][0], poses[(base + b + 1) % depth][0])) b += 1;

    return .{ sample(a).at, sample(b).at };
}

pub fn open(from: Vec3, to: Vec3) bool {
    const d = to.sub(from);
    const far = d.length();

    if (far < 0.05) return true;

    return movement.raycast(world.pieces, from, d.scale(1 / far), far) == null;
}

pub fn tripod(from: f32, to: f32, hot: f32) Vec3 {
    const mid = posAt(hot);
    const ahead = heading(hot);
    const base = std.math.atan2(ahead.x, ahead.z);
    var best = mid.add(.{ .y = 2.5 });
    var score: f32 = -1;

    for ([_]f32{ 5.5, 9 }, 0..) |d, ring| {
        for (0..8) |i| {
            const a = base + 0.5 + @as(f32, @floatFromInt(i)) * std.math.tau / 8.0;

            for ([_]f32{ -0.6, 1.6 }) |rise| {
                var spot = mid.add(.{ .x = @sin(a) * d, .y = rise, .z = @cos(a) * d });

                spot.y = @max(spot.y, @max(terrain.height(spot.x, spot.z), terrain.waterSurface(spot.x, spot.z) orelse -1e9) + 0.5);

                var clear: f32 = 0;

                for (0..7) |k| {
                    const t = mixed(from, to, @as(f32, @floatFromInt(k)) / 6);

                    if (open(posAt(t), spot)) clear += if (@abs(t - hot) < 0.5) 2 else 1;
                }

                clear += 0.8 * @cos(a - base) - 0.4 * @as(f32, @floatFromInt(ring)) - @as(f32, if (rise > 0) 0.3 else 0);

                if (clear <= score) continue;

                score = clear;
                best = spot;
            }
        }
    }

    return best;
}

fn aimed(eye: Vec3, at: Vec3) View {
    const f = at.sub(eye).normalize();
    const side = f.cross(math.up).normalize();

    return .{ .eye = eye, .forward = f, .right = side, .up = side.cross(f), .muzzle = at };
}

pub fn boom(from: Vec3, to: Vec3) Vec3 {
    const d = to.sub(from);
    const far = d.length();
    const dir = d.scale(1 / @max(far, 1e-3));
    const h = movement.raycast(world.pieces, from, dir, far + 0.25) orelse return to;

    return from.add(dir.scale(@max(0.35, h.t - 0.25)));
}

pub fn wide(tight: bool) f32 {
    const h: f32 = @floatFromInt(@max(1, rl.GetScreenHeight()));
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const all = if (w < 2) 16.0 / 9.0 else w / h;

    return if (tight) all / 2 else all;
}

pub fn seen(v: View, fovy: f32, aspect: f32, p: Vec3) [2]f32 {
    const d = p.sub(v.eye);
    const deep = d.dot(v.forward);
    const tall = @tan(std.math.degreesToRadians(fovy) / 2);

    if (deep < 0.05) return .{ 9, 9 };

    return .{ d.dot(v.right) / (deep * tall * aspect), d.dot(v.up) / (deep * tall) };
}

pub fn within(at: [2]f32, room: f32) bool {
    return @abs(at[0]) <= room and @abs(at[1]) <= room;
}

pub fn lens() f32 {
    return fov;
}

const duel_long = 58.0;

fn shooter(head: f32, hot: f32) Vec3 {
    var sum: Vec3 = .{};

    for (0..7) |i| sum = sum.add(posAt(@min(hot, head + (@as(f32, @floatFromInt(i)) - 3) * 0.08)));

    return sum.scale(1.0 / 7.0);
}

fn bent(eye: Vec3, from: Vec3, to: Vec3, angle: f32) View {
    const side = to.sub(from.scale(from.dot(to)));
    const long = side.length();

    if (long < 1e-3) return aimed(eye, eye.add(from));

    return aimed(eye, eye.add(from.scale(@cos(angle))).add(side.scale(@sin(angle) / long)));
}

fn widest(at: [2]f32) f32 {
    return @max(@abs(at[0]), @abs(at[1]));
}

fn duel(rig: Rig, head: f32) View {
    const hold = steady(rig.foe, head);
    const victim = foeAt(rig.foe, head);
    const killer = shooter(head, rig.hot);
    const eye = boom(hold, hold.add(rig.place));
    const near_dir = victim.sub(eye).normalize();
    const far_dir = killer.sub(eye).normalize();
    const aspect = wide(rig.tight);
    const half = std.math.acos(std.math.clamp(near_dir.dot(far_dir), -1, 1)) * 0.36;
    const middle = bent(eye, near_dir, far_dir, half);
    const edge = @max(widest(seen(middle, duel_long, aspect, victim)), widest(seen(middle, duel_long, aspect, killer)));
    const lost = math.clamp01((edge - 0.8) / 0.5);
    const out = bent(eye, near_dir, far_dir, @min(half, 0.6) * (1 - lost * lost * (3 - 2 * lost)));
    const a = widest(seen(out, 90, aspect, victim));
    const b = widest(seen(out, 90, aspect, killer));
    const need = @max(a, @min(b, 0.55) * (1 - lost));

    fov = std.math.clamp(std.math.radiansToDegrees(2 * std.math.atan(need / 0.74)), 34 + 12 * pulled(rig.hot, head), duel_long);

    return out;
}

pub fn duelSpot(foe: Foe, from: f32, to: f32, prefer: f32, tight: bool) Vec3 {
    const killer = posAt(foe.at);
    var line = foe.pos.sub(killer);

    line.y = 0;

    if (line.length() < 1.5) line = heading(foe.at - 0.4);

    line.y = 0;

    const base = std.math.atan2(line.x, line.z);
    const room: f32 = if (foe.who < seats) 1 else 2;
    var best: Vec3 = .{ .y = 5 };
    var score: f32 = -1e9;

    for ([_]f32{ 6, 4.2, 8.5 }, 0..) |d, ring| {
        for ([_]f32{ 0.35, 0.6, 0.95, 1.4, 2.1 }) |bend| {
            for ([_]f32{ 1, -1 }) |side| {
                for ([_]f32{ 0.5, 1.7, 3.2 }) |rise| {
                    const a = base + bend * side;
                    const off = Vec3{ .x = @sin(a) * d * room, .y = rise * room, .z = @cos(a) * d * room };
                    var got = 0.8 * @cos(bend - prefer) - 0.3 * @as(f32, @floatFromInt(ring)) - 0.15 * rise;

                    for (0..7) |k| {
                        const t = mixed(from, to, @as(f32, @floatFromInt(k)) / 6);
                        const hold = steady(foe, t);
                        const spot = hold.add(off);
                        const floor = @max(terrain.height(spot.x, spot.z), terrain.waterSurface(spot.x, spot.z) orelse -1e9);

                        if (spot.y < floor + 0.4 or !open(hold.add(.{ .y = 0.25 }), spot)) got -= if (@abs(t - foe.at) < 0.6) 6 else 2;
                    }

                    const rig: Rig = .{ .cam = .duel, .place = off, .hot = foe.at, .foe = foe, .tight = tight };
                    const v = duel(rig, foe.at - 0.02);

                    got -= (fov - 34) / 16;

                    for ([_]Vec3{ killer, foe.pos }) |p| {
                        const at = seen(v, fov, wide(tight), p);

                        if (at[0] > 0.35 and at[1] < -0.5) got -= 2;
                    }

                    if (within(seen(v, fov, wide(tight), killer), 0.95)) got += if (open(killer, v.eye)) 2.5 else 1;
                    if (got <= score) continue;

                    score = got;
                    best = off;
                }
            }
        }
    }

    return best;
}

fn pulled(hot: f32, head: f32) f32 {
    const t = math.clamp01((head - hot + 0.12) / 0.3);

    return t * t * (3 - 2 * t);
}

fn tele(far: f32, tall: f32) f32 {
    return std.math.clamp(std.math.radiansToDegrees(2 * std.math.atan(tall / @max(far, 0.5))), 14, 62);
}

pub fn shifted(v: View, across: f32) View {
    const aspect = @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight())));
    const turned = std.math.atan(across * aspect * @tan(std.math.degreesToRadians(fov) / 2));
    const c = @cos(turned);
    const s = @sin(turned);
    var out = v;

    out.forward = v.forward.scale(c).sub(v.right.scale(s));
    out.right = v.right.scale(c).add(v.forward.scale(s));

    return out;
}

fn nose(head: f32) View {
    const at = posAt(head);

    fov = 0;

    if (!wholeAt(head)) {
        const b = bodyAt(head);

        return .{ .eye = at, .forward = b.z.neg(), .right = b.x, .up = b.y, .muzzle = at };
    }

    const o = ownAt(head);
    const f = math.lookDir(o.look[0], o.look[1]);
    const flat = f.cross(math.up).normalize();
    const up = flat.cross(f);
    const tipped = up.scale(@cos(o.bank)).add(f.cross(up).scale(@sin(o.bank)));

    return .{ .eye = at, .forward = f, .right = f.cross(tipped).normalize(), .up = tipped, .muzzle = at.add(f.scale(0.6)) };
}

pub fn view(rig: Rig, head: f32, ran: f32) View {
    const at = posAt(head);

    switch (rig.cam) {
        .fpv => return nose(head),
        .duel => return duel(rig, head),
        .chase => {
            const ahead = heading(head - 0.16);
            const flat = (Vec3{ .x = ahead.x, .y = ahead.y * 0.45, .z = ahead.z }).normalize();
            const back: f32 = if (rig.hot < 0 or wholeAt(rig.hot + 0.1)) 0 else pulled(rig.hot, head);
            const eye = boom(at, at.sub(flat.scale(2 + 3 * back)).add(.{ .y = 0.55 + 0.9 * back }));

            fov = 66;

            return aimed(eye, at.add(flat.scale(1.2)));
        },
        .tripod => {
            const drift = Vec3{ .x = @sin(ran * 0.9) * 0.03, .y = @sin(ran * 0.7) * 0.03, .z = @cos(ran * 0.8) * 0.03 };

            fov = tele(at.sub(rig.place).length(), if (wholeAt(rig.hot + 0.1)) 1.7 else 1.7 + 2.1 * pulled(rig.hot, head));

            return aimed(rig.place.add(drift), at);
        },
        .orbit => {
            const a = rig.turn + (head - rig.from) * 0.9;
            const eye = boom(at, at.add(.{ .x = @sin(a) * 2.3, .y = 0.7, .z = @cos(a) * 2.3 }));

            fov = 46;

            return aimed(eye, at);
        },
        .high => {
            const back = heading(@min(head, if (rig.hot > 0) rig.hot - 0.1 else head));
            const side = back.cross(math.up).normalize();
            const eye = boom(at, at.sub(back.scale(2.6)).add(side.scale(1.4)).add(.{ .y = 3.1 }));

            fov = 50;

            return aimed(eye, at);
        },
    }
}

pub fn finish(raw: View, rig: Rig, head: f32) View {
    var out = raw;

    fpvcam.on = rig.cam == .fpv;

    if (!fpvcam.on) {
        out.shoulder_fov = fov - render.base_fov;

        return out;
    }

    const o = ownAt(head);
    const before = ownAt(head - 0.05);

    fpvcam.motion = .{
        .yaw = std.math.clamp((o.look[0] - before.look[0]) / 0.05, -6, 6),
        .pitch = std.math.clamp((o.look[1] - before.look[1]) / 0.05, -6, 6),
        .rush = math.clamp01((o.speed - 9) / 22),
        .throttle = o.power,
        .signal = o.signal,
    };
    out.shoulder_fov = fpvcam.fovy(0) - render.base_fov;

    return out;
}

fn drawGround(r: *gfx.Renderer, head: f32, eye: Vec3) void {
    if (ground_count == 0) return;

    const n = samples();
    const base = taken - n;
    const i: usize = @intFromFloat(std.math.clamp((head - firstAt()) * rate, 0, @as(f32, @floatFromInt(n - 1))));
    const now = base + i;
    const a = &ground[now / ground_every * ground_every % depth / ground_every];
    const later = @min(now / ground_every + 1, (taken - 1) / ground_every) * ground_every;
    const b = &ground[later % depth / ground_every];
    const k = math.clamp01((@mod((head - firstAt()) * rate, 1) + @as(f32, @floatFromInt(now % ground_every))) / ground_every);

    if (now / ground_every * ground_every < base) return;

    stage.count = ground_count;

    for (stage.targets[0..ground_count], a[0..ground_count], b[0..ground_count], burnt[0..ground_count]) |*t, from, to, *burn| {
        const was = t.used and t.dead;

        strike.unpack(to, t);

        const end = t.pos;

        strike.unpack(from, t);

        if (end.sub(t.pos).length() < jump_reach) t.pos = t.pos.lerp(end, k);

        burn.* = if (!t.dead) 0 else if (was) burn.* + rl.GetFrameTime() else 0;
        t.burn = burn.*;
    }

    strikeart.draw(r, &stage, eye);
}

pub fn wreckLod(away: f32) usize {
    return if (away < 6) 0 else if (away < 20) 1 else 2;
}

pub fn draw(r: *gfx.Renderer, v: View, rig: Rig, head: f32, spin: f32) void {
    const s = locate(head);

    for (0..seats) |i| {
        const a = poses[s.i[1]][i];
        const b = poses[s.i[2]][i];

        if (!a.shown) continue;

        const kind: dronemodels.Kind = @fromBackingInt(@intCast(a.kind));

        if (!dronemodels.ready(kind)) continue;

        const at = glide(s, i);
        const basis = basisOf(a, if (near(a, b)) b else a, s.k);

        if (i == 0 and rig.cam == .fpv) {
            if (r.phase == .main) dronemodels.drawMounted(r, kind, v.eye, .{ .x = v.right, .y = v.up, .z = v.forward.neg() }, .{ .spin = spin, .whirl = if (a.whole) 1 else 0, .gone = !a.whole });

            continue;
        }

        if (a.whole) dronemodels.drawWorld(r, kind, at, basis, spin, v.eye) else if (gfx.sphereVisible(at, 0.6)) dronemodels.drawWith(r, kind, at.sub(.{ .y = drone.radius - 0.12 }), basis, .{ .gone = true }, wreckLod(at.sub(v.eye).length()));
    }

    drawGround(r, head, v.eye);
}

test "recorded axes survive packing" {
    const v = (Vec3{ .x = 0.3, .y = -0.8, .z = 0.52 }).normalize();
    const back = unpack(pack(v));

    try std.testing.expect(back.sub(v).length() < 1e-3);
}

test "the tape stays under a megabyte" {
    try std.testing.expect(bytes < 1 << 20);
}

test "the tape wraps, keeps the newest flight and never blends across a respawn" {
    wipe();

    defer wipe();

    const b: Basis = .world;

    for (0..(depth + 50) * 2) |i| {
        if (!turn()) continue;

        const t = @as(f32, @floatFromInt(i / 2));

        put(.{ .speed = t });
        seat(0, .{ .x = if (i / 2 < depth) t * 0.1 else 1000 }, b, dronemodels.fromCode(0), true);
    }

    try std.testing.expectEqual(depth, samples());
    try std.testing.expectApproxEqAbs(lastAt() - firstAt(), @as(f32, @floatFromInt(depth - 1)) / rate, 0.05);

    const cut = lastAt() - 49.5 / rate;
    const x = posAt(cut).x;

    try std.testing.expect(x < 200 or x > 999);
    try std.testing.expect(stretch(lastAt() - 60.0 / rate, 1, 20)[1] < cut + 0.05);
}

fn dogfight(gap: Vec3) Foe {
    wipe();

    const b: Basis = .world;

    for (0..240) |i| {
        clock = @as(f32, @floatFromInt(i)) / rate;

        const at = Vec3{ .x = 0.3 * @as(f32, @floatFromInt(i)), .y = 60 };

        put(.{ .speed = 9 });
        seat(0, at, b, dronemodels.fromCode(0), true);

        if (i < 150) seat(3, at.add(gap), b, dronemodels.fromCode(0), true);
    }

    const at: f32 = 149.5 / rate;

    return .{ .who = 3, .pos = (Vec3{ .x = 0.3 * 149.5, .y = 60 }).add(gap), .at = at };
}

test "a kill clip keeps the victim in view through the hit, and the shooter too when both fit" {
    defer wipe();

    for ([_]Vec3{ .{ .x = 0.4 }, .{ .z = 5 }, .{ .x = 18, .y = 3 }, .{ .x = -30, .y = -8, .z = 25 }, .{ .z = -80, .y = 12 }, .{ .x = 3, .y = 22 }, .{ .x = -3, .y = -25, .z = 2 } }) |gap| {
        for ([_]bool{ false, true }) |tight| {
            const foe = dogfight(gap);
            const place = duelSpot(foe, foe.at - 1.6, foe.at + 1.1, 0.5, tight);
            const rig: Rig = .{ .cam = .duel, .place = place, .hot = foe.at, .foe = foe, .tight = tight };

            for ([_]f32{ -1.6, -0.8, -0.3, 0, 0.3, 1 }) |off| {
                const v = view(rig, foe.at + off, 0);

                const at = seen(v, fov, wide(tight), foeAt(foe, foe.at + off));

                if (!within(at, 0.9)) std.debug.print("victim gap {any} tight {} off {d} at {any} lens {d}\n", .{ gap, tight, off, at, fov });

                try std.testing.expect(within(at, 0.9));
            }

            const v = view(rig, foe.at, 0);

            const own = seen(v, fov, wide(tight), posAt(foe.at));

            if (!tight and @abs(gap.y) < 15 and !within(own, 1)) std.debug.print("shooter gap {any} at {any} lens {d}\n", .{ gap, own, fov });

            if (!tight and @abs(gap.y) < 15) try std.testing.expect(within(own, 1));
        }
    }
}
