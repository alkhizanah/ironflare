// Distances in this module are in metres. The two contacts are advanced once
// per actor update and read by both the colour and shadow pose jobs.
const std = @import("std");
const math = std.math;
const tau = math.pi * 2.0;

const Direction = struct {
    lateral: f32,
    forward: f32,
    turn: f32,
    spread: f32,
    stagger: f32,

    fn mix(a: Direction, b: Direction, t: f32) Direction {
        var out: Direction = undefined;
        inline for (.{ "lateral", "forward", "turn", "spread", "stagger" }) |field| {
            @field(out, field) = lerp(@field(a, field), @field(b, field), t);
        }
        return out;
    }
};

// Local +X is the character's left. A shuffle opens the stance, keeping each
// leg on its own side. A retreat keeps the toes pointed towards the opponent.
const directions = [_]Direction{
    .{ .lateral = 0, .forward = 1, .turn = 0, .spread = 0.091, .stagger = 0 },
    .{ .lateral = 0.7071, .forward = 0.7071, .turn = 0.39, .spread = 0.146, .stagger = -0.04 },
    .{ .lateral = 1, .forward = 0, .turn = 0.20, .spread = 0.188, .stagger = -0.09 },
    .{ .lateral = 0.7071, .forward = -0.7071, .turn = -0.32, .spread = 0.154, .stagger = 0.047 },
    .{ .lateral = 0, .forward = -1, .turn = 0, .spread = 0.116, .stagger = 0 },
    .{ .lateral = -0.7071, .forward = -0.7071, .turn = 0.32, .spread = 0.154, .stagger = -0.047 },
    .{ .lateral = -1, .forward = 0, .turn = -0.20, .spread = 0.188, .stagger = 0.09 },
    .{ .lateral = -0.7071, .forward = 0.7071, .turn = -0.39, .spread = 0.146, .stagger = 0.04 },
};

fn direction(heading: f32) Direction {
    const sector = @mod(heading * (8.0 / tau), 8.0);
    const i: usize = @intFromFloat(sector);
    return directions[i % 8].mix(directions[(i + 1) % 8], sector - @floor(sector));
}

fn lerp(a: f32, b: f32, k: f32) f32 {
    return a + (b - a) * k;
}

fn nearly(value: f32, goal: f32) f32 {
    return if (@abs(value - goal) < 0.0005) goal else value;
}

fn ease(t: f32) f32 {
    const k = math.clamp(t, 0, 1);
    return k * k * (3 - 2 * k);
}

/// Metres per left-to-left cycle. The directional and sprint weights are 0..1.
pub fn strideLength(speed: f32, lateral: f32, retreat: f32, sprint: f32) f32 {
    return (1.32 + speed * 0.335 + sprint * 0.15) * (1 - 0.12 * lateral - 0.09 * retreat);
}

pub fn walkStride(speed: f32, lateral: f32, retreat: f32) f32 {
    return (1.02 + speed * 0.205) * (1 - 0.12 * lateral - 0.09 * retreat);
}

const walk_reach: f32 = 1.02;
const walk_trail: f32 = 0.035;
const walk_side_reach: f32 = 0.34;
const heel_strike: f32 = 0.30;
const push_off: f32 = 0.72;

fn walkContact(speed: f32, stride: f32, lateral: f32) f32 {
    return @min(lerp(0.60, 0.515, math.clamp(speed / 4.6, 0, 1)), lerp(walk_reach, walk_side_reach, lateral) / stride);
}

fn walkPitch(stance: f32, swing: f32) f32 {
    if (swing > 0) return lerp(push_off, -heel_strike, ease(swing / 0.82));

    return lerp(-heel_strike, 0, ease(stance / 0.2)) + push_off * ease((stance - 0.5) / 0.5);
}

const Roll = struct {
    z: f32,
    y: f32,

    fn at(pitch: f32) Roll {
        const arm: f32 = if (pitch > 0) -0.13 else 0.05;
        const c = @cos(pitch);
        const s = @sin(pitch);

        return .{ .z = arm * (c - 1) + 0.085 * s, .y = 0.085 * (c - 1) - arm * s };
    }
};

