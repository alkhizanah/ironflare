const std = @import("std");

pub const Kind = enum(u8) { hangar, hall, house, office, tower, tank, stack, crane, slab };

const ahead = [2]f32{ 1, 0 };

pub const Block = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, tall: f32, kind: Kind, tint: u8 = 0, turn: [2]f32 = ahead };

pub const Strip = struct { x: f32, z: f32, hx: f32, hz: f32, y: f32, kind: enum(u8) { runway, taxi, apron, road }, turn: [2]f32 = ahead };

pub const Place = struct {
    x: f32,
    z: f32,
    reach: f32,
    blocks: []const Block,
    strips: []const Strip,

    pub fn top(p: Place, x: f32, z: f32) ?f32 {
        if (@abs(x - p.x) > p.reach or @abs(z - p.z) > p.reach) return null;

        var best: ?f32 = null;

        for (p.blocks) |b| {
            if (@abs(x - b.x) + @abs(z - b.z) > (b.hx + b.hz) * 1.5) continue;
            if (outside(b, x, z) < 0) best = @max(best orelse -1e9, b.y + b.tall);
        }

        return best;
    }
};

fn outside(b: anytype, x: f32, z: f32) f32 {
    const dx = x - b.x;
    const dz = z - b.z;

    return @max(@abs(dx * b.turn[0] + dz * b.turn[1]) - b.hx, @abs(dz * b.turn[0] - dx * b.turn[1]) - b.hz);
}

const List = struct {
    blocks: [760]Block = undefined,
    n: usize = 0,
    seed: u32 = 1,

    fn put(l: *List, b: Block) void {
        l.blocks[l.n] = b;
        l.n += 1;
    }

    fn roll(l: *List, sides: u32) u32 {
        l.seed = l.seed *% 1664525 +% 1013904223;

        return (l.seed >> 16) % sides;
    }

    fn spread(l: *List, from: f32, to: f32) f32 {
        return from + (to - from) * @as(f32, @floatFromInt(l.roll(64))) / 63;
    }
};

fn airfieldBlocks() List {
    var l = List{};
    const y = 14;

    for (0..5) |i| l.put(.{ .x = -352, .z = -250 + @as(f32, @floatFromInt(i)) * 104, .hx = 30, .hz = 38, .y = y, .tall = 17, .kind = .hangar, .tint = @intCast(i % 3) });

    l.put(.{ .x = -326, .z = 292, .hx = 16, .hz = 26, .y = y, .tall = 8, .kind = .office, .tint = 1 });
    l.put(.{ .x = -326, .z = 292, .hx = 5, .hz = 5, .y = y, .tall = 38, .kind = .tower });

    for (0..4) |i| l.put(.{ .x = -450, .z = 330 + @as(f32, @floatFromInt(i)) * 30, .hx = 11, .hz = 11, .y = y, .tall = 11, .kind = .tank });

    for (0..5) |i| l.put(.{ .x = -455, .z = -300 + @as(f32, @floatFromInt(i)) * 62, .hx = 9, .hz = 24, .y = y, .tall = 6, .kind = .house, .tint = @intCast(i % 4) });

    for (0..3) |i| l.put(.{ .x = -345, .z = -390 - @as(f32, @floatFromInt(i)) * 58, .hx = 20, .hz = 22, .y = y, .tall = 9, .kind = .hall, .tint = @intCast(i % 3) });

    return l;
}

pub const quay_edge: f32 = -5790;
const quay_y: f32 = 5;

