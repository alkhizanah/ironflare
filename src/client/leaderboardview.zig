const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const frame = @import("frame.zig");
const leaderboard = @import("leaderboard.zig");
const profileview = @import("profileview.zig");
const kit = @import("kit.zig");
const netblock = @import("netblock.zig");
const pads = @import("pads.zig");

const stats = shared.profile;
const wire = shared.net;
const View = theme.View;
const fade = theme.fade;
const mix = theme.mix;

pub const Action = enum { none, back, settings };

const sorts = &stats.Sort.combat;
const tab_names = [_][:0]const u8{ "Players", stats.Sort.forest_race.label(), stats.Sort.desert_race.label(), stats.Sort.neon_race.label() };

var scroll: f32 = 0;
var drag_y: ?f32 = null;
var dragged: f32 = 0;
var menu_open = false;
var combat_sort: stats.Sort = .xp;
var text: [8][48]u8 = undefined;

const Layout = struct {
    s: f32,
    card: rl.Rectangle,
    sort: rl.Rectangle,
    tabs: [tab_names.len]rl.Rectangle,
    refresh: rl.Rectangle,
    head: rl.Rectangle,
    bottom: f32,
};

fn layout(v: View) Layout {
    const inset = theme.safeInsets();
    const wide = v.w - inset[0] - inset[2];
    const tall = v.h - inset[1] - inset[3];
    const s = @min(wide / 1614, tall / @as(f32, if (v.touch) 760 else 908));
    const chrome = frame.chrome();
    const c = chrome.card;
    const side = @round(56 * s);
    const high = @round(chrome.middle() - side / 2);
    const refresh: rl.Rectangle = .{ .x = @round(chrome.right() - side), .y = high, .width = side, .height = side };
    const sort_w = @round(238 * s);
    const tab_w = @round(168 * s);
    const tab_gap = @round(4 * s);
    var tabs: [tab_names.len]rl.Rectangle = undefined;

    for (&tabs, 0..) |*r, i| {
        const after: f32 = @floatFromInt(tab_names.len - i);

        r.* = .{ .x = refresh.x - @round(16 * s) - after * tab_w - (after - 1) * tab_gap, .y = high, .width = tab_w, .height = side };
    }

    return .{
        .s = s,
        .card = c,
        .tabs = tabs,
        .sort = .{ .x = tabs[0].x - @round(20 * s) - sort_w, .y = high, .width = sort_w, .height = side },
        .refresh = refresh,
        .head = .{ .x = chrome.back.x, .y = @round(c.y + @max(104 * chrome.s, 104 * s)), .width = chrome.right() - chrome.back.x, .height = @round(48 * s) },
        .bottom = c.y + c.height - @round(66 * s),
    };
}

fn z(slot: usize, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(&text[slot], fmt, args, 0) catch "";
}

fn tone(amount: f32) rl.Color {
    return mix(kit.navy, kit.cream, amount);
}

pub fn open() void {
    scroll = 0;
    menu_open = false;

    const start = if (std.c.getenv("DF_BOARD")) |name| std.meta.stringToEnum(stats.Sort, std.mem.sliceTo(name, 0)) orelse leaderboard.sort else leaderboard.sort;

    leaderboard.fetch(start, false);
}

fn racing() bool {
    return leaderboard.sort.raceMap() != null;
}

fn tabOf(s: stats.Sort) usize {
    return switch (s) {
        .forest_race => 1,
        .desert_race => 2,
        .neon_race => 3,
        else => 0,
    };
}

fn openTab(i: usize) void {
    pick(switch (i) {
        1 => .forest_race,
        2 => .desert_race,
        3 => .neon_race,
        else => combat_sort,
    });
}

fn turnTab() void {
    if (menu_open) return;

    var turn: i32 = 0;

    if (rl.IsKeyPressed(rl.KEY_Q)) turn = -1;
    if (rl.IsKeyPressed(rl.KEY_E)) turn = 1;

    if (pads.find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
    }

    if (turn != 0) openTab(@intCast(@mod(@as(i32, @intCast(tabOf(leaderboard.sort))) + turn, @as(i32, tab_names.len))));
}

fn pick(s: stats.Sort) void {
    menu_open = false;

    if (s == leaderboard.sort and leaderboard.state != .failed) return;

    scroll = 0;

    if (s.raceMap() == null) combat_sort = s;

    leaderboard.fetch(s, false);
}

