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
const dense = @import("isledense.zig");
const strain = @import("strain.zig");
const settings = @import("settings.zig");
const models = @import("models.zig");

pub const cell: f32 = 48;
const across = 48;
const runway_cell: u32 = across * across;
const tier_n = 4;
const reach_full: [tier_n]f32 = if (assets.mobile) .{ 132, 54, 34, 2600 } else .{ 1100, 420, 110, 2600 };
const reach_weak = [tier_n]f32{ 180, 80, 50, 2600 };
const max_corner = 65000;

const Tier = enum(u8) { shell, fine, inner, far };
pub const Corner = extern struct { x: f32, y: f32, z: f32, n: [4]i8, c: [4]u8 };
const Sheet = struct { mesh: rl.Mesh, box: rl.BoundingBox, tier: Tier, cell: u32, top: f32 = 0 };
const Pick = struct { gap: f32, sheet: *const Sheet, fades: bool = false, hide: f32 = 0 };

const band: f32 = 0.8;

pub const gpa = std.heap.page_allocator;

var sheets: std.ArrayList(Sheet) = .empty;
var buffers: std.ArrayList(c_uint) = .empty;
pub threadlocal var corners: std.ArrayList(Corner) = .empty;
pub threadlocal var faces: std.ArrayList(u16) = .empty;
var sentinel: [1]u16 = .{0};
var no_buffers: [16]c_uint = @splat(0);
pub threadlocal var kin: []const Part = &.{};
pub threadlocal var rooms: []const parts.Room = &.{};

pub var drawn: u32 = 0;
pub var triangles: u64 = 0;

pub fn layer(m: parts.Mat) u8 {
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
        .metal, .dark, .glass => 15,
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

pub fn column(v: f32) usize {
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
        const own = tierOf(p);
        order.append(gpa, .{ .key = keyOf(p, own), .part = @intCast(i) }) catch return;
        if (alwaysSeen(p)) order.append(gpa, .{ .key = keyOf(p, .far), .part = @intCast(i) }) catch return;
    }

    for (parts.skins.items, list.len..) |s, i| {
        const mid = s.q[0].add(s.q[2]).scale(0.5);
        const at = Part{ .min = mid, .max = mid, .mat = .plaster, .color = .{ 0, 0, 0 } };

        if (s.near) order.append(gpa, .{ .key = keyOf(at, if (s.fine) .fine else .shell), .part = @intCast(i) }) catch return;
        if (s.far) {
            const key = if (s.runway) runway_cell * tier_n + @backingInt(Tier.far) else keyOf(at, .far);
            order.append(gpa, .{ .key = key, .part = @intCast(i) }) catch return;
        }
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

        if (o.part >= list.len) {
            cover(parts.skins.items[o.part - list.len]);
            continue;
        }

        var p = list[o.part];
        const s = spans[p.owner];

        p.far = key % tier_n >= @backingInt(Tier.far);
        kin = list[s[0]..s[1]];
        rooms = parts.rooms.items[s[2]..s[3]];
        const start = corners.items.len;
        emit(p);
        if (coastal() and settings.map_detail > 0 and !p.far and !p.inside) profiles(p, start, settings.map_detail);
    }

    flush(key);

    var total: [tier_n]usize = @splat(0);
    var all: usize = 0;

    for (sheets.items) |s| {
        total[@backingInt(s.tier)] += @intCast(s.mesh.triangleCount);
        all += @intCast(s.mesh.triangleCount);
    }

    dense.load(spans);
    std.debug.print("island town {d:.0} ms, {d} owners, {d} pieces, {d} meshes, triangles {any}, {d:.1} MB\n", .{ (rl.GetTime() - started) * 1000, parts.owner, list.len, sheets.items.len, total, @as(f32, @floatFromInt(all * (2 * @sizeOf(Corner) + 6))) / 1048576 });
    corners.clearAndFree(gpa);
    faces.clearAndFree(gpa);
}

