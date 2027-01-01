const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const game_mod = @import("game.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const render = @import("render.zig");
const brawl = @import("brawl.zig");
const touch = @import("touch.zig");
const nitroview = @import("nitroview.zig");
const bendsign = @import("bendsign.zig");
const icons_mod = @import("icons.zig");
const slotzones = @import("slotzones.zig");
const startlights = @import("startlights.zig");
const hud = @import("hud.zig");
const ui = @import("ui.zig");
const settings = @import("settings.zig");
const raceonline = @import("raceonline.zig");

const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;
const rules = shared.brawl;
const race = shared.race;

fn health(v: theme.View, x: f32, y: f32, w: f32, h: f32, k: f32, color: rl.Color) void {
    theme.round(.{ .x = x, .y = y, .width = w, .height = h }, h / 2, theme.fade(kit.navy, 0.7 * startlights.hud_alpha));

    if (k > 0.01) theme.round(.{ .x = x + v.sp(2), .y = y + v.sp(2), .width = @max(h - v.sp(4), (w - v.sp(4)) * k), .height = h - v.sp(4) }, (h - v.sp(4)) / 2, theme.fade(color, startlights.hud_alpha));
}

fn tone(k: f32) rl.Color {
    return if (k > 0.5) theme.teal else if (k > 0.25) theme.sun else theme.coral;
}

pub fn drawHud(g: *const Game, view: game_mod.View, icons: *const icons_mod.Icons, x: f32, y: f32, w: f32) f32 {
    if (!g.racing or g.race.phase == .results) return 0;

    const v = theme.view();
    const car = g.vehicles[race.player_slot];

    const box = status(v, car.twoWheeled(), x, y, w);

    wheels(v, car, x + box[0] + v.sp(8), y, box[1]);
    rack(v, icons, car.twoWheeled());

    if (!g.race.crashed(race.player_slot)) choke(g, v);

    if (!g.race.crashed(race.player_slot)) {
        if (car.twoWheeled()) {
            const rider = brawl.fighter(race.player_slot);

            if (rider.tool.gun()) {
                const point = brawl.bikeAimPoint(g);

                if (point.sub(view.eye).dot(view.forward) > 0.4) {
                    const screen = rl.GetWorldToScreen(.{ .x = point.x, .y = point.y, .z = point.z }, render.camera(g, view));
                    if (screen.x > 0 and screen.x < v.w and screen.y > 0 and screen.y < v.h) reticle(v, screen);
                }
            }
        } else if (brawl.lean_view > 0.5) reticle(v, .{ .x = v.cx(), .y = v.h / 2 });
    }

    if (!g.race.crashed(race.player_slot)) target(g, v);

    pops(g, v);
    banner(v);
    countdown(g, v);

    return box[1];
}

pub var cells: [rules.category_count]rl.Rectangle = undefined;
pub var cell_count: usize = 0;
pub var gun_on = false;
pub var gun_chevrons = false;
pub var pack_rect: rl.Rectangle = .{ .x = 0, .y = 0, .width = 0, .height = 0 };
pub var gun_zones: slotzones.Zones = std.mem.zeroes(slotzones.Zones);
pub var gun_rect: rl.Rectangle = .{ .x = 0, .y = 0, .width = 0, .height = 0 };

fn zoneBox(r: rl.Rectangle) slotzones.Box {
    return .{ .x = r.x, .y = r.y, .w = r.width, .h = r.height };
}

fn rectOf(b: slotzones.Box) rl.Rectangle {
    return .{ .x = b.x, .y = b.y, .width = b.w, .height = b.h };
}

fn chevron(b: rl.Rectangle, left: bool, v: theme.View, color: rl.Color) void {
    const cx = b.x + b.width / 2;
    const cy = b.y + b.height / 2;
    const half = v.sp(9);
    const dx: f32 = if (left) half * 0.5 else -half * 0.5;
    const tip: rl.Vector2 = .{ .x = cx - dx, .y = cy };
    const top: rl.Vector2 = .{ .x = cx + dx, .y = cy - half };
    const bottom: rl.Vector2 = .{ .x = cx + dx, .y = cy + half };

    rl.DrawLineEx(top, tip, v.sp(3.5), color);
    rl.DrawLineEx(tip, bottom, v.sp(3.5), color);
}

const Pen = struct {
    cx: f32,
    cy: f32,
    u: f32,
    color: rl.Color,

    fn line(p: Pen, ax: f32, ay: f32, bx: f32, by: f32, w: f32) void {
        rl.DrawLineEx(.{ .x = p.cx + ax * p.u, .y = p.cy + ay * p.u }, .{ .x = p.cx + bx * p.u, .y = p.cy + by * p.u }, w * p.u, p.color);
    }

    fn box(p: Pen, x: f32, y: f32, w: f32, h: f32) void {
        rl.DrawRectangleRec(.{ .x = p.cx + x * p.u, .y = p.cy + y * p.u, .width = w * p.u, .height = h * p.u }, p.color);
    }

    fn dot(p: Pen, x: f32, y: f32, r: f32) void {
        rl.DrawCircleV(.{ .x = p.cx + x * p.u, .y = p.cy + y * p.u }, r * p.u, p.color);
    }
};

fn picture(icons: *const icons_mod.Icons, tool: rules.Tool, r: rl.Rectangle, alpha: f32) void {
    const tex = icons.tex[tool.weapon()].texture;
    const wide = @min(r.width, r.height * 2);
    const dst: rl.Rectangle = .{ .x = r.x + (r.width - wide) / 2, .y = r.y + (r.height - wide / 2) / 2, .width = wide, .height = wide / 2 };
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, dst, .{ .x = 0, .y = 0 }, 0, theme.fade(.{ .r = 255, .g = 255, .b = 255, .a = 255 }, alpha));
}

