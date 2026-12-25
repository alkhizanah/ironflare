const std = @import("std");
const api = @import("api.zig");
const land = @import("battle_fjord_land.zig");
const roads = @import("battle_fjord_roads.zig");
const sites = @import("battle_fjord_sites.zig");
const parts = @import("battle_parts.zig");
const beds = @import("battle_plants.zig");
const t = @import("battle_fjord_timber.zig");
const forms = @import("battle_fjord_forms.zig");
const ledger = @import("battle_fjord_ledger.zig");
const tracks = @import("battle_fjord_tracks.zig");

const vec = api.vec;
const num = forms.num;
const jag = forms.jag;
const paint = forms.paint;
const seen = forms.seen;
const small = forms.small;
const Frame = parts.Frame;

const Tone = [3]f32;

pub const box_wide: f32 = 2.44;
pub const box_high: f32 = 2.6;
pub const box_long: f32 = 6.06;

const tones = [_]Tone{ .{ 128, 62, 44 }, .{ 58, 84, 106 }, .{ 84, 104, 82 }, .{ 150, 146, 134 }, .{ 162, 112, 48 } };
const hulls = [_]Tone{ .{ 150, 48, 38 }, .{ 60, 92, 110 }, .{ 168, 162, 146 }, .{ 78, 102, 84 }, .{ 176, 132, 58 } };

fn owner() void {
    parts.owner += 1;
}

fn reserve(x: f32, z: f32, hx: f32, hz: f32) void {
    beds.mark(x - hx, z - hz, x + hx, z + hz);
    t.claim(x, z, 0, hx * 2, hz * 2);
}

fn open(x: f32, z: f32, q: u2, w: f32, d: f32, uneven: f32) bool {
    const ground = t.lie(x, z, q, w, d);

    if (ground.high - ground.low > uneven or ground.low < land.sea_level + 0.6) return false;

    return !t.covered(x, z, @min(w, d) / 2) and roads.distance(x, z) > roads.half_width + @min(w, d) / 2;
}

fn home(c: t.Cabin) void {
    if (open(c.x, c.z, c.q, c.w, c.d, 1.2)) _ = t.cabin(c) else std.log.debug("fjord house skipped {d:.0} {d:.0}", .{ c.x, c.z });
}

pub fn fence(a: [2]f32, b: [2]f32) void {
    const long = std.math.hypot(b[0] - a[0], b[1] - a[1]);
    const n: usize = @max(1, @as(usize, @intFromFloat(@round(long / 2.6))));
    const before = t.swap(.swapped);
    const wood = small(paint(forms.grain, t.grey_wood));

    defer parts.craft = before;
    owner();

    for (0..n) |i| {
        const s = num(i) / num(n);
        const e = num(i + 1) / num(n);
        const p = vec(a[0] + (b[0] - a[0]) * s, 0, a[1] + (b[1] - a[1]) * s);
        const q = vec(a[0] + (b[0] - a[0]) * e, 0, a[1] + (b[1] - a[1]) * e);
        const yp = land.height(p.x, p.z);
        const yq = land.height(q.x, q.z);

        if (roads.distance((p.x + q.x) / 2, (p.z + q.z) / 2) < roads.half_width + 1.2) continue;
        if (t.covered((p.x + q.x) / 2, (p.z + q.z) / 2, 0.2)) continue;

        ledger.note(.{ .fence = .{ .a = vec(p.x, yp, p.z), .b = vec(q.x, yq, q.z) } });
        forms.rod(vec(p.x, yp - 0.2, p.z), vec(p.x, yp + 1.2, p.z), 0.06, wood);

        for ([_]f32{ 0.45, 0.9 }) |h| forms.twoSided(.{ vec(p.x, yp + h, p.z), vec(q.x, yq + h, q.z), vec(q.x, yq + h + 0.16, q.z), vec(p.x, yp + h + 0.16, p.z) }, wood);

        const low = @min(yp, yq);

        for (0..3) |k| {
            const m = p.lerp(q, (num(k) + 0.5) / 3);
            const w = @max(0.12, @abs(q.x - p.x) / 6);
            const d = @max(0.12, @abs(q.z - p.z) / 6);

            forms.mass(m.x - w, low - 0.2, m.z - d, m.x + w, @max(yp, yq) + 1.05, m.z + d);
        }
    }
}

