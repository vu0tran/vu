// GNU libc reference with a specialized two-byte counter.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 4 || !*argv[2]) return 2;
    int fd = open(argv[1], O_RDONLY);
    struct stat st;
    if (fd < 0 || fstat(fd, &st)) return 1;
    size_t n = st.st_size, m = strlen(argv[2]);
    char *buf = malloc(n + 1), *sep = argv[2];
    if (!buf) return 1;
    for (size_t i = 0; i < n;) {
        ssize_t got = read(fd, buf+i, n-i);
        if (got <= 0) return 1;
        i += got;
    }
    close(fd);
    if (!strcmp(argv[3], "rfind")) {
        size_t starts = m <= n ? n-m+1 : 0;
        char *hit;
        while ((hit = memrchr(buf, sep[0], starts))) {
            if (memcmp(hit, sep, m) == 0) break;
            starts = hit-buf;
        }
        printf("%td\n", hit ? hit-buf : -1);
    } else {
        size_t count = 0;
        if (!strcmp(argv[3], "count") && m == 2 && sep[0] != sep[1]) {
            for (size_t i = 1; i < n; ++i)
                count += (buf[i-1] == sep[0]) & (buf[i] == sep[1]);
        } else {
            char *p = buf, *hit;
            while ((hit = memmem(p, n-(p-buf), sep, m))) {
                ++count;
                p = hit+m;
            }
        }
        printf("%zu\n", !strcmp(argv[3], "count") ? count : n-count*m);
    }
    free(buf);
}
