const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const air = @import("air.zig");
const assets = @import("assets.zig");
const battle = @import("battle.zig");
const frame = @import("frame.zig");
const garage = @import("garage.zig");
const jetpics = @import("jetpics.zig");
const jetsetup = @import("jetsetup.zig");
const kit = @import("kit.zig");
const mips = @import("mips.zig");
const slant = @import("slant.zig");
const sortie = @import("sortie.zig");
const theme = @import("theme.zig");

const vehicle = shared.vehicle;
const Class = sortie.Class;

const names = [_][:0]const u8{ "CARS", "BIKES", "JETS", "SHIPS", "ARMOR" };
const across = 4;
const extra = [_][]const u8{ "skimmer", "grimtide", "battle_tank", "t12", "abrams", "predator", "rover", "strela" };

var sel: [names.len]usize = @splat(0);
var tab: usize = 0;
var cool: f32 = 0;
var shown: u64 = std.math.maxInt(u64) - 30;
var pictures: [extra.len]?rl.Texture2D = @splat(null);
var crops: [extra.len]rl.Rectangle = @splat(.{ .x = 0, .y = 0, .width = 1, .height = 1 });

pub fn load() void {
    jetpics.open();
    garage.ready();

    for (extra, 0..) |name, i| {
        if (pictures[i] != null) continue;

        var sub: [64]u8 = undefined;
        var buf: [640]u8 = undefined;
        const image = rl.LoadImage(assets.file(&buf, std.fmt.bufPrint(&sub, "ui/ships/{s}.png", .{name}) catch continue).ptr);

        if (image.data == null) continue;

        defer rl.UnloadImage(image);

        const tex = mips.upload(image);

        if (tex.id == 0) continue;

        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
        rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
        pictures[i] = tex;
        crops[i] = rl.GetImageAlphaBorder(image, 0.04);
    }
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn count(class: Class) usize {
    return switch (class) {
        .car, .bike => blk: {
            var n: usize = 0;

            for (vehicle.specs) |s| n += @intFromBool(s.open and (s.class == .bike) == (class == .bike));

            break :blk n;
        },
        .jet => shared.jetfight.fleet.len,
        .ship => shared.ship.specs.len,
        .truck => shared.samtruck.roster.len,
    };
}

fn kindOf(class: Class, index: usize) u8 {
    switch (class) {
        .car, .bike => {
            var n: usize = 0;

            for (vehicle.specs, 0..) |s, i| {
                if (!s.open or (s.class == .bike) != (class == .bike)) continue;
                if (n == index) return @intCast(i);

                n += 1;
            }

            return 0;
        },
        .jet => return shared.jetfight.fleet[index],
        .truck => return @backingInt(shared.samtruck.roster[index]),
        else => return @intCast(index),
    }
}

fn label(class: Class, kind: u8) [:0]const u8 {
    return switch (class) {
        .car, .bike => vehicle.specs[kind].name,
        .jet => air.specs[kind].name,
        .ship => shared.ship.specs[kind].name,
        .truck => @as(shared.samtruck.Kind, @fromBackingInt(kind)).name(),
    };
}

fn picture(class: Class, kind: u8, r: rl.Rectangle, a: f32) void {
    const i: usize = switch (class) {
        .car, .bike => return garage.picture(kind, r, a),
        .jet => return jetpics.draw(kind, r, a),
        .ship => kind,
        .truck => shared.ship.specs.len + (std.mem.indexOfScalar(shared.samtruck.Kind, &shared.samtruck.roster, @fromBackingInt(kind)) orelse return),
    };
    const tex = pictures[i] orelse return;
    const crop = crops[i];
    const k = @min(r.width / crop.width, r.height / crop.height);
    const w = @round(crop.width * k);
    const h = @round(crop.height * k);

    rl.DrawTexturePro(tex, crop, .{ .x = @round(r.x + (r.width - w) / 2), .y = @round(r.y + (r.height - h) / 2), .width = w, .height = h }, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, a));
}

const Facts = struct { speed: f32, hp: f32, arms: [2][:0]const u8 };