pub fn unload() void {
    dense.unload();

    for (sheets.items) |s| rlgl.rlUnloadVertexArray(s.mesh.vaoId);
    for (buffers.items) |b| rlgl.rlUnloadVertexBuffer(b);

    sheets.clearAndFree(gpa);
    buffers.clearAndFree(gpa);
    roof_shader = 0;
}

fn flush(key: u32) void {
    defer corners.clearRetainingCapacity();
    defer faces.clearRetainingCapacity();

    const made = upload(corners.items, faces.items, false, false) orelse return;

    buffers.appendSlice(gpa, &made.buffers) catch {};
    sheets.append(gpa, .{ .mesh = made.mesh, .box = made.box, .tier = @fromBackingInt(@intCast(key % tier_n)), .cell = key / tier_n }) catch {};
}

pub const Dense = struct { mesh: rl.Mesh, box: rl.BoundingBox, buffers: [2]c_uint, inner: bool, glass: bool, bytes: u64 };

pub fn release(s: Dense) void {
    rlgl.rlUnloadVertexArray(s.mesh.vaoId);
    for (s.buffers) |b| rlgl.rlUnloadVertexBuffer(b);
}

pub fn upload(points: []const Corner, list: []const u16, inner: bool, glass: bool) ?Dense {
    if (list.len == 0) return null;

    var m = std.mem.zeroes(rl.Mesh);

    m.vaoId = rlgl.rlLoadVertexArray();
    _ = rlgl.rlEnableVertexArray(m.vaoId);

    const vertex = rlgl.rlLoadVertexBuffer(points.ptr, @intCast(points.len * @sizeOf(Corner)), false);

    rlgl.rlSetVertexAttribute(0, 3, rlgl.RL_FLOAT, false, @sizeOf(Corner), 0);
    rlgl.rlEnableVertexAttribute(0);
    rlgl.rlSetVertexAttribute(2, 3, 0x1400, true, @sizeOf(Corner), 12);
    rlgl.rlEnableVertexAttribute(2);
    rlgl.rlSetVertexAttribute(3, 4, rlgl.RL_UNSIGNED_BYTE, true, @sizeOf(Corner), 16);
    rlgl.rlEnableVertexAttribute(3);

    const element = rlgl.rlLoadVertexBufferElement(list.ptr, @intCast(list.len * 2), false);

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();
    m.vertexCount = @intCast(points.len);
    m.triangleCount = @intCast(list.len / 3);
    m.indices = &sentinel;
    m.vboId = &no_buffers;

    var bounds: rl.BoundingBox = .{ .min = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, .max = .{ .x = -1e9, .y = -1e9, .z = -1e9 } };

    for (points) |c| {
        bounds.min = .{ .x = @min(bounds.min.x, c.x), .y = @min(bounds.min.y, c.y), .z = @min(bounds.min.z, c.z) };
        bounds.max = .{ .x = @max(bounds.max.x, c.x), .y = @max(bounds.max.y, c.y), .z = @max(bounds.max.z, c.z) };
    }

    return .{ .mesh = m, .box = bounds, .buffers = .{ vertex, element }, .inner = inner, .glass = glass, .bytes = points.len * @sizeOf(Corner) + list.len * 2 };
}

pub fn within(p: Vec3, lo: Vec3, hi: Vec3, e: f32) bool {
    return p.x > lo.x - e and p.x < hi.x + e and p.y > lo.y - e and p.y < hi.y + e and p.z > lo.z - e and p.z < hi.z + e;
}

pub fn hidden(q: [4]Vec3, n: Vec3, p: Part) bool {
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

pub fn shadeAt(c: Vec3, n: Vec3, p: Part) f32 {
    if (p.far) return if (p.mat == .tile) 0.96 else 0.9;

    const probe = c.add(n.scale(0.2));

    for (rooms) |m| {
        if (!within(probe, m.min, m.max, 0.16)) continue;

        return if (n.y > 0.5) 0.66 else 0.56 + 0.18 * std.math.clamp((c.y - m.min.y) / 1.1, 0, 1);
    }

    if (n.y < -0.5) return 0.62;
    if (n.y > 0.5 or p.fine) return 1;

    const over = c.y - battle.current().?.height(c.x + n.x * 0.4, c.z + n.z * 0.4);

    const reach: f32 = if (p.mat == .plaster or p.mat == .stucco) 3 else 0.8;

    return 0.80 + 0.20 * std.math.clamp(over / reach, 0, 1);
}

pub fn level(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 255));
}

