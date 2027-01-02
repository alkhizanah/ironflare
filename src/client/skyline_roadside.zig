const shared = @import("shared");
const mesh = @import("mesh.zig");
const mobile = @import("assets.zig").mobile;
const Route = shared.maps.api.Route;
const V = shared.math.Vec3;
const v = shared.math.vec;
const up = shared.math.up;
const Rgb = @import("palette.zig").Rgb;
const B = mesh.Builder;

const lamp = 30;
const metal = 3;
const paint = 15;
const concrete = 5;
const glass = 10;
const panel = 16;
const both = [_]f32{ -1, 1 };
const ink: Rgb = .{ 27, 32, 49 };
const steel: Rgb = .{ 79, 96, 119 };
const ice: Rgb = .{ 108, 232, 255 };
const pearl: Rgb = .{ 216, 238, 249 };
const amber: Rgb = .{ 255, 184, 89 };
const copper: Rgb = .{ 193, 92, 43 };

fn f(i: usize) f32 {
    return @floatFromInt(i);
}

const Tile = struct {
    x0: f32,
    z0: f32,
    x1: f32,
    z1: f32,

    fn owns(t: Tile, x: f32, z: f32) bool {
        return x >= t.x0 and x < t.x1 and z >= t.z0 and z < t.z1;
    }
};

fn shade(b: *B, layer: u8, pts: [4]V, n: V, lower: Rgb, upper: Rgb) void {
    b.style = .{ .layer = layer };
    b.shadedQuad(pts, @splat(n), .{ lower, lower, upper, upper }, n);
}

fn face(b: *B, layer: u8, color: Rgb, pts: [4]V, n: V) void {
    b.style = .{ .layer = layer, .color = color };
    b.quad(pts[0], pts[1], pts[2], pts[3], n);
}

const Site = struct {
    b: *B,
    at: V,
    right: V,
    along: V,

    fn on(b: *B, route: *const Route, i: usize) Site {
        const samples = route.samples;
        const prev = samples[(i + samples.len - 1) % samples.len];
        const next = samples[(i + 1) % samples.len];
        const along = v(next.x - prev.x, 0, next.z - prev.z).normalize();
        return .{ .b = b, .at = v(samples[i].x, 3, samples[i].z), .right = up.cross(along), .along = along };
    }

    fn p(s: Site, x: f32, y: f32, z: f32) V {
        return s.at.add(s.right.scale(x)).add(up.scale(y)).add(s.along.scale(z));
    }

    fn box(s: Site, layer: u8, rgb: Rgb, x: f32, y: f32, z: f32, w: f32, h: f32, d: f32) void {
        s.b.style = .{ .layer = layer, .color = rgb };
        s.b.box(s.p(x, y, z), .{ .x = s.right, .y = up, .z = s.along }, v(w, h, d).scale(0.5));
    }

    fn front(s: Site, layer: u8, rgb: Rgb, x: f32, y: f32, z: f32, w: f32, h: f32) void {
        const a = s.p(x - w * 0.5, y - h * 0.5, z);
        const c = a.add(s.right.scale(w));
        face(s.b, layer, rgb, .{ a, c, c.add(up.scale(h)), a.add(up.scale(h)) }, s.along.neg());
    }

    fn flank(s: Site, layer: u8, low: Rgb, high: Rgb, x: f32, y: f32, z: f32, h: f32, d: f32) void {
        const a = s.p(x, y - h * 0.5, z - d * 0.5);
        const c = a.add(s.along.scale(d));
        shade(s.b, layer, .{ a, c, c.add(up.scale(h)), a.add(up.scale(h)) }, if (x > 0) s.right.neg() else s.right, low, high);
    }

    fn stroke(s: Site, layer: u8, col: Rgb, x: f32, y: f32, x1: f32, y1: f32, z: f32, w: f32) void {
        const a = s.p(x, y, z);
        const c = s.p(x1, y1, z);
        const offset = c.sub(a).cross(s.along).normalize().scale(w * 0.5);
        face(s.b, layer, col, .{ a.sub(offset), c.sub(offset), c.add(offset), a.add(offset) }, s.along.neg());
    }
};

fn beam(b: *B, a: V, c: V, axis: V, width: f32, depth: f32, color: Rgb) void {
    const d = c.sub(a);
    const along = d.normalize();
    const n = along.cross(axis).normalize();
    b.style = .{ .color = color, .layer = paint };
    b.box(a.lerp(c, 0.5), .{ .x = n, .y = along, .z = n.cross(along) }, v(width, d.length(), depth).scale(0.5));
}

fn verge(a: Site, c: Site, side: f32, marker: bool, water: bool, roof: bool) void {
    const inward = a.right.scale(-side);
    const base = a.p(side * 10.13, -0.05, 0);
    const end = c.p(side * 10.13, -0.05, 0);
    const crown = a.p(side * 10.30, 0.71, 0);
    const next = c.p(side * 10.30, 0.71, 0);
    const upper: Rgb = if (roof) .{ 161, 119, 83 } else .{ 131, 144, 163 };
    shade(a.b, concrete, .{ base, end, next, crown }, inward, .{ 42, 46, 61 }, upper);
    const rear = a.p(side * 10.68, 0.71, 0);
    const back = c.p(side * 10.68, 0.71, 0);
    face(a.b, paint, if (roof) .{ 93, 68, 56 } else steel, .{ crown, next, back, rear }, up);
    if (!mobile or water) {
        face(a.b, metal, ink, .{ rear, back, back.sub(up.scale(0.77)), rear.sub(up.scale(0.77)) }, inward.neg());
    }
    if (water or roof or !mobile) {
        const a0 = a.p(side * 10.215, 0.49, 0);
        const c0 = c.p(side * 10.215, 0.49, 0);
        const rise = up.scale(0.092);
        face(a.b, if (water) lamp else metal, if (water) .{ 52, 148, 184 } else ink, .{ a0, c0, c0.add(rise), a0.add(rise) }, inward);
    }
    if (!marker) return;
    const low = a.p(side * 10.185, 0.47, 0.04);
    const far = low.add(a.along.scale(if (roof) 1.42 else 0.58));
    face(a.b, lamp, if (water) ice else pearl, .{ low, far, far.add(up.scale(0.14)), low.add(up.scale(0.14)) }, inward);
    if (!mobile) {
        a.box(metal, ink, side * 10.46, 0.725, 0, 0.4, 0.046, 0.085);
        a.front(lamp, if (side > 0) amber else pearl, side * 10.455, 0.74, -0.048, 0.22, 0.06);
    }
}

