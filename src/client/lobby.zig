const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const net = @import("net.zig");
const netblock = @import("netblock.zig");
const mapselect = @import("mapselect.zig");
const garage = @import("garage.zig");
const skinpicker = @import("skinpicker.zig");
const game_mod = @import("game.zig");
const audio = @import("audio.zig");
const theme = @import("theme.zig");
const backdrop = @import("backdrop.zig");
const diorama = @import("diorama.zig");
const menustage = @import("menustage.zig");
const homeview = @import("homeview.zig");
const dronesetup = @import("dronesetup.zig");
const matchsetup = @import("matchsetup.zig");
const jetmode = @import("jetmode.zig");
const jetpics = @import("jetpics.zig");
const tennis = @import("tennis.zig");
const dronemode = @import("dronemode.zig");
const dronemissions = @import("dronemissions.zig");
const storeview = @import("storeview.zig");
const leaderboard_data = @import("leaderboard.zig");
const menu_mod = @import("menu.zig");
const app = @import("main.zig");
const profile = @import("profile.zig");
const profileview = @import("profileview.zig");
const leaderboardview = @import("leaderboardview.zig");
const loadout_mod = @import("loadout.zig");
const icons_mod = @import("icons.zig");
const soldier = @import("soldier.zig");
const settings = @import("settings.zig");
const race = @import("race.zig");
const rumble = @import("rumble.zig");
const kit = @import("kit.zig");
const records = @import("records.zig");
const frame = @import("frame.zig");
const keyrepeat = @import("keyrepeat.zig");
const slant = @import("slant.zig");
const sart = @import("settingsart.zig");
const hud = @import("hud.zig");

const Map = shared.terrain.Map;
const net_shared = shared.net;
const View = theme.View;

const Screen = enum { home, race_setup, name, online, mode, length, join, connecting, code, profile, leaderboard, loadout, store };

const Option = struct {
    name: [:0]const u8,
    note: [:0]const u8,
    art: Art,
};

const Art = union(enum) {
    icon: theme.Icon,
    digits: [:0]const u8,
};

const online_options = [_]Option{
    .{ .name = "Create room", .note = "Pick a map, share the code", .art = .{ .icon = .flag } },
    .{ .name = "Join room", .note = "Enter a 3-digit code", .art = .{ .icon = .join } },
};

const race_options = online_options ++ [_]Option{
    .{ .name = "Ranked race", .note = "Three laps for a rank", .art = .{ .icon = .trophy } },
};

const mode_options = [_]Option{
    .{ .name = "Free for all", .note = "Every soldier alone", .art = .{ .icon = .crosshair } },
    .{ .name = "Team 3v3", .note = "First to 20 kills", .art = .{ .digits = "3v3" } },
    .{ .name = "Team 5v5", .note = "First to 30 kills", .art = .{ .digits = "5v5" } },
    .{ .name = "Survival", .note = "Waves of robots", .art = .{ .icon = .shield } },
    .{ .name = "King of the Hill", .note = "Hold the point", .art = .{ .icon = .flag } },
    .{ .name = "Control Points", .note = "Capture or defend", .art = .{ .icon = .target } },
};

const weapon_options = [_]Option{
    .{ .name = "All weapons", .note = "Everyone picks a loadout", .art = .{ .icon = .blaster } },
    .{ .name = "Sniper only", .note = "One rifle for everyone", .art = .{ .icon = .crosshair } },
};

const length_options = [_]Option{
    .{ .name = "Quick", .note = "10 minute rounds", .art = .{ .digits = "10" } },
    .{ .name = "Standard", .note = "15 minute rounds", .art = .{ .digits = "15" } },
    .{ .name = "Long", .note = "20 minute rounds", .art = .{ .digits = "20" } },
};

const keypad = [_][:0]const u8{ "1", "2", "3", "4", "5", "6", "7", "8", "9", "Del", "0", "Join" };

const KeyAction = enum { char, shift, space, erase, done };

const Key = struct {
    label: [:0]const u8,
    row: u8,
    col: u8,
    span: u8 = 1,
    action: KeyAction = .char,
};

const key_rows = [_][]const u8{ "1234567890", "QWERTYUIOP", "ASDFGHJKL-", "ZXCVBNM._!" };
const key_cols = 10;

const keyboard = blk: {
    var keys: [44]Key = undefined;
    var n: usize = 0;

    for (key_rows, 0..) |row, r| {
        for (row, 0..) |ch, col| {
            keys[n] = .{ .label = &[_:0]u8{ch}, .row = @intCast(r), .col = @intCast(col) };
            n += 1;
        }
    }

    keys[n] = .{ .label = "Shift", .row = 4, .col = 0, .span = 2, .action = .shift };
    keys[n + 1] = .{ .label = "Space", .row = 4, .col = 2, .span = 4, .action = .space };
    keys[n + 2] = .{ .label = "Del", .row = 4, .col = 6, .span = 2, .action = .erase };
    keys[n + 3] = .{ .label = "Done", .row = 4, .col = 8, .span = 2, .action = .done };

    break :blk keys;
};

const done_key = keyboard.len - 1;

const pass_cap = 32;

const NameEntry = struct {
    text: [net_shared.name_len]u8 = @splat(0),
    len: usize = 0,
    pass: [pass_cap]u8 = @splat(0),
    pass_len: usize = 0,
    field: u8 = 0,
    reveal: bool = false,
    upper: bool = true,
    focus: usize = 0,
    age: f32 = 0,

    const Slot = struct { buf: []u8, len: *usize };

    fn slot(e: *NameEntry) Slot {
        return if (e.field == 0) .{ .buf = &e.text, .len = &e.len } else .{ .buf = &e.pass, .len = &e.pass_len };
    }

    fn load(e: *NameEntry) void {
        const n = net.defaultName();
        const p = net.passwordText();

        e.text = n;
        e.len = net_shared.nameSlice(&n).len;
        e.pass = @splat(0);
        e.pass_len = @min(p.len, pass_cap);
        @memcpy(e.pass[0..e.pass_len], p[0..e.pass_len]);
        e.focus = done_key;
        e.age = 0;
        e.reveal = false;
        e.select(if (e.len >= 2 and e.pass_len == 0) 1 else 0);
    }

    fn select(e: *NameEntry, field: u8) void {
        e.field = field;
        e.upper = false;
    }

    fn shift(e: *NameEntry) void {
        e.upper = e.field != 0 and !e.upper;
    }

    fn put(e: *NameEntry, ch: u8) void {
        const s = e.slot();

        if (s.len.* >= s.buf.len or ch < 32 or ch >= 127) return;

        if (e.field == 0 and ch == ' ' and e.len == 0) return;

        var c = ch;

        if (std.ascii.isAlphabetic(c)) c = if (e.upper and e.field != 0) std.ascii.toUpper(c) else std.ascii.toLower(c);

        s.buf[s.len.*] = c;
        s.len.* += 1;

        if (std.ascii.isAlphabetic(c)) e.upper = false;
    }

    fn typed(e: *NameEntry, ch: u8) void {
        const s = e.slot();

        if (s.len.* >= s.buf.len or ch < 32 or ch >= 127) return;

        if (e.field == 0 and ch == ' ' and e.len == 0) return;

        s.buf[s.len.*] = if (e.field == 0) std.ascii.toLower(ch) else ch;
        s.len.* += 1;
        e.upper = false;
    }

    fn erase(e: *NameEntry) void {
        const s = e.slot();

        if (s.len.* == 0) return;

        s.len.* -= 1;
        s.buf[s.len.*] = 0;
    }

    fn nameOk(e: NameEntry) bool {
        return std.mem.trim(u8, e.text[0..e.len], " ").len >= 2;
    }

    fn ready(e: NameEntry) bool {
        return e.nameOk() and e.pass_len >= shared.login.pass_min;
    }

    fn move(e: *NameEntry, dx: i32, dy: i32) void {
        const k = keyboard[e.focus];

        if (dx != 0) {
            var i: i32 = @intCast(e.focus);

            while (true) {
                i = @mod(i + dx, @as(i32, keyboard.len));

                if (keyboard[@intCast(i)].row == k.row) break;
            }

            e.focus = @intCast(i);
        }

        if (dy != 0) {
            const rows: i32 = key_rows.len + 1;
            const row: u8 = @intCast(@mod(@as(i32, k.row) + dy, rows));
            const center = @as(f32, @floatFromInt(k.col)) + @as(f32, @floatFromInt(k.span)) / 2;

            for (keyboard, 0..) |o, i| {
                if (o.row != row) continue;

                if (center >= @as(f32, @floatFromInt(o.col)) and center < @as(f32, @floatFromInt(o.col + o.span))) {
                    e.focus = i;

                    return;
                }
            }
        }
    }

    fn press(e: *NameEntry, i: usize) bool {
        const k = keyboard[i];

        switch (k.action) {
            .char => e.put(k.label[0]),
            .shift => e.shift(),
            .space => e.put(' '),
            .erase => e.erase(),
            .done => {
                if (e.ready()) return true;

                e.select(if (e.nameOk()) 1 else 0);
            },
        }

        return false;
    }
};

const Input = struct {
    dx: i32 = 0,
    dy: i32 = 0,
    ok: bool = false,
    back: bool = false,
    erase: bool = false,
    erase_down: bool = false,
    digit: ?u8 = null,
    enter: bool = false,
    start: bool = false,
    shift: bool = false,
};

var cool: f32 = 0;
var erase_rep: keyrepeat.Repeat = .{};
var erase_hold = false;

fn erases(in: Input, dt: f32, touched: bool) u32 {
    if (!theme.pointer.down) erase_hold = false;

    if (touched) erase_hold = true;

    return erase_rep.tick(in.erase or in.erase_down or erase_hold, dt);
}
var name_draw: [32]u8 = undefined;

fn previewRumble(dt: f32) void {
    const pads = @import("pads.zig");
    const found = padId();

    rumble.attach(if (found) |id| pads.name(id) else "");
    rumble.drive(dt, .{ .pad = found != null, .phone = builtin.abi.isAndroid(), .live = false, .on = settings.vibration, .strength = settings.vibration_strength });
}

fn padId() ?c_int {
    return @import("pads.zig").find();
}

fn stageNudge() f32 {
    var by: f32 = 0;

    if (rl.IsKeyDown(rl.KEY_Q)) by -= 1;
    if (rl.IsKeyDown(rl.KEY_E)) by += 1;

    if (padId()) |id| {
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) by -= 1;
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) by += 1;
    }

    return by;
}

fn readInput(dt: f32, typing: bool) Input {
    var in: Input = .{};

    cool = @max(0, cool - dt);

    if (rl.IsKeyPressed(rl.KEY_RIGHT) or (!typing and rl.IsKeyPressed(rl.KEY_D))) in.dx = 1;
    if (rl.IsKeyPressed(rl.KEY_LEFT) or (!typing and rl.IsKeyPressed(rl.KEY_A))) in.dx = -1;
    if (rl.IsKeyPressed(rl.KEY_DOWN) or (!typing and rl.IsKeyPressed(rl.KEY_S))) in.dy = 1;
    if (rl.IsKeyPressed(rl.KEY_UP) or (!typing and rl.IsKeyPressed(rl.KEY_W))) in.dy = -1;
    if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER) or (!typing and rl.IsKeyPressed(rl.KEY_SPACE))) in.ok = true;
    if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER)) in.enter = true;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) in.back = true;
    if (rl.IsKeyPressed(rl.KEY_BACKSPACE) or rl.IsKeyPressed(rl.KEY_DELETE)) in.erase = true;
    if (rl.IsKeyDown(rl.KEY_BACKSPACE) or rl.IsKeyDown(rl.KEY_DELETE)) in.erase_down = true;

    var k: u8 = 0;

    while (k < 10 and !typing) : (k += 1) {
        if (rl.IsKeyPressed(rl.KEY_ZERO + @as(c_int, k)) or rl.IsKeyPressed(rl.KEY_KP_0 + @as(c_int, k))) in.digit = k;
    }

    if (padId()) |id| {
        const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
        const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) in.dx = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) in.dx = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) in.dy = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) in.dy = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT)) in.ok = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) in.back = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) in.erase = true;
        if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) in.erase_down = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT)) in.start = true;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP)) in.shift = true;

        if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
    }

    return in;
}

fn mapName(m: u8) [:0]const u8 {
    if (m >= std.enums.values(Map).len) return "unknown";

    return @tagName(@as(Map, @fromBackingInt(@intCast(m))));
}

fn reasonText(r: shared.net.Reason) [:0]const u8 {
    return switch (r) {
        .no_room => "No room with that code",
        .full => "That room is full",
        .bad_version => "Server runs a different game version",
        .bad_map => "Server does not know this map",
        .busy => "Server is busy, try again",
        .bad_login => "Wrong password for that name",
        .locked => "Too many tries, wait a few minutes",
        .bad_name => "Name needs 2 to 12 letters or digits",
        .bad_pass => "Password needs at least 6 characters",
        .no_login => "Sign in again",
        .private => "That is someone's ranked race",
        _ => "Server refused",
    };
}

fn art(which: Art, cx: f32, cy: f32, s: f32, a: f32) void {
    switch (which) {
        .icon => |i| theme.iconWeighted(i, cx, cy, @round(s), s * 0.07, theme.fade(kit.cream, a)),
        .digits => |text| {
            const size = s * 0.68 / theme.capRatio(theme.body);

            slant.italic(theme.body, text, cx - theme.measure(theme.body, text, size) / 2, cy, size, 0.2, theme.fade(kit.cream, a));
        },
    }
}

fn pageScale(v: View) f32 {
    return @min(v.w / 1600, v.h / 820);
}

fn pageHead(v: View, title: [:0]const u8, sub: [:0]const u8) bool {
    return pageHeadTint(v, title, sub, theme.mix(kit.cream, kit.muted, 0.5), false);
}

fn pageHeadTint(v: View, title: [:0]const u8, sub: [:0]const u8, tint: rl.Color, open: bool) bool {
    const c = frame.chrome();
    const e = theme.reveal(0);

    kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, 1);

    if (open) frame.openPage(c, 1) else frame.page(c, 1);

    const click = frame.back(c, e);

    frame.headingTint(c, c.titleX(), title, sub, c.card.x + c.card.width - c.titleX() - 40 * c.s, tint, e);

    return click;
}

const OnlineMode = homeview.Mode;

fn onlineOptions(mode: OnlineMode) []const Option {
    return if (mode == .racing) &race_options else &online_options;
}

fn onlineModes(mode: OnlineMode, focused: bool) ?OnlineMode {
    const c = frame.chrome();
    const s = c.s;
    const e = theme.reveal(0);
    const w = 152 * s;
    var chosen: ?OnlineMode = null;

    for (std.enums.values(OnlineMode), 0..) |option, i| {
        const label: [:0]const u8 = switch (option) {
            .combat => "Combat",
            .battle => "Battle",
            .racing => "Race",
            .jet => "Jets",
            .badminton => "Badminton",
            .drone => "Drones",
            .sword => "Sword",
        };
        const icon: theme.Icon = switch (option) {
            .combat => .crosshair,
            .battle => .shield,
            .racing => .car,
            .jet => .jet,
            .badminton => .target,
            .drone => .drone,
            .sword => .flame,
        };
        const extra = @max(0, frame.tabWidth(s, "Badminton", true) + 22 * s - w);
        var r = frame.headTab(c, std.enums.values(OnlineMode).len, i, w);
        if (i <= @backingInt(OnlineMode.badminton)) r.x -= @ceil(extra);
        if (option == .badminton) r.width += @ceil(extra);

        if (theme.press(theme.tag("onlinemode", i), r)) chosen = option;

        const active = mode == option;
        const shown = e.move(r);
        frame.tab(shown, s, label, .{ .icon = icon, .on = active, .hover = kit.hovering(r) }, e.a);
        if (active and focused) {
            frame.outline(frame.controlPath(shown, s, true), 2.5 * s, theme.fade(kit.cream, e.a));
        }
    }

    return chosen;
}

