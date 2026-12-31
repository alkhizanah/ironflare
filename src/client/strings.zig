const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const mesh = @import("mesh.zig");
const stringfx = @import("stringfx.zig");
const palette = @import("courtstyle.zig");
const Bend = stringfx.Bend;
const tennis = @import("tennis.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;

pub const half_wide: f32 = 0.108;
pub const half_long: f32 = 0.142;
pub const middle: f32 = -0.415;
const power: f32 = 2.15;
const mains = 22;
const crosses = 21;
pub const lines = mains + crosses;
const sides = 3;
pub const bent_parts = 10;
const near_r: f32 = 0.0005;
const far_r: f32 = 0.00105;
const close_px: f32 = 420;
const colour: [4]u8 = .{ 236, 233, 218, 255 };

const Line = struct { a: [2]f32, b: [2]f32 };

const Bed = struct {
    model: rl.Model,
    parts: usize,
    r: f32,
    bent: bool = false,

    const max = lines * (bent_parts + 1) * sides;

    var spots: [max][3]f32 = undefined;
    var turns: [max][3]f32 = undefined;

    fn count(b: *const Bed) usize {
        return lines * (b.parts + 1) * sides;
    }

    fn lay(b: *const Bed, bend: Bend) void {
        var n: usize = 0;

        for (0..lines) |i| {
            const l = line(i);
            const along: Vec3 = .{ .y = l.b[0] - l.a[0], .z = l.b[1] - l.a[1] };
            const way = along.normalize();
            const flat = way.cross(.{ .x = 1 });

            for (0..b.parts + 1) |j| {
                const k = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(b.parts));
                const y = std.math.lerp(l.a[0], l.b[0], k);
                const z = std.math.lerp(l.a[1], l.b[1], k);
                const at: Vec3 = .{ .x = bend.depth(y, z), .y = y, .z = middle + z };

                for (0..sides) |s| {
                    const ang = @as(f32, @floatFromInt(s)) / sides * std.math.tau;
                    const out = flat.scale(@cos(ang)).add(.{ .x = @sin(ang) });
                    const p = at.add(out.scale(b.r));

                    spots[n] = .{ p.x, p.y, p.z };
                    turns[n] = .{ out.x, out.y, out.z };
                    n += 1;
                }
            }
        }
    }
};

fn main(i: usize) f32 {
    const k: f32 = @floatFromInt(i / 2);

    return (0.0048 + 0.0096 * k) * @as(f32, if (i % 2 == 0) 1 else -1);
}

fn line(i: usize) Line {
    if (i < mains) {
        const y = main(i);
        const z = half_long * std.math.pow(f32, 1 - std.math.pow(f32, @abs(y) / half_wide, power), 1 / power);

        return .{ .a = .{ y, -z }, .b = .{ y, z } };
    }

    const z = 0.0125 * (@as(f32, @floatFromInt(i - mains)) - 10);
    const y = half_wide * std.math.pow(f32, 1 - std.math.pow(f32, @abs(z) / half_long, power), 1 / power);

    return .{ .a = .{ -y, z }, .b = .{ y, z } };
}

pub fn strand(i: usize, sparse: bool) Line {
    if (!sparse) return line(i);
    const h = @as(f32, @floatFromInt(i % loose_lines)) - 5;
    if (i < loose_lines) {
        const y = loose_main * h;
        const z = half_long * std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(y) / half_wide, power)), 1 / power);
        return .{ .a = .{ y, -z }, .b = .{ y, z } };
    }
    const z = loose_cross * h;
    const y = half_wide * std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(z) / half_long, power)), 1 / power);
    return .{ .a = .{ -y, z }, .b = .{ y, z } };
}

pub fn sag(y: f32, z: f32) f32 {
    const rho = std.math.pow(f32, std.math.pow(f32, @abs(y) / half_wide, power) + std.math.pow(f32, @abs(z) / half_long, power), 1 / power);

    if (rho >= 1) return 0;

    return @min(1, @log(1.0 / @max(rho, 0.01)) / @log(@as(f32, 1.0 / 0.3)));
}

