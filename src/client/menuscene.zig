const std = @import("std");
const shared = @import("shared");

const api = shared.maps.api;
const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;
const Vec3 = shared.math.Vec3;
const Builder = api.Builder;
const Kind = api.Kind;

const focal: f32 = 1.7437;
const horizon: f32 = 623;
const eye: f32 = 0.62;
const stand_x: f32 = 490;
const frame: f32 = 1022;
const stand_offset: f32 = 0.4776;
const stand_z: f32 = 4.62;

const Local = enum { pine, pines, young, fern, walltent, tent, lookout, crate, chest, barrel, rock, firewood, grass, ledge };

const sources = [_]struct { file: []const u8, group: props.Group }{
    .{ .file = "forest/pine.glb", .group = .tree },
    .{ .file = "forest/pines.glb", .group = .tree },
    .{ .file = "forest/young.glb", .group = .tree },
    .{ .file = "forest/fern.glb", .group = .ground },
    .{ .file = "menu/walltent.glb", .group = .street },
    .{ .file = "menu/tent.glb", .group = .street },
    .{ .file = "forest/lookout.glb", .group = .building },
    .{ .file = "menu/chest.glb", .group = .street },
    .{ .file = "menu/crate.glb", .group = .street },
    .{ .file = "forest/barrel.glb", .group = .street },
    .{ .file = "forest/rock.glb", .group = .rock },
    .{ .file = "forest/firewood.glb", .group = .street },
    .{ .file = "menu/tuft.glb", .group = .ground },
    .{ .file = "menu/ledge.glb", .group = .rock },
};

var table: [sources.len]props.Info = undefined;
var def: api.Def = undefined;

pub fn activate() void {
    for (&table, sources) |*info, source| info.* = .{ .file = source.file, .scale = 1, .collide = .none, .group = source.group, .foliage = false, .min = .{ -3, 0, -3 }, .max = .{ 3, 9, 3 } };

    def = .{
        .name = "Menu",
        .note = "",
        .tint = .{ 0, 0, 0 },
        .half = 170,
        .play = 160,
        .facet = 1.25,
        .height = height,
        .ground = ground,
        .build = build,
        .spots = spots,
        .layers = true,
        .uv_scale = 64,
        .props = &table,
        .palette = .{
            .sun_dir = .{ 0.62, 0.42, -0.66 },
            .sun_tint = .{ 1.22, 0.98, 0.76 },
            .grade_tint = .{ 1.03, 1.0, 0.96 },
            .grade_sat = 1.12,
            .fog = 0.0105,
            .fog_color = .{ 0.34, 0.4, 0.5 },
            .amb_sky = .{ 0.84, 0.94, 1.14 },
            .amb_ground = .{ 0.74, 0.7, 0.58 },
            .shade_tint = .{ 0.86, 0.92, 1.1 },
            .zenith = .{ 0.07, 0.11, 0.2 },
            .ao = 0.75,
            .sun_light = .{ 1.08, 0.84, 0.58 },
            .sky_fill = .{ 0.46, 0.55, 0.74 },
            .ground_fill = .{ 0.46, 0.44, 0.38 },
            .haze = 0.4,
        },
        .backdrop = .{ 54, 74, 84 },
        .floor_y = -9,
        .scatter = .{ .flowers = 0, .litter = 0.25, .pebbles = 0.7 },
    };
    shared.maps.stage = &def;
}

fn wx(sx: f32, z: f32) f32 {
    return -((sx - stand_x) / frame - stand_offset) * z / focal;
}

fn wy(sy: f32, z: f32) f32 {
    return eye - (sy - horizon) / frame * z / focal;
}

fn bump(z: f32, at: f32, wide: f32) f32 {
    const d = (z - at) / wide;

    return @exp(-d * d);
}

const profile = [_][2]f32{ .{ -200, -0.45 }, .{ 6.5, -0.45 }, .{ 13, -0.9 }, .{ 21, -1.7 }, .{ 31, -2.7 }, .{ 52, -3.3 }, .{ 200, -3.3 } };

