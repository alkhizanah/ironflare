const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const mips = @import("mips.zig");
const tennis = @import("tennis.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const tau = std.math.tau;

const page: usize = if (assets.mobile) 256 else 512;
const grow: f32 = @as(f32, @floatFromInt(page)) / 512;
const levels = 7;
const mesh_squares = 8;
const square_m: f32 = 0.019;
const tile_m: f32 = mesh_squares * square_m;
const chalk_m: f32 = 1.6;
const chalk_half: f32 = 0.08;
const tape_m: f32 = 0.6;
const paint_m: f32 = 0.5;
const tape_tall: f32 = 0.075;
const middle_drop: f32 = 0.026;
const post_r: f32 = 0.021;

const Strip = struct { lo: f32, hi: f32 };

const web: Strip = .{ .lo = 64, .hi = 576 };
const canvas: Strip = .{ .lo = 644, .hi = 764 };
const enamel: Strip = .{ .lo = 772, .hi = 828 };
const steel: Strip = .{ .lo = 836, .hi = 892 };
const dust: Strip = .{ .lo = 900, .hi = 1020 };

const Kind = enum(u8) { fixed = 0, web = 1, ground = 2, shade = 3, tape = 4 };
const Rgba = [4]u8;

const white: Rgba = .{ 255, 255, 255, 255 };
const rubber: Rgba = .{ 34, 34, 36, 255 };
const cable: Rgba = .{ 226, 230, 236, 255 };
const rope: Rgba = .{ 236, 226, 204, 255 };
const hem: Rgba = .{ 74, 58, 46, 255 };

var atlas: ?rl.Texture2D = null;
var veil: ?rl.Mesh = null;
var posts: ?rl.Mesh = null;
var built: Key = .{};

const Key = struct { at: Vec3 = .{ .y = -999 }, along: Vec3 = .{}, wide: f32 = 0, sun: Vec3 = .{} };

fn hash(x: f32, z: f32) f32 {
    const s = @sin(x * 12.9898 + z * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn cellHash(ix: i32, iy: i32, seed: u32) f32 {
    var h: u32 = @as(u32, @bitCast(ix)) *% 0x8da6b343 +% @as(u32, @bitCast(iy)) *% 0xd8163841 +% seed *% 0xcb1ab31f;

    h = (h ^ (h >> 13)) *% 0x5bd1e995;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535;
}

fn grain(x: f32, y: f32, round: i32, seed: u32) f32 {
    const ix: i32 = @intFromFloat(@floor(x));
    const iy: i32 = @intFromFloat(@floor(y));
    const fx = x - @floor(x);
    const fy = y - @floor(y);
    const ux = fx * fx * (3 - 2 * fx);
    const uy = fy * fy * (3 - 2 * fy);
    const a = @mod(ix, round);
    const b = @mod(ix + 1, round);

    return std.math.lerp(
        std.math.lerp(cellHash(a, iy, seed), cellHash(b, iy, seed), ux),
        std.math.lerp(cellHash(a, iy + 1, seed), cellHash(b, iy + 1, seed), ux),
        uy,
    );
}

fn smooth(lo: f32, hi: f32, x: f32) f32 {
    const k = std.math.clamp((x - lo) / (hi - lo), 0, 1);

    return k * k * (3 - 2 * k);
}

const Texel = struct {
    rgb: [3]f32,
    a: f32 = 1,

    fn bytes(t: Texel) Rgba {
        var out: Rgba = undefined;

        for (out[0..3], t.rgb) |*o, c| o.* = @intFromFloat(std.math.clamp(c, 0, 255));

        out[3] = @intFromFloat(std.math.clamp(t.a, 0, 1) * 255);

        return out;
    }
};

fn blend(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ std.math.lerp(a[0], b[0], k), std.math.lerp(a[1], b[1], k), std.math.lerp(a[2], b[2], k) };
}

fn knot(i: i32, j: i32) [2]f32 {
    const a = @mod(i, mesh_squares);
    const b = @mod(j, mesh_squares);

    return .{ (cellHash(a, b, 3) - 0.5) * 0.13, (cellHash(a, b, 4) - 0.5) * 0.13 };
}

const Strand = struct { off: f32, run: f32 };

fn strand(across: f32, along: f32, upright: bool) Strand {
    const near: i32 = @intFromFloat(@round(across));
    const j: i32 = @intFromFloat(@floor(along));
    const t = along - @floor(along);
    const a = if (upright) knot(near, j) else knot(j, near);
    const b = if (upright) knot(near, j + 1) else knot(j + 1, near);
    const side: usize = if (upright) 0 else 1;
    const bow = (cellHash(@mod(near, mesh_squares), @mod(j, mesh_squares), if (upright) 7 else 8) - 0.5) * 0.17;
    const middle = std.math.lerp(a[side], b[side], t) + bow * 4 * t * (1 - t);

    return .{ .off = across - @as(f32, @floatFromInt(near)) - middle, .run = along };
}

fn twine(x: f32, y: f32) Texel {
    const u = x / 64;
    const v = y / 64;
    const dark = [3]f32{ 58, 43, 32 };
    const lit = [3]f32{ 176, 148, 116 };
    const soft = 0.5 / (64 * grow);
    const thick: f32 = 0.046;
    var out: Texel = .{ .rgb = dark, .a = 0 };

    for ([_]bool{ true, false }) |upright| {
        const s = if (upright) strand(u, v, true) else strand(v, u, false);
        const fat = thick * (1 + 0.16 * @sin(s.run * tau * 3 + 1.7));
        const a = 1 - smooth(fat - soft, fat + soft, @abs(s.off));

        if (a <= 0) continue;

        const c = std.math.clamp(s.off / fat, -1, 1);
        const round = @sqrt(@max(0, 1 - c * c));
        const ply = 0.5 + 0.5 * @sin((s.run * 7 + c * 0.42) * tau);
        const shine = std.math.clamp(round * (0.24 + 0.5 * ply) + @max(0, -c) * 0.3, 0, 1);

        out = .{ .rgb = blend(blend(.{ 30, 22, 17 }, dark, round), lit, shine * 0.62), .a = @max(a, out.a) };
    }

    const i: i32 = @intFromFloat(@round(u));
    const j: i32 = @intFromFloat(@round(v));
    const k = knot(i, j);
    const dx = u - @as(f32, @floatFromInt(i)) - k[0];
    const dy = v - @as(f32, @floatFromInt(j)) - k[1];
    const r = @sqrt(dx * dx * 0.8 + dy * dy * 1.25 + dx * dy * 0.7);
    const lump: f32 = 0.098;
    const a = 1 - smooth(lump - soft * 1.4, lump + soft * 1.4, r);

    if (a > 0) {
        const top = std.math.clamp((-dx - dy) / lump * 0.45 + 0.42, 0, 1);
        const wrap = 0.5 + 0.5 * @sin((dx - dy) / lump * 5.5);
        const rgb = blend(blend(.{ 26, 19, 15 }, dark, 1 - r / lump * 0.6), lit, top * (0.3 + 0.45 * wrap) * 0.8);

        out = .{ .rgb = blend(out.rgb, rgb, a), .a = @max(out.a, a) };
    }

    return out;
}

fn cloth(x: f32, y: f32) Texel {
    const v = (y - canvas.lo) / (canvas.hi - canvas.lo);
    const u = x / 512;
    const pull = smooth(0.05, 0.8, v);
    const warp = grain(u * 5, v * 1.6, 5, 21) - 0.5;
    const lean = u + v * 0.034;
    const folds = grain(lean * 15 + warp * 0.5, v * 0.7, 15, 25) * 0.62 + grain((u - v * 0.022) * 31 + warp, v * 1.1, 31, 26) * 0.38;
    const ridge = 1 - @abs(folds * 2 - 1);
    const slope = grain((lean + 0.006) * 15 + warp * 0.5, v * 0.7, 15, 25) - grain((lean - 0.006) * 15 + warp * 0.5, v * 0.7, 15, 25);
    const fine = @sin(x * 1.57) * @sin(y * 1.57);
    var shade: f32 = 0.94 - 0.24 * (0.25 + 0.75 * pull) * (1 - smooth(0.0, 1.0, ridge)) + 1.5 * slope * (0.3 + 0.7 * pull) + 0.02 * fine;

    shade -= 0.1 * smooth(0.9, 1.0, v);

    for ([_]f32{ 0.76, 0.86 }) |row| {
        const d = (v - row) * (canvas.hi - canvas.lo);
        const dash = @mod(x + row * 40, 9.142857);

        shade -= 0.14 * (1 - smooth(1.2, 5, @abs(d)));

        if (@abs(d) < 1.5 and dash < 6.2) shade += 0.17 else if (@abs(d) < 1.7) shade -= 0.14;
    }

    const stain = smooth(0.45, 0.9, grain(u * 3, v * 1.2, 3, 23) * 0.5 + grain(u * 34, v * 9, 34, 24) * 0.5);
    const base = blend(.{ 208, 206, 199 }, .{ 158, 143, 119 }, stain * 0.14 + 0.1 * smooth(0.65, 1, v));

    return .{ .rgb = .{ base[0] * shade, base[1] * shade, base[2] * shade } };
}

fn coat(x: f32, y: f32) Texel {
    const u = x / 512;
    const v = (y - 768) / 64;
    const patch = grain(u * 34, v * 4.2, 34, 31) * 0.5 + grain(u * 88, v * 11, 88, 32) * 0.34 + grain(u * 170, v * 21, 170, 33) * 0.16 + 0.1 * (grain(u * 4, v, 4, 30) - 0.5);
    const soft = grain(u * 5, v * 2, 5, 34);
    const chip = smooth(0.715, 0.745, patch);
    const rim = smooth(0.67, 0.72, patch) * (1 - chip);
    const scratch = smooth(0.8, 0.92, grain(u * 6, v * 30, 6, 35)) * smooth(0.5, 0.75, grain(u * 14, v * 3, 14, 36));
    const grime = smooth(0.45, 0.85, grain(u * 9, v * 1.3, 9, 39));
    const k = 0.86 + 0.24 * soft + 0.1 * (grain(u * 120, v * 15, 120, 37) - 0.5) - 0.2 * grime;
    var rgb = [3]f32{ 27 * k, 46 * k, 68 * k };

    rgb = blend(rgb, .{ 92, 108, 120 }, scratch * 0.55);
    rgb = blend(rgb, .{ 66, 42, 28 }, rim * 0.8);
    rgb = blend(rgb, blend(.{ 92, 58, 38 }, .{ 118, 112, 104 }, smooth(0.35, 0.7, grain(u * 60, v * 9, 60, 38))), chip * 0.9);

    return .{ .rgb = rgb };
}

fn metal(x: f32, y: f32) Texel {
    const u = x / 512;
    const v = (y - 832) / 64;
    const lay = 0.5 + 0.5 * @sin((u * 128 + v * 3) * tau);
    const k = 184 + 9 * lay + 52 * (grain(u * 24, v * 26, 24, 41) - 0.5) - 44 * smooth(0.5, 0.85, grain(u * 14, v * 3, 14, 42));

    return .{ .rgb = .{ k, k * 0.99, k * 0.965 } };
}

fn chalk(x: f32, y: f32) Texel {
    const u = x / 512;
    const v = ((y - dust.lo) / (dust.hi - dust.lo) - 0.5) * 2;
    const drift = (grain(u * 5, 0.5, 5, 51) - 0.5) * 0.2;
    const wide = 0.42 + 0.17 * (grain(u * 9, 3.5, 9, 52) - 0.5) + 0.1 * (grain(u * 40, 6.5, 40, 53) - 0.5);
    const d = @abs(v - drift);
    const pore = grain(u * 210, v * 24, 210, 54);
    const bump = grain(u * 84, v * 10, 84, 55);
    const drag = grain(u * 26, v * 15, 26, 56);
    const gap = grain(u * 7, v * 0.8, 7, 57) * 0.65 + grain(u * 19, v * 1.5, 19, 58) * 0.35;
    const press = 0.56 + 0.62 * smooth(0.2, 0.62, gap);
    const body = 1 - smooth(wide - 0.14, wide + 0.1, d + (bump - 0.5) * 0.26);
    const take = smooth(0.2, 0.62, press * 0.7 + (pore - 0.5) * 0.75 + (drag - 0.5) * 0.45 + (bump - 0.5) * 0.4);
    const haze = 0.2 * @exp(-(d * d) / 0.34) * (0.35 + 0.65 * grain(u * 12, v * 2, 12, 59)) * (1 - smooth(0.72, 1, @abs(v)));
    const tone = 226 + 26 * bump;

    return .{ .rgb = .{ tone, tone, tone }, .a = @min(0.96, haze + body * take * 0.92 * press) };
}

fn paint(x: f32, y: f32) Texel {
    if (y < 640) return twine(x, y);
    if (y < 768) return cloth(x, std.math.clamp(y, canvas.lo, canvas.hi));
    if (y < 832) return coat(x, y);
    if (y < 896) return metal(x, y);

    return chalk(x, y);
}

fn drawAtlas() ?rl.Texture2D {
    const gpa = std.heap.page_allocator;
    var total: usize = 0;

    for (0..levels) |l| total += (page >> @intCast(l)) * (page * 2 >> @intCast(l));

    const data = gpa.alloc(Rgba, total) catch return null;

    defer gpa.free(data);

    for (0..page * 2) |y| {
        for (0..page) |x| {
            data[y * page + x] = paint((@as(f32, @floatFromInt(x)) + 0.5) / grow, (@as(f32, @floatFromInt(y)) + 0.5) / grow).bytes();
        }
    }

    var from: usize = 0;
    var w = page;

    for (1..levels) |_| {
        const src = data[from..][0 .. w * w * 2];
        const half = w / 2;
        const dst = data[from + src.len ..][0 .. half * half * 2];

        for (0..half * 2) |y| {
            for (0..half) |x| {
                const four = [4]Rgba{ src[y * 2 * w + x * 2], src[y * 2 * w + x * 2 + 1], src[(y * 2 + 1) * w + x * 2], src[(y * 2 + 1) * w + x * 2 + 1] };
                var sum: [3]u32 = @splat(0);
                var a: u32 = 0;

                for (four) |t| {
                    const weight = @as(u32, t[3]) + 1;

                    for (&sum, t[0..3]) |*s, c| s.* += c * weight;

                    a += t[3];
                }

                const heavy = a + 4;

                dst[y * half + x] = .{ @intCast(sum[0] / heavy), @intCast(sum[1] / heavy), @intCast(sum[2] / heavy), @intCast((a + 2) / 4) };
            }
        }

        from += src.len;
        w = half;
    }

    from = 0;
    w = page;

    for (0..levels) |l| {
        const step: f32 = @as(f32, @floatFromInt(l)) + (if (assets.mobile) @as(f32, 1) else 0);
        const thicker = 1 + 0.2 * @max(0, step - 1);
        const bolder = 1 + 0.07 * step;
        const rows = w * 2;

        for (data[from..][0 .. w * rows], 0..) |*t, i| {
            const y = @as(f32, @floatFromInt(i / w)) / @as(f32, @floatFromInt(rows)) * 1024;
            const gain = if (y < 640) thicker else if (y >= 896) bolder else continue;

            t[3] = @intFromFloat(@min(255, @as(f32, @floatFromInt(t[3])) * gain));
        }

        from += w * rows;
        w /= 2;
    }

    const id = rlgl.rlLoadTexture(data.ptr, @intCast(page), @intCast(page * 2), rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, levels);

    if (id == 0) return null;

    const tex: rl.Texture2D = .{ .id = id, .width = @intCast(page), .height = @intCast(page * 2), .mipmaps = levels, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    rl.SetTextureFilter(tex, if (assets.mobile) rl.TEXTURE_FILTER_TRILINEAR else rl.TEXTURE_FILTER_ANISOTROPIC_8X);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_REPEAT);
    mips.limit(tex, levels - 1);

    return tex;
}

fn rowAt(s: Strip, k: f32) f32 {
    return std.math.lerp(s.lo, s.hi, k) / 1024;
}

const Vertex = struct {
    p: Vec3,
    n: Vec3 = math.up,
    u: f32 = 0,
    v: f32 = 0,
    c: Rgba = white,
    move: [3]f32 = .{ 0, 0, 0 },
    kind: Kind = .fixed,
};

const Sheet = struct {
    verts: std.ArrayList(Vertex) = .empty,
    order: std.ArrayList(u16) = .empty,

    const gpa = std.heap.page_allocator;

    fn put(s: *Sheet, v: Vertex) u16 {
        const i = s.verts.items.len;

        if (i >= std.math.maxInt(u16)) return 0;

        s.verts.append(gpa, v) catch return 0;

        return @intCast(i);
    }

    fn tri(s: *Sheet, a: u16, b: u16, c: u16) void {
        s.order.appendSlice(gpa, &.{ a, b, c }) catch {};
    }

    fn face(s: *Sheet, a: u16, b: u16, c: u16, d: u16) void {
        const p = s.verts.items;
        const n = p[b].p.sub(p[a].p).cross(p[c].p.sub(p[a].p)).add(p[c].p.sub(p[a].p).cross(p[d].p.sub(p[a].p)));

        if (n.dot(p[a].n.add(p[b].n).add(p[c].n).add(p[d].n)) >= 0) {
            s.tri(a, b, c);
            s.tri(a, c, d);
        } else {
            s.tri(a, c, b);
            s.tri(a, d, c);
        }
    }

    fn flat(s: *Sheet, p: [4]Vec3, n: Vec3, band: Strip, wide: f32, c: Rgba) void {
        const t = hash(p[0].x + p[1].z, p[2].y);

        s.face(
            s.put(.{ .p = p[0], .n = n, .u = t, .v = rowAt(band, 0.04), .c = c }),
            s.put(.{ .p = p[1], .n = n, .u = t + wide / paint_m, .v = rowAt(band, 0.04), .c = c }),
            s.put(.{ .p = p[2], .n = n, .u = t + wide / paint_m, .v = rowAt(band, 0.96), .c = c }),
            s.put(.{ .p = p[3], .n = n, .u = t, .v = rowAt(band, 0.96), .c = c }),
        );
    }

    fn block(s: *Sheet, at: Vec3, x: Vec3, y: Vec3, z: Vec3, cut: f32, band: Strip, c: Rgba) void {
        const lx = x.length();
        const lz = z.length();
        const nx = x.scale(1 / lx);
        const nz = z.scale(1 / lz);
        const ny = y.normalize();
        const low = at.sub(y);
        const rim = at.add(y).sub(ny.scale(cut));
        const top = at.add(y);
        const ix = nx.scale(lx - cut);
        const iz = nz.scale(lz - cut);

        for ([_]f32{ 1, -1 }) |k| {
            const fx = x.scale(k);
            const fz = z.scale(k);

            s.flat(.{ low.add(fx).sub(z), low.add(fx).add(z), rim.add(fx).add(z), rim.add(fx).sub(z) }, nx.scale(k), band, lz * 2, c);
            s.flat(.{ low.add(fz).sub(x), low.add(fz).add(x), rim.add(fz).add(x), rim.add(fz).sub(x) }, nz.scale(k), band, lx * 2, c);

            if (cut <= 0) continue;

            s.flat(.{ rim.add(fx).sub(z), rim.add(fx).add(z), top.add(ix.scale(k)).add(iz), top.add(ix.scale(k)).sub(iz) }, nx.scale(k).add(ny).normalize(), band, lz * 2, c);
            s.flat(.{ rim.add(fz).sub(x), rim.add(fz).add(x), top.add(iz.scale(k)).add(ix), top.add(iz.scale(k)).sub(ix) }, nz.scale(k).add(ny).normalize(), band, lx * 2, c);
        }

        s.flat(.{ top.sub(ix).sub(iz), top.add(ix).sub(iz), top.add(ix).add(iz), top.sub(ix).add(iz) }, ny, band, lx * 2, c);
    }

    fn tube(s: *Sheet, a: Vec3, b: Vec3, ra: f32, rb: f32, sides: usize, ends: bool, band: Strip, c: Rgba) void {
        const long = b.sub(a);
        const axis = long.normalize();
        const u = axis.cross(if (@abs(axis.y) > 0.9) Vec3{ .x = 1 } else math.up).normalize();
        const w = axis.cross(u);
        const start = hash(a.x + b.y, a.z + b.x);
        const slope = axis.scale((ra - rb) / @max(0.001, long.length()));
        var last: [2]u16 = undefined;
        var tip: [2]u16 = undefined;

        if (ends) {
            tip = .{
                s.put(.{ .p = a, .n = axis.neg(), .u = start, .v = rowAt(band, 0.5), .c = c }),
                s.put(.{ .p = b, .n = axis, .u = start, .v = rowAt(band, 0.5), .c = c }),
            };
        }

        for (0..sides + 1) |i| {
            const k = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(sides));
            const out = u.scale(@cos(k * tau)).add(w.scale(@sin(k * tau)));
            const n = out.add(slope).normalize();
            const v = rowAt(band, 0.03 + 0.94 * k);
            const ring = [2]u16{
                s.put(.{ .p = a.add(out.scale(ra)), .n = n, .u = start, .v = v, .c = c }),
                s.put(.{ .p = b.add(out.scale(rb)), .n = n, .u = start + long.length() / paint_m, .v = v, .c = c }),
            };

            if (i > 0) {
                s.face(last[0], ring[0], ring[1], last[1]);

                if (ends) {
                    const before = u.scale(@cos((k - 1 / @as(f32, @floatFromInt(sides))) * tau)).add(w.scale(@sin((k - 1 / @as(f32, @floatFromInt(sides))) * tau)));

                    inline for (.{ .{ a, ra, axis.neg() }, .{ b, rb, axis } }, 0..) |cap, e| {
                        const p = s.put(.{ .p = cap[0].add(before.scale(cap[1])), .n = cap[2], .u = start + before.x * 0.05, .v = rowAt(band, 0.5 + before.z * 0.4), .c = c });
                        const q = s.put(.{ .p = cap[0].add(out.scale(cap[1])), .n = cap[2], .u = start + out.x * 0.05, .v = rowAt(band, 0.5 + out.z * 0.4), .c = c });

                        if (e == 0) s.tri(tip[0], q, p) else s.tri(tip[1], p, q);
                    }
                }
            }

            last = ring;
        }
    }

    fn cord(s: *Sheet, path: []const Vec3, r: f32, sides: usize, c: Rgba) void {
        for (path[0 .. path.len - 1], path[1..]) |a, b| s.tube(a, b, r, r, sides, false, steel, c);
    }

    fn finish(s: *Sheet) ?rl.Mesh {
        defer s.verts.deinit(gpa);
        defer s.order.deinit(gpa);

        const n = s.verts.items.len;

        if (n == 0) return null;

        const xyz = gpa.alloc([3]f32, n) catch return null;
        const nrm = gpa.alloc([3]f32, n) catch return null;
        const uvs = gpa.alloc([2]f32, n) catch return null;
        const col = gpa.alloc(Rgba, n) catch return null;
        const tan = gpa.alloc([4]f32, n) catch return null;

        defer gpa.free(xyz);
        defer gpa.free(nrm);
        defer gpa.free(uvs);
        defer gpa.free(col);
        defer gpa.free(tan);

        for (s.verts.items, 0..) |v, i| {
            xyz[i] = .{ v.p.x, v.p.y, v.p.z };
            nrm[i] = .{ v.n.x, v.n.y, v.n.z };
            uvs[i] = .{ v.u, v.v };
            col[i] = v.c;
            tan[i] = .{ v.move[0], v.move[1], v.move[2], @floatFromInt(@backingInt(v.kind)) };
        }

        const order: [*]c_ushort = @ptrCast(@alignCast(rl.MemAlloc(@intCast(s.order.items.len * 2)) orelse return null));

        @memcpy(order[0..s.order.items.len], s.order.items);

        var m = std.mem.zeroes(rl.Mesh);

        m.vertexCount = @intCast(n);
        m.triangleCount = @intCast(s.order.items.len / 3);
        m.vertices = @ptrCast(xyz.ptr);
        m.normals = @ptrCast(nrm.ptr);
        m.texcoords = @ptrCast(uvs.ptr);
        m.colors = @ptrCast(col.ptr);
        m.tangents = @ptrCast(tan.ptr);
        m.indices = order;
        rl.UploadMesh(&m, false);
        m.vertices = null;
        m.normals = null;
        m.texcoords = null;
        m.colors = null;
        m.tangents = null;

        return m;
    }
};

fn onGround(x: f32, z: f32) Vec3 {
    var p = tennis.state.court.spot(x, z);

    p.y = tennis.surface(x, z) + 0.004;

    return p;
}

fn pale() bool {
    return switch (shared.terrain.current) {
        .alpine, .islands => true,
        else => false,
    };
}

fn scrawl(s: *Sheet, line: tennis.Line, index: usize) void {
    const seed: f32 = @floatFromInt(index);
    const dx = line.b[0] - line.a[0];
    const dz = line.b[1] - line.a[1];
    const full = @sqrt(dx * dx + dz * dz);
    const way = [2]f32{ dx / full, dz / full };
    const side = [2]f32{ -way[1], way[0] };
    const before = 0.03 + 0.12 * hash(seed, 1.3);
    const after = 0.03 + 0.12 * hash(seed, 7.9);
    const long = full + before + after;
    const parts: usize = @intFromFloat(@ceil(long / 0.55));
    const turn = hash(seed, 3.1);
    const flip = hash(seed, 5.7) > 0.5;
    const tint: [3]u8 = if (pale()) .{ 20, 40, 128 } else .{ 250, 249, 244 };
    var last: [2]u16 = undefined;

    for (0..parts + 1) |i| {
        const k = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(parts));
        const at = k * long;
        const t = at - before;
        const sway = (hash(@floor(at / 1.1) + seed * 9, 2.2) - 0.5) * 0.022;
        const half = chalk_half * (0.94 + 0.3 * (hash(seed * 3 + @as(f32, @floatFromInt(i)), 4.4) - 0.5));
        const tail: f32 = if (i == 0 or i == parts) 0.45 else 1;
        const firm = (0.82 + 0.18 * hash(@floatFromInt(i), seed + 0.5)) * tail;
        const c: Rgba = .{ tint[0], tint[1], tint[2], @intFromFloat(firm * 255) };
        var pair: [2]u16 = undefined;

        for (&pair, [_]f32{ -1, 1 }) |*id, e| {
            const off = sway + e * half;
            const p = onGround(line.a[0] + way[0] * t + side[0] * off, line.a[1] + way[1] * t + side[1] * off);

            id.* = s.put(.{ .p = p, .u = turn + at / chalk_m, .v = rowAt(dust, if (flip) 0.5 - 0.5 * e else 0.5 + 0.5 * e), .c = c, .kind = .ground });
        }

        if (i > 0) s.face(last[0], last[1], pair[1], pair[0]);

        last = pair;
    }
}

