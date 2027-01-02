const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const battlesea = @import("battlesea.zig");
const lava = @import("lava.zig");
const isleforest = @import("isleforest.zig");
const isletown = @import("isletown.zig");
const isleplan = @import("isleplan.zig");
const isleshade = @import("isleshade.zig");
const isleturf = @import("isleturf.zig");
const ridgeline = @import("ridgeline.zig");
const terrainlib = @import("terrainlib.zig");

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;

const cells = 32;
const row = cells + 1;
const plane_n = row * row;
const vertex_n = plane_n + 4 * row;
const face_n = cells * cells * 2 + 4 * cells * 2;
const level_n = 5;
const finest: f32 = 4 * cells;
const tolerance_px: f32 = 1.3;
const slack: f32 = 0.15;
const useless: f32 = 0.04;
const cell_px: f32 = if (assets.mobile) 13 else 9;
const rough_px: f32 = 5;
const hidden_bed: f32 = 5.5;
const detail_reach: f32 = 90;
const near_span: f32 = if (assets.mobile) 380 else 250;

const Vertex = extern struct { x: f32, y: f32, z: f32, n: [4]i16 };

const Node = struct {
    mesh: rl.Mesh = std.mem.zeroes(rl.Mesh),
    low: f32 = 0,
    high: f32 = 0,
    err: f32 = 0,
    split: bool = false,
};

const base = blk: {
    var at: [level_n + 1]usize = undefined;
    var n: usize = 0;

    for (0..level_n) |k| {
        at[k] = n;
        n += across(k) * across(k);
    }

    at[level_n] = n;

    break :blk at;
};

var nodes: []Node = &.{};
var index_buffer: c_uint = 0;
var sentinel: [1]u16 = .{0};
var no_buffers: [16]c_uint = @splat(0);
var ocean: ?rl.Mesh = null;
var inland: ?rl.Mesh = null;
var falling: ?rl.Mesh = null;

pub var drawn: u32 = 0;
pub var triangles: u64 = 0;
pub var hist: [level_n]u32 = @splat(0);
pub var built_ms: f64 = 0;

fn across(level: usize) usize {
    return @as(usize, 32) >> @intCast(level);
}

fn width(level: usize) f32 {
    return finest * @as(f32, @floatFromInt(@as(usize, 1) << @intCast(level)));
}

pub fn map() *const battle.Map {
    return battle.current().?;
}

pub fn active() bool {
    return battle.current() != null;
}

fn corner(level: usize, i: usize, j: usize) [2]f32 {
    const w = width(level);

    return .{ @as(f32, @floatFromInt(i)) * w - battle.half, @as(f32, @floatFromInt(j)) * w - battle.half };
}

fn facet(a: f32, b: f32, c: f32, d: f32, fx: f32, fz: f32) f32 {
    if (fz > fx) return a + (c - a) * fz + (d - c) * fx;

    return a + (b - a) * fx + (d - b) * fz;
}

fn shape(island: *const battle.Map, level: usize, i: usize, j: usize, node: *Node, out: []Vertex) void {
    const at = corner(level, i, j);
    const step = width(level) / cells;

    node.low = std.math.floatMax(f32);
    node.high = -std.math.floatMax(f32);

    for (0..row) |v| {
        const z = at[1] + @as(f32, @floatFromInt(v)) * step;

        for (0..row) |u| {
            const x = at[0] + @as(f32, @floatFromInt(u)) * step;
            const y = island.height(x, z);
            const e: f32 = 4;
            const n = (Vec3{
                .x = island.height(x - e, z) - island.height(x + e, z),
                .y = 2 * e,
                .z = island.height(x, z - e) - island.height(x, z + e),
            }).normalize();

            node.low = @min(node.low, y);
            node.high = @max(node.high, y);
            out[v * row + u] = .{ .x = x, .y = y, .z = z, .n = .{ snorm(n.x), snorm(n.y), snorm(n.z), 0 } };
        }
    }

    if (level == 0) return footing(out);

    const sub = @as(usize, 1) << @intCast(level);
    const part = 1 / @as(f32, @floatFromInt(sub));
    var worst: f32 = 0;

    for (0..cells) |v| {
        for (0..cells) |u| {
            const a = out[v * row + u];
            const b = out[v * row + u + 1].y;
            const c = out[(v + 1) * row + u].y;
            const d = out[(v + 1) * row + u + 1].y;

            for (0..sub + 1) |q| {
                for (0..sub + 1) |p| {
                    const fx = @as(f32, @floatFromInt(p)) * part;
                    const fz = @as(f32, @floatFromInt(q)) * part;
                    const real = island.height(a.x + fx * step, a.z + fz * step);

                    worst = @max(worst, @abs(real - facet(a.y, b, c, d, fx, fz)));
                    node.low = @min(node.low, real);
                    node.high = @max(node.high, real);
                }
            }
        }
    }

    node.err = if (node.high < island.sea_level - 7) worst * 0.12 else worst;
}

