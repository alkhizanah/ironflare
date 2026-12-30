const std = @import("std");
const ahead = @import("ahead.zig");

pub var tick: ?*const fn () void = null;
pub var optics_loaded = false;
pub var grenade: [2]?rl.Model = .{ null, null };
const rl = @import("raylib");
const rlgl = @import("rlgl");
const mesh = @import("mesh.zig");
const shared = @import("shared");
const assets = @import("assets.zig");
const jobs = @import("jobs.zig");
const etc = @import("etc.zig");
const merge = @import("merge.zig");
const gunmag = @import("gunmag.zig");
const vmhands = @import("vmhands.zig");
const walkcam = @import("walkcam.zig");

const weapons = shared.weapons;
const Vec3 = shared.math.Vec3;

pub fn finishTint(finish: shared.economy.Skin) rl.Color {
    return .{ .r = finish.tint[0], .g = finish.tint[1], .b = finish.tint[2], .a = 255 };
}

pub const Part = struct {
    model: rl.Model,
    offset: Vec3 = .{},
};

pub const Art = struct {
    body: ?rl.Model = null,
    bare: ?rl.Model = null,
    view: ?rl.Model = null,
    open: ?rl.Model = null,
    lods: [2]?rl.Model = .{ null, null },
    extra: ?Part = null,
    top: f32 = 0.03,
    bottom: f32 = -0.03,
    blade: bool = false,
    box: ?rl.BoundingBox = null,
    optic: ?Mount = null,
    mag: ?gunmag.Mag = null,
    bolt: ?gunmag.Mag = null,
    turning: [3]?gunmag.Turning = .{ null, null, null },
    back: f32 = 0,
    irons: ?Irons = null,
    hand: ?Vec3 = null,
    muzzle: ?Vec3 = null,
    stock: ?Vec3 = null,
};

pub var racket: ?Art = null;

pub const Irons = struct {
    rear: Vec3,
    front: Vec3,
    relief: f32,
    roll: f32 = 0,
    scope: ?Scope = null,
};

pub const Scope = struct {
    back: f32,
    ahead: f32,
    bore: f32,
    face: f32 = 0,
    side: f32 = 1,
    up: f32 = 1,
    down: f32 = 1,
    round: f32 = 0,
    glass: [2]f32 = .{ 0, 0 },
    beyond: f32 = -9,
    base: f32 = 0,
};

pub const Mount = struct {
    kind: usize,
    y: f32,
    z: f32,
    scale: f32,
    eye: f32,
    riser: f32 = 0,
};

const OpticInfo = struct {
    file: []const u8,
    length: f32,
    eye: f32,
    relief: f32,
    bore: f32,
    rim: f32 = 0,
};

const optic_info = [_]OpticInfo{
    .{ .file = "Optic_Dot", .length = 0.0786, .eye = 0.034, .relief = 0.1, .bore = 0.127, .rim = 0.006 },
    .{ .file = "Optic_Holo", .length = 0.0826, .eye = 0.034, .relief = 0.15, .bore = 0 },
    .{ .file = "Optic_Scope2", .length = 0.1444, .eye = 0.034, .relief = 0.1, .bore = 0.131, .rim = 0.007 },
    .{ .file = "Optic_Scope4", .length = 0.18, .eye = 0.036, .relief = 0.11, .bore = 0.146, .rim = 0.0112 },
    .{ .file = "Optic_Scope8", .length = 0.25, .eye = 0.0384, .relief = 0.105, .bore = 0.164, .rim = 0.0122 },
};

pub var optic_models: [optic_info.len]?rl.Model = @splat(null);
pub var optic_open: [optic_info.len]?rl.Model = @splat(null);
pub var optic_bare: [optic_info.len]?rl.Model = @splat(null);
pub var optic_lods: [optic_info.len][2]?rl.Model = @splat(.{ null, null });

pub var full_pixels: f32 = 32;
pub var optic_pixels: f32 = 16;
pub var near_pixels: f32 = 150;
pub var middle_pixels: f32 = 56;
var open_meshes: [optic_info.len][48]rl.Mesh = undefined;
var open_mats: [optic_info.len][48]c_int = undefined;

fn glass(material: rl.Material) bool {
    const c = material.maps[rl.MATERIAL_MAP_ALBEDO].color;

    return @as(i32, c.b) > @as(i32, c.r) + 40 and @as(i32, c.g) > @as(i32, c.r) + 30;
}

fn anodized(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |material| {
        const lens = glass(material);

        if (!lens and textured(material.maps[rl.MATERIAL_MAP_ROUGHNESS].texture.id)) continue;

        material.maps[rl.MATERIAL_MAP_ROUGHNESS].value = if (lens) 0.12 else 0.46;
        material.maps[rl.MATERIAL_MAP_METALNESS].value = if (lens) 0 else 0.7;
    }
}

fn lensFree(i: usize, m: rl.Model) rl.Model {
    var out = m;
    var n: usize = 0;

    for (0..@intCast(m.meshCount)) |k| {
        const mi: usize = @intCast(m.meshMaterial[k]);

        if (glass(m.materials[mi]) or n >= 48) continue;

        open_meshes[i][n] = m.meshes[k];
        open_meshes[i][n].triangleCount = clearBore(m.meshes[k], optic_info[i]);
        open_mats[i][n] = m.meshMaterial[k];
        n += 1;
    }

    out.meshes = &open_meshes[i];
    out.meshMaterial = &open_mats[i];
    out.meshCount = @intCast(n);

    return out;
}

const sight_open: f32 = 0.12;

fn clearBore(part: rl.Mesh, info: OpticInfo) c_int {
    if (part.indices == null or part.vertices == null or info.bore <= 0) return part.triangleCount;

    const count: usize = @intCast(part.triangleCount);
    const indices = part.indices[0 .. 3 * count];
    const back = info.length / 2 + info.relief;
    var kept: usize = 0;

    for (0..count) |t| {
        const tri = indices[3 * t ..][0..3].*;
        var inside = false;
        var rear = true;

        for (tri) |v| rear = rear and part.vertices[3 * @as(usize, v) + 2] < info.rim - info.length / 2;

        if (!rear) for (0..3) |k| {
            const a = part.vertices[3 * @as(usize, tri[k]) ..][0..3];
            const b = part.vertices[3 * @as(usize, tri[(k + 1) % 3]) ..][0..3];

            for ([_]f32{ 0, 0.25, 0.5, 0.75 }) |s| {
                const x = a[0] + (b[0] - a[0]) * s;
                const y = a[1] + (b[1] - a[1]) * s - info.eye;
                const d = a[2] + (b[2] - a[2]) * s + back;

                inside = inside or @sqrt(x * x + y * y) < info.bore * d;
            }
        };

        if (inside) continue;

        for (0..3) |k| indices[3 * t + k] = indices[3 * kept + k];
        for (0..3) |k| indices[3 * kept + k] = tri[k];

        kept += 1;
    }

    rl.UpdateMeshBuffer(part, rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES, indices.ptr, @intCast(indices.len * @sizeOf(u16)), 0);

    return @intCast(kept);
}

fn openScope(model: rl.Model, sights: Irons, scope: Scope) ?rl.Model {
    const count: usize = @intCast(model.meshCount);
    const memory = rl.MemAlloc(@intCast(count * @sizeOf(rl.Mesh))) orelse return null;
    const meshes: [*]rl.Mesh = @ptrCast(@alignCast(memory));
    const eye: Vec3 = .{ .x = sights.rear.x, .y = sights.rear.y, .z = sights.rear.z + sights.relief };

    for (model.meshes[0..count], 0..) |part, i| {
        meshes[i] = part;
        meshes[i].triangleCount = clearScope(part, eye, scope);
    }

    var out = model;

    out.meshes = meshes;

    return out;
}

