const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const battle = @import("battle.zig");
const isleplan = @import("isleplan.zig");
const frame = @import("frame.zig");
const game_mod = @import("game.zig");
const hud = @import("hud.zig");
const kit = @import("kit.zig");
const matchboard = @import("matchboard.zig");
const net = @import("net.zig");
const parachute = @import("parachute.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const ui = @import("ui.zig");

const rules = shared.battle;
const math = shared.math;
const terrain = shared.terrain;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

const you: usize = game_mod.you;
const cells_wide = 256;
const rows_each = 16;
const sky = ui.rgba(96, 178, 255, 255);

var pixels: [cells_wide * cells_wide]rl.Color = undefined;
var sheet: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
var sheet_map: ?terrain.Map = null;
var sheet_row: usize = 0;
var opened = false;
var kit_rect: ?rl.Rectangle = null;

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn clock(buf: []u8, seconds: f32) [:0]const u8 {
    const s: u32 = @intFromFloat(@max(0, @ceil(seconds)));

    return print(buf, "{d}:{d:0>2}", .{ s / 60, s % 60 });
}

fn playing(g: *const Game) bool {
    return battle.active() and battle.state.live and g.match_phase == .live;
}

pub fn cells(g: *const Game, text: *[112]u8, out: *[4]kit.Cell) []const kit.Cell {
    const now = battle.state.storm.now();
    const urgent = now.closing or now.left < 10;
    var span: [16]u8 = undefined;

    out[0] = .{ .text = if (battle.teams) print(text[0..24], "{d} TEAMS", .{battle.state.roster.sidesLeft()}) else print(text[0..24], "{d} LEFT", .{battle.state.roster.left()}), .min = "16 LEFT", .dot = kit.cream };
    out[1] = .{ .text = if (now.done) "CIRCLE CLOSED" else print(text[24..64], "{s} {s}", .{ if (now.closing) "CLOSING" else "CIRCLE", clock(&span, now.left) }), .min = "CLOSING 0:00", .dot = sky, .color = if (urgent) kit.yellow else kit.cream };
    out[2] = .{ .text = print(text[64..96], "KILLS {d}", .{g.kills}), .min = "KILLS 00", .dot = kit.red };

    return out[0..3];
}

pub fn armour(u: f32, bar_x: f32, bar_y: f32, bar_w: f32) void {
    const have = battle.me().armour;
    const y = bar_y + 8 * u;
    var buf: [16]u8 = undefined;

    rl.DrawRectangleRec(.{ .x = bar_x, .y = y, .width = bar_w, .height = 3 * u }, ui.fade(kit.cream, 0.12));

    if (have <= 0) return;

    rl.DrawRectangleRec(.{ .x = bar_x, .y = y, .width = bar_w * math.clamp01(have / rules.max_armour), .height = 3 * u }, sky);

    const text = print(&buf, "{d}", .{@as(u32, @intFromFloat(@ceil(have)))});
    const size = 13 * u;
    const wide = ui.capsWidth(theme.bold, text, size);

    ui.caps(theme.bold, text, bar_x + bar_w - wide, bar_y - 21 * u, size, sky);
    theme.icon(.shield, bar_x + bar_w - wide - 11 * u, bar_y - 14 * u, 13 * u, sky);
}

fn kits(u: f32, x: f32, base: f32) void {
    const s = battle.me();
    const tall = 62 * u;
    const wide = 92 * u;
    const r: rl.Rectangle = .{ .x = x, .y = base - 52 * u, .width = wide, .height = tall };
    const some = s.packs > 0;
    const color = if (some) kit.cream else kit.faint;
    var buf: [8]u8 = undefined;

    kit_rect = r;
    ui.card(r.x, r.y, r.width, r.height, 1);
    theme.icon(.heart, r.x + 26 * u, r.y + tall / 2, 24 * u, if (some) ui.green else kit.faint);
    ui.text(theme.heavy, print(&buf, "{d}", .{s.packs}), r.x + 46 * u, r.y + 13 * u, 34 * u, color);

    if (some and !touch.shown) ui.caps(theme.bold, if (theme.pad_live) "DOWN" else "H", r.x + wide - (if (theme.pad_live) @as(f32, 34) else 17) * u, r.y + 5 * u, 12 * u, ui.fade(kit.cream, 0.7));
}

pub fn shows(b: touch.Button) bool {
    return switch (b) {
        .pause => true,
        .jet_ascend, .jet_descend, .grenade => false,
        .jump => !battle.watching() and (!battle.aboard() or battle.doorOpen()),
        else => !battle.watching() and !battle.airborne(),
    };
}

pub fn healTapped() bool {
    if (!battle.active()) return false;

    const r = kit_rect orelse return false;

    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), r);
}

