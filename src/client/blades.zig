const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const models = @import("models.zig");
const bigground = @import("bigground.zig");
const flora = @import("flora.zig");
const strain = @import("strain.zig");
const tennis = @import("tennis.zig");

const beds = shared.maps.battle_plants;
const Vec3 = shared.math.Vec3;
const settings = @import("settings.zig");
const terrain = shared.terrain;
const pvs = @import("pvs.zig");
const gpa = std.heap.page_allocator;

pub const on = !assets.mobile;

const step: f32 = 0.8;
const side = 5;
const per_tile = side * side;
const tile: f32 = step * side;
const ring = 32;
const ceiling: f32 = 50;
const edges = [_]f32{ 2.7, 3.5, 4.5, 5.8, 7.4, 9.5, 12, 15.5, 20, 26, 34 };
const level_n = edges.len + 1;
const steps = [level_n]usize{ 3, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1 };
const tufts = 26;
const floor_near: f32 = 9;
const floor_reach: f32 = 34;

const Rig = struct { blades: usize, keep: f32, fall: f32, reach: f32, widen: f32 };

const rich: Rig = .{ .blades = 1420, .keep = 2.45, .fall = 1.56, .reach = 46, .widen = 0.61 };
const medium: Rig = .{ .blades = 900, .keep = 2.5, .fall = 1.5, .reach = 40, .widen = 0.72 };
const lean: Rig = .{ .blades = 520, .keep = 2.6, .fall = 1.42, .reach = 30, .widen = 0.78 };

var rig: Rig = rich;

const Tile = struct { tx: i32 = std.math.maxInt(i32), tz: i32 = 0, n: u16 = 0, floor: u16 = 0, low: f32 = 0, high: f32 = 0 };
const Shown = struct { gap: f32, slot: u16 };
const capacity = ring * ring * per_tile;
const Instance = [16]f32;

var roots: [capacity]Instance = undefined;
var visible: [capacity]Instance = undefined;

var clumps: [level_n]?rl.Model = @splat(null);
var tiles: [ring * ring]Tile = @splat(.{});
var floors: [flora.litter_sets][2]?rl.Model = @splat(@splat(null));
var floor_vbo: c_uint = 0;
var vbo: c_uint = 0;
var started = false;

pub fn live() bool {
    if (!on or std.c.getenv("DF_PHONEMODELS") != null) return false;
    if (shared.maps.stage != null) return false;
    if (terrain.current != .forest and std.c.getenv("DF_SWARD") == null) return false;

    return switch (terrain.current) {
        .forest, .forest_race, .japan, .islands, .construction, .battle_island, .battle_volcano => true,
        else => false,
    };
}

fn hash(x: i32, z: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255);
}

