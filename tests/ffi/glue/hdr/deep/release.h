/* (two folders down from deepfree.c: the C library's free, kept as a pointer) */
static void (*const dr_release)(void *) = &free;
