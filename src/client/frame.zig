const std = @import("std");
const rl = @import("raylib");
const theme = @import("theme.zig");
const slant = @import("slant.zig");
const kit = @import("kit.zig");

pub const Point = slant.Point;
pub const Path = slant.Path;

const Paint = slant.Paint;
const fade = theme.fade;
const mix = theme.mix;
const title_stretch = 1.2;

pub fn at(x: f32, y: f32) Point {
    return .{ .x = x, .y = y };
}

pub fn shape(points: []const Point, color: rl.Color) void {
    slant.fill(Path.from(points), .solid(color));
}

pub fn outline(path: Path, thick: f32, color: rl.Color) void {
    slant.stroke(path, thick, .solid(color));
}

pub fn box(r: rl.Rectangle) [4]Point {
    return .{ at(r.x, r.y), at(r.x + r.width, r.y), at(r.x + r.width, r.y + r.height), at(r.x, r.y + r.height) };
}

pub fn leaning(r: rl.Rectangle, lean: f32) [4]Point {
    return .{ at(r.x + lean, r.y), at(r.x + r.width, r.y), at(r.x + r.width - lean, r.y + r.height), at(r.x, r.y + r.height) };
}

fn toward(from: Point, to: Point, by: f32) Point {
    const k = by / @max(std.math.hypot(to.x - from.x, to.y - from.y), 1e-3);

    return at(from.x + (to.x - from.x) * k, from.y + (to.y - from.y) * k);
}

pub fn chamfer(corners: [4]Point, cuts: [4]f32) Path {
    var path: Path = .{};

    for (corners, cuts, 0..) |c, by, i| {
        path.add(toward(c, corners[(i + 3) % 4], by));
        path.add(toward(c, corners[(i + 1) % 4], by));
    }

    return path;
}

pub fn cut(r: rl.Rectangle, by: f32, color: rl.Color) void {
    slant.fill(chamfer(box(r), @splat(by)), .solid(color));
}

pub fn framed(r: rl.Rectangle, by: f32, thick: f32, edge: rl.Color, inner: rl.Color) void {
    const path = chamfer(box(r), @splat(by));

    slant.fill(path, .solid(inner));
    outline(path, thick, edge);
}

pub fn text(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, cap: f32, room: f32, color: rl.Color) void {
    theme.writeInk(font, str, x, cy, theme.fitInk(font, str, cap / theme.capRatio(font), room), color);
}

pub fn centred(font: rl.Font, str: [:0]const u8, cx: f32, cy: f32, cap: f32, room: f32, color: rl.Color) void {
    theme.centerInk(font, str, cx, cy, theme.fitInk(font, str, cap / theme.capRatio(font), room), color);
}

pub fn width(font: rl.Font, str: [:0]const u8, cap: f32) f32 {
    return theme.inkWidth(font, str, cap / theme.capRatio(font));
}

pub fn slash(x: f32, top: f32, w: f32, h: f32, lean: f32, color: rl.Color) void {
    shape(&.{ at(x, top), at(x + w, top), at(x + w + lean, top + h), at(x + lean, top + h) }, color);
}

pub fn accent(x: f32, bottom: f32, s: f32, a: f32) void {
    slash(x + 21 * s, bottom - 20 * s, 15 * s, 20 * s, -21 * s, fade(mix(kit.navy, kit.yellow, 0.82), a));
    slash(x + 43 * s, bottom - 20 * s, 9 * s, 20 * s, -20 * s, fade(kit.yellow, a));
}