fn ammo(buf: []u8, g: rules.Fighter) [:0]const u8 {
    const full = rules.gunSpec(g.tool).mag;

    return std.fmt.bufPrintSentinel(buf, "{d} / {d}", .{ g.rounds(), full }, 0) catch "";
}

fn lowMag(me: rules.Fighter) bool {
    return me.tool.gun() and me.reload <= 0 and me.rounds() <= @max(1, rules.gunSpec(me.tool).mag / 4);
}

fn icon(tool: rules.Tool, r: rl.Rectangle, color: rl.Color) void {
    const p: Pen = .{ .cx = r.x + r.width / 2, .cy = r.y + r.height / 2, .u = @min(r.width, r.height) * 0.4, .color = color };

    switch (tool) {
        .bat => {
            p.line(-0.8, 0.8, -0.2, 0.2, 0.14);
            p.line(-0.25, 0.25, 0.72, -0.72, 0.34);
            p.dot(0.72, -0.72, 0.17);
            p.dot(-0.8, 0.8, 0.12);
        },
        .hammer => {
            p.line(-0.8, 0.8, 0.28, -0.28, 0.17);
            p.line(0.02, -0.82, 0.82, -0.02, 0.44);
        },
        .sword => {
            p.line(-0.42, 0.42, 0.78, -0.78, 0.2);
            p.line(-0.62, 0.12, -0.12, 0.62, 0.14);
            p.line(-0.78, 0.78, -0.4, 0.4, 0.15);
        },
        .axe => {
            p.line(-0.8, 0.8, 0.55, -0.55, 0.16);
            p.line(0.2, -0.78, 0.72, -0.62, 0.34);
            p.line(0.62, -0.74, 0.82, -0.24, 0.3);
        },
        .chain => {
            for (0..5) |k| {
                const at = -0.68 + @as(f32, @floatFromInt(k)) * 0.34;

                rl.DrawRing(.{ .x = p.cx + at * p.u, .y = p.cy - at * p.u }, 0.12 * p.u, 0.24 * p.u, 0, 360, 12, color);
            }
        },
        .fists => {
            for (0..4) |k| p.dot(-0.48 + @as(f32, @floatFromInt(k)) * 0.32, -0.28, 0.18);

            p.box(-0.66, -0.24, 1.32, 0.56);
            p.box(-0.36, 0.3, 0.74, 0.36);
        },
        else => {},
    }
}

