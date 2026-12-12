const std = @import("std");
const api = @import("api.zig");
const k = @import("racing_kit.zig");

const tr = api.terrain;
const wd = api.world;
const Builder = api.Builder;
const Kind = api.Kind;
const Vec3 = api.Vec3;
const vec = api.vec;
const half_pi = api.half_pi;
const shade = api.shade;
const kit = k.kit;
const K = k.K;
const pi = std.math.pi;

pub const def: api.Def = .{
    .name = "Highway",
    .note = "Desert town inside a road circuit",
    .runway = .{ 0, -54, 34, 7.5 },
    .tint = .{ 214, 120, 72 },
    .facet = 2.0,
    .height = height,
    .ground = groundColor,
    .road = roadDist,
    .build = build,
    .spots = setSpots,
    .props = &k.table,
    .palette = .{
        .sun_dir = .{ 0.5, 0.62, 0.6 },
        .sun_tint = .{ 1.2, 1.02, 0.82 },
        .grade_tint = .{ 1.01, 1, 0.98 },
        .grade_sat = 1.3,
        .fog = 0.0028,
        .fog_color = .{ 0.86, 0.82, 0.76 },
        .amb_sky = .{ 0.94, 0.98, 1.12 },
        .amb_ground = .{ 0.94, 0.76, 0.56 },
        .shade_tint = .{ 0.9, 0.9, 1.06 },
        .zenith = .{ 0.1, 0.3, 0.62 },
        .ao = 0.75,
        .sun_light = .{ 0.91, 0.79, 0.64 },
        .sky_fill = .{ 0.63, 0.68, 0.74 },
        .ground_fill = .{ 0.64, 0.60, 0.53 },
        .haze = 0.3,
        .fog_start = 40,
        .cloud_horizon = 0.21,
    },
    .backdrop = .{ 194, 152, 114 },
    .floor_y = -4,
    .grip = 0.8,
    .scatter = .{ .flowers = 0, .litter = 0, .pebbles = 0.5 },
    .layers = true,
    .uv_scale = 64,
};

pub const combat_palette: api.Palette = .{
    .sun_dir = .{ 0.55, 0.48, 0.68 },
    .sun_tint = .{ 1.23, 1.01, 0.82 },
    .grade_tint = .{ 1.01, 1, 0.98 },
    .grade_sat = 1.22,
    .fog = 0.0033,
    .fog_color = .{ 0.83, 0.77, 0.70 },
    .amb_sky = .{ 0.91, 1.02, 1.12 },
    .amb_ground = .{ 0.94, 0.79, 0.65 },
    .shade_tint = .{ 0.93, 0.98, 1.07 },
    .zenith = .{ 0.13, 0.36, 0.59 },
    .ao = def.palette.ao,
    .sun_light = .{ 0.91, 0.76, 0.61 },
    .sky_fill = .{ 0.64, 0.70, 0.77 },
    .ground_fill = .{ 0.65, 0.61, 0.53 },
    .haze = 0.38,
    .fog_start = 37,
    .cloud_horizon = 0.21,
};

const route = @import("racing_route.zig");
const hx = route.hx;
const hz = route.hz;
const corner = route.corner;
const trackPoint = route.point;
const trackLength = route.length;
const track_w: f32 = 7.5;
const street_w: f32 = 6;

fn trackSd(x: f32, z: f32) f32 {
    const qx = @abs(x) - (hx - corner);
    const qz = @abs(z) - (hz - corner);
    const ox = @max(qx, 0);
    const oz = @max(qz, 0);

    return @sqrt(ox * ox + oz * oz) + @min(@max(qx, qz), 0) - corner;
}

fn trackDist(x: f32, z: f32) f32 {
    return @abs(trackSd(x, z));
}

fn streetDist(x: f32, z: f32) f32 {
    var d: f32 = 1000;

    if (@abs(z) < hz) d = @min(d, @abs(x));

    if (@abs(x) < hx) d = @min(d, @abs(z));

    return d;
}

