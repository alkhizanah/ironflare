// The racket and its strings live in hand space (a separate projection in
// first person). The instant a spark is emitted it lives in court space.
const std = @import("std");
const rl = @import("raylib");
const gl = @import("rlgl");
const math = @import("shared").math;
const Vec3 = math.Vec3;
const Basis = @import("mesh.zig").Basis;
const gfx = @import("gfx.zig");
const fx_mod = @import("fx.zig");
const tennis = @import("tennis.zig");
const palette = @import("courtstyle.zig");
const mobile = @import("assets.zig").mobile;
const strings = @import("strings.zig");
const sat = math.clamp01;
const Id = palette.Id;

const count = if (mobile) 18 else 28;
const rim_steps = 48;
const ttl = 0.45;
const ring_time = 0.285;
const Colour = [3]f32;
const Point = [2]f32;

const Face = struct {
    centre: Vec3,
    basis: Basis,
    style: u8,
    wide: f32,
    tall: f32,
    own: bool,

    fn plane(f: Face, y: f32, z: f32, depth: f32) Vec3 {
        return f.centre.add(f.basis.y.scale(y)).add(f.basis.z.scale(z)).add(f.basis.x.scale(depth));
    }

    // Match the fan, hexagonal frame and oval/circular rims of the GLBs.
    fn rim(f: Face, i: usize, depth: f32) Vec3 {
        const u, const v = circle[i % rim_steps];
        if (f.style == 1) {
            const y = 0.162 * u;
            const z = if (v < 0) 0.032 + 0.171 * v else if (@abs(y) > 0.058)
                0.032 + 0.60 * (0.162 - @abs(y))
            else
                0.097 - 0.054 * @sqrt(sat(1 - y * y / (0.058 * 0.058)));
            return f.plane(y, z, depth);
        }
        const k: f32 = switch (f.style) {
            0 => 1 + 0.090 * u * u * v * v,
            4 => 1 / @max(@abs(v), @abs(u) + 0.5 * @abs(v)),
            else => 1,
        };
        return f.plane(f.wide * u * k, f.tall * v * k, depth);
    }
};

const Stroke = struct {
    born: f32 = -9,
    at: Vec3 = .{},
    velocity: Vec3 = .{},
    id: Id = .glacier,
    seed: u32 = 0,
    framed: bool = false,
    impact: Point = .{ 0, 0 },
    side: f32 = 1,
    shift: Vec3 = .{},
    flex: Bend = .{},
    solved: f32 = -1,
    start: usize = 0,
    previous: ?Face = null,
    swing: Vec3 = .{},
    last: f32 = -9,
};

const Spark = struct {
    at: Vec3,
    vel: Vec3,
    bend: Vec3,
    lifetime: f32,
    width: f32,
    delay: f32,
    phase: f32,
};

const Burst = struct {
    born: f32 = -9,
    at: Vec3 = .{},
    id: Id = .glacier,
    sparks: [count]Spark = undefined,
};

var strokes: [tennis.slots]Stroke = @splat(.{});
var bursts: [8]Burst = @splat(.{});
var cursor: usize = 0;
var mask: ?rl.Texture2D = null;
var circle: [rim_steps]Point = undefined;

pub fn prepare() void {
    if (mask != null) return;
    for (&circle, 0..) |*p, i| {
        const a = fl(i) * (std.math.tau / @as(f32, rim_steps));
        p.* = .{ @cos(a), @sin(a) };
    }
    // Reuse the central texture column for continuous strips, the full
    // disk for glints. No texture changes within an impact.
    const n = 64;
    var pixels: [n][n][2]u8 = undefined;
    for (&pixels, 0..) |*row, j| {
        const y = fl(j) * (2.0 / @as(f32, n - 1)) - 1;
        for (row, 0..) |*p, i| {
            const x = fl(i) * (2.0 / @as(f32, n - 1)) - 1;
            const d = x * x + y * y;
            const edge = sat(1 - d);
            const alpha = edge * edge * (0.49 / (1 + 5 * d) + 0.55 / (1 + 72 * d));
            p.* = .{ 255, @intFromFloat(255 * sat(alpha)) };
        }
    }
    const t = rl.LoadTextureFromImage(.{ .data = &pixels, .width = n, .height = n, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA });
    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    mask = t;
}

