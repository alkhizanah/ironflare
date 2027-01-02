const std = @import("std");
const ahead = @import("ahead.zig");
const rl = @import("raylib");
const raymath = @import("raymath");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const vehicleart = @import("vehicleart.zig");
const ride = @import("ride.zig");
const brawlart = @import("brawlart.zig");
const brawlpose = @import("brawlpose.zig");
const pvs = @import("pvs.zig");
const occlude = @import("occlude.zig");
const mesh = @import("mesh.zig");
const game_mod = @import("game.zig");
const render = @import("render.zig");
const models_mod = @import("models.zig");
const gunart = @import("gunart.zig");
const icons = @import("icons.zig");
const jobs = @import("jobs.zig");
const gait = @import("gait.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const settings = @import("settings.zig");
const mips = @import("mips.zig");
const fx = @import("fx.zig");
const feel = @import("feel.zig");
const parry = @import("parry.zig");
const racket = @import("racket.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const swordanim = @import("swordanim.zig");
const strokes = @import("swing.zig");
const parachute = @import("parachute.zig");
const robofx = @import("robofx.zig");
const robotart = @import("robotart.zig");
const posture = @import("stance.zig");
const tumble = @import("fall.zig");
const outfit_mod = @import("outfit.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const movement = shared.movement;

pub const Clip = enum(u8) {
    idle,
    run,
    aim,
    shoot,
    reload,
    death,
    drive,
    walk,
    sprint,
    jump_start,
    jump_loop,
    jump_land,

    fn single(c: Clip) bool {
        return c == .death or c == .shoot or c == .jump_start or c == .jump_land;
    }
};

const clip_names = [_][]const u8{ "Pistol_Idle_Loop", "Jog_Fwd_Loop", "Pistol_Aim_Neutral", "Pistol_Shoot", "Pistol_Reload", "Death01", "Driving_Loop", "Walk_Loop", "Sprint_Loop", "Jump_Start", "Jump_Loop", "Jump_Land" };
const fps: f32 = 60;
pub const scale: f32 = 0.95;

pub const looks: [settings.character_count][]const u8 = .{ "mint_cyclist", "desert_outlaw", "echo", "havoc", "abyss", "tundra", "thorn", "dune" };
pub const look_names: [settings.character_count][:0]const u8 = .{ "Mint Cyclist", "Desert Outlaw", "Echo", "Havoc", "Abyss", "Tundra", "Thorn", "Dune" };
pub const auto_look: u8 = 255;
pub const robots = robotart.names;
pub const trooper = robotart.trooper;
pub const heavy = robotart.heavy;
pub const runner = robotart.runner;
pub const isRobot = robotart.isRobot;
pub const sizeOf = robotart.sizeOf;
pub const sensorAt = robotart.sensorAt;
pub const alarm = &robotart.alarm;

const bot_colors = [_]u16{ 0x000, 0x00A, 0x009, 0x008, 0x006, 0x002, 0x003, 0x007 };

pub var near_pixels: f32 = 240;
pub var mid_pixels: f32 = 120;
pub var far_pixels: f32 = 56;
pub var card_pixels: f32 = 24;
pub var near_cap: usize = 4;
pub var hysteresis: f32 = 0.15;
pub var old_soldiers = false;
pub var test_colors: u16 = 0;
pub var show_clip: ?Clip = null;
pub var show_time: f32 = 0;

pub const Swatch = struct {
    name: [:0]const u8,
    rgb: [3]f32,
};

pub const swatches = [_]Swatch{
    .{ .name = "Black", .rgb = .{ 0.09, 0.09, 0.1 } },
    .{ .name = "Navy", .rgb = .{ 0.15, 0.2, 0.31 } },
    .{ .name = "Olive", .rgb = .{ 0.36, 0.37, 0.22 } },
    .{ .name = "Ranger green", .rgb = .{ 0.25, 0.29, 0.21 } },
    .{ .name = "Coyote", .rgb = .{ 0.52, 0.42, 0.29 } },
    .{ .name = "Khaki", .rgb = .{ 0.7, 0.63, 0.47 } },
    .{ .name = "Urban grey", .rgb = .{ 0.43, 0.45, 0.47 } },
    .{ .name = "Snow white", .rgb = .{ 0.85, 0.86, 0.87 } },
    .{ .name = "Signal red", .rgb = .{ 0.58, 0.14, 0.11 } },
    .{ .name = "Royal blue", .rgb = .{ 0.13, 0.3, 0.64 } },
};

pub const part_names = [_][:0]const u8{ "Uniform", "Gear", "Gloves and boots" };

pub fn swatchOf(colors: u16, p: usize) u8 {
    return @intCast((colors >> @intCast(p * 4)) & 15);
}

pub fn withSwatch(colors: u16, p: usize, swatch: u8) u16 {
    const shift: u4 = @intCast(p * 4);

    return (colors & ~(@as(u16, 15) << shift)) | (@as(u16, swatch) << shift);
}

pub fn tints(colors: u16) [3][4]f32 {
    var out: [3][4]f32 = @splat(.{ 0, 0, 0, -1 });

    for (&out, 0..) |*t, p| {
        const k = swatchOf(colors, p);

        if (k == 0 or k > swatches.len) continue;

        const c = swatches[k - 1].rgb;

        // Reserve diffuse highlight headroom for bright dyes. Negative alpha selects the authored colour.
        const peak = @max(c[0], c[1], c[2]);
        const shoulder = std.math.clamp(peak * 0.95, 0.1, 0.78);
        t.* = .{ c[0], c[1], c[2], shoulder };
    }

    return out;
}

pub const Look = struct {
    lods: [4]rl.Model = undefined,
    count: usize = 0,
    card: ?Card = null,
    mask: ?rl.Texture2D = null,
    mean: [3]f32 = .{ 0.5, 0.5, 0.5 },
    fit: ?[max_bones]rl.Matrix = null,
    ok: bool = false,

    fn slot(l: Look, level: usize) usize {
        if (l.count >= 4) return @min(level, 3);

        return switch (level) {
            0 => 0,
            1, 2 => 1,
            else => 2,
        };
    }
};

const card_frames = 8;

pub const Card = struct {
    quads: [card_frames]rl.Mesh,
    material: rl.Material,
    mask: ?rl.Texture2D,
    mean: [3]f32,
};

pub const Track = struct {
    clip: Clip = .idle,
    time: f32 = 0,
    prev: Clip = .idle,
    prev_time: f32 = 0,
    blend: f32 = 1,
    level: u8 = 255,
};

pub const Bones = struct {
    head: usize = 0,
    chest: usize = 0,
    hand: usize = 0,
};

pub const Rig = struct {
    model: rl.Model,
    anims: [*c]rl.ModelAnimation,
    clips: [clip_names.len]usize,
    bones: Bones,
    gaits: [17]gait.Gait = @splat(.{}),
    gear: bool = false,
    rider: Track = .{ .clip = .drive, .prev = .drive },
    spine1: usize = 0,
    spine2: usize = 0,
    sit: ride.Skeleton = .{},
    grips: [2]Vec3 = @splat(.{}),
    grip_dirs: [2]Vec3 = @splat(.{ .z = 1 }),
    tier: []u8 = &.{},
    pose: []rl.Transform = &.{},
    unbind: []rl.Matrix = &.{},
    aim_pose: []rl.Transform = &.{},
    pose_ptr: [1][*c]rl.Transform = .{null},
    aim_w: f32 = 0,
    aim_yaw: f32 = 0,
    aim_pitch: f32 = 0,
    looks: [robotart.first + robots.len]Look = @splat(.{}),
    looks_loaded: u32 = 0,
    shown: [17]u8 = @splat(255),
    warmed: bool = false,
    ok: bool,

    pub fn load(path: [:0]const u8) Rig {
        return loadOnly(path, null);
    }

    pub fn loadOnly(path: [:0]const u8, only: ?usize) Rig {
        const tag = ahead.tag("rig", .{});

        defer tag.end();

        var rig: Rig = .{ .model = rl.LoadModel(path.ptr), .anims = null, .clips = @splat(0), .bones = .{}, .ok = false };
        var count: c_int = 0;

        if (rig.model.meshCount == 0) return rig;

        assets.pace();

        if (assets.tick != null) prefetchAnims(path);

        if (prefetch) |t| {
            while (assets.tick != null and !animsReady()) {
                assets.pace();
                rl.WaitTime(0.001);
            }

            t.join();
            prefetch = null;
            rig.anims = prefetched;
            count = prefetched_count;
        } else {
            rig.anims = rl.LoadModelAnimations(path.ptr, &count);
        }

        assets.pace();

        if (rig.anims == null or count == 0) return rig;

        for (clip_names, 0..) |name, i| {
            var k: usize = 0;

            while (k < @as(usize, @intCast(count))) : (k += 1) {
                const clip = rig.anims[k];

                if (std.mem.eql(u8, std.mem.sliceTo(&clip.name, 0), name)) rig.clips[i] = k;
            }
        }

        const bones = rig.model.skeleton.bones[0..rig.model.skeleton.boneCount];
        var neck: ?usize = null;

        for (bones, 0..) |b, i| {
            const bone = b;
            const name = std.mem.sliceTo(&bone.name, 0);

            if (std.mem.eql(u8, name, "DEF-neck")) neck = i;
            if (std.mem.eql(u8, name, "DEF-head")) rig.bones.head = i;
            if (std.mem.eql(u8, name, "DEF-spine.003")) rig.bones.chest = i;
            if (std.mem.eql(u8, name, "DEF-spine.001")) rig.spine1 = i;
            if (std.mem.eql(u8, name, "DEF-spine.002")) rig.spine2 = i;
            if (std.mem.eql(u8, name, "DEF-hand.R")) rig.bones.hand = i;
        }

        rig.sit = ride.Skeleton.init(bones, rig.model.skeleton.bindPose[0..bones.len]);
        swordanim.learn(rig.sit, bones, rig.model.skeleton.bindPose[0..bones.len]);
        if (rig.sit.ok) {
            settleStride(&rig, .run, 0.55, 0.77);
            settleStride(&rig, .sprint, 0.73, 0.72);
        }
        rig.tier = std.heap.page_allocator.alloc(u8, bones.len) catch &.{};
        rig.pose = std.heap.page_allocator.alloc(rl.Transform, bones.len) catch &.{};
        rig.unbind = std.heap.page_allocator.alloc(rl.Matrix, bones.len) catch &.{};

        for (rig.unbind, rig.model.skeleton.bindPose[0..bones.len]) |*m, *t| {
            const back = raymath.MatrixInvert(@as(*const raymath.Matrix, @ptrCast(&placed(t))).*);

            m.* = @as(*const rl.Matrix, @ptrCast(&back)).*;
        }
        rig.aim_pose = std.heap.page_allocator.alloc(rl.Transform, bones.len) catch &.{};

        for (rig.tier, 0..) |*t, i| {
            var b: c_int = @intCast(i);

            t.* = 0;

            while (b >= 0) : (b = bones[@intCast(b)].parent) {
                const at: usize = @intCast(b);

                if (at == rig.bones.chest) {
                    t.* = if (at == i) 3 else 4;
                    break;
                }

                if (at == rig.spine2) {
                    t.* = 2;
                    break;
                }

                if (at == rig.spine1) {
                    t.* = 1;
                    break;
                }
            }
        }

        const styled = rig.model.meshCount > 0 and rig.model.meshes[0].colors != null;

        if (!styled) inflate(&rig.model, 0.032);

        if (neck != null and !styled) {
            const n = neck.?;
            const bind = rig.model.skeleton.bindPose;
            const low = bind[n].translation.y - 0.02;
            const high = bind[rig.bones.head].translation.y + 0.035;

            cutNeck(&rig.model, n, low, high);
        }

        rig.gear = styled or rig.model.materialCount > 4;

        if (!rig.gear) {
            for (rig.model.materials[0..@intCast(rig.model.materialCount)], 0..) |*m, i| {
                m.maps[0].color = switch (i) {
                    1 => .{ .r = 128, .g = 122, .b = 86, .a = 255 },
                    else => .{ .r = 70, .g = 70, .b = 66, .a = 255 },
                };
            }
        }

        const dir = std.fs.path.dirname(path) orelse ".";

        if (!oldWanted()) {
            for (looks, shared.characters.wire_ids) |name, i| {
                if (only != null and only.? != i) continue;

                rig.looks[i] = loadLook(dir, name);
                rig.looks_loaded |= @as(u32, 1) << @intCast(i);
            }
        }

        rig.ok = true;

        return rig;
    }

    pub fn loadLookAt(rig: *Rig, path: [:0]const u8, id: u8) void {
        const index = shared.characters.index(id);
        const i = shared.characters.wire_ids[index];
        const bit = @as(u32, 1) << @intCast(i);

        if (rig.looks_loaded & bit != 0 or oldWanted()) return;

        rig.looks[i] = loadLook(std.fs.path.dirname(path) orelse ".", looks[index]);
        rig.looks_loaded |= bit;
    }

    pub fn looksLeft(rig: *const Rig) bool {
        for (shared.characters.wire_ids) |i| {
            if (rig.looks_loaded & (@as(u32, 1) << @intCast(i)) == 0) return true;
        }

        return false;
    }

    pub fn loadMoreLooks(rig: *Rig, path: [:0]const u8) bool {
        for (shared.characters.wire_ids) |i| {
            if (rig.looks_loaded & (@as(u32, 1) << @intCast(i)) != 0) continue;

            rig.loadLookAt(path, i);

            return rig.looks_loaded & (@as(u32, 1) << @intCast(i)) != 0;
        }

        return false;
    }

    pub fn loadRobot(rig: *Rig, i: usize) void {
        const bit = @as(u32, 1) << @intCast(robotart.first + i);

        if (rig.looks_loaded & bit != 0 or oldWanted()) return;

        var buf: [1024]u8 = undefined;
        const dir = std.fs.path.dirname(assets.file(&buf, "characters/soldier.glb")) orelse ".";

        rig.looks[robotart.first + i] = loadLook(dir, robots[i]);
        robotart.load(dir, i);
        rig.looks_loaded |= bit;
        robots_ready[i] = rig.looks[robotart.first + i].ok;
    }

    pub fn loadRobots(rig: *Rig) void {
        for (0..robots.len) |i| rig.loadRobot(i);
    }

    pub fn nextLookReady(rig: *const Rig) bool {
        for (looks, shared.characters.wire_ids) |name, i| {
            if (rig.looks_loaded & (@as(u32, 1) << @intCast(i)) == 0) return ahead.settled("look {s}", .{name});
        }

        return true;
    }

    pub fn startLooks(done: u32) void {
        if (oldWanted()) return;

        for (looks, shared.characters.wire_ids) |name, i| {
            if (done & (@as(u32, 1) << @intCast(i)) == 0) ahead.start("look {s}", .{name});
        }
    }

    pub fn finishLooks(rig: *Rig, path: [:0]const u8) void {
        while (rig.loadMoreLooks(path)) {}
    }

    pub fn wear(rig: *const Rig, look: usize, level: usize, bones: [*c]rl.Matrix) rl.Model {
        const l = rig.looks[@min(look, rig.looks.len - 1)];

        if (old_soldiers or !l.ok) {
            var model = rig.model;

            model.boneMatrices = bones;

            return model;
        }

        var model = l.lods[l.slot(level)];

        model.boneMatrices = bones;

        if (l.fit) |fit| {
            const count: usize = @intCast(@min(model.skeleton.boneCount, max_bones));

            for (fitted[0..count], fit[0..count], 0..) |*out, m, b| out.* = fitBone(bones[b], m);

            model.boneMatrices = &fitted;
        }

        return model;
    }

    fn frame(rig: *const Rig, clip: Clip, time: f32) f32 {
        const a = rig.anims[rig.clips[@backingInt(clip)]];
        const count: f32 = @floatFromInt(@max(a.keyframeCount, 1));
        const f = time * fps;

        if (clip.single()) return @min(f, count - 1);

        return @mod(f, count);
    }

    fn anim(rig: *const Rig, clip: Clip) rl.ModelAnimation {
        return rig.anims[rig.clips[@backingInt(clip)]];
    }

    fn posed(rig: *const Rig, track: Track, bone: usize) Vec3 {
        const from = rig.bonePos(track.prev, track.prev_time, bone);
        const to = rig.bonePos(track.clip, track.time, bone);

        return from.lerp(to, track.blend);
    }

    fn bonePos(rig: *const Rig, clip: Clip, time: f32, bone: usize) Vec3 {
        const a = rig.anim(clip);
        const last: usize = @intCast(@max(a.keyframeCount - 1, 0));
        const f = rig.frame(clip, time);
        const k0: usize = @min(@as(usize, @intFromFloat(@floor(f))), last);
        const k1: usize = if (clip.single()) @min(k0 + 1, last) else (k0 + 1) % (last + 1);
        const k = f - @floor(f);
        const p0 = a.keyframePoses[k0][bone].translation;
        const p1 = a.keyframePoses[k1][bone].translation;

        return .{ .x = p0.x + (p1.x - p0.x) * k, .y = p0.y + (p1.y - p0.y) * k, .z = p0.z + (p1.z - p0.z) * k };
    }
};

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

var robots_ready: [robots.len]bool = @splat(false);

fn oldWanted() bool {
    if (!assets.mobile) return std.c.getenv("DF_OLDCHAR") != null;

    var prop: [92]u8 = @splat(0);

    return __system_property_get("debug.df.oldchar", &prop) > 0 and prop[0] == '1';
}

var prefetch: ?std.Thread = null;
var prefetched: [*c]rl.ModelAnimation = null;
var prefetched_count: c_int = 0;
var prefetch_done = std.atomic.Value(bool).init(false);

pub fn prefetchAnims(path: [:0]const u8) void {
    if (prefetch != null) return;

    prefetch_done.store(false, .release);
    prefetch = std.Thread.spawn(.{}, bakeAnims, .{path}) catch null;
}

pub fn animsReady() bool {
    return prefetch == null or prefetch_done.load(.acquire);
}

fn bakeAnims(path: [:0]const u8) void {
    prefetched = rl.LoadModelAnimations(path.ptr, &prefetched_count);
    prefetch_done.store(true, .release);
}

fn loadLook(dir: []const u8, name: []const u8) Look {
    const tag = ahead.tag("look {s}", .{name});

    defer tag.end();

    var look: Look = .{};

    for (&look.lods, 0..) |*lod, k| {
        var buf: [512]u8 = undefined;
        const path = (if (k == 0)
            std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glb", .{ dir, name }, 0)
        else
            std.fmt.bufPrintSentinel(&buf, "{s}/{s}.lod{d}.glb", .{ dir, name, k }, 0)) catch return look;

        if (!assets.exists(path)) {
            if (k == 3) break;

            return look;
        }

        assets.pace();

        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0 or model.materialCount < 2 or model.boneMatrices == null) {
            if (k == 3) break;

            return look;
        }

        lod.* = model;
        look.count = k + 1;
    }

    const own = &look.lods[0].materials[1].maps[rl.MATERIAL_MAP_ALBEDO];
    var path_buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&path_buf, "{s}/{s}.glb", .{ dir, name }, 0) catch return look;

    etc.apply(look.lods[0], path);

    if (!assets.mobile and own.texture.id != 0 and own.texture.mipmaps <= 1) {
        rl.GenTextureMipmaps(&own.texture);
    }

    if (!assets.mobile) mips.surface(own.texture);

    for (look.lods[1..look.count]) |lod| lod.materials[1].maps[rl.MATERIAL_MAP_ALBEDO].texture = own.texture;

    if (loadRelief(dir, name)) |relief| {
        for (look.lods[0..look.count]) |lod| lod.materials[1].maps[rl.MATERIAL_MAP_NORMAL].texture = relief;
    }

    for (look.lods[0..look.count], 0..) |*lod, k| {
        lod.materials[1].maps[rl.MATERIAL_MAP_ALBEDO].value = outfit_mod.calm(name);
        _ = outfit_mod.add(lod, dir, name, k);
    }

    for (look.lods[0..look.count]) |lod| mesh.dropCpu(lod);

    look.card = loadCard(dir, name);
    look.mask = loadMask(dir, name);
    look.mean = loadMeans(dir, name);
    look.fit = loadFit(dir, name);
    look.ok = true;

    return look;
}

fn loadRelief(dir: []const u8, name: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.normal.{s}", .{ dir, name, if (assets.mobile) "etc" else "jpg" }, 0) catch return null;

    if (assets.mobile) return etc.load(path);

    if (!assets.exists(path)) return null;

    var texture = rl.LoadTexture(path.ptr);

    if (texture.id == 0) return null;

    rl.GenTextureMipmaps(&texture);
    mips.surface(texture);
    if (assets.mobile) rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

    return texture;
}

pub fn loadMask(dir: []const u8, name: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;

    if (assets.mobile) {
        const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.mask.etc", .{ dir, name }, 0) catch return null;

        return etc.load(path);
    }

    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.mask.png", .{ dir, name }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const texture = mips.load(path.ptr);

    if (texture.id == 0) return null;

    mips.surface(texture);

    return texture;
}

var fitted: [max_bones]rl.Matrix = undefined;

fn fitBone(bone: rl.Matrix, fit: rl.Matrix) rl.Matrix {
    return .{
        .m0 = bone.m0 * fit.m0 + bone.m4 * fit.m1 + bone.m8 * fit.m2,
        .m1 = bone.m1 * fit.m0 + bone.m5 * fit.m1 + bone.m9 * fit.m2,
        .m2 = bone.m2 * fit.m0 + bone.m6 * fit.m1 + bone.m10 * fit.m2,
        .m3 = 0,
        .m4 = bone.m0 * fit.m4 + bone.m4 * fit.m5 + bone.m8 * fit.m6,
        .m5 = bone.m1 * fit.m4 + bone.m5 * fit.m5 + bone.m9 * fit.m6,
        .m6 = bone.m2 * fit.m4 + bone.m6 * fit.m5 + bone.m10 * fit.m6,
        .m7 = 0,
        .m8 = bone.m0 * fit.m8 + bone.m4 * fit.m9 + bone.m8 * fit.m10,
        .m9 = bone.m1 * fit.m8 + bone.m5 * fit.m9 + bone.m9 * fit.m10,
        .m10 = bone.m2 * fit.m8 + bone.m6 * fit.m9 + bone.m10 * fit.m10,
        .m11 = 0,
        .m12 = bone.m0 * fit.m12 + bone.m4 * fit.m13 + bone.m8 * fit.m14 + bone.m12,
        .m13 = bone.m1 * fit.m12 + bone.m5 * fit.m13 + bone.m9 * fit.m14 + bone.m13,
        .m14 = bone.m2 * fit.m12 + bone.m6 * fit.m13 + bone.m10 * fit.m14 + bone.m14,
        .m15 = 1,
    };
}

fn loadFit(dir: []const u8, name: []const u8) ?[max_bones]rl.Matrix {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.fit", .{ dir, name }, 0) catch return null;

    if (!assets.exists(path)) return null;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return null;

    defer rl.UnloadFileData(raw);

    const row = 12 * @sizeOf(f32);
    const count = @min(@as(usize, @intCast(size)) / row, max_bones);
    var out: [max_bones]rl.Matrix = @splat(.{ .m0 = 1, .m4 = 0, .m8 = 0, .m12 = 0, .m1 = 0, .m5 = 1, .m9 = 0, .m13 = 0, .m2 = 0, .m6 = 0, .m10 = 1, .m14 = 0, .m3 = 0, .m7 = 0, .m11 = 0, .m15 = 1 });

    for (out[0..count], 0..) |*m, b| {
        var v: [12]f32 = undefined;

        for (&v, 0..) |*x, k| x.* = @bitCast(std.mem.readInt(u32, raw[b * row + k * 4 ..][0..4], .little));

        m.* = .{ .m0 = v[0], .m4 = v[1], .m8 = v[2], .m12 = v[3], .m1 = v[4], .m5 = v[5], .m9 = v[6], .m13 = v[7], .m2 = v[8], .m6 = v[9], .m10 = v[10], .m14 = v[11], .m3 = 0, .m7 = 0, .m11 = 0, .m15 = 1 };
    }

    return out;
}

var card_index: [6]u16 = .{ 0, 1, 2, 0, 2, 3 };

fn loadCard(dir: []const u8, name: []const u8) ?Card {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.card.{s}", .{ dir, name, if (assets.mobile) "etc" else "png" }, 0) catch return null;

    if (!assets.mobile and !assets.exists(path)) return null;

    const texture = if (assets.mobile) etc.load(path) orelse return null else mips.load(path.ptr);

    if (texture.id == 0) return null;

    if (!assets.mobile) mips.surface(texture);

    const stem = std.fmt.bufPrint(&buf, "{s}.card", .{name}) catch return null;
    var card: Card = .{
        .quads = undefined,
        .material = rl.LoadMaterialDefault(),
        .mask = loadMask(dir, stem),
        .mean = loadMeans(dir, stem),
    };

    card.material.maps[rl.MATERIAL_MAP_ALBEDO].texture = texture;

    for (&card.quads, 0..) |*q, k| {
        const left: f32 = @as(f32, @floatFromInt(k)) / card_frames;
        const right: f32 = @as(f32, @floatFromInt(k + 1)) / card_frames;
        var pos = [12]f32{ -0.5, 0, 0, 0.5, 0, 0, 0.5, 2, 0, -0.5, 2, 0 };
        var nrm = [12]f32{ 0, 0.6, 0.8, 0, 0.6, 0.8, 0, 0.6, 0.8, 0, 0.6, 0.8 };
        var uv = [8]f32{ left, 1, right, 1, right, 0, left, 0 };
        var idx = card_index;

        q.* = std.mem.zeroes(rl.Mesh);
        q.vertexCount = 4;
        q.triangleCount = 2;
        q.vertices = &pos;
        q.normals = &nrm;
        q.texcoords = &uv;
        q.indices = &idx;
        rl.UploadMesh(q, false);
        q.vertices = null;
        q.normals = null;
        q.texcoords = null;
        q.indices = &card_index;
    }

    return card;
}

fn drawCard(r: *gfx.Renderer, card: *const Card, colors: u16, pos: Vec3, basis: Basis, eye: Vec3, size: f32) void {
    const to: Vec3 = .{ .x = eye.x - pos.x, .z = eye.z - pos.z };

    if (to.length() < 0.01) return;

    const face = to.normalize();
    const up: Vec3 = .{ .y = 1 };
    const step = std.math.tau / @as(f32, card_frames);
    const frame: i32 = @intFromFloat(@round(std.math.atan2(face.dot(basis.x), face.dot(basis.z)) / step));
    var material = card.material;

    const tinted = colors != 0 and card.mask != null;
    material.shader = r.lit;
    if (tinted) r.setParts(r.lit, card.mask, tints(colors), card.mean);
    defer if (tinted) r.setParts(r.lit, null, undefined, undefined);

    rl.DrawMesh(card.quads[@intCast(@mod(frame, card_frames))], material, mesh.transform(pos, .{ .x = up.cross(face), .y = up, .z = face }, size));
}

pub fn loadMeans(dir: []const u8, name: []const u8) [3]f32 {
    var buf: [512]u8 = undefined;
    const fallback: [3]f32 = .{ 0.5, 0.5, 0.5 };
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.parts", .{ dir, name }, 0) catch return fallback;
    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size) orelse return fallback;

    defer rl.UnloadFileData(raw);

    if (size < 12) return fallback;

    var out: [3]f32 = undefined;

    for (&out, 0..) |*m, k| m.* = @bitCast(std.mem.readInt(u32, raw[k * 4 ..][0..4], .little));

    return out;
}

