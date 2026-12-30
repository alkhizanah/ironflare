const std = @import("std");
const api = @import("api.zig");

const geom = api.geom;
const t = api.terrain;
const wd = api.world;
const vec = api.vec;
const Vec3 = api.Vec3;
const Builder = api.Builder;
const Rise = geom.Rise;

pub const edge: f32 = 52;
pub const half: f32 = 60;
pub const deep: f32 = -2.4;
pub const level: f32 = -1.5;
pub const up: f32 = 3.2;
pub const roof: f32 = 6.4;

pub const def: api.Def = .{
    .name = "Neon City",
    .note = "Canal streets at night",
    .tint = .{ 64, 190, 214 },
    .ready = true,
    .half = half,
    .play = edge + 4,
    .facet = 2,
    .height = height,
    .ground = ground,
    .footing = footing,
    .sea = .{ .level = level, .offshore = canalDepth, .top = 0, .pond = true, .calm = 0.9 },
    .occluders = true,
    .build = build,
    .spots = spots,
    .palette = .{
        .sun_dir = .{ -0.42, 0.7, 0.58 },
        .sun_tint = .{ 0.78, 0.92, 1.18 },
        .grade_tint = .{ 1, 1, 1 },
        .grade_sat = 1.04,
        .fog = 0.006,
        .fog_color = .{ 0.1, 0.13, 0.24 },
        .amb_sky = .{ 0.8, 0.94, 1.3 },
        .amb_ground = .{ 0.72, 0.7, 0.86 },
        .shade_tint = .{ 0.94, 0.95, 1.06 },
        .zenith = .{ 0.02, 0.03, 0.09 },
        .ao = 0.5,
    },
    .backdrop = .{ 30, 36, 62 },
    .paved = true,
    .scatter = .{ .enabled = false },
    .car_top = 24,
    .grip = 0.86,
};

pub const Skin = enum(u8) { quay, slab, bridge, cover, road, stair, rail, post, edge, crate, container, pipe, stall, kiosk, vending, bench, planter, vent, barrier, block, tunnel, head, plain, shop, diner, door, shutter, grille, pipes, band, teal, window1, window2, window3, window4, lamp, mast, bollard, bin, blade, board, shelf, counter, table, tube };

pub const Part = struct {
    min: Vec3,
    max: Vec3,
    skin: Skin,
    style: u8 = 0,
    face: u2 = 0,
    rise: ?Rise = null,
};

pub const max_parts = 900;
pub var store: [max_parts]Part = undefined;
pub var count: usize = 0;

pub fn parts() []const Part {
    return store[0..count];
}

pub const Rect = struct { x0: f32, z0: f32, x1: f32, z1: f32 };

pub const canal = [_]Rect{
    .{ .x0 = -60, .z0 = 4, .x1 = 6, .z1 = 14 },
    .{ .x0 = -4, .z0 = -14, .x1 = 6, .z1 = 14 },
    .{ .x0 = -4, .z0 = -14, .x1 = 60, .z1 = -4 },
};

fn inside(r: Rect, x: f32, z: f32) f32 {
    return @min(@min(x - r.x0, r.x1 - x), @min(z - r.z0, r.z1 - z));
}

pub fn canalDepth(x: f32, z: f32) f32 {
    var best: f32 = -1e9;

    for (canal) |r| best = @max(best, inside(r, x, z));

    return best;
}

fn height(x: f32, z: f32) f32 {
    return if (canalDepth(x, z) >= 0) deep else 0;
}

fn ground(x: f32, z: f32) api.Rgb {
    const n = t.fbm(x * 0.21 + 7, z * 0.21 - 3);
    const k = 0.86 + n * 0.28;

    if (canalDepth(x, z) >= 0) return api.shade(.{ 46, 62, 78 }, k);

    return api.shade(.{ 74, 78, 92 }, k);
}

const Floor = struct { x0: f32, z0: f32, x1: f32, z1: f32, y0: f32, y1: f32, rise: ?Rise = null };

const ramps = [_]Floor{
    .{ .x0 = -44, .z0 = 4, .x1 = -39, .z1 = 6.4, .y0 = deep, .y1 = 0, .rise = .neg_x },
    .{ .x0 = -19, .z0 = 11.6, .x1 = -14, .z1 = 14, .y0 = deep, .y1 = 0, .rise = .neg_x },
    .{ .x0 = -4, .z0 = -11.6, .x1 = -1.6, .z1 = -6.6, .y0 = deep, .y1 = 0, .rise = .neg_z },
    .{ .x0 = 14, .z0 = -14, .x1 = 19, .z1 = -11.6, .y0 = deep, .y1 = 0, .rise = .neg_x },
    .{ .x0 = 46, .z0 = -14, .x1 = 51, .z1 = -11.6, .y0 = deep, .y1 = 0, .rise = .neg_x },
    .{ .x0 = 33, .z0 = -6.4, .x1 = 38, .z1 = -4, .y0 = deep, .y1 = 0, .rise = .pos_x },
    .{ .x0 = -4, .z0 = -24, .x1 = 2.4, .z1 = -20.4, .y0 = 0, .y1 = up, .rise = .neg_x },
    .{ .x0 = -14.4, .z0 = -24, .x1 = -8, .z1 = -20.4, .y0 = up, .y1 = roof, .rise = .neg_x },
    .{ .x0 = -14.4, .z0 = -3.4, .x1 = -8, .z1 = -0.4, .y0 = 0, .y1 = up, .rise = .pos_x },
    .{ .x0 = 24, .z0 = -32, .x1 = 31, .z1 = -24, .y0 = 0, .y1 = up, .rise = .pos_z },
    .{ .x0 = 24, .z0 = 34, .x1 = 31, .z1 = 42, .y0 = 0, .y1 = up, .rise = .neg_z },
    .{ .x0 = 31, .z0 = 26, .x1 = 39, .z1 = 32, .y0 = 0, .y1 = up, .rise = .neg_x },
    .{ .x0 = 8, .z0 = 8, .x1 = 11, .z1 = 14.4, .y0 = 0, .y1 = up, .rise = .neg_z },
    .{ .x0 = 14, .z0 = 12, .x1 = 17, .z1 = 15.2, .y0 = 0, .y1 = 1.6, .rise = .neg_z },
    .{ .x0 = 14, .z0 = 4, .x1 = 17.2, .z1 = 6.6, .y0 = 1.6, .y1 = up, .rise = .neg_x },
    .{ .x0 = -32.4, .z0 = 28, .x1 = -26, .z1 = 31.2, .y0 = 0, .y1 = up, .rise = .pos_x },
    .{ .x0 = 4, .z0 = 28, .x1 = 10.4, .z1 = 31.2, .y0 = 0, .y1 = up, .rise = .neg_x },
    .{ .x0 = 37.6, .z0 = 18, .x1 = 44, .z1 = 20.4, .y0 = 0, .y1 = up, .rise = .pos_x },
};

