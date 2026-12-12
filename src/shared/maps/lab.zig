const std = @import("std");
const api = @import("api.zig");
const jumppads = @import("../jumppads.zig");
const lk = @import("lab_kit.zig");

const t = api.terrain;
const kit = lk.kit;
const S = lk.solids;
const R = lk.rooms;
const K = lk.K;
const vec = api.vec;
const Builder = api.Builder;
const half_pi = api.half_pi;
const pi = std.math.pi;

pub const def: api.Def = .{
    .name = "Research Lab",
    .note = "Lab blocks, corridors and a campus quad",
    .tint = .{ 90, 170, 176 },
    .ready = true,
    .facet = 2.0,
    .height = height,
    .ground = ground,
    .build = build,
    .spots = spots,
    .props = &lk.table,
    .layers = true,
    .uv_scale = 64,
    .palette = .{
        .sun_dir = .{ 0.46, 0.66, -0.60 },
        .sun_tint = .{ 1.07, 1.015, 0.94 },
        .fog = 0.0028,
        .fog_color = .{ 0.72, 0.79, 0.79 },
        .zenith = .{ 0.13, 0.335, 0.57 },
        .grade_sat = 1.025,
        .ao = 0.75,
        .sun_light = .{ 0.81, 0.78, 0.72 },
        .sky_fill = .{ 0.62, 0.69, 0.76 },
        .ground_fill = .{ 0.62, 0.63, 0.57 },
        .haze = 0.42,
        .fog_start = 40,
        .cloud_horizon = 0.20,
    },
    .backdrop = .{ 98, 112, 88 },
    .floor_y = -3,
    .grip = 0.86,
    .scatter = .{ .flowers = 0, .litter = 0.2, .pebbles = 0.5 },
};

const edge: f32 = api.arena_half + 1;
const ring: f32 = api.arena_half - 4;

const Bld = struct { kind: K, x: f32, z: f32, yaw: f32 };

const labs = [_]Bld{
    .{ .kind = .lab_big, .x = 0, .z = 54, .yaw = 0 },
    .{ .kind = .lab_tall, .x = 0, .z = -54, .yaw = 0 },
    .{ .kind = .lab_low, .x = 60, .z = 0, .yaw = half_pi },
    .{ .kind = .lab_mid, .x = -62, .z = 0, .yaw = half_pi },
};

const sites = [_]Bld{
    .{ .kind = .dome, .x = 58, .z = 60, .yaw = 0.4 },
    .{ .kind = .otower, .x = 66, .z = 40, .yaw = 0 },
    .{ .kind = .glass, .x = -48, .z = 62, .yaw = 0 },
    .{ .kind = .glass, .x = -58, .z = 62, .yaw = 0 },
    .{ .kind = .gmod, .x = -55, .z = 46, .yaw = 0 },
    .{ .kind = .reactor, .x = 54, .z = -56, .yaw = 0 },
    .{ .kind = .ctower, .x = -58, .z = -58, .yaw = 0.3 },
};

const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };


fn rot(yaw: f32, x: f32, z: f32) [2]f32 {
    const c = @cos(yaw);
    const s = @sin(yaw);

    return .{ x * c + z * s, -x * s + z * c };
}

fn footprint(l: Bld) Rect {
    const info = api.props.info(kit.of(l.kind));
    const quarter = @abs(@sin(l.yaw)) > 0.7;
    const hx = if (quarter) info.max[2] else info.max[0];
    const hz = if (quarter) info.max[0] else info.max[2];

    return .{ .x0 = l.x - hx, .z0 = l.z - hz, .x1 = l.x + hx, .z1 = l.z + hz };
}

fn rectDist(r: Rect, x: f32, z: f32) f32 {
    const dx = @max(r.x0 - x, 0, x - r.x1);
    const dz = @max(r.z0 - z, 0, z - r.z1);

    return @sqrt(dx * dx + dz * dz);
}

fn lane(x: f32, z: f32) f32 {
    return @abs(x - z - 5) * 0.7071;
}

fn pathDist(x: f32, z: f32) f32 {
    const box = @max(@abs(x), @abs(z));
    const cross = @min(@abs(x), @abs(z));
    const diag = @min(@abs(x - z), @abs(x + z)) * 0.7071;
    const ringp = @abs(box - 40);

    if (box < 40) return @min(@min(cross, diag), ringp);

    if (box < 76) return @min(cross, ringp);

    return 100;
}

fn nearBuilding(x: f32, z: f32, pad: f32) bool {
    for (labs) |l| {
        if (rectDist(footprint(l), x, z) < pad) return true;
    }

    for (sites) |s| {
        if (rectDist(footprint(s), x, z) < pad) return true;
    }

    return false;
}

fn busy(x: f32, z: f32, pad: f32) bool {
    return nearBuilding(x, z, pad) or pathDist(x, z) < 2.5 or lane(x, z) < 4;
}

fn height(x: f32, z: f32) f32 {
    const box = @max(@abs(x), @abs(z));

    return t.smooth(edge + 1, t.half, box) * (7 + t.fbm(x * 0.05, z * 0.05) * 7);
}

fn mixc(a: [3]f32, b: [3]f32, q: f32) [3]f32 {
    return api.mix3(a, b, q);
}

fn paving(x: f32, z: f32, fine: f32) [3]f32 {
    const slab = t.fbm(@floor(x / 3) + 13, @floor(z / 3) - 7);
    const stain = t.smooth(0.55, 0.75, t.fbm(x * 0.11 - 4, z * 0.11 + 9));
    const limestone = mixc(mixc(.{ 156, 153, 145 }, .{ 144, 144, 139 }, slab), .{ 136, 135, 128 }, fine * 0.35);

    return mixc(limestone, .{ 138, 134, 122 }, stain * 0.35);
}