fn pageHints(v: View) void {
    if (!v.keyed()) return;

    const items: []const theme.Hint = if (theme.pad_live) &.{ .{ .key = "D-pad", .label = "Choose" }, .{ .key = "A", .label = "Select" }, .{ .key = "B", .label = "Back" } } else &.{ .{ .key = "Arrows", .label = "Choose" }, .{ .key = "Enter", .label = "Select" }, .{ .key = "Esc", .label = "Back" } };

    frame.footer(frame.chrome(), items, theme.reveal(4).a);
}

const match_shots = [_]Map{ .desert, .japan, .construction, .alpine, .forest, .neon };

fn onlineShots(mode: OnlineMode) []const Map {
    return switch (mode) {
        .combat => &.{ .forest, .desert },
        .battle => &.{ .battle_island, .battle_volcano },
        .racing => &.{ .forest_race, .neon_race, .desert_race },
        .drone => &.{ .islands, .construction },
        .jet => &.{ .airspace, .battle_island },
        .badminton => &.{ .islands, .japan },
        .sword => &.{ .japan, .forest },
    };
}

fn leanCard(r: rl.Rectangle, s: f32, lean: f32, chosen: bool, a: f32, shot: ?Map, hero: ?OnlineMode) bool {
    const path = frame.chamfer(frame.leaning(r, lean), @splat(12 * s));
    const inner = if (chosen) theme.mix(kit.navy, kit.flare, 0.14) else theme.mix(kit.navy, kit.cream, 0.045);

    slant.fill(path, .solid(theme.fade(inner, a)));
    var photo = false;
    if (shot) |m| {
        const h = r.height * 0.62;
        const shift = lean * 0.62;
        const mid = r.x + (r.width + lean - shift) / 2;
        const mask = frame.chamfer(.{
            frame.at(r.x + lean, r.y),                frame.at(r.x + r.width, r.y),
            frame.at(r.x + r.width - shift, r.y + h), frame.at(r.x + lean - shift, r.y + h),
        }, .{ 12 * s, 12 * s, 0, 0 });
        const area: rl.Rectangle = .{ .x = r.x + lean - shift, .y = r.y, .width = r.width - lean + shift, .height = h };
        if (hero) |mode| photo = homeview.modePhoto(mode, mask, area, 0, a);
        if (!photo) {
            if (mapselect.thumb(m)) |tex| {
                const tw: f32 = @floatFromInt(tex.width);
                const th: f32 = @floatFromInt(tex.height);
                const scale = @max(area.width / tw, h / th);
                const crop: rl.Rectangle = .{ .x = mid - tw * scale / 2, .y = r.y + (h - th * scale) / 2, .width = tw * scale, .height = th * scale };
                slant.textureConvex(mask, tex, crop, theme.fade(rl.WHITE, a));
                photo = true;
            }
        }
        slant.fillConvex(mask, .down(r.y, r.y + h, theme.fade(inner, if (chosen) 0 else 0.15 * a), theme.fade(inner, 0.35 * a)));
    }
    frame.outline(path, (if (chosen) @as(f32, 3.5) else 1.5) * s, theme.fade(if (chosen) kit.flare else kit.line, a));
    return photo;
}

const Grid = struct {
    u: f32,
    s: f32,

    fn of() Grid {
        const s = frame.chrome().s;

        return .{ .u = @max(1, @round(8 * s)), .s = s };
    }

    fn n(g: Grid, k: f32) f32 {
        return g.u * k;
    }
};

const gap_u: f32 = 3;
const lean_u: f32 = 2;
const pad_u: f32 = 2;
const head_u: f32 = 13;
const icon_u: f32 = 12;
const title_cap: f32 = 22;
const note_cap: f32 = 15;
const row_u: f32 = 9;

fn footU(v: View) f32 {
    return if (v.keyed()) 7 else 5;
}

fn rowHeight(g: Grid) f32 {
    return @max(g.n(row_u), @ceil(kit.reach(theme.view()) / g.u) * g.u);
}

const Row = struct {
    x: f32,
    y: f32,
    width: f32,
    height: f32,
    cw: f32,
    g: Grid,
};

fn notesWidth(g: Grid) f32 {
    var most: f32 = 0;

    inline for (.{ race_options, length_options, mode_options }) |set| {
        for (set) |o| most = @max(most, frame.width(theme.body, o.note, note_cap * g.s));
    }

    return most;
}

fn cardWidth(g: Grid, page: rl.Rectangle) f32 {
    const need = @ceil((notesWidth(g) + g.n(3 * pad_u)) / g.u / 3) * 3;
    const wide = @floor((page.width * 0.62 - g.n(2 * gap_u)) / 3 / g.u / 3) * 3;
    const tall = @floor(page.height * 0.5 * 0.75 / g.u / 3) * 3;

    return g.n(@min(@max(27, need), @min(wide, tall)));
}

fn cardRow(v: View, count: usize, extra: f32) Row {
    const g = Grid.of();
    const page = frame.chrome().card;
    const n: f32 = @floatFromInt(count);
    const top = page.y + g.n(head_u);
    const space = page.y + page.height - g.n(footU(v)) - top;
    const fit = (page.width - g.n(6) - (g.n(gap_u) - g.n(lean_u)) * (n - 1)) / n;
    const cw = @min(cardWidth(g, page), g.n(@floor(@min((space - extra) * 0.75, fit) / g.u / 3) * 3));
    const height = cw / 3 * 4;
    const width = cw * n + (g.n(gap_u) - g.n(lean_u)) * (n - 1);

    return .{ .x = @round(page.x + (page.width - width) / 2), .y = top + @floor((space - height - extra) / 2), .width = width, .height = height, .cw = cw, .g = g };
}

fn photoRow(v: View, count: usize, extra: f32) Row {
    var row = cardRow(v, count, extra);
    const g = row.g;
    const page = frame.chrome().card;
    const n: f32 = @floatFromInt(count);
    const gap = g.n(gap_u - lean_u);
    const fit = (page.width - g.n(6) - gap * (n - 1)) / n;
    const tall = page.height - g.n(head_u + footU(v) + 6) - extra;
    const width = @floor(@min(g.n(44), fit, tall * 0.75));
    const delta = width - row.cw;
    row.x -= @round(delta * n / 2);
    row.y -= @round(delta * 2 / 3);
    row.width += delta * n;
    row.cw = width;
    row.height = width * 4 / 3;
    return row;
}

fn cards(options: []const Option, sel: *usize, row: Row, shots: []const Map, hero: ?OnlineMode) bool {
    const g = row.g;
    const gap = g.n(gap_u) - g.n(lean_u);
    const cw = row.cw;
    var chosen = false;
    const room = cw - g.n(lean_u + 2 * pad_u);
    var note_size = note_cap * g.s;
    for (options) |option| {
        const width = frame.width(theme.body, option.note, note_cap * g.s);
        if (width > room) note_size = @min(note_size, note_cap * g.s * room / width);
    }

    for (options, 0..) |o, i| {
        const e = theme.reveal(1 + @as(f32, @floatFromInt(i)) * 0.5);
        const r = e.move(.{ .x = row.x + (cw + gap) * @as(f32, @floatFromInt(i)), .y = row.y, .width = cw, .height = row.height });
        const key = theme.tag("card", i + options.len * 8);
        const cx = r.x + r.width / 2;
        const lean = g.n(lean_u);
        const top = r.y + (r.height - g.n(20.4)) / 2;

        if (theme.pointer.moved and theme.pointer.over(r)) sel.* = i;

        if (theme.press(key, r)) {
            sel.* = i;
            chosen = true;
        }

        const photo = leanCard(r, g.s, lean, i == sel.*, e.a, if (i < shots.len) shots[i] else null, if (i == 0) hero else null);
        if (photo) {
            const side = @min(g.n(7), cw * 0.245);
            const mid = r.y + r.height * 0.62;
            const badge = frame.chamfer(frame.box(.{ .x = cx - side / 2, .y = mid - side / 2, .width = side, .height = side }), @splat(side * 0.16));
            slant.fillConvex(badge, .solid(theme.fade(kit.navy, e.a)));
            frame.outline(badge, 1.5 * g.s, theme.fade(if (i == sel.*) kit.flare else kit.line, e.a));
            art(o.art, cx, mid, side * 0.58, e.a);
        } else art(o.art, cx, top + g.n(6), g.n(icon_u), e.a);
        const title_y = if (photo) r.y + r.height * 0.785 else top + g.n(16);
        const note_y = if (photo) r.y + r.height * 0.89 else top + g.n(19.6);
        frame.centred(theme.body, o.name, cx, title_y, title_cap * g.s, room, theme.fade(kit.cream, e.a));
        frame.centred(theme.body, o.note, cx, note_y, note_size, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.5), e.a));
    }

    return chosen;
}

const SetupResult = enum { none, back, start, ranked };
const ranked_focus = 5;

var race_map: Map = .forest_race;
var setup_online = false;

const Class = @FieldType(shared.vehicle.Spec, "class");

var other_ride: usize = 3;

fn rosterCount(class: Class) usize {
    var n: usize = 0;

    for (shared.vehicle.specs) |spec| {
        if (spec.open and spec.class == class) n += 1;
    }

    return n;
}

fn rosterKind(class: Class, index: usize) usize {
    var seen: usize = 0;

    for (shared.vehicle.specs, 0..) |spec, kind| {
        if (!spec.open or spec.class != class) continue;
        if (seen == index) return kind;

        seen += 1;
    }

    return 0;
}

fn rosterIndex(kind: usize) usize {
    var seen: usize = 0;

    for (shared.vehicle.specs[0..kind]) |spec| {
        if (spec.open and spec.class == shared.vehicle.specs[kind].class) seen += 1;
    }

    return seen;
}

fn switchRide(ride: *usize, class: Class) void {
    if (shared.vehicle.specs[ride.*].class == class) return;

    const next = other_ride;

    other_ride = ride.*;
    ride.* = if (shared.vehicle.specs[next].class == class) next else rosterKind(class, 0);
}

const car_cols = 5;
const card_pad: f32 = 8;
const card_cap: f32 = 9;
const GarageScroll = struct {
    offset: f32 = 0,
    follow: bool = true,
    drag: ?f32 = null,
    drag_offset: f32 = 0,
    dragging: bool = false,
};

const Setup = struct {
    s: f32,
    g: Grid,
    card: rl.Rectangle,
    tabs: rl.Rectangle,
    thumb: rl.Rectangle,
    grid: rl.Rectangle,
    stage: rl.Rectangle,
    laps: rl.Rectangle,
    bots: rl.Rectangle,
    start: rl.Rectangle,
};

const setup_gap_u: f32 = 2;
const setup_side_u: f32 = 5;
const setup_tab_u: f32 = 7;

fn setupLayout(v: View) Setup {
    const c = frame.chrome();
    const g = Grid.of();
    const page = c.card;
    const keyed = v.keyed();
    const gap = g.n(setup_gap_u);
    const left = c.back.x;
    const right = c.right();
    const mid = c.middle();
    const tab_h = g.n(setup_tab_u);
    const top = mid + tab_h / 2 + frame.headGap();
    const bottom = page.y + page.height - g.n(if (keyed) 10 else 7);
    const action_h = rowHeight(g);
    const action_y = bottom - action_h;
    const inner = right - left;
    const stage_w = @floor(inner * 0.36 / g.u) * g.u;
    const grid_w = inner - gap - stage_w;
    const option_w = @floor((grid_w - gap) / 2);
    const grid_h = action_y - gap - top;
    var l: Setup = undefined;

    l.s = @min(page.width / 736, page.height / @as(f32, if (keyed) 498 else 468));
    l.g = g;
    l.card = page;
    l.thumb = .{ .x = right - g.n(14), .y = @round(mid - tab_h / 2), .width = g.n(14), .height = tab_h };
    l.tabs = .{ .x = l.thumb.x - gap - g.n(48), .y = l.thumb.y, .width = g.n(48), .height = tab_h };
    l.grid = .{ .x = left, .y = top, .width = grid_w, .height = grid_h };
    l.stage = .{ .x = right - stage_w, .y = top, .width = stage_w, .height = grid_h };
    l.laps = .{ .x = left, .y = action_y, .width = option_w, .height = action_h };
    l.bots = .{ .x = left + option_w + gap, .y = action_y, .width = grid_w - option_w - gap, .height = action_h };
    l.start = .{ .x = right - stage_w, .y = action_y, .width = stage_w, .height = action_h };

    return l;
}

fn garageRow(card: f32, gap: f32, rows: usize, room: f32) f32 {
    const count: f32 = @floatFromInt(rows);
    const least = @round(card * 0.62);
    const fitted = @floor((room - gap * (count - 1)) / count);

    if (fitted >= least) return @min(card, fitted);

    const shown = @max(1, @floor((room - least / 2) / (least + gap)));

    return @floor((room - gap * shown) / (shown + 0.5));
}

fn racePlate(r: rl.Rectangle, s: f32, inner: rl.Color, a: f32) void {
    frame.framed(r, 5 * s, s, theme.fade(theme.mix(kit.navy, kit.line, 0.75), a), theme.fade(inner, a));
}

fn racePicked(r: rl.Rectangle, s: f32, thick: f32, a: f32) void {
    frame.framed(r, 5 * s, thick * s, theme.fade(kit.flare, a), theme.fade(theme.mix(kit.slab, kit.flare, 0.07), a));
}

fn raceFace(r: rl.Rectangle, s: f32, focused: bool, a: f32) void {
    if (focused) return racePicked(r, s, 2, a);

    racePlate(r, s, if (kit.hovering(r)) kit.raised else kit.slab, a);
}

fn raceBike(cx: f32, cy: f32, w: f32, color: rl.Color) void {
    const k = w / 24;
    const x = cx - 12 * k;
    const y = cy - 12 * k;
    const thick = 2.1 * k;
    const lines = [_][4]f32{
        .{ 19.2, 15.5, 15.2, 7 },
        .{ 13.6, 7, 17, 7 },
        .{ 4.8, 15.5, 10, 13 },
    };

    for ([_]f32{ 4.8, 19.2 }) |wheel| rl.DrawRing(.{ .x = x + wheel * k, .y = y + 15.5 * k }, 2.6 * k, 4.6 * k, 0, 360, 24, color);

    frame.shape(&.{ frame.at(x + 3.5 * k, y + 8.6 * k), frame.at(x + 8 * k, y + 10 * k), frame.at(x + 11 * k, y + 8.6 * k), frame.at(x + 15.4 * k, y + 8.8 * k), frame.at(x + 16.4 * k, y + 11.6 * k), frame.at(x + 13.6 * k, y + 15.8 * k), frame.at(x + 9.4 * k, y + 15.8 * k), frame.at(x + 7.6 * k, y + 12 * k) }, color);

    for (lines) |p| rl.DrawLineEx(.{ .x = x + p[0] * k, .y = y + p[1] * k }, .{ .x = x + p[2] * k, .y = y + p[3] * k }, thick, color);
}

fn raceTabs(l: Setup, active: usize, focused: bool, a: f32) ?usize {
    const s = l.s;
    const names = [_][:0]const u8{ "Cars", "Bikes" };
    var chosen: ?usize = null;

    racePlate(l.tabs, s, kit.slab, a);

    for (names, 0..) |name, i| {
        const r = kit.tabRect(l.tabs, i, names.len, .across);
        const on = i == active;
        const color = theme.fade(if (on or kit.hovering(r)) kit.cream else kit.muted, a);

        if (theme.press(theme.tag("raceclass", i), kit.hit(r))) chosen = i;

        if (on) racePicked(r, s, if (focused) 2 else 1.3, a);

        const icon_w = l.g.n(4);
        const between = l.g.n(1);
        const word = frame.width(theme.bold, name, 11.5 * s);
        const x = r.x + (r.width - icon_w - between - word) / 2;
        const cy = r.y + r.height / 2;

        if (i == 0) theme.icon(.car, x + icon_w / 2, cy, icon_w, color) else raceBike(x + icon_w / 2, cy, icon_w, color);

        frame.text(theme.bold, name, x + icon_w + between, cy, 11.5 * s, word + s, color);
    }

    return chosen;
}

