const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const slant = @import("slant.zig");
const plate = @import("plate.zig");
const profile = @import("profile.zig");
const net = @import("net.zig");
const menustage = @import("menustage.zig");
const settings = @import("settings.zig");
const portrait = @import("portrait.zig");
const mapselect = @import("mapselect.zig");
const garage = @import("garage.zig");

const Paint = slant.Paint;
const Point = slant.Point;
const Map = shared.terrain.Map;
const fade = theme.fade;
const mix = theme.mix;
const white = rgb(0xffffff);
const pale = rgb(0xd3deea);
const deep = rgb(0x0b1727);
const slate = rgb(0x22364c);
const shade = rgb(0x050c16);
const ember = rgb(0xf0480f);
const flame = rgb(0xff8a1f);
const spark = rgb(0xffc46b);
const gold = rgb(0xffc83d);

fn rgb(hex: u24) rl.Color {
    return .{ .r = @truncate(hex >> 16), .g = @truncate(hex >> 8), .b = @truncate(hex), .a = 255 };
}

fn pt(x: f32, y: f32) Point {
    return .{ .x = x, .y = y };
}

pub const Choice = enum { play, online, map, offline, battle, drone, jet, racing, tennis, garage, leaderboard, store, settings, coins, profile, loadout };

pub const Mode = enum(u8) { combat, battle, racing, drone, jet, badminton };

pub const Card = struct {
    map: ?Map = null,
    name: [:0]const u8 = "",
    note: [:0]const u8 = "",
};

pub const Gear = struct {
    gun: ?rl.Texture2D = null,
    gun_name: [:0]const u8 = "",
    ride: usize = 0,
};

pub var card: Card = .{};
pub var gear: Gear = .{};

const tiles = [_]struct { choice: Choice, mode: Mode, name: [:0]const u8 }{
    .{ .choice = .offline, .mode = .combat, .name = "COMBAT" },
    .{ .choice = .battle, .mode = .battle, .name = "BATTLE" },
    .{ .choice = .racing, .mode = .racing, .name = "RACING" },
    .{ .choice = .drone, .mode = .drone, .name = "DRONES" },
    .{ .choice = .jet, .mode = .jet, .name = "JETS" },
    .{ .choice = .tennis, .mode = .badminton, .name = "BADMINTON" },
};

pub fn mode() Mode {
    return std.enums.fromInt(Mode, settings.home_mode) orelse .combat;
}

fn tileOf(m: Mode) Choice {
    for (tiles) |t| {
        if (t.mode == m) return t.choice;
    }

    return .offline;
}

pub fn resolve(c: Choice) ?Choice {
    for (tiles) |t| {
        if (t.choice != c) continue;
        if (t.mode == mode()) return .map;

        settings.home_mode = @backingInt(t.mode);

        return null;
    }

    return c;
}

pub fn step(sel: Choice, dx: i32, dy: i32) Choice {
    if (dy != 0) {
        const down = dy > 0;

        return switch (sel) {
            .coins => if (down) .offline else .map,
            .store => if (down) .offline else .play,
            .leaderboard, .settings => if (down) .battle else .online,
            .offline => if (down) .racing else .store,
            .battle => if (down) .drone else .leaderboard,
            .racing => if (down) .jet else .offline,
            .drone => if (down) .tennis else .battle,
            .jet => if (down) .map else .racing,
            .tennis => if (down) .map else .drone,
            .map => if (down) .play else tileOf(mode()),
            .play => if (down) .coins else .map,
            .online => if (down) .leaderboard else .map,
            .profile => if (down) .loadout else .garage,
            .loadout => if (down) .garage else .profile,
            .garage => if (down) .profile else .loadout,
        };
    }

    if (dx == 0) return sel;

    const right = dx > 0;

    return switch (sel) {
        .profile => if (right) .coins else .profile,
        .coins => if (right) .store else .profile,
        .store => if (right) .leaderboard else .coins,
        .leaderboard => if (right) .settings else .store,
        .settings => if (right) .settings else .leaderboard,
        .offline => if (right) .battle else .loadout,
        .battle => if (right) .battle else .offline,
        .racing => if (right) .drone else .loadout,
        .drone => if (right) .drone else .racing,
        .jet => if (right) .tennis else .loadout,
        .tennis => if (right) .tennis else .jet,
        .map => if (right) .map else .loadout,
        .play => if (right) .online else .garage,
        .online => if (right) .online else .play,
        .loadout => if (right) .jet else .loadout,
        .garage => if (right) .play else .garage,
    };
}

