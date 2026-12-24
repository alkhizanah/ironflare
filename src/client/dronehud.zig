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
const dronemissions = @import("dronemissions.zig");
const droneweapons = shared.droneweapons;
const frame = @import("frame.zig");
const render = @import("render.zig");

const drone = shared.drone;
const strike = shared.dronestrike;
const plan = shared.dronemission;
const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;

const plate_alpha: f32 = 0.72;
const map_reach: f32 = 45;
const ally_ink = ui.rgba(120, 184, 255, 255);
const foe_ink = ui.rgba(255, 92, 84, 255);
const shield_ink = ui.rgba(120, 184, 255, 255);
const energy_ink = kit.yellow;

const keyboard = [_]hud.Key{
    .{ .k = "WASD", .a = "Move" },     .{ .k = "Mouse", .a = "Look" },
    .{ .k = "Space", .a = "Climb" },   .{ .k = "Ctrl / C", .a = "Descend" },
    .{ .k = "Shift", .a = "Boost" },   .{ .k = "X", .a = "Brake" },
    .{ .k = "LMB", .a = "Blaster" },   .{ .k = "RMB / F", .a = "Missile" },
    .{ .k = "Esc", .a = "Free mouse" },
};

const controller = [_]hud.Key{
    .{ .k = "LS", .a = "Move" },     .{ .k = "RS", .a = "Look" },
    .{ .k = "RB / A", .a = "Climb" }, .{ .k = "LB", .a = "Descend" },
    .{ .k = "L3 / B", .a = "Boost" }, .{ .k = "X", .a = "Brake" },
    .{ .k = "RT", .a = "Blaster" },   .{ .k = "LT", .a = "Missile" },
    .{ .k = "Start", .a = "Pause" },
};

const keyboard_dive = [_]hud.Key{
    .{ .k = "WASD", .a = "Move" },     .{ .k = "Mouse", .a = "Look" },
    .{ .k = "Space", .a = "Climb" },   .{ .k = "Ctrl / C", .a = "Dive" },
    .{ .k = "Shift", .a = "Boost" },   .{ .k = "X", .a = "Brake" },
    .{ .k = "LMB", .a = "Detonate" },  .{ .k = "RMB / F", .a = "Detonate" },
    .{ .k = "Esc", .a = "Free mouse" },
};

const controller_dive = [_]hud.Key{
    .{ .k = "LS", .a = "Move" },     .{ .k = "RS", .a = "Look" },
    .{ .k = "RB / A", .a = "Climb" }, .{ .k = "LB", .a = "Dive" },
    .{ .k = "L3 / B", .a = "Boost" }, .{ .k = "X", .a = "Brake" },
    .{ .k = "RT", .a = "Detonate" },  .{ .k = "LT", .a = "Detonate" },
    .{ .k = "Start", .a = "Pause" },
};

pub fn binds(pad: bool) []const hud.Key {
    if (dronemode.kind == .kamikaze) return if (pad) &controller_dive else &keyboard_dive;

    return if (pad) &controller else &keyboard;
}

fn modeName() [:0]const u8 {
    return switch (dronemode.mode) {
        .free => "FREE FLIGHT",
        .deathmatch => "TEAM DEATHMATCH",
        .ffa => "FREE FOR ALL",
        .survival => "SURVIVAL",
        .missions => "MISSION",
    };
}

fn plate(x: f32, y: f32, w: f32, h: f32, u: f32) void {
    kit.rounded(.{ .x = x, .y = y, .width = w, .height = h }, 10 * u, kit.navy, plate_alpha);
}

fn meter(font: rl.Font, x: f32, y: f32, w: f32, u: f32, label: [:0]const u8, value: f32, total: f32, ink: rl.Color) void {
    var buf: [16]u8 = undefined;
    const frac = std.math.clamp(value / total, 0, 1);
    const shown = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(@ceil(@max(0, value))))}, 0) catch return;
    const size = 15 * u;

    ui.caps(font, label, x, y, 12 * u, ui.fade(kit.cream, 0.6));
    ui.text(theme.bold, shown, x + w - ui.width(theme.bold, shown, size), y - 2 * u, size, kit.cream);
    ui.bar(x, y + 18 * u, w, 5 * u, frac, ink);
}