const road_ramp = 9;

const decks = [_]Floor{
    .{ .x0 = -46.4, .z0 = 4, .x1 = -44, .z1 = 6.4, .y0 = 0, .y1 = 0 },
    .{ .x0 = -21.4, .z0 = 11.6, .x1 = -19, .z1 = 14, .y0 = 0, .y1 = 0 },
    .{ .x0 = -4, .z0 = -14, .x1 = -1.6, .z1 = -11.6, .y0 = 0, .y1 = 0 },
    .{ .x0 = 44, .z0 = -14, .x1 = 46, .z1 = -11.6, .y0 = 0, .y1 = 0 },
    .{ .x0 = 11.6, .z0 = -14, .x1 = 14, .z1 = -11.6, .y0 = 0, .y1 = 0 },
    .{ .x0 = 38, .z0 = -6.4, .x1 = 40, .z1 = -4, .y0 = 0, .y1 = 0 },
    .{ .x0 = -36, .z0 = 4, .x1 = -30, .z1 = 14, .y0 = 0, .y1 = 0 },
    .{ .x0 = 40, .z0 = -14, .x1 = 46, .z1 = -4, .y0 = 0, .y1 = 0 },
    .{ .x0 = -8, .z0 = -24, .x1 = -4, .z1 = 0, .y0 = up, .y1 = up },
    .{ .x0 = -4, .z0 = -4, .x1 = 6, .z1 = 0, .y0 = up, .y1 = up },
    .{ .x0 = 6, .z0 = -4, .x1 = 14, .z1 = 8, .y0 = up, .y1 = up },
    .{ .x0 = 14, .z0 = -2, .x1 = 24, .z1 = 2, .y0 = up, .y1 = up },
    .{ .x0 = 24, .z0 = -24, .x1 = 31, .z1 = 12, .y0 = up, .y1 = up },
    .{ .x0 = 24, .z0 = 22, .x1 = 31, .z1 = 34, .y0 = up, .y1 = up },
    .{ .x0 = 14, .z0 = 2, .x1 = 20, .z1 = 12, .y0 = 1.6, .y1 = 1.6 },
    .{ .x0 = -18, .z0 = -24, .x1 = -14.4, .z1 = -20, .y0 = roof, .y1 = roof },
    .{ .x0 = -24, .z0 = -20, .x1 = -8, .z1 = -14.6, .y0 = roof, .y1 = roof },
    .{ .x0 = -11, .z0 = 28, .x1 = 4, .z1 = 32, .y0 = up, .y1 = up },
    .{ .x0 = 44, .z0 = 10, .x1 = 52, .z1 = 20.4, .y0 = up, .y1 = up },
};

fn footing(x: f32, z: f32) api.Footing {
    for (ramps) |f| {
        if (x < f.x0 or x > f.x1 or z < f.z0 or z > f.z1) continue;

        const r: geom.Ramp = .{ .min = vec(f.x0, f.y0, f.z0), .max = vec(f.x1, f.y1, f.z1), .rise = f.rise.? };

        return .{ .deck = r.heightAt(x, z) };
    }

    for (decks) |f| {
        if (x >= f.x0 and x <= f.x1 and z >= f.z0 and z <= f.z1) return .{ .deck = f.y0 };
    }

    const depth = canalDepth(x, z);

    return if (depth < 0 and depth > -2) .{ .deck = 0 } else .ground;
}

var b: *Builder = undefined;

fn tone(skin: Skin) api.Tone {
    return switch (skin) {
        .quay, .slab, .bridge, .cover, .edge => .f_floor_dark,
        .road => .tarmac,
        .stair => .concrete,
        .rail, .post, .lamp, .mast, .bollard, .bin, .blade, .board => .pole,
        .shelf, .counter, .table => .wood,
        .crate => .f_crate,
        .container => .f_container_blue,
        .pipe, .vent => .f_pipe,
        .stall => .wood,
        .kiosk => .f_crate_teal,
        .vending => .f_container_red,
        .bench => .f_wood_pallet,
        .planter => .plinth,
        .tunnel => .f_black,
        .barrier => .f_hazard,
        .head => .f_grey_dark,
        else => .f_grey,
    };
}

fn note(p: Part) void {
    if (count == store.len) return;

    store[count] = p;
    count += 1;
}

fn facing(skin: Skin, style: u8, face: u2, x0: f32, y0: f32, z0: f32, x1: f32, y1: f32, z1: f32) void {
    const lo = vec(x0, y0, z0);
    const hi = vec(x1, y1, z1);

    note(.{ .min = lo, .max = hi, .skin = skin, .style = style, .face = face });
    b.mass(lo, hi, tone(skin));
}

fn solid(skin: Skin, style: u8, x0: f32, y0: f32, z0: f32, x1: f32, y1: f32, z1: f32) void {
    facing(skin, style, 0, x0, y0, z0, x1, y1, z1);
}

fn body(skin: Skin, x0: f32, y0: f32, z0: f32, x1: f32, y1: f32, z1: f32) void {
    b.mass(vec(x0, y0, z0), vec(x1, y1, z1), tone(skin));
}

fn slope(skin: Skin, f: Floor) void {
    const lo = vec(f.x0, f.y0, f.z0);
    const hi = vec(f.x1, f.y1, f.z1);
    const rise = f.rise.?;

    note(.{ .min = lo, .max = hi, .skin = skin, .rise = rise });
    b.solid(.{ .ramp = .{ .min = lo, .max = hi, .rise = rise } });

    const along_x = rise == .pos_x or rise == .neg_x;
    const run = if (along_x) f.x1 - f.x0 else f.z1 - f.z0;
    const steps: usize = 8;

    for (0..steps) |i| {
        const a = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(steps));
        const c = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(steps));
        const top = f.y0 + (f.y1 - f.y0) * (if (rise == .pos_x or rise == .pos_z) a else 1 - c) + 0.02;
        const s0 = if (along_x) vec(f.x0 + run * a, f.y0 - 0.1, f.z0) else vec(f.x0, f.y0 - 0.1, f.z0 + run * a);
        const s1 = if (along_x) vec(f.x0 + run * c, top, f.z1) else vec(f.x1, top, f.z0 + run * c);

        b.deco(s0, s1, .concrete);
    }
}

fn bay(code: u8) ?Skin {
    return switch (code) {
        's' => .shop,
        'n' => .diner,
        'd' => .door,
        'v' => .shutter,
        'g' => .grille,
        'p' => .pipes,
        'b' => .band,
        't' => .teal,
        '1' => .window1,
        '2' => .window2,
        '3' => .window3,
        '4' => .window4,
        'o' => null,
        'r' => .rail,
        else => .plain,
    };
}

