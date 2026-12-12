const std = @import("std");

pub const Kind = enum(u8) {
    pistol,
    magnum,
    smg,
    rifle,
    dmr,
    sniper,
    shotgun,
    lmg,
    spinner,
    rocket,
    aircraft_gun,
    grenade_throw,
    gun_throw,
    fireball,
    blast,
    blast_big,
    dry,
    swap,
    mag_out,
    mag_in,
    mag_slap,
    charge,
    slide,
    shell,
    pump,
    bolt_open,
    bolt_close,
    rocket_in,
    rocket_seat,
    swing,
    swing_heavy,
    hit_light,
    hit_heavy,
    wall_hit,
    blocked,
    parry,
    clash,
    grab,
    escape,
    disarm,
    choke_give,
    choke_take,
    hurt,
    hurt_heavy,
    death,
    knockdown,
    kill,
    pickup,
    jump,
    land_soft,
    land_hard,
    crash,
    wreck,
    tyre_pop,
    vehicle_land,
    launch,
    spin,
    near_miss,
    nitro_yellow,
    nitro_blue,
    nitro_orange,
    nitro_shock,
    shockwave_near,
    preview,
};

pub const Pulse = struct {
    at: f32 = 0,
    attack: f32 = 0,
    hold: f32 = 0,
    decay: f32 = 0,
    low: f32 = 0,
    high: f32 = 0,

    pub fn end(p: Pulse) f32 {
        return p.at + p.attack + p.hold + p.decay;
    }

    fn envelope(p: Pulse, t: f32) f32 {
        const x = t - p.at;

        if (x < 0 or x > p.attack + p.hold + p.decay) return 0;

        if (x < p.attack) return x / p.attack;

        if (x <= p.attack + p.hold) return 1;

        const k = 1 - (x - p.attack - p.hold) / p.decay;

        return k * k;
    }

    fn peak(p: Pulse, from: f32, to: f32) f32 {
        const top = p.at + p.attack;

        if (to < p.at or from > p.end()) return 0;

        if (from <= top + p.hold and to >= top) return 1;

        return @max(p.envelope(@max(from, p.at)), p.envelope(@min(to, p.end())));
    }
};

