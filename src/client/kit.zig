const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const rgba = @import("ui.zig").rgba;

const View = theme.View;
const fade = theme.fade;

pub const dusk = rgba(8, 25, 39, 255);
pub const navy = rgba(28, 52, 72, 255);
pub const slab = rgba(38, 65, 86, 255);
pub const raised = rgba(52, 84, 106, 255);
pub const line = rgba(76, 107, 127, 255);
pub const cream = rgba(255, 247, 232, 255);
pub const muted = rgba(190, 210, 220, 255);
pub const faint = rgba(139, 164, 180, 255);
pub const flare = rgba(255, 88, 44, 255);
pub const mint = rgba(125, 228, 210, 255);
pub const red = rgba(246, 66, 73, 255);
pub const yellow = rgba(255, 197, 94, 255);
pub const ally = rgba(87, 163, 255, 255);

pub const Type = theme.Type;

pub const Control = enum { sm, md, lg };

pub const State = enum { normal, selected, disabled };

pub const Button = struct {
    state: State = .normal,
    primary: bool = false,
    icon: ?theme.Icon = null,
    left: bool = false,
    text: Type = .label,
    radius: f32 = 0,
    ghost: bool = false,
};

pub const Axis = enum { across, down };

pub const Hint = theme.Hint;

pub const Stat = struct {
    label: [:0]const u8,
    value: [:0]const u8,
    icon: ?theme.Icon = null,
    color: rl.Color = cream,
};

pub fn size(v: View, t: Type) f32 {
    return theme.typeSize(v, t);
}

pub fn face(t: Type) rl.Font {
    return theme.typeFont(t);
}

pub fn cap(v: View, t: Type) f32 {
    return theme.typeCap(v, t);
}

pub fn lead(v: View, t: Type) f32 {
    return theme.typeLead(v, t);
}

pub fn pairGap(v: View, upper: Type, str: []const u8) f32 {
    return theme.gapAfter(str, size(v, upper));
}

pub fn pairHeight(v: View, upper: Type, lower: Type, str: []const u8) f32 {
    return cap(v, upper) + pairGap(v, upper, str) + cap(v, lower);
}

pub fn write(t: Type, str: [:0]const u8, x: f32, cy: f32, room: f32, color: rl.Color, a: f32) void {
    const v = theme.view();

    theme.writeInk(face(t), str, x, cy, theme.fitInk(face(t), str, size(v, t), room), fade(color, a));
}

pub fn writeRight(t: Type, str: [:0]const u8, right: f32, cy: f32, room: f32, color: rl.Color, a: f32) void {
    const v = theme.view();

    theme.writeInkRight(face(t), str, right, cy, theme.fitInk(face(t), str, size(v, t), room), fade(color, a));
}

pub fn writeCenter(t: Type, str: [:0]const u8, cx: f32, cy: f32, room: f32, color: rl.Color, a: f32) void {
    const v = theme.view();

    theme.centerInk(face(t), str, cx, cy, theme.fitInk(face(t), str, size(v, t), room), fade(color, a));
}

pub fn width(t: Type, str: [:0]const u8) f32 {
    return theme.inkWidth(face(t), str, size(theme.view(), t));
}

pub const Pair = struct {
    upper: f32,
    lower: f32,
    height: f32,
};

pub fn pairAt(v: View, cy: f32, upper: Type, lower: Type, str: []const u8) Pair {
    const a = cap(v, upper);
    const b = cap(v, lower);
    const between = pairGap(v, upper, str);
    const top = @round(cy - (a + between + b) / 2);

    return .{ .upper = top + a / 2, .lower = top + a + between + b / 2, .height = a + between + b };
}

pub fn heading(x: f32, cy: f32, room: f32, upper: Type, title: [:0]const u8, lower: Type, note: [:0]const u8, a: f32) void {
    const v = theme.view();

    if (note.len == 0) return write(upper, title, x, cy, room, cream, a);

    const at = pairAt(v, cy, upper, lower, title);

    write(upper, title, x, at.upper, room, cream, a);
    write(lower, note, x, at.lower, room, muted, a);
}

