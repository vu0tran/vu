/* The same operations in C against libvips: bench MODE DIR */
#include <vips/vips.h>
#include <stdio.h>
#include <string.h>
static void die(void) { fprintf(stderr, "%s", vips_error_buffer()); exit(1); }
int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "thumb", *dir = argc > 2 ? argv[2] : "data";
    char p[4096], q[4096];
    if (VIPS_INIT(argv[0])) die();
    if (!strcmp(mode, "thumb")) {
        VipsImage *t; snprintf(p, sizeof p, "%s/big.jpg", dir);
        if (vips_thumbnail(p, &t, 300, "height", 300, NULL)) die();
        snprintf(q, sizeof q, "%s/out_thumb_c.jpg", dir);
        if (vips_image_write_to_file(t, q, NULL)) die();
        g_object_unref(t);
    } else if (!strcmp(mode, "resize")) {
        snprintf(p, sizeof p, "%s/big.jpg", dir);
        VipsImage *im = vips_image_new_from_file(p, NULL), *r;
        if (!im || vips_resize(im, &r, 0.25, NULL)) die();
        snprintf(q, sizeof q, "%s/out_resize_c.jpg[Q=80]", dir); if (vips_image_write_to_file(r, q, NULL)) die();
        snprintf(q, sizeof q, "%s/out_resize_c.webp[Q=80]", dir); if (vips_image_write_to_file(r, q, NULL)) die();
        g_object_unref(r); g_object_unref(im);
    } else {
        for (int i = 0; i < 200; i++) {
            VipsImage *im, *a, *r, *s;
            snprintf(p, sizeof p, "%s/img%d.jpg", dir, i);
            if (!(im = vips_image_new_from_file(p, NULL))) die();
            if (vips_autorot(im, &a, NULL) || vips_resize(a, &r, 0.5, NULL) ||
                vips_sharpen(r, &s, "sigma", 0.5, "x1", 2.0, "m2", 3.0, NULL)) die();
            snprintf(q, sizeof q, "%s/out/c%d.jpg[Q=80]", dir, i);
            if (vips_image_write_to_file(s, q, NULL)) die();
            g_object_unref(s); g_object_unref(r); g_object_unref(a); g_object_unref(im);
        }
    }
    vips_shutdown();
    return 0;
}
