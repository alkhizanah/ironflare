// Native port of Ironflare's sword_fx helper. The tip, cutting edge and
// carrier are in metres. Each fighter keeps a clock that stops with its pose.
const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const gl = @import("skygl.zig");
const math = shared.math;
const Vec3 = math.Vec3;
const capacity = 64;
const spacing = 1.0 / 105.0;
const slots = shared.swordroom.max_fighters;
const none = -1000;

pub const Edge = struct {
    base: Vec3,
    tip: Vec3,

    fn mix(a: Edge, b: Edge, t: f32) Edge {
        const base = a.base.lerp(b.base, t);
        // Interpolate rotation without shrinking the blade on fast cuts.
        const u = a.tip.sub(a.base);
        const v = b.tip.sub(b.base);
        const a_dir = u.normalize();
        const b_dir = v.normalize();
        const cosine = a_dir.dot(b_dir);
        const dir = if (cosine > 0.965) a_dir.lerp(b_dir, t).normalize() else blk: {
            const angle = std.math.acos(@max(-1, cosine));
            break :blk a_dir.scale(@sin(angle * (1 - t))).add(b_dir.scale(@sin(angle * t))).normalize();
        };
        return .{ .base = base, .tip = base.add(dir.scale(std.math.lerp(u.length(), v.length(), t))) };
    }
};

// Full Fight Kit, reference frames 0–90 (opening), 91–121 (low
// sweep), 177–226 (rising cut and spin), 241–282 (retreat), 283–312
// (overhead). Use move time and stable fighter slots, never the local camera.
pub const Tone = enum { plasma, flame, water, abyss, venom, ice, flash, bloom, crimson, ink };

pub fn toneFor(weapon: u8) Tone {
    return switch (weapon) {
        0 => .flash,
        1 => .plasma,
        2 => .ice,
        3 => .venom,
        4 => .flame,
        5 => .abyss,
        else => .water,
    };
}

fn lifeOf(tone: Tone) f32 {
    return switch (tone) {
        .flash => 0.44,
        .crimson, .flame => 0.52,
        .plasma, .ice, .venom, .ink => 0.57,
        .bloom, .water, .abyss => 0.60,
    };
}

const longest: f32 = 0.60;

const Sample = struct {
    tone: Tone = .plasma,
    edge: Edge,
    at: f32,
    power: f32,
    crimson: f32 = 0,
    serial: u8 = 0,
    tick: u32 = 0,
    contrast: f32 = 0,
    run: f32 = 0,
};

fn smooth(x: f32) f32 {
    const a = math.clamp01(x);
    return a * a * (3 - 2 * a);
}

fn envelope(t: f32) f32 {
    if (t < 0 or t >= 0.4833) return 0;
    return smooth(t / 0.048) * (1 - smooth((t - 0.20) / 0.2833));
}

fn curve(a: Vec3, b: Vec3, from: Vec3, to: Vec3, t: f32) Vec3 {
    const t2 = t * t;
    const t3 = t2 * t;

    return a.scale(2 * t3 - 3 * t2 + 1).add(from.scale(t3 - 2 * t2 + t)).add(b.scale(3 * t2 - 2 * t3)).add(to.scale(t3 - t2));
}

fn rounded(v: Vec3, limit: f32) Vec3 {
    const long = v.length();

    return if (long > limit) v.scale(limit / long) else v;
}

const History = struct {
    points: [capacity]Sample = undefined,
    count: usize = 0,
    head: usize = 0,
    current: ?Sample = null,
    lead: Vec3 = .{},
    lead_base: Vec3 = .{},
    carrier: Vec3 = .{},
    next: f32 = 0,
    time: f32 = 0,
    visible_until: f32 = none,
    weapon: u8 = 255,
    held: bool = false,
    hit: f32 = none,
    serial: u8 = 0,
    pending: bool = false,
    hit_serial: u8 = 0,
    tick: u32 = 0,
    velocity: Vec3 = .{},
    contrast: f32 = 0,
    strong: bool = false,
    // The steel can stop on a guard between two displayed frames. Keep
    // the light on the edge briefly, without emitting a stationary trail.
    edge_light: f32 = 0,
    rest: f32 = 0,
    heft: f32 = 1,
    bared: bool = false,

    fn append(h: *History, p: Sample) void {
        h.tick +%= 1;
        h.head = if (h.head == 0) capacity - 1 else h.head - 1;
        h.points[h.head] = p;
        h.points[h.head].tick = h.tick;
        h.count = @min(capacity, h.count + 1);
    }

    fn sample(h: *History, edge: Edge, carrier: Vec3, dt: f32, strength: f32, frozen: bool, weapon: u8, held: bool, tone: Tone) void {
        if (h.current) |prev| {
            if (dt < 0 or h.weapon != weapon or h.held != held or h.carrier.distance(carrier) > 1.25) {
                h.* = .{ .serial = h.serial, .rest = h.rest, .heft = h.heft };
            } else if (dt > 0.12 or prev.edge.base.distance(edge.base) > 1.55 or
                prev.edge.tip.sub(prev.edge.base).normalize().dot(edge.tip.sub(edge.base).normalize()) < -0.86)
            {
                // Discard the connection across a skipped pose. A confirmed
                // hit on the new pose still needs its own sheath.
                h.count = 0;
                h.current = null;
                h.velocity = .{};
                h.edge_light = 0;
            }
        }
        h.weapon = weapon;
        h.held = held;
        // IK may continue into the guard for several frames during hit-stop.
        // Freeze a held pose, never connect the moving weapon straight to the
        // last unfrozen point across all of those frames.
        const still = if (h.current) |old| old.edge.tip.distance(edge.tip) < 0.024 and old.edge.base.distance(edge.base) < 0.018 else true;
        const delta = if (frozen and still and !h.pending) 0 else @max(0, @min(dt, 0.12));
        h.time += delta;
        var power: f32 = 0;
        var run: f32 = 0;
        if (h.current) |old| {
            run = old.run + old.edge.tip.distance(edge.tip);
            if (delta > 0.00001) {
                const travel = edge.tip.sub(old.edge.tip).sub(carrier.sub(h.carrier));
                const turn = edge.tip.sub(edge.base).sub(old.edge.tip.sub(old.edge.base));
                h.velocity = travel.scale(1 / delta);
                const speed = @max(travel.length(), 0.72 * turn.length()) / delta;
                const target = smooth((speed - 0.6) / 8.4) * strength;
                power = @max(@min(target, old.power + 26 * delta), old.power - 12 * delta);
            } else power = old.power;
        }
        if (h.pending) {
            h.hit = h.time;
            h.pending = false;
            power = @max(power, 0.76);
        }
        if (strength > 0 and h.time - h.hit < 0.25) power = @max(power, 0.73 * strength * envelope(h.time - h.hit));
        h.edge_light = @max(power, h.edge_light - delta * 6.5, 0.72 * envelope(h.time - h.hit));
        if (power > 0 or h.edge_light > 0.01) h.visible_until = h.time + longest + spacing;
        const colour = if (strength == 0 and h.current != null) h.current.?.tone else tone;
        const latest: Sample = .{ .tone = colour, .edge = edge, .at = h.time, .power = power, .crimson = envelope(h.time - h.hit), .serial = h.serial, .contrast = h.contrast, .run = run };
        if (h.time > h.visible_until) {
            // Keep only the pose before the next active swing while at rest.
            h.count = 0;
            h.next = h.time;
            h.current = latest;
            h.current.?.run = 0;
            h.carrier = carrier;
            return;
        } else if (h.current) |prev| {
            if (prev.serial != h.serial) {
                // Close the previous strip at its true pose. A new move starts
                // a new strip, while old samples continue to age in world space.
                h.append(prev);
                h.next = h.time;
                h.lead = .{};
            } else if (delta > 0 and h.next < h.time) {
                const chord = edge.tip.sub(prev.edge.tip);
                const chord_base = edge.base.sub(prev.edge.base);
                const from = if (prev.run > 0 and h.lead.length() > 0.001) rounded(h.lead.scale(delta), chord.length() * 1.5) else chord;
                const from_base = if (prev.run > 0 and h.lead.length() > 0.001) rounded(h.lead_base.scale(delta), chord_base.length() * 1.5) else chord_base;
                const to = rounded(chord.scale(2).sub(from), chord.length() * 1.5);
                const to_base = rounded(chord_base.scale(2).sub(from_base), chord_base.length() * 1.5);

                h.lead = to.scale(1 / delta);
                h.lead_base = to_base.scale(1 / delta);

                while (h.next < h.time) : (h.next += spacing) {
                    const t = math.clamp01((h.next - prev.at) / delta);
                    var bent = prev.edge.mix(edge, t);
                    const reach = bent.tip.sub(bent.base).length();

                    bent.base = curve(prev.edge.base, edge.base, from_base, to_base, t);
                    bent.tip = bent.base.add(curve(prev.edge.tip, edge.tip, from, to, t).sub(bent.base).normalize().scale(reach));
                    h.append(.{ .tone = prev.tone, .edge = bent, .at = h.next, .power = std.math.lerp(prev.power, power, t), .serial = h.serial, .crimson = envelope(h.next - h.hit), .contrast = std.math.lerp(prev.contrast, h.contrast, t), .run = std.math.lerp(prev.run, run, t) });
                }
            }
        } else {
            h.next = h.time;
        }
        h.carrier = carrier;
        h.current = latest;
    }
};

