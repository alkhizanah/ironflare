const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const palette = @import("palette.zig");
const game_mod = @import("game.zig");
const tennis = @import("tennis.zig");
const fx_mod = @import("fx.zig");
const strokes = @import("swing.zig");
const cover = @import("cover.zig");
const models = @import("models.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Builder = mesh.Builder;
const Fx = fx_mod.Fx;
const View = fx_mod.View;
const Game = game_mod.Game;

const apron: f32 = 0.95;
const line_half: f32 = 0.032;
const mat_up: f32 = 0.035;
const cell: f32 = 0.62;
const cuts_most = 64;
const net_cells: f32 = 0.055;
const net_pixels = 64;
const net_squares = 4;
const mat_layer: u8 = 23;

const turf: [3]f32 = .{ 28, 92, 78 };
const border: [3]f32 = .{ 40, 49, 58 };
const chalk: [3]f32 = .{ 236, 236, 228 };
const amber: [3]f32 = .{ 255, 196, 74 };
const cream: [3]f32 = .{ 245, 245, 246 };
const ripe: [3]f32 = .{ 120, 255, 150 };
const danger: [3]f32 = .{ 255, 38, 26 };
const white: [3]f32 = .{ 255, 252, 240 };

const Key = struct { at: Vec3 = .{ .y = -999 }, along: Vec3 = .{}, wide: f32 = 0 };

var built: Key = .{};
var mat: ?rl.Mesh = null;
var netting: ?rl.Texture2D = null;

pub fn colorOf(shot: tennis.Shot) [3]f32 {
    return switch (shot) {
        .smash => .{ 255, 96, 24 },
        .drive => .{ 255, 196, 40 },
        .clear => .{ 60, 176, 255 },
        .lift => .{ 40, 226, 178 },
        .drop => .{ 184, 110, 255 },
        .net => .{ 255, 112, 206 },
    };
}

fn mix(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ std.math.lerp(a[0], b[0], k), std.math.lerp(a[1], b[1], k), std.math.lerp(a[2], b[2], k) };
}

