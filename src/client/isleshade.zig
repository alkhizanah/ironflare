const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const render = @import("render.zig");
const propart = @import("propart.zig");
const bigground = @import("bigground.zig");
const isleforest = @import("isleforest.zig");
const lava = @import("lava.zig");

const plants = shared.maps.battle_plants;
const parts = shared.maps.battle_parts;
const Vec3 = shared.math.Vec3;

const tiles: usize = if (assets.mobile) 3 else 4;
const width: c_int = if (assets.mobile) 2048 else 4096;

pub fn bake(r: *gfx.Renderer, set: anytype, scenery: anytype, now: anytype) void {
    const started = rl.GetTime();
    const lean: f32 = if (lava.active()) 130 else 40;
    const half = bigground.map().paint_half;
    const tile = 2 * half / @as(f32, @floatFromInt(tiles));
    const target = rl.LoadRenderTexture(width, width);

    if (target.id == 0) return;

    if (target.texture.id == 0 or !rlgl.rlFramebufferComplete(target.id)) return rl.UnloadRenderTexture(target);

    const cam: rl.Camera3D = .{ .position = .{ .x = 0, .y = @max(400, bigground.peak() + 60), .z = 0 }, .target = .{ .x = 0, .y = 0, .z = 0 }, .up = .{ .x = 0, .y = 0, .z = -1 }, .fovy = half * 2, .projection = rl.CAMERA_ORTHOGRAPHIC };
    const flat = (Vec3{ .x = r.sun_dir.x, .z = r.sun_dir.z }).normalize();
    const span = tile + 2 * lean + 40;
    const had_post = r.post;

    r.dropGround();
    r.post = false;

    for (0..tiles) |j| {
        for (0..tiles) |i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) * tile - half;
            const z = (@as(f32, @floatFromInt(j)) + 0.5) * tile - half;
            const focus: Vec3 = .{ .x = x + flat.x * lean, .z = z + flat.z * lean };
            var view = bigground.overhead(now);

            view.eye = focus;
            propart.Props.shadow_reach = span * 0.75;
            propart.Props.shadow_bush = 0;
            propart.Props.shadow_tree = 0;
            bigground.window = .{ focus.x - span * 0.6, focus.z - span * 0.6, focus.x + span * 0.6, focus.z + span * 0.6 };
            r.beginStatic(focus, span);
            render.statics(r, set, scenery, view);
            isleforest.cast(r, scenery, focus, 0, span * 0.75);
            r.endShadow();

            bigground.window = .{ x - tile / 2, z - tile / 2, x + tile / 2, z + tile / 2 };
            r.ground_bake = .baking;
            rl.BeginTextureMode(target);
            rlgl.rlEnableScissorTest();
            rlgl.rlScissor(
                @intCast(i * @as(usize, @intCast(width)) / tiles),
                @intCast((tiles - 1 - j) * @as(usize, @intCast(width)) / tiles),
                @intCast(@as(usize, @intCast(width)) / tiles + 1),
                @intCast(@as(usize, @intCast(width)) / tiles + 1),
            );
            picture(r, cam);
            rlgl.rlDisableScissorTest();
            rl.EndTextureMode();
        }
    }

    bigground.window = null;
    lava.glow(r, cam, target);

    const bare_width = if (@import("strain.zig").weak) 2048 else width;
    const bare = rl.LoadRenderTexture(bare_width, bare_width);
    const with_bare = bare.id != 0 and bare.texture.id != 0 and rlgl.rlFramebufferComplete(bare.id);

    if (with_bare) {
        r.static_shadow = false;
        r.ground_bake = .baking;
        rl.BeginTextureMode(bare);
        picture(r, cam);
        rl.EndTextureMode();
        r.static_shadow = true;
    } else if (bare.id != 0) rl.UnloadRenderTexture(bare);

    r.post = had_post;

    const color = finish(target, true);

    r.useGroundLit(color, if (with_bare) finish(bare, false) else color, false);
    std.debug.print("island shade {d:.0} ms\n", .{(rl.GetTime() - started) * 1000});
}

fn picture(r: *gfx.Renderer, cam: rl.Camera3D) void {
    r.begin(cam, 0);
    rlgl.rlDisableColorBlend();
    bigground.drawBake(r);
    rlgl.rlEnableColorBlend();
    r.end();
}