fn status(v: theme.View, bike: bool, x: f32, y: f32, w: f32) [2]f32 {
    const me = brawl.fighter(race.player_slot);
    const pad = v.sp(12);
    const row = v.sp(16);
    const gap = v.sp(8);
    const rows: f32 = if (bike) 2 else 1;
    const height = pad * 2 + rows * row + (rows - 1) * gap;
    const bar_x = x + pad + row + v.sp(10);
    const bar_w = w - pad * 2 - row - v.sp(10);
    var mid = y + pad + row / 2;

    theme.round(.{ .x = x, .y = y, .width = w, .height = height }, v.sp(12), theme.fade(kit.navy, 0.66 * startlights.hud_alpha));

    if (bike) {
        const k = me.health / rules.max_health;

        theme.icon(.person, x + pad + row / 2, mid, row, theme.fade(kit.cream, 0.78 * startlights.hud_alpha));
        health(v, bar_x, mid - v.sp(5), bar_w, v.sp(10), k, if (brawl.taken > 0) kit.cream else tone(k));
        mid += row + gap;
    }

    theme.icon(.car, x + pad + row / 2, mid, row, theme.fade(kit.cream, 0.78 * startlights.hud_alpha));
    health(v, bar_x, mid - v.sp(5), bar_w, v.sp(10), me.hull, if (brawl.taken > 0) kit.cream else tone(me.hull));

    return .{ w, height };
}

fn fitted(font: rl.Font, text: [:0]const u8, size: f32, room: f32) f32 {
    const wide = theme.measure(font, text, size);

    return if (wide > room) size * room / wide else size;
}

fn gunHead(v: theme.View, me: rules.Fighter, r: rl.Rectangle, head: f32) void {
    const pad = v.sp(8);
    const room = r.width - pad * 2;
    const top = r.y - head;
    var buf: [24]u8 = undefined;
    const name = rules.spec(me.tool).name;
    const reloading = me.reload > 0;
    const count: [:0]const u8 = if (reloading) "RELOADING" else ammo(&buf, me);
    const tint = if (reloading or lowMag(me)) theme.sun else if (me.rounds() == 0) kit.red else kit.cream;
    const name_size = fitted(theme.body, name, v.fs(14), room);
    const count_size = fitted(theme.heavy, count, if (reloading) v.fs(17) else v.fs(22), room);
    const name_h = v.up(name_size);
    const count_h = v.up(count_size);

    theme.write(theme.body, name, r.x + pad, top + pad + name_h / 2, name_size, theme.fade(kit.muted, 0.95 * startlights.hud_alpha));
    theme.write(theme.heavy, count, r.x + pad, top + pad + name_h + v.sp(2) + count_h / 2, count_size, theme.fade(tint, startlights.hud_alpha));

    if (reloading) {
        const total = rules.gunSpec(me.tool).reload;

        theme.round(.{ .x = r.x + pad, .y = r.y - v.sp(8), .width = room * shared.math.clamp01(1 - me.reload / total), .height = v.sp(3) }, v.sp(1.5), theme.fade(theme.sun, startlights.hud_alpha));
    }
}

fn gunHeadHeight(v: theme.View) f32 {
    return v.sp(8) + v.up(v.fs(14)) + v.sp(2) + v.up(v.fs(22)) + v.sp(14);
}

fn wheels(v: theme.View, car: shared.vehicle.Vehicle, x: f32, y: f32, h: f32) void {
    var worst: f32 = 0;

    for (0..car.wheelCount()) |w| worst = @max(worst, car.flat[w]);

    if (worst <= 0) return;

    const bike = car.twoWheeled();
    const width = if (bike) h * 0.7 else h;

    theme.round(.{ .x = x, .y = y, .width = width, .height = h }, v.sp(12), theme.fade(kit.navy, 0.74));

    if (!bike) theme.round(.{ .x = x + width * 0.37, .y = y + h * 0.2, .width = width * 0.26, .height = h * 0.6 }, v.sp(6), theme.fade(kit.muted, 0.22));

    for (0..car.wheelCount()) |w| {
        const left = car.flat[w];
        const cx = x + width * (if (bike) @as(f32, 0.5) else if (w % 2 == 0) @as(f32, 0.22) else 0.78);
        const cy = y + h * (if (bike) (if (w == 0) @as(f32, 0.27) else 0.73) else if (w < 2) @as(f32, 0.29) else 0.71);
        const r = h * 0.15;

        if (left <= 0) {
            rl.DrawRing(.{ .x = cx, .y = cy }, r * 0.55, r, 0, 360, 20, theme.fade(kit.muted, 0.45));

            continue;
        }

        rl.DrawRing(.{ .x = cx, .y = cy }, r * 0.55, r * 1.12, 0, 360, 24, theme.fade(kit.red, 0.35));
        rl.DrawRing(.{ .x = cx, .y = cy }, r * 0.55, r * 1.12, -90, -90 + 360 * (1 - left / shared.vehicle.flat_time), 24, kit.red);
    }
}

