const std = @import("std");
const api = @import("api.zig");
const k = @import("coast_kit.zig");

const tr = api.terrain;
const wd = api.world;
const Builder = api.Builder;
const Kind = api.Kind;
const Vec3 = api.Vec3;
const vec = api.vec;
const half_pi = api.half_pi;
const shade = api.shade;
const mix3 = api.mix3;
const kit = k.kit;
const K = k.K;
const pi = std.math.pi;

pub const def: api.Def = .{
    .name = "Boardwalk",
    .note = "Seaside town, pier and promenade",
    .tint = .{ 226, 196, 140 },
    .half = api.arena_half + api.arena_rim,
    .play = api.arena_half,
    .facet = 2.0,
    .height = height,
    .water = water,
    .sea = .{ .offshore = offshore, .tone = 0.85, .open = true },
    .ground = groundColor,
    .road = roadDist,
    .build = build,
    .spots = setSpots,
    .props = &k.table,
    .layers = true,
    .uv_scale = 64,
    .street_contrast = 0.96,
    .palette = .{
        .sun_dir = .{ -0.65, 0.52, -0.55 },
        .sun_tint = .{ 1.13, 1.00, 0.87 },
        .grade_tint = .{ 1.0, 1.0, 1.0 },
        .grade_sat = 1.02,
        .fog = 0.0022,
        .fog_color = .{ 0.71, 0.75, 0.77 },
        .amb_sky = .{ 0.88, 0.95, 1.12 },
        .amb_ground = .{ 0.83, 0.76, 0.66 },
        .shade_tint = .{ 0.93, 0.98, 1.055 },
        .zenith = .{ 0.14, 0.31, 0.52 },
        .ao = 0.8,
        .sun_light = .{ 0.96, 0.78, 0.62 },
        .sky_fill = .{ 0.63, 0.70, 0.77 },
        .ground_fill = .{ 0.63, 0.59, 0.51 },
        .haze = 0.52,
        .sun_disk = 0.46,
        .fog_start = 39,
        .cloud_horizon = 0.21,
    },
    .backdrop = .{ 54, 104, 124 },
    .floor_y = 0.12,
    .grip = 0.84,
};

const sea_y: f32 = 0.35;
const prom_y: f32 = 3.2;
const wall_z: f32 = -20;
const road_z0: f32 = -6;
const road_z1: f32 = 4;
const pier_x: f32 = 0;
const pier_end: f32 = -(api.arena_half - 14);
const edge: f32 = api.arena_half;
const street_end: f32 = api.arena_half - 7;

fn shoreZ(x: f32) f32 {
    return -40 + 4 * @sin(x * 0.021 + 0.7) + 2 * @sin(x * 0.053);
}

fn townLift(x: f32, z: f32) f32 {
    const street = @min(@max(0, z - 8), 52) * 0.035;
    const hill = tr.smooth(edge - 12, edge + 20, z) * 26 * (0.8 + 0.4 * tr.fbm(x * 0.012 + 3, 7));
    const side = tr.smooth(edge, edge + 16, @abs(x)) * 9;
    const roll = (tr.fbm(x * 0.03 + 3, z * 0.03 - 5) - 0.5) * 2.4 * tr.smooth(edge - 10, edge + 10, @max(z, @abs(x)));

    return street + @max(hill, side) + @max(roll, 0);
}

fn dunes(x: f32, z: f32) f32 {
    const m = tr.smooth(edge - 6, edge + 12, @abs(x));
    const wave = @sin(x * 0.11 + z * 0.07) * 0.6 + tr.fbm(x * 0.05, z * 0.05) * 3;

    return m * (wave + 5) * tr.smooth(shoreZ(x) - 2, shoreZ(x) + 14, z);
}

fn beachY(x: f32, z: f32) f32 {
    const s = shoreZ(x);
    const t = std.math.clamp((z - s) / (wall_z - 1 - s), 0, 1);

    return sea_y + t * 1.15 + dunes(x, z);
}

fn height(x: f32, z: f32) f32 {
    const s = shoreZ(x);

    if (z < s) return sea_y - 0.02;

    if (z < wall_z - 1) return beachY(x, z);

    if (z < wall_z) return std.math.lerp(beachY(x, wall_z - 1), prom_y, z - (wall_z - 1));

    return prom_y + townLift(x, z);
}

fn roadDist(x: f32, z: f32) f32 {
    var best = @max(@abs(z - (road_z0 + road_z1) / 2) - 5, 0);

    if (@abs(x) > edge + 1) return 1000;

    best = @min(best, @max(@abs(z - high_z) - 4, 0));

    for (streets_x) |sx| {
        if (z > road_z1 and z < street_end) best = @min(best, @max(@abs(x - sx) - 4, 0));
    }

    return best;
}

const streets_x = [_]f32{ -44, 44 };
const high_z: f32 = 42;

fn onStreet(x: f32, z: f32) bool {
    return roadDist(x, z) <= 0;
}

fn offshore(x: f32, z: f32) f32 {
    var off = shoreZ(x) - z;

    for (breakwater[0 .. breakwater.len - 1], breakwater[1..]) |a, b| {
        const ex = b[0] - a[0];
        const ez = b[1] - a[1];
        const t = std.math.clamp(((x - a[0]) * ex + (z - a[1]) * ez) / (ex * ex + ez * ez), 0, 1);
        const qx = x - a[0] - ex * t;
        const qz = z - a[1] - ez * t;

        off = @min(off, @sqrt(qx * qx + qz * qz) - 1.6);
    }

    return off;
}

fn water(x: f32, z: f32) bool {
    return z < shoreZ(x) - 0.5;
}