fn crown(cx: f32, cy: f32, s: f32, color: rl.Color) void {
    frame.shape(&.{
        frame.at(cx - 16 * s, cy - 9 * s),
        frame.at(cx - 7 * s, cy - 2 * s),
        frame.at(cx, cy - 13 * s),
        frame.at(cx + 7 * s, cy - 2 * s),
        frame.at(cx + 16 * s, cy - 9 * s),
        frame.at(cx + 12 * s, cy + 7 * s),
        frame.at(cx - 12 * s, cy + 7 * s),
    }, color);
    frame.shape(&.{ frame.at(cx - 12 * s, cy + 9 * s), frame.at(cx + 12 * s, cy + 9 * s), frame.at(cx + 12 * s, cy + 13 * s), frame.at(cx - 12 * s, cy + 13 * s) }, color);
}

fn badge(cx: f32, cy: f32, s: f32, color: rl.Color) void {
    frame.shape(&.{
        frame.at(cx - 13 * s, cy - 13 * s),
        frame.at(cx + 13 * s, cy - 13 * s),
        frame.at(cx + 13 * s, cy + 3 * s),
        frame.at(cx, cy + 14 * s),
        frame.at(cx - 13 * s, cy + 3 * s),
    }, color);
}

fn rankX(r: rl.Rectangle, s: f32) f32 {
    return r.x + 104 * s;
}

fn nameX(r: rl.Rectangle, s: f32) f32 {
    return r.x + 156 * s;
}

fn row(r: rl.Rectangle, s: f32, place: u32, e: stats.Entry, a: f32) void {
    const mid = r.y + r.height / 2;
    const mark_x = r.x + 46 * s;
    const rank = if (place == 0) z(0, "-", .{}) else if (place < 1000) z(0, "{d}", .{place}) else z(0, "{d}k", .{place / 1000});
    var vbuf: [24]u8 = undefined;
    const value = z(1, "{s}", .{leaderboard.board.sort.format(&vbuf, e.value)});
    const name = z(2, "{s}", .{wire.nameSlice(&e.name)});
    const level = if (e.level != 0) e.level else stats.progress(e.xp).level;
    const nx = nameX(r, s);
    const chip = @round(36 * s);
    const value_right = r.x + r.width - 28 * s;
    const room = value_right - 220 * s - chip - nx;
    const cap = 19 * s;
    const color = fade(kit.cream, a);

    switch (place) {
        1 => crown(mark_x, mid, s, fade(kit.yellow, a)),
        2 => badge(mark_x, mid, s, fade(theme.silver, a)),
        3 => badge(mark_x, mid, s, fade(theme.bronze, a)),
        else => {},
    }

    frame.centred(theme.bold, rank, rankX(r, s), mid, cap, 56 * s, color);
    frame.text(theme.bold, name, nx, mid, cap, room, color);

    const end = nx + @min(frame.width(theme.bold, name, cap), room);

    profileview.levelChip(@round(end + 10 * s + chip / 2), mid, chip, level, false, a);
    frame.text(theme.bold, value, value_right - @min(frame.width(theme.bold, value, cap), 200 * s), mid, cap, 200 * s + s, color);
}

fn tableHead(l: Layout, a: f32) void {
    const s = l.s;
    const r = l.head;
    const cy = r.y + r.height / 2;
    const cap = 17 * s;
    const color = fade(kit.cream, a);
    const label: [:0]const u8 = if (racing()) "Best time" else leaderboard.board.sort.label();

    frame.cut(r, 10 * s, fade(tone(0.085), a));
    frame.centred(theme.bold, "#", rankX(r, s), cy, cap, 60 * s, color);
    frame.text(theme.bold, "Player", nameX(r, s), cy, cap, 240 * s, color);
    frame.text(theme.bold, label, r.x + r.width - 28 * s - frame.width(theme.bold, label, cap), cy, cap, 240 * s, color);
}

fn field(r: rl.Rectangle, s: f32, lit: bool, hover: bool, a: f32) void {
    frame.framed(r, 8 * s, 2 * s, fade(if (lit) kit.flare else mix(kit.navy, kit.line, 0.9), a), fade(tone(if (hover) 0.13 else 0.065), a));
}

