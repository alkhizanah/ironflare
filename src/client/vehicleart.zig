const strain = @import("strain.zig");
const std = @import("std");
const ahead = @import("ahead.zig");

pub var tick: ?*const fn () void = null;
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const buggy = @import("buggy.zig");
const keel = @import("keel.zig");
const carwindows = @import("carwindows.zig");
const wreckparts = @import("wreckparts.zig");
pub const Opening = carwindows.Opening;
const fleet = @import("fleet.zig");
const models = @import("models.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const nitro = @import("nitro.zig");
const crash = @import("crash.zig");
const zonda_wrap = @import("zondawrap.zig");

const vehicle = shared.vehicle;
const terrain = shared.terrain;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Basis = mesh.Basis;

pub var salvage: ?*const fn (path: []const u8, model: rl.Model) void = null;
pub var dentable: ?*const fn (kind: usize, model: rl.Model) void = null;

pub const Hero = fleet.Hero;
pub const heroes = fleet.heroes;

const mobile_triangles = 15_000;
const desktop_bike_triangles = 30_000;
const tyre_segments = if (assets.mobile) 16 else 48;
const tyre_triangles = tyre_segments * 7 * 2;
const WheelDetail = enum { full, far, tyre };
const Lod = struct { body: u8, wheels: WheelDetail, compact_front: bool = false, slim: bool = false };
const WheelCut = struct { hero: Hero, removed: *usize };

const HeroArt = struct {
    body: rl.Model,
    mid: ?rl.Model = null,
    far: ?rl.Model = null,
    distant: ?rl.Model = null,
    glass: ?rl.Model = null,
    windows: carwindows.Windows = .{},
    wheel: ?rl.Model = null,
    rear: ?rl.Model = null,
    fork: ?rl.Model = null,
    wheel_far: ?rl.Model = null,
    rear_far: ?rl.Model = null,
    shared_wheels: bool = false,
    own_lods: bool = false,
    multi: bool = false,
    shine: ?gfx.CarMaps = null,
    wheel_shine: ?gfx.CarMaps = null,
    rear_shine: ?gfx.CarMaps = null,
    mid_solid: ?rl.Model = null,
    far_solid: ?rl.Model = null,
    shade: ?rl.Model = null,
    mid_lamp: ?rl.Model = null,
    far_lamp: ?rl.Model = null,
    mobile_lods: [3]?Lod = @splat(null),
    marine_lods: [3]?Lod = @splat(null),
    half_tread: [2]f32 = .{ 0.15, 0.15 },
    mobile_distant: bool = false,
    desktop_bike_mid: ?Lod = null,
    lamps: [2]?Lamp = @splat(null),
    rig: ?buggy.Art = null,

    fn bodyAt(a: *const HeroArt, level: u8) ?rl.Model {
        return switch (level) {
            0 => a.body,
            1 => a.mid,
            else => a.far,
        };
    }

    fn shadowBody(a: *const HeroArt, body: rl.Model) rl.Model {
        if (a.mid) |mid| if (body.meshes == mid.meshes) return a.mid_solid orelse body;
        if (a.far) |far| if (body.meshes == far.meshes) return a.far_solid orelse body;
        return body;
    }

    pub fn lampBody(a: *const HeroArt, body: rl.Model) rl.Model {
        if (a.mid) |mid| if (body.meshes == mid.meshes) return a.mid_lamp orelse body;
        if (a.far) |far| if (body.meshes == far.meshes) return a.far_lamp orelse body;
        return body;
    }

    fn wheelTriangles(a: *const HeroArt, detail: WheelDetail, bike: bool) usize {
        if (detail == .tyre) return tyre_triangles * @as(usize, if (bike) 2 else 4);

        const front = if (detail == .full) a.wheel else a.wheel_far;
        const rear = if (detail == .full) a.rear else a.rear_far;
        if (bike) return triangles(front) + triangles(rear);
        if (front == null) return 0;

        return 2 * (triangles(front) + triangles(rear orelse front));
    }

    fn setMobileLods(a: *HeroArt, h: Hero, removed: [3]usize) void {
        const bike = vehicle.specs[h.kind].class == .bike;
        const glass = if (bike) 0 else triangles(a.glass);
        const suspension = if (a.rig) |*rig| rig.triangles(h.kind) else 0;

        a.mobile_distant = a.distant != null and triangles(a.distant) + glass <= mobile_triangles;

        for (&a.mobile_lods, 0..) |*lod_choice, wanted| {
            // The triangle cap can already put the nearest car on its middle mesh.
            // Start the next choice at the next available body mesh.
            const first = if (wanted == 1 and a.mobile_lods[0] != null and a.mobile_lods[0].?.body > 0) 2 else if (wanted == 1) h.phone_mid else wanted;
            const wheel_order: [3]WheelDetail = if (wanted == 0) .{ .full, .far, .tyre } else .{ .far, .full, .tyre };
            var detail_pass: usize = 0;
            search: while (detail_pass < 2) : (detail_pass += 1) {
                for (first..3) |i| {
                    const level: u8 = @intCast(i);
                    const body = a.bodyAt(level) orelse continue;
                    const extras = if (bike and level == 0) triangles(a.fork) else if (level < 2) suspension else 0;
                    const body_tris = triangles(body) + removed[level] + glass + extras;

                    for (wheel_order) |wheels| {
                        if ((wheels == .tyre) != (detail_pass == 1)) continue;
                        if (wheels == .full and level == 2) continue;
                        if (wheels == .far and a.wheel_far == null) continue;
                        const total = body_tris + a.wheelTriangles(wheels, bike);
                        if (total > mobile_triangles) continue;

                        lod_choice.* = .{ .body = level, .wheels = wheels };
                        if (wanted == 0) rl.TraceLog(rl.LOG_INFO, "Mobile vehicle %s: %d triangles", h.dir.ptr, @as(c_int, @intCast(total)));
                        break :search;
                    }
                }
            }

            if (lod_choice.* == null and wanted == 1) lod_choice.* = a.mobile_lods[0];
        }
    }

    // Keep the same shell and use the car's own wheel LODs to make room
    // for the mechanism only on models already against the triangle cap.
    fn setMarineLods(a: *HeroArt, h: Hero, rig: *const keel.Rig) void {
        const limit = if (assets.mobile) mobile_triangles else 30_000;
        const glass = triangles(a.glass);
        const suspension = if (a.rig) |*s| s.triangles(h.kind) else 0;
        for (&a.marine_lods, 0..) |*slot, wanted| {
            const road = a.lodAt(@intCast(wanted)) orelse continue;
            search: for (road.body..3) |i| {
                const level: u8 = @intCast(i);
                const body = a.bodyAt(level) orelse continue;
                const has_axles = a.rig != null and level < 2;
                const shell = triangles(body) + glass + if (has_axles) suspension else 0;
                for ([_]Lod{
                    .{ .body = level, .wheels = road.wheels },
                    .{ .body = level, .wheels = .full, .compact_front = true },
                    .{ .body = level, .wheels = .far },
                    .{ .body = level, .wheels = .far, .slim = true },
                }) |candidate| {
                    if (candidate.slim and !assets.mobile) continue;
                    if (candidate.compact_front and road.wheels != .full) continue;
                    if ((candidate.compact_front or candidate.wheels == .far) and a.wheel_far == null) continue;
                    const wheels = if (candidate.compact_front)
                        2 * (triangles(a.wheel_far) + triangles(a.rear orelse a.wheel))
                    else
                        a.wheelTriangles(candidate.wheels, false);
                    const saved = if (candidate.slim and has_axles) a.rig.?.sleeveSavings(h.kind) else 0;
                    const total = shell + wheels + rig.triangles(has_axles, candidate.slim) - saved;
                    if (total > limit) continue;
                    slot.* = candidate;
                    if (wanted == 0) rl.TraceLog(rl.LOG_INFO, "Amphibious car %s: %d triangles", h.dir.ptr, @as(c_int, @intCast(total)));
                    break :search;
                }
            }
        }
    }

    fn lodAt(a: *const HeroArt, wanted: u8) ?Lod {
        if (assets.mobile) return a.mobile_lods[wanted];
        return .{ .body = wanted, .wheels = if (wanted < 2) .full else if (a.wheel_far != null) .far else .tyre };
    }

    fn setDesktopBikeMid(a: *HeroArt, removed: [3]usize) void {
        const choices = [_]Lod{
            .{ .body = 1, .wheels = .far },
            .{ .body = 1, .wheels = .full },
            .{ .body = 2, .wheels = .far },
            .{ .body = 1, .wheels = .tyre },
            .{ .body = 2, .wheels = .tyre },
            .{ .body = 0, .wheels = .full },
            .{ .body = 0, .wheels = .far },
            .{ .body = 0, .wheels = .tyre },
        };

        for (choices) |choice| {
            const body = a.bodyAt(choice.body) orelse continue;
            const fork = if (choice.body == 0) triangles(a.fork) else 0;
            if (choice.wheels == .full and (a.wheel == null or a.rear == null)) continue;
            if (choice.wheels == .far and (a.wheel_far == null or a.rear_far == null)) continue;
            if (triangles(body) + removed[choice.body] + fork + a.wheelTriangles(choice.wheels, true) > desktop_bike_triangles) continue;

            a.desktop_bike_mid = choice;
            return;
        }
    }
};

fn triangles(model: ?rl.Model) usize {
    const m = model orelse return 0;
    var total: usize = 0;
    for (m.meshes[0..@intCast(m.meshCount)]) |part| total += @intCast(part.triangleCount);
    return total;
}

fn treadHalf(model: rl.Model) f32 {
    var half: f32 = 0;
    for (model.meshes[0..@intCast(model.meshCount)]) |part| {
        if (part.vertices == null) continue;
        const bounds = rl.GetMeshBoundingBox(part);
        half = @max(half, @abs(bounds.min.x), @abs(bounds.max.x));
    }
    return if (half > 0.065 and half < 0.3) half else 0.15;
}

pub const Art = struct {
    marine: ?keel.Rig = null,
    models: [vehicle.count]?HeroArt = @splat(null),

    pub fn build(cars_dir: []const u8, want: *const [vehicle.count]bool) Art {
        var a: Art = .{};

        if (shared.maps.battle.current() != null or std.c.getenv("DF_LABREQ") != null) a.marine = keel.Rig.init();
        warm_pending = true;

        for (heroes) |h| {
            if (want[h.kind]) ahead.start("car {s}", .{h.dir});
        }

        for (heroes) |h| {
            if (!want[h.kind]) continue;

            if (tick) |t| t();

            const tag = ahead.tag("car {s}", .{h.dir});

            defer tag.end();

            if (!a.addBody(cars_dir, h.kind)) continue;

            a.addParts(cars_dir, h.kind);
        }

        return a;
    }

    pub fn addBody(a: *Art, cars_dir: []const u8, kind: usize) bool {
        keep_cpu = !heroes[kind].own_art and std.c.getenv("DF_NOMERGE") == null;

        const body = load(cars_dir, heroes[kind].dir, "body") orelse {
            keep_cpu = false;

            return false;
        };

        if (assets.mobile) rl.SetTextureFilter(albedo(body).*, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
        a.models[kind] = .{ .body = body };
        zonda_wrap.retain(kind);

        return true;
    }

    pub fn addParts(a: *Art, cars_dir: []const u8, kind: usize) void {
        a.loadParts(cars_dir, kind, false);
    }

    pub fn addPreviewParts(a: *Art, cars_dir: []const u8, kind: usize) void {
        a.loadParts(cars_dir, kind, true);
    }

    fn loadParts(a: *Art, cars_dir: []const u8, kind: usize, preview: bool) void {
        const h = heroes[kind];
        var art = a.models[kind] orelse return;
        const body = art.body;
        // Apply the existing LOD policy to the original geometry counts.
        var removed: [3]usize = @splat(0);

        if (!preview) {
            if (h.own_art) {
                art.mid = load(cars_dir, h.dir, "body.lod1");
                art.far = load(cars_dir, h.dir, "body.lod2");
                art.own_lods = true;
            } else {
                const mid_cut: ?WheelCut = if (h.strip_lod_wheels) .{ .hero = h, .removed = &removed[1] } else null;
                const far_cut: ?WheelCut = if (h.strip_lod_wheels) .{ .hero = h, .removed = &removed[2] } else null;
                art.mid = lod(cars_dir, h.dir, "body.lod1", body, mid_cut);
                art.far = lod(cars_dir, h.dir, "body.lod2", body, far_cut);
                art.distant = lod(cars_dir, h.dir, "body.lod3", body, null);
            }
        }

        art.glass = loadStripped(cars_dir, h.dir, "glass", null, !preview);
        if (!preview) if (art.glass) |glass| {
            art.windows = carwindows.Windows.init(kind, glass);
            mesh.dropCpu(glass);
        };

        if (h.split and h.own_art) {
            art.wheel = load(cars_dir, h.dir, "wheelF");
            art.rear = load(cars_dir, h.dir, "wheelR");
        } else if (h.split and vehicle.specs[h.kind].class == .bike) {
            art.wheel = lod(cars_dir, h.dir, "wheelF", body, null);
            art.rear = lod(cars_dir, h.dir, "wheelR", body, null);
            art.shared_wheels = true;

            if (h.head != null) art.fork = lod(cars_dir, h.dir, "fork", body, null);

            if (!preview) {
                art.wheel_far = lod(cars_dir, h.dir, "wheelF.far", body, null);
                art.rear_far = lod(cars_dir, h.dir, "wheelR.far", body, null);
            }
        } else if (h.split and body.materialCount > 2) {
            art.wheel = lod(cars_dir, h.dir, "wheel", body, null);
            art.rear = lod(cars_dir, h.dir, "wheelR", body, null);
            art.shared_wheels = true;
            art.multi = true;
            if (!preview) {
                art.wheel_far = lod(cars_dir, h.dir, "wheel.far", body, null);
                art.rear_far = lod(cars_dir, h.dir, "wheelR.far", body, null);
            }
        } else if (h.split) {
            art.wheel = load(cars_dir, h.dir, "wheel");
            art.rear = load(cars_dir, h.dir, "wheelR");
        }

        if (buggy.is(kind)) art.rig = buggy.Art.load(cars_dir, h.dir, kind, body, assets.mobile, &bare);

        if (std.c.getenv("DF_NOSHINE") != null) shine_on = false;

        if (!h.own_art) {
            const car = vehicle.specs[h.kind].class != .bike;

            art.shine = gfx.CarMaps.load(cars_dir, h.dir, "body");

            if (art.shine) |*maps| maps.mask_flipped = flipped_masks.has(h.dir);

            if (car and art.wheel != null and !art.multi) art.wheel_shine = gfx.CarMaps.load(cars_dir, h.dir, "wheel");

            if (car and art.rear != null and !art.multi) art.rear_shine = gfx.CarMaps.load(cars_dir, h.dir, "wheelR");
        }

        if (a.marine != null and !preview and vehicle.specs[kind].class != .bike) {
            if (art.wheel) |w| art.half_tread = .{ treadHalf(w), treadHalf(art.rear orelse w) };
        }
        if (keep_cpu) mergeParts(&art, cars_dir, h);
        if (!preview) {
            if (assets.mobile) {
                art.setMobileLods(h, removed);
                if (art.rig) |*rig| rig.each(&mesh.dropCpu);
            } else if (vehicle.specs[kind].class == .bike) {
                art.setDesktopBikeMid(removed);
            }
            if (a.marine) |*rig| {
                if (vehicle.specs[kind].class != .bike) art.setMarineLods(h, rig);
            }
        }

        keep_cpu = false;
        a.models[kind] = art;
    }

    pub fn unload(a: Art) void {
        if (a.marine) |rig| rig.unload();
        for (a.models, 0..) |slot, kind| {
            wreckparts.forget(kind);

            if (slot) |art| release(art, kind);
        }
    }

    pub fn follow(a: *Art, cars_dir: []const u8, used: *const [vehicle.count]bool) void {
        for (&a.models, 0..) |*slot, kind| {
            if (used[kind] or slot.* == null) continue;

            wreckparts.forget(kind);
            release(slot.*.?, kind);
            slot.* = null;
        }

        for (used, 0..) |want, kind| {
            if (!want or a.models[kind] != null) continue;

            if (a.addBody(cars_dir, kind)) a.addParts(cars_dir, kind);

            return;
        }
    }

    fn release(art: HeroArt, kind: usize) void {
        zonda_wrap.release(kind);
        if (art.rig) |*rig| rig.each(&shed);

        // Lamp VAOs reference the original mid/far vertex buffers.
        for ([_]?rl.Model{ art.mid_lamp, art.far_lamp, art.mid_solid, art.far_solid, art.shade }) |l| {
            if (l) |m| rl.UnloadModel(m);
        }

        for ([_]?rl.Model{ art.mid, art.far, art.distant }, 0..) |l, k| {
            const m = l orelse continue;

            if (art.own_lods and k < 2) {
                drop(m);
                continue;
            }

            unshare(m);
            drop(m);
        }

        art.windows.deinit();
        if (art.glass) |g| drop(g);
        drop(art.body);

        if (art.shine) |m| m.unload();

        if (art.wheel_shine) |m| m.unload();

        if (art.rear_shine) |m| m.unload();

        for ([_]?rl.Model{ art.wheel_far, art.rear_far }) |l| {
            const m = l orelse continue;

            unshare(m);
            drop(m);
        }

        for ([_]?rl.Model{ art.wheel, art.rear, art.fork }) |l| {
            const m = l orelse continue;

            if (art.shared_wheels) unshare(m);

            drop(m);
        }
    }
};

fn albedo(model: rl.Model) *allowzero rl.Texture2D {
    return &model.materials[@intCast(model.meshMaterial[0])].maps[0].texture;
}

fn blank() rl.Texture2D {
    return .{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
}

var forced_lod: ?u8 = null;
var forced_read = false;

fn forcedLod() ?u8 {
    if (!forced_read) {
        forced_read = true;

        if (std.c.getenv("DF_CARLOD")) |t| forced_lod = std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch null;
        if (@import("walkcam.zig").setting("DF_CARLOD", "debug.df.carlod")) |f| forced_lod = @intFromFloat(f);
        if (@import("walkcam.zig").setting("DF_CARFAR", "debug.df.carfar")) |f| car_far_px = f;
    }

    return forced_lod;
}

var whole_px: ?f32 = null;

fn wholePx() f32 {
    if (whole_px == null) whole_px = @import("walkcam.zig").setting("DF_CARWHOLE", "debug.df.carwhole") orelse 95;

    return whole_px.?;
}

var spin_test: ?bool = null;

fn spinTest() f32 {
    if (spin_test == null) spin_test = std.c.getenv("DF_SPINTEST") != null;

    return if (spin_test.?) @floatCast(@mod(rl.GetTime() * 7, std.math.tau)) else 0;
}

fn unshare(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |*mat| mat.maps[0].texture = blank();
}

fn lod(dir: []const u8, name: []const u8, part: []const u8, body: rl.Model, cut: ?WheelCut) ?rl.Model {
    const m = loadStripped(dir, name, part, if (cut) |c| c.hero else null, false) orelse return null;

    if (body.materialCount > 2 and m.materialCount > 2) {
        const n: usize = @intCast(@min(m.materialCount, body.materialCount));

        for (1..n) |j| {
            const t = m.materials[j].maps[0].texture;

            if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);

            m.materials[j].maps[0].texture = body.materials[j].maps[0].texture;
        }
    } else {
        if (albedo(m).id > 0 and albedo(m).id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(albedo(m).*);

        albedo(m).* = albedo(body).*;
    }

    // The salvage hook has already seen the original stripped mesh. Compaction
    // here also feeds the merged draw meshes and their shadow copies.
    if (cut) |c| c.removed.* = compactWheelLod(m);

    return m;
}

fn bare(dir: []const u8, name: []const u8, part: []const u8, body: rl.Model) ?rl.Model {
    return lod(dir, name, part, body, null);
}

fn drop(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        const t = m.maps[0].texture;

        if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);
    }

    rl.UnloadModel(model);
}

fn load(dir: []const u8, name: []const u8, part: []const u8) ?rl.Model {
    return loadStripped(dir, name, part, null, false);
}

fn loadStripped(dir: []const u8, name: []const u8, part: []const u8, wheels_of: ?Hero, retain_vertices: bool) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.glb", .{ dir, name, part }, 0) catch return null;

    if (!assets.exists(path)) return null;

    assets.pace();

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return null;

    assets.pace();
    etc.apply(model, path);

    if (wheels_of) |h| stripWheels(model, h);

    const merged = if (model.materialCount > 2) model else mesh.mergeFlat(model);

    if (salvage) |hook| hook(path, merged);
    if (std.mem.eql(u8, part, "body.lod1") and shared.maps.battle.current() != null) @import("nitrofx.zig").locatePipes(name, merged);

    if (!retain_vertices and (!keep_cpu or model.materialCount <= 2)) mesh.dropCpu(merged);

    return merged;
}

