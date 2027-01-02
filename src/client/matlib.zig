const std = @import("std");

pub const size: usize = 256;
pub const side: usize = 512;
pub const layers: usize = 39;
// Baked environment textures follow the procedural prop layer IDs.
pub const forest_floor_slice: usize = layers;
pub const water_slope_slice: usize = layers + 1;
pub const frontier_asphalt_slice: usize = layers + 2;
pub const frontier_chipseal_slice: usize = layers + 3;
pub const frontier_proc_road: usize = layers + 4;
pub const frontier_proc_soil: usize = layers + 5;
pub const frontier_proc_gravel: usize = layers + 6;
pub const frontier_contact_height: usize = layers + 7;
pub const forest_asphalt_slice: usize = layers + 8;
pub const highway_wear_slice: usize = layers + 9;
pub const frontier_wear_slice: usize = layers + 10;
pub const cliff_slice: usize = layers + 14;
pub const slices: usize = layers + 18;
pub const asphalt_layer: u8 = 37;
pub const road_wear_layer: u8 = 38;
// The shoulder and paint are shader styles, not additional texture slices.
pub const highway_asphalt_layer: u8 = 47;
pub const forest_shoulder_layer: u8 = 48;
pub const highway_paint_layer: u8 = 49;

fn hash(x: u32, y: u32, seed: u32) f32 {
    var h = x *% 374761393 +% y *% 668265263 +% seed *% 2246822519;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn noise(u: f32, v: f32, period: u32, seed: u32) f32 {
    return noise2(u, v, period, period, seed);
}

fn noise2(u: f32, v: f32, pu: u32, pv: u32, seed: u32) f32 {
    const x = u * @as(f32, @floatFromInt(pu));
    const y = v * @as(f32, @floatFromInt(pv));
    const fx = @floor(x);
    const fy = @floor(y);
    const ix: u32 = @intCast(@mod(@as(i64, @intFromFloat(fx)), @as(i64, pu)));
    const iy: u32 = @intCast(@mod(@as(i64, @intFromFloat(fy)), @as(i64, pv)));
    const tx = x - fx;
    const ty = y - fy;
    const ux = tx * tx * (3 - 2 * tx);
    const uy = ty * ty * (3 - 2 * ty);
    const x0 = ix % pu;
    const y0 = iy % pv;
    const x1 = (ix + 1) % pu;
    const y1 = (iy + 1) % pv;
    const a = hash(x0, y0, seed);
    const b = hash(x1, y0, seed);
    const c = hash(x0, y1, seed);
    const d = hash(x1, y1, seed);
    const top = a + (b - a) * ux;
    const bottom = c + (d - c) * ux;

    return top + (bottom - top) * uy;
}

fn fbm(u: f32, v: f32, period: u32, octaves: u32, seed: u32) f32 {
    var sum: f32 = 0;
    var amp: f32 = 1;
    var total: f32 = 0;
    var p = period;

    for (0..octaves) |o| {
        sum += noise(u, v, p, seed + @as(u32, @intCast(o)) * 17) * amp;
        total += amp;
        amp *= 0.5;
        p *= 2;
    }

    return sum / total;
}

fn grain(ix: usize, iy: usize, seed: u32) f32 {
    return hash(@intCast(ix), @intCast(iy), seed) - 0.5;
}

fn soft(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

fn detail(u: f32, v: f32, ix: usize, iy: usize) f32 {
    _ = ix;
    _ = iy;

    return 0.5 + (fbm(u, v, 3, 4, 11) - 0.5) * 0.7;
}

const Cell = struct { d1: f32, d2: f32, id: f32, cx: f32, cy: f32 };

fn cellular(u: f32, v: f32, n: u32, seed: u32) Cell {
    const nf: f32 = @floatFromInt(n);
    const x = u * nf;
    const y = v * nf;
    const fx = @floor(x);
    const fy = @floor(y);
    var out: Cell = .{ .d1 = 9, .d2 = 9, .id = 0, .cx = 0, .cy = 0 };
    var oy: i32 = -1;

    while (oy <= 1) : (oy += 1) {
        var ox: i32 = -1;

        while (ox <= 1) : (ox += 1) {
            const gx = fx + @as(f32, @floatFromInt(ox));
            const gy = fy + @as(f32, @floatFromInt(oy));
            const wx: u32 = @intFromFloat(@mod(gx, nf));
            const wy: u32 = @intFromFloat(@mod(gy, nf));
            const px = gx + 0.15 + hash(wx, wy, seed) * 0.7;
            const py = gy + 0.15 + hash(wx, wy, seed + 1) * 0.7;
            const d = @sqrt((px - x) * (px - x) + (py - y) * (py - y));

            if (d < out.d1) {
                out.d2 = out.d1;
                out.d1 = d;
                out.id = hash(wx, wy, seed + 2);
                out.cx = px - x;
                out.cy = py - y;
            } else if (d < out.d2) out.d2 = d;
        }
    }

    return out;
}

fn spray(c: Cell, extent: f32, seed: u32) f32 {
    const dx = -c.cx;
    const dy = -c.cy + 0.3;
    const r = @sqrt(dx * dx + dy * dy) / extent;
    const angle = std.math.atan2(dx, @max(dy, 0.001));

    if (r > 1 or dy < 0 or @abs(angle) > 1.15) return -1;

    const id: u32 = @intFromFloat(c.id * 977);
    const a = angle / std.math.tau + 0.5;
    const reach = 0.55 + noise2(a, 0, 48, 1, seed + 3 + id % 5) * 0.45;

    if (r > reach) return -1;

    const stroke = noise2(a, r * 0.15, 180, 1, seed + id % 7);
    const strand = soft(0.5, 0.7, stroke);

    return strand * (0.45 + r / reach * 0.45) - (1 - strand) * 0.2;
}

const Painter = *const fn (f32, f32, usize, usize) f32;

fn asphalt(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const wear = fbm(u, v, 3, 3, 401) - 0.5;
    const aggregate = noise(u, v, 76, 402) - 0.5;
    const speckle = grain(ix, iy, 403);
    const warp_u = u + (fbm(u, v, 5, 3, 404) - 0.5) * 0.09;
    const warp_v = v + (fbm(u, v, 6, 3, 407) - 0.5) * 0.09;
    const joints = cellular(warp_u, warp_v, 3, 410);
    const cracks = (1 - soft(0.006, 0.024, joints.d2 - joints.d1)) * soft(0.52, 0.77, noise(u, v, 4, 416));
    const patches = soft(0.38, 0.66, fbm(u, v, 7, 3, 419));
    const repair = 1 - soft(0.06, 0.26, @abs(patches - 0.5));

    return 0.5 + wear * 0.13 + aggregate * 0.11 + speckle * 0.055 - cracks * 0.06 - repair * 0.027;
}

// U crosses the pavement once, while V repeats along the circuit. The scan
// supplies aggregate separately, so this layer keeps wear visible in its lower mips.
fn roadWear(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const broad = fbm(u, v, 5, 3, 619) - 0.5;
    const tread = noise2(u, v, 53, 4, 613) - 0.5;
    const streak_breakup = noise2(u, v, 20, 9, 615);
    const exposed = noise2(u, v, 71, 99, 617) - 0.5;
    const speckle = grain(ix, iy, 673);

    const drift = (noise2(0.5, v, 2, 7, 571) - 0.5) * 0.026;
    const wheel_path = @abs(@abs(u + drift - 0.5) - 0.24);
    const polish = (1 - soft(0.042, 0.17, wheel_path)) * soft(0.22, 0.72, streak_breakup);
    const edge = @min(u, 1 - u);
    const dust_reach = 0.034 + noise2(u, v, 3, 17, 601) * 0.055;
    const dust = (1 - soft(0.006, dust_reach, edge)) * (0.55 + 0.45 * noise2(u, v, 31, 19, 607));

    const warp_u = u + (noise2(u, v, 17, 29, 691) - 0.5) * 0.036 + (noise2(u, v, 48, 79, 695) - 0.5) * 0.012;
    const warp_v = v + (noise2(u, v, 21, 31, 692) - 0.5) * 0.019;
    const web = cellular(warp_u, warp_v, 10, 693);
    const gap = web.d2 - web.d1;
    const width = 0.018 + noise2(u, v, 22, 42, 696) * 0.039;
    const fracture = 1 - soft(width * 0.38, width, gap);
    const rim = (1 - soft(width * 0.9, width * 1.8, gap)) * (1 - fracture);
    const fractured = soft(0.41, 0.65, noise2(u, v, 5, 7, 697)) * soft(0.12, 0.43, noise2(u, v, 17, 22, 699));

    const line = 1 - soft(0.006, 0.018, @abs(u - 0.5));
    const flaked = line * soft(0.56, 0.72, noise2(u, v, 120, 184, 711) * 0.68 + noise2(u, v, 11, 34, 709) * 0.46 + speckle * 0.28);

    return 0.5 + broad * 0.15 + tread * (0.05 + polish * 0.13) + exposed * 0.085 +
        speckle * 0.075 + dust * 0.12 - polish * 0.055 +
        fractured * (rim * 0.032 - fracture * 0.29) - flaked * 0.32;
}

fn highwayWear(u: f32, v: f32) f32 {
    // Coarse differences between asphalt lifts, then finer striation left by
    // the roller. Both run along the road, including through the UV lap seam.
    const broad = noise2(u, v, 8, 5, 1851) - 0.5;
    const wheels = noise2(u + broad * 0.014, v, 32, 5, 1852) - 0.5;
    const streak = noise2(u + broad * 0.009, v, 127, 12, 1855) - 0.5;
    const patch = noise2(u, v, 8, 10, 1853) * 0.76 + noise2(u, v, 46, 82, 1854) * 0.24;
    const repair = soft(0.56, 0.92, patch);
    const edge = @min(u, 1 - u);
    const shoulder = (1 - soft(0.016, 0.107, edge)) * noise2(u, v, 23, 38, 1861);
    // The two wheel paths wander together. Their darker centres break up
    // where the surface was patched. A narrow cold joint separates the lifts.
    const track = wheelTrack(u * forest_road, broad, wheels);
    const polish = 1 - soft(0.11, 0.71, track);
    const tyre = (1 - soft(0.062, 0.185, track)) * soft(0.29, 0.68, patch);
    const joint = 1 - soft(0.0014, 0.005, @abs(u - 0.5 + (patch - 0.5) * 0.011));
    const worn = 0.649 + broad * 0.16 + wheels * 0.12 + streak * 0.105 - repair * 0.078 +
        shoulder * 0.17 - polish * (0.048 + patch * 0.081) - tyre * 0.105 - joint * (0.05 + patch * 0.13);
    const x = u * forest_road;
    const y = v * forest_repeat;
    const marks = roadMarks(&forest_marks, x, y, forest_repeat, u, v);

    return cracked(&forest_cracks, x, y, forest_repeat, 1901, 0.016, std.math.clamp(0.63 + (worn - 0.66) * 0.6 + marks, 0.34, 0.62));
}

pub const forest_repeat = 42.0;

const Mark = struct { x: f32, y: f32, width: f32, length: f32, tone: f32, lean: f32 = 0, rim: f32 = 0 };

const forest_marks = [_]Mark{
    .{ .x = 0.9, .y = 1.4, .width = 3.0, .length = 2.4, .tone = -0.15, .rim = 0.09 },
    .{ .x = 9.6, .y = 5.2, .width = 3.3, .length = 1.7, .tone = 0.10, .rim = 0.13 },
    .{ .x = 4.8, .y = 9.6, .width = 3.2, .length = 3.0, .tone = -0.12, .rim = 0.10 },
    .{ .x = 13.1, .y = 13.4, .width = 3.0, .length = 2.1, .tone = -0.16, .rim = 0.08 },
    .{ .x = 1.2, .y = 18.2, .width = 2.7, .length = 1.5, .tone = 0.10, .rim = 0.13 },
    .{ .x = 8.9, .y = 21.8, .width = 3.5, .length = 2.7, .tone = -0.14, .rim = 0.09 },
    .{ .x = 5.0, .y = 27.4, .width = 2.6, .length = 1.6, .tone = -0.17, .rim = 0.07 },
    .{ .x = 13.4, .y = 30.3, .width = 2.9, .length = 2.8, .tone = 0.09, .rim = 0.13 },
    .{ .x = 0.7, .y = 34.0, .width = 3.4, .length = 2.2, .tone = -0.14, .rim = 0.09 },
    .{ .x = 9.3, .y = 37.6, .width = 2.8, .length = 1.8, .tone = -0.13, .rim = 0.10 },
    .{ .x = 0, .y = 7.7, .width = 8.5, .length = 0.26, .tone = -0.16, .lean = 0.012 },
    .{ .x = 8.7, .y = 16.6, .width = 8.5, .length = 0.26, .tone = -0.16, .lean = -0.015 },
    .{ .x = 0, .y = 24.9, .width = 17.2, .length = 0.28, .tone = -0.17, .lean = 0.008 },
    .{ .x = 8.7, .y = 34.6, .width = 8.5, .length = 0.26, .tone = -0.15, .lean = 0.014 },
    .{ .x = 0, .y = 41.0, .width = 8.5, .length = 0.26, .tone = -0.16, .lean = -0.010 },
    .{ .x = 5.4, .y = 14.0, .width = 0.26, .length = 7.5, .tone = -0.15, .lean = 0.10 },
    .{ .x = 7.0, .y = 14.3, .width = 0.24, .length = 6.8, .tone = -0.13, .lean = 0.10 },
    .{ .x = 11.4, .y = 26.0, .width = 0.25, .length = 8.2, .tone = -0.15, .lean = -0.08 },
    .{ .x = 13.0, .y = 26.4, .width = 0.24, .length = 7.0, .tone = -0.12, .lean = -0.08 },
};

const frontier_marks = [_]Mark{
    .{ .x = 0.6, .y = 2.2, .width = 3.0, .length = 2.0, .tone = -0.15, .rim = 0.09 },
    .{ .x = 4.8, .y = 6.0, .width = 3.2, .length = 1.6, .tone = 0.10, .rim = 0.13 },
    .{ .x = 1.0, .y = 11.3, .width = 2.8, .length = 2.5, .tone = -0.13, .rim = 0.10 },
    .{ .x = 4.6, .y = 15.8, .width = 3.3, .length = 1.8, .tone = -0.16, .rim = 0.08 },
    .{ .x = 0, .y = 4.9, .width = 8.6, .length = 0.20, .tone = -0.17, .lean = 0.014 },
    .{ .x = 0, .y = 9.4, .width = 8.6, .length = 0.18, .tone = -0.13, .lean = -0.010 },
    .{ .x = 0, .y = 14.6, .width = 8.6, .length = 0.20, .tone = -0.17, .lean = 0.010 },
    .{ .x = 0, .y = 18.7, .width = 4.4, .length = 0.18, .tone = -0.15, .lean = -0.016 },
    .{ .x = 4.7, .y = 8.0, .width = 0.25, .length = 6.0, .tone = -0.16, .lean = 0.12 },
    .{ .x = 6.3, .y = 8.3, .width = 0.24, .length = 5.2, .tone = -0.14, .lean = 0.12 },
};

// Distances are metres, for either a two-lane texture or the full road.
// Both wheels follow the same arc. Keep the bright lane dividers off the
// polished tracks, including where the Frontier half-width tile wraps.
fn wheelTrack(x: f32, broad: f32, weave: f32) f32 {
    const lane = @mod(x, road_half * 0.5) - road_half * 0.25;
    return @abs(@abs(lane + broad * 0.49 + weave * 0.065) - 0.83);
}

const mark_strength = 0.32;

fn roadMarks(marks: []const Mark, x: f32, y: f32, repeat: f32, u: f32, v: f32) f32 {
    const ragged = (noise2(u, v, 41, 97, 1971) - 0.5) * 0.30 + (noise2(u, v, 113, 211, 1973) - 0.5) * 0.14;
    const worn = 0.55 + 0.75 * noise2(u, v, 9, 23, 1977);
    var out: f32 = 0;

    for (marks) |mark| {
        const along = @mod(y - mark.y + x * mark.lean + 1, repeat) - 1;

        if (along < -0.3 or along > mark.length + 0.3) continue;

        const rubber = mark.width < 0.4 and mark.length > 3;
        const bend = if (rubber) along * (along - mark.length) * 0.019 else 0;
        const across = x - mark.x - bend - along * (if (mark.length > mark.width) mark.lean else 0);
        const thin = @min(mark.width, mark.length) < 0.4;
        const slack: f32 = if (thin) 0.25 else 1;
        const inside = @min(@min(across, mark.width - across), @min(along, mark.length - along)) + ragged * slack;
        const fill = soft(-0.08, if (thin) 0.12 else 0.75, inside);

        const tread = if (rubber) 0.66 + 0.34 * soft(0.015, 0.04, @abs(@mod(across, 0.083) - 0.0415)) else 1;
        out += fill * mark.tone * worn * tread - mark.rim * fill * (1 - soft(0.10, 0.34, inside));
    }

    return out * mark_strength;
}

const forest_road = 17.2;
const road_half = 8.6;
pub const road_repeat = 20.0;

const Fork = struct { at: f32, lean: f32, length: f32 };

const Crack = struct { x: f32, y: f32, length: f32, drift: f32, width: f32, across: bool = false, forks: [2]Fork };

const frontier_cracks = [_]Crack{
    .{ .x = 1.15, .y = 0.8, .length = 6.2, .drift = 0.55, .width = 1, .forks = .{ .{ .at = 0.34, .lean = 0.62, .length = 1.5 }, .{ .at = 0.66, .lean = -0.44, .length = 1.1 } } },
    .{ .x = 6.7, .y = 3.6, .length = 7.4, .drift = -0.62, .width = 0.95, .forks = .{ .{ .at = 0.28, .lean = -0.7, .length = 1.3 }, .{ .at = 0.58, .lean = 0.52, .length = 1.8 } } },
    .{ .x = 2.6, .y = 9.6, .length = 3.6, .drift = 0.74, .width = 0.8, .forks = .{ .{ .at = 0.45, .lean = -0.58, .length = 0.9 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 0.8, .y = 14.2, .length = 4.8, .drift = -0.42, .width = 0.9, .forks = .{ .{ .at = 0.4, .lean = 0.8, .length = 1.2 }, .{ .at = 0.72, .lean = -0.36, .length = 0.7 } } },
    .{ .x = 7.3, .y = 13.4, .length = 5.4, .drift = 0.48, .width = 0.9, .forks = .{ .{ .at = 0.5, .lean = -0.66, .length = 1.4 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 3.7, .y = 7.4, .length = 2.4, .drift = 0.62, .width = 0.75, .across = true, .forks = .{ .{ .at = 0.42, .lean = 0.72, .length = 0.7 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 3.1, .y = 16.6, .length = 3, .drift = -0.55, .width = 0.85, .across = true, .forks = .{ .{ .at = 0.55, .lean = -0.64, .length = 0.8 }, .{ .at = 0, .lean = 0, .length = 0 } } },
};

const forest_cracks = [_]Crack{
    .{ .x = 2.3, .y = 1.6, .length = 8.4, .drift = 0.7, .width = 1.2, .forks = .{ .{ .at = 0.3, .lean = 0.33, .length = 2.7 }, .{ .at = 0.64, .lean = -0.25, .length = 2.1 } } },
    .{ .x = 6.6, .y = 6.4, .length = 7, .drift = -0.82, .width = 1.1, .forks = .{ .{ .at = 0.38, .lean = -0.35, .length = 2.25 }, .{ .at = 0.7, .lean = 0.28, .length = 1.8 } } },
    .{ .x = 14.6, .y = 4.2, .length = 9.2, .drift = -0.66, .width = 1.2, .forks = .{ .{ .at = 0.26, .lean = 0.31, .length = 2.1 }, .{ .at = 0.6, .lean = -0.34, .length = 3 } } },
    .{ .x = 11.2, .y = 12.8, .length = 6.2, .drift = 0.9, .width = 1, .forks = .{ .{ .at = 0.44, .lean = 0.36, .length = 2.4 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 1.8, .y = 17.2, .length = 7.6, .drift = -0.52, .width = 1.1, .forks = .{ .{ .at = 0.35, .lean = 0.41, .length = 2.55 }, .{ .at = 0.68, .lean = -0.22, .length = 1.5 } } },
    .{ .x = 7.2, .y = 21.4, .length = 8.8, .drift = 0.64, .width = 1.1, .forks = .{ .{ .at = 0.24, .lean = -0.32, .length = 2.4 }, .{ .at = 0.56, .lean = -0.4, .length = 1.95 } } },
    .{ .x = 15.1, .y = 22.6, .length = 6.8, .drift = 0.58, .width = 1.1, .forks = .{ .{ .at = 0.42, .lean = -0.39, .length = 2.85 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 3.4, .y = 30.2, .length = 8, .drift = -0.88, .width = 1.2, .forks = .{ .{ .at = 0.32, .lean = -0.3, .length = 2.1 }, .{ .at = 0.62, .lean = 0.37, .length = 2.55 } } },
    .{ .x = 10.4, .y = 31.6, .length = 7.4, .drift = 0.76, .width = 1, .forks = .{ .{ .at = 0.48, .lean = 0.33, .length = 2.25 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 14.2, .y = 34.4, .length = 6, .drift = -0.6, .width = 1, .forks = .{ .{ .at = 0.36, .lean = -0.36, .length = 1.8 }, .{ .at = 0.7, .lean = 0.24, .length = 1.35 } } },
    .{ .x = 12.9, .y = 10.4, .length = 5, .drift = 0.5, .width = 1, .forks = .{ .{ .at = 0.5, .lean = 0.39, .length = 1.65 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 4.6, .y = 25.4, .length = 5.6, .drift = -0.55, .width = 1, .forks = .{ .{ .at = 0.4, .lean = -0.41, .length = 1.5 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 10.9, .y = 25.2, .length = 4.6, .drift = 0.5, .width = 1, .forks = .{ .{ .at = 0.58, .lean = 0.34, .length = 1.35 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 9.8, .y = 1.2, .length = 6.6, .drift = -0.74, .width = 1, .forks = .{ .{ .at = 0.34, .lean = 0.32, .length = 1.95 }, .{ .at = 0.66, .lean = -0.29, .length = 1.5 } } },
    .{ .x = 5.6, .y = 14.6, .length = 6.4, .drift = 0.68, .width = 1, .forks = .{ .{ .at = 0.46, .lean = -0.33, .length = 2.25 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 12.6, .y = 17.6, .length = 5.6, .drift = -0.5, .width = 0.95, .forks = .{ .{ .at = 0.4, .lean = 0.35, .length = 1.8 }, .{ .at = 0, .lean = 0, .length = 0 } } },
    .{ .x = 6.4, .y = 37.2, .length = 5.2, .drift = 0.7, .width = 0.95, .forks = .{ .{ .at = 0.5, .lean = 0.31, .length = 1.65 }, .{ .at = 0, .lean = 0, .length = 0 } } },
};

fn frontierWear(u: f32, v: f32) f32 {
    const broad = noise2(u, v, 3, 3, 2851) - 0.5;
    const streak = noise2(u + broad * 0.02, v, 53, 3, 2855) - 0.5;
    const track = wheelTrack(u * road_half, broad, streak);
    const polish = 1 - soft(0.10, 0.72, track);
    const worn = 0.80 + 0.20 * noise2(u, v, 2, 3, 2856);
    const fine = noise2(u + broad * 0.02, v, 97, 5, 2857) - 0.5;
    const wide = noise2(u + broad * 0.03, v, 19, 2, 2858) - 0.5;
    const tyre = (1 - soft(0.055, 0.18, track)) * soft(0.45, 0.88, noise2(u, v, 6, 4, 2859));
    const tone = 0.478 + broad * 0.09 + streak * 0.08 + fine * 0.064 + wide * 0.095 - polish * worn * 0.081 - tyre * 0.071;
    const x = u * road_half;
    const y = v * road_repeat;
    const plain = std.math.clamp(tone + roadMarks(&frontier_marks, x, y, road_repeat, u, v), 0.14, 0.58);

    return cracked(&frontier_cracks, x, y, road_repeat, 2001, 0.015, plain);
}

fn cracked(cracks: []const Crack, x: f32, y: f32, repeat: f32, first: u32, half: f32, plain: f32) f32 {
    const cell = [2]f32{ @as(f32, if (repeat > road_repeat) forest_road else road_half) / side, repeat / side };
    const stretch: f32 = if (repeat > road_repeat) 1.9 else 1;
    var mark = plain;

    for (cracks, 0..) |crack, index| {
        const seed = first + @as(u32, @intCast(index)) * 29;
        const along = if (crack.across) x - crack.x else @mod(y - crack.y, repeat);

        if (along < 0 or along > crack.length) continue;

        const across = if (crack.across) @mod(y - crack.y + repeat / 2, repeat) - repeat / 2 else x - crack.x;

        if (@abs(across) > 3) continue;

        const wide = half * crack.width * (if (crack.across) @as(f32, 1.95) else 1);
        const age = along / crack.length;
        const sway: f32 = if (crack.across) 0.5 else if (stretch > 1) 0.55 else 1;
        const spine = across - (age - 0.5) * crack.drift - crackWander(along / stretch, seed) * sway;
        const slope = crack.drift / crack.length + (crackWander((along + 0.04) / stretch, seed) - crackWander(along / stretch, seed)) * sway / 0.04;

        mark = @max(mark, crackTone(crackCell(cell, crack.across, slope), spine, wide, crackOpening(along / stretch, age, seed + 7)));

        for (crack.forks, 0..) |fork, n| {
            const past = along - crack.length * fork.at;

            if (past < 0 or past > fork.length) continue;

            const twig = seed + 11 + @as(u32, @intCast(n)) * 5;
            const kinks = crackKinks(past, stretch, twig) * sway;
            const turn = slope + fork.lean + (crackKinks(past + 0.04, stretch, twig) * sway - kinks) / 0.04;
            const tip = 0.2 + 0.8 * past / fork.length;

            mark = @max(mark, crackTone(crackCell(cell, crack.across, turn), spine - past * fork.lean - kinks, wide * 0.8, crackOpening(past + 0.4, tip, twig + 2)));
        }
    }

    return mark;
}

const crack_deep: f32 = 1;
const crack_fall: f32 = 0.33;
const crack_edge: f32 = 0.9;

fn crackTone(cell: f32, spine: f32, wide: f32, open: f32) f32 {
    const off = @max(0, @abs(spine) / cell - @max(0, wide * open / cell - crack_edge));

    return crack_deep - crack_fall * off - 0.03 * (1 - @min(1, open)) - 0.24 * (1 - soft(0, 0.13, open));
}

fn crackOpening(along: f32, age: f32, seed: u32) f32 {
    return soft(0, 0.08, age) * (1 - soft(0.70, 1, age)) * (0.55 + 0.55 * crackLine(along, 0.47, seed));
}

fn crackCell(cell: [2]f32, across: bool, slope: f32) f32 {
    const thick = if (across) cell[1] else cell[0];
    const run = if (across) cell[0] else cell[1];

    return thick * @sqrt(1 + (slope * run / thick) * (slope * run / thick));
}

fn crackKinks(past: f32, stretch: f32, twig: u32) f32 {
    return ((crackLine(past, 0.62 * stretch, twig) - 0.5) * 0.34 + (crackLine(past, 0.23 * stretch, twig + 1) - 0.5) * 0.16) * soft(0, 0.4, past);
}

fn crackWander(along: f32, seed: u32) f32 {
    return (crackLine(along, 1.45, seed) - 0.5) * 0.62 + (crackLine(along, 0.43, seed + 1) - 0.5) * 0.24 + (crackLine(along, 0.19, seed + 2) - 0.5) * 0.10;
}

fn crackLine(along: f32, step: f32, seed: u32) f32 {
    const at = along / step;
    const cell: u32 = @intFromFloat(at);
    const from = hash(cell, 3, seed);

    return from + (hash(cell + 1, 3, seed) - from) * (at - @as(f32, @floatFromInt(cell)));
}

fn desertSediment(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const sand = fbm(u, v, 13, 4, 811);
    const crust = noise2(u, v, 59, 77, 813);
    return 0.50 + (sand - 0.5) * 0.31 + (crust - 0.5) * 0.20 + grain(ix, iy, 815) * 0.19;
}

fn desertGravel(u: f32, v: f32, ix: usize, iy: usize) f32 {
    // Warp the cells before cutting angular flakes out of them. Some patches
    // expose the fine sediment, others retain larger, sunlit crushed stone.
    const dust = desertSediment(u, v, ix, iy);
    const shift = (noise2(u, v, 71, 65, 818) - 0.5) * 0.008;
    const chips = cellular(u + shift, v - shift * 0.65, 38, 817);
    const seam = chips.d2 - chips.d1;
    const radius = 0.16 + 0.28 * chips.id;
    const facet = @max(@abs(chips.cx + 0.42 * chips.cy), @abs(chips.cy - 0.18 * chips.cx));
    const stone = soft(0.032, 0.14, seam) * (1 - soft(radius * 0.69, radius, facet));
    const chip_tone = 0.48 + (chips.id - 0.56) * 0.42 - chips.cx * 0.17 - chips.cy * 0.23;
    return std.math.lerp(dust * 0.92, chip_tone + (dust - 0.5) * 0.4, stone);
}

const Wear = *const fn (f32, f32) f32;

const Source = union(enum) {
    art: []const u8,
    paint: struct { painter: Painter, gain: f32 = 1, centred: bool = false },
    wear: Wear,
    scan: []const u8,
    late,
};

pub const sources = [slices]Source{
    .{ .paint = .{ .painter = detail } },
    .{ .art = "plaster" },
    .{ .art = "storey" },
    .{ .art = "metal" },
    .{ .art = "wood" },
    .{ .art = "concrete" },
    .{ .art = "shutter" },
    .{ .art = "fabric" },
    .{ .art = "shopglass" },
    .{ .art = "winglass" },
    .{ .art = "plainglass" },
    .{ .art = "woodgrain" },
    .{ .art = "endgrain" },
    .{ .art = "precast" },
    .{ .art = "stone" },
    .{ .art = "paintmetal" },
    .{ .art = "panel" },
    .{ .art = "planks" },
    .{ .art = "adobe" },
    .{ .art = "corrugated" },
    .{ .art = "strata" },
    .{ .art = "snow" },
    .{ .art = "shingle" },
    .{ .art = "canvas" },
    .{ .art = "rock" },
    .{ .art = "cinder" },
    .{ .art = "osb" },
    .{ .art = "rustplate" },
    .{ .art = "barrel" },
    .{ .art = "logs" },
    .{ .art = "stucco" },
    .{ .art = "flagstone" },
    .{ .art = "leaf" },
    .{ .art = "kawara" },
    .{ .art = "pvcell" },
    .{ .art = "netmesh" },
    .{ .art = "cedar" },
    .{ .paint = .{ .painter = asphalt, .centred = true } },
    .{ .paint = .{ .painter = roadWear, .centred = true } },
    .{ .scan = @embedFile("assets/textures/forest_floor.r8") },
    .{ .scan = @embedFile("baked/water_slope.r8") },
    .{ .scan = @embedFile("assets/textures/frontier_asphalt.r8") },
    .{ .scan = @embedFile("assets/textures/frontier_chipseal.r8") },
    .{ .paint = .{ .painter = asphalt, .gain = 2.2 } },
    .{ .paint = .{ .painter = desertSediment } },
    .{ .paint = .{ .painter = desertGravel } },
    .late,
    .{ .scan = @embedFile("assets/textures/forest_asphalt.r8") },
    .{ .wear = highwayWear },
    .{ .wear = frontierWear },
    .{ .art = "pane" },
    .{ .art = "trowelled" },
    .{ .art = "glasshouse" },
    .{ .art = "cliff_columns" },
    .{ .art = "cliff_columns_pale" },
    .{ .art = "cliff_ledges" },
    .{ .art = "cliff_ledges_pale" },
};

pub fn paintWear(l: usize, out: *[side * side]u8) bool {
    if (sources[l] != .wear) return false;

    for (out, 0..) |*pixel, i| {
        const u = (@as(f32, @floatFromInt(i % side)) + 0.5) / side;
        const v = (@as(f32, @floatFromInt(i / side)) + 0.5) / side;

        pixel.* = byte(sources[l].wear(u, v));
    }

    return true;
}

pub fn paint(l: usize, out: *[size * size]u8) void {
    switch (sources[l]) {
        .scan => |bytes| @memcpy(out, bytes[0 .. size * size]),
        .wear => |wear| for (out, 0..) |*pixel, i| {
            pixel.* = byte(wear(coord(i % size), coord(i / size)));
        },
        .paint => |p| {
            var sum: f32 = 0;

            if (p.centred) {
                for (0..size * size) |i| sum += p.painter(coord(i % size), coord(i / size), i % size, i / size);
            }

            const shift = if (p.centred) 0.5 - sum / (size * size) else 0;

            for (out, 0..) |*pixel, i| {
                const value = p.painter(coord(i % size), coord(i / size), i % size, i / size) + shift;

                pixel.* = byte(0.5 + (value - 0.5) * p.gain);
            }
        },
        .art, .late => @memset(out, 128),
    }
}

fn byte(value: f32) u8 {
    return @intFromFloat(std.math.clamp(value, 0, 1) * 255);
}

pub fn key() u64 {
    var h = std.hash.Wyhash.init(side * 131 + slices);

    h.update(std.mem.asBytes(&frontier_cracks));
    h.update(std.mem.asBytes(&forest_cracks));
    h.update(std.mem.asBytes(&[_]f32{ crack_deep, crack_fall, crack_edge }));

    for (sources) |source| {
        for (0..16) |k| {
            const x = (k * 97 + 11) % size;
            const y = (k * 61 + 17) % size;
            const value: f32 = switch (source) {
                .paint => |p| p.painter(coord(x), coord(y), x, y) * p.gain,
                .wear => |wear| wear(coord(x), coord(y)),
                else => 0,
            };

            h.update(std.mem.asBytes(&value));
        }

        if (source == .scan) h.update(source.scan);
    }

    return h.final();
}

pub fn slice(l: usize) usize {
    return l;
}

fn code(l: usize) usize {
    return if (l < 32) l * 2 else (l - 32) * 2 + 1;
}

pub fn alpha(l: u8) u8 {
    if (l >= layers and (l < highway_asphalt_layer or l > highway_paint_layer)) return 255;

    return @intFromFloat(@round(@as(f32, @floatFromInt(code(l))) * 255.0 / 64.0));
}

fn coord(i: usize) f32 {
    return (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(size));
}
