const std = @import("std");
const api = @import("api.zig");
const k = @import("japan_kit.zig");

const t = api.terrain;
const wd = api.world;
const kit = k.kit;
const K = k.K;
const vec = api.vec;
const Builder = api.Builder;
const pi = std.math.pi;
const hp = api.half_pi;

const edge: f32 = api.arena_half - 4;
const side_at: f32 = @round(api.arena_half * 0.51);
const alley_at: f32 = @round(api.arena_half * 0.56);
const bridge_at = [_]f32{ -@round(api.arena_half * 0.4), @round(api.arena_half * 0.2) };

const Line = struct { at: f32, hw: f32, kind: Street };
const Street = enum { edge, alley, secondary, main };

const xs = [_]Line{
    .{ .at = -edge, .hw = 0, .kind = .edge },
    .{ .at = -side_at, .hw = 4.5, .kind = .secondary },
    .{ .at = 0, .hw = 7, .kind = .main },
    .{ .at = side_at, .hw = 4.5, .kind = .secondary },
    .{ .at = edge, .hw = 0, .kind = .edge },
};

const zs = [_]Line{
    .{ .at = -edge, .hw = 0, .kind = .edge },
    .{ .at = -alley_at, .hw = 2.5, .kind = .alley },
    .{ .at = 0, .hw = 13, .kind = .main },
    .{ .at = alley_at, .hw = 2.5, .kind = .alley },
    .{ .at = edge, .hw = 0, .kind = .edge },
};

const Use = enum { row, park, parking, lot };

fn blockUse(i: usize, j: usize) Use {
    if (i == 1 and j == 1) return .park;
    if (i == 2 and j == 2) return .parking;
    if (i == 3 and j == 0) return .lot;

    return .row;
}

pub const def: api.Def = .{
    .name = "Suburb",
    .note = "Shop streets and blossoms",
    .tint = .{ 226, 150, 170 },
    .ready = true,
    .half = api.arena_half + api.arena_rim,
    .play = api.arena_half,
    .facet = 2,
    .height = height,
    .ground = ground,
    .water = pondWater,
    .sea = .{ .level = -0.008, .offshore = pondDepth, .pond = true },
    .layers = true,
    .street_macro = 0.07,
    .street_contrast = 2.1,
    .deco_layer = padLayer,
    .deco_color = padColor,
    .build = build,
    .spots = pinned,
    .props = &k.table,
    .palette = .{
        .sun_dir = .{ 0.5721, 0.55, 0.8202 },
        .sun_elevation = 0.43,
        .sun_tint = .{ 1.06, 1.02, 0.97 },
        .grade_tint = .{ 1.0, 1.0, 1.0 },
        .grade_sat = 0.98,
        .fog = 0.0026,
        .fog_color = .{ 0.79, 0.84, 0.89 },
        .amb_sky = .{ 1.02, 1.04, 1.08 },
        .amb_ground = .{ 0.88, 0.83, 0.77 },
        .shade_tint = .{ 1.0, 0.99, 1.03 },
        .zenith = .{ 0.14, 0.36, 0.68 },
        .ao = 0.62,
        .sun_light = .{ 0.92, 0.895, 0.875 },
        .sky_fill = .{ 0.55, 0.57, 0.64 },
        .ground_fill = .{ 0.49, 0.47, 0.45 },
        .haze = 0.52,
        .fog_start = 33,
        .cloud_horizon = 0.21,
    },
    .backdrop = .{ 147, 161, 172 },
    .grip = 0.86,
};

const spawn_at = [_][3]f32{ .{ -0.277, -39.998, 0 }, .{ -0.699, 37.9, 3.142 }, .{ -13.452, -5.424, 1.571 }, .{ -37.835, -45.465, 0 }, .{ -37.877, 39.79, 3.142 }, .{ -40.951, 5.927, 0 }, .{ 37.994, -28.706, 0 }, .{ 43.676, 0.933, 4.712 }, .{ 53.408, 26.939, 5.105 }, .{ 8.475, -1.236, 1.571 } };
const parked_at = [_][3]f32{ .{ -2.056, 3.262, 3.089 }, .{ 22.897, -0.425, 4.355 }, .{ 28.072, 0.932, 5.932 }, .{ 3.554, 0.608, 3.243 }, .{ 40.179, -2.668, 2.512 }, .{ 46.724, -0.937, 4.05 } };

fn pinned(gpa: std.mem.Allocator) void {
    // The fixed car bays replace the generated ones. Keep spare loot
    // candidates so each occupied bay can be left clear without losing a pickup.
    const count = (wd.AutoSpots{}).loot;

    wd.autoSpots(gpa, .{ .loot = count + parked_at.len });

    var at: [spawn_at.len]api.Vec3 = undefined;
    var yaws: [spawn_at.len]f32 = undefined;
    var parked: [parked_at.len]wd.Spot = undefined;

    for (spawn_at, 0..) |p, i| {
        at[i] = vec(p[0], t.height(p[0], p[1]), p[1]);
        yaws[i] = p[2];
    }

    for (parked_at, 0..) |p, i| parked[i] = .{ .pos = vec(p[0], t.height(p[0], p[1]), p[1]), .yaw = p[2] };

    wd.spawns = gpa.dupe(api.Vec3, &at) catch wd.spawns;
    wd.spawn_yaws = gpa.dupe(f32, &yaws) catch wd.spawn_yaws;
    wd.vehicle_spots = gpa.dupe(wd.Spot, &parked) catch wd.vehicle_spots;

    var kept: usize = 0;
    candidates: for (wd.weapon_spots) |p| {
        for (wd.vehicle_spots) |v| {
            if (p.sub(v.pos).flatLength() < 3) continue :candidates;
        }

        wd.weapon_spots[kept] = p;
        kept += 1;

        if (kept == count) break;
    }

    wd.weapon_spots = wd.weapon_spots[0..kept];
}

fn hash(x: f32, z: f32) f32 {
    return wd.hash2(x, z);
}

fn height(x: f32, z: f32) f32 {
    const depth = pondDepth(x, z);
    if (depth > 0) return -0.64 * t.smooth(0, 2.7, depth);
    const e = @max(@abs(x), @abs(z));
    const rim = t.smooth(t.play + 3, t.half, e);

    return rim * (6 + t.fbm(x * 0.03, z * 0.03) * 10);
}

fn near(v: f32, lines: []const Line) ?Line {
    for (lines) |l| {
        if (@abs(v - l.at) <= l.hw) return l;
    }

    return null;
}

fn sidewalk(l: Line) f32 {
    return switch (l.kind) {
        .main => 3,
        .secondary => 2.0,
        else => 0,
    };
}

fn mix(a: [3]f32, c: [3]f32, f: f32) [3]f32 {
    return api.mix3(a, c, f);
}

pub var noon = true;

fn hour(day: [3]f32, other: [3]f32) [3]f32 {
    return if (noon) day else other;
}

const sun_flat = [2]f32{ 0.5721, 0.8202 };
const sun_reach: f32 = 2.18;

const Canopy = struct { x: f32, z: f32, s: f32, petals: ?[3]f32 };

const plot: f32 = 12;
const plots = 18;
var canopies: [320]Canopy = undefined;
var canopy_n: usize = 0;
var plot_list: [plots * plots][10]u16 = undefined;
var plot_n: [plots * plots]u8 = @splat(0);

fn plotAt(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / plot + plots / 2), 0, plots - 1));
}

fn remember(e: K, x: f32, z: f32, s: f32) void {
    if (canopy_n == canopies.len or (e != .cherry and e != .maple and e != .tree)) return;

    canopies[canopy_n] = .{ .x = x, .z = z, .s = s, .petals = if (e == .cherry) .{ 232, 184, 194 } else null };

    const reach = 13 * s;
    const px = x - sun_flat[0] * 6 * s;
    const pz = z - sun_flat[1] * 6 * s;

    for (plotAt(pz - reach)..plotAt(pz + reach) + 1) |j| {
        for (plotAt(px - reach)..plotAt(px + reach) + 1) |i| {
            const at = j * plots + i;

            if (plot_n[at] == plot_list[at].len) continue;

            plot_list[at][plot_n[at]] = @intCast(canopy_n);
            plot_n[at] += 1;
        }
    }

    canopy_n += 1;
}

fn leaves(x: f32, z: f32) f32 {
    const wide = t.fbm(x * 0.8 + 3, z * 0.8 - 9);
    const fine = t.fbm(x * 2.3 - 5, z * 2.3 + 8);

    return 0.45 * wide + 0.55 * fine;
}

fn sprays(x: f32, z: f32) f32 {
    return 0.6 * t.fbm(x * 0.55 + 21, z * 0.55 - 14) + 0.4 * t.fbm(x * 1.7 - 5, z * 1.7 + 8);
}

fn dappled(raw: api.Rgb, x: f32, z: f32) api.Rgb {
    const at = plotAt(z) * plots + plotAt(x);
    var dense: f32 = 0;
    var fallen: f32 = 0;
    var bed: f32 = 0;
    var roots: f32 = 0;
    var fell = [3]f32{ 232, 184, 194 };

    for (plot_list[at][0..plot_n[at]]) |k_at| {
        const c = canopies[k_at];

        if (c.s <= 0) continue;

        const dx = x - c.x;
        const dz = z - c.z;
        const along = -(dx * sun_flat[0] + dz * sun_flat[1]) - 4.2 * c.s * sun_reach;
        const across = dx * sun_flat[1] - dz * sun_flat[0];

        dense = @max(dense, 1.6 - std.math.hypot(along / (4.9 * c.s), across / (2.6 * c.s)));

        // Cut a square well in the avenue paving. In the gardens leave an
        // irregular collar of bare soil where the roots displace the turf.
        if (@max(@abs(dx), @abs(dz)) < 2 * c.s) {
            const r = @sqrt(dx * dx + dz * dz) / c.s;
            const paving = @abs(c.z) > 10 and @abs(c.z) < zs[2].hw;
            const rim = if (paving) @max(@abs(dx), @abs(dz)) / c.s else r + (leaves(x, z) - 0.47) * 1.4;
            bed = @max(bed, if (paving) 1 - t.smooth(0.56, 0.76, rim) else 1 - t.smooth(0.32, 1.28, rim));
            roots = @max(roots, 1 - t.smooth(0.16, 0.64, r));
        }

        if (c.petals) |shed| {
            const near_trunk = 1 - std.math.hypot(dx + 0.9 * c.s, dz + 0.8 * c.s) / (4.6 * c.s);

            if (near_trunk > fallen) {
                fallen = near_trunk;
                fell = shed;
            }
        }
    }

    var out = [3]f32{ @floatFromInt(raw[0]), @floatFromInt(raw[1]), @floatFromInt(raw[2]) };
    const lum = (out[0] * 0.2126 + out[1] * 0.7152 + out[2] * 0.0722) / 255;
    const green = out[1] > out[0] * 0.98 and out[1] > out[2] * 1.2;

    if (dense > 0) {
        const leaf = leaves(x, z);
        const inner = t.smooth(0.42, 0.62, dense);
        const lit = t.smooth(0.54, 0.585, sprays(x, z)) * inner;
        const dim = t.smooth(0.0, 0.03, dense * 0.42 + 0.31 - leaf) * (1 - inner);
        var k_shade = 1 + @as(f32, if (green) 0.08 else 0.10) * lit - 0.14 * dim;

        if (!green and lum > 0.385) k_shade = @max(k_shade, 0.395 / lum);
        if (!green and lum <= 0.385) k_shade = @min(k_shade, 0.38 / lum);

        for (&out) |*v| v.* *= k_shade;
        if (green and lit > 0) out[2] *= 1 - 0.12 * lit;
    }

    if (bed > 0) {
        const mulch = mix(.{ 55, 42, 32 }, .{ 118, 86, 56 }, leaves(x, z));
        out = mix(out, mix(mulch, .{ 39, 31, 26 }, roots), bed);
    }

    if (fallen > 0) {
        const petal = hash(@floor(x / 0.25) * 1.7 + 0.3, @floor(z / 0.25) * 2.3 - 0.7);
        const drift = t.smooth(0.49, 0.64, t.fbm(x * 0.53 + 8, z * 1.4 - 2));
        const litter = fallen * (0.05 + 0.33 * drift) * (1 - roots);
        out = mix(out, fell, litter * 0.36 + @as(f32, if (petal < litter) 0.32 else 0));
    }

    return .{ @intFromFloat(std.math.clamp(out[0], 0, 255)), @intFromFloat(std.math.clamp(out[1], 0, 255)), @intFromFloat(std.math.clamp(out[2], 0, 255)) };
}

const Crown = struct { dome: f32 = 0, light: f32 = 0.34, tone: f32 = 0.2 };

fn crownAt(x: f32, z: f32) Crown {
    const wide: f32 = 3.7;
    const cx = @floor(x / wide);
    const cz = @floor(z / wide);
    const ragged = 1 + 1.1 * (leaves(x, z) - 0.5);
    const tufts = leaves(x + 0.3 * sun_flat[0], z + 0.3 * sun_flat[1]) - leaves(x - 0.3 * sun_flat[0], z - 0.3 * sun_flat[1]);
    var top: f32 = 0;
    var best: Crown = .{};
    var i: f32 = -1;

    while (i <= 1) : (i += 1) {
        var j: f32 = -1;

        while (j <= 1) : (j += 1) {
            const pick_at = hash(cx + i + 211, cz + j - 97);

            if (pick_at < 0.1) continue;

            const at_x = (cx + i + 0.15 + 0.7 * hash(cx + i, cz + j)) * wide;
            const at_z = (cz + j + 0.15 + 0.7 * hash(cz + j + 31, cx + i - 17)) * wide;
            const reach = wide * (0.42 + 0.34 * hash(cx + i + 71, cz + j + 5));
            const dx = (x - at_x) / reach;
            const dz = (z - at_z) / reach;
            const crown = 1 - (dx * dx + dz * dz) * ragged;

            if (crown <= 0) continue;

            const dome = @sqrt(crown);
            const lift = dome * reach + pick_at * 0.9;

            if (lift <= top) continue;

            top = lift;
            best = .{
                .dome = dome,
                .light = std.math.clamp(0.4 + 0.5 * dome + 0.72 * (dx * sun_flat[0] + dz * sun_flat[1]) - 1.9 * tufts, 0.24, 1.5),
                .tone = hash(cx + i - 41, cz + j + 63),
            };
        }
    }

    return best;
}

fn clearing(x: f32, z: f32) f32 {
    const grove = t.fbm(x * 0.045 + 41, z * 0.045 + 7);
    const hollow = 0.5 - t.fbm(x * 0.03, z * 0.03);

    return 1 - t.smooth(0.56, 0.61, grove + 0.45 * hollow + 0.05 * (leaves(x, z) - 0.5));
}

fn woods(x: f32, z: f32, meadow: [3]f32, l: f32) api.Rgb {
    const crown = crownAt(x, z);
    const open = clearing(x, z);
    const leaf = mix(.{ 58, 77, 28 }, .{ 84, 102, 37 }, crown.tone);
    const warm = t.smooth(0.9, 1.6, crown.light);
    const lit = mix(leaf, .{ 96, 110, 42 }, warm * 0.6);
    const swell = t.fbm(x * 0.09 - 12, z * 0.09 + 27);
    const sward = mix(meadow, .{ 97, 108, 44 }, t.smooth(0.42, 0.6, swell) * 0.55);
    const tuft = 0.9 + 0.2 * leaves(x, z);

    return api.shade(mix(lit, sward, open), l * (crown.light + (tuft - crown.light) * open));
}

fn ground(x: f32, z: f32) api.Rgb {
    const raw = settled(surface(x, z));

    return if (noon and canopy_n > 0) dappled(raw, x, z) else raw;
}

fn settled(c: api.Rgb) api.Rgb {
    const r: f32 = @floatFromInt(c[0]);
    const g: f32 = @floatFromInt(c[1]);
    const b: f32 = @floatFromInt(c[2]);
    const floor = @max(r * 0.97, b * 1.12);
    const lead = g - floor;

    if (lead <= 0 or lead >= 10) return c;

    if (lead < 4) return .{ c[0], @intFromFloat(floor), c[2] };

    const keep = (g - 10) / floor;

    return .{ @intFromFloat(r * keep), c[1], @intFromFloat(b * keep) };
}

