const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const assets = @import("assets.zig");
const binds = @import("binds.zig");
const bindset = @import("bindset.zig");
const shared = @import("shared");

pub const Preset = enum { low, medium, high, custom };

const tuning_level: u8 = 3;
pub const max_map_detail: u8 = map_detail_names.len - 1;
const initial_map_detail: u8 = if (assets.mobile) 0 else max_map_detail;

pub var environment: u8 = 0;
pub var master: f32 = 1;
pub var sfx: f32 = 1;
pub var ui: f32 = 0.8;

pub var mouse_sens: f32 = 1;
pub var ads_sens: f32 = 0.95;
pub var invert_y = false;
pub var parkour = true;
pub var mouse_jet = true;
pub var expert_jet = false;
pub var fov: f32 = 80;
pub var tuning: u8 = tuning_level;
pub var crosshair_style: u8 = 0;
pub var crosshair_color: u8 = 0;
pub var crosshair_size: f32 = 1;
pub var show_fps = true;
pub var god_mode = true;

pub var stick_sens: f32 = 1;
pub var aim_assist: f32 = 1;
pub var deadzone: f32 = -0.01;
pub var move_deadzone: f32 = -0.01;
pub var left_curve: f32 = 1;
pub var right_curve: f32 = 1.8;
pub var lt_deadzone: f32 = -0.01;
pub var rt_deadzone: f32 = -0.01;
pub var lt_curve: f32 = 1;
pub var rt_curve: f32 = 1;
pub var fire_point: f32 = -0.01;
pub var progressive_aim = true;
pub var vibration = true;
pub var vibration_strength: f32 = 1;
pub var head_bob = false;
pub var missile_cam = true;
pub var third_person = false;
pub var badminton_third = true;
pub const badminton_rackets = [_][:0]const u8{ "Classic", "Sunset", "Orbit", "Manta", "Honeycomb", "Iris" };
pub var badminton_racket: u8 = 1;
pub var sword_first = false;
pub var jetpack_third = true;

pub var preset: Preset = .high;
pub var effects: u8 = if (assets.mobile) 0 else 1;
pub var soft_shadows = !assets.mobile;
pub var surface_detail = true;
pub var msaa = true;
pub var render_scale: f32 = 1;
pub var map_detail: u8 = initial_map_detail;
pub var view_dist: f32 = 1;
pub var vsync = true;
pub var fullscreen = false;

pub var touch_size: f32 = 1;
pub var touch_opacity: f32 = 1;
pub var touch_look: f32 = 1;
pub var touch_ads: f32 = 0.95;
pub var touch_assist: f32 = 0.5;
pub var touch_auto_gas = true;
pub var race_stick = false;
pub var race_tilt: f32 = -0.17;
pub var gyro_mode: u8 = 0;
pub var gyro_sens: f32 = 1;
pub var gyro_invert = false;

pub var minimap = true;
pub var room_bots: u8 = 0;
pub var hints_seen: u8 = 0;

pub const race_laps = [_]u8{ 1, 3, 5 };
pub var best_lap: [2]f32 = @splat(0);
pub var best_race: [2][race_laps.len]f32 = @splat(@splat(0));
pub var best_run: [3]u16 = @splat(0);

pub var player_name: [16]u8 = @splat(0);
pub var known_name: [16]u8 = @splat(0);
pub var known_level: u16 = 0;
pub var offline_podiums: u16 = 0;
pub var equipped_skins: u16 = 0;
pub var car_skin: u8 = 0;

pub fn offlineLevelPoints() u32 {
    return @as(u32, offline_podiums) * shared.economy.offline_top_three;
}
pub var character: u8 = 0;
pub const character_count = 8;
pub var colors: [character_count]u16 = @splat(0);
pub var portrait: u8 = 0;
pub var home_mode: u8 = 0;
pub const unset_map = 255;
pub var home_maps: [5]u8 = @splat(unset_map);
pub var sword_kit: u8 = 0;
pub var sword_elements: [7]u8 = .{ 6, 0, 5, 4, 1, 3, 2 };
pub var sword_brawl = false;
pub const portrait_count = 25;

pub fn outfit() u16 {
    return colors[shared.characters.index(character)];
}
pub var frozen = false;

