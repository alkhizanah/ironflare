const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const rlgl = @import("rlgl");
const soldier = @import("soldier.zig");
const gunart = @import("gunart.zig");
const ahead_files = @import("ahead.zig");
const assets = @import("assets.zig");
const game_mod = @import("game.zig");
const theme = @import("theme.zig");
const app = @import("main.zig");
const settings = @import("settings.zig");
const pack = @import("pack.zig");
const vram = @import("vram.zig");
const plate = @import("plate.zig");
const ride = @import("ride.zig");
const homeview = @import("homeview.zig");
const kit_ui = @import("kit.zig");
const diorama = @import("diorama.zig");
const render = @import("render.zig");
const menushadow = @import("menushadow.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;

pub const backdrop = theme.navy;
pub const studio_color = kit_ui.navy;

pub var visible = false;
pub var turning = false;
pub var drag_yaw: f32 = 0;
pub var screenshot_turn: ?f32 = null;
pub var static_scene = false;
pub var scenic = false;
pub var closeup = true;
pub var spot: ?homeview.Stand = null;
pub var behind: ?*const fn () void = null;
pub var x_frac: f32 = 0.56;
pub var top_px: f32 = 0;
pub var bottom_px: f32 = 0;
pub var arsenal: game_mod.Arsenal = .{};

var floor: ?rl.Mesh = null;
var lamps: ?rl.Mesh = null;
var loaded = false;
var time: f32 = 0;
var turn: f32 = 0;
var grab: ?f32 = null;
var spin_rate: f32 = 0;
var idle: f32 = 0;
pub var area: rl.Rectangle = .{ .x = 0, .y = 0, .width = 0, .height = 0 };

const tall: f32 = 2.1;
const dist: f32 = 60.5;
const lift: f32 = 11;
const lamp_turns = [_]f32{ -0.66, 0.66 };
const stand: f32 = 0.06;
const model_height: f32 = 1.86;
const home_share: f32 = 0.755;

pub fn weapon() u8 {
    return if (arsenal.slots[0]) |held| held.weapon else 0;
}

pub fn weaponName() [:0]const u8 {
    return shared.weapons.specs[weapon()].name;
}

var char_buf: [1024]u8 = undefined;
var gun_buf: [1024]u8 = undefined;
var char_path: [:0]const u8 = "";
var tried: [shared.weapons.count]bool = @splat(false);
var settled: f32 = 0;

pub fn prefetch() void {
    if (char_path.len == 0) char_path = assets.file(&char_buf, "characters/soldier.glb");

    if (app.kept_rig == null) soldier.prefetchAnims(char_path);
}

pub fn preload() void {
    if (char_path.len == 0) char_path = assets.file(&char_buf, "characters/soldier.glb");

    if (app.kept_rig == null) app.kept_rig = soldier.Rig.loadOnly(char_path, settings.character);

    if (app.kept_kit == null) app.kept_kit = soldier.Kit.build();

    if (app.kept_arts == null) app.kept_arts = @splat(.{});
}

pub fn finishArts(dir: []const u8) void {
    defer vram.free();

    if (app.kept_arts == null) {
        vram.hold();
        app.kept_arts = gunart.loadAll(dir);

        return;
    }

    const arts = &app.kept_arts.?;

    for (0..shared.weapons.count) |i| {
        if (arts[i].body == null and !tried[i]) {
            if (gunart.tick) |t| t();

            vram.hold();
            gunart.loadWeapon(dir, arts, i);
        }
    }

    gunart.loadOptics(dir);
}

pub fn weaponArt(index: u8) ?gunart.Art {
    if (app.kept_arts == null) return null;
    const arts = &app.kept_arts.?;
    if (arts[index].body == null and !tried[index]) {
        tried[index] = true;
        gunart.loadWeapon(assets.dir(&gun_buf, "guns"), arts, index);
    }
    return if (arts[index].body != null) arts[index] else null;
}

var asked: [shared.weapons.count]bool = @splat(false);
var asked_looks = false;
var asked_optics = false;

pub fn ready(index: usize) bool {
    if (tried[index] or (app.kept_arts != null and app.kept_arts.?[index].body != null)) return true;

    const name = shared.weapons.specs[index].name;

    if (!asked[index]) {
        asked[index] = true;
        ahead_files.start("gun {s}", .{name});
    }

    return ahead_files.settled("gun {s}", .{name});
}

fn loadNext() bool {
    const rig = &app.kept_rig.?;
    const arts = &app.kept_arts.?;

    if (!asked_looks) {
        asked_looks = true;
        soldier.Rig.startLooks(rig.looks_loaded);
    }

    if (!rig.nextLookReady()) return false;

    if (rig.looksLeft()) vram.hold();
    if (rig.loadMoreLooks(char_path)) return true;

    var pending: usize = 0;

    for (0..shared.weapons.count) |i| {
        if (tried[i]) continue;

        if (!ready(i)) {
            pending += 1;

            if (pending == in_flight) return false;

            continue;
        }

        tried[i] = true;

        if (arts[i].body != null) continue;

        vram.hold();
        gunart.loadWeapon(assets.dir(&gun_buf, "guns"), arts, i);

        return true;
    }

    if (pending > 0) return false;

    if (gunart.optics_loaded) {
        vram.free();

        return false;
    }

    if (!asked_optics) {
        asked_optics = true;
        ahead_files.start("optics", .{});
    }

    if (!ahead_files.settled("optics", .{})) return false;

    gunart.stepOptics(assets.dir(&gun_buf, "guns"));

    if (gunart.optics_loaded) pack.release();

    return true;
}

const in_flight = if (assets.mobile) 2 else 4;
var quiet: f32 = 0;
var pumped_at: f32 = 0;

fn pump(dt: f32) void {
    settled += dt;
    quiet = if (theme.pointer.down or theme.pointer.pressed) 0 else quiet + dt;

    if (settled < 3 or quiet < 2 or settled - pumped_at < 0.12) return;

    if (loadNext()) pumped_at = settled;
}

pub fn control(dt: f32, active: bool, nudge: f32) void {
    const pointer = theme.pointer;

    if (active and pointer.pressed and pointer.over(area)) {
        grab = pointer.at.x;
        spin_rate = 0;
        idle = 0;
    }

    if (grab) |from| {
        const step = (pointer.at.x - from) * 0.01;

        drag_yaw += step;
        spin_rate += (step / @max(dt, 0.001) - spin_rate) * 0.5;
        grab = if (active and pointer.down) pointer.at.x else null;
        idle = 0;

        return;
    }

    if (active and nudge != 0) {
        spin_rate = nudge * 3;
        idle = 0;
    }

    drag_yaw += spin_rate * dt;
    spin_rate *= @exp(-dt * 3.5);
    idle += dt;

    if (idle > 4 and @abs(spin_rate) < 0.05) {
        const turns = std.math.tau;
        const home = @round(drag_yaw / turns) * turns;

        drag_yaw += (home - drag_yaw) * @min(1, dt * 1.2);
    }
}

// The upper disc rotates with the operator. Use the old cap budget to carry
// contact colour around each planted boot; its underside is inside the plinth.
fn turntable(b: *mesh.Builder) void {
    const bottom: Vec3 = .{ .y = -0.1 };
    const top: Vec3 = .{ .y = stand };
    const up = Vec3{ .y = 1 };
    const color = [3]u8{ kit_ui.line.r, kit_ui.line.g, kit_ui.line.b };
    const contact = [3]u8{ color[0] / 2, color[1] / 2, color[2] / 2 };
    const soles = planted(top, 0);
    for (soles, [_]f32{ 1, -1 }) |sole, side| {
        // Each half-disc closes along the centre diameter.
        for (0..17) |i| {
            const a = @as(f32, @floatFromInt(i)) * std.math.pi / 16;
            const next = @as(f32, @floatFromInt((i + 1) % 17)) * std.math.pi / 16;
            const d0 = Vec3{ .x = side * @sin(a), .z = @cos(a) };
            const d1 = Vec3{ .x = side * @sin(next), .z = @cos(next) };
            const p0 = top.add(d0.scale(0.55));
            const p1 = top.add(d1.scale(0.55));
            const v0 = p0.sub(sole).normalize();
            const v1 = p1.sub(sole).normalize();
            const q0 = sole.add(.{ .x = v0.x * 0.16, .z = v0.z * 0.24 });
            const q1 = sole.add(.{ .x = v1.x * 0.16, .z = v1.z * 0.24 });
            b.smoothTri(.{ sole, q0, q1 }, @splat(up), .{ contact, color, color });
            b.flat(q0, p0, p1, up);
            b.flat(q0, p1, q1, up);
            if (i == 16) continue;
            const b0 = bottom.add(d0.scale(0.55));
            const b1 = bottom.add(d1.scale(0.55));
            b.tri(b0, b1, p1, d0, d1, d1, d0.add(d1));
            b.tri(b0, p1, p0, d0, d1, d0, d0.add(d1));
        }
    }
}

pub fn load(r: *gfx.Renderer) void {
    if (loaded) return;

    loaded = true;

    // Prepare the held weapon while the animation worker is still running.
    if (app.kept_arts == null) app.kept_arts = @splat(.{});
    const first = weapon();

    if (app.kept_arts.?[first].body == null) gunart.loadWeapon(assets.dir(&gun_buf, "guns"), &app.kept_arts.?, first);

    tried[first] = true;
    preload();
    r.enableSkinning(&app.kept_rig.?.model);

    var b: mesh.Builder = .{};

    b.style = .{ .color = .{ kit_ui.slab.r, kit_ui.slab.g, kit_ui.slab.b } };
    b.cylinder(.{ .y = -0.1 }, .{ .y = stand - 0.02 }, 0.64, 48, true);
    b.style = .{ .color = .{ kit_ui.line.r, kit_ui.line.g, kit_ui.line.b } };
    turntable(&b);
    floor = b.finish();

    var glow: mesh.Builder = .{};

    glow.style = .{ .color = .{ kit_ui.yellow.r, kit_ui.yellow.g, kit_ui.yellow.b }, .glow = 230 };

    for (lamp_turns) |turned| {
        const side = Basis.yawed(turned);

        glow.box(side.z.scale(0.642).add(.{ .y = -0.025 }), side, .{ .x = 0.115, .y = 0.012, .z = 0.006 });
    }

    lamps = glow.finish();
}

fn spin(p: Vec3, angle: f32) rl.Vector3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return .{ .x = p.x * c + p.z * s, .y = p.y, .z = -p.x * s + p.z * c };
}