pub fn card(r: rl.Rectangle, s: f32, a: f32) void {
    const left = r.x;
    const right = r.x + r.width;
    const bottom = r.y + r.height;
    const path = chamfer(box(r), @splat(23 * s));
    const sheen = Paint.down(bottom - 150 * s, bottom - 24 * s, fade(kit.cream, 0), fade(kit.cream, 0.04 * a));
    const deep = fade(mix(kit.navy, kit.yellow, 0.72), a);
    const hot = fade(mix(kit.navy, kit.yellow, 0.92), a);
    const high = bottom - 46 * s;

    slant.fill(path, .solid(fade(kit.navy, 0.94 * a)));

    for ([_]f32{ 8, 135 }, [_]f32{ 88, 104 }) |x, w| {
        slant.fill(Path.from(&.{ at(left + (x + 126) * s, bottom - 150 * s), at(left + (x + w + 126) * s, bottom - 150 * s), at(left + (x + w) * s, bottom - 24 * s), at(left + x * s, bottom - 24 * s) }), sheen);
    }

    slant.fill(Path.from(&.{ at(right - 355 * s, bottom - 150 * s), at(right - 8 * s, bottom - 150 * s), at(right - 135 * s, bottom - 24 * s), at(right - 480 * s, bottom - 24 * s) }), sheen);

    slash(left + 16 * s, high, 33 * s, 32 * s, 30 * s, deep);
    slash(left + 57 * s, high, 18 * s, 32 * s, 31 * s, hot);
    slash(right - 78 * s, high, 33 * s, 32 * s, -32 * s, hot);
    slash(right - 35 * s, high, 17 * s, 32 * s, -33 * s, hot);

    outline(path, @max(1, 1.5 * s), fade(kit.muted, 0.64 * a));
}

pub fn title(x: f32, cy: f32, s: f32, name: [:0]const u8, a: f32) f32 {
    const cap = 34 * s;
    const size = cap / theme.capRatio(theme.body);
    const wide = theme.measure(theme.body, name, size) * title_stretch;

    slant.wide(theme.body, name, x, cy, size, title_stretch, 0.2, fade(kit.cream, a));
    accent(x + wide + 13 * s, cy + 17 * s, s, a);

    return x + wide + 65 * s;
}

pub const Chrome = struct {
    s: f32,
    card: rl.Rectangle,
    back: rl.Rectangle,

    pub fn titleX(c: Chrome) f32 {
        return c.back.x + c.back.width + 24 * c.s;
    }

    pub fn middle(c: Chrome) f32 {
        return c.back.y + c.back.height / 2;
    }

    pub fn right(c: Chrome) f32 {
        return c.card.x + c.card.width - (c.back.x - c.card.x);
    }
};

pub fn chrome() Chrome {
    const v = theme.screenView();
    const inset = theme.safeInsets();
    const s = @min((v.w - inset[0] - inset[2]) / 1614, (v.h - inset[1] - inset[3]) / 750);
    const edge = 14 * s;
    const x = @round(@max(edge, inset[0]));
    const y = @round(@max(edge, inset[1]));
    const r: rl.Rectangle = .{ .x = x, .y = y, .width = @round(v.w - @max(edge, inset[2])) - x, .height = @round(v.h - @max(edge, inset[3])) - y };

    return .{ .s = s, .card = r, .back = .{ .x = @round(r.x + 30 * s), .y = @round(r.y + 22 * s), .width = @round(54 * s), .height = @round(54 * s) } };
}

pub fn page(c: Chrome, a: f32) void {
    dialog(c.card, c.s, a);
}

pub fn openPage(c: Chrome, a: f32) void {
    card(c.card, c.s, a);
}

pub fn headTab(c: Chrome, count: usize, i: usize, w: f32) rl.Rectangle {
    const between = 4 * c.s;
    const after: f32 = @floatFromInt(count - i);
    const h = @round(54 * c.s);

    return .{ .x = @round(c.right() + between - (w + between) * after), .y = @round(c.middle() - h / 2), .width = @round(w), .height = h };
}

pub fn dialog(r: rl.Rectangle, s: f32, a: f32) void {
    const right = r.x + r.width;

    card(r, s, a);

    for ([_]f32{ 118, 74 }) |in| slash(right - in * s, r.y + 3 * s, 30 * s, 24 * s, -22 * s, fade(kit.yellow, a));
}

pub fn scale() f32 {
    return theme.layoutScale();
}

pub fn dim(a: f32) void {
    const v = theme.screenView();

    kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, 0.66 * a);
}

pub fn middle(w: f32, h: f32) rl.Rectangle {
    const v = theme.screenView();
    const inset = theme.safeInsets();

    const mid = (v.w - w) / 2;
    const x = std.math.clamp(mid, inset[0], @max(inset[0], v.w - inset[2] - w));

    return .{ .x = @round(x), .y = @round(inset[1] + (v.h - inset[1] - inset[3] - h) / 2), .width = @round(w), .height = @round(h) };
}

