const std = @import("std");
const Vec3 = @import("shared").math.Vec3;

const Allocator = std.mem.Allocator;

const side = 144;
const cell: f32 = 0.04;
const skin: f32 = 0.05;
const inside: f32 = 0.1;
const recess: f32 = 0.2;
const looks = [_]Vec3{
    .{ .z = -1 },
    .{ .y = 0.42, .z = -1 },
    .{ .x = 0.7, .y = 0.45, .z = -1 },
    .{ .x = -0.7, .y = 0.45, .z = -1 },
    .{ .x = 1, .y = 0.12 },
    .{ .x = -1, .y = 0.12 },
    .{ .y = 1 },
    .{ .y = 0.42, .z = 1 },
    .{ .x = 0.8, .y = 0.25, .z = 1 },
    .{ .x = -0.8, .y = 0.25, .z = 1 },
};

pub fn at(list: []const f32, i: usize) Vec3 {
    return .{ .x = list[i * 3], .y = list[i * 3 + 1], .z = list[i * 3 + 2] };
}

fn whole(n: usize) f32 {
    return @floatFromInt(n);
}

const Look = struct {
    to: Vec3,
    u: Vec3,
    w: Vec3,
    far: []f32,
    pane: []f32,

    fn index(l: Look, p: Vec3) usize {
        const i: usize = @intFromFloat(std.math.clamp(p.dot(l.u) / cell + side / 2, 0, side - 1));
        const j: usize = @intFromFloat(std.math.clamp(p.dot(l.w) / cell + side / 2, 0, side - 1));

        return j * side + i;
    }
};

const Walk = struct {
    a: Vec3,
    b: Vec3,
    c: Vec3,
    steps: usize,
    i: usize = 0,
    j: usize = 0,

    fn over(verts: []const f32, t: usize, step: f32) Walk {
        const a = at(verts, t * 3);
        const b = at(verts, t * 3 + 1);
        const c = at(verts, t * 3 + 2);
        const long = @max(b.distance(a), @max(c.distance(a), c.distance(b)));

        return .{ .a = a, .b = b, .c = c, .steps = @intFromFloat(std.math.clamp(@ceil(long / step), 1, 48)) };
    }

    fn next(w: *Walk) ?Vec3 {
        if (w.i > w.steps) return null;

        const u = whole(w.i) / whole(w.steps);
        const v = whole(w.j) / whole(w.steps);

        if (w.i + w.j < w.steps) w.j += 1 else {
            w.i += 1;
            w.j = 0;
        }

        return w.a.scale(1 - u - v).add(w.b.scale(u)).add(w.c.scale(v));
    }
};

pub fn outside(gpa: Allocator, verts: []const f32, norms: []const f32, pane: []const f32) ![]bool {
    const store = try gpa.alloc(f32, looks.len * side * side * 2);
    defer gpa.free(store);

    @memset(store, -1e9);

    var views: [looks.len]Look = undefined;

    for (&views, looks, 0..) |*l, way, i| {
        const to = way.normalize();
        const u = (if (@abs(to.y) > 0.9) Vec3{ .x = 1 } else Vec3{ .y = 1 }).cross(to).normalize();

        l.* = .{ .to = to, .u = u, .w = to.cross(u), .far = store[i * side * side ..][0 .. side * side], .pane = store[(looks.len + i) * side * side ..][0 .. side * side] };
    }

    for ([_][]const f32{ verts, pane }, 0..) |list, glassy| {
        for (0..list.len / 9) |t| {
            var w = Walk.over(list, t, cell * 0.8);

            while (w.next()) |p| {
                for (views) |l| {
                    const spot = &l.far[l.index(p)];

                    spot.* = @max(spot.*, p.dot(l.to));

                    if (glassy == 1) l.pane[l.index(p)] = @max(l.pane[l.index(p)], p.dot(l.to));
                }
            }
        }
    }

    const keep = try gpa.alloc(bool, verts.len / 9);

    for (keep, 0..) |*k, t| {
        const centre = at(verts, t * 3).add(at(verts, t * 3 + 1)).add(at(verts, t * 3 + 2)).scale(1.0 / 3.0);
        const n = at(norms, t * 3).add(at(norms, t * 3 + 1)).add(at(norms, t * 3 + 2)).normalize();

        var open: u8 = 0;
        var near: u8 = 0;
        var covered = false;

        for (views) |l| {
            const deep = l.far[l.index(centre)] - centre.dot(l.to);
            const under = l.pane[l.index(centre)] - centre.dot(l.to);

            if (@abs(n.dot(l.to)) < 0.12) continue;
            if (under > inside and under < 0.45) covered = true;
            if (deep < skin) open += 1;
            if (deep < recess) near += 1;
        }

        k.* = open >= 3 or (!covered and (open > 0 or near >= 2));
    }

    return keep;
}

fn spotted(p: Vec3, grid: f32) u64 {
    const x: i32 = @intFromFloat(@round(p.x / grid));
    const y: i32 = @intFromFloat(@round(p.y / grid));
    const z: i32 = @intFromFloat(@round(p.z / grid));

    return @as(u64, @as(u32, @bitCast(x)) & 0x1FFFFF) << 42 | @as(u64, @as(u32, @bitCast(y)) & 0x1FFFFF) << 21 | @as(u64, @as(u32, @bitCast(z)) & 0x1FFFFF);
}

