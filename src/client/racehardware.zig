// Static hardware shared by the two road kits. Dimensions are in metres.
const shared = @import("shared");
const mesh = @import("mesh.zig");
const settings = @import("settings.zig");
const Rgb = @import("palette.zig").Rgb;
const Vec3 = shared.math.Vec3;
const up = Vec3{ .y = 1 };

pub fn reflector(b: *mesh.Builder, foot: Vec3, forward: Vec3, inward: Vec3, forest: bool, lens: Rgb) void {
    const face = forward.neg().add(inward.scale(0.29)).normalize();
    const across = face.cross(up).scale(0.073);
    const head = foot.add(up.scale(if (forest) 1.22 else 1.03));
    const base = foot.sub(up.scale(0.09));
    const ivory: Rgb = if (forest) .{ 180, 180, 165 } else .{ 206, 202, 188 };
    const dirt: Rgb = if (forest) .{ 93, 90, 72 } else .{ 151, 132, 108 };
    b.style = .{ .layer = 15 };
    b.shadedQuad(.{ base.sub(across), base.add(across), head.add(across), head.sub(across) }, @splat(face), .{ dirt, dirt, ivory, ivory }, face);

    const edge = if (across.dot(inward) > 0) across else across.neg();
    const back = face.scale(-0.091);
    if (settings.map_detail >= 1) {
        b.style.color = .{ 126, 124, 114 };
        b.quad(base.add(edge), base.add(edge).add(back), head.add(edge).add(back), head.add(edge), inward);
    }
    if (settings.map_detail >= 2 and !forest) {
        b.style.color = ivory;
        b.quad(head.sub(edge), head.add(edge), head.add(edge).add(back), head.sub(edge).add(back), up);
    }

    const band = head.sub(up.scale(0.29)).add(face.scale(0.006));
    b.style.color = .{ 30, 31, 31 };
    if (!forest or settings.map_detail >= 2) {
        const rise = up.scale(0.21);
        b.quad(band.sub(across), band.add(across), band.add(across).add(rise), band.sub(across).add(rise), face);
    }
    const pad = band.add(face.scale(0.006)).add(up.scale(0.04));
    const half = across.scale(if (forest and settings.map_detail < 2) 1 else 0.62);
    const high = up.scale(0.13);
    b.style = .{ .color = lens, .layer = 15, .glow = 26 };
    b.quad(pad.sub(half), pad.add(half), pad.add(half).add(high), pad.sub(half).add(high), face);
}

// Short, faceted head for lap joints. The low edge picks up contact shade.
pub fn stud(b: *mesh.Builder, centre: Vec3, across: Vec3, vertical: Vec3, normal: Vec3) void {
    b.style = .{ .layer = 3 };
    const rim = centre.add(normal.scale(0.005));
    const edge = [4]Vec3{ rim.sub(vertical), rim.add(across), rim.add(vertical), rim.sub(across) };
    const tip = rim.add(normal.scale(0.013));
    for (0..4) |i| {
        const dark: Rgb = if (i == 0 or i == 3) .{ 37, 31, 27 } else .{ 92, 85, 71 };
        b.flatBlend(.{ edge[i], edge[(i + 1) % 4], tip }, .{ dark, dark, .{ 154, 151, 138 } }, normal);
    }
}

// Ends are buried in the adjacent joints. Leave the caps out and use the
// available faces on the exposed web, flange edges and underside instead.
pub fn girder(b: *mesh.Builder, a: Vec3, c: Vec3, inward: Vec3, half: f32, flange: bool) void {
    const along = c.sub(a).normalize();
    const cross = along.cross(inward).normalize();
    const depth = cross.cross(along).scale(half * 0.80);
    const tall = cross.scale(half);
    b.style = .{ .color = .{ 54, 64, 61 }, .layer = 27 };
    b.quad(a.add(depth).sub(tall), c.add(depth).sub(tall), c.add(depth).add(tall), a.add(depth).add(tall), inward);
    b.style.color = .{ 47, 53, 51 };
    b.quad(a.sub(depth).sub(tall), c.sub(depth).sub(tall), c.sub(depth).add(tall), a.sub(depth).add(tall), inward.neg());
    for ([_]f32{ -1, 1 }) |sign| {
        const side = tall.scale(sign);
        const lip = if (flange and settings.map_detail > 0) depth.scale(1.48) else depth;
        b.style.color = if (side.y < -0.01) .{ 38, 43, 41 } else .{ 79, 85, 80 };
        b.quad(a.add(side).sub(depth), c.add(side).sub(depth), c.add(side).add(lip), a.add(side).add(lip), side);
        if (flange and settings.map_detail > 0) {
            const inset = side.scale(0.83);
            b.style.color = .{ 91, 93, 85 };
            b.quad(a.add(side).add(lip), c.add(side).add(lip), c.add(inset).add(lip), a.add(inset).add(lip), inward);
        }
    }
}

pub fn bearing(b: *mesh.Builder, foot: Vec3, basis: mesh.Basis) void {
    b.style = .{ .layer = 5, .color = .{ 110, 105, 93 } };
    b.box(foot.add(up.scale(0.07)), basis, .{ .x = 0.44, .y = 0.22, .z = 0.49 });
    b.style = .{ .layer = 27, .color = .{ 52, 56, 54 } };
    b.box(foot.add(up.scale(0.36)), basis, .{ .x = 0.33, .y = 0.07, .z = 0.36 });
    if (settings.map_detail == 0) return;
    b.style.color = .{ 83, 79, 69 };
    b.box(foot.add(up.scale(0.46)), basis, .{ .x = 0.37, .y = 0.036, .z = 0.40 });
    if (settings.map_detail < 2) return;
    for ([_]f32{ -1, 1 }) |side| {
        for ([_]f32{ -1, 1 }) |end| {
            stud(b, foot.add(up.scale(0.496)).add(basis.x.scale(0.29 * side)).add(basis.z.scale(0.31 * end)), basis.x.scale(0.047), basis.z.scale(0.047), up);
        }
    }
}