fn row(face: u2, from: f32, at: f32, y: f32, style: u8, codes: []const u8) void {
    const along_x = face == 0 or face == 2;
    const inner: f32 = if (face == 0 or face == 1) at - 0.4 else at;

    for (codes, 0..) |code, i| {
        const a = from + 4 * @as(f32, @floatFromInt(i));
        const skin = bay(code) orelse continue;

        if (skin == .rail) {
            if (along_x) railX(a, a + 4, inner + 0.2, y) else railZ(a, a + 4, inner + 0.2, y);

            continue;
        }

        const lo = if (along_x) vec(a, y, inner) else vec(inner, y, a);
        const hi = if (along_x) vec(a + 4, y + up, inner + 0.4) else vec(inner + 0.4, y + up, a + 4);

        note(.{ .min = lo, .max = hi, .skin = skin, .style = style, .face = face });

        if (skin != .door) {
            b.mass(lo, hi, tone(skin));

            continue;
        }

        const cuts = [_][3]f32{ .{ 0, 0.7, 0 }, .{ 3.3, 4, 0 }, .{ 0.7, 3.3, 2.6 } };

        for (cuts) |c| {
            if (along_x) body(skin, a + c[0], y + c[2], inner, a + c[1], y + up, inner + 0.4) else body(skin, inner, y + c[2], a + c[0], inner + 0.4, y + up, a + c[1]);
        }
    }
}

fn corners(x0: f32, z0: f32, x1: f32, z1: f32, y: f32, lit: u8) void {
    for ([_]f32{ x0 + 0.2, x1 - 0.2 }) |x| {
        for ([_]f32{ z0 + 0.2, z1 - 0.2 }) |z| post(lit, x, z, y, y + up, 0.6);
    }
}

fn railX(x0: f32, x1: f32, z: f32, y: f32) void {
    solid(.rail, 0, x0, y, z - 0.06, x1, y + 1.05, z + 0.06);
}

fn railZ(z0: f32, z1: f32, x: f32, y: f32) void {
    solid(.rail, 1, x - 0.06, y, z0, x + 0.06, y + 1.05, z1);
}

fn edgeX(face: u2, x0: f32, x1: f32, z: f32, y: f32) void {
    facing(.edge, 0, face, x0, y, z - 0.15, x1, y + 1.1, z + 0.15);
}

fn edgeZ(face: u2, z0: f32, z1: f32, x: f32, y: f32) void {
    facing(.edge, 0, face, x - 0.15, y, z0, x + 0.15, y + 1.1, z1);
}

fn post(style: u8, x: f32, z: f32, y0: f32, y1: f32, w: f32) void {
    solid(.post, style, x - w / 2, y0, z - w / 2, x + w / 2, y1, z + w / 2);
}

fn banks() void {
    const rims = [_]struct { r: Rect, face: u2 }{
        .{ .r = .{ .x0 = -52, .z0 = 2, .x1 = -4, .z1 = 4 }, .face = 0 },
        .{ .r = .{ .x0 = -6, .z0 = -16, .x1 = -4, .z1 = 2 }, .face = 1 },
        .{ .r = .{ .x0 = -4, .z0 = -16, .x1 = 52, .z1 = -14 }, .face = 0 },
        .{ .r = .{ .x0 = 6, .z0 = -4, .x1 = 52, .z1 = -2 }, .face = 2 },
        .{ .r = .{ .x0 = 6, .z0 = -2, .x1 = 8, .z1 = 16 }, .face = 3 },
        .{ .r = .{ .x0 = -52, .z0 = 14, .x1 = 6, .z1 = 16 }, .face = 2 },
    };

    for (rims) |r| facing(.quay, 0, r.face, r.r.x0, deep - 0.3, r.r.z0, r.r.x1, 0, r.r.z1);

    for (decks[0..6]) |f| solid(.quay, 1, f.x0, deep - 0.3, f.z0, f.x1, 0, f.z1);

    for (ramps, 0..) |f, i| slope(if (i == road_ramp or i == road_ramp + 1 or i == road_ramp + 2) .road else .stair, f);
}

fn ring() void {
    const Side = enum { n, s, w, e };
    const Row = struct { side: Side, a: f32, c: f32, front: f32, floors: f32, style: u8 };
    const rows = [_]Row{
        .{ .side = .n, .a = -60, .c = -48, .front = 48, .floors = 6, .style = 0 },
        .{ .side = .n, .a = -48, .c = -36, .front = 44, .floors = 4, .style = 17 },
        .{ .side = .n, .a = -36, .c = -28, .front = 50, .floors = 9, .style = 2 },
        .{ .side = .n, .a = -28, .c = -14, .front = 46, .floors = 5, .style = 16 },
        .{ .side = .n, .a = -14, .c = -4, .front = 50, .floors = 10, .style = 1 },
        .{ .side = .n, .a = -4, .c = 12, .front = 44, .floors = 4, .style = 18 },
        .{ .side = .n, .a = 12, .c = 20, .front = 50, .floors = 7, .style = 0 },
        .{ .side = .n, .a = 20, .c = 36, .front = 46, .floors = 9, .style = 1 },
        .{ .side = .n, .a = 36, .c = 44, .front = 50, .floors = 5, .style = 2 },
        .{ .side = .n, .a = 44, .c = 60, .front = 46, .floors = 8, .style = 0 },
        .{ .side = .s, .a = -60, .c = -46, .front = 50, .floors = 7, .style = 1 },
        .{ .side = .s, .a = -46, .c = -34, .front = 48, .floors = 4, .style = 16 },
        .{ .side = .s, .a = -34, .c = -24, .front = 52, .floors = 9, .style = 2 },
        .{ .side = .s, .a = -24, .c = -8, .front = 50, .floors = 5, .style = 17 },
        .{ .side = .s, .a = -8, .c = 2, .front = 52, .floors = 8, .style = 0 },
        .{ .side = .s, .a = 2, .c = 16, .front = 48, .floors = 6, .style = 18 },
        .{ .side = .s, .a = 16, .c = 24, .front = 52, .floors = 4, .style = 1 },
        .{ .side = .s, .a = 24, .c = 38, .front = 50, .floors = 9, .style = 0 },
        .{ .side = .s, .a = 38, .c = 46, .front = 52, .floors = 6, .style = 2 },
        .{ .side = .s, .a = 46, .c = 60, .front = 48, .floors = 8, .style = 1 },
        .{ .side = .w, .a = -44, .c = -30, .front = 50, .floors = 8, .style = 2 },
        .{ .side = .w, .a = -30, .c = -14, .front = 52, .floors = 5, .style = 16 },
        .{ .side = .w, .a = -14, .c = 2, .front = 50, .floors = 7, .style = 17 },
        .{ .side = .w, .a = 16, .c = 28, .front = 50, .floors = 6, .style = 18 },
        .{ .side = .w, .a = 28, .c = 40, .front = 52, .floors = 9, .style = 0 },
        .{ .side = .w, .a = 40, .c = 50, .front = 50, .floors = 4, .style = 1 },
        .{ .side = .e, .a = -46, .c = -30, .front = 50, .floors = 7, .style = 0 },
        .{ .side = .e, .a = -30, .c = -16, .front = 52, .floors = 10, .style = 1 },
        .{ .side = .e, .a = -2, .c = 10, .front = 50, .floors = 5, .style = 2 },
        .{ .side = .e, .a = 10, .c = 28, .front = 52, .floors = 7, .style = 0 },
        .{ .side = .e, .a = 28, .c = 40, .front = 50, .floors = 8, .style = 17 },
        .{ .side = .e, .a = 40, .c = 48, .front = 52, .floors = 5, .style = 1 },
    };

    for (rows) |r| {
        const top = r.floors * up;

        switch (r.side) {
            .n => solid(.block, r.style, r.a, 0, -half, r.c, top, -r.front),
            .s => solid(.block, r.style, r.a, 0, r.front, r.c, top, half),
            .w => solid(.block, r.style, -half, 0, r.a, -r.front, top, r.c),
            .e => solid(.block, r.style, r.front, 0, r.a, half, top, r.c),
        }
    }

    facing(.tunnel, 0, 1, -half, deep - 0.3, 2, -52, up, 16);
    solid(.block, 1, -half, up, 2, -51, 7 * up, 16);
    facing(.tunnel, 0, 3, 52, deep - 0.3, -16, half, up, -2);
    solid(.block, 2, 51, up, -16, half, 8 * up, -2);
}

