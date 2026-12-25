const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const slant = @import("slant.zig");
const profile = @import("profile.zig");
const net = @import("net.zig");
const menustage = @import("menustage.zig");
const settings = @import("settings.zig");
const portrait = @import("portrait.zig");

const Paint = slant.Paint;
const Point = slant.Point;
const fade = theme.fade;
const ink = rgb(0x111114);
const panel_dark = rgb(0x19191c);
const glass = rgb(0x202023);
const raised = rgb(0x252528);
const cream = rgb(0xf5f5f6);
const muted = rgb(0xb6b6bc);
const steel = rgb(0x68686e);
const silver = rgb(0xb5b5bc);
const shine = rgb(0xf0f0f3);
const play_face = rgb(0xf3bd5b);
const play_lip = rgb(0xf9d27c);
const play_glow = rgb(0xffc46c);
const play_glint = rgb(0xffefc1);
const gold = rgb(0xffc44d);

fn rgb(hex: u24) rl.Color {
    return .{ .r = @truncate(hex >> 16), .g = @truncate(hex >> 8), .b = @truncate(hex), .a = 255 };
}

fn pt(x: f32, y: f32) Point {
    return .{ .x = x, .y = y };
}

pub const Choice = enum { play, offline, battle, drone, jet, racing, tennis, garage, leaderboard, store, settings, coins, profile, loadout };

pub fn step(sel: Choice, dx: i32, dy: i32) Choice {
    if (dy != 0) {
        return switch (sel) {
            .leaderboard, .store => if (dy < 0) .profile else .play,
            .settings, .coins => if (dy < 0) .profile else .battle,
            .play => if (dy > 0) .profile else .loadout,
            .offline => if (dy > 0) .profile else .store,
            .battle => if (dy > 0) .drone else .settings,
            .drone => if (dy > 0) .jet else .battle,
            .jet => if (dy > 0) .racing else .drone,
            .racing => if (dy > 0) .tennis else .jet,
            .tennis => if (dy > 0) .garage else .racing,
            .garage => if (dy > 0) .loadout else .tennis,
            .loadout => if (dy > 0) .play else .garage,
            .profile => if (dy > 0) .loadout else .leaderboard,
        };
    }
    if (dx == 0) return sel;

    return switch (sel) {
        .play => if (dx < 0) .offline else .play,
        .offline => if (dx < 0) .profile else .play,
        .battle, .drone, .jet, .racing, .tennis, .garage, .loadout => if (dx < 0) .leaderboard else sel,
        .profile => if (dx < 0) .profile else .offline,
        .leaderboard => if (dx < 0) .profile else .store,
        .store => if (dx < 0) .leaderboard else .settings,
        .settings => if (dx < 0) .store else .coins,
        .coins => if (dx < 0) .settings else .coins,
    };
}

const Layout = struct {
    v: theme.View,
    scale: f32,
    y0: f32,
    footer_offset: f32,
    safe_left: f32,
    safe_right: f32,
    u: f32,
    left: f32,
    right: f32,
    top: f32,
    bottom: f32,
    header_h: f32,
    header_touch_h: f32,

    fn at(l: Layout, r: rl.Rectangle, right: bool) rl.Rectangle {
        const width: f32 = 1024;
        const origin = if (right) l.safe_right - width * l.scale else l.safe_left;
        return .{
            .x = origin + r.x * l.scale,
            .y = l.y0 + r.y * l.scale,
            .width = r.width * l.scale,
            .height = r.height * l.scale,
        };
    }

    fn footerAt(l: Layout, r: rl.Rectangle, right: bool) rl.Rectangle {
        return theme.offset(l.at(r, right), 0, l.footer_offset);
    }
};

fn layout() Layout {
    const v = theme.screenView();
    const inset = theme.safeInsets();
    const h = v.h - inset[1] - inset[3];
    const scale = @min(h / 576, (v.w - inset[0] - inset[2]) / 1024);
    const y0 = inset[1] + (h - 576 * scale) / 2;
    const u = 0.72 * scale;
    const bottom = v.h - inset[3] - 16 * u;
    const finger = if (v.touch) 9.2 * v.mm else 0;
    const safe_right = v.w - inset[2];

    return .{
        .v = v,
        .scale = scale,
        .y0 = y0,
        .footer_offset = bottom - (y0 + 541.5 * scale),
        .safe_left = inset[0],
        .safe_right = safe_right,
        .u = u,
        .left = inset[0] + 28.8 * scale,
        .right = safe_right - 14 * scale,
        .top = y0 + 13 * scale,
        .bottom = bottom,
        .header_h = 33 * scale,
        .header_touch_h = @max(33 * scale, finger),
    };
}

pub const Stand = struct {
    feet: Point,
    height: f32,
};

pub fn stand() Stand {
    const l = layout();
    const span = l.right - l.left;

    return .{
        .feet = .{ .x = l.left + span * 0.401, .y = l.v.h * 1.43 },
        .height = l.v.h * 1.38,
    };
}

pub fn plateAnchor(w: f32, h: f32) Point {
    return .{ .x = w * 0.354, .y = h * 0.86 };
}

const Picker = struct {
    sel: *Choice,
    chosen: ?Choice = null,

    fn touch(p: *Picker, choice: Choice, r: rl.Rectangle, v: theme.View) theme.Feel {
        const feel = theme.touched(theme.tag("home", @backingInt(choice)), r, p.sel.* == choice and v.keyed());

        if (feel.click) {
            p.sel.* = choice;
            p.chosen = choice;
        } else if (feel.hot and !v.touch and theme.settled()) {
            p.sel.* = choice;
        }

        return feel;
    }
};

