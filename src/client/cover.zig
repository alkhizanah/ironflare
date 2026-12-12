const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const models = @import("models.zig");
const palette = @import("palette.zig");
const assets = @import("assets.zig");

const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const world = shared.world;
const max_items = 3600;
const step: f32 = 0.95;
const span_margin: f32 = 1.2;

// Pixel values in the cover masks, classified from the original arena ground bakes (9d3b7f67).
const Class = enum(u8) { none = 0, grass = 1, sand = 2, dirt = 3, grey = 4 };

const Set = struct {
    model: ?rl.Model = null,
    items: [max_items]rl.Matrix = undefined,
    n: usize = 0,
    spans: [max_spans]Span = undefined,
    spans_n: usize = 0,
};

const max_spans = 64;
const set_count = 5;

const Span = struct {
    start: u32,
    count: u32,
    min: Vec3,
    max: Vec3,
};

var vbos: [2]c_uint = .{ 0, 0 };
var vbo_now: usize = 0;
var flat: [max_items][16]f32 = undefined;

var ready = false;
var pebbles: Set = .{};
var stones: Set = .{};
var flowers: [2]Set = .{ .{}, .{} };
var litter: Set = .{};
var conf: shared.maps.Scatter = .{};
var centre: Vec3 = .{ .y = -1e6 };
var mask: []u8 = &.{};
var mask_size: usize = 0;
var mask_half: f32 = 0;

fn hash(x: i32, z: i32, salt: u32) f32 {
    const a: u32 = @bitCast(x *% 73856093);
    const b: u32 = @bitCast(z *% 19349663);
    var h = a ^ b ^ (salt *% 83492791);

    h ^= h >> 13;
    h *%= 0x5bd1e995;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h % 10000)) / 10000.0;
}

fn classify(c: palette.Rgb) Class {
    const r: f32 = @floatFromInt(c[0]);
    const g: f32 = @floatFromInt(c[1]);
    const b: f32 = @floatFromInt(c[2]);

    if (g > r * 0.95 and g > b * 1.35) return .grass;

    if (r > 165 and r > g and g > b and b < g * 0.86) return .sand;

    const mx = @max(r, @max(g, b));
    const mn = @min(r, @min(g, b));

    if (mx > 40 and (mx - mn) / mx < 0.13) return .grey;

    if (r > g and g > b and r < 175) return .dirt;

    return .none;
}

fn scaled(c: palette.Rgb, k: f32) palette.Rgb {
    return .{
        @intFromFloat(@min(255, @as(f32, @floatFromInt(c[0])) * k)),
        @intFromFloat(@min(255, @as(f32, @floatFromInt(c[1])) * k)),
        @intFromFloat(@min(255, @as(f32, @floatFromInt(c[2])) * k)),
    };
}

fn stoneFace(b: *mesh.Builder, p0: Vec3, p1: Vec3, p2: Vec3, mid: Vec3) void {
    const n = p1.sub(p0).cross(p2.sub(p0)).normalize();
    const out = p0.add(p1).add(p2).scale(1.0 / 3.0).sub(mid);

    b.tri(p0, p1, p2, n, n, n, out);
}

fn pebbleModel(base: palette.Rgb) rl.Model {
    var b: mesh.Builder = .{};

    for (0..3) |i| {
        const fi: f32 = @floatFromInt(i);
        const cx = @cos(fi * 2.1) * 0.13 * fi;
        const cz = @sin(fi * 2.1) * 0.11 * fi;
        const s = 0.1 - fi * 0.022;
        const h = s * (0.5 + hash(@intCast(i), 41, 7) * 0.25);
        const tint = 0.82 + hash(@intCast(i), 43, 7) * 0.22;
        const mid: Vec3 = .{ .x = cx, .y = h * 0.3, .z = cz };
        var low: [4]Vec3 = undefined;
        var high: [4]Vec3 = undefined;

        for (0..4) |k| {
            const a = @as(f32, @floatFromInt(k)) * 1.5708 + fi * 1.3 + hash(@intCast(i), @intCast(k), 47) * 0.6;
            const r = s * (0.85 + hash(@intCast(i), @intCast(k), 49) * 0.4);
            const t = 0.5 + hash(@intCast(i), @intCast(k), 51) * 0.2;

            low[k] = .{ .x = cx + @cos(a) * r, .y = -0.025, .z = cz + @sin(a) * r * 0.8 };
            high[k] = .{ .x = cx + @cos(a + 0.2) * r * t, .y = h * (0.55 + hash(@intCast(i), @intCast(k), 53) * 0.3), .z = cz + @sin(a + 0.2) * r * t * 0.8 };
        }

        const apex: Vec3 = .{ .x = cx + s * 0.12, .y = h, .z = cz - s * 0.08 };

        for (0..4) |k| {
            const j = (k + 1) % 4;

            b.style = .{ .color = scaled(base, tint * (0.6 + 0.06 * @as(f32, @floatFromInt(k)))) };
            stoneFace(&b, low[k], low[j], high[j], mid);
            stoneFace(&b, low[k], high[j], high[k], mid);
            b.style = .{ .color = scaled(base, tint * (0.92 + 0.05 * @as(f32, @floatFromInt(k % 2)))) };
            stoneFace(&b, high[k], high[j], apex, mid);
        }
    }

    return rl.LoadModelFromMesh(b.finish());
}