const column: f32 = 392;
const side: f32 = 20;
const between: f32 = 8;
const gear_w: f32 = 196;

const Layout = struct {
    v: theme.View,
    s: f32,
    left: f32,
    right: f32,
    top: f32,
    bottom: f32,
    bar: f32,
    finger: f32,
    scene: rl.Rectangle,

    fn px(l: Layout, n: f32) f32 {
        return n * l.s;
    }
};

fn layout() Layout {
    const v = theme.screenView();
    const inset = theme.safeInsets();
    const h = v.h - inset[1] - inset[3];
    const s = @min(h / 576, (v.w - inset[0] - inset[2]) / 1024);

    return .{
        .v = v,
        .s = s,
        .left = inset[0] + side * s,
        .right = v.w - inset[2] - side * s,
        .top = inset[1] + 16 * s,
        .bottom = v.h - inset[3] - 18 * s,
        .bar = @as(f32, if (v.touch) 50 else 42) * s,
        .finger = if (v.touch) 9.2 * v.mm else 0,
        .scene = plate.place(v.w, v.h, stand().feet, plate.yard),
    };
}

pub const Stand = struct {
    feet: Point,
    height: f32,
};

pub fn stand() Stand {
    const v = theme.screenView();
    const inset = theme.safeInsets();
    const h = v.h - inset[1] - inset[3];
    const s = @min(h / 576, (v.w - inset[0] - inset[2]) / 1024);
    const from = inset[0] + (side + gear_w) * s;
    const to = v.w - inset[2] - (side + column) * s;

    return .{
        .feet = .{ .x = from + (to - from) * 0.5, .y = v.h * 0.945 },
        .height = v.h * 0.815,
    };
}

pub fn plateAnchor(w: f32, h: f32) Point {
    _ = w;
    _ = h;

    return stand().feet;
}

const Slot = struct {
    r: rl.Rectangle = .{ .x = 0, .y = 0, .width = 0, .height = 0 },
    lit: f32 = 0,
    sunk: f32 = 0,
};

const Slots = std.EnumArray(Choice, Slot);

fn place(l: Layout) Slots {
    var out: Slots = .initFill(.{});
    const s = l.s;
    const gap = between * s;
    const x = l.right - column * s;
    const play_h = 92 * s;
    const map_h = 66 * s;
    const online_w = 104 * s;
    const play_y = l.bottom - play_h;
    const map_y = play_y - gap - map_h;
    const widths = [_]struct { c: Choice, w: f32 }{ .{ .c = .coins, .w = 126 }, .{ .c = .store, .w = 92 }, .{ .c = .leaderboard, .w = 100 }, .{ .c = .settings, .w = 50 } };
    var at = x;

    for (widths) |t| {
        out.getPtr(t.c).r = .{ .x = at, .y = l.top, .width = t.w * s, .height = l.bar };
        at += t.w * s + gap;
    }

    const grid_y = l.top + l.bar + 10 * s;
    const tall = @min((map_y - 10 * s - grid_y - 2 * gap) / 3, 132 * s);
    const wide = (column * s - gap) / 2;

    for (tiles, 0..) |t, i| {
        const col: f32 = @floatFromInt(i % 2);
        const row: f32 = @floatFromInt(i / 2);

        out.getPtr(t.choice).r = .{ .x = x + (wide + gap) * col, .y = grid_y + (tall + gap) * row, .width = wide, .height = tall };
    }

    out.getPtr(.map).r = .{ .x = x, .y = map_y, .width = column * s, .height = map_h };
    out.getPtr(.play).r = .{ .x = x, .y = play_y, .width = column * s - online_w - gap, .height = play_h };
    out.getPtr(.online).r = .{ .x = l.right - online_w, .y = play_y, .width = online_w, .height = play_h };
    out.getPtr(.profile).r = .{ .x = l.left, .y = l.top + 42 * s, .width = 236 * s, .height = 70 * s };

    const gear_h = 80 * s;

    out.getPtr(.garage).r = .{ .x = l.left, .y = l.bottom - gear_h, .width = gear_w * s, .height = gear_h };
    out.getPtr(.loadout).r = .{ .x = l.left, .y = l.bottom - gear_h * 2 - gap, .width = gear_w * s, .height = gear_h };

    return out;
}

