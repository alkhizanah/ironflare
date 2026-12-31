// Rigid Battle car undercarriage. All lengths are in the same metre space
// as the authored axles. One set of meshes serves every car in the match.
const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const Hero = @import("fleet.zig").Hero;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Basis = mesh.Basis;
const smooth = shared.terrain.smooth;

pub const Rig = struct {
    hull: rl.Mesh,
    ram: rl.Model,
    pivot: rl.Model,

    pub fn init() Rig {
        return .{
            .hull = shellMesh(),
            .ram = rl.LoadModelFromMesh(hydraulic()),
            .pivot = rl.LoadModelFromMesh(knuckle()),
        };
    }

    pub fn unload(self: Rig) void {
        rl.UnloadMesh(self.hull);
        rl.UnloadModel(self.ram);
        rl.UnloadModel(self.pivot);
    }

    pub fn triangles(self: *const Rig, buggy: bool, slim: bool) usize {
        const rams: usize = if (buggy or slim) 8 else 12;
        const pins: usize = if (slim) 0 else 4;
        return @as(usize, @intCast(self.hull.triangleCount)) +
            rams * @as(usize, @intCast(self.ram.meshes[0].triangleCount)) +
            pins * @as(usize, @intCast(self.pivot.meshes[0].triangleCount));
    }
};

// The two ends neck in beside the folded tyres, then turn up into a
// rounded bow and a small transom. The centreline remains a shallow V.
const Station = struct { z: f32, beam: f32, rise: f32 };
const stations = [_]Station{
    .{ .z = -1, .beam = 0.42, .rise = 0.052 },
    .{ .z = -0.98, .beam = 0.64, .rise = 0.034 },
    .{ .z = -0.93, .beam = 0.76, .rise = 0.014 },
    .{ .z = -0.82, .beam = 0.76, .rise = 0.004 },
    .{ .z = -0.54, .beam = 0.76, .rise = 0 },
    .{ .z = -0.22, .beam = 1.0, .rise = 0 },
    .{ .z = 0.22, .beam = 1.0, .rise = 0 },
    .{ .z = 0.5, .beam = 0.76, .rise = 0.004 },
    .{ .z = 0.74, .beam = 0.75, .rise = 0.012 },
    .{ .z = 0.86, .beam = 0.67, .rise = 0.035 },
    .{ .z = 0.94, .beam = 0.5, .rise = 0.072 },
    .{ .z = 0.985, .beam = 0.28, .rise = 0.095 },
    .{ .z = 1, .beam = 0.095, .rise = 0.105 },
};

fn section(s: Station, side: f32) [8]Vec3 {
    const x = side * s.beam;
    return .{
        vec(0, 0.248, s.z),
        vec(x * 0.90, 0.248, s.z),
        vec(x * 0.98, 0.226, s.z),
        vec(x, 0.215, s.z),
        vec(x, 0.128 + s.rise * 0.28, s.z),
        vec(x * 0.965, 0.117 + s.rise * 0.35, s.z),
        vec(x * 0.84, 0.079 + s.rise * 0.53, s.z),
        vec(0, s.rise, s.z),
    };
}

fn shellMesh() rl.Mesh {
    var b: mesh.Builder = .{};
    const colors = [_][3]u8{ .{ 78, 75, 70 }, .{ 138, 137, 129 }, .{ 180, 181, 178 }, .{ 86, 84, 80 }, .{ 36, 35, 32 }, .{ 94, 92, 85 }, .{ 46, 45, 43 } };

    for ([_]f32{ -1, 1 }) |side| {
        var prev = section(stations[0], side);
        for (stations[1..]) |s| {
            const next = section(s, side);
            for (colors, 0..) |color, i| {
                b.style.color = color;
                const hint = if (i < 2) vec(0, 1, 0) else if (i == 6) vec(0, -1, 0) else vec(side, 0, 0);
                b.quad(prev[i], prev[i + 1], next[i + 1], next[i], hint);
            }
            prev = next;
        }
        for ([_]Station{ stations[0], stations[stations.len - 1] }) |s| {
            const ring = section(s, side);
            for (1..ring.len - 1) |i| {
                b.style.color = colors[i];
                b.flat(ring[0], ring[i], ring[i + 1], vec(0, 0, s.z));
            }
        }
        for ([_]f32{ -0.825, 0.775 }) |z| {
            b.style.color = .{ 81, 89, 97 };
            b.box(vec(side * 0.53, 0.260, z), .world, vec(0.12, 0.017, 0.042));
        }
    }
    return b.finish();
}

