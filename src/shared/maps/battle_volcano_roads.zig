const std = @import("std");
const net = @import("battle_roads.zig");
const Vec3 = @import("api.zig").Vec3;
const smooth = @import("api.zig").terrain.smooth;

const town = [2]f32{ -470, 424 };
const quay = [2]f32{ -470, 628 };
const drying = [2]f32{ -600, 120 };
const grove = [2]f32{ -770, -190 };
const plant = [2]f32{ -560, -508 };
const west_field = [2]f32{ -200, -784 };
const east_field = [2]f32{ 300, -784 };
const harbour = [2]f32{ 660, -330 };
const springs = [2]f32{ 452, 384 };
const west_bridge = [2]f32{ 84, 440 };
const east_bridge = [2]f32{ 168, 440 };
const village = [2]f32{ -110, 452 };
const dome = [2]f32{ -138, -282 };
const mine = [2]f32{ 330, -48 };

const zigzag = blk: {
    @setEvalBranchQuota(20000);

    const legs_wanted = 7;
    var out: [2 + legs_wanted * 4 + 1][2]f32 = undefined;

    out[0] = drying;
    out[1] = .{ -640, -20 };

    for (0..legs_wanted) |i| {
        const k: f32 = @floatFromInt(i);
        const r = 540 - k * 57;
        const wide = ([7]f32{ 0.38, 0.30, 0.42, 0.40, 0.52, 0.50, 0.62 })[i];
        const lean = ([7]f32{ 0.24, 0.16, 0.22, 0.10, 0.20, 0.08, 0.14 })[i];

        for (0..4) |j| {
            const t = @as(f32, @floatFromInt(j)) / 3 * 2 - 1;
            const turn = std.math.pi + lean + (if (i % 2 == 0) t else -t) * wide;

            out[2 + i * 4 + j] = .{ -20 + @cos(turn) * (r - t * 6), -230 + @sin(turn) * (r - t * 6) };
        }
    }

    out[out.len - 1] = dome;

    break :blk out;
};

fn warehouses(points: []Vec3) void {
    for (points) |*p| {
        p.x -= 4.5 * smooth(-421, -380, p.z) * (1 - smooth(-375, -330, p.z));
        p.x -= 5.5 * smooth(-330, -304, p.z) * (1 - smooth(-303, -267, p.z));
    }
}

fn powerStation(points: []Vec3) void {
    for (points) |*p| {
        p.x -= 0.65 * smooth(-559, -546, p.z) * (1 - smooth(-546, -530, p.z));
        p.x += 3.75 * smooth(-611, -583, p.z) * (1 - smooth(-583, -551, p.z));
        p.x -= 2.8 * smooth(-631, -613, p.z) * (1 - smooth(-613, -587, p.z));
    }
}

fn terrace(points: []Vec3) void {
    const lane = [_][2]f32{
        .{ -591, 116 },    .{ -582, 112 }, .{ -577, 105 },  .{ -577, 96 }, .{ -580, 87 },
        .{ -584.5, 76.5 }, .{ -591, 69 },  .{ -601, 65.5 }, .{ -611, 64 }, .{ -620, 61.5 },
    };
    for (points[1..][0..lane.len], lane) |*p, q| {
        p.x = q[0];
        p.z = q[1];
    }
}

fn lodge(points: []Vec3) void {
    const lane = [_][2]f32{
        .{ 411, 187 }, .{ 407, 182 }, .{ 404, 176 }, .{ 403, 169 }, .{ 403, 162 },
        .{ 401, 156 }, .{ 396, 151 }, .{ 389, 149 }, .{ 383, 148 },
    };
    const first = for (points, 0..) |p, i| {
        if (p.z < 190 and p.x < 415) break i;
    } else return;

    for (points[first..][0..lane.len], lane) |*p, q| {
        p.x = q[0];
        p.z = q[1];
    }
}

fn observatory(points: []Vec3) void {
    const lane = [_]f32{ -146, -146.5, -147.5, -148.7, -149.4, -149.7, -149.7, -149.5 };
    for (points[points.len - lane.len ..], lane) |*p, x| p.x = x;
}

pub const lines = [_]net.Line{
    .{ .grade = 0.17, .name = "Tea road", .paved = true, .via = &.{ town, .{ -520, 350 }, .{ -610, 300 }, .{ -690, 220 }, .{ -660, 150 }, drying } },
    .{ .grade = 0.17, .name = "Grove road", .paved = true, .via = &.{ drying, .{ -690, 60 }, .{ -740, -40 }, .{ -742, -120 }, grove } },
    .{ .grade = 0.17, .name = "Plant road", .paved = true, .via = &.{ grove, .{ -740, -300 }, .{ -690, -410 }, .{ -630, -480 }, plant } },
    .{ .grade = 0.17, .name = "North road", .paved = true, .approach = powerStation, .via = &.{ plant, .{ -500, -610 }, .{ -440, -720 }, .{ -330, -790 }, west_field } },
    .{ .grade = 0.17, .name = "Field road", .paved = true, .via = &.{ west_field, .{ -60, -784 }, .{ 140, -784 }, east_field } },
    .{ .grade = 0.17, .name = "East road", .paved = true, .approach = warehouses, .via = &.{ east_field, .{ 430, -770 }, .{ 550, -680 }, .{ 590, -560 }, .{ 640, -450 }, harbour } },
    .{ .grade = 0.17, .name = "Cape road", .paved = true, .approach = warehouses, .via = &.{ harbour, .{ 650, -210 }, .{ 730, -130 }, .{ 790, -20 }, .{ 776, 120 }, .{ 730, 240 }, .{ 650, 316 }, .{ 550, 356 }, springs } },
    .{ .grade = 0.17, .name = "South road", .paved = true, .via = &.{ springs, .{ 390, 404 }, .{ 310, 436 }, .{ 230, 444 }, east_bridge } },
    .{ .grade = 0.17, .name = "Bridge road", .paved = true, .via = &.{ west_bridge, .{ 20, 444 }, .{ -50, 446 }, village } },
    .{ .grade = 0.17, .name = "Village road", .paved = true, .via = &.{ village, .{ -190, 470 }, .{ -280, 440 }, .{ -370, 410 }, town } },
    .{ .grade = 0.2, .name = "Lower rim road", .approach = terrace, .via = zigzag[0..19] },
    .{ .grade = 0.21, .name = "Upper rim road", .approach = observatory, .via = zigzag[18..] },
    .{ .grade = 0.17, .name = "Quay lane", .via = &.{ town, .{ -400, 440 }, .{ -376, 500 }, .{ -388, 580 }, .{ -420, 630 }, quay } },
    .{ .grade = 0.19, .name = "Mine track", .approach = lodge, .via = &.{ springs, .{ 470, 340 }, .{ 512, 286 }, .{ 490, 232 }, .{ 444, 206 }, .{ 392, 170 }, .{ 356, 92 }, .{ 284, 46 }, .{ 322, -14 }, .{ 390, -30 }, mine } },
    .{ .grade = 0.17, .name = "Lava track", .via = &.{ .{ 230, 444 }, .{ 250, 530 }, .{ 300, 620 }, .{ 300, 720 } } },
};

pub const half_width = net.half_width;

const laid = net.Net(&lines);

pub const roads = &laid.roads;
pub const prepare = laid.prepare;
pub const distance = laid.distance;
pub const near = laid.near;
pub const pavedAt = laid.pavedAt;
pub const bed = laid.bed;