pub fn container(x: f32, z: f32, q: u2, high: usize, salt: usize) void {
    if (!open(x, z, q, box_wide, box_long, 0.5)) return;

    const ground = t.lie(x, z, q, box_wide, box_long);
    var f = Frame{ .x = x, .z = z, .y = ground.high + 0.1, .q = q };
    const before = t.swap(.swapped);

    defer parts.craft = before;
    owner();
    t.claim(x, z, q, box_wide, box_long);
    beds.mark(x - 2, z - 4, x + 2, z + 4);
    f.put(.{ -box_wide / 2 + 0.1, -0.7, -box_long / 2 + 0.1 }, .{ box_wide / 2 - 0.1, 0, box_long / 2 - 0.1 }, .dark, t.tar, .{});

    for (0..high) |i| {
        const tone = tones[(salt + i * 3) % tones.len];

        ledger.note(.{ .container = .{ .f = f, .tone = tone, .top = i + 1 == high } });
        t.both(f, .{ -box_wide / 2, 0, -box_long / 2 }, .{ box_wide / 2, box_high, box_long / 2 }, .corrugated, tone);

        f.y += box_high + 0.02;
    }

    f.put(.{ -box_wide / 2 - 0.02, 0, -box_long / 2 - 0.02 }, .{ box_wide / 2 + 0.02, 0.14, box_long / 2 + 0.02 }, .plaster, t.snow, .{ .solid = false });
    f.put(.{ -box_wide / 2, 0, -box_long / 2 }, .{ box_wide / 2, 0.14, box_long / 2 }, .plaster, t.snow, parts.distant);
}

pub fn lumber(x: f32, z: f32, q: u2, long: f32, wide: f32, tall: f32) void {
    if (!open(x, z, q, wide, long, 0.5)) return;

    const f = Frame{ .x = x, .z = z, .y = t.lie(x, z, q, wide, long).high, .q = q };
    const before = t.swap(.swapped);

    defer parts.craft = before;
    owner();
    t.claim(x, z, q, wide, long);
    beds.mark(x - 3, z - 3, x + 3, z + 3);
    ledger.note(.{ .lumber = .{ .f = f, .wide = wide, .tall = tall, .long = long } });
    f.put(.{ -wide / 2, -0.4, -long / 2 }, .{ wide / 2, tall, long / 2 }, .wood, t.pine, .{});
    f.put(.{ -wide / 2 - 0.02, tall, -long / 2 }, .{ wide / 2 + 0.02, tall + 0.14, long / 2 }, .plaster, t.snow, .{ .solid = false });
}

pub fn arch(x: f32, z: f32, q: u2, wide: f32, long: f32, tone: Tone) void {
    if (!open(x, z, q, wide, long, 0.9)) return;

    const f = t.stand(x, z, q, wide, long);
    const before = t.swap(.swapped);
    const r = wide / 2;
    const sides = 8;

    defer parts.craft = before;
    ledger.note(.{ .arch = .{ .f = f, .wide = wide, .long = long, .tone = tone } });

    for (0..sides) |i| {
        const a = std.math.pi * num(i) / sides;
        const b = std.math.pi * num(i + 1) / sides;
        const m = (a + b) / 2;
        const lid = @sin(m) > 0.8;
        const coat = seen(paint(if (lid) forms.drifted else forms.plate, if (lid) t.snow else tone));

        forms.flat(.{ f.at(@cos(a) * r, @sin(a) * r, -long / 2), f.at(@cos(b) * r, @sin(b) * r, -long / 2), f.at(@cos(b) * r, @sin(b) * r, long / 2), f.at(@cos(a) * r, @sin(a) * r, long / 2) }, f.at(@cos(m), @sin(m), 0).sub(f.at(0, 0, 0)), coat);

        for ([_]f32{ -1, 1 }) |e| forms.flat(.{ f.at(0, 0, e * long / 2), f.at(@cos(a) * r, @sin(a) * r, e * long / 2), f.at(@cos(b) * r, @sin(b) * r, e * long / 2), f.at(0, 0, e * long / 2) }, f.at(0, 0, e).sub(f.at(0, 0, 0)), seen(paint(forms.plate, forms.shaded(coat, 0.8).color)));
    }

    forms.flat(.{ f.at(-1.3, 0, long / 2 + 0.03), f.at(1.3, 0, long / 2 + 0.03), f.at(1.3, 2.5, long / 2 + 0.03), f.at(-1.3, 2.5, long / 2 + 0.03) }, f.at(0, 0, 1).sub(f.at(0, 0, 0)), paint(forms.board, t.signal));

    for ([_][2]f32{ .{ 0.97, 0.26 }, .{ 0.85, 0.52 }, .{ 0.6, 0.8 }, .{ 0.28, 0.95 } }) |s| f.put(.{ -r * s[0], -1, -long / 2 }, .{ r * s[0], r * s[1], long / 2 }, .dark, t.iron, .{ .shape = .hidden });
}

