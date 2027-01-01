const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const art = @import("settingsart.zig");
const bindmenu = @import("bindmenu.zig");
const binds = @import("binds.zig");
const hud = @import("hud.zig");
const pads = @import("pads.zig");
const frame = @import("frame.zig");
const theme = @import("theme.zig");
const settings = @import("settings.zig");
const bench = @import("bench.zig");
const assets = @import("assets.zig");
const haptics = @import("haptics.zig");
const sound = @import("audio.zig");
const kit = @import("kit.zig");
const gyro = @import("gyro.zig");
const updater = @import("updater.zig");
const dronecfg = @import("dronecfg.zig");
const dronemode = @import("dronemode.zig");

const v2 = @import("ui.zig").v2;

const Fmt = enum { percent, times, degrees, zone, curve };

const Slider = struct {
    ptr: *f32,
    min: f32,
    max: f32,
    step: f32,
    fmt: Fmt,
};

const Choice = struct {
    ptr: *u8,
    names: []const [:0]const u8,
    swatch: bool = false,
};

const Kind = union(enum) {
    slider: Slider,
    toggle: *bool,
    choice: Choice,
    preset,
    reset_touch,
    edit_touch,
    bench,
    hints,
};

const Item = struct {
    label: [:0]const u8,
    kind: Kind,
    custom: bool = false,
    preview: bool = false,
    note: ?[:0]const u8 = null,
};

const gameplay = [_]Item{
    .{ .label = "Mouse sensitivity", .kind = .{ .slider = .{ .ptr = &settings.mouse_sens, .min = 0.2, .max = 3, .step = 0.05, .fmt = .times } } },
    .{ .label = "Aim sensitivity", .kind = .{ .slider = .{ .ptr = &settings.ads_sens, .min = 0.3, .max = 1.5, .step = 0.05, .fmt = .times } } },
    .{ .label = "Invert look", .kind = .{ .toggle = &settings.invert_y } },
    .{ .label = "Parkour movement", .kind = .{ .toggle = &settings.parkour } },
    .{ .label = "Jet follows the mouse", .kind = .{ .toggle = &settings.mouse_jet } },
    .{ .label = "Manual dogfight controls", .kind = .{ .toggle = &settings.expert_jet } },
    .{ .label = "Field of view", .kind = .{ .slider = .{ .ptr = &settings.fov, .min = 70, .max = 110, .step = 1, .fmt = .degrees } } },
    .{ .label = "Crosshair", .kind = .{ .choice = .{ .ptr = &settings.crosshair_style, .names = &settings.crosshair_styles } } },
    .{ .label = "Crosshair colour", .kind = .{ .choice = .{ .ptr = &settings.crosshair_color, .names = &settings.crosshair_names, .swatch = true } } },
    .{ .label = "Crosshair size", .kind = .{ .slider = .{ .ptr = &settings.crosshair_size, .min = 0.6, .max = 1.6, .step = 0.05, .fmt = .times } } },
    .{ .label = "Head bob", .kind = .{ .toggle = &settings.head_bob } },
    .{ .label = "Missile death camera", .kind = .{ .toggle = &settings.missile_cam } },
    .{ .label = "Jetpack third-person camera", .kind = .{ .toggle = &settings.jetpack_third } },
    .{ .label = "Show FPS", .kind = .{ .toggle = &settings.show_fps } },
    .{ .label = "Minimap", .kind = .{ .toggle = &settings.minimap } },
    .{ .label = "Show hints again", .kind = .hints },
};