fn name(item: rules.Item) [:0]const u8 {
    return switch (item.kind) {
        .gun => "",
        .ammo => "Ammo",
        .heal => "Bandage",
        .armour => if (item.rarity == .common) "Light armour" else "Heavy armour",
    };
}

fn tint(item: rules.Item) rl.Color {
    return switch (item.kind) {
        .gun => ui.rarity[@backingInt(item.rarity)],
        .ammo => ui.orange,
        .heal => ui.green,
        .armour => sky,
    };
}

fn prompt(font: rl.Font, u: f32, cx: f32, cy: f32, pad: bool) void {
    const i = battle.state.near orelse return;
    const l = battle.state.loot[i];
    var buf: [48]u8 = undefined;

    if (!l.active) return;

    const label = if (l.item.kind == .gun) print(&buf, "{s}", .{weapons.specs[l.item.weapon].name}) else name(l.item);

    hud.interact(font, u, cx, cy + 90 * u, if (pad) "X" else "E", if (pad) "HOLD" else "PICK UP", label, tint(l.item));
}

fn bake() void {
    if (sheet_map != terrain.current) {
        sheet_map = terrain.current;
        sheet_row = 0;
    }

    if (sheet_row >= cells_wide) return;

    const span = battle.span * 2;
    const step = span / cells_wide;

    for (sheet_row..@min(cells_wide, sheet_row + rows_each)) |row| {
        for (0..cells_wide) |col| {
            const x = -battle.span + (@as(f32, @floatFromInt(col)) + 0.5) * step;
            const z = -battle.span + (@as(f32, @floatFromInt(row)) + 0.5) * step;
            const wet = terrain.waterSurface(x, z) != null or terrain.height(x, z) < shared.movement.kill_y + 6;
            const slope = terrain.height(x + step, z) - terrain.height(x - step, z) + terrain.height(x, z + step) - terrain.height(x, z - step);
            const k = std.math.clamp(1 + slope / step * 0.22, 0.72, 1.3);

            const tone: ?[3]f32 = if (wet) null else isleplan.earth(x, z);

            pixels[row * cells_wide + col] = if (wet) .{ .r = 34, .g = 58, .b = 78, .a = 255 } else if (tone) |t| .{ .r = byte(t[0] * k), .g = byte(t[1] * k), .b = byte(t[2] * k), .a = 255 } else .{ .r = byte(92 * k), .g = byte(96 * k), .b = byte(80 * k), .a = 255 };
        }
    }

    sheet_row += rows_each;

    if (sheet_row < cells_wide) return;

    for (shared.world.pieces) |piece| {
        const box = piece.shape.bounds();
        const ground = terrain.height((box.min.x + box.max.x) / 2, (box.min.z + box.max.z) / 2);

        if (box.min.y > ground + 1.4 or box.max.y < ground + 1.1) continue;
        if ((box.max.x - box.min.x) * (box.max.z - box.min.z) > battle.span * battle.span * 0.4) continue;
        if (isleplan.active() and @min(box.max.x - box.min.x, box.max.z - box.min.z) < 4) continue;
        if (box.max.x < -battle.span or box.min.x > battle.span or box.max.z < -battle.span or box.min.z > battle.span) continue;

        const x0 = cell(box.min.x);
        const x1 = cell(box.max.x);
        const z0 = cell(box.min.z);
        const z1 = cell(box.max.z);

        for (z0..z1 + 1) |z| {
            for (x0..x1 + 1) |x| pixels[z * cells_wide + x] = .{ .r = 206, .g = 200, .b = 184, .a = 255 };
        }
    }

    if (sheet.id == 0) {
        sheet = rl.LoadTextureFromImage(.{ .data = &pixels, .width = cells_wide, .height = cells_wide, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });
        rl.SetTextureFilter(sheet, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(sheet, rl.TEXTURE_WRAP_CLAMP);
    } else rl.UpdateTexture(sheet, &pixels);
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 255));
}

