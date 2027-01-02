const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const pack = @import("pack.zig");
const propart = @import("propart.zig");
const pvs = @import("pvs.zig");
const plate = @import("plate.zig");
const models = @import("models.zig");
const render = @import("render.zig");
const backdrop = @import("backdrop.zig");
const memlog = @import("memlog.zig");

const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const world = shared.world;
const props = shared.props;

extern fn glClear(mask: c_uint) callconv(.c) void;

const fade: f32 = 0.9;
const budget: f64 = 0.005;
const menu_coarse: f32 = 5;
const soft_size = 64;
const atlas_w = soft_size * 2;
const tau = std.math.tau;
const mote_count = 18;
const mist_count = 2;

const Stage = enum { idle, world, chunks, ground, props, ready, failed };

const Spot = struct { x: f32, z: f32, heading: f32, y: ?f32 = null, pitch: f32 = 0.063 };

var stage: Stage = .idle;
var job: ?std.Thread = null;
var done = std.atomic.Value(bool).init(false);
var baked = false;
var previous: terrain.Map = .desert;
var set: ?models.Scenery = null;
var chunking = false;
var scenery: propart.Props = .{};
var loading_props = false;
var dir_buf: [1024]u8 = undefined;
var dir: []const u8 = "";
var stand: Vec3 = .{};
var map: terrain.Map = .desert;
var spot: Spot = .{ .x = -1.5, .z = -34, .heading = 0.5, .y = 3.2 };
var age: f32 = 0;
var seen_at: f64 = -10;
var picture_dropped = false;
var started: f64 = 0;
var soft: ?rl.Texture2D = null;
var soft_pixels: [atlas_w * soft_size * 4]u8 = undefined;

pub fn ready() bool {
    return stage == .ready;
}

pub fn live() bool {
    return stage == .ready and rl.GetTime() - seen_at < 0.12;
}

pub fn step() void {
    if (!backdrop.ready()) return;

    const from = rl.GetTime();

    switch (stage) {
        .idle => begin(),
        .world => if (done.load(.acquire)) afterWorld(),
        .chunks => while (rl.GetTime() - from < budget) {
            if (models.chunksStep()) continue;

            chunking = false;
            set = models.sceneryFinish();
            memlog.at("dio chunks done");
            bakeGround();

            break;
        },
        .ground => if (done.load(.acquire)) afterGround(),
        .props => while (rl.GetTime() - from < budget) {
            if (scenery.loadStep(std.heap.page_allocator, dir)) continue;

            scenery.loadEnd(std.heap.page_allocator);
            pack.release();
            memlog.at("dio props done");
            makeSoft();
            age = 0;
            stage = .ready;

            var line: [64]u8 = undefined;
            const text = std.fmt.bufPrintSentinel(&line, "menu map ready {d:.0} ms", .{(rl.GetTime() - started) * 1000}, 0) catch "menu map ready";

            rl.TraceLog(rl.LOG_INFO, "%s", text.ptr);

            break;
        },
        .ready, .failed => {},
    }
}

fn preset(m: terrain.Map) Spot {
    return switch (m) {
        .japan => .{ .x = -8, .z = -30, .heading = 0.2, .y = null },
        .forest => .{ .x = -82, .z = -14, .heading = 0.4, .y = null },
        else => .{ .x = 0, .z = 0, .heading = 0 },
    };
}

fn summit() void {
    const reach: f32 = 60;
    var best: f32 = -1e9;
    var x: f32 = -reach;

    while (x <= reach) : (x += 5) {
        var z: f32 = -reach;

        while (z <= reach) : (z += 5) {
            const away = @sqrt(x * x + z * z);

            if (away < 25) continue;

            const score = terrain.height(x, z) - away * 0.05;

            if (score > best) {
                best = score;
                spot.x = x;
                spot.z = z;
            }
        }
    }

    spot.heading = std.math.atan2(-spot.x, -spot.z);
}

