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
        return .{ .base = base, .tip = base.add(u.lerp(v, t).normalize().scale(std.math.lerp(u.length(), v.length(), t))) };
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
    hit: f32 = none,
};

fn smooth(x: f32) f32 {
    const a = math.clamp01(x);
    return a * a * (3 - 2 * a);
}

fn envelope(t: f32) f32 {
    if (t < 0 or t >= 0.4833) return 0;
    return (0.36 + 0.64 * smooth(t / 0.048)) * (1 - smooth((t - 0.20) / 0.2833));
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
    strong: bool = false,
    // The steel can stop on a guard between two displayed frames. Keep
    // the light on the edge briefly, without emitting a stationary trail.
    edge_light: f32 = 0,

    fn append(h: *History, p: Sample) void {
        h.head = if (h.head == 0) capacity - 1 else h.head - 1;
        h.points[h.head] = p;
        h.count = @min(capacity, h.count + 1);
    }

    fn sample(h: *History, edge: Edge, carrier: Vec3, dt: f32, strength: f32, frozen: bool, weapon: u8, held: bool, tone: Tone) void {
        if (h.current) |prev| {
            if (dt < 0 or h.weapon != weapon or h.held != held or h.carrier.distance(carrier) > 1.25) {
                h.* = .{};
            } else if (dt > 0.12 or prev.edge.base.distance(edge.base) > 1.55 or
                prev.edge.tip.sub(prev.edge.base).normalize().dot(edge.tip.sub(edge.base).normalize()) < -0.86)
            {
                // Discard the connection across a skipped pose. A confirmed
                // hit on the new pose still needs its own sheath.
                h.* = .{ .pending = h.pending, .serial = h.serial, .strong = h.strong };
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
                const speed = travel.length() / delta;
                power = smooth((speed - 0.45) / 5.5) * strength;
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
        const latest: Sample = .{ .tone = colour, .edge = edge, .at = h.time, .power = power, .hit = h.hit };
        if (h.time > h.visible_until) {
            // Keep only the pose before the next active swing while at rest.
            h.count = 0;
            h.next = h.time;
        } else if (h.current) |prev| {
            if (delta > 0 and h.next < h.time) {
                while (h.next < h.time) : (h.next += spacing) {
                    const t = math.clamp01((h.next - prev.at) / delta);
                    h.append(.{ .tone = prev.tone, .edge = prev.edge.mix(edge, t), .at = h.next, .power = std.math.lerp(prev.power, power, t), .hit = if (h.next >= h.hit) h.hit else prev.hit });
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
    if (h.serial == serial and h.strong == last and (h.pending or h.time - h.hit < 0.45)) return;
    h.serial = serial;
    h.strong = last;
    h.pending = true;
}

pub fn sample(slot: u8, edge: Edge, carrier: Vec3, dt: f32, strength: f32, frozen: bool, weapon: u8, held: bool, serial: u8, tone: Tone) void {
    const h = &histories[slot];
    // Stop applying an earlier hit to newly authored whiffs. Samples already
    // in the wake retain their own contact time for the remainder of the fade.
    if (serial != h.serial and !h.pending) h.hit = none;
    h.sample(edge, carrier, dt, strength, frozen, weapon, held, tone);
}

const Vertex = extern struct {
    at: [3]f32,
    uv: [2]f32,
    data: [4]u8,
    tint: [4]u8,
};
const Pair = [2]Vertex;
const quad_cap = slots * capacity;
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

fn build(h: *const History, eye: Vec3) void {
    const current = h.current orelse return;
    const red = envelope(h.time - h.hit);
    const life = 0.193 + 0.031 * red;
    const tint = baseTint(current.tone, h.held);
    var last = pair(eye, current.edge, 0, current.power, red, false, tint);
    var prev = current.edge;
    var newer = current.edge;
    var travel: f32 = 0;
    var across: Vec3 = .{};
    const extent = if (h.held) 2.15 + 0.35 * red else 3.55 + 0.58 * red;
    for (0..@min(capacity - 1, h.count)) |j| {
        const p = h.points[(h.head + j) % capacity];
        if (p.at > h.time) break;
        // Smooth only the history. The tip can cover half a metre between
        // displayed poses, especially on the airborne cut. A three-tap
        // quadratic filter removes the polygonal corners without moving the
        // live edge, mixing palettes, or adding a single ribbon segment.
        var path = p.edge;
        if (j + 1 < h.count and p.at < h.time - spacing * 0.5) {
            const older = h.points[(h.head + j + 1) % capacity].edge;
            const centre = newer.tip.lerp(older.tip, 0.5);
            path.tip = p.edge.tip.lerp(centre, 0.50);
            path.base = p.edge.base.lerp(newer.base.lerp(older.base, 0.5), 0.50);
        }
        newer = p.edge;
        const step = prev.tip.sub(path.tip);
        travel += step.length();
        const age = @max((h.time - p.at) / life, travel / extent);
        // Give smoke some thickness when the plane of a cut is edge-on.
        // Never displace the live steel or change the actual sampled sockets.
        var wake = path;
        const normal = eye.sub(path.tip).cross(step).normalize();
        const span = path.tip.sub(path.base);
        const width = normal.dot(span);
        if (across.length() < 0.1) across = if (width < 0) normal.neg() else normal;
        const extra = (0.092 + 0.045 * red) * (1 - smooth(@abs(width) / 0.32)) * smooth(travel / 0.23);
        const expansion = across.scale(extra);
        wake.base = wake.base.sub(expansion);
        wake.tip = wake.tip.add(expansion);
        const next = pair(eye, wake, math.clamp01(age), p.power, if (p.at >= p.hit) envelope(h.time - p.hit) else 0, false, baseTint(p.tone, h.held));
        quad(last, next);
        last = next;
        prev = path;
        if (age >= 1) break;
    }
    const light = h.edge_light;
    if (light < 0.01) return;
    const edge = current.edge;
    const axis = edge.tip.sub(edge.base);
    if (axis.length() < 0.001) return;
    const side = axis.normalize().cross(eye.sub(edge.base).normalize());
    if (side.length() < 0.001) return;
    const width = side.normalize().scale(if (h.held) 0.040 + 0.078 * light else 0.060 + 0.123 * light);
    const base = width.scale(0.57);
    // The socket axis is inside the steel. Put the hot part of the sheath
    // just above its surface, with ordinary scene depth testing intact.
    const lift = eye.sub(edge.base.lerp(edge.tip, 0.5)).normalize().scale(0.018);
    const root = edge.base.add(lift);
    const tip = edge.tip.add(lift);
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
    if (program == 0) return;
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
    gl.set4(params, &.{.{ @mod(seconds * 0.48, 1), 1.26, 0, 0 }});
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
    try std.testing.expect(vertices[0].data[1] > 0);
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
        try std.testing.expect(used >= 16 * 4 and used <= capacity * 4);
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
    try std.testing.expectEqual(@as(usize, 4), used);
    try std.testing.expect(vertices[0].data[1] > 0);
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
        const a = vertices[i + 1].at;
        const b = vertices[i + 3].at;
        const tip = Vec3{ .x = a[0], .y = a[1], .z = a[2] };
        try std.testing.expect(tip.distance(.{ .x = b[0], .y = b[1], .z = b[2] }) < 0.22);
        try std.testing.expect(tip.add(eye).length() < 1.2);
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
    try std.testing.expectEqual(baseTint(.ice, false), vertices[used - 5].tint);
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
