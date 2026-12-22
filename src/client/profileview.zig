const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const profile = @import("profile.zig");
const netblock = @import("netblock.zig");
const net = @import("net.zig");
const settings = @import("settings.zig");
const soldier = @import("soldier.zig");
const menustage = @import("menustage.zig");
const kit = @import("kit.zig");
const slant = @import("slant.zig");
const homeview = @import("homeview.zig");
const frame = @import("frame.zig");
const portrait = @import("portrait.zig");

const stats = shared.profile;
const wire = shared.net;
const View = theme.View;
const tones = theme.tones;

pub const Action = enum { none, back, login, retry, settings, logout };

pub const Tab = enum { overview, character, guns };

pub const Nav = struct {
    dx: i32 = 0,
    dy: i32 = 0,
    ok: bool = false,
    back: bool = false,
};

const tab_names = [_][:0]const u8{ "Overview", "Character", "Guns" };
const theatres: [settings.character_count][:0]const u8 = .{ "Street", "Jungle", "Frontier", "Alpine", "Circuit", "Industrial", "Night city", "Night city", "Industrial", "Coast", "Arctic", "Forest", "Desert" };
const operator_count = settings.character_count;
const operator_row = soldier.part_names.len;
const swatch_count = soldier.swatches.len + 1;

pub var tab: Tab = .overview;
pub var in_content = false;
var entering = false;
var steering = false;
var cur_row: usize = 0;
var cur_col: usize = 0;
pub var scroll: f32 = 0;
var drag_from: ?f32 = null;
var drag_start: f32 = 0;
var follow = false;
var leaving = false;
var open_part: ?usize = null;
var on_picture = false;
var backing: Backing = .{};

pub fn open() void {
    select(.overview);
    scroll = 0;
    menustage.drag_yaw = 0;
}

var text: [20][48]u8 = undefined;

fn z(slot: usize, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(&text[slot], fmt, args, 0) catch "";
}

fn reasonText(r: ?wire.Reason) [:0]const u8 {
    const why = r orelse return "Check the connection and try again";

    return switch (why) {
        .bad_login => "Wrong password for that name",
        .locked => "Too many tries, wait a few minutes",
        .no_login => "Sign in again",
        .bad_name => "Name needs 2 to 12 letters or digits",
        .bad_pass => "Password needs at least 6 characters",
        .bad_version => "Server runs a different game version",
        .busy => "Server is busy, try again",
        else => "Server refused",
    };
}

fn needsLogin() bool {
    if (!profile.signedIn()) return true;

    const why = profile.reason orelse return false;

    return profile.state == .failed and (why == .bad_login or why == .bad_name or why == .bad_pass or why == .no_login);
}

fn cutOff() bool {
    return profile.state == .failed and profile.reason == null and netblock.blocked;
}

pub fn loginError() ?[:0]const u8 {
    return if (profile.reason == .bad_login) reasonText(.bad_login) else null;
}

pub fn primary() Action {
    if (portrait.picking) return .none;

    if (leaving) return .logout;

    if (needsLogin()) return .login;

    if (cutOff()) return .settings;

    if (profile.state == .failed) return .retry;

    return .none;
}

pub fn footer(v: View, keys: []const theme.Hint, pad: []const theme.Hint) void {
    theme.footer(v, keys, pad);
}

const Shell = struct {
    s: f32,
    card: rl.Rectangle,
    left: f32,
    right: f32,
    bottom: f32,
};

const Backing = struct {
    shell: Shell = .{ .s = 1, .card = .{ .x = 0, .y = 0, .width = 0, .height = 0 }, .left = 0, .right = 0, .bottom = 0 },
    slash: ?rl.Rectangle = null,
};

fn shell() Shell {
    const c = frame.chrome();
    const s = c.s;
    const foot: f32 = if (theme.screenView().keyed()) 66 else 52;

    return .{ .s = s, .card = c.card, .left = c.card.x + 30 * s, .right = c.card.x + c.card.width - 30 * s, .bottom = c.card.y + c.card.height - foot * s };
}

pub fn hintRow(v: View, keys: []const kit.Hint, pad: []const kit.Hint) void {
    if (!v.keyed()) return;

    const items = if (theme.pad_live) pad else keys;

    frame.footer(frame.chrome(), items, theme.reveal(4).a);
}

pub fn body(v: View) rl.Rectangle {
    const h = shell();
    const top = v.top + theme.headerHeight(v) + kit.pad(v);
    const bottom = @min(v.bottom, h.bottom);

    return .{ .x = v.left, .y = top, .width = v.width(), .height = bottom - top };
}

pub fn showsStage() bool {
    return tab != .guns;
}

fn face(k: f32) rl.Color {
    return theme.mix(kit.navy, theme.silver, k);
}

fn rect(x: f32, y: f32, w: f32, h: f32) rl.Rectangle {
    return .{ .x = x, .y = y, .width = w, .height = h };
}

fn plate(r: rl.Rectangle, cuts: [4]f32, inner: rl.Color, edge: rl.Color, thick: f32, a: f32) void {
    const path = frame.chamfer(frame.box(r), cuts);

    slant.fill(path, slant.Paint.solid(theme.fade(inner, a)));
    frame.outline(path, thick, theme.fade(edge, a));
}

fn ground() void {
    const v = theme.screenView();

    rl.DrawRectangleRec(rect(0, 0, v.w, v.h), kit.dusk);
    frame.page(frame.chrome(), 1);
}

fn paintBehind() void {
    const h = backing.shell;
    const s = h.s;

    ground();

    const r = backing.slash orelse return;
    const foot = r.y + r.height;
    const wide = r.width * 0.27;
    const lean = r.width * 0.56;

    frame.slash(r.x + r.width * 0.62, r.y, wide, r.height, -lean, theme.mix(kit.navy, kit.yellow, 0.62));
    frame.slash(r.x + r.width * 0.95, r.y + r.height * 0.2, 14 * s, foot - r.y - r.height * 0.2, -lean * 0.8, theme.mix(kit.navy, kit.yellow, 0.34));
    frame.slash(r.x + r.width * 0.34, r.y, r.width * 0.16, r.height, -lean, face(0.045));
}

