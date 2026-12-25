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
const dronemode = @import("dronemode.zig");
const dronemissions = @import("dronemissions.zig");
const dronemodels = @import("dronemodels.zig");
const dronecards = @import("dronecards.zig");
const dronecfg = @import("dronecfg.zig");
const settings = @import("settings.zig");

const Map = shared.terrain.Map;
const Mode = dronemode.Mode;

const maps = [_]Map{ .desert, .islands, .alpine, .construction, .japan, .forest };

const Choice = struct {
    mode: Mode,
    name: [:0]const u8,
    icon: theme.Icon,
};

const modes = [_]Choice{
    .{ .mode = .free, .name = "FREE FLIGHT", .icon = .drone },
    .{ .mode = .deathmatch, .name = "TEAM DEATHMATCH", .icon = .crosshair },
    .{ .mode = .ffa, .name = "FREE FOR ALL", .icon = .target },
    .{ .mode = .survival, .name = "SURVIVAL", .icon = .shield },
    .{ .mode = .missions, .name = "MISSIONS", .icon = .flag },
};

var map_sel: usize = 0;
var mode_sel: usize = 0;
var shot_frames: u32 = 0;
var online_room = false;
var cols: usize = mapselect.standard_columns;

fn padId() ?c_int {
    return @import("pads.zig").find();
}

fn nextMode(from: usize, dir: i32) usize {
    return @intCast(@mod(@as(i32, @intCast(from)) + dir, @as(i32, modes.len)));
}

fn rowCount() usize {
    return (maps.len + cols - 1) / cols;
}

fn moveMap(sel: usize, dx: i32, dy: i32) usize {
    const n: i32 = maps.len;
    const wide: i32 = @intCast(cols);
    var i: i32 = @intCast(sel);

    if (dx != 0) i = @mod(i + dx, n);

    if (dy != 0) {
        const col = @mod(i, wide);
        const row = @mod(@divFloor(i, wide) + dy, @as(i32, @intCast(rowCount())));

        i = @min(row * wide + col, n - 1);
    }

    return @intCast(i);
}

const Layout = struct {
    s: f32,
    grid: rl.Rectangle,
    list: rl.Rectangle,
    card_w: f32,
    card_h: f32,
    image: f32,
    gap: f32,
    label_h: f32,
    strip: rl.Rectangle,
    drone_w: f32,
};

fn layout(c: frame.Chrome, keyed: bool) Layout {
    const s = c.s;
    const head = 106 * s;
    const foot: f32 = if (keyed) 72 * s else 40 * s;
    const side = c.back.x - c.card.x;
    const between = 40 * s;
    const list_w = 430 * s;
    const top = c.card.y + head;
    const tall = c.card.height - head - foot;
    const gap = @round(16 * s);
    const label_h = 40 * s;
    const grid: rl.Rectangle = .{ .x = c.card.x + side, .y = top + label_h, .width = c.card.width - side * 2 - list_w - between, .height = tall - label_h };
    const list: rl.Rectangle = .{ .x = grid.x + grid.width + between, .y = top + label_h, .width = list_w, .height = tall - label_h };
    const drone_w = @floor((grid.width - gap * (dronecards.order.len - 1)) / dronecards.order.len);
    const least = drone_w * 0.92;
    const roomy = tileHeight(grid.width, gap, mapselect.standard_columns, 0.8) * 2 + gap + label_h + 12 * s + least <= grid.height;

    cols = if (roomy) mapselect.standard_columns else maps.len;

    const many: f32 = @floatFromInt(cols);
    const lines: f32 = @floatFromInt(rowCount());
    const card_w = @floor((grid.width - gap * (many - 1)) / many);
    const left = grid.height - label_h - 12 * s;
    const card_h = @floor(if (roomy) card_w * 0.8 else @min(card_w, left * 0.47));
    const maps_h = card_h * lines + gap * (lines - 1);
    const strip: rl.Rectangle = .{ .x = grid.x, .y = grid.y + maps_h + 12 * s + label_h, .width = grid.width, .height = @floor(@min(left - maps_h, drone_w * 1.12)) };

    return .{ .s = s, .grid = grid, .list = list, .card_w = card_w, .card_h = card_h, .image = card_h - 52 * s, .gap = gap, .label_h = label_h, .strip = strip, .drone_w = drone_w };
}

fn tileHeight(width: f32, gap: f32, many: f32, ratio: f32) f32 {
    return @floor((width - gap * (many - 1)) / many) * ratio;
}

fn section(x: f32, y: f32, s: f32, name: [:0]const u8, a: f32) void {
    frame.text(theme.bold, name, x, y - 20 * s, 15 * s, 300 * s, theme.fade(kit.muted, a));
}