fn raceStepper(key: u32, r: rl.Rectangle, g: Grid, s: f32, label: [:0]const u8, value: [:0]const u8, focused: bool, a: f32) i32 {
    const cut = @round(r.width * 0.3);
    const less: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = cut, .height = r.height };
    const more: rl.Rectangle = .{ .x = r.x + cut, .y = r.y, .width = r.width - cut, .height = r.height };
    const reach = kit.hit(r);
    const down = theme.press(key, .{ .x = less.x, .y = reach.y, .width = less.width, .height = reach.height });
    const up = theme.press(key +% 8, .{ .x = more.x, .y = reach.y, .width = more.width, .height = reach.height });
    const cy = r.y + r.height / 2;
    const cream = theme.fade(kit.cream, a);

    raceFace(r, s, focused, a);
    theme.iconWeighted(.back, r.x + g.n(4), cy, g.n(3), 2.4 * s, theme.fade(if (kit.hovering(less)) kit.flare else kit.cream, a));
    theme.iconWeighted(.chevron, r.x + r.width - g.n(4), cy, g.n(3), 2.4 * s, theme.fade(if (kit.hovering(.{ .x = r.x + r.width - cut, .y = r.y, .width = cut, .height = r.height })) kit.flare else kit.cream, a));

    const cap = 12 * s;
    const between = g.n(2);
    const first = frame.width(theme.bold, label, cap);
    const second = frame.width(theme.bold, value, cap);
    const x = r.x + (r.width - first - between - second) / 2;

    frame.text(theme.bold, label, x, cy, cap, first + s, cream);
    frame.text(theme.bold, value, x + first + between, cy, cap, second + s, cream);

    return if (up) 1 else if (down) -1 else 0;
}

fn rankedStart(r: rl.Rectangle, k: f32, focused: bool, e: theme.Reveal) bool {
    const shown = e.move(r);
    const s = 0.66 * k;

    frame.button(shown, s, "Ranked race", .{ .icon = .trophy, .cap = 21, .hover = kit.hovering(shown) }, e.a);

    if (focused) frame.outline(frame.chamfer(frame.box(shown), @splat(8 * s)), 2.6 * k, theme.fade(kit.flare, e.a));

    return theme.press(theme.tag("racestart", 1), kit.hit(shown));
}

fn raceStart(l: Setup, focused: bool, e: theme.Reveal) bool {
    const r = e.move(l.start);
    const click = theme.press(theme.tag("racestart", 0), kit.hit(r));
    const s = 0.66 * l.s;

    frame.button(r, s, if (setup_online) "Create room" else "Start race", .{ .icon = .play, .edge = kit.flare, .face = kit.flare, .ink = kit.dusk, .cap = 21, .hover = kit.hovering(r) }, e.a);

    if (focused) frame.outline(frame.chamfer(frame.box(r), @splat(8 * s)), 2.6 * l.s, theme.fade(kit.flare, e.a));

    return click;
}

fn raceCard(r: rl.Rectangle, s: f32, kind: usize, chosen: bool, focused: bool, a: f32) void {
    if (chosen) racePicked(r, s, if (focused) 1.6 else 1.3, a) else racePlate(r, s, if (kit.hovering(r)) kit.raised else kit.slab, a);

    const pad = @round(card_pad * s);
    const cap = @round(card_cap * s);
    const shot: rl.Rectangle = .{ .x = r.x + pad, .y = r.y + pad, .width = r.width - 2 * pad, .height = r.height - 2 * pad - cap - @round(6 * s) };

    garage.picture(kind, shot, a);
    frame.centred(theme.body, shared.vehicle.specs[kind].name, r.x + r.width / 2, r.y + r.height - pad - cap / 2, cap, r.width - 2 * pad, theme.fade(kit.cream, a));
}

fn racePreviewArea(l: Setup) rl.Rectangle {
    const r = l.stage;
    const g = l.g;

    return .{ .x = r.x + g.n(1), .y = r.y + g.n(7), .width = r.width - g.n(2), .height = r.height - g.n(14) };
}

fn raceStage(l: Setup, ride: usize, laps: u8, turn: f32, ranked: bool) void {
    const s = l.s;
    const g = l.g;
    const r = l.stage;
    const e = theme.reveal(1);
    const a = e.a;
    const right = r.x + r.width;
    const bottom = r.y + r.height;
    const pad = g.n(2);
    const sheen = theme.fade(kit.cream, 0.03 * a);

    frame.framed(r, 9 * s, s, theme.fade(theme.mix(kit.navy, kit.line, 0.75), a), theme.fade(theme.mix(kit.navy, kit.cream, 0.05), a));
    frame.shape(&.{ frame.at(r.x + s, r.y + 10 * s), frame.at(r.x + 10 * s, r.y + s), frame.at(r.x + 62 * s, r.y + s), frame.at(r.x + s, r.y + 62 * s) }, sheen);
    frame.shape(&.{ frame.at(right - s, bottom - 62 * s), frame.at(right - s, bottom - 10 * s), frame.at(right - 10 * s, bottom - s), frame.at(right - 62 * s, bottom - s) }, sheen);
    garage.preview(ride, racePreviewArea(l), rl.GetFrameTime(), turn, theme.reveal(1.5).a);

    const hot = theme.fade(kit.flare, a);
    frame.slash(right - pad - 33 * s, r.y + pad, 13 * s, 18 * s, -21 * s, hot);
    frame.slash(right - pad - 13 * s, r.y + pad, 13 * s, 18 * s, -20 * s, hot);

    const setup = &shared.vehicle.race_setups[ride];
    const name_cap = 16 * s;
    const speed_cap = 11 * s;
    const kmh: u32 = @intFromFloat(@round(setup.top * 3.6));
    var buf: [16]u8 = undefined;
    const speed = std.fmt.bufPrintSentinel(&buf, "{d} km/h", .{kmh}, 0) catch "";
    const speed_w = frame.width(theme.bold, speed, speed_cap);
    const y = bottom - pad - name_cap / 2;

    frame.text(theme.bold, setup.style, r.x + pad, bottom - pad - name_cap - 11 * s, 9 * s, r.width - 2 * pad, hot);
    frame.text(theme.body, setup.name, r.x + pad, y, name_cap, r.width - 3 * pad - speed_w, theme.fade(kit.cream, a));
    frame.text(theme.bold, speed, right - pad - speed_w, y, speed_cap, speed_w + s, theme.fade(kit.cream, a));

    if (ranked) {
        const room = r.width - 2 * pad - 40 * s;

        frame.text(theme.bold, "Ranked race: 3 laps, alone", r.x + pad, r.y + pad + g.n(1), 9 * s, room, theme.fade(kit.cream, a));
        frame.text(theme.body, "Your best time goes on the leaderboard", r.x + pad, r.y + pad + g.n(4), 8.5 * s, room, theme.fade(kit.muted, a));
    }

    if (!records.kept(race_map)) return;

    var lap_time: [32]u8 = undefined;
    var run_time: [32]u8 = undefined;
    var run_label: [32]u8 = undefined;
    const rows = [_][2][:0]const u8{
        .{ "Best lap", hud.raceTime(&lap_time, records.lap(@intCast(ride))) },
        .{ std.fmt.bufPrintSentinel(&run_label, "Best {d} lap race", .{laps}, 0) catch "", hud.raceTime(&run_time, records.time(@intCast(ride), laps)) },
    };
    const label_w = @max(frame.width(theme.body, rows[0][0], 8.5 * s), frame.width(theme.body, rows[1][0], 8.5 * s));

    for (rows, 0..) |row, i| {
        const cy = r.y + pad + g.n(1.5) + g.n(3) * @as(f32, @floatFromInt(i));

        frame.text(theme.body, row[0], r.x + pad, cy, 8.5 * s, label_w + s, theme.fade(kit.muted, a));
        frame.text(theme.bold, row[1], r.x + pad + label_w + g.n(1), cy, 8.5 * s, r.width - label_w - g.n(12), theme.fade(kit.cream, a));
    }
}

fn raceSetup(v: View, in: Input, focus: *usize, ride: *usize, laps: *usize, difficulty: *usize, scroll: *GarageScroll) SetupResult {
    const lap_values = [_]u8{ 1, 3, 5 };
    const difficulty_names: []const [:0]const u8 = if (setup_online) &.{ "Off", "Easy", "Normal", "Hard" } else &.{ "Easy", "Normal", "Hard" };
    const pad = @import("pads.zig").find();
    const previous = ride.*;
    var swap = rl.IsKeyPressed(rl.KEY_Q) or rl.IsKeyPressed(rl.KEY_E);

    if (pad) |id| swap = swap or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1);

    if (focus.* == 4) {
        if (in.dx != 0) switchRide(ride, if (in.dx > 0) .bike else .car);
        if (in.dy > 0) focus.* = 0;
    } else if (focus.* == 0) {
        const total: i32 = @intCast(rosterCount(shared.vehicle.specs[ride.*].class));
        var at: i32 = @intCast(rosterIndex(ride.*));

        if (in.dx != 0) at = @mod(at + in.dx, total);

        if (in.dy < 0) {
            if (at >= car_cols) at -= car_cols else focus.* = 4;
        }

        if (in.dy > 0) {
            if (at + car_cols < total) {
                at += car_cols;
            } else if (@divTrunc(at, car_cols) < @divTrunc(total - 1, car_cols)) {
                at = total - 1;
            } else {
                focus.* = 3;
            }
        }

        ride.* = rosterKind(shared.vehicle.specs[ride.*].class, @intCast(at));
    } else {
        const order: []const usize = if (setup_online or shared.vehicle.specs[ride.*].class != .car) &.{ 1, 2, 3 } else &.{ 1, 2, ranked_focus, 3 };
        const at: i32 = @intCast(std.mem.indexOfScalar(usize, order, focus.*) orelse order.len - 1);

        if (in.dx != 0) focus.* = order[@intCast(std.math.clamp(at + in.dx, 0, @as(i32, @intCast(order.len - 1))))];
        if (in.dy < 0) focus.* = 0;
    }

    if (swap) switchRide(ride, if (shared.vehicle.specs[ride.*].class == .car) .bike else .car);

    var start = false;
    var ranked = false;

    if (in.ok) {
        switch (focus.*) {
            0 => focus.* = 3,
            1 => laps.* = (laps.* + 1) % lap_values.len,
            2 => difficulty.* = (difficulty.* + 1) % difficulty_names.len,
            4 => focus.* = 0,
            ranked_focus => ranked = true,
            else => start = true,
        }
    }

    const route: [:0]const u8 = if (shared.maps.get(race_map)) |d| d.name else "";
    var l = setupLayout(v);
    const s = l.s;
    const head = theme.reveal(0);
    const screen = theme.screenView();

    const c = frame.chrome();

    kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);
    frame.openPage(c, 1);

    if (frame.back(c, head) or in.back) return .back;

    routePreview(l, race_map);

    const classes = [_]Class{ .car, .bike };
    const active: usize = if (shared.vehicle.specs[ride.*].class == .car) 0 else 1;

    if (raceTabs(l, active, focus.* == 4, theme.reveal(0.5).a)) |i| {
        switchRide(ride, classes[i]);
        focus.* = 0;
    }

    const class = shared.vehicle.specs[ride.*].class;
    const cars = skinpicker.eligible(ride.*);
    const gap = @round(l.g.n(setup_gap_u));
    const title: [:0]const u8 = if (setup_online) "RACE ROOM" else "RACE SETUP";
    const end = l.tabs.x - gap;
    const free = end - c.titleX() - frame.width(theme.heavy, title, 31 * c.s) - gap;
    const width = if (cars) @min(422 * c.s, free) else 0;
    frame.heading(c, c.titleX(), title, route, end - width - c.titleX() - gap, head);
    if (cars) {
        const box: rl.Rectangle = .{ .x = end - width, .y = l.tabs.y, .width = width, .height = l.tabs.height };
        skinpicker.bar(box, c.s, in.shift or rl.IsKeyPressed(rl.KEY_C), head.a);
    }
    const card = @floor((l.grid.width - gap * (car_cols - 1)) / car_cols);
    const rows = (rosterCount(class) + car_cols - 1) / car_cols;
    const tall = garageRow(card, gap, rows, l.grid.height);
    const step = (l.grid.width + gap) / car_cols;
    const drop = tall + gap;
    const height = drop * @as(f32, @floatFromInt(rows)) - gap;
    const limit = @max(0, height - l.grid.height);
    const pointer = theme.pointer;
    const inside = pointer.over(l.grid);

    const rankable = !setup_online and class == .car;
    var ranked_r = l.start;

    if (rankable) {
        ranked_r.width = @floor((l.start.width - gap) / 2);
        l.start.x += ranked_r.width + gap;
        l.start.width -= ranked_r.width + gap;
    } else if (focus.* == ranked_focus) focus.* = 3;

    if (class != shared.vehicle.specs[previous].class) scroll.* = .{};

    if (scroll.follow or previous != ride.* or in.dx != 0 or in.dy != 0) {
        const y = drop * @as(f32, @floatFromInt(rosterIndex(ride.*) / car_cols));
        scroll.offset = @max(@min(scroll.offset, y), y + tall - l.grid.height);
        scroll.follow = false;
    }

    if (limit > 0) {
        if (inside) scroll.offset -= rl.GetMouseWheelMove() * drop * 0.65;

        if (pointer.pressed and inside) {
            scroll.drag = pointer.at.y;
            scroll.drag_offset = scroll.offset;
            scroll.dragging = false;
        }

        if (scroll.drag) |from| {
            const moved = pointer.at.y - from;
            scroll.dragging = scroll.dragging or @abs(moved) > 5 * s;

            if (scroll.dragging) {
                theme.disarm();
                scroll.offset = scroll.drag_offset - moved;
            }

            if (!pointer.down) scroll.drag = null;
        }
    }
    scroll.offset = std.math.clamp(scroll.offset, 0, limit);

    garage.frame(ride.*, @min(rl.GetFrameTime(), 0.05));

    if (limit > 0) rl.BeginScissorMode(@intFromFloat(l.grid.x), @intFromFloat(l.grid.y), @intFromFloat(l.grid.width), @intFromFloat(l.grid.height));

    for (0..rosterCount(class)) |i| {
        const row = i / car_cols;
        const col: f32 = @floatFromInt(i % car_cols);
        const x = @round(l.grid.x + step * col);
        const w = @round(l.grid.x + step * (col + 1)) - gap - x;
        const y = @round(l.grid.y + drop * @as(f32, @floatFromInt(row)) - scroll.offset);
        const kind = rosterKind(class, i);
        const e = theme.reveal(0.5 + @as(f32, @floatFromInt(row + i % car_cols)) * 0.3);
        const f = e.move(.{ .x = x, .y = y, .width = w, .height = tall });

        if (limit > 0 and (f.y >= l.grid.y + l.grid.height or f.y + f.height <= l.grid.y)) continue;

        const click = inside and !scroll.dragging and theme.press(theme.tag("racecar", kind), f);

        raceCard(f, s, kind, kind == ride.*, focus.* == 0, e.a);

        if (click) {
            ride.* = kind;
            focus.* = 0;
        }
    }

    if (limit > 0) {
        rl.EndScissorMode();

        const bar_h = l.grid.height * l.grid.height / height;
        const bar_y = l.grid.y + (l.grid.height - bar_h) * scroll.offset / limit;
        const w = @max(2, @round(2 * s));
        const x = l.grid.x + l.grid.width + @round((gap - w) / 2);

        kit.fill(.{ .x = x, .y = l.grid.y, .width = w, .height = l.grid.height }, kit.line, 0.6);
        kit.fill(.{ .x = x, .y = bar_y, .width = w, .height = bar_h }, kit.muted, 0.7);
    }
    if (!pointer.down) scroll.dragging = false;

    var turn: f32 = 0;

    if (pad) |id| {
        const axis = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_RIGHT_X);

        if (@abs(axis) > 0.2) turn = axis;
    }

    raceStage(l, ride.*, lap_values[laps.*], turn, rankable);

    var lap_buf: [8]u8 = undefined;
    const lap_text = std.fmt.bufPrintSentinel(&lap_buf, "{d}", .{lap_values[laps.*]}, 0) catch "";
    const le = theme.reveal(2.5);
    const lap_step = raceStepper(theme.tag("raceopt", 0), le.move(l.laps), l.g, s, "Laps", lap_text, focus.* == 1, le.a);
    const de = theme.reveal(3);
    const diff_step = raceStepper(theme.tag("raceopt", 1), de.move(l.bots), l.g, s, "Bots", difficulty_names[difficulty.*], focus.* == 2, de.a);
    const go = raceStart(l, focus.* == 3, theme.reveal(3.5));

    if (rankable and rankedStart(ranked_r, s, focus.* == ranked_focus, theme.reveal(3.5))) ranked = true;

    if (lap_step != 0) {
        laps.* = @intCast(@mod(@as(i32, @intCast(laps.*)) + lap_step, @as(i32, lap_values.len)));
        focus.* = 1;
    }

    if (diff_step != 0) {
        difficulty.* = @intCast(@mod(@as(i32, @intCast(difficulty.*)) + diff_step, @as(i32, @intCast(difficulty_names.len))));
        focus.* = 2;
    }

    if (v.keyed()) {
        const keys = [_]theme.Hint{ .{ .key = "Arrows", .label = "Choose" }, .{ .key = "Q / E", .label = "Cars or bikes" }, .{ .key = "Enter", .label = "Select" }, .{ .key = "Esc", .label = "Back" }, .{ .key = "C", .label = "Car skin" } };
        const buttons = [_]theme.Hint{ .{ .key = "D-pad", .label = "Choose" }, .{ .key = "LB / RB", .label = "Cars or bikes" }, .{ .key = "A", .label = "Select" }, .{ .key = "B", .label = "Back" }, .{ .key = "Y", .label = "Car skin" } };
        const help = if (theme.pad_live) &buttons else &keys;

        frame.footer(c, help[0..if (cars) help.len else help.len - 1], theme.reveal(4).a);
    }

    if (ranked and rankable) {
        race.config.player_car = @intCast(ride.*);

        return .ranked;
    }

    if (start or go) {
        race.config.player_car = @intCast(ride.*);
        race.config.laps = lap_values[laps.*];

        if (setup_online) {
            const level: u8 = @intCast(@max(1, difficulty.*) - 1);
            const rules: shared.raceroom.Rules = .{ .laps = lap_values[laps.*], .bike = shared.vehicle.specs[ride.*].class == .bike, .level = @fromBackingInt(@intCast(level)), .bots = difficulty.* != 0 };

            net.race_rules = rules.encode();
            net.race_want = true;

            return .start;
        }

        race.config.difficulty = @fromBackingInt(@intCast(difficulty.*));

        return .start;
    }

    return .none;
}