fn footer(l: Layout, play_slot: rl.Rectangle, a: f32) void {
    const u = l.u;
    const w = l.v.w;
    const h = l.v.h;

    const foot = l.bottom + 16 * u;
    const left = l.bottom - 118 * u;
    const right = play_slot.y - 45 * u;
    const center = foot - 39 * u;
    const panel = slant.Path.from(&.{
        pt(-2, left + 54 * u),         pt(32 * u, left),              pt(w * 0.112, left),
        pt(w * 0.128, left + 14 * u),  pt(w * 0.248, left + 14 * u),  pt(w * 0.314, center),
        pt(w * 0.467, center),         pt(w * 0.512, right + 57 * u), pt(w * 0.654, right + 57 * u),
        pt(w * 0.673, right + 35 * u), pt(w * 0.693, right + 35 * u), pt(w * 0.709, right + 17 * u),
        pt(w * 0.903, right + 17 * u), pt(w * 0.916, right),          pt(w + 2, right),
        pt(w + 2, h),                  pt(-2, h),
    });
    const foot_shade = fade(ink, 0.96 * a);
    slant.soft(&.{ pt(0, foot - 57 * u), pt(w, foot - 57 * u), pt(w, h), pt(0, h) }, &.{ fade(ink, 0), fade(ink, 0), foot_shade, foot_shade });

    slant.fill(panel, .{
        .a = pt(w * 0.09, left),
        .b = pt(w * 0.88, foot + 26 * u),
        .from = fade(raised, 0.87 * a),
        .to = fade(ink, 0.92 * a),
    });
    slant.soft(&.{ pt(w * 0.713, right + 19 * u), pt(w * 0.903, right + 19 * u), pt(w * 0.892, right + 30 * u), pt(w * 0.704, right + 30 * u) }, &.{
        fade(silver, 0.13 * a), fade(steel, 0.20 * a), fade(steel, 0), fade(steel, 0),
    });
    slant.soft(&.{ pt(38 * u, left + 2 * u), pt(w * 0.109, left + 2 * u), pt(w * 0.108, left + 10 * u), pt(33 * u, left + 10 * u) }, &.{
        fade(shine, 0.15 * a), fade(silver, 0.26 * a), fade(steel, 0), fade(steel, 0),
    });
    slant.stroke(panel, @max(1, 1.05 * u), Paint.down(right, foot, fade(silver, 0.60 * a), fade(steel, 0.67 * a)));
    for (0..3) |i| {
        const x = w * 0.294 + @as(f32, @floatFromInt(i)) * 15 * u;
        const tick: rl.Rectangle = .{ .x = x, .y = foot - 34 * u, .width = 17 * u, .height = 17 * u };
        slant.fill(slant.slab(tick, 10 * u, 0), Paint.solid(fade(steel, (0.94 - @as(f32, @floatFromInt(i)) * 0.15) * a)));
    }
    for (0..4) |row| for (0..9) |col| {
        const x = w - (7 + @as(f32, @floatFromInt(col)) * 12) * u;
        const y = right + (11 + @as(f32, @floatFromInt(row)) * 12) * u;
        theme.dot(x, y, 0.82 * u, fade(steel, (0.53 - @as(f32, @floatFromInt(col)) * 0.045) * a));
    };
    flare(w * 0.083, left, 53 * u, 5 * u, a, silver, shine);
    flare(w * 0.094, foot, 88 * u, 5.5 * u, a, silver, shine);
    flare(w * 0.925, foot, 79 * u, 5 * u, 0.86 * a, silver, shine);
}

fn cap(font: rl.Font, height: f32) f32 {
    return height / theme.capRatio(font);
}

const wing = [_][2]f32{ .{ 62, 82 }, .{ 374, 82 }, .{ 412, 112 }, .{ 434, 152 }, .{ 444, 240 }, .{ 392, 206 }, .{ 346, 186 }, .{ 332, 170 }, .{ 138, 170 } };
const gem = [_][2]f32{ .{ 481, 50 }, .{ 522, 80 }, .{ 481, 160 }, .{ 441, 80 } };
const chevron = [_][2]f32{ .{ 170, 208 }, .{ 372, 208 }, .{ 481, 320 }, .{ 590, 208 }, .{ 792, 208 }, .{ 698, 310 }, .{ 622, 312 }, .{ 481, 434 }, .{ 340, 312 }, .{ 264, 310 } };

fn emblemPart(outline: []const [2]f32, at: Point, scale: f32, mirror: bool, color: rl.Color) void {
    var path: slant.Path = .{};

    for (outline) |p| path.add(.{
        .x = at.x + (p[0] - 481) * scale * (if (mirror) @as(f32, -1) else 1),
        .y = at.y + (p[1] - 242) * scale,
    });
    slant.fill(path, Paint.solid(color));
}

fn mark(l: Layout, a: f32) void {
    const middle = l.top + l.header_h / 2;
    const spot: Point = .{ .x = l.left + 37 * l.u, .y = middle };
    const scale = 65 * l.u / 838;
    const color = fade(cream, a);

    emblemPart(&wing, spot, scale, false, color);
    emblemPart(&wing, spot, scale, true, color);
    emblemPart(&gem, spot, scale, false, color);
    emblemPart(&chevron, spot, scale, false, color);
    slant.stretched(theme.heavy, "IRONFLARE", l.left + 77 * l.u, middle, 192 * l.u, 24 * l.u, 0.22, color);
}

fn glyphPart(points: []const [2]f32, cx: f32, cy: f32, unit: f32, color: rl.Color) void {
    var shape: slant.Path = .{};
    for (points) |xy| shape.add(pt(cx + xy[0] * unit, cy + xy[1] * unit));
    slant.fill(shape, Paint.solid(color));
}

