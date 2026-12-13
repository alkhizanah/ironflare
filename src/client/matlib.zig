const std = @import("std");

pub const size: usize = 256;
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
pub const slices: usize = layers + 11;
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

fn band(t: f32, w: f32) f32 {
    const d = @min(t, 1 - t);

    return 1 - std.math.clamp(d / w, 0, 1);
}

fn detail(u: f32, v: f32, ix: usize, iy: usize) f32 {
    _ = ix;
    _ = iy;

    return 0.5 + (fbm(u, v, 3, 4, 11) - 0.5) * 0.7;
}

fn crackLine(u: f32, v: f32, n: u32, seed: u32, w: f32) f32 {
    const c = cellular(u, v, n, seed);

    return 1 - soft(0, w, c.d2 - c.d1);
}

fn streaks(u: f32, v: f32, seed: u32) f32 {
    const line = noise2(u, v, 24, 1, seed);
    const reach = fbm(u, v, 2, 2, seed + 1);

    return std.math.clamp((line - 0.45) * 2, 0, 1) * soft(0.45, 0.7, reach);
}

fn scratches(u: f32, v: f32, seed: u32) f32 {
    const a = noise2(u * 0.7 + v * 0.3, v, 3, 90, seed);
    const b = noise2(u, v * 0.8 + u * 0.4, 90, 3, seed + 1);

    const short = soft(0.62, 0.72, noise(u, v, 24, seed + 2));

    return (soft(0.8, 0.9, a) + soft(0.82, 0.92, b)) * short;
}

fn strands(u: f32, v: f32, ix: usize, iy: usize, seed: u32) f32 {
    const line = noise2(u + v * 0.3, v, 120, 12, seed);
    const pick = hash(@intCast(ix / 6), @intCast(iy / 2), seed + 1);

    return if (pick > 0.93) soft(0.6, 0.75, line) else 0;
}

fn weathered(u: f32, v: f32, ix: usize, iy: usize, seed: u32) f32 {
    const split = noise2(u, v, 3, 140, seed);
    const chip = fbm(u, v, 9, 2, seed + 1);
    var d: f32 = soft(0.78, 0.86, split) * soft(0.55, 0.7, noise(u, v, 6, seed + 2)) * 0.14;

    d += soft(0.7, 0.74, chip) * 0.06;
    d += streaks(u, v, seed + 3) * 0.06;
    d += grain(ix, iy, seed + 4) * 0.03;

    return d;
}

fn fallen(u: f32, v: f32, ix: usize, iy: usize, seed: u32) f32 {
    const mask = fbm(u, v, 3, 3, seed);

    if (mask < 0.7) return 0;

    const y = v * 14;
    const row = @floor(y);
    const fy = y - row;
    const x = u * 5 + @mod(row, 2) * 0.5;
    const fx = x - @floor(x);
    var d: f32 = 0.06 + (hash(@intFromFloat(@mod(@floor(x), 5)), @intFromFloat(row), seed + 1) - 0.5) * 0.06;

    if (fy < 0.12 or fx < 0.05) d += 0.07;

    return d * std.math.clamp((mask - 0.7) * 20, 0, 1) + grain(ix, iy, seed + 2) * 0.01;
}

fn plaster(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 4, 21) - 0.5) * 0.16;

    g += (noise2(u + noise(u, v, 3, 22) * 0.25, v, 6, 3, 23) - 0.5) * 0.08;
    g += grain(ix, iy, 24) * 0.06 + (noise(u, v, 48, 25) - 0.5) * 0.05;
    g -= streaks(u, v, 26) * 0.12;
    g -= crackLine(u, v, 4, 28, 0.015) * soft(0.55, 0.65, fbm(u, v, 3, 2, 29)) * 0.1;

    const patch = cellular(u, v, 3, 30);

    if (patch.id > 0.8) g += soft(0.42, 0.3, patch.d1) * 0.03;

    return g;
}

fn tile(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const rows: f32 = 4;
    const cols: f32 = 3;
    const y = v * rows;
    const row = @floor(y);
    const fy = y - row;
    const x = u * cols + @mod(row, 2) * 0.5;
    const col = @floor(x);
    const fx = x - col;
    const id = hash(@intFromFloat(@mod(col, cols)), @intFromFloat(row), 41);
    var g: f32 = 0.6 - fy * 0.2 + (id - 0.5) * 0.09;

    g -= band(fx, 0.05) * 0.14;
    if (fy > 0.88) g = 0.27 + (fy - 0.88) * 0.8;
    if (fy < 0.06) g += 0.08;
    g += (fbm(u, v, 4, 2, 43) - 0.5) * 0.06 + grain(ix, iy, 45) * 0.02;
    g -= streaks(u, v, 47) * 0.09 * soft(0.35, 0.85, fy);

    return g;
}

fn metal(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const seams: f32 = 4;
    const x = u * seams;
    const fx = x - @floor(x);
    var g: f32 = 0.45 + (fx - 0.5) * 0.06;

    if (fx < 0.04) g = 0.58 else if (fx < 0.08) g = 0.33;
    g += (fbm(u, v, 3, 3, 51) - 0.5) * 0.1 + grain(ix, iy, 53) * 0.04;
    g += (noise2(u, v, 2, 60, 56) - 0.5) * 0.05;
    g -= scratches(u, v, 57) * 0.08;
    g -= streaks(u, v, 58) * 0.12;

    const rust = fbm(u, v, 5, 3, 55);

    if (rust > 0.66) g -= (rust - 0.66) * 0.7;

    return g;
}

fn wood(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const boards: f32 = 5;
    const y = v * boards;
    const row = @floor(y);
    const fy = y - row;
    const id = hash(@intFromFloat(row), 0, 61);
    var g: f32 = 0.5 + (id - 0.5) * 0.12;

    g += (noise2(u, v, 3, 60, 63) - 0.5) * 0.1;
    g += (fbm(u, v, 4, 2, 65) - 0.5) * 0.05 + grain(ix, iy, 67) * 0.02;
    if (fy > 0.9) g = 0.3;
    if (fy < 0.06) g += 0.06;

    g += (noise2(u, v, 2, 90, 68) - 0.5) * 0.08;
    g -= weathered(u, v, ix, iy, 69);

    return g;
}

