const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const icons = @import("icons.zig");
const vehicleart = @import("vehicleart.zig");
const buggy = @import("buggy.zig");
const assets = @import("assets.zig");
const theme = @import("theme.zig");
const mips = @import("mips.zig");
const app = @import("main.zig");
const gfx = @import("gfx.zig");
const garagepaint = @import("garagepaint.zig");

const vehicle = shared.vehicle;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;

const settle_time: f32 = 0.12;
const idle_spin: f32 = 0.4;
const fovy: f32 = 24;
const pitch: f32 = 0.22;

const Stage = enum { empty, body, parts, ready };

var shader: ?rl.Shader = null;
var view_loc: c_int = 0;
var rim_loc: c_int = 0;
var paint: ?garagepaint.Paint = null;
var stand: ?garagepaint.Floor = null;
var samples: garagepaint.Samples = .{};
var painted = false;
var glow: ?rl.Model = null;
var object_normals = false;
var target: ?rl.RenderTexture2D = null;
var target_ready = false;
var art: vehicleart.Art = .{};
var stage: Stage = .empty;
var loaded: usize = 0;
var wanted: usize = 0;
var wait: f32 = 0;
var yaw: f32 = 0.75;
var spin: f32 = idle_spin;
var grab: ?f32 = null;
var thumbs: [vehicle.count]?rl.Texture2D = @splat(null);
var crops: [vehicle.count]rl.Rectangle = @splat(.{ .x = 0, .y = 0, .width = 0, .height = 0 });
var tried: [vehicle.count]bool = @splat(false);
var budget: u8 = 0;
var preview_work = false;

pub fn frame(kind: usize, dt: f32) void {
    budget = 0;
    preview_work = false;

    preview_work = prepare(kind, dt);
    if (!preview_work) budget = 1;
}

fn prepare(kind: usize, dt: f32) bool {
    if (!tried[kind]) {
        budget = 1;
        _ = thumb(kind);
        return true;
    }

    return step(kind, dt);
}

pub const Warmup = struct {
    kind: usize,
    area: rl.Rectangle,

    pub fn frame(w: Warmup, dt: f32) void {
        budget = 0;
        if (prepare(w.kind, dt)) return;

        if (stage == .ready and !target_ready) {
            if (!prepareTarget(w.area)) {
                scene(loaded, target.?, stageCamera(loaded, target.?, yaw, true, 1.08), true);
                target_ready = true;
            }

            return;
        }

        const class = vehicle.specs[w.kind].class;
        var warmed: usize = 0;
        for (vehicle.specs, 0..) |spec, i| {
            if (!spec.open or spec.class != class) continue;
            if (warmed == 15) break;
            warmed += 1;

            if (!tried[i]) {
                budget = 1;
                _ = thumb(i);
                return;
            }
        }
    }
};

pub fn allow(n: u8) void {
    budget = n;
}

pub fn ready() void {
    for (0..thumbs.len) |i| {
        budget = 1;
        _ = thumb(i);
    }
}

pub fn thumb(kind: usize) ?rl.Texture2D {
    if (thumbs[kind]) |t| return t;

    if (tried[kind] or budget == 0) return null;

    tried[kind] = true;
    budget -= 1;

    var sub: [128]u8 = undefined;
    var buf: [640]u8 = undefined;
    const name = std.fmt.bufPrint(&sub, "ui/vehicles/{s}.png", .{vehicleart.heroes[kind].dir}) catch return null;
    const path = assets.file(&buf, name);

    const image = rl.LoadImage(path.ptr);

    if (image.data == null) return null;

    defer rl.UnloadImage(image);

    const tex = mips.upload(image);

    if (tex.id == 0) return null;

    const border = rl.GetImageAlphaBorder(image, 0.04);

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    thumbs[kind] = tex;
    crops[kind] = if (border.width > 0 and border.height > 0) border else .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = @floatFromInt(tex.height) };

    return tex;
}

