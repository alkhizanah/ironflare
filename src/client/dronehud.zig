const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ui = @import("ui.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const minimap = @import("minimap.zig");
const touch = @import("touch.zig");
const hud = @import("hud.zig");
const game_mod = @import("game.zig");
const dronemode = @import("dronemode.zig");
const dronematch = @import("dronematch.zig");
const dronecrash = @import("dronecrash.zig");
const dronereplay = @import("dronereplay.zig");
const dronespec = @import("dronespec.zig");
const dronetitle = @import("dronetitle.zig");
const fpvcam = @import("fpvcam.zig");
const cfg = @import("dronecfg.zig");
const dronemissions = @import("dronemissions.zig");
const droneweapons = shared.droneweapons;
const frame = @import("frame.zig");
const render = @import("render.zig");

const drone = shared.drone;
const strike = shared.dronestrike;
const plan = shared.dronemission;
const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;

const map_reach: f32 = 45;
const ally_ink = ui.rgba(120, 184, 255, 255);
const foe_ink = ui.rgba(255, 92, 84, 255);
const shield_ink = ui.rgba(120, 184, 255, 255);
const energy_ink = kit.yellow;

const keyboard = [_]hud.Key{
    .{ .k = "WASD", .a = "Move" },      .{ .k = "Mouse", .a = "Look" },
    .{ .k = "Space", .a = "Climb" },    .{ .k = "Ctrl / C", .a = "Descend" },
    .{ .k = "Shift", .a = "Boost" },    .{ .k = "X", .a = "Brake" },
    .{ .k = "LMB", .a = "Blaster" },    .{ .k = "RMB / F", .a = "Missile" },
    .{ .k = "Esc", .a = "Free mouse" },
};

const controller = [_]hud.Key{
    .{ .k = "LS", .a = "Move" },      .{ .k = "RS", .a = "Look" },
    .{ .k = "RB / A", .a = "Climb" }, .{ .k = "LB", .a = "Descend" },
    .{ .k = "L3 / B", .a = "Boost" }, .{ .k = "X", .a = "Brake" },
    .{ .k = "RT", .a = "Blaster" },   .{ .k = "LT", .a = "Missile" },
    .{ .k = "Start", .a = "Pause" },
};

const keyboard_dive = [_]hud.Key{
    .{ .k = "WASD", .a = "Move" },      .{ .k = "Mouse", .a = "Look" },
    .{ .k = "Space", .a = "Climb" },    .{ .k = "Ctrl / C", .a = "Dive" },
    .{ .k = "Shift", .a = "Boost" },    .{ .k = "X", .a = "Brake" },
    .{ .k = "LMB", .a = "Detonate" },   .{ .k = "RMB / F", .a = "Detonate" },
    .{ .k = "Esc", .a = "Free mouse" },
};

const controller_dive = [_]hud.Key{
    .{ .k = "LS", .a = "Move" },      .{ .k = "RS", .a = "Look" },
    .{ .k = "RB / A", .a = "Climb" }, .{ .k = "LB", .a = "Dive" },
    .{ .k = "L3 / B", .a = "Boost" }, .{ .k = "X", .a = "Brake" },
    .{ .k = "RT", .a = "Detonate" },  .{ .k = "LT", .a = "Detonate" },
    .{ .k = "Start", .a = "Pause" },
};

pub fn binds(pad: bool) []const hud.Key {
    if (dronematch.kamikaze(0)) return if (pad) &controller_dive else &keyboard_dive;

    return if (pad) &controller else &keyboard;
}

pub fn modeName() [:0]const u8 {
    return switch (dronemode.mode) {
        .free => "FREE FLIGHT",
        .deathmatch => "TEAM DEATHMATCH",
        .ffa => "FREE FOR ALL",
        .survival => "SURVIVAL",
        .missions => "MISSION",
    };
}

fn shade(ink: rl.Color) rl.Color {
    return ui.fade(kit.navy, 0.72 * @as(f32, @floatFromInt(ink.a)) / 255);
}

fn say(font: rl.Font, text: [:0]const u8, x: f32, y: f32, size: f32, u: f32, ink: rl.Color) void {
    const off = @max(1, u);

    ui.text(font, text, x + off, y + off, size, shade(ink));
    ui.text(font, text, x - off * 0.6, y + off * 0.3, size, ui.fade(shade(ink), 0.6));
    ui.text(font, text, x, y, size, ink);
}

fn sayMid(font: rl.Font, text: [:0]const u8, cx: f32, y: f32, size: f32, u: f32, ink: rl.Color) void {
    say(font, text, cx - ui.width(font, text, size) / 2, y, size, u, ink);
}

fn strip(x: f32, y: f32, w: f32, h: f32, frac: f32, ink: rl.Color) void {
    rl.DrawRectangleRec(.{ .x = x - h * 0.15, .y = y - h * 0.15, .width = w + h * 0.3, .height = h * 1.3 }, ui.fade(kit.navy, 0.6));
    rl.DrawRectangleRec(.{ .x = x, .y = y, .width = w * std.math.clamp(frac, 0, 1), .height = h }, ink);
}

fn speedAndHeight(cx: f32, cy: f32, u: f32) void {
    const s = dronemode.state;
    const out = 300 * u;
    const size = 36 * u;
    const note = 20 * u;
    var a: [16]u8 = undefined;
    var b: [16]u8 = undefined;

    if (cfg.v.show_speed) {
        const text = print(&a, "{d}", .{@as(u32, @intFromFloat(@round(s.speed() * 3.6)))});
        const unit: [:0]const u8 = "km/h";
        const right = cx - out;

        say(theme.bold, text, right - ui.width(theme.bold, text, size), cy - size / 2, size, u, if (s.boosting) energy_ink else kit.cream);
        say(theme.body, unit, right - ui.width(theme.body, unit, note), cy + size / 2 + 2 * u, note, u, kit.cream);
    }

    if (cfg.v.show_height) {
        const alt = dronemode.altitude();
        const top = alt >= drone.ceiling - 0.6;
        const text = print(&b, "{d}", .{@as(i32, @intFromFloat(@round(@max(0, alt))))});
        const ink = if (top) kit.yellow else kit.cream;

        say(theme.bold, text, cx + out, cy - size / 2, size, u, ink);
        say(theme.body, if (top) "m, ceiling" else "m", cx + out, cy + size / 2 + 2 * u, note, u, ink);
    }
}

fn signalMark(x: f32, y: f32, u: f32) f32 {
    var buf: [8]u8 = undefined;
    const level = dronemode.signal;
    const ink = if (level < 0.3) foe_ink else kit.cream;
    const text = print(&buf, "{d}%", .{@as(u32, @intFromFloat(@round(level * 100)))});
    const size = 21 * u;

    for (0..4) |i| {
        const k: f32 = @floatFromInt(i);
        const h = (6 + 4 * k) * u;
        const lit = level > 0.05 + 0.24 * k;
        const bar: rl.Rectangle = .{ .x = x + 7 * u * k, .y = y + 19 * u - h, .width = 4.8 * u, .height = h };

        rl.DrawRectangleRec(.{ .x = bar.x - u, .y = bar.y - u, .width = bar.width + 2 * u, .height = bar.height + 2 * u }, ui.fade(kit.navy, 0.5));
        rl.DrawRectangleRec(bar, if (lit) ink else ui.fade(kit.cream, 0.3));
    }

    say(theme.bold, text, x + 36 * u, y, size, u, ink);

    return 36 * u + ui.width(theme.bold, "100%", size);
}

fn batteryMark(x: f32, y: f32, u: f32) f32 {
    var buf: [8]u8 = undefined;
    const level = dronemode.battery;
    const low = level < 0.2;
    const blink = low and @mod(rl.GetTime(), 0.8) < 0.3;
    const ink = if (low) foe_ink else kit.cream;
    const text = print(&buf, "{d}%", .{@as(u32, @intFromFloat(@ceil(level * 100)))});
    const size = 21 * u;
    const box: rl.Rectangle = .{ .x = x, .y = y + 3 * u, .width = 30 * u, .height = 16 * u };

    rl.DrawRectangleRec(.{ .x = box.x - u, .y = box.y - u, .width = box.width + 5 * u, .height = box.height + 2 * u }, ui.fade(kit.navy, 0.55));
    rl.DrawRectangleLinesEx(box, @max(1, 1.5 * u), ink);
    rl.DrawRectangleRec(.{ .x = box.x + box.width, .y = box.y + 4.5 * u, .width = 3 * u, .height = box.height - 9 * u }, ink);

    if (!blink) rl.DrawRectangleRec(.{ .x = box.x + 3 * u, .y = box.y + 3 * u, .width = (box.width - 6 * u) * level, .height = box.height - 6 * u }, ink);

    say(theme.bold, text, x + 40 * u, y, size, u, ink);

    return 40 * u + ui.width(theme.bold, "100%", size);
}

fn gauges(x: f32, y: f32, u: f32) void {
    const s = dronemode.state;
    const w = 150 * u;
    const row = 25 * u;
    const low = s.health / s.hull_max < 0.3;
    const names = [_][:0]const u8{ "Hull", "Shield", "Boost" };
    const fracs = [_]f32{ s.health / s.hull_max, s.shield / s.shield_max, s.energy };
    const inks = [_]rl.Color{ if (low) foe_ink else kit.cream, shield_ink, energy_ink };

    for (names, fracs, inks, 0..) |name, frac, ink, i| {
        const at = y + row * @as(f32, @floatFromInt(i));

        say(theme.bold, name, x, at, 19 * u, u, kit.cream);
        strip(x + 68 * u, at + 7 * u, w, 7 * u, frac, ink);
    }
}

fn status(x: f32, y: f32, u: f32) void {
    var at = x;

    if (cfg.v.show_battery) at += batteryMark(at, y, u) + 20 * u;
    if (cfg.v.show_signal) _ = signalMark(at, y, u);
}

fn batteryNote(cx: f32, cy: f32, u: f32) void {
    if (!cfg.v.show_battery or dronemode.battery > 0.2) return;

    const word: [:0]const u8 = if (dronemode.battery <= 0) "Battery empty, coming down" else "Battery low";

    sayMid(theme.bold, word, cx, cy + 96 * u, 22 * u, u, foe_ink);
}

pub fn upper(buf: []u8, text: []const u8) [:0]const u8 {
    const n = @min(text.len, buf.len - 1);

    for (text[0..n], buf[0..n]) |ch, *out| out.* = std.ascii.toUpper(ch);

    buf[n] = 0;

    return buf[0..n :0];
}

fn modeTag(x: f32, y: f32, u: f32) void {
    var obuf: [48]u8 = undefined;
    var tbuf: [48]u8 = undefined;
    const mission = dronemode.mode == .missions;
    const title = if (mission) upper(&tbuf, dronemissions.current().name) else modeName();
    const map = if (mission) plan.objective(&dronematch.field, dronemissions.current(), &obuf) else if (shared.maps.current()) |d| d.name else "";

    say(theme.bold, title, x, y, 23 * u, u, kit.cream);
    say(theme.bold, map, x, y + 26 * u, 19 * u, u, kit.cream);
}

fn hurt(g: *const Game, w: f32, h: f32, u: f32, cx: f32, cy: f32) void {
    const a = std.math.clamp(g.hurt_flash / 0.4, 0, 1);
    const red = ui.fade(kit.red, a * 0.2);
    const clear = ui.fade(kit.red, 0);
    const edge: c_int = @intFromFloat(44 * u);
    const wi: c_int = @intFromFloat(w);
    const hi: c_int = @intFromFloat(h);
    const ang = -90 - g.hurt_dir * 180 / std.math.pi;

    rl.DrawRectangleGradientV(0, 0, wi, edge, red, clear);
    rl.DrawRectangleGradientV(0, hi - edge, wi, edge, clear, red);
    rl.DrawRectangleGradientH(0, 0, edge, hi, red, clear);
    rl.DrawRectangleGradientH(wi - edge, 0, edge, hi, clear, red);
    rl.DrawRing(.{ .x = cx, .y = cy }, 84 * u, 88 * u, ang - 18, ang + 18, 16, ui.fade(kit.red, a * 0.7));
}

fn watching(cx: f32, cy: f32, u: f32) void {
    var buf: [48]u8 = undefined;
    const i = dronespec.who;
    const st = dronematch.stateOf(i);
    const name = print(&buf, "{s}", .{dronematch.name(i)});
    const y = 2 * cy - 170 * u;
    const w = 180 * u;

    sayMid(theme.body, "Watching", cx, y, 18 * u, u, ui.fade(kit.cream, 0.85));
    sayMid(theme.heavy, name, cx, y + 24 * u, 30 * u, u, if (dronematch.enemy(0, i)) foe_ink else ally_ink);
    strip(cx - w / 2, y + 66 * u, w, 6 * u, st.health / st.hull_max, kit.cream);
    sayMid(theme.body, "Fire for the next pilot", cx, y + 84 * u, 16 * u, u, ui.fade(kit.cream, 0.85));
}

fn downed(cx: f32, cy: f32, u: f32) void {
    if (dronespec.on) return watching(cx, cy, u);
    if (dronecrash.on and !dronecrash.outside()) return;

    var buf: [40]u8 = undefined;
    const me = dronematch.fighters[0];
    const spent = me.out or (!dronematch.online and !dronematch.mayRespawn());
    const title: [:0]const u8 = if (me.sacrificed) "DETONATED" else if (spent) "OUT OF DRONES" else "DRONE LOST";
    const left = @max(0, dronematch.respawnDelay() - dronemode.down_for);
    const note = if (dronemode.mode == .free and !dronematch.online) "" else if (spent and dronematch.mode == .survival) "Back when the wave is cleared" else if (spent) "Your wingmen fight on" else print(&buf, "Back in {d}", .{@as(u32, @intFromFloat(@ceil(left)))});

    sayMid(theme.heavy, title, cx, cy - 210 * u, 34 * u, u, kit.cream);
    sayMid(theme.bold, note, cx, cy - 164 * u, 16 * u, u, ui.fade(kit.cream, 0.85));
}

pub fn draw(g: *const Game, font: rl.Font) void {
    if (dronetitle.up or dronereplay.playing) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500) * @as(f32, if (touch.shown) 1.25 else 1);
    const cx = w / 2;
    const cy = h / 2;
    const v = theme.screenView();
    const edge = 26 * u;
    const top_y = if (touch.shown) v.top else edge;
    const flying = dronemode.orbit == null and !dronemode.state.destroyed and !dronematch.over();
    const flash = dronecrash.flash();

    if (flash > 0) rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = w, .height = h }, ui.fade(ui.rgba(255, 244, 222, 255), flash * 0.7));

    if (g.hurt_flash > 0 and !dronecrash.on) hurt(g, w, h, u, cx, cy);

    if (dronematch.over()) return;

    targets(g, u);
    markers(g, font, u);

    if (dronemode.state.destroyed) downed(cx, cy, u) else if (flying) {
        hud.hipMark(cx, cy, u, 6 * u, kit.cream);
        hitMark(g, cx, cy, u);

        if (dronematch.kamikaze(0)) dive(cx, cy, u) else weapon(font, cx, cy, u);

        warning(font, cx, cy, u);
        speedAndHeight(cx, cy, u);
        batteryNote(cx, cy, u);
    }

    const map = if (cfg.v.show_map and dronematch.on()) minimap.combat(g, .{}) else null;

    if (map) |m| blips(g, m, u);

    score(cx, top_y, u);
    killFeed(font, if (map) |m| m.x + m.width else w - edge, if (map) |m| m.y + m.height + 12 * u else top_y, u);
    waveBanner(cx, cy, u);

    const left = if (touch.shown) hud.touchHealthLeft(w, h, u) else edge;

    modeTag(left, top_y, u);
    if (@import("settings.zig").show_fps) {
        const below = if (flying) @as(f32, 174) else 56;
        hud.fpsBadge(@round(left), @round(top_y + below * u), @min(h / 900, w / 1500));
    }

    if (!flying) return;

    status(left, top_y + 60 * u, u);
    gauges(left, top_y + 92 * u, u);
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn hitMark(g: *const Game, cx: f32, cy: f32, u: f32) void {
    if (g.hit_marker <= 0) return;

    const a = std.math.clamp(g.hit_marker / 0.15, 0, 1);
    const col = ui.fade(if (g.hit_marker > 0.2) foe_ink else kit.cream, a);
    const inner = 9 * u;
    const outer = 17 * u;

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ -1, 1 }, .{ 1, 1 } }) |d| {
        rl.DrawLineEx(.{ .x = cx + d[0] * inner, .y = cy + d[1] * inner }, .{ .x = cx + d[0] * outer, .y = cy + d[1] * outer }, 2.2 * u, col);
    }
}

