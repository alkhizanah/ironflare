const std = @import("std");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const palette = @import("palette.zig");
const settings = @import("settings.zig");
const utility = @import("race_utility.zig");

const Vec3 = shared.math.Vec3;
const Builder = mesh.Builder;
const Basis = mesh.Basis;
const Route = shared.maps.api.Route;
const t = shared.terrain;
const layout = shared.maps.desert_roadside;

const metal: u8 = 3;
const wood: u8 = 4;
const plaster: u8 = 1;
const concrete: u8 = 5;
const paint: u8 = 15;
const planks: u8 = 17;
const corrugated: u8 = 19;
const rust: u8 = 27;

const Style = struct { color: palette.Rgb, layer: u8 };

const timber: Style = .{ .color = .{ 108, 76, 50 }, .layer = wood };
const pole_wood: Style = .{ .color = .{ 98, 77, 60 }, .layer = planks };
const post_wood: Style = .{ .color = .{ 122, 102, 81 }, .layer = planks };
const steel: Style = .{ .color = .{ 128, 130, 126 }, .layer = paint };
const dark_steel: Style = .{ .color = .{ 62, 62, 60 }, .layer = metal };
const cast: Style = .{ .color = .{ 146, 142, 134 }, .layer = concrete };
const cast_shade: Style = .{ .color = .{ 118, 113, 104 }, .layer = concrete };
const stone: Style = .{ .color = .{ 176, 168, 152 }, .layer = concrete };
const oxide: Style = .{ .color = .{ 112, 82, 64 }, .layer = rust };

const up: Vec3 = .{ .y = 1 };

fn vec(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn sheeting(noon: palette.Rgb, plain: palette.Rgb) Style {
    return .{ .color = if (shared.maps.forest_race.noon) noon else plain, .layer = corrugated };
}

fn use(b: *Builder, style: Style, k: f32) void {
    var color: palette.Rgb = undefined;

    for (&color, style.color) |*channel, c| channel.* = @intFromFloat(std.math.clamp(@as(f32, @floatFromInt(c)) * k, 0, 255));

    b.style = .{ .color = color, .layer = style.layer };
}

fn varied(p: Vec3, spread: f32) f32 {
    return 1 + (t.fbm(p.x * 0.71 + 3, p.z * 0.67 - 8) - 0.5) * spread;
}

const Frame = struct {
    at: Vec3,
    right: Vec3,
    along: Vec3,
    half: f32,

    fn of(route: *const Route, index: usize) Frame {
        const samples = route.samples;
        const n = samples.len;
        const here = samples[index % n];
        const prev = samples[(index + n - 1) % n];
        const next = samples[(index + 1) % n];
        const along = vec(next.x - prev.x, 0, next.z - prev.z).normalize();

        return .{
            .at = vec(here.x, t.height(here.x, here.z), here.z),
            .right = vec(along.z, 0, -along.x),
            .along = along,
            .half = @min(here.left, here.right),
        };
    }

    fn ground(f: Frame, offset: f32) Vec3 {
        const x = f.at.x + f.right.x * offset;
        const z = f.at.z + f.right.z * offset;

        return vec(x, t.height(x, z), z);
    }

    fn deck(f: Frame, offset: f32, along: f32, y: f32) Vec3 {
        const p = f.at.add(f.right.scale(offset)).add(f.along.scale(along));

        return vec(p.x, f.at.y + y, p.z);
    }

    fn basis(f: Frame) Basis {
        return .{ .x = f.right, .y = up, .z = f.along };
    }
};

fn bar(b: *Builder, from: Vec3, to: Vec3, radius: f32) void {
    const axis = to.sub(from).normalize();
    const lead = if (@abs(axis.y) > 0.9) vec(1, 0, 0) else up;
    const u = axis.cross(lead).normalize();
    const v = axis.cross(u).normalize();
    var ring: [4]Vec3 = undefined;

    for (&ring, [4][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } }) |*p, k| p.* = u.scale(k[0] * radius).add(v.scale(k[1] * radius));

    for (0..4) |i| {
        const j = (i + 1) % 4;
        const out = ring[i].add(ring[j]);
        b.quad(from.add(ring[i]), from.add(ring[j]), to.add(ring[j]), to.add(ring[i]), out);
    }
}

fn stake(b: *Builder, foot: Vec3, height: f32, half: f32, basis: Basis) void {
    const x = basis.x.scale(half);
    const z = basis.z.scale(half);
    const low = foot.sub(up.scale(0.25));
    const high = foot.add(up.scale(height));
    const c = [4]Vec3{ x.neg().sub(z), x.sub(z), x.add(z), x.neg().add(z) };

    for (0..4) |i| {
        const j = (i + 1) % 4;
        b.quad(low.add(c[i]), low.add(c[j]), high.add(c[j]), high.add(c[i]), c[i].add(c[j]));
    }

    b.quad(high.add(c[0]), high.add(c[1]), high.add(c[2]), high.add(c[3]), up);
}

fn strand(b: *Builder, from: Vec3, to: Vec3, half: f32, sag: f32, segments: usize) void {
    const side = vec(to.z - from.z, 0, from.x - to.x).normalize();
    const lift = up.scale(half);
    var prev = from;

    for (1..segments + 1) |s| {
        const k = @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(segments));
        const p = from.add(to.sub(from).scale(k)).sub(up.scale(4 * sag * k * (1 - k)));

        b.quad(prev.sub(lift), p.sub(lift), p.add(lift), prev.add(lift), side);
        b.quad(prev.sub(lift), p.sub(lift), p.add(lift), prev.add(lift), side.neg());
        prev = p;
    }
}

fn conductor(b: *Builder, route: *const Route, from: Vec3, to: Vec3, sag: f32) void {
    const side = vec(to.z - from.z, 0, from.x - to.x).normalize();
    const c = b.style.color;
    var prev = from;
    var prev_half = conductorHalf(route, from);

    for (1..5) |s| {
        const k = @as(f32, @floatFromInt(s)) / 4;
        const p = from.add(to.sub(from).scale(k)).sub(up.scale(4 * sag * k * (1 - k)));
        const half = conductorHalf(route, p);
        const corners = [4]Vec3{ prev.sub(up.scale(prev_half)), p.sub(up.scale(half)), p.add(up.scale(half)), prev.add(up.scale(prev_half)) };

        b.shadedQuad(corners, @splat(side), @splat(c), side);
        b.shadedQuad(corners, @splat(side.neg()), @splat(c), side.neg());
        prev = p;
        prev_half = half;
    }
}

fn clearsRoad(route: *const Route, from: Vec3, to: Vec3, sag: f32) bool {
    for (0..65) |s| {
        const k = @as(f32, @floatFromInt(s)) / 64;
        const p = from.add(to.sub(from).scale(k)).sub(up.scale(4 * sag * k * (1 - k)));

        for (route.samples) |sample| {
            if (vec(sample.x - p.x, 0, sample.z - p.z).length() < sample.left and p.y - t.height(sample.x, sample.z) < 8) return false;
        }
    }

    return true;
}

fn conductorHalf(route: *const Route, p: Vec3) f32 {
    var clear: f32 = 1e9;

    for (route.samples) |sample| clear = @min(clear, vec(sample.x - p.x, 0, sample.z - p.z).length());

    return std.math.lerp(@as(f32, 0.045), 0.13, t.smooth(14, 80, clear));
}

fn cable(b: *Builder, from: Vec3, to: Vec3, half: f32, sag: f32, segments: usize, facing: Vec3) void {
    const lift = up.scale(half);
    var prev = from;

    for (1..segments + 1) |s| {
        const k = @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(segments));
        const p = from.add(to.sub(from).scale(k)).sub(up.scale(4 * sag * k * (1 - k)));

        b.quad(prev.sub(lift), p.sub(lift), p.add(lift), prev.add(lift), facing);
        prev = p;
    }
}

fn post(b: *Builder, foot: Vec3, height: f32, half: f32, inward: Vec3, along: Vec3, capped: bool) void {
    const saved = b.grime;
    b.grime = .{ .floor = foot.y - 0.3, .dark = 0.36, .span = height };
    defer b.grime = saved;

    const x = inward.scale(half);
    const z = along.scale(half);
    const low = foot.sub(up.scale(0.25));
    const high = foot.add(up.scale(height)).add(along.scale((varied(foot, 0.6) - 1) * 0.23));
    const c = [4]Vec3{ x.neg().sub(z), x.sub(z), x.add(z), x.neg().add(z) };

    for (0..3) |i| b.quad(low.add(c[i]), low.add(c[i + 1]), high.add(c[i + 1]), high.add(c[i]), c[i].add(c[i + 1]));

    if (capped or settings.map_detail >= 1) {
        b.style.color = .{ 164, 135, 105 };
        b.quad(high.add(c[0]), high.add(c[1]), high.add(c[2]), high.add(c[3]), up);
    }
}