pub fn unload() void {
    if (mask) |t| rl.UnloadTexture(t);
    mask = null;
    reset();
}

pub fn reset() void {
    strokes = @splat(.{});
    for (&bursts) |*b| b.born = -9;
    cursor = 0;
}

pub fn hit(slot: usize, at: Vec3, velocity: Vec3, id: Id, seed: u32, time: f32) void {
    if (slot >= strokes.len or palette.legacy) return;
    const s = &strokes[slot];
    if (s.born >= 0 and s.seed == seed and time - s.born < ttl) return;
    s.born = time;
    s.at = at;
    s.velocity = velocity;
    s.id = id;
    s.seed = seed;
    s.framed = false;
    s.impact = .{ 0, 0 };
    s.shift = .{};
    s.flex = .{};
    s.solved = -1;
}

fn fl(i: usize) f32 {
    return @floatFromInt(i);
}

fn random(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;
    return @as(f32, @floatFromInt(seed.* >> 8)) * (1.0 / 16777216.0);
}

fn launch(s: *Stroke, face: ?Face, swing: Vec3) void {
    s.framed = true;
    const burst = &bursts[cursor];
    cursor = (cursor + 1) % bursts.len;
    burst.born = s.born;
    burst.at = s.at;
    burst.id = s.id;
    const forward = s.velocity.normalize();
    const tangent = if (@abs(forward.y) < 0.94) forward.cross(.{ .y = 1 }).normalize() else Vec3{ .x = 1 };
    const axis = if (face) |f| f.basis.y else tangent;
    const other = if (face) |f| f.basis.z else forward.cross(axis);
    // Begin the split pulse at the nearest part of the rim. A centred hit
    // uses the projected swing, then the outbound direction as a fallback.
    const radial = axis.scale(s.impact[0]).add(other.scale(s.impact[1]));
    const bias = if (radial.length() > 0.009) radial else if (swing.length() > 0.3) swing else forward;
    const a = std.math.atan2(bias.dot(other), bias.dot(axis));
    s.start = @as(usize, @intFromFloat(@round((a + std.math.tau) * (@as(f32, rim_steps) / std.math.tau)))) % rim_steps;
    const power = sat(s.velocity.length() / 26);
    const follow = swing.scale(0.12 / @max(1, swing.length() / 9)).add(forward.scale(0.55 + 1.3 * power));
    var seed = s.seed;
    for (&burst.sparks, 0..) |*p, i| {
        const angle = random(&seed) * std.math.tau;
        const cross = axis.scale(@cos(angle)).add(other.scale(@sin(angle)));
        const reach = random(&seed);
        const hot = i % 3 == 0;
        const rim = i % 5 == 2;
        const side = if (rim and face != null) face.?.rim(@intFromFloat(angle * (@as(f32, rim_steps) / std.math.tau)), 0).sub(face.?.centre) else cross.scale(0.009 + 0.064 * reach);
        const projected = if (face) |f| f.plane(s.impact[0], s.impact[1], 0) else s.at;
        const source = if (face != null and !face.?.own and projected.distance(s.at) < 0.19)
            (if (rim) face.?.centre else projected)
        else
            s.at;
        const kick = random(&seed);
        const lift = random(&seed);
        const sweep = switch (s.id) {
            .copper => 0.6 + 1.1 * kick,
            .jade => 0.58 + 0.8 * lift,
            else => 0.15 + 0.78 * kick,
        };
        const spread: f32 = switch (s.id) {
            .glacier => 2.2,
            .copper => 1.55 + power,
            .jade => 1.55,
            .arc => 2.5,
            .solar => 2.05,
        };
        const gravity: f32 = if (s.id == .copper and !hot) -1.4 else if (s.id == .jade) -3.0 else -8.6;
        const curl = other.scale(@cos(angle)).sub(axis.scale(@sin(angle)));
        p.* = .{
            .at = source.add(side),
            .vel = follow.scale(sweep).add(cross.scale(spread * (0.2 + 0.8 * reach))).add(.{ .y = 0.15 + lift * 1.15 }),
            .bend = curl.scale(if (s.id == .jade) 8 * (2 * kick - 1) else 0).add(.{ .y = gravity }),
            .width = (if (hot) @as(f32, 0.0065) else @as(f32, 0.0034)) + 0.0035 * lift,
            .delay = if (rim) 0.018 + 0.029 * kick else 0.009 * kick,
            .lifetime = 0.135 + 0.25 * random(&seed),
            .phase = angle,
        };
    }
}

