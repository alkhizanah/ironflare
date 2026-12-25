const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;

const cell: f32 = 32;
const across = 128;
const spokes = 256;
const rings = 44;
const nearest: f32 = 40;
const growth: f32 = 1.095;
const deep: f32 = -1e4;
const margin: f32 = 1.5;

const reach = blk: {
    var out: [rings]f32 = undefined;
    var at: f32 = nearest;

    for (&out) |*r| {
        r.* = at;
        at = @max(at * growth, at + cell * 0.5);
    }

    break :blk out;
};

var floor: [across * across]f32 = @splat(deep);
var rise: [spokes][rings]f32 = undefined;
var stood: ?Vec3 = null;
var from: Vec3 = .{};

pub var hidden: u32 = 0;

pub fn reset() void {
    floor = @splat(deep);
    stood = null;
}

pub fn settle(x: f32, z: f32, low: f32) void {
    const i = slot(x) orelse return;
    const j = slot(z) orelse return;

    floor[j * across + i] = low - margin;
}

fn slot(v: f32) ?usize {
    const k = @floor((v + battle.half) / cell);

    return if (k < 0 or k >= across) null else @intFromFloat(k);
}

fn lowAt(x: f32, z: f32) f32 {
    const i = slot(x) orelse return deep;
    const j = slot(z) orelse return deep;

    return floor[j * across + i];
}

pub fn look(eye: Vec3) void {
    hidden = 0;

    const land = battle.current() orelse return;

    if (!land.look.ridges) return;
    if (stood) |s| if (s.sub(eye).length() < 0.01) return;

    stood = eye;
    from = eye;

    for (&rise, 0..) |*spoke, k| {
        const a = (@as(f32, @floatFromInt(k)) + 0.5) / spokes * std.math.tau;
        const dx = @cos(a);
        const dz = @sin(a);
        var top: f32 = deep;

        for (spoke, reach) |*tan, r| {
            top = @max(top, (lowAt(eye.x + dx * r, eye.z + dz * r) - eye.y) / r);
            tan.* = top;
        }
    }
}

pub fn hides(box: rl.BoundingBox) bool {
    const eye = stood orelse return false;
    const dx = @max(0, box.min.x - eye.x, eye.x - box.max.x);
    const dz = @max(0, box.min.z - eye.z, eye.z - box.max.z);
    const gap = @sqrt(dx * dx + dz * dz);

    if (gap <= reach[1]) return false;

    var ring: usize = 0;

    while (ring + 1 < rings and reach[ring + 1] + cell * 1.5 <= gap) ring += 1;

    const far = @sqrt(square(@max(@abs(box.min.x - eye.x), @abs(box.max.x - eye.x))) + square(@max(@abs(box.min.z - eye.z), @abs(box.max.z - eye.z))));
    const tall = box.max.y - eye.y;
    const tan = tall / if (tall > 0) gap else far;
    const middle = std.math.atan2((box.min.z + box.max.z) * 0.5 - eye.z, (box.min.x + box.max.x) * 0.5 - eye.x);
    var spread: f32 = 0;

    for ([4][2]f32{ .{ box.min.x, box.min.z }, .{ box.max.x, box.min.z }, .{ box.min.x, box.max.z }, .{ box.max.x, box.max.z } }) |c| {
        var turn = @abs(std.math.atan2(c[1] - eye.z, c[0] - eye.x) - middle);

        if (turn > std.math.pi) turn = std.math.tau - turn;

        spread = @max(spread, turn);
    }

    const scale = @as(f32, spokes) / std.math.tau;
    const first: i32 = @intFromFloat(@floor((middle - spread) * scale - 1));
    const last: i32 = @intFromFloat(@floor((middle + spread) * scale + 1));
    var k = first;

    while (k <= last) : (k += 1) {
        if (rise[@intCast(@mod(k, spokes))][ring] <= tan) return false;
    }

    hidden += 1;

    return true;
}

fn square(v: f32) f32 {
    return v * v;
}

test "a wall hides what stands behind it and nothing else" {
    reset();
    defer reset();

    for (0..across) |j| {
        for (0..across) |i| {
            const x = @as(f32, @floatFromInt(i)) * cell - battle.half + 1;
            const z = @as(f32, @floatFromInt(j)) * cell - battle.half + 1;

            settle(x, z, if (@abs(x - 300) < cell) 100 else 0);
        }
    }

    stood = .{ .x = 0, .y = 3, .z = 0 };

    const eye = stood.?;

    for (&rise, 0..) |*spoke, k| {
        const a = (@as(f32, @floatFromInt(k)) + 0.5) / spokes * std.math.tau;
        var top: f32 = deep;

        for (spoke, reach) |*tan, r| {
            top = @max(top, (lowAt(eye.x + @cos(a) * r, eye.z + @sin(a) * r) - eye.y) / r);
            tan.* = top;
        }
    }

    const boxAt = struct {
        fn at(x: f32, top: f32) rl.BoundingBox {
            return .{ .min = .{ .x = x, .y = 0, .z = -20 }, .max = .{ .x = x + 40, .y = top, .z = 20 } };
        }
    }.at;

    try std.testing.expect(hides(boxAt(600, 60)));
    try std.testing.expect(!hides(boxAt(600, 400)));
    try std.testing.expect(!hides(boxAt(200, 60)));
    try std.testing.expect(!hides(boxAt(-600, 60)));
}
