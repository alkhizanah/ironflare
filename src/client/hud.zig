const std = @import("std");
const brawl = @import("brawl.zig");
const brawlview = @import("brawlview.zig");
const nitroview = @import("nitroview.zig");
const speedfeel = @import("speedfeel.zig");
const nitro = @import("nitro.zig");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const ui = @import("ui.zig");
const touch = @import("touch.zig");
const theme = @import("theme.zig");
const menu = @import("menu.zig");
const settings = @import("settings.zig");
const game_mod = @import("game.zig");
const icons_mod = @import("icons.zig");
const kit = @import("kit.zig");
const minimap = @import("minimap.zig");
const battle = @import("battle.zig");
const touchart = @import("touchart.zig");
const hints = @import("hints.zig");
const battlehud = @import("battlehud.zig");
const records = @import("records.zig");
const frame = @import("frame.zig");
const net = @import("net.zig");
const energy = @import("energy.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const pointshud = @import("pointshud.zig");
const startlights = @import("startlights.zig");
const bendsign = @import("bendsign.zig");
const dronemode = @import("dronemode.zig");
const jetmode = @import("jetmode.zig");
const jethud = @import("jethud.zig");
const dronehud = @import("dronehud.zig");
const scopeview = @import("scopeview.zig");

const weapons = shared.weapons;
const race_rules = shared.race;
const Game = game_mod.Game;
const View = game_mod.View;
const v2 = ui.v2;

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.mem.printSentinel(buf, fmt, args, 0) catch "";
}

fn shadowLine(a: rl.Vector2, b: rl.Vector2, thick: f32, color: rl.Color) void {
    rl.DrawLineEx(a, b, thick + 2.5, reticleShadow(color));
    rl.DrawLineEx(a, b, thick, color);
}

fn reticleShadow(color: rl.Color) rl.Color {
    return ui.fade(ui.ink, 0.6 * @as(f32, @floatFromInt(color.a)) / 255);
}

fn outlinedDot(cx: f32, cy: f32, radius: f32, color: rl.Color) void {
    const at = v2(cx, cy);

    rl.DrawCircleV(at, radius + 1.25, reticleShadow(color));
    rl.DrawCircleV(at, radius, color);
}

pub var asking = false;
pub var left_edge: ?f32 = null;

pub fn draw(g: *const Game, view: View, font: rl.Font, icons: *const icons_mod.Icons, playing: bool, pad: bool) void {
    if (g.racing or g.race.phase == .results) {
        raceHud(g, view, icons, playing, pad);

        return;
    }

    const wheel = @import("driving.zig");

    if (playing and @import("battle.zig").active() and wheel.place == 0) {
        if (wheel.current(g)) |ridden| speedfeel.lines(ridden);
    }

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const cx = w / 2;
    const cy = h / 2;
    var buf: [96]u8 = undefined;

    font_ref = font;
    left_edge = null;

    if (jetmode.active) {
        if (!playing) return pause(g, pad, .none);

        if (!net.dialogUp() and !jetmode.over()) {
            jethud.draw(g);
            cornerFps(w, h, u);
        }

        return;
    }

    if (swordmode.active()) {
        if (!playing) return pause(g, pad, .none);

        return cornerFps(w, h, u);
    }

    if (dronemode.active) {
        if (!playing) return pause(g, pad, .none);

        if (!net.dialogUp()) {
            dronehud.draw(g, font);
        }

        return;
    }

    if (!playing) {
        pause(g, pad, .none);

        if (!touch.shown and !asking and !menu.showing and !net.dialogUp() and !@import("air.zig").flying() and !@import("driving.zig").driver()) {
            inventoryRow(g, font, icons, u, w, h);
        }

        return;
    }
    if (net.dialogUp()) return;

    if (g.move_debug and g.parkourEnabled()) {
        const p = &g.player;
        const state = &p.parkour;
        const label = if (state.glide > 0) "superglide" else @tagName(state.mode);
        const cells = [_]kit.Cell{.{ .text = print(&buf, "{s}   {d:.1} m/s   vertical {d:.1}   lurch {d:.2}s   fatigue {d:.2}s   pull {d:.2}s", .{ label, p.vel.flatLength(), p.vel.y, state.lurch, @max(0, 0.8 - state.recovery), if (state.mode == .mantle) @max(0, 0.32 - state.elapsed) else 0 }) }};
        kit.infoBar(22 * u, 94 * u, u, &cells);
    }
    if (scopeFilled(g)) {
        crosshair(g, view, cx, cy, u);

        if (g.hurt_flash > 0) hurt(g, w, h, u, cx, cy);

        eliminated(g, u, cx, cy, &buf);

        return banner(g, font, u, cx, h, &buf);
    }

    if (g.hurt_flash > 0) hurt(g, w, h, u, cx, cy);

    const bare = touch.shown and net.board_open;
    const in_air = @import("air.zig").flying() or battle.airborne();
    const at_wheel = @import("driving.zig").driver();

    const on_court = tennis.active();

    if (!in_air and !at_wheel and !bare and !on_court) crosshair(g, view, cx, cy, u);

    if (!in_air and !at_wheel and !bare and !on_court and !battle.active()) ammoCue(g, cx, cy, u, pad);

    if (bare or battle.watching()) {} else if (touch.shown) {
        const hp = print(&buf, "{d}", .{@as(u32, @intFromFloat(@ceil(g.hp)))});
        const health = @max(ui.width(theme.heavy, hp, 44 * u), ui.width(theme.heavy, "100", 44 * u)) + 222 * u;
        vitals(g, font, u, touchHealthLeft(w, h, u) + 14 * u, touchHealthBase(u), &buf, health);
        dock(g, font, icons, u, w, h, &buf);
    } else {
        vitals(g, font, u, 36 * u, h - 32 * u, &buf, null);

        const covered = if (net.board_dialog) |board| rl.CheckCollisionRecs(board, inventoryRect(0, u, w, h)) else false;

        if (!in_air and !at_wheel and !covered) inventory(g, font, icons, u, w, h, &buf);
    }

    const air_alert = if (bare) battlehud.AirAlert{} else battlehud.airAlert(g);
    if (!bare) battlehud.draw(g, view, font, pad, air_alert);

    const map = if (bare or on_court) null else minimap.combat(g, air_alert);

    if (!bare) pointshud.draw(g, view, u, w, h, if (touch.shown) @round(touch.besidePause(w, h).y - 17 * u) else @round(22 * u));

    feed(g, font, u, w, if (map) |r| r.y + r.height + 12 * u else 76 * u, &buf);
    eliminated(g, u, cx, cy, &buf);
    @import("robofx.zig").notice(cx, h);
    banner(g, font, u, cx, h, &buf);
    shotCall(g, u, cx, cy, &buf);
    verdict(g, view, u);
    prompt(g, font, u, cx, cy, pad, &buf);

    if (settings.show_fps) {
        const anchor = touch.besidePause(w, h);
        const aside = if (theme.view().touch) left_edge else null;
        const px = aside orelse if (touch.shown) anchor.x else 22 * u;
        const py = if (aside != null) theme.view().top else if (touch.shown) anchor.y - 17 * u else 22 * u;

        fpsBadge(@round(px), @round(py), u);
    }
}

fn cornerFps(w: f32, h: f32, u: f32) void {
    if (!settings.show_fps) return;

    const beside = touch.besidePause(w, h);

    fpsBadge(@round(if (touch.shown) beside.x else 22 * u), @round(if (touch.shown) beside.y - 17 * u else 22 * u), u);
}

pub fn fpsBadge(x: f32, y: f32, u: f32) void {
    var buf: [24]u8 = undefined;
    const measured = rl.GetFPS();
    const refresh = if (@import("assets.zig").mobile or settings.vsync) @import("bench.zig").refresh() else 0;
    const n = if (refresh > 0) @min(measured, @as(c_int, @intFromFloat(@round(refresh)))) else measured;
    const dot: rl.Color = if (n >= 55) ui.rgba(96, 214, 120, 255) else if (n >= 30) ui.rgba(255, 196, 90, 255) else ui.red;
    const cells = [_]kit.Cell{.{ .text = print(&buf, "{d} FPS", .{n}), .dot = dot }};

    kit.infoBar(x, y, u, &cells);
}

pub fn raceTime(buf: []u8, value: f32) [:0]const u8 {
    if (value <= 0) return "--:--.---";

    const millis: u32 = @intFromFloat(@max(0, value) * 1000);
    const minutes = millis / 60000;
    const seconds = millis / 1000 % 60;
    const rest = millis % 1000;

    return print(buf, "{d:0>2}:{d:0>2}.{d:0>3}", .{ minutes, seconds, rest });
}

fn raceStat(v: theme.View, x: f32, mid: f32, label: [:0]const u8, value: [:0]const u8, label_w: f32, size: f32, color: rl.Color) void {
    theme.write(theme.body, label, x, mid, v.fs(17), theme.fade(kit.muted, 0.9));
    theme.write(theme.heavy, value, x + label_w, mid, size, color);
}

const Ride = enum { none, car, bike };

const race_basics = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &.{ .car_left, .car_right } } }, .a = "Steer" },
    .{ .s = .{ .one = .car_brake }, .a = "Brake" },
    .{ .s = .{ .one = .car_drift }, .a = "Drift" },
    .{ .s = .{ .one = .car_boost }, .a = "Nitro" },
    .{ .s = .{ .one = .car_shock }, .a = "Shockwave" },
    .{ .s = .{ .one = .car_camera }, .a = "Camera" },
    .{ .s = .{ .one = .car_reset }, .a = "Reset" },
    .{ .s = binds.pause, .a = "Pause" },
};

const race_arms = [_]Spec{
    .{ .s = .{ .one = .car_fire }, .a = "Shoot" },
    .{ .s = .{ .list = &.{ .car_prev, .car_next } }, .a = "Gun" },
    .{ .s = .{ .one = .car_trick }, .a = "360 / Roll" },
};

const car_keys = race_basics ++ [_]Spec{.{ .s = .{ .one = .car_lean }, .a = "Lean out" }} ++ race_arms;
const car_keys_out = race_basics ++ [_]Spec{.{ .s = .{ .one = .car_lean }, .a = "Lean in" }} ++ race_arms;

const bike_keys = [_]Spec{
    .{ .s = .{ .one = .bike_drift }, .a = "Drift" },
    .{ .s = .{ .one = .bike_boost }, .a = "Nitro" },
    .{ .s = .{ .one = .bike_shock }, .a = "Shockwave" },
    .{ .s = .{ .one = .bike_hit_left }, .a = "Hit left" },
    .{ .s = .{ .one = .bike_hit_right }, .a = "Hit right" },
    .{ .s = .{ .one = .bike_kick }, .a = "Kick" },
    .{ .s = .{ .one = .bike_grab }, .a = "Grab" },
    .{ .s = .{ .one = .bike_fire }, .a = "Shoot / grab", .only = .pad },
    .{ .s = .{ .one = .bike_block }, .a = "Deflect" },
    .{ .s = .{ .list = &.{ .bike_slot1, .bike_slot2, .bike_slot3, .bike_slot4 } }, .a = "Weapon" },
    .{ .s = .{ .one = .bike_target }, .a = "Target" },
    .{ .s = binds.pause, .a = "Pause" },
};

const bike_list = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &.{ .bike_left, .bike_right } } }, .a = "Steer" },
    .{ .s = .{ .all = .bike_brake }, .a = "Brake" },
    .{ .s = .{ .all = .bike_drift }, .a = "Drift" },
    .{ .s = .{ .all = .bike_boost }, .a = "Nitro" },
    .{ .s = .{ .twice = .bike_gas }, .a = "Nitro" },
    .{ .s = .{ .all = .bike_shock }, .a = "Shockwave" },
    .{ .s = .{ .all = .bike_hit_left }, .a = "Hit left" },
    .{ .s = .{ .all = .bike_hit_right }, .a = "Hit right" },
    .{ .s = .{ .raw = .{ .pad = "Hold", .keys = "Hold" } }, .a = "Charged hit" },
    .{ .s = .{ .all = .bike_fire }, .a = "Fire gun", .only = .keys },
    .{ .s = .{ .all = .bike_fire }, .a = "Shoot / grab", .only = .pad },
    .{ .s = .{ .all = .bike_kick }, .a = "Kick" },
    .{ .s = .{ .all = .bike_grab }, .a = "Grab" },
    .{ .s = .{ .all = .bike_block }, .a = "Deflect" },
    .{ .s = .{ .all = .bike_trick }, .a = "360" },
    .{ .s = .{ .list = &.{ .bike_slot1, .bike_slot2, .bike_slot3, .bike_slot4 } }, .a = "Weapon type" },
    .{ .s = .{ .list = &.{ .bike_prev, .bike_next } }, .a = "All weapons" },
    .{ .s = .{ .all = .bike_target }, .a = "Next target" },
    .{ .s = .{ .all = .bike_load }, .a = "Reload" },
    .{ .s = .{ .all = .bike_camera }, .a = "Camera" },
    .{ .s = .{ .all = .bike_reset }, .a = "Reset" },
    .{ .s = binds.pause, .a = "Pause" },
};

fn raceSpecs(ride: Ride) []const Spec {
    if (ride == .bike) return &bike_keys;

    return if (brawl.lean_latch.on) &car_keys_out else &car_keys;
}

fn rideOf(g: *const Game) Ride {
    if (!g.racing) return .none;

    return if (g.vehicles[shared.race.player_slot].twoWheeled()) .bike else .car;
}

