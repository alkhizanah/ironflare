const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");

const fade = theme.fade;
const mix = theme.mix;

const slate = kit.slab;
const raised = kit.raised;
pub const paper = kit.cream;
pub const muted = kit.muted;
const amber = kit.yellow;
const line = kit.line;

const Paint = slant.Paint;
const at = frame.at;

pub fn glassCard(r: rl.Rectangle, s: f32, a: f32) void {
    const left = r.x;
    const right = r.x + r.width;
    const top = r.y;
    const bottom = top + r.height;
    const path = frame.chamfer(frame.box(r), .{ 22 * s, 8 * s, 22 * s, 8 * s });
    const cool = fade(mix(raised, muted, 0.16), 0.96 * a);
    const dark = fade(slate, 0.94 * a);
    const inset = theme.grow(r, -7 * s);
    const rim = frame.chamfer(frame.box(inset), .{ 17 * s, 5 * s, 17 * s, 5 * s });

    frame.cut(theme.offset(r, 0, 5 * s), 13 * s, fade(kit.dusk, 0.42 * a));
    slant.fill(path, .{ .from = cool, .to = dark, .a = at(left, top), .b = at(right * 0.7 + left * 0.3, bottom) });
    slant.stroke(path, @max(1, s), Paint.down(top, bottom, fade(muted, 0.65 * a), fade(line, 0.82 * a)));
    slant.stroke(rim, @max(1, s), Paint.down(top, bottom, fade(muted, 0.17 * a), fade(line, 0.36 * a)));

    const top_glint = fade(paper, 0.75 * a);
    const amber_glint = fade(mix(amber, paper, 0.3), 0.88 * a);
    rl.DrawLineEx(at(left + 4 * s, top + 18 * s), at(left + 22 * s, top), @max(1, 1.4 * s), top_glint);
    rl.DrawLineEx(at(left + 22 * s, top), at(left + 59 * s, top), @max(1, 1.4 * s), top_glint);
    rl.DrawLineEx(at(right - 49 * s, bottom), at(right - 22 * s, bottom), @max(1, 1.4 * s), amber_glint);
    rl.DrawLineEx(at(right - 22 * s, bottom), at(right - 4 * s, bottom - 18 * s), @max(1, 1.4 * s), amber_glint);
}

pub fn settingsTitle(r: rl.Rectangle, s: f32, a: f32) void {
    frame.slanted(theme.heavy, "SETTINGS", r.x + 47 * s, r.y + 55 * s, 35 * s, 320 * s, fade(paper, a));
}

pub fn sectionLine(x: f32, end: f32, y: f32, s: f32, a: f32) void {
    const thick = @max(1, s);

    slant.fill(frame.chamfer(frame.box(.{ .x = x, .y = y, .width = end - x, .height = thick }), @splat(0)), Paint.across(x, end, fade(muted, 0.48 * a), fade(line, 0.75 * a)));
}

fn glint(x: f32, end: f32, bottom: f32, s: f32, a: f32) void {
    const bright = mix(amber, paper, 0.43);
    const glow = fade(amber, 0.26 * a);
    const clear = fade(amber, 0);
    const y = bottom - s;
    const middle = x + (end - x) * 0.41;

    slant.soft(&.{ at(x + 8 * s, y - 7 * s), at(end - 8 * s, y - 7 * s), at(end, y), at(x, y) }, &.{ clear, clear, glow, glow });
    slant.soft(&.{ at(x, y - s), at(middle, y - s), at(middle, y + s), at(x, y + s) }, &.{ clear, fade(bright, a), fade(bright, a), clear });
    slant.soft(&.{ at(middle, y - s), at(end, y - s), at(end, y + s), at(middle, y + s) }, &.{ fade(bright, a), clear, clear, fade(bright, a) });
}