var histories: [slots]History = @splat(.{});

const Burst = struct { at: Vec3 = .{}, way: Vec3 = .{}, size: f32 = 0.4, age: f32 = 1, life: f32 = 0, seed: f32 = 0, tone: Tone = .plasma };
const burst_cap = 10;
var bursts: [burst_cap]Burst = @splat(.{});
var burst_at: usize = 0;

pub fn burst(at: Vec3, way: Vec3, tone: Tone, size: f32) void {
    if (tone == .flash) return;

    bursts[burst_at] = .{ .at = at, .way = way, .size = size, .tone = tone, .age = 0, .seed = @as(f32, @floatFromInt(burst_at)) * 0.097 + 0.013, .life = switch (tone) {
        .plasma, .crimson => 0.17,
        .flame => 0.26,
        .abyss => 0.30,
        .water, .ice => 0.34,
        .bloom => 0.55,
        else => 0.40,
    } };
    burst_at = (burst_at + 1) % burst_cap;
}

pub fn tick(dt: f32) void {
    for (&bursts) |*b| b.age += dt;
}

fn splash(b: Burst, eye: Vec3) void {
    if (b.age >= b.life or used + 4 > vertices.len) return;
    if (!@import("gfx.zig").sphereVisible(b.at, b.size * 1.5)) return;

    const view = eye.sub(b.at);

    if (view.length() < 0.2) return;

    const n = view.normalize();
    const flat = b.way.sub(n.scale(b.way.dot(n)));
    const x = if (flat.length() > 0.1) flat.normalize() else n.cross(.{ .y = 1 }).normalize();
    const y = n.cross(x);
    const shift: f32 = switch (b.tone) {
        .plasma, .crimson, .abyss => 0,
        else => 0.62,
    };
    const at = b.at.sub(eye).add(x.scale(b.size * shift));
    const spots = [4][2]f32{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } };

    for (spots, vertices[used..][0..4]) |uv, *v| {
        const p = at.add(x.scale((uv[0] * 2 - 1) * b.size)).add(y.scale((uv[1] * 2 - 1) * b.size));

        v.* = .{ .at = .{ p.x, p.y, p.z }, .uv = .{ uv[0], uv[1], math.clamp01(b.age / b.life) }, .data = .{ 255, 0, 184, pack(b.seed) }, .tint = baseTint(b.tone, false), .style = .{ 0, @as(u8, @backingInt(b.tone)) * 4, 0, 0 } };
    }

    used += 4;
}

pub fn reset() void {
    for (&histories) |*h| h.* = .{};
    bursts = @splat(.{});
}

pub fn clear(slot: u8) void {
    if (slot < slots) histories[slot] = .{};
}

pub fn hit(slot: u8, serial: u8, last: bool) void {
    if (slot >= slots) return;
    const h = &histories[slot];
    if (h.hit_serial == serial and h.strong == last and (h.pending or h.time - h.hit < 0.45)) return;
    h.hit_serial = serial;
    h.strong = last;
    h.pending = true;
}

pub fn sample(slot: u8, edge: Edge, carrier: Vec3, dt: f32, strength: f32, frozen: bool, weapon: u8, held: bool, serial: u8, tone: Tone) void {
    const h = &histories[slot];
    // Stop applying an earlier hit to newly authored whiffs. Samples already
    // in the wake retain their own contact time for the remainder of the fade.
    if (serial != h.serial) {
        h.serial = serial;
        h.hit = none;
        h.velocity = .{};
    }
    if (h.pending and h.hit_serial != serial) h.pending = false;
    // The same thrust can be gold on both fighters. Separate overlapping
    // cuts with a cooler, airier rim on one side, keeping each move's hue.
    var overlap: f32 = 0;
    if (strength > 0) {
        for (histories[0..slot]) |*other| {
            const p = other.current orelse continue;
            if (p.tone == tone and p.power > 0.20 and p.edge.base.distance(edge.base) < 2.7) {
                overlap = 1;
                break;
            }
        }
    }
    h.contrast += (overlap - h.contrast) * math.clamp01(dt * 24);
    h.sample(edge, carrier, dt, strength, frozen, weapon, held, tone);
}

pub fn kindle(slot: u8, level: f32) void {
    if (slot < slots) histories[slot].rest = level;
}

pub var stoked: [slots][2]f32 = @splat(@splat(0));

pub fn stoke(slot: u8, level: f32, lit: f32) void {
    if (slot < slots) stoked[slot] = .{ level, lit };
}

pub fn steelSheets() [5]gl.Id {
    return .{ if (silk) |tex| tex.id else 0, sheetIds[0], sheetIds[4], sheetIds[5], sheetIds[7] };
}

pub fn weigh(slot: u8, heft: f32) void {
    if (slot < slots) histories[slot].heft = heft;
}

pub fn lightOf(slot: u8) f32 {
    return if (slot < slots) histories[slot].edge_light else 0;
}

pub fn toneOf(slot: u8) Tone {
    if (slot >= slots) return .plasma;

    return (histories[slot].current orelse return .plasma).tone;
}

pub fn velocity(slot: u8) Vec3 {
    return if (slot < slots) histories[slot].velocity else .{};
}

