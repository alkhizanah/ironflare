const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const models = @import("models.zig");
const palette = @import("palette.zig");
const assets = @import("assets.zig");
const propart = @import("propart.zig");
const tennis = @import("tennis.zig");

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

fn pebbleModel(base: palette.Rgb) rl.Model {
    var b: mesh.Builder = .{};
    const sides = 6;

    const gravel = frontierTown() or forestCamp();
    const count: usize = if (gravel) 1 else 3;

    for (0..count) |i| {
        const fi: f32 = @floatFromInt(i);
        const middle: Vec3 = .{ .x = @cos(fi * 2.1) * 0.10 * fi, .z = @sin(fi * 2.1) * 0.09 * fi };
        const s = if (gravel) 0.093 else 0.066 - fi * 0.014;
        const h = s * (0.62 + hash(@intCast(i), 41, 7) * 0.2);
        const tint = 0.84 + hash(@intCast(i), 43, 7) * 0.2;
        const turn = fi * 1.3;
        const apex: Vec3 = .{ .x = middle.x + s * 0.08, .y = h, .z = middle.z - s * 0.06 };
        const top = scaled(base, tint);
        const foot = scaled(base, tint * 0.58);

        for (0..sides) |k| {
            var p: [3]Vec3 = .{ apex, undefined, undefined };
            var n: [3]Vec3 = .{ .{ .y = 1 }, undefined, undefined };

            for (0..2) |e| {
                const at = (k + e) % sides;
                const a = @as(f32, @floatFromInt(at)) * 6.2832 / @as(f32, sides) + turn;
                const r = s * (0.9 + hash(@intCast(i), @intCast(at), 49) * 0.22);
                const out: Vec3 = .{ .x = @cos(a), .z = @sin(a) * 0.8 };

                p[e + 1] = .{ .x = middle.x + out.x * r, .y = -0.004, .z = middle.z + out.z * r };
                n[e + 1] = (Vec3{ .x = out.x, .y = 0.35, .z = out.z }).normalize();
            }

            if (gravel or i > 0) {
                b.smoothTri(p, n, .{ top, foot, foot });
                continue;
            }

            const bulge: Vec3 = .{ .y = h * 0.34 };
            const q = [2]Vec3{ p[1].lerp(apex, 0.42).add(bulge), p[2].lerp(apex, 0.42).add(bulge) };
            const u = [2]Vec3{ n[1].add(.{ .y = 0.8 }).normalize(), n[2].add(.{ .y = 0.8 }).normalize() };

            b.smoothTri(.{ apex, q[0], q[1] }, .{ n[0], u[0], u[1] }, .{ top, top, top });
            b.smoothTri(.{ q[0], p[1], p[2] }, .{ u[0], n[1], n[2] }, .{ top, foot, foot });
            b.smoothTri(.{ q[0], p[2], q[1] }, .{ u[0], n[2], u[1] }, .{ top, foot, top });
        }
    }

    return rl.LoadModelFromMesh(b.finish());
}

const sheet_size: f32 = 512;
const Cell = struct { x: f32, y: f32, w: f32, h: f32 };

fn sheetCard(b: *mesh.Builder, corners: [4]Vec3, normal: Vec3, cell_at: Cell, tint: palette.Rgb) void {
    const left = cell_at.x / sheet_size;
    const top = cell_at.y / sheet_size;
    const right = (cell_at.x + cell_at.w) / sheet_size;
    const low = (cell_at.y + cell_at.h) / sheet_size;

    b.smoothUvTri(.{ corners[0], corners[1], corners[2] }, @splat(normal), @splat(tint), .{ .{ left, low }, .{ right, low }, .{ right, top } });
    b.smoothUvTri(.{ corners[0], corners[2], corners[3] }, @splat(normal), @splat(tint), .{ .{ left, low }, .{ right, top }, .{ left, top } });
}