pub fn soaked(color: [3]f32) [3]f32 {
    if (!shared.maps.desert.rain) return color;

    const pale = shared.terrain.smooth(120, 230, (color[0] + color[1] + color[2]) / 3);
    const k = 0.84 - 0.36 * pale;
    const grey = (color[0] * 0.3 + color[1] * 0.59 + color[2] * 0.11) * 0.25;

    return .{ (color[0] * 0.75 + grey) * k, (color[1] * 0.75 + grey) * k, (color[2] * 0.75 + grey) * k };
}

pub fn weathered(c: Vec3, p: Part) [3]f32 {
    const over = c.y - battle.current().?.height(c.x, c.z);
    const patch = 1 + (shared.terrain.fbm(c.x * 0.13 + c.y * 0.05 + 9, c.z * 0.13 + c.y * 0.17 + 4) - 0.5) * 0.66;

    if (plain()) {
        const low = 1 - shared.terrain.smooth(0.2, 2.6, over);

        return .{ patch * (1 - 0.06 * low), patch * (1 - 0.11 * low), patch * (1 - 0.18 * low) };
    }

    const coated = p.mat == .plaster or p.mat == .stucco;
    const broad = 1 + (shared.terrain.fbm(c.x * 0.13 + 9, c.z * 0.13 + 4) - 0.5) * 0.3;
    const damp = if (coated) 1 - std.math.clamp(over / 3, 0, 1) else 1 - shared.terrain.smooth(0.05, 1.1, over);
    const low = !coated or over - (p.max.y - p.min.y) < 0.6;
    const sill = low and p.max.y - p.min.y < 1.35 and @max(p.max.x - p.min.x, p.max.z - p.min.z) < 2 and over > 0.5 and c.y > p.max.y - 0.01;
    const k = (if (coated) broad else patch) * if (sill) @as(f32, 0.84) else 1;

    return .{ k * (1 - 0.26 * damp), k * (1 - 0.31 * damp), k * (1 - 0.40 * damp) };
}

pub fn glazed(c: Vec3, n: Vec3, p: Part) [3]f32 {
    const rise = std.math.clamp((c.y - p.min.y) / @max(0.1, p.max.y - p.min.y), 0, 1);
    const seed: u32 = @truncate(@as(u64, @intFromFloat(@abs(p.min.x * 13 + p.min.z * 29 + p.min.y * 5) * 8)) *% 2654435761);
    const luck = @as(f32, @floatFromInt(seed >> 24)) / 255;
    const side = @mod((c.x + c.z) * 0.9 + luck * 3, 1.0) * 0.25;
    const sky = (0.45 + 0.75 * luck) * (rise * rise + side * rise);

    for (rooms) |m| {
        if (within(c.add(n.scale(0.2)), m.min, m.max, 0.16)) return .{ 3.6, 4.0, 4.2 };
    }

    if (coastal() and shared.maps.forest_race.night) return .{ 0.40 + 0.46 * sky, 0.40 + 0.50 * sky, 0.40 + 0.54 * sky };

    if (coastal() and models.dull_sky) {
        const room = 0.62 + 0.4 * luck;

        return .{ room + 0.78 * sky, room + 0.80 * sky, room + 0.82 * sky };
    }

    if (coastal() and shared.maps.desert.rain) {
        const room = 0.46 + 0.4 * luck;
        const drip = (0.10 + side * 0.5) * (1 - rise);

        return .{ room + 0.50 * sky + drip, room + 0.46 * sky + drip, room + 0.42 * sky + drip };
    }

    if (coastal()) {
        // A dark reveal below the sill reflection and a cooler sky at the head.
        const room = 0.42 + 0.52 * luck;
        const bounce = (0.18 + side) * (1 - rise);
        return .{ room + 1.36 * sky + bounce, room + 1.76 * sky + bounce * 0.79, room + 2.15 * sky + bounce * 0.52 };
    }
    return .{ 0.8 + 1.5 * sky, 0.8 + 1.75 * sky, 0.8 + 1.95 * sky };
}

