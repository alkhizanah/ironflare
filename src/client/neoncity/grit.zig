const std = @import("std");
const shared = @import("shared");
const kit = @import("kit.zig");
const dress = @import("dress.zig");

const neon = shared.maps.neon;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const hp = std.math.pi / 2.0;

pub const Bay = struct { foot: Vec3, out: Vec3, yaw: f32, w: f32, step: f32, floor: usize, top: bool, kind: []const u8, hidden: bool, airy: bool };

fn one(name: []const u8, at: Vec3, yaw: f32, scale: [3]f32) void {
    dress.add(name, at, yaw, scale, .{ .fine = true });
}

fn lit(name: []const u8, at: Vec3, yaw: f32, tone: ?kit.Tone, power: f32) void {
    dress.add(name, at, yaw, .{ 1, 1, 1 }, .{ .tone = tone, .power = power });
}

fn has(kind: []const u8, comptime names: []const []const u8) bool {
    inline for (names) |n| {
        if (std.mem.eql(u8, kind, n)) return true;
    }

    return false;
}

pub fn bay(b: Bay) void {
    if (kit.phone) return;

    const x = b.foot.x;
    const y = b.foot.y;
    const z = b.foot.z;
    const right = dress.turned(vec(1, 0, 0), b.yaw);
    const wall = b.foot.add(b.out.scale(0.2));
    const column = dress.hash(x, 0, z, 201);
    const r = dress.hash(x, y, z, 203);
    const q = dress.hash(x, y, z, 207);
    const low = b.floor == 0;
    const tall = b.step / 3.2;
    const seam = wall.add(right.scale(b.w / 2 - 0.42));
    const glazed = has(b.kind, &.{ "shop", "diner" });
    const blank = has(b.kind, &.{ "plain", "vent", "shutter", "wall" });

    if (column < 0.24) {
        one("drain", wall.add(right.scale(b.w / 2 - 0.12)), b.yaw, .{ 1, tall, 1 });
    } else if (column < 0.40 and !low) {
        one("drain_set", seam, b.yaw, .{ 1, tall, 1 });
    } else if (column < 0.50 and !low and b.airy) {
        one("duct_v", seam, b.yaw, .{ 1, tall, 1 });
        if (b.top) one("duct_top", seam.add(vec(0, b.step, 0)), b.yaw, .{ 1, 1, 1 });
    }

    if (q < 0.55) one("wires_4", wall.add(vec(0, b.step - (if (low) @as(f32, 0.78) else 0.62), 0)).add(b.out.scale(0.02)), b.yaw, .{ b.w / 4, 1, 1 });

    if (!low and q > 0.80 and b.airy and !has(b.kind, &.{"balcony"})) one("duct_h", wall.add(vec(0, b.step - 0.58, 0)), b.yaw, .{ b.w / 4, 1, 1 });

    const spark = dress.hash(x, y, z, 211);

    if (spark < 0.34 and !b.hidden and !(low and glazed)) lit(if (spark < 0.12) "beacon_red" else if (spark < 0.24) "beacon_mix" else "beacon_warm", wall.add(vec(0, if (low) 2.05 else 1.2 + 1.2 * r, 0)).add(right.scale((q - 0.5) * (b.w - 1.4))), b.yaw, null, 1);
    if (!low and blank and b.airy and spark > 0.42 and spark < 0.80) lit(if (spark < 0.62) "slot_4" else "slot_2", wall.add(vec(0, 1.55, 0)).add(right.scale((q - 0.5) * 0.8)), b.yaw, null, 1);

    if (!low) {
        if (blank and b.airy and r < 0.62) one("ac_rack", wall.add(vec(0, 0.62, 0)).add(right.scale(-0.55)), b.yaw, .{ 1, 1, 1 });
        if (blank and r > 0.72) one("junction", wall.add(vec(0, 1.0, 0)).add(right.scale(0.7)), b.yaw, .{ 1, 1, 1 });

        return;
    }

    if (blank and r < 0.5) one("bill", wall.add(vec(0, 1.0, 0)).add(b.out.scale(if (has(b.kind, &.{"shutter"})) -0.12 else 0.07)).add(right.scale(0.9 - 1.8 * q)), b.yaw, .{ 1, 1, 1 });
    if (blank and r > 0.62) one("junction", wall.add(vec(0, 1.0, 0)).add(right.scale(-0.9)).add(b.out.scale(0.05)), b.yaw, .{ 1, 1, 1 });
    if (!glazed and r > 0.40 and r < 0.72) lit("tube_h", wall.add(vec(0, 2.62, 0)).add(b.out.scale(0.09)), b.yaw, if (q < 0.45) .white else if (q < 0.75) .teal else .red, 0.9);
    if (!glazed and q > 0.42 and q < 0.62) one("trash", wall.add(right.scale(if (r < 0.5) @as(f32, -0.8) else 0.8)).add(b.out.scale(0.46)), b.yaw, .{ 1, 1, 1 });
}

