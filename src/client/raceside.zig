const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const pvs = @import("pvs.zig");
const ridgeline = @import("ridgeline.zig");
const mips = @import("mips.zig");
const assets = @import("assets.zig");
const palette = @import("palette.zig");
const models_mod = @import("models.zig");
const roadside = @import("forest_roadside.zig");
const frontier = shared.maps.desert_roadside;

const Vec3 = shared.math.Vec3;
const Builder = mesh.Builder;
const Route = shared.maps.api.Route;
const terrain = shared.terrain;

const levels = 3;
const bay_samples = 8;
const slope_samples = 24;
const max_drawn = 60_000;
const tarmac: f32 = 7;
const steel_layer: u8 = 15;
const timber_layer: u8 = 11;

const Kind = enum(u8) {
    rock_a,
    rock_b,
    rock_c,
    rock_d,
    stone_a,
    stone_b,
    stone_c,
    stone_d,
    log,
    branch,
    stump,
    fern_a,
    fern_b,
    fern_c,
    fern_d,
    lush,
    olive,
    straw,
    beam,
    post,
    plank,
    pile,
};

const kind_count = @typeInfo(Kind).@"enum".field_names.len;
const slot_count = kind_count * levels;

const Scan = struct { file: []const u8, first: Kind, count: usize, tint: [3]u8 = @splat(255) };

const scans = [_]Scan{
    .{ .file = "forest_rocks", .first = .rock_a, .count = 4 },
    .{ .file = "forest_stones", .first = .stone_a, .count = 4 },
    .{ .file = "forest_log", .first = .log, .count = 1 },
    .{ .file = "forest_branch", .first = .branch, .count = 1 },
    .{ .file = "forest_stump", .first = .stump, .count = 1 },
    .{ .file = "forest_fern", .first = .fern_a, .count = 4 },
};

const Item = struct { axis: [3]Vec3, at: Vec3, far: f32, detail: f32, radius: f32, kind: Kind };
const Bay = struct { first: u32 = 0, count: u32 = 0, middle: Vec3 = .{}, radius: f32 = 0, far: f32 = 0 };
const Pick = struct { item: u32, slot: u8, grow: f32 };
const Span = struct { start: u32 = 0, count: u32 = 0 };
const Step = struct { began: f32 = 0, drawn: u32 = 0, now: u8 = 0, past: u8 = none };
const Ghost = struct { item: u32 = 0, at: u32 = 0, slot: u8 = 0, grow: f32 = 1, share: f32 = 0, rising: bool = false };

const none: u8 = 255;
const melt_time: f32 = 0.5;
const melt_pixels: f32 = 40;
const melt_leap: f32 = 12;

var parts: [slot_count]?rl.Model = @splat(null);
var owned: [scans.len]?rl.Model = @splat(null);
var built: [slot_count]?rl.Model = @splat(null);
var items: []Item = &.{};
var bays: []Bay = &.{};
var picks: []Pick = &.{};
var flat: [][16]f32 = &.{};
var vbos: [3]c_uint = @splat(0);
var vbo_now: usize = 0;
var spans: [slot_count]Span = @splat(.{});
var tiers: []Step = &.{};
var ghosts: [64]Ghost = undefined;
var ghost_n: usize = 0;
var step_frame: u32 = 16;
var step_eye: Vec3 = .{};
var ready = false;

// The chunk mesh omits its rails when the instanced kit is active. Latch
// this choice before chunk workers start and keep it fixed for the whole map.
pub var loaded_detail: u8 = 0;
var use_kit = false;

pub fn prepare() void {
    loaded_detail = @import("settings.zig").map_detail;
    use_kit = false;
    if (assets.mobile or loaded_detail < 2 or (terrain.current != .forest_race and terrain.current != .desert_race)) return;
    for ([_][*:0]const u8{ "DF_GROUNDGEN", "DF_LITFILE", "DF_LIGHTBAKE", "DF_PROBEBAKE", "DF_PLAINROAD", "DF_PHONEMODELS" }) |name| {
        if (std.c.getenv(name) != null) return;
    }
    use_kit = true;
}

pub fn rich() bool {
    return use_kit and terrain.current == .forest_race;
}

fn slotOf(kind: Kind, level: usize) usize {
    return @as(usize, @backingInt(kind)) * levels + level;
}