fn raceHud(g: *const Game, view: View, icons: *const icons_mod.Icons, playing: bool, pad: bool) void {
    const v = theme.view();
    const state = &g.race;

    if (!playing) return pause(g, pad, rideOf(g));

    if (nitro.skip & 64 == 0) speedfeel.lines(g.vehicles[shared.race.player_slot]);

    if (state.fade > 0) rl.DrawRectangle(0, 0, rl.GetScreenWidth(), rl.GetScreenHeight(), ui.fade(ui.rgba(10, 11, 13, 255), state.fade / shared.race.escape_fade));

    nitroview.under(g);

    if (state.phase != .results and !@import("raceonline.zig").lobbyUp()) {
        const player = shared.race.player_slot;
        const bike = g.vehicles[player].twoWheeled();
        const touch_row = touch.shown;
        var lap_buf: [32]u8 = undefined;
        var pos_buf: [32]u8 = undefined;
        const lap = print(&lap_buf, "{d}/{d}", .{ state.currentLap(player), state.config.laps });
        const online = @import("raceonline.zig");
        const rank = if (online.active) online.position() else state.position(player);
        const timed = online.ranked();
        const pos = if (timed) raceTime(&pos_buf, state.racers[player].total) else if (rank) |place| print(&pos_buf, "{d}/{d}", .{ place, online.racers() }) else "-";
        const pad_x = v.sp(16);
        const big = v.fs(26);
        const label_w = v.up(theme.measure(theme.body, "POS", v.fs(17))) + v.sp(12);
        const pos_w = label_w + v.up(theme.measure(theme.heavy, "11/11", big)) + v.sp(16);
        const first_label: [:0]const u8 = if (timed) "TIME" else "POS";
        const first_label_w = v.up(theme.measure(theme.body, first_label, v.fs(17))) + v.sp(12);
        const first_w = if (timed) first_label_w + v.up(theme.measure(theme.heavy, "00:00.000", big)) + v.sp(16) else pos_w;
        const lap_h = if (touch_row) touch.raceHudTile(v) else v.up(big * 1.9);
        const left = if (touch_row) v.left + lap_h + v.sp(12) else v.left;
        const top = v.top;
        const place: rl.Rectangle = .{ .x = left, .y = top, .width = first_w + pos_w + pad_x * 2 - v.sp(16), .height = lap_h };

        startlights.hud_alpha = startlights.calm(state);

        theme.round(place, v.sp(12), theme.fade(kit.navy, 0.66 * startlights.hud_alpha));
        raceStat(v, place.x + pad_x, place.y + lap_h / 2, first_label, pos, first_label_w, big, theme.fade(kit.mint, startlights.hud_alpha));
        raceStat(v, place.x + pad_x + first_w, place.y + lap_h / 2, "LAP", lap, label_w, big, theme.fade(kit.cream, startlights.hud_alpha));

        const map_size = if (settings.minimap) minimap.raceSize() else 0;
        const map_left = v.right - map_size;
        const rack = if (touch_row) touch.racePack(v, touch.rack(v, bike)) else rl.Rectangle{ .x = map_left, .y = top, .width = 0, .height = 0 };
        const right_bottom = @max(top + map_size, rack.y + rack.height);
        const neighbour: rl.Rectangle = .{ .x = rack.x, .y = top, .width = v.right - rack.x, .height = right_bottom - top };

        nitroview.gauge(g, place, neighbour, touch_row);

        minimap.racing(g, v.right, v.top);

        if (state.racers[player].wrong_way) {
            const w = v.sp(300);
            const r: rl.Rectangle = .{ .x = @round(v.cx() - w / 2), .y = v.h / 2 - v.sp(180), .width = w, .height = v.sp(52) };

            theme.round(r, v.sp(12), theme.fade(kit.red, 0.92));
            theme.center(theme.heavy, "WRONG WAY", v.cx(), r.y + r.height / 2, v.fs(30), kit.cream);
        }

        startlights.hud(state, v);
        bendsign.draw(g, nitroview.gauge_bottom);

        const below = brawlview.drawHud(g, view, icons, place.x, place.y + place.height + v.sp(8), place.width);

        if (settings.show_fps) {
            fpsBadge(@round(place.x), @round(place.y + place.height + below + v.sp(16)), @min(v.h / 900, v.w / 1500));
        }
    }
}

fn raceBefore(a: race_rules.Racer, b: race_rules.Racer) bool {
    if (a.finish_place > 0 and b.finish_place > 0) return a.finish_place < b.finish_place;
    if (a.finish_place > 0) return true;
    if (b.finish_place > 0) return false;

    return a.progress > b.progress;
}

pub const RaceAction = enum { none, restart, setup, menu };

var results_seen: f64 = 0;
var results_since: f64 = 0;

pub fn raceResults(g: *const Game, font: rl.Font, pad: bool) RaceAction {
    _ = font;

    const v = theme.view();
    const state = &g.race;
    const s = frame.scale();
    const recorded = records.kept(shared.terrain.current);
    const u = frame.unit();
    const keyed = v.keyed() or pad;
    const pad_keys: []const frame.SlimItem = &.{ .{ .label = "RESTART", .key = "A" }, .{ .label = "CHANGE RIDE", .key = "Y" }, .{ .label = "MAIN MENU", .key = "B" } };
    const board_keys: []const frame.SlimItem = &.{ .{ .label = "RESTART", .key = "Enter" }, .{ .label = "CHANGE RIDE", .key = "C" }, .{ .label = "MAIN MENU", .key = "Esc" } };
    const bare: []const frame.SlimItem = &.{ .{ .label = "RESTART" }, .{ .label = "CHANGE RIDE" }, .{ .label = "MAIN MENU" } };
    const bw = frame.slimWidth(s, if (pad) pad_keys else if (keyed) board_keys else bare);
    const hd = frame.head(s, "RACE RESULTS", 34 * s, 0);
    const button_h = frame.rowHeight();
    const rule_y = hd.rule_y;
    const start = hd.content;
    const labels_h: f32 = 13 * s + 2 * u;
    const record_h: f32 = if (recorded) 48 * s + 3 * u else 0;
    const foot_h = frame.footGap() + button_h + frame.footPad(s, true);
    const v_room = v.h - theme.safeInsets()[1] - theme.safeInsets()[3] - 20 * s;
    const row_h = @min(40 * s, @max(28, @floor((v_room - start - record_h - labels_h - foot_h) / 11)));
    const labels_y = if (recorded) start + record_h else start;
    const rows_top = labels_y + labels_h;
    const r = frame.middle(@max(1080 * s, 3 * bw + 2 * frame.slimGap(s) + 28 * u), rows_top + 11 * row_h + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    const cream = kit.cream;
    var action: RaceAction = .none;
    var total_buf: [32]u8 = undefined;

    frame.dim(1);
    frame.card(r, s, 1);

    const player = shared.race.player_slot;
    const place = state.position(player);
    const now = rl.GetTime();

    if (now - results_seen > 0.25) results_since = now;

    results_seen = now;
    const ready = now - results_since > 0.6;
    const finished = print(&total_buf, "Finished {d} of 11", .{place});
    const title_cy = r.y + hd.title_cy;
    const title_end = frame.title(left + u, title_cy, s, "RACE RESULTS", 1);
    const finished_w = @min(frame.width(theme.bold, finished, 18 * s), right - title_end);

    frame.text(theme.bold, finished, right - finished_w, title_cy, 18 * s, finished_w + s, cream);
    frame.rule(left, right, r.y + rule_y, s, 1);

    if (recorded) {
        const kind = g.vehicles[player].kind;
        var saved_lap: [32]u8 = undefined;
        var saved_time: [32]u8 = undefined;
        var race_label: [32]u8 = undefined;
        const entries = [_]struct { label: [:0]const u8, value: [:0]const u8, beaten: bool }{
            .{ .label = "Best lap", .value = raceTime(&saved_lap, records.lap(kind)), .beaten = records.lap_beaten },
            .{ .label = print(&race_label, "Best {d} lap race", .{state.config.laps}), .value = raceTime(&saved_time, records.time(kind, state.config.laps)), .beaten = records.time_beaten },
        };
        const between = 2 * u;
        const half = (wide - between) / 2;

        for (entries, 0..) |entry, i| {
            const box: rl.Rectangle = .{ .x = left + (half + between) * @as(f32, @floatFromInt(i)), .y = r.y + start, .width = half, .height = 48 * s };
            const mid = box.y + box.height / 2;
            const value_w = frame.width(theme.bold, entry.value, 18 * s);
            const value_x = box.x + box.width - 20 * s - value_w;

            frame.framed(box, 9 * s, 1.5 * s, kit.line, theme.mix(kit.navy, kit.cream, 0.045));
            frame.text(theme.body, entry.label, box.x + 20 * s, mid, 15 * s, half * 0.4, kit.muted);
            frame.text(theme.bold, entry.value, value_x, mid, 18 * s, value_w + s, if (entry.beaten) kit.mint else cream);

            if (entry.beaten) {
                const tag_w = frame.width(theme.bold, "NEW RECORD", 13 * s);

                frame.text(theme.bold, "NEW RECORD", value_x - tag_w - 16 * s, mid, 13 * s, tag_w + s, kit.mint);
            }
        }
    }

    const col_pos = left + 24 * s;
    const col_name = left + 96 * s;
    const col_best = left + wide * 0.56;
    const col_total = left + wide * 0.78;
    const rows_y = r.y + rows_top;

    for ([_][:0]const u8{ "POS", "RACER", "BEST LAP", "TOTAL" }, [_]f32{ col_pos, col_name, col_best, col_total }) |label, x| {
        frame.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * s, 13 * s, wide * 0.2, kit.muted);
    }

    var order: [race_rules.racer_count]usize = undefined;

    for (&order, 0..) |*slot, i| slot.* = i;

    for (1..order.len) |i| {
        var j = i;

        while (j > 0 and raceBefore(state.racers[order[j]], state.racers[order[j - 1]])) : (j -= 1) {
            std.mem.swap(usize, &order[j], &order[j - 1]);
        }
    }

    for (order, 0..) |slot, rank| {
        const racer = state.racers[slot];
        const row: rl.Rectangle = .{ .x = left, .y = rows_y + row_h * @as(f32, @floatFromInt(rank)), .width = wide, .height = row_h };
        const mid = row.y + row_h / 2;
        var pos_buf: [8]u8 = undefined;
        var name_buf: [32]u8 = undefined;
        var best_buf: [32]u8 = undefined;
        const pos_text = print(&pos_buf, "{d}", .{rank + 1});
        const name = if (slot == player) "You" else print(&name_buf, "{s}", .{shared.net.callsigns[slot % shared.net.callsigns.len]});
        const best = raceTime(&best_buf, racer.best_lap);
        const total = if (racer.finish_place > 0) raceTime(&total_buf, racer.finish_time) else "Racing";
        const ink = if (racer.finish_place > 0) cream else kit.muted;

        if (rank % 2 == 0) frame.stripe(row, s, 1);

        if (slot == player) frame.selected(.{ .x = row.x, .y = row.y + s, .width = row.width, .height = row.height - 2 * s }, s * 0.55, 1);

        frame.text(theme.bold, pos_text, col_pos, mid, 17 * s, 50 * s, kit.muted);
        frame.text(theme.bold, name, col_name, mid, 17 * s, col_best - col_name - 20 * s, cream);
        frame.text(theme.bold, best, col_best, mid, 17 * s, col_total - col_best - 20 * s, cream);
        frame.text(theme.bold, total, col_total, mid, 17 * s, right - col_total - 16 * s, ink);
    }

    const button_y = r.y + r.height - frame.footPad(s, true) - button_h;
    const row = frame.slimRow(3, r.x + r.width / 2, button_y, s, bw, button_h);
    const labels = [_][:0]const u8{ "RESTART", "CHANGE RIDE", "MAIN MENU" };
    const marks = [_]theme.Icon{ .refresh, .car, .home };
    const actions = [_]RaceAction{ .restart, .setup, .menu };

    for (labels, marks, actions, 0..) |label, mark, act, i| {
        const rect = row[i];
        const e = theme.reveal(@floatFromInt(i));
        const reach = kit.hit(e.move(rect));
        const click = theme.press(theme.tag("raceresult", i), reach);
        const hint: [:0]const u8 = if (pad) ([_][:0]const u8{ "A", "Y", "B" })[i] else ([_][:0]const u8{ "Enter", "C", "Esc" })[i];

        frame.slim(e.move(rect), s, label, .{ .icon = mark, .key = if (keyed) hint else "", .primary = i == 0, .hover = kit.hovering(reach) }, e.a);

        if (click and ready) action = act;
    }

    if (!ready) return .none;

    if (rl.IsKeyPressed(rl.KEY_ENTER)) action = .restart;
    if (rl.IsKeyPressed(rl.KEY_C)) action = .setup;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) action = .restart;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP)) action = .setup;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .menu;
    }

    return action;
}

pub fn hurt(g: *const Game, w: f32, h: f32, u: f32, cx: f32, cy: f32) void {
    const a = g.hurt_flash / 0.45;
    const red = ui.fade(ui.red, a * 0.35);
    const clear = ui.fade(ui.red, 0);
    const edge: c_int = @intFromFloat(90 * u);
    const wi: c_int = @intFromFloat(w);
    const hi: c_int = @intFromFloat(h);

    rl.DrawRectangleGradientV(0, 0, wi, edge, red, clear);
    rl.DrawRectangleGradientV(0, hi - edge, wi, edge, clear, red);
    rl.DrawRectangleGradientH(0, 0, edge, hi, red, clear);
    rl.DrawRectangleGradientH(wi - edge, 0, edge, hi, clear, red);

    const ang = -90 - g.hurt_dir * 180 / std.math.pi;

    rl.DrawRing(v2(cx, cy), 78 * u, 90 * u, ang - 24, ang + 24, 24, ui.fade(ui.red, a));
}