fn waterColor(d: f32, x: f32, z: f32) api.Rgb {
    const wave = tr.fbm(x * 0.05 + 3, z * 0.05 - 4) * 0.1 + 0.95;
    const shallow = [3]f32{ 131, 169, 151 };
    const mid = [3]f32{ 71, 139, 143 };
    const deep = [3]f32{ 54, 104, 124 };
    const c = if (d < 12) mix3(shallow, mid, tr.smooth(0, 12, d)) else mix3(mid, deep, tr.smooth(12, 60, d));

    return shade(c, wave);
}

fn groundColor(x: f32, z: f32) api.Rgb {
    const light = api.light(x, z);
    const fleck = tr.fbm(x * 0.35 - 7, z * 0.35 + 5);

    const s = shoreZ(x);

    if (z < s) return waterColor(s - z, x, z);

    const ao = contact(x, z);

    if (z < wall_z) {
        const strand = z - s + (fleck - 0.5) * 2;
        const wet = 1 - tr.smooth(0, 8.5, strand);
        const tide_mark = 1 - tr.smooth(0.3, 2.0, @abs(strand - 7 - 1.4 * @sin(x * 0.09)));
        const dry = mix3(.{ 211, 192, 157 }, .{ 195, 177, 145 }, fleck);
        const sand = mix3(dry, .{ 147, 137, 121 }, wet);

        return shade(sand, light * (1 - tide_mark * fleck * 0.11) * ao);
    }

    if (z < road_z0 and @abs(x) < edge + 1) {
        const packing = tr.fbm(x * 0.08 + 4, z * 0.28 - 5);
        const paving = mix3(.{ 174, 158, 136 }, .{ 199, 182, 153 }, tr.smooth(0.25, 0.77, packing));
        return shade(paving, light * ao);
    }

    if (@abs(x) < 38 and z > 26 and z < 58) {
        const aggregate = tr.fbm(x * 0.23, z * 0.21 - 2);
        return shade(mix3(.{ 165, 155, 141 }, .{ 190, 179, 159 }, aggregate), light * ao);
    }

    if (onStreet(x, z)) {
        const patch = tr.fbm(x * 0.08, z * 0.08);

        return shade(mix3(.{ 83, 85, 85 }, .{ 112, 110, 104 }, patch), light * ao);
    }

    if (roadDist(x, z) < 2.6) {
        const cell = @mod(@floor(x / 1.5) + @floor(z / 1.5), 2);

        return shade(if (cell < 1) .{ 186, 177, 161 } else .{ 177, 168, 153 }, light * ao);
    }

    if (@abs(x) > edge and z < 30) {
        const marram = tr.smooth(0.45, 0.6, tr.fbm(x * 0.09, z * 0.09));

        return shade(mix3(.{ 204, 182, 144 }, .{ 138, 142, 98 }, marram * 0.8), light * ao);
    }

    const lawn = mix3(.{ 102, 124, 82 }, .{ 139, 150, 107 }, fleck);
    const worn = mix3(lawn, .{ 150, 135, 105 }, tr.smooth(0.6, 0.75, tr.fbm(x * 0.05, z * 0.05)) * 0.6);
    const lane = 1 - tr.smooth(0.9, 1.7, pathDist(x, z));
    const gravel = mix3(.{ 188, 173, 147 }, .{ 170, 156, 133 }, tr.fbm(x * 1.3, z * 1.3));
    const bed = tr.smooth(0.62, 0.7, tr.fbm(x * 0.21 + 7, z * 0.21 - 3));
    const garden = mix3(worn, .{ 108, 85, 68 }, bed * 0.7);
    const hill = tr.smooth(68, 76, z) * (1 - tr.smooth(134, 142, z));

    return shade(mix3(if (hill > 0.5) garden else worn, gravel, lane * hill), light * ao);
}

const paths = [_][2][2]f32{
    .{ .{ -44, 60 }, .{ -40, 72 } }, .{ .{ -40, 72 }, .{ -30, 84 } }, .{ .{ -30, 84 }, .{ -12, 94 } }, .{ .{ -12, 94 }, .{ 8, 100 } },
    .{ .{ 0, 60 }, .{ 4, 72 } }, .{ .{ 4, 72 }, .{ -6, 82 } }, .{ .{ -6, 82 }, .{ -12, 94 } },
    .{ .{ 44, 60 }, .{ 48, 74 } }, .{ .{ 48, 74 }, .{ 36, 86 } }, .{ .{ 36, 86 }, .{ 20, 96 } }, .{ .{ 20, 96 }, .{ 8, 100 } },
    .{ .{ 36, 86 }, .{ 60, 92 } }, .{ .{ 60, 92 }, .{ 88, 88 } }, .{ .{ -30, 84 }, .{ -56, 92 } }, .{ .{ -56, 92 }, .{ -88, 86 } },
};

fn pathDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.11) * 1.4;
    const wz = z + @sin(x * 0.09) * 1.4;
    var best: f32 = 1e9;

    for (paths) |sg| {
        const a = sg[0];
        const ex = sg[1][0] - a[0];
        const ez = sg[1][1] - a[1];
        const t = std.math.clamp(((wx - a[0]) * ex + (wz - a[1]) * ez) / (ex * ex + ez * ez), 0, 1);
        const qx = wx - a[0] - ex * t;
        const qz = wz - a[1] - ez * t;

        best = @min(best, @sqrt(qx * qx + qz * qz));
    }

    return best;
}

const max_shadow = 900;
var shadows: [max_shadow][4]f32 = undefined;
var shadow_n: usize = 0;

fn addShadow(x0: f32, z0: f32, x1: f32, z1: f32) void {
    if (shadow_n >= max_shadow) return;

    shadows[shadow_n] = .{ x0, z0, x1, z1 };
    shadow_n += 1;
}

