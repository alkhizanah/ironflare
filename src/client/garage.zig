const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const icons = @import("icons.zig");
const vehicleart = @import("vehicleart.zig");
const assets = @import("assets.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const mips = @import("mips.zig");
const app = @import("main.zig");
const gfx = @import("gfx.zig");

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
var paint_shaders: [2]?gfx.PreviewPaint = @splat(null);
var paint: ?gfx.PreviewPaint = null;
var glass_shader: ?rl.Shader = null;
var glass_view: c_int = 0;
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

    if (!theme.settled()) return;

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
                scene(loaded, target.?, yaw, true, 1.08);
                target_ready = true;
            }

            return;
        }

        const class = vehicle.specs[w.kind].class;
        var warmed: usize = 0;
        for (vehicle.specs, 0..) |spec, i| {
            if (spec.class != class) continue;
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

pub fn thumb(kind: usize) ?rl.Texture2D {
    if (thumbs[kind]) |t| return t;

    if (tried[kind] or budget == 0) return null;

    tried[kind] = true;
    budget -= 1;

    var sub: [128]u8 = undefined;
    var buf: [640]u8 = undefined;
    const name = std.fmt.bufPrint(&sub, "ui/vehicles/{s}.png", .{vehicleart.heroes[kind].dir}) catch return null;
    const path = assets.file(&buf, name);

    if (!assets.exists(path)) return null;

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
    paint = null;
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

    for (&paint_shaders) |*p| {
        if (p.*) |sh| rl.UnloadShader(sh.shader);
        p.* = null;
    }
    paint = null;

    if (glass_shader) |s| rl.UnloadShader(s);

    glass_shader = null;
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
            if (glass_shader == null and art.models[loaded].?.glass != null) {
                prepareGlass();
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
    const flat = meshNormalsOnly(kind, "body", ha.shine) and meshNormalsOnly(kind, "wheel", ha.wheel_shine) and meshNormalsOnly(kind, "wheelR", ha.rear_shine);
    const slot = &paint_shaders[@intFromBool(flat)];
    if (slot.* == null) slot.* = gfx.PreviewPaint.init(flat);
    paint = slot.*;
}

fn prepareShader() void {
    const sh = icons.loadShader();
    shader = sh;
    view_loc = rl.GetShaderLocation(sh, "viewDir");
    rim_loc = rl.GetShaderLocation(sh, "rimColor");
}

const platform_circle = blk: {
    var points: [49][2]f32 = undefined;
    for (0..48) |i| {
        const angle = @as(f32, @floatFromInt(i)) * (2 * std.math.pi / 48.0);
        points[i] = .{ @cos(angle), @sin(angle) };
    }
    points[48] = points[0];
    break :blk points;
};

fn stageVertex(x: f32, y: f32, z: f32, color: rl.Color) void {
    rlgl.rlColor4ub(color.r, color.g, color.b, 255);
    rlgl.rlVertex3f(x, y, z);
}

// The old top tier used 256 triangles, including an underside hidden by the
// lower platform. Its new 240 triangles include a soft chassis contact patch.
fn platformTop(radius: f32, spec: vehicle.Spec) void {
    const y = -0.005;
    const inner_x = @min(radius * 0.78, spec.width * 0.52);
    const inner_z = @min(radius * 0.83, spec.length * 0.34);
    const shadow = theme.mix(kit.navy, rl.BLACK, 0.56);
    const penumbra = theme.mix(kit.navy, kit.raised, 0.14);
    const edge = theme.mix(kit.raised, kit.muted, 0.12);
    rlgl.rlBegin(rlgl.RL_TRIANGLES);
    for (platform_circle[0..48], platform_circle[1..]) |a, b| {
        stageVertex(0, y, 0, shadow);
        stageVertex(b[0] * inner_x, y, b[1] * inner_z, penumbra);
        stageVertex(a[0] * inner_x, y, a[1] * inner_z, penumbra);

        stageVertex(a[0] * inner_x, y, a[1] * inner_z, penumbra);
        stageVertex(b[0] * inner_x, y, b[1] * inner_z, penumbra);
        stageVertex(b[0] * radius, y, b[1] * radius, edge);
        stageVertex(a[0] * inner_x, y, a[1] * inner_z, penumbra);
        stageVertex(b[0] * radius, y, b[1] * radius, edge);
        stageVertex(a[0] * radius, y, a[1] * radius, edge);

        stageVertex(a[0] * radius, y, a[1] * radius, edge);
        stageVertex(b[0] * radius, y, b[1] * radius, edge);
        stageVertex(b[0] * radius, -0.05, b[1] * radius, kit.navy);
        stageVertex(a[0] * radius, y, a[1] * radius, edge);
        stageVertex(b[0] * radius, -0.05, b[1] * radius, kit.navy);
        stageVertex(a[0] * radius, -0.05, a[1] * radius, kit.navy);
    }
    rlgl.rlEnd();
}

fn scene(kind: usize, to: rl.RenderTexture2D, angle: f32, floor: bool, fill: f32) void {
    const ha = art.models[kind] orelse return;
    const h = vehicleart.heroes[kind];
    const s = vehicle.specs[kind];

    if (shader == null) prepareShader();

    const aspect = @as(f32, @floatFromInt(to.texture.width)) / @as(f32, @floatFromInt(to.texture.height));
    const half = @tan(fovy * std.math.pi / 360);
    const wide = if (floor) 0.5 * @sqrt(s.length * s.length + s.width * s.width) else 0.5 * (s.length * @abs(@sin(angle)) + s.width * @abs(@cos(angle)));
    const tall = @max(s.height, if (s.class == .bike) @as(f32, 1.25) else 0) * 0.5 + @sin(pitch) * wide * 0.7;
    const distance = @max(wide / (half * aspect), tall / half) / fill + wide * 0.5;
    const aim = vec(0, s.height * (if (floor) @as(f32, 0.28) else 0.46), 0);
    const back = vec(@sin(angle) * @cos(pitch), @sin(pitch), @cos(angle) * @cos(pitch));
    const eye = aim.add(back.scale(distance));
    const cam: rl.Camera3D = .{
        .position = .{ .x = eye.x, .y = eye.y, .z = eye.z },
        .target = .{ .x = aim.x, .y = aim.y, .z = aim.z },
        .up = .{ .x = 0, .y = 1, .z = 0 },
        .fovy = fovy,
        .projection = rl.CAMERA_PERSPECTIVE,
    };
    const look = back.neg();
    const direction = [3]f32{ look.x, look.y, look.z };
    const rim = [3]f32{ 0.24, 0.25, 0.26 };

    rl.SetShaderValue(shader.?, view_loc, &direction, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(shader.?, rim_loc, &rim, rl.SHADER_UNIFORM_VEC3);

    rl.BeginTextureMode(to);
    rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 0 });
    rl.BeginMode3D(cam);
    rlgl.rlEnableDepthTest();

    if (floor) {
        const reach = wide * 0.96;

        rl.DrawCylinder(.{ .x = 0, .y = -0.11, .z = 0 }, reach, reach, 0.04, 64, theme.mix(kit.line, kit.muted, 0.22));
        rl.DrawCylinder(.{ .x = 0, .y = -0.08, .z = 0 }, reach * 0.92, reach * 0.92, 0.04, 64, kit.navy);
        platformTop(reach * 0.82, s);
        rlgl.rlDrawRenderBatchActive();
    }

    rlgl.rlDisableBackfaceCulling();
    if (paint) |material| material.begin(eye, vehicleart.finishes[kind]);
    part(ha.body, mesh.transform(vec(0, -h.ground, 0), mesh.Basis.world, h.scale), ha.shine);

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

    if (paint != null) gfx.PreviewPaint.end();

    if (ha.glass) |g| {
        rlgl.rlDisableDepthMask();
        drawGlass(g, mesh.transform(vec(0, -h.ground, 0), mesh.Basis.world, h.scale), &direction);
        rlgl.rlEnableDepthMask();
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rl.EndMode3D();
    app.dropDepth(false);
    rl.EndTextureMode();
}

fn prepareGlass() void {
    const sh = icons.loadCarGlassShader();
    glass_shader = sh;
    glass_view = rl.GetShaderLocation(sh, "viewDir");
}

fn drawGlass(model: rl.Model, transform: rl.Matrix, direction: *const [3]f32) void {
    if (glass_shader == null) prepareGlass();

    const sh = glass_shader.?;
    rl.SetShaderValue(sh, glass_view, direction, rl.SHADER_UNIFORM_VEC3);

    for (0..@intCast(model.meshCount)) |i| {
        var material = model.materials[@intCast(model.meshMaterial[i])];
        material.shader = sh;
        rl.DrawMesh(model.meshes[i], material, transform);
    }
}

fn part(model: rl.Model, transform: rl.Matrix, maps: ?gfx.CarMaps) void {
    for (0..@intCast(model.meshCount)) |k| {
        var m = model.materials[@intCast(model.meshMaterial[k])];

        m.shader = shader.?;

        if (maps) |cm| {
            if (paint) |material| {
                if (vehicleart.shine_on) {
                    m.shader = material.shader;
                    m.maps[rl.MATERIAL_MAP_METALNESS].texture = cm.maskFor(model.meshMaterial[k]);
                    m.maps[rl.MATERIAL_MAP_NORMAL].texture = cm.normal;
                }
            }
        }
        rl.DrawMesh(model.meshes[k], m, transform);
    }
}

fn prepareTarget(r: rl.Rectangle) bool {
    const w: c_int = @intFromFloat(@min(1280, r.width * (if (assets.mobile) @as(f32, 1) else 1.5)));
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
        scene(loaded, target.?, yaw, true, 1.08);
        target_ready = true;
    }

    if (!target_ready) return picture(kind, r, alpha * 0.9);

    const tex = target.?.texture;
    const src: rl.Rectangle = .{ .x = 0, .y = 0, .width = @floatFromInt(tex.width), .height = -@as(f32, @floatFromInt(tex.height)) };

    rl.DrawTexturePro(tex, src, r, .{ .x = 0, .y = 0 }, 0, theme.fade(rl.WHITE, alpha));
}

pub fn bake(dir: []const u8) void {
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

        scene(kind, to, if (bike) 1.2 else 0.78, false, 0.94);

        var image = rl.LoadImageFromTexture(to.texture);

        defer rl.UnloadImage(image);

        rl.ImageFlipVertical(&image);

        const path = std.fmt.bufPrintSentinel(&out, "{s}/{s}.png", .{ dir, vehicleart.heroes[kind].dir }, 0) catch continue;

        _ = rl.ExportImage(image, path.ptr);
    }

    drop();
}
