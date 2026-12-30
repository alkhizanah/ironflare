const std = @import("std");
const math = @import("math.zig");

const Vec3 = math.Vec3;
const clamp01 = math.clamp01;

pub const placement = @import("courtplace.zig");
pub const online = @import("badminton_match.zig");

pub const Mode = enum(u8) {
    duel = 3,
    squad = 4,

    pub fn fromByte(b: u8) ?Mode {
        return switch (b) {
            3 => .duel,
            4 => .squad,
            else => null,
        };
    }

    pub fn capacity(m: Mode) u8 {
        return if (m == .duel) 2 else 6;
    }
};

pub const net_height: f32 = 1.55;
pub const net_drop: f32 = 0.76;
pub const goal: u16 = 7;

pub const Size = struct { half_length: f32, half_width: f32 };

pub const single: Size = .{ .half_length = 6.7, .half_width = 2.85 };
pub const squad: Size = .{ .half_length = 7.6, .half_width = 4.1 };

pub const gravity: f32 = 12;
pub const terminal: f32 = 8;
pub const fastest: f32 = 82;
pub const smash_fastest: f32 = 64;
pub const tick: f32 = 1.0 / 60.0;
pub const longest = 200;

const pull: f32 = gravity / (terminal * terminal);
const bottom: f32 = 0.08;

pub const Shot = enum { clear, lift, drop, net, drive, smash };
pub const Button = enum { drive, smash, drop, clear };
pub const Grade = enum { early, good, perfect, late };
pub const Stroke = enum { overhead, jump, forehand, backhand, low_forehand, low_backhand };

pub const Point = struct { far: f32, up: f32, go: f32, climb: f32 };

fn advance(p: Point, dt: f32) Point {
    const v = @sqrt(p.go * p.go + p.climb * p.climb);
    const mid_go = p.go - pull * v * p.go * dt * 0.5;
    const mid_climb = p.climb - (gravity + pull * v * p.climb) * dt * 0.5;
    const w = @sqrt(mid_go * mid_go + mid_climb * mid_climb);

    return .{
        .far = p.far + mid_go * dt,
        .up = p.up + mid_climb * dt,
        .go = p.go - pull * w * mid_go * dt,
        .climb = p.climb - (gravity + pull * w * mid_climb) * dt,
    };
}

