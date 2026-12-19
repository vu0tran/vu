/* Test glue: glue registering an exit function that makes Vu strings with __cxa_atexit */
#include <stdlib.h>
#include <unistd.h>
static int64_t mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
extern int __cxa_atexit(void (*)(void *), void *, void *);
extern void *__dso_handle;
static void bye(void *unused) {
    (void)unused;
    vu_str s = vu_str_from("exit handler made a Vu string\n", 30);
    for (int i = 0; i < 50; i++) vu_str_cat_bytes(&s, (const uint8_t *)"abcdefgh", 8);
    ssize_t w = write(1, s.data, 30); (void)w;
    drop_Str(&s);
}
static int64_t reg(void) { return __cxa_atexit(bye, NULL, __dso_handle); }