fn vitals(font: rl.Font, x: f32, y: f32, u: f32) f32 {
    const s = dronemode.state;
    const w: f32 = 250 * u;
    const pad = 16 * u;
    const pitch = 34 * u;
    const h = pad * 2 + pitch * 3 - 10 * u;
    const low = s.health / s.hull_max < 0.3;

    plate(x, y, w + pad * 2, h, u);
    meter(font, x + pad, y + pad, w, u, "HULL", s.health, s.hull_max, if (low) ui.red else kit.cream);
    meter(font, x + pad, y + pad + pitch, w, u, "SHIELD", s.shield, s.shield_max, shield_ink);
    meter(font, x + pad, y + pad + pitch * 2, w, u, "ENERGY", s.energy * 100, 100, energy_ink);

    return h;
}

fn boostWord() struct { [:0]const u8, rl.Color } {
    const s = dronemode.state;

    if (s.boosting) return .{ "BOOSTING", energy_ink };

    if (s.energy < 0.15) return .{ "RECHARGING", ui.fade(kit.cream, 0.5) };

    return .{ "READY", kit.cream };
}

fn flight(font: rl.Font, right: f32, y: f32, h: f32, u: f32) void {
    const s = dronemode.state;
    var buf: [24]u8 = undefined;
    var abuf: [24]u8 = undefined;
    const pad = 16 * u;
    const w = 236 * u;
    const x = right - w;
    const speed = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(@round(s.speed() * 3.6)))}, 0) catch return;
    const alt = dronemode.altitude();
    const height = std.fmt.bufPrintSentinel(&abuf, "{d} M", .{@as(i32, @intFromFloat(@round(@max(0, alt))))}, 0) catch return;
    const big = 40 * u;
    const top = alt >= drone.ceiling - 0.6;
    const word = boostWord();
    const col = x + 120 * u;

    plate(x, y, w, h, u);
    ui.caps(font, "SPEED", x + pad, y + pad, 12 * u, ui.fade(kit.cream, 0.6));
    ui.text(theme.heavy, speed, x + pad, y + pad + 18 * u, big, kit.cream);
    ui.caps(font, "KM/H", x + pad, y + pad + 18 * u + big + 2 * u, 12 * u, ui.fade(kit.cream, 0.5));
    ui.caps(font, if (top) "CEILING" else "ALTITUDE", col, y + pad, 12 * u, if (top) kit.yellow else ui.fade(kit.cream, 0.6));
    ui.text(theme.bold, height, col, y + pad + 16 * u, 22 * u, if (top) kit.yellow else kit.cream);
    ui.caps(font, "BOOST", col, y + pad + 50 * u, 12 * u, ui.fade(kit.cream, 0.6));
    ui.text(theme.bold, word[0], col, y + pad + 66 * u, 14 * u, word[1]);
}

fn upper(buf: []u8, text: []const u8) [:0]const u8 {
    const n = @min(text.len, buf.len - 1);

    for (text[0..n], buf[0..n]) |ch, *out| out.* = std.ascii.toUpper(ch);

    buf[n] = 0;

    return buf[0..n :0];
}

