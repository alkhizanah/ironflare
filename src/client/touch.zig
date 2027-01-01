const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ui = @import("ui.zig");
const art = @import("touchart.zig");
const settings = @import("settings.zig");
const assets = @import("assets.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const battle = @import("battle.zig");
const battlescope = @import("battlescope.zig");
const battlehud = @import("battlehud.zig");
const arms = @import("arms.zig");
const dronemode = @import("dronemode.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const net = @import("net.zig");
const brawl = @import("brawl.zig");
const brawlview = @import("brawlview.zig");
const slotzones = @import("slotzones.zig");
const sniper = @import("sniper.zig");
const parry = @import("parry.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const dronecfg = @import("dronecfg.zig");

const Controls = game_mod.Controls;

pub var pack_press: f32 = 0;

pub const Button = enum { fire, fire2, aim, jump, boost, reload, swap, grenade, use, pause, gas, brake, horn, camera, flip, seat, kick, grab, right, block, target, spin, steer_l, steer_r, jet_descend, jet_ascend, parry, drive, smash, drop, clear, dash };

const buttons = std.enums.values(Button);

pub const slots = game_mod.knife_slot + 1;

pub const Mode = enum { foot, car, race, ride, jet };

const State = struct {
    mode: Mode = .foot,
    usable: bool = false,
    bike: bool = false,
    gun: bool = false,
    pickup: bool = false,
    empty: bool = false,
    blade: bool = false,
    auto: bool = false,
    aims: bool = true,
    guards: bool = false,
    race_aim: bool = false,
    aim_stick: bool = false,
    reloads: bool = true,
    scope: bool = false,
    dead: bool = false,
    jetpack: bool = false,
    low: bool = false,
    nades: bool = true,
    parries: bool = false,
    surge: bool = false,
    perfect: bool = false,
    slot: u8 = 0,
    weapons: u8 = 1,
    drone: bool = false,
    court: bool = false,
    sword: bool = false,
    rivals: bool = false,
    sortie: bool = false,

    fn flying(s: State) bool {
        return s.mode == .jet;
    }

    fn armed(s: State) bool {
        return (s.mode == .foot and !s.court and !s.sword) or (s.mode == .ride and !arms.riding());
    }

    fn toggles(s: State) bool {
        return s.armed() or (s.mode == .race and !s.bike);
    }

    fn pads(s: State) bool {
        return s.mode == .race and !settings.race_stick and !s.aim_stick;
    }
};

var state: State = .{};

pub var shown = false;

const Role = union(enum) {
    move,
    look,
    turn,
    board,
    slot: u8,
    pack,
    gun: slotzones.Hit,
    button: Button,
    spent,
};

const Finger = struct {
    id: i32,
    role: Role,
    last: rl.Vector2,
    start: rl.Vector2,
    sliding: bool = false,
    seen: bool = true,
};

pub const Circle = struct {
    x: f32,
    y: f32,
    r: f32,
    alpha: f32 = 1,
};

const Anchor = enum { right, left, top };

const Spot = struct {
    x: f32,
    y: f32,
    d: f32,
    anchor: Anchor = .right,
};

pub const Layout = struct {
    unit: f32,
    buttons: [buttons.len]?Circle,
    stick: Circle,
    bar: ?rl.Rectangle,
    pack: ?rl.Rectangle = null,
    armed: bool,
    dock: f32,
    slot_gap: f32 = 0,
    slot_ids: [slots]u8 = undefined,
    slot_count: usize = 0,
    stick_on: bool = true,
    base: f32 = 0,
    knob: f32 = 0,

    pub fn slot(l: Layout, index: usize) rl.Rectangle {
        const bar = l.bar orelse return .{ .x = 0, .y = 0, .width = 0, .height = 0 };
        const step = (bar.width + l.slot_gap) / @as(f32, @floatFromInt(l.slot_count));

        return .{ .x = bar.x + step * @as(f32, @floatFromInt(index)), .y = bar.y, .width = step - l.slot_gap, .height = bar.height };
    }
};

pub const Result = struct {
    controls: Controls = .{},
    look_x: f32 = 0,
    look_y: f32 = 0,
    pause: bool = false,
    loadout: bool = false,
};

var forced: ?bool = null;

pub fn active() bool {
    if (assets.mobile) return true;

    if (forced == null) forced = std.c.getenv("DF_TOUCH") != null;

    return forced.?;
}

pub fn context(g: *const game_mod.Game, usable: bool) void {
    state = .{ .usable = usable, .scope = battlescope.available(g) };

    if (g.racing) {
        state.mode = .race;
        state.bike = g.vehicles[shared.race.player_slot].twoWheeled();
        const rider = brawl.fighter(shared.race.player_slot);
        state.gun = state.bike and rider.tool.gun();
        state.race_aim = !state.bike and (brawl.lean_latch.on or rider.leaning());

        const car = g.vehicles[shared.race.player_slot];

        state.surge = car.nitro >= shared.rush.shock_need and car.rush.tier == .off;
        state.perfect = car.rush.perfectReady(car.nitro);
    } else if (dronemode.active) {
        state.mode = .jet;
        state.drone = true;
        state.usable = false;
        state.aims = true;
    } else if (@import("jetmode.zig").active) {
        state.mode = .jet;
        state.sortie = true;
        state.usable = true;
        state.aims = true;
    } else if (air.current() != null) {
        state.mode = .jet;
    } else if (arms.riding()) {
        state.mode = .ride;
    } else if (driving.current(g)) |car| {
        state.mode = if (driving.driver()) .car else .ride;
        if (battle.active()) {
            state.surge = car.nitro >= shared.rush.shock_need and car.rush.tier == .off;
            state.perfect = car.rush.perfectReady(car.nitro);
        }
    } else if (swordmode.active()) {
        state.sword = true;
        state.rivals = swordmode.brawl;
        state.usable = false;
    } else if (tennis.active()) {
        state.court = true;
        state.usable = false;
    } else {
        state.pickup = g.dead <= 0 and (g.near_drop != null or (battle.playing(g) and battle.state.near != null));
    }

    const held = g.arsenal.current();
    const spec = held.spec();

    state.empty = spec.mag > 0 and held.mag == 0;
    state.blade = shared.weapons.isMelee(spec);

    if (state.armed()) {
        state.weapons = 1;

        if (game_mod.lockedWeapon() == null) {
            state.weapons = @as(u8, 1) << game_mod.knife_slot;

            for (g.arsenal.slots, 0..) |weapon, index| {
                if (weapon != null) state.weapons |= @as(u8, 1) << @intCast(index);
            }
        }
        state.aims = !shared.weapons.isMelee(spec);
        state.guards = shared.weapons.isMelee(spec);
        state.reloads = spec.mag > 0;
        state.nades = g.arsenal.grenades > 0;
    }

    state.dead = g.dead > 0;
    state.parries = parry.allowed(g);
    state.jetpack = g.player.jetpack;
    state.low = g.player.low;

    state.auto = state.mode == .race or (settings.touch_auto_gas and state.mode == .car);
    state.slot = g.arsenal.active;
}

pub fn sniperGun(g: *const game_mod.Game, on_foot: bool) sniper.Gun {
    const held = g.arsenal.current();
    const spec = held.spec();

    return .{
        .equipped = on_foot and spec.class == .sniper,
        .blocked = g.dead > 0 or net.over() or g.arsenal.reloading > 0 or (spec.mag > 0 and held.mag == 0),
        .key = @as(u16, g.arsenal.active) << 8 | held.weapon,
        .wait = @max(g.arsenal.cooldown, g.arsenal.switching),
    };
}

const AndroidActivity = extern struct {
    callbacks: ?*anyopaque,
    vm: *const *const [8]?*const anyopaque,
    env: ?*anyopaque,
    clazz: ?*anyopaque,
};

const AndroidApp = extern struct {
    user_data: ?*anyopaque,
    on_app_cmd: ?*anyopaque,
    on_input_event: ?*anyopaque,
    activity: ?*AndroidActivity,
    config: ?*anyopaque,
};

extern fn GetAndroidApp() ?*anyopaque;
extern fn AConfiguration_getDensity(config: ?*anyopaque) i32;

const Env = *const *const [240]?*const anyopaque;

fn jni(env: Env, index: usize, comptime T: type) T {
    return @ptrCast(@alignCast(env.*[index].?));
}

fn displayDpi(activity: *AndroidActivity) f32 {
    const Attach = *const fn (*const anyopaque, *?*anyopaque, ?*anyopaque) callconv(.c) c_int;
    const Detach = *const fn (*const anyopaque) callconv(.c) c_int;
    const GetClass = *const fn (*const anyopaque, ?*anyopaque) callconv(.c) ?*anyopaque;
    const GetId = *const fn (*const anyopaque, ?*anyopaque, [*:0]const u8, [*:0]const u8) callconv(.c) ?*anyopaque;
    const Call = *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque, ?*const anyopaque) callconv(.c) ?*anyopaque;
    const GetFloat = *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque) callconv(.c) f32;
    const attach: Attach = @ptrCast(@alignCast(activity.vm.*[4].?));
    const detach: Detach = @ptrCast(@alignCast(activity.vm.*[5].?));
    var raw: ?*anyopaque = null;

    if (attach(@ptrCast(activity.vm), &raw, null) != 0) return 0;

    defer _ = detach(@ptrCast(activity.vm));

    const env: Env = @ptrCast(@alignCast(raw orelse return 0));
    const e: *const anyopaque = @ptrCast(env);
    const getClass = jni(env, 31, GetClass);
    const getMethod = jni(env, 33, GetId);
    const call = jni(env, 36, Call);
    const getField = jni(env, 94, GetId);
    const getFloat = jni(env, 102, GetFloat);
    const own = getClass(e, activity.clazz);
    const resources = call(e, activity.clazz, getMethod(e, own, "getResources", "()Landroid/content/res/Resources;"), null) orelse return 0;
    const kind = getClass(e, resources);
    const metrics = call(e, resources, getMethod(e, kind, "getDisplayMetrics", "()Landroid/util/DisplayMetrics;"), null) orelse return 0;
    const shape = getClass(e, metrics);
    const x = getFloat(e, metrics, getField(e, shape, "xdpi", "F"));
    const y = getFloat(e, metrics, getField(e, shape, "ydpi", "F"));

    return (x + y) / 2;
}

fn androidDpi() f32 {
    const app: *AndroidApp = @ptrCast(@alignCast(GetAndroidApp() orelse return 320));
    const measured = if (app.activity) |activity| displayDpi(activity) else 0;
    const physical = if (measured > 10 and measured < 80) measured * 10 else measured;

    if (physical > 100 and physical < 800) return physical;

    const density = AConfiguration_getDensity(app.config);

    return if (density > 0 and density < 1000) @floatFromInt(density) else 320;
}

fn monitorDpi() f32 {
    const monitor = rl.GetCurrentMonitor();
    const mm = rl.GetMonitorPhysicalHeight(monitor);
    const px = rl.GetMonitorHeight(monitor);

    if (mm <= 0 or px <= 0) return 160;

    return @as(f32, @floatFromInt(px)) / @as(f32, @floatFromInt(mm)) * 25.4;
}

var dpi_cache: f32 = 0;

fn dpi() f32 {
    if (dpi_cache > 0) return dpi_cache;

    dpi_cache = if (assets.mobile) androidDpi() else monitorDpi();
    rl.TraceLog(rl.LOG_INFO, "touch: %.0f dpi", @as(f64, dpi_cache));

    return dpi_cache;
}

const look_per_mm: f32 = 2.0 * std.math.pi / 180.0;
const slide_mm: f32 = 1.5;
const dead_zone: f32 = 0.12;
const full_zone: f32 = 0.85;
const leash: f32 = 1.35;
const race_dead: f32 = 0.06;
const race_full: f32 = 0.5;

pub fn packZone(l: Layout) ?rl.Rectangle {
    if (state.dead) return null;

    const r = if (state.mode == .race) (if (brawlview.gun_on and brawlview.pack_rect.width > 0) brawlview.pack_rect else return null) else (l.pack orelse return null);
    const want = 7 * pxPerMm();
    const grow = @max(0, want - r.width);

    return .{ .x = r.x - grow, .y = r.y - grow, .width = r.width + grow, .height = r.height + grow * 0.5 };
}

pub fn packAt(w: f32, h: f32, p: rl.Vector2) bool {
    const zone = packZone(layout(w, h)) orelse return false;

    return rl.CheckCollisionPointRec(p, zone);
}

const crate_base = rl.Color{ .r = 84, .g = 132, .b = 94, .a = 255 };
const crate_light = rl.Color{ .r = 112, .g = 160, .b = 120, .a = 255 };
const crate_dark = rl.Color{ .r = 62, .g = 104, .b = 74, .a = 255 };

const CrateCache = struct {
    target: ?rl.RenderTexture2D = null,
    width: f32 = 0,
    height: f32 = 0,
    fx: f32 = 0,
    fy: f32 = 0,
};

var crate_cache: CrateCache = .{};

fn drawCrate(tile: rl.Rectangle, settled: bool) void {
    const c = &crate_cache;
    const fx = tile.x - @floor(tile.x);
    const fy = tile.y - @floor(tile.y);
    const same = c.target != null and c.width == tile.width and c.height == tile.height and c.fx == fx and c.fy == fy;

    if (!same and (settled or c.target == null)) {
        if (c.target) |t| rl.UnloadRenderTexture(t);

        const w: c_int = @intFromFloat(@ceil(fx + tile.width) + 1);
        const h: c_int = @intFromFloat(@ceil(fy + tile.height) + 1);
        const t = rl.LoadRenderTexture(w, h);

        rl.SetTextureFilter(t.texture, rl.TEXTURE_FILTER_BILINEAR);
        rl.BeginTextureMode(t);
        rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
        paintCrate(.{ .x = fx, .y = fy, .width = tile.width, .height = tile.height });
        rl.EndTextureMode();
        c.* = .{ .target = t, .width = tile.width, .height = tile.height, .fx = fx, .fy = fy };
    }

    const t = c.target orelse return;
    const tw: f32 = @floatFromInt(t.texture.width);
    const th: f32 = @floatFromInt(t.texture.height);
    const k = tile.width / c.width;
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = tw, .height = -th };
    const dst: rl.Rectangle = .{ .x = tile.x - c.fx * k, .y = tile.y - c.fy * k, .width = tw * k, .height = th * k };

    rl.DrawTexturePro(t.texture, src, dst, .{}, 0, rl.WHITE);
}

