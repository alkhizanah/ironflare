const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const mapselect = @import("mapselect.zig");

pub var count_word: [:0]const u8 = "KILLS";

pub const Row = struct {
    name: [:0]const u8,
    kills: u32,
    deaths: u32,
    you: bool,
    team: u8 = 2,
};

pub const Result = struct {
    winner: [:0]const u8,
    score: [:0]const u8,
    next: [:0]const u8,
    room: [:0]const u8,
    key: ?[:0]const u8,
};

const Table = struct {
    columns: usize,
    per: usize,
    row: f32,

    fn fit(count: usize, room: f32) Table {
        const u = frame.unit();
        const single = @min(5 * u, @floor(room / @as(f32, @floatFromInt(@max(1, count)))));

        if (count <= 8 or single >= 4 * u) return .{ .columns = 1, .per = count, .row = single };

        const per = (count + 1) / 2;

        return .{ .columns = 2, .per = per, .row = @min(5 * u, @floor(room / @as(f32, @floatFromInt(per)))) };
    }

    fn width(t: Table) f32 {
        return frame.unit() * (if (t.columns == 1) @as(f32, 96) else 160);
    }

    fn height(t: Table) f32 {
        return t.row * @as(f32, @floatFromInt(t.per));
    }
};

fn rows(t: Table, list: []const Row, r: rl.Rectangle, top: f32, s: f32) void {
    const u = frame.unit();
    const between = 3 * u;
    const left = r.x + frame.padX();
    const across: f32 = @floatFromInt(t.columns);
    const w = (r.width - 2 * frame.padX() - between * (across - 1)) / across;
    const cap = @min(17 * s, t.row * 0.46);
    const kills_at = w - 18 * u;
    const deaths_at = w - 7 * u;
    const count_w = 10 * u;

    for (0..t.columns) |col| {
        const x = left + (w + between) * @as(f32, @floatFromInt(col));

        frame.text(theme.bold, "PLAYER", x + 3 * u, top - 2 * u, 13 * s, w / 2, kit.muted);
        frame.centred(theme.bold, count_word, x + kills_at, top - 2 * u, 13 * s, count_w, kit.muted);
        frame.centred(theme.bold, "DEATHS", x + deaths_at, top - 2 * u, 13 * s, count_w, kit.muted);
    }

    for (list, 0..) |entry, i| {
        const col = i / t.per;
        const at = i % t.per;
        const row: rl.Rectangle = .{ .x = left + (w + between) * @as(f32, @floatFromInt(col)), .y = top + t.row * @as(f32, @floatFromInt(at)), .width = w, .height = t.row };
        const cy = row.y + row.height / 2;
        var buf: [8]u8 = undefined;
        var kills: [12]u8 = undefined;
        var deaths: [12]u8 = undefined;

        if (at % 2 == 0) frame.stripe(row, s, 1);

        if (entry.team < 2) kit.fill(.{ .x = row.x, .y = row.y + s, .width = 4 * s, .height = row.height - 2 * s }, if (entry.team == 0) kit.ally else kit.red, 1);

        if (entry.you) frame.selected(.{ .x = row.x, .y = row.y + s, .width = row.width, .height = row.height - 2 * s }, @min(s, row.height / 70), 1);

        frame.text(theme.bold, print(&buf, "{d}", .{i + 1}), row.x + 3 * u, cy, cap, 4 * u, kit.muted);
        frame.text(theme.bold, entry.name, row.x + 8 * u, cy, cap, kills_at - 5 * u - 8 * u, kit.cream);
        frame.centred(theme.bold, print(&kills, "{d}", .{entry.kills}), row.x + kills_at, cy, cap, count_w, kit.cream);
        frame.centred(theme.bold, print(&deaths, "{d}", .{entry.deaths}), row.x + deaths_at, cy, cap, count_w, kit.muted);
    }
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

pub fn board(list: []const Row, under: f32) rl.Rectangle {
    const v = theme.screenView();
    const s = frame.scale();
    const u = frame.unit();
    const title = 34 * s;
    const top = @max(under + u, 2 * u);
    const bottom = v.h - theme.bottomInset() - 2 * u;
    const head = frame.padY() + title + 7 * u;
    const foot = frame.footPad(s, true);
    const t = Table.fit(list.len, bottom - top - head - foot);
    const high = head + t.height() + foot;
    var r = frame.middle(t.width(), high);

    r.y = @round(@max(top, r.y));

    const left = r.x + frame.padX();
    const right = r.x + r.width - frame.padX();
    const title_cy = r.y + frame.padY() + title / 2;

    frame.dialog(r, s, 0.97);
    _ = frame.title(left + u, title_cy, s, "SCOREBOARD", 1);
    frame.rule(left, right, r.y + head - 5 * u, s, 1);
    rows(t, list, r, r.y + head, s);

    return r;
}

pub fn roundOver(list: []const Row, o: Result) void {
    const inset = theme.safeInsets();
    const v = theme.screenView();
    const s = frame.scale();
    const u = frame.unit();
    const title = 34 * s;
    const banner_h = 7 * u;
    const chip = 36 * s;
    const head = frame.padY() + title + frame.headGap() + banner_h + 5 * u;
    const foot = if (o.key != null) frame.footGap() + chip + frame.footPad(s, true) else frame.footPad(s, true);
    const t = Table.fit(list.len, v.h - inset[1] - inset[3] - 4 * u - head - foot);
    const r = frame.middle(t.width(), head + t.height() + foot);
    const left = r.x + 5 * u;
    const right = r.x + r.width - 5 * u;
    const title_cy = r.y + frame.padY() + title / 2;

    frame.dim(0.9);
    frame.card(r, s, 1);

    const title_end = frame.title(left + u, title_cy, s, "ROUND OVER", 1);
    const next_w = @min(frame.width(theme.bold, o.next, 19 * s), right - title_end);

    if (o.room.len > 0) {
        const room_w = @min(frame.width(theme.body, o.room, 14 * s), right - title_end);
        const top = title_cy - (33 * s + u) / 2;

        frame.text(theme.bold, o.next, right - next_w, top + 9.5 * s, 19 * s, next_w + s, kit.cream);
        frame.text(theme.body, o.room, right - room_w, top + 19 * s + u + 7 * s, 14 * s, room_w + s, kit.muted);
    } else {
        frame.text(theme.bold, o.next, right - next_w, title_cy, 19 * s, next_w + s, kit.cream);
    }

    const banner: rl.Rectangle = .{ .x = left, .y = r.y + frame.padY() + title + frame.headGap(), .width = right - left, .height = banner_h };
    const path = frame.chamfer(frame.leaning(banner, 16 * s), @splat(8 * s));
    const cy = banner.y + banner.height / 2;

    slant.fill(path, .solid(theme.mix(kit.navy, kit.yellow, 0.14)));
    frame.outline(path, 2.5 * s, kit.yellow);
    theme.iconWeighted(.trophy, banner.x + 48 * s, cy, @round(34 * s), 3.2 * s, kit.yellow);
    frame.slanted(theme.bold, o.winner, banner.x + 82 * s, cy, 22 * s, banner.width * 0.55, kit.cream);

    const score_w = frame.width(theme.bold, o.score, 18 * s);

    frame.text(theme.bold, o.score, banner.x + banner.width - 36 * s - score_w, cy, 18 * s, score_w + s, kit.cream);
    rows(t, list, r, r.y + head, s);

    if (o.key) |key| frame.hints(r.x + r.width / 2, r.y + r.height - frame.footPad(s, true) - chip / 2, r.width - 260 * s, s, &.{.{ .key = key, .label = "Menu" }}, 1);
}

pub const Run = struct {
    kills: [:0]const u8,
    best: [:0]const u8,
    time: [:0]const u8,
    record: bool,
    next: [:0]const u8,
    ready: bool,
};

pub const Choice = enum { none, again, menu };

pub fn runOver(o: Run, pad: bool) Choice {
    const s = frame.scale();
    const u = frame.unit();
    const title = 34 * s;
    const keyed = theme.view().keyed() or pad;
    const button_h = frame.rowHeight();
    const tall = 18 * u;
    const gap = 2 * u;
    const head = frame.padY() + title + frame.headGap();
    const foot = frame.footGap() + button_h + frame.footPad(s, true);
    const r = frame.middle(96 * u, head + tall + foot);
    const left = r.x + 5 * u;
    const right = r.x + r.width - 5 * u;
    const title_cy = r.y + frame.padY() + title / 2;
    const cells = [_][2][:0]const u8{
        .{ "KILLS", o.kills },
        .{ if (o.record) "NEW BEST" else "BEST", o.best },
        .{ "TIME", o.time },
    };
    const w = @floor((right - left - gap * (cells.len - 1)) / cells.len);

    frame.dim(0.9);
    frame.card(r, s, 1);

    const title_end = frame.title(left + u, title_cy, s, "RUN OVER", 1);
    const next_w = @min(frame.width(theme.bold, o.next, 19 * s), right - title_end);

    frame.text(theme.bold, o.next, right - next_w, title_cy, 19 * s, next_w + s, kit.cream);

    for (cells, 0..) |cell, i| {
        const box: rl.Rectangle = .{ .x = left + (w + gap) * @as(f32, @floatFromInt(i)), .y = r.y + head, .width = w, .height = tall };
        const lit = i == 1 and o.record;

        frame.framed(box, 9 * s, if (lit) 2.5 * s else 1.5 * s, if (lit) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, if (lit) kit.yellow else kit.cream, if (lit) 0.1 else 0.045));
        frame.centred(theme.bold, cell[1], box.x + w / 2, box.y + tall * 0.42, 44 * s, w - 4 * u, kit.cream);
        frame.centred(theme.bold, cell[0], box.x + w / 2, box.y + tall * 0.78, 14 * s, w - 4 * u, kit.muted);
    }

    const names = [_][:0]const u8{ "NEW RUN", "MAIN MENU" };
    const marks = [_]theme.Icon{ .refresh, .home };
    const keys = if (pad) [_][:0]const u8{ "A", "B" } else [_][:0]const u8{ "Enter", "Esc" };
    const acts = [_]Choice{ .again, .menu };
    const bw = frame.slimWidth(s, &.{.{ .label = "MAIN MENU", .key = if (keyed) "Esc" else "" }});
    const buttons = frame.slimRow(2, r.x + r.width / 2, r.y + r.height - frame.footPad(s, true) - button_h, s, bw, button_h);
    var picked: Choice = .none;

    for (names, marks, keys, acts, 0..) |label, mark, key, act, i| {
        const reach = kit.hit(buttons[i]);
        const click = theme.press(theme.tag("runover", i), reach);

        frame.slim(buttons[i], s, label, .{ .icon = mark, .key = if (keyed) key else "", .primary = i == 0, .hover = kit.hovering(reach) }, 1);

        if (click) picked = act;
    }

    if (rl.IsKeyPressed(rl.KEY_ENTER)) picked = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) picked = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) picked = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) picked = .menu;
    }

    return if (o.ready) picked else .none;
}

pub fn lost(note: [:0]const u8, resuming: bool) void {
    const s = frame.scale();
    const u = frame.unit();
    const ring = 40 * s;
    const head = 38 * s;
    const line = 17 * s;
    const air = frame.padY() + u;
    const title: [:0]const u8 = if (resuming) "RECONNECTING" else "CONNECTION LOST";
    const gap = theme.gapAfter(title, head / theme.capRatio(theme.body)) + @round(7 * s);
    const r = frame.middle(88 * u, air + 2 * ring + frame.headGap() + head + gap + line + air);
    const cx = r.x + r.width / 2;
    const room = r.width - 10 * u;
    const wide = @min(frame.slantedWidth(theme.body, title, head), room);

    frame.dim(1);
    frame.dialog(r, s, 1);
    mapselect.spinner(cx, r.y + air + ring, ring, 1);
    frame.slanted(theme.body, title, cx - wide / 2, r.y + air + 2 * ring + frame.headGap() + head / 2, head, room, kit.cream);
    frame.centred(theme.body, note, cx, r.y + air + 2 * ring + frame.headGap() + head + gap + line / 2, line, room, theme.mix(kit.cream, kit.muted, 0.5));
}