fn clearScope(part: rl.Mesh, eye: Vec3, scope: Scope) c_int {
    if (part.indices == null or part.vertices == null) return part.triangleCount;

    const count: usize = @intCast(part.triangleCount);
    const indices = part.indices[0 .. 3 * count];
    var kept: usize = 0;

    for (0..count) |t| {
        const tri = indices[3 * t ..][0..3].*;
        var p: [3]Vec3 = undefined;

        for (&p, tri) |*out, v| {
            const at = part.vertices[3 * @as(usize, v) ..][0..3];

            out.* = .{ .x = at[0] - eye.x, .y = at[1] - eye.y, .z = at[2] - eye.z };
        }

        if (blocksScope(p, eye, scope)) continue;

        for (0..3) |k| indices[3 * t + k] = indices[3 * kept + k];
        for (0..3) |k| indices[3 * kept + k] = tri[k];

        kept += 1;
    }

    if (kept < count) rl.UpdateMeshBuffer(part, rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES, indices.ptr, @intCast(indices.len * @sizeOf(u16)), 0);

    return @intCast(kept);
}

fn blocksScope(p: [3]Vec3, eye: Vec3, scope: Scope) bool {
    for (p) |v| {
        if (v.z + eye.z > scope.back or v.z + eye.z < scope.ahead) return false;
    }

    const normal = p[1].sub(p[0]).cross(p[2].sub(p[0]));
    const flat = @abs(normal.z) > 0.75 * normal.length();
    const bore = if (flat) @max(scope.bore, scope.face) else scope.bore;
    var inside = flat;
    var lens = flat;
    var hidden = true;

    for (p) |v| {
        const d = -v.z;
        const z = v.z + eye.z;

        lens = lens and z > scope.glass[0] and z < scope.glass[1];
        hidden = hidden and z < scope.beyond and v.y + eye.y > scope.base;

        inside = inside and @abs(v.x) < scope.side * d and v.y < scope.up * d and -v.y < scope.down * d and @sqrt(v.x * v.x + v.y * v.y) < scope.round * d;
    }

    if (inside or lens or hidden) return true;

    const steps = 9;

    for (0..steps) |i| {
        for (0..steps - i) |j| {
            const a = @as(f32, @floatFromInt(i)) / (steps - 1);
            const b = @as(f32, @floatFromInt(j)) / (steps - 1);
            const at = p[0].scale(1 - a - b).add(p[1].scale(a)).add(p[2].scale(b));

            if (@sqrt(at.x * at.x + at.y * at.y) < -bore * at.z) return true;
        }
    }

    return false;
}

pub fn aimed(o: Mount) Mount {
    const y = o.y + o.riser;

    return .{ .kind = o.kind, .y = y, .z = o.z, .scale = o.scale, .eye = y + optic_info[o.kind].eye * o.scale };
}

fn riser(body: rl.Model, o: Mount) f32 {
    const info = optic_info[o.kind];
    const eye = o.y + info.eye * o.scale;
    const near = (info.relief + info.length / 2) * o.scale;
    var lift: f32 = 0;

    for (body.meshes[0..@intCast(body.meshCount)]) |m| {
        if (m.vertices == null) continue;

        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            const d = near + o.z - v[i + 2];

            if (d < 0.03) continue;

            const open = sight_open * d;

            if (@abs(v[i]) > open * 0.7) continue;

            lift = @max(lift, v[i + 1] + open * 0.45 - eye);
        }
    }

    return @min(lift, 0.075);
}

pub fn eyepiece(o: Mount) f32 {
    return o.z + optic_info[o.kind].length * o.scale / 2;
}

pub fn relief(o: Mount) f32 {
    return optic_info[o.kind].relief * o.scale;
}

pub const none: usize = 255;

fn opticKind(o: weapons.Optic) usize {
    return switch (o) {
        .iron, .dot => 0,
        .holo => 1,
        .scope2 => 2,
        .scope4 => 3,
        .scope8, .scope12 => 4,
    };
}

fn fitOptic(body: rl.Model, box: rl.BoundingBox, spec: weapons.Spec, rail_at: ?f32) ?Mount {
    const slices = 32;
    const len = box.max.z - box.min.z;

    if (len < 0.05) return null;

    var tops: [slices]f32 = @splat(-1e9);

    for (body.meshes[0..@intCast(body.meshCount)]) |m| {
        if (m.vertices == null) return null;

        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            if (@abs(v[i]) > 0.012) continue;

            const t = (v[i + 2] - box.min.z) / len;
            const k: usize = @intFromFloat(std.math.clamp(t * slices, 0, slices - 1));

            tops[k] = @max(tops[k], v[i + 1]);
        }
    }

    const pistol = spec.class == .pistol;
    const lo: usize = if (pistol) slices * 3 / 10 else slices * 35 / 100;
    const hi: usize = if (pistol) slices * 9 / 10 else slices * 8 / 10;
    var sorted: [slices]f32 = undefined;
    var n: usize = 0;
    var peak: f32 = -1e9;

    for (tops[lo..hi]) |t| {
        if (t < -1e8) continue;

        sorted[n] = t;
        n += 1;
    }

    for (tops[lo .. slices * 19 / 20]) |t| peak = @max(peak, t);

    if (n < 3) return null;

    std.mem.sort(f32, sorted[0..n], {}, std.sort.asc(f32));

    const rail = sorted[n * 3 / 10];
    _ = &peak;

    const kind = opticKind(spec.look.optic);
    const info = optic_info[kind];
    const scale: f32 = if (pistol) 0.6 else std.math.clamp(len / 0.72, 0.55, 1.15);
    const half = info.length * scale / 2;
    var best: usize = lo;
    var run: usize = 0;
    var best_run: usize = 0;

    for (lo..hi) |k| {
        if (tops[k] < rail + 0.008 and tops[k] > -1e8) {
            run += 1;

            if (run > best_run) {
                best_run = run;
                best = k;
            }
        } else run = 0;
    }

    const mid_slice = @as(f32, @floatFromInt(best)) + 0.5 - @as(f32, @floatFromInt(best_run)) / 2;
    var z = if (rail_at) |t| box.min.z + t * len else box.min.z + mid_slice / slices * len;

    z = std.math.clamp(z, box.min.z + half + len * 0.15, box.max.z - half);

    var base: f32 = rail;

    for (0..slices) |k| {
        const zc = box.min.z + (@as(f32, @floatFromInt(k)) + 0.5) / slices * len;

        if (@abs(zc - z) < half and tops[k] > -1e8) base = @max(base, tops[k]);
    }

    return .{ .kind = kind, .y = base - 0.002, .z = z, .scale = scale, .eye = base - 0.002 + info.eye * scale };
}

fn endOf(body: rl.Model, box: rl.BoundingBox, rear: bool) ?Vec3 {
    const slice = @max(0.012, (box.max.z - box.min.z) * 0.025);
    const depth = if (rear) box.max.z else box.min.z;
    var lo: Vec3 = .{ .x = 1e9, .y = 1e9 };
    var hi: Vec3 = .{ .x = -1e9, .y = -1e9 };

    for (body.meshes[0..@intCast(body.meshCount)]) |m| {
        if (m.vertices == null) return null;

        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            if (@abs(v[i + 2] - depth) > slice) continue;

            lo = .{ .x = @min(lo.x, v[i]), .y = @min(lo.y, v[i + 1]) };
            hi = .{ .x = @max(hi.x, v[i]), .y = @max(hi.y, v[i + 1]) };
        }
    }

    if (hi.x < lo.x) return null;

    return .{ .x = (lo.x + hi.x) * 0.5, .y = lo.y + (hi.y - lo.y) * (if (rear) @as(f32, 0.64) else 0.5), .z = depth };
}

fn fallbackOptic(box: rl.BoundingBox, spec: weapons.Spec) Mount {
    const len = box.max.z - box.min.z;
    const kind = opticKind(spec.look.optic);
    const scale: f32 = std.math.clamp(len / 0.72, 0.55, 1.15);
    const y = box.max.y - (box.max.y - box.min.y) * 0.08;

    return .{ .kind = kind, .y = y, .z = box.min.z + len * 0.55, .scale = scale, .eye = y + optic_info[kind].eye * scale };
}

const Barrels = struct {
    y: f32,
    z: f32,
    ahead: f32,
    radius: f32,
};

const Plan = struct {
    barrels: ?Barrels = null,
    weapon: []const u8,
    file: []const u8,
    extra: ?[]const u8 = null,
    flip: bool = false,
    rail: ?f32 = null,
    axis: ?f32 = null,
    length: ?f32 = null,
    lift: f32 = 0,
    ahead: f32 = 0,
    sight: ?[2]f32 = null,
    slide: f32 = 0,
    back: f32 = 0,
    irons: ?Irons = null,
    hand: ?Vec3 = null,
};

