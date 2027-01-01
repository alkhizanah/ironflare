const std = @import("std");

pub const Device = enum { keys, pad };

pub const Group = enum {
    foot,
    vehicle,
    plane,
    car,
    bike,
    jet,
    drone,
    court,
    sword,
    general,

    pub fn name(g: Group) [:0]const u8 {
        return switch (g) {
            .foot => "On foot",
            .vehicle => "Vehicles",
            .plane => "Battle jet",
            .car => "Race car",
            .bike => "Race bike",
            .jet => "Dogfight",
            .drone => "Drone",
            .court => "Badminton",
            .sword => "Sword",
            .general => "General",
        };
    }
};

pub const Kind = enum { none, key, mouse, wheel, pad };

pub const Bind = struct {
    kind: Kind = .none,
    code: u16 = 0,

    pub fn eql(a: Bind, b: Bind) bool {
        return a.kind == b.kind and a.code == b.code;
    }

    pub fn bound(b: Bind) bool {
        return b.kind != .none;
    }

    pub fn isWheel(b: Bind) bool {
        return b.kind == .wheel;
    }
};

pub const code = struct {
    pub const space = 32;
    pub const tab = 258;
    pub const right = 262;
    pub const left = 263;
    pub const down = 264;
    pub const up = 265;
    pub const left_shift = 340;
    pub const left_control = 341;
    pub const left_alt = 342;
    pub const right_shift = 344;
    pub const right_control = 345;
    pub const dpad_up = 1;
    pub const dpad_right = 2;
    pub const dpad_down = 3;
    pub const dpad_left = 4;
    pub const y = 5;
    pub const b = 6;
    pub const a = 7;
    pub const x = 8;
    pub const lb = 9;
    pub const lt = 10;
    pub const rb = 11;
    pub const rt = 12;
    pub const back = 13;
    pub const guide = 14;
    pub const start = 15;
    pub const l3 = 16;
    pub const r3 = 17;
};

pub const wheel_up: Bind = .{ .kind = .wheel, .code = 0 };
pub const wheel_down: Bind = .{ .kind = .wheel, .code = 1 };

const none: Bind = .{};
const lmb: Bind = .{ .kind = .mouse, .code = 0 };
const rmb: Bind = .{ .kind = .mouse, .code = 1 };
const mmb: Bind = .{ .kind = .mouse, .code = 2 };
const space = key(code.space);
const shift = key(code.left_shift);
const right_shift = key(code.right_shift);
const ctrl = key(code.left_control);

pub fn key(k: u16) Bind {
    return .{ .kind = .key, .code = k };
}

pub fn button(k: u16) Bind {
    return .{ .kind = .pad, .code = k };
}

pub const Action = enum {
    foot_forward,
    foot_back,
    foot_left,
    foot_right,
    foot_jump,
    foot_crouch,
    foot_walk,
    foot_jetpack,
    foot_fire,
    foot_aim,
    foot_reload,
    foot_shoulder,
    foot_interact,
    foot_throw,
    foot_enter,
    foot_parry,
    foot_grenade,
    foot_swap,
    foot_prev,
    foot_next,
    foot_slot1,
    foot_slot2,
    foot_slot3,
    foot_slot4,
    foot_knife,
    foot_camera,
    scope_in,
    scope_out,

    vehicle_gas,
    vehicle_brake,
    vehicle_left,
    vehicle_right,
    vehicle_handbrake,
    vehicle_boost,
    vehicle_fire,
    vehicle_missile,
    vehicle_gun,
    vehicle_scope,
    vehicle_camera,
    vehicle_horn,
    vehicle_exit,
    vehicle_reset,
    vehicle_seat,
    vehicle_seat_pick,

    plane_fast,
    plane_slow,
    plane_left,
    plane_right,
    plane_up,
    plane_down,
    plane_burner,
    plane_look,
    plane_fire,
    plane_missile,
    plane_bomb,
    plane_flare,
    plane_exit,

    car_gas,
    car_brake,
    car_left,
    car_right,
    car_drift,
    car_boost,
    car_shock,
    car_trick,
    car_fire,
    car_lean,
    car_prev,
    car_next,
    car_slot1,
    car_slot2,
    car_slot3,
    car_slot4,
    car_camera,
    car_horn,
    car_reset,

    bike_gas,
    bike_brake,
    bike_left,
    bike_right,
    bike_drift,
    bike_boost,
    bike_shock,
    bike_trick,
    bike_hit_left,
    bike_hit_right,
    bike_kick,
    bike_grab,
    bike_fire,
    bike_block,
    bike_target,
    bike_load,
    bike_prev,
    bike_next,
    bike_slot1,
    bike_slot2,
    bike_slot3,
    bike_slot4,
    bike_camera,
    bike_horn,
    bike_reset,

    jet_gas,
    jet_brake,
    jet_left,
    jet_right,
    jet_up,
    jet_down,
    jet_roll_left,
    jet_roll_right,
    jet_gun,
    jet_missile,
    jet_flare,
    jet_target,
    jet_look,

    drone_forward,
    drone_back,
    drone_left,
    drone_right,
    drone_up,
    drone_down,
    drone_boost,
    drone_brake,
    drone_fire,
    drone_missile,
    drone_camera,

    court_forward,
    court_back,
    court_left,
    court_right,
    court_drive,
    court_smash,
    court_drop,
    court_clear,
    court_jump,
    court_dash,
    court_camera,

    sword_forward,
    sword_back,
    sword_left,
    sword_right,
    sword_cut,
    sword_heavy,
    sword_block,
    sword_dodge,
    sword_bash,
    sword_spin,
    sword_jump,
    sword_target,
    sword_camera,

    scores,
    map,
    loadout,

    pub fn info(a: Action) Info {
        return table.get(a);
    }

    pub fn group(a: Action) Group {
        return table.get(a).group;
    }

    pub fn scope(a: Action) bool {
        return a == .scope_in or a == .scope_out;
    }
};