fn facts(class: Class, kind: u8) Facts {
    return switch (class) {
        .car => .{ .speed = vehicle.openTop(kind), .hp = vehicle.specs[kind].hp, .arms = .{ "Bazooka, machine gun", "4-missile salvo" } },
        .bike => .{ .speed = vehicle.openTop(kind), .hp = vehicle.specs[kind].hp, .arms = .{ "Bazooka, machine gun", "4-missile salvo" } },
        .jet => .{ .speed = air.specs[kind].top, .hp = air.specs[kind].hp, .arms = .{ "Cannon and bombs", "Missiles, flares" } },
        .ship => .{ .speed = shared.ship.specs[kind].top, .hp = shared.ship.specs[kind].hp, .arms = .{ if (kind == 0) "Deck gun" else "2 heavy guns", if (kind == 0) "2 missiles" else "6 missiles" } },
        .truck => .{
            .speed = 16,
            .hp = shared.samtruck.max_hp,
            .arms = if (@as(shared.samtruck.Kind, @fromBackingInt(kind)).cannon())
                .{ "Turret cannon", "Ground combat" }
            else
                .{ "4 guided missiles", "Air defense" },
        },
    };
}

fn line(x: f32, cy: f32, w: f32, s: f32, name: [:0]const u8, value: [:0]const u8, a: f32) void {
    const end = frame.width(theme.bold, value, 16 * s);

    frame.text(theme.body, name, x, cy, 15 * s, 110 * s, theme.fade(kit.muted, a));
    frame.text(theme.bold, value, x + w - end, cy, 16 * s, end + 2 * s, theme.fade(kit.cream, a));
}

fn sync() void {
    tab = @backingInt(sortie.choice.class);

    for (0..count(sortie.choice.class)) |i| {
        if (kindOf(sortie.choice.class, i) == sortie.choice.kind) sel[tab] = i;
    }
}

fn step(at: usize, by: i32, n: usize) usize {
    return @intCast(@mod(@as(i32, @intCast(at)) + by, @as(i32, @intCast(n))));
}