fn flowerModel(petal: palette.Rgb, stem: palette.Rgb, seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    const up: Vec3 = .{ .y = 1 };

    for (0..5) |i| {
        const ang = @as(f32, @floatFromInt(i)) * 2.39996 + @as(f32, @floatFromInt(seed));
        const rad = 0.05 + hash(@intCast(i), 21, seed) * 0.16;
        const cx = @cos(ang) * rad;
        const cz = @sin(ang) * rad;
        const h = 0.12 + hash(@intCast(i), 23, seed) * 0.14;
        const w: f32 = 0.012;

        b.style = .{ .color = stem };
        b.tri(.{ .x = cx - w, .z = cz }, .{ .x = cx + w, .z = cz }, .{ .x = cx, .y = h, .z = cz }, up, up, up, up);
        b.style = .{ .color = scaled(petal, 0.92 + hash(@intCast(i), 25, seed) * 0.16) };

        const p: f32 = 0.045;

        for (0..5) |k| {
            const a0 = @as(f32, @floatFromInt(k)) * 1.2566;
            const a1 = a0 + 0.9;

            b.tri(.{ .x = cx, .y = h, .z = cz }, .{ .x = cx + @cos(a0) * p, .y = h + 0.012, .z = cz + @sin(a0) * p }, .{ .x = cx + @cos(a1) * p, .y = h + 0.012, .z = cz + @sin(a1) * p }, up, up, up, up);
        }
    }

    return rl.LoadModelFromMesh(b.finish());
}

fn litterModel(seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    const up: Vec3 = .{ .y = 1 };
    const tones = [_]palette.Rgb{ .{ 150, 96, 48 }, .{ 178, 128, 56 }, .{ 120, 84, 46 }, .{ 160, 140, 70 } };

    for (0..7) |i| {
        const ang = @as(f32, @floatFromInt(i)) * 2.1 + @as(f32, @floatFromInt(seed));
        const rad = hash(@intCast(i), 31, seed) * 0.35;
        const cx = @cos(ang) * rad;
        const cz = @sin(ang) * rad;
        const rot = hash(@intCast(i), 33, seed) * 6.283;
        const l: f32 = 0.06 + hash(@intCast(i), 35, seed) * 0.04;
        const w = l * 0.45;
        const fx = @cos(rot);
        const fz = @sin(rot);
        const y: f32 = 0.015 + @as(f32, @floatFromInt(i)) * 0.002;

        b.style = .{ .color = tones[i % tones.len] };
        b.tri(.{ .x = cx - fx * l, .y = y, .z = cz - fz * l }, .{ .x = cx - fz * w, .y = y, .z = cz + fx * w }, .{ .x = cx + fx * l, .y = y, .z = cz + fz * l }, up, up, up, up);
        b.tri(.{ .x = cx - fx * l, .y = y, .z = cz - fz * l }, .{ .x = cx + fx * l, .y = y, .z = cz + fz * l }, .{ .x = cx + fz * w, .y = y, .z = cz - fx * w }, up, up, up, up);
    }

    return rl.LoadModelFromMesh(b.finish());
}