pub fn headingCenter(cx: f32, cy: f32, room: f32, upper: Type, title: [:0]const u8, lower: Type, note: [:0]const u8, a: f32) void {
    const v = theme.view();

    if (note.len == 0) return writeCenter(upper, title, cx, cy, room, cream, a);

    const at = pairAt(v, cy, upper, lower, title);

    writeCenter(upper, title, cx, at.upper, room, cream, a);
    writeCenter(lower, note, cx, at.lower, room, muted, a);
}

pub fn hair(v: View) f32 {
    return v.sp(4);
}

pub fn tight(v: View) f32 {
    return v.sp(8);
}

pub fn gap(v: View) f32 {
    return v.sp(12);
}

pub fn group(v: View) f32 {
    return v.sp(16);
}

pub fn pad(v: View) f32 {
    return v.sp(if (v.cramped()) 16 else 24);
}

pub fn section(v: View) f32 {
    return v.sp(if (v.cramped()) 24 else 32);
}

pub fn control(v: View, c: Control) f32 {
    return @round(v.fs(switch (c) {
        .sm => 38,
        .md => 46,
        .lg => 52,
    }));
}

pub fn reach(v: View) f32 {
    return if (v.touch) @round(9.2 * v.mm) else 0;
}

pub fn hit(r: rl.Rectangle) rl.Rectangle {
    const least = reach(theme.view());
    const dx = @max(0, (least - r.width) / 2);
    const dy = @max(0, (least - r.height) / 2);

    return .{ .x = r.x - dx, .y = r.y - dy, .width = r.width + dx * 2, .height = r.height + dy * 2 };
}

pub fn pitch(v: View, visible: f32, between: f32) f32 {
    return @max(visible + between, reach(v));
}

pub fn rowPad(v: View) f32 {
    return group(v);
}

pub fn radius(v: View) f32 {
    return @round(8 * v.u);
}

pub fn dialogRadius(v: View) f32 {
    return @round(14 * v.u);
}

pub fn border(v: View) f32 {
    return @max(1, @round(v.u));
}

pub fn iconSize(v: View) f32 {
    return v.sp(24);
}

pub fn titleIcon(v: View, px: f32) f32 {
    return @round(theme.capHeight(theme.heavy, px) * 24 / 20 + v.u);
}

pub fn stroke(v: View) f32 {
    return @max(2, @round(1.5 * v.u));
}

pub fn fill(r: rl.Rectangle, color: rl.Color, a: f32) void {
    rl.DrawRectangleRec(theme.snap(r), fade(color, a));
}

pub fn outline(r: rl.Rectangle, thick: f32, color: rl.Color, a: f32) void {
    rl.DrawRectangleLinesEx(theme.snap(r), thick, fade(color, a));
}

pub fn panel(r: rl.Rectangle, a: f32) void {
    card(r, slab, a);
}

pub fn card(r: rl.Rectangle, color: rl.Color, a: f32) void {
    rounded(r, radius(theme.view()), color, a);
}

pub fn ink(state: State) rl.Color {
    return if (state == .disabled) faint else cream;
}

pub fn rounded(r: rl.Rectangle, round: f32, color: rl.Color, a: f32) void {
    if (round <= 0) return fill(r, color, a);

    theme.round(r, round, fade(color, a));
}

pub fn pill(r: rl.Rectangle, color: rl.Color, a: f32) void {
    rounded(r, @floor(@min(r.width, r.height) / 2), color, a);
}

pub fn ringed(r: rl.Rectangle, round: f32, edge: rl.Color, inner: rl.Color, a: f32) void {
    const thick = stroke(theme.view());

    rounded(r, round, edge, a);
    rounded(theme.grow(r, -thick), round - thick, inner, a);
}

pub fn ring(r: rl.Rectangle, edge: rl.Color, inner: rl.Color, a: f32) void {
    ringed(r, radius(theme.view()), edge, inner, a);
}

pub fn ringedThin(r: rl.Rectangle, edge: rl.Color, inner: rl.Color, a: f32) void {
    const v = theme.view();
    const round = radius(v);
    const thick = border(v);

    rounded(r, round, edge, a);
    rounded(theme.grow(r, -thick), round - thick, inner, a);
}

