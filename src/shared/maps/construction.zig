const std = @import("std");
const api = @import("api.zig");
const ck = @import("construction_kit.zig");

const t = api.terrain;
const kit = ck.kit;
const S = ck.solids;
const K = ck.K;
const vec = api.vec;
const Builder = api.Builder;
const half_pi = api.half_pi;
const pi = std.math.pi;

pub const def: api.Def = .{
    .name = "Construction",
    .note = "Tower cranes and a deep dig",
    .tint = .{ 214, 170, 72 },
    .ready = true,
    .facet = 2.0,
    .height = height,
    .ground = ground,
    .build = build,
    .layers = true,
    .spots = spots,
    .props = &ck.table,
    .scatter = .{ .pebbles = 0.93 },
    .palette = .{
        .sun_dir = .{ -0.57, 0.57, -0.59 },
        .sun_tint = .{ 1.06, 1.01, 0.95 },
        .grade_tint = .{ 0.91, 0.885, 0.94 },
        .grade_sat = 1.07,
        .fog = 0.0032,
        .fog_color = .{ 0.71, 0.72, 0.73 },
        .amb_sky = .{ 0.9, 0.98, 1.16 },
        .amb_ground = .{ 0.82, 0.72, 0.58 },
        .shade_tint = .{ 0.94, 0.98, 1.04 },
        .zenith = .{ 0.10, 0.33, 0.53 },
        .ao = 0.85,
        .sun_light = .{ 0.86, 0.80, 0.73 },
        .sky_fill = .{ 0.66, 0.68, 0.71 },
        .ground_fill = .{ 0.51, 0.48, 0.44 },
        .haze = 0.49,
        .fog_start = 36,
        .cloud_horizon = 0.22,
    },
    .backdrop = .{ 63, 60, 34 },
    .floor_y = -7.6,
    .grip = 0.8,
};

const edge: f32 = api.arena_half - 3;
const gate_x: f32 = -44;
const tower_at = [2]f32{ 0, 8 };
const tower2_at = [2]f32{ -56, 56 };
const frame_at = [2]f32{ 42, 50 };
const pit = [4]f32{ 12, -64, 62, -18 };
const pit_c = [2]f32{ 37, -41 };
const pit_k: f32 = 0.75;
const pit_floor: f32 = -7.0;
const ramp_z = [2]f32{ -44, -32 };
const ramp_x = [2]f32{ -26, 16 };

const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

const Stack = struct { x: f32, z: f32, yaw: f32, n: u8, kind: K };
const box_step: f32 = 2.54;

const stacks = [_]Stack{
    .{ .x = -64, .z = -30, .yaw = 0, .n = 3, .kind = .box_green },
    .{ .x = -64, .z = -27.4, .yaw = 0, .n = 2, .kind = .box_blue },
    .{ .x = -64, .z = -16, .yaw = 0, .n = 2, .kind = .box_blue },
    .{ .x = -64, .z = -6, .yaw = 0, .n = 1, .kind = .box_red },
    .{ .x = -64, .z = -3.4, .yaw = 0, .n = 2, .kind = .box_green },
    .{ .x = -64, .z = 8, .yaw = 0, .n = 3, .kind = .box_red },
    .{ .x = -64, .z = 18, .yaw = 0, .n = 2, .kind = .box_green },
    .{ .x = -64, .z = 20.6, .yaw = 0, .n = 1, .kind = .box_blue },
    .{ .x = -55, .z = -22, .yaw = 0, .n = 3, .kind = .box_blue },
    .{ .x = -55, .z = -19.4, .yaw = 0, .n = 2, .kind = .box_red },
    .{ .x = -55, .z = 0, .yaw = 0, .n = 2, .kind = .box_green },
    .{ .x = -55, .z = 2.6, .yaw = 0, .n = 2, .kind = .box_blue },
    .{ .x = -55, .z = 26, .yaw = 0, .n = 1, .kind = .box_red },
};

const shade_rects = [_]Rect{
    .{ .x0 = -15, .z0 = -3, .x1 = 13, .z1 = 18 },
    .{ .x0 = -67, .z0 = 48, .x1 = -47, .z1 = 63 },
    .{ .x0 = 39.5, .z0 = 47.5, .x1 = 60.5, .z1 = 60.5 },
    .{ .x0 = -67.3, .z0 = -66, .x1 = -47.7, .z1 = -58 },
    .{ .x0 = 22, .z0 = -10, .x1 = 30, .z1 = -2 },
    .{ .x0 = -66, .z0 = 32, .x1 = -58, .z1 = 40 },
};

const Pad = struct { r: Rect, tone: u8 };

const max_pads = 160;
var pads: [max_pads]Pad = undefined;
var pad_n: usize = 0;

fn addPad(cx: f32, cz: f32, hx: f32, hz: f32, tone: u8) void {
    if (pad_n >= max_pads) return;

    pads[pad_n] = .{ .r = .{ .x0 = cx - hx, .z0 = cz - hz, .x1 = cx + hx, .z1 = cz + hz }, .tone = tone };
    pad_n += 1;
}