fn routePreview(l: Setup, map: Map) void {
    if (mapselect.thumb(map) == null) return;

    mapselect.photo(map, l.thumb, @splat(5 * l.s), true, theme.reveal(1).a);
}

fn sniperRow(r: rl.Rectangle, g: Grid, focused: bool, knob: f32, a: f32) bool {
    const s = g.s;
    const x = r.x + g.n(3);
    const right = r.x + r.width - g.n(3);
    const mid = r.y + r.height / 2;
    const inner = if (focused) theme.mix(kit.navy, kit.flare, 0.14) else theme.mix(kit.navy, kit.cream, if (kit.hovering(r)) 0.08 else 0.045);

    frame.framed(r, g.u, (if (focused) @as(f32, 3.5) else 1.5) * s, theme.fade(if (focused) kit.flare else kit.line, a), theme.fade(inner, a));
    frame.text(theme.bold, "Sniper only", x, mid, 20 * s, right - x - 90 * s, theme.fade(kit.cream, a));
    sart.toggle(right, mid, knob, s, a);

    return theme.press(theme.tag("sniperonly", 0), r);
}

fn botsRow(r: rl.Rectangle, g: Grid, focused: bool, drag: *bool, count: u8, a: f32) u8 {
    const s = g.s;
    const x = r.x + g.n(3);
    const right = r.x + r.width - g.n(3);
    const mid = r.y + r.height / 2;
    const value_w = @ceil((frame.width(theme.bold, "Off", 20 * s) + g.n(2)) / g.u) * g.u;
    const track_w = @floor(r.width * 0.55 / g.u) * g.u;
    const h = @round(8 * s);
    const track: rl.Rectangle = .{ .x = right - value_w - track_w, .y = @round(mid - h / 2), .width = track_w, .height = h };
    const reach: rl.Rectangle = .{ .x = track.x - g.n(2), .y = r.y, .width = track.width + g.n(4), .height = r.height };
    const most: f32 = @floatFromInt(net_shared.max_room_bots);
    var next = count;

    if (theme.pointer.pressed and theme.pointer.over(reach)) drag.* = true;

    if (!theme.pointer.down) drag.* = false;

    if (drag.*) {
        const f = std.math.clamp((theme.pointer.at.x - track.x) / track.width, 0, 1);

        next = @intFromFloat(@round(f * most));
    }

    const inner = if (focused) theme.mix(kit.navy, kit.flare, 0.14) else theme.mix(kit.navy, kit.cream, if (kit.hovering(r)) 0.08 else 0.045);

    frame.framed(r, g.u, (if (focused) @as(f32, 3.5) else 1.5) * s, theme.fade(if (focused) kit.flare else kit.line, a), theme.fade(inner, a));

    var buf: [8]u8 = undefined;
    const text: [:0]const u8 = if (next == 0) "Off" else std.fmt.bufPrintSentinel(&buf, "{d}", .{next}, 0) catch "";

    frame.text(theme.bold, "Bots", x, mid, 20 * s, reach.x - x, theme.fade(kit.cream, a));
    sart.slider(track, @as(f32, @floatFromInt(next)) / most, drag.*, s, a);
    frame.text(theme.bold, text, right - frame.width(theme.bold, text, 20 * s), mid, 20 * s, value_w, theme.fade(kit.cream, a));

    return next;
}

fn typeHints(v: View, keys: []const theme.Hint, pad_keys: []const theme.Hint) void {
    if (!v.keyed()) return;

    frame.footer(frame.chrome(), if (theme.pad_live) pad_keys else keys, theme.reveal(4).a);
}

const KeyLook = struct {
    primary: bool = false,
    focused: bool = false,
    off: bool = false,
    lit: bool = false,
    hover: bool = false,
};

fn keyFace(r: rl.Rectangle, s: f32, label: [:0]const u8, cap: f32, o: KeyLook, a: f32) void {
    const dark = theme.mix(kit.navy, kit.cream, if (o.hover) 0.17 else if (o.focused) 0.13 else 0.07);
    const hot = if (o.off) theme.mix(kit.navy, kit.flare, 0.4) else theme.mix(kit.flare, kit.cream, if (o.hover) 0.12 else 0);
    const inner = if (o.lit) kit.cream else if (o.primary) hot else dark;
    const ink = if (o.lit or (o.primary and !o.off)) kit.dusk else if (o.off) theme.mix(kit.flare, kit.cream, 0.5) else kit.cream;
    const path = frame.chamfer(frame.box(r), @splat(9 * s));

    slant.fill(path, .solid(theme.fade(inner, a)));

    if (o.focused) frame.outline(path, 3 * s, theme.fade(kit.cream, a));

    frame.centred(theme.bold, label, r.x + r.width / 2, r.y + r.height / 2, cap, r.width - 10 * s, theme.fade(ink, a));
}

fn drawField(f: rl.Rectangle, g: Grid, a: f32, focused: bool, hint: [:0]const u8, text: [:0]const u8, secret: bool, cap_text: [:0]const u8, trail: f32) void {
    const s = g.s;
    const mid = f.y + f.height / 2;
    const tx = f.x + g.n(3);
    const right = f.x + f.width - g.n(3) - trail;
    const count_w = if (focused) frame.width(theme.body, cap_text, 14 * s) else 0;
    const room = right - tx - (if (focused) count_w + g.n(2) else 0);
    const quiet = theme.mix(kit.cream, kit.muted, 0.75);

    frame.framed(f, 11 * s, (if (focused) @as(f32, 3) else 1.5) * s, theme.fade(if (focused) kit.cream else kit.line, a), theme.fade(theme.mix(kit.navy, kit.cream, 0.045), a));

    var end = tx;

    if (secret) {
        const d = g.n(1);
        const step = d + g.n(1);
        const fits: usize = @intFromFloat(@max(0, (room - 8 * s) / step));
        const shown = @min(text.len, @min(14, fits));

        for (0..shown) |i| theme.dot(tx + @as(f32, @floatFromInt(i)) * step + d / 2, mid, d / 2, theme.fade(kit.cream, a));

        if (shown > 0) end = tx + @as(f32, @floatFromInt(shown)) * step - g.n(1);
    } else if (text.len > 0) {
        frame.text(theme.bold, text, tx, mid, 20 * s, room - 8 * s, theme.fade(kit.cream, a));
        end = tx + @min(room - 8 * s, frame.width(theme.bold, text, 20 * s));
    }

    const caret_w = @max(2, @round(3 * s));
    const caret_h = @round(30 * s);

    if (text.len == 0) {
        const from = if (focused) tx + caret_w + 7 * s else tx;

        frame.text(theme.body, hint, from, mid, 18 * s, right - from - count_w - 10 * s, theme.fade(quiet, a));
    }

    if (focused and @mod(rl.GetTime(), 1.0) < 0.55) kit.fill(.{ .x = if (text.len == 0) tx else end + 5 * s, .y = mid - caret_h / 2, .width = caret_w, .height = caret_h }, kit.cream, a);

    if (focused) frame.text(theme.body, cap_text, right - count_w, mid, 14 * s, count_w + s, theme.fade(quiet, a));
}

var pass_draw: [40]u8 = undefined;
var count_draw: [16]u8 = undefined;
var pass_draw_count: [8]u8 = undefined;

fn nameScreen(v: View, entry: *NameEntry, back: *bool, err: ?[:0]const u8) ?usize {
    const compact = v.cramped();
    const s = pageScale(v);
    const c = frame.chrome();
    const g = Grid.of();
    const page = c.card;
    const gap = g.n(2);
    const rows: f32 = key_rows.len + 1;
    const field_h = if (compact) g.n(7) else rowHeight(g);
    const note: [:0]const u8 = err orelse (if (compact) "" else "A new name creates your account");
    const note_h: f32 = if (compact and note.len > 0) g.n(3) else 0;
    const below = if (compact) @round(c.middle() + field_h / 2 + gap) else page.y + g.n(head_u);
    const keys_top = if (compact) below + note_h else below + field_h + gap;
    const bottom = page.y + page.height - g.n(if (v.keyed()) 10 else 7);
    const fit_h = (bottom - keys_top - gap * (rows - 1)) / rows;
    const kh = @floor(@min(@max(g.n(9), kit.reach(v)), fit_h) / g.u) * g.u;
    const spare = bottom - keys_top - kh * rows - gap * (rows - 1);
    const lift = if (compact) 0 else @floor(spare / 2 / g.u) * g.u;
    const top = keys_top + lift;
    const inner = if (compact) c.right() - c.back.x else page.width - g.n(2 * setup_side_u);
    const widest = @floor((inner - gap * (key_cols - 1)) / key_cols);
    const kw = if (compact) widest else @min(@floor(kh * 1.35 / g.u) * g.u, widest);
    const span = kw * key_cols + gap * (key_cols - 1);
    const kx = @round(page.x + (page.width - span) / 2);
    const intro = theme.reveal(0);
    var press: ?usize = null;

    const tint = if (err != null) theme.mix(kit.red, kit.cream, 0.35) else theme.mix(kit.cream, kit.muted, 0.5);

    back.* = pageHeadTint(v, "ACCOUNT", if (compact) "" else note, tint, compact);

    const field_x = if (compact) @round(frame.title(c.titleX(), c.middle(), c.s, "ACCOUNT", 0) + gap) else kx;

    if (note.len > 0 and compact) frame.text(theme.body, note, field_x + g.n(1), below + note_h / 2 - gap / 2, 16 * s, c.right() - field_x, theme.fade(tint, intro.a));

    const field_w = if (compact) c.right() - field_x else span;
    const field: rl.Rectangle = .{ .x = field_x, .y = if (compact) @round(c.middle() - field_h / 2) else below + lift, .width = field_w, .height = field_h };
    const e = theme.reveal(1);
    const f = e.move(field);
    const name_w = @floor((f.width - gap) * 0.5);
    const name_box: rl.Rectangle = .{ .x = f.x, .y = f.y, .width = name_w, .height = f.height };
    const pass_box: rl.Rectangle = .{ .x = f.x + name_w + gap, .y = f.y, .width = f.width - name_w - gap, .height = f.height };
    const shown = std.fmt.bufPrintSentinel(&name_draw, "{s}", .{entry.text[0..entry.len]}, 0) catch "";
    const hidden = std.fmt.bufPrintSentinel(&pass_draw, "{s}", .{entry.pass[0..entry.pass_len]}, 0) catch "";
    const name_count = std.fmt.bufPrintSentinel(&count_draw, "{d} / {d}", .{ entry.len, entry.text.len }, 0) catch "";
    const pass_count = std.fmt.bufPrintSentinel(&pass_draw_count, "{d}+", .{shared.login.pass_min}, 0) catch "";

    const eye_size = g.n(4);
    const eye_x = pass_box.x + pass_box.width - g.n(3) - eye_size / 2;
    const eye_y = pass_box.y + pass_box.height / 2;
    const eye_side = @max(kit.reach(v), eye_size + g.n(2));
    const eye_hit: rl.Rectangle = .{ .x = eye_x - eye_side / 2, .y = @min(eye_y - eye_side / 2, top - eye_side), .width = eye_side, .height = eye_side };

    if (theme.pointer.pressed and theme.settled()) {
        if (theme.pointer.over(eye_hit)) {
            entry.reveal = !entry.reveal;
        } else if (theme.pointer.over(name_box) and entry.field != 0) {
            entry.select(0);
        } else if (theme.pointer.over(pass_box) and entry.field != 1) {
            entry.select(1);
        }
    }

    drawField(name_box, g, e.a, entry.field == 0, "Name", shown, false, name_count, 0);
    drawField(pass_box, g, e.a, entry.field == 1, "Password", hidden, !entry.reveal, pass_count, eye_size + g.n(2));
    theme.iconWeighted(if (entry.reveal) .eye_off else .eye, eye_x, eye_y, eye_size, 2.8 * g.s, theme.fade(if (kit.hovering(eye_hit)) kit.cream else kit.muted, e.a));

    for (keyboard, 0..) |k, i| {
        const in = theme.reveal(1.4 + @as(f32, @floatFromInt(k.row)) * 0.5 + @as(f32, @floatFromInt(k.col)) * 0.06);
        const r: rl.Rectangle = .{
            .x = kx + (kw + gap) * @as(f32, @floatFromInt(k.col)),
            .y = top + (kh + gap) * @as(f32, @floatFromInt(k.row)),
            .width = kw * @as(f32, @floatFromInt(k.span)) + gap * @as(f32, @floatFromInt(k.span - 1)),
            .height = kh,
        };

        const touch_box = theme.grow(r, gap / 2);

        if (theme.pointer.over(touch_box)) {
            if (entry.age > 0.3 and theme.pointer.moved) entry.focus = i;

            if (theme.pointer.pressed and theme.settled()) {
                entry.focus = i;
                press = i;
            }
        }

        var one = [2:0]u8{ k.label[0], 0 };
        const label: [:0]const u8 = if (k.action != .char) k.label else if (entry.upper or !std.ascii.isAlphabetic(k.label[0])) k.label else blk: {
            one[0] = std.ascii.toLower(k.label[0]);

            break :blk one[0..1 :0];
        };
        const is_done = k.action == .done;
        const off = is_done and !entry.ready();
        const cap = kh * @as(f32, if (k.action == .char) 0.3 else 0.25);

        keyFace(in.move(r), s, label, cap, .{ .primary = is_done, .focused = i == entry.focus and v.keyed(), .off = off, .lit = k.action == .shift and entry.upper, .hover = !off and kit.hovering(touch_box) }, in.a);
    }

    const peek: [:0]const u8 = if (entry.reveal) "Hide password" else "Show password";

    typeHints(v, &.{ .{ .key = "Enter", .label = "Done" }, .{ .key = "F2", .label = peek }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = "Type" }, .{ .key = "X", .label = "Delete" }, .{ .key = "Y", .label = "Shift" }, .{ .key = "RB", .label = peek }, .{ .key = "Start", .label = "Done" }, .{ .key = "B", .label = "Back" } });

    return press;
}