fn wireFence(b: *Builder, route: *const Route, i: usize, run: layout.Run) void {
    const f = Frame.of(route, i);
    const offset = run.side * (f.half + run.offset);
    const foot = f.ground(offset);
    const lean = varied(foot, 0.5);

    use(b, post_wood, 0.62 + lean * 0.4);

    const inward = f.right.scale(-run.side);

    post(b, foot, 1.22 * lean, 0.085, inward, f.along, false);

    if (i + 5 > run.last) return;

    const g = Frame.of(route, i + 5);
    const next = g.ground(run.side * (g.half + run.offset));

    use(b, dark_steel, 1.1);

    for ([_]f32{ 0.44, 0.74, 1.04 }) |y| {
        const attach = up.scale(y).add(inward.scale(0.079));
        const segments: usize = if (settings.map_detail == 2 or (settings.map_detail == 1 and y > 1)) 2 else 1;
        cable(b, foot.add(attach), next.add(attach), 0.011, 0.065 + 0.045 * y, segments, inward);
    }
}

fn boardFence(b: *Builder, route: *const Route, i: usize, run: layout.Run) void {
    const f = Frame.of(route, i);
    const inward = f.right.scale(-run.side);
    const foot = f.ground(run.side * (f.half + run.offset));
    const k = varied(foot, 0.4);

    use(b, .{ .color = .{ 136, 104, 74 }, .layer = planks }, 0.92 * k);
    post(b, foot, 1.22, 0.07, inward, f.along, true);

    if (i + 2 > run.last) return;

    const g = Frame.of(route, i + 2);
    const next = g.ground(run.side * (g.half + run.offset));

    for ([_]f32{ 0.42, 0.76, 1.08 }, 0..) |y, n| {
        const drop: f32 = if ((i / 2 * 7 + n * 5) % 23 == 3) 0.34 else 0;
        const grain = varied(foot.add(vec(y * 9, 0, 0)), 0.5);
        const timber_face = mixed(.{ 94, 74, 58 }, .{ 161, 141, 115 }, y * 0.83);

        const face = inward.scale(0.085);
        const a = foot.add(face).add(up.scale(y));
        const c = next.add(face).add(up.scale(y - drop));
        const h = up.scale(0.085);
        const low = toned(timber_face, grain * 0.76);
        const high = toned(timber_face, grain * 1.06);
        b.style = .{ .color = high, .layer = wood };
        b.shadedQuad(.{ a.sub(h), c.sub(h), c.add(h), a.add(h) }, @splat(inward), .{ low, low, high, high }, inward);
        if (n == 2 or settings.map_detail >= 1) b.quad(a.add(h), c.add(h), c.add(h).sub(face.scale(0.6)), a.add(h).sub(face.scale(0.6)), up);
        if (settings.map_detail == 2) {
            const pin = a.add(inward.scale(0.012));
            const dx = f.along.scale(0.028);
            const dy = up.scale(0.028);
            use(b, oxide, 0.62);
            b.quad(pin.sub(dx), pin.sub(dy), pin.add(dx), pin.add(dy), inward);
        }
    }
}

pub fn barrier(b: *Builder, route: *const Route, i: usize, side: f32, kind: layout.Barrier) void {
    if (i % 2 != 0) return;

    const f = Frame.of(route, i);
    const g = Frame.of(route, i + 2);
    const inward = f.right.scale(-side);
    const Point = struct { out: f32, y: f32 };
    const profile: [5]Point = switch (kind) {
        .cast => .{ .{ .out = 0, .y = -0.1 }, .{ .out = 0.02, .y = 0.09 }, .{ .out = 0.17, .y = 0.33 }, .{ .out = 0.24, .y = 0.92 }, .{ .out = 0.44, .y = 0.92 } },
        .masonry => .{ .{ .out = 0, .y = -0.1 }, .{ .out = 0.02, .y = 0.34 }, .{ .out = 0.05, .y = 0.68 }, .{ .out = 0, .y = 0.74 }, .{ .out = 0.42, .y = 0.80 } },
    };
    const from = f.ground(side * (f.half + 1.55));
    const to = g.ground(side * (g.half + 1.55));
    const style: Style = switch (kind) {
        .cast => cast,
        .masonry => stone,
    };
    const tone = varied(from, if (kind == .cast) 0.22 else 0.34);
    const n = route.samples.len;
    const rise: f32 = if (layout.guarded(route.samples[(i + n - 2) % n].zone, side)) 1 else 0.16;
    const rise_next: f32 = if (layout.guarded(route.samples[(i + 2) % n].zone, side)) 1 else 0.16;

    for (0..4) |s| {
        const p = profile[s];
        const q = profile[s + 1];
        const band: f32 = switch (s) {
            0 => 0.66,
            1 => 0.88,
            2 => 1.0,
            else => 1.12,
        };

        use(b, style, tone * band);

        const a0 = from.add(f.right.scale(side * p.out)).add(up.scale(p.y * rise));
        const a1 = to.add(g.right.scale(side * p.out)).add(up.scale(p.y * rise_next));
        const c0 = from.add(f.right.scale(side * q.out)).add(up.scale(q.y * rise));
        const c1 = to.add(g.right.scale(side * q.out)).add(up.scale(q.y * rise_next));
        b.quad(a0, a1, c1, c0, if (s == 3) up else inward);
    }

    if (kind == .cast) {
        use(b, cast_shade, 0.55);

        const detail = @import("settings.zig").map_detail;
        // Follow the batter of the wall, including the tapered end pieces.
        // Keep the join flush with the face instead of a floating dark bar.
        const seam = f.along.scale(0.012);
        const bands: usize = if (detail == 0) 1 else if (detail == 1) 2 else 3;
        for (0..bands) |k| {
            const p = profile[3 - bands + k];
            const q = profile[4 - bands + k];
            const lo = from.add(up.scale(p.y * rise)).sub(inward.scale(p.out - 0.006));
            const hi = from.add(up.scale(q.y * rise)).sub(inward.scale(q.out - 0.006));
            b.quad(lo.sub(seam), lo.add(seam), hi.add(seam), hi.sub(seam), inward);
        }
    }

    if (i % 8 == 0) {
        const face: f32 = if (kind == .cast) 0.19 else 0.06;
        const m = from.add(f.along.scale(0.6)).add(f.right.scale(side * (face - 0.03))).add(up.scale(0.7));
        b.style = .{ .color = if (side < 0) .{ 214, 148, 50 } else .{ 224, 222, 208 }, .layer = paint };
        b.quad(m.sub(f.along.scale(0.06)).sub(up.scale(0.07)), m.add(f.along.scale(0.06)).sub(up.scale(0.07)), m.add(f.along.scale(0.06)).add(up.scale(0.07)), m.sub(f.along.scale(0.06)).add(up.scale(0.07)), inward);
    }
}

fn delineator(b: *Builder, route: *const Route, i: usize, side: f32) void {
    const f = Frame.of(route, i);
    const foot = f.ground(side * (f.half + 1.75));
    const lens: palette.Rgb = if (side < 0) .{ 230, 150, 30 } else .{ 236, 227, 195 };
    @import("racehardware.zig").reflector(b, foot, f.along, f.right.scale(-side), false, lens);
}

const Roll = struct {
    state: u32,

    fn next(r: *Roll) f32 {
        r.state ^= r.state << 13;
        r.state ^= r.state >> 17;
        r.state ^= r.state << 5;

        return @as(f32, @floatFromInt(r.state & 0xffff)) / 65535;
    }

    fn range(r: *Roll, lo: f32, hi: f32) f32 {
        return lo + (hi - lo) * r.next();
    }
};

fn sandstone(c: [3]f32, k: f32) palette.Rgb {
    var out: palette.Rgb = undefined;

    for (&out, c) |*channel, v| channel.* = @intFromFloat(std.math.clamp(v * k, 0, 255));

    return out;
}