pub const Long = enum { never, shared, on_pad };

pub const Info = struct {
    group: Group,
    label: [:0]const u8,
    keys: [2]Bind,
    pad: [2]Bind,
    held: bool = false,
    long: Long = .never,
    after: f32 = 0,
};

fn press(group: Group, label: [:0]const u8, keys: [2]Bind, pad: [2]Bind) Info {
    return .{ .group = group, .label = label, .keys = keys, .pad = pad };
}

fn hold(group: Group, label: [:0]const u8, keys: [2]Bind, pad: [2]Bind) Info {
    return .{ .group = group, .label = label, .keys = keys, .pad = pad, .held = true };
}

fn long(group: Group, label: [:0]const u8, keys: [2]Bind, pad: [2]Bind, kind: Long, after: f32) Info {
    return .{ .group = group, .label = label, .keys = keys, .pad = pad, .long = kind, .after = after };
}

const unset: [2]Bind = .{ none, none };

fn one(b: Bind) [2]Bind {
    return .{ b, none };
}

const table = std.EnumArray(Action, Info).init(.{
    .foot_forward = hold(.foot, "Move forward", .{ key('W'), wheel_up }, unset),
    .foot_back = hold(.foot, "Move back", one(key('S')), unset),
    .foot_left = hold(.foot, "Move left", one(key('A')), unset),
    .foot_right = hold(.foot, "Move right", one(key('D')), unset),
    .foot_jump = hold(.foot, "Jump", .{ space, wheel_down }, one(button(code.a))),
    .foot_crouch = hold(.foot, "Crouch, slide", one(ctrl), one(button(code.b))),
    .foot_walk = hold(.foot, "Sprint, steady scope", one(shift), one(button(code.l3))),
    .foot_jetpack = hold(.foot, "Jetpack", one(key(code.left_alt)), unset),
    .foot_fire = hold(.foot, "Shoot", one(lmb), one(button(code.rt))),
    .foot_aim = hold(.foot, "Aim", one(rmb), one(button(code.lt))),
    .foot_reload = press(.foot, "Reload", one(key('R')), one(button(code.x))),
    .foot_shoulder = hold(.foot, "Shoulder aim", one(key('Z')), one(button(code.r3))),
    .foot_interact = long(.foot, "Pick up", one(key('E')), one(button(code.x)), .shared, 0.3),
    .foot_throw = press(.foot, "Throw gun", one(key('T')), one(button(code.dpad_down))),
    .foot_enter = press(.foot, "Get in vehicle", one(key('F')), one(button(code.y))),
    .foot_parry = press(.foot, "Parry", one(key('C')), one(button(code.y))),
    .foot_grenade = press(.foot, "Grenade", one(key('G')), one(button(code.rb))),
    .foot_swap = press(.foot, "Last weapon", one(key('Q')), one(button(code.lb))),
    .foot_prev = press(.foot, "Previous weapon", unset, one(button(code.dpad_left))),
    .foot_next = press(.foot, "Next weapon", unset, one(button(code.dpad_right))),
    .foot_slot1 = press(.foot, "Weapon 1", one(key('1')), unset),
    .foot_slot2 = press(.foot, "Weapon 2", one(key('2')), unset),
    .foot_slot3 = press(.foot, "Weapon 3", one(key('3')), unset),
    .foot_slot4 = press(.foot, "Weapon 4", one(key('4')), unset),
    .foot_knife = press(.foot, "Knife", one(key('5')), one(button(code.dpad_up))),
    .foot_camera = press(.foot, "Camera view", one(key('V')), unset),
    .scope_in = press(.foot, "Scope zoom in", one(wheel_up), one(button(code.dpad_up))),
    .scope_out = press(.foot, "Scope zoom out", one(wheel_down), one(button(code.dpad_down))),

    .vehicle_gas = hold(.vehicle, "Gas", one(key('W')), one(button(code.rt))),
    .vehicle_brake = hold(.vehicle, "Brake, reverse", one(key('S')), one(button(code.lt))),
    .vehicle_left = hold(.vehicle, "Steer left", one(key('A')), unset),
    .vehicle_right = hold(.vehicle, "Steer right", one(key('D')), unset),
    .vehicle_handbrake = hold(.vehicle, "Handbrake", one(space), one(button(code.a))),
    .vehicle_boost = hold(.vehicle, "Boost", .{ shift, right_shift }, .{ button(code.b), button(code.l3) }),
    .vehicle_fire = hold(.vehicle, "Main gun", one(lmb), one(button(code.rb))),
    .vehicle_missile = hold(.vehicle, "Missiles", one(rmb), one(button(code.lb))),
    .vehicle_gun = hold(.vehicle, "Machine gun, flak", one(key('G')), one(button(code.x))),
    .vehicle_scope = press(.vehicle, "Scope", .{ key('N'), mmb }, unset),
    .vehicle_camera = press(.vehicle, "Camera view", one(key('C')), one(button(code.dpad_up))),
    .vehicle_horn = hold(.vehicle, "Horn", one(key('H')), one(button(code.dpad_down))),
    .vehicle_exit = press(.vehicle, "Get out", .{ key('F'), key('E') }, one(button(code.y))),
    .vehicle_reset = long(.vehicle, "Reset", one(key('R')), one(button(code.y)), .on_pad, 0.7),
    .vehicle_seat = press(.vehicle, "Next seat", unset, one(button(code.r3))),
    .vehicle_seat_pick = hold(.vehicle, "Seat, with a number", .{ ctrl, key(code.right_control) }, unset),

    .plane_fast = hold(.plane, "Faster", one(key('W')), one(button(code.rt))),
    .plane_slow = hold(.plane, "Slower", one(key('S')), one(button(code.lt))),
    .plane_left = hold(.plane, "Turn left", one(key('A')), unset),
    .plane_right = hold(.plane, "Turn right", one(key('D')), unset),
    .plane_up = hold(.plane, "Fly up", one(space), one(button(code.a))),
    .plane_down = hold(.plane, "Fly down", one(ctrl), unset),
    .plane_burner = hold(.plane, "Afterburner", .{ shift, right_shift }, .{ button(code.b), button(code.l3) }),
    .plane_look = hold(.plane, "Look round", one(key('C')), unset),
    .plane_fire = hold(.plane, "Guns", one(lmb), one(button(code.rb))),
    .plane_missile = hold(.plane, "Missile", one(rmb), one(button(code.lb))),
    .plane_bomb = press(.plane, "Bomb", one(key('G')), one(button(code.dpad_down))),
    .plane_flare = press(.plane, "Flares", one(key('X')), one(button(code.x))),
    .plane_exit = press(.plane, "Jump out", .{ key('F'), key('E') }, one(button(code.y))),

    .car_gas = hold(.car, "Gas", one(key('W')), one(button(code.rt))),
    .car_brake = hold(.car, "Brake", one(key('S')), one(button(code.lt))),
    .car_left = hold(.car, "Steer left", one(key('A')), unset),
    .car_right = hold(.car, "Steer right", one(key('D')), unset),
    .car_drift = hold(.car, "Drift", one(space), one(button(code.b))),
    .car_boost = hold(.car, "Nitro", .{ shift, right_shift }, .{ button(code.rb), button(code.l3) }),
    .car_shock = press(.car, "Shockwave", unset, one(button(code.a))),
    .car_trick = press(.car, "360, roll", one(key('X')), one(button(code.x))),
    .car_fire = hold(.car, "Shoot", one(lmb), one(button(code.rt))),
    .car_lean = hold(.car, "Lean out", one(rmb), one(button(code.lb))),
    .car_prev = press(.car, "Previous gun", one(wheel_up), one(button(code.dpad_left))),
    .car_next = press(.car, "Next gun", one(wheel_down), one(button(code.dpad_right))),
    .car_slot1 = press(.car, "Gun type 1", one(key('1')), unset),
    .car_slot2 = press(.car, "Gun type 2", one(key('2')), unset),
    .car_slot3 = press(.car, "Gun type 3", one(key('3')), unset),
    .car_slot4 = press(.car, "Gun type 4", one(key('4')), unset),
    .car_camera = press(.car, "Camera view", one(key('C')), one(button(code.dpad_up))),
    .car_horn = hold(.car, "Horn", one(key('H')), one(button(code.dpad_down))),
    .car_reset = long(.car, "Reset", one(key('R')), one(button(code.y)), .on_pad, 0.7),

    .bike_gas = hold(.bike, "Gas", one(key('W')), one(button(code.rt))),
    .bike_brake = hold(.bike, "Brake", one(key('S')), one(button(code.lt))),
    .bike_left = hold(.bike, "Steer left", one(key('A')), unset),
    .bike_right = hold(.bike, "Steer right", one(key('D')), unset),
    .bike_drift = hold(.bike, "Drift", one(space), one(button(code.l3))),
    .bike_boost = hold(.bike, "Nitro", .{ shift, right_shift }, one(button(code.rb))),
    .bike_shock = press(.bike, "Shockwave", unset, one(button(code.a))),
    .bike_trick = press(.bike, "360 spin", one(key('X')), one(button(code.x))),
    .bike_hit_left = hold(.bike, "Hit left", one(lmb), one(button(code.x))),
    .bike_hit_right = hold(.bike, "Hit right", one(rmb), one(button(code.y))),
    .bike_kick = press(.bike, "Kick", one(key('E')), one(button(code.b))),
    .bike_grab = press(.bike, "Grab", one(key('Q')), unset),
    .bike_fire = hold(.bike, "Shoot, grab", one(lmb), one(button(code.rt))),
    .bike_block = press(.bike, "Deflect", one(key('F')), one(button(code.lb))),
    .bike_target = press(.bike, "Next target", one(key(code.tab)), one(button(code.r3))),
    .bike_load = press(.bike, "Reload", one(key('T')), unset),
    .bike_prev = press(.bike, "Previous weapon", one(wheel_up), unset),
    .bike_next = press(.bike, "Next weapon", one(wheel_down), unset),
    .bike_slot1 = press(.bike, "Weapon type 1", one(key('1')), one(button(code.dpad_up))),
    .bike_slot2 = press(.bike, "Weapon type 2", one(key('2')), one(button(code.dpad_left))),
    .bike_slot3 = press(.bike, "Weapon type 3", one(key('3')), one(button(code.dpad_right))),
    .bike_slot4 = press(.bike, "Weapon type 4", one(key('4')), one(button(code.dpad_down))),
    .bike_camera = press(.bike, "Camera view", one(key('C')), one(button(code.back))),
    .bike_horn = hold(.bike, "Horn", one(key('H')), unset),
    .bike_reset = long(.bike, "Reset", one(key('R')), one(button(code.back)), .on_pad, 0.6),

    .jet_gas = hold(.jet, "Afterburner", .{ key('W'), shift }, one(button(code.rt))),
    .jet_brake = hold(.jet, "Air brake", one(key('S')), one(button(code.lt))),
    .jet_left = hold(.jet, "Turn left", .{ key('A'), key(code.left) }, unset),
    .jet_right = hold(.jet, "Turn right", .{ key('D'), key(code.right) }, unset),
    .jet_up = hold(.jet, "Nose up", .{ space, key(code.down) }, unset),
    .jet_down = hold(.jet, "Nose down", .{ ctrl, key(code.up) }, unset),
    .jet_roll_left = hold(.jet, "Roll left", one(key('Q')), unset),
    .jet_roll_right = hold(.jet, "Roll right", one(key('E')), unset),
    .jet_gun = hold(.jet, "Gun", one(lmb), one(button(code.rb))),
    .jet_missile = press(.jet, "Missile", .{ rmb, key('F') }, one(button(code.lb))),
    .jet_flare = press(.jet, "Flares", .{ key('X'), mmb }, one(button(code.x))),
    .jet_target = press(.jet, "Next target", .{ key('R'), key(code.tab) }, one(button(code.y))),
    .jet_look = hold(.jet, "Look round", one(key('C')), one(button(code.b))),

    .drone_forward = hold(.drone, "Fly forward", one(key('W')), unset),
    .drone_back = hold(.drone, "Fly back", one(key('S')), unset),
    .drone_left = hold(.drone, "Fly left", one(key('A')), unset),
    .drone_right = hold(.drone, "Fly right", one(key('D')), unset),
    .drone_up = hold(.drone, "Climb", .{ space, key(code.left_alt) }, .{ button(code.rb), button(code.a) }),
    .drone_down = hold(.drone, "Descend", .{ ctrl, key('C') }, one(button(code.lb))),
    .drone_boost = hold(.drone, "Boost", .{ shift, right_shift }, .{ button(code.l3), button(code.b) }),
    .drone_brake = hold(.drone, "Brake", one(key('X')), one(button(code.x))),
    .drone_fire = hold(.drone, "Blaster", one(lmb), one(button(code.rt))),
    .drone_missile = press(.drone, "Missile", .{ rmb, key('F') }, one(button(code.lt))),
    .drone_camera = press(.drone, "Camera view", one(key('V')), one(button(code.r3))),

    .court_forward = hold(.court, "Move forward", one(key('W')), unset),
    .court_back = hold(.court, "Move back", one(key('S')), unset),
    .court_left = hold(.court, "Move left", one(key('A')), unset),
    .court_right = hold(.court, "Move right", one(key('D')), unset),
    .court_drive = hold(.court, "Drive", one(lmb), one(button(code.x))),
    .court_smash = hold(.court, "Smash", one(rmb), one(button(code.rt))),
    .court_drop = hold(.court, "Drop", one(key('E')), one(button(code.b))),
    .court_clear = hold(.court, "Clear", one(key('F')), one(button(code.y))),
    .court_jump = hold(.court, "Jump", one(space), one(button(code.a))),
    .court_dash = hold(.court, "Dash", one(shift), one(button(code.rb))),
    .court_camera = press(.court, "Camera view", one(key('V')), one(button(code.lb))),

    .sword_forward = hold(.sword, "Move forward", one(key('W')), unset),
    .sword_back = hold(.sword, "Move back", one(key('S')), unset),
    .sword_left = hold(.sword, "Move left", one(key('A')), unset),
    .sword_right = hold(.sword, "Move right", one(key('D')), unset),
    .sword_cut = hold(.sword, "Cut", one(lmb), .{ button(code.rb), button(code.x) }),
    .sword_heavy = hold(.sword, "Heavy cut", .{ key('R'), mmb }, one(button(code.rt))),
    .sword_block = hold(.sword, "Block", one(rmb), one(button(code.lb))),
    .sword_dodge = hold(.sword, "Dodge", .{ shift, right_shift }, one(button(code.b))),
    .sword_bash = hold(.sword, "Bash", .{ key('Q'), key('F') }, one(button(code.lt))),
    .sword_spin = hold(.sword, "Spin cut", one(key('E')), one(button(code.y))),
    .sword_jump = hold(.sword, "Jump", one(space), one(button(code.a))),
    .sword_target = hold(.sword, "Next opponent", one(key(code.tab)), one(button(code.r3))),
    .sword_camera = press(.sword, "Camera view", one(key('V')), unset),

    .scores = hold(.general, "Scores", one(key(code.tab)), one(button(code.back))),
    .map = press(.general, "Battle map", one(key('M')), unset),
    .loadout = press(.general, "Loadout", one(key('L')), unset),
});

