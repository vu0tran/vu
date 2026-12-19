/* A string's buffer handed back to the allocator through the default zone's own table of functions
   (malloc_default_zone(), the zone struct's seventh slot), not a malloc_zone_ call. */
#include <stdint.h>
#if defined(__APPLE__)
extern void *malloc_default_zone(void);
#else
#include <stdlib.h>
/* (elsewhere: free reached through a pointer, which carving turns off for as well) */
static void (*volatile dz_free)(void *) = free;
#endif
typedef void (*dz_rel_fn)(void *, void *);
static int64_t take(void) {
    int64_t n = 0;
    for (int i = 0; i < 1000; i++) {
        vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
        n += s.len;
#if defined(__APPLE__)
        void **z = (void **)malloc_default_zone();
        dz_rel_fn rel = (dz_rel_fn)z[6];
        rel(z, s.data);
#else
        dz_free(s.data);
#endif
    }
    return n;
}
