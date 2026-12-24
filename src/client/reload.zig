const std = @import("std");
const shared = @import("shared");
const feel = @import("feel.zig");
const sniper = @import("sniper.zig");

const Vec3 = shared.math.Vec3;
const Offset = feel.Offset;
const weapons = shared.weapons;

pub const Kind = enum { mag, pistol, shells, rocket, bolt, single, simple };

pub const Key = struct {
    t: f32,
    gun: Offset = .{},
    item: Vec3 = .{},
    hand: f32 = 0,
    slide: f32 = 0,
    round: f32 = 0,
    item_pitch: f32 = 0,
};

pub const Pose = struct {
    gun: Offset = .{},
    item: Vec3 = .{},
    hand: f32 = 0,
    slide: f32 = 0,
    round: f32 = 0,
    item_pitch: f32 = 0,
};

const tilt: Offset = .{ .x = -0.06, .y = 0.065, .rise = 0.24, .cant = -0.55 };
const slap: Offset = .{ .x = -0.06, .y = 0.078, .rise = 0.3, .cant = -0.5 };

const mag_swap = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.14, .gun = tilt, .hand = 1 },
    .{ .t = 0.26, .gun = tilt, .item = .{ .y = -0.09 }, .hand = 1 },
    .{ .t = 0.4, .gun = tilt, .item = .{ .x = -0.05, .y = -0.4 }, .hand = 1 },
    .{ .t = 0.52, .gun = tilt, .item = .{ .x = -0.03, .y = -0.12 }, .hand = 1 },
    .{ .t = 0.68, .gun = tilt, .hand = 1 },
    .{ .t = 0.73, .gun = slap, .hand = 1 },
    .{ .t = 0.86, .gun = .{ .rise = 0.04, .cant = -0.1 } },
    .{ .t = 1 },
};

const charge = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.4, .gun = .{ .z = 0.025, .rise = 0.08, .cant = -0.12 } },
    .{ .t = 1 },
};

const pistol_tilt: Offset = .{ .x = -0.05, .y = 0.06, .rise = 0.3, .cant = -0.45 };
const pistol_slap: Offset = .{ .x = -0.05, .y = 0.072, .rise = 0.4, .cant = -0.4 };

const pistol_swap = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.14, .gun = pistol_tilt, .hand = 1 },
    .{ .t = 0.28, .gun = pistol_tilt, .item = .{ .y = -0.06 }, .hand = 1 },
    .{ .t = 0.42, .gun = pistol_tilt, .item = .{ .y = -0.4 }, .hand = 1 },
    .{ .t = 0.56, .gun = pistol_tilt, .item = .{ .y = -0.1 }, .hand = 1 },
    .{ .t = 0.7, .gun = pistol_tilt, .hand = 1 },
    .{ .t = 0.75, .gun = pistol_slap, .hand = 1 },
    .{ .t = 0.88, .gun = .{ .rise = 0.05 } },
    .{ .t = 1 },
};

const slide = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.3, .gun = .{ .z = 0.02, .rise = 0.12 } },
    .{ .t = 1 },
};

const shell_tilt: Offset = .{ .x = -0.03, .y = 0.015, .rise = 0.08, .cant = -0.6 };

const shells_open = [_]Key{
    .{ .t = 0 },
    .{ .t = 1, .gun = shell_tilt },
};

const one_shell = [_]Key{
    .{ .t = 0, .gun = shell_tilt, .item = .{ .x = -0.02, .y = -0.16 }, .hand = 1 },
    .{ .t = 0.45, .gun = shell_tilt, .item = .{ .y = -0.025 }, .hand = 1 },
    .{ .t = 0.7, .gun = .{ .x = -0.03, .y = 0.022, .rise = 0.11, .cant = -0.58 }, .hand = 1 },
    .{ .t = 1, .gun = shell_tilt, .item = .{ .x = -0.02, .y = -0.16 }, .hand = 1 },
};

const shells_close = [_]Key{
    .{ .t = 0, .gun = shell_tilt },
    .{ .t = 0.5, .gun = .{ .z = 0.03, .rise = 0.06, .cant = -0.2 } },
    .{ .t = 1 },
};