const friends = [_][2]Action{
    .{ .foot_enter, .foot_parry },
    .{ .car_gas, .car_fire },
    .{ .bike_gas, .bike_fire },
    .{ .bike_hit_left, .bike_fire },
    .{ .bike_hit_left, .bike_trick },
};

fn together(a: Action, b: Action) bool {
    return a.group() == b.group() and a.scope() == b.scope();
}

pub fn shareable(a: Action, b: Action) bool {
    if (!together(a, b)) return true;

    for (friends) |f| {
        if ((f[0] == a and f[1] == b) or (f[0] == b and f[1] == a)) return true;
    }

    const x = a.info();
    const y = b.info();

    return (x.long != .never and y.long == .never and !y.held) or (y.long != .never and x.long == .never and !x.held);
}

const Slots = std.EnumArray(Action, [2]Bind);

pub const Set = struct {
    keys: Slots,
    pad: Slots,

    pub const defaults: Set = fresh: {
        var s: Set = .{ .keys = .initFill(unset), .pad = .initFill(unset) };

        @setEvalBranchQuota(20000);

        for (std.enums.values(Action)) |a| {
            s.keys.set(a, table.get(a).keys);
            s.pad.set(a, table.get(a).pad);
        }

        break :fresh s;
    };

    fn side(s: *Set, device: Device) *Slots {
        return switch (device) {
            .keys => &s.keys,
            .pad => &s.pad,
        };
    }

    pub fn get(s: *const Set, device: Device, a: Action) [2]Bind {
        return switch (device) {
            .keys => s.keys.get(a),
            .pad => s.pad.get(a),
        };
    }

    pub fn has(s: *const Set, device: Device, a: Action, b: Bind) bool {
        const slots = s.get(device, a);

        return slots[0].eql(b) or slots[1].eql(b);
    }

    pub fn first(s: *const Set, device: Device, a: Action) Bind {
        const slots = s.get(device, a);

        return if (slots[0].bound()) slots[0] else slots[1];
    }

    pub fn clear(s: *Set, device: Device, a: Action, slot: u1) void {
        s.side(device).getPtr(a)[slot] = none;
    }

    pub fn assign(s: *Set, device: Device, a: Action, slot: u1, b: Bind) ?Action {
        var lost: ?Action = null;

        for (std.enums.values(Action)) |other| {
            if (other == a or shareable(a, other)) continue;

            for (s.side(device).getPtr(other)) |*theirs| {
                if (!theirs.eql(b)) continue;

                theirs.* = none;

                if (lost == null) lost = other;
            }
        }

        const mine = s.side(device).getPtr(a);

        if (mine[slot ^ 1].eql(b)) mine[slot ^ 1] = mine[slot];

        mine[slot] = b;

        return lost;
    }

    pub fn resetGroup(s: *Set, device: Device, group: Group) void {
        for (std.enums.values(Action)) |a| {
            if (a.group() == group) s.side(device).set(a, defaults.get(device, a));
        }
    }

    pub fn holds(s: *const Set, device: Device, a: Action, b: Bind) bool {
        const long_kind = a.info().long;

        if (long_kind == .never) return false;

        return (long_kind == .on_pad and device == .pad) or s.tapPartner(device, a, b);
    }

    fn tapPartner(s: *const Set, device: Device, a: Action, b: Bind) bool {
        for (std.enums.values(Action)) |other| {
            if (other != a and together(a, other) and other.info().long == .never and s.has(device, other, b)) return true;
        }

        return false;
    }

    pub fn holdPartner(s: *const Set, device: Device, a: Action, b: Bind) ?Action {
        if (a.info().long != .never) return null;

        for (long_actions) |other| {
            if (together(a, other) and s.has(device, other, b)) return other;
        }

        return null;
    }

    pub fn wheelWeapons(s: *Set, weapons: bool) void {
        const moves = [_]struct { Action, Bind, Action }{
            .{ .foot_forward, wheel_up, .foot_prev },
            .{ .foot_jump, wheel_down, .foot_next },
        };

        for (moves) |m| {
            const from = if (weapons) m[0] else m[2];
            const to = if (weapons) m[2] else m[0];
            const give = s.keys.getPtr(from);
            const take = s.keys.getPtr(to);
            const free: usize = if (!take[0].bound() and weapons) 0 else if (!take[1].bound()) 1 else continue;

            for (give) |*b| {
                if (!b.eql(m[1])) continue;

                b.* = none;
                take[free] = m[1];

                break;
            }
        }
    }
};