pub fn center(c: Choice) Point {
    const r = place(layout()).get(c).r;

    return .{ .x = r.x + r.width / 2, .y = r.y + r.height / 2 };
}

fn reach(l: Layout, r: rl.Rectangle) rl.Rectangle {
    const h = @max(r.height, @min(l.finger, r.height + 2 * 5 * l.s));

    return .{ .x = r.x, .y = r.y - (h - r.height) / 2, .width = r.width, .height = h };
}

fn cap(font: rl.Font, height: f32) f32 {
    return height / theme.capRatio(font);
}

fn text(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, tall: f32, room: f32, color: rl.Color) void {
    theme.writeInk(font, str, x, cy, theme.fitInk(font, str, cap(font, tall), room), color);
}

fn textMid(font: rl.Font, str: [:0]const u8, cx: f32, cy: f32, tall: f32, room: f32, color: rl.Color) void {
    theme.centerInk(font, str, cx, cy, theme.fitInk(font, str, cap(font, tall), room), color);
}

const corner: f32 = 9;

fn rounded(l: Layout, r: rl.Rectangle) slant.Path {
    return slant.slab(r, 0, corner * l.s);
}

fn frost(l: Layout, r: rl.Rectangle, a: f32) void {
    const soft = plate.soft() orelse return;

    slant.textureConvex(rounded(l, r), soft, l.scene, fade(white, a));
}

fn pane(l: Layout, r: rl.Rectangle, lit: f32, a: f32) void {
    const path = rounded(l, r);
    const top = r.y;
    const bottom = r.y + r.height;

    slant.fillConvex(path, Paint.down(top, bottom, fade(mix(slate, white, lit * 0.16), 0.66 * a), fade(mix(deep, slate, lit * 0.7), 0.82 * a)));
    slant.stroke(path, @max(1, (1.1 + 0.9 * lit) * l.s), Paint.down(top, bottom, fade(white, (0.42 + 0.5 * lit) * a), fade(white, (0.10 + 0.75 * lit) * a)));
}

fn shine(l: Layout, r: rl.Rectangle, a: f32) void {
    const inside = theme.grow(r, -1.5 * l.s);

    slant.fillConvex(rounded(l, inside), Paint.across(inside.x + inside.width * 0.3, inside.x + inside.width, fade(pale, 0), fade(pale, 0.5 * a)));
}

