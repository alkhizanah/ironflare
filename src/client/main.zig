const std = @import("std");
const readahead = @import("ahead.zig");
const programcache = @import("programcache.zig");
const glproc = @import("glproc.zig");
const brawl = @import("brawl.zig");
const brawlview = @import("brawlview.zig");
const nitro = @import("nitro.zig");
const nitroview = @import("nitroview.zig");
const carlab = @import("carlab.zig");
const cameratune = @import("cameratune.zig");
const surfaceaudit = @import("surfaceaudit.zig");
const vmhands = @import("vmhands.zig");
const nitrofx = @import("nitrofx.zig");
const builtin = @import("builtin");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const models_mod = @import("models.zig");
const render = @import("render.zig");
const track = @import("track.zig");
const bigground = @import("bigground.zig");
const isleforest = @import("isleforest.zig");
const isleshade = @import("isleshade.zig");
const trackside = @import("trackside.zig");
const hud = @import("hud.zig");
const aimdebug = @import("aimdebug.zig");
const hints = @import("hints.zig");
const freeze = @import("freeze.zig");
const records = @import("records.zig");
const rumble = @import("rumble.zig");
const padshape = @import("padshape.zig");
const sense = @import("sense.zig");
const gunart = @import("gunart.zig");
const propart = @import("propart.zig");
const icons_mod = @import("icons.zig");
const cover = @import("cover.zig");
const raceside = @import("raceside.zig");
const soldier = @import("soldier.zig");
const vehicleart = @import("vehicleart.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const dronemode = @import("dronemode.zig");
const jetmode = @import("jetmode.zig");
const swordmode = @import("swordmode.zig");
const jethud = @import("jethud.zig");
const dronematch = @import("dronematch.zig");
const dronehud = @import("dronehud.zig");
const fpvcam = @import("fpvcam.zig");
const dronemissions = @import("dronemissions.zig");
const dronereplay = @import("dronereplay.zig");
const shared = @import("shared");
const assets = @import("assets.zig");
const pack = @import("pack.zig");
const touch_mod = @import("touch.zig");
const mapselect = @import("mapselect.zig");

comptime {
    if (builtin.os.tag == .windows) _ = @import("wingl.zig");
}
const mesh_mod = @import("mesh.zig");
const audio = @import("audio.zig");
const ui = @import("ui.zig");
const settings = @import("settings.zig");
const strain = @import("strain.zig");
const vram = @import("vram.zig");
const menu_mod = @import("menu.zig");
const loadout_mod = @import("loadout.zig");
const lobby = @import("lobby.zig");
const matchsetup = @import("matchsetup.zig");
const survival = @import("survival.zig");
const battle = @import("battle.zig");
const keytest = @import("keytest.zig");
const binds = @import("binds.zig");
const jetlog = @import("jetlog.zig");
const ridepick = @import("ridepick.zig");
const battlehud = @import("battlehud.zig");
const backdrop = @import("backdrop.zig");
const theme = @import("theme.zig");
const pads = @import("pads.zig");
const gyro = @import("gyro.zig");
const pvs = @import("pvs.zig");
const gputime = @import("gputime.zig");
const gpuparts = @import("gpuparts.zig");
const net = @import("net.zig");
const bench = @import("bench.zig");
const jobs = @import("jobs.zig");
const skyao = @import("skyao.zig");
const lightbake = @import("lightbake.zig");
const menustage = @import("menustage.zig");
const kit_ui = @import("kit.zig");
const walkcam = @import("walkcam.zig");
const menuscene = @import("menuscene.zig");
const cliprec = @import("cliprec.zig");
const killcam = @import("killcam.zig");
const crash = @import("crash.zig");
const parry = @import("parry.zig");
const keyrepeat = @import("keyrepeat.zig");
const adslog = @import("adslog.zig");
const tags = @import("tags.zig");
const race = @import("race.zig");
const paradelabels = @import("paradelabels.zig");
const raceonline = @import("raceonline.zig");
const memlog = @import("memlog.zig");

const Game = game_mod.Game;
const Controls = game_mod.Controls;

const mouse_sensitivity: f32 = 0.00158;
const yaw_rate: f32 = 3.4;
const pitch_rate: f32 = 2.4;

const icon_png = @embedFile("assets/icon/icon-256.png");
const extra_mappings = "03000000373500001201000011010000,GameSir G8+ MFi,a:b0,b:b1,back:b10,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,dpup:h0.1,guide:b12,leftshoulder:b6,leftstick:b13,lefttrigger:a5,leftx:a0,lefty:a1,misc1:b15,rightshoulder:b7,rightstick:b14,righttrigger:a4,rightx:a2,righty:a3,start:b11,x:b3,y:b4,platform:Linux,\n";
const controller_db = @embedFile("assets/gamecontrollerdb.txt") ++ "\n" ++ extra_mappings;

fn parseVec(text: []const u8) shared.math.Vec3 {
    var it = std.mem.splitScalar(u8, text, ',');
    var out: [3]f32 = .{ 0, 0, 0 };

    for (&out) |*o| o.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

    return .{ .x = out[0], .y = out[1], .z = out[2] };
}

fn winSize(part: usize, fallback: c_int) c_int {
    const t = std.c.getenv("DF_WIN") orelse return fallback;
    var it = std.mem.splitScalar(u8, std.mem.sliceTo(t, 0), 'x');

    if (part == 1) _ = it.next();

    return std.fmt.parseInt(c_int, it.next() orelse return fallback, 10) catch fallback;
}

const DoubleTap = struct {
    last: f64 = -1,
    was: bool = false,
    boosting: bool = false,

    fn update(t: *DoubleTap, held: bool) void {
        if (held and !t.was) {
            const now = rl.GetTime();

            t.boosting = now - t.last < 0.3;
            t.last = now;
        }

        if (!held) t.boosting = false;

        t.was = held;
    }
};

var throttle_tap: DoubleTap = .{};
var mouse_aim: keyrepeat.Hold = .{};

const Pad = struct {
    id: ?c_int = null,
    aim_held: bool = false,
    edge_time: f32 = 0,
    active: bool = false,
    hall: bool = false,
    aim_gate: padshape.Gate = .{},

    fn find(p: *Pad) void {
        p.id = theme.syncPad();

        if (p.id) |id| p.hall = pads.hall(id);
    }

    fn release(p: *Pad) void {
        p.aim_held = false;
        p.edge_time = 0;
        p.aim_gate = .{};
    }

    fn pressed(p: Pad, button: c_int) bool {
        const id = p.id orelse return false;

        return rl.IsGamepadButtonPressed(id, button);
    }

    fn anyDown(p: Pad) bool {
        var button: c_int = 1;

        while (button < 18) : (button += 1) {
            if (p.down(button)) return true;
        }

        return false;
    }

    fn down(p: Pad, button: c_int) bool {
        const id = p.id orelse return false;

        return rl.IsGamepadButtonDown(id, button);
    }
};

const Frame = struct {
    controls: Controls = .{},
    look: padshape.Stick = .{},
    aim_started: bool = false,
    pad_used: bool = false,
};

const move_actions = [_]binds.Action{ .foot_forward, .foot_back, .foot_left, .foot_right };
const weapon_actions = [_]binds.Action{ .foot_slot1, .foot_slot2, .foot_slot3, .foot_slot4, .foot_knife };

fn slotPressed(device: binds.Device, actions: []const binds.Action) ?u8 {
    for (actions, 0..) |a, i| {
        if (binds.pressed(device, a)) return @intCast(i);
    }

    return null;
}

fn turned(device: binds.Device, back: binds.Action, on: binds.Action) i32 {
    return @as(i32, @intFromBool(binds.pressed(device, on))) - @intFromBool(binds.pressed(device, back));
}

fn moveTaps(device: binds.Device, game: *Game, forward: f32, right: f32) void {
    const q = &game.move_taps;

    for (move_actions, 0..) |a, i| {
        const wheel = if (device == .keys) binds.wheelTaps(a) else 0;

        if (binds.taps(device, a) > wheel) q.press(@fromBackingInt(@intCast(i)), game.yaw, forward, right);

        for (0..wheel) |_| q.press(if (a == .foot_forward) .wheel else @fromBackingInt(@intCast(i)), game.yaw, forward, right);
    }

    if (device == .pad) return;

    if (binds.pressed(.keys, .foot_jump)) q.leap();
    if (binds.pressed(.keys, .foot_crouch) and binds.keyedDown(.foot_crouch)) q.duck();
}

fn seats(device: binds.Device, c: *Controls) void {
    if (binds.pressed(device, .vehicle_seat)) c.seat = 255;
    if (!binds.down(device, .vehicle_seat_pick)) return;

    c.seat = slotPressed(device, &weapon_actions) orelse c.seat;

    if (driving.driving() or air.flying() or battle.active()) c.select = null;
}

fn footControls(device: binds.Device, game: *Game, knife_active: bool) Controls {
    const agile = game.parkourEnabled();
    const riding = driving.driving();
    const keyed = device == .keys;
    const forward = if (agile and keyed) keyAxis(.foot_back, .foot_forward) else binds.axis(device, .foot_back, .foot_forward);
    const right = if (agile and keyed) keyAxis(.foot_left, .foot_right) else binds.axis(device, .foot_left, .foot_right);
    const crouch_wheel = binds.wheelTaps(.foot_crouch) > 0;
    const walk = binds.down(device, .foot_walk);
    const jet = binds.down(device, .foot_jetpack);
    const knife = binds.pressed(device, .foot_knife);

    if (agile) moveTaps(device, game, forward, right);

    var c: Controls = .{
        .forward = forward,
        .right = right,
        .jump = binds.down(device, .foot_jump),
        .jetpack = jet,
        .jet_ascend = jet,
        .jet_descend = keyed and binds.keyedDown(.foot_crouch),
        .crouch = keyed and binds.keyedDown(.foot_crouch),
        .crouch_tap = !riding and (if (keyed) crouch_wheel else binds.pressed(.pad, .foot_crouch)),
        .fire_down = binds.down(device, .foot_fire),
        .fire_pressed = binds.pressed(device, .foot_fire),
        .aim = binds.down(device, .foot_aim),
        .shoulder_aim = (keyed or !riding) and binds.down(device, .foot_shoulder),
        .reload = binds.pressed(device, .foot_reload),
        .grenade = binds.pressed(device, .foot_grenade),
        .interact = binds.pressed(device, .foot_interact),
        .select = slotPressed(device, weapon_actions[0..if (keyed) weapon_actions.len else weapon_actions.len - 1]),
        .cycle = turned(device, .foot_prev, .foot_next),
        .quick_swap = binds.pressed(device, .foot_swap) or (!keyed and knife and knife_active),
        .zoom_step = turned(device, .scope_out, .scope_in),
        .steady = walk,
        .sprint = walk,
        .boost = walk,
        .throw_gun = binds.pressed(device, .foot_throw),
        .enter = binds.pressed(device, if (riding) .vehicle_exit else .foot_enter),
        .parry = binds.pressed(device, .foot_parry),
        .third = binds.pressed(device, .foot_camera),
    };

    if (!keyed and knife and !knife_active) c.select = game_mod.knife_slot;

    return c;
}

fn keyAxis(negative: binds.Action, positive: binds.Action) f32 {
    return @as(f32, @floatFromInt(@intFromBool(binds.keyedDown(positive)))) - @as(f32, @floatFromInt(@intFromBool(binds.keyedDown(negative))));
}

fn readBinds(device: binds.Device, game: *Game, knife_active: bool) Controls {
    var c: Controls = .{};

    switch (binds.groupOf(game)) {
        .foot => {
            c = footControls(device, game, knife_active);
            seats(device, &c);
        },
        .vehicle => {
            const handbrake = binds.down(device, .vehicle_handbrake);

            c = .{
                .forward = if (device == .keys) binds.axis(.keys, .vehicle_brake, .vehicle_gas) else 0,
                .right = binds.axis(device, .vehicle_left, .vehicle_right),
                .jump = handbrake,
                .boost = binds.down(device, .vehicle_boost) or binds.pressed(device, .vehicle_boost) or (device == .pad and handbrake and arms.sailing()),
                .fire_down = binds.down(device, .vehicle_fire),
                .fire_pressed = binds.pressed(device, .vehicle_fire),
                .aim = binds.down(device, .vehicle_missile),
                .turret = binds.down(device, .vehicle_gun),
                .camera = binds.pressed(device, .vehicle_camera),
                .horn = binds.down(device, .vehicle_horn),
                .enter = binds.pressed(device, .vehicle_exit),
                .reset = binds.pressed(device, .vehicle_reset),
            };
            seats(device, &c);
        },
        .plane => c = .{
            .forward = if (device == .keys) binds.axis(.keys, .plane_slow, .plane_fast) else 0,
            .right = binds.axis(device, .plane_left, .plane_right),
            .jump = binds.down(device, .plane_up),
            .jet_descend = binds.down(device, .plane_down),
            .boost = binds.down(device, .plane_burner) or binds.pressed(device, .plane_burner),
            .fire_down = binds.down(device, .plane_fire),
            .fire_pressed = binds.pressed(device, .plane_fire),
            .aim = binds.down(device, .plane_missile),
            .grenade = binds.pressed(device, .plane_bomb),
            .trick = binds.pressed(device, .plane_flare),
            .enter = binds.pressed(device, .plane_exit),
        },
        .car => c = .{
            .forward = if (device == .keys) binds.axis(.keys, .car_brake, .car_gas) else 0,
            .right = binds.axis(device, .car_left, .car_right),
            .jump = binds.down(device, .car_drift),
            .boost = binds.down(device, .car_boost) or binds.pressed(device, .car_boost),
            .shock = binds.pressed(device, .car_shock),
            .trick = binds.pressed(device, .car_trick),
            .fire_down = binds.down(device, .car_fire),
            .fire_pressed = binds.pressed(device, .car_fire),
            .aim = binds.down(device, .car_lean),
            .select = slotPressed(device, &.{ .car_slot1, .car_slot2, .car_slot3, .car_slot4 }),
            .cycle = turned(device, .car_prev, .car_next),
            .camera = binds.pressed(device, .car_camera),
            .horn = binds.down(device, .car_horn),
            .reset = binds.pressed(device, .car_reset),
        },
        .bike => {
            if (device == .keys) throttle_tap.update(binds.down(.keys, .bike_gas));

            c = .{
                .forward = if (device == .keys) binds.axis(.keys, .bike_brake, .bike_gas) else 0,
                .right = binds.axis(device, .bike_left, .bike_right),
                .jump = binds.down(device, .bike_drift),
                .boost = binds.down(device, .bike_boost) or binds.pressed(device, .bike_boost) or (device == .keys and throttle_tap.boosting),
                .shock = binds.pressed(device, .bike_shock),
                .trick = binds.pressed(device, .bike_trick),
                .strike = .{ binds.pressed(device, .bike_hit_left), binds.pressed(device, .bike_hit_right) },
                .strike_down = .{ binds.down(device, .bike_hit_left), binds.down(device, .bike_hit_right) },
                .shoot = binds.down(device, .bike_fire),
                .shoot_pressed = binds.pressed(device, .bike_fire),
                .kick = binds.pressed(device, .bike_kick),
                .grab = binds.pressed(device, .bike_grab),
                .block = binds.pressed(device, .bike_block),
                .next_target = binds.pressed(device, .bike_target),
                .throw_gun = binds.pressed(device, .bike_load),
                .select = slotPressed(device, &.{ .bike_slot1, .bike_slot2, .bike_slot3, .bike_slot4 }),
                .cycle = turned(device, .bike_prev, .bike_next),
                .camera = binds.pressed(device, .bike_camera),
                .horn = binds.down(device, .bike_horn),
                .reset = binds.pressed(device, .bike_reset),
            };
        },
        .drone => c = .{
            .forward = binds.axis(device, .drone_back, .drone_forward),
            .right = binds.axis(device, .drone_left, .drone_right),
        },
        .court => c = .{
            .forward = binds.axis(device, .court_back, .court_forward),
            .right = binds.axis(device, .court_left, .court_right),
            .jump = binds.down(device, .court_jump),
            .dash = binds.down(device, .court_dash),
            .third = binds.pressed(device, .court_camera),
            .shots = .{ binds.down(device, .court_drive), binds.down(device, .court_smash), binds.down(device, .court_drop), binds.down(device, .court_clear) },
        },
        .sword => c = .{
            .forward = binds.axis(device, .sword_back, .sword_forward),
            .right = binds.axis(device, .sword_left, .sword_right),
            .third = binds.pressed(device, .sword_camera),
        },
        .jet, .general => {},
    }

    return c;
}

fn readKeyboard(captured: bool, game: *Game) Controls {
    if (!captured) return .{};

    if (game.parkourEnabled() and rl.IsKeyPressed(rl.KEY_F3)) game.move_debug = !game.move_debug;

    return readBinds(.keys, game, false);
}

fn gasActions(group: binds.Group) ?[2]binds.Action {
    return switch (group) {
        .vehicle => .{ .vehicle_gas, .vehicle_brake },
        .plane => .{ .plane_fast, .plane_slow },
        .car => .{ .car_gas, .car_brake },
        .bike => .{ .bike_gas, .bike_brake },
        else => null,
    };
}

fn readPad(p: *Pad, game: *Game, melee: bool, usable: bool) Frame {
    const id = p.id orelse return .{};
    const zones = if (p.hall) padshape.hall else padshape.worn;
    const move = padshape.stick(rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_X), rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_LEFT_Y), padshape.pick(settings.move_deadzone, zones.left), settings.left_curve);
    const look = padshape.stick(rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_RIGHT_X), rl.GetGamepadAxisMovement(id, rl.GAMEPAD_AXIS_RIGHT_Y), padshape.pick(settings.deadzone, zones.right), settings.right_curve);
    const group = binds.groupOf(game);
    var c = readBinds(.pad, game, game.arsenal.active == game_mod.knife_slot);

    c.forward = std.math.clamp(c.forward - move.y, -1, 1);
    c.right = std.math.clamp(c.right + move.x, -1, 1);

    if (group != .bike) c.steer_from = .pad;

    if (group == .foot) {
        const analog_aim = settings.progressive_aim and !melee;

        if (analog_aim) {
            c.aim = p.aim_gate.update(binds.level(.foot_aim), 0.08);
            c.aim_pull = @min(1, binds.pull(.foot_aim) / 0.7);
        }

        if (c.enter and usable) c.parry = false;
    }

    if (gasActions(group)) |pedals| {
        c.gas = binds.pull(pedals[0]);
        c.brake_pedal = binds.pull(pedals[1]);
    }

    const aim_started = group == .foot and c.aim and !p.aim_held;

    p.aim_held = c.aim;

    return .{
        .controls = c,
        .look = look,
        .aim_started = aim_started,
        .pad_used = move.mag > 0 or look.mag > 0 or c.fire_down or c.aim or c.gas > 0 or c.brake_pedal > 0 or p.anyDown(),
    };
}

fn merge(a: Controls, b: Controls) Controls {
    return .{
        .forward = std.math.clamp(a.forward + b.forward, -1, 1),
        .right = std.math.clamp(a.right + b.right, -1, 1),
        .steer_from = if (b.right != 0) b.steer_from else a.steer_from,
        .gas = @max(a.gas, b.gas),
        .brake_pedal = @max(a.brake_pedal, b.brake_pedal),
        .jump = a.jump or b.jump,
        .jetpack = a.jetpack or b.jetpack,
        .jet_ascend = a.jet_ascend or b.jet_ascend,
        .jet_descend = a.jet_descend or b.jet_descend,
        .crouch = a.crouch or b.crouch,
        .crouch_tap = a.crouch_tap or b.crouch_tap,
        .grip = a.grip or b.grip,
        .fire_down = a.fire_down or b.fire_down,
        .fire_pressed = a.fire_pressed or b.fire_pressed,
        .aim = a.aim or b.aim,
        .shoulder_aim = a.shoulder_aim or b.shoulder_aim,
        .aim_pull = if (a.aim) a.aim_pull else if (b.aim) b.aim_pull else 1,
        .reload = a.reload or b.reload,
        .grenade = a.grenade or b.grenade,
        .turret = a.turret or b.turret,
        .interact = a.interact or b.interact,
        .select = a.select orelse b.select,
        .cycle = a.cycle + b.cycle,
        .quick_swap = a.quick_swap or b.quick_swap,
        .boost = a.boost or b.boost,
        .zoom_step = a.zoom_step + b.zoom_step,
        .steady = a.steady or b.steady,
        .throw_gun = a.throw_gun or b.throw_gun,
        .sprint = a.sprint or b.sprint,
        .enter = a.enter or b.enter,
        .kick = a.kick or b.kick,
        .trick = a.trick or b.trick,
        .shock = a.shock or b.shock,
        .reset = a.reset or b.reset,
        .horn = a.horn or b.horn,
        .camera = a.camera or b.camera,
        .third = a.third or b.third,
        .parry = a.parry or b.parry,
        .shots = .{ a.shots[0] or b.shots[0], a.shots[1] or b.shots[1], a.shots[2] or b.shots[2], a.shots[3] or b.shots[3] },
        .dash = a.dash or b.dash,
        .seat = a.seat orelse b.seat,
        .strike = .{ a.strike[0] or b.strike[0], a.strike[1] or b.strike[1] },
        .strike_down = .{ a.strike_down[0] or b.strike_down[0], a.strike_down[1] or b.strike_down[1] },
        .block = a.block or b.block,
        .grab = a.grab or b.grab,
        .shoot = a.shoot or b.shoot,
        .shoot_pressed = a.shoot_pressed or b.shoot_pressed,
        .next_target = a.next_target or b.next_target,
    };
}