fn paintCrate(tile: rl.Rectangle) void {
    const side = @min(tile.width, tile.height) * 0.8;
    const g = side / 24;
    const ox = tile.x + (tile.width - side) / 2;
    const oy = tile.y + (tile.height - side) / 2;
    const body: rl.Rectangle = .{ .x = ox + 2 * g, .y = oy + 4.5 * g, .width = 20 * g, .height = 16 * g };
    const round = 3 * g / (@min(body.width, body.height) / 2);
    const top: i32 = @intFromFloat(@round(body.y));
    const cut_top: i32 = @intFromFloat(@round(oy + 10 * g));
    const cut_low: i32 = @intFromFloat(@round(oy + 17.5 * g));
    const bottom: i32 = @intFromFloat(@round(body.y + body.height));
    const left: i32 = @intFromFloat(@round(body.x));
    const right: i32 = @intFromFloat(@round(body.x + body.width));
    const notch_l: i32 = @intFromFloat(@round(ox + 9 * g));
    const notch_r: i32 = @intFromFloat(@round(ox + 15 * g));

    rl.BeginScissorMode(left, top, notch_l - left, cut_top - top);
    rl.DrawRectangleRounded(body, round, 8, crate_light);
    rl.EndScissorMode();

    rl.BeginScissorMode(notch_r, top, right - notch_r, cut_top - top);
    rl.DrawRectangleRounded(body, round, 8, crate_light);
    rl.EndScissorMode();

    rl.BeginScissorMode(left, @intFromFloat(@round(oy + 6.6 * g)), notch_r - notch_l, cut_top - @as(i32, @intFromFloat(@round(oy + 6.6 * g))));
    rl.DrawRectangleRounded(body, round, 8, crate_light);
    rl.EndScissorMode();

    rl.BeginScissorMode(left, cut_top, right - left, cut_low - cut_top);
    rl.DrawRectangleRounded(body, round, 8, crate_base);
    rl.EndScissorMode();

    rl.BeginScissorMode(left, cut_low, right - left, bottom - cut_low);
    rl.DrawRectangleRounded(body, round, 8, crate_dark);
    rl.EndScissorMode();

    rl.DrawRectangleRec(.{ .x = ox + 6.5 * g, .y = oy + 10.5 * g, .width = 11 * g, .height = 3.3 * g }, kit.cream);
    rl.DrawTriangle(.{ .x = ox + 13.8 * g, .y = oy + 13.8 * g }, .{ .x = ox + 14.2 * g, .y = oy + 18 * g }, .{ .x = ox + 16.6 * g, .y = oy + 18 * g }, kit.cream);
    rl.DrawTriangle(.{ .x = ox + 13.8 * g, .y = oy + 13.8 * g }, .{ .x = ox + 16.6 * g, .y = oy + 18 * g }, .{ .x = ox + 17.5 * g, .y = oy + 13.8 * g }, kit.cream);
}

pub fn drawPack(rect: rl.Rectangle, fade: f32) void {
    if (state.dead) return;

    const grown = 1 - 0.1 * pack_press;
    const box: rl.Rectangle = .{ .x = rect.x + rect.width * (1 - grown) / 2, .y = rect.y + rect.height * (1 - grown) / 2, .width = rect.width * grown, .height = rect.height * grown };
    const round = @min(1, 10 / @max(1, @min(box.width, box.height)));

    rl.DrawRectangleRounded(box, round, 6, ui.fade(if (pack_press > 0.05) kit.raised else kit.navy, (0.38 + 0.3 * pack_press) * fade));
    rl.DrawRectangleRoundedLinesEx(box, round, 6, 1, ui.fade(if (pack_press > 0.05) kit.cream else kit.line, (0.7 + 0.25 * pack_press) * fade));
    drawCrate(box, pack_press < 0.001);
}

pub fn pxPerMm() f32 {
    return dpi() / 25.4;
}

pub fn lookScale() f32 {
    return look_per_mm / pxPerMm();
}

fn tablet(h: f32) f32 {
    return std.math.clamp((h / dpi() * 25.4 - 68) / 80, 0, 1);
}

fn unitFor(w: f32, h: f32) f32 {
    const size = dpi() / 25.4 * (1 + 0.4 * tablet(h)) * settings.touch_size;

    return @min(size, @min(w / 118, h / 62));
}

const btn_gap: f32 = 2;
const btn_d: f32 = 7.5;
const main_d: f32 = 12;
const edge_mm: f32 = 3;
const floor_mm: f32 = 4;
const knob_mm: f32 = 7.5;
const icon_mm: f32 = 4;
const main_radius_mm: f32 = 5.4;
const reach_mm: f32 = 12;
const big_r: f32 = 4.3;
const rack_w: f32 = 33;
const rack_h: f32 = 7.5;
const rack_right: f32 = 28;
const rack_top: f32 = 19;

const left_in: f32 = 17;
const left_up: f32 = 32;
const right_in: f32 = 24;
const right_up: f32 = 29;
const look_low: f32 = 37;
const look_high: f32 = 44;
const look_in: f32 = 56;

pub const Thumb = struct {
    rest_x: f32 = right_in,
    rest_y: f32 = right_up,
    pivot_x: f32 = 0,
    pivot_y: f32 = right_up - 22,
    near: f32 = 22,
    far: f32 = 44,
    reach: f32 = 56,

    pub fn comfort(t: Thumb, x: f32, y: f32) f32 {
        const r = std.math.hypot(x - t.pivot_x, y - t.pivot_y);
        const band = if (r < t.near)
            @max(0.3, 1 - (t.near - r) / 12 * 0.7)
        else if (r <= t.far)
            1
        else if (r <= t.reach)
            1 - (r - t.far) / @max(1, t.reach - t.far) * 0.65
        else
            0;

        return band * edgeEase(x) * edgeEase(y);
    }
};

fn edgeEase(d: f32) f32 {
    const k = std.math.clamp(d / 8, 0, 1);

    return 0.4 + 0.6 * k * k * (3 - 2 * k);
}

pub var thumbs: [2]Thumb = .{ .{ .rest_x = left_in, .rest_y = left_up, .pivot_y = left_up - 22 }, .{} };

pub const Place = enum { foot, ride, jet, car, racecar, racebike, autocar, autoracecar, autobike, drone, court, sword };

pub const Tweak = struct { dx: f32 = 0, dy: f32 = 0, size: f32 = 1, alpha: f32 = 1 };

pub var tweaks: [std.enums.values(Place).len][buttons.len + 1]Tweak = @splat(@splat(.{}));
pub var editing: ?Place = null;
var stick_alpha: f32 = 1;

pub fn preview(place: Place) void {
    editing = place;
    state = .{ .usable = true, .gun = true, .mode = switch (place) {
        .foot, .court, .sword => .foot,
        .ride => .ride,
        .jet, .drone => .jet,
        .car, .autocar => .car,
        else => .race,
    }, .bike = place == .racebike or place == .autobike, .court = place == .court, .sword = place == .sword, .rivals = place == .sword, .auto = place == .autocar or place == .autoracecar or place == .autobike };
}

pub fn stickBase(l: Layout) f32 {
    return l.base;
}