fn mark(l: Layout, a: f32) void {
    const s = l.s;
    const middle = l.top + 15 * s;
    const color = fade(white, a);
    const scale = 38 * s / 838;
    const spot = pt(l.left + 20 * s, middle);

    emblemPart(&wing, spot, scale, false, color);
    emblemPart(&wing, spot, scale, true, color);
    emblemPart(&gem, spot, scale, false, color);
    emblemPart(&chevron, spot, scale, false, color);
    text(theme.heavy, "IRONFLARE", l.left + 48 * s, middle, 15 * s, 180 * s, color);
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

fn walletText(buf: *[16]u8, coins: u32) [:0]const u8 {
    var at: usize = buf.len - 1;
    var amount = coins;
    var digits: usize = 0;

    buf[at] = 0;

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

fn coin(cx: f32, cy: f32, r: f32, a: f32) void {
    theme.dot(cx, cy, r, fade(rgb(0xb8650c), a));
    theme.dot(cx, cy - r * 0.06, r * 0.88, fade(gold, a));
    theme.dot(cx, cy, r * 0.62, fade(rgb(0xe2951c), a));
    slant.fill(slant.Path.from(&.{ pt(cx, cy - r * 0.46), pt(cx + r * 0.4, cy), pt(cx, cy + r * 0.46), pt(cx - r * 0.4, cy) }), Paint.solid(fade(rgb(0xfff0b8), a)));
}

fn topbar(l: Layout, slots: *const Slots, a: f32) void {
    const s = l.s;
    const coins = slots.get(.coins).r;
    const cy = coins.y + coins.height / 2;
    var buf: [16]u8 = undefined;
    const known = profile.walletReady();
    const amount = if (known) walletText(&buf, profile.card.coins) else "Coins";
    const plus = coins.x + coins.width - 18 * s;

    coin(coins.x + 21 * s, cy, 10.5 * s, a);
    text(if (known) theme.heavy else theme.bold, amount, coins.x + 38 * s, cy, if (known) 11.5 * s else 10.5 * s, plus - 12 * s - coins.x - 38 * s, fade(white, a));
    rl.DrawRectangleRec(.{ .x = plus - 5 * s, .y = cy - 1 * s, .width = 10 * s, .height = 2 * s }, fade(white, 0.9 * a));
    rl.DrawRectangleRec(.{ .x = plus - 1 * s, .y = cy - 5 * s, .width = 2 * s, .height = 10 * s }, fade(white, 0.9 * a));

    for ([_]struct { c: Choice, icon: theme.Icon, name: [:0]const u8 }{ .{ .c = .store, .icon = .sparkles, .name = "Store" }, .{ .c = .leaderboard, .icon = .trophy, .name = "Ranks" } }) |t| {
        const r = slots.get(t.c).r;
        const size = 17 * s;
        const type_size = cap(theme.bold, 10.5 * s);
        const wide = size + 8 * s + theme.inkWidth(theme.bold, t.name, type_size);
        const x = r.x + (r.width - wide) / 2;

        theme.iconWeighted(t.icon, x + size / 2, cy, size, 2.1 * s, fade(white, a));
        theme.writeInk(theme.bold, t.name, x + size + 8 * s, cy, type_size, fade(white, a));
    }

    const cog = slots.get(.settings).r;

    theme.iconWeighted(.gear, cog.x + cog.width / 2, cy, 20 * s, 2.1 * s, fade(white, a));
}

fn account(l: Layout, r: rl.Rectangle, a: f32) void {
    const s = l.s;
    const face: rl.Rectangle = .{ .x = r.x + 8 * s, .y = r.y + 8 * s, .width = r.height - 16 * s, .height = r.height - 16 * s };
    const x = face.x + face.width + 12 * s;
    const end = r.x + r.width - 14 * s;
    var name_buf: [shared.net.name_len + 1]u8 = undefined;
    const signed_in = profile.signedIn();
    const offline_points = settings.offlineLevelPoints();
    const name = if (signed_in) std.fmt.bufPrintSentinel(&name_buf, "{s}", .{net.nameText()}, 0) catch "Profile" else if (offline_points != 0) "Local player" else "Log in";
    const stats = &profile.card;
    const known = signed_in and (profile.state == .ready or stats.totals.joined != 0) and std.ascii.eqlIgnoreCase(shared.net.nameSlice(&stats.name), name);
    const show_level = known or offline_points != 0;

    theme.round(theme.grow(face, 1.5 * s), 7 * s, fade(white, 0.9 * a));
    theme.round(face, 6 * s, fade(slate, a));
    portrait.draw(settings.portrait, face, a);

    if (!show_level) {
        text(theme.bold, name, x, r.y + r.height * 0.36, 12.5 * s, end - x, fade(white, a));
        text(theme.body, if (signed_in) "Loading profile" else "Save your level and coins", x, r.y + r.height * 0.66, 8.5 * s, end - x, fade(pale, a));

        return;
    }

    text(theme.bold, name, x, r.y + 18 * s, 12.5 * s, end - x, fade(white, a));

    const prog = if (known) stats.level(offline_points) else shared.profile.levelProgress(settings.level(if (signed_in) name else "") * shared.economy.level_unit +| offline_points);
    var level_buf: [24]u8 = undefined;
    var rank_buf: [24]u8 = undefined;
    const level = std.fmt.bufPrintSentinel(&level_buf, "Level {d}", .{prog.level}, 0) catch return;
    const row = r.y + 38 * s;

    text(theme.bold, level, x, row, 10.5 * s, 90 * s, fade(spark, a));
    badge(l, face, prog.level, a);

    if (known and stats.rank != 0) {
        const rank = std.fmt.bufPrintSentinel(&rank_buf, "Rank #{d}", .{stats.rank}, 0) catch "";

        theme.writeInkRight(theme.bold, rank, end, row, cap(theme.bold, 9.5 * s), fade(pale, a));
    }

    const track: rl.Rectangle = .{ .x = x, .y = r.y + r.height - 18 * s, .width = end - x, .height = 7 * s };
    const filled = @max(track.height, track.width * prog.fraction());

    theme.round(track, track.height / 2, fade(shade, 0.62 * a));
    slant.fillConvex(slant.slab(.{ .x = track.x, .y = track.y, .width = filled, .height = track.height }, 0, track.height / 2), Paint.across(track.x, track.x + filled, fade(ember, a), fade(spark, a)));
}

fn badge(l: Layout, face: rl.Rectangle, level: u32, a: f32) void {
    const s = l.s;
    var buf: [8]u8 = undefined;
    const label = std.fmt.bufPrintSentinel(&buf, "{d}", .{level}, 0) catch return;
    const size = cap(theme.heavy, 9.5 * s);
    const wide = @max(22 * s, theme.inkWidth(theme.heavy, label, size) + 11 * s);
    const chip: rl.Rectangle = .{ .x = face.x + face.width - wide + 5 * s, .y = face.y + face.height - 14 * s, .width = wide, .height = 18 * s };

    theme.round(theme.grow(chip, 1.5 * s), 6 * s, fade(deep, a));
    slant.fillConvex(slant.slab(chip, 0, 4.5 * s), Paint.down(chip.y, chip.y + chip.height, fade(flame, a), fade(ember, a)));
    theme.centerInk(theme.heavy, label, chip.x + chip.width / 2, chip.y + chip.height / 2, size, fade(white, a));
}

fn cover(r: rl.Rectangle, src: rl.Rectangle, tw: f32, th: f32, zoom: f32) rl.Rectangle {
    const want = r.width / r.height;
    const w = @min(src.width, src.height * want) / zoom;
    const h = w / want;
    const u = src.x + (src.width - w) / 2;
    const v = src.y + (src.height - h) / 2;
    const k = r.width / w;

    return .{ .x = r.x - u * k, .y = r.y - v * k, .width = tw * k, .height = th * k };
}

fn picture(l: Layout, r: rl.Rectangle, i: usize, lit: f32, a: f32) void {
    const sheet = plate.modes() orelse return;
    const tw: f32 = @floatFromInt(sheet.width);
    const th: f32 = @floatFromInt(sheet.height);
    const cell: rl.Rectangle = .{ .x = tw / 2 * @as(f32, @floatFromInt(i % 2)) + 2, .y = th / 3 * @as(f32, @floatFromInt(i / 2)) + 2, .width = tw / 2 - 4, .height = th / 3 - 4 };

    slant.textureConvex(rounded(l, r), sheet, cover(r, cell, tw, th, 1 + 0.05 * lit), fade(white, a));
}

fn tileFace(l: Layout, r: rl.Rectangle, on: bool, lit: f32, a: f32) void {
    const s = l.s;
    const path = rounded(l, r);
    const low = r.y + r.height;

    slant.fillConvex(path, Paint.down(r.y + r.height * 0.52, low, fade(shade, 0), fade(shade, 0.8 * a)));

    if (on) {
        slant.stroke(rounded(l, theme.grow(r, 1.2 * s)), 3.2 * s, Paint.down(r.y, low, fade(spark, a), fade(ember, a)));
        if (lit > 0.01) slant.stroke(rounded(l, theme.grow(r, 3.6 * s)), 2.2 * s, Paint.solid(fade(white, lit * a)));
    } else {
        slant.stroke(path, @max(1, (1 + 1.4 * lit) * s), Paint.down(r.y, low, fade(white, (0.55 + 0.45 * lit) * a), fade(white, (0.22 + 0.78 * lit) * a)));
    }
}

fn tileName(l: Layout, r: rl.Rectangle, name: [:0]const u8, on: bool, a: f32) void {
    const s = l.s;
    const cy = r.y + r.height - 18 * s;

    text(theme.heavy, name, r.x + 12 * s, cy, 14 * s, r.width - 52 * s, fade(white, a));

    if (!on) return;

    const cx = r.x + r.width - 20 * s;

    theme.dot(cx, cy, 10 * s, fade(flame, a));
    theme.iconWeighted(.check, cx, cy + 0.5 * s, 13 * s, 2.6 * s, fade(white, a));
}

fn mapRow(l: Layout, r: rl.Rectangle, lit: f32, a: f32) void {
    const s = l.s;
    const pad = 7 * s;
    const photo: rl.Rectangle = .{ .x = r.x + pad, .y = r.y + pad, .width = 98 * s, .height = r.height - pad * 2 };
    const path = slant.slab(photo, 0, 6 * s);
    const x = photo.x + photo.width + 14 * s;
    const cy = r.y + r.height / 2;
    const change = "Change";
    const size = cap(theme.bold, 10 * s);
    const chip_w = theme.inkWidth(theme.bold, change, size) + 38 * s;
    const chip: rl.Rectangle = .{ .x = r.x + r.width - 12 * s - chip_w, .y = cy - 16 * s, .width = chip_w, .height = 32 * s };

    if (card.map) |m| {
        if (mapselect.thumb(m)) |t| {
            const tw: f32 = @floatFromInt(t.width);
            const th: f32 = @floatFromInt(t.height);

            slant.textureConvex(path, t, cover(photo, .{ .x = 0, .y = 0, .width = tw, .height = th }, tw, th, 1), fade(white, a));
        }
    }

    slant.stroke(path, @max(1, 1.2 * s), Paint.solid(fade(white, 0.75 * a)));
    text(theme.bold, card.name, x, cy - 10 * s, 13 * s, chip.x - 10 * s - x, fade(white, a));
    text(theme.body, card.note, x, cy + 12 * s, 9.5 * s, chip.x - 10 * s - x, fade(pale, a));
    theme.round(chip, chip.height / 2, fade(white, (0.16 + 0.2 * lit) * a));
    theme.writeInk(theme.bold, change, chip.x + 14 * s, cy, size, fade(white, a));
    theme.iconWeighted(.chevron, chip.x + chip_w - 15 * s, cy, 13 * s, 2.4 * s, fade(white, a));
}

fn play(l: Layout, slot: Slot, a: f32) void {
    const s = l.s;
    const r = slot.r;
    const path = rounded(l, r);
    const top = r.y;
    const low = r.y + r.height;
    const beat = 0.5 + 0.5 * @sin(@as(f32, @floatCast(@mod(rl.GetTime(), 1000))) * 2.4);

    slant.stroke(rounded(l, theme.grow(r, 3.5 * s)), 3 * s, Paint.solid(fade(flame, (0.16 + 0.22 * beat + 0.3 * slot.lit) * a)));
    slant.fillConvex(path, Paint.down(top, low, fade(mix(flame, spark, 0.25 + 0.3 * slot.lit), a), fade(mix(ember, flame, 0.4 * slot.lit), a)));

    const sweep: f32 = @floatCast(@mod(rl.GetTime(), 4.5) / 1.1);

    if (sweep < 1) {
        const lean = r.height * 0.5;
        const wide = 46 * s;
        const x = r.x + 12 * s + (r.width - 24 * s - lean - wide * 2) * sweep;
        const y0 = top + 1.5 * s;
        const y1 = low - 1.5 * s;
        const glow = fade(white, 0.34 * @sin(sweep * std.math.pi) * a);
        const clear = fade(white, 0);

        slant.soft(&.{ pt(x + lean, y0), pt(x + lean + wide, y0), pt(x + wide, y1), pt(x, y1) }, &.{ clear, glow, glow, clear });
        slant.soft(&.{ pt(x + lean + wide, y0), pt(x + lean + wide * 2, y0), pt(x + wide * 2, y1), pt(x + wide, y1) }, &.{ glow, clear, clear, glow });
    }

    slant.stroke(path, (1.6 + 1.4 * slot.lit) * s, Paint.down(top, low, fade(mix(rgb(0xffe3b0), white, slot.lit), a), fade(mix(rgb(0xffa95a), white, slot.lit), 0.85 * a)));

    const cy = r.y + r.height / 2;
    const size = cap(theme.heavy, 35 * s);
    const label = "PLAY";
    const arrow = 30 * s;
    const wide = arrow + 16 * s + theme.inkWidth(theme.heavy, label, size);
    const x = r.x + (r.width - wide) / 2;
    const drop = 2 * s;

    for ([_]rl.Color{ fade(rgb(0x7a1f02), 0.55 * a), fade(white, a) }, [_]f32{ drop, 0 }) |color, dy| {
        slant.fill(slant.rounded(&.{ pt(x, cy - 17 * s + dy), pt(x + arrow, cy + dy), pt(x, cy + 17 * s + dy) }, 3 * s), Paint.solid(color));
        theme.writeInk(theme.heavy, label, x + arrow + 16 * s, cy + dy, size, color);
    }
}

fn online(l: Layout, r: rl.Rectangle, a: f32) void {
    const s = l.s;
    const cx = r.x + r.width / 2;

    theme.iconWeighted(.signal, cx, r.y + 29 * s, 26 * s, 2.5 * s, fade(white, a));
    textMid(theme.heavy, "ONLINE", cx, r.y + 56 * s, 12.5 * s, r.width - 14 * s, fade(white, a));
    textMid(theme.body, "Real players", cx, r.y + 74 * s, 8.5 * s, r.width - 14 * s, fade(pale, a));
}

fn gunCard(l: Layout, r: rl.Rectangle, a: f32) void {
    const s = l.s;

    if (gear.gun) |t| {
        const w = 136 * s;
        const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(t.width), .height = -@as(f32, @floatFromInt(t.height)) };

        rl.DrawTexturePro(t, src, .{ .x = r.x + r.width - w - 4 * s, .y = r.y + r.height * 0.56 - w / 4, .width = w, .height = w / 2 }, .{ .x = 0, .y = 0 }, 0, fade(white, a));
    }

    gearText(l, r, "LOADOUT", gear.gun_name, a);
}

fn rideCard(l: Layout, r: rl.Rectangle, a: f32) void {
    const s = l.s;
    const w = 112 * s;

    garage.picture(gear.ride, .{ .x = r.x + r.width - w - 8 * s, .y = r.y + 16 * s, .width = w, .height = r.height - 22 * s }, a);
    gearText(l, r, "GARAGE", if (gear.ride < shared.vehicle.count) shared.vehicle.specs[gear.ride].name else "", a);
}

fn gearText(l: Layout, r: rl.Rectangle, name: [:0]const u8, note: [:0]const u8, a: f32) void {
    const s = l.s;

    text(theme.heavy, name, r.x + 12 * s, r.y + 17 * s, 11.5 * s, 110 * s, fade(white, a));
    text(theme.body, note, r.x + 12 * s, r.y + r.height - 14 * s, 9 * s, 110 * s, fade(pale, a));
}

pub fn draw(sel: *Choice) ?Choice {
    const l = layout();
    const a = theme.reveal(1).a;
    var slots = place(l);
    var chosen: ?Choice = null;

    for (std.enums.values(Choice)) |c| {
        const slot = slots.getPtr(c);
        const feel = theme.touched(theme.tag("home", @backingInt(c)), reach(l, slot.r), sel.* == c and l.v.keyed());

        if (feel.click) {
            sel.* = c;
            chosen = c;
        } else if (feel.hot and !l.v.touch and theme.settled()) {
            sel.* = c;
        }

        slot.lit = feel.lit;
        slot.sunk = feel.sunk;
        slot.r = theme.grow(slot.r, -2 * l.s * feel.sunk);
    }

    const glass = [_]Choice{ .profile, .coins, .store, .leaderboard, .settings, .map, .online, .loadout, .garage };

    for (glass) |c| frost(l, slots.get(c).r, a);
    for (glass) |c| pane(l, slots.get(c).r, slots.get(c).lit, a);
    for ([_]Choice{ .loadout, .garage }) |c| shine(l, slots.get(c).r, a);
    for (tiles, 0..) |t, i| picture(l, slots.get(t.choice).r, i, slots.get(t.choice).lit, a);
    for (tiles) |t| tileFace(l, slots.get(t.choice).r, t.mode == mode(), slots.get(t.choice).lit, a);

    rideCard(l, slots.get(.garage).r, a);
    gunCard(l, slots.get(.loadout).r, a);
    mapRow(l, slots.get(.map).r, slots.get(.map).lit, a);
    play(l, slots.get(.play), a);
    mark(l, a);

    for (tiles) |t| tileName(l, slots.get(t.choice).r, t.name, t.mode == mode(), a);

    online(l, slots.get(.online).r, a);
    topbar(l, &slots, a);
    account(l, slots.get(.profile).r, a);

    const from = l.left + (gear_w + between) * l.s;
    const to = l.right - (column + between) * l.s;

    menustage.area = .{ .x = from, .y = l.top + l.bar, .width = to - from, .height = l.bottom - l.top - l.bar };

    return chosen;
}
