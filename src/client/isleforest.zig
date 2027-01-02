const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const propart = @import("propart.zig");
const flora = @import("flora.zig");
const settings = @import("settings.zig");

const bigground = @import("bigground.zig");
const battle = shared.maps.battle;
const plants = shared.maps.battle_plants;
const Vec3 = shared.math.Vec3;
const smooth = shared.terrain.smooth;

const cell: f32 = 64;
const across = 36;
const kind_n = 8;
const level_n = 4;
const max_moving = 8000;
const spare_trees = 14;

pub const near_cast: f32 = 110;

const Crown = battle.Crown;
const Group = struct { start: u32 = 0, count: u32 = 0, low: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, high: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 }, scale: f32 = 0 };
const Plot = struct { low: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 }, high: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 }, at: u16 = 0 };
const Sight = struct { seen: bool = false, near: f32 = 0, far: f32 = 0 };
const Band = struct { from: f32, to: f32 };
const Run = struct { start: u32 = 0, count: u32 = 0 };
const Batch = struct { gap: f32, kind: u8, run: Run };

var dark: ?bool = null;

pub var solid_from: usize = 2;
pub var triangles: u64 = 0;

const steps = if (assets.mobile) [3]f32{ 170, 420, 640 } else [3]f32{ 420, 640, 1200 };

const gpa = std.heap.page_allocator;

var groups: []Group = &.{};
var plots: [across * across]Plot = undefined;
var plot_n: usize = 0;
var sights: [across * across]Sight = @splat(.{});
var stems: [][16]f32 = &.{};
var fixed: c_uint = 0;
var moving: [3]c_uint = @splat(0);
var now: usize = 0;
var stage: [][16]f32 = &.{};
var models: [kind_n][level_n]?rl.Model = @splat(@splat(null));

fn jitter(k: usize, seed: usize) f32 {
    const h: u32 = (@as(u32, @intCast(k)) *% 0x9e3779b1 ^ @as(u32, @intCast(seed)) *% 0x85ebca77) *% 0x2c1b3c6d;

    return @as(f32, @floatFromInt((h ^ (h >> 15)) & 1023)) / 1023.0;
}

const Ring = struct { n: usize, r: f32, y: f32, tone: f32 };
const Lobe = struct { x: f32 = 0, z: f32 = 0, y: f32 = 0, size: f32 = 1 };

