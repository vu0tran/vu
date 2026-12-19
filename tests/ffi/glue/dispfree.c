/* Test glue: a string's buffer handed to dispatch data with DISPATCH_DATA_DESTRUCTOR_FREE, which frees
   it when the data is released (macOS). */
#include <stdint.h>
#ifdef __APPLE__
#include <dispatch/dispatch.h>
#endif
static int64_t take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
#ifdef __APPLE__
    dispatch_data_t d = dispatch_data_create(s.data, (size_t)s.len, NULL, DISPATCH_DATA_DESTRUCTOR_FREE);
    n = (int64_t)dispatch_data_get_size(d);
    dispatch_release(d);
#else
    drop_Str(&s);
#endif
    return n;
}
