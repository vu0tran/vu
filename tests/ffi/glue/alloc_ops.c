/* Glue that names free other than in a call (a struct member, a function pointer), so the program's
   buffers aren't carved: the runtime's macros for free and realloc would break the first, and the
   C library's free would get a carved buffer through the second. */
typedef struct { void *(*alloc)(size_t); void (*free)(void *); } alloc_ops;
static alloc_ops ops_std = { malloc, free };
static int64_t ops_round(int64_t n) {
    int64_t t = 0;
    for (int64_t i = 0; i < n; i++) {
        char *p = (char *)ops_std.alloc((size_t)(i % 7) + 1);
        p[0] = (char)i;
        t += p[0] == (char)i;
        ops_std.free(p);
    }
    return t;
}
