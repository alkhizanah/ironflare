const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const pvs = @import("pvs.zig");
const occlude = @import("occlude.zig");
const palette = @import("palette.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const Builder = mesh.Builder;
const jumppads = shared.jumppads;

const draw_reach: f32 = 110;
const glow_reach: f32 = 80;
const rim: f32 = jumppads.half;
const deck: f32 = 0.17;
const beam_height: f32 = 4.4;

var built = false;
var base: rl.Mesh = undefined;
var beam: rl.Mesh = undefined;
var unlit: rl.Material = undefined;

fn vec(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn hash(x: f32, z: f32) f32 {
    const s = @sin(x * 12.9898 + z * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn noise(x: f32, z: f32) f32 {
    const ix = @floor(x);
    const iz = @floor(z);
    const fx = x - ix;
    const fz = z - iz;
    const ux = fx * fx * (3 - 2 * fx);
    const uz = fz * fz * (3 - 2 * fz);
    const a = hash(ix, iz);
    const b = hash(ix + 1, iz);
    const c = hash(ix, iz + 1);
    const d = hash(ix + 1, iz + 1);

    return a + (b - a) * ux + (c - a) * uz + (a - b - c + d) * ux * uz;
}

fn painted(base_rgb: [3]f32, p: Vec3, wear: f32) palette.Rgb {
    const n = noise(p.x * 3.1 + p.y * 2.3, p.z * 3.1 - p.y * 1.7) * 0.6 + noise(p.x * 9.7, p.z * 9.7 + p.y * 7.1) * 0.4;
    const grime = std.math.clamp(0.35 - p.y * 1.6, 0, 0.35);
    const chip = std.math.clamp((noise(p.x * 4.7 + 11, p.z * 4.7 - 5) - 0.42) * 2.6, 0, 0.75) * wear;
    const k = (0.8 + n * 0.34) * (1 - grime * 0.55);
    var out: palette.Rgb = undefined;

    for (&out, base_rgb, steel) |*o, c, m| o.* = @intFromFloat(std.math.clamp((c + (m - c) * chip) * k, 0, 255));

    return out;
}

fn paintQuad(b: *Builder, q: [4]Vec3, rgb: [3]f32, wear: f32, out: Vec3) void {
    const c = [4]palette.Rgb{ painted(rgb, q[0], wear), painted(rgb, q[1], wear), painted(rgb, q[2], wear), painted(rgb, q[3], wear) };

    b.flatBlend(.{ q[0], q[1], q[2] }, .{ c[0], c[1], c[2] }, out);
    b.flatBlend(.{ q[0], q[2], q[3] }, .{ c[0], c[2], c[3] }, out);
}

const yellow = [3]f32{ 158, 124, 52 };
const black = [3]f32{ 56, 53, 49 };
const rubber = [3]f32{ 86, 84, 79 };
const steel = [3]f32{ 104, 98, 89 };

fn hazardEdge(b: *Builder, along: Vec3, out: Vec3, outer: f32, inner: f32, y: f32) void {
    const stripe: f32 = 0.2;
    const slant: f32 = 0.18;
    var u: f32 = -outer - slant;
    var k: usize = 0;

    while (u < outer) : (u += stripe) {
        const rgb = if (k % 2 == 0) yellow else black;
        const a0 = std.math.clamp(u, -outer, outer);
        const a1 = std.math.clamp(u + stripe, -outer, outer);
        const t0 = std.math.clamp(u + slant, -inner, inner);
        const t1 = std.math.clamp(u + stripe + slant, -inner, inner);

        k += 1;

        if (a1 <= a0 and t1 <= t0) continue;

        const q = [4]Vec3{
            along.scale(a0).add(out.scale(outer)).add(.{ .y = y }),
            along.scale(a1).add(out.scale(outer)).add(.{ .y = y }),
            along.scale(t1).add(out.scale(inner)).add(.{ .y = y }),
            along.scale(t0).add(out.scale(inner)).add(.{ .y = y }),
        };

        paintQuad(b, q, rgb, 1, vec(0, 1, 0));
    }
}

fn buildBase() rl.Mesh {
    var b: Builder = .{};
    const e = rim;
    const sides = [4][2]Vec3{
        .{ vec(1, 0, 0), vec(0, 0, 1) },
        .{ vec(-1, 0, 0), vec(0, 0, -1) },
        .{ vec(0, 0, -1), vec(1, 0, 0) },
        .{ vec(0, 0, 1), vec(-1, 0, 0) },
    };

    for (sides) |s| {
        for (0..5) |i| {
            const a = -e + e * 0.4 * @as(f32, @floatFromInt(i));
            const at = s[1].scale(e);
            const p = at.add(s[0].scale(a));
            const n = at.add(s[0].scale(a + e * 0.4));

            paintQuad(&b, .{ p.add(.{ .y = -0.35 }), n.add(.{ .y = -0.35 }), n.add(.{ .y = deck - 0.03 }), p.add(.{ .y = deck - 0.03 }) }, black, 1, s[1]);
        }
    }

    const lip = e - 0.03;
    const bevel: f32 = 0.06;
    const top_y = deck;
    const ring = [4][2]Vec3{
        .{ vec(-e, deck - 0.03, e), vec(e, deck - 0.03, e) },
        .{ vec(e, deck - 0.03, e), vec(e, deck - 0.03, -e) },
        .{ vec(e, deck - 0.03, -e), vec(-e, deck - 0.03, -e) },
        .{ vec(-e, deck - 0.03, -e), vec(-e, deck - 0.03, e) },
    };

    for (ring) |r| {
        const in_a = vec(r[0].x * (lip - bevel) / e, top_y, r[0].z * (lip - bevel) / e);
        const in_b = vec(r[1].x * (lip - bevel) / e, top_y, r[1].z * (lip - bevel) / e);
        const mid = r[0].add(r[1]).scale(0.5);

        paintQuad(&b, .{ r[0], r[1], in_b, in_a }, black, 1, vec(mid.x, 1.5, mid.z));
    }

    const frame = lip - bevel;
    const inner: f32 = 0.92;

    for (sides) |s| hazardEdge(&b, s[0], s[1], frame, inner, top_y + 0.006);

    const cells: usize = 6;
    const span = inner * 2 / @as(f32, @floatFromInt(cells));

    for (0..cells) |i| {
        for (0..cells) |j| {
            const x0 = -inner + span * @as(f32, @floatFromInt(i));
            const z0 = -inner + span * @as(f32, @floatFromInt(j));
            const y = top_y + 0.004;

            paintQuad(&b, .{ vec(x0, y, z0), vec(x0 + span, y, z0), vec(x0 + span, y, z0 + span), vec(x0, y, z0 + span) }, rubber, 0.6, vec(0, 1, 0));
        }
    }

    for ([_]f32{ -0.55, 0.05 }) |at| {
        const y = top_y + 0.012;
        const w: f32 = 0.55;
        const t: f32 = 0.16;
        const h: f32 = 0.32;

        paintQuad(&b, .{ vec(-w, y, at), vec(-w + t, y, at), vec(0, y, at + h), vec(0, y, at + h + t * 0.9) }, yellow, 0.8, vec(0, 1, 0));
        paintQuad(&b, .{ vec(w - t, y, at), vec(w, y, at), vec(0, y, at + h + t * 0.9), vec(0, y, at + h) }, yellow, 0.8, vec(0, 1, 0));
    }

    b.style = .{ .color = .{ 96, 92, 86 } };

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 } }) |c| {
        const at = vec(c[0] * (frame - 0.08), top_y + 0.02, c[1] * (frame - 0.08));

        b.cylinder(at.sub(.{ .y = 0.012 }), at.add(.{ .y = 0.012 }), 0.035, 6, true);
    }

    return b.finish();
}

fn buildBeam() rl.Mesh {
    var b: Builder = .{};
    const across = [_][2]f32{ .{ -0.2, 0 }, .{ -0.075, 0.2 }, .{ -0.028, 0.72 }, .{ 0, 1 }, .{ 0.028, 0.72 }, .{ 0.075, 0.2 }, .{ 0.2, 0 } };
    const along = [_][2]f32{ .{ 0, 0.55 }, .{ 0.05, 1 }, .{ 0.2, 0.86 }, .{ 0.4, 0.6 }, .{ 0.6, 0.35 }, .{ 0.8, 0.14 }, .{ 1, 0 } };
    const face = vec(0, 0, 1);

    for (across[0 .. across.len - 1], across[1..]) |l, r| {
        for (along[0 .. along.len - 1], along[1..]) |lo, hi| {
            const y0 = deck + 0.03 + lo[0] * beam_height;
            const y1 = deck + 0.03 + hi[0] * beam_height;
            const p = [4]Vec3{ vec(l[0], y0, 0), vec(r[0], y0, 0), vec(r[0], y1, 0), vec(l[0], y1, 0) };
            const c = [4]palette.Rgb{ lamp(l[1] * lo[1]), lamp(r[1] * lo[1]), lamp(r[1] * hi[1]), lamp(l[1] * hi[1]) };

            b.flatBlend(.{ p[0], p[1], p[2] }, .{ c[0], c[1], c[2] }, face);
            b.flatBlend(.{ p[0], p[2], p[3] }, .{ c[0], c[2], c[3] }, face);
        }
    }

    const steps: usize = 12;

    for (0..steps) |i| {
        const a = std.math.tau * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(steps));
        const c = std.math.tau * @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(steps));
        const y = deck + 0.026;

        b.flatBlend(.{ vec(0, y, 0), vec(@cos(a) * 0.5, y, @sin(a) * 0.5), vec(@cos(c) * 0.5, y, @sin(c) * 0.5) }, .{ lamp(0.7), lamp(0), lamp(0) }, vec(0, 1, 0));
    }

    return b.finish();
}