const Section = struct { x: f32, y: f32, color: Rgb };
const cross_section = [_]Section{
    .{ .x = 11.76, .y = -0.12, .color = .{ 44, 36, 41 } },
    .{ .x = 11.76, .y = 1.34, .color = .{ 109, 75, 61 } },
    .{ .x = 11.76, .y = 4.3, .color = .{ 174, 119, 79 } },
    .{ .x = 11.687, .y = 4.8248, .color = .{ 165, 109, 70 } },
    .{ .x = 11.4941, .y = 5.3585, .color = .{ 156, 99, 60 } },
    .{ .x = 11.22, .y = 5.88, .color = .{ 147, 89, 51 } },
    .{ .x = 10.873, .y = 6.3956, .color = .{ 133, 80, 49 } },
    .{ .x = 10.4448, .y = 6.8989, .color = .{ 120, 72, 46 } },
    .{ .x = 9.95, .y = 7.35, .color = .{ 106, 63, 44 } },
    .{ .x = 9.4093, .y = 7.7396, .color = .{ 132, 78, 47 } },
    .{ .x = 8.8019, .y = 8.077, .color = .{ 158, 93, 51 } },
    .{ .x = 8.08, .y = 8.35, .color = .{ 184, 108, 54 } },
    .{ .x = 7.2741, .y = 8.543, .color = .{ 174, 101, 51 } },
    .{ .x = 6.3537, .y = 8.6715, .color = .{ 163, 95, 49 } },
    .{ .x = 5.18, .y = 8.77, .color = .{ 153, 88, 46 } },
    .{ .x = 3.6533, .y = 8.8511, .color = .{ 120, 72, 45 } },
    .{ .x = 1.8733, .y = 8.9022, .color = .{ 87, 57, 45 } },
    .{ .x = 0, .y = 8.92, .color = .{ 54, 41, 44 } },
};

fn knot(i: usize, fine: bool) usize {
    return if (fine or i < 2) i else 2 + (i - 2) * 3;
}

fn profile(s: Site, i: usize, sign: f32, depth: f32, inset: f32) V {
    const xy = cross_section[i];
    return s.p(sign * xy.x * (1 - inset / 11.76), xy.y * (1 - inset / 8.92), depth);
}

fn wallNormal(s: Site, i: usize, sign: f32) V {
    const a = profile(s, i -| 1, sign, 0, 0);
    const c = profile(s, @min(i + 1, cross_section.len - 1), sign, 0, 0);
    if (i == cross_section.len - 1) return up.neg();
    return c.sub(a).cross(s.along).normalize().scale(-sign);
}

fn rib(s: Site, sign: f32, depth: f32, portal: bool) void {
    const reach: f32 = if (portal) 1.28 else 0.39;
    const inset: f32 = if (portal) 0.46 else 0.28;
    const outer: f32 = if (portal) -1.35 else -0.01;
    const a = depth - reach;
    const c = depth + reach;
    const fine = portal;
    const surface: u8 = if (portal) concrete else paint;
    for (0..if (fine) cross_section.len - 1 else @as(usize, 7)) |i| {
        const k = knot(i, fine);
        const next = knot(i + 1, fine);
        const p = profile(s, k, sign, a, inset);
        const q = profile(s, next, sign, a, inset);
        const r = profile(s, next, sign, c, inset);
        const t = profile(s, k, sign, c, inset);
        const normal = q.sub(p).cross(s.along).normalize().scale(-sign);
        const frame: Rgb = if (portal) .{ 136, 146, 167 } else .{ 83, 61, 55 };
        const inner: Rgb = if (portal) .{ 41, 46, 69 } else .{ 73, 53, 47 };
        face(s.b, surface, frame, .{ p, q, profile(s, next, sign, a, outer), profile(s, k, sign, a, outer) }, s.along.neg());
        const lo = wallNormal(s, k, sign);
        const hi = wallNormal(s, next, sign);
        s.b.style = .{ .layer = metal };
        s.b.shadedQuad(.{ p, q, r, t }, .{ lo, hi, hi, lo }, @splat(inner), normal);
        if (portal or !mobile) face(s.b, surface, frame, .{ t, r, profile(s, next, sign, c, outer), profile(s, k, sign, c, outer) }, s.along);
        if (portal) {
            for (both) |edge| {
                const z = depth + edge * (reach + 0.025);
                face(s.b, lamp, amber, .{ profile(s, k, sign, z, 0.08), profile(s, next, sign, z, 0.08), profile(s, next, sign, z, -0.105), profile(s, k, sign, z, -0.105) }, s.along.scale(edge));
            }
            face(s.b, concrete, steel, .{ profile(s, k, sign, a, outer), profile(s, next, sign, a, outer), profile(s, next, sign, c, outer), profile(s, k, sign, c, outer) }, normal.neg());
        }
    }
}

fn lining(s: Site, bays: usize) void {
    const end = f(bays) * 9 - 4.5;
    for (both) |sign| {
        for (0..cross_section.len - 1) |k| {
            const next = k + 1;
            const pts = [4]V{ profile(s, k, sign, -4.5, 0), profile(s, k, sign, end, 0), profile(s, next, sign, end, 0), profile(s, next, sign, -4.5, 0) };
            const lo = wallNormal(s, k, sign);
            const hi = wallNormal(s, next, sign);
            const lower = cross_section[k].color;
            const upper = cross_section[next].color;
            s.b.style = .{ .layer = if (k == 1) panel else concrete };
            s.b.shadedQuad(pts, .{ lo, lo, hi, hi }, .{ lower, lower, upper, upper }, lo);
            s.b.style = .{ .layer = concrete };
            s.b.shadedQuad(pts, .{ lo.neg(), lo.neg(), hi.neg(), hi.neg() }, @splat(steel), lo.neg());
        }
    }
}

fn vault(s: Site, bay: usize) void {
    for (both) |sign| {
        rib(s, sign, -4.5, bay == 0);
        if (bay == 19) rib(s, sign, 4.5, true);
        s.flank(metal, ink, .{ 99, 68, 54 }, sign * 11.69, 1.46, 0, 0.32, 8.96);
        s.flank(lamp, .{ 218, 98, 35 }, amber, sign * 11.65, 1.56, 0, 0.073, 8.93);
        s.flank(paint, .{ 69, 45, 40 }, .{ 106, 72, 55 }, sign * 11.705, 4.05, 0, 0.41, 8.94);
        if (!mobile) {
            for (0..3) |i| s.flank(metal, ink, .{ 84, 59, 54 }, sign * 11.71, 2.74, (f(i) - 1) * 2.32, 2.16, 0.043);
            for (0..3) |i| s.flank(metal, ink, .{ 115, 83, 58 }, sign * 11.675, 3.94 + f(i) * 0.116, 0, 0.062, 8.86);
        }
        const light_x = sign * 6.4;
        s.box(metal, .{ 79, 51, 44 }, light_x, 8.4, 0, 0.82, 0.33, 5.92);
        const a = s.p(light_x - 0.263, 8.22, -2.75);
        const c = a.add(s.right.scale(0.526));
        const span = s.along.scale(5.5);
        face(s.b, lamp, .{ 255, 201, 122 }, .{ a, c, c.add(span), a.add(span) }, up.neg());
        if (!mobile) {
            s.box(paint, .{ 66, 50, 44 }, sign * 2.14, 8.68, 0, 0.31, 0.32, 9);
            s.flank(lamp, copper, amber, sign * 6.825, 8.35, 0, 0.094, 5.44);
        }
        if (bay % 4 == 2) {
            s.box(paint, ink, sign * 11.58, 1.8, -0.58, 0.32, 3.56, 2.26);
            s.flank(metal, .{ 28, 46, 61 }, .{ 59, 99, 108 }, sign * 11.40, 1.69, -0.58, 3.23, 1.94);
            s.flank(lamp, ice, pearl, sign * 11.38, 3.41, -0.58, 0.11, 1.77);
            s.flank(paint, pearl, pearl, sign * 11.37, 1.67, 0.04, 0.15, 0.34);
        }
    }
}