fn modeTag(font: rl.Font, x: f32, y: f32, u: f32) void {
    var obuf: [48]u8 = undefined;
    var tbuf: [48]u8 = undefined;
    const mission = dronemode.mode == .missions;
    const title = if (mission) upper(&tbuf, dronemissions.current().name) else modeName();
    const map = if (mission) plan.objective(&dronematch.field, dronemissions.current(), &obuf) else if (shared.maps.current()) |d| d.name else "";
    const size = 15 * u;
    const pad = 14 * u;
    const tw = ui.width(theme.bold, title, size);
    const mw = ui.width(font, map, 13 * u);
    const w = pad * 2 + @max(tw, mw);

    plate(x, y, w, 52 * u, u);
    ui.text(theme.bold, title, x + pad, y + 9 * u, size, kit.cream);
    ui.text(font, map, x + pad, y + 29 * u, 13 * u, ui.fade(kit.cream, 0.55));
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

fn downed(cx: f32, cy: f32, u: f32) void {
    var buf: [40]u8 = undefined;
    const me = dronematch.fighters[0];
    const spent = me.out or (!dronematch.online and !dronematch.mayRespawn());
    const title: [:0]const u8 = if (me.sacrificed) "DETONATED" else if (spent) "OUT OF DRONES" else "DRONE DOWN";
    const left = @max(0, dronematch.respawnDelay() - dronemode.down_for);
    const note = if (spent and dronematch.mode == .survival) "Back when the wave is cleared" else if (spent) "Your wingmen fight on" else std.fmt.bufPrintSentinel(&buf, "Back in {d}", .{@as(u32, @intFromFloat(@ceil(left)))}, 0) catch return;
    const size = 30 * u;
    const nsize = 15 * u;
    const w = @max(ui.width(theme.heavy, title, size), ui.width(theme.bold, note, nsize)) + 48 * u;

    plate(cx - w / 2, cy - 120 * u, w, 78 * u, u);
    ui.text(theme.heavy, title, cx - ui.width(theme.heavy, title, size) / 2, cy - 108 * u, size, kit.cream);
    ui.text(theme.bold, note, cx - ui.width(theme.bold, note, nsize) / 2, cy - 70 * u, nsize, ui.fade(kit.cream, 0.6));
}

pub fn draw(g: *const Game, font: rl.Font) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const cx = w / 2;
    const cy = h / 2;
    const v = theme.screenView();
    const edge = 22 * u;
    const top_y = if (touch.shown) @max(v.top, 0) + 24 * u else edge;

    if (g.hurt_flash > 0) hurt(g, w, h, u, cx, cy);

    targets(g, u);
    markers(g, font, u);

    if (dronemode.state.destroyed and !dronematch.over()) downed(cx, cy, u) else if (dronemode.orbit == null and !dronemode.state.destroyed and !dronematch.over()) {
        hud.hipMark(cx, cy, u, 6 * u, kit.cream);
        hitMark(g, cx, cy, u);

        if (dronematch.kamikaze(0)) dive(font, cx, cy, u) else weapon(font, cx, cy, u);

        warning(font, cx, cy, u);
    }

    const map = minimap.combat(g);

    if (map) |m| blips(g, m, u);

    score(font, cx, top_y, u);
    killFeed(font, if (map) |m| m.x + m.width else w - edge, if (map) |m| m.y + m.height + 12 * u else top_y, u);
    waveBanner(cx, cy, u);

    if (touch.shown) {
        const left = hud.touchHealthLeft(w, h, u);
        const top = v.top + 8 * u;
        const tall = vitals(font, left, top, u);
        const right = if (map) |r| r.x - 12 * u else v.right - edge;

        flight(font, right, top, tall, u);
        modeTag(font, left, top + tall + 10 * u, u);

        return;
    }

    const tall = 2 * 16 * u + 3 * 34 * u - 10 * u;
    const bottom = h - edge;

    _ = vitals(font, edge, bottom - tall, u);
    flight(font, w - edge, bottom - tall, tall, u);
    modeTag(font, edge, top_y, u);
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

            ui.caps(font, word, cx - ui.width(font, word, 11 * u) / 2, y + 8 * u, 11 * u, foe_ink);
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

    for (1..dronematch.count) |i| {
        if (!dronematch.alive(i)) continue;

        const f = dronematch.fighters[i];
        const foe = dronematch.enemy(0, i);

        if (foe and !f.seen) continue;

        const at = f.state.pos.add(.{ .y = 0.55 });
        const to = at.sub(v.eye);
        const d = to.length();

        if (d > 150 or to.dot(v.forward) <= 0.2) continue;

        const raw = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);

        if (raw.x < 0 or raw.y < 0 or raw.x > sw or raw.y > sh) continue;

        const margin = 32 * u;
        const p: rl.Vector2 = .{ .x = std.math.clamp(raw.x, margin, sw - margin), .y = std.math.clamp(raw.y, margin + 20 * u, sh - margin) };

        const ink = if (foe) foe_ink else ally_ink;
        const bar_w = 40 * u;
        const life = drone.life(&f.state);
        var nbuf: [24]u8 = undefined;
        const label = print(&nbuf, "{s}", .{dronematch.name(i)});
        const size = 14 * u;
        const tw = ui.width(theme.bold, label, size);

        ui.text(theme.bold, label, p.x - tw / 2, p.y - 20 * u, size, ui.fade(ink, 0.95));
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

        const p = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);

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

        if (aimed == null or off < aimed.?.off) aimed = .{ .kind = t.kind, .x = p.x, .y = p.y + r + 4 * u, .d = d, .off = off };
    }

    if (aimed) |t| {
        var buf: [32]u8 = undefined;
        const label = print(&buf, "{s} {d} M", .{ strike.spec(t.kind).label, @as(u32, @intFromFloat(@round(t.d))) });
        const size = 14 * u;

        ui.text(theme.bold, label, t.x - ui.width(theme.bold, label, size) / 2, t.y, size, kit.cream);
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
    const size = 14 * u;

    rl.DrawTriangle(.{ .x = cx + dx * long_side, .y = cy + dy * long_side }, .{ .x = cx + dy * wide, .y = cy - dx * wide }, .{ .x = cx - dy * wide, .y = cy + dx * wide }, kit.yellow);
    ui.text(theme.bold, label, cx - dx * 28 * u - ui.width(theme.bold, label, size) / 2, cy - dy * 20 * u - size / 2, size, kit.cream);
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

    const word: [:0]const u8 = if (dronematch.threat >= 1) "AA LOCK" else "AIR DEFENSE IN RANGE";
    const size = 13 * u;
    const w = ui.width(theme.bold, word, size);
    const blink = dronematch.threat < 1 or @mod(rl.GetTime(), 0.5) < 0.3;

    if (!blink) return;

    ui.text(theme.bold, word, cx - w / 2, cy + 58 * u, size, if (dronematch.threat >= 1) foe_ink else kit.yellow);
    _ = font;
}

