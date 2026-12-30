const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");
const jetflight = @import("jetflight.zig");
const jetfight = @import("jetfight.zig");

const Vec3 = math.Vec3;
const vec = math.vec;
const State = jetflight.State;
const Input = jetflight.Input;
const Make = jetflight.Make;
const Fight = jetfight.Fight;

pub const Hands = struct {
    side: f32 = 0,
    pull: f32 = 0,
    pointing: bool = false,
    aim: Vec3 = .{ .z = 1 },
    gas: f32 = 0,
    brake: f32 = 0,
    roll: f32 = 0,
    hard: bool = false,
};

pub const Memory = struct { saving: f32 = 0 };

pub const Help = struct {
    in: Input = .{},
    aim: Vec3 = .{ .z = 1 },
};

const looks = 16;
const look_step: f32 = 0.25;
const pull_share: f32 = 0.78;
const let_go: f32 = 1.5;
const over_sea: f32 = 13;
const over_land: f32 = 32;
const level_rate: f32 = 1.5;
const level_most: f32 = 0.3;
const climb_most: f32 = 0.86;
const dive_most: f32 = 0.9;
const slow_from: f32 = 2.3;
const slow_to: f32 = 1.2;

fn mixed(a: Input, b: Input, k: f32) Input {
    return .{
        .pitch = std.math.lerp(a.pitch, b.pitch, k),
        .roll = std.math.lerp(a.roll, b.roll, k),
        .yaw = std.math.lerp(a.yaw, b.yaw, k),
        .push = a.push,
        .hard = a.hard,
    };
}

pub fn fly(f: *const Fight, i: usize, hands: Hands, m: *Memory) Help {
    var h = hands;
    const p = &f.fighters[i];
    const s = p.fly;
    const make = p.jet().flight;
    if (h.pointing) h.aim = above(f, s, h.aim);

    var out: Help = .{ .in = steered(s, make, h), .aim = h.aim };

    out.in.push = h.gas - h.brake;
    out.in.hard = h.hard;

    if (h.roll != 0) out.in.roll = h.roll;

    carry(s, make, h, &out);
    settle(s, h, &out);
    unstall(s, make, h, &out);
    rescue(f, s, make, m, &out);

    return out;
}

fn steered(s: State, make: Make, h: Hands) Input {
    if (h.pointing) return jetflight.toward(s, h.aim, 1.1);

    const x = std.math.clamp(h.side, -1, 1);
    const free = h.gas > 0.5 and @abs(x) < 0.3;
    var y = std.math.clamp(h.pull, -1, 1);

    if (!free) {
        const limit: f32 = if (y > 0) climb_most else dive_most;

        y *= math.clamp01((limit - s.fwd.y * std.math.sign(y)) * 3.2);
    }

    if (free and @abs(y) > 0.35) return jetflight.stick(s, x, y);

    const most = jetflight.turnRateAt(make, s.pos.y, s.speed);
    const load = most * s.speed / jetflight.gravity;
    const steepest = std.math.acos(std.math.clamp(1 / @max(1.02, load * (0.52 + 0.38 * math.clamp01((s.speed / jetflight.cornerSpeed(make, s.pos.y) - 0.5) * 3.4))), 0, 1));
    const sink = std.math.clamp(-s.path.y * 2.6, 0, 0.7) * (1 - @abs(y));
    const ease = std.math.clamp((steepest - sink) * (1 - 0.34 * @abs(y)), 0.35, 1.42);
    const bank = s.bank();
    const err = std.math.atan(x * @tan(ease)) - bank;
    const lean = std.math.atan2(@sin(err), @cos(err)) * 2.45 - s.roll_rate * 0.14;
    const upright = @max(0.12, @cos(bank));
    const carried = @min(load * 0.98, (1 - std.math.clamp(s.path.y, -0.2, 0.2) * 9 * @min(1, @abs(x) * 2.5)) / upright);
    const rate = (carried - s.up.y) * jetflight.gravity / @max(s.speed, 40);
    const banked = math.clamp01((@abs(bank) - 0.05) * 6) * math.clamp01(s.up.y * 8);
    const hold = std.math.clamp(rate / @min(jetflight.quickest, most + 0.3) + (carried - s.g) * 0.05, -0.3, 1) * banked;
    const ease_off = std.math.clamp((s.g - s.up.y) * 0.07, -0.25, 0.4) * (1 - banked) * (1 - @abs(x)) * math.clamp01(s.up.y);
    const trim = s.path.y * math.clamp01(1 - @abs(s.path.y) / 0.045) * math.clamp01(s.up.y) * (1 - @abs(x));

    return .{
        .pitch = y + (hold - trim - ease_off) * (1 - @abs(y)),
        .roll = std.math.clamp(lean, -1, 1),
        .yaw = x * (0.53 + 0.47 * math.clamp01(s.up.y)),
    };
}

