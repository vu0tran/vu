/* built with: clang --target=aarch64-linux-gnu -O0 -ffunction-sections -c */
typedef unsigned long size_t;
typedef struct FILE FILE;
extern FILE *stderr;
void *malloc(size_t); void free(void *); void *realloc(void *, size_t); void abort(void); void exit(int);
size_t strlen(const char *); void *memcpy(void *, const void *, size_t); int strcmp(const char *, const char *);
int fprintf(FILE *, const char *, ...);
/* ---- the runtime's part of the TU (before the glue) ---- */
static const char *const vu_kind_names[3] = { "int", "str", "list" };
const char *vu_kind_name(int k) { return vu_kind_names[k]; }
/* ---- the glue ---- */
typedef void (*release_fn)(void *);
static void no_release(void *p) { (void)p; }
struct slot { void *p; unsigned kind; };
/* release each slot's buffer as its kind says: owned buffers with free, borrowed ones left alone */
void glue_clear(struct slot *s, int n) {
  const release_fn rel[4] = { free, no_release, free, no_release };
  for (int i = 0; i < n; i++) rel[s[i].kind & 3](s[i].p);
}