pub fn crisp(model: rl.Model, filter: c_int) void {
    for (0..@intCast(model.materialCount)) |i| {
        const texture = model.materials[i].maps[rl.MATERIAL_MAP_ALBEDO].texture;

        if (!@import("mips.zig").pictured(texture.id)) continue;
        if (assets.mobile) rl.SetTextureFilter(texture, filter) else @import("mips.zig").surface(texture);
    }
}

var keep_cpu = false;

const Masks = struct {
    value: [64][4]u8 = undefined,
    flat: [64]bool = @splat(false),
};

fn flatMask(dir: []const u8, name: []const u8, tag: []const u8) ?[4]u8 {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/body.{s}.png", .{ dir, name, tag }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const image = rl.LoadImage(path.ptr);

    defer rl.UnloadImage(image);

    if (image.width * image.height > 16) return null;

    const c = rl.GetImageColor(image, 0, 0);

    for (0..@intCast(image.height)) |y| {
        for (0..@intCast(image.width)) |x| {
            const o = rl.GetImageColor(image, @intCast(x), @intCast(y));

            if (o.r != c.r or o.g != c.g or o.b != c.b or o.a != c.a) return null;
        }
    }

    return .{ c.r, c.g, c.b, c.a };
}

fn hasMap(dir: []const u8, name: []const u8, tag: []const u8) bool {
    var buf: [512]u8 = undefined;
    const ext: []const u8 = if (assets.mobile) "etc" else "png";
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/body.{s}.{s}", .{ dir, name, tag, ext }, 0) catch return false;

    return assets.exists(path);
}

fn readMasks(dir: []const u8, name: []const u8, count: usize) Masks {
    var out: Masks = .{};
    const shared_mask = flatMask(dir, name, "mat");
    var tag: [8]u8 = undefined;

    for (1..@min(count, out.flat.len)) |j| {
        const kind = std.fmt.bufPrint(&tag, "k{d}", .{j}) catch break;
        const v = if (hasMap(dir, name, kind)) flatMask(dir, name, kind) else shared_mask;

        if (v) |value| {
            out.value[j] = value;
            out.flat[j] = true;
        }
    }

    return out;
}

fn mergeParts(art: *HeroArt, dir: []const u8, hero: Hero) void {
    const count: usize = @intCast(art.body.materialCount);
    const maps = if (art.shine) |*m| m else null;
    const slot = count;
    const masks = readMasks(dir, hero.dir, count);
    var flat_used = false;

    for ([_]*?rl.Model{ &art.mid, &art.far, &art.distant, &art.wheel, &art.rear, &art.fork, &art.wheel_far, &art.rear_far }) |part| {
        if (part.*) |m| {
            part.* = mergeMaterials(m, &masks, slot, maps != null, &flat_used);

            if (part == (if (assets.mobile) &art.far else &art.mid)) wreckparts.keep(hero.kind, part.*.?);

            if (part == &art.mid) {
                if (dentable) |hook| hook(hero.kind, part.*.?);

                art.mid_solid = solidCopy(part.*.?, null);
                art.mid_lamp = rearLampCopy(part.*.?, hero);
            }
            if (part == &art.far) {
                art.far_solid = solidCopy(part.*.?, null);
                art.far_lamp = rearLampCopy(part.*.?, hero);
            }

            if (part != &art.far and part != &art.wheel_far and part != &art.rear_far) mesh.dropCpu(part.*.?);
        }
    }

    if (assets.mobile and art.distant == null and vehicle.specs[hero.kind].class != .bike) {
        if (art.far) |far| if (art.wheel_far) |front| {
            art.distant = distantCopy(far, front, art.rear_far orelse front, hero);
            if (art.distant) |distant| mesh.dropCpu(distant);
        };
    }

    if (assets.mobile and vehicle.specs[hero.kind].class != .bike) {
        if (art.far) |far| art.shade = shadeCopy(far, hero);
    }

    for ([_]?rl.Model{ art.far, art.wheel_far, art.rear_far }) |part| {
        if (part) |m| mesh.dropCpu(m);
    }

    art.body = mergeMaterials(art.body, &masks, slot, maps != null, &flat_used);
    art.lamps = markedLamps(art.body);
    mesh.dropCpu(art.body);

    if (!flat_used) return;

    const m = maps orelse return;

    if (slot >= m.masks.len) return;

    var pixels: [64][4]u8 = @splat(.{ 0, 0, 0, 255 });

    for (1..@min(count, pixels.len)) |j| {
        if (masks.flat[j]) pixels[j] = masks.value[j];
    }

    const image: rl.Image = .{ .data = &pixels, .width = @intCast(count), .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const atlas = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(atlas, rl.TEXTURE_FILTER_POINT);
    m.masks[slot] = atlas;
}

const round_segments = 12;
const shade_grid: f32 = 0.06;

const Round = struct {
    vertices: [round_segments * 2 * 3]f32,
    indices: [(round_segments * 4 - 4) * 3]c_ushort,

    fn init(center: Vec3, radius: f32, half: f32) Round {
        var out: Round = undefined;
        var n: usize = 0;

        for (0..round_segments) |i| {
            const a = std.math.tau * @as(f32, @floatFromInt(i)) / round_segments;

            for ([_]f32{ -half, half }, 0..) |x, side| {
                const v = (i * 2 + side) * 3;

                out.vertices[v] = center.x + x;
                out.vertices[v + 1] = center.y + @cos(a) * radius;
                out.vertices[v + 2] = center.z + @sin(a) * radius;
            }
        }

        for (0..round_segments) |i| {
            const a = i * 2;
            const b = (i + 1) % round_segments * 2;

            for ([_]usize{ a, a + 1, b, b, a + 1, b + 1 }) |v| {
                out.indices[n] = @intCast(v);
                n += 1;
            }
        }

        for (1..round_segments - 1) |i| {
            for ([_]usize{ 0, i * 2, i * 2 + 2, 1, i * 2 + 3, i * 2 + 1 }) |v| {
                out.indices[n] = @intCast(v);
                n += 1;
            }
        }

        return out;
    }

    fn piece(round: *Round) rl.Mesh {
        var m: rl.Mesh = std.mem.zeroes(rl.Mesh);

        m.vertexCount = round.vertices.len / 3;
        m.triangleCount = round.indices.len / 3;
        m.vertices = &round.vertices;
        m.indices = &round.indices;

        return m;
    }
};

fn shadeCopy(far: rl.Model, h: Hero) ?rl.Model {
    var meshes: [260]rl.Mesh = undefined;
    var owners: [260]c_int = undefined;
    const n: usize = @intCast(far.meshCount);

    if (n + 5 > meshes.len) return null;

    var rounds: [4]Round = undefined;
    var panel: [12]f32 = undefined;
    var panel_faces = [6]c_ushort{ 0, 1, 2, 0, 2, 3 };
    var total = n + 4;

    @memcpy(meshes[0..n], far.meshes[0..n]);
    @memcpy(owners[0..n], far.meshMaterial[0..n]);

    const solid = for (0..n) |i| {
        if (far.materials[@intCast(owners[i])].maps[0].color.a >= 250) break owners[i];
    } else return null;

    for ([_]Vec3{ h.front, h.rear }, h.tread, 0..) |base, tread, axle| {
        for ([_]f32{ 1, -1 }, 0..) |side, k| {
            const i = axle * 2 + k;
            const radius = @max(base.y, tread);

            rounds[i] = .init(vec(base.x * side, base.y, base.z).scale(1 / h.scale), radius / h.scale, base.y * 0.4 / h.scale);
            meshes[n + i] = rounds[i].piece();
            owners[n + i] = solid;
        }
    }

    if (h.under_wing) |u| {
        panel = .{ -u.half, u.low, u.z, u.half, u.low, u.z, u.half, u.high, u.z, -u.half, u.high, u.z };

        for (&panel) |*c| c.* /= h.scale;

        meshes[total] = std.mem.zeroes(rl.Mesh);
        meshes[total].vertexCount = 4;
        meshes[total].triangleCount = 2;
        meshes[total].vertices = &panel;
        meshes[total].indices = &panel_faces;
        owners[total] = solid;
        total += 1;
    }

    var model = far;

    model.meshCount = @intCast(total);
    model.meshes = &meshes;
    model.meshMaterial = &owners;

    return solidCopy(model, shade_grid / h.scale);
}

fn solidCopy(model: rl.Model, grid: ?f32) ?rl.Model {
    const n: usize = @intCast(model.meshCount);
    var members: [256]usize = undefined;
    var count: usize = 0;

    if (n < 2 or n > members.len) return null;

    for (0..n) |i| {
        const m = model.meshes[i];

        if (model.materials[@intCast(model.meshMaterial[i])].maps[0].color.a < 250) continue;

        if (m.vertices == null or m.boneIndices != null or m.animVertices != null) continue;

        members[count] = i;
        count += 1;
    }

    if (count < 2) return null;

    var meshes: [256]rl.Mesh = undefined;
    var out_n: usize = 0;
    var start: usize = 0;

    while (start < count) {
        var verts: usize = 0;
        var end = start;

        while (end < count) : (end += 1) {
            const vc: usize = @intCast(model.meshes[members[end]].vertexCount);

            if (end > start and verts + vc > 65535) break;

            verts += vc;
        }

        meshes[out_n] = positions(model, members[start..end], grid);
        out_n += 1;
        start = end;
    }

    return opaqueCopy(model.transform, meshes[0..out_n]) orelse {
        for (meshes[0..out_n]) |m| rl.UnloadMesh(m);
        return null;
    };
}

fn opaqueCopy(transform: rl.Matrix, meshes: []const rl.Mesh) ?rl.Model {
    const mesh_data = rl.MemAlloc(@intCast(meshes.len * @sizeOf(rl.Mesh))) orelse return null;
    const materials = rl.MemAlloc(@sizeOf(rl.Material)) orelse {
        rl.MemFree(mesh_data);
        return null;
    };
    const owners = rl.MemAlloc(@intCast(meshes.len * @sizeOf(c_int))) orelse {
        rl.MemFree(materials);
        rl.MemFree(mesh_data);
        return null;
    };

    var out = std.mem.zeroes(rl.Model);
    out.transform = transform;
    out.meshCount = @intCast(meshes.len);
    out.meshes = @ptrCast(@alignCast(mesh_data));
    @memcpy(out.meshes[0..meshes.len], meshes);
    out.materialCount = 1;
    out.materials = @ptrCast(@alignCast(materials));
    out.materials[0] = rl.LoadMaterialDefault();
    out.meshMaterial = @ptrCast(@alignCast(owners));
    @memset(out.meshMaterial[0..meshes.len], 0);

    return out;
}

fn snap(out: *rl.Mesh, grid: f32) !void {
    const Cell = struct { first: c_ushort, sum: Vec3, count: f32 };
    const verts: usize = @intCast(out.vertexCount);
    const tris: usize = @intCast(out.triangleCount);
    const alloc = std.heap.page_allocator;

    var cells: std.AutoArrayHashMapUnmanaged([3]i32, Cell) = .empty;
    var seen: std.AutoHashMapUnmanaged([3]c_ushort, void) = .empty;
    const owner = try alloc.alloc(c_ushort, verts);

    defer cells.deinit(alloc);
    defer seen.deinit(alloc);
    defer alloc.free(owner);

    for (owner, 0..) |*first, v| {
        const p = vec(out.vertices[v * 3], out.vertices[v * 3 + 1], out.vertices[v * 3 + 2]);
        const key = [3]i32{ @intFromFloat(@round(p.x / grid)), @intFromFloat(@round(p.y / grid)), @intFromFloat(@round(p.z / grid)) };
        const slot = try cells.getOrPut(alloc, key);

        if (!slot.found_existing) slot.value_ptr.* = .{ .first = @intCast(v), .sum = .{}, .count = 0 };

        slot.value_ptr.sum = slot.value_ptr.sum.add(p);
        slot.value_ptr.count += 1;
        first.* = slot.value_ptr.first;
    }

    try seen.ensureTotalCapacity(alloc, @intCast(tris));

    for (cells.values()) |cell| {
        const p = cell.sum.scale(1 / cell.count);
        const v = @as(usize, cell.first) * 3;

        out.vertices[v] = p.x;
        out.vertices[v + 1] = p.y;
        out.vertices[v + 2] = p.z;
    }

    var kept: usize = 0;

    for (0..tris) |t| {
        const face = [3]c_ushort{ owner[out.indices[t * 3]], owner[out.indices[t * 3 + 1]], owner[out.indices[t * 3 + 2]] };
        var key = face;

        std.mem.sort(c_ushort, &key, {}, std.sort.asc(c_ushort));

        if (key[0] == key[1] or key[1] == key[2] or seen.contains(key)) continue;

        seen.putAssumeCapacity(key, {});
        for (face, 0..) |v, corner| out.indices[kept * 3 + corner] = v;
        kept += 1;
    }

    out.triangleCount = @intCast(kept);
}

fn positions(model: rl.Model, members: []const usize, grid: ?f32) rl.Mesh {
    var verts: usize = 0;
    var tris: usize = 0;

    for (members) |k| {
        verts += @intCast(model.meshes[k].vertexCount);
        tris += @intCast(model.meshes[k].triangleCount);
    }

    var out: rl.Mesh = std.mem.zeroes(rl.Mesh);

    out.vertexCount = @intCast(verts);
    out.triangleCount = @intCast(tris);
    out.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(@max(1, tris * 3) * @sizeOf(c_ushort)))));

    var vbase: usize = 0;
    var ibase: usize = 0;

    for (members) |k| {
        const m = model.meshes[k];
        const vc: usize = @intCast(m.vertexCount);
        const tc: usize = @intCast(m.triangleCount);

        @memcpy(out.vertices[vbase * 3 .. (vbase + vc) * 3], m.vertices[0 .. vc * 3]);

        for (0..tc) |t| {
            for (lampFace(m, t), 0..) |idx, corner| out.indices[ibase + t * 3 + corner] = @intCast(vbase + idx);
        }

        vbase += vc;
        ibase += tc * 3;
    }

    if (grid) |size| snap(&out, size) catch {};
    rl.UploadMesh(&out, false);
    rl.MemFree(out.vertices);
    out.vertices = null;

    return out;
}