pub fn crane(x: f32, z: f32, y: f32, tone: Tone) void {
    const f = Frame{ .x = x, .z = z, .y = y };
    const steel = seen(paint(forms.plate, tone));
    const before = t.swap(.swapped);

    defer parts.craft = before;
    owner();
    t.claim(x, z, 0, 16, 12);
    beds.mark(x - 8, z - 6, x + 8, z + 6);
    ledger.note(.{ .crane = .{ .at = vec(x, y, z), .tone = tone } });

    for ([_]f32{ -6.6, 6.6 }) |lx| {
        for ([_]f32{ -4.5, 4.5 }) |lz| t.both(f, .{ lx - 0.42, 0, lz - 0.42 }, .{ lx + 0.42, 7.2, lz + 0.42 }, .metal, tone);
    }

    for ([_]f32{ -4.5, 4.5 }) |lz| t.both(f, .{ -7.1, 7.2, lz - 0.5 }, .{ 7.1, 8.3, lz + 0.5 }, .metal, tone);
    for ([_]f32{ -6.6, 6.6 }) |lx| t.both(f, .{ lx - 0.4, 7.3, -4.5 }, .{ lx + 0.4, 8.2, 4.5 }, .metal, tone);

    t.both(f, .{ -2.6, 7.3, -4.1 }, .{ 2.6, 8.9, 4.1 }, .metal, tone);
    t.both(f, .{ -1.6, 9.4, -1.9 }, .{ 5.4, 13, 1.9 }, .corrugated, tone);
    t.both(f, .{ -3.4, 9.6, 0.3 }, .{ -1.6, 12, 2.1 }, .metal, t.cream);
    f.put(.{ -1.7, 13, -2 }, .{ 5.5, 13.16, 2 }, .plaster, t.snow, .{ .solid = false });

    for ([_]f32{ -0.9, 0.9 }) |s| {
        forms.rod(f.at(-1.4, 10.4, s), f.at(-25, 25.4, s * 0.3), 0.2, steel);
        forms.rod(f.at(-1.4, 11.8, s), f.at(-25, 25.8, s * 0.3), 0.14, steel);
        forms.rod(f.at(2.2, 13, s), f.at(0.4, 20.4, s * 0.4), 0.17, steel);
        forms.rod(f.at(0.4, 20.4, s * 0.4), f.at(-24.6, 25.7, s * 0.3), 0.05, steel);
    }

    forms.rod(f.at(-24.9, 25.2, 0), f.at(-24.9, 9.5, 0), 0.05, seen(paint(forms.painted, t.iron)));
}

pub fn pole(x: f32, z: f32) ?api.Vec3 {
    if (roads.distance(x, z) < roads.half_width + 0.5 or t.covered(x, z, 0.5)) return null;

    const y = land.height(x, z);
    const before = t.swap(.swapped);

    if (y < land.sea_level + 0.5) return null;

    defer parts.craft = before;
    owner();
    ledger.note(.{ .pole = .{ .at = vec(x, y, z) } });
    forms.tube(6, vec(x, y - 0.5, z), vec(x, y + 8.6, z), 0.17, 0.12, seen(paint(forms.bark, t.tar)));
    forms.rod(vec(x - 1, y + 8, z), vec(x + 1, y + 8, z), 0.06, small(paint(forms.grain, t.tar)));
    forms.mass(x - 0.18, y, z - 0.18, x + 0.18, y + 8.4, z + 0.18);
    t.claim(x, z, 0, 0.6, 0.6);

    return vec(x, y + 8.1, z);
}

