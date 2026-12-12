const std = @import("std");
const api = @import("api.zig");
const vec = api.vec;
const Builder = api.Builder;
const hp = api.half_pi;

pub const def: api.Def = .{
    .name = "Sci-Fi",
    .note = "Night market beneath the orbital interchange",
    .tint = .{ 96, 73, 147 },
    .ready = true,
    .half = 76,
    .play = 37,
    .facet = 1.5,
    .occluders = true,
    .height = api.flatGround,
    .ground = ground,
    .build = build,
    .spots = spots,
    .props = &table,
    .palette = .{
        .sun_dir = .{ -0.62, 0.67, -0.41 },
        .sun_tint = .{ 1.02, 0.99, 0.92 },
        .grade_tint = .{ 1.0, 1.0, 1.0 },
        .grade_sat = 1.08,
        .fog = 0.0012,
        .fog_color = .{ 0.048, 0.067, 0.079 },
        .zenith = .{ 0.013, 0.021, 0.034 },
        .sun_disk = 0,
        .sky = "night_market",
        .sun_light = .{ 0.58, 0.66, 0.80 },
        .sky_fill = .{ 0.79, 0.84, 0.95 },
        .ground_fill = .{ 0.68, 0.69, 0.73 },
        .fog_start = 30,
    },
    .backdrop = .{ 16, 24, 30 },
    .floor_y = -2,
    .scatter = .{ .enabled = false },
};

const KitKind = enum { arcade, market, relay, crown, deck, incline, freight, floor, kiosk, exchange, landing, retail, wayfinding, terminal, pier };
const kit = api.Kit(KitKind);

fn prop(comptime name: []const u8, size: [3]f32, collide: api.props.Collide) api.Info {
    return .{
        .file = "night_market/" ++ name ++ ".glb",
        .scale = 1,
        .collide = collide,
        .group = .building,
        .foliage = false,
        .min = .{ -size[0] / 2, -0.5, -size[2] / 2 },
        .max = .{ size[0] / 2, size[1], size[2] / 2 },
    };
}

const table = [_]api.Info{
    prop("arcade", .{ 12, 24.4, 10 }, .box),
    prop("market", .{ 10, 16.4, 9 }, .box),
    prop("relay", .{ 11, 37.4, 10 }, .box),
    prop("crown", .{ 43, 1.1, 43 }, .none),
    prop("deck", .{ 4.8, 1, 12 }, .none),
    prop("incline", .{ 4.8, 5, 12 }, .none),
    prop("freight", .{ 2.4, 1.4, 1.5 }, .box),
    prop("market_floor", .{ 84, 0.01, 84 }, .none),
    prop("kiosk", .{ 5, 4.32, 3.4 }, .box),
    prop("exchange", .{ 5.5, 8.38, 6.2 }, .box),
    prop("landing", .{ 7.4, 4, 13 }, .none),
    prop("retail", .{ 5.5, 12.1, 5.36 }, .box),
    prop("wayfinding", .{ 5.8, 8.65, 2.4 }, .none),
    prop("terminal", .{ 1.7, 1.55, 1.15 }, .box),
    prop("pier", .{ 0.4, 3.68, 0.46 }, .none),
};

fn ground(x: f32, z: f32) api.Rgb {
    const t = api.terrain;
    const service_lane = @min(@abs(x), @abs(z));
    const aggregate = t.fbm(x * 0.56 + 7, z * 0.43);
    const washed = t.fbm(x * 0.08, z * 0.13 - 9);
    const pigment = api.mix3(.{ 42, 48, 60 }, .{ 66, 72, 82 }, washed);
    const mat = api.mix3(pigment, .{ 55, 63, 72 }, 1 - t.smooth(3, 6, service_lane));
    return api.shade(mat, 0.90 + aggregate * 0.20);
}

fn spots(gpa: std.mem.Allocator) void {
    api.world.autoSpots(gpa, .{ .vehicles = 0 });
    // The automatic outdoor spacing yields only three starts in this compact arena.
    const starts = [_]api.Vec3{
        vec(-21, 0, -20),  vec(21, 0, 20),    vec(-21, 0, 20),   vec(21, 0, -20),
        vec(-7, 0, -21),   vec(8, 0, 23.5),   vec(-17, 0, -8.5), vec(18, 0, -5),
        vec(-12, 4.02, 8), vec(12, 4.02, -8),
    };
    const where = gpa.dupe(api.Vec3, &starts) catch return;
    const facing = gpa.alloc(f32, starts.len) catch {
        gpa.free(where);
        return;
    };
    for (starts, facing) |p, *yaw| yaw.* = std.math.atan2(-p.x, -p.z);
    gpa.free(api.world.spawns);
    gpa.free(api.world.spawn_yaws);
    api.world.spawns = where;
    api.world.spawn_yaws = facing;
}

fn put(b: *Builder, kind: KitKind, x: f32, y: f32, z: f32, yaw: f32, scale: f32) void {
    b.putAt(kit.of(kind), vec(x, y, z), yaw, scale);
}