fn concrete(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 4, 71) - 0.5) * 0.16 + grain(ix, iy, 73) * 0.07;
    const x = u * 2 - @floor(u * 2);
    const y = v * 3 - @floor(v * 3);

    g += (noise(u, v, 32, 74) - 0.5) * 0.06;
    g -= (band(x, 0.01) * 0.1 + band(y, 0.008) * 0.07);
    g -= streaks(u, v, 75) * 0.1;

    if (hash(@intCast(ix), @intCast(iy), 76) > 0.975) g -= 0.12;

    const hx = u * 4 - @floor(u * 4) - 0.5;
    const hy = v * 3 - @floor(v * 3) - 0.5;

    if (hx * hx + hy * hy < 0.0025) g -= 0.15;

    return g;
}

fn shutter(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const y = v * 12;
    const fy = y - @floor(y);

    return 0.41 + (fy - 0.5) * 0.15 - band(fy, 0.08) * 0.08 + (fbm(u, v, 3, 2, 81) - 0.5) * 0.06 + grain(ix, iy, 83) * 0.015;
}

fn fabric(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const weave: f32 = if ((ix / 2 + iy / 2) % 2 == 0) 0.035 else -0.035;
    var g: f32 = 0.52 + weave + (fbm(u, v, 3, 2, 91) - 0.5) * 0.1 + grain(ix, iy, 92) * 0.03;
    const fold = noise2(u + noise(u, v, 2, 93) * 0.3, v, 6, 2, 94);

    g += (fold - 0.5) * 0.12;
    g -= streaks(u, v, 95) * 0.08;

    return g;
}

fn pane(u: f32, v: f32) f32 {
    var g: f32 = 0.46 + (fbm(u, v, 2, 2, 97) - 0.5) * 0.06;
    const dx = (u - 0.16) / 0.14;
    const dy = (v - 0.12) / 0.1;
    const spot = 1 - std.math.clamp(dx * dx + dy * dy, 0, 1);

    g += spot * spot * 0.1;

    return g;
}

fn shopglass(u: f32, v: f32, ix: usize, iy: usize) f32 {
    _ = ix;
    _ = iy;

    const row = @floor(v * 4);
    const fy = v * 4 - row;
    const col = @floor(u * 5);
    const fx = u * 5 - col;
    const id = hash(@intFromFloat(col), @intFromFloat(row), 101);

    if (fy > 0.84) return 0.3;

    if (fx > 0.1 and fx < 0.9 and fy > 0.3 and id > 0.3) return 0.5 + (id - 0.3) * 0.14;

    return pane(u, v) - 0.06;
}

fn winglass(u: f32, v: f32, ix: usize, iy: usize) f32 {
    _ = u;
    _ = ix;
    _ = iy;

    const slat = v * 9 - @floor(v * 9);

    return if (slat > 0.78) 0.48 else 0.6;
}

fn plainglass(u: f32, v: f32, ix: usize, iy: usize) f32 {
    _ = ix;
    _ = iy;

    if (u < 0.12 or u > 0.88) return 0.58 + (noise2(u, v, 9, 1, 111) - 0.5) * 0.06;

    return pane(u, v);
}

fn stone(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 3, 121) - 0.5) * 0.3;

    g += (fbm(u, v, 6, 2, 123) - 0.5) * 0.12;

    const s = hash(@intCast(ix), @intCast(iy), 125);

    if (s > 0.96) g += 0.07 else if (s < 0.03) g -= 0.07;
    g += grain(ix, iy, 127) * 0.04;

    const crack = @abs(fbm(u, v, 3, 3, 129) - 0.5);

    if (crack < 0.008) g -= 0.08 * (1 - crack / 0.008);

    const lichen = fbm(u, v, 4, 3, 131);

    if (lichen > 0.62) g -= (lichen - 0.62) * 0.45;

    return g;
}

fn paintmetal(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 3, 141) - 0.5) * 0.16;

    g += (fbm(u, v, 7, 2, 143) - 0.5) * 0.06 + grain(ix, iy, 145) * 0.025;

    const streak = noise2(u, v, 24, 2, 147);

    g -= std.math.clamp((streak - 0.6) * 0.25, 0, 0.04) * (1.2 - v);

    const chip = fbm(u, v, 8, 3, 149);

    g += soft(0.71, 0.735, chip) * (1 - soft(0.74, 0.765, chip)) * 0.03 - soft(0.74, 0.77, chip) * 0.05;

    return g;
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

fn wash(u: f32, v: f32, seed: u32) f32 {
    return (fbm(u, v, 2, 3, seed) - 0.5) * 0.1 + (fbm(u, v, 6, 2, seed + 3) - 0.5) * 0.04;
}

fn brick(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const rows: f32 = 12;
    const cols: f32 = 4;
    const y = v * rows;
    const row = @floor(y);
    const fy = y - row;
    const x = u * cols + @mod(row, 2) * 0.5;
    const col = @floor(x);
    const fx = x - col;
    const id = hash(@intFromFloat(@mod(col, cols)), @intFromFloat(row), 151);
    const id2 = hash(@intFromFloat(@mod(col, cols)), @intFromFloat(row), 152);
    var g: f32 = 0.56 + (id - 0.5) * 0.16 + (id2 - 0.5) * 0.05;

    g += (noise2(u, v, 24, 48, 153) - 0.5) * 0.10 + grain(ix, iy, 155) * 0.05;
    if (fy > 0.82) g += 0.04 * (1 - (fy - 0.82) / 0.04);
    if (fy < 0.2) g -= (0.2 - fy) * 0.25;

    const mx = @min(fx, 1 - fx) * 4.2;
    const my = @min(fy, 1 - fy) * 1;

    if (mx < 0.05 or my < 0.07) g = 0.34 + grain(ix, iy, 157) * 0.06 + (fbm(u, v, 8, 2, 159) - 0.5) * 0.05;

    return g + wash(u, v, 161);
}

