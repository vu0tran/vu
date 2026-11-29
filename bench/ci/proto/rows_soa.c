// rows.vu by hand, AoS (as Vu lays it out now: 24 bytes) vs SoA (a column per field)
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
typedef struct { int64_t id; double score; int32_t hits; bool live; uint8_t kind; bool seen; } R;
int main(int c, char **v) {
    int64_t n = 2000000, passes = 20; int soa = c > 1;
    uint64_t x = 1; int64_t total = 0;
    if (!soa) {
        R *r = malloc(n * sizeof(R));
        for (int64_t i = 0; i < n; i++) { x = x * 6364136223846793005ULL + 1442695040888963407ULL; r[i] = (R){i, (double)((x >> 30) % 1000), 0, (x >> 63) == 0, (uint8_t)((x >> 20) & 7), false}; }
        for (int64_t p = 0; p < passes; p++) for (int64_t i = 0; i < n; i++) if (r[i].live && r[i].kind == p % 8) { r[i].hits++; r[i].seen = true; r[i].score *= 0.5; }
        for (int64_t i = 0; i < n; i++) if (r[i].seen) total += r[i].hits + (int64_t)r[i].score + r[i].id % 3;
    } else {
        int64_t *id = malloc(n * 8); double *score = malloc(n * 8); int32_t *hits = malloc(n * 4); bool *live = malloc(n), *seen = malloc(n); uint8_t *kind = malloc(n);
        for (int64_t i = 0; i < n; i++) { x = x * 6364136223846793005ULL + 1442695040888963407ULL; id[i] = i; score[i] = (double)((x >> 30) % 1000); hits[i] = 0; live[i] = (x >> 63) == 0; kind[i] = (x >> 20) & 7; seen[i] = false; }
        for (int64_t p = 0; p < passes; p++) for (int64_t i = 0; i < n; i++) if (live[i] && kind[i] == p % 8) { hits[i]++; seen[i] = true; score[i] *= 0.5; }
        for (int64_t i = 0; i < n; i++) if (seen[i]) total += hits[i] + (int64_t)score[i] + id[i] % 3;
    }
    printf("%lld\n", (long long)total);
}
