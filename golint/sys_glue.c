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
