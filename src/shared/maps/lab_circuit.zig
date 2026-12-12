const api = @import("api.zig");
const t = api.terrain;

fn fade(lo: f32, hi: f32, value: f32) f32 {
    return 1 - t.smooth(lo, hi, value);
}

pub fn ground(x: f32, z: f32, distance: f32, height: f32, grade: f32) api.Rgb {
    const patch = t.fbm(x * 0.046 + 19, z * 0.049);
    const grain = t.fbm(x * 0.23, z * 0.26 - 11);
    const fleck = t.fbm(x * 0.71 - 4, z * 0.67 + 9);
    const meadow = api.mix3(.{ 96, 121, 70 }, .{ 138, 142, 86 }, t.smooth(0.3, 0.75, patch + (grain - 0.5) * 0.4));
    const stripe = t.smooth(0.35, 0.65, @abs(@mod(x * 0.6 + z * 0.8, 9) - 4.5) / 4.5);
    const mown = api.mix3(.{ 92, 128, 74 }, .{ 108, 141, 82 }, stripe);
    const tended = (1 - t.smooth(34, 70, distance)) * (1 - t.smooth(0.12, 0.25, grade)) * (1 - t.smooth(14, 20, height));
    const lawn = api.mix3(meadow, mown, tended * 0.85);
    const dry = api.mix3(lawn, .{ 146, 136, 92 }, t.smooth(16, 34, height) * (0.45 + 0.4 * patch));
    const scrub = api.mix3(.{ 78, 98, 58 }, .{ 112, 116, 72 }, t.smooth(0.3, 0.7, patch + (fleck - 0.5) * 0.5));
    const earth = api.mix3(.{ 124, 106, 82 }, .{ 108, 100, 88 }, grain);
    const rock = api.mix3(.{ 116, 112, 102 }, .{ 152, 146, 132 }, t.smooth(0.3, 0.7, fleck));
    const outcrop = t.smooth(0.78, 1.1, grade + (fleck - 0.5) * 0.5 + (patch - 0.5) * 0.3);
    const bank = api.mix3(api.mix3(scrub, earth, t.smooth(0.5, 0.75, grain + (patch - 0.5) * 0.6) * 0.75), rock, outcrop);
    const hill = api.mix3(dry, bank, t.smooth(0.22, 0.45, grade + (grain - 0.5) * 0.22));
    const riprap = api.mix3(.{ 104, 104, 98 }, .{ 158, 154, 142 }, t.smooth(0.25, 0.75, fleck));
    const damp = api.mix3(.{ 96, 92, 74 }, riprap, t.smooth(4.6, 3.7, height));
    const shore = api.mix3(hill, damp, t.smooth(5.2, 4.2, height) * t.smooth(4, 7, distance));
    const ballast = api.mix3(.{ 112, 114, 108 }, .{ 150, 146, 130 }, grain);
    const verge = api.mix3(ballast, shore, t.smooth(1.2, 3.5 + patch * 2, distance));
    return api.shade(verge, 0.9 + grain * 0.14 + (fleck - 0.5) * 0.06);
}

pub fn paving(x: f32, z: f32, across: f32, width: f32, wear: f32) api.Rgb {
    // Adjacent wheel-path strips share the same endpoint colours.
    const edge = t.smooth(0.43, 1, @abs(across) / width);
    const service = fade(0.83, 1.03, @max(@abs(x - 150) / 30, @abs(z - 32) / 55));
    const binder = api.mix3(.{ 73, 81, 83 }, .{ 86, 83, 76 }, service);
    return api.shade(api.mix3(binder, .{ 111, 114, 109 }, edge * 0.68), 0.89 + wear * 0.23);
}

