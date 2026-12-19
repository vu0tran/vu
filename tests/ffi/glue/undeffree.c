/* Test glue: glue that #undefs free (the directive split over two lines) and then frees a Vu string's buffer */
#include <stdlib.h>
static int64_t carving(void) {
#ifdef VU_NO_CARVE
    return 0;
#else
    return 1;
#endif
}
#undef \
free
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    free(s.data);
    return n;
}