fn header(h: Shell, sub: [:0]const u8) bool {
    const e = theme.reveal(0);
    const c = frame.chrome();
    const clicked = frame.back(c, e);

    frame.heading(c, c.titleX(), "PROFILE", sub, 360 * c.s, e);

    switch (tab) {
        .overview => {},
        .character => characterTabs(h, e),
        .guns => gunTabs(h, e),
    }

    return clicked;
}

fn tabSlot(h: Shell, i: usize, y: f32) rl.Rectangle {
    const w = 226 * h.s;
    const at: f32 = @floatFromInt(i);

    return rect(@round(h.right - w * (@as(f32, tab_names.len) - at)), y, w, 56 * h.s);
}

fn characterTabs(h: Shell, e: theme.Reveal) void {
    for (tab_names, 0..) |name, i| {
        var r = e.move(tabSlot(h, i, h.card.y + 46 * h.s));
        const click = theme.press(theme.tag("ptab", i), kit.hit(r));

        r.width -= 2 * h.s;
        frame.tab(r, h.s, name, .{ .on = @backingInt(tab) == i, .hover = kit.hovering(r) }, e.a);

        if (click) select(@fromBackingInt(@intCast(i)));
    }
}

fn gunTabs(h: Shell, e: theme.Reveal) void {
    const s = h.s;
    const first = tabSlot(h, 0, h.card.y + 36 * s);
    const strip = e.move(rect(first.x, first.y, h.right - first.x, first.height));

    plate(strip, @splat(8 * s), face(0.04), face(0.12), 1.5 * s, e.a);

    for (tab_names, 0..) |name, i| {
        const r = e.move(tabSlot(h, i, first.y));
        const on = @backingInt(tab) == i;
        const hover = kit.hovering(r);
        const click = theme.press(theme.tag("ptab", i), kit.hit(r));

        if (on) {
            plate(r, @splat(8 * s), face(0.1), face(0.18), 1.5 * s, e.a);
            frame.slash(r.x + 5 * s, r.y + r.height - 5 * s, r.width - 12 * s, 5 * s, 2 * s, theme.fade(kit.yellow, e.a));
        } else if (hover) {
            frame.cut(r, 8 * s, theme.fade(face(0.08), e.a));
        }

        frame.centred(theme.bold, name, r.x + r.width / 2, r.y + r.height / 2, 19 * s, r.width - 24 * s, theme.fade(if (on or hover) kit.cream else kit.muted, e.a));

        if (click) select(@fromBackingInt(@intCast(i)));
    }
}

pub fn select(which: Tab) void {
    tab = which;
    in_content = which != .overview;
    entering = false;
    steering = false;
    cur_row = 0;
    cur_col = chosenIn(0);
    follow = true;
    leaving = false;
    open_part = null;
    on_picture = false;
    portrait.close();
}

fn pictureKeys(keys: *Nav) void {
    if (on_picture) {
        if (keys.ok) portrait.show();
        if (keys.dx != 0 or keys.dy > 0) on_picture = false;

        keys.ok = false;
        keys.dy = 0;
    } else if (keys.dy < 0 and !leaving) {
        on_picture = true;
    }
}

pub fn draw(v: View, nav: Nav) Action {
    const showing = profile.state == .ready or (profile.state == .waiting and profile.card.totals.joined != 0 and std.ascii.eqlIgnoreCase(wire.nameSlice(&profile.card.name), net.nameText()));
    var keys = nav;
    const live = theme.pointer;

    if (portrait.picking) {
        portrait.steer(keys.dx, keys.dy, keys.ok, keys.back);
        theme.pointer = .{};
        keys = .{};
    }

    if (!showing or tab != .overview) on_picture = false;

    if (entering) {
        entering = false;
        in_content = true;
        steering = true;
        cur_row = 0;
        cur_col = chosenIn(0);
        keys = .{};
    }

    if (!in_content) {
        if (showing and tab == .overview) pictureKeys(&keys);

        if (keys.dx != 0) tab = @fromBackingInt(@intCast(@mod(@as(i32, @backingInt(tab)) + keys.dx, @as(i32, tab_names.len))));

        entering = (tab == .character and (keys.ok or keys.dy > 0)) or (tab == .guns and keys.ok);

        if (keys.dx != 0 or keys.dy < 0) leaving = false;

        if (keys.dy > 0 and tab == .overview and profile.signedIn()) leaving = true;
    } else if (keys.back) {
        if (open_part == null) in_content = false;

        open_part = null;
        keys = .{};
    }

    const h = shell();

    if (tab == .guns) ground();

    const sub: [:0]const u8 = switch (tab) {
        .overview => if (showing) "Your combat record" else "",
        .character => "Operator and colours",
        .guns => "Weapons you start with",
    };
    var out: Action = if (header(h, sub) or (!in_content and keys.back)) .back else .none;

    switch (tab) {
        .overview => {
            const area = overview(h);

            if (showing) {
                card(h, area);

                if (portrait.picking) {} else if (on_picture) {
                    hintRow(v, &.{ .{ .key = "Enter", .label = "Change picture" }, .{ .key = "Down", .label = "Cancel" }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = "Change picture" }, .{ .key = "D-pad down", .label = "Cancel" }, .{ .key = "B", .label = "Back" } });
                } else if (leaving) {
                    hintRow(v, &.{ .{ .key = "Enter", .label = "Log out" }, .{ .key = "Up", .label = "Cancel" } }, &.{ .{ .key = "A", .label = "Log out" }, .{ .key = "D-pad up", .label = "Cancel" } });
                } else {
                    hintRow(v, &.{ .{ .key = "Left / Right", .label = "Tabs" }, .{ .key = "Up", .label = "Picture" }, .{ .key = "Down", .label = "Log out" }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "D-pad", .label = "Tabs, up for picture, down to log out" }, .{ .key = "B", .label = "Back" } });
                }
            } else if (message(v, h, area)) |a| {
                out = a;
            }

            if (sideNav(v, h)) out = .logout;
        },
        .character => {
            if (in_content) steer(keys);

            character(v, h);

            if (in_content) {
                hintRow(v, &.{ .{ .key = "Arrows", .label = "Choose" }, .{ .key = "Esc", .label = "Tabs" } }, &.{ .{ .key = "D-pad", .label = "Choose" }, .{ .key = "B", .label = "Tabs" } });
            } else {
                openHint(v);
            }
        },
        .guns => if (!in_content) openHint(v),
    }

    theme.pointer = live;
    portrait.paint();

    if (portrait.picking) menustage.area = rect(0, 0, 0, 0);

    menustage.behind = &paintBehind;
    menustage.scenic = false;
    backing.shell = h;

    return out;
}