fn surface(x: f32, z: f32) api.Rgb {
    const l = api.light(x, z);
    const e = @max(@abs(x), @abs(z));
    const n = t.fbm(x * 0.07 + 5, z * 0.07 - 3);

    if (e > edge) {
        const dry = t.smooth(0.45, 0.7, t.fbm(x * 0.025 + 13, z * 0.025 - 8));
        const meadow = mix(hour(.{ 60, 80, 22 }, .{ 92, 114, 76 }), hour(.{ 80, 95, 30 }, .{ 116, 128, 90 }), n);

        const field = mix(meadow, hour(.{ 78, 78, 40 }, .{ 138, 134, 98 }), dry * @as(f32, if (noon) 0.3 else 0.7));

        return if (noon) woods(x, z, field, l) else api.shade(field, l);
    }

    const sx = near(x, &xs);
    const under = if (sx) |s| @abs(x - s.at) <= s.hw - sidewalk(s) else false;
    const sz: ?Line = if (near(z, &zs)) |s| blk: {
        const over = if (sx) |o| rank(o.kind) > rank(s.kind) or (under and @abs(z - s.at) > s.hw - sidewalk(s)) else false;

        break :blk if (over) null else s;
    } else null;

    if (sz) |s| {
        const cross = @abs(z - s.at);
        const curb = s.hw - sidewalk(s);
        if (cross > curb) return paver(x, cross - curb, l);

        return asphalt(x, z, s, l, under);
    }

    if (sx) |s| {
        const cross = @abs(x - s.at);
        const curb = s.hw - sidewalk(s);
        if (cross > curb) return paver(z, cross - curb, l);

        const junction = if (near(z, &zs)) |o| @abs(z - o.at) <= o.hw - sidewalk(o) else false;
        return asphalt(z, x, s, l, junction);
    }

    if (gravelLot(x, z)) return api.shade(grit(n), l);

    for (grassy) |r| {
        if (inRect(r, x, z)) return api.shade(lawnAt(x, z), l);
    }

    const i = cell(x, &xs);
    const j = cell(z, &zs);

    const use = blockUse(i, j);

    if (use != .row) {
        if (fronting(x, z, i, j)) |d| {
            if (d < 1.3) return forecourt(x, z, d, l);
        }
    }

    return switch (use) {
        .park => parkGround(x, z, l),
        .parking => api.shade(mix(hour(.{ 60, 83, 21 }, .{ 104, 122, 80 }), hour(.{ 108, 96, 76 }, .{ 132, 120, 98 }), t.smooth(0.45, 0.7, t.fbm(x * 0.08, z * 0.08))), l),
        .lot => yard(x, z, l, n),
        .row => if (fronting(x, z, i, j)) |d| forecourt(x, z, d, l) else yard(x, z, l, n),
    };
}

const front_depth: f32 = 4.6;

fn fronting(x: f32, z: f32, i: usize, j: usize) ?f32 {
    var d: f32 = 1e9;

    if (xs[i].kind != .edge) d = @min(d, x - (xs[i].at + xs[i].hw));
    if (xs[i + 1].kind != .edge) d = @min(d, xs[i + 1].at - xs[i + 1].hw - x);
    if (zs[j].kind != .edge) d = @min(d, z - (zs[j].at + zs[j].hw));
    if (zs[j + 1].kind != .edge) d = @min(d, zs[j + 1].at - zs[j + 1].hw - z);

    return if (d < front_depth) d else null;
}

fn forecourt(x: f32, z: f32, d: f32, l: f32) api.Rgb {
    const stain = t.fbm(x * 0.35 + 7, z * 0.35 - 2);
    const tile = hash(@floor(x / 1.8), @floor(z / 1.8));
    const worn = mix(hour(.{ 112, 106, 99 }, .{ 146, 143, 134 }), hour(.{ 106, 101, 95 }, .{ 128, 126, 119 }), stain * 0.6 + tile * 0.4);
    const moss = t.smooth(0.62, 0.8, t.fbm(x * 0.5 - 3, z * 0.5 + 9)) * t.smooth(2.6, front_depth, d);
    const lip = 1 - t.smooth(0.0, 0.45, d);

    return api.shade(mix(mix(worn, hour(.{ 84, 94, 62 }, .{ 121, 117, 99 }), moss * @as(f32, if (noon) 0.3 else 0.55)), hour(.{ 118, 113, 106 }, .{ 158, 156, 150 }), lip * 0.5), l);
}

const park_x0: f32 = -side_at + 4.5;
const park_x1: f32 = -7;
const park_z0: f32 = -alley_at + 2.5;
const park_z1: f32 = -13;
const park_cx = (park_x0 + park_x1) / 2;
const park_cz = (park_z0 + park_z1) / 2;
const pond_x = park_cx - 4;
const pond_z = park_cz - 3;

fn pondRadius(a: f32) f32 {
    const c = @cos(a) / 5.6;
    const s = @sin(a) / 3.9;
    const wobble = 1 + 0.13 * @sin(2 * a + 0.7) + 0.08 * @sin(3 * a + 2.1) + 0.05 * @sin(5 * a + 0.4);

    return wobble / @sqrt(c * c + s * s);
}

fn pondDepth(x: f32, z: f32) f32 {
    const dx = x - pond_x;
    const dz = z - pond_z;

    if (@abs(dx) > 12 or @abs(dz) > 10) return -20;

    return pondRadius(std.math.atan2(dz, dx)) - @sqrt(dx * dx + dz * dz);
}

fn pondWater(x: f32, z: f32) bool {
    return pondDepth(x, z) > 0.35;
}

const park_paths = [_][]const [2]f32{
    &.{ .{ park_cx + 6.3, park_z0 - 1 }, .{ park_cx + 5.7, park_cz - 6 }, .{ park_cx + 6.6, park_cz + 2 }, .{ park_cx + 6.0, park_z1 + 1 } },
    &.{ .{ park_x0 - 1, park_cz + 9.6 }, .{ park_cx - 6, park_cz + 9.0 }, .{ park_cx + 1, park_cz + 9.8 }, .{ park_cx + 6.2, park_cz + 8.4 } },
    &.{ .{ park_cx + 5.8, park_cz - 5.2 }, .{ pond_x + 4.2, pond_z - 5.4 }, .{ pond_x - 2.5, pond_z - 6.0 }, .{ pond_x - 7.0, pond_z - 3.8 }, .{ pond_x - 7.6, pond_z + 1.5 } },
};

fn segDist(x: f32, z: f32, a: [2]f32, c: [2]f32) f32 {
    const dx = c[0] - a[0];
    const dz = c[1] - a[1];
    const f = std.math.clamp(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1);
    const ex = x - a[0] - dx * f;
    const ez = z - a[1] - dz * f;

    return @sqrt(ex * ex + ez * ez);
}

fn pathDist(x: f32, z: f32) f32 {
    var best: f32 = 1e9;

    for (park_paths) |line| {
        for (line[0 .. line.len - 1], line[1..]) |a, c| best = @min(best, segDist(x, z, a, c));
    }

    return best;
}

const Cobble = struct { on: f32, tone: f32 };

fn cobble(x: f32, z: f32, size: f32) Cobble {
    const cx = @floor(x / size);
    const cz = @floor(z / size);
    var best: Cobble = .{ .on = 0, .tone = 0.5 };
    var i: f32 = -1;

    while (i <= 1) : (i += 1) {
        var j: f32 = -1;

        while (j <= 1) : (j += 1) {
            const luck = hash(cx + i + 37, cz + j - 59);

            if (luck < 0.35) continue;

            const at_x = (cx + i + 0.25 + 0.5 * hash(cx + i - 3, cz + j + 8)) * size;
            const at_z = (cz + j + 0.25 + 0.5 * hash(cz + j + 13, cx + i - 5)) * size;
            const far = std.math.hypot(x - at_x, (z - at_z) * (0.8 + 0.5 * luck)) / (size * (0.26 + 0.24 * luck));
            const on = 1 - t.smooth(0.78, 1.0, far);

            if (on > best.on) best = .{ .on = on, .tone = hash(cz + j + 71, cx + i) * 0.7 + 0.3 * (1 - far) };
        }
    }

    return best;
}

fn pondBed(x: f32, z: f32, n: f32) [3]f32 {
    const sand = mix(.{ 108, 95, 62 }, .{ 90, 83, 56 }, n);
    const large = cobble(x, z, 1.7);
    const small = cobble(x + 40, z - 17, 0.75);
    const gravel = mix(sand, mix(.{ 56, 55, 46 }, .{ 102, 95, 78 }, small.tone), small.on * 0.7);

    return mix(gravel, mix(.{ 48, 50, 45 }, .{ 100, 96, 82 }, large.tone), large.on);
}

fn parkGround(x: f32, z: f32, l: f32) api.Rgb {
    const stripe = @mod(@floor(z / 4), 2);
    const n = t.fbm(x * 0.6 + 3, z * 0.6 - 7);
    const lawn = mix(hour(.{ 66, 86, 24 }, .{ 77, 106, 80 }), hour(.{ 97, 112, 38 }, .{ 131, 141, 89 }), n * 0.80 + stripe * 0.20);
    const gravel = mix(hour(.{ 146, 136, 122 }, .{ 185, 167, 139 }), hour(.{ 118, 110, 99 }, .{ 146, 133, 114 }), n);
    const shore = mix(hour(.{ 100, 106, 68 }, .{ 131, 133, 103 }), hour(.{ 74, 86, 56 }, .{ 91, 101, 87 }), t.fbm(x * 0.9 - 4, z * 0.9 + 2));
    const scatter = t.fbm(x * 1.63 + 2, z * 1.63 - 4);
    const from_path = pathDist(x, z) + (n - 0.47) * 0.41 + (scatter - 0.47) * 0.58;
    const on_path = 1 - t.smooth(0.78, 1.18, from_path);
    const cut = t.smooth(0.86, 1.21, from_path) * (1 - t.smooth(1.22, 1.62 + n * 0.3, from_path));
    const depth = pondDepth(x, z);
    const margin = depth + (n - 0.5) * 0.9 + (scatter - 0.47) * 0.52;
    const on_shore = if (noon) t.smooth(-0.92, -0.2, margin) else t.smooth(-1.27, -0.48, margin);
    const silt = if (noon and on_shore > 0) pondBed(x, z, n) else mix(.{ 88, 87, 65 }, .{ 51, 61, 42 }, n);
    const pebbles = mix(hour(.{ 62, 57, 46 }, .{ 77, 71, 60 }), hour(.{ 104, 95, 76 }, .{ 159, 151, 132 }), t.smooth(0.4, 0.62, scatter));
    const edge_strip = if (noon) 1 - t.smooth(0.05, 0.4, @abs(margin - 0.05)) else 1 - t.smooth(0.08, 0.65, @abs(margin + 0.27));
    const bank = mix(mix(shore, silt, t.smooth(-0.66, 0.31, margin)), pebbles, edge_strip * 0.87);
    const turf = mix(lawn, mix(.{ 87, 75, 53 }, .{ 42, 53, 25 }, n), cut * 0.8);
    const c = mix(mix(turf, gravel, on_path), bank, on_shore);

    return api.shade(c, l);
}

fn cell(v: f32, lines: []const Line) usize {
    var i: usize = 0;

    while (i + 1 < lines.len) : (i += 1) {
        if (v < lines[i + 1].at) return i;
    }

    return lines.len - 2;
}

fn paver(along: f32, inward: f32, l: f32) api.Rgb {
    // Contrasting curb stones follow the street through the shop entrances.
    const bay = @floor((along + 1.2) / 4.8);
    const c = hash(bay, @floor(inward * 1.6));
    const grime = t.fbm(along * 0.21 + 4, inward * 0.9 - 6);
    const stone = mix(hour(.{ 114, 108, 101 }, .{ 170, 156, 134 }), hour(.{ 106, 101, 95 }, .{ 158, 146, 128 }), c * 0.6 + grime * @as(f32, if (noon) 0.2 else 0.5));
    const curb = mix(hour(.{ 122, 116, 109 }, .{ 176, 174, 166 }), hour(.{ 114, 109, 103 }, .{ 160, 158, 151 }), c);
    const walked = t.smooth(0.3, 0.75, inward);

    const stain = 1 - t.smooth(0.08, 0.47 + grime * 0.53, inward);
    const joint = @abs(@mod(along + 0.6, 1.2) - 0.6);
    const seam = (1 - t.smooth(0.014, 0.107, joint)) * (1 - walked);
    const dirt = mix(.{ 81, 78, 73 }, .{ 54, 53, 48 }, grime);
    return api.shade(mix(mix(curb, stone, walked), dirt, @max(stain * grime * @as(f32, if (noon) 0.2 else 0.48), seam * 0.57)), l);
}

fn asphalt(along: f32, across: f32, line: Line, l: f32, junction: bool) api.Rgb {
    const cross = @abs(across - line.at);
    const curb = line.hw - sidewalk(line);
    const n = t.fbm(along * 0.1 - 2, across * 0.17 + 8);
    const apron = 1 - t.smooth(0.2, 1.12, curb - cross);
    if (line.kind == .alley and !noon) {
        const base = mix(hour(.{ 124, 117, 107 }, .{ 151, 142, 125 }), hour(.{ 114, 108, 99 }, .{ 116, 116, 105 }), n);
        return api.shade(mix(base, hour(.{ 84, 84, 81 }, .{ 97, 104, 101 }), apron * 0.55), l);
    }

    // Match the avenue's paired five-metre lanes and the single lanes
    // on side streets. Keep the wheel paths distinct under the baked mips.
    const lane_width = std.math.clamp(curb, 2.5, 5);
    const lane = @mod(cross, lane_width);
    const drift = (n - 0.5) * 0.52;
    const track = @abs(@abs(lane - lane_width * 0.5 + drift) - 0.83);
    const wheel = 1 - t.smooth(0.09, 0.64, track);
    const joint = 1 - t.smooth(0.035, 0.18, @min(lane, lane_width - lane));
    const tar = mix(hour(.{ 53, 54, 56 }, .{ 50, 51, 47 }), hour(.{ 68, 68, 69 }, .{ 62, 63, 55 }), n);
    // Exposed, oxidised aggregate beside dark polished wheel tracks. Use
    // signed coordinates so the two directions age independently.
    const chipped = t.fbm(along * 0.9 + 3, across * 0.4 - 7);
    const fade = t.smooth(0.42, 0.65, t.fbm(along * 0.065 + 11, across * 0.56) + (chipped - 0.47) * 0.4);
    const aged = if (noon) mix(tar, .{ 92, 91, 90 }, 0.5) else tar;
    const faded = mix(aged, if (noon) .{ 95, 93, 90 } else .{ 85, 83, 80 }, fade * 0.71);
    var c = mix(faded, if (noon) .{ 58, 58, 60 } else .{ 39, 39, 41 }, wheel * if (noon) 0.3 - 0.14 * n else 0.76 - 0.41 * n);
    if (!junction) {
        const inset = curb - cross;
        const worn = 1 - t.smooth(0.22, 0.44 + 0.85 * chipped, inset);
        const gutter = 1 - t.smooth(0.12, 0.34, inset);
        c = mix(c, .{ 98, 85, 72 }, worn * (0.28 + 0.6 * chipped));
        c = mix(c, .{ 35, 33, 31 }, gutter * 0.86);
    }

    // The renderer skips the old tarmac quads. Bake their cut edges and
    // fresh binder into the road colour so they keep the road's relief.
    if (line.kind != .alley) {
        const first = -edge + 6;
        const a = first + 12 * @round((along - first) / 12);
        if (repair(line, a)) |r| {
            const cut = @max(@abs(along - r.mid) - r.len, @abs(across - r.center) - r.width) + (chipped - 0.47) * 0.32;
            const binder = mix(.{ 43, 42, 41 }, .{ 61, 59, 58 }, chipped);
            c = mix(c, binder, 1 - t.smooth(-0.06, 0.16, cut));
            c = mix(c, .{ 29, 27, 26 }, (1 - t.smooth(0.03, 0.21, @abs(cut))) * 0.65);
        }
    }
    return api.shade(c, l * (1 - joint * @as(f32, if (junction) 0.04 else 0.16)));
}

const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

const stony = [_]Rect{
    .{ .x0 = -70.3, .z0 = 50.2, .x1 = -47, .z1 = 67.6 },
    .{ .x0 = 25.6, .z0 = -58.8, .x1 = 33.5, .z1 = -54.6 },
    .{ .x0 = 42.6, .z0 = -56.4, .x1 = 45.6, .z1 = -52.2 },
};

