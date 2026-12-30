const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const kmh: f32 = 3.6;

pub const Make = struct {
    cruise: f32 = 417,
    burn: f32 = 560,
    turn: f32 = 1,
    mass: f32 = 12,
    wing: f32 = 28,
    wet: f32 = 129,
    limit: f32 = 9,
    lift: f32 = 1.6,
    slender: f32 = 0.12,
    whip: f32 = 0.45,
    roll: f32 = 1,
    burner: f32 = 11,

    fn loading(m: Make) f32 {
        return m.mass * 1000 * newton / m.wing;
    }

    fn peak(m: Make) f32 {
        return @sqrt(m.limit * m.lift / m.loading());
    }
};

pub fn rated(make: Make) Make {
    var out = make;

    out.turn = make.peak() / (Make{}).peak();

    return out;
}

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
    g: f32 = 1,
    alpha: f32 = 0,
    slip: f32 = 0,
    push: f32 = 0.5,
    load: f32 = 0,
    buffet: f32 = 0,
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

    pub fn energy(s: State) f32 {
        return s.pos.y + s.speed * s.speed / (2 * gravity);
    }
};

pub const Input = struct {
    pitch: f32 = 0,
    roll: f32 = 0,
    yaw: f32 = 0,
    push: f32 = 0,
    hard: bool = false,
};

const newton: f32 = 9.81;
pub const gravity: f32 = 25;
const vigour: f32 = 1.5;
const sea_air: f32 = 1.225;
const thin_out: f32 = 9200;
const thrust_fall: f32 = 0.7;
const reference: f32 = 2100;
const sound: f32 = 340;
const slick: f32 = 0.62;
const shock_lift: f32 = 0.9;
const idle: f32 = 0.06;
const spool_up: f32 = 2.6;
const spool_down: f32 = 4;
const brake_drag: f32 = 0.16;
pub const critical: f32 = 0.436;
const break_over: f32 = 0.16;
const plate: f32 = 2.3;
const negative_alpha: f32 = 0.55;
const negative_limit: f32 = 0.36;
const slip_force: f32 = 1.5;
const vane: f32 = 2.4;
const over_limit: f32 = 1.33;
const protect: f32 = 5;
const snap: f32 = 0.3;
const push_over: f32 = 0.45;
pub const quickest: f32 = 2.2;
pub const roll_full: f32 = 3.3;
const roll_lag: f32 = 0.11;
const yaw_full: f32 = 0.2;
const yaw_lag: f32 = 0.16;
const refill: f32 = 22;
const wake: f32 = 0.22;
const stall_out: f32 = 1.3;
const stall_nose: f32 = 0.75;
const mush: f32 = 35;
pub const ceiling: f32 = 9000;

pub fn place(pos: Vec3, dir: Vec3, speed: f32) State {
    const f = dir.normalize();
    var side = math.up.cross(f);

    if (side.length() < 1e-3) side = .{ .x = 1 };

    const u = f.cross(side.normalize()).normalize();

    return .{ .pos = pos, .prev = pos, .fwd = f, .up = u, .fwd_prev = f, .up_prev = u, .path = f, .speed = speed };
}

fn thickness(height: f32) f32 {
    return @exp(-@max(0, height) / thin_out);
}

fn grip(make: Make, height: f32, speed: f32) f32 {
    return 0.5 * sea_air * thickness(height) * speed * speed / make.loading();
}

pub fn stallSpeed(make: Make, height: f32) f32 {
    return speedFor(make, height, 1);
}

pub fn cornerSpeed(make: Make, height: f32) f32 {
    return speedFor(make, height, make.limit);
}

fn speedFor(make: Make, height: f32, load: f32) f32 {
    return @sqrt(2 * load * make.loading() / (sea_air * thickness(height) * make.lift));
}

pub fn turnRateAt(make: Make, height: f32, speed: f32) f32 {
    return @min(make.limit, grip(make, height, speed) * make.lift) * gravity / @max(speed, 1);
}