fn mixed(key: u64) usize {
    var h = (key ^ key >> 29) *% 0x9E3779B97F4A7C15;

    h ^= h >> 32;

    return @truncate(h);
}

pub const skin_cap = 4000;
const near_size = 16384;

const soft_cell: f32 = 0.11;
const soft_x = 32;
const soft_y = 24;
const soft_z = 60;

fn softIndex(p: Vec3) [3]usize {
    return .{
        @intFromFloat(std.math.clamp(p.x / soft_cell + soft_x / 2, 1, soft_x - 2)),
        @intFromFloat(std.math.clamp(p.y / soft_cell + 3, 1, soft_y - 2)),
        @intFromFloat(std.math.clamp(p.z / soft_cell + soft_z / 2, 1, soft_z - 2)),
    };
}

fn softSlot(i: usize, j: usize, k: usize) usize {
    return (k * soft_y + j) * soft_x + i;
}

const Mass = struct {
    way: Vec3 = .{},
    area: f32 = 0,

    fn plus(m: Mass, o: Mass, k: f32) Mass {
        return .{ .way = m.way.add(o.way.scale(k)), .area = m.area + o.area * k };
    }
};

pub const Soft = struct { way: Vec3, firm: f32 };

pub fn soften(arena: Allocator, verts: []const f32, norms: []const f32) ![]Soft {
    const total = soft_x * soft_y * soft_z;
    var grid = try arena.alloc(Mass, total);
    var next = try arena.alloc(Mass, total);

    @memset(grid, .{});
    @memset(next, .{});

    for (0..verts.len / 9) |t| {
        const a = at(verts, t * 3);
        const b = at(verts, t * 3 + 1);
        const c = at(verts, t * 3 + 2);
        const face = at(norms, t * 3).add(at(norms, t * 3 + 1)).add(at(norms, t * 3 + 2)).normalize();
        const area = b.sub(a).cross(c.sub(a)).length() * 0.5;
        var walk = Walk.over(verts, t, soft_cell * 0.7);
        const share = area / whole((walk.steps + 1) * (walk.steps + 2) / 2);

        while (walk.next()) |p| {
            const s = softIndex(p);
            const slot = &grid[softSlot(s[0], s[1], s[2])];

            slot.* = slot.plus(.{ .way = face, .area = 1 }, share);
        }
    }

    for (0..9) |pass| {
        const step: usize = switch (pass % 3) {
            0 => 1,
            1 => soft_x,
            else => soft_x * soft_y,
        };

        for (0..total) |n| {
            const low = if (n >= step) grid[n - step] else Mass{};
            const high = if (n + step < total) grid[n + step] else Mass{};

            next[n] = (Mass{}).plus(low, 0.25).plus(high, 0.25).plus(grid[n], 0.5);
        }

        std.mem.swap([]Mass, &grid, &next);
    }

    const out = try arena.alloc(Soft, verts.len / 3);

    for (out, 0..) |*o, v| {
        const p = at(verts, v);
        const fx = std.math.clamp(p.x / soft_cell + soft_x / 2 - 0.5, 1, soft_x - 3);
        const fy = std.math.clamp(p.y / soft_cell + 3 - 0.5, 1, soft_y - 3);
        const fz = std.math.clamp(p.z / soft_cell + soft_z / 2 - 0.5, 1, soft_z - 3);
        const i: usize = @intFromFloat(fx);
        const j: usize = @intFromFloat(fy);
        const k: usize = @intFromFloat(fz);
        var sum = Mass{};

        for (0..8) |corner| {
            const x = corner & 1;
            const y = corner >> 1 & 1;
            const z = corner >> 2;
            const wx = if (x == 1) fx - whole(i) else 1 - (fx - whole(i));
            const wy = if (y == 1) fy - whole(j) else 1 - (fy - whole(j));
            const wz = if (z == 1) fz - whole(k) else 1 - (fz - whole(k));

            sum = sum.plus(grid[softSlot(i + x, j + y, k + z)], wx * wy * wz);
        }

        const long = sum.way.length();

        o.* = if (long > 1e-7) .{ .way = sum.way.scale(1 / long), .firm = long / sum.area } else .{ .way = at(norms, v), .firm = 0 };
    }

    return out;
}

pub fn surface(arena: Allocator, verts: []const f32) ![]Vec3 {
    const seen = try arena.alloc(u64, near_size);
    var list: std.ArrayList(Vec3) = .empty;

    @memset(seen, 0);

    for (0..verts.len / 9) |t| {
        var w = Walk.over(verts, t, 0.05);

        while (w.next()) |p| {
            const key = spotted(p, 0.09) + 1;
            var s = mixed(key) & (near_size - 1);

            while (seen[s] != 0 and seen[s] != key) s = (s + 1) & (near_size - 1);

            if (seen[s] == key) continue;
            if (list.items.len >= skin_cap) return list.items;

            seen[s] = key;
            try list.append(arena, p);
        }
    }

    return list.items;
}