fn contact(x: f32, z: f32) f32 {
    var best: f32 = 10;

    for (shadows[0..shadow_n]) |r| {
        const dx = @max(r[0] - x, x - r[2], 0);
        const dz = @max(r[1] - z, z - r[3], 0);

        best = @min(best, @sqrt(dx * dx + dz * dz));
    }

    return 0.72 + 0.28 * tr.smooth(0, 2.2, best);
}

var occ: [430 * 430]u8 = undefined;

fn occIndex(x: f32, z: f32) ?usize {
    const ix: i32 = @intFromFloat(@floor(x + 215));
    const iz: i32 = @intFromFloat(@floor(z + 215));

    if (ix < 0 or iz < 0 or ix >= 430 or iz >= 430) return null;

    return @intCast(iz * 430 + ix);
}

fn taken(x: f32, z: f32, r: f32) bool {
    var dz: f32 = -r;

    while (dz <= r) : (dz += 1) {
        var dx: f32 = -r;

        while (dx <= r) : (dx += 1) {
            if (occIndex(x + dx, z + dz)) |i| {
                if (occ[i] != 0) return true;
            }
        }
    }

    return false;
}

fn claimRect(x0: f32, z0: f32, x1: f32, z1: f32) void {
    var z = z0;

    while (z <= z1) : (z += 1) {
        var x = x0;

        while (x <= x1) : (x += 1) {
            if (occIndex(x, z)) |i| occ[i] = 1;
        }
    }
}

fn of(e: K) Kind {
    return kit.of(e);
}

fn bld(e: K) api.Building {
    for (k.buildings) |b| {
        if (b.kind == kit.of(e)) return b;
    }

    unreachable;
}

fn rnd(b: *Builder) f32 {
    return b.rng.next();
}

fn spin(b: *Builder) f32 {
    return b.rng.range(0, std.math.tau);
}

fn box(b: *Builder, x0: f32, ya: f32, z0: f32, x1: f32, yb: f32, z1: f32) void {
    b.solid(.{ .box = .{ .min = vec(x0, ya, z0), .max = vec(x1, yb, z1) } });
}

var spawn_list: std.ArrayList(Vec3) = .empty;
var spawn_yaw: std.ArrayList(f32) = .empty;
var anchor_list: std.ArrayList(Vec3) = .empty;
var park_list: std.ArrayList(wd.Spot) = .empty;
var loot_list: std.ArrayList(Vec3) = .empty;

fn spawnAt(b: *Builder, x: f32, z: f32, yaw: f32) void {
    spawn_list.append(b.gpa, vec(x, tr.height(x, z) + 0.1, z)) catch {};
    spawn_yaw.append(b.gpa, yaw) catch {};
}

fn spawnY(b: *Builder, x: f32, y: f32, z: f32, yaw: f32) void {
    spawn_list.append(b.gpa, vec(x, y + 0.1, z)) catch {};
    spawn_yaw.append(b.gpa, yaw) catch {};
}

fn loot(b: *Builder, x: f32, z: f32) void {
    loot_list.append(b.gpa, vec(x, tr.height(x, z) + 0.1, z)) catch {};
}

fn lootY(b: *Builder, x: f32, y: f32, z: f32) void {
    loot_list.append(b.gpa, vec(x, y + 0.1, z)) catch {};
}

fn house(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    const bl = bld(e);
    const r = wd.rotBox(x, z, yaw, -bl.w / 2, -bl.d / 2, bl.w / 2, bl.d / 2);

    _ = api.building(b, bl, x, z, yaw);
    addShadow(r[0], r[1], r[2], r[3]);
    claimRect(r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1);
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    b.put(of(e), x, z, yaw, 1);
}

fn putAt(b: *Builder, e: K, x: f32, y: f32, z: f32, yaw: f32) void {
    b.putAt(of(e), vec(x, y, z), yaw, 1);
}

fn seaWall(b: *Builder) void {
    var x: f32 = -edge;

    while (x < edge) : (x += 4) {
        const cx = x + 2;

        if (@abs(cx - pier_x) < 5) continue;

        const by = beachY(cx, wall_z - 1.2);

        putAt(b, .seawall, cx, by - 0.2, wall_z - 1.16, pi);
        box(b, x, by - 1, wall_z - 2.3, x + 4, prom_y + 0.15, wall_z);
    }

    for ([_]f32{ -62, -40, 44, 62 }) |sx| stairsDown(b, sx);

    x = -edge + 2;

    while (x < edge - 2) : (x += 4) {
        const cx = x + 2;

        if (@abs(cx - pier_x) < 6) continue;

        if (@mod(@as(i32, @intFromFloat(x)), 16) == 0) {
            putAt(b, .lamp, cx, prom_y, wall_z + 0.6, 0);
        }

        putAt(b, .rail, cx, prom_y, wall_z + 0.15, 0);
    }

    for ([_]f32{ -1, 1 }) |sd| {
        const ex = sd * (edge - 0.3);
        var z = wall_z + 2;

        while (z < road_z0) : (z += 4) {
            putAt(b, .rail, ex, prom_y, z, half_pi);
            box(b, ex - 0.15, prom_y, z - 2, ex + 0.15, prom_y + 1.15, z + 2);
        }

        putAt(b, .lamp, ex - sd * 0.8, prom_y, wall_z + 0.6, 0);
    }
}

fn stairsDown(b: *Builder, x: f32) void {
    const by = beachY(x, wall_z - 7);

    putAt(b, .walkover, x, by, wall_z - 3.6, 0);
    b.solid(.{ .ramp = .{ .min = vec(x - 0.95, by, wall_z - 7.6), .max = vec(x + 0.95, prom_y, wall_z - 0.1), .rise = .pos_z } });
    claimRect(x - 3, wall_z - 9, x + 3, wall_z);
}