fn mapCard(m: Map, r: rl.Rectangle, l: Layout, on: bool, hover: bool, a: f32) void {
    const s = l.s;
    const by = 10 * s;
    const path = frame.chamfer(frame.box(r), @splat(by));
    const lift: f32 = if (on) 0.07 else if (hover) 0.035 else 0;
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.yellow, lift);
    const image: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = r.width, .height = l.image };
    const name = if (shared.maps.get(m)) |d| d.name else @tagName(m);

    slant.fill(path, .solid(theme.fade(face, a)));
    mapselect.photo(m, image, .{ by, by, 0, 0 }, on, a);
    frame.outline(path, if (on) @max(2, 3 * s) else 1.5 * s, theme.fade(if (on) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), a));
    frame.text(theme.bold, name, r.x + 14 * s, image.y + image.height + 26 * s, 17 * s, r.width - 28 * s, theme.fade(kit.cream, a));
}

fn modeRow(m: Choice, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const cy = r.y + r.height / 2;
    const ink = kit.cream;

    if (on) {
        frame.selected(r, s, a);
    } else {
        slant.fill(frame.chamfer(frame.box(r), .{ 12 * s, 4 * s, 18 * s, 4 * s }), .solid(theme.fade(kit.cream, (if (hover) @as(f32, 0.07) else 0.037) * a)));
    }

    theme.iconWeighted(m.icon, r.x + 36 * s, cy, @round(26 * s), 2.8 * s, theme.fade(ink, a));
    frame.slanted(theme.bold, m.name, r.x + 66 * s, cy, 17 * s, r.width - 170 * s, theme.fade(ink, a));

    if (m.mode == .survival and dronemissions.bestWave() > 0) {
        var buf: [24]u8 = undefined;
        const best = std.fmt.bufPrintSentinel(&buf, "BEST {d}", .{dronemissions.bestWave()}, 0) catch "";
        const w = frame.keyWidth(best, s);

        _ = frame.keyChip(r.x + r.width - 22 * s - w, cy, s, best, kit.line, a);
    }
}

fn star(cx: f32, cy: f32, rad: f32, ink: rl.Color) void {
    var pts: [10]rl.Vector2 = undefined;

    for (&pts, 0..) |*p, i| {
        const ang = -std.math.pi / 2.0 + @as(f32, @floatFromInt(i)) * std.math.pi / 5.0;
        const d = if (i % 2 == 0) rad else rad * 0.45;

        p.* = .{ .x = cx + @cos(ang) * d, .y = cy + @sin(ang) * d };
    }

    for (0..10) |i| rl.DrawTriangle(.{ .x = cx, .y = cy }, pts[(i + 1) % 10], pts[i], ink);
}

fn pickMission(dir: i32) void {
    if (modes[mode_sel].mode != .missions) return;

    dronemissions.picked = @intCast(@mod(@as(i32, @intCast(dronemissions.picked)) + dir, dronemissions.per_map));
}

fn missionRow(m: Map, r: rl.Rectangle, s: f32, a: f32) void {
    const cy = r.y + r.height / 2;
    const mission = dronemissions.get(m, dronemissions.picked);
    var buf: [16]u8 = undefined;
    const index = std.fmt.bufPrintSentinel(&buf, "{d}/{d}", .{ dronemissions.picked + 1, dronemissions.per_map }, 0) catch "";
    const arrow = 26 * s;
    const prev: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = arrow * 2, .height = r.height };
    const next: rl.Rectangle = .{ .x = r.x + r.width - arrow * 2, .y = r.y, .width = arrow * 2, .height = r.height };

    slant.fill(frame.chamfer(frame.box(r), .{ 12 * s, 4 * s, 18 * s, 4 * s }), .solid(theme.fade(kit.cream, 0.05 * a)));

    if (theme.touched(theme.tag("drone-mission", 0), prev, false).click) pickMission(-1);
    if (theme.touched(theme.tag("drone-mission", 1), next, false).click) pickMission(1);

    var bb: [96]u8 = undefined;
    const brief = shared.dronemission.brief(mission, &bb);
    const got = dronemissions.stars(m, dronemissions.picked);
    const text_w = r.width - arrow * 4 - 120 * s;

    theme.iconWeighted(.back, r.x + arrow, cy, @round(18 * s), 2.4 * s, theme.fade(kit.cream, 0.7 * a));
    frame.text(theme.bold, index, r.x + arrow * 2, cy, 15 * s, 60 * s, theme.fade(kit.muted, a));
    frame.text(theme.bold, mission.name, r.x + arrow * 2 + 48 * s, cy - 10 * s, 16 * s, text_w, theme.fade(kit.cream, a));
    frame.text(theme.body, brief, r.x + arrow * 2 + 48 * s, cy + 11 * s, 12 * s, text_w + 60 * s, theme.fade(kit.muted, a));

    for (0..3) |k| {
        const on = k < got;

        star(r.x + r.width - arrow * 2 - 56 * s + @as(f32, @floatFromInt(k)) * 18 * s, cy - 10 * s, 7 * s, theme.fade(if (on) kit.yellow else kit.line, a));
    }

    theme.iconWeighted(.chevron, r.x + r.width - arrow, cy, @round(18 * s), 2.4 * s, theme.fade(kit.cream, 0.7 * a));
}