fn cell(v: f32) usize {
    return @intFromFloat(std.math.clamp((v + battle.span) / (battle.span * 2) * cells_wide, 0, cells_wide - 1));
}

fn ringOn(mid: rl.Vector2, radius: f32, thick: f32, color: rl.Color) void {
    if (radius < 1) return;

    const n: usize = @intFromFloat(std.math.clamp(radius * 0.9, 24, 120));

    for (0..n) |i| {
        const a = @as(f32, @floatFromInt(i)) * std.math.tau / @as(f32, @floatFromInt(n));
        const b = a + std.math.tau / @as(f32, @floatFromInt(n));

        rl.DrawLineEx(.{ .x = mid.x + @cos(a) * radius, .y = mid.y + @sin(a) * radius }, .{ .x = mid.x + @cos(b) * radius, .y = mid.y + @sin(b) * radius }, thick, color);
    }
}

fn pointer(at: rl.Vector2, yaw: f32, size: f32, color: rl.Color) void {
    const d = math.flatDir(yaw);
    const side: rl.Vector2 = .{ .x = -d.z, .y = d.x };
    const tip: rl.Vector2 = .{ .x = at.x + d.x * size, .y = at.y + d.z * size };
    const left: rl.Vector2 = .{ .x = at.x - d.x * size * 0.6 - side.x * size * 0.66, .y = at.y - d.z * size * 0.6 - side.y * size * 0.66 };
    const right: rl.Vector2 = .{ .x = at.x - d.x * size * 0.6 + side.x * size * 0.66, .y = at.y - d.z * size * 0.6 + side.y * size * 0.66 };

    rl.DrawTriangle(tip, left, right, color);
    rl.DrawTriangle(tip, right, left, color);
}

fn chart(g: *const Game, r: rl.Rectangle, u: f32) void {
    const pad = 4 * u;
    const inner: rl.Rectangle = .{ .x = r.x + pad, .y = r.y + pad, .width = r.width - pad * 2, .height = r.height - pad * 2 };
    const k = inner.width / (battle.span * 2);
    const now = battle.state.storm.now();

    kit.rounded(r, 10 * u, kit.navy, 0.92);

    if (sheet.id != 0 and sheet_row >= cells_wide) rl.DrawTexturePro(sheet, .{ .x = 0, .y = 0, .width = cells_wide, .height = cells_wide }, inner, .{ .x = 0, .y = 0 }, 0, rl.WHITE);

    const on = struct {
        fn at(box: rl.Rectangle, scale: f32, x: f32, z: f32) rl.Vector2 {
            return .{ .x = box.x + (x + battle.span) * scale, .y = box.y + (z + battle.span) * scale };
        }
    }.at;

    rl.BeginScissorMode(@intFromFloat(inner.x), @intFromFloat(inner.y), @intFromFloat(inner.width), @intFromFloat(inner.height));
    ringOn(on(inner, k, now.circle.x, now.circle.z), now.circle.r * k, 2.5 * u, sky);

    if (!now.done) ringOn(on(inner, k, now.next.x, now.next.z), now.next.r * k, 2 * u, kit.cream);

    const f = &battle.state.flight;

    if (!f.over()) {
        const from = f.at(f.time);
        const open = f.at(@max(f.open, f.time));
        const shut = f.at(f.shut);

        rl.DrawLineEx(on(inner, k, f.from.x, f.from.z), on(inner, k, f.to.x, f.to.z), 1.5 * u, ui.fade(kit.cream, 0.45));

        if (f.time < f.shut) rl.DrawLineEx(on(inner, k, open.x, open.z), on(inner, k, shut.x, shut.z), 3.5 * u, kit.yellow);

        pointer(on(inner, k, from.x, from.z), f.heading(), 9 * u, kit.cream);
    }

    if (!battle.aboard()) pointer(on(inner, k, g.player.pos.x, g.player.pos.z), g.yaw, 9 * u, kit.yellow);

    rl.EndScissorMode();
}

