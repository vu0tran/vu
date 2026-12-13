/* vugrep's glue: isatty, the number of cores, a folder's entries with their kinds (readdir's d_type,
   so no stat per entry), reading a file whole, and the byte scans the search does around a match
   (memchr, memrchr, a newline count) so that a file is never split into lines. */
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <errno.h>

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

/* newlines in s[a..b]: 16 bytes a step, compared at once and counted with popcount */
typedef uint8_t vg_c16 __attribute__((vector_size(16)));
int64_t vg_count_nl(const vu_str *s, int64_t a, int64_t b) {
    if (b > s->len) b = s->len;
    const uint8_t *d = s->data;
    int64_t n = 0;
    const vg_c16 nl = (vg_c16){0} + '\n';
    while (a + 16 <= b) {
        vg_c16 v;
        memcpy(&v, d + a, 16);
        vg_c16 m = (v == nl) & 1;
        uint64_t w[2];
        memcpy(w, &m, 16);
        n += __builtin_popcountll(w[0]) + __builtin_popcountll(w[1]);
        a += 16;
    }
    for (; a < b; a++) n += d[a] == '\n';
    return n;
}

/* whether s holds a zero byte in its first n bytes */
bool vg_has_nul(const vu_str *s, int64_t n) {
    if (n > s->len) n = s->len;
    return n > 0 && memchr(s->data, 0, (size_t)n) != NULL;
}

/* byte i of s (0 past the end) */
int64_t vg_byte(const vu_str *s, int64_t i) { return i >= 0 && i < s->len ? (int64_t)(uint8_t)s->data[i] : 0; }

/* How common each byte is in text and code (higher: more common; counted over this repository's
   .vu, .md, .c, .go and .ts files), to pick the needle's two rarest bytes. */
static const uint8_t vg_rank[256] = {
    0,74,0,0,0,0,0,0,0,165,238,0,0,126,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
    255,173,233,206,163,166,211,186,244,243,215,197,241,200,237,193,229,234,230,223,222,217,221,216,219,213,227,228,179,231,191,169,
    174,196,181,189,183,194,184,176,170,195,164,171,201,188,192,185,187,162,190,207,205,199,198,172,167,168,161,210,224,209,160,248,
    180,247,218,240,235,253,232,220,226,250,182,214,245,225,252,246,236,175,251,249,254,242,239,202,208,212,177,204,178,203,159,0,
    153,129,136,116,83,113,154,139,137,110,94,105,88,98,87,127,86,104,155,145,146,124,141,149,132,73,115,93,150,72,114,151,
    120,97,109,119,92,147,134,103,96,156,108,102,148,143,91,101,107,135,112,111,100,106,123,90,144,85,118,99,131,117,0,122,
    0,0,138,157,89,128,0,82,0,0,0,0,81,0,130,121,71,0,0,0,0,0,0,0,0,80,0,0,0,0,0,0,
    0,95,158,125,142,79,152,78,84,70,77,0,76,75,0,133,140,0,0,0,0,0,0,0,0,0,0,0,0,0,69,68
};
/* the needle's rarest byte's position, and the rarest at another position (-1 if n is 1) */
static void vg_rare2(const uint8_t *p, int64_t n, int64_t *r1, int64_t *r2) {
    int64_t a = 0;
    for (int64_t k = 1; k < n; k++) if (vg_rank[p[k]] < vg_rank[p[a]]) a = k;
    int64_t b = -1;
    for (int64_t k = 0; k < n; k++) if (k != a && (b < 0 || vg_rank[p[k]] < vg_rank[p[b]])) b = k;
    *r1 = a;
    *r2 = b;
}
static int64_t vg_rare_pos(const uint8_t *p, int64_t n) {
    int64_t a, b;
    vg_rare2(p, n, &a, &b);
    return a;
}

typedef uint8_t vg_v16 __attribute__((vector_size(16)));
static inline vg_v16 vg_load(const uint8_t *p) { vg_v16 v; memcpy(&v, p, 16); return v; }

/* the first index at or after i of the literal, or -1. Packed pairs (as rg's memchr crate does): 16
   positions at a time are tested for the needle's two rarest bytes at their offsets, and only
   positions where both are there are compared whole. (macOS's memmem compares at every position.) */