pub fn slantedWidth(font: rl.Font, str: [:0]const u8, cap: f32) f32 {
    return width(font, str, cap) * 1.08 + cap * 0.2;
}

pub fn slanted(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, cap: f32, room: f32, color: rl.Color) void {
    const fitted = cap * @min(1, room / slantedWidth(font, str, cap));

    slant.wide(font, str, x, cy, fitted / theme.capRatio(font), 1.08, 0.2, color);
}

pub fn keyWidth(str: [:0]const u8, s: f32) f32 {
    return @max(32 * s, width(theme.bold, str, 14 * s) + 20 * s);
}

pub fn keyChip(x: f32, cy: f32, s: f32, str: [:0]const u8, face: rl.Color, a: f32) f32 {
    const w = keyWidth(str, s);

    cut(.{ .x = x, .y = cy - 16 * s, .width = w, .height = 32 * s }, 6 * s, fade(face, a));
    centred(theme.bold, str, x + w / 2, cy, 14 * s, w, fade(kit.cream, a));

    return w;
}

pub const Slim = struct {
    icon: ?theme.Icon = null,
    key: [:0]const u8 = "",
    primary: bool = false,
    focus: bool = false,
    hover: bool = false,
    list: bool = false,
};

pub fn slim(r: rl.Rectangle, s: f32, label: [:0]const u8, o: Slim, a: f32) void {
    const lean = 16 * s;
    const path = chamfer(leaning(r, lean), @splat(6 * s));
    const base = if (o.primary) kit.yellow else mix(kit.navy, kit.cream, 0.065);
    const cy = r.y + r.height / 2;
    const bottom = r.y + r.height;
    const end = r.x + r.width;
    const color = fade(if (o.primary) kit.navy else kit.cream, a);
    const cap = 18 * s;

    slant.fill(path, .solid(fade(mix(base, kit.cream, if (o.hover) 0.13 else 0), a)));

    if (o.primary) {
        if (o.list) {
            const edge = if (o.key.len > 0) end - 46 * s - keyWidth(o.key, s) else end - 36 * s;

            for ([_]f32{ 50, 34, 18 }) |in| slash(edge - in * s, cy - 13 * s, 7 * s, 26 * s, -11 * s, fade(mix(kit.yellow, kit.navy, 0.34), a));
        }
    } else {
        const rise = 20 * s;
        const run = lean * rise / r.height;
        const foot = end - lean - 5 * s;

        shape(&.{ at(foot - 12 * s + run, bottom - rise - 2 * s), at(foot - 3 * s + run, bottom - rise - 2 * s), at(foot - 3 * s, bottom - 2 * s), at(foot - 12 * s, bottom - 2 * s) }, fade(kit.yellow, a));
        outline(path, 2 * s, fade(mix(kit.navy, kit.cream, 0.5), a));
    }

    if (o.focus) outline(path, 3.5 * s, fade(kit.yellow, a));

    const mark: f32 = if (o.icon != null) 42 * s else 0;
    const chip_w: f32 = if (o.key.len > 0) keyWidth(o.key, s) else 0;
    const side: f32 = if (o.key.len > 0) chip_w + 14 * s else 0;
    const room = r.width - mark - side - (if (o.list) @as(f32, 82) else 44) * s;
    const word = @min(slantedWidth(theme.bold, label, cap), room);
    const x = if (o.list) r.x + 34 * s else r.x + (r.width - mark - word - side) / 2;

    if (o.icon) |i| theme.iconWeighted(i, x + 14 * s, cy, @round(28 * s), 3 * s, color);

    slanted(theme.bold, label, x + mark, cy, cap, room, color);

    if (o.key.len > 0) {
        const kx = if (o.list) end - 38 * s - chip_w else x + mark + word + 14 * s;

        _ = keyChip(kx, cy, s, o.key, if (o.primary) mix(kit.yellow, kit.navy, 0.5) else kit.line, a);
    }
}

pub fn unit() f32 {
    return theme.layoutUnit();
}

pub fn padY() f32 {
    return 4 * unit();
}

pub fn padX() f32 {
    return 5 * unit();
}

pub fn headGap() f32 {
    return 3 * unit();
}

pub fn footGap() f32 {
    return 3 * unit();
}

