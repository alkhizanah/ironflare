const std = @import("std");
const api = @import("api.zig");
const k = @import("alpine_kit.zig");

const t = api.terrain;
const kit = k.kit;
const K = k.K;
const Builder = api.Builder;
const vec = api.vec;
const mix3 = api.mix3;
const hp = api.half_pi;

const rim: f32 = 40;

pub const def: api.Def = .{
    .name = "Alpine",
    .note = "Ski village, piste and icefall ridge",
    .tint = .{ 200, 214, 230 },
    .ready = true,
    .half = api.arena_half + rim,
    .play = api.arena_half,
    .facet = 2.5,
    .height = height,
    .ground = ground,
    .build = build,
    .spots = api.autoSpots,
    .props = &k.table,
    .layers = true,
    .uv_scale = 64,
    .palette = .{
        .sun_dir = .{ -0.48, 0.68, 0.55 },
        .sun_tint = .{ 1.12, 1.05, 0.96 },
        .grade_tint = .{ 1.01, 1.0, 1.01 },
        .grade_sat = 1.02,
        .fog = 0.00225,
        .fog_color = .{ 0.64, 0.71, 0.78 },
        .amb_sky = .{ 0.82, 0.94, 1.2 },
        .amb_ground = .{ 0.86, 0.9, 1.0 },
        .shade_tint = .{ 0.94, 0.98, 1.05 },
        .zenith = .{ 0.13, 0.28, 0.51 },
        .ao = 0.75,
        .sun_light = .{ 0.88, 0.81, 0.73 },
        .sky_fill = .{ 0.69, 0.75, 0.83 },
        .ground_fill = .{ 0.68, 0.71, 0.76 },
        .haze = 0.68,
        .fog_start = 26,
        .cloud_horizon = 0.215,
        .sky = "alpine_day",
        .sky_sun = 0.66,
        .sky_blend = 0.63,
    },
    .backdrop = .{ 214, 222, 234 },
    .grip = 0.8,
    .scatter = .{ .flowers = 0, .litter = 0, .pebbles = 0.15 },
};

const cell: f32 = 2;
const grid_half: f32 = api.arena_half + rim;
const grid_n: comptime_int = @intFromFloat(grid_half * 2 / cell + 1);

var shade_grid: [grid_n * grid_n]f32 = @splat(0);

const Claim = struct { x: f32, z: f32, r: f32 };

var claims: [1024]Claim = undefined;
var claim_n: usize = 0;

fn claim(x: f32, z: f32, r: f32) void {
    if (claim_n >= claims.len) return;

    claims[claim_n] = .{ .x = x, .z = z, .r = r };
    claim_n += 1;
}

fn open(x: f32, z: f32, r: f32) bool {
    for (claims[0..claim_n]) |c| {
        const dx = c.x - x;
        const dz = c.z - z;

        if (dx * dx + dz * dz < (c.r + r) * (c.r + r)) return false;
    }

    return true;
}

fn splat(x: f32, z: f32, r: f32, strength: f32) void {
    const x0: i32 = @intFromFloat(@floor((x - r + grid_half) / cell));
    const x1: i32 = @intFromFloat(@ceil((x + r + grid_half) / cell));
    const z0: i32 = @intFromFloat(@floor((z - r + grid_half) / cell));
    const z1: i32 = @intFromFloat(@ceil((z + r + grid_half) / cell));
    var j = @max(z0, 0);

    while (j <= @min(z1, grid_n - 1)) : (j += 1) {
        var i = @max(x0, 0);

        while (i <= @min(x1, grid_n - 1)) : (i += 1) {
            const cx = @as(f32, @floatFromInt(i)) * cell - grid_half;
            const cz = @as(f32, @floatFromInt(j)) * cell - grid_half;
            const d = @sqrt((cx - x) * (cx - x) + (cz - z) * (cz - z)) / r;

            if (d >= 1) continue;

            const idx: usize = @intCast(j * grid_n + i);

            shade_grid[idx] = @min(1, shade_grid[idx] + (1 - d) * (1 - d) * strength);
        }
    }
}

fn shadeAt(x: f32, z: f32) f32 {
    const fx = (x + grid_half) / cell;
    const fz = (z + grid_half) / cell;

    if (fx < 0 or fz < 0 or fx >= grid_n - 1 or fz >= grid_n - 1) return 0;

    const i: usize = @intFromFloat(fx);
    const j: usize = @intFromFloat(fz);
    const ux = fx - @as(f32, @floatFromInt(i));
    const uz = fz - @as(f32, @floatFromInt(j));
    const a = std.math.lerp(shade_grid[j * grid_n + i], shade_grid[j * grid_n + i + 1], ux);
    const c = std.math.lerp(shade_grid[(j + 1) * grid_n + i], shade_grid[(j + 1) * grid_n + i + 1], ux);

    return std.math.lerp(a, c, uz);
}

