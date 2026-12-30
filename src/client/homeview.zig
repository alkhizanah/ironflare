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
const kit = @import("kit.zig");
const white = kit.cream;
const pale = rgb(0xc8deea);
const deep = kit.dusk;
const slate = kit.navy;
const shade = rgb(0x041321);
const ember = kit.flare;
const gold = rgb(0xffc83d);

fn rgb(hex: u24) rl.Color {
    return .{ .r = @truncate(hex >> 16), .g = @truncate(hex >> 8), .b = @truncate(hex), .a = 255 };
}

fn pt(x: f32, y: f32) Point {
    return .{ .x = x, .y = y };
}

pub const Choice = enum { play, online, map, offline, battle, drone, jet, racing, tennis, sword, garage, leaderboard, store, settings, coins, profile, loadout };

pub const Mode = enum(u8) { combat, battle, racing, drone, jet, badminton, sword };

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
    .{ .choice = .sword, .mode = .sword, .name = "SWORD MODE" },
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
            .profile => if (down) .loadout else .offline,
            .coins, .store => if (down) .map else .jet,
            .leaderboard, .settings => if (down) .online else .sword,
            .loadout => if (down) .garage else .profile,
            .garage => if (down) .offline else .loadout,
            .map => if (down) .play else .coins,
            .online => if (down) .play else .settings,
            .play => if (down) tileOf(mode()) else .map,
            .offline, .battle => if (down) .profile else .garage,
            .racing, .drone, .jet, .tennis, .sword => if (down) .store else .play,
        };
    }
    if (dx == 0) return sel;
    const right = dx > 0;
    for (tiles, 0..) |t, i| {
        if (sel == t.choice) return tiles[if (right) @min(i + 1, tiles.len - 1) else i -| 1].choice;
    }
    return switch (sel) {
        .profile => if (right) .coins else sel,
        .coins => if (right) .store else .profile,
        .store => if (right) .leaderboard else .coins,
        .leaderboard => if (right) .settings else .store,
        .settings => if (right) sel else .leaderboard,
        .loadout => if (right) .map else sel,
        .garage => if (right) .play else sel,
        .map => if (right) .online else .loadout,
        .online => if (right) sel else .map,
        .play => if (right) .online else .garage,
        else => unreachable,
    };
}

const side: f32 = 22;
const column: f32 = 376;
const gear_w: f32 = 249;
const film_h: f32 = 110;
const margin: f32 = 16;

