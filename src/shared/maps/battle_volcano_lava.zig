const std = @import("std");
const api = @import("api.zig");

const tr = api.terrain;
const smooth = tr.smooth;
const lerp = std.math.lerp;

pub const step: f32 = 6;
const most = 260;
const cell: f32 = 32;
const cells = 64;

pub const Node = struct { x: f32, z: f32, y: f32, wide: f32, run: f32, roofed: bool = false };

pub const Arm = struct {
    via: []const [3]f32,
    store: [most]Node = undefined,
    count: usize = 0,

    pub fn nodes(a: *const Arm) []const Node {
        return a.store[0..a.count];
    }
};

pub const pool = struct {
    pub const x: f32 = -20;
    pub const z: f32 = -230;
    pub const y: f32 = 316;
    pub const r: f32 = 54;
};

pub var arms = [_]Arm{
    .{ .via = &.{
        .{ -8, -192, 17 }, .{ 12, -130, 12 }, .{ 32, -66, 10 },  .{ 74, 10, 9 },    .{ 62, 90, 9 },
        .{ 14, 160, 10 },  .{ 30, 232, 11 },  .{ 112, 286, 10 }, .{ 130, 356, 10 }, .{ 126, 440, 9 },
        .{ 172, 510, 11 }, .{ 166, 585, 13 }, .{ 200, 660, 14 }, .{ 236, 730, 17 }, .{ 246, 800, 21 },
        .{ 264, 860, 23 }, .{ 278, 896, 21 }, .{ 288, 930, 13 },
    } },
    .{ .via = &.{
        .{ 166, 585, 8 }, .{ 142, 640, 8 }, .{ 96, 690, 9 }, .{ 88, 752, 11 }, .{ 66, 812, 15 },
        .{ 48, 854, 15 }, .{ 34, 882, 12 }, .{ 26, 906, 7 },
    } },
};

const Tube = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

const tubes = [_]Tube{};

const Leg = struct { a: Node, b: Node };

var legs: [arms.len * most]Leg = undefined;
var legs_n: usize = 0;
var starts: [cells * cells + 1]u32 = @splat(0);
var members: [arms.len * most * 40]u16 = undefined;
const reach: f32 = 46;

fn catmull(a: f32, b: f32, c: f32, d: f32, t: f32) f32 {
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

fn covered(x: f32, z: f32) bool {
    for (tubes) |t| {
        if (x > t.x0 and x < t.x1 and z > t.z0 and z < t.z1) return true;
    }

    return false;
}

fn lay(arm: *Arm, ground: *const fn (x: f32, z: f32) f32, sea: f32, from: ?f32) void {
    const v = arm.via;

    arm.count = 0;

    var last = [2]f32{ 1e9, 1e9 };

    for (0..v.len - 1) |i| {
        const a = v[i -| 1];
        const b = v[i];
        const c = v[i + 1];
        const d = v[@min(i + 2, v.len - 1)];

        for (0..200) |s| {
            const t = @as(f32, @floatFromInt(s)) / 200;
            const x = catmull(a[0], b[0], c[0], d[0], t);
            const z = catmull(a[1], b[1], c[1], d[1], t);
            const gap = @sqrt((x - last[0]) * (x - last[0]) + (z - last[1]) * (z - last[1]));

            if (gap < step or arm.count == most) continue;

            const run = if (arm.count == 0) 0 else arm.store[arm.count - 1].run + gap;

            last = .{ x, z };
            arm.store[arm.count] = .{ .x = x, .z = z, .y = ground(x, z), .wide = lerp(b[2], c[2], t) * (0.72 + 0.6 * tr.fbm(run * 0.021 + v[0][0], 7)), .run = run, .roofed = covered(x, z) };
            arm.count += 1;
        }
    }

    const p = arm.store[0..arm.count];

    p[0].y = from orelse pool.y;

    for (0..40) |_| {
        var before = p[0].y;

        for (1..p.len - 1) |i| {
            const here = p[i].y;

            p[i].y = (before + here * 2 + p[i + 1].y) / 4;
            before = here;
        }
    }

    p[0].y = from orelse pool.y;

    for (1..p.len) |i| {
        const drop = p[i].run - p[i - 1].run;

        p[i].y = @max(sea + 0.45 - 3.4 * smooth(44, 0, p[p.len - 1].run - p[i].run), @min(p[i].y - 1.2, p[i - 1].y - drop * 0.012));
    }
}

fn cellOf(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / cell) + cells / 2, 0, cells - 1));
}