fn weapon(font: rl.Font, cx: f32, cy: f32, u: f32) void {
    const gun = dronematch.fighters[0].gun;
    const w = 64 * u;
    const y = cy + 34 * u;

    if (gun.heat > 0.02) {
        ui.bar(cx - w / 2, y, w, 3 * u, gun.heat, if (gun.jammed) foe_ink else kit.cream);

        if (gun.jammed) {
            const word: [:0]const u8 = "OVERHEAT";

            ui.caps(font, word, cx - ui.width(font, word, 17 * u) / 2, y + 6 * u, 17 * u, foe_ink);
        }
    }

    const ready = gun.missile_wait <= 0;
    const r = 3.5 * u;
    const mx = cx + 30 * u;
    const my = cy - 30 * u;

    if (ready) rl.DrawCircleV(.{ .x = mx, .y = my }, r, kit.yellow) else rl.DrawRing(.{ .x = mx, .y = my }, r - 1.2 * u, r, -90, -90 + 360 * (1 - gun.missile_wait / droneweapons.missile_gap), 20, ui.fade(kit.cream, 0.6));
}

fn markers(g: *const Game, font: rl.Font, u: f32) void {
    if (!dronematch.on()) return;

    const v = dronemode.last_view orelse return;
    const cam = render.camera(g, v);
    const sw: f32 = @floatFromInt(rl.GetScreenWidth());
    const sh: f32 = @floatFromInt(rl.GetScreenHeight());

    var labels: @import("labelstack.zig").Stack = .{};
    for (1..dronematch.count) |i| {
        if (!dronematch.alive(i)) continue;

        const f = dronematch.fighters[i];
        const foe = dronematch.enemy(0, i);

        if (foe and !f.seen) continue;

        const at = f.state.pos.add(.{ .y = 0.55 });
        const to = at.sub(v.eye);
        const d = to.length();

        if (d > 150 or to.dot(v.forward) <= 0.2) continue;

        const raw = fpvcam.place(rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam));

        if (raw.x < 0 or raw.y < 0 or raw.x > sw or raw.y > sh) continue;

        if (!@import("labelstack.zig").visible(v.eye, f.state.pos)) continue;

        const ink = if (foe) foe_ink else ally_ink;
        const bar_w = 40 * u;
        const life = drone.life(&f.state);
        var nbuf: [24]u8 = undefined;
        const label = print(&nbuf, "{s}", .{dronematch.name(i)});
        const size = 19 * u;
        const tw = ui.width(theme.bold, label, size);
        const width = @max(tw, bar_w) + 6 * u;
        const left = std.math.clamp(raw.x - width / 2, 0, @max(0, sw - width));
        const box = labels.place(.{ .x = left, .y = raw.y - 24 * u, .width = width, .height = 24 * u }, 4 * u, 3) orelse continue;
        const p: rl.Vector2 = .{ .x = box.x + width / 2, .y = box.y + box.height };

        say(theme.bold, label, p.x - tw / 2, p.y - 24 * u, size, u, ui.fade(ink, 0.95));
        rl.DrawRectangleRec(.{ .x = p.x - bar_w / 2, .y = p.y - 3 * u, .width = bar_w, .height = 3 * u }, ui.fade(kit.navy, 0.6));
        rl.DrawRectangleRec(.{ .x = p.x - bar_w / 2, .y = p.y - 3 * u, .width = bar_w * std.math.clamp(life, 0, 1), .height = 3 * u }, ink);
        _ = font;
    }
}

