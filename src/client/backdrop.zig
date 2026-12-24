const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const models = @import("models.zig");
const assets = @import("assets.zig");
const pack = @import("pack.zig");
const theme = @import("theme.zig");
const mesh = @import("mesh.zig");
const game = @import("main.zig");
const menustage = @import("menustage.zig");
const plate = @import("plate.zig");
const soldier = @import("soldier.zig");
const mips = @import("mips.zig");
const memlog = @import("memlog.zig");
const programcache = @import("programcache.zig");

const Map = shared.terrain.Map;
const Vec3 = shared.math.Vec3;

const map: Map = .desert;

const Stage = enum { idle, renderer, ground, operator, ready };

var stage: Stage = .idle;
var sky: ?rl.Mesh = null;
var renderer: gfx.Renderer = undefined;
var pristine: gfx.Renderer = undefined;
var previous: Map = .facility;
var facet: f32 = 0;
var clock: f32 = 0;
var shown: f32 = 0;
var frames: u32 = 0;
var ground_path: [1024]u8 = undefined;
var ground_image: rl.Image = std.mem.zeroes(rl.Image);
var ground_job: ?std.Thread = null;
var ground_done = std.atomic.Value(bool).init(false);
pub var reuse: ?gfx.Renderer = null;

pub fn name() [:0]const u8 {
    return if (shared.maps.get(map)) |d| d.name else "";
}

pub fn begin(show_operator: bool) void {
    if (stage != .idle or std.c.getenv("DF_NOBACKDROP") != null) return;

    previous = shared.terrain.current;
    facet = shared.terrain.facet;
    shared.terrain.current = map;
    shared.terrain.configure();
    stage = .renderer;
    shown = 0;

    if (reuse == null) decodeGround();

    // The home plate is static. Present it together with the selected operator
    // on the first swap, and finish the unrelated terrain upload afterwards.
    if (show_operator) {
        step();
        if (ground_job == null and reuse == null) loadGround();
        prepareRenderer();
        loadOperator();
    }
}

fn decodeGround() void {
    var dir: [1024]u8 = undefined;
    const path = gfx.Renderer.groundPath(&ground_path, assets.dir(&dir, "textures"));

    if (path.len == 0 or !assets.exists(path)) return;

    ground_done.store(false, .release);
    ground_job = std.Thread.spawn(.{}, groundWorker, .{path}) catch null;
}

fn groundWorker(path: [:0]const u8) void {
    ground_image = rl.LoadImage(path.ptr);
    ground_done.store(true, .release);
}

pub fn ready() bool {
    return stage == .ready or stage == .idle;
}

fn loadGround() void {
    if (ground_job) |t| {
        t.join();
        ground_job = null;

        if (ground_image.data != null) renderer.useGround(mips.upload(ground_image));

        rl.UnloadImage(ground_image);
        ground_image = std.mem.zeroes(rl.Image);
    } else if (reuse == null) {
        var ground: [1024]u8 = undefined;

        renderer.loadGround(assets.dir(&ground, "textures"));
    }

    memlog.at("backdrop ground");
}

fn prepareRenderer() void {
    pristine = renderer;
    renderer.setGroundMap(null, 0);
    if (shared.maps.get(map)) |d| renderer.applyPalette(d.palette);
    renderer.post = false;
    stage = .operator;
}

fn loadOperator() void {
    menustage.load(&renderer);
    pack.release();
    mesh.releaseScratch();
    memlog.at("backdrop operator");
    stage = .ready;
}

fn step() void {
    switch (stage) {
        .idle => {},
        .ready => {
            if (shown > 0.8) programcache.menu();
            if (ground_job != null and ground_done.load(.acquire)) {
                loadGround();
                pristine.ground_detail = renderer.ground_detail;
            }
        },
        .renderer => {
            var sky_path: [1024]u8 = undefined;

            menustage.prefetch();

            if (sky == null) sky = models.buildSky();

            if (reuse) |r| {
                renderer = r;
                renderer.sky_mesh = sky.?;
            } else {
                renderer = gfx.Renderer.init(assets.file(&sky_path, "sky/sky.hdr"), sky.?);
            }

            memlog.at("backdrop renderer");
            stage = .ground;
        },
        .ground => {
            if (ground_job != null and !ground_done.load(.acquire)) return;

            loadGround();
            prepareRenderer();
        },
        .operator => {
            if (!soldier.animsReady()) return;

            loadOperator();
        },
    }
}