fn planks(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const n: f32 = 6;
    const x = u * n;
    const col = @floor(x);
    const fx = x - col;
    const id = hash(@intFromFloat(@mod(col, n)), 0, 171);
    var g: f32 = 0.52 + (id - 0.5) * 0.14;

    g += (noise2(u, v, 96, 3, 173) - 0.5) * 0.12 + (noise2(u, v, 192, 6, 175) - 0.5) * 0.06;
    g += grain(ix, iy, 177) * 0.03;
    g -= (fbm(u, v, 3, 3, 179) - 0.5) * 0.12;

    const knot = cellular(u, v, 5, 181);

    if (knot.id > 0.8 and knot.d1 < 0.12) g -= (0.12 - knot.d1) * 1.2;

    if (fx < 0.035 or fx > 0.975) g = 0.24 + grain(ix, iy, 183) * 0.04;
    if (fx > 0.04 and fx < 0.1) g -= 0.03;

    const nail = @abs(fx - 0.5) < 0.05 and (@abs(v - 0.1) < 0.008 or @abs(v - 0.9) < 0.008);

    if (nail) g -= 0.12;

    g -= weathered(v, u, ix, iy, 186);

    return g;
}

fn adobe(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.52 + (fbm(u, v, 3, 4, 191) - 0.5) * 0.14;
    const sweep = noise2(u + noise(u, v, 4, 193) * 0.15, v, 3, 18, 195);

    g += (sweep - 0.5) * 0.06 + grain(ix, iy, 197) * 0.035;

    const bare = fbm(u, v, 4, 3, 199) + (noise(u, v, 27, 200) - 0.5) * 0.11;

    if (bare > 0.64) {
        const y = v * 16;
        const row = @floor(y);
        const fy = y - row;
        const x = u * 6 + @mod(row, 2) * 0.5;
        const fx = x - @floor(x);
        const id = hash(@intFromFloat(@mod(@floor(x), 6)), @intFromFloat(row), 201);
        var b: f32 = 0.42 + (id - 0.5) * 0.1;

        if (fy < 0.1 or fx < 0.04) b = 0.33;

        g = std.math.lerp(g, b, std.math.clamp((bare - 0.64) * 14, 0, 1));
    }

    const crack = cellular(u, v, 7, 203);

    if (crack.d2 - crack.d1 < 0.025 and fbm(u, v, 3, 2, 204) > 0.6) g -= 0.07;

    const bump = fbm(u, v, 8, 3, 205);
    const rough = soft(0.45, 0.68, fbm(u, v, 2, 3, 208));

    g += (bump - fbm(u + 0.01, v + 0.01, 8, 3, 205)) * 0.45 * (0.3 + rough * 0.7);
    g += strands(u, v, ix, iy, 206) * 0.06;
    g -= streaks(u, v, 207) * 0.08;

    return g;
}

fn corrugated(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const ribs: f32 = 12;
    const ph = u * ribs * std.math.tau;
    var g: f32 = 0.5 + @sin(ph) * 0.09 + @sin(ph * 2) * 0.02;

    g += (fbm(u, v, 3, 3, 211) - 0.5) * 0.1 + grain(ix, iy, 213) * 0.02;

    const streak = noise2(u, v, 48, 3, 215);

    g -= std.math.clamp(streak - 0.61, 0, 0.35) * 0.22 * (1.1 - v);

    const rust = fbm(u, v, 5, 3, 217);
    const low = 1 - soft(0.0, 0.14, v);

    if (rust > 0.6) g -= (rust - 0.6) * 0.6 * low;
    if (u < 0.015 or u > 0.995) g -= 0.1;

    const fixing = (@abs(v - 0.08) < 0.01 or @abs(v - 0.92) < 0.01) and @mod(u * ribs * 0.5, 1) < 0.08;

    if (fixing) g += 0.08;

    if ((@abs(v - 0.08) < 0.03 or @abs(v - 0.92) < 0.03) and @mod(u * ribs * 0.5, 1) < 0.12) g -= rust * 0.06;

    return g;
}

fn strata(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const warp = (fbm(u, v, 2, 3, 221) - 0.5) * 1.4;
    const y = v * 7 + warp;
    const bed = @floor(y);
    const fy = y - bed;
    const id = hash(@intFromFloat(@mod(bed, 7)), 0, 223);
    var g: f32 = 0.5 + (id - 0.5) * 0.2 + (fy - 0.5) * 0.1;

    g += (noise2(u, v, 32, 5, 225) - 0.5) * 0.07 + grain(ix, iy, 227) * 0.045;
    if (fy < 0.06) g -= 0.12 * (1 - fy / 0.06);

    const jx = u * 9 + (noise2(u, v, 3, 8, 229) - 0.5) * 0.5;
    const joint = @abs(jx - @floor(jx) - 0.5);

    if (joint > 0.485 and hash(@intFromFloat(@mod(@floor(jx), 9)), @intFromFloat(@mod(bed, 7)), 230) > 0.5) g -= 0.08;

    return g + (fbm(u, v, 4, 3, 231) - 0.5) * 0.08;
}

fn snow(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 4, 241) - 0.5) * 0.14;
    const warp = fbm(u, v, 3, 3, 243) * 3;
    const ripple = @sin((v * 9 + warp) * std.math.tau);
    const fine = @sin((v * 31 + warp * 2.3 + u * 2) * std.math.tau);

    g += ripple * 0.025 + fine * 0.01 + grain(ix, iy, 245) * 0.03;
    g += (fbm(u, v, 12, 2, 246) - 0.5) * 0.06;

    if (hash(@intCast(ix), @intCast(iy), 247) > 0.99) g += 0.09;

    return g;
}

