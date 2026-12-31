const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const vehicleart = @import("vehicleart.zig");
const waterfx = @import("waterfx.zig");
const parry = @import("parry.zig");
const courtfx = @import("courtfx.zig");
const robofx = @import("robofx.zig");
const strings = @import("strings.zig");
const feel = @import("feel.zig");
const render = @import("render.zig");
const brawlpose = @import("brawlpose.zig");
const jumppadart = @import("jumppadart.zig");
const speedfeel = @import("speedfeel.zig");
const speedfx = @import("speedfx.zig");
const dronecrash = @import("dronecrash.zig");
const dronemodels = @import("dronemodels.zig");
const boom = @import("boom.zig");
const energy = @import("energy.zig");
const surface = @import("surface.zig");

const Vec3 = shared.math.Vec3;

pub var rocket_smoke = true;

const Jet = struct {
    at: Vec3,
    side: Vec3,
    down: Vec3,
    thrust: f32,
};

var jets: [16]Jet = undefined;
var jet_count: usize = 0;

pub fn resetJetpacks() void {
    jet_count = 0;
}

pub fn jetpack(mount: Vec3, basis: @import("mesh.zig").Basis, thrust: f32) void {
    if (jet_count == jets.len) return;

    jets[jet_count] = .{
        .at = mount.sub(basis.y.scale(0.214)).sub(basis.z.scale(0.146)),
        .side = basis.x,
        .down = basis.y.neg().sub(basis.z.scale(0.22)).normalize(),
        .thrust = thrust,
    };
    jet_count += 1;
}

pub const View = struct {
    right: Vec3,
    up: Vec3,
    eye: Vec3 = .{},
    forward: Vec3 = .{},
    muzzle: Vec3 = .{},

    fn visible(v: View, center: Vec3, radius: f32) bool {
        return !gfx.matchesCullEye(v.eye) or gfx.sphereVisible(center, radius);
    }
};

pub const Fx = struct {
    soft: rl.Texture2D,
    plumes: rl.Texture2D,
    billow: rl.Texture2D,
    mist: rl.Texture2D,
    burnt: rl.Texture2D,
    molten: rl.Texture2D,

    pub fn init() Fx {
        const n = 64;
        const noise = @import("nitrofx.zig").valueNoise;
        var img = rl.GenImageColor(n, n, .{ .r = 255, .g = 255, .b = 255, .a = 0 });
        var y: c_int = 0;

        while (y < n) : (y += 1) {
            var x: c_int = 0;

            while (x < n) : (x += 1) {
                const dx = (@as(f32, @floatFromInt(x)) + 0.5) / n * 2 - 1;
                const dy = (@as(f32, @floatFromInt(y)) + 0.5) / n * 2 - 1;
                const d = @sqrt(dx * dx + dy * dy);
                const wob = 0.74 + 0.26 * (0.65 * noise((dx + 1) * 2, (dy + 1) * 2, 4) + 0.35 * noise((dx + 1) * 4.5, (dy + 1) * 4.5, 9));
                const a = std.math.clamp(1 - d / wob, 0, 1);

                rl.ImageDrawPixel(&img, x, y, .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(a * a * (3 - 2 * a) * 255) });
            }
        }

        const tex = rl.LoadTextureFromImage(img);

        rl.UnloadImage(img);
        rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);

        // A second falloff for fire and soot. Bake the broken edge on
        // the CPU once so the particle pass still samples a single texture.
        var cloud = rl.GenImageColor(n, n, rl.BLANK);
        defer rl.UnloadImage(cloud);
        for (0..n) |j| {
            for (0..n) |i| {
                const u = (@as(f32, @floatFromInt(i)) + 0.5) / n;
                const v = (@as(f32, @floatFromInt(j)) + 0.5) / n;
                const dx = u * 2 - 1;
                const dy = v * 2 - 1;
                const radial = @sqrt(dx * dx + dy * dy);
                const grain = 0.52 * noise(u * 6, v * 6, 6) + 0.31 * noise(u * 13, v * 13, 13) + 0.17 * noise(u * 29, v * 29, 29);
                const edge = std.math.clamp((0.35 + 0.63 * grain - radial) * 3.8, 0, 1);
                const rim = std.math.clamp((1 - radial) * 4.5, 0, 1);
                const density = edge * edge * (3 - 2 * edge) * (0.40 + 0.6 * grain) * rim * rim * (3 - 2 * rim);
                rl.ImageDrawPixel(&cloud, @intCast(i), @intCast(j), .{ .r = 255, .g = 255, .b = 255, .a = byte(density) });
            }
        }
        const billow = rl.LoadTextureFromImage(cloud);
        rl.SetTextureFilter(billow, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(billow, rl.TEXTURE_WRAP_CLAMP);
        return .{ .soft = tex, .plumes = makePlumes(), .billow = billow, .mist = makeMist(), .burnt = makeBurnt(), .molten = makeMolten() };
    }

    pub fn flash(fx: Fx, v: View, g: *const game_mod.Game) void {
        flashAt(fx, v, g, true);
        muzzleSmoke(fx, v, g);
    }

    pub fn bodyFlash(fx: Fx, v: View, g: *const game_mod.Game) void {
        flashAt(fx, v, g, false);
    }

    pub fn draw(fx: Fx, r: *gfx.Renderer, g: *const game_mod.Game, v: View) void {
        if (r.phase == .shadow) return;

        setAir(r.environment.id);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlDisableDepthMask();
        rlgl.rlDisableBackfaceCulling();

        rl.BeginBlendMode(rl.BLEND_ALPHA);
        marks(fx, v, g, false);
        @import("parachute.zig").streaks(v.eye);

        strings.finish(r, v.eye, .beyond);
        courtfx.under(r, fx, v, g);
        strings.finish(r, v.eye, .rest);
        @import("pointshud.zig").ground(g, v.eye);

        var blast = fx;
        blast.soft = fx.billow;
        for (g.explosions.items) |raw| {
            const e = surfaced(raw);

            if (!e.active or e.radius < 0.6 or e.waiting() or boom.takes(e)) continue;

            if (energy.of(e.gun)) |style| if (style.shape != .slug) neonBody(blast, v, e, style);

            var fumes = e;

            if (energy.of(e.gun)) |style| if (style.shape == .slug) {
                fumes.radius *= 0.5;
            };

            if (energy.of(e.gun) == null and !e.fuel) flameBody(blast, v, e);

            smoke(blast, v, fumes, r.sun_dir);

            if (rocket_smoke) debris(blast, v, e);
        }

        if (rocket_smoke) {
            for (g.trails.items) |t| {
                if (t.active) trail(fx, v, t);
            }

            for (g.puffs.items) |p| {
                if (p.active and !p.hot) puffSmoke(fx, v, p);
            }
        }

        dust(fx, v, g);
        robofx.sun = r.sun_dir;
        robofx.solid(fx, v, g);

        staining = true;

        for (g.tracers.items) |t| {
            if (t.active and energy.of(t.gun) != null) tracer(fx, v, t);
        }

        streaming(fx, v, g);
        staining = false;

        if (g.racing and !@import("assets.zig").mobile) breeze(fx, v, g.time);
        @import("roost.zig").draw(fx, v, g);

        if (g.racing) launchSmoke(fx, v) else @import("wheelfx.zig").draw(fx, v, g);

        if (shared.terrain.current == .desert and dust_wet == 1) motes(fx, v, g.time);

        if (!g.racing) drawPlumes(fx, v, g.time);

        rl.EndBlendMode();
        rl.BeginBlendMode(rl.BLEND_ADDITIVE);
        marks(fx, v, g, true);
        courtfx.glow(fx, v, g);
        robofx.glow(fx, v, g);

        for (g.explosions.items) |raw| {
            const e = surfaced(raw);

            if (!e.active or e.waiting()) continue;

            if (energy.of(e.gun)) |style| {
                neon(blast, fx, v, e, style);

                continue;
            }

            if (boom.takes(e)) continue;

            if (e.radius < 0.6) {
                puff(fx, v, e);

                continue;
            }

            fire(blast, fx, v, e);
        }

        for (g.vehicles, 0..) |car, i| {
            if (g.racing or !car.alive()) continue;
            if (!car.twoWheeled() and @import("battle.zig").active()) {
                if (car.exhaust_heat > 0) battleBurn(fx, v, g, car);
                continue;
            }
            if ((!car.boosting and car.boost_start <= 0) or shared.longtravel.is(car.kind)) continue;

            if (!car.twoWheeled()) nitro(fx, v, g, car) else if (!g.racing or !brawlpose.attacking(i)) exhaust(fx, v, g, car);
        }

        if (!g.racing) {
            for (jets[0..jet_count]) |jet| plumeGlow(fx, v, jet);
            @import("robotart.zig").flares(fx, v);
        }

        for (g.tracers.items) |t| {
            if (!t.active) continue;

            tracer(fx, v, t);
        }

        streaming(fx, v, g);

        for (g.impacts.items, 0..) |im, index| {
            if (!im.active or waterfx.wetHit(index) != null) continue;

            hit(fx, v, im);
        }

        for (g.shards.items) |sh| {
            if (!sh.active) continue;

            shatter(fx, v, sh);
        }

        for (g.parry.sparks.items) |s| {
            if (s.active) clash(fx, v, s);
        }

        if (rocket_smoke) {
            for (g.puffs.items) |p| {
                if (p.active and p.hot) puffSmoke(fx, v, p);
            }

            for (g.projectiles.items) |p| {
                if (p.active and p.kind == .rocket) motor(fx, v, p);
            }
        }

        burning(fx, v, g);

        for (g.projectiles.items) |p| {
            if (!p.active or p.kind != .fireball) continue;

            const flick = 1 + @sin(p.spin * 3.1) * 0.12;

            sprite(fx, v, p.pos, 0.9 * flick, .{ 255, 236, 170 }, 1);
            sprite(fx, v, p.pos, 1.5 * flick, .{ 255, 130, 30 }, 0.8);

            for (0..6) |k| {
                const fk: f32 = @floatFromInt(k + 1);
                const back = p.pos.sub(p.heading.scale(0.28 * fk)).add(.{ .y = 0.06 * fk + @sin(p.spin + fk) * 0.05 });
                const t = fk / 6;

                sprite(fx, v, back, (1.2 - t * 0.7) * flick, mix3(.{ 255, 170, 60 }, .{ 200, 40, 10 }, t), 0.7 * (1 - t));
            }
        }

        if (g.racing) brawlpose.draw(fx.soft, v);

        rl.EndBlendMode();

        if (!g.racing) jumppadart.glow(v.eye, g.time);
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthMask();
        rlgl.rlEnableBackfaceCulling();
    }

    pub fn droneParts(fx: Fx, r: *gfx.Renderer, v: View) void {
        if (r.phase == .shadow) return;

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlDisableDepthMask();
        rlgl.rlDisableBackfaceCulling();
        rl.BeginBlendMode(rl.BLEND_ALPHA);
        propDiscs();
        rl.EndBlendMode();
        rl.BeginBlendMode(rl.BLEND_ADDITIVE);
        crashSparks(fx, v);
        rl.EndBlendMode();
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthMask();
        rlgl.rlEnableBackfaceCulling();
    }
};

// Build a small, cyclic sheet once. The shock cells stay locked to the
// nozzle while the hot shear layer rolls downstream. No particle history.
const plume_frames = 12;
const plume_width = 32;
const plume_height = 96;

fn byte(x: f32) u8 {
    return @intFromFloat(std.math.clamp(x, 0, 1) * 255 + 0.5);
}

fn makePlumes() rl.Texture2D {
    var img = rl.GenImageColor(plume_frames * plume_width, plume_height, rl.BLANK);
    defer rl.UnloadImage(img);
    for (0..plume_frames) |frame| {
        const phase = @as(f32, @floatFromInt(frame)) * (std.math.tau / @as(f32, plume_frames));
        for (0..plume_height) |j| {
            const t = (@as(f32, @floatFromInt(j)) + 0.5) / plume_height;
            const tail = 1 - t;
            const roll = @sin(22 * t - phase) + 0.46 * @sin(47 * t - 2 * phase + 1.7);
            const axis = t * t * (0.19 * roll + 0.12 * @sin(11 * t - phase));
            const shock = @cos(t * (32 + 19 * t) + 0.16 * roll);
            const radius = 0.40 * (1 - 0.62 * t) * (0.86 + 0.14 * @min(1, t * 9)) + 0.05 * shock * tail;
            for (0..plume_width) |i| {
                const x = (@as(f32, @floatFromInt(i)) + 0.5) * (2.0 / @as(f32, plume_width)) - 1;
                const ripple = @sin(15 * x + 38 * t - phase * 2) * @sin(7 * x - 17 * t + phase);
                const r = @abs(x - axis + t * 0.115 * ripple) / radius;
                const beam = @max(0, 1 - r * r);
                const hot = std.math.clamp(beam * (0.92 - 1.3 * t + 0.19 * shock) + t * 0.22 * ripple, 0, 1);
                const blue = @max(0, 1 - t * 4.7);
                const edge = @max(0, 1 - @abs(x) * 1.1);
                const wisps = @max(0, 1 - r * 0.65 + t * (0.29 * roll + 0.21 * ripple));
                const root = std.math.clamp(t * 26 - (1 - beam) * 0.6, 0, 1);
                const alpha = (beam * 0.72 + wisps * 0.44) * tail * @sqrt(tail) * @min(1, edge * 2.2) * root;
                rl.ImageDrawPixel(&img, @intCast(frame * plume_width + i), @intCast(j), .{
                    .r = byte(1 - blue * (0.84 - hot * 0.48)),
                    .g = byte(0.25 + hot * 0.72 + blue * 0.24),
                    .b = byte(0.035 + hot * hot * 0.64 + blue),
                    .a = byte(alpha),
                });
            }
        }
    }
    const texture = rl.LoadTextureFromImage(img);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
    return texture;
}

// Give the plume a visible colour even against a sunlit wall. All packs
// share this texture and batch. The additive pass only supplies the bloom.
fn surfaced(e: game_mod.Explosion) game_mod.Explosion {
    var shown = e;

    if (e.frag) {
        shown.radius = boom.fragSize(e.radius);
        shown.total = 0.56;
        shown.life = shown.total - (e.total - e.life);
        shown.active = e.active and shown.life > 0;
    }

    if (e.active) if (shared.terrain.waterSurface(e.pos.x, e.pos.z)) |level| {
        shown.pos.y = @max(e.pos.y, level);
    };

    return shown;
}

