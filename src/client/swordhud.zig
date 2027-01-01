const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const touch = @import("touch.zig");
const soldier = @import("soldier.zig");
const settings = @import("settings.zig");
const game_mod = @import("game.zig");
const swordmode = @import("swordmode.zig");
const hud = @import("hud.zig");
const frame = @import("frame.zig");
const matchboard = @import("matchboard.zig");

const math = shared.math;
const finale = @import("finale.zig");
const rules = shared.swordroom;
const Game = game_mod.Game;

const keys = [_]hud.Spec{
    .{ .s = .{ .one = .sword_cut }, .a = "Cut, hold for heavy", .only = .keys },
    .{ .s = .{ .one = .sword_cut }, .a = "Cut", .only = .pad },
    .{ .s = .{ .one = .sword_heavy }, .a = "Heavy", .only = .pad },
    .{ .s = .{ .one = .sword_block }, .a = "Block" },
    .{ .s = .{ .one = .sword_dodge }, .a = "Dodge" },
    .{ .s = .{ .one = .sword_jump }, .a = "Jump" },
    .{ .s = .{ .one = .sword_bash }, .a = "Bash" },
    .{ .s = .{ .one = .sword_camera }, .a = "View" },
};

const moves = [_]hud.Spec{
    .{ .s = .{ .then = .{ .sword_dodge, .sword_cut } }, .a = "Dash cut" },
    .{ .s = .{ .sum = .{ .sword_forward, .sword_spin } }, .a = "Launch" },
    .{ .s = .{ .one = .sword_spin }, .a = "Spin cut" },
    .{ .s = .{ .then = .{ .sword_jump, .sword_spin } }, .a = "Slam" },
};

fn hintsOf(specs: []const hud.Spec, pad: bool, out: *[8]theme.Hint) []const theme.Hint {
    const list = hud.resolve(specs, pad);
    const n = @min(list.len, out.len);

    for (list[0..n], out[0..n]) |k, *h| h.* = .{ .key = k.k, .label = k.a };

    return out[0..n];
}

var trail: [swordmode.slots]f32 = @splat(100);
var wait: [swordmode.slots]f32 = @splat(0);
var round_seen: u8 = 0;

fn settle(dt: f32) void {
    for (&trail, &wait, 0..) |*t, *w, i| {
        const f = &swordmode.match.fighters[i];

        if (f.hp >= t.*) {
            t.* = f.hp;
            w.* = 0.45;

            continue;
        }

        if (f.act.helpless()) w.* = @max(w.*, 0.3);

        w.* -= dt;

        if (w.* <= 0) t.* = @max(f.hp, t.* - 70 * dt);
    }
}

fn part(r: rl.Rectangle, from: f32, to: f32, flip: bool, color: rl.Color) void {
    if (to <= from) return;

    const x = if (flip) r.x + r.width * (1 - to) else r.x + r.width * from;

    theme.round(.{ .x = x, .y = r.y, .width = r.width * (to - from), .height = r.height }, @min(r.height / 2, r.width * (to - from) / 2), color);
}

fn guardColor(f: *const rules.Fighter) rl.Color {
    if (f.act == .broken) return kit.red;

    return theme.mix(kit.red, kit.yellow, math.clamp01((f.guard - 15) / 35));
}

fn side(v: theme.View, slot: u8, name: [:0]const u8, x: f32, y: f32, w: f32, flip: bool) void {
    const f = &swordmode.match.fighters[slot];
    const health: rl.Rectangle = .{ .x = x, .y = y, .width = w, .height = v.sp(16) };
    const guard: rl.Rectangle = .{ .x = if (flip) x + w * 0.22 else x, .y = y + v.sp(22), .width = w * 0.78, .height = v.sp(7) };
    const back = theme.fade(kit.navy, 0.72);
    const hp = math.clamp01(f.hp / rules.max_hp);

    theme.round(health, health.height / 2, back);
    part(health, hp, math.clamp01(trail[slot] / rules.max_hp), flip, theme.fade(kit.cream, 0.85));
    part(health, 0, hp, flip, if (slot == swordmode.you) kit.ally else kit.red);
    theme.round(guard, guard.height / 2, back);
    part(guard, 0, math.clamp01(f.guard / rules.max_guard), flip, guardColor(f));

    const size = v.fs(20);
    const cy = y - v.sp(16);

    if (flip) theme.writeRight(theme.bold, name, x + w, cy, size, kit.cream) else theme.write(theme.bold, name, x, cy, size, kit.cream);

    if (swordmode.match.mode != .duel) return;

    const step = v.sp(20);

    for (0..rules.duel_goal) |i| {
        const at = @as(f32, @floatFromInt(i)) * step + v.sp(7);
        const px = if (flip) x + at else x + w - at;

        theme.dot(px, cy, v.sp(6), if (i < f.wins) kit.yellow else theme.fade(kit.navy, 0.72));
    }
}