fn blade(s: Site, a: V, c: V, w: f32, taper: f32, d: f32) void {
    const axis = c.sub(a).normalize();
    const wide = axis.cross(s.along).normalize();
    const deep = wide.cross(axis);
    const outline = [_][2]f32{ .{ -0.67, -1 }, .{ 0.67, -1 }, .{ 1, -0.53 }, .{ 1, 0.53 }, .{ 0.67, 1 }, .{ -0.67, 1 }, .{ -1, 0.53 }, .{ -1, -0.53 } };
    const tones = [_]Rgb{ .{ 179, 198, 211 }, .{ 208, 221, 224 }, .{ 119, 140, 169 }, .{ 93, 118, 143 }, .{ 154, 171, 194 }, .{ 192, 199, 214 }, .{ 85, 113, 127 }, .{ 158, 178, 195 } };
    for (outline, 0..) |k, i| {
        const m = outline[(i + 1) % outline.len];
        const lo = wide.scale(k[0] * w).add(deep.scale(k[1] * d));
        const hi = wide.scale(m[0] * w).add(deep.scale(m[1] * d));
        const p = a.add(lo);
        const q = a.add(hi);
        const r = c.add(hi.scale(taper));
        const t = c.add(lo.scale(taper));
        shade(s.b, paint, .{ p, q, r, t }, lo.add(hi).normalize(), if (i == 0 or i == 4) steel else .{ 81, 105, 129 }, tones[i]);
        s.b.style = .{ .layer = paint };
        s.b.flatBlend(.{ r, t, c }, @splat(tones[i]), axis);
        if (i == 0 or i == 4) {
            const lift = deep.scale(if (i == 0) -0.027 else 0.027);
            const n = lift.normalize();
            face(s.b, metal, ink, .{ p.lerp(q, 0.36).add(lift), p.lerp(q, 0.64).add(lift), t.lerp(r, 0.64).add(lift), t.lerp(r, 0.36).add(lift) }, n);
            const pad = lift.scale(2.2);
            shade(s.b, lamp, .{ p.lerp(q, 0.445).add(pad), p.lerp(q, 0.555).add(pad), t.lerp(r, 0.555).add(pad), t.lerp(r, 0.445).add(pad) }, n, .{ 31, 116, 145 }, ice);
        }
    }
}

fn spanBridge(s: Site, tile: Tile) void {
    const base = s.p(14.4, -0.38, -4);
    const tip = s.p(-8.6, 70, 13);
    if (tile.owns(s.at.x, s.at.z)) {
        blade(s, base, tip, 2.84, 0.255, 3.8);
        blade(s, s.p(-13.65, -0.5, -13), base.lerp(tip, 0.435), 2.24, 0.68, 2.9);
        for (both) |side| {
            const z: f32 = if (side > 0) -4 else -13;
            const x: f32 = if (side > 0) 14.4 else -13.65;
            s.box(concrete, steel, x, 0.58, z, 6.05, 1.82, 9.7);
            s.box(metal, ink, x, 1.56, z, 5.94, 0.22, 9.36);
            s.box(paint, .{ 144, 174, 189 }, x, 1.88, z, 5.68, 0.41, 9.18);
        }
        s.b.style = .{ .color = .{ 255, 78, 58 }, .layer = lamp };
        s.b.cylinder(tip, tip.add(up.scale(0.63)), 0.245, 6, true);
    }
    for (both) |direction| {
        for (0..10) |i| {
            const fraction = f(i) / 9.0;
            const saddle = base.lerp(tip, 0.406 + 0.535 * fraction);
            const socket = s.p(12.16, 0.87, direction * (22 + fraction * 96));
            s.b.style = .{ .color = if (i % 3 == 0) .{ 255, 96, 51 } else .{ 96, 152, 235 }, .layer = lamp };
            const pieces = 1 + i / 3;
            for (0..pieces) |j| {
                const middle = socket.lerp(saddle, (f(j) + 0.5) / f(pieces));
                if (!tile.owns(middle.x, middle.z)) continue;
                const a = socket.lerp(saddle, f(j) / f(pieces));
                const c = socket.lerp(saddle, f(j + 1) / f(pieces));
                s.b.cylinder(a, c, 0.118, if (mobile) 3 else 5, false);
            }
            if (!tile.owns(socket.x, socket.z)) continue;
            s.box(concrete, steel, 12.16, 0.49, direction * (22 + fraction * 96), 1.44, 1.1, 2.82);
            s.b.style = .{ .color = ink, .layer = metal };
            s.b.cylinder(socket, socket.lerp(saddle, 0.042), 0.233, if (mobile) 4 else 7, false);
            if (!mobile) {
                s.b.style = .{ .layer = lamp, .color = ice };
                s.b.cylinder(socket.lerp(saddle, 0.041), socket.lerp(saddle, 0.046), 0.235, 7, false);
            }
        }
    }
}

