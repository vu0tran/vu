/* Test glue: a string's buffer added to a StringList that sl_free(sl, 1) frees (macOS). */
#include <stdint.h>
#ifdef __APPLE__
#include <stringlist.h>
#endif
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789\0", 37);
    int64_t n = s.len - 1;
#ifdef __APPLE__
    StringList *sl = sl_init();
    if (!sl || sl_add(sl, (char *)s.data) != 0) return -1;
    sl_free(sl, 1);
#else
    drop_Str(&s);
#endif
    return n;
}
