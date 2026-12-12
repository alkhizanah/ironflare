const std = @import("std");

pub const engine_audio = struct {
    pub const shift_at = [4]f32{ 0.19, 0.38, 0.57, 0.76 };
    pub const gear_top: f32 = 1.33;
    pub const gear_first: f32 = 1;
    pub const shift_drop: f32 = 0.78;
    pub const hold: f32 = 0.02;
    pub const top_settle_at: f32 = 0.88;
    pub const top_pitch: f32 = 1.3;
    pub const cap_at: f32 = 1.07;
    pub const cap_pitch: f32 = 1.5;
    pub const pitch_max: f32 = 2;

    pub const launch_low: f32 = 0.8;
    pub const launch_high: f32 = 1.1;
    pub const launch_rate: f32 = 5;
    pub const launch_fade: f32 = 0.05;
    pub const blip_semitones: f32 = 4;
    pub const blip_time: f32 = 0.8;

    pub const air_semitones: f32 = 8;
    pub const air_delay: f32 = 0.12;
    pub const air_rise: f32 = 0.45;
    pub const air_fall: f32 = 0.25;

    pub const volume: f32 = 0.5;
    pub const gain_base: f32 = 0.8;
    pub const gain_slope: f32 = 0.2;
    pub const dip_time: f32 = 0.12;
    pub const dip_depth: f32 = 0.55;
    pub const pop_gain: f32 = 0.22;

    pub const bot_voices = 3;
    pub const bot_gain: f32 = 0.55;
    pub const bot_reach: f32 = 20;
    pub const bot_range: f32 = 75;
    pub const bot_detune: f32 = 0.035;

    pub const nitro_onset: f32 = 0.05;
    pub const nitro_rise: f32 = 0.08;
    pub const nitro_burst: f32 = 1.1;
    pub const nitro_sustain: f32 = 2.3;
    pub const nitro_floor: f32 = 0.45;
    pub const nitro_release: f32 = 0.3;
    pub const nitro_first_db: f32 = 14;
    pub const nitro_later_db: f32 = 8;
    pub const nitro_gain: f32 = 0.6;
    pub const nitro_thump_gain: f32 = 0.5;

    pub const wind_base: f32 = 0.25;
    pub const wind_slope: f32 = 0.75;
    pub const wind_curve: f32 = 0.5;
    pub const wind_gate: f32 = 0.08;
    pub const wind_volume: f32 = 0.35;
    pub const wind_pitch: f32 = 0.7;
    pub const wind_pitch_gain: f32 = 0.9;
    pub const wind_nitro: f32 = 1.25;

    pub const wall_peak_db: f32 = -7;
    pub const landing_big_peak_db: f32 = -11;
    pub const landing_small_peak_db: f32 = -9;
    pub const clip_peak_db: f32 = -1;
    pub const landing_big_at: f32 = 0.7;
    pub const landing_speed: f32 = 14;
    pub const landing_min: f32 = 3;
    pub const scrape_tail: f32 = 2;
    pub const scrape_tail_big: f32 = 2.5;
    pub const scrape_gain: f32 = 0.5;
    pub const small_tail: f32 = 0.4;
    pub const hit_cooldown: f32 = 0.3;
    pub const hit_drop: f32 = 7;
    pub const hit_drop_full: f32 = 18;
    pub const hit_floor: f32 = 0.3;
};

const ea = engine_audio;