const classic_kind = 0;
const lamp_mark = 38;

const Lamp = struct { at: Vec3, wide: f32, tall: f32 };

fn markedLamps(model: rl.Model) [2]?Lamp {
    var low: [2]Vec3 = @splat(.{ .x = 9, .y = 9, .z = 9 });
    var high: [2]Vec3 = @splat(.{ .x = -9, .y = -9, .z = -9 });

    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        if (m.colors == null or m.vertices == null) continue;

        for (0..@intCast(m.vertexCount)) |i| {
            if (m.colors[i * 4 + 3] >= lamp_mark) continue;

            const p = vec(m.vertices[i * 3], m.vertices[i * 3 + 1], m.vertices[i * 3 + 2]);

            for ([_]f32{ 1, -1 }, 0..) |side, k| {
                if (p.x * side < -0.02) continue;

                low[k] = .{ .x = @min(low[k].x, p.x), .y = @min(low[k].y, p.y), .z = @min(low[k].z, p.z) };
                high[k] = .{ .x = @max(high[k].x, p.x), .y = @max(high[k].y, p.y), .z = @max(high[k].z, p.z) };
            }
        }
    }

    var out: [2]?Lamp = @splat(null);

    for (&out, low, high) |*lamp, a, b| {
        if (b.x < a.x) continue;

        const wide = @min((b.x - a.x) * 0.5, 0.26);

        lamp.* = .{ .at = vec(if (a.x + b.x > 0) b.x - wide else a.x + wide, (a.y + b.y) * 0.5, a.z), .wide = wide, .tall = (b.y - a.y) * 0.5 };
    }

    return out;
}

const Slowing = struct { trail: f32 = 0, level: f32 = 0, turn: u32 = 0 };

var slowing: [32]Slowing = @splat(.{});
var turn: u32 = 0;
var turn_time: f32 = 0;

pub fn stepBrakes(dt: f32) void {
    turn +%= 1;
    turn_time = @min(dt, 0.05);
}

fn braking(v: vehicle.Vehicle) f32 {
    const s = &slowing[draw_slot % slowing.len];

    if (@abs(v.speed) < 0.2) return 0;
    if (s.turn == turn) return s.level;

    s.turn = turn;

    const speed = @abs(v.speed);
    const dt = turn_time;

    s.trail += (speed - s.trail) * (1 - @exp(-dt / 0.12));

    const wanted: f32 = if (v.occupied and s.trail - speed > 0.65) 1 else 0;

    s.level += (wanted - s.level) * @min(1, dt * (if (wanted > s.level) @as(f32, 22) else 9));

    return s.level;
}

const LampBounds = struct {
    rear: f32,
    top: f32,

    fn keeps(b: LampBounds, vertices: [*c]f32, face: [3]usize) bool {
        var above = true;
        var forward = true;
        for (face) |v| {
            above = above and vertices[v * 3 + 1] >= b.top;
            forward = forward and vertices[v * 3 + 2] >= b.rear;
        }
        return !above and !forward;
    }
};

fn lampFace(m: rl.Mesh, t: usize) [3]usize {
    const i = t * 3;
    return if (m.indices == null) .{ i, i + 1, i + 2 } else .{ m.indices[i], m.indices[i + 1], m.indices[i + 2] };
}

fn rearLampCopy(model: rl.Model, hero: Hero) ?rl.Model {
    const spec = vehicle.specs[hero.kind];
    if (!(hero.scale > 0) or !std.math.isFinite(hero.scale)) return null;
    // Match the lamp support in nitrofx.wrap_fs with room for float rounding.
    const bounds: LampBounds = .{ .rear = -0.27 * spec.length / hero.scale, .top = 0.76 * spec.height / hero.scale };
    const max_faces = 8192;
    const Retained = struct { mesh: usize, count: usize };
    var members: [32]Retained = undefined;
    var member_count: usize = 0;
    var original: usize = 0;
    var kept: usize = 0;
    var largest: usize = 0;

    const parts = model.meshes[0..@intCast(model.meshCount)];
    for (parts, 0..) |part, i| {
        if (model.materials[@intCast(model.meshMaterial[i])].maps[0].color.a < 250 or part.triangleCount == 0) continue;
        if (part.vertices == null or part.normals == null or part.boneIndices != null or part.animVertices != null) return null;
        const vertices = std.math.cast(u16, part.vertexCount) orelse return null;
        const faces = std.math.cast(usize, part.triangleCount) orelse return null;
        original += faces;
        var retained: usize = 0;
        for (0..faces) |t| {
            const face = lampFace(part, t);
            if (@max(face[0], face[1], face[2]) >= vertices) return null;
            if (bounds.keeps(part.vertices, face)) retained += 1;
        }

        if (retained == 0) continue;
        if (part.vaoId == 0 or part.vboId == null or member_count == members.len or retained > max_faces - kept) return null;
        members[member_count] = .{ .mesh = i, .count = retained };
        member_count += 1;
        kept += retained;
        largest = @max(largest, retained);
    }

    if (kept == 0 or kept * 4 > original * 3) return null;

    const alloc = std.heap.page_allocator;
    const indices = alloc.alloc(u16, largest * 3) catch return null;
    defer alloc.free(indices);
    var meshes: [members.len]rl.Mesh = undefined;
    var built: usize = 0;
    defer for (meshes[0..built]) |m| rl.UnloadMesh(m);

    for (members[0..member_count]) |member| {
        const part = parts[member.mesh];
        var cursor: usize = 0;
        for (0..@intCast(part.triangleCount)) |t| {
            const face = lampFace(part, t);
            if (!bounds.keeps(part.vertices, face)) continue;
            indices[cursor..][0..3].* = .{ @intCast(face[0]), @intCast(face[1]), @intCast(face[2]) };
            cursor += 3;
        }
        std.debug.assert(cursor == member.count * 3);
        meshes[built] = borrowedLampMesh(part, indices[0..cursor]) orelse return null;
        built += 1;
    }

    const out = opaqueCopy(model.transform, meshes[0..built]) orelse return null;
    built = 0;
    return out;
}

fn borrowedLampMesh(source: rl.Mesh, indices: []const u16) ?rl.Mesh {
    const pos = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_POSITION;
    const normal = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_NORMAL;
    const elements = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES;
    if (source.vboId[pos] == 0 or source.vboId[normal] == 0) return null;

    // Raylib frees every entry in vboId and checks indices to select indexed
    // drawing. Only the new element buffer is owned by this mesh.
    const buffer_slots = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_BONEWEIGHTS + 1;
    var mesh_out = std.mem.zeroes(rl.Mesh);
    var ready = false;
    defer if (!ready) rl.UnloadMesh(mesh_out);
    mesh_out.vboId = @ptrCast(@alignCast(rl.MemAlloc(buffer_slots * @sizeOf(c_uint)) orelse return null));
    @memset(mesh_out.vboId[0..buffer_slots], 0);
    mesh_out.indices = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf(u16)) orelse return null));
    mesh_out.indices[0] = 0;
    mesh_out.vertexCount = source.vertexCount;
    mesh_out.triangleCount = @intCast(indices.len / 3);
    mesh_out.vaoId = rlgl.rlLoadVertexArray();
    if (mesh_out.vaoId == 0 or !rlgl.rlEnableVertexArray(mesh_out.vaoId)) return null;
    defer {
        rlgl.rlDisableVertexArray();
        rlgl.rlDisableVertexBuffer();
    }

    for ([_]c_int{ pos, normal }) |location| {
        rlgl.rlEnableVertexBuffer(source.vboId[@intCast(location)]);
        rlgl.rlSetVertexAttribute(@intCast(location), 3, rlgl.RL_FLOAT, false, 0, 0);
        rlgl.rlEnableVertexAttribute(@intCast(location));
    }
    mesh_out.vboId[elements] = rlgl.rlLoadVertexBufferElement(indices.ptr, @intCast(indices.len * @sizeOf(u16)), false);
    if (mesh_out.vboId[elements] == 0) return null;
    ready = true;
    return mesh_out;
}

const Group = struct {
    flat: bool,
    texture: c_uint,
    color: u32,
    mask: u64,
    material: c_int,
};

fn groupOf(model: rl.Model, i: usize, masks: *const Masks, slot: usize, can_flat: bool) ?Group {
    const m = model.meshes[i];
    const j: usize = @intCast(model.meshMaterial[i]);
    const mat = model.materials[j];
    const c = mat.maps[0].color;
    const tex = mat.maps[0].texture.id;

    if (m.vertices == null or m.normals == null or m.boneIndices != null or m.animVertices != null) return null;

    const color = @as(u32, c.r) | @as(u32, c.g) << 8 | @as(u32, c.b) << 16 | @as(u32, c.a) << 24;
    const mask: u64 = if (j < masks.flat.len and masks.flat[j]) (@as(u64, 1) << 40) | (@as(u64, masks.value[j][0]) | @as(u64, masks.value[j][1]) << 8 | @as(u64, masks.value[j][2]) << 16 | @as(u64, masks.value[j][3]) << 24) else j;
    const plain = tex == 0 or tex == rlgl.rlGetTextureIdDefault();

    if (can_flat and plain and c.a >= 250 and slot < masks.flat.len and j < masks.flat.len and masks.flat[j]) return .{ .flat = true, .texture = 0, .color = 0, .mask = 0, .material = @intCast(slot) };

    return .{ .flat = false, .texture = tex, .color = color, .mask = mask, .material = @intCast(j) };
}