fn footing(out: []const Vertex) void {
    const block = 8;

    for (0..cells / block) |b| {
        for (0..cells / block) |a| {
            var low: f32 = std.math.floatMax(f32);

            for (0..block + 1) |v| {
                for (0..block + 1) |u| low = @min(low, out[(b * block + v) * row + a * block + u].y);
            }

            const middle = out[(b * block + block / 2) * row + a * block + block / 2];

            ridgeline.settle(middle.x, middle.z, low);
        }
    }
}

fn snorm(v: f32) i16 {
    return @intFromFloat(std.math.clamp(v, -1, 1) * 32767);
}

fn hemDepth(level: usize, parent_err: f32) f32 {
    return 0.5 + 0.12 * width(level) / cells + 2 * parent_err;
}

fn hem(level: usize, parent_err: f32, out: []Vertex) void {
    const drop = hemDepth(level, parent_err);

    for (0..row) |k| {
        const rims = [4]usize{ k, k * row + cells, cells * row + k, k * row };

        for (rims, 0..) |from, side| {
            var p = out[from];

            p.y -= drop;
            out[plane_n + side * row + k] = p;
        }
    }
}

fn faces() void {
    var list: [face_n * 3]u16 = undefined;
    var n: usize = 0;
    const put = struct {
        fn tri(l: []u16, m: *usize, a: usize, b: usize, c: usize) void {
            l[m.*] = @intCast(a);
            l[m.* + 1] = @intCast(b);
            l[m.* + 2] = @intCast(c);
            m.* += 3;
        }
    }.tri;

    for (0..cells) |v| {
        for (0..cells) |u| {
            const a = v * row + u;

            put(&list, &n, a, a + row, a + row + 1);
            put(&list, &n, a, a + row + 1, a + 1);
        }
    }

    for (0..cells) |k| {
        const rims = [4][2]usize{
            .{ k, k + 1 },
            .{ k * row + cells, (k + 1) * row + cells },
            .{ cells * row + k, cells * row + k + 1 },
            .{ k * row, (k + 1) * row },
        };

        for (rims, 0..) |rim, side| {
            const p = plane_n + side * row + k;

            if (side == 0 or side == 1) {
                put(&list, &n, rim[0], rim[1], p + 1);
                put(&list, &n, rim[0], p + 1, p);
            } else {
                put(&list, &n, rim[1], rim[0], p);
                put(&list, &n, rim[1], p, p + 1);
            }
        }
    }

    index_buffer = rlgl.rlLoadVertexBufferElement(&list, @sizeOf(@TypeOf(list)), false);
}

fn upload(node: *Node, vertices: []const Vertex) void {
    var m = std.mem.zeroes(rl.Mesh);

    m.vaoId = rlgl.rlLoadVertexArray();
    _ = rlgl.rlEnableVertexArray(m.vaoId);

    const buffer = rlgl.rlLoadVertexBuffer(vertices.ptr, @intCast(vertices.len * @sizeOf(Vertex)), false);

    rlgl.rlSetVertexAttribute(0, 3, rlgl.RL_FLOAT, false, @sizeOf(Vertex), 0);
    rlgl.rlEnableVertexAttribute(0);
    rlgl.rlSetVertexAttribute(2, 3, 0x1402, true, @sizeOf(Vertex), 12);
    rlgl.rlEnableVertexAttribute(2);
    rlgl.rlEnableVertexBufferElement(index_buffer);
    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();

    m.vertexCount = @intCast(vertices.len);
    m.triangleCount = face_n;
    m.indices = &sentinel;
    m.vboId = &no_buffers;
    no_buffers = @splat(0);
    node.mesh = m;
    buffers.append(std.heap.page_allocator, buffer) catch {};
}

var buffers: std.ArrayList(c_uint) = .empty;