pub fn picture(kind: usize, r: rl.Rectangle, alpha: f32) void {
    const tex = thumb(kind) orelse return;
    const crop = crops[kind];
    const k = @min(r.width / crop.width, r.height / crop.height);
    const w = @round(crop.width * k);
    const h = @round(crop.height * k);
    const at: rl.Rectangle = .{ .x = @round(r.x + (r.width - w) / 2), .y = @round(r.y + (r.height - h) / 2), .width = w, .height = h };

    rl.DrawTexturePro(tex, crop, at, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, alpha));
}

fn drop() void {
    art.unload();
    art = .{};
    stage = .empty;
    painted = false;

    if (glow) |g| rl.UnloadModel(g);

    glow = null;
}

pub fn release() void {
    drop();

    for (&thumbs, &tried) |*t, *seen| {
        if (t.*) |tex| rl.UnloadTexture(tex);

        t.* = null;
        seen.* = false;
    }

    if (target) |t| rl.UnloadRenderTexture(t);

    target = null;
    target_ready = false;

    if (shader) |s| rl.UnloadShader(s);

    shader = null;

    if (paint) |p| rl.UnloadShader(p.shader);

    paint = null;

    if (stand) |f| rl.UnloadShader(f.shader);

    stand = null;
    samples.release();
}

fn step(kind: usize, dt: f32) bool {
    if (kind != wanted) {
        wanted = kind;
        wait = settle_time;
    }

    wait = @max(0, wait - dt);

    if (wait > 0) return false;

    if (stage != .empty and loaded != wanted) drop();

    var buf: [512]u8 = undefined;

    switch (stage) {
        .empty => {
            loaded = wanted;

            if (!art.addBody(assets.dir(&buf, "cars"), loaded)) {
                wait = settle_time;
                return true;
            }
            stage = .body;
        },
        .body => {
            art.addPreviewParts(assets.dir(&buf, "cars"), loaded);
            stage = .parts;
        },
        .parts => {
            if (shader == null) {
                prepareShader();
                return true;
            }
            if (paint == null) {
                paint = garagepaint.Paint.init();
                return true;
            }
            if (stand == null) {
                stand = garagepaint.Floor.init();
                return true;
            }
            preparePaint(loaded);
            stage = .ready;
        },
        .ready => return false,
    }

    return true;
}

fn control(dt: f32, area: rl.Rectangle, turn: f32) void {
    const pointer = theme.pointer;

    if (pointer.pressed and pointer.over(area)) grab = pointer.at.x;

    if (grab) |from| {
        const moved = -(pointer.at.x - from) * 0.012;

        yaw += moved;
        spin += (moved / @max(dt, 0.001) - spin) * 0.5;
        grab = if (pointer.down) pointer.at.x else null;

        return;
    }

    if (turn != 0) spin = turn * 2.6;

    yaw += spin * dt;
    spin += (idle_spin - spin) * @min(1, dt * 2.5);
}

// Importers emit a neutral 4x4 map for mesh normals. Verify its contents once
// at selection so vehicles with authored object-space maps keep using them.
fn meshNormalsOnly(kind: usize, part_name: []const u8, maps: ?gfx.CarMaps) bool {
    const cm = maps orelse return true;
    if (cm.normal.width != 4 or cm.normal.height != 4) return false;

    var name_buf: [128]u8 = undefined;
    var path_buf: [640]u8 = undefined;
    const name = std.fmt.bufPrint(&name_buf, "cars/{s}/{s}.nrm.{s}", .{ vehicleart.heroes[kind].dir, part_name, if (assets.mobile) "etc" else "png" }) catch return false;
    const path = assets.file(&path_buf, name);

    if (assets.mobile) {
        var size: c_int = 0;
        const data = rl.LoadFileData(path.ptr, &size) orelse return false;
        defer rl.UnloadFileData(data);
        const block = @import("etc.zig").level(data[0..@intCast(size)], 0) orelse return false;
        return std.mem.eql(u8, block, &.{ 128, 128, 128, 2, 0, 0, 0, 0 });
    }

    const image = rl.LoadImage(path.ptr);
    if (image.data == null) return false;
    defer rl.UnloadImage(image);
    for (0..4) |y| {
        for (0..4) |x| {
            const c = rl.GetImageColor(image, @intCast(x), @intCast(y));
            if (c.r != 128 or c.g != 128 or c.b != 128) return false;
        }
    }
    return true;
}