fn bevel(r: rl.Rectangle, s: f32, lean: f32, active: f32, hover: bool, a: f32) void {
    const bottom = r.y + r.height;
    const path = frame.chamfer(frame.leaning(r, lean), @splat(5 * s));
    const base = mix(raised, muted, if (hover) 0.32 else 0.15);
    const top = mix(base, amber, 0.06 * active);
    const foot = mix(slate, amber, 0.19 * active);
    const border_top = mix(muted, amber, 0.84 * active);
    const border_foot = mix(line, amber, active);

    slant.fill(path, Paint.down(r.y, bottom, fade(top, a), fade(foot, a)));
    slant.stroke(path, @max(1, s), Paint.down(r.y, bottom, fade(border_top, (0.42 + 0.35 * active) * a), fade(border_foot, (0.78 + 0.22 * active) * a)));

    if (active > 0) glint(r.x + 8 * s, r.x + r.width - lean - 8 * s, bottom, s, active * a);
}

const Button = struct {
    icon: ?theme.Icon = null,
    on: bool = false,
    hover: bool = false,
    fit: f32 = 1,
};

fn controlLabel(r: rl.Rectangle, s: f32, name: [:0]const u8, button: Button, size: f32, a: f32) void {
    const k = s * button.fit;
    const cy = r.y + r.height / 2;
    const color = fade(if (button.on) mix(amber, paper, 0.30) else if (button.hover) paper else muted, a);

    if (name.len == 0) {
        theme.iconWeighted(button.icon.?, r.x + r.width / 2, cy, @round(33 * s), 3 * s, color);
        return;
    }

    const mark: f32 = if (button.icon != null) 40 * k else 0;
    const word = @min(frame.width(theme.bold, name, size * k), r.width - mark - 20 * s);
    const x = r.x + (r.width - mark - word) / 2;

    if (button.icon) |icon| theme.iconWeighted(icon, x + 15 * k, cy, @round(30 * k), 2.6 * k, color);
    frame.text(theme.bold, name, x + mark, cy, size * k, word + s, color);
}

pub fn tab(r: rl.Rectangle, s: f32, name: [:0]const u8, button: Button, a: f32) void {
    bevel(r, s, 15 * s, @floatFromInt(@intFromBool(button.on)), button.hover, a);
    controlLabel(r, s, name, button, 18, a);
}

pub fn action(r: rl.Rectangle, s: f32, name: [:0]const u8, button: Button, a: f32) void {
    bevel(r, s, 0, @floatFromInt(@intFromBool(button.on)), button.hover, a);
    controlLabel(r, s, name, button, 17, a);
}

pub fn lane(r: rl.Rectangle, s: f32, glow: f32, stripe: bool, a: f32) void {
    const back = if (stripe) mix(slate, raised, 0.68) else mix(slate, raised, 0.33);

    frame.cut(r, 7 * s, fade(back, 0.94 * a));
    if (glow > 0.01) bevel(r, s, 0, 1, false, glow * a);
}

pub fn settingSlider(track: rl.Rectangle, f: f32, active: bool, s: f32, a: f32) void {
    const cy = track.y + track.height / 2;
    const w = track.width * f;
    const h = @max(2, 6 * s);
    const box: rl.Rectangle = .{ .x = track.x, .y = cy - h / 2, .width = track.width, .height = h };
    const x = track.x + w;
    const handle: f32 = if (active) 16 * s else 13 * s;

    kit.pill(box, line, a);
    if (w > 0) kit.pill(.{ .x = box.x, .y = box.y, .width = w, .height = h }, amber, a);
    frame.framed(.{ .x = x - handle / 2, .y = cy - 12 * s, .width = handle, .height = 24 * s }, 2.5 * s, @max(1, s), fade(amber, a), fade(paper, a));
}

