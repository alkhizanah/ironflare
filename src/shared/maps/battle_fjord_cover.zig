const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const t = @import("battle_fjord_timber.zig");
const forms = @import("battle_fjord_forms.zig");
const tracks = @import("battle_fjord_tracks.zig");
const works = @import("battle_fjord_works.zig");
const yards = @import("battle_fjord_yards.zig");
const steel = @import("battle_fjord_steel.zig");

const jag = forms.jag;
const num = forms.num;

const Ground = enum { village, dam, radar, strip, mill, quay, mine, cabins, wreck, camp, light, lake, wild };

const Zone = struct { ground: Ground, x: f32, z: f32, hx: f32, hz: f32, step: f32 };

const zones = [_]Zone{
    .{ .ground = .village, .x = -30, .z = -512, .hx = 86, .hz = 12, .step = 24 },
    .{ .ground = .dam, .x = 235, .z = -40, .hx = 56, .hz = 60, .step = 20 },
    .{ .ground = .radar, .x = -264, .z = 44, .hx = 32, .hz = 44, .step = 17 },
    .{ .ground = .mill, .x = -736, .z = -188, .hx = 88, .hz = 84, .step = 20 },
    .{ .ground = .mine, .x = 470, .z = 500, .hx = 56, .hz = 46, .step = 19 },
    .{ .ground = .cabins, .x = 786, .z = -40, .hx = 46, .hz = 74, .step = 21 },
    .{ .ground = .wreck, .x = 760, .z = -620, .hx = 140, .hz = 90, .step = 25 },
    .{ .ground = .wreck, .x = 646, .z = -566, .hx = 44, .hz = 36, .step = 19 },
    .{ .ground = .camp, .x = -160, .z = -738, .hx = 32, .hz = 40, .step = 17 },
    .{ .ground = .light, .x = -262, .z = 948, .hx = 34, .hz = 34, .step = 17 },
    .{ .ground = .lake, .x = 540, .z = -62, .hx = 230, .hz = 120, .step = 34 },
};

pub fn all(comptime add: anytype) void {
    paths();
    yards.goods(add);

    for (zones, 0..) |z, i| fill(z, i, add);

    wild(add);
}

fn steep(x: f32, z: f32) f32 {
    const dx = (land.height(x + 2, z) - land.height(x - 2, z)) / 4;
    const dz = (land.height(x, z + 2) - land.height(x, z - 2)) / 4;

    return @sqrt(dx * dx + dz * dz);
}

fn onIce(x: f32, z: f32) bool {
    return land.height(x, z) < land.sea_level + 0.6 or land.lakeGap(x, z) < 0;
}

fn free(x: f32, z: f32, r: f32) bool {
    const h = land.height(x, z);

    if (h < land.sea_level + 0.02 or steep(x, z) > 0.3) return false;
    if (h < land.sea_level + 0.6 and land.seaIce(x, z) < 5) return false;
    if (roads.distance(x, z) < roads.half_width + r + 0.6) return false;
    if (beds.taken(x, z, r + 0.4) or t.covered(x, z, r)) return false;

    for (parts.doors.items) |d| {
        if (@abs(d.pos.x - x) < r + 2.6 and @abs(d.pos.z - z) < r + 2.6) return false;
    }

    return true;
}

fn fill(zone: Zone, index: usize, comptime add: anytype) void {
    const nx: usize = @intFromFloat(@ceil(zone.hx * 2 / zone.step));
    const nz: usize = @intFromFloat(@ceil(zone.hz * 2 / zone.step));

    const wide: f32 = switch (zone.ground) {
        .dam, .mine, .mill, .camp, .radar => 0.2,
        else => 0.76,
    };

    for (0..nz) |j| {
        for (0..nx) |i| {
            const salt = index * 7919 + j * 131 + i;

            for (0..6) |tries| {
                const reach = @min(0.9, wide + 0.12 * num(tries));
                const x = zone.x - zone.hx + zone.step * (num(i) + 0.5 + reach * (jag(salt * 7 + tries, 201) - 0.5));
                const z = zone.z - zone.hz + zone.step * (num(j) + 0.5 + reach * (jag(salt * 7 + tries, 203) - 0.5));

                if (zone.ground == .lake and land.lakeGap(x, z) > -5) continue;
                if (!free(x, z, 3.2)) continue;

                put(if (onIce(x, z) and zone.ground != .wreck) .lake else zone.ground, x, z, salt, add);
                break;
            }
        }
    }
}