pub fn pattern(k: Kind) []const Pulse {
    return switch (k) {
        .pistol => &.{.{ .hold = 0.02, .decay = 0.05, .low = 0.22, .high = 0.55 }},
        .magnum => &.{.{ .hold = 0.035, .decay = 0.09, .low = 0.75, .high = 0.6 }},
        .smg => &.{.{ .hold = 0.016, .decay = 0.022, .high = 0.4 }},
        .rifle => &.{.{ .hold = 0.024, .decay = 0.038, .low = 0.34, .high = 0.42 }},
        .dmr => &.{.{ .hold = 0.032, .decay = 0.075, .low = 0.55, .high = 0.55 }},
        .sniper => &.{ .{ .hold = 0.05, .decay = 0.16, .low = 1, .high = 0.75 }, .{ .at = 0.2, .attack = 0.02, .hold = 0.02, .decay = 0.12, .low = 0.32 } },
        .shotgun => &.{ .{ .hold = 0.02, .decay = 0.05, .high = 0.9 }, .{ .hold = 0.065, .decay = 0.14, .low = 1, .high = 0.4 } },
        .lmg => &.{.{ .hold = 0.028, .decay = 0.045, .low = 0.5, .high = 0.3 }},
        .spinner => &.{.{ .hold = 0.014, .decay = 0.024, .high = 0.44 }},
        .rocket => &.{ .{ .attack = 0.015, .hold = 0.06, .decay = 0.08, .low = 0.55, .high = 0.9 }, .{ .at = 0.08, .attack = 0.05, .hold = 0.1, .decay = 0.3, .low = 0.75, .high = 0.2 } },
        .aircraft_gun => &.{.{ .hold = 0.02, .decay = 0.03, .low = 0.3, .high = 0.25 }},
        .grenade_throw => &.{ .{ .hold = 0.025, .decay = 0.02, .high = 0.55 }, .{ .at = 0.12, .attack = 0.08, .hold = 0.03, .decay = 0.12, .low = 0.4, .high = 0.12 } },
        .gun_throw => &.{.{ .attack = 0.07, .hold = 0.03, .decay = 0.1, .low = 0.35, .high = 0.18 }},
        .fireball => &.{.{ .attack = 0.03, .hold = 0.05, .decay = 0.15, .low = 0.35, .high = 0.5 }},
        .blast => &.{ .{ .hold = 0.08, .decay = 0.32, .low = 1, .high = 0.72 }, .{ .at = 0.2, .attack = 0.04, .hold = 0.05, .decay = 0.28, .low = 0.42, .high = 0.14 } },
        .blast_big => &.{ .{ .hold = 0.15, .decay = 0.45, .low = 1, .high = 1 }, .{ .at = 0.28, .attack = 0.05, .hold = 0.1, .decay = 0.55, .low = 0.7, .high = 0.3 } },
        .dry => &.{.{ .hold = 0.014, .decay = 0.012, .high = 0.42 }},
        .swap => &.{.{ .hold = 0.012, .decay = 0.02, .high = 0.24 }},
        .mag_out => &.{.{ .hold = 0.016, .decay = 0.024, .high = 0.34 }},
        .mag_in => &.{.{ .hold = 0.022, .decay = 0.04, .low = 0.32, .high = 0.34 }},
        .mag_slap => &.{.{ .hold = 0.025, .decay = 0.05, .low = 0.52, .high = 0.24 }},
        .charge => &.{ .{ .hold = 0.018, .decay = 0.018, .high = 0.45 }, .{ .at = 0.09, .hold = 0.022, .decay = 0.036, .low = 0.32, .high = 0.52 } },
        .slide => &.{ .{ .hold = 0.014, .decay = 0.014, .high = 0.36 }, .{ .at = 0.065, .hold = 0.02, .decay = 0.03, .low = 0.22, .high = 0.45 } },
        .shell => &.{.{ .hold = 0.022, .decay = 0.036, .low = 0.26, .high = 0.3 }},
        .pump => &.{ .{ .hold = 0.03, .decay = 0.025, .low = 0.4, .high = 0.3 }, .{ .at = 0.11, .hold = 0.032, .decay = 0.04, .low = 0.52, .high = 0.42 } },
        .bolt_open => &.{.{ .hold = 0.022, .decay = 0.04, .low = 0.16, .high = 0.36 }},
        .bolt_close => &.{.{ .hold = 0.026, .decay = 0.05, .low = 0.36, .high = 0.46 }},
        .rocket_in => &.{.{ .hold = 0.03, .decay = 0.06, .low = 0.3, .high = 0.2 }},
        .rocket_seat => &.{.{ .hold = 0.036, .decay = 0.07, .low = 0.55, .high = 0.35 }},
        .swing => &.{.{ .attack = 0.05, .hold = 0.02, .decay = 0.07, .high = 0.22 }},
        .swing_heavy => &.{.{ .attack = 0.11, .hold = 0.03, .decay = 0.1, .low = 0.22, .high = 0.34 }},
        .hit_light => &.{.{ .hold = 0.03, .decay = 0.07, .low = 0.45, .high = 0.52 }},
        .hit_heavy => &.{.{ .hold = 0.065, .decay = 0.16, .low = 0.92, .high = 0.6 }},
        .wall_hit => &.{.{ .hold = 0.015, .decay = 0.03, .low = 0.15, .high = 0.36 }},
        .blocked => &.{.{ .hold = 0.02, .decay = 0.05, .low = 0.2, .high = 0.72 }},
        .parry => &.{ .{ .hold = 0.015, .decay = 0.018, .high = 0.82 }, .{ .at = 0.065, .hold = 0.02, .decay = 0.1, .low = 0.3, .high = 0.55 } },
        .clash => &.{.{ .hold = 0.04, .decay = 0.12, .low = 0.62, .high = 0.86 }},
        .grab => &.{.{ .hold = 0.03, .decay = 0.06, .low = 0.36, .high = 0.26 }},
        .escape => &.{ .{ .hold = 0.022, .decay = 0.032, .low = 0.22, .high = 0.6 }, .{ .at = 0.07, .hold = 0.02, .decay = 0.06, .low = 0.42, .high = 0.3 } },
        .disarm => &.{.{ .hold = 0.022, .decay = 0.05, .low = 0.25, .high = 0.45 }},
        .choke_give => &.{.{ .attack = 0.04, .hold = 0.08, .decay = 0.12, .low = 0.3, .high = 0.1 }},
        .choke_take => &.{ .{ .attack = 0.015, .hold = 0.05, .decay = 0.08, .low = 0.66, .high = 0.06 }, .{ .at = 0.18, .attack = 0.015, .hold = 0.04, .decay = 0.12, .low = 0.45 } },
        .hurt => &.{.{ .hold = 0.05, .decay = 0.14, .low = 0.66, .high = 0.36 }},
        .hurt_heavy => &.{.{ .hold = 0.08, .decay = 0.25, .low = 0.96, .high = 0.52 }},
        .death => &.{ .{ .hold = 0.16, .decay = 0.2, .low = 1, .high = 0.62 }, .{ .at = 0.38, .attack = 0.02, .hold = 0.06, .decay = 0.5, .low = 0.62, .high = 0.1 } },
        .knockdown => &.{ .{ .hold = 0.04, .decay = 0.05, .low = 0.5, .high = 0.5 }, .{ .at = 0.12, .hold = 0.05, .decay = 0.12, .low = 0.72, .high = 0.4 } },
        .kill => &.{ .{ .hold = 0.016, .decay = 0.018, .high = 0.36 }, .{ .at = 0.075, .hold = 0.022, .decay = 0.04, .high = 0.52 } },
        .pickup => &.{.{ .hold = 0.016, .decay = 0.03, .high = 0.28 }},
        .jump => &.{.{ .hold = 0.014, .decay = 0.04, .low = 0.22, .high = 0.1 }},
        .land_soft => &.{.{ .hold = 0.022, .decay = 0.07, .low = 0.38, .high = 0.12 }},
        .land_hard => &.{ .{ .hold = 0.05, .decay = 0.18, .low = 0.92, .high = 0.36 }, .{ .at = 0.13, .hold = 0.02, .decay = 0.1, .low = 0.3 } },
        .crash => &.{.{ .hold = 0.055, .decay = 0.2, .low = 0.9, .high = 0.65 }},
        .wreck => &.{ .{ .hold = 0.2, .decay = 0.5, .low = 1, .high = 0.82 }, .{ .at = 0.28, .attack = 0.03, .hold = 0.07, .decay = 0.25, .low = 0.8, .high = 0.42 }, .{ .at = 0.62, .attack = 0.03, .hold = 0.05, .decay = 0.35, .low = 0.5, .high = 0.2 } },
        .tyre_pop => &.{ .{ .hold = 0.022, .decay = 0.02, .high = 1 }, .{ .at = 0.055, .attack = 0.01, .hold = 0.06, .decay = 0.25, .low = 0.56, .high = 0.26 } },
        .vehicle_land => &.{ .{ .hold = 0.04, .decay = 0.14, .low = 0.78, .high = 0.3 }, .{ .at = 0.12, .hold = 0.02, .decay = 0.08, .low = 0.28 } },
        .launch => &.{.{ .attack = 0.1, .hold = 0.05, .decay = 0.15, .low = 0.16, .high = 0.36 }},
        .spin => &.{.{ .attack = 0.15, .hold = 0.1, .decay = 0.2, .low = 0.16, .high = 0.3 }},
        .near_miss => &.{.{ .attack = 0.03, .hold = 0.02, .decay = 0.08, .high = 0.26 }},
        .nitro_yellow => &.{.{ .attack = 0.02, .hold = 0.04, .decay = 0.1, .low = 0.26, .high = 0.3 }},
        .nitro_blue => &.{.{ .attack = 0.02, .hold = 0.06, .decay = 0.15, .low = 0.36, .high = 0.56 }},
        .nitro_orange => &.{ .{ .attack = 0.02, .hold = 0.08, .decay = 0.2, .low = 0.66, .high = 0.6 }, .{ .at = 0.13, .hold = 0.02, .decay = 0.1, .high = 0.5 } },
        .nitro_shock => &.{ .{ .hold = 0.05, .decay = 0.05, .low = 0.2, .high = 0.82 }, .{ .at = 0.09, .attack = 0.02, .hold = 0.18, .decay = 0.5, .low = 1, .high = 0.7 } },
        .shockwave_near => &.{.{ .attack = 0.04, .hold = 0.08, .decay = 0.3, .low = 0.62, .high = 0.26 }},
        .preview => &.{.{ .hold = 0.12, .decay = 0.14, .low = 0.72, .high = 0.5 }},
    };
}

