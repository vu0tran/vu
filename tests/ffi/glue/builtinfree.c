/* Test glue: glue freeing a Vu string's buffer with __builtin_free, which the runtime's free macro doesn't see */
#include <stdlib.h>
#include <string.h>
static int64_t carving(void) {
#ifdef VU_NO_CARVE
    return 0;
#else
    return 1;
#endif
}
/* a Vu string built, then its buffer released with the C library's free */
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    __builtin_free(s.data);
    return n;
}
