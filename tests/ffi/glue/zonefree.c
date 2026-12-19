/* Test glue: a buffer handed back to the allocator through its zone (macOS's malloc_zone_free, plain
   free elsewhere). A carved buffer handed to a zone function isn't the zone's, so a program with this
   glue doesn't carve (carve_ok, checked by run_ffi.py). */
#include <stdlib.h>
#include <string.h>
#if defined(__APPLE__)
#include <malloc/malloc.h>
#endif
static vu_str zf_copy(const vu_str *s) {
    char *p = malloc((size_t)s->len + 1);
    if (!p) return vu_str_from("", 0);
    memcpy(p, s->data, (size_t)s->len);
    vu_str r = vu_str_from(p, s->len);
#if defined(__APPLE__)
    malloc_zone_free(malloc_zone_from_ptr(p), p);
#else
    free(p);
#endif
    return r;
}