fn sightReticle(g: *const Game, cx: f32, cy: f32, u: f32, h: f32, k: f32) void {
    const zoom = if (g.hasScope()) g.currentZoom() else 2;

    if (g.arsenal.spec().class == .sniper) return scopeMask(g, cx, cy, u, h);

    const red = ui.fade(ui.rgba(255, 52, 40, 255), k);
    const ink = ui.fade(ui.rgba(10, 11, 13, 255), 0.9 * k);

    if (zoom < 3) {
        rl.DrawRing(v2(cx, cy), 7 * u, 11.5 * u, 0, 360, 48, ui.fade(ui.ink, 0.35 * k));
        rl.DrawRing(v2(cx, cy), 8.3 * u, 10.2 * u, 0, 360, 48, ui.fade(ui.rgba(150, 255, 214, 255), k));
        outlinedDot(cx, cy, 1.4 * u, red);

        return;
    }

    const far = zoom >= 5;
    const lens = h * @as(f32, if (far) 0.265 else 0.178);
    const thin = @max(1, 1.4 * u);
    const gap = 9 * u;

    rl.DrawRing(v2(cx, cy), lens * 0.93, lens * 1.01, 0, 360, 72, ui.fade(ink, 0.22));
    rl.DrawLineEx(v2(cx - lens, cy), v2(cx - gap, cy), thin, ink);
    rl.DrawLineEx(v2(cx + gap, cy), v2(cx + lens, cy), thin, ink);
    rl.DrawLineEx(v2(cx, cy + gap), v2(cx, cy + lens), thin, ink);

    if (!far) {
        rl.DrawLineEx(v2(cx, cy - lens), v2(cx, cy - gap), thin, ink);
        rl.DrawLineEx(v2(cx - 8 * u, cy + 9 * u), v2(cx, cy), 2.6 * u, red);
        rl.DrawLineEx(v2(cx + 8 * u, cy + 9 * u), v2(cx, cy), 2.6 * u, red);
    } else {
        rl.DrawLineEx(v2(cx, cy - lens), v2(cx, cy - gap), thin, ink);
        rl.DrawLineEx(v2(cx - gap, cy), v2(cx + gap, cy), @max(1, 0.8 * u), ink);
        rl.DrawLineEx(v2(cx, cy - gap), v2(cx, cy + gap), @max(1, 0.8 * u), ink);
        rl.DrawCircleV(v2(cx, cy), 1.9 * u, red);
        rl.DrawRectangleRec(.{ .x = cx - lens, .y = cy - 2 * u, .width = lens * 0.42, .height = 4 * u }, ink);
        rl.DrawRectangleRec(.{ .x = cx + lens * 0.58, .y = cy - 2 * u, .width = lens * 0.42, .height = 4 * u }, ink);
        rl.DrawRectangleRec(.{ .x = cx - 2 * u, .y = cy + lens * 0.62, .width = 4 * u, .height = lens * 0.38 }, ink);

        var i: f32 = 1;

        while (i <= 4) : (i += 1) {
            const step = lens * 0.12 * i;
            const wide = (13 - i * 2) * u;

            rl.DrawLineEx(v2(cx - wide, cy + step), v2(cx + wide, cy + step), thin, ink);
            rl.DrawLineEx(v2(cx - step, cy - 4 * u), v2(cx - step, cy + 4 * u), thin, ink);
            rl.DrawLineEx(v2(cx + step, cy - 4 * u), v2(cx + step, cy + 4 * u), thin, ink);
        }
    }

    var low: [24]u8 = undefined;
    const level = print(&low, "{d:.0}x", .{zoom});

    ui.outlined(font_ref, level, cx + lens * 0.45, cy + lens * 0.5, 22 * u, ui.fade(kit.cream, 0.85 * k));

    if (g.scoped()) breathBar(g, cx, cy, u, h, lens);
}

pub fn scopeFilled(g: *const Game) bool {
    return !g.racing and g.scopeCover() >= 1 and !@import("air.zig").flying() and !@import("driving.zig").driver();
}

fn scopeMask(g: *const Game, cx: f32, cy: f32, u: f32, h: f32) void {
    const k = g.scopeCover();

    if (k <= 0) return;

    const frame_view: scopeview.Frame = .{ .cx = cx, .cy = cy, .h = h, .u = u, .k = k, .yaw = g.yaw, .pitch = g.pitch, .speed = g.player.vel.flatLength(), .steady = g.steadying, .time = @floatCast(rl.GetTime()), .dt = rl.GetFrameTime() };
    const off = scopeview.offset(frame_view);
    const half = scopeview.lensRadius(h);
    const black = ui.rgba(4, 5, 6, 255);

    scopeview.housing(frame_view, off);

    const ink = ui.fade(ui.rgba(6, 7, 8, 255), 0.94 * k);
    const thin = @max(1.2, 1.3 * u);
    const post = @max(2.5, 3.4 * u);
    const reach = half + 24 * u;
    const gap = 0.05 * half;

    rl.DrawLineEx(v2(cx - reach, cy), v2(cx + reach, cy), thin, ink);
    rl.DrawLineEx(v2(cx, cy - reach), v2(cx, cy + reach), thin, ink);
    rl.DrawLineEx(v2(cx - reach, cy), v2(cx - half * 0.58, cy), post, ink);
    rl.DrawLineEx(v2(cx + half * 0.58, cy), v2(cx + reach, cy), post, ink);
    rl.DrawLineEx(v2(cx, cy - reach), v2(cx, cy - half * 0.72), post, ink);
    rl.DrawLineEx(v2(cx, cy + half * 0.74), v2(cx, cy + reach), post, ink);

    var i: f32 = 1;

    while (i <= 5) : (i += 1) {
        const at = half * (0.1 * i + 0.02);
        const r = @max(1.4, 1.7 * u);

        rl.DrawCircleV(v2(cx - at, cy), r, ink);
        rl.DrawCircleV(v2(cx + at, cy), r, ink);
    }

    i = 1;

    while (i <= 6) : (i += 1) {
        const y = cy + gap + half * 0.1 * i;
        const long = @mod(i, 2) == 0;
        const wide = @as(f32, if (long) 15 else 8) * u * (1 - 0.04 * i);

        rl.DrawLineEx(v2(cx - wide, y), v2(cx + wide, y), thin, ink);

        if (long) {
            var num: [4]u8 = undefined;
            const label = print(&num, "{d:.0}", .{i / 2 + 2});

            rl.DrawTextEx(font_ref, label.ptr, v2(cx + wide + 5 * u, y - 6 * u), 12 * u, 0, ink);
        }
    }

    rl.DrawCircleV(v2(cx, cy), @max(1.2, 1.5 * u), ink);

    var low: [24]u8 = undefined;
    const level = print(&low, "{d:.0}x", .{g.currentZoom()});

    ui.outlined(font_ref, level, cx + half * 0.5, cy + half * 0.5, 28 * u, ui.fade(kit.cream, k));

    var buf: [24]u8 = undefined;
    const rounds = print(&buf, "{d} / {d}", .{ g.arsenal.current().mag, g.arsenal.spec().mag });
    const size = 30 * u;
    const wide = ui.width(font_ref, rounds, size);
    const y = cy + half - size - 14 * u;

    rl.DrawRectangleRounded(.{ .x = cx - wide / 2 - 14 * u, .y = y - 5 * u, .width = wide + 28 * u, .height = size + 10 * u }, 0.5, 6, ui.fade(black, 0.72 * k));
    ui.outlined(font_ref, rounds, cx - wide / 2, y, size, ui.fade(kit.cream, k));

    if (g.scoped() and !touch.shown) breathBar(g, cx, cy, u, h, half);
}

const breath_keys = [_]Spec{
    .{ .s = .{ .list = &.{ .scope_in, .scope_out } }, .a = "zoom" },
    .{ .s = .{ .one = .foot_walk }, .a = "hold breath" },
};

fn breathBar(g: *const Game, cx: f32, cy: f32, u: f32, h: f32, lens: f32) void {
    const breath_w = 150 * u;
    const bx = cx - breath_w / 2;
    const by = @min(cy + lens + 14 * u, h - 100 * u);

    rl.DrawRectangleRec(.{ .x = bx, .y = by, .width = breath_w, .height = 4 * u }, ui.fade(kit.cream, 0.25));
    rl.DrawRectangleRec(.{ .x = bx, .y = by, .width = breath_w * g.breath / 4, .height = 4 * u }, if (g.steadying) kit.mint else ui.fade(kit.cream, 0.8));

    if (touch.shown) return;

    const keys = resolve(&breath_keys, theme.pad_live);
    var line: [96]u8 = undefined;
    const hint = switch (keys.len) {
        0 => return,
        1 => print(&line, "{s} {s}", .{ keys[0].k, keys[0].a }),
        else => print(&line, "{s} {s}    {s} {s}", .{ keys[0].k, keys[0].a, keys[1].k, keys[1].a }),
    };

    ui.outlined(font_ref, hint, cx - ui.width(font_ref, hint, 15 * u) / 2, by + 12 * u, 15 * u, ui.fade(kit.cream, 0.7));
}

var font_ref: rl.Font = undefined;

fn meleeReticle(g: *const Game, cx: f32, cy: f32, u: f32) void {
    const m = g.melee_state;
    const charge = m.charging();

    rl.DrawCircleV(v2(cx, cy), 4.5 * u, ui.fade(ui.ink, 0.6));
    rl.DrawCircleV(v2(cx, cy), 3 * u, ui.white);

    if (m.holding and m.hold > 0.12) {
        const full = charge >= 1;

        rl.DrawRing(v2(cx, cy), 13 * u, 16.5 * u, 0, 360, 48, ui.fade(ui.ink, 0.45));
        rl.DrawRing(v2(cx, cy), 13.6 * u, 15.9 * u, -90, -90 + 360 * charge, 48, if (full) ui.rgba(255, 196, 64, 255) else ui.white);
    }

    if (m.block >= 0) {
        const fresh = m.block < 0.2;
        const col = if (fresh) ui.rgba(255, 220, 120, 255) else ui.white;

        shadowLine(v2(cx - 18 * u, cy - 10 * u), v2(cx - 18 * u, cy + 10 * u), 3 * u, col);
        shadowLine(v2(cx + 18 * u, cy - 10 * u), v2(cx + 18 * u, cy + 10 * u), 3 * u, col);
    }

    if (m.cue_t <= 0 or m.cue == .none) return;

    const label: [:0]const u8 = switch (m.cue) {
        .parry => "PARRY",
        .blocked => "BLOCKED",
        .clash => "CLASH",
        .counter => "COUNTER",
        .staggered => "STAGGERED",
        .none => "",
    };
    const tint = switch (m.cue) {
        .parry, .counter => ui.rgba(255, 206, 84, 255),
        .clash => ui.rgba(255, 240, 220, 255),
        .staggered => ui.rgba(255, 92, 80, 255),
        else => ui.white,
    };
    const alpha = @min(1, m.cue_t / 0.3);
    const pop = 1 + @max(0, m.cue_t - 0.6) * 1.5;
    const size = 26 * u * pop;

    ui.outlined(font_ref, label, cx - ui.width(font_ref, label, size) / 2, cy + 34 * u, size, ui.fade(tint, alpha));
}

pub fn hipMark(cx: f32, cy: f32, u: f32, gap: f32, col: rl.Color) void {
    drawHipMark(cx, cy, u, gap, col, false);
}

fn drawHipMark(cx: f32, cy: f32, u: f32, gap: f32, col: rl.Color, comptime outline_center: bool) void {
    const size = settings.crosshair_size;
    const len = 9 * u * size;
    const t = 2.5 * u * @sqrt(size);
    const at = v2(cx, cy);

    switch (settings.crosshair_style) {
        1 => {
            rl.DrawCircleV(at, 4 * u * size, reticleShadow(col));
            rl.DrawCircleV(at, 2.6 * u * size, col);
        },
        2 => {
            rl.DrawRing(at, gap + 3 * u * size, gap + 6.5 * u * size, 0, 360, 48, reticleShadow(col));
            rl.DrawRing(at, gap + 3.8 * u * size, gap + 5.7 * u * size, 0, 360, 48, col);
            if (outline_center) outlinedDot(cx, cy, 1.8 * u * size, col) else rl.DrawCircleV(at, 1.8 * u * size, col);
        },
        3 => {
            shadowLine(v2(cx - len * 1.2, cy), v2(cx + len * 1.2, cy), t, col);
            shadowLine(v2(cx, cy - len * 1.2), v2(cx, cy + len * 1.2), t, col);
        },
        else => {
            shadowLine(v2(cx - gap - len, cy), v2(cx - gap, cy), t, col);
            shadowLine(v2(cx + gap, cy), v2(cx + gap + len, cy), t, col);
            shadowLine(v2(cx, cy - gap - len), v2(cx, cy - gap), t, col);
            shadowLine(v2(cx, cy + gap), v2(cx, cy + gap + len), t, col);
            if (outline_center) outlinedDot(cx, cy, 1.6 * u * size, col) else rl.DrawCircleV(at, 1.6 * u * size, col);
        },
    }
}