fn openHint(v: View) void {
    hintRow(v, &.{ .{ .key = "Enter", .label = "Open" }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = "Open" }, .{ .key = "B", .label = "Back" } });
}

fn chosenIn(row: usize) usize {
    if (row == operator_row) return settings.character;

    return @min(soldier.swatchOf(settings.outfit(), row), swatch_count - 1);
}

fn steer(nav: Nav) void {
    if (nav.dx != 0 or nav.dy != 0 or nav.ok) {
        steering = true;
        open_part = null;
    }

    if (nav.dy < 0 and cur_row == 0) {
        in_content = false;

        return;
    }

    if (nav.dy != 0) {
        cur_row = @intCast(std.math.clamp(@as(i32, @intCast(cur_row)) + nav.dy, 0, @as(i32, operator_row)));
        cur_col = chosenIn(cur_row);
        follow = true;

        return;
    }

    if (nav.dx == 0 and !nav.ok) return;

    const width: usize = if (cur_row == operator_row) operator_count else swatch_count;

    cur_col = @intCast(std.math.clamp(@as(i32, @intCast(cur_col)) + nav.dx, 0, @as(i32, @intCast(width - 1))));
    follow = true;

    if (cur_row == operator_row) {
        pickOperator(cur_col);
    } else {
        pickSwatch(cur_row, @intCast(cur_col));
    }
}

fn pickOperator(i: usize) void {
    if (settings.character == i) return;

    settings.character = @intCast(i);
    settings.save();
}

fn pickSwatch(part: usize, swatch: u8) void {
    const c = &settings.colors[settings.character];
    const next = soldier.withSwatch(c.*, part, swatch);

    if (next == c.*) return;

    c.* = next;
    settings.save();
}

fn rowFocused(v: View, row: usize) bool {
    return in_content and steering and cur_row == row and v.keyed();
}

fn operatorStrip(h: Shell) rl.Rectangle {
    const tall = 106 * h.s;

    return rect(h.left, h.bottom - tall, h.right - h.left, tall);
}

fn partsLeft(h: Shell) f32 {
    return @round(h.card.x + h.card.width * 0.33);
}

pub fn stand(v: View) ?homeview.Stand {
    const h = shell();
    const foot = operatorStrip(h).y - 40 * h.s;
    const head = @max(v.top, h.card.y + 112 * h.s);

    return .{ .feet = .{ .x = (h.left + partsLeft(h)) / 2 - 14 * h.s, .y = foot }, .height = foot - head };
}

fn pose(h: Shell, x: f32, width: f32, top: f32, bottom: f32) f32 {
    const v = theme.screenView();
    const tall = bottom - top;
    const room = @min(tall / 1.12, (width + 30 * h.s) / 0.6);
    const y = @round(top + (tall - room * 1.12) / 2);

    menustage.x_frac = (x + width / 2) / v.w;
    menustage.top_px = y;
    menustage.bottom_px = v.h - y - room;
    menustage.area = rect(x, top, width, tall);

    return y + room;
}

fn partRect(h: Shell, p: usize) rl.Rectangle {
    const s = h.s;
    const count: f32 = soldier.part_names.len;
    const between = 14 * s;
    const top = h.card.y + 124 * s;
    const room = operatorStrip(h).y - 44 * s - top;
    const tall = @floor(@min(118 * s, (room - between * (count - 1)) / count));
    const first = top + @round((room - tall * count - between * (count - 1)) / 2);
    const x = partsLeft(h);

    return rect(x, first + (tall + between) * @as(f32, @floatFromInt(p)), h.right - x, tall);
}

fn dropRect(h: Shell, row: rl.Rectangle) rl.Rectangle {
    const tall = @min(60 * h.s, row.height - 16 * h.s);

    return rect(row.x + row.width * 0.23, @round(row.y + (row.height - tall) / 2), row.width * 0.23, tall);
}

fn listRect(h: Shell, p: usize) rl.Rectangle {
    const s = h.s;
    const box = dropRect(h, partRect(h, p));
    const wide = 3 * 232 * s + 16 * s;
    const tall = 4 * 62 * s + 16 * s;
    const x = @min(box.x, h.right - wide);
    const below = box.y + box.height + 8 * s;
    const y = if (below + tall <= h.card.y + h.card.height - 12 * s) below else @max(h.card.y + 12 * s, box.y - 8 * s - tall);

    return rect(x, y, wide, tall);
}

fn character(v: View, h: Shell) void {
    const s = h.s;
    const strip = operatorStrip(h);
    const x = partsLeft(h);

    backing.slash = null;
    _ = pose(h, h.left, x - h.left - 16 * s, h.card.y + 70 * s, strip.y - 30 * s);

    for (0..soldier.part_names.len) |p| {
        const e = theme.reveal(1 + @as(f32, @floatFromInt(p)) * 0.4);

        partPanel(v, h, e.move(partRect(h, p)), p, e.a);
    }

    operators(v, h);
    shadeList(h);
}

fn shadeColor(k: usize) rl.Color {
    const c = soldier.swatches[k - 1].rgb;

    return .{ .r = @intFromFloat(c[0] * 255), .g = @intFromFloat(c[1] * 255), .b = @intFromFloat(c[2] * 255), .a = 255 };
}