fn targetInk(k: strike.Kind, goal: bool) rl.Color {
    if (goal) return kit.yellow;

    return if (strike.spec(k).range > 0) foe_ink else ui.fade(kit.cream, 0.8);
}

fn targets(g: *const Game, u: f32) void {
    if (!dronematch.striking() or dronematch.over()) return;

    const v = dronemode.last_view orelse return;
    const cam = render.camera(g, v);
    const sw: f32 = @floatFromInt(rl.GetScreenWidth());
    const sh: f32 = @floatFromInt(rl.GetScreenHeight());
    const goals = plan.objectiveKinds(dronemissions.current().goal);
    const f = &dronematch.field;
    const middle: rl.Vector2 = .{ .x = sw / 2, .y = sh / 2 };
    var aimed: ?Tag = null;
    var goal_shown = false;
    var next: ?Vec3 = null;
    var next_d: f32 = std.math.inf(f32);

    for (f.targets[0..f.count]) |*t| {
        if (!t.used or t.dead or t.escaped) continue;

        const goal = std.mem.indexOfScalar(strike.Kind, goals, t.kind) != null;
        const at = t.center().add(.{ .y = strike.spec(t.kind).radius * 0.9 });
        const to = at.sub(v.eye);
        const d = to.length();

        if (goal and d < next_d) {
            next = at;
            next_d = d;
        }

        if (d > 420 or to.dot(v.forward) <= 0.15 * d) continue;

        const p = fpvcam.place(rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam));

        if (p.x < 0 or p.y < 0 or p.x > sw or p.y > sh) continue;

        if (goal) goal_shown = true;

        const ink = targetInk(t.kind, goal);
        const r = (if (goal) @as(f32, 8) else 6) * u;
        const hp = std.math.clamp(t.hp / strike.spec(t.kind).hp, 0, 1);
        const fade: f32 = if (t.disabled) 0.55 else 0.95;

        rl.DrawLineEx(.{ .x = p.x, .y = p.y - r }, .{ .x = p.x + r, .y = p.y }, 2 * u, ui.fade(ink, fade));
        rl.DrawLineEx(.{ .x = p.x + r, .y = p.y }, .{ .x = p.x, .y = p.y + r }, 2 * u, ui.fade(ink, fade));
        rl.DrawLineEx(.{ .x = p.x, .y = p.y + r }, .{ .x = p.x - r, .y = p.y }, 2 * u, ui.fade(ink, fade));
        rl.DrawLineEx(.{ .x = p.x - r, .y = p.y }, .{ .x = p.x, .y = p.y - r }, 2 * u, ui.fade(ink, fade));

        if (d > 160 and !goal) continue;

        const bw = 30 * u;
        const off = std.math.hypot(p.x - middle.x, p.y - middle.y);

        rl.DrawRectangleRec(.{ .x = p.x - bw / 2, .y = p.y - r - 7 * u, .width = bw, .height = 3 * u }, ui.fade(kit.navy, 0.6));
        rl.DrawRectangleRec(.{ .x = p.x - bw / 2, .y = p.y - r - 7 * u, .width = bw * hp, .height = 3 * u }, ink);

        if (aimed == null or off < aimed.?.off) aimed = .{ .kind = t.kind, .x = p.x, .y = if (off < 60 * u) middle.y - 62 * u else p.y + r + 4 * u, .d = d, .off = off };
    }

    if (aimed) |t| {
        var buf: [32]u8 = undefined;
        const label = print(&buf, "{s} {d} M", .{ strike.spec(t.kind).label, @as(u32, @intFromFloat(@round(t.d))) });
        const size = 19 * u;

        say(theme.bold, label, t.x - ui.width(theme.bold, label, size) / 2, t.y, size, u, kit.cream);
    }

    if (goal_shown or dronemode.state.destroyed) return;

    if (next) |at| bearing(at.sub(v.eye), v, next_d, middle, u);
}

