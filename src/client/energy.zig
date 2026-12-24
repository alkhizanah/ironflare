const std = @import("std");
const shared = @import("shared");

const weapons = shared.weapons;

pub const Shape = enum { beam, pulse, heat, slug };

pub const Style = struct {
    shape: Shape = .beam,
    edge: [3]f32,
    core: [3]f32 = .{ 255, 252, 244 },
    width: f32 = 0.05,
    life: f32 = 0.12,
    apart: f32 = 0,
    flash: f32 = 1,
    mark: f32 = 1,
};

const Entry = struct { weapon: []const u8, style: Style };

const table = [_]Entry{
    .{ .weapon = "Prism", .style = .{ .edge = .{ 255, 104, 22 }, .width = 0.05, .life = 0.11 } },
    .{ .weapon = "Needle", .style = .{ .edge = .{ 255, 158, 24 }, .width = 0.026, .life = 0.08, .flash = 0.6, .mark = 0.6 } },
    .{ .weapon = "Coil", .style = .{ .shape = .slug, .edge = .{ 84, 255, 120 }, .width = 0.06, .life = 0.34, .flash = 1, .mark = 1.4 } },
    .{ .weapon = "Quartet", .style = .{ .shape = .pulse, .edge = .{ 74, 255, 112 }, .width = 0.07, .life = 0.13, .flash = 1, .mark = 1.1 } },
    .{ .weapon = "Redline", .style = .{ .shape = .pulse, .edge = .{ 255, 38, 30 }, .width = 0.055, .life = 0.12 } },
    .{ .weapon = "Lancet", .style = .{ .edge = .{ 50, 255, 170 }, .width = 0.06, .life = 0.24, .flash = 0.95, .mark = 1.2 } },
    .{ .weapon = "Twinrail", .style = .{ .edge = .{ 255, 176, 40 }, .width = 0.045, .life = 0.09, .apart = 0.09, .mark = 0.8 } },
    .{ .weapon = "Spark", .style = .{ .shape = .pulse, .edge = .{ 120, 255, 70 }, .width = 0.06, .life = 0.13 } },
    .{ .weapon = "Scorch", .style = .{ .shape = .heat, .edge = .{ 255, 96, 20 }, .width = 0.1, .life = 0.1, .flash = 0.8, .mark = 0.8 } },
    .{ .weapon = "Murmur", .style = .{ .shape = .pulse, .edge = .{ 255, 44, 40 }, .width = 0.03, .life = 0.08, .flash = 0.35, .mark = 0.6 } },
    .{ .weapon = "Zenith", .style = .{ .edge = .{ 255, 40, 36 }, .width = 0.075, .life = 0.34, .flash = 1.1, .mark = 1.5 } },
    .{ .weapon = "Bulwark", .style = .{ .shape = .pulse, .edge = .{ 255, 52, 34 }, .width = 0.06, .life = 0.13 } },
    .{ .weapon = "Harrow", .style = .{ .edge = .{ 60, 240, 255 }, .width = 0.06, .life = 0.28, .flash = 1, .mark = 1.3 } },
};

const styles: [weapons.count]?Style = blk: {
    @setEvalBranchQuota(20000);

    var out: [weapons.count]?Style = @splat(null);

    for (table) |entry| out[weapons.indexOf(entry.weapon)] = entry.style;

    break :blk out;
};

pub const bullet: u8 = 255;

pub fn of(weapon: u8) ?Style {
    return if (weapon < styles.len) styles[weapon] else null;
}

pub fn shotLife(weapon: u8, plain: f32) f32 {
    return if (of(weapon)) |style| style.life else plain;
}

pub const mark_life: f32 = 2.6;

pub fn markLife(weapon: u8, plain: f32) f32 {
    return if (of(weapon) != null) mark_life else plain;
}