fn shadeName(k: usize) [:0]const u8 {
    return if (k == 0 or k > soldier.swatches.len) "Default" else soldier.swatches[k - 1].name;
}

fn partPanel(v: View, h: Shell, r: rl.Rectangle, p: usize, a: f32) void {
    const s = h.s;
    const mid = r.y + r.height / 2;
    const chosen = soldier.swatchOf(settings.outfit(), p);
    const focused = rowFocused(v, p);
    const box = dropRect(h, r);
    const drop_hit = kit.hit(box);
    const lit = open_part == p or kit.hovering(drop_hit) or (focused and cur_col == 0);

    plate(r, .{ 14 * s, 5 * s, 14 * s, 5 * s }, face(0.04), if (focused) kit.yellow else face(0.12), if (focused) 3 * s else 1.5 * s, a);
    frame.text(theme.body, soldier.part_names[p], r.x + 24 * s, mid, 19 * s, box.x - r.x - 36 * s, theme.fade(if (focused) kit.yellow else kit.cream, a));
    plate(box, @splat(8 * s), face(if (lit) 0.1 else 0.02), if (open_part == p or (focused and cur_col == 0)) kit.yellow else face(0.22), 1.5 * s, a);
    frame.text(theme.bold, shadeName(chosen), box.x + 18 * s, mid, 17 * s, box.width - 64 * s, theme.fade(kit.cream, a));
    theme.icon(.down, box.x + box.width - 26 * s, mid, @round(28 * s), theme.fade(kit.cream, a));

    if (theme.press(theme.tag("shade", p), drop_hit)) {
        open_part = if (open_part == p) null else p;
        cur_row = p;
        cur_col = chosen;
        in_content = true;
        steering = false;
    }

    const count: f32 = swatch_count - 1;
    const from = box.x + box.width + 18 * s;
    const step = (r.x + r.width - 14 * s - from) / count;
    const side = @round(@min(step - 9 * s, @min(50 * s, r.height - 28 * s)));

    for (1..swatch_count) |k| {
        const at = from + step * @as(f32, @floatFromInt(k - 1));
        const tile = rect(@round(at + (step - side) / 2), @round(mid - side / 2), side, side);

        if (theme.press(theme.tag("swatch", p * 16 + k), rect(at, r.y, step, r.height))) {
            cur_row = p;
            cur_col = k;
            in_content = true;
            steering = false;
            pickSwatch(p, @intCast(k));
        }

        if (chosen == k) frame.cut(theme.grow(tile, 4.5 * s), 9 * s, theme.fade(kit.yellow, a));
        if (chosen == k) frame.cut(theme.grow(tile, 1.5 * s), 7 * s, theme.fade(kit.navy, a));

        plate(tile, @splat(6 * s), shadeColor(k), face(0.28), 1.5 * s, a);
    }
}

fn shadeList(h: Shell) void {
    const p = open_part orelse return;
    const s = h.s;
    const r = listRect(h, p);
    const box = kit.hit(dropRect(h, partRect(h, p)));
    const chosen = soldier.swatchOf(settings.outfit(), p);

    if (theme.pointer.pressed and !theme.pointer.over(r) and !theme.pointer.over(box)) {
        open_part = null;

        return;
    }

    _ = theme.press(theme.tag("shade-sheet", 0), r);
    plate(r, @splat(12 * s), face(0.06), kit.cream, 2 * s, 1);

    for (0..swatch_count) |k| {
        const item = rect(r.x + 8 * s + 232 * s * @as(f32, @floatFromInt(k % 3)), r.y + 8 * s + 62 * s * @as(f32, @floatFromInt(k / 3)), 232 * s, 62 * s);
        const mid = item.y + item.height / 2;
        const tile = rect(item.x + 16 * s, mid - 15 * s, 30 * s, 30 * s);
        const hover = kit.hovering(item);

        if (chosen == k or hover) plate(theme.grow(item, -3 * s), @splat(8 * s), face(0.13), if (chosen == k) kit.yellow else face(0.22), 2 * s, 1);

        if (k == 0) {
            plate(tile, @splat(6 * s), face(0.02), face(0.4), 1.5 * s, 1);
        } else {
            plate(tile, @splat(6 * s), shadeColor(k), face(0.28), 1.5 * s, 1);
        }

        frame.text(theme.bold, shadeName(k), item.x + 60 * s, mid, 16 * s, item.width - 72 * s, kit.cream);

        if (theme.press(theme.tag("shade-item", k), item)) {
            cur_col = k;
            pickSwatch(p, @intCast(k));
            open_part = null;
        }
    }
}

fn operators(v: View, h: Shell) void {
    const s = h.s;
    const strip = operatorStrip(h);
    const gap = 8 * s;
    const count: f32 = operator_count;
    const least = @max(138 * s, kit.reach(v) * 1.4);
    const even = (strip.width - gap * (count - 1)) / count;
    const shown = @max(1, @floor(strip.width / (least + gap) - 0.5));
    const w = @floor(if (even < least) (strip.width - gap * shown) / (shown + 0.5) else @min(250 * s, even));
    const end = @max(0, w * count + gap * (count - 1) - strip.width);
    const e = theme.reveal(2.5);
    const covered = if (open_part) |p| theme.pointer.over(listRect(h, p)) else false;
    const inside = theme.pointer.over(strip) and !covered;

    frame.text(theme.body, "Operator", strip.x, strip.y - 21 * s + e.dy, 15 * s, strip.width, theme.fade(if (rowFocused(v, operator_row)) kit.yellow else kit.muted, e.a));

    if (follow) {
        const at = (w + gap) * @as(f32, @floatFromInt(settings.character));

        scroll = @max(@min(scroll, at - w * 0.5 - gap), at + w * 1.5 + gap - strip.width);
        follow = false;
    }

    if (inside) scroll -= (rl.GetMouseWheelMove() + rl.GetMouseWheelMoveV().x) * 96 * s;

    if (theme.pointer.pressed and inside) {
        drag_from = theme.pointer.at.x;
        drag_start = scroll;
    }

    if (drag_from) |from| {
        const moved = theme.pointer.at.x - from;

        if (end > 0 and @abs(moved) > 12 * s) {
            theme.disarm();
            scroll = drag_start - moved;
        }

        if (!theme.pointer.down) drag_from = null;
    }

    scroll = std.math.clamp(scroll, 0, end);

    const edge = 4 * s;

    rl.BeginScissorMode(@intFromFloat(strip.x - edge), @intFromFloat(strip.y - edge), @intFromFloat(strip.width + edge * 2), @intFromFloat(strip.height + edge * 2 + e.dy));
    defer rl.EndScissorMode();

    for (0..operator_count) |i| {
        const r: rl.Rectangle = .{ .x = @round(strip.x + (w + gap) * @as(f32, @floatFromInt(i)) - scroll), .y = strip.y + e.dy, .width = w, .height = strip.height };

        if (r.x > strip.x + strip.width or r.x + w < strip.x) continue;

        if (inside and theme.press(theme.tag("operator", i), r)) {
            cur_row = operator_row;
            cur_col = i;
            in_content = true;
            steering = false;
            pickOperator(i);
        }

        operatorCard(v, h, r, i, e.a);
    }
}

