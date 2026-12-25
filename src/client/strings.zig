const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const tennis = @import("tennis.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;

const half_wide: f32 = 0.108;
const half_long: f32 = 0.142;
const middle: f32 = -0.415;
const power: f32 = 2.15;
const mains = 22;
const crosses = 21;
const lines = mains + crosses;
const sides = 3;
const bent_parts = 10;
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

    fn lay(b: *const Bed, push: f32) void {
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
                const at: Vec3 = .{ .x = push * sag(y, z), .y = y, .z = middle + z };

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

fn sag(y: f32, z: f32) f32 {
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

    bed.lay(0);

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

pub fn draw(r: *gfx.Renderer, slot: usize, origin: Vec3, basis: Basis, own: bool) void {
    if (r.phase == .shadow) return;
    if (!ready) load();

    const push = pressed(slot, basis);
    const close = own or gfx.pixelSize(origin, 0.68) > close_px;
    const at = mesh.transform(origin, basis, 1);

    if (@abs(push) > 0.0006) {
        if (bouncy) |*b| {
            b.r = if (close) near_r else far_r;
            b.lay(push);

            const m = b.model.meshes[0];

            rl.UpdateMeshBuffer(m, 0, &Bed.spots, @intCast(b.count() * 12), 0);
            rl.UpdateMeshBuffer(m, 2, &Bed.turns, @intCast(b.count() * 12), 0);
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
