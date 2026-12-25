const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const kmh: f32 = 3.6;

pub const Make = struct {
    cruise: f32 = 417,
    burn: f32 = 560,
    slow: f32 = 105,
    stall: f32 = 40,
    corner: f32 = 185,
    turn: f32 = 1,
    roll: f32 = 1,
    push: f32 = 1,
    hold: f32 = 1,
    burner: f32 = 11,
};

pub const State = struct {
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    fwd: Vec3 = .{ .z = 1 },
    up: Vec3 = .{ .y = 1 },
    fwd_prev: Vec3 = .{ .z = 1 },
    up_prev: Vec3 = .{ .y = 1 },
    path: Vec3 = .{ .z = 1 },
    speed: f32 = 0,
    pitch_rate: f32 = 0,
    roll_rate: f32 = 0,
    yaw_rate: f32 = 0,
    load: f32 = 0,
    engine: f32 = 0.5,
    burning: bool = false,
    spent: bool = false,
    burner: f32 = 1,
    stalled: bool = false,
    braking: bool = false,

    pub fn vel(s: State) Vec3 {
        return s.path.scale(s.speed);
    }

    pub fn left(s: State) Vec3 {
        return s.up.cross(s.fwd);
    }

    pub fn right(s: State) Vec3 {
        return s.fwd.cross(s.up);
    }

    pub fn bank(s: State) f32 {
        const flat = s.fwd.cross(math.up);

        if (flat.length() < 0.05) return 0;

        const level = flat.normalize();

        return std.math.atan2(-s.right().y, s.right().dot(level));
    }
};

pub const Input = struct {
    pitch: f32 = 0,
    roll: f32 = 0,
    yaw: f32 = 0,
    push: f32 = 0,
    hard: bool = false,
};

const gravity: f32 = 47;
const coast: f32 = 13;
const brake_pull: f32 = 58;
const dry_push: f32 = 25;
const wet_push: f32 = 42;
const settle: f32 = 0.145;
const dive_top: f32 = 616;
const dive_drag: f32 = 0.9;
const most: f32 = 665;
const corner_rate: f32 = 0.98;
const fast_fade: f32 = 0.68;
const hard_turn: f32 = 1.32;
const bleed_full: f32 = 38;
const hard_bleed: f32 = 1.85;
const hard_engine: f32 = 0.18;
const push_over: f32 = 0.45;
const roll_full: f32 = 3.3;
const yaw_full: f32 = 0.16;
const pitch_lag: f32 = 0.16;
const roll_lag: f32 = 0.11;
const path_lag: f32 = 0.26;
const refill: f32 = 22;
const wake: f32 = 0.22;
const stall_out: f32 = 1.42;
const stall_nose: f32 = 0.75;
pub const ceiling: f32 = 9000;

pub fn place(pos: Vec3, dir: Vec3, speed: f32) State {
    const f = dir.normalize();
    var side = math.up.cross(f);

    if (side.length() < 1e-3) side = .{ .x = 1 };

    const u = f.cross(side.normalize()).normalize();

    return .{ .pos = pos, .prev = pos, .fwd = f, .up = u, .fwd_prev = f, .up_prev = u, .path = f, .speed = speed };
}

pub fn turnRate(make: Make, speed: f32) f32 {
    const k = speed / make.corner;
    const low = math.clamp01((speed - make.stall * 0.5) / (make.corner - make.stall * 0.5));
    const grip = if (k < 1) 0.35 + 0.65 * low else std.math.pow(f32, k, -fast_fade);

    return corner_rate * make.turn * grip;
}