// Spread each fan over the soil so all blades don't emerge at one point.
// The dry and meadow charts share this footprint and the same six Low faces.
fn grassFan(b: *mesh.Builder, cell_at: Cell, height: f32, lean: f32, seed: u32) void {
    const count: usize = switch (propart.nearDetail()) {
        0 => 3,
        1 => 4,
        else => 6,
    };
    const dry = frontierTown();
    const half = height * cell_at.w / cell_at.h / 2;
    for (0..count) |i| {
        const k: i32 = @intCast(i);
        const angle = @as(f32, @floatFromInt(i)) * 2.39996 + 0.44 * hash(k, 21, seed);
        const across: Vec3 = .{ .x = @cos(angle), .z = @sin(angle) };
        const out: Vec3 = .{ .x = -across.z, .z = across.x };
        const outer = i >= 3;
        const tall = height * (0.74 + 0.31 * hash(k, 22, seed)) * @as(f32, if (outer) 0.71 else 1);
        // A bunchgrass has a compact crown. Let the extra outer blades
        // arch out of the same foot instead of starting on a hollow ring.
        const spread: f32 = if (dry) 0.025 + hash(k, 26, seed) * 0.078 else if (outer) 0.45 else 0.17;
        const root = out.scale(height * spread).add(.{ .y = -0.01 });
        const bend: f32 = if (dry and outer) lean + 0.26 else lean;
        const top = root.add(out.scale(tall * bend)).add(.{ .y = tall });
        const side = across.scale(half * (0.84 + 0.20 * hash(k, 23, seed)));
        const light: u8 = @intFromFloat(224 + 30 * hash(k, 25, seed));
        const cool = scaled(.{ 202, 207, 184 }, if (dry) 0.52 else 0.73);
        const foot = out.scale(0.16).add(.{ .y = 0.99 });
        const tip = out.scale(0.48).add(.{ .y = 0.88 });
        const left = (cell_at.x + 0.5) / sheet_size;
        const right = (cell_at.x + cell_at.w - 0.5) / sheet_size;
        const low = (cell_at.y + cell_at.h - 0.5) / sheet_size;
        const high = (cell_at.y + 0.5) / sheet_size;
        const base = side.scale(if (dry) 0.61 else 0.86);
        b.smoothUvTri(.{ root.sub(base), root.add(base), top.add(side) }, .{ foot, foot, tip }, .{ cool, cool, @splat(light) }, .{ .{ left, low }, .{ right, low }, .{ right, high } });
        b.smoothUvTri(.{ root.sub(base), top.add(side), top.sub(side) }, .{ foot, tip, tip }, .{ cool, @splat(light), @splat(light) }, .{ .{ left, low }, .{ right, high }, .{ left, high } });
    }
}

fn tuftModel(cell_at: Cell, height: f32, lean: f32, seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    grassFan(&b, cell_at, height, lean, seed);
    const model = rl.LoadModelFromMesh(b.finishIndexed());

    propart.plantSheet(model);

    return model;
}

const Bloom = struct { at: [3][2]f32, middle: [2]f32 };

const blooms = [2]Bloom{
    .{ .at = .{ .{ 0.5, 310.5 }, .{ 63.5, 310.5 }, .{ 32, 256.5 } }, .middle = .{ 32, 292.5 } },
    .{ .at = .{ .{ 95.5, 256.5 }, .{ 32.5, 256.5 }, .{ 64, 310.5 } }, .middle = .{ 64, 274.5 } },
};
const bloom_metre: f32 = 0.0031;
const bloom_leans = [3]f32{ 0.42, 0.95, 0.74 };
const fan_cell: Cell = .{ .x = 96, .y = 256, .w = 96, .h = 96 };
const fan_tips = [2][2]f32{ .{ 12, 10 }, .{ 82, 15 } };