const Tag = struct { kind: strike.Kind, x: f32, y: f32, d: f32, off: f32 };

fn bearing(to: Vec3, v: game_mod.View, d: f32, middle: rl.Vector2, u: f32) void {
    const x = to.dot(v.right);
    const y = -to.dot(v.up);
    const long = std.math.hypot(x, y);

    if (long < 0.01) return;

    const dx = x / long;
    const dy = y / long;
    const cx = middle.x + dx * 250 * u;
    const cy = middle.y + dy * 250 * u;
    const long_side = 13 * u;
    const wide = 10 * u;
    var buf: [16]u8 = undefined;
    const label = print(&buf, "{d} M", .{@as(u32, @intFromFloat(@round(d)))});
    const size = 19 * u;

    rl.DrawTriangle(.{ .x = cx + dx * long_side, .y = cy + dy * long_side }, .{ .x = cx + dy * wide, .y = cy - dx * wide }, .{ .x = cx - dy * wide, .y = cy + dx * wide }, kit.yellow);
    say(theme.bold, label, cx - dx * 28 * u - ui.width(theme.bold, label, size) / 2, cy - dy * 20 * u - size / 2, size, u, kit.cream);
}

fn blips(g: *const Game, r: rl.Rectangle, u: f32) void {
    const ahead = shared.math.flatDir(g.yaw);
    const right = ahead.cross(shared.math.up);
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    const scale = r.width / (map_reach * 2);
    const dot = 8 * u;
    const edge = r.width / 2 - dot;

    if (dronematch.striking()) {
        const goals = plan.objectiveKinds(dronemissions.current().goal);
        const f = &dronematch.field;

        for (f.targets[0..f.count]) |*t| {
            if (!t.used or t.dead or t.escaped) continue;

            const goal = std.mem.indexOfScalar(strike.Kind, goals, t.kind) != null;

            blip(t.pos.sub(g.player.pos), ahead, right, cx, cy, scale, edge, dot, targetInk(t.kind, goal), goal);
        }
    }

    if (!dronematch.on()) return;

    for (1..dronematch.count) |i| {
        if (!dronematch.alive(i)) continue;

        const f = &dronematch.fighters[i];
        const foe = dronematch.enemy(0, i);

        if (foe and !f.seen) continue;

        blip(f.state.pos.sub(g.player.pos), ahead, right, cx, cy, scale, edge, dot, if (foe) foe_ink else ally_ink, false);
    }
}