pub fn turnRate(make: Make, speed: f32) f32 {
    return turnRateAt(make, reference, speed);
}

fn smooth(x: f32) f32 {
    const k = math.clamp01(x);

    return k * k * (3 - 2 * k);
}

fn liftOf(make: Make, alpha: f32) f32 {
    const a = @abs(alpha);
    const x = @min(a / critical, 1);
    const held = make.lift * x * (1.2 - 0.2 * x * x * x * x);
    const lost = 0.5 * plate * @sin(2 * a);

    return std.math.copysign(std.math.lerp(held, lost, smooth((a - critical) / break_over)), alpha);
}

fn dragOf(make: Make, alpha: f32, speed: f32) f32 {
    const a = @abs(alpha);
    const c = liftOf(make, a);
    const s = @sin(a);

    return std.math.lerp(vigour * make.slender * (1 + shock_lift * wall(speed)) * c * c, plate * s * s, smooth((a - critical) / break_over));
}

fn alphaFor(make: Make, want: f32) f32 {
    const part = want / make.lift;

    if (part >= 1) return critical;

    var x = part / 1.2;

    for (0..3) |_| x = part / (1.2 - 0.2 * x * x * x * x);

    return x * critical;
}

fn wall(speed: f32) f32 {
    return smooth((speed / sound - 0.85) / 0.27);
}

fn hull(make: Make, height: f32, speed: f32) f32 {
    const full = vigour * make.wet / (make.mass * newton) * @exp((1 - thrust_fall) * reference / thin_out);

    return full * thickness(height) * std.math.lerp(slick, 1, wall(speed)) * speed * speed / (make.burn * make.burn);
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
    const lever = std.math.clamp(in.push, -1, 1);

    if (s.burner <= 0) s.spent = true;
    if (s.burner > wake) s.spent = false;

    s.burning = lever > 0.15 and !s.spent;
    s.braking = lever < -0.15;
    s.burner = math.clamp01(s.burner + (if (s.burning) -dt / make.burner else dt / refill));

    const glow: f32 = if (s.burning) 1 else if (s.braking) 0.08 else 0.45 + 0.1 * lever;

    s.engine += (glow - s.engine) * @min(1, dt * 5);

    const dry = 1.04 * make.cruise * make.cruise / (make.burn * make.burn) * std.math.lerp(slick, 1, wall(make.cruise));
    const slow = 1.55 * stallSpeed(make, s.pos.y);
    const chop = @max(0, -lever) * math.clamp01((s.speed - slow) / 30);
    // Extra thrust for the initial surge. The upper end of the thrust curve
    // still balances hull drag at the jet's rated burner speed.
    const want = if (s.burning) boost: {
        const reserve = 1 - smooth((s.speed - make.cruise) / (make.burn - make.cruise));

        break :boost std.math.lerp(dry, 1 + 1.35 * reserve, lever);
    } else std.math.lerp(dry, idle, chop);

    s.push += (want - s.push) * (1 - @exp(-dt * (if (want > s.push) spool_up else spool_down)));

    return s.push * vigour * make.wet / (make.mass * newton) * @exp(-thrust_fall * @max(0, s.pos.y) / thin_out);
}

fn lag(dt: f32, time: f32) f32 {
    return 1 - @exp(-dt / time);
}

