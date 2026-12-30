const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const fade = theme.fade;
const mix = theme.mix;

pub const paper = kit.cream;
pub const muted = kit.muted;

pub fn glassCard(r: rl.Rectangle, s: f32, a: f32) void {
    frame.card(r, s, a);
}

pub fn settingsTitle(r: rl.Rectangle, s: f32, a: f32) void {
    _ = frame.title(r.x + 37 * s, r.y + 55 * s, s, "SETTINGS", a);
}

pub fn sectionLine(x: f32, end: f32, y: f32, s: f32, a: f32) void {
    frame.rule(x, end, y, s, a);
}

pub fn tab(r: rl.Rectangle, s: f32, name: [:0]const u8, button: frame.Tab, a: f32) void {
    frame.tab(r, s, name, button, a);
}

pub fn action(r: rl.Rectangle, s: f32, name: [:0]const u8, button: frame.Tab, a: f32) void {
    if (name.len == 0) return frame.iconButton(r, s, button.icon.?, button.hover, a);

    frame.tab(r, s, name, button, a);
}

pub fn lane(r: rl.Rectangle, s: f32, glow: f32, stripe: bool, a: f32) void {
    const base = if (stripe) mix(kit.slab, kit.raised, 0.3) else kit.slab;

    frame.cut(r, 4 * s, fade(mix(base, kit.raised, glow), 0.92 * a));

    if (glow > 0.01) frame.outline(frame.controlPath(r, s, false), @max(1, 2.2 * s), fade(kit.flare, glow * a));
}

pub fn settingSlider(track: rl.Rectangle, f: f32, active: bool, s: f32, a: f32) void {
    const cy = track.y + track.height / 2;
    const w = track.width * std.math.clamp(f, 0, 1);
    const h = @max(2, 6 * s);

    kit.pill(.{ .x = track.x, .y = cy - h / 2, .width = track.width, .height = h }, kit.line, a);
    if (w > 0) kit.pill(.{ .x = track.x, .y = cy - h / 2, .width = w, .height = h }, kit.mint, a);
    theme.dot(track.x + w, cy, if (active) 13 * s else 10 * s, fade(paper, a));
}

pub fn settingToggle(right: f32, cy: f32, knob: f32, s: f32, a: f32) void {
    const w = 72 * s;
    const h = 32 * s;
    const x = right - w;

    kit.pill(.{ .x = x, .y = cy - h / 2, .width = w, .height = h }, mix(kit.line, kit.mint, knob), a);
    theme.dot(x + h / 2 + knob * (w - h), cy, 12 * s, fade(mix(paper, kit.dusk, knob), a));
}

pub const slider = settingSlider;
pub const toggle = settingToggle;

pub fn settingArrow(cx: f32, cy: f32, s: f32, forward: bool, hover: bool, a: f32) void {
    frame.arrow(cx, cy, s, forward, hover, a);
}

pub fn header(r: rl.Rectangle, s: f32, name: [:0]const u8, a: f32) void {
    _ = frame.title(r.x + 47 * s, r.y + 55 * s, s, name, a);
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
        const color = if (i == index) kit.mint else kit.line;

        kit.pill(.{ .x = start + @as(f32, @floatFromInt(i)) * step, .y = cy + 12 * s, .width = pip, .height = 6 * s }, color, a);
    }
}