pub fn dress(r: *gfx.Renderer, rig: *const Rig, look: usize, colors: u16) bool {
    const l = rig.looks[@min(look, rig.looks.len - 1)];

    if (colors == 0 or old_soldiers or !l.ok or l.mask == null) return false;

    r.setParts(r.lit_open, l.mask, tints(colors), l.mean);
    if (r.person_hide > 0) r.setParts(r.lit, l.mask, tints(colors), l.mean);

    return true;
}

pub fn undress(r: *gfx.Renderer) void {
    r.setParts(r.lit_open, null, undefined, undefined);
    if (r.person_hide > 0) r.setParts(r.lit, null, undefined, undefined);
}

pub fn lookOf(b: game_mod.Bot, slot: usize) usize {
    if (b.look == auto_look) return shared.characters.bot(slot);
    if (isRobot(b.look)) return if (robots_ready[b.look - robotart.first]) b.look else shared.characters.bot(slot);

    return shared.characters.normalize(b.look);
}

pub fn nameOf(b: game_mod.Bot, slot: usize) [:0]const u8 {
    if (isRobot(b.look)) return robotart.titles[b.look - robotart.first];

    return look_names[shared.characters.index(@intCast(lookOf(b, slot)))];
}

pub fn colorsOf(b: game_mod.Bot, slot: usize) u16 {
    if (b.look != auto_look or b.colors != 0) return b.colors;

    return bot_colors[(slot / looks.len) % bot_colors.len];
}

fn levelFor(px: f32, last: u8) u8 {
    const edges = [4]f32{ near_pixels, mid_pixels, far_pixels, card_pixels };
    var want: u8 = 0;

    for (edges) |e| {
        if (px < e) want += 1;
    }

    if (last > 4 or want == last) return want;

    const edge = edges[@min(want, last)];

    if (want + 1 == last or want == last + 1) {
        if (@abs(px - edge) < edge * hysteresis) return last;
    }

    return want;
}

fn inflate(model: *rl.Model, amount: f32) void {
    for (model.meshes[0..@intCast(model.meshCount)]) |*m| {
        if (m.vertices == null or m.normals == null) continue;

        const n: usize = @intCast(m.vertexCount);
        var i: usize = 0;

        while (i < n) : (i += 1) {
            const y = m.vertices[i * 3 + 1];
            const k: f32 = if (y > 1.55) 0.3 else 1;

            m.vertices[i * 3] += m.normals[i * 3] * amount * k;
            m.vertices[i * 3 + 1] += m.normals[i * 3 + 1] * amount * k;
            m.vertices[i * 3 + 2] += m.normals[i * 3 + 2] * amount * k;
        }

        rl.UpdateMeshBuffer(m.*, 0, m.vertices, @intCast(n * 3 * @sizeOf(f32)), 0);
    }
}

fn cutNeck(model: *rl.Model, neck: usize, low: f32, high: f32) void {
    for (model.meshes[0..@intCast(model.meshCount)]) |*m| {
        if (m.indices == null or m.boneIndices == null or m.boneWeights == null) continue;

        const tris: usize = @intCast(m.triangleCount);
        const idx = m.indices[0 .. tris * 3];
        var t: usize = 0;

        while (t < tris) : (t += 1) {
            var hit = false;

            var in_band: u8 = 0;

            for (idx[t * 3 .. t * 3 + 3]) |v| {
                const y = m.vertices[@as(usize, v) * 3 + 1];
                const x = m.vertices[@as(usize, v) * 3];

                if (y > low and y < high and @abs(x) < 0.14) in_band += 1;
            }

            if (in_band == 3) hit = true;

            for (idx[t * 3 .. t * 3 + 3]) |v| {
                const base = @as(usize, v) * 4;
                var best: usize = 0;

                for (1..4) |k| {
                    if (m.boneWeights[base + k] > m.boneWeights[base + best]) best = k;
                }

                if (m.boneIndices[base + best] == neck) hit = true;
            }

            if (hit) {
                idx[t * 3 + 1] = idx[t * 3];
                idx[t * 3 + 2] = idx[t * 3];
            }
        }

        rl.UpdateMeshBuffer(m.*, 6, m.indices, @intCast(tris * 3 * @sizeOf(c_ushort)), 0);
    }
}