fn topAt(x: f32, half: f32) f32 {
    const k = x / half;

    return tennis.net_height - middle_drop * (1 - k * k);
}

fn hang(x: f32, down: f32, half: f32) struct { y: f32, z: f32 } {
    const k = down / tennis.net_drop;
    const edge = std.math.clamp((half - @abs(x)) / 0.5, 0, 1);
    const loose = k * k * edge;
    const fold = 0.03 * @sin(x * 3.3 + 0.8) + 0.014 * @sin(x * 6.1 + 2.1);
    const droop = 0.018 * @sin(x * 1.9 + 1.4) + 0.006 * @sin(x * 4.7);

    return .{ .y = topAt(x, half) - down - loose * droop, .z = loose * fold };
}

fn slack(x: f32, down: f32, half: f32) f32 {
    const edge = std.math.clamp((half - @abs(x)) / (half * 0.36), 0, 1);

    return edge * (2 - edge) * (0.16 + 0.84 * @min(1, down / 0.45));
}

fn drape(s: *Sheet, half: f32) void {
    const c = &tennis.state.court;
    const along = c.along;
    const cols: usize = 40;
    const rows: usize = 5;

    for ([_]f32{ 1, -1 }) |face| {
        const n = along.scale(face * 0.72).add(.{ .y = 0.69 });
        var last: [cols + 1]u16 = undefined;

        for (0..rows + 1) |j| {
            const k = @as(f32, @floatFromInt(j)) / rows;
            var row: [cols + 1]u16 = undefined;

            for (&row, 0..) |*id, i| {
                const x = (@as(f32, @floatFromInt(i)) / cols * 2 - 1) * half;
                const down = k * tennis.net_drop;
                const h = hang(x, down, half);
                const p = c.spot(x, h.z).add(.{ .y = h.y });

                id.* = s.put(.{ .p = p, .n = n, .u = (x + half) / tile_m, .v = rowAt(web, if (j == 0) 0 else 1), .move = .{ x, h.y, slack(x, down, half) }, .kind = .web });
            }

            if (j > 0) {
                for (0..cols) |i| s.face(last[i], last[i + 1], row[i + 1], row[i]);
            }

            if (j == rows) break;

            for (&last, row) |*id, from| {
                var v = s.verts.items[from];

                v.v = rowAt(web, 0);
                id.* = if (j == 0) from else s.put(v);
            }
        }
    }

    for ([_]f32{ 1, -1 }) |face| {
        var last: [2]u16 = undefined;

        for (0..cols + 1) |i| {
            const x = (@as(f32, @floatFromInt(i)) / cols * 2 - 1) * half;
            var pair: [2]u16 = undefined;

            for (&pair, [_]f32{ 0.005, -0.005 }) |*id, e| {
                const h = hang(x, tennis.net_drop, half);

                id.* = s.put(.{ .p = c.spot(x, h.z + face * 0.001).add(.{ .y = h.y + e }), .n = along.scale(face * 0.6).add(.{ .y = 0.8 }), .u = x / 0.25, .v = rowAt(steel, 0.5 + e * 60), .c = hem, .move = .{ x, h.y, slack(x, tennis.net_drop, half) }, .kind = .tape });
            }

            if (i > 0) s.face(last[0], last[1], pair[1], pair[0]);

            last = pair;
        }
    }

    for ([_]f32{ 1, -1 }) |end| {
        for ([_]f32{ 1, -1 }) |face| {
            var last: [2]u16 = undefined;

            for (0..5) |j| {
                const k = @as(f32, @floatFromInt(j)) / 4;
                const down = 0.04 + k * (tennis.net_drop - 0.03);
                var pair: [2]u16 = undefined;

                for (&pair, [_]f32{ 0, 1 }) |*id, e| {
                    const x = end * (half - e * 0.036);
                    const h = hang(x, down, half);

                    id.* = s.put(.{ .p = c.spot(x, h.z + face * 0.004).add(.{ .y = h.y }), .n = along.scale(face), .u = down / tape_m + 0.3, .v = rowAt(canvas, 0.98 - 0.45 * e), .c = .{ 236, 230, 218, 255 }, .move = .{ x, h.y, slack(x, down, half) }, .kind = .tape });
                }

                if (j > 0) s.face(last[0], last[1], pair[1], pair[0]);

                last = pair;
            }
        }
    }

    const span: usize = 36;

    for ([_]f32{ 1, -1 }) |face| {
        const shape = [3]struct { z: f32, y: f32, n: Vec3, v: f32 }{
            .{ .z = 0.007, .y = -tape_tall, .n = along.scale(face * 0.85).add(.{ .y = 0.4 }), .v = 1 },
            .{ .z = 0.0065, .y = -0.008, .n = along.scale(face * 0.75).add(.{ .y = 0.66 }), .v = 0.14 },
            .{ .z = 0, .y = 0.003, .n = math.up, .v = 0 },
        };
        var last: [shape.len]u16 = undefined;

        for (0..span + 1) |i| {
            const x = (@as(f32, @floatFromInt(i)) / span * 2 - 1) * half;
            const y = topAt(x, half);
            var row: [shape.len]u16 = undefined;

            for (&row, shape) |*id, q| {
                id.* = s.put(.{ .p = c.spot(x, q.z * face).add(.{ .y = y + q.y }), .n = q.n.normalize(), .u = x / tape_m + 0.5 * face, .v = rowAt(canvas, q.v), .move = .{ x, y + q.y, slack(x, 0, half) }, .kind = .tape });
            }

            if (i > 0) {
                for (0..shape.len - 1) |j| s.face(last[j], last[j + 1], row[j + 1], row[j]);
            }

            last = row;
        }
    }
}