fn steer(s: *State, in: Input, make: Make, air: f32, dt: f32) void {
    const pull = std.math.clamp(in.pitch, -1, 1);
    const brisk = @max(s.speed, 25);
    const top = make.limit * (if (in.hard) over_limit else @as(f32, 1));
    const spare = top / @max(0.01, air * make.lift);
    const firm = alphaFor(make, make.lift * spare);
    const most = if (in.hard and spare > 1) critical + (std.math.lerp(0.62, 1.2, make.whip) - critical) * math.clamp01((spare - 1.5) / 0.9) * math.clamp01((air * make.lift - 1.1) / 0.8) else firm;
    const least = -@min(critical * negative_alpha, alphaFor(make, make.limit * negative_limit / @max(0.01, air)));
    const bend = std.math.clamp((s.g - s.up.y) * gravity / brisk, -1.2, 1.6);
    const steady = @min(top, air * make.lift) * gravity / brisk;
    const reach = @min(quickest, steady + most * protect * snap);
    const heavy = 0.09 + 0.0045 * make.mass;
    const free = math.clamp01(air * 1.6 + 0.25 * make.whip);
    const rolls = roll_full * make.roll * math.clamp01(0.25 + s.speed / 260) * (1 - 0.55 * math.clamp01((@abs(s.alpha) - critical * 0.6) / critical)) * free;
    const wanted = reach * (if (pull < 0) pull * push_over else pull);
    const upper = @min(quickest, bend + (most - s.alpha) * protect);
    const lower = @max(-quickest, bend + ((if (pull < -0.02) least else 0) - s.alpha) * protect);

    s.pitch_rate += (std.math.clamp(wanted, @min(lower, upper), upper) * free - s.pitch_rate) * lag(dt, heavy);
    s.roll_rate += (std.math.clamp(in.roll, -1, 1) * rolls - s.roll_rate) * lag(dt, roll_lag * (0.6 + 0.035 * make.mass));
    s.yaw_rate += ((std.math.clamp(in.yaw, -1, 1) * yaw_full + std.math.clamp(s.slip, -0.6, 0.6) * vane) * free - s.yaw_rate) * lag(dt, yaw_lag);

    const r = s.right();

    s.fwd = spun(s.fwd, r, s.pitch_rate * dt);
    s.up = spun(s.up, r, s.pitch_rate * dt);
    s.fwd = spun(s.fwd, s.up, -s.yaw_rate * dt);
    s.up = spun(s.up, s.fwd, s.roll_rate * dt);

    const limp = if (s.stalled) math.clamp01((1.4 - air * make.lift) * 1.2) else 0;

    if (limp > 0) s.fwd = guided.turned(s.fwd, vec(s.fwd.x * 0.2, -1, s.fwd.z * 0.2).normalize(), stall_nose * limp * dt);
    if (s.pos.y > ceiling and s.fwd.y > -0.1) s.fwd = guided.turned(s.fwd, vec(s.fwd.x, -0.12, s.fwd.z).normalize(), 0.7 * dt * math.clamp01((s.pos.y - ceiling) / 400));

    square(s);
}

pub fn step(s: *State, in: Input, make: Make, dt: f32) void {
    s.prev = s.pos;
    s.fwd_prev = s.fwd;
    s.up_prev = s.up;

    const air = grip(make, s.pos.y, s.speed);
    const drive = thrust(s, in, make, dt);

    steer(s, in, make, air, dt);

    const ahead = s.path.dot(s.fwd);
    const r = s.right();

    s.alpha = std.math.atan2(-s.path.dot(s.up), ahead);
    s.slip = std.math.atan2(s.path.dot(r), @max(@abs(ahead), 0.2));

    const flat = r.sub(s.path.scale(r.dot(s.path)));
    const side = if (flat.length() > 1e-3) flat.normalize() else r;
    const rise = side.cross(s.path);
    const brake = if (s.braking) brake_drag * math.clamp01(-in.push) * math.clamp01((s.speed - 1.3 * stallSpeed(make, s.pos.y)) / 40) else 0;
    const drag = hull(make, s.pos.y, s.speed) + air * (dragOf(make, s.alpha, s.speed) + brake + slip_force * s.slip * s.slip);
    const pulled = air * liftOf(make, s.alpha);
    const force = s.path.scale(-drag).add(rise.scale(pulled)).add(side.scale(-air * slip_force * s.slip)).add(s.fwd.scale(drive)).sub(math.up).scale(gravity);
    const along = force.dot(s.path);
    const across = force.sub(s.path.scale(along));

    s.g = pulled + drive * @sin(s.alpha);

    if (s.speed > mush) {
        s.path = s.path.add(across.scale(dt / s.speed)).normalize();
        s.speed += along * dt;
    } else {
        const moved = s.vel().add(force.scale(dt));

        s.speed = moved.length();

        if (s.speed > 0.5) s.path = moved.scale(1 / s.speed);
    }

    const lifting = air * make.lift;
    const deep = math.clamp01((@abs(s.alpha) - critical * 0.8) / (critical * 0.5));
    const windy = math.clamp01((s.speed - 40) / 70);

    if (lifting < 1) s.stalled = true;
    if (lifting > stall_out) s.stalled = false;

    s.load = math.clamp01(@max(@abs(s.g) / (make.limit * 1.25), deep * windy * 0.85));
    s.buffet = if (s.stalled) 1 else deep * windy;
    s.pos = s.pos.add(s.vel().scale(dt));
}