fn joinScreen(v: View, digits: [3]u8, typed: usize, focus: *usize, err: ?[:0]const u8, back: *bool) ?usize {
    const g = Grid.of();
    const s = g.s;
    const page = frame.chrome().card;
    const beside = v.cramped() or page.width > page.height * 1.6;
    const gap = g.u;
    const mid_x = page.x + page.width / 2;
    const top = page.y + g.n(head_u);
    const space = page.y + page.height - g.n(footU(v)) - top;
    const space_u = @floor(space / g.u);
    const fit_u = if (beside) (space_u - 3) / 4 else (space_u - 3 * gap_u - 4 - 3) / 5;
    const key_u = @max(@ceil(kit.reach(v) / g.u), @min(12, @floor(fit_u)));
    const k = g.n(key_u);
    const grid_w = k * 3 + gap * 2;
    const grid_h = k * 4 + gap * 3;
    const label_h = g.n(4);
    const between = g.n(6);
    const stack_h = label_h + k + g.n(gap_u) + grid_h;
    const lead = @floor((space - (if (beside) grid_h else stack_h)) / 2);
    const bx = @round(if (beside) mid_x - (grid_w + between + grid_w) / 2 else mid_x - grid_w / 2);
    const kx = if (beside) bx + grid_w + between else bx;
    const ky = if (beside) top + lead else top + lead + label_h + k + g.n(gap_u);
    const by = if (beside) ky + @floor((grid_h - k) / 2) else top + lead + label_h;
    const quiet = theme.mix(kit.cream, kit.muted, 0.5);
    var press: ?usize = null;

    back.* = pageHead(v, "JOIN ROOM", "Type the 3 digit code your friend sees");

    const e = theme.reveal(1);

    frame.centred(theme.body, "Room code", bx + grid_w / 2, by - g.n(3) + e.dy, 17 * s, grid_w, theme.fade(quiet, e.a));

    for (0..3) |i| {
        const in = theme.reveal(1.4 + @as(f32, @floatFromInt(i)) * 0.5);
        const r = in.move(.{ .x = bx + (k + gap) * @as(f32, @floatFromInt(i)), .y = by, .width = k, .height = k });
        const on = i == typed;

        frame.framed(r, g.u, (if (on) @as(f32, 3.5) else 1.5) * s, theme.fade(if (on) kit.flare else kit.line, in.a), theme.fade(theme.mix(kit.navy, kit.cream, 0.045), in.a));

        if (i < typed) {
            var one = [2:0]u8{ '0' + digits[i], 0 };

            frame.centred(theme.body, one[0..1 :0], r.x + k / 2, r.y + k / 2, k * 0.4, k, theme.fade(kit.cream, in.a));
        }
    }

    if (err) |msg| frame.centred(theme.body, msg, bx + grid_w / 2, by + k + g.n(3), 17 * s, if (beside) grid_w + between else page.width * 0.7, theme.fade(theme.mix(kit.red, kit.cream, 0.35), theme.reveal(0).a));

    for (keypad, 0..) |label, i| {
        const col: f32 = @floatFromInt(i % 3);
        const row: f32 = @floatFromInt(i / 3);
        const in = theme.reveal(1.6 + row * 0.6 + col * 0.15);
        const r: rl.Rectangle = .{ .x = kx + (k + gap) * col, .y = ky + (k + gap) * row, .width = k, .height = k };
        const join = i == 11;
        const off = join and typed < 3;
        const touch_box = theme.grow(r, gap / 2);

        if (theme.pointer.over(touch_box)) {
            if (theme.pointer.moved) focus.* = i;

            if (theme.pointer.pressed and theme.settled()) {
                focus.* = i;
                press = i;
            }
        }

        const cap = k * @as(f32, if (label.len > 1) 0.27 else 0.31);

        keyFace(in.move(r), s, label, cap, .{ .primary = join, .focused = i == focus.* and v.keyed(), .off = off, .hover = !off and kit.hovering(touch_box) }, in.a);
    }

    typeHints(v, &.{ .{ .key = "0-9", .label = "Type" }, .{ .key = "Bksp", .label = "Delete" }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = "Type" }, .{ .key = "X", .label = "Delete" }, .{ .key = "B", .label = "Back" } });

    return press;
}

const Connect = enum { none, retry, settings, cancel };

fn slantWidth(font: rl.Font, str: [:0]const u8, cap: f32) f32 {
    return frame.width(font, str, cap) * 1.08 + cap * 0.2;
}

fn slantText(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, cap: f32, room: f32, color: rl.Color) void {
    const fitted = cap * @min(1, room / slantWidth(font, str, cap));

    slant.wide(font, str, x, cy, fitted / theme.capRatio(font), 1.08, 0.2, color);
}

fn slantButton(key: u32, r: rl.Rectangle, s: f32, label: [:0]const u8, primary: bool, icon: ?theme.Icon, a: f32) bool {
    const hover = kit.hovering(kit.hit(r));
    frame.slim(r, s, label, .{ .icon = icon, .primary = primary, .hover = hover }, a);

    return theme.press(key, kit.hit(r));
}

fn roomButton(key: u32, r: rl.Rectangle, s: f32, cut: f32, label: [:0]const u8, a: f32) bool {
    const hover = kit.hovering(kit.hit(r));
    const color = theme.fade(kit.dusk, a);
    const cap = 23 * s;
    const cy = r.y + r.height / 2;
    const mark = 48 * s;
    const room = r.width - mark - 60 * s;
    const x = r.x + (r.width - mark - @min(frame.width(theme.bold, label, cap), room)) / 2;

    frame.cut(r, cut, theme.fade(theme.mix(kit.flare, kit.cream, if (hover) 0.12 else 0), a));
    theme.iconWeighted(.play, x + 15 * s, cy, @round(36 * s), 3.8 * s, color);
    frame.text(theme.bold, label, x + mark, cy, cap, room, color);

    return theme.press(key, kit.hit(r));
}

fn cutOff() bool {
    return net.status == .timeout and netblock.blocked;
}

fn connecting(v: View, joining: bool) Connect {
    const e = theme.reveal(0);
    const failed = net.status == .timeout or net.status == .rejected;
    const blocked = cutOff();
    const label: [:0]const u8 = if (blocked) "INTERNET IS BLOCKED" else if (net.ranked_want and net.status == .waiting) "STARTING RANKED RACE" else if (net.ranked_want and net.status == .rejected) "COULD NOT START" else if (net.dropped) "CONNECTION LOST" else if (net.status == .timeout) "SERVER NOT REACHABLE" else if (net.status == .rejected) "COULD NOT JOIN" else if (joining) "JOINING ROOM" else "CREATING ROOM";
    const note: [:0]const u8 = if (blocked) netblock.note else if (net.status == .rejected) reasonText(net.reason) else if (net.dropped) "The server did not answer for 30 seconds, so you left the match" else if (net.status == .timeout) "Check the connection and try again" else "Talking to the server";
    const g = Grid.of();
    const s = g.s;
    const c = frame.chrome();
    const page = c.card;
    const cx = page.x + page.width / 2;
    const top = page.y + g.n(head_u);
    const space = page.y + page.height - g.n(footU(v)) - top;
    const bh = rowHeight(g);
    const title_cap_px = 40 * s;
    const sub_cap = 19 * s;
    const note_off = g.n(17.5) + (title_cap_px + sub_cap) / 2 + theme.gapAfter(label, title_cap_px / theme.capRatio(theme.body)) + @round(7 * s);
    const block = note_off + sub_cap / 2 + g.n(4) + bh;
    const y0 = top + @floor((space - block) / 2) + e.dy;
    const room = page.width - g.n(12);
    const bw = g.n(24);
    const between = g.n(2);
    const by = y0 + block - bh;
    var out: Connect = .none;

    kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, 1);
    frame.page(c, 1);

    if (frame.back(c, e)) out = .cancel;

    if (failed) {
        theme.iconWeighted(.signal, cx, y0 + g.n(6), g.n(16.8), g.n(16.8) * 0.085, theme.fade(kit.red, e.a));
    } else {
        mapselect.spinner(cx, y0 + g.n(6), g.n(6), e.a);
    }

    slantText(theme.body, label, cx - @min(slantWidth(theme.body, label, 40 * s), room) / 2, y0 + g.n(17.5), title_cap_px, room, theme.fade(kit.cream, e.a));
    frame.centred(theme.body, note, cx, y0 + note_off, sub_cap, room, theme.fade(theme.mix(kit.cream, kit.muted, 0.5), e.a));

    if (failed) {
        if (slantButton(theme.tag("connect", 0), .{ .x = cx - bw - between / 2, .y = by, .width = bw, .height = bh }, s, if (blocked) "OPEN SETTINGS" else "RETRY", true, if (blocked) null else .rotate, e.a)) out = if (blocked) .settings else .retry;
        if (slantButton(theme.tag("connect", 1), .{ .x = cx + between / 2, .y = by, .width = bw, .height = bh }, s, "BACK", false, null, e.a)) out = .cancel;

        const main: [:0]const u8 = if (blocked) netblock.action else "Retry";

        typeHints(v, &.{ .{ .key = "Enter", .label = main }, .{ .key = "Esc", .label = "Back" } }, &.{ .{ .key = "A", .label = main }, .{ .key = "B", .label = "Back" } });
    } else {
        if (slantButton(theme.tag("connect", 2), .{ .x = cx - bw / 2, .y = by, .width = bw, .height = bh }, s, "CANCEL", false, null, e.a)) out = .cancel;

        typeHints(v, &.{.{ .key = "Esc", .label = "Cancel" }}, &.{.{ .key = "B", .label = "Cancel" }});
    }

    return out;
}

const Code = enum { none, start, close };

fn roomClock(buf: []u8) [:0]const u8 {
    const base = roomClockBase(buf[0..48]);

    if (!net.sniper_only) return base;

    return std.fmt.bufPrintSentinel(buf[48..], "{s} \xc2\xb7 Sniper only", .{base}, 0) catch base;
}

fn roomClockBase(buf: []u8) [:0]const u8 {
    var time: [16]u8 = undefined;

    if (net.race_room) {
        const r = shared.raceroom.Rules.decode(net.race_rules);

        return std.fmt.bufPrintSentinel(buf, "{d} lap race, ready up on the grid", .{r.laps}, 0) catch "";
    }

    if (net.jet_room) {
        const setup = jetmode.pending orelse return "Fighter jets";
        return std.fmt.bufPrintSentinel(buf, "{d}v{d} jets, first to {d} kills", .{ setup.per_side, setup.per_side, setup.goal }, 0) catch "";
    }
    if (net.survival_live) return "Co-op against robots, one life each";
    if (tennis.on) return if (tennis.duel) "Badminton 1v1, first to 7" else "Badminton 3v3, first to 7";

    if (@import("points.zig").roomLine()) |line| return line;

    if (!net.clockKnown()) return std.fmt.bufPrintSentinel(buf, "{d} min rounds", .{net_shared.matchMinutes(net.length)}, 0) catch "";

    return switch (net.clock.phase) {
        .live => std.fmt.bufPrintSentinel(buf, "{s} left in this round", .{net.clockText(&time, net.timeLeft())}, 0) catch "",
        .results => std.fmt.bufPrintSentinel(buf, "Next round in {s}", .{net.clockText(&time, net.timeLeft())}, 0) catch "",
        else => std.fmt.bufPrintSentinel(buf, "{d} min rounds, clock starts on spawn", .{net.clock.minutes}, 0) catch "",
    };
}

fn foundText() [:0]const u8 {
    if (net.race_room) {
        return switch (net.race_phase orelse .lobby) {
            .lobby => "The race has not started, ready up on the grid",
            .results => "A race just ended, the next one is coming up",
            else => "A race is running, you join the next one",
        };
    }

    if (net.jet_room) return "Choose your jet before joining";
    if (net.survival_live) return "Hold out together against waves of robots";
    if (tennis.on) return "Keep the ball from landing on your side";
    if (net.clockKnown() and net.clock.phase == .waiting) return "The round starts when the first player enters";

    return "The match is already running, jump in";
}

fn roomJet(area: rl.Rectangle, g: Grid, dx: i32, a: f32) void {
    const setup = jetmode.pending orelse return;
    const fleet = shared.jetfight.fleet;
    const i = std.mem.indexOfScalar(u8, &fleet, setup.kind) orelse 0;
    const h = rowHeight(g);
    const row: rl.Rectangle = .{ .x = area.x, .y = area.y + area.height - h, .width = area.width, .height = h };
    const step = raceStepper(theme.tag("room-jet", 0), row, g, g.s, "Jet", @import("air.zig").specs[fleet[i]].name, true, a);
    const inset = g.n(2);
    jetpics.draw(fleet[i], .{ .x = area.x + inset, .y = area.y + inset, .width = area.width - inset * 2, .height = area.height - h - inset * 2 }, a);
    if (dx != 0 or step != 0) {
        const next: usize = @intCast(@mod(@as(i32, @intCast(i)) + dx + step, @as(i32, fleet.len)));
        jetmode.pending.?.kind = fleet[next];
        net.jet_want = jetmode.pending;
    }
}