fn dryGrassModel() rl.Model {
    var b: mesh.Builder = .{};
    const tones = [_]palette.Rgb{ .{ 163, 133, 79 }, .{ 187, 156, 102 }, .{ 125, 110, 71 } };
    const up: Vec3 = .{ .y = 1 };

    // Reuse the litter slot's fourteen triangles. Each blade has a broad,
    // slightly curved base and a narrow tip so the clump reads from either side.
    for (0..7) |blade| {
        const i: i32 = @intCast(blade);
        const a = @as(f32, @floatFromInt(i)) * 2.39996;
        const direction: Vec3 = .{ .x = @cos(a), .z = @sin(a) };
        const across: Vec3 = .{ .x = -direction.z, .z = direction.x };
        const height = 0.12 + 0.21 * hash(i, 29, 17);
        const root = direction.scale(0.035 + 0.05 * hash(i, 32, 17));
        const bend = root.add(direction.scale(height * 0.23)).add(.{ .y = height * 0.64 });
        const tip = root.add(direction.scale(height * 0.65)).add(.{ .y = height });
        const width = 0.006 + 0.008 * hash(i, 39, 17);
        const left = root.sub(across.scale(width));
        const right = root.add(across.scale(width));
        const shoulder = bend.add(across.scale(width * 0.78));
        const normal = across.cross(tip.sub(root)).add(up.scale(0.23)).normalize();
        b.style = .{ .color = tones[blade % tones.len] };
        b.tri(left, right, shoulder, normal, normal, normal, normal);
        b.tri(left, shoulder, tip, normal, normal, normal, normal);
    }

    return rl.LoadModelFromMesh(b.finish());
}

fn frontier() bool {
    return terrain.current == .desert or terrain.current == .desert_race;
}

fn loadBiome() ?rl.Image {
    if (shared.maps.stage != null or models.ground_n == 0) return null;

    // Stock arena cover uses its original biomes regardless of later material edits.
    const png: []const u8 = switch (terrain.current) {
        inline .alpine, .coast, .construction, .desert, .forest, .islands, .japan, .lab, .racing => |map| @embedFile("cover_biomes/" ++ @tagName(map) ++ ".png"),
        else => return null,
    };
    const image = rl.LoadImageFromMemory(".png", png.ptr, @intCast(png.len));
    if (image.data == null) return null;
    const size: c_int = @intCast(models.ground_n);
    if (image.width != size or image.height != size or image.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) {
        rl.UnloadImage(image);
        return null;
    }

    return image;
}

fn groundClass(x: f32, z: f32, biome: ?[*]const u8) Class {
    if (biome) |pixels| {
        if (models.groundTexel(x, z)) |i| return @fromBackingInt(@intCast(pixels[i]));
    }

    return classify(models.groundAt(x, z) orelse models.groundColor(x, z));
}

fn edgeAt(x: f32, z: f32, cls: Class, biome: ?[*]const u8) bool {
    const e: f32 = 1.3;

    return groundClass(x + e, z, biome) != cls or groundClass(x - e, z, biome) != cls or groundClass(x, z + e, biome) != cls or groundClass(x, z - e, biome) != cls;
}

fn nearProp(x: f32, z: f32) bool {
    const e: f32 = 1.4;

    return blocked(x + e, z) or blocked(x - e, z) or blocked(x, z + e) or blocked(x, z - e);
}

fn markBox(min_x: f32, min_z: f32, max_x: f32, max_z: f32) void {
    const s: f32 = @floatFromInt(mask_size);
    const x0: i32 = @intFromFloat(@max(0, @floor(min_x + mask_half)));
    const z0: i32 = @intFromFloat(@max(0, @floor(min_z + mask_half)));
    const x1: i32 = @intFromFloat(@min(s - 1, @floor(max_x + mask_half)));
    const z1: i32 = @intFromFloat(@min(s - 1, @floor(max_z + mask_half)));

    if (x1 < x0 or z1 < z0) return;

    var z = z0;

    while (z <= z1) : (z += 1) {
        var x = x0;

        while (x <= x1) : (x += 1) mask[@as(usize, @intCast(z)) * mask_size + @as(usize, @intCast(x))] = 1;
    }
}