const grassy = [_]Rect{
    .{ .x0 = 21, .z0 = -67, .x1 = 28.4, .z1 = -58.8 },
    .{ .x0 = 21, .z0 = -58.9, .x1 = 25.6, .z1 = -54 },
    .{ .x0 = 8.6, .z0 = -60.4, .x1 = 17.4, .z1 = -57.6 },
    .{ .x0 = 42.6, .z0 = -65, .x1 = 45.6, .z1 = -56.4 },
};

pub fn gravelLot(x: f32, z: f32) bool {
    for (stony) |r| {
        if (x < r.x0 - 0.5 or x > r.x1 + 0.5 or z < r.z0 - 0.5 or z > r.z1 + 0.5) continue;
        if (inRect(r, x, z)) return true;
    }

    return false;
}

fn inRect(r: Rect, x: f32, z: f32) bool {
    const wobble = 0.5 * (leaves(x, z) - 0.5);

    return x > r.x0 + wobble and x < r.x1 - wobble and z > r.z0 + wobble and z < r.z1 - wobble;
}

fn grit(n: f32) [3]f32 {
    return mix(hour(.{ 104, 99, 92 }, .{ 150, 138, 118 }), hour(.{ 92, 88, 82 }, .{ 128, 118, 100 }), n);
}

fn lawnAt(x: f32, z: f32) [3]f32 {
    return mix(hour(.{ 66, 86, 24 }, .{ 98, 118, 78 }), hour(.{ 95, 110, 38 }, .{ 120, 128, 86 }), t.fbm(x * 0.4 + 1, z * 0.4 - 5));
}

fn yard(x: f32, z: f32, l: f32, n: f32) api.Rgb {
    const g = t.smooth(0.3, 0.46, t.fbm(x * 0.05 - 9, z * 0.05 + 4));

    return api.shade(mix(grit(n), lawnAt(x, z), g * 0.96), l);
}

fn padLayer(st: wd.Structure) ?u8 {
    return switch (st.tone) {
        .blob, .blob_soft, .tarmac => 11,
        .f_floor => if (st.max.y - st.min.y > 0.1) 1 else 5,
        .f_grey, .f_mint => 1,
        .tank => 15,
        else => null,
    };
}

fn padColor(st: wd.Structure) ?api.Rgb {
    if (st.max.y - st.min.y > 0.1) {
        return switch (st.tone) {
            .f_floor => if (noon) .{ 156, 149, 139 } else .{ 190, 187, 181 },
            .concrete, .pot => if (noon) .{ 146, 139, 130 } else .{ 172, 169, 163 },
            .f_grey => if (noon) .{ 142, 135, 126 } else .{ 168, 165, 159 },
            .f_mint => if (noon) .{ 158, 151, 140 } else .{ 186, 182, 172 },
            .tank => if (noon) .{ 138, 138, 129 } else .{ 150, 156, 150 },
            else => null,
        };
    }

    return switch (st.tone) {
        .marking => if (noon) .{ 193, 191, 180 } else .{ 212, 209, 198 },
        .mud => if (noon) .{ 100, 80, 61 } else .{ 126, 108, 87 },
        .cloth_yellow => if (noon) .{ 136, 117, 82 } else .{ 190, 160, 104 },
        .tarmac => if (noon) .{ 17, 20, 22 } else .{ 20, 28, 33 },
        .f_grey_dark => .{ 88, 87, 84 },
        .f_floor => if (noon) .{ 114, 109, 103 } else .{ 116, 112, 104 },
        .concrete => if (noon) .{ 114, 109, 102 } else .{ 142, 139, 131 },
        else => null,
    };
}

fn place(b: *Builder, e: K, x: f32, z: f32, yaw: f32, scale: f32) void {
    placeY(b, e, x, t.height(x, z), z, yaw, scale);
}

fn placeY(b: *Builder, e: K, x: f32, y: f32, z: f32, yaw: f32, scale: f32) void {
    b.putAt(kit.of(e), vec(x, y, z), yaw, scale);

    for (k.solids[@backingInt(e)]) |s| {
        const r = wd.rotBox(x, z, yaw, s[0] * scale, s[1] * scale, s[2] * scale, s[3] * scale);

        b.solid(.{ .box = .{ .min = vec(r[0], y + s[4] * scale, r[1]), .max = vec(r[2], y + s[5] * scale, r[3]) } });
    }
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    b.put(kit.of(e), x, z, yaw, 1);
}

fn putY(b: *Builder, e: K, x: f32, y: f32, z: f32, yaw: f32) void {
    b.putAt(kit.of(e), vec(x, y, z), yaw, 1);
}

fn paint(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, tone: api.Tone) void {
    b.deco(vec(x0, 0.012, z0), vec(x1, 0.04, z1), tone);
}

fn jitter(b: *Builder, a: f32) f32 {
    return b.rng.range(-a, a);
}

fn chance(b: *Builder, p: f32) bool {
    return b.rng.next() < p;
}

fn thin(x: f32, z: f32) bool {
    return hash(x * 3.7 + 11, z * 2.3 - 5) < 0.4;
}

const red_maples = [_][2]f32{
    .{ 40.8, -80.7 },
    .{ -10.3, -35.9 },
    .{ -50.9, -32.4 },
    .{ -27.2, -51.0 },
    .{ 17.1, -64.2 },
    .{ 48.8, -32.2 },
    .{ 30.5, 16.1 },
    .{ 66.2, -65.2 },
    .{ 16.5, -30.3 },
    .{ 81.5, -6.7 },
    .{ -82.0, -4.7 },
    .{ -64.3, 21.8 },
    .{ -12.9, 22.3 },
    .{ 4.2, 79.6 },
};

fn species(e: K, x: f32, z: f32, s: f32) K {
    if (e != .maple and e != .cherry and e != .tree) return e;

    for (red_maples) |p| {
        if (@abs(x - p[0]) < 0.6 and @abs(z - p[1]) < 0.6) return .maple;
    }

    if (@abs(x - 40.8) < 3 and @abs(z + 81) < 5) return .tree;
    if (e != .maple) return e;

    return if (s > 1.1 and @max(@abs(x), @abs(z)) < t.play) .cherry else .tree;
}

fn grow(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    const kind = species(e, x, z, s);

    remember(kind, x, z, s);
    b.put(kit.of(kind), x, z, yaw, s);
}

fn clump(b: *Builder, e: K, x: f32, z: f32, n: usize, spread: f32, lo: f32, hi: f32) void {
    var i: usize = 0;

    while (i < n) : (i += 1) {
        const a = @as(f32, @floatFromInt(i)) * 2.4 + b.rng.range(-0.5, 0.5);
        const r = if (i == 0) 0 else spread * b.rng.range(0.6, 1.1);

        grow(b, e, x + @cos(a) * r, z + @sin(a) * r, b.rng.range(0, 6), if (i == 0) hi else b.rng.range(lo, (lo + hi) / 2));
    }
}

fn width(e: K) f32 {
    return switch (e) {
        .parlour, .konbini, .wide => 8,
        .apartment, .tower => 12,
        else => 4,
    };
}

const Side = struct { x: f32, z: f32, dx: f32, dz: f32, yaw: f32, len: f32, kind: Street };

fn local(s: Side, along: f32, out: f32) [2]f32 {
    const ox = @sin(s.yaw);
    const oz = @cos(s.yaw);

    return .{ s.x + s.dx * along + ox * out, s.z + s.dz * along + oz * out };
}

fn pick(b: *Builder, kind: Street, room: f32) K {
    const r = b.rng.next();

    const want: K = switch (kind) {
        .main => if (r < 0.14) .parlour else if (r < 0.3) .wide else if (r < 0.52) .shop3 else if (r < 0.7) .shop2 else if (r < 0.82) .konbini else .corner,
        .secondary => if (r < 0.14) .tower else if (r < 0.3) .apartment else if (r < 0.48) .wide else if (r < 0.7) .shop2 else if (r < 0.85) .shop3 else .konbini,
        .alley => if (r < 0.45) .barhut else if (r < 0.8) .shop2 else .shop3,
        .edge => .shop2,
    };

    if (width(want) <= room) return want;

    return if (b.rng.next() < 0.5) .shop2 else .shop3;
}

fn underBridge(x: f32, z: f32) bool {
    if (@abs(z) > 14) return false;

    for (bridge_at) |bx| {
        if (x > bx - 2 and x < bx + 15) return true;
    }

    return false;
}

// Both frontage passes can request a condenser on the same bay. Seat its
// back on the painted facade, clear of signs and projecting window trim.
fn wallCondenser(b: *Builder, s: Side, e: K, mid: f32, side: f32) void {
    const Mount = struct { bay: f32, out: f32, base: f32 };
    const mount: Mount = switch (e) {
        .shop2 => .{ .bay = 0.54, .out = -0.36, .base = 3.32 },
        .shop3 => .{ .bay = 0.54, .out = -0.105, .base = 3.4 },
        .corner => .{ .bay = 0.54, .out = -0.16, .base = 3.5 },
        .wide => .{ .bay = 3, .out = -0.16, .base = 3.18 },
        .parlour => .{ .bay = 3, .out = -0.63, .base = 3.4 },
        // Short stores and recessed balconies have no clear mounting bay.
        else => return,
    };
    // A shop turned around in retouch no longer has this street frontage.
    const building = local(s, mid, -2);
    for (lifted) |q| {
        if (q[0] == e and @abs(building[0] - q[1]) < 0.05 and @abs(building[1] - q[2]) < 0.05) return;
    }

    const p = local(s, mid + side * mount.bay, mount.out);
    for (b.placed.items) |q| {
        if (q.kind != kit.of(.ac) or @abs(q.pos.y - mount.base) >= 0.6) continue;
        const dx = q.pos.x - p[0];
        const dz = q.pos.z - p[1];
        if (dx * dx + dz * dz < 0.95 * 0.95) return;
    }
    putY(b, .ac, p[0], mount.base, p[1], s.yaw);
}

fn frontage(b: *Builder, s: Side, e: K, along: f32) void {
    const w = width(e);
    const front: f32 = 0.0;
    const r = b.rng.next();
    const p = local(s, along, front + 0.9);
    const yaw = s.yaw;
    const bare = thin(p[0], p[1]);

    if (underBridge(p[0], p[1])) return;

    if (e == .barhut) {
        const lp = local(s, along - 1.2, front + 0.1);
        const rp = local(s, along + 1.2, front + 0.1);

        putY(b, .lantern, lp[0], 2.2, lp[1], yaw);
        putY(b, .lantern, rp[0], 2.2, rp[1], yaw);

        const np = local(s, along, front + 0.05);

        putY(b, .noren, np[0], 1.65, np[1], yaw);

        return;
    }

    if (s.kind == .main and w >= 4 and r < 0.45) {
        const a = local(s, along, front + 0.6);

        putY(b, .awning, a[0], 2.3, a[1], yaw);
    }

    if (r < 0.1) {
        put(b, .vending, p[0], p[1], yaw);

        if (w >= 8 and !bare) {
            const q = local(s, along + 1.2, front + 0.9);

            put(b, .vending, q[0], q[1], yaw);
        }
    } else if (r < 0.17) {
        if (!bare) put(b, .bikerack, p[0], p[1], yaw + hp);
    } else if (r < 0.22) {
        const q = local(s, along + 1.4, front + 0.6);

        if (!bare) {
            put(b, .potted, p[0], p[1], 0);
            put(b, .planter, q[0], q[1], yaw);
        }
    } else if (r < 0.26) {
        if (!bare) put(b, .board, p[0], p[1], yaw);
    } else if (r < 0.3) {
        if (!bare) put(b, if (p[0] > 0 and p[1] > 0) .crate else .bin, p[0], p[1], yaw);
    } else if (r < 0.42) {
        const sh = local(s, along, front + 0.3);

        put(b, .shutter, sh[0], sh[1], yaw);
    } else if (r < 0.45) {
        const a = b.rng.range(0, 3);
        const c = b.rng.range(0, 3);

        if (!bare) {
            put(b, .crate, p[0], p[1], a);
            putY(b, .crate, p[0], 0.36, p[1], c);
            put(b, .crate, local(s, along + 0.5, front + 0.9)[0], local(s, along + 0.5, front + 0.9)[1], 0.2);
        }
    }

    if (e == .shop3 or e == .corner or e == .wide or e == .parlour) {
        if (b.rng.next() < 0.5) {
            const kp = local(s, along + w / 2 - 0.6, front + 0.15);

            putY(b, .kanji, kp[0], 3.2, kp[1], yaw + hp);
        }
    }

    if (b.rng.next() < 0.2) {
        if (b.rng.next() < 0.5) {
            const ap = local(s, along - w / 2 + 0.8, front + 0.2);
            putY(b, .ac, ap[0], 0, ap[1], yaw);
        } else wallCondenser(b, s, e, along, -1);
    }
}

fn roll(x: f32, z: f32, n: f32) f32 {
    return hash(x * 1.37 + n * 17.1, z * 0.91 - n * 5.3);
}

fn faceOut(e: K) f32 {
    var m: f32 = 0;

    for (k.solids[@backingInt(e)]) |q| {
        if (q[4] < 1) m = @max(m, q[3]);
    }

    return -2 + m;
}

fn slab(b: *Builder, s: Side, a0: f32, a1: f32, o0: f32, o1: f32, y0: f32, y1: f32, tone: api.Tone) void {
    const p = local(s, a0, o0);
    const q = local(s, a1, o1);

    b.deco(vec(@min(p[0], q[0]), y0, @min(p[1], q[1])), vec(@max(p[0], q[0]), y1, @max(p[1], q[1])), tone);
}

fn stack(b: *Builder, x: f32, z: f32, yaw: f32, n: usize) void {
    put(b, .crate, x, z, yaw);

    if (n > 1) putY(b, .crate, x, 0.36, z, yaw + 0.3);
    if (n > 2) put(b, .crate, x + @cos(yaw) * 0.55, z - @sin(yaw) * 0.55, yaw - 0.2);
}

fn signed(b: *const Builder, x: f32, z: f32) bool {
    for (b.placed.items) |q| {
        if (q.kind == kit.of(.kanji) and @abs(q.pos.x - x) < 0.3 and @abs(q.pos.z - z) < 0.3) return true;
    }

    return false;
}

fn dress(b: *Builder, s: Side, e: K, mid: f32) void {
    const c = local(s, mid, 0);

    if (underBridge(c[0], c[1])) return;

    const h = wallHeight(e);
    const w = width(e);
    const f = faceOut(e);
    const l = mid - w / 2;
    const r = mid + w / 2;
    const yaw = s.yaw;
    const r0 = roll(c[0], c[1], 1);
    const r1 = roll(c[0], c[1], 2);
    const r2 = roll(c[0], c[1], 3);

    if (h >= 3) {
        const pipe = if (r0 < 0.5) l + 0.2 else r - 0.2;
        const meter = if (r0 < 0.5) l + 0.75 else r - 0.75;

        slab(b, s, pipe - 0.055, pipe + 0.055, f, f + 0.12, 0, h - 0.05, .f_pipe);
        slab(b, s, l + 0.1, r - 0.1, f, f + 0.035, 2.98, 3.02, .char);
        slab(b, s, meter - 0.02, meter + 0.02, f, f + 0.035, 1.5, 2.98, .char);

        const mp = local(s, meter, f + 0.2);

        put(b, .meter, mp[0], mp[1], yaw);

        if (r1 < 0.6) wallCondenser(b, s, e, mid, if (r0 < 0.5) 1 else -1);
    }

    if (e == .barhut) return;

    const near_l = local(s, l + 0.7, 0.75);
    const near_r = local(s, r - 0.8, 0.6);

    if (r2 < 0.4) {
        stack(b, near_l[0], near_l[1], yaw + r1, if (r1 < 0.5) 3 else 2);
    } else if (r2 < 0.6) {
        put(b, .bikerack, near_r[0], near_r[1], yaw + hp);
    } else if (r2 < 0.75) {
        put(b, .board, near_r[0], near_r[1], yaw);
    } else if (home(e)) {
        const vp = local(s, r - 0.9, 0.55);
        const pp = local(s, l + 0.8, 0.5);

        if (r1 < 0.55) {
            put(b, .vending, vp[0], vp[1], yaw);
        }

        put(b, .potted, pp[0], pp[1], r0 * 6);
    }

    if (shopfront(e) and e != .shop2 and e != .corner and r1 < 0.5) {
        const np = local(s, l + 1.4, f + 0.05);

        putY(b, .noren, np[0], 1.55, np[1], yaw);
    }

    if (home(e) and r0 > 0.5) {
        const pp = local(s, r - 0.5, 0.45);

        put(b, .potted, pp[0], pp[1], r2 * 6);
    }

    if ((e == .shop2 or e == .konbini or e == .shop3 or e == .corner) and r0 > 0.45) {
        const kp = local(s, r - 0.6, 0.15);

        if (!signed(b, kp[0], kp[1])) putY(b, .kanji, kp[0], 3.2, kp[1], yaw + hp);
    }

    const rh = roofHeight(e);

    if (rh > 0) {
        const ant = wd.rotPoint(c[0], c[1], yaw, -w / 2 + 1.0 + r1 * (w - 2), -0.6 - 2);
        const ax = ant[0];
        const az = ant[1];

        if (r2 > 0.35) {
            b.deco(vec(ax - 0.3, rh, az - 0.3), vec(ax + 0.3, rh + 0.12, az + 0.3), .f_grey_dark);
            b.deco(vec(ax - 0.04, rh, az - 0.04), vec(ax + 0.04, rh + 2.4, az + 0.04), .f_metal);
        } else {
            b.deco(vec(ax - 0.7, rh, az - 0.7), vec(ax + 0.7, rh + 0.25, az + 0.7), .f_grey_dark);
            b.deco(vec(ax - 0.55, rh + 0.25, az - 0.55), vec(ax + 0.55, rh + 1.6, az + 0.55), .tank);

            for ([_]f32{ rh + 0.25, rh + 0.9, rh + 1.56 }) |y| b.deco(vec(ax - 0.59, y, az - 0.59), vec(ax + 0.59, y + 0.05, az + 0.59), .f_metal);

            b.deco(vec(ax - 0.58, rh + 0.25, az - 0.025), vec(ax + 0.58, rh + 1.6, az + 0.025), .f_metal);
            b.deco(vec(ax - 0.025, rh + 0.25, az - 0.58), vec(ax + 0.025, rh + 1.6, az + 0.58), .f_metal);
            b.deco(vec(ax - 0.27, rh + 1.61, az + 0.1), vec(ax + 0.17, rh + 1.7, az + 0.46), .tank);
        }
    }
}

