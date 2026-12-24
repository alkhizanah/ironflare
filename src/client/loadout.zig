const std = @import("std");
const rl = @import("raylib");
const slotzones = @import("slotzones.zig");
const rlgl = @import("rlgl");
const shared = @import("shared");
const ui = @import("ui.zig");
const theme = @import("theme.zig");
const menu = @import("menu.zig");
const audio = @import("audio.zig");
const icons_mod = @import("icons.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const game_mod = @import("game.zig");

const weapons = shared.weapons;
const Class = weapons.Class;
const Game = game_mod.Game;
const Held = game_mod.Held;
const v2 = ui.v2;
const at = frame.at;
const fade = theme.fade;
const mix = theme.mix;

const Group = struct {
    name: [:0]const u8,
    classes: []const Class,
    scifi: bool = false,

    fn holds(group: Group, gun: usize) bool {
        if (group.scifi) return weapons.scifi(gun);

        return std.mem.indexOfScalar(Class, group.classes, weapons.specs[gun].class) != null;
    }
};

const groups = [_]Group{
    .{ .name = "All", .classes = &.{ .pistol, .smg, .rifle, .dmr, .sniper, .shotgun, .lmg, .launcher, .special } },
    .{ .name = "Sci-fi", .classes = &.{}, .scifi = true },
    .{ .name = "Pistols", .classes = &.{.pistol} },
    .{ .name = "SMGs", .classes = &.{.smg} },
    .{ .name = "Rifles", .classes = &.{.rifle} },
    .{ .name = "Marksman", .classes = &.{.dmr} },
    .{ .name = "Snipers", .classes = &.{.sniper} },
    .{ .name = "Shotguns", .classes = &.{.shotgun} },
    .{ .name = "MGs", .classes = &.{.lmg} },
    .{ .name = "Heavy", .classes = &.{ .launcher, .special } },
    .{ .name = "Knives", .classes = &.{.melee} },
};

pub var embedded = false;

const max_cards = 64;
const slot_count = game_mod.knife_slot + 1;
const card_face = mix(kit.navy, kit.cream, 0.045);
const card_edge = mix(kit.navy, kit.line, 0.85);

const List = struct {
    items: [max_cards]u8 = undefined,
    len: usize = 0,
};

fn classTab(gun: u8) usize {
    for (groups[1..], 1..) |group, i| {
        if (!group.scifi and group.holds(gun)) return i;
    }

    return 0;
}

fn listFor(tab: usize) List {
    var out: List = .{};

    if (game_mod.lockedWeapon()) |gun| {
        out.items[0] = gun;
        out.len = 1;

        return out;
    }

    for (0..weapons.specs.len) |i| {
        if (out.len == max_cards) break;
        if (!groups[tab].holds(i)) continue;

        out.items[out.len] = @intCast(i);
        out.len += 1;
    }

    return out;
}

fn isMelee(w: u8) bool {
    return weapons.specs[w].class == .melee;
}

pub const Loadout = struct {
    open: bool = false,
    t: f32 = 0,
    tab: usize = 2,
    sel: usize = 0,
    slot: u8 = 0,
    slide: f32 = 2,
    glow: [max_cards]f32 = @splat(0),
    slot_glow: [slot_count]f32 = @splat(0),
    flash: f32 = 0,
    flash_slot: u8 = 0,
    from_game: bool = false,
    hold: f32 = 0,
    hold_x: i32 = 0,
    hold_y: i32 = 0,
    mouse_last: rl.Vector2 = .{},
    stick_ready: bool = false,
    hot_last: ?usize = null,
    spin: f32 = 0,

    pub fn show(l: *Loadout, g: *const Game, from_game: bool) void {
        l.open = true;
        l.from_game = from_game;
        l.stick_ready = false;
        l.slot = g.arsenal.active;
        l.focusHeld(g);
        l.restrict();
        audio.ui(.click);
    }

    pub fn focusSlot(l: *Loadout, g: *const Game, slot: u8) void {
        l.slot = slot;
        l.focusHeld(g);
    }

    pub fn close(l: *Loadout) void {
        l.open = false;
        audio.ui(.back);
    }

    fn restrict(l: *Loadout) void {
        const gun = game_mod.lockedWeapon() orelse return;

        l.tab = classTab(gun);
        l.sel = 0;
        l.slot = game_mod.lockedSlot() orelse 0;
    }

    fn focusHeld(l: *Loadout, g: *const Game) void {
        const held = heldIn(g, l.slot) orelse return;

        for (groups, 0..) |_, tab| {
            const list = listFor(tab);

            for (list.items[0..list.len], 0..) |w, i| {
                if (w != held.weapon) continue;

                l.tab = tab;
                l.sel = i;

                return;
            }
        }
    }

    pub fn wantsOpen(l: *const Loadout, paused: bool, pad: ?c_int) bool {
        _ = l;

        if (rl.IsKeyPressed(rl.KEY_L)) return true;

        if (pad) |id| {
            if (paused and rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) return true;
        }

        if (paused and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) return rl.CheckCollisionPointRec(rl.GetMousePosition(), buttonRect());

        return false;
    }

    pub fn update(l: *Loadout, dt: f32, pad: ?c_int, g: *Game) void {
        l.t = std.math.clamp(l.t + (if (l.open) dt else -dt) * 6, 0, 1);
        l.restrict();
        l.slide += (@as(f32, @floatFromInt(l.tab)) - l.slide) * @min(1, dt * 14);
        l.flash = @max(0, l.flash - dt * 1.6);
        l.spin *= @exp(-dt * 10);

        const list = listFor(l.tab);

        l.sel = @min(l.sel, if (list.len == 0) 0 else list.len - 1);

        for (0..max_cards) |i| {
            const want: f32 = if (i < list.len and i == l.sel) 1 else 0;

            l.glow[i] += (want - l.glow[i]) * @min(1, dt * 16);
        }

        for (0..slot_count) |i| {
            const want: f32 = if (i == l.slot) 1 else 0;

            l.slot_glow[i] += (want - l.slot_glow[i]) * @min(1, dt * 16);
        }

        if (!l.open) return;

        const back = rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACKSPACE) or rl.IsKeyPressed(rl.KEY_L) or rl.IsKeyPressed(rl.KEY_BACK) or (if (pad) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_LEFT) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT) else false);

        if (back) {
            l.close();

            return;
        }

        var tab_dir: i32 = 0;
        var slot_dir: i32 = 0;
        var x: i32 = 0;
        var y: i32 = 0;
        var equip_now = rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE);

        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_PAGE_DOWN)) tab_dir = 1;
        if (rl.IsKeyPressed(rl.KEY_Q) or rl.IsKeyPressed(rl.KEY_PAGE_UP)) tab_dir = -1;
        if (rl.IsKeyDown(rl.KEY_RIGHT) or rl.IsKeyDown(rl.KEY_D)) x = 1;
        if (rl.IsKeyDown(rl.KEY_LEFT) or rl.IsKeyDown(rl.KEY_A)) x = -1;
        if (rl.IsKeyDown(rl.KEY_DOWN) or rl.IsKeyDown(rl.KEY_S)) y = 1;
        if (rl.IsKeyDown(rl.KEY_UP) or rl.IsKeyDown(rl.KEY_W)) y = -1;

        for (0..slotLimit()) |k| {
            if (rl.IsKeyPressed(rl.KEY_ONE + @as(c_int, @intCast(k)))) l.pickSlot(g, @intCast(k));
        }

        if (pad) |id| {
            const sx = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const sy = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (@abs(sx) < 0.3 and @abs(sy) < 0.3) l.stick_ready = true;

            const live = l.stick_ready;

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) tab_dir = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) tab_dir = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_2)) slot_dir = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_2)) slot_dir = -1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) equip_now = true;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (live and sx > 0.55)) x = 1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (live and sx < -0.55)) x = -1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (live and sy > 0.55)) y = 1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (live and sy < -0.55)) y = -1;
        }

        if (game_mod.lockedWeapon() != null) {
            tab_dir = 0;
            slot_dir = 0;
            y = 0;
        }

        if (tab_dir != 0) l.setTab(@intCast(@mod(@as(i32, @intCast(l.tab)) + tab_dir, @as(i32, groups.len))));

        if (slot_dir != 0) l.pickSlot(g, @intCast(@mod(@as(i32, l.slot) + slot_dir, @as(i32, slot_count))));

        if (l.repeat(x, y, dt)) {
            if (y != 0) {
                l.setTab(@intCast(@mod(@as(i32, @intCast(l.tab)) + y, @as(i32, groups.len))));
            } else if (list.len > 0) {
                l.step(x, list.len);
            }
        }

        if (equip_now and list.len > 0) l.equip(g, list.items[l.sel]);

        l.mouse(g, list);
    }

    fn repeat(l: *Loadout, x: i32, y: i32, dt: f32) bool {
        if (x == 0 and y == 0) {
            l.hold_x = 0;
            l.hold_y = 0;
            l.hold = 0;

            return false;
        }

        if (x != l.hold_x or y != l.hold_y) {
            l.hold_x = x;
            l.hold_y = y;
            l.hold = 0.32;

            return true;
        }

        l.hold -= dt;

        if (l.hold > 0) return false;

        l.hold = 0.1;

        return true;
    }

    fn step(l: *Loadout, dir: i32, n: usize) void {
        const len: i32 = @intCast(n);

        l.sel = @intCast(@mod(@as(i32, @intCast(l.sel)) + dir, len));
        l.spin = @as(f32, @floatFromInt(dir));
        audio.ui(.hover);
    }

    fn setTab(l: *Loadout, tab: usize) void {
        l.tab = tab;
        l.sel = 0;
        audio.ui(.hover);
    }

    fn pickSlot(l: *Loadout, g: *const Game, slot: u8) void {
        if (slot == l.slot) return;

        l.slot = slot;
        l.focusHeld(g);
        audio.ui(.hover);
    }

    fn mouse(l: *Loadout, g: *Game, list: List) void {
        const mp = rl.GetMousePosition();
        const moved = mp.x != l.mouse_last.x or mp.y != l.mouse_last.y;
        const click = rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT);
        const lay = layout();

        l.mouse_last = mp;

        const wheel = rl.GetMouseWheelMove();

        if (wheel != 0 and list.len > 0) l.step(if (wheel > 0) -1 else 1, list.len);

        var hot: ?usize = null;
        const car = carousel(lay);

        if (list.len > 0 and click) {
            if (rl.CheckCollisionPointRec(mp, car.left) or rl.CheckCollisionPointRec(mp, reach(lay, car.arrow_l))) {
                l.step(-1, list.len);

                return;
            }

            if (rl.CheckCollisionPointRec(mp, car.right) or rl.CheckCollisionPointRec(mp, reach(lay, car.arrow_r))) {
                l.step(1, list.len);

                return;
            }

            if (rl.CheckCollisionPointRec(mp, car.equip) or rl.CheckCollisionPointRec(mp, car.center)) {
                l.equip(g, list.items[l.sel]);

                return;
            }
        }

        if (rl.CheckCollisionPointRec(mp, car.equip)) hot = l.sel;

        if (hot != null and hot != l.hot_last and moved) audio.ui(.hover);

        l.hot_last = hot;

        if (!click) return;

        for (tabRects(lay), 0..) |r, i| {
            if (game_mod.lockedWeapon() != null) break;

            const tall: rl.Rectangle = .{ .x = r.x, .y = r.y - 6 * lay.s, .width = r.width, .height = r.height + 14 * lay.s };

            if (rl.CheckCollisionPointRec(mp, tall)) {
                l.setTab(i);

                return;
            }
        }

        for (0..slotLimit()) |i| {
            if (rl.CheckCollisionPointRec(mp, slotRect(lay, i))) {
                l.pickSlot(g, slotOf(i));

                return;
            }
        }

        if (!embedded and (rl.CheckCollisionPointRec(mp, reach(lay, lay.done)) or rl.CheckCollisionPointRec(mp, reach(lay, lay.back)))) l.close();
    }

    pub fn equip(l: *Loadout, g: *Game, w: u8) void {
        const a = &g.arsenal;
        const held = Held.fresh(game_mod.lockedWeapon() orelse w, .common);
        var slot = game_mod.lockedSlot() orelse l.slot;

        if (isMelee(held.weapon)) {
            slot = game_mod.knife_slot;
        } else if (slot == game_mod.knife_slot) {
            slot = if (a.active < game_mod.knife_slot) a.active else blk: {
                for (a.slots, 0..) |s, k| {
                    if (s == null) break :blk @intCast(k);
                }

                break :blk 0;
            };
        }

        if (slot != game_mod.knife_slot) {
            slotzones.placeGun(game_mod.Held, &a.slots, slot, held);
        } else {
            a.blade = held;
        }

        if (a.active != slot) a.previous = a.active;

        a.active = slot;
        a.reloading = 0;
        a.cooldown = 0;
        a.swing = 0;
        a.spin = 0;
        a.burst_left = 0;
        a.switching = 0.32;
        a.shown = 2.5;
        l.slot = slot;
        l.flash = 1;
        l.flash_slot = slot;
        audio.ui(.click);
    }

    pub fn drawButton(l: *const Loadout, pad: bool, hidden: f32) void {
        if (l.t > 0.99 or hidden > 0.99) return;

        menu.pauseButton(0, .blaster, "LOADOUT", if (pad) "LB" else "L", 1 - (1 - l.t) * (1 - hidden));
    }

    // The lobby only needs the current carousel and equipped slots. Gameplay
    // prepares the full set during loading so picking up a gun never blocks.
    pub fn prepareMenu(l: *const Loadout, g: *const Game, comptime prepare: fn (u8) void) void {
        const list = listFor(l.tab);
        const n = list.len;
        if (n > 0) prepare(list.items[l.sel]);
        if (n > 1) {
            prepare(list.items[(l.sel + n - 1) % n]);
            prepare(list.items[(l.sel + 1) % n]);
        }
        for (0..slotLimit()) |i| {
            if (heldIn(g, @intCast(i))) |held| prepare(held.weapon);
        }
    }

    pub fn draw(l: *const Loadout, icons: *const icons_mod.Icons, g: *const Game, pad: bool) void {
        if (l.t <= 0.001) return;

        const e = ease(l.t);
        const lay = layout();
        const list = listFor(l.tab);

        if (list.len > 0) l.renderGun(icons, list.items[l.sel]);

        if (!embedded) {
            const v = theme.screenView();

            kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, e);
        }

        rlgl.rlPushMatrix();
        defer rlgl.rlPopMatrix();

        rlgl.rlTranslatef(0, (1 - e) * 24 * lay.s, 0);

        if (!embedded) {
            frame.page(frame.chrome(), e);
            header(lay, e);
        }

        drawTabs(l.tab, lay, e);

        if (list.len > 0) {
            l.drawCarousel(icons, lay, list, e, heldIn(g, l.slot));
            drawCount(lay, l.sel, list.len, e);
        }

        l.drawSlots(icons, g, lay, e);

        if (!embedded) footer(lay, e, pad);
    }

    fn renderGun(l: *const Loadout, icons: *const icons_mod.Icons, w: u8) void {
        const col = ui.rarity[0];
        const t: f32 = @floatCast(rl.GetTime());
        const yaw = 0.42 + @sin(t * 0.7) * 0.32 + l.spin * 0.6;
        const rim = [3]f32{ @as(f32, @floatFromInt(col.r)) / 255, @as(f32, @floatFromInt(col.g)) / 255, @as(f32, @floatFromInt(col.b)) / 255 };

        icons.renderLive(w, yaw, rim);
    }

    fn drawCarousel(l: *const Loadout, icons: *const icons_mod.Icons, lay: Layout, list: List, e: f32, equipped: ?Held) void {
        const s = lay.s;
        const car = carousel(lay);
        const n = list.len;
        const wpn = list.items[l.sel];
        const oct = car.center;
        const cx = oct.x + oct.width / 2;
        const cy = oct.y + oct.height / 2;

        showcase(oct, s, e);

        if (n > 1) {
            neighbour(icons, car.left, car.radius, s, list.items[(l.sel + n - 1) % n], e);
            neighbour(icons, car.right, car.radius, s, list.items[(l.sel + 1) % n], e);
            frame.arrow(car.arrow_l.x + car.arrow_l.width / 2, car.arrow_l.y + car.arrow_l.height / 2, s * arrow_scale, false, kit.hovering(car.arrow_l), e);
            frame.arrow(car.arrow_r.x + car.arrow_r.width / 2, car.arrow_r.y + car.arrow_r.height / 2, s * arrow_scale, true, kit.hovering(car.arrow_r), e);
        }

        const t: f32 = @floatCast(rl.GetTime());
        const iw = @min(oct.width * 0.98, oct.height * 2);
        const bob = @sin(t * 1.6) * 4 * s;

        picture(icons.live.texture, cx, cy + bob, iw, e);

        var name_buf: [64:0]u8 = @splat(0);
        const name = std.fmt.bufPrintSentinel(&name_buf, "{s}", .{weapons.specs[wpn].name}, 0) catch "";

        gunName(name, cx, oct.y - name_band * s / 2, lay.stage.width - 200 * s, s, e);
        drawStats(lay, weapons.specs[wpn], e);

        const on = equipped != null and equipped.?.weapon == wpn;
        const hover = kit.hovering(car.equip);

        if (on) {
            frame.button(car.equip, s, "Active", .{ .icon = .check, .edge = kit.yellow, .face = mix(kit.navy, kit.yellow, 0.08), .cap = 21, .hover = hover }, e);
        } else {
            frame.button(car.equip, s, "Equip", .{ .edge = kit.yellow, .face = kit.yellow, .ink = kit.navy, .cap = 21, .hover = hover }, e);
        }
    }

    fn drawSlots(l: *const Loadout, icons: *const icons_mod.Icons, g: *const Game, lay: Layout, e: f32) void {
        const s = lay.s;

        frame.text(theme.body, "Slots", lay.slots.x + 2 * s, lay.label_y, 15 * s, lay.slots.width, fade(kit.muted, e));

        for (0..slotLimit()) |row| {
            const i = slotOf(row);
            const r = slotRect(lay, row);
            const gl = l.slot_glow[i];
            const held = heldIn(g, i);
            var buf: [8]u8 = undefined;
            const key = std.fmt.bufPrintSentinel(&buf, "{d}", .{i + 1}, 0) catch "";
            const pop = if (l.flash > 0 and l.flash_slot == i) l.flash else 0;
            const box = theme.grow(r, pop * 5 * s);
            const cx = box.x + box.width / 2;
            const hover: f32 = if (kit.hovering(r)) 0.05 else 0;

            frame.framed(box, 9 * s, 1.5 * s, fade(card_edge, e), fade(mix(card_face, kit.cream, hover), e));

            if (gl > 0.01) frame.framed(box, 9 * s, 3 * s, fade(kit.yellow, gl * e), fade(mix(kit.navy, kit.yellow, 0.08), gl * e));
            if (pop > 0) frame.cut(box, 9 * s, fade(kit.cream, pop * 0.3 * e));

            frame.text(theme.bold, key, box.x + 15 * s, box.y + 20 * s, 17 * s, 40 * s, fade(kit.cream, e));

            if (i == game_mod.knife_slot) {
                const w = frame.width(theme.body, "Melee", 12 * s);

                frame.text(theme.body, "Melee", box.x + box.width - 12 * s - w, box.y + 18 * s, 12 * s, w + s, fade(kit.muted, e));
            }

            const hd = held orelse {
                frame.centred(theme.body, "Empty", cx, box.y + box.height / 2, 16 * s, box.width, fade(kit.muted, e));

                continue;
            };
            const name_y = box.y + box.height - 17 * s;
            const room = name_y - 10 * s - box.y;
            const iw = @min(box.width * 0.66, room * 2.1);

            picture(icons.tex[hd.weapon].texture, cx, box.y + 4 * s + room / 2, iw, (0.82 + gl * 0.18) * e);

            var name_z: [48]u8 = undefined;
            const text = std.fmt.bufPrintSentinel(&name_z, "{s}", .{weapons.specs[hd.weapon].name}, 0) catch "";

            frame.centred(theme.bold, text, cx, name_y, 15 * s, box.width - 16 * s, fade(kit.cream, e));
        }
    }
};