fn cast(from: Vec3, sun: Vec3) Vec3 {
    const c = &tennis.state.court;
    const rise = @max(0.34, sun.y);
    var y = tennis.floorY(from);
    var p = from;

    for (0..2) |_| {
        const far = @max(0, from.y - y) / rise;

        p = .{ .x = from.x - sun.x * far, .y = y, .z = from.z - sun.z * far };

        const l = c.local(p);

        y = tennis.surface(l[0], l[1]);
    }

    p.y = y + 0.006;

    return p;
}

fn shadows(s: *Sheet, half: f32, sun: Vec3) void {
    const c = &tennis.state.court;
    const cols: usize = 20;
    const bands = [_]struct { top: f32, low: f32, rows: usize, a: u8, lace: bool }{
        .{ .top = tape_tall, .low = tennis.net_drop, .rows = 3, .a = 165, .lace = true },
        .{ .top = 0, .low = tape_tall, .rows = 1, .a = 165, .lace = false },
    };

    if (sun.y < 0.08) return;

    for (bands) |b| {
        var last: [cols + 1]u16 = undefined;

        for (0..b.rows + 1) |j| {
            var row: [cols + 1]u16 = undefined;
            const down = std.math.lerp(b.top, b.low, @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(b.rows)));

            for (&row, 0..) |*id, i| {
                const x = (@as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(cols)) * 2 - 1) * half;
                const h = hang(x, down, half);
                const p = cast(c.spot(x, h.z).add(.{ .y = h.y }), sun);

                id.* = s.put(.{ .p = p, .u = (x + half) / tile_m, .v = if (b.lace) rowAt(web, if (j == b.rows) 0.98 else 0.02) else rowAt(enamel, 0.5), .c = .{ 0, 0, 0, b.a }, .kind = .shade });
            }

            if (j > 0) {
                for (0..cols) |i| s.face(last[i], last[i + 1], row[i + 1], row[i]);
            }

            if (j == b.rows) break;

            for (&last, row) |*id, from| {
                var v = s.verts.items[from];

                v.v = if (b.lace) rowAt(web, 0.02) else v.v;
                id.* = if (j == 0) from else s.put(v);
            }
        }
    }

    const flat = Vec3{ .x = sun.x, .z = sun.z };
    const wide = flat.cross(math.up).normalize();

    for ([_]f32{ 1, -1 }) |end| {
        const foot = postAt(end);
        var last: [2]u16 = undefined;

        for (0..5) |j| {
            const p = cast(foot.add(.{ .y = (tennis.net_height - 0.02) * @as(f32, @floatFromInt(j)) / 4 }), sun);
            var pair: [2]u16 = undefined;

            for (&pair, [_]f32{ 1, -1 }) |*id, e| id.* = s.put(.{ .p = p.add(wide.scale(e * post_r * 1.1)), .v = rowAt(enamel, 0.5), .c = .{ 0, 0, 0, 170 }, .kind = .shade });

            if (j > 0) s.face(last[0], last[1], pair[1], pair[0]);

            last = pair;
        }

        const local = c.local(foot);
        const mid = local[0] + end * 0.17;
        const heart = s.put(.{ .p = onGround(mid, 0), .v = rowAt(enamel, 0.5), .c = .{ 0, 0, 0, 200 }, .kind = .ground });
        var ring: [2]u16 = undefined;

        for (0..13) |i| {
            const a = @as(f32, @floatFromInt(i)) / 12 * tau;
            const x = std.math.clamp(@cos(a) * 1.3, -1, 1);
            const z = std.math.clamp(@sin(a) * 1.3, -1, 1);
            const spots = [2]u16{
                s.put(.{ .p = onGround(mid + x * 0.23, z * 0.16), .v = rowAt(enamel, 0.5), .c = .{ 0, 0, 0, 170 }, .kind = .ground }),
                s.put(.{ .p = onGround(mid + x * 0.36, z * 0.29), .v = rowAt(enamel, 0.5), .c = .{ 0, 0, 0, 0 }, .kind = .ground }),
            };

            if (i > 0) {
                const p = s.verts.items;

                if (p[ring[0]].p.sub(p[heart].p).cross(p[spots[0]].p.sub(p[heart].p)).y >= 0) s.tri(heart, ring[0], spots[0]) else s.tri(heart, spots[0], ring[0]);

                s.face(ring[0], ring[1], spots[1], spots[0]);
            }

            ring = spots;
        }
    }
}