fn hash2(i: i32, j: i32) f32 {
    var h: u32 = @bitCast(i *% 374761393 +% j *% 668265263);

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn gravel(x: f32, z: f32, fine: f32) [3]f32 {
    const speck = t.fbm(x * 1.7 + 5, z * 1.7 - 3);
    const base = mixc(.{ 169, 158, 142 }, .{ 138, 129, 114 }, fine);

    return mixc(mixc(base, .{ 194, 185, 168 }, t.smooth(0.56, 0.71, speck)), .{ 87, 82, 76 }, t.smooth(0.39, 0.24, speck) * 0.83);
}

fn hardcore(x: f32, z: f32, fine: f32) [3]f32 {
    const speck = t.fbm(x * 2.3 - 8, z * 2.3 + 1);
    const base = mixc(.{ 118, 104, 86 }, .{ 99, 87, 72 }, fine);

    return mixc(base, .{ 146, 131, 109 }, t.smooth(0.64, 0.74, speck) * 0.8);
}

fn padTone(tone: u8, x: f32, z: f32, fine: f32) [3]f32 {
    return switch (tone) {
        0 => pad(x, z, fine),
        1 => gravel(x, z, fine),
        2 => hardcore(x, z, fine),
        else => mixc(.{ 178, 164, 134 }, .{ 160, 146, 118 }, fine),
    };
}

pub var noon = true;

fn worked(under: [3]f32, x: f32, z: f32, fine: f32, grit: f32) [3]f32 {
    if (!noon) return under;

    const damp_patch = t.smooth(0.47, 0.6, t.fbm(x * 0.5 + 3, z * 0.5 - 12) + (grit - 0.5) * 0.3);
    const dry_patch = t.smooth(0.5, 0.64, t.fbm(x * 0.31 - 27, z * 0.31 + 41) + (grit - 0.5) * 0.35);
    var c = [3]f32{ under[0] * 0.95, under[1] * 0.95, under[2] * 0.95 };

    c = mixc(c, .{ 98, 84, 70 }, damp_patch * 0.45);
    c = mixc(c, .{ 166, 149, 126 }, dry_patch * (0.3 + fine * 0.2));

    return c;
}

fn tyres(x: f32, z: f32) f32 {
    if (!noon) return 0;

    return 0.72 * t.smooth(0.34, 0.5, t.fbm(x * 0.12 - 6, z * 0.12 + 15));
}

fn scaled(c: [3]f32, k: f32) [3]f32 {
    return .{ c[0] * k, c[1] * k, c[2] * k };
}

fn warm(c: [3]f32) [3]f32 {
    return .{ c[0] * 0.94, c[1] * 0.94, c[2] * 0.95 };
}

fn clods(x: f32, z: f32) f32 {
    return 0.35 * t.fbm(x * 0.9 + 17, z * 0.9 - 23) + 0.65 * hash2(@intFromFloat(@floor(x / 0.48)), @intFromFloat(@floor(z / 0.48)));
}

fn relief(x: f32, z: f32) f32 {
    const reach = 0.36;

    return clods(x + reach * 0.69, z + reach * 0.72) - clods(x - reach * 0.69, z - reach * 0.72);
}

fn stones(c: [3]f32, x: f32, z: f32, share: f32) [3]f32 {
    const i: i32 = @intFromFloat(@floor(x / 0.48));
    const j: i32 = @intFromFloat(@floor(z / 0.48));
    const pick = hash2(i, j);

    if (pick > 1 - share) return mixc(c, .{ 190, 162, 126 }, 0.3 + 0.4 * hash2(j, i));
    if (hash2(i + 1, j + 1) > 1 - share) return mixc(c, .{ 70, 58, 47 }, 0.45);

    return c;
}

const arcs = [_][3]f32{
    .{ 8, -30, 9.5 },
    .{ 70, -22, 14 },
    .{ 40, -4, 9 },
    .{ 34, -10, 15 },
    .{ -38, 6, 12 },
    .{ -30, 44, 11 },
    .{ 6, 48, 13 },
    .{ -20, -34, 10 },
    .{ 56, 20, 12 },
};

fn turns(x: f32, z: f32, patch: f32) f32 {
    var mark: f32 = 0;

    for (arcs) |a| {
        const dx = x - a[0];
        const dz = z - a[1];

        mark = @max(mark, wheel(@sqrt(dx * dx + dz * dz) - a[2] + (patch - 0.5) * 0.8, 1.05));
    }

    return mark;
}

fn zoneColor(x: f32, z: f32, fine: f32, grit: f32) [3]f32 {
    const wet = t.smooth(0.44, 0.6, t.fbm(x * 0.021 + 3, z * 0.021 - 6));
    const packed_dirt = mixc(.{ 142, 123, 105 }, .{ 127, 109, 92 }, fine);
    const loose = mixc(.{ 128, 109, 91 }, .{ 111, 94, 78 }, grit);
    const trodden = t.smooth(0.45, 0.58, t.fbm(x * 0.05 - 17, z * 0.05 + 4) + (fine - 0.5) * 0.2);

    return mixc(loose, packed_dirt, trodden * (1 - wet * 0.72));
}

fn rectDist(r: Rect, x: f32, z: f32) f32 {
    const dx = @max(r.x0 - x, 0, x - r.x1);
    const dz = @max(r.z0 - z, 0, z - r.z1);

    return @sqrt(dx * dx + dz * dz);
}

fn pitDepth(x: f32, z: f32) f32 {
    if (x < pit[0] - 1 or x > pit[2] + 1 or z < pit[1] - 1 or z > pit[3] + 1) return 0;

    const edge_in = @min(@min(x - pit[0], pit[2] - x), z - pit[1]);
    const cut = t.smooth(0.5, 2.5, edge_in) * (1 - t.smooth(7, 9.2, edge_in));
    const side = edge_in + (t.fbm(x * 0.27 + 3, z * 0.27 - 8) - 0.47) * 1.8 * cut;
    const north = pit[3] - z;

    return pit_floor * @min(t.smooth(0, 9, side), t.smooth(0, 2.2, north));
}

fn rampDepth(x: f32, z: f32) f32 {
    const across = @min(z - ramp_z[0], ramp_z[1] - z);

    if (across < -3 or x < ramp_x[0] - 1 or x > ramp_x[1] + 4) return 0;

    const along = std.math.clamp((x - ramp_x[0]) / (ramp_x[1] - ramp_x[0]), 0, 1);

    return pit_floor * along * t.smooth(-3, 0.5, across);
}

const Mound = struct { x: f32, z: f32, r: f32, h: f32, tone: u8 };

const mounds = [_]Mound{
    .{ .x = 60, .z = 2, .r = 9, .h = 3.6, .tone = 1 },
    .{ .x = -7.38, .z = 62.72, .r = 7.85, .h = 3.68, .tone = 2 },
    .{ .x = -22, .z = -58, .r = 7, .h = 2.8, .tone = 0 },
};

fn moundAt(x: f32, z: f32) struct { h: f32, tone: u8 } {
    var best: f32 = 0;
    var tone: u8 = 0;

    for (mounds) |m| {
        const dx = x - m.x;
        const dz = z - m.z;
        if (@abs(dx) > m.r * 1.15 or @abs(dz) > m.r * 1.15) continue;

        const rough = t.fbm(x * 0.15 + m.x, z * 0.15);
        const d = @sqrt(dx * dx + dz * dz) / (m.r * (0.85 + rough * 0.3));
        const profile = if (m.tone == 2) (1 - t.smooth(0, 1, d)) * (0.94 + rough * 0.14) else 1 - t.smooth(-0.1, 1.0, @sqrt(d * d + 0.022));
        const h = m.h * profile;

        if (h > best) {
            best = h;
            tone = m.tone;
        }
    }

    return .{ .h = best, .tone = tone };
}

fn height(x: f32, z: f32) f32 {
    const box = @max(@abs(x), @abs(z));
    // Keep the distant ridge visible from the roof. Leave the yard and its approaches level.
    const ridge = t.smooth(-32, 28, z) * (1 - t.smooth(10, 96, x));
    const bund = t.smooth(t.play, t.half, box) * (6 + t.fbm(x * 0.05, z * 0.05) * 5 + ridge * (6.8 + t.fbm(x * 0.035, z * 0.04) * 7));
    const dig = @min(pitDepth(x, z), rampDepth(x, z));

    if (dig < -0.01) return dig;

    return bund + moundAt(x, z).h + (t.fbm(x * 0.03 + 7, z * 0.03 - 3) - 0.45) * 0.4 * (1 - t.smooth(edge - 10, edge, box));
}

fn mixc(a: [3]f32, b: [3]f32, q: f32) [3]f32 {
    return api.mix3(a, b, q);
}

fn inRect(x: f32, z: f32, x0: f32, z0: f32, x1: f32, z1: f32) bool {
    return x > x0 and x < x1 and z > z0 and z < z1;
}

fn pad(x: f32, z: f32, fine: f32) [3]f32 {
    const lane: i32 = @intFromFloat(@floor((x * 0.42 - 0.5) * 0.5));
    const pour: i32 = @intFromFloat(@floor(z / 11 + 0.5 * hash2(lane, 7)));
    const tone = 1 + (hash2(lane, pour) - 0.5) * 0.12;
    const stain = t.smooth(0.5, 0.7, t.fbm(x * 0.07 + 3, z * 0.07));
    const spill = t.smooth(0.58, 0.68, t.fbm(x * 0.26 - 12, z * 0.26 + 5));
    const cast = mixc(.{ 142, 141, 139 }, .{ 128, 128, 127 }, fine);
    const concrete = mixc(.{ cast[0] * tone, cast[1] * tone, cast[2] * tone }, .{ 111, 109, 106 }, stain * 0.28);

    var c = mixc(concrete, .{ 96, 95, 93 }, spill * 0.14);

    if (noon) {
        const across = (x * 0.42 - 0.5) * 0.5;
        const down = z / 11 + 0.5 * hash2(lane, 7);
        const joint = @min(@abs(across - @round(across)) * 4.76, @abs(down - @round(down)) * 11);
        const scuff = t.smooth(0.5, 0.62, t.fbm(x * 0.42 + 50, z * 0.42 - 31));

        c = mixc(c, .{ 158, 153, 144 }, scuff * 0.2);
        c = mixc(c, .{ 84, 80, 75 }, (1 - t.smooth(0.05, 0.3, joint)) * 0.38);
        c = scaled(.{ c[0] * 1.06, c[1] * 1.045, c[2] * 1.015 }, 1 + (hash2(@intFromFloat(@floor(x / 0.48)), @intFromFloat(@floor(z / 0.48))) - 0.5) * 0.045);
    }

    return c;
}

const slabs = [_]Rect{
    .{ .x0 = -36, .z0 = -16, .x1 = 40, .z1 = 37 },
    .{ .x0 = -72, .z0 = 42, .x1 = -42, .z1 = 70 },
    .{ .x0 = 34, .z0 = 42, .x1 = 68, .z1 = 66 },
};

const rubber = [_][4]f32{
    .{ -17, -14.6, -5, -11.8 },
    .{ -5, -11.8, 5, -12.6 },
    .{ 5, -12.6, 14, -17 },
    .{ 9.5, -14, 18, -8.5 },
    .{ 18, -8.5, 24.5, -7 },
    .{ 28.5, -13, 24.8, -3 },
    .{ 24.8, -3, 23.6, 12 },
    .{ 23.6, 12, 27, 31 },
};

const damp = [_][3]f32{
    .{ 3.9, 31.6, 2.8 },
    .{ 46.6, 43.6, 3.0 },
    .{ 27.7, -11, 2.1 },
    .{ -25.9, -43.9, 2.3 },
};

fn slab(under: [3]f32, x: f32, z: f32, fine: f32, grit: f32) [3]f32 {
    var c = under;

    for (slabs) |r| {
        const inside = @min(x - r.x0, r.x1 - x, z - r.z0, r.z1 - z);

        if (inside < -3) continue;

        const broken = inside + (fine - 0.5) * 0.5 + (grit - 0.5) * 0.6 - 0.2;
        const lip = t.smooth(-1.1, -0.35, broken) * (1 - t.smooth(-0.3, 0.05, broken));

        c = mixc(c, .{ 104, 89, 73 }, lip * 0.25);

        if (broken <= -0.7) continue;

        var top = pad(x, z, fine);
        var mark: f32 = 0;

        for (rubber) |q| mark = @max(mark, wheel(segDist(x, z, q[0], q[1], q[2], q[3]), 0.95));

        // Dust carried onto the pour is thickest in the first few metres,
        // with exposed concrete where the tyres have swept it aside.
        const tracked = (1 - t.smooth(0.3, 8, broken)) * t.smooth(0.32, 0.6, fine + grit * 0.19);
        top = mixc(top, .{ 154, 127, 99 }, tracked * 0.72);
        top = mixc(top, .{ 64, 61, 56 }, mark * (0.23 + grit * 0.34 + tracked * 0.19));
        top = mixc(top, .{ 150, 146, 139 }, (1 - t.smooth(0.2, 2.8, broken)) * 0.6);

        const clump = t.fbm(x * 0.5 + 2, z * 0.5 - 7) - 0.565 - 0.03 * @max(broken, 0);

        top = mixc(top, mixc(.{ 166, 144, 119 }, .{ 128, 109, 90 }, grit), t.smooth(0, 0.09, clump) * 0.8);
        top = mixc(top, .{ 146, 129, 109 }, (1 - t.smooth(0.1, 1.3, broken + (grit - 0.5) * 1.6)) * 0.4);

        c = mixc(c, top, t.smooth(-0.7, 0.7, broken));
    }

    return c;
}

fn dampAt(x: f32, z: f32, fine: f32, grit: f32) f32 {
    var wet: f32 = 0;

    for (damp) |d| {
        const dx = x - d[0];
        const dz = z - d[1];
        const reach = @sqrt(dx * dx + dz * dz) / d[2] + (fine - 0.5) * 1.6 + (grit - 0.5) * 0.7;

        wet = @max(wet, 1 - t.smooth(0.7, 1.15, reach));
    }

    return wet;
}

const occ_half: f32 = 76;
const occ_n: usize = 305;
const occ_cell: f32 = 0.5;
// Four bytes per ground sample, the same storage as the old shade grid.
// The channels travel together only during the bake, never to the GPU.
const Contact = struct {
    shade: u8 = 255,
    spoil: u8 = 0,
    sand: u8 = 0,
    rust: u8 = 0,

    fn byte(v: f32) u8 {
        return @intFromFloat(@round(std.math.clamp(v, 0, 1) * 255));
    }

    fn values(self: Contact) @Vector(4, f32) {
        return @floatFromInt(@as(@Vector(4, u8), .{ self.shade, self.spoil, self.sand, self.rust }));
    }
};
var occ_grid: [occ_n * occ_n]Contact = undefined;
var occ_for: usize = std.math.maxInt(usize);

fn buildOcc() void {
    const pl = api.world.placements;

    @memset(&occ_grid, .{});
    occ_for = pl.len;

    for (pl) |p| {
        const info = api.props.info(p.kind);

        if (info.group == .ground) continue;

        if (@abs(p.pos.x) > occ_half or @abs(p.pos.z) > occ_half) continue;

        if (p.pos.y - t.height(p.pos.x, p.pos.z) > 1.0) continue;

        const co = @cos(p.yaw);
        const si = @sin(p.yaw);
        const hx = (info.max[0] - info.min[0]) * 0.5 * p.scale;
        const hz = (info.max[2] - info.min[2]) * 0.5 * p.scale;

        if (hx > 14 or hz > 14) continue;

        const c = rot(p.yaw, (info.max[0] + info.min[0]) * 0.5 * p.scale, (info.max[2] + info.min[2]) * 0.5 * p.scale);
        const cx = p.pos.x + c[0];
        const cz = p.pos.z + c[1];
        const heap = p.kind == kit.of(.spoil) or p.kind == kit.of(.sand);
        const steel = p.kind == kit.of(.rebar) or p.kind == kit.of(.skip) or p.kind == kit.of(.drums) or p.kind == kit.of(.scafstack);
        const reach: f32 = if (heap) 3.5 else if (steel) 2.1 else 1.3;
        const span_x = @abs(co) * hx + @abs(si) * hz;
        const span_z = @abs(si) * hx + @abs(co) * hz;
        const open = p.kind == kit.of(.fence) or p.kind == kit.of(.scaffold) or p.kind == kit.of(.pedbar) or p.kind == kit.of(.lamp);
        const strength: f32 = if (open) 0.06 else if (info.group == .rock) 0.16 else 0.14;
        const touch: f32 = if (open) 0.2 else 0.36;
        const ix0: i32 = @intFromFloat(@floor((cx - span_x - reach + occ_half) / occ_cell));
        const ix1: i32 = @intFromFloat(@ceil((cx + span_x + reach + occ_half) / occ_cell));
        const iz0: i32 = @intFromFloat(@floor((cz - span_z - reach + occ_half) / occ_cell));
        const iz1: i32 = @intFromFloat(@ceil((cz + span_z + reach + occ_half) / occ_cell));
        var ix = @max(ix0, 0);

        while (ix <= @min(ix1, @as(i32, occ_n - 1))) : (ix += 1) {
            var iz = @max(iz0, 0);

            while (iz <= @min(iz1, @as(i32, occ_n - 1))) : (iz += 1) {
                const gx = @as(f32, @floatFromInt(ix)) * occ_cell - occ_half;
                const gz = @as(f32, @floatFromInt(iz)) * occ_cell - occ_half;
                // Measure the actual oriented footprint instead of turning
                // diagonal stacks and round heaps into large square stains.
                const u = (gx - cx) * co - (gz - cz) * si;
                const v = (gx - cx) * si + (gz - cz) * co;
                const dx = @max(@abs(u) - hx, 0);
                const dz = @max(@abs(v) - hz, 0);
                const d = if (heap) @max(0, @sqrt(u * u + v * v) - 0.48 * (hx + hz)) else @sqrt(dx * dx + dz * dz);
                const shade = (1 - strength * (1 - t.smooth(0, 1.3, d))) * (1 - touch * (1 - t.smooth(0, 0.6, d)));
                const i: usize = @intCast(ix * @as(i32, occ_n) + iz);
                const cell = &occ_grid[i];

                cell.shade = @min(cell.shade, Contact.byte(shade));
                if (heap or steel) {
                    const spill = Contact.byte(1 - t.smooth(0, reach, d));
                    const channel = if (steel) &cell.rust else if (p.kind == kit.of(.sand)) &cell.sand else &cell.spoil;
                    channel.* = @max(channel.*, spill);
                }
            }
        }

        if (p.kind == kit.of(.fence) or p.kind == kit.of(.genset)) castAway(p, span_x, span_z);
    }
}

fn castAway(p: anytype, hx: f32, hz: f32) void {
    const down = [2]f32{ 1.0, 1.035 };
    const axis = [2]f32{ @cos(p.yaw), -@sin(p.yaw) };
    const face = down[0] * -axis[1] + down[1] * axis[0];
    const lean = down[0] * axis[0] + down[1] * axis[1];
    const panel = p.kind == kit.of(.fence);
    const ix0: i32 = @intFromFloat(@floor((p.pos.x - 2.6 + occ_half) / occ_cell));
    const iz0: i32 = @intFromFloat(@floor((p.pos.z - 2.6 + occ_half) / occ_cell));

    for (0..16) |i| {
        for (0..16) |j| {
            const ix = ix0 + @as(i32, @intCast(i));
            const iz = iz0 + @as(i32, @intCast(j));

            if (ix < 0 or iz < 0 or ix >= occ_n or iz >= occ_n) continue;

            const gx = @as(f32, @floatFromInt(ix)) * occ_cell - occ_half;
            const gz = @as(f32, @floatFromInt(iz)) * occ_cell - occ_half;
            const dx = gx - p.pos.x;
            const dz = gz - p.pos.z;
            const drop = p.pos.y - t.height(gx, gz);
            var shade: f32 = 0;

            if (panel) {
                if (@abs(face) < 0.2) continue;

                const reach = (dz * axis[0] - dx * axis[1]) / face;
                const bar = reach - drop;
                const along = @abs(dx * axis[0] + dz * axis[1] - reach * lean);
                const cover = (1 - t.smooth(2.0, 2.3, along)) * t.smooth(-0.2, 0.1, bar) * (1 - t.smooth(2.0, 2.3, bar));
                const rail = 1 - t.smooth(0.12, 0.48, @abs(bar - 1.9));
                const post = 1 - t.smooth(0.12, 0.48, @abs(along - 1.95));

                shade = cover * (0.05 + 0.06 * @max(rail, post));
            } else {
                var h: f32 = 0.1;

                while (h < 1.7) : (h += 0.2) {
                    const reach = h + drop;
                    const near = @max(@abs(dx - down[0] * reach) - hx, @abs(dz - down[1] * reach) - hz);

                    shade = @max(shade, 0.5 * (1 - t.smooth(-0.1, 0.35, near)));
                }
            }

            const k: usize = @intCast(ix * @as(i32, occ_n) + iz);

            occ_grid[k].shade = @min(occ_grid[k].shade, Contact.byte(1 - shade));
        }
    }
}

fn occAt(x: f32, z: f32) @Vector(4, f32) {
    if (occ_for != api.world.placements.len) buildOcc();

    const fx = (x + occ_half) / occ_cell;
    const fz = (z + occ_half) / occ_cell;

    if (fx < 0 or fz < 0 or fx >= @as(f32, occ_n - 1) or fz >= @as(f32, occ_n - 1)) return .{ 1, 0, 0, 0 };

    const ix: usize = @intFromFloat(fx);
    const iz: usize = @intFromFloat(fz);
    const ux: @Vector(4, f32) = @splat(fx - @floor(fx));
    const uz: @Vector(4, f32) = @splat(fz - @floor(fz));
    const a = occ_grid[ix * occ_n + iz].values();
    const b2 = occ_grid[(ix + 1) * occ_n + iz].values();
    const c = occ_grid[ix * occ_n + iz + 1].values();
    const d = occ_grid[(ix + 1) * occ_n + iz + 1].values();
    const near = a + (b2 - a) * ux;
    const far = c + (d - c) * ux;

    return (near + (far - near) * uz) * @as(@Vector(4, f32), @splat(1.0 / 255.0));
}

const Stratum = struct { top: f32, tone: [3]f32 };

const strata = [_]Stratum{
    .{ .top = 0, .tone = .{ 112, 94, 76 } },
    .{ .top = 0.9, .tone = .{ 188, 163, 131 } },
    .{ .top = 1.9, .tone = .{ 116, 95, 75 } },
    .{ .top = 2.9, .tone = .{ 161, 128, 101 } },
    .{ .top = 4.0, .tone = .{ 196, 174, 145 } },
    .{ .top = 4.9, .tone = .{ 122, 103, 83 } },
    .{ .top = 5.8, .tone = .{ 154, 131, 106 } },
};

fn stratum(depth: f32) [3]f32 {
    var c = strata[0].tone;

    for (strata[1..]) |s| c = mixc(c, s.tone, t.smooth(s.top - 0.14, s.top + 0.14, depth));

    return c;
}

fn ledges(under: [3]f32, along: f32, depth: f32, share: f32) [3]f32 {
    var c = under;

    for ([_]f32{ 1.1, 3.0, 4.8 }, 0..) |top, i| {
        const part = t.fbm(along * 0.14 + 23 * @as(f32, @floatFromInt(i)), 8.3);
        const there = t.smooth(0.42, 0.52, part) * share;
        const dry = t.smooth(top - 0.15, top + 0.1, depth) * (1 - t.smooth(top + 0.5, top + 1.3, depth));
        const under_lip = t.smooth(top + 0.8, top + 1.1, depth) * (1 - t.smooth(top + 1.3, top + 1.8, depth));

        c = mixc(c, .{ 218, 194, 161 }, dry * there * 0.8);
        c = mixc(c, .{ 82, 68, 55 }, under_lip * there * 0.55);
    }

    return c;
}

fn excavation(x: f32, z: f32, h: f32, fine: f32, grit: f32, n: api.Vec3) [3]f32 {
    const slope = 1 - n.y;
    const wall = t.smooth(0.04, 0.16, slope);
    const along = if (@abs(n.x) > @abs(n.z)) z else x;
    const warp = (t.fbm(along * 0.11 + 13, 4.7) - 0.5) * 0.9 + (fine - 0.5) * 0.35;
    const runnel = t.smooth(0.5, 0.68, t.fbm(along * 0.8 + 21, h * 0.16 + 6));
    var c = mixc(.{ 150, 126, 101 }, stratum(-h + warp), @as(f32, if (noon) 0.45 else 0.2));

    c = mixc(c, .{ 186, 165, 138 }, t.smooth(0.62, 0.74, grit) * 0.3);
    c = mixc(c, .{ 104, 87, 70 }, runnel * @as(f32, if (noon) 0.55 else 0.36));

    if (noon) c = ledges(c, along, -h + warp + (grit - 0.5) * 1.3, t.smooth(0.05, 0.16, slope) * (1 - 0.55 * t.smooth(34, 46, x)));

    if (noon) {
        const down = h * 0.2;
        const rib = t.fbm(along * 0.75 + 40, down + 2);
        const lit = t.fbm(along * 0.75 + 40.42, down + 2) - t.fbm(along * 0.75 + 39.58, down + 2);
        const rubble = t.smooth(pit_floor + 2.4, pit_floor + 0.5, h);
        const lip = t.smooth(-1.5, -0.5, h);

        c = mixc(c, .{ 96, 77, 58 }, t.smooth(0.45, 0.36, rib) * 0.34);
        c = mixc(c, .{ 196, 165, 124 }, t.smooth(0.52, 0.64, rib) * 0.34);
        c = mixc(c, .{ 92, 76, 61 }, lip * (0.1 + 0.3 * t.smooth(0.4, 0.6, grit)));
        c = scaled(c, std.math.clamp(1 + lit * 0.9 + relief(x, z) * 0.26, 0.78, 1.24));
        c = warm(stones(c, x, z, 0.14 + rubble * 0.16));
    }

    const wet = t.smooth(0.55, 0.7, t.fbm(x * 0.09, z * 0.09));
    const toe = t.smooth(pit_floor + 1.5, pit_floor + 0.1, h);
    const ramp_mid = (ramp_z[0] + ramp_z[1]) * 0.5;
    const off = z - ramp_mid + (t.fbm(x * 0.12, 3.1) - 0.5) * 1.2;
    const rut = wheel(off, 1.15) * (1 - t.smooth(3.2, 5, @abs(z - ramp_mid)));
    var floor_c = mixc(.{ 178, 157, 131 }, .{ 144, 125, 103 }, grit);

    floor_c = mixc(floor_c, .{ 102, 86, 70 }, rut * (0.16 + tyres(x, z)));
    floor_c = mixc(floor_c, .{ 96, 81, 66 }, turns(x, z, fine) * tyres(x, z));
    floor_c = mixc(floor_c, .{ 116, 99, 81 }, wet * 0.5);
    floor_c = mixc(floor_c, .{ 112, 96, 79 }, t.smooth(pit[3] - 6, pit[3] - 2.6, z) * 0.2);
    c = mixc(c, .{ 116, 99, 81 }, toe * 0.2);

    if (noon) c = .{ c[0] * 0.85, c[1] * 0.87, c[2] * 0.9 };

    return mixc(worked(floor_c, x, z, fine, grit), c, wall);
}

fn wheel(off: f32, half: f32) f32 {
    return 1 - t.smooth(0.18, 0.62, @abs(@abs(off) - half));
}

fn hills(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const turf = t.smooth(0.3, 0.7, t.fbm(x * 0.03 + 5, z * 0.03 - 8));
    const vary = 0.8 + t.fbm(x * 0.13, z * 0.13) * 0.2;

    const clump = t.smooth(0.5, 0.64, t.fbm(x * 0.085 + 31, z * 0.085 + 12) + (t.fbm(x * 0.5, z * 0.5) - 0.5) * 0.16);
    const bare = t.smooth(0.56, 0.7, t.fbm(x * 0.06 - 44, z * 0.06 + 27));
    var c = mixc(mixc(.{ 147, 132, 87 }, .{ 122, 128, 78 }, turf), .{ 88, 99, 55 }, clump * 0.7);

    c = mixc(c, .{ 137, 112, 82 }, bare * 0.5);

    if (noon) {
        const sward = t.smooth(0.46, 0.64, t.fbm(x * 0.16 + 31, z * 0.16 + 12) + (t.fbm(x * 0.6, z * 0.6) - 0.5) * 0.4);
        const scrape = t.smooth(0.43, 0.56, t.fbm(x * 0.075 - 44, z * 0.075 + 27) + (t.fbm(x * 0.45 + 8, z * 0.45) - 0.5) * 0.35);

        const out = @max(@abs(x), @abs(z)) - edge;
        const verge = 1 - t.smooth(5, 24, out + (t.fbm(x * 0.09 + 3, z * 0.09 - 6) - 0.5) * 22);
        const tuft = t.smooth(0.44, 0.6, t.fbm(x * 0.55 - 7, z * 0.55 + 15));

        c = mixc(mixc(.{ 138, 128, 70 }, .{ 112, 121, 56 }, turf), .{ 84, 100, 42 }, sward * 0.9);
        c = mixc(c, .{ 138, 110, 74 }, @max(scrape * 0.5, verge * 0.8) * (1 - tuft * 0.55));
    }

    return api.shade(c, vary * (1 + n.x * 0.05 - n.z * 0.03));
}

fn standingWater(under: [3]f32, low: f32, fine: f32, grit: f32) [3]f32 {
    const margin = low + (fine - 0.47) * 0.09 + (grit - 0.47) * 0.046;
    const silt = mixc(.{ 104, 89, 75 }, .{ 86, 75, 65 }, t.smooth(0.65, 0.77, margin));
    const soaked = mixc(under, .{ under[0] * 0.63, under[1] * 0.66, under[2] * 0.72 }, t.smooth(0.565, 0.648, margin));

    return mixc(soaked, silt, t.smooth(0.643, 0.667, margin));
}

fn ground(x: f32, z: f32) api.Rgb {
    if (@max(@abs(x), @abs(z)) > edge + 1) return hills(x, z);

    const n = t.normal(x, z);
    const slope = 1 - n.y;
    const h = t.height(x, z);
    const vary = 0.95 + t.fbm(x * 0.13, z * 0.13) * 0.1;
    const blot = t.fbm(x * 0.022 + 11, z * 0.022 - 5);
    const fine = t.fbm(x * 0.35, z * 0.35);
    const grit = t.fbm(x * 0.9 + 31, z * 0.9 - 17);
    const patch = t.fbm(x * 0.07 - 40, z * 0.07 + 9);
    const crumb = t.fbm(x * 0.6 - 9, z * 0.6 + 4);
    var c: [3]f32 = zoneColor(x, z, fine, grit);

    c = mixc(c, .{ 126, 108, 90 }, t.smooth(0.52, 0.7, blot) * 0.35);
    c = mixc(c, .{ 120, 103, 85 }, t.smooth(0.55, 0.72, grit) * 0.3);
    c = mixc(c, .{ 152, 132, 113 }, t.smooth(0.6, 0.75, crumb) * 0.3);

    const pooled = t.fbm(x * 0.06 + 70, z * 0.06 - 30);

    c = mixc(c, .{ 118, 101, 84 }, t.smooth(0.57, 0.71, pooled + (grit - 0.5) * 0.038) * 0.25);

    const road = roadDist(x, z);

    if (road < 6.5) {
        const drift = (t.fbm(x * 0.09 + 24, z * 0.09 - 11) - 0.5) * 1.1;
        const compacted = mixc(.{ 150, 131, 113 }, .{ 134, 116, 99 }, fine);
        const crown = t.smooth(0.5, 0.7, crumb) * 0.35;

        c = mixc(c, compacted, (1 - t.smooth(4.3, 6.5, road)) * 0.85);
        c = mixc(c, .{ 153, 134, 115 }, (1 - t.smooth(0.2, 0.9, road + drift * 0.4)) * crown);
        const offset = road - 2.35 + drift;
        const furrow = wheel(offset, 1.05);
        const rim = wheel(offset, 1.05 + (grit - 0.47) * 0.45) - furrow;
        c = mixc(c, mixc(.{ 107, 91, 74 }, .{ 73, 64, 56 }, grit), furrow * (0.24 + fine * 0.12 + tyres(x, z) * 0.85));
        c = mixc(c, .{ 154, 134, 113 }, @max(0, rim));
    }

    for (haul) |r| {
        const d = segDist(x, z, r[0], r[1], r[2], r[3]);

        if (d < 3) c = mixc(c, .{ 100, 85, 69 }, wheel(d + (patch - 0.5) * 0.9, 1.05) * (0.08 + grit * 0.1 + tyres(x, z)));
    }

    const low = t.fbm(x * 0.14 + 7, z * 0.14 - 19) + (pooled - 0.49) * 0.35 + (fine - 0.47) * 0.16 + (grit - 0.47) * 0.1 + 0.03 * (1 - t.smooth(2.5, 5, road));

    c = standingWater(worked(c, x, z, fine, grit), low, fine, grit);

    if (noon) {
        c = mixc(c, .{ 88, 74, 61 }, turns(x, z, fine) * tyres(x, z) * 0.85);
        c = scaled(c, std.math.clamp(1 + relief(x, z) * 0.2, 0.84, 1.18));
        c = warm(stones(c, x, z, 0.075));
    }

    c = slab(c, x, z, fine, grit);
    c = mixc(c, mixc(.{ 82, 83, 83 }, .{ 70, 71, 72 }, fine), dampAt(x, z, fine, grit) * 0.14);

    // Loader traffic draws loose aggregate out of the stockpile bays.
    // The poured pad footprints below retain their straight formwork.
    const stockpile = @max(@min(x + 70, -50 - x, z + 34, 32 - z), @min(x + 71, -46 - x, z + 71, -52 - z));
    const fringe = stockpile + (grit - 0.47) * 2.8 + (fine - 0.47) * 3.3;
    if (fringe > -1.6) {
        const base = mixc(gravel(x, z, fine), .{ 146, 134, 115 }, if (z < -44) 0.4 else 0);
        c = mixc(c, base, t.smooth(-1.6, 1.0, fringe));
    }

    for (pads[0..pad_n]) |pd| {
        if (inRect(x, z, pd.r.x0, pd.r.z0, pd.r.x1, pd.r.z1)) c = padTone(pd.tone, x, z, fine);
    }

    if (h < -0.3) {
        c = excavation(x, z, h, fine, grit, n);

        if (n.y > 0.985) c = standingWater(c, low, fine, grit);

        // Fines wash down to the cut. Break up only its painted margin
        // with the existing soil fields, keeping the working slab clear.
        if (h < pit_floor + 0.2) {
            const inner = @min(@min(x - 20.4, 53.6 - x), @min(z + 55.6, -20.2 - z));
            const margin = if (noon) inner else @min(11 - @abs(x - pit_c[0]), 10.5 - @abs(z - pit_c[1]));
            const toe = margin + (grit - 0.5) * 1.0 + (fine - 0.5) * 0.9;
            if (toe > -1.65) {
                const dust = mixc(.{ 120, 102, 84 }, .{ 184, 163, 136 }, grit);
                c = mixc(c, dust, t.smooth(-1.65, -0.1, toe));
                c = mixc(c, pad(x, z, fine), t.smooth(-0.6, 1.8, toe));
            }
        }
    }

    if (slope > 0.12 and h >= -0.3) c = mixc(c, if (noon) .{ 122, 105, 86 } else .{ 148, 128, 105 }, t.smooth(0.12, 0.35, slope));

    const md = moundAt(x, z);

    if (md.h > 0.15) {
        const tones = [3][3]f32{ .{ 129, 106, 88 }, .{ 176, 154, 124 }, .{ 112, 93, 76 } };
        const grain = 0.86 + fine * 0.29 + if (noon) std.math.clamp(relief(x, z) * 0.3, -0.2, 0.2) else 0;
        const toe = 1 - t.smooth(0.35, 1.45, md.h + (grit - 0.47) * 0.66);
        const scree = stones(scaled(tones[md.tone], grain), x, z, 0.06 + 0.19 * toe);
        c = mixc(c, scree, t.smooth(0.15, 0.8, md.h + (crumb - 0.47) * 0.65));
    }

    const contact = occAt(x, z);
    var occ = contact[0];
    // Runoff carries spoil, sand and iron oxide past the contact shadow.
    // Use the same scale of broken edges as the surrounding ground.
    const scatter = (grit - 0.47) * 1.12 + (fine - 0.47) * 0.74;
    const loose = @max(contact[1], contact[2]);
    if (loose > 0) {
        const soil = mixc(.{ 127, 93, 64 }, .{ 190, 159, 119 }, grit + contact[2] * 0.72);
        c = mixc(c, soil, t.smooth(0.1, 0.8, loose + scatter * loose) * 0.94);
    }
    if (contact[3] > 0) {
        const oxide = t.smooth(0.12, 0.86, contact[3] * (0.7 + scatter * 1.8));
        // A stain darkens the slab but does not expose the aggregate below.
        // Reserve enough neutral colour for the bake's pavement classifier.
        const warmth = @max(0, c[2] - c[0] * 0.925) * oxide;
        c = scaled(.{ c[0], c[1] - warmth * 0.45, c[2] - warmth }, 1 - 0.26 * oxide);
    }

    for (shade_rects) |r| occ = @min(occ, 0.78 + 0.22 * t.smooth(0, 1.8, rectDist(r, x, z)));

    for (stacks) |st| {
        const w: f32 = if (st.yaw > 0.1) 1.4 else 3.2;
        const d: f32 = if (st.yaw > 0.1) 3.2 else 1.4;
        const dx = @max(@abs(x - st.x) - w, 0);
        const dz = @max(@abs(z - st.z) - d, 0);

        occ = @min(occ, 0.72 + 0.28 * t.smooth(0, 1.4, @sqrt(dx * dx + dz * dz)));
    }

    const earthy = t.smooth(0.08, 0.16, 1 - c[2] / @max(c[0], 1));
    const lift = if (noon) mixc(.{ 0.985, 0.985, 1.015 }, .{ 1.13, 1.09, 1.08 }, earthy) else [3]f32{ 1, 1, 1 };

    return api.shade(.{ c[0] * lift[0], c[1] * lift[1], c[2] * lift[2] }, 0.84 * vary * occ * (1 + n.x * 0.05 - n.z * 0.03));
}

fn segDist(x: f32, z: f32, ax: f32, az: f32, bx: f32, bz: f32) f32 {
    const dx = bx - ax;
    const dz = bz - az;
    const q = std.math.clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1);
    const px = ax + dx * q - x;
    const pz = az + dz * q - z;

    return @sqrt(px * px + pz * pz);
}