fn home(e: K) bool {
    return e == .apartment or e == .tower or e == .parlour;
}

fn shopfront(e: K) bool {
    return e == .shop2 or e == .shop3 or e == .wide;
}

fn edgeLines(b: *Builder, l: Line, along_z: bool) void {
    const inset = if (l.kind == .alley) l.hw - 0.45 else l.hw - sidewalk(l) - 0.3;
    const cross = if (along_z) &zs else &xs;
    var a: f32 = -edge;

    for (cross) |o| {
        if (o.hw == 0 and o.at > -edge) {
            edgeRun(b, l, along_z, inset, a, o.at);
            continue;
        }

        if (o.hw == 0) continue;

        const stop = o.at - o.hw - 1.0;

        edgeRun(b, l, along_z, inset, a, stop);

        if (rank(o.kind) > rank(l.kind)) {
            bar(b, l, along_z, stop - 0.5, 0, inset);
            bar(b, l, along_z, o.at + o.hw + 1.0, -inset, 0);
        }

        a = o.at + o.hw + 1.0;
    }
}

fn edgeRun(b: *Builder, l: Line, along_z: bool, inset: f32, a0: f32, a1: f32) void {
    if (a1 - a0 < 1) return;

    for ([_]f32{ -1, 1 }) |sd| {
        const c = l.at + sd * inset;

        if (along_z) paint(b, c - 0.075, a0, c + 0.075, a1, .marking) else paint(b, a0, c - 0.075, a1, c + 0.075, .marking);
    }
}

fn bar(b: *Builder, l: Line, along_z: bool, a: f32, o0: f32, o1: f32) void {
    if (along_z) paint(b, l.at + o0, a, l.at + o1, a + 0.45, .marking) else paint(b, a, l.at + o0, a + 0.45, l.at + o1, .marking);
}

// Roof deck under the equipment. Keep facade dimensions separate so
// this only changes the equipment resting on the rendered roof.
fn roofHeight(e: K) f32 {
    return switch (e) {
        .parlour => 8.49,
        .apartment => 8.17,
        .tower => 16.74,
        .konbini => 3.295,
        .corner => 9.255,
        .shop3 => 8.82,
        else => 0,
    };
}

fn rooftop(b: *Builder, e: K, x: f32, z: f32, yaw: f32) void {
    const h = roofHeight(e);

    if (h == 0) return;

    const w = width(e);

    const n: usize = @intFromFloat(@max(1, w / 6));
    var i: usize = 0;

    while (i < n) : (i += 1) {
        const lx = b.rng.range(-w / 2 + 0.8, w / 2 - 0.8);
        const lz = b.rng.range(-1.2, 1.2);
        const p = wd.rotPoint(x, z, yaw, lx, lz);
        const r = b.rng.next();

        if (thin(p[0], p[1])) {
            if (r < 0.45) _ = b.rng.range(0, 4);

            continue;
        }

        if (r < 0.45) {
            b.putAt(kit.of(.ac), vec(p[0], h, p[1]), yaw + @round(b.rng.range(0, 4)) * hp, 1);
        } else if (r < 0.65) {
            b.deco(vec(p[0] - 0.6, h, p[1] - 0.6), vec(p[0] + 0.6, h + 0.5, p[1] + 0.6), .f_grey_dark);
            b.putAt(kit.of(.drum), vec(p[0], h + 0.5, p[1]), 0, 1.4);
        } else if (r < 0.85) {
            b.deco(vec(p[0] - 0.9, h, p[1] - 0.7), vec(p[0] + 0.9, h + 2.1, p[1] + 0.7), .f_grey);
            b.deco(vec(p[0] - 1.0, h + 2.1, p[1] - 0.8), vec(p[0] + 1.0, h + 2.25, p[1] + 0.8), .f_grey_dark);
        } else {
            b.deco(vec(p[0] - 0.24, h, p[1] - 0.24), vec(p[0] + 0.24, h + 0.75, p[1] + 0.24), .f_grey);
            b.deco(vec(p[0] - 0.32, h + 0.75, p[1] - 0.32), vec(p[0] + 0.32, h + 0.87, p[1] + 0.32), .f_grey_dark);
        }
    }
}

fn wallHeight(e: K) f32 {
    return switch (e) {
        .shop2 => 5.6,
        .wide => 6.0,
        .parlour => 8.85,
        .apartment => 8.45,
        .tower => 16.85,
        .konbini => 3.39,
        .corner, .shop3 => 8.75,
        else => 0,
    };
}

fn backWindows(b: *Builder, s: Side, e: K, along: f32) void {
    const h = wallHeight(e);

    if (h < 5) return;

    const w = width(e);
    const floors: usize = @intFromFloat(@floor(h / 3.1));
    var f: usize = 0;

    while (f < floors) : (f += 1) {
        var u = -w / 2 + 2;

        while (u < w / 2 - 1) : (u += 4) {
            if (f == 0 and chance(b, 0.5)) continue;

            const y = 1.3 + @as(f32, @floatFromInt(f)) * 3.1;
            const a = local(s, along + u - 0.55, -4.06);
            const c = local(s, along + u + 0.55, -4.12);

            b.deco(vec(@min(a[0], c[0]), y, @min(a[1], c[1])), vec(@max(a[0], c[0]), y + 1.2, @max(a[1], c[1])), .f_black);

            const sa = local(s, along + u - 0.7, -4.05);
            const sc = local(s, along + u + 0.7, -4.2);

            b.deco(vec(@min(sa[0], sc[0]), y - 0.12, @min(sa[1], sc[1])), vec(@max(sa[0], sc[0]), y, @max(sa[1], sc[1])), .concrete);
        }
    }
}

const Later = struct { s: Side, e: K, along: f32 };

var pending: [640]Later = undefined;
var pending_n: usize = 0;

fn later(s: Side, e: K, along: f32) void {
    if (pending_n == pending.len) return;

    pending[pending_n] = .{ .s = s, .e = e, .along = along };
    pending_n += 1;
}

fn flush(b: *Builder) void {
    for (pending[0..pending_n]) |q| {
        if (q.e == .roof) gapExtra(b, q.s, q.along) else dress(b, q.s, q.e, q.along);
    }

    pending_n = 0;
}

fn gapDress(b: *Builder, s: Side, along: f32) void {
    for ([_]f32{ -1, 1 }) |sd| {
        const p = local(s, along + sd * 2.15, -1.5);
        const yaw = s.yaw + sd * hp;

        if (chance(b, 0.35)) {
            _ = b.rng.range(0, 2);

            b.putAt(kit.of(.ac), vec(p[0], 2.3, p[1]), yaw, 1);
        }
        if (chance(b, 0.5)) put(b, .meter, local(s, along + sd * 2.2, -0.8)[0], local(s, along + sd * 2.2, -0.8)[1], yaw);
    }

    const q = local(s, along, -3.2);

    if (!thin(q[0], q[1])) put(b, .potted, q[0], q[1], 0);

    later(s, .roof, along);
}

fn walled(b: *const Builder, s: Side, c: [2]f32, sd: f32, y: f32) bool {
    const from = vec(c[0], y, c[1]);
    const dir = vec(s.dx * sd, 0, s.dz * sd);

    for (b.solids.items) |piece| {
        if (piece.shape.raycast(from, dir, 3) != null) return true;
    }

    return false;
}

fn gapExtra(b: *Builder, s: Side, along: f32) void {
    const c = local(s, along, -1.5);

    if (underBridge(c[0], c[1])) return;

    const wb = local(s, along - 1.55, -2.6);
    const cr = local(s, along + 1.5, -3.6);

    put(b, .wheelie, wb[0], wb[1], s.yaw + hp);
    stack(b, cr[0], cr[1], s.yaw, 2);

    var tall = true;

    for ([_]f32{ -1, 1 }) |sd| {
        const high = walled(b, s, c, sd, 4.9);
        const top: f32 = if (high) 5.4 else if (walled(b, s, c, sd, 2.9)) 3.3 else 1.9;

        // Both neighbours are known now. A short end wall cannot carry
        // the condenser selected in gapDress at 2.3 m.
        if (top < 2.3) {
            const p = local(s, along + sd * 2.15, -1.5);
            take(b, .ac, p[0], p[1]);
        }

        slab(b, s, along + sd * 2.2 - 0.05, along + sd * 2.2 + 0.05, -3.5, -3.4, 0.2, top, .f_pipe);
        tall = tall and high;
    }

    if (!tall) return;

    slab(b, s, along - 2.25, along + 2.25, -0.6, -0.58, 4.4, 4.43, .char);
    slab(b, s, along - 2.25, along + 2.25, -2.1, -2.08, 4.8, 4.83, .char);
}

fn lineSide(b: *Builder, s: Side, gap: bool) void {
    var a: f32 = 0;
    const mid = s.len / 2;
    var gapped = !gap;

    while (a < s.len - 3.9) {
        const room = s.len - a;

        if (!gapped and a + 4 > mid - 2) {
            gapped = true;
            gapDress(b, s, a + 2.25);
            a += 4.5;

            continue;
        }

        const e = pick(b, s.kind, room);
        const w = width(e);
        const c = local(s, a + w / 2, -2);

        place(b, e, c[0], c[1], s.yaw, 1);
        rooftop(b, e, c[0], c[1], s.yaw);
        frontage(b, s, e, a + w / 2);
        later(s, e, a + w / 2);
        a += w;
    }

    if (s.len - a > 0.5) {
        const c = local(s, a + (s.len - a) / 2, -0.2);

        put(b, .blockwall, c[0], c[1], s.yaw);
    }
}

fn wallSide(b: *Builder, s: Side) void {
    var a: f32 = 2;

    var panel: usize = 0;

    while (a < s.len - 1) : (a += 4) {
        const c = local(s, a, -0.3);

        panel += 1;

        if (panel % 3 == 0) continue;

        put(b, if (s.kind == .edge) .stonefence else .blockwall, c[0], c[1], s.yaw);
    }
}

fn sides(x0: f32, z0: f32, x1: f32, z1: f32, kw: Street, ke: Street, ks: Street, kn: Street) [4]Side {
    return .{
        .{ .x = x0 + 4, .z = z0, .dx = 1, .dz = 0, .yaw = pi, .len = x1 - x0 - 8, .kind = ks },
        .{ .x = x1 - 4, .z = z1, .dx = -1, .dz = 0, .yaw = 0, .len = x1 - x0 - 8, .kind = kn },
        .{ .x = x0, .z = z1 - 4, .dx = 0, .dz = -1, .yaw = -hp, .len = z1 - z0 - 8, .kind = kw },
        .{ .x = x1, .z = z0 + 4, .dx = 0, .dz = 1, .yaw = hp, .len = z1 - z0 - 8, .kind = ke },
    };
}

fn rank(s: Street) u8 {
    return switch (s) {
        .edge => 0,
        .alley => 1,
        .secondary => 2,
        .main => 3,
    };
}

fn rowBlock(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, kw: Street, ke: Street, ks: Street, kn: Street, theme: Theme) void {
    const ss = sides(x0, z0, x1, z1, kw, ke, ks, kn);
    for (ss) |s| {
        if (s.kind == .edge) {
            wallSide(b, s);

            continue;
        }

        lineSide(b, s, true);
    }

    const corners = [_][4]f32{ .{ x0 + 2, z0 + 2, 2, 0 }, .{ x1 - 2, z0 + 2, 3, 0 }, .{ x0 + 2, z1 - 2, 2, 1 }, .{ x1 - 2, z1 - 2, 3, 1 } };

    for (corners) |c| {
        const a = ss[@intFromFloat(c[2])];
        const o = ss[@intFromFloat(c[3])];

        if (a.kind == .edge and o.kind == .edge) continue;

        const yaw = if (rank(a.kind) >= rank(o.kind)) a.yaw else o.yaw;

        if (a.kind == .edge or o.kind == .edge) {
            place(b, .shop2, c[0], c[1], yaw, 1);
        } else {
            place(b, .corner, c[0], c[1], yaw, 1);
            rooftop(b, .corner, c[0], c[1], yaw);
        }
    }

    backyard(b, x0 + 4.6, z0 + 4.6, x1 - 4.6, z1 - 4.6, theme);
}

fn wallLine(b: *Builder, e: K, ax: f32, az: f32, bx: f32, bz: f32, gap: f32) void {
    const dx = bx - ax;
    const dz = bz - az;
    const len = @sqrt(dx * dx + dz * dz);

    if (len < 1) return;

    const piece: f32 = 4;
    const n: usize = @intFromFloat(@max(1, @round(len / piece)));
    const step = len / @as(f32, @floatFromInt(n));
    const yaw = std.math.atan2(dx, dz) + hp;
    var i: usize = 0;

    while (i < n) : (i += 1) {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) * step;

        if (gap >= 0 and @abs(u - gap) < @max(step * 0.5, 2.1)) continue;

        put(b, e, ax + dx / len * u, az + dz / len * u, yaw);
    }
}

fn laundryPole(b: *Builder, x: f32, z: f32, along_x: bool) void {
    const y = t.height(x, z);
    const ex: f32 = if (along_x) 2.1 else 0.04;
    const ez: f32 = if (along_x) 0.04 else 2.1;

    for ([_]f32{ -1, 1 }) |sd| {
        const px = x + (if (along_x) sd * 2.1 else 0);
        const pz = z + (if (along_x) 0 else sd * 2.1);

        b.deco(vec(px - 0.05, y, pz - 0.05), vec(px + 0.05, y + 2.15, pz + 0.05), .f_metal);
        b.deco(vec(px - 0.18, y, pz - 0.18), vec(px + 0.18, y + 0.12, pz + 0.18), .concrete);
    }

    b.deco(vec(x - ex, y + 2.05, z - ez), vec(x + ex, y + 2.12, z + ez), .f_metal);
    putY(b, .laundry, x, y + 0.86, z, if (along_x) 0 else hp);
}

const Plot = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

fn spot(b: *Builder, p: Plot, pad: f32) [2]f32 {
    return .{ b.rng.range(p.x0 + pad, p.x1 - pad), b.rng.range(p.z0 + pad, p.z1 - pad) };
}

fn quarter(b: *Builder) f32 {
    return @round(b.rng.range(0, 4)) * hp;
}