const AndroidApp = extern struct {
    user_data: ?*anyopaque,
    on_app_cmd: ?*anyopaque,
    on_input_event: ?*anyopaque,
    activity: ?*anyopaque,
    config: ?*anyopaque,
    saved_state: ?*anyopaque,
    saved_state_size: usize,
    looper: ?*anyopaque,
    input_queue: ?*anyopaque,
    window: ?*anyopaque,
};

extern fn GetAndroidApp() ?*AndroidApp;
extern fn ANativeActivity_setWindowFlags(activity: ?*anyopaque, add: u32, remove: u32) void;

fn keepScreenOn() void {
    const app = GetAndroidApp() orelse return;

    ANativeActivity_setWindowFlags(app.activity, 0x80, 0);
    askFullRefresh(app);
}

fn askFullRefresh(app: *AndroidApp) void {
    const window = app.window orelse return rl.TraceLog(rl.LOG_INFO, "no window for frame rate");
    const lib = std.c.dlopen("libandroid.so", .{ .LAZY = true }) orelse return rl.TraceLog(rl.LOG_INFO, "no libandroid");
    const sym = std.c.dlsym(lib, "ANativeWindow_setFrameRate") orelse return rl.TraceLog(rl.LOG_INFO, "no setFrameRate");
    const setRate: *const fn (?*anyopaque, f32, i8) callconv(.c) i32 = @ptrCast(@alignCast(sym));

    var buf: [64]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, "set frame rate {d}", .{setRate(window, 144, 0)}, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);
}

fn bakeSky(r: *gfx.Renderer, set: anytype, scenery: anytype, now: anytype) void {
    ao_map = shared.terrain.current;

    const strength = if (shared.maps.current()) |d| d.palette.ao else 0;

    if (strength <= 0 or std.c.getenv("DF_NOSKYAO") != null) return;

    var centre = now;
    const a0 = rl.GetTime();

    centre.eye = .{ .y = 10 };
    skyao.bake(r, strength, .{ set, scenery, centre }, bakeStatics);
    static_map = null;
    logLine("sky ao {d:.0} ms", .{(rl.GetTime() - a0) * 1000});
}

fn staticWanted() bool {
    const map = shared.terrain.current;

    return std.c.getenv("DF_NOSTATIC") == null and static_map != map and map != .prism and map != .courtyard and map != .facility and !jetmode.active;
}

var shadow_draws: u64 = 0;
var shadow_tris: u64 = 0;

fn nearestCar(game: *const Game, eye: shared.math.Vec3) ?shared.vehicle.Vehicle {
    var best: ?shared.vehicle.Vehicle = null;
    var reach: f32 = 14 * 14;

    for (game.vehicles) |car| {
        if (!car.alive()) continue;

        const d = car.pos.sub(eye);
        const gap = d.dot(d);

        if (gap < reach) {
            reach = gap;
            best = car;
        }
    }

    return best;
}

fn dynamicWanted() bool {
    const map = shared.terrain.current;
    return gfx.fx_off & 1 == 0 and std.c.getenv("DF_NODYN") == null and map != .prism and map != .courtyard and map != .facility;
}

var race_body_shadows = assets.mobile;

fn bakeStatic(r: *gfx.Renderer, set: anytype, scenery: anytype, now: anytype) void {
    var centre = now;

    r.sizeStatic();

    if (bigground.active()) {
        @import("flora.zig").load(null);

        if (staticWanted()) isleshade.bake(r, set, scenery, now);

        const area = bigground.shadeArea(now.eye);

        propart.Props.shadow_reach = area.span * 0.75;
        propart.Props.shadow_bush = area.span * 0.4;
        propart.Props.shadow_tree = isleforest.near_cast;
        r.beginStatic(area.focus, area.span);
        bigground.caster_clip = r.light_vp;
        defer bigground.caster_clip = null;
        render.statics(r, set, scenery, now);
        isleforest.cast(r, scenery, now.eye, isleforest.near_cast, area.span * 0.75);
        r.endShadow();
        propart.Props.shadow_tree = 1e9;
        propart.Props.shadow_reach = 75;
        propart.Props.shadow_bush = 30;
        static_map = shared.terrain.current;

        return;
    }

    const play = if (shared.maps.current()) |d| d.play else 75;
    const span = 2 * (play + 10);

    centre.eye = .{ .y = 10 };
    propart.Props.shadow_reach = span * 0.75;
    propart.Props.shadow_bush = span * 0.75;
    r.beginFine(.{}, span);
    render.statics(r, set, scenery, centre);
    scenery.castExtra(r, shared.maps.islands.casters());
    scenery.castExtra(r, shared.maps.japan.casters());
    raceside.cast(r);
    r.endFine();
    propart.Props.shadow_reach = 75;
    propart.Props.shadow_bush = 30;
    static_map = shared.terrain.current;
}

const Renewal = struct {
    step: enum { rest, fresh, props, ground, forest } = .rest,
    from: usize = 0,
    view: game_mod.View = undefined,
    next: gfx.StaticSet = .{},
};

var renewal: Renewal = .{};
const renewal_slice: f64 = 0.0025;

fn renewStatic(r: *gfx.Renderer, set: anytype, scenery: anytype) void {
    const shown = r.holdStatic();
    const view = renewal.view;

    r.useStatic(renewal.next);

    if (renewal.step == .fresh) {
        const area = bigground.shadeArea(view.eye);

        r.beginStatic(area.focus, area.span);
        renewal.step = .props;
        renewal.from = 0;
    } else {
        r.resumeStatic();
    }

    const span = bigground.shadeSpan();

    propart.Props.shadow_reach = span * 0.75;
    propart.Props.shadow_bush = span * 0.4;
    propart.Props.shadow_tree = isleforest.near_cast;
    bigground.caster_clip = r.light_vp;

    switch (renewal.step) {
        .rest, .fresh => {},
        .props => if (scenery.castSome(r, view.eye, view.forward, renewal.from, rl.GetTime() + renewal_slice)) |from| {
            renewal.from = from;
        } else {
            renewal.step = .ground;
        },
        .ground => {
            render.groundCasters(r, set, view);
            renewal.step = .forest;
        },
        .forest => {
            isleforest.cast(r, scenery, view.eye, isleforest.near_cast, span * 0.75);
            renewal.step = .rest;
        },
    }

    bigground.caster_clip = null;
    propart.Props.shadow_tree = 1e9;
    propart.Props.shadow_reach = 75;
    propart.Props.shadow_bush = 30;
    r.endShadow();

    if (renewal.step == .rest) {
        renewal.next = shown;
    } else {
        renewal.next = r.holdStatic();
        r.useStatic(shown);
    }
}

fn bakeStatics(r: *gfx.Renderer, ctx: anytype) void {
    render.statics(r, ctx[0], ctx[1], ctx[2]);
}

fn parading() bool {
    if (race.active or raceonline.active) return false;

    const v = std.c.getenv("DF_LINEUP") orelse return false;

    return std.mem.eql(u8, std.mem.sliceTo(v, 0), "all");
}

fn vehicleHook() bool {
    if (parading()) return true;

    for ([_][*:0]const u8{ "DF_GARAGE", "DF_CAR", "DF_DRIVE", "DF_SHOWCASE", "DF_VEHCAM", "DF_VEHTEST", "DF_STRESSCARS", "DF_FLY", "DF_JETSHOW" }) |name| {
        if (std.c.getenv(name) != null) return true;
    }

    return false;
}

fn placeCamera(game: *Game, spec: []const u8) void {
    var it = std.mem.tokenizeScalar(u8, spec, ',');
    var v: [5]f32 = .{ 0, 0, 0, 0, 0 };
    var i: usize = 0;

    while (it.next()) |tok| : (i += 1) {
        if (i >= v.len) break;

        v[i] = std.fmt.parseFloat(f32, tok) catch 0;
    }

    const ground = shared.terrain.height(v[0], v[2]);

    game.player.pos = .{ .x = v[0], .y = @max(v[1], ground), .z = v[2] };
    game.prev_pos = game.player.pos;
    game.player.vel = .{};
    game.step_offset = 0;
    game.yaw = v[3];
    game.pitch = v[4];
    game.bots_off = true;
}

extern "c" fn _execv(path: [*:0]const u8, argv: [*:null]const ?[*:0]const u8) isize;

fn restart(app_dir: []const u8) void {
    var buf: [1024]u8 = undefined;
    const ext = builtin.os.tag.exeFileExt(builtin.cpu.arch);
    var path = std.fmt.bufPrintSentinel(&buf, "{s}ironflare{s}", .{ app_dir, ext }, 0) catch return;
    if (!rl.FileExists(path.ptr)) {
        path = std.fmt.bufPrintSentinel(&buf, "{s}{s}{s}", .{ app_dir, assets.legacy_name, ext }, 0) catch return;
    }
    const argv = [_:null]?[*:0]const u8{path.ptr};

    logLine("restart", .{});

    if (builtin.os.tag == .windows) {
        _ = _execv(path.ptr, &argv);

        return;
    }

    const rc = std.c.execve(path.ptr, &argv, @ptrCast(std.c.environ));

    std.debug.print("restart failed: {d} errno {d}\n", .{ rc, std.c._errno().* });
}

fn physTest() void {
    const vehicle = shared.vehicle;
    var stuck: usize = 0;

    for (shared.world.vehicle_spots, 0..) |spot, n| {
        const kind: u8 = @intCast(n % vehicle.count);
        var v = vehicle.spawn(kind, spot.pos, spot.yaw);

        vehicle.settle(&v, shared.world.pieces);

        const start = v.pos;
        var t: usize = 0;

        while (t < 120) : (t += 1) vehicle.step(&v, .{ .throttle = 1 }, shared.world.pieces, 1.0 / 60.0);

        const moved = v.pos.sub(start).flatLength();

        if (moved < 3) {
            stuck += 1;
            std.debug.print("STUCK spot {d} kind {s} at {d:.1},{d:.1} yaw {d:.2} moved {d:.2} speed {d:.1}\n", .{ n, v.spec().name, spot.pos.x, spot.pos.z, spot.yaw, moved, v.speed });
        }
    }

    std.debug.print("spots {d} stuck {d}\n", .{ shared.world.vehicle_spots.len, stuck });
}

extern "c" fn signal(sig: c_int, handler: ?*const fn (c_int) callconv(.c) void) ?*const anyopaque;
extern "c" fn mkdir(path: [*:0]const u8, mode: c_uint) c_int;

var log_fd: c_int = -1;

fn logLine(comptime fmt: []const u8, args: anytype) void {
    if (builtin.os.tag == .windows) return;

    if (log_fd < 0) return;

    var buf: [160]u8 = undefined;
    const line = std.fmt.bufPrint(&buf, fmt ++ "\n", args) catch return;

    _ = std.c.write(log_fd, line.ptr, line.len);
}

fn onSignal(sig: c_int) callconv(.c) void {
    logLine("signal {d}", .{sig});
    std.c._exit(128 + sig);
}

fn openSessionLog() void {
    if (assets.mobile or builtin.os.tag == .windows) return;

    const home = std.c.getenv("HOME") orelse return;
    var dir: [512]u8 = undefined;
    var file: [512]u8 = undefined;
    const d = std.fmt.bufPrintSentinel(&dir, "{s}/.cache/ironflare", .{std.mem.sliceTo(home, 0)}, 0) catch return;
    const f = std.fmt.bufPrintSentinel(&file, "{s}/.cache/ironflare/session.log", .{std.mem.sliceTo(home, 0)}, 0) catch return;

    _ = mkdir(d.ptr, 0o755);
    log_fd = std.c.open(f.ptr, .{ .ACCMODE = .WRONLY, .CREAT = true, .APPEND = true }, @as(c_uint, 0o644));
    logLine("start pid {d}", .{std.c.getpid()});

    for ([_]c_int{ 1, 2, 3, 6, 11, 15 }) |sig| _ = signal(sig, &onSignal);
}

var ads_test = false;
var shoulder_test = false;
var tps_yaw: ?f32 = null;
var tps_walk: f32 = 0;
var tps_run = false;
var tps_jog = false;
var tps_slow = false;
var fire_test = false;
var fire_log: u32 = 0;
var gun_test_frames: u32 = 240;
var pad_seen = false;
var pad_log = false;
var pad_toast: f32 = 0;
var pad_name: [64:0]u8 = @splat(0);
var pad_name_len: usize = 0;

fn padToast(on: bool, name: [:0]const u8, left: f32) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = h / 720;
    const in = std.math.clamp((3.2 - left) / 0.25, 0, 1);
    const out = std.math.clamp(left / 0.4, 0, 1);
    const a = @min(in, out);
    const title: [:0]const u8 = if (on) "Controller connected" else "Controller disconnected";
    const ts = @round(16 * s);
    const ns = @round(15 * s);
    const named = on and name.len > 0;
    const tw = theme.measure(theme.heavy, title, ts);
    const nw = if (named) theme.measure(theme.body, name, ns) else 0;
    const iw = 34 * s;
    const edge = @round(4 * s);
    const pad = @round(16 * s);
    const pw = @round(edge + pad + iw + pad + @max(tw, nw) + pad);
    const ph = @round(if (named) 60 * s else 48 * s);
    const x = @round((w - pw) / 2);
    const y = @round(h - 190 * s + (1 - in) * 16 * s);
    const ix = x + edge + pad;
    const iy = y + ph / 2;
    const accent = if (on) ui.rgba(120, 220, 150, 255) else kit_ui.red;
    const ink = theme.fade(kit_ui.cream, a);

    kit_ui.fill(.{ .x = x, .y = y, .width = pw, .height = ph }, kit_ui.navy, 0.96 * a);
    kit_ui.fill(.{ .x = x, .y = y, .width = edge, .height = ph }, accent, a);
    rl.DrawRectangleRounded(.{ .x = ix, .y = iy - 8 * s, .width = iw, .height = 17 * s }, 0.8, 8, ink);
    rl.DrawCircleV(.{ .x = ix + 8 * s, .y = iy + 6 * s }, 6 * s, ink);
    rl.DrawCircleV(.{ .x = ix + iw - 8 * s, .y = iy + 6 * s }, 6 * s, ink);
    rl.DrawCircleV(.{ .x = ix + 9 * s, .y = iy - 0.5 * s }, 2.2 * s, theme.fade(kit_ui.navy, a));
    rl.DrawCircleV(.{ .x = ix + iw - 9 * s, .y = iy - 0.5 * s }, 2.2 * s, theme.fade(kit_ui.navy, a));

    const tx = ix + iw + pad;

    if (!named) return theme.write(theme.heavy, title, tx, iy, ts, ink);

    const at = theme.lines(iy, ts, ns);

    theme.write(theme.heavy, title, tx, at.title, ts, ink);
    theme.write(theme.body, name, tx, at.sub, ns, theme.fade(kit_ui.muted, a));
}

var boom_test = false;
var boom_timer: f32 = 1;

var menu: menu_mod.Menu = .{};
var loadout: loadout_mod.Loadout = .{};

var static_map: ?shared.terrain.Map = null;
var ao_map: ?shared.terrain.Map = null;
var vsync_on = true;

// Keep one frame of CPU/GPU overlap. Without a bound the Linux driver can
// queue many frames, then block for several swaps when the queue drains.
const FrameQueue = struct {
    const enabled = builtin.os.tag == .linux and !assets.mobile;
    const Sync = *opaque {};
    extern fn glFenceSync(condition: c_uint, flags: c_uint) ?Sync;
    extern fn glClientWaitSync(sync: Sync, flags: c_uint, timeout_ns: u64) c_uint;
    extern fn glDeleteSync(sync: Sync) void;
    extern fn glFlush() void;

    previous: ?Sync = null,
    failed: bool = false,

    fn submit(q: *FrameQueue) void {
        if (!enabled or q.failed) return;
        rlgl.rlDrawRenderBatchActive();
        const current = glFenceSync(0x9117, 0); // GL_SYNC_GPU_COMMANDS_COMPLETE
        glFlush();
        if (q.previous) |fence| {
            // Bound the wait even during a GPU reset. A timeout leaves
            // queued rendering intact and lets the event loop keep running.
            const result = glClientWaitSync(fence, 0, 100 * std.time.ns_per_ms);
            glDeleteSync(fence);
            if (result == 0x911D) q.failed = true; // GL_WAIT_FAILED
        }
        q.previous = current;
        if (current == null) q.failed = true;
    }

    fn deinit(q: *FrameQueue) void {
        if (enabled) if (q.previous) |fence| glDeleteSync(fence);
    }
};

var scene_targets: [if (assets.mobile) 2 else 1]?rl.RenderTexture2D = @splat(null);
var scene_target_index: usize = 0;
var scene_settle: f64 = 0;
var scene_late = false;
var galaxy_a21s = false;

fn applyLive() void {
    game_mod.god_mode = std.c.getenv("DF_GOD") != null;
    render.base_fov = settings.fov;

    if (assets.mobile) return;

    if (settings.vsync != vsync_on) {
        vsync_on = settings.vsync;

        if (vsync_on) rl.SetWindowState(rl.FLAG_VSYNC_HINT) else rl.ClearWindowState(rl.FLAG_VSYNC_HINT);
    }

    const toggle = settings.fullscreen != rl.IsWindowFullscreen();
    if (toggle) rl.ToggleFullscreen();
    if (toggle or rl.IsWindowResized()) theme.syncDpi();
}

var prism_glow: gfx.Glow = .{};
const min_scale: f32 = 0.70;
var auto_scale: f32 = 1;
var frame_debt: f32 = 0;
var fast_time: f32 = 0;

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;
extern fn glInvalidateFramebuffer(target: c_uint, count: c_int, attachments: [*]const c_uint) callconv(.c) void;

pub fn dropDepth(screen: bool) void {
    if (!assets.mobile) return;

    rlgl.rlDrawRenderBatchActive();

    const fbo_depth = [_]c_uint{0x8D00};
    const screen_depth = [_]c_uint{ 0x1801, 0x1802 };

    if (screen) glInvalidateFramebuffer(0x8D40, 2, &screen_depth) else glInvalidateFramebuffer(0x8D40, 1, &fbo_depth);
}

var bot_frames: [512]f32 = undefined;
var bot_count: usize = 0;
var bot_clock: f32 = 0;

var bot_sum: f32 = 0;

fn pausePressed(r: rl.Rectangle) bool {
    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), r);
}

var slot_wanted = false;
var replaced_weapon: ?u8 = null;
var slot_frames: u32 = 0;

var open_wanted = false;

fn packClicked() bool {
    if (!rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) return false;

    return touch_mod.packAt(@floatFromInt(rl.GetScreenWidth()), @floatFromInt(rl.GetScreenHeight()), rl.GetMousePosition());
}

fn combatSlotWanted(playing_now: bool, g: *Game) bool {
    if (open_wanted) {
        open_wanted = false;

        return true;
    }

    if (playing_now or !rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) return false;

    if (packClicked()) {
        touch_mod.pack_press = 1;

        return true;
    }

    if (hud.slotAt(rl.GetMousePosition())) |picked| g.arsenal.equip(picked);

    return false;
}

fn raceGunClick() void {
    if (!brawlview.gun_on) return;

    if (rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), brawlview.gun_rect)) brawl.collect(.{ .cycle = 1 });
}

fn raceLoadoutWanted(pad: ?c_int) bool {
    if (rl.IsKeyPressed(rl.KEY_B)) return true;

    if (slot_wanted) {
        slot_wanted = false;

        return true;
    }

    raceGunClick();

    if (packClicked()) return true;

    if (pad) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_THUMB)) return true;
    }

    return pausePressed(menu_mod.raceLoadoutRect());
}

