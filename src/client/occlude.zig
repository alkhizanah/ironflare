const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const jobs = @import("jobs.zig");

const Vec3 = shared.math.Vec3;

pub const Box = struct {
    lo: Vec3,
    hi: Vec3,
};

const width = 256;
const max_height = 192;
const near: f32 = 0.1;
const cut: f32 = 0.4;
const voxel: f32 = 0.2;
const max_axis = 56;
const max_boxes = 5;
const min_span: f32 = 1.2;
const min_height: f32 = 2;
const min_width: f32 = 2.5;

var depth: [width * max_height]f32 = undefined;
var height: usize = 0;
var clip: rl.Matrix = .{};
var eye: Vec3 = .{};
pub var ready = false;

const State = enum(u8) { open, shell, outside, taken };

const Volume = struct {
    cells: []State,
    n: [3]usize,
    lo: [3]f32,
    size: [3]f32,

    fn at(v: Volume, x: usize, y: usize, z: usize) usize {
        return (z * v.n[1] + y) * v.n[0] + x;
    }
};

fn separated(axis: Vec3, a: Vec3, b: Vec3, c: Vec3, half: Vec3) bool {
    const p = [3]f32{ axis.dot(a), axis.dot(b), axis.dot(c) };
    const r = half.x * @abs(axis.x) + half.y * @abs(axis.y) + half.z * @abs(axis.z);

    return @min(p[0], @min(p[1], p[2])) > r or @max(p[0], @max(p[1], p[2])) < -r;
}

fn touches(tri: [3]Vec3, centre: Vec3, half: Vec3) bool {
    const a = tri[0].sub(centre);
    const b = tri[1].sub(centre);
    const c = tri[2].sub(centre);
    const edges = [3]Vec3{ b.sub(a), c.sub(b), a.sub(c) };
    const units = [3]Vec3{ .{ .x = 1 }, .{ .y = 1 }, .{ .z = 1 } };

    for (units) |u| {
        if (separated(u, a, b, c, half)) return false;

        for (edges) |e| {
            const axis = u.cross(e);

            if (axis.dot(axis) > 1e-10 and separated(axis, a, b, c, half)) return false;
        }
    }

    return !separated(edges[0].cross(edges[1]), a, b, c, half);
}

fn comp(v: Vec3, k: usize) f32 {
    return switch (k) {
        0 => v.x,
        1 => v.y,
        else => v.z,
    };
}

fn shellMesh(v: Volume, me: rl.Mesh) void {
    if (me.vertices == null) return;

    const verts = me.vertices;
    const half = Vec3{ .x = v.size[0] / 2 + 0.001, .y = v.size[1] / 2 + 0.001, .z = v.size[2] / 2 + 0.001 };

    for (0..@intCast(me.triangleCount)) |t| {
        var p: [3]Vec3 = undefined;

        for (&p, 0..) |*q, k| {
            const i: usize = if (me.indices != null) me.indices[t * 3 + k] else t * 3 + k;

            q.* = .{ .x = verts[i * 3], .y = verts[i * 3 + 1], .z = verts[i * 3 + 2] };
        }

        var from: [3]usize = undefined;
        var to: [3]usize = undefined;

        for (0..3) |k| {
            const lo = @min(comp(p[0], k), @min(comp(p[1], k), comp(p[2], k)));
            const hi = @max(comp(p[0], k), @max(comp(p[1], k), comp(p[2], k)));
            const top: f32 = @floatFromInt(v.n[k] - 1);

            from[k] = @intFromFloat(std.math.clamp(@floor((lo - v.lo[k]) / v.size[k] - 0.01), 0, top));
            to[k] = @intFromFloat(std.math.clamp(@floor((hi - v.lo[k]) / v.size[k] + 0.01), 0, top));
        }

        for (from[2]..to[2] + 1) |z| {
            for (from[1]..to[1] + 1) |y| {
                for (from[0]..to[0] + 1) |x| {
                    const cell = v.at(x, y, z);

                    if (v.cells[cell] == .shell) continue;

                    const centre = Vec3{
                        .x = v.lo[0] + (@as(f32, @floatFromInt(x)) + 0.5) * v.size[0],
                        .y = v.lo[1] + (@as(f32, @floatFromInt(y)) + 0.5) * v.size[1],
                        .z = v.lo[2] + (@as(f32, @floatFromInt(z)) + 0.5) * v.size[2],
                    };

                    if (touches(p, centre, half)) v.cells[cell] = .shell;
                }
            }
        }
    }
}