fn canopy(c: Crown, lobes: []const Lobe, rings: []const Ring, fit: f32, seed: usize, bark: ?f32) rl.Model {
    var b: mesh.Builder = .{};

    for (lobes, 0..) |lobe, k| {
        var part = c;

        part.w *= fit;
        part.h *= fit;
        part.reach *= lobe.size;
        part.top = c.base + (c.top - c.base) * (1 - lobe.y);
        if (blended() and (bark == null or c.base < stem_base) and k == 0) {
            const rim = rings[rings.len - 1].y;
            part.base = @min(part.base, (0.16 - part.top * rim) / (1 - rim));
        }
        part.x = c.x + lobe.x * c.reach;
        part.z = c.z + lobe.z * c.reach;
        dome(&b, part, rings, seed + k * 41);
    }

    if (bark) |u| {
        if (c.base >= (if (blended()) stem_base else 1.51)) stem(&b, c, u);
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn shade(tint: [3]f32, lit: f32) [3]u8 {
    var out: [3]u8 = undefined;

    for (&out, tint) |*o, t| o.* = @intFromFloat(t * lit);

    return out;
}

fn dome(b: *mesh.Builder, c: Crown, rings: []const Ring, seed: usize) void {
    const tall = c.top - c.base;

    const Point = struct { p: Vec3, n: Vec3, tone: [3]u8 };
    const at = struct {
        fn at(k: Crown, ring: Ring, i: usize, salt: usize, high: f32) Point {
            const a = (@as(f32, @floatFromInt(i % ring.n)) + 0.4 * jitter(i % ring.n, salt)) / @as(f32, @floatFromInt(ring.n)) * std.math.tau;
            const r = k.reach * ring.r * (if (blended()) 0.78 + 0.4 * jitter(i % ring.n, salt + 9) else 0.84 + 0.3 * jitter(i % ring.n, salt + 9));
            const bob: f32 = if (blended()) 0.16 else 0.09;
            const out: Vec3 = .{ .x = @cos(a), .z = @sin(a) };
            const lit = 255 * ring.tone * (0.8 + 0.2 * jitter(i % ring.n, salt + 5));

            return .{
                .p = .{ .x = k.x + out.x * r, .y = k.base + high * (ring.y + bob * (jitter(i % ring.n, salt + 3) - 0.5)), .z = k.z + out.z * r },
                .n = out.scale(ring.r).add(.{ .y = 0.04 + ring.y * 0.9 }).normalize(),
                .tone = shade(k.tint, lit),
            };
        }
    }.at;
    const top: Point = .{ .p = .{ .x = c.x, .y = c.top, .z = c.z }, .n = .{ .y = 1 }, .tone = shade(c.tint, 255) };
    const near = c.v - c.h;
    const far = c.v + c.h * 0.5;

    for (0..rings[0].n) |i| {
        const p = at(c, rings[0], i, seed, tall);
        const q = at(c, rings[0], i + 1, seed, tall);
        const side: f32 = if ((i + seed) % 2 == 0) c.w else -c.w;

        b.smoothUvTri(.{ top.p, q.p, p.p }, .{ top.n, q.n, p.n }, .{ top.tone, q.tone, p.tone }, .{ .{ c.u, far }, .{ c.u + side, near }, .{ c.u - side, near } });
    }

    for (rings[1..], 0..) |low, k| {
        const high = rings[k];

        for (0..low.n) |i| {
            const p = at(c, high, i, seed + k * 17, tall);
            const q = at(c, high, i + 1, seed + k * 17, tall);
            const s = at(c, low, i, seed + (k + 1) * 17, tall);
            const t = at(c, low, i + 1, seed + (k + 1) * 17, tall);
            const side: f32 = if ((i + seed) % 2 == 0) c.w else -c.w;
            const l = c.u - side;
            const r = c.u + side;

            outward(b, .{ p.p, q.p, s.p }, .{ p.n, q.n, s.n }, .{ p.tone, q.tone, s.tone }, .{ .{ l, near }, .{ r, near }, .{ l, far } });
            outward(b, .{ q.p, t.p, s.p }, .{ q.n, t.n, s.n }, .{ q.tone, t.tone, s.tone }, .{ .{ r, near }, .{ r, far }, .{ l, far } });
        }
    }
}

fn outward(b: *mesh.Builder, p: [3]Vec3, n: [3]Vec3, tones: [3][3]u8, coords: [3][2]f32) void {
    b.uv_triangles.append(std.heap.page_allocator, .{ .first = b.count, .coords = coords }) catch return;
    b.rawTri(p, n, tones);
}

const winter = [3]f32{ 0.88, 0.95, 1.0 };

fn wintry(tint: [3]f32, snow: f32, lit: f32) [3]u8 {
    var out: [3]f32 = undefined;

    for (&out, tint, winter) |*o, t, s| o.* = t + (s - t) * std.math.clamp(snow, 0, 1);

    return shade(out, 255 * lit);
}

fn skirts(c: Crown, tiers: usize, points: usize, seed: usize) rl.Model {
    var b: mesh.Builder = .{};
    const tall = c.top - c.base;
    const count: f32 = @floatFromInt(tiers);

    for (0..tiers) |t| {
        const s = @as(f32, @floatFromInt(t)) / count;
        const foot = c.base + tall * s * 0.92;
        const tip: Vec3 = .{ .y = if (t + 1 == tiers) c.top else @min(c.top, foot + tall * 1.7 / count) };
        const wide = c.reach * (1.02 - 0.72 * s);
        const crest: f32 = if (t + 1 == tiers) 1 else 0.6;
        var rim: [12]Vec3 = undefined;
        var out: [12]Vec3 = undefined;
        var tone: [12][3]u8 = undefined;

        for (0..points) |i| {
            const salt = seed + t * 17;
            const notch = i % 2 == 1;
            const a = (@as(f32, @floatFromInt(i)) + 0.5 * jitter(i, salt)) / @as(f32, @floatFromInt(points)) * std.math.tau + s * 2.1;
            const r = wide * (if (notch) @as(f32, 0.56) else 0.86 + 0.3 * jitter(i, salt + 9));
            const lift = tall / count * (if (notch) @as(f32, 0.24) else 0.1 * jitter(i, salt + 3));

            rim[i] = .{ .x = @cos(a) * r, .y = foot + lift, .z = @sin(a) * r };
            out[i] = (Vec3{ .x = @cos(a), .y = 0.55, .z = @sin(a) }).normalize();
            tone[i] = wintry(c.tint, if (notch) 0 else c.snow * (0.3 + 1.5 * jitter(i, salt + 11)), if (notch) 0.62 else 0.95);
        }

        for (0..points) |i| {
            const k = (i + 1) % points;
            const side: f32 = if (i % 2 == 0) c.w else -c.w;

            b.smoothUvTri(.{ tip, rim[k], rim[i] }, .{ .{ .y = 1 }, out[k], out[i] }, .{ wintry(c.tint, c.snow * crest, crest), tone[k], tone[i] }, .{ .{ c.u, c.v - c.h }, .{ c.u + side, c.v + c.h }, .{ c.u - side, c.v + c.h } });
        }
    }

    if (c.base > 0.6) stem(&b, c, c.u);

    return rl.LoadModelFromMesh(b.finishIndexed());
}

fn bare(c: Crown, arms: usize, seed: usize) rl.Model {
    var b: mesh.Builder = .{};
    const tint = wintry(c.tint, 0, 0.9);
    const Limb = struct { from: Vec3, to: Vec3, thick: f32 };
    var limbs: [8]Limb = undefined;

    limbs[0] = .{ .from = .{}, .to = .{ .x = 0.25, .y = c.top, .z = 0.1 }, .thick = 0.17 };

    for (1..arms + 1) |i| {
        const a = 2.39996 * @as(f32, @floatFromInt(i)) + jitter(i, seed);
        const high = c.base + (c.top - c.base) * (0.1 + 0.62 * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(arms)));

        limbs[i] = .{ .from = .{ .y = high }, .to = .{ .x = @cos(a) * c.reach, .y = high + 0.7 + jitter(i, seed + 2), .z = @sin(a) * c.reach }, .thick = 0.08 };
    }

    for (limbs[0 .. arms + 1], 0..) |limb, k| {
        for (0..if (k == 0) @as(usize, 3) else 2) |i| {
            const a = @as(f32, @floatFromInt(i)) * 2.0944;
            const e = a + 2.0944;
            const p: Vec3 = .{ .x = @cos(a) * limb.thick, .y = if (k == 0) 0 else -limb.thick, .z = @sin(a) * limb.thick };
            const q: Vec3 = .{ .x = @cos(e) * limb.thick, .y = p.y, .z = @sin(e) * limb.thick };

            b.smoothUvTri(.{ limb.to, limb.from.add(q), limb.from.add(p) }, @splat(p.add(q).add(.{ .y = 0.1 }).normalize()), @splat(tint), .{ .{ c.u, c.v - c.h }, .{ c.u + c.w, c.v + c.h }, .{ c.u - c.w, c.v + c.h } });
        }
    }

    return rl.LoadModelFromMesh(b.finishIndexed());
}

const stem_base: f32 = 0.9;

fn leafed(c: Crown, file: []const u8) Crown {
    const Leaf = struct { name: []const u8, at: [4]f32, dim: f32 = 1 };
    const leaves = [_]Leaf{
        .{ .name = "forest/oak", .at = .{ 0.115, 0.396, 0.105, 0.091 } },
        .{ .name = "islands/pine", .at = .{ 0.303, 0.133, 0.15, 0.11 } },
        .{ .name = "battle/slender", .at = .{ 0.203, 0.074, 0.05, 0.046 }, .dim = 0.8 },
        .{ .name = "islands/olive", .at = .{ 0.156, 0.297, 0.102, 0.085 } },
        .{ .name = "battle/broad", .at = .{ 0.221, 0.086, 0.05, 0.063 }, .dim = 0.76 },
        .{ .name = "battle/scrub", .at = .{ 0.221, 0.345, 0.14, 0.14 } },
    };
    var out = c;

    for (leaves) |leaf| {
        if (std.mem.indexOf(u8, file, leaf.name) == null) continue;

        out.u = leaf.at[0];
        out.v = leaf.at[1];
        out.w = leaf.at[2];
        out.h = leaf.at[3];

        for (&out.tint) |*t| t.* *= leaf.dim;
    }

    return out;
}

fn barkOf(file: []const u8) f32 {
    if (std.mem.indexOf(u8, file, "olive") != null) return 0.777;
    if (std.mem.indexOf(u8, file, "slender") != null) return 0.757;
    if (std.mem.indexOf(u8, file, "oak") != null) return 0.752;

    return 0.741;
}

fn stem(b: *mesh.Builder, c: Crown, bark: f32) void {
    const island = blended();
    const tip: Vec3 = .{ .x = c.x * 0.8, .y = if (island) c.base + (c.top - c.base) * 0.83 else c.base + 1.2 };
    const radius: f32 = if (island) 0.34 else 0.24;
    const foot: f32 = if (island) -0.35 else 0;
    const tint: [3]u8 = if (island) .{ 205, 205, 205 } else .{ 150, 104, 140 };
    const grain: [2]f32 = if (island) .{ bark, 0.88 } else .{ c.u, c.v };

    for (0..3) |i| {
        const a = @as(f32, @floatFromInt(i)) * 2.0944;
        const e = a + 2.0944;
        const p: Vec3 = .{ .x = @cos(a) * radius, .y = foot, .z = @sin(a) * radius };
        const q: Vec3 = .{ .x = @cos(e) * radius, .y = foot, .z = @sin(e) * radius };
        const n = p.add(q).sub(.{ .y = 2 * foot }).normalize();

        b.smoothUvTri(.{ tip, q, p }, @splat(n), @splat(tint), @splat(grain));
    }
}

fn star(fronds: usize, segs: usize) rl.Model {
    var b: mesh.Builder = .{};
    const crown: Vec3 = .{ .x = 1.65, .y = 8.45, .z = 0.03 };

    const island = blended();
    const count = if (island) fronds - 1 else fronds;
    const leaf: [3]u8 = if (island) .{ 130, 134, 130 } else .{ 166, 192, 172 };

    for (0..count) |i| {
        const turn = 2.39996 * @as(f32, @floatFromInt(i));
        const out: Vec3 = .{ .x = @cos(turn), .z = @sin(turn) };
        const frond_width: f32 = if (island) 0.79 else 0.62;
        const side: Vec3 = .{ .x = -out.z * frond_width, .z = out.x * frond_width };
        const rise = ([3]f32{ 1.3, 0.75, 0.15 })[i % 3];

        for (0..segs) |j| {
            const ends = [2]f32{ @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(segs)), @as(f32, @floatFromInt(j + 1)) / @as(f32, @floatFromInt(segs)) };
            var p: [2]Vec3 = undefined;
            var v: [2]f32 = undefined;

            for (ends, 0..) |t, e| {
                const arch = if (island) rise * 2.15 else rise * 1.6;

                p[e] = crown.add(out.scale(2.8 * t)).add(.{ .y = arch * t - 1.9 * t * t });
                // The fine fern cutout vanishes in the mips seen from offshore.
                // Use the dense leaf centre on the two tropical battle maps.
                v[e] = if (island) (418 - 42 * t) / 512 else (497 - 141 * t) / 512;
            }

            const n = out.scale(0.4).add(.{ .y = 1 }).normalize();
            const l: f32 = if (island) 184.5 / 512.0 else 94.5 / 512.0;
            const r: f32 = if (island) 215.5 / 512.0 else 153.5 / 512.0;

            b.smoothUvTri(.{ p[0].sub(side), p[0].add(side), p[1].add(side) }, @splat(n), @splat(leaf), .{ .{ l, v[0] }, .{ r, v[0] }, .{ r, v[1] } });
            b.smoothUvTri(.{ p[0].sub(side), p[1].add(side), p[1].sub(side) }, @splat(n), @splat(leaf), .{ .{ l, v[0] }, .{ r, v[1] }, .{ l, v[1] } });
        }
    }

    for ([_]Vec3{ .{ .x = 0.17 }, .{ .z = 0.17 } }) |half| {
        const n: Vec3 = .{ .x = half.z, .y = 0.4, .z = half.x };

        if (island) {
            const base = half.scale(if (segs == 2) 1.25 else 1.6);
            const high = base.scale(0.8);
            const foot = Vec3{ .y = -0.36 };
            const normal = n.normalize();
            const tint = [3]u8{ 158, 196, 250 };

            b.smoothUvTri(.{ foot.add(base), foot.sub(base), crown.sub(high) }, @splat(normal), @splat(tint), .{ .{ 0.75, 0.85 }, .{ 0.8, 0.85 }, .{ 0.8, 0.72 } });
            b.smoothUvTri(.{ foot.add(base), crown.sub(high), crown.add(high) }, @splat(normal), @splat(tint), .{ .{ 0.75, 0.85 }, .{ 0.8, 0.72 }, .{ 0.75, 0.72 } });
        } else {
            b.smoothUvTri(.{ half, half.scale(-1), crown }, @splat(n.normalize()), @splat(.{ 158, 150, 140 }), .{ .{ 0.75, 0.86 }, .{ 0.8, 0.86 }, .{ 0.78, 0.7 } });
        }
    }

    const model = rl.LoadModelFromMesh(b.finishIndexed());

    propart.plantSheet(model);

    return model;
}