fn segDist(px: f32, pz: f32, s: [4]f32) f32 {
    const dx = s[2] - s[0];
    const dz = s[3] - s[1];
    const l2 = dx * dx + dz * dz;
    const u = std.math.clamp(((px - s[0]) * dx + (pz - s[1]) * dz) / l2, 0, 1);
    const qx = s[0] + dx * u - px;
    const qz = s[1] + dz * u - pz;

    return @sqrt(qx * qx + qz * qz);
}

const street_z: f32 = -55;
const street_end: f32 = api.arena_half - 3;

const trails = [_][4]f32{
    .{ -street_end, street_z, street_end, street_z },
    .{ -60, street_z, -64, -20 },
    .{ -64, -20, -56, 20 },
    .{ -56, 20, -34, 60 },
    .{ -56, 20, -26, 22 },
    .{ 32, -33, 44, -2 },
    .{ 44, -2, 46, 30 },
    .{ 46, 30, 36, 62 },
    .{ -6, street_z, -6, -33 },
    .{ 32, street_z, 32, -33 },
};

fn trailDist(x: f32, z: f32) f32 {
    const wx = x + @sin(z * 0.08) * 1.8;
    const wz = z + @sin(x * 0.07) * 1.8;
    var best: f32 = 1000;

    for (trails) |s| best = @min(best, segDist(wx, wz, s));

    return best;
}

fn pisteX(z: f32) f32 {
    return 20 + 8 * @sin(z * 0.035);
}

fn pisteDist(x: f32, z: f32) f32 {
    const along = t.smooth(-34, -22, z);

    return @abs(x - pisteX(z)) + (1 - along) * 60;
}

fn cliffX(z: f32) f32 {
    return -def.play - 4 + 3 * @sin(z * 0.05) + 2 * @sin(z * 0.13 + 1);
}

const mounds = [_][4]f32{
    .{ -6, -4, 7, 2.2 }, .{ 12, 5, 6, 1.8 }, .{ 30, -6, 7, 2.4 }, .{ 48, 4, 6, 2 },
};

fn moundAt(x: f32, z: f32) f32 {
    var h: f32 = 0;

    for (mounds) |m| {
        const dx = x - (pisteX(m[0]) + m[1]);
        const dz = (z - m[0]) * 0.7;
        const d = @sqrt(dx * dx + dz * dz);

        h = @max(h, m[3] * (1 - t.smooth(0, m[2], d)));
    }

    return h;
}

fn villageMask(x: f32, z: f32) f32 {
    const dx = @max(-def.play - 1 - x, x - def.play - 1, 0);
    const dz = @max(-def.play - 7 - z, z + 12, 0);

    return 1 - t.smooth(0, 14, @sqrt(dx * dx + dz * dz));
}

const pond = [3]f32{ 56, -6, 12 };

fn pondDist(x: f32, z: f32) f32 {
    return @sqrt((x - pond[0]) * (x - pond[0]) + (z - pond[1]) * (z - pond[1])) - pond[2];
}

fn rise(x: f32, z: f32) f32 {
    return 6 * t.smooth(-14, def.play - 3, z) * (1 - 0.45 * t.smooth(30, def.play, x));
}

fn rimEdge(x: f32, z: f32) f32 {
    return @max(@abs(x), @abs(z)) + (t.fbm(x * 0.02 + 5, z * 0.02 - 3) - 0.45) * 12;
}

fn mountains(x: f32, z: f32) f32 {
    const e = rimEdge(x, z);
    const m = t.smooth(def.play + 1, def.half - 6, e);

    if (m <= 0) return 0;

    const ridged = 1 - @abs(2 * t.fbm(x * 0.008 + 9, z * 0.008 + 2) - 1);
    const crags = 1 - @abs(2 * t.fbm(x * 0.03 - 4, z * 0.03 + 6) - 1);
    const shoulder = t.smooth(0, 0.35, m) * 10;

    const original = shoulder + m * m * (30 + 80 * ridged * ridged) + m * crags * 12;
    // Two low passes break the ring of high ground outside the arena. The
    // opposite flanks retain their divided crags and the western icefall.
    const east_pass = t.smooth(57, 102, x) * (1 - t.smooth(18, 84, @abs(z + 49)));
    const north_pass = t.smooth(65, 104, z) * (1 - t.smooth(9, 67, @abs(x - 10)));
    const ravine = t.smooth(0.28, 0.70, crags) * (0.17 + 0.13 * ridged);
    const outside = t.smooth(def.play + 14, def.play + 34, @max(@abs(x), @abs(z)));
    return original * (1 - outside * @min(0.86, 0.13 + 0.61 * @max(east_pass, north_pass) + ravine));
}