fn build(parts: usize, r: f32, moving: bool) ?Bed {
    var bed: Bed = .{ .model = undefined, .parts = parts, .r = r };
    const n = bed.count();
    const tris = lines * parts * sides * 2;
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(n);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.colors = @ptrCast(rl.MemAlloc(@intCast(n * 4)) orelse return null);
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));

    bed.lay(.{});

    for (0..n) |i| {
        m.vertices[i * 3 ..][0..3].* = Bed.spots[i];
        m.normals[i * 3 ..][0..3].* = Bed.turns[i];
        m.colors[i * 4 ..][0..4].* = colour;
    }

    var at: usize = 0;

    for (0..lines) |i| {
        for (0..parts) |j| {
            for (0..sides) |s| {
                const base = (i * (parts + 1) + j) * sides;
                const a: u16 = @intCast(base + s);
                const b: u16 = @intCast(base + (s + 1) % sides);
                const c = a + sides;
                const d = b + sides;

                m.indices[at..][0..6].* = .{ a, b, c, b, d, c };
                at += 6;
            }
        }
    }

    rl.UploadMesh(&m, moving);
    bed.model = rl.LoadModelFromMesh(m);

    const mat = &bed.model.materials[0];

    mat.maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.38;
    mat.maps[rl.MATERIAL_MAP_METALNESS].value = 0;

    return bed;
}

var still: [2]?Bed = @splat(null);
var bouncy: ?Bed = null;
var ready = false;

fn load() void {
    ready = true;
    still = .{ build(1, near_r, false), build(1, far_r, false) };
    bouncy = build(bent_parts, near_r, true);
}

// Orbit and Manta carry real diagonal wires in the last contiguous range
// of each authored mesh. Keep only that range before the GLB CPU copy is
// discarded. Contact touches one position VBO, never the frame or its UVs.
const WireRange = struct {
    buffer: u32 = 0,
    offset: c_int = 0,
    centre_z: f32 = middle,
    n: usize = 0,
    rest: [1122][3]f32 = undefined,
    bend: Bend = .{},

    fn set(w: *WireRange, next: Bend) void {
        if (w.n == 0 or (w.bend.push == 0 and next.push == 0) or std.meta.eql(w.bend, next)) return;
        w.bend = next;
        const size: c_int = @intCast(w.n * @sizeOf([3]f32));
        if (next.push == 0) {
            rlgl.rlUpdateVertexBuffer(w.buffer, &w.rest, size, w.offset);
            return;
        }
        for (w.rest[0..w.n], 0..) |xyz, i| {
            moving_wires[i] = .{ xyz[0] + next.depth(xyz[1], xyz[2] - w.centre_z), xyz[1], xyz[2] };
        }
        rlgl.rlUpdateVertexBuffer(w.buffer, &moving_wires, size, w.offset);
    }
};

var inserts: [2][3]WireRange = @splat(@splat(.{}));
var moving_wires: [1122][3]f32 = undefined;

pub fn rememberInsert(file: []const u8, level: usize, model: rl.Model) void {
    const index: usize = if (std.mem.eql(u8, file, "Racket_Orbit")) 0 else if (std.mem.eql(u8, file, "Racket_Manta")) 1 else return;
    const w = &inserts[index][level];
    w.n = 0;
    if (model.meshCount != 1) return;
    const m = model.meshes[0];
    if (m.vertices == null or m.vboId == null or m.vboId[0] == 0) return;
    const n: usize = @intCast(m.vertexCount);
    var begin = n;
    while (begin > 0) {
        const vertex = m.vertices[(begin - 1) * 3 ..][0..3];
        if (@abs(vertex[0]) > 0.0026 or vertex[2] > -0.28) break;
        begin -= 1;
    }
    if (n - begin < 6 or n - begin > w.rest.len) return;
    w.n = n - begin;
    w.centre_z = if (index == 1) middle - 0.010 else middle;
    w.buffer = m.vboId[0];
    w.offset = @intCast(begin * @sizeOf([3]f32));
    w.bend = .{};
    for (w.rest[0..w.n], begin..) |*xyz, i| xyz.* = m.vertices[i * 3 ..][0..3].*;
}

pub fn bendInsert(slot: usize, origin: Vec3, basis: Basis, own: bool, near: bool) void {
    const style = tennis.racketStyle(slot);
    if (palette.legacy or (style != 2 and style != 3)) return;
    const guns = @import("gunart.zig");
    if (guns.classicStrings(slot)) return;
    const set = &inserts[style - 2];
    const pixels = gfx.pixelSize(origin, 0.5);
    const level: usize = if (own or (near and pixels >= guns.near_pixels)) 0 else if (pixels >= guns.middle_pixels) 1 else 2;
    const w = if (set[level].n != 0) &set[level] else &set[0];
    if (slot == tennis.state.hit_by and tennis.state.hit_age < 0.13) {
        const response = stringfx.observe(slot, origin, basis, own, false, pressed(slot, basis));
        w.set(response.bend);
    } else w.set(.{});
}