pub fn stuff(model: rl.Model, info: shared.props.Info) void {
    const island = battle.current() orelse return;

    if (info.group != .tree or model.materialCount < 2) return;

    for (island.trees) |tree| {
        if (tree.form != .round or !std.mem.eql(u8, shared.props.info(tree.prop).file, info.file)) continue;

        for (0..@intCast(model.meshCount)) |m| {
            if (model.meshMaterial[m] == model.materialCount - 1) fillCrown(@ptrCast(&model.meshes[m]), tree.crown);
        }

        return;
    }
}

fn fillCrown(part: *rl.Mesh, c: Crown) void {
    const around = 6;
    const extra = around * 2 + 2;
    const had: usize = @intCast(part.vertexCount);
    const faces_had: usize = @intCast(part.triangleCount);
    const n = had + extra;

    if (part.vertices == null or part.normals == null or part.texcoords == null or part.colors == null or part.indices == null or n > 65535) return;

    const ext = @import("meshext.zig");
    var next = ext.begin(part, extra, around * 4) orelse return;
    const box = rl.GetMeshBoundingBox(part.*);
    const low = @max(box.min.y, c.base);
    const middle: Vec3 = .{ .x = (box.min.x + box.max.x) / 2, .y = low + (box.max.y - low) * 0.56, .z = (box.min.z + box.max.z) / 2 };
    const half: Vec3 = .{ .x = (box.max.x - box.min.x) * 0.29, .y = (box.max.y - low) * 0.27, .z = (box.max.z - box.min.z) * 0.29 };

    var mean = [3]f32{ 0, 0, 0 };

    for (0..had) |v| {
        for (&mean, part.colors[v * 4 ..][0..3]) |*sum, tone| sum.* += @floatFromInt(tone);
    }

    for (&mean) |*sum| sum.* /= @floatFromInt(had);

    for (0..extra) |i| {
        const v = had + i;
        const ring = i / around;
        const pole = i >= around * 2;
        const a = (@as(f32, @floatFromInt(i % around)) + 0.5 * @as(f32, @floatFromInt(ring % 2)) + 0.3 * jitter(i, 71)) / around * std.math.tau;
        const y: f32 = if (pole) (if (i == around * 2) 1 else -1) else ([2]f32{ 0.42, -0.38 })[ring];
        const r = if (pole) 0 else @sqrt(1 - y * y) * (0.86 + 0.28 * jitter(i, 73));
        const out: Vec3 = .{ .x = @cos(a) * r, .y = y, .z = @sin(a) * r };
        const lit = 0.5 + 0.2 * (y + 1);

        next.vertices[v * 3 ..][0..3].* = .{ middle.x + out.x * half.x, middle.y + out.y * half.y, middle.z + out.z * half.z };
        const normal = (Vec3{ .x = out.x / @max(half.x, 0.001), .y = out.y / @max(half.y, 0.001), .z = out.z / @max(half.z, 0.001) }).normalize();
        next.normals[v * 3 ..][0..3].* = .{ normal.x, normal.y, normal.z };
        next.texcoords[v * 2 ..][0..2].* = .{ c.u + (if (i % 2 == 0) c.w else -c.w) * 0.6, c.v + (if (pole) c.h else -c.h) * 0.4 };

        if (next.texcoords2 != null) next.texcoords2[v * 2 ..][0..2].* = part.texcoords2[0..2].*;
        if (next.tangents != null) next.tangents[v * 4 ..][0..4].* = part.tangents[0..4].*;

        for (next.colors[v * 4 ..][0..3], shade(mean, lit)) |*to, tone| to.* = tone;

        next.colors[v * 4 + 3] = part.colors[3];
    }

    var at = faces_had * 3;

    for (0..around) |i| {
        const j = (i + 1) % around;
        const tris = [4][3]usize{
            .{ around * 2, j, i },          .{ i, j, around + i },
            .{ j, around + j, around + i }, .{ around * 2 + 1, around + i, around + j },
        };

        for (tris) |t| {
            for (t) |k| {
                next.indices[at] = @intCast(had + k);
                at += 1;
            }
        }
    }

    ext.finish(part, &next);
}

