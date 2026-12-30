const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");

const version = 2;
const rays = 48;
const reach: f32 = 1.4;
const min_hit: f32 = 0.06;
const cell: f32 = 0.6;
const ground_weight: f32 = 0.3;
const strength: f32 = 0.72;
const floor: f32 = 0.52;
const splash: f32 = 0.8;
const streak_reach: f32 = 3;
const grime_strength: f32 = 0.3;
const grime_tint = [3]f32{ 0.76, 0.77, 0.8 };
const near_cell: f32 = 0.1;

const V = @Vector(3, f32);

pub const Source = struct {
    model: rl.Model,
    values: []u8,
    soft: bool = false,
    points: []V = &.{},
    normals: []V = &.{},
    keys: []u64 = &.{},
    order: []u32 = &.{},

    pub fn deinit(s: *Source) void {
        const gpa = std.heap.page_allocator;

        gpa.free(s.values);
        gpa.free(s.points);
        gpa.free(s.normals);
        gpa.free(s.keys);
        gpa.free(s.order);
    }
};

pub fn source(model: rl.Model, path: []const u8) ?Source {
    if (!std.mem.endsWith(u8, path, ".glb") or std.c.getenv("DF_NOPROPAO") != null) return null;

    const total = vertexTotal(model);

    if (total == 0) return null;

    var buf: [512]u8 = undefined;
    const ao_path = std.fmt.bufPrintSentinel(&buf, "{s}.ao", .{path[0 .. path.len - 4]}, 0) catch return null;
    const gpa = std.heap.page_allocator;
    const values = gpa.alloc(u8, total) catch return null;

    if (std.c.getenv("DF_PROPAO")) |dir| {
        var at: usize = 0;

        for (meshes(model)) |m| {
            const n: usize = @intCast(m.vertexCount);

            bakeMesh(m, values[at .. at + n]) catch {
                rl.TraceLog(rl.LOG_WARNING, "PROP AO: failed to bake %s", ao_path.ptr);
                gpa.free(values);
                return null;
            };
            at += n;
        }

        save(std.mem.sliceTo(dir, 0), ao_path, values);
    } else if (!read(ao_path, values)) {
        gpa.free(values);

        return null;
    }

    return .{ .model = model, .values = values, .soft = painted(path) };
}

pub fn shade(model: rl.Model, src: *const Source) void {
    var at: usize = 0;

    for (meshes(model)) |m| {
        const n: usize = @intCast(m.vertexCount);

        for (0..n) |i| paint(m, i, src.values[at + i], src.soft);

        rl.UpdateMeshBuffer(m, 3, m.colors, @intCast(n * 4), 0);
        at += n;
    }
}

pub fn transfer(model: rl.Model, base: ?*Source, path: []const u8) void {
    const total = vertexTotal(model);

    if (total == 0 or !std.mem.endsWith(u8, path, ".glb") or std.c.getenv("DF_NOPROPAO") != null) return;

    const gpa = std.heap.page_allocator;
    const values = gpa.alloc(u8, total) catch return;

    defer gpa.free(values);

    var buf: [512]u8 = undefined;
    const ao_path = std.fmt.bufPrintSentinel(&buf, "{s}.ao", .{path[0 .. path.len - 4]}, 0) catch return;
    const baking = std.c.getenv("DF_PROPAO");

    if ((baking != null and base != null) or !read(ao_path, values)) {
        const src = base orelse return;

        if (src.points.len == 0) index(src) catch return;

        var at: usize = 0;

        for (meshes(model)) |m| {
            for (0..@as(usize, @intCast(m.vertexCount))) |i| {
                const best = nearest(src, vec(m.vertices, i), normalize(vec(m.normals, i)));

                values[at] = if (best) |b| src.values[b] else 0xf0;
                at += 1;
            }
        }

        if (baking) |dir| save(std.mem.sliceTo(dir, 0), ao_path, values);
    }

    shade(model, &.{ .model = model, .values = values, .soft = painted(path) });
}

fn painted(path: []const u8) bool {
    return std.mem.indexOf(u8, path, ".hd.") != null or std.mem.indexOf(u8, path, ".ph.") != null;
}