const controller = [_]Item{
    .{ .label = "Look sensitivity", .kind = .{ .slider = .{ .ptr = &settings.stick_sens, .min = 0.3, .max = 2.5, .step = 0.05, .fmt = .times } } },
    .{ .label = "Aim assist", .kind = .{ .slider = .{ .ptr = &settings.aim_assist, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Progressive aim", .kind = .{ .toggle = &settings.progressive_aim } },
    .{ .label = "Vibration", .kind = .{ .toggle = &settings.vibration } },
    .{ .label = "Vibration strength", .kind = .{ .slider = .{ .ptr = &settings.vibration_strength, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } }, .preview = true },
};

fn zoneRow(label: [:0]const u8, ptr: *f32, max: f32) Item {
    return .{ .label = label, .kind = .{ .slider = .{ .ptr = ptr, .min = -0.01, .max = max, .step = 0.01, .fmt = .zone } } };
}

fn curveRow(label: [:0]const u8, ptr: *f32) Item {
    return .{ .label = label, .kind = .{ .slider = .{ .ptr = ptr, .min = 1, .max = 3, .step = 0.1, .fmt = .curve } } };
}

const sticks = [_]Item{
    zoneRow("Left stick deadzone", &settings.move_deadzone, 0.3),
    curveRow("Left stick curve", &settings.left_curve),
    zoneRow("Right stick deadzone", &settings.deadzone, 0.3),
    curveRow("Right stick curve", &settings.right_curve),
    zoneRow("LT deadzone", &settings.lt_deadzone, 0.3),
    curveRow("LT curve", &settings.lt_curve),
    zoneRow("RT deadzone", &settings.rt_deadzone, 0.3),
    curveRow("RT curve", &settings.rt_curve),
    zoneRow("Trigger fire point", &settings.fire_point, 0.9),
};

const map_detail = Item{
    .label = "Map detail",
    .custom = !assets.mobile,
    .kind = .{ .choice = .{ .ptr = &settings.map_detail, .names = &settings.map_detail_names } },
    .note = "Applies on next map load",
};

const surface_detail = Item{
    .label = "Surface detail",
    .custom = true,
    .kind = .{ .toggle = &settings.surface_detail },
    .note = "Applies on next map load",
};

const graphics_desktop = [_]Item{
    .{ .label = "Quality", .kind = .preset, .note = "Detail applies on map load, AA on restart" },
    .{ .label = "Render scale", .kind = .{ .slider = .{ .ptr = &settings.render_scale, .min = 0.5, .max = 1, .step = 0.05, .fmt = .percent } }, .custom = true },
    map_detail,
    surface_detail,
    .{ .label = "Soft shadows", .kind = .{ .toggle = &settings.soft_shadows }, .custom = true },
    .{ .label = "View distance", .kind = .{ .slider = .{ .ptr = &settings.view_dist, .min = 0.4, .max = 1.5, .step = 0.05, .fmt = .percent } }, .custom = true },
    .{ .label = "Effects", .kind = .{ .choice = .{ .ptr = &settings.effects, .names = &settings.effects_names } }, .custom = true },
    .{ .label = "Anti-aliasing", .custom = true, .kind = .{ .toggle = &settings.msaa }, .note = "Applies on restart" },
    .{ .label = "VSync", .kind = .{ .toggle = &settings.vsync } },
    .{ .label = "Fullscreen", .kind = .{ .toggle = &settings.fullscreen } },
    .{ .label = "Benchmark", .kind = .bench },
};

const graphics_mobile = [_]Item{
    .{ .label = "Quality", .kind = .preset },
    .{ .label = "Render scale", .kind = .{ .slider = .{ .ptr = &settings.render_scale, .min = 0.5, .max = 1, .step = 0.05, .fmt = .percent } }, .custom = true },
    map_detail,
    .{ .label = "Soft shadows", .kind = .{ .toggle = &settings.soft_shadows }, .custom = true },
    .{ .label = "View distance", .kind = .{ .slider = .{ .ptr = &settings.view_dist, .min = 0.4, .max = 1.5, .step = 0.05, .fmt = .percent } }, .custom = true },
    .{ .label = "Benchmark", .kind = .bench },
};

const audio = [_]Item{
    .{ .label = "Master volume", .kind = .{ .slider = .{ .ptr = &settings.master, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Effects", .kind = .{ .slider = .{ .ptr = &settings.sfx, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Interface", .kind = .{ .slider = .{ .ptr = &settings.ui, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
};

const touch = [_]Item{
    .{ .label = "Button size", .kind = .{ .slider = .{ .ptr = &settings.touch_size, .min = 0.7, .max = 1.4, .step = 0.05, .fmt = .times } } },
    .{ .label = "Button opacity", .kind = .{ .slider = .{ .ptr = &settings.touch_opacity, .min = 0.3, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Look sensitivity", .kind = .{ .slider = .{ .ptr = &settings.touch_look, .min = 0.3, .max = 2.5, .step = 0.05, .fmt = .times } } },
    .{ .label = "Aim sensitivity", .kind = .{ .slider = .{ .ptr = &settings.touch_ads, .min = 0.3, .max = 1.5, .step = 0.05, .fmt = .times } } },
    .{ .label = "Aim assist", .kind = .{ .slider = .{ .ptr = &settings.touch_assist, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Third-person camera", .kind = .{ .toggle = &settings.third_person } },
    .{ .label = "Auto accelerate", .kind = .{ .toggle = &settings.touch_auto_gas } },
    .{ .label = "Race steering stick", .kind = .{ .toggle = &settings.race_stick } },
    .{ .label = "Edit touch layout", .kind = .edit_touch },
    .{ .label = "Reset touch layout", .kind = .reset_touch },
};

const touch_gyro = touch ++ [_]Item{
    .{ .label = "Gyro aim", .kind = .{ .choice = .{ .ptr = &settings.gyro_mode, .names = &gyro.modes } } },
    .{ .label = "Gyro sensitivity", .kind = .{ .slider = .{ .ptr = &settings.gyro_sens, .min = 0.3, .max = 3, .step = 0.05, .fmt = .times } } },
    .{ .label = "Invert gyro", .kind = .{ .toggle = &settings.gyro_invert } },
};

const drone_flight = [_]Item{
    .{ .label = "Climb where you look", .kind = .{ .toggle = &dronecfg.v.climb_look } },
    .{ .label = "Look smoothing", .kind = .{ .slider = .{ .ptr = &dronecfg.v.smoothing, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Stick size", .kind = .{ .slider = .{ .ptr = &dronecfg.v.stick_size, .min = 0.7, .max = 1.4, .step = 0.05, .fmt = .times } } },
    .{ .label = "Stick opacity", .kind = .{ .slider = .{ .ptr = &dronecfg.v.stick_opacity, .min = 0.2, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Left stick sensitivity", .kind = .{ .slider = .{ .ptr = &dronecfg.v.move_sens, .min = 0.4, .max = 2, .step = 0.05, .fmt = .times } } },
    .{ .label = "Right stick sensitivity", .kind = .{ .slider = .{ .ptr = &dronecfg.v.look_sens, .min = 0.3, .max = 2.5, .step = 0.05, .fmt = .times } } },
    .{ .label = "Motor volume", .kind = .{ .slider = .{ .ptr = &dronecfg.v.motor, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Wind volume", .kind = .{ .slider = .{ .ptr = &dronecfg.v.wind, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Surroundings volume", .kind = .{ .slider = .{ .ptr = &dronecfg.v.ambient, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Show speed", .kind = .{ .toggle = &dronecfg.v.show_speed } },
    .{ .label = "Show height", .kind = .{ .toggle = &dronecfg.v.show_height } },
    .{ .label = "Show signal", .kind = .{ .toggle = &dronecfg.v.show_signal } },
    .{ .label = "Show battery", .kind = .{ .toggle = &dronecfg.v.show_battery } },
    .{ .label = "Show map in matches", .kind = .{ .toggle = &dronecfg.v.show_map } },
    .{ .label = "Replay after a round", .kind = .{ .toggle = &dronecfg.v.replays } },
    .{ .label = "Title screen", .kind = .{ .toggle = &dronecfg.v.title } },
};

const drone_camera = [_]Item{
    .{ .label = "Field of view", .kind = .{ .slider = .{ .ptr = &dronecfg.v.fov, .min = 70, .max = 105, .step = 1, .fmt = .degrees } } },
    .{ .label = "Lens distortion", .kind = .{ .slider = .{ .ptr = &dronecfg.v.distortion, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Rolling shutter", .kind = .{ .slider = .{ .ptr = &dronecfg.v.rolling, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Vibration", .kind = .{ .slider = .{ .ptr = &dronecfg.v.vibration, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Auto exposure", .kind = .{ .slider = .{ .ptr = &dronecfg.v.exposure, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Noise", .kind = .{ .slider = .{ .ptr = &dronecfg.v.noise, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Compression blocks", .kind = .{ .slider = .{ .ptr = &dronecfg.v.blocks, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Motion blur", .kind = .{ .slider = .{ .ptr = &dronecfg.v.blur, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
    .{ .label = "Lean in turns", .kind = .{ .slider = .{ .ptr = &dronecfg.v.bank, .min = 0, .max = 1, .step = 0.05, .fmt = .percent } } },
};

const Tab = struct {
    name: [:0]const u8,
    icon: theme.Icon,
    items: []const Item,
    buttons: bool = false,
    keys: bool = false,
};

const max_rows = drone_flight.len;
const max_tabs = 7;
const card_side = 36;

pub var showing = false;

pub const Menu = struct {
    open: bool = false,
    t: f32 = 0,
    tab: usize = 0,
    sel: usize = 0,
    glow: [max_rows]f32 = @splat(0),
    knob: [max_rows]f32 = @splat(0),
    drag: ?usize = null,
    hold: f32 = 0,
    hold_dir: i32 = 0,
    vhold: f32 = 0,
    vhold_dir: i32 = 0,
    mouse_last: rl.Vector2 = .{},
    using_mouse: bool = true,
    pressed_footer: ?u8 = null,
    flash: f32 = 0,
    touch_enabled: bool = false,
    stick_ready: bool = false,
    show_update: bool = false,

    pub fn show(m: *Menu) void {
        m.open = true;
        m.stick_ready = false;
        m.sel = 0;
        m.drag = null;
        m.mouse_last = rl.GetMousePosition();

        const tabs = tabsFor(m.touch_enabled);
        m.tab = @min(m.tab, tabs.len - 1);
        bindmenu.enter();

        for (tabs[m.tab].items, 0..) |it, i| {
            if (i < max_rows) m.knob[i] = if (it.kind == .toggle and it.kind.toggle.*) 1 else 0;
        }
    }

    pub fn close(m: *Menu) void {
        if (m.open) sound.ui(.back);

        m.open = false;
        m.drag = null;
        settings.save();
        dronecfg.save();
    }

    pub fn wantsOpen(m: *Menu, pad: ?c_int) bool {
        _ = m;

        if (rl.IsKeyPressed(rl.KEY_TAB) or rl.IsKeyPressed(rl.KEY_O)) return true;

        if (pad) |id| {
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_LEFT)) return true;
        }

        if (rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) {
            const b = gearRect();

            return rl.CheckCollisionPointRec(rl.GetMousePosition(), b);
        }

        return false;
    }

    pub fn update(m: *Menu, dt: f32, pad: ?c_int) void {
        defer showing = m.open;
        if (m.show_update) updater.tick();

        m.t = std.math.clamp(m.t + (if (m.open) dt else -dt) * 6, 0, 1);
        m.flash = @max(0, m.flash - dt * 2.5);

        const tabs = tabsFor(m.touch_enabled);

        m.tab = @min(m.tab, tabs.len - 1);

        const items = tabs[m.tab].items;
        const rows = @min(items.len, max_rows);

        for (0..max_rows) |i| {
            const want: f32 = if (i < rows and i == m.sel) 1 else 0;
            const on: f32 = if (i < rows and items[i].kind == .toggle and items[i].kind.toggle.*) 1 else 0;

            m.glow[i] += (want - m.glow[i]) * @min(1, dt * 16);
            m.knob[i] += (on - m.knob[i]) * @min(1, dt * 18);
        }

        if (!m.open) return;

        const keys_page = tabs[m.tab].keys;

        if (keys_page and bindmenu.busy()) {
            const cancel = rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK) or (if (pad) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT) else false);
            const l = layout(tabs, m.tab);

            bindmenu.update(l.rows, l.s, .{ .cancel = cancel }, pad, dt);

            return;
        }

        const back = rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK) or (!keys_page and rl.IsKeyPressed(rl.KEY_BACKSPACE)) or (if (pad) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT) else false);

        if (back) {
            m.close();

            return;
        }

        var tab_dir: i32 = 0;

        if (rl.IsKeyPressed(rl.KEY_E) or rl.IsKeyPressed(rl.KEY_PAGE_DOWN)) tab_dir = 1;
        if (rl.IsKeyPressed(rl.KEY_Q) or rl.IsKeyPressed(rl.KEY_PAGE_UP)) tab_dir = -1;

        if (pad) |id| {
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) tab_dir = 1;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) tab_dir = -1;
        }

        if (tab_dir != 0) m.setTab(@intCast(@mod(@as(i32, @intCast(m.tab)) + tab_dir, @as(i32, @intCast(tabs.len)))));

        var vert: i32 = 0;
        var horiz: i32 = 0;
        var activate = rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE);

        if (rl.IsKeyDown(rl.KEY_DOWN) or rl.IsKeyDown(rl.KEY_S)) vert = 1;
        if (rl.IsKeyDown(rl.KEY_UP) or rl.IsKeyDown(rl.KEY_W)) vert = -1;
        if (rl.IsKeyDown(rl.KEY_RIGHT) or rl.IsKeyDown(rl.KEY_D)) horiz = 1;
        if (rl.IsKeyDown(rl.KEY_LEFT) or rl.IsKeyDown(rl.KEY_A)) horiz = -1;

        if (pad) |id| {
            const sx = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);
            const sy = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y);

            if (@abs(sx) < 0.3 and @abs(sy) < 0.3) m.stick_ready = true;

            const live = m.stick_ready;

            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN) or (live and sy > 0.55)) vert = 1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP) or (live and sy < -0.55)) vert = -1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (live and sx > 0.55)) horiz = 1;
            if (rl.IsGamepadButtonDown(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (live and sx < -0.55)) horiz = -1;

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) activate = true;

            if (!keys_page and rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) {
                sound.ui(.click);
                resetAll();
                m.flash = 1;
            }
        }

        if (vert != 0 or horiz != 0) m.using_mouse = false;

        if (tabs[m.tab].keys) {
            const l = layout(tabs, m.tab);
            const face = if (pad) |id| [2]bool{ rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT), rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_UP) } else [2]bool{ false, false };

            if (m.mouseHead(tabs, l)) return;

            bindmenu.update(l.rows, l.s, .{
                .vert = if (repeat(&m.vhold, &m.vhold_dir, vert, dt)) vert else 0,
                .horiz = if (repeat(&m.hold, &m.hold_dir, horiz, dt)) horiz else 0,
                .activate = activate and tab_dir == 0,
                .clear = face[0] or rl.IsKeyPressed(rl.KEY_DELETE) or rl.IsKeyPressed(rl.KEY_BACKSPACE),
                .reset = face[1],
            }, pad, dt);

            return;
        }

        if (repeat(&m.vhold, &m.vhold_dir, vert, dt)) {
            const choices = rows + @intFromBool(m.show_update);
            m.sel = @intCast(@mod(@as(i32, @intCast(m.sel)) + vert, @as(i32, @intCast(choices))));
        }

        const step = repeat(&m.hold, &m.hold_dir, horiz, dt);
        if (m.sel < rows) {
            if (step and items[m.sel].kind != .bench) adjust(items[m.sel], horiz);
            if (activate) adjust(items[m.sel], 1);
        } else if (activate and m.show_update) {
            updater.press();
        }

        m.mouse(items[0..rows]);
    }

    fn setTab(m: *Menu, tab: usize) void {
        sound.ui(.click);

        m.tab = tab;
        m.sel = 0;
        m.drag = null;
        bindmenu.enter();

        const items = tabsFor(m.touch_enabled)[tab].items;

        for (0..max_rows) |i| {
            m.knob[i] = if (i < items.len and items[i].kind == .toggle and items[i].kind.toggle.*) 1 else 0;
        }
    }

    fn mouseHead(m: *Menu, tabs: []const Tab, l: Layout) bool {
        if (!rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) return false;

        const mp = rl.GetMousePosition();

        for (l.tabs[0..tabs.len], 0..) |r, i| {
            if (!rl.CheckCollisionPointRec(mp, kit.hit(r))) continue;

            m.setTab(i);

            return true;
        }

        if (m.show_update and rl.CheckCollisionPointRec(mp, kit.hit(l.update))) {
            m.sel = l.items.len;
            updater.press();

            return true;
        }

        if (rl.CheckCollisionPointRec(mp, kit.hit(l.back))) {
            m.close();

            return true;
        }

        if (rl.CheckCollisionPointRec(mp, kit.hit(l.reset))) {
            sound.ui(.click);
            resetAll();
            m.flash = 1;

            return true;
        }

        return false;
    }

    fn mouse(m: *Menu, items: []const Item) void {
        const mp = rl.GetMousePosition();
        const moved = mp.x != m.mouse_last.x or mp.y != m.mouse_last.y;
        const click = rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT);
        const down = rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT);
        const tabs = tabsFor(m.touch_enabled);
        const l = layout(tabs, m.tab);

        m.mouse_last = mp;

        if (moved or click) m.using_mouse = true;

        if (!down) m.drag = null;

        if (m.show_update and rl.CheckCollisionPointRec(mp, kit.hit(l.update)) and moved and m.drag == null) m.sel = items.len;

        if (m.mouseHead(tabs, l)) return;

        for (items, 0..) |it, i| {
            const row = rowSlot(l, i);

            if (moved and m.drag == null and rl.CheckCollisionPointRec(mp, row)) m.sel = i;

            if (click and rl.CheckCollisionPointRec(mp, row)) {
                m.sel = i;

                switch (it.kind) {
                    .slider => m.drag = i,
                    .toggle, .reset_touch, .edit_touch, .bench, .hints => adjust(it, 1),
                    .choice, .preset => {
                        const c = controlRect(l, i);

                        adjust(it, if (mp.x < c.x + c.width / 2) -1 else 1);
                    },
                }
            }
        }

        if (m.drag) |i| {
            const it = items[i];
            const s = it.kind.slider;
            const track = sliderTrack(l, i);
            const f = std.math.clamp((mp.x - track.x) / track.width, 0, 1);
            const raw = s.min + (s.max - s.min) * f;

            const next = std.math.clamp(@round(raw / s.step) * s.step, s.min, s.max);

            if (it.preview and next != s.ptr.*) haptics.play(.preview, 1);

            s.ptr.* = next;

            if (it.custom) settings.preset = .custom;
        }
    }

    pub fn drawGear(m: *const Menu, pad: bool) void {
        if (m.t > 0.99) return;

        pauseButton(1, .gear, "SETTINGS", if (pad) "Y" else "Tab", m.t);
    }

    pub fn draw(m: *const Menu, pad: bool) void {
        if (m.t <= 0.001) return;

        const v = theme.view();
        const tabs = tabsFor(m.touch_enabled);
        const tab = tabs[m.tab];
        const l = layout(tabs, m.tab);
        const e = ease(m.t);

        kit.fill(.{ .x = 0, .y = 0, .width = v.w, .height = v.h }, kit.dusk, 0.66 * e);

        rlgl.rlPushMatrix();
        defer rlgl.rlPopMatrix();

        rlgl.rlTranslatef(0, (1 - e) * 24 * l.s, 0);
        art.glassCard(l.card, l.s, e);
        art.settingsTitle(l.card, l.s, e);
        m.drawHead(l, tabs, e);

        if (tab.keys) bindmenu.draw(l.rows, l.s, e);

        for (tab.items[0..@min(tab.items.len, max_rows)], 0..) |it, i| m.drawRow(l, it, i, e);

        if (theme.pad_live and tab.buttons) buttonLayout(l, e);

        footer(l, e, if (tab.keys) bindmenu.hints() else if (pad) &pad_hints else &key_hints);
    }

    fn drawHead(m: *const Menu, l: Layout, tabs: []const Tab, e: f32) void {
        const s = l.s;
        const done: [:0]const u8 = if (m.flash > 0) "DONE" else "RESET ALL";

        art.action(l.back, s, "", .{ .icon = .close, .hover = kit.hovering(kit.hit(l.back)) }, e);
        if (m.show_update) {
            const hit = kit.hit(l.update);
            const progress = updater.progress();
            var label_buf: [24]u8 = undefined;
            const label = if (progress) |fraction|
                std.fmt.bufPrintSentinel(&label_buf, "DOWNLOAD {d}%", .{@as(u8, @intFromFloat(fraction * 100))}, 0) catch updater.label()
            else
                updater.label();
            art.action(l.update, s, label, .{
                .icon = .refresh,
                .on = m.sel == l.items.len,
                .hover = kit.hovering(hit),
            }, e);
            if (progress) |fraction| {
                var track: rl.Rectangle = .{ .x = l.update.x + 11 * s, .y = l.update.y + l.update.height - 6 * s, .width = l.update.width - 22 * s, .height = @max(1, 2.5 * s) };
                kit.pill(track, kit.line, e);
                track.width *= fraction;
                if (track.width > 0) kit.pill(track, kit.mint, e);
            }
        }

        for (tabs, l.tabs[0..tabs.len], 0..) |tab, r, i| {
            art.tab(r, s, tab.name, .{ .icon = tab.icon, .on = i == m.tab, .hover = kit.hovering(r), .fit = l.fit }, e);
        }

        frame.divider(l.reset.x - 22 * s, l.reset.y + l.reset.height / 2, 40 * s, s, e);
        art.action(l.reset, s, done, .{ .icon = .rotate, .hover = kit.hovering(kit.hit(l.reset)) }, e);
        art.sectionLine(l.card.x + card_side * s, l.card.x + l.card.width - card_side * s, l.card.y + 198 * s, s, e);
    }

    fn drawRow(m: *const Menu, l: Layout, it: Item, i: usize, e: f32) void {
        const s = l.s;
        const row = rowRect(l, i);
        const right = row.x + row.width;
        const cy = row.y + row.height / 2;
        const c = controlRect(l, i);
        const x = row.x + 25 * s;
        const room = c.x - x - 12 * s;
        const cream = theme.fade(art.paper, e);

        art.lane(row, s, m.glow[i], (i % l.per) % 2 == 1, e);

        if (it.note) |note| {
            frame.text(theme.bold, it.label, x, cy - 10 * s, 20 * s, room, cream);
            frame.text(theme.body, note, x, cy + 12 * s, 14 * s, room, theme.fade(kit.muted, e));
        } else {
            frame.text(theme.bold, it.label, x, cy, 20 * s, room, cream);
        }

        switch (it.kind) {
            .slider => |sl| {
                const f = std.math.clamp((sl.ptr.* - sl.min) / (sl.max - sl.min), 0, 1);
                const mid = right - 50 * s;
                var buf: [24]u8 = undefined;
                const label = switch (sl.fmt) {
                    .percent => std.fmt.bufPrintSentinel(&buf, "{d}%", .{@as(i32, @intFromFloat(@round(sl.ptr.* * 100)))}, 0),
                    .times => std.fmt.bufPrintSentinel(&buf, "{d:.2}x", .{sl.ptr.*}, 0),
                    .zone => if (sl.ptr.* < -0.005) std.fmt.bufPrintSentinel(&buf, "Auto", .{}, 0) else std.fmt.bufPrintSentinel(&buf, "{d}%", .{@as(i32, @intFromFloat(@round(@max(0, sl.ptr.*) * 100)))}, 0),
                    .curve => if (sl.ptr.* < 1.05) std.fmt.bufPrintSentinel(&buf, "Linear", .{}, 0) else std.fmt.bufPrintSentinel(&buf, "{d:.1}", .{sl.ptr.*}, 0),
                    .degrees => std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(i32, @intFromFloat(@round(sl.ptr.*)))}, 0),
                } catch "";

                art.settingSlider(sliderTrack(l, i), f, m.drag != null and m.drag.? == i, s, e);
                frame.divider(right - 98 * s, cy, 36 * s, s, e);

                if (sl.fmt == .degrees) {
                    const w = frame.width(theme.bold, label, 19 * s);
                    const start = mid - (w + 12 * s) / 2;

                    frame.text(theme.bold, label, start, cy, 19 * s, w + s, cream);
                    rl.DrawRing(v2(start + w + 8 * s, cy - 5.5 * s), 2.2 * s, 4.8 * s, 0, 360, 20, cream);
                } else {
                    frame.centred(theme.bold, label, mid, cy, 19 * s, 84 * s, cream);
                }
            },
            .toggle => art.settingToggle(right - 25 * s, cy, m.knob[i], s, e),
            .choice, .preset => {
                const ends = [2]f32{ c.x + 19 * s, c.x + c.width - 19 * s };
                const preset = it.kind == .preset;
                const index: usize = if (preset) @backingInt(settings.preset) else it.kind.choice.ptr.*;
                const count: usize = if (preset) 3 else it.kind.choice.names.len;
                const name = if (preset) settings.preset_names[index] else it.kind.choice.names[@min(index, count - 1)];
                const swatch: ?rl.Color = if (!preset and it.kind.choice.swatch) settings.crosshairColor() else null;

                for (ends, 0..) |ax, side| {
                    const live = !preset or (if (side == 0) index > 0 else index + 1 < count);
                    const box: rl.Rectangle = .{ .x = ax - 19 * s, .y = cy - 19 * s, .width = 38 * s, .height = 38 * s };

                    art.settingArrow(ax, cy, s, side == 1, live and kit.hovering(box), if (live) e else 0.35 * e);
                }

                art.choice((ends[0] + ends[1]) / 2, cy, ends[1] - ends[0] - 56 * s, name, swatch, index, count, s, e);
            },
            .reset_touch, .edit_touch, .bench, .hints => art.action(c, s, actionWord(it.kind), .{ .hover = kit.hovering(row) }, e),
        }
    }
};

fn actionWord(kind: Kind) [:0]const u8 {
    return switch (kind) {
        .bench => "RUN",
        .edit_touch => "OPEN",
        .hints => if (settings.hints_seen == 0) "READY" else "SHOW",
        else => "RESET",
    };
}

const walking = [_]hud.Spec{
    .{ .s = .{ .raw = .{ .pad = "Left stick", .keys = "" } }, .a = "Move" },
    .{ .s = .{ .raw = .{ .pad = "Right stick", .keys = "" } }, .a = "Look" },
    .{ .s = .{ .one = .foot_fire }, .a = "Shoot" },
    .{ .s = .{ .one = .foot_aim }, .a = "Aim" },
    .{ .s = .{ .one = .foot_jump }, .a = "Jump" },
    .{ .s = .{ .one = .foot_crouch }, .a = "Crouch, slide" },
    .{ .s = .{ .one = .foot_reload }, .a = "Reload" },
    .{ .s = .{ .one = .foot_interact }, .a = "Pick up" },
    .{ .s = .{ .one = .foot_grenade }, .a = "Grenade" },
    .{ .s = .{ .list = &.{ .foot_prev, .foot_next } }, .a = "Switch weapon" },
    .{ .s = binds.pause, .a = "Pause" },
    .{ .s = .{ .one = .foot_parry }, .a = "Parry" },
};

fn buttonLayout(l: Layout, e: f32) void {
    const s = l.s;
    const top = l.rows.y + l.pitch * @as(f32, @floatFromInt(l.per)) + 6 * s;
    const cols: usize = if (l.rows.width > 900 * s) 4 else 2;
    const shown = hud.resolve(walking[0 .. walking.len - @intFromBool(!@import("parry.zig").listed())], true);
    const per_col = (shown.len + cols - 1) / cols;
    const key_h = 34 * s;
    const pitch = 42 * s;
    const head = 48 * s;
    const box: rl.Rectangle = .{ .x = l.rows.x, .y = top, .width = l.rows.width, .height = head + pitch * @as(f32, @floatFromInt(per_col)) + 6 * s };
    const col_w = (box.width - 36 * s) / @as(f32, @floatFromInt(cols));

    frame.stripe(box, s, e);
    frame.text(theme.bold, "BUTTON LAYOUT", box.x + 22 * s, top + 24 * s, 15 * s, box.width, theme.fade(kit.muted, e));

    for (shown, 0..) |ln, i| {
        const x = box.x + 22 * s + @as(f32, @floatFromInt(i / per_col)) * col_w;
        const y = top + head + @as(f32, @floatFromInt(i % per_col)) * pitch;
        const kw = @max(key_h, frame.width(theme.bold, ln.k, 14 * s) + 20 * s);
        const mid = y + key_h / 2;

        frame.cut(.{ .x = x, .y = y, .width = kw, .height = key_h }, 6 * s, theme.fade(kit.line, e));
        frame.centred(theme.bold, ln.k, x + kw / 2, mid, 14 * s, kw, theme.fade(kit.cream, e));
        frame.text(theme.body, ln.a, x + kw + 12 * s, mid, 15 * s, col_w - kw - 24 * s, theme.fade(kit.cream, e));
    }
}

const key_hints = [_]kit.Hint{
    .{ .key = "Arrows", .label = "Select" },
    .{ .key = "Left / Right", .label = "Adjust" },
    .{ .key = "Enter", .label = "Toggle" },
    .{ .key = "Q / E", .label = "Tabs" },
    .{ .key = "Esc", .label = "Back" },
};

const pad_hints = [_]kit.Hint{
    .{ .key = "D-pad", .label = "Select" },
    .{ .key = "Left / Right", .label = "Adjust" },
    .{ .key = "A", .label = "Toggle" },
    .{ .key = "LB / RB", .label = "Tabs" },
    .{ .key = "X", .label = "Reset" },
    .{ .key = "B", .label = "Back" },
};

fn footer(l: Layout, e: f32, items: []const kit.Hint) void {
    if (!theme.view().keyed()) return;

    frame.hints(l.card.x + l.card.width / 2, l.card.y + l.card.height - 36 * l.s, l.card.width - 250 * l.s, l.s, items, e);
}

fn repeat(timer: *f32, last: *i32, dir: i32, dt: f32) bool {
    if (dir == 0) {
        timer.* = 0;
        last.* = 0;

        return false;
    }

    if (dir != last.*) {
        last.* = dir;
        timer.* = -0.32;

        return true;
    }

    timer.* += dt;

    if (timer.* >= 0.07) {
        timer.* = 0;

        return true;
    }

    return false;
}

fn adjust(it: Item, dir: i32) void {
    sound.ui(.hover);

    switch (it.kind) {
        .slider => |s| {
            s.ptr.* = std.math.clamp(@round((s.ptr.* + s.step * @as(f32, @floatFromInt(dir))) / s.step) * s.step, s.min, s.max);
        },
        .toggle => |b| {
            b.* = !b.*;

            if (b == &settings.parkour) binds.set.wheelWeapons(!settings.parkour);

            if (b == &settings.vibration and b.*) haptics.play(.preview, 1);
        },
        .choice => |c| {
            const n: i32 = @intCast(c.names.len);

            c.ptr.* = @intCast(@mod(@as(i32, c.ptr.*) + dir, n));
        },
        .preset => {
            const cur: i32 = @backingInt(settings.preset);
            const next: i32 = if (settings.preset == .custom) (if (dir > 0) 2 else 1) else @mod(cur + dir, 3);

            settings.applyPreset(@fromBackingInt(@intCast(next)));
        },
        .bench => {
            settings.save();
            bench.request();
        },
        .hints => settings.hints_seen = 0,
        .edit_touch => @import("touchedit.zig").run(),
        .reset_touch => {
            settings.touch_size = 1;
            settings.touch_opacity = 1;
            settings.touch_look = 1;
            settings.touch_ads = 0.95;
            settings.touch_assist = 0.5;
        },
    }

    if (it.preview) haptics.play(.preview, 1);

    if (it.custom) settings.preset = .custom;
}

fn resetAll() void {
    settings.reset();

    if (dronemode.active) dronecfg.reset();
}

const tab_gameplay: Tab = .{ .name = "GAMEPLAY", .icon = .gamepad_solid, .items = &gameplay };
const tab_keys: Tab = .{ .name = "KEYS", .icon = .mouse, .items = &.{}, .keys = true };
const tab_controller: Tab = .{ .name = "CONTROLLER", .icon = .gamepad, .items = &controller, .buttons = true };
const tab_sticks: Tab = .{ .name = "STICKS", .icon = .joystick, .items = &sticks };
const tab_graphics: Tab = .{ .name = "GRAPHICS", .icon = .monitor, .items = if (assets.mobile) &graphics_mobile else &graphics_desktop };
const tab_audio: Tab = .{ .name = "AUDIO", .icon = .volume_solid, .items = &audio };
const tab_touch: Tab = .{ .name = "TOUCH", .icon = .pointer, .items = &touch };
const tab_tilt: Tab = .{ .name = "TOUCH", .icon = .pointer, .items = &touch_gyro };
const tab_drone: Tab = .{ .name = "DRONE", .icon = .gamepad_solid, .items = &drone_flight };
const tab_camera: Tab = .{ .name = "CAMERA", .icon = .monitor, .items = &drone_camera };

var tab_list: [max_tabs]Tab = undefined;

fn tabsFor(touch_enabled: bool) []const Tab {
    const keys = !assets.mobile or pads.find() != null;
    const ground = [_]?Tab{ tab_gameplay, if (keys) tab_keys else null, tab_controller, tab_sticks, tab_graphics, tab_audio, if (!touch_enabled) null else if (gyro.present()) tab_tilt else tab_touch };
    const flying = [_]?Tab{ tab_drone, tab_camera, tab_gameplay, if (keys) tab_keys else null, tab_graphics, tab_audio, if (touch_enabled) tab_touch else null };
    var n: usize = 0;

    for (if (dronemode.active) &flying else &ground) |entry| {
        tab_list[n] = entry orelse continue;
        n += 1;
    }

    return tab_list[0..n];
}

fn ease(t: f32) f32 {
    const k = 1 - t;

    return 1 - k * k * k;
}

fn shift(r: rl.Rectangle, dy: f32) rl.Rectangle {
    return .{ .x = r.x, .y = r.y + dy, .width = r.width, .height = r.height };
}

const Layout = struct {
    s: f32,
    card: rl.Rectangle,
    tabs: [max_tabs]rl.Rectangle,
    fit: f32,
    reset: rl.Rectangle,
    back: rl.Rectangle,
    update: rl.Rectangle,
    rows: rl.Rectangle,
    items: []const Item,
    per: usize,
    pitch: f32,
};

fn layout(tabs: []const Tab, at: usize) Layout {
    const v = theme.view();
    const inset = theme.safeInsets();
    const tall = v.h - inset[1] - inset[3];
    const body = 642;
    const margin = 40;
    const foot: f32 = if (v.keyed()) 84 else 66;
    const s = @min(v.w / 1614, tall / (body + foot + margin));
    const below = std.math.clamp(tall - (body + margin) * s, foot * s, 174 * s);
    const left = @max(43 * s, v.left);
    const right = v.w - @max(43 * s, v.w - v.right);
    const wide = @min(right - left, 1760 * s);
    const high = body * s + below;
    const card: rl.Rectangle = .{ .x = @round((left + right - wide) / 2), .y = @round(inset[1] + (tall - high) * 0.37), .width = @round(wide), .height = @round(high) };
    const edge = card.x + card.width - card_side * s;
    const reset_w = 77 * s + frame.width(theme.bold, "RESET ALL", 17 * s);
    const reset: rl.Rectangle = .{ .x = edge - reset_w, .y = card.y + 123 * s, .width = reset_w, .height = 50 * s };
    const start = card.x + card_side * s;
    const strip = reset.x - 52 * s - start;
    const count: f32 = @floatFromInt(tabs.len);
    const between = 3 * s;
    var content: f32 = 0;
    var words: [max_tabs]f32 = @splat(0);

    for (tabs, 0..) |tab, i| {
        words[i] = frame.tabWidth(s, tab.name, true);
        content += words[i];
    }

    const spare = strip - between * (count - 1);
    const fit = @min(1, (spare - 44 * s * count) / content);
    const padding = (spare - content * fit) / count;
    var rects: [max_tabs]rl.Rectangle = @splat(.{ .x = 0, .y = 0, .width = 0, .height = 0 });
    var x = start;

    for (0..tabs.len) |i| {
        const w = words[i] * fit + padding;

        rects[i] = .{ .x = x, .y = card.y + 120 * s, .width = w, .height = 56 * s };
        x += w + between;
    }

    const back: rl.Rectangle = .{ .x = edge - 50 * s, .y = card.y + 28 * s, .width = 50 * s, .height = 52 * s };
    const update_w = 240 * s;
    const update_gap = @max(12 * s, (kit.reach(v) - back.width) / 2 + 4 * s);
    const items = tabs[at].items[0..@min(tabs[at].items.len, max_rows)];
    const per = (items.len + 1) / 2;
    const row_start = 224;
    const row_room = if (v.touch and !v.keyed()) card.height - (row_start + 55) * s else if (tabs[at].keys) 418 * s + below - foot * s else 418 * s;

    return .{
        .s = s,
        .card = card,
        .tabs = rects,
        .fit = fit,
        .reset = reset,
        .back = back,
        .update = .{ .x = back.x - update_gap - update_w, .y = back.y, .width = update_w, .height = back.height },
        .rows = .{ .x = card.x + card_side * s, .y = card.y + row_start * s, .width = card.width - 2 * card_side * s, .height = row_room },
        .items = items,
        .per = per,
        .pitch = @min(79 * s, row_room / @as(f32, @floatFromInt(@max(1, per)))),
    };
}

fn rowSlot(l: Layout, i: usize) rl.Rectangle {
    const gutter = 33 * l.s;
    const w = (l.rows.width - gutter) / 2;
    const col: f32 = @floatFromInt(i / l.per);

    return .{ .x = l.rows.x + (w + gutter) * col, .y = l.rows.y + l.pitch * @as(f32, @floatFromInt(i % l.per)), .width = w, .height = l.pitch };
}

fn rowRect(l: Layout, i: usize) rl.Rectangle {
    const slot = rowSlot(l, i);
    const shown = slot.height - 6 * l.s;

    return .{ .x = slot.x, .y = slot.y + (slot.height - shown) / 2, .width = slot.width, .height = shown };
}

fn controlRect(l: Layout, i: usize) rl.Rectangle {
    const s = l.s;
    const row = rowRect(l, i);
    const end = row.x + row.width;
    const cy = row.y + row.height / 2;

    switch (l.items[i].kind) {
        .slider => {
            const x = sliderTrack(l, i).x - 22 * s;

            return .{ .x = x, .y = row.y, .width = end - x, .height = row.height };
        },
        .toggle => return .{ .x = end - 102 * s, .y = row.y, .width = 77 * s, .height = row.height },
        .choice, .preset => {
            const w = row.width * 0.38 + 38 * s;

            return .{ .x = end - 24 * s - w, .y = row.y, .width = w, .height = row.height };
        },
        .reset_touch, .edit_touch, .bench, .hints => {
            const w = frame.width(theme.bold, actionWord(l.items[i].kind), 15 * s) + 48 * s;

            return .{ .x = end - 25 * s - w, .y = cy - 22 * s, .width = w, .height = 44 * s };
        },
    }
}

fn sliderTrack(l: Layout, i: usize) rl.Rectangle {
    const s = l.s;
    const row = rowRect(l, i);
    const w = row.width * 0.285;

    return .{ .x = row.x + row.width - 128 * s - w, .y = row.y + row.height / 2 - 4.5 * s, .width = w, .height = 9 * s };
}

pub var race_pause = false;

const slot_total = 8;
const resume_slot = 6;
pub const racket_slot = 4;

pub const PauseHead = struct {
    title_cy: f32,
    how_cy: f32,
    rule_y: f32,
    top: f32,
};

pub fn pauseHead(s: f32, u: f32) PauseHead {
    _ = u;

    const h = frame.head(s, "PAUSED", 34 * s, 15 * s);

    return .{ .title_cy = h.title_cy, .how_cy = h.note_cy, .rule_y = h.rule_y, .top = h.content };
}

fn pauseRoom() f32 {
    const v = theme.screenView();
    const inset = theme.safeInsets();

    return v.h - inset[1] - inset[3] - 20 * frame.scale();
}

pub const PauseLayout = struct {
    s: f32,
    u: f32,
    card: rl.Rectangle,
    slots: [slot_total]rl.Rectangle,
    controls: ?rl.Rectangle,
    tapped: bool = false,
};

pub fn pauseLayout() PauseLayout {
    const v = theme.view();
    const s = frame.scale();
    const u = frame.unit();
    const top = pauseHead(s, u).top;
    const foot = frame.footPad(s, true);
    const on_court = @import("tennis.zig").active();
    const first_slot = if (race_pause) !@import("net.zig").active else !@import("dronemode.zig").active and !@import("jetmode.zig").active;
    var slots: [slot_total]rl.Rectangle = @splat(.{ .x = 0, .y = 0, .width = 0, .height = 0 });

    if (v.touch and !theme.pad_live) {
        const combat = [_][2]?usize{ .{ resume_slot, null }, .{ 0, 1 }, .{ 2, 3 } };
        const badminton = [_][2]?usize{ .{ resume_slot, 1 }, .{ 0, racket_slot }, .{ 2, 3 } };
        const flying = [_][2]?usize{ .{ resume_slot, 1 }, .{ 2, 3 } };
        const racing = [_][2]?usize{ .{ resume_slot, 0 }, .{ 4, 5 }, .{ 7, 1 }, .{ 2, 3 } };
        const racing_online = [_][2]?usize{ .{ resume_slot, null }, .{ 4, 5 }, .{ 7, 1 }, .{ 2, 3 } };
        const grid: []const [2]?usize = if (race_pause) (if (first_slot) &racing else &racing_online) else if (on_court) &badminton else if (first_slot) &combat else &flying;
        const rows_n: f32 = @floatFromInt(grid.len);
        const fit = @floor((pauseRoom() - top - foot - frame.rowGap() * (rows_n - 1)) / rows_n);
        const tall_touch = @max(@min(frame.rowHeight(), @max(36, fit)), @ceil(kit.reach(v)));
        const pitch = tall_touch + frame.rowGap();
        const w = @max(290 * s, frame.slimWidth(s, &.{ .{ .label = "RESTART" }, .{ .label = "SETTINGS" }, .{ .label = "MAIN MENU" }, .{ .label = "EXIT GAME" }, .{ .label = "HOOD VIEW" }, .{ .label = "LOADOUT" } }) + 2 * u);
        const between = frame.slimGap(s);
        const high = top + pitch * @as(f32, @floatFromInt(grid.len - 1)) + tall_touch + foot;
        const column = 2 * w + between;
        const screen = theme.screenView();
        const inset = theme.safeInsets();
        const spare = @min(660 * s, screen.w - inset[0] - inset[2] - column - 15 * u - 20 * s);
        const listed = if (spare >= 300 * s) spare else 0;
        const card = frame.middle(column + 10 * u + if (listed > 0) listed + 5 * u else 0, high);
        const cx = card.x + 5 * u + column / 2;

        for (grid, 0..) |pair, row| {
            const y = card.y + top + pitch * @as(f32, @floatFromInt(row));
            const left = pair[0].?;

            if (pair[1]) |right| {
                const both = frame.slimRow(2, cx, y, s, w, tall_touch);

                slots[left] = both[0];
                slots[right] = both[1];
            } else {
                slots[left] = frame.slimRow(1, cx, y, s, column, tall_touch)[0];
            }
        }

        const controls: ?rl.Rectangle = if (listed > 0) .{ .x = card.x + column + 10 * u, .y = card.y + top, .width = listed, .height = high - top - foot } else null;

        return .{ .s = s, .u = u, .card = card, .slots = slots, .controls = controls, .tapped = true };
    }

    const combat = [_]usize{ resume_slot, 0, 1, 2, 3 };
    const badminton = [_]usize{ resume_slot, 0, racket_slot, 1, 2, 3 };
    const flying = [_]usize{ resume_slot, 1, 2, 3 };
    const racing = [_]usize{ resume_slot, 0, 4, 5, 7, 1, 2, 3 };
    const racing_online = [_]usize{ resume_slot, 4, 5, 7, 1, 2, 3 };
    const order: []const usize = if (race_pause) (if (first_slot) &racing else &racing_online) else if (on_court) &badminton else if (first_slot) &combat else &flying;
    const between = frame.rowGap();
    const tall = frame.fitRow(pauseRoom() - top - foot, order.len, between, frame.rowHeight(), 36);
    const pitch = tall + between;
    const column = 340 * s;
    const high = pitch * @as(f32, @floatFromInt(order.len)) - between;
    const card = frame.middle((if (race_pause) @as(f32, 1440) else 1200) * s, top + high + foot);

    for (order, 0..) |slot, row| {
        slots[slot] = .{ .x = card.x + 5 * u, .y = card.y + top + pitch * @as(f32, @floatFromInt(row)), .width = column, .height = tall };
    }

    const from = card.x + 5 * u + column + 5 * u;

    return .{
        .s = s,
        .u = u,
        .card = card,
        .slots = slots,
        .controls = .{ .x = from, .y = card.y + top, .width = card.x + card.width - 5 * u - from, .height = high },
    };
}

pub fn pauseSlot(i: usize) rl.Rectangle {
    const l = pauseLayout();
    const r = l.slots[i];

    if (r.width <= 0 or !l.tapped) return r;

    return kit.hit(r);
}

pub fn raceExtraRect(i: usize) rl.Rectangle {
    return pauseSlot(4 + i);
}

pub fn raceLoadoutRect() rl.Rectangle {
    return pauseSlot(7);
}

pub fn onPauseList(p: rl.Vector2) bool {
    var low: rl.Vector2 = .{ .x = std.math.floatMax(f32), .y = std.math.floatMax(f32) };
    var high: rl.Vector2 = .{ .x = 0, .y = 0 };

    for (0..slot_total) |i| {
        if (i == resume_slot) continue;

        const r = pauseSlot(i);

        if (r.width <= 0) continue;

        low = .{ .x = @min(low.x, r.x), .y = @min(low.y, r.y) };
        high = .{ .x = @max(high.x, r.x + r.width), .y = @max(high.y, r.y + r.height) };
    }

    return p.x >= low.x and p.x < high.x and p.y >= low.y and p.y < high.y;
}

pub fn homeRect() rl.Rectangle {
    return pauseSlot(2);
}

pub fn quitRect() rl.Rectangle {
    return pauseSlot(3);
}

pub fn wantsHome(pad: ?c_int) bool {
    if (rl.IsKeyPressed(rl.KEY_M)) return true;

    if (pad) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)) return true;
    }

    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), homeRect());
}

pub fn wantsQuit(pad: ?c_int) bool {
    if (rl.IsKeyPressed(rl.KEY_F10)) return true;

    if (pad) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_LEFT)) return true;
    }

    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), quitRect());
}

pub fn drawQuit(pad: bool, fade: f32) void {
    pauseButton(2, .home, "MAIN MENU", if (pad) "RB" else "M", fade);
    pauseButton(3, .exit, "EXIT GAME", if (pad) "X" else "F10", fade);
}

pub fn drawResume() void {
    pauseFace(resume_slot, .play, "RESUME", if (theme.pad_live) "Start" else "Esc", true, 1);
}

pub fn drawBadminton(pad: bool, fade: f32) void {
    var buf: [32]u8 = undefined;
    const name = settings.badminton_rackets[settings.badminton_racket];
    const label = std.fmt.bufPrintSentinel(&buf, "RACKET  {s}", .{name}, 0) catch unreachable;
    pauseButton(0, .camera, if (settings.badminton_third) "FIRST PERSON" else "THIRD PERSON", binds.key(.court_camera, pad), fade);
    pauseButton(racket_slot, .swap, label, if (pad) "L3" else "G", fade);
}

pub fn pauseButton(slot: usize, icon: theme.Icon, label: [:0]const u8, hint: [:0]const u8, fade: f32) void {
    pauseFace(slot, icon, label, hint, false, std.math.clamp(1 - fade, 0, 1));
}

fn pauseFace(slot: usize, icon: theme.Icon, label: [:0]const u8, hint: [:0]const u8, primary: bool, a: f32) void {
    const l = pauseLayout();
    const r = l.slots[slot];

    if (r.width <= 0 or a <= 0.001) return;

    const keyed = theme.view().keyed();

    frame.slim(r, l.s, label, .{ .icon = icon, .key = if (keyed) hint else "", .primary = primary, .hover = kit.hovering(pauseSlot(slot)), .list = true }, a);
}

pub fn gearRect() rl.Rectangle {
    return pauseSlot(1);
}

pub const Leaving = enum { quit, home };

pub const Answer = enum { none, stay, leave };

pub const Confirm = struct {
    what: ?Leaving = null,
    yes: bool = false,
    t: f32 = 0,
    stick_ready: bool = false,

    pub fn ask(c: *Confirm, what: Leaving) void {
        c.* = .{ .what = what };
    }

    pub fn update(c: *Confirm, dt: f32, pad: ?c_int) Answer {
        if (c.what == null) return .none;

        c.t = @min(1, c.t + dt * 7);

        var back = rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK) or rl.IsKeyPressed(rl.KEY_BACKSPACE);
        var go = rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE);

        if (rl.IsKeyPressed(rl.KEY_LEFT) or rl.IsKeyPressed(rl.KEY_A)) c.yes = false;
        if (rl.IsKeyPressed(rl.KEY_RIGHT) or rl.IsKeyPressed(rl.KEY_D)) c.yes = true;

        if (pad) |id| {
            const sx = rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X);

            if (@abs(sx) < 0.3) c.stick_ready = true;

            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT) or (c.stick_ready and sx < -0.55)) c.yes = false;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT) or (c.stick_ready and sx > 0.55)) c.yes = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) go = true;
            if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_MIDDLE_RIGHT)) back = true;
        }

        const l = confirmLayout();

        const stay = kit.hit(l.stay);
        const leave = kit.hit(l.leave);

        if (theme.pointer.moved and theme.pointer.over(stay)) c.yes = false;
        if (theme.pointer.moved and theme.pointer.over(leave)) c.yes = true;

        if (theme.press(theme.tag("confirm", 0), stay)) back = true;

        if (theme.press(theme.tag("confirm", 1), leave)) {
            c.yes = true;
            go = true;
        }

        if (back or (go and !c.yes)) {
            c.what = null;

            return .stay;
        }

        return if (go) .leave else .none;
    }

    pub fn draw(c: Confirm, pad: bool) void {
        const what = c.what orelse return;
        const v = theme.view();
        const l = confirmLayout();
        const s = l.s;
        const e = ease(c.t);
        const lift = (1 - e) * 24 * s;
        const title: [:0]const u8 = if (what == .quit) "QUIT GAME?" else "LEAVE MATCH?";
        const accept: [:0]const u8 = if (what == .quit) "QUIT" else "LEAVE";
        const p = shift(l.panel, lift);

        frame.dim(e);
        frame.dialog(p, s, e);
        _ = frame.title(l.left + frame.unit(), l.title_cy + lift, s, title, e);
        frame.rule(l.left, l.right, l.rule_y + lift, s, e);

        frame.slim(shift(l.stay, lift), s, "CANCEL", .{ .icon = .close, .primary = !c.yes, .focus = !c.yes, .hover = kit.hovering(kit.hit(l.stay)) }, e);
        frame.slim(shift(l.leave, lift), s, accept, .{ .icon = .exit, .primary = c.yes, .focus = c.yes, .hover = kit.hovering(kit.hit(l.leave)) }, e);

        if (!v.keyed()) return;

        const keys = [_]kit.Hint{ .{ .key = "Arrows", .label = "Choose" }, .{ .key = "Enter", .label = "Select" }, .{ .key = "Esc", .label = "Cancel" } };
        const buttons = [_]kit.Hint{ .{ .key = "D-pad", .label = "Choose" }, .{ .key = "A", .label = "Select" }, .{ .key = "B", .label = "Cancel" } };
        const items: []const kit.Hint = if (pad) &buttons else &keys;

        frame.hints(p.x + p.width / 2, l.hint_cy + lift, p.width - 250 * s, s, items, e);
    }
};