fn roadDist(x: f32, z: f32) f32 {
    return @min(@max(trackDist(x, z) - track_w, 0), @max(streetDist(x, z) - street_w, 0));
}

fn height(x: f32, z: f32) f32 {
    const sd = trackSd(x, z);
    const outside = tr.smooth(12, 40, sd);
    const dunes = (tr.fbm(x * 0.02 + 5, z * 0.02 - 3) - 0.35) * 7 * outside;
    const edge = tr.smooth(tr.play - 2, tr.half - 6, @max(@abs(x), @abs(z))) * 12;
    const town = (tr.fbm(x * 0.01, z * 0.01) - 0.5) * 0.8 * (1 - outside);

    return @max(dunes, 0) + edge + town;
}

const ground_extent: f32 = 104;
const ground_size: usize = 384;
const ground_paint = @embedFile("racing_ground.rgb");

fn groundColor(x: f32, z: f32) api.Rgb {
    const last = ground_size - 1;
    const scale = @as(f32, @floatFromInt(last)) / (2 * ground_extent);
    const u = std.math.clamp((x + ground_extent) * scale, 0, @as(f32, @floatFromInt(last)));
    const v = std.math.clamp((z + ground_extent) * scale, 0, @as(f32, @floatFromInt(last)));
    const i: usize = @min(@as(usize, @intFromFloat(u)), last - 1);
    const j: usize = @min(@as(usize, @intFromFloat(v)), last - 1);
    const fx = u - @as(f32, @floatFromInt(i));
    const fz = v - @as(f32, @floatFromInt(j));
    const top = (j * ground_size + i) * 3;
    const bottom = top + ground_size * 3;
    var result: [3]f32 = undefined;

    for (0..3) |channel| {
        const a: f32 = @floatFromInt(ground_paint[top + channel]);
        const b: f32 = @floatFromInt(ground_paint[top + 3 + channel]);
        const c: f32 = @floatFromInt(ground_paint[bottom + channel]);
        const d: f32 = @floatFromInt(ground_paint[bottom + 3 + channel]);
        result[channel] = std.math.lerp(std.math.lerp(a, b, fx), std.math.lerp(c, d, fx), fz);
    }

    return shade(result, contact(x, z));
}

const max_shadow = 400;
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

    return 0.7 + 0.3 * tr.smooth(0, 2.4, best);
}

var occ: [420 * 420]u8 = undefined;