fn scatterPlot(b: *Builder, p: Plot, kinds: []const K, want: usize, pad: f32) void {
    var i: usize = 0;
    var tries: usize = 0;
    const anchor = spot(b, p, 0.9);

    while (i < want and tries < want * 16) : (tries += 1) {
        const q = [2]f32{
            std.math.clamp(anchor[0] + jitter(b, 2.4), p.x0 + 0.7, p.x1 - 0.7),
            std.math.clamp(anchor[1] + jitter(b, 2.4), p.z0 + 0.7, p.z1 - 0.7),
        };

        if (wd.covered(b, q[0], q[1], pad)) continue;

        const e = kinds[@intFromFloat(@floor(b.rng.range(0, @as(f32, @floatFromInt(kinds.len)) - 0.01)))];

        grow(b, e, q[0], q[1], quarter(b) + jitter(b, 0.3), b.rng.range(0.85, 1.15));
        i += 1;
    }
}

fn beds(b: *Builder, x: f32, z: f32, n: usize) void {
    const spots = [_][2]f32{ .{ 0, 0 }, .{ 1.35, 0.25 }, .{ 0.2, 1.45 }, .{ 1.7, 1.6 }, .{ -1.25, 0.9 }, .{ 0.5, -1.35 } };

    b.deco(vec(x - 1.9, 0.005, z - 2.0), vec(x + 2.4, 0.036, z + 2.2), .mud);

    for (spots[0..@min(n, spots.len)]) |q| put(b, .bed, x + q[0], z + q[1], jitter(b, 0.25));
}

fn gardenPlot(b: *Builder, p: Plot) void {
    const cx = (p.x0 + p.x1) / 2;
    const cz = (p.z0 + p.z1) / 2;

    beds(b, cx + jitter(b, 0.8), cz + jitter(b, 0.8), 3 + @as(usize, @intFromFloat(b.rng.range(0, 2.99))));
    put(b, .compost, p.x0 + 1, p.z1 - 1, quarter(b));
    put(b, .barrow, p.x0 + 2.3, p.z1 - 1.1, 0.6);
    scatterPlot(b, p, &.{ .olive, .potted, .bush }, 2, 1);
}

fn laundryPlot(b: *Builder, p: Plot) void {
    const w = p.x1 - p.x0;
    const d = p.z1 - p.z0;
    const along_x = w >= d;
    const cx = (p.x0 + p.x1) / 2;
    const cz = (p.z0 + p.z1) / 2;

    b.deco(vec(p.x0 + 0.8, 0.005, p.z0 + 0.8), vec(p.x1 - 0.8, 0.033, p.z1 - 0.8), .concrete);
    laundryPole(b, cx, cz - (if (along_x) d * 0.18 else 0), along_x);
    put(b, .wheelie, p.x0 + 0.8, p.z0 + 0.8, 0.2);
    scatterPlot(b, p, &.{ .potted, .planter, .drum, .crate }, 2, 1);
}

fn shedPlot(b: *Builder, p: Plot) void {
    const big = (p.x1 - p.x0) > 6.5 and (p.z1 - p.z0) > 6.5;

    if (big) put(b, .shed, p.x1 - 2.4, p.z1 - 2.4, quarter(b)) else put(b, .toolshed, p.x1 - 1.4, p.z1 - 1.4, quarter(b));

    put(b, .firewood, p.x0 + 1.4, p.z1 - 0.8, 0);
    scatterPlot(b, p, &.{ .crate, .drum, .rock, .barrow }, 3, 1);
}

fn patioPlot(b: *Builder, p: Plot) void {
    const cx = (p.x0 + p.x1) / 2;
    const cz = (p.z0 + p.z1) / 2;

    b.deco(vec(cx - 2.2, 0.005, cz - 2.2), vec(cx + 2.2, 0.06, cz + 2.2), .f_floor);
    put(b, .grill, cx - 1.2, cz - 1.2, quarter(b));
    put(b, .bench, cx + 0.8, cz + 1.4, 0);
    scatterPlot(b, p, &.{ .potted, .planter, .bush, .olive }, 2, 1);
}

fn storePlot(b: *Builder, p: Plot) void {
    place(b, .barhut, p.x1 - 2.2, p.z0 + 2.2, 0, 1);
    putY(b, .lantern, p.x1 - 3.4, 2.2, p.z0 + 4.3, 0);
    putY(b, .lantern, p.x1 - 1.0, 2.2, p.z0 + 4.3, 0);
    put(b, .crate, p.x0 + 0.8, p.z0 + 0.8, 0.3);
    putY(b, .crate, p.x0 + 0.8, t.height(p.x0 + 0.8, p.z0 + 0.8) + 0.36, p.z0 + 0.8, 0.1);
    put(b, .crate, p.x0 + 1.3, p.z0 + 0.9, 0.2);
    scatterPlot(b, p, &.{ .drum, .wheelie, .crate }, 2, 1);
}

const Yard = enum { blossom, maple, green };
const Fill = enum { garden, laundry, shed, patio, store };
const Theme = struct { tree: Yard, a: Fill, b: Fill };

const themes = [_]Theme{
    .{ .tree = .blossom, .a = .patio, .b = .laundry },
    .{ .tree = .maple, .a = .shed, .b = .garden },
    .{ .tree = .green, .a = .store, .b = .laundry },
    .{ .tree = .blossom, .a = .garden, .b = .shed },
    .{ .tree = .maple, .a = .store, .b = .patio },
    .{ .tree = .green, .a = .laundry, .b = .shed },
};

fn fillPlot(b: *Builder, p: Plot, f: Fill) void {
    if (p.x1 - p.x0 < 3.5 or p.z1 - p.z0 < 3.5) return;

    switch (f) {
        .garden => gardenPlot(b, p),
        .laundry => laundryPlot(b, p),
        .shed => shedPlot(b, p),
        .patio => patioPlot(b, p),
        .store => storePlot(b, p),
    }
}

fn brokenFence(b: *Builder, e: K, ax: f32, az: f32, bx: f32, bz: f32, gap: f32) void {
    const dx = bx - ax;
    const dz = bz - az;
    const len = @sqrt(dx * dx + dz * dz);
    const n: usize = @intFromFloat(@max(1, @round(len / 4)));
    const step = len / @as(f32, @floatFromInt(n));
    const yaw = std.math.atan2(dx, dz) + hp;
    var i: usize = 0;

    while (i < n) : (i += 1) {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) * step;
        const x = ax + dx / len * u;
        const z = az + dz / len * u;

        if (@abs(u - gap) < @max(step * 0.5, 2.1)) continue;
        if (hash(x * 0.9 + 2, z * 1.1) < 0.34) continue;

        put(b, e, x, z, yaw);
    }
}

fn paths(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const cx = (x0 + x1) / 2;
    const cz = (z0 + z1) / 2;

    b.deco(vec(cx - 1.2, 0.004, z0), vec(cx + 1.2, 0.03, z1), .f_floor);
    b.deco(vec(x0, 0.004, cz - 1.2), vec(cx - 1.2, 0.03, cz + 1.2), .f_floor);
    b.deco(vec(cx + 1.2, 0.004, cz - 1.2), vec(x1, 0.03, cz + 1.2), .f_floor);
}

fn edges(b: *Builder, e: K, x0: f32, z0: f32, x1: f32, z1: f32) void {
    brokenFence(b, e, x0 + 0.3, z0 + 0.3, x1 - 0.3, z0 + 0.3, (x1 - x0) / 2);
    brokenFence(b, e, x0 + 0.3, z1 - 0.3, x1 - 0.3, z1 - 0.3, (x1 - x0) / 2);
    brokenFence(b, e, x0 + 0.3, z0 + 0.3, x0 + 0.3, z1 - 0.3, (z1 - z0) / 2);
    brokenFence(b, e, x1 - 0.3, z0 + 0.3, x1 - 0.3, z1 - 0.3, (z1 - z0) / 2);
}

fn nursery(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const cx = (x0 + x1) / 2;
    const cz = (z0 + z1) / 2;

    edges(b, .stonefence, x0, z0, x1, z1);
    paths(b, x0, z0, x1, z1);

    put(b, .greenhouse, cx + 4.2, cz + 7.6, 0);
    put(b, .greenhouse, cx + 8.8, cz + 6.4, 0);
    clump(b, .potted, cx + 3.2, cz + 2.8, 3, 1.1, 0.8, 1.2);

    beds(b, cx - 8.4, cz - 8.2, 6);
    beds(b, cx - 3.9, cz - 5.4, 4);
    beds(b, cx - 8.8, cz + 4.6, 3);
    wallLine(b, .blockwall, cx - 11, cz - 2.6, cx - 3, cz - 2.6, -1);
    put(b, .compost, cx - 10.6, cz - 4.2, 0);
    put(b, .compost, cx - 9.6, cz - 4.0, 0.3);
    put(b, .barrow, cx - 6.2, cz - 8.8, 1.1);

    place(b, .barhut, cx + 7.6, cz - 8.4, 0, 1);
    put(b, .firewood, cx + 3.8, cz - 9.6, 0);
    put(b, .drum, cx + 10.4, cz - 5.4, 0);
    put(b, .drum, cx + 9.7, cz - 4.9, 0);
    put(b, .bench, cx + 4.4, cz - 3.4, pi);

    grow(b, .cherry, cx - 6.4, cz + 8.6, 1.2, 1.5);
    grow(b, .cherry, cx - 10.0, cz + 10.0, 3.1, 0.9);
    clump(b, .bush, cx - 3.4, cz + 10.4, 3, 1.3, 0.9, 1.6);
    grow(b, .maple, cx + 10.2, cz - 10.2, 0.4, 1.15);
    put(b, .vending, x0 + 1.5, cz + 2.4, hp);
    put(b, .lamp, cx + 1.6, cz + 1.6, 0);
}

fn stall(b: *Builder, x: f32, z: f32, yaw: f32) void {
    place(b, .barhut, x, z, yaw, 1);

    for ([_]f32{ -1.45, -0.75, 0.75, 1.45 }) |lx| {
        const q = wd.rotPoint(x, z, yaw, lx, 2.15);

        putY(b, .lantern, q[0], 2.2, q[1], yaw);
    }

    const n = wd.rotPoint(x, z, yaw, 0, 2.05);

    putY(b, .noren, n[0], 1.65, n[1], yaw);
}

fn lanternString(b: *Builder, x0: f32, x1: f32, z: f32) void {
    b.deco(vec(x0 - 0.08, 0, z - 0.08), vec(x0 + 0.08, 3.7, z + 0.08), .f_grey_dark);
    b.deco(vec(x1 - 0.08, 0, z - 0.08), vec(x1 + 0.08, 3.7, z + 0.08), .f_grey_dark);
    b.deco(vec(x0 + 0.08, 3.56, z - 0.015), vec(x1 - 0.08, 3.59, z + 0.015), .f_black);

    var x = x0 + 0.9;

    while (x < x1 - 0.6) : (x += 1.25) putY(b, .lantern, x, 3.07, z, 0);
}

fn nightMarket(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const cx = (x0 + x1) / 2;
    const cz = (z0 + z1) / 2;

    edges(b, .blockwall, x0, z0, x1, z1);
    paths(b, x0, z0, x1, z1);
    b.deco(vec(cx - 6, 0.005, cz - 5.5), vec(cx + 6, 0.045, cz + 5.5), .mud);

    stall(b, cx - 9.2, cz - 4.4, hp);
    stall(b, cx - 9.2, cz + 1.4, hp);
    stall(b, cx - 3.6, cz + 9.2, pi);
    stall(b, cx + 9.4, cz + 3.4, -hp);
    stall(b, cx + 4.4, cz - 9.2, 0);

    lanternString(b, cx - 5.8, cx + 5.8, cz - 3.4);
    lanternString(b, cx - 5.8, cx + 5.8, cz + 3.6);
    lanternString(b, cx - 5.8, cx + 5.8, cz + 0.1);
    b.deco(vec(cx - 6.4, 0.006, cz - 6.0), vec(cx + 6.4, 0.02, cz + 6.0), .blob_soft);

    for ([_][3]f32{ .{ -8.6, -7.0, 0.3 }, .{ 7.8, -6.8, 1.2 }, .{ 8.2, 7.6, 2.0 }, .{ -7.4, 8.8, 0.7 }, .{ 0.4, -9.8, 1.6 } }) |q| {
        stack(b, cx + q[0], cz + q[1], q[2], 3);
        put(b, .drum, cx + q[0] + 0.9, cz + q[1] + 0.4, 0);
    }

    for ([_][3]f32{ .{ -5.4, -2.0, 0 }, .{ 5.6, 2.2, pi }, .{ -1.0, 6.4, hp }, .{ 1.2, -6.2, -hp } }) |q| {
        put(b, .board, cx + q[0], cz + q[1], q[2]);
        put(b, .potted, cx + q[0] + 0.7, cz + q[1] + 0.5, 0);
    }

    putY(b, .awning, cx + 3.2, 2.3, cz + 7.2, pi);
    putY(b, .awning, cx - 4.8, 2.3, cz - 6.6, 0);
    put(b, .cone, cx - 6.2, cz + 0.4, 0);
    put(b, .cone, cx - 6.0, cz + 1.1, 0);
    put(b, .bikerack, x0 + 2.2, cz + 5.0, hp);

    put(b, .ramen, cx + 3.2, cz + 8.4, pi);
    put(b, .ramen, cx - 4.8, cz - 8.6, 0);
    put(b, .bench, cx - 1.9, cz + 1.5, 0);
    put(b, .bench, cx + 2.6, cz - 1.2, hp);
    grow(b, .maple, cx + 9.4, cz - 7.4, 2.2, 1.6);
    grow(b, .maple, cx + 7.0, cz + 10.2, 0.7, 1.0);
    put(b, .crate, cx - 9.8, cz + 7.2, 0.2);
    put(b, .crate, cx - 9.2, cz + 7.4, 0.9);
    putY(b, .crate, cx - 9.8, 0.36, cz + 7.2, 0.5);
    put(b, .drum, cx - 10.4, cz + 8.4, 0);
    put(b, .drum, cx - 9.6, cz + 9.0, 0);
    put(b, .vending, x0 + 1.5, cz - 10.2, hp);
}

fn backyard(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, theme: Theme) void {
    if (x1 - x0 < 4 or z1 - z0 < 4) return;

    const cx = (x0 + x1) / 2 + jitter(b, 2);
    const cz = (z0 + z1) / 2 + jitter(b, 2);
    const lane: f32 = 2;
    const quads = [_]Plot{
        .{ .x0 = x0, .z0 = z0, .x1 = cx - lane, .z1 = cz - lane },
        .{ .x0 = cx + lane, .z0 = z0, .x1 = x1, .z1 = cz - lane },
        .{ .x0 = x0, .z0 = cz + lane, .x1 = cx - lane, .z1 = z1 },
        .{ .x0 = cx + lane, .z0 = cz + lane, .x1 = x1, .z1 = z1 },
    };
    const first: usize = @intFromFloat(@floor(b.rng.range(0, 3.99)));
    const second = (first + 1 + @as(usize, @intFromFloat(@floor(b.rng.range(0, 2.99))))) % 4;
    const grove = for (0..4) |q| {
        if (q != first and q != second) break q;
    } else 0;

    b.deco(vec(cx - lane + 0.2, 0.004, z0), vec(cx + lane - 0.2, 0.03, z1), .f_floor);
    b.deco(vec(x0, 0.004, cz - lane + 0.2), vec(cx - lane + 0.2, 0.03, cz + lane - 0.2), .f_floor);
    b.deco(vec(cx + lane - 0.2, 0.004, cz - lane + 0.2), vec(x1, 0.03, cz + lane - 0.2), .f_floor);

    for ([_]usize{ first, second }, [_]Fill{ theme.a, theme.b }, 0..) |qi, f, order| {
        const q = quads[qi];
        const lane_z = if (qi < 2) q.z1 else q.z0;
        const lane_x = if (qi % 2 == 0) q.x1 else q.x0;

        wallLine(b, .blockwall, q.x0 + 0.2, lane_z, q.x1 - 0.2, lane_z, (q.x1 - q.x0) * 0.5);

        if (order == 0) wallLine(b, .stonefence, lane_x, q.z0 + 0.2, lane_x, q.z1 - 0.2, (q.z1 - q.z0) * 0.5);

        fillPlot(b, .{ .x0 = q.x0 + 0.5, .z0 = q.z0 + 0.5, .x1 = q.x1 - 0.5, .z1 = q.z1 - 0.5 }, f);
    }

    const g = quads[grove];
    const gx = (g.x0 + g.x1) / 2;
    const gz = (g.z0 + g.z1) / 2;
    const wanted: K = switch (theme.tree) {
        .blossom => .cherry,
        .maple => .maple,
        .green => .tree,
    };
    var tries: usize = 0;

    while (tries < 24) : (tries += 1) {
        const px = gx + jitter(b, 2.5);
        const pz = gz + jitter(b, 2.5);

        if (wd.covered(b, px, pz, 1.8)) continue;

        grow(b, wanted, px, pz, b.rng.range(0, 6), if (theme.tree == .green) 1.15 else 1.4);
        grow(b, wanted, px + 2.7, pz + 1.9, b.rng.range(0, 6), 0.8);
        grow(b, .bush, px - 1.5, pz + 1.2, b.rng.range(0, 6), 1.5);
        put(b, .rock, px - 1.1, pz - 1.4, b.rng.range(0, 6));

        break;
    }

    var a: f32 = x0 + 1;

    while (a < x1 - 1) : (a += 9.5) {
        if (chance(b, 0.15)) put(b, .ac, a, z0 + 0.35, 0);
        if (chance(b, 0.15)) put(b, .ac, a, z1 - 0.35, pi);
    }
}