const Crew = struct {
    land: *const battle.Map,
    level: usize,
    from: usize,
    to: usize,
    store: []Vertex,
    next: std.atomic.Value(usize),

    fn work(crew: *Crew) void {
        while (true) {
            const k = crew.next.fetchAdd(1, .monotonic);

            if (k >= crew.to) return;

            const n = across(crew.level);
            const slot = k - crew.from;

            shape(crew.land, crew.level, k % n, k / n, &nodes[base[crew.level] + k], crew.store[slot * vertex_n ..][0..vertex_n]);
        }
    }

    fn run(crew: *Crew) void {
        const cpus = std.Thread.getCpuCount() catch 1;
        var hands: [7]?std.Thread = @splat(null);

        for (hands[0..@min(hands.len, cpus -| 1)]) |*hand| hand.* = std.Thread.spawn(.{}, work, .{crew}) catch null;

        crew.work();

        for (hands) |hand| {
            if (hand) |t| t.join();
        }
    }
};

fn parentOf(level: usize, k: usize) usize {
    const n = across(level);

    return base[level + 1] + (k / n / 2) * across(level + 1) + (k % n) / 2;
}

pub fn load() void {
    unload();
    ridgeline.reset();

    const started = rl.GetTime();
    const gpa = std.heap.page_allocator;
    const batch = 64;
    const store = gpa.alloc(Vertex, batch * vertex_n) catch return;

    defer gpa.free(store);

    nodes = gpa.alloc(Node, base[level_n]) catch return;
    @memset(nodes, .{});
    faces();

    var level: usize = level_n;

    while (level > 0) {
        level -= 1;

        const count = across(level) * across(level);
        var from: usize = 0;

        while (from < count) : (from += batch) {
            var crew: Crew = .{ .land = map(), .level = level, .from = from, .to = @min(count, from + batch), .store = store, .next = .init(from) };

            crew.run();

            for (from..crew.to) |k| {
                const node = &nodes[base[level] + k];
                const above = if (level + 1 < level_n) nodes[parentOf(level, k)].err else node.err;

                if (level + 1 < level_n and (above < useless or nodes[parentOf(level, k)].mesh.vaoId == 0)) continue;

                const sheet = store[(k - from) * vertex_n ..][0..vertex_n];

                hem(level, above, sheet);
                upload(node, sheet);
            }
        }
    }

    isletown.load();
    built_ms = (rl.GetTime() - started) * 1000;
    std.debug.print("big ground {d:.0} ms, {d} meshes, {d:.1} MB\n", .{ built_ms, buffers.items.len, @as(f32, @floatFromInt(buffers.items.len * vertex_n * @sizeOf(Vertex))) / 1048576 });
}

fn discard(m: rl.Mesh) void {
    var gone = m;

    gone.indices = null;
    rl.UnloadMesh(gone);
}

pub fn unload() void {
    if (nodes.len > 0) terrainlib.unload();

    std.heap.page_allocator.free(growth);
    growth = &.{};
    std.heap.page_allocator.free(chart);
    chart = &.{};

    isleplan.reset();
    isletown.unload();
    lava.unload();
    isleturf.unload();
    isleforest.unload();
    @import("flora.zig").unload();
    @import("blades.zig").unload();

    for (nodes) |node| {
        if (node.mesh.vaoId != 0) rlgl.rlUnloadVertexArray(node.mesh.vaoId);
    }

    for (buffers.items) |b| rlgl.rlUnloadVertexBuffer(b);

    buffers.clearAndFree(std.heap.page_allocator);

    if (nodes.len > 0) std.heap.page_allocator.free(nodes);

    nodes = &.{};

    if (index_buffer != 0) rlgl.rlUnloadVertexBuffer(index_buffer);

    index_buffer = 0;

    if (ocean) |m| discard(m);
    if (inland) |m| discard(m);
    if (falling) |m| discard(m);

    ocean = null;
    falling = null;
    inland = null;
}

const Pick = struct { gap: f32, node: *Node, level: u8, index: u16 };

// Set only for the near static sun map. The broad ground bake and dynamic
// shadows use different projections and keep their original selection.
pub var caster_clip: ?rl.Matrix = null;

pub fn outsideCaster(min: anytype, max: anytype, pad: f32) bool {
    const light = caster_clip orelse return false;
    return @import("shadowbounds.zig").outside(min, max, light, pad);
}

