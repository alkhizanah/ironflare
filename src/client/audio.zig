const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const pack = @import("pack.zig");
const settings = @import("settings.zig");
const speedfx = @import("speedfx.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const reload = @import("reload.zig");
const sniper = @import("sniper.zig");
const gunmag = @import("gunmag.zig");
const fight_state = @import("brawl.zig");
const haptics = @import("haptics.zig");
const enginemodel = @import("enginemodel.zig");
const enginevoice = @import("enginevoice.zig");
const dronesound = @import("dronesound.zig");
const soundfx = @import("soundfx.zig");
const soundrec = @import("soundrec.zig");
const courtaudio = @import("courtaudio.zig");
const dronemode = @import("dronemode.zig");
const energy = @import("energy.zig");

const Vec3 = shared.math.Vec3;
const weapons = shared.weapons;
const terrain = shared.terrain;
const vehicle = shared.vehicle;
const Game = game_mod.Game;
const ea = enginemodel.engine_audio;
const race_rules = shared.race;

pub const Clip = enum {
    gun_nine,
    gun_hand_cannon,
    gun_wheelgun,
    gun_buzz,
    gun_whip,
    gun_liner,
    gun_brick,
    gun_tri_shot,
    gun_scout_carbine,
    gun_bruiser,
    gun_relic,
    gun_marksman,
    gun_tapper,
    gun_longshot,
    gun_ranger,
    gun_farsight,
    gun_scatter,
    gun_breacher,
    gun_chatter,
    gun_spinner,
    gun_boomer,
    nitro,
    pistol_far,
    magnum_far,
    revolver_far,
    smg_far,
    rifle_far,
    lmg_far,
    spinner_far,
    dmr_far,
    hush_far,
    sniper_far,
    shotgun_far,
    rocket_far,
    spin_up,
    spin_down,
    swing_edge,
    swing_machete,
    swing_scimitar,
    swing_chain,
    hit_edge,
    hit_machete,
    hit_scimitar,
    hit_chain,
    swing1,
    swing2,
    swing3,
    swing4,
    clash1,
    clash2,
    clash3,
    clash4,
    slash,
    blunt,
    block,
    parry,
    mag_out,
    mag_in,
    mag_slap,
    charge,
    pistol_out,
    pistol_in,
    slide,
    shell,
    pump,
    bolt_open,
    bolt_close,
    rocket_in,
    rocket_seat,
    rev_open,
    rev_load,
    rev_close,
    rev_cock,
    swap,
    dry,
    pickup,
    punch,
    kick,
    thwack,
    grab,
    step_sand_L1,
    step_sand_L2,
    step_sand_L3,
    step_sand_R1,
    step_sand_R2,
    step_sand_R3,
    step_stone_L1,
    step_stone_L2,
    step_stone_L3,
    step_stone_R1,
    step_stone_R2,
    step_stone_R3,
    jump,
    land,
    hitmark,
    headshot,
    hurt,
    bot_hit,
    bot_down,
    boom1,
    boom2,
    boom_big,
    bounce,
    fireball,
    fire_blast,
    tyre_hiss,
    tyre_pop,
    door_open,
    door_close,
    crash,
    crash_metal,
    ui_hover,
    ui_click,
    ui_back,
    ui_toast,
    ui_error,
    horn,
    shift_pop,
    low_thump,
    drone_zap,
    drone_launch,
    water_splash,
    step_snow,
    step_grass,
    step_wood,
    step_metal,
    hit_stone,
    hit_metal,
    hit_wood,
    glass_break,
    whizz,
    parry_swing,
    parry_bullet,
    parry_grenade,
    parry_rocket,
    gun_prism,
    gun_needle,
    gun_coil,
    gun_quartet,
    gun_redline,
    gun_lancet,
    gun_twinrail,
    gun_spark,
    gun_scorch,
    gun_murmur,
    gun_zenith,
    gun_harrow,
    laser_far,
    heavy_far,
    cell_out,
    cell_in,
    cell_ready,
    vent,
    laser_hit,
    robot_step,
    robot_stomp,
    robot_hit,
    robot_servo,
    robot_charge,
    robot_down,
    robot_break,
    robot_spark,
    sword_draw,
    sword_air,
    sword_swing,
    sword_heavy_swing,
    sword_dodge,
    sword_parry,
    sword_cloth_hit,
    sword_heavy_hit,
    sword_plant,
    shield_hit,
    shield_break,
};

pub const Ui = enum { hover, click, back, toast, err };

const clip_count = @typeInfo(Clip).@"enum".field_names.len;
const voices = 12;
const world_voices = 4;
const far_voices = 6;
const crowd_max = 28;
const crowd_floor: f32 = 0.09;

const Bank = struct {
    sounds: [voices]rl.Sound = undefined,
    busy: [voices]f64 = @splat(0),
    length: f32 = 0,
    count: u8 = 0,
    takes: u8 = 1,
    own: u8 = 0,
    last: [2]f64 = .{ -1, -1 },
};

const Lane = enum(u1) { own, world };

const Report = struct { weapon: []const u8, near: Clip, far: Clip };

const reports = [_]Report{
    .{ .weapon = "Nine", .near = .gun_nine, .far = .pistol_far },
    .{ .weapon = "Hand Cannon", .near = .gun_hand_cannon, .far = .magnum_far },
    .{ .weapon = "Wheelgun", .near = .gun_wheelgun, .far = .revolver_far },
    .{ .weapon = "Buzz", .near = .gun_buzz, .far = .smg_far },
    .{ .weapon = "Whip", .near = .gun_whip, .far = .smg_far },
    .{ .weapon = "Liner", .near = .gun_liner, .far = .rifle_far },
    .{ .weapon = "Brick", .near = .gun_brick, .far = .rifle_far },
    .{ .weapon = "Tri-Shot", .near = .gun_tri_shot, .far = .rifle_far },
    .{ .weapon = "Scout Carbine", .near = .gun_scout_carbine, .far = .rifle_far },
    .{ .weapon = "Bruiser", .near = .gun_bruiser, .far = .rifle_far },
    .{ .weapon = "Relic", .near = .gun_relic, .far = .rifle_far },
    .{ .weapon = "Marksman", .near = .gun_marksman, .far = .dmr_far },
    .{ .weapon = "Tapper", .near = .gun_tapper, .far = .dmr_far },
    .{ .weapon = "Longshot", .near = .gun_longshot, .far = .sniper_far },
    .{ .weapon = "Ranger", .near = .gun_ranger, .far = .sniper_far },
    .{ .weapon = "Farsight", .near = .gun_farsight, .far = .sniper_far },
    .{ .weapon = "Scatter", .near = .gun_scatter, .far = .shotgun_far },
    .{ .weapon = "Breacher", .near = .gun_breacher, .far = .shotgun_far },
    .{ .weapon = "Chatter", .near = .gun_chatter, .far = .lmg_far },
    .{ .weapon = "Spinner", .near = .gun_spinner, .far = .spinner_far },
    .{ .weapon = "Bazooka", .near = .gun_boomer, .far = .rocket_far },
    .{ .weapon = "Prism", .near = .gun_prism, .far = .laser_far },
    .{ .weapon = "Needle", .near = .gun_needle, .far = .laser_far },
    .{ .weapon = "Coil", .near = .gun_coil, .far = .heavy_far },
    .{ .weapon = "Quartet", .near = .gun_quartet, .far = .heavy_far },
    .{ .weapon = "Redline", .near = .gun_redline, .far = .laser_far },
    .{ .weapon = "Lancet", .near = .gun_lancet, .far = .heavy_far },
    .{ .weapon = "Twinrail", .near = .gun_twinrail, .far = .heavy_far },
    .{ .weapon = "Spark", .near = .gun_spark, .far = .laser_far },
    .{ .weapon = "Scorch", .near = .gun_scorch, .far = .laser_far },
    .{ .weapon = "Murmur", .near = .gun_murmur, .far = .hush_far },
    .{ .weapon = "Zenith", .near = .gun_zenith, .far = .heavy_far },
    .{ .weapon = "Harrow", .near = .gun_harrow, .far = .heavy_far },
    .{ .weapon = "Edge", .near = .swing_edge, .far = .swing_edge },
    .{ .weapon = "Machete", .near = .swing_machete, .far = .swing_machete },
    .{ .weapon = "Scimitar", .near = .swing_scimitar, .far = .swing_scimitar },
};

const weapon_reports: [weapons.count]Report = blk: {
    @setEvalBranchQuota(20000);

    var out: [weapons.count]Report = undefined;
    var found: [weapons.count]bool = @splat(false);

    for (reports) |r| {
        const i = weapons.indexOf(r.weapon);

        out[i] = r;
        found[i] = true;
    }

    for (found, 0..) |ok, i| {
        if (!ok) @compileError("no sound for " ++ weapons.specs[i].name);
    }

    break :blk out;
};

const Listener = struct {
    pos: Vec3 = .{},
    right: Vec3 = .{ .x = 1 },
};

var ready = std.atomic.Value(bool).init(false);
var loader: ?std.Thread = null;
var banks: [clip_count]Bank = @splat(.{});
var engine: ?rl.Music = null;
var tank_engine: ?rl.Music = null;
var own_engine: ?rl.Music = null;
var own_kind: ?u8 = null;
const own_slot = 15;
var wind: ?rl.Music = null;
var wind_bytes: ?[]u8 = null;
var bot_engines: [ea.bot_voices]?rl.Music = @splat(null);
var nitro_loop: ?rl.Music = null;
var scrape_loop: ?rl.Music = null;
var drone_whine: ?rl.Music = null;
var drone_other: ?rl.Music = null;
var drone_high: ?rl.Music = null;
var drone_air: ?rl.Music = null;
var drone_birds: ?rl.Music = null;
var drone_field: ?rl.Music = null;
var rain_loop: ?rl.Music = null;
var water_loop: ?rl.Music = null;
var jet_loop: ?rl.Music = null;
var jet_other: ?rl.Music = null;
var missile_loop: ?rl.Music = null;
var missile_pitch: f32 = 1;
var missile_level: f32 = 0;
var tyre_loop: ?rl.Music = null;
var gravel_loop: ?rl.Music = null;
pub var rainfall: f32 = 0;
var synth_bytes: [17]?[]u8 = @splat(null);
var audio_log: ?bool = null;
var listener: Listener = .{};
var listener_vel: Vec3 = .{};
var rng = std.Random.DefaultPrng.init(0x5f3759df);
var last_variant: usize = 0;
var mixer: soundfx.Limiter = .{};
var crowd: [crowd_max]f64 = @splat(0);
var own_shot: f64 = -1;

const variants = [_][2]f32{ .{ 1, 1 }, .{ 0.965, 0.92 }, .{ 1.035, 0.96 } };

const Memory = struct {
    slot: u8 = 255,
    parries: u32 = 0,
    weapon: u8 = 255,
    shots: u8 = 0,
    car_cues: u32 = 0,
    reloading: bool = false,
    switching: bool = false,
    bob_step: i64 = 0,
    grounded: bool = true,
    fall: f32 = 0,
    slide: bool = false,
    scuff: f32 = 0,
    walls: u8 = 0,
    boost: bool = false,
    hit_marker: f32 = 0,
    hurt_flash: f32 = 0,
    melee_t: f32 = 0,
    melee_kind: game_mod.Swing = .none,
    melee_struck: bool = false,
    cue_t: f32 = 0,
    cue: game_mod.Cue = .none,
    seat: ?usize = null,
    bot_shot: [16]f32 = @splat(0),
    bot_hp: [16]f32 = @splat(0),
    bot_dead: [16]f32 = @splat(-1),
    bot_swing: [16]f32 = @splat(-1),
    bot_boost: [16]bool = @splat(false),
    blast: [16]bool = @splat(false),
    blast_pos: [16]Vec3 = @splat(.{}),
    proj: [96]bool = @splat(false),
    proj_vy: [96]f32 = @splat(0),
    feed: [8]f32 = @splat(0),
    reload_t: f32 = -1,
    reload_total: f32 = 1,
    reload_kind: reload.Kind = .simple,
    reload_empty: bool = false,
    reload_shells: u16 = 0,
    reload_pitch: f32 = 1,
    bolt_t: f32 = -1,
    bolt_cooldown: f32 = 0,
    horn_cd: [vehicle.count]f32 = @splat(0),
    fight_reload: f32 = 0,
    spin: f32 = 0,
    spin_falling: bool = false,
    dead: bool = false,
    dry_t: f32 = 0,
    impact: [48]f32 = @splat(0),
    shard: [16]f32 = @splat(0),
    tracer: [64]f32 = @splat(0),
    whizz_t: f32 = 0,
    bot_pos: [16]Vec3 = @splat(.{}),
    bot_stride: [16]f32 = @splat(0),
    bot_reload: [16]f32 = @splat(0),
    lap: u8 = 0,
    finished: bool = false,
    results: bool = false,
    water_t: f32 = 0,
    water_near: f32 = 0,
    water_at: Vec3 = .{},
    clock: f32 = 0,
};

const Bed = struct {
    jet: f32 = 0,
    thrust: f32 = 0,
    other: f32 = 0,
    breeze: f32 = 0,
    water: f32 = 0,
    tyre: f32 = 0,
    gravel: f32 = 0,
    engine: f32 = 0,
};

var bed: Bed = .{};

var mem: Memory = .{};

fn fileName(c: Clip) []const u8 {
    return switch (c) {
        .swap => "switch",
        else => @tagName(c),
    };
}

fn polyphony(c: Clip) u8 {
    return switch (c) {
        .shell, .mag_out, .mag_in, .mag_slap, .charge, .pistol_out, .pistol_in, .slide, .bolt_open, .bolt_close, .rocket_in, .rocket_seat, .cell_out, .cell_in => 2,
        .step_sand_L1, .step_sand_L2, .step_sand_L3, .step_sand_R1, .step_sand_R2, .step_sand_R3 => 2,
        .step_stone_L1, .step_stone_L2, .step_stone_L3, .step_stone_R1, .step_stone_R2, .step_stone_R3 => 2,
        .step_snow, .step_wood => 8,
        .shield_hit => 6,
        .sword_parry, .sword_plant, .sword_swing => 4,
        .sword_heavy_swing, .sword_cloth_hit, .sword_heavy_hit, .sword_air, .sword_dodge => 3,
        .shield_break, .sword_draw => 2,
        .step_grass, .step_metal, .hit_stone, .hit_metal, .glass_break, .robot_step, .robot_hit => 6,
        .hit_wood, .laser_hit => 4,
        .ui_hover, .ui_click, .ui_back, .ui_toast, .ui_error, .pump, .swap, .door_open, .door_close, .spin_up, .spin_down, .vent, .cell_ready => 1,
        else => 3,
    };
}

fn lanes(c: Clip) [2]u8 {
    for (weapons.specs, weapon_reports) |s, r| {
        if (s.fire == .melee) continue;

        if (r.near == c) return .{ if (s.interval < 0.15 or s.burst > 1) 8 else 4, world_voices };

        if (r.far == c) return .{ 0, far_voices };
    }

    return .{ polyphony(c), 0 };
}

const Takes = struct { n: u8, seconds: f32 };

fn takesOf(c: Clip) ?Takes {
    return switch (c) {
        .step_snow => .{ .n = 4, .seconds = 0.36 },
        .step_grass => .{ .n = 3, .seconds = 0.3 },
        .step_wood => .{ .n = 4, .seconds = 0.24 },
        .step_metal => .{ .n = 3, .seconds = 0.28 },
        .hit_stone => .{ .n = 3, .seconds = 0.26 },
        .hit_metal => .{ .n = 3, .seconds = 0.3 },
        .hit_wood => .{ .n = 2, .seconds = 0.22 },
        .robot_step => .{ .n = 4, .seconds = 0.32 },
        .robot_stomp => .{ .n = 3, .seconds = 0.6 },
        .robot_hit => .{ .n = 4, .seconds = 0.24 },
        .robot_servo => .{ .n = 3, .seconds = 0.42 },
        .robot_spark => .{ .n = 4, .seconds = 0.26 },
        .glass_break => .{ .n = 3, .seconds = 0.62 },
        .shield_hit => .{ .n = 6, .seconds = 0.6 },
        else => null,
    };
}

fn trim(c: Clip) f32 {
    return switch (c) {
        .pump, .shell, .slide, .rev_load => 1.35,
        .rev_cock, .pistol_out, .pistol_in, .rocket_in => 1.15,
        .bolt_open, .rev_open, .mag_out => 0.95,
        .bolt_close, .charge, .rev_close => 0.8,
        .mag_in, .rocket_seat => 0.7,
        .mag_slap, .swap => 0.62,
        .spin_up, .spin_down => 1.4,
        .swing_machete, .swing_scimitar, .swing_chain => 1.6,
        .punch, .kick, .thwack => 0.7,
        .clash1, .clash2, .clash3, .clash4, .parry => 0.75,
        .tyre_hiss => 0.42,
        .tyre_pop => 0.8,
        else => 1,
    };
}

pub fn init(muted: bool) void {
    const taping = soundrec.setup();

    if (!taping and (muted or std.c.getenv("DF_MUTE") != null)) return;

    if (std.c.getenv("DISPLAY")) |d| {
        if (std.mem.eql(u8, std.mem.sliceTo(d, 0), ":77")) return;
    }

    loader = std.Thread.spawn(.{}, load, .{}) catch null;

    if (loader == null) load();
}

const ModeBank = enum { common, sword, robots };

fn modeBank(c: Clip) ModeBank {
    return switch (c) {
        .robot_step, .robot_stomp, .robot_hit, .robot_servo, .robot_charge, .robot_down, .robot_break, .robot_spark => .robots,
        .sword_draw, .sword_air, .sword_swing, .sword_heavy_swing, .sword_dodge, .sword_parry, .sword_cloth_hit, .sword_heavy_hit, .sword_plant, .shield_hit, .shield_break => .sword,
        else => .common,
    };
}

fn swordSample(c: Clip) ?[]const u8 {
    return switch (c) {
        inline .sword_air, .sword_swing, .sword_heavy_swing, .sword_dodge, .sword_parry, .sword_cloth_hit, .sword_heavy_hit, .sword_plant => |clip| @embedFile("sworddata/sfx/" ++ @tagName(clip)["sword_".len..] ++ ".wav"),
        else => null,
    };
}

fn loadBank(c: Clip) void {
    if (swordSample(c)) |pcm| {
        const wave = rl.LoadWaveFromMemory(".wav", pcm.ptr, @intCast(pcm.len));
        defer rl.UnloadWave(wave);
        if (wave.frameCount > 0 and wave.sampleRate == 48000 and wave.sampleSize == 16 and wave.channels == 1)
            fillBank(c, &banks[@backingInt(c)], wave);
        return;
    }

    var buf: [512]u8 = undefined;
    var sub: [64]u8 = undefined;
    const rel = std.fmt.bufPrint(&sub, "sounds/{s}.ogg", .{fileName(c)}) catch "";
    const bytes = pack.readLoose(assets.file(&buf, rel)) orelse return;
    const wave = rl.LoadWaveFromMemory(".ogg", bytes.ptr, @intCast(bytes.len));

    rl.MemFree(bytes.ptr);

    defer rl.UnloadWave(wave);

    if (wave.frameCount == 0 or wave.sampleSize != 16 or wave.channels != 1) return;

    fillBank(c, &banks[@backingInt(c)], wave);
}

pub fn waitForDevice() bool {
    if (loader) |t| {
        t.join();
        loader = null;
    }
    return ready.load(.acquire);
}

pub fn warmMode(sword: bool, robots: bool) void {
    if (!assets.mobile or (!sword and !robots) or !waitForDevice()) return;

    for (std.enums.values(Clip)) |c| {
        const needed = switch (modeBank(c)) {
            .common => false,
            .sword => sword,
            .robots => robots,
        };

        if (needed and banks[@backingInt(c)].count == 0) loadBank(c);
    }
}

fn load() void {
    rl.InitAudioDevice();

    if (!rl.IsAudioDeviceReady()) return;

    var buf: [512]u8 = undefined;

    for (std.enums.values(Clip)) |c| {
        if (c == .shift_pop or c == .low_thump or c == .drone_launch or c == .water_splash) continue;
        if (assets.mobile and modeBank(c) != .common) continue;

        loadBank(c);
    }

    synthClip(.shift_pop, enginemodel.fillPop, 0.09, 1);
    synthClip(.low_thump, enginemodel.fillThump, 0.7, 0.9);
    synthClip(.drone_launch, dronesound.fillLaunch, 0.6, 0.9);
    synthClip(.water_splash, @import("watersound.zig").fill, 0.34, 0.92);
    synthClip(.whizz, soundfx.fillWhizz, 0.16, 0.9);
    const rotor_bytes = wholeLoop(&buf, "sounds/drone_motor.ogg", 2);

    drone_whine = memoryLoop(rotor_bytes);
    drone_other = memoryLoop(rotor_bytes);
    drone_high = memoryLoop(wholeLoop(&buf, "sounds/drone_whine.ogg", 3));
    drone_air = memoryLoop(wholeLoop(&buf, "sounds/drone_wind.ogg", 12));
    drone_birds = memoryLoop(wholeLoop(&buf, "sounds/drone_birds.ogg", 13));
    drone_field = memoryLoop(wholeLoop(&buf, "sounds/drone_field.ogg", 14));
    const motor_bytes = pcmLoop(&buf, "sounds/engine.ogg", 5);

    engine = memoryLoop(motor_bytes);
    tank_engine = memoryLoop(pcmLoop(&buf, "sounds/tank_engine.ogg", 6));
    water_loop = memoryLoop(pcmLoop(&buf, "sounds/water_loop.ogg", 7));
    missile_loop = memoryLoop(wholeLoop(&buf, "sounds/missile_loop.ogg", 16));
    wind = windLoop();
    nitro_loop = synthLoop(enginemodel.fillNitro, 0);
    scrape_loop = synthLoop(enginemodel.fillScrape, 1);
    rain_loop = synthLoop(@import("rainsound.zig").fill, 4);
    jet_loop = synthLoop(soundfx.fillJet, 8);
    jet_other = memoryLoop(synth_bytes[8]);
    gravel_loop = synthLoop(soundfx.fillGravel, 9);
    tyre_loop = squealLoop(&buf, 10);

    for (&bot_engines) |*m| m.* = memoryLoop(motor_bytes);

    rl.AttachAudioMixedProcessor(limiter);
    soundrec.begin();
    ready.store(true, .release);
}

fn limiter(data: ?*anyopaque, frames: c_uint) callconv(.c) void {
    const out: [*]f32 = @ptrCast(@alignCast(data orelse return));

    if (soundrec.on) soundrec.before(out[0 .. frames * 2]);

    defer if (soundrec.on) soundrec.after(out[0 .. frames * 2]);

    mixer.run(out[0 .. frames * 2]);
}

fn fillBank(c: Clip, bank: *Bank, wave: rl.Wave) void {
    const all = @as([*]i16, @ptrCast(@alignCast(wave.data)))[0..wave.frameCount];
    const rate: f32 = @floatFromInt(wave.sampleRate);
    const split = lanes(c);
    const cut = takesOf(c) orelse Takes{ .n = 1, .seconds = @as(f32, @floatFromInt(all.len)) / rate };
    const size: usize = if (cut.n == 1) all.len else @intFromFloat(cut.seconds * rate);
    var k: usize = 0;

    while (k < cut.n and (k + 1) * size <= all.len) : (k += 1) {
        const part = all[k * size ..][0..size];

        soundfx.softEdges(part, rate);

        const base = rl.LoadSoundFromWave(.{ .frameCount = @intCast(size), .sampleRate = wave.sampleRate, .sampleSize = 16, .channels = 1, .data = part.ptr });

        if (base.frameCount == 0) break;

        bank.sounds[bank.count] = base;
        bank.length = @as(f32, @floatFromInt(size)) / rate;
        bank.count += 1;
    }

    if (bank.count == 0) return;

    bank.takes = bank.count;
    bank.own = split[0];

    while (bank.count < split[0] + split[1]) : (bank.count += 1) bank.sounds[bank.count] = rl.LoadSoundAlias(bank.sounds[bank.count % bank.takes]);
}

const rain_gain: f32 = 0.18;

fn math01(v: f32) f32 {
    return std.math.clamp(v, 0, 1);
}

const synth_rate = 32000;

fn synthClip(c: Clip, fill: *const fn ([]f32, f32) void, seconds: f32, peak: f32) void {
    const frames: usize = @intFromFloat(synth_rate * seconds);
    const raw = std.heap.page_allocator.alloc(f32, frames) catch return;
    defer std.heap.page_allocator.free(raw);
    const samples = std.heap.page_allocator.alloc(i16, frames) catch return;
    defer std.heap.page_allocator.free(samples);

    fill(raw, synth_rate);

    for (raw, samples) |v, *out| out.* = @intFromFloat(std.math.clamp(v * peak, -1, 1) * 0.9 * 32767);

    const wave: rl.Wave = .{ .frameCount = @intCast(frames), .sampleRate = synth_rate, .sampleSize = 16, .channels = 1, .data = samples.ptr };
    const base = rl.LoadSoundFromWave(wave);

    if (base.frameCount == 0) return;

    const bank = &banks[@backingInt(c)];

    bank.sounds[0] = base;
    bank.sounds[1] = rl.LoadSoundAlias(base);
    bank.count = 2;
    bank.own = 2;
    bank.length = seconds;
}

fn synthLoop(fill: *const fn ([]f32, f32) void, slot: usize) ?rl.Music {
    const frames = synth_rate * 2;
    const overlap = synth_rate / 8;
    const raw = std.heap.page_allocator.alloc(f32, frames + overlap) catch return null;
    defer std.heap.page_allocator.free(raw);

    fill(raw, synth_rate);
    enginemodel.seamless(raw, frames);

    return memoryLoop(pcmBytes(raw[0..frames], synth_rate, slot));
}

fn squealLoop(buf: []u8, slot: usize) ?rl.Music {
    const wave = loadWave(buf, "sounds/skid.ogg") orelse return null;
    defer rl.UnloadWave(wave);

    const frames = wave.sampleRate * 2;
    const overlap = wave.sampleRate / 8;
    const raw = std.heap.page_allocator.alloc(f32, frames + overlap) catch return null;
    defer std.heap.page_allocator.free(raw);

    soundfx.fillSquealFrom(@as([*]const i16, @ptrCast(@alignCast(wave.data)))[0..wave.frameCount], raw);
    enginemodel.seamless(raw, frames);

    return memoryLoop(pcmBytes(raw[0..frames], wave.sampleRate, slot));
}

fn loadWave(buf: []u8, rel: []const u8) ?rl.Wave {
    const bytes = pack.readLoose(assets.file(buf, rel)) orelse return null;
    defer rl.MemFree(bytes.ptr);
    const wave = rl.LoadWaveFromMemory(".ogg", bytes.ptr, @intCast(bytes.len));

    if (wave.frameCount == 0 or wave.sampleSize != 16 or wave.channels != 1) {
        rl.UnloadWave(wave);

        return null;
    }

    return wave;
}

fn pcmLoop(buf: []u8, rel: []const u8, slot: usize) ?[]u8 {
    const wave = loadWave(buf, rel) orelse return null;
    defer rl.UnloadWave(wave);
    const src = @as([*]const i16, @ptrCast(@alignCast(wave.data)))[0..wave.frameCount];
    const raw = std.heap.page_allocator.alloc(f32, src.len) catch return null;
    defer std.heap.page_allocator.free(raw);

    for (src, raw) |s, *out| out.* = @as(f32, @floatFromInt(s)) / 32768;

    return pcmBytes(soundfx.closeLoop(raw, wave.sampleRate / 16, wave.sampleRate / 20), wave.sampleRate, slot);
}

fn wholeLoop(buf: []u8, rel: []const u8, slot: usize) ?[]u8 {
    const wave = loadWave(buf, rel) orelse return null;
    defer rl.UnloadWave(wave);
    const src = @as([*]const i16, @ptrCast(@alignCast(wave.data)))[0..wave.frameCount];
    const raw = std.heap.page_allocator.alloc(f32, src.len) catch return null;
    defer std.heap.page_allocator.free(raw);

    for (src, raw) |s, *out| out.* = @as(f32, @floatFromInt(s)) / 32768;

    return pcmBytes(raw, wave.sampleRate, slot);
}

fn memoryLoop(bytes: ?[]u8) ?rl.Music {
    const from = bytes orelse return null;
    var m = rl.LoadMusicStreamFromMemory(".wav", from.ptr, @intCast(from.len));

    if (m.frameCount == 0) return null;

    m.looping = true;

    return m;
}

fn pcmBytes(raw: []const f32, rate: u32, slot: usize) ?[]u8 {
    const head = 44;
    const size: u32 = @intCast(head + raw.len * 2);
    const bytes = std.heap.page_allocator.alloc(u8, size) catch return null;

    @memcpy(bytes[0..4], "RIFF");
    std.mem.writeInt(u32, bytes[4..8], size - 8, .little);
    @memcpy(bytes[8..16], "WAVEfmt ");
    std.mem.writeInt(u32, bytes[16..20], 16, .little);
    std.mem.writeInt(u16, bytes[20..22], 1, .little);
    std.mem.writeInt(u16, bytes[22..24], 1, .little);
    std.mem.writeInt(u32, bytes[24..28], rate, .little);
    std.mem.writeInt(u32, bytes[28..32], rate * 2, .little);
    std.mem.writeInt(u16, bytes[32..34], 2, .little);
    std.mem.writeInt(u16, bytes[34..36], 16, .little);
    @memcpy(bytes[36..40], "data");
    std.mem.writeInt(u32, bytes[40..44], size - head, .little);

    for (raw, 0..) |v, n| std.mem.writeInt(i16, bytes[head + n * 2 ..][0..2], @intFromFloat(std.math.clamp(v, -1, 1) * 0.8 * 32767), .little);

    synth_bytes[slot] = bytes;

    return bytes;
}

fn windLoop() ?rl.Music {
    const rate = 22050;
    const frames = rate * 2;
    const head = 44;
    const size = head + frames * 2;
    const bytes = std.heap.page_allocator.alloc(u8, size) catch return null;
    const shaped = std.heap.page_allocator.alloc(f32, frames) catch {
        std.heap.page_allocator.free(bytes);

        return null;
    };
    defer std.heap.page_allocator.free(shaped);

    var lo: f32 = 0;
    var lo2: f32 = 0;
    var floor: f32 = 0;
    var peak: f32 = 0.001;

    for (0..2) |pass| {
        var seed: u32 = 0x9e3779b9;

        for (shaped) |*out| {
            seed = seed *% 1664525 +% 1013904223;

            const white = @as(f32, @floatFromInt(seed >> 9)) / 4194304.0 - 1;

            lo += (white - lo) * 0.2;
            lo2 += (lo - lo2) * 0.2;
            floor += (lo2 - floor) * 0.015;

            if (pass == 1) {
                out.* = lo2 - floor;
                peak = @max(peak, @abs(out.*));
            }
        }
    }

    @memcpy(bytes[0..4], "RIFF");
    std.mem.writeInt(u32, bytes[4..8], size - 8, .little);
    @memcpy(bytes[8..16], "WAVEfmt ");
    std.mem.writeInt(u32, bytes[16..20], 16, .little);
    std.mem.writeInt(u16, bytes[20..22], 1, .little);
    std.mem.writeInt(u16, bytes[22..24], 1, .little);
    std.mem.writeInt(u32, bytes[24..28], rate, .little);
    std.mem.writeInt(u32, bytes[28..32], rate * 2, .little);
    std.mem.writeInt(u16, bytes[32..34], 2, .little);
    std.mem.writeInt(u16, bytes[34..36], 16, .little);
    @memcpy(bytes[36..40], "data");
    std.mem.writeInt(u32, bytes[40..44], frames * 2, .little);

    for (shaped, 0..) |v, n| std.mem.writeInt(i16, bytes[head + n * 2 ..][0..2], @intFromFloat(v / peak * 0.8 * 32767), .little);

    var m = rl.LoadMusicStreamFromMemory(".wav", bytes.ptr, @intCast(size));

    if (m.frameCount == 0) {
        std.heap.page_allocator.free(bytes);

        return null;
    }

    m.looping = true;
    wind_bytes = bytes;

    return m;
}

fn breeze(level: f32, volume: f32) void {
    const m = wind orelse return;

    if (level < 0.01) {
        if (rl.IsMusicStreamPlaying(m)) rl.PauseMusicStream(m);

        return;
    }

    if (!rl.IsMusicStreamPlaying(m)) rl.PlayMusicStream(m);

    rl.SetMusicPitch(m, speedfx.wind_audio_pitch + level * speedfx.wind_audio_pitch_gain);
    rl.SetMusicVolume(m, std.math.pow(f32, level, speedfx.wind_audio_curve) * speedfx.wind_audio_volume * volume);
    rl.UpdateMusicStream(m);
}

fn honk(g: *const Game, dt: f32) void {
    for (g.vehicles, 0..) |v, i| {
        mem.horn_cd[i] = @max(0, mem.horn_cd[i] - dt);

        if (!driving.honking[i] or !v.alive() or mem.horn_cd[i] > 0) continue;

        mem.horn_cd[i] = 0.42;

        if (driving.seat == i) near(.horn, 0.14, 0) else at(.horn, v.center(), 0.16, 30, 0);
    }
}

fn unloadBank(b: *Bank) void {
    if (b.count == 0) return;

    for (b.sounds[b.takes..b.count]) |copy| rl.UnloadSoundAlias(copy);

    for (b.sounds[0..b.takes]) |base| rl.UnloadSound(base);

    b.* = .{};
}

pub fn deinit() void {
    if (loader) |t| t.join();

    loader = null;
    courtaudio.deinit();
    soundrec.save();

    if (!ready.load(.acquire)) return;

    for (&banks) |*b| unloadBank(b);

    for (allLoops()) |maybe| {
        if (maybe) |m| rl.UnloadMusicStream(m);
    }

    for (&synth_bytes) |*b| {
        if (b.*) |bytes| std.heap.page_allocator.free(bytes);

        b.* = null;
    }

    if (wind_bytes) |b| std.heap.page_allocator.free(b);

    wind_bytes = null;
    bot_engines = @splat(null);

    own_kind = null;

    inline for (.{ &engine, &own_engine, &tank_engine, &wind, &nitro_loop, &scrape_loop, &drone_whine, &drone_other, &drone_high, &drone_air, &drone_birds, &drone_field, &rain_loop, &water_loop, &jet_loop, &jet_other, &missile_loop, &tyre_loop, &gravel_loop }) |slot| slot.* = null;

    rl.DetachAudioMixedProcessor(limiter);
    rl.CloseAudioDevice();
    ready.store(false, .release);
}

fn rand() f32 {
    return rng.random().float(f32);
}

fn emit(c: Clip, volume: f32, pitch: f32, pan: f32) void {
    voice(c, .own, volume, pitch, pan);
}

fn voice(c: Clip, want: Lane, volume: f32, pitch: f32, pan: f32) void {
    if (!ready.load(.acquire) or volume <= 0.005) return;

    const bank = &banks[@backingInt(c)];

    if (bank.count == 0) return;

    const lane: Lane = if (bank.own == 0) .world else if (bank.own >= bank.count) .own else want;
    const l = @backingInt(lane);
    const first: u8 = if (lane == .own) 0 else bank.own;
    const size: u8 = if (lane == .own) @min(bank.own, bank.count) else bank.count - bank.own;
    const now = soundrec.time();

    if (now - bank.last[l] < 0.025) return;

    bank.last[l] = now;

    if (soundrec.on) std.debug.print("VOICE t={d:.3} {s} vol={d:.3} pitch={d:.2} pan={d:.2}\n", .{ soundrec.now(), @tagName(c), volume * trim(c), pitch, pan });

    var pick = first;

    for (first..first + size) |k| {
        if (bank.busy[k] < bank.busy[pick]) pick = @intCast(k);
    }

    const level = std.math.clamp(volume * trim(c), 0, 2);
    const ends = now + bank.length / @max(pitch, 0.1);

    if (want == .world and !crowded(now, ends, level)) return;

    bank.busy[pick] = ends;

    const s = bank.sounds[pick];

    rl.SetSoundVolume(s, level);
    rl.SetSoundPitch(s, pitch);
    rl.SetSoundPan(s, std.math.clamp(pan, -1, 1));
    rl.PlaySound(s);
}

fn crowded(now: f64, ends: f64, level: f32) bool {
    var oldest: usize = 0;

    for (crowd, 0..) |until, k| {
        if (until < crowd[oldest]) oldest = k;
    }

    if (crowd[oldest] > now and level < crowd_floor) return false;

    crowd[oldest] = ends;

    return true;
}

fn under(volume: f32) f32 {
    const since = soundrec.time() - own_shot;

    return if (since < 0.16) volume * 0.68 else volume;
}

fn at(c: Clip, pos: Vec3, volume: f32, reach: f32, vary: f32) void {
    const to = pos.sub(listener.pos);
    const d = to.length();

    if (d > reach * 6) return;

    const fall = 1 / (1 + (d / reach) * (d / reach));
    const pan = if (d > 0.5) to.scale(1 / d).dot(listener.right) * 0.75 else 0;
    const pitch = 1 + (rand() - 0.5) * vary;

    emit(c, volume * fall * settings.volume(.sfx), pitch, pan);
}

pub fn waterSplash(position: Vec3, strength: f32) void {
    if (!ready.load(.acquire)) return;
    const k = shared.math.clamp01(strength);
    const to = position.sub(listener.pos);
    const distance = to.length();
    const pan = to.dot(listener.right) / @max(1, distance) * 0.72;
    const range = 3.5 + 5.5 * k;
    const fall = 1 / (1 + distance * distance / (range * range));
    const pitch = 1.25 - 0.44 * k + (rand() - 0.5) * 0.20;
    emit(.water_splash, settings.volume(.sfx) * fall * (0.18 + 0.64 * k), pitch, pan);
}

fn near(c: Clip, volume: f32, vary: f32) void {
    emit(c, volume * settings.volume(.sfx), 1 + (rand() - 0.5) * vary, 0);
}

pub fn cue(c: Clip, pos: ?Vec3, volume: f32, pitch: f32) void {
    if (dronemode.active and logging()) std.debug.print("AUDIO cue {s} vol={d:.2} pitch={d:.2} dist={d:.1}\n", .{ @tagName(c), volume, pitch, if (pos) |p| p.sub(dronemode.state.pos).length() else 0 });

    const p = pos orelse return emit(c, volume * settings.volume(.sfx), pitch * (1 + (rand() - 0.5) * 0.04), 0);
    const to = p.sub(listener.pos);
    const d = to.length();

    if (d > 90) return;

    const pan = if (d > 0.5) to.scale(1 / d).dot(listener.right) * 0.75 else 0;

    emit(c, volume * settings.volume(.sfx) / (1 + (d / 14) * (d / 14)), pitch * (1 + (rand() - 0.5) * 0.06), pan);
}

fn variant() [2]f32 {
    const k = (last_variant + 1 + rng.random().uintLessThan(usize, variants.len - 1)) % variants.len;

    last_variant = k;

    return variants[k];
}

fn shot(c: Clip, volume: f32) void {
    const v = variant();

    own_shot = soundrec.time();
    emit(c, volume * v[1] * settings.volume(.sfx), v[0] + (rand() - 0.5) * 0.015, 0);
}

fn shotAt(c: Clip, pos: Vec3, volume: f32) void {
    const to = pos.sub(listener.pos);
    const d = to.length();

    if (d > 260) return;

    const pan = if (d > 0.5) to.scale(1 / d).dot(listener.right) * 0.75 else 0;
    const v = variant();
    const pitch = v[0] + (rand() - 0.5) * 0.03;
    const level = under(volume) * v[1] * settings.volume(.sfx);
    const far = smooth01((d - 5) / 40) * std.math.pi / 2;

    voice(c, .world, level / (1 + d / 15) * @cos(far), pitch, pan);

    if (farClip(c)) |f| voice(f, .world, level / (1 + d / 25) * @sin(far), pitch, pan * 0.6);
}

fn smooth01(v: f32) f32 {
    const k = math01(v);

    return k * k * (3 - 2 * k);
}

fn farClip(c: Clip) ?Clip {
    for (weapon_reports) |r| {
        if (r.near == c) return r.far;
    }

    return null;
}

pub fn ui(kind: Ui) void {
    const c: Clip = switch (kind) {
        .hover => .ui_hover,
        .click => .ui_click,
        .back => .ui_back,
        .toast => .ui_toast,
        .err => .ui_error,
    };

    if (ready.load(.acquire) and (kind == .toast or kind == .back or kind == .err)) halt(.ui_click);

    emit(c, settings.volume(.ui), 1, 0);
}

fn gunClip(weapon: u8) Clip {
    return weapon_reports[weapon].near;
}

fn bladeClip(weapon: u8) Clip {
    return if (weapon < weapons.count and weapons.isMelee(weapons.specs[weapon])) gunClip(weapon) else swingClip();
}

fn bladeHit(swung: Clip) Clip {
    return switch (swung) {
        .swing_edge => .hit_edge,
        .swing_machete => .hit_machete,
        .swing_scimitar => .hit_scimitar,
        else => .slash,
    };
}

const Cue = struct { t: f32, clip: Clip, volume: f32 = 1 };

const wheelgun = weapons.indexOf("Wheelgun");

fn revolverCues(empty: bool, buf: *[8]Cue) []const Cue {
    const k: f32 = if (empty) 0.86 else 1;
    const steps = [_]Cue{
        .{ .t = 0.13, .clip = .rev_open },
        .{ .t = 0.37, .clip = .rev_load },
        .{ .t = 0.46, .clip = .rev_load, .volume = 0.85 },
        .{ .t = 0.55, .clip = .rev_load },
        .{ .t = 0.64, .clip = .rev_close },
    };

    for (steps, buf[0..steps.len]) |step, *c| c.* = .{ .t = step.t * k, .clip = step.clip, .volume = step.volume };

    if (!empty) return buf[0..steps.len];

    buf[steps.len] = .{ .t = 0.86 + 0.14 * 0.3, .clip = .rev_cock };

    return buf[0 .. steps.len + 1];
}

fn cellCues(weapon: u8, buf: *[8]Cue) []const Cue {
    if (weapons.specs[weapon].cooling > 0) {
        buf[0] = .{ .t = 0.04, .clip = .vent };
        buf[1] = .{ .t = 0.93, .clip = .cell_ready };

        return buf[0..2];
    }

    const steps = [2]f32{ 0.2, 0.67 };

    buf[0] = .{ .t = steps[0], .clip = .cell_out };
    buf[1] = .{ .t = steps[1], .clip = .cell_in };
    buf[2] = .{ .t = 0.9, .clip = .cell_ready };

    return buf[0..3];
}

fn lead(c: Clip) f32 {
    return switch (c) {
        .bolt_open => 0.08,
        .bolt_close => 0.06,
        .rocket_in => 0.078,
        .rocket_seat, .shell, .pump => 0.034,
        .mag_slap, .slide, .pistol_out => 0.025,
        .mag_in, .pistol_in, .charge, .cell_in => 0.014,
        else => 0,
    };
}

fn reloadCues(weapon: u8, kind: reload.Kind, empty: bool, shells: u16, total: f32, buf: *[8]Cue) []const Cue {
    const cues = contacts(weapon, kind, empty, shells, buf);

    for (buf[0..cues.len]) |*c| c.t = @max(0.001, c.t - lead(c.clip) / @max(total, 0.05));

    return cues;
}

fn contacts(weapon: u8, kind: reload.Kind, empty: bool, shells: u16, buf: *[8]Cue) []const Cue {
    if (weapon == wheelgun and kind == .pistol) return revolverCues(empty, buf);

    if (energy.of(weapon) != null) return cellCues(weapon, buf);

    var n: usize = 0;

    switch (kind) {
        .mag => {
            const k: f32 = if (empty) 0.84 else 1;

            buf[0] = .{ .t = 0.22 * k, .clip = .mag_out };
            buf[1] = .{ .t = 0.67 * k, .clip = .mag_in };
            buf[2] = .{ .t = 0.73 * k, .clip = .mag_slap };
            n = 3;

            if (empty) {
                buf[3] = .{ .t = 0.84 + 0.16 * 0.45, .clip = .charge };
                n = 4;
            }
        },
        .pistol => {
            const k: f32 = if (empty) 0.86 else 1;

            buf[0] = .{ .t = 0.24 * k, .clip = .pistol_out };
            buf[1] = .{ .t = 0.69 * k, .clip = .pistol_in };
            n = 2;

            if (empty) {
                buf[2] = .{ .t = 0.86 + 0.14 * 0.3, .clip = .slide };
                n = 3;
            }
        },
        .shells => {
            const count = @min(@max(shells, 1), 4);
            const span: f32 = 0.68;

            while (n < count) : (n += 1) {
                const slot = (@as(f32, @floatFromInt(n)) + 0.5) / @as(f32, @floatFromInt(count));

                buf[n] = .{ .t = 0.12 + slot * span, .clip = .shell };
            }

            buf[n] = .{ .t = 0.82, .clip = .pump };
            n += 1;
        },
        .rocket => {
            buf[0] = .{ .t = 0.58, .clip = .rocket_in };
            buf[1] = .{ .t = 0.73, .clip = .rocket_seat };
            n = 2;
        },
        .bolt => {
            buf[0] = .{ .t = 0.4, .clip = .bolt_open };
            buf[1] = .{ .t = 0.63, .clip = .bolt_close };
            n = 2;
        },
        .single => {
            buf[0] = .{ .t = 0.29, .clip = .bolt_open };
            buf[1] = .{ .t = 0.61, .clip = .shell };
            buf[2] = .{ .t = 0.78, .clip = .bolt_close };
            n = 3;
        },
        .simple => {},
    }

    return buf[0..n];
}

fn handPitch(spec: weapons.Spec) f32 {
    return switch (spec.class) {
        .smg => 1.08,
        .lmg, .special => 0.88,
        .dmr, .sniper => 0.95,
        .shotgun => 0.94,
        .pistol => if (spec.damage >= 45) 0.93 else 1,
        else => 1,
    };
}

fn playCues(weapon: u8, kind: reload.Kind, empty: bool, shells: u16, total: f32, from: f32, to: f32, pitch: f32) void {
    var buf: [8]Cue = undefined;

    for (reloadCues(weapon, kind, empty, shells, total, &buf)) |c| {
        if (c.t > from and c.t <= to) {
            handFeel(c.clip);
            emit(c.clip, c.volume * settings.volume(.sfx), pitch * (1 + (rand() - 0.5) * 0.04), 0);
        }
    }
}

fn handFeel(c: Clip) void {
    const kind: haptics.Kind = switch (c) {
        .mag_out, .pistol_out, .rev_open => .mag_out,
        .mag_in, .pistol_in, .cell_in => .mag_in,
        .cell_out => .mag_out,
        .mag_slap, .rev_close => .mag_slap,
        .charge => .charge,
        .slide, .rev_cock => .slide,
        .shell, .rev_load => .shell,
        .pump => .pump,
        .bolt_open => .bolt_open,
        .bolt_close => .bolt_close,
        .rocket_in => .rocket_in,
        .rocket_seat => .rocket_seat,
        else => return,
    };

    haptics.play(kind, 1);
}

fn reloadSounds(g: *const Game) void {
    const a = g.arsenal;
    const held = a.current();
    const spec = weapons.specs[held.weapon];

    if (a.reloading > 0) {
        if (mem.reload_t < 0 or held.weapon != mem.weapon or a.active != mem.slot) {
            mem.reload_t = 0;
            mem.reload_total = @max(a.reloading, 0.05);
            mem.reload_kind = reload.kind(spec, gunmag.found[held.weapon]);
            mem.reload_empty = held.mag == 0;
            mem.reload_shells = spec.mag -| held.mag;
            mem.reload_pitch = handPitch(spec);
        }

        const t = math01(1 - a.reloading / mem.reload_total);

        playCues(held.weapon, mem.reload_kind, mem.reload_empty, mem.reload_shells, mem.reload_total, mem.reload_t, t, mem.reload_pitch);
        mem.reload_t = t;
    } else {
        mem.reload_t = -1;
    }

    if (reload.boltAction(spec) and !weapons.singleShot(spec) and a.reloading <= 0 and a.cooldown > 0) {
        if (mem.bolt_t < 0 or a.cooldown > mem.bolt_cooldown + 0.001) mem.bolt_t = 0;

        const t = sniper.boltAt(spec.interval - a.cooldown);

        playCues(held.weapon, .bolt, false, 0, sniper.bolt_len, mem.bolt_t, t, 1);
        mem.bolt_t = t;
    } else {
        mem.bolt_t = -1;
    }

    mem.bolt_cooldown = a.cooldown;
}

fn swingClip() Clip {
    return @fromBackingInt(@intCast(@backingInt(Clip.swing1) + rng.random().uintLessThan(u8, 4)));
}

fn clashClip() Clip {
    return @fromBackingInt(@intCast(@backingInt(Clip.clash1) + rng.random().uintLessThan(u8, 4)));
}

const Surface = enum { stone, sand, snow, grass, wood, metal };

fn numbered(stone: bool, left: bool) Clip {
    const base: u8 = if (stone) @backingInt(Clip.step_stone_L1) else @backingInt(Clip.step_sand_L1);

    return @fromBackingInt(@intCast(base + (if (left) @as(u8, 0) else 3) + rng.random().uintLessThan(u8, 3)));
}

fn stepClip(on: Surface, left: bool) Clip {
    return switch (on) {
        .stone => numbered(true, left),
        .sand => numbered(false, left),
        .snow => .step_snow,
        .grass => .step_grass,
        .wood => .step_wood,
        .metal => .step_metal,
    };
}

pub fn swordPlant(feet: Vec3, left: bool, weight: f32) void {
    if (!ready.load(.acquire)) return;
    if (terrain.waterSurface(feet.x, feet.z)) |surface| {
        if (feet.y <= surface + 0.035) return waterSplash(feet, 0.4 * weight);
    }
    const on = surfaceAt(feet);
    at(.sword_plant, feet, 0.72 * weight, 8, 0.09);
    at(stepClip(on, left), feet, 0.21 * weight, 7, 0.08);
}

fn hitClip(on: Surface) Clip {
    return switch (on) {
        .stone => .hit_stone,
        .metal => .hit_metal,
        .wood => .hit_wood,
        .sand, .snow, .grass => numbered(false, rand() < 0.5),
    };
}

fn builtOf(lift: f32) Surface {
    return switch (terrain.current) {
        .alpine, .forest => .wood,
        .construction => if (lift > 1.6) .metal else .stone,
        else => .stone,
    };
}

pub fn surfaceAt(p: Vec3) Surface {
    const lift = p.y - terrain.height(p.x, p.z);

    if (lift > 0.12) return builtOf(lift);

    const def = shared.maps.current() orelse return if (terrain.onRoad(p.x, p.z)) .stone else .sand;
    const tone = def.ground(p.x, p.z);

    return groundOf(terrain.current, .{ @floatFromInt(tone[0]), @floatFromInt(tone[1]), @floatFromInt(tone[2]) });
}

fn groundOf(map: terrain.Map, tone: [3]f32) Surface {
    const r, const g, const b = tone;

    if (g >= r * 0.965 and g > b * 1.08) return .grass;

    if (map == .alpine and @min(r, g, b) > 120) return .snow;

    if (@max(r, g, b) - @min(r, g, b) < 0.1 * @max(r, g, b)) return .stone;

    return .sand;
}

var audio_held = false;

pub fn hold(on: bool) void {
    if (on == audio_held) return;

    audio_held = on;
    courtaudio.hold(on);

    if (!ready.load(.acquire)) return;

    for (&banks) |*bank| {
        for (bank.sounds[0..bank.count]) |s| {
            if (on) {
                if (rl.IsSoundPlaying(s)) rl.PauseSound(s);
            } else rl.ResumeSound(s);
        }
    }

    for (allLoops()) |loop_stream| {
        const m = loop_stream orelse continue;

        if (on) {
            if (rl.IsMusicStreamPlaying(m)) rl.PauseMusicStream(m);
        } else rl.ResumeMusicStream(m);
    }
}

var drone_log_t: f32 = 0;
var rec_time: f32 = 0;

fn droneLog(g: *const Game, dt: f32) void {
    drone_log_t += dt;

    if (drone_log_t < 0.5) return;

    drone_log_t = 0;

    const d = dronesound.mix(0.5);

    std.debug.print("AUDIO t={d:.1} motor pitch={d:.2} vol={d:.2} high={d:.2} other pitch={d:.2} vol={d:.2} wind={d:.2} birds={d:.2} field={d:.2}\n", .{ g.time, d.pitch, d.motor, d.high, d.other_pitch, d.other, d.wind, d.birds, d.field });
}

pub fn update(g: *const Game, dt: f32) void {
    if (ready.load(.acquire)) soundrec.pace(g.time - rec_time);

    rec_time = g.time;
    @import("pointshud.zig").listen();

    const began = soundrec.start();
    defer soundrec.finish(began);

    driveModel(g, dt);

    if (dronemode.active and logging()) droneLog(g, dt);

    if (!ready.load(.acquire)) {
        reloadSounds(g);
        mem.slot = g.arsenal.active;
        mem.weapon = g.arsenal.current().weapon;

        if (g.racing) fightReload();

        return;
    }

    layer(rain_loop, rainfall, rain_gain * settings.volume(.sfx), 1);

    const v = g.view();

    const moved = v.eye.sub(listener.pos).scale(1 / @max(dt, 1e-3));

    listener_vel = if (moved.length() < 500) listener_vel.lerp(moved, 1 - @exp(-10 * dt)) else .{};
    listener = .{ .pos = v.eye, .right = v.right };
    courtaudio.update(v.eye, v.right);

    const sword = @import("swordmode.zig").active();
    if (!sword) player(g);
    launchers();
    flyby(dt);
    motor(spinning(g));
    if (!sword) bots(g);
    blasts(g, dt);
    projectiles(g);
    parries(g);
    if (!sword) melee(g);
    feed(g);
    strikes(g, dt);
    milestones(g);
    vehicles(g, dt);

    if (g.racing) fightReload();
}

fn spinning(g: *const Game) f32 {
    if (g.racing) {
        const f = fight_state.fighter(shared.race.player_slot);

        return if (f.tool.gun() and shared.brawl.gunSpec(f.tool).spinup > 0) f.spin else 0;
    }

    const a = g.arsenal;

    return if (weapons.specs[a.current().weapon].spinup > 0) a.spin else 0;
}

fn motor(spin: f32) void {
    if (spin > mem.spin and (mem.spin <= 0 or mem.spin_falling)) {
        halt(.spin_down);
        near(.spin_up, 0.8, 0.03);
        mem.spin_falling = false;
    }

    if (spin < mem.spin and !mem.spin_falling) {
        halt(.spin_up);
        near(.spin_down, 0.8, 0.03);
        mem.spin_falling = true;
    }

    mem.spin = spin;
}

fn halt(c: Clip) void {
    const bank = &banks[@backingInt(c)];

    for (bank.sounds[0..bank.count]) |s| rl.StopSound(s);
}

pub fn fight(e: shared.brawl.Event) void {
    const player_slot = shared.race.player_slot;
    const mine = e.from == player_slot;
    const me = e.to == player_slot;
    const heft: f32 = switch (e.tool) {
        .fists => 1.35,
        .sword => 1.12,
        .chain => 1.05,
        .bat => 0.98,
        .axe => 0.82,
        .hammer => 0.72,
        else => 1,
    };

    switch (e.kind) {
        .whoosh => {
            const clip: Clip = switch (e.tool) {
                .sword => .swing_scimitar,
                .chain => .swing_chain,
                .axe => .swing_machete,
                else => swingClip(),
            };
            const pitch: f32 = if (e.amount > 0) 0.84 else switch (e.tool) {
                .sword, .chain => 1,
                .axe => 0.84,
                else => heft,
            };

            if (mine) emit(clip, 0.7 * settings.volume(.sfx), pitch * (1 + (rand() - 0.5) * 0.06), 0) else at(clip, e.at, 0.55, 7, 0.1);
        },
        .grab => at(.grab, e.at, 0.55, 8, 0.1),
        .choke => {
            at(.grab, e.at, 0.55, 9, 0.2);

            if (me) near(.hurt, 0.35, 0.2) else at(.bot_hit, e.at, 0.4, 9, 0.2);
        },
        .slam => {
            at(.kick, e.at, 1, 13, 0.08);
            at(.crash_metal, e.at, 0.6, 12, 0.1);
        },
        .escape => at(.thwack, e.at, 0.7, 10, 0.1),
        .hit => {
            switch (e.tool) {
                .fists => at(.punch, e.at, 1, 10, 0.12),
                .bat => at(.thwack, e.at, 1, 12, 0.1),
                .chain => at(.hit_chain, e.at, 1, 12, 0.1),
                .sword => at(.hit_scimitar, e.at, 1, 12, 0.1),
                .axe => {
                    at(.hit_machete, e.at, 1, 12, 0.08);
                    at(.thwack, e.at, 0.6, 12, 0.08);
                },
                .hammer => {
                    at(.kick, e.at, 1, 13, 0.08);
                    at(.parry, e.at, 0.7, 12, 0.08);
                },
                else => {},
            }

            if (me) near(.hurt, 0.7, 0.12);
        },
        .impact => {
            at(.kick, e.at, 1, 11, 0.1);
            at(.crash_metal, e.at, 0.3, 10, 0.2);

            if (me) near(.hurt, 0.55, 0.12);
        },
        .throw => {
            at(.kick, e.at, 0.9, 12, 0.08);
            at(swingClip(), e.at, 0.7, 9, 0.1);
        },
        .shot => {
            const clip = gunClip(e.tool.weapon());
            const level: f32 = if (shared.brawl.gunSpec(e.tool).interval < 0.1) 0.8 else 0.9;

            if (mine) shot(clip, level) else shotAt(clip, e.at, level);

            if (e.to == shared.brawl.none) return;

            if (me) near(.hurt, 0.6, 0.12) else at(.bot_hit, e.dir, 0.8, 18, 0.15);

            at(.hit_metal, e.dir, 0.55, 16, 0.2);
        },
        .pellet => {},
        .rocket => if (mine) shot(.gun_boomer, 1) else shotAt(.gun_boomer, e.at, 1),
        .blast => {
            at(.boom_big, e.at, 1, 48, 0.08);
            at(.fire_blast, e.at, 0.7, 36, 0.1);
        },
        .wrecked => {
            at(.crash_metal, e.at, 0.7, 26, 0.12);

            if (mine and !me) near(.headshot, 0.8, 0);
        },
        .tyre => {
            at(.tyre_hiss, e.at, 1, 22, 0.1);
            at(.land, e.at, 0.9, 16, 0.12);

            if (me) near(.tyre_hiss, 0.8, 0.05);
        },
        .knockout => {
            at(.crash_metal, e.at, 1, 16, 0.08);
            at(.kick, e.at, 0.8, 14, 0.1);
            at(.bot_down, e.at, 0.7, 14, 0.1);

            if (mine) near(.headshot, 0.9, 0);
        },
        .pickup => if (mine) near(.pickup, 1, 0.05) else at(.pickup, e.at, 0.5, 9, 0.1),
        .block => {
            at(.parry, e.at, 1, 12, 0.06);
            at(clashClip(), e.at, 0.8, 12, 0.1);
        },
        .swing, .kick, .disarm, .miss => {},
    }
}

pub fn reinflate(pos: Vec3, mine: bool) void {
    if (mine) near(.tyre_pop, 0.9, 0.08) else at(.tyre_pop, pos, 0.8, 14, 0.12);
}

pub fn tumbled(pos: Vec3, force: f32) void {
    at(.land, pos, std.math.clamp(force, 0.3, 1), 12, 0.15);
}

fn fightReload() void {
    const f = fight_state.fighter(shared.race.player_slot);

    if (!f.tool.gun()) {
        mem.fight_reload = 0;

        return;
    }

    const weapon = f.tool.weapon();
    const spec = weapons.specs[weapon];
    const stats = shared.brawl.gunSpec(f.tool);
    const working = f.reload > 0;

    if (!working and (!reload.boltAction(spec) or f.shot <= 0 or f.mags[weapon] == 0)) {
        mem.fight_reload = 0;

        return;
    }

    const t = math01(1 - if (working) f.reload / stats.reload else f.shot / stats.interval);
    const kind = if (working) reload.kind(spec, gunmag.found[weapon]) else reload.Kind.bolt;
    var buf: [8]Cue = undefined;

    for (reloadCues(@intCast(weapon), kind, f.mags[weapon] == 0, stats.mag -| f.mags[weapon], if (working) stats.reload else stats.interval, &buf)) |c| {
        if (c.t > mem.fight_reload and c.t <= t) {
            handFeel(c.clip);
            near(c.clip, 0.85, 0.05);
        }
    }

    mem.fight_reload = t;
}

fn flyby(dt: f32) void {
    const found = @import("launchfx.zig").loudest(listener.pos);
    const level = if (found) |f| f.level else 0;

    missile_level = eased(missile_level, level, dt, 22, 5);

    if (found) |f| {
        const to = listener.pos.sub(f.at);
        const closing = f.vel.sub(listener_vel).dot(to) / @max(1, to.length());
        const pitch = std.math.clamp(340 / (340 - std.math.clamp(closing, -420, 170)), 0.5, 2);

        missile_pitch += (pitch * f.tone - missile_pitch) * (1 - @exp(-14 * dt));

        if (missile_loop) |m| rl.SetMusicPan(m, side(f.at));
    }

    layer(missile_loop, missile_level, missile_gain * settings.volume(.sfx), missile_pitch);
}

const missile_gain: f32 = 0.95;

fn launchers() void {
    const carguns = @import("carguns.zig");
    const fresh = @min(carguns.cue_count -% mem.car_cues, carguns.cues.len);

    for (0..fresh) |k| {
        const c = carguns.cues[(carguns.cue_count -% fresh +% @as(u32, @intCast(k))) % carguns.cues.len];
        const clip: Clip = if (c.missile) .gun_boomer else .gun_chatter;
        const loud: f32 = if (c.missile) 0.9 else 0.45;

        if (c.own) shot(clip, loud) else shotAt(clip, c.at, loud);
    }

    mem.car_cues = carguns.cue_count;
}

fn player(g: *const Game) void {
    const a = g.arsenal;
    const held = a.current();
    const fired = g.shots -% mem.shots;

    if (fired > 0) {
        const shots = @min(fired, 3);
        const c = gunClip(held.weapon);
        var k: u8 = 0;

        while (k < shots) : (k += 1) shot(c, 1);

        if (held.mag == 0 and weapons.specs[held.weapon].mag > 1) mem.dry_t = 0.07;
    }

    const reloading = a.reloading > 0;

    reloadSounds(g);

    const switching = a.switching > 0;

    if (switching and !mem.switching) near(.swap, 0.6, 0.05);

    mem.slot = a.active;
    mem.weapon = held.weapon;
    mem.shots = g.shots;
    mem.reloading = reloading;
    mem.switching = switching;

    if (driving.driving()) {
        mem.grounded = true;
        mem.fall = 0;
    } else {
        const step: i64 = @intFromFloat(@floor(g.bob / std.math.pi));
        const feet = g.player.pos;

        const footfall = g.player.grounded and step != mem.bob_step;
        const landing = g.player.grounded and !mem.grounded and mem.fall < -4;
        if (footfall or landing) {
            const wet = if (terrain.waterSurface(feet.x, feet.z)) |surface| feet.y <= surface + 0.035 else false;
            const on = surfaceAt(feet);

            if (!wet and footfall) near(stepClip(on, @mod(step, 2) == 0), 0.5, 0.12);

            if (!wet and landing) {
                const force = std.math.clamp(-mem.fall / 14, 0.3, 1);

                near(.land, force, 0.08);
                near(stepClip(on, true), 0.4 + 0.4 * force, 0.1);
            }
        }

        mem.bob_step = step;

        if (g.player.walls > mem.walls or (mem.grounded and !g.player.grounded and g.player.vel.y > 2)) near(.jump, 0.55, 0.1);

        if (g.player.slide) {
            const pace = std.math.clamp(g.player.vel.flatLength() / 11, 0, 1);

            if (!mem.slide) near(.land, 0.45, 0.08);

            if (!mem.slide or @abs(g.time - mem.scuff) > 0.085) {
                emit(stepClip(surfaceAt(feet), @mod(@floor(g.time * 12), 2) == 0), 0.42 * pace * settings.volume(.sfx), 0.62 + 0.16 * pace, 0);
                mem.scuff = g.time;
            }
        }

        mem.slide = g.player.slide;
        mem.walls = g.player.walls;

        if (g.player.boost and !mem.boost) padWhoosh(null);

        mem.grounded = g.player.grounded;
        mem.fall = g.player.vel.y;
        mem.boost = g.player.boost;
    }

    if (g.hit_marker > mem.hit_marker + 0.01) {
        if (g.hit_kill) near(.headshot, 1, 0) else near(.hitmark, 1, 0.05);
    }

    mem.hit_marker = g.hit_marker;

    if (g.hurt_flash > mem.hurt_flash + 0.05) near(.hurt, 0.8, 0.1);

    mem.hurt_flash = g.hurt_flash;

    if (g.dead > 0 and !mem.dead) emit(.bot_down, 0.95 * settings.volume(.sfx), 0.8, 0);

    mem.dead = g.dead > 0;
}

fn bots(g: *const Game) void {
    for (g.bots.items, 0..) |b, i| {
        strides(b, i);

        if (!b.active) {
            mem.bot_dead[i] = -1;
            mem.bot_shot[i] = 0;
            mem.bot_hp[i] = 0;
            mem.bot_swing[i] = -1;

            continue;
        }

        const chest = b.chest();

        if (b.shot > mem.bot_shot[i] + 0.01) {
            const c = gunClip(b.weapon);

            shotAt(c, chest, 0.8);
        }

        const machine = shared.robots.kindOf(b.look) != null;

        if (!machine and b.dead < 0 and b.hp < mem.bot_hp[i] - 0.5) at(.bot_hit, chest, 0.6, 14, 0.15);

        if (!machine and b.dead >= 0 and mem.bot_dead[i] < 0) at(.bot_down, b.body.pos, 0.8, 16, 0.1);

        if (b.swing >= 0 and mem.bot_swing[i] < 0) at(bladeClip(b.weapon), chest, 0.7, 10, 0.15);

        mem.bot_shot[i] = b.shot;
        mem.bot_hp[i] = b.hp;
        mem.bot_dead[i] = b.dead;
        mem.bot_swing[i] = b.swing;

        if (b.body.boost and !mem.bot_boost[i]) padWhoosh(b.body.pos);

        mem.bot_boost[i] = b.body.boost;
    }
}

fn strides(b: game_mod.Bot, i: usize) void {
    const moved = b.body.pos.sub(mem.bot_pos[i]).flatLength();

    mem.bot_pos[i] = b.body.pos;

    if (!b.active or b.dead >= 0 or b.riding or !b.body.grounded or moved > 1.5) {
        mem.bot_stride[i] = 0;
        mem.bot_reload[i] = 0;

        return;
    }

    if (b.reload > 0 and mem.bot_reload[i] <= 0) at(.mag_out, b.chest(), 0.5, 5, 0.1);

    if (b.reload <= 0 and mem.bot_reload[i] > 0) at(.mag_in, b.chest(), 0.5, 5, 0.1);

    mem.bot_reload[i] = b.reload;
    mem.bot_stride[i] += moved;

    const machine = shared.robots.kindOf(b.look);
    const stride: f32 = if (machine) |kind| switch (kind) {
        .trooper => 1.7,
        .heavy => 1.5,
        .runner => 1.55,
    } else 1.85;

    if (mem.bot_stride[i] < stride) return;

    mem.bot_stride[i] = 0;

    if (b.body.pos.distance(listener.pos) > 32) return;

    if (terrain.waterSurface(b.body.pos.x, b.body.pos.z)) |surface| {
        if (b.body.pos.y <= surface + 0.035) return;
    }

    const c = stepClip(surfaceAt(b.body.pos), rand() < 0.5);

    if (machine) |kind| {
        at(c, b.body.pos, under(0.6), 8, 0.12);

        return switch (kind) {
            .trooper => at(.robot_step, b.body.pos, 0.5, 9, 0.12),
            .heavy => at(.robot_stomp, b.body.pos, 0.95, 13, 0.1),
            .runner => cue(.robot_step, b.body.pos, 0.42, 1.3),
        };
    }

    at(c, b.body.pos, under(0.85), 8, 0.12);
}

fn padWhoosh(pos: ?Vec3) void {
    cue(.nitro, pos, 0.42, 1.3);
    cue(.swing1, pos, 0.8, 0.58);
    cue(.bounce, pos, 0.35, 0.72);
}

const Echo = struct { pos: Vec3 = .{}, loud: f32 = 0, fire: bool = false, wait: f32 = -1 };

var echoes: [16]Echo = @splat(.{});

fn bang(pos: Vec3, loud: f32, fire: bool) void {
    const far = pos.distance(listener.pos);

    if (loud >= 5) {
        at(.boom_big, pos, 1, 48 + 5 * loud, 0.1);
        at(.boom1, pos, 0.7, 30, 0.1);

        if (far < 90) at(.fire_blast, pos, 0.5, 30, 0.14);
    } else if (fire) at(.fire_blast, pos, 1, 30, 0.1) else at(if (rand() < 0.5) .boom1 else .boom2, pos, 1, 35, 0.12);
}

fn rollIn(dt: f32) void {
    for (&echoes) |*e| {
        if (e.wait < 0) continue;

        e.wait -= dt;

        if (e.wait < 0) bang(e.pos, e.loud, e.fire);
    }
}

fn blasts(g: *const Game, dt: f32) void {
    rollIn(dt);

    for (g.explosions.items, 0..) |e, i| {
        const sounding = e.active and !e.waiting();
        const fresh = sounding and (!mem.blast[i] or e.pos.distance(mem.blast_pos[i]) > 0.01);

        if (fresh and e.radius >= 0.6) {
            if (energy.of(e.gun) != null) {
                at(.boom_big, e.pos, 0.55 + e.radius * 0.09, 45, 0.08);
                at(.boom2, e.pos, 0.75, 35, 0.14);
            } else {
                const late = @max(0, e.pos.distance(listener.pos) - 25) / 343;
                const loud = @max(e.radius, e.loud);

                if (late < 0.03) bang(e.pos, loud, e.fire) else for (&echoes) |*o| {
                    if (o.wait >= 0) continue;

                    o.* = .{ .pos = e.pos, .loud = loud, .fire = e.fire, .wait = late };

                    break;
                }
            }
        }

        mem.blast[i] = sounding;
        mem.blast_pos[i] = e.pos;
    }
}

fn projectiles(g: *const Game) void {
    for (g.projectiles.items, 0..) |p, i| {
        if (p.ball and courtaudio.active()) {
            mem.proj[i] = false;
            continue;
        }
        if (p.active and !mem.proj[i]) {
            switch (p.kind) {
                .fireball => at(.fireball, p.pos, 0.8, 12, 0.1),
                .grenade, .gun => {
                    at(.swing3, p.pos, 0.55, 8, 0.1);
                    at(.dry, p.pos, 0.4, 6, 0.1);
                },
                else => {},
            }
        }

        if (p.active and p.kind == .grenade and mem.proj[i] and mem.proj_vy[i] < -2.5 and p.vel.y > 0.5) at(.bounce, p.pos, 0.6, 10, 0.2);

        mem.proj[i] = p.active;
        mem.proj_vy[i] = p.vel.y;
    }
}

fn strings(n: anytype) void {
    const spot = if (n.own) null else n.at;
    const kind: shared.badminton.Shot = @fromBackingInt(@intCast(n.shot));
    const loud: f32 = if (n.own) 1 else 0.8;

    switch (kind) {
        .smash => {
            cue(.thwack, spot, loud, 0.84 * n.pitch);
            cue(.punch, spot, 0.75 * loud, 1.25 * n.pitch);
            cue(.swing3, spot, 0.6 * loud, 1.2);
        },
        .drive => {
            cue(.thwack, spot, 0.85 * loud, 1.12 * n.pitch);
            cue(.swing1, spot, 0.35 * loud, 1.3);
        },
        .clear, .lift => {
            cue(.thwack, spot, 0.8 * loud, 0.95 * n.pitch);
            cue(.swing2, spot, 0.5 * loud, 0.9);
        },
        .drop => cue(.thwack, spot, 0.42 * loud, 1.36 * n.pitch),
        .net => cue(.thwack, spot, 0.3 * loud, 1.55 * n.pitch),
    }
}

fn parries(g: *const Game) void {
    const s = &g.parry;

    if (s.noted -% mem.parries > s.notes.len) mem.parries = s.noted;

    while (mem.parries != s.noted) : (mem.parries +%= 1) {
        const n = s.notes[mem.parries % s.notes.len];

        if (n.kind == .strings) {
            if (!courtaudio.active()) strings(n);

            continue;
        }

        const c: Clip = switch (n.kind) {
            .swing => .parry_swing,
            .bullet => .parry_bullet,
            .grenade => .parry_grenade,
            .rocket => .parry_rocket,
            .strings => unreachable,
        };
        const level: f32 = switch (n.kind) {
            .swing => 0.32,
            .bullet => 0.7,
            .grenade, .rocket => 0.95,
            .strings => unreachable,
        };

        cue(c, if (n.own) null else n.at, level, n.pitch);
    }
}

fn melee(g: *const Game) void {
    const m = g.melee_state;

    const c = bladeClip(m.weapon);

    if (m.kind != .none and (mem.melee_kind == .none or m.t < mem.melee_t - 0.01)) {
        if (m.kind == .heavy) emit(c, 0.9 * settings.volume(.sfx), 0.82, 0) else near(c, 0.75, 0.1);
    }

    if (m.struck and !mem.melee_struck and g.hit_marker > 0.01) {
        const heavy = m.kind == .heavy;

        emit(bladeHit(c), 0.9 * settings.volume(.sfx), if (heavy) 0.86 else 1 + (rand() - 0.5) * 0.1, 0);
    }

    if (m.cue != .none and (m.cue != mem.cue or m.cue_t > mem.cue_t + 0.01)) {
        switch (m.cue) {
            .parry => near(.parry, 0.9, 0.05),
            .blocked => {
                near(.block, 0.8, 0.1);
                near(clashClip(), 0.45, 0.1);
            },
            .clash => near(clashClip(), 0.9, 0.08),
            .counter => near(.slash, 1, 0.05),
            .staggered => near(.blunt, 0.8, 0.1),
            .none => {},
        }
    }

    mem.melee_kind = m.kind;
    mem.melee_t = m.t;
    mem.melee_struck = m.struck;
    mem.cue = m.cue;
    mem.cue_t = m.cue_t;
}

fn feed(g: *const Game) void {
    for (g.feed.items, 0..) |f, i| {
        if (i >= mem.feed.len) break;

        if (f.active and f.life > mem.feed[i] + 0.01) {
            switch (f.kind) {
                .weapon => near(.pickup, 0.7, 0.05),
                else => {},
            }
        }

        mem.feed[i] = if (f.active) f.life else 0;
    }
}

fn strikes(g: *const Game, dt: f32) void {
    mem.whizz_t = @max(0, mem.whizz_t - dt);

    if (mem.dry_t > 0) {
        mem.dry_t -= dt;

        if (mem.dry_t <= 0) near(.dry, 0.42, 0.05);
    }

    for (g.impacts.items, 0..) |hit, i| {
        const fresh = hit.active and hit.life > mem.impact[i] + 0.01;

        mem.impact[i] = if (hit.active) hit.life else 0;

        if (!fresh or hit.pos.distance(listener.pos) > 60) continue;

        if (terrain.waterSurface(hit.pos.x, hit.pos.z)) |surface| {
            if (hit.pos.y <= surface + 0.025) continue;
        }

        if (energy.of(hit.gun) != null) at(.laser_hit, hit.pos, 0.5, 11, 0.2) else at(hitClip(surfaceAt(hit.pos)), hit.pos, 0.62, 13, 0.25);
    }

    for (g.shards.items, 0..) |pane, i| {
        if (pane.active and pane.life > mem.shard[i] + 0.01) at(.glass_break, pane.pos, 0.9, 16, 0.12);

        mem.shard[i] = if (pane.active) pane.life else 0;
    }

    for (g.tracers.items, 0..) |t, i| {
        const fresh = t.active and t.life > mem.tracer[i] + 0.005;

        mem.tracer[i] = if (t.active) t.life else 0;

        if (fresh) passing(t.from, t.to);
    }
}

fn passing(from: Vec3, to: Vec3) void {
    if (from.distance(listener.pos) < 4) return;

    const way = to.sub(from);
    const len = way.length();

    if (len < 1) return;

    const along = std.math.clamp(listener.pos.sub(from).dot(way) / (len * len), 0, 1);

    if (along >= 0.995 or mem.whizz_t > 0) return;

    const close = from.add(way.scale(along));

    if (close.distance(listener.pos) > 3.2) return;

    at(.whizz, close, under(0.6), 2.4, 0.3);
    mem.whizz_t = 0.07;
}

fn milestones(g: *const Game) void {
    if (g.racing) {
        const me = g.race.racers[race_rules.player_slot];
        const finished = me.finish_place > 0;

        if (finished and !mem.finished) {
            emit(.ui_toast, settings.volume(.sfx), 1, 0);
            emit(.nitro, 0.5 * settings.volume(.sfx), 1.2, 0);
        } else if (me.lap > mem.lap and mem.lap > 0) emit(.ui_toast, 0.8 * settings.volume(.sfx), 1.12, 0);

        mem.finished = finished;
        mem.lap = me.lap;

        return;
    }

    const over = g.match_phase == .results;

    if (over and !mem.results) emit(.ui_toast, settings.volume(.sfx), 0.85, 0);

    mem.results = over;
}

const BotVoice = struct {
    pitch: f32 = 1,
    gain: f32 = 0,
    pos: Vec3 = .{},
};

const Drive = struct {
    active: bool = false,
    engine: enginemodel.Engine = .{},
    nitro: enginemodel.Nitro = .{},
    scrape: enginemodel.Scrape = .{},
    out: enginemodel.Engine.Out = .{},
    nitro_level: f32 = 0,
    nitro_strength: f32 = 1,
    scrape_level: f32 = 0,
    wind_gain: f32 = 0,
    wind_pitch: f32 = 1,
    shifted: bool = false,
    nitro_started: bool = false,
    thump: bool = false,
    hit: f32 = 0,
    landed: ?enginemodel.Landing = null,
    was_countdown: bool = false,
    grounded: bool = true,
    air_time: f32 = 0,
    fall: f32 = 0,
    speed: f32 = 0,
    scraping: bool = false,
    clock: f32 = 0,
    racers: [vehicle.count]enginemodel.Engine = @splat(.{}),
    bot_slot: [ea.bot_voices]u8 = @splat(255),
    bots: [ea.bot_voices]BotVoice = @splat(.{}),
};

var drive: Drive = .{};

fn logging() bool {
    if (audio_log) |on| return on;

    audio_log = std.c.getenv("DF_AUDIOLOG") != null;

    return audio_log.?;
}

fn driveModel(g: *const Game, dt: f32) void {
    const air = @import("air.zig");
    const d = &drive;

    d.shifted = false;
    d.nitro_started = false;
    d.thump = false;
    d.hit = 0;
    d.landed = null;
    d.active = false;

    if (air.flying() or dronemode.active) return;

    const seat = driving.seat orelse {
        d.engine = .{};
        d.nitro = .{};
        d.scrape = .{};
        d.speed = 0;
        d.air_time = 0;
        d.fall = 0;
        d.grounded = true;
        d.scraping = false;

        if (!g.racing) botModel(g, listener.pos, 0.3, dt);

        return;
    };

    const v = g.vehicles[seat];
    const top = @max(v.topSpeed(), 1);
    const speed = @abs(v.speed);
    const frac = speed / top;
    const countdown = g.racing and g.race.phase == .countdown;
    const go = d.was_countdown and !countdown;
    const rev: f32 = if (!g.racing) 0.2 else switch (g.race.phase) {
        .countdown => enginemodel.countdownRev(g.race.countdown, 3),
        .running => if (g.race.canDrive(race_rules.player_slot)) 1 else 0.2,
        .results => 0.2,
    };

    d.active = true;
    d.was_countdown = countdown;
    d.clock += dt;
    d.out = d.engine.step(.{ .speed = speed, .top = top, .grounded = v.grounded, .rev_target = rev, .go = go }, dt);
    d.shifted = d.out.shifted;

    const boost = d.nitro.step(v.boosting, dt);

    d.nitro_level = boost.level;
    d.nitro_strength = d.nitro.strength;
    d.nitro_started = boost.started;
    d.thump = boost.thump;

    if (v.grounded) {
        if (!d.grounded and d.air_time > 0.15) {
            d.landed = enginemodel.landing(d.fall, d.air_time);

            if (d.landed) |l| {
                if (l.big) d.scrape.hit(l.level, true);
            }
        }

        d.air_time = 0;
        d.fall = 0;
    } else {
        d.air_time += dt;
        d.fall = @max(d.fall, -v.vy);
    }

    d.grounded = v.grounded;

    const touching = v.scrape > 0;
    const fresh = touching and !d.scraping;
    const drop = d.speed - speed;

    d.scraping = touching;

    if ((fresh or drop > ea.hit_drop) and d.scrape.hit_cd <= 0 and d.speed > 4) {
        const sev = enginemodel.hitSeverity(drop, v.impact);

        d.hit = enginemodel.hitGain(sev);
        d.scrape.hit(sev, sev > 0.7);
    }

    d.speed = speed;
    d.scrape_level = d.scrape.step(if (touching) 0.15 + 0.35 * math01(frac) else 0, dt);
    d.wind_gain = enginemodel.windGain(frac, v.boosting or v.rush.tier != .off);
    d.wind_pitch = enginemodel.windPitch(frac);

    botModel(g, v.pos, rev, dt);
    logFrame(g, frac, v);
}

fn botModel(g: *const Game, from: Vec3, rev: f32, dt: f32) void {
    const d = &drive;
    var closest: enginemodel.Near = .{};

    for (g.vehicles, 0..) |b, k| {
        if (driving.seat == k or (g.racing and k >= race_rules.racer_count)) continue;

        if (!b.alive() or !b.occupied) continue;

        closest.offer(k, b.pos.distance(from));
    }

    for (&d.bot_slot) |*slot| {
        if (slot.* != 255 and !closest.has(slot.*)) slot.* = 255;
    }

    for (closest.slot) |want| {
        if (want == 255 or std.mem.indexOfScalar(u8, &d.bot_slot, want) != null) continue;

        const free = std.mem.indexOfScalar(u8, &d.bot_slot, 255) orelse break;

        d.bot_slot[free] = want;
        d.racers[want] = .{};
    }

    for (d.bot_slot, 0..) |slot, j| {
        if (slot == 255) {
            d.bots[j].gain = 0;

            continue;
        }

        const b = g.vehicles[slot];
        const out = d.racers[slot].step(.{ .speed = @abs(b.speed), .top = @max(b.topSpeed(), 1), .grounded = b.grounded, .rev_target = rev }, dt);

        d.bots[j] = .{
            .pitch = out.pitch * enginemodel.botDetune(slot) * revvy(b),
            .gain = out.gain * enginemodel.botGain(b.pos.distance(from)),
            .pos = b.pos,
        };
    }
}

fn logFrame(g: *const Game, frac: f32, v: anytype) void {
    if (!logging()) return;

    const d = &drive;
    const heard = d.bot_slot.len - std.mem.count(u8, &d.bot_slot, &.{255});

    std.debug.print("AUDIO t={d:.3} phase={s} speed={d:.2} frac={d:.3} gear={d} pitch={d:.3} gain={d:.3} dip={d} nitro={d:.3} thump={d} wind={d:.3} air={d:.2} scrape={d:.3} hit={d:.3} land={d} grounded={d} bots={d}\n", .{
        d.clock,
        @tagName(g.race.phase),
        @abs(v.speed),
        frac,
        d.out.gear,
        d.out.pitch,
        d.out.gain,
        @intFromBool(d.shifted),
        d.nitro_level,
        @intFromBool(d.thump),
        d.wind_gain,
        d.engine.air,
        d.scrape_level,
        d.hit,
        @intFromBool(d.landed != null),
        @intFromBool(v.grounded),
        heard,
    });
}

fn revvy(v: vehicle.Vehicle) f32 {
    return if (v.twoWheeled()) 1.32 else 1;
}

fn ownEngine(kind: u8) bool {
    if (own_kind == kind) return own_engine != null;

    if (own_engine) |m| {
        rl.StopMusicStream(m);
        rl.UnloadMusicStream(m);
    }

    own_engine = null;
    own_kind = kind;

    if (synth_bytes[own_slot]) |bytes| std.heap.page_allocator.free(bytes);

    synth_bytes[own_slot] = null;

    const tuned = enginevoice.of(kind) orelse return false;
    var buf: [512]u8 = undefined;

    own_engine = memoryLoop(pcmLoop(&buf, tuned.file, own_slot));

    return own_engine != null;
}

fn driveVoices(v: vehicle.Vehicle, vol: f32, dt: f32) void {
    const d = &drive;

    bed.engine = @min(1, bed.engine + dt / 0.18);
    const own = ownEngine(v.kind);
    const tuned = enginevoice.of(v.kind) orelse enginevoice.Voice{ .kind = v.kind, .file = "" };

    still(tank_engine);

    if (own) {
        loop(&own_engine, &engine, d.out.pitch * tuned.pitch, ea.volume * d.out.gain * vol * bed.engine * tuned.gain);
    } else {
        loop(&engine, &own_engine, d.out.pitch * revvy(v), ea.volume * d.out.gain * vol * bed.engine);
    }

    tyres(v, vol, dt);

    if (d.shifted) emit(.shift_pop, ea.pop_gain * vol, 1 + (rand() - 0.5) * 0.12, 0);

    if (d.nitro_started) near(.nitro, 0.9 * d.nitro_strength, 0.06);

    if (d.thump) emit(.low_thump, ea.nitro_thump_gain * d.nitro_strength * vol, 0.9, 0);

    if (d.hit > 0) {
        emit(.crash_metal, d.hit * vol, 1 + (rand() - 0.5) * 0.1, 0);
        emit(.low_thump, d.hit * 0.8 * vol, 1, 0);
    }

    if (d.landed) |l| {
        emit(.land, l.gain * vol, if (l.big) 0.85 else 1.1, 0);

        if (l.big) emit(.low_thump, l.gain * 0.8 * vol, 0.8, 0);
    }

    layer(nitro_loop, d.nitro_level, ea.nitro_gain * vol, 1);
    layer(scrape_loop, d.scrape_level, ea.scrape_gain * vol, 0.8 + 0.3 * d.scrape_level);
    layer(wind, d.wind_gain, vol, d.wind_pitch);
    others(vol);
}

fn eased(from: f32, to: f32, dt: f32, up: f32, down: f32) f32 {
    return from + (to - from) * @min(1, dt * if (to > from) up else down);
}

fn tyres(v: vehicle.Vehicle, vol: f32, dt: f32) void {
    const speed = @abs(v.speed);
    const slide = if (v.grounded and speed > 6) math01((@abs(v.side) - 2.2) / 9) else 0;
    const slipping = if (v.grounded and v.whirling()) @max(slide, 0.7) else if (v.drift_dir != 0 and slide > 0) @max(slide, 0.35) else slide;
    const loose: f32 = if (v.grounded and !v.paved) math01((speed - 3) / 26) else 0;

    bed.tyre = eased(bed.tyre, if (v.paved) slipping else slipping * 0.15, dt, 14, 9);
    bed.gravel = eased(bed.gravel, @max(loose, if (v.paved) 0 else slipping), dt, 9, 7);
    layer(tyre_loop, bed.tyre, tyre_gain * vol, 0.88 + 0.2 * bed.tyre + 0.08 * math01(speed / 60));
    layer(gravel_loop, bed.gravel, gravel_gain * vol, 0.7 + 0.5 * math01(speed / 50));
}

fn leaveSeat() void {
    for ([_]?rl.Music{ tyre_loop, gravel_loop, nitro_loop, scrape_loop }) |m| still(m);

    bed.engine = 0;
    bed.tyre = 0;
    bed.gravel = 0;
}

fn leaveFeet() void {
    for ([_]?rl.Music{ jet_loop, jet_other, water_loop }) |m| still(m);

    bed.jet = 0;
    bed.other = 0;
    bed.water = 0;
}

fn onFoot(g: *const Game, vol: f32, dt: f32) void {
    still(engine);
    still(own_engine);
    still(tank_engine);
    for ([_]?rl.Music{ drone_whine, drone_other, drone_high, drone_air, drone_birds, drone_field }) |maybe| still(maybe);
    leaveSeat();
    mem.clock += dt;

    const p = g.player;
    const alive = g.dead <= 0;
    const speed = p.vel.length();
    const flying = alive and p.jetpack;
    const push = 0.4 + 0.6 * math01(speed / 18);

    bed.jet = eased(bed.jet, if (flying) push else 0, dt, 12, 5);
    layer(jet_loop, bed.jet, jet_gain * vol, 0.82 + 0.3 * bed.jet);
    burner(g, vol, dt);

    const gust = 0.62 + 0.24 * @sin(mem.clock * 0.37) + 0.14 * @sin(mem.clock * 0.91 + 1.7);
    const drop = @import("battle.zig").falling();
    const rush: f32 = if (!alive or p.grounded) 0 else if (drop) 0.35 + 2.1 * std.math.pow(f32, math01(speed / 60), 1.5) else math01((speed - 9) / 22) * 0.75;

    bed.breeze = eased(bed.breeze, @max(openAir() * gust, rush), dt, 2.5, 2);
    layer(wind, bed.breeze, breeze_gain * vol, 0.62 + 0.18 * gust + 0.5 * @min(rush, 1.2));
    shore(vol, dt);
    others(vol);
}

const jet_gain: f32 = 0.44;
const jet_rush: f32 = 0.85;
const jet_far_gain: f32 = 0.7;
const breeze_gain: f32 = 0.26;
const water_gain: f32 = 0.3;
const tyre_gain: f32 = 0.35;
const gravel_gain: f32 = 0.4;

fn openAir() f32 {
    return switch (terrain.current) {
        .alpine => 0.3,
        .islands, .desert => 0.22,
        .construction => 0.17,
        else => 0.13,
    };
}

fn burner(g: *const Game, vol: f32, dt: f32) void {
    var best: f32 = 0;
    var from: Vec3 = listener.pos;
    var pitch: f32 = 1;

    for (g.bots.items) |b| {
        if (!b.active or b.dead >= 0 or !b.body.jetpack) continue;

        const level = distant(b.body.pos, 13);

        if (level > best) {
            best = level;
            from = b.body.pos;
            pitch = 0.95;
        }
    }

    for (g.projectiles.items) |q| {
        if (!q.active or q.kind != .rocket) continue;

        const level = distant(q.pos, 11) * math01(q.pos.distance(listener.pos) / 4);

        if (level > best) {
            best = level;
            from = q.pos;
            pitch = 1.45;
        }
    }

    bed.other = eased(bed.other, best, dt, 16, 8);
    layer(jet_other, if (bed.other < 0.02) 0 else bed.other, jet_far_gain * vol, pitch);

    if (best > 0.02) rl.SetMusicPan(jet_other orelse return, side(from));
}

fn distant(p: Vec3, reach: f32) f32 {
    const d = p.distance(listener.pos);

    return if (d > reach * 5) 0 else 1 / (1 + (d / reach) * (d / reach));
}

fn side(p: Vec3) f32 {
    const to = p.sub(listener.pos);
    const d = to.length();

    return if (d > 0.5) to.scale(1 / d).dot(listener.right) * 0.75 else 0;
}

fn shore(vol: f32, dt: f32) void {
    mem.water_t -= dt;

    if (mem.water_t <= 0) {
        mem.water_t = 0.3;
        mem.water_near = 0;

        if (terrain.sea() != null) {
            search: for ([_]f32{ 0, 4, 8, 13, 19 }) |ring| {
                for (0..10) |k| {
                    const a = std.math.tau * @as(f32, @floatFromInt(k)) / 10;
                    const x = listener.pos.x + @cos(a) * ring;
                    const z = listener.pos.z + @sin(a) * ring;
                    const level = terrain.waterSurface(x, z) orelse continue;

                    mem.water_at = .{ .x = x, .y = level, .z = z };
                    mem.water_near = distant(mem.water_at, 8);

                    break :search;
                }
            }
        }
    }

    bed.water = eased(bed.water, mem.water_near, dt, 2.5, 2.5);
    layer(water_loop, bed.water, water_gain * vol, 0.95);

    if (bed.water > 0.02) rl.SetMusicPan(water_loop orelse return, side(mem.water_at) * 0.6);
}

fn others(vol: f32) void {
    const d = &drive;

    for (bot_engines, d.bots, d.bot_slot) |maybe, b, slot| {
        const m = maybe orelse continue;

        if (slot == 255 or b.gain < 0.005) {
            if (rl.IsMusicStreamPlaying(m)) rl.PauseMusicStream(m);

            continue;
        }

        const to = b.pos.sub(listener.pos);
        const dist = to.length();
        const pan = if (dist > 0.5) to.scale(1 / dist).dot(listener.right) * 0.75 else 0;

        if (!rl.IsMusicStreamPlaying(m)) rl.PlayMusicStream(m);

        rl.SetMusicPitch(m, b.pitch);
        rl.SetMusicVolume(m, ea.volume * b.gain * vol);
        rl.SetMusicPan(m, pan);
        rl.UpdateMusicStream(m);
    }
}

fn layer(stream: ?rl.Music, level: f32, gain: f32, pitch: f32) void {
    const m = stream orelse return;

    if (level < 0.005) {
        if (rl.IsMusicStreamPlaying(m)) rl.PauseMusicStream(m);

        return;
    }

    if (!rl.IsMusicStreamPlaying(m)) rl.PlayMusicStream(m);

    rl.SetMusicPitch(m, pitch);
    rl.SetMusicVolume(m, level * gain);
    rl.UpdateMusicStream(m);
}

fn vehicles(g: *const Game, dt: f32) void {
    const air = @import("air.zig");

    honk(g, dt);

    if (dronemode.active) {
        leaveFeet();
        leaveSeat();
        quietExtras();

        const d = dronesound.mix(dt);
        const vol = settings.volume(.sfx);

        still(engine);
        still(own_engine);
        still(tank_engine);
        breeze(0, vol);
        layer(drone_whine, d.motor, vol, d.pitch);
        layer(drone_high, d.high, vol, d.high_pitch);
        layer(drone_other, d.other, vol, d.other_pitch);
        layer(drone_air, d.wind, vol, d.wind_pitch);
        layer(drone_birds, d.birds, vol, 1);
        layer(drone_field, d.field, vol, d.field_pitch);

        return;
    }

    if (air.flying()) {
        leaveFeet();
        leaveSeat();
        quietExtras();

        const k = air.engineLevel();
        const push = air.thrust();
        const vol = settings.volume(.sfx);

        bed.thrust = eased(bed.thrust, push, dt, 6, 3);
        still(own_engine);
        loop(&tank_engine, &engine, 0.8 + bed.thrust * 0.7 + k * 0.5, (0.2 + bed.thrust * 0.3) * vol);
        layer(drone_air, 0.12 + bed.thrust * 0.26 + k * 0.46, jet_rush * vol, 0.72 + bed.thrust * 0.15 + k * 0.47);
        breeze(@min(1, 0.08 + k * 0.86 + (if (@import("jetmode.zig").active) @import("jetmode.zig").low_rush else 0) * 0.24), vol);

        return;
    }

    if (@import("ships.zig").voice()) |v| {
        const vol = settings.volume(.sfx);

        for ([_]?rl.Music{ jet_loop, jet_other, drone_air, own_engine }) |m| still(m);

        leaveSeat();
        quietExtras();
        loop(&tank_engine, &engine, v.pitch, v.gain * vol);
        breeze(v.wind, vol);
        layer(water_loop, v.water, water_gain * vol, v.hiss);

        if (v.boost) near(.nitro, 0.9, 0.06);
        if (v.slam > 0) near(.water_splash, 0.35 + 0.5 * v.slam, 0.2);

        return;
    }

    if (@import("arms.zig").engine()) |k| {
        const vol = settings.volume(.sfx);

        leaveFeet();
        leaveSeat();
        quietExtras();
        still(drone_air);
        still(own_engine);
        loop(&tank_engine, &engine, 0.62 + k * 0.5, (0.34 + k * 0.3) * vol);
        breeze(if (@import("arms.zig").sailing()) k * 0.56 else 0, vol);

        return;
    }

    const seat = driving.seat;

    if (seat != mem.seat) {
        const idx = seat orelse mem.seat;

        if (idx != null and !g.racing) near(if (seat != null) .door_open else .door_close, 0.7, 0.05);
    }

    mem.seat = seat;

    const i = seat orelse return onFoot(g, settings.volume(.sfx), dt);

    leaveFeet();
    still(drone_air);

    driveVoices(g.vehicles[i], settings.volume(.sfx), dt);
}

fn loop(active: *?rl.Music, other: *?rl.Music, pitch: f32, volume: f32) void {
    if (other.*) |m| {
        if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
    }

    const m = active.* orelse return;

    if (!rl.IsMusicStreamPlaying(m)) rl.PlayMusicStream(m);

    rl.SetMusicPitch(m, pitch);
    rl.SetMusicVolume(m, volume);
    rl.UpdateMusicStream(m);
}

pub fn reset() void {
    courtaudio.deinit();
    audio_held = false;
    rainfall = 0;
    drive = .{};
    bed = .{};

    if (ready.load(.acquire)) {
        stopLoops();
        silence();

        if (assets.mobile) {
            for (std.enums.values(Clip), &banks) |c, *bank| {
                if (modeBank(c) != .common) unloadBank(bank);
            }
        }
    }

    mem = .{};
}

fn silence() void {
    const now = soundrec.time();

    for (&banks, 0..) |*bank, i| {
        const c: Clip = @fromBackingInt(@intCast(i));

        if (c == .ui_hover or c == .ui_click or c == .ui_back or c == .ui_toast or c == .ui_error) continue;

        for (bank.sounds[0..bank.count], bank.busy[0..bank.count]) |s, *until| {
            if (until.* > now or rl.IsSoundPlaying(s)) rl.StopSound(s);

            until.* = 0;
        }
    }
}

fn stopLoops() void {
    for (allLoops()) |maybe| still(maybe);

    drive.bot_slot = @splat(255);
}

fn still(maybe: ?rl.Music) void {
    const m = maybe orelse return;

    if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
}

fn allLoops() [19 + ea.bot_voices]?rl.Music {
    return [_]?rl.Music{ engine, own_engine, tank_engine, wind, drone_whine, drone_other, drone_high, drone_air, drone_birds, drone_field, rain_loop, nitro_loop, scrape_loop, water_loop, jet_loop, jet_other, missile_loop, tyre_loop, gravel_loop } ++ bot_engines;
}

fn quietExtras() void {
    for ([_]?rl.Music{ nitro_loop, scrape_loop } ++ bot_engines) |maybe| still(maybe);

    drive.bot_slot = @splat(255);
}
