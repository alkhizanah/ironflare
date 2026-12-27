const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const theme = @import("theme.zig");
const backdrop = @import("backdrop.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const air = @import("air.zig");
const jetmode = @import("jetmode.zig");
const jetstage = @import("jetstage.zig");
const jetpics = @import("jetpics.zig");

const Map = shared.terrain.Map;
const jetfight = shared.jetfight;

const fleet = jetfight.fleet;
const sizes = [_]u8{ 1, 2, 3, 4, 6, 8 };
const goals = [_]u8{ 5, 10, 15, 20, 30 };
const levels = [_][:0]const u8{ "Easy", "Normal", "Hard" };

const across = 5;

const Row = enum { size, goal, level };

var jet_sel: usize = 0;
var size_sel: usize = 3;
var goal_sel: usize = 3;
var level_sel: usize = 1;
var seed: u32 = 0;
var shot_frames: u32 = 0;

fn cycle(at: usize, dir: i32, n: usize) usize {
    return @intCast(@mod(@as(i32, @intCast(at)) + dir, @as(i32, @intCast(n))));
}

fn section(x: f32, y: f32, s: f32, name: [:0]const u8, a: f32) void {
    frame.text(theme.bold, name, x, y - 20 * s, 15 * s, 300 * s, theme.fade(kit.muted, a));
}

fn jetCard(i: usize, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const path = frame.chamfer(frame.box(r), @splat(10 * s));
    const lift: f32 = if (on) 0.1 else if (hover) 0.05 else 0;
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.yellow, lift);
    const pad = 8 * s;

    slant.fill(path, .solid(theme.fade(face, a)));
    jetpics.draw(i, .{ .x = r.x + pad, .y = r.y + pad, .width = r.width - pad * 2, .height = r.height - pad - 30 * s }, a);
    frame.outline(path, if (on) @max(2, 3 * s) else 1.5 * s, theme.fade(if (on) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), a));
    frame.centred(theme.bold, air.specs[i].name, r.x + r.width / 2, r.y + r.height - 17 * s, 16 * s, r.width - 12 * s, theme.fade(if (on) kit.yellow else kit.cream, a));
}

fn figure(x: f32, cy: f32, w: f32, s: f32, name: [:0]const u8, value: [:0]const u8, part: f32, a: f32) void {
    const bar = 6 * s;
    const bar_x = x + 100 * s;
    const bar_w = w - 100 * s - 110 * s;

    frame.text(theme.body, name, x, cy, 15 * s, 96 * s, theme.fade(kit.muted, a));
    rl.DrawRectangleRec(.{ .x = bar_x, .y = cy - bar / 2, .width = bar_w, .height = bar }, theme.fade(kit.cream, 0.1 * a));
    rl.DrawRectangleRec(.{ .x = bar_x, .y = cy - bar / 2, .width = bar_w * std.math.clamp(part, 0.04, 1), .height = bar }, theme.fade(kit.cream, 0.85 * a));

    const end = frame.width(theme.bold, value, 15 * s);

    frame.text(theme.bold, value, x + w - end, cy, 15 * s, end + 2 * s, theme.fade(kit.cream, a));
}