const View = struct {
    camera: rl.Camera3D,
    feet: f32,
    facing: f32,
    focus: f32,
    azimuth: f32 = 0,
};

fn studio(r: *const gfx.Renderer, w: f32, h: f32) View {
    const room = @max(h * 0.4, h - top_px - bottom_px);
    const span = tall * h / room;
    const fovy = std.math.radiansToDegrees(2 * std.math.atan(span / (2 * dist)));
    const look_y = tall - (h / 2 - top_px) * span / h;
    const shift = -(x_frac - 0.5) * span * (w / h);
    const azimuth = std.math.atan2(r.sun_dir.x, r.sun_dir.z) - 0.6;

    return .{
        .camera = .{
            .position = spin(.{ .x = shift, .y = look_y + lift, .z = dist }, azimuth),
            .target = spin(.{ .x = shift, .y = look_y, .z = 0 }, azimuth),
            .up = .{ .x = 0, .y = 1, .z = 0 },
            .fovy = fovy,
            .projection = rl.CAMERA_PERSPECTIVE,
        },
        .feet = stand,
        .facing = azimuth + std.math.atan2(shift, dist) + 0.45,
        .focus = x_frac,
        .azimuth = azimuth,
    };
}

pub fn standing() homeview.Stand {
    if (spot) |at| return at;
    if (closeup) return homeview.stand();

    const v = theme.screenView();
    const inset = theme.safeInsets();
    const scale = @min(v.h / 1022, v.w / (1022 * 4.0 / 3.0));
    const tall_px = 1022 * scale;
    const top = @max(0, (v.h - tall_px) / 2);
    const free = v.w - inset[2] - 609 * scale - inset[0];

    return .{
        .feet = .{ .x = inset[0] + std.math.clamp(free * 0.53, tall_px * 0.30, tall_px * 0.66), .y = top + 866 * scale },
        .height = tall_px * home_share,
    };
}