fn granite(x: f32, z: f32, fine: f32) [3]f32 {
    const slab = t.fbm(@floor(x / 2) - 3, @floor(z / 2) + 5);

    return mixc(mixc(.{ 128, 127, 123 }, .{ 116, 117, 115 }, slab), .{ 108, 108, 104 }, fine * 0.4);
}

fn concrete(x: f32, z: f32, fine: f32) [3]f32 {
    const wear = t.smooth(0.5, 0.72, t.fbm(x * 0.09 + 2, z * 0.09 - 3));
    const oil = t.smooth(0.66, 0.74, t.fbm(x * 0.32 - 9, z * 0.32 + 4));
    const jx = @mod(x, 4);
    const jz = @mod(z, 4);
    const joint = 1 - t.smooth(0.1, 0.35, @min(@min(jx, 4 - jx), @min(jz, 4 - jz)));
    var c = mixc(.{ 150, 151, 147 }, .{ 138, 140, 137 }, fine);

    c = mixc(c, .{ 126, 124, 116 }, wear * 0.4);
    c = mixc(c, .{ 92, 90, 86 }, oil * 0.65);

    return mixc(c, .{ 112, 112, 108 }, joint * 0.5);
}

fn worn(x: f32, z: f32) f32 {
    const ridge = @abs(t.fbm(x * 0.035 + 21, z * 0.035 - 13) - 0.5);
    const keep = t.smooth(0.5, 0.6, t.fbm(x * 0.02 - 5, z * 0.02 + 17));

    return (1 - t.smooth(0.008, 0.02, ridge)) * keep;
}

fn lawn(x: f32, z: f32, fine: f32) [3]f32 {
    var c: [3]f32 = mixc(.{ 86, 100, 64 }, .{ 76, 93, 60 }, fine);
    const dry = t.smooth(0.52, 0.7, t.fbm(x * 0.035 + 3, z * 0.035 - 6));
    const lush = t.smooth(0.5, 0.68, t.fbm(x * 0.06 - 11, z * 0.06 + 2));
    const clover = t.smooth(0.58, 0.72, t.fbm(x * 0.21 + 7, z * 0.21 - 1));

    c = mixc(c, .{ 112, 111, 76 }, dry * 0.5);
    c = mixc(c, .{ 64, 82, 54 }, lush * 0.55);
    c = mixc(c, .{ 94, 106, 66 }, clover * 0.3);

    const box = @max(@abs(x), @abs(z));

    if (box < 38 and box > 10) {
        const stripe = t.smooth(0.2, 0.3, @abs(@mod(x + 400, 6) / 6 - 0.5));
        const mow = t.smooth(10, 14, box) * (1 - t.smooth(34, 38, box));

        c = api.mix3(c, mixc(.{ 70, 88, 58 }, .{ 90, 104, 66 }, stripe), mow * 0.45);
    }

    return c;
}

fn gravel(x: f32, z: f32, fine: f32) [3]f32 {
    const grit = t.fbm(x * 0.9, z * 0.9);

    return mixc(mixc(.{ 138, 133, 122 }, .{ 116, 112, 104 }, fine), .{ 152, 146, 132 }, t.smooth(0.55, 0.7, grit) * 0.5);
}

fn beds(z: f32, fine: f32) [3]f32 {
    const row = @mod(z + 400, 2.4) < 1.2;

    return if (row) mixc(.{ 86, 68, 50 }, .{ 74, 58, 44 }, fine) else mixc(.{ 70, 98, 50 }, .{ 84, 108, 56 }, fine);
}