fn tiles(b: *Builder, e: K, x0: f32, x1: f32, z0: f32, z1: f32, y: ?f32) void {
    var z = z0 + 2;

    while (z < z1 - 1) : (z += 4) {
        var x = x0 + 2;

        while (x < x1 - 1) : (x += 4) {
            putAt(b, e, x, (y orelse tr.height(x, z)) + 0.02, z, 0);
        }
    }
}

fn promenade(b: *Builder) void {
    tiles(b, .paving, -edge, edge, wall_z, road_z0, prom_y);

    const z = wall_z + 4.5;

    putAt(b, .shelter, -46, prom_y, z + 1.5, pi);
    putAt(b, .bench, -41.5, prom_y, z - 0.6, 0);
    putAt(b, .bin, -39.6, prom_y, z - 0.9, 0);
    putAt(b, .buoy, -35.4, prom_y, wall_z + 1.2, 0);
    putAt(b, .stall, 12.5, prom_y, z + 2.2, pi);
    putAt(b, .bin, 14.6, prom_y, z + 1.2, 0);
    putAt(b, .bench, 37, prom_y, z, 0);
    putAt(b, .planter, 42.2, prom_y, z + 2.1, 0);

    for ([_]f32{ -28, 31 }) |bx| putAt(b, .bunting, bx, prom_y + 3.0, wall_z + 0.6, 0);

    house(b, .kiosk, -60, wall_z + 8, 0);
    house(b, .toilets, 66, wall_z + 8, 0);
    house(b, .kiosk, 54, wall_z + 8, 0);
    house(b, .arcade, 22, wall_z + 9.2, pi);
    house(b, .kiosk, -22, wall_z + 9.5, pi);
    putAt(b, .parasol, -16, prom_y, wall_z + 4, 0);
    putAt(b, .bench, -14.2, prom_y, wall_z + 3.2, 0.2);
    lootY(b, -22, prom_y, wall_z + 3);
    lootY(b, 22, prom_y, wall_z + 3);
    lootY(b, -60, prom_y, wall_z + 3);
    lootY(b, 60, prom_y, wall_z + 3);
    spawnY(b, -64, prom_y, wall_z + 5, pi);
    spawnY(b, 40, prom_y, wall_z + 5, pi);
}

fn pier(b: *Builder) void {
    var z: f32 = wall_z - 2;

    while (z > pier_end + 10) : (z -= 4) {
        for ([_]f32{ -2, 2 }) |dx| {
            putAt(b, .deck, pier_x + dx, prom_y, z, 0);
            putAt(b, .piles, pier_x + dx, prom_y, z, 0);
        }

        putAt(b, .rail, pier_x - 4.1, prom_y, z, half_pi);
        putAt(b, .rail, pier_x + 4.1, prom_y, z, half_pi);

        if (@mod(@as(i32, @intFromFloat(-z)), 24) == 2) {
            putAt(b, .lamp, pier_x - 3.4, prom_y, z, 0);
            putAt(b, .lamp, pier_x + 3.4, prom_y, z, 0);
        }

    }

    box(b, pier_x - 4, prom_y - 1, pier_end + 8, pier_x + 4, prom_y, wall_z);
    box(b, pier_x - 4.25, prom_y, pier_end + 8, pier_x - 3.95, prom_y + 1.15, wall_z - 2);
    box(b, pier_x + 3.95, prom_y, pier_end + 8, pier_x + 4.25, prom_y + 1.15, wall_z - 2);

    const hz = pier_end;

    var ix: f32 = -10;

    while (ix <= 10) : (ix += 4) {
        var iz: f32 = -10;

        while (iz <= 10) : (iz += 4) {
            putAt(b, .deck, pier_x + ix, prom_y, hz + iz, 0);
            putAt(b, .piles, pier_x + ix, prom_y, hz + iz, 0);
        }
    }

    box(b, pier_x - 12, prom_y - 1, hz - 12, pier_x + 12, prom_y, hz + 12);

    var e: f32 = -10;

    while (e <= 10) : (e += 4) {
        putAt(b, .rail, pier_x + e, prom_y, hz - 12, 0);

        if (@abs(e) > 5) putAt(b, .rail, pier_x + e, prom_y, hz + 12, 0);

        putAt(b, .rail, pier_x - 12, prom_y, hz + e, half_pi);
        putAt(b, .rail, pier_x + 12, prom_y, hz + e, half_pi);
    }

    box(b, pier_x - 12.2, prom_y, hz - 12.2, pier_x + 12.2, prom_y + 1.15, hz - 11.9);
    box(b, pier_x - 12.2, prom_y, hz - 12.2, pier_x - 11.9, prom_y + 1.15, hz + 12.2);
    box(b, pier_x + 11.9, prom_y, hz - 12.2, pier_x + 12.2, prom_y + 1.15, hz + 12.2);

    const bs = bld(.bandstand);

    b.putAt(bs.kind, vec(pier_x, prom_y, hz - 2), 0, 1);

    for (bs.blocks) |bl| {
        const r = wd.rotBox(pier_x, hz - 2, 0, bl[0], bl[1], bl[2], bl[3]);

        if (bl[4] > 5) box(b, r[0], prom_y, r[1], r[2], prom_y + 0.4, r[3]);
    }

    for ([_][2]f32{ .{ -3.6, -5.6 }, .{ 3.6, -5.6 }, .{ -3.6, 1.6 }, .{ 3.6, 1.6 } }) |p| box(b, pier_x + p[0] - 0.2, prom_y, hz - 2 + p[1] - 0.2, pier_x + p[0] + 0.2, prom_y + 6, hz - 2 + p[1] + 0.2);

    putAt(b, .kiosk, pier_x + 8, prom_y, hz + 8, pi);
    box(b, pier_x + 6, prom_y, hz + 6, pier_x + 10, prom_y + 3.4, hz + 10);
    putAt(b, .bench, pier_x - 9, prom_y, hz - 9, 0.8);
    putAt(b, .flag, pier_x - 11, prom_y, hz - 11, 0);
    putAt(b, .flag, pier_x + 11, prom_y, hz - 11, 0);
    putAt(b, .buoy, pier_x, prom_y, hz - 11.4, 0);
    putAt(b, .pots, pier_x + 10, prom_y, hz - 2, 0);
    putAt(b, .nets, pier_x - 9.5, prom_y, hz, 0.4);
    putAt(b, .bin, pier_x - 4, prom_y, hz + 10, 0);

    lootY(b, pier_x, prom_y, hz);
    lootY(b, pier_x - 8, prom_y, hz - 8);
    lootY(b, pier_x, prom_y, wall_z - 18);
    spawnY(b, pier_x, prom_y, hz + 6, 0);
    spawnY(b, pier_x, prom_y, wall_z - 12, 0);
    anchor_list.append(b.gpa, vec(pier_x, prom_y + 18, hz)) catch {};
    anchor_list.append(b.gpa, vec(pier_x, prom_y + 16, wall_z - 20)) catch {};
    claimRect(pier_x - 13, hz - 13, pier_x + 13, wall_z);
}

