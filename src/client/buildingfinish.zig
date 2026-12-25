const std = @import("std");
const shared = @import("shared");

pub const Finish = struct {
    /// A four-column UV sheet. Zero selects the left half of the Forest atlas.
    /// Negative values select material-library layers (-1) or shop panels (-2).
    rows: f32,
    surfaces: u32,
    /// Glazing cell on the 1024px sheets with 192px rows. The instance
    /// shader decodes -(3 + cell), preserving the existing -1/-2 tags.
    pane: ?u5 = null,
    climber: bool = false,
    plaster: bool = false,
    sage: Sage = .none,
};

pub const Sage = enum { none, whole, panel, tower };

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
        return .{ .rows = 1024.0 / 192.0, .pane = 13, .surfaces = mask(&.{ 0, 2, 4, 5, 6, 7 }) };
    if (eq(u8, kit, "alpine") and listed(name, "aframe barn base cabin chalet logcabin lookout patrol refuge starthut top washhouse"))
        return .{ .rows = 1024.0 / 192.0, .pane = 11, .surfaces = mask(&.{ 0, 2, 3, 4, 5, 6, 7, 15, 16, 17, 18, 19, 20, 21, 22, 23 }) };
    if (eq(u8, kit, "forest") and listed(name, "aframe hiproof kiosk leanto logcabin lookout outhouse porch ranger washhouse woodshed"))
        return .{ .rows = if (atlas_width >= 1024) 0 else 4, .surfaces = mask(&.{ 0, 1, 2, 3, 4, 5, 6, 7, 15 }) };
    if (eq(u8, kit, "islands") and (std.mem.startsWith(u8, name, "cube") or listed(name, "dome1 dome2 arch boathouse cave1 windmill taverna kafe")))
        return .{ .rows = 2.5, .surfaces = mask(&.{ 1, 2, 3, 4, 5 }), .climber = eq(u8, name, "cube1p") };
    // The corner shop shares its upper plaster chart with the blind.
    // Tint this painted assembly with the rest of that building's trim.
    if (eq(u8, kit, "japan") and eq(u8, name, "corner"))
        return .{ .rows = -1, .surfaces = mask(&.{ 1, 2, 3, 5, 9, 11, 13, 16, 17, 19, 21 }), .plaster = true, .sage = .panel };
    if (eq(u8, kit, "japan") and listed(name, "apartment barhut konbini parlour shed shop2 shop3 toolshed tower wide"))
        return .{ .rows = -1, .surfaces = mask(&.{ 1, 2, 3, 5, 11, 13, 16, 17, 19, 21 }), .sage = if (eq(u8, name, "shop3")) .panel else if (listed(name, "shop2 wide")) .whole else if (eq(u8, name, "tower")) .tower else .none };
    if (eq(u8, kit, "japan") and eq(u8, name, "greenhouse"))
        return .{ .rows = -1, .surfaces = mask(&.{21}) };
    if (eq(u8, kit, "construction") and listed(name, "core frame framebay silo tower tower2 vault"))
        return .{ .rows = -1, .surfaces = mask(&.{ 1, 3, 4, 5, 11, 13, 16, 17, 19 }) };
    return null;
}

pub fn sage(kind: Sage, x: f32, z: f32) u32 {
    if (kind == .none) return 0;

    const at = [2]i32{ @intFromFloat(@round(x * 8)), @intFromFloat(@round(z * 8)) };
    const share: u64 = if (kind == .tower) 10 else 7;
    if (std.hash.Wyhash.hash(7, std.mem.asBytes(&at)) % share != 0 and !pictured(x, z)) return 0;

    return if (kind == .panel) mask(&.{23}) else mask(&.{22});
}

fn pictured(x: f32, z: f32) bool {
    for (sage_views) |p| {
        if (@abs(x - p[0]) < 1 and @abs(z - p[1]) < 1) return true;
    }

    return false;
}

const sage_views = [_][2]f32{ .{ 85, 34 } };

const shop_lot = 4.0;

pub fn shop(x: f32, z: f32) u3 {
    const column: i32 = @intFromFloat(@round(x / shop_lot));
    const row: i32 = @intFromFloat(@round(z / shop_lot));

    return @intCast(@mod(2 * column + 3 * row + 3, 8));
}

pub fn plaster(x: f32, z: f32) f32 {
    const white = (z > 30) == (x > 0) or z < -40;

    return if (white) -0.04 else 0.11;
}

/// Translation alone identifies a placement across load order, visibility and LOD changes.
pub fn pigment(x: f32, z: f32) f32 {
    const at = [2]i32{ @intFromFloat(@round(x * 8)), @intFromFloat(@round(z * 8)) };
    const bucket = std.hash.Wyhash.hash(0, std.mem.asBytes(&at)) % 8;
    const reach: f32 = switch (shared.terrain.current) {
        .japan => 0.2,
        .islands => 0.35,
        else => 1,
    };

    return ([_]f32{ -0.17, -0.12, -0.08, -0.04, 0.04, 0.08, 0.12, 0.17 })[bucket] * reach;
}
