const std = @import("std");
const rl = @import("raylib");
const art = @import("settingsart.zig");
const binds = @import("binds.zig");
const bindset = @import("bindset.zig");
const frame = @import("frame.zig");
const kit = @import("kit.zig");
const sound = @import("audio.zig");
const theme = @import("theme.zig");

const Action = bindset.Action;
const Device = bindset.Device;
const Group = bindset.Group;

const groups = std.enums.values(Group);
const Focus = enum { groups, slots, reset };
const Slot = struct { row: usize, side: u1 };

var focus: Focus = .groups;
var group: usize = 0;
var picked: Slot = .{ .row = 0, .side = 0 };
var capturing = false;
var device: Device = .keys;
var scroll: f32 = 0;
var target: f32 = 0;
var clock: f32 = 0;
var note_left: f32 = 0;
var note_buf: [128]u8 = undefined;
var note: [:0]const u8 = "";

pub fn busy() bool {
    return capturing;
}

pub fn enter() void {
    focus = .groups;
    picked = .{ .row = 0, .side = 0 };
    capturing = false;
    scroll = 0;
    target = 0;
    note_left = 0;
}

pub const Move = struct {
    vert: i32 = 0,
    horiz: i32 = 0,
    activate: bool = false,
    clear: bool = false,
    reset: bool = false,
    cancel: bool = false,
};

pub fn update(area: rl.Rectangle, s: f32, move: Move, pad: ?c_int, dt: f32) void {
    binds.sample(pad, dt);

    clock += dt;
    note_left = @max(0, note_left - dt);

    if (capturing) {
        capture(move.cancel);

        return;
    }

    device = if (theme.pad_live) .pad else .keys;

    steer(move);

    if (move.reset) resetGroup();
    if (move.clear and focus == .slots) clear();
    if (move.activate) activate();

    const moved = move.vert != 0 or move.horiz != 0;

    pointer(area, s);

    if (moved and focus == .slots) follow(area, s);

    target = std.math.clamp(target, 0, overflow(area, s));
    scroll += (target - scroll) * @min(1, dt * 18);
}

fn capture(cancel: bool) void {
    if (cancel) {
        capturing = false;
        sound.ui(.back);

        return;
    }

    const b = binds.caught(device) orelse return;
    const a = actionAt(picked.row) orelse return;
    const lost = binds.set.assign(device, a, picked.side, b);

    capturing = false;
    sound.ui(.click);

    if (lost) |other| {
        const bare = !binds.set.first(device, other).bound();
        const left: []const u8 = if (!bare) "" else if (device == .pad) ", which has no button now" else ", which has no key now";

        say("{s} taken from {s}{s}", .{ bindset.name(b), other.info().label, left });
    } else {
        note_left = 0;
    }
}

fn say(comptime fmt: []const u8, args: anytype) void {
    note = std.fmt.bufPrintSentinel(&note_buf, fmt, args, 0) catch "";
    note_left = 6;
}

fn actionAt(row: usize) ?Action {
    var i: usize = 0;

    for (std.enums.values(Action)) |a| {
        if (a.group() != groups[group]) continue;
        if (i == row) return a;

        i += 1;
    }

    return null;
}

fn total() usize {
    var n: usize = 0;

    for (std.enums.values(Action)) |a| n += @intFromBool(a.group() == groups[group]);

    return n;
}

fn steer(move: Move) void {
    const n = total();

    if (move.vert == 0 and move.horiz == 0) return;

    sound.ui(.hover);

    switch (focus) {
        .groups => {
            if (move.vert != 0) setGroup(@intCast(@mod(@as(i32, @intCast(group)) + move.vert, @as(i32, groups.len))));
            if (move.horiz > 0) focus = .slots;
        },
        .reset => {
            if (move.vert > 0) focus = .slots;
            if (move.horiz < 0) focus = .groups;
        },
        .slots => {
            if (move.vert > 0 and picked.row + 2 < n) picked.row += 2;

            if (move.vert < 0) {
                if (picked.row < 2) focus = .reset else picked.row -= 2;
            }

            if (move.horiz > 0) {
                if (picked.side == 0) {
                    picked.side = 1;
                } else if (picked.row % 2 == 0 and picked.row + 1 < n) {
                    picked = .{ .row = picked.row + 1, .side = 0 };
                }
            }

            if (move.horiz < 0) {
                if (picked.side == 1) {
                    picked.side = 0;
                } else if (picked.row % 2 == 1) {
                    picked = .{ .row = picked.row - 1, .side = 1 };
                } else {
                    focus = .groups;
                }
            }
        },
    }
}

fn setGroup(i: usize) void {
    group = i;
    picked = .{ .row = 0, .side = 0 };
    scroll = 0;
    target = 0;
    note_left = 0;
}

fn activate() void {
    switch (focus) {
        .groups => focus = .slots,
        .reset => resetGroup(),
        .slots => {
            capturing = true;
            clock = 0;
            note_left = 0;
            sound.ui(.click);
        },
    }
}

