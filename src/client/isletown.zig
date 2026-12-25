const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const matlib = @import("matlib.zig");

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;
const parts = shared.maps.battle_parts;
const Part = parts.Part;
const identity = @import("mesh.zig").identity;

const cell: f32 = 48;
const across = 48;
const tier_n = 4;
const reach: [tier_n]f32 = if (assets.mobile) .{ 132, 54, 34, 2600 } else .{ 180, 80, 50, 2600 };
const max_corner = 65000;

const Tier = enum(u8) { shell, fine, inner, far };
const Corner = extern struct { x: f32, y: f32, z: f32, n: [4]i8, c: [4]u8 };
const Sheet = struct { mesh: rl.Mesh, box: rl.BoundingBox, tier: Tier, x: f32, z: f32 };
const Pick = struct { gap: f32, sheet: *const Sheet };

const gpa = std.heap.page_allocator;

var sheets: std.ArrayList(Sheet) = .empty;
var buffers: std.ArrayList(c_uint) = .empty;
var corners: std.ArrayList(Corner) = .empty;
var faces: std.ArrayList(u16) = .empty;
var sentinel: [1]u16 = .{0};
var no_buffers: [16]c_uint = @splat(0);
var kin: []const Part = &.{};
var rooms: []const parts.Room = &.{};

pub var drawn: u32 = 0;
pub var triangles: u64 = 0;

fn layer(m: parts.Mat) u8 {
    return switch (m) {
        .plaster => 1,
        .stucco => 30,
        .stone => 22,
        .trim => 1,
        .screed => 14,
        .wood, .floor => 4,
        .planks => 17,
        .shutter => 6,
        .tile => 33,
        .concrete => 5,
        .metal, .dark => 15,
        .corrugated => 19,
        .canvas => 23,
        .sandbag => 7,
        .paving => 31,
        .log => 29,
    };
}

fn tierOf(p: Part) Tier {
    if (p.far) return .far;
    if (p.inside) return .inner;

    return if (p.fine) .fine else .shell;
}

fn alwaysSeen(p: Part) bool {
    return p.shape == .slope or p.shape == .gable;
}

fn column(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / cell) + across / 2, 0, across - 1));
}

fn keyOf(p: Part, tier: Tier) u32 {
    return @intCast((column((p.min.z + p.max.z) / 2) * across + column((p.min.x + p.max.x) / 2)) * tier_n + @backingInt(tier));
}

const Item = struct { key: u32, part: u32 };

fn earlier(_: void, a: Item, b: Item) bool {
    return if (a.key == b.key) a.part < b.part else a.key < b.key;
}

pub fn load() void {
    unload();

    const started = rl.GetTime();
    const list = parts.list.items;
    const spans = gpa.alloc([4]u32, @as(usize, parts.owner) + 1) catch return;
    var order: std.ArrayList(Item) = .empty;

    defer gpa.free(spans);
    defer order.deinit(gpa);
    @memset(spans, .{ 0, 0, 0, 0 });

    for (list, 0..) |p, i| {
        const s = &spans[p.owner];

        if (s[1] == 0) s[0] = @intCast(i);

        s[1] = @intCast(i + 1);
        order.append(gpa, .{ .key = keyOf(p, tierOf(p)), .part = @intCast(i) }) catch return;

        if (alwaysSeen(p)) order.append(gpa, .{ .key = keyOf(p, .far), .part = @intCast(i) }) catch return;
    }

    for (parts.rooms.items, 0..) |m, i| {
        const s = &spans[m.owner];

        if (s[3] == 0) s[2] = @intCast(i);

        s[3] = @intCast(i + 1);
    }

    std.mem.sort(Item, order.items, {}, earlier);

    var key: u32 = std.math.maxInt(u32);

    for (order.items) |o| {
        if (o.key != key or corners.items.len + 1600 > max_corner) {
            flush(key);
            key = o.key;
        }

        var p = list[o.part];
        const s = spans[p.owner];

        p.far = key % tier_n == @backingInt(Tier.far);
        kin = list[s[0]..s[1]];
        rooms = parts.rooms.items[s[2]..s[3]];
        emit(p);
    }

    flush(key);

    var total: [tier_n]usize = @splat(0);
    var all: usize = 0;

    for (sheets.items) |s| {
        total[@backingInt(s.tier)] += @intCast(s.mesh.triangleCount);
        all += @intCast(s.mesh.triangleCount);
    }

    std.debug.print("island town {d:.0} ms, {d} owners, {d} pieces, {d} meshes, triangles {any}, {d:.1} MB\n", .{ (rl.GetTime() - started) * 1000, parts.owner, list.len, sheets.items.len, total, @as(f32, @floatFromInt(all * (2 * @sizeOf(Corner) + 6))) / 1048576 });
    corners.clearAndFree(gpa);
    faces.clearAndFree(gpa);
}