fn owned(k: usize) bool {
    const list = bigground.map().trees;

    return k < list.len and flora.owns(shared.props.info(list[k].prop));
}

fn column(v: f32) usize {
    return @intFromFloat(std.math.clamp(@floor(v / cell) + across / 2, 0, across - 1));
}

fn load(scenery: *const propart.Props) void {
    const all = plants.list.items;
    const trees = bigground.map().trees;

    groups = gpa.alloc(Group, kind_n * across * across) catch return;

    for (groups) |*g| g.* = .{};

    var total: usize = 0;

    for (all) |p| {
        const k: usize = p.kind;

        if (k >= trees.len) continue;

        groups[(k * across + column(p.pos.z)) * across + column(p.pos.x)].count += 1;
        total += 1;
    }

    var at: u32 = 0;

    for (groups) |*g| {
        g.start = at;
        at += g.count;
        g.count = 0;
    }

    stems = gpa.alloc([16]f32, total) catch return;
    stage = gpa.alloc([16]f32, max_moving) catch return;

    for (all) |p| {
        const k: usize = p.kind;

        if (k >= trees.len) continue;

        const g = &groups[(k * across + column(p.pos.z)) * across + column(p.pos.x)];
        const m = mesh.transform(p.pos, mesh.Basis.yawed(p.yaw), p.scale);
        const wide = trees[k].crown.reach * p.scale;

        stems[g.start + g.count] = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, 1 };
        if (blended()) shadeOf(&stems[g.start + g.count]);
        g.count += 1;
        g.scale = @max(g.scale, p.scale);
        g.low = .{ .x = @min(g.low.x, p.pos.x - wide), .y = @min(g.low.y, p.pos.y), .z = @min(g.low.z, p.pos.z - wide) };
        g.high = .{ .x = @max(g.high.x, p.pos.x + wide), .y = @max(g.high.y, p.pos.y + trees[k].crown.top * p.scale), .z = @max(g.high.z, p.pos.z + wide) };
    }

    plot_n = 0;

    for (0..across * across) |i| {
        var plot: Plot = .{ .at = @intCast(i) };

        for (0..kind_n) |k| {
            const g = &groups[k * across * across + i];

            if (g.count == 0) continue;

            plot.low = .{ .x = @min(plot.low.x, g.low.x), .y = @min(plot.low.y, g.low.y), .z = @min(plot.low.z, g.low.z) };
            plot.high = .{ .x = @max(plot.high.x, g.high.x), .y = @max(plot.high.y, g.high.y), .z = @max(plot.high.z, g.high.z) };
        }

        if (plot.high.x < plot.low.x) continue;

        plots[plot_n] = plot;
        plot_n += 1;
    }

    fixed = rlgl.rlLoadVertexBuffer(stems.ptr, @intCast(stems.len * 64), false);

    for (&moving) |*v| v.* = rlgl.rlLoadVertexBuffer(null, max_moving * 64, true);

    for (models[0..trees.len], trees, 0..) |*set, tree, k| {
        if (tree.form == .palm) {
            set.* = .{ star(11, 2), star(8, 2), star(7, 1), star(5, 1) };

            continue;
        }

        const card = scenery.slots[@backingInt(tree.prop)].lod orelse continue;
        const c = if (blended()) leafed(tree.crown, shared.props.info(tree.prop).file) else tree.crown;
        const slim = tree.form == .slim;
        const cone = tree.form == .cone;
        const bushy: []const Lobe = if (cone) &.{ .{}, .{ .y = 0.34, .size = 1.12 } } else if (slim) &.{.{}} else &.{ .{ .x = -0.3, .z = 0.18, .size = 0.78 }, .{ .x = 0.36, .z = 0.3, .y = 0.17, .size = 0.68 }, .{ .x = 0.08, .z = -0.38, .y = 0.27, .size = 0.7 } };
        const crest: f32 = if (blended()) 0.97 else 0.88;
        const under: f32 = if (blended()) 0.62 else 0.46;
        const full = [_]Ring{ .{ .n = 6, .r = 0.66, .y = 0.84, .tone = crest }, .{ .n = 6, .r = 1, .y = 0.4, .tone = under } };
        const low = [_]Ring{ .{ .n = 5, .r = 0.68, .y = 0.86, .tone = crest }, .{ .n = 5, .r = 0.98, .y = 0.4, .tone = under } };

        const spire = [_]Ring{ .{ .n = 6, .r = 0.34, .y = 0.60, .tone = 0.95 }, .{ .n = 7, .r = 1, .y = 0.03, .tone = 0.52 } };
        const plain = [_]Ring{.{ .n = 5, .r = 0.98, .y = 0.04, .tone = 0.62 }};
        const hat = [_]Ring{.{ .n = 5, .r = 1.04, .y = 0.44, .tone = if (blended()) 0.80 else 0.56 }};
        const clump = [_]Ring{ .{ .n = 5, .r = 0.84, .y = 0.71, .tone = crest * 0.94 }, .{ .n = 5, .r = 0.50, .y = 0.07, .tone = 0.5 } };
        const lens = [_]Ring{ .{ .n = 6, .r = 0.94, .y = 0.60, .tone = crest * 0.94 }, .{ .n = 6, .r = 0.52, .y = 0.10, .tone = 0.5 } };
        const round = [_]Ring{ .{ .n = 5, .r = 0.64, .y = 0.87, .tone = crest }, .{ .n = 5, .r = 1, .y = 0.52, .tone = 0.74 }, .{ .n = 5, .r = 0.54, .y = 0.10, .tone = 0.48 } };
        const leafy = blended() and !cone and !slim;
        const plainest = assets.mobile or settings.map_detail == 0;
        const near: []const Ring = if (cone) &spire else if (!leafy) &full else if (plainest) &clump else &round;
        const middle: []const Ring = if (!leafy) near else if (plainest) &clump else if (settings.map_detail == 1) &lens else &round;
        const far: []const Ring = if (cone) &plain else if (leafy) &clump else &low;
        const bark = barkOf(shared.props.info(tree.prop).file);

        if (c.snow > 0) {
            set.* = if (slim) .{ bare(c, 5, k), bare(c, 4, k), bare(c, 2, k), bare(c, 0, k) } else .{ skirts(c, 4, 8, k), skirts(c, 3, 8, k), skirts(c, 2, 6, k), skirts(c, 1, 6, k) };

            for (set) |m| m.?.materials[0].maps[0].texture = card.materials[@intCast(card.meshMaterial[0])].maps[0].texture;

            continue;
        }

        set[0] = canopy(c, bushy, near, 0.7, k * 7 + 1, bark);
        set[1] = canopy(c, &.{.{}}, middle, 0.5, k * 7 + 2, bark);
        set[2] = canopy(c, &.{.{}}, far, 0.4, k * 7 + 3, if (assets.mobile or (leafy and plainest)) null else bark);
        set[3] = canopy(c, &.{.{}}, if (cone) &plain else &hat, 0.4, k * 7 + 4, null);

        for (set) |m| m.?.materials[0].maps[0].texture = card.materials[@intCast(card.meshMaterial[0])].maps[0].texture;
    }
}