pub const long_actions = [_]Action{ .foot_interact, .vehicle_reset, .car_reset, .bike_reset };

pub const Timer = struct {
    held: f32 = 0,
    live: bool = false,
    used: bool = false,

    pub const Result = enum { none, tap, long };

    pub fn step(t: *Timer, pressed: bool, down: bool, after: f32, dt: f32) Result {
        if (pressed) t.* = .{ .live = true };

        if (!t.live) return .none;

        if (!down) {
            const used = t.used;

            t.* = .{};

            return if (used) .none else .tap;
        }

        t.held += dt;

        if (t.used or t.held < after) return .none;

        t.used = true;

        return .long;
    }
};

pub const Wheel = struct {
    turned: f32 = 0,
    notches: u8 = 0,
    left: f32 = 0,

    pub const latch: f32 = 0.06;
    pub const most = 5;

    pub fn step(w: *Wheel, move: f32, dt: f32) void {
        w.left = @max(0, w.left - dt);
        w.notches = 0;

        if (move <= 0) return;

        w.turned += move;

        const whole = @floor(w.turned + 0.001);

        w.turned = @max(0, w.turned - whole);
        w.notches = @intFromFloat(@min(most, whole));

        if (w.notches > 0) w.left = latch;
    }
};

pub fn write(b: Bind, buf: []u8) []const u8 {
    return switch (b.kind) {
        .none => "-",
        .key => std.fmt.bufPrint(buf, "key{d}", .{b.code}) catch "-",
        .mouse => std.fmt.bufPrint(buf, "mouse{d}", .{b.code}) catch "-",
        .wheel => if (b.code == 0) "wheelup" else "wheeldown",
        .pad => std.fmt.bufPrint(buf, "pad{d}", .{b.code}) catch "-",
    };
}

