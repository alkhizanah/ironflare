const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const bigground = @import("bigground.zig");
const flora = @import("flora.zig");

const beds = shared.maps.battle_plants;
const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const gpa = std.heap.page_allocator;

pub const on = !assets.mobile;

const step: f32 = 0.8;
const side = 10;
const per_tile = side * side;
const tile: f32 = step * side;
const ring = 18;
const reach: f32 = 64;
const ceiling: f32 = 50;
const level_n = 3;
const counts = [level_n]usize{ 120, 54, 24 };
const steps = [level_n]usize{ 3, 2, 1 };
const edges = [level_n - 1]f32{ 14, 30 };
const floor_near: f32 = 9;
const floor_reach: f32 = 34;

const Tile = struct { tx: i32 = std.math.maxInt(i32), tz: i32 = 0, n: u16 = 0, floor: u16 = 0, low: f32 = 0, high: f32 = 0 };
const Shown = struct { gap: f32, slot: u16 };

var models: [level_n]?rl.Model = @splat(null);
var tiles: [ring * ring]Tile = @splat(.{});
var floors: [flora.litter_sets][2]?rl.Model = @splat(@splat(null));
var floor_vbo: c_uint = 0;
var vbo: c_uint = 0;
var started = false;

fn hash(x: i32, z: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn clump(level: usize) ?rl.Model {
    var pos: std.ArrayList(f32) = .empty;
    var nrm: std.ArrayList(f32) = .empty;
    var uvs: std.ArrayList(f32) = .empty;
    var col: std.ArrayList(u8) = .empty;
    var idx: std.ArrayList(u16) = .empty;

    defer inline for (.{ &pos, &nrm, &uvs, &col, &idx }) |list| list.deinit(gpa);

    for (0..counts[level]) |i| {
        const k: i32 = @intCast(i);
        const angle = hash(k, 1, 7) * std.math.tau;
        const x = (hash(k, 2, 7) - 0.5) * step * 1.25;
        const z = (hash(k, 3, 7) - 0.5) * step * 1.25;
        const tall = 0.55 + 0.6 * hash(k, 4, 7);
        const half = 0.0042 + 0.0034 * hash(k, 5, 7);
        const color = [4]u8{
            @intFromFloat((@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(counts[0])) * 255),
            @intFromFloat(hash(k, 6, 7) * 255),
            @intFromFloat(hash(k, 7, 7) * 255),
            @intFromFloat((0.25 + 0.75 * hash(k, 8, 7)) * 255),
        };
        const first: u16 = @intCast(pos.items.len / 3);
        const n = steps[level];

        for (0..n) |j| {
            const t = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(n));

            for ([_]f32{ -1, 1 }) |s| {
                pos.appendSlice(gpa, &.{ x, tall, z }) catch return null;
                nrm.appendSlice(gpa, &.{ @cos(angle), 0, @sin(angle) }) catch return null;
                uvs.appendSlice(gpa, &.{ s * half * (1 - 0.55 * t * t), t }) catch return null;
                col.appendSlice(gpa, &color) catch return null;
            }
        }

        pos.appendSlice(gpa, &.{ x, tall, z }) catch return null;
        nrm.appendSlice(gpa, &.{ @cos(angle), 0, @sin(angle) }) catch return null;
        uvs.appendSlice(gpa, &.{ 0, 1 }) catch return null;
        col.appendSlice(gpa, &color) catch return null;

        for (0..n) |j| {
            const a = first + @as(u16, @intCast(j * 2));

            idx.appendSlice(gpa, &.{ a, a + 1, a + 2 }) catch return null;
            if (j + 1 < n) idx.appendSlice(gpa, &.{ a + 1, a + 3, a + 2 }) catch return null;
        }
    }

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(pos.items.len / 3);
    m.triangleCount = @intCast(idx.items.len / 3);
    m.vertices = keep(f32, pos.items) orelse return null;
    m.normals = keep(f32, nrm.items) orelse return null;
    m.texcoords = keep(f32, uvs.items) orelse return null;
    m.colors = keep(u8, col.items) orelse return null;
    m.indices = keep(u16, idx.items) orelse return null;
    rl.UploadMesh(&m, false);

    return rl.LoadModelFromMesh(m);
}

fn keep(comptime T: type, list: []const T) ?[*]T {
    const to: [*]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(list.len * @sizeOf(T))) orelse return null));

    @memcpy(to[0..list.len], list);

    return to;
}