const Vertex = extern struct {
    at: [3]f32,
    uv: [3]f32,
    data: [4]u8,
    tint: [4]u8,
    style: [4]u8,
};
const Pair = [2]Vertex;
const lanes = if (assets.mobile) 2 else 4;
const quad_cap = slots * (3 * capacity * (lanes + 1) + 2 * (capacity / 3) + 6) + burst_cap;
var vertices: [quad_cap * 4]Vertex = undefined;
var used: usize = 0;

fn pack(x: f32) u8 {
    return @intFromFloat(255 * math.clamp01(x) + 0.5);
}

pub fn colourOf(tone: Tone) [3]u8 {
    return switch (tone) {
        .plasma => .{ 34, 128, 255 },
        .flame => .{ 255, 104, 24 },
        .water => .{ 28, 112, 255 },
        .abyss => .{ 132, 40, 255 },
        .venom => .{ 10, 132, 84 },
        .ice => .{ 92, 184, 246 },
        .flash => .{ 255, 212, 62 },
        .bloom => .{ 222, 44, 112 },
        .crimson => .{ 236, 18, 40 },
        .ink => .{ 34, 34, 44 },
    };
}

fn baseTint(tone: Tone, held: bool) [4]u8 {
    const colour = colourOf(tone);

    return .{ colour[0], colour[1], colour[2], if (held) 255 else 0 };
}

fn bare(tone: Tone) u8 {
    return switch (tone) {
        .plasma => 0,
        .flash => 245,
        .flame => 110,
        .crimson, .venom => 205,
        .abyss, .water => 215,
        .ice, .bloom => 235,
        else => 255,
    };
}

fn pair(eye: Vec3, edge: Edge, v: f32, power: f32, red: f32, sheath: bool, tint: [4]u8) Pair {
    const data = [4]u8{ pack(power), pack(red), if (sheath) 255 else 0, 255 };
    // gfx.eyeProjection expects coordinates relative to the gameplay camera.
    const a = edge.base.sub(eye);
    const b = edge.tip.sub(eye);
    return .{
        .{ .at = .{ a.x, a.y, a.z }, .uv = .{ 0, v, 0 }, .data = data, .tint = tint, .style = @splat(0) },
        .{ .at = .{ b.x, b.y, b.z }, .uv = .{ 1, v, 0 }, .data = data, .tint = tint, .style = @splat(0) },
    };
}

fn quad(a: Pair, b: Pair) void {
    if (used >= vertices.len or (a[0].data[0] == 0 and b[0].data[0] == 0 and a[0].data[2] < 250)) return;
    vertices[used..][0..4].* = .{ a[0], a[1], b[0], b[1] };
    used += 4;
}

// Give the outer strands room to dissolve before the actual mesh edge.
fn section(eye: Vec3, path: Edge, age: f32, p: Sample, held: bool) Pair {
    const d = path.tip.sub(path.base);
    var ends = pair(eye, .{ .base = path.base, .tip = path.tip.add(d.scale(0.19)) }, age, p.power, p.crimson, false, baseTint(p.tone, held));
    ends[1].uv[0] = 1.19;
    for (&ends) |*v| {
        v.data[3] = pack(p.contrast);
        v.uv[2] = p.run;
        v.style[2] = pack(d.length() * 0.5);
        if (!held) {
            const far = @sqrt(v.at[0] * v.at[0] + v.at[1] * v.at[1] + v.at[2] * v.at[2]);

            v.data[0] = pack(p.power * (0.74 + 0.26 * smooth((far - 1.7) / 1.8)));
        }
        v.data[2] = @as(u8, @backingInt(p.tone)) * 4;
    }
    return ends;
}

// Sparse anchors belong to the fixed-rate history. Advect each cloud and
// fleck independently of the live edge, without a second pool or draw.
fn mist(eye: Vec3, at: Vec3, axis: Vec3, across: Vec3, p: Sample, held: bool, strength: f32, layer: u8) void {
    if (layer < 200) switch (p.tone) {
        .plasma, .bloom, .flash, .flame, .ice, .crimson, .venom, .water => return,
        else => {},
    };

    var tint = baseTint(p.tone, held);

    if (p.tone == .abyss and layer < 200) tint[0..3].* = .{ 46, 14, 104 };

    var ends: [2]Pair = undefined;
    for (&ends, 0..) |*row, i| {
        const center = if (i == 0) at.sub(across) else at.add(across);
        row.* = pair(eye, .{ .base = center.sub(axis), .tip = center.add(axis) }, @floatFromInt(i), strength, p.crimson, false, tint);
        for (row) |*vert| {
            vert.data[2] = layer;
            if (layer > 200) {
                vert.style[0] = bare(p.tone);
                vert.style[1] = @as(u8, @backingInt(p.tone)) * 4;
            }
            vert.data[3] = @truncate(p.tick *% 89);
        }
    }
    quad(ends[0], ends[1]);
}

// The swept surface doubles back when both neighbouring poses project
// onto the same side of this blade. A full-opacity row at that silhouette
// produces a hard diagonal even with perfectly soft UV edges.
fn foldWeights(h: *const History, eye: Vec3, live: Sample) [capacity]f32 {
    var weight: [capacity]f32 = @splat(1);
    var newer = live;
    for (0..h.count -| 1) |j| {
        const row = h.points[(h.head + j) % capacity];
        const older = h.points[(h.head + j + 1) % capacity];
        defer newer = row;
        if (row.serial != older.serial or row.serial != newer.serial) continue;
        const normal = row.edge.tip.sub(row.edge.base).cross(eye.sub(row.edge.base));
        const high = newer.edge.tip.sub(row.edge.tip).dot(normal);
        const low = older.edge.tip.sub(row.edge.tip).dot(normal);
        const inside = newer.edge.base.sub(row.edge.base).dot(normal);
        const outside = older.edge.base.sub(row.edge.base).dot(normal);
        if (high * low <= 0 and (high + inside) * (low + outside) <= 0) continue;
        // Keep the detached mist, but dissolve the contact sheet on both sides.
        weight[j] = 0;
        if (j > 0) weight[j - 1] = @min(weight[j - 1], 0.48);
        weight[j + 1] = @min(weight[j + 1], 0.48);
    }
    return weight;
}

const Row = struct { path: Edge, age: f32, sample: Sample };
const Lean = struct { side: f32 = 1, wide: f32 = 0 };

fn breadth(tone: Tone) f32 {
    return switch (tone) {
        .flash => 0.70,
        .flame, .crimson => 0.78,
        .bloom, .venom, .plasma, .ice => 0.86,
        .abyss, .ink => 0.92,
        .water => 0.98,
    };
}

fn apparent(path: Edge, way: Vec3, eye: Vec3) struct { side: Vec3, across: f32, open: f32 } {
    const cross = way.cross(eye.sub(path.tip).normalize());
    const open = cross.length();
    const side = if (open > 0.001) cross.scale(1 / open) else Vec3{};

    return .{ .side = side, .across = path.tip.sub(path.base).dot(side), .open = open };
}

const Strokes = struct { side: [capacity]f32 = @splat(1), show: [capacity]f32 = @splat(1), turn: [capacity]bool = @splat(false) };