const breakwater = [_][2]f32{ .{ -66, -34 }, .{ -66, -58 }, .{ -60, -64 }, .{ -46, -66 } };

fn beach(b: *Builder) void {
    var gx: f32 = -34;

    while (gx < edge - 4) : (gx += 34) {
        if (@abs(gx - pier_x) < 12) continue;

        var z: f32 = wall_z - 4;

        while (z > shoreZ(gx) - 14) : (z -= 4) {
            const y = @max(beachY(gx, z), sea_y - 0.1);

            putAt(b, .groyne, gx, y - 0.25, z, half_pi);
            box(b, gx - 0.4, y - 1, z - 2, gx + 0.4, y + 1.1, z + 2);
        }

        claimRect(gx - 1, shoreZ(gx) - 14, gx + 1, wall_z);
        loot(b, gx + 2.5, wall_z - 10);

        if (@abs(gx + 3) < edge - 10) spawnAt(b, gx + 3, wall_z - 12, pi);
    }

    putAt(b, .cubicles, 30, beachY(30, wall_z - 4.5), wall_z - 4.5, pi);
    box(b, 26, beachY(30, wall_z - 4.5) - 0.5, wall_z - 5.4, 34, beachY(30, wall_z - 4.5) + 2.2, wall_z - 3.6);
    claimRect(25, wall_z - 7, 35, wall_z);

    for ([_]f32{ -22, 58 }) |tx| {
        const tz = wall_z - 14;
        const y = beachY(tx, tz);

        putAt(b, .tower, tx, y, tz, pi);

        for ([_][2]f32{ .{ -1.6, -1.6 }, .{ 1.6, -1.6 }, .{ -1.6, 1.6 }, .{ 1.6, 1.6 } }) |p| box(b, tx + p[0] - 0.15, y, tz + p[1] - 0.15, tx + p[0] + 0.15, y + 3, tz + p[1] + 0.15);

        put(b, .flag, tx + 3, tz + 1, 0);
        claimRect(tx - 4, tz - 4, tx + 4, tz + 4);
        anchor_list.append(b.gpa, vec(tx, y + 16, tz)) catch {};
    }

    const camps = [_]struct { x: f32, z: f32, turn: f32, parts: []const Part }{
        .{ .x = -12, .z = -29, .turn = 0.1, .parts = &sunbathe },
        .{ .x = 14, .z = -32, .turn = -0.2, .parts = &picnic },
        .{ .x = 44, .z = -28, .turn = 0.2, .parts = &sunbathe },
        .{ .x = -28, .z = -33, .turn = 0.4, .parts = &shelter },
        .{ .x = 24, .z = -31.5, .turn = 1.1, .parts = &wrack },
        .{ .x = -44, .z = -36, .turn = 2.2, .parts = &wrack },
    };

    for (camps) |c| group(b, c.x, c.z, c.turn, c.parts);
}

const Part = struct { e: K, dx: f32, dz: f32, yaw: f32 };

fn group(b: *Builder, cx: f32, cz: f32, turn: f32, parts: []const Part) void {
    const c = @cos(turn);
    const sn = @sin(turn);

    for (parts) |q| {
        const x = cx + q.dx * c - q.dz * sn;
        const z = cz + q.dx * sn + q.dz * c;

        put(b, q.e, x, z, turn + q.yaw);
    }

    claimRect(cx - 3, cz - 3, cx + 3, cz + 3);
}

const sunbathe = [_]Part{ .{ .e = .parasol, .dx = 0, .dz = 0, .yaw = 0 }, .{ .e = .lounger, .dx = 1.1, .dz = -0.4, .yaw = 0.1 }, .{ .e = .lounger, .dx = -1.1, .dz = -0.4, .yaw = -0.1 }, .{ .e = .windbreak, .dx = 0.2, .dz = 1.9, .yaw = 0 } };
const picnic = [_]Part{ .{ .e = .parasol, .dx = 0, .dz = 0, .yaw = 0 }, .{ .e = .deckchair, .dx = 0.9, .dz = -0.8, .yaw = pi - 0.2 }, .{ .e = .deckchair, .dx = -0.9, .dz = -0.8, .yaw = pi + 0.25 } };
const shelter = [_]Part{ .{ .e = .windbreak, .dx = 0, .dz = 0, .yaw = 0.2 }, .{ .e = .lounger, .dx = 0.4, .dz = -1.4, .yaw = pi + 0.3 } };
const wrack = [_]Part{ .{ .e = .driftwood, .dx = 0, .dz = 0, .yaw = 0 }, .{ .e = .pots, .dx = 1.6, .dz = 0.7, .yaw = 0.5 } };

