// Compiled into the road detail chunks once, using the existing material array.
const std = @import("std");
const Vec3 = @import("shared").math.Vec3;
const mesh = @import("mesh.zig");
const settings = @import("settings.zig");
const Rgb = @import("palette.zig").Rgb;
const up: Vec3 = .{ .y = 1 };

fn tint(rgb: Rgb, gain: f32) Rgb {
    var out: Rgb = undefined;
    for (&out, rgb) |*channel, value| channel.* = @intFromFloat(@min(255, @as(f32, @floatFromInt(value)) * gain));
    return out;
}

// Keep the low meshes within the original four-sided Frontier shaft and
// six-face Forest box budgets. The pole narrows above the creosoted foot.
pub fn pole(b: *mesh.Builder, base: Vec3, basis: mesh.Basis, h: f32, comptime minimum: usize) void {
    const n = minimum + 2 * @as(usize, settings.map_detail);
    const height = base.add(up.scale(h));
    const low = base.sub(up.scale(0.45));
    const wood = b.style.color;
    const sector = std.math.tau / @as(f32, @floatFromInt(n));
    const radius: f32 = if (minimum == 4) 0.19 else 0.157;
    for (0..n) |i| {
        const a = (@as(f32, @floatFromInt(i)) + 0.5) * sector;
        const p = basis.x.scale(@cos(a)).add(basis.z.scale(@sin(a)));
        const q = basis.x.scale(@cos(a + sector)).add(basis.z.scale(@sin(a + sector)));
        const stain = 0.97 + 0.13 * @cos(a * 3.0 + base.x);
        const toe = tint(wood, 0.54 * stain);
        const tip = tint(wood, 1.27 * stain);
        b.shadedQuad(.{ low.add(p.scale(radius)), low.add(q.scale(radius)), height.add(q.scale(0.105)), height.add(p.scale(0.105)) }, .{ p, q, q, p }, .{ toe, toe, tip, tip }, p.add(q));
    }
}

// Glazed porcelain skirt, dark neck and metal tie at the conductor. The
// front profile reads against the sky even on the two-triangle version.
pub fn insulator(b: *mesh.Builder, foot: Vec3, basis: mesh.Basis, height: f32, comptime forest: bool) void {
    const detail = settings.map_detail;
    const count: usize = if (forest) 2 else 1;
    const bands: usize = if (detail == 2) 5 else if (detail == 1 or forest) 3 else 1;
    const ring = [_][2]f32{ .{ 0, 0.045 }, .{ 0.22, 0.088 }, .{ 0.54, 0.052 }, .{ 0.62, 0.081 }, .{ 0.86, 0.052 }, .{ 1.0, 0.037 } };
    const glaze = [_]Rgb{ .{ 67, 61, 55 }, .{ 209, 199, 174 }, .{ 114, 123, 122 }, .{ 216, 211, 189 }, .{ 181, 183, 172 }, .{ 70, 68, 61 } };
    b.style = .{ .layer = 15 };
    for (0..count) |j| {
        const along = if (j == 0) basis.x else basis.z;
        const facing = if (j == 0) basis.z.neg() else basis.x.neg();
        for (0..bands) |k| {
            const i = k * 5 / bands;
            const next = (k + 1) * 5 / bands;
            const lo = foot.add(up.scale(ring[i][0] * height));
            const hi = foot.add(up.scale(ring[next][0] * height));
            const x = along.scale(if (bands == 1) 0.078 else ring[i][1]);
            const y = along.scale(ring[next][1]);
            const c = if (bands == 1) glaze[2] else glaze[i];
            const d = if (bands == 1) glaze[3] else glaze[next];
            b.shadedQuad(.{ lo.sub(x), lo.add(x), hi.add(y), hi.sub(y) }, @splat(facing), .{ c, c, d, d }, facing);
        }
    }
}

pub fn transformer(b: *mesh.Builder, top: Vec3, h: f32, sides: u32) void {
    b.style = .{ .color = .{ 109, 116, 114 }, .layer = 15 };
    b.cylinder(top.sub(up.scale(h)), top, 0.275, sides, true);
    if (settings.map_detail >= 1) {
        b.style = .{ .color = .{ 63, 69, 69 }, .layer = 3 };
        b.cylinder(top.sub(up.scale(0.085)), top, 0.304, sides, false);
    }
    if (settings.map_detail == 2) {
        b.style.color = .{ 75, 64, 54 };
        b.cylinder(top.sub(up.scale(h)), top.sub(up.scale(h - 0.065)), 0.292, sides, false);
    }
}