fn block(b: *Builder, x: f32, z: f32, w: f32, d: f32, lo: f32, hi: f32) void {
    b.solid(.{ .box = .{ .min = vec(x - w / 2, lo, z - d / 2), .max = vec(x + w / 2, hi, z + d / 2) } });
}

fn galleries(b: *Builder) void {
    for ([_]f32{ -12, 12 }) |x| {
        for ([_]f32{ -1, 1 }) |side| {
            put(b, .incline, x, 0, side * 18, if (side > 0) 0 else 2 * hp, 1);
            b.solid(.{ .ramp = .{ .min = vec(x - 2.4, 0, side * 18 - 6), .max = vec(x + 2.4, 4, side * 18 + 6), .rise = if (side > 0) .neg_z else .pos_z } });
            put(b, .deck, x, 4, side * 6, 0, 1);
            block(b, x, side * 6, 4.8, 12, 3.68, 4);
            for ([_]f32{ -2.32, 2.32 }) |dx| {
                block(b, x + dx, side * 6, 0.12, 7, 4, 5.04);
                // Short rail sections follow the accessible ramp surface.
                for (0..6) |j| {
                    const along = 1 + 2 * @as(f32, @floatFromInt(j));
                    const base = 4 - along / 3;
                    block(b, x + dx, side * (12 + along), 0.12, 2, base - 0.33, base + 1.04);
                }
            }
            for ([_]f32{ -1.8, 1.8 }) |dx| {
                put(b, .pier, x + dx, 0, side * 10, 0, 1);
                block(b, x + dx, side * 10, 0.4, 0.46, 0, 3.68);
            }
        }
    }
    for ([_]f32{ -6, 6 }) |x| {
        put(b, .deck, x, 4.015, 0, hp, 1);
        block(b, x, 0, 12, 4.8, 3.7, 4.015);
        for ([_]f32{ -2.32, 2.32 }) |z| block(b, x, z, 7, 0.12, 4.015, 5.055);
    }
}

fn build(b: *Builder) void {
    put(b, .floor, 0, 0.015, 0, 0, 1);
    // The outer towers enclose the lowered market streets.
    put(b, .arcade, 0, 0, -25, 0, 1.12);
    put(b, .relay, 25, 0, 0, -hp, 1);
    put(b, .arcade, 0, 0, 31, 2 * hp, 1.04);
    put(b, .relay, -25, 0, 0, hp, 1);
    put(b, .crown, 0, 17.4, 9, 0, 0.94);
    galleries(b);
    put(b, .kiosk, -4, 0, -7, hp, 1);
    // The narrow windowed block and broad right-hand landing define the two sides of the market lane.
    put(b, .exchange, 5.2, 0, 7.8, hp, 1);
    put(b, .landing, -17.98, 0, 3.4, 0, 1);
    block(b, -17.98, 3.4, 7.4, 13, 0, 4);
    block(b, -19.63, 6.6, 2.0, 1.27, 4, 4.68);
    put(b, .retail, -5.5, 0, 19.4, 2 * hp, 1.05);
    put(b, .retail, 5.4, 0, 17.7, hp, 0.84);
    put(b, .retail, -23.8, 0, 9.8, hp, 1.48);
    put(b, .retail, 23.8, 0, 9.8, hp, 1.48);
    put(b, .wayfinding, -19.05, 4.25, 1.8, 2.28, 1);
    put(b, .terminal, -7.4, 0, -10.2, 0.3, 1);
    put(b, .terminal, 8.2, 0, 5.1, -hp, 1);
    put(b, .terminal, -18.8, 0, -7.5, hp, 1);
    put(b, .terminal, 2, 0, 12.3, 2 * hp, 1);
    put(b, .kiosk, -18, 0, 16, hp, 0.9);
    put(b, .kiosk, 18, 0, -16, -hp, 0.9);
    for ([_]f32{ -1, 1 }, 0..) |sx, i| {
        for ([_]f32{ -1, 1 }, 0..) |sz, j| {
            const mirror = i == j;
            const front: f32 = if (sz < 0) 0 else 2 * hp;
            put(b, if (mirror) .market else .arcade, sx * 18, 0, sz * 29, front, if (mirror) 1.13 else 0.93);
            put(b, .market, sx * 29, 0, sz * 15, -sx * hp, if (mirror) 0.96 else 1.16);
            put(b, if (mirror) .relay else .arcade, sx * 34, 0, sz * 33, -sx * hp, if (mirror) 1.15 else 1.4);
            // Recessed streets reveal a second row of towers above the lower rooftops.
            put(b, if (mirror) .relay else .arcade, sx * 12, 0, sz * 45, front, if (mirror) 1.34 else 1.53);
            put(b, if (mirror) .arcade else .relay, sx * 47, 0, sz * 11, -sx * hp, if (mirror) 1.42 else 1.28);
            put(b, .relay, sx * 44, 0, sz * 46, front, if (mirror) 1.02 else 1.55);
            put(b, .freight, sx * 6, 0, sz * 12, hp, 1.15);
            put(b, .freight, sx * 5, 0, sz * 14, 0, 0.72);
            put(b, .terminal, sx * 20, 0, sz * 11, -sx * hp, 1);
        }
    }
}
