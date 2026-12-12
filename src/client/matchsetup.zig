const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const theme = @import("theme.zig");
const backdrop = @import("backdrop.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const mapselect = @import("mapselect.zig");

const Map = shared.terrain.Map;

const Choice = struct {
    name: [:0]const u8,
    note: [:0]const u8,
    icon: ?theme.Icon = null,
    digits: [:0]const u8 = "",
};

const modes = [_]Choice{
    .{ .name = "FREE FOR ALL", .note = "Every soldier alone", .icon = .crosshair },
    .{ .name = "TEAM 3V3", .note = "First team to 20 kills", .digits = "3v3" },
    .{ .name = "TEAM 5V5", .note = "First team to 30 kills", .digits = "5v5" },
};

const levels = [_][:0]const u8{ "Easy", "Normal", "Hard" };

var map_sel: usize = 0;
var shot_frames: u32 = 0;

fn padId() ?c_int {
    return @import("pads.zig").find();
}

fn cycle(at: usize, dir: i32, n: usize) usize {
    return @intCast(@mod(@as(i32, @intCast(at)) + dir, @as(i32, @intCast(n))));
}

fn moveMap(sel: usize, dx: i32, dy: i32, cols: usize, n: usize) usize {
    const count: i32 = @intCast(n);
    const wide: i32 = @intCast(cols);
    const rows: i32 = @intCast((n + cols - 1) / cols);
    var i: i32 = @intCast(sel);

    if (dx != 0) i = @mod(i + dx, count);

    if (dy != 0) {
        const col = @mod(i, wide);
        const row = @mod(@divFloor(i, wide) + dy, rows);

        i = @min(row * wide + col, count - 1);
    }

    return @intCast(i);
}

const Layout = struct {
    s: f32,
    grid: rl.Rectangle,
    list: rl.Rectangle,
    cols: usize,
    rows: usize,
    card_w: f32,
    card_h: f32,
    image: f32,
    gap: f32,
};

fn layout(c: frame.Chrome, keyed: bool, count: usize) Layout {
    const s = c.s;
    const head = 106 * s;
    const foot: f32 = if (keyed) 72 * s else 40 * s;
    const side = 40 * s;
    const between = 40 * s;
    const list_w = 430 * s;
    const label_h = 40 * s;
    const top = c.card.y + head + label_h;
    const tall = c.card.height - head - foot - label_h;
    const gap = @round(16 * s);
    const text_h = @round(66 * s);
    const grid: rl.Rectangle = .{ .x = c.card.x + side, .y = top, .width = c.card.width - side * 2 - list_w - between, .height = tall };
    const list: rl.Rectangle = .{ .x = grid.x + grid.width + between, .y = top, .width = list_w, .height = tall };
    var out: Layout = .{ .s = s, .grid = grid, .list = list, .cols = 1, .rows = count, .card_w = 0, .card_h = 0, .image = 0, .gap = gap };
    var best: f32 = 0;

    for (1..@min(count, 5) + 1) |cols| {
        const rows = (count + cols - 1) / cols;
        const nc: f32 = @floatFromInt(cols);
        const nr: f32 = @floatFromInt(rows);
        const w = @floor((grid.width - gap * (nc - 1)) / nc);
        const h = @floor(@min((grid.height - gap * (nr - 1)) / nr, w * 0.7 + text_h));
        const empty: f32 = @floatFromInt(rows * cols - count);
        const score = w * (h - text_h) * (1 - 0.12 * empty);

        if (h > text_h and score > best) {
            best = score;
            out.cols = cols;
            out.rows = rows;
            out.card_w = w;
            out.card_h = h;
            out.image = h - text_h;
        }
    }

    return out;
}

fn section(x: f32, y: f32, s: f32, name: [:0]const u8, a: f32) void {
    frame.text(theme.bold, name, x, y - 20 * s, 15 * s, 300 * s, theme.fade(kit.muted, a));
}

fn mapCard(e: mapselect.Entry, r: rl.Rectangle, l: Layout, on: bool, hover: bool, a: f32) void {
    const s = l.s;
    const by = 10 * s;
    const path = frame.chamfer(frame.box(r), @splat(by));
    const lift: f32 = if (on) 0.07 else if (hover) 0.035 else 0;
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.yellow, lift);
    const image: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = r.width, .height = l.image };
    const top = image.y + image.height;
    const room = r.width - 28 * s;

    slant.fill(path, .solid(theme.fade(face, a)));
    mapselect.photo(e.map, image, .{ by, by, 0, 0 }, on, a);
    frame.outline(path, if (on) @max(2, 3 * s) else 1.5 * s, theme.fade(if (on) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), a));
    frame.text(theme.bold, e.name, r.x + 14 * s, top + 23 * s, 17 * s, room, theme.fade(kit.cream, a));
    frame.text(theme.body, e.note, r.x + 14 * s, top + 46 * s, 13 * s, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.45), a));
}