fn height(x: f32, z: f32) f32 {
    var base: f32 = profile[0][1];

    for (profile[1..], 0..) |p, i| {
        const q = profile[i];

        if (z >= q[0]) base = std.math.lerp(q[1], p[1], terrain.smooth(q[0], p[0], z));
    }

    const near = bump(z, 82, 13) * (1.6 + 6.5 * terrain.fbm(x * 0.045 + 7, 3.1));
    const far = terrain.smooth(96, 136, z) * (3.5 + 17 * terrain.fbm(x * 0.022 + 19, 8.4));
    const ripple = (terrain.fbm(x * 0.12, z * 0.12) - 0.45) * 0.5 * terrain.smooth(6, 14, z);

    return base + near + far + ripple;
}

fn ground(x: f32, z: f32) api.Rgb {
    const p1 = terrain.fbm(x * 0.16 + 11, z * 0.16 - 4);
    const p2 = terrain.fbm(x * 0.5 - 3, z * 0.5 + 8);
    var c = api.mix3(.{ 92, 104, 56 }, .{ 134, 132, 72 }, terrain.smooth(0.35, 0.62, p1));

    c = api.mix3(c, .{ 74, 90, 52 }, terrain.smooth(0.5, 0.72, p2) * 0.6);

    const yard = bump(z, 15, 8) * bump(x, 1, 13);

    c = api.mix3(c, .{ 132, 106, 76 }, terrain.smooth(0.3, 0.75, yard * (0.5 + terrain.fbm(x * 0.28, z * 0.28))));
    c = api.mix3(c, .{ 46, 70, 58 }, terrain.smooth(34, 62, z));
    c = api.mix3(c, .{ 52, 72, 86 }, terrain.smooth(100, 150, z));

    return api.shade(c, 0.94 + terrain.fbm(x * 0.11, z * 0.11) * 0.12);
}

fn kind(which: Local) Kind {
    return api.kind(@backingInt(which));
}

fn put(b: *Builder, which: Local, x: f32, z: f32, yaw: f32, scale: f32) void {
    b.put(kind(which), x, z, yaw, scale);
}

fn tree(b: *Builder, which: Local, sx: f32, top: f32, z: f32, yaw: f32) void {
    const x = wx(sx, z);
    const tall: f32 = if (which == .young) 3.05 else 9.05;

    put(b, which, x, z, yaw, @max(0.2, (wy(top, z) - height(x, z)) / tall));
}

const Spot = struct { sx: f32, z: f32, yaw: f32, scale: f32, lift: f32 = 0 };

fn row(b: *Builder, which: Local, list: []const Spot) void {
    for (list) |s| {
        const x = wx(s.sx, s.z);

        b.putAt(kind(which), api.vec(x, height(x, s.z) + s.lift, s.z), s.yaw, s.scale);
    }
}

fn camp(b: *Builder) void {
    row(b, .walltent, &.{.{ .sx = 80, .z = 14.5, .yaw = 2.5, .scale = 0.6 }});
    row(b, .crate, &.{
        .{ .sx = 66, .z = 10.2, .yaw = 3.34, .scale = 0.56 },
        .{ .sx = 180, .z = 10.9, .yaw = 2.92, .scale = 0.52 },
        .{ .sx = 440, .z = 15.5, .yaw = 3.4, .scale = 0.5 },
    });
    row(b, .chest, &.{
        .{ .sx = 92, .z = 10.2, .yaw = 3.5, .scale = 0.5, .lift = 0.68 },
        .{ .sx = 392, .z = 15, .yaw = 2.9, .scale = 0.52 },
    });
    row(b, .barrel, &.{ .{ .sx = 262, .z = 13.5, .yaw = 0, .scale = 0.72 }, .{ .sx = 880, .z = 18, .yaw = 1, .scale = 0.85 } });
    row(b, .tent, &.{.{ .sx = 668, .z = 20, .yaw = 2.2, .scale = 0.78 }});
    row(b, .lookout, &.{.{ .sx = 765, .z = 30, .yaw = 3.5, .scale = 0.5 }});
    row(b, .walltent, &.{.{ .sx = 1130, .z = 27, .yaw = 3.7, .scale = 0.62 }});
    row(b, .firewood, &.{.{ .sx = 960, .z = 19, .yaw = 1.5, .scale = 0.75 }});
}