fn homeIcon(icon: theme.Icon, cx: f32, cy: f32, size: f32, color: rl.Color) void {
    const k = size / 24;
    switch (icon) {
        .blaster => {
            glyphPart(&.{ .{ -12, -7 }, .{ 12, -7 }, .{ 12, -4 }, .{ 9, -3 }, .{ 0, -3 }, .{ -1, -0.5 }, .{ -4, 1 }, .{ -6, 7 }, .{ -10, 7 }, .{ -9, 1 }, .{ -7, -3 }, .{ -12, -4 } }, cx, cy, k, color);
            glyphPart(&.{ .{ -5, -3 }, .{ 2, -3 }, .{ 1, 0 }, .{ -4, 1 }, .{ -4, 0 }, .{ 0, -1 }, .{ 0, -2 }, .{ -5, -2 } }, cx, cy, k, color);
        },
        .star => {
            glyphPart(&.{ .{ -13, -10 }, .{ -8, -10 }, .{ -7, -7 }, .{ 12, -7 }, .{ 9, 2 }, .{ -5, 2 }, .{ -4, 4 }, .{ 9, 4 }, .{ 8, 6 }, .{ -6, 6 }, .{ -10, -8 }, .{ -13, -8 } }, cx, cy, k, color);
            glyphPart(&.{ .{ -6, -5 }, .{ 9, -5 }, .{ 8, 0 }, .{ -5, 0 } }, cx, cy, k, fade(ink, @as(f32, @floatFromInt(color.a)) / 255));
            theme.dot(cx - 3 * k, cy + 9 * k, 1.8 * k, color);
            theme.dot(cx + 7 * k, cy + 9 * k, 1.8 * k, color);
        },
        .flag => {
            glyphPart(&.{ .{ -8, -10 }, .{ -6, -10 }, .{ -10, 11 }, .{ -12, 11 } }, cx, cy, k, color);
            for (0..3) |row| for (0..5) |col| {
                if ((row + col) % 2 != 0) continue;
                const x = @as(f32, @floatFromInt(col)) * 3.55 - 6 - @as(f32, @floatFromInt(row)) * 0.75;
                const y = @as(f32, @floatFromInt(row)) * 3.75 - 10;
                slant.soft(&.{ pt(cx + x * k, cy + y * k), pt(cx + (x + 3.55) * k, cy + y * k), pt(cx + (x + 2.80) * k, cy + (y + 3.75) * k), pt(cx + (x - 0.75) * k, cy + (y + 3.75) * k) }, &@as([4]rl.Color, @splat(color)));
            };
        },
        .car => {
            glyphPart(&.{ .{ -12, -3 }, .{ -10, -4 }, .{ -7, -8 }, .{ 7, -8 }, .{ 10, -4 }, .{ 12, -3 }, .{ 13, 0 }, .{ 13, 8 }, .{ 9, 8 }, .{ 9, 6 }, .{ -9, 6 }, .{ -9, 8 }, .{ -13, 8 }, .{ -13, 0 } }, cx, cy, k, color);
            const dark = fade(ink, @as(f32, @floatFromInt(color.a)) / 255);
            glyphPart(&.{ .{ -8, -2 }, .{ -6, -6.5 }, .{ 6, -6.5 }, .{ 8, -2 } }, cx, cy, k, dark);
            glyphPart(&.{ .{ -6, 3 }, .{ 6, 3 }, .{ 5, 4.5 }, .{ -5, 4.5 } }, cx, cy, k, dark);
            for ([_]f32{ -9, 9 }) |x| theme.dot(cx + x * k, cy + k, 1.45 * k, dark);
        },
        else => theme.icon(icon, cx, cy, size, color),
    }
}

fn headerTouch(l: Layout, r: rl.Rectangle) rl.Rectangle {
    const h = @max(r.height, l.header_touch_h);
    return .{ .x = r.x, .y = @max(0, r.y - (h - r.height) / 2), .width = r.width, .height = h };
}

fn header(l: Layout, p: *Picker, a: f32) void {
    mark(l, a);
    const tabs = [_]struct { action: Choice, icon: theme.Icon, label: [:0]const u8, width: f32 }{
        .{ .action = .leaderboard, .icon = .trophy, .label = "LEADERBOARD", .width = 205 },
        .{ .action = .store, .icon = .star, .label = "STORE", .width = 170 },
        .{ .action = .settings, .icon = .gear, .label = "SETTINGS", .width = 183 },
    };
    const u = l.u;
    const cy = l.top + l.header_h / 2;
    const divider = l.left + 303 * u;
    const start = divider + 38 * u;
    const wallet = l.at(.{ .x = 879, .y = 13, .width = 131, .height = 30 }, true);
    const total = comptime blk: {
        var width: f32 = 0;
        for (tabs) |tab| width += tab.width;
        break :blk width;
    };
    const available = wallet.x - start - 12 * u;
    const nav_u = @min(u, available / total);
    var x = start + (available - total * nav_u) * 0.5;
    const size = cap(theme.bold, 15 * nav_u);
    const icon_w = 23 * nav_u;
    const gap = 10 * nav_u;
    slant.fill(slant.Path.from(&.{
        .{ .x = divider + 8 * u, .y = cy - 14 * u },
        .{ .x = divider + 9 * u, .y = cy - 14 * u },
        .{ .x = divider - 1 * u, .y = cy + 14 * u },
        .{ .x = divider - 2 * u, .y = cy + 14 * u },
    }), Paint.solid(fade(muted, 0.52 * a)));

    for (tabs) |tab| {
        const r: rl.Rectangle = .{ .x = x, .y = l.top, .width = tab.width * nav_u, .height = l.header_h };
        const lit = p.touch(tab.action, headerTouch(l, r), l.v).lit;
        const left = r.x + (r.width - theme.inkWidth(theme.bold, tab.label, size) - icon_w - gap) / 2;
        const tint = theme.mix(muted, cream, 0.78 + lit * 0.22);

        if (lit > 0.02) {
            const panel = theme.grow(r, -u);
            const face = slant.slab(panel, 21 * u, 7 * u);
            const edge_y = panel.y + panel.height - u;
            const light = 0.58 * lit;
            slant.fill(face, Paint.down(panel.y, edge_y, fade(panel_dark, 0.94 * light * a), fade(rgb(0x303033), 0.88 * light * a)));
            slant.stroke(face, @max(1, 1.05 * u), Paint.down(panel.y, edge_y, fade(steel, 0.90 * light * a), fade(silver, 0.84 * light * a)));
            flare(panel.x + panel.width * 0.44, edge_y, panel.width * 0.37, 3.4 * u, 0.94 * light * a, silver, shine);
        }
        homeIcon(tab.icon, left + icon_w / 2, cy, icon_w, fade(tint, a));
        theme.writeInk(theme.bold, tab.label, left + icon_w + gap, cy, size, fade(tint, a));
        x += r.width;
    }

    balance(l, p, wallet, a);
}

fn walletText(buf: *[16]u8, coins: u32) [:0]const u8 {
    var at: usize = buf.len - 1;
    var amount = coins;
    buf[at] = 0;
    var digits: usize = 0;
    while (true) {
        at -= 1;
        buf[at] = '0' + @as(u8, @intCast(amount % 10));
        amount /= 10;
        if (amount == 0) return buf[at .. buf.len - 1 :0];
        digits += 1;
        if (digits % 3 == 0) {
            at -= 1;
            buf[at] = ',';
        }
    }
}

