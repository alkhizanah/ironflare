const std = @import("std");
const rl = @import("raylib");
const settle = @import("settle.zig");

const Quat = rl.Quaternion;

pub const Id = enum(u8) {
    stance,
    light1,
    light2,
    light3,
    light4,
    charge,
    heavy,
    thrust,
    jumpcut,
    dodge_front,
    dodge_back,
    dodge_left,
    dodge_right,
    block,
    blocked,
    bash,
    counter,
    hurt,
    recoil,
    stagger,
    broken,
    finisher,
    finished,
    fall,
    win_a,
    win_b,
    win_c,
    open_a,
    open_b,
    open_c,
    run,
    air,
    hurt_side,
    hurt_up,
    dashcut,
    risecut,
    spincut,
    slam,
    aloft,
};

pub const bone_names = [_][]const u8{
    "DEF-hips",       "DEF-spine.001",   "DEF-spine.002",  "DEF-spine.003",   "DEF-neck",      "DEF-head",
    "DEF-shoulder.L", "DEF-upper_arm.L", "DEF-forearm.L",  "DEF-hand.L",      "DEF-thigh.L",   "DEF-shin.L",
    "DEF-foot.L",     "DEF-toe.L",       "DEF-shoulder.R", "DEF-upper_arm.R", "DEF-forearm.R", "DEF-hand.R",
    "DEF-thigh.R",    "DEF-shin.R",      "DEF-foot.R",     "DEF-toe.R",
};

pub const count = bone_names.len;

pub const Pose = struct {
    turns: [count]Quat,
    hip: rl.Vector3,
    planted: [2]bool,
    second: f32,
};

const raw = @embedFile("swordclips.bin");
const stride = 6 + count * 6 + 2;
const head = 8;

const Entry = struct { frames: usize, at: usize };

fn entry(id: Id, kit: u8) Entry {
    const total = std.mem.readInt(u16, raw[4..6], .little);
    var found: Entry = .{ .frames = 0, .at = 0 };

    for (0..total) |i| {
        const e = raw[head + i * 8 ..][0..8];

        if (e[0] != @backingInt(id)) continue;
        if (found.frames > 0 and e[1] != kit) continue;

        found = .{ .frames = std.mem.readInt(u16, e[2..4], .little), .at = std.mem.readInt(u32, e[4..8], .little) };
    }

    return found;
}

var table: [2][std.enums.values(Id).len]Entry = undefined;
var ready = false;

fn find(id: Id, kit: u8) Entry {
    if (!ready) {
        for (&table, 0..) |*row, k| {
            for (row, 0..) |*e, i| e.* = entry(@fromBackingInt(@as(u8, @intCast(i))), @intCast(k));
        }

        ready = true;
    }

    return table[kit][@backingInt(id)];
}

pub fn length(id: Id, kit: u8) f32 {
    return @as(f32, @floatFromInt(find(id, kit).frames -| 1)) / 60;
}

fn number(at: usize) f32 {
    return @as(f32, @floatFromInt(std.mem.readInt(i16, raw[at..][0..2], .little))) / 8000;
}

fn turnAt(at: usize) Quat {
    const v = std.mem.readInt(u48, raw[at..][0..6], .little);
    const big: usize = @intCast((v >> 45) & 3);
    var q: [4]f32 = undefined;
    var rest: f32 = 1;
    var k: u6 = 0;

    for (&q, 0..) |*x, i| {
        if (i == big) continue;

        const part: f32 = @floatFromInt((v >> (15 * k)) & 32767);

        x.* = (part / 32767 - 0.5) * std.math.sqrt2;
        rest -= x.* * x.*;
        k += 1;
    }

    q[big] = @sqrt(@max(rest, 0));

    return .{ .x = q[0], .y = q[1], .z = q[2], .w = q[3] };
}