pub fn bordered(r: rl.Rectangle, round: f32, inner: rl.Color, a: f32) void {
    const thick = border(theme.view());

    rounded(r, round, line, a);
    rounded(theme.grow(r, -thick), round - thick, inner, a);
}

pub fn edged(r: rl.Rectangle, round: f32, edge: f32, accent: rl.Color, inner: rl.Color, a: f32) void {
    const s = theme.snap(r);
    const cut: c_int = @intFromFloat(s.x + edge);
    const x: c_int = @intFromFloat(s.x);
    const y: c_int = @intFromFloat(s.y);
    const h: c_int = @intFromFloat(s.height);

    rl.BeginScissorMode(x, y, cut - x, h);
    rounded(s, round, accent, a);
    rl.EndScissorMode();
    rl.BeginScissorMode(cut, y, @intFromFloat(s.x + s.width - s.x - edge), h);
    rounded(s, round, inner, a);
    rl.EndScissorMode();
}

pub fn row(r: rl.Rectangle, state: State, a: f32) void {
    rowRounded(r, state, radius(theme.view()), a);
}

pub fn rowRounded(r: rl.Rectangle, state: State, round: f32, a: f32) void {
    switch (state) {
        .normal => rounded(r, round, slab, a),
        .selected => ringed(r, round, flare, raised, a),
        .disabled => rounded(r, round, slab, 0.55 * a),
    }
}

pub fn glowRow(r: rl.Rectangle, round: f32, glow: f32, a: f32) void {
    if (glow <= 0.01) return rounded(r, round, slab, a);

    ringed(r, round, theme.mix(slab, flare, glow), theme.mix(slab, raised, glow), a);
}

pub var mousing = false;

const nav_keys = [_]c_int{ rl.KEY_UP, rl.KEY_DOWN, rl.KEY_LEFT, rl.KEY_RIGHT, rl.KEY_W, rl.KEY_A, rl.KEY_S, rl.KEY_D, rl.KEY_Q, rl.KEY_E, rl.KEY_ENTER, rl.KEY_SPACE, rl.KEY_TAB };

pub fn hovering(r: rl.Rectangle) bool {
    if (theme.pointer.moved or theme.pointer.pressed) mousing = true;

    for (nav_keys) |key| {
        if (rl.IsKeyPressed(key)) mousing = false;
    }

    if (theme.pad_live) mousing = false;

    if (theme.view().touch) return theme.pointer.down and theme.pointer.over(r);

    return mousing and theme.pointer.over(r);
}

pub fn button(key: u32, r: rl.Rectangle, label: [:0]const u8, o: Button, a: f32) bool {
    const v = theme.view();
    const live = o.state != .disabled;
    const click = live and theme.press(key, hit(r));
    const hover = live and hovering(hit(r));
    const round = if (o.radius > 0) o.radius else radius(v);

    if (o.primary and live) {
        const tint = if (hover) theme.mix(flare, cream, 0.1) else flare;

        if (o.state == .selected) ringed(r, round, cream, tint, a) else rounded(r, round, tint, a);
    } else if (o.ghost) {
        if (o.state == .selected) {
            ringed(r, round, flare, raised, a);
        } else if (hover) {
            rounded(r, round, slab, a);
        }
    } else {
        rowRounded(r, o.state, round, a);

        if (hover and o.state == .normal) rounded(r, round, raised, a);
    }

    const mid = r.y + r.height / 2;
    const color = fade(if (o.primary and live) dusk else if (o.ghost and !hover and o.state == .normal) muted else ink(o.state), a);
    const art: f32 = if (o.icon != null) @round(@min(iconSize(v), r.height * 0.6)) else 0;

    if (label.len == 0) {
        if (o.icon) |i| theme.icon(i, r.x + r.width / 2, mid, art, color);

        return click;
    }

    const mark = if (o.icon) |i| theme.iconInk(i, art).width else 0;
    const between: f32 = if (o.icon != null) tight(v) else 0;
    const side = @min(group(v), @round(r.width * 0.08));
    const px = theme.fitInk(face(o.text), label, size(v, o.text), r.width - side * 2 - mark - between);
    const total = mark + between + theme.inkWidth(face(o.text), label, px);
    const x = @round(if (o.left) r.x + side else r.x + (r.width - total) / 2);

    if (o.icon) |i| theme.icon(i, x + mark / 2, mid, art, color);

    theme.writeInk(face(o.text), label, x + mark + between, mid, px, color);

    return click;
}