fn buildMask() void {
    mask_half = terrain.half + 4;
    mask_size = @intFromFloat(mask_half * 2);
    mask = std.heap.page_allocator.alloc(u8, mask_size * mask_size) catch {
        mask_size = 0;

        return;
    };

    @memset(mask, 0);

    for (world.pieces) |p| {
        const bb = p.shape.bounds();
        const area = (bb.max.x - bb.min.x) * (bb.max.z - bb.min.z);

        if (area > 6000) continue;

        const g = terrain.height((bb.min.x + bb.max.x) * 0.5, (bb.min.z + bb.max.z) * 0.5);

        if (bb.max.y < g + 0.5 or bb.min.y > g + 2.5) continue;

        markBox(bb.min.x - 0.3, bb.min.z - 0.3, bb.max.x + 0.3, bb.max.z + 0.3);
    }

    for (world.placements) |pl| {
        const info = shared.props.info(pl.kind);

        if (info.group == .ground) continue;

        const g = terrain.height(pl.pos.x, pl.pos.z);

        if (pl.pos.y + info.max[1] * pl.scale < g + 0.2 or pl.pos.y + info.min[1] * pl.scale > g + 2.5) continue;

        const r = if (info.group == .tree) 0.6 else @min(12, @max(@max(@abs(info.min[0]), info.max[0]), @max(@abs(info.min[2]), info.max[2])) * pl.scale * 0.85);

        markBox(pl.pos.x - r, pl.pos.z - r, pl.pos.x + r, pl.pos.z + r);
    }

    if (terrain.current == .racing and shared.maps.stage == null) {
        // The removed Badlands billboards still define the original scatter boundaries.
        const r: f32 = 4.15 * 0.85;
        for ([_][2]f32{ .{ -54, -66.5 }, .{ 54, -66.5 }, .{ 44, -24 }, .{ -62, 60 }, .{ 62, 60 } }) |p| {
            markBox(p[0] - r, p[1] - r, p[0] + r, p[1] + r);
        }
    }
}

fn blocked(x: f32, z: f32) bool {
    if (mask_size == 0) return false;

    const fx = x + mask_half;
    const fz = z + mask_half;

    if (fx < 0 or fz < 0) return true;

    const ix: usize = @intFromFloat(fx);
    const iz: usize = @intFromFloat(fz);

    if (ix >= mask_size or iz >= mask_size) return true;

    return mask[iz * mask_size + ix] != 0;
}

fn init() void {
    ready = true;

    if (terrain.current == .prism or terrain.current == .courtyard) return;

    var sum: [3]f32 = .{ 0, 0, 0 };
    var count: f32 = 0;
    var k: i32 = 0;

    while (k < 900) : (k += 1) {
        const x = (hash(k, 1, 5) * 2 - 1) * terrain.play;
        const z = (hash(k, 2, 5) * 2 - 1) * terrain.play;
        const c = models.groundColor(x, z);

        if (classify(c) != .grass) continue;

        for (0..3) |i| sum[i] += @floatFromInt(c[i]);

        count += 1;
    }

    const grass: palette.Rgb = if (count > 10) .{ @intFromFloat(sum[0] / count), @intFromFloat(sum[1] / count), @intFromFloat(sum[2] / count) } else .{ 122, 122, 85 };

    if (shared.maps.current()) |d| conf = d.scatter;

    if (terrain.current == .facility) conf.enabled = false;

    pebbles.model = pebbleModel(.{ 196, 172, 130 });
    stones.model = pebbleModel(.{ 150, 148, 142 });
    flowers[0].model = flowerModel(conf.flower_colors[0], scaled(grass, 0.8), 3);
    flowers[1].model = flowerModel(conf.flower_colors[1], scaled(grass, 0.8), 4);
    litter.model = if (frontier()) dryGrassModel() else litterModel(5);
    buildMask();
}

const Item = struct {
    m: rl.Matrix,
    x: f32,
    z: f32,
    set: u8,
};

const bucket: f32 = 8;
var items: []Item = &.{};
var starts: []u32 = &.{};
var buckets_n: usize = 0;
var baked = false;

fn sets(k: u8) *Set {
    return switch (k) {
        0 => &flowers[0],
        1 => &flowers[1],
        2 => &pebbles,
        3 => &stones,
        else => &litter,
    };
}

