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
const game_mod = @import("game.zig");
const survival = @import("survival.zig");
const battle = @import("battle.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const points = @import("points.zig");
const settings = @import("settings.zig");

const Map = shared.terrain.Map;
const weapons = shared.weapons;

pub const Picture = *const fn (index: u8, make: bool) ?rl.Texture2D;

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
    .{ .name = "SURVIVAL", .note = "Waves of robots, one life", .icon = .shield },
    .{ .name = "KING OF THE HILL", .note = "Hold the point longest", .icon = .flag },
    .{ .name = "CONTROL POINTS", .note = "Attack or defend A, B, C", .icon = .target },
};

const sizes = [_]Choice{
    .{ .name = "1V1", .note = "You against one bot", .digits = "1v1" },
    .{ .name = "TEAM 3V3", .note = "Two bots on your side", .digits = "3v3" },
};

const room_sizes = [_]Choice{
    .{ .name = "1V1", .note = "One player on each side", .digits = "1v1" },
    .{ .name = "TEAM 3V3", .note = "Three players on each side", .digits = "3v3" },
};

const parties = [_]Choice{
    .{ .name = "SOLO", .note = "First to 15 kills", .icon = .person },
    .{ .name = "TEAMS OF 3", .note = "First team to 40 kills", .digits = "3" },
};

const sword_sizes = [_]Choice{
    .{ .name = "DUEL", .note = "First to 3 rounds", .digits = "1v1" },
    .{ .name = "FREE FOR ALL", .note = "Eight fighters, first to 10 kills", .icon = .crosshair },
};

const sword_kits = shared.swordroom.Arsenal.names;
const sword_elements = shared.swordroom.Arsenal.elements;

pub const Kind = enum { fight, tennis, battle, sword };

fn mapSlot(k: Kind) usize {
    return if (k == .sword) 4 else @backingInt(k);
}

const levels = [_][:0]const u8{ "Easy", "Normal", "Hard" };

const team_modes = 3;
pub const survival_row = 3;
pub const hill_row = 4;
pub const push_row = 5;
const cells = weapons.count + 1;
const wide_cells = 7;

var kind: Kind = .fight;
var special: ?usize = null;
var squad: usize = 0;
var only: ?u8 = null;
var picking = false;
var cell_sel: usize = 0;
var map_sel: usize = 0;
var drop_buf: [16]mapselect.Entry = undefined;
var drop_n: usize = 0;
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

pub fn place(want: Kind) ?mapselect.Entry {
    const drops = mapselect.collect(.battle).len > 0;
    const last = if (want == .battle) settings.unset_map else settings.home_maps[mapSlot(want)];
    var first: ?mapselect.Entry = null;

    for (mapselect.collect(if (want == .battle and drops) .battle else .combat)) |e| {
        if (want == .tennis and e.map == .islands) continue;
        if (want == .sword and !shared.swordarena.allowed(e.map)) continue;
        if (@backingInt(e.map) == last) return e;
        if (first == null) first = e;
    }

    return first;
}

pub fn ruleName(want: Kind, team: usize) [:0]const u8 {
    const was = kind;

    defer kind = was;

    kind = want;

    if (want == .sword) return if (settings.sword_brawl) "Sword fight, eight fighters" else "Sword duel, first to 3 rounds";
    if (want == .battle) return if (squad == 1) "Vehicle fight, teams of 3" else "Vehicle fight, first to 15 kills";

    return rowsOf()[rowNow(team)].name;
}

pub fn quick(want: Kind) ?Map {
    const e = place(want) orelse return null;

    kind = want;
    picking = false;

    return e.map;
}

pub fn clear() void {
    survival.on = false;
    battle.on = false;
    tennis.on = false;
    swordmode.on = false;
    points.on = false;
    game_mod.only_weapon = null;
}