fn less(_: void, a: Pick, b: Pick) bool {
    return a.gap < b.gap;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (nodes.len == 0 or r.skip) return;

    const island = map();

    const shadow = r.phase == .shadow;

    if (!shadow) ridgeline.look(eye);

    const whole = shadow and shade_span >= 2 * island.paint_half;

    isletown.draw(r, eye, whole);

    if (whole) return drawBake(r);

    var selected: [base[level_n]]bool = @splat(false);
    var list: [420]Pick = undefined;
    var n: usize = 0;
    var stack: [160][3]u16 = undefined;
    var top: usize = 0;
    const steep = assets.mobile and lava.active();
    const limit = (if (steep) 3 else tolerance_px * island.look.facets) * gfx.pixelAngle();
    const cell_now: f32 = if (steep) 16 else cell_px;
    const rough_now: f32 = if (steep) 14 else rough_px * island.look.facets;

    for (0..across(level_n - 1)) |j| {
        for (0..across(level_n - 1)) |i| {
            stack[top] = .{ level_n - 1, @intCast(i), @intCast(j) };
            top += 1;
        }
    }

    while (top > 0) {
        top -= 1;

        const level: usize = stack[top][0];
        const i: usize = stack[top][1];
        const j: usize = stack[top][2];
        const node = &nodes[base[level] + j * across(level) + i];

        if (node.mesh.vaoId == 0) continue;

        const at = corner(level, i, j);
        const w = width(level);
        const bounds: rl.BoundingBox = .{ .min = .{ .x = at[0], .y = node.low, .z = at[1] }, .max = .{ .x = at[0] + w, .y = node.high, .z = at[1] + w } };
        const dx = @max(0, at[0] - eye.x, eye.x - at[0] - w);
        const dy = @max(0, node.low - eye.y, eye.y - node.high);
        const dz = @max(0, at[1] - eye.z, eye.z - at[1] - w);
        const gap = @sqrt(dx * dx + dy * dy + dz * dz);

        if (shadow) {
            if (gap > shade_span) continue;
        } else if (!gfx.boxVisible(bounds) or ridgeline.hides(bounds)) continue;

        if (!shadow and eye.y > island.sea_level and node.high < island.sea_level - hidden_bed) continue;

        const need = node.err > @max(gap, 1) * limit * if (node.split) 1 - slack else 1 + slack;
        const pixel = @max(gap + w * 0.25, 1) * gfx.pixelAngle();
        const dense = w / (2 * cells) < cell_now * pixel * (if (node.split) 1 - slack else 1) and node.err < rough_now * pixel;
        const deeper = level > 0 and node.err >= useless and ((need and !dense) or (shadow and level > 1));

        if (!shadow) node.split = deeper;

        if (deeper and top + 4 <= stack.len) {
            for ([4][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } }) |c| {
                stack[top] = .{ @intCast(level - 1), @intCast(i * 2 + c[0]), @intCast(j * 2 + c[1]) };
                top += 1;
            }

            continue;
        }

        if (shadow and caster_clip != null) {
            // Only test the selected mesh. Its skirt drops below node.low,
            // and descendant skirts can have a different depth.
            const above = if (level + 1 < level_n) nodes[parentOf(level, j * across(level) + i)].err else node.err;
            var low = bounds.min;
            low.y -= hemDepth(level, above);
            if (outsideCaster(low, bounds.max, 0)) continue;
        }

        if (n == list.len) continue;

        const index = j * across(level) + i;
        if (!shadow) selected[base[level] + index] = true;
        list[n] = .{ .gap = gap, .node = node, .level = @intCast(level), .index = @intCast(index) };
        n += 1;
    }

    if (shadow) {
        for (list[0..n]) |p| r.draw(p.node.mesh, identity, true);

        return;
    }

    std.mem.sort(Pick, list[0..n], {}, less);

    drawn = @intCast(n);
    triangles = 0;
    hist = @splat(0);
    r.beginWorldBatch();

    for (list[0..n]) |p| {
        hist[p.level] += 1;
        // faces() writes the complete surface first. Integer-metre tile
        // origins and spacing make shared samples identical across an edge.
        // Preserve the original mesh for shadows, bakes and later LOD choices.
        var mesh = p.node.mesh;
        const level: usize = p.level;
        if (@import("terrainseams.zig").surrounded(selected[base[level]..base[level + 1]], across(level), p.index)) {
            mesh.triangleCount = cells * cells * 2;
        }
        triangles += @intCast(mesh.triangleCount);
        r.drawTerrain(mesh, identity, true, p.node.low, true, false, false, p.gap < detail_reach);
    }

    r.endWorldBatch();
    lava.draw(r, eye);
}

pub var relight = false;
pub var window: ?[4]f32 = null;

pub fn drawBake(r: *gfx.Renderer) void {
    for (0..across(level_n - 1)) |j| {
        for (0..across(level_n - 1)) |i| bakeCell(r, level_n - 1, i, j);
    }
}

pub fn overhead(view: anytype) @TypeOf(view) {
    var v = view;

    v.eye = .{};
    shade_span = 2 * map().paint_half;

    return v;
}