fn flood(gpa: std.mem.Allocator, v: Volume) bool {
    var queue: std.ArrayList([3]u16) = .empty;

    defer queue.deinit(gpa);

    for (0..v.n[2]) |z| {
        for (0..v.n[1]) |y| {
            for (0..v.n[0]) |x| {
                if (x != 0 and y != 0 and z != 0 and x != v.n[0] - 1 and y != v.n[1] - 1 and z != v.n[2] - 1) continue;

                const cell = v.at(x, y, z);

                if (v.cells[cell] != .open) continue;

                v.cells[cell] = .outside;
                queue.append(gpa, .{ @intCast(x), @intCast(y), @intCast(z) }) catch return false;
            }
        }
    }

    while (queue.pop()) |c| {
        for (0..6) |side| {
            var next = [3]i32{ c[0], c[1], c[2] };

            next[side / 2] += if (side % 2 == 0) -1 else 1;

            if (next[0] < 0 or next[1] < 0 or next[2] < 0 or next[0] >= v.n[0] or next[1] >= v.n[1] or next[2] >= v.n[2]) continue;

            const cell = v.at(@intCast(next[0]), @intCast(next[1]), @intCast(next[2]));

            if (v.cells[cell] != .open) continue;

            v.cells[cell] = .outside;
            queue.append(gpa, .{ @intCast(next[0]), @intCast(next[1]), @intCast(next[2]) }) catch return false;
        }
    }

    return true;
}

const Hit = struct { column: u32, at: f32, front: bool };
const offsets = [_]f32{ -0.45, 0, 0.45 };