fn wild(comptime add: anytype) void {
    const step: f32 = 68;
    const n: usize = 30;

    for (0..n) |j| {
        for (0..n) |i| {
            const salt = 90001 + j * 57 + i;

            for (0..5) |tries| {
                const x = (num(i) - num(n) / 2 + 0.2 + 0.6 * jag(salt * 5 + tries, 211)) * step;
                const z = (num(j) - num(n) / 2 + 0.2 + 0.6 * jag(salt * 5 + tries, 213)) * step;

                if (land.wooded(x, z) > 0.3) break;
                if (!free(x, z, 3.4)) continue;
                if (@abs(x - land.runway_pad.x) < land.runway_pad.hx + 30 and @abs(z - land.runway_pad.z) < 40) break;

                const pick = jag(salt, 215);

                if (onIce(x, z)) put(.lake, x, z, salt, add) else if (pick < 0.45) wall(x, z, salt, 7) else {
                    add(.outcrop, x, z, pick * 40, 1.2 + jag(salt, 217), 0.4, 2.2);
                    add(.boulders, x + 3.1, z + 1.6, pick * 70, 1.1, 0.2, 1.2);
                }
                break;
            }
        }
    }
}

fn reserve(x: f32, z: f32, r: f32) void {
    beds.mark(x - r, z - r, x + r, z + r);
    t.claim(x, z, 0, r * 2, r * 2);
}

fn wall(x: f32, z: f32, salt: usize, long: f32) void {
    const w = jag(salt, 221) * std.math.pi;
    const dx = @cos(w) * long / 2;
    const dz = @sin(w) * long / 2;

    parts.owner += 1;
    forms.bank(.{ x - dx, z - dz }, .{ x + dx, z + dz }, 1.15 + 0.5 * jag(salt, 223), 1.35, true);
    reserve(x, z, long * 0.42);
}

fn blocks(x: f32, z: f32, salt: usize, long: f32) void {
    const n: usize = @intFromFloat(@round(long / 1.9));
    const q: u2 = @intCast(salt % 2);
    const f = t.stand(x, z, q, long, 1);

    parts.owner += 1;

    for (0..n) |i| {
        const a = (num(i) - num(n) / 2) * 1.9;
        const slip = 0.14 * (jag(salt * 7 + i, 471) - 0.5);

        steel.cast(f, .{ a + 0.03, -1.1, slip - 0.42 }, .{ a + 1.87, 1.24, slip + 0.42 }, t.pale_concrete, true);
    }

    reserve(x, z, long * 0.5);
}

fn ridge(x: f32, z: f32, salt: usize) void {
    const w = jag(salt, 225) * std.math.pi;
    const n = 3 + salt % 3;

    parts.owner += 1;

    for (0..n) |i| {
        const s = (num(i) - num(n - 1) / 2) * 1.8;

        forms.iceBlock(x + @cos(w) * s, z + @sin(w) * s, 0.75 + 0.7 * jag(salt + i, 227), salt * 3 + i);
    }

    reserve(x, z, 3);
}

fn hull(x: f32, z: f32, salt: usize) void {
    const tones = [_][3]f32{ .{ 60, 88, 104 }, .{ 118, 44, 36 }, .{ 158, 152, 138 }, .{ 82, 98, 78 } };

    parts.owner += 1;
    forms.boat(x, z, jag(salt, 231) * std.math.tau, jag(salt, 233) < 0.65, tones[salt % tones.len]);
    reserve(x, z, 2.6);
    forms.bank(.{ x - 2.2, z - 1.6 }, .{ x + 1.8, z - 1.9 }, 0.4, 0.8, false);
}

