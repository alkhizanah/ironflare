const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const ui = @import("ui.zig");
const kit = @import("kit.zig");

const Tab = enum { foot, court, sword, bike, car };

const tab_names = [_][:0]const u8{ "Foot", "Badminton", "Sword", "Bike", "Car" };
const pause_slot = @backingInt(touch.Button.pause);
const size_min: f32 = 0.6;
const size_max: f32 = 1.6;
const alpha_min: f32 = 0.2;
const snap_mm: f32 = 1.5;

fn placeOf(t: Tab) touch.Place {
    return switch (t) {
        .foot => .foot,
        .court => .court,
        .sword => .sword,
        .bike => .autobike,
        .car => .autoracecar,
    };
}

var path_buf: [512]u8 = undefined;

fn path() ?[:0]const u8 {
    if (assets.mobile) return "/data/data/com.dronefire.game/files/touchlayout.ini";
    return settings.configFile(&path_buf, "touchlayout.ini");
}
fn slotOf(name: []const u8) ?usize {
    if (std.mem.eql(u8, name, "stick")) return std.enums.values(touch.Button).len;

    const b = std.meta.stringToEnum(touch.Button, name) orelse return null;

    return @backingInt(b);
}

fn slotName(i: usize) []const u8 {
    if (i == std.enums.values(touch.Button).len) return "stick";

    return @tagName(std.enums.values(touch.Button)[i]);
}

pub fn load() void {
    const file = path() orelse return;

    if (!rl.FileExists(file.ptr)) return;

    const data = rl.LoadFileText(file.ptr);

    if (data == null) return;

    defer rl.UnloadFileText(data);

    const text: [*:0]const u8 = @ptrCast(data);
    var lines = std.mem.splitScalar(u8, std.mem.sliceTo(text, 0), '\n');
    var marked = false;
    var separate_jump = false;
    var footed = false;

    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \r\t");

        if (std.mem.eql(u8, line, foot_mark)) marked = true;
        if (std.mem.eql(u8, line, jump_mark)) separate_jump = true;

        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;
        const dot = std.mem.indexOfScalar(u8, line[0..eq], '.') orelse continue;
        const place = std.meta.stringToEnum(touch.Place, line[0..dot]) orelse continue;

        if (place == .foot) footed = true;

        const name = line[dot + 1 .. eq];
        const control = if (place != .foot) name else if (!separate_jump and std.mem.eql(u8, name, "jump")) "jet_ascend" else if (std.mem.eql(u8, name, "swap") or std.mem.eql(u8, name, "jetpack")) "jet_descend" else if (std.mem.eql(u8, name, "skid") or std.mem.eql(u8, name, "sprint")) "jump" else name;
        const slot = slotOf(control) orelse continue;
        var parts = std.mem.splitScalar(u8, line[eq + 1 ..], ',');
        var v: [4]f32 = .{ 0, 0, 1, 1 };

        for (&v) |*x| x.* = std.fmt.parseFloat(f32, std.mem.trim(u8, parts.next() orelse break, " ")) catch x.*;

        touch.tweaks[@backingInt(place)][slot] = .{
            .dx = std.math.clamp(v[0], -200, 200),
            .dy = std.math.clamp(v[1], -200, 200),
            .size = std.math.clamp(v[2], size_min, size_max),
            .alpha = std.math.clamp(v[3], alpha_min, 1),
        };
    }

    touch.legacy_foot = footed and !marked;
    touch.relayout();
}

const foot_mark = "foot=poxel";
const jump_mark = "foot_jump=1";

fn save() void {
    const file = path() orelse return;
    var buf: [8192]u8 = undefined;
    var len = (std.fmt.bufPrint(&buf, "{s}\n", .{jump_mark}) catch return).len;

    if (!touch.legacy_foot) {
        const mark = std.fmt.bufPrint(buf[len..], "{s}\n", .{foot_mark}) catch return;

        len += mark.len;
    }

    for (std.enums.values(touch.Place)) |place| {
        for (touch.tweaks[@backingInt(place)], 0..) |t, i| {
            if (t.dx == 0 and t.dy == 0 and t.size == 1 and t.alpha == 1) continue;

            const line = std.fmt.bufPrint(buf[len..], "{s}.{s}={d:.2},{d:.2},{d:.2},{d:.2}\n", .{ @tagName(place), slotName(i), t.dx, t.dy, t.size, t.alpha }) catch return;

            len += line.len;
        }
    }

    if (len >= buf.len) return;

    buf[len] = 0;
    _ = rl.SaveFileText(file.ptr, @ptrCast(&buf));
}

const Pointer = struct { down: bool, at: rl.Vector2 };

fn pointer() Pointer {
    if (rl.GetTouchPointCount() > 0) return .{ .down = true, .at = rl.GetTouchPosition(0) };

    return .{ .down = !assets.mobile and rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT), .at = rl.GetMousePosition() };
}

const Ui = struct {
    tabs: [tab_names.len]rl.Rectangle,
    reset: rl.Rectangle,
    done: rl.Rectangle,
    keys: [6]rl.Rectangle,
};

