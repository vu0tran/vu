/* built with: clang --target=x86_64-linux-gnu -O2 -ffunction-sections -c */
typedef unsigned long size_t;
typedef struct FILE FILE;
extern FILE *stderr;
void *malloc(size_t); void free(void *); void *realloc(void *, size_t); void abort(void); void exit(int);
size_t strlen(const char *); void *memcpy(void *, const void *, size_t); int strcmp(const char *, const char *);
int fprintf(FILE *, const char *, ...);
/* a default allocator the embedding application may override */
__attribute__((weak)) void *xrealloc(void *p, size_t n) { return p; }
__attribute__((weak)) void free(void *p) { (void)p; }
int glue_ok(int x) { return x + 1; }