pub fn soft(v: View) f32 {
    return radius(v);
}

pub fn page(a: f32) void {
    const v = theme.screenView();

    fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, navy, a);
}

pub fn shade(a: f32) void {
    const v = theme.screenView();

    fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, dusk, 0.66 * a);
}

pub fn dialog(r: rl.Rectangle, a: f32) void {
    rounded(r, dialogRadius(theme.view()), navy, a);
}

pub fn dialogHeadHeight(v: View, title: [:0]const u8, note: [:0]const u8) f32 {
    return if (note.len == 0) cap(v, .section) else pairHeight(v, .section, .body, title);
}

pub fn dialogHead(x: f32, y: f32, room: f32, title: [:0]const u8, note: [:0]const u8, a: f32) void {
    const v = theme.view();

    heading(x, y + dialogHeadHeight(v, title, note) / 2, room, .section, title, .body, note, a);
}

pub fn back(v: View, e: theme.Reveal) bool {
    const side = theme.headerHeight(v);

    const box = control(v, .sm);

    return button(theme.tag("back", 0), e.move(.{ .x = v.left, .y = @round(v.top + (side - box) / 2), .width = box, .height = box }), "", .{ .icon = .back }, e.a);
}

pub fn header(title: [:0]const u8, sub: [:0]const u8) bool {
    const v = theme.view();
    const e = theme.reveal(0);
    const clicked = back(v, e);

    theme.headerTitle(v, v.left + control(v, .sm) + group(v), title, sub, e);

    return clicked;
}

pub fn bodyTop(v: View) f32 {
    return v.top + theme.headerHeight(v) + pad(v);
}

pub fn bodyBottom(v: View) f32 {
    return if (v.keyed()) v.bottom - hintBarHeight(v) - pad(v) else v.bottom;
}

pub fn footer(v: View, keys: []const Hint, pad_keys: []const Hint) void {
    if (!v.keyed()) return;

    const items = if (theme.pad_live) pad_keys else keys;
    const h = hintBarHeight(v);

    hintBar(.{ .x = v.left, .y = v.bottom - h, .width = @min(v.width(), hintBarWidth(v, items)), .height = h }, items, theme.reveal(4).a);
}

pub fn notice(r: rl.Rectangle, text: [:0]const u8, a: f32) void {
    const v = theme.view();
    const edge = v.sp(4);
    const x = r.x + edge + pad(v);

    edged(r, radius(v), edge, red, slab, a);
    write(.body, text, x, r.y + r.height / 2, r.x + r.width - pad(v) - x, cream, a);
}

pub fn empty(r: rl.Rectangle, icon: ?theme.Icon, title: [:0]const u8, note: [:0]const u8, a: f32) void {
    const v = theme.view();
    const art: f32 = if (icon != null) v.sp(32) else 0;
    const above: f32 = if (icon != null) art + group(v) else 0;
    const text_h = if (note.len > 0) pairHeight(v, .label, .body, title) else cap(v, .label);
    const top = @round(r.y + (r.height - above - text_h) / 2);
    const cx = r.x + r.width / 2;

    if (icon) |i| theme.icon(i, cx, top + art / 2, art, fade(faint, a));

    headingCenter(cx, top + above + text_h / 2, r.width - pad(v) * 2, .label, title, .body, note, a);
}

pub fn loader(r: rl.Rectangle, label: [:0]const u8, a: f32) void {
    const v = theme.view();
    const art = v.sp(40);
    const text_h: f32 = if (label.len > 0) cap(v, .body) + group(v) else 0;
    const top = @round(r.y + (r.height - art - text_h) / 2);
    const cx = r.x + r.width / 2;

    theme.spinner(cx, top + art / 2, art / 2, fade(line, a), fade(cream, a));

    if (label.len > 0) writeCenter(.body, label, cx, top + art + group(v) + cap(v, .body) / 2, r.width, muted, a);
}