pub fn apply() void {
    survival.on = kind == .fight and special == survival_row;
    battle.on = kind == .battle;
    tennis.on = kind == .tennis;
    swordmode.on = kind == .sword;
    if (swordmode.on) swordmode.choose();
    points.on = kind == .fight and (special == hill_row or special == push_row);
    points.mode = if (special == push_row) .push else .hill;
    game_mod.only_weapon = if (tennis.on) null else only;

    if (survival.on or battle.on) game_mod.team_mode = .ffa;
    battle.teams = squad == 1;
    if (battle.on or swordmode.on) game_mod.only_weapon = null;
    if (swordmode.on) game_mod.team_mode = .ffa;
    if (tennis.on) game_mod.team_mode = .tdm3;
    if (points.on) game_mod.team_mode = .tdm5;
}

fn cellName(cell: usize, buf: []u8) [:0]const u8 {
    if (cell == 0) return "All weapons";

    return std.fmt.bufPrintSentinel(buf, "{s}", .{weapons.specs[cell - 1].name}, 0) catch "";
}

fn gun(tex: rl.Texture2D, cx: f32, cy: f32, w: f32, a: f32) void {
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, .{ .x = cx - w / 2, .y = cy - w / 4, .width = w, .height = w / 2 }, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, a));
}

fn weaponRow(r: rl.Rectangle, s: f32, key: [:0]const u8, picture: Picture, hover: bool, a: f32) void {
    const cy = r.y + r.height / 2;
    const ink = theme.fade(kit.cream, a);
    const chip: f32 = if (key.len > 0) frame.keyWidth(key, s) else 0;
    var buf: [40]u8 = undefined;
    var x = r.x + 20 * s;

    frame.framed(r, 9 * s, (if (only != null) @as(f32, 2.5) else 1.5) * s, theme.fade(if (only != null) kit.flare else theme.mix(kit.navy, kit.line, 0.95), a), theme.fade(theme.mix(kit.navy, kit.cream, if (hover) 0.1 else 0.045), a));

    if (only) |w| {
        if (picture(w, false)) |tex| gun(tex, r.x + 66 * s, cy, 100 * s, a);

        x = r.x + 126 * s;
    }

    frame.text(theme.bold, cellName(if (only) |w| @as(usize, w) + 1 else 0, &buf), x, cy, 17 * s, r.x + r.width - 60 * s - chip - x, ink);

    if (chip > 0) _ = frame.keyChip(r.x + r.width - 48 * s - chip, cy, s, key, kit.line, a);

    theme.iconWeighted(.chevron, r.x + r.width - 24 * s, cy, @round(22 * s), 3 * s, ink);
}