fn balance(l: Layout, p: *Picker, r: rl.Rectangle, a: f32) void {
    const u = l.u;
    var buf: [16]u8 = undefined;
    const known = profile.walletReady();
    const value = if (known) walletText(&buf, profile.card.coins) else "-";
    const feel = p.touch(.coins, headerTouch(l, r), l.v);
    const face = bevel(r, 10 * u, 6 * u);
    const cy = r.y + r.height / 2;
    const cx = r.x + 34 * u;
    const right = r.x + r.width;
    const split = right - 44 * u;
    const plus = slant.Path.from(&.{ pt(split + 8 * u, r.y + 2 * u), pt(right - 7 * u, r.y + 2 * u), pt(right - 2 * u, r.y + 8 * u), pt(right - 11 * u, r.y + r.height - 4 * u), pt(split - 4 * u, r.y + r.height - 2 * u) });
    slant.fill(face, Paint.down(r.y, r.y + r.height, fade(ink, 0.94 * a), fade(raised, 0.88 * a)));
    slant.fill(plus, Paint.down(r.y, r.y + r.height, fade(theme.mix(raised, steel, feel.lit * 0.26), 0.84 * a), fade(panel_dark, 0.82 * a)));
    slant.stroke(face, @max(1, u), Paint.across(r.x, right, fade(silver, (0.62 + feel.lit * 0.34) * a), fade(steel, (0.67 + feel.lit * 0.3) * a)));
    rl.DrawLineEx(pt(split + 4 * u, r.y + 5 * u), pt(split - 5 * u, r.y + r.height - 5 * u), @max(1, u), fade(silver, (0.20 + feel.lit * 0.21) * a));
    const plus_x = right - 22 * u;
    const plus_color = fade(theme.mix(silver, cream, feel.lit), a);
    rl.DrawLineEx(pt(plus_x - 7 * u, cy), pt(plus_x + 7 * u, cy), @max(1, 2 * u), plus_color);
    rl.DrawLineEx(pt(plus_x, cy - 7 * u), pt(plus_x, cy + 7 * u), @max(1, 2 * u), plus_color);

    const coin = slant.Path.from(&.{ pt(cx, cy - 10 * u), pt(cx + 11 * u, cy), pt(cx, cy + 10 * u), pt(cx - 11 * u, cy) });
    slant.fill(coin, Paint.down(cy - 10 * u, cy + 10 * u, fade(gold, a), fade(rgb(0xe39321), a)));
    slant.stroke(coin, @max(1, u), Paint.solid(fade(rgb(0xffefad), a)));
    const inset = slant.Path.from(&.{ pt(cx, cy - 7 * u), pt(cx + 7.5 * u, cy), pt(cx, cy + 6 * u), pt(cx - 7.5 * u, cy) });
    slant.stroke(inset, @max(1, u), Paint.down(cy - 7 * u, cy + 6 * u, fade(rgb(0xfff1a7), a), fade(rgb(0xd17d15), a)));
    const label = r.x + 56 * u;
    const size = theme.fitInk(theme.heavy, value, cap(theme.heavy, 15 * u), split - label - 7 * u);
    theme.writeInk(theme.heavy, value, label, cy, size, fade(if (known) cream else muted, a));
}

fn flare(x: f32, y: f32, reach: f32, height: f32, a: f32, edge: rl.Color, core: rl.Color) void {
    const clear = fade(edge, 0);
    const glow = fade(edge, 0.79 * a);
    const hot = fade(core, a);
    slant.soft(&.{ pt(x, y), pt(x - reach, y), pt(x, y - height), pt(x + reach, y) }, &.{ glow, clear, clear, clear });
    slant.soft(&.{ pt(x, y), pt(x + reach, y), pt(x, y + height), pt(x - reach, y) }, &.{ glow, clear, clear, clear });
    slant.soft(&.{ pt(x, y), pt(x - reach * 0.56, y), pt(x, y - height * 0.29), pt(x + reach * 0.56, y) }, &.{ hot, clear, clear, clear });
    slant.soft(&.{ pt(x, y), pt(x + reach * 0.56, y), pt(x, y + height * 0.29), pt(x - reach * 0.56, y) }, &.{ hot, clear, clear, clear });
}

fn horizontalGlow(left: f32, right: f32, y: f32, depth: f32, a: f32) void {
    const color = play_glow;
    slant.soft(&.{ pt(left, y), pt(right, y), pt(right, y - depth), pt(left + depth, y - depth) }, &.{ fade(color, a), fade(color, a), fade(color, 0), fade(color, 0) });
    slant.soft(&.{ pt(left, y), pt(right, y), pt(right - depth, y + depth), pt(left, y + depth) }, &.{ fade(color, 0.55 * a), fade(color, 0.55 * a), fade(color, 0), fade(color, 0) });
}

fn diagonalSheen(r: rl.Rectangle, color: rl.Color) void {
    const top = r.y;
    const bottom = r.y + r.height;
    const clear = fade(color, 0);
    const peak_top = r.x + r.width * 0.79;
    const peak_low = r.x + r.width * 0.55;

    slant.soft(&.{
        .{ .x = r.x + r.width * 0.49, .y = top },
        .{ .x = peak_top, .y = top },
        .{ .x = peak_low, .y = bottom },
        .{ .x = r.x + r.width * 0.25, .y = bottom },
    }, &.{ clear, color, fade(color, 0.55), clear });
    slant.soft(&.{
        .{ .x = peak_top, .y = top },
        .{ .x = r.x + r.width * 0.96, .y = top },
        .{ .x = r.x + r.width * 0.72, .y = bottom },
        .{ .x = peak_low, .y = bottom },
    }, &.{ color, clear, clear, fade(color, 0.55) });
}

const play_letter_p = [_][2]f32{ .{ 0, 0 }, .{ 13, 0 }, .{ 16, 1.2 }, .{ 17, 3.3 }, .{ 17, 8.1 }, .{ 15.6, 10.4 }, .{ 13.5, 11.4 }, .{ 5.8, 11.4 }, .{ 5.8, 20 }, .{ 0, 20 } };
const play_cutout_p = [_][2]f32{ .{ 5.8, 4.5 }, .{ 11.8, 4.5 }, .{ 12.5, 5.1 }, .{ 12.5, 6.7 }, .{ 11.7, 7.4 }, .{ 5.8, 7.4 } };
const play_faces_p = [_][3]u8{
    .{ 0, 1, 11 },  .{ 0, 11, 10 }, .{ 1, 2, 12 }, .{ 1, 12, 11 }, .{ 2, 3, 12 },
    .{ 3, 4, 13 },  .{ 3, 13, 12 }, .{ 4, 5, 14 }, .{ 4, 14, 13 }, .{ 5, 6, 14 },
    .{ 6, 7, 15 },  .{ 6, 15, 14 }, .{ 7, 8, 9 },  .{ 7, 9, 15 },  .{ 9, 0, 10 },
    .{ 9, 10, 15 },
};

