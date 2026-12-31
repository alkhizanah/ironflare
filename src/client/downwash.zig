// Badminton landings. All contact queries and ground conformation happen once,
// on the gameplay event. The two render passes only read the resulting stamps.
const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const fx_mod = @import("fx.zig");
const tennis = @import("tennis.zig");
const surface = @import("surface.zig");
const models = @import("models.zig");
const style = @import("courtstyle.zig");
const math = shared.math;
const Vec3 = math.Vec3;
const vec = math.vec;
const up = math.up;
const rgb = [3]f32;
const View = fx_mod.View;
const terrain = shared.terrain;
const radius = @import("courtball.zig").radius;

const span = 3.65 * radius; // Includes the soft border of the stamp.
const lifetime = 3.4;
const tongue_count = 10;
const spark_count = 11;
const side = 64;
const dim = side * 4;
const char_tile = 0;
const fleck_tile = 1;
const dent_tile = 2;
const haze_tile = 3;
// The pigment mask occupies the four bottom-right cells. This keeps the
// hot pinpoints fine enough in a close-up without a second texture.
const cells = [_]usize{ 0, 10, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13 };
const frames = cells.len - 4;

fn extent(tile: usize) usize {
    return if (tile == fleck_tile) side * 2 else side;
}

var atlas: rl.Texture2D = std.mem.zeroes(rl.Texture2D);

fn sat(x: f32) f32 {
    return std.math.clamp(x, 0, 1);
}

fn ramp(a: f32, b: f32, t: f32) f32 {
    const f = sat((t - a) / (b - a));
    return f * f * (3 - 2 * f);
}

fn byte(x: f32) u8 {
    return @intFromFloat(std.math.clamp(x, 0, 255));
}

fn rand(seed: u32, i: usize) f32 {
    var v = seed +% @as(u32, @intCast(i)) *% 0x9e3779b9;
    v = (v ^ (v >> 16)) *% 0x7feb352d;
    v = (v ^ (v >> 15)) *% 0x846ca68b;
    return @as(f32, @floatFromInt((v ^ (v >> 16)) & 65535)) / 65535;
}

fn mix(a: rgb, b: rgb, t: f32) rgb {
    return .{ a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t };
}

// A single white opacity sheet. All hue and intensity changes come from
// vertex colours. No noise functions, uploads or new shader in the frame loop.
fn mask(tile: usize, u: f32, v: f32) f32 {
    const noise = @import("nitrofx.zig").valueNoise;
    const x = u * 2 - 1;
    const y = v * 2 - 1;
    const rr = x * x + y * y;
    if (tile == haze_tile) return @max(0, 1 - rr) * @max(0, 1 - rr) / (1 + 5 * rr);
    if (tile == dent_tile) return sat(1 - rr) * sat(1 - rr) * (0.7 - y * 0.6);
    if (tile < 2) {
        const n: f32 = @floatFromInt(extent(tile) - 1);
        const grain = rand(89, @as(usize, @intFromFloat(u * n + 0.5)) + extent(tile) * @as(usize, @intFromFloat(v * n + 0.5)));
        const char = noise(u * 17 + 1, v * 17, 19);
        const edge = @sqrt(rr) + 0.36 * (noise(u * 6, v * 6, 7) - 0.5) + 0.25 * (char - 0.5);
        const shape = (1 - ramp(0.56, 0.91, edge)) * (1 - ramp(0.80, 0.98, rr));
        if (tile == char_tile) return shape * (0.98 - 0.22 * grain - 0.12 * char);
        return shape * (0.085 + 0.22 * char + 0.83 * ramp(0.82, 0.978, grain));
    }

    // Advect a field of thin hot strands up through each tile. Crossfade two
    // displaced copies at the loop boundary. The bases dissolve independently
    // across the width, so no straight sprite edge sits against the soil.
    const t = @as(f32, @floatFromInt(tile - 4)) / frames;
    const phase = t * std.math.tau;
    const low = noise(u * 6 + 2, v * 3 + 4 - 0.63 * @sin(phase), 17);
    const curl = (low - 0.5) * (0.32 + 0.55 * v);
    const px = 12 + 31 * u + 4.6 * curl;
    const py = 10 + 6.4 * v;
    const rise = ramp(0, 1, t);
    const fine = std.math.lerp(noise(px, py - 6 * t, 41), noise(px, py + 6 - 6 * t, 41), rise);
    const plume = std.math.lerp(noise(px * 0.45, py * 0.45 - 3 * t, 23), noise(px * 0.45, py * 0.45 + 3 - 3 * t, 23), rise);
    const shred = noise(px * 2.15, py * 2.16 + @cos(phase), 89);
    const grain = 0.26 * plume + 0.51 * fine + 0.23 * shred;
    const lateral = 1 - ramp(0.17, 0.92, @abs(x + curl * 0.44));
    const foot = 0.015 + 0.16 * low;
    const base = ramp(foot, foot + 0.22, v);
    const heat = (0.055 + 0.945 * ramp(0.27 + v * v * 0.48, 0.56 + v * v * 0.37, grain)) * (0.32 + 0.86 * fine);
    return sat(base * lateral * heat * (1 - ramp(0.37 + 0.41 * plume, 0.98, v))) * (1 - ramp(0.81, 0.99, @abs(x)));
}