pub fn mini(g: *const Game, r: rl.Rectangle, metres: f32) void {
    if (!playing(g)) return;

    const now = battle.state.storm.now();
    const ahead = math.flatDir(g.yaw);
    const right = ahead.cross(math.up);
    const at = g.player.pos;
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;

    rl.BeginScissorMode(@intFromFloat(r.x + 1), @intFromFloat(r.y + 1), @intFromFloat(r.width - 2), @intFromFloat(r.height - 2));

    for ([_]rules.Circle{ now.circle, now.next }, [_]rl.Color{ sky, kit.cream }, 0..) |c, color, i| {
        if (i == 1 and now.done) continue;

        const to: Vec3 = .{ .x = c.x - at.x, .z = c.z - at.z };

        ringOn(.{ .x = cx + to.dot(right) / metres, .y = cy - to.dot(ahead) / metres }, c.r / metres, @max(1.5, r.width * 0.011), color);
    }

    if (now.next.past(at.x, at.z) > 0) {
        const to: Vec3 = .{ .x = now.next.x - at.x, .z = now.next.z - at.z };
        const x = to.dot(right) / metres;
        const y = -to.dot(ahead) / metres;
        const len = @max(1, @sqrt(x * x + y * y));
        const share = @max(0, 1 - now.next.r / metres / len);

        rl.DrawLineEx(.{ .x = cx, .y = cy }, .{ .x = cx + x * share, .y = cy + y * share }, @max(1, r.width * 0.008), ui.fade(kit.cream, 0.6));
    }

    rl.EndScissorMode();
}

fn centred(font: rl.Font, text: [:0]const u8, cx: f32, y: f32, size: f32, color: rl.Color) void {
    ui.caps(font, text, cx - ui.capsWidth(font, text, size) / 2, y, size, color);
}

fn plate(font: rl.Font, u: f32, cx: f32, y: f32, text: [:0]const u8, color: rl.Color) void {
    const size = 17 * u;
    const wide = ui.capsWidth(font, text, size) + 32 * u;

    ui.card(cx - wide / 2, y, wide, 36 * u, 1);
    ui.caps(font, text, cx - wide / 2 + 16 * u, y + (36 * u - size) / 2 - u, size, color);
}

fn ask(font: rl.Font, u: f32, cx: f32, y: f32, verb: [:0]const u8, pad: bool) void {
    const key: [:0]const u8 = if (touch.shown) "TAP" else if (pad) "A" else "SPACE";
    const ks = 15 * u;
    const vs = 18 * u;
    const kw = @max(ks * 1.4, ui.width(font, key, ks) + ks * 0.8);
    const vw = ui.capsWidth(font, verb, vs);
    const wide = 16 * u + kw + 14 * u + vw + 18 * u;
    const tall = 46 * u;
    const x = cx - wide / 2;

    ui.card(x, y, wide, tall, 1);
    _ = ui.keycap(font, key, x + 16 * u, y + (tall - ks * 1.4) / 2, ks, 1);
    ui.caps(font, verb, x + 16 * u + kw + 14 * u, y + (tall - vs) / 2 - u, vs, kit.cream);
}

fn altitude(g: *const Game, font: rl.Font, u: f32, x: f32, cy: f32) void {
    const s = battle.me();
    const high = battle.height(g.player.pos);
    const tall = 150 * u;
    const top = cy - tall / 2;
    const most = rules.Flight.height(battle.span);
    const at = top + tall * (1 - math.clamp01(high / most));
    const open = top + tall * (1 - math.clamp01(rules.open_height / most));
    var buf: [24]u8 = undefined;

    ui.card(x - 14 * u, top - 16 * u, 108 * u, tall + 32 * u, 1);
    rl.DrawRectangleRec(.{ .x = x, .y = top, .width = 4 * u, .height = tall }, ui.fade(kit.cream, 0.18));
    rl.DrawRectangleRec(.{ .x = x, .y = at, .width = 4 * u, .height = top + tall - at }, kit.cream);

    if (!s.fall.canopy) {
        rl.DrawRectangleRec(.{ .x = x - 4 * u, .y = open - u, .width = 12 * u, .height = 2 * u }, kit.yellow);

        if (@abs(open - at) > 26 * u) ui.caps(font, "OPENS", x + 14 * u, open - 9 * u, 16 * u, kit.yellow);
    }

    ui.text(theme.heavy, print(&buf, "{d}", .{@as(u32, @intFromFloat(high))}), x + 14 * u, std.math.clamp(at - 14 * u, top - 4 * u, top + tall - 24 * u), 26 * u, kit.cream);
    ui.caps(font, "M", x + 14 * u + ui.width(theme.heavy, print(&buf, "{d}", .{@as(u32, @intFromFloat(high))}), 26 * u) + 5 * u, std.math.clamp(at - 7 * u, top + 3 * u, top + tall - 17 * u), 18 * u, kit.cream);
}