fn tower() void {
    row(3, -20, -24, 0, 0, "sdnv");
    row(1, -20, -8, 0, 0, "vdpd");
    row(2, -24, -20, 0, 0, "wgpw");
    row(0, -24, -4, 0, 0, "sonw");
    corners(-24, -20, -8, -4, 0, 1);
    solid(.slab, 0, -24, up - 0.3, -17.4, -8, up, -4);
    solid(.slab, 0, -24, up - 0.3, -20, -20, up, -17.4);
    solid(.slab, 0, -13.2, up - 0.3, -20, -8, up, -17.4);
    slope(.stair, .{ .x0 = -19.6, .z0 = -19.6, .x1 = -13.2, .z1 = -17.4, .y0 = 0, .y1 = up, .rise = .pos_x });
    railX(-20, -13.2, -17.3, up);
    post(0, -16, -12, 0, up - 0.3, 0.6);
    facing(.kiosk, 0, 3, -13.4, 0, -12, -11, 2.8, -9);
    facing(.vending, 0, 2, -22.4, 0, -5.4, -21.4, 1.9, -4.6);
    facing(.vending, 1, 2, -21.3, 0, -5.4, -20.3, 1.9, -4.6);
    solid(.crate, 0, -9.8, 0, -14.4, -8.6, 1.2, -13.2);

    row(3, -20, -24, up, 0, "r2rb");
    row(1, -20, -8, up, 0, "d4rd");
    row(2, -24, -20, up, 0, "w1pt");
    row(0, -24, -4, up, 0, "r3rb");
    corners(-24, -20, -8, -4, up, 1);
    post(0, -16, -12, up, roof - 0.3, 0.6);
    solid(.crate, 0, -21.6, up, -13.4, -20.4, up + 1.2, -12.2);
    solid(.crate, 1, -12.4, up, -10, -10.9, up + 1, -9);
    solid(.slab, 1, -24, roof - 0.3, -20, -8, roof, -4);

    note(.{ .min = vec(-23.6, roof, -17.2), .max = vec(-11, roof + 28, -6), .skin = .head });
    body(.head, -23.2, roof, -16.8, -15.2, roof + 5.2, -8.8);
    body(.head, -23.1, roof + 5.2, -16, -12.3, roof + 10.4, -6.6);
    body(.head, -23, roof + 10.4, -16.4, -15.6, roof + 17.6, -9);
    body(.head, -23.1, roof + 17.6, -15.5, -13.7, roof + 21.6, -8.7);
    edgeX(2, -24, -18, -19.85, roof);
    edgeX(2, -14.4, -8, -19.85, roof);
    edgeZ(3, -20, -4, -23.85, roof);
    edgeZ(1, -20, -9.6, -8.15, roof);
    edgeZ(1, -7, -4, -8.15, roof);
    edgeX(0, -24, -8, -4.15, roof);
    solid(.vent, 0, -12.4, roof, -14.6, -11, roof + 1.1, -13.2);

    solid(.block, 5, -18, 0, -24, -8, up - 0.3, -20);
    solid(.slab, 0, -14.4, up - 0.3, -24, -8, up, -20);
    solid(.slab, 0, -18, up - 0.3, -24, -14.4, up, -20);
    solid(.slab, 0, -18, roof - 0.3, -24, -14.4, roof, -20);
    post(0, -17.7, -23.7, up, roof - 0.3, 0.5);
    post(0, -14.7, -23.7, up, roof - 0.3, 0.5);
    railX(-18, -14.4, -23.9, roof);
    railZ(-24, -20, -17.9, roof);

    solid(.slab, 2, -8, up - 0.35, -24, -4, up, 0);
    railX(-8, -4, -23.9, up);
    railZ(-20.4, -4.2, -4.1, up);
    railX(-8, -4, -0.1, up);

    for ([_]f32{ -23.6, -17, -9, -0.4 }) |z| post(0, -4.5, z, 0, up - 0.35, 0.5);

    planters(-7.2, -13.4, 1, 1, true, up);

    solid(.bridge, 1, -4, up - 0.4, -4, 6, up, 0);
    note(.{ .min = vec(-4, up, -4), .max = vec(6, up + 3.1, 0), .skin = .cover });
    body(.cover, -4, up, -4, 6, up + 1, -3.8);
    body(.cover, -4, up, -0.2, 6, up + 1, 0);
    body(.cover, -4, up + 3, -4, 6, up + 3.15, 0);
}

fn planters(x: f32, z: f32, nx: usize, nz: usize, turned: bool, y: f32) void {
    const w: f32 = if (turned) 0.8 else 2;
    const d: f32 = if (turned) 2 else 0.8;

    for (0..nx) |i| {
        for (0..nz) |j| {
            const px = x + w * @as(f32, @floatFromInt(i));
            const pz = z + d * @as(f32, @floatFromInt(j));

            facing(.planter, @intCast((i + j) % 2), if (turned) 1 else 0, px, y, pz, px + w, y + 0.7, pz + d);
        }
    }
}

fn bench(x: f32, z: f32, turned: bool) void {
    const w: f32 = if (turned) 0.6 else 1.8;
    const d: f32 = if (turned) 1.8 else 0.6;

    facing(.bench, 0, if (turned) 1 else 0, x, 0, z, x + w, 0.45, z + d);
}