pub const Flight = struct {
    from: Vec3 = .{},
    way: Vec3 = .{ .z = 1 },
    floor: f32 = 0,
    pace: f32 = 1,
    count: u16 = 1,
    points: [longest]Point = undefined,

    pub fn lasts(f: *const Flight) f32 {
        return @as(f32, @floatFromInt(f.count - 1)) * tick / f.pace;
    }

    fn sample(f: *const Flight, t: f32) Point {
        const s = std.math.clamp(t * f.pace / tick, 0, @as(f32, @floatFromInt(f.count - 1)));
        const i: usize = @intFromFloat(s);
        const a = f.points[i];

        if (i + 1 >= f.count) return a;

        const b = f.points[i + 1];
        const k = s - @as(f32, @floatFromInt(i));
        const k2 = k * k;
        const k3 = k2 * k;
        const h1 = k3 - 2 * k2 + k;
        const h2 = 3 * k2 - 2 * k3;
        const h3 = k3 - k2;

        return .{
            .far = a.far + (b.far - a.far) * h2 + (a.go * h1 + b.go * h3) * tick,
            .up = a.up + (b.up - a.up) * h2 + (a.climb * h1 + b.climb * h3) * tick,
            .go = a.go + (b.go - a.go) * k,
            .climb = a.climb + (b.climb - a.climb) * k,
        };
    }

    pub fn at(f: *const Flight, t: f32) Vec3 {
        const p = f.sample(t);

        return .{ .x = f.from.x + f.way.x * p.far, .y = f.floor + p.up, .z = f.from.z + f.way.z * p.far };
    }

    pub fn velocity(f: *const Flight, t: f32) Vec3 {
        const p = f.sample(t);

        return .{ .x = f.way.x * p.go * f.pace, .y = p.climb * f.pace, .z = f.way.z * p.go * f.pace };
    }

    pub fn landing(f: *const Flight) Vec3 {
        const p = f.points[f.count - 1];

        return .{ .x = f.from.x + f.way.x * p.far, .y = f.floor, .z = f.from.z + f.way.z * p.far };
    }

    pub fn timeAt(f: *const Flight, far: f32) ?f32 {
        for (f.points[1..f.count], 1..) |p, i| {
            if (p.far < far) continue;

            const a = f.points[i - 1];
            const k = clamp01((far - a.far) / @max(1e-4, p.far - a.far));

            return (@as(f32, @floatFromInt(i - 1)) + k) * tick / f.pace;
        }

        return null;
    }

    pub fn heightAt(f: *const Flight, far: f32) ?f32 {
        return f.sample(f.timeAt(far) orelse return null).up;
    }

    pub fn peak(f: *const Flight) f32 {
        var top: f32 = 0;

        for (f.points[0..f.count]) |p| top = @max(top, p.up);

        return top;
    }

    fn fill(f: *Flight, start: Point) void {
        f.points[0] = start;
        f.count = 1;

        while (f.count < longest) {
            const p = advance(f.points[f.count - 1], tick);

            f.points[f.count] = p;
            f.count += 1;

            if (p.up > bottom) continue;

            const a = f.points[f.count - 2];
            const k = clamp01((a.up - bottom) / @max(1e-4, a.up - p.up));

            f.points[f.count - 1] = .{ .far = a.far + (p.far - a.far) * k, .up = bottom, .go = p.go, .climb = p.climb };

            break;
        }
    }

    pub fn catchNet(f: *Flight, far: f32) void {
        const t = f.timeAt(far) orelse return;
        const i: usize = @intFromFloat(t * f.pace / tick);

        if (i < 1 or i + 2 >= f.count) return;

        var p = f.points[i];

        p.go = -0.35;
        p.climb = 0;

        f.points[i] = p;
        f.count = @intCast(i + 1);

        while (f.count < longest and p.up > bottom) {
            p = advance(p, tick);
            p.go = -0.35;
            f.points[f.count] = p;
            f.count += 1;
        }
    }
};

const Path = struct { far: f32, net: f32 };

fn trace(height: f32, slope: [2]f32, v: f32, net: f32) Path {
    var p: Point = .{ .far = 0, .up = height, .go = v * slope[0], .climb = v * slope[1] };
    var over: f32 = if (net <= 0) 99 else -99;

    for (0..longest) |_| {
        const q = advance(p, tick);

        if (p.far < net and q.far >= net) over = p.up + (q.up - p.up) * (net - p.far) / @max(1e-4, q.far - p.far);

        if (q.up <= bottom) {
            const k = clamp01((p.up - bottom) / @max(1e-4, p.up - q.up));

            return .{ .far = p.far + (q.far - p.far) * k, .net = over };
        }

        p = q;
    }

    return .{ .far = p.far, .net = over };
}

const Aim = struct { v: f32, net: f32, far: f32 };

fn speedFor(shot: Shot, height: f32, angle: f32, far: f32, net: f32) Aim {
    const slope = [2]f32{ @cos(angle), @sin(angle) };
    var low: f32 = 0.5;
    var high: f32 = if (shot == .smash) smash_fastest else fastest;

    for (0..15) |_| {
        const mid = (low + high) / 2;

        if (trace(height, slope, mid, net).far < far) low = mid else high = mid;
    }

    const got = trace(height, slope, high, net);

    return .{ .v = high, .net = got.net, .far = got.far };
}

pub const Launch = struct { angle: f32, v: f32 };