fn operatorCard(v: View, h: Shell, r: rl.Rectangle, i: usize, a: f32) void {
    const s = h.s;
    const on = settings.character == i;
    const lean = 16 * s;
    const path = frame.chamfer(frame.leaning(r, lean), @splat(9 * s));
    const hover = kit.hovering(r);
    const inner = if (on) theme.mix(kit.navy, kit.yellow, 0.2) else face(if (hover) 0.1 else 0.045);
    const edge = if (!on) face(0.16) else if (rowFocused(v, operator_row)) theme.mix(kit.yellow, kit.cream, 0.2) else kit.yellow;
    const cx = r.x + r.width / 2;
    const room = r.width - lean - 14 * s;

    slant.fill(path, slant.Paint.solid(theme.fade(inner, a)));

    if (on) {
        const right = r.x + r.width;
        const foot = r.y + r.height;

        frame.shape(&.{ frame.at(right - lean + 1 * s, foot - 32 * s), frame.at(right - lean - 9 * s, foot - 4 * s), frame.at(right - lean - 34 * s, foot - 4 * s) }, theme.fade(kit.yellow, a));
    }

    frame.outline(path, if (on) 3.5 * s else 1.5 * s, theme.fade(edge, a));
    frame.centred(theme.bold, soldier.look_names[i], cx, r.y + r.height * 0.36, 19 * s, room, theme.fade(kit.cream, a));
    frame.centred(theme.body, theatres[i], cx, r.y + r.height * 0.68, 14 * s, room, theme.fade(if (on) kit.cream else kit.muted, a));
}

fn rifle(x: f32, cy: f32, w: f32, color: rl.Color) void {
    const k = w / 48;
    const y = cy - 12 * k;
    const parts = [_][]const [2]f32{
        &.{ .{ 0, 10 }, .{ 10, 7.5 }, .{ 13, 8 }, .{ 13, 12.5 }, .{ 10, 13 }, .{ 2, 17.5 }, .{ 0, 16.5 } },
        &.{ .{ 12.5, 7.5 }, .{ 31, 7.5 }, .{ 31, 12.5 }, .{ 12.5, 12.5 } },
        &.{ .{ 16, 12 }, .{ 20, 12 }, .{ 17.5, 19.5 }, .{ 13.8, 18.5 } },
        &.{ .{ 23, 12 }, .{ 28.5, 12 }, .{ 29.5, 16 }, .{ 32.5, 20.5 }, .{ 28, 22 }, .{ 24.5, 17 } },
        &.{ .{ 31.5, 8 }, .{ 38, 8 }, .{ 38, 11.5 }, .{ 31.5, 11.5 } },
        &.{ .{ 38, 8.8 }, .{ 48, 8.8 }, .{ 48, 10.4 }, .{ 38, 10.4 } },
        &.{ .{ 43, 5 }, .{ 44.8, 5 }, .{ 45.6, 9 }, .{ 42.4, 9 } },
        &.{ .{ 17, 5 }, .{ 24, 5 }, .{ 24, 6.6 }, .{ 17, 6.6 } },
    };

    for (parts) |points| {
        var path: frame.Path = .{};

        for (points) |p| path.add(frame.at(x + p[0] * k, y + p[1] * k));

        slant.fill(path, slant.Paint.solid(color));
    }
}

const nav_names = [_][:0]const u8{ "Overview", "Character", "Guns", "Log out" };
const nav_icons = [_]?theme.Icon{ .home, .person, null, .exit };

fn navRect(h: Shell, i: usize) rl.Rectangle {
    const s = h.s;
    const top = h.card.y + 132 * s;
    const between = 14 * s;
    const tall = @round(@min(76 * s, (h.bottom - top - between * 3) / 4));

    return rect(h.left, top + (tall + between) * @as(f32, @floatFromInt(i)), 250 * s, tall);
}

fn navItem(h: Shell, r: rl.Rectangle, i: usize, on: bool, focused: bool, hover: bool, a: f32) void {
    const s = h.s;
    const corners = [4]frame.Point{ frame.at(r.x, r.y), frame.at(r.x + r.width, r.y), frame.at(r.x + r.width - r.height * 0.42, r.y + r.height), frame.at(r.x, r.y + r.height) };
    const path = frame.chamfer(corners, @splat(8 * s));
    const mid = r.y + r.height / 2;
    const bright = on or focused or hover;
    const mark = theme.fade(if (on or focused) kit.yellow else kit.cream, a);

    slant.fill(path, slant.Paint.solid(theme.fade(face(if (on) 0.11 else if (hover) 0.08 else 0.045), a)));

    if (on) frame.shape(&.{ frame.at(r.x, r.y + 8 * s), frame.at(r.x + 6 * s, r.y + 2 * s), frame.at(r.x + 6 * s, r.y + r.height - 2 * s), frame.at(r.x, r.y + r.height - 8 * s) }, theme.fade(kit.yellow, a));

    frame.outline(path, if (focused) 3 * s else 1.5 * s, theme.fade(if (focused) kit.yellow else face(if (on) 0.2 else 0.09), a));

    if (nav_icons[i]) |icon| {
        theme.icon(icon, r.x + 40 * s, mid, @round(34 * s), mark);
    } else {
        rifle(r.x + 17 * s, mid, 46 * s, mark);
    }

    frame.text(theme.bold, nav_names[i], r.x + 76 * s, mid, 19 * s, r.width - 112 * s, theme.fade(if (bright) kit.cream else theme.mix(kit.cream, kit.muted, 0.45), a));
}