fn header(l: Layout) Action {
    const e = theme.reveal(0);
    const s = l.s;
    var out: Action = .none;

    const c = frame.chrome();

    if (frame.back(c, e)) out = .back;

    const count = leaderboard.board.total;
    const sub = if (racing()) (if (leaderboard.state == .ready and count > 0) z(3, "Ranked race, 3 laps, {d} driver{s}", .{ count, if (count == 1) "" else "s" }) else z(3, "Ranked race, 3 laps", .{})) else if (leaderboard.state == .ready) z(3, "Top {d} of {d} players by {s}", .{ leaderboard.board.len, leaderboard.board.total, leaderboard.board.sort.label() }) else z(3, "Best players on the server", .{});

    frame.heading(c, c.titleX(), "LEADERBOARD", sub, (if (racing()) l.tabs[0].x else l.sort.x) - c.titleX() - 24 * s, e);

    const refresh = e.move(l.refresh);
    const waiting = leaderboard.state == .waiting;
    const refresh_hit = kit.hit(l.refresh);

    if (theme.press(theme.tag("lb-refresh", 0), refresh_hit)) leaderboard.fetch(leaderboard.sort, true);

    field(refresh, s, false, kit.hovering(refresh_hit), e.a);

    const rx = refresh.x + refresh.width / 2;
    const ry = refresh.y + refresh.height / 2;

    if (waiting) {
        theme.spinner(rx, ry, @round(14 * s), fade(kit.line, e.a), fade(kit.cream, e.a));
    } else {
        theme.iconWeighted(.refresh, rx, ry, @round(30 * s), 3 * s, fade(kit.cream, e.a));
    }

    for (tab_names, l.tabs, 0..) |name, r, i| {
        const reach = kit.hit(r);

        if (theme.press(theme.tag("lb-tab", i), reach)) openTab(i);

        frame.tab(e.move(r), s, name, .{ .on = tabOf(leaderboard.sort) == i, .hover = kit.hovering(r) }, e.a);
    }

    if (racing()) return out;

    const sf = e.move(l.sort);
    const sort_hit = kit.hit(l.sort);
    const mid = sf.y + sf.height / 2;
    const label = leaderboard.sort.label();
    const caret_x = sf.x + sf.width - 30 * s;
    const value_room = sf.width - 118 * s;

    if (theme.press(theme.tag("lb-sort", 0), sort_hit)) menu_open = !menu_open;

    field(sf, s, menu_open, kit.hovering(sort_hit), e.a);
    frame.text(theme.body, "Sort", sf.x + 22 * s, mid, 17 * s, 80 * s, fade(kit.muted, e.a));
    frame.text(theme.bold, label, caret_x - 28 * s - @min(frame.width(theme.bold, label, 19 * s), value_room), mid, 19 * s, value_room + s, fade(kit.cream, e.a));
    theme.iconWeighted(.down, caret_x, mid, @round(28 * s), 3.2 * s, fade(kit.cream, e.a));

    return out;
}

fn dropdown(l: Layout) void {
    const v = theme.view();
    const s = l.s;
    const gap = @round(8 * s);
    const top = l.sort.y + l.sort.height + gap;
    const room = l.card.y + l.card.height - 20 * s - top;
    const tall = @round(@max(52 * s, kit.reach(v)));
    const count: f32 = @floatFromInt(sorts.len);
    const cols: usize = if ((tall + gap) * count + gap > room) 2 else 1;
    const rows = (sorts.len + cols - 1) / cols;
    const fr: f32 = @floatFromInt(rows);
    const fc: f32 = @floatFromInt(cols);
    const ih = @min(tall, @floor((room - gap) / fr) - gap);
    const cw = if (cols == 1) l.sort.width - gap * 2 else @round(@max(224 * s, (l.sort.width - gap * 3) / 2));
    const wide = gap * (fc + 1) + cw * fc;
    const panel: rl.Rectangle = .{ .x = @max(l.head.x, l.sort.x + l.sort.width - wide), .y = top, .width = wide, .height = gap + (ih + gap) * fr };
    var inside = theme.pointer.over(panel);

    frame.framed(panel, 12 * s, 2 * s, tone(0.3), tone(0.045));

    for (sorts, 0..) |srt, i| {
        const r: rl.Rectangle = .{ .x = panel.x + gap + (cw + gap) * @as(f32, @floatFromInt(i / rows)), .y = top + gap + (ih + gap) * @as(f32, @floatFromInt(i % rows)), .width = cw, .height = ih };
        const on = srt == leaderboard.sort;
        const mid = r.y + r.height / 2;

        if (theme.press(theme.tag("lb-pick", i), r)) {
            pick(srt);
            inside = true;
        }

        if (on) {
            frame.cut(r, 8 * s, mix(kit.navy, kit.flare, 0.18));
        } else if (kit.hovering(r)) {
            frame.cut(r, 8 * s, tone(0.13));
        }

        frame.text(theme.bold, srt.label(), r.x + 20 * s, mid, 19 * s, r.width - 40 * s, kit.cream);
    }

    if (theme.pointer.released and !inside and !theme.pointer.over(kit.hit(l.sort))) menu_open = false;
}