var online_names: [rules.max_fighters][shared.net.name_len + 1]u8 = undefined;

fn nameOf(g: *const Game, slot: u8) [:0]const u8 {
    if (slot == swordmode.you) return "You";

    if (swordmode.hosted and !swordmode.match.fighters[slot].bot) {
        const link = @import("net.zig");
        const name = link.slotName(slot);

        if (name.len == 0 or link.slotBot(slot)) return "Opponent";

        const text = &online_names[slot];
        @memcpy(text[0..name.len], name);
        text[name.len] = 0;

        return text[0..name.len :0];
    }

    const body = swordmode.bodyOf(slot);

    return soldier.nameOf(g.bots.items[body], body);
}

fn duel(g: *const Game, v: theme.View) void {
    const m = &swordmode.match;
    const w = @min(v.width() * 0.36, v.sp(430));
    const mid = v.cx();
    const gap = v.sp(58);
    const y = v.top + v.sp(30);
    const foe: u8 = 1 - swordmode.you;
    var buf: [16]u8 = undefined;

    theme.round(.{ .x = mid - gap - w - v.sp(16), .y = v.top - v.sp(4), .width = (w + gap + v.sp(16)) * 2, .height = v.sp(76) }, v.sp(14), theme.fade(kit.navy, 0.5));
    side(v, swordmode.you, nameOf(g, swordmode.you), mid - gap - w, y, w, true);
    side(v, foe, nameOf(g, foe), mid + gap, y, w, false);

    if (m.phase != .fight and m.phase != .intro) return;

    const left = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @trunc(@ceil(m.left())))}, 0) catch "";

    theme.center(theme.heavy, left, mid, y + v.sp(4), v.fs(38), if (m.phase == .fight and m.left() < 10) kit.red else kit.cream);
}

fn brawl(g: *const Game, v: theme.View, cam: rl.Camera3D) void {
    const m = &swordmode.match;
    const w = @min(v.width() * 0.36, v.sp(360));
    const y = v.bottom - v.sp(if (touch.shown) 40 else 96);
    var buf: [48]u8 = undefined;
    var best: u8 = 0;

    for (&m.fighters, 0..) |*f, i| {
        if (f.used and i != swordmode.you) best = @max(best, f.kills);
    }

    side(v, swordmode.you, nameOf(g, swordmode.you), v.cx() - w / 2, y, w, false);

    const own = m.fighters[swordmode.you].kills;
    const secs: u32 = @trunc(@ceil(m.left()));
    const text = std.fmt.bufPrintSentinel(&buf, "{d} / {d}    Best {d}    {d}:{d:0>2}", .{ own, rules.brawl_goal, best, secs / 60, secs % 60 }, 0) catch "";
    const size = v.fs(22);
    const wide = theme.measure(theme.bold, text, size) + v.sp(36);

    theme.round(.{ .x = v.cx() - wide / 2, .y = v.top, .width = wide, .height = v.sp(40) }, v.sp(12), theme.fade(kit.navy, 0.72));
    theme.center(theme.bold, text, v.cx(), v.top + v.sp(20), size, kit.cream);

    const eye: math.Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const labels = @import("labelstack.zig");
    var stack: labels.Stack = .{};
    for (&m.fighters, 0..) |*f, i| {
        const slot: u8 = @intCast(i);

        if (slot == swordmode.you or !f.alive()) continue;

        const o = swordmode.view(slot) orelse continue;
        const p = spot(cam, o.pos.add(.{ .y = 2.05 })) orelse continue;
        const lock = m.fighters[swordmode.you].foe == slot;
        const bw = v.sp(if (lock) 92 else 64);
        if (p.x < 0 or p.x > v.w or p.y < 0 or p.y > v.h or !labels.visible(eye, o.pos.add(.{ .y = 1.38 }))) continue;
        const top = if (lock) v.sp(25) else 0;
        const wide_bar = if (lock) @max(bw, theme.measure(theme.bold, nameOf(g, slot), v.fs(17))) else bw;
        const box = stack.place(.{ .x = p.x - wide_bar / 2, .y = p.y - top, .width = wide_bar, .height = top + v.sp(if (lock) 14 else 7) }, v.sp(4), 3) orelse continue;
        const bar: rl.Rectangle = .{ .x = p.x - bw / 2, .y = box.y + top, .width = bw, .height = v.sp(7) };

        theme.round(bar, bar.height / 2, theme.fade(kit.navy, 0.72));
        part(bar, 0, math.clamp01(f.hp / rules.max_hp), false, kit.red);

        if (!lock) continue;

        const low: rl.Rectangle = .{ .x = bar.x, .y = bar.y + v.sp(10), .width = bw, .height = v.sp(4) };

        theme.round(low, low.height / 2, theme.fade(kit.navy, 0.72));
        part(low, 0, math.clamp01(f.guard / rules.max_guard), false, guardColor(f));
        theme.center(theme.bold, nameOf(g, slot), p.x, bar.y - v.sp(13), v.fs(17), kit.cream);
    }
}

