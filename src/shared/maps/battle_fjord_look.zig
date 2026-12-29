const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const tracks = @import("battle_fjord_tracks.zig");

const tr = api.terrain;
const mix3 = api.mix3;
const smooth = tr.smooth;

pub const snow = [3]f32{ 205, 215, 227 };
pub const crust = [3]f32{ 180, 193, 209 };
// The terrain bake reads the green deficit as a packed-snow mask and
// restores neutral green before lighting. Keep blue ice on the other side.
pub const packed_down = [3]f32{ 171, 159, 197 };
pub const hollow = [3]f32{ 148, 170, 193 };
pub const granite = [3]f32{ 74, 79, 88 };
pub const warm_rock = [3]f32{ 94, 94, 97 };
pub const scree = [3]f32{ 116, 114, 114 };
pub const shingle = [3]f32{ 102, 95, 86 };
pub const wrack = [3]f32{ 46, 48, 43 };
pub const heath = [3]f32{ 84, 83, 78 };
pub const straw = [3]f32{ 112, 108, 98 };
pub const needles = [3]f32{ 86, 84, 74 };
// Keep frozen wheel paths on the packed layer. Warm, dark paint
// selects open mud and leaves hard-edged patches against the verge.
pub const grit = [3]f32{ 137, 135, 140 };
pub const rut = [3]f32{ 99, 87, 108 };
pub const yard = [3]f32{ 119, 113, 104 };
pub const blue_ice = [3]f32{ 133, 177, 194 };
pub const deep_ice = [3]f32{ 60, 116, 143 };
pub const old_ice = [3]f32{ 186, 208, 224 };
pub const silt = [3]f32{ 98, 98, 102 };
pub const lake_ice = [3]f32{ 74, 116, 138 };
pub const black_ice = [3]f32{ 42, 78, 98 };
pub const frost = [3]f32{ 196, 212, 222 };
pub const bed = [3]f32{ 62, 78, 78 };
pub const deep = [3]f32{ 24, 42, 50 };

pub const palette: api.Palette = .{
    .sun_dir = .{ -0.34, 0.42, 0.84 },
    .sun_elevation = 0.44,
    .sun_tint = .{ 1.09, 1.02, 0.94 },
    .grade_tint = .{ 1, 1, 1 },
    .grade_sat = 1.06,
    .fog = 0.00042,
    .fog_color = .{ 0.64, 0.74, 0.85 },
    .amb_sky = .{ 0.80, 0.94, 1.18 },
    .amb_ground = .{ 0.80, 0.86, 0.96 },
    .shade_tint = .{ 0.90, 0.97, 1.08 },
    .zenith = .{ 0.13, 0.28, 0.51 },
    .sun_light = .{ 1.06, 0.93, 0.77 },
    .sky_fill = .{ 0.50, 0.61, 0.78 },
    .ground_fill = .{ 0.62, 0.66, 0.74 },
    .haze = 0.36,
    .sun_disk = 0.82,
    .fog_start = 140,
    .cloud_horizon = 0.20,
    .sky = "alpine_day",
    .sky_sun = 0.66,
    .sky_blend = 0.63,
};

pub const backdrop: api.Rgb = .{ 34, 74, 92 };
pub const scatter: api.Scatter = .{ .enabled = false, .flowers = 0, .litter = 0, .pebbles = 0.3 };

fn noise(x: f32, z: f32, scale: f32, seed: f32) f32 {
    return tr.fbm(x * scale + seed, z * scale - seed * 1.3) - 0.47;
}

fn glacier(x: f32, z: f32, at: land.Ice, slope: f32, fine: f32) [3]f32 {
    const bend = z + 0.0022 * (x + 36) * (x + 36);
    const layer = noise(x * 0.6, bend * 2.4, 0.03, 77);
    const streak = noise(at.side * 260, z * 0.25, 0.02, 31);
    const broken = at.down;
    var c = mix3(old_ice, blue_ice, smooth(0.10, 0.55, slope + layer * 0.8) * (0.45 + 0.55 * broken));

    c = mix3(c, deep_ice, smooth(0.55, 1.4, slope + layer) * broken * 0.75);
    c = mix3(c, snow, (1 - smooth(0.06, 0.34, slope + fine * 0.3)) * (0.9 - 0.45 * broken));
    // Debris follows the moving ice. Accumulate it along the margins
    // and in narrow, discontinuous seams near the glacier's foot.
    const margin = smooth(0.67, 1, @abs(at.side) + fine * 0.16);
    const debris = smooth(0.08, 0.21, streak + margin * 0.12 + fine * 0.18);
    c = mix3(c, silt, debris * (0.26 + 0.42 * broken + margin * 0.21) * smooth(-1000, -820, z));

    const rim = 1 - smooth(0.93, 1.02, @abs(at.side) + fine * 0.2);

    return mix3(silt, c, rim);
}