fn cell(ix: i32, iz: i32, biome: ?[*]const u8) ?Item {
    const x = (@as(f32, @floatFromInt(ix)) + hash(ix, iz, 1)) * step;
    const z = (@as(f32, @floatFromInt(iz)) + hash(ix, iz, 2)) * step;

    if (@abs(x) > terrain.play or @abs(z) > terrain.play) return null;

    if (blocked(x, z)) return null;

    if (terrain.sea()) |s| {
        if (s.offshore(x, z) > if (s.pond) @as(f32, -0.6) else -1.2) return null;
    }

    const roll = hash(ix, iz, 3);
    const cls = groundClass(x, z, biome);

    if (cls == .none) return null;

    if (terrain.villageMask(x, z) > 0.05) return null;

    if (terrain.current == .valley and terrain.roadDistance(x, z) < terrain.road_half + 0.6) return null;

    const nrm = terrain.normal(x, z);

    if (nrm.y < 0.82) return null;

    const y = terrain.height(x, z);

    if (terrain.current == .islands and y < terrain.void_floor + 1) return null;

    const edge = edgeAt(x, z, cls, biome);
    const prop = nearProp(x, z);
    const patch = terrain.fbm(x * 0.09 + 5.3, z * 0.09 - 2.1);
    const yaw = hash(ix, iz, 4) * 6.283;
    const s = 0.8 + hash(ix, iz, 5) * 0.6;
    const m = mesh.transform(.{ .x = x, .y = y - 0.02, .z = z }, mesh.Basis.yawed(yaw), s);
    const pick = hash(ix, iz, 6);
    var set: ?u8 = null;

    switch (cls) {
        .grass => {
            const flower_rate = conf.flowers * 0.16 * terrain.smooth(0.55, 0.75, patch);
            const litter_rate = conf.litter * (if (prop) @as(f32, 0.3) else 0.02);

            if (roll < flower_rate) {
                set = if (pick > 0.5) 1 else 0;
            } else if (roll < flower_rate + litter_rate) {
                set = 4;
            }
        },
        .sand => {
            if (roll < conf.pebbles * (if (edge or prop) @as(f32, 0.14) else 0.04)) set = 2;
        },
        .dirt => {
            const rate = conf.pebbles * (if (edge) @as(f32, 0.3) else if (prop) @as(f32, 0.2) else 0.07);

            if (roll < rate) {
                set = 2;
            } else if (prop and roll < rate + conf.litter * 0.12) {
                set = 4;
            }
        },
        .grey => {
            if (roll < conf.pebbles * (if (edge or prop) @as(f32, 0.22) else 0.06)) set = 3;
        },
        .none => {},
    }

    const k = set orelse return null;
    // Convert some of the existing pebble positions next to shelter into
    // dry grass. The open street keeps its scattered stones and clear path.
    const kind: u8 = if (frontier() and prop and (k == 2 or k == 3) and pick < 0.72) 4 else k;

    return .{ .m = m, .x = x, .z = z, .set = kind };
}

fn bucketOf(v: f32) usize {
    const half = @as(f32, @floatFromInt(buckets_n)) * bucket / 2;

    return @intFromFloat(std.math.clamp(@floor((v + half) / bucket), 0, @as(f32, @floatFromInt(buckets_n - 1))));
}

fn bake() void {
    baked = true;

    const gpa = std.heap.page_allocator;
    const reach = terrain.play + step;
    const lim: i32 = @intFromFloat(@ceil(reach / step));
    const image = loadBiome();
    defer if (image) |im| rl.UnloadImage(im);
    const biome: ?[*]const u8 = if (image) |im| @ptrCast(im.data.?) else null;

    buckets_n = @intFromFloat(@ceil(2 * reach / bucket));

    var list: std.ArrayList(Item) = .empty;
    var iz = -lim;

    while (iz <= lim) : (iz += 1) {
        var ix = -lim;

        while (ix <= lim) : (ix += 1) {
            if (cell(ix, iz, biome)) |it| list.append(gpa, it) catch return;
        }
    }

    const all = list.toOwnedSlice(gpa) catch return;
    const counts = gpa.alloc(u32, buckets_n * buckets_n + 1) catch return;

    @memset(counts, 0);

    for (all) |it| counts[bucketOf(it.z) * buckets_n + bucketOf(it.x) + 1] += 1;

    for (1..counts.len) |b| counts[b] += counts[b - 1];

    const sorted = gpa.alloc(Item, all.len) catch return;
    const fill = gpa.alloc(u32, buckets_n * buckets_n) catch return;

    @memcpy(fill, counts[0 .. counts.len - 1]);

    for (all) |it| {
        const b = bucketOf(it.z) * buckets_n + bucketOf(it.x);

        sorted[fill[b]] = it;
        fill[b] += 1;
    }

    gpa.free(fill);
    gpa.free(all);
    items = sorted;
    starts = counts;
}