fn height(x: f32, z: f32) f32 {
    const n1 = t.fbm(x * 0.018 + 3, z * 0.018 - 7);
    const n2 = t.fbm(x * 0.06, z * 0.06);
    const groom = 1 - t.smooth(18, 34, pisteDist(x, z));
    const bumps = ((n1 - 0.45) * 3.5 + (n2 - 0.45) * 1.2) * (1 - 0.8 * groom) * (1 - 0.7 * (1 - t.smooth(2, 7, trailDist(x, z))));
    var h = rise(x, z) + bumps + moundAt(x, z);
    const cx = cliffX(z);
    const west = t.smooth(cx + 2.5, cx - 2.5, x);

    h += west * (15 + 7 * n1);
    h += t.smooth(-30, -70, x) * (1 - west) * 4 * n2;

    const vm = villageMask(x, z);

    h = h * (1 - vm) + (0.6 + (n2 - 0.45) * 0.5) * vm;

    const pd = pondDist(x, z);

    if (pd < 6) h = std.math.lerp(h, 0.12, 1 - t.smooth(-2, 6, pd));

    return h + mountains(x, z);
}

const cirque = @embedFile("alpine_cirque.rgb");

// Project the painted face by elevation and distance around the cirque. Sampling
// happens while baking the existing ground colour image at map load.
fn cliffFace(x: f32, z: f32, h: f32) [3]f32 {
    const size = 96;
    const u = @mod(std.math.atan2(z, x) * (9.0 / std.math.tau) * size + h * 0.15, size);
    const v = @mod(-h * 1.65 + 0.084 * (x + z), size);
    const i: usize = @intFromFloat(u);
    const j: usize = @intFromFloat(v);
    const fx = u - @as(f32, @floatFromInt(i));
    const fy = v - @as(f32, @floatFromInt(j));
    const top_offset = (j % size) * size;
    const next = ((j + 1) % size) * size;
    const left = i % size;
    const right = (i + 1) % size;
    var rgb: [3]f32 = undefined;
    for (0..3) |channel| {
        const a: f32 = @floatFromInt(cirque[3 * (top_offset + left) + channel]);
        const b: f32 = @floatFromInt(cirque[3 * (top_offset + right) + channel]);
        const c: f32 = @floatFromInt(cirque[3 * (next + left) + channel]);
        const d: f32 = @floatFromInt(cirque[3 * (next + right) + channel]);
        rgb[channel] = std.math.lerp(std.math.lerp(a, b, fx), std.math.lerp(c, d, fx), fy);
    }
    return rgb;
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);
    const vary = 0.95 + t.fbm(x * 0.11, z * 0.11) * 0.1;
    const drift = t.fbm(x * 0.022 + 4, z * 0.022);
    const wind = t.fbm(x * 0.052 + z * 0.019, z * 0.15 - drift * 4.0);
    const powder = mix3(.{ 181, 201, 215 }, .{ 220, 226, 226 }, t.smooth(0.24, 0.72, drift));
    var c = mix3(powder, .{ 229, 230, 225 }, t.smooth(0.50, 0.73, wind) * 0.58);

    const pd = pisteDist(x, z);
    const lane = 1 - t.smooth(13, 19, pd + wind * 2);
    const traverse = x - pisteX(z);
    const cord = 0.5 + 0.5 * @cos(traverse * 4.2);
    const piste_snow = mix3(.{ 183, 202, 212 }, .{ 209, 218, 222 }, wind * 0.7 + cord * 0.3);
    c = mix3(c, piste_snow, lane);

    const td = trailDist(x, z);
    const street = 1 - t.smooth(1.5, 4, td + (wind - 0.5) * 1.8);
    const rut = t.fbm(x * 0.32, z * 0.51);
    c = mix3(c, mix3(.{ 149, 169, 179 }, .{ 204, 214, 218 }, rut), street * 0.82);

    // The plough works along the straight village street. Fresh snow collects in
    // its windrows and survives between the main wheel paths, exposing damp grit.
    const lateral = @abs(z - street_z + 0.48 * @sin(x * 0.095) + 0.20 * @sin(x * 0.31));
    const edge = lateral + (drift - 0.5) * 2.8 + (rut - 0.5) * 0.82;
    const carriageway = 1 - t.smooth(3.3, 4.9, edge);
    const track = 1 - t.smooth(0.18, 0.85, @abs(lateral - 2.05));
    const grit = mix3(.{ 101, 109, 110 }, .{ 151, 147, 133 }, t.smooth(0.27, 0.69, rut));
    const crust = t.smooth(0.32, 0.61, wind + (1 - track) * 0.14 - track * 0.27);
    c = mix3(c, mix3(grit, .{ 185, 201, 207 }, crust * 0.87), carriageway);
    const bank = t.smooth(3.7, 4.8, edge) * (1 - t.smooth(4.8, 6.35, edge));
    c = mix3(c, .{ 221, 228, 227 }, bank);
    c = mix3(c, .{ 159, 180, 192 }, bank * t.smooth(4.8, 5.52, edge) * 0.60);

    const sq = @sqrt((x - 8) * (x - 8) + (z - street_z - 12) * (z - street_z - 12));
    const plaza = 1 - t.smooth(8, 10.5, sq);
    const sx = @mod(x + 400, 2.6);
    const sz = @mod(z + 400 + @floor((x + 400) / 2.6) * 1.1, 2.0);
    const joint = @min(@min(sx, 2.6 - sx), @min(sz, 2.0 - sz)) < 0.22;
    const flag = mix3(.{ 168, 164, 166 }, .{ 146, 144, 150 }, t.smooth(0.3, 0.7, t.fbm(@floor((x + 400) / 2.6) * 3.1, @floor((z + 400) / 2.0) * 2.3)));
    const dust = t.smooth(0.45, 0.72, t.fbm(x * 0.3 + 7, z * 0.3 - 3));

    c = mix3(c, if (joint) mix3(flag, .{ 226, 230, 238 }, 0.6) else flag, plaza * (1 - dust * 0.8));

    const under = shadeAt(x, z);

    c = mix3(c, .{ 182, 186, 192 }, t.smooth(0.25, 0.7, under) * (1 - street) * 0.6);

    // Tilt the height bands across the cliffs to pick out the exposed rock layers.
    const bed = h * 0.085 + x * 0.052 - z * 0.076 + drift * 1.5;
    const band = t.fbm(x * 0.035 + z * 0.019, bed);
    const grain = t.fbm(x * 0.16 + h * 0.044, z * 0.18);
    const cleavage = 1 - t.smooth(0.06, 0.28, @abs(@sin(bed + 1.7 * band)));
    var rock = mix3(.{ 86, 94, 99 }, .{ 149, 143, 129 }, t.smooth(0.27, 0.70, band));
    rock = mix3(rock, .{ 168, 158, 139 }, cleavage * (0.22 + 0.24 * grain));
    const peak = t.smooth(def.play + 2, def.half - 14, rimEdge(x, z));
    const chute = t.fbm(x * 0.14 + z * 0.025, z * 0.09 - h * 0.019);
    const ledge = t.smooth(0.36, 0.68, chute + 0.17 * n.z - 0.11 * n.x);
    const exposure = slope + (band - 0.48) * 0.24 - ledge * (0.10 + 0.11 * peak);
    const bare = t.smooth(0.20, 0.47, exposure);
    const scree = t.smooth(0.14, 0.30, exposure) * t.smooth(0.38, 0.64, grain);
    c = mix3(c, .{ 156, 164, 163 }, scree * 0.68);
    c = mix3(c, rock, bare);
    // The painted face includes its own snow ledges. Let its elevation
    // projection carry both snow and stone so the overhead cover masks don't
    // drag pale streaks from the base to the top of the cliff.
    const face = @max(peak * t.smooth(0.12, 0.43, slope), t.smooth(0.44, 0.74, slope) * 0.85);
    if (face > 0) {
        const bedding = h * 0.32 + x * 0.054 - z * 0.061 + 2.25 * band;
        const ledges = t.smooth(0.32, 0.87, @sin(bedding)) * t.smooth(0.27, 0.67, band);
        const scoured = t.smooth(0.34, 0.75, chute + slope * 0.35);
        const gneiss = mix3(rock, cliffFace(x, z, h), 0.46);
        // Snow hangs on broken ledges. Exposed chutes cut across them so
        // neither the snow nor the rock becomes a vertical painted stripe.
        const layered = mix3(gneiss, .{ 204, 215, 220 }, ledges * (0.86 - 0.58 * scoured));
        c = mix3(c, layered, face * 0.91);
    }

    const pdist = pondDist(x, z);
    const depth = 1 - t.smooth(-8.5, -0.6, pdist);
    const ice = mix3(.{ 133, 178, 186 }, .{ 67, 123, 142 }, depth * (0.74 + 0.26 * wind));
    // Intersecting freeze fractures wind around opaque rafts of shore ice.
    const qx = x - pond[0];
    const qz = z - pond[1];
    const kink = @abs(qz + 1.8) * 0.23 + @sin(qz * 0.56) * 0.18;
    const fracture = @min(@abs(qx - kink - 2.2), @abs(qz - qx * 0.37 - 0.8));
    const seam = 1 - t.smooth(0.07, 0.35, fracture);
    const floe = t.smooth(0.40, 0.66, rut - depth * 0.14);
    var lakec = mix3(ice, .{ 186, 209, 214 }, floe * 0.71);
    lakec = mix3(lakec, .{ 208, 227, 228 }, seam * 0.77);
    const shore = pdist + (wind - 0.5) * 2.5;
    c = mix3(c, lakec, 1 - t.smooth(-1.3, 0.48, shore));
    c = mix3(c, .{ 222, 229, 229 }, (1 - t.smooth(0.24, 1.7, @abs(shore - 0.65))) * 0.65);

    const ao = 1 - 0.36 * under;

    return api.shade(c, vary * ao + n.x * 0.04 - n.z * 0.03);
}