pub const Foot = struct {
    x: f32 = 0,
    z: f32 = 0,
    lift: f32 = 0,
    pitch: f32 = 0,
    toe: f32 = 0,
    planted: bool = false,
    world_x: f32 = 0,
    world_z: f32 = 0,
    world_yaw: f32 = 0,
    release_x: f32 = 0,
    release_z: f32 = 0,
    release_toe: f32 = 0,
};

pub const Motion = struct {
    phase: f32 = 0,
    weight: f32 = 0,
    jog: f32 = 0,
    sprint: f32 = 0,
    heading: Direction = directions[0],
    feet: [2]Foot = @splat(.{}),
    sway: f32 = 0,
    bob: f32 = 0,
    twist: f32 = 0,
    lean: f32 = 0,
    bank: f32 = 0,

    pub fn update(m: *Motion, x: f32, z: f32, yaw: f32, angle: f32, distance: f32, speed: f32, running: bool, active: bool, dt: f32) void {
        const response = 1 - @exp(-dt * 14);
        const starting = m.weight < 0.001;
        m.weight = lerp(m.weight, if (active) ease(speed / 1.25) else 0, response);
        if (!active and m.weight < 0.001) {
            m.* = .{};
            return;
        }
        if (active and speed > 0.3) {
            const target = direction(angle);
            m.heading = if (starting) target else m.heading.mix(target, response);
            if (starting and target.lateral < -0.35) m.phase = 0.5;
        }
        const dir = m.heading;
        const lateral = @abs(dir.lateral);
        const retreat = @max(-dir.forward, 0);
        m.jog = nearly(lerp(m.jog, if (running) ease((speed - 1.65) / 2.1) else 0, response), if (running) 1 else 0);
        m.sprint = lerp(m.sprint, if (running) ease((speed - 6) / 1.8) else 0, response);
        m.lean = lerp(m.lean, dir.forward * (0.035 + 0.125 * m.jog + 0.11 * m.sprint), response);
        m.bank = lerp(m.bank, -dir.lateral * (0.05 + 0.085 * m.jog), response);

        // A cycle includes a left and right step. Cadence follows distance
        // travelled, with a shorter step for lateral pushes and backpedalling.
        const walk = 1 - m.jog;
        const stroll = walkStride(speed, lateral, retreat);
        const stride = lerp(stroll, strideLength(speed, lateral, retreat, m.sprint), m.jog);
        if (active) m.phase = @mod(m.phase + @min(distance / stride, 0.22), 1);
        const contact = lerp(walkContact(speed, stroll, lateral), (0.186 - m.sprint * 0.037) * (1 - lateral * 0.40), m.jog);
        const beat = (m.phase - contact * 0.5) * tau;
        m.sway = @cos(beat) * (0.027 - 0.012 * m.jog + lateral * 0.017);
        m.bob = @cos(2 * beat) * (0.013 * walk - (0.022 + 0.007 * m.sprint) * m.jog);
        m.twist = @sin(beat) * (0.067 + 0.050 * m.jog + 0.034 * m.sprint) * (1 - 0.48 * lateral);

        const sn = @sin(yaw);
        const cs = @cos(yaw);
        for (&m.feet, 0..) |*foot, i| {
            const side: f32 = if (i == 0) 1 else -1;
            const phase = if (i == 0) m.phase else @mod(m.phase + 0.5, 1);
            const swing = math.clamp((phase - contact) / (1 - contact), 0, 1);
            // Meet the planted track at ground speed on both ends of the swing.
            const u = swing * (1 - swing);
            const toe_off = u * (1 - 2 * swing) / (1 + 13 * u);
            const travel = stride * (if (phase < contact) contact * 0.5 - phase else contact * (ease(swing) - 0.5) - (1 - contact) * toe_off);
            const clearance = 16 * u * u;
            // On a run the heel folds behind the body early, then the shin
            // opens towards the next contact. Preserve the shuffle's narrow arc.
            const recovery = m.jog * (1 - lateral) * (1 - retreat);
            const stance = math.clamp(phase / contact, 0, 1);
            const rolled = walkPitch(stance, swing) * walk * dir.forward * (1 - 0.4 * retreat);
            const roll = Roll.at(rolled);
            const reach = travel - recovery * (0.125 + 0.073 * m.sprint) * clearance * (1.55 - 2.8 * swing);
            const high = 0.040 + 0.152 * m.jog + 0.069 * m.sprint;
            foot.lift = clearance * high * (1.64 - 1.34 * swing) * (1 - lateral * 0.48 * m.jog - retreat * 0.15);
            foot.pitch = clearance * (0.71 * m.jog + 0.21 * m.sprint) * (2.3 - 3.45 * swing) * dir.forward + rolled;
            foot.toe = dir.turn * 0.72 + side * (0.077 + 0.067 * lateral);
            foot.x = side * dir.spread + dir.lateral * travel;
            foot.z = dir.forward * (reach - walk * walk_trail) + side * dir.stagger - 0.023;
            const plant = active and phase < contact;
            if (plant and !foot.planted) {
                foot.world_x = x + cs * foot.x + sn * foot.z;
                foot.world_z = z - sn * foot.x + cs * foot.z;
                foot.world_yaw = yaw + foot.toe;
            }
            if (plant or foot.planted) {
                const dx = foot.world_x - x;
                const dz = foot.world_z - z;
                const toe = math.clamp(@mod(foot.world_yaw - yaw + math.pi, tau) - math.pi, -0.65, 0.65);
                // Carry any change of direction during stance into the swing.
                // Snapping straight to the new track on release pops the ankle.
                foot.release_x = cs * dx - sn * dz - foot.x;
                foot.release_z = sn * dx + cs * dz - foot.z;
                foot.release_toe = toe - foot.toe;
            }
            foot.planted = plant;
            const release = 1 - ease(swing * 1.8);
            foot.x += foot.release_x * release;
            foot.z += foot.release_z * release;
            foot.toe += foot.release_toe * release;

            foot.x = side * math.clamp(side * foot.x, 0.055, 0.40);
            foot.z = math.clamp(foot.z, -0.39 - recovery * 0.104 - walk * 0.20, 0.36 + recovery * 0.05 + walk * 0.14) + roll.z;
            foot.lift += @max(0, roll.y);
        }
    }
};

