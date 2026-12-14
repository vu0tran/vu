/* vuvips glue: libvips through its C API. Prototypes are declared here (no glib headers needed);
   every image handle is a VipsImage* owned by Vu and released with g_object_unref by vv_free. */
#include <stdatomic.h>
typedef struct _VipsImage VipsImage;
extern int vips_init(const char *argv0);
extern void vips_shutdown(void);
extern void vips_leak_set(int leak);
extern const char *vips_error_buffer(void);
extern void vips_error_clear(void);
extern void g_object_unref(void *obj);
extern void g_object_set_data_full(void *obj, const char *key, void *data, void (*destroy)(void *));
extern void g_free(void *p);
extern VipsImage *vips_image_new_from_file(const char *name, ...);
extern VipsImage *vips_image_new_from_buffer(const void *buf, size_t len, const char *opts, ...);
extern int vips_image_write_to_file(VipsImage *im, const char *name, ...);
extern int vips_jpegsave_buffer(VipsImage *in, void **buf, size_t *len, ...);
extern int vips_pngsave_buffer(VipsImage *in, void **buf, size_t *len, ...);
extern int vips_webpsave_buffer(VipsImage *in, void **buf, size_t *len, ...);
extern int vips_heifsave_buffer(VipsImage *in, void **buf, size_t *len, ...);
extern int vips_thumbnail(const char *name, VipsImage **out, int width, ...);
extern int vips_thumbnail_buffer(void *buf, size_t len, VipsImage **out, int width, ...);
extern int vips_thumbnail_image(VipsImage *in, VipsImage **out, int width, ...);
extern int vips_resize(VipsImage *in, VipsImage **out, double scale, ...);
extern int vips_extract_area(VipsImage *in, VipsImage **out, int l, int t, int w, int h, ...);
extern int vips_smartcrop(VipsImage *in, VipsImage **out, int w, int h, ...);
extern int vips_rot(VipsImage *in, VipsImage **out, int angle, ...);
extern int vips_autorot(VipsImage *in, VipsImage **out, ...);
extern int vips_flip(VipsImage *in, VipsImage **out, int direction, ...);
extern int vips_colourspace(VipsImage *in, VipsImage **out, int space, ...);
extern int vips_sharpen(VipsImage *in, VipsImage **out, ...);
extern int vips_gaussblur(VipsImage *in, VipsImage **out, double sigma, ...);
extern int vips_composite2(VipsImage *base, VipsImage *overlay, VipsImage **out, int mode, ...);
extern int vips_embed(VipsImage *in, VipsImage **out, int x, int y, int w, int h, ...);
extern int vips_invert(VipsImage *in, VipsImage **out, ...);
extern int vips_extract_band(VipsImage *in, VipsImage **out, int band, ...);
extern int vips_bandjoin2(VipsImage *a, VipsImage *b, VipsImage **out, ...);
extern int vips_linear(VipsImage *in, VipsImage **out, const double *a, const double *b, int n, ...);
extern int vips_copy(VipsImage *in, VipsImage **out, ...);
extern int vips_avg(VipsImage *in, double *out, ...);
extern int vips_image_get_width(const VipsImage *im);
extern int vips_image_get_height(const VipsImage *im);
extern int vips_image_get_bands(const VipsImage *im);
extern int vips_image_get_format(const VipsImage *im);
extern int vips_image_get_interpretation(const VipsImage *im);
extern int vips_image_hasalpha(VipsImage *im);
extern int vips_image_get_int(const VipsImage *im, const char *name, int *out);
extern int vips_image_set_int(VipsImage *im, const char *name, int i);
extern char **vips_image_get_fields(VipsImage *im);
extern int vips_image_remove(VipsImage *im, const char *name);
extern void g_strfreev(char **v);
extern VipsImage *vips_image_copy_memory(VipsImage *im);

/* a thumbnail is read sequentially from its source, so it's made in memory once (it's small) and can
   then be used any number of times */
static VipsImage *vv_settle(VipsImage *o) {
    VipsImage *m = vips_image_copy_memory(o);
    g_object_unref(o);
    return m;
}

static _Atomic int64_t vv_live = 0;

static bool vv_fail(vu_str *err) {
    const char *m = vips_error_buffer();
    size_t n = m ? strlen(m) : 0;
    while (n > 0 && (m[n - 1] == '\n' || m[n - 1] == ' ')) n--;
    if (n == 0) *err = vu_errf("vips: unknown error");
    else *err = vu_errf("vips: %.*s", (int)n, m);
    vips_error_clear();
    return false;
}
static bool vv_ok(VipsImage *im, void **out, vu_str *err) {
    if (!im) return vv_fail(err);
    atomic_fetch_add(&vv_live, 1);
    *out = im;
    return true;
}
static void vv_free(void *p) { atomic_fetch_sub(&vv_live, 1); g_object_unref(p); }
static int64_t vv_live_images(void) { return atomic_load(&vv_live); }