fn begin() void {
    if (std.c.getenv("DF_NODIORAMA") != null) {
        stage = .failed;

        return;
    }

    map = if (std.c.getenv("DF_MENUMAP")) |name| terrain.selected(std.mem.sliceTo(name, 0)) orelse {
        stage = .failed;
        return;
    } else .desert;
    spot = preset(map);

    if (std.c.getenv("DF_MENUSPOT")) |text| {
        var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(text, 0), ',');
        var v = [5]f32{ spot.x, spot.z, spot.heading, spot.y orelse std.math.nan(f32), spot.pitch };

        for (&v) |*x| x.* = std.fmt.parseFloat(f32, it.next() orelse break) catch x.*;

        spot = .{ .x = v[0], .z = v[1], .heading = v[2], .y = if (std.math.isNan(v[3])) null else v[3], .pitch = v[4] };
    }

    started = rl.GetTime();
    previous = terrain.current;
    terrain.current = map;
    terrain.menu_extras = map == .japan;
    terrain.configure();
    world.reset(std.heap.page_allocator);
    done.store(false, .release);
    stage = .world;
    job = std.Thread.spawn(.{}, buildWorld, .{}) catch {
        buildWorld();

        return afterWorld();
    };
}

fn buildWorld() void {
    world.build(std.heap.page_allocator);
    done.store(true, .release);
}

fn afterWorld() void {
    memlog.at("dio world built");
    if (job) |t| t.join();

    job = null;

    if (spot.x == 0 and spot.z == 0) summit();

    stand = .{ .x = spot.x, .y = spot.y orelse terrain.height(spot.x, spot.z), .z = spot.z };
    pvs.load(@tagName(map));
    models.hi_focus = .{ stand.x, stand.z, 70 };

    if (!models.sceneryBegin()) return fail();

    chunking = true;
    stage = .chunks;
}

fn groundWorker() void {
    baked = models.groundBake();
    done.store(true, .release);
}

fn bakeGround() void {
    models.fresh_snow = false;
    done.store(false, .release);
    stage = .ground;
    job = std.Thread.spawn(.{}, groundWorker, .{}) catch {
        groundWorker();

        return afterGround();
    };
}

fn afterGround() void {
    memlog.at("dio ground done");
    if (job) |t| t.join();

    job = null;

    if (baked) models.groundUpload();

    dir = assets.dir(&dir_buf, "props");
    scenery.loadBegin();
    loading_props = true;
    stage = .props;
}

fn fail() void {
    release();
    stage = .failed;
}

pub fn release() void {
    memlog.at("dio release start");
    const gpa = std.heap.page_allocator;

    if (job) |t| t.join();

    job = null;

    if (stage == .failed) stage = .idle;

    if (stage == .idle) return;

    if (loading_props) scenery.unload(gpa);

    loading_props = false;
    scenery = .{};

    if (chunking) models.chunksCancel();

    chunking = false;

    if (set) |s| models.dropScenery(s) else models.dropMap();

    if (soft) |t| rl.UnloadTexture(t);

    soft = null;

    set = null;
    world.reset(gpa);
    models.hi_focus = null;
    terrain.current = previous;
    terrain.menu_extras = false;
    terrain.configure();
    stage = .idle;
    picture_dropped = false;
    memlog.at("dio release end");
}

