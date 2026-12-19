/* Test glue: it includes helper.h only if one is found; none is next to it, but the test's folder has one, found through the build's -iquote . */
#include <stdlib.h>
#if __has_include("helper.h")
#include "helper.h"
#endif
static int64_t carving(void) {
#ifdef VU_NO_CARVE
    return 0;
#else
    return 1;
#endif
}
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    release_buf(s.data);
    return n;
}
