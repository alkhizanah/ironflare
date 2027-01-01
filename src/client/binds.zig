const std = @import("std");
const rl = @import("raylib");
const bindset = @import("bindset.zig");
const padshape = @import("padshape.zig");
const pads = @import("pads.zig");
const settings = @import("settings.zig");
const game_mod = @import("game.zig");

pub const Action = bindset.Action;
pub const Bind = bindset.Bind;
pub const Device = bindset.Device;
pub const Group = bindset.Group;

const code = bindset.code;
const long_actions = bindset.long_actions;
const Triggered = struct { value: f32 = 0, gate: padshape.Gate = .{}, down: bool = false, pressed: bool = false };

pub var set: bindset.Set = .defaults;
pub var scoped: [2]bool = .{ false, false };
pub var click_muted = false;

var pad: ?c_int = null;
var wheels: [2]bindset.Wheel = @splat(.{});
var triggers: [2]Triggered = @splat(.{});
var timers: [2][long_actions.len]bindset.Timer = @splat(@splat(.{}));
var results: [2][long_actions.len]bindset.Timer.Result = @splat(@splat(.none));
var current: Group = .foot;

comptime {
    std.debug.assert(code.space == rl.KEY_SPACE and code.tab == rl.KEY_TAB and code.left_shift == rl.KEY_LEFT_SHIFT and code.right_control == rl.KEY_RIGHT_CONTROL and code.up == rl.KEY_UP);
    std.debug.assert(code.dpad_up == rl.GAMEPAD_BUTTON_LEFT_FACE_UP and code.y == rl.GAMEPAD_BUTTON_RIGHT_FACE_UP and code.a == rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN and code.lt == rl.GAMEPAD_BUTTON_LEFT_TRIGGER_2 and code.rt == rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_2 and code.back == rl.GAMEPAD_BUTTON_MIDDLE_LEFT and code.r3 == rl.GAMEPAD_BUTTON_RIGHT_THUMB);
}

pub fn groupOf(g: *const game_mod.Game) Group {
    const driving = @import("driving.zig");

    if (@import("jetmode.zig").active) return .jet;
    if (@import("dronemode.zig").active) return .drone;
    if (@import("swordmode.zig").active()) return .sword;
    if (@import("tennis.zig").active()) return .court;
    if (g.racing) return if (@import("brawl.zig").riding_bike) .bike else .car;
    if (@import("air.zig").flying()) return .plane;

    return if (driving.driver()) .vehicle else .foot;
}

pub fn aimOf(group: Group) Action {
    return switch (group) {
        .vehicle => .vehicle_missile,
        .plane => .plane_missile,
        .car => .car_lean,
        .bike => .bike_hit_right,
        .jet => .jet_missile,
        .drone => .drone_missile,
        .court => .court_smash,
        .sword => .sword_block,
        .foot, .general => .foot_aim,
    };
}

pub fn viewOf(g: *const game_mod.Game) Action {
    return if (groupOf(g) == .bike) .bike_camera else .car_camera;
}

pub fn hornOf(g: *const game_mod.Game) Action {
    return if (groupOf(g) == .bike) .bike_horn else .car_horn;
}

pub fn sample(id: ?c_int, dt: f32) void {
    const move = rl.GetMouseWheelMove();

    pad = id;
    wheels[0].step(move, dt);
    wheels[1].step(-move, dt);
    readTriggers();
}

pub fn inPlay() Group {
    return current;
}

pub fn frame(g: *const game_mod.Game, id: ?c_int, dt: f32) void {
    const group = groupOf(g);

    sample(id, dt);

    if (group != current) timers = @splat(@splat(.{}));

    current = group;

    for ([_]Device{ .keys, .pad }, &timers, &results) |device, *clocks, *out| {
        for (long_actions, clocks, out) |a, *t, *r| {
            r.* = .none;

            if (!reads(a)) continue;

            for (set.get(device, a)) |b| {
                if (!b.bound() or b.isWheel() or !set.holds(device, a, b)) continue;

                r.* = t.step(rawPressed(b) > 0, rawDown(b), a.info().after, dt);

                break;
            }
        }
    }
}