fn shingle(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const rows: f32 = 8;
    const y = v * rows;
    const row = @floor(y);
    const fy = y - row;
    const shift = hash(@intFromFloat(row), 0, 251);
    const x = u * 3 + shift;
    const col = @floor(x);
    const fx = x - col;
    const id = hash(@intFromFloat(@mod(col, 3)), @intFromFloat(row), 253);
    var g: f32 = 0.52 + (id - 0.5) * 0.14 + fy * 0.08;

    g += grain(ix, iy, 255) * 0.07 + (fbm(u, v, 6, 2, 257) - 0.5) * 0.06;
    if (fy < 0.12) g -= (0.12 - fy) * 1.6;
    if (fx < 0.03 and fy > 0.12) g = 0.3;

    g -= streaks(u, v, 258) * 0.1;

    return g + wash(u, v, 259);
}

fn canvas(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const weave: f32 = if ((ix + iy) % 2 == 0) 0.018 else -0.018;
    var g: f32 = 0.52 + weave + grain(ix, iy, 261) * 0.02;
    const crease = noise2(u + noise(u, v, 3, 262) * 0.2, v, 5, 5, 263);

    g += (crease - 0.5) * 0.12;

    const stain = fbm(u, v, 3, 3, 265);

    if (stain > 0.62) g -= (stain - 0.62) * 0.4;
    if (@abs(v - 0.5) < 0.012 or @abs(v - 0.535) < 0.004) g -= 0.06;

    return g + (fbm(u, v, 2, 2, 267) - 0.5) * 0.06;
}

fn rock(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const c = cellular(u, v, 6, 271);
    const k = cellular(u, v, 15, 273);
    const dir = c.id * std.math.tau;
    var g: f32 = 0.5 + (c.id - 0.5) * 0.12 + (c.cx * @cos(dir) + c.cy * @sin(dir)) * 0.16;

    g += (k.cx * 0.6 - k.cy) * 0.06;
    g += (fbm(u, v, 4, 3, 275) - 0.5) * 0.1 + grain(ix, iy, 277) * 0.04;

    const edge = c.d2 - c.d1;

    if (edge < 0.06) g -= (0.06 - edge) * 2.2;

    const lichen = fbm(u, v, 5, 3, 279);

    if (lichen > 0.64) g -= (lichen - 0.64) * 0.5;

    return g;
}

fn cinder(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const rows: f32 = 6;
    const cols: f32 = 3;
    const y = v * rows;
    const row = @floor(y);
    const fy = y - row;
    const x = u * cols + @mod(row, 2) * 0.5;
    const col = @floor(x);
    const fx = x - col;
    const id = hash(@intFromFloat(@mod(col, cols)), @intFromFloat(row), 281);
    var g: f32 = 0.54 + (id - 0.5) * 0.08;

    g += grain(ix, iy, 283) * 0.08 + (noise(u, v, 40, 285) - 0.5) * 0.06;
    if (hash(@intCast(ix), @intCast(iy), 287) > 0.97) g -= 0.1;
    if (fy > 0.9) g += 0.03;
    if (fy < 0.12) g -= (0.12 - fy) * 0.4;
    if (fx < 0.02 or fy < 0.04) g = 0.38 + grain(ix, iy, 289) * 0.04;

    return g + wash(u, v, 291);
}

fn osb(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5;
    var k: u32 = 0;

    while (k < 3) : (k += 1) {
        const off = @as(f32, @floatFromInt(k)) * 0.37;
        const cx = @floor(u * 18 + off + noise(u, v, 12, 301 + k) * 1.2);
        const cy = @floor(v * 44 + off * 2 + noise(u, v, 12, 305 + k) * 1.5);
        const id = hash(@intFromFloat(@mod(cx, 18)), @intFromFloat(@mod(cy, 44)), 309 + k);

        g += (id - 0.5) * 0.08;
    }

    g += grain(ix, iy, 313) * 0.03 + (fbm(u, v, 3, 2, 315) - 0.5) * 0.06;
    if (u < 0.01 or v < 0.01) g -= 0.12;

    return g;
}

fn rustplate(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const px = u * 2 - @floor(u * 2);
    const py = v * 2 - @floor(v * 2);
    const id = hash(@intFromFloat(@floor(u * 2)), @intFromFloat(@floor(v * 2)), 321);
    var g: f32 = 0.52 + (id - 0.5) * 0.08 + (fbm(u, v, 3, 3, 323) - 0.5) * 0.1;

    g += grain(ix, iy, 325) * 0.025;

    const rust = fbm(u, v, 6, 4, 327);

    if (rust > 0.6) g -= (rust - 0.6) * 0.3;

    const streak = noise2(u, v, 40, 2, 329);

    g -= std.math.clamp(streak - 0.6, 0, 0.3) * 0.3 * (1 - py);

    const seam = @min(px, 1 - px) < 0.012 or @min(py, 1 - py) < 0.012;

    if (seam) g -= 0.12;

    const rx = @mod(u * 2 * 10, 1);
    const ry = @mod(v * 2 * 10, 1);
    const near_x = @min(px, 1 - px) < 0.05 and @abs(ry - 0.5) < 0.12 and @abs(@min(px, 1 - px) - 0.032) < 0.012;
    const near_y = @min(py, 1 - py) < 0.05 and @abs(rx - 0.5) < 0.12 and @abs(@min(py, 1 - py) - 0.032) < 0.012;

    if (near_x or near_y) g += 0.09;

    return g;
}

fn barrel(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const cols: f32 = 7;
    const rows: f32 = 4;
    const x = u * cols;
    const col = @floor(x);
    const fx = x - col;
    const y = v * rows;
    const row = @floor(y);
    const fy = y - row;
    const id = hash(@intFromFloat(@mod(col, cols)), @intFromFloat(row), 331);
    const cap = @mod(col, 2) == 0;
    const round = @sin(fx * std.math.pi);
    var g: f32 = (if (cap) 0.44 + round * 0.2 else 0.4 + round * 0.08) + (id - 0.5) * 0.12;

    g += fy * 0.06 + grain(ix, iy, 333) * 0.04 + (fbm(u, v, 5, 2, 335) - 0.5) * 0.06;
    if (fy < 0.1) g -= (0.1 - fy) * 1.8;
    if (fx < 0.04 or fx > 0.96) g -= 0.06;

    const lichen = fbm(u, v, 4, 3, 337);

    if (lichen > 0.66) g -= (lichen - 0.66) * 0.4;

    return g;
}