fn meadow(x: f32, z: f32, fine: f32, n: api.Vec3) [3]f32 {
    const broad = t.fbm(x * 0.022 + 5, z * 0.022 - 8);
    const patch = t.smooth(0.45, 0.7, t.fbm(x * 0.07 - 2, z * 0.07 + 6));
    var c = mixc(.{ 86, 98, 62 }, .{ 96, 102, 66 }, fine);

    c = mixc(c, .{ 112, 112, 70 }, t.smooth(0.5, 0.72, broad) * 0.6);
    c = mixc(c, .{ 68, 82, 54 }, patch * 0.45);

    const slope = 1 - n.y;
    const rock = t.smooth(0.1, 0.3, slope + (t.fbm(x * 0.09, z * 0.09) - 0.5) * 0.25);

    return mixc(c, mixc(.{ 120, 114, 100 }, .{ 96, 92, 84 }, fine), rock * 0.8);
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.normal(x, z);
    const vary = 0.95 + t.fbm(x * 0.13, z * 0.13) * 0.1;
    const fine = t.fbm(x * 0.35, z * 0.35);
    const box = @max(@abs(x), @abs(z));
    var c = lawn(x, z, fine);

    for (labs) |l| {
        if (rectDist(footprint(l), x, z) < 5) c = paving(x, z, fine);
    }

    for (sites) |s| {
        if (rectDist(footprint(s), x, z) < 3) c = concrete(x, z, fine);
    }

    if (x > 43 and x < 71 and z < -45 and z > -71) c = gravel(x, z, fine);

    if (x < -43 and x > -69 and z > 41 and z < 71 and rectDist(footprint(sites[2]), x, z) > 3 and rectDist(footprint(sites[3]), x, z) > 3 and rectDist(footprint(sites[4]), x, z) > 3) c = beds(z, fine);

    if (x < -45 and x > -69 and z < -45 and z > -71 and rectDist(footprint(sites[6]), x, z) > 3) c = gravel(x, z, fine);

    const pd = pathDist(x, z);
    const cross = @min(@abs(x), @abs(z));

    if (pd < 2.5) c = if (cross < 2.5 and box > 10 and box < 76) granite(x, z, fine) else paving(x, z, fine);

    if (pd > 1.95 and pd < 2.5 and box > 10) c = mixc(.{ 108, 107, 102 }, .{ 98, 98, 94 }, fine);

    if (box < 10) c = paving(x, z, fine);

    const inlay = t.smooth(8.8, 9.2, box) * (1 - t.smooth(9.8, 10.2, box));

    c = mixc(c, granite(x, z, fine), inlay);

    if (box > ring + 1.5 and box < edge) c = paving(x, z, fine);

    if (box > edge + 1) c = meadow(x, z, fine, n);

    const lawned = pd > 2.6 and box > 10 and box < ring and !nearBuilding(x, z, 5.5);

    if (lawned) c = mixc(c, mixc(.{ 116, 106, 80 }, .{ 100, 94, 74 }, fine), worn(x, z) * 0.75);

    var occ: f32 = 1;
    var foot: f32 = 100;

    for (labs) |l| foot = @min(foot, rectDist(footprint(l), x, z));

    if (foot < 5) {
        const grime = 1 - t.smooth(0.2, 1.1, foot);
        const along = @mod(x + z + 400, 7);
        const drain = (1 - t.smooth(0.35, 0.6, @abs(along - 3.5))) * (1 - t.smooth(0.15, 0.45, @abs(foot - 1.6)));

        c = mixc(c, .{ 104, 100, 92 }, grime * 0.7);
        c = mixc(c, .{ 66, 66, 64 }, drain * 0.8);
    }

    occ = @min(occ, 0.6 + 0.4 * t.smooth(0, 1.6, foot));

    for (sites) |s| occ = @min(occ, 0.8 + 0.2 * t.smooth(0, 1.4, rectDist(footprint(s), x, z)));

    return api.shade(c, vary * occ * (1 + n.x * 0.05 - n.z * 0.03));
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

fn solidsOf(kind: K) []const [7]f32 {
    return switch (kind) {
        .lab_big => &S.lab_big,
        .lab_mid => &S.lab_mid,
        .lab_tall => &S.lab_tall,
        else => &S.lab_low,
    };
}

fn roomsOf(kind: K) []const [6]f32 {
    return switch (kind) {
        .lab_big => &R.lab_big,
        .lab_mid => &R.lab_mid,
        .lab_tall => &R.lab_tall,
        else => &R.lab_low,
    };
}

fn onPad(x: f32, z: f32) bool {
    for (jumppads.forMap(.lab)) |pad| {
        if (vec(x, 0, z).sub(pad.pos()).flatLength() < 4.5) return true;
    }

    return false;
}

fn put(b: *Builder, kind: K, x: f32, z: f32, yaw: f32) void {
    if (onPad(x, z)) return;

    b.put(kit.of(kind), x, z, yaw, 1);
}

fn putS(b: *Builder, kind: K, x: f32, z: f32, yaw: f32, s: f32) void {
    if (onPad(x, z)) return;

    b.put(kit.of(kind), x, z, yaw, s);
}

fn run(b: *Builder, kind: K, x0: f32, z0: f32, x1: f32, z1: f32, gap0: f32, gap1: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: u32 = @intFromFloat(@max(1, @round(len / 2)));
    const yaw = -std.math.atan2(dz, dx);
    var i: u32 = 0;

    while (i < n) : (i += 1) {
        const q = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));
        const d = q * len;

        if (d > gap0 and d < gap1) continue;

        if (@mod(d, 16) > 12) continue;

        put(b, kind, x0 + dx * q, z0 + dz * q, yaw);
    }
}

fn fenceLine(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32, gap0: f32, gap1: f32) void {
    run(b, .fence, x0, z0, x1, z1, gap0, gap1);
}