fn sideNav(v: View, h: Shell) bool {
    var out = false;
    var picked: ?usize = null;
    const count: usize = if (profile.signedIn()) nav_names.len else tab_names.len;

    for (0..count) |i| {
        const e = theme.reveal(0.5 + @as(f32, @floatFromInt(i)) * 0.3);
        const r = e.move(navRect(h, i));
        const reach = theme.grow(r, 7 * h.s);
        const logout = i == tab_names.len;
        const key = if (logout) theme.tag("logout", 0) else theme.tag("ptab", i);

        if (theme.press(key, reach)) {
            if (logout) out = true else picked = i;
        }

        navItem(h, r, i, !logout and @backingInt(tab) == i, logout and leaving and v.keyed(), kit.hovering(reach), e.a);
    }

    if (picked) |i| select(@fromBackingInt(@intCast(i)));

    return out;
}

fn overview(h: Shell) rl.Rectangle {
    const s = h.s;
    const wide = @round(h.card.width * 0.57);
    const area = rect(h.right - wide, h.card.y + 50 * s, wide, h.bottom - h.card.y - 50 * s);
    const from = navRect(h, 0).x + navRect(h, 0).width + 4 * s;
    const stage = area.x - 14 * s - from;
    const top = h.card.y + 108 * s;
    const feet = pose(h, from, stage, top, h.bottom);

    backing.slash = rect(from, top + 40 * s, stage, feet - top - 40 * s);

    return area;
}

fn choiceButton(h: Shell, key: u32, r: rl.Rectangle, label: [:0]const u8, solid: bool, focused: bool, a: f32) bool {
    const click = theme.press(key, kit.hit(r));
    const edge = if (focused) kit.yellow else if (solid) theme.mix(kit.yellow, kit.cream, 0.25) else kit.cream;

    frame.button(r, h.s, label, .{ .face = if (solid) kit.yellow else kit.navy, .ink = if (solid) kit.navy else kit.cream, .edge = edge, .cap = 19, .hover = kit.hovering(kit.hit(r)) }, a);

    return click;
}

fn message(v: View, h: Shell, area: rl.Rectangle) ?Action {
    const s = h.s;
    const e = theme.reveal(1);
    const gap = 16 * s;
    const inset = 30 * s;
    const pw = @round(@min(640 * s, area.width));
    const half = @floor((pw - inset * 2 - gap) / 2);
    const login = needsLogin();
    const failed = profile.state == .failed;
    const blocked = !login and cutOff();
    const title: [:0]const u8 = if (login) "Log in to see stats" else if (blocked) netblock.title else if (failed and profile.reason == null) "Server not reachable" else if (failed) "Could not load stats" else "Loading stats";
    const note: [:0]const u8 = loginError() orelse if (!profile.signedIn()) "Kills, levels and playtime live on your account" else if (blocked) netblock.note else if (failed) reasonText(profile.reason) else "Talking to the server";
    const bh = 66 * s;
    const art = 68 * s;
    const ph = 320 * s;
    const r = e.move(rect(@round(area.x + (area.width - pw) / 2), @round(area.y + (area.height - ph) / 2), pw, ph));
    const cx = r.x + pw / 2;
    const top = r.y + inset;
    const by = r.y + ph - bh - inset;
    var out: ?Action = null;

    plate(r, .{ 24 * s, 8 * s, 24 * s, 8 * s }, face(0.04), face(0.16), 2 * s, e.a);

    if (login or failed) {
        plate(rect(@round(cx - art / 2), top, art, art), @splat(10 * s), face(0.1), face(0.2), 1.5 * s, e.a);
        theme.icon(if (login) .rank else .signal, cx, top + art / 2, @round(36 * s), theme.fade(kit.cream, e.a));
    } else {
        theme.spinner(cx, top + art / 2, art / 2, theme.fade(kit.line, e.a), theme.fade(kit.cream, e.a));
    }

    frame.centred(theme.body, title, cx, top + art + 38 * s, 23 * s, pw - inset * 2, theme.fade(kit.cream, e.a));
    frame.centred(theme.body, note, cx, top + art + 78 * s, 16 * s, pw - inset * 2, theme.fade(kit.muted, e.a));

    const left = r.x + inset;

    if (login or failed) {
        const label: [:0]const u8 = if (login) "Log in" else if (blocked) netblock.action else "Retry";

        if (choiceButton(h, theme.tag("profile", 0), rect(left, by, half, bh), label, true, v.keyed() and !leaving, e.a)) out = if (login) .login else if (blocked) .settings else .retry;

        if (choiceButton(h, theme.tag("profile", 1), rect(left + half + gap, by, half, bh), "Back", false, false, e.a)) out = .back;

        hintRow(v, &.{ .{ .key = "Enter", .label = label }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = label }, .{ .key = "B", .label = "Back" } });
    } else {
        if (choiceButton(h, theme.tag("profile", 2), rect(left, by, pw - inset * 2, bh), "Back", false, false, e.a)) out = .back;

        hintRow(v, &.{.{ .key = "Esc", .label = "Back" }}, &.{.{ .key = "B", .label = "Back" }});
    }

    return out;
}

pub fn glass(r: rl.Rectangle, radius: f32, a: f32) void {
    theme.round(r, radius, theme.fade(theme.navy, 0.9 * a));
}

pub fn muted(a: f32) rl.Color {
    return theme.fade(theme.cream, 0.62 * a);
}