fn slotLimit() usize {
    return if (game_mod.lockedWeapon() != null) 1 else slot_count;
}

fn slotOf(row: usize) u8 {
    return game_mod.lockedSlot() orelse @intCast(row);
}

fn heldIn(g: *const Game, slot: u8) ?Held {
    if (slot == game_mod.knife_slot) return g.arsenal.blade;

    return g.arsenal.slots[slot];
}

const Stat = struct {
    label: [:0]const u8,
    value: f32,
};

const Stats = struct {
    items: [4]Stat = undefined,
    len: usize = 0,
};

fn statsFor(s: weapons.Spec, rarity: u8) Stats {
    var out: Stats = .{};
    const dmg = s.damage * @as(f32, @floatFromInt(@max(s.pellets, 1))) * weapons.rarity_damage[rarity];
    const rate = 1 / @max(s.interval, 0.01);

    if (s.class == .melee) {
        out.items[0] = .{ .label = "DMG", .value = std.math.clamp(dmg / 120, 0.04, 1) };
        out.items[1] = .{ .label = "SPEED", .value = std.math.clamp(rate / 3, 0.04, 1) };
        out.items[2] = .{ .label = "REACH", .value = std.math.clamp(s.range / 4, 0.04, 1) };
        out.len = 3;

        return out;
    }

    out.items[0] = .{ .label = "DMG", .value = std.math.clamp(@sqrt(dmg / 160), 0.06, 1) };
    out.items[1] = .{ .label = "RATE", .value = std.math.clamp(@sqrt(rate / 20), 0.06, 1) };
    out.items[2] = .{ .label = "ACC", .value = std.math.clamp(1 - s.spread / 0.11, 0.06, 1) };
    out.items[3] = .{ .label = "MAG", .value = std.math.clamp(@sqrt(@as(f32, @floatFromInt(s.mag)) / 120), 0.06, 1) };
    out.len = 4;

    return out;
}