fn preparePaint(kind: usize) void {
    const ha = art.models[kind] orelse return;
    if (ha.shine == null) return;
    if (paint == null) paint = garagepaint.Paint.init();

    loadGlow(kind);

    if (assets.mobile) {
        vehicleart.crisp(ha.body, rl.TEXTURE_FILTER_ANISOTROPIC_4X);

        if (ha.wheel) |w| vehicleart.crisp(w, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
        if (ha.rear) |w| vehicleart.crisp(w, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
    }

    object_normals = !(meshNormalsOnly(kind, "body", ha.shine) and meshNormalsOnly(kind, "wheel", ha.wheel_shine) and meshNormalsOnly(kind, "wheelR", ha.rear_shine));
    painted = true;
}

fn loadGlow(kind: usize) void {
    if (glow != null or vehicle.specs[kind].class == .bike) return;

    var name_buf: [128]u8 = undefined;
    var path_buf: [640]u8 = undefined;
    const name = std.fmt.bufPrint(&name_buf, "cars/{s}/lamps.glb", .{vehicleart.heroes[kind].dir}) catch return;
    const path = assets.file(&path_buf, name);

    if (!assets.exists(path)) return;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return;

    if (!mips.pictured(model.materials[@intCast(model.meshMaterial[0])].maps[rl.MATERIAL_MAP_ALBEDO].texture.id)) return rl.UnloadModel(model);

    glow = model;
}

fn prepareShader() void {
    const sh = icons.loadShader();
    shader = sh;
    view_loc = rl.GetShaderLocation(sh, "viewDir");
    rim_loc = rl.GetShaderLocation(sh, "rimColor");
}

const Shot = struct {
    cam: rl.Camera3D,
    clear: rl.Color = .{ .r = 0, .g = 0, .b = 0, .a = 0 },
};

fn stageCamera(kind: usize, to: rl.RenderTexture2D, angle: f32, floor: bool, fill: f32) Shot {
    const s = vehicle.specs[kind];
    const aspect = @as(f32, @floatFromInt(to.texture.width)) / @as(f32, @floatFromInt(to.texture.height));
    const half = @tan(fovy * std.math.pi / 360);
    const wide = if (floor) 0.5 * @sqrt(s.length * s.length + s.width * s.width) else 0.5 * (s.length * @abs(@sin(angle)) + s.width * @abs(@cos(angle)));
    const tall = @max(s.height, if (s.class == .bike) @as(f32, 1.25) else 0) * 0.5 + @sin(pitch) * wide * 0.7;
    const distance = @max(wide / (half * aspect), tall / half) / fill + wide * 0.5;
    const aim = vec(0, s.height * (if (floor) @as(f32, 0.28) else 0.46), 0);
    const eye = aim.add(vec(@sin(angle) * @cos(pitch), @sin(pitch), @cos(angle) * @cos(pitch)).scale(distance));

    return .{ .cam = .{
        .position = .{ .x = eye.x, .y = eye.y, .z = eye.z },
        .target = .{ .x = aim.x, .y = aim.y, .z = aim.z },
        .up = .{ .x = 0, .y = 1, .z = 0 },
        .fovy = fovy,
        .projection = rl.CAMERA_PERSPECTIVE,
    } };
}

fn scene(kind: usize, to: rl.RenderTexture2D, shot: Shot, floor: bool) void {
    const ha = art.models[kind] orelse return;
    const h = vehicleart.heroes[kind];
    const s = vehicle.specs[kind];
    const cam = shot.cam;
    const eye = vec(cam.position.x, cam.position.y, cam.position.z);
    const look = vec(cam.target.x, cam.target.y, cam.target.z).sub(eye).normalize();

    if (shader == null) prepareShader();

    const direction = [3]f32{ look.x, look.y, look.z };
    const rim = [3]f32{ 0.24, 0.25, 0.26 };

    rl.SetShaderValue(shader.?, view_loc, &direction, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(shader.?, rim_loc, &rim, rl.SHADER_UNIFORM_VEC3);

    rl.BeginTextureMode(to);
    samples.begin(to.texture.width, to.texture.height);
    rl.ClearBackground(shot.clear);
    rl.BeginMode3D(cam);
    rlgl.rlEnableDepthTest();
    rlgl.rlDisableBackfaceCulling();

    if (floor) {
        if (stand == null) stand = garagepaint.Floor.init();

        const reach = 0.5 * @sqrt(s.length * s.length + s.width * s.width) * 0.96;

        rlgl.rlDisableDepthMask();
        stand.?.draw(s, reach, h.front, h.rear);
        rlgl.rlEnableDepthMask();
    }

    if (painted) paint.?.begin(eye, h.dir);
    {
        const skin = if (painted) @import("livery.zig").current() else 0;
        const swap = @import("zondawrap.zig").begin(ha.body, kind, skin);
        defer swap.end();
        if (paint) |*program| program.finish = .{ .kind = kind, .skin = if (swap.active()) 0 else skin };
        part(ha.body, mesh.transform(vec(0, -h.ground, 0), mesh.Basis.world, h.scale), ha.shine);
        if (paint) |*program| program.finish = .{};
    }

    if (ha.fork) |f| {
        const head = h.head orelse h.front;

        part(f, mesh.transform(vec(head.x, head.y - h.ground, head.z), mesh.Basis.world, h.scale), ha.shine);
    }

    if (ha.wheel) |w| {
        const bike = s.class == .bike;

        for ([_]Vec3{ h.front, h.rear }, 0..) |base, axle| {
            const model = if (axle == 1) ha.rear orelse w else w;

            for ([_]f32{ 1, -1 }) |side| {
                if (bike and side < 0) continue;

                var basis = mesh.Basis.world;

                if (side < 0) basis = vehicleart.rotateBasis(basis, basis.y, std.math.pi);

                part(model, mesh.transform(vec(base.x * side, base.y - h.ground, base.z), basis, h.scale), if (ha.shared_wheels) ha.shine else if (axle == 1 and ha.rear != null) ha.rear_shine else ha.wheel_shine);
            }
        }
    }

    if (ha.rig) |*rig| {
        var pen: Pen = .{ .maps = ha.shine };

        buggy.draw(rig, kind, 0, .{}, mesh.Basis.world, buggy.parked(kind), 0, 0, !assets.mobile, &pen, &Pen.draw);
    }

    if (ha.glass) |g| {
        rlgl.rlDisableDepthMask();
        overlay(g, mesh.transform(vec(0, -h.ground, 0), mesh.Basis.world, h.scale), false);
        rlgl.rlEnableDepthMask();
    }

    if (glow) |g| {
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlDisableDepthMask();
        rl.BeginBlendMode(rl.BLEND_ADDITIVE);
        overlay(g, mesh.transform(vec(0, -h.ground, 0), mesh.Basis.world, h.scale), true);
        rl.EndBlendMode();
        rlgl.rlEnableDepthMask();
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rl.EndMode3D();
    app.dropDepth(false);
    samples.resolve(to.id);
    rl.EndTextureMode();
}

fn overlay(model: rl.Model, transform: rl.Matrix, lit: bool) void {
    if (paint == null) paint = garagepaint.Paint.init();

    for (0..@intCast(model.meshCount)) |i| {
        var material = model.materials[@intCast(model.meshMaterial[i])];
        paint.?.overlay(&material, lit);
        rl.DrawMesh(model.meshes[i], material, transform);
    }
}

const Pen = struct {
    maps: ?gfx.CarMaps,

    fn draw(context: *anyopaque, model: rl.Model, copies: []const rl.Matrix) void {
        const p: *Pen = @ptrCast(@alignCast(context));

        for (copies) |m| part(model, m, p.maps);
    }
};

fn part(model: rl.Model, transform: rl.Matrix, maps: ?gfx.CarMaps) void {
    for (0..@intCast(model.meshCount)) |k| {
        var m = model.materials[@intCast(model.meshMaterial[k])];

        m.shader = shader.?;

        if (maps) |cm| {
            if (painted and vehicleart.shine_on) paint.?.material(&m, cm, model.meshMaterial[k], object_normals);
        }
        rl.DrawMesh(model.meshes[k], m, transform);
    }
}

fn prepareTarget(r: rl.Rectangle) bool {
    const w: c_int = @intFromFloat(@min(2048, @round(r.width) * (if (assets.mobile) @as(f32, 1) else 2)));
    const h: c_int = @intFromFloat(@as(f32, @floatFromInt(w)) * r.height / r.width);

    if (target) |t| {
        if (t.texture.width != w or t.texture.height != h) {
            rl.UnloadRenderTexture(t);
            target = null;
            target_ready = false;
        }
    }

    if (target == null) {
        target = rl.LoadRenderTexture(w, h);
        rl.SetTextureFilter(target.?.texture, rl.TEXTURE_FILTER_BILINEAR);
        return true;
    }

    return false;
}

pub fn preview(kind: usize, r: rl.Rectangle, dt: f32, turn: f32, alpha: f32) void {
    control(@min(dt, 0.05), r, turn);

    if (stage == .ready and !preview_work and !prepareTarget(r)) {
        scene(loaded, target.?, stageCamera(loaded, target.?, yaw, true, 1.08), true);
        target_ready = true;
    }

    if (!target_ready) return picture(kind, r, alpha * 0.9);

    const tex = target.?.texture;
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, r, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, alpha));
}

fn lab(path: [:0]const u8) void {
    const text = rl.LoadFileText(path.ptr) orelse return;

    defer rl.UnloadFileText(text);

    var buf: [512]u8 = undefined;
    var lines = std.mem.tokenizeScalar(u8, std.mem.span(text), '\n');

    while (lines.next()) |line| {
        var it = std.mem.tokenizeScalar(u8, line, ' ');
        const out = it.next() orelse continue;
        var v: [13]f32 = @splat(0);

        for (&v) |*x| x.* = std.fmt.parseFloat(f32, it.next() orelse break) catch 0;

        const kind: usize = @intFromFloat(v[0]);
        const to = rl.LoadRenderTexture(@intFromFloat(v[1]), @intFromFloat(v[2]));

        defer rl.UnloadRenderTexture(to);

        drop();

        if (!art.addBody(assets.dir(&buf, "cars"), kind)) continue;

        art.addPreviewParts(assets.dir(&buf, "cars"), kind);
        preparePaint(kind);

        const grey: u8 = @intFromFloat(v[10]);
        var shot = stageCamera(kind, to, v[11], v[12] > 0, 1.08);

        if (v[9] > 0) shot.cam = .{
            .position = .{ .x = v[3], .y = v[4], .z = v[5] },
            .target = .{ .x = v[6], .y = v[7], .z = v[8] },
            .up = .{ .x = 0, .y = 1, .z = 0 },
            .fovy = v[9],
            .projection = rl.CAMERA_PERSPECTIVE,
        };

        shot.clear = .{ .r = grey, .g = grey, .b = grey, .a = 255 };
        scene(kind, to, shot, v[12] > 0);

        var image = rl.LoadImageFromTexture(to.texture);

        defer rl.UnloadImage(image);

        rl.ImageFlipVertical(&image);

        var name: [512]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}", .{out}, 0) catch continue;
        _ = rl.ExportImage(image, file.ptr);
    }

    drop();
}

pub fn bake(dir: []const u8) void {
    if (std.c.getenv("DF_GARAGELAB")) |path| return lab(std.mem.sliceTo(path, 0));

    const to = rl.LoadRenderTexture(640, 360);

    defer rl.UnloadRenderTexture(to);

    var buf: [512]u8 = undefined;
    var out: [640]u8 = undefined;

    for (0..vehicle.count) |kind| {
        drop();

        if (!art.addBody(assets.dir(&buf, "cars"), kind)) continue;

        art.addPreviewParts(assets.dir(&buf, "cars"), kind);
        preparePaint(kind);

        const bike = vehicle.specs[kind].class == .bike;

        scene(kind, to, stageCamera(kind, to, if (bike) 1.2 else 0.78, false, 0.94), false);

        var image = rl.LoadImageFromTexture(to.texture);

        defer rl.UnloadImage(image);

        rl.ImageFlipVertical(&image);

        const path = std.fmt.bufPrintSentinel(&out, "{s}/{s}.png", .{ dir, vehicleart.heroes[kind].dir }, 0) catch continue;

        _ = rl.ExportImage(image, path.ptr);
    }

    drop();
}