fn harbour(b: *Builder) void {
    for (breakwater[0 .. breakwater.len - 1], breakwater[1..]) |a, e| {
        const dx = e[0] - a[0];
        const dz = e[1] - a[1];
        const len = @sqrt(dx * dx + dz * dz);
        const n: usize = @intFromFloat(@ceil(len / 3.6));
        const yaw = std.math.atan2(-dz, dx);

        for (0..n) |i| {
            const t = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));
            const x = a[0] + dx * t;
            const z = a[1] + dz * t;
            const y = @max(tr.height(x, z), sea_y) - 0.35;

            b.putAt(of(.revet), vec(x, y, z), yaw, 1.05);
            box(b, x - 1.9, y - 1.2, z - 1.9, x + 1.9, y + 1.1, z + 1.9);
        }
    }

    claimRect(-68, -68, -44, wall_z);

    const sx: f32 = -57;
    const sz = shoreZ(sx) + 2;

    putAt(b, .slipway, sx, sea_y - 0.4, sz, 0);
    b.solid(.{ .ramp = .{ .min = vec(sx - 2, sea_y - 0.4, sz - 4), .max = vec(sx + 2, beachY(sx, sz + 4), sz + 4), .rise = .pos_z } });

    house(b, .boatshed, -58, wall_z - 5.4, pi);
    house(b, .hmhut, -46, wall_z - 4.2, pi);

    for ([_][3]f32{ .{ -53, -27, 0.4 }, .{ -61.5, -30, 0.2 } }) |c| put(b, .fishcrate, c[0], c[1], c[2]);

    put(b, .nets, -49.5, -29.5, 0.3);
    put(b, .pots, -62.5, -31.5, 0.9);
    put(b, .pots, -63.2, -30.6, 1.8);

    for ([_][2]f32{ .{ -58, -51 }, .{ -53, -57 }, .{ -60, -58 } }) |p| putAt(b, .buoy, p[0], sea_y - 0.45, p[1], 0);

    loot(b, -55, -26);
    spawnAt(b, -50, -24, pi);
    anchor_list.append(b.gpa, vec(-56, 18, -44)) catch {};
}

fn jetty(b: *Builder, x: f32) void {
    const z0 = shoreZ(x) + 3;
    const deck_y = sea_y + 1.36;
    var z = z0;
    var n: u32 = 0;

    while (n < 5) : (n += 1) {
        putAt(b, .jetty, x, deck_y - 1.96, z, 0);
        z -= 4;
    }

    const zend = z + 4;

    box(b, x - 2, deck_y - 1, zend - 2, x + 2, deck_y, z0 + 2);
    b.solid(.{ .ramp = .{ .min = vec(x - 1, beachY(x, z0 + 6) - 0.2, z0 + 2), .max = vec(x + 1, deck_y, z0 + 6), .rise = .neg_z } });

    for ([_]f32{ -1.2, 1.2 }) |rx| putAt(b, .rod, x + rx, deck_y, zend - 1.6, half_pi);

    putAt(b, .fishcrate, x - 1.2, deck_y, zend + 0.6, 0.2);
    putAt(b, .fishcrate, x - 0.8, deck_y, zend + 1.1, 1.0);
    putAt(b, .nets, x + 1.1, deck_y, zend + 4.4, 0.3);
    claimRect(x - 3, zend - 3, x + 3, z0 + 7);
    lootY(b, x, deck_y, zend + 1);
}

fn beachLife(b: *Builder) void {
    jetty(b, 51);

    var hx: f32 = 48;

    while (hx < edge - 6) : (hx += 4.4) {
        if (@abs(hx - 62) < 4 or taken(hx, wall_z - 6, 1)) continue;

        const y = beachY(hx, wall_z - 6);

        putAt(b, .hut, hx, y, wall_z - 6, pi);
        box(b, hx - 2, y - 0.5, wall_z - 8.4, hx + 2, y + 4.9, wall_z - 3.6);
    }

    claimRect(46, wall_z - 9, edge - 4, wall_z);
}

fn seaRoad(b: *Builder) void {
    var x: f32 = -edge;

    while (x < edge) : (x += 4) {
        putAt(b, .kerb, x + 2, height(x + 2, road_z0), road_z0, 0);
        putAt(b, .kerb, x + 2, height(x + 2, road_z1), road_z1, 0);

        if (@mod(@as(i32, @intFromFloat(x)), 8) == 0) putAt(b, .line, x + 2, height(x + 2, -1) + 0.01, -1, 0);
    }

    for ([_][2]f32{ .{ -27, 1 }, .{ 27, 1 }, .{ 63, 0 } }) |pl| {
        put(b, if (pl[1] > 0) .tamarisk else .planter, pl[0], road_z1 + 1.2, spin(b));
    }

    for ([_]f32{ -60, 60 }) |cx| park_list.append(b.gpa, .{ .pos = vec(cx, height(cx, high_z), high_z), .yaw = half_pi }) catch {};
    for ([_]f32{ -56, 0, 56 }) |cx| park_list.append(b.gpa, .{ .pos = vec(cx, height(cx, -2.5), -2.5), .yaw = half_pi }) catch {};
}

const terrace_kinds = [_]K{ .terrace_a, .terrace_b, .terrace_c, .terrace_d, .terrace_b, .terrace_c, .terrace_a, .terrace_d, .terrace_c };