pub fn unload() void {
    for (sheets.items) |s| rlgl.rlUnloadVertexArray(s.mesh.vaoId);
    for (buffers.items) |b| rlgl.rlUnloadVertexBuffer(b);

    sheets.clearAndFree(gpa);
    buffers.clearAndFree(gpa);
    roof_shader = 0;
}

fn flush(key: u32) void {
    defer corners.clearRetainingCapacity();
    defer faces.clearRetainingCapacity();

    if (faces.items.len == 0) return;

    var m = std.mem.zeroes(rl.Mesh);

    m.vaoId = rlgl.rlLoadVertexArray();
    _ = rlgl.rlEnableVertexArray(m.vaoId);

    const vertex = rlgl.rlLoadVertexBuffer(corners.items.ptr, @intCast(corners.items.len * @sizeOf(Corner)), false);

    rlgl.rlSetVertexAttribute(0, 3, rlgl.RL_FLOAT, false, @sizeOf(Corner), 0);
    rlgl.rlEnableVertexAttribute(0);
    rlgl.rlSetVertexAttribute(2, 3, 0x1400, true, @sizeOf(Corner), 12);
    rlgl.rlEnableVertexAttribute(2);
    rlgl.rlSetVertexAttribute(3, 4, rlgl.RL_UNSIGNED_BYTE, true, @sizeOf(Corner), 16);
    rlgl.rlEnableVertexAttribute(3);

    const index = rlgl.rlLoadVertexBufferElement(faces.items.ptr, @intCast(faces.items.len * 2), false);

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();
    m.vertexCount = @intCast(corners.items.len);
    m.triangleCount = @intCast(faces.items.len / 3);
    m.indices = &sentinel;
    m.vboId = &no_buffers;

    var bounds: rl.BoundingBox = .{ .min = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, .max = .{ .x = -1e9, .y = -1e9, .z = -1e9 } };

    for (corners.items) |c| {
        bounds.min = .{ .x = @min(bounds.min.x, c.x), .y = @min(bounds.min.y, c.y), .z = @min(bounds.min.z, c.z) };
        bounds.max = .{ .x = @max(bounds.max.x, c.x), .y = @max(bounds.max.y, c.y), .z = @max(bounds.max.z, c.z) };
    }

    buffers.append(gpa, vertex) catch {};
    buffers.append(gpa, index) catch {};
    sheets.append(gpa, .{ .mesh = m, .box = bounds, .tier = @fromBackingInt(@intCast(key % tier_n)), .x = place(key / tier_n % across), .z = place(key / tier_n / across) }) catch {};
}

fn place(i: usize) f32 {
    return (@as(f32, @floatFromInt(i)) - across / 2) * cell;
}

fn within(p: Vec3, lo: Vec3, hi: Vec3, e: f32) bool {
    return p.x > lo.x - e and p.x < hi.x + e and p.y > lo.y - e and p.y < hi.y + e and p.z > lo.z - e and p.z < hi.z + e;
}

