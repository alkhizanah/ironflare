const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const theme = @import("theme.zig");
const jpeg = @import("jpeg.zig");
const backdrop = @import("backdrop.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const garage = @import("garage.zig");

const Map = shared.terrain.Map;
pub const standard_columns: usize = 4;

pub const Entry = struct {
    map: Map,
    name: [:0]const u8,
    note: [:0]const u8,
    tint: rl.Color,
};

const max_entries = 32;
const map_count = @typeInfo(Map).@"enum".field_names.len;

var entry_buf: [max_entries]Entry = undefined;
var shots: [map_count]?rl.Texture2D = @splat(null);
var large: ?rl.Texture2D = null;
var large_map: ?Map = null;
var dir_buf: [512]u8 = undefined;
var dir_len: usize = 0;
var picked: usize = 0;

pub fn collect(mode: shared.maps.Mode) []const Entry {
    var n: usize = 0;

    inline for (@typeInfo(Map).@"enum".field_names) |tag| {
        const m = @field(Map, tag);

        if (shared.maps.get(m)) |d| {
            if (d.ready and d.mode == mode and n < max_entries) {
                entry_buf[n] = .{ .map = m, .name = d.name, .note = d.note, .tint = .{ .r = d.tint[0], .g = d.tint[1], .b = d.tint[2], .a = 255 } };
                n += 1;
            }
        }
    }

    return entry_buf[0..n];
}

pub fn has(mode: shared.maps.Mode) bool {
    return collect(mode).len > 0;
}

fn padId() ?c_int {
    return @import("pads.zig").find();
}

pub fn setDir(dir: []const u8) void {
    dir_len = @min(dir.len, dir_buf.len);
    @memcpy(dir_buf[0..dir_len], dir[0..dir_len]);
}

pub fn thumb(m: Map) ?rl.Texture2D {
    const i: usize = @backingInt(m);

    if (shots[i]) |t| return t;

    if (dir_len == 0) return null;

    var buf: [640]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/maps/{s}.jpg", .{ dir_buf[0..dir_len], @tagName(m) }, 0) catch return null;
    const tex = jpeg.loadTexture(path);

    if (tex.id == 0) return null;

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    shots[i] = tex;

    return tex;
}

fn sharp(m: Map) ?rl.Texture2D {
    if (large_map) |held| {
        if (held == m) return large orelse thumb(m);
    }

    if (large) |t| rl.UnloadTexture(t);

    large = null;
    large_map = m;

    if (dir_len == 0) return thumb(m);

    var buf: [640]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/maps/large/{s}.jpg", .{ dir_buf[0..dir_len], @tagName(m) }, 0) catch return thumb(m);
    const tex = jpeg.loadTexture(path);

    if (tex.id == 0) return thumb(m);

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    large = tex;

    return tex;
}

pub fn release(keep: ?Map) void {
    if (large) |t| rl.UnloadTexture(t);

    large = null;
    large_map = null;

    for (&shots, 0..) |*s, i| {
        if (keep) |m| {
            if (@backingInt(m) == i) continue;
        }

        if (s.*) |t| rl.UnloadTexture(t);

        s.* = null;
    }
}

const shade = 0.75;
const lit_shade = 0.9;

fn dimmed(light: f32, a: f32) rl.Color {
    return theme.fade(theme.mix(.{ .r = 0, .g = 0, .b = 0, .a = 255 }, rl.WHITE, light), a);
}

pub fn picture(m: Map, r: rl.Rectangle, radius: f32, edge: rl.Color, a: f32) void {
    if (thumb(m)) |tex| {
        const tw: f32 = @floatFromInt(tex.width);
        const th: f32 = @floatFromInt(tex.height);
        const want = r.width / r.height;
        const src_w = @min(tw, th * want);
        const src_h = @min(th, tw / want);
        const src: rl.Rectangle = .{ .x = (tw - src_w) / 2, .y = (th - src_h) / 2, .width = src_w, .height = src_h };

        rl.DrawTexturePro(tex, src, r, .{ .x = 0, .y = 0 }, 0, dimmed(shade, a));
    } else {
        rl.DrawRectangleRec(r, theme.fade(kit.raised, a));
    }

    theme.notch(r, radius, theme.fade(edge, a));
}

var shot_frames: u32 = 0;

fn slotX(i: usize, cols: usize, count: usize) f32 {
    const row = i / cols;
    const rows = (count + cols - 1) / cols;
    const in_row = if (row + 1 == rows) count - row * cols else cols;

    return @as(f32, @floatFromInt(i % cols)) + (@as(f32, @floatFromInt(cols)) - @as(f32, @floatFromInt(in_row))) / 2;
}

fn below(sel: usize, dy: i32, cols: usize, count: usize) usize {
    const rows: i32 = @intCast((count + cols - 1) / cols);
    const row: usize = @intCast(@mod(@as(i32, @intCast(sel / cols)) + dy, rows));
    const x = slotX(sel, cols, count);
    const first = row * cols;
    const last = @min(count, first + cols);
    var best = first;

    for (first..last) |i| {
        if (@abs(slotX(i, cols, count) - x) < @abs(slotX(best, cols, count) - x)) best = i;
    }

    return best;
}

const Layout = struct {
    s: f32,
    card: rl.Rectangle,
    area: rl.Rectangle,
    gap: f32,
    cols: usize,
    w: f32,
    image: f32,
    text: f32,
    ink: f32,
};

fn layout(count: usize, fixed_cols: ?usize) Layout {
    const v = theme.view();
    const inset = theme.safeInsets();
    const tall = v.h - inset[1] - inset[3];
    const s = @min(v.w / 1614, tall / 900);
    const card = frame.chrome().card;
    const head = 106 * s;
    const foot: f32 = if (v.keyed()) 72 * s else 54 * s;
    const side = 40 * s;
    const area: rl.Rectangle = .{ .x = card.x + side, .y = card.y + head, .width = card.width - side * 2, .height = card.height - head - foot };
    const gap = @round(16 * s);
    const ink: f32 = if (v.touch) s * 1.16 else s;
    const text_h = @round(@as(f32, if (count == 1) 110 else 68) * ink);
    var out: Layout = .{
        .s = s,
        .card = card,
        .area = area,
        .gap = gap,
        .cols = 1,
        .w = 0,
        .image = 0,
        .text = text_h,
        .ink = ink,
    };
    var best: f32 = 0;

    const max_cols = @min(count, fixed_cols orelse 6);
    const min_cols = if (fixed_cols != null) max_cols else 1;
    for (min_cols..max_cols + 1) |cols| {
        const rows = (count + cols - 1) / cols;
        const nc: f32 = @floatFromInt(cols);
        const nr: f32 = @floatFromInt(rows);
        const tallest = (area.height - gap * (nr - 1)) / nr - text_h;
        const w = @floor(@min((area.width - gap * (nc - 1)) / nc, @min(tallest * 2.4, 820 * s)));
        const image = @floor(@min(tallest, w / 1.7));
        const empty: f32 = @floatFromInt(rows * cols - count);
        const score = w * image * (1 - 0.05 * empty);

        if (image > 0 and score > best) {
            best = score;
            out.cols = cols;
            out.w = w;
            out.image = image;
        }
    }

    return out;
}

pub fn photo(m: Map, r: rl.Rectangle, cuts: [4]f32, on: bool, a: f32) void {
    paint(thumb(m), r, cuts, on, a);
}

fn paint(found: ?rl.Texture2D, r: rl.Rectangle, cuts: [4]f32, on: bool, a: f32) void {
    const c = frame.chamfer(frame.box(r), cuts);
    const tex = found orelse return slant.fill(c, .solid(theme.fade(kit.raised, a)));
    const tw: f32 = @floatFromInt(tex.width);
    const th: f32 = @floatFromInt(tex.height);
    const want = r.width / r.height;
    const src_w = @min(tw, th * want);
    const src_h = @min(th, tw / want);
    const tint = dimmed(if (on) lit_shade else shade, a);
    const mid = frame.at(r.x + r.width / 2, r.y + r.height / 2);

    _ = rlgl.rlCheckRenderBatchLimit(@intCast(c.n * 4));
    rlgl.rlSetTexture(tex.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(tint.r, tint.g, tint.b, tint.a);

    for (0..c.n) |i| {
        const p = c.points[i];
        const q = c.points[(i + 1) % c.n];

        for ([_]frame.Point{ mid, q, p, p }) |at| {
            const u = (tw - src_w) / 2 + (at.x - r.x) / r.width * src_w;
            const t = (th - src_h) / 2 + (at.y - r.y) / r.height * src_h;

            rlgl.rlTexCoord2f(u / tw, t / th);
            rlgl.rlVertex2f(at.x, at.y);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn mapCard(e: Entry, r: rl.Rectangle, l: Layout, solo: bool, on: bool, accent: rl.Color, a: f32) void {
    const s = l.s;
    const by = 12 * s;
    const path = frame.chamfer(frame.box(r), @splat(by));
    const face = theme.mix(theme.mix(kit.navy, kit.cream, 0.055), accent, if (on) 0.07 else 0);
    const image: rl.Rectangle = .{ .x = r.x, .y = r.y, .width = r.width, .height = l.image };

    slant.fill(path, .solid(theme.fade(face, a)));
    photo(e.map, image, .{ by, by, 0, 0 }, on, a);
    frame.outline(path, if (on) @max(2, 3.5 * s) else 1.5 * s, theme.fade(if (on) accent else theme.mix(kit.navy, kit.line, 0.95), a));

    const k = l.ink;
    const x = r.x + @as(f32, if (solo) 26 else 15) * k;
    const room = r.x + r.width - x - 12 * k;
    const top = image.y + image.height;
    const note = theme.fade(theme.mix(kit.cream, kit.muted, 0.45), a);

    if (solo) {
        const size = theme.fitInk(theme.bold, e.name, 32 * k / theme.capRatio(theme.bold), room - 8 * k);

        slant.italic(theme.bold, e.name, x, top + 40 * k, size, 0.16, theme.fade(kit.cream, a));
        frame.text(theme.body, e.note, x, top + 82 * k, 18 * k, room, note);
    } else {
        frame.text(theme.bold, e.name, x, top + 23 * k, 18 * k, room, theme.fade(kit.cream, a));
        frame.text(theme.body, e.note, x, top + 48 * k, 13.5 * k, room, note);
    }

    if (on) {
        const big: f32 = if (solo) 1.45 * s else s;
        const badge: rl.Rectangle = .{ .x = r.x + r.width - 64 * big, .y = top - 52 * big, .width = 52 * big, .height = 40 * big };
        const cx = badge.x + badge.width / 2;
        const cy = badge.y + badge.height / 2;

        frame.cut(badge, 9 * big, theme.fade(kit.yellow, a));
        frame.shape(&.{ frame.at(cx - 7 * big, cy - 10 * big), frame.at(cx + 11 * big, cy), frame.at(cx - 7 * big, cy + 10 * big) }, theme.fade(kit.navy, a));
    }
}

fn header(c: frame.Chrome) bool {
    const e = theme.reveal(0);
    const clicked = frame.back(c, e);

    frame.heading(c, c.titleX(), "CHOOSE A MAP", "", 0, e);

    return clicked;
}

fn difficultyRow(c: frame.Chrome, v: theme.View, selected: *usize, change: i32) void {
    const options = [_][:0]const u8{ "Easy", "Normal", "Hard" };
    if (change != 0) selected.* = @intCast(@mod(@as(i32, @intCast(selected.*)) + change, @as(i32, options.len)));

    const s = c.s;
    const h = @max(45 * s, if (v.touch) 9.2 * v.mm else 0);
    const w = @max(105 * s, h * 1.55);
    const gap = 6 * s;
    const right = c.card.x + c.card.width - 620 * s;
    const y = @max(c.card.y + 5 * s, c.middle() - h / 2);
    var r: rl.Rectangle = .{ .x = right - 3 * w - 2 * gap, .y = y, .width = w, .height = h };
    const a = theme.reveal(0).a;
    frame.text(theme.bold, "Difficulty", r.x - 110 * s, y + h / 2, 17 * s, 94 * s, theme.fade(kit.muted, a));

    for (options, 0..) |label, i| {
        const feel = theme.touched(theme.tag("map-difficulty", i), r, false);
        if (feel.click) selected.* = i;
        const on = selected.* == i;
        frame.button(r, s, label, .{
            .edge = if (on) kit.yellow else kit.line,
            .face = if (on) theme.mix(kit.navy, kit.yellow, 0.19) else kit.navy,
            .hover = feel.lit > 0.15,
        }, a);
        r.x += w + gap;
    }
}

pub fn pick(mode: shared.maps.Mode, warmup: ?garage.Warmup, difficulty: ?*usize) ?Map {
    const entries = collect(mode);
    var cool: f32 = 0;
    var sky = @import("environmentpicker.zig").Picker.init();

    if (entries.len == 0) return null;

    var sel: usize = @min(picked, entries.len - 1);

    rl.EnableCursor();

    while (!rl.WindowShouldClose()) {
        const dt = rl.GetFrameTime();
        var choose = false;
        var back = false;
        var dx: i32 = 0;
        var dy: i32 = 0;
        var diff: i32 = 0;

        cool = @max(0, cool - dt);

        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
        if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
        if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
        if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) choose = true;
        if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) back = true;
        if (difficulty != null) {
            if (rl.IsKeyPressed(rl.KEY_Q)) diff = -1;
            if (rl.IsKeyPressed(rl.KEY_E)) diff = 1;
        }

        const pad = padId();

        if (pad) |id| {
            const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) dx = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) dx = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) dy = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) dy = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) choose = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) back = true;
            if (difficulty != null) {
                if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) diff = -1;
                if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) diff = 1;
            }

            if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
        }

        backdrop.open(dt);
        theme.enterScene(theme.tag("maps", 0));

        const v = theme.view();
        const screen = theme.screenView();
        const l = layout(entries.len, if (mode == .combat) standard_columns else null);
        const cols = l.cols;
        const ch = l.image + l.text;
        const n: i32 = @intCast(entries.len);
        const rows: usize = (entries.len + cols - 1) / cols;

        sel = @intCast(@mod(@as(i32, @intCast(sel)) + dx, n));

        if (dy != 0) sel = below(sel, dy, cols, entries.len);

        const fc: f32 = @floatFromInt(cols);
        const fr: f32 = @floatFromInt(rows);
        const gx = @round(l.area.x + (l.area.width - l.w * fc - l.gap * (fc - 1)) / 2);
        const gy = @round(l.area.y + (l.area.height - ch * fr - l.gap * (fr - 1)) / 2);
        const accent = kit.yellow;

        kit.fill(.{ .x = 0, .y = 0, .width = screen.w, .height = screen.h }, kit.dusk, 1);
        const c = frame.chrome();

        frame.page(c, 1);

        if (header(c)) back = true;
        sky.draw(c);
        if (difficulty) |value| difficultyRow(c, v, value, diff);

        for (entries, 0..) |e, i| {
            const row = i / cols;
            const in_row = if (row + 1 == rows) entries.len - row * cols else cols;
            const shift_x = @round((fc - @as(f32, @floatFromInt(in_row))) * (l.w + l.gap) / 2);
            const col: f32 = @floatFromInt(i % cols);
            const rowf: f32 = @floatFromInt(row);
            const r: rl.Rectangle = .{ .x = gx + shift_x + (l.w + l.gap) * col, .y = gy + (ch + l.gap) * rowf, .width = l.w, .height = ch };
            const in = theme.reveal(1 + (col + rowf) * 0.8);
            const f = in.move(r);

            if (theme.pointer.moved and theme.pointer.over(f)) sel = i;

            if (theme.press(theme.tag("map", i), f)) {
                sel = i;
                choose = true;
            }

            mapCard(e, f, l, entries.len == 1, i == sel, accent, in.a);
        }

        const verb: [:0]const u8 = if (mode == .racing) "Select" else "Play";

        if (v.keyed()) {
            const keys = [_]theme.Hint{
                .{ .key = if (theme.pad_live) "L3 / R3" else "V / B", .label = "Environment" },
                .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Choose" },
                .{ .key = if (theme.pad_live) "A" else "Enter", .label = verb },
                .{ .key = if (theme.pad_live) "B" else "Esc", .label = "Back" },
                .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = "Difficulty" },
            };
            frame.footer(c, keys[0..if (difficulty == null) 4 else keys.len], theme.reveal(4).a);
        }

        if (std.c.getenv("DF_MAPSHOT")) |shot| {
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
            picked = sel;
            rl.DisableCursor();

            return entries[sel].map;
        }

        if (theme.settled() and !theme.pointer.down and dx == 0 and dy == 0) {
            if (warmup) |w| w.frame(@min(dt, 0.05));
        }
    }

    return null;
}