pub const Bend = struct {
    push: f32 = 0,
    at: Point = .{ 0, 0 },
    wide: f32 = strings.half_wide,
    tall: f32 = strings.half_long,

    pub fn depth(b: Bend, y: f32, z: f32) f32 {
        if (b.push == 0) return 0;
        if (palette.legacy) return b.push * strings.sag(y, z);
        const u = y / b.wide;
        const v = z / b.tall;
        const a = b.at[0] / b.wide;
        const c = b.at[1] / b.tall;
        const edge = sat((1 - u * u - v * v) * 2.7);
        const d = (u - a) * (u - a) + (v - c) * (v - c);
        return b.push * edge / (1 + 5.5 * d);
    }
};

pub const Reaction = struct {
    bend: Bend = .{},
    face: ?Face = null,
};

pub fn observe(slot: usize, origin: Vec3, basis: Basis, own: bool, classic: bool, push: f32) Reaction {
    if (palette.legacy or slot >= strokes.len or !tennis.active()) return .{ .bend = .{ .push = push } };
    const now = tennis.state.since;
    const s = &strokes[slot];
    const style = if (classic) 0 else tennis.racketStyle(slot);
    const f: Face = .{
        .centre = origin.add(basis.z.scale(if (style == 1 or style == 3) strings.middle - 0.010 else strings.middle)),
        .basis = basis,
        .style = style,
        .own = own,
        .wide = switch (style) {
            0 => 0.111,
            2 => 0.151,
            3 => 0.137,
            5 => 0.15,
            else => 0.16,
        },
        .tall = switch (style) {
            0 => 0.145,
            2 => 0.151,
            3 => 0.129,
            4 => 0.136,
            5 => 0.138,
            else => 0.147,
        },
    };
    const age = now - s.born;
    const dt = now - s.last;
    if (dt != 0) {
        s.swing = if (dt > 0 and dt < 0.125 and s.previous != null and s.previous.?.own == own)
            f.centre.sub(s.previous.?.centre).scale(1 / dt)
        else
            .{};
        s.previous = f;
        s.last = now;
    }
    if (!s.framed and age >= 0 and age < ttl) {
        // First-person projects the accepted spot into a different lens.
        // Its animation deliberately centres that point on the sweet spot.
        const delta = if (own) Vec3{} else s.at.sub(f.centre);
        const y = delta.dot(basis.y);
        const z = delta.dot(basis.z);
        const limit = @max(1, @sqrt(y * y / (f.wide * f.wide) + z * z / (f.tall * f.tall)) / 0.60);
        s.impact = .{ y / limit, z / limit };
        s.side = std.math.copysign(@as(f32, 1), basis.x.dot(s.velocity));
        launch(s, f, s.swing);
    }
    const settle = sat((0.13 - tennis.state.hit_age) / 0.035);
    s.flex = .{
        .push = push * settle,
        .at = s.impact,
        .wide = if (style == 2 or style == 3) 0.127 else strings.half_wide,
        .tall = if (style == 2) 0.127 else if (style == 3) 0.119 else strings.half_long,
    };
    return .{ .bend = s.flex, .face = if (age >= 0 and age < ring_time) f else null };
}