fn flowerModel(kind: usize, height: f32, seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    const bloom = blooms[kind];
    const up: Vec3 = .{ .y = 1 };

    for (0..2) |i| {
        const key: i32 = @intCast(i);
        const turn = @as(f32, @floatFromInt(i)) * 1.9 + hash(key, 21, seed);
        const across: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const out: Vec3 = .{ .x = -across.z, .z = across.x };
        const tall = height * (if (i == 0) @as(f32, 1) else 0.74);
        const rise = up.scale(0.94).add(out.scale(0.34)).scale(tall);
        const side = across.scale(tall * (if (i == 0) @as(f32, 0.44) else 0.60));
        const root = out.scale(height * 0.03);
        const fan = [3]Vec3{ root, root.add(rise).add(side), root.add(rise).sub(side) };
        const light = up.scale(0.8).add(out.scale(0.6));
        const low = scaled(.{ 255, 255, 255 }, 0.56);

        b.smoothUvTri(fan, .{ up, light.add(across.scale(0.5)).normalize(), light.sub(across.scale(0.5)).normalize() }, .{ low, @splat(246), @splat(246) }, .{
            .{ (fan_cell.x + 48) / sheet_size, (fan_cell.y + 95.5) / sheet_size },
            .{ (fan_cell.x + 95.5) / sheet_size, (fan_cell.y + 0.5) / sheet_size },
            .{ (fan_cell.x + 0.5) / sheet_size, (fan_cell.y + 0.5) / sheet_size },
        });

        for (fan_tips[0 .. 2 - i], 0..) |tip, j| {
            const mark: i32 = @intCast(i * 2 + j);
            const u = tip[0] / 48 - 1;
            const v = 1 - tip[1] / 96;
            const spot = root.add(rise.scale(v)).add(side.scale(u));
            const away = (Vec3{ .x = spot.x - root.x, .z = spot.z - root.z }).normalize();
            const face = up.add(away.scale(bloom_leans[@intCast(mark)] + 0.12 * hash(mark, 23, seed))).normalize();
            const right = face.cross(.{ .x = @cos(hash(mark, 24, seed) * 6.283), .z = @sin(hash(mark, 24, seed) * 6.283) }).normalize();
            const ahead = right.cross(face);
            const size = bloom_metre * (0.90 + 0.26 * hash(mark, 25, seed));
            const tone = 0.86 + 0.14 * hash(mark, 26, seed);
            const crease = [2]f32{ (bloom.at[0][0] + bloom.at[1][0]) / 2, bloom.at[0][1] };
            const halves = [2][3][2]f32{ .{ bloom.at[0], crease, bloom.at[2] }, .{ crease, bloom.at[1], bloom.at[2] } };
            const cupped = mark == 0;
            const parts: []const [3][2]f32 = if (cupped) &halves else &.{bloom.at};

            for (parts) |part| {
                var p: [3]Vec3 = undefined;
                var n: [3]Vec3 = undefined;
                var uv: [3][2]f32 = undefined;

                for (part, 0..) |at, k| {
                    const arm = right.scale((at[0] - bloom.middle[0]) * size).add(ahead.scale((at[1] - bloom.middle[1]) * size));
                    const lift = if (cupped) @abs(at[0] - bloom.middle[0]) * size * 0.30 else 0.006;

                    p[k] = spot.add(face.scale(lift)).add(arm);
                    n[k] = face.sub(arm.scale(0.45 / (size * 36))).normalize();
                    uv[k] = .{ at[0] / sheet_size, at[1] / sheet_size };
                }

                b.smoothUvTri(p, n, @splat(scaled(.{ 255, 255, 255 }, tone)), uv);
            }
        }
    }

    const model = rl.LoadModelFromMesh(b.finish());

    propart.plantSheet(model);

    return model;
}

fn litterModel(seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    const leaves = [_]Cell{ .{ .x = 254, .y = 450, .w = 36, .h = 62 }, .{ .x = 318, .y = 450, .w = 36, .h = 62 }, .{ .x = 382, .y = 450, .w = 36, .h = 62 } };

    // In Forest Camp we scatter the other six quads as standing grass.
    // Custom woodland maps keep their original three-card fan.
    const woodland = terrain.current == .forest;
    if (woodland and !forestCamp()) grassFan(&b, fan_cell, 0.19, 0.43, seed);
    const leaves_n: usize = if (forestCamp()) 1 else if (woodland) 4 else 7;
    for (0..leaves_n) |i| {
        const ang = @as(f32, @floatFromInt(i)) * 2.1 + @as(f32, @floatFromInt(seed));
        const rad = hash(@intCast(i), 31, seed) * 0.35;
        const middle: Vec3 = .{ .x = @cos(ang) * rad, .y = 0.026 + @as(f32, @floatFromInt(i)) * 0.002, .z = @sin(ang) * rad };
        const rot = hash(@intCast(i), 33, seed) * 6.283;
        const l: f32 = 0.036 + hash(@intCast(i), 35, seed) * 0.022;
        const along: Vec3 = .{ .x = @cos(rot) * l, .z = @sin(rot) * l };
        const across: Vec3 = .{ .x = -along.z * 0.58, .z = along.x * 0.58 };
        const curl: Vec3 = .{ .y = l * (0.2 + 0.3 * hash(@intCast(i), 37, seed)) };
        const light: u8 = @intFromFloat(196 + 58 * hash(@intCast(i), 39, seed));

        sheetCard(&b, .{ middle.sub(along).sub(across), middle.sub(along).add(across).add(curl), middle.add(along).add(across), middle.add(along).sub(across).add(curl) }, .{ .y = 1 }, leaves[i % leaves.len], @splat(light));
    }

    const model = rl.LoadModelFromMesh(b.finish());

    propart.plantSheet(model);

    return model;
}