fn header(lay: Layout, e: f32) void {
    const c = frame.chrome();

    frame.iconButton(lay.back, c.s, .back, kit.hovering(reach(lay, lay.back)), e);
    frame.heading(c, c.titleX(), "LOADOUT", "Build your weapon set", lay.card.width / 2, .{ .a = e, .dy = 0 });
}

fn drawOnlyTab(tab: usize, lay: Layout, e: f32) void {
    const s = lay.s;
    const r: rl.Rectangle = .{ .x = lay.tabs.x, .y = lay.tabs.y, .width = @round(210 * s), .height = lay.tabs.height };
    const cy = r.y + r.height / 2;
    const mark = markWidth(tab) * s;
    const word = frame.width(theme.bold, groups[tab].name, tab_cap * s);
    const x = r.x + (r.width - mark - word) / 2;

    frame.framed(r, 9 * s, 2.5 * s, fade(kit.yellow, e), fade(mix(kit.navy, kit.yellow, 0.1), e));
    frame.shape(&.{ at(r.x + 7 * s, r.y + r.height - 6 * s), at(r.x + r.width - 7 * s, r.y + r.height - 6 * s), at(r.x + r.width - 9 * s, r.y + r.height - s), at(r.x + 9 * s, r.y + r.height - s) }, fade(kit.yellow, e));
    classMark(tab, x + mark / 2 - 4 * s, cy, s, fade(kit.cream, e));
    frame.text(theme.bold, groups[tab].name, x + mark, cy, tab_cap * s, word + s, fade(kit.cream, e));
}