fn codeScreen(v: View, joining: bool, dx: i32) Code {
    var out: Code = .none;
    const g = Grid.of();
    const s = g.s;
    const page = frame.chrome().card;
    const close = pageHead(v, if (joining) "ROOM FOUND" else "ROOM READY", if (joining) foundText() else "Share this code with your friends");
    const e = theme.reveal(1);
    const gap = g.n(gap_u);
    const cell_w = g.n(14);
    const bh = rowHeight(g);
    const left_w = g.n(64);
    const rim = g.n(3);
    const rw = cell_w * 3 + g.u * 2 + 2 * rim;
    const pad = g.n(pad_u);
    const label_h = 17 * s;
    const inner = g.n(2.5);
    const code_h = rim + label_h + inner + cell_w + inner + label_h + rim;
    const ph = code_h + gap + bh;
    const top = page.y + g.n(head_u);
    const space = page.y + page.height - g.n(footU(v)) - top;
    const x = @round(page.x + (page.width - left_w - gap - rw) / 2);
    const y = top + @floor((space - ph) / 2);
    const map_r = e.move(.{ .x = x, .y = y, .width = left_w, .height = ph });
    const right = x + left_w + gap;
    const code_r = e.move(.{ .x = right, .y = y, .width = rw, .height = code_h });
    const strip = pad * 2 + (title_cap + 26) * s;
    const shot: rl.Rectangle = .{ .x = map_r.x, .y = map_r.y, .width = left_w, .height = ph - strip };
    const face = theme.mix(kit.navy, kit.cream, 0.05);
    const by = g.u;

    const edge = theme.fade(theme.mix(kit.navy, kit.line, 0.95), e.a);

    frame.cut(map_r, by, theme.fade(face, e.a));

    if (net.map < std.enums.values(Map).len) {
        const m: Map = @fromBackingInt(@intCast(net.map));

        if (net.jet_room) roomJet(shot, g, dx, e.a) else mapselect.photo(m, shot, .{ by, by, 0, 0 }, false, e.a);

        if (shared.maps.get(m)) |d| slantText(theme.body, d.name, map_r.x + g.n(pad_u), shot.y + shot.height + strip / 2 - 15 * s, title_cap * s, left_w - g.n(2 * pad_u), theme.fade(kit.cream, e.a));
        var label: [48]u8 = undefined;
        const detail = std.fmt.bufPrintSentinel(&label, "Environment   {s}", .{@import("gfx.zig").mapEnvironment(m, net.environment).label}, 0) catch unreachable;
        frame.text(theme.bold, detail, map_r.x + pad, shot.y + shot.height + strip / 2 + title_cap * s / 2 + 4 * s, 15 * s, left_w - 2 * pad, theme.fade(kit.flare, e.a));
    }

    frame.outline(frame.chamfer(frame.box(map_r), @splat(by)), 1.5 * s, edge);
    frame.framed(code_r, by, 1.5 * s, edge, theme.fade(face, e.a));

    const mid = right + rw / 2;
    var buf: [8]u8 = undefined;
    const room = std.fmt.bufPrintSentinel(&buf, "{d:0>3}", .{net.code}, 0) catch "---";

    frame.centred(theme.body, "Room code", mid, code_r.y + rim + label_h / 2, label_h, rw, theme.fade(kit.cream, e.a));

    for (0..3) |i| {
        const in = theme.reveal(2 + @as(f32, @floatFromInt(i)));
        const cell = in.move(.{ .x = right + rim + (cell_w + g.u) * @as(f32, @floatFromInt(i)), .y = y + rim + label_h + inner, .width = cell_w, .height = cell_w });
        var one = [2:0]u8{ room[@min(i, room.len - 1)], 0 };

        frame.cut(cell, g.u, theme.fade(theme.mix(kit.navy, kit.cream, 0.1), in.a));
        frame.centred(theme.bold, one[0..1 :0], cell.x + cell_w / 2, cell.y + cell_w / 2, cell_w * 0.5, cell_w, theme.fade(kit.cream, in.a));
    }

    var info_buf: [112]u8 = undefined;
    const info = roomClock(&info_buf);
    const info_in = theme.reveal(2.5);
    const urgent = !net.survival_live and !tennis.on and !net.jet_room and net.clockKnown() and net.clock.phase == .live and net.timeLeft() <= 30;

    frame.centred(theme.body, info, mid, y + rim + label_h + inner + cell_w + inner + label_h / 2 + info_in.dy, label_h, rw - 2 * rim, theme.fade(if (urgent) kit.red else theme.mix(kit.cream, kit.muted, 0.5), info_in.a));

    const start = theme.reveal(3);

    _ = roomButton(theme.tag("start", 0), start.move(.{ .x = right, .y = y + code_h + gap, .width = rw, .height = bh }), s, by, if (joining) "JOIN MATCH" else "START MATCH", start.a);

    const back = kit.hit(frame.chrome().back);

    if (close) out = .close;

    if (!theme.pointer.over(back) and !(net.jet_room and theme.pointer.over(map_r)) and theme.press(theme.tag("anywhere", 0), .{ .x = 0, .y = 0, .width = v.w, .height = v.h })) out = .start;

    const enter: [:0]const u8 = if (joining) "Join" else "Start";

    const keys = [_]theme.Hint{
        .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Jet" },
        .{ .key = if (theme.pad_live) "A" else "Enter", .label = enter },
        .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Leave the room" },
    };
    if (v.keyed()) frame.footer(frame.chrome(), if (net.jet_room) &keys else keys[1..], theme.reveal(4).a);

    return out;
}

var gear: loadout_mod.Loadout = .{};
var test_gun = false;
var kit_icons: ?icons_mod.Icons = null;
var stand_in: game_mod.Game = undefined;

fn prepareWeapon(index: u8) void {
    const icons = &kit_icons.?;
    if (icons.tex[index].id != 0) return;
    if (!menustage.ready(index) or rl.GetTime() - prepared_at < 0.01) return;

    _ = menustage.weaponArt(index);
    icons.prepare(index);
    prepared_at = rl.GetTime();
}

var prepared_at: f64 = -1;

fn readyIcons() void {
    if (app.kept_arts == null) app.kept_arts = @splat(.{});
    if (kit_icons == null) kit_icons = icons_mod.Icons.init(&app.kept_arts.?, null);
}

fn gunPicture(index: u8, make: bool) ?rl.Texture2D {
    readyIcons();

    if (make) prepareWeapon(index);

    const t = kit_icons.?.tex[index];

    return if (t.id == 0) null else t.texture;
}

const home_laps = [_]u8{ 1, 3, 5 };
var note_buf: [64]u8 = undefined;

fn fightKind(m: homeview.Mode) matchsetup.Kind {
    return switch (m) {
        .battle => .battle,
        .badminton => .tennis,
        .sword => .sword,
        else => .fight,
    };
}

fn sentence(name: []const u8) [:0]const u8 {
    const n = @min(name.len, note_buf.len - 1);

    for (name[0..n], 0..) |ch, i| note_buf[i] = if (i == 0) std.ascii.toUpper(ch) else std.ascii.toLower(ch);

    note_buf[n] = 0;

    return note_buf[0..n :0];
}

fn homeCard(team: usize, ride: usize, laps: usize) void {
    const m = homeview.mode();
    const map: ?Map = switch (m) {
        .combat, .battle, .badminton, .sword => if (matchsetup.place(fightKind(m))) |e| e.map else null,
        .racing => blk: {
            for (mapselect.collect(.racing)) |e| {
                if (@backingInt(e.map) == settings.home_maps[2]) race_map = e.map;
            }

            break :blk race_map;
        },
        .drone => dronesetup.place(),
        .jet => @import("jetsetup.zig").map(),
    };
    const held = menustage.weapon();

    homeview.card = .{
        .map = map,
        .name = if (map) |at| (if (shared.maps.get(at)) |d| d.name else "") else "",
        .note = switch (m) {
            .combat, .battle, .badminton, .sword => sentence(matchsetup.ruleName(fightKind(m), @min(team, 2))),
            .racing => std.fmt.bufPrintSentinel(&note_buf, "{s}, {d} {s}", .{ shared.vehicle.specs[ride].name, home_laps[laps], if (laps == 0) "lap" else "laps" }, 0) catch "",
            .drone => sentence(dronesetup.ruleName()),
            .jet => @import("jetsetup.zig").ruleName(&note_buf),
        },
    };
    homeview.gear = .{ .gun = gunPicture(held, app.kept_arts != null and app.kept_rig != null), .gun_name = menustage.weaponName(), .ride = ride };
    garage.allow(1);
}

fn openLoadout() void {
    readyIcons();

    stand_in.arsenal = menustage.arsenal;
    gear.show(&stand_in, false);
    gear.prepareMenu(&stand_in, prepareWeapon);
}

fn updateLoadout(dt: f32) void {
    gear.update(dt, padId(), &stand_in);
    gear.prepareMenu(&stand_in, prepareWeapon);
}

fn gunsTab(v: View, entered: bool) void {
    if (entered or kit_icons == null) openLoadout();

    const b = profileview.body(v);
    const area: rl.Rectangle = .{ .x = b.x, .y = v.top, .width = b.width, .height = b.y + b.height - v.top };

    loadout_mod.embedded = true;
    theme.region = area;

    defer {
        theme.region = null;
        loadout_mod.embedded = false;
    }

    if (!profileview.in_content and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), b)) profileview.in_content = true;

    gear.open = true;
    gear.t = 1;

    if (profileview.in_content) {
        updateLoadout(rl.GetFrameTime());

        if (!gear.open) profileview.in_content = false;

        gear.open = true;
        menustage.arsenal = stand_in.arsenal;
    }

    gear.draw(&kit_icons.?, &stand_in, theme.pad_live);

    if (profileview.in_content) profileview.hintRow(theme.screenView(), &.{ .{ .key = "Q / E", .label = "Class" }, .{ .key = "Enter", .label = "Equip" }, .{ .key = "Esc", .label = "Tabs" } }, &.{ .{ .key = "LB / RB", .label = "Class" }, .{ .key = "A", .label = "Equip" }, .{ .key = "B", .label = "Tabs" } });
}

fn leaveGuns() void {
    gear.open = false;
    gear.t = 0;
}

fn openTestLoadout() void {
    const name = std.mem.sliceTo(std.c.getenv("DF_GUN") orelse "", 0);

    for (shared.weapons.specs, 0..) |spec, i| {
        if (std.ascii.eqlIgnoreCase(spec.name, name)) menustage.arsenal.slots[0] = game_mod.Held.fresh(@intCast(i), .common);
    }

    menustage.arsenal.active = 0;
    openLoadout();
}

fn dropLoadout() void {
    if (kit_icons) |i| i.unload();

    kit_icons = null;
    gear = .{};
}

// Clear options from a previous creation attempt before choosing a new
// room. Retries keep the original request intact.
fn resetRoomOptions() void {
    net.race_want = false;
    net.ranked_want = false;
    net.drone_want = false;
    net.jet_want = null;
    net.badminton_want = null;
    net.sword_want = null;
    net.survival_want = false;
    net.play_want = null;
    net.mode_want = .ffa;
    net.sniper_want = false;
    net.bots = 0;
    net.length = net_shared.default_minutes;
}

fn cancelRoom() void {
    if (net.status == .joined) {
        net.reset();
        matchsetup.clear();
        jetmode.pending = null;
    } else net.cancel();
    resetRoomOptions();
}

fn setCombatRule(row: usize) void {
    net.survival_want = row == matchsetup.survival_row;
    net.play_want = switch (row) {
        matchsetup.hill_row => .hill,
        matchsetup.push_row => .push,
        else => null,
    };
    net.mode_want = if (net.survival_want) .ffa else if (net.play_want != null) .tdm5 else @fromBackingInt(@intCast(row));
}

fn setRoomTeams(kind: matchsetup.Kind, teams: bool) void {
    switch (kind) {
        .battle => net.mode_want = if (teams) .tdm3 else .ffa,
        .tennis => {
            net.badminton_want = if (teams) .squad else .duel;
            net.mode_want = .tdm3;
        },
        .sword => {
            net.sword_want = if (teams) .brawl else .duel;
            net.mode_want = .ffa;
        },
        .fight => unreachable,
    }
}