const rocket_away: Vec3 = .{ .x = -0.24, .y = -0.56, .z = 0.07 };
const rocket_low: Offset = .{ .x = 0.12, .y = -0.1, .z = -0.09, .rise = 0.24, .tip = -0.18, .cant = -0.22 };

const rocket_load = [_]Key{
    .{ .t = 0, .item = rocket_away, .item_pitch = 0.28 },
    .{ .t = 0.16, .gun = .{ .x = 0.065, .y = -0.075, .z = -0.055, .rise = 0.16, .tip = -0.12, .cant = -0.16 }, .item = rocket_away, .hand = 0.4, .item_pitch = 0.28 },
    .{ .t = 0.32, .gun = rocket_low, .item = .{ .x = -0.23, .y = -0.16, .z = -0.31 }, .hand = 1, .item_pitch = 0.36 },
    .{ .t = 0.46, .gun = rocket_low, .item = .{ .x = -0.12, .y = 0.035, .z = -0.27 }, .hand = 1, .item_pitch = 0.18 },
    .{ .t = 0.59, .gun = rocket_low, .item = .{ .z = -0.18 }, .hand = 1 },
    .{ .t = 0.73, .gun = .{ .x = 0.10, .y = -0.082, .z = -0.11, .rise = 0.29, .tip = -0.16, .cant = -0.2 }, .hand = 1 },
    .{ .t = 0.79, .gun = .{ .x = 0.087, .y = -0.074, .z = -0.125, .rise = 0.26, .tip = -0.14, .cant = -0.17 }, .hand = 0.8 },
    .{ .t = 0.91, .gun = .{ .x = 0.015, .y = -0.016, .z = -0.02, .rise = 0.05, .cant = -0.035 }, .hand = 0.22 },
    .{ .t = 1 },
};

const bolt_cycle = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.16, .gun = .{ .x = -0.035, .y = 0.012, .rise = 0.09, .cant = 0.38 }, .item = .{ .y = 0.035 }, .hand = 1 },
    .{ .t = 0.4, .gun = .{ .x = -0.04, .y = 0.012, .z = 0.04, .rise = 0.13, .cant = 0.46 }, .item = .{ .y = 0.05, .z = 0.12 }, .hand = 1 },
    .{ .t = 0.62, .gun = .{ .x = -0.03, .y = 0.01, .z = -0.01, .rise = 0.08, .cant = 0.34 }, .item = .{ .y = 0.03 }, .hand = 1 },
    .{ .t = 0.82, .gun = .{ .x = -0.008, .rise = 0.02, .cant = 0.07 } },
    .{ .t = 1 },
};

const load_tilt: Offset = .{ .x = -0.02, .y = 0.012, .rise = 0.07, .cant = 0.34 };
const load_cant: Offset = .{ .x = -0.03, .y = 0.018, .rise = 0.1, .cant = 0.42, .tip = -0.05 };
const bolt_back: Vec3 = .{ .y = 0.02, .z = 0.09 };
const round_low: Vec3 = .{ .x = 0.06, .y = -0.25, .z = 0.02 };
const round_near: Vec3 = .{ .x = 0.07, .y = -0.01, .z = -0.06 };
const port: Vec3 = .{ .y = 0.035, .z = -0.1 };
const port_in: Vec3 = .{ .x = -0.01, .y = 0.03, .z = -0.12 };

const single_load = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.08 },
    .{ .t = 0.2, .gun = load_tilt, .hand = 1 },
    .{ .t = 0.3, .gun = load_tilt, .item = bolt_back, .slide = 0.09, .hand = 1 },
    .{ .t = 0.4, .gun = load_cant, .item = round_low, .slide = 0.09, .hand = 1, .round = 1 },
    .{ .t = 0.48, .gun = load_cant, .item = round_near, .slide = 0.09, .hand = 1, .round = 1 },
    .{ .t = 0.57, .gun = load_cant, .item = port, .slide = 0.09, .hand = 1, .round = 1 },
    .{ .t = 0.62, .gun = load_cant, .item = port_in, .slide = 0.09, .hand = 1 },
    .{ .t = 0.7, .gun = load_tilt, .item = bolt_back, .slide = 0.09, .hand = 1 },
    .{ .t = 0.78, .gun = load_tilt, .hand = 1 },
    .{ .t = 0.9, .gun = .{ .rise = 0.02, .cant = 0.06 } },
    .{ .t = 1 },
};