pub fn rowGap() f32 {
    return 2 * unit();
}

pub fn rowHeight() f32 {
    return 8 * unit();
}

pub fn footPad(s: f32, under_slashes: bool) f32 {
    return if (under_slashes) @max(padY(), @round(46 * s + unit())) else padY();
}

pub fn fitRow(room: f32, count: usize, between: f32, want: f32, least: f32) f32 {
    const n: f32 = @floatFromInt(count);

    return std.math.clamp(@floor((room - between * (n - 1)) / n), least, want);
}

pub const Head = struct {
    title_cy: f32,
    note_cy: f32,
    rule_y: f32,
    content: f32,
};

pub fn head(s: f32, title_str: []const u8, title_cap: f32, note_cap: f32) Head {
    const top = padY();
    const title_size = title_cap / theme.capRatio(theme.body);
    const between = theme.gapAfter(title_str, title_size) + 5 * s;
    const bottom = if (note_cap > 0) top + title_cap + between + note_cap else top + title_cap;
    const line_y = bottom + 2 * unit();

    return .{
        .title_cy = top + title_cap / 2,
        .note_cy = top + title_cap + between + note_cap / 2,
        .rule_y = line_y,
        .content = line_y + 3 * s + headGap(),
    };
}

pub const SlimItem = struct {
    label: [:0]const u8,
    icon: bool = true,
    key: [:0]const u8 = "",
};

pub fn slimWidth(s: f32, items: []const SlimItem) f32 {
    var longest: f32 = 0;

    for (items) |item| {
        const mark: f32 = if (item.icon) 42 * s else 0;
        const side: f32 = if (item.key.len > 0) keyWidth(item.key, s) + 14 * s else 0;

        longest = @max(longest, mark + slantedWidth(theme.bold, item.label, 18 * s) + side);
    }

    return @round(longest + 8 * unit() + 16 * s);
}

pub fn slimGap(s: f32) f32 {
    return @round(2 * unit() - 16 * s);
}

pub fn slimRow(comptime n: usize, cx: f32, y: f32, s: f32, w: f32, h: f32) [n]rl.Rectangle {
    const between = slimGap(s);
    const total = w * n + between * (n - 1);
    const x0 = @round(cx - total / 2);
    var out: [n]rl.Rectangle = undefined;

    for (&out, 0..) |*r, i| r.* = .{ .x = x0 + (w + between) * @as(f32, @floatFromInt(i)), .y = y, .width = w, .height = h };

    return out;
}

pub fn back(c: Chrome, e: theme.Reveal) bool {
    const reach = kit.hit(c.back);
    const click = theme.press(theme.tag("back", 0), reach);

    iconButton(e.move(c.back), c.s, .back, kit.hovering(reach), e.a);

    return click;
}

pub const HeadLines = struct {
    title: f32,
    sub: f32,
};

pub fn headLines(c: Chrome, name: []const u8, with_sub: bool) HeadLines {
    if (!with_sub) return .{ .title = c.middle(), .sub = c.middle() };

    const a = 34 * c.s;
    const b = 16 * c.s;
    const gap = theme.gapAfter(name, a / theme.capRatio(theme.body)) + 5 * c.s;
    const top = @round(c.middle() - (a + gap + b) / 2);

    return .{ .title = top + a / 2, .sub = top + a + gap + b / 2 };
}

pub fn subline(c: Chrome, name: []const u8, str: [:0]const u8, x: f32, room: f32, color: rl.Color, e: theme.Reveal) void {
    text(theme.body, str, x + 5 * c.s, headLines(c, name, true).sub + e.dy, 16 * c.s, room, fade(color, e.a));
}

pub fn headingTint(c: Chrome, x: f32, name: [:0]const u8, sub: [:0]const u8, room: f32, tint: rl.Color, e: theme.Reveal) void {
    _ = title(x, headLines(c, name, sub.len > 0).title + e.dy, c.s, name, e.a);

    if (sub.len > 0) subline(c, name, sub, x, room, tint, e);
}

pub fn heading(c: Chrome, x: f32, name: [:0]const u8, sub: [:0]const u8, room: f32, e: theme.Reveal) void {
    headingTint(c, x, name, sub, room, mix(kit.cream, kit.muted, 0.5), e);
}