const Layout = struct {
    v: theme.View,
    s: f32,
    left: f32,
    right: f32,
    top: f32,
    bottom: f32,
    scene: rl.Rectangle,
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
        .top = inset[1] + margin * s,
        .bottom = v.h - inset[3] - margin * s,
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
    const w = v.w - inset[0] - inset[2];
    const s = @min(h / 576, w / 1024);
    return .{
        .feet = pt(inset[0] + w * 0.415, v.h - inset[3] - (margin + film_h + 27) * s),
        .height = @min(h * 0.676, 434 * s),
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
};
const Slots = std.EnumArray(Choice, Slot);

fn rect(x: f32, y: f32, w: f32, h: f32) rl.Rectangle {
    return .{ .x = x, .y = y, .width = w, .height = h };
}

fn place(l: Layout) Slots {
    var out: Slots = .initFill(.{});
    const s = l.s;
    const gap = 7 * s;
    const action = l.bottom - (film_h + 26) * s;
    const x = l.right - column * s;
    const widths = [_]struct { c: Choice, w: f32 }{
        .{ .c = .coins, .w = 126 },      .{ .c = .store, .w = 94 },
        .{ .c = .leaderboard, .w = 98 }, .{ .c = .settings, .w = 58 },
    };
    var at = x;
    for (widths) |t| {
        out.getPtr(t.c).r = rect(at, l.top, t.w * s, (if (l.v.touch) @as(f32, 58) else 46) * s);
        at += t.w * s;
    }
    out.getPtr(.profile).r = rect(l.left, l.top + 53 * s, 249 * s, 76 * s);
    out.getPtr(.garage).r = rect(l.left, action - 79 * s, gear_w * s, 79 * s);
    out.getPtr(.loadout).r = rect(l.left, action - 165 * s, gear_w * s, 79 * s);
    out.getPtr(.map).r = rect(x, action - 165 * s, 244 * s, 58 * s);
    out.getPtr(.online).r = rect(l.right - 125 * s, action - 165 * s, 125 * s, 58 * s);
    out.getPtr(.play).r = rect(x, action - 100 * s, column * s, 100 * s);
    const wide = (l.right - l.left - (tiles.len - 1) * gap) / tiles.len;
    for (tiles, 0..) |t, i| {
        const height = (film_h + @as(f32, if (t.mode == mode()) 9 else 0)) * s;
        out.getPtr(t.choice).r = rect(l.left + (wide + gap) * @as(f32, @floatFromInt(i)), l.bottom - height, wide, height);
    }
    return out;
}

pub fn center(c: Choice) Point {
    const r = place(layout()).get(c).r;

    return .{ .x = r.x + r.width / 2, .y = r.y + r.height / 2 };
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

fn glass(l: Layout, r: rl.Rectangle, lit: f32, a: f32) void {
    const path = slant.slab(r, 0, 4 * l.s);
    if (plate.soft()) |t| slant.textureConvex(path, t, l.scene, fade(white, a * 0.8));
    slant.fillConvex(path, Paint.down(r.y, r.y + r.height, fade(mix(slate, pale, 0.08 + lit * 0.19), 0.78 * a), fade(mix(deep, slate, lit * 0.5), 0.9 * a)));
    slant.stroke(path, @max(1, (1 + lit) * l.s), Paint.down(r.y, r.y + r.height, fade(white, (0.35 + lit * 0.65) * a), fade(pale, (0.11 + lit * 0.89) * a)));
}

fn mark(l: Layout, a: f32) void {
    const s = l.s;
    const middle = l.top + 19 * s;
    const color = fade(white, a);
    const scale = 57 * s / 838;
    const spot = pt(l.left + 28.5 * s, middle);
    emblemPart(&wing, spot, scale, false, color);
    emblemPart(&wing, spot, scale, true, color);
    emblemPart(&gem, spot, scale, false, fade(ember, a));
    emblemPart(&chevron, spot, scale, false, color);
    text(theme.heavy, "IRONFLARE", l.left + 68 * s, middle, 21 * s, 181 * s, color);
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
    const band = rect(l.right - column * s, l.top, column * s, coins.height);
    glass(l, band, 0, a);
    for ([_]Choice{ .coins, .store, .leaderboard, .settings }) |c| {
        const entry = slots.get(c);
        const r = entry.r;
        if (c != .coins) rl.DrawRectangleRec(rect(r.x, cy - 10 * s, s, 20 * s), fade(white, 0.25 * a));
        if (entry.lit > 0.01) {
            const path = slant.slab(theme.grow(r, -2 * s), 0, 3 * s);
            slant.fillConvex(path, Paint.solid(fade(pale, entry.lit * 0.2 * a)));
            slant.stroke(path, 1.5 * s, Paint.solid(fade(white, entry.lit * a)));
        }
    }
    var buf: [16]u8 = undefined;
    const known = profile.walletReady();
    const amount = if (known) walletText(&buf, profile.card.coins) else "Coins";
    const plus = coins.x + coins.width - 18 * s;

    coin(coins.x + 21 * s, cy, 10.5 * s, a);
    text(if (known) theme.heavy else theme.bold, amount, coins.x + 38 * s, cy, 12 * s, plus - 12 * s - coins.x - 38 * s, fade(white, a));
    rl.DrawRectangleRec(.{ .x = plus - 5 * s, .y = cy - 1 * s, .width = 10 * s, .height = 2 * s }, fade(white, 0.9 * a));
    rl.DrawRectangleRec(.{ .x = plus - 1 * s, .y = cy - 5 * s, .width = 2 * s, .height = 10 * s }, fade(white, 0.9 * a));

    for ([_]struct { c: Choice, name: [:0]const u8 }{ .{ .c = .store, .name = "Store" }, .{ .c = .leaderboard, .name = "Ranks" } }) |t| {
        const r = slots.get(t.c).r;
        const size = 17 * s;
        const type_size = cap(theme.bold, 12 * s);
        const wide = size + 8 * s + theme.inkWidth(theme.bold, t.name, type_size);
        const x = r.x + (r.width - wide) / 2;

        if (t.c == .store) {
            const ink = Paint.solid(fade(white, a));
            slant.stroke(slant.slab(rect(x + 4.5 * s, cy - 9.5 * s, 8 * s, 9 * s), 0, 4 * s), 2 * s, ink);
            slant.stroke(slant.rounded(&.{ pt(x + s, cy - 4 * s), pt(x + 16 * s, cy - 4 * s), pt(x + 17 * s, cy + 9 * s), pt(x, cy + 9 * s) }, 2 * s), 2 * s, ink);
        } else {
            theme.iconWeighted(.trophy, x + size / 2, cy, size, 2.1 * s, fade(white, a));
        }
        theme.writeInk(theme.bold, t.name, x + size + 8 * s, cy, type_size, fade(white, a));
    }

    const cog = slots.get(.settings).r;

    theme.iconWeighted(.gear, cog.x + cog.width / 2, cy, 20 * s, 2.1 * s, fade(white, a));
}

fn account(l: Layout, slot: Slot, a: f32) void {
    const s = l.s;
    const r = slot.r;
    glass(l, r, slot.lit, a);
    const face = rect(r.x + 8 * s, r.y + 8 * s, r.height - 16 * s, r.height - 16 * s);
    const x = face.x + face.width + 12 * s;
    const end = r.x + r.width - 14 * s;
    var name_buf: [shared.net.name_len + 1]u8 = undefined;
    const signed_in = profile.signedIn();
    const offline_points = settings.offlineLevelPoints();
    const name = if (signed_in) std.fmt.bufPrintSentinel(&name_buf, "{s}", .{net.nameText()}, 0) catch "Profile" else if (offline_points != 0) "Local player" else "Log in";
    const stats = &profile.card;
    const known = signed_in and (profile.state == .ready or stats.totals.joined != 0) and std.ascii.eqlIgnoreCase(shared.net.nameSlice(&stats.name), name);
    const progress = if (known) stats.level(offline_points) else shared.profile.levelProgress(settings.level(if (signed_in) name else "") * shared.economy.level_unit +| offline_points);
    const maxed = progress.level >= shared.profile.max_level;
    var level_buf: [24]u8 = undefined;
    var meter_buf: [32]u8 = undefined;
    const level = std.fmt.bufPrintSentinel(&level_buf, "Level {d}", .{progress.level}, 0) catch return;
    const meter = if (maxed) "MAX" else if (signed_in and !known and offline_points == 0) (if (profile.state == .failed) "Offline" else "Loading") else std.fmt.bufPrintSentinel(&meter_buf, "{d} / {d}", .{ progress.into, progress.span }, 0) catch return;
    portrait.draw(settings.portrait, face, a);
    const has_rank = known and stats.rank != 0;
    if (has_rank) {
        var rank_buf: [24]u8 = undefined;
        const rank = std.fmt.bufPrintSentinel(&rank_buf, "#{d}", .{stats.rank}, 0) catch "";
        const rank_size = theme.fitInk(theme.bold, rank, cap(theme.bold, 10 * s), 46 * s);
        theme.writeInkRight(theme.bold, rank, end - 20 * s, r.y + 19 * s, rank_size, fade(pale, a));
    }
    text(theme.bold, name, x, r.y + 19 * s, 15 * s, end - x - @as(f32, if (has_rank) 72 else 20) * s, fade(white, a));
    theme.iconWeighted(.chevron, end - 5 * s, r.y + 19 * s, 13 * s, 2 * s, fade(pale, a));
    text(theme.bold, level, x, r.y + 42 * s, 11.5 * s, 83 * s, fade(kit.mint, a));
    theme.writeInkRight(theme.bold, meter, end, r.y + 42 * s, cap(theme.bold, 10 * s), fade(pale, a));
    const bar = rect(x, r.y + r.height - 17 * s, end - x, 6 * s);
    const filled = if (maxed) @as(f32, 1) else progress.fraction();
    rl.DrawRectangleRec(bar, fade(rgb(0x547084), 0.72 * a));
    if (filled > 0) rl.DrawRectangleRec(rect(x, bar.y, bar.width * filled, bar.height), fade(kit.mint, a));
    for (1..10) |i| {
        const dx = @as(f32, @floatFromInt(i)) * bar.width / 10;
        rl.DrawRectangleRec(rect(x + dx - s * 0.5, bar.y, s, bar.height), fade(deep, 0.85 * a));
    }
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

fn modeFrame(l: Layout, r: rl.Rectangle) slant.Path {
    return slant.slab(r, 10 * l.s, 3 * l.s);
}

fn picture(l: Layout, r: rl.Rectangle, i: usize, lit: f32, a: f32) void {
    _ = modePhoto(tiles[i].mode, modeFrame(l, r), r, lit, a);
}

pub fn modePhoto(which: Mode, mask: slant.Path, r: rl.Rectangle, lit: f32, a: f32) bool {
    const i: usize = @backingInt(which);
    const sword = which == .sword;
    const sheet = (if (sword) plate.duel() else plate.modes()) orelse return false;
    const tw: f32 = @floatFromInt(sheet.width);
    const th: f32 = @floatFromInt(sheet.height);
    const cell = if (sword) rect(0, 0, tw, th) else rect(tw / 2 * @as(f32, @floatFromInt(i % 2)) + 2, th / 3 * @as(f32, @floatFromInt(i / 2)) + 2, tw / 2 - 4, th / 3 - 4);
    var bounds = cover(r, cell, tw, th, 1 + 0.04 * lit);
    const focus: f32 = switch (which) {
        .combat => 0.92,
        .battle => 0.6,
        .drone => 0.58,
        .sword => 0.53,
        .badminton => 0.71,
        else => 0.5,
    };
    bounds.x -= (focus - 0.5) * @max(0, bounds.width * cell.width / tw - r.width);
    slant.textureConvex(mask, sheet, bounds, fade(rl.WHITE, a));
    return true;
}

fn tileFace(l: Layout, slot: Slot, on: bool, a: f32) void {
    const r = slot.r;
    const s = l.s;
    const path = modeFrame(l, r);
    const low = r.y + r.height;
    const band = rect(r.x, r.y + r.height * 0.53, r.width - 5.3 * s, r.height * 0.47);
    slant.fillConvex(slant.slab(band, 4.7 * s, 2.5 * s), Paint.down(band.y, low, fade(shade, 0), fade(shade, 0.98 * a)));
    if (on) {
        slant.stroke(path, 3 * s, Paint.solid(fade(ember, a)));
        const x = r.x + r.width;
        slant.fillConvex(slant.rounded(&.{ pt(x - 35 * s, r.y), pt(x, r.y), pt(x - 2.4 * s, r.y + 26 * s), pt(x - 37.4 * s, r.y + 26 * s) }, 2 * s), Paint.solid(fade(ember, a)));
        theme.iconWeighted(.check, x - 18 * s, r.y + 12 * s, 16 * s, 3 * s, fade(deep, a));
    } else {
        slant.stroke(path, @max(1, s), Paint.down(r.y, low, fade(white, 0.52 * a), fade(pale, 0.12 * a)));
    }
    if (slot.lit > 0.01) slant.stroke(modeFrame(l, theme.grow(r, 2 * s)), 2 * s, Paint.solid(fade(white, slot.lit * a)));
}

fn tileName(l: Layout, r: rl.Rectangle, name: [:0]const u8, a: f32) void {
    const s = l.s;
    const cy = r.y + r.height - 17 * s;
    const room = r.width - 24 * s;
    const cx = r.x + r.width / 2 - 3.5 * s;
    textMid(theme.heavy, name, cx, cy + 1.4 * s, 13 * s, room, fade(shade, 0.9 * a));
    textMid(theme.heavy, name, cx, cy, 13 * s, room, fade(white, a));
}

fn setup(l: Layout, slots: *const Slots, a: f32) void {
    const s = l.s;
    const map = slots.get(.map);
    const network = slots.get(.online);
    const r = map.r;
    glass(l, r, map.lit, a);
    glass(l, network.r, network.lit, a);
    const cy = r.y + r.height / 2;
    theme.iconWeighted(.map, r.x + 24 * s, cy, 22 * s, 2.2 * s, fade(white, a));
    text(theme.bold, "Map & rules", r.x + 47 * s, cy - 10 * s, 12.5 * s, r.width - 82 * s, fade(white, a));
    text(theme.body, card.note, r.x + 47 * s, cy + 11 * s, 10 * s, r.width - 82 * s, fade(pale, a));
    theme.iconWeighted(.chevron, r.x + r.width - 19 * s, cy, 15 * s, 2.4 * s, fade(white, a));
    const net_r = network.r;
    theme.iconWeighted(.signal, net_r.x + 25 * s, cy, 21 * s, 2.4 * s, fade(kit.mint, a));
    text(theme.heavy, "ONLINE", net_r.x + 45 * s, cy, 11 * s, net_r.width - 55 * s, fade(white, a));
}

fn play(l: Layout, slot: Slot, a: f32) void {
    const s = l.s;
    const r = slot.r;
    const top = r.y;
    const low = top + r.height;
    const right = r.x + r.width;
    const cy = (top + low) / 2;
    const seam = r.x + 174 * s;
    const angle = 22 * s;
    const path = slant.slab(r, 0, 5 * s);
    const photo = rect(seam - angle, top, right - seam + angle, r.height);
    const mask = slant.slab(photo, 0, 5 * s);
    slant.fillConvex(slant.slab(rect(r.x, r.y + 4 * s, r.width, r.height), 0, 5 * s), Paint.solid(fade(rgb(0x752a1a), 0.94 * a)));
    slant.fillConvex(path, Paint.solid(fade(deep, a)));
    if (card.map) |m| {
        if (mapselect.thumb(m)) |tex| {
            const tw: f32 = @floatFromInt(tex.width);
            const th: f32 = @floatFromInt(tex.height);
            slant.textureConvex(mask, tex, cover(photo, rect(0, 0, tw, th), tw, th, 1 + 0.025 * slot.lit), fade(rl.WHITE, a));
        }
    }
    slant.fillConvex(mask, Paint.down(top, low, fade(deep, 0.1 * a), fade(deep, 0.97 * a)));
    const start = slant.rounded(&.{ pt(r.x, top), pt(seam, top), pt(seam - angle, low), pt(r.x, low) }, 5 * s);
    slant.fillConvex(start, Paint.down(top, low, fade(mix(rgb(0xff9347), white, slot.lit * 0.3), a), fade(mix(ember, rgb(0xff823a), slot.lit), a)));
    slant.fillConvex(slant.Path.from(&.{ pt(seam - 2 * s, top), pt(seam + 3 * s, top), pt(seam - angle + 3 * s, low), pt(seam - angle - 2 * s, low) }), Paint.solid(fade(white, a)));
    slant.stroke(path, (1.6 + slot.lit * 1.4) * s, Paint.solid(fade(mix(rgb(0xffb78a), white, slot.lit), a)));
    const play_center = r.x + (seam - r.x - angle / 2) / 2;
    textMid(theme.heavy, "PLAY", play_center, cy, 36 * s, 125 * s, fade(deep, a));
    const x = seam + 13 * s;
    const room = right - x - 11 * s;
    const name = tiles[@backingInt(mode())].name;
    text(theme.heavy, name, x, cy, 19 * s, room, fade(white, a));
    theme.iconWeighted(.pin, x + 6 * s, cy + 28 * s, 14 * s, 2 * s, fade(kit.mint, a));
    text(theme.bold, if (card.name.len == 0) "Choose map" else card.name, x + 20 * s, cy + 28 * s, 12.5 * s, room - 20 * s, fade(white, a));
    if (slot.lit > 0.01) slant.stroke(slant.slab(theme.grow(r, 3 * s), 0, 6 * s), 2 * s, Paint.solid(fade(white, slot.lit * a)));
}

fn equipment(l: Layout, slot: Slot, gun: bool, a: f32) void {
    const r = slot.r;
    const s = l.s;
    const cy = r.y + r.height / 2;
    const edge = r.x + r.width;
    const width = if (gun) 141 * s else 122 * s;
    glass(l, r, slot.lit, a);
    const sheen = slant.slab(theme.grow(r, -1.2 * s), 0, 4 * s);
    slant.fillConvex(sheen, Paint.across(edge - width, edge, fade(pale, 0), fade(pale, 0.52 * a)));
    if (gun) {
        if (gear.gun) |t| {
            const src = rect(0, 0, @floatFromInt(t.width), -@as(f32, @floatFromInt(t.height)));
            rl.DrawTexturePro(t, src, rect(edge - width - 8 * s, cy - width / 4, width, width / 2), pt(0, 0), 0, fade(rl.WHITE, a));
        }
    } else {
        garage.picture(gear.ride, rect(edge - width - 11 * s, r.y + 6 * s, width, r.height - 12 * s), a);
    }
    const note = if (gun) gear.gun_name else if (gear.ride < shared.vehicle.count) shared.vehicle.specs[gear.ride].name else "";
    text(theme.heavy, if (gun) "LOADOUT" else "GARAGE", r.x + 13 * s, cy - 11 * s, 11.5 * s, 76 * s, fade(white, a));
    text(theme.body, note, r.x + 13 * s, cy + 12 * s, 10 * s, 76 * s, fade(pale, a));
}

pub fn draw(sel: *Choice) ?Choice {
    const l = layout();
    const s = l.s;
    const a = theme.reveal(1).a;
    var slots = place(l);
    var chosen: ?Choice = null;
    for (std.enums.values(Choice)) |c| {
        const slot = slots.getPtr(c);
        const feel = theme.touched(theme.tag("home", @backingInt(c)), slot.r, sel.* == c and l.v.keyed());
        if (feel.click) {
            sel.* = c;
            chosen = c;
        } else if (feel.hot and !l.v.touch and theme.settled()) {
            sel.* = c;
        }
        slot.lit = feel.lit;
        slot.r = theme.grow(slot.r, -2 * s * feel.sunk);
    }
    const skyline = l.top + 70 * s;
    const floor = l.bottom - (film_h + 24) * s;
    slant.fillConvex(slant.slab(rect(0, 0, l.v.w, skyline), 0, 0), Paint.down(0, skyline, fade(shade, 0.55 * a), fade(shade, 0)));
    slant.fillConvex(slant.slab(rect(0, floor, l.v.w, l.v.h - floor), 0, 0), Paint.down(floor, l.v.h, fade(shade, 0), fade(shade, 0.92 * a)));
    mark(l, a);
    topbar(l, &slots, a);
    account(l, slots.get(.profile), a);
    equipment(l, slots.get(.loadout), true, a);
    equipment(l, slots.get(.garage), false, a);
    setup(l, &slots, a);
    play(l, slots.get(.play), a);
    for (tiles, 0..) |t, i| picture(l, slots.get(t.choice).r, i, slots.get(t.choice).lit, a);
    for (tiles) |t| tileFace(l, slots.get(t.choice), t.mode == mode(), a);
    for (tiles) |t| tileName(l, slots.get(t.choice).r, t.name, a);
    const from = l.left + (249 + 6) * s;
    const to = l.right - (column + 6) * s;
    menustage.area = rect(from, l.top, to - from, floor - l.top);
    return chosen;
}