const streets = [_][]const [2]f32{
    &.{ .{ -5985, 4290 }, .{ -6110, 4300 }, .{ -6240, 4330 }, .{ -6370, 4335 }, .{ -6500, 4300 }, .{ -6600, 4285 }, .{ -6760, 4290 }, .{ -6880, 4330 }, .{ -6990, 4400 }, .{ -7060, 4490 } },
    &.{ .{ -6015, 3690 }, .{ -6022, 3850 }, .{ -6030, 4010 }, .{ -6018, 4160 }, .{ -6012, 4290 }, .{ -6020, 4450 }, .{ -6035, 4610 }, .{ -6025, 4780 }, .{ -6010, 4910 } },
    &.{ .{ -6600, 4285 }, .{ -6585, 4160 }, .{ -6540, 4030 }, .{ -6530, 3890 }, .{ -6570, 3750 }, .{ -6650, 3630 }, .{ -6700, 3520 } },
    &.{ .{ -6600, 4285 }, .{ -6620, 4420 }, .{ -6600, 4560 }, .{ -6545, 4690 }, .{ -6540, 4820 }, .{ -6590, 4960 } },
    &.{ .{ -6540, 4030 }, .{ -6670, 3990 }, .{ -6800, 4030 }, .{ -6880, 4140 }, .{ -6895, 4240 }, .{ -6880, 4330 }, .{ -6860, 4470 }, .{ -6750, 4560 }, .{ -6600, 4560 } },
    &.{ .{ -6800, 4030 }, .{ -6880, 3930 }, .{ -6930, 3800 }, .{ -6910, 3670 }, .{ -6820, 3590 }, .{ -6650, 3630 } },
    &.{ .{ -6860, 4470 }, .{ -6930, 4590 }, .{ -6920, 4730 }, .{ -6840, 4850 }, .{ -6700, 4900 }, .{ -6590, 4960 } },
    &.{ .{ -6240, 4330 }, .{ -6230, 4180 }, .{ -6190, 4040 }, .{ -6130, 3930 }, .{ -6026, 3900 } },
    &.{ .{ -6240, 4330 }, .{ -6260, 4480 }, .{ -6220, 4620 }, .{ -6130, 4700 }, .{ -6031, 4700 } },
    &.{ .{ -6230, 4180 }, .{ -6360, 4120 }, .{ -6540, 4030 } },
    &.{ .{ -6260, 4480 }, .{ -6400, 4530 }, .{ -6600, 4560 } },
    &.{ .{ -6670, 3990 }, .{ -6700, 3880 }, .{ -6770, 3780 }, .{ -6910, 3670 } },
    &.{ .{ -6750, 4560 }, .{ -6760, 4690 }, .{ -6700, 4790 }, .{ -6540, 4820 } },
};

const centre = [2]f32{ -6640, 4270 };
const green = [2]f32{ -6705, 4165 };

fn slopeY(x: f32, z: f32) f32 {
    const dx = @max(@abs(x + 6720) - 360, 0);
    const dz = @max(@abs(z - 4250) - 760, 0);
    const t = @min(@sqrt(dx * dx + dz * dz) / 420, 1);

    return 16 - 11 * t * t * (3 - 2 * t);
}

const legs = blk: {
    var n: usize = 0;

    for (streets) |line| n += line.len - 1;

    break :blk n;
};

const harbour_strips = blk: {
    var s: [legs]Strip = undefined;
    var n: usize = 0;

    for (streets) |line| {
        for (line[0 .. line.len - 1], line[1..]) |a, b| {
            const dx = b[0] - a[0];
            const dz = b[1] - a[1];
            const long = @sqrt(dx * dx + dz * dz);

            s[n] = .{ .x = (a[0] + b[0]) / 2, .z = (a[1] + b[1]) / 2, .hx = 4, .hz = long / 2 + 1.2, .y = slopeY((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), .kind = .road, .turn = .{ dz / long, -dx / long } };
            n += 1;
        }
    }

    break :blk s;
};

const widest: f32 = 60;

fn settleIn(l: *List, first: usize, b: Block) bool {
    const r = @sqrt(b.hx * b.hx + b.hz * b.hz);

    for (&harbour_strips) |*t| {
        const far = t.hz + r + 5;
        const dx = b.x - t.x;

        if (@abs(dx) > far) continue;

        const dz = b.z - t.z;

        if (dx * dx + dz * dz > far * far) continue;
        const same = @abs(b.turn[0] * t.turn[0] + b.turn[1] * t.turn[1]);
        const cross = @abs(b.turn[1] * t.turn[0] - b.turn[0] * t.turn[1]);

        if (@abs(dx * t.turn[0] + dz * t.turn[1]) > 5.5 + b.hx * same + b.hz * cross) continue;
        if (@abs(dz * t.turn[0] - dx * t.turn[1]) < t.hz + b.hx * cross + b.hz * same) return false;
    }

    const near = 0.86 * (r + widest) + 2;

    for (l.blocks[first..l.n]) |*o| {
        const dx = b.x - o.x;

        if (@abs(dx) > near) continue;

        const dz = b.z - o.z;

        if (@abs(dz) > near) continue;

        const gap = 0.86 * (r + @sqrt(o.hx * o.hx + o.hz * o.hz)) + 2;

        if (dx * dx + dz * dz < gap * gap) return false;
    }

    l.put(b);

    return true;
}

fn homes(l: *List, first: usize) void {
    for (harbour_strips) |t| {
        const n: usize = @intFromFloat(@floor(2 * t.hz / 23));

        for (0..n) |i| {
            for ([_]f32{ -1, 1 }) |edge| {
                for (0..2) |deep| {
                    const pick = l.roll(16);

                    if (pick < 2 or (deep == 1 and pick < 7)) continue;

                    const v = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n)) * 2 * t.hz - t.hz + l.spread(-4, 4);
                    const near = @abs(t.x - centre[0]) + @abs(t.z - centre[1]);
                    const works = t.x > -6330;
                    const hx = if (works) l.spread(8, 14) else l.spread(5, 8);
                    const hz = if (works) l.spread(10, 18) else l.spread(6, 11);
                    const u = edge * (7.5 + hx + l.spread(0, 5) + @as(f32, @floatFromInt(deep)) * 25);
                    const x = t.x + u * t.turn[0] - v * t.turn[1];
                    const z = t.z + u * t.turn[1] + v * t.turn[0];
                    const gx = x - green[0];
                    const gz = z - green[1];

                    if (x > -6034 or gx * gx + gz * gz < 62 * 62) continue;

                    const high = near < 230 and pick > 5;
                    const wobble = l.spread(-0.09, 0.09);

                    _ = settleIn(l, first, .{
                        .x = x,
                        .z = z,
                        .hx = hx,
                        .hz = hz,
                        .y = slopeY(x, z) - 0.6,
                        .tall = 0.6 + if (works) l.spread(6, 10) else if (high) l.spread(9, 19) else l.spread(5.5, 9),
                        .kind = if (works and pick > 6) .hall else if (high and pick > 9) .office else .house,
                        .tint = @intCast(l.roll(12)),
                        .turn = .{ t.turn[0] - t.turn[1] * wobble, t.turn[1] + t.turn[0] * wobble },
                    });
                }
            }
        }
    }
}

