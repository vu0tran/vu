/* Test glue: a Vu string's buffer freed through a pointer to the C library's free taken in a header two
   includes down: the program doesn't carve its buffers. */
#include <stdlib.h>
#include "hdr/rel.h"
static int64_t df_carving(void) {
#ifdef VU_NO_CARVE
    return 0;
#else
    return 1;
#endif
}
static int64_t df_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    dr_release(s.data);
    return n;
}