// The shoulder, sleeve, bright piston and clevis share one instance stream.
fn hydraulic() rl.Mesh {
    var b: mesh.Builder = .{};
    const n: u32 = 5;
    b.style.color = .{ 200, 211, 219 };
    b.cylinder(vec(0, 0, 0), vec(0, 0.54, 0), 0.76, n, false);
    b.style.color = .{ 107, 113, 119 };
    b.cylinder(vec(0, 0.5, 0), vec(0, 1, 0), 1, n, true);
    b.style.color = .{ 178, 187, 196 };
    b.cylinder(vec(0, 0.51, 0), vec(0, 0.60, 0), 1.08, n, false);
    return b.finish();
}

fn knuckle() rl.Mesh {
    var b: mesh.Builder = .{};
    const n: u32 = 5;
    b.style.color = .{ 64, 75, 86 };
    b.cylinder(vec(-0.051, 0, 0), vec(0.051, 0, 0), 0.063, n, true);
    b.style.color = .{ 170, 181, 189 };
    b.cylinder(vec(-0.057, 0, 0), vec(0.057, 0, 0), 0.038, n, true);
    b.style.color = .{ 41, 45, 48 };
    b.cylinder(vec(-0.061, 0, 0), vec(0.061, 0, 0), 0.023, 4, true);
    return b.finish();
}

fn world(pos: Vec3, b: Basis, p: Vec3) Vec3 {
    return pos.add(b.x.scale(p.x)).add(b.y.scale(p.y)).add(b.z.scale(p.z));
}

pub const Pose = struct {
    centre: Vec3,
    basis: Basis,
};

// The hinge sits above and inboard of the hub. The slider drops first
// so the top shoulder can pass under the inner face of the wheel well.
// Rolling around the chassis Z axis sends each outward rim toward +Y.
pub fn fold(pos: Vec3, body: Basis, road: Pose, base: Vec3, side: f32, half: f32, t: f32) Pose {
    if (t <= 0) return road;
    const sign = std.math.sign(base.x) * side;
    const angle = t * (std.math.pi / 2.0);
    const c = @cos(angle);
    const s = @sin(angle);
    const drop = smooth(0, 0.64, t);
    const inset: f32 = 0.036;
    const out = @abs(base.x) + 0.115 * s * c - inset * (1 - c);
    // Wide off-road treads still need to clear the bottom of the keel.
    const lift = @max(0.028 - half, half - 0.342);
    const y = base.y + (lift - base.y) * drop;
    const reach = base.y * c + half * s;
    const centre = world(pos, body, vec(sign * out, @max(y, reach - 0.41), base.z));
    const axle = body.x.scale(side);
    const flat = Basis{
        .x = axle.scale(c).add(body.y.scale(side * sign * s)),
        .y = body.y.scale(c).sub(body.x.scale(sign * s)),
        .z = body.z.scale(side),
    };
    // Slip off the spring without a jump in axle position or wheel angle.
    const free = smooth(0, 0.18, t);
    const x = road.basis.x.lerp(flat.x, free).normalize();
    const z = x.cross(road.basis.y.lerp(flat.y, free)).normalize();
    return .{ .centre = road.centre.lerp(centre, free), .basis = .{ .x = x, .y = z.cross(x), .z = z } };
}

