/* Test glue: frees a string's buffer itself only when compiled with a --pgo build's profile. */
#include <stdint.h>
#include <stdlib.h>
static int64_t pg_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
#ifdef __LLVM_INSTR_PROFILE_USE
    void (*rel)(void *) = free;
    rel(s.data);
#else
    drop_Str(&s);
#endif
    return n;
}