fn crosshair(g: *const Game, view: View, cx: f32, cy: f32, u: f32) void {
    if (g.dead > 0) return;

    @import("parry.zig").draw(g, font_ref, cx, cy, u);

    const a = g.arsenal;
    const spec = a.spec();
    const size = settings.crosshair_size;
    const gap = (6 + g.aimSpread() * 500) * u * size;
    if (spec.class == .melee) {
        meleeReticle(g, cx, cy, u);
    } else {
        const sniper_scope = spec.class == .sniper;
        const k = if (sniper_scope) g.scopeCover() else math01((g.ads - 0.55) / 0.3);

        if (k < 1) {
            const sighted = g.ads < 0.6 and g.enemyInSights(view);

            if (spec.class == .shotgun and spec.pellets > 1) {
                const col = ui.fade(if (sighted) ui.red else ui.white, 1 - k);

                rl.DrawRing(v2(cx, cy), gap + 2 * u * size, gap + 5.5 * u * size, 0, 360, 48, reticleShadow(col));
                rl.DrawRing(v2(cx, cy), gap + 2.8 * u * size, gap + 4.7 * u * size, 0, 360, 48, col);
                outlinedDot(cx, cy, 2 * u * size, col);
            } else {
                const col = ui.fade(if (sighted) ui.red else settings.crosshairColor(), 1 - k);
                const mark_scale: f32 = if (view.thirdPerson()) 0.8 else 1;

                drawHipMark(cx, cy, u * mark_scale, gap * mark_scale, col, true);
            }
        }

        const glow = ui.rgba(255, 60, 50, 255);
        const h: f32 = @floatFromInt(rl.GetScreenHeight());

        if (spec.look.irons and !sniper_scope) {
            if (g.scoped()) breathBar(g, cx, cy, u, h, h * 0.178);

            if (k > 0) if (energy.of(a.current().weapon)) |style| {
                const tone = ui.fade(ui.rgba(@intFromFloat(style.edge[0]), @intFromFloat(style.edge[1]), @intFromFloat(style.edge[2]), 255), k);

                if (spec.look.optic != .iron) {
                    rl.DrawRing(v2(cx, cy), 12 * u, 16.4 * u, 0, 360, 48, ui.fade(ui.ink, 0.35 * k));
                    rl.DrawRing(v2(cx, cy), 13.2 * u, 15.2 * u, 0, 360, 48, tone);
                }

                outlinedDot(cx, cy, 2.3 * u, tone);
            };
        } else if (k > 0) {
            switch (spec.look.optic) {
                .holo => {
                    rl.DrawRing(v2(cx, cy), 13 * u, 14.6 * u, 0, 360, 48, ui.fade(glow, 0.85 * k));
                    outlinedDot(cx, cy, 2 * u, ui.fade(glow, k));
                },
                .scope2, .scope4, .scope8, .scope12 => sightReticle(g, cx, cy, u, h, k),
                else => outlinedDot(cx, cy, 2.3 * u, ui.fade(glow, k)),
            }
        }
    }

    if (a.reloading > 0) {
        const total = spec.reload * weapons.rarity_reload[@backingInt(a.current().rarity)];
        const f = 1 - a.reloading / total;

        if (spec.class == .sniper) {
            reloadBar(cx, cy, u, math01(f));
        } else {
            rl.DrawRing(v2(cx, cy), 30 * u, 35 * u, 0, 360, 48, ui.fade(ui.ink, 0.45));
            rl.DrawRing(v2(cx, cy), 30 * u, 35 * u, -90, -90 + 360 * f, 48, ui.white);
        }
    }

    if (g.hit_marker > 0) {
        const c = if (g.hit_kill) ui.red else ui.white;
        const s0 = 9 * u;
        const s1 = 17 * u;

        shadowLine(v2(cx - s0, cy - s0), v2(cx - s1, cy - s1), 3 * u, c);
        shadowLine(v2(cx + s0, cy - s0), v2(cx + s1, cy - s1), 3 * u, c);
        shadowLine(v2(cx - s0, cy + s0), v2(cx - s1, cy + s1), 3 * u, c);
        shadowLine(v2(cx + s0, cy + s0), v2(cx + s1, cy + s1), 3 * u, c);
    }
}

fn reloadBar(cx: f32, cy: f32, u: f32, f: f32) void {
    const wide = 120 * u;
    const tall = 7 * u;
    const x = cx - wide / 2;
    const y = cy + 44 * u;

    rl.DrawRectangleRounded(.{ .x = x - 2 * u, .y = y - 2 * u, .width = wide + 4 * u, .height = tall + 4 * u }, 1, 6, ui.fade(ui.ink, 0.55));

    if (f > 0.02) rl.DrawRectangleRounded(.{ .x = x, .y = y, .width = wide * f, .height = tall }, 1, 6, kit.mint);
}

pub fn touchHealthLeft(w: f32, h: f32, u: f32) f32 {
    return @max(theme.screenView().left, touch.besidePause(w, h).x + 100 * u);
}

pub fn touchHealthBase(u: f32) f32 {
    return theme.screenView().top + 52 * u;
}

pub fn speedBox(w: f32, h: f32, u: f32) rl.Rectangle {
    const x = if (touch.shown) w / 2 - 150 * u else 22 * u;
    const y = h - @as(f32, if (touch.shown) 136 else 210) * u;

    return .{ .x = x, .y = y, .width = 300 * u, .height = 114 * u };
}

pub fn dockBase(w: f32, h: f32, u: f32) f32 {
    const l = touch.layout(w, h);

    return l.dock - (if (l.bar != null) l.slot_gap else 1.2 * l.unit) - 10 * u;
}

fn dock(g: *const Game, font: rl.Font, icons: *const icons_mod.Icons, u: f32, w: f32, h: f32, buf: []u8) void {
    const l = touch.layout(w, h);
    if (!l.armed or battle.active()) return;

    const center = if (l.bar) |bar| bar.x + bar.width / 2 else w / 2;
    const ammo_w = compactWidth(g, font, u, buf);
    ammoCompact(g, font, u, center + ammo_w / 2, dockBase(w, h, u), buf);

    if (l.bar == null) return;

    for (l.slot_ids[0..l.slot_count], 0..) |index, i| {
        slotCard(g, icons, u, index, l.slot(i), true);
    }

    if (l.pack) |rect| touch.drawPack(rect, 1);
}

fn vitals(g: *const Game, font: rl.Font, u: f32, x: f32, base: f32, buf: []u8, wide: ?f32) void {
    if (tennis.active()) return;

    const frac = math01(g.hp / game_mod.max_hp);
    const low = frac < 0.3;
    const hp = print(buf, "{d}", .{@as(u32, @intFromFloat(@ceil(g.hp)))});
    const size = 44 * u;
    const nw = @max(ui.width(theme.heavy, hp, size), ui.width(theme.heavy, "100", size));
    const bar_x = x + nw + 14 * u;
    const bar_w = if (wide) |card| card - nw - 42 * u else 180 * u;
    const bar_h = 7 * u;
    const bar_y = base - 13 * u;
    const segs: f32 = 4;
    const gap = 3 * u;
    const seg_w = (bar_w - gap * (segs - 1)) / segs;
    const fill_color = if (low) ui.red else kit.mint;
    var i: f32 = 0;

    const box: rl.Rectangle = .{ .x = x - 14 * u, .y = base - size - 8 * u, .width = nw + bar_w + 42 * u, .height = size + 18 * u };

    if (@import("air.zig").flying()) ui.flat(box, 10 * u) else ui.card(box.x, box.y, box.width, box.height, 1);

    ui.text(theme.heavy, hp, x, base - size + 2 * u, size, if (low) ui.red else kit.cream);

    while (i < segs) : (i += 1) {
        const sx = bar_x + i * (seg_w + gap);
        const fill = math01(frac * segs - i);

        rl.DrawRectangleRec(.{ .x = sx, .y = bar_y, .width = seg_w, .height = bar_h }, ui.fade(kit.cream, 0.16));

        if (fill > 0) rl.DrawRectangleRec(.{ .x = sx, .y = bar_y, .width = seg_w * fill, .height = bar_h }, fill_color);
    }

    ui.caps(font, "HEALTH", bar_x, bar_y - 22 * u, 14 * u, kit.cream);

    if (battle.active()) return;

    const icon_y = bar_y - 14 * u;
    var f: f32 = 0;

    while (f < game_mod.fire_max) : (f += 1) {
        const fx = bar_x + 84 * u + f * 13 * u;
        const fill = math01(g.fire_charges - f);
        const at = v2(fx, icon_y);

        rl.DrawCircleV(at, 4 * u, ui.fade(kit.cream, 0.16));

        if (fill >= 1) rl.DrawCircleV(at, 4 * u, ui.orange) else if (fill > 0) rl.DrawCircleSector(at, 4 * u, -90, -90 + 360 * fill, 16, ui.fade(ui.orange, 0.6));
    }

    if (g.fire_held) rl.DrawRing(v2(bar_x + 97 * u, icon_y), 22 * u, 24 * u, -90, -90 + 360 * (g.fire_hold / game_mod.fire_charge_time), 32, ui.fade(ui.orange, 0.9));

    var k: u8 = 0;

    while (k < g.arsenal.grenades) : (k += 1) {
        const gx = bar_x + bar_w - @as(f32, @floatFromInt(k)) * 13 * u - 4 * u;

        rl.DrawCircleV(v2(gx, icon_y), 4 * u, ui.fade(kit.cream, 0.85));
    }
}

fn math01(v: f32) f32 {
    return @min(1, @max(0, v));
}

fn inventoryRect(i: u8, u: f32, w: f32, h: f32) rl.Rectangle {
    const slot_w = 84 * u;
    const slot_h = 42 * u;
    const gap = 4 * u;
    const row = i;
    const below: f32 = if (game_mod.lockedSlot() != null) 0 else @floatFromInt(game_mod.knife_slot - row);

    return .{ .x = w - 22 * u - slot_w, .y = h - 22 * u - slot_h - below * (slot_h + gap), .width = slot_w, .height = slot_h };
}

pub fn slotAt(p: rl.Vector2) ?u8 {
    if (touch.shown or asking or menu.showing or net.dialogUp() or @import("air.zig").flying() or @import("driving.zig").driver() or battle.active() or tennis.active()) return null;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const only = game_mod.lockedSlot();
    var i: u8 = only orelse 0;

    while (i <= (only orelse game_mod.knife_slot)) : (i += 1) {
        if (rl.CheckCollisionPointRec(p, inventoryRect(i, u, w, h))) return i;
    }

    return null;
}

fn inventory(g: *const Game, font: rl.Font, icons: *const icons_mod.Icons, u: f32, w: f32, h: f32, buf: []u8) void {
    if (battle.active()) return;

    inventoryRow(g, font, icons, u, w, h);
    ammo(g, font, u, inventoryRect(game_mod.knife_slot, u, w, h).x - 22 * u, h - 16 * u, buf);
}

const slot_actions = [_]binds.Action{ .foot_slot1, .foot_slot2, .foot_slot3, .foot_slot4, .foot_knife };

fn inventoryRow(g: *const Game, font: rl.Font, icons: *const icons_mod.Icons, u: f32, w: f32, h: f32) void {
    if (tennis.active() or battle.active()) return;

    const only = game_mod.lockedSlot();
    var i: u8 = only orelse 0;

    while (i <= (only orelse game_mod.knife_slot)) : (i += 1) {
        const rect = inventoryRect(i, u, w, h);
        const key = binds.bare(slot_actions[i], false);

        slotCard(g, icons, u, i, rect, false);
        if (!theme.pad_live and key.len > 0) ui.caps(font, key, rect.x + 6 * u, rect.y + 3 * u, 13 * u, if (i == g.arsenal.active) kit.dusk else kit.cream);
    }
}

fn slotCard(g: *const Game, icons: *const icons_mod.Icons, u: f32, i: u8, rect: rl.Rectangle, touching: bool) void {
    if (tennis.active()) return;

    const a = g.arsenal;
    const maybe: ?game_mod.Held = if (i == game_mod.knife_slot) a.blade else a.slots[i];
    const active = i == a.active;
    const round = if (touching) @min(1, 10 / @max(1, @min(rect.width, rect.height))) else 0.18;

    const face = if (active) kit.flare else if (maybe != null) kit.raised else kit.dusk;
    const opacity: f32 = if (active) 0.96 else if (maybe != null) 0.89 else 0.42;

    rl.DrawRectangleRounded(rect, round, 6, ui.fade(face, opacity));

    const held = maybe orelse return;
    const tex = icons.tex[held.weapon].texture;
    const pad = if (touching) 2 * u else 6 * u;
    const aspect: f32 = if (touching) @as(f32, @floatFromInt(tex.width)) / @as(f32, @floatFromInt(tex.height)) else 2.4;
    const fit_w = @min(rect.width - pad * 2, (rect.height - pad * 2) * aspect);
    const fit_h = fit_w / aspect;
    const dst: rl.Rectangle = .{ .x = rect.x + (rect.width - fit_w) / 2, .y = rect.y + (rect.height - fit_h) / 2, .width = fit_w, .height = fit_h };
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, dst, v2(0, 0), 0, rl.WHITE);
}

fn reserveOf(held: game_mod.Held) u16 {
    return held.spec().mag;
}