fn drawTabs(active: usize, lay: Layout, e: f32) void {
    if (game_mod.lockedWeapon()) |gun| return drawOnlyTab(classTab(gun), lay, e);

    const s = lay.s;
    const rects = tabRects(lay);
    const first = rects[1];
    const last = rects[groups.len - 1];
    const strip: rl.Rectangle = .{ .x = first.x, .y = first.y, .width = last.x + last.width - first.x, .height = first.height };

    frame.framed(rects[0], 9 * s, 1.5 * s, fade(card_edge, e), fade(card_face, e));
    frame.framed(strip, 9 * s, 1.5 * s, fade(card_edge, e), fade(card_face, e));

    for (rects, 0..) |r, i| {
        const on = i == active;
        const k = s * lay.tab_fit;
        const cy = r.y + r.height / 2;
        const color = fade(if (on or i == 0) kit.cream else mix(kit.cream, kit.muted, 0.35), e);

        if (on) {
            frame.framed(r, 9 * s, 2.5 * s, fade(kit.yellow, e), fade(mix(kit.navy, kit.yellow, 0.1), e));
            frame.shape(&.{ at(r.x + 7 * s, r.y + r.height - 6 * s), at(r.x + r.width - 7 * s, r.y + r.height - 6 * s), at(r.x + r.width - 9 * s, r.y + r.height - s), at(r.x + 9 * s, r.y + r.height - s) }, fade(kit.yellow, e));
        } else if (kit.hovering(r)) {
            frame.cut(r, 9 * s, fade(kit.cream, 0.07 * e));
        }

        const mark = markWidth(i) * k;
        const word = frame.width(theme.bold, groups[i].name, tab_cap * k);
        const x = r.x + (r.width - mark - word) / 2;

        if (mark > 0) classMark(i, x + mark / 2 - 4 * k, cy, k, color);

        frame.text(theme.bold, groups[i].name, x + mark, cy, tab_cap * k, word + s, color);
    }
}

