const std = @import("std");
const shared = @import("shared");

const weapons = shared.weapons;
const Vec3 = shared.math.Vec3;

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
    held: bool = false,
};

const Entry = struct { weapon: []const u8, style: Style };

const table = [_]Entry{
    .{ .weapon = "Prism", .style = .{ .edge = .{ 255, 104, 22 }, .width = 0.05, .life = 0.16, .held = true } },
    .{ .weapon = "Needle", .style = .{ .edge = .{ 255, 158, 24 }, .width = 0.03, .life = 0.13, .flash = 0.6, .mark = 0.6, .held = true } },
    .{ .weapon = "Coil", .style = .{ .shape = .slug, .edge = .{ 84, 255, 120 }, .width = 0.06, .life = 0.55, .flash = 1, .mark = 1.4 } },
    .{ .weapon = "Quartet", .style = .{ .shape = .pulse, .edge = .{ 74, 255, 112 }, .width = 0.07, .life = 0.13, .flash = 1, .mark = 1.1 } },
    .{ .weapon = "Redline", .style = .{ .shape = .pulse, .edge = .{ 255, 38, 30 }, .width = 0.055, .life = 0.12 } },
    .{ .weapon = "Lancet", .style = .{ .edge = .{ 50, 255, 170 }, .width = 0.06, .life = 0.42, .flash = 0.95, .mark = 1.2 } },
    .{ .weapon = "Twinrail", .style = .{ .edge = .{ 255, 176, 40 }, .width = 0.045, .life = 0.13, .apart = 0.15, .mark = 0.8, .held = true } },
    .{ .weapon = "Spark", .style = .{ .shape = .pulse, .edge = .{ 120, 255, 70 }, .width = 0.06, .life = 0.13 } },
    .{ .weapon = "Scorch", .style = .{ .shape = .heat, .edge = .{ 255, 96, 20 }, .width = 0.1, .life = 0.16, .flash = 0.8, .mark = 0.8, .held = true } },
    .{ .weapon = "Murmur", .style = .{ .shape = .pulse, .edge = .{ 255, 44, 40 }, .width = 0.03, .life = 0.08, .flash = 0.35, .mark = 0.6 } },
    .{ .weapon = "Zenith", .style = .{ .edge = .{ 255, 40, 36 }, .width = 0.075, .life = 0.62, .flash = 1.1, .mark = 1.5 } },
    .{ .weapon = "Harrow", .style = .{ .edge = .{ 60, 240, 255 }, .width = 0.06, .life = 0.5, .flash = 1, .mark = 1.3 } },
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

const bolt_speed: f32 = 180;
const bolt_longest: f32 = 0.2;
pub const bolt_fade: f32 = 0.09;

pub fn travel(len: f32) f32 {
    return @min(bolt_longest, len / bolt_speed);
}

pub fn shotLife(weapon: u8, plain: f32, len: f32) f32 {
    const style = of(weapon) orelse return plain;

    return if (style.shape == .pulse) travel(len) + bolt_fade else style.life;
}

pub const blast_life: f32 = 1.5;
pub const coil_cool: f32 = 0.62;

pub fn delay(weapon: u8, len: f32) f32 {
    const style = of(weapon) orelse return 0;

    return if (style.shape == .pulse) travel(len) else 0;
}

pub const mark_life: f32 = 2.6;

pub fn markLife(weapon: u8, plain: f32, len: f32) f32 {
    const style = of(weapon) orelse return plain;

    return if (style.shape == .pulse) mark_life + travel(len) else mark_life;
}

pub const Stream = struct {
    gun: u8 = bullet,
    level: f32 = 0,
    since: f32 = 10,
    x: f32 = 0,
    y: f32 = 0,
    aim_x: f32 = 0,
    aim_y: f32 = 0,
    to: Vec3 = .{},

    pub fn shot(s: *Stream, gun: u8, x: f32, y: f32) void {
        if (s.gun != gun or s.level < 0.05) {
            s.x = x;
            s.y = y;
        }

        s.gun = gun;
        s.since = 0;
        s.aim_x = x;
        s.aim_y = y;
    }

    pub fn update(s: *Stream, gun: u8, interval: f32, dt: f32) void {
        s.since += dt;

        if (gun != s.gun) s.level = 0;

        const on = s.since < interval * 1.5 + 0.02;
        const rate: f32 = if (on) 26 else 13;
        const goal: f32 = if (on) 1 else 0;
        const drift = 1 - @exp(-dt * 16);

        s.level += (goal - s.level) * (1 - @exp(-dt * rate));
        s.x += (s.aim_x - s.x) * drift;
        s.y += (s.aim_y - s.y) * drift;

        if (!on and s.level < 0.01) s.level = 0;
    }

    pub fn streaming(s: Stream, gun: u8) bool {
        const style = of(gun) orelse return false;

        return style.held and s.gun == gun and s.level > 0;
    }

    pub fn glow(s: Stream, gun: u8) f32 {
        const style = of(gun) orelse return 0;

        if (s.gun != gun) return 0;

        const pop = @exp(-s.since * 16);

        if (style.shape == .slug) return if (s.since < coil_cool) @max(pop, 0.02) else 0;

        return if (style.held) @max(s.level * 0.8, 0.45 * pop) else if (s.since < 0.4) pop else 0;
    }
};

test "a held beam rises, holds between shots and fades without a step" {
    const gun = comptime weapons.indexOf("Prism");
    var s: Stream = .{};
    var last: f32 = 0;
    var widest: f32 = 0;

    for (0..90) |i| {
        if (i < 45 and i % 6 == 0) s.shot(gun, 0, 0);

        s.update(gun, 0.1, 1.0 / 60.0);
        widest = @max(widest, @abs(s.level - last));
        last = s.level;

        if (i == 40) try std.testing.expect(s.level > 0.98);
    }

    try std.testing.expect(widest < 0.4);
    try std.testing.expectEqual(@as(f32, 0), s.level);
}