fn parity(gpa: std.mem.Allocator, v: Volume, model: rl.Model, grounded: bool) bool {
    var hits: std.ArrayList(Hit) = .empty;

    defer hits.deinit(gpa);

    for (0..3 * offsets.len * offsets.len) |pass| {
        const axis = pass / (offsets.len * offsets.len);
        const shift = [2]f32{ offsets[pass % offsets.len], offsets[pass / offsets.len % offsets.len] };
        const s = (axis + 1) % 3;
        const t = (axis + 2) % 3;

        hits.clearRetainingCapacity();

        for (model.meshes[0..@intCast(model.meshCount)]) |me| {
            if (me.vertices == null) continue;

            const verts = me.vertices;

            for (0..@intCast(me.triangleCount)) |tri| {
                var p: [3][3]f32 = undefined;

                for (&p, 0..) |*q, k| {
                    const i: usize = if (me.indices != null) me.indices[tri * 3 + k] else tri * 3 + k;

                    q.* = .{ verts[i * 3], verts[i * 3 + 1], verts[i * 3 + 2] };
                }

                const det = (p[1][s] - p[0][s]) * (p[2][t] - p[0][t]) - (p[2][s] - p[0][s]) * (p[1][t] - p[0][t]);

                if (@abs(det) < 1e-7) continue;

                var from: [2]usize = undefined;
                var to: [2]usize = undefined;

                for ([_]usize{ s, t }, 0..) |c, k| {
                    const lo = @min(p[0][c], @min(p[1][c], p[2][c]));
                    const hi = @max(p[0][c], @max(p[1][c], p[2][c]));
                    const top: f32 = @floatFromInt(v.n[c] - 1);

                    from[k] = @intFromFloat(std.math.clamp(@floor((lo - v.lo[c]) / v.size[c] - 1), 0, top));
                    to[k] = @intFromFloat(std.math.clamp(@ceil((hi - v.lo[c]) / v.size[c]), 0, top));
                }

                for (from[1]..to[1] + 1) |j| {
                    for (from[0]..to[0] + 1) |i| {
                        const x = v.lo[s] + (@as(f32, @floatFromInt(i)) + 0.5 + shift[0]) * v.size[s] + 0.00137;
                        const y = v.lo[t] + (@as(f32, @floatFromInt(j)) + 0.5 + shift[1]) * v.size[t] + 0.00091;
                        const b1 = ((x - p[0][s]) * (p[2][t] - p[0][t]) - (p[2][s] - p[0][s]) * (y - p[0][t])) / det;
                        const b2 = ((p[1][s] - p[0][s]) * (y - p[0][t]) - (x - p[0][s]) * (p[1][t] - p[0][t])) / det;

                        if (b1 < -1e-5 or b2 < -1e-5 or b1 + b2 > 1 + 1e-5) continue;

                        hits.append(gpa, .{
                            .column = @intCast(j * v.n[s] + i),
                            .at = p[0][axis] + (p[1][axis] - p[0][axis]) * b1 + (p[2][axis] - p[0][axis]) * b2,
                            .front = det > 0,
                        }) catch return false;
                    }
                }
            }
        }

        std.mem.sort(Hit, hits.items, {}, struct {
            fn less(_: void, a: Hit, b: Hit) bool {
                return a.column < b.column or (a.column == b.column and a.at < b.at);
            }
        }.less);

        var start: usize = 0;

        for (0..v.n[s] * v.n[t]) |column| {
            var end = start;

            while (end < hits.items.len and hits.items[end].column == column) end += 1;

            const list = hits.items[start..end];

            start = end;

            var next: usize = 0;

            for (0..v.n[axis]) |k| {
                var c: [3]usize = undefined;

                c[s] = column % v.n[s];
                c[t] = column / v.n[s];
                c[axis] = k;

                const cell = v.at(c[0], c[1], c[2]);
                const mid = v.lo[axis] + (@as(f32, @floatFromInt(k)) + 0.5) * v.size[axis];

                while (next < list.len and list[next].at < mid) next += 1;

                if (v.cells[cell] != .open) continue;

                var above = false;

                for (list[next..]) |h| above = above or h.front;

                var below = axis == 1 and grounded;

                for (list[0..next]) |h| below = below or !h.front;

                if (!above or !below) v.cells[cell] = .outside;
            }
        }
    }

    return true;
}

const Block = struct { from: [3]usize = .{ 0, 0, 0 }, to: [3]usize = .{ 0, 0, 0 }, score: f32 = 0 };

fn largest(v: Volume, column: []bool, run: []usize, stack: []usize) Block {
    var best: Block = .{};

    for (0..v.n[2]) |z0| {
        @memset(column, true);

        for (z0..v.n[2]) |z1| {
            var any = false;

            for (0..v.n[1]) |y| {
                for (0..v.n[0]) |x| {
                    const k = y * v.n[0] + x;

                    column[k] = column[k] and v.cells[v.at(x, y, z1)] == .open;
                    any = any or column[k];
                }
            }

            if (!any) break;

            const deep = @as(f32, @floatFromInt(z1 + 1 - z0)) * v.size[2];

            @memset(run, 0);

            for (0..v.n[1]) |y| {
                for (0..v.n[0]) |x| run[x] = if (column[y * v.n[0] + x]) run[x] + 1 else 0;

                var top: usize = 0;

                for (0..v.n[0] + 1) |x| {
                    const h = if (x < v.n[0]) run[x] else 0;

                    while (top > 0 and run[stack[top - 1]] >= h) {
                        top -= 1;

                        const tall = run[stack[top]];
                        const left = if (top == 0) 0 else stack[top - 1] + 1;
                        const wide = @as(f32, @floatFromInt(x - left)) * v.size[0];
                        const high = @as(f32, @floatFromInt(tall)) * v.size[1];
                        const score = wide * high + deep * high + wide * deep;

                        if (@min(wide, deep) >= min_span and high >= min_span and score > best.score) best = .{ .from = .{ left, y + 1 - tall, z0 }, .to = .{ x, y + 1, z1 + 1 }, .score = score };
                    }

                    if (x < v.n[0]) {
                        stack[top] = x;
                        top += 1;
                    }
                }
            }
        }
    }

    return best;
}

