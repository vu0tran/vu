/* vugrep's glue: isatty, the number of cores, a folder's entries with their kinds (readdir's d_type,
   so no stat per entry), reading a file whole, and the byte scans the search does around a match
   (memchr, memrchr, a newline count) so that a file is never split into lines. */
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>

bool vg_isatty(int64_t fd) { return isatty((int)fd) == 1; }

int64_t vg_cpus(void) { long n = sysconf(_SC_NPROCESSORS_ONLN); return n < 1 ? 1 : (int64_t)n; }

/* a path's kind, not following a final symbolic link: 1 file, 2 folder, 3 link, 0 other, -1 missing */
int64_t vg_kind(const vu_str *path) {
    char *p = vu_cstr(path);
    if (!p) return -1;
    struct stat st;
    int r = lstat(p, &st);
    free(p);
    if (r != 0) return -1;
    if (S_ISREG(st.st_mode)) return 1;
    if (S_ISDIR(st.st_mode)) return 2;
    if (S_ISLNK(st.st_mode)) return 3;
    return 0;
}

/* a folder's entries, one per line, each a kind letter then the name: f file, d folder, l link, o other.
   "!" then the error when the folder can't be read. */
vu_str vg_list(const vu_str *path) {
    char *p = vu_cstr(path);
    if (!p) return vu_str_from("!bad path", 9);
    DIR *d = opendir(p);
    if (!d) { free(p); return vu_str_from("!cannot read", 12); }
    size_t cap = 4096, len = 0;
    char *buf = malloc(cap);
    size_t plen = strlen(p);
    struct dirent *e;
    while ((e = readdir(d))) {
        const char *n = e->d_name;
        if (n[0] == '.' && (n[1] == 0 || (n[1] == '.' && n[2] == 0))) continue;
        size_t nl = strlen(n);
        char k = 'o';
        unsigned char t = e->d_type;
        if (t == DT_UNKNOWN) {
            char *full = malloc(plen + nl + 2);
            memcpy(full, p, plen);
            full[plen] = '/';
            memcpy(full + plen + 1, n, nl + 1);
            struct stat st;
            if (lstat(full, &st) == 0) {
                if (S_ISREG(st.st_mode)) t = DT_REG;
                else if (S_ISDIR(st.st_mode)) t = DT_DIR;
                else if (S_ISLNK(st.st_mode)) t = DT_LNK;
            }
            free(full);
        }
        if (t == DT_REG) k = 'f';
        else if (t == DT_DIR) k = 'd';
        else if (t == DT_LNK) k = 'l';
        if (len + nl + 3 > cap) { while (len + nl + 3 > cap) cap *= 2; buf = realloc(buf, cap); }
        buf[len++] = k;
        memcpy(buf + len, n, nl);
        len += nl;
        buf[len++] = '\n';
    }
    closedir(d);
    free(p);
    vu_str s = vu_str_from(buf, (int64_t)len);
    free(buf);
    return s;
}

/* the start of the line holding byte i: one past the newline before it, or 0 */
int64_t vg_lstart(const vu_str *s, int64_t i) {
    if (i <= 0) return 0;
    if (i > s->len) i = s->len;
    const char *d = (const char *)s->data;
#ifdef __APPLE__
    for (int64_t j = i - 1; j >= 0; j--) if (d[j] == '\n') return j + 1;
    return 0;
#else
    const char *q = memrchr(d, '\n', (size_t)i);
    return q ? (int64_t)(q - d) + 1 : 0;
#endif
}

/* the end of the line holding byte i: its newline's index, or the length */
int64_t vg_lend(const vu_str *s, int64_t i) {
    if (i >= s->len) return s->len;
    const char *d = (const char *)s->data;
    const char *q = memchr(d + i, '\n', (size_t)(s->len - i));
    return q ? (int64_t)(q - d) : s->len;
}

/* newlines in s[a..b] */
int64_t vg_count_nl(const vu_str *s, int64_t a, int64_t b) {
    if (b > s->len) b = s->len;
    const char *d = (const char *)s->data;
    int64_t n = 0;
    while (a < b) {
        const char *q = memchr(d + a, '\n', (size_t)(b - a));
        if (!q) break;
        n++;
        a = (int64_t)(q - d) + 1;
    }
    return n;
}