fn finish(target: rl.RenderTexture2D, mips: bool) rl.Texture2D {
    rlgl.rlFramebufferAttach(target.id, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rlgl.rlUnloadFramebuffer(target.id);

    var color = target.texture;

    if (mips) rl.GenTextureMipmaps(&color);

    rl.SetTextureFilter(color, if (mips) rl.TEXTURE_FILTER_TRILINEAR else rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(color, rl.TEXTURE_WRAP_CLAMP);

    return color;
}

const Sheet = struct {
    n: usize,
    half: f32,
    texel: f32,

    fn cell(s: Sheet, v: f32) usize {
        return @intFromFloat(std.math.clamp((v + s.half) / s.texel, 0, @as(f32, @floatFromInt(s.n - 1))));
    }

    fn at(s: Sheet, i: usize) f32 {
        return (@as(f32, @floatFromInt(i)) + 0.5) * s.texel - s.half;
    }
};

fn fade(from: f32, to: f32, v: f32) f32 {
    const t = std.math.clamp((v - from) / (to - from), 0, 1);

    return 1 - t * t * (3 - 2 * t);
}

fn deepen(to: *u8, v: f32) void {
    to.* = @max(to.*, @as(u8, @intFromFloat(std.math.clamp(v, 0, 1) * 255)));
}

pub fn settle(pixels: []u8, n: usize, half: f32) void {
    const gpa = std.heap.page_allocator;
    const s: Sheet = .{ .n = n, .half = half, .texel = 2 * half / @as(f32, @floatFromInt(n)) };
    const dim = gpa.alloc(u8, n * n) catch return;
    defer gpa.free(dim);
    const litter = gpa.alloc(u8, n * n) catch return;
    defer gpa.free(litter);

    @memset(dim, 0);
    @memset(litter, 0);
    crowns(s, dim, litter);
    feet(s, dim);

    for (0..n * n) |i| {
        if (dim[i] == 0 and litter[i] == 0) continue;

        const c = pixels[i * 4 ..][0..3];
        const fallen = @as(f32, @floatFromInt(litter[i])) / 255;
        const keep = 1 - @as(f32, @floatFromInt(dim[i])) / 255;
        const turf = shared.terrain.current == .battle_volcano and @as(u32, c[1]) * 100 > @as(u32, c[0]) * 97;
        const leaves: [3]f32 = if (turf) .{ 80, 86, 50 } else .{ 104, 88, 56 };

        for (c, leaves) |*v, leaf| {
            const old: f32 = @floatFromInt(v.*);

            v.* = @intFromFloat(std.math.clamp((old + (leaf - old) * fallen) * keep, 0, 255));
        }
    }
}

fn crowns(s: Sheet, dim: []u8, litter: []u8) void {
    const trees = bigground.map().trees;

    for (plants.list.items) |p| {
        if (p.kind >= trees.len) continue;

        const tree = trees[p.kind];
        const wide = @max(tree.crown.reach * p.scale, 1.2);
        const wild = if (shared.terrain.current == .battle_island) 0.12 + 0.88 * std.math.clamp(bigground.map().wooded(p.pos.x, p.pos.z) * 1.6 - 0.4, 0, 1) else 1;
        const dark: f32 = switch (tree.form) {
            .palm => 0.22,
            .slim => 0.40,
            else => 0.28,
        };
        const leafy: f32 = switch (tree.form) {
            .palm => 0.25,
            .slim => 0.35,
            else => 0.62,
        };
        const far = wide * 1.35;

        for (s.cell(p.pos.z - far)..s.cell(p.pos.z + far) + 1) |j| {
            for (s.cell(p.pos.x - far)..s.cell(p.pos.x + far) + 1) |i| {
                const gap = std.math.hypot(s.at(i) - p.pos.x, s.at(j) - p.pos.z) / wide;
                const ragged = plants.hash(@intCast(i), @intCast(j), 311) - 0.5;

                deepen(&dim[j * s.n + i], (if (@import("flora.zig").off()) dark else dark * 0.5) * fade(0.1, 1.3, gap));
                deepen(&litter[j * s.n + i], leafy * wild * fade(0.35, 1.3, gap + ragged * 0.5));
            }
        }
    }
}

fn feet(s: Sheet, dim: []u8) void {
    for (parts.list.items) |p| {
        if (!p.solid or p.shape == .hidden or p.inside or p.max.y - p.min.y < 0.7) continue;

        const x = (p.min.x + p.max.x) / 2;
        const z = (p.min.z + p.max.z) / 2;

        if (p.min.y - shared.terrain.height(x, z) > 1.2) continue;

        const spread = std.math.clamp((p.max.y - p.min.y) * 0.75, 1.2, 2.6);

        for (s.cell(p.min.z - spread)..s.cell(p.max.z + spread) + 1) |j| {
            for (s.cell(p.min.x - spread)..s.cell(p.max.x + spread) + 1) |i| {
                const dx = @max(p.min.x - s.at(i), s.at(i) - p.max.x, 0);
                const dz = @max(p.min.z - s.at(j), s.at(j) - p.max.z, 0);

                deepen(&dim[j * s.n + i], 0.42 * fade(0, spread, std.math.hypot(dx, dz)));
            }
        }
    }
}