fn inside(v: Volume, from: [3]usize, to: [3]usize) bool {
    for (from[2]..to[2]) |z| {
        for (from[1]..to[1]) |y| {
            for (from[0]..to[0]) |x| {
                const s = v.cells[v.at(x, y, z)];

                if (s != .open and s != .taken) return false;
            }
        }
    }

    return true;
}

fn grow(v: Volume, b: *Block) void {
    for (0..3) |round| {
        const order = [3]usize{ 1, 0, 2 };
        const k = order[round];

        while (b.from[k] > 0) {
            var from = b.from;
            var to = b.to;

            from[k] = b.from[k] - 1;
            to[k] = b.from[k];

            if (!inside(v, from, to)) break;

            b.from[k] -= 1;
        }

        while (b.to[k] < v.n[k]) {
            var from = b.from;
            var to = b.to;

            from[k] = b.to[k];
            to[k] = b.to[k] + 1;

            if (!inside(v, from, to)) break;

            b.to[k] += 1;
        }
    }
}

pub fn extract(gpa: std.mem.Allocator, model: rl.Model) []Box {
    const box = rl.GetModelBoundingBox(model);
    const low = [3]f32{ box.min.x, box.min.y, box.min.z };
    const high = [3]f32{ box.max.x, box.max.y, box.max.z };

    if (high[1] - low[1] < min_height or @max(high[0] - low[0], high[2] - low[2]) < min_width) return &.{};

    var v: Volume = .{ .cells = &.{}, .n = undefined, .lo = undefined, .size = undefined };

    for (0..3) |k| {
        const span = high[k] - low[k];

        if (span < min_span) return &.{};

        const inner: usize = @min(max_axis, @max(1, @as(usize, @intFromFloat(@ceil(span / voxel)))));

        v.size[k] = span / @as(f32, @floatFromInt(inner));
        v.lo[k] = low[k] - v.size[k];
        v.n[k] = inner + 2;
    }

    v.cells = gpa.alloc(State, v.n[0] * v.n[1] * v.n[2]) catch return &.{};

    defer gpa.free(v.cells);
    @memset(v.cells, .open);

    for (model.meshes[0..@intCast(model.meshCount)]) |me| shellMesh(v, me);

    const floor_layer = 1;

    if (low[1] < 0.3) {
        for (0..v.n[2]) |z| {
            for (0..v.n[0]) |x| {
                if (v.cells[v.at(x, floor_layer - 1, z)] == .open) v.cells[v.at(x, floor_layer - 1, z)] = .shell;
            }
        }
    }

    if (!flood(gpa, v)) return &.{};

    for (0..v.n[2]) |z| {
        for (0..v.n[0]) |x| {
            if (low[1] < 0.3) v.cells[v.at(x, 0, z)] = .shell;
        }
    }

    if (!parity(gpa, v, model, low[1] < 0.3)) return &.{};

    const column = gpa.alloc(bool, v.n[0] * v.n[1]) catch return &.{};

    defer gpa.free(column);

    const run = gpa.alloc(usize, v.n[0]) catch return &.{};

    defer gpa.free(run);

    const stack = gpa.alloc(usize, v.n[0] + 1) catch return &.{};

    defer gpa.free(stack);

    var out: std.ArrayList(Box) = .empty;
    var found: [max_boxes]Block = undefined;
    var count: usize = 0;

    while (count < max_boxes) : (count += 1) {
        const b = largest(v, column, run, stack);

        if (b.score <= 0) break;

        found[count] = b;

        for (b.from[2]..b.to[2]) |z| {
            for (b.from[1]..b.to[1]) |y| {
                for (b.from[0]..b.to[0]) |x| v.cells[v.at(x, y, z)] = .taken;
            }
        }
    }

    for (found[0..count]) |*b| {
        grow(v, b);

        var corner: [2]Vec3 = undefined;

        for ([_][3]usize{ b.from, b.to }, &corner) |c, *to| {
            to.* = .{
                .x = v.lo[0] + @as(f32, @floatFromInt(c[0])) * v.size[0],
                .y = v.lo[1] + @as(f32, @floatFromInt(c[1])) * v.size[1],
                .z = v.lo[2] + @as(f32, @floatFromInt(c[2])) * v.size[2],
            };
        }

        out.append(gpa, .{ .lo = corner[0], .hi = corner[1] }) catch break;
    }

    return out.toOwnedSlice(gpa) catch &.{};
}