fn hidden(q: [4]Vec3, n: Vec3, p: Part) bool {
    const out = n.scale(0.012);
    const rank = @backingInt(tierOf(p));

    for (kin) |k| {
        if (k.shape != .box or k.far != p.far) continue;
        if (!p.far and @backingInt(tierOf(k)) > rank) continue;
        if (p.inside and !k.inside) continue;
        if (!within(q[0].add(out), k.min, k.max, 0.004)) continue;

        const all = for (q[1..]) |c| {
            if (!within(c.add(out), k.min, k.max, 0.004)) break false;
        } else true;

        if (all) return true;
    }

    return false;
}

fn shadeAt(c: Vec3, n: Vec3, p: Part) f32 {
    if (p.far) return if (p.mat == .tile) 0.96 else 0.9;

    const probe = c.add(n.scale(0.2));

    for (rooms) |m| {
        if (!within(probe, m.min, m.max, 0.16)) continue;

        return if (n.y > 0.5) 0.66 else 0.56 + 0.18 * std.math.clamp((c.y - m.min.y) / 1.1, 0, 1);
    }

    if (n.y < -0.5) return 0.62;
    if (n.y > 0.5 or p.fine) return 1;

    const over = c.y - battle.current().?.height(c.x + n.x * 0.4, c.z + n.z * 0.4);

    return 0.80 + 0.20 * std.math.clamp(over / 0.8, 0, 1);
}

fn level(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 255));
}

fn soaked(color: [3]f32) [3]f32 {
    if (!shared.maps.desert.rain) return color;

    const pale = shared.terrain.smooth(120, 230, (color[0] + color[1] + color[2]) / 3);
    const k = 1 - 0.5 * pale;

    return .{ color[0] * k, color[1] * k, color[2] * k };
}

fn weathered(c: Vec3) [3]f32 {
    const over = c.y - battle.current().?.height(c.x, c.z);
    const patch = 1 + (shared.terrain.fbm(c.x * 0.13 + c.y * 0.05 + 9, c.z * 0.13 + c.y * 0.17 + 4) - 0.5) * 0.66;
    const damp = 1 - shared.terrain.smooth(0.2, 2.6, over);

    return .{ patch * (1 - 0.06 * damp), patch * (1 - 0.11 * damp), patch * (1 - 0.18 * damp) };
}

fn quad(q: [4]Vec3, n: Vec3, p: Part, tone: f32) void {
    const ceiling = n.y < -0.5 and p.mat == .screed;
    const mat: parts.Mat = if (ceiling) .plaster else p.mat;
    const color = soaked(if (ceiling) .{ 206, 200, 186 } else p.color);

    if (hidden(q, n, p)) return;

    const aged = @abs(n.y) < 0.5 and !p.inside and !p.fine and switch (mat) {
        .plaster, .stucco, .stone => true,
        else => false,
    };
    const first: u16 = @intCast(corners.items.len);

    for (q) |c| {
        const k = tone * shadeAt(c, n, p);
        const old: [3]f32 = if (aged) weathered(c) else .{ 1, 1, 1 };

        corners.append(gpa, .{
            .x = c.x,
            .y = c.y,
            .z = c.z,
            .n = .{ @intFromFloat(n.x * 127), @intFromFloat(n.y * 127), @intFromFloat(n.z * 127), 0 },
            .c = .{ level(color[0] * k * old[0]), level(color[1] * k * old[1]), level(color[2] * k * old[2]), matlib.alpha(layer(mat)) },
        }) catch return;
    }

    const order: [6]u16 = if (q[1].sub(q[0]).cross(q[2].sub(q[0])).dot(n) < 0) .{ 0, 2, 1, 0, 3, 2 } else .{ 0, 1, 2, 0, 2, 3 };

    for (order) |i| faces.append(gpa, first + i) catch return;
}