fn logs(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const n: f32 = 5;
    const y = v * n;
    const row = @floor(y);
    const fy = y - row;
    const id = hash(@intFromFloat(@mod(row, n)), 0, 341);
    const round = std.math.pow(f32, @sin(fy * std.math.pi), 0.6);
    var g: f32 = 0.3 + round * 0.3 + (id - 0.5) * 0.1;

    g += (noise2(u, v, 3, 120, 343) - 0.5) * 0.1 + grain(ix, iy, 345) * 0.03;

    const cx = u * 3 + noise2(u, v, 2, 10, 347) * 0.3;
    const check = @abs(fy - 0.35 - hash(@intFromFloat(@mod(@floor(cx), 3)), @intFromFloat(@mod(row, n)), 348) * 0.3);

    if (check < 0.012 and @mod(cx, 1) < 0.7) g -= 0.08;
    if (fy < 0.05 or fy > 0.95) g = 0.2 + grain(ix, iy, 349) * 0.05;

    return g + wash(u, v, 351);
}

fn stucco(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.5 + (fbm(u, v, 2, 3, 361) - 0.5) * 0.12;
    const rough = soft(0.45, 0.68, fbm(u, v, 2, 3, 362));
    const bump = fbm(u, v, 8, 3, 363);
    const lit = bump - fbm(u + 0.01, v + 0.01, 8, 3, 363);

    g += (noise2(u + noise(u, v, 2, 364) * 0.3, v, 4, 2, 365) - 0.5) * 0.06;
    g += ((bump - 0.5) * 0.06 + lit * 0.5) * (0.3 + rough * 0.7);
    g += grain(ix, iy, 367) * 0.035 + (noise(u, v, 64, 369) - 0.5) * 0.02;
    g -= fallen(u, v, ix, iy, 376);
    g -= streaks(u, v, 371) * 0.1;
    g -= crackLine(u, v, 3, 373, 0.012) * soft(0.6, 0.7, fbm(u, v, 2, 2, 374)) * 0.07;

    return g;
}

fn flagstone(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const c = cellular(u, v, 5, 381);
    var g: f32 = 0.54 + (c.id - 0.5) * 0.16 + (fbm(u, v, 6, 3, 383) - 0.5) * 0.08;

    g += grain(ix, iy, 385) * 0.04 + (c.cx - c.cy) * 0.05;

    const edge = c.d2 - c.d1;

    if (edge < 0.08) g = std.math.lerp(0.32 + grain(ix, iy, 387) * 0.05, g, std.math.clamp(edge / 0.08, 0, 1) * std.math.clamp(edge / 0.08, 0, 1));

    return g;
}

fn woodgrain(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const warp = (noise(u, v, 3, 391) - 0.5) * 0.08;
    var g: f32 = 0.5 + (noise2(u, v + warp, 2, 5, 393) - 0.5) * 0.1;

    g += (noise2(u, v + warp, 3, 64, 395) - 0.5) * 0.1 + (noise2(u, v + warp, 6, 160, 397) - 0.5) * 0.05;
    g += grain(ix, iy, 399) * 0.02;

    const knot = cellular(u, v, 4, 401);
    const kx = knot.cx * 0.45;
    const kd = @sqrt(kx * kx + knot.cy * knot.cy);

    if (knot.id > 0.72) g -= (1 - soft(0.02, 0.1, kd)) * 0.14;

    const cy = v * 9 + (noise(u, v, 3, 403) - 0.5) * 0.6;
    const check = @abs(cy - @floor(cy) - 0.5);

    g -= (1 - soft(0.0, 0.012, check)) * soft(0.6, 0.75, noise2(u, v, 6, 9, 405)) * 0.08;

    return g;
}

fn endgrain(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const c = cellular(u, v, 2, 411);
    const r = c.d1 * (1 + (noise(u, v, 6, 413) - 0.5) * 0.15);
    const rings = @sin(r * 90 + c.id * 6);
    var g: f32 = 0.52 + rings * 0.035 - (1 - soft(0.0, 0.18, r)) * 0.08;
    const a = std.math.atan2(c.cy, c.cx);
    const crack = @abs(@sin(a * 1.5 + c.id * 9));

    if (crack < 0.03 and r < 0.3) g -= 0.1;

    g += grain(ix, iy, 415) * 0.03 + (fbm(u, v, 4, 2, 417) - 0.5) * 0.06;
    g = std.math.lerp(g, 0.3 + (fbm(u, v, 8, 3, 419) - 0.5) * 0.14, soft(0.38, 0.44, r));

    return g;
}

fn precast(u: f32, v: f32, ix: usize, iy: usize) f32 {
    var g: f32 = 0.52 + (fbm(u, v, 2, 3, 421) - 0.5) * 0.12 + grain(ix, iy, 423) * 0.06;

    g += (noise(u, v, 48, 425) - 0.5) * 0.05;

    if (hash(@intCast(ix), @intCast(iy), 426) > 0.97) g -= 0.1;

    const fy = v * 2 - @floor(v * 2);
    const fx = u - @floor(u);
    const streak = noise2(u, v, 20, 2, 427);
    const below = 1 - fy;

    g -= soft(0.45, 0.8, streak) * soft(0.3, 1.0, below) * 0.05;

    const bolt = cellular(u, v, 3, 429);

    if (bolt.id > 0.5) g -= (1 - soft(0.0, 0.06, @abs(bolt.cx) * 4)) * soft(-0.3, 0.0, bolt.cy) * (1 - soft(0.0, 0.25, -bolt.cy)) * 0.05;

    if (fy < 0.012 or fx < 0.006) g = 0.3 + grain(ix, iy, 431) * 0.03;
    if (fy > 0.012 and fy < 0.025) g -= 0.04;

    return g;
}