fn blip(away: Vec3, ahead: Vec3, right: Vec3, cx: f32, cy: f32, scale: f32, edge: f32, dot: f32, ink: rl.Color, keep: bool) void {
    const x = away.dot(right) * scale;
    const y = -away.dot(ahead) * scale;
    const far = @max(1, @max(@abs(x), @abs(y)) / edge);

    if (far > 1 and !keep) return;

    const size = if (far > 1) dot * 0.75 else dot;

    rl.DrawRectangleRec(.{ .x = @round(cx + x / far - size / 2), .y = @round(cy + y / far - size / 2), .width = size, .height = size }, ink);
}

fn warning(font: rl.Font, cx: f32, cy: f32, u: f32) void {
    if (dronematch.threat <= 0) return;

    const word: [:0]const u8 = if (dronematch.threat >= 1) "Locked on" else "Air defense in range";
    const size = 18 * u;
    const w = ui.width(theme.bold, word, size);
    const blink = dronematch.threat < 1 or @mod(rl.GetTime(), 0.5) < 0.3;

    if (!blink) return;

    say(theme.bold, word, cx - w / 2, cy + 58 * u, size, u, if (dronematch.threat >= 1) foe_ink else kit.yellow);
    _ = font;
}

fn dive(cx: f32, cy: f32, u: f32) void {
    const s = dronemode.state;
    const fast = std.math.clamp(s.speed() / 30, 0, 1);
    const r = 26 * u;
    const ink = if (fast > 0.7) foe_ink else kit.yellow;
    const word: [:0]const u8 = if (touch.shown) "FIRE TO DETONATE" else if (theme.pad_live) "RT TO DETONATE" else "CLICK TO DETONATE";

    rl.DrawRing(.{ .x = cx, .y = cy }, r - 2 * u, r, -90, -90 + 360 * fast, 40, ui.fade(ink, 0.85));
    sayMid(theme.bold, word, cx, cy + 34 * u, 19 * u, u, kit.cream);
}

fn clock(buf: []u8) [:0]const u8 {
    const whole: u32 = @intFromFloat(@ceil(@max(0, dronematch.left)));

    return print(buf, "{d}:{d:0>2}", .{ whole / 60, whole % 60 });
}

fn cell(x: f32, y: f32, w: f32, u: f32, label: [:0]const u8, value: [:0]const u8, ink: rl.Color) void {
    sayMid(theme.heavy, value, x + w / 2, y, 30 * u, u, ink);
    sayMid(theme.bold, label, x + w / 2, y + 33 * u, 18 * u, u, ui.fade(kit.cream, 0.8));
}

fn score(cx: f32, y: f32, u: f32) void {
    if (!dronematch.on() or dronematch.mode == .free) return;

    const cw = 96 * u;
    const x = cx - cw * 1.5;
    var a: [16]u8 = undefined;
    var b: [16]u8 = undefined;
    var c: [16]u8 = undefined;

    switch (dronematch.mode) {
        .deathmatch => {
            const mine = dronematch.fighters[0].team & 1;

            cell(x, y, cw, u, "Your team", print(&a, "{d}", .{dronematch.scores[mine]}), ally_ink);
            cell(x + cw, y, cw, u, "Time", clock(&b), kit.cream);
            cell(x + cw * 2, y, cw, u, "Enemy", print(&c, "{d}", .{dronematch.scores[1 - mine]}), foe_ink);
        },
        .ffa => {
            var top: u16 = 0;

            for (dronematch.fighters[1..dronematch.count]) |f| top = @max(top, f.kills);

            cell(x, y, cw, u, "You", print(&a, "{d}", .{dronematch.fighters[0].kills}), kit.cream);
            cell(x + cw, y, cw, u, "Time", clock(&b), kit.cream);
            cell(x + cw * 2, y, cw, u, "Leader", print(&c, "{d}", .{top}), foe_ink);
        },
        .missions => {
            const m = dronemissions.current();
            const t = plan.tally(&dronematch.field, m);
            const what: [:0]const u8 = switch (m.goal) {
                .convoy => "Convoy",
                .defense => "Air defense",
                .depot => "Depot",
                .artillery => "Battery",
            };

            cell(x, y, cw, u, "Time", clock(&a), if (dronematch.left < 30) foe_ink else kit.cream);
            cell(x + cw, y, cw, u, what, print(&b, "{d}/{d}", .{ t.done, t.total }), kit.yellow);
            cell(x + cw * 2, y, cw, u, "Drones", print(&c, "{d}", .{dronematch.lives}), kit.cream);
        },
        .survival => {
            cell(x, y, cw, u, "Wave", print(&a, "{d}", .{dronematch.wave}), kit.cream);
            cell(x + cw, y, cw, u, "Hostiles", print(&b, "{d}", .{dronematch.wave_left}), foe_ink);
            cell(x + cw * 2, y, cw, u, "Lives", print(&c, "{d}", .{dronematch.lives}), kit.cream);
        },
        else => {},
    }
}