const plans = [_]Plan{
    .{ .weapon = "Nine", .file = "Mid_Nine", .sight = .{ 0.0675, -0.045 } },
    .{ .weapon = "Hand Cannon", .file = "Mid_HandCannon", .sight = .{ 0.061, -0.048 } },
    .{ .weapon = "Buzz", .file = "Mid_Buzz", .sight = .{ 0.092, -0.34 } },
    .{ .weapon = "Whip", .file = "Mid_Whip" },
    .{ .weapon = "Liner", .file = "Mid_Liner" },
    .{ .weapon = "Brick", .file = "Mid_Brick", .irons = .{ .rear = .{ .x = -0.0077, .y = 0.1355, .z = -0.47 }, .front = .{ .x = -0.0111, .y = 0.14025, .z = -0.855 }, .relief = 0.3 } },
    .{ .weapon = "Tri-Shot", .file = "Mid_TriShot" },
    .{ .weapon = "Scout Carbine", .file = "Mid_ScoutCarbine", .slide = -0.016 },
    .{ .weapon = "Bruiser", .file = "Mid_Bruiser" },
    .{ .weapon = "Marksman", .file = "Mid_Marksman", .sight = .{ 0.041, -0.3 } },
    .{ .weapon = "Tapper", .file = "Mid_Tapper", .sight = .{ 0.091, -0.33 } },
    .{ .weapon = "Longshot", .file = "Mid_Longshot", .sight = .{ 0.099, -0.4 } },
    .{ .weapon = "Scatter", .file = "Mid_Scatter", .sight = .{ 0.075, -0.36 } },
    .{ .weapon = "Chatter", .file = "Mid_Chatter" },
    .{ .weapon = "Spinner", .file = "Mid_Spinner", .length = 0.9, .lift = -0.15, .ahead = 0.22, .barrels = .{ .y = 0.098, .z = -0.02, .ahead = -0.025, .radius = 0.075 } },
    .{ .weapon = "Bazooka", .file = "Mid_Boomer" },
    .{ .weapon = "Edge", .file = "Bayonet" },
    .{ .weapon = "Farsight", .file = "Mid_Farsight", .rail = 0.584, .axis = -0.0264 },
    .{ .weapon = "Wheelgun", .file = "Mid_Nagant", .lift = 0.00005, .irons = .{ .rear = .{ .x = 0.0004, .y = 0.056, .z = -0.06 }, .front = .{ .x = -0.0014, .y = 0.056, .z = -0.193 }, .relief = 0.22 } },
    .{ .weapon = "Relic", .file = "Mid_Sturm", .irons = .{ .rear = .{ .x = -0.007, .y = 0.1567, .z = -0.465 }, .front = .{ .x = 0.0058, .y = 0.1567, .z = -0.855 }, .relief = 0.23, .roll = 0.099 } },
    .{ .weapon = "Ranger", .file = "Mid_Ranger", .sight = .{ 0.08, -0.43 } },
    .{ .weapon = "Breacher", .file = "Mid_Breacher", .sight = .{ 0.08, -0.4 } },
    .{ .weapon = "Prism", .file = "Mid_Prism", .axis = 0.0416, .irons = .{ .rear = .{ .y = 0.16, .z = -0.2 }, .front = .{ .y = 0.16, .z = -0.6 }, .relief = 0.3 } },
    .{ .weapon = "Needle", .file = "Mid_Needle", .axis = 0.0408, .lift = 0.01313, .irons = .{ .rear = .{ .y = 0.1075, .z = -0.264 }, .front = .{ .y = 0.1075, .z = -0.564 }, .relief = 0.17, .scope = .{ .back = -0.2, .ahead = -0.45, .bore = 0.03, .glass = .{ -0.2675, -0.2625 }, .beyond = -0.288, .base = 0.062 } } },
    .{ .weapon = "Coil", .file = "Mid_Coil", .axis = 0.0902, .lift = -0.03392, .irons = .{ .rear = .{ .y = 0.1235, .z = -0.263 }, .front = .{ .y = 0.1235, .z = -0.563 }, .relief = 0.17, .scope = .{ .back = -0.2, .ahead = -0.46, .bore = if (assets.mobile) 0.057 else 0.07 } } },
    .{ .weapon = "Quartet", .file = "Mid_Quartet", .irons = .{ .rear = .{ .y = 0.137, .z = -0.2 }, .front = .{ .y = 0.137, .z = -0.6 }, .relief = 0.22 } },
    .{ .weapon = "Redline", .file = "Mid_Redline", .lift = 0.01755, .irons = .{ .rear = .{ .y = 0.1405, .z = -0.312 }, .front = .{ .y = 0.1405, .z = -0.612 }, .relief = 0.17, .scope = .{ .back = -0.29, .ahead = -0.48, .bore = 0.07, .face = 0.084, .round = 0.084 } } },
    .{ .weapon = "Lancet", .file = "Mid_Lancet", .irons = .{ .rear = .{ .y = 0.112, .z = -0.37 }, .front = .{ .y = 0.112, .z = -0.65 }, .relief = 0.12 } },
    .{ .weapon = "Twinrail", .file = "Mid_Twinrail", .axis = 0.0528, .irons = .{ .rear = .{ .y = 0.16, .z = -0.2 }, .front = .{ .y = 0.16, .z = -0.6 }, .relief = 0.42 } },
    .{ .weapon = "Spark", .file = "Mid_Spark", .length = 0.32, .irons = .{ .rear = .{ .y = 0.106, .z = -0.13 }, .front = .{ .y = 0.106, .z = -0.255 }, .relief = 0.3 } },
    .{ .weapon = "Scorch", .file = "Mid_Scorch", .length = 0.95, .axis = 0.2332, .irons = .{ .rear = .{ .y = 0.1405, .z = -0.3 }, .front = .{ .y = 0.1405, .z = -0.6 }, .relief = 0.17, .scope = .{ .back = -0.28, .ahead = -0.45, .bore = 0.055, .round = 0.066 } } },
    .{ .weapon = "Murmur", .file = "Mid_Murmur", .axis = 0.0531, .irons = .{ .rear = .{ .y = 0.143, .z = -0.2 }, .front = .{ .y = 0.143, .z = -0.6 }, .relief = 0.2 } },
    .{ .weapon = "Zenith", .file = "Mid_Zenith", .irons = .{ .rear = .{ .y = 0.1, .z = -0.26 }, .front = .{ .y = 0.1, .z = -0.67 }, .relief = 0.12 } },
    .{ .weapon = "Harrow", .file = "Mid_Harrow", .irons = .{ .rear = .{ .y = 0.15, .z = -0.24 }, .front = .{ .y = 0.15, .z = -0.385 }, .relief = 0.12 } },
};

const blades = [_]Plan{
    .{ .weapon = "Scimitar", .file = "Blade_Scimitar" },
    .{ .weapon = "Machete", .file = "Blade_Machete" },
};

fn targetLength(class: weapons.Class) f32 {
    return switch (class) {
        .pistol => 0.24,
        .smg => 0.68,
        .rifle => 1.04,
        .dmr => 1.12,
        .sniper => 1.3,
        .shotgun => 1.1,
        .lmg => 1.15,
        .melee => 0.3,
        else => 1.15,
    };
}

fn toDisplay(c: u8) u8 {
    const linear = @as(f32, @floatFromInt(c)) / 255;
    const gamma = std.math.pow(f32, linear, 1.0 / 2.2);

    return @intFromFloat(@min(255, gamma * 255 * 1.1));
}

const Fit = struct {
    center: Vec3,
    sign: f32,
    scale: f32,
    shift: f32,
    top: f32,
    bottom: f32,
};

fn normalize(model: *rl.Model, length: f32, forward_shift: f32) Fit {
    return normalizeEx(model, length, forward_shift, true, null);
}

fn normalizeEx(model: *rl.Model, length: f32, forward_shift: f32, regamma: bool, force_sign: ?f32) Fit {
    const fit = measure(model.*, length, forward_shift, force_sign);

    place(model.*, fit);

    if (regamma) {
        for (model.materials[0..@intCast(model.materialCount)]) |*mat| {
            const c = mat.maps[0].color;

            mat.maps[0].color = .{ .r = toDisplay(c.r), .g = toDisplay(c.g), .b = toDisplay(c.b), .a = 255 };
        }
    }

    return fit;
}