const key_names = [_][:0]const u8{ "Size -", "Size +", "Fade -", "Fade +", "Default", "Close" };

const Look = enum { normal, on, primary };

fn panel(w: f32, mm: f32) Ui {
    const v = theme.view();
    const bh = kit.control(v, .sm);
    const bw = @max(v.sp(144), 18 * mm);
    const kw = @max(v.sp(112), 12 * mm);
    const between = kit.tight(v);
    const edge = kit.group(v);
    const top = @max(edge, v.top - v.sp(16));
    var out: Ui = undefined;

    for (&out.tabs, 0..) |*r, i| r.* = .{ .x = @round(w / 2 - 2.5 * bw - 2 * between + @as(f32, @floatFromInt(i)) * (bw + between)), .y = top, .width = bw, .height = bh };

    out.reset = .{ .x = w - edge - 2 * bw - between, .y = top, .width = bw, .height = bh };
    out.done = .{ .x = w - edge - bw, .y = top, .width = bw, .height = bh };

    for (&out.keys, 0..) |*r, i| r.* = .{ .x = @round(w / 2 - 3 * kw - 2.5 * between + @as(f32, @floatFromInt(i)) * (kw + between)), .y = top + bh + between, .width = kw, .height = bh };

    return out;
}

fn hit(r: rl.Rectangle, p: rl.Vector2) bool {
    return rl.CheckCollisionPointRec(p, r);
}

fn chip(r: rl.Rectangle, label: [:0]const u8, look: Look) void {
    const v = theme.view();
    const face = switch (look) {
        .normal => kit.raised,
        .on => kit.line,
        .primary => kit.flare,
    };

    kit.rounded(r, kit.radius(v), face, 1);
    kit.writeCenter(.label, label, r.x + r.width / 2, r.y + r.height / 2, r.width - kit.group(v) * 2, if (look == .primary) kit.dusk else if (look == .normal) kit.muted else kit.cream, 1);
}

fn footY(h: f32) f32 {
    const v = theme.view();

    return @round(h - kit.pad(v) - kit.cap(v, .body) / 2);
}

fn circleOf(l: touch.Layout, slot: usize) ?touch.Circle {
    if (slot == std.enums.values(touch.Button).len) return if (l.stick_on) .{ .x = l.stick.x, .y = l.stick.y, .r = touch.stickBase(l) } else null;

    return l.buttons[slot];
}

fn overlaps(l: touch.Layout, slot: usize) bool {
    const a = circleOf(l, slot) orelse return false;

    for (0..std.enums.values(touch.Button).len + 1) |other| {
        if (other == slot or other == pause_slot) continue;

        const b = circleOf(l, other) orelse continue;

        if (std.math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r) return true;
    }

    return false;
}