pub fn read(text: []const u8) ?Bind {
    if (std.mem.eql(u8, text, "-")) return none;
    if (std.mem.eql(u8, text, "wheelup")) return wheel_up;
    if (std.mem.eql(u8, text, "wheeldown")) return wheel_down;

    for ([_]Kind{ .key, .mouse, .pad }) |kind| {
        const word = @tagName(kind);

        if (!std.mem.startsWith(u8, text, word)) continue;

        const number = std.fmt.parseInt(u16, text[word.len..], 10) catch return null;
        const most: u16 = switch (kind) {
            .key => 400,
            .mouse => 6,
            else => 17,
        };

        return if (number > most) null else .{ .kind = kind, .code = number };
    }

    return null;
}

pub const prefix = [2][]const u8{ "bind.", "padbind." };

pub fn load(s: *Set, line: []const u8, value: []const u8) void {
    for (prefix, [_]Device{ .keys, .pad }) |lead, device| {
        if (!std.mem.startsWith(u8, line, lead)) continue;

        const a = std.meta.stringToEnum(Action, line[lead.len..]) orelse return;
        var parts = std.mem.splitScalar(u8, value, ',');

        for (s.side(device).getPtr(a)) |*slot| {
            const b = read(std.mem.trim(u8, parts.next() orelse "-", " ")) orelse continue;

            if (b.bound() and (b.kind == .pad) != (device == .pad)) continue;

            slot.* = b;
        }

        return;
    }
}