fn spot(cam: rl.Camera3D, p: math.Vec3) ?rl.Vector2 {
    const ahead: math.Vec3 = .{ .x = cam.target.x - cam.position.x, .y = cam.target.y - cam.position.y, .z = cam.target.z - cam.position.z };
    const to: math.Vec3 = .{ .x = p.x - cam.position.x, .y = p.y - cam.position.y, .z = p.z - cam.position.z };

    if (ahead.dot(to) < 0.3) return null;

    return rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
}

fn call(v: theme.View, text: [:0]const u8, y: f32, px: f32, color: rl.Color, a: f32) void {
    const size = v.fs(px);

    const edge = v.sp(2);

    for ([_][2]f32{ .{ -edge, 0 }, .{ edge, 0 }, .{ 0, -edge }, .{ edge * 0.7, edge * 1.4 } }) |o| theme.center(theme.heavy, text, v.cx() + o[0], y + o[1], size, theme.fade(kit.navy, 0.55 * a));

    theme.center(theme.heavy, text, v.cx(), y, size, theme.fade(color, a));
}

fn banner(g: *const Game, v: theme.View) void {
    const m = &swordmode.match;
    const y = v.h * 0.3;
    var buf: [48]u8 = undefined;

    switch (m.phase) {
        .intro => if (m.phase_t < rules.intro_s - 0.45) {
            const text = if (m.mode == .duel) std.fmt.bufPrintSentinel(&buf, "Round {d}", .{m.round}, 0) catch "" else "Free for all";

            call(v, text, y, 64, kit.cream, math.clamp01(@min(m.phase_t * 5, (rules.intro_s - 0.45 - m.phase_t) * 6)));
        },
        .fight => if (m.phase_t < 0.7) call(v, "Fight", y, 76, kit.yellow, math.clamp01((0.7 - m.phase_t) * 4)),
        .over, .done => {
            const won = m.winner == swordmode.you;
            const text = if (m.winner == rules.none) "Draw" else if (m.phase == .done) (if (won) "Victory" else if (m.mode == .duel) "Defeat" else std.fmt.bufPrintSentinel(&buf, "{s} wins", .{nameOf(g, m.winner)}, 0) catch "") else if (won) "Round won" else "Round lost";

            const from: f32 = if (m.felled()) finale.ends + 0.25 else 0.9;

            if (m.phase_t > from) call(v, text, v.h * 0.203, 54, if (won) kit.yellow else kit.cream, math.clamp01((m.phase_t - from) * 4));
        },
        .waiting => call(v, "Waiting for a fighter", y, 40, kit.cream, 1),
    }
}