fn spare(shot: Shot) f32 {
    return switch (shot) {
        .smash => 0.1,
        .drive => 0.2,
        .drop => 0.16,
        .net => 0.12,
        .clear, .lift => 0.5,
    };
}

fn steepest(shot: Shot) f32 {
    return switch (shot) {
        .clear => 0.62,
        .lift => 0.74,
        .smash => -0.75,
        .drive => -0.3,
        .drop => -0.12,
        .net => 0.1,
    };
}

pub fn launch(shot: Shot, height: f32, far: f32, net: f32, extra: f32) Launch {
    const over = net_height + spare(shot) + extra;
    var angle = steepest(shot);
    const step: f32 = 0.11;
    var aim = speedFor(shot, height, angle, far, net);

    if (aim.net >= over) return .{ .angle = angle, .v = aim.v };

    while (angle < 1.42) {
        angle += step;
        aim = speedFor(shot, height, angle, far, net);

        if (aim.net >= over) break;
    }

    var low = angle - step;
    var high = angle;

    for (0..5) |_| {
        const mid = (low + high) / 2;
        const got = speedFor(shot, height, mid, far, net);

        if (got.net >= over) {
            high = mid;
            aim = got;
        } else low = mid;
    }

    return .{ .angle = high, .v = aim.v };
}

pub fn paceOf(shot: Shot, hits: u16, grade: Grade) f32 {
    const heat = 1 - std.math.pow(f32, 0.94, @floatFromInt(hits));
    const base: f32 = switch (shot) {
        .clear, .lift => 0.98 + 0.26 * heat,
        .drop, .net => 0.86 + 0.16 * heat,
        .drive => 0.72 + 0.28 * heat,
        .smash => 0.6 + 0.28 * heat,
    };

    return base * @as(f32, switch (grade) {
        .perfect => 1.1,
        .good => 1,
        .early, .late => 0.88,
    });
}

pub fn short(shot: Shot, from: Vec3, floor: f32, to: Vec3, net_far: f32, hits: u16) Flight {
    const flat: Vec3 = .{ .x = to.x - from.x, .z = to.z - from.z };
    const height = @max(0.2, from.y - floor);
    const v: f32 = if (shot == .smash) 34 else 7 + net_far * 1.7;
    var f: Flight = .{ .from = from, .way = flat.normalize(), .floor = floor, .pace = paceOf(shot, hits, .good) };
    var angle: f32 = -1.2;

    while (angle < 1.2) : (angle += 0.03) {
        f.fill(.{ .far = 0, .up = height, .go = v * @cos(angle), .climb = v * @sin(angle) });

        if ((f.heightAt(net_far) orelse 0) > net_height - 0.4) break;
    }

    f.catchNet(@max(0.05, net_far - 0.06));

    return f;
}

pub fn send(shot: Shot, from: Vec3, floor: f32, to: Vec3, net_far: f32, hits: u16, grade: Grade, lift: f32) Flight {
    const flat: Vec3 = .{ .x = to.x - from.x, .z = to.z - from.z };
    const far = @max(0.4, flat.flatLength());
    const height = @max(0.2, from.y - floor);
    const weak = grade == .early or grade == .late;
    const l = launch(shot, height, far, net_far, lift + @as(f32, if (weak and shot != .net) 0.45 else 0));
    var f: Flight = .{ .from = from, .way = flat.normalize(), .floor = floor, .pace = paceOf(shot, hits, grade) };

    f.fill(.{ .far = 0, .up = height, .go = l.v * @cos(l.angle), .climb = l.v * @sin(l.angle) });

    return f;
}

pub const smash_floor: f32 = 1.75;

pub fn shotDepth(shot: Shot, half_length: f32) f32 {
    return half_length * @as(f32, switch (shot) {
        .clear => 0.93,
        .lift => 0.9,
        .drive => 0.7,
        .smash => 0.68,
        .drop => 0.25,
        .net => 0.17,
    });
}