fn face(x: f32, z: f32, above: f32, fine: f32) [3]f32 {
    const band = noise(x * 0.5 + z * 0.2, above * 3.4, 0.05, 19);
    const split = @abs(noise(x, z * 0.3, 0.045, 57));
    var c = mix3(blue_ice, deep_ice, smooth(-0.10, 0.14, band + fine * 0.5));

    c = mix3(c, deep_ice, (1 - smooth(0.01, 0.05, split)) * 0.8);
    c = mix3(c, snow, smooth(0.05, 0.15, band - fine) * 0.4);

    return mix3(silt, c, smooth(3.4, 9, above + fine * 10));
}

fn beach(above: f32, patch: f32, fine: f32, ripple: f32) [3]f32 {
    const wash = above + (patch * 1.6 + fine * 0.9 + ripple * 0.5) * smooth(0, 0.7, above);
    const pebbles = mix3(shingle, warm_rock, smooth(-0.12, 0.18, fine - patch));
    return mix3(wrack, pebbles, smooth(0.12, 1.65, wash));
}

fn lake(x: f32, z: f32, fine: f32) [3]f32 {
    const cell = noise(x, z, 0.012, 9);
    const swept = noise(x * 0.5 + z * 0.2, z * 1.8 - x * 0.7, 0.03, 63);
    const c = mix3(lake_ice, black_ice, smooth(-0.06, 0.14, cell));

    return mix3(mix3(c, snow, smooth(-0.01, 0.10, swept + fine * 0.3) * 0.94), packed_down, tracks.wear(x, z) * 0.9);
}

