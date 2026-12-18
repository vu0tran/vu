// vgolint's few system calls: the working directory, whether a stream is a terminal, a file's
// modification time.
#include <unistd.h>
#include <stdlib.h>
#include <limits.h>
#include <sys/stat.h>

vu_str gl_getcwd(void) {
  char buf[PATH_MAX];
  if (!getcwd(buf, sizeof buf)) return vu_str_from("", 0);
  return vu_str_from(buf, (int64_t)strlen(buf));
}

bool gl_isatty(int64_t fd) {
  return isatty((int)fd) == 1;
}

bool gl_is_dir(const vu_str *path) {
  char *p = vu_cstr(path);
  if (!p) return false;
  struct stat st;
  int r = stat(p, &st);
  free(p);
  return r == 0 && S_ISDIR(st.st_mode);
}

// The running executable's path, links resolved ("" when it can't be found): /proc/self/exe isn't
// there on macOS, which turned the cache off.
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif
vu_str gl_self_exe(void) {
  char buf[PATH_MAX];
#ifdef __APPLE__
  char raw[PATH_MAX];
  uint32_t n = sizeof raw;
  if (_NSGetExecutablePath(raw, &n) != 0) return vu_str_from("", 0);
  if (!realpath(raw, buf)) return vu_str_from("", 0);
#else
  if (!realpath("/proc/self/exe", buf)) return vu_str_from("", 0);
#endif
  return vu_str_from(buf, (int64_t)strlen(buf));
}

// The online CPUs, where /proc/cpuinfo isn't there (macOS).
int64_t gl_ncpu(void) {
  long n = sysconf(_SC_NPROCESSORS_ONLN);
  return n > 0 ? (int64_t)n : 1;
}

// Rename a complete, same-directory temporary file. Never truncate the
// source on a short write or replace a symlink with an ordinary file.
bool gl_replace(const vu_str *path, const vu_str *src) {
  char *p = vu_cstr(path);
  if (!p) return false;
  struct stat st;
  char tmp[PATH_MAX];
  bool ok = false;
  if (lstat(p, &st) == 0 && S_ISREG(st.st_mode) && st.st_nlink == 1 &&
      snprintf(tmp, sizeof tmp, "%s.XXXXXX", p) < (int)sizeof tmp) {
    int fd = mkstemp(tmp);
    if (fd >= 0) {
      ok = write(fd, src->data, (size_t)src->len) == src->len &&
           fchmod(fd, st.st_mode & 0777) == 0;
      if (close(fd) != 0) ok = false;
      if (ok) ok = rename(tmp, p) == 0;
      if (!ok) unlink(tmp);
    }
  }
  free(p);
  return ok;
}

// What lstat says a path is: 0 nothing (or an error), 1 a regular file, 2 a folder, 3 a symbolic
// link, 4 something else.
int64_t gl_lstat_kind(const vu_str *path) {
  char *p = vu_cstr(path);
  if (!p) return 0;
  struct stat st;
  int r = lstat(p, &st);
  free(p);
  if (r != 0) return 0;
  if (S_ISREG(st.st_mode)) return 1;
  if (S_ISDIR(st.st_mode)) return 2;
  if (S_ISLNK(st.st_mode)) return 3;
  return 4;
}

// os.WriteFile on a file that exists: truncated and written in place (through a link), its
// permissions kept.
#include <fcntl.h>
bool gl_write_file(const vu_str *path, const vu_str *src) {
  char *p = vu_cstr(path);
  if (!p) return false;
  int fd = open(p, O_WRONLY | O_TRUNC | O_CREAT, 0644);
  free(p);
  if (fd < 0) return false;
  bool ok = write(fd, src->data, (size_t)src->len) == src->len;
  if (close(fd) != 0) ok = false;
  return ok;
}

// A file's permission bits (stat; -1 when it can't be read).
int64_t gl_file_mode(const vu_str *path) {
  char *p = vu_cstr(path);
  if (!p) return -1;
  struct stat st;
  int r = stat(p, &st);
  free(p);
  if (r != 0) return -1;
  return (int64_t)(st.st_mode & 07777);
}

// os.WriteFile(path, src, mode), or os.Create and a write when mode is -1: "" or Go's error
// ("open PATH: permission denied").
#include <errno.h>
#include <string.h>
#include <ctype.h>
vu_str gl_write_mode(const vu_str *path, const vu_str *src, int64_t mode) {
  char *p = vu_cstr(path);
  if (!p) return vu_str_from("open: invalid argument", 22);
  int fd = open(p, O_WRONLY | O_TRUNC | O_CREAT | O_CLOEXEC, mode < 0 ? 0666 : (mode_t)mode);
  int err = 0;
  const char *op = "open";
  if (fd < 0) err = errno;
  else {
    if (write(fd, src->data, (size_t)src->len) != src->len) { err = errno ? errno : EIO; op = "write"; }
    if (close(fd) != 0 && !err) { err = errno; op = "close"; }
  }
  if (!err) { free(p); return vu_str_from("", 0); }
  char buf[PATH_MAX + 128];
  const char *m = strerror(err);
  int n = snprintf(buf, sizeof buf, "%s %s: %s", op, p, m);
  free(p);
  p = NULL;
  if (n < 0) n = 0;
  if (n >= (int)sizeof buf) n = (int)sizeof buf - 1;
  // Go's messages start in lower case ("permission denied")
  int mi = n - (int)strlen(m);
  if (mi >= 0 && mi < n) buf[mi] = (char)tolower((unsigned char)buf[mi]);
  return vu_str_from(buf, n);
}

// A file's identity for the caches keyed by a program (vgolint itself, the go command): its path
// with links resolved, device, inode, size and modification and change times ("" when it can't be
// stat'ed). A rebuilt or replaced binary gets another.
#include <stdio.h>
vu_str gl_file_id(const vu_str *path) {
  char *p = vu_cstr(path);
  if (!p) return vu_str_from("", 0);
  char real[PATH_MAX];
  struct stat st;
  if (!realpath(p, real) || stat(real, &st) != 0) {
    free(p);
    return vu_str_from("", 0);
  }
  free(p);
  char buf[PATH_MAX + 160];
#ifdef __APPLE__
  long long ms = (long long)st.st_mtimespec.tv_sec, mn = (long long)st.st_mtimespec.tv_nsec;
  long long cs = (long long)st.st_ctimespec.tv_sec, cn = (long long)st.st_ctimespec.tv_nsec;
#else
  long long ms = (long long)st.st_mtim.tv_sec, mn = (long long)st.st_mtim.tv_nsec;
  long long cs = (long long)st.st_ctim.tv_sec, cn = (long long)st.st_ctim.tv_nsec;
#endif
  int n = snprintf(buf, sizeof buf, "%s\n%llu %llu %lld %lld.%09lld %lld.%09lld", real,
                   (unsigned long long)st.st_dev, (unsigned long long)st.st_ino,
                   (long long)st.st_size, ms, mn, cs, cn);
  if (n < 0 || n >= (int)sizeof buf) return vu_str_from("", 0);
  return vu_str_from(buf, (int64_t)n);
}