fn healing(font: rl.Font, u: f32, cx: f32, y: f32) void {
    const s = battle.me();

    if (s.healing <= 0) return;

    const wide = 240 * u;
    const share = 1 - s.healing / rules.heal_time;

    ui.card(cx - wide / 2 - 14 * u, y, wide + 28 * u, 46 * u, 1);
    centred(font, "HEALING", cx, y + 9 * u, 14 * u, kit.cream);
    rl.DrawRectangleRec(.{ .x = cx - wide / 2, .y = y + 32 * u, .width = wide, .height = 4 * u }, ui.fade(kit.cream, 0.16));
    rl.DrawRectangleRec(.{ .x = cx - wide / 2, .y = y + 32 * u, .width = wide * share, .height = 4 * u }, ui.green);
}

pub fn mapOpen() bool {
    return battle.active() and (opened or battle.aboard());
}

pub fn preload(tick: *const fn () void) void {
    battle.survey();
    parachute.ensure();
    tick();

    for (0..600) |_| {
        if (battle.readied()) break;

        tick();
    }

    var prng = std.Random.DefaultPrng.init(@intFromFloat(rl.GetTime() * 1e6));

    while (!battle.vet(prng.random(), 40)) tick();

    if (sheet_map != terrain.current) sheet_row = 0;

    while (sheet_map != terrain.current or sheet_row < cells_wide) {
        bake();
        tick();
    }
}

fn tapped(r: rl.Rectangle) bool {
    return touch.shown and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), kit.hit(r));
}

fn turner(r: rl.Rectangle, s: f32, key: [:0]const u8, forward: bool) bool {
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    const reach = 5 * s;
    const lean: f32 = if (forward) 1 else -1;
    const chip = if (key.len > 0) frame.keyWidth(key, s) else 0;
    const gap = 10 * s;
    const total = reach * 2 + if (chip > 0) chip + gap else 0;
    const mark = if (forward) cx + total / 2 - reach else cx - total / 2 + reach;

    frame.framed(r, 9 * s, 1.5 * s, theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, kit.cream, 0.05));

    for ([_]f32{ -1, 1 }) |side| {
        rl.DrawLineEx(.{ .x = mark + reach * 0.5 * lean, .y = cy }, .{ .x = mark - reach * 0.5 * lean, .y = cy + side * reach }, 2.5 * s, kit.cream);
    }

    if (chip > 0) _ = frame.keyChip(if (forward) cx - total / 2 else cx + total / 2 - chip, cy, s, key, kit.line, 1);

    return tapped(r);
}