fn measure(model: rl.Model, length: f32, forward_shift: f32, force_sign: ?f32) Fit {
    var min: Vec3 = .{ .x = 1e9, .y = 1e9, .z = 1e9 };
    var max: Vec3 = .{ .x = -1e9, .y = -1e9, .z = -1e9 };
    const meshes = model.meshes[0..@intCast(model.meshCount)];

    for (meshes) |m| {
        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            min = .{ .x = @min(min.x, v[i]), .y = @min(min.y, v[i + 1]), .z = @min(min.z, v[i + 2]) };
            max = .{ .x = @max(max.x, v[i]), .y = @max(max.y, v[i + 1]), .z = @max(max.z, v[i + 2]) };
        }
    }

    const span = max.x - min.x;
    const slice = span * 0.12;
    var lo_min: f32 = 1e9;
    var lo_max: f32 = -1e9;
    var hi_min: f32 = 1e9;
    var hi_max: f32 = -1e9;

    for (meshes) |m| {
        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            if (v[i] < min.x + slice) {
                lo_min = @min(lo_min, v[i + 1]);
                lo_max = @max(lo_max, v[i + 1]);
            }

            if (v[i] > max.x - slice) {
                hi_min = @min(hi_min, v[i + 1]);
                hi_max = @max(hi_max, v[i + 1]);
            }
        }
    }

    const muzzle_high = (hi_max - hi_min) < (lo_max - lo_min);
    const sign: f32 = force_sign orelse if (muzzle_high) 1 else -1;
    const center = min.add(max).scale(0.5);
    const s = length / @max(span, 1e-4);

    return .{ .center = center, .sign = sign, .scale = s, .shift = forward_shift, .top = (max.y - center.y) * s, .bottom = (min.y - center.y) * s };
}

fn place(model: rl.Model, fit: Fit) void {
    const center = fit.center;
    const sign = fit.sign;
    const s = fit.scale;
    const forward_shift = fit.shift;

    for (model.meshes[0..@intCast(model.meshCount)]) |*m| {
        const count: usize = @intCast(m.vertexCount);
        const v = m.vertices[0 .. count * 3];
        var i: usize = 0;

        while (i < v.len) : (i += 3) {
            const dx = v[i] - center.x;
            const dy = v[i + 1] - center.y;
            const dz = v[i + 2] - center.z;

            v[i] = dz * sign * s;
            v[i + 1] = dy * s;
            v[i + 2] = -dx * sign * s - forward_shift;
        }

        rl.UpdateMeshBuffer(m.*, 0, m.vertices, @intCast(count * 3 * @sizeOf(f32)), 0);

        if (m.normals != null) {
            const n = m.normals[0 .. count * 3];
            var j: usize = 0;

            while (j < n.len) : (j += 3) {
                const nx = n[j];
                const nz = n[j + 2];

                n[j] = nz * sign;
                n[j + 2] = -nx * sign;
            }

            rl.UpdateMeshBuffer(m.*, 2, m.normals, @intCast(count * 3 * @sizeOf(f32)), 0);
        }
    }
}

fn load(dir: []const u8, file: []const u8) ?rl.Model {
    return loadWithParts(dir, file, null);
}

fn loadWithParts(dir: []const u8, file: []const u8, parts: ?*gunmag.Parts) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glb", .{ dir, file }, 0) catch return null;
    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return null;

    etc.apply(model, path);
    readSurface(model, path, parts);

    return model;
}

pub fn loadGlb(dir: []const u8, file: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glb", .{ dir, file }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return null;

    etc.apply(model, path);
    surface(model, path);

    return model;
}

pub fn loadLods(dir: []const u8, file: []const u8, fit: ?Fit, barrels: ?Barrels, turning: ?*?gunmag.Turning) [2]?rl.Model {
    var lods: [2]?rl.Model = .{ null, null };

    for (&lods, 1..) |*lod, k| {
        var buf: [256]u8 = undefined;
        const name = std.fmt.bufPrint(&buf, "{s}.lod{d}", .{ file, k }) catch continue;
        // Generated distance meshes have only a flat PBR material. Raylib
        // already reads its factors and there are no textures or part tags.
        var path_buf: [512]u8 = undefined;
        const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.glb", .{ dir, name }, 0) catch continue;
        if (!assets.exists(path)) continue;
        const model = rl.LoadModel(path.ptr);
        if (model.meshCount == 0) continue;

        if (fit) |f| {
            place(model, f);

            if (k == 1) if (barrels) |b| if (turning) |out| {
                out.* = barrelsOf(model, b, f);
            };
        }

        mesh.dropCpu(model);
        lod.* = model;
    }

    return lods;
}

pub fn surface(model: rl.Model, path: [:0]const u8) void {
    readSurface(model, path, null);
}

fn readSurface(model: rl.Model, path: [:0]const u8, parts: ?*gunmag.Parts) void {
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size);

    if (raw == null) return;

    defer rl.UnloadFileData(raw);

    const bytes = raw[0..@intCast(size)];

    if (bytes.len < 20) return;

    const json_len = std.mem.readInt(u32, bytes[12..16], .little);

    if (20 + json_len > bytes.len) return;

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer arena.deinit();

    const root = std.json.parseFromSliceLeaky(std.json.Value, arena.allocator(), bytes[20 .. 20 + json_len], .{}) catch return;

    if (root != .object) return;

    if (parts) |p| p.identify(model, root);
    const list = root.object.get("materials") orelse return;

    if (list != .array) return;

    var seen: [2][8]i64 = @splat(@splat(-1));
    var batch: WeaponMaps = .{};
    defer batch.upload(model);

    for (list.array.items, 0..) |item, i| {
        if (i + 1 >= @as(usize, @intCast(model.materialCount))) break;

        share(model, item, i + 1, &seen);
        metalRough(model, i + 1, item, root, bytes, json_len, path);

        var rough: f32 = 1;
        var metal: f32 = 1;

        if (item == .object) if (item.object.get("pbrMetallicRoughness")) |pbr| if (pbr == .object) {
            if (pbr.object.get("roughnessFactor")) |v| rough = number(v);
            if (pbr.object.get("metallicFactor")) |v| metal = number(v);
        };

        const maps = model.materials[i + 1].maps;
        const extras = if (item == .object) item.object.get("extras") else null;
        const deferred = if (!assets.mobile and extras != null and extras.? == .object) extras.?.object.get("ironflareMaps") else null;
        if (deferred) |refs| batch.add(model, i + 1, refs, root, bytes, json_len);
        const measured = if (extras) |e| e == .object and e.object.get("sourceRoughness") != null and e.object.get("sourceMetallic") != null else false;

        if (measured) {
            rough = number(extras.?.object.get("sourceRoughness").?);
            metal = number(extras.?.object.get("sourceMetallic").?);
        } else if (deferred == null and maps[rl.MATERIAL_MAP_ROUGHNESS].texture.id > 0 and maps[rl.MATERIAL_MAP_ROUGHNESS].texture.id != rlgl.rlGetTextureIdDefault()) continue;

        maps[rl.MATERIAL_MAP_ROUGHNESS].value = rough;
        maps[rl.MATERIAL_MAP_METALNESS].value = metal;

        if (extras) |e| if (e == .object) if (e.object.get("glow")) |v| {
            maps[rl.MATERIAL_MAP_EMISSION].value = number(v);
        };
    }
}

