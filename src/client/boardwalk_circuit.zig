// Boardwalk Drive's existing terrain chunks carry the trackside architecture.
// All coordinates below follow the 516 two-metre stations in coast_course.bin.
const shared = @import("shared");
const mesh = @import("mesh.zig");
const matlib = @import("matlib.zig");
const t = shared.terrain;
const V = shared.math.Vec3;
const vec = shared.math.vec;
const Builder = mesh.Builder;
const Rgb = @import("palette.zig").Rgb;
const up = V{ .y = 1 };
const District = enum { esplanade, beach, headland, gardens, terraces };

fn district(i: usize) District {
    return if (i < 54 or i >= 462) .esplanade else if (i < 138) .beach else if (i < 246) .headland else if (i < 352) .gardens else .terraces;
}

pub fn paving(p: V) Rgb {
    const api = shared.maps.api;
    const breeze = t.fbm(p.x * 0.047, p.z * 0.066);
    const fresh = 1 - t.smooth(-136, -111, p.z);
    const chalk = t.smooth(109, 166, p.x);
    const gravel = api.mix3(.{ 95, 92, 84 }, .{ 115, 112, 99 }, chalk);
    return api.shade(api.mix3(gravel, .{ 65, 73, 76 }, fresh), 0.90 + 0.22 * breeze);
}

// Gabled bathing boxes stand in pairs along the beach. The dark front boards,
// glazed door, projecting eaves and pale fascia stay legible from a moving car.
const Hut = struct {
    center: V,
    along: V,
    face: V,

    fn p(h: Hut, x: f32, y: f32, z: f32) V {
        return h.center.add(h.along.scale(x)).add(h.face.scale(z)).add(.{ .y = y });
    }

    fn front(h: Hut, b: *Builder, x: f32, y: f32, w: f32, height: f32, depth: f32) void {
        b.quad(h.p(x, y, depth), h.p(x + w, y, depth), h.p(x + w, y + height, depth), h.p(x, y + height, depth), h.face);
    }

    fn draw(h: Hut, b: *Builder, accent: Rgb) void {
        b.style = .{ .color = accent, .layer = 17 };
        h.front(b, -1.45, -0.35, 2.9, 2.9, 1.5);
        b.quad(h.p(-1.45, -0.35, -1.5), h.p(1.45, -0.35, -1.5), h.p(1.45, 2.55, -1.5), h.p(-1.45, 2.55, -1.5), h.face.neg());
        for ([_]f32{ -1, 1 }) |s| {
            b.quad(h.p(s * 1.45, -0.35, 1.5), h.p(s * 1.45, -0.35, -1.5), h.p(s * 1.45, 2.55, -1.5), h.p(s * 1.45, 2.55, 1.5), h.along.scale(s));
        }
        b.style = .{ .color = .{ 223, 216, 187 }, .layer = 17 };
        b.flat(h.p(-1.45, 2.55, 1.5), h.p(1.45, 2.55, 1.5), h.p(0, 3.5, 1.5), h.face);
        for ([_]f32{ -1, 1 }) |s| {
            b.style = .{ .color = .{ 86, 103, 101 }, .layer = 19 };
            b.quad(h.p(s * 1.7, 2.50, -1.75), h.p(s * 1.7, 2.50, 1.75), h.p(0, 3.57, 1.75), h.p(0, 3.57, -1.75), up);
            b.style = .{ .color = .{ 237, 223, 194 }, .layer = 15 };
            b.quad(h.p(s * 1.7, 2.50, 1.75), h.p(0, 3.57, 1.75), h.p(0, 3.43, 1.75), h.p(s * 1.7, 2.36, 1.75), h.face);
        }
        h.front(b, -0.59, -0.12, 1.18, 2.32, 1.52);
        b.style = .{ .color = .{ 67, 83, 85 }, .layer = 17 };
        h.front(b, -0.45, -0.12, 0.90, 2.18, 1.54);
        b.style = .{ .color = .{ 134, 170, 174 }, .layer = 9 };
        h.front(b, -0.31, 1.26, 0.62, 0.63, 1.55);
    }
};

