const std = @import("std");
const api = @import("api.zig");

const tr = api.terrain;
const Vec3 = api.Vec3;

pub const half_width: f32 = 4.2;
const reach: f32 = 26;
const spacing: f32 = 6;
const max_points = 420;
const cell: f32 = 64;
const cells = 64;

pub const Road = struct {
    name: [:0]const u8,
    via: []const [2]f32,
    paved: bool = false,
    grade: f32 = 0.09,
    store: [max_points]Vec3 = undefined,
    count: usize = 0,

    pub fn points(r: *const Road) []const Vec3 {
        return r.store[0..r.count];
    }
};

pub const Line = struct {
    name: [:0]const u8,
    via: []const [2]f32,
    paved: bool = false,
    grade: f32 = 0.09,
    approach: ?*const fn ([]Vec3) void = null,
};
pub const Near = struct { road: usize, pos: Vec3, yaw: f32, gap: f32 };
pub const Bed = struct { y: f32, weight: f32 };

const Leg = struct { a: Vec3, b: Vec3, road: u8 };
const Hit = struct { gap: f32, y: f32 };

fn catmull(a: f32, b: f32, c: f32, d: f32, t: f32) f32 {
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

fn limit(p: *Vec3, q: Vec3, grade: f32) void {
    const rise = @sqrt((p.x - q.x) * (p.x - q.x) + (p.z - q.z) * (p.z - q.z)) * grade;

    p.y = std.math.clamp(p.y, q.y - rise, q.y + rise);
}

fn cellOf(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / cell) + cells / 2, 0, cells - 1));
}

fn onLeg(l: Leg, x: f32, z: f32) Hit {
    const dx = l.b.x - l.a.x;
    const dz = l.b.z - l.a.z;
    const t = std.math.clamp(((x - l.a.x) * dx + (z - l.a.z) * dz) / @max(dx * dx + dz * dz, 0.01), 0, 1);
    const qx = l.a.x + dx * t - x;
    const qz = l.a.z + dz * t - z;

    return .{ .gap = @sqrt(qx * qx + qz * qz), .y = l.a.y + (l.b.y - l.a.y) * t };
}

