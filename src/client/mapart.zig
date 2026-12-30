const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const airsea = @import("airsea.zig");
const jetmode = @import("jetmode.zig");
const clouds = @import("clouds.zig");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const render = @import("render.zig");
const models = @import("models.zig");
const propart = @import("propart.zig");
const light = @import("lightbake.zig");
const View = @import("game.zig").View;
const Vec3 = shared.math.Vec3;
const gpa = std.heap.page_allocator;
var props: propart.Props = .{};

fn env(comptime key: [:0]const u8) ?[:0]const u8 {
    return std.mem.span(std.c.getenv(key) orelse return null);
}

fn shadows(r: *gfx.Renderer, ctx: anytype) void {
    render.statics(r, ctx[0], &props, ctx[1]);
}

fn view(eye: Vec3, dir: Vec3) View {
    const right = Vec3.cross(.{ .y = 1 }, dir).normalize();
    return .{ .eye = eye, .forward = dir, .right = right, .up = dir.cross(right), .muzzle = eye };
}

fn vector(p: Vec3) rl.Vector3 {
    return .{ .x = p.x, .y = p.y, .z = p.z };
}

fn capture(r: *gfx.Renderer, set: models.Scenery, spec: []const u8, path: [:0]const u8) !void {
    var fields = std.mem.splitScalar(u8, spec, ',');
    var values: [5]f32 = undefined;
    for (&values) |*f| f.* = try std.fmt.parseFloat(f32, fields.next() orelse return error.MissingCameraField);
    const x, const y, const z, const yaw, const pitch = values;
    const eye: Vec3 = .{ .x = x, .y = @max(y, shared.terrain.height(x, z)) + shared.movement.eye_height, .z = z };
    const v = view(eye, shared.math.lookDir(yaw, pitch));
    const fov = if (env("DF_FOV")) |s| try std.fmt.parseFloat(f32, s) else 65;
    if (!(fov > 0 and fov < 180)) return error.InvalidFov;
    const cam: rl.Camera3D = .{ .position = vector(eye), .target = vector(eye.add(v.forward)), .up = vector(v.up), .fovy = fov, .projection = rl.CAMERA_PERSPECTIVE };
    const w = rl.GetRenderWidth();
    const h = rl.GetRenderHeight();
    const size = [2]f32{ @floatFromInt(w), @floatFromInt(h) };
    const tall = @tan(fov * std.math.pi / 360);
    const sky: clouds.View = .{ .eye = eye, .forward = v.forward, .right = v.forward.cross(v.up), .up = v.up, .wide = tall * size[0] / size[1], .tall = tall };
    r.fxaa = false;
    const frames: usize = if (jetmode.active) 8 else 3;
    for (0..frames) |_| {
        rl.BeginDrawing();
        if (jetmode.active) airsea.prepass(sky, w, h);
        r.begin(cam, 0);
        if (jetmode.active) {
            rlgl.rlDrawRenderBatchActive();
            const project = gfx.eyeProjection(eye);
            airsea.paint(sky, &project, size, 0);
        } else {
            render.sceneryView(r, set, &props, v, true);
        }
        r.end();
        rl.EndDrawing();
    }
    const shot = rl.LoadImageFromScreen();
    defer rl.UnloadImage(shot);
    if (!rl.ExportImage(shot, path.ptr)) return error.ExportFailed;
}

pub fn main() !void {
    const name = env("DF_MAP") orelse return error.MissingMap;
    const map = std.meta.stringToEnum(shared.terrain.Map, name) orelse return error.UnknownMap;
    shared.terrain.current = map;
    shared.terrain.configure();
    const def = shared.maps.current() orelse return error.UnknownMap;
    assets.settle();
    @import("walkcam.zig").lodSwitch();
    @import("strain.zig").configure();
    shared.world.build(gpa);
    defer shared.world.reset(gpa);
    if (env("DF_PVSGEN")) |folder| {
        @import("pvs.zig").generate(folder, name);
        return;
    }
    rl.SetConfigFlags(rl.FLAG_WINDOW_HIDDEN);
    const photo = env("DF_SHOT");
    rl.InitWindow(if (photo != null) 1920 else 640, if (photo != null) 1080 else 360, "Ironflare scenery");
    if (!rl.IsWindowReady()) return error.NoContext;
    defer rl.CloseWindow();
    @import("flora.zig").prepare();
    const racing = @import("race.zig").isRaceMap(map);
    const selected = shared.environment.Id.named(env("DF_TOD") orelse "midday") orelse return error.UnknownEnvironment;
    models.configureWeather(selected);
    var buf: [1024]u8 = undefined;
    if (env("DF_SEENGEN")) |folder| {
        props.load(gpa, assets.dir(&buf, "props"));
        props.bakeSeen(folder);
        return;
    }
    @import("pvs.zig").load(name);
    const set = models.buildScenery();
    var r = gfx.Renderer.init(assets.file(&buf, "sky/sky.hdr"), set.sky);
    r.loadGround(assets.dir(&buf, "textures"));
    r.refine();
    gfx.prepareGrade();
    const snowfield = if (shared.maps.battle.current()) |b| b.look.snowfield else false;
    const surface: ?[:0]const u8 = if (snowfield) "textures/fjord_ground.png" else switch (shared.maps.battle.kin(map)) {
        .desert => "textures/frontier_ground.png",
        .alpine => "textures/alpine_ground.png",
        .construction => "textures/construction_ground.png",
        .islands => "textures/islands_ground.png",
        .japan => "textures/japan_ground.png",
        else => null,
    };
    if (surface) |file| r.useGround(@import("mips.zig").load(assets.file(&buf, file).ptr));
    if (models.groundBake()) models.groundUpload();
    r.setGroundMap(models.ground_map, models.ground_extent);
    if (shared.maps.currentPalette()) |p| r.applyPalette(p);
    if (!racing) r.clearCombatAir();
    r.applyEnvironment(selected);
    r.useMapPrograms(models.ground_map != null);
    if (map == .airspace and photo != null and env("DF_PROBEBAKE") == null) {
        jetmode.active = true;
        defer jetmode.active = false;
        r.static_shadow = false;
        r.dyn_on = false;
        defer airsea.drop();
        if (!airsea.load(gpa, selected, r.sun_dir)) return error.AirspaceLoadFailed;
        return capture(&r, set, env("DF_CAM") orelse return error.NoCamera, photo.?);
    }
    props.load(gpa, assets.dir(&buf, "props"));
    const centre = view(.{ .y = 10 }, .{ .z = 1 });
    if (def.palette.ao > 0) @import("skyao.zig").bake(&r, def.palette.ao, .{ &set, centre }, shadows);
    const span = 2 * (def.play + 10);
    propart.Props.shadow_reach = span * 0.75;
    propart.Props.shadow_bush = span * 0.75;
    r.sizeStatic();
    r.beginFine(.{}, span);
    render.statics(&r, &set, &props, centre);
    props.castExtra(&r, shared.maps.islands.casters());
    props.castExtra(&r, shared.maps.japan.casters());
    @import("raceside.zig").cast(&r);
    r.endFine();
    propart.Props.shadow_reach = 75;
    propart.Props.shadow_bush = 30;
    render.bakeGround(&r);
    light.loadProbes();
    if (env("DF_PROBEBAKE")) |folder| {
        propart.capturing = true;
        light.bakeProbes(&r, set.world, set.backdrop, &props, folder);
    }
    if (photo) |file| {
        @import("snowbake.zig").mirror(&r, set, &props);
        try capture(&r, set, env("DF_CAM") orelse return error.NoCamera, file);
    }
}