fn harbourBlocks() List {
    @setEvalBranchQuota(40000000);

    var l = List{ .seed = 77 };

    l.put(.{ .x = quay_edge - 95, .z = 4300, .hx = 95, .hz = 610, .y = -14, .tall = quay_y + 14.6, .kind = .slab });

    for (0..3) |i| {
        const z = 3890 + @as(f32, @floatFromInt(i)) * 410;

        l.put(.{ .x = quay_edge + 150, .z = z, .hx = 150, .hz = 24, .y = -20, .tall = quay_y + 20.6, .kind = .slab });
        l.put(.{ .x = quay_edge + 60 + l.spread(-20, 40), .z = z, .hx = 9, .hz = 20, .y = quay_y + 0.6, .tall = 46, .kind = .crane });
        l.put(.{ .x = quay_edge + 210 + l.spread(-30, 50), .z = z, .hx = 9, .hz = 20, .y = quay_y + 0.6, .tall = 46, .kind = .crane });
    }

    for (0..3) |a| {
        for (0..11) |b| {
            for (0..3) |c| {
                const high = l.roll(5);

                if (high == 0) continue;

                l.put(.{
                    .x = quay_edge - 24 - @as(f32, @floatFromInt(c)) * 9,
                    .z = 3730 + @as(f32, @floatFromInt(a)) * 410 + @as(f32, @floatFromInt(b)) * 15,
                    .hx = 2.4,
                    .hz = 6.1,
                    .y = quay_y + 0.6,
                    .tall = 2.6 * @as(f32, @floatFromInt(high)),
                    .kind = .stack,
                    .tint = @intCast(l.roll(6)),
                });
            }
        }
    }

    var z: f32 = 3720;

    while (z < 4860) {
        const hz = l.spread(26, 66);

        l.put(.{ .x = quay_edge - 135 + l.spread(-9, 9), .z = z + hz, .hx = l.spread(20, 33), .hz = hz, .y = quay_y + 0.6, .tall = l.spread(9, 17), .kind = .hall, .tint = @intCast(l.roll(3)) });
        z += 2 * hz + l.spread(16, 44);
    }

    const first = l.n;

    for (0..3) |i| {
        for (0..2) |k| _ = settleIn(&l, first, .{ .x = -6180 + @as(f32, @floatFromInt(k)) * 56, .z = 4430 + @as(f32, @floatFromInt(i)) * 54 + @as(f32, @floatFromInt(k)) * 14, .hx = 20 - @as(f32, @floatFromInt(k)) * 3, .hz = 20 - @as(f32, @floatFromInt(k)) * 3, .y = quay_y, .tall = 15 - @as(f32, @floatFromInt(k)) * 4, .kind = .tank });
    }

    for ([_][5]f32{ .{ -6110, 4150, 22, 40, 13 }, .{ -6120, 4045, 19, 34, 11 }, .{ -6085, 3820, 22, 44, 12 }, .{ -6095, 4790, 21, 46, 12 }, .{ -6340, 4245, 18, 30, 10 }, .{ -6345, 4425, 17, 34, 10 } }, 0..) |b, i| {
        const lean = l.spread(-0.12, 0.12);

        _ = settleIn(&l, first, .{ .x = b[0], .z = b[1], .hx = b[2], .hz = b[3], .y = slopeY(b[0], b[1]) - 0.8, .tall = b[4], .kind = .hall, .tint = @intCast(i % 3), .turn = .{ 1, lean } });
    }

    for ([_][5]f32{ .{ -6640, 4325, 15, 20, 42 }, .{ -6562, 4322, 14, 17, 31 }, .{ -6560, 4240, 13, 21, 26 }, .{ -6648, 4246, 20, 14, 36 }, .{ -6795, 4255, 15, 19, 22 }, .{ -6660, 4400, 16, 16, 24 }, .{ -6480, 4350, 14, 20, 20 } }, 0..) |b, i| {
        const lean = l.spread(-0.2, 0.2);

        _ = settleIn(&l, first, .{ .x = b[0], .z = b[1], .hx = b[2], .hz = b[3], .y = 15.4, .tall = b[4], .kind = .office, .tint = @intCast(i % 4), .turn = .{ 1, lean } });
    }

    homes(&l, first);

    for (l.blocks[0..l.n]) |*b| {
        const k = 1 / @sqrt(b.turn[0] * b.turn[0] + b.turn[1] * b.turn[1]);

        b.turn = .{ b.turn[0] * k, b.turn[1] * k };
    }

    return l;
}

