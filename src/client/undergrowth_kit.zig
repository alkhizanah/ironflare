const props = @import("shared").props;

pub const E = enum {
    bracken_a,
    bracken_b,
    bramble_a,
    bramble_b,
    buddleia_a,
    buddleia_b,
    cogon_a,
    cogon_b,
    currant_a,
    currant_b,
    currant_c,
    dock_a,
    dock_b,
    frond_a,
    frond_b,
    frond_c,
    hazel_a,
    hazel_b,
    hazel_c,
    heath_a,
    heath_b,
    juniper_a,
    juniper_b,
    juniper_c,
    lavender_a,
    lavender_b,
    maquis_a,
    maquis_b,
    maquis_c,
    nettle_a,
    nettle_b,
    oliveshoot_a,
    palmlet_a,
    palmlet_b,
    pear_a,
    pear_b,
    plantain_a,
    plantain_b,
    pot_a,
    pot_b,
    rabbit_a,
    rabbit_b,
    sage_a,
    sage_b,
    sage_c,
    seagrape_a,
    seagrape_b,
    seagrape_c,
    sprout_a,
    sprout_b,
    straw_a,
    straw_b,
    taro_a,
    taro_b,
    thorn_a,
    thorn_b,
    twig_a,
    twig_b,
    weed_a,
    weed_b,
    weed_c,
    willow_a,
    willow_b,
    verge_gravel,
};

const count = @typeInfo(E).@"enum".field_names.len;

var joined: [props.max_local]props.Info = undefined;
var base: usize = 0;

pub fn kindOf(e: E) props.Kind {
    return props.localKind(base + @backingInt(e));
}

pub fn first() usize {
    return props.named_kinds + base;
}

pub fn install(kit: []const props.Info) bool {
    const active: usize = if (@import("shared").terrain.current == .desert) count else count - 1;

    if (kit.len + active > joined.len) return false;

    base = kit.len;
    @memcpy(joined[0..kit.len], kit);
    @memcpy(joined[kit.len..][0..active], table[0..active]);

    props.local = joined[0 .. kit.len + active];

    return true;
}