// Simulation stores the ball centre at the hit plane. Keep the visible
// sphere tangent to the compressed strings or the solid strike surface,
// then carry the small offset into the first few centimetres of flight.
// The body, halo and trail share this result. Physics never reads it.
pub fn contactCentre(slot: usize, fallback: Vec3, radius: f32) Vec3 {
    const st = &tennis.state;
    if (palette.legacy or slot >= strokes.len or slot != st.hit_by or st.phase != .rally) return fallback;
    const after = st.hit_age - st.held_for;
    if (after >= 0.060 or st.hit_age < 0) return fallback;
    const s = &strokes[slot];
    if (st.since - s.born > 0.22 or !s.framed) return fallback;
    const f = s.previous orelse return fallback;
    if (f.own or s.last != st.since) return fallback;
    if (after <= 0) {
        if (s.solved == st.since) return fallback.add(s.shift);
        var distance = radius + @as(f32, if (f.style == 4) 0.016 else 0.011);
        if (f.style == 0 or f.style == 2 or f.style == 3) {
            // A sphere can touch the shoulders of a bowed net before its
            // centre reaches the deepest wire. Compute support once per pose.
            distance = radius + s.side * s.flex.push;
            for ([_]f32{ 0.26, 0.48, 0.68, 0.84 }) |fraction| {
                const reach = radius * fraction;
                const axial = radius * @sqrt(1 - fraction * fraction);
                for (0..8) |i| {
                    const y = s.impact[0] + reach * circle[i * 6][0];
                    const z = s.impact[1] + reach * circle[i * 6][1];
                    distance = @max(distance, axial + s.side * s.flex.depth(y, z));
                }
            }
            distance += 0.0015;
        }
        const contact = f.plane(s.impact[0], s.impact[1], s.side * distance);
        const shift = contact.sub(fallback);
        // Ignore a stale pose or a remote player being reconciled.
        if (shift.length() > 0.32) return fallback;
        s.shift = shift;
        s.solved = st.since;
        return contact;
    }
    const t = sat(after / 0.060);
    return fallback.add(s.shift.scale(1 - t * t * (3 - 2 * t)));
}

fn tint(c: Colour, white: f32, alpha: f32) void {
    gl.rlColor4ub(@intFromFloat(std.math.lerp(c[0], 255, white)), @intFromFloat(std.math.lerp(c[1], 255, white)), @intFromFloat(std.math.lerp(c[2], 255, white)), @intFromFloat(sat(alpha) * 255));
}

fn vertex(p: Vec3, u: f32, v: f32) void {
    gl.rlTexCoord2f(u, v);
    gl.rlVertex3f(p.x, p.y, p.z);
}

fn spot(p: Vec3, x: Vec3, y: Vec3) void {
    vertex(p.sub(x).sub(y), 0, 1);
    vertex(p.add(x).sub(y), 1, 1);
    vertex(p.add(x).add(y), 1, 0);
    vertex(p.sub(x).add(y), 0, 0);
}

fn stroke(a: Vec3, b: Vec3, shift: Vec3) void {
    vertex(a.sub(shift), 0.5, 1);
    vertex(b.sub(shift), 0.5, 1);
    vertex(b.add(shift), 0.5, 0);
    vertex(a.add(shift), 0.5, 0);
}

fn trace(p: Spark, age: f32) Vec3 {
    return p.at.add(p.vel.scale(age / (1 + 1.95 * age))).add(p.bend.scale(0.5 * age * age));
}