fn rack(v: theme.View, icons: *const icons_mod.Icons, bike: bool) void {
    cell_count = 0;
    cells = @splat(.{ .x = 0, .y = 0, .width = 0, .height = 0 });
    gun_on = false;
    gun_chevrons = false;
    pack_rect = .{ .x = 0, .y = 0, .width = 0, .height = 0 };

    const me = brawl.fighter(race.player_slot);
    var buf: [48]u8 = undefined;
    const touching = touch.shown;
    const strip = touch.rack(v, bike);
    const size = if (touching) strip.height else v.sp(68);
    const gap = if (touching) (strip.width - size * 4) / 3 else v.sp(6);
    const right = v.w - v.sp(32);
    const bottom = if (touching) strip.y + size else v.h - 98 * @min(v.h / 900, v.w / 1500);
    const order = [_]rules.Category{ .blunt, .blade, .guns, .fists };

    if (touching) pack_rect = touch.racePack(v, strip);

    for (order, 0..) |c, i| {
        if (!bike and c != .guns) continue;

        const fi: f32 = @floatFromInt(i);
        const r: rl.Rectangle = if (!bike)
            if (touching) .{ .x = strip.x + strip.width - size * 2.2, .y = strip.y, .width = size * 2.2, .height = size } else .{ .x = right - size * 2, .y = bottom - size, .width = size * 2, .height = size }
        else if (touching)
            .{ .x = strip.x + (size + gap) * fi, .y = strip.y, .width = size, .height = size }
        else switch (c) {
            .blunt => .{ .x = right - size * 2 - gap, .y = bottom - size * 2 - gap, .width = size, .height = size },
            .blade => .{ .x = right - size * 3 - gap * 2, .y = bottom - size * 1.5 - gap * 0.5, .width = size, .height = size },
            .guns => .{ .x = right - size, .y = bottom - size * 1.5 - gap * 0.5, .width = size, .height = size },
            .fists => .{ .x = right - size * 2 - gap, .y = bottom - size, .width = size, .height = size },
        };
        const on = rules.categoryOf(me.tool) == c;
        const tool = me.slot(c);
        const aimed = c == .guns and (!bike or on) and (touching or (!rl.IsCursorHidden() and rl.CheckCollisionPointRec(rl.GetMousePosition(), r)));

        const showing_ammo = c == .guns and on and me.tool.gun();
        const head: f32 = if (showing_ammo and !touching) gunHeadHeight(v) else 0;
        const slab: rl.Rectangle = .{ .x = r.x, .y = r.y - head, .width = r.width, .height = r.height + head };

        theme.round(slab, v.sp(10), theme.fade(kit.navy, if (on) 0.92 else 0.58));

        if (on) rl.DrawRectangleRoundedLinesEx(slab, 0.24 * r.height / @min(slab.width, slab.height), 6, v.sp(3), if (aimed and !touching) kit.cream else kit.yellow);

        if (head > 0) gunHead(v, me, r, head);

        if (tool) |t| {
            if (t.gun()) {
                var art = r;
                if (showing_ammo and touching) art.height *= 0.68;
                picture(icons, t, art, 1);
            } else icon(t, if (touching) r else theme.grow(r, -v.sp(4)), theme.fade(if (on) kit.cream else kit.muted, if (on) 1 else 0.74));
        }

        if (showing_ammo and touching) {
            const reloading = me.reload > 0;
            const count: [:0]const u8 = if (reloading) "Reloading" else ammo(&buf, me);
            const tint = if (reloading or lowMag(me)) theme.sun else if (me.rounds() == 0) kit.red else kit.cream;
            const font = if (reloading) theme.body else theme.heavy;
            const size_px = fitted(font, count, v.fs(15), r.width - v.sp(10));

            theme.center(font, count, r.x + r.width / 2, r.y + r.height * 0.76, size_px, theme.fade(tint, startlights.hud_alpha));

            if (reloading) {
                const done = shared.math.clamp01(1 - me.reload / rules.gunSpec(me.tool).reload);
                theme.round(.{ .x = r.x + v.sp(6), .y = r.y + r.height - v.sp(5), .width = (r.width - v.sp(12)) * done, .height = v.sp(2) }, v.sp(1), theme.fade(theme.sun, startlights.hud_alpha));
            }
        }

        const key = std.fmt.bufPrintSentinel(&buf, "{d}", .{@backingInt(c) + 1}, 0) catch "";

        if (!v.touch or !touching) theme.writeRight(theme.body, key, r.x + r.width - v.sp(6), r.y + r.height - v.sp(11), v.fs(15), theme.fade(kit.muted, if (on) 0.95 else 0.6));

        const owned: u32 = if (c == .guns) me.guns() else blk: {
            var n: u32 = 0;

            for (rules.members(c)) |t| n += @intFromBool(me.has(t));

            break :blk n;
        };

        if (c == .guns and owned > 1 and !touching) {
            const at = std.fmt.bufPrintSentinel(&buf, "{d}/{d}", .{ gunPlace(me, tool.?), owned }, 0) catch "";

            theme.write(theme.body, at, r.x + v.sp(6), r.y + v.sp(11), v.fs(14), if (aimed and !touching) kit.cream else theme.fade(kit.muted, 0.9));
        } else if (c != .guns and owned > 1) {
            for (0..owned) |n| rl.DrawCircleV(.{ .x = r.x + v.sp(9) + v.sp(9) * @as(f32, @floatFromInt(n)), .y = r.y + v.sp(9) }, v.sp(2.5), theme.fade(kit.muted, 0.8));
        }

        cells[@backingInt(c)] = r;
        cell_count = rules.category_count;

        if (c == .guns) {
            const free = r.x - strip.x;
            const tall = @max(r.height, 9 * touch.pxPerMm());
            gun_on = true;
            gun_rect = r;
            gun_chevrons = touching and !bike and owned > 1 and free > 0;
            gun_zones = slotzones.zones(zoneBox(r), if (gun_chevrons) free else 0, tall);

            if (gun_chevrons) {
                for ([_]slotzones.Box{ gun_zones.prev, gun_zones.next }, 0..) |z, k| {
                    const plate: rl.Rectangle = .{ .x = z.x + v.sp(3), .y = r.y, .width = z.w - v.sp(6), .height = r.height };

                    theme.round(plate, v.sp(10), theme.fade(kit.navy, 0.8));
                    chevron(plate, k == 0, v, theme.fade(kit.muted, 0.9));
                }
            }
        }
    }

    if (pack_rect.width > 0) touch.drawPack(pack_rect, startlights.hud_alpha);
}