fn compactWidth(g: *const Game, font: rl.Font, u: f32, buf: []u8) f32 {
    const cur = g.arsenal.current();
    const spec = cur.spec();

    if (spec.mag == 0) return ui.capsWidth(font, print(buf, "{s}", .{spec.name}), 14 * u) + 12 * u;

    const reserve = ui.width(font, print(buf, "{d}", .{reserveOf(cur)}), 22 * u);
    const mag = ui.width(theme.heavy, print(buf, "{d}", .{cur.mag}), 48 * u);

    return reserve + mag + 20 * u;
}

fn ammoCompact(g: *const Game, font: rl.Font, u: f32, right: f32, base: f32, buf: []u8) void {
    if (tennis.active()) return;

    const cur = g.arsenal.current();
    const spec = cur.spec();
    const card_w = compactWidth(g, font, u, buf);
    const middle = base - 21 * u;

    ui.card(right - card_w - 14 * u, base - 52 * u, card_w + 28 * u, 62 * u, 1);

    if (spec.mag == 0) {
        ui.caps(font, print(buf, "{s}", .{spec.name}), right - card_w + 6 * u, middle - 7 * u, 14 * u, ui.fade(kit.cream, 0.8));

        return;
    }

    const reserve = print(buf, "{d}", .{reserveOf(cur)});
    const rw = ui.width(font, reserve, 22 * u);

    ui.text(font, reserve, right - rw, middle - 9 * u, 22 * u, kit.cream);

    const sep_x = right - rw - 10 * u;

    rl.DrawRectangleRec(.{ .x = sep_x, .y = middle - 13 * u, .width = 1.5 * u, .height = 26 * u }, kit.mint);

    const mag = print(buf, "{d}", .{cur.mag});
    const mw = ui.width(theme.heavy, mag, 48 * u);

    ui.text(theme.heavy, mag, sep_x - 10 * u - mw, middle - 25 * u, 48 * u, magColor(cur));
}

fn ammoWidth(g: *const Game, font: rl.Font, u: f32, buf: []u8) f32 {
    const cur = g.arsenal.current();
    const spec = cur.spec();
    const nm = print(buf, "{s}", .{spec.name});
    const name_w = ui.capsWidth(font, nm, 14 * u) + 12 * u;

    if (spec.mag == 0) return name_w;

    const rv = print(buf, "{d}", .{reserveOf(cur)});
    const rvw = ui.width(font, rv, 22 * u);
    const mg = print(buf, "{d}", .{cur.mag});
    const mgw = ui.width(theme.heavy, mg, 48 * u);

    return @max(name_w, rvw + mgw + 20 * u);
}

fn ammo(g: *const Game, font: rl.Font, u: f32, right: f32, base: f32, buf: []u8) void {
    if (tennis.active()) return;

    const cur = g.arsenal.current();
    const spec = cur.spec();
    const card_w = ammoWidth(g, font, u, buf);
    const card_h: f32 = if (spec.mag > 0) 78 * u else 30 * u;

    ui.card(right - card_w - 14 * u, base - 84 * u, card_w + 28 * u, card_h, 1);

    if (spec.mag > 0) {
        const reserve = print(buf, "{d}", .{reserveOf(cur)});
        const rsize = 22 * u;
        const rw = ui.width(font, reserve, rsize);

        ui.text(font, reserve, right - rw, base - rsize - 13 * u, rsize, kit.cream);

        const sep_x = right - rw - 10 * u;

        rl.DrawRectangleRec(.{ .x = sep_x, .y = base - 46 * u, .width = 1.5 * u, .height = 28 * u }, kit.mint);

        const mag = print(buf, "{d}", .{cur.mag});
        const msize = 48 * u;
        const mw = ui.width(theme.heavy, mag, msize);

        ui.text(theme.heavy, mag, sep_x - 10 * u - mw, base - msize - 6 * u, msize, magColor(cur));
    }

    const name = print(buf, "{s}", .{spec.name});
    const nsize = 14 * u;
    const name_y = base - @as(f32, if (spec.mag > 0) 77 else 74) * u;
    const nw = ui.capsWidth(font, name, nsize);
    const rc = ui.rarity[@backingInt(cur.rarity)];

    ui.caps(font, name, right - nw, name_y, nsize, ui.fade(kit.cream, 0.85));
    rl.DrawCircleV(v2(right - nw - 9 * u, name_y + nsize * 0.55), 3.5 * u, rc);
}

fn lowAmmo(held: game_mod.Held) bool {
    const full = held.spec().mag;

    return full > 0 and held.mag <= (if (full > 1) @max(1, full / 4) else 0);
}

fn magColor(held: game_mod.Held) rl.Color {
    if (held.mag == 0) return kit.red;

    return if (lowAmmo(held)) kit.yellow else kit.cream;
}

fn ammoCue(g: *const Game, cx: f32, cy: f32, u: f32, pad: bool) void {
    const a = g.arsenal;
    const held = a.current();

    if (g.dead > 0 or a.reloading > 0 or g.scoped() or !lowAmmo(held)) return;

    const v = theme.screenView();
    const key: [:0]const u8 = if (touch.shown) "" else binds.bare(.foot_reload, pad);
    const label: [:0]const u8 = if (touch.shown) "TAP RELOAD" else "RELOAD";
    const note: [:0]const u8 = if (held.mag > 0) "low ammo" else "";
    const size = v.fs(18);
    const high = v.sp(32);
    const inset = v.sp(8);
    const key_w = if (key.len > 0) @max(high - inset, theme.measure(theme.heavy, key, size) + inset) else 0;
    const label_w = theme.measure(theme.heavy, label, size);
    const note_w = if (note.len > 0) theme.measure(theme.body, note, size) + v.sp(12) else 0;
    const wide = @round(inset * 3 + key_w + (if (key.len > 0) inset else 0) + label_w + note_w);
    const r: rl.Rectangle = .{ .x = @round(cx - wide / 2), .y = @round(cy + 48 * u), .width = wide, .height = high };
    const mid = r.y + high / 2;
    var x = r.x + inset * 1.5;

    kit.fill(r, kit.navy, 0.74);

    if (key.len > 0) {
        kit.fill(.{ .x = r.x + inset / 2, .y = r.y + inset / 2, .width = key_w, .height = high - inset }, kit.raised, 1);
        theme.center(theme.heavy, key, r.x + inset / 2 + key_w / 2, mid, size, kit.cream);
        x = r.x + inset / 2 + key_w + inset;
    }

    theme.write(theme.heavy, label, x, mid, size, if (held.mag == 0) kit.red else kit.yellow);

    if (note.len > 0) theme.write(theme.body, note, x + label_w + v.sp(12), mid, size, kit.muted);
}

fn feed(g: *const Game, font: rl.Font, u: f32, w: f32, top: f32, buf: []u8) void {
    var row: f32 = 0;

    for (g.feed.items) |f| {
        if (!f.active or f.kind == .eliminated) continue;

        const line = switch (f.kind) {
            .weapon => print(buf, "{s} {s}", .{ weapons.rarity_names[@backingInt(f.rarity)], weapons.specs[f.weapon].name }),
            .eliminated => continue,
        };
        const size = 16 * u;
        const color = switch (f.kind) {
            .weapon => ui.rarity[@backingInt(f.rarity)],
            .eliminated => kit.mint,
        };
        const tw = ui.width(font, line, size);
        const alpha = @min(1, f.life * 2);
        const slide = (1 - math01(f.life * 4)) * 0;
        const y = top + row * 34 * u;
        const bw = tw + 30 * u;
        const clear = if (touch.shown) touch.feedRight(w, @floatFromInt(rl.GetScreenHeight())) else null;
        const bx = (clear orelse w - 22 * u) - bw + slide;

        ui.card(bx, y, bw, 28 * u, alpha);
        rl.DrawRectangleRec(.{ .x = bx, .y = y + 6 * u, .width = 2 * u, .height = 16 * u }, ui.fade(color, alpha));
        ui.text(font, line, bx + 16 * u, y + 6 * u, size, ui.fade(kit.cream, alpha * 0.92));
        row += 1;
    }
}

fn eliminated(g: *const Game, u: f32, cx: f32, cy: f32, buf: []u8) void {
    const v = theme.screenView();
    const word: [:0]const u8 = "ELIMINATED";
    const size = @round(v.fs(24));
    const cap = theme.capHeight(theme.heavy, size);
    const tall = cap + v.sp(24);
    var y = @round(cy + 150 * u);

    for (g.feed.items) |f| {
        if (!f.active or f.kind != .eliminated) continue;

        const name = print(buf, "{s}", .{shared.net.nameSlice(&f.name)});
        const lead = theme.measure(theme.heavy, word, size);
        const gap = v.sp(12);
        const wide = @round(lead + gap + theme.measure(theme.heavy, name, size) + v.sp(48));
        const age = game_mod.eliminated_life - f.life;
        const alpha = math01(f.life * 3) * math01(age * 12);
        const pop = 1 - math01(age * 7);
        const r: rl.Rectangle = .{ .x = @round(cx - wide / 2), .y = y + @round(pop * pop * v.sp(16)), .width = wide, .height = tall };
        const x = r.x + v.sp(24);
        const mid = r.y + tall / 2;

        theme.round(r, v.sp(12), theme.fade(kit.navy, 0.84 * alpha));
        theme.write(theme.heavy, word, x, mid, size, theme.fade(kit.red, alpha));
        theme.write(theme.heavy, name, x + lead + gap, mid, size, theme.fade(kit.cream, alpha));
        y += tall + v.sp(8);
    }
}

fn shotCall(g: *const Game, u: f32, cx: f32, cy: f32, buf: []u8) void {
    const c = tennis.call(g) orelse return;
    const color = switch (c.grade) {
        .perfect => kit.mint,
        .good => kit.cream,
        .early, .late => kit.red,
    };
    const size = 26 * u;
    const speed = print(buf, "{d} KM/H", .{@as(u32, @intFromFloat(c.kmh))});
    const gap = 14 * u;
    const wide = ui.width(theme.heavy, c.text, size) + gap + ui.width(theme.heavy, speed, size);
    const high = 38 * u;
    const x = if (touch.shown) theme.screenView().right - 16 * u - wide else cx - wide / 2;
    const y = if (touch.shown) touch.besidePause(cx * 2, cy * 2).y else cy * 0.19;

    kit.rounded(.{ .x = @round(x - 16 * u), .y = @round(y - high / 2), .width = @round(wide + 32 * u), .height = @round(high) }, 8 * u, kit.navy, 0.92 * c.alpha);

    theme.write(theme.heavy, c.text, x, y, size, theme.fade(color, c.alpha));
    theme.write(theme.heavy, speed, x + ui.width(theme.heavy, c.text, size) + gap, y, size, theme.fade(kit.cream, c.alpha));
}

fn verdict(g: *const Game, view: game_mod.View, u: f32) void {
    const c = tennis.verdict(g) orelse return;
    const cam = @import("render.zig").camera(g, view);
    const at = rl.GetWorldToScreen(.{ .x = c.at.x, .y = c.at.y, .z = c.at.z }, cam);
    const size = 30 * u;
    const pop = 1 - (1 - c.k) * (1 - c.k);
    const wide = ui.width(theme.heavy, c.text, size) + 36 * u;
    const high = 46 * u * pop;
    const r: rl.Rectangle = .{ .x = @round(at.x - wide / 2), .y = @round(at.y - high - 12 * u), .width = @round(wide), .height = @round(high) };

    kit.rounded(r, 8 * u, kit.navy, 0.92 * c.alpha);

    if (pop < 0.6) return;

    theme.write(theme.heavy, c.text, r.x + 18 * u, r.y + r.height / 2, size, theme.fade(if (c.mine) kit.ally else kit.red, c.alpha * (pop - 0.6) * 2.5));
}

fn banner(g: *const Game, font: rl.Font, u: f32, cx: f32, h: f32, buf: []u8) void {
    if (battle.active()) return;

    if (pointshud.banner(g, u, cx * 2, h)) return;

    const call = tennis.title(g);

    if (g.banner <= 0 and call == null) return;

    const line = if (call) |t| t.text else switch (g.banner_kind) {
        .none => return,
        .erased => if (net.survival_live) "DOWN  ONE LIFE PER RUN" else print(buf, "DOWN  BACK IN {d:.1}", .{@max(0, g.dead)}),
    };
    const sub: [:0]const u8 = tennis.help(g) orelse "";
    const color = if (call) |t| (if (t.mine) kit.ally else kit.red) else switch (g.banner_kind) {
        .erased => kit.red,
        else => kit.yellow,
    };
    const alpha = if (call != null) 1 else @min(1, g.banner * 2);

    if (call == null and sub.len == 0) return pointshud.down(g, u, cx * 2, h, line, alpha);

    const rise = (1 - alpha) * 10 * u;
    const size = 46 * u;
    const tw = ui.capsWidth(font, line, size);
    const y = pointshud.below(g, h * 0.22, u) + rise;

    if (tennis.active()) {
        const wide = @max(tw, if (sub.len > 0) ui.capsWidth(font, sub, 26 * u) else 0) + 48 * u;
        const high = size + 28 * u + if (sub.len > 0) 32 * u else 0;

        kit.rounded(.{ .x = @round(cx - wide / 2), .y = @round(y - 14 * u), .width = @round(wide), .height = @round(high) }, 10 * u, kit.navy, 0.86 * alpha);
    }

    if (sub.len > 0) {
        const ss = 26 * u;
        const sw = ui.capsWidth(font, sub, ss);

        ui.caps(font, sub, cx - sw / 2, y + size + 6 * u, ss, ui.fade(kit.cream, alpha));
    }

    rl.DrawTextEx(font, line.ptr, v2(cx - tw / 2, y + 2 * u), size, size * 0.14, ui.fade(ui.ink, alpha * 0.35));
    ui.caps(font, line, cx - tw / 2, y, size, ui.fade(kit.cream, alpha));

    if (tennis.active()) return;

    const lw = 60 * u;
    const ly = y + size * 0.55;

    rl.DrawRectangleRec(.{ .x = cx - tw / 2 - lw - 18 * u, .y = ly, .width = lw, .height = 2 * u }, ui.fade(color, alpha * 0.8));
    rl.DrawRectangleRec(.{ .x = cx + tw / 2 + 18 * u, .y = ly, .width = lw, .height = 2 * u }, ui.fade(color, alpha * 0.8));
}