// The surrounding court pass already has depth testing and additive blending.
pub fn glow(fx: fx_mod.Fx, view: fx_mod.View, now: f32) void {
    if (palette.legacy) return;
    for (&strokes) |*s| {
        if (s.framed or now < s.born or now - s.born >= ttl) continue;
        // The first-person hand can be submitted after the world FX pass.
        // Retain its last measured velocity while keeping emissions anchored
        // at the accepted world-space collision, never at a viewmodel offset.
        if (now - s.last < 0.10 and s.previous != null and s.previous.?.own)
            launch(s, s.previous, s.swing)
        else
            launch(s, null, .{});
    }
    var drawing = false;
    for (&bursts) |*b| {
        const age = now - b.born;
        if (age < 0 or age >= ttl or (gfx.matchesCullEye(view.eye) and !gfx.sphereVisible(b.at, 1.65))) continue;
        const px = gfx.pixelSize(b.at, 0.28);
        if (px < 3) continue;
        if (!drawing) {
            gl.rlSetTexture(fx.soft.id);
            gl.rlBegin(gl.RL_QUADS);
            drawing = true;
        }
        const colour = palette.rgb(b.id);
        const pixel = @min(0.012, 0.28 / px);
        const tail: f32 = switch (b.id) {
            .glacier => 0.006,
            .solar => 0.011,
            .copper => 0.032,
            .jade => 0.070,
            .arc => 0.019,
        };
        for (b.sparks[0..@as(usize, if (px < 16) count / 2 else count)], 0..) |p, i| {
            const t = age - p.delay;
            if (t < 0 or t >= p.lifetime) continue;
            const fade = sat(2.1 * (1 - t / p.lifetime));
            const pulse = 0.5 + 0.5 * @cos(p.phase + t * 44);
            const shine = if (b.id == .glacier or b.id == .solar) pulse * pulse * pulse else @as(f32, 0.13);
            const size = @max(pixel * 1.4, p.width * (1 + 0.35 * shine));
            const intensity = fade * (if (i % 3 == 0) @as(f32, 0.93) else 0.61);
            const at = trace(p, t);
            const end = trace(p, @max(0, t - tail));
            const tangent = at.sub(end);
            const axis = tangent.cross(view.forward).normalize();
            tint(colour, 0, intensity * 0.36);
            spot(at, view.right.scale(size * 2.9), view.up.scale(size * 2.9));
            tint(colour, 0.18 + 0.55 * shine, intensity);
            spot(at, view.right.scale(size), view.up.scale(size * (1 + 0.3 * shine)));
            if (b.id == .jade) {
                const mid = trace(p, @max(0, t - tail * 0.5));
                tint(colour, 0.09, intensity * 0.60);
                stroke(mid, at, axis.scale(size * 0.63));
                tint(colour, 0, intensity * 0.22);
                stroke(end, mid, axis.scale(size * 0.40));
            } else if (b.id != .glacier) {
                tint(colour, 0.1, intensity * 0.68);
                stroke(end, at, axis.scale(size * 0.64));
            }
        }
    }
    if (drawing) {
        gl.rlEnd();
        gl.rlSetTexture(0);
    }
}

