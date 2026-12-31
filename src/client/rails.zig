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
    return pivot(right, shell).sub(vec(sign(right) * offset * @cos(cant), offset * @sin(cant), 0));
}

// Follow the roofline on angled shots. Near broadside only the trailing
// carrier needs the extra vertical separation to fire across the leading one.
pub fn heights(side: f32, pitch: f32, roof: f32) [2]f32 {
    const cross = @abs(side);
    const rise = @max(0, roof + 0.08) * smooth(0.06, 0.62, cross);
    const height = 0.235 + rise + 0.51 * @abs(pitch);
    var lift = [2]f32{ height, height };
    const gap = @max(0, 0.48 - 2 * spread * pitch);
    lift[@intFromBool(side < 0)] += gap * smooth(0.55, 0.82, cross);
    return lift;
}

test "Staggered rails: clear the opposite carrier when firing across the car" {
    for ([_]f32{ -1, 1 }) |side| {
        for ([_]f32{ -0.24, 0, 0.25, 0.7 }) |pitch| {
            const lift = heights(side, pitch, 0.25);
            const trailing = @intFromBool(side < 0);
            const delta = lift[trailing] - lift[1 - trailing] + 2 * spread * pitch;
            try std.testing.expect(delta >= 0.479);
        }
    }
    const still = heights(0, 0, 0.25);
    try std.testing.expectEqual(still[0], still[1]);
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

    pub fn feeding(d: Drum, shell: bool, reload: f32) f32 {
        if (d.empty == 0) return 0;
        if (shell) return 1 - smooth(0, 0.115, d.remaining);
        return smooth(rules.car.reload - 0.20, rules.car.reload, reload);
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