fn courtCameraWanted() bool {
    if (binds.pressed(.keys, .court_camera) or binds.pressed(.pad, .court_camera)) return true;

    return pausePressed(menu_mod.pauseSlot(0));
}

fn racketWanted(pad: ?c_int) bool {
    return rl.IsKeyPressed(rl.KEY_G) or
        (pad != null and rl.IsGamepadButtonPressed(pad.?, rl.GAMEPAD_BUTTON_LEFT_THUMB)) or
        pausePressed(menu_mod.pauseSlot(menu_mod.racket_slot));
}

fn raceRestartWanted(pad: ?c_int) bool {
    if (rl.IsKeyPressed(rl.KEY_L)) return true;

    if (pad) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)) return true;
    }

    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), menu_mod.pauseSlot(0));
}
var race_wrong = false;

fn raceSoak(game: *const Game) void {
    const limit = std.fmt.parseFloat(f32, std.mem.sliceTo(std.c.getenv("DF_RACE_SOAK") orelse return, 0)) catch 600;
    var done = true;

    for (game.race.racers) |r| {
        if (r.finish_place == 0) done = false;
    }

    if (!done and game.race.clock < limit) return;

    for (game.race.racers, 0..) |r, i| {
        var buf: [160]u8 = undefined;
        const line = std.fmt.bufPrintSentinel(&buf, "race slot {d} kind {d} place {d} laps {d} time {d:.2} best {d:.2} resets {d}", .{ i, game.vehicles[i].kind, r.finish_place, r.lap, r.finish_time, r.best_lap, r.resets }, 0) catch continue;

        rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);
    }

    std.c.exit(0);
}

fn raceStats(game: *const Game, dt: f32) void {
    raceSoak(game);
    bot_sum += driving.bot_time * 1000;

    if (bot_count < bot_frames.len) {
        bot_frames[bot_count] = driving.bot_time * 1000;
        bot_count += 1;
    }

    driving.bot_time = 0;
    bot_clock += dt;

    if (bot_clock < 2 or bot_count == 0) return;

    const frames = bot_frames[0..bot_count];
    var sum: f32 = 0;

    for (frames) |ms| sum += ms;

    std.mem.sort(f32, frames, {}, std.sort.asc(f32));

    const mean = sum / @as(f32, @floatFromInt(frames.len));
    const p95 = frames[@min(frames.len - 1, frames.len * 95 / 100)];
    const worst = frames[frames.len - 1];
    var buf: [128]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, "race bots mean {d:.3} p95 {d:.3} max {d:.3} per60 {d:.3} ms", .{ mean, p95, worst, bot_sum / bot_clock / 60 }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);

    bot_count = 0;
    bot_clock = 0;
    bot_sum = 0;
}

var refresh_asked = false;
var stat_t: f32 = 0;
var stat_n: f32 = 0;
var stat_cpu: f32 = 0;
var stat_swap: f32 = 0;
var stat_sim: f32 = 0;
var stat_scene: f32 = 0;
var stat_worst: f32 = 0;

pub fn frameStats(dt: f32, cpu: f32, swap: f32) void {
    if (!assets.mobile) return;

    stat_t += dt;
    stat_n += 1;
    stat_cpu += cpu;
    stat_swap += swap;
    stat_worst = @max(stat_worst, dt);

    if (stat_t < 2) return;

    var buf: [128]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, "frame fps {d:.0} cpu {d:.1} sim {d:.1} scene {d:.1} swap {d:.1} ms scale {d:.2} threads {d}", .{ stat_n / stat_t, stat_cpu / stat_n * 1000, stat_sim / stat_n * 1000, stat_scene / stat_n * 1000, stat_swap / stat_n * 1000, sceneScale(), jobs.threads() }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);

    const pm = render.part_ms;
    const parts = std.fmt.bufPrintSentinel(&buf, "parts world {d:.1} props {d:.1} cover {d:.1} cars {d:.1} soldiers {d:.1} fx {d:.1}", .{ pm[0] / stat_n * 1000, pm[1] / stat_n * 1000, pm[2] / stat_n * 1000, pm[3] / stat_n * 1000, pm[4] / stat_n * 1000, pm[5] / stat_n * 1000 }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", parts.ptr);

    const draws = std.fmt.bufPrintSentinel(&buf, "draws {d} tris {d}k worst {d:.1} ms", .{ gfx.draw_calls / @as(u64, @intFromFloat(stat_n)), gfx.draw_tris / @as(u64, @intFromFloat(stat_n)) / 1000, stat_worst * 1000 }, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", draws.ptr);

    gfx.draw_calls = 0;
    gfx.draw_tris = 0;
    stat_worst = 0;

    if (assets.mobile) {
        var prop: [92]u8 = @splat(0);

        gfx.fx_off = @intFromFloat(@max(walkcam.setting("DF_FX", "debug.df.fx") orelse 0, 0));
        gfx.race_leaf_diffuse = (walkcam.setting("DF_RACELEAF", "debug.df.raceleaf") orelse 1) > 0;
        gfx.race_car_paint = (walkcam.setting("DF_RACEPAINT", "debug.df.racepaint") orelse 1) > 0;
        propart.race_foliage_lod = std.math.clamp(walkcam.setting("DF_RACELOD", "debug.df.racelod") orelse propart.default_race_foliage_lod, 1, 2.5);
        propart.race_detail_radius = walkcam.setting("DF_RACEDETAIL", "debug.df.racedetail") orelse propart.default_race_detail_radius;
        race_body_shadows = (walkcam.setting("DF_RACESHADOW", "debug.df.raceshadow") orelse 1) > 0;

        if (__system_property_get("debug.df.skip", &prop) > 0) render.skip = std.fmt.parseInt(u32, std.mem.sliceTo(&prop, 0), 10) catch 0 else render.skip = 0;

        var lodpx: [92]u8 = @splat(0);

        scale_override = walkcam.setting("DF_SCALE", "debug.df.scale") orelse 0;

        jobs.enabled = threadsWanted();
        pinMain();

        var tol: [92]u8 = @splat(0);

        propart.lod_tolerance = if (__system_property_get("debug.df.lodtol", &tol) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&tol, 0)) catch 1 else 1;
        propart.lod_pixels = if (__system_property_get("debug.df.lodpx", &lodpx) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&lodpx, 0)) catch 100 else 100;

        var pre: [92]u8 = @splat(0);

        propart.prepass_on = !(__system_property_get("debug.df.prepass", &pre) > 0 and pre[0] == '0');

        var ftol: [92]u8 = @splat(0);
        var minpx: [92]u8 = @splat(0);

        propart.far_tolerance = if (__system_property_get("debug.df.ftol", &ftol) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&ftol, 0)) catch 8 else 8;
        propart.chain_min_pixels = if (__system_property_get("debug.df.minpx", &minpx) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&minpx, 0)) catch 24 else 24;

        phone_cam = @splat(0);
        phone_cam_len = @intCast(@max(__system_property_get("debug.df.cam", &phone_cam), 0));

        var gunpx: [92]u8 = @splat(0);
        var opticpx: [92]u8 = @splat(0);

        gunart.full_pixels = if (__system_property_get("debug.df.gunpx", &gunpx) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&gunpx, 0)) catch 32 else 32;
        gunart.optic_pixels = if (__system_property_get("debug.df.opticpx", &opticpx) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&opticpx, 0)) catch 16 else 16;

        var charpx: [92]u8 = @splat(0);
        var charfar: [92]u8 = @splat(0);
        var charcap: [92]u8 = @splat(0);
        var oldchar: [92]u8 = @splat(0);

        soldier.near_pixels = if (__system_property_get("debug.df.charpx", &charpx) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&charpx, 0)) catch 240 else 240;
        soldier.far_pixels = if (__system_property_get("debug.df.charfar", &charfar) > 0) std.fmt.parseFloat(f32, std.mem.sliceTo(&charfar, 0)) catch 56 else 56;
        soldier.near_cap = if (__system_property_get("debug.df.charcap", &charcap) > 0) std.fmt.parseInt(usize, std.mem.sliceTo(&charcap, 0), 10) catch 4 else 4;
        soldier.old_soldiers = __system_property_get("debug.df.oldchar", &oldchar) > 0 and oldchar[0] == '1';

        var noshine: [92]u8 = @splat(0);

        vehicleart.shine_on = !(__system_property_get("debug.df.noshine", &noshine) > 0 and noshine[0] == '1');

        var charcolors: [92]u8 = @splat(0);

        soldier.test_colors = if (__system_property_get("debug.df.charcolors", &charcolors) > 0) std.fmt.parseInt(u16, std.mem.sliceTo(&charcolors, 0), 16) catch 0 else 0;
    }
    render.part_ms = @splat(0);
    stat_t = 0;
    stat_n = 0;
    stat_cpu = 0;
    stat_swap = 0;
    stat_sim = 0;
    stat_scene = 0;
}

fn placeTestAssets(g: *Game, list: []const u8) void {
    var it = std.mem.tokenizeScalar(u8, list, ',');
    var count: usize = 0;
    var row: f32 = 0;

    while (it.next()) |path| {
        if (count >= render.test_models.len) break;

        var buf: [512]u8 = undefined;
        const z = std.fmt.bufPrintSentinel(&buf, "{s}", .{path}, 0) catch continue;
        const model = rl.LoadModel(z.ptr);

        if (model.meshCount == 0) continue;

        if (std.c.getenv("DF_ASSET_AUTHORED") != null) gunart.surface(model, z);

        const box = rl.GetModelBoundingBox(model);

        render.test_models[count] = model;
        row += box.max.x - box.min.x + 1.5;
        count += 1;
    }

    const dist = if (std.c.getenv("DF_ASSET_DIST")) |t| std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 4 else 4;
    const turn = if (std.c.getenv("DF_ASSET_YAW")) |t| std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0 else 0;
    const lift = if (std.c.getenv("DF_ASSET_LIFT")) |t| std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0 else 0;
    const fwd = shared.math.flatDir(g.yaw);
    const side = fwd.cross(shared.math.up);
    var offset: f32 = -(row - 1.5) / 2;

    for (render.test_models[0..count], 0..) |model, i| {
        const box = rl.GetModelBoundingBox(model.?);
        const half = (box.max.x - box.min.x) / 2;
        const at = g.player.pos.add(fwd.scale(dist + (box.max.z - box.min.z) / 2)).add(side.scale(offset + half));
        const ground = shared.terrain.height(at.x, at.z);

        offset += half * 2 + 1.5;
        render.test_spots[i] = mesh_mod.transform(.{ .x = at.x, .y = ground + lift, .z = at.z }, mesh_mod.Basis.yawed(g.yaw + std.math.pi + turn), 1);
    }

    render.test_authored = std.c.getenv("DF_ASSET_AUTHORED") != null;
    g.bots_off = true;
}

fn nearUsable(g: *Game) bool {
    if (driving.driving() or air.flying()) return true;

    if (g.dead > 0) return false;

    return g.near_drop != null or (battle.playing(g) and battle.state.near != null) or nearRide(g);
}

fn nearRide(g: *Game) bool {
    if (air.nearest(g) != null or arms.near(g)) return true;

    const at = g.player.center();

    for (g.vehicles) |v| {
        if (v.alive() and shared.vehicle.usableBy(at, v)) return true;
    }

    return false;
}

var scale_override: f32 = 0;

var scenery_store: propart.Props = .{};
var bench_gpu: u32 = 0;

pub var go_home = false;
var first_session = true;
var kept_renderer: ?gfx.Renderer = null;
var shot_frames: u32 = 0;
var phone_cam: [92]u8 = @splat(0);
var phone_cam_len: usize = 0;
pub var kept_arts: ?[shared.weapons.count]gunart.Art = null;
pub var kept_rig: ?soldier.Rig = null;
pub var kept_kit: ?soldier.Kit = null;

fn benchRelaunch() void {
    go_home = true;
}

fn sceneScale() f32 {
    if (scale_override > 0) return scale_override;

    if (bench.active and !bench.adaptive) return bench.scale;

    // Honour a native selection even if a lower preset accumulated frame debt.
    if (galaxy_a21s and settings.render_scale == 1) return 1;
    return settings.render_scale * auto_scale;
}

fn adaptScale(dt: f32) void {
    if (!assets.mobile or scale_override > 0 or (bench.active and !bench.adaptive)) return;
    if (galaxy_a21s and settings.render_scale == 1) return;

    const refresh = bench.refresh();
    const period = 1 / (if (refresh > 0) refresh else 60);
    const floor = @min(1, min_scale / settings.render_scale);
    const step = 0.075;

    auto_scale = @max(auto_scale, floor);
    // Accumulate only time beyond the display budget. Bound a single hitch's
    // contribution so one late frame cannot drop the resolution by itself.
    const over = @min(dt - period * 1.015, period);
    frame_debt = std.math.clamp(frame_debt + over, 0, period * 2);
    fast_time = if (frame_debt < period * 0.5) fast_time + dt else 0;

    if (frame_debt > period * 1.75 and auto_scale > floor) {
        auto_scale = @max(floor, auto_scale - step);
        frame_debt = 0;
        fast_time = 0;
    } else if (fast_time > 12 and auto_scale < 1) {
        auto_scale = @min(1, auto_scale + step);
        fast_time = 0;
        frame_debt = 0;
    }
}

fn fireTest(game: *Game, controls: *game_mod.Controls) void {
    controls.fire_down = true;
    controls.fire_pressed = fire_log % 6 == 0;
    fire_log += 1;

    if (fire_log % 30 == 0) std.debug.print("FIRETEST seat={?d} place={d} can={} mag={d} pitch={d:.2}\n", .{ driving.seat, driving.place, driving.canShoot(game, shared.math.lookDir(game.yaw, game.pitch)), game.arsenal.current().mag, game.pitch });
}

var fixed_step: ?f32 = null;
var drive_clock: f32 = 0;
var drive_frame: u32 = 0;

fn driveKeys(game: *const Game, controls: *game_mod.Controls, dt: f32) void {
    const spec = std.c.getenv("DF_DRIVEKEYS") orelse return;

    if (!game.racing or game.race.phase != .running) return;

    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');
    const start = std.fmt.parseFloat(f32, it.next() orelse "5") catch 5;
    const period = std.fmt.parseFloat(f32, it.next() orelse "0.7") catch 0.7;

    drive_clock += dt;
    controls.forward = 1;

    if (period <= 0 or drive_clock < start) return;

    const n: u32 = @intFromFloat((drive_clock - start) / period);

    controls.right = if (n % 2 == 0) -1 else 1;
}

var press_clock: f32 = 0;

fn pressKeys(controls: *game_mod.Controls, dt: f32) void {
    const spec = std.c.getenv("DF_PRESS") orelse return;

    press_clock += dt;

    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

    while (it.next()) |step| {
        var part = std.mem.tokenizeScalar(u8, step, ':');
        const from = std.fmt.parseFloat(f32, part.next() orelse continue) catch continue;
        const to = std.fmt.parseFloat(f32, part.next() orelse continue) catch continue;

        if (press_clock < from or press_clock >= to) continue;

        for (part.next() orelse continue) |key| switch (key) {
            'W' => controls.forward = 1,
            'S' => controls.forward = -1,
            'A' => controls.right = -1,
            'D' => controls.right = 1,
            '_' => controls.jump = true,
            'C' => controls.jet_descend = true,
            '^' => controls.boost = true,
            'H' => controls.sprint = true,
            'K' => controls.crouch = true,
            'L' => controls.fire_down = true,
            'R' => controls.aim = true,
            'G' => controls.turret = true,
            'N' => controls.grenade = true,
            'X' => controls.trick = true,
            'E' => controls.special = true,
            'V' => controls.third = press_clock - dt < from,
            'Z' => if (press_clock - dt < from) @import("battlescope.zig").toggle(),
            else => {},
        };
    }
}

fn driveLog(game: *const Game, view: anytype, raw_dt: f32) void {
    const spec = std.c.getenv("DF_DRIVELOG") orelse return;

    if (!game.racing or game.race.phase != .running) return;

    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');
    const start = std.fmt.parseFloat(f32, it.next() orelse "5") catch 5;
    const count = std.fmt.parseInt(u32, it.next() orelse "600", 10) catch 600;

    if (drive_clock < start) return;

    const alpha = game.accumulator / shared.movement.dt;
    const car = game.vehicles[shared.race.player_slot];
    const shown = driving.drawn(car, alpha);
    const basis = vehicleart.bodyBasis(shown);
    const at = car.prev.lerp(car.pos, alpha);
    const cam_yaw = std.math.atan2(view.forward.x, view.forward.z);
    const car_yaw = std.math.atan2(basis.z.x, basis.z.z);
    const roll = std.math.asin(std.math.clamp(view.right.y, -1, 1));

    std.debug.print("DRV {d} {d:.5} {d:.4} {d:.4} {d:.3} {d:.5} {d:.6} {d:.6} {d:.6} {d:.5} {d:.5} {d:.5} {d:.6} {d:.6} {d:.4}\n", .{ drive_frame, raw_dt, alpha, drive_clock, car.speed, car.steer, car.yaw, car_yaw, car.yaw_rate, at.x, at.z, view.eye.x, view.eye.y, view.eye.z, cam_yaw });
    std.debug.print("DRW {d} {d:.6} {d:.4} {d:.3}\n", .{ drive_frame, roll, render.base_fov + driving.fov_extra + driving.fov_widen, shown.steer });
    drive_frame += 1;

    if (drive_frame >= count) std.c.exit(0);
}

var rec_frame: u32 = 0;
var rec_taken: u32 = 0;

fn raceRecord(game: *const Game, time: f32) void {
    const spec = std.c.getenv("DF_RACEREC") orelse return;
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');
    const start = std.fmt.parseFloat(f32, it.next() orelse "30") catch 30;
    const count = std.fmt.parseInt(u32, it.next() orelse "60", 10) catch 60;
    const every = @max(1, std.fmt.parseInt(u32, it.next() orelse "1", 10) catch 1);

    if (time < start) return;

    defer rec_frame += 1;

    if (rec_frame % every != 0) return;

    const dir = std.mem.sliceTo(std.c.getenv("DF_RECDIR") orelse "rec", 0);
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/r{d:0>4}.png", .{ dir, rec_taken }, 0) catch return;

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(path.ptr);
    std.debug.print("RECFOV {d} speed={d:.1} fov={d:.1}\n", .{ rec_taken, game.vehicles[shared.race.player_slot].speed * 3.6, render.base_fov + driving.fov_extra });
    rec_taken += 1;

    if (rec_taken >= count) std.c.exit(0);
}

var ram_done = false;

fn raceRam(game: *Game) void {
    const spec = std.c.getenv("DF_RACE_RAM") orelse return;

    if (ram_done or game.race.phase != .running or game.race.clock < 2.5) return;

    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');
    const d = std.fmt.parseFloat(f32, it.next() orelse "200") catch 200;
    const angle = std.fmt.parseFloat(f32, it.next() orelse "0.5") catch 0.5;
    const speed = std.fmt.parseFloat(f32, it.next() orelse "60") catch 60;
    const t = &shared.race.route.track;
    const i = t.indexAt(d);
    const sample = t.at(i);
    const car = &game.vehicles[shared.race.player_slot];
    const dir = sample.tangent.scale(@cos(angle)).add(sample.right.scale(@sin(angle)));
    var at = t.point(d, 0);

    at.y = shared.terrain.height(at.x, at.z);
    car.pos = at;
    car.prev = at;
    car.yaw = std.math.atan2(dir.x, dir.z);
    car.speed = speed;
    car.side = 0;
    car.yaw_rate = 0;
    game.race.racers[shared.race.player_slot].hint = @intCast(i);
    game.yaw = car.yaw;
    ram_done = true;
}

fn raceCheck(game: *const Game) void {
    const car = game.vehicles[shared.race.player_slot];
    const eye = driving.last_eye;
    const ground = shared.terrain.height(car.pos.x, car.pos.z);
    const sunk = car.alive() and (car.pos.y < ground - 2.5 or car.pos.y + car.spec().height < models_mod.floor_level + 0.3);
    const buried = eye.y < shared.terrain.height(eye.x, eye.z) - 0.4;
    const scanned = if (shared.maps.current()) |d| d.scan else false;
    const bare = scanned and (!track.active() or trackside.drawn_tris == 0);

    if (game.race.escapes > 0) {
        std.log.err("race selfcheck: {d} racers got past a wall", .{game.race.escapes});

        if (std.c.getenv("DF_TEST") != null) std.c.exit(4);
    }

    if (!sunk and !buried and !bare) return;

    std.log.err("race selfcheck: floor {d:.1} car {d:.1} {d:.1} {d:.1} ground {d:.1} eye {d:.1} {d:.1} {d:.1} road {} tris {d}", .{ models_mod.floor_level, car.pos.x, car.pos.y, car.pos.z, ground, eye.x, eye.y, eye.z, track.active(), trackside.drawn_tris });

    if (std.c.getenv("DF_TEST") != null) std.c.exit(3);
}