fn line(spots: []const [2]f32) void {
    var last: ?api.Vec3 = null;

    for (spots) |s| {
        const top = pole(s[0], s[1]) orelse continue;

        if (last) |l| {
            for ([_]f32{ -0.9, 0, 0.9 }) |o| ledger.note(.{ .wire = .{ .a = l.add(vec(o, 0.12, 0)), .b = top.add(vec(o, 0.12, 0)), .sag = l.distance(top) * 0.02 } });
        }

        last = top;
    }
}

fn moored(x: f32, z: f32, yaw: f32, keel_up: bool, i: usize) void {
    if (!open(x, z, 0, 3.4, 3.4, 0.9)) return;

    owner();
    forms.boat(x, z, yaw, keel_up, hulls[i % hulls.len]);
    reserve(x, z, 2.9, 1.3);
    ledger.note(.{ .cradle = .{ .at = vec(x, land.height(x, z), z), .yaw = yaw, .keel_up = keel_up } });
}

const street = [_]t.Cabin{
    .{ .x = 179, .z = -453, .q = 3, .w = 7.4, .d = 9.6, .wall = t.ochre, .tall = 4.6, .place = 0 },
    .{ .x = 178, .z = -435, .q = 3, .w = 7, .d = 9, .wall = t.red, .place = 0 },
    .{ .x = 179, .z = -416, .q = 3, .w = 7.6, .d = 10, .wall = t.cream, .trim = t.slate, .tall = 4.6, .place = 0 },
    .{ .x = 178, .z = -397, .q = 0, .w = 8, .d = 10, .wall = t.red, .place = 0 },
    .{ .x = 180, .z = -378, .q = 3, .w = 7.4, .d = 10, .wall = t.barn, .tall = 4.6, .place = 0 },
    .{ .x = 183, .z = -358, .q = 3, .w = 7, .d = 9, .wall = t.ochre, .place = 0 },
    .{ .x = 199, .z = -366, .q = 3, .w = 7.4, .d = 9, .wall = t.red, .place = 0 },
    .{ .x = 192, .z = -455, .q = 0, .w = 4.4, .d = 5.4, .tall = 2.5, .wall = t.barn, .trim = t.tar, .smoke = false, .place = 0 },
    .{ .x = 189, .z = -424, .q = 1, .w = 4.4, .d = 5, .tall = 2.5, .wall = t.barn, .trim = t.tar, .smoke = false, .place = 0 },
    .{ .x = 190, .z = -389, .q = 0, .w = 4.4, .d = 5.4, .tall = 2.5, .wall = t.barn, .trim = t.tar, .smoke = false, .place = 0 },
};

fn village() void {
    for (street) |c| home(c);

    const sheds = [_][3]f32{ .{ 144, -452, 0 }, .{ 145, -394, 1 }, .{ 149, -352, 2 } };

    for (sheds) |s| {
        if (!open(s[0], s[1], 3, 7, 11, 1.3)) continue;

        _ = t.hall(.{ .x = s[0], .z = s[1], .q = 3, .w = 7, .d = 11, .h = 3.4, .pitch = 0.72, .open = 1.7, .wall = if (s[2] == 1) t.red else t.barn, .trim = t.tar, .place = 0, .drops = 2 });
    }

    var i: usize = 0;

    for ([_][2]f32{ .{ -440, 5 }, .{ -418, 4 }, .{ -382, 5 } }) |row| {
        for (0..@intFromFloat(row[1])) |k| {
            moored(144.5 + 0.5 * jag(i, 401), row[0] + 3.6 * num(k), std.math.pi / 2.0 + 0.08 * (jag(i, 403) - 0.5), k % 2 == 1, i);
            i += 1;
        }
    }

    for ([_]f32{ -444, -425.5, -406.5, -387, -368 }, 0..) |z, k| {
        fence(.{ 170, z }, .{ if (k % 2 == 0) 205 else 188, z });
        fence(.{ 170, z + 1.4 }, .{ 170, z + 6.2 });
        fence(.{ 170, z + 11.8 }, .{ 170, z + 17.6 });
    }

    line(&.{ .{ 170, -470 }, .{ 167.5, -443 }, .{ 167.5, -416 }, .{ 167.5, -388 }, .{ 169, -360 }, .{ 178, -334 }, .{ 187, -308 }, .{ 200, -278 } });
}