const play_letter_l = [_][2]f32{ .{ 0, 0 }, .{ 5.8, 0 }, .{ 5.8, 15.5 }, .{ 15, 15.5 }, .{ 15, 20 }, .{ 0, 20 } };
const play_letter_a = [_][2]f32{ .{ 7, 0 }, .{ 12.8, 0 }, .{ 20.4, 20 }, .{ 14.7, 20 }, .{ 13.4, 16.3 }, .{ 6.3, 16.3 }, .{ 5.1, 20 }, .{ 0, 20 } };
const play_cutout_a = [_][2]f32{ .{ 9.9, 5.3 }, .{ 12.1, 12.1 }, .{ 7.6, 12.1 } };
const play_faces_a = [_][3]u8{
    .{ 0, 1, 8 },  .{ 1, 2, 9 }, .{ 1, 9, 8 },  .{ 2, 3, 4 }, .{ 2, 4, 9 },  .{ 4, 5, 10 },
    .{ 4, 10, 9 }, .{ 5, 6, 7 }, .{ 5, 7, 10 }, .{ 7, 0, 8 }, .{ 7, 8, 10 },
};
const play_letter_y = [_][2]f32{ .{ 0, 0 }, .{ 6.1, 0 }, .{ 10.4, 7.7 }, .{ 14.4, 0 }, .{ 20.4, 0 }, .{ 13.1, 13 }, .{ 13.1, 20 }, .{ 7.6, 20 }, .{ 7.6, 13 } };
const play_cap = 20;
const play_shear: f32 = 0.32;
const play_y_x: f32 = 55.2;
const play_width: f32 = 0.94;

fn playContour(comptime outline: []const [2]f32, x: f32, y: f32, scale: f32) [outline.len]Point {
    var points: [outline.len]Point = undefined;

    for (outline, &points) |p, *point| point.* = .{
        .x = x + (p[0] + (play_cap - p[1]) * play_shear) * scale * play_width,
        .y = y + p[1] * scale,
    };

    return points;
}

fn playLabel(r: rl.Rectangle, a: f32) void {
    const height = @round(r.height * 0.378);
    const s = height / play_cap;
    const symbol_w = @round(r.height * 0.335);
    const mid = @round(r.y + r.height / 2);
    const top = @round(mid - height / 2);
    const left = @round(r.x + r.width * 0.252);
    const x = @round(r.x + r.width * 0.394);
    const icon_half = @round(r.height * 0.185);
    const color = fade(rgb(0x241a13), a);
    const paint = Paint.solid(color);

    slant.fill(slant.rounded(&.{
        .{ .x = left, .y = mid - icon_half },
        .{ .x = left + symbol_w, .y = mid },
        .{ .x = left, .y = mid + icon_half },
    }, r.height * 0.027), paint);
    slant.fillRing(&playContour(&play_letter_p, x, top, s), &playContour(&play_cutout_p, x, top, s), &play_faces_p, color);
    slant.fill(slant.Path.from(&playContour(&play_letter_l, x + 20.0 * s * play_width, top, s)), paint);
    slant.fillRing(&playContour(&play_letter_a, x + 37.3 * s * play_width, top, s), &playContour(&play_cutout_a, x + 37.3 * s * play_width, top, s), &play_faces_a, color);
    slant.fill(slant.Path.from(&playContour(&play_letter_y, x + play_y_x * s * play_width, top, s)), paint);
}

fn bevel(face: rl.Rectangle, lean: f32, cut: f32) slant.Path {
    const y0 = face.y;
    const y1 = face.y + face.height;
    const left = face.x;
    const right = left + face.width;
    return slant.Path.from(&.{
        .{ .x = left + lean + cut, .y = y0 },
        .{ .x = right - cut * 0.76, .y = y0 },
        .{ .x = right - cut * 0.30, .y = y0 + cut * 0.88 },
        .{ .x = right - lean + cut * 0.28, .y = y1 - cut * 0.92 },
        .{ .x = right - lean - cut * 0.70, .y = y1 },
        .{ .x = left + cut * 0.63, .y = y1 },
        .{ .x = left + cut * 0.18, .y = y1 - cut * 0.75 },
        .{ .x = left + lean - cut * 0.32, .y = y0 + cut * 0.88 },
    });
}

fn playGlow(face: rl.Rectangle, p: Point, a: f32) rl.Color {
    const y = std.math.clamp((p.y - face.y) / face.height, 0, 1);
    const x = std.math.clamp((p.x - face.x) / face.width, 0, 1);
    const top_right = x * (1 - y);
    const lower = y * y * (0.68 + 0.32 * x);
    return fade(theme.mix(rgb(0xf4a43c), play_glow, y), a * (0.41 + 0.59 * @max(top_right, lower)));
}

fn playOutline(r: rl.Rectangle, lean: f32, u: f32) slant.Path {
    const right = r.x + r.width;
    const bottom = r.y + r.height;
    return slant.Path.from(&.{
        pt(r.x + lean, r.y),                      pt(right - 8 * u, r.y),                     pt(right - 2 * u, r.y + 4 * u),
        pt(right, r.y + 10 * u),                  pt(right - lean + 17 * u, bottom - 15 * u), pt(right - lean + 11 * u, bottom - 7 * u),
        pt(right - lean + 4 * u, bottom - 2 * u), pt(right - lean - 4 * u, bottom),           pt(r.x + u, bottom),
        pt(r.x, bottom - u),
    });
}