fn blade(c: Cell, extent: f32) f32 {
    const a = c.id * std.math.tau;
    const rx = c.cx * @cos(a) - c.cy * @sin(a);
    const ry = c.cx * @sin(a) + c.cy * @cos(a);
    const r = @sqrt(rx * rx + ry * ry * 2.6) / extent;

    if (r > 1) return -1;

    return (1 - r) * 0.5 + rx / extent * 0.35 - (1 - soft(0, 0.06, @abs(ry))) * 0.12;
}

fn leaf(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const front = cellular(u + 0.37, v + 0.21, 16, 443);
    const back = cellular(u, v, 11, 441);
    const near = blade(front, 0.95);
    const far = blade(back, 1.0);
    var g: f32 = 0.22;

    if (near >= 0) {
        g = 0.48 + near * 0.5 + (front.id - 0.5) * 0.16;
    } else if (far >= 0) {
        g = 0.36 + far * 0.4 + (back.id - 0.5) * 0.14;
    }

    return g + (fbm(u, v, 3, 3, 445) - 0.5) * 0.14 + grain(ix, iy, 447) * 0.03;
}

fn straw(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const bend = noise(u, v, 4, 451) * 0.06;
    var g: f32 = 0.5 + (noise2(u + bend, v, 150, 3, 453) - 0.5) * 0.3;

    g += (noise2(u + bend * 2, v, 60, 2, 455) - 0.5) * 0.14;
    g -= soft(0.75, 0.85, noise2(u * 0.8 + v * 0.6, v, 40, 30, 457)) * 0.1;
    g += (fbm(u, v, 3, 2, 459) - 0.5) * 0.12 + grain(ix, iy, 461) * 0.05;

    return g;
}

fn pvcell(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const x = u * 6;
    const y = v * 10;
    const fx = x - @floor(x);
    const fy = y - @floor(y);
    const id = hash(@intFromFloat(@floor(x)), @intFromFloat(@floor(y)), 471);
    var g: f32 = 0.34 + (id - 0.5) * 0.04 + (fx + fy) * 0.03;

    if (@abs(fx - 0.33) < 0.012 or @abs(fx - 0.66) < 0.012) g = 0.62;
    if (fx < 0.03 or fy < 0.03) g = 0.78;

    return g + grain(ix, iy, 473) * 0.015;
}