fn dive(font: rl.Font, cx: f32, cy: f32, u: f32) void {
    const s = dronemode.state;
    const fast = std.math.clamp(s.speed() / 30, 0, 1);
    const r = 26 * u;
    const ink = if (fast > 0.7) foe_ink else kit.yellow;
    const word: [:0]const u8 = if (touch.shown) "FIRE TO DETONATE" else if (theme.pad_live) "RT TO DETONATE" else "CLICK TO DETONATE";

    rl.DrawRing(.{ .x = cx, .y = cy }, r - 2 * u, r, -90, -90 + 360 * fast, 40, ui.fade(ink, 0.85));
    ui.caps(font, word, cx - ui.width(font, word, 11 * u) / 2, cy + 34 * u, 11 * u, ui.fade(kit.cream, 0.6));
}

fn clock(buf: []u8) [:0]const u8 {
    const whole: u32 = @intFromFloat(@ceil(@max(0, dronematch.left)));

    return print(buf, "{d}:{d:0>2}", .{ whole / 60, whole % 60 });
}

fn cell(font: rl.Font, x: f32, y: f32, w: f32, h: f32, u: f32, label: [:0]const u8, value: [:0]const u8, ink: rl.Color) void {
    const size = 22 * u;
    const vw = ui.width(theme.heavy, value, size);
    const lw = ui.width(font, label, 11 * u);

    ui.caps(font, label, x + (w - lw) / 2, y + 9 * u, 11 * u, ui.fade(kit.cream, 0.6));
    ui.text(theme.heavy, value, x + (w - vw) / 2, y + h - size - 8 * u, size, ink);
}