fn paint(m: rl.Mesh, i: usize, value: u8, soft: bool) void {
    const vis = @as(f32, @floatFromInt(value >> 4)) / 15;
    const lum = (@as(f32, @floatFromInt(m.colors[i * 4])) + @as(f32, @floatFromInt(m.colors[i * 4 + 1])) + @as(f32, @floatFromInt(m.colors[i * 4 + 2]))) / 765;
    const grime = @as(f32, @floatFromInt(value & 15)) / 15 * @as(f32, if (soft) 0.12 else grime_strength) * (1 - 0.5 * lum);
    const k = 1 - @as(f32, if (soft) 0.3 else strength) * (1 - vis);

    for (0..3) |c| {
        const dirt = 1 + (grime_tint[c] - 1) * grime;
        const v = @as(f32, @floatFromInt(m.colors[i * 4 + c])) * @max(k * dirt, @as(f32, if (soft) 0.74 else floor));

        m.colors[i * 4 + c] = @intFromFloat(@round(@min(v, 255)));
    }
}

fn read(path: [:0]const u8, values: []u8) bool {
    if (!assets.exists(path)) return false;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return false;

    defer rl.UnloadFileData(raw);

    if (size != @as(c_int, @intCast(values.len + 1)) or raw[0] != version) return false;

    @memcpy(values, raw[1 .. values.len + 1]);

    return true;
}

fn save(dir: []const u8, ao_path: []const u8, values: []const u8) void {
    const gpa = std.heap.page_allocator;
    var buf: [512]u8 = undefined;
    const kit = std.fs.path.basename(std.fs.path.dirname(ao_path) orelse "");
    const out_path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.{s}", .{ dir, kit, std.fs.path.basename(ao_path) }, 0) catch return;
    const data = gpa.alloc(u8, values.len + 1) catch return;

    defer gpa.free(data);

    data[0] = version;
    @memcpy(data[1..], values);
    _ = rl.SaveFileData(out_path.ptr, data.ptr, @intCast(data.len));
}

fn index(src: *Source) !void {
    const gpa = std.heap.page_allocator;
    const total = src.values.len;
    const points = try gpa.alloc(V, total);
    errdefer gpa.free(points);
    const normals = try gpa.alloc(V, total);
    errdefer gpa.free(normals);
    const keys = try gpa.alloc(u64, total);
    errdefer gpa.free(keys);
    const order = try gpa.alloc(u32, total);
    var at: usize = 0;

    for (meshes(src.model)) |m| {
        for (0..@as(usize, @intCast(m.vertexCount))) |i| {
            points[at] = vec(m.vertices, i);
            normals[at] = normalize(vec(m.normals, i));
            order[at] = @intCast(at);
            at += 1;
        }
    }

    std.sort.pdq(u32, order, points, byKey);

    for (order, 0..) |i, k| keys[k] = key(cellKey(points[i]));

    src.points = points;
    src.normals = normals;
    src.keys = keys;
    src.order = order;
}

fn byKey(points: []V, a: u32, b: u32) bool {
    return key(cellKey(points[a])) < key(cellKey(points[b]));
}

fn cellKey(p: V) [3]i32 {
    const a: [3]f32 = p / @as(V, @splat(near_cell));

    return .{ @intFromFloat(@floor(a[0])), @intFromFloat(@floor(a[1])), @intFromFloat(@floor(a[2])) };
}

fn key(c: [3]i32) u64 {
    var out: u64 = 0;

    for (c) |v| out = (out << 21) | @as(u64, @intCast((v + (1 << 20)) & 0x1fffff));

    return out;
}

fn first(keys: []const u64, k: u64) usize {
    var lo: usize = 0;
    var hi: usize = keys.len;

    while (lo < hi) {
        const mid = (lo + hi) / 2;

        if (keys[mid] < k) lo = mid + 1 else hi = mid;
    }

    return lo;
}