fn killFeed(font: rl.Font, right: f32, top: f32, u: f32) void {
    const size = 18 * u;
    const row = 28 * u;
    const pad: f32 = 0;

    for (dronematch.feed[0..dronematch.feed_count], 0..) |e, k| {
        var kb: [24]u8 = undefined;
        var vb: [24]u8 = undefined;
        const ground = e.what != null;
        const crash = e.escaped or (!ground and e.killer == e.victim);
        const killer = print(&kb, "{s}", .{dronematch.name(e.killer)});
        const victim = if (ground) print(&vb, "{s}", .{strike.spec(e.what.?).label}) else print(&vb, "{s}", .{dronematch.name(e.victim)});
        const verb: [:0]const u8 = if (e.escaped) "escaped" else if (ground) "destroyed" else if (crash and e.victim < dronematch.max_fighters and dronematch.fighters[e.victim].sacrificed) "detonated" else if (crash) "crashed" else "downed";
        const kw = if (crash) 0 else ui.width(theme.bold, killer, size) + 8 * u;
        const ww = ui.width(font, verb, size);
        const vw = ui.width(theme.bold, victim, size);
        const w = pad * 2 + kw + ww + 8 * u + vw;
        const y = top + row * @as(f32, @floatFromInt(k));
        const a = std.math.clamp(e.life, 0, 1);
        const x = right - w;

        const ty = y + (row - 4 * u - size) / 2;
        var at = x + pad;

        if (crash) {
            say(theme.bold, victim, at, ty, size, u, ui.fade(if (ground) foe_ink else side(e.victim), a));
            at += vw + 8 * u;
            say(font, verb, at, ty, size, u, ui.fade(kit.cream, 0.8 * a));
        } else {
            say(theme.bold, killer, at, ty, size, u, ui.fade(side(e.killer), a));
            at += kw;
            say(font, verb, at, ty, size, u, ui.fade(kit.cream, 0.8 * a));
            at += ww + 8 * u;
            say(theme.bold, victim, at, ty, size, u, ui.fade(if (ground) foe_ink else side(e.victim), a));
        }
    }
}

fn side(i: usize) rl.Color {
    if (i == 0) return kit.yellow;

    if (i >= dronematch.max_fighters) return foe_ink;

    return if (dronematch.enemy(0, i)) foe_ink else ally_ink;
}

fn waveBanner(cx: f32, cy: f32, u: f32) void {
    if (dronematch.mode != .survival or dronematch.phase != .between or dronemode.state.destroyed) return;

    var buf: [32]u8 = undefined;
    const title = print(&buf, "WAVE {d} INCOMING", .{dronematch.wave + 1});

    sayMid(theme.heavy, title, cx, cy - 130 * u, 28 * u, u, kit.cream);
}

pub const Action = enum { none, again, menu };

const Pick = enum { none, again, replay, menu };

var results_seen: f64 = 0;
var results_since: f64 = 0;

fn alone() bool {
    return dronematch.mode == .free and !dronematch.online;
}

fn headline() [:0]const u8 {
    if (alone()) return if (dronemode.ended == .battery) "BATTERY EMPTY" else "DRONE LOST";

    if (dronematch.mode == .survival) return if (dronemissions.record) "NEW BEST" else "DRONES LOST";

    if (dronematch.mode == .missions) return if (dronematch.outcome == .won) "MISSION COMPLETE" else "MISSION FAILED";

    return switch (dronematch.outcome) {
        .won => "VICTORY",
        .lost => "DEFEAT",
        else => "DRAW",
    };
}

pub fn covering() bool {
    return dronetitle.up or dronematch.settled();
}

pub fn screens(g: *Game, pad: bool) Action {
    if (dronetitle.up) return if (dronetitle.overlay(pad) == .home) .menu else .none;

    if (dronereplay.playing) {
        dronereplay.overlay(pad);

        return .none;
    }

    switch (results(pad)) {
        .none => {},
        .again => return .again,
        .menu => return .menu,
        .replay => dronereplay.begin(g),
    }

    return .none;
}

