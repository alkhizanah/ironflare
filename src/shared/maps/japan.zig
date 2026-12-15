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
    .note = "Shop streets, blossoms and alleys",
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
    .build = build,
    .spots = pinned,
    .props = &k.table,
    .palette = .{
        .sun_dir = .{ 0.52, 0.62, 0.58 },
        .sun_tint = .{ 1.13, 1.04, 0.94 },
        .grade_tint = .{ 1.02, 1.0, 0.99 },
        .grade_sat = 1.08,
        .fog = 0.0026,
        .fog_color = .{ 0.79, 0.84, 0.89 },
        .amb_sky = .{ 1.02, 1.04, 1.08 },
        .amb_ground = .{ 0.88, 0.83, 0.77 },
        .shade_tint = .{ 1.0, 0.99, 1.03 },
        .zenith = .{ 0.14, 0.36, 0.68 },
        .ao = 0.62,
        .sun_light = .{ 0.87, 0.78, 0.69 },
        .sky_fill = .{ 0.66, 0.70, 0.75 },
        .ground_fill = .{ 0.47, 0.47, 0.48 },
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
    api.autoSpots(gpa);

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

fn ground(x: f32, z: f32) api.Rgb {
    const l = api.light(x, z);
    const e = @max(@abs(x), @abs(z));
    const n = t.fbm(x * 0.07 + 5, z * 0.07 - 3);

    if (e > edge) {
        const dry = t.smooth(0.45, 0.7, t.fbm(x * 0.025 + 13, z * 0.025 - 8));
        const meadow = mix(.{ 92, 114, 76 }, .{ 116, 128, 90 }, n);

        return api.shade(mix(meadow, .{ 138, 134, 98 }, dry * 0.7), l);
    }

    const sx = near(x, &xs);
    const sz = near(z, &zs);

    if (sz) |s| {
        const cross = @abs(z - s.at);
        const curb = s.hw - sidewalk(s);
        if (cross > curb) return paver(x, cross - curb, l);

        return asphalt(x, cross, curb, l, s.kind);
    }

    if (sx) |s| {
        const cross = @abs(x - s.at);
        const curb = s.hw - sidewalk(s);
        if (cross > curb) return paver(z, cross - curb, l);

        return asphalt(z, cross, curb, l, s.kind);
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
        .parking => api.shade(mix(.{ 104, 122, 80 }, .{ 132, 120, 98 }, t.smooth(0.35, 0.6, t.fbm(x * 0.08, z * 0.08))), l),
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
    const worn = mix(.{ 146, 143, 134 }, .{ 128, 126, 119 }, stain * 0.8 + tile * 0.25);
    const moss = t.smooth(0.62, 0.8, t.fbm(x * 0.5 - 3, z * 0.5 + 9)) * t.smooth(2.6, front_depth, d);
    const lip = 1 - t.smooth(0.0, 0.45, d);

    return api.shade(mix(mix(worn, .{ 112, 118, 96 }, moss * 0.55), .{ 158, 156, 150 }, lip * 0.5), l);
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

fn parkGround(x: f32, z: f32, l: f32) api.Rgb {
    const stripe = @mod(@floor(z / 4), 2);
    const n = t.fbm(x * 0.6 + 3, z * 0.6 - 7);
    const lawn = mix(.{ 77, 106, 80 }, .{ 131, 141, 89 }, n * 0.80 + stripe * 0.20);
    const gravel = mix(.{ 185, 167, 139 }, .{ 146, 133, 114 }, n);
    const shore = mix(.{ 131, 133, 103 }, .{ 91, 101, 87 }, t.fbm(x * 0.9 - 4, z * 0.9 + 2));
    const rim = 1.0 + (t.fbm(x * 1.7, z * 1.7) - 0.5) * 0.25;
    const on_path = 1 - t.smooth(rim - 0.1, rim + 0.1, pathDist(x, z));
    const depth = pondDepth(x, z);
    const on_shore = t.smooth(-1.2, -0.8, depth + (n - 0.5) * 0.4);
    const silt = mix(.{ 124, 110, 83 }, .{ 81, 74, 63 }, n);
    const bank = mix(shore, silt, t.smooth(-0.26, 0.58, depth + (n - 0.5) * 0.5));
    const c = mix(mix(lawn, gravel, on_path), bank, on_shore);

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
    const stone = mix(.{ 170, 156, 134 }, .{ 158, 146, 128 }, c * 0.6 + grime * 0.5);
    const curb = mix(.{ 176, 174, 166 }, .{ 160, 158, 151 }, c);
    const walked = t.smooth(0.3, 0.75, inward);

    return api.shade(mix(curb, stone, walked), l);
}

fn asphalt(along: f32, cross: f32, curb: f32, l: f32, kind: Street) api.Rgb {
    const n = t.fbm(along * 0.1 - 2, cross * 0.17 + 8);
    const apron = 1 - t.smooth(0.2, 1.12, curb - cross);
    if (kind == .alley) {
        const base = mix(.{ 151, 142, 125 }, .{ 116, 116, 105 }, n);
        return api.shade(mix(base, .{ 97, 104, 101 }, apron * 0.55), l);
    }

    // Match the avenue's paired five-metre lanes and the single lanes
    // on side streets. Keep the wheel paths distinct under the baked mips.
    const lane_width = std.math.clamp(curb, 2.5, 5);
    const lane = @mod(cross, lane_width);
    const drift = (n - 0.5) * 0.52;
    const track = @abs(@abs(lane - lane_width * 0.5 + drift) - 0.83);
    const wheel = 1 - t.smooth(0.09, 0.64, track);
    const joint = 1 - t.smooth(0.035, 0.18, @min(lane, lane_width - lane));
    const tar = mix(.{ 69, 74, 80 }, .{ 105, 105, 100 }, n);
    const rolled = mix(tar, .{ 53, 58, 65 }, wheel * (0.8 - 0.35 * n));
    return api.shade(mix(rolled, .{ 110, 106, 94 }, apron * 0.89), l * (1 - joint * 0.25));
}

fn yard(x: f32, z: f32, l: f32, n: f32) api.Rgb {
    const g = t.smooth(0.42, 0.66, t.fbm(x * 0.05 - 9, z * 0.05 + 4));
    const dirt = mix(.{ 150, 138, 118 }, .{ 128, 118, 100 }, n);
    const lawn = mix(.{ 98, 118, 78 }, .{ 120, 128, 86 }, t.fbm(x * 0.4 + 1, z * 0.4 - 5));

    return api.shade(mix(dirt, lawn, g * 0.85), l);
}

fn place(b: *Builder, e: K, x: f32, z: f32, yaw: f32, scale: f32) void {
    const y = t.height(x, z);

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

fn grow(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(kit.of(e), x, z, yaw, s);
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
        if (!bare) put(b, .bin, p[0], p[1], yaw);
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
        const ap = local(s, along - w / 2 + 0.8, front + 0.2);

        putY(b, .ac, ap[0], if (b.rng.next() < 0.5) 0 else 3.4, ap[1], yaw);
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

fn shadeUnder(b: *Builder, x: f32, z: f32, rx: f32, rz: f32) void {
    b.deco(vec(x - rx, 0.006, z - rz), vec(x + rx, 0.016, z + rz), .blob);
}

fn stack(b: *Builder, x: f32, z: f32, yaw: f32, n: usize) void {
    put(b, .crate, x, z, yaw);

    if (n > 1) putY(b, .crate, x, 0.36, z, yaw + 0.3);
    if (n > 2) put(b, .crate, x + @cos(yaw) * 0.55, z - @sin(yaw) * 0.55, yaw - 0.2);

    shadeUnder(b, x, z, 0.7, 0.7);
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

        if (r1 < 0.6) {
            const ax = if (r0 < 0.5) r - 1.0 else l + 1.0;
            const ap = local(s, ax, f + 0.35);

            putY(b, .ac, ap[0], 3.4, ap[1], yaw);
        }
    }

    if (e == .barhut) return;

    const near_l = local(s, l + 0.7, 0.75);
    const near_r = local(s, r - 0.8, 0.6);

    if (r2 < 0.4) {
        stack(b, near_l[0], near_l[1], yaw + r1, if (r1 < 0.5) 3 else 2);
    } else if (r2 < 0.6) {
        put(b, .bikerack, near_r[0], near_r[1], yaw + hp);
        shadeUnder(b, near_r[0], near_r[1], 1.0, 1.0);
    } else if (r2 < 0.75) {
        put(b, .board, near_r[0], near_r[1], yaw);
    } else if (home(e)) {
        const vp = local(s, r - 0.9, 0.55);
        const pp = local(s, l + 0.8, 0.5);

        if (r1 < 0.55) {
            put(b, .vending, vp[0], vp[1], yaw);
            shadeUnder(b, vp[0], vp[1], 0.95, 0.95);
        }

        put(b, .potted, pp[0], pp[1], r0 * 6);
        shadeUnder(b, pp[0], pp[1], 0.9, 0.9);
    }

    if (shopfront(e) and r1 < 0.5) {
        const np = local(s, l + 1.4, f + 0.05);

        putY(b, .noren, np[0], 1.55, np[1], yaw);
    }

    if (home(e) and r0 > 0.5) {
        const pp = local(s, r - 0.5, 0.45);

        put(b, .potted, pp[0], pp[1], r2 * 6);
    }

    if ((e == .shop2 or e == .konbini or e == .shop3 or e == .corner) and r0 > 0.45) {
        const kp = local(s, r - 0.6, 0.15);

        putY(b, .kanji, kp[0], 3.2, kp[1], yaw + hp);
    }

    const rh = roofHeight(e);

    if (rh > 0) {
        const ant = wd.rotPoint(c[0], c[1], yaw, -w / 2 + 1.0 + r1 * (w - 2), -0.6 - 2);
        const ax = ant[0];
        const az = ant[1];

        if (r2 > 0.35) {
            b.deco(vec(ax - 0.3, rh, az - 0.3), vec(ax + 0.3, rh + 0.12, az + 0.3), .f_grey_dark);
            b.deco(vec(ax - 0.04, rh, az - 0.04), vec(ax + 0.04, rh + 3.2, az + 0.04), .f_metal);
            b.deco(vec(ax - 0.07, rh + 3.2, az - 0.07), vec(ax + 0.07, rh + 3.5, az + 0.07), .f_grey);
        } else {
            b.deco(vec(ax - 0.7, rh, az - 0.7), vec(ax + 0.7, rh + 0.25, az + 0.7), .f_grey_dark);
            b.deco(vec(ax - 0.55, rh + 0.25, az - 0.55), vec(ax + 0.55, rh + 1.6, az + 0.55), .tank);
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

fn roofHeight(e: K) f32 {
    return switch (e) {
        .parlour => 8.85,
        .apartment => 8.45,
        .tower => 16.85,
        .konbini => 3.39,
        .corner => 8.75,
        .shop3 => 8.75,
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
            b.deco(vec(p[0] - 0.05, h, p[1] - 0.05), vec(p[0] + 0.05, h + 2.6, p[1] + 0.05), .f_metal);
            b.deco(vec(p[0] - 0.22, h + 2.6, p[1] - 0.12), vec(p[0] + 0.22, h + 2.9, p[1] + 0.12), .f_grey);
        }
    }
}

fn wallHeight(e: K) f32 {
    return switch (e) {
        .shop2 => 5.6,
        .wide => 6.0,
        .barhut => 0,
        else => roofHeight(e),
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

fn gapExtra(b: *Builder, s: Side, along: f32) void {
    const c = local(s, along, -1.5);

    if (underBridge(c[0], c[1])) return;

    slab(b, s, along - 2.2, along + 2.2, -4.2, 0.3, 0, 0.012, .blob);

    const wb = local(s, along - 1.55, -2.6);
    const cr = local(s, along + 1.5, -3.6);

    put(b, .wheelie, wb[0], wb[1], s.yaw + hp);
    stack(b, cr[0], cr[1], s.yaw, 2);

    for ([_]f32{ -1, 1 }) |sd| slab(b, s, along + sd * 2.2 - 0.05, along + sd * 2.2 + 0.05, -3.5, -3.4, 0.2, 5.4, .f_pipe);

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

    shadeUnder(b, anchor[0], anchor[1], 2.2, 2.2);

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
    const species: K = switch (theme.tree) {
        .blossom => .cherry,
        .maple => .maple,
        .green => .tree,
    };
    var tries: usize = 0;

    while (tries < 24) : (tries += 1) {
        const px = gx + jitter(b, 2.5);
        const pz = gz + jitter(b, 2.5);

        if (wd.covered(b, px, pz, 1.8)) continue;

        grow(b, species, px, pz, b.rng.range(0, 6), if (theme.tree == .green) 1.15 else 1.4);
        grow(b, species, px + 2.7, pz + 1.9, b.rng.range(0, 6), 0.8);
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

    grow(b, .bush, px + 3.4, pz - 5.0, 0.2, 1.3);
    grow(b, .bush, px - 6.9, pz - 1.6, 1.7, 1.5);

    clump(b, .cherry, cx + 10.2, cz + 5.5, 3, 3.6, 0.75, 1.25);
    clump(b, .cherry, cx + 9.8, cz + 10.4, 2, 2.4, 0.8, 1.0);
    clump(b, .maple, cx + 10.0, cz - 9.6, 3, 2.7, 0.7, 1.15);
    grow(b, .tree, x0 + 3.6, z0 + 3.6, 1, 1.2);
    clump(b, .bush, x0 + 2.4, cz + 1.5, 3, 1.4, 1.0, 1.8);
    clump(b, .bush, cx + 2.2, cz + 11.2, 3, 1.3, 0.9, 1.5);

    put(b, .bench, px - 1.6, pz - 6.4, 0);
    put(b, .bench, px + 8.1, pz + 1.4, -hp);
    put(b, .bench, cx + 3.6, cz + 6.2, -hp * 0.5);
    put(b, .rock, px + 5.15, pz + 3.95, 0.7);
    put(b, .lamp, cx + 4.4, cz - 7, hp);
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

        if (l.kind != .alley) dashes(b, l.at, true);

        kerbs(b, l, true);

        if (l.kind == .secondary) edgeLines(b, l, true);
    }

    for (zs) |l| {
        if (l.kind == .edge) continue;

        poles(b, -edge + 4, l.at + l.hw - 0.4, edge - 4, l.at + l.hw - 0.4, false);
        lamps(b, -edge + 8, l.at - l.hw + 0.5, edge - 8, l.at - l.hw + 0.5, false);

        if (l.kind == .secondary) dashes(b, l.at, false);

        if (l.kind != .alley) kerbs(b, l, false);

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
                put(b, .mirror, lx.at - lx.hw - 0.4, lz.at - lz.hw - 0.4, pi * 0.25);

                continue;
            }

            put(b, .mirror, lx.at + lx.hw + 0.4, lz.at + lz.hw + 0.4, -pi * 0.75);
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

fn island(b: *Builder, x: f32, z: f32) void {
    b.mass(vec(x - 1.6, 0, z - 0.55), vec(x + 1.6, 1.05, z + 0.55), .concrete);
    grow(b, .bush, x - 0.7, z, 0.1, 1.2);
    grow(b, .bush, x + 0.75, z, 1.9, 0.95);

    for (b.placed.items[b.placed.items.len - 2 ..]) |*q| q.pos.y = 1.05;
}

fn dashes(b: *Builder, at: f32, along_z: bool) void {
    var a: f32 = -edge;

    while (a < edge) : (a += 8) {
        if (@abs(a) < 16 and along_z) continue;

        if (along_z) paint(b, at - 0.08, a, at + 0.08, a + 4, .marking) else paint(b, a, at - 0.08, a + 4, at + 0.08, .marking);
    }
}

fn poles(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, along_z: bool) void {
    const len = if (along_z) z1 - z0 else x1 - x0;
    var a: f32 = 0;

    while (a <= len) : (a += 16.38) {
        const x = if (along_z) x0 else x0 + a;
        const z = if (along_z) z0 + a else z0;

        if (underBridge(x, z)) continue;

        if (near(if (along_z) z else x, if (along_z) &zs else &xs)) |s| {
            if (s.kind != .edge and s.kind != .alley) continue;
        }

        put(b, .pole, x, z, if (along_z) 0 else hp);

        if (near(if (along_z) x else z, if (along_z) &xs else &zs)) |l| {
            const far = 2 * l.hw - 0.8;

            for ([_]f32{ 6.15, 6.55 }) |y| {
                if (along_z) b.deco(vec(x, y, z - 0.01), vec(x + far, y + 0.02, z + 0.01), .char) else b.deco(vec(x - 0.01, y, z - far), vec(x + 0.01, y + 0.02, z), .char);
            }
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

            if (along_z) b.deco(vec(c - 0.2, 0.004, a - 0.3), vec(c + 0.2, 0.022, a + 0.3), .char) else b.deco(vec(a - 0.3, 0.004, c - 0.2), vec(a + 0.3, 0.022, c + 0.2), .char);
        }

        if (@mod(n, 3) == 0) {
            const c = l.at + (if (l.kind == .main) @as(f32, 3.2) else @as(f32, 1.2));

            if (along_z) b.deco(vec(c - 0.36, 0.004, a + 2 - 0.36), vec(c + 0.36, 0.02, a + 2 + 0.36), .f_grey_dark) else b.deco(vec(a + 2 - 0.36, 0.004, c - 0.36), vec(a + 2 + 0.36, 0.02, c + 0.36), .f_grey_dark);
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
    // Dark zinc on the parapets separates their stepped profile from the
    // concrete treads. Both steel tones use the same material slice.
    const painted_steel: wd.Tone = .pole;
    const deck: f32 = 5.4;
    const hw: f32 = 1.5;
    const z0: f32 = -13;
    const z1: f32 = 13;

    b.mass(vec(x - hw, deck - 0.35, z0), vec(x + hw, deck, z1), .concrete);
    b.deco(vec(x - hw, deck, z0), vec(x - hw + 0.12, deck + 1.1, z1), painted_steel);
    b.deco(vec(x + hw - 0.12, deck, z0), vec(x + hw, deck + 1.1, z1), painted_steel);
    b.solid(.{ .box = .{ .min = vec(x - hw - 0.05, deck, z0), .max = vec(x - hw + 0.12, deck + 1.1, z1) } });
    b.solid(.{ .box = .{ .min = vec(x + hw - 0.12, deck, z0), .max = vec(x + hw + 0.05, deck + 1.1, z1) } });

    for ([_]f32{ -8, 8 }) |pz| b.mass(vec(x - 0.4, 0, pz - 0.4), vec(x + 0.4, deck - 0.35, pz + 0.4), .f_grey);

    for ([_]f32{ -1, 1 }) |sd| {
        const zc = sd * 11.5;
        const za = zc - 1.4;
        const zb = zc + 1.4;
        const run: f32 = 12;
        const xa = x + hw;
        const xb = xa + run;
        const n: usize = 18;
        var i: usize = 0;

        b.solid(.{ .ramp = .{ .min = vec(xa, 0, za), .max = vec(xb, deck, zb), .rise = .neg_x } });

        while (i < n) : (i += 1) {
            const f = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));
            const sa = xb - run * f;
            const sb = sa - run / @as(f32, @floatFromInt(n));
            const y = deck * (f + 1 / @as(f32, @floatFromInt(n)));

            const foot = @max(y - 0.75, 0);

            b.deco(vec(sb, foot, za + 0.12), vec(sa, y, zb - 0.12), .concrete);
            b.deco(vec(sb - 0.02, foot, za), vec(sa, y + 1.05, za + 0.12), painted_steel);
            b.deco(vec(sb - 0.02, foot, zb - 0.12), vec(sa, y + 1.05, zb), painted_steel);
        }

        b.mass(vec(xb - 0.5, 0, za), vec(xb, 0.2, zb), .concrete);
        b.mass(vec(xa + 4, 0, zc - 0.3), vec(xa + 4.6, deck * 0.6, zc + 0.3), .f_grey);
    }
}

fn avenue(b: *Builder) void {
    for (bridge_at) |bx| footbridge(b, bx);

    for ([_][2]f32{ .{ -57, 2.6 }, .{ -46, -2.7 }, .{ -20, 2.6 }, .{ 15.5, -2.7 }, .{ 60, 2.6 } }) |q| island(b, q[0], q[1]);

    put(b, .bench, -62, 10.4, pi);
    put(b, .bin, -59.8, 10.6, 0);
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

fn wooded(x: f32, z: f32) bool {
    for (towers) |p| {
        if (@abs(x - p[0] * (t.play + 10)) < 10 and @abs(z - p[1] * (t.play + 10)) < 10) return false;
    }

    return true;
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
            const species: K = if (r < 0.55) .cherry else if (r < 0.75) .maple else .tree;
            const n: usize = 2 + @as(usize, @intFromFloat(b.rng.range(0, 3.6)));

            clump(b, species, x, z, n, 4.4, 0.7, b.rng.range(1.15, 1.65));

            const inner = near_ring + b.rng.range(0.5, 3);
            const bx = if (side < 2) a + 5 else sign * inner;
            const bz = if (side < 2) sign * inner else a + 5;

            if (chance(b, 0.7)) clump(b, .bush, bx, bz, 2 + @as(usize, @intFromFloat(b.rng.range(0, 2.5))), 1.5, 1.0, 2.0);
        }
    }

    const far = t.play + 10;

    for (towers) |p| {
        const x = p[0] * far;
        const z = p[1] * far;

        place(b, .tower, x, z, p[2], 1.2);
    }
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

    for (towers) |tower| {
        const x = tower[0] * (t.play + 10);
        const z = tower[1] * (t.play + 10);
        const ground_y = t.height(x, z);
        var player = movement.Player.spawn(vec(x, ground_y + 30, z));
        player.jetpack = true;

        for (0..180) |_| movement.step(&player, .{ .jet_descend = true }, b.solids.items);

        try std.testing.expect(player.grounded and !player.jetpack);
        try std.testing.expectApproxEqAbs(ground_y + 18.25 * 1.2, player.pos.y, 0.01);
    }
}

fn build(b: *Builder) void {
    pending_n = 0;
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
}