fn clear() void {
    const a = actionAt(picked.row) orelse return;

    binds.set.clear(device, a, picked.side);
    note_left = 0;
    sound.ui(.click);
}

fn resetGroup() void {
    binds.set.resetGroup(device, groups[group]);
    sound.ui(.click);
    say("{s} is back to the default {s}", .{ groups[group].name(), if (device == .pad) @as([]const u8, "buttons") else "keys" });
}

fn pointer(area: rl.Rectangle, s: f32) void {
    const at = rl.GetMousePosition();
    const click = rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT);
    const body = bodyRect(area, s);

    if (rl.CheckCollisionPointRec(at, body)) target -= rl.GetMouseWheelMove() * 96 * s;
    if (!click) return;

    for (0..groups.len) |i| {
        if (!rl.CheckCollisionPointRec(at, groupRect(area, s, i))) continue;

        focus = .groups;
        setGroup(i);
        sound.ui(.click);

        return;
    }

    if (rl.CheckCollisionPointRec(at, resetRect(area, s))) return resetGroup();
    if (!rl.CheckCollisionPointRec(at, body)) return;

    for (0..total()) |row| {
        for (0..2) |side| {
            if (!rl.CheckCollisionPointRec(at, slotRect(rowRect(area, s, row), s, side))) continue;

            focus = .slots;
            picked = .{ .row = row, .side = @intCast(side) };
            activate();

            return;
        }
    }
}

fn overflow(area: rl.Rectangle, s: f32) f32 {
    const lines: f32 = @floatFromInt((total() + 1) / 2);

    return @max(0, lines * pitch(area, s) - 6 * s - bodyRect(area, s).height);
}

fn follow(area: rl.Rectangle, s: f32) void {
    const body = bodyRect(area, s);
    const top = @as(f32, @floatFromInt(picked.row / 2)) * pitch(area, s);

    target = std.math.clamp(target, top + pitch(area, s) - 6 * s - body.height, top);
}

fn pitch(area: rl.Rectangle, s: f32) f32 {
    const room = bodyRect(area, s).height + 6 * s;

    return room / @max(1, @round(room / (54 * s)));
}

fn listWidth(s: f32) f32 {
    return 210 * s;
}

fn groupRect(area: rl.Rectangle, s: f32, i: usize) rl.Rectangle {
    const step = (area.height + 5 * s) / @as(f32, @floatFromInt(groups.len));

    return .{ .x = area.x, .y = @round(area.y + step * @as(f32, @floatFromInt(i))), .width = listWidth(s), .height = @round(step - 5 * s) };
}

fn resetRect(area: rl.Rectangle, s: f32) rl.Rectangle {
    const w = frame.width(theme.bold, "Reset group", 15 * s) + 36 * s;

    return .{ .x = area.x + area.width - w, .y = area.y, .width = w, .height = 38 * s };
}

fn bodyRect(area: rl.Rectangle, s: f32) rl.Rectangle {
    const x = area.x + listWidth(s) + 24 * s;
    const y = area.y + 50 * s;

    return .{ .x = x, .y = y, .width = area.x + area.width - x, .height = area.y + area.height - y };
}

fn rowRect(area: rl.Rectangle, s: f32, i: usize) rl.Rectangle {
    const body = bodyRect(area, s);
    const gutter = 20 * s;
    const bar: f32 = if (overflow(area, s) > 0) 18 * s else 0;
    const w = (body.width - gutter - bar) / 2;
    const col: f32 = @floatFromInt(i % 2);
    const line: f32 = @floatFromInt(i / 2);

    return .{ .x = body.x + (w + gutter) * col, .y = @round(body.y + line * pitch(area, s) - scroll), .width = w, .height = @round(pitch(area, s) - 6 * s) };
}

fn slotRect(row: rl.Rectangle, s: f32, side: usize) rl.Rectangle {
    const w = @min(136 * s, row.width * 0.26);
    const inset = 6 * s;
    const right: f32 = @floatFromInt(1 - side);

    return .{ .x = row.x + row.width - inset - w - (w + inset) * right, .y = row.y + inset, .width = w, .height = row.height - 2 * inset };
}

pub fn draw(area: rl.Rectangle, s: f32, a: f32) void {
    for (groups, 0..) |g, i| {
        const r = groupRect(area, s, i);
        const on = i == group;
        const ink = if (on) kit.dusk else kit.cream;

        frame.controlFace(r, s, on, kit.hovering(r), a * @as(f32, if (on) 1 else 0.55));
        frame.text(theme.bold, g.name(), r.x + 18 * s, r.y + r.height / 2, 17 * s, r.width - 36 * s, theme.fade(ink, a));

        if (on and focus == .groups and !kit.mousing) frame.outline(frame.controlPath(r, s, true), @max(1, 2.5 * s), theme.fade(kit.cream, a));
    }

    drawHead(area, s, a);

    const body = bodyRect(area, s);

    rl.BeginScissorMode(@intFromFloat(body.x - 3 * s), @intFromFloat(body.y - 3 * s), @intFromFloat(body.width + 6 * s), @intFromFloat(body.height + 6 * s));
    defer rl.EndScissorMode();

    for (0..total()) |i| drawRow(area, s, i, a);

    const over = overflow(area, s);

    if (over <= 0) return;

    const whole = over + body.height;
    const thumb = body.height * body.height / whole;

    kit.pill(.{ .x = body.x + body.width - 6 * s, .y = body.y + (body.height - thumb) * scroll / over, .width = 6 * s, .height = thumb }, kit.line, a);
}

