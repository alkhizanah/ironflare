// Native port of Ironflare's sword_fx helper. The tip, cutting edge and
// carrier are in metres. Each fighter keeps a clock that stops with its pose.
const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gl = @import("skygl.zig");
const math = shared.math;
const Vec3 = math.Vec3;
const capacity = 24;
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
pub const Tone = enum { ice, ivory, gold, violet };

pub fn stroke(slot: u8, act: shared.swordroom.Act, t: f32) Tone {
    return switch (act) {
        .light3, .light4, .heavy => .violet,
        .jumpcut, .thrust => .gold,
        .finisher => if (t < 0.80) .ice else .violet,
        .counter => if (t < 0.070) .violet else .ice,
        .light2 => if (slot % 2 == 0) .ivory else .gold,
        else => if (slot % 2 == 0) .ice else .gold,
    };
}

const Sample = struct {
    tone: Tone = .ice,
    edge: Edge,
    at: f32,
    power: f32,
    crimson: f32 = 0,
    serial: u8 = 0,
    tick: u32 = 0,
    contrast: f32 = 0,
};

fn smooth(x: f32) f32 {
    const a = math.clamp01(x);
    return a * a * (3 - 2 * a);
}

fn envelope(t: f32) f32 {
    if (t < 0 or t >= 0.4833) return 0;
    return smooth(t / 0.048) * (1 - smooth((t - 0.20) / 0.2833));
}