pub fn length(k: Kind) f32 {
    var end: f32 = 0;

    for (pattern(k)) |p| end = @max(end, p.end());

    return end;
}

pub const Frame = struct {
    low: f32 = 0,
    high: f32 = 0,

    pub fn peak(f: Frame) f32 {
        return @max(f.low, f.high);
    }

    fn mix(a: Frame, b: Frame) Frame {
        return .{ .low = a.low + b.low * (1 - a.low), .high = a.high + b.high * (1 - a.high) };
    }
};

pub const Textures = struct {
    offroad: f32 = 0,
    drift: f32 = 0,
    flat: f32 = 0,
    flat_rate: f32 = 6,
    scrape: f32 = 0,
    boost: f32 = 0,
    charge: f32 = 0,
    spinup: f32 = 0,

    pub fn any(t: Textures) bool {
        return t.offroad > 0 or t.drift > 0 or t.flat > 0 or t.scrape > 0 or t.boost > 0 or t.charge > 0 or t.spinup > 0;
    }

    pub fn at(t: Textures, clock: f32, thump: f32) Frame {
        var out: Frame = .{};

        if (t.offroad > 0) out = out.mix(.{ .low = t.offroad * (0.07 + 0.17 * grain(clock, 22, 1)), .high = t.offroad * 0.1 * grain(clock, 31, 2) });

        if (t.drift > 0) out = out.mix(.{ .low = 0.05 * t.drift, .high = t.drift * (0.14 + 0.18 * grain(clock, 38, 3)) });

        if (t.flat > 0) {
            const phase = thump - @floor(thump);

            out = out.mix(.{ .low = t.flat * @as(f32, if (phase < 0.32) 0.52 else 0.05), .high = t.flat * @as(f32, if (phase < 0.14) 0.2 else 0) });
        }

        if (t.scrape > 0) out = out.mix(.{ .low = t.scrape * 0.2 * grain(clock, 27, 4), .high = t.scrape * (0.26 + 0.3 * grain(clock, 45, 5)) });

        if (t.boost > 0) out = out.mix(.{ .low = t.boost * 0.2, .high = t.boost * (0.04 + 0.09 * grain(clock, 30, 6)) });

        if (t.charge > 0) out = out.mix(.{ .low = 0.04 + 0.2 * t.charge, .high = 0.16 * t.charge * t.charge });

        if (t.spinup > 0) out = out.mix(.{ .low = 0.05 * t.spinup, .high = 0.05 + 0.2 * t.spinup });

        return out;
    }
};