var timed_taken: usize = 0;
var tris_frames: u32 = 0;
var logged_laps: [shared.race.racer_count]u8 = @splat(0);

fn raceLog(game: *const Game) void {
    if (std.c.getenv("DF_RACELOG") == null) return;

    for (game.race.racers, 0..) |r, i| {
        if (r.lap == logged_laps[i]) continue;

        logged_laps[i] = r.lap;
        std.debug.print("racelap racer {d} lap {d} last {d:.2} total {d:.2} length {d:.0}\n", .{ i, r.lap, r.last_lap, r.total, shared.race.route.track.length });
    }
}

var mask_step: u8 = 0;
var mask_keep: u32 = 0;

fn timedShots(time: f32) void {
    const prefix = std.c.getenv("DF_SNAPS") orelse return;

    if (keytest.shot()) {
        var name: [512]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}_key{d}.png", .{ std.mem.sliceTo(prefix, 0), keytest.index() }, 0) catch return;

        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(file.ptr);
    }

    if (mask_step > 0) {
        var name: [512]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}_{d}{s}.png", .{ std.mem.sliceTo(prefix, 0), timed_taken - 1, if (mask_step == 1) "a" else "b" }, 0) catch return;

        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(file.ptr);
        mask_step = if (mask_step == 1) 2 else 0;
        render.skip = if (mask_step == 2) mask_keep | 1 | 256 else mask_keep;

        return;
    }

    var it = std.mem.splitScalar(u8, std.mem.sliceTo(std.c.getenv("DF_SNAPAT") orelse "10", 0), ',');
    var i: usize = 0;

    while (it.next()) |text| : (i += 1) {
        if (i < timed_taken) continue;

        const at = std.fmt.parseFloat(f32, text) catch return;

        if (time < at) return;

        var name: [512]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}_{d}.png", .{ std.mem.sliceTo(prefix, 0), i }, 0) catch return;

        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(file.ptr);
        std.debug.print("snap {d} at {d:.1}\n", .{ i, time });
        timed_taken = i + 1;

        if (std.c.getenv("DF_SNAPMASK") != null) {
            mask_keep = render.skip;
            mask_step = 1;
            render.skip = mask_keep | 1 | 256 | 4096;
        }

        return;
    }
}

var drone_taken: usize = 0;

fn droneShots() void {
    const prefix = std.c.getenv("DF_DRONESNAPS") orelse return;

    if (!dronemode.active) return;

    var it = std.mem.splitScalar(u8, std.mem.sliceTo(std.c.getenv("DF_DRONESNAPAT") orelse "10", 0), ',');
    var i: usize = 0;
    var left: usize = 0;

    while (it.next()) |text| : (i += 1) {
        if (i < drone_taken) continue;

        left += 1;

        const at = std.fmt.parseFloat(f32, text) catch return;

        if (dronematch.clock < at or left > 1) continue;

        var name: [512]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}_{d}.png", .{ std.mem.sliceTo(prefix, 0), i }, 0) catch return;

        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(file.ptr);
        drone_taken += 1;
    }

    if (left == 0) std.c.exit(0);
}

fn droneWarp() f32 {
    const raw = std.c.getenv("DF_DRONE_WARP") orelse return 1;

    return std.math.clamp(std.fmt.parseFloat(f32, std.mem.sliceTo(raw, 0)) catch 1, 1, 8);
}

extern "c" fn setenv(name: [*:0]const u8, value: [*:0]const u8, overwrite: c_int) c_int;

var shot_list: usize = 0;

fn nextShot() bool {
    if (builtin.os.tag == .windows) return false;

    const spec = std.mem.sliceTo(std.c.getenv("DF_SHOTS") orelse return false, 0);
    var it = std.mem.tokenizeAny(u8, spec[@min(shot_list, spec.len)..], "; ");
    const cam = it.next() orelse return false;
    const file = it.next() orelse return false;
    var cam_buf: [128]u8 = undefined;
    var file_buf: [512]u8 = undefined;

    shot_list += it.index;

    _ = setenv("DF_CAM", std.fmt.bufPrintSentinel(&cam_buf, "{s}", .{cam}, 0) catch return false, 1);
    _ = setenv("DF_SHOT", std.fmt.bufPrintSentinel(&file_buf, "{s}", .{file}, 0) catch return false, 1);

    shot_frames = shotFrame() -| 70;

    return true;
}

fn shotFrame() u32 {
    const at = std.c.getenv("DF_SHOTAT") orelse return 120;

    return std.fmt.parseInt(u32, std.mem.sliceTo(at, 0), 10) catch 120;
}

fn rideTest(game: *Game) void {
    if (!driving.driving()) {
        if (std.c.getenv("DF_CAR")) |pick| {
            const i = std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0;

            if (i < game.vehicles.len and game.vehicles[i].alive()) driving.start(game, i);
        }
    }

    if (!driving.driving()) {
        for (game.vehicles, 0..) |v, i| {
            if (v.alive()) {
                driving.start(game, i);
                break;
            }
        }
    }

    const v = driving.current(game) orelse return;

    if (std.c.getenv("DF_RYAW")) |t| game.yaw = v.yaw + (std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0);
    if (std.c.getenv("DF_RPITCH")) |t| game.pitch = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch game.pitch;
}

fn rideCamera(game: *Game, base: rl.Camera3D, spec: []const u8, render_view: *game_mod.View) rl.Camera3D {
    const v = driving.current(game) orelse return base;
    const side = std.fmt.parseFloat(f32, spec) catch 3;
    const at = v.pos.add(.{ .y = 1.2 });
    const ahead = if (std.c.getenv("DF_RFWD")) |t| std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 1.2 else 1.2;
    const up = if (std.c.getenv("DF_RUP")) |t| std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0.6 else 0.6;
    const eye = at.add(v.right().scale(side)).add(v.forward().scale(ahead)).add(.{ .y = up });
    var cam = base;

    // Scene visibility must follow the diagnostic camera as well as the frustum.
    render_view.eye = eye;
    render_view.forward = at.sub(eye).normalize();
    render_view.right = render_view.forward.cross(shared.math.up).normalize();
    render_view.up = render_view.right.cross(render_view.forward);

    cam.position = .{ .x = eye.x, .y = eye.y, .z = eye.z };
    cam.target = .{ .x = at.x, .y = at.y, .z = at.z };
    cam.up = .{ .x = 0, .y = 1, .z = 0 };

    return cam;
}

fn scopeBox(width: c_int, height: c_int) void {
    const aspect = @as(f32, @floatFromInt(rl.GetScreenHeight())) / @as(f32, @floatFromInt(rl.GetScreenWidth()));
    const wide = @min(width, @as(c_int, @intFromFloat(@ceil(@as(f32, @floatFromInt(width)) * aspect))) + 4);

    rlgl.rlEnableScissorTest();
    rlgl.rlScissor(@divTrunc(width - wide, 2), 0, wide, height);
}

// At full scale on the A21s the two existing scene targets let Suburb
// finish sooner, including the display copy. Keep the HUD on the screen.
fn bufferNativeScene() bool {
    return assets.mobile and galaxy_a21s and gfx.combatMap() and sceneScale() == 1;
}

fn finished(game: *const game_mod.Game, post: bool) bool {
    return !assets.mobile and post and
        shared.terrain.current != .prism and !fpvcam.wanted() and !dronereplay.split() and
        !hud.scopeFilled(game);
}

fn sceneTarget(game: *const game_mod.Game, post: bool) ?rl.RenderTexture2D {
    if (finished(game, post) and !nitroview.racing and !bufferNativeScene()) return null;
    if (sceneScale() >= 0.99 and shared.terrain.current != .prism and !nitroview.racing and !bufferNativeScene() and !fpvcam.wanted() and !dronereplay.split()) return null;

    const width = if (assets.mobile) rl.GetScreenWidth() else rl.GetRenderWidth();
    const height = if (assets.mobile) rl.GetScreenHeight() else rl.GetRenderHeight();
    const scale = sceneScale();
    const w: c_int = @intFromFloat(@max(64, @as(f32, @floatFromInt(width)) * scale));
    const h: c_int = @intFromFloat(@max(64, @as(f32, @floatFromInt(height)) * scale));

    const slot = &scene_targets[scene_target_index];
    scene_target_index = (scene_target_index + 1) % scene_targets.len;

    if (slot.*) |rt| {
        if (rt.texture.width == w and rt.texture.height == h) {
            if (scene_settle != 0 and rl.GetTime() > scene_settle) return settledTarget(slot, rt);

            return rt;
        }

        rl.UnloadRenderTexture(rt);
        slot.* = null;
    }

    const rt = loadTarget(w, h) orelse return null;

    scene_late = true;

    if (vram.wanted()) scene_settle = rl.GetTime() + vram.settle_time;

    slot.* = rt;

    return rt;
}

fn loadTarget(w: c_int, h: c_int) ?rl.RenderTexture2D {
    const rt = rl.LoadRenderTexture(w, h);

    if (rt.id == 0) return null;

    rl.SetTextureFilter(rt.texture, rl.TEXTURE_FILTER_BILINEAR);

    return rt;
}

fn settledTarget(slot: *?rl.RenderTexture2D, old: rl.RenderTexture2D) rl.RenderTexture2D {
    scene_settle = 0;

    if (!vram.wanted()) return old;

    const before = vram.left();
    const rt = loadTarget(old.texture.width, old.texture.height) orelse return old;

    rl.UnloadRenderTexture(old);
    slot.* = rt;
    scene_late = !vram.placed(before, rt.texture.width, rt.texture.height, 8);

    return rt;
}

fn wantedSamples() c_int {
    return if (settings.msaa and !(race.active and settings.preset == .high)) 2 else 0;
}

fn reserveMemory() void {
    if (!vram.wanted()) return;

    scene_targets[0] = loadTarget(rl.GetRenderWidth(), rl.GetRenderHeight());
    gfx.reserveTargets(wantedSamples());
}

fn secureMemory(carried: *?gfx.Renderer) void {
    vram.free();

    if (!vram.wanted()) return;

    if (carried.*) |*r| r.secure(wantedSamples()) else if (kept_renderer) |*r| r.secure(wantedSamples());

    const late = scene_targets[0] orelse return;

    if (!scene_late) return;

    vram.settle(1);
    _ = settledTarget(&scene_targets[0], late);
}

fn viewer(path: [:0]const u8) void {
    rl.InitWindow(1280, 720, "Ironflare viewer");
    defer rl.CloseWindow();
    rl.SetTargetFPS(30);

    const model = rl.LoadModel(path.ptr);
    const box = rl.GetModelBoundingBox(model);
    const size = @max(box.max.x - box.min.x, @max(box.max.y - box.min.y, box.max.z - box.min.z));
    const center: rl.Vector3 = .{ .x = (box.min.x + box.max.x) / 2, .y = (box.min.y + box.max.y) / 2, .z = (box.min.z + box.max.z) / 2 };
    var angle: f32 = 0.7;

    while (!rl.WindowShouldClose()) {
        angle += rl.GetFrameTime() * 0.5;

        const cam: rl.Camera3D = .{
            .position = .{ .x = center.x + @cos(angle) * size * 1.3, .y = center.y + size * 0.45, .z = center.z + @sin(angle) * size * 1.3 },
            .target = center,
            .up = .{ .y = 1 },
            .fovy = 40,
            .projection = rl.CAMERA_PERSPECTIVE,
        };

        rl.BeginDrawing();
        rl.ClearBackground(.{ .r = 120, .g = 136, .b = 160, .a = 255 });
        rl.BeginMode3D(cam);
        rl.DrawModel(model, .{}, 1, rl.WHITE);
        rl.EndMode3D();
        rl.EndDrawing();
    }
}

var show_loading = false;
var world_done = std.atomic.Value(bool).init(false);

fn buildWorldThread() void {
    buildWorld();
    world_done.store(true, .release);
}

fn buildWorld() void {
    shared.world.build(std.heap.page_allocator);

    if (std.mem.startsWith(u8, @tagName(shared.terrain.current), "battle_")) @import("wallfit.zig").fit();
}

fn buildWorldAnimated() void {
    if (!show_loading) return buildWorld();

    const thread = std.Thread.spawn(.{}, buildWorldThread, .{}) catch return buildWorld();
    var p: f32 = 0.1;

    while (!world_done.load(.acquire)) {
        p += (0.33 - p) * 0.02;
        loadStep("Building map", p);
        rl.WaitTime(0.001);
    }

    thread.join();
}

const GroundBake = struct {
    done: std.atomic.Value(bool) = .init(false),
    thread: ?std.Thread = null,
    ready: bool = false,
    left: bool = false,

    fn begin(bake: *GroundBake) void {
        models_mod.dropGroundMap();
        bake.left = true;

        if (jobs.enabled) bake.thread = std.Thread.spawn(.{}, run, .{bake}) catch null;
    }

    fn run(bake: *GroundBake) void {
        jobs.background();
        bake.ready = models_mod.groundBake();
        bake.done.store(true, .release);
    }

    fn finish(bake: *GroundBake) void {
        if (!bake.left) return;

        bake.left = false;

        if (bake.thread) |thread| {
            while (!bake.done.load(.acquire)) {
                loadStep("Preparing terrain", 0.6);
                rl.WaitTime(0.0005);
            }

            thread.join();
        } else bake.ready = models_mod.groundBake();

        if (bake.ready) models_mod.groundUpload();
    }
};

fn startAhead() void {
    if (assets.mobile) {
        jobs.pin(0xffff);
        pinned = null;
    }

    programcache.loading(@tagName(shared.terrain.current));

    for (shared.weapons.specs, 0..) |spec, i| {
        if (kept_arts == null or kept_arts.?[i].body == null) readahead.start("gun {s}", .{spec.name});
    }

    if (!gunart.optics_loaded) readahead.start("optics", .{});

    readahead.start("map {s}", .{@tagName(shared.terrain.current)});

    if (kept_renderer == null) readahead.start("renderer", .{});
    if (kept_rig == null) readahead.start("rig", .{});

    soldier.Rig.startLooks(if (kept_rig) |rig| rig.looks_loaded else 0);

    if (kept_kit == null) readahead.start("kit", .{});
}

var tick_label: [:0]const u8 = "Loading";
var tick_progress: f32 = 0;

var shown_at: f64 = 0;

fn loadTick() void {
    if (!show_loading or rl.GetTime() - shown_at < 1.0 / 60.0) return;

    tick_progress = @min(tick_progress + 0.004, 0.97);
    loadStep(tick_label, tick_progress);
}

fn loadStep(label: [:0]const u8, progress: f32) void {
    if (!show_loading) return;

    tick_label = label;
    tick_progress = @max(tick_progress, progress);
    // Count useful work *after* the swap. Otherwise a vsynced loading frame
    // can exhaust the entire interval and force another swap on every asset.
    if (rl.GetTime() - shown_at < 1.0 / 60.0) return;
    net.pump();
    mapselect.loading(label, tick_progress);
    shown_at = rl.GetTime();
}

extern fn mallopt(param: c_int, value: c_int) callconv(.c) c_int;

fn releaseHeap() void {
    if (!assets.mobile) {
        memlog.playing();

        return;
    }

    const purge_all = -104;
    const purge = -101;

    if (mallopt(purge_all, 0) == 0) _ = mallopt(purge, 0);
}

pub fn main() void {
    if (!assets.mobile) surfaceaudit.init();
    carlab.init();
    memlog.loading();
    memlog.at("main");
    walkcam.lodSwitch();

    assets.settle();
    pack.install();
    theme.keepImmersive();

    if (std.c.getenv("DF_SKIP")) |t| render.skip = std.fmt.parseInt(u32, std.mem.sliceTo(t, 0), 10) catch 0;

    if (std.c.getenv("DF_PVSGEN")) |out| {
        const map = std.c.getenv("DF_MAP") orelse return;
        shared.terrain.current = shared.terrain.selected(std.mem.sliceTo(map, 0)) orelse return;
        shared.terrain.configure();
        buildWorld();
        pvs.generate(std.mem.sliceTo(out, 0), @tagName(shared.terrain.current));

        return;
    }

    if (std.c.getenv("DF_VIEW")) |v| {
        const path = std.mem.sliceTo(v, 0);
        if (!assets.mobile) {
            if (std.c.getenv("DF_VIEW_MATERIAL")) |mode| return @import("materialview.zig").show(path, std.mem.span(mode));
        }
        return viewer(path);
    }

    if (!assets.mobile) settings.load();

    if (std.c.getenv("DF_FX")) |t| settings.effects = std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch settings.effects;

    if (assets.mobile) {
        rl.SetConfigFlags(@intCast(rl.FLAG_VSYNC_HINT | rl.FLAG_FULLSCREEN_MODE));
        rl.InitWindow(0, 0, "Ironflare");
        keepScreenOn();
    } else {
        const msaa: c_uint = if (settings.msaa) rl.FLAG_MSAA_4X_HINT else 0;
        const vsync: c_uint = if (settings.vsync) rl.FLAG_VSYNC_HINT else 0;

        const unfocused: c_uint = if (std.c.getenv("DF_TEST") != null) rl.FLAG_WINDOW_UNFOCUSED else 0;
        const hidden: c_uint = if (std.c.getenv("DF_HIDDEN") != null) rl.FLAG_WINDOW_HIDDEN else 0;

        const dpi_aware: c_uint = if (builtin.os.tag == .macos or builtin.os.tag == .windows) rl.FLAG_WINDOW_HIGHDPI else 0;

        rl.SetConfigFlags(@intCast(vsync | rl.FLAG_WINDOW_RESIZABLE | msaa | unfocused | hidden | dpi_aware));
        openSessionLog();
        defer logLine("exit normal", .{});
        rl.InitWindow(winSize(0, 1280), winSize(1, 720), if (std.c.getenv("DF_TEST") != null) "ironflare-test" else "Ironflare");
        vsync_on = settings.vsync;

        const icon = rl.LoadImageFromMemory(".png", icon_png, icon_png.len);

        rl.SetWindowIcon(icon);
        rl.UnloadImage(icon);
    }
    defer rl.CloseWindow();
    defer gfx.releaseCachedSky();

    memlog.at("window");
    // Animation decoding is CPU-only. Overlap it with fonts, UI and renderer
    // initialization for both the lobby and direct map launches.
    menustage.prefetch();
    audio.init(bench.raceBenchmarkMuted());
    memlog.at("audio");
    defer audio.deinit();
    defer @import("waterfx.zig").deinit();
    defer @import("courtfx.zig").deinit();
    defer @import("swordfx.zig").drop();

    _ = rl.SetGamepadMappings(controller_db);
    rl.SetWindowMinSize(640, 360);
    rl.SetExitKey(rl.KEY_NULL);
    rl.DisableCursor();

    if (assets.mobile) {
        var model: [92]u8 = undefined;
        const len = __system_property_get("ro.product.model", &model);
        galaxy_a21s = len > 0 and std.mem.eql(u8, model[0..@intCast(len)], "SM-A217F");
        if (galaxy_a21s) bench.scale = 1;
        settings.load();
        scale_override = walkcam.setting("DF_SCALE", "debug.df.scale") orelse 0;
    } else {
        bench.scale = walkcam.setting("DF_BENCH_SCALE", "") orelse bench.scale;
    }

    @import("net.zig").restoreLogin();

    menu.touch_enabled = touch_mod.active();
    applyLive();

    theme.syncDpi();
    theme.init();
    memlog.at("theme");
    @import("calib.zig").run();

    if (!assets.mobile) if (std.c.getenv("DF_INSPECT") != null) return @import("inspect.zig").run();

    @import("touchedit.zig").load();

    var ui_buf: [1024]u8 = undefined;
    const ui_dir = assets.dir(&ui_buf, "ui");

    bench.relaunch = &benchRelaunch;
    jobs.start(@min(jobs.max_workers, (std.Thread.getCpuCount() catch 1) -| 1));
    jobs.enabled = threadsWanted();

    if (assets.mobile) pinMain();

    if (!assets.mobile) reserveMemory();

    memlog.at("before sessions");
    while (session(ui_dir)) {}
}

var pinned: ?u16 = null;
var fast_cores: ?u16 = null;

fn pinMain() void {
    var prop: [92]u8 = @splat(0);
    const forced: u16 = if (__system_property_get("debug.df.pin", &prop) > 0) std.fmt.parseInt(u16, std.mem.sliceTo(&prop, 0), 16) catch 0 else 0;
    if (fast_cores == null) fast_cores = jobs.fastCores();

    const mask = if (forced != 0) forced else fast_cores.?;

    if (pinned == mask) return;

    jobs.pin(mask);
    pinned = mask;
}