const manta_style = 3;
var glint_texture: ?rl.Texture2D = null;

fn facetTexture() rl.Texture2D {
    const w = 96;
    const h = 32;
    var texels: [h][w][4]u8 = undefined;
    for (&texels, 0..) |*row, j| {
        const y = (@as(f32, @floatFromInt(j)) + 0.5) * (@as(f32, 2) / h) - 1;
        for (row, 0..) |*texel, i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) * (@as(f32, 2) / w) - 1;
            const v = y + 0.48 * x * x;
            const falloff = @max(0, 1 - x * x - y * y);
            const core = 2.15 / (1 + 244 * x * x + 18 * y * y);
            const arc = 1.05 / (1 + 2.7 * x * x + 94 * v * v);
            const cross = 0.95 / (1 + 1900 * x * x + 4 * y * y);
            const white = math.clamp01(core + cross);
            texel.* = .{
                @intFromFloat(83 + 172 * white),
                255,
                @intFromFloat(165 + 90 * white),
                @intFromFloat(math.clamp01((core + arc + cross) * falloff * falloff) * 255),
            };
        }
    }
    const tex = rl.LoadTextureFromImage(.{ .data = &texels, .width = w, .height = h, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    return tex;
}

fn corner(at: Vec3, u: f32, v: f32) void {
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(at.x, at.y, at.z);
}

fn facets(r: *gfx.Renderer, slot: usize, at: Vec3, b: Basis) void {
    const centre = at.add(b.z.scale(middle - 0.010));
    const pixels = gfx.pixelSize(centre, 0.276);
    if (pixels < 56) return;
    const eye = gfx.cullEye().sub(centre).normalize();
    const side = eye.dot(b.x);
    const visible = math.clamp01((@abs(side) - 0.13) * 3) * math.clamp01((pixels - 56) / 76);
    if (visible <= 0) return;
    const lit = visible * (1 - 0.64 * r.environment.night) * (1 - 0.48 * r.environment.rain);
    const half = eye.add(r.sun_dir).normalize();
    const u = half.dot(b.y);
    const v = -half.dot(b.z);
    const sweep = tennis.state.swings[slot].since();
    const contact = math.clamp01(1 - @abs(sweep) * 3.3);
    const t = r.sea_time + @as(f32, @floatFromInt(slot)) * 0.43;
    const face = centre.add(b.x.scale(std.math.copysign(@as(f32, 0.0118), side)));
    if (glint_texture == null) glint_texture = facetTexture();
    r.blend(true);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlSetTexture(glint_texture.?.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    for ([_]f32{ 0.47, 2.19, 3.65, 5.34 }, 0..) |angle, i| {
        const k: f32 = @floatFromInt(i);
        const turn = v * @cos(angle) - u * @sin(angle);
        const phase = t * (2.7 + k * 0.37) + k * 2.21 + turn * 4.6;
        const pulse = 0.5 + 0.5 * @cos(phase);
        const flash = pulse * pulse * pulse;
        const gain = lit * (0.92 + 0.35 * contact) * flash;
        if (gain < 0.045) continue;
        const a = angle + 0.62 * turn + 0.14 * @sin(phase);
        const x = @cos(a);
        const y = @sin(a);
        const p = face.add(b.y.scale(0.1365 * x)).sub(b.z.scale(0.1285 * y));
        const tangent = b.y.scale(-y).sub(b.z.scale(x)).scale(0.020 + 0.009 * flash);
        const radial = b.y.scale(x).sub(b.z.scale(y)).scale(0.0065);
        rlgl.rlColor4ub(255, 255, 255, @intFromFloat(255 * math.clamp01(gain)));
        corner(p.sub(tangent).sub(radial), 0, 0);
        corner(p.sub(tangent).add(radial), 0, 1);
        corner(p.add(tangent).add(radial), 1, 1);
        corner(p.add(tangent).sub(radial), 1, 0);
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndBlendMode();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    r.blend(false);
}

var prism_texture: ?rl.Texture2D = null;

pub fn prepare() void {
    if (palette.legacy) return;
    stringfx.prepare();
    if (glint_texture == null) glint_texture = facetTexture();
    if (assets.mobile) {
        if (weave == null) loadCards();
    } else if (!ready) load();
}

pub fn dropPrism() void {
    stringfx.unload();
    for (&inserts) |*levels| for (levels) |*w| w.set(.{});
    hung = 0;
    if (glint_texture) |tex| rl.UnloadTexture(tex);
    glint_texture = null;
    if (weave) |tex| rl.UnloadTexture(tex);
    weave = null;
    if (taut) |m| rl.UnloadMesh(m);
    if (bowed) |m| rl.UnloadMesh(m);
    taut = null;
    bowed = null;
    for (still) |bed| if (bed) |b| rl.UnloadModel(b.model);
    if (bouncy) |b| rl.UnloadModel(b.model);
    still = @splat(null);
    bouncy = null;
    ready = false;
    if (prism_texture) |tex| rl.UnloadTexture(tex);
    prism_texture = null;
}

fn prismTexture() rl.Texture2D {
    const w = 160;
    const h = 128;
    var data: [h][w][4]u8 = undefined;
    for (&data, 0..) |*row, j| {
        for (row, 0..) |*point, i| {
            const col: f32 = @as(f32, @floatFromInt(i)) + 0.5;
            const y: f32 = @as(f32, @floatFromInt(j)) + 0.5;
            var a: f32 = 0;
            if (i < 128) {
                const u = (col - 64) / 47;
                const v = (y - 64) / 47;
                const r = @sqrt(u * u + v * v);
                const d = @abs(1 - r);
                const wire = @min(@abs(u - 0.24 * @round(u / 0.24)), @abs(v - 0.24 * @round(v / 0.24)));
                const grid = math.clamp01(1 - wire * 51) * math.clamp01((1 - r) * 16);
                a = 0.76 / (1 + 620 * d * d) + 0.35 * math.clamp01(1 - d * 3) + 0.53 * grid + 0.10 * math.clamp01(1 - r);
            } else if (j < 32) {
                const u = (col - 144) / 16;
                const v = (y - 16) / 16;
                const r2 = u * u + v * v;
                const x = @min(@abs(u + 0.23 * v), @abs(v - 0.23 * u));
                a = math.clamp01(1 - r2) * (1.45 / (1 + 350 * x * x) + 1.3 / (1 + 55 * r2));
            }
            point.* = .{ 255, 255, 255, @intFromFloat(255 * math.clamp01(a)) };
        }
    }
    const tex = rl.LoadTextureFromImage(.{ .data = &data, .width = w, .height = h, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    return tex;
}

fn strike(r: *gfx.Renderer, slot: usize, origin: Vec3, b: Basis) void {
    const st = &tennis.state;
    if (r.phase != .main or !tennis.active() or st.phase != .rally or st.hit_by != slot or st.hit_age < 0 or st.hit_age >= 0.16) return;
    const style = tennis.racketStyle(slot);
    const classic = @import("gunart.zig").classicStrings(slot);
    const wide: f32 = if (classic) half_wide else switch (style) {
        2 => 0.158,
        3 => 0.137,
        5 => 0.15,
        else => 0.16,
    };
    const tall: f32 = if (classic) half_long else if (style == 3) 0.129 else 0.147;
    const centre = origin.add(b.z.scale(if (classic) middle else middle - 0.010));
    const side = gfx.cullEye().sub(centre).dot(b.x);
    const face = centre.add(b.x.scale(std.math.copysign(@as(f32, 0.0165), side)));
    const x = b.y.scale(wide);
    const y = b.z.scale(-tall);
    const rx = x.scale(64.0 / 47.0);
    const ry = y.scale(64.0 / 47.0);
    const fade = 1 - st.hit_age / 0.16;
    const hue = if (st.prism.perfect) [3]f32{ 255, 171, 56 } else st.prism.tint;
    if (prism_texture == null) prism_texture = prismTexture();
    r.blend(true);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlSetTexture(prism_texture.?.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(@intFromFloat(hue[0]), @intFromFloat(hue[1]), @intFromFloat(hue[2]), @intFromFloat(255 * fade));
    corner(face.sub(rx).sub(ry), 0, 0);
    corner(face.sub(rx).add(ry), 0, 1);
    corner(face.add(rx).add(ry), 0.797, 1);
    corner(face.add(rx).sub(ry), 0.797, 0);
    for (0..13) |i| {
        const f: f32 = @floatFromInt(i);
        const k = 0.5 + 0.5 * @sin(54 * st.hit_age + f * 3.7);
        const light = k * k * k * fade;
        if (light < 0.025) continue;
        const a = 2.4 * f + 0.8 * @as(f32, @floatFromInt(st.prism.strikes));
        const reach: f32 = if (i < 8) 0.94 else 0.63;
        const p = face.add(x.scale(@cos(a) * reach)).add(y.scale(@sin(a) * reach));
        const u = x.scale(0.23 + 0.53 * k);
        const v = y.scale(0.12 + 0.24 * k);
        rlgl.rlColor4ub(255, 255, 250, @intFromFloat(255 * light));
        corner(p.sub(u).sub(v), 0.803, 0);
        corner(p.sub(u).add(v), 0.803, 0.246);
        corner(p.add(u).add(v), 1, 0.246);
        corner(p.add(u).sub(v), 1, 0);
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndBlendMode();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    r.blend(false);
}

pub fn draw(r: *gfx.Renderer, slot: usize, origin: Vec3, basis: Basis, own: bool) void {
    if (r.phase == .shadow) return;
    const classic = @import("gunart.zig").classicStrings(slot);
    const response = if (r.phase == .main) stringfx.observe(slot, origin, basis, own, classic, pressed(slot, basis)) else stringfx.Reaction{ .bend = .{ .push = pressed(slot, basis) } };
    defer if (palette.legacy) strike(r, slot, origin, basis) else if (!assets.mobile or !classic) stringfx.draw(r, slot, response);
    if (!classic) {
        if (r.phase == .main and slot < tennis.state.swings.len and tennis.racketStyle(slot) == manta_style) facets(r, slot, origin, basis);
        return;
    }

    if (assets.mobile) {
        if (r.phase == .main and hung < queue.len) {
            queue[hung] = .{ .at = origin, .basis = basis, .response = response, .own = own, .slot = slot };
            hung += 1;
        }

        return;
    }

    if (!ready) load();

    const push = response.bend.push;
    const close = own or gfx.pixelSize(origin, 0.68) > close_px;
    const at = mesh.transform(origin, basis, 1);

    if (@abs(push) > 0.0006) {
        if (bouncy) |*b| {
            b.r = if (close) near_r else far_r;
            b.lay(response.bend);

            const m = b.model.meshes[0];

            // The wire cross sections keep their authored orientation.
            // Only their centres change as the string bed flexes.
            rl.UpdateMeshBuffer(m, 0, &Bed.spots, @intCast(b.count() * 12), 0);
            rlgl.rlDisableBackfaceCulling();
            r.drawModelLit(b.model, at);
            rlgl.rlEnableBackfaceCulling();

            return;
        }
    }

    const bed = still[if (close) 0 else 1] orelse return;

    rlgl.rlDisableBackfaceCulling();
    r.drawModelLit(bed.model, at);
    rlgl.rlEnableBackfaceCulling();
}

const page_wide = 256;
const page_tall = 512;
const page_levels = 10;
pub const loose_lines = 11;
const loose_main: f32 = 0.0216;
const loose_cross: f32 = 0.0258;
const loose_r: f32 = 0.0022;
const card_wide = 10;
const card_tall = 12;
const card_spots = (card_wide + 1) * (card_tall + 1);

const Hung = struct { at: Vec3, basis: Basis, response: stringfx.Reaction, own: bool, slot: usize };
const Part = enum { beyond, rest, held };

var queue: [tennis.slots + 1]Hung = undefined;
var hung: usize = 0;
var weave: ?rl.Texture2D = null;
var taut: ?rl.Mesh = null;
var bowed: ?rl.Mesh = null;
var bow: [card_spots * 2][3]f32 = undefined;

fn beyondNet(at: Vec3, eye: Vec3) bool {
    const c = &tennis.state.court;

    return c.local(at)[1] * c.local(eye)[1] < 0;
}

pub fn waiting(part: Part) bool {
    for (queue[0..hung]) |h| {
        if (h.own == (part == .held)) return true;
    }

    return false;
}

pub fn finish(r: *gfx.Renderer, eye: Vec3, part: Part) void {
    if (!assets.mobile) return;

    var kept: usize = 0;

    for (queue[0..hung]) |h| {
        const due = switch (part) {
            .held => h.own,
            .beyond => !h.own and beyondNet(h.at, eye),
            .rest => !h.own,
        };

        if (due) {
            drawCard(r, h);
        } else {
            queue[kept] = h;
            kept += 1;
        }
    }

    hung = kept;
}

fn loadCards() void {
    weave = paint();
    taut = card(1, 1, false);
    bowed = card(card_wide, card_tall, true);
}

fn drawCard(r: *gfx.Renderer, h: Hung) void {
    if (weave == null) loadCards();
    defer stringfx.draw(r, h.slot, h.response);

    const calm = taut orelse return;
    const moving = bowed orelse return;
    const pushed = @abs(h.response.bend.push) > 0.0006;

    if (pushed) {
        layCard(card_wide, card_tall, h.response.bend);
        rl.UpdateMeshBuffer(moving, 0, &bow, @sizeOf(@TypeOf(bow)), 0);
    }

    const cloth = weave orelse return;
    const b = h.basis;
    const at = [16]f32{ b.x.x, b.x.y, b.x.z, 0, b.y.x, b.y.y, b.y.z, 0, b.z.x, b.z.y, b.z.z, 0, h.at.x, h.at.y, h.at.z, 1 };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);
    rlgl.rlPushMatrix();
    rlgl.rlMultMatrixf(&at);
    r.setSurface(.{ .roughness = 0.38 });
    r.drawVeil(if (pushed) moving else calm, cloth, .{
        .wind = @splat(0),
        .hit = @splat(0),
        .burns = @splat(gfx.unburnt),
        .across = .{ 1, 0, 0 },
        .along = .{ 0, 0, 1 },
    });
    r.setSurface(.{ .roughness = 0.5 });
    rlgl.rlPopMatrix();
}

fn layCard(wide: usize, tall: usize, bend: Bend) void {
    const n = (wide + 1) * (tall + 1);

    for (0..n) |i| {
        const u = @as(f32, @floatFromInt(i % (wide + 1))) / @as(f32, @floatFromInt(wide));
        const v = @as(f32, @floatFromInt(i / (wide + 1))) / @as(f32, @floatFromInt(tall));
        const y = (u * 2 - 1) * half_wide;
        const z = (v * 2 - 1) * half_long;

        bow[i] = .{ bend.depth(y, z), y, middle + z };
        bow[n + i] = bow[i];
    }
}

fn card(wide: usize, tall: usize, moving: bool) ?rl.Mesh {
    const half = (wide + 1) * (tall + 1);
    const n = half * 2;
    const tris = wide * tall * 4;
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(n);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 8)) orelse return null));
    m.tangents = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 16)) orelse return null));
    m.colors = @ptrCast(rl.MemAlloc(@intCast(n * 4)) orelse return null);
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));

    layCard(wide, tall, .{});

    for (0..n) |i| {
        const side: f32 = if (i < half) 1 else -1;

        m.vertices[i * 3 ..][0..3].* = bow[i];
        m.normals[i * 3 ..][0..3].* = .{ side * 0.6, 0, -0.8 };
        m.texcoords[i * 2 ..][0..2].* = .{ bow[i][1] / half_wide * 0.5 + 0.5, (bow[i][2] - middle) / half_long * 0.5 + 0.5 };
        m.tangents[i * 4 ..][0..4].* = @splat(0);
        m.colors[i * 4 ..][0..4].* = @splat(255);
    }

    var at: usize = 0;

    for (0..tall) |j| {
        for (0..wide) |i| {
            const a: u16 = @intCast(j * (wide + 1) + i);
            const b = a + 1;
            const c: u16 = @intCast(a + wide + 1);
            const d = c + 1;
            const o: u16 = @intCast(half);

            m.indices[at..][0..12].* = .{ a, b, c, b, d, c, a + o, c + o, b + o, b + o, c + o, d + o };
            at += 12;
        }
    }

    rl.UploadMesh(&m, moving);

    return m;
}