pub fn init() void {
    if (atlas.id != 0) return;
    const image = rl.GenImageColor(dim, dim, rl.WHITE);
    defer rl.UnloadImage(image);
    const pixels: [*]rl.Color = @ptrCast(image.data orelse return);
    for (cells, 0..) |cell, tile| {
        const offset = (cell / 4) * side * dim + cell % 4 * side;
        const size = extent(tile);
        const n: f32 = @floatFromInt(size - 1);
        for (0..size) |y| {
            for (0..size) |x| {
                const u = @as(f32, @floatFromInt(x)) / n;
                const v = @as(f32, @floatFromInt(y)) / n;
                pixels[offset + y * dim + x].a = byte(mask(tile, u, v) * 255);
            }
        }
    }
    atlas = rl.LoadTextureFromImage(image);
    rl.SetTextureFilter(atlas, rl.TEXTURE_FILTER_BILINEAR);
}

pub fn deinit() void {
    if (atlas.id != 0) rl.UnloadTexture(atlas);
    atlas = std.mem.zeroes(rl.Texture2D);
    reset();
}

const Material = enum {
    grass,
    dirt,
    sand,
    snow,
    ice,
    wood,
    mineral,
    unknown,

    fn soft(m: Material) bool {
        return switch (m) {
            .grass, .dirt, .sand, .snow => true,
            else => false,
        };
    }

    fn debris(m: Material) rgb {
        return switch (m) {
            .grass => .{ 120, 145, 57 },
            .dirt => .{ 119, 89, 60 },
            .sand => .{ 217, 181, 128 },
            .snow, .ice => .{ 211, 230, 246 },
            else => .{ 145, 139, 130 },
        };
    }
};

fn classify(p: Vec3) Material {
    const deck = switch (terrain.footing(p.x, p.z)) {
        .deck => |h| @abs(h - p.y) < 0.06,
        else => false,
    };
    if (deck or @abs(terrain.height(p.x, p.z) - p.y) > 0.075) {
        if (surface.trace(p.add(up.scale(0.10)), up.neg(), 0.19)) |hit| {
            if (@abs(hit.normal.y) > 0.6) {
                if (hit.material) |m| return if (m == .wood) .wood else .mineral;
            }
        }
        // Deck indicates a supporting plane, which can be paving or timber.
        // Use actual structure tones where the mesh trace had no label.
        for (shared.world.structures) |slab| {
            if (@abs(slab.max.y - p.y) > 0.025 or p.x < slab.min.x or p.x > slab.max.x or p.z < slab.min.z or p.z > slab.max.z) continue;
            return switch (slab.tone) {
                .wood, .beam, .f_wood_pallet, .f_crate => .wood,
                .mud => .dirt,
                .tarmac, .concrete, .f_floor_dark, .f_floor, .f_metal, .stair => .mineral,
                else => .unknown,
            };
        }
        return .unknown;
    }
    // Sample the same ground paint used by vegetation. The procedural source
    // remains available after the CPU copy of the paint texture is released.
    const c = models.groundAt(p.x, p.z) orelse models.groundColor(p.x, p.z);
    return groundType(c[0], c[1], c[2]);
}

fn groundType(red: u8, green: u8, blue: u8) Material {
    const r: f32 = @floatFromInt(red);
    const g: f32 = @floatFromInt(green);
    const b: f32 = @floatFromInt(blue);
    if (g >= r * 0.965 and g > b * 1.08) return .grass;
    if (@min(r, g, b) > 145 and b >= r * 0.96) return .snow;
    if (b > g * 1.06 and g > r * 1.25) return .ice;
    if (b >= g and g >= r and b - r < 0.32 * b) return .mineral;
    if (@max(r, g, b) - @min(r, g, b) < 0.13 * @max(r, g, b)) return .mineral;
    if (r > g and g > b) return if (r > 165 and b < g * 0.86) .sand else .dirt;
    return .unknown;
}