pub fn draw(v: View, dx: i32, dy: i32) Action {
    const l = layout(v);
    const s = l.s;

    kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, 1);
    frame.openPage(frame.chrome(), 1);

    var out = header(l);

    turnTab();

    if (dx != 0 and racing()) {
        openTab(@intCast(std.math.clamp(@as(i32, @intCast(tabOf(leaderboard.sort))) + dx, 0, @as(i32, tab_names.len - 1))));
    } else if (dx != 0) {
        const at: i32 = @intCast(@backingInt(leaderboard.sort));

        pick(sorts[@intCast(@mod(at + dx, @as(i32, sorts.len)))]);
    }

    const x = l.head.x;
    const list_w = l.head.width;
    const top = l.head.y + l.head.height + @round(4 * s);
    const apart = @round(8 * s);
    const base = @round(52 * s);
    const count = @max(1, @floor((l.bottom - top - apart - base) / base));
    const rh = @floor((l.bottom - top - apart) / (count + 1));
    const board = &leaderboard.board;
    const ready = leaderboard.state == .ready or (leaderboard.state == .waiting and board.sort == leaderboard.sort and board.len > 0);

    if (!ready) {
        if (state(.{ .x = x, .y = l.head.y, .width = list_w, .height = l.bottom - l.head.y }, s)) out = .settings;
    } else {
        const area: rl.Rectangle = .{ .x = x, .y = top, .width = list_w, .height = count * rh };
        const you_y = area.y + area.height + apart;
        const content = @as(f32, @floatFromInt(board.len)) * rh;
        const max_scroll = @max(0, content - area.height);
        const e = theme.reveal(1);

        scrolling(area, dy, rh);
        scroll = std.math.clamp(scroll, 0, max_scroll);

        if (board.len == 0) {
            if (racing()) message(area, s, .trophy, "No times yet", "Start a ranked race from Race setup to set the first one", e.a) else message(area, s, .trophy, "No ranked players yet", "Play an online match to get on the board", e.a);
        } else {
            tableHead(l, e.a);

            rl.BeginScissorMode(@intFromFloat(area.x), @intFromFloat(area.y), @intFromFloat(area.width), @intFromFloat(area.height));

            const first: usize = @intFromFloat(@max(0, @floor(scroll / rh)));
            const last = @min(board.len, first + @as(usize, @intFromFloat(@ceil(area.height / rh))) + 1);
            const me = leaderboard.me();

            for (first..last) |i| {
                const y = @round(area.y + @as(f32, @floatFromInt(i)) * rh - scroll);
                const re = theme.reveal(1 + @as(f32, @floatFromInt(@min(i, 12))) * 0.12);
                const entry = board.rows[i];
                const mine = me[0] != 0 and std.ascii.eqlIgnoreCase(wire.nameSlice(&entry.name), wire.nameSlice(&me));
                const r: rl.Rectangle = .{ .x = x, .y = y + re.dy, .width = list_w, .height = rh };

                if (mine) frame.cut(.{ .x = r.x, .y = r.y + 2 * s, .width = r.width, .height = r.height - 4 * s }, 8 * s, fade(tone(0.1), re.a));

                row(r, s, @intCast(i + 1), entry, re.a);
                kit.fill(.{ .x = r.x + 8 * s, .y = r.y + r.height - @max(1, @round(s)), .width = r.width - 16 * s, .height = @max(1, @round(s)) }, tone(0.1), re.a);
            }

            rl.EndScissorMode();

            if (max_scroll > 0) {
                const knob_h = @max(48 * s, area.height * area.height / content);
                const knob_y = area.y + (area.height - knob_h) * (scroll / max_scroll);

                kit.pill(.{ .x = x + list_w + 10 * s, .y = knob_y, .width = @round(5 * s), .height = knob_h }, kit.faint, 1);
            }
        }

        you(.{ .x = x, .y = you_y, .width = list_w, .height = rh }, s);
    }

    if (menu_open) dropdown(l);

    if (!menu_open and v.keyed()) {
        const moves: [:0]const u8 = if (leaderboard.sort.raceMap() != null) "Scroll" else "Sort and scroll";
        const keys = [_]kit.Hint{ .{ .key = "Q / E", .label = "Boards" }, .{ .key = "Arrows", .label = moves }, .{ .key = "Esc", .label = "Back" } };
        const buttons = [_]kit.Hint{ .{ .key = "LB / RB", .label = "Boards" }, .{ .key = "D-pad", .label = moves }, .{ .key = "B", .label = "Back" } };
        const blocked_keys = [_]kit.Hint{ .{ .key = "Enter", .label = netblock.action }, .{ .key = "Esc", .label = "Back" } };
        const blocked_buttons = [_]kit.Hint{ .{ .key = "A", .label = netblock.action }, .{ .key = "B", .label = "Back" } };
        const items: []const kit.Hint = if (cutOff()) (if (theme.pad_live) &blocked_buttons else &blocked_keys) else if (theme.pad_live) &buttons else &keys;

        frame.footer(frame.chrome(), items, theme.reveal(4).a);
    }

    if (out == .none and menu_open and rl.IsKeyPressed(rl.KEY_ESCAPE)) menu_open = false;

    return out;
}