const simple_dip = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.25, .gun = .{ .y = -0.07, .rise = -0.6 } },
    .{ .t = 0.75, .gun = .{ .y = -0.07, .rise = -0.6 } },
    .{ .t = 1 },
};

const cell_tilt: Offset = .{ .x = -0.05, .y = 0.055, .rise = 0.2, .cant = -0.48 };
const cell_drift: Offset = .{ .x = -0.056, .y = 0.062, .z = 0.008, .rise = 0.235, .cant = -0.54 };

const cell_swap = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.13, .gun = cell_tilt, .hand = 0.96 },
    .{ .t = 0.22, .gun = cell_drift, .item = .{ .y = -0.035 }, .hand = 1 },
    .{ .t = 0.4, .gun = cell_drift, .item = .{ .x = -0.05, .y = -0.4 }, .hand = 1 },
    .{ .t = 0.57, .gun = cell_tilt, .item = .{ .x = -0.012, .y = -0.1 }, .hand = 1 },
    .{ .t = 0.67, .gun = .{ .x = -0.054, .y = 0.07, .rise = 0.27, .cant = -0.47 }, .hand = 1 },
    .{ .t = 0.74, .gun = .{ .x = -0.042, .y = 0.05, .rise = 0.2, .cant = -0.36 }, .hand = 0.9 },
    .{ .t = 0.88, .gun = .{ .x = -0.006, .y = 0.006, .rise = 0.02, .cant = -0.05 }, .hand = 0.12 },
    .{ .t = 1 },
};

const recharge = [_]Key{
    .{ .t = 0 },
    .{ .t = 0.2, .gun = .{ .x = -0.03, .y = 0.03, .z = 0.03, .rise = 0.16, .cant = -0.42 } },
    .{ .t = 0.5, .gun = .{ .x = -0.035, .y = 0.036, .z = 0.035, .rise = 0.19, .cant = -0.5 } },
    .{ .t = 0.72, .gun = .{ .x = -0.03, .y = 0.034, .z = 0.05, .rise = 0.21, .cant = -0.4 } },
    .{ .t = 0.82, .gun = .{ .x = -0.012, .y = 0.012, .z = -0.012, .rise = 0.05, .cant = -0.14 } },
    .{ .t = 1 },
};

pub fn fluid(k: Kind, t: f32, has_mag: bool) ?Pose {
    return switch (k) {
        .mag, .pistol => flow(if (has_mag) &cell_swap else &recharge, t),
        else => null,
    };
}

const scope_tilt: Offset = .{ .x = -0.015, .y = 0.006, .z = 0.05, .rise = 0.22, .tip = 0.03, .cant = -0.34 };

pub fn tilted(t: f32) Pose {
    return .{ .gun = Offset.mix(.{}, scope_tilt, sniper.tilt(t)) };
}

pub fn kind(spec: weapons.Spec, has_mag: bool) Kind {
    return switch (spec.class) {
        .launcher => .rocket,
        .shotgun => if (has_mag) .mag else .shells,
        .pistol => .pistol,
        .melee => .simple,
        else => if (weapons.singleShot(spec)) .single else .mag,
    };
}

pub fn rocketSeated(p: Pose) bool {
    return p.item.length() < 0.01 and @abs(p.item_pitch) < 0.015;
}

pub fn boltAction(spec: weapons.Spec) bool {
    return weapons.boltAction(spec);
}

pub fn sample(k: Kind, t: f32, empty: bool, shells: u16) Pose {
    return switch (k) {
        .mag => if (empty) split(&mag_swap, &charge, 0.84, t) else play(&mag_swap, t),
        .pistol => if (empty) split(&pistol_swap, &slide, 0.86, t) else play(&pistol_swap, t),
        .shells => shellLoop(t, @max(shells, 1)),
        .rocket => flow(&rocket_load, t),
        .bolt => play(&bolt_cycle, t),
        .single => play(&single_load, t),
        .simple => play(&simple_dip, t),
    };
}

fn split(first: []const Key, last: []const Key, at: f32, t: f32) Pose {
    if (t < at) return play(first, t / at);

    return play(last, (t - at) / (1 - at));
}