fn strokes(h: *const History, eye: Vec3) Strokes {
    var out: Strokes = .{};
    var newer = h.current orelse return out;
    var heading: ?Vec3 = null;
    var first: usize = 0;
    var sum: f32 = 0;
    var long: f32 = 0;

    for (0..h.count) |j| {
        const p = h.points[(h.head + j) % capacity];
        const step = newer.edge.tip.sub(p.edge.tip);
        const moved = step.length() > 0.004;
        const way = if (moved) step.normalize() else heading orelse Vec3{};
        const turned = p.serial != newer.serial or (moved and heading != null and way.dot(heading.?) < 0.25);

        if (turned) {
            @memset(out.side[first..j], if (sum < 0) -1 else 1);
            @memset(out.show[first..j], if (first == 0) smooth((long - 0.4) / 1.2) else smooth((long - 1.1) / 1.3));
            long = 0;
            out.turn[j] = true;
            first = j;
            sum = 0;
        }

        if (moved) {
            if (p.serial == newer.serial) sum += apparent(p.edge, way, eye).across * step.length();
            if (p.serial == newer.serial) long += step.length();
            heading = way;
        }

        newer = p;
    }

    @memset(out.side[first..h.count], if (sum < 0) -1 else 1);
    @memset(out.show[first..h.count], if (first == 0) smooth((long - 0.4) / 1.2) else smooth((long - 1.1) / 1.3));

    if (h.count < 2) return out;

    var reach: [capacity]f32 = @splat(0);

    for (1..h.count) |j| {
        const a = h.points[(h.head + j - 1) % capacity];
        const b = h.points[(h.head + j) % capacity];

        reach[j] = if (out.turn[j] or a.serial != b.serial) 0 else reach[j - 1] + a.edge.tip.distance(b.edge.tip);
    }

    var whole: f32 = 0;

    for (0..h.count) |k| {
        const j = h.count - 1 - k;

        whole = @max(whole, reach[j]);

        const leading = blk: {
            for (1..j + 1) |i| if (out.turn[i]) break :blk false;

            break :blk true;
        };

        out.show[j] *= smooth((whole - reach[j]) / 0.7);

        if (!leading) out.show[j] *= smooth(reach[j] / 0.45);
        if (reach[j] == 0) whole = 0;
    }

    return out;
}

fn flowed(path: Edge, way: Vec3, eye: Vec3, age: f32, p: Sample, lean: Lean) Edge {
    const grown = smooth(age / 0.20);
    const seen = apparent(path, way, eye);
    const want = lean.wide * grown * seen.open;
    const short = want - lean.side * seen.across;
    const lack = 0.5 * (short + @sqrt(short * short + 0.14)) * grown;
    const out = path.tip.sub(path.base).normalize();
    var tip = path.tip.add(seen.side.scale(lean.side * lack * 0.55)).add(out.scale(0.30 * lean.wide * grown));
    var base = path.base.sub(seen.side.scale(lean.side * lack * 0.45));
    const old = age * age;
    const a = @sin(p.run * 2.9 + 1.3);
    const b = @sin(p.run * 6.7 + 4.1);

    switch (p.tone) {
        .flame => {
            const up: Vec3 = .{ .y = (0.26 + 0.10 * a) * std.math.pow(f32, age, 1.4) };

            tip = tip.add(up).add(out.scale(0.05 * b * age));
            base = base.add(up.scale(0.7));
        },
        .water => {
            tip = tip.add(out.scale((0.13 + 0.06 * a) * grown)).add(.{ .y = -0.26 * old });
            base = base.add(out.scale(0.10 * grown)).add(.{ .y = -0.34 * old });
        },
        .venom => {
            tip = tip.add(.{ .y = -(0.20 + 0.10 * a + 0.09 * b) * old });
            base = base.add(.{ .y = -(0.32 + 0.12 * b) * old });
        },
        .abyss => {
            const mid = tip.lerp(base, 0.35);

            tip = tip.lerp(mid, 0.45 * old).add(out.scale(0.03 * a * age));
            base = base.lerp(mid, 0.45 * old);
        },
        .bloom, .plasma => {
            const swell = seen.side.scale(0.055 * age * a).add(.{ .y = 0.05 * age * b });

            tip = tip.add(swell);
            base = base.add(swell.scale(-0.8));
        },
        .ink => tip = tip.add(out.scale((0.07 + 0.05 * a) * grown)).add(.{ .y = -0.05 * old }),
        .ice, .flash, .crimson => {},
    }

    return .{ .base = base, .tip = tip };
}

fn halfway(a: Vertex, b: Vertex, t: f32) Vertex {
    var v = a;

    for (&v.at, b.at) |*x, y| x.* += (y - x.*) * t;
    for (&v.uv, b.uv) |*x, y| x.* += (y - x.*) * t;
    v.data[0] = @intFromFloat(std.math.lerp(@as(f32, @floatFromInt(a.data[0])), @as(f32, @floatFromInt(b.data[0])), t));

    return v;
}

fn rounding(h: *const History, cuts: *const Strokes) [capacity]Edge {
    var out: [capacity]Edge = undefined;

    for (0..h.count) |j| out[j] = h.points[(h.head + j) % capacity].edge;

    if (h.count < 3) return out;

    var soft: [capacity]f32 = @splat(0);
    var from: f32 = 0;

    for (1..h.count) |j| {
        from = if (cuts.turn[j]) 0 else from + 1;
        soft[j] = @min(0.5, from * 0.06);
    }

    from = 0;

    for (1..h.count) |k| {
        const j = h.count - k;

        soft[j] = @min(soft[j], from * 0.06);
        from = if (cuts.turn[j]) 0 else from + 1;
    }

    for (0..16) |_| {
        var newer = out[0];

        for (1..h.count - 1) |j| {
            const here = h.points[(h.head + j) % capacity].serial;
            const own = out[j];

            defer newer = own;

            if (h.points[(h.head + j - 1) % capacity].serial != here or h.points[(h.head + j + 1) % capacity].serial != here) continue;

            const mid = own.mix(newer.mix(out[j + 1], 0.5), soft[j]);

            out[j] = .{ .base = mid.base, .tip = mid.base.add(mid.tip.sub(mid.base).normalize().scale(own.tip.distance(own.base))) };
        }
    }

    return out;
}

fn gust(a: Pair) Pair {
    var out: Pair = .{ halfway(a[0], a[1], 0.30), halfway(a[0], a[1], 1.34) };

    for (&out, 0..) |*v, i| {
        v.uv[0] = @floatFromInt(i);
        v.style[1] = v.data[2];
        v.data[2] = 40;
    }

    return out;
}

fn sheet(a: Pair, b: Pair) void {
    for (0..lanes) |i| {
        const from = @as(f32, @floatFromInt(i)) / lanes;
        const to = @as(f32, @floatFromInt(i + 1)) / lanes;

        quad(.{ halfway(a[0], a[1], from), halfway(a[0], a[1], to) }, .{ halfway(b[0], b[1], from), halfway(b[0], b[1], to) });
    }

    quad(gust(a), gust(b));
}