fn score(font: rl.Font, cx: f32, y: f32, u: f32) void {
    if (!dronematch.on() or dronematch.over() or dronematch.mode == .free) return;

    const cw = 92 * u;
    const h = 58 * u;
    const x = cx - cw * 1.5;
    var a: [16]u8 = undefined;
    var b: [16]u8 = undefined;
    var c: [16]u8 = undefined;

    plate(x, y, cw * 3, h, u);

    switch (dronematch.mode) {
        .deathmatch => {
            const mine = dronematch.fighters[0].team & 1;

            cell(font, x, y, cw, h, u, "YOUR TEAM", print(&a, "{d}", .{dronematch.scores[mine]}), ally_ink);
            cell(font, x + cw, y, cw, h, u, "TIME", clock(&b), kit.cream);
            cell(font, x + cw * 2, y, cw, h, u, "ENEMY", print(&c, "{d}", .{dronematch.scores[1 - mine]}), foe_ink);
        },
        .ffa => {
            var top: u16 = 0;

            for (dronematch.fighters[1..dronematch.count]) |f| top = @max(top, f.kills);

            cell(font, x, y, cw, h, u, "YOU", print(&a, "{d}", .{dronematch.fighters[0].kills}), kit.cream);
            cell(font, x + cw, y, cw, h, u, "TIME", clock(&b), kit.cream);
            cell(font, x + cw * 2, y, cw, h, u, "LEADER", print(&c, "{d}", .{top}), foe_ink);
        },
        .missions => {
            const m = dronemissions.current();
            const t = plan.tally(&dronematch.field, m);
            const what: [:0]const u8 = switch (m.goal) {
                .convoy => "CONVOY",
                .defense => "AIR DEFENSE",
                .depot => "DEPOT",
                .artillery => "BATTERY",
            };

            cell(font, x, y, cw, h, u, "TIME", clock(&a), if (dronematch.left < 30) foe_ink else kit.cream);
            cell(font, x + cw, y, cw, h, u, what, print(&b, "{d}/{d}", .{ t.done, t.total }), kit.yellow);
            cell(font, x + cw * 2, y, cw, h, u, "DRONES", print(&c, "{d}", .{dronematch.lives}), kit.cream);
        },
        .survival => {
            cell(font, x, y, cw, h, u, "WAVE", print(&a, "{d}", .{dronematch.wave}), kit.cream);
            cell(font, x + cw, y, cw, h, u, "HOSTILES", print(&b, "{d}", .{dronematch.wave_left}), foe_ink);
            cell(font, x + cw * 2, y, cw, h, u, "LIVES", print(&c, "{d}", .{dronematch.lives}), kit.cream);
        },
        else => {},
    }
}