fn drawHead(area: rl.Rectangle, s: f32, a: f32) void {
    const body = bodyRect(area, s);
    const reset = resetRect(area, s);
    const cy = reset.y + reset.height / 2;
    const name: [:0]const u8 = if (device == .pad) "Controller" else "Keyboard and mouse";
    const after = body.x + 4 * s + frame.width(theme.bold, name, 17 * s) + 26 * s;
    const waiting: [:0]const u8 = if (device == .pad) "Press a button, Start to cancel" else "Press a key, a mouse button or turn the wheel. Esc cancels";
    const line: [:0]const u8 = if (capturing) waiting else if (note_left > 0) note else "";

    frame.text(theme.bold, name, body.x + 4 * s, cy, 17 * s, body.width, theme.fade(kit.cream, a));

    if (line.len > 0) frame.text(theme.body, line, after, cy, 15 * s, reset.x - after - 20 * s, theme.fade(if (capturing) kit.cream else kit.muted, a));

    frame.controlFace(reset, s, false, kit.hovering(reset), a);
    frame.centred(theme.bold, "Reset group", reset.x + reset.width / 2, cy, 15 * s, reset.width, theme.fade(kit.cream, a));

    if (focus == .reset and !capturing) frame.outline(frame.controlPath(reset, s, false), @max(1, 2.5 * s), theme.fade(kit.flare, a));
}

fn drawRow(area: rl.Rectangle, s: f32, i: usize, a: f32) void {
    const action = actionAt(i) orelse return;
    const body = bodyRect(area, s);
    const r = rowRect(area, s, i);

    if (r.y > body.y + body.height or r.y + r.height < body.y) return;

    const slots = binds.set.get(device, action);
    const cy = r.y + r.height / 2;
    const left = slotRect(r, s, 0).x;

    art.lane(r, s, 0, (i / 2) % 2 == 1, a);
    frame.text(theme.bold, action.info().label, r.x + 18 * s, cy, 17 * s, left - r.x - 30 * s, theme.fade(kit.cream, a));

    for (slots, 0..) |b, side| {
        const slot = slotRect(r, s, side);
        const on = focus == .slots and picked.row == i and picked.side == side;
        const waiting = on and capturing;
        const face = if (waiting) kit.flare else kit.navy;
        const lit = theme.mix(face, kit.cream, if (!waiting and kit.hovering(slot)) 0.14 else 0);
        const ink = if (waiting) kit.dusk else if (b.bound()) kit.cream else kit.muted;
        const word: [:0]const u8 = if (waiting) "Press" else if (b.bound()) binds.slotName(action, device, b) else if (side == 0 and device == .pad and binds.steered(action)) "LS" else "None";
        const strength: f32 = if (waiting) 0.72 + 0.28 * @cos(clock * 5) else if (b.bound()) 1 else 0.6;

        frame.cut(slot, 5 * s, theme.fade(lit, a * (if (waiting) strength else 1)));
        frame.centred(theme.bold, word, slot.x + slot.width / 2, slot.y + slot.height / 2, 15 * s, slot.width - 16 * s, theme.fade(ink, a * (if (waiting) 1 else strength)));

        if (on and !waiting) frame.outline(frame.chamfer(frame.box(slot), @splat(5 * s)), @max(1, 2.5 * s), theme.fade(kit.flare, a));
    }
}

const key_hints = [_]kit.Hint{
    .{ .key = "Arrows", .label = "Select" },
    .{ .key = "Enter", .label = "Change" },
    .{ .key = "Delete", .label = "Clear" },
    .{ .key = "Q / E", .label = "Tabs" },
    .{ .key = "Esc", .label = "Back" },
};

const pad_hints = [_]kit.Hint{
    .{ .key = "D-pad", .label = "Select" },
    .{ .key = "A", .label = "Change" },
    .{ .key = "X", .label = "Clear" },
    .{ .key = "Y", .label = "Reset group" },
    .{ .key = "LB / RB", .label = "Tabs" },
    .{ .key = "B", .label = "Back" },
};

const key_wait = [_]kit.Hint{.{ .key = "Esc", .label = "Cancel" }};
const pad_wait = [_]kit.Hint{.{ .key = "Start", .label = "Cancel" }};

pub fn hints() []const kit.Hint {
    if (capturing) return if (device == .pad) &pad_wait else &key_wait;

    return if (device == .pad) &pad_hints else &key_hints;
}