fn between(eye: Vec3, before: Edge, a: Row, b: Row, after: Edge, held: bool, first: Pair, last: Pair) void {
    const u = a.path.tip.sub(a.path.base);
    const v = b.path.tip.sub(b.path.base);
    const angle = std.math.acos(std.math.clamp(u.normalize().dot(v.normalize()), -1, 1));
    const parts: usize = @intFromFloat(std.math.clamp(@ceil(angle / 0.075), 1, 5));
    const chord = b.path.tip.sub(a.path.tip);
    const chord_base = b.path.base.sub(a.path.base);
    const from = rounded(b.path.tip.sub(before.tip).scale(0.5), chord.length() * 1.4);
    const to = rounded(after.tip.sub(a.path.tip).scale(0.5), chord.length() * 1.4);
    const from_base = rounded(b.path.base.sub(before.base).scale(0.5), chord_base.length() * 1.4);
    const to_base = rounded(after.base.sub(a.path.base).scale(0.5), chord_base.length() * 1.4);
    var row = first;

    for (1..parts) |i| {
        const t = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(parts));
        const base = curve(a.path.base, b.path.base, from_base, to_base, t);
        const way = curve(a.path.tip, b.path.tip, from, to, t).sub(base).normalize();
        var mid = b.sample;

        mid.power = std.math.lerp(a.sample.power, b.sample.power, t);
        mid.crimson = std.math.lerp(a.sample.crimson, b.sample.crimson, t);
        mid.contrast = std.math.lerp(a.sample.contrast, b.sample.contrast, t);
        mid.run = std.math.lerp(a.sample.run, b.sample.run, t);

        const next = section(eye, .{ .base = base, .tip = base.add(way.scale(std.math.lerp(u.length(), v.length(), t))) }, std.math.lerp(a.age, b.age, t), mid, held);

        sheet(row, next);
        row = next;
    }

    sheet(row, last);
}

fn build(h: *const History, eye: Vec3, heat: [2]f32) void {
    const current = h.current orelse return;
    const red = current.crimson;
    const tint = baseTint(current.tone, h.held);
    const coverage = foldWeights(h, eye, current);
    var last = section(eye, current.edge, 0, current, h.held);
    var prev = current;
    var row: Row = .{ .path = current.edge, .age = 0, .sample = current };
    var before = current.edge;
    var travel: f32 = 0;
    const cuts = strokes(h, eye);
    const eased = rounding(h, &cuts);
    const span = breadth(current.tone) * h.heft * (if (h.held) @as(f32, 0.5) else 1);
    var course: Vec3 = h.velocity.normalize();
    const extent = std.math.lerp(@as(f32, if (h.held) 7.0 else 16.0), 13.0, smooth((current.run - 4.2) / 2.6));
    var heading: ?Vec3 = null;
    var straight: f32 = 1;
    var flat: f32 = 1;
    var disconnected: f32 = none;
    var clouds: [capacity / 3]Sample = undefined;
    var count: usize = 0;
    for (0..h.count) |j| {
        const p = h.points[(h.head + j) % capacity];
        const elapsed = h.time - p.at;
        if (elapsed >= longest + spacing) break;
        const life = lifeOf(p.tone);
        const same = prev.serial == p.serial;
        var path = eased[j];
        const step = prev.edge.tip.sub(p.edge.tip);
        if (same and !cuts.turn[j]) travel += step.length() else travel = 0;
        if (!same) {
            heading = null;
            straight = 1;
        } else if (step.length() > 0.004) {
            const way = step.normalize();

            straight = @min(1, straight + 0.22);
            if (heading) |was| straight = @min(straight, smooth((way.dot(was) - 0.60) / 0.32));

            heading = way;
            course = if (course.length() > 0.5 and !cuts.turn[j]) course.lerp(way, 0.5).normalize() else way;
        }
        const age = math.clamp01(@max(elapsed / life, travel / extent));
        // A move interrupted by a parry has no live blade at the front of
        // its old strip. Feather that exposed cut back into the cloud.
        if (!same) disconnected = p.at;
        var visible = p;
        visible.power *= coverage[j] * straight * cuts.show[j] * smooth((p.power - 0.22) / 0.5);
        if (disconnected != none) visible.power *= smooth((disconnected - p.at) / 0.037);
        path = flowed(path, course, eye, age, visible, .{ .side = cuts.side[j], .wide = span });
        if (same) {
            const wide = row.path.tip.sub(row.path.base);
            const view = eye.sub(path.tip);
            const outer = path.tip.sub(row.path.tip).cross(wide).dot(view);
            const inner = path.base.sub(row.path.base).cross(wide).dot(view);
            const whole = @abs(outer) + @abs(inner);

            flat = @min(1, flat + 0.30);
            if (outer * inner < 0 and whole > 0.00001) flat = @min(flat, 1 - smooth((@abs(inner) / whole - 0.16) / 0.22));
        } else flat = 1;
        visible.power *= flat;
        const next = section(eye, path, age, visible, h.held);
        if (same) {
            if (last[0].uv[1] < 1) {
                var after = path;

                if (j + 1 < h.count) {
                    const older = h.points[(h.head + j + 1) % capacity];

                    if (older.serial == p.serial) after = .{ .base = path.base.add(older.edge.base.sub(p.edge.base)), .tip = path.tip.add(older.edge.tip.sub(p.edge.tip)) };
                }

                between(eye, before, row, .{ .path = path, .age = age, .sample = visible }, after, h.held, last, next);
            }
            if (p.tick % 3 == 0 and p.power > 0.1 and age < 1 and count < clouds.len) {
                const seed = @as(f32, @floatFromInt(p.tick *% 73 % 101)) / 100;
                const tangent = step.scale(1 / @max(spacing, prev.at - p.at));
                const drift = tangent.scale(@min(0.19, 3.0 / @max(tangent.length(), 0.01)));
                const center = path.base.lerp(path.tip, 0.34 + 0.64 * seed).add(drift.scale(elapsed * 0.45)).add(.{ .y = elapsed * 0.47 });
                clouds[count] = .{ .edge = .{ .base = center, .tip = center.add(drift) }, .tone = p.tone, .tick = p.tick, .at = age, .crimson = p.crimson, .power = p.power };
                count += 1;
            }
        }
        before = if (same) row.path else path;
        row = .{ .path = path, .age = age, .sample = visible };
        last = next;
        prev = p;
    }
    for (clouds[0..count]) |c| {
        const center = c.edge.base;
        const view = eye.sub(center).normalize();
        const drift = c.edge.tip.sub(center);
        var side = view.cross(drift).normalize();
        if (side.length() < 0.1) side = view.cross(.{ .y = 1 }).normalize();
        const along = side.cross(view);
        const k = c.power * smooth(c.at / 0.12) * (1 - smooth(c.at));
        const size = (if (h.held) @as(f32, 0.165) else 0.245) * (0.76 + 0.62 * c.at);
        mist(eye, center, along.scale(size * 1.32), side.scale(size), c, h.held, k, 96);
        const fleck = center.add(drift.scale(c.at * 0.062)).add(side.scale(if (c.tick % 2 == 0) size * 0.46 else -size * 0.64));
        if (c.tick % 2 == 0) continue;
        const width = @min(0.008, 0.002 + eye.distance(center) * 0.0009);
        mist(eye, fleck, along.scale(width + 0.014 * drift.length()), side.scale(width), c, h.held, k * k, 160);
    }
    const light = if (h.bared) @max(h.edge_light, h.rest) else @max(h.edge_light, h.rest);
    if (light < 0.01) return;
    const edge = current.edge;
    const axis = edge.tip.sub(edge.base);
    if (axis.length() < 0.001) return;
    const view = eye.sub(edge.base.lerp(edge.tip, 0.5)).normalize();
    const cross = axis.normalize().cross(view);
    const radius = (if (h.held) @as(f32, 0.098) else 0.14) * (0.72 + 1.06 * light) + @min(0.045, eye.distance(edge.base) * 0.004);
    const lift = view.scale(if (h.held) 0.021 else 0.031);
    const root = edge.base.add(lift);
    const tip = edge.tip.add(lift);
    if (cross.length() < 0.42) {
        // Projecting down the blade degenerates a strip into a line.
        const at = if (axis.dot(view) > 0) tip else root;
        const side = view.cross(if (@abs(view.y) > 0.95) Vec3{ .x = 1 } else Vec3{ .y = 1 }).normalize().scale(radius);
        mist(eye, at, side, view.cross(side), current, h.held, light * (1 - smooth(cross.length() / 0.42)), 208);
    }
    if (cross.length() < 0.001) return;
    // Overlapping camera-facing wisps wrap the live axis. Each fades in
    // and out on a separate clock, hiding the leading seam of the sweep.
    const lateral = cross.normalize();
    const along = view.cross(lateral);
    if (!h.bared) for (0..4) |j| {
        const n: f32 = @floatFromInt(j);
        const t = @mod(h.time * 2.9 + n * 0.618, 1);
        const shift = (t - 0.5) * 0.16;
        const at = root.lerp(tip, 0.16 + n * 0.23 + shift).add(lateral.scale(shift * radius * 3));
        const size = radius * (0.74 + 0.47 * t);
        if (h.edge_light < 0.12) break;
        var cloud = current;
        cloud.tick = @intCast(7 * j + 3);
        mist(eye, at, along.scale(size * 1.33), lateral.scale(size), cloud, h.held, h.edge_light * 4 * t * (1 - t), 96);
    };
    const width = lateral.scale(if (h.held) 0.19 else 0.28);
    const low = root.sub(axis.scale(0.02));
    const high = tip.add(axis.scale(0.10));
    const swept = std.math.clamp(-h.velocity.dot(lateral) / 11, -1, 1);
    var rows = [2]Pair{ pair(eye, .{ .base = low.sub(width), .tip = high.sub(width) }, 0, light, red, true, tint), pair(eye, .{ .base = low.add(width), .tip = high.add(width) }, 1, light, red, true, tint) };

    for (&rows) |*sides| {
        for (sides) |*v| {
            v.style[0] = bare(current.tone);
            v.style[1] = @as(u8, @backingInt(current.tone)) * 4;
            v.style[2] = pack(axis.length() * 0.5);
            v.style[3] = pack(lateral.y * 0.5 + 0.5);
            v.data[3] = pack(swept * 0.5 + 0.5);
            v.data[2] = if (h.held) 255 else 250;
            v.data[0] = pack(heat[0]);
            v.data[1] = pack(heat[1]);
        }

        sides[0].uv[0] = -0.02;
        sides[1].uv[0] = 1.10;
    }

    quad(rows[0], rows[1]);
}