fn hash(x: f32, z: f32) f32 {
    const s = @sin(x * 12.9898 + z * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn noise(x: f32, z: f32) f32 {
    const ix = @floor(x);
    const iz = @floor(z);
    const fx = x - ix;
    const fz = z - iz;
    const ux = fx * fx * (3 - 2 * fx);
    const uz = fz * fz * (3 - 2 * fz);

    return std.math.lerp(std.math.lerp(hash(ix, iz), hash(ix + 1, iz), ux), std.math.lerp(hash(ix, iz + 1), hash(ix + 1, iz + 1), ux), uz);
}

const Cuts = struct {
    at: [cuts_most]f32 = undefined,
    n: usize = 0,

    fn edge(c: *Cuts, x: f32) void {
        for (c.at[0..c.n]) |have| if (@abs(have - x) < 0.001) return;

        if (c.n == cuts_most) return;

        c.at[c.n] = x;
        c.n += 1;
    }

    fn line(c: *Cuts, x: f32) void {
        c.edge(x - line_half);
        c.edge(x + line_half);
    }

    fn fill(c: *Cuts, far: f32) void {
        c.edge(-far);
        c.edge(far);
        std.mem.sort(f32, c.at[0..c.n], {}, std.sort.asc(f32));

        const had = c.n;

        for (0..had - 1) |i| {
            const a = c.at[i];
            const b = c.at[i + 1];
            const parts: usize = @intFromFloat(@ceil((b - a) / cell));

            for (1..@max(1, parts)) |k| c.edge(std.math.lerp(a, b, @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(parts))));
        }

        std.mem.sort(f32, c.at[0..c.n], {}, std.sort.asc(f32));
    }
};

fn near(x: f32, line: f32) bool {
    return @abs(x - line) < line_half;
}

fn paintAt(x: f32, z: f32) [3]f32 {
    const wide = tennis.half_width - line_half;
    const far = tennis.half_length - line_half;
    const ax = @abs(x);
    const az = @abs(z);
    const short = far * tennis.short_line;

    if (ax > wide + line_half or az > far + line_half) return border;
    if (near(ax, wide) or near(az, far) or near(az, short)) return chalk;
    if (az > short and near(x, 0)) return chalk;
    if (!tennis.duel and (near(ax, wide * tennis.single_line) or near(az, far * tennis.long_line))) return chalk;

    return turf;
}

fn worn(rgb: [3]f32, x: f32, z: f32) palette.Rgb {
    const soft = noise(x * 0.8 + 40, z * 0.8 + 40) * 0.6 + noise(x * 2.7 + 9, z * 2.7 + 9) * 0.4;
    const scuff = std.math.clamp(1 - @abs(@abs(z) - tennis.half_length * 0.42) / 2.2, 0, 1) * std.math.clamp(1 - @abs(x) / 2.6, 0, 1);
    const k = 0.9 + 0.2 * soft + 0.07 * scuff * noise(x * 4.1, z * 4.1);

    return .{
        @intFromFloat(std.math.clamp(rgb[0] * k, 0, 255)),
        @intFromFloat(std.math.clamp(rgb[1] * k, 0, 255)),
        @intFromFloat(std.math.clamp(rgb[2] * k, 0, 255)),
    };
}

fn build() void {
    if (mat) |m| rl.UnloadMesh(m);

    cover.refresh();
    models.coverPaint(.{ .at = tennis.state.court.at, .along = tennis.state.court.along, .across = tennis.state.court.across, .wide = tennis.half_width + apron, .long = tennis.half_length + apron });

    const wide = tennis.half_width - line_half;
    const far = tennis.half_length - line_half;
    const c = tennis.state.court;
    var xs: Cuts = .{};
    var zs: Cuts = .{};

    xs.line(0);

    for ([_]f32{ -1, 1 }) |end| {
        xs.line(end * wide);
        zs.line(end * far);
        zs.line(end * far * tennis.short_line);

        if (tennis.duel) continue;

        xs.line(end * wide * tennis.single_line);
        zs.line(end * far * tennis.long_line);
    }

    zs.edge(0);
    xs.fill(tennis.half_width + apron);
    zs.fill(tennis.half_length + apron);

    var high: [cuts_most][cuts_most]Vec3 = undefined;

    for (zs.at[0..zs.n], high[0..zs.n]) |z, *row| {
        for (xs.at[0..xs.n], row[0..xs.n]) |x, *p| {
            p.* = c.spot(x, z);
            p.y = tennis.surface(x, z) + mat_up;
        }
    }

    var b: Builder = .{ .style = .{ .layer = mat_layer } };

    for (0..zs.n - 1) |j| {
        for (0..xs.n - 1) |i| {
            const x = [2]f32{ xs.at[i], xs.at[i + 1] };
            const z = [2]f32{ zs.at[j], zs.at[j + 1] };
            const rgb = paintAt((x[0] + x[1]) / 2, (z[0] + z[1]) / 2);
            const q = [4]Vec3{ high[j][i], high[j][i + 1], high[j + 1][i + 1], high[j + 1][i] };
            const k = [4]palette.Rgb{ worn(rgb, x[0], z[0]), worn(rgb, x[1], z[0]), worn(rgb, x[1], z[1]), worn(rgb, x[0], z[1]) };
            const n = [3]Vec3{ math.up, math.up, math.up };

            b.smoothTri(.{ q[0], q[2], q[1] }, n, .{ k[0], k[2], k[1] });
            b.smoothTri(.{ q[0], q[3], q[2] }, n, .{ k[0], k[3], k[2] });
        }
    }

    for ([_]f32{ -1, 1 }) |end| {
        const x = end * (tennis.half_width + 0.03);
        const foot = tennis.ground(x, 0);

        b.style = .{ .color = .{ 46, 50, 56 } };
        b.cylinder(foot, .{ .x = foot.x, .y = c.at.y + tennis.net_height + 0.03, .z = foot.z }, 0.028, 10, true);
        b.cylinder(foot, foot.add(.{ .y = 0.09 }), 0.13, 12, true);
        b.style = .{ .color = .{ 216, 170, 62 } };
        b.cylinder(.{ .x = foot.x, .y = c.at.y + tennis.net_height - 0.1, .z = foot.z }, .{ .x = foot.x, .y = c.at.y + tennis.net_height + 0.045, .z = foot.z }, 0.034, 10, true);
    }

    mat = b.finish();
    built = .{ .at = c.at, .along = c.along, .wide = tennis.half_width };
}

fn weave() rl.Texture2D {
    var img = rl.GenImageColor(net_pixels, net_pixels, .{ .r = 30, .g = 28, .b = 28, .a = 0 });

    defer rl.UnloadImage(img);

    const square = net_pixels / net_squares;

    for (0..net_pixels) |y| {
        for (0..net_pixels) |x| {
            const thick: usize = 3;

            if (x % square >= thick and y % square >= thick) continue;

            const lit: u8 = if (x % square == 0 or y % square == 0) 74 else 40;

            rl.ImageDrawPixel(&img, @intCast(x), @intCast(y), .{ .r = lit, .g = lit - 4, .b = lit - 6, .a = 235 });
        }
    }

    var tex = rl.LoadTextureFromImage(img);

    rl.GenTextureMipmaps(&tex);
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_REPEAT);

    return tex;
}