fn metalRough(model: rl.Model, j: usize, item: std.json.Value, root: std.json.Value, bytes: []const u8, json_len: u32, path: [:0]const u8) void {
    const index = metalRoughIndex(item);
    const texture = (if (assets.mobile) packedMetalRough(path, j) else null) orelse (if (index) |x| embeddedImage(root, bytes, json_len, x) else null) orelse return;
    const maps = model.materials[j].maps;

    for ([_]c_int{ rl.MATERIAL_MAP_ROUGHNESS, rl.MATERIAL_MAP_METALNESS }) |slot| {
        const old = maps[@intCast(slot)].texture;

        if (old.id > 0 and old.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(old);

        maps[@intCast(slot)].texture = std.mem.zeroes(rl.Texture2D);
    }

    maps[rl.MATERIAL_MAP_ROUGHNESS].texture = texture;
}

fn metalRoughIndex(item: std.json.Value) ?usize {
    if (item != .object) return null;

    const pbr = item.object.get("pbrMetallicRoughness") orelse return null;

    if (pbr != .object) return null;

    const ref = pbr.object.get("metallicRoughnessTexture") orelse return null;

    if (ref != .object) return null;

    const index = ref.object.get("index") orelse return null;

    if (index != .integer or index.integer < 0) return null;

    return @intCast(index.integer);
}

fn packedMetalRough(path: [:0]const u8, j: usize) ?rl.Texture2D {
    if (!std.mem.endsWith(u8, path, ".glb")) return null;

    var buf: [512]u8 = undefined;
    const file = std.fmt.bufPrintSentinel(&buf, "{s}.m{d}r.etc", .{ path[0 .. path.len - 4], j }, 0) catch return null;

    return etc.load(file);
}

const jpeg = @import("jpeg.zig");

const EncodedImage = struct {
    bytes: []const u8,
    png: bool,

    fn decode(source: EncodedImage) ?rl.Image {
        const kind: [:0]const u8 = if (source.png) ".png" else ".jpg";
        const image = rl.LoadImageFromMemory(kind.ptr, source.bytes.ptr, @intCast(source.bytes.len));
        return if (image.data != null) image else null;
    }
};

// Decode up to two desktop materials together. The two larger albedos go
// first so the remaining workers can finish the smaller normal and ORM maps.
// Keep GL uploads on the calling thread and release pixels before the next pair.
const WeaponMaps = struct {
    const slots = [_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL, rl.MATERIAL_MAP_ROUGHNESS };
    const Entry = struct {
        source: EncodedImage,
        fast: ?jpeg.Job,
        material: usize,
        slot: c_int,
        occlusion: bool,
        image: ?rl.Image = null,
        lent: bool = false,
    };

    entries: [2 * slots.len]Entry = undefined,
    count: usize = 0,

    fn add(batch: *WeaponMaps, model: rl.Model, material: usize, refs: std.json.Value, root: std.json.Value, bytes: []const u8, json_len: u32) void {
        if (refs != .array or refs.array.items.len != 4) return;
        if (batch.count + slots.len > batch.entries.len) batch.upload(model);
        const ao = refs.array.items[3];
        for (refs.array.items[0..3], slots) |ref, slot| {
            if (ref != .integer or ref.integer < 0) continue;
            const source = imageSource(root, bytes, json_len, @intCast(ref.integer)) orelse continue;
            const plain = ahead.plainPicture(source.bytes);
            batch.entries[batch.count] = .{
                .source = source,
                .image = plain,
                .lent = plain != null,
                .fast = if (source.png or plain != null) null else jpeg.Job.prepare(source.bytes),
                .material = material,
                .slot = slot,
                .occlusion = slot == rl.MATERIAL_MAP_ROUGHNESS and ao == .bool and ao.bool,
            };
            if (slot == rl.MATERIAL_MAP_ALBEDO and batch.count > 1)
                std.mem.swap(Entry, &batch.entries[1], &batch.entries[batch.count]);
            batch.count += 1;
        }
    }

    fn decode(batch: *WeaponMaps, index: usize) void {
        const entry = &batch.entries[index];
        if (entry.lent) return;
        const fast = if (entry.fast) |job| job.decode(entry.source.bytes) else null;
        entry.image = fast orelse entry.source.decode();
    }

    fn upload(batch: *WeaponMaps, model: rl.Model) void {
        if (batch.count == 0) return;
        jobs.each(batch.count, batch, decode);
        for (batch.entries[0..batch.count]) |entry| {
            const image = entry.image orelse continue;
            defer if (!entry.lent) rl.UnloadImage(image);
            const texture = uploadImage(image) orelse continue;
            const maps = model.materials[entry.material].maps;
            maps[@intCast(entry.slot)].texture = texture;
            if (entry.occlusion) maps[rl.MATERIAL_MAP_OCCLUSION].texture = texture;
        }
        batch.count = 0;
    }
};

fn embeddedImage(root: std.json.Value, bytes: []const u8, json_len: u32, index: usize) ?rl.Texture2D {
    const source = imageSource(root, bytes, json_len, index) orelse return null;
    const decoded = source.decode() orelse return null;
    defer rl.UnloadImage(decoded);
    return uploadImage(decoded);
}

fn imageSource(root: std.json.Value, bytes: []const u8, json_len: u32, index: usize) ?EncodedImage {
    const textures = root.object.get("textures") orelse return null;
    const images = root.object.get("images") orelse return null;
    const views = root.object.get("bufferViews") orelse return null;

    if (textures != .array or images != .array or views != .array or index >= textures.array.items.len) return null;

    const tex = textures.array.items[index];

    if (tex != .object) return null;

    const source = tex.object.get("source") orelse return null;

    if (source != .integer or source.integer < 0 or source.integer >= images.array.items.len) return null;

    const image = images.array.items[@intCast(source.integer)];

    if (image != .object) return null;

    const view_index = image.object.get("bufferView") orelse return null;

    if (view_index != .integer or view_index.integer < 0 or view_index.integer >= views.array.items.len) return null;

    const view = views.array.items[@intCast(view_index.integer)];

    if (view != .object) return null;

    const offset: usize = if (view.object.get("byteOffset")) |v| (if (v == .integer) @intCast(v.integer) else 0) else 0;
    const length: usize = if (view.object.get("byteLength")) |v| (if (v == .integer) @intCast(v.integer) else 0) else 0;
    const start = 20 + @as(usize, json_len) + 8 + offset;

    if (length == 0 or start + length > bytes.len) return null;

    const mime = if (image.object.get("mimeType")) |m| (if (m == .string) m.string else "") else "";
    return .{ .bytes = bytes[start..][0..length], .png = std.mem.eql(u8, mime, "image/png") };
}

fn uploadImage(decoded: rl.Image) ?rl.Texture2D {
    var texture = rl.LoadTextureFromImage(decoded);

    if (texture.id == 0) return null;

    rl.GenTextureMipmaps(&texture);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);

    if (!assets.mobile) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_8X);

    return texture;
}

fn displayed(c: u8) u8 {
    return @intFromFloat(@round(std.math.pow(f32, @as(f32, @floatFromInt(c)) / 255, 1.0 / 2.2) * 255));
}

fn textured(id: c_uint) bool {
    return id > 1 and id != rlgl.rlGetTextureIdDefault();
}

fn authoredColors(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |material| {
        const albedo = &material.maps[rl.MATERIAL_MAP_ALBEDO];

        if (textured(albedo.texture.id)) continue;

        const c = albedo.color;
        albedo.color = .{ .r = displayed(c.r), .g = displayed(c.g), .b = displayed(c.b), .a = c.a };
    }
}

fn solidSurfaces(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |material| {
        const rough = &material.maps[rl.MATERIAL_MAP_ROUGHNESS];

        if (textured(rough.texture.id)) continue;

        const metal = material.maps[rl.MATERIAL_MAP_METALNESS].value;
        var pixel = [3]u8{ 255, @intFromFloat(std.math.clamp(rough.value, 0, 1) * 255), @intFromFloat(std.math.clamp(metal, 0, 1) * 255) };
        const texture = rl.LoadTextureFromImage(.{ .data = &pixel, .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8 });

        if (texture.id == 0) continue;

        rough.texture = texture;
        material.maps[rl.MATERIAL_MAP_OCCLUSION].texture = texture;
    }
}

fn share(model: rl.Model, item: std.json.Value, j: usize, seen: *[2][8]i64) void {
    if (item != .object) return;

    const pbr = item.object.get("pbrMetallicRoughness");
    const refs = [2]?std.json.Value{ if (pbr) |p| (if (p == .object) p.object.get("baseColorTexture") else null) else null, item.object.get("normalTexture") };

    for (refs, sharp_maps, 0..) |ref, map, k| {
        const r = ref orelse continue;

        if (r != .object) continue;

        const index = r.object.get("index") orelse continue;

        if (index != .integer) continue;

        for (seen[k], 0..) |owner, o| {
            if (owner == index.integer and o < j) {
                const slot = &model.materials[j].maps[@intCast(map)];
                const keep = model.materials[o].maps[@intCast(map)].texture;

                if (slot.texture.id != keep.id) {
                    rl.UnloadTexture(slot.texture);
                    slot.texture = keep;
                }

                break;
            }
        } else if (j < seen[k].len) {
            seen[k][j] = index.integer;
        }
    }
}