fn prompts(v: theme.View, pad: bool, cam: rl.Camera3D) void {
    const m = &swordmode.match;
    const me = &m.fighters[swordmode.you];

    if (m.phase != .fight or !me.alive()) return;

    if (swordmode.note.life > 0) call(v, swordmode.note.text, v.h * 0.72, 30, if (swordmode.note.good) kit.yellow else kit.red, math.clamp01(swordmode.note.life * 4));

    if (me.foe == rules.none) return;

    const foe = swordmode.view(me.foe) orelse return;
    const head = spot(cam, foe.pos.add(.{ .y = 2.15 })) orelse return;
    const p: rl.Vector2 = .{ .x = head.x, .y = @max(head.y, v.top + v.sp(104)) };
    const button: [:0]const u8 = if (touch.shown) "" else binds.key(.sword_cut, pad);

    if (foe.act == .broken) {
        const size = v.fs(26);
        const text: [:0]const u8 = "Finish";
        const kw = if (button.len > 0) theme.hintsWidth(&.{.{ .key = button, .label = "" }}, 0) else 0;
        const wide = kw + theme.measure(theme.bold, text, size);

        if (button.len > 0) theme.hints(&.{.{ .key = button, .label = "" }}, p.x - wide / 2, p.y, 0, 1);

        theme.write(theme.bold, text, p.x - wide / 2 + kw, p.y, size, kit.yellow);
    } else if (foe.red and (foe.act == .charge or foe.act == .heavy)) {
        theme.center(theme.heavy, "Dodge", p.x, p.y, v.fs(28), kit.red);
    }
}

pub fn draw(g: *const Game, cam: rl.Camera3D, pad: bool) void {
    const v = theme.view();
    const m = &swordmode.match;

    settle(rl.GetFrameTime());

    if (swordmode.over()) return;

    const dim: f32 = if (m.mode != .duel) 0 else if (m.phase == .intro) math.clamp01(1.15 - m.phase_t * 3.2) else if (m.phase == .over) math.clamp01(1 - (m.rest() - m.phase_t) * 4) else 0;

    if (dim > 0) rl.DrawRectangle(0, 0, rl.GetScreenWidth(), rl.GetScreenHeight(), theme.fade(kit.navy, dim));

    if (finale.running()) {
        const bar = v.h * 0.085 * finale.frame();

        rl.DrawRectangleV(.{ .x = 0, .y = 0 }, .{ .x = @floatFromInt(rl.GetScreenWidth()), .y = bar }, rl.BLACK);
        rl.DrawRectangleV(.{ .x = 0, .y = v.h - bar }, .{ .x = @floatFromInt(rl.GetScreenWidth()), .y = bar + 1 }, rl.BLACK);

        if (!swordmode.hosted and !touch.shown and finale.skippable()) {
            const hint = [_]theme.Hint{.{ .key = binds.key(.sword_jump, pad), .label = "Hold to skip" }};

            theme.hints(&hint, v.right - theme.hintsWidth(&hint, 0), v.h - bar / 2, 0, 0.45 + math.clamp01(swordmode.leaving / 0.45) * 0.55);
        }

        return;
    }

    if (m.mode == .duel) duel(g, v) else brawl(g, v, cam);

    prompts(v, pad, cam);
    banner(g, v);

    const learn: f32 = switch (m.mode) {
        .duel => if (m.round > 1 or m.phase == .done) 0 else if (m.phase == .over) math.clamp01(1 - m.phase_t * 2) else 1,
        .brawl => if (m.phase == .intro) 1 else if (m.phase == .fight) math.clamp01((25 - m.phase_t) * 2) else 0,
    };

    if (!touch.shown and learn > 0) {
        var list: [8]theme.Hint = undefined;

        column(v, hintsOf(&moves, pad, &list), false, learn);
        column(v, hintsOf(&keys, pad, &list), true, learn);
    }
}

fn column(v: theme.View, list: []const theme.Hint, right: bool, a: f32) void {
    const pad = v.sp(14);
    const step = v.sp(40);
    var key: f32 = 0;
    var label: f32 = 0;

    for (list) |h| {
        const lead = theme.hintsWidth(&.{.{ .key = h.key, .label = "" }}, 0);

        key = @max(key, lead);
        label = @max(label, theme.hintsWidth(&.{h}, 0) - lead);
    }

    const wide = key + label + pad * 2;
    const tall = step * @as(f32, @floatFromInt(list.len)) + pad;
    const x = if (right) v.right - wide else v.left;

    theme.round(.{ .x = x, .y = v.bottom - tall, .width = wide, .height = tall }, v.sp(12), theme.fade(kit.navy, 0.5 * a));

    for (list, 0..) |h, i| {
        const lead = theme.hintsWidth(&.{.{ .key = h.key, .label = "" }}, 0);

        theme.hints(&.{h}, x + pad + key - lead, v.bottom - tall + pad / 2 + step * (@as(f32, @floatFromInt(i)) + 0.5), 0, a);
    }
}