fn glassBand(face: rl.Rectangle, outer: slant.Path, inner: slant.Path, outside: f32, inside: f32) void {
    for (0..outer.n) |i| {
        const j = (i + 1) % outer.n;
        const oi = outer.points[i];
        const oj = outer.points[j];
        const ij = inner.points[j];
        const ii = inner.points[i];
        slant.soft(&.{ oi, oj, ij, ii }, &.{ playGlow(face, oi, outside), playGlow(face, oj, outside), playGlow(face, ij, inside), playGlow(face, ii, inside) });
    }
}

fn glassPoint(r: rl.Rectangle, lean: f32, x: f32, y: f32) Point {
    return pt(r.x + lean * (1 - y) + x * (r.width - lean), r.y + y * r.height);
}

var play_surface: ?rl.Texture2D = null;

fn smoothRamp(lo: f32, hi: f32, value: f32) f32 {
    const t = std.math.clamp((value - lo) / (hi - lo), 0, 1);
    return t * t * (3 - 2 * t);
}

fn glassGrainCell(x: u32, y: u32) f32 {
    var seed = (x *% 0x9e3779b1) ^ (y *% 0x85ebca6b) ^ 0x18495a63;
    seed = (seed ^ (seed >> 16)) *% 0x7feb352d;
    seed = (seed ^ (seed >> 15)) *% 0x846ca68b;
    return @as(f32, @floatFromInt((seed ^ (seed >> 16)) >> 24)) / 255;
}

fn glassGrain(x: f32, y: f32) f32 {
    const xi: u32 = @intFromFloat(x);
    const yi: u32 = @intFromFloat(y);
    const fx = smoothRamp(0, 1, x - @floor(x));
    const fy = smoothRamp(0, 1, y - @floor(y));
    const upper = std.math.lerp(glassGrainCell(xi, yi), glassGrainCell(xi + 1, yi), fx);
    const lower = std.math.lerp(glassGrainCell(xi, yi + 1), glassGrainCell(xi + 1, yi + 1), fx);
    return std.math.lerp(upper, lower, fy);
}

fn playSurface() rl.Texture2D {
    if (play_surface) |texture| return texture;

    // Bake the glass variation once. The face uses one small RGBA texture and the same border geometry.
    const width = 192;
    const height = 56;
    var pixels: [width * height]rl.Color = undefined;
    for (&pixels, 0..) |*pixel, i| {
        const x = @as(f32, @floatFromInt(i % width)) / (width - 1);
        const y = @as(f32, @floatFromInt(i / width)) / (height - 1);
        const u = std.math.clamp((x - 0.144 * (1 - y)) / 0.856, 0, 1);
        const mist = glassGrain(u * 8 + y * 3, y * 8) * 0.60 + glassGrain(u * 23 + y * 8, y * 20) * 0.29 + glassGrain(u * 52, y * 45) * 0.11;
        const folds = glassGrain(u * 14 + y * 5, y * 11 + mist * 0.9);

        var color = theme.mix(play_face, rgb(0xe9ac40), smoothRamp(0.04, 0.53, u));
        const depth = smoothRamp(0.38, 1, y);
        color = theme.mix(color, play_lip, depth * (0.78 + 0.22 * mist));
        const cloud = smoothRamp(0.44, 0.79, mist) * smoothRamp(0.23, 0.99, y);
        color = theme.mix(color, rgb(0xffe4a3), cloud * 0.44);
        color = theme.mix(color, rgb(0xd49032), smoothRamp(0.48, 0.83, folds) * depth * 0.45);

        const entry = 1 - smoothRamp(0, 0.285, u + 0.31 * y);
        const top_right = smoothRamp(0.43, 0.99, u) * (1 - smoothRamp(0.06, 0.53, y));
        const corner = smoothRamp(0.78, 1, u) * smoothRamp(0.70, 0.99, y);
        color = theme.mix(color, rgb(0xffe5a0), entry * 0.86);
        color = theme.mix(color, rgb(0xffd982), top_right * (0.69 + 0.31 * mist));
        color = theme.mix(color, rgb(0xfff0b4), corner * 0.76);
        pixel.* = color;
    }

    const texture = rl.LoadTextureFromImage(.{
        .data = &pixels,
        .width = width,
        .height = height,
        .mipmaps = 1,
        .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8,
    });
    if (texture.id != 0) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
    play_surface = texture;
    return texture;
}

fn play(l: Layout, p: *Picker, r: rl.Rectangle, a: f32) void {
    const u = l.u;
    const feel = p.touch(.play, headerTouch(l, r), l.v);
    const sink = feel.sunk * 3 * u;
    const face = theme.offset(theme.grow(r, -sink), 0, sink);
    const lean = face.height * 0.565;
    const path = playOutline(face, lean, u);
    const light = (0.90 + 0.10 * feel.lit) * a;
    const top = face.y;
    const bottom = face.y + face.height;
    const right = face.x + face.width;

    const outside = playOutline(theme.grow(face, 20 * u), lean, u);
    const aura = playOutline(theme.grow(face, 6 * u), lean, u);
    glassBand(face, outside, aura, 0, 0.20 * light);
    glassBand(face, aura, path, 0.20 * light, 0.65 * light);

    const material = playSurface();
    if (material.id != 0) {
        slant.textureConvex(path, material, face, fade(rl.WHITE, a));
    } else {
        slant.fill(path, Paint.down(top, bottom, fade(play_face, a), fade(play_lip, a)));
    }
    slant.stroke(path, @max(1.4, 2.05 * u), Paint.down(top, bottom, fade(play_glint, a), fade(rgb(0xffda86), a)));
    const front = glassPoint(face, lean, 0.785, 0.013);
    const foot = glassPoint(face, lean, 0.475, 0.987);
    const corner = pt(right - lean - 7 * u, bottom - 1.4 * u);
    flare(front.x, front.y, 103 * u, 13 * u, a, play_glow, play_glint);
    horizontalGlow(face.x + 8 * u, right - lean - 13 * u, foot.y, 8 * u, 0.60 * light);
    flare(foot.x, foot.y, 102 * u, 11 * u, a, play_glow, play_glint);
    flare(corner.x, corner.y, 49 * u, 9 * u, 0.88 * a, play_glow, play_glint);
    for ([_]Point{ front, foot, corner }) |hot| {
        slant.soft(&.{ pt(hot.x, hot.y - 1.35 * u), pt(hot.x + 9 * u, hot.y), pt(hot.x, hot.y + 1.35 * u), pt(hot.x - 9 * u, hot.y) }, &.{
            fade(rgb(0xfff8e6), 0.91 * a), fade(play_glint, 0), fade(rgb(0xfff8e6), 0.91 * a), fade(play_glint, 0),
        });
    }

    for ([_]f32{ 26, 49 }) |offset| {
        const x = face.x - offset * u;
        const y = top + (if (offset < 40) @as(f32, 2) else 16) * u;
        const dx = lean * ((bottom - y) / face.height);
        const end = bottom - u;
        const width = 14.5 * u;
        const slash = slant.Path.from(&.{ pt(x + dx, y), pt(x + dx + width, y), pt(x + width, end), pt(x, end) });
        slant.fill(slash, Paint.down(y, end, fade(rgb(0xe6b556), a), fade(rgb(0x9b661e), a)));
        slant.stroke(slash, @max(1, 1.15 * u), Paint.down(y, end, fade(rgb(0xffd987), a), fade(rgb(0xc69440), 0.92 * a)));
    }
    playLabel(face, a);
}