const Item = struct { name: []const u8, x: f32, y: f32, z: f32, yaw: f32 = 0, s: f32 = 1, tone: ?kit.Tone = null, power: f32 = 1 };

const south: f32 = std.math.pi;

const items = [_]Item{
    .{ .name = "span_12", .x = -23.5, .y = 7.4, .z = 45.6, .yaw = hp, .s = 0.72 },
    .{ .name = "span_12", .x = -17, .y = 9.2, .z = 45.6, .yaw = hp + 0.25, .s = 0.8 },
    .{ .name = "span_lamp_12", .x = -13, .y = 6.6, .z = 45.8, .yaw = hp, .s = 0.72 },
    .{ .name = "span_12", .x = -4, .y = 8.2, .z = 46, .yaw = hp - 0.2, .s = 0.8 },
    .{ .name = "span_12", .x = 9, .y = 7.6, .z = 45, .yaw = hp, .s = 0.75 },
    .{ .name = "span_lamp_12", .x = 13.5, .y = 6.8, .z = 45.6, .yaw = hp, .s = 0.72 },
    .{ .name = "gantry", .x = -7.4, .y = 9.6, .z = 46, .yaw = hp, .s = 0.92 },
    .{ .name = "flag_b", .x = -19.3, .y = 4.0, .z = 47.86, .yaw = south, .s = 1.35 },
    .{ .name = "flag_c", .x = -9.4, .y = 3.9, .z = 50, .yaw = south },
    .{ .name = "flag_d", .x = 13, .y = 4.0, .z = 48, .yaw = south },
    .{ .name = "flag_c", .x = -11.7, .y = 6.9, .z = 42.9, .yaw = 0 },
    .{ .name = "neon_wave", .x = -8.4, .y = 5.4, .z = 49.76, .yaw = south, .s = 1 },
    .{ .name = "neon_bars", .x = -13.2, .y = 5.6, .z = 47.86, .yaw = south },
    .{ .name = "screen", .x = 9, .y = 7.2, .z = 47.7, .yaw = south, .s = 1.3 },
    .{ .name = "slot_4", .x = -20.02, .y = 5.0, .z = 48.85, .yaw = -hp, .s = 0.8 },
    .{ .name = "beacon_red", .x = -20.02, .y = 3.75, .z = 49.45, .yaw = -hp },
    .{ .name = "slot_4", .x = -14.6, .y = 4.6, .z = 47.86, .yaw = south },
    .{ .name = "bill", .x = -26.06, .y = 3.22, .z = 42.75, .yaw = -hp, .s = 0.42 },
    .{ .name = "beacon_mix", .x = -26.06, .y = 3.42, .z = 42.12, .yaw = -hp, .s = 0.8 },
    .{ .name = "slot_2", .x = -22.05, .y = 7.0, .z = 48.9, .yaw = -hp },
    .{ .name = "junction", .x = -24.02, .y = 4.0, .z = 50.42, .yaw = -hp, .s = 0.8 },
    .{ .name = "cage", .x = -23.98, .y = 4.15, .z = 51.67, .yaw = -hp, .s = 1.2 },
    .{ .name = "ac_rack", .x = -24.02, .y = 6.0, .z = 50.75, .yaw = -hp, .s = 0.85 },
    .{ .name = "neon_wave", .x = -15.4, .y = 7.6, .z = 47.86, .yaw = south, .s = 0.9 },
    .{ .name = "neon_wave", .x = -20.9, .y = 2.72, .z = 49.7, .yaw = south, .s = 0.72 },
    .{ .name = "flag_d", .x = -3.2, .y = 3.7, .z = 43, .yaw = 0, .s = 1.25 },
    .{ .name = "neon_drop", .x = -20.02, .y = 3.5, .z = 48.5, .yaw = -hp, .s = 0.72 },
    .{ .name = "neon_arrow", .x = 4.85, .y = 2.72, .z = 44.9, .yaw = -hp, .s = 1.5, .power = 1.6 },
    .{ .name = "pendant", .x = 3.4, .y = 5.2, .z = 44.2, .s = 1.3 },
    .{ .name = "neon_cup", .x = -14.6, .y = 3.5, .z = 43.75, .yaw = -hp, .s = 0.85 },
    .{ .name = "lightbox", .x = -5.4, .y = 2.95, .z = 49.8, .yaw = south, .s = 1 },
    .{ .name = "lightbox", .x = -15.6, .y = 2.62, .z = 49.7, .yaw = south, .s = 0.8 },
    .{ .name = "pendant", .x = -18.4, .y = 3.18, .z = 48.7 },
    .{ .name = "pendant", .x = -13.6, .y = 3.18, .z = 48.7 },
    .{ .name = "pendant", .x = -21.5, .y = 3.3, .z = 42.2 },
    .{ .name = "drift", .x = -21.6, .y = 0.1, .z = 49.55, .yaw = south },
    .{ .name = "drift", .x = -25.7, .y = 0.1, .z = 51.3, .yaw = south, .s = 0.9 },
    .{ .name = "drift", .x = -16.4, .y = 0.1, .z = 41.5, .yaw = 0, .s = 0.9 },
    .{ .name = "drift", .x = -9.6, .y = 0.1, .z = 49.6, .yaw = south },
    .{ .name = "sky_g", .x = 72, .y = -2, .z = 44.6, .yaw = -hp, .s = 1.75, .power = 1.6 },
    .{ .name = "cabinet", .x = -23.2, .y = 0.02, .z = 49.55, .yaw = south, .s = 0.85 },
};