pub fn spinner(cx: f32, cy: f32, radius: f32, a: f32) void {
    spinnerAt(cx, cy, radius, a, @floatCast(@mod(rl.GetTime() * 300, 360)));
}

fn spinnerAt(cx: f32, cy: f32, radius: f32, a: f32, turn: f32) void {
    const colors = [_]rl.Color{ kit.yellow, theme.mix(kit.navy, kit.yellow, 0.6), kit.cream, kit.cream };

    for (colors, 0..) |color, i| {
        const from = turn + @as(f32, @floatFromInt(i)) * 90;

        rl.DrawRing(.{ .x = cx, .y = cy }, radius * 0.82, radius, from, from + 76, 24, theme.fade(color, a));
    }
}

fn logo(cx: f32, top: f32, s: f32) void {
    const wide = 620 * s;
    const band: rl.Rectangle = .{ .x = cx - wide * 0.32, .y = top + 112 * s, .width = wide * 0.64, .height = 68 * s };

    for ([_][:0]const u8{ "IRONFLARE", "BATTLE" }, [_]f32{ 84, 34 }, [_]f32{ top + 50 * s, band.y + band.height / 2 }, 0..) |word, cap, cy, i| {
        const size = cap * s / theme.capRatio(theme.body);

        if (i == 1) frame.shape(&frame.leaning(band, 18 * s), kit.yellow);

        slant.italic(theme.body, word, cx - theme.measure(theme.body, word, size) / 2, cy, size, 0.2, if (i == 1) kit.navy else kit.cream);
    }
}

