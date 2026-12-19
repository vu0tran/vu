typedef unsigned long size_t;
typedef long ssize_t;
typedef struct FILE FILE;
ssize_t getline(char **, size_t *, FILE *);
ssize_t take(char **line, size_t *n, FILE *f) { return getline(line, n, f); }