fn forestCamp() bool {
    return terrain.current == .forest and shared.maps.stage == null;
}

fn frontierTown() bool {
    return terrain.current == .desert and shared.maps.stage == null;
}

// Each sprig has a woody stem in the shared plant sheet. Gather their
// roots together and splay the shorter outer branches away from the crown.
fn sageModel() rl.Model {
    var b: mesh.Builder = .{};
    const count: usize = switch (propart.nearDetail()) {
        0 => 5,
        1 => 7,
        else => 10,
    };
    for (0..count) |i| {
        const k: i32 = @intCast(i);
        const a = @as(f32, @floatFromInt(i)) * 2.39996 + 0.35 * hash(k, 27, 33);
        const out: Vec3 = .{ .x = @cos(a), .z = @sin(a) };
        const side = (Vec3{ .x = -out.z, .z = out.x }).scale(0.22 + hash(k, 28, 32) * 0.09);
        const spread: f32 = if (i < 2) 0.11 else 0.27 + 0.13 * hash(k, 28, 30);
        const root = out.scale(spread * 0.105).add(.{ .y = -0.02 });
        const tip = root.add(out.scale(spread)).add(.{ .y = 0.74 - spread * 0.79 + 0.06 * hash(k, 30, 31) });
        const chart: Cell = if (i >= 2 and i % 3 == 2)
            .{ .x = 1, .y = 321, .w = 318, .h = 190 }
        else
            .{ .x = if (i % 2 == 0) 1 else 257, .y = 1, .w = 254, .h = 318 };
        const normal = out.scale(0.58).add(.{ .y = 0.82 });
        const shade = scaled(.{ 220, 216, 209 }, 0.78 + 0.22 * hash(k, 24, 31));

        const foot = side.scale(0.72);
        sheetCard(&b, .{ root.sub(foot), root.add(foot), tip.add(side), tip.sub(side) }, normal, chart, shade);
    }
    // One two-face mat of fallen twigs follows the same ground tangent
    // as the woody base. Reuse the brush chart and the sage draw.
    sheetCard(&b, .{
        .{ .x = -0.34, .y = 0.043, .z = 0.35 },
        .{ .x = 0.39, .y = 0.046, .z = 0.29 },
        .{ .x = 0.30, .y = 0.044, .z = -0.33 },
        .{ .x = -0.36, .y = 0.049, .z = -0.38 },
    }, .{ .y = 1 }, .{ .x = 321, .y = 321, .w = 190, .h = 190 }, .{ 133, 127, 124 });

    const model = rl.LoadModelFromMesh(b.finishIndexed());
    propart.sageSheet(model);
    return model;
}

fn frontier() bool {
    return terrain.current == .desert or terrain.current == .desert_race;
}

var biome_size: usize = 0;

fn loadBiome() ?rl.Image {
    if (shared.maps.stage != null or models.ground_n == 0) return null;

    // Stock arena cover uses its original biomes regardless of later material edits.
    const png: []const u8 = switch (terrain.current) {
        inline .alpine, .construction, .desert, .forest, .islands, .japan => |map| @embedFile("cover_biomes/" ++ @tagName(map) ++ ".png"),
        else => return null,
    };
    const image = rl.LoadImageFromMemory(".png", png.ptr, @intCast(png.len));
    if (image.data == null) return null;
    if (image.width != image.height or image.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE) {
        rl.UnloadImage(image);
        return null;
    }

    biome_size = @intCast(image.width);

    return image;
}

fn biomeTexel(x: f32, z: f32) ?usize {
    const n: f32 = @floatFromInt(biome_size);
    const fx = (x + models.ground_extent) / (2 * models.ground_extent) * n;
    const fz = (z + models.ground_extent) / (2 * models.ground_extent) * n;

    if (fx < 0 or fz < 0 or fx >= n or fz >= n) return null;

    return @as(usize, @intFromFloat(fz)) * biome_size + @as(usize, @intFromFloat(fx));
}