pub const crosshair_styles = [_][:0]const u8{ "Classic", "Dot", "Circle", "Cross" };
pub const crosshair_names = [_][:0]const u8{ "White", "Green", "Yellow", "Cyan", "Red" };
pub const crosshair_colors = [_]rl.Color{
    .{ .r = 255, .g = 255, .b = 255, .a = 255 },
    .{ .r = 110, .g = 240, .b = 140, .a = 255 },
    .{ .r = 255, .g = 214, .b = 70, .a = 255 },
    .{ .r = 90, .g = 230, .b = 255, .a = 255 },
    .{ .r = 255, .g = 90, .b = 90, .a = 255 },
};
pub const effects_names = [_][:0]const u8{ "Off", "High", "Ultra" };
pub const preset_names = [_][:0]const u8{ "Low", "Medium", "High", "Custom" };
pub const map_detail_names = [_][:0]const u8{ "Low", "Medium", "High" };

pub fn crosshairColor() rl.Color {
    return crosshair_colors[@min(crosshair_color, crosshair_colors.len - 1)];
}

pub fn volume(kind: enum { sfx, ui }) f32 {
    return master * switch (kind) {
        .sfx => sfx,
        .ui => ui,
    };
}

pub fn applyPreset(p: Preset) void {
    preset = p;
    if (p != .custom) soft_shadows = p == .high;
    // A desktop preset must give the same cost whether selected from High,
    // Custom or a saved configuration. Keep the phone's independent controls.
    if (!assets.mobile and p != .custom) {
        map_detail = switch (p) {
            .low => 0,
            .medium => 1,
            .high => max_map_detail,
            .custom => unreachable,
        };
        surface_detail = p != .low;
        msaa = p == .high;
    }

    switch (p) {
        .low => {
            effects = 0;
            render_scale = if (assets.mobile) 0.7 else 1;
            view_dist = if (assets.mobile) 0.6 else 1;
        },
        .medium => {
            effects = if (assets.mobile) 0 else 1;
            render_scale = if (assets.mobile) 0.85 else 1;
            view_dist = if (assets.mobile) 0.8 else 1;
        },
        .high => {
            effects = if (assets.mobile) 0 else 1;
            render_scale = 1;
            view_dist = 1;
        },
        .custom => {},
    }
}

pub fn level(name: []const u8) u32 {
    return if (std.ascii.eqlIgnoreCase(std.mem.sliceTo(&known_name, 0), name)) @max(known_level, 1) else 1;
}

pub fn remember(name: []const u8, reached: u32) void {
    if (std.ascii.eqlIgnoreCase(std.mem.sliceTo(&known_name, 0), name) and known_level == reached) return;

    known_name = @splat(0);
    @memcpy(known_name[0..@min(name.len, 12)], name[0..@min(name.len, 12)]);
    known_level = @intCast(@min(reached, std.math.maxInt(u16)));
    save();
}

pub fn reset() void {
    master = 1;
    sfx = 1;
    ui = 0.8;
    mouse_sens = 1;
    ads_sens = 0.95;
    invert_y = false;
    parkour = true;
    binds.set = .defaults;
    mouse_jet = true;
    expert_jet = false;
    fov = 80;
    tuning = tuning_level;
    crosshair_style = 0;
    crosshair_color = 0;
    crosshair_size = 1;
    show_fps = true;
    god_mode = true;
    stick_sens = 1;
    aim_assist = 1;
    deadzone = -0.01;
    move_deadzone = -0.01;
    left_curve = 1;
    right_curve = 1.8;
    lt_deadzone = -0.01;
    rt_deadzone = -0.01;
    lt_curve = 1;
    rt_curve = 1;
    fire_point = -0.01;
    progressive_aim = true;
    vibration = true;
    vibration_strength = 1;
    head_bob = false;
    missile_cam = true;
    third_person = false;
    badminton_third = true;
    badminton_racket = 1;
    sword_first = false;
    jetpack_third = true;
    msaa = true;
    surface_detail = true;
    map_detail = initial_map_detail;
    vsync = true;
    fullscreen = false;
    touch_size = 1;
    touch_opacity = 1;
    touch_look = 1;
    touch_ads = 0.95;
    touch_assist = 0.5;
    touch_auto_gas = true;
    race_stick = false;
    race_tilt = -0.17;
    gyro_mode = 0;
    gyro_sens = 1;
    gyro_invert = false;
    minimap = true;
    room_bots = 0;
    applyPreset(if (assets.mobile) .medium else .high);
}

