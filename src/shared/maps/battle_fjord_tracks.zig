const std = @import("std");
const forms = @import("battle_fjord_forms.zig");

const n = 1152;
const cell = 2;
const half = n * cell / 2;

var trodden: [n * n]u8 = @splat(0);
var ready = false;

pub fn reset() void {
    @memset(&trodden, 0);
    ready = true;
}

fn at(ix: i32, iz: i32) f32 {
    if (ix < 0 or iz < 0 or ix >= n or iz >= n) return 0;

    return @floatFromInt(trodden[@as(usize, @intCast(iz)) * n + @as(usize, @intCast(ix))]);
}

pub fn wear(x: f32, z: f32) f32 {
    if (!ready) return 0;

    const u = (x + half) / cell - 0.5;
    const v = (z + half) / cell - 0.5;
    const ix: i32 = @intFromFloat(@floor(u));
    const iz: i32 = @intFromFloat(@floor(v));
    const fx = u - @floor(u);
    const fz = v - @floor(v);
    const a = at(ix, iz) + (at(ix + 1, iz) - at(ix, iz)) * fx;
    const b = at(ix, iz + 1) + (at(ix + 1, iz + 1) - at(ix, iz + 1)) * fx;

    return (a + (b - a) * fz) / 255;
}

pub fn tread(x: f32, z: f32, r: f32) void {
    const reach: i32 = @intFromFloat(@ceil((r + 1.5) / cell));
    const cx: i32 = @intFromFloat(@floor((x + half) / cell));
    const cz: i32 = @intFromFloat(@floor((z + half) / cell));
    var j = -reach;

    while (j <= reach) : (j += 1) {
        var i = -reach;

        while (i <= reach) : (i += 1) {
            const ix = cx + i;
            const iz = cz + j;

            if (ix < 0 or iz < 0 or ix >= n or iz >= n) continue;

            const dx = (@as(f32, @floatFromInt(ix)) + 0.5) * cell - half - x;
            const dz = (@as(f32, @floatFromInt(iz)) + 0.5) * cell - half - z;
            const k = std.math.clamp((r + 1.2 - @sqrt(dx * dx + dz * dz)) / 1.6, 0, 1);
            const slot = &trodden[@as(usize, @intCast(iz)) * n + @as(usize, @intCast(ix))];

            slot.* = @max(slot.*, @as(u8, @intFromFloat(k * 255)));
        }
    }
}

pub fn path(a: [2]f32, b: [2]f32, r: f32) void {
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];
    const long = @sqrt(dx * dx + dz * dz);
    const steps: usize = @intFromFloat(@ceil(long / 1.5) + 1);

    for (0..steps + 1) |i| {
        const s = forms.num(i) / forms.num(steps);
        const bend = @sin(s * std.math.pi) * long * 0.10 * (forms.spot(a[0], b[1], 7) * 2 - 1);

        tread(a[0] + dx * s - dz / @max(long, 1) * bend, a[1] + dz * s + dx / @max(long, 1) * bend, r);
    }
}

pub const Rut = enum { tyre, sled };

pub fn ruts(points: []const [2]f32, kind: Rut) void {
    const wide: f32 = if (kind == .tyre) 1.1 else 0.5;

    for (points[0 .. points.len - 1], 0..) |_, i| {
        const p0 = points[if (i == 0) 0 else i - 1];
        const p1 = points[i];
        const p2 = points[i + 1];
        const p3 = points[@min(i + 2, points.len - 1)];
        const long = std.math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
        const steps: usize = @intFromFloat(@max(1, @round(long / 1.5)));

        for (0..steps + 1) |k| {
            const here = curve(p0, p1, p2, p3, forms.num(k) / forms.num(steps));

            tread(here[0], here[1], wide);
        }
    }
}

fn curve(a: [2]f32, b: [2]f32, c: [2]f32, d: [2]f32, t: f32) [2]f32 {
    var out: [2]f32 = undefined;

    for (0..2) |i| out[i] = 0.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t * t * t);

    return out;
}