pub const Kit = struct {
    helmet: rl.Mesh,
    rig: rl.Mesh,
    pack: rl.Mesh,
    harness: ?*const Harness,

    pub fn build() Kit {
        var h: mesh.Builder = .{};

        h.style = .{ .color = .{ 150, 144, 100 } };
        h.sphere(.{ .y = 0.1, .z = -0.01 }, 0.16, 7, 10);
        h.cylinder(.{ .y = 0.045, .z = -0.01 }, .{ .y = 0.065, .z = -0.01 }, 0.175, 10, true);
        h.style = .{ .color = .{ 44, 46, 50 } };
        h.slab(0, &.{ .{ 0.06, -0.07 }, .{ 0.15, -0.05 }, .{ 0.16, 0.03 }, .{ 0.1, 0.05 }, .{ 0.05, 0.0 } }, 0.105, 0.015);
        h.style = .{ .color = .{ 30, 32, 36 } };
        h.box(.{ .y = 0.035, .z = 0.15 }, Basis.world, .{ .x = 0.1, .y = 0.028, .z = 0.025 });
        h.style = .{ .color = .{ 70, 80, 90 } };
        h.box(.{ .x = 0.045, .y = 0.035, .z = 0.172 }, Basis.world, .{ .x = 0.035, .y = 0.02, .z = 0.006 });
        h.box(.{ .x = -0.045, .y = 0.035, .z = 0.172 }, Basis.world, .{ .x = 0.035, .y = 0.02, .z = 0.006 });

        const helmet = h.finish();
        var c: mesh.Builder = .{};

        c.style = .{ .color = .{ 58, 60, 62 } };
        c.slab(0, &.{ .{ -0.17, -0.26 }, .{ 0.17, -0.28 }, .{ 0.2, 0.1 }, .{ 0.13, 0.2 }, .{ -0.13, 0.2 }, .{ -0.2, 0.1 } }, 0.22, 0.04);
        c.style = .{ .color = .{ 48, 50, 52 } };
        c.box(.{ .x = -0.09, .y = -0.15, .z = 0.2 }, Basis.world, .{ .x = 0.055, .y = 0.075, .z = 0.04 });
        c.box(.{ .x = 0.0, .y = -0.15, .z = 0.2 }, Basis.world, .{ .x = 0.055, .y = 0.075, .z = 0.04 });
        c.box(.{ .x = 0.09, .y = -0.15, .z = 0.2 }, Basis.world, .{ .x = 0.055, .y = 0.075, .z = 0.04 });

        const vest = c.finish();
        var p: mesh.Builder = .{};

        p.style = .{ .color = .{ 62, 64, 58 } };
        p.slab(0, &.{ .{ -0.27, -0.2 }, .{ -0.17, -0.22 }, .{ -0.15, 0.12 }, .{ -0.27, 0.14 } }, 0.14, 0.03);

        return .{ .helmet = helmet, .rig = vest, .pack = p.finish(), .harness = Harness.load() };
    }
};

const Harness = struct {
    const levels = 2;
    const joint_count = 53;

    material: [2]rl.Material,
    parts: [robotart.first][levels]rl.Mesh,
    mounts: [robotart.first]Mount,
    slot: [1]c_int = .{1},

    const Mount = struct {
        frame: rl.Matrix,
        joints: [4]u8,
        weights: [4]f32,
    };

    const Reader = struct {
        raw: []const u8,
        at: usize = 0,

        fn take(r: *Reader, comptime T: type) T {
            const size = @sizeOf(T);
            const bytes = r.raw[r.at..][0..size];

            r.at += size;

            if (T == f32) return @bitCast(std.mem.readInt(u32, bytes, .little));

            return std.mem.readInt(T, bytes, .little);
        }
    };

    fn load() ?*const Harness {
        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, "characters/harness.bin");
        var size: c_int = 0;
        const raw = rl.LoadFileData(path.ptr, &size) orelse return null;

        defer rl.UnloadFileData(raw);

        if (size < 16 or !std.mem.eql(u8, raw[0..4], "DFH1")) return null;

        const near = pack("characters/jetpack.glb") orelse return null;
        const far = pack("characters/jetpack.lod.glb") orelse return null;
        const out = std.heap.page_allocator.create(Harness) catch return null;
        var reader: Reader = .{ .raw = raw[0..@intCast(size)], .at = 4 };
        const shade: f32 = reader.take(f32);
        const rough: f32 = reader.take(f32);
        const tone: [4]u8 = .{ unorm(shade), unorm(shade), unorm(shade), unorm(rough) };
        const own = near.materials[@intCast(near.meshMaterial[0])];

        out.* = .{ .material = .{ own, own }, .parts = undefined, .mounts = undefined };

        for (&out.mounts, &out.parts, 0..) |*mount, *parts, id| {
            var row: [12]f32 = undefined;

            for (&row) |*v| v.* = reader.take(f32);
            for (&mount.joints) |*v| v.* = reader.take(u8);
            for (&mount.weights) |*v| v.* = @as(f32, @floatFromInt(reader.take(u8))) / 255;

            if (shared.characters.normalize(@intCast(id)) != id and std.mem.allEqual(u8, reader.raw[reader.at..][0..8], 0)) {
                reader.at += 8;
                continue;
            }

            mount.frame = .{ .m0 = row[0], .m4 = row[1], .m8 = row[2], .m12 = row[3], .m1 = row[4], .m5 = row[5], .m9 = row[6], .m13 = row[7], .m2 = row[8], .m6 = row[9], .m10 = row[10], .m14 = row[11], .m15 = 1 };
            parts[0] = join(near.meshes[0], mount.*, tone, &reader);
            parts[1] = join(far.meshes[0], mount.*, tone, &reader);
        }

        rl.UnloadMesh(near.meshes[0]);
        rl.UnloadMesh(far.meshes[0]);

        return out;
    }

    fn pack(file: []const u8) ?rl.Model {
        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, file);

        if (!assets.exists(path)) return null;

        const model = rl.LoadModel(path.ptr);

        if (model.meshCount != 1 or model.meshes[0].indices == null) {
            rl.UnloadModel(model);

            return null;
        }

        etc.apply(model, path);

        return model;
    }

    fn unorm(v: f32) u8 {
        return @intFromFloat(@round(std.math.clamp(v, 0, 1) * 255));
    }

    fn array(comptime T: type, count: usize) []T {
        const memory: [*]T = @ptrCast(@alignCast(rl.MemAlloc(@intCast(count * @sizeOf(T))).?));

        return memory[0..count];
    }

    fn join(body: rl.Mesh, mount: Mount, tone: [4]u8, reader: *Reader) rl.Mesh {
        const base: usize = @intCast(body.vertexCount);
        const base_indices: usize = @intCast(body.triangleCount * 3);
        const extra: usize = reader.take(u16);
        const extra_indices: usize = reader.take(u16);
        const count = base + extra;
        const at = array(f32, count * 3);
        const normals = array(f32, count * 3);
        const uv = array(f32, count * 2);
        const colors = array(u8, count * 4);
        const joints = array(u8, count * 4);
        const weights = array(f32, count * 4);
        const indices = array(c_ushort, base_indices + extra_indices);
        const m = mount.frame;

        for (0..base) |i| {
            const p = body.vertices[i * 3 ..][0..3];
            const n = body.normals[i * 3 ..][0..3];

            at[i * 3 ..][0..3].* = .{
                m.m0 * p[0] + m.m4 * p[1] + m.m8 * p[2] + m.m12,
                m.m1 * p[0] + m.m5 * p[1] + m.m9 * p[2] + m.m13,
                m.m2 * p[0] + m.m6 * p[1] + m.m10 * p[2] + m.m14,
            };

            const facing: Vec3 = .{
                .x = m.m0 * n[0] + m.m4 * n[1] + m.m8 * n[2],
                .y = m.m1 * n[0] + m.m5 * n[1] + m.m9 * n[2],
                .z = m.m2 * n[0] + m.m6 * n[1] + m.m10 * n[2],
            };
            const unit = facing.normalize();

            normals[i * 3 ..][0..3].* = .{ unit.x, unit.y, unit.z };
            uv[i * 2 ..][0..2].* = body.texcoords[i * 2 ..][0..2].*;
            colors[i * 4 ..][0..4].* = tone;
            joints[i * 4 ..][0..4].* = mount.joints;
            weights[i * 4 ..][0..4].* = mount.weights;
        }

        for (at[base * 3 ..]) |*v| v.* = @as(f32, @floatFromInt(reader.take(i16))) / 8192;
        for (normals[base * 3 ..]) |*v| v.* = @as(f32, @floatFromInt(reader.take(i8))) / 127;
        for (uv[base * 2 ..]) |*v| v.* = @as(f32, @floatFromInt(reader.take(u16))) / 65535;

        for (base..count) |i| {
            const dark = reader.take(u8);

            colors[i * 4 ..][0..4].* = .{ dark, dark, dark, reader.take(u8) };
        }

        for (joints[base * 4 ..]) |*v| v.* = reader.take(u8);
        for (weights[base * 4 ..]) |*v| v.* = @as(f32, @floatFromInt(reader.take(u8))) / 255;
        for (indices[0..base_indices], body.indices[0..base_indices]) |*v, k| v.* = k;
        for (indices[base_indices..]) |*v| v.* = @intCast(base + reader.take(u16));

        var out = std.mem.zeroes(rl.Mesh);

        out.vertexCount = @intCast(count);
        out.triangleCount = @intCast(indices.len / 3);
        out.vertices = at.ptr;
        out.normals = normals.ptr;
        out.texcoords = uv.ptr;
        out.colors = colors.ptr;
        out.boneCount = joint_count;
        out.boneIndices = joints.ptr;
        out.boneWeights = weights.ptr;
        out.indices = indices.ptr;
        rl.UploadMesh(&out, false);

        var holder = std.mem.zeroes(rl.Model);

        holder.meshCount = 1;
        holder.meshes = @ptrCast(&out);
        mesh.dropCpu(holder);

        return out;
    }

    fn worn(h: *const Harness, look: usize, level: usize, bones: [*c]rl.Matrix) rl.Model {
        var model = std.mem.zeroes(rl.Model);

        model.meshCount = 1;
        model.materialCount = 2;
        model.meshes = @constCast(&h.parts[look][@min(level, levels - 1)]);
        model.materials = @constCast(&h.material);
        model.meshMaterial = @constCast(&h.slot);
        model.skeleton.boneCount = joint_count;
        model.boneMatrices = bones;

        return model;
    }

    fn seat(h: *const Harness, look: usize, bones: [*c]const rl.Matrix) rl.Matrix {
        const mount = h.mounts[look];
        var out = std.mem.zeroes(rl.Matrix);
        const sum: *[16]f32 = @ptrCast(&out);

        for (mount.joints, mount.weights) |joint, weight| {
            const part = fitBone(bones[joint], mount.frame);
            const cells: *const [16]f32 = @ptrCast(&part);

            for (sum, cells) |*total, cell| total.* += cell * weight;
        }

        return out;
    }
};

fn turn(b: Basis, axis: Vec3, angle: f32) Basis {
    const c = @cos(angle);
    const s = @sin(angle);
    const spin = struct {
        fn by(v: Vec3, k: Vec3, cs: f32, sn: f32) Vec3 {
            return v.scale(cs).add(k.cross(v).scale(sn)).add(k.scale(k.dot(v) * (1 - cs)));
        }
    }.by;

    return .{ .x = spin(b.x, axis, c, s), .y = spin(b.y, axis, c, s), .z = spin(b.z, axis, c, s) };
}

fn steelBasis(g: *const game_mod.Game, b: game_mod.Bot, slot: usize, body: Basis) Basis {
    return parry.wielded(g, slot, swordBasis(b, Basis.facing(body.z)));
}

fn swordBasis(b: game_mod.Bot, base: Basis) Basis {
    var pitch: f32 = 0.9;
    var roll: f32 = 0;

    if (b.stagger > 0) {
        pitch = 1.8;
        roll = 0.4;
    } else if (b.swing >= 0) {
        const wind: f32 = 0.33;
        const hit: f32 = 0.5;

        pitch = if (b.swing < wind)
            0.9 + (b.swing / wind) * 1.4
        else if (b.swing < hit)
            2.3 - ((b.swing - wind) / (hit - wind)) * 3.0
        else
            -0.7 + @min(1, (b.swing - hit) / 0.35) * 1.6;
    } else if (b.guard >= 0) {
        pitch = 0.25;
        roll = 1.45;
    }

    return turn(turn(base, base.x, pitch), base.z, roll);
}

const max_bones = 56;

const max_joints = 64;

const Pose = struct {
    bones: [max_bones]rl.Matrix,
    current: [max_bones]rl.Transform,
    joints: [max_joints]rl.Transform,
    frame: [1][*c]rl.Transform,
    look: usize,
};

var poses: [17]Pose = undefined;

fn settleStride(rig: *const Rig, clip: Clip, hip_height: f32, heel_height: f32) void {
    const anim = rig.anim(clip);
    const frames = anim.keyframePoses[0..@intCast(anim.keyframeCount)];
    const sk = &rig.sit;
    var hip_bottom = std.math.inf(f32);
    var foot_bottom: [2]f32 = @splat(std.math.inf(f32));

    for (frames) |frame| {
        hip_bottom = @min(hip_bottom, frame[sk.hips].translation.y);
        for (sk.legs, &foot_bottom) |leg, *bottom| bottom.* = @min(bottom.*, frame[leg.end].translation.y);
    }

    // Keep the original horizontal foot tracks and joint lengths while reducing bounce.
    for (frames) |frame| {
        const joints = frame[0..@intCast(rig.model.skeleton.boneCount)];
        const drop = (joints[sk.hips].translation.y - hip_bottom) * (1 - hip_height);

        for (joints) |*joint| joint.translation.y -= drop;

        for (sk.legs, foot_bottom, 0..) |leg, bottom, i| {
            var target = joints[leg.end].translation;
            target.y = bottom + (target.y + drop - bottom) * heel_height;

            // These forward clips extend the leg almost straight at contact. A
            // pole derived from that frame can cross the hip-to-ankle line
            // after the height adjustment and flip the knee and thigh twist.
            ride.placeFoot(sk, joints, i, target, .{ .x = 0, .y = 0, .z = 1 }, false);
        }
    }
}

const Posing = struct {
    rig: *const Rig,
    shown: []const usize,
    carries: []const ?LocalCarry,
    pitches: []const f32,
    near: []const bool,
    skin: bool,
    acts: []const strokes.Act,
    falls: []const ?parachute.Limbs,
    swords: []const ?u8 = &.{},
    steels: []const ?Steel = &.{},
};

const Steel = struct { basis: Basis, raised: f32, offset: Vec3 };

fn fistAt(rig: *const Rig, joints: []const rl.Transform) Vec3 {
    var middle: Vec3 = .{};

    for (rig.sit.hands[1].digits[1]) |joint| middle = middle.add(jointAt(&joints[joint]).scale(1.0 / 3.0));

    return middle;
}

fn weaponOffset(basis: Basis, point: Vec3) Vec3 {
    return basis.x.scale(point.x).add(basis.y.scale(point.y)).add(basis.z.scale(point.z));
}

const LocalCarry = struct {
    basis: Basis,
    class: shared.weapons.Class,
    sockets: render.CarrySockets,
    reload: ?render.CarryReload,
    loose: f32,
    swap: f32,
    offset: Vec3,
};

const Loose = struct {
    hand: Vec3,
    yaw: f32,
    pitch: f32,

    fn mix(a: Loose, b: Loose, k: f32) Loose {
        return .{
            .hand = a.hand.lerp(b.hand, k),
            .yaw = a.yaw + (b.yaw - a.yaw) * k,
            .pitch = a.pitch + (b.pitch - a.pitch) * k,
        };
    }
};

const long_rest: Loose = .{ .hand = .{ .x = -0.10, .y = -0.27, .z = 0.33 }, .yaw = 0.42, .pitch = -0.30 };
const long_stroll: Loose = .{ .hand = .{ .x = -0.09, .y = -0.39, .z = 0.29 }, .yaw = 0.62, .pitch = -0.34 };
const long_jog: Loose = .{ .hand = .{ .x = -0.12, .y = -0.37, .z = 0.29 }, .yaw = 0.62, .pitch = -0.04 };
const long_dash: Loose = .{ .hand = .{ .x = -0.15, .y = -0.37, .z = 0.27 }, .yaw = 0.78, .pitch = 0.10 };
const short_rest: Loose = .{ .hand = .{ .x = -0.16, .y = -0.16, .z = 0.36 }, .yaw = 0.12, .pitch = -0.35 };
const short_stroll: Loose = .{ .hand = .{ .x = -0.10, .y = -0.37, .z = 0.30 }, .yaw = 0.22, .pitch = -0.50 };
const short_jog: Loose = .{ .hand = .{ .x = -0.12, .y = -0.35, .z = 0.30 }, .yaw = 0.22, .pitch = -0.16 };
const short_dash: Loose = .{ .hand = .{ .x = -0.14, .y = -0.35, .z = 0.28 }, .yaw = 0.24, .pitch = 0.02 };
const long_cross: Loose = .{ .hand = .{ .x = -0.06, .y = -0.37, .z = 0.31 }, .yaw = 0.55, .pitch = 0.8 };
const long_low: Loose = .{ .hand = .{ .x = -0.10, .y = -0.27, .z = 0.33 }, .yaw = 0.30, .pitch = -0.78 };
const long_front: Loose = .{ .hand = .{ .x = -0.12, .y = -0.24, .z = 0.34 }, .yaw = 0.14, .pitch = -0.50 };
const short_cross: Loose = .{ .hand = .{ .x = 0.02, .y = -0.06, .z = 0.34 }, .yaw = 0.2, .pitch = 0.7 };

