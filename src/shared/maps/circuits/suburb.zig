// Surface finishes sampled while the Suburb circuit's static meshes are built.
const api = @import("../api.zig");
const t = api.terrain;

pub fn light(base: api.Palette) api.Palette {
    var p = base;
    p.sun_light = .{ 0.86, 0.77, 0.67 };
    p.sky_fill = .{ 0.64, 0.69, 0.75 };
    p.ground_fill = .{ 0.61, 0.59, 0.53 };
    p.fog_color = .{ 0.81, 0.84, 0.85 };
    p.zenith = .{ 0.19, 0.40, 0.64 };
    return p;
}

pub fn pavement(x: f32, z: f32, across: f32) api.Rgb {
    const fresh = 1 - t.smooth(-117, -82, z);
    const east = t.smooth(72, 132, x);
    const seal = api.mix3(.{ 90, 92, 89 }, .{ 70, 77, 80 }, fresh);
    const clay = api.mix3(seal, .{ 100, 89, 83 }, east * 0.56);
    const repairs = t.fbm(x * 0.052, z * 0.065);
    return api.shade(clay, 0.86 + repairs * 0.24 + t.smooth(0.48, 1, @abs(across)) * 0.11);
}

pub fn rail(segment: usize) api.Rgb {
    // Shop avenue powder-coated teal, residential galvanized beams, ochre park timber.
    if (segment < 78 or segment >= 452) return .{ 79, 125, 123 };
    if (segment < 190) return .{ 154, 158, 151 };
    if (segment < 344) return .{ 133, 103, 74 };
    return .{ 98, 116, 106 };
}

pub fn shoulder(segment: usize, taper: bool) api.Rgb {
    if (taper) return if (segment % 4 < 2) .{ 165, 79, 57 } else .{ 203, 191, 160 };
    if (segment < 78 or segment >= 452) return .{ 138, 139, 132 };
    if (segment < 190) return .{ 143, 126, 115 };
    if (segment < 344) return .{ 160, 151, 126 };
    return .{ 126, 129, 110 };
}

pub fn verge(x: f32, z: f32, distance: f32, patch: f32, surface: [3]f32) [3]f32 {
    // Broad hedged allotments and their gravel paths follow the southern return.
    const gardens = t.smooth(35, 96, z) * t.smooth(4, 16, distance);
    const row = @abs(@mod(x * 0.84 + z * 0.33, 16) - 8);
    const cross = @abs(@mod(z * 0.84 - x * 0.33, 43) - 21.5);
    const path = 1 - t.smooth(0.8, 3.1, @min(row, cross));
    const bed = api.mix3(.{ 81, 107, 73 }, .{ 140, 149, 91 }, t.smooth(0.23, 0.76, patch));
    const orchard = api.mix3(bed, .{ 166, 151, 116 }, path * 0.86);
    return api.mix3(surface, orchard, gardens);
}
