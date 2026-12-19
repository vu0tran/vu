/* Test glue that keeps the runtime's carved buffers (carve_ok in c5_build.vu): it includes the
   allocator's header (declaring free and realloc again, which the runtime then includes first), calls
   free right after an #endif, and includes an optional header only when it's there. */
#include <stdlib.h>
#include <string.h>
#if defined(__APPLE__)
#include <malloc/malloc.h>
#elif defined(__GLIBC__)
#include <malloc.h>
#endif
#if __has_include("no_such_optional_header.h")
#include "no_such_optional_header.h"
#endif
/* 1 when the runtime carves its buffers in this build (release builds; not the sanitizers') */
static int64_t carve_mode(void) {
#ifdef VU_CARVE
    return 1;
#else
    return 0;
#endif
}
/* s doubled through a buffer of the glue's own, the Str's buffer grown with realloc */
static vu_str twice(const vu_str *s) {
    char *p = malloc((size_t)s->len + 1);
    if (!p) return vu_str_from("", 0);
    memcpy(p, s->data, (size_t)s->len);
#if defined(__APPLE__) || defined(__GLIBC__)
    p[s->len] = 0;
#endif
    free(p);
    vu_str r = vu_str_from(s->data, s->len);
    vu_str_cat_bytes(&r, s->data, s->len);
    return r;
}