pub fn draw(dt: f32) bool {
    var go = false;
    var dx: i32 = 0;
    var dy: i32 = 0;
    var turn: i32 = 0;

    if (battle.state.ticks > shown + 30 or battle.state.ticks < shown) sync();

    shown = battle.state.ticks;
    cool = @max(0, cool - dt);
    garage.allow(1);

    if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) dx = 1;
    if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) dx = -1;
    if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dy = 1;
    if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dy = -1;
    if (rl.IsKeyPressed(rl.KEY_Q)) turn = -1;
    if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) turn = 1;
    if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) go = true;

    if (@import("pads.zig").find()) |id| {
        const ax = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
        const ay = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (ax > 0.6 and cool == 0)) dx = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (ax < -0.6 and cool == 0)) dx = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (ay > 0.6 and cool == 0)) dy = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (ay < -0.6 and cool == 0)) dy = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) turn = -1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) turn = 1;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) go = true;

        if ((@abs(ax) > 0.6 or @abs(ay) > 0.6) and cool == 0) cool = 0.22;
    }

    tab = step(tab, turn, names.len);
    theme.enterScene(theme.tag("ridepick", 0));

    const v = theme.view();
    const c = frame.chrome();
    const s = c.s;
    const a: f32 = 1;
    var buf: [48]u8 = undefined;

    frame.dim(0.94);
    frame.openPage(c, a);
    frame.heading(c, c.card.x + 46 * s, "PICK A VEHICLE", "", 0, theme.reveal(0));

    const left = c.card.x + 46 * s;
    const right = c.card.x + c.card.width - 46 * s;
    const list_w = 430 * s;
    const grid_w = right - left - list_w - 40 * s;
    const tabs_y = c.card.y + 104 * s;
    const tab_gap = 10 * s;
    const tab_w = @floor((grid_w - tab_gap * (names.len - 1)) / names.len);

    for (names, 0..) |name, i| {
        const r: rl.Rectangle = .{ .x = left + (tab_w + tab_gap) * @as(f32, @floatFromInt(i)), .y = tabs_y, .width = tab_w, .height = 46 * s };
        const feel = theme.touched(theme.tag("ride-tab", i), kit.hit(r), kit.hovering(r));

        if (feel.click) tab = i;

        frame.tab(r, s, name, .{ .on = i == tab, .hover = feel.lit > 0.15 }, a);
    }

    const class: Class = @fromBackingInt(@intCast(tab));
    const n = count(class);

    sel[tab] = step(@min(sel[tab], n - 1), dx, n);

    const down = @as(i32, @intCast(sel[tab])) + dy * across;

    if (down >= 0 and down < n) sel[tab] = @intCast(down);

    const foot: f32 = if (v.keyed()) 72 * s else 34 * s;
    const top = tabs_y + 66 * s;
    const bottom = c.card.y + c.card.height - foot;
    const gap = @round(14 * s);
    const card_w = @floor((grid_w - gap * (across - 1)) / across);
    const card_h = @floor((bottom - top - gap * 2) / 3);

    for (0..n) |i| {
        const kind = kindOf(class, i);
        const r: rl.Rectangle = .{ .x = left + (card_w + gap) * @as(f32, @floatFromInt(i % across)), .y = top + (card_h + gap) * @as(f32, @floatFromInt(i / across)), .width = card_w, .height = card_h };
        const feel = theme.touched(theme.tag("ride-card", tab * 32 + i), kit.hit(r), kit.hovering(r));
        const on = i == sel[tab];
        const path = frame.controlPath(r, s, on);
        const lift: f32 = if (on) 0.1 else if (feel.lit > 0.15) 0.05 else 0;

        if (feel.click) sel[tab] = i;

        slant.fill(path, .solid(theme.mix(theme.mix(kit.navy, kit.cream, 0.055), kit.flare, lift)));
        picture(class, kind, .{ .x = r.x + 10 * s, .y = r.y + 10 * s, .width = r.width - 20 * s, .height = r.height - 48 * s }, a);
        if (on) frame.outline(path, @max(2, 3 * s), kit.flare);
        frame.centred(theme.bold, label(class, kind), r.x + r.width / 2, r.y + r.height - 20 * s, 17 * s, r.width - 12 * s, if (on) kit.mint else kit.cream);
    }

    const kind = kindOf(class, sel[tab]);
    const x = right - list_w;
    const f = facts(class, kind);
    const go_h = 58 * s;
    const go_r: rl.Rectangle = .{ .x = x, .y = bottom - go_h, .width = list_w, .height = go_h };
    const lines_y = go_r.y - 158 * s;

    frame.text(theme.bold, label(class, kind), x, tabs_y + 23 * s, 34 * s, list_w, kit.cream);
    picture(class, kind, .{ .x = x, .y = top, .width = list_w, .height = lines_y - top - 26 * s }, a);
    line(x, lines_y, list_w, s, "Top speed", print(&buf, "{d} km/h", .{@as(u32, @intFromFloat(f.speed * 3.6))}), a);
    line(x, lines_y + 34 * s, list_w, s, "Health", print(&buf, "{d}", .{@as(u32, @intFromFloat(f.hp))}), a);
    line(x, lines_y + 68 * s, list_w, s, "Weapons", f.arms[0], a);
    line(x, lines_y + 102 * s, list_w, s, "", f.arms[1], a);

    const feel = theme.touched(theme.tag("ride-go", 0), kit.hit(go_r), kit.hovering(go_r));
    const wait = battle.wait();
    const available = @import("battleonline.zig").available(class, kind);
    const text = if (!available) "IN USE" else if (wait > 0) print(&buf, "READY IN {d}", .{@as(u32, @intFromFloat(@ceil(wait)))}) else "START";

    if (feel.click) go = true;

    frame.slim(go_r, s, text, .{ .primary = true, .icon = .play, .key = if (v.keyed()) (if (theme.pad_live) "A" else "Enter") else "", .hover = feel.lit > 0.15, .list = true }, a);

    if (v.keyed()) {
        const keys = [_]theme.Hint{
            .{ .key = if (theme.pad_live) "LB / RB" else "Q / E", .label = "Type" },
            .{ .key = if (theme.pad_live) "D-pad" else "Arrows", .label = "Vehicle" },
            .{ .key = if (theme.pad_live) "A" else "Enter", .label = "Start" },
        };

        frame.footer(c, &keys, a);
    }

    sortie.choice = .{ .class = class, .kind = kind };

    if (!go or !available) return false;

    battle.accept();

    return wait <= 0;
}