pub fn tier(level: u32) rl.Color {
    if (level < 10) return theme.bronze;

    if (level < 25) return theme.silver;

    if (level < 50) return kit.yellow;

    return kit.red;
}

pub fn levelChip(cx: f32, cy: f32, size: f32, level: u32, dark: bool, a: f32) void {
    const t = z(17, "{d}", .{level});

    theme.icon(.hexagon, cx, cy, size, theme.fade(if (dark) theme.night else tier(level), a));
    theme.center(theme.heavy, t, cx, cy, theme.fit(theme.heavy, t, size * 0.5, size * 0.66), theme.fade(if (dark) tier(level) else theme.navy, a));
}

fn headlines() [3]kit.Stat {
    const t = profile.card.totals;
    var g: [2][24]u8 = undefined;

    return .{
        .{ .label = "Kills", .value = z(5, "{s}", .{stats.grouped(&g[0], t.kills)}), .icon = .crosshair, .color = kit.yellow },
        .{ .label = "K/D ratio", .value = z(6, "{d:.2}", .{t.kdr()}), .icon = .ratio, .color = kit.cream },
        .{ .label = "Headshots", .value = z(7, "{s}", .{stats.grouped(&g[1], t.headshots)}), .icon = .target, .color = kit.yellow },
    };
}

fn details() [8]kit.Stat {
    const c = &profile.card;
    const t = c.totals;
    var g: [5][24]u8 = undefined;
    const rate = if (t.kills == 0) 0 else t.headshots * 100 / t.kills;

    return .{
        .{ .label = "Deaths", .value = z(8, "{s}", .{stats.grouped(&g[0], t.deaths)}), .icon = .heart, .color = kit.red },
        .{ .label = "Matches", .value = z(9, "{s}", .{stats.grouped(&g[1], t.matches)}), .icon = .flag, .color = kit.cream },
        .{ .label = "Playtime", .value = z(10, "{s}", .{stats.playtime(&g[2], t.seconds)}), .icon = .clock, .color = kit.yellow },
        .{ .label = "Best streak", .value = z(11, "{d}", .{t.best_streak}), .icon = .flame, .color = kit.yellow },
        .{ .label = "Headshot rate", .value = z(12, "{d}%", .{rate}), .icon = .target, .color = kit.yellow },
        .{ .label = "Total XP", .value = z(13, "{s}", .{stats.grouped(&g[3], t.xp())}), .icon = .star, .color = kit.yellow },
        .{ .label = "Logins", .value = z(14, "{s}", .{stats.grouped(&g[0], t.logins)}), .icon = .join, .color = kit.cream },
        .{ .label = "Last login", .value = z(15, "{s}", .{stats.ago(&g[4], c.now, t.last_login)}), .icon = .calendar, .color = kit.cream },
    };
}

var xp_buf: [48]u8 = undefined;

fn xpText() []const u8 {
    const p = profile.card.level(settings.offlineLevelPoints());
    return std.fmt.bufPrint(&xp_buf, "{d}% to next level", .{p.into}) catch "";
}

fn hexagon(cx: f32, cy: f32, tall: f32, round: f32, color: rl.Color) void {
    var points: [6]frame.Point = undefined;

    for (&points, 0..) |*p, i| {
        const turn = std.math.degreesToRadians(@as(f32, @floatFromInt(i)) * 60 - 90);

        p.* = frame.at(cx + @cos(turn) * tall / 2, cy + @sin(turn) * tall / 2);
    }

    slant.fill(slant.rounded(&points, round), slant.Paint.solid(color));
}

fn badge(h: Shell, cx: f32, cy: f32, tall: f32, level: u32, a: f32) void {
    const t = z(0, "{d}", .{level});
    const color = tier(level);

    hexagon(cx, cy, tall, 10 * h.s, theme.fade(color, a));
    hexagon(cx, cy, tall - 17 * h.s, 7 * h.s, theme.fade(face(0.03), a));
    frame.centred(theme.heavy, t, cx, cy - tall * 0.1, tall * 0.2, tall * 0.56, theme.fade(color, a));
    frame.centred(theme.bold, "Level", cx, cy + tall * 0.18, tall * 0.105, tall * 0.6, theme.fade(theme.mix(kit.cream, kit.muted, 0.3), a));
}

fn avatar(h: Shell, r: rl.Rectangle, a: f32) void {
    const s = h.s;
    const reach = kit.hit(r);
    const feel = theme.touched(theme.tag("pfp-open", 0), reach, on_picture);
    const focused = on_picture and theme.screenView().keyed();
    const lit = focused or kit.hovering(reach);
    const tile = theme.grow(r, -feel.sunk * 4 * s);
    const mark = 42 * s;
    const edit = rect(tile.x + tile.width - mark + 6 * s, tile.y + tile.height - mark + 6 * s, mark, mark);

    plate(tile, @splat(12 * s), face(0.1), if (lit) kit.yellow else face(0.24), if (focused) 4 * s else 2 * s, a);
    portrait.draw(settings.portrait, theme.grow(tile, -7 * s), a);
    plate(edit, @splat(8 * s), if (lit) face(0.14) else kit.navy, if (lit) kit.yellow else kit.cream, 2 * s, a);
    theme.iconWeighted(.pencil, edit.x + edit.width / 2, edit.y + edit.height / 2, @round(28 * s), 2.8 * s, theme.fade(kit.cream, a));

    if (feel.click) portrait.show();
}

