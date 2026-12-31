const std = @import("std");
const math = @import("math.zig");
const rules = @import("swordroom.zig");

const Vec3 = math.Vec3;

pub const Frame = struct { hilt: Vec3, tip: Vec3 };

const raw = @embedFile("swordpath.bin");
const head = 8;
const stride = 14;
const acts = std.enums.values(rules.Act).len;

const Entry = struct { frames: usize = 0, at: usize = 0 };

const table = blk: {
    @setEvalBranchQuota(100000);
    var out: [2][acts]Entry = @splat(@splat(.{}));

    for (0..std.mem.readInt(u16, raw[4..6], .little)) |i| {
        const e = raw[head + i * 8 ..][0..8];

        out[e[0]][e[1]] = .{ .frames = std.mem.readInt(u16, e[2..4], .little), .at = std.mem.readInt(u32, e[4..8], .little) };
    }

    break :blk out;
};

fn number(from: usize) f32 {
    return @as(f32, @floatFromInt(std.mem.readInt(i16, raw[from..][0..2], .little))) / 8000;
}

const Spot = struct { from: usize, to: usize, k: f32 };

fn spot(kit: rules.Kit, act: rules.Act, seconds: f32) Spot {
    const e = table[@backingInt(kit)][@backingInt(act)];
    const f = std.math.clamp(seconds * 60, 0, @as(f32, @floatFromInt(e.frames - 1)));
    const a: usize = @min(@as(usize, @trunc(f)), e.frames - 1);

    return .{ .from = e.at + a * stride, .to = e.at + @min(a + 1, e.frames - 1) * stride, .k = f - @as(f32, @floatFromInt(a)) };
}

fn point(s: Spot, skip: usize) Vec3 {
    var v: [3]f32 = undefined;

    for (&v, 0..) |*x, i| {
        const a = number(s.from + skip + i * 2);

        x.* = a + (number(s.to + skip + i * 2) - a) * s.k;
    }

    return .{ .x = v[0], .y = v[1], .z = v[2] };
}

pub fn at(kit: rules.Kit, act: rules.Act, seconds: f32) Frame {
    const s = spot(kit, act, seconds);

    return .{ .hilt = point(s, 0), .tip = point(s, 6) };
}

// Apply weapon length after interpolating the baked hand and direction.
// The hand, angular motion and timing are identical for the entire kit.
pub fn forWeapon(steel: u8, act: rules.Act, seconds: f32) Frame {
    const kit = rules.Arsenal.kits[steel];
    const frame = at(kit, act, seconds);
    const reach = rules.Arsenal.reach(steel);
    if (reach == kit.blade()) return frame;
    const dir = frame.tip.sub(frame.hilt).normalize();
    return .{ .hilt = frame.hilt, .tip = frame.hilt.add(dir.scale(reach)) };
}

pub fn drive(kit: rules.Kit, act: rules.Act, seconds: f32) f32 {
    const s = spot(kit, act, seconds);
    const a = number(s.from + 12);

    return a + (number(s.to + 12) - a) * s.k;
}

test "swordpath: blades keep their length and never jump" {
    for (std.enums.values(rules.Kit)) |kit| for (std.enums.values(rules.Act)) |act| {
        var was = at(kit, act, 0);
        var t: f32 = 0;

        while (t < @min(2, rules.spec(kit, act).end)) : (t += 1.0 / 60.0) {
            const now = at(kit, act, t);

            try std.testing.expectApproxEqAbs(kit.blade(), now.hilt.distance(now.tip), 0.02);
            try std.testing.expect(was.hilt.distance(now.hilt) < 0.8);
            try std.testing.expect(was.tip.distance(now.tip) < 1.85);

            was = now;
        }
    };
}