var path_buf: [512]u8 = undefined;

fn readPath() ?[:0]const u8 {
    if (assets.mobile) return "/data/data/com.dronefire.game/files/settings.ini";
    return writePath();
}

extern "c" fn _mkdir(path: [*:0]const u8) c_int;
extern "c" fn rename(from: [*:0]const u8, to: [*:0]const u8) c_int;

fn mkdir(path: [:0]const u8) void {
    if (builtin.os.tag == .windows) {
        _ = _mkdir(path.ptr);
    } else {
        _ = std.c.mkdir(path.ptr, 0o755);
    }
}

pub fn configFile(buf: []u8, name: []const u8) ?[:0]const u8 {
    const windows = builtin.os.tag == .windows;
    const sep = if (windows) "\\" else "/";
    var fallback: [512]u8 = undefined;
    const base = if (std.c.getenv(if (windows) "APPDATA" else "XDG_CONFIG_HOME")) |value|
        std.mem.span(value)
    else if (!windows) base: {
        const home = std.c.getenv("HOME") orelse return null;
        const folder = std.fmt.bufPrintSentinel(&fallback, "{s}/.config", .{std.mem.span(home)}, 0) catch return null;
        mkdir(folder);
        break :base folder;
    } else return null;

    var dir_buf: [512]u8 = undefined;
    const dir = std.fmt.bufPrintSentinel(&dir_buf, "{s}" ++ sep ++ "ironflare", .{base}, 0) catch return null;
    if (!rl.DirectoryExists(dir.ptr)) {
        var old_buf: [512]u8 = undefined;
        const old = std.fmt.bufPrintSentinel(&old_buf, "{s}" ++ sep ++ assets.legacy_name, .{base}, 0) catch return null;
        if (rl.DirectoryExists(old.ptr) and rename(old.ptr, dir.ptr) != 0 and !rl.DirectoryExists(dir.ptr)) {
            return std.fmt.bufPrintSentinel(buf, "{s}" ++ sep ++ "{s}", .{ old, name }, 0) catch null;
        }
        mkdir(dir);
    }

    return std.fmt.bufPrintSentinel(buf, "{s}" ++ sep ++ "{s}", .{ dir, name }, 0) catch null;
}

fn writePath() ?[:0]const u8 {
    if (assets.mobile) return "settings.ini";
    return configFile(&path_buf, "settings.ini");
}

const Field = struct {
    name: []const u8,
    ptr: union(enum) { f: *f32, b: *bool, u: *u8, w: *u16, s: *[16]u8 },
};