fn offlineButton(l: Layout, p: *Picker, r: rl.Rectangle, a: f32) void {
    const u = l.u;
    const feel = p.touch(.offline, headerTouch(l, r), l.v);
    const sink = feel.sunk * 2 * u;
    const face = theme.offset(theme.grow(r, -sink), 0, sink);
    const mid = face.y + face.height * 0.5;
    const path = bevel(face, 17 * u, 11 * u);
    const slate = theme.mix(glass, steel, feel.lit * 0.26);
    const radius = @max(1, 1.35 * u);

    slant.fill(path, Paint.down(face.y, face.y + face.height, fade(ink, 0.91 * a), fade(slate, 0.88 * a)));
    diagonalSheen(theme.grow(face, -4 * u), fade(silver, (0.10 + feel.lit * 0.18) * a));
    slant.stroke(path, radius, Paint.across(face.x, face.x + face.width, fade(shine, 0.82 * a), fade(steel, (0.70 + feel.lit * 0.22) * a)));
    const inset = bevel(theme.grow(face, -3 * u), 17 * u, 9 * u);
    slant.stroke(inset, @max(0.65, 0.8 * u), Paint.down(face.y, face.y + face.height, fade(silver, 0.08 * a), fade(silver, 0.23 * a)));
    flare(face.x + face.width * 0.33, face.y + face.height, 41 * u, 4 * u, (0.55 + feel.lit * 0.39) * a, silver, shine);

    const label = "OFFLINE";
    const size = cap(theme.body, 18 * u);
    const icon_w = 25 * u;
    const gap = 11 * u;
    const group_w = icon_w + gap + theme.inkWidth(theme.body, label, size);
    const left = face.x + (face.width - group_w) * 0.5;
    theme.icon(.bot, left + icon_w * 0.5, mid, icon_w, fade(cream, a));
    slant.italic(theme.body, label, left + icon_w + gap, mid, size, 0.15, fade(cream, a));
}

const tile_step: f32 = 46;

fn shortcut(l: Layout, p: *Picker, choice: Choice, icon: theme.Icon, label: [:0]const u8, r: rl.Rectangle, a: f32) void {
    const u = l.u;
    var hit = headerTouch(l, r);
    hit.height = @min(hit.height, tile_step * l.scale);
    hit.y = r.y + (r.height - hit.height) / 2;
    const feel = p.touch(choice, hit, l.v);
    const face = theme.offset(theme.grow(r, -2 * u * feel.sunk), 0, 2 * u * feel.sunk);
    const bottom = face.y + face.height;
    const right = face.x + face.width;
    const cy = face.y + face.height / 2;
    const path = slant.Path.from(&.{
        pt(face.x + 3 * u, face.y), pt(right, face.y),  pt(right, bottom - 8 * u),
        pt(right - 8 * u, bottom),  pt(face.x, bottom), pt(face.x, face.y + 3 * u),
    });
    const tint = theme.mix(raised, steel, feel.lit * 0.31);
    slant.fill(path, .{
        .a = pt(face.x, face.y),
        .b = pt(right, bottom),
        .from = fade(tint, 0.90 * a),
        .to = fade(ink, 0.82 * a),
    });
    slant.stroke(path, @max(1, u), Paint.across(face.x, right, fade(silver, 0.54 * a), fade(steel, (0.12 + feel.lit * 0.48) * a)));
    const corner = fade(silver, (0.55 + feel.lit * 0.28) * a);
    rl.DrawLineEx(pt(face.x, face.y + 3 * u), pt(face.x, face.y + 11 * u), @max(1, u), corner);
    rl.DrawLineEx(pt(face.x + 3 * u, face.y), pt(face.x + 13 * u, face.y), @max(1, u), corner);
    homeIcon(icon, face.x + 37 * u, cy, 31 * u, fade(cream, a));
    theme.writeInk(theme.bold, label, face.x + 71 * u, cy, cap(theme.bold, 17 * u), fade(cream, a));
}