fn quay() void {
    crane(103, 560, 3.5, .{ 176, 128, 46 });
    crane(103, 694, 3.5, .{ 74, 98, 116 });

    for ([_][3]f32{ .{ 127, 617, 0 }, .{ 127, 640, 1 }, .{ 144, 617, 2 }, .{ 158, 640, 3 } }) |block| {
        for (0..3) |i| {
            for (0..2) |k| {
                const salt = i * 5 + k * 3 + @as(usize, @intFromFloat(block[2])) * 7;

                container(block[0] + 2.62 * num(i), block[1] + 6.4 * num(k), 0, 1 + @as(usize, @intFromFloat(jag(salt, 411) * 2.6)), salt);
            }
        }
    }

    for (0..4) |i| {
        for (0..2) |k| lumber(126 + 7 * num(k), 684 + 3.2 * num(i), 1, 5.4, 2.2, 1.2 + 0.9 * jag(i * 2 + k, 413));
    }

    for ([_]f32{ 574, 607, 632, 672, 706 }) |z| flood(122.5, z, -std.math.pi / 2.0);

    line(&.{ .{ 164, 552 }, .{ 165, 582 }, .{ 166, 614 }, .{ 165, 646 }, .{ 163, 678 }, .{ 150, 706 } });
}

const world = parts.Frame{ .x = 0, .z = 0, .y = 0 };

fn flood(x: f32, z: f32, yaw: f32) void {
    const y = land.height(x, z);
    const before = t.swap(.swapped);

    defer parts.craft = before;
    owner();
    ledger.note(.{ .flood = .{ .at = vec(x, y, z), .yaw = yaw } });
    world.put(.{ x - 0.14, y - 0.4, z - 0.14 }, .{ x + 0.14, y + 11, z + 0.14 }, .metal, t.steel, .{});
    world.put(.{ x - 0.9, y + 10.7, z - 0.9 }, .{ x + 0.9, y + 11.2, z + 0.9 }, .metal, t.iron, .{ .solid = false });
    beds.mark(x - 1, z - 1, x + 1, z + 1);
}

fn field() void {
    for ([_][2]f32{ .{ -601, 467 }, .{ -565, 466 }, .{ -637, 467 }, .{ -520, 462 } }) |p| if (open(p[0], p[1], 0, 1, 1, 0.8)) flood(p[0], p[1], 0);

    for (0..20) |i| {
        for ([_]f32{ 499, 541 }) |z| {
            const x = -842 + 30 * num(i);

            if (roads.distance(x, z) > 8) ledger.note(.{ .glim = .{ .at = vec(x, land.height(x, z), z) } });
        }
    }

    for (0..3) |i| arch(-661 - 13 * num(i), 455, 0, 9, 17, .{ 92, 106, 96 });
    for (0..4) |i| container(-478 + 3 * num(i), 462, 0, 1 + i % 2, i + 2);

    for ([_][4]f32{ .{ -468, 432, -448, 432 }, .{ -448, 432, -448, 452 }, .{ -468, 452, -460, 452 }, .{ -468, 432, -468, 452 } }) |s| fence(.{ s[0], s[1] }, .{ s[2], s[3] });

    for (0..19) |i| {
        const x = -842 + 31 * num(i);

        for ([_]f32{ 496, 544 }) |z| {
            if (z < 500 and x > -716 and x < -424) continue;
            if (t.lie(x, z, 1, 6, 28).high - t.lie(x, z, 1, 6, 28).low > 1.6 or roads.distance(x, z) < 18) continue;

            owner();
            forms.bank(.{ x - 14, z + 0.8 * (jag(i, 421) - 0.5) }, .{ x + 14, z + 0.8 * (jag(i, 423) - 0.5) }, 0.75, 1.5, false);
            beds.mark(x - 15, z - 2, x + 15, z + 2);
        }
    }
}