const ConfirmLayout = struct {
    s: f32,
    panel: rl.Rectangle,
    stay: rl.Rectangle,
    leave: rl.Rectangle,
    left: f32,
    right: f32,
    title_cy: f32,
    rule_y: f32,
    hint_cy: f32,
};

fn confirmLayout() ConfirmLayout {
    const v = theme.view();
    const s = frame.scale();
    const u = frame.unit();
    const bw = frame.slimWidth(s, &.{ .{ .label = "CANCEL" }, .{ .label = "LEAVE" }, .{ .label = "QUIT" } });
    const bh = frame.rowHeight();
    const chip = 36 * s;
    const head = 34 * s;
    const hd = frame.head(s, "LEAVE MATCH?", head, 0);
    const rule_y = hd.rule_y;
    const row = hd.content;
    const hint_top = row + bh + frame.footGap();
    const high = if (v.keyed()) hint_top + chip + frame.padY() else row + bh + frame.padY();
    const panel = frame.middle(700 * s, high);
    const cx = panel.x + panel.width / 2;
    const pair = frame.slimRow(2, cx, panel.y + row, s, bw, bh);

    return .{
        .s = s,
        .panel = panel,
        .stay = pair[0],
        .leave = pair[1],
        .left = panel.x + 5 * u,
        .right = panel.x + panel.width - 5 * u,
        .title_cy = panel.y + hd.title_cy,
        .rule_y = panel.y + rule_y,
        .hint_cy = panel.y + hint_top + chip / 2,
    };
}