fn rebuild(eye: Vec3) void {
    const radius: f32 = if (assets.mobile) 18 else 30;

    for (0..set_count) |k| {
        sets(@intCast(k)).n = 0;
        sets(@intCast(k)).spans_n = 0;
    }

    if (!conf.enabled) return;

    if (!baked) bake();

    if (buckets_n == 0 or starts.len == 0) return;

    const bx0 = bucketOf(eye.x - radius);
    const bx1 = bucketOf(eye.x + radius);
    const bz0 = bucketOf(eye.z - radius);
    const bz1 = bucketOf(eye.z + radius);

    for (bz0..bz1 + 1) |bz| {
        for (bx0..bx1 + 1) |bx| {
            const b = bz * buckets_n + bx;
            var before: [set_count]usize = undefined;

            for (0..set_count) |k| before[k] = sets(@intCast(k)).n;

            defer {
                for (0..set_count) |k| addSpan(sets(@intCast(k)), before[k]);
            }

            for (items[starts[b]..starts[b + 1]]) |it| {
                const dx = it.x - eye.x;
                const dz = it.z - eye.z;

                if (dx * dx + dz * dz > radius * radius) continue;

                const st = sets(it.set);

                if (st.n < max_items) {
                    st.items[st.n] = it.m;
                    st.n += 1;
                }
            }
        }
    }
}

fn addSpan(set: *Set, from: usize) void {
    if (set.n == from) return;

    var lo: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 };
    var hi: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 };

    for (set.items[from..set.n]) |m| {
        lo = .{ .x = @min(lo.x, m.m12), .y = @min(lo.y, m.m13), .z = @min(lo.z, m.m14) };
        hi = .{ .x = @max(hi.x, m.m12), .y = @max(hi.y, m.m13), .z = @max(hi.z, m.m14) };
    }

    if (set.spans_n == max_spans) {
        const last = &set.spans[max_spans - 1];

        last.count = @intCast(set.n - last.start);
        last.min = .{ .x = @min(last.min.x, lo.x), .y = @min(last.min.y, lo.y), .z = @min(last.min.z, lo.z) };
        last.max = .{ .x = @max(last.max.x, hi.x), .y = @max(last.max.y, hi.y), .z = @max(last.max.z, hi.z) };

        return;
    }

    set.spans[set.spans_n] = .{ .start = @intCast(from), .count = @intCast(set.n - from), .min = lo, .max = hi };
    set.spans_n += 1;
}

fn upload() void {
    vbo_now = (vbo_now + 1) % vbos.len;

    const vbo = &vbos[vbo_now];

    if (vbo.* == 0) vbo.* = rlgl.rlLoadVertexBuffer(null, @intCast(set_count * max_items * 64), true);

    for (0..set_count) |k| {
        const set = sets(@intCast(k));

        if (set.n == 0) continue;

        for (set.items[0..set.n], flat[0..set.n]) |m, *f| f.* = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };

        rlgl.rlUpdateVertexBuffer(vbo.*, &flat, @intCast(set.n * 64), @intCast(k * max_items * 64));
    }
}

fn drawSet(r: *gfx.Renderer, k: u8, two_sided: bool) void {
    const set = sets(k);
    const model = set.model orelse return;

    const base = @as(usize, k) * max_items;
    var start: usize = 0;
    var len: usize = 0;

    for (set.spans[0..set.spans_n]) |sp| {
        const half = sp.max.sub(sp.min).scale(0.5);

        if (!gfx.sphereVisible(sp.min.add(half), half.length() + span_margin)) continue;

        if (len > 0 and start + len == sp.start) {
            len += sp.count;

            continue;
        }

        r.drawStaticRange(model, vbos[vbo_now], base + start, len, two_sided);
        start = sp.start;
        len = sp.count;
    }

    r.drawStaticRange(model, vbos[vbo_now], base + start, len, two_sided);
}

pub fn reset() void {
    const gpa = std.heap.page_allocator;

    for (0..set_count) |k| {
        const set = sets(@intCast(k));

        if (set.model) |m| rl.UnloadModel(m);

        set.* = .{};
    }

    gpa.free(mask);
    gpa.free(items);
    gpa.free(starts);
    mask = &.{};
    items = &.{};
    starts = &.{};
    mask_size = 0;
    buckets_n = 0;
    conf = .{};
    centre = .{ .y = -1e6 };
    ready = false;
    baked = false;
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (r.phase == .shadow) return;

    if (!ready) init();

    if (terrain.current == .prism or terrain.current == .courtyard) return;

    const d = eye.sub(centre);

    if (d.x * d.x + d.z * d.z > 16) {
        centre = eye;
        rebuild(eye);
        upload();
    }

    r.setSway(4);
    drawSet(r, 0, true);
    drawSet(r, 1, true);
    r.setSway(0);
    drawSet(r, 2, false);
    drawSet(r, 3, false);
    drawSet(r, 4, false);
}