const near_edge: f32 = 0.07;
const far_edge: f32 = 0.3;
const hold_slip: f32 = 0.85;
const steady_hand: f32 = 0.35;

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
    const soft = std.math.clamp(rise * 5 * eager - s.pitch_rate * steady_hand * 0.6, -1, 1);
    const firm = math.clamp01(off * 4.2 * eager - s.pitch_rate * steady_hand) * lined;

    return .{
        .pitch = if (shallow) soft else std.math.lerp(soft, firm, bold),
        .roll = std.math.clamp(roll_err * 2.1 - s.roll_rate * 0.16, -1, 1),
        .yaw = std.math.clamp(side * 7 - s.slip * vane / yaw_full * hold_slip * (1 - bold), -1, 1),
    };
}

// Keyboard commands get an immediate bite, with a short throw to full
// deflection. Track signed time so a reversal starts a fresh throw.
pub fn keyAxis(held: *f32, value: f32, dt: f32) f32 {
    const travel = 0.14;
    const prior = if (held.* * value > 0) @abs(held.*) else 0;
    held.* = std.math.sign(value) * @min(travel, prior + dt);
    const k = @abs(held.*) / travel;

    return value * (0.68 + 0.32 * k * k * (3 - 2 * k));
}

pub fn stick(s: State, side: f32, pull: f32) Input {
    const x = std.math.clamp(side, -1, 1);
    const y = std.math.clamp(pull, -1, 1);
    const steep = @abs(s.fwd.y);
    const looping = math.clamp01((@abs(y) - 0.35) / 0.4) * (if (steep > 0.6 or s.up.y < 0) @as(f32, 1) else 0);
    const bank = s.bank();
    const err = x * 1.42 - bank;
    const lean = std.math.clamp(std.math.atan2(@sin(err), @cos(err)) * 2.45 - s.roll_rate * 0.14, -1, 1);
    const free = x * 0.7;

    // Feed in lift as the wings actually bank. On a reversal, unload until
    // they cross level. A pilot's pitch input always has first claim.
    const aligned = math.clamp01(@sin(bank) * std.math.sign(x));
    const coordinated = @abs(x) * aligned * 0.85 * (1 - looping);
    const trim = s.path.y * math.clamp01(1 - @abs(s.path.y) / 0.045) * math.clamp01(s.up.y) * (1 - @abs(x));

    return .{
        .pitch = y + (coordinated - trim) * (1 - @abs(y)),
        .roll = std.math.lerp(if (steep > 0.93) free else lean, free, looping),
        .yaw = x * (0.53 + 0.47 * math.clamp01(s.up.y)),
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

fn banked(speed: f32) State {
    var s = place(.{ .y = reference }, vec(0, 0, 1), speed);

    s.up = vec(1, 0, 0);

    return s;
}

test "level flight trims near one G and settles at cruise speed" {
    var s = place(.{ .y = 2100 }, vec(0, 0, 1), 360);

    for (0..60 * 60) |_| step(&s, stick(s, 0, 0), .{}, tick);

    try std.testing.expectApproxEqAbs(@as(f32, 1), s.g, 0.03);
    try std.testing.expectApproxEqAbs(@as(f32, 1500), s.speed * kmh, 40);
    try std.testing.expectApproxEqAbs(@as(f32, 2100), s.pos.y, 15);
    try std.testing.expect(s.alpha > 0 and s.alpha < 0.03);
}

test "slow flight needs more angle of attack than fast flight" {
    var slow = place(.{ .y = 2100 }, vec(0, 0, 1), 130);
    var fast = place(.{ .y = 2100 }, vec(0, 0, 1), 400);

    for (0..60 * 4) |_| {
        var in = stick(slow, 0, 0);

        in.push = -1;
        step(&slow, in, .{}, tick);
        step(&fast, stick(fast, 0, 0), .{}, tick);
    }

    try std.testing.expect(slow.alpha > fast.alpha * 5);
    try std.testing.expectApproxEqAbs(fast.g, slow.g, 0.08);
}

test "a full pull burns energy and a dive wins the speed back" {
    var s = banked(417);
    const before = s.energy();

    fly(&s, .{ .pitch = 1 }, 5);

    try std.testing.expect(s.energy() < before * 0.8);
    try std.testing.expect(s.speed < 417 * 0.8);

    var d = place(.{ .y = 6000 }, vec(0, -0.94, 0.34), s.speed);

    fly(&d, .{}, 3);

    try std.testing.expect(d.speed > s.speed + 80);
    try std.testing.expect(d.pos.y < 6000 - 700);
}

test "a climb trades speed for height" {
    var s = place(.{ .y = 2000 }, vec(0, 0.8, 0.6), 417);

    fly(&s, .{}, 5);

    try std.testing.expect(s.speed < 380 and s.pos.y > 3300);
}

test "the best turn is flown at corner speed" {
    const make: Make = .{};
    const corner = cornerSpeed(make, reference);
    var best: f32 = 0;
    var best_at: f32 = 0;
    var speed: f32 = 90;

    while (speed < 560) : (speed += 10) {
        var s = banked(speed);

        for (0..90) |_| {
            step(&s, .{ .pitch = 1 }, make, tick);
            s.speed = speed;
        }

        const from = s.path;

        for (0..15) |_| {
            step(&s, .{ .pitch = 1 }, make, tick);
            s.speed = speed;
        }

        const rate = guided.angle(from, s.path) / (15 * tick);

        try std.testing.expectApproxEqAbs(turnRateAt(make, reference, speed), rate, 0.14);

        if (rate > best) {
            best = rate;
            best_at = speed;
        }
    }

    try std.testing.expectApproxEqAbs(corner, best_at, corner * 0.12);
    try std.testing.expect(best > turnRate(make, 420) * 1.7);
    try std.testing.expect(best > turnRate(make, 110) * 1.7);
}

test "a full pull stops at the G limit when fast and at the lift limit when slow" {
    const make: Make = .{};
    var fast = banked(500);
    var slow = banked(130);

    for (0..60 * 2) |_| {
        step(&fast, .{ .pitch = 1 }, make, tick);
        step(&slow, .{ .pitch = 1 }, make, tick);

        try std.testing.expect(fast.g < make.limit * 1.06);
        try std.testing.expect(slow.alpha < critical * 1.12);
    }

    try std.testing.expect(fast.g > make.limit * 0.93);
    try std.testing.expect(slow.alpha > critical * 0.9);
}

test "the hard turn passes the G limit when fast and whips the nose round when slow" {
    var fast = banked(417);

    fly(&fast, .{ .pitch = 1, .hard = true }, 1.5);

    try std.testing.expect(fast.g > 10.5 and fast.alpha < critical);

    var slow = banked(150);

    fly(&slow, .{ .pitch = 1, .hard = true }, 1.2);

    try std.testing.expect(slow.alpha > critical * 1.4);
    try std.testing.expect(guided.angle(vec(0, 0, 1), slow.fwd) > 1.2);
    try std.testing.expect(slow.speed < 120);

    fly(&slow, .{ .push = 1 }, 2);

    try std.testing.expect(slow.alpha < critical);
}

test "inverted flight sinks" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 300);

    s.up = vec(0, -1, 0);
    fly(&s, .{}, 4);

    try std.testing.expect(s.pos.y < 2850);
    try std.testing.expect(@abs(s.g) < 0.2);
}