fn postAt(end: f32) Vec3 {
    const x = end * (tennis.half_width + 0.045);
    var p = tennis.state.court.spot(x, 0);

    p.y = tennis.surface(x, 0);

    return p;
}

fn stand(s: *Sheet, end: f32, half: f32) void {
    const c = &tennis.state.court;
    const out = c.across.scale(end);
    const along = c.along;
    const foot = postAt(end);
    const x = end * (tennis.half_width + 0.045);
    const high = c.at.y + tennis.net_height;
    const corners = [4][2]f32{ .{ -0.05, -0.14 }, .{ -0.05, 0.14 }, .{ 0.36, -0.14 }, .{ 0.36, 0.14 } };
    var floor: [4]f32 = undefined;
    var most: f32 = foot.y;

    for (&floor, corners) |*y, k| {
        y.* = tennis.surface(x + end * k[0], k[1]);
        most = @max(most, y.*);
    }

    const under = most + 0.03;
    const plate = Vec3{ .x = foot.x, .y = under + 0.03, .z = foot.z };

    s.block(plate.add(out.scale(0.155)), out.scale(0.235), .{ .y = 0.03 }, along.scale(0.165), 0.012, enamel, white);
    s.block(plate.add(out.scale(0.225)).add(.{ .y = 0.058 }), out.scale(0.13), .{ .y = 0.028 }, along.scale(0.125), 0.01, steel, .{ 92, 94, 98, 255 });

    for (floor, corners) |y, k| {
        const at = c.spot(x + end * k[0], k[1]);

        s.tube(.{ .x = at.x, .y = under + 0.002, .z = at.z }, .{ .x = at.x, .y = y - 0.015, .z = at.z }, 0.019, 0.024, 7, false, steel, rubber);
    }

    for ([_]f32{ 1, -1 }) |k| {
        const hub = plate.add(out.scale(0.415)).add(along.scale(k * 0.12)).add(.{ .y = 0.014 });

        s.tube(hub.sub(along.scale(0.013)), hub.add(along.scale(0.013)), 0.038, 0.038, 12, true, steel, .{ 52, 52, 55, 255 });
        s.tube(hub.sub(along.scale(0.017)), hub.add(along.scale(0.017)), 0.015, 0.015, 6, true, steel, cable);
    }

    const cap = high - 0.055;
    const post = Vec3{ .x = foot.x, .y = plate.y + 0.028, .z = foot.z };
    const middle = Vec3{ .x = foot.x, .y = plate.y + 0.7, .z = foot.z };
    const top = Vec3{ .x = foot.x, .y = cap, .z = foot.z };

    s.tube(post, post.add(.{ .y = 0.075 }), 0.043, 0.03, 12, false, enamel, .{ 214, 214, 218, 255 });
    s.tube(post, middle, post_r, post_r, 12, false, enamel, white);
    s.tube(middle, top, post_r, post_r, 12, true, enamel, white);
    s.tube(middle.sub(.{ .y = 0.02 }), middle.add(.{ .y = 0.02 }), post_r + 0.004, post_r + 0.004, 12, true, steel, .{ 170, 172, 178, 255 });

    const wheel = top.add(.{ .y = 0.031 });

    for ([_]f32{ 1, -1 }) |k| s.block(wheel.add(along.scale(k * 0.0125)).sub(.{ .y = 0.012 }), out.scale(0.021), .{ .y = 0.03 }, along.scale(0.0022), 0, steel, .{ 176, 178, 184, 255 });

    s.tube(wheel.sub(along.scale(0.007)), wheel.add(along.scale(0.007)), 0.0225, 0.0225, 12, true, steel, .{ 190, 186, 176, 255 });
    s.tube(wheel.sub(along.scale(0.018)), wheel.add(along.scale(0.018)), 0.005, 0.005, 6, true, steel, .{ 120, 122, 128, 255 });

    const drum = post.add(out.scale(0.05)).add(.{ .y = high - 0.62 - post.y });
    const tip = c.spot(end * (half - 0.004), 0).add(.{ .y = tennis.net_height - 0.001 });
    const over = wheel.add(.{ .y = 0.0245 });
    const bend = wheel.add(out.scale(0.0245));

    s.cord(&.{ tip, over, wheel.add(out.scale(0.0175)).add(.{ .y = 0.0175 }), bend, if (end > 0) drum.add(out.scale(0.002)) else post.add(out.scale(0.0245)).add(.{ .y = high - 0.42 - post.y }) }, 0.0027, 5, cable);

    if (end > 0) {
        for ([_]f32{ 1, -1 }) |k| s.block(drum.add(along.scale(k * 0.024)).sub(out.scale(0.004)), out.scale(0.032), .{ .y = 0.042 }, along.scale(0.0024), 0.002, enamel, .{ 226, 226, 230, 255 });

        s.tube(drum.sub(along.scale(0.022)), drum.add(along.scale(0.011)), 0.017, 0.017, 10, false, steel, cable);
        s.tube(drum.add(along.scale(0.012)), drum.add(along.scale(0.018)), 0.0275, 0.0275, 10, true, steel, .{ 142, 138, 128, 255 });
        s.tube(drum.add(along.scale(0.02)), drum.add(along.scale(0.046)), 0.006, 0.006, 6, true, steel, .{ 200, 202, 206, 255 });

        const arm = out.scale(0.62).add(.{ .y = -0.78 }).normalize();
        const root = drum.add(along.scale(0.04));
        const knob = root.add(arm.scale(0.125));

        s.block(root.lerp(knob, 0.5), arm.scale(0.07), arm.cross(along).scale(0.0075), along.scale(0.003), 0, steel, .{ 184, 186, 192, 255 });
        s.tube(knob, knob.add(along.scale(0.062)), 0.0095, 0.0085, 8, true, steel, .{ 40, 40, 43, 255 });
    } else {
        const cleat = post.add(out.scale(0.03)).add(.{ .y = high - 0.42 - post.y });

        s.tube(cleat.sub(along.scale(0.03)), cleat.add(along.scale(0.03)), 0.0055, 0.0055, 6, true, steel, .{ 190, 192, 198, 255 });
        s.tube(cleat.sub(along.scale(0.012)), cleat.add(along.scale(0.012)), 0.0105, 0.0105, 7, true, steel, cable);
    }

    const loops = 5;
    const reach = tennis.net_drop - 0.17;

    for (0..loops) |i| {
        const down = 0.11 + reach * @as(f32, @floatFromInt(i)) / loops;
        const next = down + reach / loops;
        const eye = c.spot(end * (half - 0.016), 0.006).add(.{ .y = topAt(half, half) - down });
        const far = c.spot(end * (half - 0.016), -0.006).add(.{ .y = topAt(half, half) - next });
        const round = post.add(out.scale(0.004));
        const front = Vec3{ .x = round.x, .y = eye.y - 0.012, .z = round.z };

        s.cord(&.{ eye, front.add(along.scale(post_r + 0.002)) }, 0.0021, 3, rope);
        s.cord(&.{ front.sub(along.scale(post_r + 0.002)), far }, 0.0021, 3, rope);
    }

    for ([_]f32{ 0.013, -0.009 }, [_]f32{ 0.13, 0.085 }) |z, long| {
        const eye = c.spot(end * (half - 0.016), z).add(.{ .y = topAt(half, half) - reach - 0.11 });

        s.cord(&.{ eye, eye.add(out.scale(0.012)).add(along.scale(z)).sub(.{ .y = long * 0.5 }), eye.add(out.scale(0.004)).add(along.scale(z * 1.6)).sub(.{ .y = long }) }, 0.002, 3, rope);
    }
}

