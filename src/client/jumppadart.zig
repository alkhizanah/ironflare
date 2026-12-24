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
const column_height: f32 = 2.7;
const chevrons = 3;

var built = false;
var base: rl.Mesh = undefined;
var column: rl.Mesh = undefined;
var chevron: rl.Mesh = undefined;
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
    const k = (0.86 + n * 0.24) * (1 - grime * 0.55) * (1 - wear * hash(p.x * 31, p.z * 17 + p.y * 5) * 0.18);

    return .{
        @intFromFloat(std.math.clamp(base_rgb[0] * k, 0, 255)),
        @intFromFloat(std.math.clamp(base_rgb[1] * k, 0, 255)),
        @intFromFloat(std.math.clamp(base_rgb[2] * k, 0, 255)),
    };
}

fn paintQuad(b: *Builder, q: [4]Vec3, rgb: [3]f32, wear: f32, out: Vec3) void {
    const c = [4]palette.Rgb{ painted(rgb, q[0], wear), painted(rgb, q[1], wear), painted(rgb, q[2], wear), painted(rgb, q[3], wear) };

    b.flatBlend(.{ q[0], q[1], q[2] }, .{ c[0], c[1], c[2] }, out);
    b.flatBlend(.{ q[0], q[2], q[3] }, .{ c[0], c[2], c[3] }, out);
}

const yellow = [3]f32{ 236, 186, 38 };
const black = [3]f32{ 38, 36, 34 };
const rubber = [3]f32{ 58, 60, 62 };

fn hazardSide(b: *Builder, corner: Vec3, along: Vec3, out: Vec3, length: f32) void {
    const low: f32 = -0.35;
    const stripe: f32 = 0.19;
    const slant: f32 = 0.16;
    var u: f32 = -slant;
    var k: usize = 0;

    while (u < length) : (u += stripe) {
        const a0 = @max(u, 0);
        const a1 = @min(u + stripe, length);
        const t0 = @max(u + slant, 0);
        const t1 = @min(u + stripe + slant, length);
        const rgb = if (k % 2 == 0) yellow else black;

        k += 1;

        if (a1 <= 0 or t0 >= length) continue;

        const q = [4]Vec3{
            corner.add(along.scale(a0)).add(.{ .y = low }),
            corner.add(along.scale(a1)).add(.{ .y = low }),
            corner.add(along.scale(t1)).add(.{ .y = deck - 0.03 }),
            corner.add(along.scale(t0)).add(.{ .y = deck - 0.03 }),
        };

        paintQuad(b, q, rgb, 1, out);
    }
}

fn buildBase() rl.Mesh {
    var b: Builder = .{};
    const e = rim;
    const sides = [4][3]Vec3{
        .{ vec(-e, 0, e), vec(1, 0, 0), vec(0, 0, 1) },
        .{ vec(e, 0, -e), vec(-1, 0, 0), vec(0, 0, -1) },
        .{ vec(e, 0, e), vec(0, 0, -1), vec(1, 0, 0) },
        .{ vec(-e, 0, -e), vec(0, 0, 1), vec(-1, 0, 0) },
    };

    for (sides) |s| hazardSide(&b, s[0], s[1], s[2], e * 2);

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
    const frame_ring = [4][2]Vec3{
        .{ vec(-frame, top_y, frame), vec(frame, top_y, frame) },
        .{ vec(frame, top_y, frame), vec(frame, top_y, -frame) },
        .{ vec(frame, top_y, -frame), vec(-frame, top_y, -frame) },
        .{ vec(-frame, top_y, -frame), vec(-frame, top_y, frame) },
    };

    for (frame_ring) |r| {
        const in_a = vec(r[0].x * inner / frame, top_y + 0.012, r[0].z * inner / frame);
        const in_b = vec(r[1].x * inner / frame, top_y + 0.012, r[1].z * inner / frame);

        paintQuad(&b, .{ r[0], r[1], in_b, in_a }, yellow, 1, vec(0, 1, 0));
    }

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

    b.style = .{ .color = .{ 120, 124, 126 } };

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 } }) |c| {
        const at = vec(c[0] * (frame - 0.08), top_y + 0.02, c[1] * (frame - 0.08));

        b.cylinder(at.sub(.{ .y = 0.012 }), at.add(.{ .y = 0.012 }), 0.035, 6, true);
    }

    return b.finish();
}

fn buildColumn() rl.Mesh {
    var b: Builder = .{};
    const e = rim - 0.06;
    const bands: usize = 6;
    const corners = [4]Vec3{ vec(-e, 0, -e), vec(e, 0, -e), vec(e, 0, e), vec(-e, 0, e) };

    for (0..4) |k| {
        const a = corners[k];
        const c = corners[(k + 1) % 4];
        const out = a.add(c).scale(0.5);

        for (0..bands) |i| {
            const f0 = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(bands));
            const f1 = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(bands));
            const y0 = deck + f0 * column_height;
            const y1 = deck + f1 * column_height;
            const k0 = (1 - f0) * (1 - f0);
            const k1 = (1 - f1) * (1 - f1);
            const lo: palette.Rgb = .{ @intFromFloat(250 * k0), @intFromFloat(196 * k0), @intFromFloat(52 * k0) };
            const hi: palette.Rgb = .{ @intFromFloat(250 * k1), @intFromFloat(196 * k1), @intFromFloat(52 * k1) };
            const p0 = a.add(.{ .y = y0 });
            const p1 = c.add(.{ .y = y0 });
            const p2 = c.add(.{ .y = y1 });
            const p3 = a.add(.{ .y = y1 });

            b.flatBlend(.{ p0, p1, p2 }, .{ lo, lo, hi }, out);
            b.flatBlend(.{ p0, p2, p3 }, .{ lo, hi, hi }, out);
        }
    }

    const glow_floor: palette.Rgb = .{ 92, 70, 18 };
    const y = deck + 0.02;

    b.flatBlend(.{ vec(-e, y, -e), vec(e, y, -e), vec(e, y, e) }, .{ glow_floor, glow_floor, glow_floor }, vec(0, 1, 0));
    b.flatBlend(.{ vec(-e, y, -e), vec(e, y, e), vec(-e, y, e) }, .{ glow_floor, glow_floor, glow_floor }, vec(0, 1, 0));

    return b.finish();
}

