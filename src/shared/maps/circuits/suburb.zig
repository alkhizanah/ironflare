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

pub fn rail(zone: api.Zone) api.Rgb {
    return switch (zone) {
        .town, .yard => .{ 178, 182, 176 },
        else => .{ 148, 153, 149 },
    };
}

pub fn railLayer(zone: api.Zone) u8 {
    return switch (zone) {
        .town, .yard => 15,
        else => 3,
    };
}

pub fn shoulder(zone: api.Zone, taper: bool) api.Rgb {
    if (taper) return .{ 165, 79, 57 };
    return switch (zone) {
        .town => .{ 132, 131, 125 },
        .yard => .{ 108, 106, 100 },
        else => .{ 80, 78, 74 },
    };
}

pub fn ground(distance: f32, height: f32, grade: f32, patch: f32, grain: f32, contours: f32, gravel: [3]f32) api.Rgb {
    const town = 1 - t.smooth(9.5, 13, height + (patch - 0.5) * 3);
    const meadow = api.mix3(.{ 118, 136, 84 }, .{ 82, 108, 66 }, t.smooth(0.3, 0.72, contours + (patch - 0.5) * 0.5));
    const litter = api.mix3(meadow, .{ 98, 90, 66 }, t.smooth(0.5, 0.78, grain + (contours - 0.5) * 0.4) * 0.55);
    const earth = api.mix3(.{ 128, 112, 86 }, .{ 104, 100, 92 }, t.smooth(0.3, 0.7, grain));
    const scrub = api.mix3(.{ 74, 96, 58 }, .{ 96, 112, 70 }, t.smooth(0.35, 0.65, patch));
    const steep = api.mix3(scrub, earth, t.smooth(0.42, 0.72, grain + (contours - 0.5) * 0.5) * 0.7);
    const hill = api.mix3(litter, steep, t.smooth(0.3, 0.75, grade + (grain - 0.5) * 0.2));
    const canopy = t.smooth(14, 22, height) * t.smooth(14, 36, distance) * t.smooth(0.3, 0.6, contours + (patch - 0.5) * 0.6);
    const wooded = api.mix3(hill, .{ 62, 84, 52 }, canopy * 0.75);
    const slab = api.mix3(.{ 158, 155, 147 }, .{ 130, 129, 124 }, t.smooth(0.35, 0.7, grain));
    const lot = api.mix3(.{ 114, 112, 106 }, .{ 122, 132, 92 }, t.smooth(0.45, 0.75, patch) * 0.8);
    const street = api.mix3(slab, lot, t.smooth(7, 13, distance + (patch - 0.5) * 4));
    const urban = api.mix3(street, hill, t.smooth(0.18, 0.4, grade));
    const cover = api.mix3(wooded, urban, town);
    const kerb = api.mix3(gravel, cover, t.smooth(1, 2.5, distance));
    return api.shade(kerb, 0.9 + patch * 0.12 + grain * 0.06);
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