fn bakeCell(r: *gfx.Renderer, level: usize, i: usize, j: usize) void {
    const node = &nodes[base[level] + j * across(level) + i];
    const at = corner(level, i, j);
    const w = width(level);
    const reach = map().paint_half;

    if (node.mesh.vaoId == 0 or at[0] > reach or at[1] > reach or at[0] + w < -reach or at[1] + w < -reach) return;
    if (window) |v| if (at[0] > v[2] or at[1] > v[3] or at[0] + w < v[0] or at[1] + w < v[1]) return;

    if (level > 0 and node.err >= useless) {
        for ([4][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } }) |c| bakeCell(r, level - 1, i * 2 + c[0], j * 2 + c[1]);

        return;
    }

    r.drawTerrain(node.mesh, identity, true, node.low, true, false, false, true);
}

pub fn drawPage(r: *gfx.Renderer, lo: [2]f32, hi: [2]f32, distance: f32) void {
    for (0..across(level_n - 1)) |j| {
        for (0..across(level_n - 1)) |i| pageCell(r, level_n - 1, i, j, lo, hi, distance);
    }
}

fn pageCell(r: *gfx.Renderer, level: usize, i: usize, j: usize, lo: [2]f32, hi: [2]f32, distance: f32) void {
    const node = &nodes[base[level] + j * across(level) + i];
    const at = corner(level, i, j);
    const w = width(level);

    if (node.mesh.vaoId == 0 or at[0] > hi[0] or at[1] > hi[1] or at[0] + w < lo[0] or at[1] + w < lo[1]) return;

    if (level > 0 and node.err >= useless) {
        for ([4][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } }) |c| pageCell(r, level - 1, i * 2 + c[0], j * 2 + c[1], lo, hi, distance);

        return;
    }

    r.drawPage(node.mesh, distance);
}

const rings = 26;
const spokes = 48;
pub const horizon: f32 = 42000;

fn buildOcean() rl.Mesh {
    const gpa = std.heap.c_allocator;
    var m = std.mem.zeroes(rl.Mesh);
    const count = rings * spokes + 1;
    const v = gpa.alloc(f32, count * 3) catch @panic("ocean");
    const n = gpa.alloc(f32, count * 3) catch @panic("ocean");
    const idx = gpa.alloc(u16, (spokes + (rings - 1) * spokes * 2) * 3) catch @panic("ocean");

    defer {
        gpa.free(v);
        gpa.free(n);
        gpa.free(idx);
    }

    v[0..3].* = .{ 0, 0, 0 };

    for (0..count) |k| n[k * 3 ..][0..3].* = .{ 0, 1, 0 };

    for (0..rings) |k| {
        const t = @as(f32, @floatFromInt(k)) / (rings - 1);
        const radius = 24 * std.math.pow(f32, horizon / 24, t);

        for (0..spokes) |s| {
            const a = @as(f32, @floatFromInt(s)) * std.math.tau / spokes;

            v[(1 + k * spokes + s) * 3 ..][0..3].* = .{ @cos(a) * radius, 0, @sin(a) * radius };
        }
    }

    var at: usize = 0;

    for (0..spokes) |s| {
        const e = (s + 1) % spokes;

        idx[at..][0..3].* = .{ 0, @intCast(1 + e), @intCast(1 + s) };
        at += 3;

        for (0..rings - 1) |k| {
            const a: u16 = @intCast(1 + k * spokes + s);
            const b: u16 = @intCast(1 + k * spokes + e);

            idx[at..][0..6].* = .{ a, b, a + spokes, b, b + spokes, a + spokes };
            at += 6;
        }
    }

    m.vertexCount = count;
    m.triangleCount = @intCast(idx.len / 3);
    m.vertices = v.ptr;
    m.normals = n.ptr;
    m.indices = idx.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.indices = &sentinel;

    return m;
}

fn drawOcean(r: *gfx.Renderer, eye: Vec3) void {
    if (ocean == null) ocean = buildOcean();

    var m = identity;

    m.m12 = eye.x;
    m.m13 = map().sea_level;
    m.m14 = eye.z;
    r.drawOpenSea(ocean.?, m);
}

const lake_spokes = 64;