fn grain(clock: f32, rate: f32, seed: u32) f32 {
    const step: u32 = @intFromFloat(@mod(@floor(clock * rate), 65536));
    var h = (step +% seed *% 7919) *% 0x9e3779b1;

    h ^= h >> 15;
    h *%= 0x85ebca6b;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h & 1023)) / 1023;
}

pub const voice_count = 12;

const Voice = struct {
    live: bool = false,
    kind: Kind = .preview,
    age: f32 = 0,
    gain: f32 = 1,
    side: f32 = 0,
    stretch: f32 = 1,

    fn end(v: Voice) f32 {
        return length(v.kind) * v.stretch;
    }

    fn energy(v: Voice) f32 {
        return v.gain * @max(0, 1 - v.age / @max(v.end(), 0.001));
    }

    fn frame(v: Voice, from: f32, to: f32) Frame {
        var out: Frame = .{};

        for (pattern(v.kind)) |p| {
            const k = p.peak((v.age + from) / v.stretch, (v.age + to) / v.stretch);

            out.low = @max(out.low, p.low * k);
            out.high = @max(out.high, p.high * k);
        }

        return pan(.{ .low = out.low * v.gain, .high = out.high * v.gain }, v.side);
    }
};

pub fn pan(f: Frame, side: f32) Frame {
    if (side > 0) {
        const moved = f.low * 0.6 * @min(side, 1);

        return .{ .low = f.low - moved, .high = @min(1, f.high * (1 + 0.15 * side) + moved * 0.5) };
    }

    const moved = f.high * 0.6 * @min(-side, 1);

    return .{ .low = @min(1, f.low * (1 - 0.15 * side) + moved * 0.5), .high = f.high - moved };
}

pub const Played = struct { kind: Kind, gain: f32, side: f32 };

