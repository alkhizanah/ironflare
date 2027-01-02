const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const flora = @import("flora.zig");
const propart = @import("propart.zig");

const bigground = @import("bigground.zig");
const battle = shared.maps.battle;
const beds = shared.maps.battle_plants;
const Vec3 = shared.math.Vec3;

const step: f32 = 0.66;
const tile_cells = 12;
const tile: f32 = step * tile_cells;
const ring = 16;
const set_count = 9;
const sectors = 8;
const reach: f32 = if (assets.mobile) 27 else 46;
const nearest: f32 = if (assets.mobile) 9 else 13;
const max_items: usize = if (assets.mobile) 3200 else 9000;
const ceiling: f32 = reach + 3;

const Kind = enum(u8) { straw, blade, fern, pink, pale, pebble, short, herb, stone };
const Item = struct { x: f32, y: f32, z: f32, yaw: f32, size: f32, kind: Kind, far: f32 };
const Tile = struct { tx: i32 = std.math.maxInt(i32), tz: i32 = 0, n: u16 = 0, items: [tile_cells * tile_cells]Item = undefined };
const Span = struct { start: u32 = 0, count: u32 = 0 };

var models: [set_count]?rl.Model = @splat(null);
var tiles: []Tile = &.{};
var vbos: [3]c_uint = @splat(0);
var vbo_now: usize = 0;
var flat: [][16]f32 = &.{};
var spans: [set_count][sectors]Span = undefined;
var centre: Vec3 = .{ .y = -1e6 };
var stale = true;
var rush = false;

