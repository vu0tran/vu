/* built with: clang --target=x86_64-linux-gnu -O2 -ffunction-sections -c */
typedef unsigned long size_t;
typedef struct FILE FILE;
extern FILE *stderr;
void *malloc(size_t); void free(void *); void *realloc(void *, size_t); void abort(void); void exit(int);
size_t strlen(const char *); void *memcpy(void *, const void *, size_t); int strcmp(const char *, const char *);
int fprintf(FILE *, const char *, ...);
/* ---- the runtime's part of the TU (before the glue) ---- */
typedef void (*vu_drop_fn)(void *);
static void vu_drop_a(void *p) { (void)p; }
static void vu_drop_b(void *p) { (void)p; }
static const vu_drop_fn vu_drops[2] = { vu_drop_a, vu_drop_b };
void vu_drop(int k, void *p) { vu_drops[k & 1](p); }
/* ---- the glue ---- */
typedef void (*release_fn)(void *);
static void keep(void *p) { (void)p; }
release_fn glue_releaser(int kind) {
  switch (kind) {
  case 0: return free;
  case 1: return keep;
  case 2: return keep;
  case 3: return free;
  default: return 0;
  }
}