fn watchBar(g: *const Game, pad: bool) void {
    const who = battle.state.watch;
    const b = &g.bots.items[who];
    const s = frame.scale();
    const u = frame.unit();
    const v = theme.screenView();
    const keyed = !touch.shown;
    const tall = frame.rowHeight();
    const gap = 2 * u;
    const inset = 3 * u;
    const mid_w = 300 * s;
    const side_w = @round((if (keyed) @as(f32, 86) else 74) * s);
    const leave_w = frame.slimWidth(s, &.{.{ .label = "LEAVE", .key = if (keyed) "Enter" else "" }});
    const wide = inset * 2 + side_w * 2 + mid_w + leave_w + gap * 3;
    const card: rl.Rectangle = .{ .x = @round(v.w / 2 - wide / 2), .y = @round(v.h - 24 * s - tall - inset * 2), .width = wide, .height = tall + inset * 2 };
    const y = card.y + inset;
    const back: rl.Rectangle = .{ .x = card.x + inset, .y = y, .width = side_w, .height = tall };
    const mid: rl.Rectangle = .{ .x = back.x + side_w + gap, .y = y, .width = mid_w, .height = tall };
    const next: rl.Rectangle = .{ .x = mid.x + mid_w + gap, .y = y, .width = side_w, .height = tall };
    const out: rl.Rectangle = .{ .x = next.x + side_w + gap, .y = y, .width = leave_w, .height = tall };
    const cx = mid.x + mid_w / 2;
    var text: [2][48]u8 = undefined;
    var turn: i32 = 0;
    var gone = false;

    frame.framed(card, 10 * s, 1.5 * s, theme.mix(kit.navy, kit.line, 0.95), theme.fade(kit.navy, 0.94));

    if (turner(back, s, if (!keyed) "" else if (pad) "LB" else "A", false)) turn = -1;
    if (turner(next, s, if (!keyed) "" else if (pad) "RB" else "D", true)) turn = 1;
    if (tapped(out)) gone = true;

    frame.slim(out, s, "LEAVE", .{ .icon = .home, .key = if (!keyed) "" else if (pad) "B" else "Enter", .primary = true }, 1);

    const kills = battle.state.roster.kills[who];

    frame.centred(theme.bold, print(&text[0], "{s}", .{net.slotName(who)}), cx, y + tall * 0.3, 19 * s, mid_w - 4 * u, kit.cream);
    frame.centred(theme.bold, print(&text[1], "{s}   {d} {s}", .{ if (battle.mates(you, who)) "TEAMMATE" else if (battle.state.roster.by[you] == who) "TOOK YOU OUT" else "WATCHING", kills, if (kills == 1) "KILL" else "KILLS" }), cx, y + tall * 0.68, 12 * s, mid_w - 4 * u, kit.muted);

    const bar: rl.Rectangle = .{ .x = mid.x + mid_w * 0.2, .y = y + tall - 3 * s, .width = mid_w * 0.6, .height = 3 * s };

    rl.DrawRectangleRec(bar, ui.fade(kit.cream, 0.14));
    rl.DrawRectangleRec(.{ .x = bar.x, .y = bar.y, .width = bar.width * math.clamp01(b.hp / rules.max_health), .height = bar.height }, kit.cream);

    if (rl.IsKeyPressed(rl.KEY_A) or rl.IsKeyPressed(rl.KEY_LEFT)) turn = -1;
    if (rl.IsKeyPressed(rl.KEY_D) or rl.IsKeyPressed(rl.KEY_RIGHT)) turn = 1;
    if (rl.IsKeyPressed(rl.KEY_ENTER)) gone = true;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) gone = true;
    }

    if (turn != 0) battle.follow(turn);
    if (gone) battle.leave();
}

pub fn draw(g: *const Game, font: rl.Font, pad: bool) void {
    kit_rect = null;

    if (!playing(g)) return;

    bake();

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const cx = w / 2;
    const cy = h / 2;
    const s = battle.me();
    const now = battle.state.storm.now();
    var buf: [64]u8 = undefined;

    if (rl.IsKeyPressed(rl.KEY_M)) opened = !opened;

    if (battle.aboard()) {
        const size = 340 * u;
        const v = theme.screenView();
        const f = &battle.state.flight;

        chart(g, .{ .x = if (v.touch) v.right - size else w - 22 * u - size, .y = if (v.touch) v.top else 22 * u, .width = size, .height = size }, u);

        if (battle.doorOpen()) {
            ask(font, u, cx, h - 150 * u, "JUMP", pad);
        } else if (f.time < f.open) {
            plate(font, u, cx, h - 146 * u, print(&buf, "DOOR OPENS IN {d}", .{@as(u32, @intFromFloat(@ceil(f.open - f.time)))}), kit.cream);
        }

        return;
    }

    if (battle.falling()) {
        altitude(g, font, u, if (touch.shown) w * 0.3 else 50 * u, cy);

        if (!s.fall.canopy and s.fall.time > 0.7) ask(font, u, cx, h - 150 * u, "OPEN PARACHUTE", pad);
    }

    if (opened) {
        const size = @min(h * 0.78, w * 0.6);

        chart(g, .{ .x = cx - size / 2, .y = cy - size / 2, .width = size, .height = size }, u);
    }

    if (battle.watching()) watchBar(g, pad);

    if (g.dead > 0) return;

    if (touch.shown) {
        kits(u, hud.touchHealthLeft(w, h, u) + ui.width(theme.heavy, "100", 44 * u) + 232 * u, hud.touchHealthBase(u));
    } else kits(u, 372 * u, h - 32 * u);

    const warn_y = if (touch.shown) @round(touch.besidePause(w, h).y + 33 * u) else 72 * u;

    if (now.circle.past(g.player.pos.x, g.player.pos.z) > 0) {
        plate(font, u, cx, warn_y, print(&buf, "OUTSIDE THE CIRCLE   -{d:.0} A SECOND", .{now.damage}), kit.red);
    } else if (now.closing and now.next.past(g.player.pos.x, g.player.pos.z) > 0) {
        plate(font, u, cx, warn_y, print(&buf, "CIRCLE IS CLOSING   {d:.0} M TO SAFETY", .{now.next.past(g.player.pos.x, g.player.pos.z)}), kit.yellow);
    }

    if (battle.falling()) return;

    prompt(font, u, cx, cy, pad);
    healing(font, u, cx, cy + 150 * u);

    const held = g.arsenal.current();

    if (held.weapon != weapons.knife and held.mag == 0 and held.reserve == 0) centred(theme.heavy, "NO AMMO", cx, cy + 40 * u, 18 * u, kit.red);

    const t = battle.state.toast;

    if (t.life > 0) centred(font, t.text, cx, cy + 62 * u, 17 * u, ui.fade(kit.cream, @min(1, t.life * 2)));
}