const Sheaf = struct {
    pos: std.ArrayList(f32) = .empty,
    nrm: std.ArrayList(f32) = .empty,
    uvs: std.ArrayList(f32) = .empty,
    col: std.ArrayList(u8) = .empty,
    idx: std.ArrayList(u16) = .empty,

    const Root = struct { x: f32, z: f32, tall: f32, turn: f32, kind: f32, color: [4]u8 };

    fn deinit(s: *Sheaf) void {
        inline for (.{ &s.pos, &s.nrm, &s.uvs, &s.col, &s.idx }) |list| list.deinit(gpa);
    }

    fn dot(s: *Sheaf, r: Root, u: f32, v: f32) !void {
        try s.pos.appendSlice(gpa, &.{ r.x, r.tall, r.z });
        try s.nrm.appendSlice(gpa, &.{ @cos(r.turn), r.kind, @sin(r.turn) });
        try s.uvs.appendSlice(gpa, &.{ u, v });
        try s.col.appendSlice(gpa, &r.color);
    }

    fn first(s: *const Sheaf) u16 {
        return @intCast(s.pos.items.len / 3);
    }

    fn blade(s: *Sheaf, r: Root, half: f32, n: usize) !void {
        const at = s.first();

        for (0..n) |j| {
            const t = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(n));
            const w = half * (if (r.kind > 0.25) (if (j + 1 == n and n > 1) @as(f32, 1.9) else 0.6) else 1 - 0.68 * t * t);

            try s.dot(r, -w, t);
            try s.dot(r, w, t);
        }

        try s.dot(r, 0, 1);

        for (0..n) |j| {
            const a = at + @as(u16, @intCast(j * 2));

            try s.idx.appendSlice(gpa, &.{ a, a + 1, a + 2 });
            if (j + 1 < n) try s.idx.appendSlice(gpa, &.{ a + 1, a + 3, a + 2 });
        }
    }

    fn bloom(s: *Sheaf, r: Root, cx: f32, cy: f32, size: f32, petals: usize) !void {
        const at = s.first();

        for (0..petals) |j| {
            const a = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(petals)) * std.math.tau;

            try s.dot(r, cx + @cos(a) * size, 1 + cy + @sin(a) * size);
        }

        for (1..petals - 1) |j| try s.idx.appendSlice(gpa, &.{ at, at + @as(u16, @intCast(j)), at + @as(u16, @intCast(j + 1)) });
    }

    fn model(s: *const Sheaf) ?rl.Model {
        var m = std.mem.zeroes(rl.Mesh);

        m.vertexCount = @intCast(s.pos.items.len / 3);
        m.triangleCount = @intCast(s.idx.items.len / 3);
        m.vertices = keep(f32, s.pos.items) orelse return null;
        m.normals = keep(f32, s.nrm.items) orelse return null;
        m.texcoords = keep(f32, s.uvs.items) orelse return null;
        m.colors = keep(u8, s.col.items) orelse return null;
        m.indices = keep(u16, s.idx.items) orelse return null;
        rl.UploadMesh(&m, false);

        return rl.LoadModelFromMesh(m);
    }
};

fn keep(comptime T: type, list: []const T) ?[*]T {
    const to: [*]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(list.len * @sizeOf(T))) orelse return null));

    @memcpy(to[0..list.len], list);

    return to;
}

fn count(level: usize) usize {
    const all: f32 = @floatFromInt(rig.blades);

    if (level == 0) return rig.blades;

    const share = @min(1, 1.15 * std.math.pow(f32, rig.keep / edges[level - 1], rig.fall));

    return @intFromFloat(@min(all, @ceil(all * share) + 1));
}

fn clump(level: usize) ?rl.Model {
    var s: Sheaf = .{};
    defer s.deinit();

    grow(&s, level) catch return null;

    return s.model();
}