// Open-sided, striped promenade awnings face the shore. Two uprights frame
// the front bench and the rear panel catches the light through the opening.
fn shelter(h: Hut, b: *Builder) void {
    for ([_]f32{ -2.6, 2.6 }) |x| {
        b.style = .{ .color = .{ 70, 95, 92 }, .layer = 15 };
        b.box(h.p(x, 1.33, 1.0), mesh.Basis.world, vec(0.07, 1.66, 0.07));
    }
    b.style = .{ .color = .{ 124, 148, 131 }, .layer = 17 };
    h.front(b, -2.75, -0.38, 5.5, 3.60, -1.03);
    for (0..7) |band| {
        const x: f32 = -3.15 + @as(f32, @floatFromInt(band)) * 0.9;
        b.style = .{ .color = if (band % 2 == 0) .{ 191, 112, 87 } else .{ 222, 212, 181 }, .layer = 23 };
        b.quad(h.p(x, 3.35, -1.33), h.p(x + 0.9, 3.35, -1.33), h.p(x + 0.9, 2.97, 1.39), h.p(x, 2.97, 1.39), up);
        h.front(b, x, 2.73, 0.9, 0.24, 1.39);
    }
    b.style = .{ .color = .{ 137, 106, 79 }, .layer = 11 };
    b.quad(h.p(-2.5, 0.56, -0.91), h.p(2.5, 0.56, -0.91), h.p(2.5, 0.56, -0.26), h.p(-2.5, 0.56, -0.26), up);
}

fn chalkCut(b: *Builder, a: anytype, next: @TypeOf(a), i: usize, shoulder: f32) void {
    const Station = struct {
        fn ledge(frame: @TypeOf(a), k: usize, edge: f32) [3]V {
            const phase: f32 = @floatFromInt(k - 155);
            // Two outcrops die into the turf before the hotel's service lawn.
            const near = t.smooth(0, 5, phase) * (1 - t.smooth(8, 15, phase));
            const far = t.smooth(17, 24, phase) * (1 - t.smooth(30, 40, phase));
            const taper = near * 0.72 + far;
            const rock = t.fbm(frame.sample.x * 0.13, frame.sample.z * 0.13);
            const offset = edge + 9.5 + rock * 4;
            return .{ frame.point(offset, -0.17), frame.point(offset + 2.5, (0.9 + 2.3 * rock) * taper), frame.point(offset + 6.4, (1.3 + 3.0 * rock) * taper) };
        }
    };
    const l = Station.ledge(a, i, shoulder);
    const r = Station.ledge(next, i + 1, shoulder);
    // Keep broad continuous faces across the two-metre survey segments.
    // Chalk beds are darker at their toe and lighter on the exposed lip.
    const low = [3]u8{ 96, 100, 92 };
    const crest = [3]u8{ 159, 156, 136 };
    const facing = a.right.neg().add(.{ .y = 0.70 }).normalize();
    const facing_next = next.right.neg().add(.{ .y = 0.70 }).normalize();
    b.style = .{ .layer = 20 };
    b.smoothTri(.{ l[0], r[0], r[1] }, .{ facing, facing_next, facing_next }, .{ low, low, crest });
    b.smoothTri(.{ l[0], r[1], l[1] }, .{ facing, facing_next, facing }, .{ low, crest, crest });
    const grass = [3]u8{ 122, 134, 96 };
    const lip = [3]u8{ 139, 145, 112 };
    b.style = .{ .layer = 14 };
    b.smoothTri(.{ l[1], r[1], r[2] }, .{ up, up, up }, .{ lip, lip, grass });
    b.smoothTri(.{ l[1], r[2], l[2] }, .{ up, up, up }, .{ lip, grass, grass });
    b.style.color = grass;
    b.quad(l[2], r[2], next.point(shoulder + 21, -0.18), a.point(shoulder + 21, -0.18), up);
}