fn park(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const cx = (x0 + x1) / 2;
    const cz = (z0 + z1) / 2;
    const px = cx - 4;
    const pz = cz - 3;

    edges(b, .stonefence, x0, z0, x1, z1);
    pondRocks(b, px, pz);

    grow(b, .cherry, cx - 6.5, cz + 4.6, 0.6, 2.3);

    grow(b, .bush, px + 3.4, pz - 7.9, 0.2, 1.3);
    grow(b, .bush, px - 5.6, pz + 4.7, 1.7, 1.5);

    clump(b, .cherry, cx + 10.2, cz + 5.5, 3, 3.6, 0.75, 1.25);
    clump(b, .cherry, cx + 9.8, cz + 10.4, 2, 2.4, 0.8, 1.0);
    clump(b, .maple, cx + 10.0, cz - 9.6, 3, 2.7, 0.7, 1.15);
    grow(b, .tree, x0 + 3.6, z0 + 3.6, 1, 1.2);
    clump(b, .bush, x0 + 2.4, cz + 1.5, 3, 1.4, 1.0, 1.8);
    clump(b, .bush, cx - 5.6, cz + 11.0, 3, 1.3, 0.9, 1.5);

    put(b, .bench, px - 1.6, pz - 7.6, 0);
    put(b, .bench, px + 7.8, pz - 4.55, -hp + 0.45);
    put(b, .bench, cx + 7.4, cz + 9.6, -hp);
    put(b, .rock, px + 5.15, pz + 3.95, 0.7);
    put(b, .lamp, cx + 7.6, cz - 7, -hp);
    put(b, .lamp, cx - 2, cz + 11.4, pi);
    put(b, .bin, cx + 8.3, z0 + 2.4, 0);
    put(b, .vending, x0 + 2, cz + 6.6, hp);
    put(b, .bikerack, x1 - 3, cz + 0.6, hp);
}

fn pondRocks(b: *Builder, px: f32, pz: f32) void {
    const ring = [_][3]f32{ .{ 0.08, 1.5, 0.3 }, .{ 0.3, 0.6, -0.1 }, .{ -0.14, 0.5, 0.0 }, .{ 1.1, 0.9, 0.2 }, .{ 1.32, 0.45, -0.05 }, .{ 2.0, 1.2, 0.25 }, .{ 2.24, 0.55, 0.0 }, .{ 1.83, 0.42, -0.1 }, .{ 2.9, 0.7, 0.1 }, .{ 3.4, 1.6, 0.35 }, .{ 3.66, 0.7, 0.05 }, .{ 3.18, 0.48, -0.1 }, .{ 4.2, 0.8, 0.15 }, .{ 4.44, 0.42, -0.05 }, .{ 4.95, 1.1, 0.2 }, .{ 5.18, 0.55, 0.0 }, .{ 5.62, 0.5, 0.05 }, .{ 5.92, 0.9, 0.2 } };

    for (ring, 0..) |q, i| {
        const r = pondRadius(q[0]) + q[2] * q[1] + 0.05;
        const x = px + @cos(q[0]) * r;
        const z = pz + @sin(q[0]) * r;
        const yaw = @as(f32, @floatFromInt(i)) * 2.39;

        b.putAt(kit.of(.rock), vec(x, t.height(x, z) - 0.12 * q[1], z), yaw, q[1] * 1.35);
    }
}

fn streets(b: *Builder) void {
    for (xs) |l| {
        if (l.kind == .edge) continue;

        poles(b, l.at - l.hw + 0.4, -edge + 4, l.at - l.hw + 0.4, edge - 4, true);
        lamps(b, l.at + l.hw - 0.5, -edge + 8, l.at + l.hw - 0.5, edge - 8, true);

        if (l.kind != .alley) {
            dashes(b, l.at, true);
            zebra(b, l);
            patches(b, l, true);
        }

        kerbs(b, l, true);

        if (l.kind == .secondary) edgeLines(b, l, true);
    }

    for (zs) |l| {
        if (l.kind == .edge) continue;

        poles(b, -edge + 4, l.at + l.hw - 0.4, edge - 4, l.at + l.hw - 0.4, false);
        lamps(b, -edge + 8, l.at - l.hw + 0.5, edge - 8, l.at - l.hw + 0.5, false);

        if (l.kind == .secondary) dashes(b, l.at, false);

        if (l.kind != .alley) kerbs(b, l, false);
        if (l.kind == .main) patches(b, l, false);

        if (l.kind == .alley) edgeLines(b, l, false);
    }

    avenueLines(b);

    for ([_]f32{ -1, 1 }) |sd| {
        put(b, .signal, sd * 6, sd * 10.5, if (sd < 0) pi else 0);
        put(b, .signal, -sd * 6.4, sd * 12, if (sd < 0) -hp else hp);
    }

    for ([_]f32{ -1, 1 }) |sd| {
        for ([_]f32{ -10, -6, -2, 2, 6, 10 }) |z| put(b, .guardrail, sd * (edge - 0.5), z, hp);

        for (xs) |l| {
            if (l.kind == .edge) continue;

            var rx: f32 = l.at - l.hw + 2.3;

            while (rx < l.at + l.hw - 1) : (rx += 4) put(b, .guardrail, rx, sd * (edge - 0.5), 0);
        }

        for (zs) |l| {
            if (l.kind != .alley) continue;

            put(b, .guardrail, sd * (edge - 0.5), l.at, hp);
        }
    }

    for (xs) |lx| {
        for (zs) |lz| {
            if (lx.kind == .edge or lz.kind == .edge) continue;

            if (lx.kind != .alley and lz.kind != .alley) {
                put(b, .mirror, lx.at - lx.hw + mirror_in, lz.at - lz.hw + mirror_in, pi * 0.25);

                continue;
            }

            put(b, .mirror, lx.at + lx.hw - mirror_in, lz.at + lz.hw - mirror_in, -pi * 0.75);
        }
    }
}

fn avenueLines(b: *Builder) void {
    const runs = [_][2]f32{ .{ -edge, -side_at - 5 }, .{ -side_at + 5, -11 }, .{ 11, side_at - 5 }, .{ side_at + 5, edge } };

    for (runs) |r| {
        paint(b, r[0], -0.08, r[1], 0.08, .paint_line);

        var x = r[0] + 1;

        while (x + 3 <= r[1]) : (x += 7) {
            for ([_]f32{ -5, 5 }) |z| paint(b, x, z - 0.07, x + 3, z + 0.07, .marking);
        }
    }
}

pub const soil_depth = 0.045;

fn island(b: *Builder, x: f32, z: f32) void {
    b.mass(vec(x - 1.6, 0, z - 0.55), vec(x + 1.6, 1.05, z + 0.55), .pot);
    grow(b, .bush, x - 0.7, z, 0.1, 1.2);
    grow(b, .bush, x + 0.75, z, 1.9, 0.95);

    for (b.placed.items[b.placed.items.len - 2 ..]) |*q| q.pos.y = 1.05 - soil_depth;
}

const crossing_half: f32 = 1.3;
const crossings = [_]f32{ -alley_at, -11.5, 11.5, alley_at };

fn stripes(b: *Builder, l: Line, at: f32) void {
    const curb = l.hw - sidewalk(l);
    const count = @floor((curb * 2 - 0.5) / 0.9);
    var i: f32 = 0;

    while (i < count) : (i += 1) {
        const c = l.at + (i - (count - 1) / 2) * 0.9;

        b.deco(vec(c - 0.23, 0.012, at - crossing_half), vec(c + 0.23, 0.04, at + crossing_half), .marking);
    }
}

fn zebra(b: *Builder, l: Line) void {
    for (crossings) |at| stripes(b, l, at);
}

const Repair = struct { mid: f32, center: f32, len: f32, width: f32 };

fn repair(l: Line, a: f32) ?Repair {
    if (a < -edge + 6 or a >= edge - 6) return null;
    const r = hash(a * 0.7 + l.at, l.at * 1.3 - 4);
    if (r > 0.24) return null;
    const lane = (l.hw - sidewalk(l)) / 2;
    return .{
        .mid = a + r * 5,
        .center = l.at + (if (r < 0.12) lane else -lane) * 0.9,
        .len = 1.1 + hash(a + 3, l.at) * 1.1,
        .width = 0.55 + hash(a - 9, l.at + 2) * 0.35,
    };
}

fn patches(b: *Builder, l: Line, along_z: bool) void {
    var a: f32 = -edge + 6;

    while (a < edge - 6) : (a += 12) {
        const r = repair(l, a) orelse continue;
        const long = r.len;
        const wide = r.width;
        const c = r.center;
        const m = r.mid;

        if (along_z) b.deco(vec(c - wide, 0.004, m - long), vec(c + wide, 0.012, m + long), .tarmac) else b.deco(vec(m - long, 0.004, c - wide), vec(m + long, 0.012, c + wide), .tarmac);
    }
}

fn dashes(b: *Builder, at: f32, along_z: bool) void {
    var a: f32 = -edge;

    while (a < edge) : (a += 8) {
        if (@abs(a) < 16 and along_z) continue;
        if (along_z and @abs(@abs(a + 2) - alley_at) < 2.4 + crossing_half) continue;
        if (along_z and at == xs[2].at and @abs(a + 53.5) < 2.4 + crossing_half) continue;

        if (along_z) paint(b, at - 0.08, a, at + 0.08, a + 4, .marking) else paint(b, a, at - 0.08, a + 4, at + 0.08, .marking);
    }
}

const pole_gap: f32 = 16.38;
const pole_in: f32 = 0.5165;

const Drop = struct { x: f32, z: f32, along_z: bool, far: f32 };

var drops: [64]Drop = undefined;
var drop_n: usize = 0;

fn poles(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, along_z: bool) void {
    const len = if (along_z) z1 - z0 else x1 - x0;
    const yaw: f32 = if (along_z) 0 else hp;
    var a: f32 = 0;
    var last: ?f32 = null;

    while (a <= len) : (a += pole_gap) {
        const x = if (along_z) x0 else x0 + a;
        const z = if (along_z) z0 + a else z0;

        if (underBridge(x, z)) {
            last = null;

            continue;
        }

        if (near(if (along_z) z else x, if (along_z) &zs else &xs)) |s| {
            if (s.kind != .edge and s.kind != .alley) continue;
        }

        const px = if (along_z) x - pole_in else x;
        const pz = if (along_z) z else z + pole_in;

        put(b, .pole, px, pz, yaw);

        if (last) |from| {
            const mid = (a + from) / 2;
            const kind: K = if (a - from > pole_gap * 1.5) .longspan else .span;

            if (along_z) putY(b, kind, px, 0, z0 + mid, yaw) else putY(b, kind, x0 + mid, 0, pz, yaw);
        }

        last = a;

        if (near(if (along_z) x else z, if (along_z) &xs else &zs)) |l| {
            if (drop_n < drops.len) {
                drops[drop_n] = .{ .x = px, .z = pz, .along_z = along_z, .far = 2 * l.hw + 0.1 };
                drop_n += 1;
            }
        }
    }
}

fn facade(b: *const Builder, d: Drop, y: f32) ?f32 {
    const dir = if (d.along_z) vec(1, 0, 0) else vec(0, 0, -1);
    const from = vec(d.x, y, d.z).add(dir.scale(d.far * 0.6));
    var reach = d.far * 0.4 + 2;
    var found = false;

    for (b.solids.items) |piece| {
        const hit = piece.shape.raycast(from, dir, reach) orelse continue;

        reach = hit.t;
        found = true;
    }

    return if (found) d.far * 0.6 + reach + 0.2 else null;
}

fn strings(b: *Builder) void {
    for (drops[0..drop_n]) |d| {
        for ([_]f32{ 6.55, 5.75, 4.95, 4.15 }) |top| {
            const len = facade(b, d, top + 0.25) orelse continue;

            for ([_]f32{ 0, 0.4 }) |down| {
                const mid = len / 2;

                b.putAt(kit.of(.drop), vec(if (d.along_z) d.x + mid else d.x, top - down, if (d.along_z) d.z else d.z - mid), if (d.along_z) hp else 0, len / 10);
            }

            break;
        }
    }
}

fn kerbs(b: *Builder, l: Line, along_z: bool) void {
    const curb = l.hw - sidewalk(l);
    var a: f32 = -edge + 5;
    var n: f32 = 0;

    while (a < edge - 5) : (a += 9) {
        n += 1;

        if (near(a, if (along_z) &zs else &xs)) |o| {
            if (o.hw > 0) continue;
        }

        for ([_]f32{ -1, 1 }) |sd| {
            if (@mod(n, 2) == 0) continue;

            const c = l.at + sd * (curb - 0.32);

            if (along_z) putY(b, .grate, c, 0.004, a, hp) else putY(b, .grate, a, 0.004, c, 0);
        }

        if (@mod(n, 3) == 0) {
            const c = l.at + (if (l.kind == .main) @as(f32, 3.2) else @as(f32, 1.2));

            if (along_z) putY(b, .manhole, c, 0.004, a + 2, 0) else putY(b, .manhole, a + 2, 0.004, c, 0);
        }
    }
}

fn lamps(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, along_z: bool) void {
    const len = if (along_z) z1 - z0 else x1 - x0;
    var a: f32 = 6;

    while (a <= len) : (a += 18) {
        const x = if (along_z) x0 else x0 + a;
        const z = if (along_z) z0 + a else z0;

        if (near(if (along_z) z else x, if (along_z) &zs else &xs) != null) continue;

        if (underBridge(x, z)) continue;

        put(b, .lamp, x, z, if (along_z) -hp else pi);
    }
}

fn footbridge(b: *Builder, x: f32) void {
    const parapet: wd.Tone = .f_floor;
    const deck: f32 = 5.4;
    const hw: f32 = 1.5;
    const z0: f32 = -13;
    const z1: f32 = 13;

    b.mass(vec(x - hw, deck - 0.35, z0), vec(x + hw, deck, z1), .concrete);
    b.deco(vec(x - hw, deck, z0), vec(x - hw + 0.12, deck + 1.1, z1), parapet);
    b.deco(vec(x + hw - 0.12, deck, z0 + 2.78), vec(x + hw, deck + 1.1, z1 - 2.78), parapet);
    b.solid(.{ .box = .{ .min = vec(x - hw - 0.05, deck, z0), .max = vec(x - hw + 0.12, deck + 1.1, z1) } });
    b.solid(.{ .box = .{ .min = vec(x + hw - 0.12, deck, z0 + 2.78), .max = vec(x + hw + 0.05, deck + 1.1, z1 - 2.78) } });

    for ([_]f32{ z0, z1 - 0.12 }) |ez| b.mass(vec(x - hw + 0.12, deck, ez), vec(x + hw, deck + 1.1, ez + 0.12), parapet);

    for ([_]f32{ -8, 8 }) |pz| b.mass(vec(x - 0.4, 0, pz - 0.4), vec(x + 0.4, deck - 0.35, pz + 0.4), .f_grey);

    for ([_]f32{ -1, 1 }) |sd| {
        const zc = sd * 11.5;
        const za = zc - 1.4;
        const zb = zc + 1.4;
        const run: f32 = 12;
        const xa = x + hw;
        const xb = xa + run;
        const half = run / 2;
        const bays: usize = 6;

        put(b, .stairs, xa + half, zc, 0);
        b.solid(.{ .ramp = .{ .min = vec(xa + half, 0, za), .max = vec(xb, deck / 2, zb), .rise = .neg_x } });

        for (0..bays) |i| {
            const near_x = xa + half - @as(f32, @floatFromInt(i)) * half / bays;
            const far_x = near_x - half / bays;
            const low = deck * (xb - near_x) / run;
            const high = deck * (xb - far_x) / run;

            b.solid(.{ .ramp = .{ .min = vec(far_x, low, za), .max = vec(near_x, high, zb), .rise = .neg_x } });
            b.solid(.{ .box = .{ .min = vec(far_x, low - 0.3, za), .max = vec(near_x, low, zb) } });
        }

        for (0..bays * 2) |i| {
            const near_x = xb - @as(f32, @floatFromInt(i)) * half / bays;
            const far_x = near_x - half / bays;
            const low = deck * (xb - near_x) / run;

            for ([_]f32{ za, zb - 0.12 }) |ez| b.solidAs(.{ .box = .{ .min = vec(far_x, low, ez), .max = vec(near_x, low + 1.35, ez + 0.12) } }, .open);
        }

        b.solid(.{ .box = .{ .min = vec(xa + 4.65, 0, za), .max = vec(xa + half, deck / 2 - 0.3, zb) } });
    }
}

