const api = @import("api.zig");
const t = api.terrain;

fn fade(lo: f32, hi: f32, value: f32) f32 {
    return 1 - t.smooth(lo, hi, value);
}

// Campus maintenance grades the two yards into concrete aprons. Outside them,
// runoff follows the gravel verge into planted swales along the test loop.
pub fn ground(x: f32, z: f32, distance: f32) api.Rgb {
    const variation = t.fbm(x * 0.046 + 19, z * 0.049);
    const grain = t.fbm(x * 0.23, z * 0.26 - 11);
    const meadow = api.mix3(.{ 112, 130, 84 }, .{ 151, 153, 99 }, variation);
    const swale = fade(1.5, 6.5, @abs(distance - 10 - variation * 5));
    const lawn = api.mix3(meadow, .{ 81, 112, 87 }, swale * 0.88);
    const court = @min(@max(@abs(x - 2) / 72, @abs(z + 125) / 32), @max(@abs(x - 152) / 33, @abs(z - 32) / 62));
    const concrete = api.mix3(.{ 153, 157, 149 }, .{ 183, 180, 161 }, variation);
    const joint = @min(@abs(@mod(x + 6, 15) - 7.5), @abs(@mod(z + 4, 12) - 6));
    const slab = api.mix3(concrete, .{ 111, 124, 122 }, fade(0.3, 1.9, joint) * 0.50);
    const yard = api.mix3(lawn, slab, fade(0.92, 1.05, court));
    const ballast = api.mix3(.{ 119, 126, 122 }, .{ 155, 153, 136 }, grain);
    return api.shade(api.mix3(yard, ballast, fade(2, 5, distance)), 0.90 + grain * 0.19);
}

pub fn paving(x: f32, z: f32, across: f32, width: f32, wear: f32) api.Rgb {
    // Adjacent wheel-path strips share the same endpoint colours.
    const edge = t.smooth(0.43, 1, @abs(across) / width);
    const service = fade(0.83, 1.03, @max(@abs(x - 150) / 30, @abs(z - 32) / 55));
    const binder = api.mix3(.{ 73, 81, 83 }, .{ 86, 83, 76 }, service);
    return api.shade(api.mix3(binder, .{ 111, 114, 109 }, edge * 0.68), 0.89 + wear * 0.23);
}

pub fn yardBarrier(i: usize) api.Rgb {
    return if (i % 12 == 0) .{ 205, 155, 65 } else if (i % 12 < 4) .{ 44, 100, 105 } else .{ 171, 177, 163 };
}