fn flagstone(b: *Builder, foot: Vec3, toward: Vec3, radius: f32, thick: f32, tilt: f32, comptime corners: usize, roll: *Roll) void {
    const turn = roll.range(0, std.math.tau);
    const lean = roll.range(0, std.math.tau);
    const stretch = roll.range(0.55, 0.85);
    const tone = roll.range(0.82, 1.18);
    const pale = roll.next();
    const crown: [3]f32 = .{ 126 + 40 * pale, 79 + 41 * pale, 57 + 38 * pale };
    const rim: [3]f32 = .{ 102, 59, 40 };
    const under: [3]f32 = .{ 50, 30, 23 };
    var top: [corners]Vec3 = undefined;
    var low: [corners]Vec3 = undefined;
    var light: [corners]palette.Rgb = undefined;
    var centre: Vec3 = .{};

    for (&top, &low, &light, 0..) |*p, *q, *c, k| {
        const a = std.math.tau * (@as(f32, @floatFromInt(k)) + roll.range(-0.3, 0.3)) / corners;
        const wide = radius * roll.range(0.78, 1.18);
        const lx = @cos(a) * wide;
        const lz = @sin(a) * wide * stretch;
        const x = foot.x + lx * @cos(turn) - lz * @sin(turn);
        const z = foot.z + lx * @sin(turn) + lz * @cos(turn);
        const rise = tilt * ((x - foot.x) * @cos(lean) + (z - foot.z) * @sin(lean));
        const ground = t.height(x, z);

        p.* = vec(x, @max(foot.y + thick + rise, ground + 0.03), z);
        q.* = vec(foot.x + (x - foot.x) * 1.04, ground - 0.06, foot.z + (z - foot.z) * 1.04);
        c.* = sandstone(crown, tone * roll.range(0.80, 1.18));
        centre = centre.add(p.*.scale(1.0 / @as(f32, corners)));
    }

    // A low, broken brow above a buried skirt. Keep the original visibility
    // test so the silhouette changes don't add hidden faces on Low.
    const original = top;
    for (&top, 0..) |*p, k| {
        const fracture = 0.5 + 0.5 * @sin(turn * 4.6 + @as(f32, @floatFromInt(k)) * 2.35);
        p.x += (centre.x - p.x) * (0.12 + 0.27 * fracture);
        p.z += (centre.z - p.z) * (0.12 + 0.27 * fracture);
        p.y -= @min((p.y - low[k].y) * 0.28, thick * (0.04 + 0.38 * fracture));
    }
    const facing = top[2].sub(top[0]).cross(top[1].sub(top[0])).normalize();
    const normal = if (facing.y < 0) facing.neg() else facing;

    b.style = .{ .layer = 24 };

    if (settings.map_detail == 2 or (settings.map_detail == 1 and corners == 5)) {
        centre.y += thick * 0.14;
        for (0..corners) |k| {
            const j = (k + 1) % corners;
            b.flatBlend(.{ top[k], top[j], centre }, .{ light[k], light[j], sandstone(crown, tone * 1.05) }, normal);
        }
    } else {
        for (1..corners - 1) |k| b.flatBlend(.{ top[0], top[k], top[k + 1] }, .{ light[0], light[k], light[k + 1] }, normal);
    }

    b.style = .{ .layer = 20 };

    for (0..corners) |k| {
        const j = (k + 1) % corners;
        const out = vec((original[k].x + original[j].x) / 2 - foot.x, 0.15, (original[k].z + original[j].z) / 2 - foot.z).normalize();

        if (original[k].y - low[k].y + original[j].y - low[j].y < 0.24 or (corners == 4 and out.dot(toward) < -0.1)) continue;

        const edge = sandstone(rim, tone * (0.93 + 0.22 * pale));
        b.flatBlend(.{ low[k], low[j], top[j] }, .{ sandstone(under, tone), sandstone(under, tone), edge }, out);
        b.flatBlend(.{ low[k], top[j], top[k] }, .{ sandstone(under, tone), edge, edge }, out);
    }
}

fn flagstones(b: *Builder, route: *const Route, i: usize, side: f32) void {
    const f = Frame.of(route, i);
    const spread = t.smooth(0.42, 0.60, t.fbm(@as(f32, @floatFromInt(i)) * 0.083 + side * 19.3, side * 7.1 + 2.6));
    var roll: Roll = .{ .state = @as(u32, @intCast(i + 3)) *% 2654435761 +% (if (side > 0) @as(u32, 6151) else 90533) };

    for (0..4) |_| _ = roll.next();

    const nearest: f32 = if (layout.guarded(route.samples[i].zone, side)) 2.6 else if (layout.fenced(i, side)) 2.9 else 1.9;
    const count: usize = @intFromFloat((roll.next() * 0.72 + spread * 2.05) * (if (layout.guarded(route.samples[i].zone, side)) @as(f32, 0.55) else 1));
    const toward = f.right.scale(-side * 0.8).sub(f.along).normalize();

    for (0..count) |n| {
        const draw = roll.next();
        const large = n == 0 and draw < 0.20 * spread;
        const radius = if (large) roll.range(1.0, 1.55) else 0.24 + 0.62 * draw * draw;
        const gap = nearest + radius + 5.4 * std.math.pow(f32, roll.next(), 1.7);
        const at = f.ground(side * (f.half + gap)).add(f.along.scale(roll.range(-1.1, 1.1)));
        const foot = vec(at.x, t.height(at.x, at.z), at.z);

        if (t.roadDistance(foot.x, foot.z) < 1.6 + nearest * 0.9 + radius * 0.8 or t.normal(foot.x, foot.z).y < 0.80) continue;
        if (layout.reserved(route, i, side * (f.half + gap), radius)) continue;

        if (large) flagstone(b, foot, toward, radius, roll.range(0.34, 0.62), roll.range(0.16, 0.34), 5, &roll) else flagstone(b, foot, toward, radius, roll.range(0.07, 0.17) + radius * 0.16, roll.range(0, 0.13), 4, &roll);
    }
}

fn poleFoot(route: *const Route, n: usize) Vec3 {
    const index = layout.poleSample(route.samples.len, n);
    const f = Frame.of(route, index);

    return f.ground(layout.poleSide(index) * (f.half + layout.poleOffset(index)));
}

fn utilityPole(b: *Builder, route: *const Route, n: usize) void {
    const count = layout.pole_count;
    const foot = poleFoot(route, n);
    const next = poleFoot(route, (n + 1) % count);
    const prev = poleFoot(route, (n + count - 1) % count);
    const heading = vec(next.x - prev.x, 0, next.z - prev.z).normalize();
    const across = vec(heading.z, 0, -heading.x);
    const basis: Basis = .{ .x = across, .y = up, .z = heading };
    const h = layout.pole_height;
    const tops = [_]f32{ -1.05, 0.42, 1.05 };

    use(b, pole_wood, varied(foot, 0.4));

    utility.pole(b, foot, basis, h, 4);

    use(b, pole_wood, 0.86);
    b.box(foot.add(up.scale(h - 0.7)), basis, vec(1.24, 0.07, 0.06));
    b.box(foot.add(up.scale(h - 1.75)), basis, vec(0.86, 0.06, 0.055));
    use(b, dark_steel, 1);

    for ([_]f32{ -1, 1 }) |s| cable(b, foot.add(across.scale(s * 0.14)).sub(heading.scale(0.07)).add(up.scale(h - 1.5)), foot.add(across.scale(s * 0.82)).sub(heading.scale(0.07)).add(up.scale(h - 0.76)), 0.026, 0, 1, heading.neg());

    for (tops) |x| {
        const pin = foot.add(across.scale(x)).add(up.scale(h - 0.64));
        utility.insulator(b, pin, basis, 0.28, false);
    }

    if (n % 5 == 2) {
        utility.transformer(b, foot.add(across.scale(-0.42)).add(up.scale(h - 2.3)), 1.1, 7);
    }

    const next2 = poleFoot(route, (n + 2) % count);
    const ahead = vec(next2.x - foot.x, 0, next2.z - foot.z).normalize();
    const next_across = vec(ahead.z, 0, -ahead.x);
    const sag = 0.018 * vec(next.x - foot.x, 0, next.z - foot.z).length() + 0.15;

    b.style = .{ .color = .{ 62, 62, 64 }, .layer = metal };

    const here_side = layout.poleSide(layout.poleSample(route.samples.len, n));
    const next_side = layout.poleSide(layout.poleSample(route.samples.len, (n + 1) % count));
    const facing = Frame.of(route, layout.poleSample(route.samples.len, n)).right.scale(-here_side);
    const Wire = struct { x: f32, y: f32, half: f32, sag: f32 };
    const wires = [_]Wire{
        .{ .x = tops[0], .y = h - 0.36, .half = 0.027, .sag = sag },
        .{ .x = tops[1], .y = h - 0.36, .half = 0.027, .sag = sag },
        .{ .x = tops[2], .y = h - 0.36, .half = 0.027, .sag = sag },
        .{ .x = 0.5, .y = h - 1.72, .half = 0.03, .sag = sag * 1.25 },
    };

    for (wires) |wire| {
        const a = foot.add(across.scale(wire.x)).add(up.scale(wire.y));
        const c = next.add(next_across.scale(wire.x)).add(up.scale(wire.y));

        if (here_side == next_side) cable(b, a, c, wire.half, wire.sag, 4 + @as(usize, settings.map_detail), facing) else strand(b, a, c, wire.half, wire.sag, 3);
    }
}

fn lampSide(route: *const Route, i: usize, side: f32) f32 {
    const distance = @as(f32, @floatFromInt(i)) * route.spacing;

    for (shared.ramps.spots(.desert_race)) |spot| {
        if (distance > spot.distance - 40 and distance < spot.distance + 135) return if (spot.lateral > 0) 1 else -1;
    }

    return side;
}