fn gate(s: Site) void {
    for (both) |side| {
        s.box(concrete, steel, side * 12.3, 0.59, 0, 2.12, 1.55, 3.06);
        beam(s.b, s.p(side * 12.3, 1.28, 0), s.p(side * 10.99, 8.95, 0), s.along, 0.86, 1.62, .{ 96, 118, 147 });
        beam(s.b, s.p(side * 12.3, 2.69, 0), s.p(side * 8.5, 6.9, 0), s.along, 0.39, 0.86, steel);
        s.stroke(lamp, ice, side * 12.29, 1.4, side * 11.1, 8.32, -0.83, 0.133);
        s.box(metal, ink, side * 9.52, 7.72, 0, 3.06, 1.7, 1.32);
        for (0..3) |j| {
            const x = (8.25 + f(j) * 0.86) * side;
            s.stroke(lamp, ice, x, 7.68, x + 0.48 * side, 8.23, -0.681, 0.18);
            s.stroke(lamp, ice, x, 7.68, x + 0.48 * side, 7.13, -0.681, 0.18);
        }
    }
    s.box(metal, .{ 41, 52, 67 }, 0, 6.85, 0, 22.2, 0.24, 1.55);
    s.box(paint, .{ 122, 147, 166 }, 0, 8.83, 0, 22.6, 0.3, 1.7);
    for (0..16) |i| {
        const x = -10.9 + f(i) * 1.3625;
        const y: f32 = if (i % 2 == 0) 6.93 else 8.73;
        beam(s.b, s.p(x, y, 0.59), s.p(x + 1.3625, 15.66 - y, 0.59), s.along, 0.148, 0.18, steel);
    }
    s.box(paint, ink, 0, 7.79, -0.29, 7.68, 1.88, 1.16);
    s.front(metal, .{ 13, 19, 31 }, 0, 7.8, -0.88, 7.39, 1.58);
    for (0..5) |j| {
        const x = (f(j) - 2) * 1.37;
        s.box(paint, .{ 59, 72, 88 }, x, 7.8, -0.929, 1.06, 1.16, 0.16);
        s.front(metal, ink, x, 7.8, -1.016, 0.91, 1.02);
        for (0..3) |k| s.front(lamp, if (k == 1) pearl else ice, x, 7.53 + f(k) * 0.27, -1.035, 0.69, 0.165);
    }
    s.front(lamp, ice, 0, 6.87, -0.798, 21.6, 0.069);
}

fn boulevard(s: Site, side: f32, color: Rgb) void {
    const foot = s.p(side * 11.38, -0.05, 0);
    const elbow = s.p(side * 11.38, 7.05, 0);
    const tip = s.p(side * 8.47, 8.12, 0);
    s.b.style = .{ .color = steel, .layer = metal };
    s.b.cylinder(foot, elbow, 0.105, if (mobile) 4 else 6, false);
    beam(s.b, elbow, tip, s.along, 0.187, 0.234, steel);
    if (!mobile) s.box(paint, ink, side * 11.38, 0.6, 0, 0.36, 1.29, 0.36);
    s.box(metal, steel, side * 7.95, 8.17, 0, 1.56, 0.12, 0.54);
    const a = s.p(side * 7.27, 8.098, -0.24);
    const c = s.p(side * 8.44, 8.098, -0.24);
    const depth = s.along.scale(0.48);
    face(s.b, lamp, color, .{ a, c, c.add(depth), a.add(depth) }, up.neg());
}

fn palm(s: Site, base: V, h: f32, seed: usize) void {
    const crown = base.add(v(0.07 * h, h, 0.5 * @cos(f(seed))));
    const elbow = base.lerp(crown, 0.51).sub(v(0.29, 0, 0));
    s.b.style = .{ .layer = 11, .color = .{ 89, 78, 69 } };
    s.b.cylinder(base, elbow, 0.207, if (mobile) 4 else 6, false);
    s.b.style.color = .{ 122, 105, 83 };
    s.b.cylinder(elbow.sub(up.scale(0.075)), crown, 0.158, if (mobile) 4 else 6, false);
    const count = if (mobile) 11 else 15;
    const joints = if (mobile) 2 else 3;
    const spread = if (mobile) [_]f32{ 0.72, 0.5 } else [_]f32{ 0.55, 0.66, 0.4 };
    const low: Rgb = .{ 24, 43, 38 };

    for (0..count) |i| {
        const a = 2.39996 * f(i) + f(seed) * 1.3;
        const dir = v(@sin(a), 0, @cos(a));
        const across = dir.cross(up);
        const level = f(i) / count;
        const reach = 3.7 - 1.2 * level + 0.35 * @sin(a * 5.31);
        const rise = 0.9 + 2.5 * level;
        const slim = 1 - 0.4 * level;
        const droop = 3.3 - 0.9 * level;
        const tone: Rgb = if (i % 3 == 0) .{ 70, 105, 81 } else if (i % 3 == 1) .{ 88, 118, 83 } else .{ 44, 87, 76 };
        const view = s.at.sub(crown).normalize();
        var root = crown;

        for (0..joints) |j| {
            const t = f(j + 1) / joints;
            const joint = crown.add(dir.scale(reach * t * (1 - 0.14 * t))).add(up.scale(rise * t - droop * t * t));
            const ahead = joint.sub(root);
            const sag = ahead.scale(0.28).sub(up.scale(0.34 * spread[j] + 0.1));

            for (both) |wing| {
                const leaf = joint.add(sag).add(across.scale(wing * spread[j] * slim));

                s.b.style = .{ .layer = 32 };
                s.b.flatBlend(.{ root, joint, leaf }, .{ tone, tone, low }, view);
            }

            root = joint;
        }
    }
}

const clipped = [_][2]f32{ .{ -1.02, -0.06 }, .{ -0.94, 0.56 }, .{ -0.42, 0.84 }, .{ 0.5, 0.82 }, .{ 1.0, 0.1 } };
const clipped_face = [_][2]f32{ .{ -1, 0.1 }, .{ -0.86, 0.5 }, .{ -0.24, 0.97 }, .{ 0.3, 0.95 }, .{ 0.95, 0.3 } };
const clipped_tone = [_]Rgb{ .{ 17, 32, 29 }, .{ 46, 80, 62 }, .{ 76, 112, 78 }, .{ 62, 96, 70 }, .{ 20, 37, 33 } };

fn clippedAt(s: Site, x: f32, y: f32, z: f32, side: f32, swell: f32, k: usize) V {
    const edge = clipped[k];

    return s.p(x + edge[0] * side * (0.9 + 0.1 * swell), y + edge[1] * swell, z);
}