fn rocks(b: *Builder) void {
    const x = wx(stand_x, stand_z);

    b.putAt(kind(.ledge), api.vec(x, -0.648, stand_z + 0.12), 0.12, 1);

    row(b, .rock, &.{
        .{ .sx = 70, .z = 4.9, .yaw = 0.6, .scale = 0.4, .lift = -0.08 },
        .{ .sx = 925, .z = 5.8, .yaw = 2.4, .scale = 0.36, .lift = -0.06 },
        .{ .sx = 820, .z = 11.5, .yaw = 4.1, .scale = 0.46, .lift = -0.1 },
    });
}

const ridge = [_][3]f32{
    .{ 8, 470, 33 },    .{ 58, 520, 40 },  .{ 190, 432, 30 },  .{ 246, 400, 36 },  .{ 296, 474, 28 },
    .{ 345, 520, 44 },  .{ 560, 505, 42 }, .{ 618, 468, 36 },  .{ 660, 540, 31 },  .{ 856, 480, 34 },
    .{ 905, 520, 40 },  .{ 960, 452, 31 }, .{ 1040, 500, 45 }, .{ 1180, 430, 33 }, .{ 1260, 490, 40 },
    .{ 1360, 455, 36 }, .{ -90, 430, 30 }, .{ -190, 500, 38 }, .{ 1470, 520, 44 }, .{ 1580, 440, 32 },
};

fn woods(b: *Builder) void {
    for (ridge, 0..) |t, i| tree(b, if (i % 4 == 1) .pines else .pine, t[0], t[1], t[2], @as(f32, @floatFromInt(i)) * 1.7);

    var i: u32 = 0;

    while (i < 1500) : (i += 1) {
        const z = b.rng.range(34, 150);
        const x = b.rng.range(-75, 75);
        const clump = terrain.fbm(x * 0.07 + 2, z * 0.07);

        if (clump < 0.42 or (z > 72 and z < 90 and clump < 0.5)) continue;

        put(b, .pine, x, z, b.rng.range(0, std.math.tau), b.rng.range(0.28, 0.62));
    }
}

fn meadow(b: *Builder) void {
    var i: u32 = 0;

    while (i < 2600) : (i += 1) {
        const z = b.rng.range(3.1, 24);
        const x = b.rng.range(-0.75, 0.75) * z;
        const ox = x - wx(stand_x, stand_z);
        const oz = z - stand_z;

        if (ox * ox * 0.45 + oz * oz < 0.95) continue;
        if (terrain.fbm(x * 0.55, z * 0.55) < 0.48) continue;

        const yaw = b.rng.range(0, std.math.tau);
        const scale = b.rng.range(0.1, 0.24);

        if (i % 3 == 0) put(b, .grass, x, z, yaw, scale);
    }

    i = 0;

    while (i < 420) : (i += 1) {
        const a = b.rng.range(0, std.math.tau);
        const d = b.rng.range(1.5, 3.2);
        const x = wx(stand_x, stand_z) + @cos(a) * d * 1.25;
        const z = stand_z + 0.4 + @sin(a) * d;

        if (z < 3.6) continue;

        const yaw = b.rng.range(0, std.math.tau);
        const scale = b.rng.range(0.16, 0.34);

        if (i % 2 == 0) put(b, .grass, x, z, yaw, scale);
    }

    i = 0;

    while (i < 70) : (i += 1) {
        const z = b.rng.range(17, 40);
        const x = b.rng.range(-0.75, 0.75) * z;

        put(b, .fern, x, z, b.rng.range(0, std.math.tau), b.rng.range(0.45, 0.8));
    }
}

fn build(b: *Builder) void {
    camp(b);
    rocks(b);
    woods(b);
    meadow(b);
}

fn spots(gpa: std.mem.Allocator) void {
    world.spawns = gpa.dupe(Vec3, &.{api.vec(0, height(0, -60), -60)}) catch &.{};
    world.spawn_yaws = gpa.dupe(f32, &.{0}) catch &.{};
}