fn killFeed(font: rl.Font, right: f32, top: f32, u: f32) void {
    const size = 13 * u;
    const row = 28 * u;
    const pad = 10 * u;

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

        kit.rounded(.{ .x = x, .y = y, .width = w, .height = row - 4 * u }, 7 * u, kit.navy, plate_alpha * a);

        const ty = y + (row - 4 * u - size) / 2;
        var at = x + pad;

        if (crash) {
            ui.text(theme.bold, victim, at, ty, size, ui.fade(if (ground) foe_ink else side(e.victim), a));
            at += vw + 8 * u;
            ui.text(font, verb, at, ty, size, ui.fade(kit.cream, 0.6 * a));
        } else {
            ui.text(theme.bold, killer, at, ty, size, ui.fade(side(e.killer), a));
            at += kw;
            ui.text(font, verb, at, ty, size, ui.fade(kit.cream, 0.6 * a));
            at += ww + 8 * u;
            ui.text(theme.bold, victim, at, ty, size, ui.fade(if (ground) foe_ink else side(e.victim), a));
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
    const size = 28 * u;
    const w = ui.width(theme.heavy, title, size) + 48 * u;

    plate(cx - w / 2, cy - 130 * u, w, 56 * u, u);
    ui.text(theme.heavy, title, cx - (w - 48 * u) / 2, cy - 130 * u + 14 * u, size, kit.cream);
}

pub const Action = enum { none, again, menu };

var results_seen: f64 = 0;
var results_since: f64 = 0;

fn headline() [:0]const u8 {
    if (dronematch.mode == .survival) return if (dronemissions.record) "NEW BEST" else "DRONES LOST";

    if (dronematch.mode == .missions) return if (dronematch.outcome == .won) "MISSION COMPLETE" else "MISSION FAILED";

    return switch (dronematch.outcome) {
        .won => "VICTORY",
        .lost => "DEFEAT",
        else => "DRAW",
    };
}

pub fn results(pad: bool) Action {
    const v = theme.view();
    const s = frame.scale();
    const u = frame.unit();
    const keyed = v.keyed() or pad;
    const n = dronematch.count;
    const mission = dronematch.mode == .missions;
    const lines = if (mission) breakdown() else &[_]Line{};
    const shown_rows = if (mission) lines.len + 1 else livePilots();
    const hd = frame.head(s, "VICTORY", 34 * s, 0);
    const button_h = frame.rowHeight();
    const labels_h: f32 = 13 * s + 2 * u;
    const foot_h = frame.footGap() + button_h + frame.footPad(s, true);
    const row_h = 38 * s;
    const rows_top = hd.content + labels_h;
    const bw = frame.slimWidth(s, &.{ .{ .label = "PLAY AGAIN", .key = "Enter" }, .{ .label = "MAIN MENU", .key = "Esc" } });
    const r = frame.middle(@max(900 * s, 2 * bw + 40 * u), rows_top + @as(f32, @floatFromInt(shown_rows)) * row_h + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const right = left + wide;
    const now = rl.GetTime();
    var action: Action = .none;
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
        .free => print(&sub_buf, "Free flight", .{}),
    };
    const sub_w = @min(frame.width(theme.bold, sub, 18 * s), right - title_end);

    frame.text(theme.bold, sub, right - sub_w, title_cy, 18 * s, sub_w + s, kit.cream);
    frame.rule(left, right, r.y + hd.rule_y, s, 1);

    const col_team = left + 24 * s;
    const col_name = left + 64 * s;
    const col_kills = left + wide * 0.62;
    const col_deaths = left + wide * 0.8;
    const rows_y = r.y + rows_top;
    const heads = if (mission) [_][:0]const u8{ "TARGET", "DESTROYED", "POINTS" } else if (dronematch.mode == .survival) [_][:0]const u8{ "PILOT", "KILLS", "LOSSES" } else [_][:0]const u8{ "PILOT", "KILLS", "DEATHS" };

    for (heads, [_]f32{ col_name, col_kills, col_deaths }) |label, x| {
        frame.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * s, 13 * s, wide * 0.2, kit.muted);
    }

    if (mission) {
        missionRows(lines, left, wide, rows_y, row_h, s, col_name, col_kills, col_deaths);
    } else pilotRows(n, left, wide, rows_y, row_h, s, col_team, col_name, col_kills, col_deaths);

    const button_y = r.y + r.height - frame.footPad(s, true) - button_h;
    const buttons = frame.slimRow(2, r.x + r.width / 2, button_y, s, bw, button_h);
    var wait_buf: [24]u8 = undefined;
    const first: [:0]const u8 = if (dronematch.online) print(&wait_buf, "NEXT ROUND {d}", .{@as(u32, @intFromFloat(@ceil(@max(0, dronematch.left))))}) else "PLAY AGAIN";
    const names = [_][:0]const u8{ first, "MAIN MENU" };
    const marks = [_]theme.Icon{ if (dronematch.online) .timer else .refresh, .home };
    const acts = [_]Action{ if (dronematch.online) .none else .again, .menu };

    for (names, marks, acts, 0..) |label, mark, act, i| {
        const e = theme.reveal(@floatFromInt(i));
        const reach = kit.hit(e.move(buttons[i]));
        const click = theme.press(theme.tag("droneresult", i), reach);
        const hint: [:0]const u8 = if (dronematch.online and i == 0) "" else if (pad) ([_][:0]const u8{ "A", "B" })[i] else ([_][:0]const u8{ "Enter", "Esc" })[i];

        frame.slim(e.move(buttons[i]), s, label, .{ .icon = mark, .key = if (keyed) hint else "", .primary = i == 0 and !dronematch.online, .hover = kit.hovering(reach) }, e.a);

        if (click and ready) action = act;
    }

    if (!ready) return .none;

    if (rl.IsKeyPressed(rl.KEY_ENTER) and !dronematch.online) action = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN) and !dronematch.online) action = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .menu;
    }

    return action;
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