pub fn footer(c: Chrome, items: []const theme.Hint, a: f32) void {
    hints(c.card.x + c.card.width / 2, c.card.y + c.card.height - 36 * c.s, c.card.width - 260 * c.s, c.s, items, a);
}

pub const Button = struct {
    icon: ?theme.Icon = null,
    edge: rl.Color = kit.cream,
    face: rl.Color = kit.navy,
    ink: rl.Color = kit.cream,
    cap: f32 = 17,
    hover: bool = false,
};

pub fn button(r: rl.Rectangle, s: f32, label: [:0]const u8, o: Button, a: f32) void {
    const cy = r.y + r.height / 2;
    const color = fade(o.ink, a);

    framed(r, 8 * s, 2 * s, fade(o.edge, a), fade(mix(o.face, kit.cream, if (o.hover) 0.14 else 0), a));

    if (o.icon) |i| {
        const word = @min(width(theme.bold, label, o.cap * s), r.width - 62 * s);
        const x = r.x + (r.width - word - 40 * s) / 2;

        theme.iconWeighted(i, x + 14 * s, cy, @round(29 * s), 3.2 * s, color);
        text(theme.bold, label, x + 40 * s, cy, o.cap * s, word + s, color);
    } else {
        centred(theme.bold, label, r.x + r.width / 2, cy, o.cap * s, r.width - 20 * s, color);
    }
}

pub fn iconButton(r: rl.Rectangle, s: f32, icon: theme.Icon, hover: bool, a: f32) void {
    framed(r, 10 * s, 2.2 * s, fade(kit.cream, a), fade(mix(kit.navy, kit.cream, if (hover) 0.14 else 0), a));
    theme.iconWeighted(icon, r.x + r.width / 2, r.y + r.height / 2, @round(44 * s), 4.8 * s, fade(kit.cream, a));
}

pub const Tab = struct {
    icon: ?theme.Icon = null,
    on: bool = false,
    hover: bool = false,
    fit: f32 = 1,
};

pub fn tabWidth(s: f32, name: [:0]const u8, icon: bool) f32 {
    return width(theme.bold, name, 18 * s) + if (icon) 50 * s else 0;
}

pub fn tab(r: rl.Rectangle, s: f32, name: [:0]const u8, o: Tab, a: f32) void {
    const path = chamfer(leaning(r, 16 * s), @splat(6 * s));
    const inner = if (o.on) mix(kit.navy, kit.yellow, 0.18) else mix(kit.navy, kit.cream, if (o.hover) 0.13 else 0.065);
    const edge = if (o.on) kit.yellow else mix(kit.navy, kit.line, 0.9);

    slant.fill(path, .solid(fade(inner, a)));

    if (o.on) {
        const bottom = r.y + r.height;
        const split = r.x + r.width * 0.55;
        const thick = 5 * s;

        shape(&.{ at(split, r.y + s), at(r.x + r.width - 5 * s, r.y + s), at(r.x + r.width - 7 * s, r.y + thick), at(split + 7 * s, r.y + thick) }, fade(kit.yellow, a));
        shape(&.{ at(r.x + 3 * s, bottom - thick), at(split - 7 * s, bottom - thick), at(split, bottom - s), at(r.x + 5 * s, bottom - s) }, fade(kit.yellow, a));
    }

    outline(path, 2.2 * s, fade(edge, a));

    const k = s * o.fit;
    const cy = r.y + r.height / 2;
    const mark: f32 = if (o.icon != null) 50 * k else 0;
    const word = @min(width(theme.bold, name, 18 * k), r.width - mark - 20 * s);
    const x = r.x + (r.width - mark - word) / 2;
    const color = fade(kit.cream, a);

    if (o.icon) |i| theme.iconWeighted(i, x + 18 * k, cy, @round(36 * k), 2.6 * k, color);

    text(theme.bold, name, x + mark, cy, 18 * k, word + s, color);
}

pub fn divider(x: f32, cy: f32, h: f32, s: f32, a: f32) void {
    rl.DrawRectangleRec(theme.snap(.{ .x = x, .y = cy - h / 2, .width = @max(1, 2 * s), .height = h }), fade(kit.cream, 0.18 * a));
}