fn sameGroup(a: Group, b: Group) bool {
    return a.flat == b.flat and a.texture == b.texture and a.color == b.color and a.mask == b.mask;
}

fn mergeMaterials(model: rl.Model, masks: *const Masks, slot: usize, can_flat: bool, flat_used: *bool) rl.Model {
    const n: usize = @intCast(model.meshCount);

    if (n < 2 or n > 256 or model.materialCount <= 2) return model;

    var groups: [256]?Group = @splat(null);
    var taken: [256]bool = @splat(false);
    var any = false;

    for (0..n) |i| groups[i] = groupOf(model, i, masks, slot, can_flat);

    for (0..n) |i| {
        const g = groups[i] orelse continue;

        for (i + 1..n) |k| {
            if (groups[k]) |o| {
                if (sameGroup(g, o)) any = true;
            }
        }
    }

    if (!any) return model;

    var meshes: [256]rl.Mesh = undefined;
    var owners: [256]c_int = undefined;
    var out_n: usize = 0;
    var flat_here = false;

    for (0..n) |i| {
        if (taken[i]) continue;

        const g = groups[i] orelse {
            meshes[out_n] = model.meshes[i];
            owners[out_n] = model.meshMaterial[i];
            out_n += 1;
            taken[i] = true;

            continue;
        };
        var members: [256]usize = undefined;
        var count: usize = 0;

        for (i..n) |k| {
            if (taken[k]) continue;

            const o = groups[k] orelse continue;

            if (!sameGroup(g, o)) continue;

            members[count] = k;
            count += 1;
            taken[k] = true;
        }

        if (count == 1 and !g.flat) {
            meshes[out_n] = model.meshes[i];
            owners[out_n] = model.meshMaterial[i];
            out_n += 1;

            continue;
        }

        if (g.flat) flat_here = true;

        var start: usize = 0;

        while (start < count) {
            var verts: usize = 0;
            var end = start;

            while (end < count) : (end += 1) {
                const vc: usize = @intCast(model.meshes[members[end]].vertexCount);

                if (end > start and verts + vc > 65535) break;

                verts += vc;
            }

            meshes[out_n] = joined(model, members[start..end], g.flat, slot);
            owners[out_n] = if (g.flat) g.material else model.meshMaterial[i];
            out_n += 1;
            start = end;
        }

        for (members[0..count]) |k| rl.UnloadMesh(model.meshes[k]);
    }

    var result = model;
    const mesh_list: [*]rl.Mesh = @ptrCast(@alignCast(rl.MemAlloc(@intCast(out_n * @sizeOf(rl.Mesh)))));
    const owner_list: [*]c_int = @ptrCast(@alignCast(rl.MemAlloc(@intCast(out_n * @sizeOf(c_int)))));

    @memcpy(mesh_list[0..out_n], meshes[0..out_n]);
    @memcpy(owner_list[0..out_n], owners[0..out_n]);
    rl.MemFree(model.meshes);
    rl.MemFree(model.meshMaterial);
    result.meshes = mesh_list;
    result.meshMaterial = owner_list;
    result.meshCount = @intCast(out_n);

    if (flat_here) {
        const old: usize = @intCast(model.materialCount);
        const total = @max(old, slot + 1);
        const list: [*]rl.Material = @ptrCast(@alignCast(rl.MemAlloc(@intCast(total * @sizeOf(rl.Material)))));

        @memcpy(list[0..old], model.materials[0..old]);

        for (old..total) |k| {
            list[k] = rl.LoadMaterialDefault();
            list[k].maps[0].texture = blank();
            list[k].maps[0].color = .{ .r = 255, .g = 255, .b = 255, .a = 255 };
        }

        rl.MemFree(model.materials);
        result.materials = list;
        result.materialCount = @intCast(total);
        flat_used.* = true;
    }

    return result;
}

const material_maps = 12;

const Piece = struct {
    mesh: rl.Mesh,
    owner: usize,
    flip: bool,
    offset: Vec3,
};

fn sameLook(a: rl.Material, b: rl.Material) bool {
    const x = a.maps[0];
    const y = b.maps[0];

    return x.texture.id == y.texture.id and std.meta.eql(x.color, y.color);
}

fn distantCopy(far: rl.Model, front: rl.Model, rear: rl.Model, h: Hero) ?rl.Model {
    var pieces: [192]Piece = undefined;
    var n: usize = 0;
    var looks: [64]?rl.Material = @splat(null);
    const s = h.scale;

    for (0..@intCast(far.meshCount)) |i| {
        if (n == pieces.len) return null;

        pieces[n] = .{ .mesh = far.meshes[i], .owner = @intCast(far.meshMaterial[i]), .flip = false, .offset = .{} };
        n += 1;
    }

    for ([_]rl.Model{ front, rear }, [_]Vec3{ h.front, h.rear }) |wheel, base| {
        for ([_]f32{ 1, -1 }) |side| {
            for (0..@intCast(wheel.meshCount)) |i| {
                if (n == pieces.len) return null;

                pieces[n] = .{ .mesh = wheel.meshes[i], .owner = @intCast(wheel.meshMaterial[i]), .flip = side < 0, .offset = vec(base.x * side / s, base.y / s, base.z / s) };
                n += 1;
            }
        }
    }

    for ([_]rl.Model{ far, front, rear }) |model| {
        for (0..@intCast(model.meshCount)) |i| {
            const owner: usize = @intCast(model.meshMaterial[i]);
            const material = model.materials[owner];

            if (owner >= looks.len) return null;

            if (looks[owner]) |seen| {
                if (!sameLook(seen, material)) return null;
            } else {
                looks[owner] = material;
            }
        }
    }

    for (pieces[0..n]) |p| {
        if (p.mesh.vertices == null or p.mesh.normals == null or p.mesh.boneIndices != null) return null;
    }

    var meshes: [64]rl.Mesh = undefined;
    var owners: [64]c_int = undefined;
    var out_n: usize = 0;
    var taken: [192]bool = @splat(false);

    for (0..n) |i| {
        if (taken[i]) continue;

        if (out_n == meshes.len) return null;

        var members: [192]usize = undefined;
        var count: usize = 0;
        var verts: usize = 0;

        for (i..n) |k| {
            if (taken[k] or pieces[k].owner != pieces[i].owner) continue;

            const vc: usize = @intCast(pieces[k].mesh.vertexCount);

            if (count > 0 and verts + vc > 65535) continue;

            members[count] = k;
            count += 1;
            verts += vc;
            taken[k] = true;
        }

        meshes[out_n] = placed(pieces[0..n], members[0..count]);
        owners[out_n] = @intCast(pieces[i].owner);
        out_n += 1;
    }

    var mat_n: usize = 0;

    for (looks, 0..) |l, k| {
        if (l != null) mat_n = k + 1;
    }

    var result = far;

    result.meshCount = @intCast(out_n);
    result.materialCount = @intCast(mat_n);
    result.meshes = @ptrCast(@alignCast(rl.MemAlloc(@intCast(out_n * @sizeOf(rl.Mesh)))));
    result.materials = @ptrCast(@alignCast(rl.MemAlloc(@intCast(mat_n * @sizeOf(rl.Material)))));
    result.meshMaterial = @ptrCast(@alignCast(rl.MemAlloc(@intCast(out_n * @sizeOf(c_int)))));

    for (0..mat_n) |k| {
        var material = looks[k] orelse far.materials[0];
        const maps: [*]rl.MaterialMap = @ptrCast(@alignCast(rl.MemAlloc(@intCast(material_maps * @sizeOf(rl.MaterialMap)))));

        @memcpy(maps[0..material_maps], material.maps[0..material_maps]);
        material.maps = maps;
        result.materials[k] = material;
    }

    for (0..out_n) |k| {
        result.meshes[k] = meshes[k];
        result.meshMaterial[k] = owners[k];
    }

    rl.TraceLog(rl.LOG_INFO, "Distant vehicle %s: %d draws from %d", h.dir.ptr, @as(c_int, @intCast(out_n)), @as(c_int, @intCast(n)));

    return result;
}

fn placed(pieces: []const Piece, members: []const usize) rl.Mesh {
    var verts: usize = 0;
    var tris: usize = 0;
    var tangents = true;
    var colors = false;

    for (members) |k| {
        const m = pieces[k].mesh;

        verts += @intCast(m.vertexCount);
        tris += @intCast(m.triangleCount);
        if (m.tangents == null) tangents = false;
        if (m.colors != null) colors = true;
    }

    var out: rl.Mesh = std.mem.zeroes(rl.Mesh);

    out.vertexCount = @intCast(verts);
    out.triangleCount = @intCast(tris);
    out.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 2 * 4))));
    if (tangents) out.tangents = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 4 * 4))));
    if (colors) out.colors = @ptrCast(rl.MemAlloc(@intCast(verts * 4)));
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(@max(1, tris * 3) * @sizeOf(c_ushort)))));

    var vbase: usize = 0;
    var ibase: usize = 0;

    for (members) |k| {
        const p = pieces[k];
        const m = p.mesh;
        const vc: usize = @intCast(m.vertexCount);
        const tc: usize = @intCast(m.triangleCount);
        const sign: f32 = if (p.flip) -1 else 1;

        for (0..vc) |v| {
            const dst = vbase + v;

            out.vertices[dst * 3] = m.vertices[v * 3] * sign + p.offset.x;
            out.vertices[dst * 3 + 1] = m.vertices[v * 3 + 1] + p.offset.y;
            out.vertices[dst * 3 + 2] = m.vertices[v * 3 + 2] * sign + p.offset.z;
            out.normals[dst * 3] = m.normals[v * 3] * sign;
            out.normals[dst * 3 + 1] = m.normals[v * 3 + 1];
            out.normals[dst * 3 + 2] = m.normals[v * 3 + 2] * sign;
            out.texcoords[dst * 2] = if (m.texcoords != null) m.texcoords[v * 2] else 0;
            out.texcoords[dst * 2 + 1] = if (m.texcoords != null) m.texcoords[v * 2 + 1] else 0;

            if (tangents) {
                out.tangents[dst * 4] = m.tangents[v * 4] * sign;
                out.tangents[dst * 4 + 1] = m.tangents[v * 4 + 1];
                out.tangents[dst * 4 + 2] = m.tangents[v * 4 + 2] * sign;
                out.tangents[dst * 4 + 3] = m.tangents[v * 4 + 3];
            }

            if (colors) {
                const src: [4]u8 = if (m.colors != null) .{ m.colors[v * 4], m.colors[v * 4 + 1], m.colors[v * 4 + 2], m.colors[v * 4 + 3] } else .{ 255, 255, 255, 255 };

                @memcpy(out.colors[dst * 4 .. dst * 4 + 4], &src);
            }
        }

        for (0..tc * 3) |q| {
            const idx: usize = if (m.indices != null) m.indices[q] else q;

            out.indices[ibase + q] = @intCast(vbase + idx);
        }

        vbase += vc;
        ibase += tc * 3;
    }

    rl.UploadMesh(&out, false);

    return out;
}

fn joined(model: rl.Model, members: []const usize, flat: bool, slot: usize) rl.Mesh {
    var verts: usize = 0;
    var tris: usize = 0;

    for (members) |k| {
        verts += @intCast(model.meshes[k].vertexCount);
        tris += @intCast(model.meshes[k].triangleCount);
    }

    var out: rl.Mesh = std.mem.zeroes(rl.Mesh);

    out.vertexCount = @intCast(verts);
    out.triangleCount = @intCast(tris);
    out.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 3 * 4))));
    out.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(verts * 2 * 4))));
    out.colors = @ptrCast(rl.MemAlloc(@intCast(verts * 4)));
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(@max(1, tris * 3) * @sizeOf(c_ushort)))));

    const width: f32 = @floatFromInt(slot);
    var vbase: usize = 0;
    var ibase: usize = 0;

    for (members) |k| {
        const m = model.meshes[k];
        const j: usize = @intCast(model.meshMaterial[k]);
        const c = model.materials[j].maps[0].color;
        const vc: usize = @intCast(m.vertexCount);
        const tc: usize = @intCast(m.triangleCount);
        const u = (@as(f32, @floatFromInt(j)) + 0.5) / width;

        @memcpy(out.vertices[vbase * 3 .. (vbase + vc) * 3], m.vertices[0 .. vc * 3]);
        @memcpy(out.normals[vbase * 3 .. (vbase + vc) * 3], m.normals[0 .. vc * 3]);

        for (0..vc) |v| {
            const dst = vbase + v;
            const src: [4]u8 = if (m.colors != null) .{ m.colors[v * 4], m.colors[v * 4 + 1], m.colors[v * 4 + 2], m.colors[v * 4 + 3] } else .{ 255, 255, 255, 255 };

            if (flat) {
                out.texcoords[dst * 2] = u;
                out.texcoords[dst * 2 + 1] = 0.5;
                out.colors[dst * 4] = @intCast(@as(u32, src[0]) * c.r / 255);
                out.colors[dst * 4 + 1] = @intCast(@as(u32, src[1]) * c.g / 255);
                out.colors[dst * 4 + 2] = @intCast(@as(u32, src[2]) * c.b / 255);
                out.colors[dst * 4 + 3] = src[3];
            } else {
                out.texcoords[dst * 2] = if (m.texcoords != null) m.texcoords[v * 2] else 0;
                out.texcoords[dst * 2 + 1] = if (m.texcoords != null) m.texcoords[v * 2 + 1] else 0;
                @memcpy(out.colors[dst * 4 .. dst * 4 + 4], &src);
            }
        }

        for (0..tc * 3) |q| {
            const idx: usize = if (m.indices != null) m.indices[q] else q;

            out.indices[ibase + q] = @intCast(vbase + idx);
        }

        vbase += vc;
        ibase += tc * 3;
    }

    rl.UploadMesh(&out, false);

    return out;
}