fn bld(e: K) api.Building {
    for (k.buildings) |b| {
        if (b.kind == kit.of(e)) return b;
    }

    return k.buildings[0];
}

fn house(b: *Builder, e: K, x: f32, z: f32, yaw: f32) f32 {
    const info = bld(e);
    const r = @max(info.w, info.d) * 0.5;

    claim(x, z, r + 1);

    return api.building(b, info, x, z, yaw);
}

fn put(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(kit.of(e), x, z, yaw, s);
}

fn sink(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32, d: f32) void {
    b.putAt(kit.of(e), vec(x, t.height(x, z) - d, z), yaw, s);
}

fn bedrock(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.putAt(kit.of(e), vec(x, api.world.lowest(x, z, s * 0.9), z), yaw, s);
}

fn row(b: *Builder, e: K, x0: f32, z0: f32, x1: f32, z1: f32, step: f32, s: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: usize = @intFromFloat(@max(1, @round(len / step)));
    const yaw = std.math.atan2(dx, dz) + hp;
    var i: usize = 0;

    while (i <= n) : (i += 1) {
        const u = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));

        put(b, e, x0 + dx * u, z0 + dz * u, yaw, s);
    }
}

fn group(b: *Builder, x: f32, z: f32, yaw: f32, items: []const [5]f32) void {
    const c = @cos(yaw);
    const s = @sin(yaw);

    for (items) |q| {
        const e: K = @enumFromInt(@as(u8, @intFromFloat(q[0])));
        const wx = x + q[1] * c + q[2] * s;
        const wz = z - q[1] * s + q[2] * c;

        put(b, e, wx, wz, yaw + q[3], q[4]);
    }
}