fn terraceRow(b: *Builder, x0: f32, x1: f32, z: f32, yaw: f32, seed: u32) void {
    var x = x0 + 2.25;
    var i: u32 = seed;
    const out: f32 = if (yaw > 1) -1 else 1;

    while (x < x1 - 2) : (x += 4.5) {
        i += 1;
        house(b, terrace_kinds[(i * 5 + seed) % terrace_kinds.len], x, z, yaw);

        if ((i * 7 + seed) % 5 < 2) {
            const az = z + out * 4.55;

            putAt(b, .awning, x, tr.height(x, z) + 2.3, az, yaw);
        }

    }
}

const blocks_x = [_][2]f32{ .{ -edge + 3, -48 }, .{ 48, edge - 3 } };

fn yard(b: *Builder, x0: f32, x1: f32, z0: f32, z1: f32, seed: u32) void {
    const mz = (z0 + z1) / 2;
    var x = x0 + 2;

    while (x < x1 - 2) : (x += 4) {
        putAt(b, .fence, x, tr.height(x, mz), mz, 0);
        box(b, x - 2, tr.height(x, mz) - 0.5, mz - 0.15, x + 2, tr.height(x, mz) + 1.8, mz + 0.15);
    }

    const spots = [_]f32{ 0.22, 0.74 };

    for (spots, 0..) |f, i| {
        const px = x0 + (x1 - x0) * f + b.rng.range(-1.5, 1.5);
        const side: f32 = if ((i + seed) % 2 == 0) -2.2 else 2.2;
        const pz = mz + side;

        switch ((i + seed) % 4) {
            0 => put(b, .shed, px, pz, if (side < 0) pi else 0),
            1 => put(b, .bin, px, pz, 0.1),
            2 => put(b, .tamarisk, px, pz, spin(b)),
            else => put(b, .tree, px, pz, spin(b)),
        }
    }
}

fn front(b: *Builder) void {
    tiles(b, .sidewalk, -edge, edge, road_z1, road_z1 + 6, null);
    tiles(b, .sidewalk, -edge, edge, high_z - 10, high_z - 4, null);
    tiles(b, .sidewalk, -edge, edge, high_z + 4, high_z + 8, null);
    for (blocks_x, 0..) |s, n| {
        const seed: u32 = @intCast(n * 3);

        house(b, .corner, s[0] + 4.5, 14.5, pi);
        terraceRow(b, s[0] + 9, s[1] - 9, 14, pi, seed);
        house(b, if (n % 2 == 0) .tavern else .corner, s[1] - 4.5, 14.5, pi);

        house(b, .corner, s[0] + 4.5, 29.5, 0);
        terraceRow(b, s[0] + 9, s[1] - 9, 30, 0, seed + 1);
        house(b, .corner, s[1] - 4.5, 29.5, 0);

        house(b, if (n % 2 == 1) .tavern else .corner, s[0] + 4.5, 54.5, pi);
        terraceRow(b, s[0] + 9, s[1] - 9, 54, pi, seed + 2);

        house(b, .corner, s[1] - 4.5, 54.5, pi);
        yard(b, s[0] + 9, s[1] - 9, 18.5, 25.5, @intCast(n * 2));
        highStreet(b, s[0], s[1]);
    }

    house(b, .hotel, -32, 14.5, pi);
    house(b, .hotel, -24, 14.5, pi);
    terraceRow(b, -20, 20, 14, pi, 7);
    house(b, .hotel, 24, 14.5, pi);
    house(b, .hotel, 32, 14.5, pi);
    yard(b, -36, 36, 18.5, 25.5, 1);

    for (streets_x) |sx| {
        put(b, .tree, if (sx > 0) sx + 5.6 else sx - 5.6, road_z1 + 3.6, 0);
        put(b, .lamp, sx + 5.0, high_z - 5.4, 0);
        put(b, .lamp, sx - 5.0, high_z + 5.4, 0);
        spawnAt(b, sx, 24, pi);
    }
}

fn highStreet(b: *Builder, x0: f32, x1: f32) void {
    const zs = high_z - 5.6;
    const zn = high_z + 5.6;
    const w = x1 - x0;
    const west = x0 < 0;

    if (west) {
        put(b, .stall, x0 + w * 0.3, zn, pi);
        put(b, .fishcrate, x0 + w * 0.3 + 1.4, zn - 1.1, 0.3);
        put(b, .bench, x0 + w * 0.62, zs, 0);
        put(b, .bin, x0 + w * 0.62 + 1.7, zs - 0.2, 0);
        put(b, .tree, x0 + w * 0.8, zn + 0.6, spin(b));
    } else {
        put(b, .phone, x0 + w * 0.2, zs, 0);
        put(b, .tree, x0 + w * 0.45, zn + 0.6, spin(b));
        put(b, .planter, x0 + w * 0.45 + 2.2, zn, 0);
        put(b, .stall, x0 + w * 0.74, zs, 0);
    }

    lootY(b, (x0 + x1) / 2, tr.height((x0 + x1) / 2, high_z), high_z);
    spawnAt(b, (x0 + x1) / 2, high_z - 2.5, half_pi);
}

fn square(b: *Builder) void {
    const cz: f32 = 44;

    house(b, .clock, 0, cz, 0);

    for ([_][3]f32{ .{ -14, -9, 1.1 }, .{ 31, -2, 1.15 } }) |o| b.put(of(.tree), o[0], cz + o[1], spin(b), o[2]);

    put(b, .bench, -6, cz - 6, 0.8);
    put(b, .bench, 6.5, cz + 6, -2.3);
    put(b, .planter, -10, cz + 12, 0);

    for ([_][3]f32{ .{ -27, 36, 0 }, .{ 21, 50, pi } }) |st| put(b, .stall, st[0], st[1], st[2]);

    put(b, .fishcrate, -20.6, 37.6, 0.3);
    put(b, .phone, -20, cz - 10, 0);
    put(b, .bench, 24, cz + 4, half_pi);
    put(b, .shelter, -24, cz + 6, half_pi);
    terraceRow(b, -36, -10, 62, pi, 4);
    house(b, .tavern, -4, 62, pi);
    house(b, .corner, 6, 62, pi);
    terraceRow(b, 12, 36, 62, pi, 5);
    claimRect(-40, 26, 40, 58);
    lootY(b, 0, tr.height(0, 36), 36);
    lootY(b, -12, tr.height(-12, 52), 52);
    spawnAt(b, 0, 54, pi);
    anchor_list.append(b.gpa, vec(0, tr.height(0, 44) + 22, 44)) catch {};
}