const roads = [_][4]f32{
    .{ gate_x, -edge, gate_x, 40 },
    .{ gate_x, 40, 44, 40 },
    .{ 44, 40, 44, -8 },
    .{ gate_x, (ramp_z[0] + ramp_z[1]) * 0.5, ramp_x[0], (ramp_z[0] + ramp_z[1]) * 0.5 },
};

const haul = [_][4]f32{
    .{ -34, -25, 6, -20 },
    .{ 6, -20, 9.5, -14 },
    .{ 44, -8, 30, -13 },
};

fn roadDist(x: f32, z: f32) f32 {
    var d: f32 = 1e9;

    for (roads) |r| d = @min(d, segDist(x, z, r[0], r[1], r[2], r[3]));

    return d;
}

fn rot(yaw: f32, x: f32, z: f32) [2]f32 {
    const c = @cos(yaw);
    const s = @sin(yaw);

    return .{ x * c + z * s, -x * s + z * c };
}

fn structure(b: *Builder, kind: K, sol: []const [7]f32, x: f32, y: f32, z: f32, yaw: f32) void {
    b.putAt(kit.of(kind), vec(x, y, z), yaw, 1);

    for (sol) |q| {
        const a = rot(yaw, q[1], q[3]);
        const c = rot(yaw, q[4], q[6]);
        const e = rot(yaw, q[1], q[6]);
        const f = rot(yaw, q[4], q[3]);
        const mn = vec(@min(@min(a[0], c[0]), @min(e[0], f[0])) + x, q[2] + y, @min(@min(a[1], c[1]), @min(e[1], f[1])) + z);
        const mx = vec(@max(@max(a[0], c[0]), @max(e[0], f[0])) + x, q[5] + y, @max(@max(a[1], c[1]), @max(e[1], f[1])) + z);

        if (q[0] < 0.5) {
            b.solid(.{ .box = .{ .min = mn, .max = mx } });

            continue;
        }

        const dir: [2]f32 = switch (@as(u8, @intFromFloat(q[0]))) {
            1 => .{ 1, 0 },
            2 => .{ -1, 0 },
            3 => .{ 0, 1 },
            else => .{ 0, -1 },
        };
        const w = rot(yaw, dir[0], dir[1]);
        const rise: api.geom.Rise = if (@abs(w[0]) > @abs(w[1])) (if (w[0] > 0) .pos_x else .neg_x) else (if (w[1] > 0) .pos_z else .neg_z);

        b.solid(.{ .ramp = .{ .min = mn, .max = mx, .rise = rise } });
    }
}