fn ki(e: K) f32 {
    return @floatFromInt(@intFromEnum(e));
}

fn woodpile(b: *Builder, x: f32, z: f32, yaw: f32) void {
    group(b, x, z, yaw, &.{
        .{ ki(.cordwood), 0, 0, 0, 1.3 },
        .{ ki(.cordwood), 2.3, 0.1, 0.05, 1.25 },
        .{ ki(.logs), 1.2, 1.6, hp + 0.2, 1.3 },
    });
}

fn village(b: *Builder) void {
    const north = [_]struct { e: K, x: f32 }{
        .{ .e = .barn, .x = -62 }, .{ .e = .refuge, .x = -36 }, .{ .e = .chalet, .x = 42 }, .{ .e = .aframe, .x = 64 },
    };
    const south = [_]struct { e: K, x: f32 }{
        .{ .e = .logcabin, .x = -64 }, .{ .e = .washhouse, .x = -46 }, .{ .e = .chalet, .x = -24 }, .{ .e = .chalet, .x = 12 }, .{ .e = .cabin, .x = 40 }, .{ .e = .refuge, .x = 62 },
    };

    for (north) |h| {
        const info = bld(h.e);

        _ = house(b, h.e, h.x, street_z + 6 + info.d * 0.5 + 1, std.math.pi);
    }

    for (south) |h| {
        const info = bld(h.e);

        _ = house(b, h.e, h.x, street_z - 6 - info.d * 0.5 - 1, 0);
    }

    _ = house(b, .base, -18, -19, std.math.pi);

    woodpile(b, -56.5, street_z + 7.5, 0);
    woodpile(b, 34.5, street_z - 8.6, std.math.pi);
    put(b, .trough, -66, street_z + 7.4, hp, 1.3);
    put(b, .drum, -43, street_z - 7.6, 0, 1.2);
    put(b, .skis, -31.8, street_z - 7.8, 0.1, 1.2);
    put(b, .skirack, 49, street_z + 7.6, 0, 1.25);
    put(b, .toboggan, 68.5, street_z - 7.8, 0.4, 1.2);

    const sq_x: f32 = 8;
    const sq_z: f32 = street_z + 12;

    claim(sq_x, sq_z, 9);
    put(b, .firepit, sq_x, sq_z, 0, 1.5);
    put(b, .bench, sq_x + 0.4, sq_z + 3.8, std.math.pi + 0.15, 1.2);
    put(b, .bench, sq_x - 3.6, sq_z - 0.6, hp - 0.2, 1.2);
    put(b, .bench, sq_x + 3.4, sq_z - 1.8, -hp + 0.35, 1.2);
    put(b, .picnic, sq_x - 6.5, sq_z + 5, 0.3, 1);
    put(b, .boards, sq_x + 7, sq_z + 4.5, -0.4, 1.25);
    put(b, .skirack, sq_x + 8, sq_z + 1.6, -hp, 1.25);
    put(b, .wayfinder, sq_x + 5, sq_z - 6.5, hp, 1.25);
    put(b, .spruce, sq_x - 9, sq_z + 9, 0.6, 1.9);
    put(b, .spruce, sq_x + 10.5, sq_z + 8, 2.1, 1.5);

    group(b, -18, -30.5, 0, &.{
        .{ ki(.skirack), -5.5, 0, 0, 1.25 },
        .{ ki(.skirack), -3.2, 0, 0, 1.25 },
        .{ ki(.boards), 5.2, 0.3, 0, 1.25 },
        .{ ki(.akja), 7.4, -1.6, 0.25, 1.3 },
    });

    put(b, .flood, -6, -27, 0, 1.4);
    put(b, .tow, -2, -11, 0, 1.3);
    put(b, .tow, -2, 27, std.math.pi, 1.3);
}