fn figures(x: f32, y: f32, w: f32, s: f32, a: f32) f32 {
    const j = jetfight.jets[fleet[jet_sel]];
    const gap = 27 * s;
    var buf: [24]u8 = undefined;

    figure(x, y, w, s, "Top speed", print(&buf, "{d} km/h", .{@as(u32, @intFromFloat(j.flight.burn * 3.6))}), (j.flight.burn - 450) / 180, a);
    figure(x, y + gap, w, s, "Turn", print(&buf, "{d}%", .{@as(u32, @intFromFloat(@round(j.flight.turn * 100)))}), (j.flight.turn - 0.6) / 0.55, a);
    figure(x, y + gap * 2, w, s, "Health", print(&buf, "{d}", .{@as(u32, @intFromFloat(j.hp))}), j.hp / 190, a);
    figure(x, y + gap * 3, w, s, "Missiles", print(&buf, "{d}", .{@as(u32, j.racks) * 2}), @as(f32, @floatFromInt(j.racks)) / 7, a);

    return y + gap * 3;
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn choice(comptime which: Row, at: *usize, count: usize, x: f32, y: f32, w: f32, s: f32, a: f32) void {
    const gap = 8 * s;
    const n: f32 = @floatFromInt(count);
    const wide = @floor((w - gap * (n - 1)) / n);

    for (0..count) |i| {
        const r: rl.Rectangle = .{ .x = x + (wide + gap) * @as(f32, @floatFromInt(i)), .y = y, .width = wide, .height = 46 * s };
        const feel = theme.touched(theme.tag(@tagName(which), i), kit.hit(r), kit.hovering(r));
        var buf: [16]u8 = undefined;
        const name = switch (which) {
            .size => print(&buf, "{d}v{d}", .{ sizes[i], sizes[i] }),
            .goal => print(&buf, "{d}", .{goals[i]}),
            .level => levels[i],
        };

        if (feel.click) at.* = i;

        frame.tab(r, s, name, .{ .on = i == at.*, .hover = feel.lit > 0.15 }, a);
    }
}

pub fn map() Map {
    return if (shared.maps.get(.airspace) != null) .airspace else .islands;
}

fn accept() void {
    seed +%= @truncate(@as(u64, @intFromFloat(rl.GetTime() * 1000)) | 1);
    jetmode.book(.{ .kind = fleet[jet_sel], .per_side = sizes[size_sel], .goal = goals[goal_sel], .level = @fromBackingInt(@intCast(level_sel)), .seed = seed });
}

pub fn ruleName(buf: []u8) [:0]const u8 {
    return print(buf, "{d}v{d}, {s}", .{ sizes[size_sel], sizes[size_sel], air.specs[jet_sel].name });
}

pub fn quick() Map {
    accept();

    return map();
}

pub fn run(online: bool) ?Map {
    var cool: f32 = 0;
    var sky = @import("environmentpicker.zig").Picker.init();

    rl.EnableCursor();

    jetpics.open();

    defer jetpics.close();
    defer jetstage.release();

    while (!rl.WindowShouldClose()) {
        const dt = rl.GetFrameTime();
        var choose = false;
        var back = false;
        var dx: i32 = 0;
        var dy: i32 = 0;

        cool = @max(0, cool - dt);

        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
        if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
        if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
        if (rl.IsKeyPressed(rl.KEY_Q)) size_sel = cycle(size_sel, -1, sizes.len);
        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) size_sel = cycle(size_sel, 1, sizes.len);
        if (rl.IsKeyPressed(rl.KEY_R)) level_sel = cycle(level_sel, -1, levels.len);
        if (rl.IsKeyPressed(rl.KEY_F)) level_sel = cycle(level_sel, 1, levels.len);
        if (rl.IsKeyPressed(rl.KEY_Z)) goal_sel = cycle(goal_sel, -1, goals.len);
        if (rl.IsKeyPressed(rl.KEY_C)) goal_sel = cycle(goal_sel, 1, goals.len);
        if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) choose = true;
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) back = true;

        if (@import("pads.zig").find()) |id| {
            const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) dx = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) dx = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) dy = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) dy = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) size_sel = cycle(size_sel, -1, sizes.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) size_sel = cycle(size_sel, 1, sizes.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_2)) level_sel = cycle(level_sel, -1, levels.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_2)) level_sel = cycle(level_sel, 1, levels.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) goal_sel = cycle(goal_sel, -1, goals.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP)) goal_sel = cycle(goal_sel, 1, goals.len);
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) choose = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) back = true;

            if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
        }

        jet_sel = cycle(jet_sel, dx, fleet.len);
        jet_sel = cycle(jet_sel, dy * across, fleet.len);

        backdrop.open(dt);
        theme.enterScene(theme.tag("jets", 0));

        const v = theme.view();
        const screen = theme.screenView();

        kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);

        const c = frame.chrome();
        const s = c.s;
        const top_in = theme.reveal(0);

        frame.openPage(c, 1);

        if (frame.back(c, top_in)) back = true;

        frame.heading(c, c.titleX(), if (online) "JET ROOM" else "FIGHTER JETS", "", 0, top_in);
        sky.draw(c);

        const side = c.back.x - c.card.x;
        const foot: f32 = if (v.keyed()) 72 * s else 40 * s;
        const top = c.card.y + 146 * s;
        const tall = c.card.y + c.card.height - foot - top;
        const list_w = 460 * s;
        const left = c.card.x + side;
        const grid_w = c.card.width - side * 2 - list_w - 40 * s;
        const gap = @round(14 * s);
        const lines: f32 = @ceil(@as(f32, fleet.len) / across);
        const card_w = @floor((grid_w - gap * (across - 1)) / across);
        const card_h = @floor(@min(tall * 0.185, card_w * 0.68));
        const cards_h = card_h * lines + gap * (lines - 1);
        const stage: rl.Rectangle = .{ .x = left, .y = top + 20 * s, .width = grid_w, .height = tall - cards_h - gap - 20 * s };
        const list_x = left + grid_w + 40 * s;
        const lead = theme.reveal(1).a;

        frame.text(theme.bold, air.specs[fleet[jet_sel]].name, left, top, 34 * s, grid_w, theme.fade(kit.cream, lead));
        jetstage.draw(fleet[jet_sel], stage, dt, lead);

        for (fleet, 0..) |kind, i| {
            const col: f32 = @floatFromInt(i % across);
            const line: f32 = @floatFromInt(i / across);
            const in = theme.reveal(1 + col * 0.3 + line * 0.5);
            const r = in.move(.{ .x = left + (card_w + gap) * col, .y = top + tall - cards_h + (card_h + gap) * line, .width = card_w, .height = card_h });
            const feel = theme.touched(theme.tag("jet-kind", i), kit.hit(r), kit.hovering(r));

            if (feel.click) jet_sel = i;

            jetCard(kind, r, s, i == jet_sel, feel.lit > 0.15, in.a);
        }

        const list_in = theme.reveal(2.5);

        const figures_end = figures(list_x, top, list_w, s, list_in.a);
        const size_y = figures_end + 66 * s;
        const goal_y = size_y + 46 * s + 48 * s;
        const level_y = goal_y + 46 * s + 48 * s;

        section(list_x, size_y, s, "SIDES", list_in.a);
        choice(.size, &size_sel, sizes.len, list_x, size_y, list_w, s, list_in.a);
        section(list_x, goal_y, s, "KILLS TO WIN", list_in.a);
        choice(.goal, &goal_sel, goals.len, list_x, goal_y, list_w, s, list_in.a);
        section(list_x, level_y, s, "DIFFICULTY", list_in.a);
        choice(.level, &level_sel, levels.len, list_x, level_y, list_w, s, list_in.a);

        const fly_h = 54 * s;
        const fly_in = theme.reveal(4);
        const fly_r = fly_in.move(.{ .x = list_x, .y = @max(level_y + 66 * s, top + tall - fly_h), .width = list_w, .height = fly_h });
        const fly_feel = theme.touched(theme.tag("jet-fly", 0), kit.hit(fly_r), kit.hovering(fly_r));

        if (fly_feel.click) choose = true;

        frame.slim(fly_r, s, if (online) "CREATE ROOM" else "FLY", .{ .primary = true, .icon = .play, .key = if (v.keyed()) (if (theme.pad_live) "A" else "Enter") else "", .hover = fly_feel.lit > 0.15, .list = true }, fly_in.a);

        if (v.keyed()) {
            const keys = [_]theme.Hint{
                .{ .key = if (theme.pad_live) "L3 / R3" else "V / B", .label = "Environment" },
                .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Jet" },
                .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = "Sides" },
                .{ .key = if (theme.pad_live) "X / Y" else "Z / C", .label = "Kills" },
                .{ .key = if (theme.pad_live) "LT / RT" else "R / F", .label = "Difficulty" },
                .{ .key = if (theme.pad_live) "A" else "Enter", .label = if (online) "Create room" else "Fly" },
                .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Back" },
            };

            frame.footer(c, &keys, theme.reveal(4).a);
        }

        if (std.c.getenv("DF_JETSETUPSHOT")) |shot| {
            shot_frames += 1;

            if (shot_frames == 1) jet_sel = std.fmt.parseInt(usize, std.mem.span(std.c.getenv("DF_JETPICK") orelse "0"), 10) catch 0;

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
            accept();
            rl.DisableCursor();

            return map();
        }
    }

    return null;
}