fn bale(x: f32, z: f32, yaw: f32) void {
    const y = land.height(x, z);
    const before = t.swap(.swapped);
    const dx = @sin(yaw) * 0.62;
    const dz = @cos(yaw) * 0.62;

    defer parts.craft = before;
    owner();
    ledger.note(.{ .bale = .{ .at = vec(x, y, z), .yaw = yaw } });
    forms.tube(8, vec(x - dx, y + 0.62, z - dz), vec(x + dx, y + 0.62, z + dz), 0.66, 0.66, seen(paint(forms.smooth, .{ 196, 202, 206 })));

    for ([_]f32{ -1, 1 }) |s| {
        const c = vec(x + s * dx, y + 0.62, z + s * dz);
        const u = vec(@cos(yaw) * 0.58, 0, -@sin(yaw) * 0.58);

        forms.flat(.{ c.sub(u).add(vec(0, 0.32, 0)), c.sub(u).sub(vec(0, 0.32, 0)), c.add(u).sub(vec(0, 0.32, 0)), c.add(u).add(vec(0, 0.32, 0)) }, vec(s * dx, 0, s * dz), paint(forms.smooth, .{ 176, 184, 190 }));
    }

    forms.mass(x - 0.6, y - 0.3, z - 0.6, x + 0.6, y + 1.26, z + 0.6);
}

fn hay(a: [2]f32, b: [2]f32) void {
    const p = vec(a[0], land.height(a[0], a[1]), a[1]);
    const q = vec(b[0], land.height(b[0], b[1]), b[1]);
    const before = t.swap(.swapped);
    const straw = small(paint(forms.cloth, .{ 146, 122, 76 }));

    defer parts.craft = before;
    owner();
    ledger.note(.{ .hay = .{ .a = p, .b = q } });
    forms.twoSided(.{ p.add(vec(0, 0.35, 0)), q.add(vec(0, 0.35, 0)), q.add(vec(0, 1.75, 0)), p.add(vec(0, 1.75, 0)) }, straw);

    for (0..5) |i| {
        const m = p.lerp(q, num(i) / 4);

        forms.rod(m.sub(vec(0, 0.2, 0)), m.add(vec(0, 1.9, 0)), 0.05, small(paint(forms.grain, t.grey_wood)));
    }

    for (0..6) |i| {
        const m = p.lerp(q, (num(i) + 0.5) / 6);
        const w = @max(0.16, @abs(q.x - p.x) / 12);
        const d = @max(0.16, @abs(q.z - p.z) / 12);

        forms.mass(m.x - w, m.y - 0.2, m.z - d, m.x + w, m.y + 1.7, m.z + d);
    }
}

const Spot = struct { x: f32, z: f32, yaw: f32 };

fn beside(line_at: [2]f32, away: f32) ?Spot {
    const road = roads.near(line_at[0], line_at[1]) orelse return null;

    return .{ .x = road.pos.x + @cos(road.yaw) * away, .z = road.pos.z - @sin(road.yaw) * away, .yaw = road.yaw };
}

fn settle(row: []?Verge) void {
    var from: usize = 0;

    for (0..row.len + 1) |i| {
        const tall = i < row.len and row[i] != null and row[i].?.tall > 0;

        if (tall) continue;

        const run = row[from..i];

        for (run, 0..) |*edge, j| {
            const near = @min(j, run.len - 1 - j);
            const keep: f32 = if (run.len < 8 or near == 0) 0 else if (near == 1) 0.45 else if (near == 2) 0.8 else 1;

            edge.*.?.tall *= keep;
        }

        from = i + 1;
    }
}