const Pulse = struct {
    f: Face,
    bend: Bend,
    s: *const Stroke,
    colour: Colour,
    age: f32,
    power: f32,
    pixel: f32,
    side: f32,

    fn depth(p: Pulse, y: f32, z: f32) f32 {
        return switch (p.f.style) {
            0 => p.bend.depth(y, z) + p.side * 0.00125,
            2, 3 => p.bend.depth(y, z) + p.side * 0.0021,
            4 => p.side * 0.0167,
            else => p.side * 0.0117,
        };
    }

    fn point(p: Pulse, y: f32, z: f32) Vec3 {
        return p.f.plane(y, z, p.depth(y, z));
    }

    fn wire(p: Pulse, a: Point, b: Point, parts: usize, gain: f32) void {
        const dy = b[0] - a[0];
        const dz = b[1] - a[1];
        const size = if (p.f.style == 0 or p.f.style == 2 or p.f.style == 3) @max(0.0025, @min(0.004, p.pixel * 0.91)) else @as(f32, 0.007);
        const width = p.f.basis.z.scale(dy).sub(p.f.basis.y.scale(dz)).normalize().scale(size);
        const wave = p.age * 1.85;
        var prev = p.point(a[0], a[1]);
        for (0..parts) |i| {
            const end = (fl(i) + 1) / fl(parts);
            const y = a[0] + dy * end;
            const z = a[1] + dz * end;
            const u = y - dy * 0.5 / fl(parts) - p.s.impact[0];
            const v = z - dz * 0.5 / fl(parts) - p.s.impact[1];
            const d = @sqrt(u * u + v * v);
            const front = sat(1 - @abs(d - wave) * 15);
            const solar = if (p.s.id == .solar) @as(f32, 0.66) * front else 0;
            const l = (0.64 * front + 0.41 * sat((wave + 0.04 - d) * 14) + solar) * gain;
            const next = p.point(y, z);
            if (l > 0.02) {
                tint(p.colour, 0.17 * front, l);
                stroke(prev, next, width);
            }
            prev = next;
        }
    }

    fn stringsAndInlays(p: Pulse, pixels: f32) void {
        const fade = sat((0.175 - p.age) * 10) * p.power;
        if (fade < 0.02 or pixels < 10) return;
        if (p.f.style == 0) {
            const sparse = mobile and pixels < 72;
            const n: usize = if (sparse) strings.loose_lines * 2 else strings.lines;
            for (0..n) |i| {
                const l = strings.strand(i, sparse);
                p.wire(l.a, l.b, if (pixels > 85) strings.bent_parts else 4, fade);
            }
        } else if (p.f.style == 2 or p.f.style == 3) {
            // Orbit and Manta use two different diagonal weaves. Their
            // endpoints, pitches and subdivision match the authored meshes.
            const orbit = p.f.style == 2;
            const half: usize = if (orbit) 8 else 10;
            const angle: f32 = if (orbit) 0.733 else std.math.pi / 4.0;
            const u = @cos(angle);
            const v = @sin(angle);
            for (0..2 * half + 1) |i| {
                const off = (fl(i) - fl(half)) * (if (orbit) @as(f32, 0.11111) else 0.09333);
                const reach = @sqrt(1 - off * off);
                for ([_]f32{ -1, 1 }) |dir| {
                    const a: Point = .{ (-reach * u + off * v) * p.bend.wide, dir * (-reach * v - off * u) * p.bend.tall };
                    const b: Point = .{ (reach * u + off * v) * p.bend.wide, dir * (reach * v - off * u) * p.bend.tall };
                    p.wire(a, b, if (!orbit) 2 else if (pixels > 85) 10 else 4, fade);
                }
            }
        } else if (p.f.style == 4) {
            // Follow the flat-topped hexagonal cells in the graphite insert.
            for (0..11) |i| {
                for (0..11) |j| {
                    const y = (fl(i) - 5) * 0.0183;
                    const z = (fl(j) - 5 + 0.5 * fl((i + 1) % 2)) * 0.021;
                    if (@abs(y) + 0.5 * @abs(z) > 0.117) continue;
                    for (0..3) |k| {
                        const a = circle[k * 8];
                        const b = circle[k * 8 + 8];
                        p.wire(.{ y + 0.0122 * a[0], z + 0.0122 * a[1] }, .{ y + 0.0122 * b[0], z + 0.0122 * b[1] }, 1, fade * 0.43);
                    }
                }
            }
        } else if (p.f.style == 1) {
            // Sunset is a folding fan. Its ribs converge on the pivot below
            // the contact patch, not the centre of a circular racket.
            for (0..17) |i| {
                const angle = (fl(i) - 8) * 0.133;
                const a = @sin(angle);
                const b = -@cos(angle);
                const edge = -0.093 * b + @sqrt(0.168 * 0.168 - 0.093 * 0.093 * a * a);
                p.wire(.{ 0.07 * a, 0.125 + 0.07 * b }, .{ edge * a, 0.125 + edge * b }, 5, fade * 0.81);
            }
        } else {
            // Iris has twelve curved blades around a metal hub.
            for (0..12) |i| {
                var prev: Point = undefined;
                for (0..7) |j| {
                    const u, const v = circle[(4 * i + j) % rim_steps];
                    const r = 0.041 + fl(j) * 0.014;
                    const pt: Point = .{ u * r, v * r * 0.94 };
                    if (j != 0) p.wire(prev, pt, 1, fade * 0.74);
                    prev = pt;
                }
            }
        }
    }

    fn arcs(p: Pulse) void {
        if (p.s.id != .arc or p.age > 0.155) return;
        var seed = p.s.seed +% @as(u32, @intFromFloat(p.age * 42));
        const y, const z = p.s.impact;
        const gain = sat((0.155 - p.age) * 16);
        for (0..4) |i| {
            const target = circle[(12 * i + seed % 11) % rim_steps];
            const dy = target[0] * 0.104 - y;
            const dz = target[1] * 0.133 - z;
            const shift = p.f.basis.y.scale(-dz).add(p.f.basis.z.scale(dy)).normalize().scale(@max(0.003, p.pixel * 0.96));
            const brightness = gain * (0.47 + 0.53 * random(&seed));
            var prev = p.point(y, z);
            for (0..6) |j| {
                const t = fl(j + 1) / 6;
                const wobble = if (j < 5) (random(&seed) - 0.5) * 0.19 else 0;
                const a = y + t * dy - wobble * dz;
                const b = z + t * dz + wobble * dy;
                const next = p.point(a, b);
                tint(p.colour, 0.41, brightness);
                stroke(prev, next, shift);
                if (j == 3) {
                    tint(p.colour, 0.18, brightness * 0.74);
                    stroke(next, p.point(a + dy * 0.09 - dz * 0.21, b + dz * 0.09 + dy * 0.21), shift.scale(0.65));
                }
                prev = next;
            }
        }
    }

    fn sweep(p: Pulse) void {
        const fade = sat((ring_time - p.age) / 0.15) * p.power;
        const travel = sat((p.age - 0.012) / 0.158);
        const start = p.s.start;
        const hot = if (p.s.id == .solar) @as(f32, 1.27) else 1;
        const width = @max(0.009, 1.7 * p.pixel);
        // Place the sweep just beyond each model's actual front surface.
        const offset = p.side * @as(f32, switch (p.f.style) {
            0 => 0.0057,
            2 => 0.0127,
            4 => 0.0167,
            else => 0.0117,
        });
        var prev = p.f.rim(start, offset);
        for (0..rim_steps) |i| {
            const next = p.f.rim(start + i + 1, offset);
            const around = @abs(2 * (fl(i) + 0.5) / rim_steps - 1);
            const time = travel - (1 - around);
            const pulse = sat(1 - @abs(time) * 5.6);
            const corona = 0.37 * sat(p.age * 48) * sat((0.185 - p.age) * 12);
            const fire = fade * (corona + 0.23 * sat(time * 8 + 1) + pulse * hot);
            if (fire > 0.02) {
                const radial = next.sub(prev).cross(p.f.basis.x).normalize();
                const w = radial.scale(width);
                tint(p.colour, 0.05, fire);
                stroke(prev, next, w);
                tint(p.colour, 0, fire * 0.4);
                stroke(prev, next, w.scale(2.3));
                const light = sat(1 - @abs(time - 0.12) * 4);
                if (i % 5 == 2 and light > 0) {
                    const tangent = next.sub(prev).normalize();
                    tint(p.colour, 0.69, fade * light);
                    spot(prev, tangent.scale(0.040), radial.scale(0.012));
                    spot(prev, tangent.scale(0.007), radial.scale(0.024));
                }
            }
            prev = next;
        }
    }
};