const shoulder_seat: Vec3 = .{ .x = 0.02, .y = 0.06, .z = 0.08 };
const rest_seat: Vec3 = .{ .x = 0.05, .y = -0.10, .z = 0.12 };

fn bareSeat(class: shared.weapons.Class) Vec3 {
    return switch (class) {
        .launcher => .{ .x = 0.20, .y = 0.05, .z = -0.28 },
        .special => .{ .x = 0.10, .y = -0.24, .z = -0.32 },
        else => .{ .x = 0.03, .y = -0.03, .z = -0.44 },
    };
}

const rests = [_]Loose{ long_low, long_rest, long_front };

fn longRest(self: posture.Self) Loose {
    const base = rests[@as(usize, @intFromFloat(@max(self.seed, 0))) % 3];

    return .{ .hand = base.hand, .yaw = base.yaw + self.pick(13) * 0.10, .pitch = base.pitch + self.pick(14) * 0.09 };
}

fn looseCarry(walk: *const gait.Gait, stocked: bool) Loose {
    const rest = if (stocked) longRest(walk.self) else short_rest;
    const stroll = if (stocked) long_stroll else short_stroll;
    const jog = if (stocked) long_jog else short_jog;
    const dash = if (stocked) long_dash else short_dash;
    const cross = if (stocked) long_cross else short_cross;
    const moving = stroll.mix(jog, walk.motion.jog);
    const turned = eased(shared.math.clamp01(walk.face / 1.2)) * (1 - walk.motion.weight);

    return rest.mix(moving, @max(walk.motion.weight, walk.slide)).mix(dash, walk.sprint_carry * (1 - walk.slide)).mix(cross, turned);
}

const dash_lean: f32 = 0.22;
const jog_lean: f32 = 0.10;
const walk_lean: f32 = 0.02;
const chest_walk: f32 = 1.35;
const chest_run: f32 = 1.15;
const torso_share: f32 = 0.34;
const head_reach: f32 = 1.22;

fn torsoTurn(walk: *const gait.Gait, loose: f32) f32 {
    const share = 1 - loose * (0.15 + (0.85 - torso_share) * walk.motion.weight);

    return std.math.clamp(-walk.face * share, -1.3, 1.3);
}

fn headTurn(walk: *const gait.Gait) f32 {
    return head_reach * std.math.tanh(-walk.face / head_reach * 1.12);
}

fn counterTurn(walk: *const gait.Gait, loose: f32) f32 {
    const share = chest_walk + (chest_run - chest_walk) * walk.motion.jog;

    return -walk.motion.twist * walk.motion.weight * (0.35 + (share - 0.35) * loose);
}

fn carryLean(walk: *const gait.Gait) f32 {
    return (walk_lean + jog_lean * walk.motion.jog + dash_lean * walk.sprint_carry) * walk.motion.weight;
}

fn localCarry(b: game_mod.Bot, walk: *const gait.Gait, aim: ?Vec3, stocked: bool, loose: f32) Basis {
    const carry = looseCarry(walk, stocked);
    const running = walk.sprint_carry;
    const beat = walk.motion.phase * std.math.tau;
    const rock = walk.motion.weight * (0.4 + 0.6 * walk.motion.jog + 0.8 * running);
    const facing = b.yaw + walk.face;
    const swing = counterTurn(walk, loose) * 0.9;
    const nod = @cos(beat * 2) * 0.022 * rock;
    const relaxed = shared.math.lookDir(facing + torsoTurn(walk, loose) * loose + carry.yaw + swing, carry.pitch + b.pitch * 0.35 * (1 - running) + nod);
    const level_aim = shared.math.lookDir(b.yaw, b.pitch);
    const dir = (aim orelse level_aim).lerp(relaxed, loose).normalize();
    const body = Basis.yawed(facing);
    const gun = Basis.facing(dir);

    const held: Basis = .{ .x = bodyLocal(body, gun.x), .y = bodyLocal(body, gun.y), .z = bodyLocal(body, gun.z) };

    if (aim != null) return held;

    const knocked = qnlerp(.{ .x = 0, .y = 0, .z = 0, .w = 1 }, walk.sway.tilt(facing), 0.4);

    return .{ .x = knock(knocked, held.x), .y = knock(knocked, held.y), .z = knock(knocked, held.z) };
}

fn knock(q: Quat, v: Vec3) Vec3 {
    const out = qrot(q, vector3(v));

    return .{ .x = out.x, .y = out.y, .z = out.z };
}

fn bodyLocal(basis: Basis, world: Vec3) Vec3 {
    return .{ .x = world.dot(basis.x), .y = world.dot(basis.y), .z = world.dot(basis.z) };
}

fn reachLimit(joints: []const rl.Transform, a: usize, b: usize, c: usize) f32 {
    const elbow = jointAt(&joints[b]);
    return elbow.distance(jointAt(&joints[a])) + elbow.distance(jointAt(&joints[c])) - 0.025;
}

fn inReach(p: Vec3, center: Vec3, radius: f32) Vec3 {
    const delta = p.sub(center);
    const length = delta.length();
    return if (length > radius) center.add(delta.scale(radius / length)) else p;
}

fn fitGrip(target: Vec3, right: Vec3, right_len: f32, left: Vec3, left_len: f32) Vec3 {
    const r = inReach(target, right, right_len);
    if (r.distance(left) <= left_len) return r;
    const l = inReach(target, left, left_len);
    if (l.distance(right) <= right_len) return l;

    // When both elbows are at their reach limits, the common wrist targets
    // lie on the intersection of the two reach spheres.
    const span = left.sub(right);
    const d = span.length();
    const axis = span.scale(1 / d);
    if (d >= right_len + left_len) return right.add(axis.scale(right_len));
    const along = (right_len * right_len - left_len * left_len + d * d) / (2 * d);
    const center = right.add(axis.scale(along));
    const off = target.sub(center);
    const cross = off.sub(axis.scale(off.dot(axis))).normalize();
    return center.add(cross.scale(@sqrt(@max(0, right_len * right_len - along * along))));
}

fn vector3(p: Vec3) rl.Vector3 {
    return .{ .x = p.x, .y = p.y, .z = p.z };
}

const Tilt = struct {
    yaw: f32,
    pitch: f32,
    roll: f32,

    fn of(joint: rl.Transform, bind: rl.Transform) Tilt {
        const q = qmul(joint.rotation, qconj(bind.rotation));
        const front = qrot(q, .{ .x = 0, .y = 0, .z = 1 });
        const side = qrot(q, .{ .x = 1, .y = 0, .z = 0 });

        return .{
            .yaw = std.math.atan2(front.x, front.z),
            .pitch = -std.math.asin(std.math.clamp(front.y, -1, 1)),
            .roll = std.math.asin(std.math.clamp(side.y, -1, 1)),
        };
    }

    fn turned(t: Tilt) Quat {
        return qmul(qaxis(0, 1, 0, t.yaw), qmul(qaxis(1, 0, 0, t.pitch), qaxis(0, 0, 1, t.roll)));
    }
};

fn steer(rig: *const Rig, joints: []rl.Transform, bone: usize, probe: usize, goal: Quat, share: f32) void {
    const now = qmul(joints[probe].rotation, qconj(rig.model.skeleton.bindPose[probe].rotation));

    ride.turn(&rig.sit, joints, bone, qnlerp(.{ .x = 0, .y = 0, .z = 0, .w = 1 }, qmul(goal, qconj(now)), share));
}

const clavicle_pixels: f32 = 90;
const support_reach: f32 = -0.26;
const firing_reach: f32 = 0.05;

fn squareUp(rig: *const Rig, joints: []rl.Transform, walk: *const gait.Gait, look: f32, loose: f32, stock: ?bool, hold: ?posture.Form, alive: posture.Life, near: bool, lean: f32) void {
    const sk = &rig.sit;
    const bind = rig.model.skeleton.bindPose;
    const w = if (walk.top.clip == .death) 1 - eased(walk.top_blend) else 1;

    if (w <= 0) return;

    const chest = Tilt.of(joints[sk.chest], bind[sk.chest]);
    const head = Tilt.of(joints[rig.bones.head], bind[rig.bones.head]);
    const swung = [2]Quat{ joints[sk.arms[0].root].rotation, joints[sk.arms[1].root].rotation };
    const motion = &walk.motion;
    const upright = (Tilt{
        .yaw = (if (hold) |h| h.chest * (1 - motion.weight * 0.35) else 0) + torsoTurn(walk, loose) + counterTurn(walk, loose),
        .pitch = lean + chest.pitch * 0.28 + carryLean(walk) + walk.fold - slide_back * walk.slide + look * 0.42 * @cos(walk.face) + (if (hold) |h| h.lean * (1 - motion.weight * 0.45) else 0) - alive.breath * 0.012,
        .roll = chest.roll * 0.1 - alive.sway * 0.02 * walk.stand + motion.bank * motion.weight * 0.35,
    }).turned();
    const goal = qmul(walk.sway.tilt(walk.yaw + walk.face), upright);

    steer(rig, joints, sk.spine1, sk.chest, goal, w / 3.0);
    steer(rig, joints, sk.spine2, sk.chest, goal, w / 2.0);
    steer(rig, joints, sk.chest, sk.chest, goal, w);

    if (stock == null) {
        const tuck = 0.42 * motion.weight * w;

        for (sk.arms, swung, [2]f32{ -tuck, tuck }) |arm, was, drop| {
            steer(rig, joints, arm.root, arm.root, qmul(was, qconj(bind[arm.root].rotation)), w * 0.6);
            ride.turn(sk, joints, arm.root, qaxis(0, 0, 1, drop));
        }
    } else if (near) {
        for (sk.arms, [2]f32{ support_reach, firing_reach }) |arm, reach| {
            const clavicle: usize = @intCast(rig.model.skeleton.bones[arm.root].parent);

            steer(rig, joints, clavicle, clavicle, qmul(goal, qaxis(0, 1, 0, reach * (1 - loose * 0.5))), w * 0.85);
        }
    }

    const gaze = (Tilt{
        .yaw = headTurn(walk) + (if (hold == null) head.yaw * 0.35 else alive.glance * 0.16),
        .pitch = (if (hold == null) head.pitch * 0.3 else alive.breath * 0.006) + look * 0.6,
        .roll = head.roll * 0.15 + (if (hold) |h| h.tilt else 0),
    }).turned();

    steer(rig, joints, sk.neck, rig.bones.head, gaze, w * 0.5);
    steer(rig, joints, rig.bones.head, rig.bones.head, gaze, w);
}

const low_sink: f32 = 0.5;
const slide_sink: f32 = 0.56;
const slide_back: f32 = 0.20;
const slide_ankle = [3]f32{ 0.115, 0.095, -0.17 };
const slide_toe: f32 = 2.45;

fn sinkOf(walk: *const gait.Gait) f32 {
    const stood = walk.low * low_sink * (1 - walk.motion.weight * 0.2) + walk.drop + walk.dip;

    return stood + (slide_sink - stood) * walk.slide;
}

fn stoop(rig: *const Rig, joints: []rl.Transform, walk: *const gait.Gait, size: f32) void {
    const sink = sinkOf(walk) / scale;

    if (sink < 0.004 and @abs(walk.footing[0]) + @abs(walk.footing[1]) < 0.004) return;

    const bind = rig.model.skeleton.bindPose;

    for (rig.sit.legs, 0..) |leg, i| {
        const side: f32 = if (i == 0) 1 else -1;
        var ankle = joints[leg.end].translation;

        ankle.y += sink + walk.footing[i] * (1 - walk.slide) / scale;

        const folded: rl.Vector3 = .{ .x = side * slide_ankle[0] / size, .y = sink + slide_ankle[1] / size, .z = slide_ankle[2] / size };

        ride.placeFoot(&rig.sit, joints, i, vlerp(ankle, folded, walk.slide), .{ .x = side * 0.32, .y = -0.25 * walk.slide, .z = 1 }, false);

        if (walk.slide < 0.005) continue;

        const was = joints[leg.end].rotation;
        const tucked = qmul(qaxis(1, 0, 0, slide_toe), bind[leg.end].rotation);

        ride.turn(&rig.sit, joints, leg.end, qmul(qnlerp(was, tucked, walk.slide), qconj(was)));
    }
}

const easy_reach: f32 = 0.88;

fn slideSupport(delta: Vec3, muzzle: Vec3, from: Vec3, limit: f32, most: f32) Vec3 {
    const span = from.add(delta);
    const over = span.dot(span) - limit * limit;

    if (over <= 0) return delta;

    const along = span.dot(muzzle);
    const rest = along * along - over;
    const need = if (rest > 0) along - @sqrt(rest) else along;

    return delta.sub(muzzle.scale(std.math.clamp(need, 0, most)));
}

fn applyLocalCarry(rig: *const Rig, joints: []rl.Transform, walk: *const gait.Gait, carry: LocalCarry, palms: Vec3, body: *const robotart.Body) void {
    const unscale = body.gun / body.size;
    const sk = &rig.sit;
    const left = sk.arms[0];
    const right = sk.arms[1];
    const loose = carry.loose;
    const stocked = carry.sockets.stock != null;
    const held = looseCarry(walk, stocked);
    const a = jointAt(&joints[right.root]);
    const b = jointAt(&joints[left.root]);
    const load = carry.reload;
    const reload_weight = if (load) |p| eased(shared.math.clamp01(p.weight)) else carry.swap;
    const socket = if (load) |p| carry.sockets.left.lerp(p.hand, reload_weight) else carry.sockets.left;
    const twisted = Basis.yawed(torsoTurn(walk, loose) + counterTurn(walk, loose));
    const mid = a.lerp(b, 0.5);
    const low = mid.add(weaponOffset(twisted, held.hand));
    var target = mid.add(weaponOffset(carry.basis, bareSeat(carry.class))).lerp(low, loose);

    if (carry.sockets.stock) |stock| {
        const port = shared.math.clamp01(held.pitch / 0.4) * (1 - walk.motion.weight);
        const seat = shoulder_seat.lerp(rest_seat.add(.{ .x = -0.02 * port, .y = -0.13 * port, .z = 0.03 * port }), loose);
        const pad = a.add(weaponOffset(twisted, seat)).add(weaponOffset(carry.basis, carry.sockets.right.sub(stock)).scale(unscale));

        target = pad.lerp(low, @max(@max(walk.motion.weight, walk.slide), eased(shared.math.clamp01(walk.face / 1.2))) * loose);
    }

    target = target.add(carry.offset);

    if (loose < 0.98) {
        const line = target.add(weaponOffset(carry.basis, carry.sockets.sight.sub(carry.sockets.right)).scale(unscale));
        const shift = posture.sight(sk, rig.model.skeleton.bindPose, joints, rig.bones.head, line, carry.basis.z, (1 - loose) * (1 - reload_weight * 0.7) * body.cheek);

        target = target.add(shift);
    }

    target.y -= body.sling;

    const level = weaponOffset(carry.basis, socket.sub(carry.sockets.right)).scale(unscale);
    const most: f32 = if (carry.sockets.upright) 0.02 else 0.10;
    const slid = slideSupport(level, carry.basis.z.neg(), target.sub(b), reachLimit(joints, left.root, left.mid, left.end) * easy_reach, most * (1 - reload_weight));
    const delta = if (load == null) slid.lerp(palms, reload_weight) else slid;

    solveCarry(rig, joints, carry.basis, carry.sockets, target, delta, localPoles(loose), false);
}

const steel_rest: Vec3 = .{ .x = -0.27, .y = -0.36, .z = 0.24 };
const steel_raised: Vec3 = .{ .x = -0.15, .y = -0.12, .z = 0.40 };
const free_rest: Vec3 = .{ .x = 0.27, .y = -0.50, .z = 0.05 };
const free_run: Vec3 = .{ .x = 0.24, .y = -0.34, .z = 0.16 };
const free_swing: f32 = 0.9;

fn swordRaised(b: game_mod.Bot) f32 {
    const swing = if (b.swing >= 0) shared.math.clamp01(b.swing / 0.16) * shared.math.clamp01((0.85 - b.swing) / 0.2) else 0;
    const guard = shared.math.clamp01(b.guard / 0.12);

    return eased(@max(swing, guard));
}

