const std = @import("std");
const shared = @import("shared");

pub const Look = shared.maps.api.Look;

pub const glsl =
    \\uniform vec4 cg[5];
    \\vec3 colorGrade(vec3 c, vec2 q) {
    \\    if (cg[1].w < 0.5) return c;
    \\    vec3 graded = max(c * cg[2].rgb + cg[1].rgb * (1.0 - c), 0.0);
    \\    if (cg[1].w > 1.5) {
    \\        float white = smoothstep(0.68, 0.98, min(c.r, min(c.g, c.b)));
    \\        return min(mix(graded, c, white), 1.0);
    \\    }
    \\    c = graded;
    \\    if (cg[0].z != 1.0) c = pow(c, vec3(cg[0].z));
    \\    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    \\    c = clamp(mix(vec3(l), c, cg[0].y), 0.0, 1.0);
    \\    c = mix(c, c * c * (3.0 - 2.0 * c), cg[0].x);
    \\    l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    \\    c += cg[3].rgb * (1.0 - smoothstep(0.0, 0.5, l)) + cg[4].rgb * smoothstep(0.4, 1.0, l);
    \\    c += max(c - 0.72, 0.0) * cg[2].w;
    \\    vec2 d = (q - 0.5) * vec2(1.0, 0.75);
    \\    c *= 1.0 - cg[0].w * smoothstep(0.08, 0.42, dot(d, d) * 2.0);
    \\    return clamp(c, 0.0, 1.0);
    \\}
    \\
;

var override: ?Look = null;
var override_read = false;

pub fn current() Look {
    if (!override_read) {
        override_read = true;
        override = parse();
    }

    if (override) |o| return o;

    const def = shared.maps.current() orelse return .{};

    return def.palette.look;
}

fn parse() ?Look {
    const spec = std.c.getenv("DF_LOOK") orelse return null;
    var v: [21]f32 = @splat(0);
    var n: usize = 0;
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(spec, 0), ',');

    while (it.next()) |part| : (n += 1) {
        if (n >= v.len) break;

        v[n] = std.fmt.parseFloat(f32, part) catch 0;
    }

    if (n < 20) return null;

    if (n < 21) v[20] = 1;

    return .{
        .on = true,
        .contrast = v[0],
        .sat = v[1],
        .gamma = v[2],
        .vignette = v[3],
        .lift = .{ v[4], v[5], v[6] },
        .gain = .{ v[7], v[8], v[9] },
        .glow = v[10],
        .shadow = .{ v[11], v[12], v[13] },
        .high = .{ v[14], v[15], v[16] },
        .gloss = v[17],
        .wet = v[18],
        .rim = v[19],
        .road = v[20],
    };
}

pub fn uniforms() [5][4]f32 {
    const l = current();

    return .{
        .{ l.contrast, l.sat, l.gamma, l.vignette },
        .{ l.lift[0], l.lift[1], l.lift[2], if (l.on) 1 else 0 },
        .{ l.gain[0], l.gain[1], l.gain[2], l.glow },
        .{ l.shadow[0], l.shadow[1], l.shadow[2], 0 },
        .{ l.high[0], l.high[1], l.high[2], 0 },
    };
}