fn grow(s: *Sheaf, level: usize) !void {
    const n = count(level);
    const all: f32 = @floatFromInt(rig.blades);

    for (0..n) |i| {
        const k: i32 = @intCast(i);
        const order = (@as(f32, @floatFromInt(i)) + 0.5) / all;
        const bunch: i32 = @intFromFloat(hash(k, 9, 7) * tufts);
        const loose = hash(k, 10, 7) < 0.5;
        const angle = hash(k, 1, 7) * std.math.tau;
        const spread = @sqrt(hash(k, 11, 7)) * (0.024 + 0.068 * hash(bunch, 12, 7));
        const x = if (loose) (hash(k, 2, 7) - 0.5) * step * 1.2 else (hash(bunch, 2, 9) - 0.5) * step * 1.05 + @cos(angle) * spread;
        const z = if (loose) (hash(k, 3, 7) - 0.5) * step * 1.2 else (hash(bunch, 3, 9) - 0.5) * step * 1.05 + @sin(angle) * spread;
        const rise = 0.32 + 0.68 * hash(k, 4, 7);
        const broad = hash(if (loose) k else bunch, 15, 7);
        const tall = if (loose) rise * 0.81 else rise * (0.69 + 0.61 * hash(bunch, 4, 9)) + 0.13;
        const half = 0.00124 + 0.00142 * hash(k, 5, 7) + 0.00236 * broad * broad * broad * broad;
        const bow = if (loose) 0.29 + 0.71 * hash(k, 8, 7) else 0.08 + 0.49 * hash(k, 8, 7) + 4.2 * spread;
        const tone_seed = if (loose) hash(k, 7, 7) else 0.36 * hash(k, 7, 7) + 0.64 * hash(bunch, 17, 7);
        const color = [4]u8{ byte(order), byte(hash(k, 6, 7)), byte(tone_seed), byte(bow) };
        const turn = if (loose) hash(k, 13, 7) * std.math.tau else angle + (hash(k, 13, 7) - 0.5) * 1.75;

        try s.blade(.{ .x = x, .z = z, .tall = tall, .turn = turn, .kind = 0, .color = color }, half, if (loose) @min(2, steps[level]) else steps[level]);
    }

    if (level > 9) return;

    const heads: usize = if (level > 7) 2 else if (level > 5) 4 else 9;

    for (0..heads) |i| {
        const k: i32 = @intCast(i);
        const x = (hash(k, 2, 31) - 0.5) * step;
        const z = (hash(k, 3, 31) - 0.5) * step;
        const color = [4]u8{ byte(@as(f32, @floatFromInt(i)) / 31), byte(hash(k, 6, 31)), byte(hash(k, 7, 31)), byte(hash(k, 8, 31)) };

        if (i % 3 != 2) try s.blade(.{ .x = x, .z = z, .tall = 1.15 + 0.55 * hash(k, 4, 31), .turn = hash(k, 1, 31) * std.math.tau, .kind = 0.5, .color = color }, 0.0014, @min(3, steps[level] + 1));

        const root: Sheaf.Root = .{ .x = (hash(k, 12, 31) - 0.5) * step, .z = (hash(k, 13, 31) - 0.5) * step, .tall = 0.75 + 0.45 * hash(k, 14, 31), .turn = 0, .kind = 1, .color = color };

        const spread = 0.010 + 0.009 * hash(k, 15, 31);

        if (level > 4) {
            try s.bloom(root, 0, 0, spread * 0.87, 4);
            continue;
        }

        var stalk = root;
        stalk.kind = 0.7;
        try s.blade(stalk, 0.0018, 1);

        for (0..5) |j| {
            const a = hash(k, 17, 31) * std.math.tau + @as(f32, @floatFromInt(j)) * (std.math.tau / 5.0);
            const u = @cos(a) * spread;
            const v = @sin(a) * spread;
            const at = s.first();

            try s.dot(root, u * 0.09, 1 + v * 0.09);
            try s.dot(root, u * 0.65 + v * 0.31, 1 + v * 0.65 - u * 0.31);
            try s.dot(root, u, 1 + v);
            try s.dot(root, u * 0.65 - v * 0.31, 1 + v * 0.65 + u * 0.31);
            try s.idx.appendSlice(gpa, &.{ at, at + 1, at + 2, at, at + 2, at + 3 });
        }

        var heart = root;
        heart.kind = 1.5;
        try s.bloom(heart, 0, 0, spread * 0.34, 4);
    }
}