fn groundClass(x: f32, z: f32, biome: ?[*]const u8) Class {
    if (biome) |pixels| {
        if (biomeTexel(x, z)) |i| return @fromBackingInt(@intCast(pixels[i]));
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

    if (shared.maps.current()) |d| conf = d.scatter;

    if (terrain.current == .facility) conf.enabled = false;

    pebbles.model = pebbleModel(if (forestCamp()) .{ 92, 86, 76 } else .{ 122, 108, 86 });
    stones.model = pebbleModel(.{ 96, 94, 90 });
    if (forestCamp()) {
        flowers[0].model = meadowModel(false);
        flowers[1].model = meadowModel(true);
    } else if (terrain.current == .forest) {
        // Use the existing six-triangle bloom slots for mixed meadow grasses.
        flowers[0].model = tuftModel(fan_cell, 0.26, 0.24, 3);
        flowers[1].model = tuftModel(fan_cell, 0.31, 0.34, 4);
    } else if (frontierTown()) {
        flowers[0].model = sageModel();
    } else {
        flowers[0].model = flowerModel(0, 0.27, 3);
        flowers[1].model = flowerModel(1, 0.25, 4);
    }
    const straw: Cell = .{ .x = 240, .y = 352, .w = 128, .h = 96 };
    litter.model = if (frontierTown()) tuftModel(straw, 0.49, 0.32, 17) else if (frontier()) tuftModel(straw, 0.30, 0.18, 17) else litterModel(5);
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
            if (terrain.current == .japan and shared.maps.japan.gravelLot(x, z)) return null;

            const lawn = terrain.current == .japan and !assets.mobile;
            const flower_rate = if (lawn) 0.34 * terrain.smooth(0.38, 0.56, patch) else conf.flowers * 0.16 * terrain.smooth(0.55, 0.75, patch);
            const litter_rate = conf.litter * (if (prop) @as(f32, 0.3) else 0.02);

            if (roll < flower_rate) {
                set = if (pick > @as(f32, if (lawn) 0.12 else 0.5)) 1 else 0;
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

// Preserve the full width of Main Street, the four cross streets and plaza.
fn streetGap(x: f32, z: f32) f32 {
    const dx = x - terrain.town_center[0];
    const dz = z - terrain.town_center[1];
    var gap = terrain.roadDistance(x, z) - terrain.road_half;
    if (@abs(dx) < terrain.town_half[0] + 2) gap = @min(gap, @min(@abs(dz + 28), @abs(dz - 30)) - 3.5);
    if (@abs(dz) < terrain.town_half[1] + 2) gap = @min(gap, @min(@abs(dx + 34), @abs(dx - 42)) - 3.5);

    const mx = x - terrain.market[0];
    const mz = z - terrain.market[1];
    return @min(gap, @sqrt(mx * mx + mz * mz) - terrain.market[2]);
}

fn frontierSite(x: f32, z: f32) bool {
    if (@abs(x) > terrain.play or @abs(z) > terrain.play or blocked(x, z)) return false;
    const gap = streetGap(x, z);
    if (gap < 0.58) return false;
    if (z < -46 and z > -57 and x > -52 and x < 14 and @abs(z + 51.6 + 0.8 * @sin(x * 0.075 + 1)) < 3.1) return false;
    if (z > -46 and z < 24 and @abs(x + 5 + 1.5 * @sin(z * 0.09)) < 3.1) return false;
    if (x > -18 and x < 15 and @abs(z + 2.6 - 0.256 * x + 0.9 * @sin(x * 0.21)) < 1.65) return false;
    if (terrain.townMask(x, z) > 0.94 and !nearProp(x, z)) return false;
    for (shared.jumppads.forMap(.desert)) |pad| {
        if (@abs(x - pad.x) < 2.4 and @abs(z - pad.z) < 2.4) return false;
    }
    if (terrain.sea()) |s| {
        if (s.offshore(x, z) > -0.8) return false;
    }
    return true;
}

fn frontierPlant(x: f32, z: f32, yaw: f32, scale: f32, sage: bool) ?Item {
    const n = terrain.normal(x, z);
    if (n.y < 0.82) return null;

    // Fit the feet to the local tangent plane while stems stay upright.
    var basis = mesh.Basis.yawed(yaw);
    basis.x.y = -n.dot(basis.x) / n.y;
    basis.z.y = -n.dot(basis.z) / n.y;
    const pos: Vec3 = .{ .x = x, .z = z, .y = terrain.height(x, z) - 0.026 };

    return .{ .m = mesh.transform(pos, basis, scale), .x = x, .z = z, .set = if (sage) 0 else 4 };
}

// This runs once when baking cover, before the ordinary spatial sort.
// Each original 30-face pebble group funds a 6-face stone, a 12-face
// sage and two 6-face straw tufts on Low. Single tufts stay at six faces.
fn frontierPatch(list: *std.ArrayList(Item), ix: i32, iz: i32, it: Item) !void {
    const gpa = std.heap.page_allocator;
    const single = it.set == 4;
    if (!single) try list.append(gpa, it);
    const angle = hash(ix, iz, 14) * 6.283;
    const size = 0.89 + 0.60 * hash(ix, iz, 15);
    const sage = !single and hash(ix, iz, 16) < 0.68;
    var centre_plant: ?Item = null;

    // A road sample pays for its own shoulder. Elsewhere search a short
    // spiral for shelter at a wall or rock, leaving gaps in the open sand.
    const line = terrain.roadLine(it.z);
    const side: f32 = if (it.x < line) -1 else 1;
    const road = @abs(it.x - line) < terrain.road_half + 0.8;
    if (road and terrain.townMask(it.x, it.z) > 0.5) return;
    const shoulder = line + side * (terrain.road_half + 0.93 + 5.2 * hash(ix, iz, 17));
    const base = if (road) shoulder else it.x;
    for (0..12) |i| {
        const fi: f32 = @floatFromInt(i);
        const a = angle + fi * 2.39996;
        const x = base + @cos(a) * fi * 0.38;
        const z = it.z + @sin(a) * fi * 0.38;
        if (!frontierSite(x, z)) continue;
        if (i < 5 and !nearProp(x, z) and streetGap(x, z) > 2.8) continue;
        centre_plant = frontierPlant(x, z, angle, size, sage);
        if (centre_plant != null) break;
    }
    const plant = centre_plant orelse return;
    try list.append(gpa, plant);
    if (single) return;

    for (0..2) |j| {
        const salt: u32 = @intCast(j * 8);
        const distance = (0.33 + 0.52 * hash(ix, iz, 21 + salt)) * size;
        const scale = (0.58 + 0.54 * hash(ix, iz, 22 + salt)) * size;
        const yaw = hash(ix, iz, 23 + salt) * 6.283;
        for (0..4) |k| {
            const a = angle + @as(f32, @floatFromInt(j)) * 1.73 + @as(f32, @floatFromInt(k)) * 2.4;
            const x = plant.x + @cos(a) * distance;
            const z = plant.z + @sin(a) * distance;
            if (!frontierSite(x, z)) continue;
            const tuft = frontierPlant(x, z, yaw, scale, false) orelse continue;
            try list.append(gpa, tuft);
            break;
        }
    }
}

// A short strip of bent blades follows the terrain tangent. Randomize each
// strip in the group separately so neighbouring tips break up the skyline.
fn meadowModel(tall: bool) rl.Model {
    var b: mesh.Builder = .{};
    const w: f32 = if (tall) 0.25 else 0.29;
    const h: f32 = if (tall) 0.30 else 0.158;
    const base: palette.Rgb = if (tall) .{ 69, 82, 75 } else .{ 75, 85, 77 };
    const top: palette.Rgb = if (tall) .{ 141, 171, 162 } else .{ 157, 172, 151 };
    const u = (fan_cell.x + 1.0) / sheet_size;
    const v = (fan_cell.y + 1.0) / sheet_size;
    const a = (fan_cell.x + fan_cell.w - 1.0) / sheet_size;
    const d = (fan_cell.y + fan_cell.h - 1.0) / sheet_size;
    const left: Vec3 = .{ .x = -w * 0.83 };
    const right: Vec3 = .{ .x = w * 0.83 };
    const tip_l: Vec3 = .{ .x = -w, .y = h * 0.91, .z = -0.12 };
    const tip_r: Vec3 = .{ .x = w, .y = h, .z = -0.065 };
    const foot: Vec3 = .{ .y = 1 };
    const tip: Vec3 = .{ .y = 0.90, .z = 0.435 };
    b.smoothUvTri(.{ left, right, tip_r }, .{ foot, foot, tip }, .{ base, base, top }, .{ .{ u, d }, .{ a, d }, .{ a, v } });
    b.smoothUvTri(.{ left, tip_r, tip_l }, .{ foot, tip, tip }, .{ base, top, top }, .{ .{ u, d }, .{ a, v }, .{ u, v } });
    const model = rl.LoadModelFromMesh(b.finishIndexed());
    propart.plantSheet(model);
    return model;
}

// Spend the original pebble and litter budget on a broken verge. Sample
// only the original grass biome. Reject water, hard surfaces and cover.
fn meadowPatch(list: *std.ArrayList(Item), ix: i32, iz: i32, it: Item, biome: ?[*]const u8) !void {
    const gpa = std.heap.page_allocator;
    const stones_here = it.set == 2 or it.set == 3;
    if (@import("blades.zig").live()) return;
    if (stones_here or it.set == 4) try list.append(gpa, it);
    const faces: usize = if (stones_here) 30 else if (it.set == 4) 14 else 6;
    const fixed: usize = if (stones_here) 6 else if (it.set == 4) 2 else 0;
    const count = (faces * (2 + @as(usize, propart.nearDetail())) / 2 - fixed) / 2;
    const turn = hash(ix, iz, 112) * 6.283;
    var hub_x = it.x;
    var hub_z = it.z;
    var planted: usize = 0;
    // Find a grassy verge for samples on a trail. Once the hub is set,
    // spread the blades around it. Keep the ordinary per-set batch limits.
    for (0..count * 3 + 6) |i| {
        if (planted == count) break;
        const salt: u32 = @intCast(i * 6 + 130);
        const a = turn + 2.39996 * @as(f32, @floatFromInt(i));
        const seeking = planted == 0;
        // Give mature patches a full fringe of shorter, scattered blades.
        const spread: f32 = if (stones_here) 2.05 else 1.14;
        const r = if (seeking) @min(3.9, @as(f32, @floatFromInt(i)) * 0.38) else 0.15 + hash(ix, iz, salt) * spread;
        const x = hub_x + @cos(a) * r;
        const z = hub_z + @sin(a) * r;
        if (@abs(x) > terrain.play or @abs(z) > terrain.play or blocked(x, z)) continue;
        if (groundClass(x, z, biome) != .grass) continue;
        const y = terrain.height(x, z);
        if (terrain.sea()) |s| {
            if (s.offshore(x, z) > -0.28) continue;
        }
        const n = terrain.normal(x, z);
        if (n.y < 0.84) continue;
        if (seeking) {
            hub_x = x;
            hub_z = z;
        }
        var basis = mesh.Basis.yawed(a + hash(ix, iz, salt + 1) * 1.42);
        basis.x.y = -n.dot(basis.x) / n.y;
        basis.z.y = -n.dot(basis.z) / n.y;
        const scale = 0.69 + hash(ix, iz, salt + 2) * 0.70;
        const fringe = if (seeking) 0 else @min(r / spread, 1);
        basis.y.y *= 1.09 - 0.38 * fringe;
        const mat = mesh.transform(.{ .x = x, .y = y - 0.013, .z = z }, basis, scale);
        const dense = nearProp(x, z) or hash(ix, iz, salt + 3) < 0.34;
        try list.append(gpa, .{ .x = x, .z = z, .m = mat, .set = if (dense) 1 else 0 });
        planted += 1;
    }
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
            const it = cell(ix, iz, biome) orelse continue;
            if (frontierTown()) {
                frontierPatch(&list, ix, iz, it) catch return;
            } else if (forestCamp()) {
                meadowPatch(&list, ix, iz, it, biome) catch return;
            } else {
                list.append(gpa, it) catch return;
            }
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
                if (tennis.matted(it.x, it.z)) continue;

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

        r.drawStaticRange(model, vbos[vbo_now], base + start, len, two_sided, .all);
        start = sp.start;
        len = sp.count;
    }

    r.drawStaticRange(model, vbos[vbo_now], base + start, len, two_sided, .all);
}

pub fn refresh() void {
    centre = .{ .y = -1e6 };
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

    if (centre.y == -1e6 or d.x * d.x + d.z * d.z > 16) {
        centre = eye;
        rebuild(eye);
        upload();
    }

    r.setSway(4);
    r.grass_contact = @import("downwash.zig").grass();
    drawSet(r, 0, true);
    drawSet(r, 1, true);
    r.endGrassContact();
    // Standing straw needs the same two-sided leaf lighting as the sage.
    // The static leaf litter uses the ordinary unbent path.
    if (frontierTown()) drawSet(r, 4, true);
    r.setSway(0);
    drawSet(r, 2, false);
    drawSet(r, 3, false);
    if (!frontierTown()) drawSet(r, 4, true);
}
