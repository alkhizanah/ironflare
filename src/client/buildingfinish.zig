const std = @import("std");

pub const Finish = struct {
    /// A four-column UV sheet. Zero selects the left half of the Forest atlas.
    /// Negative values select material-library layers (-1) or shop panels (-2).
    rows: f32,
    surfaces: u32,
};

fn mask(comptime tiles: []const u5) u32 {
    var bits: u32 = 0;
    for (tiles) |tile| bits |= @as(u32, 1) << tile;
    return bits;
}

fn listed(name: []const u8, comptime names: []const u8) bool {
    var it = std.mem.tokenizeScalar(u8, names, ' ');
    while (it.next()) |candidate| {
        if (std.mem.eql(u8, name, candidate)) return true;
    }
    return false;
}

/// Atlas cells follow the kit bakers. Leave glass, lamps, signal paint and foliage out.
pub fn forFile(file: []const u8, atlas_width: c_int) ?Finish {
    const path = std.mem.indexOfScalar(u8, file, '/') orelse return null;
    const kit = file[0..path];
    const name = std.fs.path.stem(file[path + 1 ..]);
    const eq = std.mem.eql;
    if (eq(u8, kit, "frontier") and std.mem.startsWith(u8, name, "house_") and !eq(u8, name, "house_6"))
        return .{ .rows = 1024.0 / 192.0, .surfaces = mask(&.{ 0, 2, 4, 5, 6, 7 }) };
    if (eq(u8, kit, "alpine") and listed(name, "aframe barn base cabin chalet logcabin lookout patrol refuge starthut top washhouse"))
        return .{ .rows = 1024.0 / 192.0, .surfaces = mask(&.{ 0, 2, 3, 4, 5, 6, 7, 15, 16, 17, 18, 19, 20, 21, 22, 23 }) };
    if (eq(u8, kit, "coast") and listed(name, "arcade bandstand boatshed corner cubicles hmhut hotel hut kiosk shed shelter stall tavern terrace_a terrace_b terrace_c terrace_d toilets tower"))
        return .{ .rows = 4, .surfaces = mask(&.{ 0, 1, 2, 3, 4, 5, 6, 7 }) };
    if (eq(u8, kit, "forest") and listed(name, "aframe hiproof kiosk leanto logcabin lookout outhouse porch ranger washhouse woodshed"))
        return .{ .rows = if (atlas_width == 1024) 0 else 4, .surfaces = mask(&.{ 0, 1, 2, 3, 4, 5, 6, 7, 15 }) };
    if (eq(u8, kit, "islands") and (std.mem.startsWith(u8, name, "cube") or listed(name, "dome1 dome2 arch boathouse cave1 windmill taverna kafe")))
        return .{ .rows = 2.5, .surfaces = mask(&.{ 1, 2, 3, 4, 5 }) };
    if (eq(u8, kit, "lab") and (std.mem.startsWith(u8, name, "lab_") or listed(name, "ctower otower gmod dome glass")))
        return .{ .rows = 4, .surfaces = mask(&.{ 0, 1, 5, 6, 14 }) };
    if (eq(u8, kit, "night_market")) {
        if (listed(name, "arcade market relay kiosk")) return .{ .rows = 4, .surfaces = mask(&.{ 0, 1, 4, 5 }) };
        if (listed(name, "retail exchange")) return .{ .rows = -2, .surfaces = mask(&.{0}) };
    }
    if ((eq(u8, kit, "japan") and listed(name, "apartment barhut corner konbini parlour shed shop2 shop3 toolshed tower wide")) or
        (eq(u8, kit, "construction") and listed(name, "core frame framebay silo tower tower2 vault")) or
        (eq(u8, kit, "racing") and listed(name, "camtower canopy corner diner garage gifts motel ranch repair rooms shops stand ticket tower")))
        return .{ .rows = -1, .surfaces = mask(&.{ 1, 3, 4, 5, 11, 13, 16, 17, 19 }) };
    return null;
}

/// Translation alone identifies a placement across load order, visibility and LOD changes.
pub fn pigment(x: f32, z: f32) f32 {
    const at = [2]i32{ @intFromFloat(@round(x * 8)), @intFromFloat(@round(z * 8)) };
    const bucket = std.hash.Wyhash.hash(0, std.mem.asBytes(&at)) % 8;
    return ([_]f32{ -0.17, -0.12, -0.08, -0.04, 0.04, 0.08, 0.12, 0.17 })[bucket];
}