fn hedge(s: Site, x: f32, y: f32, half: f32, side: f32, seed: usize) void {
    const spans: usize = if (mobile) 2 else 5;
    const last = clipped.len - 1;

    s.b.style = .{ .layer = 32 };

    for (0..spans) |i| {
        const z0 = (2 * f(i) / f(spans) - 1) * half;
        const z1 = (2 * f(i + 1) / f(spans) - 1) * half;
        const w0 = 1 + 0.13 * @sin(f(seed * 7 + i * 3));
        const w1 = 1 + 0.13 * @sin(f(seed * 7 + i * 3 + 3));

        for (0..last) |k| {
            const from = s.right.scale(clipped_face[k][0] * side).add(up.scale(clipped_face[k][1])).normalize();
            const to = s.right.scale(clipped_face[k + 1][0] * side).add(up.scale(clipped_face[k + 1][1])).normalize();
            const low = clipped_tone[k];
            const high = clipped_tone[k + 1];
            const pts = [4]V{ clippedAt(s, x, y, z0, side, w0, k), clippedAt(s, x, y, z1, side, w1, k), clippedAt(s, x, y, z1, side, w1, k + 1), clippedAt(s, x, y, z0, side, w0, k + 1) };

            s.b.shadedQuad(pts, .{ from, from, to, to }, .{ low, low, high, high }, from.add(to));
        }
    }

    for (both) |end| {
        const swell = 1 + 0.13 * @sin(f(seed * 7 + if (end > 0) spans * 3 else 0));
        const root = clippedAt(s, x, y, half * end, side, swell, 0);

        for (1..last) |k| {
            s.b.flatBlend(.{ root, clippedAt(s, x, y, half * end, side, swell, k), clippedAt(s, x, y, half * end, side, swell, k + 1) }, .{ clipped_tone[0], clipped_tone[k], clipped_tone[k + 1] }, s.along.scale(end));
        }
    }
}

fn garden(s: Site, side: f32, seed: usize) void {
    const x = side * (16.43 + 0.35 * f(seed % 3));
    const half = 8.9 + f(seed % 4) * 1.25;
    const z = f(seed % 5) - 2.77;
    const height = 0.82 + f(seed % 3) * 0.195;
    s.box(concrete, .{ 82, 95, 111 }, x, height * 0.5 - 0.07, 0, 5.39, height + 0.14, 2 * half);
    s.box(paint, steel, x, height, 0, 5.58, 0.17, 2 * half + 0.09);
    s.box(32, .{ 36, 59, 53 }, x, height + 0.12, 0, 4.98, 0.17, 2 * half - 0.43);
    if (seed % 3 == 0) s.flank(lamp, .{ 31, 88, 113 }, .{ 56, 179, 193 }, x - side * 2.727, height - 0.18, 0, 0.071, half * 1.83);
    hedge(s, x - 1.3 * side, height + 0.16, half - 0.5, side, seed);
    palm(s, s.p(x, height, z - 2.7), 6.31 + f(seed % 4) * 0.99, seed);
    if (seed % 3 != 1) palm(s, s.p(x + 0.9 * side, height, z + 4.72), 5.37 + f(seed % 5) * 0.73, seed + 7);
}

fn wash(s: Site, p: V, u: V, w: V, n: V, center: Rgb, edge: Rgb) void {
    const steps = if (mobile) 8 else 12;
    const angle = 6.2831853 / f(steps);
    s.b.style = .{ .layer = lamp };
    var start = p.add(u);
    for (0..steps) |i| {
        const a = angle * f(i + 1);
        const end = p.add(u.scale(@cos(a))).add(w.scale(@sin(a)));
        s.b.flatBlend(.{ p, start, end }, .{ center, edge, edge }, n);
        start = end;
    }
}

fn services(s: Site, x: f32, side: f32, height: f32, cool: bool) void {
    const graphite: Rgb = .{ 42, 51, 63 };
    const reverse: Rgb = .{ 20, 26, 40 };
    const chalk: Rgb = .{ 124, 133, 142 };
    const pool: Rgb = if (cool) .{ 26, 116, 131 } else .{ 143, 68, 60 };
    const lens: Rgb = if (cool) .{ 81, 214, 217 } else .{ 243, 128, 91 };
    const px = x + side * 1.52;
    s.box(metal, graphite, px, 3.42, -12.26, 1.57, 5.92, 0.58);
    s.front(19, reverse, px, 2.26, -12.57, 1.23, 3.3);
    s.front(lamp, lens, px, 4.54, -12.58, 0.81, 0.088);
    s.box(panel, .{ 85, 86, 102 }, x + side * 8.73, 6.77, -12.43, 3.55, 2.15, 1.01);
    s.front(metal, reverse, x + side * 8.73, 6.77, -12.96, 3.24, 1.82);
    for (0..7) |j| {
        const y = 6.08 + f(j) * 0.23;
        s.front(paint, if (j < 2) graphite else steel, x + side * 8.73, y, -13.01, 2.92, 0.096);
    }
    const runs = if (mobile) 1 else 2;
    for (0..runs) |j| {
        const x0 = x + side * (2.72 + 0.42 * f(j));
        const top = height - 1.01 - f(j) * 0.4;
        const knee = s.p(x0, top - 0.38, -12.26);
        const elbow = s.p(x0 + side * 0.38, top, -12.26);
        const gauge: f32 = if (j == 0) 0.139 else 0.087;
        s.b.style = .{ .layer = metal, .color = if (j == 0) steel else graphite };
        s.b.cylinder(s.p(x0, 0.22, -12.26), knee, gauge, if (mobile) 4 else 6, false);
        s.b.cylinder(knee.sub(up.scale(0.043)), elbow, gauge, if (mobile) 4 else 6, false);
        s.b.cylinder(elbow.sub(s.right.scale(side * 0.049)), s.p(x + 8.91 * side, top, -12.26), gauge, if (mobile) 4 else 6, false);
        if (!mobile) {
            for (0..3) |k| {
                const y = 1.64 + f(k) * 2.21;
                s.b.style.color = if (k == 0) graphite else chalk;
                s.b.cylinder(s.p(x0, y, -12.26), s.p(x0, y + 0.155, -12.26), gauge + 0.043, 6, false);
            }
            s.b.style.color = graphite;
            s.b.cylinder(s.p(x + 8.91 * side, top + 0.1, -12.26), s.p(x + 8.91 * side, 7.4, -12.26), gauge, 6, false);
        }
    }
    const bay: f32 = 2.87;
    s.box(panel, graphite, x - 0.4 * side, 2.44, bay, 0.84, 4.32, 5.42);
    s.flank(6, reverse, steel, x - side * 0.836, 2.21, bay, 3.58, 4.91);
    s.flank(lamp, .{ 11, 19, 28 }, pool, x - side * 0.862, 3.45, bay, 1.17, 4.67);
    s.box(paint, ink, x - side * 1.12, 4.18, bay, 0.69, 0.33, 4.82);
    s.flank(lamp, lens, lens, x - side * 1.486, 4.16, bay, 0.096, 2.39);
    wash(s, s.p(x - side * 1.62, 0.403, bay + 0.52), s.along.scale(2.59), s.right.scale(1.34), up, pool, .{ 22, 26, 40 });
    const cabinet = x - side * 1.35;
    s.box(paint, graphite, cabinet, 1.48, bay + 1.62, 0.87, 2.18, 1.46);
    s.flank(metal, reverse, reverse, cabinet - 0.447 * side, 1.48, bay + 1.62, 1.91, 1.27);
    for (0..3) |j| s.flank(lamp, pool, lens, cabinet - 0.463 * side, 2.12 - f(j) * 0.292, bay + 1.53, 0.185, 0.86);
    s.flank(metal, steel, ink, cabinet - side * 0.48, 0.94, bay + 1.53, 0.29, 0.91);
    s.front(lamp, lens, cabinet, 2.28, bay + 0.863, 0.61, 0.063);
}