fn put(ground: Ground, x: f32, z: f32, salt: usize, comptime add: anytype) void {
    const pick = jag(salt, 241);
    const yaw = if (ground == .wild or ground == .lake) jag(salt, 243) * std.math.tau else num(salt % 4) * std.math.pi / 2 + 0.16 * (jag(salt, 243) - 0.5);

    switch (ground) {
        .village => if (pick < 0.42) hull(x, z, salt) else if (pick < 0.62) wall(x, z, salt, 6) else if (pick < 0.8) {
            add(.crates, x, z, yaw, 1.3, 0.02, 1.4);
            add(.barrel, x + 1.9, z + 0.5, 0, 1.1, 0.02, 0.6);
            add(.nets, x - 2.1, z + 0.4, yaw, 1.2, 0.04, 1.2);
        } else {
            add(.cordwood, x, z, yaw, 1.4, 0.02, 1.5);
            add(.sled, x + 2.4, z + 1, yaw + 0.4, 1, 0.02, 1.2);
        },
        .dam, .mine => if (pick < 0.3) blocks(x, z, salt, 6.5) else if (pick < 0.55) {
            add(.pipes, x, z, yaw, 1, 0.02, 2);
        } else if (pick < 0.78) {
            add(.drums, x, z, yaw, 1.1, 0.02, 1.4);
            add(.pallet, x + 2.2, z + 0.6, yaw, 1.2, 0.02, 1);
        } else {
            add(.spool, x, z, yaw, 1, 0.02, 1.2);
            add(.pallet, x - 1.9, z + 0.9, yaw + 1, 1.1, 0.02, 1);
        },
        .radar => if (pick < 0.6) blocks(x, z, salt, 5.5) else add(.genset, x, z, yaw, 1, 0.02, 1.4),
        .strip => if (pick < 0.5) blocks(x, z, salt, 8) else if (pick < 0.75) {
            add(.drums, x, z, yaw, 1.1, 0.02, 1.4);
            add(.drums, x + 2.4, z + 0.5, yaw + 1, 1.05, 0.02, 1.3);
        } else {
            add(.pallet, x, z, yaw, 1.3, 0.02, 1.1);
            add(.crates, x + 1.9, z + 0.9, yaw + 0.5, 1.25, 0.02, 1.4);
        },
        .mill => if (pick < 0.62) {
            forms.logPile(x, z, salt % 2 == 0, 2 + salt % 3, 4 + salt % 3, 6 + 2 * jag(salt, 245));
            reserve(x, z, 4);
        } else if (pick < 0.82) wall(x, z, salt, 6) else {
            add(.cordwood, x, z, yaw, 1.6, 0.02, 1.7);
            add(.sled, x + 2.6, z, yaw, 1.1, 0.02, 1.2);
        },
        .quay => if (pick < 0.3) {
            add(.pipes, x, z, 1.57, 1, 0.02, 2);
        } else if (pick < 0.6) {
            add(.crates, x, z, yaw, 1.5, 0.02, 1.6);
            add(.pallet, x + 2.1, z + 1, yaw, 1.3, 0.02, 1);
            add(.drums, x - 2.3, z + 0.8, yaw, 1, 0.02, 1.3);
        } else if (pick < 0.8) blocks(x, z, salt, 6) else add(.spool, x, z, yaw, 1.1, 0.02, 1.3),
        .cabins => if (pick < 0.4) wall(x, z, salt, 6) else if (pick < 0.7) {
            add(.cordwood, x, z, yaw, 1.5, 0.02, 1.6);
            add(.sled, x + 2.2, z + 1.4, yaw, 1.1, 0.02, 1.2);
        } else hull(x, z, salt),
        .wreck => if (pick < 0.55) ridge(x, z, salt) else if (pick < 0.75) wall(x, z, salt, 7) else hull(x, z, salt),
        .camp => if (pick < 0.22) wall(x, z, salt, 5.5) else if (pick < 0.5) {
            add(.genset, x, z, yaw, 1, 0.02, 1.4);
            add(.pallet, x + 2.6, z + 0.4, yaw, 1.2, 0.02, 1);
        } else {
            add(.crates, x, z, yaw, 1.3, 0.02, 1.4);
            add(.drums, x + 2.4, z, yaw, 1, 0.02, 1.2);
        },
        .light => if (pick < 0.5) hull(x, z, salt) else wall(x, z, salt, 5),
        .lake, .wild => if (pick < 0.52 or (pick < 0.80 and land.lakeGap(x, z) < 0)) ridge(x, z, salt) else if (pick < 0.80) wall(x, z, salt, 7) else if (pick < 0.93 and land.lakeGap(x, z) < 0) {
            works.hut(x, z, yaw, if (salt % 2 == 0) t.red else t.ochre);
            reserve(x, z, 2.4);
            tracks.tread(x, z, 4);
        } else {
            add(.sled, x, z, yaw, 1.2, 0.02, 1.3);
            add(.crates, x + 1.8, z, yaw, 1.2, 0.02, 1.3);
        },
    }
}