fn showing(g: *const Game) bool {
    return tennis.active() and !g.racing;
}

fn seen() bool {
    return gfx.sphereVisible(tennis.state.court.at, tennis.half_length + 2);
}

pub fn solid(r: *gfx.Renderer, g: *const Game) void {
    if (!tennis.active() and models.covered()) models.coverPaint(null);
    if (!showing(g) or r.phase == .shadow or !seen()) return;

    const c = &tennis.state.court;

    if (mat == null or !models.covered() or built.wide != tennis.half_width or built.at.distance(c.at) > 0.001 or built.along.distance(c.along) > 0.001) build();

    r.setSurface(.{ .roughness = 0.86 });
    r.draw(mat.?, mesh.identity, false);
    r.setSurface(.{ .roughness = 0.5 });
}

pub fn ballBasis(p: game_mod.Projectile) Basis {
    const st = &tennis.state;

    if (st.phase != .rally or p.vel.length() < 0.1) return Basis.yawed(p.spin);

    const tail = p.vel.normalize().scale(-1);
    const flat = Basis.facing(if (@abs(tail.y) > 0.98) .{ .x = 1 } else math.up.cross(tail).normalize());
    const side = tail.cross(flat.z).normalize();
    const sn = @sin(p.spin);
    const cs = @cos(p.spin);
    const front = flat.z.scale(cs).add(side.scale(sn));
    const k = 1 - math.clamp01(st.hit_age / 0.13);
    const long = 1 - 0.42 * k * @cos((1 - k) * 4.4);
    const wide = 1 + 0.26 * k * @cos((1 - k) * 4.4);

    return .{ .x = tail.cross(front).normalize().scale(wide), .y = tail.scale(long), .z = front.scale(wide) };
}

const Heat = struct { col: [3]f32, speed: f32, fuse: f32 };

fn heatOf(g: *const Game, p: game_mod.Projectile) Heat {
    const st = &tennis.state;

    if (st.phase == .serve) return .{ .col = amber, .speed = 0, .fuse = 0 };

    const speed = math.clamp01(p.vel.length() / 42);
    const fuse = math.clamp01(1 - st.due() / 0.6);
    const blink = 0.72 + 0.28 * @sin(g.time * 46);

    return .{ .col = mix(colorOf(st.shot), danger, fuse * blink), .speed = speed, .fuse = fuse };
}