fn nearest(src: *const Source, p: V, n: V) ?usize {
    const c = cellKey(p);
    var best: ?usize = null;
    var score = std.math.floatMax(f32);
    var facing: f32 = -1;
    var ring: i32 = 0;

    while (ring <= 4 and facing < 0.5) : (ring += 1) {
        var x = -ring;

        while (x <= ring) : (x += 1) {
            var y = -ring;

            while (y <= ring) : (y += 1) {
                var z = -ring;

                while (z <= ring) : (z += 1) {
                    if (@max(@abs(x), @max(@abs(y), @abs(z))) != ring) continue;

                    const k = key(.{ c[0] + x, c[1] + y, c[2] + z });
                    var j = first(src.keys, k);

                    while (j < src.keys.len and src.keys[j] == k) : (j += 1) {
                        const i = src.order[j];
                        const d = src.points[i] - p;
                        const s = dot(d, d) + 0.04 * (1 - dot(src.normals[i], n));

                        if (s < score) {
                            score = s;
                            best = i;
                            facing = dot(src.normals[i], n);
                        }
                    }
                }
            }
        }
    }

    return best;
}

fn meshes(model: rl.Model) []rl.Mesh {
    return model.meshes[0..@intCast(model.meshCount)];
}

fn vertexTotal(model: rl.Model) usize {
    var total: usize = 0;

    for (meshes(model)) |m| {
        if (m.vertices == null or m.normals == null or m.colors == null) return 0;

        total += @intCast(m.vertexCount);
    }

    return total;
}

fn vec(p: [*c]f32, i: usize) V {
    return .{ p[i * 3], p[i * 3 + 1], p[i * 3 + 2] };
}

fn dot(a: V, b: V) f32 {
    return @reduce(.Add, a * b);
}

fn cross(a: V, b: V) V {
    return .{ a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };
}

fn normalize(a: V) V {
    const l = @sqrt(dot(a, a));

    return if (l > 1e-6) a / @as(V, @splat(l)) else .{ 0, 1, 0 };
}

const Tri = struct { a: V, e1: V, e2: V };

fn hit(t: Tri, o: V, d: V, far: f32) ?f32 {
    const p = cross(d, t.e2);
    const det = dot(t.e1, p);

    if (@abs(det) < 1e-8) return null;

    const inv = 1 / det;
    const s = o - t.a;
    const u = dot(s, p) * inv;

    if (u < 0 or u > 1) return null;

    const q = cross(s, t.e1);
    const v = dot(d, q) * inv;

    if (v < 0 or u + v > 1) return null;

    const dist = dot(t.e2, q) * inv;

    return if (dist > min_hit and dist < far) dist else null;
}

const Grid = struct {
    tris: []Tri,
    heads: []std.ArrayList(u32),
    stamp: []u32,
    mark: u32 = 0,
    lo: V,
    size: V,
    dims: [3]usize,

    fn cast(g: *Grid, o: V, d: V, far: f32) f32 {
        var best = far;
        var last: usize = std.math.maxInt(usize);
        var t: f32 = 0;

        g.mark += 1;

        while (t <= far + cell and best > t - cell) : (t += cell * 0.5) {
            const q = o + d * @as(V, @splat(@min(t, far))) - g.lo;

            if (q[0] < -cell or q[1] < -cell or q[2] < -cell or q[0] > g.size[0] + cell or q[1] > g.size[1] + cell or q[2] > g.size[2] + cell) break;

            const id = cellId(cellOf(q, g.dims, cell), g.dims);

            if (id == last) continue;

            last = id;

            for (g.heads[id].items) |tri| {
                if (g.stamp[tri] == g.mark) continue;

                g.stamp[tri] = g.mark;

                if (hit(g.tris[tri], o, d, far)) |dist| best = @min(best, dist);
            }
        }

        return best;
    }
};