pub fn results(pad: bool) matchboard.Choice {
    const s = frame.scale();
    const u = frame.unit();
    const keyed = theme.view().keyed() or pad;
    const m = &swordmode.match;
    const me = &m.fighters[swordmode.you];
    const won = m.winner == swordmode.you;
    const title = 34 * s;
    const button_h = frame.rowHeight();
    const tall = 18 * u;
    const gap = 2 * u;
    const top = frame.padY() + title + frame.headGap();
    const foot = frame.footGap() + button_h + frame.footPad(s, true);
    const r = frame.middle(96 * u, top + tall + foot);
    const left = r.x + 5 * u;
    const right = r.x + r.width - 5 * u;
    const title_cy = r.y + frame.padY() + title / 2;
    var text: [4][48]u8 = undefined;
    const rival = &m.fighters[1 - @min(swordmode.you, 1)];
    var place: u8 = 1;

    for (&m.fighters) |*f| {
        if (f.used and f != me and f.kills > me.kills) place += 1;
    }

    const pair = m.mode == .duel;
    const first = if (pair) std.fmt.bufPrintSentinel(&text[1], "{d}", .{me.wins}, 0) catch "" else std.fmt.bufPrintSentinel(&text[1], "#{d}", .{place}, 0) catch "";
    const second = std.fmt.bufPrintSentinel(&text[2], "{d}", .{if (pair) rival.wins else me.kills}, 0) catch "";
    const third = std.fmt.bufPrintSentinel(&text[3], "{d}", .{if (pair) swordmode.perfects else me.deaths}, 0) catch "";
    const stats = [_][2][:0]const u8{
        .{ if (pair) "YOUR ROUNDS" else "PLACE", first },
        .{ if (pair) "THEIR ROUNDS" else "KILLS", second },
        .{ if (pair) "PERFECT BLOCKS" else "DEATHS", third },
    };
    const w = @floor((right - left - gap * (stats.len - 1)) / stats.len);

    frame.dim(0.55);
    frame.card(r, s, 1);
    _ = frame.title(left + u, title_cy, s, if (won) "YOU WIN" else "YOU LOSE", 1);

    for (stats, 0..) |stat, i| {
        const box: rl.Rectangle = .{ .x = left + (w + gap) * @as(f32, @floatFromInt(i)), .y = r.y + top, .width = w, .height = tall };
        const lit = i == 0 and won;

        frame.framed(box, 9 * s, if (lit) 2.5 * s else 1.5 * s, if (lit) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, if (lit) kit.yellow else kit.cream, if (lit) 0.1 else 0.045));
        frame.centred(theme.bold, stat[1], box.x + w / 2, box.y + tall * 0.42, 44 * s, w - 4 * u, kit.cream);
        frame.centred(theme.bold, stat[0], box.x + w / 2, box.y + tall * 0.78, 14 * s, w - 4 * u, kit.muted);
    }

    const labels = [_][:0]const u8{ "NEW MATCH", "MAIN MENU" };
    const marks = [_]theme.Icon{ .refresh, .home };
    const buttons_key = if (pad) [_][:0]const u8{ "A", "B" } else [_][:0]const u8{ "Enter", "Esc" };
    const acts = [_]matchboard.Choice{ .again, .menu };
    const bw = frame.slimWidth(s, &.{ .{ .label = "NEW MATCH", .key = if (keyed) "Enter" else "" }, .{ .label = "MAIN MENU", .key = if (keyed) "Esc" else "" } });
    const buttons = frame.slimRow(2, r.x + r.width / 2, r.y + r.height - frame.footPad(s, true) - button_h, s, bw, button_h);
    var picked: matchboard.Choice = .none;

    for (labels, marks, buttons_key, acts, 0..) |label, mark, key, act, i| {
        const touching = kit.hit(buttons[i]);
        const click = theme.press(theme.tag("swordover", i), touching);

        frame.slim(buttons[i], s, label, .{ .icon = mark, .key = if (keyed) key else "", .primary = i == 0, .hover = kit.hovering(touching) }, 1);

        if (click) picked = act;
    }

    if (rl.IsKeyPressed(rl.KEY_ENTER)) picked = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) picked = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) picked = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) picked = .menu;
    }

    return if (m.phase_t > 3) picked else .none;
}