pub fn results(g: *const Game, pad: bool) matchboard.Choice {
    const s = frame.scale();
    const u = frame.unit();
    const keyed = theme.view().keyed() or pad;
    const roster = &battle.state.roster;
    const place = roster.placing(you);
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
    const won = place == 1;
    var text: [4][40]u8 = undefined;
    const by = roster.by[you];
    const note = if (won) print(&text[0], "{s}", .{if (battle.teams) "Last team standing" else "Last one standing"}) else if (by < you) print(&text[0], "Taken out by {s}", .{net.slotName(by)}) else print(&text[0], "Lost to the circle", .{});
    const stats = [_][2][:0]const u8{
        .{ "PLACE", print(&text[1], "#{d}", .{place}) },
        .{ "KILLS", print(&text[2], "{d}", .{g.kills}) },
        .{ "TIME", clock(&text[3], battle.state.lived) },
    };
    const w = @floor((right - left - gap * (stats.len - 1)) / stats.len);

    frame.dim(0.9);
    frame.card(r, s, 1);

    const title_end = frame.title(left + u, title_cy, s, if (won) "YOU WIN" else "MATCH OVER", 1);
    const note_w = @min(frame.width(theme.bold, note, 19 * s), right - title_end);

    frame.text(theme.bold, note, right - note_w, title_cy, 19 * s, note_w + s, kit.cream);

    for (stats, 0..) |stat, i| {
        const box: rl.Rectangle = .{ .x = left + (w + gap) * @as(f32, @floatFromInt(i)), .y = r.y + top, .width = w, .height = tall };
        const lit = i == 0 and won;

        frame.framed(box, 9 * s, if (lit) 2.5 * s else 1.5 * s, if (lit) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, if (lit) kit.yellow else kit.cream, if (lit) 0.1 else 0.045));
        frame.centred(theme.bold, stat[1], box.x + w / 2, box.y + tall * 0.42, 44 * s, w - 4 * u, kit.cream);
        frame.centred(theme.bold, stat[0], box.x + w / 2, box.y + tall * 0.78, 14 * s, w - 4 * u, kit.muted);
    }

    const labels = [_][:0]const u8{ "NEW MATCH", "MAIN MENU" };
    const marks = [_]theme.Icon{ .refresh, .home };
    const keys = if (pad) [_][:0]const u8{ "A", "B" } else [_][:0]const u8{ "Enter", "Esc" };
    const acts = [_]matchboard.Choice{ .again, .menu };
    const bw = frame.slimWidth(s, &.{ .{ .label = "NEW MATCH", .key = if (keyed) "Enter" else "" }, .{ .label = "MAIN MENU", .key = if (keyed) "Esc" else "" } });
    const buttons = frame.slimRow(2, r.x + r.width / 2, r.y + r.height - frame.footPad(s, true) - button_h, s, bw, button_h);
    var picked: matchboard.Choice = .none;

    for (labels, marks, keys, acts, 0..) |label, mark, key, act, i| {
        const touching = kit.hit(buttons[i]);
        const click = theme.press(theme.tag("battleover", i), touching);

        frame.slim(buttons[i], s, label, .{ .icon = mark, .key = if (keyed) key else "", .primary = i == 0, .hover = kit.hovering(touching) }, 1);

        if (click) picked = act;
    }

    if (rl.IsKeyPressed(rl.KEY_ENTER)) picked = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) picked = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) picked = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) picked = .menu;
    }

    return if (shared.net.results_s - net.timeLeft() > 0.8) picked else .none;
}