fn weaponPage(c: frame.Chrome, keyed: bool, picture: Picture, dx: i32, dy: i32, choose: bool, back: bool) void {
    const s = c.s;
    const e = theme.reveal(0);
    const side = c.back.x - c.card.x;
    const top = c.card.y + 106 * s;
    const foot: f32 = if (keyed) 72 * s else 54 * s;
    const gap = @round(12 * s);
    const rows = (cells + wide_cells - 1) / wide_cells;
    const w = (c.card.width - side * 2 - gap * (wide_cells - 1)) / wide_cells;
    const h = @floor((c.card.y + c.card.height - foot - top - gap * @as(f32, @floatFromInt(rows - 1))) / @as(f32, @floatFromInt(rows)));

    frame.openPage(c, 1);

    const leave = frame.back(c, e);

    frame.heading(c, c.titleX(), "WEAPONS", "Everyone uses only the one you pick", 600 * s, e);

    if (dx != 0 or dy != 0) cell_sel = moveMap(cell_sel, dx, dy, wide_cells, cells);

    var chosen: ?usize = if (choose) cell_sel else null;

    for (0..cells) |i| {
        const col: f32 = @floatFromInt(i % wide_cells);
        const row: f32 = @floatFromInt(i / wide_cells);
        const r: rl.Rectangle = .{ .x = @round(c.card.x + side + (w + gap) * col), .y = top + (h + gap) * row, .width = @round(w), .height = h };
        const feel = theme.touched(theme.tag("match-gun", i), r, kit.hovering(r));
        const current = i == if (only) |g| @as(usize, g) + 1 else 0;
        const at = i == cell_sel and keyed;
        const lit = at or feel.lit > 0.15;
        const cx = r.x + r.width / 2;
        var buf: [40]u8 = undefined;

        if (theme.pointer.moved and theme.pointer.over(r)) cell_sel = i;
        if (feel.click) chosen = i;

        frame.framed(r, 10 * s, (if (current or at) @as(f32, 2.5) else 1.5) * s, theme.fade(if (current) kit.flare else if (at) kit.cream else theme.mix(kit.navy, kit.line, 0.95), e.a), theme.fade(theme.mix(kit.navy, if (current) kit.flare else kit.cream, if (lit) 0.11 else 0.05), e.a));

        if (h < 88 * s) {
            const image = @min(w * 0.46, (h - 8 * s) * 2);
            const mid = r.x + 8 * s + image / 2;
            const name_x = r.x + image + 16 * s;

            if (i == 0) {
                theme.iconWeighted(.grid, mid, r.y + h / 2, @round(34 * s), 3 * s, theme.fade(kit.cream, e.a));
            } else if (picture(@intCast(i - 1), false)) |tex| {
                gun(tex, mid, r.y + h / 2, image, e.a);
            }

            frame.text(theme.bold, cellName(i, &buf), name_x, r.y + h / 2, 15 * s, r.x + r.width - 10 * s - name_x, theme.fade(kit.cream, e.a));

            continue;
        }

        if (i == 0) {
            theme.iconWeighted(.grid, cx, r.y + (h - 34 * s) / 2, @round(40 * s), 3 * s, theme.fade(kit.cream, e.a));
        } else if (picture(@intCast(i - 1), false)) |tex| {
            gun(tex, cx, r.y + (h - 30 * s) / 2, @min(w * 0.9, (h - 36 * s) * 2), e.a);
        }

        frame.centred(theme.bold, cellName(i, &buf), cx, r.y + h - 20 * s, 15 * s, w - 16 * s, theme.fade(kit.cream, e.a));
    }

    if (keyed) {
        const pad = theme.pad_live;
        const keys = [_]theme.Hint{
            .{ .key = if (pad) "D-pad" else "Arrows", .label = "Weapon" },
            .{ .key = if (pad) "A" else "Enter", .label = "Pick" },
            .{ .key = if (pad) "B" else "Esc", .label = "Back" },
        };

        frame.footer(c, &keys, e.a);
    }

    if (chosen) |i| only = if (i == 0) null else @intCast(i - 1);

    if (chosen != null or leave or back) picking = false;
}

fn makePicture(picture: Picture) void {
    if (only) |w| {
        if (picture(w, false) == null) {
            _ = picture(w, true);

            return;
        }
    }

    if (!picking) return;

    for (0..weapons.count) |i| {
        if (picture(@intCast(i), false) != null) continue;

        _ = picture(@intCast(i), true);

        return;
    }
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
    const foot: f32 = if (keyed) 72 * s else 54 * s;
    const side = c.back.x - c.card.x;
    const between = 40 * s;
    const list_w = @as(f32, if (kind == .fight) 500 else 430) * s;
    const label_h = 40 * s;
    const top = c.card.y + head + label_h;
    const tall = c.card.height - head - foot - label_h;
    const gap = @round(16 * s);
    const text_h = @round(66 * s);
    const grid: rl.Rectangle = .{ .x = c.card.x + side, .y = top, .width = c.card.width - side * 2 - list_w - between, .height = tall };
    const list: rl.Rectangle = .{ .x = grid.x + grid.width + between, .y = top, .width = list_w, .height = tall };
    const cols = @min(count, mapselect.standard_columns);
    const rows = (count + cols - 1) / cols;
    const nc: f32 = @floatFromInt(cols);
    const nr: f32 = @floatFromInt(rows);
    const w = @floor((grid.width - gap * (nc - 1)) / nc);
    const h = @floor(@min((grid.height - gap * (nr - 1)) / nr, w * 0.91 + text_h));

    return .{ .s = s, .grid = grid, .list = list, .cols = cols, .rows = rows, .card_w = w, .card_h = h, .image = h - text_h, .gap = gap };
}