fn hit(at: f32, spot: f32, cell: f32, r: f32) f32 {
    const wide = @max(2 * r, cell);
    const over = @min(at + cell / 2, spot + wide / 2) - @max(at - cell / 2, spot - wide / 2);

    return math.clamp01(over / cell) * @min(1, 2 * r / wide);
}

fn paint() ?rl.Texture2D {
    const gpa = std.heap.page_allocator;
    var total: usize = 0;

    for (0..page_levels) |l| total += @max(1, @as(usize, page_wide) >> @intCast(l)) * @max(1, @as(usize, page_tall) >> @intCast(l));

    const data = gpa.alloc([4]u8, total) catch return null;

    defer gpa.free(data);

    var from: usize = 0;

    for (0..page_levels) |l| {
        const wide = @max(1, @as(usize, page_wide) >> @intCast(l));
        const tall = @max(1, @as(usize, page_tall) >> @intCast(l));
        const cell_y = 2 * half_wide / @as(f32, @floatFromInt(wide));
        const cell_z = 2 * half_long / @as(f32, @floatFromInt(tall));
        const loose = l >= 2;
        const r: f32 = if (loose) loose_r else near_r;
        var up: [page_wide]f32 = @splat(0);

        for (0..wide) |i| {
            const y = (@as(f32, @floatFromInt(i)) + 0.5) * cell_y - half_wide;

            if (loose) {
                for (0..loose_lines) |k| up[i] = @min(1, up[i] + hit(y, loose_main * (@as(f32, @floatFromInt(k)) - 5), cell_y, r));
            } else {
                for (0..mains) |k| up[i] = @min(1, up[i] + hit(y, main(k), cell_y, r));
            }
        }

        for (0..tall) |j| {
            const z = (@as(f32, @floatFromInt(j)) + 0.5) * cell_z - half_long;
            const reach = half_wide * std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(z) / half_long, power)), 1 / power);
            var over: f32 = 0;

            if (loose) {
                for (0..loose_lines) |k| over = @min(1, over + hit(z, loose_cross * (@as(f32, @floatFromInt(k)) - 5), cell_z, r));
            } else {
                for (0..crosses) |k| over = @min(1, over + hit(z, 0.0125 * (@as(f32, @floatFromInt(k)) - 10), cell_z, r));
            }

            for (0..wide) |i| {
                const y = (@as(f32, @floatFromInt(i)) + 0.5) * cell_y - half_wide;
                const inside = math.clamp01((reach - @abs(y)) / cell_y + 0.5);
                const cover = (1 - (1 - up[i]) * (1 - over)) * inside;

                data[from + j * wide + i] = .{ colour[0], colour[1], colour[2], @intFromFloat(@round(cover * 255)) };
            }
        }

        from += wide * tall;
    }

    const id = rlgl.rlLoadTexture(data.ptr, page_wide, page_tall, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, page_levels);

    if (id == 0) return null;

    const tex: rl.Texture2D = .{ .id = id, .width = page_wide, .height = page_tall, .mipmaps = page_levels, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    @import("mips.zig").surface(tex);
    if (assets.mobile) rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);

    return tex;
}