pub fn prepare(ground: *const fn (x: f32, z: f32) f32, sea: f32) void {
    legs_n = 0;

    for (&arms, 0..) |*arm, k| {
        lay(arm, ground, sea, if (k == 0) null else level(arms[0].nodes(), arm.via[0]));

        for (arm.store[1..arm.count], arm.store[0 .. arm.count - 1]) |b, a| {
            legs[legs_n] = .{ .a = a, .b = b };
            legs_n += 1;
        }
    }

    @memset(&starts, 0);

    var total: u32 = 0;

    for (0..2) |pass| {
        for (legs[0..legs_n], 0..) |l, n| {
            const far = reach + 26;
            const x0 = cellOf(@min(l.a.x, l.b.x) - far);
            const x1 = cellOf(@max(l.a.x, l.b.x) + far);
            const z0 = cellOf(@min(l.a.z, l.b.z) - far);
            const z1 = cellOf(@max(l.a.z, l.b.z) + far);

            for (z0..z1 + 1) |j| {
                for (x0..x1 + 1) |i| {
                    const c = j * cells + i;

                    if (pass == 0) {
                        starts[c] += 1;
                    } else {
                        starts[c] -= 1;
                        members[starts[c]] = @intCast(n);
                    }
                }
            }
        }

        if (pass == 0) {
            for (&starts) |*s| {
                total += s.*;
                s.* = total;
            }
        }
    }
}

fn level(nodes: []const Node, from: [3]f32) f32 {
    var best: f32 = 1e9;
    var y: f32 = 0;

    for (nodes) |n| {
        const gap = (n.x - from[0]) * (n.x - from[0]) + (n.z - from[1]) * (n.z - from[1]);

        if (gap >= best) continue;

        best = gap;
        y = n.y;
    }

    return y;
}

pub fn channel(x: f32, z: f32) f32 {
    const via = arms[0].via;
    var best: f32 = 1e9;

    for (via[0 .. via.len - 1], via[1..]) |a, b| {
        const dx = b[0] - a[0];
        const dz = b[1] - a[1];
        const t = std.math.clamp(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1);
        const px = a[0] + dx * t - x;
        const pz = a[1] + dz * t - z;

        best = @min(best, px * px + pz * pz);
    }

    return @sqrt(best);
}

pub const Near = struct { gap: f32 = 1000, wide: f32 = 1, y: f32 = 0, roofed: bool = false };

pub fn at(x: f32, z: f32) Near {
    var best: Near = .{};
    const c = cellOf(z) * cells + cellOf(x);

    for (members[starts[c]..starts[c + 1]]) |n| {
        const l = legs[n];
        const dx = l.b.x - l.a.x;
        const dz = l.b.z - l.a.z;
        const t = std.math.clamp(((x - l.a.x) * dx + (z - l.a.z) * dz) / @max(dx * dx + dz * dz, 0.01), 0, 1);
        const px = l.a.x + dx * t - x;
        const pz = l.a.z + dz * t - z;
        const wide = lerp(l.a.wide, l.b.wide, t);
        const gap = @sqrt(px * px + pz * pz) - wide;

        if (gap < best.gap) best = .{ .gap = gap, .wide = wide, .y = lerp(l.a.y, l.b.y, t), .roofed = l.a.roofed or l.b.roofed };
    }

    return best;
}

pub fn away(x: f32, z: f32) f32 {
    const river = at(x, z);
    const lake = @sqrt((x - pool.x) * (x - pool.x) + (z - pool.z) * (z - pool.z)) - pool.r;

    return @min(if (river.roofed) river.gap + 16 else river.gap, lake);
}

pub fn heat(x: f32, z: f32) f32 {
    return 1 - smooth(0, 34, away(x, z));
}

pub fn burning(x: f32, y: f32, z: f32) bool {
    const lake = @sqrt((x - pool.x) * (x - pool.x) + (z - pool.z) * (z - pool.z)) - pool.r;

    if (lake < 0 and y < pool.y + 0.4) return true;

    const river = at(x, z);

    return river.gap < -0.3 and !river.roofed and y < river.y + 0.4;
}