pub const Cell = struct {
    text: [:0]const u8,
    color: rl.Color = cream,
    dot: ?rl.Color = null,
    min: [:0]const u8 = "",
};

fn cellWidth(u: f32, c: Cell) f32 {
    const dot: f32 = if (c.dot != null) 16 * u else 0;
    const px = @round(14 * u);

    return dot + @round(@max(theme.measure(theme.heavy, c.text, px), theme.measure(theme.heavy, c.min, px)));
}

pub fn infoWidth(u: f32, cells: []const Cell) f32 {
    var total: f32 = 32 * u;

    for (cells, 0..) |c, i| total += cellWidth(u, c) + (if (i > 0) 28 * u else 0);

    return @round(total);
}

pub fn infoBar(x: f32, y: f32, u: f32, cells: []const Cell) void {
    const h = @round(34 * u);
    const mid = y + h / 2;
    var at = x + 16 * u;

    rounded(.{ .x = x, .y = y, .width = infoWidth(u, cells), .height = h }, 7 * u, navy, 0.9);

    for (cells, 0..) |c, i| {
        if (i > 0) {
            fill(.{ .x = at + 14 * u, .y = y + 10 * u, .width = 1, .height = h - 20 * u }, line, 1);
            at += 28 * u;
        }

        if (c.dot) |color| fill(.{ .x = at, .y = mid - 4 * u, .width = 8 * u, .height = 8 * u }, color, 1);

        const dot: f32 = if (c.dot != null) 16 * u else 0;

        theme.write(theme.heavy, c.text, at + dot, mid, @round(14 * u), c.color);
        at += cellWidth(u, c);
    }
}

pub fn tabRect(strip: rl.Rectangle, i: usize, count: usize, axis: Axis) rl.Rectangle {
    const n: f32 = @floatFromInt(count);
    const at: f32 = @floatFromInt(i);

    if (axis == .across) {
        const x0 = @round(strip.x + strip.width * at / n);
        const x1 = @round(strip.x + strip.width * (at + 1) / n);

        return .{ .x = x0, .y = strip.y, .width = x1 - x0, .height = strip.height };
    }

    const y0 = @round(strip.y + strip.height * at / n);
    const y1 = @round(strip.y + strip.height * (at + 1) / n);

    return .{ .x = strip.x, .y = y0, .width = strip.width, .height = y1 - y0 };
}

pub fn divider(strip: rl.Rectangle, axis: Axis, a: f32) void {
    const thick = border(theme.view());

    if (axis == .across) {
        fill(.{ .x = strip.x, .y = strip.y + strip.height - thick, .width = strip.width, .height = thick }, line, a);
    } else {
        fill(.{ .x = strip.x + strip.width - thick, .y = strip.y, .width = thick, .height = strip.height }, line, a);
    }
}

pub fn rule(x: f32, y: f32, w: f32, a: f32) void {
    fill(.{ .x = x, .y = y, .width = w, .height = border(theme.view()) }, line, a);
}

pub fn halo(r: rl.Rectangle, back_color: rl.Color, a: f32) void {
    const v = theme.view();
    const thick = stroke(v);

    rounded(theme.grow(r, thick), radius(v) + thick, flare, a);
    rounded(r, radius(v), back_color, a);
}

pub fn under(r: rl.Rectangle, thick: f32, color: rl.Color, a: f32) void {
    const s = theme.snap(r);

    rl.BeginScissorMode(@intFromFloat(s.x), @intFromFloat(s.y + s.height - thick), @intFromFloat(s.width), @intFromFloat(thick));
    rounded(s, radius(theme.view()), color, a);
    rl.EndScissorMode();
}

pub fn tabs(key: u32, strip: rl.Rectangle, names: []const [:0]const u8, active: usize, axis: Axis, a: f32) ?usize {
    return roundTabs(key, strip, names, active, axis, radius(theme.view()), a);
}