fn prompt(g: *const Game, font: rl.Font, u: f32, cx: f32, cy: f32, pad: bool, buf: []u8) void {
    if (battle.active()) return;

    const index = g.near_drop orelse return;
    const d = g.drops.items[index];

    if (!d.active or g.dead > 0) return;

    const spec = d.held.spec();
    const color = ui.rarity[@backingInt(d.held.rarity)];
    const key = binds.key(.foot_interact, pad);

    interact(font, u, cx, cy + 90 * u, key, "PICK UP", print(buf, "{s}", .{spec.name}), color);
}

pub const Key = struct { k: [:0]const u8, a: [:0]const u8 };

pub const Spec = struct { s: binds.Show, a: [:0]const u8, only: ?binds.Device = null };

var shown: [40]Key = undefined;

pub fn resolve(specs: []const Spec, pad: bool) []const Key {
    var count: usize = 0;

    for (specs) |spec| {
        if (count == shown.len) break;
        if (spec.only) |device| if ((device == .pad) != pad) continue;

        const label = binds.show(spec.s, pad);

        if (label.len == 0) continue;

        shown[count] = .{ .k = label, .a = spec.a };
        count += 1;
    }

    return shown[0..count];
}

const battle_keys = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.walk_keys } }, .a = "Move" },
    .{ .s = .{ .all = .foot_jump }, .a = "Jump, parachute" },
    .{ .s = .{ .all = .foot_enter }, .a = "Get in, out" },
    .{ .s = .{ .all = .foot_walk }, .a = "Run" },
    .{ .s = .{ .all = .foot_crouch }, .a = "Crouch, slide" },
    .{ .s = .{ .all = .foot_camera }, .a = "Camera view" },
    .{ .s = .{ .all = .map }, .a = "Map" },
    .{ .s = binds.pause, .a = "Pause" },
};

const jet_basics = [_]Spec{
    .{ .s = .{ .list = &.{ .plane_fast, .plane_slow } }, .a = "Speed" },
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &.{ .plane_left, .plane_right } } }, .a = "Turn" },
    .{ .s = .{ .one = .plane_up }, .a = "Up" },
    .{ .s = .{ .one = .plane_down }, .a = "Down" },
    .{ .s = .{ .one = .plane_burner }, .a = "Afterburner" },
    .{ .s = .{ .one = .plane_exit }, .a = "Jump out" },
};

const jet_keys = jet_basics ++ [_]Spec{.{ .s = binds.look, .a = "Look" }};

const jet_mouse_keys = jet_basics ++ [_]Spec{ .{ .s = binds.look, .a = "Steer" }, .{ .s = .{ .one = .plane_look }, .a = "Look" } };

const ship_keys = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.drive_keys } }, .a = "Sail" },
    .{ .s = binds.look, .a = "Aim" },
    .{ .s = .{ .one = .vehicle_boost }, .a = "Boost" },
    .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" },
};

const scope_key = [_]Spec{.{ .s = .{ .click = .vehicle_scope }, .a = "Scope" }};

const truck_keys = scope_key ++ [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.drive_keys } }, .a = "Drive" },
    .{ .s = binds.look, .a = "Aim at a jet" },
    .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" },
};

const armed_keys = scope_key ++ [_]Spec{
    .{ .s = .{ .one = .vehicle_gas }, .a = "Gas" },
    .{ .s = .{ .one = .vehicle_brake }, .a = "Brake" },
    .{ .s = .{ .one = .vehicle_boost }, .a = "Tap Nitro" },
    .{ .s = .{ .one = .vehicle_handbrake }, .a = "Handbrake" },
    .{ .s = .{ .one = .vehicle_camera }, .a = "Camera" },
    .{ .s = .{ .one = .vehicle_reset }, .a = "Reset" },
    .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" },
};

const cannon_keys = scope_key ++ [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.drive_keys } }, .a = "Drive" },
    .{ .s = binds.look, .a = "Aim" },
    .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" },
};

const foot_keys = [_]Spec{
    .{ .s = .{ .one = .foot_enter }, .a = "Get in" },
    .{ .s = .{ .one = .map }, .a = "Map" },
};

fn armedKeys(help: bool) ?[]const Spec {
    const armed = @import("arms.zig");

    if (!armed.live()) return null;

    if (@import("air.zig").flying()) return if (@import("settings.zig").mouse_jet) &jet_mouse_keys else &jet_keys;

    const start: usize = if (help) 0 else scope_key.len;

    if (!armed.riding()) return if (@import("driving.zig").driver()) armed_keys[start..] else null;

    if (armed.sailing()) return &ship_keys;

    return if (@import("samtruck.zig").cannonSelected()) cannon_keys[start..] else truck_keys[start..];
}

pub fn battleKeys(font: rl.Font, u: f32, cx: f32, y: f32, pad: bool) void {
    const keys = resolve(armedKeys(false) orelse &foot_keys, pad);

    keyStrip(font, u, cx - stripWidth(font, u, keys) / 2, y, keys);
}

fn controlHeading() [:0]const u8 {
    return if (tennis.active()) "BADMINTON   /   RETURN BEFORE IT LANDS" else "CONTROLS";
}

const badminton_keys = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.court_keys } }, .a = "Move and aim" },
    .{ .s = .{ .all = .court_drive }, .a = "Drive flat" },
    .{ .s = .{ .all = .court_smash }, .a = "Smash overhead" },
    .{ .s = .{ .all = .court_drop }, .a = "Drop near net" },
    .{ .s = .{ .all = .court_clear }, .a = "Clear deep" },
    .{ .s = .{ .all = .court_jump }, .a = "Jump" },
    .{ .s = .{ .all = .court_dash }, .a = "Dash" },
    .{ .s = .{ .all = .court_camera }, .a = "Camera view" },
    .{ .s = binds.pause, .a = "Pause" },
};

const sword_keys = [_]Spec{
    .{ .s = .{ .all = .sword_cut }, .a = "Cut, hold for heavy", .only = .keys },
    .{ .s = .{ .all = .sword_cut }, .a = "Cut", .only = .pad },
    .{ .s = .{ .all = .sword_heavy }, .a = "Heavy" },
    .{ .s = .{ .all = .sword_block }, .a = "Block" },
    .{ .s = .{ .all = .sword_dodge }, .a = "Dodge" },
    .{ .s = .{ .all = .sword_bash }, .a = "Bash" },
    .{ .s = .{ .all = .sword_jump }, .a = "Jump" },
    .{ .s = .{ .all = .sword_target }, .a = "Next opponent" },
    .{ .s = .{ .all = .sword_spin }, .a = "Spin cut" },
    .{ .s = .{ .sum = .{ .sword_forward, .sword_spin } }, .a = "Launch" },
    .{ .s = .{ .then = .{ .sword_jump, .sword_spin } }, .a = "Slam" },
    .{ .s = .{ .then = .{ .sword_dodge, .sword_cut } }, .a = "Dash cut" },
    .{ .s = .{ .all = .sword_camera }, .a = "Camera view" },
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.sword_keys } }, .a = "Move" },
    .{ .s = binds.pause, .a = "Pause" },
};

const wheel_keys = [_]Spec{
    .{ .s = .{ .one = .vehicle_gas }, .a = "Gas" },
    .{ .s = .{ .one = .vehicle_brake }, .a = "Brake" },
    .{ .s = .{ .one = .vehicle_handbrake }, .a = "Handbrake" },
    .{ .s = .{ .one = .vehicle_boost }, .a = "Boost" },
    .{ .s = .{ .one = .vehicle_horn }, .a = "Horn" },
    .{ .s = .{ .one = .vehicle_camera }, .a = "Camera" },
    .{ .s = .{ .one = .vehicle_reset }, .a = "Reset" },
    .{ .s = .{ .one = .vehicle_seat }, .a = "Seat" },
    .{ .s = .seat, .a = "Seat" },
    .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" },
};

const ride_keys = [_]Spec{ .{ .s = .{ .one = .vehicle_seat }, .a = "Seat" }, .{ .s = .seat, .a = "Seat" }, .{ .s = .{ .one = .vehicle_exit }, .a = "Exit" } };

const combat_keys = [_]Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &binds.walk_keys } }, .a = "Move" },
    .{ .s = .{ .raw = .{ .pad = "RS", .keys = "" } }, .a = "Look" },
    .{ .s = .{ .all = .foot_fire }, .a = "Shoot" },
    .{ .s = .{ .all = .foot_aim }, .a = "Aim" },
    .{ .s = .{ .all = .foot_jump }, .a = "Jump" },
    .{ .s = .{ .all = .foot_crouch }, .a = "Crouch, slide" },
    .{ .s = .{ .all = .foot_walk }, .a = "Sprint" },
    .{ .s = .{ .all = .foot_reload }, .a = "Reload" },
    .{ .s = .{ .all = .foot_grenade }, .a = "Grenade" },
    .{ .s = .{ .all = .foot_interact }, .a = "Pick up" },
    .{ .s = .{ .all = .foot_throw }, .a = "Throw gun" },
    .{ .s = .{ .all = .foot_swap }, .a = "Last weapon", .only = .pad },
    .{ .s = .{ .list = &.{ .foot_slot1, .foot_slot2, .foot_slot3, .foot_slot4 } }, .a = "Guns", .only = .keys },
    .{ .s = .{ .list = &.{ .foot_prev, .foot_next } }, .a = "Guns", .only = .pad },
    .{ .s = .{ .all = .foot_knife }, .a = "Knife" },
    .{ .s = .{ .all = .foot_camera }, .a = "Camera view" },
    .{ .s = .{ .one = .scores }, .a = "Scores", .only = .pad },
    .{ .s = .{ .raw = .{ .pad = "Start", .keys = "" } }, .a = "Pause" },
    .{ .s = .{ .raw = .{ .pad = "", .keys = "Esc" } }, .a = "Free mouse" },
    .{ .s = .{ .all = .foot_parry }, .a = "Parry" },
};

fn driveKeys(font: rl.Font, u: f32, w: f32, h: f32, pad: bool, wheel: bool, ride: Ride) void {
    const keys = resolve(if (ride != .none) raceSpecs(ride) else if (wheel) armedKeys(false) orelse &wheel_keys else &ride_keys, pad);
    const total = stripWidth(font, u, keys);
    const margin = @as(f32, if (ride != .none) 40 else 22) * u;
    if (battle.active() and ride == .none) {
        if (!battle.openingHints()) return;
        const split = if (total > w * 0.34) (keys.len + 1) / 2 else keys.len;
        const right = w - margin;
        const low = h - margin - 38 * u;
        keyStrip(font, u, right - stripWidth(font, u, keys[0..split]), low, keys[0..split]);
        if (split < keys.len) keyStrip(font, u, right - stripWidth(font, u, keys[split..]), low - 44 * u, keys[split..]);
        return;
    }

    keyStrip(font, u, if (wheel) w - margin - total else w / 2 - total / 2, h - margin - 38 * u, keys);
}

fn stripWidth(font: rl.Font, u: f32, keys: []const Key) f32 {
    const ks = 15 * u;
    var total: f32 = 12 * u;

    for (keys) |key| total += @max(ks * 1.4, ui.width(font, key.k, ks) + ks * 0.8) + 8 * u + ui.capsWidth(font, key.a, 14 * u) + 16 * u;

    return total;
}

fn keyStrip(font: rl.Font, u: f32, x0: f32, y: f32, keys: []const Key) void {
    const ks = 15 * u;
    const ls = 14 * u;
    const gap = 16 * u;
    const ph = 38 * u;
    var x = x0 + 14 * u;

    if (@import("air.zig").flying()) ui.flat(.{ .x = x0, .y = y, .width = stripWidth(font, u, keys), .height = ph }, 10 * u) else ui.card(x0, y, stripWidth(font, u, keys), ph, 1);

    for (keys) |key| {
        const kw = ui.keycap(font, key.k, x, y + (ph - ks * 1.4) / 2, ks, 1);

        x += kw + 8 * u;
        ui.caps(font, key.a, x, y + (ph - ls) / 2 - 1 * u, ls, ui.fade(kit.cream, 0.85));
        x += ui.capsWidth(font, key.a, ls) + gap;
    }
}