fn kiosk(s: Site, side: f32, kind: usize) void {
    const flank_color = [_]Rgb{ .{ 77, 76, 97 }, .{ 62, 79, 97 }, .{ 109, 86, 80 }, .{ 80, 94, 114 } };
    const trim = [_]Rgb{ .{ 225, 87, 77 }, .{ 65, 195, 214 }, .{ 229, 154, 83 }, .{ 154, 131, 219 } };
    const glass_top = [_]Rgb{ .{ 176, 98, 75 }, .{ 44, 131, 155 }, .{ 177, 129, 83 }, .{ 84, 102, 155 } };
    const id = kind % 4;
    const tint = trim[id];
    const spill = [_]Rgb{ .{ 116, 46, 55 }, .{ 25, 94, 107 }, .{ 121, 73, 47 }, .{ 77, 57, 111 } };
    const dim: Rgb = .{ 16, 21, 35 };
    const wall = flank_color[id];
    const height = 8.4 + 1.5 * f((kind * 7) % 4);
    const recess: f32 = if (kind % 2 == 0) 0 else 1.4;
    const x = (15.95 + recess) * side;
    const busy = kind < 3 or kind == 7 or kind == 9 or kind == 13 or kind == 19 or kind == 21 or kind == 24 or kind == 27 or kind == 31;
    if (busy) services(s, x, side, height, id % 2 == 0);
    s.box(concrete, .{ 76, 81, 90 }, x + 4.5 * side, 0.14, 0, 15.08, 0.48, 25.6);
    s.box(panel, wall, x + side * 5.6, 0.5 * height, 0, 11.2, height, 24);
    s.box(paint, ink, x + side * 4.44, 4.93, 0, 13.82, 0.5, 24.58);
    s.box(metal, steel, x + side * 4.44, 5.27, 0, 13.89, 0.18, 24.68);
    s.flank(lamp, tint, tint, x - 2.522 * side, 4.99, if (busy) -4.11 else 4.11, 0.155, if (busy) 13.84 else 5.49);
    const facing = s.right.scale(-side);
    wash(s, s.p(x - side * 2.488, 4.96, if (busy) -4.11 else 4.11), s.along.scale(if (busy) 7.96 else 5.48), up.scale(0.23), facing, spill[id], dim);
    if (busy) {
        wash(s, s.p(x - side * 0.025, 7.9, -9.31), s.along.scale(2.54), up.scale(2.1), facing, spill[id], dim);
        wash(s, s.p(x + side * 0.32, height * 0.53, -12.316), s.right.scale(0.49), up.scale(height * 0.45), s.along.neg(), spill[id], dim);
    }
    s.box(panel, wall, x + side * 6.12, height + 1.17, side * 3.23, 9.67, 2.56, 14.04);
    s.flank(6, ink, steel, x + 1.254 * side, height + 1.33, side * 3.23, 1.18, 11.97);
    s.box(paint, steel, x + side * 5.55, height, 0, 11.46, 0.27, 24.34);
    for (0..4) |n| {
        const z = f(n) * 5.78 - 8.67;
        const closed = (n + kind) % 5 == 1;
        s.flank(if (closed) 6 else glass, .{ 21, 30, 47 }, if (closed) steel else glass_top[id], x - side * 0.034, 2.53, z, 3.91, 5.38);
        if (!closed) {
            const warm = (kind + n) % 3 == 0;
            const glow: Rgb = if (warm) .{ 138, 88, 53 } else spill[id];
            if (warm or (busy and n == 1)) {
                wash(s, s.p(x - 1.44 * side, 0.399, z), s.along.scale(3.38), s.right.scale(1.42), up, glow, .{ 23, 29, 43 });
                s.flank(lamp, .{ 24, 25, 39 }, glow, x - side * 0.049, 2.33, z, 1.12, 5.02);
                s.flank(lamp, dim, if (warm) .{ 64, 45, 42 } else .{ 28, 51, 66 }, x - side * 0.048, 1.16, z, 1.05, 5.02);
            }
            s.flank(lamp, if (warm) .{ 113, 68, 43 } else .{ 21, 45, 63 }, if (warm) .{ 208, 140, 80 } else tint, x - side * 0.055, 3.45, z, 1.08, 5.02);
            s.flank(metal, ink, ink, x - side * 0.082, 2.53, z - 0.62, 3.94, 0.13);
            s.flank(metal, ink, steel, x - side * 0.084, 1.76, z, 0.16, 5.35);
            if (!mobile) {
                s.box(paint, ink, x - 0.1 * side, 2.52, z + 1.1, 0.13, 3.98, 0.083);
                s.flank(lamp, tint, tint, x - 0.19 * side, 4.26, z, 0.058, 3.13);
            }
        }
        s.box(concrete, wall, x - side * 0.34, 2.46, z - 2.88, 0.73, 4.38, 0.38);
        const deck: f32 = if (kind % 3 == 0) 6.7 else 7.12;
        s.flank(glass, ink, .{ 86, 124, 156 }, x - side * 0.039, deck, z, 1.78, 5.38);
        if ((kind * 11 + n) % 4 == 0) s.flank(lamp, .{ 122, 80, 57 }, .{ 203, 164, 110 }, x - side * 0.06, deck, z + 1.31, 1.68, 2.45);
        s.flank(metal, ink, steel, x - side * 0.09, deck, z, 1.85, 0.15);
        if (height > 10.8) s.flank(9, ink, steel, x - side * 0.043, 9.78, z, 1.55, 5.37);
    }
    if (id == 1 or id == 3) {
        const top = height + 2.05;
        const levels: usize = if (id == 1) 3 else 2;
        s.box(panel, .{ 61, 70, 93 }, x + side * 6.29, top + 1.59 * f(levels) - 0.06, 0.58, 9.63, 3.18 * f(levels), 19.35);
        for (0..levels) |j| {
            const y = top + 1.45 + f(j) * 3.18;
            s.flank(9, ink, .{ 82, 122, 155 }, x + side * 1.44, y, 0.58, 2.12, 18.58);
            s.front(9, .{ 58, 85, 108 }, x + side * 6.28, y, -9.137, 8.64, 2.12);
            s.flank(lamp, .{ 74, 59, 52 }, .{ 171, 127, 80 }, x + side * 1.387, y, f((j * 3 + kind) % 6) * 3 - 7, 1.99, 2.51);
            if (!mobile) {
                s.box(paint, steel, x + side * 6.29, y + 1.23, 0.58, 10.45, 0.21, 20.26);
                for (0..6) |k| s.flank(metal, ink, steel, x + side * 1.351, y, f(k) * 3 - 5.51, 2.15, 0.094);
            }
        }
        s.box(paint, ink, x + side * 6.29, top + 3.18 * f(levels), 0.58, 10.85, 0.3, 20.91);
    }
    s.box(metal, ink, x + side * 0.24, height * 0.5, -11.84, 1.22, height, 0.93);
    if (busy) s.front(lamp, tint, x + side * 0.32, height * 0.53, -12.35, 0.102, height * 0.83);
    wash(s, s.p(x + side * 4.16, 6.98, -12.043), s.right.scale(2.45), up.scale(1.31), s.along.neg(), .{ 126, 76, 43 }, dim);
    s.front(lamp, .{ 169, 126, 80 }, x + side * 4.16, 6.98, -12.055, 2.51, 1.46);
    s.front(paint, ink, x + side * 4.16, 6.98, -12.07, 0.13, 1.64);
    s.front(metal, ink, x + side * 5.67, 3.35, -12.06, 9.76, 0.12);
    if (id != 1) s.front(lamp, tint, x + side * 5.65, 5.02, -12.315, 9.18, 0.086);
    if (!mobile) {
        for (0..7) |j| {
            s.front(metal, steel, x + side * (1.72 + f(j) * 1.26), 6.96, -12.093, 0.083, 1.77);
        }
        s.box(metal, ink, x + side * 5.65, 6.01, -12.22, 9.32, 0.16, 0.65);
        s.box(paint, steel, x - side * 0.29, 6.03, 0, 0.64, 0.123, 23.49);
        for (0..3) |j| s.flank(paint, ink, steel, x - side * 0.09, height - 0.48 - f(j) * 0.21, 4.38, 0.079, 13.4);
    }
    if (busy or id == 2) {
        s.box(metal, ink, x - side * 0.89, 6.26, -9.27, 1.82, 0.28, 0.35);
        s.box(paint, .{ 39, 46, 66 }, x - side * 1.55, 7.96, -9.27, 2.55, 3.74, 0.56);
        const z: f32 = -9.586;
        const cx = x - side * 1.55;
        s.front(metal, ink, cx, 7.96, z, 2.3, 3.49);
        wash(s, s.p(cx, 8.04, z - 0.011), s.right.scale(1.14), up.scale(1.63), s.along.neg(), spill[id], dim);
        if (id == 0 or id == 3) {
            for (0..12) |k| {
                const arc = 6.2831853 / 12.0;
                const a = arc * f(k);
                const m = a + arc;
                s.stroke(lamp, tint, cx + 0.81 * @sin(a), 8.14 + 0.81 * @cos(a), cx + 0.81 * @sin(m), 8.14 + 0.81 * @cos(m), z - 0.026, 0.16);
            }
            s.stroke(lamp, pearl, cx - 0.27, 7.89, cx + 0.27, 8.39, z - 0.03, 0.146);
        } else {
            for (0..2) |j| {
                const y = 7.26 + f(j) * 1.18;
                const dir: f32 = if (kind % 2 == 0) 1 else -1;
                s.stroke(lamp, tint, cx - 0.84, y, cx - 0.12, y + 0.64 * dir, z - 0.026, 0.181);
                s.stroke(lamp, tint, cx - 0.12, y + 0.64 * dir, cx + 0.76, y - 0.15 * dir, z - 0.026, 0.181);
            }
        }
        s.front(lamp, pearl, cx, 6.62, z - 0.026, 1.44, 0.09);
    }
    s.front(glass, .{ 43, 69, 96 }, x + side * 5.6, 2.63, -12.025, 9.79, 3.65);
    s.front(glass, .{ 42, 57, 82 }, x + side * 6.31, 6.92, -12.025, 7.97, 1.73);
    if (!mobile) {
        for (0..5) |i| s.front(paint, steel, x + side * (1.1 + f(i) * 2.18), 2.63, -12.07, 0.105, 3.81);
        for (0..3) |i| {
            const offset = x + side * (2.23 + f(i) * 2.38);
            s.box(panel, steel, offset, height + 0.59, -8.13, 1.91, 1.03, 2.93);
            s.front(19, ink, offset, height + 0.59, -9.61, 1.5, 0.7);
        }
    }
}