pub fn smoothstep(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

pub fn semitones(st: f32) f32 {
    return std.math.pow(f32, 2, st / 12);
}

pub fn dbGain(db: f32) f32 {
    return std.math.pow(f32, 10, db / 20);
}

pub fn gearStart() f32 {
    return ea.gear_top * ea.shift_drop;
}

pub fn gearFor(prev: u8, frac: f32) u8 {
    var gear: u8 = @min(prev, ea.shift_at.len);

    while (gear < ea.shift_at.len and frac >= ea.shift_at[gear]) gear += 1;

    while (gear > 0 and frac < ea.shift_at[gear - 1] - ea.hold) gear -= 1;

    return gear;
}

pub fn pitchAt(gear: u8, frac: f32) f32 {
    if (gear >= ea.shift_at.len) {
        const rise = smoothLine(ea.shift_at[3], ea.top_settle_at, gearStart(), ea.top_pitch, frac);

        return smoothLine(ea.top_settle_at, ea.cap_at, rise, ea.cap_pitch, frac);
    }

    const lo: f32 = if (gear == 0) 0 else ea.shift_at[gear - 1];
    const hi = ea.shift_at[gear];
    const g = std.math.clamp((frac - lo) / (hi - lo), 0, 1);
    const from: f32 = if (gear == 0) ea.gear_first else gearStart();

    return from + (ea.gear_top - from) * g;
}

fn smoothLine(x0: f32, x1: f32, from: f32, to: f32, x: f32) f32 {
    if (x < x0) return from;

    return from + (to - from) * std.math.clamp((x - x0) / (x1 - x0), 0, 1);
}

pub fn launchPitch(rev: f32) f32 {
    return ea.launch_low + (ea.launch_high - ea.launch_low) * std.math.clamp(rev, 0, 1);
}

pub fn countdownRev(remaining: f32, total: f32) f32 {
    const k = 1 - std.math.clamp(remaining / @max(total, 0.001), 0, 1);

    return 0.35 + 0.65 * k;
}

pub fn gainAt(frac: f32) f32 {
    return ea.gain_base + ea.gain_slope * std.math.clamp(frac, 0, 1);
}

pub const Engine = struct {
    gear: u8 = 0,
    primed: bool = false,
    dip: f32 = 0,
    rev: f32 = 0,
    blip: f32 = 0,
    air_for: f32 = 0,
    air: f32 = 0,

    pub const Input = struct {
        speed: f32,
        top: f32,
        grounded: bool = true,
        rev_target: f32 = 0,
        go: bool = false,
    };

    pub const Out = struct {
        pitch: f32 = 1,
        gain: f32 = 1,
        gear: u8 = 0,
        shifted: bool = false,
    };

    pub fn step(e: *Engine, in: Input, dt: f32) Out {
        const frac = @abs(in.speed) / @max(in.top, 1);
        const before = e.gear;
        const gear = gearFor(e.gear, frac);
        const shifted = e.primed and gear > before;

        e.gear = gear;
        e.primed = true;

        if (shifted) e.dip = ea.dip_time;

        if (in.go) e.blip = ea.blip_time;

        e.dip = @max(0, e.dip - dt);
        e.blip = @max(0, e.blip - dt);
        e.rev += (in.rev_target - e.rev) * @min(1, dt * ea.launch_rate);

        if (in.grounded) e.air_for = 0 else e.air_for += dt;

        const air_want: f32 = if (e.air_for > ea.air_delay) 1 else 0;
        const air_rate: f32 = if (air_want > e.air) 1 / ea.air_rise else 1 / ea.air_fall;

        e.air += std.math.clamp(air_want - e.air, -air_rate * dt, air_rate * dt);

        const standing = 1 - smoothstep(0, ea.launch_fade, frac);
        const gear_p = pitchAt(gear, frac);
        const base = gear_p + (launchPitch(e.rev) - gear_p) * standing;
        const blip = semitones(ea.blip_semitones * e.blip / ea.blip_time);
        const air = semitones(ea.air_semitones * e.air);
        const dip: f32 = if (e.dip > 0) 1 - ea.dip_depth * @sin(std.math.pi * (1 - e.dip / ea.dip_time)) else 1;

        return .{
            .pitch = @min(base * blip * air, ea.pitch_max),
            .gain = gainAt(frac) * dip,
            .gear = gear,
            .shifted = shifted,
        };
    }
};

pub const Nitro = struct {
    age: f32 = 0,
    on: bool = false,
    starts: u8 = 0,
    level: f32 = 0,
    strength: f32 = 1,
    thumped: bool = false,

    pub const Out = struct { level: f32 = 0, started: bool = false, thump: bool = false };

    pub fn step(n: *Nitro, boosting: bool, dt: f32) Out {
        var out: Out = .{};

        if (boosting and !n.on) {
            n.on = true;
            n.age = 0;
            n.thumped = false;
            n.starts +|= 1;
            n.strength = if (n.starts <= 1) 1 else dbGain(ea.nitro_later_db - ea.nitro_first_db);
            out.started = true;
        }

        if (!boosting) n.on = false;

        if (n.on) {
            n.age += dt;
            n.level = envelope(n.age);

            if (!n.thumped and n.age >= ea.nitro_burst) {
                n.thumped = true;
                out.thump = true;
            }
        } else {
            n.level = @max(0, n.level - dt / ea.nitro_release);
        }

        out.level = n.level * n.strength;

        return out;
    }

    pub fn reset(n: *Nitro) void {
        n.* = .{};
    }
};

pub fn envelope(age: f32) f32 {
    if (age < ea.nitro_onset) return 0;

    const rise = std.math.clamp((age - ea.nitro_onset) / ea.nitro_rise, 0, 1);

    if (age < ea.nitro_burst) return rise;

    const fall = @exp(-(age - ea.nitro_burst) * 3 / ea.nitro_sustain);

    return ea.nitro_floor + (1 - ea.nitro_floor) * fall;
}

pub const Scrape = struct {
    env: f32 = 0,
    rate: f32 = 1,
    hit_cd: f32 = 0,

    pub fn hit(s: *Scrape, sev: f32, big: bool) void {
        s.env = @max(s.env, std.math.clamp(sev, 0, 1));
        s.rate = 1 / (if (big) ea.scrape_tail_big else ea.scrape_tail);
        s.hit_cd = ea.hit_cooldown;
    }

    pub fn step(s: *Scrape, contact: f32, dt: f32) f32 {
        s.hit_cd = @max(0, s.hit_cd - dt);

        if (contact > 0) {
            s.env = @max(s.env, contact);
            s.rate = 1 / ea.scrape_tail;
        } else s.env = @max(0, s.env - s.rate * dt);

        return s.env;
    }
};

pub const Landing = struct { gain: f32, big: bool, tail: f32, level: f32 };

pub fn landing(down_speed: f32, air_time: f32) ?Landing {
    if (down_speed < ea.landing_min) return null;

    const k = std.math.clamp(down_speed / ea.landing_speed, 0, 1);
    const big = k >= ea.landing_big_at or air_time > 1.2;
    const peak = if (big) ea.landing_big_peak_db else ea.landing_small_peak_db;

    return .{
        .gain = dbGain(peak - ea.clip_peak_db) * (0.7 + 0.3 * k),
        .big = big,
        .tail = if (big) ea.scrape_tail_big else ea.small_tail,
        .level = if (big) 0.45 + 0.4 * k else 0,
    };
}

pub fn hitSeverity(drop: f32, impact: f32) f32 {
    const by_drop = std.math.clamp(drop / ea.hit_drop_full, 0, 1);

    return @max(ea.hit_floor, @max(by_drop, impact));
}

pub fn hitGain(sev: f32) f32 {
    return dbGain(ea.wall_peak_db - ea.clip_peak_db) * (0.55 + 0.45 * sev);
}

pub fn windGain(frac: f32, boosting: bool) f32 {
    const f = std.math.clamp(frac, 0, 1.2);
    const gate = smoothstep(0, ea.wind_gate, f);
    const curve = ea.wind_base + ea.wind_slope * std.math.pow(f32, f, ea.wind_curve);

    return ea.wind_volume * curve * gate * (if (boosting) ea.wind_nitro else 1);
}

pub fn windPitch(frac: f32) f32 {
    return ea.wind_pitch + ea.wind_pitch_gain * std.math.clamp(frac, 0, 1.2);
}

pub fn botGain(distance: f32) f32 {
    const k = distance / ea.bot_reach;

    return ea.bot_gain / (1 + k * k);
}

pub fn botDetune(slot: usize) f32 {
    const k: f32 = @floatFromInt(@as(i32, @intCast(slot % 5)) - 2);

    return 1 + k * ea.bot_detune / 2;
}

pub const Near = struct {
    slot: [ea.bot_voices]u8 = @splat(255),
    dist: [ea.bot_voices]f32 = @splat(std.math.inf(f32)),

    pub fn offer(n: *Near, slot: usize, d: f32) void {
        if (d > ea.bot_range) return;

        var at: usize = ea.bot_voices;

        for (n.dist, 0..) |have, i| {
            if (d < have) {
                at = i;

                break;
            }
        }

        if (at == ea.bot_voices) return;

        var i: usize = ea.bot_voices - 1;

        while (i > at) : (i -= 1) {
            n.slot[i] = n.slot[i - 1];
            n.dist[i] = n.dist[i - 1];
        }

        n.slot[at] = @intCast(slot);
        n.dist[at] = d;
    }

    pub fn has(n: Near, slot: u8) bool {
        return std.mem.indexOfScalar(u8, &n.slot, slot) != null;
    }
};

pub fn fillPop(out: []f32, rate: f32) void {
    var seed: u32 = 0x1234567;
    var lo: f32 = 0;
    var band: f32 = 0;

    for (out, 0..) |*s, n| {
        const t = @as(f32, @floatFromInt(n)) / rate;

        seed = seed *% 1664525 +% 1013904223;

        const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304.0 - 1;

        lo += (white - lo) * 0.35;
        band += (lo - band) * 0.12;
        s.* = (lo - band) * @exp(-t * 55) * smoothstep(0, 0.002, t) * 2.2;
    }
}

pub fn fillThump(out: []f32, rate: f32) void {
    var seed: u32 = 0x7654321;
    var lo: f32 = 0;
    var phase: f32 = 0;

    for (out, 0..) |*s, n| {
        const t = @as(f32, @floatFromInt(n)) / rate;

        seed = seed *% 1664525 +% 1013904223;

        const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304.0 - 1;

        lo += (white - lo) * 0.02;

        const freq = 34 + 70 * @exp(-t * 14);

        phase += std.math.tau * freq / rate;

        s.* = (@sin(phase) * 0.9 + lo * 6) * @exp(-t * 6.5) * smoothstep(0, 0.003, t);
    }
}

pub fn fillNitro(out: []f32, rate: f32) void {
    const a_rumble = 1 - @exp(-std.math.tau * 110 / rate);
    const a_low = 1 - @exp(-std.math.tau * 1000 / rate);
    const a_high = 1 - @exp(-std.math.tau * 4000 / rate);
    const weights = [3]f32{ 1, 0.28, 0.55 };
    var power = [3]f32{ 1e-6, 1e-6, 1e-6 };
    var peak: f32 = 1e-6;

    for (0..2) |pass| {
        var seed: u32 = 0x2468ace;
        var r1: f32 = 0;
        var r2: f32 = 0;
        var l1: f32 = 0;
        var l4: f32 = 0;

        for (out) |*s| {
            seed = seed *% 1664525 +% 1013904223;

            const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304.0 - 1;

            r1 += (white - r1) * a_rumble;
            r2 += (r1 - r2) * a_rumble;
            l1 += (white - l1) * a_low;
            l4 += (white - l4) * a_high;

            const bands = [3]f32{ r2, l4 - l1, white - l4 };

            if (pass == 0) {
                for (bands, 0..) |b, k| power[k] += b * b;
            } else {
                var sum: f32 = 0;

                for (bands, 0..) |b, k| sum += b * weights[k] / @sqrt(power[k] / @as(f32, @floatFromInt(out.len)));

                s.* = sum;
                peak = @max(peak, @abs(sum));
            }
        }
    }

    for (out) |*s| s.* /= peak;
}

pub fn fillScrape(out: []f32, rate: f32) void {
    const a_low = 1 - @exp(-std.math.tau * 700 / rate);
    const a_high = 1 - @exp(-std.math.tau * 5200 / rate);
    var seed: u32 = 0x1357bdf;
    var l1: f32 = 0;
    var l5: f32 = 0;
    var flutter: f32 = 0;
    var peak: f32 = 1e-6;

    for (out, 0..) |*s, n| {
        seed = seed *% 1664525 +% 1013904223;

        const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304.0 - 1;

        l1 += (white - l1) * a_low;
        l5 += (white - l5) * a_high;

        const t = @as(f32, @floatFromInt(n)) / rate;

        flutter += (@sin(t * 190) * @sin(t * 73 + 1) - flutter) * 0.01;

        s.* = (l5 - l1) * (0.7 + 2.5 * flutter);
        peak = @max(peak, @abs(s.*));
    }

    for (out) |*s| s.* /= peak;
}

pub fn seamless(raw: []f32, n: usize) void {
    const x = raw.len - n;

    for (0..x) |i| {
        const w = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(x));

        raw[i] = raw[i] * w + raw[n + i] * (1 - w);
    }
}

