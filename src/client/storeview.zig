const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const frame = @import("frame.zig");
const settingsart = @import("settingsart.zig");
const settings = @import("settings.zig");
const profile = @import("profile.zig");
const icons = @import("icons.zig");
const menustage = @import("menustage.zig");
const mesh = @import("mesh.zig");
const rlgl = @import("rlgl");
const gunart = @import("gunart.zig");
const kit = @import("kit.zig");
const skinpicker = @import("skinpicker.zig");

const economy = shared.economy;
const Vec3 = shared.math.Vec3;
const amber = kit.yellow;

pub const Action = enum { none, back, sign_in };
var selected: usize = 0;
var confirm = false;
var shader: ?rl.Shader = null;

var cars = false;
var ride: usize = 0;

pub fn open(kind: usize) void {
    confirm = false;
    ride = if (skinpicker.eligible(kind)) kind else 0;
    cars = if (std.c.getenv("DF_STORE")) |page| std.mem.eql(u8, std.mem.span(page), "cars") else false;
    profile.fetch();
}

fn paintPreview(r: rl.Rectangle, finish: economy.Skin) void {
    const art = menustage.weaponArt(finish.weapon) orelse return;
    const model = art.body orelse return;
    const box = art.box orelse return;
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const cam: rl.Camera3D = .{
        .position = .{ .x = 2.1, .y = 0.40, .z = 0.48 },
        .target = .{ .x = 0, .y = 0, .z = 0 },
        .up = .{ .x = 0, .y = 1, .z = 0 },
        .fovy = 1.6,
        .projection = rl.CAMERA_ORTHOGRAPHIC,
    };
    const direction = Vec3{ .x = -cam.position.x, .y = -cam.position.y, .z = -cam.position.z };
    const right = direction.normalize().cross(shared.math.up).normalize();
    const up = right.cross(direction.normalize());
    const offset = right.scale((r.x + r.width / 2 - w / 2) * cam.fovy / h)
        .add(up.scale((h / 2 - r.y - r.height / 2) * cam.fovy / h));
    const scale = @min(r.width * 0.78, r.height * 2.15) * cam.fovy / (h * @max(box.max.z - box.min.z, 0.1));
    const center: Vec3 = .{ .x = (box.min.x + box.max.x) / 2, .y = (box.min.y + box.max.y) / 2, .z = (box.min.z + box.max.z) / 2 };
    const pos = offset.sub(center.scale(scale));

    const sh = shader orelse icons.loadShader();
    const facing = direction.normalize();

    shader = sh;
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "viewDir"), &[3]f32{ facing.x, facing.y, facing.z }, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "rimColor"), &[3]f32{ 0.75, 0.8, 0.9 }, rl.SHADER_UNIFORM_VEC3);

    rl.BeginMode3D(cam);
    rlgl.rlEnableDepthTest();

    for (0..@intCast(model.meshCount)) |i| {
        var material = model.materials[@intCast(model.meshMaterial[i])];
        const color = material.maps[rl.MATERIAL_MAP_ALBEDO].color;

        material.shader = sh;
        material.maps[rl.MATERIAL_MAP_ALBEDO].color = rl.ColorTint(color, gunart.finishTint(finish));
        rl.DrawMesh(model.meshes[i], material, mesh.transform(pos, mesh.Basis.world, scale));
        material.maps[rl.MATERIAL_MAP_ALBEDO].color = color;
    }

    rl.EndMode3D();
}

