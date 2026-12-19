/* Test glue: a function made a constructor by #pragma clang attribute, which makes a string before
   main runs. */
#include <stdint.h>
static int64_t mode(void) {
#if defined(VU_FTL_X28)
    return 1;
#else
    return 0;
#endif
}
static int64_t ac_len;
#ifdef __clang__
#pragma clang attribute push (__attribute__((__constructor__)), apply_to = function)
#endif
static void ac_early(void) {
    vu_str s = vu_str_from("made before main ran", 20);
    ac_len = s.len;
    drop_Str(&s);
}
#ifdef __clang__
#pragma clang attribute pop
#endif
static int64_t early_len(void) {
#ifndef __clang__
    ac_early();
#endif
    return ac_len;
}