pub fn sample(id: Id, kit: u8, time: f32, loop: bool, out: *Pose) void {
    const e = find(id, kit);
    const last: f32 = @floatFromInt(e.frames - 1);
    const f = if (loop) @mod(time * 60, last) else std.math.clamp(time * 60, 0, last);
    const a: usize = @min(@as(usize, @trunc(f)), e.frames - 1);
    const b = @min(a + 1, e.frames - 1);
    const k = f - @as(f32, @floatFromInt(a));
    const from = e.at + a * stride;
    const to = e.at + b * stride;

    out.hip = .{
        .x = number(from) + (number(to) - number(from)) * k,
        .y = number(from + 2) + (number(to + 2) - number(from + 2)) * k,
        .z = number(from + 4) + (number(to + 4) - number(from + 4)) * k,
    };

    for (&out.turns, 0..) |*q, i| q.* = between(turnAt(from + 6 + i * 6), turnAt(to + 6 + i * 6), k);

    const flags = raw[from + stride - 2];

    out.planted = .{ flags & 1 != 0, flags & 2 != 0 };
    out.second = @as(f32, @floatFromInt(raw[from + stride - 1])) / 255;
}

pub fn between(a: Quat, b: Quat, k: f32) Quat {
    const s: f32 = if (a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0) -1 else 1;
    const q: Quat = .{ .x = a.x + (b.x * s - a.x) * k, .y = a.y + (b.y * s - a.y) * k, .z = a.z + (b.z * s - a.z) * k, .w = a.w + (b.w * s - a.w) * k };
    const n = 1 / @sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);

    return .{ .x = q.x * n, .y = q.y * n, .z = q.z * n, .w = q.w * n };
}

pub fn mix(a: *Pose, b: *const Pose, k: f32) void {
    a.hip = .{ .x = a.hip.x + (b.hip.x - a.hip.x) * k, .y = a.hip.y + (b.hip.y - a.hip.y) * k, .z = a.hip.z + (b.hip.z - a.hip.z) * k };
    a.second += (b.second - a.second) * k;
    for (&a.turns, b.turns) |*q, to| q.* = between(q.*, to, k);
    if (k > 0.5) a.planted = b.planted;
}

test "kit retarget is finite and normalized at 30, 60 and 120 Hz" {
    try std.testing.expectEqualStrings("SWC1", raw[0..4]);
    for ([_]u8{ 0, 1 }) |kit| {
        for (std.enums.values(Id)) |id| {
            const e = find(id, kit);
            try std.testing.expect(e.frames > 1 and e.at + stride * e.frames <= raw.len);
            for ([_]usize{ 30, 60, 120 }) |hz| {
                for (0..1 + (e.frames - 1) * hz / 60) |frame| {
                    var p: Pose = undefined;
                    const time = @as(f32, @floatFromInt(frame)) / @as(f32, @floatFromInt(hz));
                    sample(id, kit, time, false, &p);
                    try std.testing.expect(@abs(p.hip.x) < 2 and @abs(p.hip.z) < 2 and @abs(p.hip.y) < 2);
                    for (p.turns) |q| {
                        try std.testing.expectApproxEqAbs(@as(f32, 1), q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w, 0.00001);
                    }
                }
            }
        }
    }
}

test "kit retarget finisher releases foot locks in the flip and compresses on landing" {
    for ([_]u8{ 0, 1 }) |kit| {
        var air: Pose = undefined;
        var land: Pose = undefined;
        sample(.finisher, kit, 0.31, false, &air);
        sample(.finisher, kit, 0.54, false, &land);
        try std.testing.expect(!air.planted[0] and !air.planted[1]);
        try std.testing.expect(air.hip.y > 1.18 and land.hip.y < 0.75);
        try std.testing.expect(air.hip.y - land.hip.y > 0.58);
    }
}

test "kit retarget keeps the held guard loop seamless" {
    for ([_]u8{ 0, 1 }) |kit| {
        var start: Pose = undefined;
        var end: Pose = undefined;
        sample(.block, kit, 1, false, &start);
        sample(.block, kit, length(.block, kit), false, &end);
        try std.testing.expectApproxEqAbs(start.hip.y, end.hip.y, 0.001);
        for (start.turns, end.turns) |a, b| {
            const dot = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w;
            try std.testing.expect(@abs(dot) > 0.99999);
        }
    }
}