test "terminal speed in a powered dive is held by drag" {
    var s = place(.{ .y = 8900 }, vec(0, -1, 0.02), 500);
    var most: f32 = 0;

    while (s.pos.y > 500) {
        s.burner = 1;
        s.spent = false;
        step(&s, .{ .push = 1 }, .{}, tick);

        if (s.pos.y < 3000) most = @max(most, s.speed);
    }

    try std.testing.expect(most * kmh > 2100 and most * kmh < 2700);
}

test "a hard turn from corner speed loses four tenths of the speed in five seconds" {
    var s = banked(685 / kmh);

    fly(&s, .{ .pitch = 1, .hard = true }, 5);

    try std.testing.expect(s.speed < 685 / kmh * 0.6);
}

test "a soft turn keeps most of the speed" {
    var s = banked(417);

    fly(&s, .{ .pitch = 0.25 }, 6);

    try std.testing.expect(s.speed * kmh > 1200);
}

test "a straight climb runs out of speed, stalls, drops the nose and recovers" {
    var s = place(.{ .y = 1500 }, vec(0, 1, 0.02), 200);
    var fell = false;
    var lowest: f32 = 1;

    for (0..60 * 40) |_| {
        step(&s, .{ .push = if (fell) 0 else -1 }, .{}, tick);
        lowest = @min(lowest, s.fwd.y);

        if (s.stalled) fell = true;
        if (fell and !s.stalled) break;
    }

    try std.testing.expect(fell and !s.stalled);
    try std.testing.expect(lowest < -0.2);

    for (0..60 * 6) |_| step(&s, toward(s, vec(0, 0, 1), 1), .{}, tick);

    try std.testing.expect(!s.stalled and s.path.y > -0.1 and s.pos.y > 1000);
}