pub const Mixer = struct {
    voices: [voice_count]Voice = @splat(.{}),
    textures: Textures = .{},
    clock: f32 = 0,
    thump: f32 = 0,
    news: [16]Played = undefined,
    fresh: usize = 0,

    pub fn play(m: *Mixer, kind: Kind, gain: f32, side: f32) void {
        const level = std.math.clamp(gain, 0, 1);

        if (level < 0.04) return;

        const stretched = kind == .blast or kind == .blast_big or kind == .crash;
        const voice: Voice = .{ .live = true, .kind = kind, .gain = level, .side = std.math.clamp(side, -1, 1), .stretch = if (stretched) 0.55 + 0.45 * level else 1 };

        if (m.fresh < m.news.len) {
            m.news[m.fresh] = .{ .kind = kind, .gain = level, .side = voice.side };
            m.fresh += 1;
        }

        var free: ?usize = null;
        var weakest: usize = 0;

        for (&m.voices, 0..) |*v, i| {
            if (!v.live) {
                if (free == null) free = i;

                continue;
            }

            if (v.kind == kind and level >= v.gain * 0.8) {
                v.* = voice;

                return;
            }

            if (v.energy() < m.voices[weakest].energy()) weakest = i;
        }

        m.voices[free orelse weakest] = voice;
    }

    pub fn dropShots(m: *Mixer) void {
        var kept: usize = 0;

        for (m.news[0..m.fresh]) |n| {
            if (isShot(n.kind)) continue;

            m.news[kept] = n;
            kept += 1;
        }

        m.fresh = kept;

        for (&m.voices) |*v| {
            if (isShot(v.kind)) v.live = false;
        }
    }

    pub fn peek(m: *const Mixer, from: f32, to: f32) Frame {
        var out: Frame = if (m.textures.any()) m.textures.at(m.clock + from, m.thump + from * m.textures.flat_rate) else .{};

        for (m.voices) |v| {
            if (v.live) out = out.mix(v.frame(from, to));
        }

        return out;
    }

    pub fn step(m: *Mixer, dt: f32) Frame {
        const out = m.peek(0, dt);

        m.clock = @mod(m.clock + dt, 600);
        m.thump = @mod(m.thump + dt * m.textures.flat_rate, 1);

        for (&m.voices) |*v| {
            if (!v.live) continue;

            v.age += dt;

            if (v.age >= v.end()) v.live = false;
        }

        return out;
    }

    pub fn busy(m: *const Mixer) bool {
        if (m.textures.any()) return true;

        for (m.voices) |v| {
            if (v.live) return true;
        }

        return false;
    }

    pub fn quiet(m: *Mixer) void {
        m.textures = .{};

        for (&m.voices) |*v| {
            if (v.kind != .preview) v.live = false;
        }
    }
};

pub fn isShot(kind: Kind) bool {
    return switch (kind) {
        .pistol, .magnum, .smg, .rifle, .dmr, .sniper, .shotgun, .lmg, .spinner, .rocket, .aircraft_gun => true,
        else => false,
    };
}

pub var mixer: Mixer = .{};

pub fn play(kind: Kind, gain: f32) void {
    mixer.play(kind, gain, 0);
}

pub fn playFrom(kind: Kind, gain: f32, side: f32) void {
    mixer.play(kind, gain, side);
}

pub fn bearing(dx: f32, dz: f32, yaw: f32) f32 {
    const flat = @sqrt(dx * dx + dz * dz);

    if (flat < 0.6) return 0;

    return (dz * @sin(yaw) - dx * @cos(yaw)) / flat;
}

pub fn blastReach(radius: f32) f32 {
    return 12 + radius * 5;
}

pub fn blast(radius: f32, distance: f32, side: f32) void {
    const near = std.math.clamp(1 - @max(0, distance - radius * 0.5) / blastReach(radius), 0, 1);

    if (near <= 0) return;

    mixer.play(if (radius >= 5) .blast_big else .blast, std.math.pow(f32, near, 1.3), side);
}

pub fn hurt(amount: f32, side: f32) void {
    const heavy = amount >= 28;

    mixer.play(if (heavy) .hurt_heavy else .hurt, 0.4 + amount / 45, side * 0.8);
}

pub fn landing(speed: f32) void {
    if (speed < 4) return;

    if (speed < 10) return mixer.play(.land_soft, 0.35 + (speed - 4) / 8, 0);

    mixer.play(.land_hard, 0.55 + (speed - 10) / 14, 0);
}

test "every pattern is short, audible and finite" {
    for (std.enums.values(Kind)) |k| {
        const parts = pattern(k);
        var top: f32 = 0;

        try std.testing.expect(parts.len > 0);

        for (parts) |p| {
            try std.testing.expect(p.low >= 0 and p.low <= 1 and p.high >= 0 and p.high <= 1);
            top = @max(top, @max(p.low, p.high));
        }

        try std.testing.expect(top >= 0.2);
        try std.testing.expect(length(k) > 0.02 and length(k) <= 1.2);
    }
}