fn markWidth(i: usize) f32 {
    if (i == 0) return 0;
    if (groups[i].scifi) return 28;

    return switch (groups[i].classes[0]) {
        .sniper, .melee => 30,
        else => 40,
    };
}

const Quad = [4][2]f32;

fn bar(x0: f32, y0: f32, x1: f32, y1: f32) Quad {
    return .{ .{ x0, y0 }, .{ x1, y0 }, .{ x1, y1 }, .{ x0, y1 } };
}

fn silhouette(class: Class) []const Quad {
    return switch (class) {
        .pistol => comptime &.{ bar(7, 2, 27, 7.5), .{ .{ 8, 7 }, .{ 15, 7 }, .{ 12, 15 }, .{ 6, 15 } }, bar(14, 7, 18, 9.5) },
        .smg => comptime &.{ bar(7, 3.5, 24, 9), bar(23, 4.5, 29, 6.5), bar(2, 4, 8, 6), bar(2, 4, 4, 10), .{ .{ 15, 8.5 }, .{ 19, 8.5 }, .{ 18.5, 15.5 }, .{ 14.5, 15.5 } }, .{ .{ 8, 8.5 }, .{ 12, 8.5 }, .{ 10.5, 14 }, .{ 7, 14 } } },
        .rifle => comptime &.{ .{ .{ 1, 5 }, .{ 9, 5 }, .{ 9, 8.5 }, .{ 1, 12 } }, bar(8, 4, 21, 9), bar(20, 4.8, 26, 8), bar(25, 5.4, 31, 6.8), .{ .{ 15, 8.5 }, .{ 19, 8.5 }, .{ 21.5, 14 }, .{ 17.5, 15 } }, .{ .{ 10, 8.5 }, .{ 13.5, 8.5 }, .{ 11.5, 13.5 }, .{ 8.5, 13.5 } }, bar(11, 2.5, 14, 4.5) },
        .dmr => comptime &.{ .{ .{ 0, 6 }, .{ 9, 5.5 }, .{ 9, 9 }, .{ 0, 11.5 } }, bar(8, 5.5, 20, 9.5), bar(19, 6.3, 25, 8.5), bar(24, 6.6, 32, 7.8), bar(10, 2, 20, 4), bar(12, 3.5, 13.5, 6), bar(17, 3.5, 18.5, 6), .{ .{ 14, 9 }, .{ 17.5, 9 }, .{ 18.5, 13 }, .{ 15, 13 } }, .{ .{ 9, 9 }, .{ 12, 9 }, .{ 10.5, 13.5 }, .{ 7.5, 13.5 } } },
        .shotgun => comptime &.{ .{ .{ 1, 7 }, .{ 11, 4.5 }, .{ 11, 9 }, .{ 1, 13 } }, bar(10, 4.5, 18, 9.5), bar(17, 4.8, 31, 6.8), bar(18, 7.6, 28, 8.8), bar(20, 7, 26, 10.5), .{ .{ 11, 9 }, .{ 14, 9 }, .{ 12.5, 12.5 }, .{ 10, 12.5 } } },
        .lmg => comptime &.{ bar(1, 5, 9, 10), bar(8, 3.5, 21, 9.5), bar(20, 5, 31, 7), bar(11, 1.5, 17, 3), bar(13, 9, 20, 15), .{ .{ 23.5, 6.5 }, .{ 25.5, 6.5 }, .{ 22.5, 14.5 }, .{ 20.8, 14.5 } }, .{ .{ 25.5, 6.5 }, .{ 27.5, 6.5 }, .{ 30.5, 14.5 }, .{ 28.8, 14.5 } } },
        else => comptime &.{ bar(4, 4, 26, 10.5), .{ .{ 26, 4 }, .{ 31, 2 }, .{ 31, 12.5 }, .{ 26, 10.5 } }, .{ .{ 1, 2.5 }, .{ 4, 4 }, .{ 4, 10.5 }, .{ 1, 12 } }, .{ .{ 11, 10 }, .{ 15, 10 }, .{ 14, 15.5 }, .{ 10, 15.5 } }, bar(18, 10, 21, 13), bar(15, 1, 20, 4.5) },
    };
}

