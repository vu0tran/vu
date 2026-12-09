/* Test glue: libc's qsort calls a comparator that makes and drops Vu strings (the runtime's pools).
   Code not built with -ffixed-x28 calls it, so a program with this glue isn't built with VU_FTL_X28. */
static int sortcb_cmp(const void *a, const void *b) {
    vu_str x = vu_str_from((const uint8_t *)a, 1), y = vu_str_from((const uint8_t *)b, 1);
    int c = (int)x.data[0] - (int)y.data[0];
    drop_Str(&x);
    drop_Str(&y);
    return c;
}
static vu_str sorted_bytes(const vu_str *s) {
    vu_str r = vu_str_from(s->data, s->len);
    if (r.len > 1) qsort(r.data, (size_t)r.len, 1, sortcb_cmp);
    return r;
}