fn section(x: f32, y: f32, s: f32, name: [:0]const u8, a: f32) void {
    frame.text(theme.bold, name, x, y - 20 * s, 15 * s, 300 * s, theme.fade(kit.muted, a));
}

fn mapCard(e: mapselect.Entry, r: rl.Rectangle, l: Layout, on: bool, hover: bool, a: f32) void {
    const s = l.s;
    const by = 4 * s;
    const path = frame.controlPath(r, s, on);
    const lift: f32 = if (on) 0.07 else if (hover) 0.035 else 0;
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.flare, lift);
    const image: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = r.width, .height = l.image };
    const top = image.y + image.height;
    const room = r.width - 28 * s;

    slant.fillConvex(path, .solid(theme.fade(face, a)));
    mapselect.photo(e.map, image, .{ by, by, 0, 0 }, on, a);
    if (on) frame.outline(path, @max(2, 3 * s), theme.fade(kit.flare, a));
    frame.text(theme.bold, e.name, r.x + 14 * s, top + 23 * s, 17 * s, room, theme.fade(kit.cream, a));
    frame.text(theme.body, e.note, r.x + 14 * s, top + 46 * s, 13 * s, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.45), a));
}

fn modeRow(m: Choice, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const cy = r.y + r.height / 2;
    const ink = theme.fade(kit.cream, a);
    const tight = r.width < 300 * s;
    const mark = r.x + @as(f32, if (tight) 30 else 38) * s;
    const text = r.x + @as(f32, if (tight) 56 else 72) * s;
    const room = r.x + r.width - text - @as(f32, if (tight) 22 else 28) * s;

    if (on) {
        frame.selected(r, s, a);
    } else {
        slant.fillConvex(frame.controlPath(r, s, false), .solid(theme.fade(if (hover) kit.raised else kit.slab, a)));
    }

    if (m.icon) |icon| {
        theme.iconWeighted(icon, mark, cy, @round(28 * s), 2.8 * s, ink);
    } else {
        const size = 17 * s / theme.capRatio(theme.body);

        slant.italic(theme.body, m.digits, mark - theme.measure(theme.body, m.digits, size) / 2, cy, size, 0.2, ink);
    }

    frame.text(theme.bold, m.name, text, cy - 12.5 * s, 17 * s, room, ink);
    frame.text(theme.body, m.note, text + 2 * s, cy + 11 * s, 13 * s, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.45), a));
}

fn launchButton(r: rl.Rectangle, s: f32, label: [:0]const u8, mode: [:0]const u8, map_name: [:0]const u8, key: [:0]const u8, hover: bool, a: f32) void {
    const cy = r.y + r.height / 2;
    const x = r.x + 66 * s;
    const kx = r.x + r.width - 20 * s - if (key.len > 0) frame.keyWidth(key, s) else 0;
    const room = kx - x - 12 * s;
    const ink = theme.fade(kit.dusk, a);
    const k = @min(s, r.height / 68);
    var line: [112]u8 = undefined;
    const detail = std.fmt.bufPrintSentinel(&line, "{s}  /  {s}", .{ mode, map_name }, 0) catch map_name;

    frame.controlFace(r, s, true, hover, a);
    theme.iconWeighted(.play, r.x + 34 * s, cy, @round(32 * s), 3.2 * s, ink);
    frame.text(theme.heavy, label, x, cy - 10 * k, 19 * k, room, ink);
    frame.text(theme.bold, detail, x, cy + 13 * k, 13 * k, room, ink);

    if (key.len > 0) _ = frame.keyChip(kx, cy, s, key, kit.dusk, a);
}

fn shoot() void {
    const shot = std.c.getenv("DF_MAPSHOT") orelse return;

    shot_frames += 1;

    if (shot_frames < 200 or rl.GetTime() < 6) return;

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(shot);
    std.c.exit(0);
}

fn weaponNamed(name: []const u8) ?u8 {
    for (weapons.specs, 0..) |spec, i| {
        if (std.ascii.eqlIgnoreCase(spec.name, name)) return @intCast(i);
    }

    return null;
}