fn netmesh(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const a = (u + v) * 8;
    const b = (u - v) * 8;
    const da = @abs(a - @round(a));
    const db = @abs(b - @round(b));
    const cord = @max(1 - soft(0.04, 0.09, da), 1 - soft(0.04, 0.09, db));
    const knot = (1 - soft(0.06, 0.14, da)) * (1 - soft(0.06, 0.14, db));
    var g: f32 = 0.3 + cord * 0.35 + knot * 0.15;

    g += (noise2(a, b, 64, 64, 481) - 0.5) * 0.06 * cord + grain(ix, iy, 483) * 0.03;

    return g;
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

fn needle(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const front = cellular(u + 0.21, v + 0.13, 9, 491);
    const back = cellular(u, v, 6, 493);
    const near = spray(front, 0.85, 495);
    const far = spray(back, 0.95, 497);
    var g: f32 = 0.3;

    if (near >= 0) {
        g = 0.3 + near * 0.45 + (front.id - 0.5) * 0.1;
    } else if (far >= 0) {
        g = 0.26 + far * 0.36 + (back.id - 0.5) * 0.08;
    }

    return g + (fbm(u, v, 2, 3, 499) - 0.5) * 0.14 + grain(ix, iy, 501) * 0.03;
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
    var polish: f32 = 0;
    var dust: f32 = 0;

    for ([_]f32{ 0.125, 0.375, 0.625, 0.875 }, 0..) |lane, l| {
        const seed = 571 + @as(u32, @intCast(l)) * 11;
        const drift = (noise2(0.25, v, 2, 6, seed) - 0.5) * 0.016;
        const centre = lane + drift;

        for ([_]f32{ -0.058, 0.058 }, 0..) |track, k| {
            const s = seed + @as(u32, @intCast(k)) * 3;
            const reach = 0.026 + 0.01 * noise2(0.5, v, 2, 9, s + 1);
            const along = 1 - soft(reach * 0.3, reach, @abs(u - centre - track));
            const strength = 0.7 + 0.3 * noise2(u, v, 3, 7, s + 2);
            const tyres = 0.75 + 0.5 * soft(0.45, 0.7, noise2(u, v, 96, 2, s + 3));

            polish += along * strength * tyres;
        }

        dust += (1 - soft(0.012, 0.032, @abs(u - centre))) * (0.7 + 0.3 * noise2(u, v, 9, 14, seed + 4));
    }

    const edge_reach = 0.045 + 0.04 * noise2(0.5, v, 2, 13, 601);
    const verge = 1 - soft(0.008, edge_reach, @min(u, 1 - u));
    const drifts = verge * (0.55 + 0.45 * noise2(u, v, 22, 9, 607));
    const lengthwise = noise2(u, v, 34, 3, 613) - 0.5;
    const mottle = fbm(u, v, 4, 3, 619) - 0.5;
    const chips = grain(ix, iy, 673);
    const line = 1 - soft(0.005, 0.02, @abs(u - 0.5));

    var seams: f32 = 0;

    for ([_]f32{ 0.248, 0.506, 0.752 }, 0..) |at, i| {
        const seed = 631 + @as(u32, @intCast(i)) * 7;
        const wander = (noise2(0.5, v, 2, 14, seed) - 0.5) * 0.012 + (noise2(0.5, v, 2, 61, seed + 1) - 0.5) * 0.004;
        const present = soft(0.2, 0.32, noise2(0.5, v, 2, 5, seed + 2));

        seams += (1 - soft(0.004, 0.011, @abs(u - at - wander))) * present;
    }

    var sealed: f32 = 0;

    for ([_]f32{ 0.137, 0.452, 0.713, 0.906 }, 0..) |row, i| {
        const seed = 653 + @as(u32, @intCast(i)) * 5;
        const wander = (noise2(u, 0.5, 9, 2, seed) - 0.5) * 0.026 + (noise2(u, 0.5, 41, 2, seed + 1) - 0.5) * 0.006;
        const from = 0.04 + 0.5 * hash(@intCast(i), 3, seed);
        const span = soft(from, from + 0.03, u) * (1 - soft(from + 0.34, from + 0.4, u));

        sealed += (1 - soft(0.0025, 0.0075, @abs(v - row - wander))) * span;
    }

    const web = cellular(u + (noise2(u, v, 7, 7, 691) - 0.5) * 0.03, v, 12, 693);
    const cracks = (1 - soft(0.015, 0.045, web.d2 - web.d1)) * soft(0.55, 0.72, noise2(u, v, 3, 5, 697)) * (1 - line);

    var oil: f32 = 0;

    for ([_]f32{ 0.125, 0.375, 0.625, 0.875 }, 0..) |lane, i| {
        const seed = 701 + @as(u32, @intCast(i)) * 13;
        const drip = soft(0.58, 0.72, fbm(u, v, 12, 3, seed)) * (1 - soft(0.012, 0.03, @abs(u - lane - (noise2(0.5, v, 2, 11, seed + 1) - 0.5) * 0.02)));

        oil += drip * (0.6 + 0.4 * noise2(u, v, 40, 40, seed + 2));
    }

    const edge = (noise2(u, v, 19, 33, 683) - 0.5) * 0.006;
    const first = soft(0.56, 0.566, u + edge) * (1 - soft(0.93, 0.936, u + edge)) * soft(0.21, 0.214, v + edge) * (1 - soft(0.39, 0.394, v + edge));
    const second = soft(0.05, 0.056, u + edge) * (1 - soft(0.44, 0.446, u + edge)) * soft(0.58, 0.584, v + edge) * (1 - soft(0.66, 0.664, v + edge));
    const repair = @max(first, second);
    const flaked = line * soft(0.5, 0.66, noise2(u, v, 160, 260, 711) * 0.7 + noise2(u, v, 16, 30, 709) * 0.45 + grain(ix, iy, 713) * 0.3);

    return 0.5 + mottle * 0.07 + lengthwise * 0.06 + chips * 0.08 + dust * 0.05 * (1 - repair) + drifts * 0.08 -
        polish * 0.2 * (1 - repair) - seams * 0.38 * (1 - line) - sealed * 0.42 - cracks * 0.32 - oil * 0.18 - repair * 0.12 - flaked * 0.6;
}

fn highwayWear(u: f32, v: f32, frontier: bool) f32 {
    const broad = noise2(u, v, 7, 5, 1851) - 0.5;
    const wheels = noise2(u, v, 21, 4, 1852) - 0.5;
    const patch = noise2(u, v, 6, 9, 1853) * 0.77 + noise2(u, v, 31, 54, 1854) * 0.23;
    const repair = soft(0.66, 0.71, patch) * (0.72 + 0.28 * noise2(u, v, 17, 20, 1855));

    const shoulder = (1 - soft(0.007, 0.10, @min(u, 1 - u))) * noise2(u, v, 18, 25, 1861);
    var fracture: f32 = 0;
    var rim: f32 = 0;
    const traces = [_][4]f32{
        // Offset across the road, start, length and drift along the trace.
        .{ 0.16, 0.04, 0.36, 0.122 },
        .{ 0.32, 0.55, 0.27, -0.075 },
        .{ 0.46, 0.20, 0.26, -0.118 },
        .{ 0.62, 0.65, 0.31, 0.133 },
        .{ 0.73, 0.14, 0.35, 0.107 },
        .{ 0.87, 0.40, 0.18, -0.064 },
        .{ 0.89, 0.80, 0.31, -0.112 },
    };
    for (traces, 0..) |trace, index| {
        const seed: u32 = 1901 + @as(u32, @intCast(index)) * 29;
        const along = @mod(v - trace[1], 1);
        if (along >= trace[2]) continue;
        const age = along / trace[2];
        var taper = soft(0, 0.10, age) * (1 - soft(0.78, 1, age));
        if (frontier) {
            const breaks = noise2(0.5, v, 2, 31, seed + 7) * 0.80 + noise2(0.5, v, 2, 103, seed + 8) * 0.20;
            taper *= 0.22 + 0.78 * soft(0.27, 0.55, breaks);
        }
        const drift = (noise2(0.5, v, 2, 17, seed) - 0.5) * 0.054;
        const jagged = (noise2(0.5, v, 2, 92, seed + 1) - 0.5) * 0.016;
        const spine = trace[0] + (age - 0.5) * trace[3] + drift + jagged;
        const width = (0.0027 + noise2(0.5, v, 2, 61, seed + 2) * 0.0033) * (0.52 + taper * 0.48) * (if (frontier) @as(f32, 0.72) else 1);
        const branch = spine + (age - 0.31) * trace[3] * -1.85 + jagged * 0.62;
        const branch_weight = soft(0.30, 0.38, age) * (1 - soft(0.59, 0.68, age));
        const gap = @abs(u - spine);
        const cut = (1 - soft(width * 0.4, width * 1.15, gap)) * taper;
        const split = (1 - soft(width * 0.25, width * 0.79, @abs(u - branch))) * branch_weight * 0.76;
        fracture = @max(fracture, @max(cut, split));
        rim = @max(rim, (1 - soft(width, width * 2.35, gap)) * taper);
    }
    const worn = 0.58 + broad * 0.38 + wheels * 0.24 - repair * 0.14 + shoulder * 0.17;
    if (frontier) return std.math.lerp(worn + (rim - fracture) * 0.060, 0.11, fracture);
    return std.math.lerp(worn + (rim - fracture) * 0.14, 0.025, fracture);
}

pub fn paintHighwayWear(pixels: []u8) void {
    const area = size * size;
    for ([_]usize{ highway_wear_slice, frontier_wear_slice }) |layer| {
        for (pixels[layer * area ..][0..area], 0..) |*pixel, i| {
            const value = highwayWear(coord(i % size), coord(i / size), layer == frontier_wear_slice);
            pixel.* = @intFromFloat(std.math.clamp(value, 0, 1) * 255);
        }
    }
}

fn desertSediment(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const sand = fbm(u, v, 13, 4, 811);
    const crust = noise2(u, v, 59, 77, 813);
    return 0.50 + (sand - 0.5) * 0.31 + (crust - 0.5) * 0.20 + grain(ix, iy, 815) * 0.19;
}

fn desertGravel(u: f32, v: f32, ix: usize, iy: usize) f32 {
    const chips = cellular(u, v, 38, 817);
    const seam = chips.d2 - chips.d1;
    const stone_mask = soft(0.05, 0.19, seam) * soft(0.42, 0.29, chips.d1);
    const chip_tone = 0.61 + (chips.id - 0.5) * 0.31 - chips.cx * 0.13 - chips.cy * 0.28;
    return std.math.lerp(desertSediment(u, v, ix, iy) * 0.86, chip_tone, stone_mask);
}

const frontier_painters = [_]Painter{ asphalt, desertSediment, desertGravel };

pub fn paintFrontier(pixels: []u8) void {
    const area = size * size;
    for (frontier_painters, frontier_proc_road..) |source, layer| {
        const data = pixels[layer * area ..][0..area];
        for (data, 0..) |*pixel, i| {
            const value = source(coord(i % size), coord(i / size), i % size, i / size);
            const gain: f32 = if (layer == frontier_proc_road) 2.2 else 1.0;
            pixel.* = @intFromFloat(std.math.clamp(0.5 + (value - 0.5) * gain, 0, 1) * 255);
        }
    }
}

const painters = [layers]Painter{ detail, plaster, tile, metal, wood, concrete, shutter, fabric, shopglass, winglass, plainglass, woodgrain, endgrain, precast, stone, paintmetal, brick, planks, adobe, corrugated, strata, snow, shingle, canvas, rock, cinder, osb, rustplate, barrel, logs, stucco, flagstone, leaf, straw, pvcell, netmesh, needle, asphalt, roadWear };

const glass = [_]usize{ 8, 9, 10, 34 };

fn weather(g: f32, mean: f32, u: f32, v: f32, ix: usize, iy: usize, l: usize) f32 {
    if (l == 0 or l == asphalt_layer or l == road_wear_layer) return g;

    for (glass) |k| {
        if (k == l) return g;
    }

    const seed: u32 = @intCast(l * 101);
    const stain = fbm(u, v, 2, 3, seed) - 0.5;
    const mottle = fbm(u, v, 7, 2, seed + 7) - 0.5;
    const speck: f32 = if (hash(@intCast(ix), @intCast(iy), seed + 13) > 0.985) -0.1 else 0;

    // Painted joinery, fabric and leaves retain their own authored surface relief.
    const clean: f32 = switch (l) {
        6, 7, 15, 19, 23, 32, 36 => 0.35,
        1, 2, 4, 17, 21, 30 => 0.60,
        else => 1,
    };

    return mean + (g - mean) * (1.0 + 0.17 * clean) + (stain * 0.12 + mottle * 0.06 + grain(ix, iy, seed + 19) * 0.05 + speck) * clean;
}

const centred = [layers]bool{ false, false, false, false, false, false, false, false, false, false, false, true, true, true, false, false, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, false, true, false, true, true };

pub fn paint(pixels: []u8) void {
    @memset(pixels, 128);

    for (0..layers) |l| paintLayer(pixels, l);
}

pub fn paintLayer(pixels: []u8, l: usize) void {
    const n = size * size;
    const step = 8;
    const p = painters[l];
    const layer = pixels[slice(l) * n ..][0..n];
    const values = std.heap.page_allocator.alloc(f32, n) catch return;

    defer std.heap.page_allocator.free(values);

    var mean: f32 = 0;

    for (0..size / step) |sy| {
        for (0..size / step) |sx| mean += p(coord(sx * step), coord(sy * step), sx * step, sy * step);
    }

    mean /= @floatFromInt((size / step) * (size / step));

    var sum: f32 = 0;

    for (0..size) |iy| {
        for (0..size) |ix| {
            const u = coord(ix);
            const v = coord(iy);
            const g = weather(p(u, v, ix, iy), mean, u, v, ix, iy, l);

            values[iy * size + ix] = g;
            sum += g;
        }
    }

    const shift: f32 = if (centred[l]) 0.5 - sum / @as(f32, @floatFromInt(n)) else 0;

    for (values, 0..) |g, i| layer[i] = @intFromFloat(std.math.clamp(g + shift, 0, 1) * 255);
}

pub fn key() u64 {
    var h = std.hash.Wyhash.init(size * 131 + slices * 7 + layers);

    for (0..layers) |l| {
        for (0..16) |k| {
            const ix = (k * 97 + l * 13) % size;
            const iy = (k * 61 + l * 29) % size;
            const u = coord(ix);
            const v = coord(iy);
            const g = weather(painters[l](u, v, ix, iy), 0.5, u, v, ix, iy, l);

            h.update(std.mem.asBytes(&g));
        }

        h.update(std.mem.asBytes(&centred[l]));
    }

    for (frontier_painters) |painter| {
        for (0..16) |k| {
            const x = (k * 61) % size;
            const y = (k * 83) % size;
            const value = painter(coord(x), coord(y), x, y);
            h.update(std.mem.asBytes(&value));
        }
    }

    for ([_]bool{ false, true }) |frontier| {
        for (0..16) |k| {
            const x = (k * 127 + 11) % size;
            const y = (k * 91 + 17) % size;
            const value = highwayWear(coord(x), coord(y), frontier);
            h.update(std.mem.asBytes(&value));
        }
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
