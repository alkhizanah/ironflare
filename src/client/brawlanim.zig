const std = @import("std");
const shared = @import("shared");
const ride = @import("ride.zig");

const Vec3 = shared.math.Vec3;
const clips = shared.brawlclips;
const clamp01 = shared.math.clamp01;

pub const Id = clips.Id;
pub const Frame = [clips.width]f32;

pub fn frameOf(id: Id, time: f32) Frame {
    const frames = clips.clips[@intFromEnum(id)].frames;
    const at = std.math.clamp(time * clips.rate, 0, @as(f32, @floatFromInt(frames.len - 1)));
    const k: usize = @intFromFloat(at);
    const next = @min(k + 1, frames.len - 1);
    const t = at - @as(f32, @floatFromInt(k));
    var out: Frame = undefined;

    for (&out, frames[k], frames[next]) |*o, a, b| o.* = a + (b - a) * t;

    return out;
}

fn vec(f: Frame, at: usize, side: f32) Vec3 {
    return .{ .x = f[at] * side, .y = f[at + 1], .z = f[at + 2] };
}

pub fn index(side: f32) usize {
    return if (side > 0) 0 else 1;
}

pub fn overlay(f: Frame, side: f32) ride.Overlay {
    const near = index(side);
    var out: ride.Overlay = .{
        .torso = .{ .x = f[clips.at_torso], .y = f[clips.at_torso + 1] * side, .z = -f[clips.at_torso + 2] * side },
        .head = .{ f[clips.at_head] * side, f[clips.at_head + 1] },
        .hips = .{ .x = f[clips.at_hips] * side, .y = f[clips.at_hips + 1] },
        .roll = f[clips.at_roll] * side,
    };

    out.arms[near] = .{
        .weight = clamp01(f[clips.at_hand_w]),
        .target = vec(f, clips.at_hand, side),
        .pole = vec(f, clips.at_pole, side),
        .grip = vec(f, clips.at_aim, side),
    };
    out.arms[1 - near] = .{
        .weight = clamp01(f[clips.at_off_w]),
        .target = vec(f, clips.at_off, side),
        .pole = .{ .x = -side * 0.75, .y = -0.6, .z = -0.35 },
        .grip = .{ .x = -side * 0.3, .y = 0.9, .z = 0.3 },
    };
    out.legs[near] = .{
        .weight = clamp01(f[clips.at_foot_w]),
        .target = vec(f, clips.at_foot, side),
        .pole = vec(f, clips.at_knee, side),
    };

    return out;
}

fn blendReach(a: ride.Reach, b: ride.Reach, k: f32) ride.Reach {
    if (a.weight <= 0.001) return .{ .weight = b.weight * k, .target = b.target, .pole = b.pole, .grip = b.grip, .stretch = b.stretch };

    if (b.weight <= 0.001) return .{ .weight = a.weight * (1 - k), .target = a.target, .pole = a.pole, .grip = a.grip, .stretch = a.stretch };

    return .{
        .weight = a.weight + (b.weight - a.weight) * k,
        .target = a.target.lerp(b.target, k),
        .pole = a.pole.lerp(b.pole, k),
        .grip = a.grip.lerp(b.grip, k),
        .stretch = a.stretch + (b.stretch - a.stretch) * k,
    };
}

pub fn blend(a: ride.Overlay, b: ride.Overlay, k: f32) ride.Overlay {
    var out: ride.Overlay = .{
        .torso = a.torso.lerp(b.torso, k),
        .head = .{ a.head[0] + (b.head[0] - a.head[0]) * k, a.head[1] + (b.head[1] - a.head[1]) * k },
        .hips = a.hips.lerp(b.hips, k),
        .roll = a.roll + (b.roll - a.roll) * k,
        .neck = blendReach(a.neck, b.neck, k),
        .tilt = a.tilt + (b.tilt - a.tilt) * k,
    };

    for (0..2) |i| {
        out.arms[i] = blendReach(a.arms[i], b.arms[i], k);
        out.legs[i] = blendReach(a.legs[i], b.legs[i], k);
    }

    return out;
}

pub fn add(base: ride.Overlay, extra: ride.Overlay) ride.Overlay {
    var out = base;

    out.torso = base.torso.add(extra.torso);
    out.head = .{ base.head[0] + extra.head[0], base.head[1] + extra.head[1] };
    out.hips = base.hips.add(extra.hips);
    out.roll = base.roll + extra.roll;

    for (0..2) |i| {
        if (extra.arms[i].weight > base.arms[i].weight) out.arms[i] = extra.arms[i];
    }

    return out;
}
