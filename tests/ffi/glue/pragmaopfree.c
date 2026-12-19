/* Test glue: frees a string's buffer in a header that marks itself a system header. */
#include <stdint.h>
#include "hdr/pragmaopfree.h"
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    lib_drop(s.data);
    return n;
}