fn classMark(i: usize, cx: f32, cy: f32, k: f32, color: rl.Color) void {
    if (groups[i].scifi) return theme.iconWeighted(.zap, cx, cy, @round(22 * k), 2.2 * k, color);

    const class = groups[i].classes[0];

    if (class == .sniper) return theme.iconWeighted(.target, cx, cy, @round(22 * k), 2.2 * k, color);
    if (class == .melee) return theme.iconWeighted(.close, cx, cy, @round(26 * k), 2.8 * k, color);

    for (silhouette(class)) |q| {
        var points: [4]frame.Point = undefined;

        for (q, &points) |p, *out| out.* = at(cx + (p[0] - 16) * k, cy + (p[1] - 8.5) * k);

        frame.shape(&points, color);
    }
}

fn picture(tex: rl.Texture2D, cx: f32, cy: f32, w: f32, a: f32) void {
    const src = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, .{ .x = cx - w / 2, .y = cy - w / 4, .width = w, .height = w / 2 }, v2(0, 0), 0, ui.fade(rl.WHITE, a));
}

fn showcase(r: rl.Rectangle, s: f32, e: f32) void {
    const corner = r.height * 0.3;
    const step = 18 * s;
    const edge = 14 * s;
    const dot = @max(2, @round(2.4 * s));
    const ink = fade(mix(kit.navy, kit.cream, 0.11), e);

    frame.cut(r, corner, fade(card_face, e));

    var y = r.y + edge;

    while (y < r.y + r.height - edge) : (y += step) {
        var x = r.x + edge;

        while (x < r.x + r.width - edge) : (x += step) {
            const dx = @min(x - r.x, r.x + r.width - x);
            const dy = @min(y - r.y, r.y + r.height - y);

            if (dx + dy > corner + edge) rl.DrawRectangleRec(.{ .x = @round(x), .y = @round(y), .width = dot, .height = dot }, ink);
        }
    }

    var floor: frame.Path = .{};

    for (0..40) |i| {
        const turn = @as(f32, @floatFromInt(i)) / 40 * std.math.tau;

        floor.add(at(r.x + r.width / 2 + @cos(turn) * r.width * 0.3, r.y + r.height * 0.84 + @sin(turn) * 9 * s));
    }

    slant.fill(floor, .solid(fade(kit.dusk, 0.4 * e)));
}

fn gunName(name: [:0]const u8, cx: f32, cy: f32, room: f32, s: f32, e: f32) void {
    const full = 32 * s / theme.capRatio(theme.body);
    const size = full * @min(1, room / theme.measure(theme.body, name, full));
    const w = theme.measure(theme.body, name, size);
    const top = cy - 7 * s;
    const left = cx - w / 2 - 54 * s;
    const right = cx + w / 2 + 34 * s;

    slant.italic(theme.body, name, cx - w / 2, cy, size, 0.2, fade(kit.cream, e));

    for ([_]f32{ left, right }) |x| {
        frame.slash(x + 8 * s, top, 9 * s, 15 * s, -9 * s, fade(kit.yellow, e));
        frame.slash(x + 23 * s, top, 9 * s, 15 * s, -9 * s, fade(kit.yellow, e));
    }
}

fn drawCount(lay: Layout, sel: usize, n: usize, e: f32) void {
    var buf: [24:0]u8 = @splat(0);
    const text = std.fmt.bufPrintSentinel(&buf, "{d} / {d}", .{ sel + 1, n }, 0) catch "";
    const w = frame.width(theme.body, text, 15 * lay.s);

    frame.text(theme.body, text, lay.stats.x + lay.stats.width - 2 * lay.s - w, lay.label_y, 15 * lay.s, w + lay.s, fade(kit.muted, e));
}

fn drawStats(lay: Layout, s: weapons.Spec, e: f32) void {
    const melee = s.class == .melee;
    const dmg = s.damage * @as(f32, @floatFromInt(@max(s.pellets, 1))) * weapons.rarity_damage[0];
    const acc: u32 = @intFromFloat(std.math.clamp((1 - s.spread / 0.11) * 100, 5, 100));
    const rate: u32 = @intFromFloat(@round(60 / @max(s.interval, 0.01)));
    var b0: [16:0]u8 = @splat(0);
    var b1: [16:0]u8 = @splat(0);
    var b2: [16:0]u8 = @splat(0);
    var b3: [16:0]u8 = @splat(0);
    const power = std.fmt.bufPrintSentinel(&b0, "{d}", .{icons_mod.power(s, 0)}, 0) catch "";
    const first = std.fmt.bufPrintSentinel(&b1, "{d}", .{if (melee) @as(u32, @intFromFloat(dmg)) else acc}, 0) catch "";
    const second = std.fmt.bufPrintSentinel(&b2, "{d}", .{if (melee) rate else @as(u32, @intFromFloat(s.range))}, 0) catch "";
    const third = std.fmt.bufPrintSentinel(&b3, "{d}", .{if (melee) @as(u32, @intFromFloat(s.range * 10)) else @as(u32, @intCast(s.mag))}, 0) catch "";
    const labels = if (melee) [4][:0]const u8{ "Power", "Damage", "Speed", "Reach" } else [4][:0]const u8{ "Power", "Accuracy", "Range", "Magazine" };
    const marks = if (melee) [4]Mark{ .power, .{ .icon = .crosshair }, .{ .icon = .zap }, .{ .icon = .ruler } } else [4]Mark{ .power, .{ .icon = .target }, .range, .magazine };
    const values = [4][:0]const u8{ power, first, second, third };
    const k = lay.s;

    for (labels, values, marks, 0..) |label, value, mark, i| {
        const r = rowRect(lay.stats, i, 4, 10 * k);
        const cy = r.y + r.height / 2;
        const x = r.x + 74 * k;
        const room = r.x + r.width - x - 8 * k;

        frame.framed(r, 9 * k, 1.5 * k, fade(card_edge, e), fade(card_face, e));

        statMark(mark, r.x + 38 * k, cy, k, fade(mix(kit.cream, kit.muted, 0.4), e));

        frame.text(theme.bold, value, x, cy - 12 * k, 22 * k, room, fade(kit.cream, e));
        frame.text(theme.body, label, x, cy + 17 * k, 14 * k, room, fade(kit.muted, e));
    }
}