static bool vv_init(vu_str *err) { if (vips_init("vu") != 0) return vv_fail(err); return true; }
static void vv_shutdown(void) { vips_shutdown(); }
static void vv_leak_check(bool on) { vips_leak_set(on ? 1 : 0); }

static bool vv_load(const vu_str *path, void **out, vu_str *err) {
    char *p = vu_cstr(path);
    if (!p) { *err = vu_errf("vips: path contains a zero byte"); return false; }
    VipsImage *im = vips_image_new_from_file(p, NULL);
    free(p);
    return vv_ok(im, out, err);
}
/* the bytes are copied and the copy lives as long as the image (libvips reads them lazily) */
static bool vv_load_bytes(const uint8_t *data, int64_t n, void **out, vu_str *err) {
    void *copy = malloc(n > 0 ? (size_t)n : 1);
    if (n > 0) memcpy(copy, data, (size_t)n);
    VipsImage *im = vips_image_new_from_buffer(copy, (size_t)n, "", NULL);
    if (!im) { free(copy); return vv_fail(err); }
    g_object_set_data_full(im, "vu-bytes", copy, free);
    return vv_ok(im, out, err);
}
static bool vv_save(void *im, const vu_str *path, vu_str *err) {
    char *p = vu_cstr(path);
    if (!p) { *err = vu_errf("vips: path contains a zero byte"); return false; }
    int r = vips_image_write_to_file((VipsImage *)im, p, NULL);
    free(p);
    if (r != 0) return vv_fail(err);
    return true;
}
/* encoded bytes come back as a Str (Vu strings are bytes) */
static bool vv_encode(void *im, int64_t kind, int64_t q, bool strip, vu_str *out, vu_str *err) {
    void *buf = NULL; size_t len = 0; int r;
    int keep = strip ? 0 : 31;  /* VIPS_FOREIGN_KEEP_NONE / ALL */
    switch (kind) {
    case 0: r = vips_jpegsave_buffer((VipsImage *)im, &buf, &len, "Q", (int)q, "keep", keep, NULL); break;
    case 1: r = vips_pngsave_buffer((VipsImage *)im, &buf, &len, "compression", (int)q, "keep", keep, NULL); break;
    case 2: r = vips_webpsave_buffer((VipsImage *)im, &buf, &len, "Q", (int)q, "keep", keep, NULL); break;
    case 3: r = vips_webpsave_buffer((VipsImage *)im, &buf, &len, "lossless", 1, "keep", keep, NULL); break;
    case 4: r = vips_heifsave_buffer((VipsImage *)im, &buf, &len, "Q", (int)q, "compression", 4, "keep", keep, NULL); break;
    default: *err = vu_errf("vips: unknown format"); return false;
    }
    if (r != 0) return vv_fail(err);
    *out = vu_str_from((const char *)buf, (int64_t)len);
    g_free(buf);
    return true;
}
static bool vv_thumbnail(const vu_str *path, int64_t w, int64_t h, void **out, vu_str *err) {
    char *p = vu_cstr(path);
    if (!p) { *err = vu_errf("vips: path contains a zero byte"); return false; }
    VipsImage *o = NULL;
    int r = vips_thumbnail(p, &o, (int)w, "height", (int)h, NULL);
    free(p);
    if (r != 0) return vv_fail(err);
    return vv_ok(vv_settle(o), out, err);
}
static bool vv_thumbnail_bytes(const uint8_t *data, int64_t n, int64_t w, int64_t h, void **out, vu_str *err) {
    void *copy = malloc(n > 0 ? (size_t)n : 1);
    if (n > 0) memcpy(copy, data, (size_t)n);
    VipsImage *o = NULL;
    if (vips_thumbnail_buffer(copy, (size_t)n, &o, (int)w, "height", (int)h, NULL) != 0) { free(copy); return vv_fail(err); }
    g_object_set_data_full(o, "vu-bytes", copy, free);
    return vv_ok(vv_settle(o), out, err);
}
#define VV_OP(name, call) static bool name { VipsImage *o = NULL; if ((call) != 0) return vv_fail(err); return vv_ok(o, out, err); }
VV_OP(vv_thumbnail_image(void *im, int64_t w, int64_t h, void **out, vu_str *err), vips_thumbnail_image((VipsImage *)im, &o, (int)w, "height", (int)h, NULL))
VV_OP(vv_resize(void *im, double hs, double vs, void **out, vu_str *err), vips_resize((VipsImage *)im, &o, hs, "vscale", vs, NULL))
VV_OP(vv_extract_area(void *im, int64_t l, int64_t t, int64_t w, int64_t h, void **out, vu_str *err), vips_extract_area((VipsImage *)im, &o, (int)l, (int)t, (int)w, (int)h, NULL))
VV_OP(vv_smartcrop(void *im, int64_t w, int64_t h, void **out, vu_str *err), vips_smartcrop((VipsImage *)im, &o, (int)w, (int)h, NULL))
VV_OP(vv_rot(void *im, int64_t a, void **out, vu_str *err), vips_rot((VipsImage *)im, &o, (int)a, NULL))
VV_OP(vv_autorot(void *im, void **out, vu_str *err), vips_autorot((VipsImage *)im, &o, NULL))
VV_OP(vv_flip(void *im, int64_t d, void **out, vu_str *err), vips_flip((VipsImage *)im, &o, (int)d, NULL))
VV_OP(vv_colourspace(void *im, int64_t s, void **out, vu_str *err), vips_colourspace((VipsImage *)im, &o, (int)s, NULL))
VV_OP(vv_sharpen(void *im, double sigma, double x1, double m2, void **out, vu_str *err), vips_sharpen((VipsImage *)im, &o, "sigma", sigma, "x1", x1, "m2", m2, NULL))
VV_OP(vv_blur(void *im, double sigma, void **out, vu_str *err), vips_gaussblur((VipsImage *)im, &o, sigma, NULL))
VV_OP(vv_composite(void *base, void *over, int64_t mode, int64_t x, int64_t y, void **out, vu_str *err), vips_composite2((VipsImage *)base, (VipsImage *)over, &o, (int)mode, "x", (int)x, "y", (int)y, NULL))
VV_OP(vv_embed(void *im, int64_t x, int64_t y, int64_t w, int64_t h, int64_t ext, void **out, vu_str *err), vips_embed((VipsImage *)im, &o, (int)x, (int)y, (int)w, (int)h, "extend", (int)ext, NULL))
VV_OP(vv_invert(void *im, void **out, vu_str *err), vips_invert((VipsImage *)im, &o, NULL))