fn gunPlace(me: rules.Fighter, tool: rules.Tool) u32 {
    var n: u32 = 0;

    for (rules.gun_list) |t| {
        n += @intFromBool(me.has(t));

        if (t == tool) break;
    }

    return n;
}

fn countdown(g: *const Game, v: theme.View) void {
    const slot = race.player_slot;

    if (g.race.phase != .running or !g.vehicles[slot].rush.wrecked() or g.vehicles[slot].smash.on()) return;

    const left = g.race.racers[slot].out;

    if (left <= 0) return;

    var buf: [24]u8 = undefined;
    const text = std.fmt.bufPrintSentinel(&buf, "BACK IN {d}", .{@as(u32, @intFromFloat(@ceil(left)))}, 0) catch return;

    theme.center(theme.heavy, text, v.cx(), v.h * 0.66, v.fs(44), kit.cream);
}

fn choke(g: *const Game, v: theme.View) void {
    const slot = race.player_slot;
    const me = brawl.fighter(slot);
    const held = me.held_by != rules.none;

    if (!held and !brawl.field.holding(slot)) return;

    const holder: usize = if (held) me.held_by else slot;
    const victim: usize = if (held) slot else me.target;
    const press = shared.math.clamp01(brawl.fighter(holder).timer / rules.grab_time);
    const view = g.view();
    const other = g.vehicles[victim];
    const at = other.prev.lerp(other.pos, g.accumulator / shared.movement.dt).add(rules.riderAt(other).sub(other.pos)).add(.{ .y = 0.75 });

    if (at.sub(view.eye).dot(view.forward) < 0.4) return;

    const p = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, render.camera(g, view));
    const w = v.sp(190);
    const h = v.sp(16);
    const x = std.math.clamp(p.x - w / 2, v.sp(16), v.w - w - v.sp(16));
    const y = std.math.clamp(p.y - h, v.sp(90), v.h - v.sp(160));
    const pulse = 0.8 + 0.2 * @sin(g.time * (8 + press * 14));

    theme.center(theme.heavy, if (held) "CHOKED" else "CHOKE", x + w / 2, y - v.sp(16), v.fs(24), theme.fade(kit.red, pulse));
    health(v, x, y, w, h, press, kit.red);

    if (!held) return;

    var tap_buf: [64]u8 = undefined;
    const grab = binds.bare(.bike_grab, theme.pad_live);
    const hit = binds.bare(.bike_hit_left, theme.pad_live);
    const tap: [:0]const u8 = if (touch.shown or hit.len + grab.len == 0) "TAP ATTACK TO BREAK FREE" else std.fmt.bufPrintSentinel(&tap_buf, "MASH {s}{s}{s} TO BREAK FREE", .{ hit, if (hit.len > 0 and grab.len > 0) " OR " else "", grab }, 0) catch "";

    theme.center(theme.heavy, tap, v.cx(), v.h * 0.68, v.fs(30), theme.fade(kit.cream, pulse));
    health(v, v.cx() - v.sp(170), v.h * 0.68 + v.sp(26), v.sp(340), v.sp(18), shared.math.clamp01(me.escape), kit.yellow);
}