fn bakeMesh(m: rl.Mesh, out: []u8) !void {
    const gpa = std.heap.page_allocator;
    const n: usize = @intCast(m.vertexCount);
    const tri_count: usize = @intCast(m.triangleCount);
    if (n == 0) return;

    const tris = try gpa.alloc(Tri, tri_count);

    defer gpa.free(tris);

    var lo: V = @splat(std.math.floatMax(f32));
    var hi: V = @splat(-std.math.floatMax(f32));

    for (0..n) |i| {
        lo = @min(lo, vec(m.vertices, i));
        hi = @max(hi, vec(m.vertices, i));
    }

    for (tris, 0..) |*t, i| {
        const ids: [3]usize = if (m.indices != null) .{ m.indices[i * 3], m.indices[i * 3 + 1], m.indices[i * 3 + 2] } else .{ i * 3, i * 3 + 1, i * 3 + 2 };
        const a = vec(m.vertices, ids[0]);

        t.* = .{ .a = a, .e1 = vec(m.vertices, ids[1]) - a, .e2 = vec(m.vertices, ids[2]) - a };
    }

    const size = hi - lo;
    const dims: [3]usize = .{ cells(size[0], cell), cells(size[1], cell), cells(size[2], cell) };
    const heads = try gpa.alloc(std.ArrayList(u32), dims[0] * dims[1] * dims[2]);

    defer {
        for (heads) |*h| h.deinit(gpa);
        gpa.free(heads);
    }

    for (heads) |*h| h.* = .empty;

    for (tris, 0..) |t, i| {
        const b = t.a + t.e1;
        const c = t.a + t.e2;
        const a0 = cellOf(@min(t.a, @min(b, c)) - lo, dims, cell);
        const a1 = cellOf(@max(t.a, @max(b, c)) - lo, dims, cell);

        for (a0[0]..a1[0] + 1) |x| for (a0[1]..a1[1] + 1) |y| for (a0[2]..a1[2] + 1) |z| {
            try heads[cellId(.{ x, y, z }, dims)].append(gpa, @intCast(i));
        };
    }

    const stamp = try gpa.alloc(u32, tri_count);

    defer gpa.free(stamp);

    @memset(stamp, 0);

    var grid: Grid = .{ .tris = tris, .heads = heads, .stamp = stamp, .lo = lo, .size = size, .dims = dims };
    var samples: [rays]V = undefined;

    for (&samples, 0..) |*s, i| {
        const f: f32 = (@as(f32, @floatFromInt(i)) + 0.5) / rays;
        const r = @sqrt(f);
        const phi = @as(f32, @floatFromInt(i)) * 2.39996323;

        s.* = .{ r * @cos(phi), r * @sin(phi), @sqrt(@max(1 - f, 0)) };
    }

    for (0..n) |i| {
        const p = vec(m.vertices, i);
        const nn = normalize(vec(m.normals, i));
        const o = p + nn * @as(V, @splat(0.01));
        const up: V = if (@abs(nn[1]) < 0.9) .{ 0, 1, 0 } else .{ 1, 0, 0 };
        const tx = normalize(cross(up, nn));
        const ty = cross(nn, tx);
        var blocked: f32 = 0;

        for (samples) |s| {
            const d = tx * @as(V, @splat(s[0])) + ty * @as(V, @splat(s[1])) + nn * @as(V, @splat(s[2]));
            var best = grid.cast(o, d, reach);
            var weight: f32 = 1;

            if (d[1] < -0.01) {
                const g = (o[1] - lo[1]) / -d[1];

                if (g < best) {
                    best = g;
                    weight = ground_weight;
                }
            }

            if (best < reach) {
                const f = best / reach;

                blocked += (1 - f * f) * weight;
            }
        }

        const vis = std.math.clamp(1 - blocked / rays, 0, 1);
        var grime: f32 = 0;

        if (@abs(nn[1]) < 0.6) {
            const h = p[1] - lo[1];
            const base = 1 - std.math.clamp(h / splash, 0, 1);
            const above = grid.cast(o, .{ 0, 1, 0 }, streak_reach);
            const streak = if (above < streak_reach) (1 - above / streak_reach) * 0.9 else 0;

            grime = @max(base * base, streak);
        }

        const ao4: u8 = @intFromFloat(@round(vis * 15));
        const grime4: u8 = @intFromFloat(@round(std.math.clamp(grime, 0, 1) * 15));

        out[i] = (ao4 << 4) | grime4;
    }
}

fn cells(span: f32, step: f32) usize {
    return @max(1, @as(usize, @intFromFloat(@ceil(span / step))));
}

fn cellId(c: [3]usize, dims: [3]usize) usize {
    return (c[2] * dims[1] + c[1]) * dims[0] + c[0];
}

fn cellOf(p: V, dims: [3]usize, step: f32) [3]usize {
    var out: [3]usize = undefined;
    const a: [3]f32 = p;

    for (0..3) |k| {
        const c = @floor(a[k] / step);

        out[k] = if (c < 0) 0 else @min(@as(usize, @intFromFloat(c)), dims[k] - 1);
    }

    return out;
}