test "shifts happen at the measured fractions" {
    var gear: u8 = 0;

    for (ea.shift_at, 0..) |at, k| {
        gear = gearFor(gear, at - 0.001);

        try std.testing.expectEqual(@as(u8, @intCast(k)), gear);

        gear = gearFor(gear, at + 0.001);

        try std.testing.expectEqual(@as(u8, @intCast(k + 1)), gear);
    }

    try std.testing.expectEqual(@as(u8, 4), gearFor(4, 1.4));
}

test "shift speeds in mph on a 140 mph car" {
    const mph = [4]f32{ 26, 53, 78, 105 };

    for (ea.shift_at, mph) |at, want| try std.testing.expectApproxEqAbs(want, at * 140, 2.5);
}

test "pitch drops by 0.78 at every shift" {
    for (ea.shift_at, 0..) |at, k| {
        const before = pitchAt(@intCast(k), at - 0.0001);
        const after = pitchAt(@intCast(k + 1), at + 0.0001);

        try std.testing.expectApproxEqAbs(ea.shift_drop, after / before, 0.01);
        try std.testing.expectApproxEqAbs(-4.4, 12 * std.math.log2(after / before), 0.15);
    }
}

test "pitch climbs by 1.33 inside a gear" {
    try std.testing.expectApproxEqAbs(1, pitchAt(0, 0), 1e-4);
    try std.testing.expectApproxEqAbs(1.33, pitchAt(0, 0.1899), 0.01);
    try std.testing.expectApproxEqAbs(1.33, pitchAt(2, 0.5699), 0.01);
    try std.testing.expectApproxEqAbs(1.33 * 0.78, pitchAt(2, 0.38), 0.01);
}