pub fn save(s: *const Set, buf: []u8) error{NoSpaceLeft}![]const u8 {
    var len: usize = 0;

    for (prefix, [_]Device{ .keys, .pad }) |lead, device| {
        for (std.enums.values(Action)) |a| {
            const slots = s.get(device, a);
            const usual = Set.defaults.get(device, a);

            if (slots[0].eql(usual[0]) and slots[1].eql(usual[1])) continue;

            var left: [16]u8 = undefined;
            var right: [16]u8 = undefined;
            const line = try std.fmt.bufPrint(buf[len..], "{s}{s}={s},{s}\n", .{ lead, @tagName(a), write(slots[0], &left), write(slots[1], &right) });

            len += line.len;
        }
    }

    return buf[0..len];
}

const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

pub fn name(b: Bind) [:0]const u8 {
    return switch (b.kind) {
        .none => "-",
        .wheel => if (b.code == 0) "Wheel up" else "Wheel down",
        .mouse => switch (b.code) {
            0 => "LMB",
            1 => "RMB",
            2 => "MMB",
            3 => "Mouse 4",
            4 => "Mouse 5",
            5 => "Mouse 6",
            else => "Mouse 7",
        },
        .pad => switch (b.code) {
            code.dpad_up => "Up",
            code.dpad_right => "Right",
            code.dpad_down => "Down",
            code.dpad_left => "Left",
            code.y => "Y",
            code.b => "B",
            code.a => "A",
            code.x => "X",
            code.lb => "LB",
            code.lt => "LT",
            code.rb => "RB",
            code.rt => "RT",
            code.back => "Back",
            code.guide => "Guide",
            code.start => "Start",
            code.l3 => "L3",
            code.r3 => "R3",
            else => "Button",
        },
        .key => keyName(b.code),
    };
}