fn terminal(s: Site) void {
    s.box(concrete, steel, 0, 0.62, 0, 52, 1.56, 47);
    s.box(metal, ink, 0, 3.66, 0, 39, 5.32, 35);
    s.box(panel, .{ 113, 136, 151 }, 0, 6.72, 0, 44, 1.22, 40);
    s.box(glass, .{ 42, 72, 89 }, 0, 10.09, 0, 41.4, 5.6, 37.8);
    for (both) |side| {
        s.flank(lamp, .{ 39, 85, 94 }, .{ 93, 182, 188 }, side * 19.53, 4.53, 0, 1.45, 33.7);
        for (0..9) |j| {
            const z = (f(j) - 4) * 4.25;
            beam(s.b, s.p(side * 21, 1.36, z), s.p(side * 22.5, 12.56, z), s.along, 0.55, 0.57, .{ 149, 169, 178 });
            s.flank(lamp, .{ 132, 84, 48 }, .{ 200, 151, 87 }, side * 20.76, 11.33, z, 1.32, 3.31);
        }
        s.box(paint, steel, side * 22.63, 13.13, 0, 1.05, 1.5, 46.2);
        s.flank(lamp, ice, ice, side * 23.19, 13.31, 0, 0.22, 45.3);
    }
    const n = 16;
    for (0..n) |i| {
        const x = 2.0 * f(i) / n - 1;
        const next = 2.0 * f(i + 1) / n - 1;
        const y = 13.8 + 6.62 * (1 - x * x);
        const high = 13.8 + 6.62 * (1 - next * next);
        const a = s.p(x * 23.25, y, -23.1);
        const c = s.p(next * 23.25, high, -23.1);
        const depth = s.along.scale(46.2);
        const rise = up.scale(1.13);
        face(s.b, panel, if (i % 4 == 0) steel else .{ 152, 173, 182 }, .{ a, c, c.add(depth), a.add(depth) }, up);
        face(s.b, metal, ink, .{ a.sub(rise), c.sub(rise), c.add(depth).sub(rise), a.add(depth).sub(rise) }, up.neg());
        for (both) |side| {
            const shift = s.along.scale(side * 23.1 + 23.1);
            const p = a.add(shift);
            const q = c.add(shift);
            const normal = s.along.scale(side);
            face(s.b, paint, .{ 60, 93, 117 }, .{ p, q, q.sub(rise), p.sub(rise) }, normal);
            const lit = normal.scale(0.035).sub(up.scale(0.76));
            face(s.b, lamp, ice, .{ p.add(lit), q.add(lit), q.add(lit).add(up.scale(0.24)), p.add(lit).add(up.scale(0.24)) }, normal);
            const pad = s.along.scale(side * 4);
            shade(s.b, glass, .{ s.p(x * 23.25, 11.8, 19.1 * side), s.p(next * 23.25, 11.8, 19.1 * side), q.sub(pad).sub(rise), p.sub(pad).sub(rise) }, normal, .{ 38, 54, 71 }, .{ 79, 139, 149 });
        }
    }
    blade(s, s.p(-5, 16.7, 0), s.p(2.6, 47, -8), 2.63, 0.35, 3.19);
    blade(s, s.p(6.55, 16.7, 3.6), s.p(1, 37, -5), 1.94, 0.46, 2.1);
    s.box(lamp, amber, 2.6, 47, -8, 1.08, 1.5, 1.12);
}

