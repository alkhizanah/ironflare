const std = @import("std");
const api = @import("api.zig");
const forest = @import("forest.zig");
const kit = @import("forest_kit.zig");
const circuit = @import("circuits.zig").forest;
pub const dress = @import("forest_race_dress.zig");

const race_props = blk: {
    var table: [circuit.def.props.len]api.Info = circuit.def.props[0..circuit.def.props.len].*;
    for ([_]kit.K{ .pine, .pines, .oak, .birch, .young, .maple }) |kind| {
        table[@backingInt(kind)].impostor_pixels = 100;
    }
    // Forest Camp's trail uses the imported tapered conifer. Combat forests keep their own tree kit.
    var pine = &table[@backingInt(kit.K.pine)];
    pine.file = "forest/pine_hp.glb";
    pine.min = .{ -2.664, 0, -2.745 };
    pine.max = .{ 2.779, 9.05, 2.656 };
    pine.mid_lod_tolerance = 2.1;
    table[@backingInt(kit.K.pines)].mid_lod_tolerance = 1.9;
    break :blk table;
};

pub var noon = true;
pub var dusk = false;
pub var dawn = false;
pub var night = false;

const race_look: api.Look = .{ .on = true, .contrast = 0.28, .sat = 0.92, .gamma = 0.86, .vignette = 0.12, .lift = .{ 0.006, 0.006, 0.008 }, .glow = 0.15, .shadow = .{ 0, 0.008, 0.016 }, .high = .{ 0.04, 0.025, 0 }, .gloss = 0.8, .wet = 0.8, .rim = 0.5 };

const all_props = race_props ++ dress.props;

fn build(b: *api.Builder) void {
    dress.build(b, circuit.def.route.?, circuit.def.half, circuit.def.floor_y, race_props.len);
}