fn stripWheels(model: rl.Model, h: Hero) void {
    const s = vehicle.specs[h.kind];
    const bike = s.class == .bike;
    const radius = s.wheel * 1.06 / h.scale;
    const half: f32 = (if (bike) @as(f32, 0.11) else 0.2) / h.scale;
    var centres: [4]Vec3 = undefined;
    var n: usize = 0;

    for ([_]Vec3{ h.front, h.rear }) |w| {
        for ([_]f32{ 1, -1 }) |side| {
            if (bike and side < 0) continue;

            centres[n] = vec(w.x * side, w.y, w.z).scale(1 / h.scale);
            n += 1;
        }
    }

    for (model.meshes[0..@intCast(model.meshCount)]) |*m| {
        if (m.vertices == null or m.vertexCount <= 0 or m.triangleCount <= 0) continue;

        const count: usize = @intCast(m.vertexCount);
        const verts = m.vertices[0 .. count * 3];
        const tris: usize = if (m.indices != null) @intCast(m.triangleCount) else @min(count / 3, @as(usize, @intCast(m.triangleCount)));
        var changed = false;

        for (0..tris) |t| {
            var corner: [3]usize = undefined;

            for (&corner, 0..) |*c, k| c.* = if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;

            if (@max(corner[0], corner[1], corner[2]) >= count) {
                m.indices[t * 3 ..][0..3].* = @splat(0);
                continue;
            }

            var inside = false;

            for (centres[0..n]) |c| {
                var all = true;

                for (corner) |v| {
                    const dx = verts[v * 3] - c.x;
                    const dy = verts[v * 3 + 1] - c.y;
                    const dz = verts[v * 3 + 2] - c.z;

                    if (@abs(dx) > half or dy * dy + dz * dz > radius * radius) all = false;
                }

                if (all) inside = true;
            }

            if (!inside) continue;

            if (m.indices != null) {
                m.indices[t * 3 + 1] = m.indices[t * 3];
                m.indices[t * 3 + 2] = m.indices[t * 3];
            } else {
                changed = true;
                for (1..3) |k| {
                    for (0..3) |a| verts[(t * 3 + k) * 3 + a] = verts[t * 9 + a];
                }
            }
        }

        if (changed and m.vboId != null) rl.UpdateMeshBuffer(m.*, 0, m.vertices, @intCast(verts.len * @sizeOf(f32)), 0);
    }
}

fn compactWheelLod(model: rl.Model) usize {
    var removed: usize = 0;

    // Raylib and mergeFlat own these index allocations. dropCpu only frees
    // vertex attributes and leaves the CPU index list available here.
    for (model.meshes[0..@intCast(model.meshCount)]) |*part| {
        if (part.indices == null or part.triangleCount <= 0) continue;

        const old: usize = @intCast(part.triangleCount);
        const count: usize = @intCast(@max(0, part.vertexCount));
        var next: usize = 0;

        for (0..old) |t| {
            const src = part.indices[t * 3 ..][0..3].*;
            const a, const b, const c = src;
            if (a == b or a == c or b == c or @max(a, b, c) >= count) continue;

            part.indices[next * 3 ..][0..3].* = src;
            next += 1;
        }

        if (next == old) continue;
        removed += old - next;
        // Keep the index buffer bound at zero faces so an empty indexed mesh
        // cannot fall back to a draw over its full vertex array.
        part.triangleCount = @intCast(next);
        if (next != 0 and part.vboId != null) {
            rl.UpdateMeshBuffer(part.*, rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES, part.indices, @intCast(next * 3 * @sizeOf(c_ushort)), 0);
        }
    }

    return removed;
}