fn reticle(v: theme.View, at: rl.Vector2) void {
    const u = @min(v.h / 900, v.w / 1500);
    const col = if (brawl.dealt > 0) ui.red else settings.crosshairColor();

    hud.hipMark(at.x, at.y, u, 6 * u * settings.crosshair_size, col);
}

fn target(g: *const Game, v: theme.View) void {
    const slot = race.player_slot;
    const me = brawl.fighter(slot);
    var pick: u8 = if (me.lock != rules.none) me.lock else me.target;

    if (pick == rules.none or pick >= rules.slots) {
        var best: f32 = 6;

        for (g.vehicles[0..race.racer_count], 0..) |other, i| {
            if (i == slot or g.race.crashed(i)) continue;

            const d = other.pos.distance(g.vehicles[slot].pos);

            if (d < best) {
                best = d;
                pick = @intCast(i);
            }
        }
    }

    if (pick == rules.none or pick >= rules.slots) return;

    const f = brawl.fighter(pick);
    var buf: [48]u8 = undefined;
    var sign_buf: [shared.net.name_len]u8 = undefined;
    const callsign = if (raceonline.active) raceonline.localName(pick) else shared.net.callsigns[pick % shared.net.callsigns.len];
    const sign = std.ascii.upperString(&sign_buf, callsign);
    const laps = if (raceonline.active) raceonline.lapsDown(pick) else g.race.lapsDown(slot, pick);
    const name = if (laps > 0)
        std.fmt.bufPrintSentinel(&buf, "{s}   {d} LAP{s} DOWN", .{ sign, laps, if (laps == 1) "" else "S" }, 0) catch "RIVAL"
    else
        std.fmt.bufPrintSentinel(&buf, "{s}", .{sign}, 0) catch "RIVAL";
    const tool = rules.spec(f.tool).name;
    const size = v.fs(22);
    const between = v.sp(16);
    const name_w = theme.measure(theme.heavy, name, size);
    const tool_w = theme.measure(theme.heavy, tool, size);
    const w = @max(v.sp(300), name_w + tool_w + between + v.sp(40));
    const head = v.up(size * 1.2);
    const bar_h = v.sp(11);
    const height = v.sp(8) + head + v.sp(4) + bar_h * 2 + v.sp(6) + v.sp(12);
    const x = @round(v.cx() - w / 2);
    const y = @max(v.top + v.up(v.fs(26) * 1.9), nitroview.gauge_bottom, bendsign.bottom) + v.sp(12);
    const mid = y + v.sp(8) + head / 2;
    const start = @round(v.cx() - (name_w + between + tool_w) / 2);
    const k = f.health / rules.max_health;

    theme.round(.{ .x = x, .y = y, .width = w, .height = height }, v.sp(12), theme.fade(kit.navy, 0.74));
    theme.write(theme.heavy, name, start, mid, size, kit.cream);
    theme.write(theme.heavy, tool, start + name_w + between, mid, size, kit.yellow);
    const first = mid + head / 2 + v.sp(4);
    const label = v.up(theme.measure(theme.body, "RIDER", v.fs(15))) + v.sp(10);
    const second = first + bar_h + v.sp(6);

    theme.write(theme.body, "RIDER", x + v.sp(16), first + bar_h / 2, v.fs(15), kit.muted);
    health(v, x + v.sp(16) + label, first, w - v.sp(32) - label, bar_h, k, if (k > 0.25) theme.coral else theme.sun);
    theme.write(theme.body, if (g.vehicles[pick].twoWheeled()) "BIKE" else "CAR", x + v.sp(16), second + bar_h / 2, v.fs(15), kit.muted);
    health(v, x + v.sp(16) + label, second, w - v.sp(32) - label, bar_h, f.hull, if (f.hull > 0.25) theme.sun else theme.coral);
}