pub fn roundTabs(key: u32, strip: rl.Rectangle, names: []const [:0]const u8, active: usize, axis: Axis, round: f32, a: f32) ?usize {
    const v = theme.view();
    var picked: ?usize = null;
    var longest: f32 = 0;
    const base = size(v, .label);
    var px = base;
    const inset = if (axis == .down) pad(v) else group(v);

    for (names) |name| longest = @max(longest, theme.inkWidth(theme.heavy, name, base));

    const room = tabRect(strip, 0, names.len, axis).width - inset * 2;

    if (longest > room) px = base * room / longest;

    for (names, 0..) |name, i| {
        const r = tabRect(strip, i, names.len, axis);
        const on = i == active;
        const hover = hovering(r);

        if (theme.press(key +% @as(u32, @intCast(i)), r)) picked = i;

        var tab = r;

        if (axis == .down and i + 1 < names.len) tab.height -= hair(v);
        if (axis == .across and i + 1 < names.len) tab.width -= hair(v);

        if (on) {
            rounded(tab, round, flare, a);
        } else if (hover) {
            rounded(tab, round, slab, a);
        }

        const color = fade(if (on) dusk else if (hover) cream else muted, a);
        const mid = tab.y + tab.height / 2;

        if (axis == .across) {
            theme.centerInk(theme.heavy, name, tab.x + tab.width / 2, mid, px, color);
        } else {
            theme.writeInk(theme.heavy, name, tab.x + inset, mid, px, color);
        }
    }

    return picked;
}

pub fn switchWidth(v: View) f32 {
    return v.sp(56);
}

pub fn toggle(right: f32, cy: f32, knob: f32, a: f32) void {
    const v = theme.view();
    const w = switchWidth(v);
    const h = v.sp(32);
    const edge = v.sp(4);
    const side = h - edge * 2;
    const x = right - w;
    const y = @round(cy - h / 2);

    pill(.{ .x = x, .y = y, .width = w, .height = h }, theme.mix(line, mint, knob), a);
    pill(.{ .x = @round(x + edge + (w - side - edge * 2) * knob), .y = y + edge, .width = side, .height = side }, theme.mix(cream, dusk, knob), a);
}

pub fn slider(track: rl.Rectangle, f: f32, active: bool, a: f32) void {
    const v = theme.view();
    const knob = v.sp(if (active) 28 else 24);
    const cy = track.y + track.height / 2;
    const at = @round(track.x + track.width * std.math.clamp(f, 0, 1));

    pill(track, line, a);
    pill(.{ .x = track.x, .y = track.y, .width = at - track.x, .height = track.height }, mint, a);
    pill(.{ .x = at - knob / 2, .y = @round(cy - knob / 2), .width = knob, .height = knob }, cream, a);
}

pub fn sliderTrackHeight(v: View) f32 {
    return v.sp(8);
}

fn keyHeight(v: View) f32 {
    return v.sp(32);
}

fn keyWidth(v: View, key: [:0]const u8, scale: f32) f32 {
    return @max(keyHeight(v), @round((theme.inkWidth(theme.heavy, key, size(v, .caption)) + v.sp(16)) * scale));
}

fn hintsRun(v: View, items: []const Hint, scale: f32) f32 {
    var total: f32 = 0;

    for (items, 0..) |h, i| {
        total += keyWidth(v, h.key, scale) + @round((tight(v) + theme.inkWidth(theme.body, h.label, size(v, .body))) * scale);

        if (i + 1 < items.len) total += @round(pad(v) * scale);
    }

    return total;
}

pub fn keycapWidth(v: View, key: [:0]const u8) f32 {
    return keyWidth(v, key, 1);
}

pub fn keycapHeight(v: View) f32 {
    return keyHeight(v);
}

pub fn keycap(x: f32, cy: f32, key: [:0]const u8, a: f32) f32 {
    const v = theme.view();
    const kw = keyWidth(v, key, 1);
    const h = keyHeight(v);

    rounded(.{ .x = x, .y = @round(cy - h / 2), .width = kw, .height = h }, radius(v) - hair(v), raised, a);
    theme.centerInk(theme.heavy, key, x + kw / 2, cy, size(v, .caption), fade(cream, a));

    return kw;
}