fn put(b: *Builder, kind: K, x: f32, z: f32, yaw: f32) void {
    b.put(kit.of(kind), x, z, yaw, 1);
}

fn putS(b: *Builder, kind: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(kit.of(kind), x, z, yaw, s);
}

fn at(b: *Builder, kind: K, x: f32, y: f32, z: f32, yaw: f32) void {
    b.putAt(kit.of(kind), vec(x, y, z), yaw, 1);
}

fn line(b: *Builder, kind: K, x0: f32, z0: f32, x1: f32, z1: f32, step: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: u32 = @intFromFloat(@max(1, @round(len / step)));
    const yaw = -std.math.atan2(dz, dx);
    var i: u32 = 0;

    while (i < n) : (i += 1) {
        const q = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

        put(b, kind, x0 + dx * q, z0 + dz * q, yaw);
    }
}

fn boxSolids(kind: K) []const [7]f32 {
    return switch (kind) {
        .box_red => &S.box_red,
        .box_blue => &S.box_blue,
        .box_green => &S.box_green,
        else => &S.box_office,
    };
}

fn stackAt(b: *Builder, st: Stack) void {
    var i: u8 = 0;

    while (i < st.n) : (i += 1) {
        const fi: f32 = @floatFromInt(i);
        const y = t.height(st.x, st.z) + fi * box_step;
        const wob = if (i > 0) b.rng.range(-0.003, 0.003) else 0;

        structure(b, st.kind, boxSolids(st.kind), st.x, y, st.z, st.yaw + wob);
    }
}