fn pops(g: *const Game, v: theme.View) void {
    const view = g.view();
    const cam = render.camera(g, view);
    var buf: [8]u8 = undefined;

    for (brawl.pops) |p| {
        if (p.life <= 0) continue;

        if (p.pos.sub(view.eye).dot(view.forward) < 0.3) continue;

        const at = rl.GetWorldToScreen(.{ .x = p.pos.x, .y = p.pos.y, .z = p.pos.z }, cam);
        const str = std.fmt.bufPrintSentinel(&buf, "{d}", .{p.value}, 0) catch continue;
        const size = v.fs(if (p.player) 30 else 20);
        const color = if (p.player) kit.yellow else kit.cream;

        theme.center(theme.heavy, str, at.x, at.y, size, theme.fade(color, @min(1, p.life * 2)));
    }
}

fn banner(v: theme.View) void {
    if (brawl.banner <= 0) return;

    var buf: [32]u8 = undefined;
    const me_out = brawl.fighter(race.player_slot).out;
    const text: [:0]const u8 = switch (brawl.banner_kind) {
        .disarm => std.fmt.bufPrintSentinel(&buf, "TOOK THE {s}", .{rules.spec(brawl.banner_tool).name}, 0) catch "TOOK IT",
        .pickup => std.fmt.bufPrintSentinel(&buf, "PICKED UP {s}", .{rules.spec(brawl.banner_tool).name}, 0) catch "PICKED UP",
        else => if (me_out) "KNOCKED OFF" else "TAKEDOWN",
    };
    const a = @min(1, brawl.banner * 2);

    const size = v.fs(44);
    const w = theme.measure(theme.heavy, text, size) + v.sp(48);
    const h = v.up(size * 1.2) + v.sp(8);
    const y = @max(v.h * 0.3, bendsign.bottom + h / 2);

    theme.round(.{ .x = @round(v.cx() - w / 2), .y = @round(y - h / 2), .width = w, .height = h }, v.sp(12), theme.fade(kit.navy, 0.72 * a));
    theme.center(theme.heavy, text, v.cx(), y, size, theme.fade(if (me_out) kit.red else kit.yellow, a));
}