pub fn settingToggle(right: f32, cy: f32, knob: f32, s: f32, a: f32) void {
    const w = 72 * s;
    const h = 32 * s;
    const x = right - w;
    const inset = 5 * s;
    const radius = h / 2 - inset;
    const center = x + h / 2 + knob * (w - h);

    kit.pill(.{ .x = x, .y = cy - h / 2, .width = w, .height = h }, mix(line, amber, knob), a);
    kit.pill(.{ .x = x + s, .y = cy - h / 2 + s, .width = w - 2 * s, .height = h - 2 * s }, mix(slate, mix(slate, amber, 0.37), knob), a);
    theme.dot(center, cy, radius, fade(mix(muted, amber, knob), a));
}

pub fn settingArrow(cx: f32, cy: f32, s: f32, forward: bool, hover: bool, a: f32) void {
    const side = 38 * s;
    const r: rl.Rectangle = .{ .x = cx - side / 2, .y = cy - side / 2, .width = side, .height = side };

    bevel(r, s, 0, 0, hover, a);
    theme.iconWeighted(if (forward) .chevron else .back, cx, cy, @round(24 * s), 2.9 * s, fade(if (hover) paper else muted, a));
}

pub fn header(r: rl.Rectangle, s: f32, name: [:0]const u8, a: f32) void {
    const right = r.x + r.width;
    const cy = r.y + 55 * s;

    frame.slash(right - 489 * s, r.y + 3 * s, 57 * s, 70 * s, -68 * s, fade(mix(kit.navy, kit.yellow, 0.27), a));
    frame.slash(right - 531 * s, r.y + 88 * s, 5 * s, 21 * s, -21 * s, fade(mix(kit.navy, kit.yellow, 0.2), a));
    _ = frame.title(r.x + 47 * s, cy, s, name, a);
}

fn octagon(cx: f32, cy: f32, size: f32, color: rl.Color) void {
    frame.cut(.{ .x = cx - size / 2, .y = cy - size / 2, .width = size, .height = size }, size * 0.29, color);
}

pub fn slider(track: rl.Rectangle, f: f32, active: bool, s: f32, a: f32) void {
    const cy = track.y + track.height / 2;
    const x = track.x + track.width * std.math.clamp(f, 0, 1);

    kit.pill(track, mix(kit.line, kit.muted, 0.15), a);
    kit.pill(.{ .x = track.x, .y = track.y, .width = x - track.x, .height = track.height }, kit.cream, a);
    octagon(x, cy, (if (active) @as(f32, 36) else 31) * s, fade(kit.cream, a));
}

pub fn toggle(right: f32, cy: f32, knob: f32, s: f32, a: f32) void {
    const w = 77 * s;
    const h = 39 * s;
    const edge = 4.5 * s;
    const side = h - edge * 2;
    const x = right - w;
    const y = cy - h / 2;

    kit.pill(.{ .x = x, .y = y, .width = w, .height = h }, mix(kit.line, kit.cream, knob), a);
    theme.dot(x + edge + side / 2 + (w - side - edge * 2) * knob, cy, side / 2, fade(mix(kit.cream, kit.navy, knob), a));
}

pub fn choice(mid: f32, cy: f32, room: f32, name: [:0]const u8, swatch: ?rl.Color, index: usize, count: usize, s: f32, a: f32) void {
    const mark: f32 = if (swatch != null) 36 * s else 0;
    const word = @min(frame.width(theme.bold, name, 19 * s), room - mark);
    const x = mid - (word + mark) / 2;
    const high = cy - 11 * s;
    const n: f32 = @floatFromInt(count);
    const step = @min(27 * s, room / n);
    const pip = step - 8 * s;
    const start = mid - (n * step - 8 * s) / 2;

    if (swatch) |color| theme.dot(x + 12 * s, high - s, 12 * s, fade(color, a));

    frame.text(theme.bold, name, x + mark, high, 19 * s, room - mark, fade(paper, a));

    for (0..count) |i| {
        const color = if (i == index) amber else line;

        kit.pill(.{ .x = start + @as(f32, @floatFromInt(i)) * step, .y = cy + 12 * s, .width = pip, .height = 6 * s }, color, a);
    }
}