fn hash(x: i32, z: i32, salt: u32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x9e3779b1 ^ @as(u32, @bitCast(z)) *% 0x85ebca77 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

const Cut = struct { x: f32, y: f32, w: f32, h: f32 };

fn card(b: *mesh.Builder, corners: [4]Vec3, foot: Vec3, crown: Vec3, cut: Cut, low: [3]u8, high: [3]u8) void {
    const left = (cut.x + 0.5) / 512;
    const top = (cut.y + 0.5) / 512;
    const right = (cut.x + cut.w - 0.5) / 512;
    const base = (cut.y + cut.h - 0.5) / 512;

    b.smoothUvTri(.{ corners[0], corners[1], corners[2] }, .{ foot, foot, crown }, .{ low, low, high }, .{ .{ left, base }, .{ right, base }, .{ right, top } });
    b.smoothUvTri(.{ corners[0], corners[2], corners[3] }, .{ foot, crown, crown }, .{ low, high, high }, .{ .{ left, base }, .{ right, top }, .{ left, top } });
}

const Shape = struct { cut: Cut, cards: usize, height: f32, lean: f32, out: f32 = -0.06, wide: f32 = 1, grass: bool = false, low: [3]u8, high: [3]u8 };

fn tuft(s: Shape, seed: u32) rl.Model {
    var b: mesh.Builder = .{};
    const half = s.height * s.wide * s.cut.w / s.cut.h / 2;

    // One splayed low fan sits between the upright blades on richer tiers.
    // Mobile Low uses the same number of quads and the same scatter slots.
    const extra = s.cards * @as(usize, propart.nearDetail()) / 2;
    for (0..s.cards + extra) |i| {
        const k: i32 = @intCast(i);
        const turn = (@as(f32, @floatFromInt(i)) + 0.35 * hash(k, 21, seed)) * (if (s.lean > 0.4) @as(f32, 6.2832) else 3.1416) / @as(f32, @floatFromInt(s.cards));
        const across: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const out: Vec3 = .{ .x = -across.z, .z = across.x };
        const tall = s.height * (0.78 + 0.34 * hash(k, 23, seed)) * @as(f32, if (i < s.cards) 1 else 0.67);
        if (s.grass and !assets.mobile) {
            const fringe = i >= s.cards;
            const radius: f32 = if (fringe) 0.28 else 0.10;
            const fan: f32 = if (fringe) 0.41 else 0.09;
            const root = out.scale(s.height * radius).sub(.{ .y = 0.035 });
            const arc = (hash(k, 29, seed) - 0.5) * 0.42;
            const top = root.add(out.scale(tall * (s.lean + fan))).add(across.scale(tall * arc)).add(.{ .y = tall });
            const base = across.scale(half * (0.54 + 0.18 * hash(k, 27, seed)));
            const side = across.scale(half * (0.87 + 0.22 * hash(k, 27, seed))).add(.{ .y = tall * arc * 0.60 });
            const warmth = hash(k, 31, seed);
            const foot = dyed(s.low, .{ 0.68, 0.79, 0.89 });
            const tip = dyed(s.high, .{ 0.90 + warmth * 0.28, 1.05 + warmth * 0.06, 1.03 - warmth * 0.17 });
            const tip_normal = out.scale(0.52 + fan).add(.{ .y = 0.82 }).normalize();

            card(&b, .{ root.sub(base), root.add(base), top.add(side), top.sub(side) }, .{ .y = 1 }, tip_normal, s.cut, foot, tip);
            continue;
        }

        const spread: f32 = if (s.lean > 0.4) 0 else if (i < s.cards) 0.25 else 0.48;
        const root = out.scale(s.height * (s.out + spread)).sub(.{ .y = 0.03 });
        const top = root.add(out.scale(tall * s.lean)).add(.{ .y = tall });
        const side = across.scale(half * (0.81 + 0.21 * hash(k, 27, seed)));

        card(&b, .{ root.sub(side), root.add(side), top.add(side), top.sub(side) }, .{ .y = 1 }, out.scale(0.35).add(.{ .y = 0.94 }).normalize(), s.cut, s.low, s.high);
    }

    const model = rl.LoadModelFromMesh(b.finishIndexed());

    propart.plantSheet(model);

    return model;
}

fn dyed(tone: [3]u8, k: [3]f32) [3]u8 {
    var out: [3]u8 = undefined;

    for (&out, tone, k) |*o, b, t| o.* = @intFromFloat(std.math.clamp(@as(f32, @floatFromInt(b)) * t, 0, 255));

    return out;
}

fn pebble(stone: [3]f32) rl.Model {
    var b: mesh.Builder = .{};

    for (0..3) |i| {
        const fi: f32 = @floatFromInt(i);
        const middle: Vec3 = .{ .x = @cos(fi * 2.3) * 0.13 * fi, .z = @sin(fi * 2.3) * 0.11 * fi };
        const s = 0.085 - fi * 0.02;
        const tone: u8 = @intFromFloat(146 + 26 * hash(@intCast(i), 3, 5));
        const top = dyed(.{ tone, tone - 6, tone - 18 }, stone);
        const foot = dyed(.{ tone / 2 + 8, tone / 2 + 3, tone / 2 - 6 }, stone);
        const apex = middle.add(.{ .x = s * 0.1, .y = s * 0.7 });

        for (0..6) |k| {
            const a = @as(f32, @floatFromInt(k)) * 1.0472 + fi;
            const c = a + 1.0472;
            const p = middle.add(.{ .x = @cos(a) * s, .y = -0.01, .z = @sin(a) * s * 0.8 });
            const q = middle.add(.{ .x = @cos(c) * s, .y = -0.01, .z = @sin(c) * s * 0.8 });

            b.smoothTri(.{ apex, q, p }, .{ .{ .y = 1 }, (Vec3{ .x = @cos(c), .y = 0.5, .z = @sin(c) }).normalize(), (Vec3{ .x = @cos(a), .y = 0.5, .z = @sin(a) }).normalize() }, .{ top, foot, foot });
        }
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn daisies(green: battle.Tint, seed: u32, heads: usize) rl.Model {
    var b: mesh.Builder = .{};
    const stem: Cut = .{ .x = 330, .y = 139, .w = 38, .h = 115 };
    const flower: Cut = .{ .x = 47, .y = 257, .w = 35, .h = 34 };

    for (0..heads) |i| {
        const k: i32 = @intCast(i);
        const angle = (@as(f32, @floatFromInt(i)) + 0.6 * hash(k, 31, seed)) * 2.399;
        const out = 0.1 + 0.34 * hash(k, 33, seed);
        const foot: Vec3 = .{ .x = @cos(angle) * out, .y = -0.02, .z = @sin(angle) * out };
        const tall = 0.2 + 0.2 * hash(k, 35, seed);
        const top = foot.add(.{ .x = @cos(angle) * 0.05, .y = tall, .z = @sin(angle) * 0.05 });
        const turn = hash(k, 37, seed) * 6.283;
        const across: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const side = across.scale(tall * 0.16);
        const up = (Vec3{ .x = (hash(k, 39, seed) - 0.5) * 1.1, .y = 1, .z = (hash(k, 41, seed) - 0.5) * 1.1 }).normalize();
        const right = up.cross(.{ .x = -across.z, .z = across.x }).normalize();
        const ahead = right.cross(up);
        const half = 0.034 + 0.012 * hash(k, 43, seed);
        const white: [3]u8 = .{ 255, 255, 255 };

        card(&b, .{ foot.sub(side), foot.add(side), top.add(side), top.sub(side) }, .{ .y = 1 }, .{ .y = 1 }, stem, green.low, green.high);
        card(&b, .{ top.sub(right.scale(half)).sub(ahead.scale(half)), top.add(right.scale(half)).sub(ahead.scale(half)), top.add(right.scale(half)).add(ahead.scale(half)), top.sub(right.scale(half)).add(ahead.scale(half)) }, .{ .y = 1 }, .{ .y = 1 }, flower, white, white);
    }

    const model = rl.LoadModelFromMesh(b.finishIndexed());

    propart.plantSheet(model);

    return model;
}

fn cobble(tone: [3]f32) rl.Model {
    var b: mesh.Builder = .{};
    const around = 7;
    const layers = [_][2]f32{ .{ 1, -0.3 }, .{ 0.9, 0.26 }, .{ 0.5, 0.56 } };
    var points: [layers.len][around]Vec3 = undefined;
    var tints: [layers.len][around][3]u8 = undefined;

    for (layers, 0..) |layer, j| {
        for (0..around) |i| {
            const k: i32 = @intCast(i);
            const angle = (@as(f32, @floatFromInt(i)) + 0.5 * hash(k, 51, 5)) * std.math.tau / around;
            const out = layer[0] * (0.74 + 0.42 * hash(k, 53, 5));
            const shade = (128 + 34 * hash(k, @intCast(55 + j), 5)) * ([_]f32{ 0.46, 0.84, 1.08 })[j];

            points[j][i] = .{ .x = @cos(angle) * out, .y = layer[1] + 0.14 * (hash(k, @intCast(61 + j), 5) - 0.5), .z = @sin(angle) * out * 0.78 };
            tints[j][i] = dyed(.{ @intFromFloat(shade), @intFromFloat(shade * 0.95), @intFromFloat(shade * 0.87) }, tone);
        }
    }

    const crown: Vec3 = .{ .x = 0.08, .y = 0.64, .z = -0.05 };
    const crest = dyed(.{ 172, 164, 150 }, tone);

    for (0..around) |i| {
        const n = (i + 1) % around;

        for (0..layers.len - 1) |j| {
            facet(&b, .{ points[j + 1][i], points[j + 1][n], points[j][n] }, .{ tints[j + 1][i], tints[j + 1][n], tints[j][n] });
            facet(&b, .{ points[j + 1][i], points[j][n], points[j][i] }, .{ tints[j + 1][i], tints[j][n], tints[j][i] });
        }

        facet(&b, .{ crown, points[layers.len - 1][n], points[layers.len - 1][i] }, .{ crest, tints[layers.len - 1][n], tints[layers.len - 1][i] });
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn facet(b: *mesh.Builder, p: [3]Vec3, c: [3][3]u8) void {
    const face = p[1].sub(p[0]).cross(p[2].sub(p[0])).normalize();
    var n: [3]Vec3 = undefined;

    for (&n, p) |*o, at| o.* = face.scale(0.6).add((Vec3{ .x = at.x, .y = at.y + 0.3, .z = at.z }).normalize().scale(0.4)).normalize();

    b.smoothTri(p, n, c);
}

fn stony(kind: Kind) bool {
    return kind == .pebble or kind == .stone;
}

fn load(turf: battle.Turf) void {
    const gpa = std.heap.page_allocator;

    tiles = gpa.alloc(Tile, ring * ring) catch return;
    flat = gpa.alloc([16]f32, max_items) catch return;

    for (tiles) |*t| t.* = .{};

    const blades: Cut = .{ .x = 244, .y = 354, .w = 122, .h = 92 };
    const green: Cut = .{ .x = 100, .y = 258, .w = 87, .h = 92 };

    models[@backingInt(Kind.straw)] = tuft(.{ .grass = true, .cut = blades, .cards = 3, .height = 0.44, .lean = 0.2, .wide = 1.25, .low = turf.straw.low, .high = turf.straw.high }, 3);
    models[@backingInt(Kind.blade)] = tuft(.{ .grass = true, .cut = green, .cards = 3, .height = 0.42, .lean = 0.18, .low = turf.blade.low, .high = turf.blade.high }, 7);
    models[@backingInt(Kind.fern)] = tuft(.{ .cut = .{ .x = 94, .y = 356, .w = 60, .h = 154 }, .cards = 5, .height = 0.72, .lean = 0.75, .low = turf.fern.low, .high = turf.fern.high }, 11);
    if (!assets.mobile) {
        if (flora.fern()) |real| {
            if (models[@backingInt(Kind.fern)]) |plain| rl.UnloadModel(plain);

            models[@backingInt(Kind.fern)] = real;
        }
    }

    models[@backingInt(Kind.herb)] = tuft(.{ .cut = .{ .x = 0, .y = 3, .w = 126, .h = 121 }, .cards = 4, .height = 0.36, .lean = 0.55, .low = turf.herb.low, .high = turf.herb.high }, 23);
    models[@backingInt(Kind.stone)] = cobble(turf.pebble);
    if (turf.daisies) models[@backingInt(Kind.pink)] = daisies(turf.herb, 13, 6) else models[@backingInt(Kind.pink)] = tuft(.{ .cut = .{ .x = 192, .y = 262, .w = 96, .h = 90 }, .cards = 2, .height = 0.4, .lean = 0.1, .low = .{ 190, 190, 190 }, .high = .{ 255, 255, 255 } }, 13);
    if (turf.daisies) models[@backingInt(Kind.pale)] = daisies(turf.herb, 17, 4) else models[@backingInt(Kind.pale)] = tuft(.{ .cut = .{ .x = 290, .y = 262, .w = 92, .h = 90 }, .cards = 2, .height = 0.36, .lean = 0.1, .low = .{ 190, 190, 190 }, .high = .{ 255, 255, 255 } }, 17);
    models[@backingInt(Kind.pebble)] = pebble(turf.pebble);
    models[@backingInt(Kind.short)] = tuft(.{ .grass = true, .cut = green, .cards = 3, .height = 0.21, .lean = 0.3, .wide = 1.7, .low = turf.blade.low, .high = turf.blade.high }, 19);

    for (&vbos) |*v| v.* = rlgl.rlLoadVertexBuffer(null, @intCast(max_items * 64), true);

    if (!@import("models.zig").low_sun) return;

    for (models, 0..) |model, k| {
        if (stony(@fromBackingInt(@intCast(k)))) continue;

        const made = model orelse continue;
        const tint = &made.materials[0].maps[0].color;
        const light = dyed(.{ tint.r, tint.g, tint.b }, .{ 0.44, 0.50, 0.46 });

        tint.r = light[0];
        tint.g = light[1];
        tint.b = light[2];
    }
}

pub fn unload() void {
    const gpa = std.heap.page_allocator;

    for (&models) |*m| {
        if (m.*) |model| rl.UnloadModel(model);

        m.* = null;
    }

    for (&vbos) |*v| {
        if (v.* != 0) rlgl.rlUnloadVertexBuffer(v.*);

        v.* = 0;
    }

    gpa.free(tiles);
    gpa.free(flat);
    tiles = &.{};
    flat = &.{};
    centre = .{ .y = -1e6 };
    stale = true;
}

fn choose(island: *const battle.Map, x: f32, z: f32, h: f32, ix: i32, iz: i32) ?Kind {
    const growth = bigground.growthAt(x, z);

    if (growth == .bare and h > island.sea_level + 4.6) return null;

    const smooth = shared.terrain.smooth;
    const fbm = shared.terrain.fbm;
    const roll = hash(ix, iz, 3);
    const pick = hash(ix, iz, 6);
    const strewn = if (assets.mobile) 0.3 else smooth(0.4, 0.64, fbm(x * 0.11 - 4, z * 0.11 + 8));

    if (growth == .cinder) {
        if (pick < 0.22 * smooth(0.52, 0.64, fbm(x * 0.045 + 13, z * 0.045 + 7))) return .straw;
        if (roll > 0.025 + 0.1 * strewn) return null;

        return if (!assets.mobile and pick > 0.45) .stone else .pebble;
    }

    if (h < island.sea_level + 4.6) {
        if (roll > 0.012 + 0.05 * strewn) return null;

        return if (!assets.mobile and pick > 0.6) .stone else .pebble;
    }

    if (growth == .stony) return if (roll < 0.05) .pebble else null;

    const thick = smooth(0.36, 0.6, fbm(x * 0.17 + 5, z * 0.17 - 2));
    const odd = hash(ix, iz, 9);

    if (growth == .lawn or growth == .wood) {
        if (!assets.mobile and odd < 0.006) return .stone;
        if (odd > 1 - @as(f32, if (assets.mobile) 0.1 else 0.26) * smooth(0.48, 0.62, fbm(x * 0.085 + 61, z * 0.085 - 17))) return .herb;
    }

    switch (growth) {
        .lawn, .wood => {
            if (growth == .wood and pick < 0.2 + 0.3 * thick) return if (roll < 0.06 + 0.4 * thick) .fern else null;

            const bloom = smooth(0.55, 0.68, fbm(x * 0.062 + 9, z * 0.062 + 31));

            if (pick < 0.3 * bloom) return if (roll < island.look.turf.?.flowers * 1.6) (if (fbm(x * 0.021 - 7, z * 0.021 + 3) < 0.47) .pink else .pale) else null;
            if (roll > 0.42 + 0.5 * thick) return null;

            return if (pick > if (assets.mobile) 0.97 - 0.42 * thick else 0.9 - 0.52 * thick) .blade else .short;
        },
        else => {
            const cover: f32 = if (growth == .worn) 0.2 else 0.85;

            if (roll < cover * thick) return if (pick < 0.6 - 0.35 * thick) .short else .straw;
            if (growth == .straw and roll < 0.5) return .short;

            return if (roll > 0.982) .pebble else null;
        },
    }
}

fn heft(kind: Kind, x: f32, z: f32, roll: f32) f32 {
    const patch = shared.terrain.smooth(0.34, 0.62, shared.terrain.fbm(x * 0.09 + 40, z * 0.09 - 12));

    return switch (kind) {
        .short => 0.75 + 0.5 * roll + 0.25 * patch,
        .straw => 0.34 + 0.24 * patch + roll * roll * roll * (0.35 + 0.6 * patch),
        .pink, .pale => if (bigground.map().look.turf.?.daisies) 0.8 + 0.5 * roll else 0.45 + 0.3 * roll,
        .herb => 0.6 + 0.5 * roll + 0.2 * patch,
        .stone => 0.045 + 0.06 * roll + 0.05 * roll * roll * roll,
        else => 0.5 + 0.42 * patch + roll * roll * (0.45 + 0.4 * patch),
    };
}

fn fill(t: *Tile, tx: i32, tz: i32) void {
    const island = bigground.map();

    t.* = .{ .tx = tx, .tz = tz };

    for (0..tile_cells) |j| {
        for (0..tile_cells) |i| {
            const ix = tx * tile_cells + @as(i32, @intCast(i));
            const iz = tz * tile_cells + @as(i32, @intCast(j));
            const x = (@as(f32, @floatFromInt(ix)) + hash(ix, iz, 1)) * step;
            const z = (@as(f32, @floatFromInt(iz)) + hash(ix, iz, 2)) * step;
            const h = island.height(x, z);

            if (h < island.sea_level + 1.6) continue;

            const mown = beds.onLawn(x, z);

            if (beds.taken(x, z, 0) and !mown) continue;

            var kind = choose(island, x, z, h, ix, iz) orelse continue;

            if (mown) {
                const growth = bigground.growthAt(x, z);

                if (growth == .stony or growth == .cinder or stony(kind)) continue;
                if (kind == .blade or kind == .straw) kind = .short;
            }

            if (!flora.off() and (kind == .short or kind == .blade or kind == .straw)) continue;

            if (island.roadGap(x, z) < 4.4) continue;

            const dx = island.height(x + 0.5, z) - island.height(x - 0.5, z);
            const dz = island.height(x, z + 0.5) - island.height(x, z - 0.5);
            const slope = @sqrt(dx * dx + dz * dz);

            if (slope > 1.1) continue;
            if (slope > 0.4 and !stony(kind)) kind = .short;

            const size = heft(kind, x, z, hash(ix, iz, 5));
            const limit = if (kind == .short) nearest + (reach - nearest) * 0.3 else reach;

            t.items[t.n] = .{ .x = x, .y = h - 0.02 - slope * 0.1, .z = z, .yaw = hash(ix, iz, 4) * 6.283, .size = size, .kind = kind, .far = nearest + (limit - nearest) * hash(ix, iz, 8) };
            t.n += 1;
        }
    }
}

fn wrap(v: i32) usize {
    return @intCast(@mod(v, ring));
}

fn gather(eye: Vec3) void {
    const near: i32 = @intFromFloat(@ceil(reach / tile));
    const cx: i32 = @intFromFloat(@floor(eye.x / tile));
    const cz: i32 = @intFromFloat(@floor(eye.z / tile));
    const first = centre.y < -1e5;

    if (@max(@abs(eye.x - centre.x), @abs(eye.z - centre.z)) > tile * 2) rush = true;

    var left: usize = if (first) ring * ring else if (rush) 16 else 2;
    var d: i32 = 0;

    while (d <= near and left > 0) : (d += 1) {
        var tz = cz - d;

        while (tz <= cz + d and left > 0) : (tz += 1) {
            var tx = cx - d;

            while (tx <= cx + d and left > 0) : (tx += 1) {
                if (@max(@abs(tx - cx), @abs(tz - cz)) != d) continue;

                const t = &tiles[wrap(tz) * ring + wrap(tx)];

                if (t.tx == tx and t.tz == tz) continue;

                fill(t, tx, tz);
                stale = true;
                left -= 1;
            }
        }
    }

    if (left > 0) rush = false;
}

fn sectorOf(dx: f32, dz: f32) usize {
    const turn = std.math.atan2(dx, dz) / std.math.tau + 0.5;

    return @min(sectors - 1, @as(usize, @intFromFloat(turn * sectors)));
}

fn lay(eye: Vec3) void {
    const near: i32 = @intFromFloat(@ceil(reach / tile));
    const cx: i32 = @intFromFloat(@floor(eye.x / tile));
    const cz: i32 = @intFromFloat(@floor(eye.z / tile));
    var counts: [set_count][sectors]u32 = @splat(@splat(0));

    for (0..2) |pass| {
        if (pass == 1) {
            var at: u32 = 0;

            for (&spans, counts) |*row, count| {
                for (row, count) |*s, n| {
                    s.* = .{ .start = at, .count = 0 };
                    at += n;
                }
            }
        }

        var tz = cz - near;

        while (tz <= cz + near) : (tz += 1) {
            var tx = cx - near;

            while (tx <= cx + near) : (tx += 1) {
                const t = &tiles[wrap(tz) * ring + wrap(tx)];

                if (t.tx != tx or t.tz != tz) continue;

                for (t.items[0..t.n]) |it| {
                    const dx = it.x - eye.x;
                    const dz = it.z - eye.z;
                    const dy = @max(0, eye.y - it.y - 3);
                    const away = @sqrt(dx * dx + dy * dy + dz * dz);

                    if (away >= it.far) continue;

                    const k = @backingInt(it.kind);
                    const s = sectorOf(dx, dz);

                    if (pass == 0) {
                        counts[k][s] += 1;
                        continue;
                    }

                    const span = &spans[k][s];
                    const slot = span.start + span.count;

                    if (slot >= flat.len) continue;

                    const grown = it.size * (1 - shared.terrain.smooth(it.far * 0.62, it.far, away));
                    const m = mesh.transform(.{ .x = it.x, .y = it.y, .z = it.z }, mesh.Basis.yawed(it.yaw), @max(grown, 0.02));

                    const seed = if (it.kind == .fern and !flora.off()) 0.02 + it.yaw * 0.15 else m.m7;

                    flat[slot] = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, seed, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };
                    span.count += 1;
                }
            }
        }
    }

    const last = spans[set_count - 1][sectors - 1];
    const total = @min(flat.len, last.start + last.count);

    vbo_now = (vbo_now + 1) % vbos.len;

    if (total > 0) rlgl.rlUpdateVertexBuffer(vbos[vbo_now], flat.ptr, @intCast(total * 64), 0);
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (r.phase == .shadow) return;

    const island = bigground.map();
    const turf = island.look.turf orelse return;
    const floor = island.height(eye.x, eye.z);

    if (eye.y > floor + ceiling or floor < island.sea_level - 6 or !bigground.landNear(eye.x, eye.z, reach)) return;

    if (tiles.len == 0) load(turf);
    if (tiles.len == 0 or flat.len == 0) return;

    gather(eye);

    const dx = eye.x - centre.x;
    const dy = eye.y - centre.y;
    const dz = eye.z - centre.z;

    if (stale or dx * dx + dy * dy + dz * dz > 6) {
        centre = eye;
        stale = false;
        lay(eye);
    }

    gfx.beginDrawRun();
    defer gfx.endDrawRun();

    r.setMatId(-1);
    r.setLayered(0);

    for (models, spans, 0..) |model, row, k| {
        const kind: Kind = @fromBackingInt(@intCast(k));

        const real = kind == .fern and !flora.off();

        r.setSway(if (stony(kind)) 0 else if (real) 1 else 4);
        if (real) r.floraOn();

        defer if (real) r.floraOff();

        var start: u32 = 0;
        var len: u32 = 0;

        for (row, 0..) |s, i| {
            const turn = (@as(f32, @floatFromInt(i)) + 0.5) / sectors * std.math.tau - std.math.pi;
            const middle = centre.add(.{ .x = @sin(turn) * reach * 0.55, .y = floor - centre.y, .z = @cos(turn) * reach * 0.55 });

            if (s.count == 0 or !gfx.sphereVisible(middle, reach * 0.62)) continue;

            if (len > 0 and start + len == s.start) {
                len += s.count;
                continue;
            }

            if (len > 0) r.drawStaticRange(model.?, vbos[vbo_now], start, len, !stony(kind), .all);

            start = s.start;
            len = s.count;
        }

        if (len > 0) r.drawStaticRange(model.?, vbos[vbo_now], start, len, !stony(kind), .all);
    }

    r.setSway(0);
}