fn hedgeLine(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const dx = x1 - x0;
    const dz = z1 - z0;
    const len = @sqrt(dx * dx + dz * dz);
    const n: u32 = @intFromFloat(@max(1, @round(len / 2)));
    const yaw = -std.math.atan2(dz, dx);
    const start: u32 = @intFromFloat(hash(x0, z1) * 3);
    const span: u32 = 2 + @as(u32, @intFromFloat(hash(x1, z0) * 3));
    var i: u32 = start;

    while (i < @min(n, start + span)) : (i += 1) {
        const q = (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

        put(b, .hedge, x0 + dx * q, z0 + dz * q, yaw);
    }
}

fn bldOf(kind: K) api.Building {
    for (lk.buildings) |q| {
        if (q.kind == kit.of(kind)) return q;
    }

    unreachable;
}

fn site(b: *Builder, s: Bld) void {
    const q = bldOf(s.kind);
    const y0 = api.world.lowest(s.x, s.z, @max(q.w, q.d) / 2) - 0.05;

    b.putAt(kit.of(s.kind), vec(s.x, y0, s.z), s.yaw, 1);

    for (q.blocks) |bl| {
        const r = api.world.rotBox(s.x, s.z, s.yaw, bl[0], bl[1], bl[2], bl[3]);

        b.solid(.{ .box = .{ .min = vec(r[0], y0 - 0.5, r[1]), .max = vec(r[2], y0 + bl[4], r[3]) } });
    }
}

const Room = struct {
    b: *Builder,
    ox: f32,
    oz: f32,
    yaw: f32,
    y: f32,

    fn at(r: Room, kind: K, lx: f32, lz: f32, lyaw: f32) void {
        const p = rot(r.yaw, lx, lz);

        r.b.putAt(kit.of(kind), vec(r.ox + p[0], r.y, r.oz + p[1]), r.yaw + lyaw, 1);
    }
};

fn hash(x: f32, z: f32) f32 {
    const v = @sin(x * 12.9898 + z * 78.233) * 43758.5453;

    return v - @floor(v);
}

fn furnish(b: *Builder, l: Bld) void {
    for (roomsOf(l.kind), 0..) |q, idx| {
        const x0 = q[0];
        const z0 = q[1];
        const x1 = q[2];
        const z1 = q[3];
        const y = q[4];
        const stair = q[5] > 0.5;
        const north = z0 > 0;
        const r: Room = .{ .b = b, .ox = l.x, .oz = l.z, .yaw = l.yaw, .y = y };
        const cx = (x0 + x1) / 2;
        const cz = (z0 + z1) / 2;
        const ext = if (north) z1 else z0;
        const inner = if (north) z0 else z1;
        const face_in: f32 = if (north) pi else 0;
        const face_out: f32 = if (north) 0 else pi;
        const sgn: f32 = if (north) 1 else -1;
        const h = hash(l.x + @as(f32, @floatFromInt(idx)) * 3.1, l.z + y);

        if (stair) {
            r.at(.shelf, cx, inner + sgn * 0.45, face_out);
            r.at(.cylinder, x0 + 0.5, inner + sgn * 0.5, 0);

            continue;
        }

        const kind = @as(u32, @intFromFloat(h * 5));

        switch (kind) {
            0 => {
                r.at(.island, cx - 1.6, cz, half_pi);
                r.at(.island, cx + 1.6, cz, half_pi);
                r.at(.wallbench, x0 + 0.5, ext - sgn * 0.45, face_in);
                r.at(.wallbench, x0 + 1.7, ext - sgn * 0.45, face_in);
                r.at(.hood, x1 - 1.0, ext - sgn * 0.7, face_in);
                r.at(.fridge, x0 + 0.5, inner + sgn * 0.5, face_out);
            },
            1 => {
                var k: f32 = 0;

                while (k < 2 + @floor(h * 10 - @floor(h * 10)) * 2) : (k += 1) r.at(.freezer, x0 + 0.6 + k * 0.95, ext - sgn * 0.5, face_in);

                r.at(.shelf, x1 - 0.4, cz, -half_pi);
                r.at(.canister, cx, cz + 0.4, 0);
                r.at(.canister, cx + 0.8, cz - 0.3, 0);
                r.at(.cylinder, x1 - 0.6, inner + sgn * 0.4, 0);
            },
            2 => {
                r.at(.bsc, cx + 0.5, ext - sgn * 0.65, face_in);
                r.at(.bsc, cx - 1.4, ext - sgn * 0.65, face_in);
                r.at(.island, cx, cz, half_pi);
                r.at(.fridge, x1 - 0.5, cz, -half_pi);
                r.at(.lockers, x0 + 0.5, inner + sgn * 0.5, face_out);
            },
            3 => {
                r.at(.desk, x0 + 1.2, ext - sgn * 0.5, face_in);
                r.at(.desk, x0 + 3.2, ext - sgn * 0.5, face_in);
                r.at(.desk, cx + 1.2, cz, face_in);
                r.at(.lockers, x1 - 0.5, cz, -half_pi);
                r.at(.shelf, x0 + 0.4, cz, half_pi);
            },
            else => {
                r.at(.crate, cx - 1.2, cz, 0.2);
                r.at(.crate, cx + 0.3, cz + 0.4, -0.3);
                r.at(.battery, x1 - 1.0, ext - sgn * 0.6, face_in);
                r.at(.battery, x1 - 2.6, ext - sgn * 0.6, face_in);
                r.at(.shelf, x0 + 0.4, cz, half_pi);
            },
        }
    }
}

fn roof(b: *Builder, l: Bld) void {
    const nf: f32 = switch (l.kind) {
        .lab_low => 1,
        .lab_tall => 3,
        else => 2,
    };
    const hw: f32 = switch (l.kind) {
        .lab_big => 20,
        .lab_mid => 16,
        else => 12,
    };
    const r: Room = .{ .b = b, .ox = l.x, .oz = l.z, .yaw = l.yaw, .y = 0.3 + 4 * nf };

    switch (l.kind) {
        .lab_big => {
            var x: f32 = -9;

            while (x < hw - 3) : (x += 4.4) {
                r.at(.solar, x, 3.2, 0);
                r.at(.solar, x, 6.4, 0);
            }
        },
        .lab_mid => {
            r.at(.dish, hw - 4, 4.5, 2.2);
            r.at(.mast, hw - 7, 5.5, 0);
            r.at(.tank, -2, 5, 0);
            r.at(.tank, 1.2, 5, 0);
            r.at(.battery, 4, 5.5, 0);
        },
        .lab_low => {
            r.at(.htank, -1, 4.5, 0);
            r.at(.htank, -1, 2.5, 0);
            r.at(.dish, hw - 3.5, 4.5, 0.4);
            r.at(.hvac, 3, 5.5, 0);
        },
        else => {
            r.at(.dish, hw - 3.5, 4.5, 2.8);
            r.at(.battery, -1, 5.5, 0);
            r.at(.battery, 0.6, 5.5, 0);
            r.at(.radiator, 4, 5.8, 0);
        },
    }
}

fn labSite(b: *Builder, l: Bld, i: usize) void {
    roof(b, l);
    roofDress(b, l);
    dress(b, l);
    structure(b, l.kind, solidsOf(l.kind), l.x, 0, l.z, l.yaw);
    furnish(b, l);

    if (i % 2 == 0) {
        const c = rot(-l.yaw, -l.x, -l.z);
        const fs: f32 = if (c[1] > 0) 1 else -1;
        const hz = halfOf(l.kind)[1];

        local(b, l, .banner, -10, fs * (hz + 2.6), 0);
    }
}

fn halfOf(kind: K) [2]f32 {
    return switch (kind) {
        .lab_big => .{ 20.4, 10.4 },
        .lab_mid => .{ 16.4, 8.4 },
        else => .{ 12.4, 8.4 },
    };
}

fn local(b: *Builder, l: Bld, kind: K, lx: f32, lz: f32, lyaw: f32) void {
    const p = rot(l.yaw, lx, lz);

    put(b, kind, l.x + p[0], l.z + p[1], l.yaw + lyaw);
}

fn dress(b: *Builder, l: Bld) void {
    const h = halfOf(l.kind);
    const hx = h[0];
    const hz = h[1];
    const c = rot(-l.yaw, -l.x, -l.z);
    const fs: f32 = if (c[1] > 0) 1 else -1;
    const front = fs * (hz + 0.9);
    const back = -fs * (hz + 0.75);
    const face_out: f32 = if (fs > 0) 0 else pi;
    const face_back: f32 = face_out + pi;

    if (@abs(@sin(l.yaw)) > 0.7) {
        local(b, l, .hvac, -hx + 1.6, front, face_out);
        local(b, l, .battery, -hx + 3.6, fs * (hz + 0.7), face_out);
        local(b, l, .battery, -hx + 5.2, fs * (hz + 0.7), face_out);
        local(b, l, .canister, -hx + 6.6, fs * (hz + 0.5), 0);
        local(b, l, .cylinder, -4.4, fs * (hz + 0.35), 0);
        local(b, l, .crate, 6.0, fs * (hz + 0.9), 0.2);
        local(b, l, .crate, 6.3, fs * (hz + 0.9), 1.4);
        local(b, l, .pallet, hx - 3.2, fs * (hz + 0.8), 0);
        local(b, l, .hvac, hx - 1.4, front, face_out);
    } else {
        local(b, l, .planter, -hx + 1.6, front, 0);
        local(b, l, .shrub, -hx + 1.6, front + fs * 1.3, 0);
        local(b, l, .bench, -hx + 4.0, front + fs * 0.2, face_out);
        local(b, l, .lamp, -hx + 5.8, front + fs * 0.9, 0);
        local(b, l, .flowers, -hx + 7.4, front + fs * 0.4, 0);
        local(b, l, .planter, -3.4, front + fs * 0.5, 0);
        local(b, l, .planter, 6.2, front + fs * 0.5, 0);
        local(b, l, .planter, hx - 1.6, front, 0);
        local(b, l, .shrub, hx - 1.6, front + fs * 1.3, 0);
        local(b, l, .bench, hx - 4.0, front + fs * 0.2, face_out);
        local(b, l, .lamp, hx - 5.8, front + fs * 0.9, 0);
        local(b, l, .mapboard, hx - 7.4, front + fs * 1.6, face_out);
    }

    local(b, l, .hvac, -hx + 1.4, back, face_back);
    local(b, l, .hvac, -hx + 2.9, back, face_back);
    local(b, l, .pipe, -hx + 6.4, -fs * (hz + 0.8), 0);
    local(b, l, .battery, -2.0, -fs * (hz + 0.65), face_back);
    local(b, l, .cylinder, 4.0, -fs * (hz + 0.35), 0);
    local(b, l, .cylinder, 4.6, -fs * (hz + 0.45), 0.6);
    local(b, l, .radiator, 7.6, -fs * (hz + 0.3), 0);
    local(b, l, .crate, hx - 1.8, -fs * (hz + 0.9), 0.15);
    local(b, l, .pallet, hx - 1.7, -fs * (hz + 2.4), 0.1);

    for ([_]f32{ -1, 1 }) |sx| {
        const turn = sx * half_pi;

        if (sx > 0) local(b, l, .pipe, sx * (hx + 0.75), -5.2, turn);
        local(b, l, .hvac, sx * (hx + 0.8), 4.6, turn);
        local(b, l, .canister, sx * (hx + 0.55), 6.4, 0);
    }
}

fn roofDress(b: *Builder, l: Bld) void {
    const h = halfOf(l.kind);
    const nf: f32 = switch (l.kind) {
        .lab_low => 1,
        .lab_tall => 3,
        else => 2,
    };
    const r: Room = .{ .b = b, .ox = l.x, .oz = l.z, .yaw = l.yaw, .y = 0.3 + 4 * nf };
    const hx = h[0];

    roofAt(r, .hvac, -hx + 3, -3.2, 0);
    roofAt(r, .hvac, -hx + 4.6, -3.2, 0);
    roofAt(r, .hvac, -hx + 6.2, -3.2, 0);
    roofAt(r, .pipe, -hx + 5, -5.4, 0);
    roofAt(r, .pipe, -hx + 9, -5.4, 0);
    roofAt(r, .hvac, hx - 3.5, -4.5, half_pi);
    roofAt(r, .mast, hx - 2.4, -h[1] + 2.4, 0);
}

fn roofAt(r: Room, kind: K, lx: f32, lz: f32, lyaw: f32) void {
    const p = rot(r.yaw, lx, lz);
    const at = vec(r.ox + p[0], r.y, r.oz + p[1]);

    for (jumppads.forMap(.lab)) |pad| {
        if (at.sub(pad.landing()).flatLength() < 4.5) return;
    }

    r.at(kind, lx, lz, lyaw);
}

fn qput(b: *Builder, kind: K, x: f32, z: f32, yaw: f32) void {
    if (pathDist(x, z) < 3 or lane(x, z) < 3) return;

    put(b, kind, x, z, yaw);
}

fn groveQ(b: *Builder, x: f32, z: f32, k: f32) void {
    const v = @as(u32, @intFromFloat(@mod(k * 3 + 1, 4)));

    switch (v) {
        0 => {
            qput(b, .pit, x, z, k);
            qput(b, .bench, x + 0.4, z + 2.6, 0.15);
        },
        1 => {
            qput(b, .cwall, x - 1.5, z, 0);
            qput(b, .cwall, x - 0.5, z, 0);
            qput(b, .cwall, x + 0.5, z, 0);
            qput(b, .planter, x + 1.9, z + 0.3, 0);
            qput(b, .shrub, x - 0.6, z + 2.1, 0.7);
        },
        2 => {
            qput(b, .planter, x - 1.8, z - 2.1, 0);
            qput(b, .planter, x + 2.3, z + 1.6, 0);
            qput(b, .flowers, x, z - 0.2, 0);
            qput(b, .cafe, x + 4, z - 1, 0.6);
        },
        else => {
            qput(b, .hedge, x - 0.6, z - 2, 0.1);
            qput(b, .hedge, x - 2.2, z - 0.3, half_pi);
            qput(b, .shrub, x + 1.5, z + 1.2, 0);
        },
    }
}

fn quad(b: *Builder) void {
    put(b, .fountain, 0, 0, 0);

    var i: u32 = 0;

    while (i < 8) : (i += 1) {
        const a = @as(f32, @floatFromInt(i)) * std.math.tau / 8 + 0.39;

        if (i % 3 != 2) put(b, .bench, @sin(a) * 7.5, @cos(a) * 7.5, a + pi);

        if (i == 1 or i == 4 or i == 6) put(b, .planter, @sin(a + 0.39) * 8.6, @cos(a + 0.39) * 8.6, 0);

        if (i % 2 == 0) put(b, .lamp, @sin(a) * 11, @cos(a) * 11, 0);
    }

    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sz| {
            const k = (sx + 1) + (sz + 1) / 2;

            hedgeLine(b, sx * 4, sz * 12, sx * 4, sz * 36);
            hedgeLine(b, sx * 12, sz * 4, sx * 36, sz * 4);
            const j = hash(sx * 7, sz * 3);

            putS(b, .tree, sx * (19 + j * 3), sz * (32 + j * 2), sx * 2, 0.95 + j * 0.2);

            if (j > 0.35) putS(b, .tree, sx * (33 - j * 2), sz * (21 + j * 3), sz * 3, 0.9 + j * 0.15);

            putS(b, .tree2, sx * (34 - j * 2), sz * (29 + j * 3), sx, 0.85 + j * 0.3);

            if (lane(sx * 18, sz * 10) > 4 and j < 0.6) putS(b, .tree2, sx * (17 + j * 3), sz * 10, sx, 0.8);

            if (j < 0.5) put(b, .flowers, sx * 8, sz * (16 + j * 4), 0);

            put(b, .lamp, sx * 6, sz * 26, 0);

            if (j > 0.4) put(b, .lamp, sx * 26, sz * 6, 0);

            put(b, .bench, sx * 6.5, sz * (21 + j * 3), (if (sx > 0) -half_pi else @as(f32, half_pi)) + j * 0.2);


            groveQ(b, sx * 27, sz * 13, k);
        }
    }

    qput(b, .tent, -27, -12, 0.2);
    qput(b, .cafe, -31, -16, 0);
    qput(b, .cafe, -16, -31, 1);
    qput(b, .kiosk, -31, 12, half_pi);
    qput(b, .dish, 31, -10, 2.2);
    qput(b, .floodmast, 33, -18, 0.5);
    qput(b, .tent, 12, 31, 0.6);
    qput(b, .mapboard, 10, 14, pi);

    put(b, .mapboard, 3, 40, 0);
    put(b, .mapboard, -3, -40, pi);
    put(b, .banner, 3, 30, 0);
    put(b, .banner, -3, 30, 0);
    put(b, .banner, 3, -30, 0);
    put(b, .banner, -3, -30, 0);
}