fn hintInset(v: View) f32 {
    return tight(v);
}

pub fn hintBarHeight(v: View) f32 {
    return keyHeight(v) + hintInset(v) * 2;
}

pub fn hintBarWidth(v: View, items: []const Hint) f32 {
    return hintsRun(v, items, 1) + hintInset(v) + group(v);
}

pub fn hintBar(r: rl.Rectangle, items: []const Hint, a: f32) void {
    roundHintBar(r, items, radius(theme.view()), a);
}

pub fn roundHintBar(r: rl.Rectangle, items: []const Hint, round: f32, a: f32) void {
    const v = theme.view();
    const h = @min(keyHeight(v), r.height);
    const inset = @round((r.height - h) / 2);
    const natural = hintsRun(v, items, 1);
    const scale = @min(1, (r.width - inset - group(v)) / @max(1, natural));
    const mid = r.y + inset + h / 2;
    const key_px = size(v, .caption) * scale;
    const label_px = size(v, .body) * scale;
    var x = @round(r.x + inset);

    rounded(r, round, slab, a);

    for (items) |item| {
        const kw = keyWidth(v, item.key, scale);

        rounded(.{ .x = x, .y = r.y + inset, .width = kw, .height = h }, @max(2, round - inset), raised, a);
        theme.centerInk(theme.heavy, item.key, x + kw / 2, mid, key_px, fade(cream, a));
        x += kw + @round(tight(v) * scale);
        theme.writeInk(theme.body, item.label, x, mid, label_px, fade(muted, a));
        x += @round((theme.inkWidth(theme.body, item.label, size(v, .body)) + pad(v)) * scale);
    }
}

fn slot(art: f32) f32 {
    return @round(art * 20 / 24 + theme.strokeWidth(art));
}

pub fn statHeight(v: View) f32 {
    return pad(v) * 2 + slot(v.sp(32)) + group(v) + pairHeight(v, .title, .body, "0");
}

pub fn stat(r: rl.Rectangle, s: Stat, a: f32) void {
    const v = theme.view();
    const cx = r.x + r.width / 2;
    const room = r.width - group(v) * 2;
    const art: f32 = if (s.icon != null) @round(@min(v.sp(32), r.height * 0.26)) else 0;
    const mark: f32 = if (s.icon != null) slot(art) else 0;
    const above: f32 = if (s.icon != null) mark + group(v) else 0;
    const value: Type = if (r.height - above - pairHeight(v, .title, .body, s.value) < pad(v) * 2) .section else .title;
    const text_h = pairHeight(v, value, .body, s.value);
    const top = @round(r.y + (r.height - above - text_h) / 2);

    panel(r, a);

    if (s.icon) |i| theme.icon(i, cx, top + mark / 2, art, fade(s.color, a));

    headingCenter(cx, top + above + text_h / 2, room, value, s.value, .body, s.label, a);
}

pub fn statRow(r: rl.Rectangle, s: Stat, a: f32) void {
    const v = theme.view();
    const inset = pad(v);
    const mid = r.y + r.height / 2;
    var x = r.x + inset;

    panel(r, a);

    if (s.icon) |i| {
        const art = @round(@min(iconSize(v), r.height * 0.6));
        const mark = slot(art);

        theme.icon(i, x + mark / 2, mid, art, fade(s.color, a));
        x += mark + gap(v);
    }

    const right = r.x + r.width - inset;
    const value_w = @min(width(.label, s.value), (right - x) * 0.6);

    writeRight(.label, s.value, right, mid, (right - x) * 0.6, cream, a);
    write(.body, s.label, x, mid, right - x - value_w - gap(v), muted, a);
}

pub fn columnLabel(str: [:0]const u8, x: f32, cy: f32, a: f32) void {
    theme.writeInk(face(.caption), str, x, cy, size(theme.view(), .caption), fade(muted, a));
}

pub fn columnLabelRight(str: [:0]const u8, right: f32, cy: f32, a: f32) void {
    theme.writeInkRight(face(.caption), str, right, cy, size(theme.view(), .caption), fade(muted, a));
}