test "the heavy motor is only asked for pulses long enough to spin it" {
    for (std.enums.values(Kind)) |k| {
        for (pattern(k)) |p| {
            if (p.low > 0.15) try std.testing.expect(p.attack + p.hold + p.decay >= 0.049);
        }
    }
}

test "a short pulse is not lost on a slow frame" {
    var m: Mixer = .{};

    m.play(.dry, 1, 0);

    const first = m.step(0.05);

    try std.testing.expect(first.high > 0.4);
    try std.testing.expectEqual(@as(f32, 0), m.step(0.05).high);
    try std.testing.expect(!m.busy());
}

test "automatic fire restarts one voice instead of stacking" {
    var m: Mixer = .{};

    for (0..30) |_| {
        m.play(.smg, 1, 0);
        _ = m.step(1.0 / 60.0);
    }

    var live: usize = 0;

    for (m.voices) |v| {
        if (v.live) live += 1;
    }

    try std.testing.expectEqual(@as(usize, 1), live);
}

test "a weak blast does not cut off a near one" {
    var m: Mixer = .{};

    m.play(.blast, 1, 0);
    _ = m.step(0.1);
    m.play(.blast, 0.2, 0);

    try std.testing.expect(m.step(0.02).low > 0.8);
}

test "mix stays in range with every voice busy" {
    var m: Mixer = .{};

    for (std.enums.values(Kind)) |k| m.play(k, 1, 0);

    m.textures = .{ .offroad = 1, .drift = 1, .flat = 1, .scrape = 1, .boost = 1, .charge = 1, .spinup = 1 };

    for (0..200) |_| {
        const f = m.step(1.0 / 60.0);

        try std.testing.expect(f.low >= 0 and f.low <= 1 and f.high >= 0 and f.high <= 1);
    }
}

test "textures stop as soon as they are cleared" {
    var m: Mixer = .{};

    m.textures.drift = 1;

    try std.testing.expect(m.step(0.016).high > 0.1);

    m.quiet();

    try std.testing.expectEqual(@as(f32, 0), m.step(0.016).peak());
}

test "a flat tyre thumps rather than hums" {
    var m: Mixer = .{ .textures = .{ .flat = 1, .flat_rate = 5 } };
    var high: u32 = 0;
    var low: u32 = 0;

    for (0..120) |_| {
        const f = m.step(1.0 / 60.0);

        if (f.low > 0.4) high += 1;
        if (f.low < 0.1) low += 1;
    }

    try std.testing.expect(high > 20 and low > 50);
}

test "a changing wheel speed does not make the thump stutter" {
    var m: Mixer = .{ .clock = 300 };
    var edges: u32 = 0;
    var was = false;

    for (0..600) |i| {
        m.textures = .{ .flat = 1, .flat_rate = 5 + 0.01 * @as(f32, @floatFromInt(i % 7)) };

        const on = m.step(1.0 / 120.0).low > 0.4;

        if (on and !was) edges += 1;

        was = on;
    }

    try std.testing.expect(edges >= 24 and edges <= 27);
}

test "blasts fade with distance and lean to their side" {
    mixer = .{};
    blast(4, 3, 0);

    const near = mixer.step(0.02);

    mixer = .{};
    blast(4, 24, 0);

    const far = mixer.step(0.02);

    mixer = .{};
    blast(4, 60, 0);

    try std.testing.expect(!mixer.busy());
    try std.testing.expect(near.low > far.low * 2 and far.low > 0);

    const right = pan(.{ .low = 0.8, .high = 0.5 }, 1);
    const left = pan(.{ .low = 0.8, .high = 0.5 }, -1);

    try std.testing.expect(left.low > right.low + 0.3);
    try std.testing.expect(right.high > left.high + 0.3);
}

test "bearing is positive on the right of the view" {
    try std.testing.expect(bearing(-5, 0, 0) > 0.9);
    try std.testing.expect(bearing(5, 0, 0) < -0.9);
    try std.testing.expect(@abs(bearing(0, 5, 0)) < 0.1);
    try std.testing.expect(bearing(0, 5, std.math.pi / 2.0) > 0.9);
}

test "phones keep reload buzzes and drop shot buzzes" {
    var m: Mixer = .{};

    m.play(.rifle, 1, 0);
    m.play(.mag_in, 1, 0);
    m.dropShots();

    try std.testing.expectEqual(@as(usize, 1), m.fresh);
    try std.testing.expect(m.peek(0, 0.03).low > 0);

    var quiet: Mixer = .{};

    quiet.play(.rifle, 1, 0);
    quiet.dropShots();

    try std.testing.expect(!quiet.busy());
}