pub const steams = [_][5]f32{
    .{ -21.6, 0.02, 44.2, 3.4, 1.1 },
    .{ -47.4, 0.02, 17.1, 3.1, 0.9 },
    .{ -39.4, 0.02, -36.2, 3.2, 1.2 },
    .{ 22.6, 0.02, -16.4, 3.3, 0.8 },
    .{ -25.4, 0.02, 16.4, 2.7, 1.1 },
    .{ 37.6, 0.02, 1.7, 3.2, 0.9 },
    .{ -11.2, 0.02, 47.6, 3.0, 0.9 },
    .{ 4.2, 0.02, 43.7, 4.2, 1.6 },
    .{ -5.5, 0.02, 47.2, 3.6, 1.2 },
    .{ -17.6, 5.6, 49.2, 2.6, 0.8 },
    .{ 8.5, 3.2, 47.2, 2.6, 0.9 },
};

pub fn street() void {
    var x: f32 = -50;

    while (x < 48) : (x += 4) {
        if (dress.free(x - 2, 42.8, 4, 0.3)) one("gutter", vec(x, 0.0, 42.95), 0, .{ 1, 1, 1 });
        if (dress.free(x - 2, 47.85, 4, 0.3)) one("gutter", vec(x, 0.0, 48.0), 0, .{ 1, 1, 1 });
    }

    for (items) |i| {
        const at = vec(i.x, i.y, i.z);
        const long = std.mem.startsWith(u8, i.name, "span") or std.mem.eql(u8, i.name, "gantry");
        const glowing = !std.mem.eql(u8, i.name, "drift") and !std.mem.eql(u8, i.name, "span_12");

        if (kit.phone and !std.mem.startsWith(u8, i.name, "flag_") and !std.mem.eql(u8, i.name, "gantry") and !std.mem.eql(u8, i.name, "sky_g")) continue;

        dress.add(i.name, at, i.yaw, if (long) .{ i.s, 1, 1 } else .{ i.s, i.s, i.s }, .{ .fine = !glowing, .tone = i.tone, .power = i.power });
    }
}
