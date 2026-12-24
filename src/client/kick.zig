const std = @import("std");

pub const V3 = @Vector(3, f32);

pub const Spring = struct {
    x: f32 = 0,
    v: f32 = 0,

    pub fn step(s: *Spring, target: f32, hz: f32, dt: f32) void {
        if (dt <= 0) return;

        const w = hz * std.math.tau;
        const e0 = s.x - target;
        const c = s.v + w * e0;
        const fade = @exp(-w * dt);

        s.x = target + (e0 + c * dt) * fade;
        s.v = (s.v - w * c * dt) * fade;
    }

    pub fn kick(s: *Spring, peak: f32, hz: f32) void {
        s.v += peak * hz * std.math.tau * std.math.e;
    }
};

pub const Heft = enum { pistol, smg, rifle, dmr, lmg, light, shotgun, sniper, launcher, none };

pub const Profile = struct {
    back: f32 = 0,
    rise: f32 = 0,
    yaw: f32 = 0,
    roll: f32 = 0,
    hz: f32 = 6,
    climb: f32 = 0,
    climb_step: f32 = 0,
    hold: f32 = 0.2,
};

const Base = struct { back: f32, rise: f32, yaw: f32, roll: f32, climb: f32, recoil: f32 };

fn base(h: Heft) Base {
    return switch (h) {
        .pistol => .{ .back = 0.03, .rise = 0.11, .yaw = 0.014, .roll = 0.035, .climb = 0, .recoil = 0.03 },
        .smg => .{ .back = 0.024, .rise = 0.034, .yaw = 0.01, .roll = 0.022, .climb = 0.045, .recoil = 0.0045 },
        .rifle => .{ .back = 0.037, .rise = 0.044, .yaw = 0.012, .roll = 0.026, .climb = 0.06, .recoil = 0.009 },
        .dmr => .{ .back = 0.05, .rise = 0.09, .yaw = 0.014, .roll = 0.035, .climb = 0, .recoil = 0.022 },
        .lmg => .{ .back = 0.034, .rise = 0.04, .yaw = 0.014, .roll = 0.03, .climb = 0.055, .recoil = 0.006 },
        .light => .{ .back = 0.015, .rise = 0.022, .yaw = 0.01, .roll = 0.015, .climb = 0.03, .recoil = 0.04 },
        .shotgun => .{ .back = 0.085, .rise = 0.18, .yaw = 0.02, .roll = 0.06, .climb = 0, .recoil = 0.045 },
        .sniper => .{ .back = 0.085, .rise = 0.17, .yaw = 0.016, .roll = 0.06, .climb = 0, .recoil = 0.055 },
        .launcher => .{ .back = 0.1, .rise = 0.12, .yaw = 0.014, .roll = 0.035, .climb = 0, .recoil = 0.065 },
        .none => .{ .back = 0, .rise = 0, .yaw = 0, .roll = 0, .climb = 0, .recoil = 1 },
    };
}

pub fn profile(h: Heft, interval: f32, recoil: f32, auto: bool) Profile {
    const b = base(h);
    const scale = std.math.clamp(@sqrt(@max(recoil, 0) / b.recoil), 0.75, 1.35);
    const settle = if (auto) std.math.clamp(interval * 1.25, 0.08, 0.12) else std.math.clamp(interval * 0.45, 0.2, 0.3);

    return .{
        .back = b.back * scale,
        .rise = b.rise * scale,
        .yaw = b.yaw,
        .roll = b.roll,
        .hz = settleHz(settle),
        .climb = if (auto) b.climb * scale * 0.25 else 0,
        .climb_step = if (auto) std.math.clamp(interval * 1.6, 0.06, 0.25) else 0,
        .hold = @max(interval * 1.5, 0.12),
    };
}

pub fn settleHz(seconds: f32) f32 {
    return 4.75 / (seconds * std.math.tau);
}

pub const Out = struct { back: f32 = 0, rise: f32 = 0, yaw: f32 = 0, roll: f32 = 0 };