pub const Mechanism = struct {
    slim: bool = false,
    legs: [12]rl.Matrix = undefined,
    joints: [4]rl.Matrix = undefined,
    n: usize = 0,
    k: usize = 0,

    fn ram(a: *Mechanism, low: Vec3, high: Vec3, radius: f32) void {
        a.legs[a.n] = mesh.segment(low, high, radius);
        a.n += 1;
    }

    pub fn hub(a: *Mechanism, shell: Vec3, b: Basis, centre: Vec3, base: Vec3, side: f32, half: f32, amount: f32, knuckle_at: ?Vec3) void {
        if (amount <= 0) return;
        const sign = std.math.sign(base.x) * side;
        const hinge = centre.add(b.y.scale((half + 0.041) * @sin(amount * (std.math.pi / 2.0))));
        if (knuckle_at) |mount| {
            // The buggy's existing axle and damper retain their normal travel.
            // A sliding knuckle carries the extra stroke below the axle.
            if (mount.sub(hinge).length() > 0.022) a.ram(hinge, mount, 0.056);
        } else if (a.slim) {
            a.ram(hinge, world(shell, b, vec(sign * (@abs(base.x) - 0.18), base.y + 0.065, base.z)), 0.056);
        } else {
            // Two sprung links diverge into the well and meet on the hub pin.
            for ([_]f32{ -1, 1 }) |end| {
                const mount = world(shell, b, vec(sign * (@abs(base.x) - 0.214), base.y + 0.065, base.z + end * base.y * 0.51));
                a.ram(hinge.add(b.z.scale(0.032 * end)), mount, 0.048);
            }
        }
        if (a.slim) return;
        a.joints[a.k] = mesh.transform(hinge, b, 1);
        a.k += 1;
    }

    pub fn draw(a: *Mechanism, r: *gfx.Renderer, rig: *const Rig, shell: Vec3, b: Basis, h: Hero, hull: f32, near: bool) void {
        if (hull > 0) {
            const spec = shared.vehicle.specs[h.kind];
            const gap = @min(@abs(h.front.x) - h.front.y, @abs(h.rear.x) - h.rear.y);
            const half = @min(spec.width * 0.28, (gap - 0.064) / 0.76);
            const length = spec.length * 0.47;
            const lock = smooth(0.86, 0.96, hull) * (1 - smooth(0.96, 1, hull));
            const recess = @max(0.11, h.front.y - 0.22);
            const keel = recess - (recess + 0.35) * hull - lock * 0.009;
            const start = shell.add(b.y.scale(keel));
            r.setSurface(.{ .roughness = 0.39, .metallic = 0.36 });
            r.draw(rig.hull, mesh.transform(start, .{ .x = b.x.scale(half), .y = b.y, .z = b.z.scale(length) }, 1), true);
            if (!near) return;
            for ([_]f32{ -1, 1 }) |side| {
                for ([_]f32{ -0.825, 0.775 }) |z| {
                    const p = vec(side * half * 0.53, 0, length * z);
                    const low = world(start, b, p.add(.{ .y = 0.265 }));
                    const top = if (shared.longtravel.is(h.kind))
                        world(shell, b, vec(p.x, h.front.y + 0.20, p.z * 0.66))
                    else
                        world(shell, b, p.add(.{ .y = recess + 0.30 }));
                    a.ram(low, top, 0.043);
                }
            }
        }
        if (!near) return;
        r.setSurface(.{ .roughness = 0.29, .metallic = 0.43 });
        if (a.n > 0) r.drawInstanced(rig.ram, a.legs[0..a.n], false);
        if (a.k > 0) r.drawInstanced(rig.pivot, a.joints[0..a.k], false);
    }
};

test "fold keeps the original handed wheel frame rigid and faces both rims up" {
    const expect = std.testing.expect;
    const body = Basis.yawed(1.13);
    const root = vec(0.4, 1.1, -0.6);
    for (@import("fleet.zig").heroes) |h| {
        if (shared.vehicle.specs[h.kind].class == .bike) continue;
        for ([_]Vec3{ h.front, h.rear }) |base| {
            for ([_]f32{ -1, 1 }) |side| {
                const home = Pose{
                    .centre = world(root, body, vec(side * base.x, base.y, base.z)),
                    .basis = .{ .x = body.x.scale(side), .y = body.y, .z = body.z.scale(side) },
                };
                const half = base.y * 0.4;
                var last: f32 = -1;
                for (0..101) |i| {
                    const t = @as(f32, @floatFromInt(i)) / 100;
                    const pose = fold(root, body, home, base, side, half, t);
                    const b = pose.basis;
                    const up = b.x.dot(body.y) * std.math.sign(base.x);
                    try expect(up + 0.00001 >= last);
                    try expect(@abs(b.x.dot(b.y)) < 0.00001);
                    try expect(@abs(b.x.cross(b.y).dot(b.z) - 1) < 0.00001);
                    try expect(@abs(pose.centre.sub(root).dot(body.z) - base.z) < 0.00001);
                    last = up;
                }
                try expect(last > 0.99999);
                try std.testing.expectEqualDeep(home, fold(root, body, home, base, side, half, 0));
            }
        }
    }
}
