// Map dressing is surveyed to the nearest centimetre. Check both axes so
// adjoining props and the rest of a seeded cluster keep their own slots.
pub fn has(x: f32, z: f32, sites: []const [2]f32) bool {
    for (sites) |p| {
        if (@abs(x - p[0]) <= 0.0051 and @abs(z - p[1]) <= 0.0051) return true;
    }

    return false;
}