fn innerRing(b: *Builder) void {
    put(b, .crate, 50, 66, 0.3);
    put(b, .crate, 51.4, 67.2, 1.1);
    put(b, .canister, 52, 64, 0);
    put(b, .battery, 70, 52, half_pi);
    put(b, .battery, 70, 54, half_pi);
    put(b, .mast, 62, 48, 0);
    put(b, .dish, 48, 72, 2.4);
    put(b, .bench, 60, 50, pi);
    hedgeLine(b, 46, 70, 46, 50);

    put(b, .flowers, -65.4, 55, 0);
    put(b, .planter, -50, 70, 0);
    put(b, .planter, -47.3, 70.4, 0);

    put(b, .pallet, -64, 68, 0.2);
    put(b, .crate, -64, 70, 0.6);
    put(b, .tank, -68, 46, 0);
    fenceLine(b, -70, 40, -70, 72, 14, 20);
    fenceLine(b, -70, 72, -42, 72, 12, 16);

    put(b, .radiator, 46, -50, half_pi);
    put(b, .radiator, 46, -55, half_pi);
    put(b, .radiator, 46, -60, half_pi);
    put(b, .pipe, 54, -64, 0);
    put(b, .pipe, 58, -64, 0);
    put(b, .battery, 62, -50, 0);
    put(b, .battery, 63.6, -50, 0);
    put(b, .htank, 64, -60, half_pi);
    put(b, .genset, 66, -66, 0);
    fenceLine(b, 42, -44, 72, -44, 12, 18);
    fenceLine(b, 72, -44, 72, -72, 30, 40);
    fenceLine(b, 42, -72, 72, -72, 0, 0);
    fenceLine(b, 42, -44, 42, -72, 10, 15);

    put(b, .barrier, -50, -48, 0);
    put(b, .barrier, -46, -50, 0.4);
    put(b, .barrier, -66, -48, 0);
    put(b, .barrier, -68, -66, half_pi);
    put(b, .floodmast, -50, -66, 0.8);
    put(b, .floodmast, -66, -66, -0.8);
    put(b, .crate, -52, -68, 0.2);
    put(b, .crate, -53.2, -69.2, 0.9);
    put(b, .pallet, -64, -52, 0);
    put(b, .canister, -48, -62, 0);
    put(b, .canister, -48.6, -62.8, 0);
    put(b, .mapboard, -50, -44, pi);
}