pub fn prepare(eye: Vec3) bool {
    used = 0;
    if (program == 0) return false;
    for (&histories, 0..) |*h, i| {
        h.bared = bared[i];
        if (h.time > h.visible_until and h.rest < 0.01) continue;
        const current = h.current orelse continue;
        if (!h.held and !@import("gfx.zig").sphereVisible(current.edge.base, 2.8)) continue;
        build(h, eye, stoked[i]);
    }
    for (bursts) |b| splash(b, eye);
    return used != 0;
}

// skygl supplies the 330 or GLES 300 header. The kit uniforms for tint are
// vertex attributes so all eight weapons share the same draw and smoke mask.
const vs =
    \\layout(location=0) in highp vec3 vertexPosition;
    \\layout(location=1) in highp vec3 vertexTexCoord;
    \\layout(location=2) in vec4 vertexColor;
    \\layout(location=3) in vec4 weapon;
    \\layout(location=4) in vec4 style;
    \\uniform highp mat4 mvp;
    \\out highp vec3 uv;
    \\out vec4 styleFX;
    \\out vec4 dataFX;
    \\out vec3 baseTint;
    \\out highp vec3 from;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    from = vertexPosition;
    \\    dataFX = vertexColor;
    \\    styleFX = style;
    \\    baseTint = weapon.rgb;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * (0.06 * weapon.w);
    \\}
;
const fs = @embedFile("sworddata/sweep.fs");
var program: gl.Id = 0;
var texture: ?rl.Texture2D = null;
var silk: ?rl.Texture2D = null;
var firetrail: gl.Id = 0;
var fireline: gl.Id = 0;
const sheetNames = [_][:0]const u8{ "plasma", "water", "voids", "venom", "frost", "bolts", "petals", "streaks", "inks" };
const sheetFiles = [_][]const u8{
    @embedFile("sworddata/plasma.png"),
    @embedFile("sworddata/water.png"),
    @embedFile("sworddata/void.png"),
    @embedFile("sworddata/venom.png"),
    @embedFile("sworddata/frost.png"),
    @embedFile("sworddata/bolts.png"),
    @embedFile("sworddata/petals.png"),
    @embedFile("sworddata/streaks.png"),
    @embedFile("sworddata/ink.png"),
};
var sheetIds: [sheetNames.len]gl.Id = @splat(0);
var array: gl.Id = 0;
var stream: gl.Id = 0;
var order: gl.Id = 0;
var matrix: c_int = -1;
var params: c_int = -1;
var light_at: [3]c_int = @splat(-1);
pub const Light = struct { sun: Vec3 = .{ .y = 1 }, color: [3]f32 = .{ 1, 1, 1 }, sky: [3]f32 = .{ 0.3, 0.35, 0.4 }, night: f32 = 0 };
pub var bared: [slots]bool = @splat(false);