fn keyName(k: u16) [:0]const u8 {
    const singles = comptime singles: {
        var out: [letters.len][:0]const u8 = undefined;

        for (&out, letters) |*o, ch| o.* = &[_:0]u8{ch};

        break :singles out;
    };

    for (letters, singles) |ch, str| {
        if (ch == k) return str;
    }

    const functions = [_][:0]const u8{ "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12" };
    const numbers = [_][:0]const u8{ "Num 0", "Num 1", "Num 2", "Num 3", "Num 4", "Num 5", "Num 6", "Num 7", "Num 8", "Num 9", "Num .", "Num /", "Num *", "Num -", "Num +", "Num Enter", "Num =" };

    if (k >= 290 and k < 290 + functions.len) return functions[k - 290];
    if (k >= 320 and k < 320 + numbers.len) return numbers[k - 320];

    return switch (k) {
        32 => "Space",
        39 => "'",
        44 => ",",
        45 => "-",
        46 => ".",
        47 => "/",
        59 => ";",
        61 => "=",
        91 => "[",
        92 => "\\",
        93 => "]",
        96 => "`",
        257 => "Enter",
        258 => "Tab",
        259 => "Backspace",
        260 => "Insert",
        261 => "Delete",
        262 => "Right",
        263 => "Left",
        264 => "Down",
        265 => "Up",
        266 => "Page up",
        267 => "Page down",
        268 => "Home",
        269 => "End",
        280 => "Caps",
        281 => "Scroll lock",
        282 => "Num lock",
        283 => "Print",
        284 => "Pause",
        340 => "Shift",
        341 => "Ctrl",
        342 => "Alt",
        343 => "Super",
        344 => "R Shift",
        345 => "R Ctrl",
        346 => "R Alt",
        347 => "R Super",
        348 => "Menu",
        else => "Key",
    };
}

pub fn twins(a: Bind, b: Bind) bool {
    if (a.kind != .key or b.kind != .key) return false;

    const low = @min(a.code, b.code);

    return low >= 340 and low <= 343 and @max(a.code, b.code) == low + 4;
}

pub fn join(binds: []const Bind, between: []const u8, buf: []u8) [:0]const u8 {
    var bound: usize = 0;
    var dpad = true;
    var single = binds.len > 2;
    var digits = binds.len > 2;
    var arrows = binds.len == 4;

    for (binds, 0..) |b, i| {
        if (!b.bound()) continue;

        bound += 1;
        dpad = dpad and b.kind == .pad and b.code >= code.dpad_up and b.code <= code.dpad_left;
        single = single and b.kind == .key and b.code >= 'A' and b.code <= 'Z';
        digits = digits and b.kind == .key and b.code >= '0' and b.code <= '9' and b.code == binds[0].code + i;
        arrows = arrows and b.kind == .key and b.code >= code.right and b.code <= code.up;
    }

    if (bound == 0) return "";
    if (dpad and bound > 1) return "D-pad";
    if (bound == binds.len and digits) return std.fmt.bufPrintSentinel(buf, "{s}-{s}", .{ name(binds[0]), name(binds[binds.len - 1]) }, 0) catch "";
    if (bound == binds.len and arrows) return "Arrows";

    const wheels = bound == 2 and binds.len == 2 and binds[0].isWheel() and binds[1].isWheel();

    if (wheels) return "Wheel";

    const gap = if (bound == binds.len and single) "" else between;
    var len: usize = 0;

    for (binds) |b| {
        if (!b.bound()) continue;

        const part = std.fmt.bufPrint(buf[len .. buf.len - 1], "{s}{s}", .{ if (len == 0) "" else gap, name(b) }) catch break;

        len += part.len;
    }

    buf[len] = 0;

    return buf[0..len :0];
}

const testing = std.testing;

test "defaults never clash inside a group" {
    const s = Set.defaults;

    for (std.enums.values(Action)) |a| {
        for (std.enums.values(Action)) |b| {
            if (a == b or shareable(a, b)) continue;

            for ([_]Device{ .keys, .pad }) |device| {
                for (s.get(device, a)) |bind| {
                    if (!bind.bound()) continue;

                    try testing.expect(!s.has(device, b, bind));
                }
            }
        }
    }
}

test "every long action is listed" {
    var count: usize = 0;

    for (std.enums.values(Action)) |a| {
        if (a.info().long != .never) count += 1;
    }

    try testing.expectEqual(long_actions.len, count);
}

test "a taken key leaves the other action and says which" {
    var s = Set.defaults;

    try testing.expectEqual(@as(?Action, .foot_camera), s.assign(.keys, .foot_crouch, 1, key('V')));
    try testing.expect(!s.get(.keys, .foot_camera)[0].bound());
    try testing.expect(s.has(.keys, .foot_crouch, ctrl) and s.has(.keys, .foot_crouch, key('V')));
    try testing.expect(s.has(.keys, .court_camera, key('V')));
}

test "a key moves between the two slots of one action" {
    var s = Set.defaults;

    try testing.expectEqual(@as(?Action, null), s.assign(.keys, .foot_forward, 1, key('W')));
    try testing.expect(s.get(.keys, .foot_forward)[0].eql(wheel_up));
    try testing.expect(s.get(.keys, .foot_forward)[1].eql(key('W')));
}

test "scope zoom keeps the wheel beside movement" {
    var s = Set.defaults;

    try testing.expectEqual(@as(?Action, null), s.assign(.keys, .scope_in, 1, key('W')));
    try testing.expectEqual(@as(?Action, .foot_jump), s.assign(.keys, .foot_next, 0, wheel_down));
    try testing.expect(s.has(.keys, .scope_out, wheel_down));
}