fn tweak(l: *Layout, place: Place) void {
    const mm = pxPerMm();
    const list = &tweaks[@backingInt(place)];

    for (&l.buttons, 0..) |*maybe, i| {
        const c = &(maybe.* orelse continue);
        const t = list[i];

        c.x += t.dx * mm;
        c.y -= t.dy * mm;
        c.r = @round(c.r * t.size);
        c.alpha = t.alpha;
    }

    const t = list[buttons.len];

    l.stick.x += t.dx * mm;
    l.stick.y -= t.dy * mm;
    l.stick.r *= t.size;
    l.base *= t.size;
    l.knob *= t.size;
    stick_alpha = t.alpha;
}

const Box = struct { x0: f32, x1: f32, y0: f32, y1: f32 };

const Hand = struct {
    core: ?Button = null,
    stick: bool = false,
    list: []const Button = &.{},
};

const Plan = struct {
    right: Hand,
    left: Hand = .{ .stick = true },
    race: bool = false,
    aims: bool = false,
};

fn plan(place: Place) Plan {
    return switch (place) {
        .foot => .{ .right = .{ .core = .fire, .list = &.{ .aim, .jet_ascend, .jet_descend, .reload, .grenade, .jump, .use, .parry } }, .left = .{ .stick = true, .list = &.{.fire2} }, .aims = true },
        .ride => .{ .right = .{ .core = .fire, .list = &.{ .aim, .reload, .swap, .grenade, .seat, .use } }, .left = .{ .stick = true, .list = &.{.fire2} }, .aims = true },
        .jet => .{ .right = .{ .core = .fire, .list = &.{ .boost, .aim, .use, .jet_ascend, .jet_descend } }, .left = .{ .stick = true, .list = &.{.spin} }, .aims = true },
        .drone => .{ .right = .{ .stick = true }, .aims = true },
        .court => .{ .right = .{ .core = .smash, .list = &.{ .drive, .clear, .drop, .jump, .dash } }, .aims = true },
        .sword => .{ .right = .{ .core = .fire, .list = &.{ .block, .dash, .jump, .kick, .spin, .target } }, .aims = true },
        .car => .{ .right = .{ .core = .gas, .list = &.{ .brake, .boost, .jump, .horn, .seat, .camera, .flip, .use } } },
        .racecar => .{ .right = .{ .core = .gas, .list = &.{ .brake, .boost, .fire, .aim, .jump, .spin } }, .race = true },
        .racebike => .{ .right = .{ .core = .gas, .list = &.{ .brake, .boost, .right, .kick, .jump, .spin } }, .left = .{ .stick = true, .list = &.{ .fire, .block, .grab, .target } }, .race = true },
        .autocar => .{ .right = .{ .core = .brake, .list = &.{ .boost, .jump, .horn, .seat, .camera, .flip, .use } } },
        .autoracecar => .{ .right = .{ .core = .boost, .list = &.{ .jump, .fire, .aim, .spin } }, .left = .{ .stick = true, .list = &.{.brake} }, .race = true },
        .autobike => .{ .right = .{ .core = .boost, .list = &.{ .jump, .right, .kick, .spin } }, .left = .{ .stick = true, .list = &.{ .fire, .brake, .block, .grab, .target } }, .race = true },
    };
}

const Table = struct {
    spots: [std.enums.values(Place).len][buttons.len]?Spot,
    sortie: [buttons.len]?Spot = @splat(null),
    sticks: [std.enums.values(Place).len]rl.Vector2,
    key: [4]f32,
};

var table_cache: ?Table = null;

pub fn relayout() void {
    table_cache = null;
}

fn seat(into: *[buttons.len]?Spot, b: Button, x: f32, y: f32, d: f32, anchor: Anchor) void {
    into[@backingInt(b)] = .{ .x = x, .y = y, .d = d, .anchor = anchor };
}

const Frame = struct {
    wide: f32,
    high: f32,
    scale: f32,
    keep: []const Box,
};

fn fits(f: Frame, x: f32, y: f32, d: f32, taken: []const [3]f32) bool {
    if (x - d / 2 < edge_mm or y - d / 2 < floor_mm or y + d / 2 > f.high - edge_mm or x + d / 2 > f.wide / 2 - btn_gap) return false;

    for (f.keep) |k| {
        if (x + d / 2 + btn_gap > k.x0 and x - d / 2 - btn_gap < k.x1 and y + d / 2 + btn_gap > k.y0 and y - d / 2 - btn_gap < k.y1) return false;
    }

    for (taken) |t| {
        if (std.math.hypot(x - t[0], y - t[1]) < (d + t[2]) / 2 + btn_gap - 0.01) return false;
    }

    return true;
}

fn hand(into: *[buttons.len]?Spot, thumb: Thumb, f: Frame, h: Hand, anchor: Anchor) rl.Vector2 {
    const core_d: f32 = if (h.stick) 2 * knob_mm else main_d;
    const rx = std.math.clamp(thumb.rest_x / f.scale, edge_mm + core_d / 2, f.wide / 2 - core_d);
    const ry = std.math.clamp(thumb.rest_y / f.scale, floor_mm + core_d / 2, f.high - edge_mm - core_d / 2);
    var taken: [16][3]f32 = undefined;
    var count: usize = 1;

    taken[0] = .{ rx, ry, core_d };

    if (h.core) |b| seat(into, b, rx, ry, core_d, anchor);

    const pitch = btn_d + btn_gap;
    const ring = (if (h.stick) reach_mm else core_d / 2) + btn_gap + btn_d / 2;
    const step = 2 * std.math.asin(@min(1, pitch / 2 / ring));
    const half = step / 2;
    const across = ring * @sin(half);
    const valley = ring * @cos(half) + @sqrt(pitch * pitch - across * across);
    const tangent = std.math.atan2(ry * f.scale - thumb.pivot_y, rx * f.scale - thumb.pivot_x) + std.math.pi / 2.0;
    var spots: [40][3]f32 = undefined;
    var n: usize = 0;

    for (0..3) |level| {
        const radius = switch (level) {
            0 => ring,
            1 => valley,
            else => ring + 2 * (valley - ring),
        };
        const offset: f32 = if (level == 1) 0.5 else 0;
        const around: usize = @intFromFloat(@floor(2 * std.math.pi / step));

        for (0..around) |j| {
            if (n >= spots.len) break;

            const a = tangent + (@as(f32, @floatFromInt(j)) + offset) * step;
            const x = rx + radius * @cos(a);
            const y = ry + radius * @sin(a);

            spots[n] = .{ x, y, thumb.comfort(x * f.scale, y * f.scale) - 0.04 * @as(f32, @floatFromInt(level)) };
            n += 1;
        }
    }

    for (h.list) |b| {
        var best: ?usize = null;

        for (spots[0..n], 0..) |c, i| {
            if (c[2] <= 0.05 or !fits(f, c[0], c[1], btn_d, taken[0..count])) continue;

            if (best == null or c[2] > spots[best.?][2]) best = i;
        }

        const i = best orelse continue;

        seat(into, b, spots[i][0], spots[i][1], btn_d, anchor);
        taken[count] = .{ spots[i][0], spots[i][1], btn_d };
        count += 1;
        spots[i][2] = 0;
    }

    return .{ .x = rx, .y = ry };
}

const pad_d: f32 = 16;
const pad_x: f32 = edge_mm + pad_d / 2;
const pad_y: f32 = floor_mm + pad_d / 2;
const big_d: f32 = 10;
const small_d: f32 = btn_d;

fn padPlan(into: *[buttons.len]?Spot, bike: bool) void {
    into.* = @splat(null);

    const inner = pad_x + big_d / 2 + btn_gap + small_d / 2;
    const row0 = pad_y + pad_d / 2 + btn_gap + big_d / 2;
    const row1 = row0 + big_d / 2 + btn_gap + small_d / 2;
    const row2 = row1 + small_d + btn_gap;

    seat(into, .steer_l, pad_x, pad_y, pad_d, .left);
    seat(into, .steer_r, pad_x, pad_y, pad_d, .right);
    seat(into, .brake, pad_x, row0, big_d, .left);
    seat(into, .boost, pad_x, row0, big_d, .right);

    seat(into, .jump, inner, row0, small_d, .right);

    if (bike) {
        seat(into, .kick, inner, row1, small_d, .right);
        seat(into, .spin, pad_x, row1, small_d, .right);
        seat(into, .fire, pad_x, row2, small_d, .left);
        seat(into, .right, pad_x, row2, small_d, .right);
        seat(into, .target, inner, row0, small_d, .left);
        seat(into, .block, pad_x, row1, small_d, .left);
        seat(into, .grab, inner, row1, small_d, .left);
    } else {
        seat(into, .fire, inner, row1, small_d, .right);
        seat(into, .spin, pad_x, row1, small_d, .right);
        seat(into, .aim, pad_x, row2, small_d, .right);
    }
}

pub var legacy_foot = false;

const foot_main: f32 = 12.2;
const foot_btn: f32 = 8.1;
const foot_base: f32 = 12.3;
const foot_knob: f32 = 3.3;
const foot_gap: f32 = 2.5;
const foot_ring = (foot_main + foot_btn) / 2 + foot_gap;
const foot_column = foot_ring / 2;
const foot_row = foot_ring * @sqrt(@as(f32, 3)) / 2;
const foot_fire_x: f32 = 22.2;
const foot_fire_y: f32 = 23.0;
const foot_stick: [2]f32 = .{ 30.5, 19.1 };
const foot_aux = (foot_base + foot_btn / 2 + foot_gap) / @sqrt(@as(f32, 2));

const FootSpot = struct { b: Button, x: f32, y: f32, d: f32 = foot_btn, anchor: Anchor = .right };

const foot_spots = [_]FootSpot{
    .{ .b = .grenade, .x = foot_fire_x - foot_column, .y = foot_fire_y + foot_row },
    .{ .b = .reload, .x = foot_fire_x + foot_column, .y = foot_fire_y + foot_row },

    .{ .b = .jump, .x = foot_fire_x - foot_ring, .y = foot_fire_y },
    .{ .b = .fire, .x = foot_fire_x, .y = foot_fire_y, .d = foot_main },
    .{ .b = .aim, .x = foot_fire_x + foot_ring, .y = foot_fire_y },

    .{ .b = .jet_ascend, .x = foot_fire_x + foot_column, .y = foot_fire_y - foot_row },
    .{ .b = .jet_descend, .x = foot_fire_x - foot_column, .y = foot_fire_y - foot_row },
    .{ .b = .parry, .x = foot_fire_x + foot_ring + foot_column, .y = foot_fire_y - foot_row },
    .{ .b = .use, .x = foot_fire_x - foot_ring, .y = foot_fire_y + foot_row + foot_btn + foot_gap },

    .{ .b = .fire2, .x = foot_stick[0] + foot_aux, .y = foot_stick[1] + foot_aux, .anchor = .left },
};