pub fn begin(view_proj: rl.Matrix, from: Vec3, aspect: f32) void {
    clip = view_proj;
    eye = from;
    height = @min(max_height, @as(usize, @intFromFloat(@max(16, @as(f32, width) / aspect))));
    @memset(depth[0 .. width * height], 0);
    ready = true;
}

const Clip = struct { x: f32, y: f32, w: f32 };

fn project(p: Vec3) Clip {
    const m = clip;

    return .{
        .x = m.m0 * p.x + m.m4 * p.y + m.m8 * p.z + m.m12,
        .y = m.m1 * p.x + m.m5 * p.y + m.m9 * p.z + m.m13,
        .w = m.m3 * p.x + m.m7 * p.y + m.m11 * p.z + m.m15,
    };
}

fn point(m: *const [16]f32, p: Vec3) Vec3 {
    return .{
        .x = m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12],
        .y = m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13],
        .z = m[2] * p.x + m[6] * p.y + m[10] * p.z + m[14],
    };
}

fn turn(m: *const [16]f32, p: Vec3) Vec3 {
    return .{
        .x = m[0] * p.x + m[4] * p.y + m[8] * p.z,
        .y = m[1] * p.x + m[5] * p.y + m[9] * p.z,
        .z = m[2] * p.x + m[6] * p.y + m[10] * p.z,
    };
}

fn cross2(o: [2]f32, a: [2]f32, b: [2]f32) f32 {
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
}

fn hull(points: [][2]f32, out: *[40][2]f32) usize {
    std.mem.sort([2]f32, points, {}, struct {
        fn less(_: void, a: [2]f32, b: [2]f32) bool {
            return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1]);
        }
    }.less);

    var n: usize = 0;

    for (points) |p| {
        while (n >= 2 and cross2(out[n - 2], out[n - 1], p) <= 0) n -= 1;

        out[n] = p;
        n += 1;
    }

    const base = n + 1;
    var i: usize = points.len - 1;

    while (i > 0) {
        i -= 1;

        while (n >= base and cross2(out[n - 2], out[n - 1], points[i]) <= 0) n -= 1;

        out[n] = points[i];
        n += 1;
    }

    return n - 1;
}

const Rows = struct { first: usize, last: usize };

const Polygon = struct {
    points: [20][2]f32 = undefined,
    count: usize,
    depth: f32,
};

var queued: [2048 * max_boxes]Polygon = undefined;
var queued_n: usize = 0;

pub fn push(boxes: []const Box, m: *const [16]f32) void {
    for (boxes) |box| {
        const polygon = projectBox(box, m) orelse continue;
        if (queued_n == queued.len) {
            fill(polygon.points[0..polygon.count], polygon.depth, .{ .first = 0, .last = height });
        } else {
            queued[queued_n] = polygon;
            queued_n += 1;
        }
    }
}