test "tap and hold split only where a button is shared" {
    var s = Set.defaults;
    const x = button(code.x);

    try testing.expect(s.holds(.pad, .foot_interact, x));
    try testing.expectEqual(@as(?Action, .foot_interact), s.holdPartner(.pad, .foot_reload, x));
    try testing.expect(!s.holds(.keys, .foot_interact, key('E')));

    _ = s.assign(.pad, .foot_reload, 0, button(code.dpad_up));

    try testing.expect(!s.holds(.pad, .foot_interact, x));
    try testing.expect(s.holds(.pad, .car_reset, button(code.y)));
    try testing.expect(!s.holds(.keys, .car_reset, key('R')));
}

test "a held action never shares with a long press" {
    var s = Set.defaults;

    try testing.expectEqual(@as(?Action, .foot_reload), s.assign(.pad, .foot_jump, 1, button(code.x)));
    try testing.expect(!s.has(.pad, .foot_interact, button(code.x)));
}

test "timer gives a tap on release and a long press once" {
    var t: Timer = .{};

    try testing.expectEqual(Timer.Result.none, t.step(false, true, 0.3, 0.1));
    try testing.expectEqual(Timer.Result.none, t.step(true, true, 0.3, 0.1));
    try testing.expectEqual(Timer.Result.tap, t.step(false, false, 0.3, 0.1));
    try testing.expectEqual(Timer.Result.none, t.step(true, true, 0.25, 0.1));
    try testing.expectEqual(Timer.Result.none, t.step(false, true, 0.25, 0.1));
    try testing.expectEqual(Timer.Result.long, t.step(false, true, 0.25, 0.1));
    try testing.expectEqual(Timer.Result.none, t.step(false, true, 0.25, 0.1));
    try testing.expectEqual(Timer.Result.none, t.step(false, false, 0.25, 0.1));
}

test "wheel counts whole notches and stays down for one tick" {
    var w: Wheel = .{};

    w.step(0.5, 0.004);
    try testing.expectEqual(@as(u8, 0), w.notches);
    w.step(0.5, 0.004);
    try testing.expectEqual(@as(u8, 1), w.notches);

    var shown: f32 = 0;

    while (w.left > 0) : (shown += 0.004) w.step(0, 0.004);

    try testing.expect(shown >= 1.0 / 60.0 and shown < 0.08);
    w.step(9, 0.004);
    try testing.expectEqual(@as(u8, Wheel.most), w.notches);
}

test "saved binds come back and unknown lines are skipped" {
    var s = Set.defaults;

    _ = s.assign(.keys, .foot_crouch, 1, key('V'));
    _ = s.assign(.keys, .foot_grenade, 0, .{ .kind = .mouse, .code = 3 });
    _ = s.assign(.pad, .foot_jump, 1, button(code.lb));
    s.clear(.keys, .map, 0);

    var buf: [4096]u8 = undefined;
    const text = try save(&s, &buf);
    var back = Set.defaults;
    var lines = std.mem.splitScalar(u8, text, '\n');

    while (lines.next()) |line| {
        const eq = std.mem.indexOfScalar(u8, line, '=') orelse continue;

        load(&back, line[0..eq], line[eq + 1 ..]);
    }

    try testing.expectEqualDeep(s, back);

    load(&back, "bind.foot_teleport", "key70,-");
    load(&back, "bind.foot_jump", "key99999,banana");
    load(&back, "bind.foot_aim", "pad3");
    try testing.expectEqualDeep(s.get(.keys, .foot_jump), back.get(.keys, .foot_jump));
    try testing.expect(back.get(.keys, .foot_aim)[0].eql(rmb));
}

test "turning parkour off gives the wheel to the weapons and back" {
    var s = Set.defaults;

    s.wheelWeapons(true);
    try testing.expect(s.get(.keys, .foot_prev)[0].eql(wheel_up));
    try testing.expect(s.get(.keys, .foot_next)[0].eql(wheel_down));
    try testing.expect(!s.has(.keys, .foot_jump, wheel_down));
    s.wheelWeapons(false);
    try testing.expectEqualDeep(Set.defaults, s);
}

test "labels collapse only when the keys match" {
    var buf: [64]u8 = undefined;

    try testing.expectEqualStrings("WASD", join(&.{ key('W'), key('A'), key('S'), key('D') }, " ", &buf));
    try testing.expectEqualStrings("Arrows", join(&.{ key(code.up), key(code.left), key(code.down), key(code.right) }, " ", &buf));
    try testing.expectEqualStrings("W A Alt D", join(&.{ key('W'), key('A'), key(code.left_alt), key('D') }, " ", &buf));
    try testing.expectEqualStrings("1-4", join(&.{ key('1'), key('2'), key('3'), key('4') }, " ", &buf));
    try testing.expectEqualStrings("D-pad", join(&.{ button(code.dpad_left), button(code.dpad_right) }, " / ", &buf));
    try testing.expectEqualStrings("A / D", join(&.{ key('A'), key('D') }, " / ", &buf));
    try testing.expectEqualStrings("Wheel", join(&.{ wheel_up, wheel_down }, " / ", &buf));
    try testing.expectEqualStrings("", join(&.{ none, none }, " / ", &buf));
}