fn reads(a: Action) bool {
    return a.group() == current or (a.group() == .vehicle and current == .foot and @import("driving.zig").driving());
}

fn readTriggers() void {
    const id = pad orelse {
        triggers = @splat(.{});

        return;
    };
    const zones = if (pads.hall(id)) padshape.hall else padshape.worn;
    const point = padshape.pick(settings.fire_point, zones.fire);

    for (&triggers, [_]c_int{ rl.GAMEPAD_AXIS_LEFT_TRIGGER, rl.GAMEPAD_AXIS_RIGHT_TRIGGER }, [_]f32{ settings.lt_deadzone, settings.rt_deadzone }) |*t, axis_id, zone| {
        const was = t.down;

        t.value = padshape.trigger(pads.trigger(id, axis_id), padshape.pick(zone, zones.trigger));
        t.down = t.gate.update(t.value, point);
        t.pressed = t.down and !was;
    }
}

fn triggerOf(b: Bind) ?*const Triggered {
    if (b.kind != .pad) return null;

    return switch (b.code) {
        code.lt => &triggers[0],
        code.rt => &triggers[1],
        else => null,
    };
}

fn rawDown(b: Bind) bool {
    if (triggerOf(b)) |t| return t.down;

    return switch (b.kind) {
        .none => false,
        .key => rl.IsKeyDown(b.code),
        .mouse => !(click_muted and b.code == 0) and rl.IsMouseButtonDown(b.code),
        .wheel => wheels[b.code].left > 0,
        .pad => if (pad) |id| rl.IsGamepadButtonDown(id, b.code) else false,
    };
}

fn rawPressed(b: Bind) u8 {
    if (triggerOf(b)) |t| return @intFromBool(t.pressed);

    return switch (b.kind) {
        .none => 0,
        .key => @intFromBool(rl.IsKeyPressed(b.code)),
        .mouse => @intFromBool(!(click_muted and b.code == 0) and rl.IsMouseButtonPressed(b.code)),
        .wheel => wheels[b.code].notches,
        .pad => @intFromBool(if (pad) |id| rl.IsGamepadButtonPressed(id, b.code) else false),
    };
}

fn masked(device: Device, a: Action, b: Bind) bool {
    const zooming = scoped[@backingInt(device)];

    if (a.scope()) return !zooming;

    return zooming and a.group() == .foot and (set.has(device, .scope_in, b) or set.has(device, .scope_out, b));
}

fn result(device: Device, a: Action) bindset.Timer.Result {
    const i = std.mem.indexOfScalar(Action, &long_actions, a) orelse return .none;

    return results[@backingInt(device)][i];
}

fn presses(device: Device, a: Action, b: Bind) u8 {
    if (!b.bound() or masked(device, a, b)) return 0;
    if (b.isWheel()) return rawPressed(b);
    if (set.holds(device, a, b)) return @intFromBool(result(device, a) == .long);
    if (!a.info().held) if (set.holdPartner(device, a, b)) |partner| return @intFromBool(result(device, partner) == .tap);

    return rawPressed(b);
}

pub fn taps(device: Device, a: Action) u8 {
    const slots = set.get(device, a);

    return presses(device, a, slots[0]) +| presses(device, a, slots[1]);
}

pub fn pressed(device: Device, a: Action) bool {
    return taps(device, a) > 0;
}

pub fn down(device: Device, a: Action) bool {
    for (set.get(device, a)) |b| {
        if (!masked(device, a, b) and rawDown(b)) return true;
    }

    return false;
}

pub fn either(a: Action) bool {
    return down(.keys, a) or down(.pad, a);
}

pub fn keyedDown(a: Action) bool {
    for (set.get(.keys, a)) |b| {
        if (!b.isWheel() and !masked(.keys, a, b) and rawDown(b)) return true;
    }

    return false;
}

pub fn wheelTaps(a: Action) u8 {
    var count: u8 = 0;

    for (set.get(.keys, a)) |b| {
        if (b.isWheel()) count +|= presses(.keys, a, b);
    }

    return count;
}