pub fn scene(w: f32, h: f32) rl.Rectangle {
    if (closeup and spot == null) return plate.place(w, h, homeview.plateAnchor(w, h), plate.yard);

    const at = standing();

    if (spot != null) return plate.around(w, h, at.feet, at.height / home_share, plate.street);
    return plate.place(w, h, at.feet, plate.street);
}

fn outdoors(w: f32, h: f32) View {
    const at = standing();
    const focal = plate.focal * scene(w, h).height;
    const away = focal * model_height / at.height;
    const feet = at.feet;
    const below = std.math.atan((feet.y - h / 2) / focal);
    const down = if (closeup and spot == null) plate.yard.pitch else plate.street.footAngle() - below;
    const eye = away * @tan(below + down);
    const shift = (w / 2 - feet.x) * away / focal;
    const settled_shift = (w / 2 - at.feet.x) * away / focal;

    return .{
        .camera = .{
            .position = .{ .x = shift, .y = eye, .z = away },
            .target = .{ .x = shift, .y = eye - away * @tan(down), .z = 0 },
            .up = .{ .x = 0, .y = 1, .z = 0 },
            .fovy = std.math.radiansToDegrees(2 * std.math.atan(h / (2 * focal))),
            .projection = rl.CAMERA_PERSPECTIVE,
        },
        .feet = 0.045,
        .facing = std.math.atan2(settled_shift, away) + @as(f32, if (closeup) 0.61 else 0.45),
        .focus = at.feet.x / w,
    };
}