fn buildLakes(island: *const battle.Map) rl.Mesh {
    const gpa = std.heap.c_allocator;
    const row_n = lake_spokes + 1;
    const v = gpa.alloc(f32, island.lakes.len * row_n * 3) catch @panic("lakes");
    const n = gpa.alloc(f32, v.len) catch @panic("lakes");
    const idx = gpa.alloc(u16, island.lakes.len * lake_spokes * 3) catch @panic("lakes");

    defer {
        gpa.free(v);
        gpa.free(n);
        gpa.free(idx);
    }

    for (island.lakes, 0..) |lake, k| {
        const first = k * row_n;

        v[first * 3 ..][0..3].* = .{ lake.x, lake.y, lake.z };
        n[first * 3 ..][0..3].* = .{ 0, 1, 0 };

        for (0..lake_spokes) |s| {
            const a = @as(f32, @floatFromInt(s)) * std.math.tau / lake_spokes;
            var out: f32 = 0;

            while (out < lake.r and island.height(lake.x + @cos(a) * out, lake.z + @sin(a) * out) < lake.y) out += 0.5;

            const p = first + 1 + s;

            v[p * 3 ..][0..3].* = .{ lake.x + @cos(a) * (out + 0.6), lake.y, lake.z + @sin(a) * (out + 0.6) };
            n[p * 3 ..][0..3].* = .{ 0, 1, 0 };
            idx[(k * lake_spokes + s) * 3 ..][0..3].* = .{ @intCast(first), @intCast(first + 1 + (s + 1) % lake_spokes), @intCast(p) };
        }
    }

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(v.len / 3);
    m.triangleCount = @intCast(idx.len / 3);
    m.vertices = v.ptr;
    m.normals = n.ptr;
    m.indices = idx.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.indices = &sentinel;

    return m;
}

const fall_steps = 150;

fn fallPoint(island: *const battle.Map, x: f32, z: f32) struct { n: Vec3, at: Vec3 } {
    const e: f32 = 5;
    const n = (Vec3{ .x = island.height(x - e, z) - island.height(x + e, z), .y = 2 * e, .z = island.height(x, z - e) - island.height(x, z + e) }).normalize();

    return .{ .n = n, .at = (Vec3{ .x = x, .y = island.height(x, z), .z = z }).add(n.scale(1.5)) };
}

pub fn fallPath(island: *const battle.Map, fall: battle.Fall, out: *[fall_steps]Vec3) usize {
    var x = fall.x;
    var z = fall.z;
    var way: Vec3 = .{};
    var n: usize = 0;

    while (n < fall_steps) {
        const p = fallPoint(island, x, z);
        const down: Vec3 = .{ .x = p.n.x, .z = p.n.z };

        way = way.scale(0.55).add(down).normalize();
        out[n] = p.at;
        n += 1;

        if (island.height(x, z) < island.sea_level - 0.6 or island.roadGap(x, z) < 7) break;

        x += way.x * 2.5;
        z += way.z * 2.5;
    }

    return n;
}

fn buildFalls(island: *const battle.Map) rl.Mesh {
    const gpa = std.heap.c_allocator;
    const most = island.falls.len * fall_steps;
    const v = gpa.alloc(f32, most * 6) catch @panic("falls");
    const n = gpa.alloc(f32, most * 6) catch @panic("falls");
    const idx = gpa.alloc(u16, most * 6) catch @panic("falls");
    var points: usize = 0;
    var corners: usize = 0;

    defer {
        gpa.free(v);
        gpa.free(n);
        gpa.free(idx);
    }

    for (island.falls) |fall| {
        var path: [fall_steps]Vec3 = undefined;
        const count = fallPath(island, fall, &path);

        for (path[0..count], 0..) |p, k| {
            const next = path[@min(k + 1, count - 1)];
            const last = path[k -| 1];
            const run = (Vec3{ .x = next.x - last.x, .z = next.z - last.z }).normalize();
            const t = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(count));
            const wide = fall.wide * (0.55 + 0.45 * @min(1, t * 3) + 0.5 * t * t);
            const side: Vec3 = .{ .x = -run.z * wide / 2, .z = run.x * wide / 2 };
            const fade = 1 + 3 * @min(1, @min(t * 9, (1 - t) * 7));

            for ([2]f32{ -1, 1 }, 0..) |hand, c| {
                const q = p.add(side.scale(hand));

                v[(points + c) * 3 ..][0..3].* = .{ q.x, @max(q.y, island.sea_level + 0.05), q.z };
                n[(points + c) * 3 ..][0..3].* = .{ hand, 0, fade };
            }

            if (k > 0) {
                const a: u16 = @intCast(points - 2);

                idx[corners..][0..6].* = .{ a, a + 1, a + 2, a + 1, a + 3, a + 2 };
                corners += 6;
            }

            points += 2;
        }
    }

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(points);
    m.triangleCount = @intCast(corners / 3);
    m.vertices = v.ptr;
    m.normals = n.ptr;
    m.indices = idx.ptr;
    rl.UploadMesh(&m, false);
    m.vertices = null;
    m.normals = null;
    m.indices = &sentinel;

    return m;
}

