/* A Vu string's buffer handed to one of the runtime's own helpers (vu_cold_unbox), which gives it to
   the C library's free: the runtime's code before its free macro. */
#include <stdint.h>
static int64_t cf_take(void) {
    int64_t n = 0;
    for (int i = 0; i < 1000; i++) {
        vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
        n += s.len;
        vu_cold_unbox((char *)s.data);
    }
    return n;
}