fn applySteel(rig: *const Rig, joints: []rl.Transform, walk: *const gait.Gait, steel: Steel) void {
    const sk = &rig.sit;
    const twisted = Basis.yawed(torsoTurn(walk, 1) + counterTurn(walk, 1));
    const right = jointAt(&joints[sk.arms[1].root]);
    const left = jointAt(&joints[sk.arms[0].root]);
    const mid = right.lerp(left, 0.5);
    const brisk = @max(walk.motion.jog, walk.sprint_carry) * walk.motion.weight;
    const sway = walk.motion.twist * walk.motion.weight * free_swing * (1 - walk.slide);
    const hand = mid.add(weaponOffset(twisted, steel_rest.lerp(steel_raised, steel.raised))).add(steel.offset);
    const free = mid.add(weaponOffset(twisted, free_rest.lerp(free_run, @max(brisk, walk.slide)).add(.{ .y = @abs(sway) * 0.12, .z = -sway })));
    const grip = inReach(hand, right, reachLimit(joints, sk.arms[1].root, sk.arms[1].mid, sk.arms[1].end));
    const loose_hand = inReach(free, left, reachLimit(joints, sk.arms[0].root, sk.arms[0].mid, sk.arms[0].end));

    ride.weaponHand(sk, joints, 1, vector3(grip), vector3(loose_poles.right), vector3(steel.basis.y.neg()), vector3(steel.basis.z.neg()), .firing);
    ride.hold(sk, joints, 0, vector3(loose_hand), vector3(Vec3{ .x = 0.25, .y = -0.6, .z = -1 }));

    const forearm = jointAt(&joints[sk.arms[0].end]).sub(jointAt(&joints[sk.arms[0].mid])).normalize();

    ride.orientHand(sk, joints, 0, vector3(forearm), vector3(weaponOffset(twisted, .{ .x = -0.35, .y = 0.3, .z = 1 })));
}

const Poles = struct { right: Vec3, left: Vec3 };

const side_poles: Poles = .{ .right = .{ .x = -0.46, .y = -1, .z = -0.20 }, .left = .{ .x = 0.18, .y = -1, .z = 0.05 } };
const lobby_poles: Poles = .{ .right = .{ .x = -0.16, .y = -1, .z = -0.34 }, .left = .{ .x = 0.20, .y = -1, .z = -0.30 } };
const loose_poles: Poles = .{ .right = .{ .x = -0.20, .y = -1, .z = -0.35 }, .left = .{ .x = 0.40, .y = -1, .z = -0.20 } };

fn localPoles(loose: f32) Poles {
    return .{ .right = side_poles.right.lerp(loose_poles.right, loose), .left = side_poles.left.lerp(loose_poles.left, loose) };
}

fn solveCarry(rig: *const Rig, joints: []rl.Transform, basis: Basis, sockets: render.CarrySockets, target: Vec3, delta: Vec3, poles: Poles, one_handed: bool) void {
    const sk = &rig.sit;
    const left = sk.arms[0];
    const right = sk.arms[1];
    const a = jointAt(&joints[right.root]);
    const b = jointAt(&joints[left.root]);
    const right_limit = reachLimit(joints, right.root, right.mid, right.end);
    const grip = if (one_handed) inReach(target, a, right_limit) else fitGrip(target, a, right_limit, b.sub(delta), reachLimit(joints, left.root, left.mid, left.end));
    ride.weaponHand(sk, joints, 1, vector3(grip), vector3(poles.right), vector3(weaponOffset(basis, sockets.right_palm.fingers)), vector3(weaponOffset(basis, sockets.right_palm.thumb)), .firing);
    if (one_handed) return;

    ride.weaponHand(sk, joints, 0, vector3(grip.add(delta)), vector3(poles.left), vector3(weaponOffset(basis, sockets.left_palm.fingers)), vector3(weaponOffset(basis, sockets.left_palm.thumb)), if (sockets.upright) .vertical else .support);
}

fn gpuSkinned(rig: *const Rig) bool {
    if (rig.model.skeleton.boneCount > max_bones) return false;

    for (rig.model.materials[0..@intCast(rig.model.materialCount)]) |m| {
        if (m.shader.locs == null or m.shader.locs[@intCast(rl.SHADER_LOC_VERTEX_BONEIDS)] == -1) return false;
    }

    return true;
}

fn posedModel(rig: *const Rig, n: usize) rl.Model {
    var model = rig.model;

    model.boneMatrices = &poses[n].bones;
    model.currentPose = &poses[n].current;

    return model;
}

fn pose(job: *const Posing, n: usize) void {
    const rig = job.rig;
    const walk = &rig.gaits[job.shown[n] % rig.gaits.len];
    const body = robotart.bodyOf(poses[n].look);
    const bind = rig.model.skeleton.bindPose[0..rig.tier.len];
    const fencer = if (n < job.swords.len) job.swords[n] else null;
    const fenced = if (fencer) |slot| swordanim.posed(slot, poses[n].joints[0..rig.tier.len]) else false;

    const down = !fenced and rig.sit.ok and show_clip == null and (walk.fall.phase == .live or walk.fall.phase == .still);

    if (fenced) {} else if (show_clip) |clip| {
        sample(rig, clip, show_time, poses[n].joints[0..rig.tier.len]);
    } else if (down) {
        const lying = poses[n].joints[0..rig.tier.len];

        sample(rig, .idle, 0, lying);
        robotart.widen(&rig.sit, bind, lying, poses[n].look, .arms);
        robotart.widen(&rig.sit, bind, lying, poses[n].look, .legs);
        tumble.apply(&walk.fall, &rig.sit, rig.model.skeleton.bindPose, rig.bones.head, lying, fallFrame(rig, walk, walk.pos.sub(.{ .y = sinkOf(walk) * body.size / scale }), body.size));
    } else {
        compose(rig, walk, poses[n].joints[0..rig.tier.len], body.size);
    }

    const joints = poses[n].joints[0..rig.tier.len];

    if (!fenced and rig.sit.ok and show_clip == null and !down) {
        robotart.widen(&rig.sit, bind, joints, poses[n].look, .arms);

        const carry = job.carries[n];
        const palms = jointAt(&joints[rig.sit.arms[0].end]).sub(jointAt(&joints[rig.sit.arms[1].end]));

        const loose = if (carry) |c| c.loose else 0;
        const alive = posture.life(walk.self, loose);
        const hold = if (carry != null) walk.hold.form else null;

        if (hold) |h| posture.plant(&rig.sit, rig.model.skeleton.bindPose, joints, h, alive, walk.sway.tilt(walk.yaw + walk.face), walk.feet_yaw, walk.lifts(), walk.stand);

        robotart.widen(&rig.sit, bind, joints, poses[n].look, .legs);

        squareUp(rig, joints, walk, job.pitches[n], loose, if (carry) |c| c.sockets.stock != null else null, hold, alive, job.near[n], body.lean);

        if (carry) |c| {
            applyLocalCarry(rig, joints, walk, c, palms, body);
        } else if (n < job.steels.len) {
            if (job.steels[n]) |steel| applySteel(rig, joints, walk, steel);
        }

        stoop(rig, joints, walk, body.size);
        strokes.apply(&rig.sit, rig.model.skeleton.bindPose, joints, job.acts[n]);

        if (job.falls[n]) |fall| parachute.brace(&rig.sit, joints, fall);
    }

    if (!fenced and rig.sit.ok) robotart.spring(&rig.sit, bind, joints, poses[n].look, if (down) 0 else 1);

    if (job.skin) {
        for (rig.unbind, joints, poses[n].bones[0..rig.unbind.len]) |*back, *joint, *out| out.* = chained(back, &placed(joint));
    }
}

fn placed(t: *const rl.Transform) rl.Matrix {
    const q = t.rotation;
    const s = t.scale;

    return .{
        .m0 = (1 - 2 * (q.y * q.y + q.z * q.z)) * s.x,
        .m1 = 2 * (q.x * q.y + q.w * q.z) * s.x,
        .m2 = 2 * (q.x * q.z - q.w * q.y) * s.x,
        .m3 = 0,
        .m4 = 2 * (q.x * q.y - q.w * q.z) * s.y,
        .m5 = (1 - 2 * (q.x * q.x + q.z * q.z)) * s.y,
        .m6 = 2 * (q.y * q.z + q.w * q.x) * s.y,
        .m7 = 0,
        .m8 = 2 * (q.x * q.z + q.w * q.y) * s.z,
        .m9 = 2 * (q.y * q.z - q.w * q.x) * s.z,
        .m10 = (1 - 2 * (q.x * q.x + q.y * q.y)) * s.z,
        .m11 = 0,
        .m12 = t.translation.x,
        .m13 = t.translation.y,
        .m14 = t.translation.z,
        .m15 = 1,
    };
}

fn chained(first: *const rl.Matrix, then: *const rl.Matrix) rl.Matrix {
    const V = @Vector(4, f32);
    const x = V{ then.m0, then.m1, then.m2, 0 };
    const y = V{ then.m4, then.m5, then.m6, 0 };
    const z = V{ then.m8, then.m9, then.m10, 0 };
    const at = V{ then.m12, then.m13, then.m14, 1 };
    const a = x * @as(V, @splat(first.m0)) + y * @as(V, @splat(first.m1)) + z * @as(V, @splat(first.m2));
    const b = x * @as(V, @splat(first.m4)) + y * @as(V, @splat(first.m5)) + z * @as(V, @splat(first.m6));
    const c = x * @as(V, @splat(first.m8)) + y * @as(V, @splat(first.m9)) + z * @as(V, @splat(first.m10));
    const d = x * @as(V, @splat(first.m12)) + y * @as(V, @splat(first.m13)) + z * @as(V, @splat(first.m14)) + at;

    return .{ .m0 = a[0], .m1 = a[1], .m2 = a[2], .m3 = 0, .m4 = b[0], .m5 = b[1], .m6 = b[2], .m7 = 0, .m8 = c[0], .m9 = c[1], .m10 = c[2], .m11 = 0, .m12 = d[0], .m13 = d[1], .m14 = d[2], .m15 = 1 };
}

fn skin(rig: *const Rig, model: rl.Model, n: usize) void {
    var tmp = rig.anim(.idle);

    poses[n].frame[0] = &poses[n].joints;
    tmp.keyframeCount = 1;
    tmp.keyframePoses = @ptrCast(&poses[n].frame);
    rl.UpdateModelAnimationEx(model, tmp, 0, tmp, 0, 0);
}

fn jointAt(t: *const rl.Transform) Vec3 {
    return .{ .x = t.translation.x, .y = t.translation.y, .z = t.translation.z };
}

fn eased(k: f32) f32 {
    return k * k * (3 - 2 * k);
}

const Span = struct { low: u8 = 0, high: u8 = 4 };

fn blendLayers(rig: *const Rig, from: gait.Layer, to: gait.Layer, k: f32, out: []rl.Transform, span: Span) void {
    sampleSpan(rig, to.clip, to.time, out, span);

    if (k >= 1) return;

    var old: [max_joints]rl.Transform = undefined;
    var new: [max_joints]rl.Transform = undefined;

    sampleSpan(rig, from.clip, from.time, old[0..out.len], span);
    @memcpy(new[0..out.len], out);

    const bones = rig.model.skeleton.bones[0..out.len];
    const w = eased(k);

    for (out, bones, rig.tier, 0..) |*o, bone, t, i| {
        if (t < span.low or t > span.high) continue;

        o.rotation = qnlerp(old[i].rotation, new[i].rotation, w);

        if (bone.parent < 0 or rig.tier[@intCast(bone.parent)] < span.low) {
            o.translation = vlerp(old[i].translation, new[i].translation, w);

            continue;
        }

        const up: usize = @intCast(bone.parent);
        const a = qrot(qconj(old[up].rotation), vsub(old[i].translation, old[up].translation));
        const b = qrot(qconj(new[up].rotation), vsub(new[i].translation, new[up].translation));

        o.translation = vadd(out[up].translation, qrot(out[up].rotation, vlerp(a, b, w)));
    }
}

fn compose(rig: *const Rig, g: *const gait.Gait, out: []rl.Transform, size: f32) void {
    const split = g.top.clip != g.legs.clip or g.top_blend < 1 or g.legs_blend < 1;
    var upper: [max_joints]rl.Transform = undefined;

    blendLayers(rig, g.old_legs, g.legs, g.legs_blend, out, .{ .high = if (split) 1 else 4 });

    if (split) blendLayers(rig, g.old_top, g.top, g.top_blend, upper[0..out.len], .{ .low = 1 }) else @memcpy(upper[0..out.len], out);

    const motion = &g.motion;
    const w = if (rig.sit.ok and g.legs.clip != .death) motion.weight else 0;
    if (w > 0) {
        const hips = out[rig.sit.hips].translation;
        const hip_target: rl.Vector3 = .{
            .x = motion.sway,
            .y = 0.832 - 0.020 * motion.jog - 0.024 * @abs(motion.heading.lateral) + 0.008 * motion.sprint + motion.bob,
            .z = -0.056 + motion.lean * 0.075,
        };
        const center = vlerp(hips, hip_target, w);
        const pelvis = qmul(qaxis(0, 1, 0, (motion.heading.turn + motion.twist) * w), qaxis(0, 0, 1, motion.sway * w));

        for (out, rig.tier) |*p, t| {
            if (t > 1) continue;
            p.translation = vadd(center, qrot(pelvis, vsub(p.translation, hips)));
            p.rotation = qmul(pelvis, p.rotation);
        }
    }

    const root = out[rig.spine1].translation;
    const from = upper[rig.spine1].translation;

    for (out, upper[0..out.len], rig.tier) |*p, u, t| {
        if (t == 0) continue;

        p.translation = vadd(root, vsub(u.translation, from));
        p.rotation = u.rotation;
        p.scale = u.scale;
    }

    if (w <= 0) return;

    // The chest leads into turns while the shoulders counter the pelvis.
    // Keep the head and carried item in the upper layer for aim and reloads.
    const chest = qmul(qaxis(0, 1, 0, (motion.heading.turn * 0.25 - motion.twist * 0.65) * w), qmul(qaxis(0, 0, 1, motion.bank * w), qaxis(1, 0, 0, motion.lean * w)));
    twistStage(out, rig.tier, 1, rig.spine1, chest);
    ride.turn(&rig.sit, out, rig.sit.neck, qnlerp(.{ .x = 0, .y = 0, .z = 0, .w = 1 }, qconj(chest), 0.68));

    for (rig.sit.legs, motion.feet, 0..) |leg, foot, i| {
        const bind = rig.model.skeleton.bindPose[leg.end];
        const ankle: rl.Vector3 = .{ .x = foot.x / size, .y = bind.translation.y + foot.lift / size, .z = foot.z / size };
        const target = vlerp(out[leg.end].translation, ankle, w);
        const side: f32 = if (i == 0) 1 else -1;
        const pole: rl.Vector3 = .{ .x = (foot.toe + side * 0.084) * w, .y = 0, .z = 1 };
        const old = out[leg.end].rotation;
        ride.placeFoot(&rig.sit, out, i, target, pole, false);
        const foot_rotation = qmul(qaxis(0, 1, 0, foot.toe), qaxis(1, 0, 0, foot.pitch));
        const flat = qmul(foot_rotation, bind.rotation);
        ride.turn(&rig.sit, out, leg.end, qmul(qnlerp(old, flat, w), qconj(old)));
    }
}

fn lengthsOf(rig: *const Rig) gait.Lengths {
    var out: gait.Lengths = undefined;

    for (&out, 0..) |*l, i| l.* = @as(f32, @floatFromInt(@max(rig.anims[rig.clips[i]].keyframeCount, 1))) / fps;

    return out;
}

fn slotBot(g: *const game_mod.Game, me: ?game_mod.Bot, i: usize) game_mod.Bot {
    if (i < g.bots.items.len) return g.bots.items[i];

    return me orelse .{};
}

fn sightOf(b: game_mod.Bot, pos: Vec3, local: bool) gait.Sight {
    return .{
        .pos = pos,
        .yaw = b.yaw,
        .dead = b.dead >= 0,
        .reloading = b.reload > 0,
        .shooting = b.shot > 0,
        .alert = b.seen > 0,
        .gun = !shared.weapons.isMelee(shared.weapons.specs[b.weapon]),
        .local = local,
        .local_weapon = local and !shared.weapons.isMelee(shared.weapons.specs[b.weapon]),
        .grounded = b.body.grounded,
        .vertical_speed = b.body.vel.y,
        .flying = b.body.jetpack,
        .low = b.body.low,
        .slide = b.body.slide,
        .seed = @floatFromInt(b.look),
    };
}