fn threadsWanted() bool {
    if (assets.mobile) {
        var prop: [92]u8 = @splat(0);

        return !(__system_property_get("debug.df.threads", &prop) > 0 and prop[0] == '0');
    }

    const env = std.c.getenv("DF_THREADS") orelse return true;

    return env[0] != '0';
}

fn session(ui_dir: []const u8) bool {
    var carried: ?gfx.Renderer = null;
    const first = first_session;
    memlog.loading();
    memlog.at("session start");

    first_session = false;
    go_home = false;
    show_loading = false;
    tick_progress = 0;
    shown_at = -1;
    auto_scale = 1;
    frame_debt = 0;
    fast_time = 0;
    gfx.clock = null;
    world_done.store(false, .release);
    race.resetSelection();

    if (bench.boot()) |chosen| {
        shared.terrain.current = chosen;
        if (bench.badminton) {
            matchsetup.clear();
            const court = @import("tennis.zig");
            court.on = true;
            court.duel = true;
            court.auto = true;
            game_mod.team_mode = .tdm3;
        }
        race.active = race.isRaceMap(chosen);
        show_loading = true;
        mapselect.setDir(ui_dir);

        if (assets.mobile) {
            var pick: [92]u8 = @splat(0);

            if (__system_property_get("debug.df.racecar", &pick) > 0) race.config.player_car = std.fmt.parseInt(u8, std.mem.sliceTo(&pick, 0), 10) catch 0;

            var off: [92]u8 = @splat(0);

            brawl.disabled = __system_property_get("debug.df.nobrawl", &off) > 0 and off[0] == '1';
        } else {
            if (std.c.getenv("DF_RACE_CAR")) |pick| race.config.player_car = std.fmt.parseInt(u8, std.mem.sliceTo(pick, 0), 10) catch 0;

            brawl.disabled = std.c.getenv("DF_NOBRAWL") != null;
        }
    } else if (first and std.c.getenv("DF_MAP") != null) {
        const name = std.mem.sliceTo(std.c.getenv("DF_MAP").?, 0);
        const map = shared.terrain.selected(name) orelse {
            std.debug.print("Map {s} is unavailable.\n", .{name});
            return false;
        };

        shared.terrain.current = map;
        race.active = race.isRaceMap(shared.terrain.current) and std.c.getenv("DF_FREECAM") == null;

        brawl.disabled = std.c.getenv("DF_NOBRAWL") != null;

        jetmode.env();

        if (std.c.getenv("DF_DRONE")) |d| dronemode.pending = std.meta.stringToEnum(dronemode.Mode, std.mem.sliceTo(d, 0)) orelse .free;

        if (race.active) {
            if (std.c.getenv("DF_RACE_CAR")) |pick| race.config.player_car = std.fmt.parseInt(u8, std.mem.sliceTo(pick, 0), 10) catch 0;
            if (std.c.getenv("DF_RACE_LAPS")) |count| race.config.laps = std.fmt.parseInt(u8, std.mem.sliceTo(count, 0), 10) catch 3;
            if (std.c.getenv("DF_RACE_LEVEL")) |level| race.config.difficulty = std.meta.stringToEnum(shared.race.Difficulty, std.mem.sliceTo(level, 0)) orelse .normal;
        }
    } else {
        if (settings.frozen) {
            settings.frozen = false;
            settings.load();
            applyLive();
        }

        backdrop.reuse = kept_renderer;

        const picked = lobby.run(ui_dir, &applyLive);

        carried = backdrop.finish();
        memlog.at("lobby done");

        const chosen = picked orelse {
            if (carried) |r| kept_renderer = r;

            mapselect.release(null);

            return go_home;
        };

        theme.dropDisplay();
        mapselect.release(chosen);
        shared.terrain.current = chosen;
        race.active = race.pending and race.isRaceMap(chosen);
        race.pending = false;

        if (net.active and net.race_room) {
            raceonline.configure(net.race_rules);
            race.active = true;
        }

        if (net.active and net.drone_room) {
            dronemode.pending = net.drone_mode;
            dronemissions.picked = net.drone_pick;
        }
        show_loading = true;
    }

    if (!assets.mobile) {
        secureMemory(&carried);
        @import("groundpages.zig").trim();
    }

    gunart.tick = &loadTick;
    vehicleart.tick = &loadTick;

    if (std.c.getenv("DF_CARSTEER")) |d| vehicleart.pose_steer = std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch null;
    if (std.c.getenv("DF_CARLEAN")) |d| vehicleart.pose_lean = std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch null;

    assets.tick = &loadTick;

    defer assets.tick = null;

    startAhead();

    const load_tag = readahead.tag("map {s}", .{@tagName(shared.terrain.current)});

    loadStep("Building map", 0.1);

    if (std.c.getenv("DF_MENUSCENE") != null) menuscene.activate();

    shared.terrain.configure();
    if (!assets.mobile) @import("strain.zig").configure();
    buildWorldAnimated();
    if (!assets.mobile) @import("flora.zig").prepare();
    memlog.at("world built");

    if (std.c.getenv("DF_WORLDHASH") != null) {
        const h = shared.worldhash.hashes();
        const s = if (shared.world.spawns.len > 0) shared.world.spawns[0] else shared.math.Vec3{};

        std.debug.print("worldhash {s} placements {x} pieces {x} spots {x} ground {x} spawn {d:.2} {d:.2} {d:.2}\n", .{ @tagName(shared.terrain.current), h.placements, h.pieces, h.spots, h.ground, s.x, s.y, s.z });
    }

    defer {
        net.reset();
        audio.reset();
        cover.reset();
        raceside.unload();
        game_mod.online = false;
        game_mod.net_hit = null;
        game_mod.net_fire = null;
        game_mod.net_boom = null;
        parry.net_press = null;
        parry.net_claim = null;
        driving.seat = null;
        driving.place = 0;
        driving.cam_shake = 0;
        driving.fov_extra = 0;
        driving.boost_view = false;
        driving.lean = 0;
        dronemode.stop();
        jetlog.release();
        jetmode.stop();
        race.active = false;
        shared.world.reset(std.heap.page_allocator);
        mesh_mod.releaseScratch();

        releaseHeap();
    }

    pvs.load(@tagName(shared.terrain.current));

    if (bench.active) {
        const loaded: c_int = @intFromBool(pvs.loaded());

        rl.TraceLog(rl.LOG_INFO, "pvs %s loaded %i", @tagName(shared.terrain.current).ptr, loaded);
    }
    loadStep("Loading models", 0.35);

    if (std.c.getenv("DF_PHYSTEST") != null) {
        physTest();

        return false;
    }

    const Environment = shared.environment.Id;
    const selected = if (net.active) net.environment else if (std.c.getenv("DF_TOD")) |name|
        Environment.named(std.mem.span(name)) orelse .midday
    else
        @import("environmentpicker.zig").Picker.current();
    models_mod.configureWeather(selected);

    const models = models_mod.Models.build();
    memlog.at("models");

    defer models_mod.dropModels(models);

    var ground: GroundBake = .{};

    defer ground.finish();

    if (std.c.getenv("DF_NOGROUND") == null) ground.begin();

    var dir_buf: [1024]u8 = undefined;
    const app_dir = std.mem.span(rl.GetApplicationDirectory());
    const gun_dir = assets.dir(&dir_buf, "guns");
    loadStep("Loading weapons", 0.5);

    menustage.finishArts(gun_dir);

    const arts = kept_arts.?;
    memlog.at("arts");
    var sky_buf: [1024]u8 = undefined;
    const sky_path = assets.file(&sky_buf, "sky/sky.hdr");
    const reused = carried orelse kept_renderer;
    const renderer_tag = readahead.tag("renderer", .{});
    var renderer = reused orelse gfx.Renderer.init(sky_path, models.sky);
    var ground_buf: [1024]u8 = undefined;

    renderer.sky_mesh = models.sky;

    if (reused == null) renderer.loadGround(assets.dir(&ground_buf, "textures"));

    renderer.refine();
    if (!assets.mobile) gfx.prepareGrade();
    renderer_tag.end();

    const pristine = renderer;

    const ground_file: ?[:0]const u8 = switch (shared.maps.battle.kin(shared.terrain.current)) {
        .alpine => if (assets.mobile) "textures/alpine_ground.etc" else "textures/alpine_ground.png",
        .construction => if (assets.mobile) "textures/construction_ground.etc" else "textures/construction_ground.png",
        .desert => if (assets.mobile) "textures/frontier_ground.etc" else "textures/frontier_ground.png",
        .islands => if (assets.mobile) "textures/islands_ground.etc" else "textures/islands_ground.png",
        .japan => if (assets.mobile) "textures/japan_ground.etc" else "textures/japan_ground.png",
        else => null,
    };
    const detail_texture: rl.Texture2D = if (ground_file) |file| blk: {
        const path = assets.file(&ground_buf, file);
        const texture = if (assets.mobile)
            @import("etc.zig").load(path) orelse break :blk .{}
        else
            @import("mips.zig").load(path.ptr);
        renderer.useGround(texture);
        break :blk texture;
    } else .{};
    defer if (detail_texture.id != 0) rl.UnloadTexture(detail_texture);

    static_map = null;
    ao_map = null;

    defer {
        renderer.dropGround();
        renderer.useMapPrograms(false);

        var next = pristine;

        next.fx = renderer.fx;
        next.scenery = renderer.scenery;
        next.other_scenery = renderer.other_scenery;
        next.static_fbo = renderer.static_fbo;
        next.static_depth = renderer.static_depth;
        next.static_size = renderer.static_size;
        if (renderer.dyn_targets[0][0] != 0) {
            next.dyn_targets = renderer.dyn_targets;
            next.depth_skin = renderer.depth_skin;
            next.depth_bones = renderer.depth_bones;
        }

        kept_renderer = next;
    }

    if (std.c.getenv("DF_NOGROUND") == null) {
        const g0 = rl.GetTime();

        ground.finish();
        logLine("ground map {d:.0} ms", .{(rl.GetTime() - g0) * 1000});

        if (bench.active) {
            var vertices: u32 = 0;
            var triangles: u32 = 0;

            for (models_mod.chunks) |chunk| {
                vertices += @intCast(chunk.hi.vertexCount + chunk.lo.vertexCount);
                triangles += @intCast(chunk.hi.triangleCount + chunk.lo.triangleCount);
            }

            rl.TraceLog(rl.LOG_INFO, "terrain mesh storage %u vertices %u triangles", vertices, triangles);
        }
    }

    renderer.setGroundMap(models_mod.ground_map, models_mod.ground_extent);

    if (shared.terrain.current == .facility) {
        const mag = (renderer.sun_color[0] + renderer.sun_color[1] + renderer.sun_color[2]) / 3;

        renderer.sun_dir = (shared.math.Vec3{ .x = 0.5, .y = 0.66, .z = 0.56 }).normalize();
        renderer.sun_color = .{ mag * 1.1, mag * 1.02, mag * 0.92 };
        renderer.env_scale *= 0.8;
        renderer.grade_tint = .{ 1.03, 1.0, 0.96 };
        renderer.grade_sat = 1.1;
        renderer.fog = 0.0014;
        renderer.fog_color = .{ 0.72, 0.78, 0.84 };
        renderer.amb_sky = .{ 1.22, 1.2, 1.16 };
        renderer.amb_ground = .{ 1.18, 1.1, 0.98 };
        renderer.shade_tint = .{ 1.02, 1.0, 0.97 };
        renderer.zenith = .{ 0.06, 0.24, 0.6 };
    }

    if (shared.terrain.current == .conquest) {
        const mag = (renderer.sun_color[0] + renderer.sun_color[1] + renderer.sun_color[2]) / 3;

        renderer.sun_dir = (shared.math.Vec3{ .x = 0.55, .y = 0.62, .z = 0.56 }).normalize();
        renderer.sun_color = .{ mag * 1.22, mag * 0.98, mag * 0.74 };
        renderer.grade_tint = .{ 1.05, 1, 0.93 };
        renderer.grade_sat = 1.12;
        renderer.fog = 0.0016;
        renderer.fog_color = .{ 0.8, 0.8, 0.76 };
        renderer.amb_sky = .{ 0.92, 0.98, 1.15 };
        renderer.amb_ground = .{ 0.82, 0.7, 0.52 };
        renderer.shade_tint = .{ 0.9, 0.92, 1.05 };
        renderer.zenith = .{ 0.06, 0.22, 0.58 };
    }

    if (shared.terrain.current == .valley) {
        const mag = (renderer.sun_color[0] + renderer.sun_color[1] + renderer.sun_color[2]) / 3;

        renderer.sun_dir = (shared.math.Vec3{ .x = -0.6, .y = 0.64, .z = 0.47 }).normalize();
        renderer.sun_color = .{ mag * 1.2, mag * 1, mag * 0.78 };
        renderer.grade_tint = .{ 1.04, 1, 0.94 };
        renderer.grade_sat = 1.12;
        renderer.fog = 0.0021;
        renderer.fog_color = .{ 0.66, 0.74, 0.82 };
        renderer.amb_sky = .{ 0.9, 0.98, 1.18 };
        renderer.amb_ground = .{ 0.74, 0.7, 0.52 };
        renderer.shade_tint = .{ 0.9, 0.93, 1.05 };
        renderer.zenith = .{ 0.05, 0.24, 0.62 };
    }

    if (shared.terrain.current == .prism) {
        renderer.sun_dir = (shared.math.Vec3{ .x = 0.35, .y = 0.85, .z = 0.4 }).normalize();
        renderer.sun_color = .{ 1.0, 0.98, 0.94 };
        renderer.fog_color = .{ 0.24, 0.58, 0.63 };
        renderer.fog = 0.0036;
        renderer.grade_tint = .{ 1.0, 1.0, 1.0 };
        renderer.grade_sat = 1.05;
        renderer.exposure = 0.78;
    }

    if (shared.terrain.current == .courtyard) {
        const mag = (renderer.sun_color[0] + renderer.sun_color[1] + renderer.sun_color[2]) / 3;

        renderer.sun_dir = (shared.math.Vec3{ .x = 0.7, .y = 0.62, .z = 0.35 }).normalize();
        renderer.sun_color = .{ mag * 1.12, mag * 1.02, mag * 0.9 };
        renderer.grade_tint = .{ 1.02, 1, 0.97 };
        renderer.grade_sat = 1.08;
        renderer.fog = 0.0018;
        renderer.fog_color = .{ 0.78, 0.86, 0.96 };
        renderer.amb_sky = .{ 1.3, 1.3, 1.38 };
        renderer.amb_ground = .{ 1.3, 1.14, 0.98 };
        renderer.shade_tint = .{ 1.0, 0.98, 1.02 };
        renderer.zenith = .{ 0.08, 0.32, 0.74 };
    }

    if (shared.maps.currentPalette()) |p| renderer.applyPalette(p);
    if (!race.isRaceMap(shared.terrain.current)) renderer.clearCombatAir();

    renderer.applyEnvironment(selected);
    defer renderer.releaseEnvironment();
    if (std.c.getenv("DF_TEST") != null) std.debug.print("environment {s} on {s}\n", .{ @tagName(selected), @tagName(shared.terrain.current) });
    renderer.useMapPrograms(models_mod.ground_map != null);
    audio.rainfall = renderer.environment.rain;
    if (audio.rainfall > 0) @import("rain.zig").reset();
    @import("waterfx.zig").reset();

    var props_buf: [1024]u8 = undefined;
    const props_dir = assets.dir(&props_buf, "props");
    loadStep("Loading props", 0.65);
    scenery_store.load(std.heap.page_allocator, props_dir);
    memlog.at("props");
    pack.release();

    if (std.c.getenv("DF_BURIED")) |out| {
        scenery_store.bakeBuried(std.mem.sliceTo(out, 0));
        scenery_store.unload(std.heap.page_allocator);

        return false;
    }

    if (std.c.getenv("DF_SEENGEN")) |out| {
        scenery_store.bakeSeen(std.mem.sliceTo(out, 0));
        scenery_store.unload(std.heap.page_allocator);

        return false;
    }

    defer scenery_store.unload(std.heap.page_allocator);

    const scenery = &scenery_store;
    const icons = icons_mod.Icons.build(&arts, &models);

    defer icons.unload();

    var char_buf: [1024]u8 = undefined;
    const char_path = assets.file(&char_buf, "characters/soldier.glb");
    loadStep("Loading soldiers", 0.8);

    if (kept_rig == null or kept_rig.?.looksLeft()) vram.hold();

    if (kept_rig == null) kept_rig = soldier.Rig.load(char_path) else kept_rig.?.finishLooks(char_path);

    vram.free();

    const robot_lineup = if (std.c.getenv("DF_LINEUP")) |line| line[0] != 0 and !parading() else false;

    const needs_robots = survival.on or net.survival_live or std.c.getenv("DF_SURVIVAL") != null or robot_lineup;

    if (needs_robots) kept_rig.?.loadRobots();

    var rig = kept_rig.?;

    memlog.at("rig");
    defer kept_rig = rig;

    renderer.enableSkinning(&rig.model);

    const kit_tag = readahead.tag("kit", .{});

    if (kept_kit == null) kept_kit = soldier.Kit.build();

    kit_tag.end();

    const kit = kept_kit.?;
    const vehicle_art = assets.vehicles(vehicleHook());
    var cars_buf: [512]u8 = undefined;
    const cars_dir = assets.dir(&cars_buf, "cars");
    loadStep("Getting ready", 0.9);
    driving.stress_cars = std.c.getenv("DF_STRESSCARS") != null;

    if (assets.mobile) {
        var stress: [92]u8 = @splat(0);

        if (__system_property_get("debug.df.stresscars", &stress) > 0 and stress[0] == '1') driving.stress_cars = true;

        var nobikes: [92]u8 = @splat(0);

        driving.skip_bikes = __system_property_get("debug.df.nobikes", &nobikes) > 0 and nobikes[0] == '1';
    } else {
        driving.skip_bikes = std.c.getenv("DF_NOBIKES") != null;
    }

    if (!vehicle_art) driving.stress_cars = false;

    if (!net.active) {
        if (std.c.getenv("DF_MAP") != null and (std.c.getenv("DF_SURVIVAL") != null or std.c.getenv("DF_BATTLE") != null or std.c.getenv("DF_TENNIS") != null or std.c.getenv("DF_POINTS") != null or std.c.getenv("DF_SWORD") != null or std.c.getenv("DF_ONLY") != null)) {
            matchsetup.env();
            matchsetup.apply();
        }
    }

    if (!race.active) air.load();

    defer air.unload();

    arms.load();

    defer arms.unload();

    const font = theme.body;
    const test_seed = if (!assets.mobile and std.c.getenv("DF_TEST") != null) std.c.getenv("DF_TEST_SEED") else null;
    const default_seed: u64 = @intFromFloat(rl.GetTime() * 1000 + 7);
    const seed = if (test_seed) |raw| std.fmt.parseInt(u64, std.mem.span(raw), 10) catch default_seed else default_seed;
    var game = Game.init(if (bench.active) bench.seed else seed);

    if (!bench.active) game.arsenal = menustage.arsenal;

    mesh_mod.releaseScratch();
    var pad: Pad = .{};
    var touch: touch_mod.Touch = .{};

    propart.reach_scale = 1;
    // The deeper authored levels still pass the existing error limit in screen pixels.
    propart.steps_allowed = if (assets.mobile and race.active) 5 else 7;
    propart.near_start = 10;
    propart.far_cap = 1e9;

    trackside.lod_reach = .{ 75, 210 };

    if (race.active and std.c.getenv("DF_OLDLOD") != null) {
        trackside.lod_reach = .{ 14, 56 };
    } else if (race.active) {
        propart.reach_scale = 1.8;
        propart.near_start = 45;
        propart.far_cap = 5;
        brawl.benchmark_bazooka = bench.active and bench.bazooka_round;
        if (brawl.benchmark_bazooka) race.config.laps = 1;
        game.startRace(race.config);
        if (!assets.mobile and std.c.getenv("DF_TEST") != null and std.c.getenv("DF_RACE_SOLO") != null) {
            for (game.vehicles[0..shared.race.racer_count], 0..) |*v, i| {
                if (i == shared.race.player_slot) continue;

                v.wreck = 1e9;
                game.race.ignored[i] = true;
            }
        }

        driving.race_auto = bench.active or std.c.getenv("DF_RACE_AUTO") != null;
        race_wrong = std.c.getenv("DF_RACE_WRONG") != null;

        if (std.c.getenv("DF_RACE_DRIVER") != null) driving.camera = .hood;

        if (race_wrong) {
            const car = &game.vehicles[shared.race.player_slot];

            car.yaw += std.math.pi;
            game.yaw = car.yaw;
        }

        if (std.c.getenv("DF_RACE_RESULTS") != null) game.race.previewResults();
    } else {
        game.parkVehicles();
    }

    if (vehicle_art and std.c.getenv("DF_VEHTEST") != null) game.vehicleTest();

    var want_cars: [shared.vehicle.count]bool = @splat(true);
    const any_car = parading() or std.c.getenv("DF_GARAGE") != null or std.c.getenv("DF_CAR") != null or std.c.getenv("DF_DRIVE") != null or std.c.getenv("DF_SHOWCASE") != null or std.c.getenv("DF_JETSHOW") != null;

    if (raceonline.active) {
        raceonline.wanted(&game, &want_cars);
    } else if (race.active) {
        want_cars = @splat(false);

        for (game.vehicles[0..shared.race.racer_count], 0..) |v, i| {
            if (!game.race.ignored[i]) want_cars[v.kind] = true;
        }
    } else if (std.c.getenv("DF_CAR")) |pick| {
        want_cars = @splat(false);

        for ([_]?[*:0]const u8{ pick, std.c.getenv("DF_CARNEXT") }) |name| {
            const kind = std.fmt.parseInt(usize, std.mem.sliceTo(name orelse continue, 0), 10) catch continue;

            if (kind < want_cars.len) want_cars[kind] = true;
        }
    } else if (!any_car) {
        for (game.vehicles, 0..) |v, i| want_cars[i] = v.wreck < 1e8;

        air.dropUnused();
    }

    if (readahead.recorded()) want_cars = @splat(true);

    var cars = vehicleart.Art.build(cars_dir, &want_cars);
    memlog.at("cars");

    defer cars.unload();
    defer nitro.release();

    mapselect.release(null);

    if (net.active) {
        game_mod.online = true;
        game_mod.net_hit = &net.hit;
        game_mod.net_fire = &net.fire;
        game_mod.net_boom = &net.boom;
        parry.net_press = &net.press;
        parry.net_claim = &net.claim;
        game.bots_off = true;
    }

    defer net.leave();

    if (std.c.getenv("DF_SHOWANGLE")) |t| game.yaw += std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;

    if (vehicle_art and std.c.getenv("DF_SHOWCASE") != null) game.showcase(0, if (std.c.getenv("DF_SHOWDIST")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 3.2 else 3.2);

    if (if (parading()) null else std.c.getenv("DF_LINEUP")) |list| {
        const dist = if (std.c.getenv("DF_SHOWDIST")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 3 else 3;
        const turn = if (std.c.getenv("DF_LINETURN")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 0 else 0;
        const gap = if (std.c.getenv("DF_LINEGAP")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 1.1 else 1.1;

        game.lineup(std.mem.sliceTo(list, 0), dist, turn, gap);
    }

    if (std.c.getenv("DF_LOOK")) |look| {
        const pick = std.fmt.parseInt(u8, std.mem.sliceTo(look, 0), 10) catch 0;

        for (&game.bots.items) |*b| b.look = pick;
    }

    if (std.c.getenv("DF_COLORS")) |c| {
        const colors = std.fmt.parseInt(u16, std.mem.sliceTo(c, 0), 16) catch 0;

        for (&game.bots.items) |*b| b.colors = colors;
    }

    if (std.c.getenv("DF_SHOWTURN")) |t| {
        const turn = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;

        for (&game.bots.items) |*b| b.yaw += turn;
    }

    soldier.old_soldiers = std.c.getenv("DF_OLDCHAR") != null;

    if (std.c.getenv("DF_SHOWCLIP")) |t| soldier.show_clip = std.meta.stringToEnum(soldier.Clip, std.mem.sliceTo(t, 0));

    if (std.c.getenv("DF_SHOWTIME")) |t| soldier.show_time = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;

    if (std.c.getenv("DF_CHARPX")) |t| soldier.near_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch soldier.near_pixels;

    if (std.c.getenv("DF_CHARFAR")) |t| soldier.far_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch soldier.far_pixels;

    if (std.c.getenv("DF_CHARMID")) |t| soldier.mid_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch soldier.mid_pixels;

    if (std.c.getenv("DF_CARDPX")) |t| soldier.card_pixels = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch soldier.card_pixels;

    if (vehicle_art) if (std.c.getenv("DF_VEHCAM")) |pick| game.vehicleCamera(std.fmt.parseInt(u8, std.mem.sliceTo(pick, 0), 10) catch 0);

    if (std.c.getenv("DF_CAM")) |spec| placeCamera(&game, std.mem.sliceTo(spec, 0));

    if (std.c.getenv("DF_ASSET")) |list| placeTestAssets(&game, std.mem.sliceTo(list, 0));

    if (vehicle_art) if (std.c.getenv("DF_GARAGE")) |pick| game.garage(std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0);

    if (std.c.getenv("DF_SWORD")) |name| game.swordTest(std.mem.sliceTo(name, 0));

    if (std.c.getenv("DF_GUN")) |name| game.gunTest(std.mem.sliceTo(name, 0));

    if (std.c.getenv("DF_GUNHP")) |t| {
        const hp = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 100;

        for (&game.bots.items) |*b| {
            b.hp = hp;
            b.max_hp = hp;

            if (!b.active) continue;

            const to = b.body.pos.sub(game.player.pos);

            game.yaw = std.math.atan2(to.x, to.z);
            game.pitch = -0.12;
        }
    }

    if (std.c.getenv("DF_SCOPE")) |t| game.scope_level = std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch 0;

    if (std.c.getenv("DF_RELOADAT")) |t| render.force_reload = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch null;
    if (std.c.getenv("DF_LOOK")) |t| settings.character = shared.characters.normalize(std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch 0);
    const hands_tag = readahead.tag("hands", .{});

    if (!game.racing) vmhands.warm();
    if (swordmode.active()) @import("swordfx.zig").warm();
    audio.warmMode(swordmode.active(), needs_robots);

    hands_tag.end();

    ads_test = std.c.getenv("DF_ADS") != null;
    shoulder_test = std.c.getenv("DF_SHOULDER") != null;
    fire_test = std.c.getenv("DF_FIRETEST") != null;
    aimdebug.setup();
    cameratune.init();

    if (std.c.getenv("DF_TOEIN")) |t| render.toe_in = t[0] != '0';
    if (std.c.getenv("DF_VMYAW")) |t| render.yaw_side = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.yaw_side;
    if (std.c.getenv("DF_VMROLL")) |t| render.roll_side = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.roll_side;
    if (std.c.getenv("DF_PREACH")) |t| render.pistol_reach = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.pistol_reach;
    if (std.c.getenv("DF_ROFF")) |t| render.r_off = parseVec(std.mem.sliceTo(t, 0));
    if (std.c.getenv("DF_LOFF")) |t| render.l_off = parseVec(std.mem.sliceTo(t, 0));
    if (std.c.getenv("DF_VMREACH")) |t| render.vm_reach = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_SHARP")) |t| gfx.sharpen_amount = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch gfx.sharpen_amount;
    if (std.c.getenv("DF_VMDOWN")) |t| render.vm_down = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_LROLL")) |t| render.l_roll = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_LROLLFAR")) |t| render.l_roll_far = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_MTILT")) |t| render.melee_tilt = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.melee_tilt;
    if (std.c.getenv("DF_ARMSCALE")) |t| render.arm_scale = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.arm_scale;
    if (std.c.getenv("DF_ADSLIFT")) |t| render.ads_lift = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_LREACH")) |t| render.launcher_reach = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.launcher_reach;
    if (std.c.getenv("DF_LLIFT")) |t| render.launcher_lift = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.launcher_lift;
    if (std.c.getenv("DF_LSIDE")) |t| render.launcher_side = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.launcher_side;
    if (std.c.getenv("DF_LYAW")) |t| render.launcher_yaw = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.launcher_yaw;
    if (std.c.getenv("DF_LPITCH")) |t| render.launcher_pitch = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.launcher_pitch;
    if (std.c.getenv("DF_PDOWN")) |t| render.pistol_down = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch render.pistol_down;

    if (vehicle_art) if (std.c.getenv("DF_CAR")) |pick| game.spotlight(std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0);
    if (vehicle_art and parading()) game.parade();

    render.clean_shot = std.c.getenv("DF_NOHUD") != null;

    driving.vtest = std.c.getenv("DF_VTEST") != null;
    if (std.c.getenv("DF_VPACE")) |t| driving.vpace = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 1;
    if (std.c.getenv("DF_VCIRCLE")) |t| driving.vcircle = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_HOOD") != null) driving.camera = .hood;
    if (std.c.getenv("DF_TPS") != null) settings.third_person = true;
    if (std.c.getenv("DF_TPSWALK")) |t| tps_walk = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    tps_run = std.c.getenv("DF_TPSRUN") != null;
    tps_jog = std.c.getenv("DF_TPSJOG") != null;
    tps_slow = std.c.getenv("DF_TPSSLOW") != null;
    if (std.c.getenv("DF_TPSORBIT")) |t| render.third_orbit = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch null;
    if (std.c.getenv("DF_TPSTURN")) |t| render.self_turn = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 0;
    if (std.c.getenv("DF_TPSYAW")) |t| tps_yaw = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch null;
    if (std.c.getenv("DF_SEAT")) |pick| driving.start_place = std.fmt.parseInt(u8, std.mem.sliceTo(pick, 0), 10) catch 0;
    if (vehicle_art) if (std.c.getenv("DF_DRIVE")) |pick| driving.start(&game, std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0);

    if (vehicle_art) if (std.c.getenv("DF_FLY")) |pick| air.start(&game, std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0);

    if (vehicle_art) if (std.c.getenv("DF_JETSHOW")) |pick| air.showcase(&game, std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch 0, if (std.c.getenv("DF_CARDIST")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 14 else 14, if (std.c.getenv("DF_CARTURN")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 2.4 else 2.4);

    dronemode.autopilot = std.c.getenv("DF_DRONE_AUTO") != null;

    if (dronemode.pending != null and !race.active) dronemode.start(&game);

    if (jetmode.pending != null and !race.active) jetmode.start(&game, &renderer);

    driving.autodrive = std.c.getenv("DF_AUTODRIVE") != null;
    @import("battleplay.zig").on = std.c.getenv("DF_BATTLEPLAY") != null;
    @import("battleplay.zig").parading = std.c.getenv("DF_BATTLEPARADE") != null;
    if (std.c.getenv("DF_BATTLEGAZE")) |t| {
        const v = parseVec(std.mem.sliceTo(t, 0));

        @import("battleplay.zig").gaze = .{ v.x, v.y };
    }
    air.autofly = std.c.getenv("DF_AUTOFLY") != null;
    air.autofire = std.c.getenv("DF_AUTOFIRE") != null;
    driving.autoboost = std.c.getenv("DF_AUTOBOOST") != null;
    driving.lean_test = std.c.getenv("DF_LEAN") != null;

    if (std.c.getenv("DF_RACE_LOOK")) |spec| {
        var parts = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');
        var look: [3]f32 = @splat(0);

        for (&look) |*v| v.* = std.fmt.parseFloat(f32, parts.next() orelse "0") catch 0;

        driving.look_test = look;
    }

    if (std.c.getenv("DF_AIM_TEST")) |spec| {
        var parts = std.mem.splitScalar(u8, std.mem.sliceTo(spec, 0), ',');
        const yaw = std.fmt.parseFloat(f32, parts.next() orelse "0") catch 0;
        const pitch = std.fmt.parseFloat(f32, parts.next() orelse "0") catch 0;

        driving.aim_test = .{ yaw, pitch };
    }

    boom_test = std.c.getenv("DF_BOOM") != null;
    cliprec.init();
    parry.stage.init();

    if (std.c.getenv("DF_STEP")) |t| fixed_step = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch null;
    const trace_parkour = std.c.getenv("DF_TEST") != null and std.c.getenv("DF_PARKOUR_TRACE") != null;
    if (trace_parkour) game.move_debug = true;
    game_mod.bot_rockets = (walkcam.setting("DF_BOTRPG", "debug.df.botrpg") orelse 0) > 0;
    pad_log = std.c.getenv("DF_PADLOG") != null;

    if (std.c.getenv("DF_BLAST")) |pick| driving.blast_test = std.fmt.parseInt(usize, std.mem.sliceTo(pick, 0), 10) catch null;
    var playing = true;
    var race_results_open = false;

    if (!net.active) {
        if (std.c.getenv("DF_TDM")) |v| game_mod.team_mode = if (std.mem.eql(u8, std.mem.sliceTo(v, 0), "5")) .tdm5 else .tdm3;
    }

    net.local = false;
    game_mod.on_kill = net.localKill;
    game_mod.on_match = net.localSync;
    var resume_armed = false;

    if (std.c.getenv("DF_SETTINGS")) |tab| {
        playing = false;
        rl.EnableCursor();
        menu.tab = std.fmt.parseInt(usize, std.mem.sliceTo(tab, 0), 10) catch 0;
        menu.show();
    }

    if (first and std.c.getenv("DF_MAP") != null and std.c.getenv("DF_PAUSE") != null) {
        playing = false;
        rl.EnableCursor();
    }

    if (std.c.getenv("DF_LOADOUT")) |tab| {
        playing = false;
        rl.EnableCursor();
        loadout.show(&game, false);
        loadout.tab = std.fmt.parseInt(usize, std.mem.sliceTo(tab, 0), 10) catch loadout.tab;
    }
    var confirm: menu_mod.Confirm = .{};
    var freeze_gate: freeze.Gate = .{};
    var loop_frames: u32 = 0;
    var pause_plan = [3]f64{ 0, 0, 0 };
    var pause_log_at: f64 = 0;

    if (std.c.getenv("DF_PAUSEPLAN")) |plan| {
        var it = std.mem.splitScalar(u8, std.mem.sliceTo(plan, 0), ',');

        for (&pause_plan) |*v| v.* = std.fmt.parseFloat(f64, it.next() orelse "0") catch 0;
    }
    const test_run = std.c.getenv("DF_TEST") != null;

    if (std.c.getenv("DF_CONFIRM")) |what| {
        playing = false;
        rl.EnableCursor();
        confirm.ask(if (std.mem.eql(u8, std.mem.sliceTo(what, 0), "home")) .home else .quit);
    }

    if (playing) rl.DisableCursor();

    var skip_click = false;
    var settle: u8 = 3;
    var was_focused = false;
    var mouse_fov = render.base_fov;
    var had_pad_log: ?c_int = null;

    defer rumble.silence();

    if (ao_map != shared.terrain.current) {
        loadStep("Lighting the map", 0.97);
        bakeSky(&renderer, &models, scenery, game.view());
    }

    if (staticWanted()) {
        loadStep("Lighting the map", 0.98);
        bakeStatic(&renderer, &models, scenery, game.view());
        render.bakeGround(&renderer);
        loadStep("Lighting the map", 0.99);
    }

    lightbake.loadProbes();
    if (!assets.mobile) @import("snowbake.zig").mirror(&renderer, models, scenery);

    if (std.c.getenv("DF_PROBEBAKE")) |dir| {
        propart.capturing = true;
        lightbake.bakeProbes(&renderer, models.world, models.backdrop, scenery, std.mem.sliceTo(dir, 0));
        std.process.exit(0);
    }

    if ((!game.racing or net.active) and !render.clean_shot and render.skip & 128 == 0) {
        loadStep("Getting ready", 0.99);
        tags.loadPortraits();
    }

    if (battle.active()) battlehud.preload(&loadTick);

    if (!assets.mobile) {
        propart.warmKinds(scenery, &renderer);
        if (@import("flora.zig").ready) renderer.warmFlora();
    }

    readahead.finish();
    programcache.rest();
    load_tag.end();
    releaseHeap();
    assets.tick = null;

    if (assets.mobile) pinMain();

    if (bench.active) bench.configure();

    // rlgl's default shader optimizes out vertexNormal. rlLoadRenderBatch
    // still needs the normal attribute to build each VAO, just as it does
    // when creating its own initial batch in rlglInit.
    var ring_batch = blk: {
        const locs = rlgl.rlGetShaderLocsDefault();
        rlgl.rlSetShader(rlgl.rlGetShaderIdDefault(), locs);
        const normal = &locs[rlgl.RL_SHADER_LOC_VERTEX_NORMAL];
        const previous = normal.*;
        normal.* = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_NORMAL;
        defer normal.* = previous;
        break :blk rlgl.rlLoadRenderBatch(8, 2048);
    };

    for (ring_batch.vertexBuffer[0..@intCast(ring_batch.bufferCount)]) |vb| {
        const quads: isize = vb.elementCount;

        glproc.orphanOnUpload(vb.vboId[0], quads * 4 * 3 * 4);
        glproc.orphanOnUpload(vb.vboId[1], quads * 4 * 2 * 4);
        glproc.orphanOnUpload(vb.vboId[2], quads * 4 * 3 * 4);
        glproc.orphanOnUpload(vb.vboId[3], quads * 4 * 4);
    }

    defer rlgl.rlUnloadRenderBatch(ring_batch);

    rlgl.rlSetRenderBatchActive(&ring_batch);
    defer rlgl.rlSetRenderBatchActive(null);

    var frame_queue: FrameQueue = .{};
    defer frame_queue.deinit();
    while (!rl.WindowShouldClose() and !go_home) {
        const frame_dt = if (cliprec.active) cliprec.step else brawl.fixedStep() orelse fixed_step orelse rl.GetFrameTime();

        keytest.feed(&game, frame_dt);
        jetlog.feed(&game, frame_dt);

        if (rl.IsKeyPressed(rl.KEY_F5)) restart(app_dir);

        const frame_start = rl.GetTime();

        if (assets.mobile and !refresh_asked) {
            refresh_asked = true;

            if (GetAndroidApp()) |app| askFullRefresh(app);
        }

        if (boom_test) {
            boom_timer -= frame_dt;

            if (boom_timer <= 0) {
                boom_timer = 2.6;
                game.explode(game.player.pos.add(shared.math.flatDir(game.yaw).scale(11)).add(.{ .y = 1 }), 3.5, 0, 0);
            }
        }

        const previous_pad = pad.id;

        pad.find();
        rumble.attach(if (pad.id) |id| pads.name(id) else "");

        const pad_changed = pad.id != previous_pad;
        if (pad_changed) {
            pad.active = theme.pad_live and pad.id != null;
            pad.release();
        }

        if (pad_log and pad.id != had_pad_log) {
            had_pad_log = pad.id;
            std.debug.print("pad id={?d} active={} hall={}\n", .{ pad.id, pad.active, pad.hall });
        }

        if ((pad.id != null) != pad_seen) {
            pad_seen = pad.id != null;
            pad_toast = 3.2;
            audio.ui(if (pad_seen) .toast else .back);
            pad_name_len = 0;

            if (pad.id) |id| {
                const name = pads.name(id);
                const n = @min(name.len, pad_name.len - 1);

                @memcpy(pad_name[0..n], name[0..n]);
                pad_name_len = n;
            }

            pad_name[pad_name_len] = 0;
        }

        loop_frames +%= 1;

        if (playing and !net.active and !bench.active and !test_run and loop_frames > 8 and freeze.wasAway(rl.GetFrameTime())) {
            playing = false;
            rl.EnableCursor();
        }

        if (assets.mobile and playing and !rl.IsWindowFocused()) playing = false;

        if (!assets.mobile and playing and !net.active and !test_run and !rl.IsWindowFocused()) {
            playing = false;
            rl.EnableCursor();
        }

        if (!assets.mobile and touch_mod.active() and rl.IsCursorHidden()) rl.EnableCursor();

        if (rl.IsKeyPressed(rl.KEY_F11)) settings.fullscreen = !rl.IsWindowFullscreen();

        if (bench.active) {
            playing = true;
            menu.open = false;
            loadout.open = false;
        }

        const run_over = playing and (survival.active() or (battle.active() and !net.active)) and !game.racing and !dronemode.active and net.over();
        const showing_results = run_over or (game.racing and game.race.phase == .results) or (dronemode.active and dronehud.covering()) or jetmode.over() or (swordmode.active() and swordmode.over());
        const race_lobby = game.racing and raceonline.lobbyUp();
        var choosing = battle.picking() and !showing_results;
        const free_cursor = showing_results or race_lobby or choosing or killcam.covers();

        menu_mod.race_pause = game.racing;

        if (free_cursor != race_results_open) {
            race_results_open = free_cursor;

            if (free_cursor) rl.EnableCursor() else if (playing) rl.DisableCursor();
        }

        if (!playing or free_cursor or menu.open or loadout.open or bench.active) theme.begin(frame_dt);

        const menu_was_open = menu.open;
        const loadout_was_open = loadout.open;

        loadout.update(frame_dt, pad.id, &game);
        menu.update(frame_dt, pad.id);
        applyLive();

        const loadout_busy = loadout_was_open or loadout.open;

        if (std.c.getenv("DF_SLOTCLICK")) |at| {
            slot_frames += 1;

            if (slot_frames == (std.fmt.parseInt(u32, std.mem.sliceTo(at, 0), 10) catch 30)) {
                const pack_hook = std.c.getenv("DF_PACKCLICK") != null;
                const picked: u8 = if (std.c.getenv("DF_SLOTNUM")) |n| std.fmt.parseInt(u8, std.mem.sliceTo(n, 0), 10) catch 2 else 2;

                if (game.racing) {
                    if (pack_hook) {
                        playing = false;
                        slot_wanted = true;
                        rl.EnableCursor();
                    } else {
                        brawl.collect(.{ .cycle = 1 });
                    }
                } else if (pack_hook) {
                    open_wanted = true;
                } else {
                    game.arsenal.equip(picked);
                }
            }

            if (std.c.getenv("DF_PIEPICK")) |name| {
                const base = std.fmt.parseInt(u32, std.mem.sliceTo(at, 0), 10) catch 30;

                if (slot_frames == base + 20 and loadout.open) {
                    for (shared.weapons.specs, 0..) |spec, i| {
                        if (std.mem.eql(u8, spec.name, std.mem.sliceTo(name, 0))) loadout.equip(&game, @intCast(i));
                    }
                }

                if (slot_frames == base + 35 and loadout.open) loadout.close();
            }
        }

        if (loadout_was_open and !loadout.open and loadout.from_game) {
            if (game.racing) {
                if (raceonline.active) {
                    raceonline.equip(&game, true);
                } else {
                    brawl.dropReplaced(&game, replaced_weapon);
                    brawl.syncLoadout(&game, true);
                }
            }

            replaced_weapon = null;

            playing = true;
            skip_click = true;
            settle = 3;
            rl.DisableCursor();
        }

        const confirm_was = confirm.what != null;
        const on_court = @import("tennis.zig").active();
        const court_paused = on_court and !playing and !showing_results and !loadout_busy and !menu_was_open and !menu.open and !choosing;

        if (confirm_was) {
            if (confirm.update(frame_dt, pad.id) == .leave) {
                if (confirm.what == .quit) break;

                go_home = true;
            }
        } else if (court_paused and courtCameraWanted()) {
            settings.badminton_third = !settings.badminton_third;
            settings.save();
        } else if (court_paused and racketWanted(pad.id)) {
            settings.cycleRacket(1);
        } else if (!on_court and !game.racing and !dronemode.active and !jetmode.active and !loadout_busy and !menu_was_open and !menu.open and !choosing and (loadout.wantsOpen(!playing, pad.id) or combatSlotWanted(playing, &game))) {
            const from_game = playing;

            playing = false;
            rl.EnableCursor();
            loadout.show(&game, from_game);
        } else if (game.racing and !showing_results and !loadout_busy and !menu_was_open and !menu.open and !playing and confirm.what == null and (pausePressed(menu_mod.raceExtraRect(0)) or binds.pressed(.keys, binds.viewOf(&game)) or binds.pressed(.pad, binds.viewOf(&game)))) {
            driving.camera = if (driving.camera == .chase) .hood else .chase;
        } else if (game.racing and !showing_results and !loadout_busy and !menu_was_open and !menu.open and !playing and confirm.what == null and raceLoadoutWanted(pad.id)) {
            replaced_weapon = brawl.focusGun(&game);
            rl.EnableCursor();
            loadout.show(&game, true);
        } else if (game.racing and !showing_results and !loadout_busy and !menu_was_open and !menu.open and !playing and confirm.what == null and (pausePressed(menu_mod.raceExtraRect(1)) or binds.pressed(.keys, binds.hornOf(&game)) or binds.pressed(.pad, binds.hornOf(&game)))) {
            driving.horn_pulse = 0.4;
        } else if (game.racing and !net.active and !showing_results and !loadout_busy and !menu_was_open and !menu.open and !playing and confirm.what == null and raceRestartWanted(pad.id)) {
            game.startRace(race.config);
            playing = true;
            settle = 3;
            rl.DisableCursor();
        } else if (!loadout_busy and !menu_was_open and !menu.open and !playing and menu_mod.wantsQuit(pad.id)) {
            confirm.ask(.quit);
        } else if (!loadout_busy and !menu_was_open and !menu.open and !playing and menu_mod.wantsHome(pad.id)) {
            confirm.ask(.home);
        } else if (!loadout_busy and !menu_was_open and !playing and menu.wantsOpen(pad.id)) {
            menu.show();
        } else if (!showing_results and !loadout_busy and !menu_was_open and !menu.open and (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK) or pad.pressed(rl.GAMEPAD_BUTTON_MIDDLE_RIGHT))) {
            playing = !playing;

            if (playing) {
                rl.DisableCursor();
                settle = 3;
            } else {
                rl.EnableCursor();
            }
        }

        const paused = !playing and !menu.open and !menu_was_open and !loadout_busy and !loadout.open and !confirm_was and confirm.what == null;

        if (pause_plan[1] > 0) {
            const t = rl.GetTime();
            const want_pause = t >= pause_plan[0] and t < pause_plan[0] + pause_plan[1];

            if (want_pause == playing) playing = !want_pause;

            if (t >= pause_log_at) {
                pause_log_at = t + 1;
                const b0 = game.bots.items[0];
                const b1 = game.bots.items[1];
                const r0 = game.race.racers[0];

                std.debug.print("PZ t={d:.1} paused={} time={d:.3} left={d:.3} p=({d:.3},{d:.3}) hp={d:.1} mag={d} reload={d:.3} b0=({d:.3},{d:.3},{d:.1}) b1=({d:.3},{d:.3},{d:.1}) cd={d:.3} total={d:.3} lap={d:.3}\n", .{ t, !playing, game.time, game.match_left, game.player.pos.x, game.player.pos.z, game.hp, game.arsenal.current().mag, game.arsenal.reloading, b0.body.pos.x, b0.body.pos.z, b0.hp, b1.body.pos.x, b1.body.pos.z, b1.hp, game.race.countdown, r0.total, r0.current_lap });
            }
        }

        const frozen_now = freeze.frozen(.{
            .online = net.active,
            .benching = bench.active,
            .playing = playing,
            .menu_open = menu.open or menu_was_open,
            .loadout_open = loadout_busy or loadout.open,
            .confirm_open = confirm_was or confirm.what != null,
            .unfocused = !test_run and !rl.IsWindowFocused(),
        });
        const resumed_now = freeze_gate.step(frozen_now);

        if (!paused) resume_armed = false;

        if (paused and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) resume_armed = !menu_mod.onPauseList(rl.GetMousePosition()) and hud.slotAt(rl.GetMousePosition()) == null;

        const tapped = resume_armed and rl.IsMouseButtonReleased(rl.MOUSE_BUTTON_LEFT);

        if (paused and (tapped or rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE))) {
            resume_armed = false;
            playing = true;
            skip_click = true;
            settle = 3;
            rl.DisableCursor();
        }

        const combat_mouse = !assets.mobile and !game.racing and !dronemode.active and !driving.driving() and !air.flying() and !game.player.jetpack and !touch_mod.active();
        const focused = test_run or rl.IsWindowFocused();
        const captured = playing and rl.IsCursorHidden() and (!combat_mouse or focused);
        // Only suppress the capture frame and the first frame back in focus.
        const mouse_ready = captured and (if (combat_mouse) settle < 3 and was_focused else settle == 0);
        was_focused = focused;

        binds.click_muted = skip_click;
        binds.scoped[1] = game.zooming();

        if (!menu.open) binds.frame(&game, pad.id, frame_dt);

        const pad_frame: Frame = if (playing) readPad(&pad, &game, shared.weapons.isMelee(game.arsenal.spec()), nearRide(&game)) else .{};
        const mouse = theme.mouseDelta();

        if (!playing or menu.open or loadout.open) pad.active = theme.pad_live and pad.id != null;

        if (combat_mouse and playing and pad_changed) pad.active = false;
        if (pad_frame.pad_used) pad.active = pad.id != null;

        if (assets.mobile and rl.GetTouchPointCount() > 0) pad.active = false;

        const mouse_moved = if (combat_mouse) mouse_ready and (mouse.x != 0 or mouse.y != 0) else settle == 0 and theme.mouseMoved(mouse);
        const aim_action = binds.aimOf(binds.groupOf(&game));
        const mouse_aim_pressed = combat_mouse and captured and binds.pressed(.keys, aim_action);

        if (mouse_moved or mouse_aim_pressed or rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) or rl.GetKeyPressed() != 0) pad.active = false;

        theme.pad_live = pad.active and pad.id != null;

        const aim_held = captured and binds.down(.keys, aim_action);

        binds.scoped[0] = !game.flightAimLimited() and (game.zooming() or (aim_held and game.hasScope() and game.magnified()));

        var controls = merge(readKeyboard(captured, &game), pad_frame.controls);

        if (combat_mouse) {
            mouse_aim = .{};
        } else if (mouse_aim.tick(aim_held, frame_dt)) controls.aim = true;

        if (ads_test) controls.aim = true;
        if (shoulder_test) controls.shoulder_aim = true;
        if (tps_yaw) |y| game.yaw = y;

        if (tps_run) {
            controls.forward = 1;
            controls.sprint = true;
        }

        if (tps_jog) controls.forward = 1;

        if (tps_slow) controls.forward = 0.3;

        if (tps_walk != 0 and game.time > 1) {
            game.player.pos = game.player.pos.add(shared.math.lookDir(game.yaw, 0).scale(tps_walk));
            game.prev_pos = game.player.pos;
            tps_walk = 0;
        }

        if (fire_test) fireTest(&game, &controls);

        if (race_wrong and game.racing) controls.forward = 1;

        if (!game.racing) air.probe(&game, &controls);

        cliprec.drive(&game, &controls);

        if (gun_test_frames > 0) {
            gun_test_frames -= 1;

            if (std.c.getenv("DF_GUN")) |name| game.gunEquip(std.mem.sliceTo(name, 0));
        }

        cameratune.update(game.arsenal.current().weapon);

        if (skip_click) {
            controls.fire_down = false;
            controls.fire_pressed = false;

            if (!rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT)) skip_click = false;
        }

        const scope_gain = @import("battlescope.zig").update(&game, frame_dt, playing and !showing_results and !choosing and !frozen_now and !net.over() and !killcam.held(), captured);
        const aim_sens = (1 + (settings.ads_sens - 1) * game.ads) * scope_gain;
        const flip: f32 = if (settings.invert_y) -1 else 1;

        const round_over = net.over();

        if (mouse_ready and !round_over) {
            const sensitivity = mouse_sensitivity * settings.mouse_sens * aim_sens;

            if (!combat_mouse) {
                game.look(mouse.x, mouse.y * flip, sensitivity);
            } else if (mouse_moved) {
                game.lookMouse(mouse.x, mouse.y * flip, sensitivity, mouse_fov);
            }
        }

        if (settle > 0) settle -= 1;

        const pad_look_live = pad.active and pad_frame.pad_used and focused;

        if (combat_mouse and (pad_changed or (pad.id != null and !pad_look_live))) {
            game.assist = .{};
            pad.edge_time = 0;
        }

        if (playing and pad.id != null and !round_over and (!combat_mouse or pad_look_live)) {
            const look = pad_frame.look;
            const pad_move = if (combat_mouse) pad_frame.controls else controls;
            const move_mag = @min(1, @sqrt(pad_move.forward * pad_move.forward + pad_move.right * pad_move.right));
            const slow = if (settings.aim_assist > 0.01 and pad.active) game.aimAssist(.{ .dt = frame_dt, .yaw = 0, .pitch = 0, .look = look.raw, .look_yaw = -look.x, .look_pitch = -look.y * flip, .move = move_mag, .aim_started = pad_frame.aim_started, .strength = settings.aim_assist, .follow = 0.45 }) else 1;

            if (look.raw > 0.97) pad.edge_time += frame_dt else pad.edge_time = 0;

            if (look.mag > 0) {
                const boost = 1 + std.math.clamp((pad.edge_time - 0.15) / 0.35, 0, 1) * 0.7;
                const scale = boost * slow * frame_dt;

                const car_k: f32 = if (driving.driving()) 0.55 else 1;
                const stick_scale = scale * settings.stick_sens * aim_sens * car_k;

                game.turn(-look.x * yaw_rate * stick_scale, -look.y * pitch_rate * stick_scale * flip);
            }
        }

        if (pad.active) touch = .{};

        if (touch_mod.active() and playing and !showing_results and !choosing and !killcam.covers() and !(pad.id != null and pad.active)) {
            const screen_w: f32 = @floatFromInt(rl.GetScreenWidth());
            const screen_h: f32 = @floatFromInt(rl.GetScreenHeight());
            touch_mod.context(&game, nearUsable(&game));

            if (cliprec.aimTap()) touch.aiming = !touch.aiming;

            const tap = touch.read(screen_w, screen_h);

            if (tap.pause) {
                playing = false;
                rl.EnableCursor();
            }

            if (tap.loadout and !loadout.open) {
                if (game.racing) {
                    playing = false;
                    slot_wanted = true;
                    rl.EnableCursor();
                } else {
                    open_wanted = true;
                }
            }

            controls = merge(controls, tap.controls);

            if (battlehud.healTapped()) controls.horn = true;

            var slow: f32 = 1;
            const swipe = @sqrt(tap.look_x * tap.look_x + tap.look_y * tap.look_y);
            const walking = @sqrt(controls.forward * controls.forward + controls.right * controls.right);

            if (settings.touch_assist > 0.01 and !driving.driver() and !air.flying()) {
                const unit = if (swipe > 0) 1 / swipe else 0;

                slow = game.aimAssist(.{ .dt = frame_dt, .yaw = 0, .pitch = 0, .look = if (swipe > 0 or controls.fire_down) 1 else 0, .look_yaw = -tap.look_x * unit, .look_pitch = -tap.look_y * flip * unit, .move = walking, .strength = settings.touch_assist, .follow = 0.22, .slow_scale = 0.6 });
            }

            const ads_k = (1 + (settings.touch_ads - 1) * game.ads) * scope_gain;

            if (!round_over) game.look(tap.look_x, tap.look_y * flip, touch_mod.lookScale() * settings.touch_look * ads_k * slow);
        }

        gyro.frame(&game, playing and touch_mod.active() and !showing_results and !round_over and !pad.active, controls.aim);

        if (std.c.getenv("DF_RIDE") != null) rideTest(&game);

        net.drive(&game, &controls);
        battle.drive(&game, &controls, frame_dt);

        if (raceonline.active) {
            raceonline.wanted(&game, &want_cars);
            cars.follow(cars_dir, &want_cars);
        }

        killcam.sun = renderer.sun_dir;
        killcam.frame(&game, if (frozen_now) 0 else frame_dt);

        if (round_over or frozen_now or killcam.held()) controls = .{};

        driveKeys(&game, &controls, frame_dt);
        pressKeys(&controls, frame_dt);

        if (hints.update(&game, playing and !showing_results and !round_over and !menu.open, pad.id, frame_dt)) controls.camera = false;

        if (jetmode.active) {
            jetmode.read(&game, controls, captured, if (playing and !round_over and !frozen_now) pad.id else null, frame_dt);
            controls = .{};
        }

        if (dronemode.active) {
            dronemode.read(controls, captured, if (playing and !round_over and !frozen_now) pad.id else null);
            controls = .{};
        }

        if (swordmode.active()) {
            swordmode.read(&game, controls, captured, if (playing and pad.active and !round_over and !frozen_now) pad.id else null, frame_dt);
            controls = .{};
        }

        const sim_start = rl.GetTime();

        const sim_dt: f32 = if (frozen_now) 0 else if (bench.screen) 0 else if (bench.active and !bench.bazooka_round) bench.step else freeze.dtAfter(frame_dt, resumed_now);

        if (bench.active and bench.badminton) {
            controls = .{};
        } else if (bench.active and !game.racing) {
            bench.place(&game);
            controls = bench.drive(&game);
            gfx.clock = bench.clock;
        }

        bench.hold = game.racing and game.race.phase == .countdown;

        const step_dt: f32 = killcam.pace(&game, if (game.racing and !playing and !net.active) 0 else if (game.racing and !bench.active and !net.active) sim_dt * nitro.timeScale(sim_dt) * crash.timeScale(&game) else if (dronemode.active and !net.active) sim_dt * droneWarp() else parry.slowed(&game, sim_dt), sim_dt);

        game.simulate(step_dt, controls);
        if (trace_parkour) {
            const p = &game.player;
            std.debug.print("MOVE {d:.3} {s} {d:.3} {d:.3} {d:.3} {d:.3} {d:.3} {d:.3}\n", .{ press_clock, @tagName(p.parkour.mode), p.pos.x, p.pos.y, p.pos.z, p.vel.flatLength(), p.vel.y, p.parkour.glide });
        }

        if (bench.active and !bench.badminton and !game.racing) bench.place(&game);

        if (phone_cam_len > 1) placeCamera(&game, phone_cam[0..phone_cam_len]);

        const view = game.view();

        game.update(step_dt, controls, view);
        adslog.frame(&game, aim_held, controls.aim, captured, frame_dt);
        if (frozen_now and net.local and !net.active and !game.racing) net.localSync(&game, false);

        net.frame(&game, sim_dt);

        if (net.gave_up) {
            net.gave_up = false;
            go_home = true;
        }

        records.watch(&game);
        const sim_took: f32 = @floatCast(rl.GetTime() - sim_start);

        stat_sim += sim_took;

        if (game.racing) raceStats(&game, frame_dt);

        walkcam.place(&game);

        if (std.c.getenv("DF_HOLDCAM") != null) {
            if (std.c.getenv("DF_CAM")) |spec| placeCamera(&game, std.mem.sliceTo(spec, 0));

            render.clean_shot = std.c.getenv("DF_NOHUD") != null;
        }

        audio.hold(frozen_now);

        if (!frozen_now) {
            audio.update(&game, frame_dt);
            @import("robofx.zig").update(&game, frame_dt);
            if (shared.terrain.sea() != null) @import("waterfx.zig").update(&game, frame_dt);
        }

        const feeling = playing and !showing_results;
        const in_hand = pad.id != null and (pad.active or !feeling);

        sense.update(&game, feeling);
        rumble.drive(frame_dt, .{ .pad = in_hand, .phone = assets.mobile and !in_hand, .live = feeling, .on = settings.vibration, .strength = settings.vibration_strength });

        if (driving.seat == null or driving.place != 0) {
            gfx.road_run = .{ 0, 0 };
            gfx.speed_blur = 0;
        }

        const player_view = game.renderView();
        const scene_view = cliprec.view(killcam.take(&game, @import("downcam.zig").take(&game, @import("missilecam.zig").take(if (dronemode.active) dronemode.smooth(player_view, frame_dt) else if (air.flying()) air.smooth(player_view, frame_dt) else if (driving.driving()) crash.camera(&game, driving.smooth(player_view, frame_dt), frame_dt) else player_view, frame_dt), frame_dt)));
        const reviewed = walkcam.reviewView(@import("battlescope.zig").view(&game, scene_view));
        const now = if (test_run and on_court) @import("courtfx.zig").review(&game, reviewed) else reviewed;
        driveLog(&game, now, frame_dt);

        var render_view = now;
        const cam = if (std.c.getenv("DF_RCAM")) |spec| rideCamera(&game, render.camera(&game, now), std.mem.sliceTo(spec, 0), &render_view) else render.camera(&game, now);
        if (combat_mouse) mouse_fov = cam.fovy * game.zoom();
        if (game.racing) brawl.setAimCamera(cam);

        camLog(&game, cam);
        jetlog.write(cam);

        if (carlab.active()) carlab.frame(&renderer, &cars, &game);

        render.updateGaits(&rig, &game, sim_dt);

        arms.shade(&renderer, .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z });

        if (jetmode.active) jetmode.shade(&renderer);

        gpuparts.cut(.start);
        gpuparts.hold = true;

        if (jetmode.active) renderer.dyn_on = false else if (dynamicWanted()) {
            const eye = shared.math.Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
            const ahead = shared.math.Vec3{ .x = cam.target.x - cam.position.x, .y = cam.target.y - cam.position.y, .z = cam.target.z - cam.position.z };

            const draws_from = gfx.draw_calls;
            const tris_from = gfx.draw_tris;

            const map = shared.terrain.current;
            const bodies = assets.mobile and game.racing and (map == .forest_race or map == .neon_race or (map == .desert_race and race_body_shadows));
            const spots = render.racerSpots(&game);

            renderer.beginDynamic(eye, ahead, if (bodies) &spots else null);
            if (gfx.fx_off & 1024 == 0) {
                if (bodies) {
                    render.raceBodyShadows(&renderer, &cars, &game);
                } else {
                    render.scene(&renderer, &models, &arts, scenery, &rig, kit, &cars, &game, render_view, now.forward, frame_dt);
                }
            }

            if (if (!assets.mobile and !@import("build_info").matte_cars and std.c.getenv("DF_NOCARMAP") == null and gfx.fx_off & 2 == 0) driving.current(&game) orelse nearestCar(&game, eye) else null) |car| {
                const alpha = game.accumulator / shared.movement.dt;

                renderer.beginCar(car.prev.lerp(car.pos, alpha).add(.{ .y = 0.7 }));
                render.carCasters(&renderer, &cars, &game);
            }

            const empty = gfx.draw_calls == draws_from;
            if (assets.mobile and empty and renderer.dyn_targets[renderer.dyn_target_index][0] != 0) dropDepth(false);
            renderer.endShadow();

            if (empty) renderer.dyn_on = false;
            shadow_draws = gfx.draw_calls - draws_from;
            shadow_tris = gfx.draw_tris - tris_from;
        }

        gpuparts.hold = false;
        gpuparts.cut(.dynamic);

        if (ao_map != shared.terrain.current) bakeSky(&renderer, &models, scenery, now);

        if (staticWanted()) {
            renewal.step = .rest;
            bakeStatic(&renderer, &models, scenery, now);
            render.bakeGround(&renderer);
        } else if (renewal.step != .rest) {
            renewStatic(&renderer, &models, scenery);
        } else if (bigground.shadeDue(now.eye)) {
            if (assets.mobile) {
                renewal.step = .fresh;
                renewal.view = now;
                renewStatic(&renderer, &models, scenery);
            } else {
                bakeStatic(&renderer, &models, scenery, now);
                render.bakeGround(&renderer);
            }
        }

        gpuparts.cut(.statics);
        lightbake.loadProbes();
        if (!assets.mobile) @import("snowbake.zig").mirror(&renderer, models, scenery);
        if (!assets.mobile and !jetmode.active) @import("groundpages.zig").update(&renderer, .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z }, if (@import("groundpages.zig").usable) 1 << 19 else 64 << 20);

        if (shared.terrain.current == .prism or shared.terrain.current == .courtyard or shared.terrain.current == .facility or jetmode.active) renderer.static_shadow = false;

        adaptScale(frame_dt);
        renderer.render_scale = sceneScale();
        // The desktop composite precedes the race lens, replay and HUD passes.
        // Keep low-detail, scope and split-screen views on the direct path.
        const target = sceneTarget(&game, pristine.post);
        const raced = nitroview.racing and target != null and finished(&game, pristine.post);

        renderer.post = finished(&game, pristine.post) and (sceneScale() >= 0.99 or target == null or raced);
        renderer.fx.size = if (raced) .{ target.?.texture.width, target.?.texture.height } else null;
        const basic = !settings.surface_detail;

        renderer.ssao = renderer.post and pristine.ssao and !basic;
        renderer.bloom = pristine.bloom and !basic;
        renderer.fx.basic = basic;
        renderer.fx.destination = if (target) |rt| rt.id else 0;
        strain.sampled = settings.msaa and !(nitroview.racing and settings.preset == .high) and std.c.getenv("DF_NOMSAA") == null;
        const two_samples = !assets.mobile and renderer.post;
        renderer.fxaa = renderer.post and !basic and (!strain.sampled or two_samples);
        renderer.fx.samples = if (!strain.sampled) 0 else if (two_samples) 2 else 4;
        strain.widened = !assets.mobile and renderer.fx.samples < 4;

        render.headlights(&renderer, &game, .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z });
        jetmode.prepass(if (target) |rt| rt.texture.width else rl.GetRenderWidth(), if (target) |rt| rt.texture.height else rl.GetRenderHeight());

        const boxed = playing and !render.clean_shot and !net.dialogUp() and !bench.screen and render.skip & (128 | 262144) == 0 and hud.scopeFilled(&game);

        if (!assets.mobile and surfaceaudit.enabled) surfaceaudit.arm();
        if (target) |rt| {
            const scene_start = rl.GetTime();

            gputime.mark(0);
            nitrofx.pass = if (!assets.mobile and !raced and rt.texture.width < rl.GetRenderWidth() and game.racing and nitroview.heroWanted() and nitro.skip & 8192 == 0 and render.skip & 512 == 0 and !(driving.camera == .hood and driving.place == 0) and driving.seat != null and !game.vehicles[driving.seat.?].rush.wrecked()) .world else .all;
            rl.BeginTextureMode(rt);
            renderer.begin(cam, game.time);
            if (boxed) scopeBox(rt.texture.width, rt.texture.height);
            render.scene(&renderer, &models, &arts, scenery, &rig, kit, &cars, &game, render_view, now.forward, sim_dt);
            renderer.end();
            rlgl.rlDisableScissorTest();
            dropDepth(false);
            rl.EndTextureMode();
            gputime.mark(1);
            gpuparts.cut(.held);
            stat_scene += @floatCast(rl.GetTime() - scene_start);
            bench.split = .{ @floatCast((sim_start - frame_start) * 1000), @as(f32, @floatCast((scene_start - sim_start) * 1000)) - sim_took * 1000, @floatCast((rl.GetTime() - scene_start) * 1000) };

            if (shared.terrain.current == .prism) prism_glow.process(rt.texture);

            if (nitrofx.pass == .world) {
                const hero_rt = nitroview.heroTarget(rt.texture.width, rt.texture.height);

                nitrofx.pass = .hero;
                rl.BeginTextureMode(hero_rt);
                rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
                renderer.post = false;
                renderer.keep_color = true;
                renderer.begin(cam, game.time);
                render.hero(&renderer, &cars, &game, render_view);
                renderer.end();
                renderer.keep_color = false;
                dropDepth(false);
                rl.EndTextureMode();
            }

            nitroview.process(rt.texture, cam, &game, renderer.sun_dir, render.skip & 512 == 0, raced);
        }

        rl.BeginDrawing();

        if (target != null) rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });

        if (target) |rt| {
            const src = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(rt.texture.width), .height = @floatFromInt(-rt.texture.height) };
            const dst = rl.Rectangle{ .x = 0, .y = 0, .width = @floatFromInt(rl.GetScreenWidth()), .height = @floatFromInt(rl.GetScreenHeight()) };

            if (render.skip & 512 == 0) {
                if (dronereplay.presentSplit(rt.texture) or fpvcam.present(rt.texture)) {} else if (bufferNativeScene()) {
                    gfx.blitNativeScene(rt);
                } else if (!nitroview.blit(rt.texture, cam, &game, renderer.sun_dir, nitrofx.pass == .hero)) {
                    rl.DrawTexturePro(rt.texture, src, dst, .{}, 0, rl.WHITE);
                }
            }

            if (nitrofx.pass == .hero) {
                if (!nitroview.folded()) nitroview.heroComposite();

                nitrofx.pass = .all;
            }

            if (shared.terrain.current == .prism) prism_glow.composite();
        } else {
            renderer.begin(cam, game.time);
            if (boxed) scopeBox(rl.GetRenderWidth(), rl.GetRenderHeight());
            render.scene(&renderer, &models, &arts, scenery, &rig, kit, &cars, &game, render_view, now.forward, sim_dt);
            renderer.end();
            rlgl.rlDisableScissorTest();
        }
        renderer.post = false;
        touch_mod.shown = touch_mod.active() and !(pad.id != null and pad.active);
        hud.asking = confirm.what != null;

        if (parading()) paradelabels.draw(&game, cam);

        killcam.undress(&game);

        if (killcam.covers() and !showing_results) killcam.draw(&game) else if (!render.clean_shot) {
            choosing = choosing or (battle.picking() and !showing_results);

            const uncovered = playing and !net.dialogUp() and !bench.screen and !choosing;

            if (render.skip & 128 == 0 and uncovered and !@import("tennis.zig").active() and !swordmode.active()) tags.draw(&game, cam, frame_dt);

            if (!game.racing and uncovered) render.overlay(&game, now, cam, font);
            if (!showing_results and uncovered and !dronemode.active) hud.vehicleStatus(&game, font, pad.active and pad.id != null);
            if (uncovered and !dronemode.active) air.hud(&game, font, cam);

            if (uncovered) arms.hud(&game, font, cam);
            if (render.skip & (128 | 262144) == 0 and !bench.screen and !(choosing and playing)) hud.draw(&game, player_view, font, &icons, playing, pad.active and pad.id != null);
            if (render.skip & (128 | 262144) == 0 and uncovered and swordmode.active()) @import("swordhud.zig").draw(&game, cam, pad.active and pad.id != null);
            if (aimdebug.on) {
                aimdebug.frame(loop_frames, mouse, mouse_ready and !round_over and game.dead <= 0, game.yaw, game.pitch, game.ads, now.eye, cam);
                aimdebug.draw(cam);
            }
            net.draw(&game, font, pad.id, touch_mod.active() and playing and !(pad.id != null and pad.active), !playing or bench.screen);
            if (uncovered and net.board_dialog == null and !hud.scopeFilled(&game)) hints.draw(&game, pad.active and pad.id != null);

            if (game.racing and raceonline.active) raceonline.draw(&game, cam, pad.active and pad.id != null, uncovered);

            if (choosing and playing and ridepick.draw(frame_dt)) {
                skip_click = true;
                settle = 3;
                touch = .{};
            }

            if (run_over) {
                switch (if (battle.active()) battlehud.results(&game, pad.active and pad.id != null) else net.runResults(pad.active and pad.id != null)) {
                    .none => {},
                    .again => {
                        game.match_left = 0;
                        skip_click = true;
                        settle = 3;
                        touch = .{};
                    },
                    .menu => go_home = true,
                }
            } else if (showing_results and swordmode.active()) {
                switch (@import("swordhud.zig").results(pad.active and pad.id != null)) {
                    .none => {},
                    .again => {
                        swordmode.restart();
                        skip_click = true;
                        settle = 3;
                        touch = .{};
                    },
                    .menu => go_home = true,
                }
            } else if (showing_results and jetmode.active) {
                switch (jethud.results(pad.active and pad.id != null)) {
                    .none => {},
                    .again => jetmode.restart(&game),
                    .menu => go_home = true,
                }
            } else if (showing_results and dronemode.active) {
                switch (dronehud.screens(&game, pad.active and pad.id != null)) {
                    .none => {},
                    .again => dronemode.restart(&game),
                    .menu => go_home = true,
                }
            } else if (showing_results and raceonline.active) {
                if (raceonline.results(&game, pad.active and pad.id != null) == .leave) {
                    race.reopen_setup = raceonline.ranked();
                    go_home = true;
                }
            } else if (showing_results) {
                switch (hud.raceResults(&game, font, pad.active and pad.id != null)) {
                    .none => {},
                    .restart => game.startRace(race.config),
                    .setup => {
                        race.reopen_setup = true;
                        go_home = true;
                    },
                    .menu => go_home = true,
                }
            }
        }

        if (render.skip & (128 | 131072) == 0 and touch_mod.active() and playing and !showing_results and !killcam.covers() and !net.dialogUp() and net.board_dialog == null and !(pad.id != null and pad.active)) touch.draw(font, @floatFromInt(rl.GetScreenWidth()), @floatFromInt(rl.GetScreenHeight()));

        if (!playing and !hud.asking) menu.drawGear(pad.active and pad.id != null);

        if (!playing and !menu.open and !loadout.open and !hud.asking) menu_mod.drawQuit(pad.active and pad.id != null, menu.t);

        if (!playing and !hud.asking) {
            if (game.racing) {
                if (!showing_results and !menu.open) {
                    if (!net.active) menu_mod.pauseButton(0, .refresh, "RESTART", if (pad.active and pad.id != null) "LB" else "L", menu.t);
                    menu_mod.pauseButton(4, .camera, if (driving.camera == .chase) "HOOD VIEW" else "CHASE VIEW", binds.key(binds.viewOf(&game), theme.pad_live), menu.t);
                    menu_mod.pauseButton(5, .volume, "HORN", binds.key(binds.hornOf(&game), theme.pad_live), menu.t);
                    menu_mod.pauseButton(7, .blaster, "LOADOUT", if (pad.active and pad.id != null) "L3" else "B", menu.t);
                }
            } else if (on_court) {
                if (!showing_results and !menu.open) menu_mod.drawBadminton(pad.active and pad.id != null, menu.t);
            } else if (!dronemode.active and !jetmode.active) {
                loadout.drawButton(pad.active and pad.id != null, menu.t);
            }
        }

        menu.draw(pad.active and pad.id != null);
        loadout.draw(&icons, &game, pad.active and pad.id != null);
        confirm.draw(pad.active and pad.id != null);

        if (pad_toast > 0) {
            pad_toast -= frame_dt;
            padToast(pad_seen, pad_name[0..pad_name_len :0], pad_toast);
        }
        if (bench.screen) bench.results() else if (bench.active) bench.overlay();
        cameratune.draw(game.arsenal.current().weapon, font);
        if (!assets.mobile and surfaceaudit.enabled) surfaceaudit.draw(font);

        const cpu_end = rl.GetTime();

        walkcam.shoot();
        cliprec.shoot();

        if (game.racing) brawl.capture(&game);
        if (game.racing) nitro.capture(&game);
        if (game.racing) raceonline.capture();

        if (game.racing) raceRecord(&game, game.time);
        if (game.racing) raceRam(&game);

        if (std.c.getenv("DF_SHOT")) |shot_path| {
            shot_frames += 1;

            if (std.c.getenv("DF_SHOTRUN")) |run| {
                const n = std.fmt.parseInt(u32, std.mem.sliceTo(run, 0), 10) catch 10;

                if (shot_frames >= shotFrame() and shot_frames < shotFrame() + n) {
                    var name: [512]u8 = undefined;
                    const file = std.fmt.bufPrintSentinel(&name, "{s}_{d}.png", .{ std.mem.sliceTo(shot_path, 0), shot_frames - shotFrame() }, 0) catch "run.png";

                    rlgl.rlDrawRenderBatchActive();
                    theme.screenshot(file.ptr);
                }

                if (shot_frames + 1 >= shotFrame() + n) std.c.exit(0);
            } else if (if (std.c.getenv("DF_SHOTEND") != null and dronemode.active and dronematch.over_for > 1.5) true else if (std.c.getenv("DF_SHOTSIM")) |at| game.time >= (std.fmt.parseFloat(f32, std.mem.sliceTo(at, 0)) catch 10) else shot_frames == shotFrame()) {
                rlgl.rlDrawRenderBatchActive();
                if (track.active()) std.debug.print("track chunks {d} tris {d} lods {any} draws {d} all_tris {d}\n", .{ track.visible_chunks, track.visible_tris, track.lod_hist, gfx.draw_calls, gfx.draw_tris });
                theme.screenshot(shot_path);

                if (!nextShot()) std.c.exit(0);
            }
        }

        timedShots(game.time);
        droneShots();
        jetmode.capture();

        if (std.c.getenv("DF_GOHOME")) |at| {
            if (game.time >= (std.fmt.parseFloat(f32, std.mem.sliceTo(at, 0)) catch 60)) go_home = true;
        }

        gputime.mark(2);
        gpuparts.cut(.final);
        dropDepth(true);
        frame_queue.submit();
        rl.EndDrawing();
        gputime.endFrame();
        gpuparts.endFrame();
        renderer.dyn_on = false;
        renderer.car_on = false;

        if (bench.active) {
            const fresh = gputime.serial != bench_gpu;

            bench_gpu = gputime.serial;
            bench.sample(.{ .dt = rl.GetFrameTime(), .cpu = @floatCast((cpu_end - frame_start) * 1000), .sim = sim_took * 1000, .soldiers = render.part_ms[4] * 1000, .gpu = if (fresh) gputime.last else null, .tris = gfx.draw_tris, .draws = gfx.draw_calls }, game.bots.countActive(), game.race.phase == .results);
            render.part_ms[4] = 0;
            gfx.draw_tris = 0;
            gfx.draw_calls = 0;
        }
        if (std.c.getenv("DF_TRIS") != null and !bench.active) {
            tris_frames += 1;

            if (tris_frames % 300 == 0) {
                propart.dumpTris();
                std.debug.print("frame draws {d} tris {d} trackside {d} cars {d} parts {any} shadow draws {d} tris {d} ms {d:.1} t {d:.1}\n", .{ gfx.draw_calls, gfx.draw_tris, trackside.drawn_tris, render.car_tris, render.part_tris, shadow_draws, shadow_tris, rl.GetFrameTime() * 1000, game.time });
            }

            gfx.draw_calls = 0;
            gfx.draw_tris = 0;
            render.car_tris = 0;
            render.part_tris = @splat(0);
        }
        if (game.racing and @mod(rl.GetTime(), 1) < frame_dt) raceCheck(&game);
        if (game.racing) raceLog(&game);

        frameStats(frame_dt, @floatCast(cpu_end - frame_start), @floatCast(rl.GetTime() - cpu_end));
    }

    return go_home;
}