fn footPlan(t: *Table, scale: f32, side: [2]f32, below: f32) void {
    const into = &t.spots[@backingInt(Place.foot)];
    const right = [2]f32{ (thumbs[1].rest_x - right_in) / scale, (thumbs[1].rest_y - right_up) / scale };
    const left = [2]f32{ (thumbs[0].rest_x - left_in) / scale, (thumbs[0].rest_y - left_up) / scale };

    into.* = @splat(null);

    for (foot_spots) |s| {
        const shift = if (s.anchor == .left) left else right;
        const inset = if (s.anchor == .left) side[0] else side[1];
        const x = @max(s.d / 2 + 0.5, s.x + shift[0] - inset);
        const y = @max(s.d / 2 + 0.5, s.y + shift[1] - below);

        seat(into, s.b, x, y, s.d, s.anchor);
    }

    t.sticks[@backingInt(Place.foot)] = .{ .x = @max(foot_base / 2, foot_stick[0] + left[0] - side[0]), .y = foot_stick[1] + left[1] - below };
}

const court_main: f32 = 14.4;
const court_btn: f32 = 10.4;
const court_ring = (court_main + court_btn) / 2 + 1.9;
const court_x: f32 = court_ring + court_btn / 2 + 2.4;
const court_y: f32 = 22.6;
const court_column = court_ring / 2;
const court_row = court_ring * @sqrt(@as(f32, 3)) / 2;

const court_spots = [_]FootSpot{
    .{ .b = .smash, .x = court_x, .y = court_y, .d = court_main },
    .{ .b = .drive, .x = court_x + court_ring, .y = court_y, .d = court_btn },
    .{ .b = .clear, .x = court_x + court_column, .y = court_y + court_row, .d = court_btn },
    .{ .b = .drop, .x = court_x - court_column, .y = court_y + court_row, .d = court_btn },
    .{ .b = .jump, .x = court_x - court_ring, .y = court_y, .d = court_btn },
    .{ .b = .dash, .x = court_x + court_column, .y = court_y - court_row, .d = court_btn },
};

const sword_spots = [_]FootSpot{
    .{ .b = .fire, .x = court_x, .y = court_y, .d = court_main },
    .{ .b = .block, .x = court_x + court_ring, .y = court_y, .d = court_btn },
    .{ .b = .kick, .x = court_x + court_column, .y = court_y + court_row, .d = court_btn },
    .{ .b = .target, .x = court_x - court_column, .y = court_y + court_row, .d = court_btn },
    .{ .b = .jump, .x = court_x - court_ring, .y = court_y, .d = court_btn },
    .{ .b = .dash, .x = court_x + court_column, .y = court_y - court_row, .d = court_btn },
    .{ .b = .spin, .x = court_x - court_column, .y = court_y - court_row, .d = court_btn },
};

fn courtPlan(t: *Table, place: Place, scale: f32, side: [2]f32, below: f32) void {
    const into = &t.spots[@backingInt(place)];
    const right = [2]f32{ (thumbs[1].rest_x - right_in) / scale, (thumbs[1].rest_y - right_up) / scale };
    const left = [2]f32{ (thumbs[0].rest_x - left_in) / scale, (thumbs[0].rest_y - left_up) / scale };

    into.* = @splat(null);

    for (if (place == .sword) &sword_spots else &court_spots) |s| seat(into, s.b, @max(s.d / 2 + 0.5, s.x + right[0] - side[1]), @max(s.d / 2 + 0.5, s.y + right[1] - below), s.d, s.anchor);

    t.sticks[@backingInt(place)] = .{ .x = @max(foot_base / 2, foot_stick[0] + left[0] - side[0]), .y = foot_stick[1] + left[1] - below };
}

fn sortiePlan(into: *[buttons.len]?Spot, thumb: Thumb, wide: f32, high: f32, scale: f32) void {
    const x = std.math.clamp(thumb.rest_x / scale, 19, @max(19, wide / 2 - 22));
    const y = std.math.clamp((thumb.rest_y - 3) / scale, 21.5, @max(21.5, high - 17));
    const spots = [_]FootSpot{
        .{ .b = .fire, .x = 0, .y = 0, .d = 12.2 },
        .{ .b = .aim, .x = 14, .y = 0, .d = 10.4 },
        .{ .b = .boost, .x = -4, .y = -12, .d = 10.4 },
        .{ .b = .jet_descend, .x = 9, .y = -12, .d = 10.4 },
        .{ .b = .jet_ascend, .x = -10, .y = 10, .d = 9 },
        .{ .b = .use, .x = 3, .y = 12, .d = 9 },
    };

    for (spots) |s| seat(into, s.b, x + s.x, y + s.y, s.d, .right);
}

const drone_base: f32 = 12.5;
const drone_knob: f32 = 4.6;
const drone_stick: [2]f32 = .{ 21, 19 };

const drone_spots = [_]FootSpot{
    .{ .b = .fire, .x = 21, .y = 40.5, .d = 10.6 },
    .{ .b = .boost, .x = 33.5, .y = 37, .d = 8.4 },
    .{ .b = .aim, .x = 8.6, .y = 37, .d = 8.4 },
    .{ .b = .jet_ascend, .x = 42, .y = 26.5, .d = 8.4 },
    .{ .b = .jet_descend, .x = 42, .y = 15.5, .d = 8.4 },
    .{ .b = .fire2, .x = 21, .y = 40.5, .d = 10.6, .anchor = .left },
};

fn dronePlan(t: *Table, high: f32) void {
    const into = &t.spots[@backingInt(Place.drone)];
    const k = dronecfg.v.stick_size;

    into.* = @splat(null);

    for (drone_spots) |s| {
        const x = drone_stick[0] + (s.x - drone_stick[0]) * k;
        const y = drone_stick[1] + (s.y - drone_stick[1]) * k;

        seat(into, s.b, @max(s.d / 2 + 1, x + (k - 1) * drone_base), std.math.clamp(y, s.d / 2 + 1, high - s.d / 2 - 1), s.d, s.anchor);
    }

    t.sticks[@backingInt(Place.drone)] = .{ .x = drone_stick[0] + (k - 1) * drone_base, .y = drone_stick[1] + (k - 1) * drone_base * 0.6 };
}

fn piloting() bool {
    return current() == .drone;
}

fn footed() bool {
    return current() == .court or current() == .sword or (current() == .foot and !legacy_foot);
}

fn table(w: f32, h: f32, u: f32) *const Table {
    const floor = h - theme.bottomInset();
    const edge = theme.sideInsets();
    const key: [4]f32 = .{ w, h, u, (if (settings.race_stick) @as(f32, 1) else 0) + dronecfg.v.stick_size * 4 };

    if (table_cache) |t| {
        if (std.mem.eql(f32, &t.key, &key)) return &table_cache.?;
    }

    var t: Table = .{ .spots = @splat(@splat(null)), .sticks = @splat(.{}), .key = key };
    const mm = pxPerMm();
    const scale = u / mm;
    const wide = (w - edge[0] - edge[1]) / u;
    const high = floor / u;
    const ceiling = (floor - rack_top * mm - rack_h * u) / u - btn_gap;
    const card = (floor - 23 * mm) / u;
    const hud: Box = .{ .x0 = wide / 2 - 24 * mm / u, .x1 = wide, .y0 = 0, .y1 = 15 * mm / u };
    const rack_box: Box = .{ .x0 = rack_right, .x1 = rack_right + rack_w, .y0 = ceiling, .y1 = high };
    const card_box: Box = .{ .x0 = 0, .x1 = 40 * mm / u, .y0 = card, .y1 = high };
    const pause_box: Box = .{ .x0 = 0, .x1 = 14 * mm / u, .y0 = high - 14 * mm / u, .y1 = high };
    const look_box: Box = .{ .x0 = 0, .x1 = look_in * mm / u, .y0 = look_low * mm / u, .y1 = look_high * mm / u };

    for (std.enums.values(Place)) |place| {
        const p = plan(place);
        const into = &t.spots[@backingInt(place)];
        const right_keep: []const Box = if (p.race) &.{ hud, rack_box } else if (p.aims) &.{ hud, look_box } else &.{hud};
        const left_keep: []const Box = if (p.race) &.{ hud, card_box, pause_box } else &.{ hud, pause_box };

        _ = hand(into, thumbs[1], .{ .wide = wide, .high = high, .scale = scale, .keep = right_keep }, p.right, .right);
        t.sticks[@backingInt(place)] = hand(into, thumbs[0], .{ .wide = wide, .high = high, .scale = scale, .keep = left_keep }, p.left, .left);
    }

    if (!settings.race_stick) {
        padPlan(&t.spots[@backingInt(Place.autoracecar)], false);
        padPlan(&t.spots[@backingInt(Place.autobike)], true);
    }

    dronePlan(&t, high);

    for ([_]Place{ .court, .sword }) |place| courtPlan(&t, place, scale, .{ edge[0] / u, edge[1] / u }, (h - floor) / u);
    sortiePlan(&t.sortie, thumbs[1], wide, high, scale);

    if (!legacy_foot) footPlan(&t, scale, .{ edge[0] / u, edge[1] / u }, (h - floor) / u);

    table_cache = t;

    return &table_cache.?;
}

fn current() Place {
    if (editing) |place| return place;

    return switch (state.mode) {
        .foot => if (state.sword) .sword else if (state.court) .court else .foot,
        .ride => if (arms.sailing()) .jet else .ride,
        .jet => if (state.drone) .drone else .jet,
        .car => if (state.auto) .autocar else .car,
        .race => if (state.bike) (if (state.auto) .autobike else .racebike) else if (state.auto) .autoracecar else .racecar,
    };
}

fn spot(b: Button, w: f32, h: f32, u: f32) ?Spot {
    if (b == .pause) {
        if (plan(current()).race) {
            const v = theme.screenView();
            const half = raceHudTile(v) / 2;

            return .{ .x = (v.left + half) / u, .y = (v.top + half) / u, .d = btn_d, .anchor = .top };
        }

        return .{ .x = 8.5, .y = 8.5, .d = btn_d, .anchor = .top };
    }

    const laid = table(w, h, u);

    return if (state.sortie or (editing == null and arms.sailing())) laid.sortie[@backingInt(b)] else laid.spots[@backingInt(current())][@backingInt(b)];
}

fn carArmed() bool {
    return state.mode == .car and editing == null and arms.live();
}

fn armsOffers(b: Button) ?bool {
    if (editing != null or !arms.live()) return null;

    if (arms.sailing()) return switch (b) {
        .fire, .aim, .boost, .use, .pause, .jet_ascend => true,
        else => false,
    };

    if (carArmed()) return switch (b) {
        .fire, .aim, .horn => true,
        .seat, .flip => false,
        else => null,
    };

    if (!state.flying() or state.drone) return null;

    return switch (b) {
        .grenade, .jump, .spin => true,
        .jet_ascend, .jet_descend => false,
        else => null,
    };
}

