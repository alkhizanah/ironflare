// The shadow projections are orthographic. The interval of each clip-space
// coordinate over a world-space box is its center plus/minus its support
// radius along the corresponding matrix row.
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

fn worldBox(min: anytype, max: anytype) Box {
    const lo = V{ min.x, min.y, min.z };
    const hi = V{ max.x, max.y, max.z };
    const half: V = @splat(0.5);
    return .{ .center = (lo + hi) * half, .half = (hi - lo) * half };
}

// Reject only beyond the sides of the actual light projection. A caster
// outside the camera frustum can still project onto a visible surface.
pub fn outside(min: anytype, max: anytype, light: anytype, pad: f32) bool {
    return worldBox(min, max).outside(light, pad);
}

pub fn staticOnly(bounds: anytype, light: anytype, dynamic: anytype, moving: bool, static_pad: f32, dynamic_pad: f32) bool {
    const box = worldBox(bounds.min, bounds.max);
    return (!moving or box.outside(dynamic, dynamic_pad)) and box.inside(light, static_pad);
}

const TestProjection = struct {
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

test "a box crossing either shadow border keeps full sampling" {
    const expect = @import("std").testing.expect;
    const m: TestProjection = .{};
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

test "static casters keep tilted, padded and grazing bounds" {
    const expect = @import("std").testing.expect;
    const Point = struct { x: f32, y: f32, z: f32 };
    const lo = Point{ .x = -1, .y = -2, .z = -1 };
    const hi = Point{ .x = 1, .y = 2, .z = 1 };
    var light = TestProjection{ .m0 = 0.25, .m8 = -0.25, .m12 = 1.5, .m5 = 0.25 };
    try expect(!outside(lo, hi, light, 0));
    light.m12 = 1.6;
    try expect(outside(lo, hi, light, 0));
    try expect(!outside(lo, hi, light, 0.25));
    light.m12 = 0;
    light.m13 = -1.7;
    try expect(outside(lo, hi, light, 0));
    try expect(!outside(lo, hi, light, 1));
}