fn modeRow(m: Choice, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const cy = r.y + r.height / 2;
    const ink = theme.fade(kit.cream, a);
    const mark = r.x + 38 * s;

    if (on) {
        frame.selected(r, s, a);
    } else {
        slant.fill(frame.chamfer(frame.box(r), .{ 12 * s, 4 * s, 18 * s, 4 * s }), .solid(theme.fade(kit.cream, (if (hover) @as(f32, 0.07) else 0.037) * a)));
    }

    if (m.icon) |icon| {
        theme.iconWeighted(icon, mark, cy, @round(28 * s), 2.8 * s, ink);
    } else {
        const size = 17 * s / theme.capRatio(theme.body);

        slant.italic(theme.body, m.digits, mark - theme.measure(theme.body, m.digits, size) / 2, cy, size, 0.2, ink);
    }

    frame.slanted(theme.bold, m.name, r.x + 72 * s, cy - 11 * s, 17 * s, r.width - 100 * s, ink);
    frame.text(theme.body, m.note, r.x + 74 * s, cy + 13 * s, 13 * s, r.width - 100 * s, theme.fade(theme.mix(kit.cream, kit.muted, 0.45), a));
}

fn header(c: frame.Chrome) bool {
    const e = theme.reveal(0);
    const clicked = frame.back(c, e);

    frame.heading(c, c.titleX(), "PLAY OFFLINE", "Against bots", 600 * c.s, e);

    return clicked;
}