fn lake(b: *Builder) void {
    const lx = pond[0];
    const lz = pond[1];
    const r = pond[2];

    _ = house(b, .aframe, lx + 5, lz - r - 9, 0);

    group(b, lx + 11, lz + r + 3, -0.6, &.{
        .{ ki(.firepit), 0, 0, 0, 1.4 },
        .{ ki(.bench), 0, 3.4, std.math.pi, 1.2 },
        .{ ki(.bench), -3.2, -0.6, hp, 1.2 },
        .{ ki(.cordwood), 3.6, 2, hp, 1.3 },
    });

    put(b, .bench, lx - 4, lz - r - 1.8, 0.1, 1.2);
    put(b, .sled, lx - 7.5, lz - r - 3.2, 0.8, 1.2);
    put(b, .toboggan, lx + 13.5, lz - 2, 1.1, 1.2);
    put(b, .skis, lx - 1.5, lz + r + 2.4, 0.4, 1.2);

    for ([_][3]f32{ .{ 0.6, 3.2, 2.2 }, .{ 4.1, 3.4, 2.4 } }) |q| {
        const x = lx + @cos(q[0]) * (r + q[1]);
        const z = lz + @sin(q[0]) * (r + q[1]);

        sink(b, .boulders, x, z, q[0] * 3, q[2], 0.25);
    }

    claim(lx, lz, r + 2);
}

fn lift(b: *Builder) void {
    const lx: f32 = -18;
    const z0: f32 = 2;
    const z1: f32 = 50;
    const top_z: f32 = def.play - 11;
    const n: usize = 4;
    var tops: [n + 2]api.Vec3 = undefined;
    const base_y = t.height(lx, -19) + 9.5;
    const top_y = t.height(lx, top_z + 2) + 10.5;

    tops[0] = vec(lx, base_y, -13);
    tops[n + 1] = vec(lx, top_y, top_z - 6);

    var i: usize = 0;

    while (i < n) : (i += 1) {
        const z = z0 + (z1 - z0) * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n - 1));
        const y = world_lowest(lx, z);

        b.putAt(kit.of(.pylon), vec(lx, y, z), 0, 1.3);
        api.box(b, lx - 0.7, y - 1, z - 0.7, lx + 0.7, y + 12.4, z + 0.7);
        tops[i + 1] = vec(lx, y + 12.0, z);
    }

    i = 0;

    while (i < n + 1) : (i += 1) {
        const a = tops[i];
        const c = tops[i + 1];
        const len = c.z - a.z;
        const pieces: usize = @intFromFloat(@max(1, @round(len / 14)));
        const s = len / @as(f32, @floatFromInt(pieces)) / 12;
        var p: usize = 0;

        while (p < pieces) : (p += 1) {
            const u = (@as(f32, @floatFromInt(p)) + 0.5) / @as(f32, @floatFromInt(pieces));
            const y = std.math.lerp(a.y, c.y, u) - 0.25;

            b.putAt(kit.of(.rope), vec(lx, y, std.math.lerp(a.z, c.z, u)), 0, s);

            if (p % 2 == 0) {
                const side: f32 = if ((i + p) % 4 == 0) -1.9 else 1.9;

                b.putAt(kit.of(.chair), vec(lx + side, y - 3.9, std.math.lerp(a.z, c.z, u)), if (side < 0) std.math.pi else 0, 1);
            }
        }
    }

    _ = house(b, .top, lx, top_z, 0);
}

fn world_lowest(x: f32, z: f32) f32 {
    return api.world.lowest(x, z, 1.2) + 0.4;
}

fn piste(b: *Builder) void {
    for (mounds, 0..) |m, mi| {
        const mx = pisteX(m[0]) + m[1];

        claim(mx, m[0], m[2] * 0.6);

        if (mi % 2 == 0) put(b, .gate, mx, m[0] - m[2] * 0.4, 0, 1.2);
    }

    var z: f32 = 30;
    var i: usize = 0;

    while (z < def.play - 10) : (z += 13) {
        const px = pisteX(z) + (if (i % 2 == 0) @as(f32, -6) else 6);

        put(b, .gate, px, z, 0, 1.2);
        i += 1;
    }

    put(b, .cannon, pisteX(36) + 22, 36, hp + 0.5, 1.15);
    put(b, .cannon, pisteX(-12) - 22, -12, -hp - 0.5, 1.15);

    const forts = [_][3]f32{ .{ -16, 8, 0 }, .{ 20, 10, 1 }, .{ 56, -8, 2 } };

    for (forts) |f| {
        const pz = f[0];
        const px = pisteX(pz) + f[1];

        claim(px, pz, 4);

        switch (@as(usize, @intFromFloat(f[2]))) {
            0 => group(b, px, pz, 0.2, &.{
                .{ ki(.fort), 0, 0, 0, 1.5 },
                .{ ki(.fort), 3, 1.2, -0.7, 1.4 },
                .{ ki(.akja), -2.6, -2, 0.3, 1.3 },
            }),
            1 => group(b, px, pz, -0.3, &.{
                .{ ki(.logs), -1.5, 0, 0, 1.5 },
                .{ ki(.logs), 0.8, 0.3, 0.1, 1.5 },
                .{ ki(.drum), 3, -1.4, 0, 1.2 },
                .{ ki(.drum), 3.3, 0.6, 0, 1.2 },
            }),
            else => group(b, px, pz, 0.6, &.{
                .{ ki(.fort), 0, 0, 0, 1.6 },
                .{ ki(.exploder), 4.4, -1.6, 0, 1.25 },
                .{ ki(.probe), -2.2, 2.4, 0, 1.2 },
            }),
        }
    }

    const mid_z: f32 = 18;
    const mid_x = pisteX(mid_z) + 32;

    _ = house(b, .patrol, mid_x, mid_z, -hp);
    _ = house(b, .starthut, pisteX(def.play - 14) + 8, def.play - 14, std.math.pi);
    group(b, mid_x, mid_z, 0, &.{
        .{ ki(.flood), -5, -6, 0, 1.4 },
        .{ ki(.drum), -4, 0, 0, 1.2 },
        .{ ki(.akja), -3.5, -3, 0, 1.3 },
    });

    row(b, .net, pisteX(40) + 24, 40, pisteX(45) + 24.5, 45.5, 2.2, 1.2);
}