fn streetLamp(b: *Builder, route: *const Route, i: usize, side: f32) void {
    const f = Frame.of(route, i);
    const foot = f.ground(side * (f.half + 2.5));
    const inward = f.right.scale(-side);
    const knee = foot.add(up.scale(8.2));
    const head = knee.add(inward.scale(3.1)).add(up.scale(0.85));

    use(b, steel, 0.72);
    stake(b, foot, 8.2, 0.085, f.basis());
    bar(b, knee.sub(up.scale(0.05)), head, 0.05);
    use(b, steel, 0.6);
    b.box(head.add(inward.scale(0.35)).sub(up.scale(0.02)), .{ .x = inward, .y = up, .z = f.along }, vec(0.46, 0.07, 0.15));
    if (settings.map_detail >= 1) {
        use(b, .{ .color = .{ 186, 187, 165 }, .layer = 10 }, 1);
        b.box(head.add(inward.scale(0.35)).sub(up.scale(0.1)), f.basis(), vec(0.39, 0.022, 0.124));
    }
    if (settings.map_detail == 2) {
        use(b, dark_steel, 1.15);
        bar(b, knee.sub(up.scale(0.85)), knee.add(inward.scale(1.2)).add(up.scale(0.33)), 0.024);
    }
    use(b, cast, 0.9);
    stake(b, foot.sub(up.scale(0.1)), 0.42, 0.24, f.basis());
}

const skyline = [_][2]f32{ .{ -1, 0.31 }, .{ -0.76, 0.36 }, .{ -0.66, 0.7 }, .{ -0.26, 0.67 }, .{ -0.15, 0.36 }, .{ 0.22, 0.33 }, .{ 0.31, 0.57 }, .{ 0.64, 0.59 }, .{ 0.74, 0.37 }, .{ 1, 0.31 } };

fn mixed(a: [3]f32, c: [3]f32, k: f32) [3]f32 {
    return .{ std.math.lerp(a[0], c[0], k), std.math.lerp(a[1], c[1], k), std.math.lerp(a[2], c[2], k) };
}

fn toned(c: [3]f32, k: f32) palette.Rgb {
    var out: palette.Rgb = undefined;

    for (&out, c) |*channel, value| channel.* = @intFromFloat(std.math.clamp(value * k, 0, 255));

    return out;
}

fn skyTone(y: f32, age: f32) palette.Rgb {
    return toned(mixed(.{ 216, 166, 101 }, .{ 95, 134, 143 }, std.math.clamp((y - 0.3) / 0.7, 0, 1)), age);
}

fn billboard(b: *Builder, route: *const Route, sign: layout.Billboard) void {
    const f = Frame.of(route, sign.sample);
    const foot = f.ground(sign.side * (f.half + sign.offset));
    const facing = f.along.neg().add(f.right.scale(-sign.side * 0.34)).normalize();
    const across = vec(facing.z, 0, -facing.x);
    const basis: Basis = .{ .x = across, .y = up, .z = facing };
    const w = sign.half_width;
    const lo = foot.y + 3.1;
    const hi = lo + sign.height;

    use(b, post_wood, 0.87);

    for ([_]f32{ -0.78, 0, 0.78 }) |x| {
        const p = foot.add(across.scale(x * w)).sub(facing.scale(0.42));
        const base = vec(p.x, t.height(p.x, p.z), p.z);
        stake(b, base, hi - base.y - 0.1, 0.13, basis);

        const back = base.sub(facing.scale(2.3));
        bar(b, vec(back.x, t.height(back.x, back.z) - 0.2, back.z), vec(p.x, lo + sign.height * 0.7, p.z), 0.07);
    }

    use(b, timber, 0.9);

    for ([_]f32{ 0.12, 0.5, 0.88 }) |y| {
        const rail = vec(foot.x, lo + sign.height * y, foot.z).sub(facing.scale(0.27));
        const left = rail.sub(across.scale(w));
        const right = rail.add(across.scale(w));

        b.quad(left.sub(up.scale(0.07)), right.sub(up.scale(0.07)), right.add(up.scale(0.07)), left.add(up.scale(0.07)), facing.neg());
        b.quad(left.add(up.scale(0.07)), right.add(up.scale(0.07)), right.add(up.scale(0.07)).add(facing.scale(0.14)), left.add(up.scale(0.07)).add(facing.scale(0.14)), up);
    }

    const At = struct {
        origin: Vec3,
        across: Vec3,

        fn p(s: @This(), x: f32, y: f32) Vec3 {
            return s.origin.add(s.across.scale(x)).add(up.scale(y));
        }
    };
    const face: At = .{ .origin = vec(foot.x, lo, foot.z).sub(facing.scale(0.1)), .across = across };
    const tall = sign.height;

    for (skyline[0 .. skyline.len - 1], skyline[1..], 0..) |p0, p1, c| {
        const x0 = p0[0] * w;
        const x1 = p1[0] * w;

        if (sign.torn and c == 6) {
            use(b, .{ .color = .{ 122, 88, 60 }, .layer = planks }, 0.8);
            b.quad(face.p(x0, 0), face.p(x1, 0), face.p(x1, tall), face.p(x0, tall), facing);
            continue;
        }

        const age0 = varied(foot.add(vec(p0[0] * 11, 0, 0)), 0.74) * 0.95;
        const age1 = varied(foot.add(vec(p1[0] * 11, 0, 0)), 0.74) * 0.95;
        const lit: f32 = if (p1[1] > p0[1] + 0.1) 1.25 else if (p1[1] < p0[1] - 0.1) 0.66 else 1;
        const rock = [3]f32{ @floatFromInt(sign.ridge[0]), @floatFromInt(sign.ridge[1]), @floatFromInt(sign.ridge[2]) };
        const cliff = mixed(rock, .{ 158, 78, 46 }, 0.72);
        const shade = mixed(cliff, .{ 74, 46, 52 }, 0.55);

        b.style = .{ .color = .{ 0, 0, 0 }, .layer = paint };
        b.shadedQuad(.{ face.p(x0, p0[1] * tall), face.p(x1, p1[1] * tall), face.p(x1, tall), face.p(x0, tall) }, @splat(facing), .{ skyTone(p0[1], age0), skyTone(p1[1], age1), skyTone(1, age1), skyTone(1, age0) }, facing);
        b.shadedQuad(.{ face.p(x0, tall * 0.2), face.p(x1, tall * 0.2), face.p(x1, p1[1] * tall), face.p(x0, p0[1] * tall) }, @splat(facing), .{ toned(shade, age0), toned(shade, age1), toned(cliff, age1 * lit), toned(cliff, age0 * lit) }, facing);
        b.shadedQuad(.{ face.p(x0, 0), face.p(x1, 0), face.p(x1, tall * 0.2), face.p(x0, tall * 0.2) }, @splat(facing), .{ toned(.{ 96, 66, 44 }, age0), toned(.{ 96, 66, 44 }, age1), toned(.{ 176, 124, 74 }, age1), toned(.{ 176, 124, 74 }, age0) }, facing);
    }

    const sun = face.p(0.03 * w, 0.56 * tall).add(facing.scale(0.03));
    var disc: [8]Vec3 = undefined;

    for (&disc, 0..) |*p, i| {
        const angle = (@as(f32, @floatFromInt(i)) + 0.5) * std.math.tau / 8;

        p.* = sun.add(across.scale(@cos(angle) * 0.17 * tall)).add(up.scale(@sin(angle) * 0.17 * tall));
    }

    b.style = .{ .color = .{ 226, 176, 92 }, .layer = paint };

    for ([_][4]usize{ .{ 0, 1, 2, 3 }, .{ 0, 3, 4, 7 }, .{ 4, 5, 6, 7 } }) |q| b.quad(disc[q[0]], disc[q[1]], disc[q[2]], disc[q[3]], facing);

    use(b, .{ .color = .{ 74, 66, 58 }, .layer = planks }, 1);

    const back = face.origin.sub(facing.scale(0.04));
    b.quad(back.sub(across.scale(w)), back.add(across.scale(w)), back.add(across.scale(w)).add(up.scale(sign.height)), back.sub(across.scale(w)).add(up.scale(sign.height)), facing.neg());
    use(b, .{ .color = .{ 112, 104, 92 }, .layer = planks }, 1);

    for ([_]f32{ -0.06, sign.height + 0.06 }) |y| b.box(face.p(0, y).add(facing.scale(0.03)), basis, vec(w + 0.1, 0.09, 0.09));

    if (settings.map_detail >= 1) {
        use(b, oxide, 0.8);
        for ([_]f32{ -w, w }) |x| b.box(face.p(x, tall * 0.5).add(facing.scale(0.032)), basis, vec(0.075, tall * 0.5, 0.086));
        for (skyline[1 .. skyline.len - 1], 0..) |point, i| {
            const x = point[0] * w;
            const seam = face.p(x, 0).add(facing.scale(0.013));
            const height = 0.05 + @abs(@sin(x * 9.3)) * 0.24;
            b.flat(seam.sub(across.scale(0.18)), seam.add(across.scale(0.12)), seam.add(up.scale(height)), facing);
            if (settings.map_detail == 2) {
                const pin = face.p(x, tall - 0.095).add(facing.scale(0.02));
                const dx = across.scale(0.043);
                const dy = up.scale(0.043);
                use(b, dark_steel, if (i % 2 == 1) 1.3 else 1.05);
                b.quad(pin.sub(dx), pin.add(dy), pin.add(dx), pin.sub(dy), facing);
                use(b, oxide, 0.8);
            }
        }
    }
    use(b, dark_steel, 1.2);
    b.box(face.p(0, -0.5).add(facing.scale(0.75)), basis, vec(w, 0.03, 0.45));
}

