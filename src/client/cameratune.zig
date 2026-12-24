const std = @import("std");
const rl = @import("raylib");
const weapons = @import("shared").weapons;
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const render = @import("render.zig");
const settings = @import("settings.zig");
const thirdcam = @import("thirdcam.zig");
const ui = @import("ui.zig");
const vmhands = @import("vmhands.zig");

var enabled = false;
var open = false;
var selected: usize = 0;
var notice: [:0]const u8 = "";

const file = "camera-presentation.ini";
extern "c" fn rename(from: [*:0]const u8, to: [*:0]const u8) c_int;

const Field = struct {
    name: [:0]const u8,
    value: *f32,
    start: f32,
    min: f32,
    max: f32,
    step: f32,

    fn set(f: Field, x: f32) void {
        if (std.math.isFinite(x)) f.value.* = std.math.clamp(x, f.min, f.max);
    }
};

fn field(name: [:0]const u8, value: *f32, start: f32, min: f32, max: f32, step: f32) Field {
    return .{ .name = name, .value = value, .start = start, .min = min, .max = max, .step = step };
}

fn common() [24]Field {
    const p = &thirdcam.normal;
    const defaults: thirdcam.Profile = .{};
    const pos = &render.vm_position;
    const rot = &render.vm_rotation;

    return .{
        field("FPS horizontal", &pos.x, 0, -0.24, 0.24, 0.005),
        field("FPS height", &pos.y, 0, -0.22, 0.22, 0.005),
        field("FPS reach", &pos.z, 0, -0.18, 0.30, 0.005),
        field("FPS pitch (rad)", &rot.x, 0, -0.5, 0.5, 0.01),
        field("FPS yaw (rad)", &rot.y, 0, -0.5, 0.5, 0.01),
        field("FPS roll (rad)", &rot.z, 0, -0.5, 0.5, 0.01),
        field("FPS viewmodel FOV", &gfx.vm_hip_fovy, gfx.vm_hip_fovy_default, 36, 88, 1),
        field("Support roll (rad)", &render.support_roll, render.support_roll_start, -1.2, 1.2, 0.02),
        field("Support swing", &vmhands.support_swing, vmhands.support_swing_start, 0, 1, 0.02),
        field("Support elbow", &render.support_elbow, render.support_elbow_start, -1, 1, 0.05),
        field("Support shoulder X", &render.support_shoulder.x, render.support_shoulder_start.x, -0.4, 0.4, 0.01),
        field("Support shoulder Y", &render.support_shoulder.y, render.support_shoulder_start.y, -0.9, 0, 0.01),
        field("Support shoulder Z", &render.support_shoulder.z, render.support_shoulder_start.z, -0.6, 0.4, 0.01),
        field("Pistol swing", &render.pistol_swing, render.pistol_swing_start, 0, 1, 0.02),
        field("Pistol ADS reach", &render.pistol_ads_reach, render.pistol_ads_reach_start, 0, 0.8, 0.01),
        field("Pistol shoulder X", &render.pistol_shoulder.x, render.pistol_shoulder_start.x, -0.4, 0.4, 0.01),
        field("Pistol shoulder Y", &render.pistol_shoulder.y, render.pistol_shoulder_start.y, -1.2, 0, 0.01),
        field("Pistol shoulder Z", &render.pistol_shoulder.z, render.pistol_shoulder_start.z, -0.6, 0.9, 0.01),
        field("TPS distance", &p.back, defaults.back, 1.0, 4.0, 0.025),
        field("TPS height", &p.rise, defaults.rise, -0.2, 1.3, 0.025),
        field("TPS pivot height", &p.pivot, defaults.pivot, -0.5, 0.6, 0.025),
        field("TPS shoulder", &p.side, defaults.side, -0.85, 0.85, 0.015),
        field("TPS view width", &p.width, defaults.width, 60, 104, 1),
        field("Animation intensity", &render.animation_intensity, 1, 0, 1.5, 0.025),
    };
}

fn sockets(weapon: usize) [8]Field {
    const a = &vmhands.adjustments[weapon];

    return .{
        field("Grip X", &a.grip.x, 0, -0.12, 0.12, 0.0025),
        field("Grip Y", &a.grip.y, 0, -0.12, 0.12, 0.0025),
        field("Grip Z", &a.grip.z, 0, -0.18, 0.18, 0.0025),
        field("Grip rake (rad)", &a.rake, 0, -0.6, 0.6, 0.01),
        field("Support X", &a.fore.x, 0, -0.12, 0.12, 0.0025),
        field("Support Y", &a.fore.y, 0, -0.12, 0.12, 0.0025),
        field("Support Z", &a.fore.z, 0, -0.18, 0.18, 0.0025),
        field("Support rake (rad)", &a.fore_rake, 0, -0.6, 0.6, 0.01),
    };
}

fn append(buf: []u8, at: *usize, comptime fmt: []const u8, args: anytype) bool {
    const line = std.fmt.bufPrint(buf[at.*..], fmt, args) catch return false;
    at.* += line.len;
    return true;
}