fn spun(v: Vec3, axis: Vec3, a: f32) Vec3 {
    const c = @cos(a);
    const s = @sin(a);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn square(s: *State) void {
    s.fwd = s.fwd.normalize();
    s.up = s.up.sub(s.fwd.scale(s.up.dot(s.fwd))).normalize();
}

fn thrust(s: *State, in: Input, make: Make, dt: f32) f32 {
    const push = std.math.clamp(in.push, -1, 1);

    if (s.burner <= 0) s.spent = true;
    if (s.burner > wake) s.spent = false;

    s.burning = push > 0.15 and !s.spent;
    s.braking = push < -0.15;
    s.burner = math.clamp01(s.burner + (if (s.burning) -dt / make.burner else dt / refill));

    const want = if (push < 0) std.math.lerp(make.cruise, make.slow, -push) else if (s.burning) std.math.lerp(make.cruise, make.burn, push) else make.cruise;
    const off = want - s.speed;
    const strong = (if (s.burning) wet_push else dry_push) * make.push;
    const glow: f32 = if (s.burning) 1 else if (s.braking) 0.08 else 0.45 + 0.1 * push;

    s.engine += (glow - s.engine) * @min(1, dt * 5);

    if (off > 0) return @min(off * settle * 1.7, strong) * (if (in.hard) hard_engine else @as(f32, 1));

    return if (s.braking) @max(off * settle * 3, -brake_pull) else @max(off * settle, -coast);
}

pub fn step(s: *State, in: Input, make: Make, dt: f32) void {
    s.prev = s.pos;
    s.fwd_prev = s.fwd;
    s.up_prev = s.up;

    const pull = std.math.clamp(in.pitch, -1, 1);
    const grip = if (s.stalled) 0.35 else @as(f32, 1);
    const most_rate = turnRate(make, s.speed) * (if (in.hard) hard_turn else @as(f32, 1)) * grip;
    const want_pitch = most_rate * (if (pull < 0) pull * push_over else pull);
    const roll_grip = math.clamp01(0.3 + s.speed / 260) * grip;

    s.pitch_rate += (want_pitch - s.pitch_rate) * (1 - @exp(-dt / pitch_lag));
    s.roll_rate += (std.math.clamp(in.roll, -1, 1) * roll_full * make.roll * roll_grip - s.roll_rate) * (1 - @exp(-dt / roll_lag));
    s.yaw_rate += (std.math.clamp(in.yaw, -1, 1) * yaw_full * grip - s.yaw_rate) * (1 - @exp(-dt / pitch_lag));

    const r = s.right();

    s.fwd = spun(s.fwd, r, s.pitch_rate * dt);
    s.up = spun(s.up, r, s.pitch_rate * dt);
    s.fwd = spun(s.fwd, s.up, -s.yaw_rate * dt);
    s.up = spun(s.up, s.fwd, s.roll_rate * dt);

    if (s.stalled) {
        const drop = guided.turned(s.fwd, vec(s.fwd.x * 0.2, -1, s.fwd.z * 0.2).normalize(), stall_nose * dt);

        s.fwd = drop;
    }

    if (s.pos.y > ceiling and s.fwd.y > -0.1) s.fwd = guided.turned(s.fwd, vec(s.fwd.x, -0.12, s.fwd.z).normalize(), 0.7 * dt * math.clamp01((s.pos.y - ceiling) / 400));

    square(s);

    const full = turnRate(make, s.speed) * (if (in.hard) hard_turn else @as(f32, 1));

    s.load = math.clamp01(@abs(s.pitch_rate) / @max(0.01, full)) * (if (in.hard) 1 else @as(f32, 0.72)) * math.clamp01(s.speed / 120);

    const used = math.clamp01(@abs(s.pitch_rate) / @max(0.01, full));
    const bleed = bleed_full / make.hold * used * used * (if (in.hard) hard_bleed else @as(f32, 1)) * std.math.clamp(s.speed / 175, 0.18, 1.4);
    var gain = thrust(s, in, make, dt) - bleed - gravity * s.path.y;

    if (s.speed > dive_top) gain -= (s.speed - dive_top) * dive_drag;

    s.speed = std.math.clamp(s.speed + gain * dt, 18, most);

    if (s.speed < make.stall) s.stalled = true;
    if (s.speed > make.stall * stall_out) s.stalled = false;

    const off = guided.angle(s.path, s.fwd);

    if (off > 1e-4) s.path = guided.turned(s.path, s.fwd, off * (1 - @exp(-dt / path_lag)));

    const sink = 9.8 * (1 - math.clamp01((s.speed - make.stall) / 90)) / @max(s.speed, 20);

    if (sink > 0) s.path = s.path.sub(.{ .y = sink * dt }).normalize();

    s.pos = s.pos.add(s.vel().scale(dt));
}

const near_edge: f32 = 0.07;
const far_edge: f32 = 0.3;

pub fn toward(s: State, dir: Vec3, eager: f32) Input {
    const r = s.right();
    const x = dir.dot(r);
    const y = dir.dot(s.up);
    const z = dir.dot(s.fwd);
    const off = std.math.atan2(@sqrt(x * x + y * y), z);
    const side = std.math.atan2(x, @max(z, 0.05));
    const rise = std.math.atan2(y, @max(z, 0.05));
    const bold = math.clamp01((off - near_edge) / (far_edge - near_edge));
    const lift = std.math.atan2(x, y);
    const shallow = y < 0 and off < 0.5 and @abs(x) < -y * 1.2;
    const lean = std.math.clamp(side * 3.2, -1.15, 1.15) - s.bank();
    const roll_level = std.math.atan2(@sin(lean), @cos(lean));
    const roll_err = if (shallow) roll_level else std.math.lerp(roll_level, lift, bold);
    const lined = if (shallow) @as(f32, 1) else math.clamp01(@cos(lift) * 1.35 - 0.12);
    const soft = std.math.clamp(rise * 5 * eager, -1, 1);
    const firm = math.clamp01(off * 4.2 * eager) * lined;

    return .{
        .pitch = if (shallow) soft else std.math.lerp(soft, firm, bold),
        .roll = std.math.clamp(roll_err * 2.1 - s.roll_rate * 0.16, -1, 1),
        .yaw = std.math.clamp(side * 6, -1, 1),
    };
}

pub fn stick(s: State, x: f32, y: f32) Input {
    const steep = @abs(s.fwd.y);
    const looping = math.clamp01((@abs(y) - 0.35) / 0.4) * (if (steep > 0.6 or s.up.y < 0) @as(f32, 1) else 0);
    const want = std.math.clamp(x, -1, 1) * 1.42;
    const err = want - s.bank();
    const level = std.math.clamp(std.math.atan2(@sin(err), @cos(err)) * 2.0 - s.roll_rate * 0.16, -1, 1);
    const free = std.math.clamp(x, -1, 1) * 0.7;
    const turning = @abs(x);

    return .{
        .pitch = std.math.clamp(y + turning * turning * 0.78 * math.clamp01(@cos(s.bank() - want) * 1.5 - 0.4) * (1 - looping), -1, 1),
        .roll = std.math.lerp(if (steep > 0.93) free else level, free, looping),
        .yaw = std.math.clamp(x * 0.6, -1, 1),
    };
}

pub fn leadTime(from: Vec3, own: Vec3, shot: f32, at: Vec3, moving: Vec3) ?f32 {
    const rel = at.sub(from);
    const v = moving.sub(own);
    const a = v.dot(v) - shot * shot;
    const b = 2 * rel.dot(v);
    const c = rel.dot(rel);

    if (@abs(a) < 1e-3) return if (@abs(b) > 1e-3 and -c / b > 0) -c / b else null;

    const d = b * b - 4 * a * c;

    if (d < 0) return null;

    const root = @sqrt(d);
    const t0 = (-b - root) / (2 * a);
    const t1 = (-b + root) / (2 * a);
    const least = @min(t0, t1);
    const large = @max(t0, t1);

    return if (least > 0) least else if (large > 0) large else null;
}

const tick: f32 = 1.0 / 60.0;

fn fly(s: *State, in: Input, seconds: f32) void {
    var t: f32 = 0;

    while (t < seconds) : (t += tick) step(s, in, .{}, tick);
}

test "level flight settles at cruise speed" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 300);

    fly(&s, .{}, 40);

    try std.testing.expectApproxEqAbs(@as(f32, 1500), s.speed * kmh, 40);
    try std.testing.expectApproxEqAbs(@as(f32, 3000), s.pos.y, 1);
}