fn coastal() bool {
    return shared.terrain.current == .battle_island or shared.terrain.current == .battle_volcano;
}

// These tints are baked into the batch on map load. Both near geometry and
// distant shells see the same rain-darkened lower edges and sun-bleached tops.
fn patina(c: Vec3, p: Part, mat: parts.Mat) [3]f32 {
    const height = p.max.y - p.min.y;
    const foot = 1 - std.math.clamp((c.y - p.min.y) / @max(height, 0.05), 0, 1);
    const stain = shared.terrain.fbm(c.x * 0.81 + 17, c.z * 0.81 + c.y * 0.12);
    const wash = 0.87 + 0.28 * stain;
    const rust = std.math.clamp(foot * (0.27 + 0.77 * stain) * @min(height, 1.0), 0, 1);

    return switch (mat) {
        .metal, .corrugated => .{ wash * (1 - 0.18 * rust), wash * (1 - 0.38 * rust), wash * (1 - 0.49 * rust) },
        .shutter, .trim => .{ wash * (1 - 0.17 * foot), wash * (1 - 0.19 * foot), wash * (1 - 0.2 * foot) },
        .tile => .{ wash * (0.92 + 0.08 * foot), wash * (0.94 - 0.09 * foot), wash * 0.84 },
        .wood, .log, .planks => .{ wash * (0.98 - 0.22 * rust), wash * (1 - 0.31 * rust), wash * (1 - 0.32 * rust) },
        .concrete, .sandbag, .canvas => .{ wash * (1 - 0.25 * rust), wash * (1 - 0.29 * rust), wash * (1 - 0.33 * rust) },
        else => .{ 1, 1, 1 },
    };
}

