const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const air = @import("air.zig");
const mesh = @import("mesh.zig");
const fx = @import("guidedfx.zig");

const math = shared.math;
const jetfight = shared.jetfight;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const vec = math.vec;

const shapes = shared.jetshapes.all;

pub const Pose = struct {
    kind: usize,
    pos: Vec3,
    basis: Basis,

    pub fn at(p: Pose, x: f32, y: f32, z: f32) Vec3 {
        const k = air.specs[p.kind].scale;

        return p.pos.add(p.basis.x.scale(x * k)).add(p.basis.y.scale(y * k - air.middleOf(p.kind))).add(p.basis.z.scale(z * k));
    }
};

pub fn tip(p: Pose, side: f32) Vec3 {
    const s = shapes[p.kind];

    return p.at(s.tip[0] * side, s.tip[1], s.tip[2]);
}

pub fn rear(p: Pose) Vec3 {
    const s = shapes[p.kind];

    return p.at(0, s.pipe[1], s.pipe[2]);
}

pub fn engines(p: Pose, engine: f32, burn: f32, time: f32, d: f32) void {
    if (d > 6000) return;

    const s = shapes[p.kind];
    const k = air.specs[p.kind].scale;
    const n: usize = if (s.pipe[0] == 0) 1 else 2;
    const back = p.basis.z.neg();
    const close = 1 - shared.terrain.smooth(1250, 2600, d);
    const detail = 1 - shared.terrain.smooth(270, 720, d);

    for (0..n) |i| {
        const side: f32 = if (i == 0) 1 else -1;
        const from = p.at(s.pipe[0] * side, s.pipe[1], s.pipe[2]);
        const r = s.pipe[3] * k;
        const heat = math.clamp01(0.42 * engine + 0.67 * burn);

        if (detail > 0) fx.jetNozzle(from.add(back.scale(r * 0.13)), p.basis.y, p.basis.x, r, heat * detail);

        if (burn > 0.02 and close > 0) {
            const phase = time * 34 + side * 1.71;
            const pulse = @sin(phase);
            const ripple = @sin(phase * 1.67 + 0.85);
            const length = r * (2.1 + 13.5 * burn) * (1 + 0.065 * pulse + 0.043 * ripple);
            const start = from.sub(back.scale(r * 0.14));
            const jet = back.scale(length * 0.5).add(p.basis.y.scale(r * 0.065 * ripple));
            const bright = close * burn * burn;

            fx.put(start.add(jet), r * (0.95 + 0.24 * burn), jet, 0, .{ 1, 0.46, 0.22, 0.62 * bright }, .jet_envelope, 0, 0, 0.86);

            const core = back.scale(length * (0.35 + 0.032 * ripple));
            fx.put(start.add(core), r * 0.82, core, 0, .{ 1, 0.83, 0.66, (0.77 + 0.045 * pulse) * bright * detail }, .jet_core, 0, 0, 0.95);
            fx.light(from.add(back.scale(r * 0.69)), r * 1.9, .{ 1, 0.42, 0.18 }, 0.22 * bright * detail);
        }

        fx.light(from.add(back.scale(r * 0.6)), @max(r * 1.8, d * 0.0018), .{ 1, 0.57, 0.3 }, (0.09 + 0.45 * burn) * (1 - detail) * (1 - shared.terrain.smooth(4200, 6000, d)));
    }
}