fn banner(h: Shell, r: rl.Rectangle, a: f32) void {
    const s = h.s;
    const c = &profile.card;
    const prog = c.level(settings.offlineLevelPoints());
    const hex = @round(@min(r.height * 0.7, 124 * s));
    const side = @round(@min(r.height - 28 * s, 156 * s));
    const picture = rect(@round(r.x + 18 * s), @round(r.y + (r.height - side) / 2), side, side);
    const tx = picture.x + side + 28 * s;
    const right = r.x + r.width - 44 * s - hex;
    const room = right - tx;
    const name = z(3, "{s}", .{wire.nameSlice(&c.name)});
    const name_cap = @min(36 * s, r.height * 0.22);
    const chip_h = @min(36 * s, r.height * 0.23);
    const bar_h = 12 * s;
    const spread = @min(22 * s, (r.height - name_cap - chip_h - bar_h) / 4);
    const top = @round(r.y + (r.height - name_cap - chip_h - bar_h - spread * 2) / 2);
    const chip_y = top + name_cap + spread;
    const mid = chip_y + chip_h / 2;
    var date_buf: [24]u8 = undefined;
    const joined = z(2, "Joined {s}", .{stats.date(&date_buf, c.totals.joined)});
    var jx = tx;

    plate(r, .{ 26 * s, 8 * s, 8 * s, 8 * s }, face(0.045), face(0.17), 1.5 * s, a);
    avatar(h, picture, a);
    badge(h, r.x + r.width - 24 * s - hex / 2, r.y + r.height / 2, hex, prog.level, a);
    frame.text(theme.body, name, tx, top + name_cap / 2, name_cap, room, theme.fade(kit.cream, a));

    if (c.rank > 0) {
        const rank = z(1, "Rank #{d}", .{c.rank});
        const cap = 17 * s;
        const w = @round(frame.width(theme.bold, rank, cap)) + 30 * s;

        frame.cut(rect(tx, chip_y, w, chip_h), 7 * s, theme.fade(kit.yellow, a));
        frame.centred(theme.bold, rank, tx + w / 2, mid, cap, w, theme.fade(kit.navy, a));
        jx += w + 20 * s;
    }

    const xp_text = z(4, "{s}", .{xpText()});
    const meta = 16 * s;
    const xp_w = @min(frame.width(theme.bold, xp_text, meta), (right - jx) * 0.5);

    frame.text(theme.body, joined, jx, mid, meta, right - xp_w - 18 * s - jx, theme.fade(kit.muted, a));
    frame.text(theme.bold, xp_text, right - xp_w, mid, meta, xp_w + s, theme.fade(kit.cream, a));

    const bar = rect(tx, chip_y + chip_h + spread, room, bar_h);

    kit.pill(bar, face(0.16), a);
    kit.pill(rect(bar.x, bar.y, @round(room * prog.fraction()), bar_h), kit.yellow, a);
}

fn headline(h: Shell, r: rl.Rectangle, item: kit.Stat, a: f32) void {
    const s = h.s;
    const k = @min(1, r.height / (150 * s)) * s;
    const cx = r.x + r.width / 2;
    const top = r.y + (r.height - 118 * k) / 2;
    const room = r.width - 24 * s;

    plate(r, @splat(9 * s), face(0.04), face(0.13), 1.5 * s, a);

    if (item.icon) |i| theme.icon(i, cx, top + 22 * k, @round(44 * k), theme.fade(item.color, a));

    frame.centred(theme.heavy, item.value, cx, top + 72 * k, 29 * k, room, theme.fade(kit.cream, a));
    frame.centred(theme.bold, item.label, cx, top + 109 * k, 16 * k, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.5), a));
}

fn listRow(h: Shell, r: rl.Rectangle, item: kit.Stat, a: f32) void {
    const s = h.s;
    const mid = r.y + r.height / 2;
    const right = r.x + r.width - 22 * s;
    const x = r.x + 70 * s;
    const value_w = @min(frame.width(theme.heavy, item.value, 17 * s), (right - x) * 0.6);

    if (item.icon) |i| theme.icon(i, r.x + 36 * s, mid, @round(@min(34 * s, r.height * 0.62)), theme.fade(item.color, a));

    frame.text(theme.bold, item.label, x, mid, 16 * s, right - x - value_w - 12 * s, theme.fade(theme.mix(kit.cream, kit.muted, 0.5), a));
    frame.text(theme.heavy, item.value, right - value_w, mid, 17 * s, value_w + s, theme.fade(kit.cream, a));
}

fn card(h: Shell, r: rl.Rectangle) void {
    const gap = @round(14 * h.s);
    const banner_h = @round((r.height - gap * 2) * 0.3);
    const headline_h = @round((r.height - gap * 2) * 0.26);
    const lists_h = r.height - banner_h - headline_h - gap * 2;
    const e = theme.reveal(1);

    banner(h, e.move(rect(r.x, r.y, r.width, banner_h)), e.a);

    const headline_y = r.y + banner_h + gap;
    const third = @floor((r.width - gap * 2) / 3);

    for (headlines(), 0..) |item, i| {
        const fi: f32 = @floatFromInt(i);
        const se = theme.reveal(2 + fi * 0.4);
        const wide = if (i == 2) r.width - (third + gap) * 2 else third;

        headline(h, se.move(rect(r.x + (third + gap) * fi, headline_y, wide, headline_h)), item, se.a);
    }

    const rows_y = headline_y + headline_h + gap;
    const half = @floor((r.width - gap) / 2);
    const inner = lists_h - 8 * h.s;
    const row_h = inner / 4;
    const items = details();

    for (0..2) |col| {
        const ce = theme.reveal(3 + @as(f32, @floatFromInt(col)) * 0.1);
        const x = if (col == 0) r.x else r.x + r.width - half;

        plate(ce.move(rect(x, rows_y, half, lists_h)), @splat(9 * h.s), face(0.04), face(0.13), 1.5 * h.s, ce.a);
    }

    for (items, 0..) |item, i| {
        const col = i % 2;
        const row: f32 = @floatFromInt(i / 2);
        const re = theme.reveal(3 + row * 0.35 + @as(f32, @floatFromInt(col)) * 0.1);
        const x = if (col == 0) r.x else r.x + r.width - half;
        const slot = re.move(rect(x, rows_y + 4 * h.s + row_h * row, half, row_h));

        if (i >= 2) rl.DrawRectangleRec(theme.snap(rect(slot.x + 16 * h.s, slot.y, slot.width - 32 * h.s, @max(1, 1.5 * h.s))), theme.fade(face(0.12), re.a));

        listRow(h, slot, item, re.a);
    }
}