fn north() void {
    solid(.block, 16, -44, 0, -34, -30, 4 * up, -24);
    solid(.block, 18, -18, 0, -36, -6, 2 * up, -28);
    solid(.block, 17, 36, 0, -32, 48, 5 * up, -20);

    row(2, 6, -32, 0, 2, "dv1");
    row(0, 6, -20, 0, 2, "vds");
    row(3, -32, 6, 0, 2, "1gd");
    row(1, -32, 18, 0, 2, "wdp");
    corners(6, -32, 18, -20, 0, 0);
    solid(.block, 2, 6, up, -32, 18, 4 * up, -20);
    post(0, 10, -26, 0, up, 0.6);
    post(0, 14, -26, 0, up, 0.6);
    solid(.crate, 0, 14.6, 0, -30.8, 15.9, 1.3, -29.5);
    solid(.crate, 1, 14.6, 1.3, -30.6, 16, 2.2, -29.7);
    solid(.crate, 1, 15.6, 0, -22.6, 17.2, 1, -21.6);
    solid(.pipe, 0, 10.6, 0, -29.4, 13.6, 0.9, -28.6);

    facing(.kiosk, 0, 0, -39.5, 0, -11.2, -36.5, 2.8, -8.8);
    planters(-46.4, -15.2, 2, 2, false, 0);
    planters(-34.4, -18.6, 4, 1, true, 0);
    planters(-33.6, -6.6, 2, 2, false, 0);
    bench(-45.4, -7.4, false);
    bench(-43.4, -7.4, false);
    bench(-38.8, -18.6, false);
    bench(-28.4, -12.6, true);
    facing(.vending, 0, 1, -29.9, 0, -32.4, -29.1, 1.9, -31.4);
    facing(.vending, 1, 1, -29.9, 0, -31.3, -29.1, 1.9, -30.3);

    solid(.container, 0, -26, 0, -42.2, -20, 2.6, -39.7);
    solid(.crate, 0, -38.6, 0, -39.4, -37.4, 1.2, -38.2);
    solid(.crate, 1, -37, 0, -39.2, -35.4, 1, -38.2);
    solid(.barrier, 0, -9, 0, -41, -6.6, 1, -40.5);
    solid(.container, 1, 1.5, 0, -37.8, 4, 2.6, -31.8);
    solid(.crate, 0, 14, 0, -40.4, 15.3, 1.3, -39.1);
    solid(.crate, 1, 15.6, 0, -40.2, 17.2, 1, -39.2);
    solid(.vent, 0, 33, 0, -41.6, 34.7, 1.4, -39.9);
    solid(.barrier, 0, 40, 0, -39.3, 42.4, 1, -38.8);
    solid(.crate, 0, 32.4, 0, -27.4, 33.7, 1.3, -26.1);
    facing(.vending, 2, 2, 19.2, 0, -32.8, 20.2, 1.9, -32);
    facing(.vending, 0, 2, 20.3, 0, -32.8, 21.3, 1.9, -32);
    solid(.crate, 0, 20.4, 0, -23.4, 21.7, 1.3, -22.1);
    bench(34, -18.7, false);
    planters(48.4, -18.6, 1, 2, false, 0);
    solid(.vent, 0, 1.4, 0, -19, 3, 1.3, -17.4);
}

fn road() void {
    solid(.road, 0, 24, up - 0.5, -24, 31, up, 34);

    for ([_][2]f32{ .{ -24, -2 }, .{ 2, 14 }, .{ 18, 34 } }) |r| railZ(r[0], r[1], 24.15, up);
    for ([_][2]f32{ .{ -24, -12 }, .{ -8, 26 }, .{ 32, 34 } }) |r| railZ(r[0], r[1], 30.85, up);

    solid(.block, 5, 24.4, 0, -24, 30.6, up - 0.5, -19);
    solid(.block, 22, 24.4, 0, 3, 30.6, up - 0.5, 12);
    solid(.block, 21, 24.4, 0, 22, 30.6, up - 0.5, 34);
    post(2, 27.5, -9, deep - 0.2, up - 0.5, 1.2);
    post(2, 27.5, 17, 0, up - 0.5, 1.2);

    solid(.crate, 0, 28.6, up, -19, 29.9, up + 1.3, -17.7);
    solid(.barrier, 0, 24.8, up, -12.6, 27.2, up + 1, -12.1);
    solid(.crate, 0, 25, up, 7, 26.2, up + 1.2, 8.2);
    solid(.vent, 0, 28.6, up, 14.6, 30.2, up + 1.3, 16.2);
    solid(.crate, 1, 24.8, up, 28, 26.4, up + 1, 29);
    solid(.barrier, 0, 27.6, up, -1, 30, up + 1, -0.5);

    solid(.bridge, 0, -36, -0.4, 4, -30, 0, 14);
    railZ(5.6, 12.4, -35.9, 0);
    railZ(5.6, 12.4, -30.1, 0);
    solid(.bridge, 0, 40, -0.4, -14, 46, 0, -4);
    railZ(-11, -7, 40.1, 0);
    railZ(-11, -5.6, 45.9, 0);
}

fn terraces() void {
    solid(.slab, 2, 6, up - 0.4, -4, 14, up, 8);
    solid(.block, 22, 10, 0, 0, 14, up - 0.4, 8);

    for ([_]f32{ -3.5, 2, 7.5 }) |z| post(1, 6.5, z, 0, up - 0.4, 0.5);

    post(0, 13.5, -3.5, 0, up - 0.4, 0.5);
    railZ(0, 8, 6.1, up);
    railX(6, 14, -3.9, up);
    railX(11, 14, 7.9, up);
    planters(9, 2.2, 1, 2, false, up);
    solid(.slab, 3, 14, 0, 2, 20, 1.6, 12);
    planters(17.8, 9.4, 1, 2, false, 1.6);
    solid(.bridge, 1, 14, up - 0.35, -2, 24, up, 2);
    railX(14, 24, -1.9, up);
    railX(17.6, 24, 1.9, up);
}