pub const State = struct {
    back: Spring = .{},
    rise: Spring = .{},
    yaw: Spring = .{},
    roll: Spring = .{},
    climb: Spring = .{},
    heat: f32 = 0,
    idle: f32 = 1,
    last: Profile = .{},
    seed: u32 = 0x9e3779b9,

    pub fn fire(s: *State, p: Profile) void {
        const a = s.noise();
        const b = s.noise();
        const c = s.noise();

        s.last = p;
        s.idle = 0;
        s.heat = @min(1, s.heat + p.climb_step);
        s.back.kick(p.back * (0.9 + 0.2 * @abs(c)), p.hz);
        s.rise.kick(p.rise * (0.85 + 0.15 * a), p.hz);
        s.yaw.kick(p.yaw * b, p.hz);
        s.roll.kick(p.roll * (0.6 * a + 0.4 * c), p.hz);
    }

    pub fn update(s: *State, dt: f32) void {
        if (dt <= 0) return;

        const p = s.last;

        s.idle += dt;

        if (s.idle > p.hold) s.heat = @max(0, s.heat - dt * 3.5);

        s.back.step(0, p.hz, dt);
        s.rise.step(0, p.hz, dt);
        s.yaw.step(0, p.hz, dt);
        s.roll.step(0, p.hz, dt);
        s.climb.step(s.heat * p.climb, 3.2, dt);
    }

    pub fn out(s: State, ads: f32) Out {
        const k = 1 - 0.65 * std.math.clamp(ads, 0, 1);

        return .{
            .back = @max(s.back.x, -0.004) * k,
            .rise = (s.rise.x + s.climb.x) * k,
            .yaw = s.yaw.x * k,
            .roll = s.roll.x * k,
        };
    }

    fn noise(s: *State) f32 {
        s.seed ^= s.seed << 13;
        s.seed ^= s.seed >> 17;
        s.seed ^= s.seed << 5;

        return @as(f32, @floatFromInt(s.seed >> 8)) / 8388608.0 - 1;
    }
};

pub const Lens = struct {
    kx: f32 = 1,
    ky: f32 = 1,
    sx: f32 = 0,
    sy: f32 = 0,
};

pub fn dot(a: V3, b: V3) f32 {
    return @reduce(.Add, a * b);
}

pub fn cross(a: V3, b: V3) V3 {
    return .{ a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };
}

pub fn unit(a: V3) V3 {
    const len = @sqrt(dot(a, a));

    return if (len > 1e-9) a / @as(V3, @splat(len)) else a;
}

pub fn aimPoint(lens: Lens, distance: f32) V3 {
    return .{ -lens.sx / lens.kx * distance, -lens.sy / lens.ky * distance, distance };
}

pub fn screen(lens: Lens, p: V3) [2]f32 {
    return .{ p[0] / p[2] * lens.kx + lens.sx, p[1] / p[2] * lens.ky + lens.sy };
}

pub fn reproject(from: Lens, to: Lens, p: V3) V3 {
    const at = screen(from, p);

    return .{ (at[0] - to.sx) * p[2] / to.kx, (at[1] - to.sy) * p[2] / to.ky, p[2] };
}

pub const Turn = struct { axis: V3, angle: f32 };

pub const toe_passes = 3;

pub fn toeIn(muzzle: V3, dir: V3, target: V3) Turn {
    const want = unit(target - muzzle);
    const have = unit(dir);
    const axis = cross(have, want);
    const s = @sqrt(dot(axis, axis));

    if (s < 1e-7) return .{ .axis = .{ 0, 1, 0 }, .angle = 0 };

    return .{ .axis = axis / @as(V3, @splat(s)), .angle = std.math.atan2(s, dot(have, want)) };
}

pub fn rotate(v: V3, axis: V3, angle: f32) V3 {
    const c = @cos(angle);
    const s = @sin(angle);
    const k = unit(axis);

    return v * @as(V3, @splat(c)) + cross(k, v) * @as(V3, @splat(s)) + k * @as(V3, @splat(dot(k, v) * (1 - c)));
}

fn missAt(muzzle: V3, dir: V3, target: V3) f32 {
    const to = target - muzzle;
    const along = dot(to, unit(dir));
    const off = to - unit(dir) * @as(V3, @splat(along));

    return @sqrt(dot(off, off));
}

test "spring settles the same at 60 and 120 Hz" {
    var a: Spring = .{};
    var b: Spring = .{};

    a.kick(0.03, 6);
    b.kick(0.03, 6);

    for (0..12) |_| a.step(0, 6, 1.0 / 60.0);
    for (0..24) |_| b.step(0, 6, 1.0 / 120.0);

    try std.testing.expectApproxEqAbs(a.x, b.x, 1e-6);
    try std.testing.expectApproxEqAbs(a.v, b.v, 1e-5);
}

