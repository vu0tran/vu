/* Reading floats from text. Three steps, each exact:
   1. Clinger: the digits form m < 2^53 and the power of ten is at most 22, so m and 10^e are exact
      doubles and one multiply or divide is correctly rounded.
   2. Eisel-Lemire (vu_eisel_lemire, in pow10.c with its table): up to 19 significant digits,
      using 128-bit powers of ten. It either produces the correctly rounded result or reports
      that it can't decide.
   3. Otherwise, strtod.
   All three give the same double strtod would. */
static bool vu_float_fast(const uint8_t *d, int64_t n, double *out) {
    static const double p10[] = {1e0, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10, 1e11,
                                 1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20, 1e21, 1e22};
    int64_t i = 0;
    bool neg = false;
    if (i < n && (d[i] == '-' || d[i] == '+')) { neg = d[i] == '-'; i++; }
    uint64_t m = 0;
    int digits = 0, ndig = 0;
    int64_t scale = 0;
    for (; i < n && d[i] >= '0' && d[i] <= '9'; i++, ndig++) {
        if (m || d[i] != '0') { if (++digits > 19) return false; m = m * 10 + (uint64_t)(d[i] - '0'); }
    }
    if (i < n && d[i] == '.') {
        for (i++; i < n && d[i] >= '0' && d[i] <= '9'; i++, ndig++) {
            if (m || d[i] != '0') { if (++digits > 19) return false; m = m * 10 + (uint64_t)(d[i] - '0'); }
            scale--;
        }
    }
    if (ndig == 0) return false;
    if (i < n && (d[i] == 'e' || d[i] == 'E')) {
        i++;
        bool eneg = false;
        if (i < n && (d[i] == '-' || d[i] == '+')) { eneg = d[i] == '-'; i++; }
        if (i >= n) return false;
        int64_t e = 0;
        for (; i < n && d[i] >= '0' && d[i] <= '9'; i++) { if (e > 100000) return false; e = e * 10 + (d[i] - '0'); }
        scale += eneg ? -e : e;
    }
    if (i != n) return false;
    if (m <= (1ULL << 53) && scale >= -22 && scale <= 22) {
        double v = (double)m;
        v = scale < 0 ? v / p10[-scale] : v * p10[scale];
        *out = neg ? -v : v;
        return true;
    }
    return vu_eisel_lemire(m, scale, neg, out);
}
static bool vu_parse_float(const vu_str *s, double *out, vu_str *err) {
    if (s->len > 0 && vu_float_fast(s->data, s->len, out)) return true;
    char buf[400];
    if (s->len <= 0 || s->len >= (int64_t)sizeof buf) { *err = vu_errf("not a number (%lld bytes)", (long long)s->len); return false; }
    bool digit = false;
    for (int64_t i = 0; i < s->len; i++) {
        uint8_t c = s->data[i];
        if (c >= '0' && c <= '9') digit = true;
        else if (c != '+' && c != '-' && c != '.' && c != 'e' && c != 'E') { digit = false; break; }
    }
    memcpy(buf, s->data, (size_t)s->len);
    buf[s->len] = 0;
    char *end;
    double v = digit ? strtod(buf, &end) : 0;
    if (!digit || *end) { *err = vu_errf("not a number: '%.100s'", buf); return false; }
    *out = v;
    return true;
}
static bool vu_parse_float_at(const vu_str *s, int64_t a, int64_t b, double *out, vu_str *err, int line) {
    vu_slice_check(s, a, b, line);
    vu_str view = {s->data ? s->data + a : NULL, b - a, 0};
    return vu_parse_float(&view, out, err);
}