pub fn serveShot(button: Button) Shot {
    return switch (button) {
        .clear => .lift,
        .drop => .net,
        else => .drive,
    };
}

pub fn aimDepth(shot: Shot, half_length: f32, steer: f32, grade: Grade, serve: bool) f32 {
    var deep = shotDepth(shot, half_length);
    if (serve) deep = @max(deep, half_length * 0.42);
    const by = steer * half_length * @as(f32, switch (shot) {
        .drive, .smash => 0.2,
        .clear, .lift => if (steer > 0) 0.18 else 0.03,
        .drop, .net => 0.07,
    });
    if (grade == .early or grade == .late) deep = std.math.lerp(deep, half_length * 0.6, 0.35);
    return deep - by;
}

pub fn shotFor(button: Button, height: f32, from_net: f32) Shot {
    return switch (button) {
        .drive => if (height > 0.95) .drive else .lift,
        .smash => .smash,
        .drop => if (from_net < 2.6) .net else .drop,
        .clear => if (height > 1.5) .clear else .lift,
    };
}

pub fn netted(shot: Shot, height: f32, grade: Grade) bool {
    return switch (shot) {
        .smash => height < smash_floor,
        .drop, .net => grade == .late,
        else => false,
    };
}

pub const swing_s: f32 = 0.16;
pub const quick_s: f32 = 0.07;
pub const early_s: f32 = 0.3;
pub const perfect_s: f32 = 0.05;
pub const good_s: f32 = 0.115;
pub const lunge_speed: f32 = 8.5;
pub const lunge_reach: f32 = 0.55;
pub const lunge_most: f32 = 1.9;
pub const jump_most: f32 = 0.62;

pub fn gradeOf(err: f32, wider: f32) Grade {
    if (@abs(err) < perfect_s * wider) return .perfect;
    if (@abs(err) < good_s * wider) return .good;

    return if (err < 0) .early else .late;
}

pub const Contact = struct { t: f32, at: Vec3, stand: Vec3, stroke: Stroke, slide: f32 };

const Offer = struct { stroke: Stroke, right: f32, ahead: f32 };

fn offers(height: f32, sight: bool) [2]Offer {
    if (height > 2.42) return @splat(.{ .stroke = .jump, .right = 0.24, .ahead = if (sight) 0.95 else 0.4 });
    if (height > 1.8) return @splat(.{ .stroke = .overhead, .right = 0.3, .ahead = if (sight) 1.0 else 0.42 });

    if (height > 1.0) return .{
        .{ .stroke = .forehand, .right = if (sight) 0.5 else 0.82, .ahead = if (sight) 1.0 else 0.5 },
        .{ .stroke = .backhand, .right = if (sight) -0.4 else -0.68, .ahead = if (sight) 1.0 else 0.58 },
    };

    return .{
        .{ .stroke = .low_forehand, .right = if (sight) 0.42 else 0.6, .ahead = 1.12 },
        .{ .stroke = .low_backhand, .right = if (sight) -0.38 else -0.5, .ahead = 1.12 },
    };
}

fn bother(height: f32, sight: bool) f32 {
    if (sight) return if (height > 2.35) 0.9 + 2 * (height - 2.35) else if (height > 1.45) 0 else if (height > 0.9) 0.3 else 0.7 + (0.9 - height);
    if (height > 2.42) return 0.25 + (height - 2.42);
    if (height > 1.8) return 0;
    if (height > 1.0) return 0.45;

    return 0.75 + @max(0, 0.6 - height) * 1.6;
}

pub const Asking = struct {
    body: Vec3,
    ahead: Vec3,
    net: Vec3,
    from: f32,
    now: f32,
    room: f32 = lunge_most,
    speed: f32 = lunge_speed,
    sight: bool = false,
    until: f32 = 99,
    want: f32 = 0,
};