pub fn flush() void {
    if (queued_n == 0) {
        ready = false;
        return;
    }

    const bands = jobs.threads() * 3;
    jobs.each(bands, &bands, drawBand);
    queued_n = 0;
}

fn drawBand(bands: *const usize, band: usize) void {
    const rows = Rows{ .first = height * band / bands.*, .last = height * (band + 1) / bands.* };

    for (queued[0..queued_n]) |*q| fill(q.points[0..q.count], q.depth, rows);
}

fn projectBox(b: Box, m: *const [16]f32) ?Polygon {
    const w2: f32 = @as(f32, width) / 2;
    const h2: f32 = @as(f32, @floatFromInt(height)) / 2;
    var corners: [8]Clip = undefined;
    var points: [20][2]f32 = undefined;
    var used: usize = 0;
    var far: f32 = 1e9;

    for (&corners, 0..) |*c, k| {
        c.* = project(point(m, .{
            .x = if (k & 1 != 0) b.hi.x else b.lo.x,
            .y = if (k & 2 != 0) b.hi.y else b.lo.y,
            .z = if (k & 4 != 0) b.hi.z else b.lo.z,
        }));

        if (c.w < cut) continue;

        points[used] = .{ (c.x / c.w + 1) * w2, (c.y / c.w + 1) * h2 };
        used += 1;
        far = @min(far, 1 / c.w);
    }

    if (used == 0) return null;

    if (used < 8) {
        for (corners, 0..) |c, k| {
            for ([_]usize{ 1, 2, 4 }) |bit| {
                if (k & bit != 0) continue;

                const d = corners[k | bit];

                if ((c.w < cut) == (d.w < cut)) continue;

                const t = (cut - c.w) / (d.w - c.w);

                points[used] = .{ ((c.x + (d.x - c.x) * t) / cut + 1) * w2, ((c.y + (d.y - c.y) * t) / cut + 1) * h2 };
                used += 1;
            }
        }
    }

    const o = point(m, b.lo);
    const x = turn(m, .{ .x = 1 }).normalize();
    const y = turn(m, .{ .y = 1 }).normalize();
    const z = turn(m, .{ .z = 1 }).normalize();
    const size = turn(m, b.hi.sub(b.lo));
    const at = eye.sub(o);
    const local = Vec3{ .x = at.dot(x), .y = at.dot(y), .z = at.dot(z) };
    const span = Vec3{ .x = size.dot(x), .y = size.dot(y), .z = size.dot(z) };

    if (local.x > -0.05 and local.y > -0.05 and local.z > -0.05 and local.x < span.x + 0.05 and local.y < span.y + 0.05 and local.z < span.z + 0.05) return null;

    var ring: [40][2]f32 = undefined;
    const n = hull(points[0..used], &ring);

    if (n < 3) return null;

    var polygon: Polygon = .{ .count = n, .depth = far };
    @memcpy(polygon.points[0..n], ring[0..n]);
    return polygon;
}