fn armsSpot(b: Button) Button {
    if (state.sortie or editing != null or !arms.live()) return b;

    if (arms.sailing()) return b;

    if (arms.riding()) return if (b == .use) .aim else b;

    if (carArmed()) return switch (b) {
        .aim => .jump,
        .fire => .horn,
        .horn => .seat,
        .jump => .flip,
        else => b,
    };

    if (!state.flying() or state.drone) return b;

    return switch (b) {
        .grenade => .jet_descend,
        .jump => .jet_ascend,
        else => b,
    };
}

fn crouches() bool {
    return state.mode == .foot and !state.jetpack and !state.sortie and !state.drone and !state.court and !state.sword;
}

fn offered(b: Button) bool {
    if (state.sortie) return true;

    if (armsOffers(b)) |yes| return yes;

    if (state.sword) return switch (b) {
        .fire, .block, .dash, .jump, .kick, .spin, .pause => true,
        .target => state.rivals,
        else => false,
    };

    if (state.court) return switch (b) {
        .drive, .smash, .drop, .clear, .dash, .jump, .pause => true,
        else => false,
    };

    if (battle.active() and editing == null and !battlehud.shows(b)) return false;

    return switch (b) {
        .use => state.usable,
        .target => state.gun,
        .aim => state.aims or state.guards,
        .reload => state.reloads,
        .grenade => state.nades,
        .parry => (state.mode == .foot and state.parries) or (editing == .foot and parry.listed()),
        .jump => state.mode != .foot or (!state.dead and !state.jetpack) or editing == .foot,
        .drive, .smash, .drop, .clear, .dash => false,
        .spin => !state.flying(),
        .jet_ascend => state.sortie or state.drone or (state.mode == .foot and !state.dead),
        .jet_descend => state.sortie or state.drone or (state.mode == .foot and (!state.dead or editing == .foot)),
        else => true,
    };
}

pub fn layout(w: f32, h: f32) Layout {
    var l = arrange(w, h);

    for (buttons) |b| {
        if (!offered(b) or (arms.riding() and !arms.sailing() and editing == null and b != .fire and b != .use and b != .pause)) l.buttons[@backingInt(b)] = null;
    }

    if (state.scope and editing == null) {
        const r = 4.6 * l.unit;
        const gap = l.base + r + btn_gap * l.unit;
        l.buttons[@backingInt(Button.reload)] = .{
            .x = l.stick.x + gap * 0.72,
            .y = @max(r, l.stick.y - gap * 0.72),
            .r = r,
        };
    }

    return l;
}

fn arrange(w: f32, h: f32) Layout {
    const u = unitFor(w, h);
    const floor = h - theme.bottomInset();
    const edge = theme.sideInsets();
    const rest = table(w, h, u).sticks[@backingInt(current())];
    var l: Layout = .{
        .unit = u,
        .buttons = @splat(null),
        .stick = .{ .x = @round(edge[0] + rest.x * u), .y = @round(floor - rest.y * u), .r = @round(reach_mm * u) },
        .bar = null,
        .armed = state.armed() and !battle.active(),
        .dock = floor - 2.5 * u,
        .stick_on = !state.pads() and (editing != null or !(battle.aboard() or battle.watching())),
        .base = (if (piloting()) drone_base * dronecfg.v.stick_size else if (footed()) foot_base else knob_mm) * u,
        .knob = (if (piloting()) drone_knob * dronecfg.v.stick_size else if (footed()) foot_knob else 2.7) * u,
    };

    for (buttons) |b| {
        const s = spot(armsSpot(b), w, h, u) orelse continue;

        l.buttons[@backingInt(b)] = .{
            .x = if (s.anchor == .right) w - edge[1] - s.x * u else if (s.anchor == .left) edge[0] + s.x * u else s.x * u,
            .y = if (s.anchor == .top) s.y * u else floor - s.y * u,
            .r = @round(s.d * u / 2),
        };
    }

    tweak(&l, current());

    if (state.aim_stick) {
        if (l.buttons[@backingInt(Button.steer_l)]) |steer| {
            l.stick.x = steer.x;
            l.stick.y = steer.y;
            l.base = steer.r;
        }

        l.buttons[@backingInt(Button.steer_l)] = null;
        l.buttons[@backingInt(Button.steer_r)] = null;
    }

    if (!l.armed) return l;

    const bu = u / @max(1, settings.touch_size);
    const top = floor - 10 * bu;
    var half = 20.6 * bu;

    for (l.buttons) |maybe| {
        const c = maybe orelse continue;

        if (c.y + c.r > top - u) half = @min(half, @abs(c.x - w / 2) - c.r - 1.5 * u);
    }

    if (l.stick.y + l.stick.r > top) half = @min(half, w / 2 - l.stick.x - l.stick.r - 1.5 * u);

    for (0..slots) |index| {
        if (state.weapons & (@as(u8, 1) << @intCast(index)) == 0) continue;

        l.slot_ids[l.slot_count] = @intCast(index);
        l.slot_count += 1;
    }

    if (l.slot_count == 0) return l;

    const count: f32 = @floatFromInt(l.slot_count);
    const space = @round(0.65 * bu);
    const inset = @round(btn_gap * bu);
    const tall = @round(@min(6.4 * bu, half * 2 / (count + 1) * 0.9));
    if (tall <= 0) return l;

    const lead = if (battle.active()) 0 else tall + inset;
    const cell = @floor(@min(12 * bu, (half * 2 - lead - space * (count - 1)) / count));
    if (cell <= 0) return l;

    const wide = cell * count + space * (count - 1);
    const left = @round(w / 2 - (wide + lead) / 2);

    l.slot_gap = space;
    l.bar = .{ .x = left + lead, .y = @round(floor - inset - tall), .width = wide, .height = tall };
    l.pack = if (battle.active()) null else .{ .x = left, .y = l.bar.?.y, .width = tall, .height = tall };
    l.dock = l.bar.?.y;

    return l;
}

pub fn besidePause(w: f32, h: f32) rl.Vector2 {
    const u = unitFor(w, h);

    return .{ .x = 15.5 * u, .y = 8.5 * u };
}

pub fn feedLeft(w: f32, h: f32) f32 {
    return 19 * unitFor(w, h);
}

pub fn feedRight(w: f32, h: f32) ?f32 {
    if (state.mode == .foot or state.mode == .ride) return null;

    return w - 18 * unitFor(w, h);
}

fn nearest(l: Layout, p: rl.Vector2) ?Button {
    var best: ?Button = null;
    var edge: f32 = 0;

    for (buttons) |b| {
        const c = l.buttons[@backingInt(b)] orelse continue;
        const slop: f32 = if ((state.sortie or arms.sailing()) and b != .pause) 1.2 else if (b == .pause or c.r > big_r * l.unit) 2.2 else 1.4;
        const distance = std.math.hypot(p.x - c.x, p.y - c.y) - c.r;

        if (distance <= slop * l.unit and (best == null or distance < edge)) {
            best = b;
            edge = distance;
        }
    }

    return best;
}

const fade_tau: f32 = 0.05;

const Look = struct {
    spot: Circle,
    icon: art.Icon,
    word: ?[:0]const u8,
    label: ?[:0]const u8 = null,
    warn: bool,
    on: f32,
    level: f32 = 0,
    pad: bool = false,
    flip: bool = false,
    fn near(a: Look, b: Look) bool {
        return @abs(a.spot.x - b.spot.x) < 0.5 and @abs(a.spot.y - b.spot.y) < 0.5 and @abs(a.spot.r - b.spot.r) < 0.5;
    }

    fn matches(a: Look, b: Look) bool {
        return a.near(b) and a.icon == b.icon and (a.label == null) == (b.label == null) and (a.word == null) == (b.word == null);
    }
};

const Fade = struct {
    front: ?Look = null,
    back: ?Look = null,

    fn presence(look: ?Look) f32 {
        return if (look) |l| l.level else 0;
    }

    fn joined(f: Fade) bool {
        const now = f.front orelse return false;
        const old = f.back orelse return false;

        return now.near(old);
    }

    fn turn(f: *Fade, next: ?Look) void {
        var incoming = next;
        var revived = false;

        if (incoming) |*now| {
            if (f.back) |old| {
                if (old.matches(now.*)) {
                    now.level = old.level;
                    revived = true;
                }
            }
        }

        if (revived or presence(f.front) >= presence(f.back)) f.back = f.front;

        f.front = incoming;
    }

    fn step(f: *Fade, next: ?Look, keep: f32) void {
        const same = if (f.front) |now| next != null and now.matches(next.?) else next == null;

        if (!same) {
            f.turn(next);
        } else if (next) |now| {
            const level = f.front.?.level;

            f.front = now;
            f.front.?.level = level;
        }

        if (f.front) |*now| {
            now.level = 1 - (1 - now.level) * keep;

            if (now.level > 0.995) now.level = 1;
        }

        if (f.back) |*old| {
            old.level *= keep;

            if (old.level < 0.01) f.back = null;
        }
    }
};