pub fn ground(x: f32, z: f32) api.Rgb {
    const h = land.height(x, z);
    const e: f32 = 3;
    const hx0 = land.height(x - e, z);
    const hx1 = land.height(x + e, z);
    const hz0 = land.height(x, z - e);
    const hz1 = land.height(x, z + e);
    const slope = @sqrt((hx1 - hx0) * (hx1 - hx0) + (hz1 - hz0) * (hz1 - hz0)) / (2 * e);
    const wide: f32 = 11;
    const bowl = (land.height(x - wide, z) + land.height(x + wide, z) + land.height(x, z - wide) + land.height(x, z + wide)) / 4 - h;
    const basin: f32 = 30;
    const hollowed = (land.height(x - basin, z) + land.height(x + basin, z) + land.height(x, z - basin) + land.height(x, z + basin)) / 4 - h;
    const windward = ((hx1 - hx0) * 0.55 - (hz1 - hz0) * 0.83) / (2 * e * (0.4 + slope));
    const broad = noise(x, z, 0.006, 71);
    const patch = noise(x, z, 0.027, 41);
    const fine = noise(x, z, 0.072, 5);
    const ripple = noise(x * 0.8 + z * 0.35, z * 2.6 - x * 1.1, 0.045, 17);
    const lake_gap = land.lakeGap(x, z);
    const ice = land.glacier(x, z);
    const above = h - land.sea_level;

    if (lake_gap < 0.5 and h < land.lake_level + 0.6) return api.shade(lake(x, z, fine), 1 + fine * 0.10);
    if (ice.gap < 2 and above > 6 and !(z > -562 and slope > 0.7)) return api.shade(glacier(x, z, ice, slope, fine), 1 + fine * 0.14);
    if (ice.gap < 34 and z > -562 and z < -480 and @abs(ice.side) < 1.0 and above > 3.4) return api.shade(face(x, z, above, fine), 1 + fine * 0.14);

    if (above < 0.55) {
        const floe = land.seaIce(x, z);

        if (above > 0.02 and floe > 0) {
            const c = mix3(blue_ice, mix3(crust, snow, smooth(-0.1, 0.1, ripple + patch)), smooth(0.4, 4, floe + fine * 4));

            return api.shade(c, 1 + fine * 0.14);
        }

        var c = beach(above, patch, fine, ripple);

        c = mix3(c, bed, smooth(0.6, 4, -above));
        c = mix3(c, deep, smooth(4, 26, -above));

        return api.shade(c, 1 + fine * 0.3 + patch * 0.2);
    }

    const stone = mix3(granite, warm_rock, smooth(-0.10, 0.22, broad + patch * 0.6));
    const rubble = mix3(stone, scree, 1 - smooth(0.75, 1.05, slope + fine * 0.3));
    const woods = land.wooded(x, z);
    const turf = mix3(mix3(heath, straw, smooth(-0.12, 0.16, patch + fine)), needles, woods * 0.8);
    var c = mix3(turf, rubble, smooth(0.34, 0.6, slope + fine * 0.4));

    c = mix3(c, beach(above, patch, fine, ripple), 1 - smooth(1.5, 4.4, above + patch * 2 + fine));

    const cold = smooth(4, 120, above);
    const lee = held(bowl * 0.10, -0.24, 0.85);
    const wall = smooth(0.75, 1.35, slope);
    const blot = land.roll(x, z, 0.018, 471);
    const gathered = held(hollowed * 0.07, -0.42, 0.80) - windward * 0.36;
    const cling = 1.13 + 0.95 * cold + lee * (1 + 0.5 * wall) + gathered - slope + (fine * 0.22 + patch * 0.30) * (1 - wall) + blot * (0.45 - 0.2 * wall);
    const tide = smooth(1.15, 3.5, above + patch * 3 + fine * 1.8 + ripple * 1.1);
    const scour = smooth(-0.02, 0.23, ripple + 0.55 * patch + windward * 0.22);
    const cover = smooth(-0.10, 0.12 + 0.08 * wall, cling) * tide * (1 - woods * scour * 0.34);
    const mood = mix3(mix3(snow, crust, scour), hollow, held(bowl * 0.08 + slope * 0.36 - 0.12 + ripple * 0.5, 0, 0.7));
    const bare = land.bare(x, z);

    c = mix3(c, mood, cover);
    c = mix3(c, mix3(yard, snow, smooth(-0.02, 0.14, patch + fine * 0.6) * 0.7), bare * 0.9);
    c = trail(c, x, z, patch, fine);
    c = mix3(c, packed_down, tracks.wear(x, z) * smooth(0.12, 0.5, cover + bare) * 0.95);

    return api.shade(c, 1 + fine * 0.16 + patch * 0.08);
}

fn trail(base: [3]f32, x: f32, z: f32, patch: f32, fine: f32) [3]f32 {
    var c = base;
    const gap = roads.distance(x, z);
    const w = roads.half_width;

    if (gap < w + 5) {
        const seat = @abs(gap - 1.7 - patch * 0.85);
        const wheel = 1 - smooth(0.24, 1.15, seat + fine * 0.9);
        const lane = mix3(grit, rut, wheel);
        const drift = smooth(-0.08, 0.16, patch + fine * 0.6 - wheel * 0.13);
        const packed_snow = mix3(lane, packed_down, drift * 0.84);

        c = mix3(c, packed_snow, 1 - smooth(w - 0.8, w + 0.9 + fine * 3, gap));
        c = mix3(c, snow, (1 - smooth(0.4, 1.5, @abs(gap - w - 1.8))) * 0.6);
    }

    const run = land.runway_pad;
    const past = @max(@abs(x - run.x) - run.hx, @abs(z - run.z) - 17);

    if (past < 6) {
        const groom = 0.5 + 0.5 * @sin(z * 1.9);
        const lane = mix3(mix3(crust, hollow, groom * 0.4), grit, smooth(0.0, 0.16, noise(x * 0.25, z * 2.2, 0.05, 3)) * 0.55);

        c = mix3(c, lane, 1 - smooth(-1, 1.6, past + fine * 2));
        c = mix3(c, snow, 1 - smooth(0.5, 2.2, @abs(past - 3)));
    }

    return c;
}

fn held(v: f32, a: f32, b: f32) f32 {
    return @min(b, @max(a, v));
}
