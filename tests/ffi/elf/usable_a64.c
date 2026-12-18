typedef unsigned long size_t;
size_t malloc_usable_size(void *);
size_t take(void *p) { return malloc_usable_size(p); }