pub fn run(difficulty: *usize, team: *usize) ?Map {
    const entries = mapselect.collect(.combat);
    var cool: f32 = 0;

    if (entries.len == 0) return null;

    map_sel = @min(map_sel, entries.len - 1);
    team.* = @min(team.*, modes.len - 1);
    difficulty.* = @min(difficulty.*, levels.len - 1);

    if (std.c.getenv("DF_MAP")) |name| {
        const want = std.meta.stringToEnum(Map, std.mem.sliceTo(name, 0));

        for (entries, 0..) |e, i| {
            if (want == e.map) map_sel = i;
        }
    }

    rl.EnableCursor();

    while (!rl.WindowShouldClose()) {
        const dt = rl.GetFrameTime();
        var choose = false;
        var back = false;
        var dx: i32 = 0;
        var dy: i32 = 0;
        var turn: i32 = 0;
        var level: i32 = 0;

        cool = @max(0, cool - dt);

        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
        if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
        if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
        if (rl.IsKeyPressed(rl.KEY_Q)) turn = -1;
        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) turn = 1;
        if (rl.IsKeyPressed(rl.KEY_R)) level = -1;
        if (rl.IsKeyPressed(rl.KEY_F)) level = 1;
        if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) choose = true;
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) back = true;

        if (padId()) |id| {
            const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) dx = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) dx = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) dy = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) dy = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_2)) level = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_2)) level = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) choose = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) back = true;

            if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
        }

        if (turn != 0) team.* = cycle(team.*, turn, modes.len);
        if (level != 0) difficulty.* = cycle(difficulty.*, level, levels.len);

        backdrop.open(dt);
        theme.enterScene(theme.tag("matchsetup", 0));

        const v = theme.view();
        const screen = theme.screenView();

        kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);

        const c = frame.chrome();
        const l = layout(c, v.keyed(), entries.len);
        const s = l.s;

        map_sel = moveMap(map_sel, dx, dy, l.cols, entries.len);

        frame.page(c, 1);

        if (header(c)) back = true;

        const lead = theme.reveal(1).a;

        section(l.grid.x, l.grid.y, s, "MAP", lead);
        section(l.list.x, l.list.y, s, "MODE", lead);

        for (entries, 0..) |e, i| {
            const col: f32 = @floatFromInt(i % l.cols);
            const row: f32 = @floatFromInt(i / l.cols);
            const r: rl.Rectangle = .{ .x = l.grid.x + (l.card_w + l.gap) * col, .y = l.grid.y + (l.card_h + l.gap) * row, .width = l.card_w, .height = l.card_h };
            const in = theme.reveal(1 + (col + row) * 0.6);
            const f = in.move(r);
            const feel = theme.touched(theme.tag("match-map", i), f, kit.hovering(f));

            if (feel.click) map_sel = i;

            mapCard(e, f, l, i == map_sel, feel.lit > 0.15, in.a);
        }

        const row_h = 68 * s;
        const row_gap = 8 * s;

        for (modes, 0..) |m, i| {
            const fi: f32 = @floatFromInt(i);
            const r: rl.Rectangle = .{ .x = l.list.x, .y = l.list.y + (row_h + row_gap) * fi, .width = l.list.width, .height = row_h };
            const in = theme.reveal(2 + fi * 0.5);
            const f = in.move(r);
            const feel = theme.touched(theme.tag("match-mode", i), f, kit.hovering(f));

            if (feel.click) team.* = i;

            modeRow(m, f, s, i == team.*, feel.lit > 0.15, in.a);
        }

        const tab_h = 52 * s;
        const tab_gap = 8 * s;
        const tab_w = @floor((l.list.width - tab_gap * (levels.len - 1)) / levels.len);
        const level_y = l.list.y + (row_h + row_gap) * modes.len + 40 * s;
        const level_in = theme.reveal(3);

        section(l.list.x, level_y, s, "DIFFICULTY", level_in.a);

        for (levels, 0..) |name, i| {
            const fi: f32 = @floatFromInt(i);
            const r = level_in.move(.{ .x = l.list.x + (tab_w + tab_gap) * fi, .y = level_y, .width = tab_w, .height = tab_h });
            const feel = theme.touched(theme.tag("match-level", i), kit.hit(r), kit.hovering(r));

            if (feel.click) difficulty.* = i;

            frame.tab(r, s, name, .{ .on = i == difficulty.*, .hover = feel.lit > 0.15 }, level_in.a);
        }

        const play_h = 56 * s;
        const grid_end = l.grid.y + l.card_h * @as(f32, @floatFromInt(l.rows)) + l.gap * @as(f32, @floatFromInt(l.rows - 1));
        const play: rl.Rectangle = .{ .x = l.list.x, .y = @max(level_y + tab_h + 24 * s, grid_end - play_h), .width = l.list.width, .height = play_h };
        const play_in = theme.reveal(4);
        const play_r = play_in.move(play);
        const play_feel = theme.touched(theme.tag("match-play", 0), kit.hit(play_r), kit.hovering(play_r));

        if (play_feel.click) choose = true;

        frame.slim(play_r, s, "PLAY", .{ .primary = true, .icon = .play, .key = if (v.keyed()) (if (theme.pad_live) "A" else "Enter") else "", .hover = play_feel.lit > 0.15, .list = true }, play_in.a);

        if (v.keyed()) {
            const keys = [_]theme.Hint{
                .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Map" },
                .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = "Mode" },
                .{ .key = if (theme.pad_live) "LT / RT" else "R / F", .label = "Difficulty" },
                .{ .key = if (theme.pad_live) "A" else "Enter", .label = "Play" },
                .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Back" },
            };

            frame.footer(c, &keys, theme.reveal(4).a);
        }

        if (std.c.getenv("DF_MAPSHOT")) |shot| {
            shot_frames += 1;

            if (shot_frames == 200) {
                rlgl.rlDrawRenderBatchActive();
                theme.screenshot(shot);
                std.c.exit(0);
            }
        }

        backdrop.close(dt);

        if (back) return null;

        if (choose) {
            rl.DisableCursor();

            return entries[map_sel].map;
        }
    }

    return null;
}