pub fn vapour(p: Pose, load: f32, time: f32, d: f32) void {
    const strong = math.clamp01((load - 0.42) / 0.45);

    if (strong <= 0.02 or d > 1500) return;

    const s = shapes[p.kind];
    const k = air.specs[p.kind].scale;
    const reach = (s.tip[0] - s.root) * k;
    const fade = math.clamp01((1500 - d) / 400);
    const beat = @floor(time * 46);

    for (0..2) |side_i| {
        const side: f32 = if (side_i == 0) 1 else -1;

        const inner = p.at(s.root * side, s.wing_y, 0);
        const outer = p.at(s.tip[0] * side, s.tip[1], 0);
        const span = outer.sub(inner).normalize();

        for (0..7) |n| {
            const f = (@as(f32, @floatFromInt(n)) + 0.3) / 7;
            const front = s.lead[0] + (s.lead[1] - s.lead[0]) * f;
            const back = s.trail[0] + (s.trail[1] - s.trail[0]) * f;
            const chord = (front - back) * k;
            const seed: u32 = @bitCast(@as(i32, @intFromFloat(@mod(beat, 100000))) * 13 + @as(i32, @intCast(n * 7 + side_i * 3)));
            const jitter = wobble(seed);
            const rib = inner.lerp(outer, f).add(p.basis.z.scale(front * k));
            const wide = reach / 7;
            const long = chord * (0.75 + 0.4 * strong);
            const thin = 1 - 0.45 * f;

            for (0..3) |layer| {
                const h = @as(f32, @floatFromInt(layer));
                const rise = p.basis.y.scale((0.16 + 0.3 * h) * (1 + 0.3 * k));
                const lean = p.basis.z.scale(-long * 0.62).add(p.basis.y.scale(long * 0.05 * h));

                fx.sheet(rib.sub(p.basis.z.scale(long * (0.5 + 0.06 * h + 0.04 * jitter))).add(rise), lean, span, wide * 2.1, .{ 1, 1, 1 }, strong * fade * thin * (0.4 - 0.08 * h), 0.1);
            }

            if (n < 5) fx.put(rib.sub(p.basis.z.scale(chord * (0.55 + 0.75 * jitter))).add(p.basis.y.scale(0.5)), wide * (1.1 + 0.8 * jitter), .{}, jitter * 6, .{ 1, 1, 1, strong * strong * fade * thin * 0.24 }, @fromBackingInt(@as(u8, @intCast((n + seed % 3) % 4))), 0, 0.3, 0);
        }
    }
}

fn wobble(seed: u32) f32 {
    var h = seed *% 2654435769;

    h ^= h >> 15;
    h *%= 2246822519;
    h ^= h >> 13;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216;
}

pub fn hurt(p: Pose, time: f32, aflame: bool) void {
    const s = shapes[p.kind];
    const count = 9;

    for (0..count) |n| {
        const seed: f32 = @floatFromInt(n);
        const beat = time * 2.6 + seed / count;
        const k = beat - @floor(beat);
        const sway = @sin(seed * 2.4 + @floor(beat) * 1.7);
        const at = p.at(sway * (0.25 + 0.5 * k), s.pipe[1] + 0.45 + 0.35 * k, s.pipe[2] + 1.6 - k * 8.5);
        const heat: f32 = if (aflame) math.clamp01(1.05 - k * 1.5) else 0;
        const ink: f32 = if (aflame) 0.14 else 0.34;

        fx.put(at, 0.32 + 0.85 * k, .{}, seed * 2.1 + time * 1.3, .{ ink, ink, ink, (1 - k) * @min(1, k * 7) * 0.72 }, @fromBackingInt(@as(u8, @intCast(n % 4))), heat, 0.7, 0);
    }
}

pub fn outline(kind: usize, cx: f32, cy: f32, size: f32, thick: f32, ink: rl.Color) void {
    const s = shapes[kind];
    const k = size / @max(s.tip[0], s.nose);
    const half = s.outline;

    for ([_]f32{ 1, -1 }) |side| {
        for (half[0 .. half.len - 1], half[1..]) |a, b| {
            const from: rl.Vector2 = .{ .x = cx + a[0] * k * side, .y = cy - a[1] * k };
            const to: rl.Vector2 = .{ .x = cx + b[0] * k * side, .y = cy - b[1] * k };

            rl.DrawLineEx(from, to, thick * 2, .{ .r = 6, .g = 14, .b = 18, .a = 80 });
            rl.DrawLineEx(from, to, thick, ink);
        }
    }
}