pub fn unload() void {
    if (!on) return;

    for (&clumps) |*m| {
        if (m.*) |model| {
            model.materials[0].maps[@intCast(rl.MATERIAL_MAP_DIFFUSE)].texture = .{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
            rl.UnloadModel(model);
        }

        m.* = null;
    }

    for (&floors) |*set| {
        for (set) |*m| {
            if (m.*) |model| rl.UnloadModel(model);

            m.* = null;
        }
    }

    if (vbo != 0) rlgl.rlUnloadVertexBuffer(vbo);
    if (floor_vbo != 0) rlgl.rlUnloadVertexBuffer(floor_vbo);

    vbo = 0;
    floor_vbo = 0;
    started = false;
    tiles = @splat(.{});
}

const Sward = struct { cover: f32, tall: f32, dry: f32 = 0.05, bloom: f32 = 0 };

fn wildness(x: f32, z: f32) [2]f32 {
    return .{
        terrain.smooth(0.34, 0.62, terrain.fbm(x * 0.17 + 5, z * 0.17 - 2)),
        terrain.smooth(0.42, 0.66, terrain.fbm(x * 0.09 + 40, z * 0.09 - 12)),
    };
}

fn blossom(x: f32, z: f32) f32 {
    return terrain.smooth(0.44, 0.62, terrain.fbm(x * 0.13 - 7, z * 0.13 + 21));
}

fn wide(x: f32, z: f32) ?Sward {
    const w = wildness(x, z);

    return switch (bigground.growthAt(x, z)) {
        .bare, .stony, .cinder => null,
        .lawn => .{ .cover = 0.9 + 0.1 * w[0], .tall = 0.105 + 0.06 * w[0] + 0.08 * w[1], .dry = 0.06 + 0.12 * w[1], .bloom = 0.3 * blossom(x, z) },
        .wood => .{ .cover = 0.25 + 0.7 * w[0], .tall = 0.10 + 0.08 * w[0] + 0.12 * w[1], .dry = 0.1 },
        .worn => .{ .cover = 0.08 + 0.6 * w[0], .tall = 0.08 + 0.10 * w[1], .dry = 0.5 },
        .straw => .{ .cover = 0.35 + 0.65 * w[0], .tall = 0.13 + 0.10 * w[0] + 0.24 * w[1], .dry = 0.5 },
    };
}

fn arena(x: f32, z: f32) ?Sward {
    const w = wildness(x, z);

    return switch (terrain.current) {
        .forest => .{ .cover = 0.86 + 0.14 * w[0], .tall = 0.105 + 0.045 * w[0] + 0.05 * w[1], .dry = 0.05 + 0.06 * w[1], .bloom = 0.06 + 0.42 * blossom(x, z) },
        .japan => .{ .cover = 0.9 + 0.1 * w[0], .tall = 0.075 + 0.035 * w[0] + 0.03 * w[1], .dry = 0.02 + 0.03 * w[1], .bloom = 0.16 * blossom(x, z) },
        .islands => .{ .cover = 0.5 + 0.5 * w[0], .tall = 0.15 + 0.09 * w[0] + 0.13 * w[1], .dry = 0.6 },
        .forest_race => verge: {
            const off = terrain.roadDistance(x, z) - terrain.road_half;

            if (off < 1.5) break :verge null;

            const back = terrain.smooth(1.5, 5, off);

            break :verge .{ .cover = 0.25 + 0.5 * back + 0.2 * w[0], .tall = 0.08 + 0.07 * back + 0.06 * w[0] + 0.07 * w[1], .dry = 0.12 + 0.12 * w[1], .bloom = 0.2 * blossom(x, z) };
        },
        .construction => .{ .cover = 0.4 + 0.6 * w[0], .tall = 0.11 + 0.05 * w[0] + 0.08 * w[1], .dry = 0.3 },
        else => null,
    };
}

fn fallen(x: f32, z: f32) f32 {
    const patch = terrain.smooth(0.3, 0.6, terrain.fbm(x * 0.13 - 21, z * 0.13 + 9));

    return switch (bigground.growthAt(x, z)) {
        .bare, .stony, .cinder => 0,
        .wood => 0.62 + 0.38 * patch,
        .worn => 0.4 * patch,
        .lawn, .straw => 0.07 * patch,
    };
}

fn grassy(c: [3]u8) f32 {
    const r: f32 = @floatFromInt(c[0]);
    const g: f32 = @floatFromInt(c[1]);
    const b: f32 = @floatFromInt(c[2]);

    if (terrain.current == .forest_race) return (g - @max(r * 0.97, b * 1.12)) / @max(g, 1);
    if (terrain.current == .islands) return (@max(r, g) - b) / @max(r, g, 1) - 0.3;

    return (g - @max(r, b)) / @max(g, 1);
}

const Solids = struct {
    boxes: [48]shared.geom.Aabb = undefined,
    n: usize = 0,

    fn near(cx: f32, cz: f32, h: f32) Solids {
        var out: Solids = .{};
        const reach: f32 = 1.3;
        var it = shared.grid.rect(shared.world.pieces, .{ .min_x = cx - reach, .min_z = cz - reach, .max_x = cx + reach, .max_z = cz + reach });

        while (it.next()) |p| {
            const b = p.shape.bounds();

            if (b.max.x < cx - reach or b.min.x > cx + reach or b.max.z < cz - reach or b.min.z > cz + reach) continue;
            if (b.min.y > h + 0.45 or b.max.y < h - 0.05 or out.n == out.boxes.len) continue;

            out.boxes[out.n] = b;
            out.n += 1;
        }

        for (slabs[0..slab_n]) |s| {
            if (s[2] < cx - reach or s[0] > cx + reach or s[3] < cz - reach or s[1] > cz + reach or out.n == out.boxes.len) continue;

            out.boxes[out.n] = .{ .min = .{ .x = s[0], .y = h, .z = s[1] }, .max = .{ .x = s[2], .y = h, .z = s[3] } };
            out.n += 1;
        }

        return out;
    }

    fn holds(s: *const Solids, x: f32, z: f32, grow_by: f32) bool {
        for (s.boxes[0..s.n]) |b| {
            if (x > b.min.x - grow_by and x < b.max.x + grow_by and z > b.min.z - grow_by and z < b.max.z + grow_by) return true;
        }

        return false;
    }
};

const Slab = [4]f32;

var slabs: [256]Slab = undefined;
var slab_n: usize = 0;

fn pave() void {
    slab_n = 0;

    for (shared.world.structures) |s| {
        if (slab_n == slabs.len) return;
        if (@min(s.max.x - s.min.x, s.max.z - s.min.z) < 0.5) continue;

        const h = terrain.height((s.min.x + s.max.x) * 0.5, (s.min.z + s.max.z) * 0.5);

        if (s.min.y > h + 0.1 or s.max.y < h - 0.02 or s.max.y > h + 0.5) continue;

        slabs[slab_n] = .{ s.min.x, s.min.z, s.max.x, s.max.z };
        slab_n += 1;
    }
}

const Patch = struct { bits: u16 = 0, edge: f32 = 0 };

fn openAt(x: f32, z: f32, ix: i32, iz: i32, h: f32, bank: bool) Patch {
    const solids = Solids.near(x, z, h);
    const sea = terrain.sea();
    var out: Patch = .{};

    for (0..4) |j| {
        for (0..4) |i| {
            const px = x + (@as(f32, @floatFromInt(i)) - 1.5) * step / 4;
            const pz = z + (@as(f32, @floatFromInt(j)) - 1.5) * step / 4;
            const salt: u32 = @intCast(40 + j * 4 + i);

            if (@max(@abs(px), @abs(pz)) > terrain.half) continue;

            const c = models.groundAt(px, pz) orelse continue;

            if (!bank and grassy(c) < 0.05 + 0.09 * hash(ix, iz, salt)) {
                out.edge = 1;
                continue;
            }

            if (sea) |s| {
                const off = s.offshore(px, pz);

                if (off > -0.25) {
                    out.edge = 1;
                    continue;
                }
            }

            if (terrain.footing(px, pz) != .ground) continue;

            if (solids.holds(px, pz, 0.02)) {
                out.edge = 1;
                continue;
            }

            if (tennis.matted(px, pz)) continue;

            out.bits |= @as(u16, 1) << @intCast(j * 4 + i);
        }
    }

    if (out.edge == 0 and solids.n > 0) out.edge = 0.7;

    return out;
}

fn lie(x: f32, z: f32) [3]f32 {
    const big = bigground.active();
    const h = if (big) bigground.map().height(x, z) else terrain.height(x, z);
    const gx = if (big) bigground.map().height(x + 0.4, z) - bigground.map().height(x - 0.4, z) else terrain.height(x + 0.4, z) - terrain.height(x - 0.4, z);
    const gz = if (big) bigground.map().height(x, z + 0.4) - bigground.map().height(x, z - 0.4) else terrain.height(x, z + 0.4) - terrain.height(x, z - 0.4);

    return .{ h, gx / 0.8, gz / 0.8 };
}

fn fill(slot: usize, tx: i32, tz: i32) void {
    const big = bigground.active();
    const t = &tiles[slot];
    const list = roots[slot * per_tile ..][0..per_tile];
    var ground: [per_tile][16]f32 = undefined;

    t.* = .{ .tx = tx, .tz = tz, .low = 1e9, .high = -1e9 };

    for (0..side) |j| {
        for (0..side) |i| {
            const ix = tx * side + @as(i32, @intCast(i));
            const iz = tz * side + @as(i32, @intCast(j));
            const x = (@as(f32, @floatFromInt(ix)) + 0.42 + 0.16 * hash(ix, iz, 1)) * step;
            const z = (@as(f32, @floatFromInt(iz)) + 0.42 + 0.16 * hash(ix, iz, 2)) * step;
            const s = (if (big) wide(x, z) else arena(x, z)) orelse continue;
            const dead: f32 = if (big and floors[0][0] != null) fallen(x, z) else 0;
            const mulch = hash(ix, iz, 8) <= dead;
            const at = lie(x, z);
            const h = at[0];
            const sx = at[1];
            const sz = at[2];

            if (sx * sx + sz * sz > 1.1) continue;

            var verge: f32 = 1;
            var patch: Patch = .{ .bits = 0xffff };

            if (big) {
                const map = bigground.map();

                if (h < map.sea_level + 1.6 or beds.taken(x, z, 0)) continue;

                const gap = map.roadGap(x, z);

                if (gap < 3.7 + 1.1 * hash(ix, iz, 4)) continue;

                verge = 0.55 + 0.45 * terrain.smooth(3.6, 7, gap);
            } else {
                const bank = terrain.current == .forest and sx * sx + sz * sz > 0.10 and h < (terrain.sea() orelse unreachable).level + 1.55;

                patch = openAt(x, z, ix, iz, h, bank);
            }

            const angle = hash(ix, iz, 5) * std.math.tau;
            const c = @cos(angle);
            const d = @sin(angle);

            if (mulch) {
                const broad = 0.95 + 0.35 * hash(ix, iz, 9);

                ground[t.floor] = .{ c * broad, (c * sx + d * sz) * broad, d * broad, 0, -sx, 1, -sz, 0.02 + 0.96 * hash(ix, iz, 10), -d * broad, (-d * sx + c * sz) * broad, c * broad, floor_reach, x, h, z, 1 };
                t.floor += 1;
                t.low = @min(t.low, h);
                t.high = @max(t.high, h + 0.1);
            }

            if (patch.bits == 0) continue;

            const tuft = terrain.smooth(0.31, 0.68, terrain.fbm(x * 0.76 + 31, z * 0.76 - 12));
            const tall = (s.tall + 0.06 * patch.edge * hash(ix, iz, 14)) * (0.72 + 0.61 * tuft) * verge;
            const soil = if (big) bigground.map().ground(x, z) else models.groundAt(x, z) orelse .{ 60, 70, 40 };
            const luma = (@as(f32, @floatFromInt(soil[0])) * 0.3 + @as(f32, @floatFromInt(soil[1])) * 0.59 + @as(f32, @floatFromInt(soil[2])) * 0.11) / 255;

            list[t.n] = .{ c, c * sx + d * sz, d, s.bloom, s.dry, tall, s.cover, luma, -d, -d * sx + c * sz, c, @floatFromInt(patch.bits), x, h - 0.012, z, 1 };
            t.n += 1;
            t.low = @min(t.low, h);
            t.high = @max(t.high, h + tall * 1.4);
        }
    }

    if (t.floor > 0) rlgl.rlUpdateVertexBuffer(floor_vbo, &ground, @as(c_int, t.floor) * 64, @intCast(slot * per_tile * 64));
}

fn wrap(v: i32) usize {
    return @intCast(@mod(v, ring));
}

fn gather(eye: Vec3) void {
    const near: i32 = @intFromFloat(@ceil(rig.reach / tile));
    const cx: i32 = @intFromFloat(@floor(eye.x / tile));
    const cz: i32 = @intFromFloat(@floor(eye.z / tile));
    var left: usize = if (!started) ring * ring else if (terrain.current == .forest_race) 9 else 5;
    var d: i32 = 0;

    started = true;

    while (d <= near and left > 0) : (d += 1) {
        var tz = cz - d;

        while (tz <= cz + d and left > 0) : (tz += 1) {
            var tx = cx - d;

            while (tx <= cx + d and left > 0) : (tx += 1) {
                if (@max(@abs(tx - cx), @abs(tz - cz)) != d) continue;

                const slot = wrap(tz) * ring + wrap(tx);

                if (tiles[slot].tx == tx and tiles[slot].tz == tz) continue;

                fill(slot, tx, tz);
                left -= 1;
            }
        }
    }
}

fn nearer(_: void, a: Shown, b: Shown) bool {
    return a.gap < b.gap;
}

fn drawBlades(r: *gfx.Renderer, eye: Vec3, shown: []const Shown) void {
    const Batch = struct { index: u16, level: u8 };
    var selected: [capacity]Batch = undefined;
    var counts: [level_n]usize = @splat(0);
    var used: usize = 0;

    for (shown) |s| {
        const base = @as(usize, s.slot) * per_tile;

        for (roots[base..][0..tiles[s.slot].n], base..) |*m, i| {
            const at: Vec3 = .{ .x = m[12], .y = m[13], .z = m[14] };
            const radius = 0.73 + m[5] * 1.5;

            if (!gfx.sphereVisible(at, radius)) continue;

            const gap = at.sub(eye).length() - 0.70;

            if (gap >= rig.reach) continue;

            var level: usize = 0;

            while (level < edges.len and gap >= edges[level]) level += 1;

            counts[level] += 1;
            selected[used] = .{ .index = @intCast(i), .level = @intCast(level) };
            used += 1;
        }
    }

    if (used == 0) return;

    var ends: [level_n]usize = undefined;
    var start: usize = 0;

    for (counts, &ends) |amount, *end| {
        end.* = start;
        start += amount;
    }

    for (selected[0..used]) |pick| {
        visible[ends[pick.level]] = roots[pick.index];
        ends[pick.level] += 1;
    }

    gfx.stream(vbo, &visible, used * @sizeOf(Instance));

    for (counts, ends, clumps) |amount, end, clump_model| {
        if (amount == 0) continue;

        const model = clump_model orelse continue;

        model.materials[0].maps[@intCast(rl.MATERIAL_MAP_DIFFUSE)].texture = r.ground_color;
        r.drawPropRange(model, vbo, end - amount, amount, true, .all, false, null);
    }
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!on or r.phase == .shadow or !live() or r.ground_color.id == 0) return;

    if (bigground.active()) {
        const map = bigground.map();

        if (map.look.turf == null) return;

        const floor = map.height(eye.x, eye.z);

        if (eye.y > floor + ceiling or floor < map.sea_level - 6 or !bigground.landNear(eye.x, eye.z, rig.reach)) return;
    }

    if (vbo == 0) {
        rig = if (strain.weak) lean else if (settings.map_detail < settings.max_map_detail) medium else rich;
        tune();
        if (!bigground.active()) pave();
        vbo = rlgl.rlLoadVertexBuffer(null, ring * ring * per_tile * 64, true);
        floor_vbo = if (bigground.active()) rlgl.rlLoadVertexBuffer(null, ring * ring * per_tile * 64, true) else 0;

        for (&clumps, 0..) |*m, i| m.* = clump(i);

        if (bigground.active()) {
            for (&floors, 0..) |*set, i| {
                for (set, 0..) |*m, k| m.* = flora.litter(i, k == 0);
            }
        }

        if (std.c.getenv("DF_GRASS")) |dir| r.testBlade(std.mem.sliceTo(dir, 0));
    }

    if (vbo == 0) return;

    gather(eye);

    const view = pvs.fromEye(eye);
    var shown: [ring * ring]Shown = undefined;
    var n: usize = 0;

    for (&tiles, 0..) |*t, slot| {
        if (t.n + t.floor == 0 or t.tx == std.math.maxInt(i32)) continue;

        const half = (t.high - t.low) * 0.5;
        const middle: Vec3 = .{ .x = (@as(f32, @floatFromInt(t.tx)) + 0.5) * tile, .y = t.low + half, .z = (@as(f32, @floatFromInt(t.tz)) + 0.5) * tile };
        const dx = @max(@abs(middle.x - eye.x) - tile * 0.56, 0);
        const dy = @max(@abs(middle.y - eye.y) - half, 0);
        const dz = @max(@abs(middle.z - eye.z) - tile * 0.56, 0);
        const gap = @sqrt(dx * dx + dy * dy + dz * dz);

        const radius = @sqrt(tile * tile * 0.72 + half * half);

        if (gap > rig.reach or !gfx.sphereVisible(middle, radius) or !view.visible(middle, radius)) continue;

        shown[n] = .{ .gap = gap, .slot = @intCast(slot) };
        n += 1;
    }

    if (n == 0) return;

    std.mem.sort(Shown, shown[0..n], {}, nearer);
    gfx.beginDrawRun();
    defer gfx.endDrawRun();

    r.setSway(1);
    r.setMatId(-1);
    r.setLayered(0);
    r.floraOn();
    r.flora_blade = true;
    r.blade_keep = .{ rig.keep, rig.fall, rig.reach, rig.widen };
    r.blade_look = .{ 4 / step, 0.38, 1.24, if (bigground.active()) 1 else if (terrain.current == .forest) 0 else 2 };
    r.blade_tone = tone();

    r.grass_contact = @import("downwash.zig").grass();
    drawBlades(r, eye, shown[0..n]);
    r.endGrassContact();

    r.flora_blade = false;
    r.setSway(0);

    for (shown[0..n]) |s| {
        const t = &tiles[s.slot];

        if (t.floor == 0 or s.gap > floor_reach) continue;

        const set: usize = @intFromFloat(hash(t.tx, t.tz, 11) * (flora.litter_sets - 0.001));
        const model = floors[set][if (s.gap < floor_near) 0 else 1] orelse continue;

        r.drawPropRange(model, floor_vbo, @as(usize, s.slot) * per_tile, t.floor, true, .all, false, null);
    }

    r.floraOff();
    r.setSway(0);
}

fn tone() [3]f32 {
    return switch (terrain.current) {
        .islands => .{ 0.94, 0.85, 0.84 },
        .japan => .{ 0.92, 0.94, 1 },
        else => .{ 1, 1, 1 },
    };
}

fn tune() void {
    const text = std.mem.sliceTo(std.c.getenv("DF_RIG") orelse return, 0);
    var it = std.mem.tokenizeScalar(u8, text, ',');

    rig.blades = std.fmt.parseInt(usize, it.next() orelse return, 10) catch return;
    inline for (.{ &rig.keep, &rig.fall, &rig.reach, &rig.widen }) |v| v.* = std.fmt.parseFloat(f32, it.next() orelse return) catch return;
}
