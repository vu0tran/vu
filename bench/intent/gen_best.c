// gen in C: the rows the C versions start from, printing only the last (the cost to subtract).
#include "best.h"

int main(int argc, char **argv) {
  size_t n = argc > 1 ? strtoull(argv[1], 0, 10) : 10000000;
  int mode = argc > 2 ? atoi(argv[2]) : 0;
  Row *rows = gen(n, mode);
  printf("%zu rows, last %lld %lld\n", n, (long long)rows[n - 1].key, (long long)rows[n - 1].val);
}