pub fn drawLakes(r: *gfx.Renderer) void {
    const island = map();

    if (island.falls.len > 0) {
        if (falling == null) falling = buildFalls(island);

        r.drawOpenSea(falling.?, identity);
    }

    if (island.lakes.len == 0) return;
    if (inland == null) inland = buildLakes(island);

    r.drawOpenSea(inland.?, identity);
}

// The finest tiles keep their true sampled bounds even when a coarser
// mesh is drawn. Inspect at most nine, without rebuilding a coastline mask.
// Island has no elevated lakes. Unknown bounds conservatively keep the copy.
pub fn nearSea(eye: Vec3) bool {
    if (nodes.len == 0 or shared.terrain.current != .battle_island) return true;
    const extent = battle.half - finest;
    if (@abs(eye.x) >= extent or @abs(eye.z) >= extent) return true;
    const x: usize = @intFromFloat((eye.x + battle.half) / finest);
    const z: usize = @intFromFloat((eye.z + battle.half) / finest);
    const wet_limit = map().sea_level + 0.5;
    const n = across(0);
    for (z -| 1..@min(n, z + 2)) |j| {
        for (x -| 1..@min(n, x + 2)) |i| {
            if (nodes[j * n + i].low <= wet_limit) return true;
        }
    }
    return false;
}

pub fn backdrop(r: *gfx.Renderer, eye: Vec3, sky: bool, sea: bool) void {
    const above = battlesea.murk == null;

    if (sea) {
        r.setSea(true);
        r.blend(true);
        rlgl.rlDisableBackfaceCulling();
        if (!above) rlgl.rlDisableDepthMask();
        drawOcean(r, eye);
        drawLakes(r);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthMask();
        rlgl.rlEnableBackfaceCulling();
        r.blend(false);
        r.setSea(false);
    }

    if (sky and above) r.drawSky();
}

pub fn clip(eye: Vec3) [2]f32 {
    const island = map();
    const over = eye.y - @max(island.height(eye.x, eye.z), island.sea_level);

    return .{ 0.1 + 0.5 * shared.terrain.smooth(15, 90, over), horizon * 1.05 };
}

pub fn peak() f32 {
    var high: f32 = 0;

    for (nodes[@min(nodes.len, base[level_n - 1])..]) |n| high = @max(high, n.high);

    return if (std.math.isFinite(high)) high else 0;
}

pub const Growth = enum(u8) { bare, stony, lawn, wood, worn, straw, cinder };

const growth_n = 2048;

var growth: []u8 = &.{};

pub const chart_n = 256;

var chart: []u8 = &.{};

pub fn chartAt(x: f32, z: f32) u8 {
    if (chart.len == 0) return 0;

    const per = chart_n / (2 * map().paint_half);
    const i: i32 = @intFromFloat(@floor((x + map().paint_half) * per));
    const j: i32 = @intFromFloat(@floor((z + map().paint_half) * per));

    if (i < 0 or j < 0 or i >= chart_n or j >= chart_n) return 0;

    return chart[@as(usize, @intCast(j)) * chart_n + @as(usize, @intCast(i))];
}

pub fn chartPixels() []const u8 {
    return chart;
}

pub fn landNear(x: f32, z: f32, reach: f32) bool {
    if (chart.len == 0) return true;

    const pace = 2 * map().paint_half / chart_n;
    const n: i32 = @intFromFloat(@ceil(reach / pace));
    var j = -n;

    while (j <= n) : (j += 1) {
        var i = -n;

        while (i <= n) : (i += 1) {
            if (chartAt(x + @as(f32, @floatFromInt(i)) * pace, z + @as(f32, @floatFromInt(j)) * pace) != 0) return true;
        }
    }

    return false;
}

pub fn growthAt(x: f32, z: f32) Growth {
    if (growth.len == 0) return .bare;

    const half = map().paint_half;
    const u = (x + half) / (2 * half) * growth_n;
    const v = (z + half) / (2 * half) * growth_n;

    if (u < 0 or v < 0 or u >= growth_n or v >= growth_n) return .bare;

    return @fromBackingInt(growth[@as(usize, @intFromFloat(v)) * growth_n + @as(usize, @intFromFloat(u))]);
}

fn growing(island: *const battle.Map, c: [3]u8, x: f32, z: f32) Growth {
    const r: f32 = @floatFromInt(c[0]);
    const g: f32 = @floatFromInt(c[1]);
    const b: f32 = @floatFromInt(c[2]);
    const sat = 1 - @min(r, @min(g, b)) / @max(1, @max(r, @max(g, b)));

    if (sat < 0.17) return if (r + g + b < 262 and island.look.turf != null and island.look.turf.?.cinders) .cinder else .stony;
    const dry_below = if (island.look.turf) |t| t.dry_below else 0.985;

    if (g > r * dry_below) return if (island.wooded(x, z) > 0.3) .wood else .lawn;
    if (r * dry_below >= g and g > b) return if (if (dry_below > 1) g < r * 0.97 else sat > 0.5 or r + g + b < 380) .worn else .straw;

    return .bare;
}