pub const Touch = struct {
    fingers: [10]?Finger = @splat(null),
    origin: rl.Vector2 = .{},
    knob: rl.Vector2 = .{},
    thumb: rl.Vector2 = .{},
    turn_origin: rl.Vector2 = .{},
    turn_knob: rl.Vector2 = .{},
    turning: bool = false,
    aiming: bool = false,
    aim_stick: bool = false,
    steering: bool = false,
    moving: bool = false,
    sprinting: bool = false,
    arming: bool = false,
    locked: bool = false,
    press: [buttons.len]f32 = @splat(0),
    fades: [buttons.len]Fade = @splat(.{}),
    guarding: bool = false,

    fn find(t: *Touch, id: i32, p: rl.Vector2, dt: f32) ?*Finger {
        const reach = @max(18, 2500 * dt) * pxPerMm();

        for (&t.fingers) |*f| {
            if (f.*) |*finger| {
                if (finger.id != id) continue;

                if (std.math.hypot(p.x - finger.last.x, p.y - finger.last.y) <= reach) return finger;

                f.* = null;

                return null;
            }
        }

        return null;
    }

    fn add(t: *Touch, finger: Finger) void {
        for (&t.fingers) |*f| {
            if (f.* == null) {
                f.* = finger;

                return;
            }
        }
    }

    fn roleAt(l: Layout, p: rl.Vector2, w: f32, h: f32) Role {
        if (net.board_open) {
            const inside = if (net.board_dialog) |r| rl.CheckCollisionPointRec(p, r) else false;

            return if (inside) .spent else .board;
        }

        if (net.board_rect) |r| {
            if (rl.CheckCollisionPointRec(p, r)) return .board;
        }

        if (packZone(l)) |zone| {
            if (rl.CheckCollisionPointRec(p, zone)) return .pack;
        }

        if (nearest(l, p)) |b| return .{ .button = b };

        if (state.aim_stick and p.x < w * 0.45 and p.y > h * 0.52) return .move;

        if (state.pads() and p.y > h * 0.45 and (p.x < w * 0.3 or p.x > w * 0.7)) return .{ .button = if (p.x < w / 2) .steer_l else .steer_r };

        if (state.mode == .race) {
            if (brawlview.gun_on) {
                const part = slotzones.hit(brawlview.gun_zones, p.x, p.y, brawlview.gun_chevrons);

                if (part != .none) return .{ .gun = part };
            }

            for (brawlview.cells[0..brawlview.cell_count], 0..) |r, i| {
                if (rl.CheckCollisionPointRec(p, r)) return .{ .slot = @intCast(i) };
            }
        }

        if (l.bar) |bar| {
            if (p.x >= bar.x and p.x < bar.x + bar.width and p.y >= bar.y - l.unit) {
                const stride = l.slot(0).width + l.slot_gap;
                const index: usize = @intFromFloat((p.x - bar.x + l.slot_gap / 2) / stride);

                return .{ .slot = l.slot_ids[@min(index, l.slot_count - 1)] };
            }
        }

        if (state.drone) return if (p.y < h * 0.2) .spent else if (p.x < w * 0.5) .move else .turn;

        if (!state.aim_stick and p.x < w * 0.4 and p.y > h * 0.3) return if (state.pads()) .spent else .move;

        return .look;
    }

    pub fn read(t: *Touch, w: f32, h: f32) Result {
        const emulate = !assets.mobile and rl.GetTouchPointCount() == 0 and rl.IsMouseButtonDown(rl.MOUSE_BUTTON_LEFT);
        const count: usize = if (emulate) 1 else @intCast(rl.GetTouchPointCount());

        const auto_switch = state.mode == .race and !state.bike and !settings.race_stick;
        // Keep interpreting a steering touch the same way until the player lifts it.
        if (!auto_switch) {
            t.aim_stick = false;
        } else if (count == 0 or !t.steering) {
            t.aim_stick = state.race_aim;
        }

        state.aim_stick = t.aim_stick;
        const l = layout(w, h);
        const reach = l.stick.r;
        var out: Result = .{};

        const turned = t.guarding != state.guards;

        t.guarding = state.guards;

        if (!state.toggles() or !state.aims) t.aiming = false;

        for (&t.fingers) |*f| {
            if (f.*) |*finger| {
                finger.seen = false;

                if (finger.role == .button) {
                    const b = finger.role.button;

                    if (l.buttons[@backingInt(b)] == null or (turned and b == .aim)) {
                        finger.role = .spent;
                    }
                }
            }
        }

        for (0..count) |i| {
            const id = if (emulate) 0 else rl.GetTouchPointId(@intCast(i));
            const p = if (emulate) rl.GetMousePosition() else rl.GetTouchPosition(@intCast(i));

            if (t.find(id, p, rl.GetFrameTime())) |finger| {
                const dx = p.x - finger.last.x;
                const dy = p.y - finger.last.y;

                finger.seen = true;
                finger.last = p;

                switch (finger.role) {
                    .move => t.knob = p,
                    .turn => t.turn_knob = p,
                    .board, .slot, .pack, .gun, .spent => {},
                    .look => {
                        out.look_x += dx;
                        out.look_y += dy;
                    },
                    .button => |b| {
                        const onto = if (pedal(b)) nearest(l, p) else null;

                        if (onto) |next| {
                            const c = l.buttons[@backingInt(next)].?;

                            if (next != b and pedal(next) and std.math.hypot(p.x - c.x, p.y - c.y) < c.r) {
                                finger.role = .{ .button = next };
                                finger.start = p;
                                finger.sliding = false;

                                continue;
                            }
                        }

                        if (!steers(b)) continue;

                        const threshold = if (state.race_aim and b == .fire) 0.65 else slide_mm;

                        if (finger.sliding) {
                            out.look_x += dx;
                            out.look_y += dy;
                        } else if (std.math.hypot(p.x - finger.start.x, p.y - finger.start.y) > threshold * pxPerMm()) {
                            finger.sliding = true;
                            out.look_x += if (state.race_aim and b == .fire) dx else p.x - finger.start.x;
                            out.look_y += if (state.race_aim and b == .fire) dy else p.y - finger.start.y;
                        }
                    },
                }

                continue;
            }

            const role = roleAt(l, p, w, h);

            t.add(.{ .id = id, .role = role, .last = p, .start = p });

            switch (role) {
                .move => {
                    t.origin = p;
                    t.knob = p;
                    t.locked = false;
                },
                .turn => {
                    t.turn_origin = settle(p, l, w);
                    t.turn_knob = p;
                },
                .look, .spent => {},
                .board => net.board_open = !net.board_open,
                .slot => |index| out.controls.select = index,
                .pack => {
                    out.loadout = true;
                    pack_press = 1;
                },
                .gun => |part| switch (part) {
                    .open => if (state.bike and !state.gun) {
                        out.controls.select = @backingInt(shared.brawl.Category.guns);
                    } else {
                        out.controls.cycle = 1;
                    },
                    .prev => out.controls.cycle = -1,
                    .next => out.controls.cycle = 1,
                    .none => {},
                },
                .button => |b| switch (b) {
                    .fire, .fire2 => if (state.mode == .race and state.bike) {
                        out.controls.strike[0] = true;
                    } else {
                        out.controls.fire_pressed = true;
                    },
                    .right => out.controls.strike[1] = true,
                    .block => if (!state.sword) {
                        out.controls.block = true;
                    },
                    .target => out.controls.next_target = true,
                    .aim => if (state.mode == .race) {
                        out.controls.aim = true;
                    } else if (state.toggles() and !state.guards) {
                        t.aiming = !t.aiming;
                    },
                    .reload => if (state.scope) battlescope.toggle() else {
                        out.controls.reload = true;
                    },
                    .swap => out.controls.cycle = 1,
                    .grenade => out.controls.grenade = true,
                    .parry => out.controls.parry = true,
                    .use => {
                        out.controls.enter = true;
                        out.controls.interact = true;
                    },
                    .pause => out.pause = true,
                    .camera => out.controls.camera = true,
                    .flip => out.controls.reset = true,
                    .kick => out.controls.kick = true,
                    .spin => if (state.sword) {
                        out.controls.special = true;
                    } else {
                        out.controls.trick = true;
                    },
                    .grab => if (state.gun) {
                        out.controls.shoot_pressed = true;
                    } else {
                        out.controls.grab = true;
                    },
                    .seat => out.controls.seat = 255,
                    .jump => out.controls.jump = true,
                    .jet_descend => if (crouches()) {
                        out.controls.crouch_tap = true;
                    },
                    .boost, .gas, .brake, .horn, .steer_l, .steer_r, .jet_ascend, .drive, .smash, .drop, .clear, .dash => {},
                },
            }
        }

        const fade = rl.GetFrameTime() / 0.14;

        for (&t.press) |*p| p.* = @max(0, p.* - fade);

        pack_press = @max(0, pack_press - fade * 0.8);

        t.moving = false;
        t.steering = false;
        t.turning = false;

        var lean: f32 = 0;

        for (&t.fingers) |*f| {
            const finger = f.* orelse continue;

            if (!finger.seen) {
                if (finger.role == .move and t.arming) t.locked = true;

                f.* = null;

                continue;
            }

            switch (finger.role) {
                .move => {
                    t.moving = true;
                    t.steering = true;
                },
                .turn => t.turning = true,
                .look, .board, .slot, .pack, .gun, .spent => {},
                .button => |b| {
                    t.press[@backingInt(b)] = 1;

                    switch (b) {
                        .fire, .fire2 => if (state.mode == .race and state.bike) {
                            out.controls.strike_down[0] = true;
                        } else {
                            out.controls.fire_down = true;
                        },
                        .right => out.controls.strike_down[1] = true,
                        .grab => if (state.gun) {
                            out.controls.shoot = true;
                        },
                        .jump => if (state.mode != .foot) {
                            out.controls.jump = true;
                        } else {
                            out.controls.grip = true;
                        },
                        .jet_ascend => if (arms.sailing()) {
                            out.controls.turret = true;
                        } else {
                            out.controls.jet_ascend = true;
                        },
                        .jet_descend => out.controls.jet_descend = !crouches(),
                        .boost => out.controls.boost = true,
                        .drive => out.controls.shots[0] = true,
                        .smash => out.controls.shots[1] = true,
                        .drop => out.controls.shots[2] = true,
                        .clear => out.controls.shots[3] = true,
                        .dash => if (state.sword) {
                            out.controls.sprint = true;
                        } else {
                            out.controls.dash = true;
                        },
                        .block => if (state.sword) {
                            out.controls.aim = true;
                        },
                        .kick => if (state.sword) {
                            out.controls.turret = true;
                        },
                        .gas => out.controls.gas = 1,
                        .brake => out.controls.brake_pedal = 1,
                        .horn => if (carArmed()) {
                            out.controls.turret = true;
                        } else {
                            out.controls.horn = true;
                        },
                        .steer_l, .steer_r => {
                            t.steering = true;
                            lean += if (b == .steer_l) -1 else 1;
                        },
                        .aim => if (state.flying() or state.guards or arms.sailing() or carArmed()) {
                            out.controls.aim = true;
                        },
                        else => {},
                    }
                },
            }
        }

        if (state.pads() and lean != 0) {
            out.controls.right = std.math.clamp(lean, -1, 1);
            out.controls.steer_from = .pads;
        }

        if (t.moving) {
            var dx = t.knob.x - t.origin.x;
            var dy = t.knob.y - t.origin.y;
            var len = @sqrt(dx * dx + dy * dy);

            if (len > reach * leash) {
                const pull = (len - reach * leash) / len;

                t.origin.x += dx * pull;
                t.origin.y += dy * pull;
                dx -= dx * pull;
                dy -= dy * pull;
                len = reach * leash;
            }

            const k = if (len > reach) reach / len else 1;
            const tilt = len / reach;
            const strength = std.math.clamp((tilt - dead_zone) / (full_zone - dead_zone), 0, 1);
            const side = if (len > 0) dx / len else 0;
            const ahead = if (len > 0) -dy / len else 0;

            const across = std.math.clamp((@abs(dx) / reach - race_dead) / (race_full - race_dead), 0, 1);

            out.controls.right = if (state.mode == .race) std.math.sign(dx) * across else side * strength;
            out.controls.steer_from = .touch;
            out.controls.forward = if (state.mode == .car or state.mode == .race) 0 else ahead * strength;
            t.arming = state.mode == .foot and !state.court and !state.sword and tilt >= 1.2 and ahead > 0.85;
            t.thumb = .{ .x = t.origin.x + dx * k, .y = t.origin.y + dy * k };
        } else if (t.locked and state.mode == .foot) {
            out.controls.forward = 1;
            out.controls.sprint = true;
            t.arming = false;
            t.origin = .{ .x = l.stick.x, .y = l.stick.y };
            t.knob = .{ .x = l.stick.x, .y = l.stick.y - reach };
            t.thumb = t.knob;
        } else {
            t.locked = false;
            t.arming = false;
            t.origin = .{ .x = l.stick.x, .y = l.stick.y };
            t.knob = t.origin;
            t.thumb = t.origin;
        }

        if (state.drone) t.aimStick(l, &out);

        if (state.auto and out.controls.brake_pedal == 0 and (state.mode == .race or !out.controls.jump)) out.controls.gas = 1;

        if (t.aiming) out.controls.aim = true;

        out.controls.jetpack = out.controls.jet_ascend and !state.jetpack;

        if (state.dead or state.jetpack or state.court or state.sword) {
            t.locked = false;
            t.arming = false;
        }
        t.sprinting = out.controls.sprint and state.mode == .foot and !state.jetpack;

        const keep = @exp(-rl.GetFrameTime() / fade_tau);

        for (buttons, &t.fades) |b, *f| f.step(t.lookOf(l, b), keep);

        return out;
    }

    fn aimStick(t: *Touch, l: Layout, out: *Result) void {
        const gain = dronecfg.v.move_sens;

        out.controls.forward = std.math.clamp(out.controls.forward * gain, -1, 1);
        out.controls.right = std.math.clamp(out.controls.right * gain, -1, 1);
        dronemode.stick = .{ 0, 0 };

        const ahead = t.origin.y - t.knob.y;

        if (t.moving and ahead > l.stick.r * 1.12 and ahead > @abs(t.knob.x - t.origin.x) * 1.6) out.controls.boost = true;

        if (!t.turning) return;

        const reach = l.base;
        const dx = t.turn_knob.x - t.turn_origin.x;
        const dy = t.turn_knob.y - t.turn_origin.y;
        const len = std.math.hypot(dx, dy);

        if (len > reach * 1.35) {
            const pull = 1 - reach * 1.35 / len;

            t.turn_origin.x += dx * pull;
            t.turn_origin.y += dy * pull;
        }

        const tilt = std.math.clamp((len / reach - 0.07) / 0.93, 0, 1);

        if (tilt <= 0) return;

        const strength = tilt * (0.4 + 0.6 * tilt * tilt);

        dronemode.stick = .{ dx / len * strength, dy / len * strength };
    }

    fn twin(t: *const Touch, l: Layout, w: f32) void {
        const edge = theme.sideInsets();
        const rest: rl.Vector2 = .{ .x = w - edge[1] - (l.stick.x - edge[0]), .y = l.stick.y };
        const at = if (t.turning) t.turn_origin else rest;

        gimbal(l, if (t.moving) t.origin else .{ .x = l.stick.x, .y = l.stick.y }, if (t.moving) t.thumb else .{ .x = l.stick.x, .y = l.stick.y }, t.moving);
        gimbal(l, at, if (t.turning) t.turn_knob else at, t.turning);
    }

    fn lookOf(t: *const Touch, l: Layout, b: Button) ?Look {
        const c = l.buttons[@backingInt(b)] orelse return null;

        return .{
            .spot = c,
            .icon = glyphFor(b),
            .word = wordFor(b),
            .label = labelFor(b),
            .warn = b == .reload and state.empty and state.armed(),
            .pad = b == .steer_l or b == .steer_r,
            .flip = b == .steer_l,
            .on = if ((b == .aim and t.aiming) or (b == .reload and state.scope and battlescope.active()) or (b == .jet_descend and state.low and crouches())) 1 else t.press[@backingInt(b)],
        };
    }

    fn fadeOf(t: *const Touch, l: Layout, b: Button) Fade {
        if (editing == null) return t.fades[@backingInt(b)];

        var look = t.lookOf(l, b);

        if (look) |*now| now.level = 1;

        return .{ .front = look };
    }

    pub fn draw(t: *const Touch, font: rl.Font, w: f32, h: f32) void {
        const l = layout(w, h);
        const u = l.unit;
        const op = settings.touch_opacity;
        const rest = !t.moving and !t.locked;
        const center = if (rest) rl.Vector2{ .x = l.stick.x, .y = l.stick.y } else t.origin;
        const knob = if (rest) center else t.thumb;

        _ = font;

        art.prepare(u);

        if (state.drone) t.twin(l, w) else if (l.stick_on) joystick(l, center, knob, rest);

        if (t.sprinting or t.arming or t.locked) {
            const above = center.y - l.base - (btn_gap + btn_d / 2) * u;
            const lit: f32 = if (t.arming or t.locked) 1 else 0;

            art.disc(center.x, above, btn_d / 2 * u, 1, mix(ui.fade(shade, 0.5 * op), ui.fade(kit.yellow, 0.9 * @max(op, 0.5)), lit));
            art.icon(.sprint, center.x, above, icon_mm * u, 1, mix(ui.fade(kit.cream, 0.96 * @max(op, 0.5)), ui.fade(shade, 0.95), lit));
        }

        const lobby = @import("raceonline.zig").lobbyUp();

        for (buttons) |b| {
            if (lobby and b != .pause) continue;

            const f = t.fadeOf(l, b);
            const old = f.back orelse continue;

            if (!f.joined()) whole(old, u, t.press[@backingInt(b)]);
        }

        for (buttons) |b| {
            if (lobby and b != .pause) continue;

            const f = t.fadeOf(l, b);
            const now = f.front orelse continue;
            const press = t.press[@backingInt(b)];

            if (f.joined()) swapped(f.back.?, now, u, press) else whole(now, u, press);
        }
    }
};

