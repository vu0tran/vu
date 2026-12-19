/* Nothing freed here; the runtime's macros are changed for the C after the glue (#undef realloc) */
#include <stdint.h>
#include <stdlib.h>
#undef realloc
/* 7 where the runtime's buffers aren't carved, 8 where they are (VU_CARVE) */
static int64_t mr_seven(void) {
#ifndef VU_CARVE
    return 7;
#else
    return 8;
#endif
}