pub fn draw(r: *gfx.Renderer, slot: usize, response: Reaction) void {
    const f = response.face orelse return;
    const tex = mask orelse return;
    const pixels = gfx.pixelSize(f.centre, 0.28);
    if (pixels < 5 or (!f.own and !gfx.sphereVisible(f.centre, 0.25))) return;
    const s = &strokes[slot];
    const p: Pulse = .{
        .f = f,
        .bend = response.bend,
        .s = s,
        .colour = palette.rgb(s.id),
        .age = tennis.state.since - s.born,
        .power = (0.78 + 0.33 * sat(s.velocity.length() / 27)) * (1 - 0.19 * r.environment.night),
        .pixel = @min(0.010, 0.28 / pixels),
        .side = std.math.copysign(@as(f32, 1), gfx.cullEye().sub(f.centre).dot(f.basis.x)),
    };
    // Mobile's classic card is already inside the transparent court pass.
    // Keep its blend, culling and depth-write state intact for the net/ball.
    const transparent = mobile and f.style == 0;
    if (!transparent) {
        r.blend(true);
        gl.rlDisableDepthMask();
        gl.rlDisableBackfaceCulling();
    }
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    gl.rlSetTexture(tex.id);
    gl.rlBegin(gl.RL_QUADS);
    p.stringsAndInlays(pixels);
    p.sweep();
    p.arcs();
    const flash = sat(1 - p.age / 0.073);
    if (flash > 0) {
        const at = p.point(s.impact[0], s.impact[1]);
        const r0 = 0.074 + 0.064 * (1 - flash);
        tint(p.colour, 0.03, p.power * flash * 0.69);
        spot(at, f.basis.y.scale(r0), f.basis.z.scale(r0));
        tint(p.colour, 0.42, p.power * flash);
        spot(at, f.basis.y.scale(0.045), f.basis.z.scale(0.045));
    }
    gl.rlEnd();
    gl.rlSetTexture(0);
    rl.EndBlendMode();
    if (!transparent) {
        gl.rlEnableBackfaceCulling();
        gl.rlEnableDepthMask();
        r.blend(false);
    }
}