const dynamic_reach: f32 = if (assets.mobile) 20 else 64;
const contact_reach: f32 = 20;
const unseen_fall: f32 = 0.1;

const Probe = struct {
    pub fn floor(_: Probe, p: Vec3) ?f32 {
        const from = p.add(.{ .y = 0.5 });
        const hit = movement.raycast(shared.world.pieces, from, .{ .y = -1 }, 6) orelse return null;

        return from.y - hit.t;
    }

    pub fn wall(_: Probe, a: Vec3, b: Vec3) ?Vec3 {
        const way = b.sub(a);
        const len = way.length();

        if (len < 0.05) return null;

        const dir = way.scale(1 / len);
        const hit = movement.raycast(shared.world.pieces, a, dir, len) orelse return null;

        return if (hit.normal.y > 0.6) null else a.add(dir.scale(@max(0, hit.t - 0.06)));
    }
};

const footing_reach: f32 = 26;
const footing_most: f32 = 0.34;

fn findFooting(g: *const game_mod.Game, walk: *gait.Gait, b: game_mod.Bot, dt: f32) void {
    if (b.dead >= 0 or !b.body.grounded or b.body.pos.sub(g.player.pos).length() > footing_reach) {
        walk.footing_goal = @splat(0);
        walk.probed.y = -1e6;
    } else if (walk.motion.weight > 0.02 or walk.pos.sub(walk.probed).length() > 0.01) {
        walk.probed = walk.pos;

        if (walk.slide > 0.01) return leanOnSlope(walk, dt);

        for (walk.feetAt(), &walk.footing_goal) |foot, *goal| {
            const from = foot.add(.{ .y = 0.55 });
            const hit = movement.raycast(shared.world.pieces, from, .{ .y = -1 }, 1.1);
            const rise = if (hit) |h| from.y - h.t - walk.pos.y else 0;

            goal.* = if (@abs(rise) > footing_most) 0 else rise;
        }
    }

    walk.stepFooting(dt);
}

const slide_probe: f32 = 0.3;

fn leanOnSlope(walk: *gait.Gait, dt: f32) void {
    const front = shared.math.flatDir(walk.yaw + walk.face).scale(slide_probe);
    var rise: [2]f32 = undefined;

    for (&rise, [2]Vec3{ front, front.neg() }) |*out, shift| {
        const from = walk.pos.add(shift).add(.{ .y = 0.55 });
        const hit = movement.raycast(shared.world.pieces, from, .{ .y = -1 }, 1.1);

        out.* = if (hit) |h| std.math.clamp(from.y - h.t - walk.pos.y, -footing_most, footing_most) else 0;
    }

    walk.footing_goal = @splat(0);
    walk.slope_goal = std.math.atan((rise[0] - rise[1]) / (2 * slide_probe));
    walk.stepFooting(dt);
}

fn reactTo(rig: *const Rig, g: *const game_mod.Game, walk: *gait.Gait, b: game_mod.Bot, i: usize, alpha: f32, dt: f32) void {
    const died = b.dead >= 0 and walk.fall.phase == .up;

    if (died or b.flash > walk.flash) {
        const pos = b.body.pos;
        var push = Basis.yawed(b.yaw).z.neg();

        if (b.attacker == game_mod.you) {
            push = pos.sub(g.player.pos);
        } else if (b.attacker < g.bots.items.len and b.attacker != i) push = pos.sub(g.bots.items[b.attacker].body.pos);

        push.y = 0;
        push = if (push.length() < 0.05) Basis.yawed(b.yaw).z.neg() else push.normalize();

        var force = push.scale(2.7);

        for (&g.explosions.items) |*e| {
            if (!e.active or e.total - e.life > 0.25) continue;

            const away = pos.add(.{ .y = 1 }).sub(e.pos);
            const far = away.length();

            if (far > e.radius + 1) continue;

            force = away.scale(1 / @max(far, 0.3)).scale(6.5 - 3 * far / (e.radius + 1)).add(.{ .y = 3 });
        }

        if (died) walk.fall.arm(force, b.body.vel, false) else walk.sway.hit(push.scale(9), if (walk.self.pick(walk.self.clock) > 0) 5 else -5);
    }

    walk.flash = b.flash;

    if (walk.fall.phase == .armed and walk.fall.time > unseen_fall) {
        const joints = poses[0].joints[0..rig.tier.len];

        compose(rig, walk, joints, sizeOf(lookOf(b, i)));
        startFall(rig, walk, joints, b.prev.lerp(b.body.pos, alpha), sizeOf(lookOf(b, i)));
    }

    walk.fall.update(dt, Probe{});
}

fn startFall(rig: *const Rig, walk: *gait.Gait, joints: []const rl.Transform, pos: Vec3, size: f32) void {
    walk.fall.seed(&rig.sit, rig.bones.head, joints, fallFrame(rig, walk, pos, size));
}

fn fallFrame(rig: *const Rig, walk: *const gait.Gait, pos: Vec3, size: f32) tumble.Frame {
    const basis = Basis.yawed(walk.yaw + walk.face);

    return .{ .pos = pos, .x = basis.x, .z = basis.z, .scale = size, .bulk = size / scale, .floor = pos.y, .head = rig.model.skeleton.bindPose[rig.bones.head].rotation };
}

pub fn updateGaits(rig: *Rig, g: *const game_mod.Game, me: ?game_mod.Bot, dt: f32) void {
    if (!rig.ok or rig.tier.len == 0 or rig.tier.len > max_joints) return;

    const lengths = lengthsOf(rig);
    const alpha = g.accumulator / movement.dt;

    for (0..g.bots.items.len + 1) |i| {
        const b = slotBot(g, me, i);
        const walk = &rig.gaits[i % rig.gaits.len];
        if (b.active and isRobot(b.look)) rig.loadRobot(b.look - robotart.first);
        robotart.tick(i, if (b.active) b.look else 0, b, dt);
        if (!b.active or b.riding) walk.live = false else walk.update(sightOf(b, b.prev.lerp(b.body.pos, alpha), i == g.bots.items.len and !tennis.active()), &lengths, dt);

        if (b.active and !b.riding and !swordmode.active()) {
            walk.takeStance(shared.weapons.specs[b.weapon].class, dt);
            findFooting(g, walk, b, dt);
            reactTo(rig, g, walk, b, i, alpha, dt);
        }
    }
}

pub fn othersLoad(arts: *const [shared.weapons.count]gunart.Art, walk: *const gait.Gait, weapon: u8) ?render.CarryReload {
    if (walk.load <= 0) return null;

    return render.othersReload(weapon, arts[weapon], shared.math.clamp01(walk.load / (shared.weapons.specs[weapon].reload * 1.2)));
}

fn reloading(walk: *const gait.Gait) f32 {
    const now: f32 = if (walk.top.clip == .reload) 1 else 0;
    const old: f32 = if (walk.old_top.clip == .reload) 1 else 0;

    return old + (now - old) * eased(shared.math.clamp01(walk.top_blend));
}

fn lensCover(eye: Vec3, chest: Vec3, head: Vec3) f32 {
    const axis = head.sub(chest);
    const t = shared.math.clamp01(eye.sub(chest).dot(axis) / @max(axis.dot(axis), 0.0001));
    const d = eye.distance(chest.add(axis.scale(t)));
    return eased(shared.math.clamp01((0.76 - d) / 0.52));
}

pub fn draw(r: *gfx.Renderer, rig: *Rig, kit: Kit, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, g: *const game_mod.Game, eye: Vec3, me: ?game_mod.Bot, show_self: bool, weapon_aim: ?Vec3, alpha: f32) void {
    if (!rig.ok or rig.tier.len == 0 or rig.tier.len > max_joints) return;
    if (r.phase == .main and !rig.warmed) warm(r, rig, eye);

    const slots = g.bots.items.len + 1;
    var shown: [poses.len]usize = undefined;
    var levels: [poses.len]u8 = undefined;
    var sizes: [poses.len]f32 = undefined;
    var count: usize = 0;

    for (0..if (show_self) slots else slots - 1) |i| {
        const b = slotBot(g, me, i);

        if (!b.active or b.riding or count == poses.len or robofx.gone(b)) continue;

        if (r.phase == .shadow and (!gfx.inDynamic(b.body.pos, 2) or (i < g.bots.items.len and b.body.pos.sub(eye).length() > dynamic_reach))) continue;

        if (r.phase == .main and b.body.pos.sub(eye).length() > 4) {
            const mid = b.body.pos.add(.{ .y = 1 });

            if (!gfx.sphereVisible(mid, 1.5) or !pvs.visible(eye, mid, 1) or occlude.around(mid, 2, 1.5, 2)) continue;
        }

        shown[count] = i;
        sizes[count] = gfx.pixelSize(b.body.pos.add(.{ .y = 0.9 }), 1.8);
        levels[count] = if (r.phase == .main) levelFor(sizes[count], rig.shown[i % rig.shown.len]) else 3;
        count += 1;
    }

    if (r.phase == .main) {
        var near: usize = 0;

        for (levels[0..count]) |l| {
            if (l == 0) near += 1;
        }

        while (near > near_cap) : (near -= 1) {
            var smallest: usize = 0;
            var least: f32 = std.math.floatMax(f32);

            for (levels[0..count], sizes[0..count], shown[0..count], 0..) |l, px, i, n| {
                const kept = if (rig.shown[i % rig.shown.len] == 0) px * (1 + hysteresis) else px;

                if (l == 0 and kept < least) {
                    least = kept;
                    smallest = n;
                }
            }

            levels[smallest] = 1;
        }

        for (shown[0..count], levels[0..count]) |i, l| rig.shown[i % rig.shown.len] = l;
    }

    for (1..@max(count, 1)) |a| {
        var k = a;

        while (k > 0 and sizes[k] > sizes[k - 1]) : (k -= 1) {
            std.mem.swap(usize, &shown[k], &shown[k - 1]);
            std.mem.swap(u8, &levels[k], &levels[k - 1]);
            std.mem.swap(f32, &sizes[k], &sizes[k - 1]);
        }
    }

    const parallel = gpuSkinned(rig);
    var carries: [poses.len]?LocalCarry = @splat(null);
    var pitches: [poses.len]f32 = @splat(0);
    var near_enough: [poses.len]bool = @splat(true);
    var acts: [poses.len]strokes.Act = @splat(.{});
    var falls: [poses.len]?parachute.Limbs = @splat(null);
    var swords: [poses.len]?u8 = @splat(null);
    var steels: [poses.len]?Steel = @splat(null);

    for (shown[0..count], 0..) |i, n| {
        const who = slotBot(g, me, i);

        poses[n].look = lookOf(who, i);

        near_enough[n] = i == g.bots.items.len or sizes[n] > clavicle_pixels;
        swords[n] = swordanim.slotOf(i, g.bots.items.len);

        if (swords[n] != null) continue;

        if (who.dead >= 0 and rig.gaits[i % rig.gaits.len].fall.phase != .armed) continue;

        falls[n] = parachute.limbs(i);

        if (falls[n] != null) continue;

        if (racket.used(who.weapon)) acts[n] = strokes.actOf(g, i, &who.body, who.prev.lerp(who.body.pos, alpha), Basis.yawed(who.yaw + rig.gaits[i % rig.gaits.len].face), scale);

        pitches[n] = -std.math.clamp(who.pitch, -twist_pitch_limit, twist_pitch_limit);

        if (!rig.sit.ok or show_clip != null) continue;

        if (shared.weapons.isMelee(shared.weapons.specs[who.weapon])) {
            const facing = Basis.yawed(who.yaw + rig.gaits[i % rig.gaits.len].face);
            const steel = steelBasis(g, who, i, facing);

            if (who.dead < 0 and !racket.used(who.weapon)) steels[n] = .{ .basis = .{ .x = bodyLocal(facing, steel.x), .y = bodyLocal(facing, steel.y), .z = bodyLocal(facing, steel.z) }, .raised = swordRaised(who), .offset = parry.carriedShift(g, i) };

            continue;
        }

        const own = i == g.bots.items.len;
        const slot = i % rig.gaits.len;
        const walk = &rig.gaits[slot];
        const loose = walk.relaxed();
        const sockets = render.carrySockets(arts, who.weapon);
        const motion = if (own) feel.gun(g.feel, g.bob, feel.tuning.carry_blade) else feel.Offset{};
        const shift: Vec3 = .{ .x = -motion.x * 0.28, .y = motion.y * 0.30, .z = motion.z * 0.44 };

        carries[n] = .{
            .basis = parry.carried(g, i, localCarry(who, walk, if (own and who.reload <= 0) weapon_aim else null, sockets.stock != null, loose)),
            .class = shared.weapons.specs[who.weapon].class,
            .sockets = sockets,
            .reload = if (own) render.carryReload(g, arts[who.weapon]) else othersLoad(arts, walk, who.weapon),
            .loose = loose,
            .swap = if (own) 0 else reloading(walk),
            .offset = parry.carriedShift(g, i).add(if (own) shift.scale(render.animation_intensity).add(.{ .y = -g.arsenal.switching * 0.38 }) else .{}),
        };
    }

    jobs.each(count, &Posing{ .rig = rig, .shown = shown[0..count], .carries = carries[0..count], .pitches = pitches[0..count], .near = near_enough[0..count], .skin = parallel, .acts = acts[0..count], .falls = falls[0..count], .swords = swords[0..count], .steels = steels[0..count] }, pose);

    for (shown[0..count], 0..) |i, n| {
        const walk = &rig.gaits[i % rig.gaits.len];

        if (walk.fall.phase == .armed) {
            const size = sizeOf(poses[n].look);

            startFall(rig, walk, poses[n].joints[0..rig.tier.len], walk.pos.sub(.{ .y = sinkOf(walk) * size / scale }), size);
        }
    }

    for (shown[0..count], levels[0..count], 0..) |i, level, n| {
        const b = slotBot(g, me, i);
        const walk = &rig.gaits[i % rig.gaits.len];
        const drop = if (b.dead > 4) (b.dead - 4) * 0.6 else 0;
        const ground = b.prev.lerp(b.body.pos, alpha).sub(.{ .y = drop });
        const look = lookOf(b, i);
        const size = sizeOf(look);
        var pos = ground.sub(.{ .y = if (show_clip == null) sinkOf(walk) * size / scale else 0 });
        const flat = Basis.yawed(b.yaw + walk.face);
        var basis = flat;

        if (walk.thrust > 0.005) {
            const velocity: Vec3 = .{ .x = walk.vx, .z = walk.vz };
            const pitch = std.math.clamp(velocity.dot(flat.z) * 0.012, -0.08, 0.08);
            const roll = std.math.clamp(velocity.dot(flat.x) * 0.012, -0.08, 0.08);
            basis = turn(turn(flat, flat.x, pitch * walk.thrust), flat.z, -roll * walk.thrust);
        }

        if (walk.slide > 0.005) basis = turn(basis, flat.x, -walk.slope * walk.slide);

        if (parachute.lean(i)) |leaned| {
            basis = leaned.basis;
            pos = pos.add(leaned.shift);
        }

        if (shared.robots.kindOf(b.look) != null) basis = robofx.lean(i, basis);

        if (swords[n]) |slot| {
            const at = swordanim.stand(slot);

            pos = at.pos;
            basis = Basis.yawed(at.yaw);
        }

        const world = mesh.transform(pos, basis, size);

        const close = i == g.bots.items.len or pos.sub(eye).length() <= contact_reach;

        if (r.phase == .main and falls[n] == null) {
            if (tennis.active()) vehicleart.courtShadow(pos, tennis.floorY(pos)) else if (close) vehicleart.footContact(ground, b.yaw) else vehicleart.footShadow(ground, b.yaw);
        }

        const place = struct {
            fn at(p: Vec3, bs: Basis, local: Vec3, k: f32) Vec3 {
                return p.add(bs.x.scale(local.x * k)).add(bs.y.scale(local.y * k)).add(bs.z.scale(local.z * k));
            }
        }.at;
        const head = place(pos, basis, jointAt(&poses[n].joints[rig.bones.head]), size);
        const chest = place(pos, basis, jointAt(&poses[n].joints[rig.bones.chest]), size);
        const hand = place(pos, basis, jointAt(&poses[n].joints[rig.bones.hand]), size);

        const crossing = if (r.phase == .main and i < g.bots.items.len and close)
            lensCover(eye, chest, head)
        else
            0;
        if (crossing > 0) r.hidePerson(crossing);
        defer if (crossing > 0) r.hidePerson(0);

        r.spotlight(swordmode.active());
        if (swordmode.active()) r.warmWounds();

        const has_jetpack = !g.racing and !@import("battle.zig").active() and !tennis.active() and !swordmode.active() and b.dead < 0 and (b.human or b.body.jetpack) and kit.harness != null;
        const card = if (level == 4 and r.phase == .main) rig.looks[@min(look, rig.looks.len - 1)].card else null;

        const colors = if (test_colors != 0) test_colors else colorsOf(b, i);
        var bones: [*c]rl.Matrix = null;

        if (card) |*c| {
            drawCard(r, c, colors, pos, basis, eye, size);
        } else {
            const dressed = dress(r, rig, look, colors);

            if (!parallel) skin(rig, rig.model, n);

            const worn = rig.wear(look, level, if (parallel) &poses[n].bones else rig.model.boneMatrices);
            const outfit = if (has_jetpack or swordmode.active()) outfit_mod.unpacked(worn) else worn;

            bones = outfit.boneMatrices;
            if (swordmode.active() and r.phase == .main) r.actor_burst = @import("swordfx.zig").lit(pos) orelse @splat(@splat(0));
            if (swords[n]) |slot| {
                if (r.phase == .main) r.wounds = @import("swordcloth.zig").shown(slot);
            }
            if (look == runner) rlgl.rlDisableBackfaceCulling();

            r.drawModel(outfit, world);

            if (look == runner) rlgl.rlEnableBackfaceCulling();

            r.wounds = null;
            r.actor_burst = @splat(@splat(0));

            if (dressed) undress(r);
        }

        if (isRobot(look)) {
            const sensor = if (look == runner) rig.bones.chest else rig.bones.head;

            robotart.shine(r, i, look, bones, world, poses[n].joints[sensor], rig.model.skeleton.bindPose[sensor], pos, basis, eye);
        }

        if (!rig.gear) {
            r.draw(kit.helmet, mesh.transform(head.add(.{ .y = 0.06 }), basis, 1), true);
            r.draw(kit.rig, mesh.transform(chest.add(.{ .y = -0.05 }), basis, 1), true);
            if (!has_jetpack and !swordmode.active()) r.draw(kit.pack, mesh.transform(chest.add(basis.z.scale(-0.04)).add(.{ .y = -0.02 }), basis, 1), true);
        }

        if (has_jetpack and r.phase == .main and !isRobot(look)) {
            const harness = kit.harness.?;
            const wearer = shared.characters.normalize(@intCast(look));

            if (bones != null and sizes[n] >= 48) r.drawModel(harness.worn(wearer, level, bones), world);

            if (walk.thrust > 0.015 and chest.sub(eye).length() < 55) {
                const seat = harness.seat(wearer, if (bones != null) bones else rig.wear(look, 0, &poses[n].bones).boneMatrices);
                const frame: Basis = .{
                    .x = weaponOffset(basis, .{ .x = seat.m0, .y = seat.m1, .z = seat.m2 }).scale(scale),
                    .y = weaponOffset(basis, .{ .x = seat.m4, .y = seat.m5, .z = seat.m6 }).scale(scale),
                    .z = weaponOffset(basis, .{ .x = seat.m8, .y = seat.m9, .z = seat.m10 }).scale(scale),
                };

                fx.jetpack(place(pos, basis, .{ .x = seat.m12, .y = seat.m13, .z = seat.m14 }, scale), frame, walk.thrust);
            }
        }

        if (swords[n]) |slot| {
            const held = swordanim.held(slot, b.weapon);

            const steel = swordanim.blade(slot);
            const maps_on = r.gun_mr;
            r.forged_metal = true;
            defer r.forged_metal = false;
            if (!maps_on) r.gunMaps(true);
            defer if (!maps_on) r.gunMaps(false);

            if (steel == null or !@import("swordfx.zig").drawSword(r, slot, steel.?.hilt, steel.?.tip, steel.?.edge)) render.drawGunBare(r, models, arts, b.weapon, held.origin, held.basis, held.scale, level == 0);
            if (steel) |blade| if (blade.shield) |shield| @import("swordfx.zig").drawShield(r, slot, shield.at, shield.face, shield.up);

            continue;
        }

        if (b.dead < 0 and falls[n] == null) {
            if (shared.weapons.isMelee(shared.weapons.specs[b.weapon])) {
                if (racket.used(b.weapon)) {
                    const owner = if (i == g.bots.items.len) game_mod.you else i;
                    const swung = racket.given(racket.carried(acts[n], basis, hand), owner);

                    if (r.phase == .main) strokes.swept(owner, hand, racket.bladeOf(swung), g.time);

                    render.drawRacket(r, models, arts, owner, hand, swung, level == 0);
                    @import("strings.zig").draw(r, owner, hand, swung, false);

                    continue;
                }

                // Combat uses the same steel response as the duel blades.
                // Keep it local to the blade, after the racket branch above.
                const forged = r.forged_metal;
                r.forged_metal = true;
                defer r.forged_metal = forged;
                const steel = steelBasis(g, b, i, flat);
                const fist = place(pos, basis, fistAt(rig, &poses[n].joints), size);

                render.drawGunBare(r, models, arts, b.weapon, fist.sub(weaponOffset(steel, @import("vmhands.zig").hilt(b.weapon))), steel, 1, level == 0);

                continue;
            }

            const gun: Basis = if (carries[n]) |carry| .{
                .x = weaponOffset(basis, carry.basis.x),
                .y = weaponOffset(basis, carry.basis.y),
                .z = weaponOffset(basis, carry.basis.z),
            } else Basis.facing(shared.math.lookDir(b.yaw, b.pitch));
            const grip = if (carries[n]) |carry| carry.sockets.right else render.gripLocal(arts, b.weapon);
            const gun_size = robotart.bodyOf(look).gun;
            const origin = hand.sub(weaponOffset(gun, grip).scale(gun_size));

            if (r.phase == .shadow and arts[b.weapon].lods[1] != null) {
                r.drawAuthoredModel(arts[b.weapon].lods[1].?, mesh.transform(origin, gun, gun_size));

                continue;
            }

            render.barrel_turn = b.turn;
            defer render.barrel_turn = 0;

            render.drawGunBare(r, models, arts, b.weapon, origin, gun, gun_size, level == 0);

            if (r.phase == .main and i == g.bots.items.len) {
                render.own_muzzle = origin.add(weaponOffset(gun, render.muzzleOf(arts[b.weapon], shared.weapons.specs[b.weapon])));
                feel.barrel_dir = weaponOffset(gun, .{ .z = -1 });
            }
        }
    }
}