fn v3(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn block(a: Vec3, b: Vec3, p: Part, tone: f32, bottom: bool) void {
    quad(.{ v3(b.x, a.y, a.z), v3(b.x, b.y, a.z), v3(b.x, b.y, b.z), v3(b.x, a.y, b.z) }, v3(1, 0, 0), p, tone);
    quad(.{ v3(a.x, a.y, a.z), v3(a.x, b.y, a.z), v3(a.x, b.y, b.z), v3(a.x, a.y, b.z) }, v3(-1, 0, 0), p, tone);
    quad(.{ v3(a.x, b.y, a.z), v3(b.x, b.y, a.z), v3(b.x, b.y, b.z), v3(a.x, b.y, b.z) }, v3(0, 1, 0), p, tone);
    quad(.{ v3(a.x, a.y, b.z), v3(b.x, a.y, b.z), v3(b.x, b.y, b.z), v3(a.x, b.y, b.z) }, v3(0, 0, 1), p, tone);
    quad(.{ v3(a.x, a.y, a.z), v3(b.x, a.y, a.z), v3(b.x, b.y, a.z), v3(a.x, b.y, a.z) }, v3(0, 0, -1), p, tone);

    if (bottom) quad(.{ v3(a.x, a.y, a.z), v3(b.x, a.y, a.z), v3(b.x, a.y, b.z), v3(a.x, a.y, b.z) }, v3(0, -1, 0), p, tone);
}

fn emit(p: Part) void {
    switch (p.shape) {
        .box => {
            const h: u32 = @truncate(@as(u64, @intFromFloat(@abs(p.min.x * 31 + p.min.z * 17 + p.min.y * 7) * 8)) *% 2654435761);
            const tone = 0.975 + @as(f32, @floatFromInt(h >> 24)) / 255 * 0.05;

            block(p.min, p.max, p, if (p.far) 1 else tone, !p.far);
        },
        .slope => slope(p),
        .steps => steps(p),
        .gable => gable(p),
        .hidden => {},
    }
}

const Axes = struct { along: Vec3, side: Vec3, foot: Vec3, run: f32, wide: f32 };

fn axes(p: Part) Axes {
    const s = p.max.sub(p.min);

    return switch (p.rise) {
        .pos_x => .{ .along = v3(1, 0, 0), .side = v3(0, 0, 1), .foot = p.min, .run = s.x, .wide = s.z },
        .neg_x => .{ .along = v3(-1, 0, 0), .side = v3(0, 0, 1), .foot = v3(p.max.x, p.min.y, p.min.z), .run = s.x, .wide = s.z },
        .pos_z => .{ .along = v3(0, 0, 1), .side = v3(1, 0, 0), .foot = p.min, .run = s.z, .wide = s.x },
        .neg_z => .{ .along = v3(0, 0, -1), .side = v3(1, 0, 0), .foot = v3(p.min.x, p.min.y, p.max.z), .run = s.z, .wide = s.x },
    };
}

fn slope(p: Part) void {
    const a = axes(p);
    const up = p.max.y - p.min.y;
    const down = v3(0, -0.15, 0);
    const l0 = a.foot;
    const l1 = a.foot.add(a.side.scale(a.wide));
    const h0 = l0.add(a.along.scale(a.run)).add(v3(0, up, 0));
    const h1 = l1.add(a.along.scale(a.run)).add(v3(0, up, 0));
    const n = a.along.scale(-up).add(v3(0, a.run, 0)).normalize();

    quad(.{ l0, l1, h1, h0 }, n, p, 1);

    if (p.far) return;

    quad(.{ l0.add(down), l1.add(down), h1.add(down), h0.add(down) }, n.neg(), p, 0.8);
    var edge = p;

    if (p.mat == .tile) edge.mat = .plaster;

    quad(.{ l0, l1, l1.add(down), l0.add(down) }, a.along.neg(), edge, 0.8);
    quad(.{ l0, h0, h0.add(down), l0.add(down) }, a.side.neg(), edge, 0.85);
    quad(.{ l1, h1, h1.add(down), l1.add(down) }, a.side, edge, 0.85);
}

fn steps(p: Part) void {
    const a = axes(p);
    const up = p.max.y - p.min.y;
    const n: usize = @max(1, @as(usize, @intFromFloat(@round(up / 0.2))));
    const rise = up / @as(f32, @floatFromInt(n));
    const run = a.run / @as(f32, @floatFromInt(n));

    for (0..n) |i| {
        const t: f32 = @floatFromInt(i);
        const back = a.foot.add(a.along.scale(run * t));
        const c = back.add(a.along.scale(run)).add(a.side.scale(a.wide));
        const lo = if (p.inside) p.min.y + @max(0, rise * (t - 1)) else p.min.y;
        const low = v3(@min(back.x, c.x), lo, @min(back.z, c.z));
        const high = v3(@max(back.x, c.x), p.min.y + rise * (t + 1), @max(back.z, c.z));

        block(low, high, p, 0.95 + 0.1 * @as(f32, @floatFromInt(i % 2)), p.inside);
    }
}

fn gable(p: Part) void {
    const a = axes(p);
    const up = p.max.y - p.min.y;

    for ([_]f32{ 0, 1 }) |k| {
        const c = a.foot.add(a.side.scale(a.wide * k));
        const mid = c.add(a.along.scale(a.run / 2)).add(v3(0, up, 0));

        quad(.{ c, c.add(a.along.scale(a.run)), mid, mid }, a.side.scale(k * 2 - 1), p, 1);
    }
}

fn gapTo(s: *const Sheet, eye: Vec3) f32 {
    const dx = @max(0, s.x - eye.x, eye.x - s.x - cell);
    const dy = @max(0, eye.y - @max(45, s.box.max.y + 15));
    const dz = @max(0, s.z - eye.z, eye.z - s.z - cell);

    return @sqrt(dx * dx + dy * dy + dz * dz);
}

fn nearer(_: void, a: Pick, b: Pick) bool {
    return a.gap < b.gap;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, whole: bool) void {
    if (sheets.items.len == 0 or r.skip or @import("render.zig").skip & 16 != 0) return;

    const shadow = r.phase == .shadow;
    var list: [360]Pick = undefined;
    var n: usize = 0;

    for (sheets.items) |*s| {
        const gap = gapTo(s, eye);

        if (whole) {
            if (s.tier != .far) continue;
            if (@import("bigground.zig").window) |v| if (s.box.min.x > v[2] or s.box.min.z > v[3] or s.box.max.x < v[0] or s.box.max.z < v[1]) continue;
        } else {
            if (gap > reach[@backingInt(s.tier)]) continue;
            if (s.tier == .far and (shadow or gap <= reach[0])) continue;
            if (shadow and s.tier != .shell) continue;
            if (!shadow and !gfx.boxVisible(s.box)) continue;
        }

        if (n == list.len) break;

        list[n] = .{ .gap = gap, .sheet = s };
        n += 1;
    }

    std.mem.sort(Pick, list[0..n], {}, nearer);

    if (shadow) {
        for (list[0..n]) |e| r.draw(e.sheet.mesh, identity, true);

        return;
    }

    drawn = @intCast(n);
    triangles = 0;
    r.setDeco(true);
    r.beginWorldBatch();

    const raining = r.environment.rain > 0;

    for (list[0..n]) |e| {
        triangles += @intCast(e.sheet.mesh.triangleCount);
        if (raining) roofed(r, e.sheet.tier == .inner);
        r.draw(e.sheet.mesh, identity, true);
    }

    if (raining) roofed(r, false);

    r.endWorldBatch();
    r.setDeco(false);
}

var roof_shader: c_uint = 0;
var roof_loc: c_int = -1;
var roof_on = false;

fn roofed(r: *gfx.Renderer, on: bool) void {
    if (roof_shader != r.lit_solid.id) {
        roof_shader = r.lit_solid.id;
        roof_loc = rl.GetShaderLocation(r.lit_solid, "indoor");
        roof_on = !on;
    }

    if (roof_on == on or roof_loc < 0) return;

    const v: f32 = if (on) 1 else 0;

    roof_on = on;
    rl.SetShaderValue(r.lit_solid, roof_loc, &v, rl.SHADER_UNIFORM_FLOAT);
}