pub fn interact(font: rl.Font, u: f32, cx: f32, y: f32, key: [:0]const u8, verb: [:0]const u8, name: [:0]const u8, color: rl.Color) void {
    const label: [:0]const u8 = if (touch.shown) "TAP" else key;
    const ks = 14 * u;
    const vs = 12 * u;
    const ns = 18 * u;
    const kw = @max(ks * 1.4, ui.width(font, label, ks) + ks * 0.8);
    const vw = ui.capsWidth(font, verb, vs);
    const nw = ui.width(font, name, ns);
    const pw = 14 * u + kw + 12 * u + vw + 10 * u + nw + 18 * u;
    const ph = 40 * u;
    const x = cx - pw / 2;

    ui.card(x, y, pw, ph, 1);
    _ = ui.keycap(font, label, x + 14 * u, y + (ph - ks * 1.4) / 2, ks, 1);
    ui.caps(font, verb, x + 14 * u + kw + 12 * u, y + (ph - vs) / 2 - 1 * u, vs, ui.fade(kit.cream, 0.6));
    ui.text(font, name, x + 14 * u + kw + 12 * u + vw + 10 * u, y + (ph - ns) / 2 - 1 * u, ns, kit.cream);
    rl.DrawRectangleRec(.{ .x = x + 12 * u, .y = y + ph - 2 * u, .width = pw - 24 * u, .height = 2 * u }, color);
}

fn pause(g: *const Game, pad: bool, ride: Ride) void {
    if (menu.showing) return;

    const v = theme.view();
    const l = menu.pauseLayout();
    const s = l.s;
    const r = l.card;
    const touching = v.touch and !pad;

    frame.dim(1);

    if (asking) return;

    const hidden = @intFromBool(!@import("parry.zig").listed());
    const how: [:0]const u8 = if (pad) "Press Start to play" else if (touching) "Tap anywhere to play" else "Click anywhere to play";

    frame.card(r, s, 1);

    const pause_head = menu.pauseHead(s, l.u);
    const title_end = frame.title(r.x + 6 * l.u, r.y + pause_head.title_cy, s, "PAUSED", 1);

    frame.text(theme.body, how, r.x + 6 * l.u + 5 * s, r.y + pause_head.how_cy, 15 * s, r.width / 2, theme.mix(kit.cream, kit.muted, 0.5));
    frame.rule(r.x + 5 * l.u, r.x + r.width - 5 * l.u, r.y + pause_head.rule_y, s, 1);
    matchLine(g, title_end + 24 * s, r.x + r.width - 5 * l.u, r.y + pause_head.title_cy, s);
    menu.drawResume();

    const area = l.controls orelse return;

    if (touching) return tapList(area, s, tapRows(ride));

    const specs: []const Spec = if (jetmode.active) jethud.specs() else if (dronemode.active) dronehud.specs() else if (ride == .bike) &bike_list else if (ride != .none) raceSpecs(ride) else if (swordmode.active()) &sword_keys else if (tennis.active()) &badminton_keys else if (armedKeys(true)) |list| list else if (@import("driving.zig").driver()) &wheel_keys else if (battle.active()) &battle_keys else combat_keys[0 .. combat_keys.len - hidden];
    const listed = resolve(specs, pad);
    const between = 20 * s;
    const head = 36 * s;
    const cols: usize = if (@as(f32, @floatFromInt((listed.len + 2) / 3)) * 40 * s > area.height - head) 4 else 3;
    const rows = (listed.len + cols - 1) / cols;
    const col_w = (area.width - between * @as(f32, @floatFromInt(cols - 1))) / @as(f32, @floatFromInt(cols));
    const row_h = @min(56 * s, (area.height - head) / @as(f32, @floatFromInt(rows)));
    var chips: [4]f32 = @splat(0);

    for (listed, 0..) |b, i| chips[i % cols] = @max(chips[i % cols], frame.keyWidth(b.k, s));

    frame.text(theme.bold, controlHeading(), area.x + 10 * s, area.y + 12 * s, 14 * s, area.width, kit.muted);

    const parkour = g.parkourEnabled();
    for (listed, 0..) |b, i| {
        const col = i % cols;
        const row = i / cols;
        const cell: rl.Rectangle = .{ .x = area.x + (col_w + between) * @as(f32, @floatFromInt(col)), .y = area.y + head + row_h * @as(f32, @floatFromInt(row)), .width = col_w, .height = row_h };
        const mid = cell.y + row_h / 2;
        const chip_x = cell.x + 10 * s;
        const label_x = chip_x + chips[col] + 12 * s;

        if (row % 2 == 0) frame.stripe(cell, s, 1);

        cutKey(chip_x, mid, chips[col], s, b.k);
        const action = if (parkour and (std.mem.eql(u8, b.a, "Run") or std.mem.eql(u8, b.a, "Sprint"))) "Walk" else b.a;
        frame.text(theme.bold, action, label_x, mid, 16 * s, cell.x + col_w - label_x - 8 * s, kit.cream);
    }
}

const Tap = struct { press: hints.Press, action: [:0]const u8 };

fn tapButton(which: touch.Button, icon: touchart.Icon, action: [:0]const u8) Tap {
    return .{ .press = .{ .button = .{ .which = which, .icon = icon } }, .action = action };
}

fn tapWord(label: [:0]const u8, action: [:0]const u8) Tap {
    return .{ .press = .{ .word = label }, .action = action };
}

fn tapStick(action: [:0]const u8) Tap {
    return .{ .press = .stick, .action = action };
}

fn tapSwipe(action: [:0]const u8) Tap {
    return .{ .press = .drag, .action = action };
}

const foot_taps = [_]Tap{
    tapStick("Move"),                                  tapSwipe("Look"),
    tapButton(.fire, .fire, "Shoot"),                  tapButton(.aim, .aim, "Aim"),
    tapButton(.reload, .reload, "Reload"),             tapButton(.grenade, .grenade, "Grenade"),
    tapButton(.jump, .jump, "Jump"),                   tapButton(.jet_ascend, .rocket_up, "Jetpack up"),
    tapButton(.jet_descend, .crouch, "Crouch, slide"), tapButton(.use, .pickup, "Pick up"),
    tapButton(.parry, .parry, "Parry"),
};

const battle_taps = [_]Tap{ tapStick("Move"), tapSwipe("Look"), tapButton(.jump, .jump, "Jump"), tapButton(.use, .enter, "Get in") };

const jet_taps = [_]Tap{
    tapStick("Turn and speed"),         tapSwipe("Steer"),
    tapWord("UP", "Climb"),             tapButton(.boost, .boost, "Boost"),
    tapButton(.fire, .fire, "Guns"),    tapButton(.aim, .missile, "Missile"),
    tapWord("BOMB", "Bomb"),            tapWord("FLARE", "Flares"),
    tapButton(.use, .exit, "Jump out"),
};

const ship_taps = [_]Tap{
    tapStick("Sail"),                     tapSwipe("Aim"),
    tapButton(.boost, .boost, "Boost"),   tapButton(.fire, .fire, "Guns"),
    tapButton(.aim, .missile, "Missile"), tapButton(.jet_ascend, .fire, "Anti-air"),
    tapButton(.use, .exit, "Get out"),
};

const truck_taps = [_]Tap{ tapStick("Drive"), tapSwipe("Aim at a jet"), tapButton(.fire, .missile, "Missile"), tapButton(.reload, .aim, "Scope"), tapButton(.use, .exit, "Get out") };

const cannon_taps = [_]Tap{ tapStick("Drive"), tapSwipe("Aim"), tapButton(.fire, .fire, "Cannon"), tapButton(.reload, .aim, "Scope"), tapButton(.use, .exit, "Get out") };

const armed_taps = [_]Tap{
    tapStick("Steer"),                         tapButton(.gas, .gas, "Gas"),
    tapButton(.brake, .brake, "Brake"),        tapButton(.boost, .boost, "Boost"),
    tapButton(.fire, .rocket_up, "Bazooka"),   tapButton(.aim, .missile, "Missile"),
    tapButton(.reload, .aim, "Scope"),         tapButton(.horn, .fire, "Gun"),
    tapButton(.jump, .handbrake, "Handbrake"), tapButton(.camera, .camera, "Camera"),
    tapButton(.use, .exit, "Get out"),
};

const wheel_taps = [_]Tap{
    tapStick("Steer"),                         tapButton(.gas, .gas, "Gas"),
    tapButton(.brake, .brake, "Brake"),        tapButton(.boost, .boost, "Boost"),
    tapButton(.jump, .handbrake, "Handbrake"), tapButton(.horn, .horn, "Horn"),
    tapButton(.camera, .camera, "Camera"),     tapButton(.flip, .flip, "Flip"),
    tapButton(.seat, .seat, "Seat"),           tapButton(.use, .exit, "Get out"),
};

const armed_auto_taps = [_]Tap{armed_taps[0]} ++ armed_taps[2..].*;
const wheel_auto_taps = [_]Tap{wheel_taps[0]} ++ wheel_taps[2..].*;

const passenger_taps = [_]Tap{
    tapSwipe("Look"),                tapButton(.fire, .fire, "Shoot"),
    tapButton(.aim, .aim, "Aim"),    tapButton(.reload, .reload, "Reload"),
    tapButton(.seat, .seat, "Seat"), tapButton(.use, .exit, "Get out"),
};

const car_taps = [_]Tap{
    tapStick("Steer"),                  tapButton(.boost, .boost, "Nitro"),
    tapButton(.brake, .brake, "Brake"), tapWord("DRIFT", "Drift"),
    tapButton(.fire, .fire, "Shoot"),   tapButton(.aim, .aim, "Lean out"),
    tapWord("360", "Spin or roll"),     tapWord("< >", "Change gun"),
};

const car_pedal_taps = [_]Tap{tapWord("<< >>", "Steer")} ++ car_taps[1..].*;

const bike_taps = [_]Tap{
    tapStick("Steer"),                       tapButton(.boost, .boost, "Nitro"),
    tapButton(.brake, .brake, "Brake"),      tapWord("DRIFT", "Drift"),
    tapButton(.fire, .hit_left, "Hit left"), tapButton(.right, .hit_right, "Hit right"),
    tapButton(.kick, .kick, "Kick"),         tapButton(.block, .block, "Deflect"),
    tapButton(.grab, .grab, "Grab"),         tapButton(.target, .target, "Next target"),
    tapWord("360", "Spin"),
};

const court_taps = [_]Tap{
    tapStick("Move and aim"),                    tapButton(.drive, .drive, "Drive flat"),
    tapButton(.smash, .smash, "Smash overhead"), tapButton(.drop, .drop, "Drop near net"),
    tapButton(.clear, .clear, "Clear deep"),     tapButton(.jump, .jump, "Jump"),
    tapButton(.dash, .dash, "Dash"),
};

const sword_taps = [_]Tap{
    tapStick("Move"),                                    tapButton(.fire, .knife, "Cut, hold for heavy"),
    tapButton(.block, .block, "Block"),                  tapButton(.dash, .dash, "Dodge"),
    tapButton(.kick, .hit_left, "Bash"),                 tapButton(.jump, .jump, "Jump"),
    tapButton(.spin, .swap, "Spin cut, launch or slam"), tapButton(.target, .target, "Next opponent"),
};

const sortie_taps = [_]Tap{
    tapStick("Fly"),                                tapSwipe("Look"),
    tapButton(.fire, .fire, "Gun"),                 tapButton(.aim, .missile, "Missiles"),
    tapButton(.jet_ascend, .rocket_down, "Flares"), tapButton(.jet_descend, .brake, "Air brake"),
    tapButton(.boost, .boost, "Afterburner"),       tapButton(.use, .target, "Next target"),
};

const drone_taps = [_]Tap{
    tapStick("Move"),                            tapStick("Look"),
    tapButton(.fire, .fire, "Blaster"),          tapButton(.aim, .missile, "Missile"),
    tapButton(.jet_ascend, .rocket_up, "Climb"), tapButton(.jet_descend, .rocket_down, "Descend"),
    tapButton(.boost, .boost, "Boost"),
};

const dive_taps = [_]Tap{
    tapStick("Move"),                              tapStick("Look"),
    tapButton(.fire, .fire, "Detonate"),           tapButton(.jet_ascend, .rocket_up, "Climb"),
    tapButton(.jet_descend, .rocket_down, "Dive"), tapButton(.boost, .boost, "Boost"),
};

fn tapRows(ride: Ride) []const Tap {
    const armed = @import("arms.zig");
    const driving = @import("driving.zig");

    if (jetmode.active) return &sortie_taps;

    if (dronemode.active) return if (@import("dronematch.zig").kamikaze(0)) &dive_taps else &drone_taps;

    if (ride == .bike) return &bike_taps;

    if (ride == .car) return if (settings.race_stick) &car_taps else &car_pedal_taps;

    if (swordmode.active()) return &sword_taps;

    if (tennis.active()) return &court_taps;

    if (armed.live()) {
        if (@import("air.zig").flying()) return &jet_taps;

        if (armed.riding()) {
            if (armed.sailing()) return &ship_taps;
            return if (@import("samtruck.zig").cannonSelected()) &cannon_taps else &truck_taps;
        }

        if (driving.driver()) return if (settings.touch_auto_gas) &armed_auto_taps else &armed_taps;
    }

    if (driving.driver()) return if (settings.touch_auto_gas) &wheel_auto_taps else &wheel_taps;

    if (driving.driving()) return &passenger_taps;

    if (battle.active()) return &battle_taps;

    return if (@import("parry.zig").listed()) &foot_taps else foot_taps[0 .. foot_taps.len - 1];
}