fn shellLoop(t: f32, shells: u16) Pose {
    const n: f32 = @floatFromInt(@min(shells, 4));
    const open: f32 = 0.12;
    const close: f32 = 0.2;

    if (t < open) return play(&shells_open, t / open);

    if (t > 1 - close) return play(&shells_close, (t - (1 - close)) / close);

    const loop = (t - open) / (1 - open - close) * n;

    return play(&one_shell, loop - @floor(loop));
}

pub fn play(keys: []const Key, t: f32) Pose {
    const at = std.math.clamp(t, 0, 1);
    var i: usize = 0;

    while (i + 2 < keys.len and keys[i + 1].t <= at) i += 1;

    const a = keys[i];
    const b = keys[i + 1];
    const k = smooth((at - a.t) / @max(b.t - a.t, 1e-4));

    return .{
        .gun = Offset.mix(a.gun, b.gun, k),
        .item = a.item.lerp(b.item, k),
        .hand = a.hand + (b.hand - a.hand) * k,
        .slide = a.slide + (b.slide - a.slide) * k,
        .round = a.round + (b.round - a.round) * k,
        .item_pitch = a.item_pitch + (b.item_pitch - a.item_pitch) * k,
    };
}

pub fn flow(keys: []const Key, t: f32) Pose {
    const at = std.math.clamp(t, 0, 1);
    var i: usize = 0;

    while (i + 2 < keys.len and keys[i + 1].t <= at) i += 1;

    const a = keys[i];
    const b = keys[i + 1];
    const span = @max(b.t - a.t, 1e-4);
    const before = keys[i -| 1];
    const after = keys[@min(i + 2, keys.len - 1)];
    const k = std.math.clamp((at - a.t) / span, 0, 1);
    const p0 = values(a);
    const p1 = values(b);
    const m0 = if (i == 0) @as([14]f32, @splat(0)) else slope(before, b, span);
    const m1 = if (i + 2 >= keys.len) @as([14]f32, @splat(0)) else slope(a, after, span);
    const k2 = k * k;
    const k3 = k2 * k;
    var out: [14]f32 = undefined;

    for (&out, p0, p1, m0, m1) |*o, v0, v1, s0, s1| {
        o.* = (2 * k3 - 3 * k2 + 1) * v0 + (k3 - 2 * k2 + k) * s0 + (-2 * k3 + 3 * k2) * v1 + (k3 - k2) * s1;
    }

    return pose(out);
}

fn slope(a: Key, b: Key, span: f32) [14]f32 {
    const va = values(a);
    const vb = values(b);
    const dt = @max(b.t - a.t, 1e-4);
    var out: [14]f32 = undefined;

    for (&out, va, vb) |*o, x, y| o.* = (y - x) / dt * span;

    return out;
}

fn values(k: Key) [14]f32 {
    const g = k.gun;

    return .{ g.x, g.y, g.z, g.pitch, g.yaw, g.roll, g.cant, g.tip, g.rise, k.item.x, k.item.y, k.item.z, k.hand, k.item_pitch };
}

fn pose(v: [14]f32) Pose {
    return .{
        .gun = .{ .x = v[0], .y = v[1], .z = v[2], .pitch = v[3], .yaw = v[4], .roll = v[5], .cant = v[6], .tip = v[7], .rise = v[8] },
        .item = .{ .x = v[9], .y = v[10], .z = v[11] },
        .hand = std.math.clamp(v[12], 0, 1),
        .item_pitch = v[13],
    };
}

test "a cell swap never stops dead between grabbing and seating the cell" {
    var last = fluid(.mag, 0, true).?;
    var i: usize = 1;

    while (i <= 200) : (i += 1) {
        const t = @as(f32, @floatFromInt(i)) / 200;
        const now = fluid(.mag, t, true).?;
        const step = now.item.distance(last.item) + @abs(now.gun.rise - last.gun.rise) + @abs(now.gun.cant - last.gun.cant) + @abs(now.hand - last.hand);

        if (t > 0.05 and t < 0.92) try std.testing.expect(step > 0.0002);

        try std.testing.expect(now.item.distance(last.item) < 0.03);
        last = now;
    }

    try std.testing.expectApproxEqAbs(@as(f32, 0), last.item.length(), 1e-4);
}

fn smooth(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);

    return k * k * (3 - 2 * k);
}