const Stamp = struct {
    at: Vec3,
    across: Vec3,
    along: Vec3,
    y: [9]f32,
    valid: u16,
    planar: bool,
    material: Material,
    wet: bool,
    tint: rgb,
    hues: u8,
    start: f32,

    fn absorb(s: *Stamp, id: style.Id) void {
        const bit = @as(u8, 1) << @intCast(@backingInt(id));
        if (s.hues & bit != 0) return;
        s.hues |= bit;
        s.tint = mix(s.tint, style.rgb(id), 1 / @as(f32, @floatFromInt(@popCount(s.hues))));
    }

    fn spot(s: *const Stamp, i: usize) Vec3 {
        const x = @as(f32, @floatFromInt(i % 3)) - 1;
        const z = @as(f32, @floatFromInt(i / 3)) - 1;
        var p = s.at.add(s.across.scale(x)).add(s.along.scale(z));
        p.y = s.y[i] + 0.006;
        return p;
    }

    fn accepts(s: *const Stamp, i: usize) bool {
        return s.valid & (@as(u16, 1) << @intCast(i)) != 0;
    }
};

const Burn = struct {
    at: Vec3,
    stamp: usize,
    seed: u32,
    start: f32,
    tone: rgb,
    strength: f32,
    normal: Vec3,
    drift: Vec3,
};

// A match to seven can only leave thirteen marks. Keep exact positions well
// beyond that even in practice, then accumulate into the nearest footprint.
// Active fire and retained pigmentation have independent lifetimes.
var stamps: [512]Stamp = undefined;
var count: usize = 0;
var fires: [8]Burn = undefined;
var live: usize = 0;

pub fn reset() void {
    live = 0;
    count = 0;
}

fn imprint(at: Vec3, id: style.Id, seed: u32, now: f32) usize {
    const bit = @as(u8, 1) << @intCast(@backingInt(id));
    var nearest: usize = 0;
    var near: f32 = std.math.inf(f32);
    for (stamps[0..count], 0..) |s, i| {
        const d = at.sub(s.at);
        const d2 = d.dot(d);
        if (d2 < near) {
            nearest = i;
            near = d2;
        }
    }
    if (near < 0.075 * 0.075 or count == stamps.len) {
        stamps[nearest].absorb(id);
        return nearest;
    }
    const a = rand(seed, 52) * std.math.tau;
    const s = &stamps[count];
    const material = classify(at);
    s.* = .{
        .at = at,
        .across = vec(@cos(a), 0, @sin(a)).scale(span),
        .along = vec(-@sin(a), 0, @cos(a)).scale(span),
        .start = now,
        .tint = style.rgb(id),
        .hues = bit,
        .valid = 0,
        .planar = true,
        .y = @splat(at.y),
        .material = material,
        .wet = material == .ice or @import("audio.zig").rainfall > 0.15 or if (terrain.waterSurface(at.x, at.z)) |h| @abs(at.y - h) < 0.04 else false,
    };
    for (0..9) |i| {
        const p = s.spot(i);
        const h = shared.badminton.placement.floorAt(p.x, p.z, at.y) orelse continue;
        if (@abs(h - at.y) > 0.14) continue;
        s.y[i] = h;
        s.valid |= @as(u16, 1) << @intCast(i);
    }
    s.at.y = s.y[4];
    const dx = (s.y[5] - s.y[3]) * 0.5;
    const dz = (s.y[7] - s.y[1]) * 0.5;
    for (0..9) |i| {
        const x = @as(f32, @floatFromInt(i % 3)) - 1;
        const z = @as(f32, @floatFromInt(i / 3)) - 1;
        if (@abs(s.y[i] - (s.at.y + dx * x + dz * z)) > 0.0025) s.planar = false;
    }
    count += 1;
    return count - 1;
}