fn makeMolten() rl.Texture2D {
    const n = 256;
    const noise = @import("nitrofx.zig").valueNoise;
    var image = rl.GenImageColor(n, n, rl.BLANK);
    defer rl.UnloadImage(image);

    for (0..n) |j| {
        for (0..n) |i| {
            const u = (@as(f32, @floatFromInt(i)) + 0.5) / n;
            const w = (@as(f32, @floatFromInt(j)) + 0.5) / n;
            const x = u * 2 - 1;
            const y = w * 2 - 1;
            const away = @sqrt(x * x + y * y);
            const bend = (noise(u * 7, w * 7, 7) - 0.5) * 0.11 * away;
            const turn = std.math.atan2(y, x) / std.math.tau + 0.5 + bend + 1;
            const spoke = noise((turn - @floor(turn)) * 23, 1.5, 23);
            const fork = noise((turn - @floor(turn)) * 47, 3.5, 47);
            const crack = @max(std.math.clamp(1 - @abs(spoke - 0.5) * (9 + away * 26), 0, 1), 0.7 * std.math.clamp(1 - @abs(fork - 0.5) * (14 + away * 34), 0, 1));
            const reach = ease((0.62 + 0.3 * noise((turn - @floor(turn)) * 13, 5.5, 13) - away) / 0.5);
            const pool = @exp(-away * away * 26);
            const warm = 0.2 * ease((0.6 - away) / 0.6);
            const bead = 0.6 * ease((noise(u * 41, w * 41, 41) - 0.72) / 0.12) * ease((0.7 - away) / 0.5);

            rl.ImageDrawPixel(&image, @intCast(i), @intCast(j), .{ .r = 255, .g = 255, .b = 255, .a = byte(@min(1, pool + warm + crack * reach * 0.9 + bead)) });
        }
    }

    const tex = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);

    return tex;
}

fn strikeTexel(kind: surface.Material, x: f32, y: f32) rl.Color {
    const noise = @import("nitrofx.zig").valueNoise;
    const u = x * 0.5 + 0.5;
    const v = y * 0.5 + 0.5;
    const r = @sqrt(x * x + y * y);
    const fade = ease((0.96 - r) * 6);
    const grain = noise(31 * u, 31 * v, 31);
    const grit = noise(11 * u, 11 * v, 11);
    const chip = r + 0.14 * (grit - 0.5) + 0.065 * (grain - 0.5);
    const core = ease((0.19 - chip) * 22);

    switch (kind) {
        .glass => {
            const angle = std.math.atan2(y, x) / std.math.tau + 0.5;
            const arm = angle * 9 + 0.65 * noise(angle * 9, 0.5, 9);
            const reach = 0.52 + 0.42 * noise(angle * 9, 4.5, 9);
            const cut = arm + (grit - 0.5) * 0.18 + (grain - 0.5) * 0.05;
            const line = ease(1 - @abs(cut - @round(cut)) * (6 + 32 * r));
            const fork = cut + 1.3 * @max(0, r - 0.35);
            const vein = ease(1 - @abs(fork - @round(fork)) * (9 + 32 * r));
            const web = ease(1 - @abs(chip - 0.27) * 37) * ease((grit - 0.28) * 5);
            const cracks = @max(line, @max(vein * 0.66, web * 0.72)) * ease((reach - r) * 8);
            const ice = @max(cracks, core * (0.25 + 0.72 * grain));
            return .{ .r = 183, .g = 226, .b = 238, .a = byte(ice * fade * 0.91) };
        },
        .wood => {
            const fiber = noise(48 * u, 4 * v, 48);
            const split = @abs(x + 0.045 * (grit - 0.5)) + 0.18 * @abs(y);
            const tear = ease((0.17 + 0.15 * fiber - split) * 16) * ease((0.46 + 0.43 * fiber - @abs(y)) * 8);
            const light = (0.62 + 0.31 * fiber) * (1 - 0.88 * core);
            return .{ .r = byte(light), .g = byte(0.71 * light), .b = byte(0.43 * light), .a = byte(@max(core, tear * (0.45 + 0.54 * fiber)) * fade) };
        },
        .metal => {
            const bevel = ease(1 - @abs(chip - 0.23) * 14);
            const flash = bevel * (0.12 + 0.75 * ease(0.5 + 2.8 * y - x));
            const light = 0.095 + flash;
            return .{ .r = byte(light), .g = byte(light * 0.98), .b = byte(light * 0.92), .a = byte(@max(core, @max(bevel * 0.91, 0.38 * ease((0.52 - chip) * 4))) * fade) };
        },
        .concrete => {
            const grit_edge = ease((0.47 + 0.48 * (grit - 0.5) + 0.23 * (grain - 0.5) - r) * 16);
            const light = (0.32 + 0.46 * grain + 0.13 * grit) * (1 - 0.84 * core);
            return .{ .r = byte(light), .g = byte(light * 0.94), .b = byte(light * 0.84), .a = byte(@max(core, grit_edge * (0.32 + 0.59 * grain)) * fade) };
        },
    }
}

fn makeBurnt() rl.Texture2D {
    const n = 256;
    const noise = @import("nitrofx.zig").valueNoise;
    var image = rl.GenImageColor(n * 2, n, rl.BLANK);
    defer rl.UnloadImage(image);

    for (0..n) |j| {
        for (0..n * 2) |i| {
            if (i < n) {
                const side = n / 2;
                const kind: surface.Material = @fromBackingInt(@as(u2, @intCast(i / side + 2 * (j / side))));
                const x = (@as(f32, @floatFromInt(i % side)) + 0.5) * (@as(f32, 2.0) / side) - 1;
                const y = (@as(f32, @floatFromInt(j % side)) + 0.5) * (@as(f32, 2.0) / side) - 1;

                rl.ImageDrawPixel(&image, @intCast(i), @intCast(j), strikeTexel(kind, x, y));
                continue;
            }

            const u = (@as(f32, @floatFromInt(i % n)) + 0.5) / n;
            const w = (@as(f32, @floatFromInt(j)) + 0.5) / n;
            const x = u * 2 - 1;
            const y = w * 2 - 1;
            const away = @sqrt(x * x + y * y);
            const turn = std.math.atan2(y, x) / std.math.tau + 0.5;
            const grain = noise(u * 11, w * 11, 11) * 0.45 + noise(u * 29, w * 29, 29) * 0.35 + noise(u * 61, w * 61, 61) * 0.2;
            const rays = noise(turn * 9, 2.5, 9) * 0.4 + noise(turn * 27, 0.5, 27) * 0.35 + noise(turn * 71, 4.5, 71) * 0.25;
            const rest = std.math.clamp((0.98 - away) * 8, 0, 1);

            const core = ease((0.62 - away + (grain - 0.5) * 0.35) / 0.42);
            const spray = std.math.clamp((0.35 + 0.85 * rays - away) / 0.5, 0, 1) * (0.25 + 1.1 * rays) * (0.35 + 0.9 * grain);
            const soot = @min(0.94, @max(core * (0.62 + 0.45 * grain), spray));
            const shade = 0.02 + 0.13 * away * grain;

            rl.ImageDrawPixel(&image, @intCast(i), @intCast(j), .{ .r = byte(shade), .g = byte(shade * 0.88), .b = byte(shade * 0.76), .a = byte(soot * rest) });
        }
    }

    var tex = rl.LoadTextureFromImage(image);

    rl.GenTextureMipmaps(&tex);
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);

    return tex;
}

const mark_far: f32 = 75;
const peel_far: f32 = 45;

fn marks(fx: Fx, v: View, g: *const game_mod.Game, glow: bool) void {
    if (!glow and !g.racing) surface.follow();

    for (g.marks.items) |m| {
        if (!m.active or m.raw or m.life > m.total) continue;

        const to = m.pos.sub(v.eye);
        const away = to.length();

        if (away > mark_far or to.dot(v.forward) < -m.size or to.dot(m.normal) > (if (m.big) away * 0.5 else 0)) continue;

        const age = m.total - m.life;
        const seen = ease((mark_far - away) / 25);

        if (!glow) {
            singe(fx, m, v.eye, away, @splat(255), @min(1, m.life / 4) * seen * (if (m.big) @as(f32, 0.92) else 0.95));

            continue;
        }

        const style = energy.of(m.gun) orelse continue;
        const cooling: f32 = if (m.big) 1.6 else 1.3;

        if (age < cooling) {
            const heat = 1 - age / cooling;
            const spot: Fx = .{ .soft = fx.soft, .plumes = fx.plumes, .billow = fx.billow, .mist = fx.mist, .burnt = fx.molten, .molten = fx.molten };

            var hot = m;

            if (m.big) hot.size *= 0.6;

            singe(spot, hot, v.eye, away, style.edge, heat * heat * seen * (if (m.big) @as(f32, 0.7) else 0.9));
        }
    }
}