/* whether s holds a zero byte in its first n bytes */
bool vg_has_nul(const vu_str *s, int64_t n) {
    if (n > s->len) n = s->len;
    return n > 0 && memchr(s->data, 0, (size_t)n) != NULL;
}

/* byte i of s (0 past the end) */
int64_t vg_byte(const vu_str *s, int64_t i) { return i >= 0 && i < s->len ? (int64_t)(uint8_t)s->data[i] : 0; }

/* the first index at or after i of the literal, or -1 */
int64_t vg_find(const vu_str *s, const vu_str *lit, int64_t i) {
    if (i < 0) i = 0;
    if (lit->len == 0) return i <= s->len ? i : -1;
    if (i + lit->len > s->len) return -1;
    const void *q = memmem(s->data + i, (size_t)(s->len - i), lit->data, (size_t)lit->len);
    return q ? (int64_t)((const char *)q - (const char *)s->data) : -1;
}

/* the absolute path with links resolved, or "" */
vu_str vg_realpath(const vu_str *path) {
    char *p = vu_cstr(path);
    if (!p) return vu_str_from("", 0);
    char *r = realpath(p, NULL);
    free(p);
    if (!r) return vu_str_from("", 0);
    vu_str s = vu_str_from(r, (int64_t)strlen(r));
    free(r);
    return s;
}

/* an environment variable, or "" */
vu_str vg_env(const vu_str *name) {
    char *n = vu_cstr(name);
    if (!n) return vu_str_from("", 0);
    const char *v = getenv(n);
    free(n);
    return v ? vu_str_from(v, (int64_t)strlen(v)) : vu_str_from("", 0);
}

/* UTF-16 text (after its byte-order mark: FF FE little-endian, FE FF big-endian) as UTF-8, as rg
   transcodes it; a lone surrogate or an odd last byte becomes U+FFFD */
vu_str vg_utf16(const vu_str *s) {
    const uint8_t *d = s->data;
    int64_t n = s->len;
    bool le = n >= 2 && d[0] == 0xFF && d[1] == 0xFE;
    uint8_t *out = malloc((size_t)(n / 2 * 3 + 8));
    int64_t o = 0, i = 2;
    while (i < n) {
        uint32_t c;
        if (i + 1 >= n) { c = 0xFFFD; i = n; }
        else {
            uint32_t u = le ? (uint32_t)d[i] | ((uint32_t)d[i + 1] << 8) : ((uint32_t)d[i] << 8) | d[i + 1];
            i += 2;
            c = u;
            if (u >= 0xD800 && u < 0xDC00) {
                if (i + 1 < n) {
                    uint32_t v = le ? (uint32_t)d[i] | ((uint32_t)d[i + 1] << 8) : ((uint32_t)d[i] << 8) | d[i + 1];
                    if (v >= 0xDC00 && v < 0xE000) { c = 0x10000 + ((u - 0xD800) << 10) + (v - 0xDC00); i += 2; }
                    else c = 0xFFFD;
                } else c = 0xFFFD;
            } else if (u >= 0xDC00 && u < 0xE000) c = 0xFFFD;
        }
        if (c < 0x80) out[o++] = (uint8_t)c;
        else if (c < 0x800) { out[o++] = (uint8_t)(0xC0 | (c >> 6)); out[o++] = (uint8_t)(0x80 | (c & 63)); }
        else if (c < 0x10000) { out[o++] = (uint8_t)(0xE0 | (c >> 12)); out[o++] = (uint8_t)(0x80 | ((c >> 6) & 63)); out[o++] = (uint8_t)(0x80 | (c & 63)); }
        else { out[o++] = (uint8_t)(0xF0 | (c >> 18)); out[o++] = (uint8_t)(0x80 | ((c >> 12) & 63)); out[o++] = (uint8_t)(0x80 | ((c >> 6) & 63)); out[o++] = (uint8_t)(0x80 | (c & 63)); }
    }
    vu_str r = vu_str_from(out, o);
    free(out);
    return r;
}

#include <time.h>
/* a monotonic clock, in nanoseconds */
int64_t vg_now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}