fn edgeAt(side: usize, e: f32, inset: f32) [2]f32 {
    const d = edge - inset;

    return switch (side) {
        0 => .{ e, -d },
        1 => .{ e, d },
        2 => .{ -d, e },
        else => .{ d, e },
    };
}

fn gate(b: *Builder, side: usize) void {
    const yaw: f32 = if (side < 2) 0 else half_pi;
    const flip: f32 = if (side == 0 or side == 2) 0 else pi;
    const k = edgeAt(side, 6.5, 4.5);
    const bar = edgeAt(side, 2.2, 1.2);
    const lamp = edgeAt(side, -7, 3);
    const sign = edgeAt(side, -9.5, 6);

    put(b, .kiosk, k[0], k[1], yaw + flip);
    put(b, .barrier, bar[0], bar[1], yaw);
    put(b, .floodmast, lamp[0], lamp[1], yaw + 0.6);
    put(b, .mapboard, sign[0], sign[1], yaw + pi - flip);

    for ([_]f32{ -5.6, 5.6 }) |e| {
        const p = edgeAt(side, e, 0);

        put(b, .pier, p[0], p[1], yaw);
    }
}

fn grounds(b: *Builder) void {
    var side: usize = 0;

    while (side < 4) : (side += 1) {
        const yaw: f32 = if (side < 2) 0 else half_pi;
        var e: f32 = -edge + 1;

        while (e < edge) : (e += 2) {
            if (@abs(e) < 6.2) continue;

            const seg = @floor((e + edge) / 2);
            const span = @mod(seg + @as(f32, @floatFromInt(side)) * 7, 23);
            const p = edgeAt(side, e, 0);

            put(b, if (span < 5) .wallp else .fence, p[0], p[1], yaw);

            if (span == 0 or span == 5 or span == 13) {
                const q = edgeAt(side, e - 1, 0);

                put(b, .pier, q[0], q[1], yaw);
            }

            if (@mod(seg + @as(f32, @floatFromInt(side)) * 3, 23) == 6) {
                const q = edgeAt(side, e, 2.2);

                putS(b, .shrub, q[0], q[1], 0, 1.1 + hash(e, @floatFromInt(side)) * 0.4);
            }
        }

        gate(b, side);

        var l: f32 = -ring + 6 + hash(@floatFromInt(side), 3) * 8;

        while (l <= ring - 6) : (l += 20 + hash(l, @floatFromInt(side)) * 8) {
            if (@abs(l) < 12) continue;

            const q = edgeAt(side, l, edge - ring - 2.5);

            if (nearBuilding(q[0], q[1], 4)) continue;

            const face: f32 = switch (side) {
                0 => pi,
                1 => 0,
                2 => half_pi,
                else => -half_pi,
            };

            put(b, .streetlight, q[0], q[1], face);
        }
    }
}