test "compression follows off-centre contact and is pinned along the frame" {
    const b: Bend = .{ .push = -0.056, .at = .{ 0.046, -0.025 } };
    try std.testing.expectApproxEqAbs(b.push, b.depth(b.at[0], b.at[1]), 0.00001);
    try std.testing.expect(@abs(b.depth(0, 0)) < @abs(b.push));
    try std.testing.expectEqual(@as(f32, 0), b.depth(0, strings.half_long));
}

test "detached sparks retain their seed and expire by the transient budget" {
    reset();
    defer reset();
    hit(0, .{}, .{ .z = 12 }, .jade, 13, 1);
    launch(&strokes[0], null, .{});
    const sample = bursts[0].sparks;
    hit(0, .{}, .{ .z = 12 }, .jade, 13, 1.01);
    try std.testing.expect(strokes[0].framed);
    hit(0, .{}, .{ .z = 12 }, .jade, 13, 2);
    launch(&strokes[0], null, .{});
    try std.testing.expectEqualDeep(sample, bursts[1].sparks);
    for (sample) |spark| {
        try std.testing.expect(spark.delay + spark.lifetime < ttl);
        try std.testing.expectEqualDeep(spark.at, trace(spark, 0));
    }
}

test "a held ball clears a solid face, reuses the same centre and returns to flight" {
    const saved = tennis.state;
    defer tennis.state = saved;
    reset();
    defer reset();
    tennis.state = .{ .phase = .rally, .hit_age = 0.02, .held_for = 0.06, .since = 1.02 };
    const s = &strokes[0];
    s.born = 1;
    s.last = tennis.state.since;
    s.framed = true;
    s.previous = .{ .centre = .{}, .basis = .world, .style = 4, .wide = 0.16, .tall = 0.135, .own = false };
    const held = contactCentre(0, .{}, 0.091);
    try std.testing.expectApproxEqAbs(@as(f32, 0.107), held.x, 0.00001);
    try std.testing.expectEqual(held, contactCentre(0, .{}, 0.091));
    tennis.state.hit_age = 0.09;
    try std.testing.expectApproxEqAbs(held.x / 2, contactCentre(0, .{}, 0.091).x, 0.00001);
    tennis.state.hit_age = 0.13;
    try std.testing.expectEqual(Vec3{}, contactCentre(0, .{}, 0.091));
}