fn occIndex(x: f32, z: f32) ?usize {
    const ix: i32 = @intFromFloat(@floor(x + 210));
    const iz: i32 = @intFromFloat(@floor(z + 210));

    if (ix < 0 or iz < 0 or ix >= 420 or iz >= 420) return null;

    return @intCast(iz * 420 + ix);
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

fn loot(b: *Builder, x: f32, z: f32) void {
    loot_list.append(b.gpa, vec(x, tr.height(x, z) + 0.1, z)) catch {};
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

fn putS(b: *Builder, e: K, x: f32, z: f32, yaw: f32, s: f32) void {
    b.put(of(e), x, z, yaw, s);
}

fn putAt(b: *Builder, e: K, x: f32, y: f32, z: f32, yaw: f32) void {
    b.putAt(of(e), vec(x, y, z), yaw, 1);
}

fn circuit(b: *Builder) void {
    const total = trackLength();
    var t: f32 = 0;
    var n: u32 = 0;

    while (t < total) : (t += 4) {
        n += 1;

        const p = trackPoint(t);
        const yaw = -p[2];
        const nx = @sin(p[2]);
        const nz = -@cos(p[2]);
        const bend = @abs(@mod(p[2] + 0.01, half_pi)) > 0.02;
        const ox = p[0] - nx * (track_w + 0.6);
        const oz = p[1] - nz * (track_w + 0.6);
        const ix = p[0] + nx * (track_w + 0.6);
        const iz = p[1] + nz * (track_w + 0.6);

        if (bend) {
            b.putAt(of(.kerb), vec(ix, tr.height(ix, iz) + 0.02, iz), yaw, 1);
            b.putAt(of(.kerb), vec(ox, tr.height(ox, oz) + 0.02, oz), yaw, 1);
        } else {
            const gx = p[0] - nx * (track_w + 3);
            const gz = p[1] - nz * (track_w + 3);

            if (!(@abs(p[0]) < stand_half + 3 and p[1] < 0)) {
                b.putAt(of(.rail), vec(gx, tr.height(gx, gz), gz), yaw, 1);
                box(b, gx - @abs(@cos(p[2])) * 2 - 0.2, tr.height(gx, gz) - 0.5, gz - @abs(@sin(p[2])) * 2 - 0.2, gx + @abs(@cos(p[2])) * 2 + 0.2, tr.height(gx, gz) + 0.9, gz + @abs(@sin(p[2])) * 2 + 0.2);
            }

            if (n % 5 == 0) {
                const lx = p[0] + nx * (track_w + 2);
                const lz = p[1] + nz * (track_w + 2);

                if (!taken(lx, lz, 1)) putAt(b, .lamp, lx, tr.height(lx, lz), lz, yaw + pi);
            }
        }

        if (n % 3 == 0) {
            const mx = p[0];
            const mz = p[1];

            if (streetDist(mx, mz) > street_w + 1) b.putAt(of(.line), vec(mx, tr.height(mx, mz) + 0.01, mz), yaw, 1);
        }

        claimRect(p[0] - track_w, p[1] - track_w, p[0] + track_w, p[1] + track_w);
    }

    tyreWalls(b);
    putAt(b, .start, 0, tr.height(0, -hz) + 0.015, -hz, half_pi);

    for ([_]f32{ -8.5, 8.5 }) |o| putAt(b, .flag, 0, tr.height(0, -hz + o), -hz + o, 0);

    for ([_][2]f32{ .{ -12, -3.5 }, .{ -18, 3.5 }, .{ -24, -3.5 }, .{ -30, 3.5 }, .{ -36, -3.5 }, .{ -42, 3.5 } }) |g| {
        park_list.append(b.gpa, .{ .pos = vec(g[0], tr.height(g[0], -hz + g[1]), -hz + g[1]), .yaw = half_pi }) catch {};
    }

    for ([_][2]f32{ .{ hx, 0 }, .{ -hx, 0 }, .{ 0, hz }, .{ 0, 32 }, .{ 32, 0 } }) |g| park_list.append(b.gpa, .{ .pos = vec(g[0], tr.height(g[0], g[1]), g[1]), .yaw = if (g[0] == 0) half_pi else 0 }) catch {};
}

const trap_out: f32 = track_w + 8;

fn bendOf(x: f32, z: f32) bool {
    return @abs(x) > hx - corner and @abs(z) > hz - corner;
}

fn tyreWalls(b: *Builder) void {
    const r = corner + trap_out + 0.8;

    for ([_][2]f32{ .{ 1, 1 }, .{ -1, 1 }, .{ -1, -1 }, .{ 1, -1 } }) |q| {
        const cx = q[0] * (hx - corner);
        const cz = q[1] * (hz - corner);
        const a0 = std.math.atan2(q[1], q[0]) - half_pi / 2.0;

        const step = 4.05 / r;
        var a = a0 + half_pi / 2.0 - half_pi / 2.0 + 0.1;

        while (a < a0 + half_pi - 0.1) : (a += step) {
            const x = cx + @cos(a) * r;
            const z = cz + @sin(a) * r;

            if (!api.inArena(x, z, 1)) continue;

            const y = tr.height(x, z);

            putAt(b, .tyrewall, x, y, z, -a - half_pi);
            box(b, x - 1.2, y - 0.5, z - 1.2, x + 1.2, y + 0.9, z + 1.2);
        }
    }
}

const stand_half: f32 = 36;

fn grandstand(b: *Builder) void {
    const z: f32 = -hz - track_w - 6;
    var x: f32 = -stand_half;

    while (x <= stand_half) : (x += 1) {
        if (@abs(x) < 3) continue;

        putAt(b, .stand, x, tr.height(x, z), z, 0);
        putAt(b, .roof, x, tr.height(x, z - 1), z - 1, 0);
    }

    var s: f32 = 0;

    while (s < 7) : (s += 1) {
        const step_z = z + 3.5 - s;
        const top = tr.height(0, z) + (s + 1) * 0.62;

        box(b, -stand_half - 0.5, top - 0.62, step_z - 1, -2.5, top, step_z);
        box(b, 2.5, top - 0.62, step_z - 1, stand_half + 0.5, top, step_z);
    }

    box(b, -stand_half - 0.5, 0, z - 4.5, stand_half + 0.5, 7.3, z - 3.6);

    for ([_]f32{ -1, 1 }) |sd| {
        house(b, .ticket, sd * (stand_half + 5), z + 2, pi);
        put(b, .soda, sd * (stand_half + 5), z - 1, pi);
        put(b, .pylon, sd * (stand_half + 10), z + 2, 0);
    }

    claimRect(-stand_half - 22, z - 6, stand_half + 22, z + 5);
    loot(b, -stand_half - 5, z + 3);
    loot(b, stand_half + 5, z + 3);
    anchor_list.append(b.gpa, vec(0, 22, z + 7)) catch {};
}

fn mainStreet(b: *Builder) void {
    var z: f32 = -hz + track_w + 4;

    while (z < hz - track_w - 4) : (z += 4) {
        for ([_]f32{ -1, 1 }) |sd| {
            const x = sd * (street_w + 2);

            if (@abs(z) < street_w + 4) continue;

            putAt(b, .sidewalk, x, tr.height(x, z) + 0.02, z, 0);
            b.putAt(of(.curb), vec(sd * street_w, tr.height(sd * street_w, z), z), half_pi, 1);
        }

        if (@abs(z) > street_w + 4) b.putAt(of(.line), vec(0, tr.height(0, z) + 0.01, z), half_pi, 1);
    }

    var x: f32 = -hx + track_w + 4;

    while (x < hx - track_w - 4) : (x += 4) {
        for ([_]f32{ -1, 1 }) |sd| {
            const zz = sd * (street_w + 2);

            if (@abs(x) < street_w + 4) continue;

            putAt(b, .sidewalk, x, tr.height(x, zz) + 0.02, zz, 0);
            b.putAt(of(.curb), vec(x, tr.height(x, sd * street_w), sd * street_w), 0, 1);
        }

        if (@abs(x) > street_w + 4) b.putAt(of(.line), vec(x, tr.height(x, 0) + 0.01, 0), 0, 1);
    }

    for ([_][2]f32{ .{ -8.5, -8.5 }, .{ 8.5, 8.5 }, .{ -8.5, 8.5 }, .{ 8.5, -8.5 } }) |c| put(b, .light, c[0], c[1], std.math.atan2(-c[0], -c[1]));

    claimRect(-street_w - 4, -hz, street_w + 4, hz);
    claimRect(-hx, -street_w - 4, hx, street_w + 4);

    var l: f32 = 20;

    while (l < hz - track_w - 6) : (l += 20) {
        for ([_]f32{ -1, 1 }) |sd| {
            put(b, .lamp, sd * (street_w + 3.4), sd * l, if (sd < 0) -half_pi else half_pi);
            put(b, .lamp, -sd * l * 1.2, sd * (street_w + 3.4), if (sd < 0) pi else 0);
        }
    }
}

fn quarterNW(b: *Builder) void {
    house(b, .diner, -30, 19, pi);
    put(b, .dsign, -19, 13.2, pi);
    house(b, .gifts, -14, 24, -half_pi);
    house(b, .vending, -14, 32, -half_pi);

    for ([_][2]f32{ .{ -34, 29 }, .{ -27, 29 } }) |pp| put(b, .picnic, pp[0], pp[1], 0.2);

    put(b, .phone, -16, 15, pi);
    put(b, .soda, -21, 27, pi);
    house(b, .ranch, -28, 40, pi);
    put(b, .tower, -45, 30, 0);
    box(b, -48, 0, 27, -42, 20, 33);
    claimRect(-49, 26, -41, 34);
    put(b, .joshua, -46, 18, spin(b));
    park_list.append(b.gpa, .{ .pos = vec(-44, tr.height(-44, 20), 20), .yaw = 0 }) catch {};
    loot(b, -30, 27);
    loot(b, -44, 40);
    spawnAt(b, -22, 33, pi);
    anchor_list.append(b.gpa, vec(-30, 20, 26)) catch {};
}

fn quarterNE(b: *Builder) void {
    house(b, .canopy, 26, 24, 0);

    for ([_]f32{ 22, 30 }) |px| {
        for ([_]f32{ 22, 26 }) |pz| put(b, .pump, px, pz, 0);
    }

    put(b, .pylon, 14, 16, 0);
    house(b, .repair, 44, 18, pi);
    put(b, .lift, 44, 26, half_pi);
    put(b, .cans, 36, 14, 0);
    put(b, .tyres, 37.5, 14, 0);
    put(b, .tyres, 38.3, 14.6, 0.4);
    house(b, .ranch, 28, 40, pi);
    put(b, .joshua, 16, 38, spin(b));
    loot(b, 26, 30);
    loot(b, 44, 30);
    spawnAt(b, 40, 36, -half_pi);
    anchor_list.append(b.gpa, vec(30, 20, 26)) catch {};
}

fn quarterSW(b: *Builder) void {
    house(b, .rooms, -32, -17, 0);
    house(b, .motel, -15, -21, -half_pi);
    put(b, .pylon, -14, -12, 0);
    put(b, .ice, -44, -14, 0);
    put(b, .joshua, -46, -24, spin(b));
    park_list.append(b.gpa, .{ .pos = vec(-30, tr.height(-30, -25), -25), .yaw = half_pi }) catch {};
    loot(b, -32, -11);
    loot(b, -45, -20);
    spawnAt(b, -26, -25, 0);
    anchor_list.append(b.gpa, vec(-30, 20, -20)) catch {};
}

fn quarterSE(b: *Builder) void {
    house(b, .shops, 20, -16, 0);
    house(b, .corner, 33, -16, 0);
    house(b, .gifts, 44, -14, 0);
    put(b, .joshua, 14, -26, spin(b));
    loot(b, 26, -24);
    loot(b, 40, -22);
    spawnAt(b, 20, -26, 0);
    anchor_list.append(b.gpa, vec(30, 20, -20)) catch {};
}

const fronts = [_]K{ .shops, .corner, .garage, .ranch, .repair, .gifts, .shops, .vending, .corner, .ranch };

fn frontage(b: *Builder) void {
    var i: usize = 0;
    var t: f32 = -hz + track_w + 6;

    while (t < hz - track_w - 4) : (t += 13) {
        if (@abs(t) < 12) continue;

        for ([_]f32{ -1, 1 }) |sd| {
            const e = fronts[i % fronts.len];
            const bl = bld(e);
            const off = street_w + 4.5 + bl.d / 2;

            i += 1;

            const mx = sd * off;

            if (!taken(mx, t, 3)) house(b, e, mx, t, if (sd > 0) -half_pi else half_pi);

            const e2 = fronts[(i * 3) % fronts.len];
            const bl2 = bld(e2);
            const cz = sd * (street_w + 4.5 + bl2.d / 2);
            const cx = t * 1.2;

            if (@abs(cx) < hx - track_w - 10 and !taken(cx, cz, 3)) house(b, e2, cx, cz, if (sd > 0) pi else 0);
        }
    }
}

fn footing(x: f32, z: f32, r: f32) f32 {
    var y = height(x, z);

    for (0..16) |i| {
        const a = @as(f32, @floatFromInt(i)) * pi / 8;

        for ([_]f32{ 0.5, 1 }) |f| y = @min(y, height(x + @cos(a) * r * f, z + @sin(a) * r * f));
    }

    return y;
}

fn desert(b: *Builder) void {
    const ring = api.arena_half + 9;
    for ([_][2]f32{ .{ -1, 0 }, .{ 1, 0 }, .{ 0, -1 }, .{ 0, 1 } }) |side| {
        var a: f32 = -ring + b.rng.range(2, 14);

        while (a < ring) : (a += b.rng.range(18, 36)) {
            const depth = api.arena_half + api.arena_rim - 5 + b.rng.range(-3, 6) * 0.25;
            const mx = if (side[0] != 0) side[0] * depth else a;
            const mz = if (side[1] != 0) side[1] * depth else a;

            const ms = b.rng.range(0.36, 0.56);

            b.putAt(of(.mesa), vec(mx, footing(mx, mz, 9 * ms) - 1.2, mz), spin(b), ms);
        }
    }

    put(b, .shield, -54, 64, pi * 0.75);
    put(b, .mileage, -64, 52, pi * 0.75);
}

fn corners(b: *Builder) void {
    const c = api.arena_half - 13;

    for ([_][3]f32{ .{ -c, c, pi * 0.75 }, .{ c, c, -pi * 0.75 }, .{ -c, -c, pi * 0.25 }, .{ c, -c, -pi * 0.25 } }) |p| {
        spawnAt(b, p[0], p[1], p[2]);
        claimRect(p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4);
    }

    loot(b, -c + 3, c - 3);
    loot(b, c - 3, -c + 3);
}

fn pitLane(b: *Builder) void {
    const wall_z: f32 = -hz + track_w + 1.4;
    const gz: f32 = -hz + track_w + 13;
    const reach = hx - corner;
    var x: f32 = -reach;

    while (x < reach) : (x += 4) {
        if (@abs(x) < 10) continue;

        putAt(b, .jersey, x, tr.height(x, wall_z), wall_z, 0);
        box(b, x - 2, tr.height(x, wall_z) - 0.5, wall_z - 0.35, x + 2, tr.height(x, wall_z) + 0.85, wall_z + 0.35);

        if (@mod(@as(i32, @intFromFloat(x + 200)), 24) == 2) putAt(b, .redflag, x, tr.height(x, wall_z + 1), wall_z + 1, 0);
    }

    putAt(b, .tyrewall, -reach - 2, tr.height(-reach - 2, wall_z), wall_z, half_pi);
    putAt(b, .tyrewall, reach + 2, tr.height(reach + 2, wall_z), wall_z, half_pi);

    var gx: f32 = -reach + 4;

    while (gx < reach - 3) : (gx += 9) {
        if (@abs(gx) < 14 or taken(gx, gz, 1)) continue;

        house(b, if (@mod(@as(i32, @intFromFloat(gx + 300)), 4) == 0) .repair else .garage, gx, gz, pi);

        const fz = gz - 5.4;
        const fy = tr.height(gx, fz);

        if (@mod(@as(i32, @intFromFloat(gx + 300)), 4) == 0) {
            putAt(b, .tyres, gx - 3, fy, fz, 0);
            putAt(b, .tyres, gx - 3, fy + 0.96, fz, 0.4);
        } else if (@mod(@as(i32, @intFromFloat(gx + 300)), 4) == 2) {
            putAt(b, if (@mod(@as(i32, @intFromFloat(gx + 300)), 18) < 9) .drum else .ibc, gx + 3, fy, fz, 0);
        }
    }

    put(b, .camtower, -9, wall_z + 3, 0);
    put(b, .camtower, 9, wall_z + 3, 0);

    for ([_]f32{ -24, 24 }) |cx| park_list.append(b.gpa, .{ .pos = vec(cx, tr.height(cx, wall_z + 4), wall_z + 4), .yaw = half_pi }) catch {};

    loot(b, -24, gz - 5);
    loot(b, 24, gz - 5);
    spawnAt(b, 0, gz + 2, 0);
    claimRect(-reach - 2, wall_z - 1, reach + 2, gz + 5);
}

fn infieldEdge(b: *Builder) void {
    const total = trackLength();
    var t: f32 = 2;
    var n: u32 = 0;

    while (t < total) : (t += 4) {
        n += 1;

        const p = trackPoint(t);
        const nx = @sin(p[2]);
        const nz = -@cos(p[2]);
        const ix = p[0] + nx * (track_w + 3.5);
        const iz = p[1] + nz * (track_w + 3.5);

        if (bendOf(p[0], p[1]) or streetDist(ix, iz) < street_w + 3 or taken(ix, iz, 0)) continue;

        putAt(b, .fence, ix - @cos(p[2]), tr.height(ix, iz), iz - @sin(p[2]), -p[2]);
        putAt(b, .fence, ix + @cos(p[2]), tr.height(ix, iz), iz + @sin(p[2]), -p[2]);

        if (n % 31 == 11) {
            const ox = p[0] - nx * (track_w + 12);
            const oz = p[1] - nz * (track_w + 12);

            if (api.inArena(ox, oz, 8) and !taken(ox, oz, 4)) {
                putAt(b, .shade, ox, tr.height(ox, oz), oz, -p[2]);
                putAt(b, .camtower, ox + 6 * @cos(p[2]), tr.height(ox, oz), oz + 6 * @sin(p[2]), -p[2]);
                claimRect(ox - 6, oz - 6, ox + 6, oz + 6);
            }
        }
    }
}

const Part = struct { e: K, dx: f32, dz: f32, s: f32 };

fn group(b: *Builder, cx: f32, cz: f32, turn: f32, parts: []const Part) void {
    const c = @cos(turn);
    const sn = @sin(turn);

    for (parts, 0..) |q, i| {
        const x = cx + q.dx * c - q.dz * sn;
        const z = cz + q.dx * sn + q.dz * c;

        if (taken(x, z, 2) or trackSd(x, z) < track_w + 3) continue;

        putS(b, q.e, x, z, turn * 1.3 + @as(f32, @floatFromInt(i)) * 2.2, q.s);
    }

    claimRect(cx - 4, cz - 4, cx + 4, cz + 4);
}

const butte = [_]Part{ .{ .e = .outcrop, .dx = 0, .dz = 0, .s = 1.15 }, .{ .e = .creosote, .dx = 4.2, .dz = 1.8, .s = 0.9 }, .{ .e = .saguaro, .dx = -3.6, .dz = 2.4, .s = 1.0 } };
const flats = [_]Part{ .{ .e = .joshua, .dx = 0, .dz = 0, .s = 1.1 }, .{ .e = .joshua, .dx = 5.5, .dz = -2.0, .s = 0.8 }, .{ .e = .creosote, .dx = 2.4, .dz = 3.2, .s = 0.85 } };
const brush = [_]Part{ .{ .e = .creosote, .dx = 0, .dz = 0, .s = 0.9 }, .{ .e = .outcrop, .dx = 3.0, .dz = -1.2, .s = 0.45 } };
const patio = [_]Part{ .{ .e = .picnic, .dx = 0, .dz = 0, .s = 1 }, .{ .e = .picnic, .dx = 3.2, .dz = 0.6, .s = 1 }, .{ .e = .soda, .dx = -2.6, .dz = 1.6, .s = 1 } };
const yard = [_]Part{ .{ .e = .tyres, .dx = 0, .dz = 0, .s = 1 }, .{ .e = .tyres, .dx = 0.9, .dz = 0.3, .s = 1 }, .{ .e = .drum, .dx = 2.2, .dz = -0.4, .s = 1 }, .{ .e = .drum, .dx = 2.6, .dz = 0.4, .s = 1 }, .{ .e = .cans, .dx = -1.6, .dz = 0.8, .s = 1 } };
const poolside = [_]Part{ .{ .e = .ice, .dx = 0, .dz = 0, .s = 1 }, .{ .e = .soda, .dx = 1.2, .dz = 0, .s = 1 }, .{ .e = .picnic, .dx = -2.4, .dz = 0.8, .s = 1 } };
const curb = [_]Part{ .{ .e = .phone, .dx = 0, .dz = 0, .s = 1 }, .{ .e = .drum, .dx = 2.4, .dz = 0.3, .s = 1 }, .{ .e = .drum, .dx = 2.9, .dz = -0.4, .s = 1 } };
const stand = [_]Part{ .{ .e = .saguaro, .dx = 0, .dz = 0, .s = 1.15 }, .{ .e = .saguaro, .dx = 2.6, .dz = 1.4, .s = 0.8 }, .{ .e = .outcrop, .dx = -3.6, .dz = -0.8, .s = 0.6 } };

fn wilds(b: *Builder) void {
    for ([_][2]f32{ .{ 1, 1 }, .{ -1, 1 }, .{ -1, -1 }, .{ 1, -1 } }, 0..) |q, i| {
        const cx = q[0] * (hx - corner);
        const cz = q[1] * (hz - corner);
        const mid = std.math.atan2(q[1], q[0]);
        const sets = [_][]const Part{ &butte, &flats, &stand, &flats };
        const f: f32 = @floatFromInt(i);

        for ([_][2]f32{ .{ 0, 50 }, .{ if (i % 2 == 0) -0.2 else 0.2, 46.5 } }, 0..) |o, j| {
            const a = mid + o[0];
            const x = cx + @cos(a) * o[1];
            const z = cz + @sin(a) * o[1];

            if (!api.inArena(x, z, 1.5) or taken(x, z, 2)) continue;

            group(b, x, z, f * 1.7 + @as(f32, @floatFromInt(j)) * 2.3, if (j == 0) sets[i] else &brush);
        }
    }
}

fn north(b: *Builder) void {
    for ([_][3]f32{ .{ -36, 69.5, 0.3 }, .{ -8, 70.5, 2.1 }, .{ 22, 69.0, 4.4 } }, 0..) |w, i| {
        if (taken(w[0], w[1], 2)) continue;

        group(b, w[0], w[1], w[2], ([_][]const Part{ &flats, &butte, &stand })[i]);
    }
}

fn dress(b: *Builder) void {
    const sets = [_]struct { x: f32, z: f32, turn: f32, parts: []const Part }{
        .{ .x = -24, .z = 15, .turn = 0, .parts = &patio },
        .{ .x = 35, .z = 30, .turn = 0, .parts = &yard },
        .{ .x = -40, .z = -12, .turn = half_pi, .parts = &poolside },
        .{ .x = 26, .z = -24, .turn = pi, .parts = &curb },
        .{ .x = -26, .z = -40, .turn = 0, .parts = &yard },
    };

    for (sets) |w| {
        const c = @cos(w.turn);
        const sn = @sin(w.turn);

        for (w.parts, 0..) |q, i| {
            const x = w.x + q.dx * c - q.dz * sn;
            const z = w.z + q.dx * sn + q.dz * c;

            if (streetDist(x, z) < street_w + 1) continue;

            putS(b, q.e, x, z, w.turn + @as(f32, @floatFromInt(i)) * 0.4, q.s);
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

    circuit(b);
    corners(b);
    mainStreet(b);
    grandstand(b);
    pitLane(b);
    quarterNW(b);
    quarterNE(b);
    quarterSW(b);
    quarterSE(b);
    frontage(b);
    infieldEdge(b);
    wilds(b);
    north(b);
    dress(b);
    desert(b);
}

fn setSpots(gpa: std.mem.Allocator) void {
    wd.spawns = gpa.dupe(Vec3, spawn_list.items) catch &.{};
    wd.spawn_yaws = gpa.dupe(f32, spawn_yaw.items) catch &.{};
    wd.weapon_spots = gpa.dupe(Vec3, loot_list.items) catch &.{};
    wd.drone_anchors = gpa.dupe(Vec3, anchor_list.items) catch &.{};
    wd.vehicle_spots = gpa.dupe(wd.Spot, park_list.items) catch &.{};
    wd.parkClear(gpa);
}