pub fn draw(dx: i32, dy: i32, accept: bool, back: bool) Action {
    const c = frame.chrome();
    const s = c.s;
    const a = theme.reveal(0).a;
    const card = c.card;
    const x = c.back.x;
    const right = c.right();
    const top = card.y + 114 * s;
    const bottom = card.y + card.height - 32 * s;
    const gap = 18 * s;
    const rail_w = 204 * s;
    const list_w = 322 * s;
    const lh = @max(78 * s, if (theme.view().touch) 9.2 * theme.view().mm else 0);
    const online = profile.walletReady();
    const busy = profile.state == .waiting;
    var coins: [48]u8 = undefined;

    settingsart.glassCard(card, s, a);
    const leave = frame.back(c, theme.reveal(0));
    if (leave or back) {
        if (!confirm or leave) return .back;
        confirm = false;
    }
    _ = frame.title(c.titleX(), c.middle(), s, "STORE", a);
    const balance = if (online)
        std.fmt.bufPrintSentinel(&coins, "{d} coins", .{profile.card.coins}, 0) catch "Coins"
    else if (busy)
        "Connecting..."
    else if (profile.signedIn())
        "Balance unavailable"
    else
        "Log in to view balance";
    settingsart.sectionLine(x, right, c.card.y + 91 * s, s, a);
    const tab: rl.Rectangle = .{ .x = x, .y = top, .width = rail_w, .height = lh };
    var paints = tab;
    paints.y += lh + 8 * s;
    const pad = @import("pads.zig").find();
    const swap = if (pad) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1) else false;
    const was_cars = cars;
    if (swap or rl.IsKeyPressed(rl.KEY_Q) or rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_TAB)) cars = !cars;
    if (theme.press(theme.tag("store-tab", 0), tab)) cars = false;
    if (theme.press(theme.tag("store-tab", 1), paints)) cars = true;
    if (cars != was_cars) confirm = false;
    if (cars) {
        theme.writeInkRight(theme.bold, "Included", right, c.middle(), 23 * s, theme.fade(kit.mint, a));
    } else {
        theme.writeInkRight(theme.bold, balance, right, c.middle(), 23 * s, theme.fade(if (online) amber else kit.muted, a));
    }
    settingsart.tab(tab, s, "Gun Skins", .{ .icon = .blaster, .on = !cars, .hover = kit.hovering(tab) }, a);
    settingsart.tab(paints, s, "Car Skins", .{ .icon = .car, .on = cars, .hover = kit.hovering(paints) }, a);
    if (theme.view().keyed()) {
        const mid = x + rail_w / 2;
        const first = paints.y + lh + 30 * s;
        const hint = theme.fade(kit.muted, a);
        frame.centred(theme.body, if (theme.pad_live) "LB / RB   Category" else "Q / E   Category", mid, first, 15 * s, rail_w, hint);
        if (cars) {
            frame.centred(theme.body, "Up / Down   Skin", mid, first + 34 * s, 15 * s, rail_w, hint);
            frame.centred(theme.body, "Left / Right   Car", mid, first + 68 * s, 15 * s, rail_w, hint);
        }
    }

    var row: rl.Rectangle = .{ .x = tab.x + tab.width + gap, .y = top, .width = list_w, .height = lh };
    if (cars) {
        const left = row.x + row.width + gap;
        skinpicker.shop(row, .{ .x = left, .y = top, .width = right - left, .height = bottom - top }, &ride, dx, dy, s, a);
        return .none;
    }

    const delta = if (dy != 0) dy else dx;
    if (delta != 0) {
        const n: i32 = @intCast(economy.skins.len);
        selected = @intCast(@mod(@as(i32, @intCast(selected)) + delta, n));
        confirm = false;
    }

    for (economy.skins, 0..) |entry, id| {
        const feel = theme.touched(theme.tag("store-skin", id), row, false);
        if (feel.click and selected != id) {
            selected = id;
            confirm = false;
        }
        const on = selected == id;
        settingsart.lane(row, s, if (on) 1 else feel.lit * 0.45, id % 2 == 0, a);
        theme.dot(row.x + 23 * s, row.y + row.height / 2, 8 * s, theme.fade(gunart.finishTint(entry), a));
        frame.text(theme.bold, entry.name, row.x + 44 * s, row.y + row.height * 0.35, 20 * s, row.width - 55 * s, theme.fade(kit.cream, a));
        frame.text(theme.body, shared.weapons.specs[entry.weapon].name, row.x + 44 * s, row.y + row.height * 0.68, 15 * s, row.width - 55 * s, theme.fade(kit.muted, a));
        row.y += lh + 8 * s;
    }

    const finish = economy.skins[selected];
    const preview: rl.Rectangle = .{
        .x = row.x + row.width + gap,
        .y = top,
        .width = right - row.x - row.width - gap,
        .height = bottom - top - lh - 20 * s,
    };
    settingsart.glassCard(preview, s, a);
    const image: rl.Rectangle = .{
        .x = preview.x + 14 * s,
        .y = preview.y + 70 * s,
        .width = preview.width - 28 * s,
        .height = preview.height - 83 * s,
    };
    paintPreview(image, finish);
    frame.text(theme.bold, finish.name, preview.x + 24 * s, top + 36 * s, 26 * s, preview.width - 48 * s, theme.fade(kit.cream, a));
    frame.text(theme.body, shared.weapons.specs[finish.weapon].name, preview.x + 24 * s, top + 68 * s, 16 * s, preview.width - 48 * s, theme.fade(kit.muted, a));

    const owned = online and economy.owns(profile.card.skins, selected);
    const flag: u16 = @intCast(economy.bit(selected));
    const equipped = owned and settings.equipped_skins & flag != 0;
    const affordable = online and profile.card.coins >= finish.price;
    const enabled = !busy and (owned or affordable or !profile.signedIn());
    var buf: [56]u8 = undefined;
    const label = if (busy) "Connecting..." else if (equipped) "Unequip" else if (owned) "Equip" else if (!profile.signedIn())
        "Log in"
    else if (!online) "Store unavailable" else std.fmt.bufPrintSentinel(&buf, "{s} {d} coins", .{
        if (!affordable) "Need" else if (confirm) "Confirm" else "Buy for",
        finish.price,
    }, 0) catch "Buy";
    const button: rl.Rectangle = .{ .x = preview.x + preview.width * 0.46, .y = bottom - lh, .width = preview.width * 0.54, .height = lh };
    const feel = theme.touched(theme.tag("store-buy", 0), button, false);
    settingsart.action(button, s, label, .{ .on = enabled, .hover = enabled and feel.hot }, a);
    const status: [:0]const u8 = switch (profile.card.purchase) {
        .none => "",
        .bought => "Purchased",
        .owned => "Already owned",
        .insufficient => "Not enough coins",
        .unavailable => "Purchase unavailable",
    };
    frame.text(theme.body, status, preview.x + 8 * s, button.y + button.height / 2, 16 * s, button.x - preview.x - 15 * s, theme.fade(kit.muted, a));

    if (!back and (feel.click or accept) and enabled) {
        if (!profile.signedIn()) return .sign_in;
        if (owned) {
            settings.equipped_skins ^= flag;
            settings.save();
        } else if (!confirm) {
            confirm = true;
        } else if (profile.buySkin(selected)) {
            confirm = false;
        }
    }
    return .none;
}
