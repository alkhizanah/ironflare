const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const math = shared.math;
const Vec3 = math.Vec3;

pub const lowest: f32 = -0.7;
pub const highest: f32 = 1.22;

const ease: f32 = 0.62;
const rise_from: f32 = 0.95;
const rise_over: f32 = 0.3;
const orbit_top: f32 = -0.03;
const orbit_blend: f32 = 0.15;
const widest: f32 = 18;
const widen_at: f32 = 1.05;
const step_back: f32 = 1.5;

pub fn aimed(pitch: f32) f32 {
    return std.math.clamp(pitch, lowest, highest);
}

pub fn tilt(aim: f32) f32 {
    if (aim <= 0) return aim;

    const past = @max(0, aim - rise_from);

    return ease * (1 - @exp(-aim / ease)) + 0.5 * @min(past, rise_over) * @min(past, rise_over) / rise_over + @max(0, past - rise_over);
}

pub fn orbit(aim: f32) f32 {
    const near = @max(0, orbit_blend - @abs(aim - orbit_top)) / orbit_blend;

    return @min(aim, orbit_top) - near * near * orbit_blend / 4;
}

fn high(aim: f32) f32 {
    const u = math.clamp01(aim / widen_at);

    return u * u * (3 - 2 * u);
}

pub fn widen(aim: f32) f32 {
    return widest * high(aim);
}

pub fn back(aim: f32) f32 {
    return step_back * high(aim);
}

pub fn place(cam: rl.Camera3D, yaw: f32, aim: f32) rl.Vector2 {
    const far = math.lookDir(yaw, aim).scale(1000);

    return rl.GetWorldToScreen(.{ .x = cam.position.x + far.x, .y = cam.position.y + far.y, .z = cam.position.z + far.z }, cam);
}

test "the camera tilts smoothly and never drops under the vehicle" {
    var last = aimed(-2);
    var aim: f32 = lowest;

    while (aim < highest) : (aim += 0.01) {
        const now = tilt(aim);

        try std.testing.expect(now >= last - 1e-5 and now - last < 0.012);
        try std.testing.expect(orbit(aim) <= orbit_top);
        try std.testing.expect(now <= aim + 1e-5);
        last = now;
    }

    try std.testing.expect(tilt(std.math.pi / 3.0) < 0.53);
}
