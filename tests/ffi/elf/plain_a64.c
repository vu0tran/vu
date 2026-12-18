typedef unsigned long size_t;
size_t strlen(const char *);
void *memcpy(void *, const void *, size_t);
int qsort_like(void *, size_t, size_t, int (*)(const void *, const void *));
static int cmp(const void *a, const void *b) { return *(const char *)a - *(const char *)b; }
static size_t helper(const char *s) { return strlen(s); }
size_t take(char *d, const char *s) { size_t n = helper(s); memcpy(d, s, n); return n; }
int (*cp)(const void *, const void *) = cmp;