fn pylon(b: *Builder, at: [2]f32, heading: Vec3) void {
    const foot = vec(at[0], t.height(at[0], at[1]), at[1]);
    const across = vec(heading.z, 0, -heading.x);
    const h = layout.pylon_height;
    const levels = [_][2]f32{ .{ -0.4, 3.0 }, .{ h * 0.3, 1.9 }, .{ h * 0.58, 1.05 }, .{ h * 0.8, 0.72 }, .{ h, 0.16 } };

    use(b, steel, 0.87);

    const Ring = struct {
        fn corner(base: Vec3, x: Vec3, z: Vec3, level: [2]f32, k: usize) Vec3 {
            const signs = [4][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } };

            return base.add(x.scale(signs[k][0] * level[1])).add(z.scale(signs[k][1] * level[1])).add(up.scale(level[0]));
        }
    };

    for (0..levels.len - 1) |s| {
        for (0..4) |k| {
            const j = (k + 1) % 4;
            const a = Ring.corner(foot, across, heading, levels[s], k);
            const c = Ring.corner(foot, across, heading, levels[s + 1], k);
            const d = Ring.corner(foot, across, heading, levels[s + 1], j);
            const e = Ring.corner(foot, across, heading, levels[s], j);
            slat(b, a, c, 0.1);
            strand(b, a, d, 0.06, 0, 1);
            if (s % 2 == 0) strand(b, c, d, 0.06, 0, 1);

            if (s == 0) strand(b, e, c, 0.06, 0, 1);
            if (settings.map_detail >= 1 and s > 0) strand(b, e, c, 0.043, 0, 1);
            if (settings.map_detail == 2) {
                const out = a.sub(foot).sub(up.scale(levels[s][0])).normalize();
                const across_joint = d.sub(c).normalize().scale(0.26);
                const joint = a.add(out.scale(0.086));
                use(b, dark_steel, 1.14);
                b.quad(joint.sub(across_joint), joint.add(across_joint), joint.add(across_joint).add(up.scale(0.30)), joint.sub(across_joint).add(up.scale(0.30)), out);
                use(b, steel, 0.87);
            }
        }
    }

    for ([_]f32{ 0.58, 0.72, 0.86 }, [_]f32{ 6.0, 7.4, 5.2 }) |k, reach| {
        const y = h * k;

        for ([_]f32{ -1, 1 }) |s| {
            const tip = foot.add(across.scale(s * reach)).add(up.scale(y + 0.3));
            slat(b, foot.add(up.scale(y)), tip, 0.09);
            strand(b, foot.add(up.scale(y + 1.9)), tip, 0.07, 0, 1);
            use(b, .{ .color = .{ 96, 78, 66 }, .layer = paint }, 1);

            const wide = across.scale(0.09);
            const low = tip.sub(up.scale(1.5));

            for ([_]Vec3{ heading, heading.neg() }) |facing| b.quad(low.sub(wide), low.add(wide), tip.add(wide), tip.sub(wide), facing);

            use(b, steel, 0.87);
        }
    }
}

fn slat(b: *Builder, from: Vec3, to: Vec3, half: f32) void {
    const axis = to.sub(from).normalize();
    const lead = if (@abs(axis.y) > 0.8) vec(0.707, 0, 0.707) else up;
    const side = axis.cross(lead).normalize();
    const w = side.cross(axis).normalize().scale(half);
    const v = side.scale(half);
    const ring = [3]Vec3{ w, v.sub(w.scale(0.6)), v.neg().sub(w.scale(0.6)) };

    for (0..3) |i| {
        const j = (i + 1) % 3;
        b.quad(from.add(ring[i]), from.add(ring[j]), to.add(ring[j]), to.add(ring[i]), ring[i].add(ring[j]));
    }
}

fn powerLine(b: *Builder, route: *const Route, n: usize) void {
    const line = layout.pylons;
    const last = line.len - 1;
    const before = line[if (n == 0) 0 else n - 1];
    const after = line[@min(n + 1, last)];
    const heading = vec(after[0] - before[0], 0, after[1] - before[1]).normalize();

    pylon(b, line[n], heading);

    if (n == last) return;

    const beyond = line[@min(n + 2, last)];
    const next_heading = vec(beyond[0] - line[n][0], 0, beyond[1] - line[n][1]).normalize();
    const here = vec(line[n][0], t.height(line[n][0], line[n][1]), line[n][1]);
    const there = vec(after[0], t.height(after[0], after[1]), after[1]);
    const h = layout.pylon_height;

    b.style = .{ .color = .{ 44, 45, 48 }, .layer = metal };

    for ([_]f32{ 0.58, 0.72, 0.86 }, [_]f32{ 6.0, 7.4, 5.2 }) |k, reach| {
        for ([_]f32{ -1, 1 }) |s| {
            const a = here.add(vec(heading.z, 0, -heading.x).scale(s * reach)).add(up.scale(h * k - 1.2));
            const c = there.add(vec(next_heading.z, 0, -next_heading.x).scale(s * reach)).add(up.scale(h * k - 1.2));

            if (clearsRoad(route, a, c, 1.7)) conductor(b, route, a, c, 1.7);
        }
    }
}

fn overpass(b: *Builder, route: *const Route) void {
    const f = Frame.of(route, layout.overpass.sample);
    const basis = f.basis();
    const span = layout.overpass.half_span;
    const wide = layout.overpass.half_width;
    const top = layout.overpass.deck;
    const steps = 8;

    for (0..steps) |s| {
        const x0 = -span + 2 * span * @as(f32, @floatFromInt(s)) / steps;
        const x1 = x0 + 2 * span / @as(f32, steps);
        const mid = (x0 + x1) * 0.5;
        const half = (x1 - x0) * 0.5;
        const tone = varied(f.deck(mid, 0, 0), 0.3);

        use(b, cast_shade, tone * 0.8);
        b.quad(f.deck(x0, -wide, top - 0.35), f.deck(x1, -wide, top - 0.35), f.deck(x1, wide, top - 0.35), f.deck(x0, wide, top - 0.35), up.neg());

        for ([_]f32{ -1, 1 }) |side| {
            const z = side * wide;
            const out = f.along.scale(side);
            const edge = toned(.{ 163, 157, 142 }, tone);
            const drip = toned(.{ 93, 80, 67 }, tone);
            b.shadedQuad(.{ f.deck(x0, z, top - 0.35), f.deck(x1, z, top - 0.35), f.deck(x1, z, top + 0.18), f.deck(x0, z, top + 0.18) }, @splat(out), .{ drip, drip, edge, edge }, out);
            use(b, cast, tone * 1.08);
            b.box(f.deck(mid, z - side * 0.16, top + 0.6), basis, vec(half - 0.03, 0.42, 0.13));
            use(b, cast_shade, tone * 0.9);

            const g = z * 0.8;
            b.quad(f.deck(x0, g, top - 1.35), f.deck(x1, g, top - 1.35), f.deck(x1, g, top - 0.35), f.deck(x0, g, top - 0.35), out);
            b.quad(f.deck(x0, g, top - 1.35), f.deck(x1, g, top - 1.35), f.deck(x1, g - side * 0.5, top - 1.35), f.deck(x0, g - side * 0.5, top - 1.35), up.neg());
            if (settings.map_detail >= 1) {
                use(b, dark_steel, 0.85);
                const joint = f.deck(x0, g, top - 1.35);
                bar(b, joint, joint.add(up), 0.055);
            }
            if (settings.map_detail == 2) {
                use(b, oxide, 0.78);
                bar(b, f.deck(x0, g, top - 1.34), f.deck(x1, g, top - 1.34), 0.082);
            }
        }
    }

    for ([_]f32{ -1, 1 }) |side| {
        const x = side * layout.overpass.pier;
        use(b, cast, 0.92);
        b.box(f.deck(x, 0, top - 1.72), basis, vec(0.7, 0.38, wide * 0.88));

        for ([_]f32{ -0.6, 0.6 }) |z| {
            const base = f.deck(x, z * wide, 0);
            const low = t.height(base.x, base.z) - 0.4;
            use(b, cast, 0.86 * varied(base, 0.3));
            b.cylinder(vec(base.x, low, base.z), vec(base.x, f.at.y + top - 2.05, base.z), 0.52, 8, false);
        }

        const e = f.deck(side * (span - 1.2), 0, 0);
        const low = @min(t.height(e.x, e.z), f.at.y + top) - 3.5;
        use(b, cast_shade, 0.95);
        b.box(vec(e.x, (low + f.at.y + top) * 0.5, e.z), basis, vec(1.4, (f.at.y + top - low) * 0.5, wide + 0.5));
    }
}