pub fn unload() void {
    if (!on) return;

    for (&models) |*m| {
        if (m.*) |model| rl.UnloadModel(model);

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

const Sward = struct { cover: f32, tall: f32, dry: f32 };

fn sward(x: f32, z: f32) ?Sward {
    const thick = terrain.smooth(0.34, 0.62, terrain.fbm(x * 0.17 + 5, z * 0.17 - 2));
    const wild = terrain.smooth(0.42, 0.66, terrain.fbm(x * 0.09 + 40, z * 0.09 - 12));

    return switch (bigground.growthAt(x, z)) {
        .bare, .stony => null,
        .lawn => .{ .cover = 1, .tall = 0.09 + 0.07 * thick + 0.15 * wild, .dry = 0.12 * wild },
        .wood => .{ .cover = 0.25 + 0.7 * thick, .tall = 0.10 + 0.08 * thick + 0.12 * wild, .dry = 0.1 },
        .worn => .{ .cover = 0.08 + 0.6 * thick, .tall = 0.08 + 0.10 * wild, .dry = 0.5 },
        .straw => .{ .cover = 0.35 + 0.65 * thick, .tall = 0.13 + 0.10 * thick + 0.24 * wild, .dry = 0.6 },
    };
}

fn fallen(x: f32, z: f32) f32 {
    const patch = terrain.smooth(0.3, 0.6, terrain.fbm(x * 0.13 - 21, z * 0.13 + 9));

    return switch (bigground.growthAt(x, z)) {
        .bare, .stony => 0,
        .wood => 0.62 + 0.38 * patch,
        .worn => 0.4 * patch,
        .lawn, .straw => 0.07 * patch,
    };
}

fn fill(slot: usize, tx: i32, tz: i32) void {
    const map = bigground.map();
    const turf = map.look.turf.?;
    const t = &tiles[slot];
    var list: [per_tile][16]f32 = undefined;
    var ground: [per_tile][16]f32 = undefined;

    t.* = .{ .tx = tx, .tz = tz, .low = 1e9, .high = -1e9 };

    for (0..side) |j| {
        for (0..side) |i| {
            const ix = tx * side + @as(i32, @intCast(i));
            const iz = tz * side + @as(i32, @intCast(j));
            const x = (@as(f32, @floatFromInt(ix)) + 0.3 + 0.4 * hash(ix, iz, 1)) * step;
            const z = (@as(f32, @floatFromInt(iz)) + 0.3 + 0.4 * hash(ix, iz, 2)) * step;
            const s = sward(x, z) orelse continue;
            const dead = fallen(x, z);
            const grass = hash(ix, iz, 3) <= s.cover;
            const mulch = hash(ix, iz, 8) <= dead;

            if (!grass and !mulch) continue;

            const h = map.height(x, z);

            if (h < map.sea_level + 1.6 or beds.taken(x, z, 0)) continue;

            const gap = map.roadGap(x, z);

            if (gap < 3.7 + 1.1 * hash(ix, iz, 4)) continue;

            const gx = map.height(x + 0.4, z) - map.height(x - 0.4, z);
            const gz = map.height(x, z + 0.4) - map.height(x, z - 0.4);
            const sx = gx / 0.8;
            const sz = gz / 0.8;

            if (sx * sx + sz * sz > 1.1) continue;

            const angle = hash(ix, iz, 5) * std.math.tau;
            const c = @cos(angle);
            const d = @sin(angle);

            if (mulch) {
                const wide = 0.95 + 0.35 * hash(ix, iz, 9);

                ground[t.floor] = .{ c * wide, (c * sx + d * sz) * wide, d * wide, 0, -sx, 1, -sz, 0.02 + 0.96 * hash(ix, iz, 10), -d * wide, (-d * sx + c * sz) * wide, c * wide, floor_reach, x, h, z, 1 };
                t.floor += 1;
                t.low = @min(t.low, h);
                t.high = @max(t.high, h + 0.1);
            }

            if (!grass) continue;

            const verge = terrain.smooth(3.6, 7, gap);
            const tall = s.tall * (0.75 + 0.5 * hash(ix, iz, 6)) * (0.55 + 0.45 * verge);
            const soil = map.ground(x, z);
            const leaf = if (hash(ix, iz, 7) < s.dry) turf.straw.high else turf.blade.high;
            var tone: [3]f32 = undefined;

            for (&tone, soil, leaf) |*o, a, b| o.* = @round(0.5 * @as(f32, @floatFromInt(a)) + 0.32 * @as(f32, @floatFromInt(b)));

            list[t.n] = .{ c, c * sx + d * sz, d, 0, 0, tall, 0, tone[0] + tone[1] * 256 + tone[2] * 65536, -d, -d * sx + c * sz, c, 0, x, h - 0.012, z, 1 };
            t.n += 1;
            t.low = @min(t.low, h);
            t.high = @max(t.high, h + tall);
        }
    }

    if (t.n > 0) rlgl.rlUpdateVertexBuffer(vbo, &list, t.n * 64, @intCast(slot * per_tile * 64));
    if (t.floor > 0) rlgl.rlUpdateVertexBuffer(floor_vbo, &ground, @as(c_int, t.floor) * 64, @intCast(slot * per_tile * 64));
}

fn wrap(v: i32) usize {
    return @intCast(@mod(v, ring));
}

fn gather(eye: Vec3) void {
    const near: i32 = ring / 2 - 1;
    const cx: i32 = @intFromFloat(@floor(eye.x / tile));
    const cz: i32 = @intFromFloat(@floor(eye.z / tile));
    var left: usize = if (started) 5 else ring * ring;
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

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!on or r.phase == .shadow or flora.off()) return;

    const map = bigground.map();

    if (map.look.turf == null) return;

    const floor = map.height(eye.x, eye.z);

    if (eye.y > floor + ceiling or floor < map.sea_level - 6 or !bigground.landNear(eye.x, eye.z, reach)) return;

    if (vbo == 0) {
        vbo = rlgl.rlLoadVertexBuffer(null, ring * ring * per_tile * 64, true);

        floor_vbo = rlgl.rlLoadVertexBuffer(null, ring * ring * per_tile * 64, true);

        for (&models, 0..) |*m, i| m.* = clump(i);

        for (&floors, 0..) |*set, i| {
            for (set, 0..) |*m, k| m.* = flora.litter(i, k == 0);
        }
    }

    if (vbo == 0 or floor_vbo == 0) return;

    gather(eye);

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

        if (gap > reach or !gfx.sphereVisible(middle, @sqrt(tile * tile * 0.62 + half * half))) continue;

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

    for (shown[0..n]) |s| {
        const level: usize = if (s.gap < edges[0]) 0 else if (s.gap < edges[1]) 1 else 2;
        const model = models[level] orelse continue;

        if (tiles[s.slot].n == 0) continue;

        r.drawPropRange(model, vbo, @as(usize, s.slot) * per_tile, tiles[s.slot].n, true, .all, false, null);
    }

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