fn south() void {
    solid(.slab, 2, -26, up - 0.35, 26, 4, up, 32);

    for ([_]f32{ -25.6, -19.6, -13.6, -7.6, -1.6, 3.6 }) |x| post(1, x, 26.4, 0, up - 0.35, 0.5);

    railX(-26, -16, 26.1, up);
    railX(-13, -2, 26.1, up);
    railX(1, 4, 26.1, up);
    solid(.vent, 0, -21, up, 27.4, -19.4, up + 1.2, 29);
    planters(-8, 27.4, 2, 1, false, up);
    solid(.block, 17, -26, 0, 32, -14, 5 * up, 42);
    solid(.block, 18, -10, 0, 32, 4, 4 * up, 42);
    solid(.block, 18, -14, up, 32.6, -10, 4 * up, 41.4);
    facing(.stall, 0, 2, -21.8, 0, 29.9, -19, 0.95, 31.05);
    facing(.vending, 0, 2, -9.8, 0, 31.1, -8.8, 1.9, 31.9);
    facing(.vending, 1, 2, -8.7, 0, 31.1, -7.7, 1.9, 31.9);

    for ([_][3]f32{ .{ -24, 19.4, 0 }, .{ -14.6, 20.6, 2 }, .{ -5.4, 19, 0 }, .{ 16, 20.4, 0 }, .{ 12.2, 24.6, 2 } }) |p| stall(p[0], p[1], @intFromFloat(p[2]));

    solid(.crate, 0, -9.6, 0, 22.6, -8.3, 1.3, 23.9);
    solid(.crate, 1, 8.6, 0, 20.8, 10.2, 1, 21.8);
    solid(.crate, 0, 20.4, 0, 21.4, 21.7, 1.3, 22.7);
    bench(-29.6, 17.4, false);
    planters(0, 17.2, 2, 1, false, 0);
    planters(-40, 18, 2, 1, false, 0);
    facing(.vending, 1, 1, -49.9, 0, 19, -49.1, 1.9, 20);
    solid(.crate, 0, -45.4, 0, 20, -44.1, 1.3, 21.3);

    row(2, -46, 24, 0, 1, "dvs");
    row(0, -46, 40, 0, 1, "wdv");
    row(3, 24, -46, 0, 1, "v1dw");
    row(1, 24, -34, 0, 1, "sgdp");
    corners(-46, 24, -34, 40, 0, 0);
    solid(.block, 1, -46, up, 24, -34, 4 * up, 40);
    post(0, -40, 32, 0, up, 0.6);
    solid(.vent, 0, -44.6, 0, 27, -43, 1.3, 28.6);
    solid(.crate, 0, -37.4, 0, 31, -36.1, 1.3, 32.3);
    solid(.pipe, 0, -44.6, 0, 37.8, -41.6, 0.9, 38.6);

    solid(.block, 16, 12, 0, 30, 20, 6 * up, 42);

    solid(.container, 1, -42, 0, 43, -36, 2.6, 45.5);
    solid(.crate, 0, -30.6, 0, 46.6, -29.3, 1.3, 47.9);
    solid(.crate, 0, -30.4, 0, 39, -29.1, 1.3, 40.3);
    solid(.vent, 0, -20, 0, 42.1, -18.4, 1.3, 43.7);
    solid(.crate, 0, -5, 0, 46.8, -3.7, 1.3, 48.1);
    solid(.container, 0, 5, 0, 42, 7.5, 2.6, 48);
    solid(.crate, 0, 18, 0, 46, 19.3, 1.3, 47.3);
    facing(.vending, 2, 1, 4.1, 0, 36.6, 4.9, 1.9, 37.6);
    facing(.vending, 0, 1, 4.1, 0, 37.7, 4.9, 1.9, 38.7);
}

fn stall(x: f32, z: f32, face: u2) void {
    if (face == 0) facing(.stall, 0, 0, x - 1.4, 0, z - 0.35, x + 1.4, 0.95, z + 0.8) else facing(.stall, 0, 2, x - 1.4, 0, z - 0.8, x + 1.4, 0.95, z + 0.35);
}

fn yard() void {
    solid(.container, 0, 35, 0, 2, 41, 2.6, 4.5);
    solid(.container, 1, 41.6, 0, 1.6, 47.6, 2.6, 4.1);
    solid(.container, 1, 38, 2.6, 1.8, 44, 5.2, 4.3);
    solid(.crate, 0, 35.4, 0, 4.7, 36.7, 1.3, 6);
    solid(.crate, 1, 37.4, 0, 4.7, 39, 1, 5.7);
    solid(.container, 0, 33, 0, 9, 35.5, 2.6, 15);
    solid(.crate, 0, 39.4, 0, 10.4, 40.8, 1.4, 11.8);
    solid(.crate, 0, 41.2, 0, 10.6, 42.4, 1.2, 11.8);
    solid(.crate, 1, 39.4, 1.4, 10.6, 40.8, 2.3, 11.5);
    solid(.block, 6, 44, 0, 10, 52, up, 18);
    solid(.slab, 2, 44, up - 0.35, 18, 52, up, 20.4);
    post(0, 51.6, 20, 0, up - 0.35, 0.5);
    post(0, 47.6, 20, 0, up - 0.35, 0.5);
    railX(44, 52, 20.3, up);
    railZ(10, 13, 44.1, up);
    railX(44, 52, 10.1, up);
    solid(.vent, 0, 48.6, up, 13, 50.2, up + 1.3, 14.6);
    solid(.pipe, 1, 39.4, 0, 22.8, 45.4, 1.2, 24);
    solid(.container, 1, 42, 0, 33.4, 48, 2.6, 35.9);
    solid(.crate, 0, 34, 0, 33.4, 35.4, 1.4, 34.8);
    solid(.crate, 1, 35.6, 0, 33.6, 37.2, 1, 34.6);
    solid(.pipe, 0, 34, 0, 21, 36.6, 0.9, 21.8);
    solid(.container, 0, 38, 0, 43, 44, 2.6, 45.5);
    solid(.crate, 0, 33, 0, 41.6, 34.3, 1.3, 42.9);
    solid(.barrier, 0, 21, 0, 43.6, 21.5, 1, 46);
}

const Sign = struct { x: f32, y: f32, z: f32, face: u2, style: u8 };

const tall = [_]f32{ 10, 12, 8, 14 };
const wide = [_]f32{ 12, 10, 8 };
const high = [_]f32{ 6.4, 5.6, 5 };

const blades = [_]Sign{
    .{ .x = -42.4, .y = 4.2, .z = -24, .face = 0, .style = 0 },
    .{ .x = 7.6, .y = 4.2, .z = -20, .face = 0, .style = 2 },
    .{ .x = 38, .y = 4.6, .z = -20, .face = 0, .style = 1 },
    .{ .x = -8.6, .y = 6.6, .z = 32, .face = 2, .style = 2 },
    .{ .x = -35.6, .y = 4.2, .z = 24, .face = 2, .style = 2 },
    .{ .x = 15.85, .y = 4.2, .z = 30, .face = 2, .style = 1 },
    .{ .x = -50, .y = 4.4, .z = -11, .face = 1, .style = 3 },
    .{ .x = 52, .y = 4.6, .z = -18.4, .face = 3, .style = 0 },
    .{ .x = -15.4, .y = 4.4, .z = -46, .face = 0, .style = 3 },
    .{ .x = 10.4, .y = 4.4, .z = -44, .face = 0, .style = 0 },
    .{ .x = 21.6, .y = 4.6, .z = -46, .face = 0, .style = 1 },
    .{ .x = 25.6, .y = 4.6, .z = 50, .face = 2, .style = 1 },
    .{ .x = -45, .y = 4.4, .z = 48, .face = 2, .style = 2 },
    .{ .x = 3.4, .y = 4.6, .z = 48, .face = 2, .style = 0 },
    .{ .x = 50, .y = 4.6, .z = 29.6, .face = 3, .style = 3 },
    .{ .x = -50, .y = 4.6, .z = 26.6, .face = 1, .style = 1 },
};