pub fn draw(dt: f32) void {
    rl.ClearBackground(if (menustage.visible) menustage.studio_color else menustage.backdrop);

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());

    if (menustage.scenic) {
        const scene = menustage.scene(w, h);
        if (!menustage.static_scene) {
            plate.draw(scene, 1);
        } else if (menustage.closeup) {
            plate.home(scene, 1);
        } else {
            plate.picture(scene, 1);
        }
    }

    if (stage != .ready) return;

    clock += @min(dt, 0.05);
    shown += @min(dt, 0.05);
    menustage.draw(&renderer, clock, dt);

    if (shown < 0.8 and !menustage.static_scene) {
        const left = 1 - shown / 0.8;

        if (menustage.scenic) {
            plate.draw(menustage.scene(w, h), left * left);
        } else {
            rl.DrawRectangle(0, 0, rl.GetScreenWidth(), rl.GetScreenHeight(), theme.fade(menustage.studio_color, left * left));
        }
    }
}

var opened: f64 = 0;

pub fn open(dt: f32) void {
    opened = rl.GetTime();
    theme.begin(dt);
    rl.BeginDrawing();
    draw(dt);
}

var tour: ?std.mem.TokenIterator(u8, .scalar) = null;
var tour_shown: []const u8 = "";
var tour_age: u32 = 0;

pub fn tourStop() ?[]const u8 {
    const list = std.c.getenv("DF_UITOUR") orelse return null;

    if (tour == null) tour = std.mem.tokenizeScalar(u8, std.mem.span(list), ',');
    if (tour_shown.len > 0) return null;

    tour_shown = tour.?.next() orelse std.c.exit(0);
    tour_age = 0;

    return tour_shown;
}

fn captureTour() void {
    if (tour_shown.len == 0) return;

    tour_age += 1;

    if (tour_age < 90) return;

    const dir = std.c.getenv("DF_UITOUR_DIR") orelse return;
    var buf: [1024]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}{s}.png", .{ std.mem.span(dir), tour_shown }, 0) catch return;

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(path);
    tour_shown = "";
}

fn capture() void {
    captureTour();

    const path = std.c.getenv("DF_UISHOT") orelse return;
    const wanted = if (std.c.getenv("DF_UISHOT_FRAME")) |at| std.fmt.parseInt(u32, std.mem.span(at), 10) catch 300 else 300;

    frames += 1;

    if (frames < @max(1, wanted)) return;

    rlgl.rlDrawRenderBatchActive();
    theme.screenshot(path);
    std.c.exit(0);
}

pub fn close(dt: f32) void {
    capture();

    const drawn = rl.GetTime();

    game.dropDepth(true);
    rl.EndDrawing();
    game.frameStats(dt, @floatCast(drawn - opened), @floatCast(rl.GetTime() - drawn));
    step();
}

pub fn finish() ?gfx.Renderer {
    plate.unload();

    if (stage == .idle) return null;

    if (stage == .ground) {
        loadGround();
        prepareRenderer();
    } else if (stage == .ready and ground_job != null) {
        loadGround();
        pristine.ground_detail = renderer.ground_detail;
    }

    if (ground_job) |t| {
        t.join();
        ground_job = null;
        rl.UnloadImage(ground_image);
        ground_image = std.mem.zeroes(rl.Image);
    }

    const out: ?gfx.Renderer = switch (stage) {
        .operator, .ready => pristine,
        else => null,
    };

    shared.terrain.current = previous;
    shared.terrain.facet = facet;
    stage = .idle;

    return out;
}