pub fn rotate(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn rotateBasis(b: Basis, axis: Vec3, angle: f32) Basis {
    return .{ .x = rotate(b.x, axis, angle), .y = rotate(b.y, axis, angle), .z = rotate(b.z, axis, angle) };
}

const sway_pitch: f32 = 0.06;
const sway_roll: f32 = 0.04;

pub fn bodyBasis(v: vehicle.Vehicle) Basis {
    if (!v.twoWheeled() and !v.remote) {
        var shell = earthBasis(v);
        const most: [2]f32 = if (shared.longtravel.of(v.kind)) |long| long.limit else .{ sway_pitch, sway_roll };

        shell = rotateBasis(shell, shell.x, -std.math.clamp(v.pitch - v.ground_pitch, -most[0], most[0]));

        return rotateBasis(shell, shell.z, std.math.clamp(v.bank() - v.ground_roll, -most[1], most[1]));
    }

    var b = Basis.yawed(v.yaw);

    b = rotateBasis(b, b.x, -(v.pitch + v.wheelie));
    b = rotateBasis(b, b.z, pose_lean orelse v.bank());

    return b;
}

fn earthBasis(v: vehicle.Vehicle) Basis {
    var b = Basis.yawed(v.yaw);

    b = rotateBasis(b, b.x, -v.ground_pitch);

    return rotateBasis(b, b.z, v.ground_roll);
}

fn asphaltLift(x: f32, z: f32) f32 {
    // Both circuits draw the asphalt above the collision surface. The road
    // distance field normalizes each circuit's edge to terrain.road_half.
    if (terrain.current != .forest_race and terrain.current != .desert_race and terrain.current != .neon_race) return 0;

    const shoulder = terrain.roadDistance(x, z);
    return models.race_asphalt_lift * (1 - terrain.smooth(terrain.road_half, terrain.road_half + 1.55, shoulder));
}

pub fn roadLift(v: vehicle.Vehicle, base: Vec3) f32 {
    if (!v.racing) return 0;
    const lift = asphaltLift(base.x, base.z);
    if (lift == 0) return 0;

    const above = base.y - terrain.height(base.x, base.z);
    return lift * (1 - terrain.smooth(0.07, 0.33, above));
}

fn groundBasis(v: vehicle.Vehicle) Basis {
    const b = Basis.yawed(v.yaw);

    return rotateBasis(b, b.x, -v.pitch);
}

var tyre_mesh: ?rl.Mesh = null;

fn tyre() rl.Mesh {
    if (tyre_mesh) |m| return m;

    const profile = [_][2]f32{ .{ -1, 0.7 }, .{ -1, 0.88 }, .{ -0.88, 0.975 }, .{ -0.55, 1.0 }, .{ 0.55, 1.0 }, .{ 0.88, 0.975 }, .{ 1, 0.88 }, .{ 1, 0.7 } };
    var normals: [profile.len][2]f32 = undefined;
    const segs = tyre_segments;
    var b: mesh.Builder = .{};

    for (profile, 0..) |_, k| {
        var nx: f32 = 0;
        var nr: f32 = 0;

        if (k > 0) {
            nx += profile[k][1] - profile[k - 1][1];
            nr += -(profile[k][0] - profile[k - 1][0]);
        }

        if (k + 1 < profile.len) {
            nx += profile[k + 1][1] - profile[k][1];
            nr += -(profile[k + 1][0] - profile[k][0]);
        }

        const l = @max(1e-5, @sqrt(nx * nx + nr * nr));

        normals[k] = .{ -nx / l, -nr / l };
    }

    b.style = .{ .color = .{ 30, 30, 33 } };

    for (0..segs) |i| {
        const a0 = @as(f32, @floatFromInt(i)) / segs * std.math.tau;
        const a1 = @as(f32, @floatFromInt(i + 1)) / segs * std.math.tau;

        for (0..profile.len - 1) |k| {
            const pt = struct {
                fn f(q: [2]f32, ang: f32) Vec3 {
                    return vec(q[0], @cos(ang) * q[1], @sin(ang) * q[1]);
                }

                fn n(q: [2]f32, ang: f32) Vec3 {
                    return vec(q[0], @cos(ang) * q[1], @sin(ang) * q[1]);
                }
            };
            const p00 = pt.f(profile[k], a0);
            const p01 = pt.f(profile[k + 1], a0);
            const p10 = pt.f(profile[k], a1);
            const p11 = pt.f(profile[k + 1], a1);
            const n00 = pt.n(normals[k], a0);
            const n01 = pt.n(normals[k + 1], a0);
            const n10 = pt.n(normals[k], a1);
            const n11 = pt.n(normals[k + 1], a1);
            const out = n00.add(n11);

            b.tri(p00, p01, p11, n00, n01, n11, out);
            b.tri(p00, p11, p10, n00, n11, n10, out);
        }
    }

    tyre_mesh = b.finish();

    return tyre_mesh.?;
}

fn tyreAt(r: *gfx.Renderer, spot: Vec3, basis: Basis, radius: f32) void {
    const half = radius * 0.46;
    const m: rl.Matrix = .{
        .m0 = basis.x.x * half,
        .m1 = basis.x.y * half,
        .m2 = basis.x.z * half,
        .m4 = basis.y.x * radius,
        .m5 = basis.y.y * radius,
        .m6 = basis.y.z * radius,
        .m8 = basis.z.x * radius,
        .m9 = basis.z.y * radius,
        .m10 = basis.z.z * radius,
        .m12 = spot.x,
        .m13 = spot.y,
        .m14 = spot.z,
        .m15 = 1,
    };

    r.setSurface(.{ .roughness = 0.92, .metallic = 0 });
    r.draw(tyre(), m, true);
}

fn at(pos: Vec3, basis: Basis, local: Vec3) Vec3 {
    return pos.add(basis.x.scale(local.x)).add(basis.y.scale(local.y)).add(basis.z.scale(local.z));
}

fn aboveTerrain(spot: Vec3, axle_y: f32, radius: f32, lift: f32) Vec3 {
    // The profile rounds over at the shoulder, so only the central tread has full radius.
    const reach = radius * (@sqrt(@max(0, 1 - axle_y * axle_y)) + @abs(axle_y) * 0.25);
    const floor = terrain.height(spot.x, spot.z) + lift;
    return .{ .x = spot.x, .y = spot.y + std.math.clamp(floor + reach - spot.y, 0, 0.16), .z = spot.z };
}

pub fn draw(r: *gfx.Renderer, art: *const Art, raw: vehicle.Vehicle, alpha: f32) void {
    drawOccupied(r, art, raw, alpha, .{});
}

// Stock race cars are opaque except for the separate glass meshes.
// Keep those meshes until the road and scenery behind them have depth.
const Pane = struct {
    kind: usize,
    model: rl.Model,
    pose: rl.Matrix,
    opening: Opening,
    distant: bool,
    racing: bool,
    brake: f32,
};
pub const Panes = struct {
    list: [vehicle.count]Pane = undefined,
    count: usize = 0,

    pub fn draw(panes: *const Panes, r: *gfx.Renderer, art: *const Art) void {
        for (0..panes.count) |i| {
            const pane = panes.list[panes.count - 1 - i];
            const ha = if (art.models[pane.kind]) |*model| model else continue;
            gfx.race_vehicle = pane.racing;
            gfx.race_car_distant = pane.distant;
            gfx.car_look = finishes[pane.kind];
            gfx.car_lamps = if (pane.racing) 0 else 1;
            gfx.car_brake = if (pane.racing) 0 else pane.brake;
            gfx.car_flake = flakes[pane.kind];
            gfx.car_classic = pane.kind == classic_kind;
            ha.windows.draw(r, pane.model, pane.pose, pane.opening);
        }
        gfx.race_vehicle = false;
        gfx.race_car_distant = false;
        gfx.car_classic = false;
    }
};

pub fn drawOccupied(r: *gfx.Renderer, art: *const Art, raw: vehicle.Vehicle, alpha: f32, opening: Opening) void {
    drawBody(r, art, raw, alpha, opening, null);
}

pub const Shell = struct { pos: Vec3, basis: Basis };

fn sprungShell(v: vehicle.Vehicle, alpha: f32, origin: Vec3, frame: Basis, axle: Basis) Shell {
    const height = heroes[v.kind].front.y;
    var shell = Shell{ .pos = origin.add(axle.y.scale(height)).sub(frame.y.scale(height)), .basis = frame };
    nitro.pose(v, alpha, &shell.pos, &shell.basis);
    sagged(v, &shell.pos, &shell.basis);
    return shell;
}

pub fn drawBody(r: *gfx.Renderer, art: *const Art, raw: vehicle.Vehicle, alpha: f32, opening: Opening, panes: ?*Panes) void {
    const v = raw.eased(alpha);

    if (v.rush.wrecked() and !v.smash.on()) return;

    const ha = if (art.models[v.kind]) |*model| model else return;
    const h = heroes[v.kind];
    var basis = bodyBasis(v);

    gfx.race_vehicle = v.racing;
    defer gfx.race_vehicle = false;

    gfx.car_look = finishes[v.kind];
    gfx.car_lamps = 1;
    gfx.car_brake = if (r.phase == .main) braking(raw) else 0;
    gfx.car_flake = flakes[v.kind];
    gfx.car_classic = v.kind == classic_kind;
    defer gfx.car_classic = false;

    if (v.smash.on() and !v.twoWheeled()) return smashed(r, ha, h, raw, alpha);

    const age = vehicle.wreck_time - v.wreck;

    if (!v.alive()) {
        if (age > 10 or v.wreck > vehicle.wreck_time) return;

        // Visual impulse only. Keep the wreck and damage origin fixed in
        // the simulation. The rebound follows the slope of the chassis.
        const sink = @max(0, age - 8) * 0.6;
        var lift: f32 = 0;
        if (age < 1.32 and !v.twoWheeled()) {
            const rebound = age > 0.98;
            const t = if (rebound) (age - 0.98) / 0.34 else age / 0.98;
            const arc = 4 * t * (1 - t);
            const hand: f32 = if (@mod(v.pos.x + v.pos.z, 2) < 1) 1 else -1;
            lift = arc * (if (rebound) @as(f32, 0.14) else 1.15);
            basis = rotateBasis(basis, basis.x, lift * (0.26 - 0.4 * t));
            basis = rotateBasis(basis, basis.z, hand * lift * (if (rebound) @as(f32, -0.4) else 0.3));
        }

        const wreck_body = if (assets.mobile) ha.bodyAt((ha.mobile_lods[1] orelse return).body) orelse return else ha.mid orelse ha.body;
        const shell = v.pos.add(basis.y.scale(-h.ground)).add(.{ .y = lift - sink });

        if (!wreckparts.drawWreck(r, v.kind, draw_slot, mesh.transform(shell, basis, h.scale))) charred(r, wreck_body, mesh.transform(shell, basis, h.scale), 24);

        for (0..if (v.twoWheeled()) 2 else 4) |k| {
            if (wreckparts.wheelLost(draw_slot, k)) continue;

            const front = if (v.twoWheeled()) k == 0 else k < 2;
            const axle = if (front) h.front else h.rear;
            const side: f32 = if (v.twoWheeled()) 0 else if (k % 2 == 0) 1 else -1;

            if (wheelOf(art, v.kind, !front)) |w| charred(r, w, mesh.transform(at(shell, basis, vec(axle.x * side, axle.y, axle.z)), if (side < 0) rotateBasis(basis, basis.y, std.math.pi) else basis, h.scale), 40);
        }

        return;
    }

    if (v.twoWheeled()) return drawBike(r, ha, h, v, alpha);

    const body_at = v.prev.lerp(v.pos, alpha);
    const road_lift = roadLift(v, body_at);
    const pos = body_at.add(basis.y.scale(-h.ground)).add(.{ .y = road_lift });
    const far2 = pos.sub(eye).dot(pos.sub(eye));

    const shadow = r.phase == .shadow;
    const px = gfx.pixelSize(pos, v.spec().length);
    const small_rival = assets.mobile and v.racing and draw_slot != shared.race.player_slot;
    gfx.race_car_distant = small_rival and px < 90;
    defer gfx.race_car_distant = false;
    const chased = !assets.mobile and v.racing and draw_slot != shared.race.player_slot;
    const full_px = if (small_rival) car_full_px * 1.35 else if (chased) @max(car_full_px, rival_full_px) else car_full_px;
    const mid_px = if (small_rival) car_mid_px * 1.35 else if (chased and strain.modest) car_mid_px * 1.8 else car_mid_px;
    const wanted: u8 = if (shadow) (if (!assets.mobile and far2 < shadow_mid * shadow_mid) 1 else 2) else if (forcedLod()) |f| @min(f, 2) else if (@import("killcam.zig").starring(v.pos)) 0 else capped(sizeLevel(&car_level[draw_slot % car_level.len], px, full_px, mid_px));
    const deployed = art.marine != null and @max(v.marine.hull, v.marine.front, v.marine.rear) > 0;
    const choice = (if (deployed) ha.marine_lods[wanted] else null) orelse ha.lodAt(wanted) orelse return;
    const level = choice.body;
    const lean = chased and strain.modest and !shadow;
    const tiny = (shadow and level == 2) or (if (forcedLod()) |f| f == 3 else px < if (lean) 14 else car_far_px);
    const leveled = switch (level) {
        0 => ha.body,
        1 => ha.mid orelse ha.body,
        else => (if (!deployed and (tiny or (assets.mobile and !shadow)) and (!assets.mobile or ha.mobile_distant)) ha.distant else null) orelse ha.far orelse ha.mid orelse ha.body,
    };
    const wheels = if (lean and level > 0 and choice.wheels == .full and ha.wheel_far != null and px < 260) .far else choice.wheels;
    const body = if (assets.mobile and !shadow and small_rival and ha.mobile_distant and level < 2 and px < wholePx()) ha.distant orelse leveled else leveled;
    const whole = ha.distant != null and body.meshes == ha.distant.?.meshes;

    if (!shadow and !deployed and far2 < soft_reach * soft_reach) contactShadow(pos.add(basis.y.scale(h.ground)), nitro.spun(v, alpha), h);

    var axle_pos = pos;
    var axle_basis = if (v.remote) basis else earthBasis(v);

    const sprung = sprungShell(v, alpha, pos, basis, axle_basis);

    const squash = v.rush.squash_prev + (v.rush.squash - v.rush.squash_prev) * alpha;

    if (@abs(squash) > 0.002) axle_pos = axle_pos.sub(axle_basis.y.scale(squash));

    nitro.pose(v, alpha, &axle_pos, &axle_basis);
    const shell = sprung.pos;
    const tilt = sprung.basis;

    if (shadow and body_only) {
        if (ha.shade) |shape| {
            rlgl.rlDisableBackfaceCulling();
            drawPart(r, shape, mesh.transform(shell, tilt, h.scale), &ha.shine);
            rlgl.rlEnableBackfaceCulling();

            return r.setSurface(.{ .roughness = 0.5 });
        }
    }

    gfx.car_close = !shadow and px > 160;
    drawSkin(r, v, if (shadow) ha.shadowBody(body) else body, mesh.transform(shell, tilt, h.scale), &ha.shine);
    gfx.car_close = false;

    if (r.phase == .main and v.occupied) {
        lampGlow(r, ha, shell, tilt, h.scale);
        frontGlow(r, v, shell.add(tilt.y.scale(h.ground)), tilt);
    }

    if (ha.glass) |g| {
        if (!shadow and far2 < 14 * 14) {
            const pose = mesh.transform(shell, tilt, h.scale);
            if (panes) |pending| {
                pending.list[pending.count] = .{ .kind = v.kind, .model = g, .pose = pose, .opening = opening, .distant = gfx.race_car_distant, .racing = v.racing, .brake = gfx.car_brake };
                pending.count += 1;
            } else ha.windows.draw(r, g, pose, opening);
        }
    }

    if (whole or body_only) return r.setSurface(.{ .roughness = 0.5 });

    var mechanism: keel.Mechanism = .{ .slim = choice.slim };
    const close = !shadow and far2 < (if (assets.mobile) 22 * 22 else 38 * 38);
    if (ha.wheel) |w| {
        const follow_ground = v.grounded and far2 < soft_reach * soft_reach;
        var front: [2]rl.Matrix = undefined;
        var rear: [4]rl.Matrix = undefined;
        var n_rear: usize = 0;
        var stance: ?buggy.Stance = null;

        if (ha.rig != null and !shadow and level < 2) {
            var ground: [4]Vec3 = undefined;

            for (&ground, 0..) |*g, n| {
                const base = if (n < 2) h.front else h.rear;
                const axle_at = at(axle_pos, axle_basis, vec(if (n % 2 == 0) base.x else -base.x, base.y, base.z));

                g.* = if (follow_ground) onTerrain(v, axle_at, axle_basis.x.y, base.y, road_lift) else axle_at;
            }

            stance = buggy.stand(draw_slot, v, shell, tilt, axle_basis, ground, r.phase == .main);
            stance.?.sleeve_only = choice.slim;
        }

        const steering = (pose_steer orelse v.steer) * (1 - shared.terrain.smooth(0, 0.12, v.marine.front));
        for ([_]Vec3{ h.front, h.rear }, 0..) |base, axle| {
            const fold = if (axle == 0) v.marine.front else v.marine.rear;
            const radius = if (wheels == .tyre) base.y else @max(base.y, h.tread[axle]);

            for ([_]f32{ 1, -1 }, 0..) |side, k| {
                const upright = if (stance) |s| s.frame[axle * 2 + k] else axle_basis;
                var fixed = upright;

                if (side < 0) fixed = rotateBasis(fixed, upright.y, std.math.pi);

                if (axle == 0) fixed = rotateBasis(fixed, upright.y, -steering);

                const axle_at = at(axle_pos, axle_basis, vec(base.x * side, base.y, base.z));
                var spot = if (stance) |s| s.centre[axle * 2 + k] else if (follow_ground) aboveTerrain(axle_at, fixed.x.y, radius, road_lift) else axle_at;
                if (deployed and fold > 0) {
                    const half = ha.half_tread[axle];
                    const folded = keel.fold(shell, tilt, .{ .centre = spot, .basis = fixed }, base, side, half, fold);
                    spot = folded.centre;
                    fixed = folded.basis;
                    if (close) mechanism.hub(shell, tilt, spot, base, side, half, fold, if (stance) |s| s.centre[axle * 2 + k] else null);
                }

                if (wheels == .tyre) {
                    tyreAt(r, spot, fixed, base.y);
                    continue;
                }

                const spin = (if (axle == 1) v.spin * h.rear_spin else v.spin) + spinTest();
                const flat = softness(v, axle * 2 + @as(usize, if (side < 0) 0 else 1)) * (1 - fold);
                const sunk = spot.sub(axle_basis.y.scale(radius));
                var m = squashed(mesh.transform(spot, rotateBasis(fixed, fixed.x, spin * side), h.scale), axle_basis, sunk, flat, v);

                if (stance) |s| {
                    if (s.load[axle * 2 + k] > 0) m = pressed(m, axle_basis, sunk, s.load[axle * 2 + k] * (1 - fold));
                }

                if (axle == 0) {
                    front[k] = m;
                } else {
                    rear[n_rear] = m;
                    n_rear += 1;
                }
            }
        }

        if (wheels != .tyre) {
            const fw = if (wheels == .full and !choice.compact_front) w else ha.wheel_far.?;
            const back = if (wheels == .full) ha.rear orelse w else ha.rear_far orelse fw;
            const rear_maps = if (ha.multi) &ha.shine else if (ha.rear == null) &ha.wheel_shine else &ha.rear_shine;
            const front_maps = if (ha.multi) &ha.shine else &ha.wheel_shine;

            gfx.car_wheel = true;
            defer gfx.car_wheel = false;

            if (shine(front_maps)) |maps| {
                r.drawCarCopies(fw, &front, maps);
            } else {
                for (front) |m| drawFast(r, fw, m);
            }

            if (shine(rear_maps)) |maps| {
                r.drawCarCopies(back, rear[0..n_rear], maps);
            } else {
                for (rear[0..n_rear]) |m| drawFast(r, back, m);
            }
        }

        if (stance) |s| {
            var pen: Pen = .{ .r = r, .ha = ha };

            buggy.draw(&ha.rig.?, v.kind, draw_slot, shell, tilt, s, steering, buggy.turnOf(v), level == 0 and !assets.mobile and !deployed, &pen, &Pen.draw);
        }
    }

    if (deployed and far2 < 65 * 65) mechanism.draw(r, &art.marine.?, shell, tilt, h, v.marine.hull, close);
    r.setSurface(.{ .roughness = 0.5 });
}

fn tumbling(v: vehicle.Vehicle, alpha: f32) Basis {
    const pose = v.smash.eased(alpha).pose;

    return .{ .x = pose.x, .y = pose.y, .z = pose.z };
}

fn smashed(r: *gfx.Renderer, ha: *const HeroArt, h: Hero, v: vehicle.Vehicle, alpha: f32) void {
    const basis = tumbling(v, alpha);
    const box = vehicle.boxOf(v);
    const centre = v.smash.eased(alpha).at;
    const pos = centre.sub(basis.y.scale(box.hy + box.ride + h.ground));
    const shadow = r.phase == .shadow;
    const whole = ha.mid orelse ha.body;
    const shell = mesh.transform(pos, basis, h.scale);
    const lamps = gfx.car_lamps;

    gfx.car_lamps = 0;
    defer gfx.car_lamps = lamps;

    if (!shadow and basis.y.y > 0.8 and centre.y - terrain.height(centre.x, centre.z) < box.hy + box.ride + 0.25) contactShadow(pos.add(basis.y.scale(h.ground)), v, h);

    rlgl.rlDisableBackfaceCulling();
    drawSkin(r, v, if (shadow) ha.shadowBody(whole) else crash.body(v.kind, draw_slot) orelse whole, shell, &ha.shine);
    rlgl.rlEnableBackfaceCulling();

    if (shadow and body_only) return r.setSurface(.{ .roughness = 0.5 });

    const lost = crash.lostWheel(draw_slot);

    if (ha.wheel) |full| {
        const front = if (assets.mobile) ha.wheel_far orelse full else full;
        const rear = if (assets.mobile) ha.rear_far orelse front else ha.rear orelse full;

        gfx.car_wheel = true;
        defer gfx.car_wheel = false;

        for ([_]Vec3{ h.front, h.rear }, 0..) |base, axle| {
            for ([_]f32{ 1, -1 }, 0..) |side, k| {
                if (lost != null and lost.? == axle * 2 + k) continue;

                const bent: f32 = if (std.math.sign(v.smash.dent.z) == @as(f32, if (axle == 0) 1 else -1) and std.math.sign(v.smash.dent.x) == side) 0.42 else if (axle == 0) 0.14 else 0;
                var turned = if (side < 0) rotateBasis(basis, basis.y, std.math.pi) else basis;

                turned = rotateBasis(turned, basis.y, -bent);
                turned = rotateBasis(turned, basis.z, bent * 0.4 * side);

                const spin = v.spin * (if (axle == 1) h.rear_spin else 1) + v.smash.age * 14 * @exp(-v.smash.age * 1.2);
                const spot = at(pos, basis, vec(base.x * side, base.y, base.z));
                const maps = if (ha.multi) &ha.shine else if (axle == 0 or ha.rear == null) &ha.wheel_shine else &ha.rear_shine;

                drawPart(r, if (axle == 0) front else rear, mesh.transform(spot, rotateBasis(turned, turned.x, spin * side), h.scale), maps);
            }
        }
    }

    r.setSurface(.{ .roughness = 0.5 });
}

var bike_level: [vehicle.count]u8 = @splat(0);
var car_level: [vehicle.count]u8 = @splat(0);
pub var draw_slot: usize = 0;
const bike_full_px: f32 = 70;
const bike_mid_px: f32 = 32;
pub var car_full_px: f32 = 70;
pub var car_mid_px: f32 = 30;
const rival_full_px: f32 = 200;
pub var car_far_px: f32 = 14;
pub var pose_steer: ?f32 = null;
pub var pose_lean: ?f32 = null;
const lod_hyst: f32 = 0.12;

pub var near_cap: usize = 4;
var was_near: [vehicle.count]bool = @splat(false);
var ranked = false;

var cap_reads: u32 = 0;

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

pub fn rank(vehicles: []const vehicle.Vehicle) void {
    if (assets.mobile and cap_reads % 256 == 0) {
        var prop: [92]u8 = @splat(0);

        near_cap = if (__system_property_get("debug.df.carcap", &prop) > 0) std.fmt.parseInt(usize, std.mem.sliceTo(&prop, 0), 10) catch 4 else 4;
    }

    cap_reads +%= 1;

    var pick: [vehicle.count]usize = undefined;
    var score: [vehicle.count]f32 = undefined;
    var n: usize = 0;
    const cap = @min(near_cap, vehicle.count);

    for (vehicles, 0..) |v, i| {
        if (i >= was_near.len) break;

        if (!v.alive() or (v.rush.wrecked() and !v.smash.on()) or !gfx.sphereVisible(v.pos, 6)) continue;

        const px = gfx.pixelSize(v.pos, v.spec().length) * (if (was_near[i]) 1 + lod_hyst else 1);
        var k = n;

        if (n < cap) {
            n += 1;
        } else if (px <= score[cap - 1]) {
            continue;
        } else {
            k = cap - 1;
        }

        while (k > 0 and score[k - 1] < px) : (k -= 1) {
            score[k] = score[k - 1];
            pick[k] = pick[k - 1];
        }

        score[k] = px;
        pick[k] = i;
    }

    was_near = @splat(false);

    for (pick[0..n]) |i| was_near[i] = true;

    ranked = true;
}

fn capped(level: u8) u8 {
    if (level != 0 or !ranked or draw_slot >= was_near.len) return level;

    return if (was_near[draw_slot]) 0 else 1;
}

fn sizeLevel(last: *u8, px: f32, full_px: f32, mid_px: f32) u8 {
    const up: f32 = 1 + lod_hyst;
    const down: f32 = 1 - lod_hyst;
    const full_at = if (last.* == 0) full_px * down else full_px * up;
    const mid_at = if (last.* <= 1) mid_px * down else mid_px * up;
    const level: u8 = if (px >= full_at) 0 else if (px >= mid_at) 1 else 2;

    last.* = level;

    return level;
}

fn softness(v: vehicle.Vehicle, w: usize) f32 {
    const left = v.flat[w];

    if (left <= 0) return 0;

    const settle = std.math.clamp((vehicle.flat_time - left) / 0.14, 0, 1);

    if (left > pop_time) return settle;

    const t = 1 - left / pop_time;

    return (1 - t) * (1 - t) - @sin(t * std.math.pi) * 0.28;
}

const pop_time: f32 = 0.3;

pub fn sag(v: vehicle.Vehicle) f32 {
    var out: f32 = 0;

    for (0..v.wheelCount()) |w| out += softness(v, w);

    return out * 0.032;
}

fn sagged(v: vehicle.Vehicle, pos: *Vec3, basis: *Basis) void {
    var roll: f32 = 0;
    var pitch: f32 = 0;
    var any = false;

    for (0..v.wheelCount()) |w| {
        const k = softness(v, w);

        if (k == 0) continue;

        any = true;

        const two = v.twoWheeled();
        const front = if (two) w == 0 else w < 2;

        pitch += k * (if (front) @as(f32, 1) else -1) * (if (two) @as(f32, 0.055) else 0.027);

        if (!two) roll += k * (if (w % 2 == 0) @as(f32, 1) else -1) * 0.042;
    }

    if (!any) return;

    pos.* = pos.sub(basis.y.scale(sag(v)));
    basis.* = rotateBasis(basis.*, basis.x, pitch);
    basis.* = rotateBasis(basis.*, basis.z, -roll);
}

const Pen = struct {
    r: *gfx.Renderer,
    ha: *const HeroArt,

    fn draw(context: *anyopaque, model: rl.Model, copies: []const rl.Matrix) void {
        const p: *Pen = @ptrCast(@alignCast(context));

        if (shine(&p.ha.shine)) |maps| return p.r.drawCarCopies(model, copies, maps);

        for (copies) |m| drawFast(p.r, model, m);
    }
};

fn shed(model: rl.Model) void {
    unshare(model);
    rl.UnloadModel(model);
}

fn onTerrain(v: vehicle.Vehicle, spot: Vec3, axle_y: f32, radius: f32, lift: f32) Vec3 {
    const reach = radius * (@sqrt(@max(0, 1 - axle_y * axle_y)) + @abs(axle_y) * 0.25);
    const gap = terrain.height(spot.x, spot.z) + lift + reach - spot.y;
    const low: f32 = if (@abs(v.pos.y - terrain.height(v.pos.x, v.pos.z)) < 0.3) -0.2 else 0;

    return .{ .x = spot.x, .y = spot.y + std.math.clamp(gap, low, 0.26), .z = spot.z };
}

fn squashed(m: rl.Matrix, basis: Basis, contact: Vec3, k: f32, v: vehicle.Vehicle) rl.Matrix {
    if (k == 0) return m;

    const flap = 1 + @sin(v.spin * 1.7) * 0.22 * std.math.clamp(@abs(v.speed) / 12, 0, 1);

    return pressed(m, basis, contact, if (k > 0) k * flap else k);
}

fn pressed(m: rl.Matrix, basis: Basis, contact: Vec3, q: f32) rl.Matrix {
    const scale = [3]f32{ 1 + 0.3 * q, 1 - 0.31 * q, 1 + 0.1 * q };
    const axes = [3]Vec3{ basis.x, basis.y, basis.z };
    const apply = struct {
        fn at(p: Vec3, a: [3]Vec3, f: [3]f32) Vec3 {
            return a[0].scale(p.dot(a[0]) * f[0]).add(a[1].scale(p.dot(a[1]) * f[1])).add(a[2].scale(p.dot(a[2]) * f[2]));
        }
    }.at;
    const cx = apply(.{ .x = m.m0, .y = m.m1, .z = m.m2 }, axes, scale);
    const cy = apply(.{ .x = m.m4, .y = m.m5, .z = m.m6 }, axes, scale);
    const cz = apply(.{ .x = m.m8, .y = m.m9, .z = m.m10 }, axes, scale);
    const move = contact.add(apply((Vec3{ .x = m.m12, .y = m.m13, .z = m.m14 }).sub(contact), axes, scale));
    var out = m;

    out.m0 = cx.x;
    out.m1 = cx.y;
    out.m2 = cx.z;
    out.m4 = cy.x;
    out.m5 = cy.y;
    out.m6 = cy.z;
    out.m8 = cz.x;
    out.m9 = cz.y;
    out.m10 = cz.z;
    out.m12 = move.x;
    out.m13 = move.y;
    out.m14 = move.z;

    return out;
}

fn steerAxis(b: Basis, h: Hero) Vec3 {
    if (h.head == null) return b.y;

    return b.y.scale(@cos(h.rake)).sub(b.z.scale(@sin(h.rake)));
}

pub fn barTurn(v: vehicle.Vehicle) f32 {
    if (pose_steer) |fixed| return fixed;

    if (!v.racing or !v.twoWheeled()) return v.steer;

    const pace = std.math.clamp((@abs(v.speed) - 6) / 18, 0, 1);
    const slip = std.math.clamp(std.math.atan2(v.side, @max(@abs(v.speed), 6)), -0.6, 0.6);
    const flying = v.rush.spin != 0 and nitro.whipping(v);
    const whip: f32 = if (flying) (if (v.rush.spin > 0) @as(f32, -0.45) else 0.45) * @sin(@abs(v.rush.spin) * 0.5) else 0;

    return std.math.clamp(v.steer * (1 - 0.45 * pace) - v.lean_v * 0.05 * pace + slip * 0.9 + whip, -0.6, 0.6);
}

pub fn turnedGrip(h: Hero, grip: Vec3, steer: f32) Vec3 {
    const head = h.head orelse return grip;

    return head.add(rotate(grip.sub(head), steerAxis(Basis.world, h), -steer));
}

pub fn bikeLift(v: vehicle.Vehicle, pos: Vec3) Vec3 {
    return wheelieLift(v, heroes[v.kind]).add(.{ .y = roadLift(v, pos) });
}

fn wheelieLift(v: vehicle.Vehicle, h: Hero) Vec3 {
    if (@abs(v.wheelie) <= 0.001) return .{};

    const flat = groundBasis(v);
    const raised = bodyBasis(v);
    const back = vec(0, 0, if (v.wheelie > 0) h.rear.z else h.front.z);

    return at(.{}, flat, back).sub(at(.{}, raised, back));
}

pub fn shellBase(v: vehicle.Vehicle, base: Vec3, basis: Basis) Vec3 {
    const h = heroes[v.kind];

    return base.sub(basis.y.scale(h.front.y)).add((if (v.remote) basis else earthBasis(v)).y.scale(h.front.y)).add(.{ .y = roadLift(v, base) });
}

pub fn shellPose(raw: vehicle.Vehicle, alpha: f32) Shell {
    const v = raw.eased(alpha);
    const h = heroes[v.kind];
    const base = v.prev.lerp(v.pos, alpha);
    var basis = bodyBasis(v);
    if (!v.twoWheeled()) {
        const origin = base.add(basis.y.scale(-h.ground)).add(.{ .y = roadLift(v, base) });
        return sprungShell(v, alpha, origin, basis, if (v.remote) basis else earthBasis(v));
    }
    var pos = base.add(wheelieLift(v, h)).add(.{ .y = roadLift(v, base) });
    nitro.pose(v, alpha, &pos, &basis);
    sagged(v, &pos, &basis);

    return .{ .pos = pos, .basis = basis };
}

fn drawBike(r: *gfx.Renderer, ha: *const HeroArt, h: Hero, v: vehicle.Vehicle, alpha: f32) void {
    var basis = if (v.smash.on()) tumbling(v, alpha) else bodyBasis(v);
    const base = v.prev.lerp(v.pos, alpha);
    const road_lift = roadLift(v, base);
    var pos = base.add(wheelieLift(v, h)).add(.{ .y = road_lift });
    const shadow = r.phase == .shadow;
    const s = v.spec();
    const far2 = pos.sub(eye).dot(pos.sub(eye));
    const wanted: u8 = if (shadow) 2 else if (forcedLod()) |f| @min(f, 2) else if (@import("killcam.zig").starring(pos)) 0 else capped(sizeLevel(&bike_level[draw_slot % bike_level.len], gfx.pixelSize(pos, s.length), bike_full_px, bike_mid_px));
    const choice = if (assets.mobile)
        ha.mobile_lods[wanted] orelse return
    else if (wanted == 1)
        ha.desktop_bike_mid orelse return
    else
        Lod{ .body = wanted, .wheels = if (wanted == 0 and ha.wheel != null and ha.rear != null) .full else if (ha.wheel_far != null and ha.rear_far != null) .far else .tyre };
    const level = choice.body;
    const body = switch (level) {
        0 => ha.body,
        1 => ha.mid orelse ha.body,
        else => ha.far orelse ha.mid orelse ha.body,
    };

    if (!shadow and !v.smash.on() and far2 < soft_reach * soft_reach) contactShadow(base, if (nitro.whipping(v)) v else nitro.spun(v, alpha), h);

    nitro.pose(v, alpha, &pos, &basis);

    if (h.two_sided) rlgl.rlDisableBackfaceCulling();

    defer if (h.two_sided) rlgl.rlEnableBackfaceCulling();

    var shell = pos;
    var tilt = basis;

    sagged(v, &shell, &tilt);
    drawSkin(r, v, if (shadow) ha.shadowBody(body) else body, mesh.transform(shell, tilt, h.scale), &ha.shine);

    if (r.phase == .main and v.occupied and !v.smash.on()) frontGlow(r, v, shell, tilt);

    const head = h.head orelse h.front;
    const steer = barTurn(v);
    const turned = rotateBasis(basis, steerAxis(basis, h), -steer);
    const follow_ground = v.grounded and far2 < soft_reach * soft_reach;
    const squash = v.rush.squash_prev + (v.rush.squash - v.rush.squash_prev) * alpha;
    const fork = squash + v.body_pitch * h.front.z;
    const shock = squash + v.body_pitch * h.rear.z;
    const front = at(at(pos, basis, head), turned, h.front.sub(head)).sub(steerAxis(basis, h).scale(fork));
    const rear = at(pos, basis, h.rear.sub(.{ .y = shock }));
    const front_radius = if (choice.wheels == .tyre) h.front.y else @max(h.front.y, h.tread[0]);
    const rear_radius = if (choice.wheels == .tyre) h.rear.y else @max(h.rear.y, h.tread[1]);
    const front_spot = if (follow_ground) aboveTerrain(front, turned.x.y, front_radius, road_lift) else front;
    const rear_spot = if (follow_ground) aboveTerrain(rear, basis.x.y, rear_radius, road_lift) else rear;

    if (level == 0) {
        if (ha.fork) |f| drawPart(r, f, mesh.transform(at(shell, tilt, head), rotateBasis(tilt, steerAxis(tilt, h), -steer), h.scale), &ha.shine);
    }

    if (choice.wheels == .tyre) {
        tyreAt(r, front_spot, turned, h.front.y);
        tyreAt(r, rear_spot, basis, h.rear.y);
    } else {
        gfx.car_wheel = true;
        defer gfx.car_wheel = false;

        if (if (choice.wheels == .far) ha.wheel_far else ha.wheel) |w| {
            drawPart(r, w, squashed(mesh.transform(front_spot, rotateBasis(turned, turned.x, v.spin + spinTest()), h.scale), basis, front_spot.sub(basis.y.scale(front_radius)), softness(v, 0), v), &ha.shine);
        }

        if (if (choice.wheels == .far) ha.rear_far else ha.rear) |w| {
            drawPart(r, w, squashed(mesh.transform(rear_spot, rotateBasis(basis, basis.x, v.spin * h.rear_spin + spinTest()), h.scale), basis, rear_spot.sub(basis.y.scale(rear_radius)), softness(v, 1), v), &ha.shine);
        }
    }

    r.setSurface(.{ .roughness = 0.5 });
}

const Finish = struct {
    reflection: f32 = 1,
    saturation: f32 = 1,
    exposure: f32 = 1,
    softbox: bool = false,
};

// Match the exposure and chroma of the credited viewer scenes. Bake the lookup
// by asset directory so roster changes do not move a finish to another car.
pub const finishes = blk: {
    const by_name = std.StaticStringMap(Finish).initComptime(.{});
    var table: [heroes.len][4]f32 = undefined;
    for (heroes, 0..) |hero, i| {
        const f = by_name.get(hero.dir) orelse Finish{};
        table[i] = .{ f.reflection, f.saturation, f.exposure, if (f.softbox) 1.5 else 1.0 };
    }
    break :blk table;
};

const flipped_masks = std.StaticStringMap(void).initComptime(.{ .{"chiron"}, .{"trevita"}, .{"venomf5"}, .{"zonda"} });

const flakes = blk: {
    var table: [heroes.len]f32 = undefined;
    const by_name = std.StaticStringMap(f32).initComptime(.{
        .{ "trevita", 0.6 },
        .{ "supercargt", 0.25 },
        .{ "vesper", 0.45 },
        .{ "strada", 0.4 },
        .{ "vayanne", 0.45 },
        .{ "w1", 0.25 },
        .{ "venomf5", 0.25 },
        .{ "cinnabar", 0.35 },
        .{ "veloce", 0.32 },
        .{ "longtail", 0.47 },
        .{ "biomanta", 0.36 },
        .{ "zonda", 0.25 },
        .{ "chiron", 0.25 },
        .{ "dune", 0 },
        .{ "ridgeback", 0 },
        .{ "sandviper", 0 },
    });
    for (heroes, 0..) |hero, i| table[i] = by_name.get(hero.dir) orelse if (vehicle.specs[hero.kind].class == .bike) 0.5 else 1;
    break :blk table;
};

pub var eye: Vec3 = .{};
pub var warm_pending = true;
pub var shine_on = true;

fn shine(maps: *const ?gfx.CarMaps) ?*const gfx.CarMaps {
    if (!shine_on) return null;

    return if (maps.*) |*m| m else null;
}

fn drawSkin(r: *gfx.Renderer, v: vehicle.Vehicle, model: rl.Model, transform: rl.Matrix, maps: *const ?gfx.CarMaps) void {
    const driving = @import("driving.zig");
    const own = if (v.racing) draw_slot == shared.race.player_slot else driving.seat == draw_slot and driving.place == 0;
    const skin = if (own and r.phase == .main and !v.remote) @import("livery.zig").current() else 0;
    if (skin == 0) return drawPart(r, model, transform, maps);
    const swap = zonda_wrap.begin(model, v.kind, skin);
    defer swap.end();
    if (!swap.active()) {
        if (shine(maps)) |m| return r.drawCarBody(model, transform, m, .{ .kind = v.kind, .skin = skin });
    }
    drawPart(r, model, transform, maps);
}

fn drawPart(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix, maps: *const ?gfx.CarMaps) void {
    if (shine(maps)) |m| r.drawCar(model, transform, m) else r.drawModelLit(model, transform);
}

pub fn warm(r: *gfx.Renderer, art: *const Art) void {
    warm_pending = false;
    r.warmRacePaint(art.models[classic_kind] != null);

    const t = mesh.transform(eye.add(.{ .y = -500 }), Basis.yawed(0), 0.001);

    for (art.models, 0..) |slot, kind| {
        const ha = slot orelse continue;

        for ([_]?rl.Model{ ha.body, ha.mid, ha.far, ha.wheel, ha.rear, ha.fork }) |m| {
            if (m) |model| r.drawModelLit(model, t);
        }

        if (shine(&ha.shine)) |m| r.drawCar(ha.body, t, m);

        const bike = vehicle.specs[heroes[kind].kind].class == .bike;

        if (shine(if (bike) &ha.shine else &ha.wheel_shine)) |m| {
            if (ha.wheel) |w| r.drawCar(w, t, m);
        }

        if (shine(if (bike) &ha.shine else &ha.rear_shine)) |m| {
            if (ha.rear) |w| r.drawCar(w, t, m);
        }

        if (shine(&ha.shine)) |m| {
            if (ha.fork) |f| r.drawCar(f, t, m);
        }
    }
}

const Soft = struct { at: Vec3, side: Vec3, ahead: Vec3, strength: f32, patch: bool, height: f32 = 0 };

var soft_texture: ?rl.Texture2D = null;
var soft_pixels: [64 * 128]rl.Color = undefined;
var softs: [96]Soft = undefined;
var soft_count: usize = 0;
const soft_reach: f32 = 45;
const shadow_mid: f32 = if (assets.mobile) 9 else 18;
const soft_lift: f32 = 0.018;
const soft_bias: f32 = 0.06;

fn softTexture() rl.Texture2D {
    if (soft_texture) |t| return t;

    for (0..64) |y| {
        for (0..128) |x| {
            const u = (@as(f32, @floatFromInt(x % 64)) + 0.5) / 32 - 1;
            const v = (@as(f32, @floatFromInt(y)) + 0.5) / 32 - 1;
            const qx = @max(@abs(u) - 0.5, 0);
            const qy = @max(@abs(v) - 0.55, 0);
            const body = std.math.clamp(1 - @sqrt(qx * qx + qy * qy) / 0.42, 0, 1);
            const round = std.math.clamp(1 - @sqrt(u * u + v * v), 0, 1);
            const k = if (x < 64) body * body * (3 - 2 * body) else round * @sqrt(round);

            soft_pixels[y * 128 + x] = .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(255 * k) };
        }
    }

    const image: rl.Image = .{ .data = &soft_pixels, .width = 128, .height = 64, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const t = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
    soft_texture = t;

    return t;
}

fn soften(at_point: Vec3, ground: Basis, half_side: f32, half_ahead: f32, strength: f32, patch: bool) void {
    if (soft_count >= softs.len or strength < 2) return;

    softs[soft_count] = .{ .at = at_point.add(ground.y.scale(soft_lift)), .side = ground.x.scale(half_side), .ahead = ground.z.scale(half_ahead), .strength = strength, .patch = patch };
    soft_count += 1;
}

fn contactShadow(pos: Vec3, v: vehicle.Vehicle, h: Hero) void {
    const above = @max(0, pos.y - terrain.height(pos.x, pos.z));
    const height = if (v.remote and (!v.racing or above < 0.35)) 0 else if (v.grounded and !v.remote) 0 else above;
    const fade = std.math.clamp(1 - height / 2.5, 0, 1);
    const first = soft_count;
    var ground = Basis.yawed(v.yaw);

    if (height == 0 or !v.racing) {
        ground = rotateBasis(ground, ground.x, -(if (v.remote) v.pitch else v.ground_pitch));
        ground = rotateBasis(ground, ground.z, if (v.remote) v.roll else v.ground_roll);
    }

    defer for (softs[first..soft_count]) |*q| {
        q.height = height;
    };

    const base = pos.add(.{ .y = -height });
    const s = v.spec();

    if (v.twoWheeled()) {
        const tip = @sin(v.lean);
        const wheelie = std.math.clamp(1 - v.wheelie * 5, 0, 1);
        const stoppie = std.math.clamp(1 + v.wheelie * 7, 0, 1);

        soften(base.add(ground.x.scale(-tip * 0.45)), ground, s.width * 0.5 + 0.24 + @abs(tip) * 0.25, s.length * 0.66, 112 * fade, false);
        soften(base.add(ground.z.scale(h.front.z)), ground, 0.27, 0.46, 190 * fade * wheelie, true);
        soften(base.add(ground.z.scale(h.rear.z)), ground, 0.3, 0.48, 190 * fade * stoppie, true);

        return;
    }

    if (v.racing) {
        const spread = 1 + @min(height, 8) * 0.13;
        const strength = std.math.lerp(@as(f32, 50), 205, fade * fade) * std.math.clamp(1 - (height - 2) / 14, 0, 1);

        soften(base, ground, s.width * 0.6 * spread, s.length * 0.55 * spread, strength, false);
    } else {
        // The directional shadow already darkens the same sand and road.
        // Keep the extra occlusion inside the sill and fade it on flotation.
        soften(base, ground, s.width * 0.62, s.length * 0.57, 104 * fade * (1 - v.marine.support), false);
    }

    for ([_]Vec3{ h.front, h.rear }) |axle| {
        for ([_]f32{ 1, -1 }) |side| {
            const strength = if (v.racing) 185 * fade * fade * fade else 126 * (1 - v.marine.support);
            soften(base.add(ground.x.scale(axle.x * side * 0.96)).add(ground.z.scale(axle.z)), ground, 0.4, 0.58, strength * fade, true);
        }
    }
}

pub fn riderShadow(pos: Vec3, yaw: f32) void {
    const floor = terrain.height(pos.x, pos.z);
    const fade = std.math.clamp(1 - (pos.y - floor) / 2.5, 0, 1);

    soften(.{ .x = pos.x, .y = floor, .z = pos.z }, Basis.yawed(yaw), 0.48, 0.9, 115 * fade, false);
}

pub fn plateShadow(pos: Vec3, basis: Basis, half_side: f32, half_ahead: f32, strength: f32) void {
    const first = soft_count;

    soften(pos, basis, half_side, half_ahead, strength, false);

    for (softs[first..soft_count]) |*q| q.height = 0.4;
}

pub fn footShadow(pos: Vec3, yaw: f32) void {
    soften(pos, Basis.yawed(yaw), 0.42, 0.42, 130, false);
}

pub fn courtShadow(pos: Vec3, floor: f32) void {
    const height = @max(0, pos.y - floor);
    const spread = 0.62 + @min(height, 1.5) * 0.2;

    soften(.{ .x = pos.x, .y = floor + 0.02, .z = pos.z }, Basis.yawed(0), spread, spread, 170 * std.math.clamp(1 - height * 0.5, 0.35, 1), true);
}

pub fn footContact(pos: Vec3, yaw: f32) void {
    soften(pos, Basis.yawed(yaw), 0.5, 0.5, 105, false);
}

fn underfoot(p: Vec3, reach: f32) Vec3 {
    const from = p.y + 0.4;
    // Reproject each corner onto the visible road. Snapping to the collision
    // terrain cuts a hard diagonal through the soft quad on banked turns.
    var y = terrain.height(p.x, p.z) + asphaltLift(p.x, p.z);

    if (shared.floor.height(p.x, p.z, from)) |top| y = @max(y, top);
    if (shared.ramps.height(p.x, p.z, from)) |top| y = @max(y, top);

    y += soft_lift;

    return if (@abs(y - p.y) < reach) .{ .x = p.x, .y = y, .z = p.z } else p;
}

pub var soft_on = true;
pub var body_only = false;

const Glow = struct { at: Vec3, wide: f32, tall: f32, side: Vec3, up: Vec3, strength: f32, white: bool = false };

var glows: [64]Glow = undefined;
var glow_count: usize = 0;

pub fn lampLevel(r: *const gfx.Renderer) f32 {
    return @max(r.environment.night, r.environment.rain * 0.68);
}

fn frontGlow(r: *const gfx.Renderer, car: vehicle.Vehicle, pos: Vec3, basis: Basis) void {
    const level = lampLevel(r);
    if (level <= 0) return;
    const spec = car.spec();
    const bike = car.twoWheeled();
    const high = if (bike) spec.height * 0.72 else std.math.clamp(spec.height * 0.46, 0.55, 0.92);
    const centre = pos.add(basis.z.scale(spec.length * (if (bike) @as(f32, 0.35) else 0.47))).add(basis.y.scale(high));
    const toward = eye.sub(centre);
    const dist = @max(toward.length(), 0.1);
    const facing = std.math.clamp((basis.z.dot(toward) / dist - 0.28) * 1.6, 0, 1);
    const strength = level * facing * std.math.clamp((140 - dist) / 56, 0, 1);
    if (strength < 0.02) return;

    for ([_]f32{ -1, 1 }) |sign| {
        if (glow_count == glows.len) break;
        const offset = if (bike) 0 else sign * spec.width * 0.34;
        glows[glow_count] = .{
            .at = centre.add(basis.x.scale(offset)).add(toward.scale(0.065 / dist)),
            .wide = if (bike) 0.22 else 0.34,
            .tall = 0.19,
            .side = basis.x,
            .up = basis.y,
            .strength = strength,
            .white = true,
        };
        glow_count += 1;
        if (bike) break;
    }
}

fn lampGlow(r: *const gfx.Renderer, ha: *const HeroArt, pos: Vec3, basis: Basis, scale: f32) void {
    for (ha.lamps) |found| {
        const lamp = found orelse continue;
        const p = at(pos, basis, lamp.at.scale(scale));
        const toward = eye.sub(p);
        const dist = @max(@sqrt(toward.dot(toward)), 0.1);
        const facing = std.math.clamp(-basis.z.dot(toward) / dist * 1.6 - 0.1, 0, 1);
        const strength = facing * (0.1 + 0.4 * gfx.car_brake + 0.3 * r.environment.night) * std.math.clamp((160 - dist) / 60, 0, 1);

        if (strength < 0.02 or glow_count == glows.len) continue;

        glows[glow_count] = .{
            .at = p.add(toward.scale(0.12 / dist)),
            .wide = lamp.wide * scale * 0.6 + 0.07 + 0.05 * gfx.car_brake,
            .tall = @min(lamp.tall * scale, 0.07) + 0.07 + 0.04 * gfx.car_brake,
            .side = basis.x,
            .up = basis.y,
            .strength = strength,
        };
        glow_count += 1;
    }
}

pub fn flushGlows(r: *gfx.Renderer) void {
    if (glow_count == 0) return;

    r.blend(true);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetTexture(softTexture().id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (glows[0..glow_count]) |q| {
        const alpha: u8 = @intFromFloat(255 * @min(q.strength, 1));
        if (q.white) rlgl.rlColor4ub(230, 243, 255, alpha) else rlgl.rlColor4ub(255, 26, 14, alpha);

        for ([_][2]f32{ .{ -1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ 1, -1 } }) |c| {
            const p = q.at.add(q.side.scale(c[0] * q.wide)).add(q.up.scale(c[1] * q.tall));

            rlgl.rlTexCoord2f(0.5 + (c[0] + 1) * 0.25, (c[1] + 1) * 0.5);
            rlgl.rlVertex3f(p.x, p.y, p.z);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    r.blend(false);
    gfx.draw_calls += 1;
    gfx.draw_tris += glow_count * 2;
    glow_count = 0;
}

pub fn flushShadows(r: *gfx.Renderer) void {
    if (!soft_on) soft_count = 0;

    if (soft_count == 0) return;

    const texture = softTexture();
    const dull: f32 = if (r.environment.clouds >= 1) 1 else 0;

    r.blend(true);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetTexture(texture.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (softs[0..soft_count]) |q| {
        const from: f32 = if (q.patch) 0.5 else 0;

        rlgl.rlColor4ub(0, 0, 0, @intFromFloat(@min(255, q.strength * (1 + dull * @min(q.height / 2.5, 1)))));

        for ([_][2]f32{ .{ -1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ 1, -1 } }) |c| {
            const on_ground = underfoot(q.at.add(q.side.scale(c[0])).add(q.ahead.scale(c[1])), if (q.height > 0.05) 3 else 0.35);
            const toward = eye.sub(on_ground);
            const dist = @sqrt(toward.dot(toward));
            const p = on_ground.add(toward.scale(@min(0.3, (soft_bias + @min(q.height * 0.5, 0.45)) / @max(dist, 0.5) + 0.003)));

            rlgl.rlTexCoord2f(from + (c[0] + 1) * 0.25, (c[1] + 1) * 0.5);
            rlgl.rlVertex3f(p.x, p.y, p.z);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    r.blend(false);
    gfx.draw_calls += 1;
    gfx.draw_tris += soft_count * 2;
    soft_count = 0;
}

fn drawFast(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix) void {
    if (r.skip) return;

    if (r.phase == .shadow and model.meshCount == 1) {
        r.drawModelLit(model, transform);
        return;
    }

    var material = model.materials[@intCast(model.meshMaterial[0])];

    material.shader = r.litFor(material);
    rl.DrawMesh(model.meshes[0], material, transform);
    gfx.draw_calls += 1;
    gfx.draw_tris += @intCast(model.meshes[0].triangleCount);
}

pub fn wheelOf(art: *const Art, kind: usize, back: bool) ?rl.Model {
    const ha = if (art.models[kind]) |*model| model else return null;
    const near = if (back) ha.rear orelse ha.wheel else ha.wheel;

    if (!assets.mobile) return near;

    return (if (back) ha.rear_far orelse ha.wheel_far else ha.wheel_far) orelse near;
}

pub fn charred(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix, tone: u8) void {
    var saved: [64]rl.Color = undefined;
    var gloss: [64][2]f32 = undefined;
    const n: usize = @min(64, @as(usize, @intCast(model.materialCount)));

    for (0..n) |i| {
        saved[i] = model.materials[i].maps[0].color;
        model.materials[i].maps[0].color = .{ .r = tone, .g = tone - tone / 10, .b = tone - tone / 7, .a = saved[i].a };
        gloss[i] = .{ model.materials[i].maps[rl.MATERIAL_MAP_ROUGHNESS].value, model.materials[i].maps[rl.MATERIAL_MAP_METALNESS].value };
        model.materials[i].maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.92;
        model.materials[i].maps[rl.MATERIAL_MAP_METALNESS].value = 0;
    }

    r.drawModelLit(model, transform);

    for (0..n) |i| {
        model.materials[i].maps[0].color = saved[i];
        model.materials[i].maps[rl.MATERIAL_MAP_ROUGHNESS].value = gloss[i][0];
        model.materials[i].maps[rl.MATERIAL_MAP_METALNESS].value = gloss[i][1];
    }
}

pub fn seatPoint(v: vehicle.Vehicle, alpha: f32) Vec3 {
    const s = v.spec();
    const basis = bodyBasis(v);
    const local = vec(s.seat_x, s.seat, s.seatZ());

    return at(v.prev.lerp(v.pos, alpha), basis, local);
}