fn scrolling(area: rl.Rectangle, dy: i32, step: f32) void {
    scroll -= rl.GetMouseWheelMove() * step * 1.5;
    scroll += @as(f32, @floatFromInt(dy)) * step;

    const p = theme.pointer;

    if (menu_open) {
        drag_y = null;

        return;
    }

    if (p.pressed and p.over(area)) {
        drag_y = p.at.y;
        dragged = 0;
    }

    if (drag_y) |last| {
        if (!p.down) {
            drag_y = null;

            return;
        }

        scroll -= p.at.y - last;
        dragged += @abs(p.at.y - last);
        drag_y = p.at.y;
    }
}

fn you(r: rl.Rectangle, s: f32) void {
    const board = &leaderboard.board;
    const e = theme.reveal(2);
    const moved = e.move(r);

    frame.cut(moved, 10 * s, fade(tone(0.12), e.a));

    if (leaderboard.me()[0] != 0 and board.you_rank != 0) return row(moved, s, board.you_rank, board.you, e.a);

    const label = if (leaderboard.me()[0] == 0) "Log in to get ranked" else if (racing()) z(4, "{s}: no ranked time here yet", .{wire.nameSlice(&board.you.name)}) else z(4, "{s}: not ranked for {s} yet", .{ wire.nameSlice(&board.you.name), board.sort.label() });

    frame.centred(theme.bold, label, moved.x + moved.width / 2, moved.y + moved.height / 2, 19 * s, moved.width - 48 * s, fade(kit.cream, e.a));
}

fn message(r: rl.Rectangle, s: f32, icon: theme.Icon, title: [:0]const u8, note: [:0]const u8, a: f32) void {
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;

    theme.iconWeighted(icon, cx, cy - 48 * s, @round(56 * s), 4 * s, fade(kit.faint, a));
    frame.centred(theme.bold, title, cx, cy + 16 * s, 24 * s, r.width - 48 * s, fade(kit.cream, a));
    frame.centred(theme.body, note, cx, cy + 56 * s, 17 * s, r.width - 48 * s, fade(kit.muted, a));
}

pub fn cutOff() bool {
    return leaderboard.state == .failed and netblock.blocked;
}

fn allow(r: rl.Rectangle, s: f32, a: f32) bool {
    const w = @round(320 * s);
    const box: rl.Rectangle = .{ .x = @round(r.x + (r.width - w) / 2), .y = @round(r.y + r.height / 2 + 96 * s), .width = w, .height = @round(66 * s) };
    const reach = kit.hit(box);
    const click = theme.press(theme.tag("lb-allow", 0), reach);
    const edge = if (theme.pad_live) kit.flare else mix(kit.flare, kit.cream, 0.25);

    frame.button(box, s, netblock.action, .{ .face = kit.flare, .ink = kit.dusk, .edge = edge, .cap = 19, .hover = kit.hovering(reach) }, a);

    return click;
}

fn state(r: rl.Rectangle, s: f32) bool {
    const e = theme.reveal(1);

    if (cutOff()) {
        message(r, s, .signal, netblock.title, netblock.note, e.a);

        return allow(r, s, e.a);
    }

    if (leaderboard.state == .failed) {
        message(r, s, .signal, if (racing()) "Race times not available" else "Server not reachable", "Tap refresh to try again", e.a);

        return false;
    }

    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;

    theme.spinner(cx, cy - 24 * s, @round(28 * s), fade(kit.line, e.a), fade(kit.cream, e.a));
    frame.centred(theme.body, if (racing()) "Loading times" else "Loading players", cx, cy + 36 * s, 18 * s, r.width, fade(kit.muted, e.a));

    return false;
}