test "a dive reaches about 2350 and wins back 200 km/h every second" {
    var s = place(.{ .y = 8000 }, vec(0, -0.94, 0.34), 150 / kmh);

    fly(&s, .{}, 1);

    const first = s.speed * kmh;

    fly(&s, .{}, 2);

    try std.testing.expectApproxEqAbs(@as(f32, 200), (s.speed * kmh - first) / 2, 70);

    fly(&s, .{ .push = 1 }, 8);

    try std.testing.expectApproxEqAbs(@as(f32, 2350), s.speed * kmh, 60);
}

test "a hard turn drops 685 to about 150 in five seconds" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 685 / kmh);

    s.up = vec(1, 0, 0);
    fly(&s, .{ .pitch = 1, .hard = true }, 5);

    try std.testing.expectApproxEqAbs(@as(f32, 150), s.speed * kmh, 45);
}

test "a soft turn keeps most of the speed" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 417);

    s.up = vec(1, 0, 0);
    fly(&s, .{ .pitch = 0.4 }, 6);

    try std.testing.expect(s.speed * kmh > 1200);
}

test "slow jets turn tighter than fast ones and the slowest hardly turn" {
    const make: Make = .{};

    try std.testing.expect(make.corner / turnRate(make, make.corner) < 600 / turnRate(make, 600));
    try std.testing.expect(turnRate(make, make.corner) > turnRate(make, 600));
    try std.testing.expect(turnRate(make, make.corner) > turnRate(make, 40));
}