fn build(r: *gfx.Renderer) void {
    const c = tennis.state.court;
    const half = tennis.half_width - 0.03;

    if (veil) |m| rl.UnloadMesh(m);
    if (posts) |m| rl.UnloadMesh(m);
    if (atlas == null) atlas = drawAtlas();

    _ = r.readyVeil();

    var soft: Sheet = .{};
    var hard: Sheet = .{};
    var lines: [12]tennis.Line = undefined;

    for (tennis.lines(&lines), 0..) |line, i| scrawl(&soft, line, i);

    shadows(&soft, half, r.sun_dir);

    drape(&soft, half);
    stand(&hard, 1, half);
    stand(&hard, -1, half);
    veil = soft.finish();
    posts = hard.finish();
    built = .{ .at = c.at, .along = c.along, .wide = tennis.half_width, .sun = r.sun_dir };
}

pub fn fresh(r: *const gfx.Renderer) bool {
    const c = &tennis.state.court;

    return veil != null and built.wide == tennis.half_width and built.at.distance(c.at) < 0.001 and built.along.distance(c.along) < 0.001 and built.sun.distance(r.sun_dir) < 0.001;
}

pub fn solid(r: *gfx.Renderer) void {
    if (!fresh(r)) build(r);

    const m = posts orelse return;

    r.setSurface(.{ .roughness = 0.42 });
    r.drawPainted(m, atlas orelse return);
    r.setSurface(.{ .roughness = 0.5 });
}

