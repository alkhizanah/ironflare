// Cosmetic state only. The shared rack remains authoritative for both weapons.
const std = @import("std");
const shared = @import("shared");
const rules = shared.carguns;
const smooth = shared.terrain.smooth;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;

// Local coordinates match the staggered rail meshes in paired_launcher.py.
pub const cant: f32 = -0.275;
pub const offset: f32 = 0.095;
pub const tail: f32 = 0.47;
pub const nose: f32 = 0.505;
pub const spread: f32 = 0.69;

pub fn sign(right: bool) f32 {
    return if (right) 1 else -1;
}

// Offset within one independently traversing fender carrier.
pub fn pivot(right: bool, shell: bool) Vec3 {
    const row = sign(!shell);
    return vec(sign(right) * row * 0.17, -row * 0.085, row * 0.078);
}

pub fn bore(right: bool, shell: bool) Vec3 {
    return socket(right, shell, false);
}

pub fn socket(right: bool, shell: bool, reserve: bool) Vec3 {
    const x = sign(reserve) * offset;
    return pivot(right, shell).add(vec(sign(right) * x * @cos(cant), x * @sin(cant), 0));
}

pub fn bikeHeight(reserve: bool) f32 {
    return if (reserve) 0.235 else 0.025;
}

pub fn feed(wait: f32, reserve: bool) f32 {
    const delay: f32 = if (reserve) 0 else 0.12;
    return 1 - smooth(delay, delay + 0.56, wait);
}

// Both feet are fixed to the deck. Only the trunnion rotates. A low
// elevation stop keeps the 0.47 m tail clear even on the shallowest shoe.
pub fn postHeight(roof: f32) f32 {
    return @max(0.315, roof + 0.085);
}

pub const max_elevation = 0.21;

// An inboard shot can cross the other rack. Give the round clearance
// during its launch animation, leaving the two mounts stationary.
pub fn clearance(inward: f32, pitch: f32, shell: bool, travel: f32) f32 {
    if (inward < 0.66) return 0;
    const rise = @max(0, (if (shell) @as(f32, 0.25) else 0.42) - 2 * spread * pitch);
    return rise * smooth(0.66, 0.88, inward) * smooth(0.12, 0.88, travel);
}

test "Staggered rails: fixed shoes clear the deck and crossing shots clear the other rack" {
    for ([_]f32{ -0.22, 0.18, 0.32 }) |roof| {
        const height = postHeight(roof);
        try std.testing.expect(height - 0.085 - offset * @abs(@sin(cant)) - 0.088 - (tail - 0.078) * @sin(@as(f32, max_elevation)) > 0.02);
        try std.testing.expect(height > roof);
    }
    for ([_]f32{ -0.09, 0, max_elevation }) |pitch| {
        for ([_]bool{ false, true }) |shell| {
            const up = @sin(pitch);
            try std.testing.expectEqual(@as(f32, 0), clearance(-1, up, shell, 1));
            try std.testing.expectEqual(@as(f32, 0), clearance(1, up, shell, 0));
            const y = bore(true, shell).y + 2 * spread * up + clearance(1, up, shell, 1);
            try std.testing.expect(y > 0.32);
        }
    }
    try std.testing.expect(pivot(true, true).distance(pivot(true, false)) > 2 * (offset + 0.088));
}

pub const Drum = struct {
    remaining: f32 = 0,
    empty: u8 = 0,

    fn duration(shell: bool) f32 {
        return if (shell) rules.shell_gap else 0.62;
    }

    // Called only after a projectile has actually been allocated.
    pub fn launch(d: *Drum, shell: bool) void {
        d.remaining = duration(shell);
        d.empty = if (shell) 1 else @min(2, d.empty + 1);
    }

    fn tick(d: *Drum, shell: bool, dt: f32, refilled: bool) void {
        d.remaining = rules.shellDelay(d.remaining, dt);
        if (shell and d.remaining == 0) d.empty = 0;
        if (!shell and refilled) d.empty -|= 1;
    }

    // After the departing tail is clear, advance the reserve into the bore.
    // The cradle is symmetric under a half-turn, so rest is exactly canonical.
    pub fn rotation(d: Drum, shell: bool) f32 {
        if (d.remaining == 0) return 0;
        const total = duration(shell);
        const start: f32 = if (shell) 0.11 else 0.14;
        return std.math.pi * smooth(start, total - 0.075, total - d.remaining);
    }

    pub fn feeding(d: Drum, shell: bool, wait: f32) f32 {
        if (d.empty == 0) return 0;
        if (shell) return 1 - smooth(0, 0.115, d.remaining);
        return feed(wait, true);
    }
};