pub fn roadside(b: *Builder, a: anytype, next: @TypeOf(a), i: usize, side: f32, shoulder: f32) void {
    const section = district(i);
    const out = a.right.scale(-side);
    const lo = a.point(shoulder, 0);
    const hi = next.point(shoulder, 0);
    const parapet = section == .esplanade or section == .terraces;
    const top: f32 = if (parapet) 0.79 else 0.71;
    const bottom: f32 = if (parapet) -0.10 else 0.45;
    b.style = switch (section) {
        .esplanade => .{ .color = .{ 172, 161, 139 }, .layer = 14 },
        .terraces => .{ .color = .{ 143, 100, 81 }, .layer = 16 },
        .beach => .{ .color = .{ 151, 134, 103 }, .layer = 11 },
        .headland => .{ .color = .{ 167, 174, 164 }, .layer = 3 },
        .gardens => .{ .color = .{ 87, 114, 98 }, .layer = 15 },
    };
    b.quad(lo.add(.{ .y = bottom }), hi.add(.{ .y = bottom }), hi.add(.{ .y = top }), lo.add(.{ .y = top }), out);
    const lip = out.scale(if (parapet) 0.29 else 0.13);
    const l = lo.add(.{ .y = top });
    const r = hi.add(.{ .y = top });
    if (parapet) b.style = .{ .color = .{ 202, 195, 168 }, .layer = 5 };
    b.quad(l, r, r.sub(lip), l.sub(lip), up);

    if (!parapet and i % 4 == 0) {
        b.quad(lo.sub(lip), lo.add(lip), lo.add(lip).add(.{ .y = 0.84 }), lo.sub(lip).add(.{ .y = 0.84 }), vec(out.z, 0, -out.x));
        const cross = vec(out.z, 0, -out.x).scale(0.085);
        b.quad(lo.sub(cross), lo.add(cross), lo.add(cross).add(.{ .y = 0.84 }), lo.sub(cross).add(.{ .y = 0.84 }), out);
    }

    if (side == 1 and i >= 155 and i < 195 and !(i >= 170 and i < 172)) chalkCut(b, a, next, i, shoulder);
    if ((side == -1 and (i == 21 or i == 34 or i == 267 or i == 281)) or
        (side == 1 and (i == 379 or i == 390 or i == 490)))
    {
        shelter(.{ .center = a.point(shoulder + side * 7, 0), .face = out, .along = vec(out.z, 0, -out.x) }, b);
    }

    // Offset from the driving envelope behind the beach fence.
    if (side == 1 and (i == 47 or i == 49 or i == 56 or i == 58 or i == 83 or i == 85 or i == 91)) {
        const hut = Hut{ .center = a.point(shoulder + 7.5, 0), .face = out, .along = vec(out.z, 0, -out.x) };
        hut.draw(b, switch (i % 3) {
            0 => .{ 169, 106, 90 },
            1 => .{ 110, 155, 149 },
            else => .{ 125, 150, 166 },
        });
    }
}

// Surface on the existing apron strip: buff promenade flags, sand-blown beach
// shoulders, chipped chalk on the headland and brick pavers at the terraces.
pub fn apron(i: usize, taper: bool, variation: u8) mesh.Style {
    if (taper) return .{ .color = if (i % 6 < 3) .{ 152, 91, 69 } else .{ 214, 206, 182 }, .layer = 5 };
    const style: mesh.Style = switch (district(i)) {
        .esplanade => .{ .color = .{ 177, 169, 149 }, .layer = 31 },
        .beach => .{ .color = .{ 178, 157, 120 }, .layer = matlib.asphalt_layer },
        .headland => .{ .color = .{ 154, 151, 134 }, .layer = matlib.asphalt_layer },
        .gardens => .{ .color = .{ 129, 123, 97 }, .layer = matlib.asphalt_layer },
        .terraces => .{ .color = .{ 152, 121, 105 }, .layer = 16 },
    };
    var tinted = style;
    for (&tinted.color) |*c| c.* += variation / 2;
    return tinted;
}