pub fn unload() void {
    for (&models) |*set| {
        for (set) |*m| {
            if (m.*) |model| {
                model.materials[0].maps[0].texture.id = rlgl.rlGetTextureIdDefault();
                rl.UnloadModel(model);
            }

            m.* = null;
        }
    }

    if (fixed != 0) rlgl.rlUnloadVertexBuffer(fixed);

    for (&moving) |*v| {
        if (v.* != 0) rlgl.rlUnloadVertexBuffer(v.*);

        v.* = 0;
    }

    gpa.free(groups);
    gpa.free(stems);
    gpa.free(stage);
    groups = &.{};
    stems = &.{};
    stage = &.{};
    fixed = 0;
    dark = null;
    propart.tree_reach = 1000;
    propart.tree_band = 1;
}

fn span(eye: Vec3, g: anytype) [2]f32 {
    const nx = @max(@max(g.low.x - eye.x, eye.x - g.high.x), 0);
    const nz = @max(@max(g.low.z - eye.z, eye.z - g.high.z), 0);
    const fx = @max(@abs(g.low.x - eye.x), @abs(g.high.x - eye.x));
    const fz = @max(@abs(g.low.z - eye.z), @abs(g.high.z - eye.z));

    return .{ @sqrt(nx * nx + nz * nz), @sqrt(fx * fx + fz * fz) };
}