fn save() bool {
    var path_buf: [512]u8 = undefined;
    var temp_buf: [512]u8 = undefined;
    const path = settings.configFile(&path_buf, file) orelse return false;
    const temp = settings.configFile(&temp_buf, file ++ ".new") orelse return false;
    var out: [16 * 1024]u8 = undefined;
    var len: usize = 0;
    for (common()) |f| if (!append(&out, &len, "{s}={d:.5}\n", .{ f.name, f.value.* })) return false;

    for (weapons.specs, 0..) |spec, i| {
        const fields = sockets(i);
        var changed = false;
        for (fields) |f| if (f.value.* != f.start) {
            changed = true;
            break;
        };
        if (!changed) continue;
        if (!append(&out, &len, "\n[{s}]\n", .{spec.name})) return false;
        for (fields) |f| if (!append(&out, &len, "{s}={d:.5}\n", .{ f.name, f.value.* })) return false;
    }

    if (len == out.len) return false;
    out[len] = 0;
    return rl.SaveFileText(temp.ptr, @ptrCast(&out)) and rename(temp.ptr, path.ptr) == 0;
}

fn restore() bool {
    var path_buf: [512]u8 = undefined;
    const path = settings.configFile(&path_buf, file) orelse return false;
    if (!rl.FileExists(path.ptr)) return false;
    const data = rl.LoadFileText(path.ptr);
    if (data == null) return false;
    defer rl.UnloadFileText(data);

    const globals = common();
    for (globals) |f| f.set(f.start);
    vmhands.adjustments = @splat(.{});

    var weapon: ?usize = null;
    var in_section = false;
    var lines = std.mem.splitScalar(u8, std.mem.span(data), '\n');
    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \t\r");
        if (line.len > 2 and line[0] == '[' and line[line.len - 1] == ']') {
            in_section = true;
            weapon = null;
            for (weapons.specs, 0..) |spec, i| {
                if (!std.mem.eql(u8, spec.name, line[1 .. line.len - 1])) continue;
                weapon = i;
                break;
            }
            continue;
        }

        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;
        const value = std.fmt.parseFloat(f32, line[eq + 1 ..]) catch continue;
        const fields = if (weapon) |i| sockets(i) else undefined;
        const list: []const Field = if (!in_section) &globals else if (weapon != null) &fields else continue;
        for (list) |f| if (std.mem.eql(u8, f.name, line[0..eq])) {
            f.set(value);
            break;
        };
    }
    return true;
}

pub fn init() void {
    enabled = !assets.mobile and std.c.getenv("DF_PRESENTATION") != null;
    if (enabled) _ = restore();
}

fn pressed(key: c_int) bool {
    return rl.IsKeyPressed(key) or rl.IsKeyPressedRepeat(key);
}

pub fn update(weapon: u8) void {
    if (!enabled) return;
    if (rl.IsKeyPressed(rl.KEY_F8)) open = !open;
    if (!open) return;

    const all = common() ++ sockets(weapon);
    if (pressed(rl.KEY_UP)) selected = (selected + all.len - 1) % all.len;
    if (pressed(rl.KEY_DOWN)) selected = (selected + 1) % all.len;
    const f = all[selected];
    if (pressed(rl.KEY_LEFT)) f.set(f.value.* - f.step);
    if (pressed(rl.KEY_RIGHT)) f.set(f.value.* + f.step);
    if (rl.IsKeyPressed(rl.KEY_DELETE)) f.set(f.start);
    if (rl.IsKeyPressed(rl.KEY_F9)) notice = if (save()) "Saved camera-presentation.ini" else "Save failed";
    if (rl.IsKeyPressed(rl.KEY_F7)) notice = if (restore()) "Restored saved settings" else "No saved settings loaded";
}

pub fn draw(weapon: u8, font: rl.Font) void {
    if (!open) return;
    const globals = common();
    const all = globals ++ sockets(weapon);
    const screen: f32 = @floatFromInt(rl.GetScreenHeight());
    const line = std.math.clamp((screen - 140) / @as(f32, @floatFromInt(all.len + 1)), 13, 22);
    const panel_h = 96 + @as(f32, @floatFromInt(all.len + 1)) * line;

    ui.card(18, 18, 328, panel_h, 1);
    ui.text(font, "Camera and weapon tuning", 30, 29, 19, ui.white);
    var y: f32 = 58;
    for (all, 0..) |f, i| {
        if (i == globals.len) {
            var name_buf: [96]u8 = undefined;
            const name = std.fmt.bufPrintSentinel(&name_buf, "{s} attachments", .{weapons.specs[weapon].name}, 0) catch "Weapon attachments";
            ui.text(font, name, 30, y, line - 2, ui.dim);
            y += line;
        }
        if (i == selected) ui.box(25, y - 1, 313, line, ui.fade(ui.accent, 0.17));
        var buf: [92]u8 = undefined;
        const label = std.fmt.bufPrintSentinel(&buf, "{d:.3}", .{f.value.*}, 0) catch "";
        const color = if (i == selected) ui.accent else ui.white;
        ui.text(font, f.name, 30, y, line - 2, color);
        ui.text(font, label, 258, y, line - 2, color);
        y += line;
    }
    ui.text(font, "Arrows adjust   Del resets   F8 closes", 30, y + 3, 13, ui.dim);
    ui.text(font, "F9 saves   F7 restores", 30, y + 20, 13, ui.dim);
    ui.text(font, notice, 30, y + 37, 13, ui.accent);
}