fn carry(s: State, make: Make, h: Hands, out: *Help) void {
    if (h.brake > 0.1 or h.gas > 0.1) return;

    const want = jetflight.cornerSpeed(make, s.pos.y) * 0.86;
    const busy = math.clamp01((@abs(s.g) - 1.6) / 2);

    out.in.push = math.clamp01((want - s.speed) / 45) * busy;
}

fn settle(s: State, h: Hands, out: *Help) void {
    if (h.pointing or h.roll != 0) return;

    const free = (1 - @abs(h.pull)) * math.clamp01(s.up.y);

    out.in.pitch -= std.math.clamp(s.path.y * level_rate, -level_most, level_most) * free * (1 - 0.6 * @abs(h.side));
}

fn unstall(s: State, make: Make, h: Hands, out: *Help) void {
    const steep: f32 = if (h.gas > 0.5 and s.burner > 0.05) 0 else 0.95;
    const slow = s.speed / jetflight.stallSpeed(make, s.pos.y) - steep * @max(0, s.path.y);

    if (slow > slow_from) return;

    const left = math.clamp01((slow - slow_to) / (slow_from - slow_to));

    if (h.brake < 0.5 or slow < 1.45) out.in.push = @max(out.in.push, 1 - left);

    if (s.up.y < 0) return;

    if (s.path.y > 0.12) {
        const ease = vec(s.path.x, std.math.lerp(-0.12, @max(0.12, s.path.y), left), s.path.z).normalize();

        out.in = mixed(out.in, jetflight.toward(s, ease, 1), 1 - left);
    } else out.in.pitch *= 0.35 + 0.65 * left;

    if (slow < 1.45) out.in.hard = false;
}

fn above(f: *const Fight, s: State, aim: Vec3) Vec3 {
    const run = std.math.hypot(aim.x, aim.z);
    const along = vec(s.path.x, 0, s.path.z);
    const way = if (run > 0.05) vec(aim.x / run, 0, aim.z / run) else if (along.length() > 0.05) along.normalize() else vec(0, 0, 1);
    var least: f32 = -1.45;

    for ([_]f32{ 0.7, 1.4, 2.4 }) |t| {
        const far = s.speed * t;
        const floor = f.floorAt(s.pos.add(way.scale(far)));

        least = @max(least, std.math.atan2(floor + margin(floor) + 8 - s.pos.y, far));
    }

    least = @min(least, 1.2);

    if (std.math.asin(std.math.clamp(aim.y, -1, 1)) >= least) return aim;

    return way.scale(@cos(least)).add(vec(0, @sin(least), 0));
}

fn margin(floor: f32) f32 {
    return if (floor < 0.5) over_sea else over_land;
}