fn results(pad: bool) Pick {
    const v = theme.view();
    const s = frame.scale();
    const u = frame.unit();
    const keyed = v.keyed() or pad;
    const n = dronematch.count;
    const mission = dronematch.mode == .missions;
    const lines = if (mission) breakdown() else &[_]Line{};
    const free = alone();
    const shown_rows = if (free) flight_rows else if (mission) lines.len + 1 else livePilots();
    const hd = frame.head(s, "VICTORY", 34 * s, 0);
    const button_h = frame.rowHeight();
    const labels_h: f32 = 13 * s + 2 * u;
    const foot_h = frame.footGap() + button_h + frame.footPad(s, true);
    const row_h = 38 * s;
    const rows_top = hd.content + labels_h;
    const again = dronereplay.ready();
    const bw = frame.slimWidth(s, &.{ .{ .label = "PLAY AGAIN", .key = "Enter" }, .{ .label = "MAIN MENU", .key = "Esc" } });
    const r = frame.middle(@max(900 * s, @as(f32, if (again) 3 else 2) * bw + 50 * u), rows_top + @as(f32, @floatFromInt(shown_rows)) * row_h + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    const now = rl.GetTime();
    var action: Pick = .none;
    var sub_buf: [48]u8 = undefined;

    if (now - results_seen > 0.25) results_since = now;

    results_seen = now;

    const ready = now - results_since > 0.6;

    frame.dim(1);
    frame.card(r, s, 1);

    const title_cy = r.y + hd.title_cy;
    const title_end = frame.title(left + u, title_cy, s, headline(), 1);
    const mine = dronematch.fighters[0].team & 1;
    const sub = switch (dronematch.mode) {
        .deathmatch => print(&sub_buf, "Your team {d}  Enemy {d}", .{ dronematch.scores[mine], dronematch.scores[1 - mine] }),
        .ffa => print(&sub_buf, "Placed {d} of {d}", .{ dronematch.rank(0), livePilots() }),
        .missions => if (dronematch.outcome == .won) print(&sub_buf, "{s}", .{dronemissions.current().name}) else print(&sub_buf, "{s}", .{dronemissions.fail_reason}),
        .survival => print(&sub_buf, "Reached wave {d}  Best {d}", .{ dronematch.wave, @max(dronemissions.bestWave(), dronematch.wave -| 1) }),
        .free => print(&sub_buf, "{s}", .{if (shared.maps.current()) |d| d.name else "Free flight"}),
    };
    const sub_w = @min(frame.width(theme.bold, sub, 18 * s), right - title_end);

    frame.text(theme.bold, sub, right - sub_w, title_cy, 18 * s, sub_w + s, kit.cream);
    frame.rule(left, right, r.y + hd.rule_y, s, 1);

    const col_team = left + 24 * s;
    const col_name = left + 64 * s;
    const col_kills = left + wide * 0.62;
    const col_deaths = left + wide * 0.8;
    const rows_y = r.y + rows_top;
    const heads = if (free) [_][:0]const u8{ "THIS FLIGHT", "", "" } else if (mission) [_][:0]const u8{ "TARGET", "DESTROYED", "POINTS" } else if (dronematch.mode == .survival) [_][:0]const u8{ "PILOT", "KILLS", "LOSSES" } else [_][:0]const u8{ "PILOT", "KILLS", "DEATHS" };

    for (heads, [_]f32{ col_name, col_kills, col_deaths }) |label, x| {
        frame.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * s, 13 * s, wide * 0.2, kit.muted);
    }

    if (free) {
        flightRows(left, wide, rows_y, row_h, s, col_name, col_deaths);
    } else if (mission) {
        missionRows(lines, left, wide, rows_y, row_h, s, col_name, col_kills, col_deaths);
    } else pilotRows(n, left, wide, rows_y, row_h, s, col_team, col_name, col_kills, col_deaths);

    const button_y = r.y + r.height - frame.footPad(s, true) - button_h;
    var buttons: [3]rl.Rectangle = undefined;
    var wait_buf: [24]u8 = undefined;
    const first: [:0]const u8 = if (dronematch.online) print(&wait_buf, "NEXT ROUND {d}", .{@as(u32, @intFromFloat(@ceil(@max(0, dronematch.left))))}) else if (free) "FLY AGAIN" else "PLAY AGAIN";
    const names = [_][:0]const u8{ first, "REPLAY", "MAIN MENU" };
    const marks = [_]theme.Icon{ if (dronematch.online) .timer else .refresh, .play, .home };
    const acts = [_]Pick{ if (dronematch.online) .none else .again, .replay, .menu };
    const pads = [_][:0]const u8{ "A", "X", "B" };
    const keys = [_][:0]const u8{ "Enter", "R", "Esc" };

    if (again) {
        buttons = frame.slimRow(3, r.x + r.width / 2, button_y, s, bw, button_h);
    } else {
        const pair = frame.slimRow(2, r.x + r.width / 2, button_y, s, bw, button_h);

        buttons = .{ pair[0], pair[0], pair[1] };
    }

    for (names, marks, acts, 0..) |label, mark, act, i| {
        if (act == .replay and !again) continue;

        const e = theme.reveal(@floatFromInt(i));
        const reach = kit.hit(e.move(buttons[i]));
        const click = theme.press(theme.tag("droneresult", i), reach);
        const hint: [:0]const u8 = if (dronematch.online and i == 0) "" else if (pad) pads[i] else keys[i];

        frame.slim(e.move(buttons[i]), s, label, .{ .icon = mark, .key = if (keyed) hint else "", .primary = i == 0 and !dronematch.online, .hover = kit.hovering(reach) }, e.a);

        if (click and ready) action = act;
    }

    if (!ready) return .none;

    if (rl.IsKeyPressed(rl.KEY_ENTER) and !dronematch.online) action = .again;
    if (rl.IsKeyPressed(rl.KEY_R) and again) action = .replay;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN) and !dronematch.online) action = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .menu;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT) and again) action = .replay;
    }

    return action;
}

const flight_rows = 5;

fn flightRows(left: f32, wide: f32, rows_y: f32, row_h: f32, s: f32, col_name: f32, col_value: f32) void {
    const f = dronemode.flight;
    var bufs: [flight_rows][24]u8 = undefined;
    const whole: u32 = @intFromFloat(@round(f.time));
    const names = [flight_rows][:0]const u8{ "Time in the air", "Distance", "Top speed", "Highest point", "Battery left" };
    const values = [flight_rows][:0]const u8{
        print(&bufs[0], "{d}:{d:0>2}", .{ whole / 60, whole % 60 }),
        print(&bufs[1], "{d} m", .{@as(u32, @intFromFloat(@round(f.distance)))}),
        print(&bufs[2], "{d} km/h", .{@as(u32, @intFromFloat(@round(f.top * 3.6)))}),
        print(&bufs[3], "{d} m", .{@as(u32, @intFromFloat(@round(f.high)))}),
        print(&bufs[4], "{d}%", .{@as(u32, @intFromFloat(@ceil(dronemode.battery * 100)))}),
    };

    for (names, values, 0..) |name, value, i| {
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(i)), .width = wide, .height = row_h };
        const mid = row.y + row_h / 2;

        if (i % 2 == 0) frame.stripe(row, s, 1);

        frame.text(theme.bold, name, col_name, mid, 17 * s, wide * 0.5, kit.cream);
        frame.text(theme.bold, value, col_value, mid, 17 * s, wide * 0.2, kit.cream);
    }
}