fn pickDrone(dir: i32) void {
    dronemode.kind = dronecards.next(dronemode.kind, dir);
}

fn droneCards(l: Layout) void {
    for (0..dronecards.order.len) |i| {
        const fi: f32 = @floatFromInt(i);
        const in = theme.reveal(3 + fi * 0.4);
        const r = in.move(.{ .x = l.strip.x + (l.drone_w + l.gap) * fi, .y = l.strip.y, .width = l.drone_w, .height = l.strip.height });
        const feel = theme.touched(theme.tag("drone-kind", i), r, false);

        if (feel.click) dronemode.kind = dronecards.order[i];

        dronecards.draw(i, r, l.s, dronecards.order[i] == dronemode.kind, feel.lit > 0.15, in.a);
    }
}

fn header(c: frame.Chrome) bool {
    const e = theme.reveal(0);
    const clicked = frame.back(c, e);

    frame.heading(c, c.titleX(), if (online_room) "DRONE ROOM" else "DRONES", "", 0, e);

    return clicked;
}

fn recall() void {
    for (maps, 0..) |m, i| {
        if (@backingInt(m) == settings.home_maps[3]) map_sel = i;
    }
}

pub fn place() Map {
    recall();

    return maps[map_sel];
}

pub fn ruleName() [:0]const u8 {
    return modes[mode_sel].name;
}

pub fn quick() Map {
    recall();
    dronecfg.load();
    dronemode.kind = dronemodels.fromCode(dronecfg.v.drone);
    dronemode.pending = modes[mode_sel].mode;

    return maps[map_sel];
}