fn tiled(png: []const u8) ?rl.Texture2D {
    const image = rl.LoadImageFromMemory(".png", png.ptr, @intCast(png.len));

    defer rl.UnloadImage(image);

    if (image.data == null) return null;

    var picture = rl.LoadTextureFromImage(image);

    if (picture.id == 0) return null;

    rl.GenTextureMipmaps(&picture);
    rl.SetTextureFilter(picture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(picture, rl.TEXTURE_WRAP_REPEAT);

    return picture;
}

pub fn heats(png: []const u8, repeat: bool) gl.Id {
    var image = rl.LoadImageFromMemory(".png", png.ptr, @intCast(png.len));

    defer rl.UnloadImage(image);

    if (image.data == null or (image.format != rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA and image.format != rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)) return 0;
    if (assets.mobile) rl.ImageResize(&image, @divTrunc(image.width, 2), @divTrunc(image.height, 2));

    const id = gl.genTexture();

    gl.bind(0, gl.flat, id);

    if (image.format == rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA) gl.image2(gl.flat, gl.rg8, image.width, image.height, gl.rg, gl.byte, image.data) else gl.image2(gl.flat, gl.rgba8, image.width, image.height, gl.rgba, gl.byte, image.data);

    gl.mipmaps(gl.flat);
    gl.filter(gl.flat, true, repeat);
    gl.param(gl.flat, 0x813d, 3);
    gl.bind(0, gl.flat, 0);

    return id;
}

pub fn warm() void {
    if (program != 0) return;
    program = gl.program(&.{vs}, &.{fs});
    if (program == 0) {
        std.log.err("Sword sweep shader failed to load", .{});
        return;
    }
    texture = tiled(@embedFile("sworddata/smoke.png")) orelse return drop();
    silk = tiled(@embedFile("sworddata/silk.png")) orelse return drop();
    firetrail = heats(@embedFile("sworddata/firetrail.png"), true);

    fireline = heats(@embedFile("sworddata/fireline.png"), true);

    for (&sheetIds, sheetFiles) |*id, png| id.* = heats(png, true);

    if (firetrail == 0 or fireline == 0 or std.mem.findScalar(gl.Id, &sheetIds, 0) != null) return drop();

    gl.use(program);
    matrix = gl.locate(program, "mvp");
    params = gl.locate(program, "phaseGain");
    for (&light_at, [_][:0]const u8{ "sunDir", "sunCol", "skyCol" }) |*at, name| at.* = gl.locate(program, name);
    gl.set1i(gl.locate(program, "texture0"), 0);
    gl.set1i(gl.locate(program, "silk"), 1);
    gl.set1i(gl.locate(program, "firetrail"), 2);
    gl.set1i(gl.locate(program, "fireline"), 3);

    for (sheetNames, 4..) |name, i| gl.set1i(gl.locate(program, name), @intCast(i));

    gl.use(0);
    var indices: [quad_cap * 6]u16 = undefined;
    for (0..quad_cap) |i| {
        const n: u16 = @intCast(4 * i);
        indices[6 * i ..][0..6].* = .{ n, n + 1, n + 2, n + 2, n + 1, n + 3 };
    }
    array = gl.genArray();
    gl.array(array);
    stream = gl.buffer(gl.vertices, std.mem.sliceAsBytes(vertices[0..4]));
    gl.attribute(0, 3, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "at"));
    gl.attribute(1, 3, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "uv"));
    gl.attribute(2, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "data"));
    gl.attribute(3, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "tint"));
    gl.attribute(4, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "style"));
    order = gl.buffer(gl.indices, std.mem.sliceAsBytes(&indices));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
}

pub fn drop() void {
    if (texture) |tex| rl.UnloadTexture(tex);
    if (silk) |tex| rl.UnloadTexture(tex);
    texture = null;
    silk = null;
    gl.dropTexture(&firetrail);
    gl.dropTexture(&fireline);

    for (&sheetIds) |*id| gl.dropTexture(id);

    gl.dropProgram(&program);
    gl.dropArray(&array);
    gl.dropBuffer(&stream);
    gl.dropBuffer(&order);
    reset();
}

pub fn sheets() void {
    if (silk) |tex| gl.bind(1, gl.flat, tex.id);
    if (texture) |tex| gl.bind(0, gl.flat, tex.id);
}

// Runs within swordfx's depth-tested transparent pass. It owns GL restoration.
pub fn draw(project: *const [16]f32, seconds: f32, light: Light) void {
    if (used == 0) return;
    gl.blendMode(1, 0x0303); // Premultiplied smoke plus local emission.
    gl.use(program);
    gl.setMatrix(matrix, project);
    gl.set4(params, &.{.{ @mod(seconds * 0.34, 1), 1.0, @mod(seconds, 128), 0 }});
    gl.set4(light_at[0], &.{.{ light.sun.x, light.sun.y, light.sun.z, light.night }});
    gl.set3(light_at[1], &.{light.color});
    gl.set3(light_at[2], &.{light.sky});

    for (sheetIds, 4..) |id, i| gl.bind(@intCast(i), gl.flat, id);

    gl.bind(3, gl.flat, fireline);
    gl.bind(2, gl.flat, firetrail);
    gl.bind(1, gl.flat, silk.?.id);
    gl.bind(0, gl.flat, texture.?.id);
    gl.array(array);
    gl.refill(stream, std.mem.sliceAsBytes(vertices[0..used]));
    gl.drawElements(0, @intCast(used / 4 * 6), false);
    gl.array(0);
}

fn testEdge(t: f32) Edge {
    return .{ .base = .{ .x = 0.1 }, .tip = .{ .x = @cos(t * 12), .y = @sin(t * 12) } };
}

test "sweep: hold, duplicate contacts and a whiff cannot recolor older steel" {
    reset();
    defer reset();
    const dt: f32 = 1.0 / 60.0;
    const h = &histories[0];
    for (0..8) |i| sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 7, .plasma);
    hit(0, 7, false);
    sample(0, testEdge(8 * dt), .{}, dt, 1, true, 0, false, 7, .plasma);
    const born = h.hit;
    const n = h.count;
    used = 0;
    build(h, .{ .z = 3 }, .{ 0, 0 });
    try std.testing.expect(used > 4);
    try std.testing.expectEqual(@as(f32, -3), vertices[0].at[2]);
    try std.testing.expectEqual(@as(u8, 0), vertices[0].data[1]);
    try std.testing.expectEqual(@as(u8, 0), vertices[2].data[1]);
    hit(0, 7, false);
    for (0..5) |_| sample(0, testEdge(8 * dt), .{}, dt, 1, true, 0, false, 7, .plasma);
    try std.testing.expectEqual(born, h.time);
    try std.testing.expectEqual(n, h.count);
    for (0..4) |i| sample(0, testEdge((9 + @as(f32, @floatFromInt(i))) * dt), .{}, dt, 1, false, 0, false, 7, .plasma);
    try std.testing.expectEqual(@as(f32, 1), envelope(h.time - h.hit));
    sample(0, testEdge(13 * dt), .{}, dt, 1, false, 0, false, 8, .plasma);
    try std.testing.expectEqual(@as(f32, 0), envelope(h.time - h.hit));
    try std.testing.expectEqual(@as(f32, 0), envelope(0.484));
}

test "sweep: bounded resampling, discontinuity reset, idle motion and 30/60/120 Hz" {
    reset();
    defer reset();
    const h = &histories[0];
    for ([_]usize{ 30, 60, 120 }) |rate| {
        clear(0);
        const dt = 1 / @as(f32, @floatFromInt(rate));
        for (0..rate) |i| {
            const t = @as(f32, @floatFromInt(i)) * dt;
            h.sample(testEdge(t), .{}, dt, 1, false, 1, false, .plasma);
        }
        try std.testing.expectEqual(@as(usize, capacity), h.count);
        used = 0;
        build(h, .{ .z = 3 }, .{ 0, 0 });
        try std.testing.expect(used >= 16 * 4 and used <= quad_cap / slots * 4);
        try std.testing.expectEqual(@as(u8, 250), vertices[used - 1].data[2]);
        h.sample(testEdge(1), .{}, dt, 1, false, 2, false, .plasma);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        h.sample(testEdge(1), .{}, 0.125, 1, false, 2, false, .plasma);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        h.sample(testEdge(1), .{}, -0.01, 1, false, 2, false, .plasma);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        for (0..rate) |i| {
            const root = Vec3{ .x = 15 * @as(f32, @floatFromInt(i)) * dt };
            h.sample(.{ .base = root, .tip = root.add(.{ .y = 1 }) }, root, dt, 1, false, 2, false, .plasma);
        }
        used = 0;
        build(h, .{ .z = 3 }, .{ 0, 0 });
        try std.testing.expectEqual(@as(usize, 0), used);
    }
}