pub fn contact(f: *const Flight, a: Asking) ?Contact {
    const right = a.ahead.cross(math.up);
    const last = @min(f.lasts(), a.until);
    const most = if (a.sight) 2.55 else 2.42 + jump_most;
    var best: ?Contact = null;
    var least: f32 = 1e9;
    var t = a.from;

    while (t < last) : (t += tick) {
        const p = f.at(t);
        const height = p.y - f.floor;
        const depth = a.net.sub(p).dot(a.ahead);

        if (height > most or height < 0.22 or depth < 0.12) continue;

        for (offers(height, a.sight)) |o| {
            var stand = p.sub(a.ahead.scale(o.ahead)).sub(right.scale(o.right));
            const over = 0.5 - a.net.sub(stand).dot(a.ahead);

            if (over > 0) stand = stand.sub(a.ahead.scale(over));

            stand.y = f.floor;

            const slide = stand.sub(a.body).flatLength();
            const able = @min(a.room, lunge_reach + a.speed * @max(0, t - a.now));

            if (slide > able) continue;

            const cost = slide * 0.8 + (if (a.want > 0) @abs(height - a.want) * 1.6 else bother(height, a.sight));

            if (cost >= least) continue;

            least = cost;
            best = .{ .t = t, .at = p, .stand = stand, .stroke = o.stroke, .slide = slide };
        }
    }

    return best;
}

pub const court_speed: f32 = 5.7;

pub fn intercept(f: *const Flight, shot: Shot, body: Vec3, ahead: Vec3, net: Vec3, react: f32) ?Contact {
    return contact(f, .{
        .body = body,
        .ahead = ahead,
        .net = net,
        .from = react + quick_s,
        .now = react,
        .room = 20,
        .speed = court_speed,
        .want = if (shot == .clear or shot == .lift) 2.48 else 0,
    });
}

pub fn receiveCost(meet: ?Contact, body: Vec3, landing: Vec3, human: bool) f32 {
    const c = meet orelse return 20 + landing.sub(body).flatLength();
    const priority: f32 = if (human and c.slide <= lunge_most) 0.8 else 0;
    return c.slide - priority;
}

pub fn cover(court: placement.Court, home: Vec3, landing: Vec3, length: f32, incoming: bool) Vec3 {
    const at = court.local(home);
    const target = court.local(landing);
    const side = std.math.sign(at[1]);
    const depth = @abs(target[1]) / length;
    const spread: f32 = if (incoming) 0.24 else 0.16;
    const step = if (incoming) (0.55 - depth) * 1.9 else (depth - 0.65) * 0.85;
    return court.spot(at[0] + target[0] * spread, at[1] + side * step);
}

const expect = std.testing.expect;

fn flown(shot: Shot, height: f32, back: f32, deep: f32) Flight {
    return send(shot, .{ .y = height, .z = -back }, 0, .{ .z = deep }, back, 0, .good, 0);
}

test "badminton: every shot goes over the net and lands where it was sent" {
    for ([_]Shot{ .clear, .lift, .drop, .net, .drive, .smash }) |shot| {
        const height: f32 = switch (shot) {
            .clear, .drop => 2.35,
            .smash => 2.7,
            .drive => 1.4,
            else => 0.6,
        };
        const deep: f32 = switch (shot) {
            .clear, .lift => 5.9,
            .drop, .net => 1.4,
            else => 4.4,
        };

        for ([_]f32{ 0.8, 1.6, 2.4, 4, 6 }) |back| {
            const f = flown(shot, height, back, deep);

            try expect(f.heightAt(back).? > net_height + 0.05);
            try expect(@abs(f.landing().z - deep) < 0.35 or (shot == .smash and back < 3));
            try expect(@abs(f.at(f.lasts()).y - bottom) < 0.05);
        }
    }
}