pub fn run(online: bool) ?Map {
    var cool: f32 = 0;
    var sky = @import("environmentpicker.zig").Picker.init();

    recall();
    online_room = online;
    dronecfg.load();
    dronemode.kind = dronemodels.fromCode(dronecfg.v.drone);

    if (std.c.getenv("DF_DRONE_KIND")) |k| dronemode.kind = std.meta.stringToEnum(dronemodels.Kind, std.mem.sliceTo(k, 0)) orelse dronemode.kind;

    if (std.c.getenv("DF_SETUP_MODE")) |want| {
        const pick = std.meta.stringToEnum(Mode, std.mem.sliceTo(want, 0));

        for (modes, 0..) |m, i| {
            if (pick == m.mode) mode_sel = i;
        }
    }

    if (std.c.getenv("DF_MISSION")) |m| dronemissions.picked = (std.fmt.parseInt(usize, std.mem.sliceTo(m, 0), 10) catch 0) % dronemissions.per_map;

    if (std.c.getenv("DF_MAP")) |name| {
        const want = std.meta.stringToEnum(Map, std.mem.sliceTo(name, 0));

        for (maps, 0..) |m, i| {
            if (want == m) map_sel = i;
        }
    }

    rl.EnableCursor();
    dronecards.open();

    defer {
        dronecards.close();
        dronecfg.v.drone = dronemodels.code(dronemode.kind);
        dronecfg.save();
    }

    while (!rl.WindowShouldClose()) {
        const dt = rl.GetFrameTime();
        var choose = false;
        var back = false;
        var dx: i32 = 0;
        var dy: i32 = 0;
        var turn: i32 = 0;

        cool = @max(0, cool - dt);

        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
        if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
        if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
        if (rl.IsKeyPressed(rl.KEY_Q)) turn = -1;
        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) turn = 1;
        if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) choose = true;
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) back = true;
        if (rl.IsKeyPressed(rl.KEY_Z)) pickMission(-1);
        if (rl.IsKeyPressed(rl.KEY_C)) pickMission(1);
        if (rl.IsKeyPressed(rl.KEY_R)) pickDrone(-1);
        if (rl.IsKeyPressed(rl.KEY_F)) pickDrone(1);

        if (padId()) |id| {
            const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) dx = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) dx = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) dy = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) dy = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) choose = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) back = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) pickMission(-1);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP)) pickMission(1);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_2)) pickDrone(-1);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_2)) pickDrone(1);

            if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
        }

        map_sel = moveMap(map_sel, dx, dy);

        if (turn != 0) mode_sel = nextMode(mode_sel, turn);

        backdrop.open(dt);
        theme.enterScene(theme.tag("drones", 0));

        const v = theme.view();
        const screen = theme.screenView();

        kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);

        const c = frame.chrome();
        const l = layout(c, v.keyed());
        const s = l.s;

        frame.openPage(c, 1);

        if (header(c)) back = true;
        sky.draw(c);

        const lead = theme.reveal(1).a;

        section(l.grid.x, l.grid.y, s, "MAP", lead);
        section(l.list.x, l.list.y, s, "MODE", lead);
        section(l.strip.x, l.strip.y, s, "DRONE", lead);
        droneCards(l);

        for (maps, 0..) |m, i| {
            const col: f32 = @floatFromInt(i % cols);
            const row: f32 = @floatFromInt(i / cols);
            const r: rl.Rectangle = .{ .x = l.grid.x + (l.card_w + l.gap) * col, .y = l.grid.y + (l.card_h + l.gap) * row, .width = l.card_w, .height = l.card_h };
            const in = theme.reveal(1 + (col + row) * 0.6);
            const f = in.move(r);
            const feel = theme.touched(theme.tag("drone-map", i), f, false);

            if (feel.click) map_sel = i;

            mapCard(m, f, l, i == map_sel, feel.lit > 0.15, in.a);
        }

        const row_h = 56 * s;
        const row_gap = 8 * s;

        for (modes, 0..) |m, i| {
            const fi: f32 = @floatFromInt(i);
            const r: rl.Rectangle = .{ .x = l.list.x, .y = l.list.y + (row_h + row_gap) * fi, .width = l.list.width, .height = row_h };
            const in = theme.reveal(2 + fi * 0.5);
            const f = in.move(r);
            const feel = theme.touched(theme.tag("drone-mode", i), f, false);

            if (feel.click) mode_sel = i;

            modeRow(m, f, s, i == mode_sel, feel.lit > 0.15, in.a);
        }

        const below = l.list.y + (row_h + row_gap) * @as(f32, @floatFromInt(modes.len)) + 16 * s;
        const extra: f32 = if (modes[mode_sel].mode == .missions) row_h + row_gap else 0;
        const fly: rl.Rectangle = .{ .x = l.list.x, .y = @max(below + extra, l.strip.y + l.strip.height - row_h), .width = l.list.width, .height = row_h };
        const fly_in = theme.reveal(4);
        const fly_r = fly_in.move(fly);
        const fly_feel = theme.touched(theme.tag("drone-fly", 0), fly_r, false);

        if (fly_feel.click) choose = true;

        if (modes[mode_sel].mode == .missions) {
            const pick: rl.Rectangle = .{ .x = fly.x, .y = fly.y - row_h - row_gap, .width = fly.width, .height = row_h };
            const pin = theme.reveal(4);

            missionRow(maps[map_sel], pin.move(pick), s, pin.a);
        }

        frame.slim(fly_r, s, if (online_room) "CREATE ROOM" else "FLY", .{ .primary = true, .icon = .play, .key = if (v.keyed()) (if (theme.pad_live) "A" else "Enter") else "", .hover = fly_feel.lit > 0.15, .list = true }, fly_in.a);

        if (v.keyed()) {
            const keys = [_]theme.Hint{
                .{ .key = if (theme.pad_live) "L3 / R3" else "V / B", .label = "Environment" },
                .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Map" },
                .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = "Mode" },
                .{ .key = if (theme.pad_live) "X / Y" else "Z / C", .label = "Mission" },
                .{ .key = if (theme.pad_live) "LT / RT" else "R / F", .label = "Drone" },
                .{ .key = if (theme.pad_live) "A" else "Enter", .label = if (online_room) "Create room" else "Fly" },
                .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Back" },
            };

            var shown: [keys.len]theme.Hint = undefined;
            var n: usize = 0;

            for (keys, 0..) |hint, i| {
                if (i == 3 and modes[mode_sel].mode != .missions) continue;

                shown[n] = hint;
                n += 1;
            }

            frame.footer(c, shown[0..n], theme.reveal(4).a);
        }

        if (std.c.getenv("DF_DRONESHOT")) |shot| {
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
            sky.accept();
            dronemode.pending = modes[mode_sel].mode;
            settings.home_maps[3] = @backingInt(maps[map_sel]);
            settings.save();
            rl.DisableCursor();

            return maps[map_sel];
        }
    }

    return null;
}
