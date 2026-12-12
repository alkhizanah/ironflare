const rl = @import("raylib");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const mips = @import("mips.zig");
const theme = @import("theme.zig");
const slant = @import("slant.zig");
const settings = @import("settings.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const settingsart = @import("settingsart.zig");

const cell = 256;
const columns = 5;
const edge = 2;
const across = 9;
const down = (settings.portrait_count + across - 1) / across;

pub var picking = false;
var cursor: usize = 0;
var shown: f32 = 0;
var texture: ?rl.Texture2D = null;

fn load() rl.Texture2D {
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const path = assets.file(&buf, "ui/profiles.etc");

        if (assets.exists(path)) if (etc.load(path)) |t| return t;
    }

    const t = mips.load(assets.file(&buf, "ui/profiles.png").ptr);

    if (t.id != 0) rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);

    return t;
}

fn sheet() rl.Texture2D {
    if (texture) |t| return t;

    const t = load();

    if (t.id != 0) rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);

    texture = t;

    return t;
}

pub fn draw(index: usize, r: rl.Rectangle, a: f32) void {
    const t = sheet();

    if (t.id == 0) return;

    const i: usize = @min(index, settings.portrait_count - 1);
    const src: rl.Rectangle = .{
        .x = @floatFromInt(i % columns * cell + edge),
        .y = @floatFromInt(i / columns * cell + edge),
        .width = cell - edge * 2,
        .height = cell - edge * 2,
    };

    rl.DrawTexturePro(t, src, r, .{}, 0, theme.fade(rl.WHITE, a));
}

pub fn show() void {
    picking = true;
    cursor = @min(settings.portrait, settings.portrait_count - 1);
    shown = 0;
}

pub fn close() void {
    picking = false;
}

fn pick(i: usize) void {
    cursor = i;

    if (settings.portrait == i) return;

    settings.portrait = @intCast(i);
    settings.save();
}

pub fn steer(dx: i32, dy: i32, ok: bool, back: bool) void {
    if (back) return close();

    const last: i32 = settings.portrait_count - 1;
    const to = @as(i32, @intCast(cursor)) + dx + dy * across;

    cursor = @intCast(@min(@max(to, 0), last));

    if (ok) pick(cursor);
}

pub fn paint() void {
    if (!picking) return;

    shown = @min(1, shown + theme.delta / 0.18);

    const left_over = 1 - shown;
    const a = 1 - left_over * left_over * left_over;
    const v = theme.screenView();
    const s = frame.scale();
    const side = 144 * s;
    const gap = 16 * s;
    const wide = side * across + gap * (across - 1);
    const foot: f32 = if (v.keyed()) 80 * s else 40 * s;
    const panel = frame.middle(wide + 96 * s, 124 * s + side * down + gap * (down - 1) + foot);
    const p = theme.offset(panel, 0, left_over * 24 * s);
    const exit: rl.Rectangle = .{ .x = p.x + p.width - 90 * s, .y = p.y + 28 * s, .width = 54 * s, .height = 54 * s };
    const outside = theme.press(theme.tag("pfp-outside", 0), .{ .x = 0, .y = 0, .width = v.w, .height = v.h });

    _ = theme.press(theme.tag("pfp-panel", 0), panel);

    const closing = theme.press(theme.tag("pfp-close", 0), kit.hit(exit));

    frame.dim(a);
    frame.dialog(p, s, a);
    settingsart.header(p, s, "PICTURE", a);
    frame.iconButton(exit, s, .close, kit.hovering(kit.hit(exit)), a);
    frame.rule(p.x + 39 * s, p.x + p.width - 34 * s, p.y + 96 * s, s, a);

    for (0..settings.portrait_count) |i| {
        const slot: rl.Rectangle = .{
            .x = @round(p.x + 48 * s + (side + gap) * @as(f32, @floatFromInt(i % across))),
            .y = @round(p.y + 124 * s + (side + gap) * @as(f32, @floatFromInt(i / across))),
            .width = @round(side),
            .height = @round(side),
        };

        tile(v, s, slot, i, a);
    }

    if (closing or outside) close();

    if (!v.keyed()) return;

    const keys = [_]kit.Hint{ .{ .key = "Arrows", .label = "Choose" }, .{ .key = "Enter", .label = "Use" }, .{ .key = "Esc", .label = "Close" } };
    const buttons = [_]kit.Hint{ .{ .key = "D-pad", .label = "Choose" }, .{ .key = "A", .label = "Use" }, .{ .key = "B", .label = "Close" } };
    const items: []const kit.Hint = if (theme.pad_live) &buttons else &keys;

    frame.hints(p.x + p.width / 2, p.y + p.height - 36 * s, p.width - 250 * s, s, items, a);
}

fn tile(v: theme.View, s: f32, slot: rl.Rectangle, i: usize, a: f32) void {
    const focused = v.keyed() and cursor == i;
    const feel = theme.touched(theme.tag("pfp", i), slot, focused);
    const hover = kit.hovering(slot);
    const face = theme.grow(slot, -feel.sunk * 4 * s);
    const path = frame.chamfer(frame.box(face), @splat(12 * s));
    const chosen = settings.portrait == i;

    slant.fill(path, slant.Paint.solid(theme.fade(theme.mix(kit.navy, kit.cream, if (hover) 0.2 else 0.065), a)));
    draw(i, theme.grow(face, -7 * s), a);

    if (chosen) {
        frame.outline(path, 5 * s, theme.fade(kit.yellow, a));
    } else {
        frame.outline(path, if (hover) 2.5 * s else 1.5 * s, theme.fade(theme.mix(kit.navy, kit.cream, if (hover) 0.6 else 0.18), a));
    }

    if (focused) frame.outline(frame.chamfer(frame.box(theme.grow(face, 6 * s)), @splat(15 * s)), 2.5 * s, theme.fade(kit.cream, a));

    if (feel.click) pick(i);
}