fn vec(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn hash(x: usize, salt: u32) f32 {
    var h: u32 = @as(u32, @truncate(x)) *% 0x9e3779b1 ^ salt *% 0xc2b2ae3d;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn tone(c: [3]f32, k: f32) palette.Rgb {
    var out: palette.Rgb = undefined;

    for (&out, c) |*channel, v| channel.* = @intFromFloat(std.math.clamp(v * k, 0, 255));

    return out;
}

fn mixed(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, a, b) |*channel, x, y| channel.* = std.math.lerp(x, y, k);

    return out;
}

const Hue = struct { root: [3]f32, tip: [3]f32 };

fn clump(hue: Hue, blades: usize, segments: usize, wide: f32, seed: u32) rl.Model {
    var b: Builder = .{};
    const arid = terrain.current == .desert_race;
    // The low evening sun passes through the thin upper stems. Under
    // direct overhead light retain their ochre midtones and darker feet.
    const straw_light: f32 = if (arid)
        (if (shared.maps.forest_race.dusk) 1 else if (shared.maps.forest_race.noon) 0.63 else 0.80)
    else if (shared.maps.forest_race.noon) 0.78 else 1;
    // A spreading tussock has several root crowns. Keep the first blades
    // and their prevailing lean in all three meshes to avoid a radial fan.
    const crowns = [_]Vec3{ .{ .x = -0.23, .z = 0.08 }, .{ .x = 0.11, .z = 0.19 }, .{ .x = 0.22, .z = -0.17 } };
    const heights = [_]f32{ 0.65, 0.96, 0.78 };

    for (0..blades) |i| {
        const group = i % crowns.len;
        const turn = hash(i, seed) * std.math.tau;
        const away: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const spread = @sqrt(hash(i, seed + 7));
        const facing = turn + 1.9 * hash(i, seed + 1);
        const across = vec(@cos(facing), 0, @sin(facing));
        const tall = (0.48 + 0.63 * hash(i, seed + 2)) * heights[group];
        // Bunchgrass grows from a compact crown. Keep a fine layer of
        // taller stems, with the shorter leaves bending out at the base.
        const stalk = arid and i % 5 == 1;
        const lean = (0.12 + 0.39 * spread) * (0.6 + 0.8 * hash(i, seed + 3));
        const droop = 0.14 + 0.63 * hash(i, seed + 4) * spread;
        const foot = if (arid)
            crowns[group].scale(0.72).add(away.scale(0.096 * spread)).sub(.{ .y = 0.14 })
        else
            crowns[group].add(away.scale(0.14 * spread)).sub(.{ .y = 0.085 });
        const half = wide * (0.7 + 0.6 * hash(i, seed + 5));
        const dry = hash(i, seed + 6);
        const low = tone(hue.root, (if (arid) 0.87 + 0.24 * dry else 0.74 + 0.33 * dry) * straw_light);
        const tip = if (arid) mixed(hue.tip, .{ 241, 213, 157 }, if (stalk) 0.71 else 0.11) else mixed(hue.tip, .{ 104, 90, 58 }, if (dry > 0.83) 0.75 else 0.05);
        var before = [2]Vec3{ foot.sub(across.scale(half)), foot.add(across.scale(half)) };
        var shade_before = low;
        var normal_before = away.scale(0.35).add(.{ .y = 0.94 }).normalize();

        for (1..segments + 1) |s| {
            const k = @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(segments));
            const at = if (arid)
                foot.add(away.scale(tall * (lean * 0.50 * k + droop * k * k) * (if (stalk) @as(f32, 0.47) else 0.92))).add(.{ .x = 0.19 * tall * k * k, .y = tall * k * (if (stalk) @as(f32, 1.08) else 0.88 - 0.47 * droop * k * k) })
            else
                foot.add(away.scale(tall * (lean * k + droop * k * k))).add(.{ .x = 0.30 * tall * k * k, .y = tall * (k - 0.55 * droop * k * k * k) });
            const shade = tone(mixed(hue.root, tip, if (arid) k * (1.7 - 0.7 * k) else k * (1.25 - 0.25 * k)), (0.83 + 0.32 * dry) * straw_light);
            const normal = away.scale(if (arid) 0.17 + 0.26 * k else 0.45 + 0.38 * k).add(.{ .y = 0.79 }).normalize();

            if (s == segments) {
                b.smoothTri(.{ before[0], before[1], at }, .{ normal_before, normal_before, normal }, .{ shade_before, shade_before, shade });
                break;
            }

            const reach = half * (1 - 0.55 * k);
            const now = [2]Vec3{ at.sub(across.scale(reach)), at.add(across.scale(reach)) };

            b.smoothTri(.{ before[0], before[1], now[1] }, .{ normal_before, normal_before, normal }, .{ shade_before, shade_before, shade });
            b.smoothTri(.{ before[0], now[1], now[0] }, .{ normal_before, normal, normal }, .{ shade_before, shade, shade });
            before = now;
            shade_before = shade;
            normal_before = normal;
        }
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

const Rail = struct { y: f32, out: f32 };

const wave = [_]Rail{
    .{ .y = 0.462, .out = -0.006 }, .{ .y = 0.462, .out = 0.012 }, .{ .y = 0.474, .out = 0.030 },  .{ .y = 0.496, .out = 0.058 },
    .{ .y = 0.516, .out = 0.083 },  .{ .y = 0.540, .out = 0.092 }, .{ .y = 0.564, .out = 0.083 },  .{ .y = 0.588, .out = 0.052 },
    .{ .y = 0.608, .out = 0.018 },  .{ .y = 0.626, .out = 0.008 }, .{ .y = 0.644, .out = 0.018 },  .{ .y = 0.664, .out = 0.052 },
    .{ .y = 0.688, .out = 0.083 },  .{ .y = 0.712, .out = 0.092 }, .{ .y = 0.736, .out = 0.083 },  .{ .y = 0.756, .out = 0.058 },
    .{ .y = 0.778, .out = 0.030 },  .{ .y = 0.790, .out = 0.012 }, .{ .y = 0.790, .out = -0.006 },
};

const wave_far = [_]Rail{ .{ .y = 0.462, .out = 0.012 }, .{ .y = 0.540, .out = 0.092 }, .{ .y = 0.626, .out = 0.008 }, .{ .y = 0.712, .out = 0.092 }, .{ .y = 0.790, .out = 0.012 } };

fn swept(b: *Builder, profile: []const Rail, x0: f32, x1: f32, lift: f32, light: f32, back: bool) void {
    for (profile[0 .. profile.len - 1], profile[1..], 0..) |low, high, i| {
        const before = if (i == 0) low else profile[i - 1];
        const after = if (i + 2 < profile.len) profile[i + 2] else high;
        const flip: f32 = if (back) -1 else 1;
        const n = vec(0, before.out - high.out, high.y - before.y).normalize().scale(flip);
        const m = vec(0, low.out - after.out, after.y - low.y).normalize().scale(flip);
        const sheen = [2]f32{ low.out, high.out };
        var c: [2]palette.Rgb = undefined;

        for (&c, sheen, [2]f32{ low.y, high.y }) |*rgb, out, y| {
            const valley = 0.56 + 0.44 * std.math.clamp(out / 0.075, 0, 1);
            const grime = 0.75 + 0.25 * std.math.clamp((y - 0.46) / 0.21, 0, 1);

            rgb.* = tone(.{ 120, 123, 122 }, light * valley * grime * @as(f32, if (back) 0.62 else 1));
        }

        const p = [4]Vec3{ vec(x0, low.y, low.out + lift), vec(x1, low.y, low.out + lift), vec(x1, high.y, high.out + lift), vec(x0, high.y, high.out + lift) };

        b.shadedQuad(p, .{ n, n, m, m }, .{ c[0], c[0], c[1], c[1] }, n.add(m));
    }
}

fn bolt(b: *Builder, at: Vec3, radius: f32, c: [3]f32) void {
    seatedBolt(b, at, radius, c, vec(0, 0, 1));
}

fn seatedBolt(b: *Builder, at: Vec3, radius: f32, c: [3]f32, normal: Vec3) void {
    const sides = 6;
    const crown = at.add(normal.scale(radius * 0.62));
    const vertical = normal.cross(vec(1, 0, 0));

    for (0..sides) |i| {
        const a = std.math.tau * @as(f32, @floatFromInt(i)) / sides;
        const e = a + std.math.tau / @as(f32, sides);
        const u = vec(@cos(a), 0, 0).add(vertical.scale(@sin(a)));
        const v = vec(@cos(e), 0, 0).add(vertical.scale(@sin(e)));
        const p = at.add(u.scale(radius));
        const q = at.add(v.scale(radius));
        const n = u.add(normal.scale(0.5)).normalize();
        const m = v.add(normal.scale(0.5)).normalize();
        const lip = crown.add(u.scale(radius * 0.72));
        const top = crown.add(v.scale(radius * 0.72));

        b.shadedQuad(.{ p, q, top, lip }, .{ n, m, m, n }, .{ tone(c, 0.7), tone(c, 0.7), tone(c, 1), tone(c, 1) }, n.add(m));
        b.flatBlend(.{ lip, top, crown }, .{ tone(c, 1.06), tone(c, 1.06), tone(c, 1.24) }, normal);
    }
}

fn beamModel(level: usize) rl.Model {
    var b: Builder = .{ .style = .{ .layer = steel_layer } };

    if (level == 2) {
        swept(&b, &wave_far, 0, 1, 0, 1, false);

        return rl.LoadModelFromMesh(b.finishIndexed());
    }

    const steps: usize = if (level == 0) 2 else 1;

    for (0..steps) |i| {
        const from = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(steps));
        const to = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(steps));

        swept(&b, &wave, from, to, 0, if (i % 2 == 0) 1 else 0.97, false);
        swept(&b, &wave, from, to, -0.006, 0.8, true);
    }

    if (level == 0) {
        // Punched mounting slots lie in the central trough of each span.
        for ([_]f32{ 0.25, 0.75 }) |x| {
            b.style.color = .{ 34, 35, 32 };
            b.quad(vec(x - 0.008, 0.614, 0.019), vec(x + 0.008, 0.614, 0.019), vec(x + 0.008, 0.638, 0.019), vec(x - 0.008, 0.638, 0.019), .{ .z = 1 });
            if (loaded_detail > 0) {
                b.style.color = .{ 126, 130, 130 };
                b.quad(vec(x - 0.008, 0.608, 0.021), vec(x + 0.008, 0.608, 0.021), vec(x + 0.008, 0.614, 0.019), vec(x - 0.008, 0.614, 0.019), .{ .z = 1 });
            }
        }
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn postModel(level: usize) rl.Model {
    var b: Builder = .{ .style = .{ .layer = steel_layer } };
    const steel = [3]f32{ 104, 108, 109 };
    const world = mesh.Basis.world;

    if (level == 2) {
        // The web, back flange and spacer project onto one solid support.
        b.style.color = tone(steel, 0.62);
        b.box(vec(0, 0.30, -0.160), world, vec(0.055, 0.46, 0.060));

        return rl.LoadModelFromMesh(b.finishIndexed());
    }

    for ([_][6]f32{
        .{ 0, 0.30, -0.115, 0.055, 0.46, 0.006 },
        .{ 0, 0.30, -0.235, 0.055, 0.46, 0.006 },
        .{ 0, 0.30, -0.175, 0.005, 0.46, 0.060 },
    }) |c| {
        b.style.color = tone(steel, 0.72);
        b.box(vec(c[0], c[1], c[2]), world, vec(c[3], c[4], c[5]));
    }

    b.style.color = tone(.{ 86, 70, 52 }, 1);
    b.style.layer = timber_layer;
    b.bevelBox(vec(-0.075, 0.455, -0.108), vec(0.075, 0.795, -0.004), if (level == 0) 0.012 else 0);
    b.style.layer = steel_layer;

    swept(&b, &wave, -0.16, 0.16, 0.007, 0.9, false);

    if (level == 0) {
        for ([_]f32{ -0.115, 0.115 }) |x| {
            // Paired bolts bear on the inclined faces of the splice.
            for ([_]usize{ 3, 7, 11, 15 }) |k| {
                const a = wave[k - 1];
                const c = wave[k + 1];
                const normal = vec(0, a.out - c.out, c.y - a.y).normalize();
                const seat = vec(x, wave[k].y, wave[k].out + 0.007);
                seatedBolt(&b, seat.sub(normal.scale(0.002)), 0.021, .{ 132, 128, 113 }, normal);
            }
        }

        bolt(&b, vec(0, 0.626, 0.016), 0.024, .{ 134, 104, 78 });
        b.style.color = tone(.{ 70, 72, 72 }, 1);
        b.box(vec(0, 0.626, 0.016), world, vec(0.05, 0.022, 0.003));
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

const Grain = struct { y: f32, out: f32, tone: f32 };

const log_full = [_]Grain{
    .{ .y = 0.440, .out = -0.090, .tone = 0.40 }, .{ .y = 0.440, .out = 0.066, .tone = 0.44 }, .{ .y = 0.450, .out = 0.080, .tone = 0.70 },
    .{ .y = 0.476, .out = 0.081, .tone = 0.98 },  .{ .y = 0.497, .out = 0.080, .tone = 0.74 }, .{ .y = 0.531, .out = 0.082, .tone = 1.04 },
    .{ .y = 0.549, .out = 0.080, .tone = 0.82 },  .{ .y = 0.575, .out = 0.081, .tone = 1.00 }, .{ .y = 0.590, .out = 0.079, .tone = 0.70 },
    .{ .y = 0.597, .out = 0.074, .tone = 0.52 },  .{ .y = 0.605, .out = 0.080, .tone = 0.92 }, .{ .y = 0.634, .out = 0.082, .tone = 0.78 },
    .{ .y = 0.659, .out = 0.080, .tone = 1.06 },  .{ .y = 0.687, .out = 0.081, .tone = 0.80 }, .{ .y = 0.712, .out = 0.080, .tone = 1.02 },
    .{ .y = 0.768, .out = 0.080, .tone = 0.90 },  .{ .y = 0.778, .out = 0.064, .tone = 1.02 }, .{ .y = 0.780, .out = -0.010, .tone = 0.78 },
    .{ .y = 0.778, .out = -0.090, .tone = 0.92 },
};

const log_far = [_]Grain{
    .{ .y = 0.440, .out = 0.068, .tone = 0.50 }, .{ .y = 0.448, .out = 0.080, .tone = 0.80 },  .{ .y = 0.768, .out = 0.080, .tone = 0.92 },
    .{ .y = 0.778, .out = 0.066, .tone = 1.10 }, .{ .y = 0.778, .out = -0.090, .tone = 1.06 },
};

fn plankModel(level: usize) rl.Model {
    var b: Builder = .{ .style = .{ .layer = timber_layer } };
    const steps: usize = if (level == 0) 6 else if (level == 1) 2 else 1;
    const ring: []const Grain = if (level == 2) &log_far else &log_full;

    for (0..steps) |s| {
        const x = [2]f32{ @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(steps)), @as(f32, @floatFromInt(s + 1)) / @as(f32, @floatFromInt(steps)) };

        for (ring[0 .. ring.len - 1], ring[1..], 0..) |low, high, i| {
            var p: [4]Vec3 = undefined;
            var c: [4]palette.Rgb = undefined;

            for ([_]f32{ x[0], x[1], x[1], x[0] }, [_]Grain{ low, low, high, high }, [_]usize{ i, i, i + 1, i + 1 }, 0..) |at, r, row, k| {
                const node: usize = @intFromFloat(at * 12 + 0.5);
                const ends = at < 0.001 or at > 0.999;
                const worn: f32 = if (ends or level == 2) 0 else 0.012 * (hash(node * 32 + row, 91) - 0.5);
                const streak = if (level == 2) 1 else 0.93 + 0.14 * hash(node * 32 + row, 47);

                p[k] = vec(at, r.y + worn * 0.6, r.out + worn);
                c[k] = tone(.{ 98, 79, 60 }, r.tone * streak);
            }

            const n = vec(0, low.out - high.out, high.y - low.y).normalize();

            b.shadedQuad(p, @splat(n), c, n);
        }
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn pileModel(level: usize) rl.Model {
    var b: Builder = .{ .style = .{ .layer = timber_layer } };
    const sides: usize = if (level == 0) 14 else if (level == 1) 8 else 5;
    const rings = [_][3]f32{ .{ -0.25, 0.138, 0.42 }, .{ 0.12, 0.136, 0.74 }, .{ 0.48, 0.133, 0.92 }, .{ 0.92, 0.131, 1.02 }, .{ 0.965, 0.112, 1.25 }, .{ 0.972, 0, 1.3 } };
    const centre = vec(0, 0, -0.215);

    for (rings[0 .. rings.len - 1], rings[1..], 0..) |low, high, row| {
        for (0..sides) |i| {
            var p: [4]Vec3 = undefined;
            var n: [4]Vec3 = undefined;
            var c: [4]palette.Rgb = undefined;

            for ([_]usize{ i, i + 1, i + 1, i }, [_][3]f32{ low, low, high, high }, [_]usize{ row, row, row + 1, row + 1 }, 0..) |s, r, line, k| {
                const step = s % sides;
                const a = std.math.tau * @as(f32, @floatFromInt(step)) / @as(f32, @floatFromInt(sides));
                const out = vec(@cos(a), 0, @sin(a));
                const wide = r[1] * (0.96 + 0.08 * hash(step, 63));

                p[k] = centre.add(out.scale(wide)).add(.{ .y = r[0] });
                n[k] = if (line >= 4) vec(out.x * 0.3, 0.95, out.z * 0.3) else out;
                c[k] = tone(.{ 86, 71, 54 }, r[2] * (0.78 + 0.42 * hash(step * 8 + line, 29)));
            }

            b.shadedQuad(p, n, c, n[0].add(n[1]).add(n[2]));
        }
    }

    if (level == 0) bolt(&b, vec(0, 0.62, 0.075), 0.026, .{ 92, 84, 76 });

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn restain(texture: rl.Texture2D, moss: bool) rl.Texture2D {
    const image = rl.LoadImageFromTexture(texture);
    defer rl.UnloadImage(image);

    if (image.data == null or image.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 and image.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8) return texture;

    const step: usize = if (image.format == rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) 4 else 3;
    const count: usize = @intCast(image.width * image.height);
    const bytes = @as([*]u8, @ptrCast(image.data))[0 .. count * step];
    var sum: f32 = 0;

    for (0..count) |i| sum += luminance(bytes[i * step ..][0..3]);

    const mean = @max(sum / @as(f32, @floatFromInt(count)), 1);

    for (0..count) |i| {
        const pixel = bytes[i * step ..][0..3];
        const level = std.math.pow(f32, luminance(pixel) / mean, 0.8);

        if (!moss) {
            for (pixel, [3]f32{ 158, 104, 78 }) |*channel, base| channel.* = @intFromFloat(@min(255, base * level));
            continue;
        }

        const red: f32 = @floatFromInt(pixel[0]);
        const green: f32 = @floatFromInt(pixel[1]);
        const blue: f32 = @floatFromInt(pixel[2]);
        const grown = std.math.clamp((1.9 * green - red - 0.9 * blue) / @max(green, 1) * 2.6 - 0.55, 0, 0.85);

        for (pixel, [3]f32{ 46, 48, 49 }, [3]f32{ 28, 34, 16 }) |*channel, stone, leaf| channel.* = @intFromFloat(@min(255, std.math.lerp(stone, leaf, grown) * level));
    }

    const fresh = rl.LoadTextureFromImage(image);

    if (fresh.id == 0) return texture;

    rl.UnloadTexture(texture);

    return fresh;
}

fn luminance(pixel: *const [3]u8) f32 {
    return 0.3 * @as(f32, @floatFromInt(pixel[0])) + 0.59 * @as(f32, @floatFromInt(pixel[1])) + 0.11 * @as(f32, @floatFromInt(pixel[2]));
}

fn loadScan(index: usize) void {
    const scan = scans[index];
    const stony = terrain.current == .forest_race and (scan.first == .rock_a or scan.first == .stone_a);
    var buf: [512]u8 = undefined;
    var name: [128]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(&name, "props/raceside/{s}.pc.glb", .{scan.file}) catch return);

    if (!assets.exists(path)) return;

    const model = rl.LoadModel(path);

    if (model.meshCount < scan.count * levels) return;

    for (model.materials[0..@intCast(model.materialCount)]) |*material| {
        for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |slot| {
            const texture = &material.maps[@intCast(slot)].texture;

            if (!mips.pictured(texture.id)) continue;
            if (slot == rl.MATERIAL_MAP_ALBEDO and (terrain.current == .desert_race or stony)) texture.* = restain(texture.*, stony);

            if (slot == rl.MATERIAL_MAP_ALBEDO and texture.format == rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) mips.cutout(texture, 0.45) else rl.GenTextureMipmaps(texture);

            if (assets.mobile) rl.SetTextureFilter(texture.*, rl.TEXTURE_FILTER_ANISOTROPIC_8X) else mips.surface(texture.*);
        }

        const tint: [3]u8 = if (terrain.current == .desert_race)
            .{ 236, 226, 216 }
        else if (scan.first == .fern_a and shared.maps.forest_race.noon)
            .{ 164, 178, 204 }
        else
            scan.tint;

        material.maps[0].color = .{ .r = tint[0], .g = tint[1], .b = tint[2], .a = 255 };
    }

    mesh.dropCpu(model);
    owned[index] = model;

    for (0..scan.count * levels) |k| {
        var one = model;

        one.meshes += k;
        one.meshMaterial += k;
        one.meshCount = 1;
        parts[slotOf(scan.first, 0) + k] = one;
    }
}

const hues = [3]Hue{
    .{ .root = .{ 22, 32, 19 }, .tip = .{ 81, 101, 65 } },
    .{ .root = .{ 29, 34, 19 }, .tip = .{ 106, 111, 70 } },
    .{ .root = .{ 41, 36, 23 }, .tip = .{ 132, 114, 80 } },
};

// Overcast shoulders retain pale flowering stems above a deep moss base.
const rain_hues = [3]Hue{
    .{ .root = .{ 31, 38, 23 }, .tip = .{ 101, 119, 76 } },
    .{ .root = .{ 36, 41, 23 }, .tip = .{ 140, 139, 78 } },
    .{ .root = .{ 53, 43, 29 }, .tip = .{ 169, 141, 96 } },
};

const dry_hues = [3]Hue{
    .{ .root = .{ 97, 91, 62 }, .tip = .{ 164, 167, 112 } },
    .{ .root = .{ 111, 88, 60 }, .tip = .{ 202, 170, 114 } },
    .{ .root = .{ 128, 102, 65 }, .tip = .{ 227, 193, 134 } },
};

fn loadModels() void {
    const dry = terrain.current == .desert_race;

    for (0..scans.len) |i| if (!dry or i < 2) loadScan(i);

    for (if (dry) dry_hues else if (shared.maps.desert.rain) rain_hues else hues, 0..) |hue, i| {
        const first = slotOf(.lush, 0) + i * levels;
        const seed: u32 = @intCast(100 + i * 17);

        // Preserve the projected grass area as the finer blades merge.
        built[first] = clump(hue, if (dry) 58 else 19, if (dry) 2 else 3, if (dry) 0.013 else 0.017, seed);
        built[first + 1] = clump(hue, if (dry) 34 else 14, 1, 0.022, seed);
        built[first + 2] = clump(hue, if (dry) 13 else 6, 1, if (dry) 0.035 else 0.044, seed);
    }

    if (dry) {
        for (built, &parts) |made, *part| {
            if (made) |model| part.* = model;
        }

        return;
    }

    for (0..levels) |level| {
        built[slotOf(.beam, level)] = beamModel(level);
        built[slotOf(.post, level)] = postModel(level);
        built[slotOf(.plank, level)] = plankModel(level);
        built[slotOf(.pile, level)] = pileModel(level);
    }

    for (built, &parts) |made, *part| {
        if (made) |model| part.* = model;
    }
}

const Planner = struct {
    gpa: std.mem.Allocator,
    route: *const Route,
    list: std.ArrayList(Item) = .empty,
    dice: usize = 0,
    sea: f32,

    fn roll(p: *Planner) f32 {
        p.dice += 1;

        return hash(p.dice, 5);
    }

    fn range(p: *Planner, lo: f32, hi: f32) f32 {
        return lo + (hi - lo) * p.roll();
    }

    fn add(p: *Planner, item: Item) void {
        if (parts[slotOf(item.kind, 0)] == null) return;

        p.list.append(p.gpa, item) catch {};
    }

    fn free(p: *const Planner, x: f32, z: f32, room: f32) bool {
        return terrain.roadDistance(x, z) >= tarmac + room and terrain.height(x, z) > p.sea + 0.35;
    }

    fn set(p: *Planner, kind: Kind, x: f32, z: f32, size: f32, sink: f32, lean: f32, far: f32, detail: f32) void {
        const yaw = p.range(0, std.math.tau);
        const normal = terrain.normal(x, z);
        const up = vec(normal.x * lean, normal.y * lean + 1 - lean, normal.z * lean).normalize();
        const ahead = vec(@cos(yaw), 0, @sin(yaw));
        const side = up.cross(ahead).normalize();
        const front = side.cross(up);
        const slope = 1 - normal.y;

        p.add(.{
            .axis = .{ front.scale(size), up.scale(size), side.neg().scale(size) },
            .at = vec(x, terrain.height(x, z) - sink * size - slope * size * (0.5 - 0.35 * lean), z),
            .far = far,
            .detail = detail,
            .radius = 2.2 * size,
            .kind = kind,
        });
    }

    fn rock(p: *Planner, first: Kind, x: f32, z: f32, size: f32) void {
        const kind: Kind = @fromBackingInt(@intCast(@backingInt(first) + @min(3, @as(usize, @intFromFloat(p.roll() * 4)))));

        // With the old 46 m floor, even a 2 cm pebble retained its entire
        // scan mesh when it occupied less than a single pixel.
        p.set(kind, x, z, size, 0.16, 0.6, std.math.clamp(size * 96, 7, 200), size);
    }

    fn laid(p: *Planner, kind: Kind, from: Vec3, to: Vec3, size: f32, sink: f32) void {
        const middle = from.add(to).scale(0.5);
        const ahead = to.sub(from).normalize();
        const side = ahead.cross(.{ .y = 1 }).normalize();
        const up = side.cross(ahead);
        const turn = p.range(-0.6, 0.6);
        const y = up.scale(@cos(turn)).add(side.scale(@sin(turn)));
        const z = ahead.cross(y);

        p.add(.{ .axis = .{ ahead.scale(size), y.scale(size), z.scale(size) }, .at = middle.sub(.{ .y = sink * size }), .far = if (kind == .log) 134 else 65, .detail = size, .radius = 2.4 * size, .kind = kind });
    }
};

fn frameAt(route: *const Route, i: usize) struct { at: Vec3, along: Vec3, right: Vec3 } {
    const samples = route.samples;
    const n = samples.len;
    const prev = samples[(i + n - 1) % n];
    const next = samples[(i + 1) % n];
    const right = vec(next.z - prev.z, 0, prev.x - next.x).normalize();

    return .{ .at = vec(samples[i % n].x, 0, samples[i % n].z), .along = vec(-right.z, 0, right.x), .right = right };
}

fn plant(p: *Planner, i: usize, side: f32) void {
    const f = frameAt(p.route, i);
    const sample = p.route.samples[i];
    const edge = @min(sample.left, sample.right);
    const out = f.right.scale(side);
    const spot = struct {
        fn at(frame: anytype, away: Vec3, along: f32, off: f32) [2]f32 {
            return .{ frame.at.x + away.x * off + frame.along.x * along, frame.at.z + away.z * off + frame.along.z * along };
        }
    }.at;
    const place = @as(f32, @floatFromInt(i)) * p.route.spacing;
    const damp = terrain.smooth(0.40, 0.58, terrain.fbm(place * 0.031 + side * 11, 2.7));

    for (0..5) |_| {
        const near = p.roll() < 0.42;
        const off = edge + if (near) p.range(0.5, 1.7) else 1.8 + 5.5 * std.math.pow(f32, p.roll(), 1.7);
        const at = spot(f, out, p.range(-1, 1), off);
        const luck = p.roll();
        const size = if (near) 0.022 + 0.045 * luck * luck else 0.04 + 0.17 * luck * luck * luck;

        if (p.free(at[0], at[1], 0.4)) p.rock(.stone_a, at[0], at[1], size);
    }

    if (p.roll() < 0.10) {
        const at = spot(f, out, p.range(-1, 1), edge + p.range(3.2, 12));

        if (p.free(at[0], at[1], 2.6)) p.rock(if (p.roll() < 0.5) .rock_a else .stone_a, at[0], at[1], 0.24 + 0.55 * std.math.pow(f32, p.roll(), 2.2));
    }

    for (0..34) |k| {
        const back = k >= 22;
        const off = edge + if (back) p.range(14, 36) else 1.75 + 13.5 * std.math.pow(f32, p.roll(), 1.55);
        const at = spot(f, out, p.range(-1, 1), off);
        const thick = terrain.fbm(at[0] * 0.21 + 7, at[1] * 0.21 - 3);
        const pick = p.roll();
        const tall = p.roll();

        if (pick > 1.15 * terrain.smooth(0.25, 0.52, thick) + 0.14) continue;
        if (!p.free(at[0], at[1], 1.7) or terrain.normal(at[0], at[1]).y < 0.62) continue;

        const dry = terrain.fbm(at[0] * 0.052 + 19, at[1] * 0.048 - 23) + (tall - 0.5) * 0.28;
        const kind: Kind = if (dry < 0.42) .lush else if (dry < 0.56) .olive else .straw;
        const shelter = terrain.smooth(0.30, 0.65, thick);
        const size = (if (back) @as(f32, 0.26) else 0.20) + 0.32 * tall * tall + 0.35 * shelter;

        p.set(kind, at[0], at[1], size, 0.02, 0.35, (if (back) @as(f32, 47) else 32) + 26 * p.roll(), 0.55 + size);
    }

    for (0..4) |_| {
        const at = spot(f, out, p.range(-1, 1), edge + 2.1 + 11 * std.math.pow(f32, p.roll(), 1.3));
        const patch = terrain.smooth(0.44, 0.60, terrain.fbm(at[0] * 0.058 - 31, at[1] * 0.055 + 17));

        if (p.roll() > 0.03 + 0.42 * patch * (0.45 + 0.55 * damp)) continue;
        if (!p.free(at[0], at[1], 1.9) or terrain.normal(at[0], at[1]).y < 0.6) continue;

        const kind: Kind = @fromBackingInt(@intCast(@backingInt(Kind.fern_a) + @min(3, @as(usize, @intFromFloat(p.roll() * 4)))));
        const size = p.range(0.85, 1.55);

        p.set(kind, at[0], at[1], size, 0.03, 0.55, 40 + 24 * p.roll(), size * 0.8);
    }

    for (0..7) |k| {
        const at = spot(f, out, p.range(-1, 1), edge + 4 + 26 * p.roll());
        const luck = p.roll();

        if (luck > 0.42 or !p.free(at[0], at[1], 1.9) or terrain.normal(at[0], at[1]).y < 0.6) continue;

        if (k < 4) {
            const kind: Kind = @fromBackingInt(@intCast(@backingInt(Kind.fern_a) + @min(3, @as(usize, @intFromFloat(p.roll() * 4)))));
            const size = p.range(0.95, 1.75);

            p.set(kind, at[0], at[1], size, 0.03, 0.55, 52 + 22 * p.roll(), size * 0.8);
        } else p.rock(.stone_a, at[0], at[1], 0.16 + 0.42 * std.math.pow(f32, p.roll(), 1.8));
    }

    if (p.roll() < 0.030) {
        const lead = spot(f, out, 0, edge + p.range(3.6, 9));
        const turn = p.range(-0.5, 0.5) + if (p.roll() < 0.5) @as(f32, 0) else std.math.pi;
        const size = p.range(0.55, 0.95);
        const reach = 1.8 * size;
        const dx = (f.along.x * @cos(turn) + out.x * @sin(turn)) * reach;
        const dz = (f.along.z * @cos(turn) + out.z * @sin(turn)) * reach;

        if (p.free(lead[0] - dx, lead[1] - dz, 2.6) and p.free(lead[0] + dx, lead[1] + dz, 2.6)) {
            p.laid(.log, vec(lead[0] - dx, terrain.height(lead[0] - dx, lead[1] - dz), lead[1] - dz), vec(lead[0] + dx, terrain.height(lead[0] + dx, lead[1] + dz), lead[1] + dz), size, 0.10);
        }
    }

    if (p.roll() < 0.11) {
        const lead = spot(f, out, 0, edge + p.range(2.2, 9));
        const turn = p.range(0, std.math.tau);
        const size = p.range(0.35, 0.95);
        const dx = @cos(turn) * 1.5 * size;
        const dz = @sin(turn) * 1.5 * size;

        if (p.free(lead[0] - dx, lead[1] - dz, 1.2) and p.free(lead[0] + dx, lead[1] + dz, 1.2)) {
            p.laid(.branch, vec(lead[0] - dx, terrain.height(lead[0] - dx, lead[1] - dz), lead[1] - dz), vec(lead[0] + dx, terrain.height(lead[0] + dx, lead[1] + dz), lead[1] + dz), size, 0.03);
        }
    }

    if (p.roll() < 0.028) {
        const at = spot(f, out, 0, edge + p.range(4, 12));

        if (p.free(at[0], at[1], 2.8)) p.set(.stump, at[0], at[1], p.range(0.7, 1.25), 0.06, 0.6, 115, 1);
    }
}

pub const Creek = struct { off: f32, half: f32 };

pub fn creek(place: f32) ?Creek {
    if (place < 3204 or place > 3306) return null;

    return .{
        .off = 16.9 + 1.2 * @sin(place * 0.071) + 0.6 * @sin(place * 0.163 + 1.3),
        .half = 2.7 * terrain.smooth(3204, 3216, place) * terrain.smooth(3306, 3290, place) + 0.35 * @sin(place * 0.21),
    };
}

fn banks(p: *Planner, i: usize) void {
    const c = creek(@as(f32, @floatFromInt(i)) * p.route.spacing) orelse return;
    const f = frameAt(p.route, i);

    for (0..7) |k| {
        const mid = k == 6;
        const side: f32 = if (k % 2 == 0) 1 else -1;
        const luck = p.roll();
        const off = -c.off + if (mid) p.range(-1.6, 1.6) else side * (@max(c.half, 0.4) + p.range(-0.1, 1.3));
        const along = p.range(-1, 1);
        const size = if (mid) 0.16 + 0.3 * luck else 0.16 + 0.72 * luck * luck * luck;
        const x = f.at.x + f.right.x * off + f.along.x * along;
        const z = f.at.z + f.right.z * off + f.along.z * along;
        const kind: Kind = @fromBackingInt(@intCast(@backingInt(if (size > 0.4) Kind.rock_a else Kind.stone_a) + @min(3, @as(usize, @intFromFloat(p.roll() * 4)))));

        p.set(kind, x, z, size, 0.22, 0.4, std.math.clamp(size * 170, 50, 170), size);
    }
}

const Landmark = struct { at: f32, side: f32, off: f32, size: f32, kind: Kind };

const landmarks = [_]Landmark{
    .{ .at = 3476, .side = -1, .off = 17.2, .size = 2.7, .kind = .rock_b },
    .{ .at = 3480, .side = -1, .off = 19.4, .size = 1.9, .kind = .rock_c },
    .{ .at = 3471, .side = -1, .off = 16.0, .size = 0.9, .kind = .rock_a },
    .{ .at = 2546, .side = 1, .off = 13.4, .size = 0.95, .kind = .rock_a },
    .{ .at = 2549, .side = 1, .off = 13.0, .size = 0.62, .kind = .rock_d },
    .{ .at = 2562, .side = -1, .off = 13.2, .size = 0.9, .kind = .rock_c },
};

fn boulders(p: *Planner, i: usize) void {
    for (landmarks) |l| {
        if (@as(usize, @intFromFloat(l.at / p.route.spacing)) != i) continue;

        const f = frameAt(p.route, i);

        p.set(l.kind, f.at.x + f.right.x * l.off * l.side, f.at.z + f.right.z * l.off * l.side, l.size, 0.24, 0.4, 330, l.size);
    }
}

fn outcrops(p: *Planner, i: usize, side: f32) void {
    const f = frameAt(p.route, i);
    const sample = p.route.samples[i];
    const out = f.right.scale(side);
    const off = @min(sample.left, sample.right) + 7.5 + 100 * std.math.pow(f32, p.roll(), 1.25);
    const along = p.range(-3, 3);
    const x = f.at.x + out.x * off + f.along.x * along;
    const z = f.at.z + out.z * off + f.along.z * along;
    const normal = terrain.normal(x, z);
    const slope = 1 - normal.y;
    const stony = terrain.fbm(x * 0.027 + 13, z * 0.029 - 31);
    const luck = p.roll();
    const grown = p.roll();

    const place = @as(f32, @floatFromInt(i)) * p.route.spacing;
    const craggy: f32 = if (side > 0 and place > 1236 and place < 1346) 0.55 else 0;

    if (luck > terrain.smooth(0.03, 0.16, slope) * (0.10 + 0.75 * @max(craggy, terrain.smooth(0.44, 0.60, stony)))) return;
    if (normal.y < 0.5 or !p.free(x, z, 6.5)) return;

    const lead = 0.75 + 1.9 * grown * grown;
    const across = vec(-normal.z, 0, normal.x).normalize();
    const down = vec(normal.x, 0, normal.z).normalize();

    for (0..5) |k| {
        const step: f32 = @floatFromInt(k);
        const size = if (k == 0) lead else lead * p.range(0.22, 0.72);
        const shift = if (k == 0) 0 else (if (k % 2 == 0) @as(f32, 1) else -1) * lead * (0.9 + 0.45 * step) * p.range(0.75, 1.15);
        const fall = if (k == 0) 0 else lead * p.range(-0.35, 1.3);
        const px = x + across.x * shift + down.x * fall;
        const pz = z + across.z * shift + down.z * fall;
        const kind: Kind = @fromBackingInt(@intCast(@backingInt(if (size > 0.6) Kind.rock_a else Kind.stone_a) + @min(3, @as(usize, @intFromFloat(p.roll() * 4)))));

        if (p.free(px, pz, 4 + size)) p.set(kind, px, pz, size, 0.30, 0.5, std.math.clamp(size * 150, 60, 330), size);
    }
}

fn scatter(p: *Planner, i: usize, side: f32) void {
    const f = frameAt(p.route, i);
    const sample = p.route.samples[i];
    const edge = @min(sample.left, sample.right);
    const out = f.right.scale(side);

    for (0..9) |_| {
        const near = p.roll() < 0.35;
        const off = edge + if (near) p.range(0.6, 1.8) else 1.8 + 13 * std.math.pow(f32, p.roll(), 1.6);
        const along = p.range(-1, 1);
        const x = f.at.x + out.x * off + f.along.x * along;
        const z = f.at.z + out.z * off + f.along.z * along;
        const luck = p.roll();
        const size = if (near) 0.02 + 0.04 * luck * luck else 0.045 + 0.24 * luck * luck * luck;

        if (p.free(x, z, 0.5) and !frontier.reserved(p.route, i, side * off, 0.6)) p.rock(.stone_a, x, z, size);
    }

    if (p.roll() < 0.16) {
        const off = edge + p.range(3.4, 17);
        const x = f.at.x + out.x * off;
        const z = f.at.z + out.z * off;

        if (p.free(x, z, 2.8) and !frontier.reserved(p.route, i, side * off, 1.5)) p.rock(if (p.roll() < 0.6) .rock_a else .stone_a, x, z, 0.26 + 0.6 * std.math.pow(f32, p.roll(), 2.0));
    }

    for (0..68) |k| {
        const back = k >= 24;
        const sage = k >= 46;
        const off = edge + if (sage) 5 + 66 * std.math.pow(f32, p.roll(), 1.3) else if (back) p.range(12, 58) else 1.5 + 12 * std.math.pow(f32, p.roll(), 1.35);
        const along = p.range(-1, 1);
        const x = f.at.x + out.x * off + f.along.x * along;
        const z = f.at.z + out.z * off + f.along.z * along;
        const group = terrain.fbm(x * 0.16 + 7, z * 0.16 - 3);
        const pick = p.roll();
        const tall = p.roll();

        if (pick > (if (sage) 0.05 + 0.42 * terrain.smooth(0.44, 0.58, group) else 0.10 + 0.70 * terrain.smooth(0.42, 0.60, group))) continue;
        if (!p.free(x, z, if (sage) 3 else 1.5) or terrain.normal(x, z).y < (if (sage) @as(f32, 0.66) else 0.80)) continue;
        if (frontier.reserved(p.route, i, side * off, 0.8)) continue;

        const dry = terrain.fbm(x * 0.07 + 19, z * 0.07 - 23) + (tall - 0.5) * 0.5;
        const kind: Kind = if (sage) (if (tall < 0.35) .lush else .olive) else if (dry < 0.32) .lush else if (dry < 0.53) .olive else .straw;
        // Broad, connected drifts alternate with exposed sand. Preserve the
        // placement RNG so the intervening stones do not move with the grass.
        const patch = terrain.smooth(0.40, 0.60, group);
        const size = ((if (sage) @as(f32, 0.80) else if (back) @as(f32, 0.56) else 0.46) + 0.42 * tall * tall) * (0.58 + 0.51 * patch);

        p.set(kind, x, z, size, 0.025, 0.80, (if (sage) @as(f32, 170) else if (back) @as(f32, 120) else 80) + 40 * p.roll(), 0.6 + size);
    }
}

pub fn rail(from: Vec3, to: Vec3, inward: Vec3, timber: bool, foot: ?Vec3) void {
    const list = &(pending orelse return);
    const along = to.sub(from);
    const up: Vec3 = .{ .y = 1 };

    list.add(.{ .axis = .{ along, up, inward }, .at = from, .far = 620, .detail = 1.15, .radius = along.length(), .kind = if (timber) .plank else .beam });

    if (foot) |at| list.add(.{ .axis = .{ along.normalize(), up, inward }, .at = at, .far = 420, .detail = 0.8, .radius = 1, .kind = if (timber) .pile else .post });
}

var pending: ?Planner = null;

fn farthest(_: void, a: Item, b: Item) bool {
    return a.far > b.far;
}

fn enclose(p: *Planner, bay: *Bay) void {
    bay.count = @intCast(p.list.items.len - bay.first);

    if (bay.count == 0) return;

    var low: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 };
    var high: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 };

    for (p.list.items[bay.first..]) |it| {
        low = .{ .x = @min(low.x, it.at.x - it.radius), .y = @min(low.y, it.at.y - it.radius), .z = @min(low.z, it.at.z - it.radius) };
        high = .{ .x = @max(high.x, it.at.x + it.radius), .y = @max(high.y, it.at.y + it.radius), .z = @max(high.z, it.at.z + it.radius) };
        bay.far = @max(bay.far, it.far);
    }

    std.mem.sort(Item, p.list.items[bay.first..], {}, farthest);

    bay.middle = low.add(high).scale(0.5);
    bay.radius = high.sub(low).length() * 0.5;
}

fn plan(route: *const Route) void {
    const gpa = std.heap.page_allocator;
    const n = route.samples.len;

    pending = .{ .gpa = gpa, .route = route, .sea = if (terrain.sea()) |s| s.level else -1e6 };

    const p = &pending.?;

    defer {
        p.list.deinit(gpa);
        pending = null;
    }

    const near_bays = (n + bay_samples - 1) / bay_samples;
    const slope_bays = if (terrain.current == .forest_race) 2 * ((n + slope_samples - 1) / slope_samples) else 0;

    bays = gpa.alloc(Bay, near_bays + slope_bays) catch return;

    for (bays[near_bays..], 0..) |*bay, k| {
        const from = (k / 2) * slope_samples;

        bay.* = .{ .first = @intCast(p.list.items.len) };

        for (from..@min(n, from + slope_samples)) |i| {
            if (route.samples[i].zone != .town) outcrops(p, i, if (k % 2 == 0) 1 else -1);
            if (k % 2 == 0) banks(p, i);
            if (k % 2 == 0) boulders(p, i);
        }

        enclose(p, bay);
    }

    for (bays[0..near_bays], 0..) |*bay, k| {
        const from = k * bay_samples;
        const to = @min(n, from + bay_samples);

        bay.* = .{ .first = @intCast(p.list.items.len) };

        for (from..to) |i| {
            const zone = route.samples[i].zone;

            for ([_]f32{ 1, -1 }) |side| {
                if (terrain.current == .desert_race) {
                    scatter(p, i, side);
                    continue;
                }

                models_mod.forestRailItems(route, i, side);

                if (zone == .open or zone == .cut) continue;

                var found: roadside.Rubble = .{};

                if (roadside.rubble(route, i, side, &found)) {
                    for (found.rocks[0..found.n]) |r| p.rock(if (p.roll() < 0.7) .rock_a else .stone_a, r.at.x, r.at.z, r.radius * 0.84);

                    if (found.log) |ends| p.laid(.log, ends[0], ends[1], ends[0].sub(ends[1]).length() / 3.9, 0.32);
                }

                const paddock = i < 34 or i + 27 >= n or zone == .town;

                if (!paddock) plant(p, i, side);
            }
        }

        enclose(p, bay);
    }

    items = gpa.dupe(Item, p.list.items) catch &.{};
}

fn load() void {
    const started = rl.GetTime();

    ready = true;
    pace = .start();

    const def = shared.maps.current() orelse return;
    const route = def.route orelse return;
    const gpa = std.heap.page_allocator;

    loadModels();
    plan(route);
    picks = gpa.alloc(Pick, max_drawn) catch return;
    flat = gpa.alloc([16]f32, max_drawn) catch return;

    if (!assets.mobile) {
        tiers = gpa.alloc(Step, items.len) catch &.{};
        @memset(tiers, .{});
    }

    for (&vbos) |*v| v.* = rlgl.rlLoadVertexBuffer(null, max_drawn * 64, true);

    std.log.info("raceside: {d} items in {d:.0} ms", .{ items.len, (rl.GetTime() - started) * 1000 });
}

pub fn unload() void {
    const gpa = std.heap.page_allocator;

    for (&built) |*made| {
        if (made.*) |model| rl.UnloadModel(model);

        made.* = null;
    }

    for (&owned) |*own| {
        if (own.*) |model| {
            for (model.materials[0..@intCast(model.materialCount)]) |material| {
                for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |slot| {
                    const texture = material.maps[@intCast(slot)].texture;

                    if (mips.pictured(texture.id)) rl.UnloadTexture(texture);
                }
            }

            rl.UnloadModel(model);
        }

        own.* = null;
    }

    for (&vbos) |*v| {
        if (v.* != 0) rlgl.rlUnloadVertexBuffer(v.*);

        v.* = 0;
    }

    gpa.free(items);
    gpa.free(bays);
    gpa.free(picks);
    gpa.free(flat);
    gpa.free(tiers);
    items = &.{};
    bays = &.{};
    picks = &.{};
    flat = &.{};
    tiers = &.{};
    parts = @splat(null);
    ready = false;
    use_kit = false;
}

const Pace = struct {
    share: f32 = 1,
    mean: f32 = 0.0167,
    limit: f32 = 0.0185,
    fixed: bool = false,

    fn start() Pace {
        const hz = rl.GetMonitorRefreshRate(rl.GetCurrentMonitor());

        return .{
            .limit = @max(0.0185, 1.11 / @as(f32, @floatFromInt(@max(hz, 30)))),
            .fixed = std.c.getenv("DF_STEP") != null and std.c.getenv("DF_PACE") == null,
        };
    }

    fn follow(p: *Pace) void {
        if (p.fixed) return;

        const dt = @min(rl.GetFrameTime(), 0.05);

        p.mean += (dt - p.mean) * @min(dt * 0.7, 1);

        const step: f32 = if (p.mean > p.limit) -0.05 else if (p.mean < p.limit - 0.0015) 0.02 else 0;

        p.share = std.math.clamp(p.share + step * dt, 0.35, 1);
    }
};

var pace: Pace = .{};

fn railing(kind: Kind) bool {
    return @backingInt(kind) >= @backingInt(Kind.beam);
}

fn stepFor(it: Item, away: f32) usize {
    const d = away / (it.detail * @max(pace.share, 0.6));
    const step_at: [2]f32 = switch (it.kind) {
        .beam, .post, .plank, .pile => .{ 15, 38 },
        .lush, .olive, .straw => .{ 11, 24 },
        else => .{ 7, 19 },
    };

    return if (d < step_at[0]) 0 else if (d < step_at[1]) 1 else 2;
}

fn melted(it: Item, index: usize, away: f32, grow: f32, now: f32) usize {
    const t = &tiers[index];
    const fresh = step_frame -% t.drawn > 8;
    const small = it.radius * 2 < melt_pixels * gfx.pixelAngle() * away;

    t.drawn = step_frame;

    if (fresh or small) {
        t.now = @intCast(stepFor(it, away));
        t.past = none;

        return t.now;
    }

    if (t.past != none and (now - t.began >= melt_time or now < t.began)) t.past = none;

    if (t.past == none and ghost_n < ghosts.len) {
        const closer = stepFor(it, away * 1.06);
        const farther = stepFor(it, away * 0.94);

        if (closer < t.now or farther > t.now) {
            t.past = t.now;
            t.now = @intCast(if (closer < t.now) closer else farther);
            t.began = now;
        }
    }

    if (t.past == none or ghost_n == ghosts.len) return t.now;

    const along = (now - t.began) / melt_time * 2;
    const rising = along < 1;

    ghosts[ghost_n] = .{
        .item = @intCast(index),
        .slot = @intCast(slotOf(it.kind, if (rising) t.now else t.past)),
        .grow = grow,
        .share = terrain.smooth(0, 1, if (rising) along else 2 - along),
        .rising = rising,
    };
    ghost_n += 1;

    return if (rising) t.past else t.now;
}

fn choose(eye: Vec3, casting: bool) usize {
    const view = pvs.fromEye(eye);
    const now: f32 = gfx.clock orelse @floatCast(rl.GetTime());
    var n: usize = 0;

    ghost_n = 0;

    if (!casting) {
        const leap = eye.sub(step_eye);

        step_eye = eye;
        step_frame +%= if (leap.dot(leap) > melt_leap * melt_leap) 16 else 1;
    }

    for (bays) |bay| {
        if (bay.count == 0) continue;

        const gap = bay.middle.sub(eye).length() - bay.radius;

        if (!casting and (gap > bay.far or !gfx.sphereVisible(bay.middle, bay.radius) or !view.visible(bay.middle, bay.radius) or ridgeline.active() and ridgeline.buries(bay.middle, bay.radius))) continue;

        for (items[bay.first..][0..bay.count], bay.first..) |it, index| {
            if (!casting and gap > it.far) break;

            const away = it.at.sub(eye).length();
            const share = if (casting or railing(it.kind)) 1 else pace.share;

            if (casting) {
                if (it.detail < 0.45 or @backingInt(it.kind) >= @backingInt(Kind.fern_a) and @backingInt(it.kind) <= @backingInt(Kind.straw)) continue;
            } else {
                if (away >= it.far * share) continue;
                if (gap < 60 and !gfx.sphereVisible(it.at, it.radius)) continue;
            }

            if (n == picks.len) return n;

            const grow = if (casting) 1 else 1 - terrain.smooth(it.far * share * 0.74, it.far * share, away);
            const step = if (casting) 1 else if (tiers.len > 0) melted(it, index, away, grow, now) else stepFor(it, away);

            picks[n] = .{ .item = @intCast(index), .slot = @intCast(slotOf(it.kind, step)), .grow = grow };
            n += 1;
        }
    }

    return n;
}

fn matrixOf(it: Item, grow: f32) [16]f32 {
    const beam = it.kind == .beam or it.kind == .plank;
    const k = @max(grow, 0.02);
    const x = if (beam) it.axis[0] else it.axis[0].scale(k);
    const y = if (beam) it.axis[1] else it.axis[1].scale(k);
    const z = if (beam) it.axis[2] else it.axis[2].scale(k);

    return .{ x.x, x.y, x.z, 0, y.x, y.y, y.z, 0, z.x, z.y, z.z, 0, it.at.x, it.at.y, it.at.z, 1 };
}

fn lay(n: usize) void {
    spans = @splat(.{});

    for (picks[0..n]) |pick| spans[pick.slot].count += 1;

    var at: u32 = 0;

    for (&spans) |*span| {
        span.start = at;
        at += span.count;
        span.count = 0;
    }

    for (picks[0..n]) |pick| {
        const span = &spans[pick.slot];

        flat[span.start + span.count] = matrixOf(items[pick.item], pick.grow);
        span.count += 1;
    }

    vbo_now = (vbo_now + 1) % vbos.len;

    ghost_n = @min(ghost_n, flat.len - n);

    for (ghosts[0..ghost_n], n..) |*g, k| {
        g.at = @intCast(k);
        flat[k] = matrixOf(items[g.item], g.grow);
    }

    if (n + ghost_n > 0) rlgl.rlUpdateVertexBuffer(vbos[vbo_now], flat.ptr, @intCast((n + ghost_n) * 64), 0);
}

fn leafyKind(kind: Kind) bool {
    return @backingInt(kind) >= @backingInt(Kind.fern_a) and @backingInt(kind) <= @backingInt(Kind.straw);
}

pub fn drawMelts(r: *gfx.Renderer) void {
    if (ghost_n == 0 or r.phase != .main or r.skip) return;

    const glproc = @import("glproc.zig");

    rlgl.rlDrawRenderBatchActive();
    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.9, .metallic = 0 });
    r.setPropDetail(true);
    r.setMatId(-1);
    r.blend(true);

    for (ghosts[0..ghost_n]) |g| {
        const kind = items[g.item].kind;
        const grass = kind == .lush or kind == .olive or kind == .straw;

        r.setLayered(if (railing(kind)) 2 else 0);
        r.setSway(if (grass) 2.4 else if (leafyKind(kind)) 1.2 else 0);
        glproc.blendShare(g.share);
        glproc.depthLean(if (g.rising) -1 else 1);
        r.drawStaticRange(parts[g.slot].?, vbos[vbo_now], g.at, 1, leafyKind(kind), .all);
    }

    glproc.blendShare(null);
    glproc.depthLean(0);
    r.blend(false);
    r.setSway(0);
    r.setLayered(0);
    r.setPropDetail(false);
    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    ghost_n = 0;
}

fn emit(r: *gfx.Renderer) void {
    for (0..kind_count) |k| {
        const kind: Kind = @fromBackingInt(@intCast(k));
        const grass = kind == .lush or kind == .olive or kind == .straw;
        const leafy = grass or (k >= @backingInt(Kind.fern_a) and k <= @backingInt(Kind.fern_d));
        const made = railing(kind);

        r.setLayered(if (made) 2 else 0);
        r.setSway(if (grass) 2.4 else if (leafy) 1.2 else 0);

        for (0..levels) |step| {
            const slot = slotOf(kind, step);

            if (spans[slot].count > 0) r.drawStaticRange(parts[slot].?, vbos[vbo_now], spans[slot].start, spans[slot].count, leafy, .all);
        }
    }

    r.setSway(0);
    r.setLayered(0);
}

pub fn draw(r: *gfx.Renderer, eye: Vec3) void {
    if (!use_kit or r.phase == .shadow or r.skip) return;
    if (!ready) load();
    if (items.len == 0 or flat.len == 0) return;

    pace.follow();
    lay(choose(eye, false));
    r.setMatId(-1);
    emit(r);
}

pub fn cast(r: *gfx.Renderer) void {
    if (!use_kit) return;
    if (!ready) load();
    if (items.len == 0 or flat.len == 0) return;

    lay(choose(.{}, true));
    emit(r);
}