pub fn rule(x: f32, end: f32, y: f32, s: f32, a: f32) void {
    slash(x + 31 * s, y - 3 * s, 84 * s, 4 * s, -7 * s, fade(mix(kit.navy, kit.yellow, 0.7), a));
    shape(&.{ at(x, y), at(end, y), at(end - 4 * s, y + 3 * s), at(x, y + 3 * s) }, fade(kit.yellow, a));
    slash(x + 7 * s, y + 2 * s, 106 * s, 5.5 * s, -8 * s, fade(mix(kit.navy, kit.yellow, 0.88), a));
}

pub fn stripe(r: rl.Rectangle, s: f32, a: f32) void {
    slant.fill(chamfer(box(r), .{ 12 * s, 4 * s, 18 * s, 4 * s }), .solid(fade(kit.cream, 0.037 * a)));
}

pub fn selected(r: rl.Rectangle, s: f32, a: f32) void {
    const x0 = r.x;
    const x1 = r.x + r.width;
    const y0 = r.y;
    const y1 = r.y + r.height;
    const cy = y0 + r.height / 2;
    const upper = x0 + r.width * 0.51;
    const lower = x0 + r.width * 0.43;
    const right = [_]Point{
        at(x1 - 13 * s, y0),
        at(x1 - s, y0 + 11 * s),
        at(x1 - 6 * s, cy - 8 * s),
        at(x1 - 14 * s, cy + s),
        at(x1 - 6 * s, cy + 7 * s),
        at(x1 - 11 * s, y1 - 12 * s),
        at(x1 - 22 * s, y1),
    };
    const left = [_]Point{
        at(x0 + 10 * s, y1),
        at(x0, y1 - 8 * s),
        at(x0 + 3 * s, cy + 7 * s),
        at(x0 + 8 * s, cy),
        at(x0 + 3 * s, cy - 3 * s),
        at(x0 + 7 * s, y0 + 10 * s),
        at(x0 + 17 * s, y0),
    };
    const warm = [_]Point{ at(upper, y0), at(lower, y1) } ++ left;
    const cool = right ++ [_]Point{ at(lower, y1), at(upper, y0) };
    const whole = right ++ left;

    shape(&warm, fade(mix(mix(kit.navy, kit.yellow, 0.18), kit.cream, 0.035), a));
    shape(&cool, fade(mix(mix(kit.navy, kit.yellow, 0.06), kit.cream, 0.015), a));
    shape(&.{ at(x0 + 10 * s, y1 - 4.5 * s), at(lower + 3 * s, y1 - 4.5 * s), at(lower, y1 - s), at(x0 + 10 * s, y1 - s) }, fade(kit.yellow, a));
    outline(Path.from(&whole), 3 * s, fade(kit.yellow, a));
}

pub fn arrow(cx: f32, cy: f32, s: f32, forward: bool, hover: bool, a: f32) void {
    const side = 38 * s;

    kit.rounded(.{ .x = cx - side / 2, .y = cy - side / 2, .width = side, .height = side }, 7 * s, mix(kit.line, kit.cream, if (hover) 0.18 else 0), a);
    theme.iconWeighted(if (forward) .chevron else .back, cx, cy, @round(29 * s), 3.8 * s, fade(kit.cream, a));
}

fn chip(key: [:0]const u8, s: f32) f32 {
    return @max(36 * s, width(theme.bold, key, 15 * s) + 22 * s);
}

pub fn hints(mid: f32, cy: f32, room: f32, s: f32, items: []const theme.Hint, a: f32) void {
    var total: f32 = -30 * s;

    for (items) |item| total += chip(item.key, s) + width(theme.body, item.label, 15 * s) + 40 * s;

    const k = @min(1, room / total);
    const t = s * k;
    var x = mid - total * k / 2;

    for (items) |item| {
        const w = chip(item.key, t);

        cut(.{ .x = x, .y = cy - 18 * t, .width = w, .height = 36 * t }, 6 * t, fade(kit.line, a));
        centred(theme.bold, item.key, x + w / 2, cy, 15 * t, w, fade(kit.cream, a));
        text(theme.body, item.label, x + w + 10 * t, cy, 15 * t, room, fade(kit.muted, a));
        x += w + width(theme.body, item.label, 15 * t) + 40 * t;
    }
}
