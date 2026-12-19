/* Test glue: a string's buffer given to hsearch as a key; hdestroy frees the keys on macOS (the
   BSD hash table's), not with glibc. */
#include <stdint.h>
#include <search.h>
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789\0", 37);
    int64_t n = s.len - 1;
    if (!hcreate(8)) return -1;
    ENTRY e = { (char *)s.data, 0 };
    if (!hsearch(e, ENTER)) return -2;
    hdestroy();
#ifndef __APPLE__
    drop_Str(&s);
#endif
    return n;
}