fn paths() void {
    for (parts.doors.items, 0..) |d, i| {
        const here = [2]f32{ d.pos.x, d.pos.z };

        tracks.tread(here[0], here[1], 2.4);

        var best: f32 = 70;
        var to: ?[2]f32 = null;

        if (roads.near(here[0], here[1])) |n| {
            if (n.gap < best) {
                best = n.gap;
                to = .{ n.pos.x, n.pos.z };
            }
        }

        for (parts.doors.items[0..i]) |o| {
            const gap = std.math.hypot(o.pos.x - here[0], o.pos.z - here[1]);

            if (gap < best * 0.8 and gap > 4) {
                best = gap;
                to = .{ o.pos.x, o.pos.z };
            }
        }

        if (to) |p| tracks.path(here, p, 0.8);
    }

    const lines = [_]struct { tracks.Rut, []const [2]f32 }{
        .{ .sled, &.{ .{ 764, -40 }, .{ 738, -42 }, .{ 700, -52 }, .{ 640, -40 }, .{ 560, -66 }, .{ 480, -50 }, .{ 400, -62 }, .{ 330, -44 } } },
        .{ .sled, &.{ .{ 690, -56 }, .{ 640, -84 }, .{ 590, -110 }, .{ 556, -92 }, .{ 520, -30 }, .{ 470, -20 } } },
        .{ .tyre, &.{ .{ -620, 474 }, .{ -616, 498 }, .{ -640, 516 }, .{ -720, 521 }, .{ -860, 519 }, .{ -930, 520 } } },
        .{ .tyre, &.{ .{ -582, 474 }, .{ -580, 500 }, .{ -550, 517 }, .{ -470, 522 }, .{ -390, 520 } } },
        .{ .tyre, &.{ .{ -520, 446 }, .{ -534, 482 }, .{ -580, 490 }, .{ -650, 484 }, .{ -676, 470 } } },
        .{ .tyre, &.{ .{ -760, -190 }, .{ -758, -170 }, .{ -738, -160 }, .{ -712, -172 }, .{ -700, -190 }, .{ -716, -212 } } },
        .{ .tyre, &.{ .{ -742, -150 }, .{ -730, -182 }, .{ -738, -214 }, .{ -742, -240 } } },
        .{ .tyre, &.{ .{ 118, 556 }, .{ 116, 590 }, .{ 118, 640 }, .{ 114, 690 }, .{ 118, 730 } } },
        .{ .tyre, &.{ .{ 452, 508 }, .{ 466, 498 }, .{ 484, 500 }, .{ 506, 510 } } },
        .{ .sled, &.{ .{ -158, -724 }, .{ -156, -742 }, .{ -162, -756 } } },
        .{ .sled, &.{ .{ 650, -572 }, .{ 700, -590 }, .{ 750, -610 }, .{ 788, -634 } } },
    };

    for (lines) |l| tracks.ruts(l[1], l[0]);
}
