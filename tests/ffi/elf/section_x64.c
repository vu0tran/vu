typedef unsigned long size_t;
size_t strlen(const char *);
__attribute__((section("vucode"))) size_t take(const char *s) { return strlen(s); }