fn swung(push: f32) f32 {
    return std.math.sign(push) * std.math.clamp(@abs(push) * 2.2, 0.28, 0.62);
}

fn scars(time: f32) [3][4]f32 {
    var out: [3][4]f32 = @splat(gfx.unburnt);

    for (&out, tennis.state.burns) |*o, b| {
        const age = time - b.time;

        if (b.time < 0 or age < 0) continue;

        o.* = .{ b.x, b.y, 0.03 + 0.25 * smooth(0, 3.4, age), smooth(0, 0.12, age) * (1 - smooth(3.6, 6.2, age)) };
    }

    return out;
}

pub fn draw(r: *gfx.Renderer, time: f32) void {
    const c = &tennis.state.court;
    const tap = tennis.state.tap;
    const age = time - tap.time;

    r.drawVeil(veil orelse return, atlas orelse return, .{
        .wind = .{ @mod(time, 1000), 0.011 + 0.006 * @sin(time * 0.37), 0, 0 },
        .hit = .{ tap.x, tap.y, std.math.clamp(age, 0, 6), if (age >= 0 and age < 5) swung(tap.push) else 0 },
        .burns = scars(time),
        .across = .{ c.across.x, c.across.y, c.across.z },
        .along = .{ c.along.x, c.along.y, c.along.z },
    });
}