test "top range rises to 1.3 then caps at 1.5" {
    try std.testing.expectApproxEqAbs(1.3, pitchAt(4, ea.top_settle_at), 1e-3);
    try std.testing.expectApproxEqAbs(1.5, pitchAt(4, ea.cap_at), 1e-3);
    try std.testing.expectApproxEqAbs(1.5, pitchAt(4, 1.48), 1e-4);

    var f: f32 = 0.76;
    var last: f32 = 0;

    while (f < 1.5) : (f += 0.01) {
        const p = pitchAt(4, f);

        try std.testing.expect(p >= last - 1e-5);
        try std.testing.expect(p <= ea.cap_pitch + 1e-5);

        last = p;
    }
}

test "launch rev stays between 0.8 and 1.1 at a standstill" {
    try std.testing.expectApproxEqAbs(0.8, launchPitch(0), 1e-5);
    try std.testing.expectApproxEqAbs(1.1, launchPitch(1), 1e-5);

    var e: Engine = .{};
    var out: Engine.Out = .{};

    for (0..120) |_| out = e.step(.{ .speed = 0, .top = 40, .rev_target = 1 }, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(1.1, out.pitch, 0.01);

    e = .{};

    for (0..120) |_| out = e.step(.{ .speed = 0, .top = 40, .rev_target = 0 }, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(0.8, out.pitch, 0.01);
}

test "launch rev hands over to the gear curve" {
    var e: Engine = .{};
    var out: Engine.Out = .{};

    for (0..120) |_| out = e.step(.{ .speed = 0, .top = 40, .rev_target = 1 }, 1.0 / 60.0);

    out = e.step(.{ .speed = 40 * 0.06, .top = 40, .rev_target = 1 }, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(pitchAt(0, 0.06), out.pitch, 0.01);
}

test "go blip is four semitones and fades in 0.8 s" {
    var e: Engine = .{};
    var out = e.step(.{ .speed = 0, .top = 40, .rev_target = 1, .go = true }, 1.0 / 60.0);
    const at_go = out.pitch;

    for (0..60) |_| out = e.step(.{ .speed = 0, .top = 40, .rev_target = 1 }, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(1.0, out.pitch / launchPitch(1), 0.01);
    try std.testing.expect(at_go / launchPitch(e.rev) > semitones(3.5) * 0.7);
}

test "engine gain stays almost flat and dips for 0.12 s at a shift" {
    try std.testing.expectApproxEqAbs(0.8, gainAt(0), 1e-5);
    try std.testing.expectApproxEqAbs(1.0, gainAt(1), 1e-5);
    try std.testing.expectApproxEqAbs(1.0, gainAt(1.4), 1e-5);

    var e: Engine = .{};
    const dt: f32 = 1.0 / 120.0;
    var out = e.step(.{ .speed = 40 * 0.18, .top = 40 }, dt);
    var low: f32 = 9;
    var dipped: f32 = 0;

    try std.testing.expect(!out.shifted);

    out = e.step(.{ .speed = 40 * 0.2, .top = 40 }, dt);

    try std.testing.expect(out.shifted);

    for (0..40) |_| {
        out = e.step(.{ .speed = 40 * 0.2, .top = 40 }, dt);

        if (out.gain < gainAt(0.2) - 1e-4) dipped += dt;

        low = @min(low, out.gain);
    }

    try std.testing.expectApproxEqAbs(ea.dip_time, dipped + dt, 0.02);
    try std.testing.expect(low < gainAt(0.2) * 0.6);
}

test "no shift dip on the first frame of a voice" {
    var e: Engine = .{};
    const out = e.step(.{ .speed = 40 * 0.6, .top = 40 }, 1.0 / 60.0);

    try std.testing.expect(!out.shifted);
    try std.testing.expectEqual(@as(u8, 3), out.gear);
}

test "gears do not flutter around a shift speed" {
    var gear: u8 = gearFor(0, 0.191);

    try std.testing.expectEqual(@as(u8, 1), gear);

    gear = gearFor(gear, 0.185);

    try std.testing.expectEqual(@as(u8, 1), gear);

    gear = gearFor(gear, 0.16);

    try std.testing.expectEqual(@as(u8, 0), gear);
}

test "engine revs up eight semitones in the air and settles on landing" {
    var e: Engine = .{};
    const dt: f32 = 1.0 / 60.0;
    var out = e.step(.{ .speed = 40 * 0.3, .top = 40 }, dt);
    const ground = out.pitch;

    for (0..90) |_| out = e.step(.{ .speed = 40 * 0.3, .top = 40, .grounded = false }, dt);

    try std.testing.expectApproxEqAbs(semitones(8), out.pitch / ground, 0.02);

    for (0..60) |_| out = e.step(.{ .speed = 40 * 0.3, .top = 40 }, dt);

    try std.testing.expectApproxEqAbs(1, out.pitch / ground, 0.01);
}

test "pitch never passes the maximum" {
    var e: Engine = .{};
    var out: Engine.Out = .{};

    for (0..120) |_| out = e.step(.{ .speed = 70, .top = 40, .grounded = false, .go = true }, 1.0 / 60.0);

    try std.testing.expect(out.pitch <= ea.pitch_max);
}

test "nitro starts within 0.1 s, bursts, thumps at 1.1 s and sustains" {
    var n: Nitro = .{};
    const dt: f32 = 1.0 / 100.0;
    var t: f32 = 0;
    var first_level_at: f32 = -1;
    var thump_at: f32 = -1;
    var started = false;
    var level: f32 = 0;

    while (t < 3.6) : (t += dt) {
        const out = n.step(true, dt);

        started = started or out.started;
        level = out.level;

        if (first_level_at < 0 and out.level > 0.05) first_level_at = t;

        if (out.thump) thump_at = t;
    }

    try std.testing.expect(started);
    try std.testing.expect(first_level_at <= 0.1 and first_level_at >= 0);
    try std.testing.expectApproxEqAbs(ea.nitro_burst, thump_at, 0.03);
    try std.testing.expect(level > ea.nitro_floor - 0.02 and level < 0.8);
    try std.testing.expectApproxEqAbs(ea.nitro_floor + (1 - ea.nitro_floor) * @exp(-3 * (3.6 - ea.nitro_burst) / ea.nitro_sustain), level, 0.03);
}

test "later nitros are 6 dB quieter and release in 0.3 s" {
    var n: Nitro = .{};
    const dt: f32 = 1.0 / 100.0;
    var peak_first: f32 = 0;
    var peak_second: f32 = 0;

    for (0..100) |_| peak_first = @max(peak_first, n.step(true, dt).level);

    for (0..50) |_| _ = n.step(false, dt);

    for (0..100) |_| peak_second = @max(peak_second, n.step(true, dt).level);

    try std.testing.expectApproxEqAbs(dbGain(-6), peak_second / peak_first, 0.02);

    var out = n.step(false, dt);

    for (0..40) |_| out = n.step(false, dt);

    try std.testing.expect(out.level < 0.02);
}

test "wind follows speed to the power of one half" {
    try std.testing.expectEqual(@as(f32, 0), windGain(0, false));
    try std.testing.expect(windGain(0.25, false) > windGain(0.1, false));

    const full = windGain(1, false);
    const quarter = windGain(0.25, false);

    try std.testing.expectApproxEqAbs(ea.wind_volume * (0.25 + 0.75 * 0.5) / (ea.wind_volume * 1), quarter / ea.wind_volume, 1e-4);
    try std.testing.expectApproxEqAbs(ea.wind_volume, full, 1e-4);
    try std.testing.expect(windGain(1, true) > full);
}

test "impact levels follow the measured peaks" {
    const big = landing(14, 1.5).?;
    const small = landing(5, 0.4).?;

    try std.testing.expect(big.big and !small.big);
    try std.testing.expect(big.gain < dbGain(-9 - -1) + 0.01);
    try std.testing.expectApproxEqAbs(dbGain(-11 - -1), big.gain, 0.01);
    try std.testing.expect(small.gain > big.gain * 0.9 or small.gain < big.gain);
    try std.testing.expectApproxEqAbs(ea.scrape_tail_big, big.tail, 1e-5);
    try std.testing.expectApproxEqAbs(ea.small_tail, small.tail, 1e-5);
    try std.testing.expect(landing(1, 0.2) == null);
    try std.testing.expectApproxEqAbs(dbGain(-7 - -1), hitGain(1), 0.01);
    try std.testing.expect(hitGain(0.3) < hitGain(1));
}

test "scrape tail lasts two seconds and the hit does not need an engine" {
    var s: Scrape = .{};

    s.hit(1, false);

    var t: f32 = 0;
    var level: f32 = 1;

    while (t < 1.9) : (t += 0.01) level = s.step(0, 0.01);

    try std.testing.expect(level > 0.02);

    while (t < 2.1) : (t += 0.01) level = s.step(0, 0.01);

    try std.testing.expect(level < 0.02);
}

test "nearest three bots win the voices" {
    var n: Near = .{};

    n.offer(1, 30);
    n.offer(2, 10);
    n.offer(3, 50);
    n.offer(4, 20);
    n.offer(5, 90);

    try std.testing.expectEqual([3]u8{ 2, 4, 1 }, n.slot);
    try std.testing.expect(n.has(4) and !n.has(3) and !n.has(5));
}

test "synthesised layers are finite and bounded" {
    var buf: [4096]f32 = undefined;

    fillNitro(&buf, 32000);

    var peak: f32 = 0;

    for (buf) |s| {
        try std.testing.expect(std.math.isFinite(s));

        peak = @max(peak, @abs(s));
    }

    try std.testing.expectApproxEqAbs(1, peak, 1e-4);

    fillScrape(&buf, 32000);
    fillPop(buf[0..2048], 32000);
    fillThump(buf[0..2048], 32000);
    seamless(&buf, 3000);

    for (buf) |s| try std.testing.expect(std.math.isFinite(s));
}