fn settle(p: rl.Vector2, l: Layout, w: f32) rl.Vector2 {
    const edge = theme.sideInsets();
    const rest: rl.Vector2 = .{ .x = w - edge[1] - (l.stick.x - edge[0]), .y = l.stick.y };

    return if (std.math.hypot(p.x - rest.x, p.y - rest.y) < l.base * 0.55) rest else p;
}

fn gimbal(l: Layout, center: rl.Vector2, knob: rl.Vector2, held: bool) void {
    const op = dronecfg.v.stick_opacity;
    const dx = knob.x - center.x;
    const dy = knob.y - center.y;
    const len = std.math.hypot(dx, dy);
    const k = if (len > 0) @min(len, l.base - l.knob * 0.6) / len else 0;
    const x = center.x + dx * k;
    const y = center.y + dy * k;

    art.disc(center.x, center.y, l.base, 1, ui.fade(shade, (if (held) @as(f32, 0.4) else 0.28) * op));
    art.ring(center.x, center.y, l.base, 0.3 * l.unit, 1, ui.fade(kit.cream, (if (held) @as(f32, 0.7) else 0.45) * op));
    art.disc(x, y, l.knob, 1, ui.fade(kit.cream, (if (held) @as(f32, 0.62) else 0.36) * op));
}

fn joystick(l: Layout, center: rl.Vector2, knob: rl.Vector2, rest: bool) void {
    const u = l.unit;
    const reach = l.stick.r;
    const op = settings.touch_opacity * stick_alpha * (if (l.base > 10 * u) @as(f32, 0.6) else 1);
    const base = l.base;
    const dot = l.knob;
    const dx = knob.x - center.x;
    const dy = knob.y - center.y;
    const len = @sqrt(dx * dx + dy * dy);
    const k = if (len > 0) @min(len / reach, 1) * (base - dot) / len else 0;
    const x = center.x + dx * k;
    const y = center.y + dy * k;

    const base_tint = if (footed()) mix(shade, kit.cream, 0.23) else shade;
    art.disc(center.x, center.y, base, 1, ui.fade(base_tint, (if (rest) @as(f32, 0.5) else 0.56) * op));
    art.ring(center.x, center.y, base, 0.28 * u, 1, ui.fade(kit.cream, (if (rest) @as(f32, 0.32) else 0.5) * op));
    art.disc(x, y, dot, 1, ui.fade(kit.cream, (if (rest) @as(f32, 0.18) else 0.32) * op));
    art.ring(x, y, dot, icon_mm * u / 12, 1, ui.fade(kit.cream, (if (rest) @as(f32, 0.7) else 0.96) * @max(op, 0.5)));
}

fn pedal(b: Button) bool {
    return switch (b) {
        .gas, .brake, .boost => state.mode == .car or state.mode == .race,
        .jump => state.mode == .car or state.mode == .race,
        else => false,
    };
}

fn steers(b: Button) bool {
    return switch (b) {
        .fire, .right, .grab, .aim, .jump, .jet_ascend, .boost, .gas, .brake => true,
        else => false,
    };
}

const shade = kit.navy;

fn mix(a: rl.Color, b: rl.Color, k: f32) rl.Color {
    const Part = struct {
        fn of(x: u8, y: u8, f: f32) u8 {
            const from: f32 = @floatFromInt(x);
            const to: f32 = @floatFromInt(y);

            return @intFromFloat(@round(from + (to - from) * f));
        }
    };

    return .{ .r = Part.of(a.r, b.r, k), .g = Part.of(a.g, b.g, k), .b = Part.of(a.b, b.b, k), .a = Part.of(a.a, b.a, k) };
}

fn sunk(press: f32) f32 {
    return 1 - 0.07 * press;
}

fn swell(level: f32) f32 {
    return 0.9 + 0.1 * level;
}

fn idleOf(look: Look, u: f32) f32 {
    if (look.word != null) return 0.62;

    return if (look.spot.r > big_r * u) 0.66 else 0.6;
}

fn padFace(look: Look, u: f32) void {
    const c = look.spot;
    const op = settings.touch_opacity * c.alpha;
    const lit = look.on;
    const a = look.level;
    const dir: f32 = if (look.flip) -1 else 1;
    const k = 2.2 * u;

    art.disc(c.x, c.y, c.r, 1, mix(ui.fade(shade, 0.16 * op * a), ui.fade(kit.cream, 0.16 * @max(op, 0.5) * a), lit));
    art.ring(c.x, c.y, c.r, 0.22 * u, 1, ui.fade(kit.cream, (0.14 + 0.4 * lit) * @max(op, 0.5) * a));

    for ([_]f32{ -0.9, 0.9 }) |shift| {
        const x = c.x + shift * k * dir;
        const tip = point(x + dir * k, c.y);
        const top = point(x - dir * k * 0.2, c.y - k * 1.2);
        const low = point(x - dir * k * 0.2, c.y + k * 1.2);
        const ink = ui.fade(kit.cream, (0.3 + 0.6 * lit) * @max(op, 0.5) * a);

        rl.DrawLineEx(top, tip, 0.45 * u, ink);
        rl.DrawLineEx(tip, low, 0.45 * u, ink);
    }
}

fn point(x: f32, y: f32) rl.Vector2 {
    return .{ .x = x, .y = y };
}

const surge_time: f32 = 0.18;
const surge_hue = ui.rgba(255, 64, 214, 255);
const perfect_hue = ui.rgba(46, 160, 255, 255);
const glow_steps = 6;