pub fn level(a: Action) f32 {
    var most: f32 = 0;

    for (set.get(.pad, a)) |b| {
        most = @max(most, if (triggerOf(b)) |t| t.value else @as(f32, if (rawDown(b)) 1 else 0));
    }

    return most;
}

pub fn pull(a: Action) f32 {
    var most: f32 = 0;

    for (set.get(.pad, a)) |b| {
        const curve = if (b.code == code.lt) settings.lt_curve else settings.rt_curve;

        most = @max(most, if (triggerOf(b)) |t| padshape.bend(t.value, curve) else @as(f32, if (rawDown(b)) 1 else 0));
    }

    return most;
}

pub fn axis(device: Device, negative: Action, positive: Action) f32 {
    var value: f32 = 0;

    if (down(device, positive)) value += 1;
    if (down(device, negative)) value -= 1;

    return value;
}

pub fn caught(device: Device) ?Bind {
    if (device == .pad) {
        if (pad == null) return null;

        if (triggers[0].pressed) return bindset.button(code.lt);
        if (triggers[1].pressed) return bindset.button(code.rt);

        for (1..18) |k| {
            const b = bindset.button(@intCast(k));

            if (k != code.start and k != code.guide and triggerOf(b) == null and rawPressed(b) > 0) return b;
        }

        return null;
    }

    for (0..7) |k| {
        if (rl.IsMouseButtonPressed(@intCast(k))) return .{ .kind = .mouse, .code = @intCast(k) };
    }

    if (wheels[0].notches > 0) return bindset.wheel_up;
    if (wheels[1].notches > 0) return bindset.wheel_down;

    const k = rl.GetKeyPressed();

    if (k < 32 or k > 348 or k == rl.KEY_ESCAPE or k == rl.KEY_F11) return null;

    return bindset.key(@intCast(k));
}

pub const Show = union(enum) {
    one: Action,
    all: Action,
    click: Action,
    hold: Action,
    list: []const Action,
    sum: [2]Action,
    then: [2]Action,
    twice: Action,
    stick: struct { pad: [:0]const u8, keys: []const Action },
    seat,
    raw: struct { pad: [:0]const u8, keys: [:0]const u8 },
};

pub const pause: Show = .{ .raw = .{ .pad = "Start", .keys = "Esc" } };
pub const look: Show = .{ .raw = .{ .pad = "RS", .keys = "Mouse" } };

var pool: [160][48]u8 = undefined;
var pool_at: usize = 0;

fn scratch() []u8 {
    pool_at = (pool_at + 1) % pool.len;

    return &pool[pool_at];
}

fn put(comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(scratch(), fmt, args, 0) catch "";
}

fn wordy(b: Bind) [:0]const u8 {
    if (b.kind == .mouse) switch (b.code) {
        0 => return "Left click",
        1 => return "Right click",
        2 => return "Middle click",
        else => {},
    };

    return bindset.name(b);
}

pub fn key(a: Action, by_pad: bool) [:0]const u8 {
    const device: Device = if (by_pad) .pad else .keys;
    const b = set.first(device, a);

    if (!b.bound()) return "";

    return if (set.holds(device, a, b)) put("Hold {s}", .{bindset.name(b)}) else bindset.name(b);
}

pub fn slotName(a: Action, device: Device, b: Bind) [:0]const u8 {
    return if (set.holds(device, a, b)) put("Hold {s}", .{bindset.name(b)}) else wordy(b);
}

pub fn steered(a: Action) bool {
    return switch (a) {
        .foot_forward, .foot_left, .foot_back, .foot_right => true,
        .vehicle_left, .vehicle_right, .plane_left, .plane_right => true,
        .car_left, .car_right, .bike_left, .bike_right => true,
        .jet_left, .jet_right, .jet_up, .jet_down => true,
        .drone_forward, .drone_left, .drone_back, .drone_right => true,
        .court_forward, .court_left, .court_back, .court_right => true,
        .sword_forward, .sword_left, .sword_back, .sword_right => true,
        else => false,
    };
}