pub fn land(at: Vec3, velocity: Vec3, id: style.Id, seed: u32, time: f32) void {
    const index = imprint(at, id, seed, time);
    const s = &stamps[index];
    const normal = s.spot(7).sub(s.spot(1)).cross(s.spot(5).sub(s.spot(3))).normalize();
    const vn = velocity.dot(normal);
    if (style.trace) std.debug.print("court surface {s} wet={} mask={x} marks={d} normal={d:.3},{d:.3},{d:.3} impact={d:.2}\n", .{
        @tagName(s.material), s.wet, s.valid, count, normal.x, normal.y, normal.z, @abs(vn),
    });
    if (live == fires.len) {
        std.mem.copyForwards(Burn, fires[0 .. fires.len - 1], fires[1..]);
        live -= 1;
    }
    fires[live] = .{
        .at = at,
        .stamp = index,
        .seed = seed,
        .start = time,
        .tone = style.rgb(id),
        .normal = normal,
        .drift = velocity.sub(normal.scale(vn)).normalize(),
        .strength = 0.62 + 0.38 * sat(@abs(vn) / 15),
    };
    live += 1;
}

fn visible(v: View, p: Vec3) bool {
    return !gfx.matchesCullEye(v.eye) or gfx.sphereVisible(p, 0.78);
}

fn tint(col: rgb, alpha: f32) void {
    rlgl.rlColor4ub(byte(col[0]), byte(col[1]), byte(col[2]), byte(255 * alpha));
}

