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
const dronesound = @import("dronesound.zig");
const dronemode = @import("dronemode.zig");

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
    gun_hornet,
    gun_whip,
    gun_liner,
    gun_brick,
    gun_tri_shot,
    gun_scout_carbine,
    gun_bruiser,
    gun_relic,
    gun_marksman,
    gun_tapper,
    gun_hush,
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
    skid,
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
};

pub const Ui = enum { hover, click, back, toast, err };

const clip_count = @typeInfo(Clip).@"enum".field_names.len;
const voices = 12;
const world_voices = 4;
const far_voices = 6;

const Bank = struct {
    sounds: [voices]rl.Sound = undefined,
    count: u8 = 0,
    own: u8 = 0,
    next: [2]u8 = .{ 0, 0 },
    last: [2]f64 = .{ -1, -1 },
};

const Lane = enum(u1) { own, world };

const Report = struct { weapon: []const u8, near: Clip, far: Clip };

const reports = [_]Report{
    .{ .weapon = "Nine", .near = .gun_nine, .far = .pistol_far },
    .{ .weapon = "Hand Cannon", .near = .gun_hand_cannon, .far = .magnum_far },
    .{ .weapon = "Wheelgun", .near = .gun_wheelgun, .far = .revolver_far },
    .{ .weapon = "Buzz", .near = .gun_buzz, .far = .smg_far },
    .{ .weapon = "Hornet", .near = .gun_hornet, .far = .smg_far },
    .{ .weapon = "Whip", .near = .gun_whip, .far = .smg_far },
    .{ .weapon = "Liner", .near = .gun_liner, .far = .rifle_far },
    .{ .weapon = "Brick", .near = .gun_brick, .far = .rifle_far },
    .{ .weapon = "Tri-Shot", .near = .gun_tri_shot, .far = .rifle_far },
    .{ .weapon = "Scout Carbine", .near = .gun_scout_carbine, .far = .rifle_far },
    .{ .weapon = "Bruiser", .near = .gun_bruiser, .far = .rifle_far },
    .{ .weapon = "Relic", .near = .gun_relic, .far = .rifle_far },
    .{ .weapon = "Marksman", .near = .gun_marksman, .far = .dmr_far },
    .{ .weapon = "Tapper", .near = .gun_tapper, .far = .dmr_far },
    .{ .weapon = "Hush", .near = .gun_hush, .far = .hush_far },
    .{ .weapon = "Longshot", .near = .gun_longshot, .far = .sniper_far },
    .{ .weapon = "Ranger", .near = .gun_ranger, .far = .sniper_far },
    .{ .weapon = "Farsight", .near = .gun_farsight, .far = .sniper_far },
    .{ .weapon = "Scatter", .near = .gun_scatter, .far = .shotgun_far },
    .{ .weapon = "Breacher", .near = .gun_breacher, .far = .shotgun_far },
    .{ .weapon = "Chatter", .near = .gun_chatter, .far = .lmg_far },
    .{ .weapon = "Spinner", .near = .gun_spinner, .far = .spinner_far },
    .{ .weapon = "Bazooka", .near = .gun_boomer, .far = .rocket_far },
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
var wind: ?rl.Music = null;
var wind_bytes: ?[]u8 = null;
var bot_engines: [ea.bot_voices]?rl.Music = @splat(null);
var nitro_loop: ?rl.Music = null;
var scrape_loop: ?rl.Music = null;
var drone_whine: ?rl.Music = null;
var drone_other: ?rl.Music = null;
var rain_tried = false;
var rain_loop: ?rl.Music = null;
pub var rainfall: f32 = 0;
var synth_bytes: [5]?[]u8 = @splat(null);
var audio_log: ?bool = null;
var listener: Listener = .{};
var rng = std.Random.DefaultPrng.init(0x5f3759df);
var last_variant: usize = 0;
var limiter_gain: f32 = 1;

const variants = [_][2]f32{ .{ 1, 1 }, .{ 0.965, 0.92 }, .{ 1.035, 0.96 } };

const Memory = struct {
    slot: u8 = 255,
    weapon: u8 = 255,
    shots: u8 = 0,
    reloading: bool = false,
    switching: bool = false,
    bob_step: i64 = 0,
    grounded: bool = true,
    fall: f32 = 0,
    boost: bool = false,
    hit_marker: f32 = 0,
    hurt_flash: f32 = 0,
    melee_t: f32 = 0,
    melee_kind: game_mod.Swing = .none,
    melee_struck: bool = false,
    cue_t: f32 = 0,
    cue: game_mod.Cue = .none,
    seat: ?usize = null,
    speed: f32 = 0,
    skid_cd: f32 = 0,
    boosting: bool = false,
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
};

var mem: Memory = .{};

fn fileName(c: Clip) []const u8 {
    return switch (c) {
        .swap => "switch",
        else => @tagName(c),
    };
}

fn polyphony(c: Clip) u8 {
    return switch (c) {
        .shell, .mag_out, .mag_in, .mag_slap, .charge, .pistol_out, .pistol_in, .slide, .bolt_open, .bolt_close, .rocket_in, .rocket_seat => 2,
        .step_sand_L1, .step_sand_L2, .step_sand_L3, .step_sand_R1, .step_sand_R2, .step_sand_R3 => 2,
        .step_stone_L1, .step_stone_L2, .step_stone_L3, .step_stone_R1, .step_stone_R2, .step_stone_R3 => 2,
        .ui_hover, .ui_click, .ui_back, .ui_toast, .ui_error, .pump, .swap, .door_open, .door_close, .spin_up, .spin_down => 1,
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

fn trim(c: Clip) f32 {
    return switch (c) {
        .mag_out, .mag_in, .mag_slap, .charge, .pistol_out, .pistol_in, .slide, .shell, .pump, .bolt_open, .bolt_close, .rocket_in, .rocket_seat, .rev_open, .rev_load, .rev_close, .rev_cock, .swap => 0.7,
        .punch, .kick, .thwack => 0.7,
        .clash1, .clash2, .clash3, .clash4, .parry => 0.75,
        else => 1,
    };
}

pub fn init(muted: bool) void {
    if (muted or std.c.getenv("DF_MUTE") != null) return;

    if (std.c.getenv("DISPLAY")) |d| {
        if (std.mem.eql(u8, std.mem.sliceTo(d, 0), ":77")) return;
    }

    loader = std.Thread.spawn(.{}, load, .{}) catch null;

    if (loader == null) load();
}

fn load() void {
    rl.InitAudioDevice();

    if (!rl.IsAudioDeviceReady()) return;

    var buf: [512]u8 = undefined;

    for (std.enums.values(Clip), 0..) |c, i| {
        if (c == .horn or c == .shift_pop or c == .low_thump or c == .drone_zap or c == .drone_launch or c == .water_splash) continue;

        var sub: [64]u8 = undefined;
        const rel = std.fmt.bufPrint(&sub, "sounds/{s}.ogg", .{fileName(c)}) catch "";
        const bytes = pack.readLoose(assets.file(&buf, rel)) orelse continue;
        const wave = rl.LoadWaveFromMemory(".ogg", bytes.ptr, @intCast(bytes.len));

        rl.MemFree(bytes.ptr);

        const base = rl.LoadSoundFromWave(wave);

        rl.UnloadWave(wave);

        if (base.frameCount > 0) {
            const bank = &banks[i];
            const split = lanes(c);
            const n = split[0] + split[1];

            bank.sounds[0] = base;
            bank.count = 1;
            bank.own = split[0];

            while (bank.count < n) : (bank.count += 1) bank.sounds[bank.count] = rl.LoadSoundAlias(base);
        }
    }

    hornSound();
    synthClip(.shift_pop, enginemodel.fillPop, 0.09, 1);
    synthClip(.low_thump, enginemodel.fillThump, 0.7, 0.9);
    synthClip(.drone_zap, dronesound.fillZap, 0.14, 0.8);
    synthClip(.drone_launch, dronesound.fillLaunch, 0.6, 0.9);
    synthClip(.water_splash, @import("watersound.zig").fill, 0.34, 0.92);
    drone_whine = synthLoop(dronesound.fillWhine, 2);
    drone_other = synthLoop(dronesound.fillWhineFar, 3);
    engine = loadLoop(&buf, "sounds/engine.ogg");
    tank_engine = loadLoop(&buf, "sounds/tank_engine.ogg");
    wind = windLoop();
    nitro_loop = synthLoop(enginemodel.fillNitro, 0);
    scrape_loop = synthLoop(enginemodel.fillScrape, 1);

    for (&bot_engines) |*m| m.* = loadLoop(&buf, "sounds/engine.ogg");

    rl.AttachAudioMixedProcessor(limiter);
    ready.store(true, .release);
}

fn limiter(data: ?*anyopaque, frames: c_uint) callconv(.c) void {
    const out: [*]f32 = @ptrCast(@alignCast(data orelse return));
    const ceiling: f32 = 0.84;
    const release: f32 = 0.0004;
    var g = limiter_gain;
    var i: usize = 0;

    while (i < @as(usize, frames) * 2) : (i += 2) {
        const peak = @max(@abs(out[i]), @abs(out[i + 1]));
        const want = if (peak * g > ceiling) ceiling / peak else 1;

        if (want < g) g = want else g += (want - g) * release;

        out[i] *= g;
        out[i + 1] *= g;
    }

    limiter_gain = g;
}

fn hornSound() void {
    const rate = 22050;
    const frames = rate / 2;
    const samples = std.heap.page_allocator.alloc(i16, frames) catch return;
    defer std.heap.page_allocator.free(samples);

    for (samples, 0..) |*out, n| {
        const t = @as(f32, @floatFromInt(n)) / rate;
        const attack = math01(t / 0.012);
        const release = math01((0.5 - t) / 0.06);
        var tone: f32 = 0;

        for ([_]f32{ 370, 466 }) |f| {
            var k: f32 = 1;

            while (k <= 5) : (k += 1) tone += @sin(std.math.tau * f * k * t) / k;
        }

        const shaped = std.math.tanh(tone * 0.9) * attack * release;

        out.* = @intFromFloat(shaped * 0.8 * 32767);
    }

    const wave: rl.Wave = .{ .frameCount = frames, .sampleRate = rate, .sampleSize = 16, .channels = 1, .data = samples.ptr };
    const base = rl.LoadSoundFromWave(wave);

    if (base.frameCount == 0) return;

    const bank = &banks[@intFromEnum(Clip.horn)];

    bank.sounds[0] = base;
    bank.sounds[1] = rl.LoadSoundAlias(base);
    bank.count = 2;
    bank.own = 2;
}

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

    const bank = &banks[@intFromEnum(c)];

    bank.sounds[0] = base;
    bank.sounds[1] = rl.LoadSoundAlias(base);
    bank.count = 2;
    bank.own = 2;
}

fn synthLoop(fill: *const fn ([]f32, f32) void, slot: usize) ?rl.Music {
    const frames = synth_rate * 2;
    const overlap = synth_rate / 8;
    const head = 44;
    const size = head + frames * 2;
    const raw = std.heap.page_allocator.alloc(f32, frames + overlap) catch return null;
    defer std.heap.page_allocator.free(raw);
    const bytes = std.heap.page_allocator.alloc(u8, size) catch return null;

    fill(raw, synth_rate);
    enginemodel.seamless(raw, frames);

    @memcpy(bytes[0..4], "RIFF");
    std.mem.writeInt(u32, bytes[4..8], size - 8, .little);
    @memcpy(bytes[8..16], "WAVEfmt ");
    std.mem.writeInt(u32, bytes[16..20], 16, .little);
    std.mem.writeInt(u16, bytes[20..22], 1, .little);
    std.mem.writeInt(u16, bytes[22..24], 1, .little);
    std.mem.writeInt(u32, bytes[24..28], synth_rate, .little);
    std.mem.writeInt(u32, bytes[28..32], synth_rate * 2, .little);
    std.mem.writeInt(u16, bytes[32..34], 2, .little);
    std.mem.writeInt(u16, bytes[34..36], 16, .little);
    @memcpy(bytes[36..40], "data");
    std.mem.writeInt(u32, bytes[40..44], frames * 2, .little);

    for (raw[0..frames], 0..) |v, n| std.mem.writeInt(i16, bytes[head + n * 2 ..][0..2], @intFromFloat(std.math.clamp(v, -1, 1) * 0.8 * 32767), .little);

    var m = rl.LoadMusicStreamFromMemory(".wav", bytes.ptr, @intCast(size));

    if (m.frameCount == 0) {
        std.heap.page_allocator.free(bytes);

        return null;
    }

    m.looping = true;
    synth_bytes[slot] = bytes;

    return m;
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

fn loadLoop(buf: []u8, rel: []const u8) ?rl.Music {
    const path = assets.file(buf, rel);
    var m = rl.LoadMusicStream(path.ptr);

    if (m.frameCount == 0) return null;

    m.looping = true;

    return m;
}

pub fn deinit() void {
    if (loader) |t| t.join();

    loader = null;

    if (!ready.load(.acquire)) return;

    for (&banks) |*b| {
        if (b.count == 0) continue;

        var k: u8 = 1;

        while (k < b.count) : (k += 1) rl.UnloadSoundAlias(b.sounds[k]);

        rl.UnloadSound(b.sounds[0]);
    }

    if (engine) |m| rl.UnloadMusicStream(m);

    if (tank_engine) |m| rl.UnloadMusicStream(m);

    if (wind) |m| rl.UnloadMusicStream(m);
    releaseRain();

    if (wind_bytes) |b| std.heap.page_allocator.free(b);

    if (drone_whine) |m| rl.UnloadMusicStream(m);

    if (drone_other) |m| rl.UnloadMusicStream(m);

    drone_whine = null;
    drone_other = null;

    for (extraLoops()) |loop_stream| {
        if (loop_stream) |m| rl.UnloadMusicStream(m);
    }

    for (&synth_bytes) |*b| {
        if (b.*) |bytes| std.heap.page_allocator.free(bytes);

        b.* = null;
    }

    for (&bot_engines) |*m| m.* = null;

    nitro_loop = null;
    scrape_loop = null;
    wind = null;
    wind_bytes = null;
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

    const bank = &banks[@intFromEnum(c)];

    if (bank.count == 0) return;

    const lane: Lane = if (bank.own == 0) .world else if (bank.own >= bank.count) .own else want;
    const l = @intFromEnum(lane);
    const first: u8 = if (lane == .own) 0 else bank.own;
    const size: u8 = if (lane == .own) @min(bank.own, bank.count) else bank.count - bank.own;
    const now = rl.GetTime();

    if (now - bank.last[l] < 0.025) return;

    bank.last[l] = now;

    const s = bank.sounds[first + bank.next[l]];

    bank.next[l] = (bank.next[l] + 1) % size;
    rl.SetSoundVolume(s, std.math.clamp(volume * trim(c), 0, 1));
    rl.SetSoundPitch(s, pitch);
    rl.SetSoundPan(s, std.math.clamp(pan, -1, 1));
    rl.PlaySound(s);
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

const skid_drift_gap: f32 = 0.24;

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

    emit(c, volume * v[1] * settings.volume(.sfx), v[0] + (rand() - 0.5) * 0.015, 0);
}

fn shotAt(c: Clip, pos: Vec3, volume: f32) void {
    const to = pos.sub(listener.pos);
    const d = to.length();

    if (d > 260) return;

    const pan = if (d > 0.5) to.scale(1 / d).dot(listener.right) * 0.75 else 0;
    const v = variant();
    const pitch = v[0] + (rand() - 0.5) * 0.03;
    const level = volume * v[1] * settings.volume(.sfx);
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

fn reloadCues(weapon: u8, kind: reload.Kind, empty: bool, shells: u16, buf: *[8]Cue) []const Cue {
    if (weapon == wheelgun and kind == .pistol) return revolverCues(empty, buf);

    var n: usize = 0;

    switch (kind) {
        .mag => {
            const k: f32 = if (empty) 0.84 else 1;

            buf[0] = .{ .t = 0.22 * k, .clip = .mag_out };
            buf[1] = .{ .t = 0.64 * k, .clip = .mag_in };
            buf[2] = .{ .t = 0.72 * k, .clip = .mag_slap };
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
            buf[0] = .{ .t = 0.5, .clip = .rocket_in };
            buf[1] = .{ .t = 0.73, .clip = .rocket_seat };
            n = 2;
        },
        .bolt => {
            buf[0] = .{ .t = 0.3, .clip = .bolt_open };
            buf[1] = .{ .t = 0.58, .clip = .bolt_close };
            n = 2;
        },
        .single => {
            buf[0] = .{ .t = 0.27, .clip = .bolt_open };
            buf[1] = .{ .t = 0.6, .clip = .shell };
            buf[2] = .{ .t = 0.76, .clip = .bolt_close };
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

fn playCues(weapon: u8, kind: reload.Kind, empty: bool, shells: u16, from: f32, to: f32, pitch: f32) void {
    var buf: [8]Cue = undefined;

    for (reloadCues(weapon, kind, empty, shells, &buf)) |c| {
        if (c.t > from and c.t <= to) {
            handFeel(c.clip);
            emit(c.clip, c.volume * settings.volume(.sfx), pitch * (1 + (rand() - 0.5) * 0.04), 0);
        }
    }
}

fn handFeel(c: Clip) void {
    const kind: haptics.Kind = switch (c) {
        .mag_out, .pistol_out, .rev_open => .mag_out,
        .mag_in, .pistol_in => .mag_in,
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

        playCues(held.weapon, mem.reload_kind, mem.reload_empty, mem.reload_shells, mem.reload_t, t, mem.reload_pitch);
        mem.reload_t = t;
    } else {
        mem.reload_t = -1;
    }

    if (reload.boltAction(spec) and !weapons.singleShot(spec) and a.reloading <= 0 and a.cooldown > 0) {
        if (mem.bolt_t < 0 or a.cooldown > mem.bolt_cooldown + 0.001) mem.bolt_t = 0;

        const t = sniper.boltAt(spec.interval - a.cooldown);

        playCues(held.weapon, .bolt, false, 0, mem.bolt_t, t, 1);
        mem.bolt_t = t;
    } else {
        mem.bolt_t = -1;
    }

    mem.bolt_cooldown = a.cooldown;
}

fn swingClip() Clip {
    return @enumFromInt(@intFromEnum(Clip.swing1) + rng.random().uintLessThan(u8, 4));
}

fn clashClip() Clip {
    return @enumFromInt(@intFromEnum(Clip.clash1) + rng.random().uintLessThan(u8, 4));
}

fn stepClip(stone: bool, left: bool) Clip {
    const base: u8 = if (stone) @intFromEnum(Clip.step_stone_L1) else @intFromEnum(Clip.step_sand_L1);

    return @enumFromInt(base + (if (left) @as(u8, 0) else 3) + rng.random().uintLessThan(u8, 3));
}

fn onStone(p: Vec3) bool {
    if (p.y - terrain.height(p.x, p.z) > 0.08) return true;

    return terrain.roadDistance(p.x, p.z) < terrain.road_half - 0.5;
}

var audio_held = false;

pub fn hold(on: bool) void {
    if (on == audio_held) return;

    audio_held = on;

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

fn droneLog(g: *const Game, dt: f32) void {
    drone_log_t += dt;

    if (drone_log_t < 0.5) return;

    drone_log_t = 0;

    const d = dronesound.mix(0.5);

    std.debug.print("AUDIO t={d:.1} whine pitch={d:.2} vol={d:.2} other pitch={d:.2} vol={d:.2} wind={d:.2}\n", .{ g.time, d.pitch, d.volume, d.other_pitch, d.other_volume, d.wind });
}

pub fn update(g: *const Game, dt: f32) void {
    driveModel(g, dt);

    if (dronemode.active and logging()) droneLog(g, dt);

    if (!ready.load(.acquire)) {
        reloadSounds(g);
        mem.slot = g.arsenal.active;
        mem.weapon = g.arsenal.current().weapon;

        if (g.racing) fightReload();

        return;
    }

    if (rainfall > 0) {
        if (!rain_tried) {
            rain_tried = true;
            rain_loop = synthLoop(@import("rainsound.zig").fill, 4);
        }
        layer(rain_loop, rainfall, 0.18 * settings.volume(.sfx), 1);
    }
    const v = g.view();

    listener = .{ .pos = v.eye, .right = v.right };

    player(g);
    motor(spinning(g));
    bots(g);
    blasts(g);
    projectiles(g);
    melee(g);
    feed(g);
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
    const bank = &banks[@intFromEnum(c)];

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

    for (reloadCues(@intCast(weapon), kind, f.mags[weapon] == 0, stats.mag -| f.mags[weapon], &buf)) |c| {
        if (c.t > mem.fight_reload and c.t <= t) {
            handFeel(c.clip);
            near(c.clip, 0.85, 0.05);
        }
    }

    mem.fight_reload = t;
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
            if (!wet and footfall) near(stepClip(onStone(feet), @mod(step, 2) == 0), 0.5, 0.12);
            if (!wet and landing) near(.land, std.math.clamp(-mem.fall / 14, 0.3, 1), 0.08);
        }

        mem.bob_step = step;

        if (mem.grounded and !g.player.grounded and g.player.vel.y > 2) near(.jump, 0.55, 0.1);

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
}

fn bots(g: *const Game) void {
    for (g.bots.items, 0..) |b, i| {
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

        if (b.dead < 0 and b.hp < mem.bot_hp[i] - 0.5) at(.bot_hit, chest, 0.6, 14, 0.15);

        if (b.dead >= 0 and mem.bot_dead[i] < 0) at(.bot_down, b.body.pos, 0.8, 16, 0.1);

        if (b.swing >= 0 and mem.bot_swing[i] < 0) at(bladeClip(b.weapon), chest, 0.7, 10, 0.15);

        mem.bot_shot[i] = b.shot;
        mem.bot_hp[i] = b.hp;
        mem.bot_dead[i] = b.dead;
        mem.bot_swing[i] = b.swing;

        if (b.body.boost and !mem.bot_boost[i]) padWhoosh(b.body.pos);

        mem.bot_boost[i] = b.body.boost;
    }
}

fn padWhoosh(pos: ?Vec3) void {
    cue(.nitro, pos, 0.42, 1.3);
    cue(.swing1, pos, 0.8, 0.58);
    cue(.bounce, pos, 0.35, 0.72);
}

fn blasts(g: *const Game) void {
    for (g.explosions.items, 0..) |e, i| {
        const fresh = e.active and (!mem.blast[i] or e.pos.distance(mem.blast_pos[i]) > 0.01);

        if (fresh and e.radius >= 0.6) {
            if (e.fire) {
                at(.fire_blast, e.pos, 1, 30, 0.1);
            } else if (e.radius >= 5) {
                at(.boom_big, e.pos, 1, 45, 0.08);
                at(.boom1, e.pos, 0.7, 30, 0.1);
            } else {
                at(if (rand() < 0.5) .boom1 else .boom2, e.pos, 1, 35, 0.12);
            }
        }

        mem.blast[i] = e.active;
        mem.blast_pos[i] = e.pos;
    }
}

fn projectiles(g: *const Game) void {
    for (g.projectiles.items, 0..) |p, i| {
        if (p.active and !mem.proj[i]) {
            switch (p.kind) {
                .fireball => at(.fireball, p.pos, 0.8, 12, 0.1),
                else => {},
            }
        }

        if (p.active and p.kind == .grenade and mem.proj[i] and mem.proj_vy[i] < -2.5 and p.vel.y > 0.5) at(.bounce, p.pos, 0.6, 10, 0.2);

        mem.proj[i] = p.active;
        mem.proj_vy[i] = p.vel.y;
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
            .blocked => near(.block, 0.8, 0.1),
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
    racers: [race_rules.racer_count]enginemodel.Engine = @splat(.{}),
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

    const seat = driving.seat orelse return;

    if (!g.racing or air.flying()) return;

    const v = g.vehicles[seat];
    const top = @max(v.topSpeed(), 1);
    const speed = @abs(v.speed);
    const frac = speed / top;
    const countdown = g.race.phase == .countdown;
    const go = d.was_countdown and !countdown;
    const rev: f32 = switch (g.race.phase) {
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

    for (0..race_rules.racer_count) |k| {
        if (k == race_rules.player_slot) continue;

        const b = g.vehicles[k];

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
            .pitch = out.pitch * enginemodel.botDetune(slot),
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

fn driveVoices(vol: f32) void {
    const d = &drive;

    loop(&engine, &tank_engine, d.out.pitch, ea.volume * d.out.gain * vol);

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
        const d = dronesound.mix(dt);
        const vol = settings.volume(.sfx);

        loop(&drone_whine, &engine, d.pitch, d.volume * vol);
        loop(&drone_other, &tank_engine, d.other_pitch, d.other_volume * vol);
        breeze(d.wind, vol);

        return;
    }

    if (air.flying()) {
        const k = air.engineLevel();
        const vol = settings.volume(.sfx);

        loop(&tank_engine, &engine, 1.3 + k * 1.1, 0.6 * vol);
        breeze(0, vol);

        return;
    }

    const seat = driving.seat;

    if (seat != mem.seat) {
        const idx = seat orelse mem.seat;

        if (idx != null) near(if (seat != null) .door_open else .door_close, 0.7, 0.05);

        mem.speed = 0;
    }

    mem.seat = seat;
    mem.skid_cd = @max(0, mem.skid_cd - dt);

    const i = seat orelse {
        stopLoops();

        return;
    };

    if (!drive.active) quietExtras();

    const v = g.vehicles[i];
    const speed = @abs(v.speed);
    const frac = std.math.clamp(speed / @max(v.topSpeed(), 1), 0, 1);

    if (!drive.active and mem.speed - speed > 7) near(.crash_metal, std.math.clamp((mem.speed - speed) / 18, 0.4, 1), 0.1);

    if ((@abs(v.side) > 3 or v.whirling()) and speed > 8 and v.grounded and mem.skid_cd <= 0) {
        const drifting = v.drift_dir != 0 or v.whirling();
        const bite = std.math.clamp((@abs(v.side) - 3) / 12, 0, 1);

        near(.skid, (if (drifting) @as(f32, 0.5) else 0.4) + 0.3 * bite, 0.12);
        mem.skid_cd = if (drifting) skid_drift_gap else 0.35;
    }

    mem.speed = speed;

    if (!drive.active and v.boosting and !mem.boosting) near(.nitro, 0.9, 0.06);

    mem.boosting = v.boosting;

    const vol = settings.volume(.sfx);

    if (drive.active) return driveVoices(vol);

    const over: f32 = if (g.racing) math01((speed / @max(v.topSpeed(), 1) - 1) / 0.48) * 0.2 else 0;

    if (v.twoWheeled()) loop(&engine, &tank_engine, 1.15 + frac * 1.25 + over, 0.45 * vol) else loop(&engine, &tank_engine, 0.7 + frac * 1.0 + over, 0.5 * vol);

    breeze(if (g.racing) speedfx.windLevel(v.speed, v.rush.tier != .off) else 0, vol);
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

fn releaseRain() void {
    rainfall = 0;
    rain_tried = false;
    if (rain_loop) |m| rl.UnloadMusicStream(m);
    if (synth_bytes[4]) |b| std.heap.page_allocator.free(b);
    rain_loop = null;
    synth_bytes[4] = null;
}

pub fn reset() void {
    hold(false);
    releaseRain();
    drive = .{};

    if (ready.load(.acquire)) stopLoops();
    mem = .{};
}

fn stopLoops() void {
    if (engine) |m| {
        if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
    }

    if (tank_engine) |m| {
        if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
    }

    if (wind) |m| {
        if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
    }

    for ([_]?rl.Music{ drone_whine, drone_other }) |dm| {
        if (dm) |m| {
            if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
        }
    }

    quietExtras();
}

fn extraLoops() [2 + ea.bot_voices]?rl.Music {
    var out: [2 + ea.bot_voices]?rl.Music = undefined;

    out[0] = nitro_loop;
    out[1] = scrape_loop;

    for (bot_engines, 0..) |m, i| out[2 + i] = m;

    return out;
}

fn allLoops() [6 + 2 + ea.bot_voices]?rl.Music {
    var out: [6 + 2 + ea.bot_voices]?rl.Music = undefined;

    out[0] = engine;
    out[1] = tank_engine;
    out[2] = wind;
    out[3] = drone_whine;
    out[4] = drone_other;

    out[5] = rain_loop;
    for (extraLoops(), 0..) |m, i| out[6 + i] = m;

    return out;
}

fn quietExtras() void {
    for (extraLoops()) |loop_stream| {
        const m = loop_stream orelse continue;

        if (rl.IsMusicStreamPlaying(m)) rl.StopMusicStream(m);
    }

    drive.bot_slot = @splat(255);
}