fn emit(r: *gfx.Renderer, k: usize, level: usize, run: Run) void {
    if (run.count == 0) return;

    const palm = bigground.map().trees[k].form == .palm;

    r.leaf_solid = !palm and level >= solid_from;
    r.drawPropRange(models[k][level].?, fixed, run.start, run.count, level == 0 or palm, .all, false, null);
    r.leaf_solid = false;
    triangles += faces(k, level) * run.count;
}

fn faces(k: usize, level: usize) u64 {
    return @intCast(models[k][level].?.meshes[0].triangleCount);
}

pub fn behind(eye: Vec3) bool {
    const island = bigground.map();

    return eye.y - @max(island.height(eye.x, eye.z), island.sea_level) < 30;
}

fn hold(r: *gfx.Renderer, list: []Batch, n: *usize, k: usize, level: usize, run: Run, gap: f32) void {
    if (run.count == 0) return;
    if (n.* == list.len) return emit(r, k, level, run);

    list[n.*] = .{ .gap = gap, .kind = @intCast(k), .run = run };
    n.* += 1;
}

const group_depth: f32 = 96;

fn nearer(_: void, a: Batch, b: Batch) bool {
    const first = @floor(a.gap / group_depth);
    const second = @floor(b.gap / group_depth);

    if (first == second and a.kind != b.kind) return a.kind < b.kind;

    return a.gap < b.gap;
}