fn before(a: usize, b: usize) bool {
    const fa = dronematch.fighters[a];
    const fb = dronematch.fighters[b];

    if (fa.kills != fb.kills) return fa.kills > fb.kills;

    return fa.deaths < fb.deaths;
}

fn pilotRows(n: usize, left: f32, wide: f32, rows_y: f32, row_h: f32, s: f32, col_team: f32, col_name: f32, col_kills: f32, col_deaths: f32) void {
    var order: [dronematch.max_fighters]usize = undefined;
    var shown: usize = 0;

    for (0..n) |i| {
        if (!dronematch.fighters[i].live and i != 0) continue;

        order[shown] = i;
        shown += 1;
    }

    for (1..shown) |i| {
        var j = i;

        while (j > 0 and before(order[j], order[j - 1])) : (j -= 1) std.mem.swap(usize, &order[j], &order[j - 1]);
    }

    for (order[0..shown], 0..) |who, place| {
        const f = dronematch.fighters[who];
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(place)), .width = wide, .height = row_h };
        const mid = row.y + row_h / 2;
        var nb: [24]u8 = undefined;
        var kb: [8]u8 = undefined;
        var db: [8]u8 = undefined;

        if (place % 2 == 0) frame.stripe(row, s, 1);

        if (who == 0) frame.selected(.{ .x = row.x, .y = row.y + s, .width = row.width, .height = row.height - 2 * s }, s * 0.55, 1);

        if (dronematch.mode != .ffa) rl.DrawCircleV(.{ .x = col_team + 6 * s, .y = mid }, 5 * s, if (f.team == dronematch.fighters[0].team) ally_ink else foe_ink);

        frame.text(theme.bold, print(&nb, "{s}", .{dronematch.name(who)}), col_name, mid, 17 * s, col_kills - col_name - 20 * s, kit.cream);
        frame.text(theme.bold, print(&kb, "{d}", .{f.kills}), col_kills, mid, 17 * s, 80 * s, kit.cream);
        frame.text(theme.bold, print(&db, "{d}", .{f.deaths}), col_deaths, mid, 17 * s, 80 * s, kit.muted);
    }
}

const Line = struct { label: [:0]const u8 = "", done: u16 = 0, total: u16 = 0, points: u32 = 0, bonus: bool = false };

var line_buf: [strike.kind_count + 3]Line = undefined;

fn breakdown() []const Line {
    const f = &dronematch.field;
    const res = dronemissions.result;
    var n: usize = 0;

    for (0..strike.kind_count) |k| {
        if (f.placed[k] == 0) continue;

        line_buf[n] = .{ .label = strike.specs[k].label, .done = f.destroyed[k], .total = f.placed[k], .points = @as(u32, f.destroyed[k]) * strike.specs[k].points };
        n += 1;
    }

    line_buf[n] = .{ .label = "Time left", .points = res.time, .bonus = true };
    line_buf[n + 1] = .{ .label = "Drones left", .points = res.lives, .bonus = true };
    line_buf[n + 2] = .{ .label = "Total", .points = res.total, .bonus = true };

    return line_buf[0 .. n + 3];
}

fn star(cx: f32, cy: f32, r: f32, ink: rl.Color) void {
    var pts: [10]rl.Vector2 = undefined;

    for (&pts, 0..) |*p, i| {
        const a = -std.math.pi / 2.0 + @as(f32, @floatFromInt(i)) * std.math.pi / 5.0;
        const d = if (i % 2 == 0) r else r * 0.45;

        p.* = .{ .x = cx + @cos(a) * d, .y = cy + @sin(a) * d };
    }

    for (0..10) |i| {
        const a = pts[i];
        const b = pts[(i + 1) % 10];

        rl.DrawTriangle(.{ .x = cx, .y = cy }, b, a, ink);
    }
}

fn missionRows(lines: []const Line, left: f32, wide: f32, rows_y: f32, row_h: f32, s: f32, col_name: f32, col_kills: f32, col_deaths: f32) void {
    const res = dronemissions.result;
    const top: rl.Rectangle = .{ .x = left, .y = rows_y, .width = wide, .height = row_h };
    const mid = top.y + row_h / 2;
    var nb: [48]u8 = undefined;

    for (0..3) |k| {
        const on = k < res.stars;

        star(col_name + 12 * s + @as(f32, @floatFromInt(k)) * 30 * s, mid, 11 * s, if (on) kit.yellow else ui.fade(kit.cream, 0.18));
    }

    const why = print(&nb, "{s}{s}{s}", .{ if (res.stars > 0) "Complete" else "Not complete", if (res.fast) "  Fast" else "", if (res.clean) "  No drones lost" else "" });

    frame.text(theme.bold, why, col_name + 100 * s, mid, 15 * s, wide * 0.5, kit.muted);

    if (dronemissions.record) frame.text(theme.bold, "NEW BEST", col_deaths, mid, 15 * s, 120 * s, kit.yellow);

    for (lines, 1..) |line, place| {
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(place)), .width = wide, .height = row_h };
        const y = row.y + row_h / 2;
        var lb: [16]u8 = undefined;
        var pb: [16]u8 = undefined;
        const last = place == lines.len;

        if (place % 2 == 0) frame.stripe(row, s, 1);

        if (last) frame.selected(.{ .x = row.x, .y = row.y + s, .width = row.width, .height = row.height - 2 * s }, s * 0.55, 1);

        frame.text(theme.bold, line.label, col_name, y, 17 * s, col_kills - col_name - 20 * s, if (line.bonus) kit.muted else kit.cream);

        if (!line.bonus) frame.text(theme.bold, print(&lb, "{d}/{d}", .{ line.done, line.total }), col_kills, y, 17 * s, 80 * s, if (line.done == line.total) kit.yellow else kit.cream);

        frame.text(theme.bold, print(&pb, "{d}", .{line.points}), col_deaths, y, 17 * s, 100 * s, if (last) kit.yellow else kit.cream);
    }
}

fn livePilots() usize {
    var n: usize = 0;

    for (dronematch.fighters[0..dronematch.count]) |f| n += @intFromBool(f.live);

    return @max(n, 1);
}