const Mark = union(enum) {
    power,
    range,
    magazine,
    icon: theme.Icon,
};

fn statMark(mark: Mark, cx: f32, cy: f32, s: f32, color: rl.Color) void {
    switch (mark) {
        .icon => |i| theme.iconWeighted(i, cx, cy, @round(36 * s), 3.4 * s, color),
        .power => for ([_]f32{ 12, 29, 20 }, 0..) |h, i| {
            const x = cx + (@as(f32, @floatFromInt(i)) * 11 - 15) * s;

            frame.cut(.{ .x = x, .y = cy + (15 - h) * s, .width = 7 * s, .height = h * s }, 1.5 * s, color);
        },
        .range => for ([_]f32{ 1, -1 }) |side| {
            const y = cy - side * 8 * s;
            const tip = cx + side * 16 * s;
            const neck = tip - side * 10 * s;

            frame.shape(&.{ at(cx - side * 15 * s, y - 2 * s), at(neck, y - 2 * s), at(neck, y + 2 * s), at(cx - side * 15 * s, y + 2 * s) }, color);
            frame.shape(&.{ at(neck, y - 7 * s), at(tip, y), at(neck, y + 7 * s) }, color);
        },
        .magazine => for (0..3) |i| {
            const x = cx + (@as(f32, @floatFromInt(i)) * 11 - 15) * s;

            frame.shape(&.{ at(x, cy - 7 * s), at(x + 4 * s, cy - 15 * s), at(x + 8 * s, cy - 7 * s), at(x + 8 * s, cy + 9 * s), at(x, cy + 9 * s) }, color);
            frame.shape(&.{ at(x, cy + 11.5 * s), at(x + 8 * s, cy + 11.5 * s), at(x + 8 * s, cy + 15 * s), at(x, cy + 15 * s) }, color);
        },
    }
}

fn footer(lay: Layout, e: f32, pad: bool) void {
    const s = lay.s;

    frame.button(lay.done, s, "DONE", .{ .icon = .play, .edge = kit.yellow, .face = kit.yellow, .ink = kit.navy, .cap = 21, .hover = kit.hovering(reach(lay, lay.done)) }, e);

    if (!theme.view().keyed()) return;

    const keys = [_]kit.Hint{ .{ .key = "Q / E", .label = "Class" }, .{ .key = "1-5", .label = "Slot" }, .{ .key = "Enter", .label = "Equip" }, .{ .key = "Esc", .label = "Back" } };
    const buttons = [_]kit.Hint{ .{ .key = "LB / RB", .label = "Class" }, .{ .key = "LT / RT", .label = "Slot" }, .{ .key = "A", .label = "Equip" }, .{ .key = "B", .label = "Back" } };
    const only_keys = [_]kit.Hint{ .{ .key = "Enter", .label = "Equip" }, .{ .key = "Esc", .label = "Back" } };
    const only_buttons = [_]kit.Hint{ .{ .key = "A", .label = "Equip" }, .{ .key = "B", .label = "Back" } };
    const items: []const kit.Hint = if (game_mod.lockedWeapon() != null) (if (pad) &only_buttons else &only_keys) else if (pad) &buttons else &keys;

    frame.footer(frame.chrome(), items, e);
}

const Layout = struct {
    s: f32,
    card: rl.Rectangle,
    back: rl.Rectangle,
    tabs: rl.Rectangle,
    tab_fit: f32,
    label_y: f32,
    slots: rl.Rectangle,
    stats: rl.Rectangle,
    stage: rl.Rectangle,
    done: rl.Rectangle,
    touch: bool,
};

const tab_cap = 15.0;
const name_band = 72.0;
const arrow_scale = 1.2;

fn ease(t: f32) f32 {
    const k = 1 - t;

    return 1 - k * k * k;
}

fn reach(lay: Layout, r: rl.Rectangle) rl.Rectangle {
    return if (lay.touch) theme.grow(r, 14 * lay.s) else r;
}

fn layout() Layout {
    const v = theme.view();
    const c = frame.chrome();
    const s = c.s;
    const card = c.card;
    const x0 = card.x + 30 * s;
    const x1 = card.x + card.width - 30 * s;
    const tab_y = @round(card.y + 106 * s);
    const foot: f32 = if (v.keyed()) 66 else 52;
    const bottom = @round(card.y + card.height - foot * s);
    const tabs: rl.Rectangle = .{ .x = x0, .y = tab_y, .width = x1 - x0, .height = @round(50 * s) };
    const label_y = tabs.y + tabs.height + 20 * s;
    const body = @round(label_y + 17 * s);
    const side = @round(232 * s);
    const between = 22 * s;
    const done_h = @round(58 * s);
    const taken = if (embedded) 0 else done_h + 12 * s;
    var content: f32 = 0;

    for (groups, 0..) |gr, i| content += frame.width(theme.bold, gr.name, tab_cap * s) + markWidth(i) * s;

    const count: f32 = @floatFromInt(groups.len);

    return .{
        .s = s,
        .card = card,
        .back = c.back,
        .tabs = tabs,
        .tab_fit = @min(1, (tabs.width - 12 * s - 22 * s * count) / content),
        .label_y = label_y,
        .slots = .{ .x = x0, .y = body, .width = side, .height = @min(bottom - body, (116 * slot_count + 10 * (slot_count - 1)) * s) },
        .stats = .{ .x = x1 - side, .y = body, .width = side, .height = @min(bottom - body - taken, (116 * 4 + 10 * 3) * s) },
        .stage = .{ .x = x0 + side + between, .y = tabs.y + tabs.height + 10 * s, .width = x1 - x0 - (side + between) * 2, .height = bottom - tabs.y - tabs.height - 10 * s },
        .done = .{ .x = x1 - side, .y = bottom - done_h, .width = side, .height = done_h },
        .touch = v.touch,
    };
}