fn feetInView(cam: rl.Camera3D) Vec3 {
    const pos: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const ahead = (Vec3{ .x = cam.target.x - pos.x, .y = cam.target.y - pos.y, .z = cam.target.z - pos.z }).normalize();
    const right = ahead.cross(.{ .y = 1 }).normalize();
    const up = right.cross(ahead);
    const rel = pos.neg();

    return .{ .x = rel.dot(right), .y = rel.dot(up), .z = rel.dot(ahead) };
}

const stance_feet = [2]rl.Vector3{ .{ .x = 0.34, .y = 0, .z = 0.07 }, .{ .x = -0.32, .y = 0, .z = -0.06 } };
const gun_aim: Vec3 = .{ .x = 0.73, .y = -0.40, .z = 0.55 };

const Carry = struct {
    stance: ride.Ready,
    grip: Vec3,
    aim: Vec3,
};

fn carry(rig: *const soldier.Rig, which: u8) Carry {
    const spec = shared.weapons.specs[which];
    const center = soldier.chestAt(rig, time);
    const chest: Vec3 = .{ .x = center.x, .y = center.y, .z = center.z };
    const aim = switch (spec.class) {
        .pistol => Vec3{ .x = 0.31, .y = -0.64, .z = 0.67 },
        .melee => Vec3{ .x = -0.44, .y = -0.82, .z = 0.36 },
        .launcher => Vec3{ .x = 0.79, .y = -0.18, .z = 0.58 },
        else => gun_aim,
    };
    const breath = @sin(time * std.math.tau / 4.2);
    const settle = std.math.tanh(2.2 * @sin(time * std.math.tau / 14));
    const scan = std.math.tanh(1.8 * @sin(time * std.math.tau / 18 + 0.6));
    var grip: Vec3 = chest.add(.{ .x = -0.145 + 0.006 * settle, .y = -0.160 + 0.006 * breath, .z = 0.335 });
    if (spec.class == .melee) grip = chest.add(.{ .x = -0.29, .y = -0.46, .z = 0.18 });

    var stance = ride.Ready{
        .drop = 0.03 - 0.006 * breath,
        .feet = stance_feet,
        .toes = .{ 0.55, -0.3 },
        .head = 0.04 + 0.125 * scan,
        .shift = 0.014 * settle,
        .breath = 0.03 * breath,
        .lean = 0.012 * settle,
    };
    if (closeup) {
        stance.head += 0.14;
        stance.lean += 0.037;
        stance.breath -= 0.014;
    }
    return .{ .grip = grip, .aim = aim, .stance = stance };
}

fn planted(pos: Vec3, yaw: f32) [2]Vec3 {
    const basis = Basis.yawed(yaw);
    var out: [2]Vec3 = @splat(pos);

    for (&out, stance_feet) |*at, foot| at.* = pos.add(basis.x.scale(foot.x * soldier.scale)).add(basis.z.scale((foot.z + 0.04) * soldier.scale));

    return out;
}

const daylight = (Vec3{ .x = -0.50, .y = 0.46, .z = 0.73 }).normalize();

fn golden() bool {
    return scenic and closeup and spot == null;
}

fn showcase(azimuth: f32) gfx.Stage {
    const basis = Basis.yawed(azimuth);

    if (golden()) return .{
        .dir = daylight,
        .key = .{ 1.92, 1.66, 1.36 },
        .sky = .{ 0.33, 0.33, 0.44 },
        .ground = .{ 0.19, 0.17, 0.14 },
        .fill = .{ 0.17, 0.20, 0.26 },
        .fill_dir = (Vec3{ .x = 0.8, .y = 0.2, .z = 0.55 }).normalize(),
        .rim = .{ 0.10, 0.115, 0.14 },
        .wrap = 0.12,
    };

    return .{
        .dir = basis.x.scale(-0.765).add(.{ .y = 0.613 }).add(basis.z.scale(0.195)).normalize(),
        .key = .{ 1.44, 1.35, 1.21 },
        .sky = .{ 0.2, 0.225, 0.275 },
        .ground = .{ 0.075, 0.07, 0.075 },
        .fill = .{ 0.11, 0.12, 0.16 },
        .fill_dir = basis.x.scale(0.8).add(.{ .y = 0.1 }).add(basis.z.scale(0.5)).normalize(),
        .rim = .{ 0.055, 0.057, 0.068 },
        .wrap = 0.2,
    };
}