fn roadsides() void {
    for (roads.lines, 0..) |l, r| {
        var step: usize = 0;
        var edges: [2][1600]?Verge = @splat(@splat(null));

        for (l.via[1..], l.via[0 .. l.via.len - 1]) |b, a| {
            const n: usize = @intFromFloat(@max(1, @round(std.math.hypot(b[0] - a[0], b[1] - a[1]) / 7)));

            for (0..n) |i| {
                const s = num(i) / num(n);
                const at = [2]f32{ a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s };

                step += 1;

                if (step < edges[0].len) {
                    for (&edges, [_]f32{ -1, 1 }) |*row, side| row[step] = verge(at, side, r * 997 + step);
                }

                if (step % 14 == 7) farm(at, if (step % 28 == 7) -1 else 1, r * 31 + step / 14);
            }
        }

        const count = @min(step + 1, edges[0].len);

        for (&edges) |*row| {
            settle(row[0..count]);

            for (row[1..count], row[0 .. count - 1]) |now, before| if (before) |from| join(from, now);
        }
    }
}

const Verge = struct { at: [2]f32, out: [2]f32, tall: f32 };

fn join(a: Verge, b: ?Verge) void {
    const to = b orelse return;
    const long = std.math.hypot(to.at[0] - a.at[0], to.at[1] - a.at[1]);

    if (long < 2 or long > 14 or (a.tall == 0 and to.tall == 0)) return;

    ledger.note(.{ .kerb = .{ .a = a.at, .b = to.at, .na = a.out, .nb = to.out, .ta = a.tall, .tb = to.tall } });
}

fn sheltered(x: f32, z: f32) bool {
    const near = roads.near(x, z) orelse return false;

    if (near.road != 0) return false;

    for (sites.shelters) |s| if (z < s[0] + 3 and z > s[1] - 3) return true;

    return false;
}

fn verge(from: [2]f32, side: f32, salt: usize) ?Verge {
    const p = beside(from, side * (roads.half_width + 0.9)) orelse return null;
    const out = [2]f32{ @cos(p.yaw) * side, -@sin(p.yaw) * side };
    const h = land.height(p.x, p.z);
    const beyond = land.height(p.x + out[0] * 2.4, p.z + out[1] * 2.4);
    var edge = Verge{ .at = .{ p.x, p.z }, .out = out, .tall = 0 };

    if (h < land.sea_level + 0.6 or beyond - h > 1.8 or h - beyond > 2.2) return edge;
    if (sheltered(p.x, p.z) or roads.distance(p.x, p.z) < roads.half_width + 0.5 or t.covered(p.x + out[0], p.z + out[1], 1.5)) return edge;

    for (parts.doors.items) |d| if (std.math.hypot(d.pos.x - p.x, d.pos.z - p.z) < 6) return edge;

    if (salt % 4 == 0) ledger.note(.{ .stake = .{ .at = vec(p.x + out[0] * 0.8, land.height(p.x + out[0] * 0.8, p.z + out[1] * 0.8), p.z + out[1] * 0.8) } });
    if (jag(salt, if (side > 0) 431 else 433) > 0.1) edge.tall = 0.3 + 0.26 * jag(salt, 435);

    return edge;
}

