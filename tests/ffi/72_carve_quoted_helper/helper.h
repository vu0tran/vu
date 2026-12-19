/* a project-wide helper header, found through the include path */
#undef free
static void release_buf(void *p) { free(p); }