fn lamp(k: f32) palette.Rgb {
    return .{ @intFromFloat(255 * k), @intFromFloat(206 * k), @intFromFloat(128 * k) };
}

fn ensure() void {
    if (built) return;

    built = true;
    base = buildBase();
    beam = buildBeam();
    unlit = rl.LoadMaterialDefault();
}

fn seen(eye: Vec3, at: Vec3, reach: f32, main: bool) bool {
    const gap = at.sub(eye).length();

    if (gap > reach) return false;

    if (gap < 4) return true;

    if (!gfx.sphereVisible(at.add(.{ .y = 2 }), 3) or !pvs.visible(eye, at, 2)) return false;

    if (main and occlude.around(at, 2.6, 0.5, 3)) return false;

    return true;
}

pub fn solid(r: *gfx.Renderer, eye: Vec3) void {
    const pads = jumppads.list();

    if (pads.len == 0 or !shared.movement.pads or r.phase == .shadow) return;

    ensure();

    const held = r.surface;

    r.setSurface(.{ .roughness = 0.923 });

    defer if (held) |s| r.setSurface(s);

    for (pads) |p| {
        if (!seen(eye, p.pos(), draw_reach, r.phase == .main)) continue;

        r.standAt(p.pos().add(.{ .y = 0.9 }));
        r.draw(base, mesh.transform(p.pos(), Basis.yawed(p.yaw()), 1), false);
    }
}

pub fn glow(eye: Vec3, time: f32) void {
    const pads = jumppads.list();

    if (pads.len == 0 or !shared.movement.pads or !built) return;

    rl.BeginBlendMode(rl.BLEND_ADDITIVE);

    for (pads) |p| {
        if (!seen(eye, p.pos(), glow_reach, true)) continue;

        const gap = p.pos().sub(eye).length();
        const pulse = 0.88 + 0.12 * @sin(time * 1.6 + p.x);
        const far = std.math.clamp((1 - gap / glow_reach) * 3, 0, 1);
        const near = std.math.clamp((gap - 1) / 5, 0.25, 1);
        const facing = std.math.atan2(eye.x - p.x, eye.z - p.z);
        var turn = Basis.yawed(facing);

        turn.x = turn.x.scale(std.math.clamp(gap / 13, 1, 2.3));

        unlit.maps[0].color = .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(std.math.clamp(96 + gap * 3.6, 100, 215) * far * near * pulse) };
        rl.DrawMesh(beam, unlit, mesh.transform(p.pos(), turn, 1));
    }

    rl.EndBlendMode();
}
