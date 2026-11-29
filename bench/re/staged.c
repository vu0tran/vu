// Hand-written stand-ins for what a compiler could emit for two literal patterns (finditer: count and
// total matched length, Python's leftmost-first, non-overlapping semantics, ASCII \w).
//   1: \w+@\w+\.com   prefilter memchr('@'), then scan back over \w (not past the last match's end),
//                     forward over \w+, then the literal ".com". \w excludes '@' and '.', so every
//                     start in the run before '@' reaches the same '@': the leftmost one wins or none does.
//   2: ERROR [a-z]+   prefilter memmem("ERROR "), then a direct-coded loop over [a-z].
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static inline int w(unsigned char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_';
}

int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "rb");
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  char *s = malloc(n + 1);
  fread(s, 1, n, f);
  fclose(f);
  int which = atoi(argv[2]);
  long count = 0, tot = 0;
  if (which == 1) {
    long last = 0, i = 0;
    while (i < n) {
      char *at = memchr(s + i, '@', n - i);
      if (!at) break;
      long a = at - s, st = a;
      while (st > last && w((unsigned char)s[st - 1])) st--;
      long j = a + 1;
      if (st < a) {
        while (j < n && w((unsigned char)s[j])) j++;
        if (j > a + 1 && j + 4 <= n && memcmp(s + j, ".com", 4) == 0) {
          count++;
          tot += j + 4 - st;
          last = j + 4;
          i = last;
          continue;
        }
      }
      i = a + 1;
    }
  } else if (which == 2) {
    long i = 0;
    while (i < n) {
      char *p = memmem(s + i, n - i, "ERROR ", 6);
      if (!p) break;
      long j = (p - s) + 6, k = j;
      while (k < n && s[k] >= 'a' && s[k] <= 'z') k++;
      if (k > j) {
        count++;
        tot += k - (p - s);
        i = k;
      } else {
        i = (p - s) + 1;
      }
    }
  } else if (which == 3) {
    // [0-9]+ ms: required inner literal " ms", scan back over digits (not past the last match).
    long last = 0, i = 0;
    while (i < n) {
      char *p = memmem(s + i, n - i, " ms", 3);
      if (!p) break;
      long a = p - s, st = a;
      while (st > last && s[st - 1] >= '0' && s[st - 1] <= '9') st--;
      if (st < a) {
        count++;
        tot += a + 3 - st;
        last = a + 3;
        i = last;
      } else {
        i = a + 1;
      }
    }
  }
  printf("%ld %ld\n", count, tot);
  return 0;
}
