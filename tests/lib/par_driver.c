#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include <unistd.h>
#include <sys/wait.h>
#include "par.h"
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static int fails = 0;
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "wrong at %d: %s\n", __LINE__, #c); fails++; } } while (0)
static int64_t ref_fold, ref_words, ref_first, ref_total;
static void once(int verbose) {
    char *err = NULL;
    double t = now();
    int64_t a = fold(300000, -1, &err); CHECK(err == NULL && a == ref_fold);
    double t1 = now();
    if (verbose) printf("fold %.4f s\n", t1 - t);
    a = fold(300000, 250000, &err); CHECK(err && strstr(err, "index 5 out of bounds")); free(err); err = NULL;
    a = words(200000, -1, &err); CHECK(err == NULL && a == ref_words);
    a = words(200000, 150000, &err); CHECK(err && strstr(err, "index 5")); free(err); err = NULL;
    a = first(300000, -1, ref_first >= 0 ? 0 : 0, &err); (void)a; CHECK(err == NULL);
    a = total(300000, -1, &err); CHECK(err == NULL && a == ref_total);
    a = total(300000, 299999, &err); CHECK(err && strstr(err, "index 5")); free(err); err = NULL;
    a = fold(300000, -1, &err); CHECK(err == NULL && a == ref_fold);
}
static void *thr(void *p) { (void)p; for (int k = 0; k < 3; k++) once(0); return NULL; }
int main(int argc, char **argv) {
    char *err = NULL;
    ref_fold = atoll(argv[1]); ref_words = atoll(argv[2]); ref_total = atoll(argv[3]);
    ref_first = 0;
    once(1);
    double t = now();
    int64_t a = fold(300000, -1, &err);
    printf("fold after panics %.4f s %s\n", now() - t, a == ref_fold ? "ok" : "WRONG");
    pthread_t ts[8];
    for (int i = 0; i < 8; i++) pthread_create(&ts[i], NULL, thr, NULL);
    for (int i = 0; i < 8; i++) pthread_join(ts[i], NULL);
    pid_t pid = fork();
    if (pid == 0) {
        int64_t b = fold(300000, -1, &err);
        int64_t c = fold(300000, 250000, &err);
        _exit(b == ref_fold && err && c == 0 ? 0 : 3);
    }
    int st; waitpid(pid, &st, 0);
    CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0);
    printf("%s (%d wrong)\n", fails ? "FAILED" : "checks passed", fails);
    return fails != 0;
}