pub fn cast(r: *gfx.Renderer, scenery: *const propart.Props, eye: Vec3, inner: f32, outer: f32) void {
    flora.cast(r, eye, outer);

    if (groups.len == 0) load(scenery);
    if (fixed == 0 or stage.len == 0) return;

    gfx.beginDrawRun();
    defer gfx.endDrawRun();

    var used: u32 = 0;
    var edge: [kind_n]Run = @splat(.{});

    r.setSway(1);

    for (0..kind_n) |k| {
        if (models[k][2] == null or owned(k)) continue;

        edge[k].start = used;

        for (groups[k * across * across ..][0 .. across * across]) |*g| {
            if (g.count == 0) continue;

            const gap = span(eye, g);

            if (gap[0] > outer or gap[1] < inner) continue;

            if (gap[0] >= inner) {
                // Keep an extra crown radius for the irregular rim and the
                // offset palm fan. Partial groups keep their staging order.
                if (bigground.caster_clip != null and bigground.outsideCaster(g.low, g.high, bigground.map().trees[k].crown.reach * g.scale)) continue;
                r.drawPropRange(models[k][2].?, fixed, g.start, g.count, true, .all, false, null);
                continue;
            }

            for (stems[g.start..][0..g.count]) |m| {
                const dx = m[12] - eye.x;
                const dz = m[14] - eye.z;

                if (dx * dx + dz * dz <= inner * inner or used >= stage.len) continue;

                stage[used] = m;
                used += 1;
            }
        }

        edge[k].count = used - edge[k].start;
    }

    r.setSway(0);

    if (used == 0) return;

    now = (now + 1) % moving.len;
    rlgl.rlUpdateVertexBuffer(moving[now], stage.ptr, @intCast(used * 64), 0);

    for (edge, 0..) |m, k| {
        if (m.count > 0) r.drawPropRange(models[k][2].?, moving[now], m.start, m.count, true, .all, false, null);
    }
}

pub fn blended() bool {
    return shared.terrain.current == .battle_island or shared.terrain.current == .battle_volcano;
}

pub fn shadeOf(m: *[16]f32) void {
    const stand = shared.terrain.fbm(m[12] * 0.013 + 61, m[14] * 0.013 + 27) - 0.47;
    const own = plants.hash(@intFromFloat(@round(m[12] * 4)), @intFromFloat(@round(m[14] * 4)), 171) - 0.5;

    m[3] = std.math.clamp(stand * 0.4 + own * 0.34 - 0.04, -0.22, 0.09);
    m[7] = 2147483648;
    m[11] = -1;
}

fn dayHue() rl.Color {
    return switch (shared.terrain.current) {
        .battle_island => .{ .r = 214, .g = 206, .b = 192, .a = 255 },
        .battle_volcano => .{ .r = 192, .g = 184, .b = 172, .a = 255 },
        else => rl.WHITE,
    };
}

fn moonlit(scenery: *const propart.Props, night: bool) void {
    if (dark == night or bigground.map().look.needles != null) return;

    dark = night;

    for (bigground.map().trees, 0..) |tree, k| {
        const hue: rl.Color = if (night) .{ .r = 138, .g = 158, .b = 205, .a = 255 } else dayHue();

        scenery.leafHue(@backingInt(tree.prop), hue);

        for (models[k]) |m| {
            if (m) |model| model.materials[0].maps[0].color = hue;
        }
    }
}

