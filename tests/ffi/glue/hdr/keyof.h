/* (a helper header of headercmp.c: the key a comparator compares, behind a macro, made with a Vu
   string) */
static int hk_key(const void *a) {
    vu_str x = vu_str_from((const char *)a, 1);
    vu_str_cat_bytes(&x, (const uint8_t *)a, 1);
    int k = (int)x.data[1];
    drop_Str(&x);
    return k;
}
#define HK_KEY(p) hk_key(p)