fn conveyor(b: *Builder, route: *const Route) void {
    const c = layout.conveyor;
    const f = Frame.of(route, c.sample);
    const from = f.deck(c.from[0], 0, c.from[1]);
    const to = f.deck(c.to[0], 0, c.to[1]);
    const axis = to.sub(from).normalize();
    const side = f.along;
    const lift = side.cross(axis).normalize();
    const crown = if (lift.y < 0) lift.neg() else lift;
    const bays: usize = 10;
    const span = to.sub(from).scale(1 / @as(f32, @floatFromInt(bays)));
    const w: f32 = 1.05;
    const h: f32 = 1.9;

    for (0..bays) |n| {
        const p = from.add(span.scale(@floatFromInt(n)));
        const q = p.add(span);

        for ([_]f32{ -1, 1 }) |s| {
            const z = side.scale(s * w);
            use(b, oxide, 0.64 + 0.18 * varied(p, 0.9));
            slat(b, p.add(z), q.add(z), 0.1);
            slat(b, p.add(z).add(crown.scale(h)), q.add(z).add(crown.scale(h)), 0.08);
            slat(b, p.add(z), p.add(z).add(crown.scale(h)), 0.06);
            slat(b, if (n % 2 == 0) p.add(z) else q.add(z), (if (n % 2 == 0) q.add(z) else p.add(z)).add(crown.scale(h)), 0.05);
            if (settings.map_detail >= 1) {
                use(b, steel, 0.74);
                slat(b, p.add(z).add(crown.scale(0.25)), q.add(z).add(crown.scale(0.25)), 0.036);
            }
            if (settings.map_detail == 2) {
                use(b, oxide, 0.65);
                const foot = p.add(z).add(side.scale(s * 0.106));
                b.flat(foot, foot.add(crown.scale(0.43)), foot.add(axis.scale(0.45)), side.scale(s));
            }

            if ((n * 5 + @as(usize, if (s > 0) 2 else 0)) % 7 < 4) {
                use(b, sheeting(if ((n * 3 + @as(usize, if (s > 0) 1 else 0)) % 5 == 0) .{ 98, 74, 60 } else .{ 118, 113, 106 }, .{ 142, 122, 104 }), varied(p.add(z.scale(5)), 0.6));
                const inset = side.scale(s * (w + 0.06));
                const y0: f32 = 0.55;
                b.quad(p.add(inset).add(crown.scale(y0)), q.add(inset).add(crown.scale(y0)), q.add(inset).add(crown.scale(h)), p.add(inset).add(crown.scale(h)), side.scale(s));
            }
        }

        use(b, dark_steel, 0.8);
        b.quad(p.sub(side.scale(w)), q.sub(side.scale(w)), q.add(side.scale(w)), p.add(side.scale(w)), crown.neg());
        use(b, sheeting(.{ 112, 105, 97 }, .{ 150, 128, 108 }), varied(p, 0.5));

        for ([_]f32{ -1, 1 }) |s| {
            const eave = side.scale(s * (w + 0.22)).add(crown.scale(h));
            const peak = crown.scale(h + 0.5);
            b.quad(p.add(eave), q.add(eave), q.add(peak), p.add(peak), crown.add(side.scale(s)));
            b.quad(p.add(eave), q.add(eave), q.add(peak), p.add(peak), crown.neg());
        }
    }

    for (c.legs) |x| {
        const k = (x - c.from[0]) / (c.to[0] - c.from[0]);
        const head = from.add(to.sub(from).scale(k));
        var feet: [2]Vec3 = undefined;

        use(b, oxide, 0.8);

        for (&feet, [_]f32{ -1, 1 }) |*foot, s| {
            const p = f.deck(x, s * 2.3, 0);
            foot.* = vec(p.x, t.height(p.x, p.z) - 0.3, p.z);
            slat(b, foot.*, head.add(side.scale(s * w)), 0.14);
        }

        const height = head.y - @min(feet[0].y, feet[1].y);

        for ([_]f32{ 0.02, 0.36, 0.68 }) |u| {
            const a = feet[0].add(head.sub(side.scale(w)).sub(feet[0]).scale(u));
            const e = feet[1].add(head.add(side.scale(w)).sub(feet[1]).scale(u));
            const top = feet[1].add(head.add(side.scale(w)).sub(feet[1]).scale(u + 0.32));

            if (height > 4) slat(b, a, top, 0.06);

            slat(b, a, e, 0.07);
        }

        use(b, cast_shade, 1);

        for (feet) |foot| stake(b, foot.sub(up.scale(0.2)), 0.85, 0.42, f.basis());
    }

    hopper(b, f, c.to[0] - 1.6, to.y - 0.3);
}

fn hopper(b: *Builder, f: Frame, x: f32, top: f32) void {
    const c = f.deck(x, 0, 0);
    const ground = t.height(c.x, c.z);
    const half: f32 = 2.5;
    const waist = ground + (top - ground) * 0.52;
    const throat = ground + (top - ground) * 0.3;
    const signs = [4][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } };
    const at = struct {
        fn p(frame: Frame, center: Vec3, sign: [2]f32, r: f32, y: f32) Vec3 {
            const q = center.add(frame.right.scale(sign[0] * r)).add(frame.along.scale(sign[1] * r));

            return vec(q.x, y, q.z);
        }
    }.p;

    for (0..4) |k| {
        const j = (k + 1) % 4;
        const out = f.right.scale(signs[k][0] + signs[j][0]).add(f.along.scale(signs[k][1] + signs[j][1]));
        use(b, sheeting(if (k == 1) .{ 96, 76, 64 } else .{ 112, 104, 95 }, .{ 134, 104, 82 }), varied(c.add(vec(@floatFromInt(k * 3), 0, 0)), 0.5));
        b.quad(at(f, c, signs[k], half, waist), at(f, c, signs[j], half, waist), at(f, c, signs[j], half, top), at(f, c, signs[k], half, top), out);
        use(b, oxide, 0.8);
        b.quad(at(f, c, signs[k], 0.7, throat), at(f, c, signs[j], 0.7, throat), at(f, c, signs[j], half, waist), at(f, c, signs[k], half, waist), out.sub(up.scale(1.2)));
        slat(b, at(f, c, signs[k], half * 0.96, ground - 0.3), at(f, c, signs[k], half * 0.96, waist), 0.16);
        slat(b, at(f, c, signs[k], half * 0.96, ground), at(f, c, signs[j], half * 0.96, waist), 0.07);
        slat(b, at(f, c, signs[j], half * 0.96, ground), at(f, c, signs[k], half * 0.96, waist), 0.07);
    }

    use(b, sheeting(.{ 104, 97, 89 }, .{ 120, 100, 84 }), 1);
    b.quad(at(f, c, signs[0], half + 0.3, top), at(f, c, signs[1], half + 0.3, top), at(f, c, signs[2], half + 0.3, top + 0.7), at(f, c, signs[3], half + 0.3, top + 0.7), up);
}

fn station(b: *Builder, route: *const Route) void {
    const s = layout.station;
    const f = Frame.of(route, s.sample);
    const basis = f.basis();
    const x = s.side * (f.half + s.offset);
    const base = f.ground(x).y - f.at.y;

    use(b, cast, 0.86);
    b.box(f.deck(x, 0, base - 0.12), basis, vec(5.2, 0.2, 8.6));
    use(b, .{ .color = .{ 206, 199, 184 }, .layer = paint }, 1);
    b.box(f.deck(x - s.side * 1.0, 0, base + 5.0), basis, vec(3.6, 0.42, 6.4));
    use(b, .{ .color = .{ 164, 56, 40 }, .layer = paint }, 1);
    b.box(f.deck(x - s.side * 1.0, 0, base + 4.78), basis, vec(3.63, 0.061, 6.43));
    use(b, steel, 0.9);

    for ([_]f32{ -4.2, 4.2 }) |z| {
        stake(b, f.deck(x - s.side * 1.0, z, base + 0.1), 4.6, 0.14, basis);
        use(b, cast, 1.05);
        b.box(f.deck(x - s.side * 1.0, z * 0.5, base + 0.18), basis, vec(0.55, 0.14, 1.4));
        use(b, .{ .color = .{ 176, 164, 140 }, .layer = paint }, 1);
        b.box(f.deck(x - s.side * 1.0, z * 0.5, base + 1.05), basis, vec(0.32, 0.75, 0.42));
        use(b, .{ .color = .{ 146, 66, 48 }, .layer = paint }, 0.9);
        b.box(f.deck(x - s.side * 1.0, z * 0.5, base + 1.92), basis, vec(0.34, 0.13, 0.44));
        use(b, dark_steel, 0.7);
        b.box(f.deck(x - s.side * 1.0, z * 0.5, base + 1.35), basis, vec(0.335, 0.17, 0.27));
        if (settings.map_detail >= 1) {
            const display = f.deck(x - s.side * 1.343, z * 0.5, base + 1.35);
            const dx = f.along.scale(0.192);
            const dy = up.scale(0.087);
            use(b, .{ .color = .{ 174, 159, 124 }, .layer = 10 }, 1);
            b.quad(display.sub(dx).sub(dy), display.add(dx).sub(dy), display.add(dx).add(dy), display.sub(dx).add(dy), f.right.scale(-s.side));
            use(b, dark_steel, 0.55);
            const hose = f.deck(x - s.side * 1.03, z * 0.5 + 0.42, base + 1.67);
            const loop = hose.add(f.along.scale(0.46)).sub(up.scale(1.21));
            bar(b, hose, loop, 0.031);
            bar(b, loop, hose.sub(up.scale(0.72)), 0.031);
        }
        if (settings.map_detail == 2) {
            use(b, steel, 0.87);
            const neck = f.deck(x - s.side, z, base + 3.7);
            for ([_]f32{ -1.0, 1.0 }) |tilt| bar(b, neck, neck.add(up.scale(0.92)).add(f.right.scale(tilt * 1.15)), 0.055);
        }
        use(b, steel, 0.9);
    }
}