pub fn draw(r: *gfx.Renderer, eye: Vec3, scenery: *const propart.Props) void {
    if (r.phase == .shadow) return;
    if (groups.len == 0) load(scenery);
    if (fixed == 0 or stage.len == 0) return;

    moonlit(scenery, r.environment.night != 0);

    const island = bigground.map();
    const up = @max(0, eye.y - @max(island.height(eye.x, eye.z), island.sea_level));
    const reach = island.look.tree_reach * settings.view_dist;
    const high = 1 - smooth(20, 130, up) * @as(f32, if (assets.mobile) 0.35 else 0);
    const wood = band(reach * wood_fade[0] * high, reach * wood_fade[1] * high, up);

    propart.tree_reach = @max(1, wood.to / settings.view_dist);
    propart.tree_band = 1 - @max(0, wood.from) / @max(1, wood.to);

    var used: u32 = 0;
    var mixed: [kind_n][level_n]Run = @splat(@splat(.{}));
    var queue: [level_n][240]Batch = undefined;
    var queued: [level_n]usize = @splat(0);

    triangles = 0;
    r.setSway(1);
    r.setMatId(-1);
    r.setLayered(0);

    for (plots[0..plot_n]) |*plot| {
        const size = plot.high.sub(plot.low).scale(0.5);
        const gap = span(eye, plot);

        sights[plot.at] = .{ .seen = gfx.sphereVisible(plot.low.add(size), size.length()) and !@import("ridgeline.zig").hides(.{ .min = .{ .x = plot.low.x, .y = plot.low.y, .z = plot.low.z }, .max = .{ .x = plot.high.x, .y = plot.high.y, .z = plot.high.z } }), .near = gap[0], .far = gap[1] };
    }

    for (0..kind_n) |k| {
        if (models[k][0] == null or owned(k)) continue;

        const fade = scenery.treeFade(@backingInt(island.trees[k].prop));
        var bands: [level_n]Band = undefined;
        var first: usize = 0;

        bands[0] = if (wood.to < 1) closed else .{ .from = fade.from, .to = fade.to };

        for (steps, 1..) |far, i| {
            const outer = far * step_reach[i - 1];

            bands[i] = band(outer * 0.82, outer, up);

            if (bands[i].from < bands[0].to) first = i;
        }

        for (first..level_n) |level| {
            const in = if (level == first) bands[0] else bands[level];
            const out: Band = if (level + 1 < level_n) bands[level + 1] else .{ .from = 1e9, .to = 2e9 };
            var run: Run = .{};
            var close: f32 = 0;

            mixed[k][level].start = used;

            for (plots[0..plot_n]) |*plot| {
                const sight = &sights[plot.at];
                const g = &groups[k * across * across + plot.at];

                if (g.count == 0 or !sight.seen) continue;

                const near = sight.near - fade.radius * g.scale;
                const whole = near >= in.to and sight.far <= out.from;

                if (!whole and run.count > 0) {
                    hold(r, &queue[level], &queued[level], k, level, run, close);
                    run = .{};
                }

                if (sight.far <= in.from or near >= out.to) continue;

                if (!whole) {
                    for (stems[g.start..][0..g.count]) |m| {
                        const dx = m[12] - eye.x;
                        const dz = m[14] - eye.z;
                        const away = @sqrt(dx * dx + dz * dz) - fade.radius * @sqrt(m[0] * m[0] + m[1] * m[1] + m[2] * m[2]);
                        const cover = coverage(in, out, away);

                        if (cover == 0 or used >= stage.len) continue;

                        stage[used] = m;
                        stage[used][15] = cover;
                        used += 1;
                    }

                    continue;
                }

                const slack: u32 = if (level >= 2) spare_trees else 0;

                if (run.count > 0 and g.start - (run.start + run.count) <= slack) {
                    run.count = g.start + g.count - run.start;
                    close = @min(close, sight.near);

                    continue;
                }

                hold(r, &queue[level], &queued[level], k, level, run, close);
                run = .{ .start = g.start, .count = g.count };
                close = sight.near;
            }

            hold(r, &queue[level], &queued[level], k, level, run, close);
            mixed[k][level].count = used - mixed[k][level].start;
        }
    }

    gfx.beginDrawRun();
    defer gfx.endDrawRun();

    for (0..level_n) |level| {
        const batches = queue[level][0..queued[level]];

        std.mem.sort(Batch, batches, {}, nearer);

        for (batches) |b| emit(r, b.kind, level, b.run);
    }

    if (used == 0) return;

    now = (now + 1) % moving.len;
    rlgl.rlUpdateVertexBuffer(moving[now], stage.ptr, @intCast(used * 64), 0);

    for (mixed, 0..) |row, k| {
        for (row, 0..) |m, level| {
            if (m.count == 0) continue;

            r.drawPropRange(models[k][level].?, moving[now], m.start, m.count, true, .all, true, null);
            triangles += faces(k, level) * m.count;
        }
    }
}

const closed: Band = .{ .from = -1001, .to = -1000 };

const wood_fade: [2]f32 = if (assets.mobile) .{ 0.84, 0.96 } else .{ 0.78, 0.98 };
const step_reach: [3]f32 = if (assets.mobile) .{ 0.88, 0.9, 1.22 } else .{ 1, 1, 1 };

fn band(from: f32, to: f32, up: f32) Band {
    if (to <= up + 0.5) return closed;

    const outer = @sqrt(to * to - up * up);

    return .{ .from = @min(@sqrt(@max(from * from - up * up, 0)), outer * 0.95), .to = outer };
}

fn coverage(in: Band, out: Band, away: f32) f32 {
    if (away <= in.from or away >= out.to) return 0;

    if (away < in.to) {
        const left = 1 - smooth(in.from, in.to, away);

        return if (left < 0.003) 1 else if (left > 0.997) 0 else -left;
    }

    if (away <= out.from) return 1;

    const left = 1 - smooth(out.from, out.to, away);

    return if (left > 0.997) 1 else if (left < 0.003) 0 else left;
}