/* brightness and saturation multiply L and C in LCh, hue (degrees) is added; alpha is kept */
static bool vv_modulate(void *in, double b, double s, double hue, void **out, vu_str *err) {
    VipsImage *im = (VipsImage *)in, *rgb = NULL, *alpha = NULL, *lch = NULL, *t = NULL, *back = NULL, *o = NULL;
    int bands = vips_image_get_bands(im), interp = vips_image_get_interpretation(im);
    int has_a = vips_image_hasalpha(im);
    double mul[3] = {b, s, 1.0}, add[3] = {0.0, 0.0, hue};
    int r = 0;
    if (has_a) {
        r = vips_extract_band(im, &rgb, 0, "n", bands - 1, NULL);
        if (!r) r = vips_extract_band(im, &alpha, bands - 1, NULL);
    } else r = vips_copy(im, &rgb, NULL);
    if (!r) r = vips_colourspace(rgb, &lch, 19, NULL);
    if (!r) r = vips_linear(lch, &t, mul, add, 3, NULL);
    if (!r) r = vips_colourspace(t, &back, interp, NULL);
    if (!r) { if (has_a) r = vips_bandjoin2(back, alpha, &o, NULL); else { o = back; back = NULL; } }
    if (rgb) g_object_unref(rgb);
    if (alpha) g_object_unref(alpha);
    if (lch) g_object_unref(lch);
    if (t) g_object_unref(t);
    if (back) g_object_unref(back);
    if (r) { if (o) g_object_unref(o); return vv_fail(err); }
    return vv_ok(o, out, err);
}
/* a copy without EXIF, XMP, IPTC, ICC or orientation */
static bool vv_strip(void *in, void **out, vu_str *err) {
    VipsImage *o = NULL;
    if (vips_copy((VipsImage *)in, &o, NULL) != 0) return vv_fail(err);
    char **f = vips_image_get_fields(o);
    for (int i = 0; f && f[i]; i++) {
        const char *k = f[i];
        if (!strncmp(k, "exif-", 5) || !strcmp(k, "xmp-data") || !strcmp(k, "iptc-data") ||
            !strcmp(k, "icc-profile-data") || !strcmp(k, "orientation"))
            vips_image_remove(o, k);
    }
    g_strfreev(f);
    return vv_ok(o, out, err);
}
static int64_t vv_width(void *im) { return vips_image_get_width((VipsImage *)im); }
static int64_t vv_height(void *im) { return vips_image_get_height((VipsImage *)im); }
static int64_t vv_bands(void *im) { return vips_image_get_bands((VipsImage *)im); }
static int64_t vv_format(void *im) { return vips_image_get_format((VipsImage *)im); }
static int64_t vv_interpretation(void *im) { return vips_image_get_interpretation((VipsImage *)im); }
static bool vv_has_alpha(void *im) { return vips_image_hasalpha((VipsImage *)im) != 0; }
static int64_t vv_orientation(void *im) {
    int v = 1;
    if (vips_image_get_int((VipsImage *)im, "orientation", &v) != 0) { vips_error_clear(); return 1; }
    return v;
}
static bool vv_avg(void *im, double *out, vu_str *err) {
    if (vips_avg((VipsImage *)im, out, NULL) != 0) return vv_fail(err);
    return true;
}