fn greenery(b: *Builder) void {
    const out = api.arena_half + 11;
    var i: u32 = 0;

    while (i < 7) : (i += 1) {
        const side = b.rng.next() * 4;
        const along = b.rng.range(-out, out);
        const depth = b.rng.range(edge + 4, out);
        const cx = if (side < 1) depth else if (side < 2) -depth else along;
        const cz = if (side < 2) along else if (side < 3) depth else -depth;
        const n = 2 + @as(u32, @intFromFloat(b.rng.next() * 3.99));
        const turn = b.rng.range(0, std.math.tau);
        var j: u32 = 0;

        while (j < n) : (j += 1) {
            const a = turn + @as(f32, @floatFromInt(j)) * 2.4 + b.rng.range(-0.5, 0.5);
            const d = if (j == 0) 0 else b.rng.range(2.5, 5.5);
            const x = cx + @cos(a) * d;
            const z = cz + @sin(a) * d;

            if (@max(@abs(x), @abs(z)) < edge + 2) continue;

            if (j + 1 == n and b.rng.next() < 0.5) putS(b, .shrub, x, z, 0, b.rng.range(1.0, 1.5)) else putS(b, .tree, x, z, b.rng.range(0, std.math.tau), b.rng.range(0.9, 1.4));
        }
    }
}

fn seating(b: *Builder, x: f32, z: f32, yaw: f32) void {
    const c = @cos(yaw);
    const sn = @sin(yaw);

    put(b, .bench, x + sn * 1.3, z + c * 1.3, yaw + pi);
    put(b, .bench, x - sn * 1.3, z - c * 1.3, yaw);
    put(b, .planter, x + c * 1.9, z - sn * 1.9, 0);
    put(b, .lamp, x - c * 1.9, z + sn * 1.9, 0);
}

fn grove(b: *Builder, x: f32, z: f32, k: f32) void {
    putS(b, .tree, x, z, k * 3, 0.95 + k * 0.2);
    put(b, .hedge, x + 1.2, z - 3.1, k);
    put(b, .hedge, x - 1.0, z - 3.3, k);
    put(b, .flowers, x - 2.4, z + 1.6, 0);
    put(b, .planter, x + 2.6, z + 1.2, 0);
}

fn bed(b: *Builder, x: f32, z: f32, k: f32) void {
    put(b, .hedge, x, z, k);
    put(b, .hedge, x + @cos(k) * 2, z - @sin(k) * 2, k);
    put(b, .flowers, x + @cos(k) * 1, z - @sin(k) * 1 + 1.3, 0);
    put(b, .planter, x - @cos(k) * 1.8, z + @sin(k) * 1.8 + 1.2, 0);
}