test "badminton: the grenade leaves fast, is slowed hard and drops steeply" {
    const clear = flown(.clear, 2.35, 5.5, 5.8);
    const start = clear.velocity(0).length();
    const end = clear.velocity(clear.lasts() - 0.03);

    try expect(start > 2.5 * end.length());
    try expect(-end.y > 2.5 * end.flatLength());
    try expect(clear.peak() > 4.5);

    const smash = flown(.smash, 2.8, 4, 4.4);
    const drop = flown(.drop, 2.35, 5.5, 1.5);
    const drive = flown(.drive, 1.4, 3.5, 4.8);

    try expect(smash.lasts() < drive.lasts());
    try expect(drive.lasts() < clear.lasts());
    try expect(smash.velocity(0).length() > 2 * drop.velocity(0).length());
    try expect(smash.velocity(0).y < 0);
}

test "badminton: the curve has no jumps and speed never rises in the first part" {
    for ([_]Shot{ .clear, .drop, .drive, .smash }) |shot| {
        const f = flown(shot, 2.3, 4.5, 4);
        var was = f.at(0);
        var t: f32 = 1.0 / 240.0;

        while (t < f.lasts()) : (t += 1.0 / 240.0) {
            const p = f.at(t);
            const v = f.velocity(t).length();

            try expect(p.distance(was) < v / 240 * 1.6 + 0.02);

            was = p;
        }
    }
}

test "badminton: a player near the landing always finds a contact in front of the net" {
    for ([_]Shot{ .clear, .lift, .drop, .net, .drive, .smash }) |shot| {
        for ([_]bool{ false, true }) |sight| {
            const f = flown(shot, if (shot == .net or shot == .lift) 0.7 else 2.5, 3, if (shot == .drop or shot == .net) 1.5 else 4.6);
            const c = contact(&f, .{ .body = f.landing().add(.{ .z = 0.6 }), .ahead = .{ .z = -1 }, .net = .{}, .from = 0, .now = 0, .sight = sight }) orelse return error.TestUnexpectedResult;

            try expect(c.at.z > 0);
            try expect(c.stand.z >= 0.49);
            try expect(c.at.distance(f.at(c.t)) < 0.001);
        }
    }
}

test "badminton: a shot into the net falls back on the hitter's side" {
    var f = flown(.drive, 1.4, 4, 4);

    f.catchNet(3.95);

    try expect(f.landing().z < 0);
    try expect(f.at(f.lasts()).y < 0.2);
}

test "badminton: rallies speed up and timing changes the pace" {
    for (0..40) |i| {
        const n: u16 = @intCast(i);

        for (std.enums.values(Shot)) |shot| try expect(paceOf(shot, n + 1, .good) >= paceOf(shot, n, .good));
    }

    try expect(paceOf(.smash, 3, .perfect) > paceOf(.smash, 3, .late));
    try std.testing.expectEqual(Grade.perfect, gradeOf(0.02, 1));
    try std.testing.expectEqual(Grade.good, gradeOf(-0.08, 1));
    try std.testing.expectEqual(Grade.early, gradeOf(-0.15, 1));
    try std.testing.expectEqual(Grade.late, gradeOf(0.15, 1));
}

test "badminton: a smash from below the net and a late drop do not get over it" {
    try expect(netted(.smash, 1.2, .perfect));
    try expect(!netted(.smash, 2.6, .good));
    try expect(netted(.drop, 2.3, .late));
    try expect(!netted(.clear, 0.6, .late));
    try std.testing.expectEqual(Shot.lift, shotFor(.drive, 0.6, 3));
    try std.testing.expectEqual(Shot.net, shotFor(.drop, 0.8, 1.2));
}

test "badminton: a failed smash or drop is stopped by the net" {
    for ([_]Shot{ .smash, .drop, .net }) |shot| {
        for ([_]f32{ 1, 3, 6 }) |back| {
            const f = short(shot, .{ .y = if (shot == .smash) 1.4 else 2, .z = -back }, 0, .{ .z = 3 }, back, 4);

            try expect(f.landing().z < 0.02);
            try expect(f.landing().z > -1.2);
        }
    }
}