fn tabRects(lay: Layout) [groups.len]rl.Rectangle {
    const s = lay.s;
    const split = 12 * s;
    var words: [groups.len]f32 = undefined;
    var content: f32 = 0;

    for (groups, &words, 0..) |gr, *w, i| {
        w.* = (frame.width(theme.bold, gr.name, tab_cap * s) + markWidth(i) * s) * lay.tab_fit;
        content += w.*;
    }

    const spare = (lay.tabs.width - split - content) / @as(f32, @floatFromInt(groups.len));
    var out: [groups.len]rl.Rectangle = undefined;
    var x = lay.tabs.x;

    for (&out, words, 0..) |*r, w, i| {
        const x0 = @round(x);

        r.* = .{ .x = x0, .y = lay.tabs.y, .width = @round(x + w + spare) - x0, .height = lay.tabs.height };
        x += w + spare + if (i == 0) split else 0;
    }

    return out;
}

const Carousel = struct {
    center: rl.Rectangle,
    left: rl.Rectangle,
    right: rl.Rectangle,
    arrow_l: rl.Rectangle,
    arrow_r: rl.Rectangle,
    equip: rl.Rectangle,
    radius: f32,
};

fn carousel(lay: Layout) Carousel {
    const s = lay.s;
    const st = lay.stage;
    const mid_x = st.x + st.width / 2;
    const eq_h = @round(58 * s);
    const eq_w = @min(340 * s, st.width);
    const rest = name_band * s + eq_h + 18 * s;
    const h = @min(st.height - rest, 400 * s);
    const top = @round(st.y + (st.height - rest - h) * 0.45 + name_band * s);
    const radius = @min(50 * s, h * 0.2);
    const arrow_s = 38 * arrow_scale * s;
    const flank = radius * 2 + arrow_s + 14 * s;
    const w = @max(0, @min(st.width - flank * 2, h * 1.5));
    const mid_y = @round(top + h / 2);
    const off = w / 2 + radius - 2 * s;
    const far = @min(off + radius + 14 * s + arrow_s / 2, st.width / 2 - arrow_s / 2);
    const pw = radius * 2 + 12 * s;
    const ph = radius * 2 + 80 * s;

    return .{
        .center = .{ .x = mid_x - w / 2, .y = top, .width = w, .height = h },
        .left = .{ .x = mid_x - off - pw / 2, .y = mid_y - ph / 2, .width = pw, .height = ph },
        .right = .{ .x = mid_x + off - pw / 2, .y = mid_y - ph / 2, .width = pw, .height = ph },
        .arrow_l = .{ .x = mid_x - far - arrow_s / 2, .y = mid_y - arrow_s / 2, .width = arrow_s, .height = arrow_s },
        .arrow_r = .{ .x = mid_x + far - arrow_s / 2, .y = mid_y - arrow_s / 2, .width = arrow_s, .height = arrow_s },
        .equip = .{ .x = @round(mid_x - eq_w / 2), .y = @round(top + h + 18 * s), .width = eq_w, .height = eq_h },
        .radius = radius,
    };
}

fn neighbour(icons: *const icons_mod.Icons, r: rl.Rectangle, radius: f32, s: f32, w: u8, e: f32) void {
    const hot = kit.hovering(r);
    const spec = weapons.specs[w];
    var name_buf: [64:0]u8 = @splat(0);
    const name = std.fmt.bufPrintSentinel(&name_buf, "{s}", .{spec.name}, 0) catch "";
    var pbuf: [32:0]u8 = @splat(0);
    const ptxt = std.fmt.bufPrintSentinel(&pbuf, "Power {d}", .{icons_mod.power(spec, 0)}, 0) catch "";
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;

    theme.dot(cx, cy, radius + 1.5 * s, fade(card_edge, e));
    theme.dot(cx, cy, radius, fade(mix(card_face, kit.cream, if (hot) 0.1 else 0.025), e));
    frame.centred(theme.bold, name, cx, cy - radius - 22 * s, 17 * s, r.width + 24 * s, fade(kit.cream, e));
    picture(icons.tex[w].texture, cx, cy, radius * 1.9, e);
    frame.centred(theme.bold, ptxt, cx, cy + radius + 22 * s, 14 * s, r.width + 24 * s, fade(mix(kit.cream, kit.muted, 0.35), e));
}

fn rowRect(column: rl.Rectangle, i: usize, count: usize, gap: f32) rl.Rectangle {
    const n: f32 = @floatFromInt(count);
    const y0 = @round(column.y + (column.height + gap) * @as(f32, @floatFromInt(i)) / n);
    const y1 = @round(column.y + (column.height + gap) * @as(f32, @floatFromInt(i + 1)) / n - gap);

    return .{ .x = column.x, .y = y0, .width = column.width, .height = y1 - y0 };
}

fn slotRect(lay: Layout, i: usize) rl.Rectangle {
    return rowRect(lay.slots, i, slot_count, 10 * lay.s);
}

pub fn buttonRect() rl.Rectangle {
    return menu.pauseSlot(0);
}
