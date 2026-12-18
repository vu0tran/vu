/* Test glue: frees a string's buffer itself only when the allocator's header was included before it. */
#include <stdint.h>
#include <stdlib.h>
#ifdef _MALLOC_MALLOC_H_
static void (*mf_rel)(void *) = free;
#define MF_RELEASE(s) mf_rel((s).data)
#else
#define MF_RELEASE(s) drop_Str(&(s))
#endif
#if __has_include(<malloc/malloc.h>)
#include <malloc/malloc.h>
#endif
static int64_t mf_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    MF_RELEASE(s);
    return n;
}