fn number(v: std.json.Value) f32 {
    return switch (v) {
        .float => |f| @floatCast(f),
        .integer => |n| @floatFromInt(n),
        else => 1,
    };
}

fn loadNear(body: rl.Model, dir: []const u8, file: []const u8, fit: Fit) ?rl.Model {
    return loadTrimmed(body, dir, file, "near", fit);
}

// First-person meshes face local -Z. Group nearby triangles together so
// depth testing can reject hidden fragments before material shading. Keep
// the original order within each slice for vertex reuse and coplanar faces.
fn orderViewMesh(part: rl.Mesh) void {
    if (part.indices == null or part.vertices == null or part.triangleCount < 64 or part.vboId == null) return;

    const box = rl.GetMeshBoundingBox(part);
    const span = box.max.z - box.min.z;
    if (span < 0.0001) return;

    const count: usize = @intCast(part.triangleCount);
    const indices = part.indices[0 .. 3 * count];
    const scratch = std.heap.c_allocator.alloc(u16, indices.len + count) catch return;
    defer std.heap.c_allocator.free(scratch);

    const ordered = scratch[0..indices.len];
    const bins = scratch[indices.len..];
    const slices = 32;
    const scale = slices / span;
    var offsets: [slices]usize = @splat(0);

    for (bins, 0..) |*bin, i| {
        var z: f32 = 0;
        for (indices[3 * i ..][0..3]) |index| z += part.vertices[3 * @as(usize, index) + 2];
        bin.* = @intFromFloat(std.math.clamp((box.max.z - z * (1.0 / 3.0)) * scale, 0, slices - 1));
        offsets[bin.*] += 3;
    }

    var offset: usize = 0;
    for (&offsets) |*start| {
        const size = start.*;
        start.* = offset;
        offset += size;
    }
    for (bins, 0..) |bin, i| {
        @memcpy(ordered[offsets[bin]..][0..3], indices[3 * i ..][0..3]);
        offsets[bin] += 3;
    }

    @memcpy(indices, ordered);
    rl.UpdateMeshBuffer(part, rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES, indices.ptr, @intCast(indices.len * @sizeOf(u16)), 0);
}

fn loadTrimmed(body: rl.Model, dir: []const u8, file: []const u8, suffix: []const u8, fit: Fit) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.{s}.glb", .{ dir, file, suffix }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return null;

    if (model.materialCount != body.materialCount) {
        rl.UnloadModel(model);

        return null;
    }

    for (1..@intCast(model.materialCount)) |j| {
        for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL, rl.MATERIAL_MAP_OCCLUSION }) |slot| {
            model.materials[j].maps[@intCast(slot)].texture = body.materials[j].maps[@intCast(slot)].texture;
        }

        model.materials[j].maps[rl.MATERIAL_MAP_ALBEDO].color = body.materials[j].maps[rl.MATERIAL_MAP_ALBEDO].color;

        // Near and first-person meshes share the body's authored surfaces.
        for ([_]c_int{ rl.MATERIAL_MAP_ROUGHNESS, rl.MATERIAL_MAP_METALNESS, rl.MATERIAL_MAP_EMISSION }) |slot| {
            model.materials[j].maps[@intCast(slot)] = body.materials[j].maps[@intCast(slot)];
        }
    }

    place(model, fit);
    mesh.smoothModel(model, 38);

    if (assets.mobile and std.mem.startsWith(u8, suffix, "vm")) {
        for (model.meshes[0..@intCast(model.meshCount)]) |part| orderViewMesh(part);
    }

    return model;
}

fn loadShort(held: rl.Model, dir: []const u8, file: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.short", .{ dir, file }, 0) catch return null;

    if (!assets.exists(path)) return null;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return null;
    defer rl.UnloadFileData(raw);

    const data = raw[0..@intCast(size)];
    const count: usize = @intCast(held.meshCount);

    if (data.len < 4 or std.mem.readInt(u32, data[0..4], .little) != count) return null;

    var at: usize = 4;

    for (held.meshes[0..count]) |part| {
        if (at + 8 > data.len or part.vertices == null) return null;

        const points = std.mem.readInt(u32, data[at..][0..4], .little);
        const corners = std.mem.readInt(u32, data[at + 4 ..][0..4], .little);

        if (points != @as(u32, @intCast(part.vertexCount)) or at + 8 + corners * 2 > data.len) return null;

        at += 8 + corners * 2;
    }

    const memory = rl.MemAlloc(@intCast(count * @sizeOf(rl.Mesh))) orelse return null;
    const meshes: [*]rl.Mesh = @ptrCast(@alignCast(memory));
    at = 4;

    for (held.meshes[0..count], 0..) |part, i| {
        const corners = std.mem.readInt(u32, data[at + 4 ..][0..4], .little);

        meshes[i] = shorten(part, data[at + 8 ..][0 .. corners * 2]) orelse return null;
        at += 8 + corners * 2;
    }

    var model = held;
    model.meshes = meshes;

    return model;
}

fn barrelsOf(model: rl.Model, b: Barrels, fit: Fit) ?gunmag.Turning {
    if (model.meshCount != 1 or model.meshes[0].indices == null) return null;

    const part = model.meshes[0];
    const gpa = std.heap.c_allocator;
    const total: usize = @intCast(part.triangleCount * 3);
    const lists = gpa.alloc(u16, total * 2) catch return null;
    defer gpa.free(lists);

    const at: Vec3 = .{ .x = (b.z - fit.center.z) * fit.sign * fit.scale, .y = (b.y - fit.center.y) * fit.scale };
    const front = -(b.ahead - fit.center.x) * fit.sign * fit.scale - fit.shift;
    const wide = b.radius * fit.scale;
    var used = [2]usize{ 0, 0 };
    var i: usize = 0;

    while (i < total) : (i += 3) {
        var ahead_of = false;
        var inside = true;

        for (part.indices[i .. i + 3]) |k| {
            const v = part.vertices[@as(usize, k) * 3 ..][0..3];

            ahead_of = ahead_of or v[2] < front;
            inside = inside and std.math.hypot(v[0] - at.x, v[1] - at.y) < wide;
        }

        const side: usize = @intFromBool(ahead_of and inside);

        @memcpy(lists[side * total + used[side] ..][0..3], part.indices[i .. i + 3]);
        used[side] += 3;
    }

    if (used[0] == 0 or used[1] == 0) return null;

    var out: gunmag.Turning = .{ .whole = model.meshes, .frame = model, .part = model, .axis = at };

    for ([2]*rl.Model{ &out.frame, &out.part }, 0..) |piece, side| {
        const memory = rl.MemAlloc(@sizeOf(rl.Mesh)) orelse return null;
        const meshes: [*]rl.Mesh = @ptrCast(@alignCast(memory));

        meshes[0] = shorten(part, std.mem.sliceAsBytes(lists[side * total ..][0..used[side]])) orelse return null;
        piece.meshes = meshes;
        mesh.dropCpu(piece.*);
    }

    return out;
}

fn shorten(part: rl.Mesh, list: []const u8) ?rl.Mesh {
    const gpa = std.heap.c_allocator;
    const places = gpa.alloc(u16, @intCast(part.vertexCount)) catch return null;
    defer gpa.free(places);

    const none_yet = std.math.maxInt(u16);
    const corners = list.len / 2;
    const indices: [*]u16 = @ptrCast(@alignCast(rl.MemAlloc(@intCast(list.len)) orelse return null));
    var used: usize = 0;

    @memset(places, none_yet);

    for (0..corners) |i| {
        const from = std.mem.readInt(u16, list[i * 2 ..][0..2], .little);

        if (from >= places.len) return null;

        if (places[from] == none_yet) {
            places[from] = @intCast(used);
            used += 1;
        }

        indices[i] = places[from];
    }

    var out = std.mem.zeroes(rl.Mesh);
    out.vertexCount = @intCast(used);
    out.triangleCount = @intCast(corners / 3);
    out.indices = indices;
    out.vertices = gather(f32, part.vertices, places, used, 3);
    out.normals = gather(f32, part.normals, places, used, 3);
    out.texcoords = gather(f32, part.texcoords, places, used, 2);
    out.colors = gather(u8, part.colors, places, used, 4);
    rl.UploadMesh(&out, false);

    return out;
}