fn summit(b: *Builder) void {
    const z = def.play - 12;

    put(b, .mast, 6, z + 2, 0, 1.4);
    put(b, .cairn, -2, z + 6, 0.4, 1.7);
    put(b, .cairn, 30, z + 8, 2.2, 1.5);
    sink(b, .outcrop, 4, z - 5, 0.8, 3.4, 1.0);
    sink(b, .outcrop, 10, z - 1, 2.7, 2.2, 0.6);
    sink(b, .boulders, 1, z - 2, 1.4, 2.2, 0.2);
}

fn westRidge(b: *Builder) void {
    const falls_z = [_]f32{ -4, 22, 44 };

    for (falls_z, 0..) |z, i| {
        const cx = cliffX(z);

        b.putAt(kit.of(.falls), vec(cx + 1.2, t.height(cx + 6, z) - 0.6, z), -hp, 2.6 + @as(f32, @floatFromInt(i)) * 0.25);
        bedrock(b, .outcrop, cx + 1.5, z + 6.5, b.rng.range(0, 6), 3.6);
        bedrock(b, .outcrop, cx + 1, z - 6, b.rng.range(0, 6), 2.8);
        sink(b, .slab, cx + 7, z + 2, b.rng.range(0, 6), 1.6, 0.4);
    }

    _ = house(b, .logcabin, -60, 4, hp);
    _ = house(b, .barn, -48, 30, 0);
    _ = house(b, .lookout, -58, 54, 0);
    woodpile(b, -54, 3, hp);
    put(b, .trough, -53.5, 31, 0, 1.3);
    group(b, -62, 40, 0, &.{
        .{ ki(.firepit), 0, 0, 0, 1.3 },
        .{ ki(.bench), 0, 3.4, std.math.pi, 1.2 },
        .{ ki(.bench), 3.3, 0.4, -hp, 1.2 },
    });
}

fn forestDensity(x: f32, z: f32) f32 {
    const e = rimEdge(x, z);

    if (e > def.play + 9 or api.arenaEdge(x, z) > def.play + 10) return 0;

    const n = t.normal(x, z);

    if (1 - n.y > 0.42) return 0;

    if (pisteDist(x, z) < 24) return 0;

    if (@abs(x + 18) < 6 and z > -26 and z < def.play) return 0;

    if (trailDist(x, z) < 5) return 0;

    if (villageMask(x, z) > 0.3 and z > street_z - 15) return 0;

    if (pondDist(x, z) < 7) return 0;

    const patch = t.smooth(0.42, 0.6, t.fbm(x * 0.025 + 11, z * 0.025 + 4));
    const east = t.smooth(44, 64, x) * (0.2 + 0.8 * patch);
    const west = t.smooth(-30, -56, x) * 0.6 * patch;
    const edge = t.smooth(def.play - 10, def.play + 2, e) * 0.7;

    return @max(@max(east, west), edge);
}

fn grove(b: *Builder, cx: f32, cz: f32, i: usize) void {
    const h = t.height(cx, cz);
    const lead: K = if (h > 30) .larch else switch (i % 5) {
        0, 2 => .spruce,
        1 => .pine,
        3 => .pines,
        else => if (i % 10 == 4) .rowan else .spruce,
    };
    const n = 3 + @as(usize, @intFromFloat(b.rng.next() * 2.99));
    const turn = b.rng.range(0, std.math.tau);
    var placed: usize = 0;
    var j: usize = 0;

    while (j < n + 3 and placed < n) : (j += 1) {
        const a = turn + @as(f32, @floatFromInt(j)) * 2.4 + b.rng.range(-0.4, 0.4);
        const d = if (j == 0) 0 else b.rng.range(2.6, 5.2);
        const px = cx + @cos(a) * d;
        const pz = cz + @sin(a) * d;

        if (forestDensity(px, pz) <= 0 or !open(px, pz, 2.2)) continue;

        const e: K = if (j == 0 or b.rng.next() < 0.7) lead else if (lead == .spruce) .pine else .spruce;
        const fall = 1 - @as(f32, @floatFromInt(placed)) * 0.12;
        const s: f32 = switch (e) {
            .spruce => b.rng.range(1.5, 2.5) * fall,
            .pine, .pines => b.rng.range(1.0, 1.4) * fall,
            else => b.rng.range(0.95, 1.3) * fall,
        };

        put(b, e, px, pz, b.rng.range(0, std.math.tau), s);
        placed += 1;
    }

    if (placed > 2 and api.inArena(cx, cz, 4) and b.rng.next() < 0.45) {
        const a = turn + 1.3;

        put(b, .dwarf, cx + @cos(a) * 5.5, cz + @sin(a) * 5.5, b.rng.range(0, 6), b.rng.range(1.0, 1.4));
    }
}