pub fn drawStill(r: *gfx.Renderer, rig: *Rig, kit: Kit, arts: *const [shared.weapons.count]gunart.Art, look: usize, colors: u16, pos: Vec3, yaw: f32, clip: Clip, time: f32, weapon: u8, aim: Vec3) Vec3 {
    if (!rig.ok) return pos;

    const basis = Basis.yawed(yaw);
    const a = rig.anim(clip);
    const f = rig.frame(clip, time);
    const track: Track = .{ .clip = clip, .time = time, .prev = clip, .prev_time = time, .blend = 1 };
    const place = struct {
        fn at(p: Vec3, bs: Basis, local: Vec3) Vec3 {
            return p.add(bs.x.scale(local.x * scale)).add(bs.y.scale(local.y * scale)).add(bs.z.scale(local.z * scale));
        }
    }.at;

    rl.UpdateModelAnimationEx(rig.model, a, f, a, f, 1);

    const dressed = dress(r, rig, look, colors);

    r.drawModel(rig.wear(look, 0, rig.model.boneMatrices), mesh.transform(pos, basis, scale));

    if (dressed) undress(r);

    const head = place(pos, basis, rig.posed(track, rig.bones.head));
    const chest = place(pos, basis, rig.posed(track, rig.bones.chest));
    const hand = place(pos, basis, rig.posed(track, rig.bones.hand));

    if (!rig.gear) {
        r.draw(kit.helmet, mesh.transform(head.add(.{ .y = 0.06 }), basis, 1), true);
        r.draw(kit.rig, mesh.transform(chest.add(.{ .y = -0.05 }), basis, 1), true);
        r.draw(kit.pack, mesh.transform(chest.add(basis.z.scale(-0.04)).add(.{ .y = -0.02 }), basis, 1), true);
    }

    const art = arts[weapon];

    if (art.bare orelse art.body) |gun| render.drawEquipment(r, gun, mesh.transform(hand.sub(aim.scale(render.gripDepth(arts, weapon))), Basis.facing(aim), 1), true);

    return head;
}

pub fn drawThrown(r: *gfx.Renderer, rig: *Rig, kit: Kit, look: usize, colors: u16, hips: Vec3, basis: Basis, time: f32, roll: f32) void {
    if (!rig.ok or !rig.sit.ok) return;

    const f = rig.frame(.death, time);
    const a = rig.anim(.death);
    const low = rig.bonePos(.death, time, rig.sit.hips);
    const high = rig.bonePos(.death, time, rig.bones.head);
    const along = basis.x.scale(high.x - low.x).add(basis.y.scale(high.y - low.y)).add(basis.z.scale(high.z - low.z)).normalize();
    const turned: Basis = .{ .x = spun(basis.x, along, roll), .y = spun(basis.y, along, roll), .z = spun(basis.z, along, roll) };
    const pos = hips.sub(turned.x.scale(low.x * scale)).sub(turned.y.scale(low.y * scale)).sub(turned.z.scale(low.z * scale));

    const flail = std.math.clamp(1 - (time - 0.75) * 1.1, 0, 1);

    if (flail > 0.01 and rig.pose.len > 0 and rig.pose.len == rig.tier.len) {
        sample(rig, .death, time, rig.pose);

        const beat = time * 19 + roll * 2;

        for (0..2) |k| {
            const side: f32 = if (k == 0) 1 else -1;
            const step = @as(f32, @floatFromInt(k)) * 2.4;

            ride.turn(&rig.sit, rig.pose, rig.sit.arms[k].root, qmul(qaxis(0, 0, 1, side * (0.7 + @sin(beat + step) * 0.9) * flail), qaxis(1, 0, 0, @sin(beat * 1.3 + step) * 0.9 * flail)));
            ride.turn(&rig.sit, rig.pose, rig.sit.arms[k].mid, qaxis(1, 0, 0, -(0.4 + @sin(beat * 0.8 + step) * 0.5) * flail));
            ride.turn(&rig.sit, rig.pose, rig.sit.legs[k].root, qmul(qaxis(1, 0, 0, @sin(beat * 0.9 + step * 1.3) * 0.75 * flail), qaxis(0, 0, 1, side * 0.35 * flail)));
        }

        var tmp = a;

        rig.pose_ptr[0] = rig.pose.ptr;
        tmp.keyframeCount = 1;
        tmp.keyframePoses = @ptrCast(&rig.pose_ptr);
        rl.UpdateModelAnimationEx(rig.model, tmp, 0, tmp, 0, 0);
    } else {
        rl.UpdateModelAnimationEx(rig.model, a, f, a, f, 1);
    }

    const dressed = dress(r, rig, look, colors);

    r.drawModel(rig.wear(look, riderLevel(hips, null), rig.model.boneMatrices), mesh.transform(pos, turned, scale));

    if (dressed) undress(r);

    if (rig.gear) return;

    const place = struct {
        fn at(p: Vec3, bs: Basis, local: Vec3) Vec3 {
            return p.add(bs.x.scale(local.x * scale)).add(bs.y.scale(local.y * scale)).add(bs.z.scale(local.z * scale));
        }
    }.at;

    r.draw(kit.helmet, mesh.transform(place(pos, turned, high).add(turned.y.scale(0.06)), turned, 1), true);
}

fn spun(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);

    return v.scale(c).add(axis.cross(v).scale(@sin(angle))).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn chestAt(rig: *const Rig, time: f32) rl.Vector3 {
    const p = rig.bonePos(.idle, time, rig.bones.chest);

    return .{ .x = p.x, .y = p.y, .z = p.z };
}

pub fn drawReady(r: *gfx.Renderer, rig: *Rig, arts: *const [shared.weapons.count]gunart.Art, look: usize, colors: u16, pos: Vec3, yaw: f32, time: f32, stance: ride.Ready, weapon: u8, grip: Vec3, aim: Vec3, eye: Vec3, wash: [3]f32) void {
    if (!rig.ok or !rig.sit.ok or rig.pose.len != rig.tier.len) return;

    sample(rig, .idle, time, rig.pose);
    ride.ready(&rig.sit, rig.model.skeleton.bindPose[0..rig.pose.len], rig.pose, stance);
    const gun = Basis.facing(aim);
    const sockets = render.carrySockets(arts, weapon);
    const delta = weaponOffset(gun, sockets.left.sub(sockets.right)).scale(1 / scale);
    solveCarry(rig, rig.pose, gun, sockets, grip, delta, lobby_poles, shared.weapons.isMelee(shared.weapons.specs[weapon]));

    var tmp = rig.anim(.idle);

    rig.pose_ptr[0] = rig.pose.ptr;
    tmp.keyframeCount = 1;
    tmp.keyframePoses = @ptrCast(&rig.pose_ptr);
    rl.UpdateModelAnimationEx(rig.model, tmp, 0, tmp, 0, 0);

    const basis = Basis.yawed(yaw);
    const dressed = dress(r, rig, look, colors);
    r.drawModel(rig.wear(look, 0, rig.model.boneMatrices), mesh.transform(pos, basis, scale));
    if (dressed) undress(r);

    const wrist = jointAt(&rig.pose[rig.sit.arms[1].end]);
    const origin = wrist.scale(scale).sub(weaponOffset(gun, sockets.right));
    const world_gun: Basis = .{ .x = weaponOffset(basis, gun.x), .y = weaponOffset(basis, gun.y), .z = weaponOffset(basis, gun.z) };
    const art = arts[weapon];

    const at = pos.add(weaponOffset(basis, origin));

    if (r.phase == .main and !r.skip) if (art.bare orelse art.body) |model| icons.drawStudio(model, mesh.transform(at, world_gun, 1), at.sub(eye).normalize(), wash);
}

const Quat = rl.Quaternion;

fn qmul(a: Quat, b: Quat) Quat {
    return .{
        .x = a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
        .y = a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
        .z = a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
        .w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z,
    };
}

fn qaxis(x: f32, y: f32, z: f32, angle: f32) Quat {
    const s = @sin(angle * 0.5);

    return .{ .x = x * s, .y = y * s, .z = z * s, .w = @cos(angle * 0.5) };
}

fn qconj(q: Quat) Quat {
    return .{ .x = -q.x, .y = -q.y, .z = -q.z, .w = q.w };
}

fn qrot(q: Quat, v: rl.Vector3) rl.Vector3 {
    const p = qmul(qmul(q, .{ .x = v.x, .y = v.y, .z = v.z, .w = 0 }), qconj(q));

    return .{ .x = p.x, .y = p.y, .z = p.z };
}

fn qnlerp(a: Quat, b: Quat, t: f32) Quat {
    const d = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w;
    const s: f32 = if (d < 0) -1 else 1;
    const q: Quat = .{ .x = a.x + (b.x * s - a.x) * t, .y = a.y + (b.y * s - a.y) * t, .z = a.z + (b.z * s - a.z) * t, .w = a.w + (b.w * s - a.w) * t };
    const n = @sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);

    return .{ .x = q.x / n, .y = q.y / n, .z = q.z / n, .w = q.w / n };
}

fn vlerp(a: rl.Vector3, b: rl.Vector3, t: f32) rl.Vector3 {
    return .{ .x = a.x + (b.x - a.x) * t, .y = a.y + (b.y - a.y) * t, .z = a.z + (b.z - a.z) * t };
}

fn vsub(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.x - b.x, .y = a.y - b.y, .z = a.z - b.z };
}

fn vadd(a: rl.Vector3, b: rl.Vector3) rl.Vector3 {
    return .{ .x = a.x + b.x, .y = a.y + b.y, .z = a.z + b.z };
}

fn sample(rig: *const Rig, clip: Clip, time: f32, out: []rl.Transform) void {
    sampleSpan(rig, clip, time, out, .{});
}

fn sampleSpan(rig: *const Rig, clip: Clip, time: f32, out: []rl.Transform, span: Span) void {
    const a = rig.anim(clip);
    const last: usize = @intCast(@max(a.keyframeCount - 1, 0));
    const f = rig.frame(clip, time);
    const k0: usize = @min(@as(usize, @intFromFloat(@floor(f))), last);
    const k1: usize = if (clip.single()) @min(k0 + 1, last) else (k0 + 1) % (last + 1);
    const k = f - @floor(f);

    for (out, 0..) |*o, i| {
        if (i < rig.tier.len and (rig.tier[i] < span.low or rig.tier[i] > span.high)) continue;

        const p0 = a.keyframePoses[k0][i];
        const p1 = a.keyframePoses[k1][i];

        o.translation = vlerp(p0.translation, p1.translation, k);
        o.rotation = qnlerp(p0.rotation, p1.rotation, k);
        o.scale = vlerp(p0.scale, p1.scale, k);
    }
}