const boards = [_]Sign{
    .{ .x = 12, .y = 4 * up, .z = -20.7, .face = 0, .style = 1 },
    .{ .x = -37, .y = 4 * up, .z = -24.7, .face = 0, .style = 2 },
    .{ .x = -3, .y = 4 * up, .z = 32.7, .face = 2, .style = 0 },
    .{ .x = 42, .y = 5 * up, .z = -20.7, .face = 0, .style = 0 },
    .{ .x = -52.7, .y = 5 * up, .z = -22, .face = 1, .style = 0 },
    .{ .x = -20, .y = 5 * up, .z = 32.7, .face = 2, .style = 2 },
    .{ .x = -40, .y = 4 * up, .z = 48.7, .face = 2, .style = 2 },
    .{ .x = -42, .y = 4 * up, .z = -44.7, .face = 0, .style = 1 },
    .{ .x = 4, .y = 4 * up, .z = -44.7, .face = 0, .style = 0 },
    .{ .x = 50.7, .y = 5 * up, .z = 4, .face = 3, .style = 1 },
    .{ .x = -16, .y = 5 * up, .z = 50.7, .face = 2, .style = 0 },
};

fn neonSigns() void {
    for (blades) |s| {
        const top = s.y + tall[s.style];

        switch (s.face) {
            0 => facing(.blade, s.style, 0, s.x - 0.4, s.y, s.z, s.x + 0.4, top, s.z + 3),
            1 => facing(.blade, s.style, 1, s.x, s.y, s.z - 0.4, s.x + 3, top, s.z + 0.4),
            2 => facing(.blade, s.style, 2, s.x - 0.4, s.y, s.z - 3, s.x + 0.4, top, s.z),
            3 => facing(.blade, s.style, 3, s.x - 3, s.y, s.z - 0.4, s.x, top, s.z + 0.4),
        }
    }

    for (boards) |s| {
        const w = wide[s.style] / 2;
        const top = s.y + high[s.style];

        if (s.face == 0 or s.face == 2) facing(.board, s.style, s.face, s.x - w, s.y, s.z - 0.3, s.x + w, top, s.z + 0.3) else facing(.board, s.style, s.face, s.x - 0.3, s.y, s.z - w, s.x + 0.3, top, s.z + w);
    }
}

fn furniture() void {
    const Long = struct { skin: Skin, x: f32, z: f32, face: u2 };
    const goods = [_]Long{
        .{ .skin = .shelf, .x = -23.1, .z = -9.8, .face = 1 },
        .{ .skin = .counter, .x = -20.9, .z = -9.8, .face = 1 },
        .{ .skin = .shelf, .x = 6.85, .z = -26.6, .face = 1 },
        .{ .skin = .counter, .x = 9.1, .z = -26.6, .face = 1 },
        .{ .skin = .shelf, .x = -34.95, .z = 29.6, .face = 3 },
        .{ .skin = .counter, .x = -37.1, .z = 28.8, .face = 3 },
        .{ .skin = .shelf, .x = -43.2, .z = 34.6, .face = 0 },
    };

    for (goods) |g| {
        const d: f32 = if (g.skin == .shelf) 0.35 else 0.42;
        const h: f32 = if (g.skin == .shelf) 2.1 else 1.06;

        if (g.face == 0 or g.face == 2) facing(g.skin, 0, g.face, g.x - 1.5, 0, g.z - d, g.x + 1.5, h, g.z + d) else facing(g.skin, 0, g.face, g.x - d, 0, g.z - 1.5, g.x + d, h, g.z + 1.5);
    }

    for ([_][2]f32{ .{ -13.6, -6.3 }, .{ 12, -26 }, .{ 16.2, -25.2 }, .{ -42.4, 30.8 }, .{ -36.8, 37.6 } }) |p| solid(.table, 0, p[0] - 0.58, 0, p[1] - 0.58, p[0] + 0.58, 0.8, p[1] + 0.58);

    for ([_][3]f32{ .{ -20.4, up - 0.3, -10 }, .{ -12.4, up - 0.3, -15.4 }, .{ -13.4, up - 0.3, -6.8 }, .{ -12.4, roof - 0.3, -11.6 }, .{ -20.4, roof - 0.3, -10 }, .{ 9, up, -29 }, .{ 9.4, up, -23.4 }, .{ 15, up, -26.4 }, .{ -37, up, 28.8 }, .{ -42.4, up, 31 }, .{ -38, up, 36.6 } }) |p| {
        note(.{ .min = vec(p[0] - 1.2, p[1] - 0.35, p[2] - 0.13), .max = vec(p[0] + 1.2, p[1], p[2] + 0.13), .skin = .tube });
    }
}

const Stand = struct { x: f32, z: f32, face: u2 };
const stands = [_]Stand{
    .{ .x = -48.6, .z = 0.8, .face = 0 },
    .{ .x = -37.4, .z = 1.2, .face = 2 },
    .{ .x = -26.4, .z = 1, .face = 2 },
    .{ .x = -12, .z = 1.2, .face = 0 },
    .{ .x = 1, .z = -17, .face = 2 },
    .{ .x = 12, .z = -17, .face = 2 },
    .{ .x = 21, .z = -17, .face = 0 },
    .{ .x = 36, .z = -16.6, .face = 0 },
    .{ .x = 47.4, .z = -16.6, .face = 0 },
    .{ .x = 21.8, .z = -1.4, .face = 0 },
    .{ .x = 34.6, .z = -1.2, .face = 0 },
    .{ .x = 47.6, .z = -1.2, .face = 0 },
    .{ .x = -46, .z = 16.8, .face = 0 },
    .{ .x = -28.8, .z = 16.8, .face = 0 },
    .{ .x = -10, .z = 16.8, .face = 0 },
    .{ .x = 6, .z = 17.4, .face = 0 },
    .{ .x = 21.6, .z = 19, .face = 3 },
    .{ .x = 21.4, .z = 34, .face = 3 },
    .{ .x = 32.6, .z = 23.6, .face = 1 },
    .{ .x = 40, .z = 41.4, .face = 2 },
    .{ .x = 49, .z = 30.5, .face = 3 },
    .{ .x = 37, .z = 8, .face = 1 },
    .{ .x = -46.6, .z = 42.4, .face = 0 },
    .{ .x = -28, .z = 43, .face = 0 },
    .{ .x = -12, .z = 43, .face = 0 },
    .{ .x = 9.6, .z = 44.6, .face = 0 },
    .{ .x = 28, .z = 44.4, .face = 0 },
    .{ .x = -46.4, .z = -35, .face = 2 },
    .{ .x = -31, .z = -43, .face = 0 },
    .{ .x = -12, .z = -43.4, .face = 0 },
    .{ .x = 9, .z = -35, .face = 2 },
    .{ .x = 22, .z = -43.4, .face = 0 },
    .{ .x = 37, .z = -34.6, .face = 2 },
    .{ .x = 47, .z = -43, .face = 0 },
    .{ .x = -48, .z = -26, .face = 1 },
    .{ .x = -27, .z = -25, .face = 3 },
    .{ .x = -42, .z = -9.6, .face = 0 },
};