fn fields() [93 + character_count]Field {
    return .{
        .{ .name = "environment", .ptr = .{ .u = &environment } },
        .{ .name = "master", .ptr = .{ .f = &master } },
        .{ .name = "sfx", .ptr = .{ .f = &sfx } },
        .{ .name = "ui", .ptr = .{ .f = &ui } },
        .{ .name = "mouse_sens", .ptr = .{ .f = &mouse_sens } },
        .{ .name = "ads_sens", .ptr = .{ .f = &ads_sens } },
        .{ .name = "parkour", .ptr = .{ .b = &parkour } },
        .{ .name = "invert_y", .ptr = .{ .b = &invert_y } },
        .{ .name = "mouse_jet", .ptr = .{ .b = &mouse_jet } },
        .{ .name = "expert_jet", .ptr = .{ .b = &expert_jet } },
        .{ .name = "fov", .ptr = .{ .f = &fov } },
        .{ .name = "crosshair_style", .ptr = .{ .u = &crosshair_style } },
        .{ .name = "crosshair_color", .ptr = .{ .u = &crosshair_color } },
        .{ .name = "crosshair_size", .ptr = .{ .f = &crosshair_size } },
        .{ .name = "show_fps", .ptr = .{ .b = &show_fps } },
        .{ .name = "stick_sens", .ptr = .{ .f = &stick_sens } },
        .{ .name = "aim_assist", .ptr = .{ .f = &aim_assist } },
        .{ .name = "deadzone", .ptr = .{ .f = &deadzone } },
        .{ .name = "move_deadzone", .ptr = .{ .f = &move_deadzone } },
        .{ .name = "left_curve", .ptr = .{ .f = &left_curve } },
        .{ .name = "right_curve", .ptr = .{ .f = &right_curve } },
        .{ .name = "lt_deadzone", .ptr = .{ .f = &lt_deadzone } },
        .{ .name = "rt_deadzone", .ptr = .{ .f = &rt_deadzone } },
        .{ .name = "lt_curve", .ptr = .{ .f = &lt_curve } },
        .{ .name = "rt_curve", .ptr = .{ .f = &rt_curve } },
        .{ .name = "fire_point", .ptr = .{ .f = &fire_point } },
        .{ .name = "progressive_aim", .ptr = .{ .b = &progressive_aim } },
        .{ .name = "vibration", .ptr = .{ .b = &vibration } },
        .{ .name = "vibration_strength", .ptr = .{ .f = &vibration_strength } },
        .{ .name = "head_bob", .ptr = .{ .b = &head_bob } },
        .{ .name = "missile_cam", .ptr = .{ .b = &missile_cam } },
        .{ .name = "third_person", .ptr = .{ .b = &third_person } },
        .{ .name = "badminton_third", .ptr = .{ .b = &badminton_third } },
        .{ .name = "badminton_racket", .ptr = .{ .u = &badminton_racket } },
        .{ .name = "jetpack_third", .ptr = .{ .b = &jetpack_third } },
        .{ .name = "effects", .ptr = .{ .u = &effects } },
        .{ .name = "soft_shadows", .ptr = .{ .b = &soft_shadows } },
        .{ .name = "msaa", .ptr = .{ .b = &msaa } },
        .{ .name = "surface_detail", .ptr = .{ .b = &surface_detail } },
        .{ .name = "render_scale", .ptr = .{ .f = &render_scale } },
        .{ .name = "view_dist", .ptr = .{ .f = &view_dist } },
        .{ .name = "vsync", .ptr = .{ .b = &vsync } },
        .{ .name = "fullscreen", .ptr = .{ .b = &fullscreen } },
        .{ .name = "touch_size", .ptr = .{ .f = &touch_size } },
        .{ .name = "touch_opacity", .ptr = .{ .f = &touch_opacity } },
        .{ .name = "touch_look", .ptr = .{ .f = &touch_look } },
        .{ .name = "touch_ads", .ptr = .{ .f = &touch_ads } },
        .{ .name = "touch_assist", .ptr = .{ .f = &touch_assist } },
        .{ .name = "touch_auto_gas", .ptr = .{ .b = &touch_auto_gas } },
        .{ .name = "race_stick", .ptr = .{ .b = &race_stick } },
        .{ .name = "race_tilt", .ptr = .{ .f = &race_tilt } },
        .{ .name = "gyro_mode", .ptr = .{ .u = &gyro_mode } },
        .{ .name = "gyro_sens", .ptr = .{ .f = &gyro_sens } },
        .{ .name = "gyro_invert", .ptr = .{ .b = &gyro_invert } },
        .{ .name = "minimap", .ptr = .{ .b = &minimap } },
        .{ .name = "room_bots", .ptr = .{ .u = &room_bots } },
        .{ .name = "hints_seen", .ptr = .{ .u = &hints_seen } },
        .{ .name = "best_lap_car", .ptr = .{ .f = &best_lap[0] } },
        .{ .name = "best_lap_bike", .ptr = .{ .f = &best_lap[1] } },
        .{ .name = "best_run_easy", .ptr = .{ .w = &best_run[0] } },
        .{ .name = "best_run_normal", .ptr = .{ .w = &best_run[1] } },
        .{ .name = "best_run_hard", .ptr = .{ .w = &best_run[2] } },
        .{ .name = "best_race_car_1", .ptr = .{ .f = &best_race[0][0] } },
        .{ .name = "best_race_car_3", .ptr = .{ .f = &best_race[0][1] } },
        .{ .name = "best_race_car_5", .ptr = .{ .f = &best_race[0][2] } },
        .{ .name = "best_race_bike_1", .ptr = .{ .f = &best_race[1][0] } },
        .{ .name = "best_race_bike_3", .ptr = .{ .f = &best_race[1][1] } },
        .{ .name = "best_race_bike_5", .ptr = .{ .f = &best_race[1][2] } },
        .{ .name = "name", .ptr = .{ .s = &player_name } },
        .{ .name = "known_name", .ptr = .{ .s = &known_name } },
        .{ .name = "known_level", .ptr = .{ .w = &known_level } },
        .{ .name = "offline_podiums", .ptr = .{ .w = &offline_podiums } },
        .{ .name = "equipped_skins", .ptr = .{ .w = &equipped_skins } },
        .{ .name = "car_skin", .ptr = .{ .u = &car_skin } },
        .{ .name = "tuning", .ptr = .{ .u = &tuning } },
        .{ .name = "character", .ptr = .{ .u = &character } },
        .{ .name = "portrait", .ptr = .{ .u = &portrait } },
        .{ .name = "home_mode", .ptr = .{ .u = &home_mode } },
        .{ .name = "home_map_fight", .ptr = .{ .u = &home_maps[0] } },
        .{ .name = "home_map_badminton", .ptr = .{ .u = &home_maps[1] } },
        .{ .name = "home_map_race", .ptr = .{ .u = &home_maps[2] } },
        .{ .name = "home_map_drone", .ptr = .{ .u = &home_maps[3] } },
        .{ .name = "home_map_sword", .ptr = .{ .u = &home_maps[4] } },
        .{ .name = "sword_first", .ptr = .{ .b = &sword_first } },
        .{ .name = "sword_kit", .ptr = .{ .u = &sword_kit } },
        .{ .name = "sword_element_0", .ptr = .{ .u = &sword_elements[0] } },
        .{ .name = "sword_element_1", .ptr = .{ .u = &sword_elements[1] } },
        .{ .name = "sword_element_2", .ptr = .{ .u = &sword_elements[2] } },
        .{ .name = "sword_element_3", .ptr = .{ .u = &sword_elements[3] } },
        .{ .name = "sword_element_4", .ptr = .{ .u = &sword_elements[4] } },
        .{ .name = "sword_element_5", .ptr = .{ .u = &sword_elements[5] } },
        .{ .name = "sword_element_6", .ptr = .{ .u = &sword_elements[6] } },
        .{ .name = "sword_brawl", .ptr = .{ .b = &sword_brawl } },
        .{ .name = "colors_mint_cyclist", .ptr = .{ .w = &colors[0] } },
        .{ .name = "colors_desert_outlaw", .ptr = .{ .w = &colors[1] } },
        .{ .name = "colors_echo", .ptr = .{ .w = &colors[2] } },
        .{ .name = "colors_havoc", .ptr = .{ .w = &colors[3] } },
        .{ .name = "colors_abyss", .ptr = .{ .w = &colors[4] } },
        .{ .name = "colors_tundra", .ptr = .{ .w = &colors[5] } },
        .{ .name = "colors_thorn", .ptr = .{ .w = &colors[6] } },
        .{ .name = "colors_dune", .ptr = .{ .w = &colors[7] } },
    };
}