pub fn Net(comptime lines: []const Line) type {
    return struct {
        pub var roads: [lines.len]Road = blk: {
            var out: [lines.len]Road = undefined;

            for (&out, lines) |*r, l| r.* = .{ .name = l.name, .via = l.via, .paved = l.paved, .grade = l.grade };

            break :blk out;
        };

        var legs: [roads.len * max_points]Leg = undefined;
        var legs_n: usize = 0;
        var starts: [cells * cells + 1]u32 = @splat(0);
        var members: [roads.len * max_points * 9]u16 = undefined;

        fn lay(r: *Road, ground: *const fn (x: f32, z: f32) f32, pad: *const fn (x: f32, z: f32) ?f32) void {
            const v = r.via;
            var last = v[0];

            r.store[0] = .{ .x = last[0], .z = last[1] };
            r.count = 1;

            for (0..v.len - 1) |i| {
                const a = v[i -| 1];
                const b = v[i];
                const c = v[i + 1];
                const d = v[@min(i + 2, v.len - 1)];

                for (1..401) |s| {
                    const t = @as(f32, @floatFromInt(s)) / 400;
                    const x = catmull(a[0], b[0], c[0], d[0], t);
                    const z = catmull(a[1], b[1], c[1], d[1], t);
                    const gap = (x - last[0]) * (x - last[0]) + (z - last[1]) * (z - last[1]);

                    if (gap < spacing * spacing) continue;

                    last = .{ x, z };
                    r.store[r.count] = .{ .x = x, .z = z };
                    r.count += 1;
                }
            }

            const end = v[v.len - 1];

            if ((end[0] - last[0]) * (end[0] - last[0]) + (end[1] - last[1]) * (end[1] - last[1]) > 4) r.count += 1;

            r.store[r.count - 1] = .{ .x = end[0], .z = end[1] };

            const p = r.store[0..r.count];
            var held: [max_points]bool = @splat(false);

            for (p, held[0..p.len]) |*q, *pin| {
                const level = pad(q.x, q.z);

                pin.* = level != null;
                q.y = level orelse @max(ground(q.x, q.z), 2.6);
            }

            if (junction(r, p[0])) |y| p[0].y = y;
            if (junction(r, p[p.len - 1])) |y| p[p.len - 1].y = y;

            held[0] = true;
            held[p.len - 1] = true;

            for (0..60) |_| {
                var before = p[0].y;

                for (1..p.len - 1) |i| {
                    const here = p[i].y;

                    if (!held[i]) p[i].y = (before + here * 2 + p[i + 1].y) / 4;
                    before = here;
                }
            }

            for (0..300) |_| {
                for (1..p.len) |i| if (!held[i]) limit(&p[i], p[i - 1], r.grade);

                var i = p.len - 1;

                while (i > 0) : (i -= 1) if (!held[i - 1]) limit(&p[i - 1], p[i], r.grade);
            }
        }

        fn junction(r: *const Road, at: Vec3) ?f32 {
            var best: f32 = 5 * 5;
            var out: ?f32 = null;

            for (&roads) |*other| {
                if (other == r) break;

                for (other.points()) |q| {
                    const gap = (q.x - at.x) * (q.x - at.x) + (q.z - at.z) * (q.z - at.z);

                    if (gap < best) {
                        best = gap;
                        out = q.y;
                    }
                }
            }

            return out;
        }

        pub fn prepare(ground: *const fn (x: f32, z: f32) f32, pad: *const fn (x: f32, z: f32) ?f32) void {
            legs_n = 0;

            for (&roads, 0..) |*r, k| {
                lay(r, ground, pad);
                if (lines[k].approach) |adjust| adjust(r.store[0..r.count]);

                for (r.store[1..r.count], r.store[0 .. r.count - 1]) |b, a| {
                    legs[legs_n] = .{ .a = a, .b = b, .road = @intCast(k) };
                    legs_n += 1;
                }
            }

            @memset(&starts, 0);

            var total: u32 = 0;

            for (0..2) |pass| {
                for (legs[0..legs_n], 0..) |l, n| {
                    const x0 = cellOf(@min(l.a.x, l.b.x) - reach);
                    const x1 = cellOf(@max(l.a.x, l.b.x) + reach);
                    const z0 = cellOf(@min(l.a.z, l.b.z) - reach);
                    const z1 = cellOf(@max(l.a.z, l.b.z) + reach);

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

            for (&roads) |*r| {
                for (r.store[0..r.count]) |*p| {
                    if (bed(p.x, p.z)) |b| p.y = b.y;
                }
            }
        }

        fn around(x: f32, z: f32) []const u16 {
            const c = cellOf(z) * cells + cellOf(x);

            return members[starts[c]..starts[c + 1]];
        }

        pub fn distance(x: f32, z: f32) f32 {
            var best: f32 = 1000;

            for (around(x, z)) |n| best = @min(best, onLeg(legs[n], x, z).gap);

            return best;
        }

        pub fn near(x: f32, z: f32) ?Near {
            var best: f32 = 1000;
            var out: ?Near = null;

            for (around(x, z)) |n| {
                const l = legs[n];
                const hit = onLeg(l, x, z);

                if (hit.gap >= best) continue;

                best = hit.gap;

                const yaw = std.math.atan2(l.b.x - l.a.x, l.b.z - l.a.z);

                out = .{ .road = l.road, .pos = .{ .x = x, .y = hit.y, .z = z }, .yaw = yaw, .gap = hit.gap };
            }

            return out;
        }

        pub fn pavedAt(x: f32, z: f32) bool {
            const at = near(x, z) orelse return false;

            return roads[at.road].paved;
        }

        pub fn bed(x: f32, z: f32) ?Bed {
            var gaps: [roads.len]f32 = @splat(1000);
            var levels: [roads.len]f32 = @splat(0);

            for (around(x, z)) |n| {
                const l = legs[n];
                const hit = onLeg(l, x, z);

                if (hit.gap < gaps[l.road]) {
                    gaps[l.road] = hit.gap;
                    levels[l.road] = hit.y;
                }
            }

            var sum: f32 = 0;
            var y: f32 = 0;
            var weight: f32 = 0;

            for (gaps, levels) |g, level| {
                if (g >= reach) continue;

                const k = 1 - g / reach;
                const w = k * k * k * k + 1e-5;

                sum += w;
                y += w * level;
                weight = @max(weight, 1 - tr.smooth(half_width + 3.4, reach, g));
            }

            if (sum == 0) return null;

            return .{ .y = y / sum, .weight = weight };
        }
    };
}