fn dusk(r: *gfx.Renderer) void {
    r.fog = 0;

    if (golden()) {
        r.sun_dir = daylight;
        r.sun_light = .{ 1.12, 1.05, 0.94 };
        r.sky_fill = .{ 0.36, 0.41, 0.50 };
        r.ground_fill = .{ 0.24, 0.22, 0.19 };

        return;
    }

    r.sun_dir = (Vec3{ .x = -0.765, .y = 0.613, .z = 0.195 }).normalize();
    r.sun_light = .{ 0.80, 0.77, 0.77 };
    r.sky_fill = .{ 0.27, 0.29, 0.35 };
    r.ground_fill = .{ 0.14, 0.14, 0.17 };
}

pub fn draw(r: *gfx.Renderer, clock: f32, dt: f32) void {
    if (!visible) return;

    load(r);

    if (app.kept_rig == null or app.kept_arts == null) return;

    app.kept_rig.?.loadLookAt(char_path, settings.character);

    const wanted = weapon();

    _ = weaponArt(wanted);

    const rig = &app.kept_rig.?;
    const arts = &app.kept_arts.?;
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const outside = scenic;

    const view = if (outside) outdoors(w, h) else studio(r, w, h);
    const mouse = rl.GetMousePosition();
    const want = std.math.clamp((mouse.x / @max(w, 1) - view.focus) * 0.9, -0.45, 0.45);

    time += dt;
    turn += (want - turn) * @min(1, dt * 3);

    const yaw = view.facing + (screenshot_turn orelse drag_yaw + (if (turning) 0.61 * @sin(time * 0.5) else turn + 0.05 * @sin(time * 0.6)));
    const before = r.*;

    if (screenshot_turn != null) time = 1;
    const held = carry(rig, weapon());

    if (outside) {
        if (!static_scene) diorama.draw(r, scene(w, h), feetInView(view.camera), clock, dt);
        menushadow.steady = golden();
        menushadow.draw(rig, view.camera, .{ .y = view.feet }, yaw, held.aim.normalize(), showcase(view.azimuth).dir, .{});
        rlgl.rlDrawRenderBatchActive();
        dusk(r);
    } else {
        r.fog = 0;
    }

    if (!outside) {
        rl.ClearBackground(studio_color);

        if (behind) |paint| paint();

        rlgl.rlDrawRenderBatchActive();
    }

    r.haze = 0;
    r.keep_color = true;
    r.stage = showcase(view.azimuth);
    r.begin(view.camera, clock);
    r.ambientBoost(1);
    r.setSurface(.{ .roughness = 0.9, .metallic = 0 });

    if (!outside) if (floor) |f| r.draw(f, mesh.transform(.{}, Basis.yawed(yaw), 1), false);
    if (!outside) if (lamps) |f| r.draw(f, mesh.transform(.{}, Basis.yawed(view.azimuth), 1), false);

    // The skinned shader already supplies a grazing highlight. A second
    // additive draw of the coarse body exposes its silhouette on the full rig.
    if (render.skip & 32 == 0) soldier.drawReady(r, rig, arts, settings.character, settings.outfit(), .{ .y = view.feet }, yaw, time, held.stance, weapon(), held.grip, held.aim, .{ .x = view.camera.position.x, .y = view.camera.position.y, .z = view.camera.position.z }, if (outside and !golden()) .{ 0.92, 0.80, 0.72 } else .{ 1, 1, 1 });

    r.setSurface(.{ .roughness = 1, .metallic = 0 });
    r.end();

    r.keep_color = false;
    r.stage = null;
    r.fog = before.fog;
    r.fog_color = before.fog_color;
    r.haze = before.haze;
    r.sun_dir = before.sun_dir;
    r.sun_light = before.sun_light;
    r.sky_fill = before.sky_fill;
    r.ground_fill = before.ground_fill;

    pump(dt);
}