fn pressed(slot: usize, basis: Basis) f32 {
    const give = tennis.giveOf(slot).strings;

    return if (basis.x.dot(tennis.state.hit_way) > 0) -give else give;
}

test "strings end on the frame and give most in the middle" {
    for (0..lines) |i| {
        const l = line(i);

        try std.testing.expect(sag(l.a[0], l.a[1]) < 0.01);
        try std.testing.expect(sag(l.b[0], l.b[1]) < 0.01);
    }

    try std.testing.expect(sag(0, 0) == 1);
    try std.testing.expect(sag(0.06, 0) < 0.8);
}

test "only the embedded string vertex suffix is retained from a racket mesh" {
    var coords: [8][3]f32 = .{
        .{ 0.009, 0.11, -0.415 }, .{ 0.009, 0.108, -0.414 },
        .{ 0.001, -0.09, -0.50 }, .{ 0.001, -0.09, -0.50 },
        .{ 0.001, -0.09, -0.50 }, .{ 0.001, 0.09, -0.33 },
        .{ 0.001, 0.09, -0.33 },  .{ 0.001, 0.09, -0.33 },
    };
    var buffer = [_]c_uint{37};
    var part = std.mem.zeroes(rl.Mesh);
    part.vertexCount = coords.len;
    part.vertices = @ptrCast(&coords);
    part.vboId = &buffer;
    var model = std.mem.zeroes(rl.Model);
    model.meshCount = 1;
    model.meshes = &part;
    const w = &inserts[0][0];
    defer w.n = 0;
    rememberInsert("Racket_Orbit", 0, model);
    try std.testing.expectEqual(@as(usize, 6), w.n);
    try std.testing.expectEqual(@as(c_int, 24), w.offset);
    try std.testing.expectEqualSlices([3]f32, coords[2..], w.rest[0..w.n]);
}
