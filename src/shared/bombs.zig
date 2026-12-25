const std = @import("std");
const math = @import("math.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const carried: u8 = 4;
pub const rearm_time: f32 = 9;
pub const gap_time: f32 = 0.32;
pub const radius: f32 = 16;
pub const damage: f32 = 1000;
pub const longest: f32 = 16;
pub const push_off: f32 = 4;

const pull: f32 = 12;
const drag: f32 = 0.07;
const march: f32 = 0.2;

pub const Bomb = struct {
    active: bool = false,
    from: Vec3 = .{},
    vel: Vec3 = .{},
    age: f32 = 0,
    owner: u8 = 0,

    pub fn pos(b: Bomb) Vec3 {
        return placeAt(b.from, b.vel, b.age);
    }

    pub fn moving(b: Bomb) Vec3 {
        return speedAt(b.vel, b.age);
    }
};

pub const Rack = struct {
    left: u8 = carried,
    wait: f32 = 0,
    rearm: f32 = 0,

    pub fn ready(r: Rack) bool {
        return r.left > 0 and r.wait <= 0;
    }

    pub fn take(r: *Rack) bool {
        if (!r.ready()) return false;

        r.left -= 1;
        r.wait = gap_time;

        return true;
    }

    pub fn step(r: *Rack, dt: f32) void {
        r.wait = @max(0, r.wait - dt);

        if (r.left >= carried) {
            r.rearm = 0;

            return;
        }

        r.rearm += dt;

        if (r.rearm < rearm_time) return;

        r.rearm = 0;
        r.left += 1;
    }
};

pub const Landing = struct { pos: Vec3, time: f32 };

const settle = vec(0, -pull / drag, 0);

pub fn placeAt(from: Vec3, vel: Vec3, t: f32) Vec3 {
    return from.add(vel.sub(settle).scale((1 - @exp(-drag * t)) / drag)).add(settle.scale(t));
}

pub fn speedAt(vel: Vec3, t: f32) Vec3 {
    return settle.add(vel.sub(settle).scale(@exp(-drag * t)));
}

pub fn landing(from: Vec3, vel: Vec3, floor: *const fn (f32, f32) f32) ?Landing {
    var lo: f32 = 0;

    while (lo < longest) : (lo += march) {
        const ahead = placeAt(from, vel, lo + march);

        if (ahead.y > floor(ahead.x, ahead.z)) continue;

        var hi = lo + march;

        for (0..7) |_| {
            const mid = (lo + hi) / 2;
            const p = placeAt(from, vel, mid);

            if (p.y > floor(p.x, p.z)) lo = mid else hi = mid;
        }

        const p = placeAt(from, vel, hi);

        return .{ .pos = vec(p.x, floor(p.x, p.z), p.z), .time = hi };
    }

    return null;
}

fn level(_: f32, _: f32) f32 {
    return 3;
}

fn slope(x: f32, _: f32) f32 {
    return x * 0.2;
}

test "a bomb lands where the marker says" {
    for ([_]*const fn (f32, f32) f32{ level, slope }) |floor| {
        const from = vec(-40, 180, 12);
        const vel = vec(70, 6, -22);
        const mark = landing(from, vel, floor).?;

        var b: Bomb = .{ .active = true, .from = from, .vel = vel };

        while (b.pos().y > floor(b.pos().x, b.pos().z)) b.age += 1.0 / 120.0;

        try std.testing.expect(b.pos().distance(mark.pos) < 1.5);
        try std.testing.expectApproxEqAbs(mark.time, b.age, 0.02);
    }
}

test "a bomb keeps the speed of the jet and falls faster and faster" {
    const vel = vec(80, 0, 0);
    const p = placeAt(.{}, vel, 3);

    try std.testing.expect(p.x > 200 and p.x < 240);
    try std.testing.expect(p.y < -45 and p.y > -54);
    try std.testing.expect(speedAt(vel, 3).y < speedAt(vel, 1).y);
}

test "flying higher throws the bomb further ahead" {
    const vel = vec(0, 0, 80);

    try std.testing.expect(landing(vec(0, 200, 0), vel, level).?.pos.z > landing(vec(0, 60, 0), vel, level).?.pos.z + 100);
}

test "no landing point when the ground is out of reach" {
    try std.testing.expect(landing(vec(0, 5000, 0), vec(0, 0, 60), level) == null);
}

test "the rack drops one at a time and fills up again" {
    var r: Rack = .{};

    try std.testing.expect(r.take());
    try std.testing.expect(!r.take());

    r.step(gap_time);

    for (1..carried) |_| {
        try std.testing.expect(r.take());
        r.step(gap_time);
    }

    try std.testing.expect(!r.take());

    var spent: f32 = 0;

    while (r.left < carried) : (spent += 0.1) r.step(0.1);

    try std.testing.expect(spent > rearm_time * (carried - 1) and spent < rearm_time * (carried + 1));
}