pub fn load() void {
    defer {
        if (!assets.mobile and std.c.getenv("DF_PHONEMODELS") != null) map_detail = 0;
    }
    reset();
    environment = 0;
    car_skin = 0;

    const path = readPath() orelse return;

    if (!rl.FileExists(path.ptr)) return;

    const data = rl.LoadFileText(path.ptr);

    if (data == null) return;

    defer rl.UnloadFileText(data);

    const text: [*:0]const u8 = @ptrCast(data);
    var lines = std.mem.splitScalar(u8, std.mem.sliceTo(text, 0), '\n');
    const all = fields();

    tuning = 0;

    var known_binds = false;
    var wheel_moves = true;

    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \r\t");
        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;
        const key = std.mem.trim(u8, line[0..eq], " ");
        const val = std.mem.trim(u8, line[eq + 1 ..], " ");

        if (std.mem.eql(u8, key, "preset")) {
            preset = std.meta.stringToEnum(Preset, val) orelse preset;

            continue;
        }

        if (std.mem.eql(u8, key, "binds")) {
            known_binds = true;

            continue;
        }

        if (std.mem.eql(u8, key, "parkour_wheel")) {
            wheel_moves = std.mem.eql(u8, val, "1") or std.mem.eql(u8, val, "true");

            continue;
        }

        bindset.load(&binds.set, key, val);

        if (std.mem.eql(u8, key, "map_detail")) {
            if (assets.mobile) continue;

            const detail: i64 = std.fmt.parseInt(i64, val, 10) catch |err| switch (err) {
                error.InvalidCharacter => continue,
                error.Overflow => if (val[0] == '-') std.math.minInt(i64) else std.math.maxInt(i64),
            };
            map_detail = @intCast(std.math.clamp(detail, 0, max_map_detail));
            continue;
        }

        for (all) |f| {
            if (!std.mem.eql(u8, f.name, key)) continue;

            switch (f.ptr) {
                .f => |p| p.* = std.fmt.parseFloat(f32, val) catch p.*,
                .b => |p| p.* = std.mem.eql(u8, val, "1") or std.mem.eql(u8, val, "true"),
                .u => |p| p.* = std.fmt.parseInt(u8, val, 10) catch p.*,
                .w => |p| p.* = std.fmt.parseInt(u16, val, 10) catch p.*,
                .s => |p| {
                    p.* = @splat(0);

                    var n: usize = 0;

                    for (val) |ch| {
                        if (n >= 12 or ch < 32 or ch >= 127) continue;

                        p[n] = ch;
                        n += 1;
                    }
                },
            }
        }
    }

    if (!known_binds and (!wheel_moves or !parkour)) binds.set.wheelWeapons(true);

    if (!assets.mobile and preset != .custom) {
        // Older builds allowed independent AA without marking the preset
        // Custom. Retain an explicit opt-out on existing Medium/High installs.
        const aa = msaa;
        applyPreset(preset);
        if (preset == .high) msaa = aa;
    } else if (preset != .custom) soft_shadows = preset == .high;
    environment = @backingInt(shared.environment.Id.fromByte(environment));
    if (tuning < tuning_level) retune();

    effects = if (assets.mobile) 0 else @min(effects, 2);
    left_curve = std.math.clamp(left_curve, 1, 3);
    right_curve = std.math.clamp(right_curve, 1, 3);
    lt_curve = std.math.clamp(lt_curve, 1, 3);
    rt_curve = std.math.clamp(rt_curve, 1, 3);
    vibration_strength = std.math.clamp(vibration_strength, 0, 1);
    crosshair_style = @min(crosshair_style, crosshair_styles.len - 1);
    crosshair_color = @min(crosshair_color, crosshair_colors.len - 1);
    crosshair_size = std.math.clamp(crosshair_size, 0.6, 1.6);
    character = shared.characters.normalize(character);
    portrait = @min(portrait, portrait_count - 1);
    if (badminton_racket >= badminton_rackets.len) badminton_racket = 1;

    for (&colors) |*c| c.* &= 0xFFF;
}

