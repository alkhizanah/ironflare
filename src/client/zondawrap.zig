const rl = @import("raylib");
const assets = @import("assets.zig");
const etc = @import("etc.zig");

const zonda = 5;
const ion = 3;
const panel = 5;

var users: usize = 0;
var attempted = false;
var wrap: ?rl.Texture2D = null;

fn load() ?rl.Texture2D {
    var buf: [1024]u8 = undefined;
    var image = if (assets.mobile)
        etc.load(assets.file(&buf, "cars/zonda/ion.etc")) orelse return null
    else
        rl.LoadTexture(assets.file(&buf, "cars/zonda/ion.jpg").ptr);

    if (image.id == 0) return null;
    if (!assets.mobile) {
        if (image.mipmaps < 2) rl.GenTextureMipmaps(&image);
        rl.SetTextureFilter(image, rl.TEXTURE_FILTER_TRILINEAR);
    }
    rl.SetTextureFilter(image, if (assets.mobile) rl.TEXTURE_FILTER_ANISOTROPIC_4X else rl.TEXTURE_FILTER_ANISOTROPIC_8X);
    return image;
}

fn prepare() void {
    if (attempted) return;
    attempted = true;
    wrap = load();
}

pub fn retain(kind: usize) void {
    if (kind != zonda) return;
    users += 1;
    if (@import("settings.zig").car_skin == ion and @import("race.zig").config.player_car == zonda) prepare();
}

pub fn release(kind: usize) void {
    if (kind != zonda) return;
    users -= 1;
    if (users != 0) return;
    if (wrap) |image| rl.UnloadTexture(image);
    wrap = null;
    attempted = false;
}

pub const Swap = struct {
    maps: [*c]rl.MaterialMap = null,
    original: rl.Texture2D = undefined,

    pub fn active(s: Swap) bool {
        return s.maps != null;
    }

    pub fn end(s: Swap) void {
        if (s.active()) s.maps[rl.MATERIAL_MAP_ALBEDO].texture = s.original;
    }
};

pub fn begin(body: rl.Model, kind: usize, skin: usize) Swap {
    if (kind != zonda or skin != ion or body.materialCount <= panel or users == 0) return .{};
    const maps = body.materials[panel].maps;
    if (maps == null) return .{};
    prepare();
    const image = wrap orelse return .{};
    const swap = Swap{ .maps = maps, .original = maps[rl.MATERIAL_MAP_ALBEDO].texture };
    maps[rl.MATERIAL_MAP_ALBEDO].texture = image;
    return swap;
}