fn avenue(b: *Builder) void {
    for (bridge_at) |bx| footbridge(b, bx);

    for ([_][2]f32{ .{ -57, 2.6 }, .{ -46, -2.7 }, .{ -20, 2.6 }, .{ 15.5, -2.7 }, .{ 60, 2.6 } }) |q| island(b, q[0], q[1]);

    put(b, .bench, -62, 10.4, pi);
    put(b, .bin, -60.85, 10.6, 0);
    grow(b, .cherry, -31.5, -11.2, 0.3, 1.1);
    grow(b, .cherry, -27.8, -10.9, 2.2, 0.8);
    grow(b, .cherry, -9.6, -11.1, 4.0, 0.95);
    grow(b, .cherry, 31.4, 11.0, 1.4, 1.05);
    grow(b, .cherry, 10.2, 11.2, 5.1, 0.75);
    grow(b, .cherry, 13.4, 10.8, 3.3, 0.95);

    if (api.terrain.menu_extras) {
        grow(b, .cherry, 4.0, -16.1, 1.3, 0.8);
        grow(b, .cherry, 4.8, -22.4, 2.6, 0.6);
    }

    put(b, .kanji, -60, 10.6, 0);
    put(b, .ramen, 50, 11.5, pi);
    put(b, .ramen, -48, -11.5, 0);
    put(b, .postbox, 9, 12, 0);
    put(b, .postbox, -9, -12, 0);
}

const towers = [_][3]f32{ .{ -0.6, 1, 0 }, .{ 0.5, 1, 0 }, .{ -1, -0.3, hp }, .{ -1, 0.7, hp }, .{ 1, -0.6, -hp }, .{ 1, 0.4, -hp }, .{ 0.2, -1, pi }, .{ -0.7, -1, pi } };

const flats_at = 3;

fn wooded(x: f32, z: f32) bool {
    for (towers) |p| {
        if (@abs(x - p[0] * (t.play + 10)) < 10 and @abs(z - p[1] * (t.play + 10)) < 10) return false;
    }

    return true;
}

fn towerFoot(x: f32, z: f32, yaw: f32) f32 {
    const c = @cos(yaw);
    const s = @sin(yaw);
    var y = t.height(x, z);

    for ([_][2]f32{ .{ -7, -2.7 }, .{ 0, -2.7 }, .{ 7, -2.7 }, .{ -7, 2.7 }, .{ 0, 2.7 }, .{ 7, 2.7 } }) |q| y = @min(y, t.height(x + q[0] * c + q[1] * s, z - q[0] * s + q[1] * c));

    return y - 0.15;
}

fn perimeter(b: *Builder) void {
    const near_ring = t.play + 1;

    for (0..4) |side| {
        var a: f32 = -near_ring - 6 + b.rng.range(0, 8);

        while (a < near_ring + 6) : (a += b.rng.range(12, 23)) {
            const off = near_ring + b.rng.range(3.5, 10);
            const sign: f32 = if (side % 2 == 0) 1 else -1;
            const x = if (side < 2) a else sign * off;
            const z = if (side < 2) sign * off else a;

            if (!wooded(x, z)) continue;

            const r = b.rng.next();
            const wanted: K = if (r < 0.55) .cherry else if (r < 0.75) .maple else .tree;
            const n: usize = 2 + @as(usize, @intFromFloat(b.rng.range(0, 3.6)));

            clump(b, wanted, x, z, n, 4.4, 0.7, b.rng.range(1.15, 1.65));

            const inner = near_ring + b.rng.range(0.5, 3);
            const bx = if (side < 2) a + 5 else sign * inner;
            const bz = if (side < 2) sign * inner else a + 5;

            if (chance(b, 0.7)) clump(b, .bush, bx, bz, 2 + @as(usize, @intFromFloat(b.rng.range(0, 2.5))), 1.5, 1.0, 2.0);
        }
    }

    const far = t.play + 10;

    for (towers, 0..) |p, i| {
        if (i == flats_at) continue;

        const x = p[0] * far;
        const z = p[1] * far;

        placeY(b, .tower, x, towerFoot(x, z, p[2]), z, p[2], 1.2);
    }
}

var shade_list: [512]wd.Placement = undefined;
var shade_n: usize = 0;

fn overhang(x: f32, y: f32, z: f32, away: f32) void {
    if (shade_n == shade_list.len) return;

    const seed = hash(x * 1.9 + 7, z * 1.3 - 5);

    shade_list[shade_n] = .{
        .kind = kit.of(.boughs),
        .pos = vec(x + sun_flat[0] * away, y + away / sun_reach, z + sun_flat[1] * away),
        .yaw = seed * 6.28,
        .scale = 0.85 + 0.45 * hash(seed * 91, 3),
    };
    shade_n += 1;
}

pub fn casters() []const wd.Placement {
    if (!noon or t.current != .japan) return &.{};

    shade_n = 0;

    var a: f32 = -edge + 4;

    while (a < edge - 4) : (a += 7.2) {
        const r = hash(a * 0.37 + 2, 11);

        for ([_]Line{ xs[1], xs[2], xs[3] }) |l| {
            const chance_at = hash(a + 3, l.at);

            if (chance_at < 0.5) overhang(l.at - l.hw, 4 + 3 * r, a + 4 * r, 5 + 3 * chance_at);
            if (chance_at > 0.5) overhang(l.at + (r - 0.5) * l.hw, 0, a + 3, 15 + 4 * r);
        }

        for ([_]Line{ zs[1], zs[3] }) |l| {
            if (hash(a - 8, l.at) < 0.45) overhang(a + 3 * r, 4 + 2 * r, l.at - l.hw, 5);
        }

        const along = hash(a + 21, 5);

        if (along < 0.5) overhang(a, 4 + 3 * r, -zs[2].hw, 6 + 3 * r);
        if (along > 0.45) overhang(a + 4, 0, (hash(a, 31) - 0.5) * 21, 15 + 5 * r);
    }

    return shade_list[0..shade_n];
}

const row_seeds = [_]u64{ 1670008377635102, 1867195292745940145, 16704648981387224159, 13303748417017364142, 14974360110103937712, 9617697299377629974, 1125020103235071087, 5844539011571435871, 564349637353296543, 10585336316639266456, 17427755974453435622, 9826780961174629340, 8272593028893898440 };

test "jetpacks can land on the perimeter towers" {
    const movement = @import("../movement.zig");
    var arena = std.heap.ArenaAllocator.init(std.testing.allocator);
    defer arena.deinit();

    const old_map = t.current;
    defer {
        t.current = old_map;
        t.configure();
    }
    t.current = .japan;
    t.configure();

    var b: Builder = .{ .gpa = arena.allocator() };
    perimeter(&b);
    wd.walls(&b);

    for (towers, 0..) |tower, i| {
        if (i == flats_at) continue;

        const x = tower[0] * (t.play + 10);
        const z = tower[1] * (t.play + 10);
        const ground_y = t.height(x, z);
        var player = movement.Player.spawn(vec(x, ground_y + 30, z));
        player.jetpack = true;

        for (0..180) |_| movement.step(&player, .{ .jet_descend = true }, b.solids.items);

        try std.testing.expect(player.grounded and !player.jetpack);
        try std.testing.expectApproxEqAbs(towerFoot(x, z, tower[2]) + 18.25 * 1.2, player.pos.y, 0.01);
    }
}

fn unblock(b: *Builder, piece: std.meta.Child(@TypeOf(b.solids.items))) void {
    for (b.solids.items, 0..) |other, i| {
        if (!std.meta.eql(other, piece)) continue;

        _ = b.solids.orderedRemove(i);

        return;
    }
}

fn take(b: *Builder, e: K, x: f32, z: f32) void {
    const kind = kit.of(e);
    var best: ?usize = null;
    var reach: f32 = 0.6;

    for (b.placed.items, 0..) |p, i| {
        const d = @max(@abs(p.pos.x - x), @abs(p.pos.z - z));

        if (p.kind != kind or d >= reach) continue;

        reach = d;
        best = i;
    }

    liftAt(b, e, best orelse return);
}

fn liftAt(b: *Builder, e: K, index: usize) void {
    const p = b.placed.orderedRemove(index);
    var copy: Builder = .{ .gpa = b.gpa };

    placeY(&copy, e, p.pos.x, p.pos.y, p.pos.z, p.yaw, p.scale);
    for (copy.solids.items) |piece| unblock(b, piece);

    copy.solids.deinit(b.gpa);
    copy.placed.deinit(b.gpa);

    for (canopies[0..canopy_n]) |*c| {
        if (@abs(c.x - p.pos.x) + @abs(c.z - p.pos.z) < 0.05) c.s = 0;
    }
}

fn clear(b: *Builder, r: Rect, low: f32, high: f32) void {
    var i = b.masses.items.len;

    while (i > 0) {
        i -= 1;

        const m = b.masses.items[i];

        if (m.min.x < r.x0 or m.max.x > r.x1 or m.min.z < r.z0 or m.max.z > r.z1 or m.min.y < low or m.max.y > high) continue;

        unblock(b, .{ .shape = .{ .box = .{ .min = m.min, .max = m.max } }, .skin = .flush });
        _ = b.masses.orderedRemove(i);
    }
}

fn plant(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    remember(e, x, z, s);
    b.put(kit.of(e), x, z, yaw, s);
}

const Item = struct { K, f32, f32 };
const Set = struct { K, f32, f32, f32, f32, f32 };

const mirror_in: f32 = 0.5;

const lifted = [_]Item{
    .{ .lamp, 6.5, -39 },
    .{ .lamp, 42, -39 },
    // Scatter clamped these pairs onto the same plot boundary. Remove the
    // intersecting copy and its solid without disturbing the seeded layout.
    .{ .crate, -62.013, -31.156 },
    .{ .crate, -54.362, 33.7 },
    .{ .drum, -26.823, 21.904 },
    .{ .meter, -66.25, -12.94 },
    .{ .ac, -60, -12.79 },
    .{ .drum, -63.49, -15.2 },
    .{ .kanji, -66.4, -12.85 },
    .{ .tree, -80.16, -47.45 },
    .{ .tree, -80.45, -51.04 },
    .{ .tree, -76.79, -44.24 },
    .{ .cherry, -80.19, -60.33 },
    .{ .cherry, -78.78, -57.8 },
    .{ .bush, -77.82, -55.33 },
    .{ .bush, -78.46, -54.07 },
    .{ .bush, -77.97, -56.54 },
    .{ .bush, -77.06, -54.03 },
    .{ .toolshed, -61.66, 55.5 },
    .{ .firewood, -64.5, 56.1 },
    .{ .crate, -61.06, 50.3 },
    .{ .drum, -64.24, 50.3 },
    .{ .rock, -60.96, 52.28 },
    .{ .compost, -64.9, 64.9 },
    .{ .barrow, -63.6, 64.8 },
    .{ .potted, -63.57, 62.6 },
    .{ .potted, -61.78, 65.06 },
    .{ .bed, -63.13, 64.11 },
    .{ .bed, -61.78, 64.36 },
    .{ .bed, -62.93, 65.56 },
    .{ .bed, -61.43, 65.71 },
    .{ .bed, -64.38, 65.01 },
    .{ .potted, 10.2, -58.75 },
    .{ .crate, 10.6, -60.25 },
    .{ .crate, 10.6, -60.25 },
    .{ .wheelie, 9.6, -57.2 },
    .{ .meter, 7.03, -55.75 },
    .{ .toolshed, 27, -59.8 },
    .{ .firewood, 24.63, -59.2 },
    .{ .crate, 29.9, -55.25 },
    .{ .crate, 29.9, -55.25 },
    .{ .ac, 32, -54.6 },
    .{ .blockwall, 42.8, -59.91 },
    .{ .crate, 46.95, -50.55 },
    .{ .crate, 46.95, -50.55 },
    .{ .crate, -34.25, 34.8 },
    .{ .crate, -34.25, 34.8 },
    .{ .crate, 47.55, -50.35 },
    .{ .drum, 46.35, -49.35 },
    .{ .drum, 47.15, -48.75 },
    .{ .mirror, -34, 44 },
    .{ .lamp, -34, 33 },
    .{ .shop2, -44.5, 31.5 },
    .{ .vending, -41.6, 31.5 },
    .{ .blockwall, -42.7, 34.5 },
    .{ .board, -41.9, 24.2 },
    .{ .shutter, -33.8, 29.5 },
    .{ .stonefence, -13.78, -13.3 },
    .{ .stonefence, -9.46, -13.3 },
    .{ .cherry, -10.45, -15.85 },
    .{ .cherry, -12.45, -14.29 },
    .{ .cherry, -9.6, -11.1 },
    .{ .maple, -10.25, -35.85 },
    .{ .tree, -10.99, -34.39 },
    .{ .tree, -9.78, -38.78 },
    .{ .bench, -25.85, -36.85 },
    .{ .bin, -11.95, -37.1 },
    .{ .drum, -31.538, -45.498 },
    .{ .drum, 9.573, -30.517 },
    .{ .manhole, -19, 3.2 },
    .{ .manhole, 62, 3.2 },
};

