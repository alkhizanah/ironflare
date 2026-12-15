const std = @import("std");
const shared = @import("shared");
const mouselook = @import("mouselook.zig");
const thirdcam = @import("thirdcam.zig");
const movement = shared.movement;
const Vec3 = shared.math.Vec3;
const Piece = shared.map.Piece;

const Counts = struct {
    peak: f32 = 0,
    reversal: f32 = 0,
    outside: usize = 0,

    fn sample(m: *Counts, signed: f32, width: f32, reversing: bool) void {
        const error_widths = @abs(signed / width);

        m.peak = @max(m.peak, error_widths);
        if (reversing) m.reversal = @max(m.reversal, error_widths);
        if (error_widths > 0.5) m.outside += 1;
    }
};

fn tracking(strafe: bool) !void {
    const base: f32 = 0.00158;
    var walker = movement.Player.spawn(.{});
    var old: Counts = .{};
    var updated: Counts = .{};
    var old_yaw: f32 = 0;
    var yaw: f32 = 0;
    var pitch: f32 = 0;

    for (0..144) |tick| {
        const input: f32 = if (tick < 25) 1 else if (tick < 55) -1 else if (tick < 82) 1 else 0;
        movement.step(&walker, .{ .right = if (strafe) input else 0, .aiming = true }, &.{});

        const time = @as(f32, @floatFromInt(@min(tick, 119))) * movement.dt;
        const ads = std.math.clamp(@min((time - 0.22) * 9, (1.82 - time) * 9), 0, 1);
        const zoom = 1 + 7 * ads;
        const sensitivity = base * (1 - 0.05 * ads);
        const gain = mouselook.projectedGain(sensitivity, 80, zoom);
        const lateral = 0.75 * @sin(time * 3) - walker.pos.x;
        const target_depth = 10 - walker.pos.z;
        const target = std.math.atan2(lateral, target_depth);
        const dx = if (tick < 120) @round((yaw - target) / gain) else 0;
        const width = @tan(std.math.atan2(lateral + 0.275, target_depth) - target) -
            @tan(std.math.atan2(lateral - 0.275, target_depth) - target);

        const previous_yaw = yaw;
        old_yaw -= dx * sensitivity / zoom * (1 - 0.21 * ads);
        mouselook.apply(&yaw, &pitch, dx, 0, gain);

        const reversing = tick >= 25 and tick < 31 or tick >= 55 and tick < 61;
        old.sample(@tan(target - old_yaw), width, reversing);
        updated.sample(@tan(target - yaw), width, reversing);
        if (tick >= 120) try std.testing.expectEqual(previous_yaw, yaw);
    }

    std.debug.print("[combat tracking] strafe={} peak {d:.3} -> {d:.3} target widths, reversal {d:.3} -> {d:.3}, outside {d} -> {d}\n", .{
        strafe, old.peak, updated.peak, old.reversal, updated.reversal, old.outside, updated.outside,
    });
    try std.testing.expect(updated.peak < old.peak);
    try std.testing.expect(updated.peak < 0.025);
    try std.testing.expectEqual(@as(usize, 0), updated.outside);
    try std.testing.expectEqual(@as(f32, 0), pitch);
}

test "same scripted mouse packets track a moving target across zoom while standing and strafing" {
    try tracking(false);
    try tracking(true);
}

test "the shoulder camera can see a target that nearby cover blocks from the player" {
    const forward: Vec3 = .{ .z = 1 };
    const eye: Vec3 = .{ .y = 1.55 };
    const shoulder: Vec3 = .{ .x = 1, .z = -3 };
    const cover = [_]Piece{.{ .shape = .{ .box = .{
        .min = .{ .x = -0.3, .z = 1.5 },
        .max = .{ .x = 0.75, .y = 2, .z = 2.5 },
    } } }};

    try std.testing.expect(thirdcam.aimFromEye(shoulder, forward, 2) == null);
    try std.testing.expect(movement.raycast(&cover, eye.add(shoulder), forward, 13) == null);

    for ([_]f32{ 6, 13, 65 }) |depth| {
        const direction = thirdcam.aimFromEye(shoulder, forward, depth) orelse return error.TestUnexpectedResult;
        const sight = eye.add(shoulder).add(forward.scale(depth));
        const exact = eye.add(direction.scale(sight.distance(eye)));

        try std.testing.expect(exact.distance(sight) < 0.00001);
        try std.testing.expect(movement.raycast(&cover, eye, direction, sight.distance(eye)) != null);
    }
}

test "diagonal aim movement climbs a curb and a slope, then stops" {
    const pieces = [_]Piece{
        .{ .shape = .{ .box = .{ .min = .{ .x = -2, .z = 0.6 }, .max = .{ .x = 6, .y = 0.24, .z = 1.8 } } } },
        .{ .shape = .{ .ramp = .{ .min = .{ .x = -2, .y = 0.24, .z = 1.8 }, .max = .{ .x = 6, .y = 0.55, .z = 3.8 }, .rise = .pos_z } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = -2, .z = 3.8 }, .max = .{ .x = 6, .y = 0.55, .z = 7.0 } } } },
    };
    var player = movement.Player.spawn(.{});
    var peak: f32 = 0;

    for (0..80) |_| {
        movement.step(&player, .{ .forward = 1, .right = 0.3, .aiming = true }, &pieces);
        peak = @max(peak, player.pos.y);
    }
    for (0..6) |_| movement.step(&player, .{ .aiming = true }, &pieces);

    try std.testing.expectApproxEqAbs(@as(f32, 0.55), peak, 0.001);
    try std.testing.expect(player.grounded);
    try std.testing.expectApproxEqAbs(@as(f32, 0), player.vel.flatLength(), 0.00001);
}