pub fn env() void {
    if (std.c.getenv("DF_ONLY")) |name| only = weaponNamed(std.mem.sliceTo(name, 0));

    if (std.c.getenv("DF_SURVIVAL") != null) special = survival_row;
    if (std.c.getenv("DF_BATTLE") != null) kind = .battle;
    if (std.c.getenv("DF_SWORD") != null) kind = .sword;
    if (std.c.getenv("DF_BATTLETEAMS") != null) squad = 1;

    if (std.c.getenv("DF_POINTS")) |name| special = if (std.mem.eql(u8, std.mem.sliceTo(name, 0), "push")) push_row else hill_row;

    if (std.c.getenv("DF_TENNIS")) |size| {
        kind = .tennis;
        tennis.duel = std.mem.eql(u8, std.mem.sliceTo(size, 0), "1v1");
    }

    tennis.auto = std.c.getenv("DF_TENNISAUTO") != null;
    swordmode.env();
    if (std.c.getenv("DF_TENNISFP") != null) @import("settings.zig").badminton_third = false;
    battle.auto = std.c.getenv("DF_BATTLEAUTO") != null;
    points.auto = std.c.getenv("DF_POINTSAUTO") != null;
    if (std.c.getenv("DF_POINTSIDE")) |side| points.first = if (std.mem.eql(u8, std.mem.sliceTo(side, 0), "defend")) 1 - points.mine() else points.mine();
}

fn header(c: frame.Chrome) bool {
    const e = theme.reveal(0);
    const clicked = frame.back(c, e);

    switch (kind) {
        .fight => frame.heading(c, c.titleX(), "PLAY OFFLINE", "Against bots", 600 * c.s, e),
        .battle => frame.heading(c, c.titleX(), "BATTLE", if (squad == 1) "Pick a vehicle, first team to 40 kills" else "Pick a vehicle, first to 15 kills", 600 * c.s, e),
        .tennis => frame.heading(c, c.titleX(), "BADMINTON", "Land the ball on their side, first to 7", 600 * c.s, e),
        .sword => frame.heading(c, c.titleX(), "SWORD MODE", if (settings.sword_brawl) "Everyone alone, first to 10 kills" else "One against one, first to 3 rounds", 600 * c.s, e),
    }

    return clicked;
}

fn rowsOf() []const Choice {
    return switch (kind) {
        .fight => &modes,
        .tennis => &sizes,
        .battle => &parties,
        .sword => &sword_sizes,
    };
}

pub fn combatRow(team: usize) usize {
    return special orelse team;
}

fn rowNow(team: usize) usize {
    return switch (kind) {
        .tennis => @intFromBool(!tennis.duel),
        .battle => squad,
        .sword => @intFromBool(settings.sword_brawl),
        .fight => combatRow(team),
    };
}

fn pickRow(row: usize, team: *usize) void {
    if (kind == .tennis) {
        tennis.duel = row == 0;

        return;
    }

    if (kind == .sword) {
        settings.sword_brawl = row == 1;

        return;
    }

    if (kind == .battle) {
        squad = row;

        return;
    }

    special = if (row >= team_modes) row else null;

    if (special == null) team.* = row;
}

fn placesNow(all: []const mapselect.Entry) []const mapselect.Entry {
    return if (kind == .battle and drop_n > 0) drop_buf[0..drop_n] else all;
}

fn keepMap(entries: []const mapselect.Entry, map: Map) void {
    map_sel = 0;

    for (entries, 0..) |e, i| {
        if (e.map == map) map_sel = i;
    }
}

pub fn roomTeams() bool {
    return switch (kind) {
        .battle => squad == 1,
        .tennis => !tennis.duel,
        .sword => settings.sword_brawl,
        .fight => unreachable,
    };
}

fn arenas(out: *[16]mapselect.Entry) []const mapselect.Entry {
    var n: usize = 0;

    for (mapselect.collect(.combat)) |e| {
        if (n == out.len or !shared.swordarena.allowed(e.map)) continue;

        out[n] = e;
        n += 1;
    }

    return out[0..n];
}