pub fn quad(q: [4]Vec3, n: Vec3, p: Part, tone: f32) void {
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
        const old: [3]f32 = if (aged) weathered(c, p) else if (p.mat == .glass) glazed(c, n, p) else if (coastal()) patina(c, p, mat) else .{ 1, 1, 1 };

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

fn point(c: Corner) Vec3 {
    return v3(c.x, c.y, c.z);
}

// Give an exposed edge a folded lip or raised rib. A shallow angled return
// catches sunlight while the reverse side stays in the wall's contact shade.
fn fold(p: Part, a: Vec3, b: Vec3, width: Vec3, normal: Vec3, depth: f32, tone: f32) void {
    const crest = normal.scale(depth);
    const direction = width.normalize();
    const n = normal.scale(width.length()).sub(direction.scale(depth)).normalize();
    const seat = normal.scale(0.0015);
    quad(.{ a.add(seat), b.add(seat), b.add(width).add(crest), a.add(width).add(crest) }, n, p, tone);
}

fn profiles(p: Part, start: usize, detail: u8) void {
    if (p.shape != .box and p.shape != .slope) return;

    // Count the faces that actually survived hidden-face removal. Medium gets
    // at most one extra quad per two originals and High one per original.
    const end = corners.items.len;
    var left = (end - start) / 4 * @min(detail, 2) / 2;
    if (left == 0) return;

    if (p.shape == .slope) {
        if (p.mat != .tile and p.mat != .corrugated) return;
        const a = axes(p);
        if (a.run < 1.5 or a.wide < 1.5) return;
        const run = a.along.scale(a.run).add(v3(0, p.max.y - p.min.y, 0));
        const n = a.along.scale(p.min.y - p.max.y).add(v3(0, a.run, 0)).normalize();
        const high = a.foot.add(run);
        const wide = a.side.scale(a.wide);
        const depth: f32 = if (p.mat == .tile) 0.065 else 0.035;
        var flashing = p;
        flashing.mat = if (p.mat == .tile) .stucco else .metal;
        fold(flashing, a.foot, a.foot.add(wide), run.normalize().scale(0.14), n, depth, 0.76);
        if (left >= 2) fold(flashing, high, high.add(wide), run.normalize().scale(-0.18), n, depth, 1.13);
        if (left >= 4) {
            for ([_]Vec3{ a.foot, a.foot.add(wide) }, [_]f32{ 1, -1 }) |from, side| {
                fold(flashing, from, from.add(run), a.side.scale(side * 0.11), n, 0.058, 1.05);
            }
        }
        return;
    }

    const s = p.max.sub(p.min);
    const along_x = s.x >= s.z;
    const w = @max(s.x, s.z);
    if (w < 0.23 or s.y < 0.09) return;

    const up = v3(0, 1, 0);
    const along = if (along_x) v3(1, 0, 0) else v3(0, 0, 1);
    var i = start;
    while (i + 3 < end and left > 0) : (i += 4) {
        const c = corners.items[i];
        const side = if (along_x) c.n[2] else c.n[0];
        if (@abs(side) < 124) continue;
        const n = (if (along_x) v3(0, 0, 1) else v3(1, 0, 0)).scale(if (side < 0) -1 else 1);
        const a = point(c);
        const b = a.add(along.scale(w));
        const rise = up.scale(s.y);
        var trim = p;
        switch (p.mat) {
            .shutter, .planks, .wood, .corrugated => {
                const steel = p.mat == .corrugated;
                trim.mat = if (steel) .metal else .wood;
                const edge: f32 = @min(0.078, w * 0.13);
                const proud: f32 = if (steel) 0.042 else 0.024;
                fold(trim, a, a.add(rise), along.scale(edge), n, proud, 0.73);
                left -= 1;
                if (left > 0) {
                    fold(trim, b, b.add(rise), along.scale(-edge), n, proud, 1.13);
                    left -= 1;
                }
                if (left > 0 and detail == 2) {
                    const y = up.scale(@min(0.15, s.y * 0.18));
                    fold(trim, a.add(y), b.add(y), up.scale(0.068), n, proud, 0.69);
                    left -= 1;
                }
            },
            .stone, .stucco, .plaster, .concrete, .trim => {
                // Walls are split into rectangles around openings. A band
                // on each rectangle would run through the facade. Shape just
                // the projecting cornices, sill noses and parapet coping.
                if (left < 2 or w < 0.63 or s.y > 0.32 or @min(s.x, s.z) > 0.56) continue;
                trim.mat = .trim;
                const lip = up.scale(@min(0.046, s.y * 0.25));
                const shoulder = a.add(rise).sub(lip);
                const outer = b.add(rise).sub(lip);
                fold(trim, shoulder.add(lip), outer.add(lip), lip.neg(), n, 0.036, 1.04);
                fold(trim, shoulder.sub(lip), outer.sub(lip), lip, n, 0.036, 0.78);
                left -= 2;
            },
            .metal, .sandbag => {
                if (w < 0.6 or s.y < 0.48) continue;
                const steel = p.mat == .metal;
                const lip: f32 = if (steel) 0.04 else 0.065;
                const inset = up.scale(@min(0.16, s.y * 0.15));
                fold(trim, a.add(rise), b.add(rise), inset.neg(), n, lip, 0.79);
                left -= 1;
                if (left > 0 and detail == 2) {
                    fold(trim, a, b, inset, n, lip * 0.7, 0.70);
                    left -= 1;
                }
            },
            else => return,
        }
    }
}

fn cover(s: parts.Skin) void {
    const first: u16 = @intCast(corners.items.len);
    const out = v3(@floatFromInt(s.n[0][0]), @floatFromInt(s.n[0][1]), @floatFromInt(s.n[0][2]));

    for (s.q, s.n, s.c) |p, n, c| {
        const color = soaked(.{ @floatFromInt(c[0]), @floatFromInt(c[1]), @floatFromInt(c[2]) });

        corners.append(gpa, .{
            .x = p.x,
            .y = p.y,
            .z = p.z,
            .n = .{ n[0], n[1], n[2], 0 },
            .c = .{ level(color[0]), level(color[1]), level(color[2]), matlib.alpha(s.layer) },
        }) catch return;
    }

    const turned = s.q[2].sub(s.q[0]).cross(s.q[3].sub(s.q[1])).dot(out) < 0;
    const order: [6]u16 = if (turned) .{ 0, 2, 1, 0, 3, 2 } else .{ 0, 1, 2, 0, 2, 3 };

    for ([_][3]u16{ order[0..3].*, order[3..6].* }) |f| {
        const a = s.q[f[0]];

        if (s.q[f[1]].sub(a).cross(s.q[f[2]].sub(a)).length() < 1e-7) continue;

        for (f) |i| faces.append(gpa, first + i) catch return;
    }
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

// The clay ridge used to sit 6 cm clear of the roof. Embed its lower
// shoulders in both pitches and give the exposed cap a narrower crown.
fn ridge(p: Part, tone: f32) void {
    const s = p.max.sub(p.min);
    const along = if (s.x > s.z) v3(1, 0, 0) else v3(0, 0, 1);
    const span = along.scale(@max(s.x, s.z));
    const side = v3(along.z, 0, along.x);
    const toe = p.min.sub(v3(0, 0.14, 0));
    const top = toe.add(v3(0, s.y + 0.14, 0));
    const foot = toe.add(side.scale(0.28));
    const a = top.add(side.scale(0.092));
    const b = top.add(side.scale(0.188));
    var clay = p;
    clay.mat = .stucco;
    quad(.{ toe, a, a.add(span), toe.add(span) }, side.neg().add(v3(0, 0.31, 0)).normalize(), clay, tone);
    quad(.{ foot, b, b.add(span), foot.add(span) }, side.add(v3(0, 0.31, 0)).normalize(), clay, tone);
    quad(.{ a, b, b.add(span), a.add(span) }, v3(0, 1, 0), clay, tone);
    quad(.{ toe, foot, b, a }, along.neg(), clay, tone);
    quad(.{ toe.add(span), foot.add(span), b.add(span), a.add(span) }, along, clay, tone);
}

pub fn emit(p: Part) void {
    switch (p.shape) {
        .box => {
            const h: u32 = @truncate(@as(u64, @intFromFloat(@abs(p.min.x * 31 + p.min.z * 17 + p.min.y * 7) * 8)) *% 2654435761);
            const tone = 0.975 + @as(f32, @floatFromInt(h >> 24)) / 255 * 0.05;

            if (coastal() and p.mat == .tile and !p.solid and !p.far) return ridge(p, tone);
            block(p.min, p.max, p, if (p.far) 1 else tone, !p.far);
        },
        .slope => slope(p),
        .steps => steps(p),
        .gable => gable(p),
        .hidden, .mass => {},
    }
}

pub const Axes = struct { along: Vec3, side: Vec3, foot: Vec3, run: f32, wide: f32 };

pub fn axes(p: Part) Axes {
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

fn nearer(_: void, a: Pick, b: Pick) bool {
    return a.gap < b.gap;
}

fn edgeOf(tier: Tier) f32 {
    const k: usize = if (tier == .far) 0 else @backingInt(tier);

    return if (stepped()) reach_weak[k] else reach_full[k];
}

fn stepped() bool {
    return !assets.mobile and strain.weak;
}

fn plain() bool {
    return assets.mobile or stepped();
}

pub fn topOf(id: u32) f32 {
    var top: f32 = 45;

    for (sheets.items) |*s| {
        if (s.cell == id) top = @max(top, s.box.max.y + 15);
    }

    return top;
}

fn place(i: usize) f32 {
    return (@as(f32, @floatFromInt(i)) - across / 2) * cell;
}

fn squareGap(s: *const Sheet, eye: Vec3) f32 {
    const x = place(s.cell % across);
    const z = place(s.cell / across);
    const dx = @max(0, x - eye.x, eye.x - x - cell);
    const dy = @max(0, eye.y - @max(45, s.box.max.y + 15));
    const dz = @max(0, z - eye.z, eye.z - z - cell);

    return @sqrt(dx * dx + dy * dy + dz * dz);
}

pub fn reachTo(b: rl.BoundingBox, eye: Vec3, top: f32) [2]f32 {
    const lift = @max(0, eye.y - top);
    const nx = @max(0, b.min.x - eye.x, eye.x - b.max.x);
    const nz = @max(0, b.min.z - eye.z, eye.z - b.max.z);
    const fx = @max(@abs(b.min.x - eye.x), @abs(b.max.x - eye.x));
    const fz = @max(@abs(b.min.z - eye.z), @abs(b.max.z - eye.z));

    return .{ @sqrt(nx * nx + nz * nz + lift * lift), @sqrt(fx * fx + fz * fz + lift * lift) };
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, whole: bool) void {
    if (sheets.items.len == 0 or r.skip or @import("render.zig").skip & 16 != 0) return;

    const shadow = r.phase == .shadow;

    if (!shadow and !whole) dense.update(eye);

    var list: [520]Pick = undefined;
    var n: usize = 0;

    for (sheets.items) |*s| {
        if (s.top == 0) s.top = topOf(s.cell);

        const runway = s.cell == runway_cell;
        const gap: [2]f32 = if (plain() and !runway) @splat(squareGap(s, eye)) else reachTo(s.box, eye, s.top);
        const edge = edgeOf(s.tier);
        const near_side = !runway and (if (plain()) gap[0] <= edge else gap[0] < edge);
        const far_side = runway or gap[1] > edge * @as(f32, if (plain()) 1 else band);

        if (whole) {
            if (s.tier != .far) continue;
            if (@import("bigground.zig").window) |v| if (s.box.min.x > v[2] or s.box.min.z > v[3] or s.box.max.x < v[0] or s.box.max.z < v[1]) continue;
        } else {
            const out_of_reach = switch (s.tier) {
                .far => !far_side or gap[0] > reach_full[3],
                else => !near_side,
            };

            if (out_of_reach) continue;
            if (shadow and s.tier != .shell) continue;
            if (!shadow and (!gfx.boxVisible(s.box) or @import("ridgeline.zig").hides(s.box))) continue;
        }

        const hide = if (shadow or whole or s.tier == .far) 0 else dense.hides(s.cell, s.tier == .inner);

        if (hide > 0 and gap[1] < hide * dense.band) continue;

        if (n == list.len) break;

        list[n] = .{ .gap = gap[0], .sheet = s, .fades = (near_side and far_side) or gap[0] < hide, .hide = hide };
        n += 1;
    }

    std.mem.sort(Pick, list[0..n], {}, nearer);

    if (shadow) {
        for (list[0..n]) |e| {
            const box = e.sheet.box;
            if (@import("bigground.zig").outsideCaster(box.min, box.max, 0)) continue;
            r.draw(e.sheet.mesh, identity, true);
        }

        return;
    }

    drawn = @intCast(n);
    triangles = 0;
    r.setDeco(true);
    r.beginWorldBatch();

    const raining = r.environment.rain > 0;

    if (!whole) dense.draw(r, eye, true, raining);

    for (list[0..n]) |e| {
        triangles += @intCast(e.sheet.mesh.triangleCount);
        if (e.fades) continue;
        if (raining) roofed(r, e.sheet.tier == .inner);
        r.draw(e.sheet.mesh, identity, true);
    }

    r.endWorldBatch();

    if (!whole) dense.draw(r, eye, false, raining);

    for (list[0..n]) |e| {
        if (!e.fades) continue;

        const far = e.sheet.tier == .far;
        const edge = edgeOf(e.sheet.tier);

        if (r.drawTierFade(e.sheet.mesh, .{ .from = edge * band, .to = edge, .inner = !far, .hide = e.hide, .lift = @max(0, eye.y - e.sheet.top), .indoor = raining and e.sheet.tier == .inner }) or far) continue;
        if (raining) roofed(r, e.sheet.tier == .inner);
        r.draw(e.sheet.mesh, identity, true);
    }

    if (raining) roofed(r, false);

    r.setDeco(false);
}

var roof_shader: c_uint = 0;
var roof_loc: c_int = -1;
var roof_on = false;

pub fn roofed(r: *gfx.Renderer, on: bool) void {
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
