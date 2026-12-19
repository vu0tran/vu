/* Test header: says it is a system header, and starts a thread through pthread_create as a value. */
#pragma GCC system_header
typedef int (*pc_t)(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
static int64_t run_thread(void) {
    pc_t pc = (pthread_create);
    pthread_t t;
    int64_t out = 0;
    if (pc(&t, NULL, worker, &out) != 0) return -1;
    pthread_join(t, NULL);
    return out;
}
