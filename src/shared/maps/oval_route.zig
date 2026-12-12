const std = @import("std");

pub const hx: f32 = 60;
pub const hz: f32 = 54;
pub const corner: f32 = 26;

const half_pi: f32 = std.math.pi / 2.0;
const pi: f32 = std.math.pi;

pub fn point(t: f32) [3]f32 {
    const sx = hx - corner;
    const sz = hz - corner;
    const straight_x = 2 * sx;
    const straight_z = 2 * sz;
    const arc = corner * half_pi;
    const total = 2 * straight_x + 2 * straight_z + 4 * arc;
    var d = @mod(t, total);

    if (d < straight_x) return .{ -sx + d, -hz, 0 };

    d -= straight_x;

    if (d < arc) {
        const a = -half_pi + d / corner;

        return .{ sx + @cos(a) * corner, -sz + @sin(a) * corner, d / corner };
    }

    d -= arc;

    if (d < straight_z) return .{ hx, -sz + d, half_pi };

    d -= straight_z;

    if (d < arc) {
        const a = d / corner;

        return .{ sx + @cos(a) * corner, sz + @sin(a) * corner, half_pi + d / corner };
    }

    d -= arc;

    if (d < straight_x) return .{ sx - d, hz, pi };

    d -= straight_x;

    if (d < arc) {
        const a = half_pi + d / corner;

        return .{ -sx + @cos(a) * corner, sz + @sin(a) * corner, pi + d / corner };
    }

    d -= arc;

    if (d < straight_z) return .{ -hx, sz - d, pi + half_pi };

    d -= straight_z;

    const a = pi + d / corner;

    return .{ -sx + @cos(a) * corner, -sz + @sin(a) * corner, pi + half_pi + d / corner };
}

pub fn length() f32 {
    return 4 * (hx - corner) + 4 * (hz - corner) + 4 * corner * half_pi;
}

pub fn tangent(angle: f32) @import("../math.zig").Vec3 {
    return .{ .x = @cos(angle), .z = @sin(angle) };
}
