const std = @import("std");

const half_deg_to_rad: f32 = std.math.pi / 360.0;

// Scale by the perspective projection at screen center. Dividing by zoom
// alone assumes focal length is proportional to 1 / fovy.
pub fn projectedGain(sensitivity: f32, unzoomed_fov: f32, zoom: f32) f32 {
    if (zoom == 1) return sensitivity;

    const half_fov = unzoomed_fov * half_deg_to_rad;

    return sensitivity * (@tan(half_fov / zoom) / @tan(half_fov));
}

pub fn apply(yaw: *f32, pitch: *f32, dx: f32, dy: f32, gain: f32) void {
    yaw.* -= dx * gain;
    pitch.* = std.math.clamp(pitch.* - dy * gain, -1.5, 1.5);
}

test "mouse displacement groups, reverses and stops at fixed zoom" {
    const gain = projectedGain(0.00158, 80, 4);
    var yaw: f32 = 0.4;
    var pitch: f32 = -0.2;
    var combined_yaw = yaw;
    var combined_pitch = pitch;

    apply(&combined_yaw, &combined_pitch, 80, -20, gain);
    for ([_]f32{ 1, 1, 3, 19, 1, 55 }) |dx| apply(&yaw, &pitch, dx, -dx / 4, gain);

    const expect = std.testing.expectApproxEqAbs;
    try expect(combined_yaw, yaw, 0.000001);
    try expect(combined_pitch, pitch, 0.000001);
    apply(&yaw, &pitch, -80, 20, gain);
    try expect(@as(f32, 0.4), yaw, 0.000001);
    try expect(@as(f32, -0.2), pitch, 0.000001);
    const still_yaw = yaw;
    const still_pitch = pitch;
    apply(&yaw, &pitch, 0, 0, gain);
    try std.testing.expectEqual(still_yaw, yaw);
    try std.testing.expectEqual(still_pitch, pitch);
    apply(&yaw, &pitch, 0, -10000, gain);
    try std.testing.expectEqual(@as(f32, 1.5), pitch);
    apply(&yaw, &pitch, 0, 10000, gain);
    try std.testing.expectEqual(@as(f32, -1.5), pitch);
}

test "projected micro corrections follow the ADS preference at every zoom" {
    const sensitivity: f32 = 0.00158;

    for ([_]f32{ 60, 80, 105 }) |fov| {
        const half_fov = fov * half_deg_to_rad;
        const hip = @tan(sensitivity) / @tan(half_fov);

        for ([_]f32{ 1.5, 2, 4, 8, 12 }) |full_zoom| {
            for (0..101) |step| {
                const ads = @as(f32, @floatFromInt(step)) / 100;
                const zoom = 1 + (full_zoom - 1) * ads;
                const preference = 1 + (0.95 - 1) * ads;
                const gain = projectedGain(sensitivity * preference, fov, zoom);
                const travel = @tan(gain) / @tan(half_fov / zoom);

                try std.testing.expectApproxEqAbs(preference, travel / hip, 0.000002);
            }
        }
    }
}