var surge: f32 = 0;
var surge_color: rl.Color = surge_hue;

fn halo(c: Circle, level: f32) void {
    const wanted = state.surge or state.perfect;
    const step = rl.GetFrameTime() / surge_time;

    if (wanted) surge_color = if (state.perfect) perfect_hue else surge_hue;

    surge = std.math.clamp(surge + (if (wanted) step else -step), 0, 1);

    if (surge <= 0.01) return;

    const beat = 0.5 + 0.5 * @sin(@as(f32, @floatCast(rl.GetTime())) * 6.5);
    const a = surge * level * (0.72 + 0.28 * beat);

    art.disc(c.x, c.y, c.r, 1, ui.fade(surge_color, 0.2 * a));

    for (0..glow_steps) |i| {
        const far = @as(f32, @floatFromInt(i)) / glow_steps;

        art.ring(c.x, c.y, c.r * (1.07 + 0.38 * far), c.r * 0.08, 1, ui.fade(surge_color, 0.5 * (1 - far) * (1 - far) * a));
    }

    art.ring(c.x, c.y, c.r * 0.93, c.r * 0.16, 1, ui.fade(surge_color, 0.3 * a));
    art.ring(c.x, c.y, c.r * 1.02, c.r * 0.12, 1, ui.fade(surge_color, a));
    art.ring(c.x, c.y, c.r * 0.985, c.r * 0.04, 1, ui.fade(ui.white, 0.85 * a));
}

fn whole(look: Look, u: f32, press: f32) void {
    if (look.pad) return padFace(look, u);

    const grow = swell(look.level);
    const nitro = (state.mode == .race or (state.mode == .car and battle.active())) and look.icon == .boost and look.word == null;

    plate(look.spot, idleOf(look, u), look.on, sunk(press) * grow, look.level);

    if (nitro) halo(look.spot, look.level);

    face(look, u, look.on, sunk(press), grow, look.level);
}

fn swapped(old: Look, now: Look, u: f32, press: f32) void {
    const total = old.level + now.level;
    const on = (old.on * old.level + now.on * now.level) / @max(total, 0.001);

    plate(now.spot, idleOf(now, u), on, sunk(press), @min(1, total));
    face(old, u, on, sunk(press), swell(old.level), old.level);
    face(now, u, on, sunk(press), swell(now.level), now.level);
}

fn plate(c: Circle, idle: f32, on: f32, scale: f32, level: f32) void {
    const op = settings.touch_opacity * c.alpha;
    const solid = @max(op, 0.5 * c.alpha);

    art.disc(c.x, c.y, c.r, scale, mix(ui.fade(shade, idle * op * level), ui.fade(kit.cream, 0.9 * solid * level), on));
}

fn face(look: Look, u: f32, on: f32, sink: f32, grow: f32, level: f32) void {
    const c = look.spot;
    const solid = @max(settings.touch_opacity * c.alpha, 0.5 * c.alpha);

    if (look.word) |word| {
        const room = if (word.len > 3) c.r * 1.5 else icon_mm * 0.95 * u;
        const size = theme.fit(theme.heavy, word, 2.9 * u, room) * grow;

        theme.center(theme.heavy, word, c.x, c.y, size, mix(ui.fade(kit.cream, 0.96 * solid * level), ui.fade(shade, 0.95 * level), on));

        return;
    }

    const ink = if (look.warn) kit.yellow else kit.cream;

    if (look.label) |label| {
        const wide = theme.fit(theme.heavy, label, c.r * 0.42, c.r * 1.5) * grow;
        const high = c.y - c.r * 0.2 * sink;
        const big = c.r * 1.12;

        theme.center(theme.heavy, label, c.x, c.y + c.r * 0.56 * sink, wide, mix(ui.fade(kit.cream, 0.96 * solid * level), ui.fade(shade, 0.95 * level), on));
        art.icon(look.icon, c.x, high, big, sink * grow, mix(ui.fade(kit.cream, 0.96 * solid * level), ui.fade(shade, 0.95 * level), on));

        return;
    }

    const rocket = look.icon == .rocket_up or look.icon == .rocket_down;
    var size = if (rocket) c.r * 1.75 else if (c.r >= main_radius_mm * u) c.r * 1.12 else icon_mm * u;
    var x = c.x;
    var y = c.y;

    if (state.sortie or arms.sailing()) {
        // Match the visible ink across the 192 px atlas cells, including the
        // off-centre gun and missile silhouettes.
        const bounds: struct { span: f32, dx: f32 = 0, dy: f32 = 0 } = switch (look.icon) {
            .fire => .{ .span = 154, .dx = -11, .dy = 11 },
            .missile => .{ .span = 148, .dx = -7, .dy = 7 },
            .rocket_down => .{ .span = 132, .dy = 3 },
            .pause => .{ .span = 138 },
            .brake, .boost => .{ .span = 180 },
            else => .{ .span = 170 },
        };
        const ink_size = @min(c.r * 1.02, 4.9 * u);
        size = ink_size * 192 / bounds.span;
        x -= bounds.dx * ink_size / bounds.span * sink * grow;
        y -= bounds.dy * ink_size / bounds.span * sink * grow;
    }

    art.icon(look.icon, x, y, size, sink * grow, ui.fade(ink, 0.96 * solid * (1 - on) * level));

    if (on > 0) art.pressedIcon(look.icon, x, y, size, sink * grow, ui.fade(kit.cream, 0.95 * on * level));
}

fn glyphFor(b: Button) art.Icon {
    return switch (b) {
        .fire => if (state.sword) .knife else if (carArmed()) .rocket_up else if (arms.riding() and !arms.sailing() and !@import("samtruck.zig").cannonSelected()) .missile else if (state.mode == .race and state.bike) .hit_left else if (state.blade and state.armed() and !carArmed()) .knife else .fire,
        .fire2 => if (state.blade and state.armed()) .knife else .fire,
        .right => .hit_right,
        .kick => if (state.sword) .hit_left else .kick,
        .grab => if (state.gun) .fire else .grab,
        .block => .block,
        .target => .target,
        .spin => if (state.flying()) .sprint else .swap,
        .aim => if (state.flying() or arms.sailing() or carArmed()) .missile else if (state.guards) .block else .aim,
        .jump => if (arms.live() and state.flying()) .rocket_up else if (state.mode == .foot) .jump else .handbrake,
        .gas => .gas,
        .brake => .brake,
        .horn => if (carArmed()) .fire else .horn,
        .camera => .camera,
        .flip => .flip,
        .seat => .seat,
        .boost => .boost,
        .steer_l, .steer_r => .pedal,
        .reload => if (state.scope and editing == null) .aim else .reload,
        .swap => .swap,
        .grenade => .grenade,
        .parry => .parry,
        .drive => .drive,
        .smash => .smash,
        .drop => .drop,
        .clear => .clear,
        .dash => .dash,
        .jet_ascend => if (arms.sailing()) .fire else if (state.sortie) .rocket_down else .rocket_up,
        .jet_descend => if (state.sortie) .brake else if (crouches()) .crouch else .rocket_down,
        .use => if (state.sortie) .target else if (state.mode != .foot) .exit else if (state.pickup) .pickup else .enter,
        .pause => .pause,
    };
}

pub fn raceHudTile(v: theme.View) f32 {
    return @round(rack_h * unitFor(v.w, v.h));
}

pub fn rack(v: theme.View, bike: bool) rl.Rectangle {
    const u = unitFor(v.w, v.h);

    if (shown) {
        const tile = raceHudTile(v);
        const gap = v.sp(12);
        const map_size = if (settings.minimap) @import("minimap.zig").raceSize() else 0;
        const right = v.right - map_size - if (map_size > 0) gap else 0;
        const width = 4 * tile + if (bike) 3 * gap else 0;

        return .{ .x = right - width, .y = v.top, .width = width, .height = tile };
    }

    const width = rack_w * u;
    const height = rack_h * u;

    return .{ .x = v.w - theme.sideInsets()[1] - rack_right * u - width, .y = @round(rack_top * pxPerMm()), .width = width, .height = height };
}

pub fn racePack(v: theme.View, strip: rl.Rectangle) rl.Rectangle {
    const gap = v.sp(12);
    return .{ .x = strip.x - gap - strip.height, .y = strip.y, .width = strip.height, .height = strip.height };
}

fn weaponName(b: Button) ?[:0]const u8 {
    if (editing != null or !arms.live()) return null;
    if (state.scope and b == .reload) return "SCOPE";

    if (arms.sailing()) return switch (b) {
        .fire => "GUNS",
        .aim => "MISSILE",
        .jet_ascend => "ANTI-AIR",
        .boost => "BOOST",
        else => null,
    };

    if (arms.riding()) return if (b != .fire) null else if (@import("samtruck.zig").cannonSelected()) "CANNON" else "MISSILE";

    if (carArmed()) return switch (b) {
        .fire => "BAZOOKA",
        .aim => "MISSILE",
        .horn => "GUN",
        else => null,
    };

    if (!state.flying() or state.drone) return null;

    return switch (b) {
        .fire => "GUNS",
        .aim => "MISSILE",
        .grenade => "BOMB",
        .spin => "FLARES",
        else => null,
    };
}

fn labelFor(b: Button) ?[:0]const u8 {
    if (weaponName(b)) |name| return name;

    if (state.sword) return switch (b) {
        .fire => "CUT",
        .block => "BLOCK",
        .dash => "DODGE",
        .kick => "BASH",
        .spin => "SKILL",
        .jump => "JUMP",
        .target => "NEXT",
        else => null,
    };

    if (!state.court) return null;

    return switch (b) {
        .drive => "DRIVE",
        .smash => "SMASH",
        .drop => "DROP",
        .clear => "CLEAR",
        .dash => "DASH",
        .jump => "JUMP",
        else => null,
    };
}

fn wordFor(b: Button) ?[:0]const u8 {
    if (armsOffers(b) == true) switch (b) {
        .jump => return "UP",
        .spin => return "FLARE",
        .grenade => return "BOMB",
        else => {},
    };

    if (state.mode != .race) return null;

    return switch (b) {
        .spin => "360",
        .jump => "DRIFT",
        else => null,
    };
}

pub fn boardButton(left: f32, middle: f32, on: bool) rl.Rectangle {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = unitFor(w, h);
    const r = @round(4.25 * u);
    const c: Circle = .{ .x = @round(left + 2 * u + r), .y = @round(@max(middle, r + 2.5 * u)), .r = r };

    const lit: f32 = if (on) 1 else 0;

    art.prepare(u);

    plate(c, 0.6, lit, 1, 1);
    face(.{ .spot = c, .icon = .board, .word = null, .warn = false, .on = lit }, u, lit, 1, 1, 1);

    return .{ .x = c.x - r * 1.4, .y = c.y - r * 1.4, .width = r * 2.8, .height = r * 2.8 };
}