fn vertex(tile: usize, p: Vec3, u: f32, v: f32) void {
    const x: f32 = @floatFromInt(cells[tile] % 4 * side);
    const y: f32 = @floatFromInt(cells[tile] / 4 * side);
    const n: f32 = @floatFromInt(extent(tile) - 1);
    rlgl.rlTexCoord2f((x + 0.5 + u * n) / dim, (y + 0.5 + v * n) / dim);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

fn plane(tile: usize, at: Vec3, dx: Vec3, dy: Vec3) void {
    vertex(tile, at.sub(dx).sub(dy), 0, 0);
    vertex(tile, at.add(dx).sub(dy), 1, 0);
    vertex(tile, at.add(dx).add(dy), 1, 1);
    vertex(tile, at.sub(dx).add(dy), 0, 1);
}

fn patch(s: *const Stamp, tile: usize, tone: rgb, alpha: f32) void {
    if (alpha < 0.004) return;
    tint(tone, alpha);
    if (s.valid == 511 and s.planar) {
        vertex(tile, s.spot(0), 0, 0);
        vertex(tile, s.spot(2), 1, 0);
        vertex(tile, s.spot(8), 1, 1);
        vertex(tile, s.spot(6), 0, 1);
        return;
    }
    for ([_]usize{ 0, 1, 3, 4 }) |k| {
        if (!s.accepts(k) or !s.accepts(k + 1) or !s.accepts(k + 4) or !s.accepts(k + 3)) continue;
        for ([_]usize{ k, k + 1, k + 4, k + 3 }) |i| {
            vertex(tile, s.spot(i), @as(f32, @floatFromInt(i % 3)) * 0.5, @as(f32, @floatFromInt(i / 3)) * 0.5);
        }
    }
}

fn impulse(t: f32) f32 {
    return (1 - ramp(0.01, 0.56, t)) * (0.74 + 0.26 * @cos(t * 23));
}

// xyz is the most recent grass impact. w is zero outside its recovery window.
// Existing grass roots remain in place, only the tips respond.
pub fn grass() [4]f32 {
    if (live == 0 or !tennis.active() or style.legacy) return @splat(0);
    const b = fires[live - 1];
    const s = &stamps[b.stamp];
    const age = tennis.state.since - b.start;
    if (age < 0 or age >= 0.56 or s.material != .grass) return @splat(0);
    return .{ b.at.x, b.at.y, b.at.z, impulse(age) * b.strength };
}

fn fallout(b: Burn, v: View, t: f32) void {
    const s = &stamps[b.stamp];
    if (t > 0.53 or s.material == .unknown or s.material == .wood) return;
    const clippings = s.material == .grass;
    for (0..6) |i| {
        const k = i * 4 + 70;
        const age = t / (0.23 + 0.29 * rand(b.seed, k));
        if (age >= 1) continue;
        const a = rand(b.seed, k + 1) * std.math.tau;
        const axis = s.across.scale(@sin(a)).add(s.along.scale(@cos(a)));
        const h = age * (1 - age) * (0.18 + 0.52 * rand(b.seed, k + 2)) * b.strength;
        const p = b.at.add(axis.scale(0.09 + age * 0.82)).add(b.normal.scale(h)).add(b.drift.scale(age * 0.09));
        const factor: f32 = if (clippings) 1 else 0.58;
        tint(s.material.debris(), (1 - age * age) * factor);
        const d = v.up.scale(@sin(a + age * 8)).add(v.right.scale(@cos(a + age * 8)));
        plane(haze_tile, p, d.scale(0.034 * factor), d.cross(v.forward).scale(0.009));
    }
}

fn tongues(b: Burn, v: View, t: f32, hot: bool) void {
    const s = &stamps[b.stamp];
    const side_axis = b.normal.cross(v.eye.sub(b.at));
    const right = if (side_axis.length() > 0.01) side_axis.normalize() else v.right;
    const size: f32 = if (s.wet) 0.64 else if (s.material == .wood or s.material == .grass) 1 else 0.86;
    const power = b.strength * size;
    var tone = b.tone;
    for (&tone) |*ch| ch.* *= 0.53 + 0.47 * ch.* / 255;
    if (hot) tone = mix(tone, @splat(255), 0.17);
    for (0..tongue_count) |i| {
        const k = i * 5;
        const phase = rand(b.seed, k);
        const a = @as(f32, @floatFromInt(i)) * 2.39996 + rand(b.seed, 46) * std.math.tau;
        const dist = @sqrt(@as(f32, @floatFromInt(i)) / tongue_count) * 0.56;
        const age = t - (0.027 + dist * 0.19 + 0.043 * phase);
        if (age <= 0) continue;
        const end = lifetime - 0.48 * rand(b.seed, k + 1);
        const spread = ramp(0, 0.21, age) * (1 - ramp(2.08 + phase * 0.26, end, t));
        if (spread < 0.01) continue;
        const beat = t * (10 + 5 * phase) + 8 * phase;
        const flicker = 0.88 + 0.14 * @sin(beat) + 0.09 * @sin(beat * 1.73);
        const h = (0.163 + 0.129 * rand(b.seed, k + 2)) * (1.15 - 0.48 * dist) * flicker * spread * power;
        const dx = right.scale((0.082 + 0.052 * rand(b.seed, k + 3)) * (0.49 + 0.51 * spread) * @as(f32, if (i % 2 == 0) -1 else 1));
        const offset = s.across.scale(@cos(a)).add(s.along.scale(@sin(a))).scale(dist * ramp(0, 0.29, t));
        const foot = b.at.add(offset).add(b.normal.scale(0.007 - offset.dot(b.normal)));
        const height = up.lerp(b.normal, 0.34).add(right.scale((phase - 0.5) * 0.31 + 0.13 * @sin(beat * 0.69))).add(b.drift.scale(0.26 - 0.18 * ramp(0.08, 0.56, t)));
        const dy = height.scale(h * 0.57);
        const f = (t * (13 + 5 * phase) + 12 * phase);
        const frame: usize = @intFromFloat(@floor(f));
        const fraction = f - @floor(f);
        const alpha = @sqrt(spread) * @as(f32, if (hot) 0.23 else 0.91);
        tint(tone, alpha * (1 - fraction));
        plane(4 + frame % frames, foot.add(dy.scale(0.79)), dx, dy);
        tint(tone, alpha * fraction);
        plane(4 + (frame + 1) % frames, foot.add(dy.scale(0.79)), dx, dy);
    }
}

fn embers(b: Burn, v: View, t: f32) void {
    const s = &stamps[b.stamp];
    const bright = mix(b.tone, @splat(255), 0.39);
    for (0..spark_count) |i| {
        const k = i * 4 + 104;
        const phase = rand(b.seed, k);
        const cycle = t / (0.47 + phase * 0.36) + phase;
        const age = cycle - @floor(cycle);
        const a = 6.28 * rand(b.seed, k + 1) + @floor(cycle) * 2.41;
        const h = (0.13 + 0.31 * rand(b.seed, k + 2)) * age * b.strength;
        const offset = s.across.scale(@cos(a)).add(s.along.scale(@sin(a))).scale(0.72 * rand(b.seed, k + 3));
        const p = b.at.add(offset).add(b.normal.scale(0.012 + h - offset.dot(b.normal))).add(b.drift.scale(age * age * 0.12));
        const alpha = ramp(0.02, 0.20, t) * (1 - ramp(2.38, lifetime, t)) * (1 - age * age) * ramp(0, 0.18, age);
        tint(bright, alpha);
        plane(haze_tile, p, v.right.scale(0.004), v.up.scale(0.008 + 0.010 * phase));
    }
}

fn begin(mark_count: usize) void {
    // Reserve enough for two 2×2 conforming passes per stamp plus the larger
    // of the two transient batches. Raylib flushes before the first vertex.
    _ = rlgl.rlCheckRenderBatchLimit(@intCast(@min(64, mark_count) * 32 + live * 144));
    rlgl.rlSetTexture(atlas.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
}
fn finish() void {
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

pub fn under(_: *gfx.Renderer, _: fx_mod.Fx, v: View, now: f32) void {
    if (count == 0 or atlas.id == 0) return;
    begin(count);
    for (stamps[0..count], 0..) |*s, i| {
        if (i != 0 and i % 64 == 0) _ = rlgl.rlCheckRenderBatchLimit(64 * 32 + 8 * 144);
        if (!visible(v, s.at)) continue;
        const age = now - s.start;
        const black = mix(.{ 10, 8, 9 }, s.tint, 0.055);
        const onset = ramp(0, 0.22, age);
        patch(s, char_tile, black, 0.95 * onset);
        patch(s, fleck_tile, s.tint, 0.94 * onset);
    }
    var keep: usize = 0;
    for (fires[0..live]) |b| {
        const age = now - b.start;
        if (age < 0 or age >= lifetime) continue;
        fires[keep] = b;
        keep += 1;
        const s = &stamps[b.stamp];
        if (!visible(v, b.at)) continue;
        if (s.material.soft() and age < 0.56) patch(s, dent_tile, .{ 12, 11, 10 }, impulse(age) * 0.57 * b.strength);
        fallout(b, v, age);
        tongues(b, v, age, false);
        if (s.wet) {
            tint(.{ 207, 218, 217 }, 0.27 * (1 - ramp(0.18, 1.16, age)));
            const a = @min(age, 1.16);
            plane(haze_tile, b.at.add(up.scale(0.07 + a * 0.27)), v.right.scale(0.21 + a * 0.05), v.up.scale(0.09 + a * 0.17));
        }
    }
    live = keep;
    finish();
}

pub fn glow(_: fx_mod.Fx, v: View, now: f32) void {
    if (live == 0 or atlas.id == 0) return;
    begin(0);
    for (fires[0..live]) |b| {
        const s = &stamps[b.stamp];
        const t = now - b.start;
        if (t < 0 or t >= lifetime or !visible(v, b.at)) continue;
        const fire = 1 - ramp(2.07, lifetime, t);
        patch(s, haze_tile, b.tone, fire * (0.125 + 0.36 * (1 - ramp(0.02, 0.24, t))));
        tongues(b, v, t, true);
        embers(b, v, t);
    }
    finish();
}

test "repeated pigment is bounded and retaining every hue is independent of the fire pool" {
    var s: Stamp = undefined;
    s.tint = style.rgb(.glacier);
    s.hues = 1;
    s.absorb(.copper);
    const pair = s.tint;
    for (0..750) |_| s.absorb(.copper);
    try std.testing.expectEqual(pair, s.tint);
    for (style.profiles) |profile| s.absorb(profile.effect);
    try std.testing.expectEqual(@as(u8, 31), s.hues);
    for (s.tint) |c| try std.testing.expect(c > 0 and c <= 255);
}

test "downwash only depresses soft ground and fully recovers" {
    try std.testing.expect(groundType(61, 92, 47) == .grass);
    try std.testing.expect(groundType(183, 199, 210) == .snow);
    try std.testing.expect(groundType(211, 178, 140) == .sand);
    try std.testing.expect(groundType(133, 91, 60) == .dirt);
    try std.testing.expect(!groundType(117, 111, 115).soft());
    try std.testing.expect(groundType(58, 108, 128) == .ice);
    try std.testing.expect(groundType(74, 78, 92) == .mineral);
    try std.testing.expect(!Material.unknown.soft() and !Material.wood.soft());
    try std.testing.expect(impulse(0) > 0.99 and impulse(0.56) == 0);
}

test "all atlas frames fade into transparent borders" {
    for (0..cells.len) |tile| {
        for (0..extent(tile)) |i| {
            const uv = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(extent(tile) - 1));
            try std.testing.expect(mask(tile, 0, uv) == 0 and mask(tile, 1, uv) == 0);
            try std.testing.expect(mask(tile, uv, 0) == 0 and mask(tile, uv, 1) == 0);
        }
    }
}