fn run(b: *Builder, kind: K, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: u32 = @intFromFloat(@max(1, @round(len / 4)));
    const yaw = -std.math.atan2(dz, dx);
    var i: u32 = 0;

    while (i < n) : (i += 1) {
        if (i % 4 == 3) continue;

        const q = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

        put(b, kind, x0 + dx * q, z0 + dz * q, yaw);
    }
}

fn perimeter(b: *Builder) void {
    const e = edge;
    var x: f32 = -e + 2;

    while (x < e - 1) : (x += 4) {
        if (!(x > gate_x - 10 and x < gate_x + 10)) put(b, if (@mod(x + 200, 56) < 20) .fence else .hoarding, x, -e, 0);

        put(b, .hoarding, x, e, pi);
        put(b, if (@mod(x + 212, 40) < 16) .fence else .hoarding, -e, x, half_pi);
        put(b, .hoarding, e, x, -half_pi);
    }

    line(b, .barrier, gate_x - 8, -e, gate_x + 8, -e, 4);
    put(b, .lights, gate_x - 10, -e + 3, 0);
    put(b, .lights, gate_x + 10, -e + 3, pi);
    put(b, .sign, gate_x - 13, -e + 1.2, 0);
    put(b, .sign, gate_x + 13, -e + 1.2, 0);
    structure(b, .cabins, &S.cabins, -57.5, 0, -62, 0);

    for ([_][2]f32{ .{ -6.5, 3 }, .{ 6.3, 11.2 } }) |q| put(b, .cone, gate_x + q[0], -e + q[1], 0);
}

fn core(b: *Builder) void {
    const tx = tower_at[0];
    const tz = tower_at[1];
    const F = [_]f32{ 0.3, 3.9, 7.5, 11.1, 14.7 };

    structure(b, .tower, &S.tower, tx, 0, tz, 0);
    structure(b, .crane, &S.crane, 26, 0, -6, 0.8);

    at(b, .netting, tx, 3.6, tz, 0);

    at(b, .pallet, tx - 6, F[0], tz + 6, 0);
    at(b, .pallet, tx - 4.6, F[0], tz + 6, 0.1);
    at(b, .mixer, tx + 1.5, F[0], tz - 6.5, 1.2);
    at(b, .pallet, tx - 9, F[1], tz + 6.5, 0);
    at(b, .genset, tx - 6, F[1], tz - 1, half_pi);
    at(b, .timber, tx + 1, F[1], tz + 1.5, 0);
    at(b, .precast, tx - 6, F[2], tz + 4, 0);
    at(b, .drums, tx + 3, F[2], tz - 6.5, 0);
    at(b, .scafstack, tx + 0.5, F[3], tz + 2.5, half_pi);
    at(b, .bag, tx - 1, F[3], tz - 7.5, 0);
    at(b, .rebar, tx - 8.4, F[4], tz - 5.2, 0);
    at(b, .formwork, tx - 3, F[4], tz + 5, 0.12);
    at(b, .roofpour, tx, F[4] - 0.05, tz, 0);
    b.scenery.append(b.gpa, .{ .kind = kit.of(.tubes), .pos = vec(tx, 0, tz), .yaw = 0, .scale = 1 }) catch return;
    b.solid(.{ .box = .{ .min = vec(tx + 2, F[4] - 0.1, tz - 9), .max = vec(tx + 12, F[4] + 0.09, tz - 2.74) } });
    b.solid(.{ .box = .{ .min = vec(tx + 2.3, F[4], tz - 8.76), .max = vec(tx + 8.2, F[4] + 1.12, tz - 8.64) } });

    put(b, .genset, tx + 20, tz + 14, half_pi);
    put(b, .lamp, tx + 15, tz + 2, 0);
    put(b, .lamp, tx - 20, tz - 14, 0.4);
    put(b, .silo, tx + 30, tz - 4, 0);

    put(b, .precast, -19.5, 30, 0);
    put(b, .precast, -19.4, 27.7, 0.05);
    put(b, .scafstack, -25, 26.6, 0);
    put(b, .timber, -33.2, 31.5, 0);
    put(b, .scafstack, -50.5, 19.5, 0.04);

    put(b, .rebar, -24.6, 55.4, 0.05);

    put(b, .precast, -19.8, 55.2, 0);

    put(b, .skip, tx - 8, tz - 14, 0);
    put(b, .bag, tx - 4, tz - 13, 0);
    put(b, .pipes, tx + 8, tz - 16, 0);
    put(b, .blocks, tx + 16, tz - 20, 0);
    put(b, .spool, tx + 30, tz + 8, 0.6);
    put(b, .spool, tx + 31.6, tz + 9.2, 1.9);

    line(b, .barrier, -38, 36, -26, 36, 4);
    put(b, .cone, -20, 35.6, 0);
    line(b, .barrier, 30, 36, 38, 36, 4);
    run(b, .fence, 38, 10, 38, 34);
}

fn pp(b: *Builder, kind: K, dx: f32, dz: f32, yaw: f32) void {
    put(b, kind, pit_c[0] + dx * pit_k, pit_c[1] + dz * pit_k, yaw);
}

fn pitSite(b: *Builder) void {
    var x: f32 = pit[0] + 4;

    while (x < pit[2] - 3) : (x += 8) {
        structure(b, .pilewall, &S.pilewall, x, 0, pit[3] - 2.25, pi);
    }

    x = pit[0] + 2;

    while (x < pit[2] - 2) : (x += 3.4) {
        if (@mod(x - pit[0], 13.6) > 7) continue;

        b.putAt(kit.of(.tplate), vec(x, 0.02, pit[3] - 1), 0, 1.34);
    }

    b.solid(.{ .box = .{ .min = vec(pit[0], -0.6, pit[3] - 2.4), .max = vec(pit[2], 0.05, pit[3] + 0.2) } });

    x = pit[0] + 2;

    while (x < pit[2] - 2) : (x += 4.2) {
        if (@mod(x, 16.8) < 9) continue;

        put(b, .barrier, x, pit[3] + 1.4, 0);
    }

    for ([_]f32{ -8.4, -4.2, 4.2 }) |dz| put(b, .core, pit_c[0] - 12 * pit_k, pit_c[1] + dz, half_pi);

    for ([_]f32{ -6, 2.2 }) |dz| put(b, .formwork, pit_c[0] + 12 * pit_k, pit_c[1] + dz, -half_pi);

    put(b, .rebar, pit_c[0] - 5.4, pit_c[1] - 10 * pit_k, 0);

    pp(b, .core, -4, 2, 0);
    pp(b, .core, 4, -2, 0);
    pp(b, .skip, 18.0, -17.5, 0);
    pp(b, .genset, 19.2, 18, half_pi + 0.05);
    pp(b, .pallet, 8, 18, 0);
    pp(b, .bag, -14, 17, 0.3);
    pp(b, .pipes, -4, 18, 0);
    pp(b, .lamp, 19.6, -12.5, 0.6);
    putS(b, .spoil, pit_c[0] + 22 * pit_k, pit_c[1] + 2 * pit_k, 0.4, 2.4);
    putS(b, .spoil, pit_c[0] - 22 * pit_k, pit_c[1] + 14 * pit_k, 1.4, 2.0);

    put(b, .genset, pit[0] - 8, pit[3] - 6, 0);
    put(b, .lamp, pit[0] - 5, pit[3] + 6, 0.7);
    run(b, .fence, pit[0] - 3, pit[1] - 3, pit[0] - 3, ramp_z[0] - 4);
    run(b, .fence, pit[0] - 3, ramp_z[1] + 4, pit[0] - 3, pit[3] - 3);
    run(b, .fence, pit[2] + 3, pit[1] - 3, pit[2] + 3, pit[3] - 3);
    run(b, .fence, pit[0] - 3, pit[1] - 3, pit[2] + 3, pit[1] - 3);
    line(b, .barrier, ramp_x[0], ramp_z[0] - 3.5, ramp_x[0] + 12, ramp_z[0] - 3.5, 4);
}

fn frameSite(b: *Builder) void {
    const fx = frame_at[0];
    const fz = frame_at[1];

    structure(b, .frame, &S.frame, fx, 0, fz, 0);
    at(b, .pallet, fx + 6, 3.6, fz + 1, 0);
    at(b, .scafstack, fx + 8.8, 3.6, fz + 6, half_pi);
    b.putAt(kit.of(.vault), vec(fx + 5.8, 3.6, fz + 8.2), 0, 1.25);
    at(b, .pallet, fx + 6, 7.2, fz + 5, 0.3);
    at(b, .genset, fx + 9, 0, fz + 5, 0);
    at(b, .precast, fx + 4, 0, fz + 8.6, 0);
    at(b, .drums, fx + 14, 0, fz + 0.3, 0);
    put(b, .rebar, fx + 24, fz + 4, half_pi);
    put(b, .precast, fx + 6, fz - 12, half_pi);
    put(b, .precast, fx + 16, fz - 9, 0);
    put(b, .ibc, fx - 5.6, fz + 6.2, 0.35);
}

