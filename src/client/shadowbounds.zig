// The shadow projections are orthographic. The interval of each clip-space
// coordinate over a world-space box is its center plus/minus its support
// radius along the corresponding matrix row. Only identity draws use this.
const V = @Vector(3, f32);
const Box = struct {
    center: V,
    half: V,

    fn extent(b: Box, row: V, offset: f32, pad: f32, comptime outer: bool) f32 {
        const distance = @abs(@reduce(.Add, row * b.center) + offset);
        const radius = @reduce(.Add, @abs(row) * (b.half + @as(V, @splat(pad))));
        return if (outer) distance + radius else distance - radius;
    }

    fn outside(b: Box, m: anytype, pad: f32) bool {
        return b.extent(.{ m.m0, m.m4, m.m8 }, m.m12, pad, false) > 1.001 or
            b.extent(.{ m.m1, m.m5, m.m9 }, m.m13, pad, false) > 1.001;
    }

    fn inside(b: Box, m: anytype, pad: f32) bool {
        // The static fade reaches one 5% from the UV border (10% in clip
        // space). Leave extra room for interpolation and the depth bias.
        return b.extent(.{ m.m0, m.m4, m.m8 }, m.m12, pad, true) < 0.899 and
            b.extent(.{ m.m1, m.m5, m.m9 }, m.m13, pad, true) < 0.899 and
            b.extent(.{ m.m2, m.m6, m.m10 }, m.m14, pad, true) < 0.999;
    }
};

pub fn staticOnly(bounds: anytype, light: anytype, dynamic: anytype, moving: bool, static_pad: f32, dynamic_pad: f32) bool {
    const lo = V{ bounds.min.x, bounds.min.y, bounds.min.z };
    const hi = V{ bounds.max.x, bounds.max.y, bounds.max.z };
    const half: V = @splat(0.5);
    const box = Box{ .center = (lo + hi) * half, .half = (hi - lo) * half };
    return (!moving or box.outside(dynamic, dynamic_pad)) and box.inside(light, static_pad);
}

test "a box crossing either shadow border keeps full sampling" {
    const expect = @import("std").testing.expect;
    const Matrix = struct {
        m0: f32 = 1,
        m4: f32 = 0,
        m8: f32 = 0,
        m12: f32 = 0,
        m1: f32 = 0,
        m5: f32 = 1,
        m9: f32 = 0,
        m13: f32 = 0,
        m2: f32 = 0,
        m6: f32 = 0,
        m10: f32 = 1,
        m14: f32 = 0,
    };
    const m: Matrix = .{};
    const box = .{ .min = .{ .x = -0.25, .y = -0.5, .z = -0.4 }, .max = .{ .x = 0.25, .y = 0.5, .z = 0.4 } };
    try expect(!staticOnly(box, m, m, true, 0.01, 0.01));
    try expect(staticOnly(box, m, m, false, 0.01, 0.01));
    var dyn = m;
    dyn.m12 = 1.26;
    try expect(!staticOnly(box, m, dyn, true, 0.01, 0.02));
    dyn.m12 = -1.3;
    try expect(staticOnly(box, m, dyn, true, 0.01, 0.02));
    var light = m;
    light.m13 = 0.39;
    try expect(!staticOnly(box, light, dyn, true, 0.02, 0.02));
    light = m;
    light.m14 = 0.59;
    try expect(!staticOnly(box, light, dyn, true, 0.02, 0.02));
}