fn vertex(p: Vec3, u: f32, v: f32) void {
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

fn tint(col: [3]f32, alpha: f32) void {
    rlgl.rlColor4ub(@intFromFloat(std.math.clamp(col[0], 0, 255)), @intFromFloat(std.math.clamp(col[1], 0, 255)), @intFromFloat(std.math.clamp(col[2], 0, 255)), @intFromFloat(math.clamp01(alpha) * 255));
}

const trail_parts = 18;

fn trail(fx: Fx, v: View, f: *const shared.badminton.Flight, now: f32, long: f32, most: f32, width: f32, col: [3]f32, hot: [3]f32, alpha: f32) void {
    if (alpha <= 0.01) return;

    var from = @max(0, now - long);
    const head = f.at(now);
    var gone: f32 = 0;
    var last = head;

    for (1..25) |i| {
        const t = std.math.lerp(now, from, @as(f32, @floatFromInt(i)) / 24);
        const p = f.at(t);

        gone += p.distance(last);
        last = p;

        if (gone < most) continue;

        from = t;

        break;
    }

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    var was: [2]Vec3 = undefined;
    var was_k: f32 = 0;

    for (0..trail_parts + 1) |i| {
        const k = @as(f32, @floatFromInt(i)) / trail_parts;
        const t = std.math.lerp(now, from, k);
        const p = f.at(t);
        const side = f.velocity(t).cross(v.eye.sub(p)).normalize().scale(width * (1 - 0.85 * k) * 0.5);
        const edge = [2]Vec3{ p.sub(side), p.add(side) };

        if (i > 0) {
            tint(mix(hot, col, @min(1, was_k * 3)), alpha * (1 - was_k) * (1 - was_k));
            vertex(was[0], 0.5, 0);
            vertex(was[1], 0.5, 1);
            tint(mix(hot, col, @min(1, k * 3)), alpha * (1 - k) * (1 - k));
            vertex(edge[1], 0.5, 1);
            vertex(edge[0], 0.5, 0);
        }

        was = edge;
        was_k = k;
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn trails(fx: Fx, v: View, h: Heat, body: bool) void {
    const st = &tennis.state;
    const long = 0.25 + 0.15 * h.speed;
    const most = 3.2 + 4.6 * h.speed;
    const wide: f32 = if (body) 0.36 + 0.16 * h.speed else 0.62 + 0.3 * h.speed;
    const strong: f32 = if (body) 0.92 else 0.5;

    if (st.phase == .rally) {
        trail(fx, v, &st.flight, st.t, long, most, wide, h.col, if (body) white else h.col, strong);

        if (st.hits > 1) {
            const k = math.clamp01(st.hit_age / 0.16);

            trail(fx, v, &st.last, st.last_t, long * (1 - k), most, wide * (1 - 0.5 * k), colorOf(st.last_shot), colorOf(st.last_shot), strong * (1 - k));
        }
    } else if (st.phase == .point) {
        const k = math.clamp01(tennis.sincePoint() / 0.22);

        trail(fx, v, &st.flight, st.t, long * (1 - k), most, wide, h.col, h.col, strong * (1 - k));
    }
}

fn swooshes(g: *const Game) void {
    const st = &tennis.state;

    rlgl.rlSetTexture(rlgl.rlGetTextureIdDefault());
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (&strokes.sweeps, &st.swings) |*s, *swing| {
        if (s.n < 2 or g.time - s.t[0] > 0.1) continue;

        const strong: f32 = if (swing.button == .smash) 0.7 else if (swing.button == .drop) 0.2 else 0.4;
        const col = mix(white, colorOf(if (swing.met) swing.shot else .drive), if (swing.met) 0.7 else 0.1);

        for (0..s.n - 1) |i| {
            const a = s.alpha(i, g.time) * strong;
            const b = s.alpha(i + 1, g.time) * strong;

            if (a <= 0.004) break;

            tint(col, a * 0.25);
            vertex(s.root[i], 0, 0);
            tint(col, a);
            vertex(s.tip[i], 0, 0);
            tint(col, b);
            vertex(s.tip[i + 1], 0, 0);
            tint(col, b * 0.25);
            vertex(s.root[i + 1], 0, 0);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn net(v: View) void {
    const c = &tennis.state.court;
    const tex = netting orelse return;
    const wide = tennis.half_width + 0.03;
    const low = tennis.net_height - tennis.net_drop;
    const a = c.spot(-wide, 0);
    const b = c.spot(wide, 0);
    const span = wide * 2 / (net_cells * net_squares);
    const tall = tennis.net_drop / (net_cells * net_squares);
    const dark = fx_mod.inAir(.{ 255, 255, 255 });
    const bright = fx_mod.inAir(chalk);

    _ = v;

    rlgl.rlSetTexture(tex.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(dark, 1);
    vertex(a.add(.{ .y = low }), 0, tall);
    vertex(b.add(.{ .y = low }), span, tall);
    vertex(b.add(.{ .y = tennis.net_height }), span, 0);
    vertex(a.add(.{ .y = tennis.net_height }), 0, 0);
    rlgl.rlEnd();

    rlgl.rlSetTexture(rlgl.rlGetTextureIdDefault());
    rlgl.rlBegin(rlgl.RL_QUADS);

    for ([_][3]f32{ .{ tennis.net_height - 0.07, tennis.net_height, 1 }, .{ low - 0.012, low + 0.012, 0.75 } }) |band| {
        tint(bright, band[2]);
        vertex(a.add(.{ .y = band[0] }), 0, 0);
        vertex(b.add(.{ .y = band[0] }), 0, 0);
        vertex(b.add(.{ .y = band[1] }), 0, 0);
        vertex(a.add(.{ .y = band[1] }), 0, 0);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn pool(fx: Fx, at: Vec3, size: f32, col: [3]f32, alpha: f32) void {
    const c = &tennis.state.court;
    const x = c.across.scale(size);
    const z = c.along.scale(size);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(col, alpha);
    vertex(at.sub(x).sub(z), 0, 0);
    vertex(at.sub(x).add(z), 0, 1);
    vertex(at.add(x).add(z), 1, 1);
    vertex(at.add(x).sub(z), 1, 0);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn floorBelow(p: Vec3) Vec3 {
    return .{ .x = p.x, .y = tennis.floorY(p) + mat_up + 0.03, .z = p.z };
}

fn marks(fx: Fx, v: View, h: Heat) void {
    const st = &tennis.state;
    const c = &st.court;

    if (st.phase != .rally) return;

    const mine = st.hitter != shared.team.of(game_mod.you);
    const at = floorBelow(st.landing);
    const col = if (mine) mix(amber, danger, h.fuse) else cream;
    const alpha: f32 = if (mine) 0.95 else 0.4;
    const in = math.clamp01(st.hit_age / 0.12);

    pool(fx, at, 0.52, col, 0.4 * alpha * in);
    fx_mod.ring(fx, v, at, c.across, c.along, 0.46 + 0.5 * (1 - in), 0.1, col, alpha * in);
}

fn timing(fx: Fx, v: View, g: *const Game, p: Vec3) void {
    const t = tennis.arrival(g) orelse return;

    if (t > 0.62 or t < -0.12) return;

    const now = @abs(t) < shared.badminton.good_s;
    const in = math.clamp01((0.62 - t) / 0.14);
    const col = if (now) ripe else amber;

    if (now) fx_mod.ring(fx, v, p, v.right, v.up, 0.36, 0.075, ripe, 0.95) else fx_mod.ring(fx, v, p, v.right, v.up, 0.36 + (t - shared.badminton.good_s) * 1.9, 0.055, col, 0.8 * in);
}

fn burst(fx: Fx, v: View, additive: bool) void {
    const st = &tennis.state;
    const last: f32 = 0.2 + 0.1 * st.force;

    if (st.hits == 0 or st.hit_age >= last) return;

    const k = st.hit_age / last;
    const col = colorOf(st.shot);
    const size = 0.65 + 0.85 * st.force;
    const open = 1 - (1 - k) * (1 - k);
    const at = st.hit_at;

    if (additive) {
        fx_mod.sprite(fx, v, at, 1.7 * size * (1 - 0.4 * k), col, 0.75 * (1 - k));

        return;
    }

    const rays: usize = if (st.shot == .smash) 11 else if (st.shot == .drop or st.shot == .net) 5 else 8;
    const turn = hash(at.x, at.z + @as(f32, @floatFromInt(st.hits))) * std.math.tau;

    fx_mod.ring(fx, v, at, v.right, v.up, (0.16 + 0.5 * open) * size, (0.12 - 0.09 * k) * size, mix(white, col, 0.4 + 0.6 * k), (1 - k) * 0.95);

    for (0..rays) |i| {
        const fi: f32 = @floatFromInt(i);
        const ang = turn + (fi + 0.5 * hash(fi, turn)) / @as(f32, @floatFromInt(rays)) * std.math.tau;
        const d = v.right.scale(@cos(ang)).add(v.up.scale(@sin(ang)));
        const far = (0.5 + 0.55 * hash(turn, fi)) * size;

        fx_mod.streak(fx, v, at.add(d.scale(far * (0.12 + 0.75 * open))), at.add(d.scale(far * (0.35 + 0.75 * open))), 0.07 * size * (1 - k), mix(white, col, 0.35 + 0.65 * k), 1 - k * k);
    }

    if (k < 0.45) fx_mod.sprite(fx, v, at, 0.5 * size, white, 1 - k / 0.45);
}

pub fn under(fx: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;

    if (netting == null) netting = weave();

    if (seen()) net(v);

    swooshes(g);

    const p = tennis.ball(g) orelse {
        if (tennis.state.phase == .point) trails(fx, v, .{ .col = danger, .speed = 0.6, .fuse = 1 }, true);

        return;
    };
    const h = heatOf(g, p);

    marks(fx, v, h);
    trails(fx, v, h, true);

    const breath = 1 + 0.05 * @sin(g.time * (9 + 26 * h.fuse));

    fx_mod.sprite(fx, v, p.pos, (0.86 + 0.34 * h.speed) * breath, h.col, 0.85);
    timing(fx, v, g, p.pos);
    burst(fx, v, false);
}

pub fn glow(fx: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;

    const p = tennis.ball(g) orelse return;
    const h = heatOf(g, p);
    const floor = floorBelow(p.pos);
    const up = @max(0, p.pos.y - floor.y);
    const shine = 0.75 / (1 + up * up * 0.32);

    trails(fx, v, h, false);
    pool(fx, floor, 1.1 + 0.5 * up, h.col, shine);
    fx_mod.sprite(fx, v, p.pos, 1.7 + 1.1 * h.speed, h.col, 0.6);
    fx_mod.sprite(fx, v, p.pos.add(v.eye.sub(p.pos).normalize().scale(0.16)), 0.42 + 0.14 * h.speed, white, 0.8);
    burst(fx, v, true);

    for (0..tennis.slots) |i| {
        const at = tennis.standing(g, i) orelse continue;
        const chest = at.add(.{ .y = 1.15 });
        const gap = chest.distance(p.pos);

        if (gap > 2.6) continue;

        const toward = p.pos.sub(chest).normalize().scale(0.2).add(v.eye.sub(chest).normalize().scale(0.3));

        fx_mod.sprite(fx, v, chest.add(toward), 1.15, h.col, 0.32 * (1 - gap / 2.6));
    }
}

test "the court mat has a line wherever a badminton court has one" {
    tennis.duel = false;

    const wide = tennis.half_width - line_half;
    const far = tennis.half_length - line_half;

    try std.testing.expectEqual(chalk, paintAt(wide, 1));
    try std.testing.expectEqual(chalk, paintAt(1, -far));
    try std.testing.expectEqual(chalk, paintAt(1, far * tennis.short_line));
    try std.testing.expectEqual(chalk, paintAt(0, far * 0.6));
    try std.testing.expectEqual(turf, paintAt(0, far * 0.1));
    try std.testing.expectEqual(border, paintAt(wide + 0.5, 0));
}