fn rescue(f: *const Fight, s: State, make: Make, m: *Memory, out: *Help) void {
    const flat = vec(s.path.x, 0, s.path.z);
    const run = flat.length();
    const nose = vec(s.up.x, 0, s.up.z);
    const way = if (run > 0.02) flat.scale(1 / run) else if (nose.length() > 0.02) nose.normalize() else vec(0, 0, 1);
    const from = std.math.atan2(s.path.y, run);
    const rate = jetflight.turnRateAt(make, s.pos.y, s.speed) * pull_share;
    const rolled = @abs(std.math.atan2(s.up.dot(s.fwd.cross(math.up)), s.up.y)) * @as(f32, if (run > 0.1) 1 else 0);
    const wait = 0.22 + rolled / (jetflight.roll_full * make.roll) + 0.045 * @max(0, 1 - s.g);
    var angle = from;
    var spot = vec(0, s.pos.y, 0);
    var spare: f32 = 1e9;
    var rise = from;

    for (0..looks) |n| {
        const t = (@as(f32, @floatFromInt(n)) + 0.5) * look_step;

        if (t > wait) angle = @min(1.3, angle + rate * look_step);

        spot.x += s.speed * @cos(angle) * look_step;
        spot.y += s.speed * @sin(angle) * look_step;

        const floor = f.floorAt(s.pos.add(way.scale(spot.x)));
        const over = floor + margin(floor);

        spare = @min(spare, spot.y - over);
        rise = @max(rise, std.math.atan2(over - s.pos.y, @max(1, spot.x)));
    }

    const soft = 14 + s.speed * (0.05 + 0.2 * @max(0, -s.path.y));
    const act = math.clamp01(1 - spare / soft);

    m.saving = @max(act, m.saving - let_go * jetfight.tick);

    if (m.saving <= 0) return;

    const climb = std.math.clamp(@max(rise, 0) + 0.04 + 0.5 * math.clamp01(-spare / 40), 0, 1.25);
    const up = way.scale(@cos(climb)).add(vec(0, @sin(climb), 0));
    var pull = jetflight.toward(s, up, 1.4);

    if (s.up.y > 0.5) {
        pull.pitch = @max(pull.pitch, 0);

        if (out.in.pitch > pull.pitch) pull.pitch = out.in.pitch;
    }

    pull.roll = std.math.lerp(out.in.roll, pull.roll, math.clamp01(m.saving * 1.6 - 0.6));
    out.in = mixed(out.in, pull, m.saving);

    if (act > 0.6) {
        const corner = jetflight.cornerSpeed(make, s.pos.y);

        out.in.push = @min(out.in.push, if (s.speed > 1.6 * corner) @as(f32, -0.6) else 0.3);
        out.in.hard = act > 0.9 and s.speed > corner;
    }
}

const pull_full: f32 = 0.31;
const pull_burner: f32 = 0.68;
const turn_drag: f32 = 0.19;

pub fn gain(speed: f32, target: f32, top: f32, load: f32, climb: f32, lit: bool, throttle: f32) f32 {
    const share = std.math.clamp((target - speed) / (top * 0.42), -1, 1);
    const engine = share * top * @as(f32, if (lit) pull_burner else if (share < 0 and throttle > 0.3) pull_full * 0.55 else pull_full);

    return engine - load * load * turn_drag * top - @sin(climb) * jetflight.gravity;
}

const tick = jetfight.tick;

fn hills(x: f32, z: f32) f32 {
    const r = @sqrt(x * x + (z - 2600) * (z - 2600));

    return @max(0, 700 * math.clamp01(1 - r / 1300) + 60 * @sin(x * 0.006) * math.clamp01((2200 - r) / 900));
}

fn alone() Fight {
    var f: Fight = .{ .ground = hills };

    f.begin(.{ .per_side = 1, .human = true, .seed = 3 });
    f.fighters[1].alive = false;
    f.fighters[1].active = false;

    return f;
}

test "assisted flight clears hills during sustained turns and dives" {
    for ([_]Vec3{ vec(0, -1, 0.02), vec(0, -0.7, 0.7), vec(0.3, -0.3, 0.9), vec(0, 0, 1), vec(-0.4, -0.05, 0.9), vec(0, -0.92, -0.4) }) |dir| {
        for ([_]f32{ 150, 242, 380, 520 }) |speed| {
            for ([_]f32{ 900, 1500, 2600 }) |high| {
                for ([_]f32{ -1, 0 }) |pull| {
                    for ([_]f32{ -1, 0, 1 }) |side| {
                        var f = alone();
                        var m: Memory = .{};
                        const p = &f.fighters[0];

                        p.fly = jetflight.place(vec(0, high, -900), dir.normalize(), speed);

                        for (0..60 * 30) |n| {
                            const t = @as(f32, @floatFromInt(n)) * tick;
                            const h = Hands{ .side = side * @as(f32, if (@mod(t, 5) < 3) 1 else 0), .pull = pull, .gas = if (@mod(t, 9) < 5) 1 else 0 };

                            p.order = .{ .in = fly(&f, 0, h, &m).in };
                            f.step(tick);

                            if (!p.alive) {
                                return error.Crashed;
                            }
                        }
                    }
                }
            }
        }
    }
}