const airfield_list = airfieldBlocks();
const harbour_list = harbourBlocks();

const airfield_blocks = airfield_list.blocks[0..airfield_list.n].*;
const harbour_blocks = harbour_list.blocks[0..harbour_list.n].*;

const airfield_strips = [_]Strip{
    .{ .x = 0, .z = 0, .hx = 28, .hz = 1300, .y = 14, .kind = .runway },
    .{ .x = -130, .z = 0, .hx = 12, .hz = 1242, .y = 14, .kind = .taxi },
    .{ .x = -73, .z = -1230, .hx = 45, .hz = 12, .y = 14, .kind = .taxi },
    .{ .x = -73, .z = -420, .hx = 45, .hz = 12, .y = 14, .kind = .taxi },
    .{ .x = -73, .z = 420, .hx = 45, .hz = 12, .y = 14, .kind = .taxi },
    .{ .x = -73, .z = 1230, .hx = 45, .hz = 12, .y = 14, .kind = .taxi },
    .{ .x = -232, .z = 0, .hx = 90, .hz = 330, .y = 14, .kind = .apron },
    .{ .x = -405, .z = 0, .hx = 4, .hz = 520, .y = 14, .kind = .road },
};

pub const all = [_]Place{
    .{ .x = -170, .z = 0, .reach = 1400, .blocks = &airfield_blocks, .strips = &airfield_strips },
    .{ .x = -6400, .z = 4300, .reach = 960, .blocks = &harbour_blocks, .strips = &harbour_strips },
};

pub fn clearance(x: f32, z: f32) f32 {
    var best: f32 = 1e9;

    for (all) |p| {
        if (@abs(x - p.x) > p.reach or @abs(z - p.z) > p.reach) continue;

        for (p.blocks) |b| best = @min(best, outside(b, x, z));

        for (p.strips) |b| best = @min(best, outside(b, x, z));
    }

    return best;
}

pub fn top(x: f32, z: f32) ?f32 {
    for (all) |p| {
        if (p.top(x, z)) |h| return h;
    }

    return null;
}

test "streets stay clear of buildings and every building is solid at its middle" {
    for (all) |p| {
        for (p.blocks) |b| {
            const c = @abs(b.turn[0]);
            const s = @abs(b.turn[1]);

            try std.testing.expect(@abs(b.x - p.x) + b.hx * c + b.hz * s < p.reach and @abs(b.z - p.z) + b.hx * s + b.hz * c < p.reach);
            try std.testing.expect(p.top(b.x, b.z).? >= b.y + b.tall);
        }

        for (p.strips) |s| {
            if (s.kind != .road) continue;

            try std.testing.expect(@abs(s.x - p.x) + s.hz < p.reach and @abs(s.z - p.z) + s.hz < p.reach);

            for (0..9) |i| {
                const v = (@as(f32, @floatFromInt(i)) / 4 - 1) * s.hz;

                for ([_]f32{ -4, 0, 4 }) |u| {
                    const x = s.x + u * s.turn[0] - v * s.turn[1];
                    const z = s.z + u * s.turn[1] + v * s.turn[0];

                    try std.testing.expect(p.top(x, z) == null);
                }
            }
        }
    }

    try std.testing.expect(harbour_blocks.len > 300);
}
