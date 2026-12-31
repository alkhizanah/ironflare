// Cosmetic state only. Shared car gun rules own ammo, cooldown and hit detection.
const std = @import("std");
const shared = @import("shared");
const rules = shared.carguns;
const smooth = shared.terrain.smooth;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;

// Dimensions in paired_launcher.py. The socket index advances around local +Z.
pub const spread = 0.711;
pub const tail = 0.47;
pub const nose = 0.505;
pub const cant = 0.21;
const radius = 0.149;
const quarter = std.math.pi / 2.0;

pub fn sign(right: bool) f32 {
    return if (right) 1 else -1;
}

pub fn socket(right: bool, angle: f32) Vec3 {
    return vec(sign(right) * radius * @cos(angle), radius * @sin(angle), 0);
}

pub fn bore(right: bool, shell: bool) Vec3 {
    return socket(right, cant + (if (shell) @as(f32, quarter) else 0)).add(vec(sign(right) * spread, 0, 0));
}

pub const Drum = struct {
    // Each index is in the rotating drum frame. Guided rounds reload oldest first.
    guided: [2]?u2 = @splat(null),
    shell_slot: ?u2 = null,
    shell_time: f32 = 0,
    remaining: f32 = 0,
    start: f32 = 0,
    span: f32 = 0,

    pub fn idle(d: Drum) bool {
        return d.remaining == 0 and d.shell_slot == null and d.guided[0] == null;
    }

    pub fn angle(d: Drum) f32 {
        if (d.remaining == 0) return cant;
        return cant + d.start + d.span * (1 - smooth(0, 0.235, d.remaining));
    }

    pub fn select(d: Drum, shell: bool) u2 {
        var slot: u2 = if (shell) 1 else 0;
        for (0..4) |_| {
            if (d.shell_slot != slot and d.guided[0] != slot and d.guided[1] != slot) return slot;
            slot +%= 1;
        }
        unreachable;
    }

    pub fn offset(d: Drum, right: bool, shell: bool) Vec3 {
        const n: f32 = @floatFromInt(d.select(shell));
        return socket(right, d.angle() + quarter * n);
    }

    // Hold until the tail clears. If another weapon fires during the index,
    // freeze at the current angle and finish both steps without snapping.
    pub fn launch(d: *Drum, shell: bool) void {
        const slot = d.select(shell);
        if (shell) {
            d.shell_slot = slot;
            d.shell_time = rules.shell_gap;
        } else if (d.guided[0] == null) {
            d.guided[0] = slot;
        } else {
            d.guided[1] = slot;
        }
        const target = if (d.remaining > 0) d.start + d.span + quarter else quarter;
        d.start = d.angle() - cant;
        d.span = target - d.start;
        d.remaining = if (shell) 0.345 else 0.375;
    }

    pub fn tick(d: *Drum, dt: f32, refilled: bool) void {
        if (d.idle()) return;
        d.shell_time = rules.shellDelay(d.shell_time, dt);
        if (d.shell_time == 0) d.shell_slot = null;
        if (refilled) d.guided = .{ d.guided[1], null };
        if (d.remaining == 0) return;
        d.remaining = rules.shellDelay(d.remaining, dt);
        if (d.remaining == 0) {
            // A quarter turn returns the housing to an identical orientation.
            // Reindex vacant sockets so they stay put when we wrap to zero.
            const steps: u2 = @truncate(@as(u32, @intFromFloat(@round((d.start + d.span) / quarter))));
            for (&d.guided) |*entry| if (entry.*) |*slot| {
                slot.* +%= steps;
            };
            if (d.shell_slot) |*slot| slot.* +%= steps;
        }
    }

    pub fn loaded(d: Drum, slot: u2, reload: f32) f32 {
        if (d.shell_slot == slot) return 1 - smooth(0, 0.10, d.shell_time);
        if (d.guided[0] == slot) return smooth(rules.car.reload - 0.20, rules.car.reload, reload);
        return if (d.guided[1] == slot) 0 else 1;
    }
};

test "twin drums: only the fired side indexes after ejection and feed follows the empty socket" {
    var d = Drum{};
    try std.testing.expect(d.idle());
    d.launch(false);
    d.tick(0.139, false);
    try std.testing.expectEqual(cant, d.angle());
    d.tick(0.12, false);
    try std.testing.expect(d.angle() > cant);
    d.tick(0.13, false);
    try std.testing.expectEqual(@as(f32, 0), d.loaded(1, 0));
    try std.testing.expectEqual(@as(f32, 1), d.loaded(0, 0));
    d.launch(false);
    d.tick(0.4, false);
    try std.testing.expectEqual(@as(?u2, 2), d.guided[0]);
    try std.testing.expectEqual(@as(?u2, 1), d.guided[1]);
    d.tick(3, true);
    try std.testing.expectEqual(@as(?u2, 1), d.guided[0]);
    d.tick(5, true);
    try std.testing.expect(d.idle());
}

test "twin drums: overlapping bazooka and salvo never share a socket or restart the angle" {
    var d = Drum{};
    d.launch(true);
    d.tick(0.2, false);
    const at = d.angle();
    d.launch(false);
    try std.testing.expectEqual(at, d.angle());
    try std.testing.expect(d.guided[0] != d.shell_slot);
    d.tick(0.4, false);
    try std.testing.expectEqual(@as(?u2, 2), d.guided[0]);
    try std.testing.expect(d.shell_slot == null);
}