fn singe(fx: Fx, m: game_mod.Mark, eye: Vec3, away: f32, col: [3]f32, alpha: f32) void {
    if (alpha <= 0.003) return;

    const n = m.normal;
    const side = m.axes();
    const count = m.across();
    const peel = if (away < peel_far) m.skin() else null;
    const near: f32 = if (peel != null) 0.015 else if (m.big) 0.1 else 0.002;
    const closer = 1 - @min(0.6, (near + 0.004 * away) / @max(0.1, away));
    const lift = n.scale(if (m.big) 0.006 + 0.001 * away else 0.001 + 0.0003 * away);
    const whole = fx.burnt.id == fx.molten.id;
    const tile = @backingInt(m.material);
    const uv: [4]f32 = if (whole) .{ 0, 0, 1, 1 } else if (m.big) .{ 0.5, 0, 0.5, 1 } else .{ if (tile & 1 != 0) 0.25 else 0, if (tile & 2 != 0) 0.5 else 0, 0.25, 0.5 };
    const sheet: Sheet = .{ .size = m.size, .uv = uv, .base = eye.add(m.pos.add(lift).sub(eye).scale(closer)), .side = .{ side[0].scale(closer), side[1].scale(closer) }, .normal = n.scale(closer), .reach = m.reach(), .col = .{ @intFromFloat(col[0]), @intFromFloat(col[1]), @intFromFloat(col[2]) }, .alpha = std.math.clamp(alpha, 0, 1) * 255 };

    rlgl.rlSetTexture(fx.burnt.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    if (peel) |quads| {
        for (quads) |quad| {
            for (quad) |spot| sheet.put(spot);
        }
    } else for (0..count - 1) |j| {
        for (0..count - 1) |i| {
            for ([_]usize{ j * count + i, j * count + i + 1, (j + 1) * count + i + 1, (j + 1) * count + i }) |k| sheet.put(m.spots[k]);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

const Sheet = struct {
    size: f32,
    uv: [4]f32,
    base: Vec3,
    side: [2]Vec3,
    normal: Vec3,
    reach: f32,
    col: [3]u8,
    alpha: f32,

    fn put(s: Sheet, spot: [3]f16) void {
        const at = s.base.add(s.side[0].scale(spot[0])).add(s.side[1].scale(spot[1])).add(s.normal.scale(spot[2]));
        const fade = std.math.clamp(2 - 2 * @abs(spot[2]) / s.reach, 0, 1);

        rlgl.rlColor4ub(s.col[0], s.col[1], s.col[2], @intFromFloat(s.alpha * fade));
        rlgl.rlTexCoord2f(s.uv[0] + (spot[0] / s.size + 0.5) * s.uv[2], s.uv[1] + (spot[1] / s.size + 0.5) * s.uv[3]);
        rlgl.rlVertex3f(at.x, at.y, at.z);
    }
};

fn makeMist() rl.Texture2D {
    const n = 64;
    var image = rl.GenImageColor(n, n, rl.BLANK);
    defer rl.UnloadImage(image);

    for (0..n) |j| {
        for (0..n) |i| {
            const u = (@as(f32, @floatFromInt(i)) + 0.5) / n * 2 - 1;
            const v = (@as(f32, @floatFromInt(j)) + 0.5) / n * 2 - 1;
            const m = @import("nitrofx.zig").mistAt(u, v);
            const shade = byte(m[1]);

            rl.ImageDrawPixel(&image, @intCast(i), @intCast(j), .{ .r = shade, .g = shade, .b = shade, .a = byte(m[0]) });
        }
    }

    const texture = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);

    return texture;
}

fn drawPlumes(fx: Fx, v: View, time: f32) void {
    if (jet_count == 0) return;
    rlgl.rlSetTexture(fx.plumes.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    for (jets[0..jet_count], 0..) |jet, index| {
        if (!v.visible(jet.at, 0.6 + jet.thrust * 1.1)) continue;
        const normal = jet.down.cross(v.eye.sub(jet.at));
        const side = if (normal.dot(normal) < 0.0001) jet.side else normal.normalize();
        for ([_]f32{ -1, 1 }) |sign| {
            const clock = time * 32 + sign * 2 + @as(f32, @floatFromInt(index)) * 5;
            const frame = @floor(@mod(clock, @as(f32, plume_frames)));
            const u = (frame + 0.5 / @as(f32, plume_width)) / plume_frames;
            const end_u = (frame + 1 - 0.5 / @as(f32, plume_width)) / plume_frames;
            const root = jet.at.add(jet.side.scale(sign * 0.150));
            const scale = jet.thrust * (0.97 + 0.055 * @sin(clock) + 0.035 * @sin(clock * 1.63));
            const tip = root.add(jet.down.scale(0.18 + 0.91 * scale)).add(jet.side.scale(0.035 * sign * scale));
            const mouth = root.sub(jet.down.scale(0.075));
            const a = mouth.sub(side.scale(0.117));
            const b = mouth.add(side.scale(0.117));
            const c = tip.add(side.scale(0.115));
            const d = tip.sub(side.scale(0.115));
            rlgl.rlColor4ub(255, 255, 255, byte(jet.thrust));
            rlgl.rlTexCoord2f(u, 0.5 / @as(f32, plume_height));
            rlgl.rlVertex3f(a.x, a.y, a.z);
            rlgl.rlTexCoord2f(end_u, 0.5 / @as(f32, plume_height));
            rlgl.rlVertex3f(b.x, b.y, b.z);
            rlgl.rlTexCoord2f(end_u, 1 - 0.5 / @as(f32, plume_height));
            rlgl.rlVertex3f(c.x, c.y, c.z);
            rlgl.rlTexCoord2f(u, 1 - 0.5 / @as(f32, plume_height));
            rlgl.rlVertex3f(d.x, d.y, d.z);
        }
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn plumeGlow(fx: Fx, v: View, jet: Jet) void {
    for ([_]f32{ -1, 1 }) |sign| {
        const start = jet.at.add(jet.side.scale(sign * 0.150));
        const end = start.add(jet.down.scale(0.16 + 0.60 * jet.thrust));
        ribbon(fx, v, start, end, 0.17, 0.2, .{ 255, 126, 42 }, 0.22 * jet.thrust, 0);
        sprite(fx, v, start.add(jet.down.scale(0.033)), 0.17, .{ 96, 160, 255 }, 0.42 * jet.thrust);
    }
}

fn exhaust(fx: Fx, v: View, g: *const game_mod.Game, car: shared.vehicle.Vehicle) void {
    if (!car.boosting) return;

    const s = car.spec();
    const basis = vehicleart.bodyBasis(car);
    const pos = car.prev.lerp(car.pos, g.accumulator / shared.movement.dt);
    const back = basis.z.neg();
    const tip = pos.add(basis.x.scale(s.width * 0.18)).add(basis.y.scale(s.height * 0.34)).add(back.scale(s.length * 0.47));

    for (0..6) |k| {
        const fk: f32 = @floatFromInt(k);
        const u = fk / 6;
        const flick = 0.75 + 0.25 * @sin(g.time * 63 + fk * 2.3);
        const at = tip.add(back.scale(u * 0.42 * flick));
        const size = (0.11 - u * 0.08) * flick;

        sprite(fx, v, at, size * 1.5, mix3(.{ 255, 150, 40 }, .{ 190, 40, 10 }, u), 0.5 * (1 - u));
        sprite(fx, v, at, size * 0.7, mix3(.{ 190, 215, 255 }, .{ 255, 190, 80 }, @min(1, u * 2)), 0.9 * (1 - u));
    }
}

fn battleBurn(fx: Fx, v: View, g: *const game_mod.Game, car: shared.vehicle.Vehicle) void {
    const distance = car.pos.distance(v.eye);
    if (distance > 115 or !v.visible(car.pos, 5)) return;

    const shell = vehicleart.shellPose(car, g.accumulator / shared.movement.dt);
    // Keep the stock boost plume on the road, but anchor both effects to
    // the sprung body and the real outlets throughout the transition.
    const water = shared.math.clamp01(car.marine.progress);
    const heat = car.exhaust_heat;
    const quad = @import("nitrofx.zig").battleSocket(car.kind, 2, shell.pos, shell.basis) != null;
    const length = (0.43 + 0.56 * shared.math.clamp01(@abs(car.speed) / 57)) * heat;
    const close = distance < 28;
    const blue = [3]f32{ 32, 93, 255 };
    const ice = [3]f32{ 144, 226, 255 };

    for (0..4) |i| {
        const socket = @import("nitrofx.zig").battleSocket(car.kind, i, shell.pos, shell.basis) orelse break;
        const tip = socket.tip;
        const phase = @as(f32, @floatFromInt(i)) * 2.71;
        const pulse = 0.94 + 0.058 * @sin(g.time * 41 + phase) + 0.039 * @sin(g.time * 73 - phase);
        // A chain of point sprites separates into dots on narrow four-pipe
        // exhausts. Stretch the soft texture along the outlet axis instead.
        const road = 1 - water;
        const size = std.math.lerp(if (quad) @as(f32, 0.35) else 0.65, 0.37, water);
        const road_len = (0.8 + @min(1.6, @abs(car.speed) / 25)) * 1.1 * size * heat;
        const span = std.math.lerp(road_len, length, water);
        const tail = tip.add(socket.way.scale(span * pulse)).add(shell.basis.y.scale(0.021 * heat * @sin(g.time * 24 + phase)));
        sprite(fx, v, tip, 0.34 * size, ice, heat * 0.87);
        ribbon(fx, v, tip, tail, (0.42 + road * 0.25) * size, 0.014, mix3(blue, .{ 70, 140, 255 }, road), heat * 0.81, 0);
        if (!close) continue;

        sprite(fx, v, tip.add(socket.way.scale(0.2 * road * size)), (0.81 + 0.79 * road) * size, blue, 0.25 * heat);
        sprite(fx, v, tip.add(socket.way.scale(0.025)), 0.235 * size, .{ 245, 253, 255 }, heat);
        ribbon(fx, v, tip, tip.lerp(tail, 0.75), (0.227 + 0.18 * road) * size, 0.012, ice, 0.78 * heat, 0);
        ribbon(fx, v, tip, tip.lerp(tail, 0.44), 0.114 * size, 0.005, .{ 235, 251, 255 }, heat * 0.75, 0);
        if (road > 0 and car.boost_start > 0) {
            const b = car.boost_start / 0.35;
            sprite(fx, v, tip.add(socket.way.scale(0.3 * size)), ((1 - b) * 2.6 + 0.6) * size, .{ 120, 190, 255 }, b * 0.8 * road * heat);
            sprite(fx, v, tip, ((1 - b) * 1.2 + 0.4) * size, .{ 240, 248, 255 }, b * road * heat);
        }
        if (water == 0) continue;
        const age = @mod(g.time * 3.6 + phase, 1.0);
        if (age > 0.38) {
            const mote = tip.lerp(tail, 0.47 + age).add(shell.basis.x.scale(0.055 * @sin(phase + age))).add(shell.basis.y.scale(0.11 * age * age));
            sprite(fx, v, mote, 0.027, ice, heat * water * (1 - age));
        }
    }
}

fn nitro(fx: Fx, v: View, g: *const game_mod.Game, car: shared.vehicle.Vehicle) void {
    const s = car.spec();
    const basis = vehicleart.bodyBasis(car);
    const alpha = g.accumulator / shared.movement.dt;
    const pos = car.prev.lerp(car.pos, alpha);
    const back = basis.z.neg();
    const pipes = [_]f32{ -0.22, 0.22 };
    const y = s.height * 0.3;
    const speed = @abs(car.speed);
    const stretch = 0.8 + @min(1.6, speed / 25);
    const t = g.time;

    for (pipes, 0..) |side, pi| {
        const fp: f32 = @floatFromInt(pi);
        const tip = pos.add(basis.x.scale(side * s.width * 0.5)).add(basis.y.scale(y)).add(back.scale(s.length * 0.5));

        if (car.boosting) {
            for (0..9) |k| {
                const fk: f32 = @floatFromInt(k);
                const u = fk / 9;
                const flick = 0.82 + 0.18 * @sin(t * 57 + fk * 1.9 + fp * 3);
                const at = tip.add(back.scale(u * 1.1 * stretch)).add(basis.y.scale(@sin(t * 31 + fk) * 0.02));
                const size = (0.42 - u * 0.3) * flick;
                const core = 1 - u;

                sprite(fx, v, at, size * 1.7, mix3(.{ 70, 140, 255 }, .{ 30, 60, 200 }, u), 0.55 * core);
                sprite(fx, v, at, size, mix3(.{ 235, 245, 255 }, .{ 120, 190, 255 }, @min(1, u * 1.6)), 0.95 * core);
            }

            sprite(fx, v, tip.add(back.scale(0.2)), 1.6, .{ 80, 150, 255 }, 0.28);
        }

        if (car.boost_start > 0) {
            const b = car.boost_start / 0.35;

            sprite(fx, v, tip.add(back.scale(0.3)), (1 - b) * 2.6 + 0.6, .{ 120, 190, 255 }, b * 0.8);
            sprite(fx, v, tip, (1 - b) * 1.2 + 0.4, .{ 240, 248, 255 }, b);
        }
    }
}

fn hash(seed: f32, i: f32) f32 {
    const s = @sin(seed * 12.9898 + i * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn dir(seed: f32, i: f32) Vec3 {
    const a = hash(seed, i) * std.math.tau;
    const y = hash(seed, i + 17.3) * 1.4 - 0.25;
    const c = @sqrt(@max(0, 1 - @min(y * y, 1)));

    return .{ .x = @cos(a) * c, .y = y, .z = @sin(a) * c };
}

fn mix3(a: [3]f32, b: [3]f32, t: f32) [3]f32 {
    return .{ a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t };
}

fn ramp(t: f32) [3]f32 {
    if (t < 0.15) return mix3(.{ 255, 250, 225 }, .{ 255, 210, 110 }, t / 0.15);

    if (t < 0.45) return mix3(.{ 255, 210, 110 }, .{ 250, 120, 30 }, (t - 0.15) / 0.3);

    return mix3(.{ 250, 120, 30 }, .{ 120, 24, 8 }, @min(1, (t - 0.45) / 0.55));
}

pub fn sprite(fx: Fx, v: View, at: Vec3, size: f32, col: [3]f32, alpha: f32) void {
    if (alpha <= 0.003 or size <= 0 or !v.visible(at, size * 0.71)) return;

    const rx = v.right.scale(size * 0.5);
    const uy = v.up.scale(size * 0.5);
    const a = at.sub(rx).sub(uy);
    const b = at.add(rx).sub(uy);
    const c = at.add(rx).add(uy);
    const d = at.sub(rx).add(uy);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(@intFromFloat(@min(255, col[0])), @intFromFloat(@min(255, col[1])), @intFromFloat(@min(255, col[2])), @intFromFloat(std.math.clamp(alpha, 0, 1) * 255));
    rlgl.rlTexCoord2f(0, 1);
    rlgl.rlVertex3f(a.x, a.y, a.z);
    rlgl.rlTexCoord2f(1, 1);
    rlgl.rlVertex3f(b.x, b.y, b.z);
    rlgl.rlTexCoord2f(1, 0);
    rlgl.rlVertex3f(c.x, c.y, c.z);
    rlgl.rlTexCoord2f(0, 0);
    rlgl.rlVertex3f(d.x, d.y, d.z);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn propDiscs() void {
    for (dronemodels.drawn[0..dronemodels.drawn_count]) |d| {
        var discs: [dronemodels.max_hubs]dronemodels.Prop = undefined;
        const n = dronemodels.props(d, &discs);

        if (d.whirl < 0.1) continue;

        for (discs[0..n], 0..) |p, i| {
            const turn = if (i % 3 == 0) d.spin else -d.spin;
            const rx = p.b.x.scale(@cos(turn)).add(p.b.z.scale(-@sin(turn)));
            const rz = p.b.x.scale(@sin(turn)).add(p.b.z.scale(@cos(turn)));
            const a = p.at.sub(rx.scale(p.r)).sub(rz.scale(p.r));
            const b = p.at.add(rx.scale(p.r)).sub(rz.scale(p.r));
            const c = p.at.add(rx.scale(p.r)).add(rz.scale(p.r));
            const e = p.at.sub(rx.scale(p.r)).add(rz.scale(p.r));

            rlgl.rlSetTexture(dronecrash.whirlTexture(d.mounted).id);
            rlgl.rlBegin(rlgl.RL_QUADS);
            rlgl.rlColor4ub(255, 255, 255, byte(@min(1, d.whirl * 1.4)));
            rlgl.rlTexCoord2f(0, 1);
            rlgl.rlVertex3f(a.x, a.y, a.z);
            rlgl.rlTexCoord2f(1, 1);
            rlgl.rlVertex3f(b.x, b.y, b.z);
            rlgl.rlTexCoord2f(1, 0);
            rlgl.rlVertex3f(c.x, c.y, c.z);
            rlgl.rlTexCoord2f(0, 0);
            rlgl.rlVertex3f(e.x, e.y, e.z);
            rlgl.rlEnd();
            rlgl.rlSetTexture(0);
        }
    }
}

fn crashSparks(fx: Fx, v: View) void {
    for (&dronecrash.sparks) |*s| {
        if (s.life <= 0) continue;

        const hot = std.math.clamp(s.life / s.total, 0, 1);

        streak(fx, v, s.pos, s.pos.sub(s.vel.scale(0.035)), 0.035, .{ 255, 150 + 90 * hot, 60 + 140 * hot * hot }, hot);
    }

    dronemodels.drawn_count = 0;
}

fn grounded(fx: Fx, v: View, at: Vec3, size: f32, col: [3]f32, alpha: f32, floor: f32) void {
    const reach = size * 0.5 * v.up.y;

    if (reach < 0.05 or at.y - reach >= floor) return sprite(fx, v, at, size, col, alpha);

    if (alpha <= 0.003 or !v.visible(at, size * 0.71)) return;

    const rx = v.right.scale(size * 0.5);
    const uy = v.up.scale(size * 0.5);
    const cut = @min((floor - at.y) / reach, 0.6);
    const low = at.add(uy.scale(cut));
    const full = @min(cut + 0.55, 0.95);
    const mid = at.add(uy.scale(full));
    const top = at.add(uy);
    const a: u8 = @intFromFloat(std.math.clamp(alpha, 0, 1) * 255);
    const r: u8 = @intFromFloat(@min(255, col[0]));
    const g: u8 = @intFromFloat(@min(255, col[1]));
    const b: u8 = @intFromFloat(@min(255, col[2]));

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    band(low, mid, rx, cut, full, .{ r, g, b, 0 }, .{ r, g, b, a });
    band(mid, top, rx, full, 1, .{ r, g, b, a }, .{ r, g, b, a });
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn band(lo: Vec3, hi: Vec3, rx: Vec3, s0: f32, s1: f32, c0: [4]u8, c1: [4]u8) void {
    const t0 = (1 - s0) * 0.5;
    const t1 = (1 - s1) * 0.5;
    const a = lo.sub(rx);
    const b = lo.add(rx);
    const c = hi.add(rx);
    const d = hi.sub(rx);

    rlgl.rlColor4ub(c0[0], c0[1], c0[2], c0[3]);
    rlgl.rlTexCoord2f(0, t0);
    rlgl.rlVertex3f(a.x, a.y, a.z);
    rlgl.rlTexCoord2f(1, t0);
    rlgl.rlVertex3f(b.x, b.y, b.z);
    rlgl.rlColor4ub(c1[0], c1[1], c1[2], c1[3]);
    rlgl.rlTexCoord2f(1, t1);
    rlgl.rlVertex3f(c.x, c.y, c.z);
    rlgl.rlTexCoord2f(0, t1);
    rlgl.rlVertex3f(d.x, d.y, d.z);
}

fn flameBody(fx: Fx, v: View, e: game_mod.Explosion) void {
    const seed = e.pos.x * 0.37 + e.pos.z * 0.61;
    const floor = blastFloor(e);

    for (0..12) |k| {
        const ball = fireball(e, seed, k, floor) orelse return;

        grounded(fx, v, ball.at, ball.size * 1.1, mix3(.{ 236, 122, 34 }, .{ 92, 30, 14 }, ball.age), (1 - ball.age) * 0.7 * nearFade(v, ball.at, ball.size), floor);
    }
}

fn fire(fx: Fx, soft: Fx, v: View, e: game_mod.Explosion) void {
    const t = 1 - e.life / e.total;
    const seed = e.pos.x * 0.37 + e.pos.z * 0.61;
    const r = e.radius;
    // Secondary fuel vents overlap. Only the initial pressure wave gets
    // a flash, a dust ring and fragments.
    if (e.fuel) {
        const ground = blastFloor(e);

        for (0..if (@import("assets.zig").mobile) 4 else 6) |k| {
            const fk: f32 = @floatFromInt(k + 80);
            const d = dir(seed, fk);
            const u = std.math.clamp((t - 0.18 * hash(seed, fk + 1)) * 1.24, 0, 1);
            const heat = 4 * u * (1 - u);
            const spread = r * (0.06 + 0.1 * u);
            const at = e.pos.add(.{ .x = d.x * spread, .y = r * (0.13 * u * u - 0.055), .z = d.z * spread });
            const tip = at.add(.{ .x = d.x * 0.26, .y = r * (0.24 + (0.41 + 0.32 * @abs(d.y)) * heat), .z = d.z * 0.26 });

            for (0..4) |j| {
                const up = (@as(f32, @floatFromInt(j)) + 0.4 * hash(seed, fk + 2)) / 4;
                const sway = @sin(up * 5 + fk * 2.1 + t * 9) * r * 0.05 * up;
                const lick = at.lerp(tip, up).add(.{ .x = sway * d.z, .z = -sway * d.x });
                const size = r * heat * (0.52 - 0.3 * up);

                grounded(fx, v, lick, size, ramp(0.2 + 0.5 * u + 0.25 * up), 0.6 * heat * (1 - 0.85 * up) * nearFade(v, lick, size), ground);
            }
        }

        return;
    }
    const burn = @min(1, t / 0.55);
    const floor = @max(shared.terrain.height(e.pos.x, e.pos.z) + 0.1, e.pos.y - 0.5);

    if (t < 0.12) {
        const size = r * (1 + t * 8);

        grounded(soft, v, e.pos.add(.{ .y = @max(r * 0.2, size * 0.22) }), size, .{ 255, 206, 128 }, (1 - t / 0.12) * (1 - t / 0.12) * 0.7, floor);
    }

    if (burn < 1) {
        for (0..12) |k| {
            const ball = fireball(e, seed, k, floor) orelse break;
            const heart = k < 4;
            const heat = ramp((if (heart) @as(f32, 0.13) else 0.34) + (if (heart) @as(f32, 0.87) else 0.66) * ball.age);

            grounded(fx, v, ball.at, ball.size * (if (heart) @as(f32, 0.62) else 0.92), heat, (1 - ball.age) * (if (heart) @as(f32, 0.46) else 0.24) * nearFade(v, ball.at, ball.size), floor);
        }
    }

    if (t < 0.6) {
        const st = t / 0.6;

        for (0..22) |k| {
            const fk: f32 = @floatFromInt(k + 40);
            const d = dir(seed, fk);
            const travel = Vec3{ .x = d.x, .y = @abs(d.y) * 0.8 + 0.15, .z = d.z };
            const speed = r * (1.5 + hash(seed, fk) * 2.1);
            const at = e.pos.add(travel.scale(speed * st)).add(.{ .y = -4.9 * st * st });

            if (at.y < floor) continue;

            const tail = at.sub(travel.scale(speed).add(.{ .y = -9.8 * st }).scale(@min(st, 0.05)));
            const lit = (1 - st) * nearFade(v, at, 1.2);

            ribbon(soft, v, at, tail, 0.11, 0.03, ramp(0.4 + st * 0.4), 0.8 * lit, 0);
            ribbon(soft, v, at, tail, 0.04, 0.01, ramp(0.05 + st * 0.3), lit, 0);
        }
    }

    if (e.fire) {
        for (0..8) |k| {
            const fk: f32 = @floatFromInt(k + 80);
            const d = dir(seed, fk);
            const lt = @min(1, t / (0.6 + hash(seed, fk) * 0.4));
            const at = e.pos.add(.{ .x = d.x * r * 0.5, .y = r * (0.2 + lt * 1.8), .z = d.z * r * 0.5 });

            sprite(fx, v, at, r * 0.35 * (1 - lt), ramp(0.2 + lt * 0.7), (1 - lt) * 0.9);
        }
    }
}

var air: [3]f32 = @splat(1);
var dust_wet: f32 = 1;

pub fn setAir(id: shared.environment.Id) void {
    air = switch (id) {
        .midday => .{ 1, 1, 1 },
        .dawn => .{ 0.82, 0.76, 0.8 },
        .golden_hour => .{ 0.88, 0.77, 0.7 },
        .overcast => .{ 0.72, 0.73, 0.75 },
        .rainy => .{ 0.55, 0.58, 0.62 },
        .moonlight => .{ 0.5, 0.56, 0.66 },
        .aurora => .{ 0.42, 0.55, 0.59 },
        .galaxy => .{ 0.42, 0.47, 0.58 },
    };
    dust_wet = if (id == .rainy) 0.4 else 1;
}

pub fn inAir(col: [3]f32) [3]f32 {
    return .{ col[0] * air[0], col[1] * air[1], col[2] * air[2] };
}

pub fn dustColor() [3]f32 {
    return switch (shared.terrain.current) {
        .alpine => .{ 201, 211, 218 },
        .islands => .{ 195, 184, 160 },
        .forest, .forest_race, .japan => .{ 146, 138, 113 },
        .construction => .{ 172, 167, 153 },
        .neon => .{ 120, 124, 138 },
        else => .{ 191, 164, 131 },
    };
}

fn smoke(fx: Fx, v: View, e: game_mod.Explosion, sun: Vec3) void {
    const t = 1 - e.life / e.total;
    const seed = e.pos.x * 0.71 + e.pos.z * 0.29 + 3;
    const r = e.radius;

    if (e.fuel) {
        const alpha = t * (1 - t);
        for (0..4) |k| {
            const d = dir(seed, @floatFromInt(k));
            const at = e.pos.add(d.scale(r * 0.23)).add(.{ .y = r * (0.16 + 1.25 * t) });
            const size = r * (0.42 + 0.68 * t);
            sprite(fx, v, at, size, inAir(.{ 54, 48, 43 }), alpha * 1.8 * nearFade(v, at, size));
        }
        return;
    }
    if (t < 0.045) return;

    const st = (t - 0.045) / 0.955;

    for (0..12) |k| {
        const fk: f32 = @floatFromInt(k);
        const d = dir(seed, fk);
        const rise = r * (0.6 + hash(seed, fk + 2.2) * 0.8) * (1 - (1 - st) * (1 - st)) * 1.6;
        const out = r * (0.4 + hash(seed, fk + 7.7) * 0.5) * (0.6 + st * 0.6);
        const at = e.pos.add(.{ .x = d.x * out, .y = rise + r * 0.3, .z = d.z * out });
        const size = r * (0.9 + st * 1.8) * (0.8 + hash(seed, fk + 1.1) * 0.4);
        // Light the existing puffs on the sunward side of the plume;
        // the lower soot stays warm while the dissipating edge picks up skylight.
        const shade = 55 + 20 * st + 22 * @max(0, d.dot(sun));

        sprite(fx, v, at, size, inAir(.{ shade, shade * (0.94 + 0.04 * st), shade * (0.89 + 0.13 * st) }), (1 - st) * (1 - st) * 0.46 * @min(1, st * 6) * nearFade(v, at, size));
    }

    if (st < 0.6) {
        const dust_tint = inAir(dustColor());

        for (0..14) |k| {
            const fk: f32 = @floatFromInt(k);
            const a = fk / 14 * std.math.tau + seed;
            const rr = r * (0.6 + st * 2.4);
            const at = e.pos.add(.{ .x = @cos(a) * rr, .y = 0.25, .z = @sin(a) * rr });
            const k2 = st / 0.6;

            sprite(fx, v, at, r * 0.7 * (0.6 + k2), dust_tint, @min(1, st * 15) * (1 - k2) * 0.45 * dust_wet * nearFade(v, at, r * 0.7 * (0.6 + k2)));
        }
    }
}

fn trailWidth(age: f32) f32 {
    return 0.25 + age * 0.85;
}

fn trailAlpha(age: f32, total: f32) f32 {
    const k = std.math.clamp(1 - age / total, 0, 1);

    return 0.85 * k * std.math.clamp(age * 20 + 0.5, 0, 1);
}

fn waft(at: Vec3, age: f32) Vec3 {
    const w = age * 0.3;

    return at.add(.{ .x = @sin(at.x * 1.7 + at.z * 0.9 + age * 1.3) * w, .y = age * 0.32, .z = @cos(at.z * 1.3 - at.x * 0.7 + age) * w });
}

fn trail(fx: Fx, v: View, t: game_mod.Trail) void {
    const age_b = t.total - t.life;
    const age_a = @min(t.total, age_b + t.gap);
    const a = waft(t.a, age_a);
    const b = waft(t.b, age_b);
    const shade = 232 - @min(1, age_b / t.total) * 50;
    const col = inAir(.{ shade, shade * 0.98, shade * 0.94 });
    const wa = trailWidth(age_a);
    const wb = trailWidth(age_b);
    const alpha_b = trailAlpha(age_b, t.total) * nearFade(v, b, wb);
    const span = b.sub(a);
    const len = span.length();

    if (len < 1e-3) return;

    const facing = @abs(span.scale(1 / len).dot(v.eye.sub(b).normalize()));
    const broad = std.math.clamp((0.97 - facing) / 0.22, 0, 1);

    ribbon(fx, v, a, b, wa, wb, col, trailAlpha(age_a, t.total) * nearFade(v, a, wa) * broad, alpha_b * broad);

    if (facing > 0.7) sprite(fx, v, b, wb * 1.4, col, alpha_b * 0.6 * (facing - 0.7) / 0.3);
}

fn nearFade(v: View, at: Vec3, size: f32) f32 {
    return std.math.clamp((at.distance(v.eye) - size * 0.5 - 0.4) / 2.5, 0, 1);
}

fn ribbon(fx: Fx, v: View, a: Vec3, b: Vec3, wa: f32, wb: f32, col: [3]f32, alpha_a: f32, alpha_b: f32) void {
    const d = b.sub(a);
    const len = d.length();

    if (len < 0.001 or (alpha_a <= 0.003 and alpha_b <= 0.003)) return;
    if (!v.visible(a.lerp(b, 0.5), (len + @max(wa, wb)) * 0.5)) return;

    const along = d.scale(1 / len);
    const side_a = along.cross(v.eye.sub(a)).normalize().scale(wa * 0.5);
    const side_b = along.cross(v.eye.sub(b)).normalize().scale(wb * 0.5);
    const r: u8 = @intFromFloat(@min(255, col[0]));
    const gr: u8 = @intFromFloat(@min(255, col[1]));
    const bl: u8 = @intFromFloat(@min(255, col[2]));
    const ka: u8 = @intFromFloat(std.math.clamp(alpha_a, 0, 1) * 255);
    const kb: u8 = @intFromFloat(std.math.clamp(alpha_b, 0, 1) * 255);
    const p0 = a.sub(side_a);
    const p1 = a.add(side_a);
    const p2 = b.add(side_b);
    const p3 = b.sub(side_b);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(r, gr, bl, ka);
    rlgl.rlTexCoord2f(0.5, 0);
    rlgl.rlVertex3f(p0.x, p0.y, p0.z);
    rlgl.rlTexCoord2f(0.5, 1);
    rlgl.rlVertex3f(p1.x, p1.y, p1.z);
    rlgl.rlColor4ub(r, gr, bl, kb);
    rlgl.rlTexCoord2f(0.5, 1);
    rlgl.rlVertex3f(p2.x, p2.y, p2.z);
    rlgl.rlTexCoord2f(0.5, 0);
    rlgl.rlVertex3f(p3.x, p3.y, p3.z);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn puffSmoke(fx: Fx, v: View, p: game_mod.Puff) void {
    const age = p.total - p.life;
    const k = std.math.clamp(age / p.total, 0, 1);
    const size = p.size + p.grow * age * (1 - k * 0.45);

    if (p.hot) {
        sprite(fx, v, p.pos, size, .{ 255, 190, 110 }, (1 - k) * 0.9);

        return;
    }

    const alpha = p.alpha * (1 - k) * (1 - k) * 0.92 * std.math.clamp(age * 14, 0, 1) * nearFade(v, p.pos, size);
    const seed = p.vel.x * 3.1 + p.total * 17.3;
    const col = inAir(.{ p.shade * p.tint[0], p.shade * p.tint[1], p.shade * p.tint[2] });

    sprite(fx, v, p.pos, size, col, alpha);

    for (0..3) |i| {
        const fi: f32 = @floatFromInt(i);
        const ang = hash(seed, fi) * std.math.tau;
        const out = v.right.scale(@cos(ang)).add(v.up.scale(@sin(ang) * 0.8 + 0.2));
        const lump = size * (0.45 + hash(seed, fi + 3) * 0.2);
        const shade = 0.85 + hash(seed, fi + 6) * 0.3;

        sprite(fx, v, p.pos.add(out.scale(size * (0.22 + 0.18 * k))), lump, .{ col[0] * shade, col[1] * shade, col[2] * shade }, alpha * 0.8);
    }
}

var shot_at: f32 = -10;

fn muzzleSmoke(fx: Fx, v: View, g: *const game_mod.Game) void {
    const a = g.arsenal;
    const spec = a.spec();

    if (spec.class != .launcher or g.scoped()) return;

    if (a.flash > 0) shot_at = g.time;

    const t = (g.time - shot_at) / 1.1;

    if (t < 0 or t >= 1) return;
    const m = v.muzzle;
    const f = v.forward;

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginBlendMode(rl.BLEND_ALPHA);

    if (t < 0.35) {
        const b = t / 0.35;

        for (0..5) |i| {
            const fi: f32 = @floatFromInt(i);
            const reach = (0.05 + fi * 0.07) * (0.4 + b * 1.6);
            const at = m.add(f.scale(reach)).add(v.up.scale(b * 0.06 * fi)).add(v.right.scale((hash(3, fi) - 0.5) * 0.06 * b));

            sprite(fx, v, at, (0.08 + fi * 0.05) * (0.6 + b * 1.4), inAir(.{ 112, 108, 102 }), (1 - b) * (1 - b) * 0.7);
        }
    }

    for (0..3) |i| {
        const fi: f32 = @floatFromInt(i);
        const w = std.math.clamp(t * 3 - fi * 0.15, 0, 1);
        const rise = w * (0.05 + fi * 0.035);
        const curl = @sin(t * 9 + fi * 2.1) * 0.012 * (1 + fi);
        const at = m.add(v.up.scale(rise)).add(v.right.scale(curl)).add(f.scale(0.01 * fi));

        sprite(fx, v, at, 0.05 + w * 0.08 + fi * 0.02, inAir(.{ 168, 164, 158 }), 0.55 * (1 - t) * std.math.clamp(t * 8, 0, 1));
    }

    rl.EndBlendMode();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableDepthMask();
    rlgl.rlEnableBackfaceCulling();
}

fn motor(fx: Fx, v: View, p: game_mod.Projectile) void {
    const back = p.heading.neg();
    const tail = p.shown().add(back.scale(0.38));
    const flick = 0.85 + 0.15 * @sin(p.spin * 7.3) * @cos(p.spin * 3.1);

    if (!p.burning()) {
        sprite(fx, v, tail, 0.35, .{ 255, 170, 80 }, 0.6);

        return;
    }

    const start = std.math.clamp((p.age() - game_mod.rocket_ignite) / 0.08, 0, 1);

    sprite(fx, v, tail, 1.6 * start, .{ 255, 150, 60 }, 0.16);
    streak(fx, v, tail, tail.add(back.scale(0.9 * flick * start)), 0.18 * flick, .{ 255, 150, 50 }, 0.75);
    streak(fx, v, tail, tail.add(back.scale(0.45 * flick * start)), 0.09, .{ 255, 236, 190 }, 0.95);
    sprite(fx, v, tail.add(back.scale(0.08)), 0.5 * flick, .{ 255, 160, 60 }, 0.8);
    sprite(fx, v, tail, 0.22 * flick, .{ 255, 250, 225 }, 1);
}

fn heatOf(style: energy.Style, t: f32) [3]f32 {
    if (t < 0.3) return mix3(style.core, style.edge, t / 0.3);

    return mix3(style.edge, .{ style.edge[0] * 0.42, style.edge[1] * 0.42, style.edge[2] * 0.42 }, (t - 0.3) / 0.7);
}

fn blastFloor(e: game_mod.Explosion) f32 {
    return @max(shared.terrain.height(e.pos.x, e.pos.z) + 0.1, e.pos.y - 0.5);
}

const Ball = struct { at: Vec3, size: f32, age: f32 };

fn fireball(e: game_mod.Explosion, seed: f32, k: usize, floor: f32) ?Ball {
    const burn = (1 - e.life / e.total) / 0.6;

    if (burn >= 1) return null;

    const fk: f32 = @floatFromInt(k);
    const d = dir(seed, fk);
    const speed = 0.55 + hash(seed, fk + 5.1) * 0.6;
    const out = e.radius * speed * (1 - (1 - burn) * (1 - burn) * (1 - burn));
    const at = e.pos.add(d.scale(out)).add(.{ .y = e.radius * burn * burn * 0.9 });
    const age = @min(1, burn / (0.7 + hash(seed, fk + 9.7) * 0.3));
    const size = e.radius * (0.6 + hash(seed, fk + 3.3) * 0.5) * (0.6 + age * 0.9) * (1 - age * age * 0.6);

    return .{ .at = .{ .x = at.x, .y = @max(at.y, floor + size * 0.22), .z = at.z }, .size = size, .age = age };
}

fn neonBody(fx: Fx, v: View, e: game_mod.Explosion, style: energy.Style) void {
    const seed = e.pos.x * 0.37 + e.pos.z * 0.61;
    const floor = blastFloor(e);

    for (0..18) |k| {
        const ball = fireball(e, seed, k, floor) orelse return;

        grounded(fx, v, ball.at, ball.size * 1.1, deep(style.edge), (1 - ball.age) * 0.62 * nearFade(v, ball.at, ball.size), floor);
    }
}

pub fn ring(fx: Fx, v: View, at: Vec3, x: Vec3, y: Vec3, radius: f32, width: f32, col: [3]f32, alpha: f32) void {
    if (alpha <= 0.003) return;

    const count = 48;
    const inner = @max(0, radius - width * 0.5);
    const outer = radius + width * 0.5;
    if (!v.visible(at, outer)) return;
    const gone = nearFade(v, at, outer * 0.5);
    if (gone == 0) return;

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(@intFromFloat(@min(255, col[0])), @intFromFloat(@min(255, col[1])), @intFromFloat(@min(255, col[2])), @intFromFloat(std.math.clamp(alpha * gone, 0, 1) * 255));

    const circle = comptime blk: {
        var points: [count + 1][2]f32 = undefined;
        for (0..count + 1) |i| {
            const angle = @as(f32, @floatFromInt(i)) / count * std.math.tau;
            points[i] = .{ @cos(angle), @sin(angle) };
        }
        break :blk points;
    };
    var previous: [2]Vec3 = undefined;
    for (circle, 0..) |point, i| {
        const next = [2]Vec3{
            at.add(x.scale(point[0] * inner)).add(y.scale(point[1] * inner)),
            at.add(x.scale(point[0] * outer)).add(y.scale(point[1] * outer)),
        };
        if (i > 0) for ([_]Vec3{ previous[0], previous[1], next[1], next[0] }, [_]f32{ 0, 1, 1, 0 }) |p, t| {
            rlgl.rlTexCoord2f(0.5, t);
            rlgl.rlVertex3f(p.x, p.y, p.z);
        };
        previous = next;
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn neon(blast: Fx, fx: Fx, v: View, e: game_mod.Explosion, style: energy.Style) void {
    if (style.shape == .slug) return surge(fx, v, e, style);

    const t = 1 - e.life / e.total;
    const secs = t * e.total;
    const seed = e.pos.x * 0.37 + e.pos.z * 0.61;
    const r = e.radius;
    const floor = blastFloor(e);

    if (t < 0.14) {
        const k = 1 - t / 0.14;
        const size = r * (1.5 + t * 12);
        const at = e.pos.add(.{ .y = @max(r * 0.2, size * 0.22) });

        grounded(fx, v, at, size * 1.5, style.edge, k * k * 0.8, floor);
        grounded(fx, v, at, size * 0.8, style.core, k * k * 0.95, floor);
    }

    for (0..18) |k| {
        const ball = fireball(e, seed, k, floor) orelse break;

        grounded(blast, v, ball.at, ball.size, heatOf(style, ball.age), (1 - ball.age) * 0.6 * nearFade(v, ball.at, ball.size), floor);
    }

    const wave = @min(1, t / 0.42);

    if (wave < 1) {
        const out = 1 - (1 - wave) * (1 - wave) * (1 - wave);
        const left = (1 - wave) * (1 - wave);
        const low: Vec3 = .{ .x = e.pos.x, .y = floor + 0.12, .z = e.pos.z };
        const flat = r * (0.3 + 2.1 * out);
        const tall = r * (0.25 + 1.5 * out);

        if (e.pos.y - floor < r) {
            ring(fx, v, low, .{ .x = 1 }, .{ .z = 1 }, flat, r * 0.62 * (0.35 + left), style.edge, left * 0.55);
            ring(fx, v, low, .{ .x = 1 }, .{ .z = 1 }, flat, r * 0.1, style.core, left * 0.45);
        }

        ring(fx, v, e.pos, v.right, v.up, tall, r * 0.3 * (0.3 + left), style.edge, left * 0.7);
    }

    if (t < 0.4) {
        const beat = @floor(secs * 22);
        const left = 1 - t / 0.4;

        for (0..7) |k| {
            const fk: f32 = @floatFromInt(k);
            const way = dir(seed + beat * 0.37, fk + 200);
            const long = r * (0.9 + 0.8 * hash(seed + beat, fk));
            var last = e.pos;

            for (1..6) |i| {
                const u = @as(f32, @floatFromInt(i)) / 5;
                const next = e.pos.add(way.scale(long * u)).add(dir(seed + beat, fk * 9 + @as(f32, @floatFromInt(i)) + 300).scale(r * 0.16));

                ribbon(fx, v, last, next, r * 0.075 * (1.2 - u), r * 0.075 * (1 - u), style.edge, left, left * (1 - u));
                ribbon(fx, v, last, next, r * 0.025 * (1.2 - u), r * 0.025 * (1 - u), style.core, left, left * (1 - u));
                last = next;
            }
        }
    }

    if (t < 0.65) {
        const st = t / 0.65;

        for (0..18) |k| {
            const fk: f32 = @floatFromInt(k + 40);
            const travel = dir(seed, fk).scale(r * (2.2 + hash(seed, fk) * 1.8));
            const at = e.pos.add(travel.scale(st)).add(.{ .y = r * 0.5 * st - 4.9 * st * st });

            if (at.y < floor) continue;

            streak(fx, v, at, at.sub(travel.add(.{ .y = r * 0.5 - 9.8 * st }).scale(@min(st, 0.045))), 0.055 + r * 0.01, heatOf(style, st * 0.6), (1 - st) * 1.3);
        }
    }
}

const chunk_fall: f32 = shared.weapons.grenade.gravity;

fn debris(fx: Fx, v: View, e: game_mod.Explosion) void {
    if (e.fire or e.radius < 2) return;

    const t = 1 - e.life / e.total;
    const secs = t * e.total;

    if (secs > 1.1) return;

    const seed = e.pos.x * 0.53 + e.pos.z * 0.47 + 11;

    for (0..12) |k| {
        const fk: f32 = @floatFromInt(k);
        const d = dir(seed, fk + 120);
        const speed = e.radius * (1.6 + hash(seed, fk + 7) * 2.4);
        const at = e.pos.add(.{ .x = d.x * speed * secs, .y = (@abs(d.y) + 0.5) * speed * secs - 0.5 * chunk_fall * secs * secs, .z = d.z * speed * secs });
        const shade = 34 + hash(seed, fk + 2) * 30;

        if (at.y < e.pos.y - 1.5) continue;

        sprite(fx, v, at, 0.08 + hash(seed, fk + 4) * 0.1, .{ shade, shade * 0.9, shade * 0.8 }, (1 - secs / 1.1) * 0.95);
    }
}

fn puff(fx: Fx, v: View, e: game_mod.Explosion) void {
    const t = 1 - e.life / e.total;

    sprite(fx, v, e.pos, e.radius * (1 + t * 2), .{ 255, 200, 120 }, (1 - t) * 0.8);
}

pub fn streak(fx: Fx, v: View, a: Vec3, b: Vec3, width: f32, col: [3]f32, alpha: f32) void {
    const d = b.sub(a);
    const len = d.length();

    if (len < 0.001 or alpha <= 0.003) return;
    if (!v.visible(a.lerp(b, 0.5), (len + width) * 0.5)) return;

    const along = d.scale(1 / len);
    var side = along.cross(v.eye.sub(a)).normalize();

    side = side.scale(width * 0.5);

    const p0 = a.sub(side);
    const p1 = a.add(side);
    const p2 = b.add(side);
    const p3 = b.sub(side);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(@intFromFloat(@min(255, col[0])), @intFromFloat(@min(255, col[1])), @intFromFloat(@min(255, col[2])), @intFromFloat(std.math.clamp(alpha, 0, 1) * 255));
    rlgl.rlTexCoord2f(0.5, 0);
    rlgl.rlVertex3f(p0.x, p0.y, p0.z);
    rlgl.rlTexCoord2f(0.5, 1);
    rlgl.rlVertex3f(p1.x, p1.y, p1.z);
    rlgl.rlTexCoord2f(0.5, 1);
    rlgl.rlVertex3f(p2.x, p2.y, p2.z);
    rlgl.rlTexCoord2f(0.5, 0);
    rlgl.rlVertex3f(p3.x, p3.y, p3.z);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn ease(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);

    return k * k * (3 - 2 * k);
}

fn deep(col: [3]f32) [3]f32 {
    return .{ col[0] * 0.86, col[1] * 0.72, col[2] * 0.72 };
}

fn seenWidth(v: View, at: Vec3, width: f32) f32 {
    return @max(width, at.distance(v.eye) * 0.0021);
}

var staining = false;

fn glowBeam(fx: Fx, v: View, from: Vec3, to: Vec3, width: f32, style: energy.Style, power: f32, core: f32) void {
    const len = from.distance(to);

    if (len < 0.02 or power <= 0.004) return;

    const knee = @min(len * 0.5, 1.6);
    const mid = from.lerp(to, knee / len);
    const at = [_]Vec3{ from, mid, to };
    const wide = [_]f32{ width * 0.34, seenWidth(v, mid, width), seenWidth(v, to, width) };

    for (0..2) |i| {
        const a = at[i];
        const b = at[i + 1];
        const wa = wide[i];
        const wb = wide[i + 1];

        if (staining) {
            ribbon(fx, v, a, b, wa * 3, wb * 3, deep(style.edge), 0.85 * power, 0.85 * power);

            continue;
        }

        ribbon(fx, v, a, b, wa * 6.5, wb * 6.5, style.edge, 0.2 * power, 0.2 * power);
        ribbon(fx, v, a, b, wa * 2.6, wb * 2.6, style.edge, 0.55 * power, 0.55 * power);
        ribbon(fx, v, a, b, wa * 1.5, wb * 1.5, style.edge, 0.8 * power, 0.8 * power);
        ribbon(fx, v, a, b, wa * 0.95 * core, wb * 0.95 * core, style.core, power, power);
    }
}

fn flow(fx: Fx, v: View, from: Vec3, to: Vec3, width: f32, style: energy.Style, power: f32, time: f32) void {
    const len = from.distance(to);

    if (len < 1.5 or power <= 0.02 or staining) return;

    const gap: f32 = 7;
    const long: f32 = 3.2;
    const reach = @min(len, 56);
    const count: usize = @intFromFloat(@ceil(reach / gap));

    for (0..count) |i| {
        const head = @mod(time * 48 + @as(f32, @floatFromInt(i)) * gap, @as(f32, @floatFromInt(count)) * gap);
        const a = @min(len, head);
        const b = @min(len, head + long);

        if (b - a < 0.05) continue;

        const peak = from.lerp(to, (a + b) * 0.5 / len);
        const w = seenWidth(v, peak, width) * 2.1;
        const k = power * 0.6 * std.math.clamp(a / 2, 0, 1);

        ribbon(fx, v, from.lerp(to, a / len), peak, w * 0.5, w, style.core, 0, k);
        ribbon(fx, v, peak, from.lerp(to, b / len), w, w * 0.5, style.core, k, 0);
    }
}

fn landing(fx: Fx, v: View, at: Vec3, style: energy.Style, power: f32) void {
    const size = seenWidth(v, at, 0.05) * 5.5 * style.mark;

    if (staining) return sprite(fx, v, at, size * 1.5, deep(style.edge), 0.7 * power);

    sprite(fx, v, at, size * 2.6, style.edge, 0.5 * power);
    sprite(fx, v, at, size * 1.1, style.edge, 0.8 * power);
    sprite(fx, v, at, size * 0.55, style.core, power);
}

fn streaming(fx: Fx, v: View, g: *const game_mod.Game) void {
    const gun = g.arsenal.current().weapon;

    if (!g.stream.streaming(gun)) return;

    const style = energy.of(gun).?;
    const way = g.stream.to.sub(v.muzzle);
    const len = way.length();

    if (len < 0.2) return;

    const level = ease(g.stream.level);

    if (style.shape == .heat) return torch(fx, v, v.muzzle, g.stream.to, style, level, g.time);

    const right = way.cross(shared.math.up).normalize().cross(way).normalize().scale(style.apart * 0.5);
    const rails: usize = if (style.apart > 0) 2 else 1;

    for (0..rails) |rail| {
        const turn: f32 = if (rail == 0) -1 else 1;
        const shift = if (rails == 1) Vec3{} else right.scale(turn);
        const beat = @sin(g.time * 34 + @as(f32, @floatFromInt(rail)) * std.math.pi);
        const width = style.width * (0.35 + 0.65 * level) * (1 + 0.09 * beat);
        const from = v.muzzle.add(shift);
        const to = g.stream.to.add(shift.scale(0.1));

        glowBeam(fx, v, from, to, width, style, level, 0.92 + 0.08 * beat);
        flow(fx, v, from, to, width, style, level, g.time + @as(f32, @floatFromInt(rail)) * 0.07);
        landing(fx, v, to, style, level * (0.9 + 0.1 * beat));
    }
}

fn torch(fx: Fx, v: View, from: Vec3, to: Vec3, style: energy.Style, power: f32, time: f32) void {
    const len = from.distance(to);
    const way = to.sub(from).scale(1 / len);
    const side = way.cross(shared.math.up).normalize();
    const up = side.cross(way);
    const near = @min(len, 5);

    if (staining) return ribbon(fx, v, from, from.lerp(to, near / len), style.width * 0.4, style.width * 2.4, deep(style.edge), 0.8 * power, 0);

    ribbon(fx, v, from, from.lerp(to, near / len), style.width * 0.5, style.width * 3, style.edge, 0.85 * power, 0.25 * power);
    ribbon(fx, v, from, from.lerp(to, near * 0.55 / len), style.width * 0.3, style.width * 0.9, style.core, power, 0);

    for (0..26) |i| {
        const fi: f32 = @floatFromInt(i);
        const phase = time * 2.6 + fi / 26.0;
        const t = phase - @floor(phase);
        const lane = fi * 2.399 + @floor(phase) * 1.7;
        const out = (0.05 + 0.5 * hash(fi, 3)) * t;
        const curl = lane + t * 2.2;
        const at = from.lerp(to, t).add(side.scale(@cos(curl) * out)).add(up.scale(@sin(curl) * out + t * t * 0.16));
        const fade = std.math.clamp(t * 9, 0, 1) * (1 - t) * power;

        sprite(fx, v, at, 0.07 + 0.62 * t, ramp(0.08 + 0.72 * t), fade * 0.62);
    }

    sprite(fx, v, to, 0.5, style.edge, 0.3 * power);
}

fn bolt(fx: Fx, v: View, from: Vec3, to: Vec3, len: f32, life: f32, style: energy.Style) void {
    const journey = energy.travel(len);
    const age = journey + energy.bolt_fade - life;
    const gone = std.math.clamp(age / journey, 0, 1.4);
    const tip = len * std.math.pow(f32, gone, 1.9) + 1.4;
    const head = @min(len, tip);
    const tail = std.math.clamp(tip - @min(len * 0.6, 1.8 + tip * 0.4), 0, len);
    const spent = std.math.clamp((age - journey) / energy.bolt_fade, 0, 1);
    const a = from.lerp(to, tail / len);
    const b = from.lerp(to, head / len);
    const wa = @max(style.width, a.distance(v.eye) * 0.0042);
    const wb = @max(style.width, b.distance(v.eye) * 0.0042);
    const live = head - tail > 0.02;

    if (staining) {
        if (live) {
            ribbon(fx, v, a, b, wa, wb * 2.8, deep(style.edge), 0, 0.95);
            sprite(fx, v, b, wb * 3.2, deep(style.edge), 0.9);
        }

        return;
    }

    const wake = 0.42 * (1 - ease(gone / 1.4));

    ribbon(fx, v, from, a, style.width * 0.4, wa * 0.9, style.edge, wake * 0.5, wake);

    if (live) {
        ribbon(fx, v, a, b, wa * 2, wb * 5, style.edge, 0, 0.35);
        ribbon(fx, v, a, b, wa * 0.8, wb * 2.2, style.edge, 0, 0.9);
        ribbon(fx, v, a.lerp(b, 0.3), b, wa * 0.4, wb * 0.95, style.core, 0, 1);
        sprite(fx, v, b, wb * 5.5, style.edge, 0.5);
        sprite(fx, v, b, wb * 1.7, style.core, 1);
    }

    if (age > journey) landing(fx, v, to, style, 1 - ease(spent));
}

fn embers(fx: Fx, v: View, from: Vec3, to: Vec3, len: f32, style: energy.Style, t: f32) void {
    if (staining) return;

    const seed = to.x * 3.7 + to.z * 1.9;
    const reach = @min(len, 34);
    const k = std.math.clamp(t * 5, 0, 1) * (1 - ease(t));

    for (0..18) |i| {
        const fi: f32 = @floatFromInt(i);
        const along = (fi + hash(seed, fi)) / 18.0;
        const drift = dir(seed, fi).scale((0.05 + 0.2 * hash(seed, fi + 9)) * ease(t));
        const at = from.lerp(to, @max(1.2, along * reach) / @max(len, 1.3)).add(drift);

        sprite(fx, v, at, seenWidth(v, at, 0.045), style.edge, k * 0.9);
    }
}

fn lance(fx: Fx, v: View, t: game_mod.Tracer, style: energy.Style) void {
    const body = if (t.mine) render.own_muzzle else null;
    const start = if (body) |m| m else if (t.from.distance(v.muzzle) < 0.7) v.muzzle else t.from;
    const d = t.to.sub(start);
    const len = d.length();

    if (len < 0.05) return;

    if (style.shape == .pulse) return bolt(fx, v, start, t.to, len, t.life, style);

    const way = d.scale(1 / len);
    const k = std.math.clamp(1 - t.life / style.life, 0, 1);
    const right = way.cross(shared.math.up).normalize().cross(way).normalize().scale(style.apart * 0.5);
    const rails: usize = if (style.apart > 0) 2 else 1;

    if (style.shape == .heat) return torch(fx, v, start, t.to, style, 1 - ease(k), t.to.x + k * style.life);

    const hold: f32 = if (style.held) 0.2 else 0.16;
    const fade = 1 - ease((k - hold) / (1 - hold));
    const swell = 1 + 0.9 * @exp(-k * 14);
    const width = style.width * swell * (0.25 + 0.75 * fade);

    for (0..rails) |rail| {
        const shift = if (rails == 1) Vec3{} else right.scale(if (rail == 0) @as(f32, -1) else 1);
        const from = start.add(shift);
        const to = t.to.add(shift.scale(0.1));

        if (style.shape == .slug) {
            slug(fx, v, from, to, len, way, style, k);

            continue;
        }

        glowBeam(fx, v, from, to, width, style, fade, 1 - ease(k * 1.5));

        if (!style.held) embers(fx, v, from, to, len, style, k);

        landing(fx, v, to, style, fade * fade);
    }
}

fn slug(fx: Fx, v: View, from: Vec3, to: Vec3, len: f32, way: Vec3, style: energy.Style, k: f32) void {
    const side = way.cross(shared.math.up).normalize();
    const up = side.cross(way);
    const secs = k * style.life;
    const seed = to.x * 2.3 + to.z * 4.1;
    const reach = @min(len, 26);
    const hot = @exp(-secs * 13);
    const thin = 1 - ease(k);
    const pieces: usize = 26;

    for (0..pieces) |i| {
        const near = @as(f32, @floatFromInt(i)) / @as(f32, pieces);
        const away = @as(f32, @floatFromInt(i + 1)) / @as(f32, pieces);
        const a = from.lerp(to, near * near);
        const b = from.lerp(to, away * away);
        const gap = std.math.clamp(1.5 - k * 2.2 * hash(seed, @floatFromInt(i)), 0, 1) * thin;
        const wa = seenWidth(v, a, style.width * 0.6) * @min(1, 0.3 + near * 9);
        const wb = seenWidth(v, b, style.width * 0.6) * @min(1, 0.3 + away * 9);

        if (staining) {
            ribbon(fx, v, a, b, wa * 2.4, wb * 2.4, deep(style.edge), gap * 0.75, gap * 0.75);

            continue;
        }

        ribbon(fx, v, a, b, wa * (2 + 4.5 * hot), wb * (2 + 4.5 * hot), style.edge, gap * 0.6, gap * 0.6);
        ribbon(fx, v, a, b, wa * (0.7 + 0.8 * hot), wb * (0.7 + 0.8 * hot), style.core, gap, gap);
    }

    if (staining) return;

    const turns: usize = 72;
    const open = 1 - @exp(-secs * 9);

    for (0..2) |strand| {
        const start = @as(f32, @floatFromInt(strand)) * std.math.pi;
        var last = from;
        var last_fade: f32 = 0;

        for (1..turns + 1) |i| {
            const u = @as(f32, @floatFromInt(i)) / @as(f32, turns);
            const along = u * u * reach;
            const ang = start + along * 3.4 - secs * 16;
            const out = (0.018 + 0.1 * open) * @min(1, along * 0.7);
            const next = from.add(way.scale(along)).add(side.scale(@cos(ang) * out)).add(up.scale(@sin(ang) * out));
            const fade = thin * thin * (1 - u) * @min(1, along * 1.6);
            const wide = seenWidth(v, next, 0.011);

            ribbon(fx, v, last, next, wide * 2.4, wide * 2.4, style.edge, last_fade * 0.4, fade * 0.4);
            ribbon(fx, v, last, next, wide, wide, mix3(style.edge, style.core, 0.45), last_fade, fade);
            last = next;
            last_fade = fade;
        }
    }

    for ([_]f32{ 1.3, 2.6, 4.6, 7.6, 12, 18.5 }) |along| {
        if (along > len - 0.5) break;

        const age = (secs - along * 0.004) / 0.3;

        if (age <= 0 or age >= 1) continue;

        const wide = 1 - (1 - age) * (1 - age) * (1 - age);
        const at = from.add(way.scale(along));
        const left = (1 - age) * (1 - age);

        ring(fx, v, at, side, up, 0.05 + (0.2 + along * 0.022) * wide, 0.075 * (0.35 + left), style.edge, left * 0.55);
        ring(fx, v, at, side, up, 0.05 + (0.2 + along * 0.022) * wide, 0.02, style.core, left * 0.8);
    }
}

fn arcing(fx: Fx, v: View, from: Vec3, to: Vec3, wander: f32, width: f32, seed: f32, style: energy.Style, alpha: f32) void {
    const steps = 6;
    var last = from;

    for (1..steps + 1) |i| {
        const u = @as(f32, @floatFromInt(i)) / steps;
        const next = from.lerp(to, u).add(dir(seed, @as(f32, @floatFromInt(i)) + 40).scale(wander * (1 - @abs(2 * u - 1) * 0.6)));

        ribbon(fx, v, last, next, width * 3.4, width * 3.4, style.edge, alpha * 0.45, alpha * 0.45);
        ribbon(fx, v, last, next, width, width, style.core, alpha, alpha);
        last = next;
    }
}

fn coils(fx: Fx, v: View, since: f32, style: energy.Style) void {
    if (since >= energy.coil_cool) return;

    const back = feel.barrel_dir.neg();
    const side = back.cross(v.up).normalize();
    const up = side.cross(back);
    const beat = @floor(since * 30);

    for (0..7) |i| {
        const fi: f32 = @floatFromInt(i);
        const at = v.muzzle.add(back.scale(0.012 + fi * 0.036));
        const wave = @exp(-std.math.pow(f32, (since * 26 - fi) / 1.3, 2));
        const heat = @exp(-since * (2.6 + fi * 0.6)) * (1 - ease(since / energy.coil_cool));
        const lit = @min(1, heat + wave * 0.9);

        ring(fx, v, at, side, up, 0.05, 0.036, style.edge, lit * 0.8);
        ring(fx, v, at, side, up, 0.047, 0.009, style.core, lit * lit * 0.9);
    }

    const zap = 1 - since / 0.34;

    if (zap <= 0) return;

    for (0..4) |i| {
        const fi: f32 = @floatFromInt(i);
        const seed = beat * 0.731 + fi * 3.17;
        const a0 = hash(seed, 1) * std.math.tau;
        const a1 = a0 + (hash(seed, 2) - 0.5) * 2.4;
        const near = hash(seed, 3) * 0.1;
        const far = near + 0.07 + hash(seed, 4) * 0.12;
        const p = v.muzzle.add(back.scale(near)).add(side.scale(@cos(a0) * 0.045)).add(up.scale(@sin(a0) * 0.045));
        const q = v.muzzle.add(back.scale(far)).add(side.scale(@cos(a1) * 0.045)).add(up.scale(@sin(a1) * 0.045));

        arcing(fx, v, p, q, 0.017, 0.0032, seed, style, zap * (0.5 + 0.5 * hash(seed, 5)));
    }
}

fn surge(fx: Fx, v: View, e: game_mod.Explosion, style: energy.Style) void {
    const secs = e.total - e.life;
    const seed = e.pos.x * 0.37 + e.pos.z * 0.61;
    const r = e.radius;
    const floor = blastFloor(e);

    if (secs < 0.5) {
        const left = 1 - ease(secs / 0.5);
        const throb = 0.92 + 0.08 * @sin(secs * 90);

        grounded(fx, v, e.pos, r * (1.1 + secs * 2.2) * throb, style.edge, left * 0.75, floor);
        grounded(fx, v, e.pos, r * 0.5 * left * throb, style.core, left, floor);
    }

    if (secs < 0.16) {
        const left = 1 - secs / 0.16;

        grounded(fx, v, e.pos, r * (1.8 + secs * 7), style.edge, left * left * 0.9, floor);
        grounded(fx, v, e.pos, r * 0.85 * (0.6 + left), style.core, left, floor);

        for (0..16) |i| {
            const fi: f32 = @floatFromInt(i);
            const ang = (fi + hash(seed, fi) * 0.8) / 16 * std.math.tau;
            const out = v.right.scale(@cos(ang)).add(v.up.scale(@sin(ang)));
            const far = r * (0.45 + 0.95 * hash(seed, fi + 20)) * (1.15 - left * 0.6);

            ribbon(fx, v, e.pos.add(out.scale(r * 0.05)), e.pos.add(out.scale(far)), r * 0.07 * left, 0.004, style.core, left, 0);
        }
    }

    const wave = secs / 0.45;

    if (wave < 1) {
        const out = 1 - (1 - wave) * (1 - wave) * (1 - wave);
        const left = (1 - wave) * (1 - wave);
        const low: Vec3 = .{ .x = e.pos.x, .y = floor + 0.08, .z = e.pos.z };
        const tall = r * (0.12 + 0.95 * out);

        ring(fx, v, e.pos, v.right, v.up, tall, 0.6 * (0.3 + left), style.edge, left * 0.8);
        ring(fx, v, e.pos, v.right, v.up, tall, 0.1, style.core, left);

        if (e.pos.y - floor < r * 0.6) ring(fx, v, low, .{ .x = 1 }, .{ .z = 1 }, r * (0.15 + 1.35 * out), 0.6 * (0.3 + left), style.edge, left * 0.8);
    }

    if (secs < 0.55) {
        const beat = @floor(secs * 26);
        const left = 1 - secs / 0.55;

        for (0..11) |i| {
            const fi: f32 = @floatFromInt(i);
            const s = seed + beat * 0.37 + fi * 1.9;

            if (hash(s, 9) > 0.35 + left) continue;

            const way = dir(s, fi + 200);
            const tip = e.pos.add(way.scale(r * (0.55 + 0.75 * hash(s, 2)) * (0.65 + 0.35 * left)));
            const end: Vec3 = .{ .x = tip.x, .y = @max(tip.y, floor), .z = tip.z };
            const width = seenWidth(v, e.pos, 0.034) * (0.6 + 0.7 * left);

            arcing(fx, v, e.pos, end, r * 0.09, width, s, style, left);
            arcing(fx, v, e.pos.lerp(end, 0.55), e.pos.lerp(end, 0.8).add(dir(s, 77).scale(r * 0.24)), r * 0.05, width * 0.6, s + 5, style, left * 0.7);
        }
    }

    if (secs < 0.95) {
        for (0..34) |i| {
            const fi: f32 = @floatFromInt(i + 40);
            const life = 0.45 + 0.5 * hash(seed, fi + 60);

            if (secs >= life) continue;

            const pace = dir(seed, fi).scale(r * (1.5 + hash(seed, fi) * 2.6)).add(.{ .y = r * 0.35 });
            const slow = (1 - @exp(-secs * 2.4)) / 2.4;
            const at = e.pos.add(pace.scale(slow)).add(.{ .y = -0.5 * chunk_fall * secs * secs });
            const speed = pace.scale(@exp(-secs * 2.4)).add(.{ .y = -chunk_fall * secs });
            const left = 1 - secs / life;

            if (at.y < floor) continue;

            streak(fx, v, at.sub(speed.scale(@min(secs, 0.05))), at, seenWidth(v, at, 0.045), mix3(style.edge, style.core, left * left), left * 1.2);
        }
    }
}

fn scorched(fx: Fx, v: View, im: game_mod.Impact, style: energy.Style) void {
    if (im.life > energy.mark_life) return;

    const age = std.math.clamp(1 - im.life / energy.mark_life, 0, 1);
    const size = 0.17 * style.mark;

    if (im.normal.length() < 0.5) decal(fx, v, im, size * 2.1, .{ 14, 12, 11 }, (1 - age * age) * 0.8);

    if (age > 0.3) return;

    const k = age / 0.3;

    for (0..2) |i| {
        const fi: f32 = @floatFromInt(i);
        const wisp = im.pos.add(im.normal.scale(0.06 + k * 0.1)).add(.{ .x = (hash(im.seed, fi) - 0.5) * 0.1, .y = k * (0.3 + fi * 0.18), .z = (hash(im.seed, fi + 4) - 0.5) * 0.1 });

        sprite(fx, v, wisp, 0.1 + k * 0.26, inAir(.{ 150, 146, 142 }), (1 - k) * 0.28);
    }
}

fn ember(fx: Fx, v: View, im: game_mod.Impact, style: energy.Style) void {
    if (im.life > energy.mark_life) return;

    const age = std.math.clamp(1 - im.life / energy.mark_life, 0, 1);
    const size = 0.17 * style.mark;

    if (age < 0.5) {
        const heat = 1 - age / 0.5;

        decal(fx, v, im, size * 1.5, style.edge, heat * heat * 0.95);
        decal(fx, v, im, size * 0.6, style.core, heat * heat * heat);
    }

    if (age > 0.13) return;

    const k = age / 0.13;
    const open = 1 - (1 - k) * (1 - k);
    const x = (if (@abs(im.normal.y) > 0.9) Vec3{ .x = 1 } else shared.math.up).cross(im.normal).normalize();
    const skin = im.pos.add(im.normal.scale(0.04));

    sprite(fx, v, im.pos.add(im.normal.scale(0.12)), size * (4 + open * 5), style.edge, (1 - k) * 0.85);
    sprite(fx, v, im.pos.add(im.normal.scale(0.1)), size * (2 + open * 1.5), style.core, (1 - k) * (1 - k));

    if (im.normal.length() > 0.5) ring(fx, v, skin, x, im.normal.cross(x), size * (0.8 + open * 3.6), size * 0.7 * (1.1 - k), style.edge, 1 - k);

    for (0..9) |i| {
        const fi: f32 = @floatFromInt(i);
        const d = dir(im.seed * 97, fi).add(im.normal.scale(0.8));
        const at = im.pos.add(d.scale(k * (0.55 + 0.7 * hash(im.seed, fi + 3)))).add(.{ .y = -k * k * 0.25 });

        streak(fx, v, at.sub(d.scale(0.16 * (1 - k))), at, 0.03, style.edge, 1 - k);
    }
}

fn decal(fx: Fx, v: View, im: game_mod.Impact, size: f32, col: [3]f32, alpha: f32) void {
    if (im.normal.length() < 0.5) return sprite(fx, v, im.pos, size, col, alpha);

    const n = im.normal;
    const lean: Vec3 = if (@abs(n.y) > 0.9) .{ .x = 1 } else shared.math.up;
    const side = lean.cross(n).normalize().scale(size * 0.5);
    const rise = n.cross(side);
    const at = im.pos.add(n.scale(0.015 + 0.0015 * v.eye.distance(im.pos)));

    sprite(fx, .{ .eye = v.eye, .forward = v.forward, .right = side.scale(2 / size), .up = rise.scale(2 / size), .muzzle = v.muzzle }, at, size, col, alpha);
}

fn burning(fx: Fx, v: View, g: *const game_mod.Game) void {
    for (g.burns) |b| {
        if (b.left <= 0) continue;

        const chest = g.bots.items[b.index].chest();
        const k = std.math.clamp(b.left / shared.weapons.burn_time, 0, 1);

        for (0..7) |i| {
            const fi: f32 = @floatFromInt(i);
            const phase = g.time * (1.6 + 0.5 * hash(fi, 3)) + hash(fi, 1);
            const t = phase - @floor(phase);
            const d = dir(fi * 3.7, @floor(phase));
            const at = chest.add(.{ .x = d.x * 0.24, .y = -0.45 + t * 1.1 + hash(fi, 6) * 0.2, .z = d.z * 0.24 });

            sprite(fx, v, at, 0.34 * (1 - t) + 0.07, ramp(0.12 + 0.6 * t), k * (1 - t) * 0.85);
        }
    }
}

fn tracer(fx: Fx, v: View, t: game_mod.Tracer) void {
    if (energy.of(t.gun)) |style| return if (t.mine and style.held) {} else lance(fx, v, t, style);

    const k = 1 - std.math.clamp(t.life / 0.07, 0, 1);
    const d = t.to.sub(t.from);
    const len = d.length();

    if (len < 0.01) return;

    const way = d.scale(1 / len);

    const head = @min(len, len * (k * 1.6 + 0.05));
    const tail = @max(0, head - @min(3.5, len * 0.5));
    const a = t.from.add(way.scale(tail));
    const b = t.from.add(way.scale(head));

    const scale = std.math.clamp(@min(a.distance(v.eye), b.distance(v.eye)) * 0.32, 0.12, 1);
    streak(fx, v, a, b, 0.028 * scale, .{ 255, 200, 110 }, 0.44);
    streak(fx, v, a.add(way.scale((head - tail) * 0.5)), b, 0.011 * scale, .{ 255, 250, 230 }, 0.8);
    streak(fx, v, t.from, b, 0.017 * scale, .{ 200, 200, 200 }, (1 - k) * 0.075);
}

fn shatter(fx: Fx, v: View, sh: game_mod.Impact) void {
    const t = std.math.clamp(1 - sh.life / 1.4, 0, 1);
    const secs = t * 1.4;
    const seed = sh.seed * 71.0;

    for (0..22) |i| {
        const fi: f32 = @floatFromInt(i);
        const d = dir(seed, fi);
        const spread = Vec3{ .x = d.x * 2.2, .y = 0, .z = d.z * 2.2 };
        const start = Vec3{ .x = (hash(seed, fi + 3.1) - 0.5) * 3.6, .y = hash(seed, fi + 5.7) * 2.2 - 1.0, .z = (hash(seed, fi + 8.3) - 0.5) * 0.4 };
        const at = sh.pos.add(start).add(spread.scale(secs)).add(.{ .y = d.y * 1.5 * secs - 0.5 * chunk_fall * secs * secs });
        const glint = 0.6 + 0.4 * @sin(secs * 18 + fi);

        sprite(fx, v, at, 0.07 + hash(seed, fi + 1.9) * 0.12, .{ 210, 250, 248 }, (1 - t) * glint);
    }

    sprite(fx, v, sh.pos, 1.6 + t * 2.4, .{ 150, 230, 230 }, (1 - t) * (1 - t) * 0.35);
}

fn hit(fx: Fx, v: View, im: game_mod.Impact) void {
    if (energy.of(im.gun)) |style| return ember(fx, v, im, style);

    const seconds = @max(0, im.initial_life - im.life);
    if (seconds >= 0.115) return;

    const seed = im.seed * 97.0;
    const t = seconds / 0.115;
    const glass = im.material == .glass;
    const tint: [3]f32 = if (glass) .{ 170, 222, 255 } else .{ 255, 199, 109 };
    const visible = ease((im.pos.distance(v.eye) - 0.14) / 0.86);
    const hot = (1 - ease(seconds * 30)) * (0.12 + 0.48 * visible);

    if (hot > 0.003) sprite(fx, v, im.pos.add(im.normal.scale(0.004)), 0.088, tint, hot);

    const count: usize = switch (im.material) {
        .metal => 6,
        .wood => 2,
        else => 4,
    };
    for (0..count) |i| {
        const fi: f32 = @floatFromInt(i);
        const raw = dir(seed, fi);
        const d = raw.add(im.normal.scale(0.24 - @min(0, raw.dot(im.normal)) * 1.4));
        const speed = (2.1 + hash(seed, fi + 3) * 3.4) * (0.2 + 0.8 * visible);
        const at = im.pos.add(d.scale((seconds + 0.006) * speed)).add(.{ .y = -4.9 * seconds * seconds });
        const tail = at.sub(d.scale(@min(seconds + 0.004, 0.022) * speed)).add(.{ .y = seconds * 0.19 });
        const alpha = (1 - t) * (0.25 + 0.6 * visible);

        ribbon(fx, v, at, tail, 0.008, 0.001, tint, alpha, 0);
    }
}

fn clash(fx: Fx, v: View, s: parry.Spark) void {
    const k = std.math.clamp(1 - s.life / parry.spark_s, 0, 1);
    const seed = s.seed * 83.0;
    const fade = 1 - k * k;

    if (k < 0.4) {
        const burst = 1 - k / 0.4;

        sprite(fx, v, s.pos, 0.62 * s.size, .{ 255, 170, 70 }, burst * burst * 0.55);
        sprite(fx, v, s.pos, 0.2 * s.size, .{ 255, 244, 222 }, burst);
    }

    const open = 1 - (1 - k) * (1 - k);

    ring(fx, v, s.pos, v.right, v.up, (0.06 + 0.46 * open) * s.size, (0.1 - 0.07 * k) * s.size, .{ 255, 206, 120 }, (1 - k) * (1 - k) * 0.85);

    for (0..18) |i| {
        const fi: f32 = @floatFromInt(i);
        const d = dir(seed, fi).scale((0.16 + 0.42 * hash(seed, fi + 2)) * s.size);
        const drop = Vec3{ .y = -k * k * 0.12 * s.size };

        streak(fx, v, s.pos.add(d.scale(open * 0.75)).add(drop), s.pos.add(d.scale(0.2 + open)).add(drop), 0.012 * s.size, .{ 255, 204 + 40 * (1 - k), 110 + 110 * (1 - k) }, fade);
    }
}

fn motes(fx: Fx, v: View, time: f32) void {
    const box: f32 = 26;
    const wind = Vec3{ .x = 1.3, .y = 0.08, .z = 0.5 };

    for (0..64) |i| {
        const fi: f32 = @floatFromInt(i);
        const base = Vec3{ .x = hash(fi, 1) * box, .y = hash(fi, 2) * 6, .z = hash(fi, 3) * box };
        const drift = wind.scale(time * (0.6 + hash(fi, 4) * 0.8));
        const sway = @sin(time * (0.7 + hash(fi, 5)) + fi) * 0.4;
        const px = @mod(base.x + drift.x + sway - v.eye.x, box) + v.eye.x - box / 2;
        const pz = @mod(base.z + drift.z - v.eye.z, box) + v.eye.z - box / 2;
        const py = v.eye.y - 1.4 + @mod(base.y + drift.y, 6);
        const at = Vec3{ .x = px, .y = py, .z = pz };
        const d = at.sub(v.eye).length();
        const fade = std.math.clamp(1 - d / (box * 0.5), 0, 1) * std.math.clamp((d - 0.8) / 1.5, 0, 1);

        sprite(fx, v, at, 0.035 + hash(fi, 6) * 0.04, inAir(.{ 236, 218, 180 }), fade * 0.45);
    }
}

const forest_banks = [_]f32{ 214, 262, 310, 1064, 1140, 1210, 1392, 2740, 2860, 2980, 3100, 3236, 3290 };

fn breeze(fx: Fx, v: View, time: f32) void {
    const woods = shared.terrain.current == .forest_race;

    if (!woods and shared.terrain.current != .desert_race) return;

    const def = shared.maps.current() orelse return;
    const route = def.route orelse return;
    const box: f32 = 46;
    const wind: Vec3 = if (woods) .{ .x = 2.6, .y = -0.75, .z = 1.5 } else .{ .x = 7.5, .y = 0.1, .z = 3.4 };

    if (dust_wet == 1) {
        for (0..if (woods) 72 else 54) |i| {
            const fi: f32 = @floatFromInt(i);
            const drift = wind.scale(time * (0.6 + hash(fi, 4) * 0.8));
            const swing = @sin(time * (1.3 + 1.8 * hash(fi, 5)) + fi);
            const at = Vec3{
                .x = @mod(hash(fi, 1) * box + drift.x + swing * 0.5 - v.eye.x, box) + v.eye.x - box / 2,
                .y = v.eye.y - 1.7 + @mod(hash(fi, 2) * 7 + drift.y, 7) * (if (woods) @as(f32, 1) else 0.34),
                .z = @mod(hash(fi, 3) * box + drift.z - v.eye.z, box) + v.eye.z - box / 2,
            };
            const away = at.sub(v.eye).length();
            const fade = std.math.clamp(2.4 - 4.8 * away / box, 0, 1) * std.math.clamp((away - 2.2) / 2, 0, 1);

            if (fade < 0.02) continue;

            if (woods) {
                const tone: [3]f32 = if (hash(fi, 7) < 0.55) .{ 158, 116, 52 } else if (hash(fi, 7) < 0.8) .{ 120, 104, 44 } else .{ 134, 74, 38 };
                const flat = @abs(@sin(time * (2.2 + 3 * hash(fi, 8)) + fi * 2.1));

                sprite(fx, v, at, (0.055 + 0.05 * hash(fi, 6)) * (0.45 + 0.55 * flat), inAir(tone), fade * 0.95);
            } else {
                sprite(fx, v, at, 0.03 + 0.03 * hash(fi, 6), inAir(.{ 224, 190, 146 }), fade * 0.5);
            }
        }
    }

    var cloud = fx;

    cloud.soft = fx.billow;

    const samples = route.samples;

    if (woods and shared.maps.forest_race.night) {
        const roadside = @import("forest_roadside.zig");

        for (roadside.lanterns, 0..) |spot, k| {
            const s = samples[@intFromFloat(spot[0] / route.spacing)];

            if (@abs(s.x - v.eye.x) + @abs(s.z - v.eye.z) > 340) continue;

            const head = roadside.lanternHead(route, k);
            const away = head.sub(v.eye).length();
            const fade = std.math.clamp((away - 2) / 6, 0, 1) * std.math.clamp((300 - away) / 90, 0, 1);

            sprite(fx, v, head, 1.1 + away * 0.006, .{ 255, 226, 168 }, fade * 0.9);
            sprite(fx, v, head, 5.2, .{ 255, 170, 82 }, fade * 0.30);
            sprite(fx, v, head.add(.{ .y = -2.6 }), 11, .{ 255, 150, 66 }, fade * 0.13);
        }
    }

    if (woods) {
        for (forest_banks, 0..) |place, k| {
            const s = samples[@as(usize, @intFromFloat(place / route.spacing)) % samples.len];
            const gap = (Vec3{ .x = s.x - v.eye.x, .y = 0, .z = s.z - v.eye.z }).length();

            if (gap > 230 or gap < 12) continue;

            for (0..5) |i| {
                const fi = @as(f32, @floatFromInt(i + k * 5));
                const turn = hash(fi, 21) * std.math.tau;
                const far = 11 + 16 * hash(fi, 22);
                const roll = @sin(time * 0.13 + fi * 1.7) * 2.4;
                const x = s.x + @cos(turn) * far + roll;
                const z = s.z + @sin(turn) * far - roll * 0.6;
                const at = Vec3{ .x = x, .y = @max(shared.terrain.height(x, z), shared.terrain.height(s.x, s.z) - 9) + 1.6 + 1.4 * hash(fi, 23), .z = z };
                const away = at.sub(v.eye).length();
                const fade = std.math.clamp((away - 14) / 26, 0, 1) * std.math.clamp((230 - away) / 80, 0, 1);

                if (fade > 0.02) sprite(cloud, v, at, 7 + 5 * hash(fi, 24), inAir(.{ 206, 214, 222 }), fade * 0.17);
            }
        }

        return;
    }

    if (dust_wet != 1) return;

    for (0..9) |i| {
        const fi: f32 = @floatFromInt(i);
        const cycle = @mod(time * 0.17 + hash(fi, 31), 1);
        const lane = @floor(time * 0.17 + hash(fi, 31));
        const x = @mod(150 * hash(fi + lane * 13, 32) + 34 * cycle - v.eye.x, 150) + v.eye.x - 75;
        const z = @mod(150 * hash(fi + lane * 7, 33) + 16 * cycle - v.eye.z, 150) + v.eye.z - 75;
        const at = Vec3{ .x = x, .y = shared.terrain.height(x, z) + 0.7, .z = z };
        const away = at.sub(v.eye).length();
        const fade = std.math.clamp((away - 12) / 18, 0, 1) * std.math.clamp((72 - away) / 16, 0, 1) * @sin(cycle * std.math.pi);

        if (fade > 0.02) sprite(cloud, v, at, 3.4 + 4.5 * cycle, inAir(.{ 214, 178, 138 }), fade * 0.20);
    }
}

fn launchSmoke(fx: Fx, v: View) void {
    rlgl.rlSetTexture(fx.mist.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (speedfeel.puffs, 0..) |p, i| {
        const shape = speedfeel.puffShape(p) orelse continue;
        if (!v.visible(shape.at, (shape.length + shape.width) * 0.5)) continue;
        const across = p.along.cross(shape.at.sub(v.eye)).normalize();
        const side = if (across.dot(v.up) < 0) across.neg() else across;
        const half = [2]Vec3{ p.along.scale(shape.length * 0.5), side.scale(shape.width * 0.5) };
        const col = inAir(.{ 214, 210, 204 });
        const near: f32 = if (i % 4 < 2) 0 else 1;
        const low: f32 = if (i % 3 == 0) 0 else 1;
        const a = shape.at.sub(half[0]).sub(half[1]);
        const b = shape.at.add(half[0]).sub(half[1]);
        const c = shape.at.add(half[0]).add(half[1]);
        const d = shape.at.sub(half[0]).add(half[1]);

        rlgl.rlColor4ub(@intFromFloat(@min(255, col[0])), @intFromFloat(@min(255, col[1])), @intFromFloat(@min(255, col[2])), byte(shape.alpha));
        rlgl.rlTexCoord2f(near, low);
        rlgl.rlVertex3f(a.x, a.y, a.z);
        rlgl.rlTexCoord2f(1 - near, low);
        rlgl.rlVertex3f(b.x, b.y, b.z);
        rlgl.rlTexCoord2f(1 - near, 1 - low);
        rlgl.rlVertex3f(c.x, c.y, c.z);
        rlgl.rlTexCoord2f(near, 1 - low);
        rlgl.rlVertex3f(d.x, d.y, d.z);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

pub fn drawnOut(eye: Vec3, up: Vec3, at: Vec3, along: Vec3, length: f32, width: f32) [2]Vec3 {
    const ray = at.sub(eye).normalize();
    const flat = along.sub(ray.scale(along.dot(ray)));
    const reach = flat.length();
    const axis = (if (reach > 0.02) flat else up.sub(ray.scale(up.dot(ray)))).normalize();
    const across = ray.cross(axis);
    const flip: f32 = if (across.dot(up) < 0) -0.5 else 0.5;

    return .{ axis.scale(@max(reach * length, width) * 0.5), across.scale(width * flip) };
}

pub fn dust(fx: Fx, v: View, g: *const game_mod.Game) void {
    const tint = inAir(dustColor());

    for (g.impacts.items, 0..) |im, index| {
        if (!im.active) continue;
        if (waterfx.wetHit(index)) |contact| {
            const t = shared.math.clamp01((contact.initial_life - im.life) / 0.23);
            if (t >= 1) continue;
            const at = Vec3{ .x = im.pos.x, .y = contact.level, .z = im.pos.z };
            // Reuse the dust batch for a short, translucent fan of mist.
            const drift = dir(im.seed * 59, 0).scale(0.035 + 0.15 * t);
            const tip = at.add(.{ .x = drift.x, .y = 0.58 * t * (1 - t), .z = drift.z });

            sprite(fx, v, tip, 0.105 + 0.13 * t, inAir(.{ 184, 216, 224 }), (1 - t) * 0.52);

            continue;
        }

        if (energy.of(im.gun)) |style| {
            scorched(fx, v, im, style);

            continue;
        }

        const age = @max(0, im.initial_life - im.life) / 0.46;
        if (age >= 1 or im.material == .glass or im.material == .metal) continue;

        const seed = im.seed * 53.0;
        const visible = ease((im.pos.distance(v.eye) - 0.18) / 1.3);
        for (0..3) |i| {
            const fi: f32 = @floatFromInt(i);
            const d = dir(seed, fi);
            const at = im.pos.add(d.scale(0.022 + age * 0.13)).add(.{ .y = age * 0.15 });

            sprite(fx, v, at, 0.085 + age * 0.27, tint, (1 - age) * (1 - age) * 0.24 * dust_wet * visible);
        }
    }
}

fn powder(fx: Fx, v: View, scale: f32, seed: f32) void {
    const s = 0.4 * scale;
    const m = v.muzzle;
    const f = v.forward;

    sprite(fx, v, m.add(f.scale(0.017)), 0.13 * s, .{ 255, 248, 220 }, 0.91);
    sprite(fx, v, m.add(f.scale(0.025)), 0.3 * s, .{ 255, 170, 60 }, 0.42);
    streak(fx, v, m, m.add(f.scale(0.3 * s)), 0.072 * s, .{ 255, 190, 80 }, 0.75);

    for (0..4) |i| {
        const fi: f32 = @floatFromInt(i);
        const ang = fi * 1.5708 + hash(seed, fi) * 0.6;
        const out = v.right.scale(@cos(ang)).add(v.up.scale(@sin(ang)));

        const reach = 0.06 + hash(seed, fi + 7) * 0.09;

        ribbon(fx, v, m.add(f.scale(0.012)), m.add(f.scale(0.04)).add(out.scale(reach * s)), 0.028 * s, 0.002, .{ 255, 184, 92 }, 0.75, 0);
    }
}

fn burstOut(fx: Fx, v: View, glow: f32, time: f32, style: energy.Style) void {
    const rail = v.up.scale(style.apart * 0.5);
    const m = v.muzzle.add(v.forward.scale(0.02)).add(rail);

    if (style.apart > 0) {
        var low = style;
        low.apart = 0;

        var under = v;
        under.muzzle = v.muzzle.sub(rail);

        burstOut(fx, under, glow, time, low);
    }

    const k = std.math.clamp(glow, 0, 1);
    const size = style.flash * (0.55 + 0.45 * k) * (if (style.held) 0.72 + 0.05 * @sin(time * 34) else @as(f32, 1));

    sprite(fx, v, m, 0.3 * size, style.edge, 0.42 * k);
    sprite(fx, v, m, 0.14 * size, style.edge, 0.8 * k);
    sprite(fx, v, m, 0.065 * size, style.core, k);

    if (style.held) return;

    const spread = 0.05 + 0.1 * (1 - k);

    for (0..6) |i| {
        const ang = @as(f32, @floatFromInt(i)) * std.math.tau / 6.0 + 0.5;
        const out = v.right.scale(@cos(ang)).add(v.up.scale(@sin(ang)));

        ribbon(fx, v, m.add(out.scale(spread * 0.5 * size)), m.add(out.scale((spread + 0.05) * size)), 0.014 * size, 0.002, style.edge, 0.7 * k, 0);
    }
}

pub fn flashAt(fx: Fx, v: View, g: *const game_mod.Game, on_top: bool) void {
    const glow = g.stream.glow(g.arsenal.current().weapon);

    const powder_left = g.arsenal.flash - (0.05 - 1.0 / 30.0);
    if (powder_left <= 0 and energy.of(g.arsenal.current().weapon) == null) return;
    if ((g.arsenal.flash <= 0 and glow <= 0.01) or (g.scoped() and (!g.arsenal.spec().look.irons or g.arsenal.spec().class == .sniper))) return;

    rlgl.rlDrawRenderBatchActive();
    if (on_top) rlgl.rlDisableDepthTest();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginBlendMode(rl.BLEND_ADDITIVE);

    const seed = g.time * 13.0;
    const s = (0.8 + hash(seed, 1) * 0.5) * (if (g.arsenal.spec().class == .launcher) 0.56 - 0.31 * g.ads else 1);

    if (energy.of(g.arsenal.current().weapon)) |style| {
        if (glow > 0.01) burstOut(fx, v, glow, g.time, style);
        if (style.shape == .slug) coils(fx, v, g.stream.since, style);
    } else {
        powder(fx, v, s * (0.56 + 0.44 * ease(powder_left * 30)), seed);
    }

    rl.EndBlendMode();
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableDepthMask();
    rlgl.rlEnableDepthTest();
    rlgl.rlEnableBackfaceCulling();
}
