/* JSON for to_json and from_json: string escaping for the encoder, and the decoder's scanner. The
   code for each type (vu_jenc_T, vu_jdec_T) is generated; these handle the plain values. */
/* (inline: most pieces are a few bytes and fit in what the output already has) */
static inline void vu_jcat(vu_str *o, const char *s, int64_t n) {
    if (__builtin_expect(o->cap - o->len >= n, 1)) { memcpy(o->data + o->len, s, (size_t)n); o->len += n; }
    else vu_str_cat_bytes(o, (const uint8_t *)s, n);
}
static inline bool vu_jisws(uint8_t c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t'; }
/* The end of the run of plain bytes in a string from p (printable ASCII but '"' and '\\'): the scan
   every string, key and skipped value goes through, and to_json's escaping. 8 bytes at a time in a
   register, with the usual has-a-zero-byte trick (its lowest flagged byte is exact). NEON measured
   slower (M1: 30% fewer instructions, 35% more time: each 16-byte step waits on moving its result back
   to a general register, and JSON's runs are mostly shorter than 16 bytes). */
static inline const uint8_t *vu_jplain(const uint8_t *p, const uint8_t *e) {
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    const uint64_t L = 0x0101010101010101ULL, H = 0x8080808080808080ULL;
    while (e - p >= 8) {
        uint64_t w, q, b;
        memcpy(&w, p, 8);
        q = w ^ (0x22 * L);
        b = w ^ (0x5C * L);
        uint64_t m = (((w - 0x20 * L) & ~w) | w | ((q - L) & ~q) | ((b - L) & ~b)) & H;
        if (m) return p + (__builtin_ctzll(m) >> 3);
        p += 8;
    }
#endif
    while (p < e && *p >= 0x20 && *p != '"' && *p != '\\' && *p < 0x80) p++;
    return p;
}
/* A JSON string: quotes, backslashes and control characters escaped; bytes that aren't UTF-8 become U+FFFD. */
static void vu_jenc_bytes(vu_str *o, const uint8_t *s, int64_t n) {
    static const char hex[] = "0123456789abcdef";
    vu_str_reserve(o, n + 2);
    vu_jcat(o, "\"", 1);
    int64_t i = 0, run = 0;
    while (i < n) {
        i = vu_jplain(s + i, s + n) - s;
        if (i >= n) break;
        uint8_t c = s[i];
        if (i > run) vu_str_cat_bytes(o, s + run, i - run);
        if (c == '"' || c == '\\') { char e[2] = {'\\', (char)c}; vu_jcat(o, e, 2); i++; }
        else if (c < 0x20) {
            const char *sh = c == '\n' ? "\\n" : c == '\t' ? "\\t" : c == '\r' ? "\\r" : c == '\b' ? "\\b" : c == '\f' ? "\\f" : NULL;
            if (sh) vu_jcat(o, sh, 2);
            else { char e[6] = {'\\', 'u', '0', '0', hex[c >> 4], hex[c & 15]}; vu_jcat(o, e, 6); }
            i++;
        } else {
            size_t k = vu_utf8_len(s + i, (size_t)(n - i));
            if (!k) { vu_jcat(o, "\\ufffd", 6); i++; }
            else { vu_str_cat_bytes(o, s + i, (int64_t)k); i += (int64_t)k; }
        }
        run = i;
    }
    if (i > run) vu_str_cat_bytes(o, s + run, i - run);
    vu_jcat(o, "\"", 1);
}
static void vu_jenc_Str(vu_str *o, const vu_str *v) { vu_jenc_bytes(o, v->data, v->len); }
static void vu_jenc_Int(vu_str *o, const int64_t *v) {
    char b[24], *p = b + sizeof b;
    unsigned long long u = *v < 0 ? 0ULL - (unsigned long long)*v : (unsigned long long)*v;
    p = vu_utoa(p, u);
    if (*v < 0) *--p = '-';
    vu_jcat(o, p, (int64_t)(b + sizeof b - p));
}
static void vu_jenc_Byte(vu_str *o, const uint8_t *v) { int64_t x = *v; vu_jenc_Int(o, &x); }
static void vu_jenc_Bool(vu_str *o, const bool *v) { if (*v) vu_jcat(o, "true", 4); else vu_jcat(o, "false", 5); }
/* NaN and the infinities have no JSON form: they become null, as in JavaScript. */
static void vu_jenc_Float(vu_str *o, const double *v) {
    if (!isfinite(*v)) { vu_jcat(o, "null", 4); return; }
    vu_str_cat_float(o, *v);
}
#define VU_JSON_DEPTH 1000
typedef struct {
    const uint8_t *s, *p, *end;
    int depth;
    vu_str err;    /* what went wrong, and where */
    vu_str path;   /* where in the value: items[3].qty (built as the decoders return) */
    bool views;    /* a string with no escapes may be a view of the text, which outlives the value
                      (the compiler proves it: jview_scan) */
} vu_jp;
static bool vu_jfail(vu_jp *j, const char *what) {
    if (!j->err.len) {
        drop_Str(&j->err);
        j->err = vu_errf("%s at byte %lld", what, (long long)(j->p - j->s));
    }
    return false;
}
/* Puts a field name or a list index in front of the path to the error. Past 200 bytes the outer
   part is left out ("...") so deep data can't make a huge message. */
static void vu_jpath(vu_jp *j, const char *name, int64_t n, int64_t index) {
    if (j->path.len >= 200) {
        if (j->path.data[0] != '.') { vu_str p = {0}; vu_jcat(&p, "...", 3); vu_str_cat_bytes(&p, j->path.data, j->path.len); drop_Str(&j->path); j->path = p; }
        return;
    }
    vu_str p = {0};
    if (name) vu_str_cat_bytes(&p, (const uint8_t *)name, n);
    else { char b[32]; int k = snprintf(b, sizeof b, "[%lld]", (long long)index); vu_jcat(&p, b, k); }
    if (j->path.len && j->path.data[0] != '[') vu_jcat(&p, ".", 1);
    vu_str_cat_bytes(&p, j->path.data, j->path.len);
    drop_Str(&j->path);
    j->path = p;
}
/* Whitespace: most calls start on a token (inline, one compare); a run's first two bytes one by one
   (": ", ",\n"), then 8 spaces at a time (indentation). (Finding the first non-space of a word with
   a count of trailing zeros measured slower: each step's address waits on the last one's result,
   where the byte loop runs ahead on prediction. Not inlined measured slower too: the call cost more
   than it saved, M1, bench/rtscan/jdec 0.61 s against 0.52 s inlined.) */
static inline void vu_jws_run(vu_jp *j) {
    const uint8_t *p = j->p, *e = j->end;
    for (int k = 0; k < 2; k++) { if (p >= e || !vu_jisws(*p)) { j->p = p; return; } p++; }
    for (uint64_t w; e - p >= 8 && (memcpy(&w, p, 8), w == 0x2020202020202020ULL);) p += 8;
    while (p < e && vu_jisws(*p)) p++;
    j->p = p;
}
static inline void vu_jws(vu_jp *j) {
    if (j->p < j->end && *j->p <= ' ') vu_jws_run(j);
}
static bool vu_jword(vu_jp *j, const char *w, size_t n) {
    if ((size_t)(j->end - j->p) >= n && memcmp(j->p, w, n) == 0) { j->p += n; return true; }
    return false;
}
/* Is the next value null? (Then it's read.) */
static bool vu_jnull(vu_jp *j) {
    vu_jws(j);
    return j->p < j->end && *j->p == 'n' && vu_jword(j, "null", 4);
}
static bool vu_jdec_Bool(vu_jp *j, bool *out) {
    vu_jws(j);
    if (vu_jword(j, "true", 4)) { *out = true; return true; }
    if (vu_jword(j, "false", 5)) { *out = false; return true; }
    return vu_jfail(j, "expected true or false");
}
/* The extent of a JSON number: -?(0|[1-9][0-9]*)(.[0-9]+)?([eE][+-]?[0-9]+)?; whole says it has no
   fraction or exponent. */
static bool vu_jnum(vu_jp *j, const uint8_t **a, bool *whole) {
    vu_jws(j);
    const uint8_t *p = j->p, *e = j->end;
    *a = p;
    *whole = true;
    if (p < e && *p == '-') p++;
    if (p < e && *p == '0') p++;
    else if (p < e && *p >= '1' && *p <= '9') { while (p < e && *p >= '0' && *p <= '9') p++; }
    else return vu_jfail(j, "expected a number");
    if (p < e && *p == '.') {
        p++;
        *whole = false;
        if (!(p < e && *p >= '0' && *p <= '9')) { j->p = p; return vu_jfail(j, "expected a digit after '.'"); }
        while (p < e && *p >= '0' && *p <= '9') p++;
    }
    if (p < e && (*p == 'e' || *p == 'E')) {
        p++;
        *whole = false;
        if (p < e && (*p == '+' || *p == '-')) p++;
        if (!(p < e && *p >= '0' && *p <= '9')) { j->p = p; return vu_jfail(j, "expected a digit in the exponent"); }
        while (p < e && *p >= '0' && *p <= '9') p++;
    }
    j->p = p;
    return true;
}
static __attribute__((noinline)) bool vu_jdec_int_slow(vu_jp *j, int64_t *out) {
    const uint8_t *a;
    bool whole;
    if (!vu_jnum(j, &a, &whole)) return false;
    if (!whole) { j->p = a; return vu_jfail(j, "expected a whole number"); }
    bool neg = *a == '-';
    uint64_t v = 0, lim = neg ? (uint64_t)INT64_MAX + 1 : (uint64_t)INT64_MAX;
    if (j->p - (a + neg) <= 18) {   /* (18 digits can't overflow: no check per digit) */
        for (const uint8_t *q = a + neg; q < j->p; q++) v = v * 10 + (uint64_t)(*q - '0');
        *out = neg ? (int64_t)(0 - v) : (int64_t)v;
        return true;
    }
    for (const uint8_t *q = a + neg; q < j->p; q++) {
        uint64_t d = (uint64_t)(*q - '0');
        if (v > (lim - d) / 10) { j->p = a; return vu_jfail(j, "number too large for an Int"); }
        v = v * 10 + d;
    }
    *out = neg ? (int64_t)(0 - v) : (int64_t)v;
    return true;
}
/* A flat object's speculative decoder checks the delimiter itself. Leave
   the parser and output untouched until the whole object is recognized.
   At most 18 digits fit unconditionally. A nineteenth fails the following
   delimiter check and is parsed with the usual signed range checks. */
static VU_AINL bool vu_jflat_int(const uint8_t **cursor, const uint8_t *end, int64_t *out) {
    const uint8_t *p = *cursor;
    if (p == end || (unsigned)*p - '0' > 9) return false;
    int64_t n = *p++ - '0';
    if (n) {
        const uint8_t *a = p;
        while (p < end && (unsigned)*p - '0' < 10 && p - a < 17)
            n = n * 10 + (*p++ - '0');
    }
    *cursor = p;
    *out = n;
    return true;
}
/* Opening quote included in the field prefix. No allocation is needed
   even when a later field forces the entire probe to be discarded. */
static VU_AINL bool vu_jflat_str(const uint8_t **cursor, const uint8_t *end, vu_str *out) {
    const uint8_t *p = *cursor, *q = p;
#if defined(__aarch64__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    /* A vector load only when it is entirely in the document. Check
       halves separately so a short field needs one scalar test. */
    typedef uint8_t vu_bytes16 __attribute__((vector_size(16)));
    while (end - q >= 16) {
        vu_bytes16 x;
        memcpy(&x, q, 16);
        vu_bytes16 special = ((x - 32) >= 96) | (x == 34) | (x == 92);
        uint64_t mask;
        memcpy(&mask, &special, 8);
        if (mask) { q += __builtin_ctzll(mask) >> 3; goto found; }
        memcpy(&mask, (const uint8_t *)&special + 8, 8);
        if (mask) { q += 8 + (__builtin_ctzll(mask) >> 3); goto found; }
        q += 16;
    }
    q = vu_jplain(q, end);
found:
#else
    q = vu_jplain(q, end);
#endif
    if (q == end || *q != '"') return false;
    *out = q == p ? (vu_str){0} : (vu_str){(uint8_t *)p, q - p, -1};
    *cursor = q + 1;
    return true;
}

static VU_AINL bool vu_jdec_Int(vu_jp *j, int64_t *out) {
    /* Common positive integers need one pass. Leave the cursor on
       the token for the general scanner on fractions, exponents and long
       values so their range checks and diagnostic offsets stay identical. */
    vu_jws(j);
    const uint8_t *p = j->p, *end = j->end;
    int64_t small;
    if (vu_jflat_int(&p, end, &small) &&
        (p == end || *p == ',' || *p == '}' || *p == ']' || vu_jisws(*p))) {
        *out = small;
        j->p = p;
        return true;
    }
    return vu_jdec_int_slow(j, out);
}
static bool vu_jdec_Byte(vu_jp *j, uint8_t *out) {
    const uint8_t *a = j->p;
    int64_t v;
    if (!vu_jdec_Int(j, &v)) return false;
    if (v < 0 || v > 255) { j->p = a; vu_jws(j); return vu_jfail(j, "expected a number from 0 to 255"); }
    *out = (uint8_t)v;
    return true;
}
/* An Int32 field's value, read into an Int. */
static bool vu_jdec_I32(vu_jp *j, int64_t *out) {
    const uint8_t *a = j->p;
    int64_t v;
    if (!vu_jdec_Int(j, &v)) return false;
    if (v != (int64_t)(int32_t)v) { j->p = a; vu_jws(j); return vu_jfail(j, "expected a number from -2147483648 to 2147483647"); }
    *out = v;
    return true;
}
static bool vu_jdec_Float(vu_jp *j, double *out) {
    const uint8_t *a;
    bool whole;
    if (!vu_jnum(j, &a, &whole)) return false;
    vu_str view = {(uint8_t *)a, (int64_t)(j->p - a), 0}, e = {0};
    if (!vu_parse_float(&view, out, &e)) { drop_Str(&e); j->p = a; return vu_jfail(j, "expected a number"); }
    if (!isfinite(*out)) { j->p = a; return vu_jfail(j, "number too large for a Float"); }
    return true;
}
static int vu_jhex4(const uint8_t *p) {
    int v = 0;
    for (int i = 0; i < 4; i++) {
        int c = p[i], d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
        if (d < 0) return -1;
        v = v * 16 + d;
    }
    return v;
}
static void vu_jutf8(vu_str *o, int cp) {
    uint8_t b[4];
    int n;
    if (cp < 0x80) { b[0] = (uint8_t)cp; n = 1; }
    else if (cp < 0x800) { b[0] = (uint8_t)(0xC0 | (cp >> 6)); b[1] = (uint8_t)(0x80 | (cp & 0x3F)); n = 2; }
    else if (cp < 0x10000) { b[0] = (uint8_t)(0xE0 | (cp >> 12)); b[1] = (uint8_t)(0x80 | ((cp >> 6) & 0x3F)); b[2] = (uint8_t)(0x80 | (cp & 0x3F)); n = 3; }
    else { b[0] = (uint8_t)(0xF0 | (cp >> 18)); b[1] = (uint8_t)(0x80 | ((cp >> 12) & 0x3F)); b[2] = (uint8_t)(0x80 | ((cp >> 6) & 0x3F)); b[3] = (uint8_t)(0x80 | (cp & 0x3F)); n = 4; }
    vu_str_cat_bytes(o, b, n);
}
/* A string (the opening quote is next): escapes decoded, UTF-8 checked. */
static __attribute__((noinline)) bool vu_jdec_str_slow(vu_jp *j, vu_str *out) {
    vu_jws(j);
    if (j->p >= j->end || *j->p != '"') return vu_jfail(j, "expected a string");
    const uint8_t *p = ++j->p, *e = j->end;
    if (j->views) {
        /* (an empty string stays {0}, as below: an empty map key is named [0] in an error's path) */
        const uint8_t *q = p;
        for (;;) {
            q = vu_jplain(q, e);
            if (q >= e || *q < 0x80) break;
            size_t k = vu_utf8_len(q, (size_t)(e - q));
            if (!k) break;
            q += k;
        }
        if (q < e && *q == '"' && q > p) { *out = (vu_str){(uint8_t *)p, (int64_t)(q - p), -1}; j->p = q + 1; return true; }
    }
    vu_str s = {0};
    for (;;) {
        const uint8_t *run = p;
        p = vu_jplain(p, e);
#ifdef VU_JWORDS
        /* Only a fully scanned, unescaped ASCII value. Escapes, UTF-8 and
           incomplete tokens still use the normal validating decoder. */
        if (!s.len && run == j->p && p > run && p-run <= 32 && p < e && *p == '"') {
            const char *word = vu_intern_literal(run, p-run);
            if (word) {
                *out = vu_str_lit(word, p-run);
                j->p = p+1;
                return true;
            }
        }
#endif
        if (p > run) vu_str_cat_bytes(&s, run, (int64_t)(p - run));
        if (p >= e) { j->p = p; drop_Str(&s); return vu_jfail(j, "unterminated string"); }
        uint8_t c = *p;
        if (c == '"') { j->p = p + 1; *out = s; return true; }
        if (c < 0x20) { j->p = p; drop_Str(&s); return vu_jfail(j, "control character in a string"); }
        if (c >= 0x80) {
            size_t k = vu_utf8_len(p, (size_t)(e - p));
            if (!k) { j->p = p; drop_Str(&s); return vu_jfail(j, "invalid UTF-8 in a string"); }
            vu_str_cat_bytes(&s, p, (int64_t)k);
            p += k;
            continue;
        }
        /* a backslash */
        if (p + 1 >= e) { j->p = p; drop_Str(&s); return vu_jfail(j, "unterminated string"); }
        uint8_t x = p[1];
        const char *simple = x == '"' ? "\"" : x == '\\' ? "\\" : x == '/' ? "/" : x == 'n' ? "\n" : x == 't' ? "\t"
                           : x == 'r' ? "\r" : x == 'b' ? "\b" : x == 'f' ? "\f" : NULL;
        if (simple) { vu_jcat(&s, simple, 1); p += 2; continue; }
        if (x != 'u') { j->p = p; drop_Str(&s); return vu_jfail(j, "bad escape in a string"); }
        int cp = e - p >= 6 ? vu_jhex4(p + 2) : -1;
        if (cp < 0) { j->p = p; drop_Str(&s); return vu_jfail(j, "bad \\u escape"); }
        p += 6;
        if (cp >= 0xD800 && cp < 0xDC00) {
            int lo = e - p >= 6 && p[0] == '\\' && p[1] == 'u' ? vu_jhex4(p + 2) : -1;
            if (lo < 0xDC00 || lo >= 0xE000) { j->p = p - 6; drop_Str(&s); return vu_jfail(j, "unpaired surrogate in a string"); }
            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
            p += 6;
        } else if (cp >= 0xDC00 && cp < 0xE000) { j->p = p - 6; drop_Str(&s); return vu_jfail(j, "unpaired surrogate in a string"); }
        vu_jutf8(&s, cp);
    }
}
/* Most keys and values are single runs of printable ASCII. A short copy
   may read a whole block only when it is still within this input. */
static VU_AINL bool vu_jdec_Str(vu_jp *j, vu_str *out) {
    const uint8_t *p = j->p, *end = j->end;
    if (p < end && *p++ == '"') {
        const uint8_t *q = vu_jplain(p, end);
        if (q < end && *q == '"') {
            int64_t n = q - p;
            j->p = q + 1;
            if (!n) { *out = (vu_str){0}; return true; }
            if (j->views) { *out = (vu_str){(uint8_t *)p, n, -1}; return true; }
#ifdef VU_JWORDS
            if (n <= 32) {
                const char *word = vu_intern_literal(p, n);
                if (word) { *out = vu_str_lit(word, n); return true; }
            }
#endif
            if (n <= 16 && end - p >= 16) {
                uint8_t *dst = vu_spop16();
                if (dst) { memcpy(dst, p, 16); *out = (vu_str){dst, n, 16}; return true; }
            }
            *out = vu_str_dup_g(&(vu_str){(uint8_t *)p, n, -1});
            return true;
        }
    }
    return vu_jdec_str_slow(j, out);
}
/* Checks a string as vu_jdec_Str reads it (the same errors at the same bytes), keeping nothing: for
   values the program never reads (a field it has no use for, an unknown key). */
static bool vu_jchk_Str(vu_jp *j) {
    vu_jws(j);
    if (j->p >= j->end || *j->p != '"') return vu_jfail(j, "expected a string");
    const uint8_t *p = ++j->p, *e = j->end;
    for (;;) {
        p = vu_jplain(p, e);
        if (p >= e) { j->p = p; return vu_jfail(j, "unterminated string"); }
        uint8_t c = *p;
        if (c == '"') { j->p = p + 1; return true; }
        if (c < 0x20) { j->p = p; return vu_jfail(j, "control character in a string"); }
        if (c >= 0x80) {
            size_t k = vu_utf8_len(p, (size_t)(e - p));
            if (!k) { j->p = p; return vu_jfail(j, "invalid UTF-8 in a string"); }
            p += k;
            continue;
        }
        if (p + 1 >= e) { j->p = p; return vu_jfail(j, "unterminated string"); }
        uint8_t x = p[1];
        if (x == '"' || x == '\\' || x == '/' || x == 'n' || x == 't' || x == 'r' || x == 'b' || x == 'f') { p += 2; continue; }
        if (x != 'u') { j->p = p; return vu_jfail(j, "bad escape in a string"); }
        int cp = e - p >= 6 ? vu_jhex4(p + 2) : -1;
        if (cp < 0) { j->p = p; return vu_jfail(j, "bad \\u escape"); }
        p += 6;
        if (cp >= 0xD800 && cp < 0xDC00) {
            int lo = e - p >= 6 && p[0] == '\\' && p[1] == 'u' ? vu_jhex4(p + 2) : -1;
            if (lo < 0xDC00 || lo >= 0xE000) { j->p = p - 6; return vu_jfail(j, "unpaired surrogate in a string"); }
            p += 6;
        } else if (cp >= 0xDC00 && cp < 0xE000) { j->p = p - 6; return vu_jfail(j, "unpaired surrogate in a string"); }
    }
}
/* The other plain values, checked the same way */
static bool vu_jchk_Int(vu_jp *j) { int64_t v; return vu_jdec_Int(j, &v); }
static bool vu_jchk_I32(vu_jp *j) { int64_t v; return vu_jdec_I32(j, &v); }
static bool vu_jchk_Byte(vu_jp *j) { uint8_t v; return vu_jdec_Byte(j, &v); }
static bool vu_jchk_Bool(vu_jp *j) { bool v; return vu_jdec_Bool(j, &v); }
static bool vu_jchk_Float(vu_jp *j) { double v; return vu_jdec_Float(j, &v); }
static bool vu_jdeeper(vu_jp *j) {
    if (++j->depth > VU_JSON_DEPTH) return vu_jfail(j, "nested deeper than 1000 levels");
    return true;
}
/* Arrays: begin reads '['; next says whether a value follows (1), the array ended (0), or it's malformed (-1). */
static bool vu_jarr_begin(vu_jp *j) {
    vu_jws(j);
    if (j->p >= j->end || *j->p != '[') return vu_jfail(j, "expected a list");
    j->p++;
    return vu_jdeeper(j);
}
static VU_AINL int vu_jarr_next(vu_jp *j, bool first) {
    if (!first && j->p < j->end && *j->p == ',') { j->p++; return 1; }
    vu_jws(j);
    if (j->p < j->end && *j->p == ']') { j->p++; j->depth--; return 0; }
    if (!first) {
        if (j->p >= j->end || *j->p != ',') { vu_jfail(j, "expected ',' or ']'"); return -1; }
        j->p++;
    }
    return 1;
}
/* Objects: next reads a key and its ':' (1), the end '}' (0), or fails (-1). */
static bool vu_jobj_begin(vu_jp *j) {
    vu_jws(j);
    if (j->p >= j->end || *j->p != '{') return vu_jfail(j, "expected an object");
    j->p++;
    return vu_jdeeper(j);
}
static int vu_jobj_next(vu_jp *j, bool first, vu_str *key) {
    vu_jws(j);
    if (j->p < j->end && *j->p == '}') { j->p++; j->depth--; return 0; }
    if (!first) {
        if (j->p >= j->end || *j->p != ',') { vu_jfail(j, "expected ',' or '}'"); return -1; }
        j->p++;
        vu_jws(j);
    }
    if (!vu_jdec_Str(j, key)) return -1;
    vu_jws(j);
    if (j->p >= j->end || *j->p != ':') { drop_Str(key); vu_jfail(j, "expected ':'"); return -1; }
    j->p++;
    return 1;
}
/* Skip only JSON whitespace while predicting a field. Keep the cursor
   local until the complete key and colon match. On a miss the ordinary
   parser must see the original delimiter, including any invalid byte. */
static inline const uint8_t *vu_jindent(const uint8_t *p, const uint8_t *end) {
    if (__builtin_expect(p < end && *p <= ' ', 0)) {
        if (vu_jisws(*p)) ++p;
        for (uint32_t w; end - p >= 4 && (memcpy(&w, p, 4), w == 0x20202020U);) p += 4;
        while (p < end && vu_jisws(*p)) ++p;
    }
    return p;
}
/* A field of an object that the type it's read into doesn't have, as it came in the last object of
   that type: the name with its quotes and colon, and the field after which it came (nx in jdec_fields).
   A service seldom uses every field its clients send, and they send them in the same order every time, so
   the next object's is passed over with one comparison of the whole token, where reading the name, looking
   it up and finding it's none of the fields took a call and a scan. A hit is the same bytes that weren't
   a field then, so they aren't now; anything else goes the ordinary way. */
#define VU_JUNKS 16
typedef struct { uint8_t len, at; uint8_t text[30]; } vu_junk;
static VU_AINL bool vu_junk_is(const vu_junk *u, const uint8_t *p, int64_t left, int nx) {
    int64_t n = u->len;
    if (n == 0 || u->at != nx || left < n) return false;
    if (n < 8) return memcmp(p, u->text, (size_t)n) == 0;
    uint64_t a, b;
    for (int64_t i = 0; i + 8 <= n; i += 8) {
        memcpy(&a, p + i, 8); memcpy(&b, u->text + i, 8);
        if (a != b) return false;
    }
    memcpy(&a, p + n - 8, 8); memcpy(&b, u->text + n - 8, 8);
    return a == b;
}
/* (key, just read by vu_jobj_key: kept when it's a view of the text, so has no escapes, with its colon right after it) */
static void vu_junk_note(vu_junk *u, const vu_str *key, int nx) {
    u->len = 0;
    if (key->cap != -1 || key->len > (int64_t)sizeof u->text - 3 || key->data[key->len + 1] != ':') return;
    memcpy(u->text, key->data - 1, (size_t)key->len + 3);
    u->len = (uint8_t)(key->len + 3);
    u->at = (uint8_t)nx;
}
/* vu_jobj_next for a struct's or an enum's fields, whose names are only compared: a name without
   escapes (almost every one) is a view into the text, not a copy (dropping it frees nothing). */
static int vu_jobj_key(vu_jp *j, bool first, vu_str *key) {
    vu_jws(j);
    if (j->p < j->end && *j->p == '}') { j->p++; j->depth--; return 0; }
    if (!first) {
        if (j->p >= j->end || *j->p != ',') { vu_jfail(j, "expected ',' or '}'"); return -1; }
        j->p++;
        vu_jws(j);
    }
    const uint8_t *q = j->p;
    if (q < j->end && *q == '"') q = vu_jplain(q + 1, j->end);
    if (q < j->end && *q == '"') {
        *key = (vu_str){(uint8_t *)(j->p + 1), (int64_t)(q - j->p - 1), -1};
        j->p = q + 1;
    } else if (!vu_jdec_Str(j, key)) return -1;
    vu_jws(j);
    if (j->p >= j->end || *j->p != ':') { drop_Str(key); vu_jfail(j, "expected ':'"); return -1; }
    j->p++;
    return 1;
}
static bool vu_jkey(const vu_str *k, const char *name, int64_t n) { return k->len == n && memcmp(k->data, name, (size_t)n) == 0; }
/* vu_jobj_key for an object whose keys are only checked (a skipped value): 1 when a key and its ':'
   were read, 0 at the end '}', -1 on an error. */
static int vu_jobj_skipkey(vu_jp *j, bool first) {
    vu_jws(j);
    if (j->p < j->end && *j->p == '}') { j->p++; j->depth--; return 0; }
    if (!first) {
        if (j->p >= j->end || *j->p != ',') { vu_jfail(j, "expected ',' or '}'"); return -1; }
        j->p++;
        vu_jws(j);
    }
    if (!vu_jchk_Str(j)) return -1;
    vu_jws(j);
    if (j->p >= j->end || *j->p != ':') { vu_jfail(j, "expected ':'"); return -1; }
    j->p++;
    return 1;
}
/* Skips any value (a field the type doesn't have, or one the program never reads), checking it as
   reading it would but building nothing. */
static bool vu_jskip(vu_jp *j) {
    vu_jws(j);
    if (j->p >= j->end) return vu_jfail(j, "expected a value");
    uint8_t c = *j->p;
    if (c == '"') return vu_jchk_Str(j);
    if (c == 't' || c == 'f') { bool b; return vu_jdec_Bool(j, &b); }
    if (c == 'n') { if (vu_jnull(j)) return true; return vu_jfail(j, "expected a value"); }
    if (c == '[') {
        if (!vu_jarr_begin(j)) return false;
        for (bool first = true;; first = false) {
            int r = vu_jarr_next(j, first);
            if (r <= 0) return r == 0;
            if (!vu_jskip(j)) return false;
        }
    }
    if (c == '{') {
        if (!vu_jobj_begin(j)) return false;
        for (bool first = true;; first = false) {
            int r = vu_jobj_skipkey(j, first);
            if (r <= 0) return r == 0;
            if (!vu_jskip(j)) return false;
        }
    }
    const uint8_t *a;
    bool whole;
    return vu_jnum(j, &a, &whole);
}
/* vu_jskip, with a plain string (a skipped value's usual kind) read here */
static VU_AINL bool vu_jpass(vu_jp *j) {
    const uint8_t *p = j->p, *end = j->end;
    if (p < end && *p == ' ') p++;
    if (p < end && *p == '"') {
        const uint8_t *q = vu_jplain(p + 1, end);
        if (q < end && *q == '"') { j->p = q + 1; return true; }
    }
    return vu_jskip(j);
}
/* After the whole value: only whitespace may follow. Then the error, if any, gets its path. */
static bool vu_jdone(vu_jp *j, bool ok, vu_str *err) {
    if (ok) {
        vu_jws(j);
        if (j->p != j->end) ok = vu_jfail(j, "extra data after the JSON value");
    }
    if (!ok) {
        if (j->path.len) {
            vu_str m = {0};
            vu_str_cat_bytes(&m, j->path.data, j->path.len);
            vu_jcat(&m, ": ", 2);
            vu_str_cat_bytes(&m, j->err.data, j->err.len);
            drop_Str(&j->err);
            *err = m;
        } else *err = j->err;
        j->err = (vu_str){0};
    }
    drop_Str(&j->path);
    return ok;
}

/* A conservative subset of the typed decoder. Leave every other spelling
   and every diagnostic to the full decoder. No partial sum escapes. */
static inline __attribute__((always_inline)) bool vu_bulk_int(const uint8_t **cursor, const uint8_t *end, int64_t *out) {
    const uint8_t *p = *cursor;
    bool neg = p < end && *p == '-';
    p += neg;
    if (p == end || (unsigned)(*p - '0') > 9) return false;
    int64_t v = *p++ - '0';
    if (v) {
        const uint8_t *first = p;
        while (p < end && (unsigned)(*p - '0') <= 9) {
            if (p - first >= 17) return false;
            v = v * 10 + (*p++ - '0');
        }
    }
    *out = neg ? -v : v;
    *cursor = p;
    return true;
}

static inline const uint8_t *vu_bulk_ws(const uint8_t *p, const uint8_t *end) {
    while (p < end && *p <= 32 && vu_jisws(*p)) ++p;
    return p;
}

/* The compact spelling is one constant-width comparison. A field token
   includes its leading '{' or ',' and trailing colon. Never skip inside a key. */
static inline __attribute__((always_inline)) bool vu_bulk_token(const uint8_t **cursor, const uint8_t *end, const char *key, size_t len) {
    const uint8_t *p = *cursor;
    if ((size_t)(end - p) >= len && !memcmp(p, key, len)) {
        p += len;
    } else {
        p = vu_bulk_ws(p, end);
        if (p == end || *p++ != (uint8_t)key[0]) return false;
        if (len > 1) {
            p = vu_bulk_ws(p, end);
            if ((size_t)(end - p) < len - 2 || memcmp(p, key + 1, len - 2)) return false;
            p = vu_bulk_ws(p + len - 2, end);
            if (p == end || *p++ != ':') return false;
        }
    }
    *cursor = len == 1 ? p : vu_bulk_ws(p, end);
    return true;
}

/* A nontrivial unused string can still be validated without decoding
   the rest of the array. Escaped grouping keys need the full decoder. */
static __attribute__((noinline)) bool vu_bulk_check_str(const uint8_t **cursor, const uint8_t *end) {
    vu_jp j = {.s = *cursor, .p = *cursor, .end = end};
    bool ok = vu_jchk_Str(&j);
    if (ok) *cursor = j.p;
    drop_Str(&j.err);
    return ok;
}

static inline __attribute__((always_inline)) bool vu_bulk_str(const uint8_t **cursor, const uint8_t *end, vu_str *key) {
    const uint8_t *p = *cursor;
    if (p == end || *p++ != '"') return false;
    const uint8_t *start = p;
    p = vu_jplain(p, end);
    if (p == end || *p != '"') return !key && vu_bulk_check_str(cursor, end);
    if (key) *key = (vu_str){(uint8_t *)start, p - start, -1};
    *cursor = p + 1;
    return true;
}

/* ROW and STEP only update private state. On overflow or a parse miss
   discard it all before retrying, so a later parse error still wins. */
#define VU_BULK_READ(TEXT, ROW, STEP) do { \
    vu_str vu_src = (TEXT); \
    if (vu_src.len < 32) break; \
    const uint8_t *vu_json_end = vu_src.data + vu_src.len; \
    const uint8_t *vu_p = vu_bulk_ws(vu_src.data, vu_json_end); \
    if (vu_p == vu_json_end || *vu_p++ != '[') break; \
    int64_t vu_v = 0; \
    for (;;) { \
        vu_p = vu_bulk_ws(vu_p, vu_json_end); \
        if (!(ROW)) break; \
        vu_p = vu_bulk_ws(vu_p, vu_json_end); \
        if (vu_p == vu_json_end) break; \
        STEP; \
        if (*vu_p == ']') { vu_ok = vu_bulk_ws(vu_p + 1, vu_json_end) == vu_json_end; break; } \
        if (*vu_p++ != ',') break; \
    } \
} while (0)

#define VU_BULK_JSON(TEXT, OUT, ROW) ({ \
    bool vu_ok = false; \
    int64_t vu_sum = (OUT); \
    VU_BULK_READ(TEXT, ROW, if (__builtin_add_overflow(vu_sum, vu_v, &vu_sum)) break); \
    if (vu_ok) (OUT) = vu_sum; \
    vu_ok; \
})

/* The map copies each distinct key on insertion, in first-seen order. */
#define VU_BULK_JSON_GROUP(TEXT, OUT, ROW) ({ \
    bool vu_ok = false; \
    vu_str vu_key = {0}; \
    M3_StrInt vu_groups = {0}; \
    VU_BULK_READ(TEXT, ROW, { \
        int64_t *vu_slot = vu_mslot_M3_StrInt(&vu_groups, &vu_key, 0, false); \
        if (__builtin_add_overflow(*vu_slot, vu_v, vu_slot)) break; \
    }); \
    if (vu_ok) (OUT) = vu_groups; else drop_M3_StrInt(&vu_groups); \
    vu_ok; \
})