test "the afterburner runs dry and fills up again" {
    var s = place(.{ .y = 3000 }, vec(0, 0, 1), 417);

    fly(&s, .{ .push = 1 }, 6);

    try std.testing.expect(s.burning and s.speed * kmh > 1700);

    fly(&s, .{ .push = 1 }, 6);

    try std.testing.expect(!s.burning);

    fly(&s, .{}, 24);

    try std.testing.expect(s.burner > 0.95);
}

test "the burner surges at cruise and keeps the rated upper speed" {
    const makes = [_]Make{
        .{},
        .{ .cruise = 440, .burn = 610, .wet = 134, .mass = 10.6, .wing = 23 },
        .{ .cruise = 385, .burn = 500, .wet = 260, .mass = 39, .wing = 104 },
    };

    for (makes) |make| {
        var cruise = place(.{ .y = reference }, vec(0, 0, 1), make.cruise);
        for (0..60) |_| step(&cruise, .{ .push = 1 }, make, tick);
        try std.testing.expect(cruise.speed > make.cruise * 1.055);

        var rated_speed = place(.{ .y = reference }, vec(0, 0, 1), make.burn);
        rated_speed.push = 1;
        for (0..60) |_| step(&rated_speed, .{ .push = 1 }, make, tick);
        try std.testing.expectApproxEqAbs(make.burn, rated_speed.speed, 3);
    }
}