pub fn run(ui_dir: []const u8, apply: *const fn () void) ?Map {
    defer jetpics.close();
    defer dropLoadout();
    defer garage.release();

    mapselect.setDir(ui_dir);
    matchsetup.clear();
    matchsetup.env();

    if (std.c.getenv("DF_THUMBS")) |out| {
        garage.bake(std.mem.sliceTo(out, 0));
        std.c.exit(0);
    }

    if (std.c.getenv("DF_LOADSHOT") != null) {
        shared.terrain.current = shared.terrain.selected(std.mem.sliceTo(std.c.getenv("DF_LOADMAP") orelse "desert", 0)) orelse return null;

        while (!rl.WindowShouldClose()) mapselect.loading("Loading map", 0.5);
    }

    if (std.c.getenv("DF_ONLINE")) |spec| {
        if (!net.dropped) return auto(std.mem.sliceTo(spec, 0));
    }

    var screen: Screen = if (race.reopen_setup) .race_setup else .home;

    if (race.reopen_setup and race.isRaceMap(shared.terrain.current)) race_map = shared.terrain.current;

    race.reopen_setup = false;

    var home_focus: homeview.Choice = .play;
    var diff_sel: usize = @backingInt(game_mod.difficulty);
    var race_focus: usize = 0;
    var garage_scroll: GarageScroll = .{};
    var ride_sel: usize = if (race.config.player_car < shared.vehicle.count) race.config.player_car else 0;

    if (std.c.getenv("DF_RACE_CAR")) |pick| ride_sel = @min(shared.vehicle.count - 1, std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch ride_sel);

    var lap_sel: usize = switch (race.config.laps) {
        1 => 0,
        5 => 2,
        else => 1,
    };
    var race_diff_sel: usize = @backingInt(race.config.difficulty);
    var room_bots_sel: usize = 2;
    var online_sel: usize = 0;
    var online_mode: OnlineMode = .combat;
    var mode_focused = false;
    var mode_sel: usize = if (std.c.getenv("DF_TDM")) |v| (if (std.mem.eql(u8, std.mem.sliceTo(v, 0), "5")) 2 else 1) else 0;
    var length_sel: usize = 0;
    var length_row: u8 = 0;
    var room_sel = mode_sel;
    var sniper_sel = std.c.getenv("DF_SNIPER") != null;
    var sniper_knob: f32 = if (sniper_sel) 1 else 0;
    var bots_drag = false;
    var digits: [3]u8 = undefined;
    var typed: usize = 0;
    var focus: usize = 0;
    var err: ?[:0]const u8 = null;
    var joining = false;
    var entry: NameEntry = .{};
    var menu: menu_mod.Menu = .{ .show_update = true };
    var maps_first = false;
    var races_first = false;
    var to_ranked = false;
    var drones_first = false;
    var jets_first = false;
    var tennis_first = false;
    var battle_first = false;
    var sword_first = false;
    var name_return: Screen = .online;

    menu.touch_enabled = theme.view().touch;

    if (std.c.getenv("DF_UISHOT") != null) {
        if (std.c.getenv("DF_UISHOT_TURN")) |angle| menustage.screenshot_turn = std.fmt.parseFloat(f32, std.mem.sliceTo(angle, 0)) catch null;
    }

    if (std.c.getenv("DF_LOBBY")) |start| {
        const want = std.mem.sliceTo(start, 0);

        screen = std.meta.stringToEnum(Screen, want) orelse .home;
        test_gun = screen == .loadout;
        maps_first = std.mem.eql(u8, want, "maps");
        races_first = std.mem.eql(u8, want, "racemaps");
        drones_first = std.mem.eql(u8, want, "drones");
        jets_first = std.mem.eql(u8, want, "jets");
        tennis_first = std.mem.eql(u8, want, "tennis");
        battle_first = std.mem.eql(u8, want, "battle");
        sword_first = std.mem.eql(u8, want, "sword");
        entry.load();

        if (std.mem.startsWith(u8, want, "settings")) {
            menu.tab = std.fmt.parseInt(usize, want["settings".len..], 10) catch 0;
            menu.show();
        }

        if (screen == .code) net.map = @backingInt(Map.desert);

        if (std.c.getenv("DF_NETSTATE")) |state| net.status = std.meta.stringToEnum(@TypeOf(net.status), std.mem.sliceTo(state, 0)) orelse .idle;

        if (screen == .profile) {
            profileview.open();
            profile.fetch();

            if (std.c.getenv("DF_PTAB")) |t| {
                profileview.select(@fromBackingInt(@as(u2, @intCast(@min(2, std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch 0)))));

                if (std.c.getenv("DF_PSCROLL")) |y| profileview.scroll = std.fmt.parseFloat(f32, std.mem.sliceTo(y, 0)) catch 0;
            }
        }

        if (screen == .leaderboard) leaderboardview.open();
        if (screen == .store) storeview.open(ride_sel);
    }

    if (std.c.getenv("DF_FAKESTATS") != null) shotFake();

    if (net.dropped) {
        net.status = .timeout;
        joining = true;
        screen = .connecting;
    }

    var came_from: ?Screen = null;

    backdrop.begin(screen == .home);

    while (!rl.WindowShouldClose()) {
        if (app.go_home) return null;

        if (test_gun and app.kept_arts != null) {
            test_gun = false;
            openTestLoadout();
            screen = .loadout;
        }

        if (backdrop.tourStop()) |stop| {
            var parts = std.mem.splitScalar(u8, stop, '.');
            const want = parts.first();
            const extra = parts.next() orelse "";

            screen = std.meta.stringToEnum(Screen, want) orelse .home;
            net.status = std.meta.stringToEnum(@TypeOf(net.status), extra) orelse .idle;
            net.map = @backingInt(Map.desert);
            menu.open = false;
            entry.load();

            if (std.fmt.parseInt(usize, extra, 10)) |n| {
                menu.tab = n;
                ride_sel = @min(shared.vehicle.count - 1, n);

                if (screen == .profile) {
                    profileview.open();
                    profileview.select(@fromBackingInt(@as(u2, @intCast(@min(2, n)))));
                }

                if (screen == .loadout) openLoadout();
                if (std.mem.eql(u8, want, "settings")) menu.show();
            } else |_| {}

            if (screen == .leaderboard) leaderboardview.open();
            if (screen == .store) storeview.open(ride_sel);
            if (std.c.getenv("DF_FAKESTATS") != null) shotFake();
        }

        const dt = @min(rl.GetFrameTime(), 0.05);
        var in = readInput(dt, screen == .name);
        const was_open = menu.open;
        var next = screen;
        var launch: ?Map = null;
        var pick = maps_first;
        var pick_race = races_first;
        var pick_drone = drones_first;
        var pick_jet = jets_first;
        var pick_tennis = tennis_first;
        var pick_battle = battle_first;
        var pick_sword = sword_first;

        maps_first = false;
        tennis_first = false;
        battle_first = false;
        sword_first = false;

        if (rl.IsCursorHidden()) rl.EnableCursor();

        @import("keytest.zig").home(dt);
        net.pump();
        menu.update(dt, padId());
        apply();
        previewRumble(dt);
        const staged = screen == .home or (screen == .profile and profileview.showsStage());

        menustage.visible = staged;
        menustage.scenic = screen == .home or (screen == .profile and profileview.tab == .character);
        menustage.static_scene = menustage.scenic;
        menustage.closeup = screen == .home;
        menustage.spot = if (screen == .profile) profileview.stand(theme.view()) else null;
        menustage.turning = screen == .profile;
        if (screen == .home) homeCard(mode_sel, ride_sel, lap_sel);

        backdrop.open(dt);
        theme.enterScene(theme.tag("screen", @backingInt(screen)));

        if (came_from == null and screen == .home) theme.skipReveal();

        const busy = was_open or menu.open or (screen == .home and menu.t > 0);
        const live = theme.pointer;

        if (busy) {
            in = .{};
            theme.pointer = .{};
        }

        const v = theme.view();

        menustage.control(dt, staged and !busy, stageNudge());
        const paged = switch (screen) {
            .race_setup, .online, .mode, .length, .name, .join, .connecting, .code, .leaderboard => true,
            .home, .profile, .loadout, .store => false,
        };

        theme.dim(if (staged or paged) 0 else 0.58);

        if (paged) kit.page(1);

        if (screen == .home and came_from != .home) profile.fetch();

        came_from = screen;

        switch (screen) {
            .home => {
                home_focus = homeview.step(home_focus, in.dx, in.dy);

                var chosen = if (busy) null else homeview.draw(&home_focus);

                if (in.ok) chosen = home_focus;

                if (!busy and (rl.IsKeyPressed(rl.KEY_TAB) or rl.IsKeyPressed(rl.KEY_O) or (if (padId()) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP) else false))) chosen = .settings;

                if (!busy and (rl.IsKeyPressed(rl.KEY_L) or (if (padId()) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_LEFT) else false))) chosen = .loadout;

                if (chosen) |c| {
                    audio.ui(.toast);
                    err = null;
                    chosen = homeview.resolve(c);
                }

                if (chosen) |c| {
                    if (c == .play or c == .map) settings.save();

                    switch (c) {
                        .offline, .battle, .tennis, .drone, .jet, .racing, .sword => {},
                        .map => switch (homeview.mode()) {
                            .combat => pick = true,
                            .badminton => pick_tennis = true,
                            .sword => pick_sword = true,
                            .battle => pick_battle = true,
                            .drone => pick_drone = true,
                            .jet => pick_jet = true,
                            .racing => {
                                setup_online = false;
                                net.race_want = false;

                                if (mapselect.has(.racing)) {
                                    pick_race = true;
                                } else {
                                    race_focus = 0;
                                    next = .race_setup;
                                }
                            },
                        },
                        .garage => {
                            setup_online = false;
                            net.race_want = false;
                            race_focus = 0;
                            next = .race_setup;
                        },
                        .play => {
                            switch (homeview.mode()) {
                                .combat, .badminton, .battle, .sword => {
                                    launch = matchsetup.quick(fightKind(homeview.mode()));

                                    if (launch != null) {
                                        game_mod.difficulty = @fromBackingInt(@intCast(diff_sel));
                                        game_mod.team_mode = @fromBackingInt(@intCast(mode_sel));
                                        matchsetup.apply();
                                    }
                                },
                                .drone => launch = dronesetup.quick(),
                                .jet => launch = @import("jetsetup.zig").quick(),
                                .racing => if (mapselect.has(.racing)) {
                                    setup_online = false;
                                    net.race_want = false;
                                    race.config.player_car = @intCast(ride_sel);
                                    race.config.laps = home_laps[lap_sel];
                                    race.config.difficulty = @fromBackingInt(@intCast(race_diff_sel));
                                    race.pending = true;
                                    launch = race_map;
                                } else {
                                    race_focus = 0;
                                    next = .race_setup;
                                },
                            }
                        },
                        .online => {
                            online_mode = homeview.mode();
                            if (online_mode == .combat) room_sel = matchsetup.combatRow(mode_sel);
                            mode_focused = false;
                            name_return = .online;

                            if (profile.signedIn()) {
                                next = .online;
                            } else {
                                next = .name;
                                entry.load();
                            }
                        },
                        .settings => menu.show(),
                        .profile => if (profile.signedIn()) {
                            next = .profile;
                            profileview.open();
                            profile.fetch();
                        } else {
                            next = .name;
                            name_return = .home;
                            entry.load();
                        },
                        .leaderboard => {
                            next = .leaderboard;
                            leaderboardview.open();
                        },
                        .store, .coins => {
                            next = .store;
                            storeview.open(ride_sel);
                        },
                        .loadout => {
                            openLoadout();
                            next = .loadout;
                        },
                    }
                }
            },
            .loadout => {
                updateLoadout(dt);

                if (kit_icons) |*icons| {
                    menustage.arsenal = stand_in.arsenal;
                    gear.draw(icons, &stand_in, theme.pad_live);
                }

                if (!gear.open and gear.t <= 0) next = .home;
            },
            .store => switch (storeview.draw(in.dx, in.dy, in.ok, in.back)) {
                .none => {},
                .back => next = .home,
                .sign_in => {
                    name_return = .store;
                    next = .name;
                    entry.load();
                },
            },
            .race_setup => {
                switch (raceSetup(v, in, &race_focus, &ride_sel, &lap_sel, if (setup_online) &room_bots_sel else &race_diff_sel, &garage_scroll)) {
                    .none => {},
                    .back => next = if (setup_online) .online else .home,
                    .start => if (setup_online) {
                        net.bots = 0;
                        net.create(@backingInt(race_map));
                        joining = false;
                        next = .connecting;
                    } else {
                        race.pending = true;
                        backdrop.close(dt);

                        return race_map;
                    },
                    .ranked => {
                        audio.ui(.toast);

                        if (profile.signedIn()) {
                            resetRoomOptions();
                            net.race_rules = shared.raceroom.Rules.solo.encode();
                            net.race_want = true;
                            net.ranked_want = true;
                            net.create(@backingInt(race_map));
                            joining = false;
                            next = .connecting;
                        } else {
                            err = "Sign in first, ranked times are saved to your account";
                            name_return = .race_setup;
                            next = .name;
                            entry.load();
                        }
                    },
                }
            },
            .online => {
                if (in.dy != 0) mode_focused = in.dy < 0;

                if (online_sel >= onlineOptions(online_mode).len) online_sel = 0;

                if (mode_focused and in.dx != 0) {
                    const chosen: OnlineMode = @fromBackingInt(@intCast(@mod(@as(i32, @backingInt(online_mode)) + in.dx, @as(i32, std.enums.values(OnlineMode).len))));
                    if (chosen != online_mode) audio.ui(.toast);
                    online_mode = chosen;
                } else if (in.dx != 0) {
                    online_sel = @intCast(@mod(@as(i32, @intCast(online_sel)) + in.dx, @as(i32, @intCast(onlineOptions(online_mode).len))));
                }

                const back = pageHeadTint(v, "ONLINE", "", kit.cream, true);
                const mode_click = onlineModes(online_mode, mode_focused);
                if (mode_click) |chosen| {
                    if (chosen != online_mode) audio.ui(.toast);
                    online_mode = chosen;
                    mode_focused = false;
                }

                const mode_ok = mode_focused and in.ok;
                if (mode_ok) mode_focused = false;

                const g = Grid.of();
                const gap = g.n(gap_u);
                const notice_h = if (err != null) g.n(7) + gap else 0;
                const options = onlineOptions(online_mode);
                const row = photoRow(v, options.len, notice_h);
                var shown = if (mode_focused) options.len else @min(online_sel, options.len - 1);
                const click = cards(options, &shown, row, onlineShots(online_mode), online_mode);
                if (shown < options.len) {
                    mode_focused = false;
                    online_sel = shown;
                }

                if (err) |msg| {
                    const a = theme.reveal(0).a;
                    const y = row.y + row.height + gap;

                    frame.framed(.{ .x = row.x, .y = y, .width = row.width, .height = notice_h - gap }, g.u, 2 * g.s, theme.fade(kit.red, a), theme.fade(theme.mix(kit.navy, kit.red, 0.14), a));
                    frame.centred(theme.bold, msg, row.x + row.width / 2, y + (notice_h - gap) / 2, 18 * g.s, row.width - g.n(4), theme.fade(kit.cream, a));
                }

                pageHints(v);

                if (in.back or back) {
                    next = .home;
                } else if (click or (in.ok and !mode_ok and mode_click == null)) {
                    audio.ui(.toast);
                    err = null;

                    resetRoomOptions();
                    setup_online = false;
                    if (online_sel == 1) {
                        next = .join;
                        typed = 0;
                        focus = 0;
                    } else if (online_sel == 2) {
                        pick_race = true;
                        to_ranked = true;
                    } else switch (online_mode) {
                        .combat => next = .mode,
                        .racing => {
                            setup_online = true;
                            pick_race = true;
                        },
                        .drone => pick_drone = true,
                        .jet => pick_jet = true,
                        .battle => pick_battle = true,
                        .badminton => pick_tennis = true,
                        .sword => pick_sword = true,
                    }
                }
            },
            .mode => {
                if (in.dx != 0) room_sel = @intCast(@mod(@as(i32, @intCast(room_sel)) + in.dx, @as(i32, mode_options.len)));

                const back = pageHead(v, "MATCH MODE", "How the room plays");
                const row = photoRow(v, mode_options.len, 0);
                var shown = room_sel;
                const click = cards(&mode_options, &shown, row, &match_shots, null);

                room_sel = shown;
                pageHints(v);

                if (in.back or back) {
                    next = .online;
                } else if (click or in.ok) {
                    audio.ui(.toast);
                    setCombatRule(room_sel);
                    next = .length;
                    length_row = 0;
                }
            },
            .length => if (net.play_want != null or net.survival_want) {
                if (in.dx != 0) sniper_sel = !sniper_sel;

                const back = pageHead(v, "WEAPONS", "What everyone in the room carries");
                var shown: usize = @intFromBool(sniper_sel);
                const click = cards(&weapon_options, &shown, cardRow(v, weapon_options.len, 0), &.{}, null);

                sniper_sel = shown == 1;
                pageHints(v);

                if (in.back or back) {
                    next = .mode;
                } else if (click or in.ok) {
                    audio.ui(.toast);
                    net.length = net_shared.default_minutes;
                    net.sniper_want = sniper_sel;
                    pick = true;
                }
            } else {
                if (theme.pointer.moved or theme.pointer.pressed) length_row = 0;

                if (in.dy != 0) length_row = @intCast(std.math.clamp(@as(i32, length_row) + (if (in.dy > 0) @as(i32, 1) else -1), 0, 2));

                if (length_row == 0 and in.dx != 0) length_sel = @intCast(@mod(@as(i32, @intCast(length_sel)) + in.dx, @as(i32, length_options.len)));

                const back = pageHead(v, "MATCH LENGTH", "When the clock runs out, a new round starts in the same room");
                const g = Grid.of();
                const gap = g.n(gap_u);
                const bots_h = rowHeight(g);
                const row = cardRow(v, length_options.len, (gap + bots_h) * 2);
                var shown: usize = if (length_row != 0) length_options.len else length_sel;
                const click = cards(&length_options, &shown, row, &.{}, null);
                const be = theme.reveal(3);
                const se = theme.reveal(3.5);

                if (shown < length_options.len) {
                    length_sel = shown;
                    length_row = 0;
                }

                const bots_max: i32 = net_shared.max_room_bots;
                var count: i32 = @min(settings.room_bots, net_shared.max_room_bots);

                if (length_row == 1) count = std.math.clamp(count + in.dx, 0, bots_max);

                count = botsRow(be.move(.{ .x = row.x, .y = row.y + row.height + gap, .width = row.width, .height = bots_h }), g, length_row == 1, &bots_drag, @intCast(count), be.a);

                if (count != settings.room_bots) {
                    audio.ui(.toast);
                    settings.room_bots = @intCast(count);
                    settings.save();
                }

                sniper_knob += ((if (sniper_sel) @as(f32, 1) else 0) - sniper_knob) * @min(1, dt * 18);

                const sniper_rect = se.move(.{ .x = row.x, .y = row.y + row.height + gap + bots_h + gap, .width = row.width, .height = bots_h });
                const flipped = sniperRow(sniper_rect, g, length_row == 2, sniper_knob, se.a);

                if (flipped or (length_row == 2 and in.ok)) {
                    audio.ui(.toast);
                    sniper_sel = !sniper_sel;
                } else if (length_row == 2 and in.dx != 0) {
                    audio.ui(.toast);
                    sniper_sel = in.dx > 0;
                }

                pageHints(v);

                if (in.back or back) {
                    next = .mode;
                } else if (click or (in.ok and length_row != 2)) {
                    audio.ui(.toast);
                    net.length = net_shared.round_lengths[length_sel];
                    net.sniper_want = sniper_sel;
                    pick = true;
                }
            },
            .name => {
                var leave = false;

                entry.age += dt;

                if (in.dx != 0 or in.dy != 0) entry.move(in.dx, in.dy);

                var press = nameScreen(v, &entry, &leave, err);

                if (in.back or leave) {
                    next = switch (name_return) {
                        .profile => .profile,
                        .store => .store,
                        .race_setup => .race_setup,
                        else => .home,
                    };
                } else {
                    var ch = rl.GetCharPressed();

                    while (ch > 0) : (ch = rl.GetCharPressed()) {
                        if (ch < 127) entry.typed(@intCast(ch));
                    }

                    const touched = if (press) |i| keyboard[i].action == .erase else false;

                    if (touched) press = null;

                    for (0..erases(in, dt, touched)) |_| entry.erase();

                    if (in.shift) entry.shift();

                    if (rl.IsKeyPressed(rl.KEY_TAB)) entry.select(1 - entry.field);

                    if (rl.IsKeyPressed(rl.KEY_F2) or (if (padId()) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1) else false)) entry.reveal = !entry.reveal;

                    if (in.enter and entry.field == 0 and entry.nameOk() and !entry.ready()) entry.select(1);

                    var finish = (in.enter or in.start) and entry.ready();

                    if (in.ok and !in.enter and !in.start) press = entry.focus;

                    if (press) |i| {
                        if (entry.press(i)) finish = true;

                        audio.ui(.toast);
                    }

                    if (finish) {
                        net.setName(entry.text[0..entry.len]);
                        net.setPassword(entry.pass[0..entry.pass_len]);
                        next = name_return;
                        err = null;

                        if (name_return == .profile or name_return == .store) profile.retry();
                    }
                }
            },
            .join => {
                if (in.dx != 0) focus = focus - focus % 3 + @as(usize, @intCast(@mod(@as(i32, @intCast(focus % 3)) + in.dx, 3)));
                if (in.dy != 0) focus = @intCast(@mod(@as(i32, @intCast(focus)) + in.dy * 3, 12));

                var leave = false;
                var press = joinScreen(v, digits, typed, &focus, err, &leave);

                if (in.ok) press = focus;

                if (in.back or leave) {
                    next = .online;
                } else {
                    var add: ?u8 = in.digit;
                    var go = in.ok and typed == 3 and in.digit == null and press == null;

                    var touched = false;

                    if (press) |p| {
                        if (p < 9) add = @intCast(p + 1);
                        if (p == 10) add = 0;
                        if (p == 9) touched = true;
                        if (p == 11) go = typed == 3;
                    }

                    if (add) |d| {
                        if (typed < 3) {
                            digits[typed] = d;
                            typed += 1;
                            err = null;
                            audio.ui(.toast);

                            if (typed == 3) focus = 11;
                        }
                    }

                    typed -= @min(typed, erases(in, dt, touched));

                    if (go) {
                        const room = @as(u16, digits[0]) * 100 + @as(u16, digits[1]) * 10 + digits[2];

                        net.bots = 0;
                        net.join(room);
                        joining = true;
                        next = .connecting;
                    }
                }
            },
            .connecting => {
                const action = connecting(v, joining);
                const failed = net.status == .timeout or net.status == .rejected;

                const solo = net.ranked_want;

                if (in.back or action == .cancel) {
                    cancelRoom();
                    next = if (net.dropped) .home else if (solo) .race_setup else if (joining) .join else .online;
                    net.dropped = false;
                    err = null;
                } else if (net.status == .rejected and net.loginFailure(net.reason)) {
                    err = reasonText(net.reason);
                    net.status = .idle;
                    entry.load();
                    entry.select(1);
                    name_return = if (solo) .race_setup else .online;
                    next = .name;
                } else if (net.status == .rejected and joining) {
                    err = reasonText(net.reason);
                    typed = 0;
                    focus = 0;
                    net.status = .idle;
                    next = .join;
                } else {
                    if (cutOff() and (in.ok or action == .settings)) {
                        netblock.openSettings();
                    } else if (failed and (in.ok or action == .retry)) {
                        if (joining) net.join(net.code) else net.retryCreate();
                    }

                    if (net.status == .joined and solo) {
                        if (net.race_room and shared.raceroom.Rules.decode(net.race_rules).ranked) {
                            net.active = true;
                            rl.DisableCursor();
                            backdrop.close(dt);

                            return @fromBackingInt(@intCast(net.map));
                        }

                        net.leave();
                        net.race_rules = shared.raceroom.Rules.solo.encode();
                        net.status = .rejected;
                        net.reason = .bad_version;
                    } else if (net.status == .joined) next = .code;
                }
            },
            .profile => {
                const gun_keys = profileview.tab == .guns and profileview.in_content;
                const nav: profileview.Nav = if (gun_keys) .{} else .{ .dx = in.dx, .dy = in.dy, .ok = in.ok, .back = in.back };
                const was_tab = profileview.tab;
                const was_content = profileview.in_content;
                var action = profileview.draw(v, nav);

                if (profileview.tab == .guns) gunsTab(v, was_tab != .guns);

                if (profileview.tab != .guns and was_tab == .guns) leaveGuns();

                if (in.ok and action == .none and profileview.tab == .overview and !was_content) action = profileview.primary();

                if (action == .back) leaveGuns();

                switch (action) {
                    .back => next = .home,
                    .login => {
                        audio.ui(.toast);
                        next = .name;
                        name_return = .profile;
                        err = profileview.loginError();
                        entry.load();
                    },
                    .retry => {
                        audio.ui(.toast);
                        profile.retry();
                    },
                    .settings => {
                        audio.ui(.toast);
                        netblock.openSettings();
                    },
                    .logout => {
                        audio.ui(.toast);
                        net.logout();
                        profile.forget();
                        profileview.select(.overview);

                        entry = .{};
                        err = null;

                        std.crypto.secureZero(u8, &pass_draw);
                    },
                    .none => {},
                }
            },
            .leaderboard => {
                const action = leaderboardview.draw(v, in.dx, in.dy);

                if (action == .back or in.back) {
                    next = .home;
                } else if (action == .settings or (in.ok and leaderboardview.cutOff())) {
                    audio.ui(.toast);
                    netblock.openSettings();
                }
            },
            .code => {
                const action = codeScreen(v, joining, in.dx);

                if (in.back or action == .close) {
                    cancelRoom();
                    next = if (joining) .join else .online;
                } else if (in.ok or action == .start) {
                    net.active = true;
                    rl.DisableCursor();
                    backdrop.close(dt);

                    return @fromBackingInt(@intCast(net.map));
                }
            },
        }

        theme.pointer = live;
        menu.draw(theme.pad_live);

        backdrop.close(dt);

        if (launch) |m| {
            rl.DisableCursor();

            return m;
        }

        if (screen != .code and next == .code and net.jet_room) jetpics.open();
        if (screen == .code and next != .code) jetpics.close();
        if (screen == .race_setup and next != .race_setup) garage_scroll = .{};
        screen = next;

        if (pick_race) {
            menustage.visible = false;

            const chosen = mapselect.pick(.racing, .{ .kind = ride_sel, .area = racePreviewArea(setupLayout(theme.view())) }, null);

            defer to_ranked = false;

            races_first = false;
            rl.EnableCursor();

            if (chosen) |m| {
                race_map = m;
                settings.home_maps[2] = @backingInt(m);
                settings.save();
                race_focus = 0;

                if (to_ranked) {
                    switchRide(&ride_sel, .car);
                    race_focus = ranked_focus;
                }

                screen = .race_setup;
            } else if (rl.WindowShouldClose()) {
                return null;
            }

            continue;
        }

        if (pick_jet) {
            menustage.visible = false;
            menustage.scenic = false;
            jets_first = false;

            const online_pick = screen == .online;
            if (@import("jetsetup.zig").run(online_pick)) |m| {
                if (!online_pick) return m;

                net.jet_want = jetmode.pending;
                jetmode.pending = null;
                net.create(@backingInt(m));
                joining = false;
                screen = .connecting;
            }

            rl.EnableCursor();

            if (rl.WindowShouldClose()) return null;

            continue;
        }

        if (pick_drone) {
            menustage.visible = false;
            menustage.scenic = false;
            drones_first = false;

            const online_pick = screen == .online;

            if (dronesetup.run(online_pick)) |m| {
                if (!online_pick) return m;

                net.drone_want = true;
                net.drone_mode = dronemode.pending orelse .deathmatch;
                net.drone_pick = @intCast(dronemissions.picked % dronemissions.per_map);
                dronemode.pending = null;
                net.bots = settings.room_bots;
                net.create(@backingInt(m));
                joining = false;
                screen = .connecting;
            }

            rl.EnableCursor();

            if (rl.WindowShouldClose()) return null;

            continue;
        }

        if (pick or pick_tennis or pick_battle or pick_sword) {
            menustage.visible = false;
            menustage.scenic = false;

            if (pick_tennis or pick_battle or pick_sword or (screen != .online and screen != .length and screen != .mode)) {
                const online_pick = screen == .online;
                const kind: matchsetup.Kind = if (pick_battle) .battle else if (pick_sword) .sword else if (pick_tennis) .tennis else .fight;
                const local = matchsetup.run(kind, &diff_sel, &mode_sel, gunPicture, online_pick) orelse {
                    if (rl.WindowShouldClose()) return null;

                    continue;
                };

                if (online_pick) {
                    setRoomTeams(kind, matchsetup.roomTeams());
                    net.create(@backingInt(local));
                    joining = false;
                    screen = .connecting;
                    continue;
                }

                game_mod.difficulty = @fromBackingInt(@intCast(diff_sel));
                game_mod.team_mode = @fromBackingInt(@intCast(mode_sel));
                matchsetup.apply();

                return local;
            }

            const chosen = mapselect.pick(.combat, null, null) orelse {
                if (rl.WindowShouldClose()) return null;

                continue;
            };

            net.bots = if (net.survival_want) 0 else settings.room_bots;
            net.create(@backingInt(chosen));
            joining = false;
            screen = .connecting;
        }
    }

    return null;
}

