const rl = @import("raylib");
const shared = @import("shared");
const frame = @import("frame.zig");
const garage = @import("garage.zig");
const kit = @import("kit.zig");
const livery = @import("livery.zig");
const settings = @import("settings.zig");
const settingsart = @import("settingsart.zig");
const theme = @import("theme.zig");

fn select(id: usize) void {
    if (id == livery.current()) return;
    livery.select(@intCast(id));
    settings.save();
}

fn cycle(delta: i32) void {
    if (delta != 0) select(@intCast(@mod(@as(i32, livery.current()) + delta, @as(i32, livery.count))));
}

fn chip(r: rl.Rectangle, i: usize, on: bool, hover: bool, a: f32) void {
    const rgb = livery.swatches[i];
    const base: rl.Color = .{ .r = rgb[0], .g = rgb[1], .b = rgb[2], .a = 255 };
    const stripe = switch (i) {
        1 => kit.navy,
        2 => kit.dusk,
        3 => kit.mint,
        else => theme.mix(base, kit.cream, 0.5),
    };
    const k = r.height / 48;
    const edge = if (on) kit.cream else if (hover) kit.mint else kit.line;
    frame.framed(r, 6 * k, (if (on) @as(f32, 3) else 1.5) * k, theme.fade(edge, a), theme.fade(base, a));
    const x = r.x + r.width * 0.32;
    const y = r.y + 4 * k;
    const h = r.height - 8 * k;
    frame.shape(&.{ frame.at(x, y), frame.at(x + 10 * k, y), frame.at(x - 4 * k, y + h), frame.at(x - 14 * k, y + h) }, theme.fade(stripe, a));
    if (on) {
        const cx = r.x + r.width * 0.65;
        const cy = r.y + r.height * 0.5;
        theme.dot(cx, cy, 13 * k, theme.fade(kit.dusk, a));
        theme.iconWeighted(.check, cx, cy, 18 * k, 2.5 * k, theme.fade(kit.cream, a));
    }
}

pub fn bar(r: rl.Rectangle, s: f32, step: bool, a: f32) void {
    if (step) cycle(1);
    const pitch = @min(r.width * 0.2, @max(74 * s, kit.reach(theme.view())));
    const left = r.x + r.width - pitch * @as(f32, @floatFromInt(livery.count));
    const room = left - r.x - 10 * s;
    for (0..livery.count) |i| {
        const x = left + @as(f32, @floatFromInt(i)) * pitch;
        const hit: rl.Rectangle = .{ .x = x, .y = r.y, .width = pitch, .height = r.height };
        const control = kit.hit(hit);
        if (theme.press(theme.tag("paint-chip", i), .{ .x = x, .width = pitch, .y = control.y, .height = control.height })) select(i);
    }
    const active = livery.current();
    frame.text(theme.body, "Car skin", r.x, r.y + r.height * 0.25, 14 * s, room, theme.fade(kit.muted, a));
    frame.text(theme.bold, livery.names[active], r.x, r.y + r.height * 0.71, 19 * s, room, theme.fade(kit.cream, a));
    for (0..livery.count) |i| {
        const x = left + @as(f32, @floatFromInt(i)) * pitch;
        const h = @min(r.height - 4 * s, pitch * 0.67);
        const box: rl.Rectangle = .{ .x = x + 4 * s, .y = r.y + (r.height - h) / 2, .width = pitch - 8 * s, .height = h };
        chip(box, i, i == active, kit.hovering(box), a);
    }
}

pub fn eligible(kind: usize) bool {
    const spec = shared.vehicle.specs[kind];
    return spec.open and spec.class == .car;
}

fn turn(kind: usize, delta: i32) usize {
    if (delta == 0) return kind;
    var at: i32 = @intCast(kind);
    for (0..shared.vehicle.count) |_| {
        at = @mod(at + delta, @as(i32, shared.vehicle.count));
        if (eligible(@intCast(at))) return @intCast(at);
    }
    return kind;
}

pub fn shop(row: rl.Rectangle, preview: rl.Rectangle, kind: *usize, dx: i32, dy: i32, s: f32, a: f32) void {
    cycle(dy);
    const step = row.height + 8 * s;
    for (0..livery.count) |i| {
        var r = row;
        r.y += @as(f32, @floatFromInt(i)) * step;
        if (theme.press(theme.tag("shop-paint", i), r)) select(i);
    }
    const active = livery.current();
    for (livery.names, 0..) |name, i| {
        var r = row;
        r.y += @as(f32, @floatFromInt(i)) * step;
        const on = i == active;
        const hover = kit.hovering(r);
        const cy = r.y + r.height * 0.5;
        settingsart.lane(r, s, if (on) 1 else if (hover) 0.45 else 0, i % 2 == 0, a);
        chip(.{ .x = r.x + 14 * s, .y = cy - 21 * s, .width = 60 * s, .height = 42 * s }, i, on, hover, a);
        frame.text(theme.bold, name, r.x + 92 * s, cy, 20 * s, r.width - 108 * s, theme.fade(kit.cream, a));
    }
    settingsart.glassCard(preview, s, a);
    const side = row.height;
    const y = preview.y + preview.height - side;
    const cx = preview.x + preview.width / 2;
    const cy = y + side / 2;
    const gap = 146 * s;
    var change = dx;
    for (0..2) |i| {
        const hit: rl.Rectangle = .{ .x = if (i == 0) cx - gap - side else cx + gap, .y = y, .width = side, .height = side };
        if (theme.press(theme.tag("shop-car", i), hit)) change = if (i == 0) -1 else 1;
        frame.arrow(hit.x + side / 2, cy, 1.2 * s, i == 1, kit.hovering(hit), a);
    }
    kind.* = turn(kind.*, change);
    const area: rl.Rectangle = .{ .x = preview.x + 14 * s, .y = preview.y + 92 * s, .width = preview.width - 28 * s, .height = preview.height - side - 92 * s };
    const dt = @min(rl.GetFrameTime(), 0.05);
    garage.frame(kind.*, dt);
    garage.preview(kind.*, area, dt, 0, a);
    frame.text(theme.bold, livery.names[active], preview.x + 24 * s, preview.y + 36 * s, 26 * s, preview.width - 48 * s, theme.fade(kit.cream, a));
    frame.text(theme.body, "Equipped on all road cars", preview.x + 24 * s, preview.y + 68 * s, 16 * s, preview.width - 48 * s, theme.fade(kit.mint, a));
    frame.centred(theme.bold, shared.vehicle.specs[kind.*].name, cx, cy, 22 * s, 2 * gap, theme.fade(kit.cream, a));
}