pub const Wing = struct {
    inner: Drum = .{},
    outer: Drum = .{},

    pub fn drum(w: *Wing, shell: bool) *Drum {
        return if (shell) &w.inner else &w.outer;
    }

    pub fn idle(w: Wing) bool {
        return w.inner.remaining == 0 and w.outer.remaining == 0 and w.outer.empty == 0;
    }

    pub fn tick(w: *Wing, dt: f32, refilled: bool) void {
        if (w.idle()) return;
        w.inner.tick(true, dt, false);
        w.outer.tick(false, dt, refilled);
    }
};

test "Staggered rails: launcher stays still without a launch and only indexes the fired pair" {
    var w = Wing{};
    w.tick(7, false);
    try std.testing.expect(w.idle());
    w.inner.launch(true);
    w.tick(0.09, false);
    try std.testing.expectEqual(@as(f32, 0), w.inner.rotation(true));
    w.tick(0.13, false);
    try std.testing.expect(w.inner.rotation(true) > 1);
    try std.testing.expectEqual(@as(f32, 0), w.outer.rotation(false));
    w.tick(0.18, false);
    try std.testing.expect(w.idle());
}

test "Staggered rails: launcher vacancies survive indexing and refill one pair at a time" {
    var w = Wing{};
    w.outer.launch(false);
    w.tick(rules.gap, false);
    try std.testing.expectEqual(@as(u8, 1), w.outer.empty);
    try std.testing.expectEqual(@as(f32, 0), w.outer.rotation(false));
    w.outer.launch(false);
    w.inner.launch(true);
    w.tick(0.4, false);
    try std.testing.expectEqual(@as(u8, 2), w.outer.empty);
    try std.testing.expect(w.outer.remaining > 0 and w.inner.remaining == 0);
    w.tick(3, true);
    try std.testing.expectEqual(@as(u8, 1), w.outer.empty);
    w.tick(5, true);
    try std.testing.expect(w.idle());
}

test "Staggered rails: two salvos interleaved with primary shots at 30,60,120,144 Hz" {
    for ([_]usize{ 30, 60, 120, 144 }) |fps| {
        const dt = 1.0 / @as(f32, @floatFromInt(fps));
        var wings: [2]Wing = @splat(.{});
        var rack = rules.full(0);
        var shells: usize = 0;
        var volleys: usize = 0;
        for (0..fps * 11) |n| {
            if (n < 4 * fps and rules.shoot(&rack)) {
                wings[@intFromBool(!rack.right_barrel)].inner.launch(true);
                shells += 1;
            }
            if (n < 4 * fps and rules.fire(&rack)) {
                for (&wings) |*w| w.outer.launch(false);
                volleys += 1;
            }
            const before = rack.rounds;
            rules.clock(&rack, rules.car, dt);
            for (&wings) |*w| {
                w.tick(dt, rack.rounds > before);
                try std.testing.expectEqual(@as(u8, 2) - rack.rounds, w.outer.empty);
                if (n >= fps * 5) try std.testing.expectEqual(@as(f32, 0), w.outer.rotation(false));
                if (n >= fps * 10 + 4) try std.testing.expect(w.idle());
            }
        }
        try std.testing.expectEqual(@as(usize, 2), volleys);
        try std.testing.expectEqual(@as(usize, 10), shells);
    }
}