const Copse = struct { x: f32, z: f32, r: f32, n: u32, mix: []const K };

const pines = [_]K{ .pine, .pine, .pine, .shrub };
const broad = [_]K{ .tree, .tree, .tamarisk, .shrub };
const scrub = [_]K{ .tamarisk, .shrub, .shrub };

const copses = [_]Copse{
    .{ .x = -62, .z = 80, .r = 9, .n = 6, .mix = &pines },
    .{ .x = -30, .z = 90, .r = 5, .n = 3, .mix = &broad },
    .{ .x = 10, .z = 92, .r = 7, .n = 4, .mix = &pines },
    .{ .x = 40, .z = 78, .r = 5, .n = 3, .mix = &broad },
    .{ .x = 72, .z = 86, .r = 7, .n = 4, .mix = &pines },
    .{ .x = -12, .z = 74, .r = 3, .n = 2, .mix = &scrub },
};

const lone = [_][4]f32{
    .{ -27, 69, 0, 1.2 },
    .{ 58, 70, 1, 1.0 },
};

fn copse(b: *Builder, c: Copse) void {
    const turn = spin(b);

    for (0..c.n) |i| {
        const f: f32 = @floatFromInt(i);
        const a = turn + f * 2.39996 + b.rng.range(-0.3, 0.3);
        const d = c.r * @sqrt((f + 0.5) / @as(f32, @floatFromInt(c.n))) + b.rng.range(-0.6, 0.6);
        const e = c.mix[(i * 7 + @as(usize, @intFromFloat(@abs(c.x)))) % c.mix.len];
        const s: f32 = if (i == 0) 1.15 else b.rng.range(0.7, 1.05);

        b.put(of(e), c.x + @cos(a) * d, c.z + @sin(a) * d, spin(b), s);
    }
}

fn hillside(b: *Builder) void {
    for (copses) |c| copse(b, c);

    for (lone) |l| {
        const e: K = switch (@as(u32, @intFromFloat(l[2]))) {
            0 => .pine,
            1 => .tree,
            else => .tamarisk,
        };

        b.put(of(e), l[0], l[1], spin(b), l[3]);
    }

    for ([_][3]f32{ .{ 10, 68.5, pi }, .{ -36, 85.5, pi + 0.3 } }) |o| put(b, .bench, o[0], o[1], o[2]);

    put(b, .shed, 42, 71, 0.2);

    anchor_list.append(b.gpa, vec(-40, 34, 50)) catch {};
    anchor_list.append(b.gpa, vec(40, 34, 50)) catch {};
}

fn edges(b: *Builder) void {
    for ([_]f32{ -1, 1 }) |sd| {
        for ([_][2]f32{ .{ road_z0 - 1, road_z1 + 6 }, .{ high_z - 10, high_z + 8 } }) |r| {
            var z = r[0] + 2;

            while (z < r[1]) : (z += 4) {
                const x = sd * (edge + 1);
                const y = tr.height(x, z);

                putAt(b, .fence, x, y, z, half_pi);
                box(b, x - 0.1, y - 0.5, z - 2, x + 0.1, y + 1.8, z + 2);
            }

            if (sd > 0) put(b, .planter, sd * (edge - 1.5), (r[0] + r[1]) / 2, 0);
        }

        var z: f32 = shoreZ(sd * edge) + 4;

        while (z < wall_z - 2) : (z += 4) {
            put(b, .dunefence, sd * (edge + 2), z, half_pi);
        }

        copse(b, if (sd < 0) .{ .x = -edge - 6, .z = 22, .r = 4, .n = 2, .mix = &pines } else .{ .x = edge + 7, .z = 56, .r = 5, .n = 2, .mix = &pines });
    }

    for (streets_x) |sx| {
        var x = sx - 4;

        while (x < sx + 4) : (x += 4) {
            const y = tr.height(x + 2, street_end);

            putAt(b, .fence, x + 2, y, street_end, 0);
            box(b, x, y - 0.5, street_end - 0.1, x + 4, y + 1.8, street_end + 0.1);
        }
    }
}

fn build(b: *Builder) void {
    @memset(&occ, 0);
    shadow_n = 0;
    spawn_list = .empty;
    spawn_yaw = .empty;
    anchor_list = .empty;
    park_list = .empty;
    loot_list = .empty;

    pier(b);
    seaWall(b);
    promenade(b);
    seaRoad(b);
    square(b);
    front(b);
    hillside(b);
    harbour(b);
    jetty(b, -51);
    beach(b);
    beachLife(b);
    edges(b);
}

fn setSpots(gpa: std.mem.Allocator) void {
    wd.spawns = gpa.dupe(Vec3, spawn_list.items) catch &.{};
    wd.spawn_yaws = gpa.dupe(f32, spawn_yaw.items) catch &.{};
    wd.weapon_spots = gpa.dupe(Vec3, loot_list.items) catch &.{};
    wd.drone_anchors = gpa.dupe(Vec3, anchor_list.items) catch &.{};
    wd.vehicle_spots = gpa.dupe(wd.Spot, park_list.items) catch &.{};
    wd.parkClear(gpa);
}