fn twistStage(pose_out: []rl.Transform, tiers: []const u8, tier: u8, pivot_bone: usize, q: Quat) void {
    const pivot = pose_out[pivot_bone].translation;

    for (pose_out, tiers) |*p, t| {
        if (t < tier) continue;

        p.translation = vadd(pivot, qrot(q, vsub(p.translation, pivot)));
        p.rotation = qmul(q, p.rotation);
    }
}

fn warm(r: *gfx.Renderer, rig: *Rig, eye: Vec3) void {
    rig.warmed = true;

    const t = mesh.transform(eye.add(.{ .y = -500 }), Basis.yawed(0), 0.001);

    for (shared.characters.wire_ids) |look| {
        for (0..4) |level| r.drawModel(rig.wear(look, level, rig.model.boneMatrices), t);
    }
}

var rider_old = false;
var rider_reads: u32 = 0;

fn riderLevel(seat: Vec3, track: ?*Track) u8 {
    const px = gfx.pixelSize(seat, 1.8);

    if (assets.mobile and rider_reads % 512 == 0) {
        var prop: [92]u8 = @splat(0);

        rider_old = __system_property_get("debug.df.riderold", &prop) > 0 and prop[0] == '1';
    }

    rider_reads +%= 1;

    if (rider_old) return if (px >= far_pixels) 0 else 1;

    const t = track orelse return levelFor(px, 255);
    const level = levelFor(px, t.level);

    t.level = level;

    return level;
}

const twist_yaw_limit: f32 = std.math.pi;
const twist_pitch_limit: f32 = shared.brawl.aim_pitch_limit;

fn seatInCar(rig: *Rig, floor: f32, tucked: f32) void {
    for (rig.pose) |*p| p.translation.y += @max(0, floor - p.translation.y) * tucked;

    if (!rig.sit.ok) return;

    const bones = rig.model.skeleton.bones;

    for (rig.pose, 0..) |*p, i| {
        var k: i32 = @intCast(i);

        while (k >= 0) : (k = bones[@intCast(k)].parent) {
            if (k != rig.sit.legs[0].root and k != rig.sit.legs[1].root) continue;

            p.translation = vlerp(p.translation, rig.pose[@intCast(k)].translation, tucked);
            p.scale = vlerp(p.scale, .{}, tucked);

            break;
        }
    }
}

fn reloadSeated(rig: *Rig, arts: *const [shared.weapons.count]gunart.Art, weapon: u8, job: brawlpose.Job, mounted: ?render.Mounted, pos: Vec3, basis: Basis) render.Held {
    const right = rig.sit.arms[1];
    const left = rig.sit.arms[0];
    const wrist = worldOf(pos, basis, rig.pose[right.end].translation);
    const resting = worldOf(pos, basis, rig.pose[left.end].translation);
    const sight = worldOf(.{}, basis, qrot(qmul(qaxis(0, 1, 0, rig.aim_yaw), qaxis(1, 0, 0, -rig.aim_pitch)), .{ .x = 0, .y = 0, .z = 1 })).normalize();
    const base = if (mounted) |m| m.held else render.seatedGun(arts, weapon, wrist, Basis.facing(sight));
    const pivot = if (mounted) |m| m.grip else wrist;
    const held = render.offsetGun(base, pivot, sight, render.seatedOffset(job.pose.gun, mounted != null));
    const moved = pivot.sub(base.origin);
    const grip = held.origin.add(held.basis.x.scale(moved.dot(base.basis.x))).add(held.basis.y.scale(moved.dot(base.basis.y))).add(held.basis.z.scale(moved.dot(base.basis.z)));
    const reach = job.pose.hand * job.pose.hand * (3 - 2 * job.pose.hand);
    const other = if (mounted) |m| m.support else resting;
    const palm = render.reloadPalm(arts, weapon, held, job.kind, job.pose);
    const free = other.lerp(palm.sub(sight.scale(0.05)), reach);

    ride.hold(&rig.sit, rig.pose, 1, modelPoint(pos, basis, if (mounted != null) grip.sub(sight.scale(0.06)) else grip), .{ .x = -0.5, .y = -1, .z = -0.1 });
    ride.hold(&rig.sit, rig.pose, 0, modelPoint(pos, basis, free), .{ .x = 0.6, .y = -1, .z = -0.1 });

    return held;
}

fn modelPoint(pos: Vec3, basis: Basis, at: Vec3) rl.Vector3 {
    const off = at.sub(pos);

    return .{ .x = off.dot(basis.x) / scale, .y = off.dot(basis.y) / scale, .z = off.dot(basis.z) / scale };
}

fn worldOf(pos: Vec3, basis: Basis, at: rl.Vector3) Vec3 {
    return pos.add(basis.x.scale(at.x * scale)).add(basis.y.scale(at.y * scale)).add(basis.z.scale(at.z * scale));
}

pub fn drawRider(r: *gfx.Renderer, rig: *Rig, kit: Kit, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, look: usize, colors: u16, seat: Vec3, basis: Basis, drop: f32, sit: ?ride.Targets, weapon: u8, aim: ?Vec3, kick: f32, brace: f32, dt: f32) void {
    if (!rig.ok) return;

    const track = &rig.rider;

    if (r.phase == .main) {
        track.time += dt;
        track.prev_time += dt;
    }

    const pos = seat.sub(basis.y.scale(drop));
    const world = mesh.transform(pos, basis, scale);
    const place = struct {
        fn at(p: Vec3, bs: Basis, local: Vec3) Vec3 {
            return p.add(bs.x.scale(local.x * scale)).add(bs.y.scale(local.y * scale)).add(bs.z.scale(local.z * scale));
        }
    }.at;
    const toWorld = struct {
        fn at(bs: Basis, v: rl.Vector3) Vec3 {
            return bs.x.scale(v.x).add(bs.y.scale(v.y)).add(bs.z.scale(v.z));
        }
    }.at;

    if (rig.pose.len == 0 or rig.pose.len != rig.tier.len) {
        rl.UpdateModelAnimationEx(rig.model, rig.anim(.drive), rig.frame(.drive, track.time), rig.anim(.drive), rig.frame(.drive, track.time), 1);

        const dressed = dress(r, rig, look, colors);

        r.drawModel(rig.wear(look, riderLevel(seat, track), rig.model.boneMatrices), world);

        if (dressed) undress(r);

        return;
    }

    if (r.phase == .main) {
        const want: f32 = if (aim != null) 1 else 0;

        rig.aim_w += (want - rig.aim_w) * @min(1, dt * (if (aim != null) @as(f32, 10) else 5));

        if (aim) |d| {
            const lx = d.dot(basis.x);
            const ly = d.dot(basis.y);
            const lz = d.dot(basis.z);
            const yaw = std.math.clamp(std.math.atan2(lx, lz), -twist_yaw_limit, twist_yaw_limit);
            const pitch = std.math.clamp(std.math.asin(std.math.clamp(ly, -1, 1)), -twist_pitch_limit, twist_pitch_limit);
            const k = @min(1, dt * 16);

            const gap = std.math.atan2(@sin(yaw - rig.aim_yaw), @cos(yaw - rig.aim_yaw));

            rig.aim_yaw = std.math.atan2(@sin(rig.aim_yaw + gap * k), @cos(rig.aim_yaw + gap * k));
            rig.aim_pitch += (pitch - rig.aim_pitch) * k;
        }
    }

    sample(rig, .drive, track.time, rig.pose);

    if (sit) |targets| {
        if (rig.sit.ok) ride.apply(&rig.sit, rig.model.skeleton.bindPose[0..rig.pose.len], rig.pose, targets, scale, rig.aim_w);
    }

    const w = rig.aim_w;
    const chest_bone = rig.bones.chest;

    if (w > 0.001) {
        sample(rig, .aim, 0, rig.aim_pose);

        const cd = rig.pose[chest_bone];
        const ca = rig.aim_pose[chest_bone];
        const rel = qmul(cd.rotation, qconj(ca.rotation));

        for (rig.pose, rig.aim_pose, rig.tier) |*p, a, t| {
            if (t != 4) continue;

            const tr = vadd(cd.translation, qrot(rel, vsub(a.translation, ca.translation)));
            const rot = qmul(rel, a.rotation);

            p.translation = vlerp(p.translation, tr, w);
            p.rotation = qnlerp(p.rotation, rot, w);
        }

        const yaw = rig.aim_yaw * w;
        const pitch = rig.aim_pitch * w - std.math.clamp(kick, 0, 1) * 0.12;
        const stages = [_]struct { tier: u8, bone: usize, share: f32 }{
            .{ .tier = 1, .bone = rig.spine1, .share = 0.3 },
            .{ .tier = 2, .bone = rig.spine2, .share = 0.3 },
            .{ .tier = 3, .bone = chest_bone, .share = 0.4 },
        };

        for (stages) |s| twistStage(rig.pose, rig.tier, s.tier, s.bone, qmul(qaxis(0, 1, 0, yaw * s.share), qaxis(1, 0, 0, -pitch * s.share)));
    }

    if (brace != 0 and rig.sit.ok) {
        const hips = rig.pose[rig.sit.hips].translation;
        const inward: f32 = if (brace > 0) -1 else 1;
        const weight = @abs(brace);
        const anchor = vlerp(hips, .{ .x = 0, .y = drop / scale, .z = 0 }, weight);
        const shift = vsub(anchor, hips);

        for (rig.pose) |*bone| bone.translation = vadd(bone.translation, shift);

        for (rig.sit.legs, [_]f32{ -0.07, 0.07 }, 0..) |leg, spacing, i| {
            const target = vadd(anchor, .{ .x = (inward * 0.46 + spacing) / scale, .y = -0.46 / scale, .z = 0.15 / scale });
            const start = vsub(rig.pose[leg.mid].translation, rig.pose[leg.root].translation);
            const knee = vlerp(start, .{ .x = inward * 0.82, .y = 0.15, .z = 0.42 }, weight);
            ride.placeFoot(&rig.sit, rig.pose, i, vlerp(rig.pose[leg.end].translation, target, weight), knee, true);
        }
    }

    if (drop > 0 and @abs(brace) < 1) seatInCar(rig, (drop - 0.06) / scale, 1 - @abs(brace));

    var mounted: ?render.Mounted = null;
    var working: ?render.Held = null;
    const job = if (brawlart.racing and w >= 0.35 and rig.sit.ok) brawlart.job else null;

    if (brawlart.racing and w >= 0.35 and rig.sit.ok and shared.weapons.specs[weapon].fire == .rocket) {
        const right = rig.sit.arms[1];
        const sight = toWorld(basis, qrot(qmul(qaxis(0, 1, 0, rig.aim_yaw), qaxis(1, 0, 0, -rig.aim_pitch)), .{ .x = 0, .y = 0, .z = 1 })).normalize();
        const launch = render.shoulderGun(arts, weapon, look, place(pos, basis, .{ .x = rig.pose[right.root].translation.x, .y = rig.pose[right.root].translation.y, .z = rig.pose[right.root].translation.z }), basis.x.neg(), sight);
        for ([_]Vec3{ launch.support, launch.grip }, [_]f32{ 0.6, -0.5 }, 0..) |at, side, arm| {
            const off = at.sub(sight.scale(0.06)).sub(pos);

            ride.hold(&rig.sit, rig.pose, arm, .{ .x = off.dot(basis.x) / scale, .y = off.dot(basis.y) / scale, .z = off.dot(basis.z) / scale }, .{ .x = side, .y = -1, .z = -0.1 });
        }

        mounted = launch;
    }

    if (job) |j| working = reloadSeated(rig, arts, weapon, j, mounted, pos, basis);

    var tmp = rig.anim(.drive);

    rig.pose_ptr[0] = rig.pose.ptr;
    tmp.keyframeCount = 1;
    tmp.keyframePoses = @ptrCast(&rig.pose_ptr);
    rl.UpdateModelAnimationEx(rig.model, tmp, 0, tmp, 0, 0);

    const dressed = dress(r, rig, look, colors);

    r.drawModel(rig.wear(look, riderLevel(seat, track), rig.model.boneMatrices), world);

    if (dressed) undress(r);

    const head = place(pos, basis, Vec3{ .x = rig.pose[rig.bones.head].translation.x, .y = rig.pose[rig.bones.head].translation.y, .z = rig.pose[rig.bones.head].translation.z });
    const chest = place(pos, basis, Vec3{ .x = rig.pose[chest_bone].translation.x, .y = rig.pose[chest_bone].translation.y, .z = rig.pose[chest_bone].translation.z });
    const hand = place(pos, basis, Vec3{ .x = rig.pose[rig.bones.hand].translation.x, .y = rig.pose[rig.bones.hand].translation.y, .z = rig.pose[rig.bones.hand].translation.z });
    if (rig.sit.ok) {
        for (0..2) |k| {
            const arm = rig.sit.arms[k];
            const fingers = rig.sit.hands[k];
            const wrist = rig.pose[arm.end].translation;
            const knuckle = rig.pose[fingers.middle].translation;

            rig.grips[k] = place(pos, basis, .{ .x = (wrist.x + knuckle.x) * 0.5, .y = (wrist.y + knuckle.y) * 0.5, .z = (wrist.z + knuckle.z) * 0.5 });
            rig.grip_dirs[k] = toWorld(basis, .{ .x = knuckle.x - wrist.x, .y = knuckle.y - wrist.y, .z = knuckle.z - wrist.z }).normalize();
        }
    }

    brawlart.look = look;
    brawlart.back_at = chest;
    brawlart.origin_at = pos;

    if (rig.sit.ok) {
        const joints = [_]usize{ rig.sit.arms[0].root, rig.sit.arms[0].mid, rig.sit.arms[0].end, rig.sit.hands[0].middle, rig.sit.arms[1].root, rig.sit.arms[1].mid, rig.sit.arms[1].end, rig.sit.hands[1].middle, rig.sit.spine1, rig.sit.neck, rig.bones.head };

        for (joints, &brawlart.joints_at) |bone, *at| {
            const t = rig.pose[bone].translation;

            at.* = place(pos, basis, .{ .x = t.x, .y = t.y, .z = t.z });
        }
    }
    brawlart.guns = .{ .models = models, .arts = arts };

    const body_q = qaxis(0, 1, 0, rig.aim_yaw * w);
    const gear: Basis = .{
        .x = toWorld(basis, qrot(body_q, .{ .x = 1, .y = 0, .z = 0 })),
        .y = toWorld(basis, qrot(body_q, .{ .x = 0, .y = 1, .z = 0 })),
        .z = toWorld(basis, qrot(body_q, .{ .x = 0, .y = 0, .z = 1 })),
    };

    if (!rig.gear) {
        r.draw(kit.helmet, mesh.transform(head.add(gear.y.scale(0.06)), gear, 1), true);
        r.draw(kit.rig, mesh.transform(chest.sub(gear.y.scale(0.05)), gear, 1), true);
        r.draw(kit.pack, mesh.transform(chest.add(gear.z.scale(-0.04)).sub(gear.y.scale(0.02)), gear, 1), true);
    }

    if (w < 0.35) return;

    const point = toWorld(basis, qrot(qmul(qaxis(0, 1, 0, rig.aim_yaw), qaxis(1, 0, 0, -rig.aim_pitch)), .{ .x = 0, .y = 0, .z = 1 })).normalize();

    if (!brawlart.racing) return render.drawGunBare(r, models, arts, weapon, hand.sub(point.scale(render.gripDepth(arts, weapon))), Basis.facing(point), 1, false);

    const held = if (mounted) |m| m.held else render.heldGun(arts, weapon, hand, point);
    const size = render.raceScale(weapon);

    if (job) |j| {
        if (working) |at| {
            const shown = if (mounted != null) at else render.seatedGun(arts, weapon, hand, at.basis);

            return render.drawReloadGun(r, models, arts, weapon, shown, j.kind, j.pose, true);
        }
    }

    render.drawGunBare(r, models, arts, weapon, held.origin, held.basis, size, false);

    if (brawlart.loaded) render.drawLoaded(r, arts, weapon, held.origin, held.basis, size);
}