fn gather(comptime T: type, source: [*c]T, places: []const u16, used: usize, comptime width: usize) [*c]T {
    if (source == null) return null;

    const out: [*]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(used * width * @sizeOf(T))) orelse return null));

    for (places, 0..) |to, from| {
        if (to < used) @memcpy(out[to * width ..][0..width], source[from * width ..][0..width]);
    }

    return out;
}

fn authored(model: rl.Model) bool {
    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        for ([_]c_int{ rl.MATERIAL_MAP_NORMAL, rl.MATERIAL_MAP_ROUGHNESS, rl.MATERIAL_MAP_OCCLUSION }) |slot| {
            const id = m.maps[@intCast(slot)].texture.id;

            if (id > 0 and id != rlgl.rlGetTextureIdDefault()) return true;
        }
    }

    return false;
}

fn addBare(art: *Art, dir: []const u8, file: []const u8, fit: ?Fit) void {
    const body = art.body orelse return;
    var buf: [512]u8 = undefined;
    const stem = std.fmt.bufPrint(&buf, "{s}/{s}", .{ dir, file }) catch return;

    mesh.smoothModel(body, 38);

    const held = art.view orelse body;

    if (loadShort(held, dir, file)) |short| {
        art.bare = short;

        return;
    }

    if (assets.mobile and art.view != null) {
        art.bare = held;

        return;
    }

    const near = if (fit) |f| loadNear(body, dir, file, f) else null;
    const shown = near orelse body;
    const bare = if (authored(shown)) shown else merge.one(shown, stem);

    art.bare = bare;

    if (near) |model| {
        if (bare.meshes != model.meshes) rl.UnloadModel(model);
    }
}

pub fn loadAll(dir: []const u8) [weapons.count]Art {
    var arts: [weapons.count]Art = @splat(.{});

    vmhands.log = std.c.getenv("DF_HOLDLOG") != null;

    loadRacket(dir);

    for (plans) |plan| {
        if (tick) |t| t();

        const tag = ahead.tag("gun {s}", .{plan.weapon});

        defer tag.end();

        loadPlan(dir, &arts, plan);
    }

    for (blades) |plan| {
        const tag = ahead.tag("gun {s}", .{plan.weapon});

        defer tag.end();

        loadBlade(dir, &arts, plan);
    }

    loadOptics(dir);

    for (0..weapons.count) |wi| finishArt(&arts, wi);

    return arts;
}

pub fn loadWeapon(dir: []const u8, arts: *[weapons.count]Art, index: usize) void {
    if (index == weapons.knife and racket == null) loadRacket(dir);
    if (arts[index].body != null) return;

    const tag = ahead.tag("gun {s}", .{weapons.specs[index].name});

    defer tag.end();

    vmhands.log = std.c.getenv("DF_HOLDLOG") != null;

    for (plans) |plan| {
        if (indexOf(plan.weapon) == index) loadPlan(dir, arts, plan);
    }

    for (blades) |plan| {
        if (indexOf(plan.weapon) == index) loadBlade(dir, arts, plan);
    }

    finishArt(arts, index);
}

pub fn loadOptics(dir: []const u8) void {
    while (!optics_loaded) stepOptics(dir);
}

var next_optic: usize = 0;

pub fn stepOptics(dir: []const u8) void {
    if (optics_loaded) return;

    const tag = ahead.tag("optics", .{});

    defer tag.end();

    if (next_optic == 0) {
        grenade = .{ load(dir, "Grenade"), loadGlb(dir, "Grenade.lod1") };

        for (grenade) |model| if (model) |m| mesh.dropCpu(m);
    }

    const i = next_optic;
    const info = optic_info[i];

    if (load(dir, info.file)) |m| {
        const bare = merge.one(m, "");

        optic_open[i] = lensFree(i, m);
        mesh.dropCpu(m);
        mesh.dropCpu(bare);
        anodized(m);
        solidSurfaces(m);
        optic_models[i] = m;
        optic_bare[i] = bare;
        optic_lods[i] = loadLods(dir, info.file, null, null, null);
    }

    next_optic += 1;
    optics_loaded = next_optic == optic_info.len;
}

fn loadPlan(dir: []const u8, arts: *[weapons.count]Art, plan: Plan) void {
    const index = indexOf(plan.weapon) orelse return;
    const spec = weapons.specs[index];
    var parts: gunmag.Parts = .{};
    var model = loadWithParts(dir, plan.file, &parts) orelse return;

    const length = plan.length orelse targetLength(spec.class);
    const mid = std.mem.startsWith(u8, plan.file, "Mid_");
    if (mid) authoredColors(model);

    const shape = if (mid) midFit(model, length, plan) else normalize(&model, length * 0.85, length * 0.42);

    var far_turning: ?gunmag.Turning = null;

    arts[index] = .{ .body = model, .top = shape.top, .bottom = shape.bottom, .lods = if (mid) loadLods(dir, plan.file, shape, plan.barrels, &far_turning) else .{ null, null } };
    arts[index].back = plan.back;
    arts[index].irons = plan.irons;
    arts[index].hand = plan.hand;
    mesh.smoothModel(model, 38);

    if (mid) solidSurfaces(model);

    const view_lod = walkcam.setting("DF_VMLOD", "debug.df.vmlod") orelse 12;
    var suffix: [8]u8 = undefined;

    if (mid and view_lod > 0) arts[index].view = loadTrimmed(model, dir, plan.file, std.fmt.bufPrint(&suffix, "vm{d}", .{@as(u32, @intFromFloat(view_lod))}) catch "vm", shape);

    const held = if (arts[index].view) |view| if (view.meshCount == model.meshCount) view else model else model;

    if (assets.mobile and mid and held.meshes == model.meshes) {
        for (model.meshes[0..@intCast(model.meshCount)]) |part| orderViewMesh(part);
    }

    if (plan.irons) |sights| {
        if (sights.scope) |scope| arts[index].open = openScope(held, sights, scope);
    }

    arts[index].mag = gunmag.split(held, &parts, index);

    if (arts[index].mag == null and weapons.singleShot(spec)) arts[index].bolt = gunmag.bolt(held, &parts, index);

    addBare(&arts[index], dir, plan.file, if (mid) shape else null);

    if (plan.barrels) |b| if (mid) {
        arts[index].turning = .{ barrelsOf(held, b, shape), if (arts[index].bare) |bare| barrelsOf(bare, b, shape) else null, far_turning };
    };

    const extra_file = plan.extra orelse return;
    var extra = load(dir, extra_file) orelse return;
    const is_bipod = std.mem.eql(u8, extra_file, "Bipod");
    const extra_len: f32 = if (is_bipod) 0.16 else length * 0.32;

    _ = normalize(&extra, extra_len, 0);

    arts[index].extra = .{
        .model = extra,
        .offset = if (is_bipod) .{ .y = shape.bottom * 0.4, .z = -length * 0.38 } else .{ .y = shape.top + 0.02, .z = -length * 0.08 },
    };
}

const racket_maps = 11;

const racket_plans = [_]struct { file: []const u8 }{
    .{ .file = "Racket" },
    .{ .file = "Racket_Sunset" },
    .{ .file = "Racket_Orbit" },
    .{ .file = "Racket_Manta" },
    .{ .file = "Racket_Honeycomb" },
    .{ .file = "Racket_Iris" },
};
var court_arts: [racket_plans.len]?Art = @splat(null);
var looked: [racket_plans.len]bool = @splat(false);

fn loadRacket(dir: []const u8) void {
    if (racket == null) racket = readRacket(dir, racket_plans[0].file);
}

pub fn racketFor(slot: usize) ?Art {
    comptime std.debug.assert(racket_plans.len == shared.net.Racket.count);
    const which = @import("tennis.zig").racketStyle(slot);
    if (which == 0) return racket;
    if (!looked[which]) {
        var buf: [512]u8 = undefined;
        court_arts[which] = readRacket(assets.dir(&buf, "guns"), racket_plans[which].file);
        looked[which] = true;
    }
    return court_arts[which] orelse racket;
}

pub fn classicStrings(slot: usize) bool {
    const which = @import("tennis.zig").racketStyle(slot);
    return which == 0 or court_arts[which] == null;
}