fn street() void {
    for (stands) |s| facing(.lamp, 0, s.face, s.x - 0.13, 0, s.z - 0.13, s.x + 0.13, 4.4, s.z + 0.13);
    for ([_]f32{ -47, -23, 1, 21.6, 43 }) |x| solid(.mast, 0, x - 0.3, 0, 14.1, x + 0.3, 10.2, 14.7);

    for ([_][2]f32{ .{ -46, 3.5 }, .{ -38, 3.5 }, .{ -28, 3.5 }, .{ -18, 3.5 }, .{ -8, 3.5 }, .{ -40, 14.5 }, .{ -28, 14.5 }, .{ -12, 14.5 }, .{ -4, 14.5 }, .{ 2, -14.5 }, .{ 10, -14.5 }, .{ 20, -14.5 }, .{ 34, -14.5 }, .{ 48, -14.5 }, .{ 20, -3.5 }, .{ 36, -3.5 }, .{ 50, -3.5 } }) |p| solid(.bollard, 0, p[0] - 0.14, 0, p[1] - 0.14, p[0] + 0.14, 0.95, p[1] + 0.14);

    for ([_][3]f32{ .{ -47.4, -43.5, 0 }, .{ -3.4, -43.5, 0 }, .{ 13, -43.5, 0 }, .{ 48.6, -45.5, 0 }, .{ -26.6, 51.5, 2 }, .{ 11, 47.5, 2 }, .{ 11.5, 38, 3 }, .{ -30.4, -29.5, 1 }, .{ 18.5, -29, 1 }, .{ 51.4, 26.9, 3 } }) |p| facing(.bin, 0, @intFromFloat(p[2]), p[0] - 0.4, 0, p[1] - 0.35, p[0] + 0.4, 1.1, p[1] + 0.35);
}

fn build(out: *Builder) void {
    b = out;
    count = 0;
    banks();
    ring();
    tower();
    north();
    road();
    terraces();
    south();
    yard();
    street();
    neonSigns();
    furniture();
}

const spawn_at = [_][4]f32{
    .{ -47, 0, -19, 1.571 },
    .{ -22, 0, -37.5, 1.571 },
    .{ 21, 0, -36, 3.142 },
    .{ 48.5, 0, -35.5, 4.712 },
    .{ 33.5, 0, -16.6, 1.571 },
    .{ 48, 0, 7, 4.712 },
    .{ 41, 0, 39, 4.712 },
    .{ 8, 0, 34.5, 0 },
    .{ -26, 0, 46, 1.571 },
    .{ -48.5, 0, 42, 0 },
    .{ -47, 0, 17.6, 1.571 },
    .{ 22, 0, 9, 3.142 },
};

const parked_at = [_][4]f32{
    .{ -44, 0, -40, 1.571 },
    .{ 18, 0, -37, 4.712 },
    .{ 36.5, 0, 38.5, 4.712 },
    .{ -23, 0, 45.6, 1.571 },
    .{ -49, 0, 31, 0 },
    .{ 45.5, 0, 28.5, 3.142 },
};

const loot_at = [_][3]f32{
    .{ -42, 0, -20 },      .{ -34.5, 0, -12 }, .{ -48, 0, -4 },    .{ -25, 0, 0 },     .{ -46, 0, -28 },
    .{ -33, 0, -38 },      .{ -16, 0, -41 },   .{ -1, 0, -39 },    .{ -11, 0, -26.4 }, .{ -12, 0, -14.8 },
    .{ -18.6, 0, -5.6 },   .{ -18, up, -9 },   .{ -11, up, -13 },  .{ -6, up, -10 },   .{ -12.6, roof, -18.4 },
    .{ -10, roof, -15.6 }, .{ 1, up, -2 },     .{ 11, 0, -18 },    .{ 12, 0, -24 },    .{ 20, 0, -29 },
    .{ 33.5, 0, -34 },     .{ 46, 0, -42 },    .{ 50, 0, -26 },    .{ 38, 0, -17 },    .{ 27.5, up, -16 },
    .{ 27.5, up, 4 },      .{ 27.5, up, 28 },  .{ 12.6, up, 5.6 }, .{ 18.6, 1.6, 8 },  .{ 21.6, 0, 5 },
    .{ 34, 0, -1 },        .{ 48.6, 0, 0 },    .{ 38.4, 0, 8 },    .{ 47, up, 16.4 },  .{ 46.4, 0, 27.4 },
    .{ 40.4, 0, 27 },      .{ 48, 0, 42 },     .{ 34.6, 0, 47 },   .{ 14, 0, 45 },     .{ 7, 0, 26 },
    .{ 22, 0, 32 },        .{ 13, 0, 18 },     .{ -1, 0, 23.5 },   .{ -18.4, 0, 23 },  .{ -16, 0, 29 },
    .{ -4, up, 30 },       .{ -22, up, 30.4 }, .{ -12, 0, 37 },    .{ -10, 0, 45 },    .{ -33, 0, 44 },
    .{ -38.6, 0, 36 },     .{ -38, 0, 27 },    .{ -30, 0, 34 },    .{ -49, 0, 25 },    .{ -33, 0, 18 },
    .{ -28, deep, 9 },     .{ 1, deep, 6 },    .{ 20, deep, -9 },  .{ 48.6, 0, -3 },   .{ -34, 0, -21 },
};

fn spots(gpa: std.mem.Allocator) void {
    var at: [spawn_at.len]Vec3 = undefined;
    var yaws: [spawn_at.len]f32 = undefined;
    var parked: [parked_at.len]wd.Spot = undefined;
    var loot: [loot_at.len]Vec3 = undefined;
    var anchors: [24]Vec3 = undefined;
    var r: api.Rng = .{ .state = 991 };

    for (spawn_at, 0..) |p, i| {
        at[i] = vec(p[0], p[1], p[2]);
        yaws[i] = p[3];
    }

    for (parked_at, 0..) |p, i| parked[i] = .{ .pos = vec(p[0], p[1], p[2]), .yaw = p[3] };

    for (loot_at, 0..) |p, i| loot[i] = vec(p[0], p[1], p[2]);

    for (&anchors, 0..) |*a, i| {
        const k = @as(f32, @floatFromInt(i % 6)) - 2.5;
        const j = @as(f32, @floatFromInt(i / 6)) - 1.5;

        a.* = vec(k * 15 + r.range(-3, 3), r.range(17, 22), j * 22 + r.range(-4, 4));
    }

    wd.spawns = gpa.dupe(Vec3, &at) catch &.{};
    wd.spawn_yaws = gpa.dupe(f32, &yaws) catch &.{};
    wd.vehicle_spots = gpa.dupe(wd.Spot, &parked) catch &.{};
    wd.weapon_spots = gpa.dupe(Vec3, &loot) catch &.{};
    wd.drone_anchors = gpa.dupe(Vec3, &anchors) catch &.{};
}