test "sweep: a dropped frame breaks the ribbon but preserves a new contact" {
    reset();
    defer reset();
    const h = &histories[0];
    sample(0, testEdge(0), .{}, 0.016, 1, false, 1, false, 9, .plasma);
    hit(0, 9, false);
    sample(0, testEdge(0.16), .{}, 0.16, 1, false, 1, false, 9, .plasma);
    used = 0;
    build(h, .{ .z = 3 }, .{ 0, 0 });
    try std.testing.expect(used >= 4 and used <= 20);
    try std.testing.expectEqual(@as(u8, 0), vertices[0].data[1]);
    sample(0, testEdge(0.17), .{}, 0.01, 1, false, 1, true, 9, .plasma);
    try std.testing.expectEqual(@as(usize, 0), h.count);
    try std.testing.expectEqual(@as(f32, none), h.hit);
    sample(0, testEdge(0.18), .{ .x = 3 }, 0.01, 1, false, 1, true, 9, .plasma);
    try std.testing.expectEqual(@as(usize, 0), h.count);
}

test "sweep: settling into a frozen guard keeps the arc curved and camera-relative" {
    reset();
    defer reset();
    const h = &histories[0];
    const dt: f32 = 1.0 / 60.0;
    for (0..9) |i| {
        sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, true, 1, false, 15, .plasma);
    }
    try std.testing.expect(h.count > 10);
    const eye = Vec3{ .x = -17, .y = 3, .z = 41 };
    used = 0;
    build(h, eye, .{ 0, 0 });
    try std.testing.expect(used > 20);
    var i: usize = 0;
    while (i + 4 < used) : (i += 4) {
        if (vertices[i].data[2] != 0) break;
        const a = vertices[i + 1].at;
        const b = vertices[i + 3].at;
        const tip = Vec3{ .x = a[0], .y = a[1], .z = a[2] };
        try std.testing.expect(tip.distance(.{ .x = b[0], .y = b[1], .z = b[2] }) < 0.22);
        try std.testing.expect(tip.add(eye).length() < 1.24);
        try std.testing.expectEqual(@as(u8, 0), vertices[i].data[1]);
    }
}

test "sweep: a new stroke leaves the old arc in its own palette" {
    reset();
    defer reset();
    const dt: f32 = 1.0 / 60.0;
    for (0..10) |i| sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 1, if (i < 6) .plasma else .abyss);
    used = 0;
    build(&histories[0], .{ .z = 3 }, .{ 0, 0 });
    try std.testing.expect(used > 8);
    try std.testing.expectEqual(baseTint(.abyss, false), vertices[0].tint);
    for (vertices[0..used]) |v| {
        if (v.data[2] == 0 and std.mem.eql(u8, &v.tint, &baseTint(.plasma, false))) return;
    }
    return error.MissingIceHistory;
}

test "sweep: a normal cut leaves a brief luminous edge then returns to unlit steel" {
    reset();
    defer reset();
    const h = &histories[0];
    for ([_]usize{ 18, 30, 60, 120 }) |fps| {
        clear(0);
        const dt = 1 / @as(f32, @floatFromInt(fps));
        h.sample(testEdge(0), .{}, dt, 0, false, 1, false, .plasma);
        const steps = @max(1, fps / 15);
        const end = dt * @as(f32, @floatFromInt(steps));

        for (1..steps + 1) |i| h.sample(testEdge(dt * @as(f32, @floatFromInt(i))), .{}, dt, 1, false, 1, false, .abyss);

        try std.testing.expect(h.edge_light > 0.9);
        h.sample(testEdge(end), .{}, dt, 0, false, 1, false, .plasma);
        try std.testing.expect(h.edge_light > 0.5);
        try std.testing.expectEqual(Tone.abyss, h.current.?.tone);
        for (0..fps) |_| h.sample(testEdge(end), .{}, dt, 0, false, 1, false, .plasma);
        try std.testing.expectEqual(@as(f32, 0), h.edge_light);
        used = 0;
        build(h, .{ .z = 3 }, .{ 0, 0 });
        try std.testing.expectEqual(@as(usize, 0), used);
    }
}

test "sweep: hit influence belongs to a sample and a new action breaks the strip" {
    reset();
    defer reset();
    const h = &histories[0];
    const dt: f32 = 1.0 / 60.0;
    for (0..12) |i| {
        if (i == 5) hit(0, 11, false);
        sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 11, .plasma);
    }
    var partial = false;
    for (0..h.count) |j| {
        const p = h.points[(h.head + j) % capacity];
        try std.testing.expectApproxEqAbs(envelope(p.at - h.hit), p.crimson, 0.0001);
        if (p.crimson > 0 and p.crimson < 1) partial = true;
    }
    try std.testing.expect(partial);
    sample(0, testEdge(12 * dt), .{}, dt, 1, false, 0, false, 12, .abyss);
    sample(0, testEdge(13 * dt), .{}, dt, 1, false, 0, false, 12, .abyss);
    try std.testing.expectEqual(@as(f32, 0), h.current.?.crimson);
    used = 0;
    build(h, .{ .z = 4 }, .{ 0, 0 });
    var old = false;
    var fresh = false;
    var j: usize = 0;
    while (j < used) : (j += 4) {
        if (vertices[j].data[2] > @as(u8, @backingInt(Tone.ink)) * 4) continue;
        try std.testing.expectEqual(vertices[j].tint, vertices[j + 2].tint);
        if (vertices[j].data[1] > 0) old = true;
        if (vertices[j].tint[0] == colourOf(.abyss)[0]) fresh = true;
    }
    try std.testing.expect(old and fresh);
}

test "sweep: end-on sheath survives and angular resampling keeps blade length" {
    const a = Edge{ .base = .{}, .tip = .{ .x = 1 } };
    const b = Edge{ .base = .{}, .tip = .{ .y = 1 } };
    for (0..21) |i| {
        const p = a.mix(b, @as(f32, @floatFromInt(i)) / 20);
        try std.testing.expectApproxEqAbs(@as(f32, 1), p.tip.distance(p.base), 0.00001);
    }
    const h = History{ .current = .{ .edge = b, .power = 1, .at = 0 }, .edge_light = 1 };
    used = 0;
    build(&h, .{ .y = 3 }, .{ 0, 0 });
    try std.testing.expectEqual(@as(usize, 4), used);
    try std.testing.expectEqual(@as(u8, 208), vertices[0].data[2]);
}

test "sweep: camera-facing reversal feathers the exposed edge without killing smoke" {
    var h = History{};
    const a = Edge{ .base = .{}, .tip = .{ .x = 1 } };
    const b = Edge{ .base = .{}, .tip = .{ .x = 0.9, .y = 0.2 } };
    const c = Edge{ .base = .{}, .tip = .{ .x = 0.9, .y = -0.2 } };
    h.append(.{ .at = 0, .power = 1, .edge = b });
    h.append(.{ .at = spacing, .power = 1, .edge = a });
    const live = Sample{ .at = 2 * spacing, .power = 1, .edge = b };
    try std.testing.expectEqual(@as(f32, 0), foldWeights(&h, .{ .z = 3 }, live)[0]);
    h.points[(h.head + 1) % capacity].edge = c;
    try std.testing.expectEqual(@as(f32, 1), foldWeights(&h, .{ .z = 3 }, live)[0]);
}