fn readRacket(dir: []const u8, file: []const u8) ?Art {
    const model = loadGlb(dir, file) orelse return null;
    const lods = loadLods(dir, file, null, null, null);

    for (lods) |lod| if (lod) |far| {
        for (far.materials[1..@intCast(far.materialCount)]) |to| @memcpy(to.maps[0..racket_maps], model.materials[1].maps[0..racket_maps]);
    };

    mesh.dropCpu(model);
    return .{ .body = model, .bare = if (std.mem.eql(u8, file, racket_plans[0].file)) lods[0] orelse model else model, .lods = lods, .hand = .{} };
}

fn loadBlade(dir: []const u8, arts: *[weapons.count]Art, plan: Plan) void {
    const index = indexOf(plan.weapon) orelse return;

    if (loadGlb(dir, plan.file)) |model| {
        arts[index] = .{ .body = model, .top = 0.03, .bottom = -0.03, .blade = true };
        addBare(&arts[index], dir, plan.file, null);

        return;
    }

    const model = load(dir, plan.file) orelse return;

    for (model.materials[0..@intCast(model.materialCount)]) |*mat| {
        const c = mat.maps[0].color;

        mat.maps[0].color = .{ .r = toDisplay(c.r), .g = toDisplay(c.g), .b = toDisplay(c.b), .a = 255 };
    }

    arts[index] = .{ .body = model, .top = 0.03, .bottom = -0.03, .blade = true };
    addBare(&arts[index], dir, plan.file, null);
}

fn finishArt(arts: *[weapons.count]Art, wi: usize) void {
    const art = &arts[wi];

    if (art.body) |body| {
        art.box = rl.GetModelBoundingBox(body);

        const spec = weapons.specs[wi];
        const skip = art.blade or spec.class == .melee;

        if (!skip and !spec.look.irons and art.box != null) art.optic = fitOptic(body, art.box.?, spec, railOf(spec.name)) orelse fallbackOptic(art.box.?, spec);

        if (!skip and art.box != null) vmhands.measure(wi, body, art.box.?, spec, art.mag);

        if (!skip and art.box != null) {
            art.muzzle = endOf(body, art.box.?, false);

            switch (spec.class) {
                .smg, .rifle, .dmr, .sniper, .shotgun, .lmg => art.stock = endOf(body, art.box.?, true),
                else => {},
            }
        }

        if (art.optic) |*o| {
            if (sightOf(spec.name)) |at| seat(o, at);

            o.z += slideOf(spec.name);

            o.riser = riser(body, o.*);
        }

        if (art.view) |view| vmhands.contact(wi, view);

        mesh.dropCpu(body);

        if (art.bare) |bare| mesh.dropCpu(bare);

        if (art.view) |view| mesh.dropCpu(view);
    }

    if (art.extra) |extra| mesh.dropCpu(extra.model);
}

fn midFit(model: rl.Model, length: f32, plan: Plan) Fit {
    var fit = measure(model, length * 0.85, length * 0.42, if (plan.flip) -1 else 1);

    if (plan.axis) |z| fit.center.z = z;

    fit.center.y -= plan.lift / fit.scale;
    fit.shift += plan.ahead;
    fit.top += plan.lift;
    fit.bottom += plan.lift;

    place(model, fit);

    return fit;
}

fn seat(o: *Mount, at: [2]f32) void {
    o.eye = at[0] + o.eye - o.y;
    o.y = at[0];
    o.z = at[1];
}

fn sightOf(name: []const u8) ?[2]f32 {
    for (plans) |plan| {
        if (std.mem.eql(u8, plan.weapon, name)) return plan.sight;
    }

    return null;
}

fn slideOf(name: []const u8) f32 {
    for (plans) |plan| {
        if (std.mem.eql(u8, plan.weapon, name)) return plan.slide;
    }

    return 0;
}

fn railOf(name: []const u8) ?f32 {
    for (plans) |plan| {
        if (std.mem.eql(u8, plan.weapon, name)) return plan.rail;
    }

    return null;
}

fn indexOf(name: []const u8) ?usize {
    for (weapons.specs, 0..) |s, i| {
        if (std.mem.eql(u8, s.name, name)) return i;
    }

    return null;
}

const sharp_maps = [_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL };
const sharp_tags = [_][]const u8{ "", ".normal" };

const Sharp = struct {
    weapon: usize,
    texture: [sharp_maps.len]?rl.Texture2D,
    soft: [sharp_maps.len]rl.Texture2D,
};

var sharp: [2]?Sharp = .{ null, null };
var blunt: [weapons.count]bool = @splat(false);

fn stemOf(weapon: usize) ?[]const u8 {
    for (plans) |plan| {
        if (indexOf(plan.weapon) == weapon) return plan.file;
    }

    return null;
}

fn swapTexture(model: ?rl.Model, slot: c_int, from: rl.Texture2D, to: rl.Texture2D) void {
    const m = model orelse return;

    for (m.materials[0..@intCast(m.materialCount)]) |*mat| {
        if (mat.maps[@intCast(slot)].texture.id == from.id) mat.maps[@intCast(slot)].texture = to;
    }
}

fn swapArt(art: Art, slot: c_int, from: rl.Texture2D, to: rl.Texture2D) void {
    swapTexture(art.body, slot, from, to);

    if (art.bare) |bare| {
        if (art.body == null or bare.materials != art.body.?.materials) swapTexture(bare, slot, from, to);
    }

    if (art.view) |view| swapTexture(view, slot, from, to);
}

fn soleTexture(model: rl.Model, slot: c_int) ?rl.Texture2D {
    var found: ?rl.Texture2D = null;

    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        const t = m.maps[@intCast(slot)].texture;

        if (t.id == 0 or t.id == rlgl.rlGetTextureIdDefault()) continue;
        if (found) |f| if (f.id != t.id) return null;

        found = t;
    }

    return found;
}

fn loadSharp(stem: []const u8, tag: []const u8) ?rl.Texture2D {
    var sub: [128]u8 = undefined;
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const name = std.fmt.bufPrint(&sub, "guns/{s}.hi{s}.etc", .{ stem, tag }) catch return null;
        const path = assets.file(&buf, name);

        return etc.load(path);
    }

    const name = std.fmt.bufPrint(&sub, "guns/{s}.hi{s}.jpg", .{ stem, tag }) catch return null;
    const path = assets.file(&buf, name);

    if (!assets.exists(path)) return null;

    var t = rl.LoadTexture(path.ptr);

    if (t.id == 0) return null;

    rl.GenTextureMipmaps(&t);
    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);

    return t;
}

fn release(slot: *?Sharp, arts: *const [weapons.count]Art) void {
    const s = slot.* orelse return;

    for (sharp_maps, 0..) |map, i| {
        const t = s.texture[i] orelse continue;

        swapArt(arts[s.weapon], map, t, s.soft[i]);
        rl.UnloadTexture(t);
    }

    slot.* = null;
}

fn sharpen(arts: *const [weapons.count]Art, weapon: usize) ?Sharp {
    if (blunt[weapon]) return null;

    blunt[weapon] = true;

    const art = arts[weapon];
    const body = art.body orelse return null;
    const stem = stemOf(weapon) orelse return null;
    var out: Sharp = .{ .weapon = weapon, .texture = @splat(null), .soft = undefined };
    var any = false;

    for (sharp_maps, sharp_tags, 0..) |map, tag, i| {
        const from = soleTexture(body, map) orelse continue;
        const texture = loadSharp(stem, tag) orelse continue;

        swapArt(art, map, from, texture);
        out.soft[i] = from;
        out.texture[i] = texture;
        any = true;
    }

    if (!any) return null;

    blunt[weapon] = false;

    return out;
}

pub fn hold(arts: *const [weapons.count]Art, active: usize, next: ?usize) void {
    for (&sharp) |*slot| {
        const s = slot.* orelse continue;

        if (s.weapon != active and (next == null or s.weapon != next.?)) release(slot, arts);
    }

    for ([2]?usize{ active, next }) |want| {
        const w = want orelse continue;
        var held = false;

        for (sharp) |slot| {
            if (slot) |s| held = held or s.weapon == w;
        }

        if (held) continue;

        for (&sharp) |*slot| {
            if (slot.* == null) {
                slot.* = sharpen(arts, w) orelse break;
                break;
            }
        }
    }
}