pub fn paintMap() ?struct { pixels: []u8, n: usize, extent: f32 } {
    const n = growth_n;
    const coarse = n / chart_n;
    const started = rl.GetTime();
    const out = std.heap.page_allocator.alloc(u8, n * n * 4) catch return null;
    const Paint = struct {
        var next: std.atomic.Value(usize) = .init(0);
        var target: []u8 = undefined;
        var island: *const battle.Map = undefined;

        fn work() void {
            const texel = island.paint_half * 2 / @as(f32, n);

            while (true) {
                const j = next.fetchAdd(1, .monotonic);

                if (j >= n) return;

                const z = (@as(f32, @floatFromInt(j)) + 0.5) * texel - island.paint_half;

                for (0..n) |i| {
                    const x = (@as(f32, @floatFromInt(i)) + 0.5) * texel - island.paint_half;
                    const c = island.ground(x, z);

                    const edge = shore(island, x, z);

                    target[(j * n + i) * 4 ..][0..4].* = .{ c[0], c[1], c[2], edge };

                    if (growth.len > 0) growth[j * n + i] = @backingInt(if (edge > 74) Growth.bare else growing(island, c, x, z));

                    if (chart.len > 0 and i % coarse == coarse / 2 and j % coarse == coarse / 2) chart[j / coarse * chart_n + i / coarse] = isleplan.outline(x, z, coarse * texel);
                }
            }
        }
    };

    if (growth.len == 0 and map().look.turf != null) growth = std.heap.page_allocator.alloc(u8, n * n) catch &.{};

    if (chart.len == 0) chart = std.heap.page_allocator.alloc(u8, chart_n * chart_n) catch &.{};

    Paint.target = out;
    Paint.island = map();
    Paint.next.store(0, .monotonic);

    const cpus = std.Thread.getCpuCount() catch 1;
    var hands: [7]?std.Thread = @splat(null);

    for (hands[0..@min(hands.len, cpus -| 1)]) |*hand| hand.* = std.Thread.spawn(.{}, Paint.work, .{}) catch null;

    Paint.work();

    for (hands) |hand| {
        if (hand) |t| t.join();
    }

    isleshade.settle(out, n, map().paint_half);
    std.debug.print("big ground paint {d:.0} ms\n", .{(rl.GetTime() - started) * 1000});

    return .{ .pixels = out, .n = n, .extent = map().paint_half };
}

fn shore(island: *const battle.Map, x: f32, z: f32) u8 {
    const level = if (island.waterLevel) |at| at(x, z) else island.sea_level;
    const h = island.height(x, z) - level;
    const off = -h * 4;
    const code = if (off < 6) (off + 4) * 0.08 else 0.8 + (off - 6) / 412.5;

    return @intFromFloat(std.math.clamp(code, 0, 1) * 255 + 0.5);
}

var shade_at: ?Vec3 = null;
var shade_span: f32 = 0;

pub fn resetShade() void {
    shade_at = null;
}

pub fn shadeDue(eye: Vec3) bool {
    if (!active()) return false;

    const at = shade_at orelse return true;
    const island = map();

    if (eye.y - @max(island.height(eye.x, eye.z), island.sea_level) > detail_reach + 20) return false;

    const dx = eye.x - at.x;
    const dz = eye.z - at.z;

    return dx * dx + dz * dz > near_span * near_span * 0.02;
}

pub fn shadeArea(eye: Vec3) struct { focus: Vec3, span: f32 } {
    shade_at = eye;
    shade_span = near_span;

    return .{ .focus = .{ .x = eye.x, .z = eye.z }, .span = shade_span };
}

pub fn shadeSpan() f32 {
    return shade_span;
}

pub fn dress() void {
    const current = battle.current() orelse return;
    const g = current.look.ground orelse return;

    if (g.snow_is_sand) terrainlib.pick[3] = terrainlib.pick[2];
    if (!g.scree) terrainlib.scree[0] = 0;
    if (g.grass_contrast) |k| terrainlib.means[1][3] = k;

    terrainlib.look = g.look;
    terrainlib.normal = g.normal;
    terrainlib.pave = g.pave;
}

const identity: rl.Matrix = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1 };