test "a held turn keeps its height and most of its pace" {
    for ([_]f32{ 0.5, 1 }) |side| {
        var f = alone();
        var m: Memory = .{};
        const p = &f.fighters[0];

        p.fly = jetflight.place(vec(0, 1500, -9000), vec(0, 0, 1), 242);

        var swept: f32 = 0;

        for (0..60 * 20) |_| {
            const from = p.fly.path;

            p.order = .{ .in = fly(&f, 0, .{ .side = side }, &m).in };
            f.step(tick);
            swept += guided.angle(from, p.fly.path);
        }

        try std.testing.expect(swept > 1);
        try std.testing.expect(@abs(p.fly.pos.y - 1500) < 90);
        try std.testing.expect(p.fly.speed > 120);
    }
}

test "a Battle jet slows in turns and climbs and gains in dives" {
    const top: f32 = 172;

    for ([_][3]f32{ .{ 0, 0, 0 }, .{ 1, 0, -1 }, .{ 0, 0.8, -1 }, .{ 0, -0.8, 1 } }) |c| {
        var speed = top;

        for (0..60 * 8) |_| speed += gain(speed, top, top, c[0], c[1], false, 1) * tick;

        try std.testing.expect(speed > 60 and speed < 260);

        if (c[2] == 0) try std.testing.expectApproxEqAbs(top, speed, 1) else try std.testing.expect((speed - top) * c[2] > 12);
    }
}

test "letting go levels the wings and the path" {
    var f = alone();
    var m: Memory = .{};
    const p = &f.fighters[0];

    p.fly = jetflight.place(vec(0, 2600, -9000), vec(0, 0, 1), 242);

    for (0..60 * 3) |_| {
        p.order = .{ .in = fly(&f, 0, .{ .side = 0.6, .pull = 0.6 }, &m).in };
        f.step(tick);
    }

    for (0..60 * 6) |_| {
        p.order = .{ .in = fly(&f, 0, .{}, &m).in };
        f.step(tick);
    }

    try std.testing.expect(@abs(p.fly.bank()) < 0.06);
    try std.testing.expect(@abs(p.fly.path.y) < 0.05);
}

test "pointing at the ground levels off above it" {
    for ([_]Vec3{ vec(0, -1, 0), vec(0.4, -0.8, 0.4), vec(-0.7, -0.3, -0.2) }) |aim| {
        var f = alone();
        var m: Memory = .{};
        const p = &f.fighters[0];

        p.fly = jetflight.place(vec(0, 330, -9000), vec(0, 0, 1), 242);

        for (0..60 * 14) |n| {
            p.order = .{ .in = fly(&f, 0, .{ .pointing = true, .aim = aim.normalize() }, &m).in };
            f.step(tick);

            try std.testing.expect(p.alive);
            if (n > 60 * 9) try std.testing.expect(@abs(p.fly.bank()) < 0.35);
        }
    }
}

test "rolling out of a slow turn does not float upwards" {
    var f = alone();
    var m: Memory = .{};
    const p = &f.fighters[0];

    p.fly = jetflight.place(vec(0, 1500, -9000), vec(0, -0.3, 1).normalize(), 205);

    for (0..60 * 2) |_| {
        p.order = .{ .in = fly(&f, 0, .{ .side = 1 }, &m).in };
        f.step(tick);
    }

    var most: f32 = -1;

    for (0..60 * 3) |_| {
        p.order = .{ .in = fly(&f, 0, .{}, &m).in };
        f.step(tick);
        most = @max(most, p.fly.path.y);
    }

    try std.testing.expect(most < 0.12);
    try std.testing.expect(@abs(p.fly.path.y) < 0.05);
}

test "holding a climb avoids a stall" {
    for ([_]f32{ 0, 1 }) |brake| {
        var f = alone();
        var m: Memory = .{};
        const p = &f.fighters[0];
        var least: f32 = 999;
        var lost: f32 = 0;

        p.fly = jetflight.place(vec(0, 900, -6000), vec(0, 0, 1), 200);

        for (0..60 * 40) |_| {
            p.order = .{ .in = fly(&f, 0, .{ .pull = 0.45, .brake = brake }, &m).in };
            f.step(tick);
            least = @min(least, p.fly.speed / jetflight.stallSpeed(p.jet().flight, p.fly.pos.y));

            if (p.fly.stalled) lost += tick;
            try std.testing.expect(lost < 1.2);
        }

        try std.testing.expect(least > 0.9);
    }
}
