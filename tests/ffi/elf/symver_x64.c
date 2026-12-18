extern void rel(void *);
__asm__(".symver rel, free@GLIBC_2.2.5");
void take(void *p) { rel(p); }
static int helper(void) { return 1; }
int (*hp)(void) = helper;
