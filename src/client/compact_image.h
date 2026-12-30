#include <external/stb_image.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdint.h>

typedef struct {
    uint32_t width, height, depth;
    int format, upsampling, downsampling, avoid_yuv, ignore_alpha, premultiply, is_float, threads;
    uint8_t *pixels;
    uint32_t stride;
} IF_RGB;

static struct {
    void *(*create)(void);
    void *(*empty)(void);
    int (*read)(void *, void *, const uint8_t *, size_t);
    void (*defaults)(IF_RGB *, const void *);
    int (*convert)(const void *, IF_RGB *);
    void (*free_image)(void *);
    void (*destroy)(void *);
    int ready;
} if_avif;

static void if_open_avif(void) {
    void *lib = dlopen("$ORIGIN/../share/ironflare/libavif.so.16", RTLD_NOW | RTLD_LOCAL);
    if (!lib) lib = dlopen("libavif.so.16", RTLD_NOW | RTLD_LOCAL);
    if (!lib) return;
#define IF_AVIF(field, name) if (!(if_avif.field = dlsym(lib, #name))) return
    IF_AVIF(create, avifDecoderCreate);
    IF_AVIF(empty, avifImageCreateEmpty);
    IF_AVIF(read, avifDecoderReadMemory);
    IF_AVIF(defaults, avifRGBImageSetDefaults);
    IF_AVIF(convert, avifImageYUVToRGB);
    IF_AVIF(free_image, avifImageDestroy);
    IF_AVIF(destroy, avifDecoderDestroy);
#undef IF_AVIF
    if_avif.ready = 1;
}

static unsigned char *if_picture(const unsigned char *bytes, int size, int *w, int *h, int *channels, int desired) {
    if (size < 16 || (memcmp(bytes, "IFV3", 4) && memcmp(bytes, "IFV4", 4)))
        return stbi_load_from_memory(bytes, size, w, h, channels, desired);
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, if_open_avif);
    if (!if_avif.ready) {
        TRACELOG(LOG_ERROR, "IMAGE: Unable to load the bundled AVIF decoder");
        return NULL;
    }
    void *decoder = if_avif.create();
    void *image = if_avif.empty();
    IF_RGB rgb = {0};
    if (decoder && image && !if_avif.read(decoder, image, bytes + 4, size - 4)) {
        if_avif.defaults(&rgb, image);
        const int count = bytes[3] - '0';
        rgb.depth = 8;
        rgb.format = count == 4;
        if (rgb.width && rgb.height && rgb.width <= 16384 && rgb.height <= 16384) {
            rgb.stride = count * rgb.width;
            rgb.pixels = RL_MALLOC((size_t)rgb.stride * rgb.height);
            if (rgb.pixels && if_avif.convert(image, &rgb)) {
                RL_FREE(rgb.pixels);
                rgb.pixels = NULL;
            }
            *w = rgb.width;
            *h = rgb.height;
            *channels = count;
        }
    }
    if (image) if_avif.free_image(image);
    if (decoder) if_avif.destroy(decoder);
    return rgb.pixels;
}

#define stbi_load_from_memory if_picture