fn tower2Site(b: *Builder) void {
    const tx = tower2_at[0];
    const tz = tower2_at[1];
    const F = [_]f32{ 0.3, 3.9, 7.5, 11.1 };

    structure(b, .tower2, &S.tower2, tx, 0, tz, 0);
    b.scenery.append(b.gpa, .{ .kind = kit.of(.wraptubes), .pos = vec(tx, 0, tz), .yaw = 0, .scale = 1 }) catch return;
    at(b, .pallet, tx + 3, F[0], tz + 3, 0);
    at(b, .drums, tx - 2, F[0], tz - 1, 0);
    at(b, .timber, tx + 4, F[2], tz - 4, half_pi);
    at(b, .mixer, tx - 5, F[2], tz - 2, 0.6);
    at(b, .rebar, tx - 5, F[3], tz + 3, 0);
}

fn extras(b: *Builder) void {
    run(b, .hoarding, -36, 52, -12, 52);
    run(b, .hoarding, 12, 52, 36, 52);
    line(b, .barrier, 40, -10, 48, -10, 4);
}

fn containerYard(b: *Builder) void {
    for (stacks) |st| stackAt(b, st);

    put(b, .pipes, -60, -24, half_pi);
    put(b, .drums, -60, 12, 0);
    put(b, .pallet, -60, -6, 0);
    put(b, .pallet, -58.6, -6.2, 0.1);
    put(b, .timber, -60, 29.3, 0);
    structure(b, .crane, &S.crane, -62, 0, 36, 1.83);
}

fn plantYard(b: *Builder) void {
    put(b, .genset, 52, 24, pi);
    put(b, .rebar, 58, 24.4, pi + 0.1);
    put(b, .drums, 50, 14, half_pi);
}

fn roadside(b: *Builder) void {
    var z: f32 = -edge + 14;

    while (z < -48) : (z += 4) {
        if (@mod(z, 24) < 14) continue;

        put(b, .barrier, gate_x + 7, z, half_pi);
    }

    put(b, .sign, gate_x + 6.1, -48, half_pi);
}

const reserved = [_]Rect{
    .{ .x0 = -32, .z0 = -16, .x1 = 40, .z1 = 38 },
    .{ .x0 = -70, .z0 = 44, .x1 = -44, .z1 = 70 },
    .{ .x0 = 36, .z0 = 42, .x1 = 66, .z1 = 66 },
    .{ .x0 = 6, .z0 = -70, .x1 = 68, .z1 = -12 },
    .{ .x0 = -28, .z0 = -50, .x1 = 12, .z1 = -26 },
    .{ .x0 = -70, .z0 = -36, .x1 = -50, .z1 = 30 },
    .{ .x0 = -68, .z0 = 28, .x1 = -56, .z1 = 42 },
    .{ .x0 = -70, .z0 = -70, .x1 = -46, .z1 = -54 },
    .{ .x0 = 46, .z0 = 10, .x1 = 70, .z1 = 28 },
};

fn free(x: f32, z: f32, r: f32) bool {
    if (@abs(x) > edge - 6 or @abs(z) > edge - 6) return false;

    if (roadDist(x, z) < 7 + r) return false;

    for (reserved) |q| {
        if (x > q.x0 - r and x < q.x1 + r and z > q.z0 - r and z < q.z1 + r) return false;
    }

    return true;
}

fn clusterK(b: *Builder, x: f32, z: f32, yaw: f32, kind: usize) void {
    const c = @cos(yaw);
    const s = @sin(yaw);
    const P = struct { k: K, x: f32, z: f32, y: f32 = 0 };
    const sets = [8][]const P{
        &.{ .{ .k = .pallet, .x = -1, .z = 0 }, .{ .k = .pallet, .x = 0.3, .z = 0 }, .{ .k = .pallet, .x = -0.4, .z = 1.2 }, .{ .k = .bag, .x = 1.6, .z = 0.8 }, .{ .k = .bag, .x = 2.0, .z = -0.5 }, .{ .k = .drums, .x = -2.6, .z = 0.4 } },
        &.{ .{ .k = .blocks, .x = 0, .z = 0 }, .{ .k = .spool, .x = 0.5, .z = 1.9 }, .{ .k = .drums, .x = -2.4, .z = 1.5 } },
        &.{ .{ .k = .timber, .x = 0, .z = 0 }, .{ .k = .timber, .x = 0, .z = 2.2 }, .{ .k = .scafstack, .x = 0, .z = -2.1 }, .{ .k = .bag, .x = 2.8, .z = 1 } },
        &.{ .{ .k = .skip, .x = 0, .z = 0 }, .{ .k = .bag, .x = 2.6, .z = 0.2 }, .{ .k = .bag, .x = 2.4, .z = 1.3 }, .{ .k = .cone, .x = -2.6, .z = 1.2 }, .{ .k = .cone, .x = -2.2, .z = -1.2 } },
        &.{ .{ .k = .pipes, .x = 0, .z = 0 }, .{ .k = .pipes, .x = 0, .z = 2.6 }, .{ .k = .spool, .x = 2.8, .z = 1.2 } },
        &.{ .{ .k = .precast, .x = 0, .z = 0 }, .{ .k = .precast, .x = 0, .z = 0, .y = 0.9 }, .{ .k = .precast, .x = 0, .z = 1.8 }, .{ .k = .rebar, .x = 3.2, .z = 0.8 } },
        &.{ .{ .k = .box_blue, .x = 0, .z = 0 }, .{ .k = .drums, .x = 0, .z = 2.4 }, .{ .k = .pallet, .x = 2, .z = 2.2 }, .{ .k = .blocks, .x = -1, .z = -2.4 } },
        &.{ .{ .k = .genset, .x = 0, .z = 0 }, .{ .k = .vault, .x = 0, .z = 1.4 }, .{ .k = .lamp, .x = 2.6, .z = 0.4 }, .{ .k = .spool, .x = -2.4, .z = 0.6 } },
    };

    for (sets[kind]) |p| {
        const wx = x + p.x * c + p.z * s;
        const wz = z - p.x * s + p.z * c;

        if (p.k == .box_blue) {
            structure(b, .box_blue, &S.box_blue, wx, t.height(wx, wz), wz, yaw);

            continue;
        }

        b.putAt(kit.of(p.k), vec(wx, t.height(wx, wz) + p.y, wz), yaw + b.rng.range(-0.05, 0.05), 1);
    }
}

fn lp(b: *Builder, kind: K, cx: f32, cz: f32, yaw: f32, lx: f32, lz: f32, ly: f32, lyaw: f32, s: f32) void {
    const o = rot(yaw, lx, lz);
    const x = cx + o[0];
    const z = cz + o[1];

    b.putAt(kit.of(kind), vec(x, t.height(x, z) + ly, z), yaw + lyaw, s);
}

fn lbox(b: *Builder, cx: f32, cz: f32, yaw: f32, lx0: f32, lz0: f32, lx1: f32, lz1: f32, h: f32) void {
    const r = api.world.rotBox(cx, cz, yaw, lx0, lz0, lx1, lz1);
    const y = t.height(cx, cz);

    api.box(b, r[0], y - 0.5, r[1], r[2], y + h, r[3]);
}

fn lstruct(b: *Builder, kind: K, sol: []const [7]f32, cx: f32, cz: f32, yaw: f32, lx: f32, lz: f32, lyaw: f32) void {
    const o = rot(yaw, lx, lz);

    structure(b, kind, sol, cx + o[0], t.height(cx + o[0], cz + o[1]), cz + o[1], yaw + lyaw);
}

fn foundations(b: *Builder, cx: f32, cz: f32, yaw: f32) void {
    addPad(cx, cz, 9, 9, 0);

    var i: i32 = -1;

    while (i <= 1) : (i += 1) {
        var j: i32 = -1;

        while (j <= 1) : (j += 1) {
            const fi: f32 = @floatFromInt(i);
            const fj: f32 = @floatFromInt(j);

            lstruct(b, .starter, &S.starter, cx, cz, yaw, fi * 5.5, fj * 5.5, 0);
        }
    }

    lp(b, .rebarmat, cx, cz, yaw, -2.75, 0, 0.02, half_pi, 1);
    lp(b, .rebarmat, cx, cz, yaw, 2.75, 0, 0.02, half_pi, 1);
    lp(b, .formwork, cx, cz, yaw, 0, -8.2, 0, 0, 1);

    for ([_]f32{ -6, -2, 2, 6 }) |sx| {
        lp(b, .scaffold, cx, cz, yaw, sx, 8.2, 0, 0, 1);
    }

    lbox(b, cx, cz, yaw, -8, 7.5, 8, 8.9, 3.1);
    lp(b, .pallet, cx, cz, yaw, -8, -5, 0, 0.1, 1);
    lp(b, .bag, cx, cz, yaw, -7.6, -3.4, 0, 0.5, 1);
    lp(b, .rebar, cx, cz, yaw, 7.5, -4.5, 0, half_pi, 1);
}

fn yard(b: *Builder, cx: f32, cz: f32, yaw: f32) void {
    addPad(cx, cz, 9, 7.5, 1);

    const row = [_]K{ .wrap, .wrap, .ibc, .wrap, .ibc, .ibc, .wrap, .wrap, .wrap };
    var n: usize = 0;

    for ([_]f32{-3.8}) |lz| {
        var lx: f32 = -6;

        while (lx <= 6) : (lx += 2) {
            const k2 = row[(n * 5 + @as(usize, @intFromFloat(lz + 10))) % row.len];

            n += 1;
            lp(b, k2, cx, cz, yaw, lx, lz, 0, b.rng.range(-0.06, 0.06), 1);
        }
    }

    lp(b, .precast, cx, cz, yaw, -5, 1.6, 0, 0, 1);
    lp(b, .precast, cx, cz, yaw, -5, 1.6, 0.9, 0.04, 1);
    lp(b, .timber, cx, cz, yaw, 5.5, 1.6, 0, 0, 1);
    lp(b, .scafstack, cx, cz, yaw, -5, 5, 0, 0, 1);
    lp(b, .spool, cx, cz, yaw, 0, 5, 0, 0.3, 1);
    lp(b, .bag, cx, cz, yaw, 4, 5, 0, 0.2, 1);
    lp(b, .bag, cx, cz, yaw, 5.4, 5.3, 0, 0.9, 1);

    var lx: f32 = -8;

    while (lx <= 8) : (lx += 4) lp(b, .pedbar, cx, cz, yaw, lx, -7.4, 0, 0, 1);

    lbox(b, cx, cz, yaw, -9, -7.6, 9, -7.2, 1.1);
}

