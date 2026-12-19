/* built with: clang --target=aarch64-linux-gnu -O2 -ffunction-sections -c */
typedef unsigned long size_t;
typedef struct FILE FILE;
extern FILE *stderr;
void *malloc(size_t); void free(void *); void *realloc(void *, size_t); void abort(void); void exit(int);
size_t strlen(const char *); void *memcpy(void *, const void *, size_t); int strcmp(const char *, const char *);
int fprintf(FILE *, const char *, ...);
char *glue_join(const char *a, const char *b) {
  size_t n = strlen(a), m = strlen(b);
  char *p = malloc(n + m + 1);
  if (!p) { fprintf(stderr, "glue_join: out of memory (%lu bytes)\n", (unsigned long)(n + m + 1)); abort(); }
  memcpy(p, a, n); memcpy(p + n, b, m + 1);
  return p;
}
