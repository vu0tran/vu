/* Test header: says it is a system header, and frees through a pointer set to free. */
_Pragma("GCC system_header")
#include <stdlib.h>
typedef struct { void (*release)(void *); } lib_alloc;
static lib_alloc lib_default = { free };
static void lib_drop(void *p) { lib_default.release(p); }