pub fn run(want_kind: Kind, difficulty: *usize, team: *usize, picture: Picture, online: bool) ?Map {
    kind = want_kind;

    const rows = if (online and kind == .tennis) &room_sizes else rowsOf();
    const drops = mapselect.collect(.battle);

    drop_n = @min(drops.len, drop_buf.len);
    @memcpy(drop_buf[0..drop_n], drops[0..drop_n]);

    var fields: [16]mapselect.Entry = undefined;
    const all = if (kind == .sword) arenas(&fields) else mapselect.collect(.combat);
    var entries = placesNow(all);
    var cool: f32 = 0;
    var sky = @import("environmentpicker.zig").Picker.init();

    var lit: ?Map = null;

    if (entries.len == 0) return null;

    if (place(want_kind)) |e| keepMap(entries, e.map);

    map_sel = @min(map_sel, entries.len - 1);
    team.* = @min(team.*, team_modes - 1);
    picking = kind == .fight and std.c.getenv("DF_PICKGUN") != null;
    difficulty.* = @min(difficulty.*, levels.len - 1);

    if (std.c.getenv("DF_MAP")) |name| {
        const want = shared.terrain.selected(std.mem.sliceTo(name, 0)) orelse return null;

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
        var guns = false;
        var forge = false;

        cool = @max(0, cool - dt);

        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
        if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
        if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
        if (rl.IsKeyPressed(rl.KEY_Q)) turn = -1;
        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) turn = 1;
        if (rl.IsKeyPressed(rl.KEY_R)) level = -1;
        if (rl.IsKeyPressed(rl.KEY_F)) level = 1;
        if (rl.IsKeyPressed(rl.KEY_G)) guns = true;
        if (rl.IsKeyPressed(rl.KEY_T)) forge = true;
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
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) guns = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP)) forge = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) back = true;

            if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
        }

        if (turn != 0 and !picking) pickRow(cycle(rowNow(team.*), turn, rows.len), team);

        if (level != 0 and !picking and !online) difficulty.* = cycle(difficulty.*, level, levels.len);

        makePicture(picture);
        backdrop.open(dt);
        theme.enterScene(theme.tag("matchsetup", @intFromBool(picking)));

        const v = theme.view();
        const screen = theme.screenView();

        kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);

        const c = frame.chrome();

        if (picking) {
            weaponPage(c, v.keyed(), picture, dx, dy, choose, back);
            shoot();
            backdrop.close(dt);

            continue;
        }

        const places = placesNow(all);

        if (places.ptr != entries.ptr) {
            const was = entries[map_sel].map;

            entries = places;
            keepMap(entries, was);
        }

        const l = layout(c, v.keyed(), entries.len);
        const s = l.s;

        map_sel = moveMap(map_sel, dx, dy, l.cols, entries.len);

        frame.openPage(c, 1);

        if (kind == .sword and lit != entries[map_sel].map) {
            lit = entries[map_sel].map;
            sky.choice = shared.swordarena.light(entries[map_sel].map);
        }

        if (header(c)) back = true;
        sky.drawFor(c, entries[map_sel].map);

        const lead = theme.reveal(1).a;

        section(l.grid.x, l.grid.y, s, "MAP", lead);
        section(l.list.x, l.list.y, s, if (kind == .fight) "MODE" else "PLAYERS", lead);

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

        const across: usize = if (rows.len > 4) 2 else 1;
        const lines = (rows.len + across - 1) / across;
        const row_h = std.math.clamp(@floor((l.list.height - (if (kind == .sword) @as(f32, 392) else 296) * s) / @as(f32, @floatFromInt(lines))), 50 * s, 66 * s);
        const row_gap = 6 * s;
        const row_w = @floor((l.list.width - row_gap * @as(f32, @floatFromInt(across - 1))) / @as(f32, @floatFromInt(across)));

        for (rows, 0..) |m, i| {
            const fi: f32 = @floatFromInt(i);
            const lone = i % across == 0 and i == rows.len - 1;
            const r: rl.Rectangle = .{ .x = l.list.x + (row_w + row_gap) * @as(f32, @floatFromInt(i % across)), .y = l.list.y + (row_h + row_gap) * @as(f32, @floatFromInt(i / across)), .width = if (lone) l.list.width else row_w, .height = row_h };
            const in = theme.reveal(2 + fi * 0.5);
            const f = in.move(r);
            const feel = theme.touched(theme.tag("match-mode", i), f, kit.hovering(f));

            if (feel.click) pickRow(i, team);

            modeRow(m, f, s, i == rowNow(team.*), feel.lit > 0.15, in.a);
        }

        const tab_h = 46 * s;
        const tab_gap = 8 * s;
        const tab_w = @floor((l.list.width - tab_gap * (levels.len - 1)) / levels.len);
        const level_y = l.list.y + (row_h + row_gap) * @as(f32, @floatFromInt(lines)) + 44 * s;
        const level_in = theme.reveal(3);

        if (!online) section(l.list.x, level_y, s, "DIFFICULTY", level_in.a);

        if (!online) for (levels, 0..) |name, i| {
            const fi: f32 = @floatFromInt(i);
            const r = level_in.move(.{ .x = l.list.x + (tab_w + tab_gap) * fi, .y = level_y, .width = tab_w, .height = tab_h });
            const feel = theme.touched(theme.tag("match-level", i), kit.hit(r), kit.hovering(r));

            if (feel.click) difficulty.* = i;

            frame.tab(r, s, name, .{ .on = i == difficulty.*, .hover = feel.lit > 0.15 }, level_in.a);
        };

        const armed = kind == .fight;
        const bladed = kind == .sword;
        const racket = kind == .tennis;
        const gun_y = if ((bladed or racket) and online) level_y else if (armed or bladed or racket) level_y + tab_h + 50 * s else level_y;
        const racket_reach = if (racket) kit.reach(v) else 0;
        const gun_h = if (armed) 58 * s else std.math.clamp(racket_reach, tab_h, 76 * s);
        const gun_in = theme.reveal(3.5);
        const gun_r = gun_in.move(.{ .x = l.list.x, .y = gun_y, .width = l.list.width, .height = gun_h });

        if (armed) {
            const gun_feel = theme.touched(theme.tag("match-guns", 0), gun_r, kit.hovering(gun_r));

            section(l.list.x, gun_y, s, "WEAPONS", gun_in.a);
            weaponRow(gun_r, s, if (v.keyed()) (if (theme.pad_live) "X" else "G") else "", picture, gun_feel.lit > 0.15, gun_in.a);

            if (gun_feel.click or guns) {
                picking = true;
                cell_sel = if (only) |w| @as(usize, w) + 1 else 0;
            }
        }

        if (bladed or racket) {
            if (bladed and settings.sword_kit >= sword_kits.len) settings.sword_kit = 0;
            const selected = if (racket) settings.badminton_rackets[settings.badminton_racket] else sword_kits[settings.sword_kit];
            section(l.list.x, gun_y, s, if (racket) "RACKET" else "WEAPON", gun_in.a);
            if (racket and v.keyed()) _ = frame.keyChip(l.list.x + 80 * s, gun_y - 20 * s, s, if (theme.pad_live) "X" else "G", kit.navy, gun_in.a);
            const arrow = @min(@max(56 * s, racket_reach), gun_r.width * 0.25);
            const width = gun_r.width - 2 * (arrow + tab_gap);
            var delta: i32 = @intFromBool(guns);
            for ([_][:0]const u8{ "<", selected, ">" }, 0..) |name, i| {
                const x = switch (i) {
                    0 => gun_r.x,
                    1 => gun_r.x + arrow + tab_gap,
                    else => gun_r.x + gun_r.width - arrow,
                };
                const r = rl.Rectangle{ .x = x, .y = gun_r.y, .width = if (i == 1) width else arrow, .height = gun_h };
                const feel = theme.touched(theme.tag("match-kit", i), kit.hit(r), kit.hovering(r));
                if (feel.click) delta = if (i == 0) -1 else 1;
                frame.tab(r, s, name, .{ .on = i == 1, .hover = feel.lit > 0.15 }, gun_in.a);
            }
            if (racket) {
                if (delta != 0) settings.cycleRacket(delta);
            } else {
                settings.sword_kit = @intCast(@mod(@as(i32, settings.sword_kit) + delta, @as(i32, sword_kits.len)));

                const element = &settings.sword_elements[settings.sword_kit];
                const forge_y = gun_y + gun_h + 46 * s;

                if (element.* >= sword_elements.len) element.* = 0;

                section(l.list.x, forge_y, s, "ELEMENT", gun_in.a);
                if (v.keyed()) _ = frame.keyChip(l.list.x + 88 * s, forge_y - 20 * s, s, if (theme.pad_live) "Y" else "T", kit.navy, gun_in.a);

                var turned: i32 = @intFromBool(forge);

                for ([_][:0]const u8{ "<", sword_elements[element.*], ">" }, 0..) |name, i| {
                    const x = switch (i) {
                        0 => gun_r.x,
                        1 => gun_r.x + arrow + tab_gap,
                        else => gun_r.x + gun_r.width - arrow,
                    };
                    const box = rl.Rectangle{ .x = x, .y = gun_r.y + forge_y - gun_y, .width = if (i == 1) width else arrow, .height = gun_h };
                    const feel = theme.touched(theme.tag("match-element", i), kit.hit(box), kit.hovering(box));

                    if (feel.click) turned = if (i == 0) -1 else 1;

                    frame.tab(box, s, name, .{ .on = i == 1, .hover = feel.lit > 0.15 }, gun_in.a);
                }

                element.* = @intCast(@mod(@as(i32, element.*) + turned, @as(i32, sword_elements.len)));
            }
        }

        const last_y = if (bladed) gun_y + gun_h + 46 * s else gun_y;
        const play_h = std.math.clamp(l.list.y + l.list.height - last_y - gun_h - 20 * s, 54 * s, 74 * s);
        const grid_end = l.grid.y + l.card_h * @as(f32, @floatFromInt(l.rows)) + l.gap * @as(f32, @floatFromInt(l.rows - 1));
        const play: rl.Rectangle = .{ .x = l.list.x, .y = @max(last_y + gun_h + 20 * s, grid_end - play_h), .width = l.list.width, .height = play_h };
        const play_in = theme.reveal(4);
        const play_r = play_in.move(play);
        const play_feel = theme.touched(theme.tag("match-play", 0), kit.hit(play_r), kit.hovering(play_r));

        if (play_feel.click) choose = true;

        const selected_mode = rows[@min(rowNow(team.*), rows.len - 1)].name;
        launchButton(play_r, s, if (online) "CREATE ROOM" else "PLAY", selected_mode, entries[map_sel].name, if (v.keyed()) (if (theme.pad_live) "A" else "Enter") else "", play_feel.lit > 0.15, play_in.a);

        if (v.keyed()) {
            var keys = [_]theme.Hint{
                .{ .key = if (theme.pad_live) "L3 / R3" else "V / B", .label = "Environment" },
                .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Map" },
                .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = if (kind == .fight) "Mode" else "Players" },
                .{ .key = if (theme.pad_live) "LT / RT" else "R / F", .label = "Difficulty" },
                .{ .key = if (theme.pad_live) "A" else "Enter", .label = "Play" },
                .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Back" },
            };

            if (bladed) keys[0] = .{ .key = if (theme.pad_live) "X" else "G", .label = "Weapon" };

            if (online) {
                keys[3] = .{ .key = keys[4].key, .label = "Create room" };
                keys[4] = keys[5];
            }
            frame.footer(c, if (online) keys[0..5] else &keys, theme.reveal(4).a);
        }

        shoot();
        backdrop.close(dt);

        if (back) return null;

        if (choose) {
            if (kind == .sword) sky.lend() else sky.accept();

            rl.DisableCursor();

            if (kind != .battle) {
                settings.home_maps[mapSlot(kind)] = @backingInt(entries[map_sel].map);
                settings.save();
            }

            return entries[map_sel].map;
        }
    }

    return null;
}