fn account(l: Layout, p: *Picker, a: f32) void {
    const u = l.u;
    const spot = l.footerAt(.{ .x = 41, .y = 478, .width = 56, .height = 58 }, false);
    const r = l.footerAt(.{ .x = 29, .y = 475, .width = 242, .height = 64 }, false);
    const feel = p.touch(.profile, headerTouch(l, r), l.v);
    const title = l.safe_left + 113 * l.scale;
    const end = l.safe_left + 264 * l.scale;
    var name_buf: [shared.net.name_len + 1]u8 = undefined;
    const signed_in = profile.signedIn();
    const offline_points = settings.offlineLevelPoints();
    const name = if (signed_in) std.fmt.bufPrintSentinel(&name_buf, "{s}", .{net.nameText()}, 0) catch "Profile" else if (offline_points != 0) "Local player" else "Log in";
    const card = &profile.card;
    const known = signed_in and (profile.state == .ready or card.totals.joined != 0) and std.ascii.eqlIgnoreCase(shared.net.nameSlice(&card.name), name);
    const show_level = known or offline_points != 0;

    slant.fill(slant.slab(theme.grow(r, -2.5 * u), 13 * u, 3 * u), Paint.across(r.x, r.x + r.width, fade(ink, (0.42 + 0.25 * feel.lit) * a), fade(ink, (0.12 + 0.23 * feel.lit) * a)));
    theme.round(spot, 6 * u, fade(theme.mix(muted, shine, 0.39 + feel.lit * 0.44), a));
    const image = theme.grow(spot, -2 * u);
    theme.round(image, 4 * u, fade(raised, a));
    portrait.draw(settings.portrait, image, a);
    rl.DrawLineEx(pt(spot.x + 6 * u, spot.y + u), pt(spot.x + spot.width * 0.48, spot.y + u), @max(1, 1.3 * u), fade(shine, a));
    theme.writeInk(theme.bold, name, title, r.y + (if (show_level) r.height * 0.28 else r.height / 2), theme.fitInk(theme.bold, name, cap(theme.bold, 19 * u), end - title), fade(cream, a));

    if (show_level) {
        const prog = if (known) card.level(offline_points) else shared.profile.levelProgress(settings.level(if (signed_in) name else "") * shared.economy.level_unit +| offline_points);
        var level_buf: [20]u8 = undefined;
        const level = std.fmt.bufPrintSentinel(&level_buf, "LV. {d}", .{prog.level}, 0) catch return;
        slant.italic(theme.bold, level, title, r.y + r.height * 0.53, cap(theme.bold, 13 * u), 0.14, fade(muted, a));

        const track: rl.Rectangle = .{ .x = title, .y = r.y + r.height * 0.77 - u, .width = end - title, .height = @max(3, 10 * u) };
        theme.round(track, track.height / 2, fade(rgb(0x38383b), a));
        const filled = track.width * prog.fraction();
        if (filled > 0) {
            const bar: rl.Rectangle = .{ .x = track.x, .y = track.y, .width = filled, .height = track.height };
            slant.fill(slant.slab(bar, 0, track.height / 2), Paint.across(track.x, track.x + filled, fade(rgb(0xc39245), a), fade(rgb(0xefc774), a)));
        }
    }
}

fn rankMark(l: Layout, p: *Picker, a: f32) void {
    if (!profile.signedIn()) return;

    const r = l.at(.{ .x = 41, .y = 195, .width = 176, .height = 103 }, false);
    const feel = theme.touched(theme.tag("home-rank", 0), r, false);
    if (feel.click) {
        p.sel.* = .leaderboard;
        p.chosen = .leaderboard;
    }

    const card = &profile.card;
    const known = std.ascii.eqlIgnoreCase(shared.net.nameSlice(&card.name), net.nameText());
    var buf: [16]u8 = undefined;
    const rank = if (known and card.rank != 0)
        std.fmt.bufPrintSentinel(&buf, "#{d}", .{card.rank}, 0) catch ""
    else
        "Unranked";
    const size = theme.fitInk(theme.bold, rank, cap(theme.bold, 46 * l.scale), r.width);
    const tint = if (feel.hot or feel.sunk > 0) shine else cream;

    const top = r.y + 9 * l.scale;
    const foot = r.y + 94 * l.scale;
    const face = theme.grow(.{ .x = r.x, .y = top, .width = @max(90 * l.scale, @min(r.width, theme.measure(theme.bold, rank, size) + 8 * l.scale)), .height = foot - top }, 14 * l.scale);
    const by = 6 * l.scale;

    slant.fill(slant.Path.from(&.{
        pt(face.x + by, face.y),                            pt(face.x + face.width, face.y),  pt(face.x + face.width, face.y + face.height - by),
        pt(face.x + face.width - by, face.y + face.height), pt(face.x, face.y + face.height), pt(face.x, face.y + by),
    }), Paint.solid(fade(ink, 0.82 * a)));
    slant.italic(theme.body, "RANK", r.x, r.y + 14 * l.scale, cap(theme.body, 14 * l.scale), 0.11, fade(muted, a));
    slant.italic(theme.bold, rank, r.x, r.y + 57 * l.scale, size, 0.13, fade(tint, a));
    const line: rl.Rectangle = .{ .x = r.x, .y = r.y + 92 * l.scale, .width = 34 * l.scale, .height = 2 * l.scale };
    slant.fill(slant.slab(line, 1.3 * l.scale, 0), Paint.across(line.x, line.x + line.width, fade(silver, 0.96 * a), fade(steel, 0.63 * a)));
}

pub fn draw(sel: *Choice) ?Choice {
    var p: Picker = .{ .sel = sel };
    const l = layout();
    const a = theme.reveal(1).a;
    const play_slot = l.footerAt(.{ .x = 716, .y = 466, .width = 289, .height = 74 }, true);
    const offline_slot = l.footerAt(.{ .x = 531, .y = 490, .width = 150, .height = 39 }, true);

    footer(l, play_slot, a);
    header(l, &p, theme.reveal(0).a);
    const race_slot = l.at(.{ .x = 819, .y = 268, .width = 179, .height = 39 }, true);
    const tennis_slot = theme.offset(race_slot, 0, tile_step * l.scale);
    const garage_slot = theme.offset(race_slot, 0, 2 * tile_step * l.scale);
    const loadout_slot = theme.offset(race_slot, 0, 3 * tile_step * l.scale);
    const drone_slot = theme.offset(race_slot, 0, -2 * tile_step * l.scale);
    const jet_slot = theme.offset(race_slot, 0, -tile_step * l.scale);
    const battle_slot = theme.offset(race_slot, 0, -3 * tile_step * l.scale);
    rankMark(l, &p, a);
    shortcut(l, &p, .battle, .trophy, "BATTLE", battle_slot, a);
    shortcut(l, &p, .drone, .drone, "DRONES", drone_slot, a);
    shortcut(l, &p, .jet, .jet, "FIGHTER JETS", jet_slot, a);
    shortcut(l, &p, .racing, .flag, "RACING", race_slot, a);
    shortcut(l, &p, .tennis, .swap, "BADMINTON", tennis_slot, a);
    shortcut(l, &p, .garage, .car, "GARAGE", garage_slot, a);
    shortcut(l, &p, .loadout, .blaster, "LOADOUT", loadout_slot, a);
    offlineButton(l, &p, offline_slot, a);
    account(l, &p, a);
    play(l, &p, play_slot, a);
    const stage_left = l.left + 256 * l.u;
    menustage.area = .{ .x = stage_left, .y = l.top + l.header_h, .width = play_slot.x - stage_left, .height = l.bottom - l.top - l.header_h - 72 * l.u };

    return p.chosen;
}