fn fill(poly: []const [2]f32, value: f32, rows: Rows) void {
    const n = poly.len;

    if (n < 3) return;

    var lo = [2]f32{ 1e9, 1e9 };
    var hi = [2]f32{ -1e9, -1e9 };

    for (poly) |p| {
        for (0..2) |c| {
            lo[c] = @min(lo[c], p[c]);
            hi[c] = @max(hi[c], p[c]);
        }
    }

    const x0: f32 = std.math.clamp(@ceil(lo[0]), 0, width);
    const x1: f32 = std.math.clamp(@floor(hi[0]), 0, width);
    const y0: usize = @intFromFloat(std.math.clamp(@ceil(lo[1]), 0, @as(f32, @floatFromInt(height))));
    const y1: usize = @intFromFloat(std.math.clamp(@floor(hi[1]), 0, @as(f32, @floatFromInt(height))));

    if (x1 - x0 < 2 or y1 < y0 + 2) return;

    const top = @max(y0, rows.first);
    const bottom = @min(y1, rows.last);

    if (bottom <= top) return;

    for (top..bottom) |y| {
        var from = x0;
        var to = x1;
        const fy: f32 = @floatFromInt(y);

        for (0..n) |k| {
            const a = poly[k];
            const b = poly[(k + 1) % n];
            const ex = a[1] - b[1];
            const ey = b[0] - a[0];
            const rest = ey * (fy - a[1]) + @min(ey, 0) + @min(ex, 0) - ex * a[0];

            if (ex > 1e-6) {
                from = @max(from, -rest / ex);
            } else if (ex < -1e-6) {
                to = @min(to, -rest / ex + 1);
            } else if (rest < 0) {
                to = from;
            }
        }

        const first: usize = @intFromFloat(std.math.clamp(@ceil(from), 0, width));
        const last: usize = @intFromFloat(std.math.clamp(@floor(to), 0, width));

        if (last <= first) continue;

        for (depth[y * width + first .. y * width + last]) |*d| d.* = @max(d.*, value);
    }
}

pub fn around(at: Vec3, side: f32, below: f32, above: f32) bool {
    return hidden(.{ .x = at.x - side, .y = at.y - below, .z = at.z - side }, .{ .x = at.x + side, .y = at.y + above, .z = at.z + side }, null);
}

pub fn hidden(min: Vec3, max: Vec3, m: ?*const [16]f32) bool {
    if (!ready) return false;

    var lo = [2]f32{ 1e9, 1e9 };
    var hi = [2]f32{ -1e9, -1e9 };
    var closest: f32 = 0;
    const w2: f32 = @as(f32, width) / 2;
    const h2: f32 = @as(f32, @floatFromInt(height)) / 2;

    const middle = min.add(max).scale(0.5);
    const centre = project(if (m) |t| point(t, middle) else middle);

    if (centre.w < near * 2) return false;

    const x_mid = (centre.x / centre.w + 1) * w2;
    const y_mid = (centre.y / centre.w + 1) * h2;

    if (x_mid >= 0 and x_mid < w2 * 2 and y_mid >= 0 and y_mid < h2 * 2) {
        const index = @as(usize, @intFromFloat(y_mid)) * width + @as(usize, @intFromFloat(x_mid));

        if (depth[index] <= 1 / centre.w) return false;
    }

    for (0..8) |k| {
        const local = Vec3{
            .x = if (k & 1 != 0) max.x else min.x,
            .y = if (k & 2 != 0) max.y else min.y,
            .z = if (k & 4 != 0) max.z else min.z,
        };
        const c = project(if (m) |t| point(t, local) else local);

        if (c.w < near * 2) return false;

        const x = (c.x / c.w + 1) * w2;
        const y = (c.y / c.w + 1) * h2;

        lo = .{ @min(lo[0], x), @min(lo[1], y) };
        hi = .{ @max(hi[0], x), @max(hi[1], y) };
        closest = @max(closest, 1 / c.w);
    }

    const x0: usize = @intFromFloat(std.math.clamp(@floor(lo[0]), 0, width));
    const x1: usize = @intFromFloat(std.math.clamp(@ceil(hi[0]), 0, width));
    const y0: usize = @intFromFloat(std.math.clamp(@floor(lo[1]), 0, @as(f32, @floatFromInt(height))));
    const y1: usize = @intFromFloat(std.math.clamp(@ceil(hi[1]), 0, @as(f32, @floatFromInt(height))));

    if (x1 <= x0 or y1 <= y0) return false;

    const limit = closest * 1.002;

    for (y0..y1) |y| {
        for (depth[y * width + x0 .. y * width + x1]) |d| {
            if (d <= limit) return false;
        }
    }

    return true;
}