fn shed(b: *Builder, route: *const Route, spec: layout.Shack) void {
    const f = Frame.of(route, spec.sample);
    const p = f.ground(spec.across).add(f.along.scale(spec.along));
    const at = vec(p.x, t.height(p.x, p.z), p.z);
    const basis = f.basis();
    const hx = spec.size[0];
    const h = spec.size[1];
    const hz = spec.size[2];
    const saved = b.grime;
    b.grime = .{ .floor = at.y, .dark = 0.36, .span = h, .ceiling = at.y + h + 0.32 };
    defer b.grime = saved;
    const front: f32 = if (spec.across > 0) -1 else 1;
    const face = f.right.scale(front);
    const lime = !@import("assets.zig").mobile and (!spec.tin or spec.sample == 440);
    const wall: Style = .{ .color = if (lime) .{ 196, 180, 154 } else spec.wall, .layer = if (lime) plaster else if (spec.tin) corrugated else 30 };
    const At = struct {
        o: Vec3,
        x: Vec3,
        z: Vec3,

        fn p3(s: @This(), x: f32, y: f32, z: f32) Vec3 {
            return s.o.add(s.x.scale(x)).add(s.z.scale(z)).add(up.scale(y));
        }
    };
    const g: At = .{ .o = at, .x = face, .z = f.along };
    const drop: f32 = 3.6;
    const slope: f32 = if (spec.tin) h * 0.34 else 0;

    for ([_]f32{ -1, 1 }) |s| {
        use(b, wall, varied(at.add(vec(s * 9, 0, 0)), 0.2));
        b.quad(g.p3(hx, -drop, s * hz), g.p3(-hx, -drop, s * hz), g.p3(-hx, h, s * hz), g.p3(hx, h, s * hz), f.along.scale(s));
        b.quad(g.p3(s * hx, -drop, -hz), g.p3(s * hx, -drop, hz), g.p3(s * hx, h, hz), g.p3(s * hx, h, -hz), face.scale(s));

        if (spec.tin) b.flat(g.p3(hx, h, s * hz), g.p3(-hx, h, s * hz), g.p3(0, h + slope, s * hz), f.along.scale(s));
    }

    if (spec.tin) {
        for ([_]f32{ -1, 1 }) |s| {
            use(b, .{ .color = .{ 138, 118, 102 }, .layer = corrugated }, varied(at.add(vec(0, 0, s * 7)), 0.4));
            const eave = hx + 0.45;
            const low = h - slope * 0.45 / hx;
            b.quad(g.p3(s * eave, low, -hz - 0.4), g.p3(s * eave, low, hz + 0.4), g.p3(0, h + slope, hz + 0.4), g.p3(0, h + slope, -hz - 0.4), face.scale(s * slope).add(up.scale(hx)));
        }
    } else {
        use(b, wall, 0.82);
        b.quad(g.p3(-hx, h - 0.45, -hz), g.p3(hx, h - 0.45, -hz), g.p3(hx, h - 0.45, hz), g.p3(-hx, h - 0.45, hz), up);
        use(b, wall, 1.1);

        for ([_]f32{ -1, 1 }) |s| {
            b.box(g.p3(s * (hx - 0.12), h + 0.06, 0), basis, vec(0.2, 0.1, hz + 0.08));
            b.box(g.p3(0, h + 0.06, s * (hz - 0.12)), basis, vec(hx + 0.08, 0.1, 0.2));
        }

        use(b, pole_wood, 1);

        for (0..5) |n| b.box(g.p3(hx + 0.15, h - 0.75, hz * (-0.8 + 0.4 * @as(f32, @floatFromInt(n)))), basis, vec(0.3, 0.09, 0.09));
    }

    if (lime) {
        for ([_]f32{ -1, 1 }) |s| {
            const out = f.along.scale(s);

            for ([_]f32{ -0.46, 0.44 }) |k| {
                const x = hx * k;
                const z = s * (hz + 0.02);

                b.style = .{ .layer = 10 };
                b.shadedQuad(.{ g.p3(x - 0.55, 1.25, z), g.p3(x + 0.55, 1.25, z), g.p3(x + 0.55, 2.25, z), g.p3(x - 0.55, 2.25, z) }, @splat(out), .{ .{ 39, 40, 38 }, .{ 39, 40, 38 }, .{ 88, 108, 114 }, .{ 88, 108, 114 } }, out);
                use(b, timber, 0.9);
                b.box(g.p3(x, 1.2, s * (hz + 0.06)), basis, vec(0.7, 0.06, 0.1));
                b.box(g.p3(x, 2.31, s * (hz + 0.05)), basis, vec(0.7, 0.07, 0.08));

                for ([_]f32{ -0.58, 0, 0.58 }) |e| b.box(g.p3(x + e, 1.75, s * (hz + 0.04)), basis, vec(0.045, 0.52, 0.05));
            }
        }
    }

    for ([_]f32{ -0.58, 0.62 }) |z| {
        // Spend the original box's hidden faces on a recessed pane,
        // projecting sill and lintel. The frame shades the inset glass.
        const at_z = hz * z;
        const x = hx + 0.123;
        const glass_x = hx + 0.025;
        const glass_low: palette.Rgb = .{ 39, 40, 38 };
        const glass_high: palette.Rgb = .{ 88, 108, 114 };
        b.style = .{ .layer = 10 };
        b.shadedQuad(.{ g.p3(glass_x, 1.2, at_z - 0.62), g.p3(glass_x, 1.2, at_z + 0.62), g.p3(glass_x, 2.3, at_z + 0.62), g.p3(glass_x, 2.3, at_z - 0.62) }, @splat(face), .{ glass_low, glass_low, glass_high, glass_high }, face);
        use(b, timber, 0.93);
        for ([_]f32{ -1, 1 }) |s| {
            const in = at_z + s * 0.62;
            const out = at_z + s * 0.77;
            b.quad(g.p3(x, 1.2, in), g.p3(x, 1.2, out), g.p3(x, 2.3, out), g.p3(x, 2.3, in), face);
            if (settings.map_detail >= 1) b.quad(g.p3(x, 1.2, in), g.p3(glass_x, 1.2, in), g.p3(glass_x, 2.3, in), g.p3(x, 2.3, in), f.along.scale(-s));
        }
        for ([_]f32{ 1.2, 2.3 }, [_]f32{ -1, 1 }) |y, s| {
            use(b, if (s < 0) stone else timber, if (s < 0) 0.9 else 0.84);
            const lip = if (s < 0) x + 0.09 else x;
            b.quad(g.p3(lip, y, at_z - 0.79), g.p3(lip, y, at_z + 0.79), g.p3(lip, y + s * 0.13, at_z + 0.79), g.p3(lip, y + s * 0.13, at_z - 0.79), face);
            b.quad(g.p3(lip, y, at_z - 0.79), g.p3(lip, y, at_z + 0.79), g.p3(hx, y, at_z + 0.79), g.p3(hx, y, at_z - 0.79), up.scale(-s));
        }
        if (settings.map_detail >= 1) {
            use(b, timber, 0.88);
            b.quad(g.p3(x, 1.2, at_z - 0.035), g.p3(x, 1.2, at_z + 0.035), g.p3(x, 2.3, at_z + 0.035), g.p3(x, 2.3, at_z - 0.035), face);
        }
        if (settings.map_detail == 2) {
            use(b, timber, 0.92);
            b.box(g.p3(x, 1.91, at_z), basis, vec(0.026, 0.039, 0.625));
        }
    }

    use(b, .{ .color = .{ 92, 74, 60 }, .layer = planks }, 0.9);
    b.box(g.p3(hx + 0.03, 1.05, 0), basis, vec(0.06, 1.1, 0.55));
    if (settings.map_detail >= 1) {
        use(b, timber, 0.64);
        for ([_]f32{ -0.60, 0.60 }) |z| b.quad(g.p3(hx + 0.12, 0, z - 0.055), g.p3(hx + 0.12, 0, z + 0.055), g.p3(hx + 0.12, 2.19, z + 0.055), g.p3(hx + 0.12, 2.19, z - 0.055), face);
        const path = g.p3(hx + 2.2, 0, 0);
        const rise = @max(0.17, at.y + 0.14 - t.height(path.x, path.z));
        const count: usize = if (@import("assets.zig").mobile) 1 else @intFromFloat(std.math.clamp(@ceil(rise / 0.225), 1, 10));
        const riser = rise / @as(f32, @floatFromInt(count));
        const tread = @min(0.42, 2.2 / @as(f32, @floatFromInt(count)));

        for (0..count) |i| {
            const k: f32 = @floatFromInt(i);
            const top = 0.14 - riser * k;
            const inner = hx + tread * k;
            const outer = inner + tread;
            const low = if (i + 1 == count) @min(top - riser, -drop) else top - riser;

            use(b, stone, 0.86 - 0.025 * k);
            b.quad(g.p3(inner, top, -0.82), g.p3(inner, top, 0.82), g.p3(outer, top, 0.82), g.p3(outer, top, -0.82), up);
            use(b, stone, 0.68 - 0.019 * k);
            b.quad(g.p3(outer, low, -0.82), g.p3(outer, low, 0.82), g.p3(outer, top, 0.82), g.p3(outer, top, -0.82), face);
            for ([_]f32{ -1, 1 }) |side| {
                const z = side * 0.82;

                b.quad(g.p3(inner, -drop, z), g.p3(outer, -drop, z), g.p3(outer, top, z), g.p3(inner, top, z), f.along.scale(side));
            }
        }
    }
    if (settings.map_detail == 2) {
        use(b, oxide, 0.8);
        b.box(g.p3(hx + 0.15, 1.15, -0.37), basis, vec(0.071, 0.042, 0.105));
        use(b, timber, 0.76);
        b.box(g.p3(hx + 2.15, 2.42, 0), basis, vec(0.085, 0.085, hz * 0.9));
    }
    use(b, .{ .color = .{ 146, 126, 106 }, .layer = corrugated }, 0.95);
    b.quad(g.p3(hx, 2.95, -hz * 0.9), g.p3(hx, 2.95, hz * 0.9), g.p3(hx + 2.3, 2.5, hz * 0.9), g.p3(hx + 2.3, 2.5, -hz * 0.9), up);
    b.quad(g.p3(hx, 2.93, -hz * 0.9), g.p3(hx, 2.93, hz * 0.9), g.p3(hx + 2.3, 2.48, hz * 0.9), g.p3(hx + 2.3, 2.48, -hz * 0.9), up.neg());
    use(b, timber, 0.8);

    for ([_]f32{ -0.88, -0.26, 0.88 }) |z| {
        const top = g.p3(hx + 2.2, 2.5, hz * z);
        const foot = vec(top.x, @min(at.y - 0.1, t.height(top.x, top.z)), top.z);

        stake(b, foot, top.y - foot.y, 0.07, basis);
    }
}