fn shotFake() void {
    const c = &profile.card;
    const lb = &leaderboard_data.board;
    const names = [_][]const u8{ "Bolt", "Quinn", "Onyx", "Cruz", "Talon", "Kilo", "Ace", "Jett", "Nova", "Rook", "Vex", "Zane" };

    net.setPassword("hunter22");
    c.name = net_shared.nameOf(net.nameText());
    c.totals = .{ .kills = 1284, .deaths = 512, .headshots = 318, .matches = 63, .seconds = 41520, .best_streak = 23, .logins = 27, .joined = 1792000000, .last_login = 1795000000 };
    c.now = 1795080000;
    c.rank = 71;
    c.ranked = 71;
    profile.state = .ready;
    lb.sort = leaderboard_data.sort;
    const timed = lb.sort.raceMap() != null;
    lb.total = 71;
    lb.you_rank = 71;
    lb.you = .{ .name = c.name, .value = if (timed) 190220 else 151220, .xp = 151220 };
    lb.len = names.len;

    for (names, 0..) |n, i| {
        const rank: u32 = @intCast(i);
        const xp = 448230 - rank * 3110;
        lb.rows[i] = .{ .name = net_shared.nameOf(n), .value = if (timed) 155345 + rank * 1013 else xp, .xp = xp };
    }

    leaderboard_data.state = .ready;
}

fn auto(spec: []const u8) ?Map {
    var it = std.mem.splitScalar(u8, spec, ':');
    const verb = it.next() orelse "";
    const arg = it.next() orelse "";

    resetRoomOptions();
    if (std.mem.eql(u8, verb, "create")) {
        const m = shared.terrain.selected(arg) orelse return null;

        if (shared.raceroom.isRaceMap(m)) {
            const level = std.meta.stringToEnum(shared.race.Difficulty, std.mem.sliceTo(std.c.getenv("DF_RACE_LEVEL") orelse "normal", 0)) orelse .normal;
            const laps = std.fmt.parseInt(u8, std.mem.sliceTo(std.c.getenv("DF_RACE_LAPS") orelse "3", 0), 10) catch 3;
            const rules: shared.raceroom.Rules = if (std.c.getenv("DF_RANKED") != null) .solo else .{ .laps = laps, .bike = std.c.getenv("DF_RACE_BIKE") != null, .level = level, .bots = std.c.getenv("DF_RACE_NOBOTS") == null };

            net.race_rules = rules.encode();
            net.race_want = true;
        }

        if (it.next()) |mins| net.length = net_shared.matchMinutes(std.fmt.parseInt(u8, mins, 10) catch net_shared.default_minutes);

        net.drone_want = std.c.getenv("DF_DRONE_ONLINE") != null;

        if (std.c.getenv("DF_DRONE_ONLINE")) |want| {
            net.drone_mode = std.meta.stringToEnum(shared.droneroom.Mode, std.mem.sliceTo(want, 0)) orelse if (std.c.getenv("DF_TDM") != null) .deathmatch else .ffa;
            net.drone_pick = if (std.c.getenv("DF_MISSION")) |pick| (std.fmt.parseInt(u8, std.mem.sliceTo(pick, 0), 10) catch 0) % shared.dronemission.per_map else 0;
        }

        net.bots = settings.room_bots;
        net.mode_want = if (std.c.getenv("DF_TDM")) |v| (if (std.mem.eql(u8, std.mem.sliceTo(v, 0), "5")) .tdm5 else .tdm3) else .ffa;
        net.sniper_want = std.c.getenv("DF_SNIPER") != null;
        net.play_want = if (std.c.getenv("DF_POINTS")) |name| (if (std.mem.eql(u8, std.mem.sliceTo(name, 0), "push")) .push else .hill) else null;
        if (m == .airspace) {
            resetRoomOptions();
            jetmode.env();
            net.jet_want = jetmode.pending orelse shared.jetfight.Setup{};
            jetmode.pending = null;
        } else if (shared.maps.battle.get(m) != null) {
            resetRoomOptions();
            setRoomTeams(.battle, std.c.getenv("DF_BATTLETEAMS") != null);
        } else if (!net.drone_want and !net.race_want) {
            if (std.c.getenv("DF_SWORD")) |size| {
                resetRoomOptions();
                setRoomTeams(.sword, std.mem.eql(u8, std.mem.span(size), "brawl"));
            } else if (std.c.getenv("DF_TENNIS")) |size| {
                resetRoomOptions();
                setRoomTeams(.tennis, !std.mem.eql(u8, std.mem.span(size), "1v1"));
            } else if (std.c.getenv("DF_SURVIVAL") != null) {
                setCombatRule(matchsetup.survival_row);
                net.bots = 0;
            }
        }
        net.create(@backingInt(m));
    } else {
        net.join(std.fmt.parseInt(u16, arg, 10) catch 0);
    }

    while (!rl.WindowShouldClose()) {
        net.pump();
        mapselect.loading("Connecting", 0.05);

        if (net.status == .joined) {
            if (builtin.os.tag != .windows) {
                var buf: [512]u8 = undefined;
                const dir = std.mem.sliceTo(std.c.getenv("HOME") orelse return null, 0);
                const path = std.fmt.bufPrintSentinel(&buf, "{s}/.cache/mp/room-{d}.txt", .{ dir, std.c.getpid() }, 0) catch return null;
                var text: [16]u8 = undefined;
                const line = std.fmt.bufPrint(&text, "{d}\n", .{net.code}) catch "";
                const f = std.c.open(path.ptr, .{ .ACCMODE = .WRONLY, .CREAT = true, .TRUNC = true }, @as(c_uint, 0o644));

                if (f >= 0) {
                    _ = std.c.write(f, line.ptr, line.len);
                    _ = std.c.close(f);
                }
            }

            var time: [16]u8 = undefined;

            std.debug.print("joined room {d} slot {d} map {s}, {d} min rounds, {s} {s}\n", .{ net.code, net.slot, mapName(net.map), net.clock.minutes, @tagName(net.clock.phase), net.clockText(&time, net.timeLeft()) });
            net.active = true;

            return @fromBackingInt(@intCast(net.map));
        }

        if (net.status == .timeout or net.status == .rejected) {
            std.debug.print("online failed: {s}\n", .{@tagName(net.status)});

            return null;
        }
    }

    return null;
}