fn forest(b: *Builder) void {
    const reach = def.play + 8;
    var spots: [10][2]f32 = undefined;
    var n: usize = 0;
    var tries: usize = 0;

    while (tries < 8000 and n < spots.len) : (tries += 1) {
        const x = b.rng.range(-reach, reach);
        const z = b.rng.range(-reach, reach);
        const d = forestDensity(x, z);

        if (d < 0.3 or b.rng.next() > d) continue;

        if (!open(x, z, 3)) continue;

        var far = true;

        for (spots[0..n]) |p| {
            if ((p[0] - x) * (p[0] - x) + (p[1] - z) * (p[1] - z) < 22 * 22) far = false;
        }

        if (!far) continue;

        spots[n] = .{ x, z };
        grove(b, x, z, n);
        n += 1;
    }
}

fn knot(b: *Builder, x: f32, z: f32, v: usize) void {
    claim(x, z, 4);

    switch (v % 3) {
        0 => {
            sink(b, .outcrop, x, z, b.rng.range(0, 6), 3.2, 0.9);
            put(b, .spruce, x + 4, z + 2, b.rng.range(0, 6), 1.9);
            sink(b, .boulders, x - 3.6, z - 2, b.rng.range(0, 6), 1.6, 0.2);
        },
        1 => {
            put(b, .pines, x, z, b.rng.range(0, 6), 1.2);
            put(b, .logs, x - 3, z + 1, hp, 1.5);
            put(b, .logs, x - 3, z + 3.2, hp, 1.5);
        },
        else => {
            sink(b, .boulders, x, z, b.rng.range(0, 6), 2.3, 0.2);
            sink(b, .slab, x + 3, z + 2, b.rng.range(0, 6), 2.6, 0.75);
            put(b, .larch, x - 3, z + 3, b.rng.range(0, 6), 1.1);
        },
    }
}

fn midfield(b: *Builder) void {
    const spots = [_][2]f32{ .{ -36, -2 }, .{ -32, 34 }, .{ -2, 52 }, .{ 36, 38 } };

    for (spots, 0..) |p, i| {
        if (open(p[0], p[1], 5) and @abs(p[0] + 18) > 7) knot(b, p[0], p[1], i);
    }
}

fn seat(b: *Builder, x: f32, z: f32, s: f32) void {
    b.putAt(kit.of(.outcrop), vec(x, api.world.lowest(x, z, s * 1.1) - s * 0.25, z), b.rng.range(0, 6), s);
}

fn rimDressing(b: *Builder) void {
    const span = def.play + 4;
    var side: usize = 0;

    while (side < 4) : (side += 1) {
        var a: f32 = -span + b.rng.range(0, 18);

        while (a < span) : (a += b.rng.range(46, 64)) {
            const out = def.play + b.rng.range(6, 11);
            const x = switch (side) {
                0, 1 => a,
                2 => -out,
                else => out,
            };
            const z = switch (side) {
                0 => -out,
                1 => out,
                else => a,
            };

            if (side == 2 and z > -14) continue;

            seat(b, x, z, b.rng.range(3.4, 5.6));
        }
    }
}

fn shadeProps(b: *Builder) void {
    for (b.placed.items) |pl| {
        const info = api.props.info(pl.kind);
        const ext = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * pl.scale;

        if (@abs(pl.pos.y - t.height(pl.pos.x, pl.pos.z)) > 2.5) continue;

        switch (info.group) {
            .tree => splat(pl.pos.x, pl.pos.z, @max(ext * 0.55, 2.5), 0.55),
            .building => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 2, 12), 0.5),
            .rock => splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.7, 1, 8), 0.4),
            .street => if (ext > 1.2) splat(pl.pos.x, pl.pos.z, std.math.clamp(ext * 0.6, 1, 4), 0.35),
            else => {},
        }
    }
}

fn build(b: *Builder) void {
    claim_n = 0;
    @memset(&shade_grid, 0);

    village(b);
    lake(b);
    lift(b);
    piste(b);
    summit(b);
    westRidge(b);
    midfield(b);
    forest(b);
    rimDressing(b);
    shadeProps(b);
}