fn buildChevron() rl.Mesh {
    var b: Builder = .{};
    const w: f32 = 0.78;
    const t: f32 = 0.3;
    const h: f32 = 0.5;
    const d: f32 = 0.09;
    const front: palette.Rgb = .{ 255, 214, 52 };
    const lit: palette.Rgb = .{ 255, 236, 120 };
    const edge: palette.Rgb = .{ 196, 138, 18 };
    const outline = [6]Vec3{ vec(-w, 0, 0), vec(0, h, 0), vec(w, 0, 0), vec(w, t, 0), vec(0, h + t, 0), vec(-w, t, 0) };

    for ([_]f32{ d, -d }) |z| {
        const n = vec(0, 0, z);
        const q = [6]Vec3{ outline[0].add(n), outline[1].add(n), outline[2].add(n), outline[3].add(n), outline[4].add(n), outline[5].add(n) };

        b.flatBlend(.{ q[0], q[1], q[4] }, .{ front, front, lit }, n);
        b.flatBlend(.{ q[0], q[4], q[5] }, .{ front, lit, lit }, n);
        b.flatBlend(.{ q[1], q[2], q[3] }, .{ front, front, lit }, n);
        b.flatBlend(.{ q[1], q[3], q[4] }, .{ front, lit, lit }, n);
    }

    for (0..6) |k| {
        const a = outline[k];
        const c = outline[(k + 1) % 6];
        const mid = a.add(c).scale(0.5);
        const out = vec(mid.x, mid.y - (h + t) * 0.5, 0);
        const shade = if (out.y > 0) lit else edge;

        b.flatBlend(.{ a.add(.{ .z = d }), c.add(.{ .z = d }), c.add(.{ .z = -d }) }, .{ shade, shade, shade }, out);
        b.flatBlend(.{ a.add(.{ .z = d }), c.add(.{ .z = -d }), a.add(.{ .z = -d }) }, .{ shade, shade, shade }, out);
    }

    return b.finish();
}

fn ensure() void {
    if (built) return;

    built = true;
    base = buildBase();
    column = buildColumn();
    chevron = buildChevron();
    unlit = rl.LoadMaterialDefault();
}

fn seen(eye: Vec3, at: Vec3, reach: f32, main: bool) bool {
    const gap = at.sub(eye).length();

    if (gap > reach) return false;

    if (gap < 4) return true;

    if (!gfx.sphereVisible(at.add(.{ .y = 1 }), 2.2) or !pvs.visible(eye, at, 2)) return false;

    if (main and occlude.around(at, 2.6, 0.5, 3)) return false;

    return true;
}

pub fn solid(r: *gfx.Renderer, eye: Vec3) void {
    const pads = jumppads.list();

    if (pads.len == 0 or !shared.movement.pads or r.phase == .shadow) return;

    ensure();

    for (pads) |p| {
        if (!seen(eye, p.pos(), draw_reach, r.phase == .main)) continue;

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
        const pulse = 0.82 + 0.18 * @sin(time * 2.4 + p.x);

        unlit.maps[0].color = .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(std.math.clamp((1 - gap / glow_reach) * 1.6, 0, 1) * 105 * pulse) };
        rl.DrawMesh(column, unlit, mesh.transform(p.pos(), Basis.yawed(p.yaw()), 1));
    }

    rl.EndBlendMode();
    rl.BeginBlendMode(rl.BLEND_ALPHA);

    for (pads) |p| {
        if (!seen(eye, p.pos(), glow_reach, true)) continue;

        const gap = p.pos().sub(eye).length();
        const fade = std.math.clamp((1 - gap / glow_reach) * 1.8, 0, 1);
        const d = p.dir();
        const tilt: f32 = 0.38;
        const up: Vec3 = .{ .x = d.x * @sin(tilt), .y = @cos(tilt), .z = d.z * @sin(tilt) };
        const face: Vec3 = .{ .x = d.x * @cos(tilt), .y = -@sin(tilt), .z = d.z * @cos(tilt) };
        const across = up.cross(face);
        const basis: Basis = .{ .x = across, .y = up, .z = face };

        for (0..chevrons) |k| {
            const phase = @mod(time * 0.55 + @as(f32, @floatFromInt(k)) / chevrons, 1);
            const lift = 0.3 + phase * 1.45;
            const a = @sin(phase * std.math.pi);
            const at = p.pos().add(.{ .y = lift }).add(d.scale(phase * 0.35));

            unlit.maps[0].color = .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(std.math.clamp(a * 1.4, 0, 1) * 225 * fade) };
            rl.DrawMesh(chevron, unlit, mesh.transform(at, basis, 0.95 - phase * 0.15));
        }
    }

    rl.EndBlendMode();
}