test "a long random flight stays finite" {
    var dice = std.Random.DefaultPrng.init(11);
    const random = dice.random();
    var s = place(.{ .y = 4000 }, vec(0, 0, 1), 300);
    var in: Input = .{};

    for (0..60 * 60 * 30) |n| {
        if (n % 23 == 0) in = .{ .pitch = random.float(f32) * 2.4 - 1.2, .roll = random.float(f32) * 2 - 1, .yaw = random.float(f32) * 2 - 1, .push = random.float(f32) * 2 - 1, .hard = random.boolean() };

        step(&s, in, .{ .whip = 1 }, tick);

        if (s.pos.y < 0) s.pos.y = 6000;

        try std.testing.expect(std.math.isFinite(s.pos.x + s.pos.y + s.pos.z + s.speed + s.g + s.alpha + s.slip + s.load));
        try std.testing.expectApproxEqAbs(@as(f32, 1), s.fwd.length(), 1e-3);
        try std.testing.expectApproxEqAbs(@as(f32, 1), s.path.length(), 1e-3);
        try std.testing.expect(s.speed < 900 and @abs(s.g) < 16);
    }
}

test "the flight is the same at 30, 60 and 120 steps a second" {
    const Leg = struct { in: Input, seconds: f32 };
    const legs = [_]Leg{
        .{ .in = .{ .pitch = 1 }, .seconds = 3 },
        .{ .in = .{ .roll = 0.5, .push = 1 }, .seconds = 1 },
        .{ .in = .{ .pitch = 0.6, .yaw = 0.5, .push = 1 }, .seconds = 3 },
        .{ .in = .{ .pitch = 1, .hard = true, .push = -1 }, .seconds = 2 },
        .{ .in = .{}, .seconds = 2 },
    };
    var ends: [3]State = undefined;

    for ([_]usize{ 30, 60, 120 }, &ends) |hz, *out| {
        const rate: f32 = @floatFromInt(hz);

        out.* = place(.{ .y = 3000 }, vec(0, 0, 1), 417);

        for (legs) |leg| {
            for (0..@intFromFloat(leg.seconds * rate)) |_| step(out, leg.in, .{}, 1 / rate);
        }
    }

    for (ends[0..2]) |s| {
        try std.testing.expect(s.pos.distance(ends[2].pos) < 140);
        try std.testing.expectApproxEqAbs(ends[2].speed, s.speed, 14);
        try std.testing.expect(guided.angle(s.fwd, ends[2].fwd) < 0.2);
    }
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

test "short keyboard inputs bite immediately and a reversal starts a fresh throw" {
    var held: f32 = 0;
    const first = keyAxis(&held, 1, tick);
    try std.testing.expect(first > 0.6 and first < 0.8);
    for (0..10) |_| _ = keyAxis(&held, 1, tick);
    try std.testing.expectEqual(@as(f32, 1), keyAxis(&held, 1, tick));
    try std.testing.expectApproxEqAbs(-first, keyAxis(&held, -1, tick), 1e-5);
    try std.testing.expectEqual(@as(f32, 0), keyAxis(&held, 0, tick));
    try std.testing.expectEqual(@as(f32, 0), held);
}

test "steering unloads across a reversal and preserves pilot pitch" {
    var s = place(.{ .y = 560 }, vec(0, 0, 1), 417);

    for (0..60) |_| step(&s, stick(s, 1, 0), .{}, tick);
    try std.testing.expect(s.bank() > 1.2);
    try std.testing.expect(stick(s, 1, 0).pitch > 0.7);
    try std.testing.expect(stick(s, -1, 0).pitch == 0);
    try std.testing.expect(stick(s, 1, -1).pitch == -1);
    for (0..60) |_| step(&s, stick(s, -1, 0), .{}, tick);
    try std.testing.expect(s.bank() < -1);
}

test "a modest climb survives release of the stick" {
    var s = place(.{ .y = 560 }, vec(0, 0, 1), 417);
    for (0..12) |_| step(&s, stick(s, 0, 1), .{}, tick);
    for (0..120) |_| step(&s, stick(s, 0, 0), .{}, tick);
    try std.testing.expect(s.path.y > 0.06 and s.path.y < 0.22);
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