test "a straight climb runs out of speed, stalls, drops the nose and recovers" {
    var s = place(.{ .y = 1500 }, vec(0, 1, 0.02), 250);
    var fell = false;

    for (0..60 * 25) |_| {
        step(&s, .{}, .{}, tick);

        if (s.stalled) fell = true;
        if (fell and !s.stalled) break;
    }

    try std.testing.expect(fell and !s.stalled);
    try std.testing.expect(s.fwd.y < 0);
}

test "the afterburner runs dry and fills up again" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 417);

    fly(&s, .{ .push = 1 }, 6);

    try std.testing.expect(s.burning and s.speed * kmh > 1800);

    fly(&s, .{ .push = 1 }, 6);

    try std.testing.expect(!s.burning);

    fly(&s, .{}, 24);

    try std.testing.expect(s.burner > 0.95);
}

test "steering reaches every direction and settles level" {
    for ([_]Vec3{ vec(1, 0, 0), vec(-1, 0.3, 0), vec(0, 0, -1), vec(0.4, -0.5, 1), vec(-0.2, 0.7, 0.8), vec(0.05, -0.12, 1) }) |raw| {
        const want = raw.normalize();
        var s = place(.{ .y = 4000 }, vec(0, 0, 1), 380);

        for (0..60 * 14) |_| {
            var in = toward(s, want, 1);

            in.push = 0.2;
            step(&s, in, .{}, tick);
        }

        try std.testing.expect(guided.angle(s.fwd, want) < 0.03);
        try std.testing.expect(@abs(s.bank()) < 0.12);
    }
}

test "holding the stick over turns that way and letting go levels out" {
    var s = place(.{ .y = 4000 }, vec(0, 0, 1), 380);

    for (0..60 * 3) |_| step(&s, stick(s, 1, 0), .{}, tick);

    try std.testing.expect(s.path.dot(vec(-1, 0, 0)) > 0.5);
    try std.testing.expect(s.bank() > 1);

    for (0..60 * 3) |_| step(&s, stick(s, 0, 0), .{}, tick);

    try std.testing.expect(@abs(s.bank()) < 0.08);
}

test "holding the stick back flies a whole loop" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 430);
    var over = false;
    var again = false;

    for (0..60 * 22) |_| {
        step(&s, stick(s, 0, 1), .{}, tick);

        if (s.up.y < -0.8) over = true;
        if (over and s.up.y > 0.9 and s.fwd.z > 0.8) again = true;
    }

    try std.testing.expect(over and again);
}

test "the lead point meets a crossing target" {
    const own = vec(0, 0, 300);
    const at = vec(200, 40, 900);
    const moving = vec(-120, 10, 260);
    const t = leadTime(.{}, own, 1050, at, moving).?;
    const dir = at.add(moving.sub(own).scale(t)).normalize();
    const shot = own.add(dir.scale(1050)).scale(t);

    try std.testing.expect(shot.distance(at.add(moving.scale(t))) < 1);
}