int64_t vg_find(const vu_str *s, const vu_str *lit, int64_t i) {
    if (i < 0) i = 0;
    int64_t n = lit->len;
    if (n == 0) return i <= s->len ? i : -1;
    if (i + n > s->len) return -1;
    const uint8_t *d = s->data, *p = lit->data;
    if (n == 1) {
        const uint8_t *q = memchr(d + i, p[0], (size_t)(s->len - i));
        return q ? (int64_t)(q - d) : -1;
    }
    int64_t r1, r2;
    vg_rare2(p, n, &r1, &r2);
    const vg_v16 b1 = (vg_v16){0} + p[r1], b2 = (vg_v16){0} + p[r2];
    int64_t last = s->len - n;      /* the last start that fits */
    int64_t at = i;
    while (at + 15 <= last) {
        vg_v16 m = (vg_load(d + at + r1) == b1) & (vg_load(d + at + r2) == b2);
        uint64_t lo, hi;
        memcpy(&lo, &m, 8);
        memcpy(&hi, (uint8_t *)&m + 8, 8);
        while (lo) {
            int k = __builtin_ctzll(lo) >> 3;
            if (memcmp(d + at + k, p, (size_t)n) == 0) return at + k;
            lo &= ~((uint64_t)0xFF << (k * 8));
        }
        while (hi) {
            int k = __builtin_ctzll(hi) >> 3;
            if (memcmp(d + at + 8 + k, p, (size_t)n) == 0) return at + 8 + k;
            hi &= ~((uint64_t)0xFF << (k * 8));
        }
        at += 16;
    }
    for (; at <= last; at++)
        if (d[at + r1] == p[r1] && d[at + r2] == p[r2] && memcmp(d + at, p, (size_t)n) == 0) return at;
    return -1;
}

static inline uint8_t vg_low(uint8_t c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }

/* the same, ignoring ASCII case (lit is lower-case): the packed pairs compare (byte | 0x20) for
   letters */
int64_t vg_find_ci(const vu_str *s, const vu_str *lit, int64_t i) {
    if (i < 0) i = 0;
    int64_t n = lit->len;
    if (n == 0) return i <= s->len ? i : -1;
    if (i + n > s->len) return -1;
    const uint8_t *d = s->data, *p = lit->data;
    int64_t r1, r2;
    vg_rare2(p, n, &r1, &r2);
    if (r2 < 0) r2 = r1;
    uint8_t c1 = p[r1], c2 = p[r2];
    uint8_t f1 = (c1 >= 'a' && c1 <= 'z') ? 0x20 : 0, f2 = (c2 >= 'a' && c2 <= 'z') ? 0x20 : 0;
    const vg_v16 b1 = (vg_v16){0} + c1, b2 = (vg_v16){0} + c2, m1 = (vg_v16){0} + f1, m2 = (vg_v16){0} + f2;
    int64_t last = s->len - n;
    int64_t at = i;
    while (at + 15 <= last) {
        vg_v16 m = ((vg_load(d + at + r1) | m1) == b1) & ((vg_load(d + at + r2) | m2) == b2);
        uint64_t w[2];
        memcpy(w, &m, 16);
        for (int h = 0; h < 2; h++) {
            uint64_t x = w[h];
            while (x) {
                int k = (__builtin_ctzll(x) >> 3) + h * 8;
                const uint8_t *st = d + at + k;
                int64_t j = 0;
                while (j < n && vg_low(st[j]) == p[j]) j++;
                if (j == n) return at + k;
                x &= ~((uint64_t)0xFF << ((k - h * 8) * 8));
            }
        }
        at += 16;
    }
    for (; at <= last; at++) {
        int64_t j = 0;
        while (j < n && vg_low(d[at + j]) == p[j]) j++;
        if (j == n) return at;
    }
    return -1;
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

/* a copy with each zero byte made a newline (rg's view of a binary file it was asked to search) */
vu_str vg_nul_to_nl(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    for (int64_t i = 0; i < r.len; i++) if (r.data[i] == 0) r.data[i] = '\n';
    return r;
}

/* whether standard input is a pipe or a file (rg searches it then, when given no path) */
bool vg_stdin_searchable(void) {
    struct stat st;
    return fstat(0, &st) == 0 && (S_ISFIFO(st.st_mode) || S_ISREG(st.st_mode) || S_ISSOCK(st.st_mode));
}

/* all of standard input */
vu_str vg_read_stdin(void) {
    size_t cap = 65536, len = 0;
    char *buf = malloc(cap);
    for (;;) {
        if (len == cap) { cap *= 2; buf = realloc(buf, cap); }
        ssize_t r = read(0, buf + len, cap - len);
        if (r < 0) { if (errno == EINTR) continue; break; }
        if (r == 0) break;
        len += (size_t)r;
    }
    vu_str s = vu_str_from(buf, (int64_t)len);
    free(buf);
    return s;
}

/* fs.read lets 2 threads open files at once on macOS by default (its kernel serializes open). For a
   search, which does little per file, more at once pays: on a 10-core M1 Max over this repository
   (8,400 files), 2 took 0.127 s and 0.34 CPU-seconds, 4 took 0.106 s and 0.51, 6 took 0.100 s and
   0.53 (rg: 0.111 s, 0.88). VU_OPEN_GATE set by the user still wins. */
__attribute__((constructor)) static void vg_gate(void) { setenv("VU_OPEN_GATE", "6", 0); }