test "all headings keep separate lanes and pin the support foot through stance" {
    for (0..8) |i| {
        const yaw: f32 = 0.42;
        const angle = @as(f32, @floatFromInt(i)) * tau / 8;
        const speed: f32 = 5.8;
        const dt: f32 = 1.0 / 60.0;
        var m: Motion = .{};
        var locks: usize = 0;
        for (0..180) |tick| {
            const distance = @as(f32, @floatFromInt(tick)) * dt * speed;
            const x = distance * @sin(yaw + angle);
            const z = distance * @cos(yaw + angle);
            const prior = m.feet;
            m.update(x, z, yaw, angle, speed * dt, speed, true, true, dt);
            try std.testing.expect(m.feet[0].x - m.feet[1].x >= 0.109);
            for (m.feet, prior) |foot, old| {
                try std.testing.expect(foot.lift >= 0 and foot.lift <= 0.29);
                if (tick < 40 or !foot.planted or !old.planted) continue;

                // The stance has a lateral safety limit for fast direction changes.
                if (@abs(foot.x) <= 0.0551) continue;
                try std.testing.expectApproxEqAbs(old.world_x, x + @cos(yaw) * foot.x + @sin(yaw) * foot.z, 0.0001);
                try std.testing.expectApproxEqAbs(old.world_z, z - @sin(yaw) * foot.x + @cos(yaw) * foot.z, 0.0001);
                try std.testing.expectEqual(@as(f32, 0), foot.lift);
                locks += 1;
            }
        }
        try std.testing.expect(locks > 8);
    }
}