const added = [_]Set{
    .{ .garage, -62.85, 0, -13.1, 0, 0.96 },
    .{ .rooftank, -62.4, 3.39, -15.2, 0, 1.25 },
    .{ .meter, -66.95, 0, -11.75, 0, 1 },
    .{ .kanji, -67.25, 3.25, -12.2, 0, 1 },
    .{ .grate, -63.2, 0.012, -10.3, 0, 1 },
    .{ .stonefence, -70.7, 0, 57, -hp, 1 },
    .{ .stonefence, -70.7, 0, 69, -hp, 1 },
    .{ .washing, -75.4, 5.75, 62.6, hp, 1.2 },
    .{ .washing, -75.4, 5.75, 58.4, hp, 1.2 },
    .{ .terrace, -74.8, 0.12, 60.6, hp, 1 },
    .{ .ac, -74.95, 0.12, 63.6, hp, 1 },
    .{ .potted, -74.9, 0.12, 58.6, 0.4, 0.8 },
    .{ .potted, -74.9, 0.12, 55.4, 1.4, 0.7 },
    .{ .planter, 6.2, 0, -55.9, hp, 0.8 },
    .{ .potted, 6.15, 0, -54.36, 0.3, 1 },
    .{ .meter, 6.61, 1.28, -55.99, -hp, 0.58 },
    .{ .walllamp, 6.66, 2.32, -55.96, -hp, 0.74 },
    .{ .potted, 6.2, 0, -49.95, 1.2, 0.8 },
    .{ .bench, 14.6, 0, -57.9, 0, 1 },
    .{ .planks, 7.6, 0, -57.3, 0.1, 0.8 },
    .{ .planks, 6.2, 0, -48.55, hp, 0.75 },
    .{ .manhole, 2.6, 0.012, -54.1, 0, 1.2 },
    .{ .grate, 4.2, 0.012, -54.4, hp, 1 },
    .{ .walllamp, 29.76, 2.45, -60.9, -hp, 1 },
    .{ .planks, 29.3, 0, -55.45, 1.45, 1.15 },
    .{ .planks, 29.25, 0.5, -55.5, 1.7, 1.15 },
    .{ .ac, 30.4, 2.7, -54.72, pi, 1 },
    .{ .goods, 47.4, 0, -50.7, 0.1, 1 },
    .{ .goods, 48.9, 0, -50.2, 0.4, 1 },
    .{ .goods, 46.1, 0, -48.6, 0, 1 },
    .{ .rollup, -32.95, 0, 46.5, -hp, 0.96 },
    .{ .grate, -34.75, 0.012, 48.4, hp, 1 },
    .{ .grate, -34.75, 0.012, 32.2, hp, 1 },
    .{ .shop2, -44.5, 0, 31.5, -hp, 1 },
    .{ .blockwall, -41.95, 0, 36.6, hp, 1 },
    .{ .gate, -41.95, 0, 33.75, hp, 1 },
    .{ .blockwall, -41.95, 0, 30.5, hp, 1 },
    .{ .bloom, -42.35, 1.1, 31.7, 0.4, 0.95 },
    .{ .bloom, -42.4, 1.15, 30.6, 2.1, 1.25 },
    .{ .bloom, -42.35, 1.05, 29.4, 4.2, 0.95 },
    .{ .potted, -41.9, 0, 24.9, 0.2, 0.9 },
    .{ .potted, -41.95, 0, 24, 1.4, 1.1 },
    .{ .potted, -41.9, 0, 23, 2.6, 0.8 },
    .{ .blackrail, -33.95, 0.36, 32.4, hp, 1 },
    .{ .blackrail, -33.95, 0.36, 29.4, hp, 1 },
    .{ .potted, -34.5, 0, 26.6, 0.8, 1.5 },
    .{ .planter, -34.45, 0, 28.5, hp, 1 },
    .{ .ac, -34.5, 0, 31.1, -hp, 1 },
    .{ .railing, -14.44, 0, -13.3, 0, 1 },
    .{ .railing, -11.44, 0, -13.3, 0, 1 },
    .{ .railing, -8.8, 0, -13.3, 0, 1 },
    .{ .grate, -7.2, 0.012, -9.9, 0.6, 1 },
    .{ .manhole, 3.2, 0.012, -7.4, 0, 1.2 },
    .{ .bench, -22.4, 0, -36.4, 0, 1 },
    .{ .bin, -28.3, 0, -37.2, 0, 1 },
    .{ .siding, -44.5, 0, 25.035, 0, 1 },
    .{ .shelter, 16.6, 0, -60.4, 0, 1 },
    .{ .rock, -21.6, -0.95, -30.6, 0.8, 0.8 },
    .{ .rock, -20.9, -0.85, -29.4, 2.1, 0.55 },
    .{ .rock, -23.6, -0.9, -29.8, 4.2, 0.65 },
    .{ .rock, -22.4, -0.95, -31.8, 5.3, 0.7 },
    .{ .bush, -63.4, 0, -73.2, 0.1, 1.5 },
    .{ .bush, -61.8, 0, -73.3, 3, 1.4 },
    .{ .bush, -60.2, 0, -73.2, 0.3, 1.6 },
    .{ .bush, -58.6, 0, -73.3, 2.9, 1.4 },
    .{ .meter, -64.8, 0, -73, 0, 1.3 },
    .{ .blade, 6.3, 3.3, -60.95, hp, 1 },
    .{ .fascia, -42.5, 2.75, 52.5, hp, 1 },
    .{ .mast, -43.6, 0, 58, hp, 1 },
    .{ .pipe, 29.62, 0.02, -58.84, 0, 1.2 },
    .{ .pipe, 46.085, 0, -57.95, -hp, 0.9 },
    .{ .boughs, 0, -6, 0, 0, 1 },
    .{ .bloom, 6.2, 0.3, -55.9, 0.6, 0.5 },
    .{ .mast, 44.65, 0, -56.2, 0, 1 },
    .{ .bikerack, 46.15, 0, -52.75, hp, 1 },
};

const planted = [_][5]f32{
    .{ 0, -80.1, -12.6, 2.3, 1.04 },
    .{ 0, -73, -53.6, 0.6, 0.8 },
    .{ 0, -75.7, -56.7, 2.2, 1.25 },
    .{ 0, -79.6, -57.3, 4.1, 1.1 },
    .{ 1, -80.6, -65.5, 1.3, 1 },
    .{ 1, -62.6, 60.2, 2.4, 1.3 },
    .{ 2, 13.2, -59.3, 0.7, 0.85 },
    .{ 1, -13, -15.4, 0.6, 1.12 },
    .{ 1, -7.78, -10.52, 1.32, 0.79 },
    .{ 0, -27.4, -37.6, 3.1, 0.95 },
    .{ 1, -18.2, -37.4, 1.1, 0.75 },
    .{ 1, -15.2, -35.6, 2.7, 1.2 },
    .{ 1, -11.6, -36.4, 0.4, 1.1 },
    .{ 1, -9, -34, 5.2, 0.9 },
};

// Clear only the repeated ground-level sets and pavement obstacles.
// Do this after the seeded plots have finished using one another as occupancy.
fn clearPaths(b: *Builder) void {
    const sites = @import("sites.zig");
    var i = b.placed.items.len;

    while (i > 0) {
        i -= 1;

        const p = b.placed.items[i];
        const x = p.pos.x;
        const z = p.pos.z;
        const y = p.pos.y;
        const e: K = switch (p.kind) {
            kit.of(.potted) => .potted,
            kit.of(.crate) => .crate,
            kit.of(.wheelie) => .wheelie,
            kit.of(.ac) => .ac,
            kit.of(.goods) => .goods,
            kit.of(.drum) => .drum,
            kit.of(.bikerack) => .bikerack,
            kit.of(.board) => .board,
            else => continue,
        };

        const clear_site = switch (e) {
            .potted => @abs(y) <= 0.0051 and sites.has(x, z, &.{
                .{ -56.75, -47.7 }, .{ -56.75, -36.3 }, .{ -56.75, -16.2 }, .{ -56.75, 16.2 },
                .{ -56.75, 47.7 },  .{ -52.7, 21.64 },  .{ -33.95, -60 },   .{ -33.95, 24 },
                .{ -30.3, -62.75 }, .{ -30.3, 21.25 },  .{ -17.25, 36.3 },  .{ -10.2, -56.75 },
                .{ 10.2, 60.75 },   .{ 17.25, -36.3 },  .{ 23.25, -47.7 },  .{ 45.7, -23.25 },
                .{ 45.7, 29.25 },   .{ 45.7, 60.75 },   .{ 56.75, 36.3 },
            }),
            .crate => ((@abs(y) <= 0.0051 or @abs(y - 0.36) <= 0.0051) and sites.has(x, z, &.{
                .{ -58.25, -48.1 }, .{ -58.25, -16.6 }, .{ -58.25, 35.9 }, .{ -55.25, -35.9 },
                .{ -55.25, 16.6 },  .{ -55.25, 48.1 },  .{ -46.1, 60.25 }, .{ -29.9, -64.25 },
                .{ -29.9, 19.75 },  .{ -29.9, 59.25 },  .{ -21.75, 48.1 }, .{ -18.75, 35.9 },
                .{ -10.6, -55.25 }, .{ 10.6, -24.75 },  .{ 10.6, 59.25 },  .{ 12.9, -22.31 },
                .{ 18.75, -35.9 },  .{ 21.75, -48.1 },  .{ 29.9, -19.75 }, .{ 29.9, 56.25 },
                .{ 46.1, -24.75 },  .{ 46.1, 27.75 },   .{ 46.1, 59.25 },  .{ 55.25, -16.6 },
                .{ 55.25, 35.9 },
            })) or
                (@abs(y) <= 0.0051 and sites.has(x, z, &.{.{ -54.05, 33.7 }})),
            .wheelie => @abs(y) <= 0.0051 and sites.has(x, z, &.{
                .{ -58.3, -36.9 }, .{ -58.3, 15.6 }, .{ -58.3, 47.1 }, .{ -55.18, 18.9 },
                .{ -30.9, -61.2 }, .{ -24.8, 47.1 }, .{ -15.7, 36.9 }, .{ 9.6, -21.7 },
                .{ 9.6, 62.3 },    .{ 24.8, -47.1 }, .{ 45.1, 62.3 },  .{ 58.3, -15.6 },
                .{ 58.3, 36.9 },
            }),
            .ac => (@abs(y) <= 0.0051 and sites.has(x, z, &.{
                .{ -65.4, -66.05 }, .{ -65.4, 66.05 }, .{ -42.3, 49.3 },  .{ -42.3, 61.8 },
                .{ -34.5, 31.1 },   .{ -27.9, 17.95 }, .{ -20.3, 39.7 },  .{ -18.4, 49.45 },
                .{ -18.4, 66.05 },  .{ 6.8, 66.2 },    .{ 12.6, -49.45 }, .{ 28.7, -44.3 },
                .{ 42.3, 53.7 },    .{ 49.7, -12.8 },  .{ 53.7, -12.8 },  .{ 57.6, 17.95 },
                .{ 59.8, 12.8 },    .{ 66.2, -12.8 },
            })) or
                (@abs(y - 0.12) <= 0.0051 and sites.has(x, z, &.{.{ -74.95, 63.6 }})),
            .goods => @abs(y) <= 0.0051 and sites.has(x, z, &.{ .{ 47.4, -50.7 }, .{ 48.9, -50.2 }, .{ 46.1, -48.6 } }),
            .drum => @abs(y) <= 0.0051 and sites.has(x, z, &.{
                .{ -27.7, 22.55 }, .{ -26.56, 22.05 }, .{ 29.95, 21.35 },  .{ 30.65, 20.85 },
                .{ 49.45, 31.06 }, .{ 49.71, 31.86 },  .{ 50.25, -48.55 }, .{ 65.85, -49.75 },
            }),
            .bikerack => @abs(y) <= 0.0051 and sites.has(x, z, &.{.{ 46.15, -52.75 }}),
            .board => @abs(y) <= 0.0051 and sites.has(x, z, &.{
                .{ -26.7, -43.9 },  .{ -13, -43.6 }, .{ 51.35, -59.75 }, .{ 52.5, -12.1 },
                .{ 62.35, -55.55 },
            }),
            else => unreachable,
        };

        if (clear_site) liftAt(b, e, i);
    }
}

fn retouch(b: *Builder) void {
    for (lifted) |q| take(b, q[0], q[1], q[2]);

    clear(b, .{ .x0 = -67.5, .z0 = -17, .x1 = -58.5, .z1 = -12 }, 3.2, 20);
    clear(b, .{ .x0 = -70.6, .z0 = 49, .x1 = -47, .z1 = 68 }, -1, 0.1);
    clear(b, .{ .x0 = 22, .z0 = -58, .x1 = 29.5, .z1 = -54 }, -1, 0.1);

    for (added) |q| placeY(b, q[0], q[1], q[2], q[3], q[4], q[5]);

    put(b, .lamp, 6.5, -34.5, -hp);
    put(b, .lamp, 42, -34.5, -hp);

    const post = b.solids.items.len;
    put(b, .lamp, -35.84, 33.28, -hp);

    if (b.solids.items.len > post) {
        b.solids.items[post].shape.cylinder.base.x += 0.805;
        b.solids.items[post].shape.cylinder.base.z -= 0.14;
    }

    const kinds = [_]K{ .tree, .cherry, .maple };

    for (planted) |q| plant(b, kinds[@intFromFloat(q[0])], q[1], q[2], q[3], q[4]);

    for ([_][4]f32{ .{ -41, 76.6, 1.5, 1.6 }, .{ -39.1, 77.3, 0.2, 1.8 }, .{ -37.7, 77.9, 2.4, 1.1 }, .{ -35.3, 77, 0.6, 1.3 }, .{ -34.1, 76.3, 1.0, 1.45 } }) |p| grow(b, .bush, p[0], p[1], p[2], p[3]);

    const flats_x: f32 = -78.25;
    const flats_z: f32 = 57.5;

    placeY(b, .apartment, flats_x, towerFoot(flats_x, flats_z, -hp), flats_z, -hp, 1.35);
    placeY(b, .apartment, flats_x, towerFoot(flats_x, flats_z, -hp) + 8.45 * 1.35, flats_z, -hp, 1.35);

    b.mass(vec(-75.6, -0.3, 49.6), vec(-74.4, 0.12, 65.4), .concrete);
    b.mass(vec(-34.1, -0.2, 27.9), vec(-33.5, 0.36, 34.1), .concrete);
    b.mass(vec(7.6, 0, -58.9), vec(7.9, 0.42, -58.6), .concrete);
    b.mass(vec(9, 0, -58.9), vec(9.3, 0.42, -58.6), .concrete);
    b.mass(vec(7.4, 0.42, -59), vec(9.5, 0.54, -58.5), .concrete);
    b.deco(vec(-67.32, 0, -12.24), vec(-67.18, 3.3, -12.1), .f_metal);

    paint(b, 41.8, -59.4, 45.5, -56.9, .f_floor);
    stripes(b, xs[2], -51.5);
    b.deco(vec(6.68, 0, -56.25), vec(7.08, 2.64, -54.51), .f_mint);
    b.deco(vec(6.62, 0.02, -55.82), vec(6.68, 2.21, -54.61), .char);
    b.deco(vec(6.61, 0.06, -55.73), vec(6.63, 2.12, -54.7), .frame);
    b.deco(vec(6.6, 0.61, -55.61), vec(6.61, 2, -54.82), .f_screen);
    b.deco(vec(6.6, 0.15, -55.61), vec(6.61, 0.5, -54.82), .beam);
    b.deco(vec(6.54, 0.91, -54.8), vec(6.61, 1.13, -54.76), .f_metal);
    b.deco(vec(6.46, 2.55, -56.31), vec(6.72, 2.63, -54.51), .char);
    b.deco(vec(6.36, 0.02, -52.535), vec(6.5, 2.23, -52.465), .f_metal);
    paint(b, 28.4, -67, 29.7, -58.9, .f_floor);
    paint(b, 28.3, -57.3, 29.2, -56.4, .f_floor);
    paint(b, 30.2, -56.9, 30.9, -56.2, .f_floor);
    paint(b, 24, -57.2, 26.2, -55.4, .f_floor);
    paint(b, 4.9, -57.2, 5.4, -55, .cloth_yellow);
}

fn build(b: *Builder) void {
    pending_n = 0;
    canopy_n = 0;
    plot_n = @splat(0);
    drop_n = 0;
    streets(b);
    avenue(b);

    var i: usize = 0;
    var row: usize = 0;

    while (i + 1 < xs.len) : (i += 1) {
        var j: usize = 0;

        while (j + 1 < zs.len) : (j += 1) {
            const x0 = xs[i].at + xs[i].hw;
            const x1 = xs[i + 1].at - xs[i + 1].hw;
            const z0 = zs[j].at + zs[j].hw;
            const z1 = zs[j + 1].at - zs[j + 1].hw;

            switch (blockUse(i, j)) {
                .row => {
                    b.rng.state = row_seeds[row];
                    rowBlock(b, x0, z0, x1, z1, xs[i].kind, xs[i + 1].kind, zs[j].kind, zs[j + 1].kind, themes[row % themes.len]);
                    row += 1;
                },
                .park => park(b, x0, z0, x1, z1),
                .parking => nursery(b, x0, z0, x1, z1),
                .lot => nightMarket(b, x0, z0, x1, z1),
            }
        }
    }

    perimeter(b);
    flush(b);
    strings(b);
    retouch(b);
    clearPaths(b);
}

test "footbridge stairs carry a player to the deck and leave room below" {
    const movement = @import("../movement.zig");
    var arena = std.heap.ArenaAllocator.init(std.testing.allocator);
    defer arena.deinit();

    const old_map = t.current;
    defer {
        t.current = old_map;
        t.configure();
    }
    t.current = .japan;
    t.configure();

    var b: Builder = .{ .gpa = arena.allocator() };
    footbridge(&b, 0);

    for ([_]f32{ -11.5, 11.5 }) |z| {
        var climber = movement.Player.spawn(vec(15, 0, z));

        for (0..400) |_| {
            if (climber.pos.x > 0) movement.step(&climber, .{ .forward = 1, .yaw = -hp }, b.solids.items);
        }

        try std.testing.expectApproxEqAbs(@as(f32, 5.4), climber.pos.y, 0.05);
        try std.testing.expect(climber.pos.x < 0.2);
        try std.testing.expect(!movement.solidAt(b.solids.items, vec(3.5, 0, z)));
        try std.testing.expect(movement.solidAt(b.solids.items, vec(9, 0, z)));
    }
}