const History = struct {
    points: [capacity]Sample = undefined,
    count: usize = 0,
    head: usize = 0,
    current: ?Sample = null,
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
                h.* = .{ .serial = h.serial };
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
        if (h.current) |old| {
            if (delta > 0.00001) {
                const travel = edge.tip.sub(old.edge.tip).sub(carrier.sub(h.carrier));
                const turn = edge.tip.sub(edge.base).sub(old.edge.tip.sub(old.edge.base));
                h.velocity = travel.scale(1 / delta);
                const speed = @max(travel.length(), 0.72 * turn.length()) / delta;
                const target = smooth((speed - 0.6) / 8.4) * strength;
                power = @max(target, old.power - 12 * delta);
            } else power = old.power;
        }
        if (h.pending) {
            h.hit = h.time;
            h.pending = false;
            power = @max(power, 0.76);
        }
        if (strength > 0 and h.time - h.hit < 0.25) power = @max(power, 0.73 * strength * envelope(h.time - h.hit));
        h.edge_light = @max(power, h.edge_light - delta * 6.5, 0.72 * envelope(h.time - h.hit));
        if (power > 0 or h.edge_light > 0.01) h.visible_until = h.time + 0.224 + spacing;
        const colour = if (strength == 0 and h.current != null) h.current.?.tone else tone;
        const latest: Sample = .{ .tone = colour, .edge = edge, .at = h.time, .power = power, .crimson = envelope(h.time - h.hit), .serial = h.serial, .contrast = h.contrast };
        if (h.time > h.visible_until) {
            // Keep only the pose before the next active swing while at rest.
            h.count = 0;
            h.next = h.time;
        } else if (h.current) |prev| {
            if (prev.serial != h.serial) {
                // Close the previous strip at its true pose. A new move starts
                // a new strip, while old samples continue to age in world space.
                h.append(prev);
                h.next = h.time;
            } else if (delta > 0 and h.next < h.time) {
                while (h.next < h.time) : (h.next += spacing) {
                    const t = math.clamp01((h.next - prev.at) / delta);
                    h.append(.{ .tone = prev.tone, .edge = prev.edge.mix(edge, t), .at = h.next, .power = std.math.lerp(prev.power, power, t), .serial = h.serial, .crimson = envelope(h.next - h.hit), .contrast = std.math.lerp(prev.contrast, h.contrast, t) });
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

pub fn reset() void {
    for (&histories) |*h| h.* = .{};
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

pub fn velocity(slot: u8) Vec3 {
    return if (slot < slots) histories[slot].velocity else .{};
}

const Vertex = extern struct {
    at: [3]f32,
    uv: [2]f32,
    data: [4]u8,
    tint: [4]u8,
};
const Pair = [2]Vertex;
const quad_cap = slots * (capacity + 2 * (capacity / 3) + 6);
var vertices: [quad_cap * 4]Vertex = undefined;
var used: usize = 0;

fn pack(x: f32) u8 {
    return @intFromFloat(255 * math.clamp01(x) + 0.5);
}

fn baseTint(tone: Tone, held: bool) [4]u8 {
    const colour: [3]u8 = switch (tone) {
        .ice => .{ 125, 194, 242 },
        .ivory => .{ 219, 232, 250 },
        .gold => .{ 255, 196, 120 },
        .violet => .{ 191, 148, 242 },
    };
    return .{ colour[0], colour[1], colour[2], if (held) 255 else 0 };
}

fn pair(eye: Vec3, edge: Edge, v: f32, power: f32, red: f32, sheath: bool, tint: [4]u8) Pair {
    const data = [4]u8{ pack(power), pack(red), if (sheath) 255 else 0, 255 };
    // gfx.eyeProjection expects coordinates relative to the gameplay camera.
    const a = edge.base.sub(eye);
    const b = edge.tip.sub(eye);
    return .{
        .{ .at = .{ a.x, a.y, a.z }, .uv = .{ 0, v }, .data = data, .tint = tint },
        .{ .at = .{ b.x, b.y, b.z }, .uv = .{ 1, v }, .data = data, .tint = tint },
    };
}

fn quad(a: Pair, b: Pair) void {
    if (used >= vertices.len or (a[0].data[0] == 0 and b[0].data[0] == 0)) return;
    vertices[used..][0..4].* = .{ a[0], a[1], b[0], b[1] };
    used += 4;
}

// Give the outer strands room to dissolve before the actual mesh edge.
fn section(eye: Vec3, path: Edge, age: f32, p: Sample, held: bool) Pair {
    const d = path.tip.sub(path.base);
    var ends = pair(eye, .{ .base = path.base, .tip = path.tip.add(d.scale(0.19)) }, age, p.power, p.crimson, false, baseTint(p.tone, held));
    ends[1].uv[0] = 1.19;
    for (&ends) |*v| v.data[3] = pack(p.contrast);
    return ends;
}

// Sparse anchors belong to the fixed-rate history. Advect each cloud and
// fleck independently of the live edge, without a second pool or draw.
fn mist(eye: Vec3, at: Vec3, axis: Vec3, across: Vec3, p: Sample, held: bool, strength: f32, layer: u8) void {
    const tint = baseTint(p.tone, held);
    var ends: [2]Pair = undefined;
    for (&ends, 0..) |*row, i| {
        const center = if (i == 0) at.sub(across) else at.add(across);
        row.* = pair(eye, .{ .base = center.sub(axis), .tip = center.add(axis) }, @floatFromInt(i), strength, p.crimson, false, tint);
        for (row) |*vert| {
            vert.data[2] = layer;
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

fn build(h: *const History, eye: Vec3) void {
    const current = h.current orelse return;
    const red = current.crimson;
    const life: f32 = 0.205;
    const tint = baseTint(current.tone, h.held);
    const coverage = foldWeights(h, eye, current);
    var last = section(eye, current.edge, 0, current, h.held);
    var prev = current;
    var travel: f32 = 0;
    const extent: f32 = if (h.held) 2.35 else 3.75;
    var disconnected: f32 = none;
    var clouds: [capacity / 3]Sample = undefined;
    var count: usize = 0;
    for (0..h.count) |j| {
        const p = h.points[(h.head + j) % capacity];
        const elapsed = h.time - p.at;
        if (elapsed >= life + spacing) break;
        const same = prev.serial == p.serial;
        var path = p.edge;
        if (same and j + 1 < h.count and elapsed > spacing * 0.5) {
            const older = h.points[(h.head + j + 1) % capacity];
            if (older.serial == p.serial) {
                const mid = prev.edge.mix(older.edge, 0.5);
                const filtered = p.edge.mix(mid, 0.42);
                path.base = filtered.base;
                path.tip = filtered.base.add(filtered.tip.sub(filtered.base).normalize().scale(p.edge.tip.distance(p.edge.base)));
            }
        }
        const step = prev.edge.tip.sub(p.edge.tip);
        if (same) travel += step.length() else travel = 0;
        const age = math.clamp01(@max(elapsed / life, travel / extent));
        // A move interrupted by a parry has no live blade at the front of
        // its old strip. Feather that exposed cut back into the cloud.
        if (!same) disconnected = p.at;
        var visible = p;
        visible.power *= coverage[j];
        if (disconnected != none) visible.power *= smooth((disconnected - p.at) / 0.037);
        const next = section(eye, path, age, visible, h.held);
        if (same) {
            quad(last, next);
            if (p.tick % 3 == 0 and p.power > 0.1 and age < 1 and count < clouds.len) {
                const seed = @as(f32, @floatFromInt(p.tick *% 73 % 101)) / 100;
                const tangent = step.scale(1 / @max(spacing, prev.at - p.at));
                const drift = tangent.scale(@min(0.19, 3.0 / @max(tangent.length(), 0.01)));
                const center = path.base.lerp(path.tip, 0.34 + 0.64 * seed).add(drift.scale(elapsed * 0.45)).add(.{ .y = elapsed * 0.47 });
                clouds[count] = .{ .edge = .{ .base = center, .tip = center.add(drift) }, .tone = p.tone, .tick = p.tick, .at = age, .crimson = p.crimson, .power = p.power };
                count += 1;
            }
        }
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
        const width = @min(0.014, 0.004 + eye.distance(center) * 0.0016);
        mist(eye, fleck, along.scale(width + 0.014 * drift.length()), side.scale(width), c, h.held, k * k, 160);
    }
    const light = h.edge_light;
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
    for (0..4) |j| {
        const n: f32 = @floatFromInt(j);
        const t = @mod(h.time * 2.9 + n * 0.618, 1);
        const shift = (t - 0.5) * 0.16;
        const at = root.lerp(tip, 0.16 + n * 0.23 + shift).add(lateral.scale(shift * radius * 3));
        const size = radius * (0.74 + 0.47 * t);
        var cloud = current;
        cloud.tick = @intCast(7 * j + 3);
        mist(eye, at, along.scale(size * 1.33), lateral.scale(size), cloud, h.held, light * 4 * t * (1 - t), 96);
    }
    const width = cross.normalize().scale(radius);
    const base = width.scale(0.73);
    quad(pair(eye, .{ .base = root.sub(base), .tip = tip.sub(width) }, 0, light, red, true, tint), pair(eye, .{ .base = root.add(base), .tip = tip.add(width) }, 1, light, red, true, tint));
}

pub fn prepare(eye: Vec3) bool {
    used = 0;
    if (program == 0) return false;
    for (&histories) |*h| {
        if (h.time > h.visible_until) continue;
        const current = h.current orelse continue;
        if (!h.held and !@import("gfx.zig").sphereVisible(current.edge.base, 2.8)) continue;
        build(h, eye);
    }
    return used != 0;
}

// skygl supplies the 330 or GLES 300 header. The kit uniforms for tint are
// vertex attributes so all eight weapons share the same draw and smoke mask.
const vs =
    \\layout(location=0) in highp vec3 vertexPosition;
    \\layout(location=1) in highp vec2 vertexTexCoord;
    \\layout(location=2) in vec4 vertexColor;
    \\layout(location=3) in vec4 weapon;
    \\uniform highp mat4 mvp;
    \\out vec2 uv;
    \\out vec4 dataFX;
    \\out vec3 baseTint;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    dataFX = vertexColor;
    \\    baseTint = weapon.rgb;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\    gl_Position.z -= (gl_Position.z + gl_Position.w) * (0.06 * weapon.w);
    \\}
;
const fs = @embedFile("sworddata/sweep.fs");
var program: gl.Id = 0;
var texture: ?rl.Texture2D = null;
var array: gl.Id = 0;
var stream: gl.Id = 0;
var order: gl.Id = 0;
var matrix: c_int = -1;
var params: c_int = -1;

pub fn warm() void {
    if (program != 0) return;
    program = gl.program(&.{vs}, &.{fs});
    if (program == 0) {
        std.log.err("Sword sweep shader failed to load", .{});
        return;
    }
    const png = @embedFile("sworddata/smoke.png");
    const image = rl.LoadImageFromMemory(".png", png.ptr, png.len);
    defer rl.UnloadImage(image);
    if (image.data == null) return drop();
    const smoke = rl.LoadTextureFromImage(image);
    if (smoke.id == 0) return drop();
    texture = smoke;
    rl.SetTextureFilter(smoke, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(smoke, rl.TEXTURE_WRAP_REPEAT);
    gl.use(program);
    matrix = gl.locate(program, "mvp");
    params = gl.locate(program, "phaseGain");
    gl.set1i(gl.locate(program, "texture0"), 0);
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
    gl.attribute(1, 2, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "uv"));
    gl.attribute(2, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "data"));
    gl.attribute(3, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "tint"));
    order = gl.buffer(gl.indices, std.mem.sliceAsBytes(&indices));
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
}

pub fn drop() void {
    if (texture) |tex| rl.UnloadTexture(tex);
    texture = null;
    gl.dropProgram(&program);
    gl.dropArray(&array);
    gl.dropBuffer(&stream);
    gl.dropBuffer(&order);
    reset();
}

// Runs within swordfx's depth-tested transparent pass. It owns GL restoration.
pub fn draw(project: *const [16]f32, seconds: f32) void {
    if (used == 0) return;
    gl.blendMode(1, 0x0303); // Premultiplied smoke plus local emission.
    gl.use(program);
    gl.setMatrix(matrix, project);
    gl.set4(params, &.{.{ @mod(seconds * 0.34, 1), 1.0, 0, 0 }});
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
    for (0..8) |i| sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 7, .ice);
    hit(0, 7, false);
    sample(0, testEdge(8 * dt), .{}, dt, 1, true, 0, false, 7, .ice);
    const born = h.hit;
    const n = h.count;
    used = 0;
    build(h, .{ .z = 3 });
    try std.testing.expect(used > 4);
    try std.testing.expectEqual(@as(f32, -3), vertices[0].at[2]);
    try std.testing.expectEqual(@as(u8, 0), vertices[0].data[1]);
    try std.testing.expectEqual(@as(u8, 0), vertices[2].data[1]);
    hit(0, 7, false);
    for (0..5) |_| sample(0, testEdge(8 * dt), .{}, dt, 1, true, 0, false, 7, .ice);
    try std.testing.expectEqual(born, h.time);
    try std.testing.expectEqual(n, h.count);
    for (0..4) |i| sample(0, testEdge((9 + @as(f32, @floatFromInt(i))) * dt), .{}, dt, 1, false, 0, false, 7, .ice);
    try std.testing.expectEqual(@as(f32, 1), envelope(h.time - h.hit));
    sample(0, testEdge(13 * dt), .{}, dt, 1, false, 0, false, 8, .ice);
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
            h.sample(testEdge(t), .{}, dt, 1, false, 1, false, .ice);
        }
        try std.testing.expectEqual(@as(usize, capacity), h.count);
        used = 0;
        build(h, .{ .z = 3 });
        try std.testing.expect(used >= 16 * 4 and used <= quad_cap / slots * 4);
        try std.testing.expectEqual(@as(u8, 255), vertices[used - 1].data[2]);
        h.sample(testEdge(1), .{}, dt, 1, false, 2, false, .ice);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        h.sample(testEdge(1), .{}, 0.125, 1, false, 2, false, .ice);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        h.sample(testEdge(1), .{}, -0.01, 1, false, 2, false, .ice);
        try std.testing.expectEqual(@as(usize, 0), h.count);
        for (0..rate) |i| {
            const root = Vec3{ .x = 15 * @as(f32, @floatFromInt(i)) * dt };
            h.sample(.{ .base = root, .tip = root.add(.{ .y = 1 }) }, root, dt, 1, false, 2, false, .ice);
        }
        used = 0;
        build(h, .{ .z = 3 });
        try std.testing.expectEqual(@as(usize, 0), used);
    }
}

test "sweep: a dropped frame breaks the ribbon but preserves a new contact" {
    reset();
    defer reset();
    const h = &histories[0];
    sample(0, testEdge(0), .{}, 0.016, 1, false, 1, false, 9, .ice);
    hit(0, 9, false);
    sample(0, testEdge(0.16), .{}, 0.16, 1, false, 1, false, 9, .ice);
    used = 0;
    build(h, .{ .z = 3 });
    try std.testing.expect(used >= 4 and used <= 20);
    try std.testing.expectEqual(@as(u8, 0), vertices[0].data[1]);
    sample(0, testEdge(0.17), .{}, 0.01, 1, false, 1, true, 9, .ice);
    try std.testing.expectEqual(@as(usize, 0), h.count);
    try std.testing.expectEqual(@as(f32, none), h.hit);
    sample(0, testEdge(0.18), .{ .x = 3 }, 0.01, 1, false, 1, true, 9, .ice);
    try std.testing.expectEqual(@as(usize, 0), h.count);
}

test "sweep: settling into a frozen guard keeps the arc curved and camera-relative" {
    reset();
    defer reset();
    const h = &histories[0];
    const dt: f32 = 1.0 / 60.0;
    for (0..9) |i| {
        sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, true, 1, false, 15, .ice);
    }
    try std.testing.expect(h.count > 10);
    const eye = Vec3{ .x = -17, .y = 3, .z = 41 };
    used = 0;
    build(h, eye);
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
    try std.testing.expectEqual(Tone.ice, stroke(0, .light1, 0.2));
    try std.testing.expectEqual(Tone.gold, stroke(1, .light1, 0.2));
    try std.testing.expectEqual(Tone.violet, stroke(0, .light3, 0.2));
    try std.testing.expectEqual(Tone.ice, stroke(0, .finisher, 0.33));
    try std.testing.expectEqual(Tone.violet, stroke(0, .finisher, 1.1));
    const dt: f32 = 1.0 / 60.0;
    for (0..10) |i| sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 1, if (i < 6) .ice else .violet);
    used = 0;
    build(&histories[0], .{ .z = 3 });
    try std.testing.expect(used > 8);
    try std.testing.expectEqual(baseTint(.violet, false), vertices[0].tint);
    for (vertices[0..used]) |v| {
        if (v.data[2] == 0 and std.mem.eql(u8, &v.tint, &baseTint(.ice, false))) return;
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
        h.sample(testEdge(0), .{}, dt, 0, false, 1, false, .ice);
        h.sample(testEdge(dt), .{}, dt, 1, false, 1, false, .violet);
        try std.testing.expect(h.edge_light > 0.9);
        h.sample(testEdge(dt), .{}, dt, 0, false, 1, false, .ice);
        try std.testing.expect(h.edge_light > 0.5);
        try std.testing.expectEqual(Tone.violet, h.current.?.tone);
        for (0..fps) |_| h.sample(testEdge(dt), .{}, dt, 0, false, 1, false, .ice);
        try std.testing.expectEqual(@as(f32, 0), h.edge_light);
        used = 0;
        build(h, .{ .z = 3 });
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
        sample(0, testEdge(@as(f32, @floatFromInt(i)) * dt), .{}, dt, 1, false, 0, false, 11, .ice);
    }
    var partial = false;
    for (0..h.count) |j| {
        const p = h.points[(h.head + j) % capacity];
        try std.testing.expectApproxEqAbs(envelope(p.at - h.hit), p.crimson, 0.0001);
        if (p.crimson > 0 and p.crimson < 1) partial = true;
    }
    try std.testing.expect(partial);
    sample(0, testEdge(12 * dt), .{}, dt, 1, false, 0, false, 12, .violet);
    sample(0, testEdge(13 * dt), .{}, dt, 1, false, 0, false, 12, .violet);
    try std.testing.expectEqual(@as(f32, 0), h.current.?.crimson);
    used = 0;
    build(h, .{ .z = 4 });
    var old = false;
    var fresh = false;
    var j: usize = 0;
    while (j < used) : (j += 4) {
        if (vertices[j].data[2] != 0) continue;
        try std.testing.expectEqual(vertices[j].tint, vertices[j + 2].tint);
        if (vertices[j].data[1] > 0) old = true;
        if (vertices[j].tint[0] == 191) fresh = true;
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
    build(&h, .{ .y = 3 });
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