test "sprint cycles follow ground distance and release at rest" {
    var motion: Motion = .{};
    const dt: f32 = 1.0 / 60.0;
    for (0..120) |i| {
        motion.update(0, @as(f32, @floatFromInt(i)) * dt * 8, 0, 0, 8 * dt, 8, true, true, dt);
    }
    const previous = motion.phase;
    motion.update(0, 16, 0, 0, 8 * dt, 8, true, true, dt);
    try std.testing.expectApproxEqAbs(@mod(previous + 8 * dt / strideLength(8, 0, 0, 1), 1), motion.phase, 0.0001);
    try std.testing.expect(motion.sprint > 0.99);
    for (0..60) |_| motion.update(0, 16, 0, 0, 0, 0, true, false, dt);
    try std.testing.expectEqual(@as(f32, 0), motion.weight);
    for (motion.feet) |foot| try std.testing.expect(!foot.planted);
}

test "changing direction during stance smoothly releases the ankle" {
    const dt: f32 = 1.0 / 60.0;
    const speed: f32 = 5.8;
    const step = speed * dt;
    var motion: Motion = .{};
    var z: f32 = 0;
    // Begin the turn just after touchdown.
    for (0..120) |tick| {
        z += step;
        motion.update(0, z, 0, 0, step, speed, true, true, dt);
        if (tick > 50 and motion.phase < 0.03) break;
    }
    try std.testing.expect(motion.feet[0].planted);
    for (1..12) |tick| {
        const old = motion.feet[0];
        motion.update(@as(f32, @floatFromInt(tick)) * step, z, 0, tau / 4.0, step, speed, true, true, dt);
        const foot = motion.feet[0];
        if (foot.planted) continue;
        try std.testing.expect(@abs(foot.x + step - old.x) < step * 1.1);
        try std.testing.expect(@abs(foot.z - old.z) < step * 1.1);
        try std.testing.expect(@abs(foot.toe - old.toe) < 0.06);
        return;
    }
    return error.NoRelease;
}

test "walking keeps a foot on the ground, lands on the heel and leaves from the toe" {
    const dt: f32 = 1.0 / 60.0;

    for ([_]f32{ 1.4, 2.6, 4.05, 4.6 }, [_]f32{ 0, 0, math.pi, 0 }) |speed, angle| {
        var m: Motion = .{};
        var z: f32 = 0;
        var heel: f32 = 0;
        var toe: f32 = 0;
        var run: Motion = .{};
        var low: f32 = 1;
        var high: f32 = -1;
        var run_low: f32 = 1;
        var run_high: f32 = -1;

        for (0..240) |tick| {
            const was = m.feet;

            z += speed * dt * @cos(angle);
            m.update(0, z, 0, angle, speed * dt, speed, false, true, dt);
            run.update(0, z, 0, 0, 7 * dt, 7, true, true, dt);

            if (tick < 60) continue;

            try std.testing.expect(m.feet[0].planted or m.feet[1].planted);

            low = @min(low, m.bob);
            high = @max(high, m.bob);
            run_low = @min(run_low, run.bob);
            run_high = @max(run_high, run.bob);

            for (m.feet, was) |now, old| {
                try std.testing.expect(@abs(now.pitch - old.pitch) < 0.32);
                try std.testing.expect(@abs(now.lift - old.lift) < 0.05);

                if (now.planted and old.planted) try std.testing.expectApproxEqAbs(now.world_z, z + now.z - Roll.at(now.pitch).z, 0.001);

                if (now.planted and !old.planted) heel = now.pitch;
                if (!now.planted and old.planted) toe = old.pitch;
            }
        }

        try std.testing.expect(heel * @cos(angle) < -0.15 and toe * @cos(angle) > 0.4);
        try std.testing.expect(high - low < (run_high - run_low) * 0.6);
    }
}