fn makeSoft() void {
    const half: f32 = soft_size / 2;

    for (0..soft_size) |y| {
        for (0..soft_size) |x| {
            const dx = (@as(f32, @floatFromInt(x)) + 0.5 - half) / half;
            const dy = (@as(f32, @floatFromInt(y)) + 0.5 - half) / half;
            const d = @min(1, @sqrt(dx * dx + dy * dy));
            const fall = (1 - d) * (1 - d) * (3 - 2 * (1 - d));
            const at = (y * atlas_w + x) * 4;

            soft_pixels[at] = 255;
            soft_pixels[at + 1] = 255;
            soft_pixels[at + 2] = 255;
            soft_pixels[at + 3] = @intFromFloat(fall * 255);

            const px = (dx / 0.62);
            const py = (dy / 0.94) + 0.06 * dx * dx;
            const edge = @sqrt(px * px + py * py);
            const notch = std.math.clamp((py - 0.62) * 6, 0, 1) * std.math.clamp(1 - @abs(px) * 5, 0, 1);
            const body = std.math.clamp((1 - edge) * 5, 0, 1) * (1 - notch);
            const shade = 0.82 + 0.18 * std.math.clamp(1 - edge, 0, 1) + 0.06 * dy;
            const cell = (y * atlas_w + soft_size + x) * 4;

            soft_pixels[cell] = @intFromFloat(255 * @min(1, shade));
            soft_pixels[cell + 1] = @intFromFloat(255 * @min(1, shade * 0.97));
            soft_pixels[cell + 2] = @intFromFloat(255 * @min(1, shade * 0.98));
            soft_pixels[cell + 3] = @intFromFloat(body * 255);
        }
    }

    const image: rl.Image = .{ .data = &soft_pixels, .width = atlas_w, .height = soft_size, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    soft = rl.LoadTextureFromImage(image);

    if (soft) |t| rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
}

fn v3(p: Vec3) rl.Vector3 {
    return .{ .x = p.x, .y = p.y, .z = p.z };
}

fn hash(i: usize, salt: f32) f32 {
    const x = @sin(@as(f32, @floatFromInt(i)) * 12.9898 + salt * 78.233) * 43758.5453;

    return x - @floor(x);
}

fn ease(x: f32) f32 {
    const k = std.math.clamp(x, 0, 1);

    return k * k * (3 - 2 * k);
}

const Frame = struct { eye: Vec3, ahead: Vec3, right: Vec3, up: Vec3 };

fn frameAt(local: Vec3, turn: f32, lift: f32) Frame {
    const ahead: Vec3 = .{ .x = @sin(spot.heading + turn) * @cos(spot.pitch + lift), .y = @sin(spot.pitch + lift), .z = @cos(spot.heading + turn) * @cos(spot.pitch + lift) };
    const right = ahead.cross(.{ .y = 1 }).normalize();
    const up = right.cross(ahead);

    return .{ .eye = stand.sub(right.scale(local.x)).sub(up.scale(local.y)).sub(ahead.scale(local.z)), .ahead = ahead, .right = right, .up = up };
}

fn quad(c: Vec3, a: Vec3, b: Vec3, rgb: [3]f32, alpha: f32, cell: f32) void {
    const left_u = cell * 0.5;
    const right_u = left_u + 0.5;
    const r: u8 = @intFromFloat(rgb[0]);
    const g: u8 = @intFromFloat(rgb[1]);
    const bl: u8 = @intFromFloat(rgb[2]);
    const al: u8 = @intFromFloat(std.math.clamp(alpha, 0, 255));
    const corners = [4]Vec3{ c.sub(a).sub(b), c.add(a).sub(b), c.add(a).add(b), c.sub(a).add(b) };
    const uvs = [4][2]f32{ .{ left_u, 0 }, .{ right_u, 0 }, .{ right_u, 1 }, .{ left_u, 1 } };

    for (corners, uvs) |p, uv| {
        rlgl.rlColor4ub(r, g, bl, al);
        rlgl.rlTexCoord2f(uv[0], uv[1]);
        rlgl.rlVertex3f(p.x, p.y, p.z);
    }
}

fn billboard(base: Frame, c: Vec3, w: f32, h: f32, rgb: [3]f32, alpha: f32, cell: f32) void {
    quad(c, base.right.scale(w * 0.5), base.up.scale(h * 0.5), rgb, alpha, cell);
}

fn sprites(r: *gfx.Renderer, base: Frame, clock: f32) void {
    const tex = soft orelse return;

    rlgl.rlDisableDepthMask();
    r.blend(true);
    rl.BeginBlendMode(rl.BLEND_ALPHA);
    rlgl.rlSetTexture(tex.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (0..mist_count) |i| {
        const k: f32 = @floatFromInt(i);
        const period: f32 = 90 + 17 * k;
        const phase = @mod(clock / period + hash(i, 1.0), 1.0);
        const sx = (phase * 1.5 - 0.25) * 150 - 75;
        const depth = 55 + 14 * k;
        const at = base.eye.add(base.ahead.scale(depth)).add(base.right.scale(sx * depth / 70));
        const ground = terrain.height(at.x, at.z);
        const veil = ease(phase * 7) * ease((1 - phase) * 7);

        quad(.{ .x = at.x, .y = ground + 5 + 2 * k, .z = at.z }, base.right.scale(17), .{ .y = 5 }, .{ 236, 232, 226 }, 34 * veil, 0);
    }

    for (0..mote_count) |i| {
        const life = 14 + 8 * hash(i, 2.0);
        const phase = @mod(clock / life + hash(i, 3.0), 1.0);
        const t = phase * life;
        const near = 5 + 24 * hash(i, 4.0);
        const spread = (hash(i, 5.0) - 0.5) * 2 * near * 0.8;
        const height = (hash(i, 6.0) - 0.45) * 14;
        const twinkle = 0.65 + 0.35 * @sin(clock * 1.7 + @as(f32, @floatFromInt(i)) * 3.1);
        const alpha = @sin(std.math.pi * phase) * twinkle * 150;
        const at = base.eye.add(base.ahead.scale(near)).add(base.right.scale(spread + t * 0.35 + @sin(t * 0.6 + @as(f32, @floatFromInt(i))) * 0.7)).add(base.up.scale(height + @sin(t * 0.45 + @as(f32, @floatFromInt(i)) * 2) * 0.5));
        const size = 0.12 + 0.2 * hash(i, 7.0);

        billboard(base, at, size, size, .{ 255, 246, 214 }, alpha, 0);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rl.EndBlendMode();
    r.blend(false);
    rlgl.rlEnableDepthMask();
}

fn dimAlpha(across: f32, down: f32) u8 {
    const keep = (1 - 15.0 / 255.0) * (1 - across * 60.0 / 255.0) * (1 - down * 45.0 / 255.0);

    return @intFromFloat((1 - keep) * 255 + 0.5);
}

fn dim(sw: f32, sh: f32, from_x: f32, from_y: f32) void {
    const xs = [3]f32{ 0, from_x, sw };
    const ys = [3]f32{ 0, from_y, sh };
    const ramp = [3]f32{ 0, 0, 1 };

    rlgl.rlSetTexture(0);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (0..2) |row| {
        for (0..2) |col| {
            const corners = [4][2]usize{ .{ col, row }, .{ col, row + 1 }, .{ col + 1, row + 1 }, .{ col + 1, row } };

            for (corners) |c| {
                rlgl.rlColor4ub(6, 8, 14, dimAlpha(ramp[c[0]], ramp[c[1]]));
                rlgl.rlVertex2f(xs[c[0]], ys[c[1]]);
            }
        }
    }

    rlgl.rlEnd();
}

pub fn draw(r: *gfx.Renderer, rect: rl.Rectangle, feet: Vec3, clock: f32, dt: f32) void {
    if (stage != .ready) return;

    const s = set orelse return;
    const def = shared.maps.get(map) orelse return;
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const f = plate.focal * rect.height;
    const cx = rect.x + rect.width / 2;
    const cy = rect.y + rect.height / 2;
    const breathe = f * (1 + 0.015 * @sin(clock * tau / 14 + 0.5));
    const sx = w / 2 + feet.x / feet.z * f;
    const sy = h / 2 - feet.y / feet.z * f;
    const local: Vec3 = .{ .x = (sx - cx) * feet.z / breathe, .y = (cy - sy) * feet.z / breathe, .z = feet.z };
    const rest_local: Vec3 = .{ .x = feet.x + feet.z * (w / 2 - cx) / f, .y = feet.y + feet.z * (cy - h / 2) / f, .z = feet.z };
    const base = frameAt(rest_local, 0, 0);
    const view = frameAt(local, 0.0436 * @sin(clock * tau / 18), 0.0087 * @sin(clock * tau / 11 + 1.3));
    const reach = @max(@max(cy, h - cy) / breathe, @max(cx, w - cx) / breathe * h / w);
    const camera: rl.Camera3D = .{
        .position = .{ .x = view.eye.x, .y = view.eye.y, .z = view.eye.z },
        .target = .{ .x = view.eye.x + view.ahead.x, .y = view.eye.y + view.ahead.y, .z = view.eye.z + view.ahead.z },
        .up = .{ .x = 0, .y = 1, .z = 0 },
        .fovy = std.math.radiansToDegrees(2 * std.math.atan(reach)),
        .projection = rl.CAMERA_PERSPECTIVE,
    };
    const near: f32 = 0.3;
    const saved = r.*;

    seen_at = rl.GetTime();
    age += dt;
    r.applyPalette(def.palette);
    r.fog_color = .{ r.fog_color[0] * 0.5 + 0.5 * 1.0, r.fog_color[1] * 0.5 + 0.5 * 0.8, r.fog_color[2] * 0.5 + 0.5 * 0.68 };
    r.zenith = .{ r.zenith[0] * 0.8 + 0.2 * 0.5, r.zenith[1] * 0.8 + 0.2 * 0.42, r.zenith[2] * 0.8 + 0.2 * 0.5 };
    r.sun_light = .{ r.sun_light[0] * 1.08, r.sun_light[1] * 1.0, r.sun_light[2] * 0.86 };
    r.sky_fill = .{ r.sky_fill[0] * 1.05, r.sky_fill[1] * 0.98, r.sky_fill[2] * 0.9 };
    r.fog *= 0.85;
    r.exposure *= 1 + 0.035 * @sin(clock * tau / 12);
    r.setGroundMap(models.ground_map, models.ground_extent);
    r.keep_color = true;
    gfx.haze_tint = .{ 1.16, 0.96, 0.84 };
    gfx.sky_rate = 4;
    gfx.sway_boost = 2.4;
    gfx.clock = clock;
    r.begin(camera, clock * 2);

    gfx.cullExtents(-cx / breathe, (w - cx) / breathe, (cy - h) / breathe, cy / breathe);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlMatrixMode(rlgl.RL_PROJECTION);
    rlgl.rlLoadIdentity();
    rlgl.rlFrustum(near * (0 - cx) / breathe, near * (w - cx) / breathe, near * (cy - h) / breathe, near * cy / breathe, near, gfx.far_plane);
    rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);

    propart.reuse_every = 5;
    propart.steps_allowed = 7;
    propart.coarse = menu_coarse;
    render.dry_skip = true;
    render.chunk_near = 32;
    render.chunk_things = 260;
    render.panorama(r, s, &scenery, .{ .eye = view.eye, .forward = view.ahead, .right = view.right, .up = view.up, .muzzle = view.eye });
    if (render.skip & 8192 == 0) sprites(r, base, clock);
    r.end();
    propart.reuse_every = 1;
    propart.coarse = 1;
    propart.steps_allowed = if (assets.mobile) 5 else 7;
    render.chunk_near = 140;
    render.chunk_things = 480;
    render.dry_skip = false;

    gfx.haze_tint = .{ 1, 1, 1 };
    gfx.sky_rate = 1;
    gfx.sway_boost = 1;
    gfx.clock = null;
    r.exposure = saved.exposure;

    rlgl.rlEnableDepthMask();
    glClear(0x100);
    r.blend(true);
    const sw: f32 = @floatFromInt(rl.GetScreenWidth());
    const sh: f32 = @floatFromInt(rl.GetScreenHeight());

    dim(sw, sh, sw * 0.4, sh * 0.7);

    rlgl.rlDrawRenderBatchActive();

    r.sun_dir = saved.sun_dir;
    r.sun_color = saved.sun_color;
    r.grade_tint = saved.grade_tint;
    r.grade_sat = saved.grade_sat;
    r.fog = saved.fog;
    r.fog_color = saved.fog_color;
    r.amb_sky = saved.amb_sky;
    r.amb_ground = saved.amb_ground;
    r.shade_tint = saved.shade_tint;
    r.zenith = saved.zenith;
    r.sun_light = saved.sun_light;
    r.sky_fill = saved.sky_fill;
    r.ground_fill = saved.ground_fill;
    r.haze = saved.haze;
    r.ground_map = saved.ground_map;
    r.ground_xf = saved.ground_xf;
    r.ground_ao = saved.ground_ao;
    r.keep_color = saved.keep_color;

    if (age < fade) {
        plate.picture(rect, 1 - age / fade);
    } else if (!picture_dropped) {
        picture_dropped = true;
        plate.drop();
    }
}
