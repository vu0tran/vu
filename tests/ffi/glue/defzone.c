/* A string's buffer handed back to the allocator through the default zone's own table of functions
   (malloc_default_zone(), the zone struct's seventh slot), not a malloc_zone_ call. */
#include <stdint.h>
extern void *malloc_default_zone(void);
typedef void (*dz_rel_fn)(void *, void *);
static int64_t take(void) {
    int64_t n = 0;
    for (int i = 0; i < 1000; i++) {
        vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
        n += s.len;
        void **z = (void **)malloc_default_zone();
        dz_rel_fn rel = (dz_rel_fn)z[6];
        rel(z, s.data);
    }
    return n;
}