fn cabinRow(b: *Builder, cx: f32, cz: f32, yaw: f32) void {
    addPad(cx, cz, 10, 7, 2);

    for ([_]f32{ -6.5, -2.2, 2.1 }) |lx| lp(b, .sitecabin, cx, cz, yaw, lx, -1, 0, 0, 1);

    var i: u32 = 0;

    while (i < 3) : (i += 1) lp(b, .toilet, cx, cz, yaw, 6 + @as(f32, @floatFromInt(i)) * 1.4, -3.5, 0, 0, 1);

    lp(b, .genset, cx, cz, yaw, 7, 2, 0, half_pi, 1);
    lp(b, .sandbags, cx, cz, yaw, -4, 5.4, 0, 0, 1);
    lp(b, .sandbags, cx, cz, yaw, 2, 5.4, 0, 0.05, 1);
    lp(b, .sign, cx, cz, yaw, 8, 5.4, 0, 0, 1);
    lp(b, .ibc, cx, cz, yaw, -9, 3, 0, 0.2, 1);
    lp(b, .drums, cx, cz, yaw, -9, 5.4, 0, 0, 1);
}

fn steelBay(b: *Builder, cx: f32, cz: f32, yaw: f32, tall: bool) void {
    const sc: f32 = 1.5;
    const h: f32 = 3.095 * sc;
    const lv: usize = if (tall) 3 else 2;

    addPad(cx, cz, 8, 8, 0);

    for ([_]f32{ -3, 3 }) |lx| {
        for ([_]f32{ -3, 3 }) |lz| {
            var l: usize = 0;

            while (l < lv) : (l += 1) {
                if (l == lv - 1 and lx > 0 and lz > 0) continue;

                lp(b, .framebay, cx, cz, yaw, lx, lz, @as(f32, @floatFromInt(l)) * h, 0, sc);
            }
        }
    }

    for ([_]f32{ -5.8, -0.2, 5.8 }) |px| {
        for ([_]f32{ -5.8, -0.2, 5.8 }) |pz| lbox(b, cx, cz, yaw, px - 0.25, pz - 0.25, px + 0.25, pz + 0.25, h * @as(f32, @floatFromInt(lv)));
    }

    lp(b, .scaffold, cx, cz, yaw, -4, -7.2, 0, 0, 1);
    lp(b, .scaffold, cx, cz, yaw, 0, -7.2, 0, 0, 1);
    lp(b, .scaffold, cx, cz, yaw, -4, -7.2, 3.1, 0, 1);
    lp(b, .gantry, cx, cz, yaw, 3.5, -7.6, 0, 0, 1);
    lbox(b, cx, cz, yaw, -6, -7.9, 2, -6.5, 6.2);

    for ([_]f32{ 1.6, 5.4 }) |gx| lbox(b, cx, cz, yaw, gx - 0.2, -9.5, gx + 0.2, -5.7, 4.2);

    lp(b, .precast, cx, cz, yaw, 0, 0, 0, 0.1, 1);
    lp(b, .wrap, cx, cz, yaw, -3, 2, 0, 0, 1);
    lp(b, .ibc, cx, cz, yaw, 2.5, -2, 0, 0.3, 1);
}

fn boxStack(b: *Builder, cx: f32, cz: f32, yaw: f32) void {
    const kinds = [_]K{ .box_red, .box_blue, .box_green };
    var i: usize = 0;

    addPad(cx, cz, 8, 7, 2);

    for ([_]f32{ -3.2, 0, 3.2 }) |lz| {
        const k2 = kinds[(i + @as(usize, @intFromFloat(b.rng.range(0, 2.99)))) % 3];
        const n: u32 = if (i == 1) 2 else 1;
        var lvl: u32 = 0;

        i += 1;

        while (lvl < n) : (lvl += 1) {
            const o = rot(yaw, -1, lz);
            const x = cx + o[0];
            const z = cz + o[1];

            structure(b, k2, boxSolids(k2), x, t.height(x, z) + @as(f32, @floatFromInt(lvl)) * box_step, z, yaw + (if (lvl > 0) b.rng.range(-0.003, 0.003) else 0));
        }
    }

    lp(b, .skip, cx, cz, yaw, 6, -4, 0, half_pi, 1);
    lp(b, .ibc, cx, cz, yaw, 6, 1, 0, 0.1, 1);
    lp(b, .ibc, cx, cz, yaw, 6, 2.3, 0, -0.1, 1);
    lp(b, .wrap, cx, cz, yaw, 6.2, 4.4, 0, 0, 1);
    lp(b, .drums, cx, cz, yaw, 6.3, 6.8, 0, 0, 1);
}

fn earthBank(b: *Builder, cx: f32, cz: f32, yaw: f32) void {
    addPad(cx, cz, 8, 6, 3);
    lp(b, .spoil, cx, cz, yaw, -2, 1, -0.3, 0.4, 2.2);
    lp(b, .sandbags, cx, cz, yaw, -2, -5, 0, 0, 1);
    lp(b, .tplate, cx, cz, yaw, 3, -1, 0.02, 0.2, 1.4);
    lp(b, .cone, cx, cz, yaw, 5.15, -1.5, 0, 0, 1);
    lp(b, .cone, cx, cz, yaw, 1.5, 0.9, 0, 0, 1);
    lp(b, .lights, cx, cz, yaw, -7, 4, 0, 0, 1);
}

fn modules(b: *Builder) void {
    foundations(b, -24, 62, 0);
    cabinRow(b, 22, 62, pi);
    steelBay(b, -2, -60, 0, true);
    earthBank(b, -30, -24, 0);

    for ([_][4]f32{ .{ -36, -4, 0, 4 }, .{ -36.5, 26, half_pi, 2 }, .{ 30, 44.5, 0, 5 }, .{ 54, 34, half_pi, 1 } }) |q| clusterK(b, q[0], q[1], q[2], @intFromFloat(q[3]));
}

fn pitCover(b: *Builder) void {
    const fy = pit_floor;

    for ([_][3]f32{ .{ -21, 20, 0 }, .{ 12.5, -14.5, 0.3 }, .{ 7, 14, 0 }, .{ -19, -4, half_pi } }) |q| pp(b, .sandbags, q[0], q[1], q[2]);

    for ([_][2]f32{ .{ -15, 10 }, .{ -14.4, 8.1 } }) |q| pp(b, .ibc, q[0], q[1], 0.2);

    for ([_][2]f32{ .{ 8.7, -17.5 }, .{ 10.3, -17.5 } }) |q| pp(b, .wrap, q[0], q[1], 0);

    const bays = [_][2]f32{ .{ pit_c[0] - 9 * pit_k, pit_c[1] - 20 * pit_k }, .{ pit_c[0] + 15 * pit_k, pit_c[1] + 18 * pit_k } };

    b.putAt(kit.of(.framebay), vec(bays[0][0], fy, bays[0][1]), 0, 1.5);
    b.putAt(kit.of(.framebay), vec(bays[1][0], fy, bays[1][1]), half_pi, 1.5);

    for (bays) |c| {
        for ([_]f32{ -2.8, 2.8 }) |ox| {
            for ([_]f32{ -2.8, 2.8 }) |oz| api.box(b, c[0] + ox - 0.2, fy - 0.5, c[1] + oz - 0.2, c[0] + ox + 0.2, fy + 4.6, c[1] + oz + 0.2);
        }
    }

    const sx = pit_c[0] - 13;
    const sz = pit[3] - 3.94;

    for ([_]f32{ -4, 0, 4 }) |dx| {
        b.putAt(kit.of(.scaffold), vec(sx + dx, fy, sz), 0, 1);
        b.putAt(kit.of(.scaffold), vec(sx + dx, fy + 3.1, sz), 0, 1);
    }

    api.box(b, sx - 6, fy - 0.5, sz - 0.8, sx + 6, fy + 6.2, sz + 0.8);
}

fn roadDressing(b: *Builder) void {
    for (roads) |r| {
        const dx = r[2] - r[0];
        const dz = r[3] - r[1];
        const len = @sqrt(dx * dx + dz * dz);
        const ux = dx / len;
        const uz = dz / len;
        const yaw = -std.math.atan2(dz, dx);
        var d: f32 = 8;
        var n: u32 = 0;

        while (d < len - 6) : (d += b.rng.range(30, 40)) {
            n += 1;

            for ([_]f32{ -1, 1 }) |side| {
                if ((n + @as(u32, @intFromFloat(side + 1))) % 2 == 0) continue;

                const off = side * b.rng.range(9, 11.5);
                const x = r[0] + ux * d - uz * off;
                const z = r[1] + uz * d + ux * off;

                if (!free(x, z, 1.8) or moundAt(x, z).h > 0.1) continue;

                const pick = b.rng.next();

                if (n % 3 == 0) {
                    put(b, .lamp, x, z, yaw);
                } else if (pick < 0.16) {
                    put(b, .wrap, x - ux * 0.6, z - uz * 0.6, yaw);
                    put(b, .wrap, x + ux * 0.6, z + uz * 0.6, yaw + 0.05);
                    put(b, .ibc, x + ux * 1.9, z + uz * 1.9, yaw);
                } else if (pick < 0.3) {
                    put(b, .sandbags, x, z, yaw);
                } else if (pick < 0.42) {
                    put(b, .pedbar, x - ux, z - uz, yaw);
                    put(b, .pedbar, x + ux, z + uz, yaw);
                    put(b, .cone, x + ux * 2.4, z + uz * 2.4, 0);
                } else if (pick < 0.54) {
                    put(b, .pipes, x, z, yaw);
                } else if (pick < 0.64) {
                    put(b, .blocks, x, z, yaw);
                } else if (pick < 0.72) {
                    put(b, .pallet, x, z, yaw);
                    put(b, .bag, x + ux * 1.6, z + uz * 1.6, 0.3);
                } else if (pick < 0.8) {
                    put(b, .skip, x, z, yaw);
                } else if (pick < 0.86) {
                    put(b, .genset, x, z, yaw);
                }
            }
        }
    }
}

fn decals(b: *Builder) void {
    // Keep the existing gravel in its graded location. Damp patches and
    // tyre ruts are part of the terrain colour and need no overlay mesh.
    b.put(kit.of(.gravel), 4.873459, 26.363098, 3.241249, 1.494979);
    b.put(kit.of(.gravel), -27.415901, 57.353043, 3.1501913, 0.92455286);
}

fn pedRun(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    line(b, .pedbar, x0, z0, x1, z1, 2.05);
    put(b, .cone, x0 + (x0 - x1) * 0.04, z0 + (z0 - z1) * 0.04, 0);
    put(b, .cone, x1 + (x1 - x0) * 0.04, z1 + (z1 - z0) * 0.04, 0);
}

fn haulEdges(b: *Builder) void {
    pedRun(b, -28, 46.4, -16, 46.4);
    pedRun(b, -4, 46.4, 8, 46.4);
    pedRun(b, -10, 34.2, 4, 34.2);
    pedRun(b, 50.4, -1, 50.4, 7);
    pedRun(b, -37.6, 8, -37.6, 20);
    pedRun(b, -50.6, -46, -50.6, -36);
    line(b, .barrier, 50.4, 30, 50.4, 38, 4);
    line(b, .barrier, -37.6, -30, -37.6, -22, 4);
}

fn pitRim(b: *Builder) void {
    for ([_][3]f32{ .{ 68.3, -58, 1.25 }, .{ 68.4, -47, 1.1 }, .{ 68.2, -35, 1.3 }, .{ 68.5, -25, 1.0 } }) |q| putS(b, .sand, q[0], q[1], q[0] * 0.3 + q[1], q[2]);

    for ([_][3]f32{ .{ 18, -69.6, 1.0 }, .{ 30, -69.4, 1.15 }, .{ 45, -69.7, 0.95 }, .{ 57, -69.5, 1.1 } }) |q| putS(b, .sand, q[0], q[1], q[0] * 0.7, q[2]);

    putS(b, .sand, 5.2, -60, 0.8, 1.3);
    putS(b, .sand, 4.6, -54.5, 2.1, 1.0);
    lp(b, .tplate, 66.5, -41, half_pi, 0, 0, 0.02, 0, 1.4);
    lp(b, .tplate, 66.5, -30, half_pi, 0, 0, 0.02, 0.1, 1.4);
}