fn brushCell(b: *Builder, gx: i32, gz: i32, cell: f32, near: bool) void {
    const jx = t.fbm(@as(f32, @floatFromInt(gx)) * 3.71 + 0.3, @as(f32, @floatFromInt(gz)) * 5.13);
    const jz = t.fbm(@as(f32, @floatFromInt(gx)) * 4.37 - 7, @as(f32, @floatFromInt(gz)) * 3.19 + 2);
    const x = (@as(f32, @floatFromInt(gx)) + 0.5 + (jx - 0.5) * 2.1) * cell;
    const z = (@as(f32, @floatFromInt(gz)) + 0.5 + (jz - 0.5) * 2.1) * cell;
    const gap = t.roadDistance(x, z) - 7;

    if (near != (gap < 58) or gap < 36 or gap > 84) return;

    const cover = t.smooth(0.30, 0.62, t.fbm(x * 0.052 + 40, z * 0.049 - 13));

    if (t.fbm(x * 1.9, z * 1.7) > 0.30 + 0.38 * cover or t.normal(x, z).y < 0.70) return;

    const size = (if (near) @as(f32, 1.0) else 1.75) * (0.72 + 0.62 * jz);
    const tall = size * (0.40 + 0.2 * jx);
    const center = vec(x, t.height(x, z), z);
    const warm = t.fbm(x * 0.11 + 9, z * 0.13);
    const tone = 0.86 + 0.3 * jx;
    const crown = [3]f32{ 104 + 39 * warm, 115 + 15 * warm, 96 - 11 * warm };
    var low: palette.Rgb = undefined;
    var high: palette.Rgb = undefined;

    for (&low, &high, crown) |*l, *h, c| {
        l.* = @intFromFloat(c * tone * 0.6);
        h.* = @intFromFloat(c * tone);
    }

    const turn = jx * 9;
    var rim: [4]Vec3 = undefined;
    var facing: [4]Vec3 = undefined;
    var peak: [2]Vec3 = undefined;

    for (&rim, &facing, 0..) |*p, *n, k| {
        const a = turn + @as(f32, @floatFromInt(k)) * std.math.tau / 4.0;
        const r = size * (0.86 + 0.3 * @sin(a * 3 + jz * 20)) * (if (k % 2 == 0) @as(f32, 1.15) else 0.85);
        const px = x + @cos(a) * r;
        const pz = z + @sin(a) * r;
        p.* = vec(px, t.height(px, pz) - 0.08, pz);
        n.* = vec(@cos(a), 0.9, @sin(a)).normalize();

        if (k % 2 == 0) peak[k / 2] = vec(x + (px - x) * 0.5, center.y + tall * (if (k == 0) @as(f32, 1) else 0.82), z + (pz - z) * 0.5);
    }

    b.style = .{ .color = high, .layer = 32 };

    for ([_][3]usize{ .{ 0, 0, 1 }, .{ 1, 1, 2 }, .{ 2, 1, 3 }, .{ 3, 0, 0 } }) |c| b.smoothTri(.{ rim[c[0]], peak[c[1]], rim[c[2]] }, .{ facing[c[0]], up, facing[c[2]] }, .{ low, high, low });

    for ([_]usize{ 1, 3 }) |k| b.smoothTri(.{ rim[k], peak[0], peak[1] }, .{ facing[k], up, up }, .{ low, high, high });
}

fn scrubland(b: *Builder, x0: f32, z0: f32, x1: f32, z1: f32) void {
    for ([_]f32{ 7.7, 15.4 }, [_]bool{ true, false }) |cell, near| {
        var gx: i32 = @intFromFloat(@floor(x0 / cell));
        const ex: i32 = @intFromFloat(@floor(x1 / cell));
        const ez: i32 = @intFromFloat(@floor(z1 / cell));

        while (gx < ex) : (gx += 1) {
            var gz: i32 = @intFromFloat(@floor(z0 / cell));
            while (gz < ez) : (gz += 1) brushCell(b, gx, gz, cell, near);
        }
    }
}

fn inside(p: Vec3, x0: f32, z0: f32, x1: f32, z1: f32) bool {
    return p.x >= x0 and p.x < x1 and p.z >= z0 and p.z < z1;
}

pub fn build(b: *Builder, route: *const Route, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const n = route.samples.len;

    for (route.samples, 0..) |sample, i| {
        if (!inside(vec(sample.x, 0, sample.z), x0, z0, x1, z1)) continue;

        for (layout.fences) |run| {
            const step: usize = if (run.kind == .wire) 5 else 2;

            if (i < run.first or i > run.last or (i - run.first) % step != 0) continue;

            switch (run.kind) {
                .wire => wireFence(b, route, i, run),
                .board => boardFence(b, route, i, run),
            }
        }

        for (layout.lamps) |run| {
            if (i >= run.first and i <= run.last and (i - run.first) % run.every == 0) streetLamp(b, route, i, lampSide(route, i, run.side));
        }

        for ([_]f32{ -1, 1 }) |side| {
            if (i % 5 == 0 and !layout.guarded(sample.zone, side)) delineator(b, route, i, side);
            flagstones(b, route, i, side);
        }

        for (layout.billboards) |sign| {
            if (sign.sample == i) billboard(b, route, sign);
        }

        if (i == layout.overpass.sample) overpass(b, route);

        if (i == layout.conveyor.sample) conveyor(b, route);

        if (i == layout.station.sample) station(b, route);
    }

    for (0..layout.pole_count) |k| {
        const spot = route.samples[layout.poleSample(n, k)];
        if (inside(vec(spot.x, 0, spot.z), x0, z0, x1, z1)) utilityPole(b, route, k);
    }

    for (layout.pylons, 0..) |spot, k| {
        if (inside(vec(spot[0], 0, spot[1]), x0, z0, x1, z1)) powerLine(b, route, k);
    }

    for (layout.shacks) |spec| {
        const spot = route.samples[spec.sample];
        if (inside(vec(spot.x, 0, spot.z), x0, z0, x1, z1)) shed(b, route, spec);
    }

    for (route.samples) |sample| {
        if (!inside(vec(sample.x, 0, sample.z), x0, z0, x1, z1)) continue;

        scrubland(b, x0, z0, x1, z1);
        break;
    }

    b.style = .{};
}