pub fn cycleRacket(delta: i32) void {
    badminton_racket = @intCast(@mod(@as(i32, badminton_racket) + delta, @as(i32, badminton_rackets.len)));
    save();
}

fn retune() void {
    if (tuning < 1) {
        if (fov == 74) fov = 80;

        if (ads_sens == 0.75) ads_sens = 0.95;

        if (touch_ads == 0.8) touch_ads = 0.95;
    }

    if (@abs(deadzone - 0.12) < 0.0005) deadzone = -0.01;

    if (tuning < 3) touch_auto_gas = true;

    tuning = tuning_level;
}

pub fn save() void {
    if (frozen) return;

    const path = writePath() orelse return;
    var buf: [20480]u8 = undefined;
    var len: usize = 0;
    const head = std.fmt.bufPrint(buf[len..], "preset={s}\nmap_detail={d}\nbinds=1\n", .{ @tagName(preset), @min(map_detail, max_map_detail) }) catch return;

    len += head.len;

    for (fields()) |f| {
        const line = switch (f.ptr) {
            .f => |p| std.fmt.bufPrint(buf[len..], "{s}={d:.3}\n", .{ f.name, p.* }),
            .b => |p| std.fmt.bufPrint(buf[len..], "{s}={d}\n", .{ f.name, @intFromBool(p.*) }),
            .u => |p| std.fmt.bufPrint(buf[len..], "{s}={d}\n", .{ f.name, p.* }),
            .w => |p| std.fmt.bufPrint(buf[len..], "{s}={d}\n", .{ f.name, p.* }),
            .s => |p| std.fmt.bufPrint(buf[len..], "{s}={s}\n", .{ f.name, std.mem.sliceTo(p, 0) }),
        } catch return;

        len += line.len;
    }

    len += (bindset.save(&binds.set, buf[len..]) catch return).len;

    if (len >= buf.len) return;

    buf[len] = 0;
    _ = rl.SaveFileText(path.ptr, @ptrCast(&buf));
}