fn craneFeet(b: *Builder) void {
    const yaw: f32 = 0.8;

    lp(b, .pallet, 26, -6, yaw, 5.4, -1.2, 0, 0, 1);
    lp(b, .pallet, 26, -6, yaw, 5.4, 0.1, 0, 0.08, 1);
    lp(b, .bag, 26, -6, yaw, 5.6, 1.5, 0, 0.3, 1);
    lp(b, .ibc, 26, -6, yaw, -5.6, 1.5, 0, 0, 1);
    lp(b, .cone, 26, -6, yaw, 4.6, 4.6, 0, 0, 1);
    lp(b, .cone, 26, -6, yaw, -4.6, -4.6, 0, 0, 1);
    lp(b, .tplate, 26, -6, yaw, 0, 5.2, 0.02, 0, 1.4);

    lp(b, .ibc, -62, 36, 1.83, 5.2, -1.2, 0, 0, 1);
    lp(b, .ibc, -62, 36, 1.83, 5.2, 0.1, 0, 0.1, 1);
    lp(b, .wrap, -62, 36, 1.83, 5.3, -2.6, 0, 0, 1);
    lp(b, .cone, -62, 36, 1.83, -4.8, 4.4, 0, 0, 1);
}

fn frameDressing(b: *Builder) void {
    const fx = frame_at[0];
    const fz = frame_at[1];

    for ([_][3]f32{ .{ 3, -3.6, 0 }, .{ 4.1, -3.6, 0.1 }, .{ 5.2, -3.5, -0.05 } }) |q| lp(b, .wrap, fx, fz, 0, q[0], q[1], 0, q[2], 1);

    lp(b, .ibc, fx, fz, 0, 7, -3.6, 0, 0.1, 1);
    lp(b, .sandbags, fx, fz, 0, 12.5, -3.4, 0, 0, 1);
    lp(b, .pallet, fx, fz, 0, -4, 3, 0, 0.2, 1);
    lp(b, .bag, fx, fz, 0, -4.2, 4.4, 0, 0.5, 1);
    lp(b, .scafstack, fx, fz, 0, 20.4, 4, 0, half_pi, 1);
}

fn yardDressing(b: *Builder) void {
    for ([_][4]f32{ .{ -65, -11, 0, 0 }, .{ -63.6, -10.4, 0.2, 1 }, .{ -65, 2.5, 0, 2 }, .{ -63.7, 2.6, 0.1, 2 }, .{ -64.6, 3.8, 0.4, 3 }, .{ -54.6, -9.6, 0, 4 }, .{ -55.85, -9.6, 0.1, 4 }, .{ -55, 13, half_pi, 5 }, .{ -65.2, 13.2, 0, 1 } }) |q| {
        const kind: K = switch (@as(u8, @intFromFloat(q[3]))) {
            0, 1 => .ibc,
            2 => .pallet,
            3 => .bag,
            4 => .wrap,
            else => .skip,
        };

        put(b, kind, q[0], q[1], q[2]);
    }
}

fn rebarYard(b: *Builder, cx: f32, cz: f32) void {
    addPad(cx, cz, 8, 5, 2);

    for ([_][4]f32{ .{ -5, -1, 0, 0 }, .{ -0.2, -0.9, -0.05, 0 }, .{ 3.2, -0.7, 0, 1 }, .{ -4, 2.6, half_pi, 2 }, .{ 1, 2.8, 0, 3 }, .{ 2.3, 2.9, 0.1, 3 }, .{ 5.6, 2.4, 0.5, 4 } }) |q| {
        const kind: K = switch (@as(u8, @intFromFloat(q[3]))) {
            0 => .rebar,
            1 => .precast,
            2 => .timber,
            3 => .pallet,
            else => .bag,
        };

        lp(b, kind, cx, cz, 0, q[0], q[1], 0, q[2], 1);
    }

    lp(b, .precast, cx, cz, 0, 3.2, -0.7, 0.9, 0.06, 1);
}

fn detail(b: *Builder) void {
    rebarYard(b, -24, 62);
    yard(b, 20, 62, 0);
    boxStack(b, -14, -60, 0);
    earthBank(b, -30, -24, 0);

    for ([_][4]f32{ .{ -36.5, 26, half_pi, 2 }, .{ 30, 44.5, 0, 5 }, .{ 54, 34, half_pi, 1 } }) |q| clusterK(b, q[0], q[1], q[2], @intFromFloat(q[3]));

    haulEdges(b);
    pitRim(b);
    craneFeet(b);
    frameDressing(b);
    yardDressing(b);
    put(b, .scafstack, 37.5, -53.8, 0.1);
    put(b, .rebar, 49.5, -22.8, 0);
    put(b, .lamp, 9.1, 50.2, -1.0);
    clutter(b);
}

fn strew(b: *Builder, kind: K, x: f32, z: f32, yaw: f32, s: f32, sink: f32) void {
    b.scenery.append(b.gpa, .{ .kind = kit.of(kind), .pos = vec(x, t.height(x, z) - sink, z), .yaw = yaw, .scale = s }) catch return;
}

const Rubble = struct { r: Rect, n: i32, top: f32, mixed: bool = false };

const rubble_fields = [_]Rubble{
    .{ .r = .{ .x0 = 14, .z0 = -64, .x1 = 61, .z1 = -55.5 }, .n = 74, .top = 1.5 },
    .{ .r = .{ .x0 = 53.5, .z0 = -62, .x1 = 62, .z1 = -20 }, .n = 58, .top = 1.6 },
    .{ .r = .{ .x0 = -18, .z0 = -47.5, .x1 = 14, .z1 = -43 }, .n = 24, .top = 1.0 },
    .{ .r = .{ .x0 = -18, .z0 = -33, .x1 = 14, .z1 = -28.5 }, .n = 24, .top = 1.0 },
    .{ .r = .{ .x0 = -14, .z0 = 56.5, .x1 = -2, .z1 = 67.5 }, .n = 34, .top = 0.7 },
    .{ .r = .{ .x0 = -16, .z0 = 48, .x1 = 6, .z1 = 57 }, .n = 13, .top = 0.75 },
    .{ .r = .{ .x0 = -43, .z0 = -14, .x1 = -36.6, .z1 = 14 }, .n = 14, .top = 0.55 },
    .{ .r = .{ .x0 = 22, .z0 = 57, .x1 = 39, .z1 = 70 }, .n = 12, .top = 0.6 },
    .{ .r = .{ .x0 = -36, .z0 = 41, .x1 = 30, .z1 = 50 }, .n = 18, .top = 0.45 },
    .{ .r = .{ .x0 = 19, .z0 = -58, .x1 = 54, .z1 = -54.4 }, .n = 90, .top = 1.0, .mixed = true },
    .{ .r = .{ .x0 = 51.8, .z0 = -57, .x1 = 56, .z1 = -20 }, .n = 90, .top = 1.0, .mixed = true },
    .{ .r = .{ .x0 = 56, .z0 = -60, .x1 = 61.5, .z1 = -24 }, .n = 46, .top = 0.9, .mixed = true },
    .{ .r = .{ .x0 = -16.5, .z0 = 54.5, .x1 = 0.5, .z1 = 69.5 }, .n = 115, .top = 0.75, .mixed = true },
    .{ .r = .{ .x0 = -22, .z0 = 57, .x1 = -14, .z1 = 67 }, .n = 26, .top = 0.5, .mixed = true },
    .{ .r = .{ .x0 = -43.5, .z0 = -4, .x1 = -36.5, .z1 = 10 }, .n = 30, .top = 0.3, .mixed = true },
    .{ .r = .{ .x0 = -20, .z0 = 47, .x1 = 0, .z1 = 56 }, .n = 34, .top = 0.55, .mixed = true },
    .{ .r = .{ .x0 = 24, .z0 = 60, .x1 = 40, .z1 = 69 }, .n = 34, .top = 0.35, .mixed = true },
};

fn clutter(b: *Builder) void {
    for ([_]f32{ -30.5, -22, -13, -4, 5, 14, 23, 35 }) |x| strew(b, .lanepost, x, 44.5, x * 0.7, 1, 0);

    for ([_]f32{ -15, -6, 3, 12, 21 }) |x| strew(b, .lanepost, x, 35.4, x * 0.9, 1, 0);

    for ([_][3]f32{ .{ 20, -59.5, 0.3 }, .{ 27, -60.6, 1.9 }, .{ 34, -58.8, -0.5 }, .{ 41, -60.4, 0.8 }, .{ 47, -58.4, 0.1 }, .{ 53, -57.6, 1.2 }, .{ 56.6, -50, -0.3 }, .{ 57.2, -40, 0.9 }, .{ 56.2, -31, 0.4 } }) |q| strew(b, .peg, q[0], q[1], q[2], 1.15, 0.04);

    for ([_][3]f32{ .{ 50.3, -49.2, 2.6 }, .{ 17, 11.2, 0.4 }, .{ -17.9, -4.9, 0.2 }, .{ 6.4, 50.2, 2.9 }, .{ 22.6, 23.4, 1.1 } }) |q| strew(b, .cable, q[0], q[1], q[2], 1, 0);

    for ([_][2]f32{ .{ -31, 50.7 }, .{ -14.5, 50.9 }, .{ 16.2, 50.8 }, .{ 30.6, 50.7 } }) |q| strew(b, .weight, q[0], q[1], q[0], 1, 0.02);

    for (rubble_fields, 0..) |f, k| {
        const seed: i32 = @intCast(k * 977 + 13);
        var i: i32 = 0;

        while (i < f.n) : (i += 1) {
            const x = f.r.x0 + (f.r.x1 - f.r.x0) * hash2(i + seed, 3);
            const z = f.r.z0 + (f.r.z1 - f.r.z0) * hash2(i + seed, 11);
            const pick = hash2(i + seed, 29);
            const s = if (!f.mixed) 0.2 + f.top * pick * pick * pick else if (pick < 0.62) 0.16 + pick * 0.18 else if (pick < 0.92) f.top * (0.36 + (pick - 0.62) * 0.8) else f.top * (0.8 + (pick - 0.92) * 5);

            const up = t.normal(x, z).y;
            const lean = @sqrt(@max(0, 1 - up * up)) / @max(up, 0.3);

            strew(b, if (hash2(i + seed, 37) < 0.55) .stone_a else .stone_b, x, z, pick * 61, s, s * (0.10 + 0.22 * lean));
        }
    }
}

fn build(b: *Builder) void {
    pad_n = 0;
    perimeter(b);
    core(b);
    pitSite(b);
    frameSite(b);
    tower2Site(b);
    extras(b);
    containerYard(b);
    plantYard(b);
    roadside(b);

    roadDressing(b);
    pitCover(b);
    decals(b);
    detail(b);
}

fn spots(gpa: std.mem.Allocator) void {
    api.world.autoSpots(gpa, .{ .loot = 48, .vehicles = 6 });
}