fn hash2(i: i32, j: i32) f32 {
    var h: u32 = @bitCast(i *% 374761393 +% j *% 668265263);

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn tussock(x: f32, z: f32) f32 {
    const t = api.terrain;

    return 0.42 * t.fbm(x * 0.64 + 7, z * 0.67 - 3) + 0.58 * t.fbm(x * 1.31 - 19, z * 1.27 + 5);
}

// Cross-light the descent. Keep the relief in the ground bake and the
// roadside stones aligned with the renderer's midday azimuth.
pub const noon_turn: f32 = -0.92;
const sun_plan = [2]f32{ 0.32, 0.93 };
const bearing = std.math.atan2(sun_plan[0], sun_plan[1]) + noon_turn;
const toward = [2]f32{ @sin(bearing), @cos(bearing) };
const elevation: f32 = 0.72;
pub const noon_sun: api.Vec3 = .{ .x = toward[0] * @cos(elevation), .y = @sin(elevation), .z = toward[1] * @cos(elevation) };
const noon_colour: f32 = 0.74;

fn muted(c: [3]f32) [3]f32 {
    const grey = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11;

    return api.mix3(.{ grey, grey, grey }, c, noon_colour);
}

const Stone = struct { cover: f32 = 0, tone: f32 = 1, foot: f32 = 0 };

fn stones(x: f32, z: f32, pitch: f32, seed: i32, share: f32) Stone {
    const cx: i32 = @intFromFloat(@floor(x / pitch));
    const cz: i32 = @intFromFloat(@floor(z / pitch));
    var out: Stone = .{};
    var dz: i32 = -1;

    while (dz <= 1) : (dz += 1) {
        var dx: i32 = -1;

        while (dx <= 1) : (dx += 1) {
            const i = cx + dx;
            const j = cz + dz;

            if (hash2(i +% seed, j) > share) continue;

            const px = (@as(f32, @floatFromInt(i)) + 0.2 + 0.6 * hash2(i, j +% seed *% 3)) * pitch;
            const pz = (@as(f32, @floatFromInt(j)) + 0.2 + 0.6 * hash2(i +% seed *% 5, j -% 11)) * pitch;
            const radius = pitch * (0.17 + 0.17 * hash2(i -% 7, j +% seed));
            const ox = x - px;
            const oz = z - pz;
            const wobble = 1 + 0.42 * (api.terrain.fbm(x * 1.9 + 3, z * 1.9) - 0.47);
            const away = @sqrt(ox * ox + oz * oz) * wobble / radius;
            const facing = (ox * toward[0] + oz * toward[1]) / radius;

            if (away < 1.0) return .{ .cover = 1, .tone = std.math.clamp(0.92 + facing * 0.62, 0.42, 1.55) };
            if (away < 1.7 and facing < -0.2) out.foot = @max(out.foot, (1.7 - away) / 0.7);
        }
    }

    return out;
}

pub fn turf(x: f32, z: f32, paint: [3]f32) [3]f32 {
    const t = api.terrain;
    const lawn = t.smooth(0.0, 0.04, paint[1] - @max(paint[0] * 0.97, paint[2] * 1.12));

    if (lawn <= 0) return paint;

    const reach: f32 = 0.62;
    const mound = tussock(x, z);
    const side = tussock(x + toward[0] * reach, z + toward[1] * reach) - tussock(x - toward[0] * reach, z - toward[1] * reach);
    const blade = t.fbm(x * 2.3 - 41, z * 2.2 + 13) - 0.47;
    const tone = std.math.clamp(1 - side * 1.55 + (mound - 0.47) * 0.7 + blade * 0.55, 0.56, 1.40);
    const grade = 1 - t.normal(x, z).y;
    const patch = t.fbm(x * 0.075 - 71, z * 0.079 + 37);
    const frayed = patch + (mound - 0.47) * 0.13 + blade * 0.03 + 0.018 * t.smooth(0.08, 0.30, grade);
    const earth = t.smooth(0.654, 0.678, frayed);
    const rim = t.smooth(0.630, 0.654, frayed) * (1 - earth);
    var out = paint;

    for (&out) |*channel| channel.* *= std.math.lerp(1, tone * (1 - 0.42 * rim), lawn);

    // Moss in the low pockets, pale straw on the open shoulders. Restrict
    // the tint to green turf and keep the rock and soil masks intact.
    const green = out[1] - @max(out[0] * 0.97, out[2] * 1.12);
    const damp = t.smooth(0.04, 0.07, green) * (1 - t.smooth(0.37, 0.57, frayed));
    out[0] *= 1 - 0.19 * damp;
    out[2] *= 1 + 0.14 * damp;

    if (earth > 0) {
        const soil = api.mix3(.{ 0.150, 0.118, 0.082 }, .{ 0.330, 0.272, 0.200 }, t.smooth(0.34, 0.62, mound * 0.5 + blade + 0.24));

        out = api.mix3(out, soil, earth * lawn * 0.74);
    }

    const share = 0.07 + 0.36 * t.smooth(0.53, 0.60, frayed);
    const small = stones(x, z, 2.6, 17, share);
    const large = stones(x, z, 6.4, 53, share * 0.55);
    const stone = if (large.cover > 0) large else small;

    if (stone.cover > 0) {
        const grain = 0.86 + 0.5 * (blade + 0.14);

        for (&out, [3]f32{ 0.355, 0.350, 0.325 }) |*channel, k| channel.* = std.math.lerp(channel.*, k * stone.tone * grain, lawn);
    } else {
        const dim = 1 - 0.55 * lawn * @max(small.foot, large.foot);

        for (&out) |*channel| channel.* *= dim;
    }

    return out;
}

fn evening(x: f32, z: f32, lawn: [3]f32) api.Rgb {
    const t = api.terrain;
    const normal = t.normal(x, z);
    const sunward = t.smooth(-0.02, 0.22, normal.x * 0.979 + normal.z * 0.2);
    const cliff = 1 - t.smooth(0.56, 0.76, normal.y);
    const grain = t.fbm(x * 0.21 + 3, z * 0.23);
    const litter = api.mix3(.{ 59, 59, 35 }, .{ 94, 87, 49 }, grain);
    const floor = api.mix3(lawn, litter, dress.litter(x, z) * 0.94);
    const light = (lawn[0] * 0.3 + lawn[1] * 0.59 + lawn[2] * 0.11) * (0.44 + 2.2 * sunward);
    const gold = sunward * (1 - t.smooth(0.50, 0.60, normal.y));
    const face: [3]f32 = .{ @min(light, 232) * (1.04 + 0.26 * gold), @min(light, 232) * (1 + 0.10 * gold), @min(light, 232) * (0.95 - 0.04 * gold) };

    return api.shade(api.mix3(floor, face, cliff), 0.85 + 0.14 * sunward);
}

fn woodland(x: f32, z: f32) api.Rgb {
    const base = circuit.def.ground(x, z);
    const t = api.terrain;
    const lawn: [3]f32 = .{ @floatFromInt(base[0]), @floatFromInt(base[1]), @floatFromInt(base[2]) };
    if (dusk) return evening(x, z, lawn);

    const cover = dress.litter(x, z);
    if (cover < 0.01) return base;

    const grain = t.fbm(x * 0.21 + 3, z * 0.23);
    const clump = t.fbm(x * 0.088 - 17, z * 0.094 + 29);
    const moist = t.fbm(x * 0.034 + 41, z * 0.037 - 5);
    const soil = api.mix3(.{ 40, 32, 24 }, .{ 74, 55, 36 }, grain);
    const straw = api.mix3(.{ 84, 64, 40 }, .{ 124, 97, 62 }, grain);
    const moss = api.mix3(.{ 33, 50, 30 }, .{ 72, 87, 45 }, grain);
    const needles = api.mix3(soil, straw, t.smooth(0.36, 0.62, clump + (grain - 0.5) * 0.30));
    const growth = t.smooth(0.36, 0.54, moist * 0.45 + clump * 0.55 + (grain - 0.5) * 0.42) * t.smooth(0.60, 0.78, t.normal(x, z).y);
    const edge = t.smooth(0.20, 0.62, cover + (clump - 0.5) * 0.9);
    return api.shade(api.mix3(lawn, api.mix3(needles, moss, growth * 0.85), edge), 1);
}

fn upland(c: api.Rgb, x: f32, z: f32) api.Rgb {
    const t = api.terrain;
    const crag = 1 - t.smooth(0.52, 0.72, t.normal(x, z).y);
    const paint: [3]f32 = .{ @floatFromInt(c[0]), @floatFromInt(c[1]), @floatFromInt(c[2]) };
    const grey = paint[0] * 0.3 + paint[1] * 0.59 + paint[2] * 0.11;
    const heath: [3]f32 = .{ @min(paint[0], paint[1] * 1.03 + 0.18 * (paint[0] - paint[1])), paint[1], @min(paint[2], paint[1] * 0.70) };

    return api.shade(api.mix3(heath, .{ grey * 1.03, grey, grey * 0.94 }, crag * 0.72), 0.97);
}

fn ground(x: f32, z: f32) api.Rgb {
    const paint = meadow(x, z);

    return if (noon) upland(paint, x, z) else paint;
}

fn meadow(x: f32, z: f32) api.Rgb {
    const floor = woodland(x, z);
    if (!noon) return floor;

    const t = api.terrain;
    const gentle = t.smooth(0.50, 0.70, t.normal(x, z).y);
    const verge = t.smooth(2.6, 6.5, t.roadDistance(x, z));
    if (gentle * verge < 0.01) return floor;

    const grain = t.fbm(x * 0.24 - 7, z * 0.26 + 11);
    const sward = t.fbm(x * 0.052 + 19, z * 0.048 - 23);
    const tuft = t.fbm(x * 0.46, z * 0.43 - 31);
    const clump = t.smooth(0.44, 0.56, t.fbm(x * 0.17 - 61, z * 0.19 + 17));
    const blades = api.mix3(.{ 49, 54, 27 }, .{ 92, 95, 52 }, t.smooth(0.38, 0.60, sward * 0.25 + grain * 0.25 + tuft * 0.5) * (0.68 + 0.32 * clump));
    const straw = api.mix3(blades, .{ 118, 106, 70 }, 0.62 * t.smooth(0.47, 0.60, grain * 0.6 + tuft * 0.4));
    const worn = t.smooth(0.56, 0.64, t.fbm(x * 0.21 + 53, z * 0.19 + 7)) * (1 - t.smooth(0.94, 0.99, t.normal(x, z).y));
    const grass = muted(api.mix3(straw, api.mix3(.{ 58, 47, 30 }, .{ 92, 76, 47 }, tuft), worn * 0.5));
    const shrub = t.fbm(x * 0.29 + 83, z * 0.31 - 47) + (tuft - 0.47) * 0.35;
    const under = 0.86 * dress.thicket(x, z) * t.smooth(0.47, 0.55, shrub);
    const leaves = api.mix3(.{ 28, 34, 17 }, .{ 66, 74, 35 }, t.smooth(0.48, 0.66, shrub + (grain - 0.47) * 0.5));
    // Let the litter under the existing tree groups show through, with
    // grassy clearings and thinner turf on the exposed upper slopes.
    const bare = 0.52 * dress.litter(x, z) + 0.58 * t.smooth(60, 99, t.height(x, z));
    const cover = gentle * verge * (0.78 + 0.22 * t.smooth(0.3, 0.55, grain)) * (1 - @min(bare, 0.8));

    return api.shade(api.mix3(.{ @floatFromInt(floor[0]), @floatFromInt(floor[1]), @floatFromInt(floor[2]) }, api.mix3(grass, leaves, under), cover), 1);
}

pub const def: api.Def = blk: {
    var d = circuit.def;
    d.name = "Forest Camp";
    d.props = &all_props;
    d.build = build;
    d.ground = ground;
    d.backdrop = .{ 66, 88, 84 };
    d.palette = palette: {
        var p = forest.race_palette;
        p.fog_color = .{ 0.63, 0.69, 0.76 };
        p.fog = 0.0022;
        p.fog_start = 60;
        p.sun_dir = .{ sun_plan[0], 0.17, sun_plan[1] };
        p.sun_elevation = elevation;
        p.sky_fill = .{ 0.47, 0.51, 0.54 };
        p.ground_fill = .{ 0.44, 0.47, 0.40 };
        p.sun_light = .{ 1.48, 1.37, 1.20 };
        p.grade_tint = .{ 0.99, 1.0, 1.02 };
        p.zenith = .{ 0.13, 0.30, 0.50 };
        p.haze = 0.14;
        p.grade_sat = 0.92;
        p.look = race_look;
        break :palette p;
    };
    break :blk d;
};