var loading_phase: f32 = 0;
var loading_time: f64 = 0;

pub fn loading(label: [:0]const u8, progress: f32) void {
    const l = layout(1, null);
    const s = l.s;
    const card = l.card;
    const p = std.math.clamp(progress, 0, 1);
    const m = shared.terrain.current;
    const def = shared.maps.get(m);
    const cx = card.x + card.width / 2;
    const c = frame.chrome();
    const iw = @round(@min(1180 * s, card.width - 160 * s));
    const ih = @round(@min(iw / 2, card.height - 380 * s));
    const x = @round(cx - iw / 2);
    const y = @round(card.y + 108 * s);
    const bar_y = @round(card.y + card.height - 108 * s);
    const bar_h = @round(12 * s);
    const bar_w = iw - 96 * s;
    var buf: [64]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, "{s}  {d}%", .{ label, @as(u32, @intFromFloat(p * 100)) }, 0) catch label;

    rl.BeginDrawing();
    rl.ClearBackground(kit.dusk);

    frame.page(c, 1);
    _ = frame.title(card.x + 47 * c.s, c.middle(), c.s, "LOADING", 1);

    if (def) |d| {
        const size = theme.fitInk(theme.body, d.name, 38 * s / theme.capRatio(theme.body), iw - 16 * s);

        paint(sharp(m), .{ .x = x, .y = y, .width = iw, .height = ih }, @splat(14 * s), false, 1);
        slant.italic(theme.body, d.name, x, y + ih + 48 * s, size, 0.2, kit.cream);
        frame.text(theme.body, d.note, x, y + ih + 96 * s, 18 * s, iw, theme.mix(kit.cream, kit.muted, 0.5));
    } else {
        logo(cx, card.y + card.height / 2 - 130 * s, s);
    }

    kit.pill(.{ .x = x, .y = bar_y, .width = bar_w, .height = bar_h }, kit.line, 1);

    if (p > 0) kit.pill(.{ .x = x, .y = bar_y, .width = @max(bar_h, @round(bar_w * p)), .height = bar_h }, kit.yellow, 1);

    frame.text(theme.body, line, x, bar_y + bar_h + 28 * s, 17 * s, bar_w, kit.cream);
    spinner(x + iw - 28 * s, bar_y + bar_h / 2 + 10 * s, 28 * s, 1);

    if (std.c.getenv("DF_LOADSHOT")) |shot| {
        if (p >= 0.5) {
            rlgl.rlDrawRenderBatchActive();
            theme.screenshot(shot);
            std.c.exit(0);
        }
    }

    rl.EndDrawing();
}
