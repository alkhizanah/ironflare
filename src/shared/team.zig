const std = @import("std");
const math = @import("math.zig");

const Vec3 = math.Vec3;

pub const Mode = enum(u8) {
    ffa,
    tdm3,
    tdm5,
    _,

    pub fn active(m: Mode) bool {
        return m == .tdm3 or m == .tdm5;
    }

    pub fn size(m: Mode) u8 {
        return switch (m) {
            .tdm3 => 3,
            .tdm5 => 5,
            else => 0,
        };
    }

    pub fn capacity(m: Mode) u8 {
        return m.size() * 2;
    }

    pub fn winScore(m: Mode) u8 {
        return switch (m) {
            .tdm3 => 20,
            .tdm5 => 30,
            else => 0,
        };
    }

    pub fn label(m: Mode) [:0]const u8 {
        return switch (m) {
            .tdm3 => "3v3",
            .tdm5 => "5v5",
            else => "FFA",
        };
    }
};

pub const tdm_bit: u8 = 0x40;
pub const big_bit: u8 = 0x20;
pub const flag_mask: u8 = tdm_bit | big_bit;

pub fn bits(m: Mode) u8 {
    return switch (m) {
        .tdm3 => tdm_bit,
        .tdm5 => tdm_bit | big_bit,
        else => 0,
    };
}

pub fn fromBits(b: u8) Mode {
    if (b & tdm_bit == 0) return .ffa;

    return if (b & big_bit != 0) .tdm5 else .tdm3;
}

pub fn of(slot: u8) u8 {
    return slot & 1;
}

pub fn hostile(m: Mode, a: u8, b: u8) bool {
    if (a == b) return false;

    return !m.active() or of(a) != of(b);
}

pub fn allied(m: Mode, a: u8, b: u8) bool {
    return m.active() and a != b and of(a) == of(b);
}

pub const max_spawns = 128;

pub const Sides = struct {
    idx: [2][max_spawns]u16 = undefined,
    n: [2]usize = .{ 0, 0 },

    pub fn build(spawns: []const Vec3) Sides {
        var s: Sides = .{};
        const count = @min(spawns.len, max_spawns);

        if (count == 0) return s;

        var from: usize = 0;
        var to: usize = 0;
        var far: f32 = -1;

        for (spawns[0..count], 0..) |a, i| {
            for (spawns[i + 1 .. count], i + 1..) |b, j| {
                const d = (a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z);

                if (d > far) {
                    far = d;
                    from = i;
                    to = j;
                }
            }
        }

        const axis: Vec3 = .{ .x = spawns[to].x - spawns[from].x, .z = spawns[to].z - spawns[from].z };
        var order: [max_spawns]u16 = undefined;
        var along: [max_spawns]f32 = undefined;

        for (spawns[0..count], 0..) |p, i| {
            order[i] = @intCast(i);
            along[i] = (p.x - spawns[from].x) * axis.x + (p.z - spawns[from].z) * axis.z;
        }

        std.mem.sort(u16, order[0..count], @as(*const [max_spawns]f32, &along), struct {
            fn before(keys: *const [max_spawns]f32, a: u16, b: u16) bool {
                return keys[a] < keys[b];
            }
        }.before);

        if (count == 1) {
            s.idx[0][0] = 0;
            s.idx[1][0] = 0;
            s.n = .{ 1, 1 };

            return s;
        }

        const half = count / 2;

        for (order[0..half]) |i| {
            s.idx[0][s.n[0]] = i;
            s.n[0] += 1;
        }

        for (order[half..count]) |i| {
            s.idx[1][s.n[1]] = i;
            s.n[1] += 1;
        }

        return s;
    }

    pub fn list(s: *const Sides, team: u8) []const u16 {
        return s.idx[team & 1][0..s.n[team & 1]];
    }
};

pub const Score = struct {
    blue: u16 = 0,
    red: u16 = 0,
};

test "slots alternate teams and enemies are the other parity" {
    try std.testing.expect(hostile(.tdm5, 0, 1));
    try std.testing.expect(!hostile(.tdm5, 0, 2));
    try std.testing.expect(!hostile(.tdm5, 3, 3));
    try std.testing.expect(hostile(.ffa, 0, 2));
    try std.testing.expect(allied(.tdm3, 1, 3));
    try std.testing.expectEqual(Mode.tdm5, fromBits(bits(.tdm5)));
    try std.testing.expectEqual(Mode.tdm3, fromBits(bits(.tdm3) | 0x0F));
    try std.testing.expectEqual(Mode.ffa, fromBits(0x8F));
}

test "spawn sides split a map into two opposite halves" {
    const spawns = [_]Vec3{
        .{ .x = -50, .z = 0 }, .{ .x = -40, .z = 10 }, .{ .x = -45, .z = -8 }, .{ .x = -30, .z = 3 },
        .{ .x = 30, .z = 0 },  .{ .x = 40, .z = 10 },  .{ .x = 45, .z = -8 },  .{ .x = 50, .z = 3 },
    };
    const sides = Sides.build(&spawns);

    try std.testing.expectEqual(@as(usize, 4), sides.list(0).len);
    try std.testing.expectEqual(@as(usize, 4), sides.list(1).len);

    for (sides.list(0)) |i| try std.testing.expect(spawns[i].x < 0);
    for (sides.list(1)) |i| try std.testing.expect(spawns[i].x > 0);
}