fn camLog(game: *const Game, cam: rl.Camera3D) void {
    if (std.c.getenv("DF_CAMLOG") == null or !game.racing or game.race.phase != .running) return;

    const Vec3 = shared.math.Vec3;
    const alpha = game.accumulator / shared.movement.dt;
    const car = game.vehicles[shared.race.player_slot];
    const shown = if (@hasDecl(driving, "drawn")) driving.drawn(car, alpha) else car;
    const basis = vehicleart.bodyBasis(shown);
    const at = if (@hasDecl(driving, "drawn")) shown.pos else car.prev.lerp(car.pos, alpha);
    const s = car.spec();
    const eye = Vec3{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const aim = Vec3{ .x = cam.target.x - eye.x, .y = cam.target.y - eye.y, .z = cam.target.z - eye.z };
    const fwd = aim.normalize();
    const right = fwd.cross(.{ .y = 1 }).normalize();
    const up = right.cross(fwd);
    const tan_half = @tan(cam.fovy * std.math.pi / 360.0);
    const view_size = theme.view();
    const aspect = view_size.w / view_size.h;
    var x0: f32 = 9;
    var x1: f32 = -9;
    var y0: f32 = 9;
    var y1: f32 = -9;

    for ([_]f32{ -1, 1 }) |sx| {
        for ([_]f32{ -1, 1 }) |sz| {
            for ([_]f32{ 0.1, s.height }) |h| {
                const p = at.add(basis.x.scale(sx * s.width * 0.5)).add(basis.z.scale(sz * s.length * 0.5)).add(basis.y.scale(h));
                const d = p.sub(eye);
                const depth = d.dot(fwd);

                if (depth < 0.1) continue;

                const nx = d.dot(right) / (depth * tan_half * aspect);
                const ny = d.dot(up) / (depth * tan_half);
                const fx = 0.5 + nx * 0.5;
                const fy = 0.5 - ny * 0.5;

                x0 = @min(x0, fx);
                x1 = @max(x1, fx);
                y0 = @min(y0, fy);
                y1 = @max(y1, fy);
            }
        }
    }

    const pitch = std.math.asin(std.math.clamp(fwd.y, -1, 1)) * 180 / std.math.pi;
    const horizon = 0.5 + 0.5 * @tan(pitch * std.math.pi / 180) / tan_half;
    const ground = shared.terrain.height(at.x, at.z);
    const dial = car.speed * 3.6 * 1.6;

    std.debug.print("CAM dial={d:.0} dist={d:.2} height={d:.2} pitch={d:.1} fov={d:.1} box={d:.3},{d:.3},{d:.3},{d:.3} cx={d:.3} cy={d:.3} w={d:.3} h={d:.3} horizon={d:.3} air={} carh={d:.2} roll={d:.1} eye={d:.1},{d:.1},{d:.1} fwd={d:.3},{d:.3} car={d:.1},{d:.1}\n", .{ dial, eye.distance(at), eye.y - ground, pitch, cam.fovy, x0, y0, x1, y1, (x0 + x1) * 0.5, (y0 + y1) * 0.5, x1 - x0, y1 - y0, horizon, !car.grounded, car.pos.y - ground, std.math.asin(std.math.clamp(basis.x.y, -1, 1)) * 180 / std.math.pi, eye.x, eye.y, eye.z, fwd.x, fwd.z, at.x, at.z });
}