fn pathLamps(b: *Builder) void {
    var d: f32 = 16;

    while (d < 37) : (d += 14) {
        for ([_]f32{ -1, 1 }) |sx| {
            for ([_]f32{ -1, 1 }) |sz| {
                const off = 2.9 / std.math.sqrt2;

                const x = sx * (d / std.math.sqrt2 + off);
                const z = sz * (d / std.math.sqrt2 - off);

                if (lane(x, z) > 4.5) put(b, .lamp, x, z, 0);
            }
        }
    }

    var e: f32 = -27;

    while (e <= 27) : (e += 18) {
        if (@abs(e) < 8) continue;

        for ([_]f32{ -1, 1 }) |sd| {
            if (lane(e, sd * 37.1) > 4.5) put(b, .lamp, e, sd * 37.1, 0);

            if (lane(sd * 37.1, e) > 4.5) put(b, .lamp, sd * 37.1, e, 0);
        }
    }
}

fn quadClusters(b: *Builder) void {
    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sz| {
            const k = hash(sx * 5, sz * 11);

            if (pathDist(sx * 30, sz * 19) > 4 and lane(sx * 30, sz * 19) > 5) grove(b, sx * 30, sz * 19, k);

            if (pathDist(sx * 17, sz * 29) > 4 and lane(sx * 17, sz * 29) > 5) seating(b, sx * 17, sz * 29, sx * 0.6);
        }
    }

    const outer = [_][3]f32{ .{ 47, 25, 0.2 }, .{ 47, -27, 0.7 }, .{ -47, 26, 0.4 }, .{ -47, -25, 0.9 }, .{ 25, -47, 0.3 }, .{ -26, -47, 0.6 } };

    for (outer) |o| {
        if (busy(o[0], o[1], 4)) continue;

        bed(b, o[0], o[1], o[2]);
        seating(b, o[0] - std.math.copysign(@as(f32, 5.5), o[0]), o[1] - std.math.copysign(@as(f32, 6), o[1]), o[2] * 2);
    }

    for ([_]f32{ -1, 1 }) |sd| {
        for ([_]f32{ -1, 1 }) |se| {
            const a = std.math.atan2(se, sd) + 0.4;

            put(b, .flowers, @cos(a) * 13.5, @sin(a) * 13.5, a);
            put(b, .shrub, @cos(a + 0.12) * 13.8, @sin(a + 0.12) * 13.8, 0);
        }
    }
}

fn campusFill(b: *Builder) void {
    var i: u32 = 0;
    var placed: u32 = 0;

    while (i < 4000 and placed < 34) : (i += 1) {
        const x = b.rng.range(-ring, ring);
        const z = b.rng.range(-ring, ring);
        const box = @max(@abs(x), @abs(z));

        if (box < 42 or busy(x, z, 5)) continue;

        const r = b.rng.next();

        placed += 1;

        if (r < 0.3) putS(b, .tree, x, z, r * 20, b.rng.range(0.8, 1.1)) else if (r < 0.45) putS(b, .tree2, x, z, r * 9, 1) else if (r < 0.6) put(b, .shrub, x, z, 0) else if (r < 0.72) {
            const yaw = b.rng.range(0, pi);
            const c = @cos(yaw);
            const s = @sin(yaw);

            put(b, .hedge, x - c * 1, z + s * 1, yaw);
            put(b, .hedge, x + c * 1, z - s * 1, yaw);
        } else if (r < 0.8) {
            put(b, .hedge, x, z, 0);
            put(b, .hedge, x + 2, z, 0);
            put(b, .planter, x + 3.6, z, 0);
        } else if (r < 0.88) {
            put(b, .bench, x + 0.7, z + 1.6, pi + r);
        } else if (r < 0.94) {
            put(b, .crate, x, z, r * 7);
            put(b, .pallet, x + 1.5, z + 0.3, 0);
        } else {
            put(b, .pit, x, z, r * 5);
        }
    }

    var d: f32 = -ring + 1;

    while (d <= ring - 1) : (d += 5) {
        if (@abs(d) < 8) continue;

        const sides = [_][3]f32{ .{ d, ring, 0 }, .{ d, -ring, 0 }, .{ ring, d, half_pi }, .{ -ring, d, half_pi } };

        for (sides) |q| {
            if (nearBuilding(q[0], q[1], 3)) continue;

            const h = hash(q[0], q[1]);

            const run_on = hash(@floor(q[0] / 18), @floor(q[1] / 18) + q[2]) < 0.5;

            if (run_on and h < 0.22) put(b, .hedge, q[0], q[1], q[2]) else if (h < 0.05) put(b, .shrub, q[0], q[1], 0);
        }
    }
}

fn build(b: *Builder) void {
    for (labs, 0..) |l, i| labSite(b, l, i);

    for (sites) |s| site(b, s);

    quad(b);
    innerRing(b);
    grounds(b);
    greenery(b);
    pathLamps(b);
    quadClusters(b);
    campusFill(b);
}

fn lift(p: api.Vec3) api.Vec3 {
    var y = p.y;

    for (api.world.pieces) |piece| {
        const bb = piece.shape.bounds();

        if (p.x < bb.min.x or p.x > bb.max.x or p.z < bb.min.z or p.z > bb.max.z) continue;

        if (bb.max.y > y and bb.max.y < p.y + 1.5) y = bb.max.y;
    }

    return vec(p.x, y, p.z);
}

fn spots(gpa: std.mem.Allocator) void {
    api.world.autoSpots(gpa, .{ .loot = 28, .vehicles = 2 });

    for (api.world.weapon_spots) |*w| w.* = lift(w.*);

    for (api.world.spawns) |*w| w.* = lift(w.*);
}