pub const table = [_]props.Info{
    .{ .file = "undergrowth/bracken_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.849, 0.000, -0.857 }, .max = .{ 0.799, 0.452, 0.889 } },
    .{ .file = "undergrowth/bracken_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.723, 0.000, -0.458 }, .max = .{ 0.633, 0.300, 0.574 } },
    .{ .file = "undergrowth/bramble_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.316, 0.000, -1.084 }, .max = .{ 0.849, 1.281, 1.036 } },
    .{ .file = "undergrowth/bramble_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.880, 0.000, -0.960 }, .max = .{ 1.060, 1.065, 0.910 } },
    .{ .file = "undergrowth/buddleia_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.120, 0.000, -1.157 }, .max = .{ 1.416, 1.854, 1.778 } },
    .{ .file = "undergrowth/buddleia_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.382, 0.000, -0.783 }, .max = .{ 0.845, 1.286, 0.980 } },
    .{ .file = "undergrowth/cogon_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.910, 0.000, -0.917 }, .max = .{ 1.071, 1.368, 0.881 } },
    .{ .file = "undergrowth/cogon_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.836, 0.000, -0.777 }, .max = .{ 0.881, 0.941, 0.674 } },
    .{ .file = "undergrowth/currant_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.112, 0.000, -1.062 }, .max = .{ 0.889, 1.719, 1.072 } },
    .{ .file = "undergrowth/currant_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.940, 0.000, -1.065 }, .max = .{ 0.855, 1.820, 1.035 } },
    .{ .file = "undergrowth/currant_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.680, 0.000, -0.810 }, .max = .{ 0.759, 1.111, 0.745 } },
    .{ .file = "undergrowth/dock_a.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.795, 0.000, -0.744 }, .max = .{ 0.769, 0.694, 0.853 } },
    .{ .file = "undergrowth/dock_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.643, 0.000, -0.576 }, .max = .{ 0.654, 0.415, 0.648 } },
    .{ .file = "undergrowth/frond_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.892, 0.000, -0.699 }, .max = .{ 0.939, 0.505, 0.835 } },
    .{ .file = "undergrowth/frond_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.514, 0.000, -0.663 }, .max = .{ 0.528, 0.289, 0.604 } },
    .{ .file = "undergrowth/frond_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.751, 0.000, -0.946 }, .max = .{ 1.033, 0.630, 1.073 } },
    .{ .file = "undergrowth/hazel_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.055, 0.000, -1.265 }, .max = .{ 0.865, 1.937, 1.191 } },
    .{ .file = "undergrowth/hazel_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.445, 0.000, -1.139 }, .max = .{ 1.257, 2.086, 1.166 } },
    .{ .file = "undergrowth/hazel_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.853, 0.000, -0.785 }, .max = .{ 0.880, 1.290, 1.006 } },
    .{ .file = "undergrowth/heath_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.648, 0.000, -0.867 }, .max = .{ 0.895, 0.445, 0.527 } },
    .{ .file = "undergrowth/heath_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.620, 0.000, -0.568 }, .max = .{ 0.493, 0.366, 0.534 } },
    .{ .file = "undergrowth/juniper_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.795, 0.000, -1.010 }, .max = .{ 1.048, 0.998, 0.902 } },
    .{ .file = "undergrowth/juniper_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.194, 0.000, -1.233 }, .max = .{ 1.422, 1.593, 1.173 } },
    .{ .file = "undergrowth/juniper_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.839, 0.000, -1.108 }, .max = .{ 1.039, 0.856, 0.853 } },
    .{ .file = "undergrowth/lavender_a.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.687, 0.000, -0.599 }, .max = .{ 0.658, 0.639, 0.696 } },
    .{ .file = "undergrowth/lavender_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.424, 0.000, -0.429 }, .max = .{ 0.415, 0.497, 0.537 } },
    .{ .file = "undergrowth/maquis_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.973, 0.000, -1.167 }, .max = .{ 1.184, 1.051, 1.049 } },
    .{ .file = "undergrowth/maquis_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.362, 0.000, -1.409 }, .max = .{ 1.339, 1.510, 0.992 } },
    .{ .file = "undergrowth/maquis_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.690, 0.000, -0.806 }, .max = .{ 0.619, 0.676, 0.644 } },
    .{ .file = "undergrowth/nettle_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.717, 0.000, -0.829 }, .max = .{ 0.676, 0.865, 0.697 } },
    .{ .file = "undergrowth/nettle_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.541, 0.000, -0.491 }, .max = .{ 0.535, 0.570, 0.587 } },
    .{ .file = "undergrowth/oliveshoot_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.772, 0.000, -0.652 }, .max = .{ 0.644, 1.341, 0.762 } },
    .{ .file = "undergrowth/palmlet_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.623, 0.000, -1.218 }, .max = .{ 1.564, 0.706, 1.415 } },
    .{ .file = "undergrowth/palmlet_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.144, 0.000, -1.261 }, .max = .{ 1.196, 1.226, 1.408 } },
    .{ .file = "undergrowth/pear_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.439, 0.000, -0.615 }, .max = .{ 0.301, 0.720, 0.309 } },
    .{ .file = "undergrowth/pear_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.351, 0.000, -0.363 }, .max = .{ 0.312, 0.346, 0.377 } },
    .{ .file = "undergrowth/plantain_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.322, 0.000, -1.335 }, .max = .{ 1.393, 2.689, 1.445 } },
    .{ .file = "undergrowth/plantain_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.809, 0.000, -1.112 }, .max = .{ 1.116, 1.871, 0.878 } },
    .{ .file = "undergrowth/pot_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.453, 0.000, -0.491 }, .max = .{ 0.351, 0.776, 0.465 } },
    .{ .file = "undergrowth/pot_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.771, 0.000, -0.644 }, .max = .{ 0.604, 1.136, 0.515 } },
    .{ .file = "undergrowth/rabbit_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.680, 0.000, -0.573 }, .max = .{ 0.795, 1.031, 0.791 } },
    .{ .file = "undergrowth/rabbit_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.604, 0.000, -0.806 }, .max = .{ 0.940, 1.251, 0.780 } },
    .{ .file = "undergrowth/sage_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.224, 0.000, -0.672 }, .max = .{ 0.984, 0.936, 0.923 } },
    .{ .file = "undergrowth/sage_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.081, 0.000, -1.243 }, .max = .{ 1.281, 1.435, 1.309 } },
    .{ .file = "undergrowth/sage_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.741, 0.000, -0.646 }, .max = .{ 0.683, 0.779, 0.614 } },
    .{ .file = "undergrowth/seagrape_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.479, 0.000, -2.223 }, .max = .{ 1.542, 1.821, 1.688 } },
    .{ .file = "undergrowth/seagrape_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.715, 0.000, -1.288 }, .max = .{ 1.685, 2.466, 2.255 } },
    .{ .file = "undergrowth/seagrape_c.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.339, 0.000, -1.035 }, .max = .{ 1.346, 0.924, 0.981 } },
    .{ .file = "undergrowth/sprout_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.791, 0.000, -1.013 }, .max = .{ 0.852, 2.536, 0.915 } },
    .{ .file = "undergrowth/sprout_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.071, 0.000, -0.947 }, .max = .{ 0.900, 3.396, 1.240 } },
    .{ .file = "undergrowth/straw_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.654, 0.000, -0.758 }, .max = .{ 0.668, 0.750, 0.726 } },
    .{ .file = "undergrowth/straw_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.538, 0.000, -0.571 }, .max = .{ 0.596, 0.471, 0.507 } },
    .{ .file = "undergrowth/taro_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.235, 0.000, -1.527 }, .max = .{ 1.343, 1.721, 1.619 } },
    .{ .file = "undergrowth/taro_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.087, 0.000, -1.129 }, .max = .{ 0.902, 0.934, 1.152 } },
    .{ .file = "undergrowth/thorn_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.889, 0.000, -1.194 }, .max = .{ 1.605, 1.390, 1.476 } },
    .{ .file = "undergrowth/thorn_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.843, 0.000, -0.746 }, .max = .{ 0.976, 1.021, 0.882 } },
    .{ .file = "undergrowth/twig_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.748, 0.000, -0.950 }, .max = .{ 0.785, 1.170, 0.794 } },
    .{ .file = "undergrowth/twig_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.801, 0.000, -0.746 }, .max = .{ 0.697, 0.997, 0.779 } },
    .{ .file = "undergrowth/weed_a.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.682, 0.000, -0.637 }, .max = .{ 0.648, 0.543, 0.572 } },
    .{ .file = "undergrowth/weed_b.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.420, 0.000, -0.442 }, .max = .{ 0.505, 0.324, 0.473 } },
    .{ .file = "undergrowth/weed_c.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -0.660, 0.000, -0.731 }, .max = .{ 0.766, 0.844, 0.782 } },
    .{ .file = "undergrowth/willow_a.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.807, 0.000, -1.037 }, .max = .{ 0.902, 1.889, 0.829 } },
    .{ .file = "undergrowth/willow_b.glb", .scale = 1.00, .collide = .none, .group = .bush, .foliage = false, .min = .{ -0.785, 0.000, -0.795 }, .max = .{ 1.088, 1.340, 0.786 } },
    .{ .file = "frontier/gravel.glb", .scale = 1.00, .collide = .none, .group = .ground, .foliage = false, .min = .{ -1.115, -0.020, -0.990 }, .max = .{ 1.031, 0.200, 1.161 } },
};