fn bend(s: Site, turn: f32) void {
    const normal = s.along.add(s.right.scale(-turn * 0.67)).normalize();
    const sign: Site = .{ .b = s.b, .at = s.p(-turn * 12.68, 0, 0), .along = normal, .right = up.cross(normal) };
    sign.box(metal, steel, 0, 1.28, 0.11, 0.17, 2.71, 0.17);
    sign.box(paint, ink, 0, 1.93, 0, 2.71, 1.65, 0.19);
    for (both) |dir| {
        const x = 0.61 * dir;
        for (both) |edge| sign.stroke(lamp, amber, x - 0.34 * turn, 1.93 + 0.6 * edge, x + 0.32 * turn, 1.93, -0.118, 0.24);
    }
}

pub fn build(b: *B, route: *const Route, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const tile: Tile = .{ .x0 = x0, .z0 = z0, .x1 = x1, .z1 = z1 };
    const start: Site = .{ .b = b, .at = v(-140, 3, -235), .right = v(0, 0, -1), .along = v(1, 0, 0) };
    if (tile.owns(-140, -235)) gate(start);
    if (x0 < 160 and x1 > -80 and z0 < -225 and z1 > -250) {
        var bridge = start;
        bridge.at.x = 40;
        spanBridge(bridge, tile);
    }
    if (tile.owns(30, -29)) {
        var hub = start;
        hub.at = v(30, 3, -29);
        terminal(hub);
    }
    if (330 >= x0 and 330 < x1) {
        for (0..20) |i| {
            const z = -85.5 + f(i) * 9;
            if (!tile.owns(330, z)) continue;
            const site: Site = .{ .b = b, .at = v(330, 3, z), .right = v(1, 0, 0), .along = v(0, 0, 1) };
            if (i == 0 or !tile.owns(330, z - 9)) {
                var bays: usize = 1;
                while (i + bays < 20 and tile.owns(330, z + f(bays) * 9)) bays += 1;
                lining(site, bays);
            }
            vault(site, i);
        }
    }
    const n = route.samples.len;
    for (route.samples, 0..) |sample, i| {
        if (i % 2 != 0 or !tile.owns(sample.x, sample.z)) continue;
        const s = Site.on(b, route, i);
        const next = Site.on(b, route, (i + @min(2, n - i)) % n);
        const water = sample.zone == .water;
        const roof = sample.zone == .cut;
        for (both) |side| verge(s, next, side, i % 6 == 0, water, roof);
        if (roof) continue;
        const dist = f(i) * route.spacing;
        if (i % 16 == 4 and (dist < 540 or dist > 770)) {
            const side: f32 = if (water or i % 32 == 4) -1 else 1;
            const warmth = shared.terrain.smooth(-110, 12, sample.z);
            const lens = shared.maps.api.mix3(.{ 117, 179, 255 }, .{ 255, 148, 69 }, warmth);
            boulevard(s, side, if (water) ice else shared.maps.api.shade(lens, 1.22));
        }
        if (i % 8 == 0 and !water) {
            const change = Site.on(b, route, (i + 10) % n).along.dot(s.right);
            if (@abs(change) > 0.147) bend(s, if (change > 0) 1 else -1);
        }
    }
    const beds = [_][2]f32{
        .{ 102, -1 },  .{ 154, -1 },  .{ 237, -1 },  .{ 322, -1 },
        .{ 461, 1 },   .{ 501, 1 },   .{ 804, 1 },   .{ 881, 1 },
        .{ 918, -1 },  .{ 1015, 1 },  .{ 1072, -1 }, .{ 1117, -1 },
        .{ 1241, 1 },  .{ 1283, 1 },  .{ 1328, -1 }, .{ 1423, 1 },
        .{ 1500, 1 },  .{ 1545, 1 },  .{ 1586, -1 }, .{ 1641, -1 },
        .{ 1748, 1 },  .{ 1829, 1 },  .{ 1874, 1 },  .{ 1973, 1 },
        .{ 2037, -1 }, .{ 2110, -1 }, .{ 2187, -1 }, .{ 2251, 1 },
        .{ 2318, 1 },  .{ 2397, -1 }, .{ 2476, 1 },  .{ 2562, -1 },
        .{ 2681, -1 }, .{ 2792, -1 },
    };
    for (beds, 0..) |bed, i| {
        const index: usize = @intFromFloat(@round(bed[0] / route.spacing));
        const sample = route.samples[index % n];
        if (tile.owns(sample.x, sample.z)) garden(Site.on(b, route, index % n), bed[1], i);
    }
    const sites = [_][2]f32{
        .{ 2832, -1 }, .{ 2860, -1 }, .{ 31, -1 },   .{ 61, -1 },
        .{ 395, -1 },  .{ 429, -1 },  .{ 487, -1 },  .{ 523, -1 },
        .{ 820, -1 },  .{ 854, -1 },  .{ 945, -1 },  .{ 976, -1 },
        .{ 1052, 1 },  .{ 1090, 1 },  .{ 1177, -1 }, .{ 1210, -1 },
        .{ 1349, 1 },  .{ 1387, 1 },  .{ 1449, -1 }, .{ 1481, -1 },
        .{ 1772, -1 }, .{ 1800, -1 }, .{ 1831, -1 }, .{ 1927, -1 },
        .{ 1956, -1 }, .{ 1986, -1 }, .{ 2300, -1 }, .{ 2330, -1 },
        .{ 2449, -1 }, .{ 2478, -1 }, .{ 2508, -1 }, .{ 2629, -1 },
    };
    for (sites, 0..) |lot, i| {
        const index: usize = @intFromFloat(@round(lot[0] / route.spacing));
        const sample = route.samples[index % n];
        if (tile.owns(sample.x, sample.z)) kiosk(Site.on(b, route, index % n), lot[1], i);
    }
    b.style = .{};
}