fn tapList(area: rl.Rectangle, s: f32, taps: []const Tap) void {
    const v = theme.view();
    const cols: usize = if (area.width >= 560 * s) 3 else 2;
    const rows = (taps.len + cols - 1) / cols;
    const between = 12 * s;
    const col_w = (area.width - between * @as(f32, @floatFromInt(cols - 1))) / @as(f32, @floatFromInt(cols));
    const head = 30 * s;
    const row_h = @min(56 * s, (area.height - head) / @as(f32, @floatFromInt(rows)));
    const tall = @min(32 * s, row_h - 4 * s);
    const k = 14 * s / kit.size(v, .caption);
    var chips: [3]f32 = @splat(tall);

    for (taps, 0..) |t, i| {
        if (t.press == .word or t.press == .drag) chips[i % cols] = @max(chips[i % cols], hints.chipWidth(v, t.press) * k);
    }

    touchart.prepare(touch.layout(@floatFromInt(rl.GetScreenWidth()), @floatFromInt(rl.GetScreenHeight())).unit);

    frame.text(theme.bold, controlHeading(), area.x + 8 * s, area.y + 10 * s, 14 * s, area.width, kit.muted);

    for (taps, 0..) |t, i| {
        const col = i % cols;
        const row = i / cols;
        const cell: rl.Rectangle = .{ .x = area.x + (col_w + between) * @as(f32, @floatFromInt(col)), .y = area.y + head + row_h * @as(f32, @floatFromInt(row)), .width = col_w, .height = row_h };
        const mid = cell.y + row_h / 2;
        const chip_x = cell.x + 8 * s;
        const wide = if (t.press == .word or t.press == .drag) chips[col] else tall;
        const label_x = chip_x + chips[col] + 10 * s;

        if (row % 2 == 0) frame.stripe(cell, s, 1);

        hints.chip(v, t.press, .{ .x = chip_x + (chips[col] - wide) / 2, .y = mid - tall / 2, .width = wide, .height = tall }, k, 1);
        frame.text(theme.bold, t.action, label_x, mid, 16 * s, cell.x + col_w - label_x - 6 * s, kit.cream);
    }
}

fn cutKey(x: f32, cy: f32, w: f32, s: f32, key: [:0]const u8) void {
    frame.cut(.{ .x = x, .y = cy - 16 * s, .width = w, .height = 32 * s }, 6 * s, kit.line);
    frame.centred(theme.bold, key, x + w / 2, cy, 14 * s, w - 6 * s, kit.cream);
}

fn matchLine(g: *const Game, from: f32, right: f32, cy: f32, s: f32) void {
    var text: [112]u8 = undefined;
    var cells: [4]kit.Cell = undefined;
    var list: []const kit.Cell = &.{};

    if (g.racing) {
        const player = shared.race.player_slot;
        const state = &g.race;

        const online = @import("raceonline.zig");
        const rank = if (online.active) online.position() else state.position(player);
        cells[0] = .{ .text = if (rank) |place| print(text[0..24], "POS {d}/{d}", .{ place, online.racers() }) else "POS -", .color = kit.mint };
        cells[1] = .{ .text = print(text[24..48], "LAP {d}/{d}", .{ state.currentLap(player), state.config.laps }) };
        cells[2] = .{ .text = raceTime(text[48..80], state.racers[player].total) };
        list = cells[0..3];
    } else list = net.matchCells(g, &text, &cells);

    if (list.len == 0) return;

    const gap = 34 * s;
    var total: f32 = -gap;

    for (list) |c| total += cellWidth(c, s) + gap;

    const t = s * @min(1, (right - from) / @max(total, 1));
    const between = 34 * t;
    var x = right - total * t / s;

    for (list, 0..) |c, i| {
        if (i > 0) frame.divider(x - between / 2, cy, 22 * t, t, 1);

        const dot: f32 = if (c.dot != null) 18 * t else 0;
        const w = cellWidth(c, t) - dot;

        if (c.dot) |color| frame.cut(.{ .x = x, .y = cy - 5 * t, .width = 10 * t, .height = 10 * t }, 3 * t, color);

        frame.text(theme.bold, c.text, x + dot, cy, 17 * t, w + t, c.color);
        x += dot + w + between;
    }
}

fn cellWidth(c: kit.Cell, s: f32) f32 {
    const dot: f32 = if (c.dot != null) 18 * s else 0;

    return dot + @max(frame.width(theme.bold, c.text, 17 * s), frame.width(theme.bold, c.min, 17 * s));
}

fn speedLines(w: f32, h: f32, u: f32, k: f32) void {
    const t: f32 = @floatCast(rl.GetTime());
    const cx = w / 2;
    const cy = h / 2;
    const reach = @sqrt(cx * cx + cy * cy);
    var i: f32 = 0;

    while (i < 42) : (i += 1) {
        const seed = @sin(i * 12.9898) * 43758.5453;
        const r0 = seed - @floor(seed);
        const ang = i / 42 * std.math.tau + r0 * 0.3;
        const phase = @mod(t * (1.6 + r0 * 1.8) + r0 * 7, 1);
        const start = reach * (0.52 + phase * 0.42);
        const len = reach * (0.06 + 0.1 * math01(k)) * (0.6 + r0);
        const dx = @cos(ang);
        const dy = @sin(ang);
        const a = (1 - phase) * 0.55 * math01(k * 1.3);

        rl.DrawLineEx(.{ .x = cx + dx * start, .y = cy + dy * start }, .{ .x = cx + dx * (start + len), .y = cy + dy * (start + len) }, (1.5 + r0 * 2) * u, ui.fade(ui.rgba(210, 235, 255, 255), a));
    }
}

const dial_room: f32 = 1.48;

var dial_speed: f32 = 0;

fn tierInk(t: shared.rush.Tier) rl.Color {
    return switch (t) {
        .off => kit.red,
        .yellow => ui.rgba(255, 196, 36, 255),
        .blue => ui.rgba(40, 196, 255, 255),
        .orange => ui.rgba(255, 112, 22, 255),
        .shock => ui.rgba(232, 44, 240, 255),
    };
}

fn raceSpeed(v: shared.vehicle.Vehicle) void {
    const view = theme.view();
    const dt = @min(rl.GetFrameTime(), 0.1);
    const kmh = @sqrt(v.speed * v.speed + v.side * v.side) * 3.6;

    dial_speed += (kmh - dial_speed) * @min(1, dt * (if (kmh > dial_speed) @as(f32, 14) else 10));

    // Smooth the bar only. The digits report current ground speed, including lateral slip.
    const dial_value: u32 = @intFromFloat(@round(kmh));

    var buf: [16]u8 = undefined;
    const num = print(&buf, "{d}", .{dial_value});
    const big = view.fs(46);
    const small = view.fs(16);
    const pad = view.sp(16);
    const gap = view.sp(8);
    const cap = theme.capHeight(theme.heavy, big);
    const unit_cap = theme.capHeight(theme.body, small);
    const num_w = theme.inkWidth(theme.heavy, "888", big);
    const unit_w = theme.inkWidth(theme.body, "KM/H", small);
    const bar_h = view.sp(6);
    const width = @max(view.sp(208), pad * 2 + num_w + gap + unit_w);
    const height = pad * 2 + cap + view.sp(12) + bar_h;
    const floor = if (touch.shown) view.h - theme.bottomInset() - view.sp(12) else view.h - 98 * @min(view.h / 900, view.w / 1500);
    const left = if (touch.shown) view.cx() + view.w * 0.2 else view.w - view.sp(264) - width;
    const r: rl.Rectangle = .{ .x = @round(left), .y = @round(floor - height), .width = width, .height = height };
    const mid = r.y + pad + cap / 2;
    const num_right = r.x + pad + num_w;
    const bar: rl.Rectangle = .{ .x = r.x + pad, .y = r.y + pad + cap + view.sp(12), .width = r.width - pad * 2, .height = bar_h };
    const room = @max(v.topSpeed(), 1) * 3.6 * dial_room;
    const fill = math01(dial_speed / room);
    const tick = @round(bar.x + bar.width / dial_room);
    const line = @max(1, @round(view.sp(4) / 2));

    theme.round(r, view.sp(12), theme.fade(kit.navy, 0.66));
    theme.writeInkRight(theme.heavy, num, num_right, mid, big, kit.cream);
    nitroview.counter(bar.x, bar.x + bar.width, r.y - view.sp(18));
    theme.writeInk(theme.body, "KM/H", num_right + gap, mid + cap / 2 - unit_cap / 2, small, theme.fade(kit.muted, 0.9));
    rl.DrawRectangleRec(bar, theme.fade(kit.cream, 0.14));

    if (fill > 0) rl.DrawRectangleRec(.{ .x = bar.x, .y = bar.y, .width = @round(bar.width * fill), .height = bar.height }, if (v.rush.wrecked()) kit.red else tierInk(v.rush.tier));

    rl.DrawRectangleRec(.{ .x = tick, .y = bar.y - line * 2, .width = line, .height = bar.height + line * 4 }, theme.fade(kit.cream, 0.5));
}

pub fn vehicleStatus(g: *const Game, font: rl.Font, pad: bool) void {
    if (@import("arms.zig").covers(g)) return;

    const driving = @import("driving.zig");
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    var buf: [64]u8 = undefined;

    if (driving.current(g)) |v| {
        if (g.racing) {
            if (@import("raceonline.zig").lobbyUp()) return;

            raceSpeed(v);

            if (!touch.shown) driveKeys(font, u, w, h, pad, driving.driver(), rideOf(g));

            return;
        }

        const s = v.spec();
        const pads = if (touch.shown) touch.layout(w, h) else null;
        const x = if (pads) |l| l.stick.x + l.base + 30 * u else 36 * u;
        const base = if (pads) |l| @min(l.stick.y + l.base, h - 22 * u) - 24 * u else h - 118 * u;
        const kmh = print(&buf, "{d}", .{@as(u32, @intFromFloat(@abs(v.speed) * 3.6))});
        const size = 40 * u;
        const nw = ui.width(font, kmh, size);
        const bar_x = x + @max(nw, 60 * u) + 16 * u;
        const bar_w = 200 * u;
        const bar_h = 7 * u;
        const bar_y = base - 14 * u;
        const frac = math01(v.hp / s.hp);
        const low = frac < 0.3;
        const segs: f32 = 4;
        const gap = 3 * u;
        const seg_w = (bar_w - gap * (segs - 1)) / segs;
        var i: f32 = 0;

        ui.card(x - 14 * u, base - 44 * u, @max(nw, 60 * u) + bar_w + 82 * u, 68 * u, 1);

        ui.text(font, kmh, x, base - size, size, kit.cream);
        ui.text(font, "KM/H", x, base + 2 * u, 13 * u, ui.fade(kit.cream, 0.6));

        while (i < segs) : (i += 1) {
            const sx = bar_x + i * (seg_w + gap);
            const fill = math01(frac * segs - i);

            rl.DrawRectangleRec(.{ .x = sx, .y = bar_y, .width = seg_w, .height = bar_h }, ui.fade(ui.ink, 0.45));

            if (fill > 0) rl.DrawRectangleRec(.{ .x = sx, .y = bar_y, .width = seg_w * fill, .height = bar_h }, if (low) ui.red else ui.rgba(255, 196, 90, 255));
        }

        ui.text(font, s.name, bar_x, bar_y - 24 * u, 18 * u, ui.fade(kit.cream, 0.85));

        const ny = bar_y + 13 * u;
        const nh = 6 * u;
        const glow = if (v.boosting) 0.5 + 0.5 * @sin(@as(f32, @floatCast(rl.GetTime())) * 30) else 0;
        const blue = if (battle.active()) tierInk(if (v.boosting) v.rush.tier else if (v.nitro >= shared.rush.shock_need) .shock else .yellow) else ui.rgba(90, 190, 255, 255);

        rl.DrawRectangleRounded(.{ .x = bar_x, .y = ny, .width = bar_w, .height = nh }, 1, 6, ui.fade(ui.ink, 0.45));

        if (v.nitro > 0.01) rl.DrawRectangleRounded(.{ .x = bar_x, .y = ny, .width = bar_w * math01(v.nitro), .height = nh }, 1, 6, if (!battle.active() and v.nitro >= 0.999) ui.rgba(150, 220, 255, 255) else blue);

        if (v.boosting) rl.DrawRectangleRounded(.{ .x = bar_x - 2 * u, .y = ny - 2 * u, .width = bar_w * math01(v.nitro) + 4 * u, .height = nh + 4 * u }, 1, 6, ui.fade(blue, 0.25 * glow));

        if (battle.active() and v.rush.tier == .yellow) {
            const lo = v.rush.zone_lo;
            const hi = @min(v.nitro, v.rush.zone_hi);
            if (hi > lo) rl.DrawRectangleRec(.{ .x = bar_x + lo * bar_w, .y = ny - u, .width = (hi - lo) * bar_w, .height = nh + 2 * u }, tierInk(.blue));
        }
        ui.text(font, "NITRO", bar_x + bar_w + 8 * u, ny - 3 * u, 12 * u, ui.fade(blue, if (v.nitro >= 0.999) 1 else 0.7));

        if (v.boosting) speedLines(w, h, u, @abs(v.speed) / @max(v.topSpeed(), 1));

        if (!touch.shown) driveKeys(font, u, w, h, pad, driving.driver(), rideOf(g));

        return;
    }

    if (g.dead > 0) return;

    const spot = driving.offered(g) orelse return;

    interact(font, u, w / 2, h / 2 + 90 * u, binds.key(.foot_enter, pad), "ENTER", print(&buf, "{s}", .{g.vehicles[spot.car].spec().name}), kit.yellow);
}