pub fn run() void {
    var tab: Tab = .foot;
    var selected: ?usize = null;
    var dragging = false;
    var was = false;
    var last: rl.Vector2 = .{};
    var grab: [2]f32 = .{ 0, 0 };

    defer {
        touch.editing = null;
        touch.relayout();
        save();
    }

    while (!rl.WindowShouldClose()) {
        const w: f32 = @floatFromInt(rl.GetScreenWidth());
        const h: f32 = @floatFromInt(rl.GetScreenHeight());
        const mm = touch.pxPerMm();
        const place = placeOf(tab);
        const list = &touch.tweaks[@backingInt(place)];
        const p = pointer();
        const pressed = p.down and !was;
        const bar = panel(w, mm);

        touch.preview(place);

        const l = touch.layout(w, h);

        if (pressed) {
            dragging = false;

            if (hit(bar.done, p.at)) return;

            if (hit(bar.reset, p.at)) {
                list.* = @splat(.{});
                selected = null;

                if (place == .foot) {
                    touch.legacy_foot = false;
                    touch.relayout();
                }
            } else if (selected != null and hit(bar.keys[0], p.at)) {
                list[selected.?].size = @max(size_min, list[selected.?].size - 0.1);
            } else if (selected != null and hit(bar.keys[1], p.at)) {
                list[selected.?].size = @min(size_max, list[selected.?].size + 0.1);
            } else if (selected != null and hit(bar.keys[2], p.at)) {
                list[selected.?].alpha = @max(alpha_min, list[selected.?].alpha - 0.1);
            } else if (selected != null and hit(bar.keys[3], p.at)) {
                list[selected.?].alpha = @min(1, list[selected.?].alpha + 0.1);
            } else if (selected != null and hit(bar.keys[4], p.at)) {
                list[selected.?] = .{};
            } else if (selected != null and hit(bar.keys[5], p.at)) {
                selected = null;
            } else {
                var picked: ?usize = null;

                for (bar.tabs, 0..) |r, i| {
                    if (hit(r, p.at)) {
                        tab = @fromBackingInt(@intCast(i));
                        selected = null;
                        picked = std.enums.values(touch.Button).len + 1;
                    }
                }

                if (picked == null) {
                    var best: f32 = 1e9;

                    for (0..std.enums.values(touch.Button).len + 1) |slot| {
                        if (slot == pause_slot) continue;

                        const c = circleOf(l, slot) orelse continue;
                        const d = std.math.hypot(p.at.x - c.x, p.at.y - c.y) - c.r;

                        if (d < 1.5 * mm and d < best) {
                            best = d;
                            picked = slot;
                        }
                    }

                    selected = picked;

                    if (picked) |slot| {
                        dragging = true;
                        last = p.at;
                        grab = .{ list[slot].dx, list[slot].dy };
                    }
                }
            }
        }

        if (dragging and p.down) {
            const slot = selected.?;

            grab[0] += (p.at.x - last.x) / mm;
            grab[1] -= (p.at.y - last.y) / mm;
            last = p.at;
            list[slot].dx = @round(grab[0] * 2) / 2;
            list[slot].dy = @round(grab[1] * 2) / 2;

            const moved = touch.layout(w, h);
            const c = circleOf(moved, slot).?;

            for (0..std.enums.values(touch.Button).len + 1) |other| {
                if (other == slot or other == pause_slot) continue;

                const o = circleOf(moved, other) orelse continue;

                if (@abs(o.x - c.x) < snap_mm * mm) list[slot].dx += (o.x - c.x) / mm;
                if (@abs(o.y - c.y) < snap_mm * mm) list[slot].dy -= (o.y - c.y) / mm;
            }

            const edge = 2 * mm;

            if (c.x - c.r < edge) list[slot].dx += (edge - c.x + c.r) / mm;
            if (c.x + c.r > w - edge) list[slot].dx -= (c.x + c.r - w + edge) / mm;
            if (c.y - c.r < edge) list[slot].dy -= (edge - c.y + c.r) / mm;
            if (c.y + c.r > h - edge) list[slot].dy += (c.y + c.r - h + edge) / mm;
        }

        if (!p.down) dragging = false;

        was = p.down;

        const shown = touch.layout(w, h);
        var clash = false;

        rl.BeginDrawing();
        rl.ClearBackground(kit.slab);

        var gx: f32 = 0;

        while (gx < w) : (gx += 5 * mm) rl.DrawLineV(.{ .x = gx, .y = 0 }, .{ .x = gx, .y = h }, theme.fade(kit.cream, 0.05));

        var gy: f32 = h;

        while (gy > 0) : (gy -= 5 * mm) rl.DrawLineV(.{ .x = 0, .y = gy }, .{ .x = w, .y = gy }, theme.fade(kit.cream, 0.05));

        var preview: touch.Touch = .{};

        preview.draw(theme.body, w, h);

        for (0..std.enums.values(touch.Button).len + 1) |slot| {
            if (slot == pause_slot) continue;

            const c = circleOf(shown, slot) orelse continue;

            if (overlaps(shown, slot)) {
                clash = true;
                rl.DrawRing(.{ .x = c.x, .y = c.y }, c.r + 0.3 * mm, c.r + 0.8 * mm, 0, 360, 48, kit.red);
            }

            if (selected == slot) rl.DrawRing(.{ .x = c.x, .y = c.y }, c.r + 1 * mm, c.r + 1.6 * mm, 0, 360, 48, kit.flare);
        }

        if (selected) |slot| {
            if (circleOf(shown, slot)) |c| {
                for (0..std.enums.values(touch.Button).len + 1) |other| {
                    if (other == slot or other == pause_slot) continue;

                    const o = circleOf(shown, other) orelse continue;

                    if (@abs(o.x - c.x) < 0.5) rl.DrawLineV(.{ .x = c.x, .y = 0 }, .{ .x = c.x, .y = h }, theme.fade(kit.mint, 0.65));
                    if (@abs(o.y - c.y) < 0.5) rl.DrawLineV(.{ .x = 0, .y = c.y }, .{ .x = w, .y = c.y }, theme.fade(kit.mint, 0.65));
                }
            }

            const t = list[slot];
            var note_buf: [64]u8 = undefined;
            const note = std.fmt.bufPrintSentinel(&note_buf, "{s}  size {d:.0}%  opacity {d:.0}%", .{ slotName(slot), t.size * 100, t.alpha * 100 }, 0) catch "";

            kit.writeCenter(.label, note, w / 2, footY(h) - kit.lead(theme.view(), .body), w, kit.cream, 1);

            for (bar.keys, 0..) |r, i| chip(r, key_names[i], .normal);
        }

        for (bar.tabs, 0..) |r, i| chip(r, tab_names[i], if (@backingInt(tab) == i) .on else .normal);

        chip(bar.reset, "Reset", .normal);
        chip(bar.done, "Done", .primary);

        const hint: [:0]const u8 = if (clash) "Red rings overlap: move them apart" else if (selected == null) "Tap a control to move it, resize it or fade it" else "Drag to move. It snaps to lines of other controls";

        kit.writeCenter(.body, hint, w / 2, footY(h), w, if (clash) kit.red else kit.muted, 1);
        rl.EndDrawing();
    }
}
