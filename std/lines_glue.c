/* Reuse getline's storage across records. Return the delimiter to Vu so
   a blank record is distinguishable from EOF, even for binary input. */
#include <fcntl.h>

typedef struct { FILE *fp; char *buf; size_t cap; } vlines_input;

static void vlines_close(void *handle) {
    vlines_input *in = handle;
    fclose(in->fp);
    free(in->buf);
    free(in);
}

static bool vlines_open(const vu_str *path, void **out, vu_str *err) {
    char *p = vu_cstr(path);
    if (!p) { *err = vu_errf("zero byte in file name"); return false; }
    int fd = open(p, O_RDONLY | O_CLOEXEC);
    int e = errno;
    free(p);
    if (fd < 0) { *err = vu_errf("open: %s", strerror(e)); return false; }
    FILE *fp = fdopen(fd, "rb");
    if (!fp) {
        e = errno;
        close(fd);
        *err = vu_errf("fdopen: %s", strerror(e));
        return false;
    }
    vlines_input *in = vu_malloc(sizeof(*in));
    *in = (vlines_input){ .fp = fp };
    *out = in;
    return true;
}

static bool vlines_next(void *handle, vu_str *out, vu_str *err) {
    vlines_input *in = handle;
    ssize_t n = getline(&in->buf, &in->cap, in->fp);
    if (ferror(in->fp) || (n < 0 && !feof(in->fp))) {
        *err = vu_errf("read: %s", strerror(errno));
        return false;
    }
    vu_str s = {0};
    if (n > 0) vu_str_cat_bytes(&s, (const uint8_t *)in->buf, n);
    *out = s;
    return true;
}