fn farm(from: [2]f32, first: f32, salt: usize) void {
    for ([_]f32{ first, -first }) |side| {
        for ([_]f32{ 17, 23, 30 }) |away| {
            const c = beside(from, side * away) orelse continue;

            if (!open(c.x, c.z, 0, 15, 15, 1.7) or land.wooded(c.x, c.z) > 0.35) continue;
            if (@abs(c.x - land.runway_pad.x) < land.runway_pad.hx + 40 and @abs(c.z - land.runway_pad.z) < 90) continue;

            const u = [2]f32{ @sin(c.yaw), @cos(c.yaw) };
            const w = [2]f32{ @cos(c.yaw), -@sin(c.yaw) };
            const at = struct {
                fn at(o: Spot, p: [2]f32, q: [2]f32, x: f32, z: f32) [2]f32 {
                    return .{ o.x + p[0] * x + q[0] * z, o.z + p[1] * x + q[1] * z };
                }
            }.at;

            if (salt % 3 == 0) {
                for (0..7) |i| {
                    const p = at(c, u, w, 1.45 * (num(i) - 3), 0.12 * jag(salt + i, 441));

                    bale(p[0], p[1], c.yaw + std.math.pi / 2.0 + 0.1 * (jag(salt + i, 443) - 0.5));
                }

                for (0..4) |i| {
                    const p = at(c, u, w, 1.45 * (num(i) - 2.6), 1.55);

                    bale(p[0], p[1], c.yaw + std.math.pi / 2.0);
                }
            } else if (salt % 3 == 1) {
                for (0..3) |i| hay(at(c, u, w, -4.6, 4 * (num(i) - 1)), at(c, u, w, 4.6 - 1.4 * jag(salt + i, 445), 4 * (num(i) - 1)));
            } else {
                const across = @abs(u[0]) > @abs(u[1]);

                forms.logPile(c.x, c.z, across, 4, 7, 8);
                lumber(if (across) c.x else c.x + 6, if (across) c.z + 6 else c.z, if (across) 1 else 0, 5.4, 2.2, 1.5);
            }

            for ([_][4]f32{ .{ -11, -7, 11, -7 }, .{ -11, 7, 11, 7 }, .{ -11, -7, -11, 7 } }) |e| fence(at(c, u, w, e[0], e[1]), at(c, u, w, e[2], e[3]));

            reserve(c.x, c.z, 9, 9);

            return;
        }
    }
}

pub fn build() void {
    village();
    quay();
    field();
    roadsides();
}

pub fn goods(comptime add: anytype) void {
    for (street) |c| {
        if (c.q != 3) continue;

        const x = c.x + c.d / 2 + 0.5;
        const ground = t.lie(x, c.z, 0, 0.8, 3);

        if (ground.high - ground.low < 0.6) add(.cordwood, x, c.z, std.math.pi / 2.0, 1.4, 0.02, 1.5);
    }

    for ([_][2]f32{ .{ 173, -440 }, .{ 173, -421 }, .{ 174, -384 } }) |p| {
        if (open(p[0], p[1], 0, 2, 2, 1)) add(.sled, p[0], p[1], 0.3, 1, 0.02, 1.2);
    }

    for ([_][2]f32{ .{ 138, -436 }, .{ 138, -416 }, .{ 138.5, -400 }, .{ 138, -378 } }, 0..) |p, i| {
        if (!open(p[0], p[1], 0, 3, 5, 1.2)) continue;

        for (0..3) |k| add(.barrel, p[0], p[1] + 0.95 * num(k), 0, 1.1, 0.02, 0.5);

        add(.nets, p[0], p[1] - 2.1, num(i), 1.2, 0.04, 1.2);
    }

    for (0..7) |i| {
        for ([_]f32{ 119.5, 122.2 }) |x| {
            const z = 650 + 2.4 * num(i);

            if (open(x, z, 0, 2, 2, 0.6)) add(if (i % 3 == 2) .drums else .crates, x, z, 0, 1.4, 0.02, 1.2);
        }
    }

    for (0..12) |i| {
        const z = 576 + 2.7 * num(i) + if (i > 7) @as(f32, 62) else 0;

        if (i % 4 == 3 or !open(115, z, 0, 2, 2, 0.6)) continue;

        add(if (i % 3 == 2) .pallet else .crates, 115, z, 0.06 * (jag(i, 415) - 0.5), 1.25, 0.02, 1.2);
    }

    for (0..5) |i| {
        if (open(118 + 2.6 * num(i), 583, 0, 2, 2, 0.6)) add(if (i < 3) .pipes else .spool, 118 + 2.6 * num(i), 583, std.math.pi / 2.0, 1, 0.02, 1.3);
    }

    for (0..6) |i| {
        if (open(-600.5, 446 + 2.6 * num(i), 0, 2, 2, 0.6)) add(if (i % 2 == 0) .drums else .pallet, -600.5, 446 + 2.6 * num(i), 0, 1.1, 0.02, 1.2);
    }

    for (0..4) |i| {
        if (open(-560 + 2.4 * num(i), 448, 0, 2, 2, 0.6)) add(if (i % 2 == 0) .crates else .genset, -560 + 2.4 * num(i), 448, 0, 1.2, 0.02, 1.2);
    }
}