test "kick peaks at its size and settles within its time" {
    const hz = settleHz(0.1);
    var s: Spring = .{};
    var peak: f32 = 0;

    s.kick(0.02, hz);

    for (0..1200) |_| {
        s.step(0, hz, 0.0001);
        peak = @max(peak, s.x);
    }

    try std.testing.expectApproxEqAbs(@as(f32, 0.02), peak, 0.0002);

    var t: Spring = .{};

    t.kick(0.02, hz);
    t.step(0, hz, 0.1);

    try std.testing.expect(@abs(t.x) < 0.02 * 0.15);
    try std.testing.expect(t.x >= 0);
}

test "held fire climbs to a cap and comes back" {
    const p = profile(.rifle, 0.095, 0.007, true);
    var s: State = .{};
    var top: f32 = 0;
    var t: f32 = 0;

    for (0..400) |i| {
        if (i % 6 == 0 and t < 2) s.fire(p);

        s.update(1.0 / 60.0);
        t += 1.0 / 60.0;

        if (t < 2) top = @max(top, s.out(0).rise);
    }

    try std.testing.expect(top > p.rise);
    try std.testing.expect(top < p.rise * 2.2 + p.climb);
    try std.testing.expect(@abs(s.out(0).rise) < 0.001);
    try std.testing.expect(@abs(s.out(0).back) < 0.001);
}

test "ads keeps a third of the kick" {
    var s: State = .{};

    s.fire(profile(.shotgun, 0.75, 0.045, false));
    s.update(0.02);

    const hip = s.out(0);
    const ads = s.out(1);

    try std.testing.expectApproxEqAbs(hip.rise * 0.35, ads.rise, 1e-6);
}

test "slow guns settle slower than automatic ones" {
    const auto = profile(.smg, 0.042, 0.0035, true);
    const slow = profile(.shotgun, 0.75, 0.045, false);

    try std.testing.expect(slow.hz < auto.hz);
    try std.testing.expect(slow.back > auto.back * 3);
}

test "aim point sits on the screen centre of a shifted lens" {
    const lens: Lens = .{ .kx = 0.9, .ky = 1.96, .sx = 0.1, .sy = -0.05 };
    const at = screen(lens, aimPoint(lens, 30));

    try std.testing.expectApproxEqAbs(@as(f32, 0), at[0], 1e-6);
    try std.testing.expectApproxEqAbs(@as(f32, 0), at[1], 1e-6);
}

test "reprojected point lands on the same pixel" {
    const vm: Lens = .{ .kx = 0.9, .ky = 1.96, .sx = 0.1, .sy = -0.05 };
    const world: Lens = .{ .kx = 0.65, .ky = 1.43 };
    const p: V3 = .{ 0.12, -0.09, 0.55 };
    const q = reproject(vm, world, p);
    const a = screen(vm, p);
    const b = screen(world, q);

    try std.testing.expectApproxEqAbs(a[0], b[0], 1e-6);
    try std.testing.expectApproxEqAbs(a[1], b[1], 1e-6);
    try std.testing.expectApproxEqAbs(p[2], q[2], 1e-6);
}

test "toe-in turns the barrel onto the aim point" {
    const muzzle: V3 = .{ 0.14, -0.1, 0.62 };
    const dir = unit(V3{ -0.05, 0.08, 1 });
    const target: V3 = .{ 0, 0, 30 };
    const turn = toeIn(muzzle, dir, target);
    const turned = rotate(dir, turn.axis, turn.angle);

    try std.testing.expect(missAt(muzzle, dir, target) > 0.5);
    try std.testing.expect(missAt(muzzle, turned, target) < 1e-3);
}

test "toe-in about the grip still converges within a centimetre at 30 m" {
    const grip: V3 = .{ 0.16, -0.17, 0.2 };
    const muzzle: V3 = .{ 0.13, -0.1, 0.65 };
    const dir = unit(V3{ -0.2, 0.1, 1 });
    const target: V3 = .{ 0, 0, 30 };
    var moved = muzzle;
    var turned = dir;

    for (0..toe_passes) |_| {
        const turn = toeIn(moved, turned, target);

        moved = grip + rotate(moved - grip, turn.axis, turn.angle);
        turned = rotate(turned, turn.axis, turn.angle);
    }

    try std.testing.expect(missAt(moved, turned, target) < 0.01);
}

test "a barrel already on target needs no turn" {
    const muzzle: V3 = .{ 0.1, -0.1, 0.5 };
    const target: V3 = .{ 0, 0, 30 };
    const turn = toeIn(muzzle, target - muzzle, target);

    try std.testing.expectApproxEqAbs(@as(f32, 0), turn.angle, 1e-5);
}