pub fn bare(a: Action, by_pad: bool) [:0]const u8 {
    const b = set.first(if (by_pad) .pad else .keys, a);

    return if (b.bound()) bindset.name(b) else "";
}

fn joined(device: Device, actions: []const Action, between: []const u8) [:0]const u8 {
    var firsts: [4]Bind = undefined;
    const n = @min(actions.len, firsts.len);

    for (firsts[0..n], actions[0..n]) |*b, a| b.* = set.first(device, a);

    return bindset.join(firsts[0..n], between, scratch());
}

fn linked(device: Device, pair: [2]Action, comptime fmt: []const u8) [:0]const u8 {
    const a = set.first(device, pair[0]);
    const b = set.first(device, pair[1]);

    return if (a.bound() and b.bound()) put(fmt, .{ bindset.name(a), bindset.name(b) }) else "";
}

pub fn show(s: Show, by_pad: bool) [:0]const u8 {
    const device: Device = if (by_pad) .pad else .keys;

    switch (s) {
        .one => |a| return key(a, by_pad),
        .all => |a| {
            const slots = set.get(device, a);

            if (!slots[0].bound() or !slots[1].bound() or (slots[1].isWheel() and slots[1].eql(bindset.Set.defaults.get(device, a)[1])) or bindset.twins(slots[0], slots[1]) or set.holds(device, a, slots[0])) return key(a, by_pad);

            return put("{s} / {s}", .{ bindset.name(slots[0]), bindset.name(slots[1]) });
        },
        .click => |a| {
            const slots = set.get(device, a);

            if (!slots[0].bound() or !slots[1].bound() or bindset.twins(slots[0], slots[1])) {
                const b = set.first(device, a);

                return if (b.bound()) wordy(b) else "";
            }

            return put("{s} / {s}", .{ wordy(slots[0]), wordy(slots[1]) });
        },
        .hold => |a| {
            const b = set.first(device, a);

            return if (b.bound()) put("Hold {s}", .{bindset.name(b)}) else "";
        },
        .twice => |a| {
            const b = set.first(device, a);

            return if (b.bound() and !by_pad) put("{s} {s}", .{ bindset.name(b), bindset.name(b) }) else "";
        },
        .list => |actions| return joined(device, actions, if (actions.len > 2) " " else " / "),
        .sum => |pair| {
            const b = set.first(device, pair[1]);

            if (by_pad and b.bound() and !set.first(.pad, pair[0]).bound()) return put("LS + {s}", .{bindset.name(b)});

            return linked(device, pair, "{s} + {s}");
        },
        .then => |pair| return linked(device, pair, "{s}, {s}"),
        .stick => |t| {
            if (by_pad) return t.pad;

            return joined(device, t.keys, if (t.keys.len > 2) " " else " / ");
        },
        .seat => {
            const pick = set.first(device, .vehicle_seat_pick);
            const numbers = joined(device, &.{ .foot_slot1, .foot_slot2, .foot_slot3, .foot_slot4 }, " ");

            return if (pick.bound() and numbers.len > 0) put("{s} {s}", .{ bindset.name(pick), numbers }) else "";
        },
        .raw => |r| return if (by_pad) r.pad else r.keys,
    }
}

pub const walk_keys = [_]Action{ .foot_forward, .foot_left, .foot_back, .foot_right };
pub const drive_keys = [_]Action{ .vehicle_gas, .vehicle_left, .vehicle_brake, .vehicle_right };
pub const race_keys = [_]Action{ .car_gas, .car_left, .car_brake, .car_right };
pub const ride_keys = [_]Action{ .bike_gas, .bike_left, .bike_brake, .bike_right };
pub const drone_keys = [_]Action{ .drone_forward, .drone_left, .drone_back, .drone_right };
pub const court_keys = [_]Action{ .court_forward, .court_left, .court_back, .court_right };
pub const sword_keys = [_]Action{ .sword_forward, .sword_left, .sword_back, .sword_right };
