// render: the path tracer of examples/render.vu in C, the same algorithm and the same operations in
// the same order (build with -ffp-contract=off, or the C compiler fuses multiplies and adds and the
// image differs in the last bits). Rows run on OpenMP threads.
//   cc -O3 -march=native -ffp-contract=off -fopenmp rd.c -o rd -lm
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define PI 3.141592653589793
#define EPS 0.0001
#define MAX_DEPTH 12
#define LX0 0.35
#define LZ0 -0.65
#define LW 0.3
#define LE 14.0
#define MIRROR 1
#define GLASS 2

typedef struct { double x, y, z; } V;
static inline V v3(double x, double y, double z) { V r = {x, y, z}; return r; }
static inline V add(V a, V b) { return v3(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline V sub(V a, V b) { return v3(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline V scale(V a, double s) { return v3(a.x * s, a.y * s, a.z * s); }
static inline V mul(V a, V b) { return v3(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline double dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V unit(V a) { return scale(a, 1.0 / sqrt(dot(a, a))); }

// a sphere's shape, kept apart from its look: the loops that test every sphere read only this
typedef struct { double cx, cy, cz, r2; } Ball;
typedef struct { double cr, cg, cb; int mat; } Look;

static inline double rnd(uint64_t *s) {
  *s += 0x9E3779B97F4A7C15ull;
  uint64_t z = *s;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  z = z ^ (z >> 31);
  return (double)(z >> 11) * (1.0 / 9007199254740992.0);
}

static uint64_t seed(uint64_t i) {
  uint64_t z = i * 0x9E3779B97F4A7C15ull;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}

static Ball ss[80];
static Look looks[80];
static int nss;

static void scene(void) {
  looks[nss] = (Look){0.95, 0.95, 0.95, MIRROR};
  ss[nss++] = (Ball){0.28, 0.2, -0.62, 0.04};
  looks[nss] = (Look){0.95, 0.95, 0.95, GLASS};
  ss[nss++] = (Ball){0.72, 0.2, -0.36, 0.04};
  for (int i = 0; i < 8; i++)
    for (int j = 0; j < 8; j++) {
      double x = 0.08 + (double)i * 0.12, z = -0.92 + (double)j * 0.12, r = 0.035;
      double ax = x - 0.28, az = z + 0.62, bx = x - 0.72, bz = z + 0.36;
      if (ax * ax + az * az >= 0.0625 && bx * bx + bz * bz >= 0.0625) {
        int c = (i * 8 + j) % 6;
        looks[nss] = (Look){0.2 + 0.12 * (double)c, 0.85 - 0.11 * (double)c, 0.3 + 0.1 * (double)((c * 5) % 6), 0};
        ss[nss++] = (Ball){x, r, z, r * r};
      }
    }
}

static inline int nearest(V o, V d, double tmax, double *tt) {
  int best = -1;
  double tb = tmax;
  for (int k = 0; k < nss; k++) {
    double ox = o.x - ss[k].cx, oy = o.y - ss[k].cy, oz = o.z - ss[k].cz;
    double b = ox * d.x + oy * d.y + oz * d.z;
    double c = ox * ox + oy * oy + oz * oz - ss[k].r2;
    double disc = b * b - c;
    if (disc > 0.0) {
      double sq = sqrt(disc);
      double t = -b - sq;
      if (t <= EPS) t = -b + sq;
      if (t > EPS && t < tb) { tb = t; best = k; }
    }
  }
  *tt = tb;
  return best;
}

static inline int blocked(V o, V d, double dist) {
  for (int k = 0; k < nss; k++) {
    double ox = o.x - ss[k].cx, oy = o.y - ss[k].cy, oz = o.z - ss[k].cz;
    double b = ox * d.x + oy * d.y + oz * d.z;
    double c = ox * ox + oy * oy + oz * oz - ss[k].r2;
    double disc = b * b - c;
    if (disc > 0.0) {
      double sq = sqrt(disc);
      double t0 = -b - sq, t1 = -b + sq;
      if ((t0 > EPS && t0 < dist) || (t1 > EPS && t1 < dist)) return 1;
    }
  }
  return 0;
}

static inline V bounce(V n, uint64_t *s) {
  double a, b;
  for (;;) {
    a = rnd(s) * 2.0 - 1.0;
    b = rnd(s) * 2.0 - 1.0;
    if (a * a + b * b < 1.0) break;
  }
  double h = sqrt(1.0 - a * a - b * b);
  double sign = 1.0;
  if (n.z < 0.0) sign = -1.0;
  double p = -1.0 / (sign + n.z);
  double q = n.x * n.y * p;
  V t1 = v3(1.0 + sign * n.x * n.x * p, sign * q, -sign * n.x);
  V t2 = v3(q, sign + n.y * n.y * p, -n.y);
  return add(add(scale(t1, a), scale(t2, b)), scale(n, h));
}

static V radiance(V o, V d, uint64_t *s) {
  V thr = v3(1, 1, 1), col = v3(0, 0, 0);
  int specular = 1;
  for (int depth = 0; depth < MAX_DEPTH; depth++) {
    double tw = 1.0e30;
    int wall = -1;
    if (d.x > 0.0) { tw = (1.0 - o.x) / d.x; wall = 0; }
    else if (d.x < 0.0) { tw = -o.x / d.x; wall = 1; }
    if (d.y > 0.0) { double t = (1.0 - o.y) / d.y; if (t < tw) { tw = t; wall = 2; } }
    else if (d.y < 0.0) { double t = -o.y / d.y; if (t < tw) { tw = t; wall = 3; } }
    if (d.z < 0.0) { double t = (-1.0 - o.z) / d.z; if (t < tw) { tw = t; wall = 4; } }
    else if (d.z > 0.0) { double t = -o.z / d.z; if (t < tw) { tw = t; wall = 5; } }
    double ts = 0.0;
    int k = nearest(o, d, tw, &ts);
    V n = v3(0, 0, 0), alb = v3(0.75, 0.75, 0.75), p = o;
    int mat = 0;
    if (k >= 0) {
      p = add(o, scale(d, ts));
      n = scale(v3(p.x - ss[k].cx, p.y - ss[k].cy, p.z - ss[k].cz), 1.0 / sqrt(ss[k].r2));
      alb = v3(looks[k].cr, looks[k].cg, looks[k].cb);
      mat = looks[k].mat;
    } else {
      if (wall == 5) break;
      p = add(o, scale(d, tw));
      if (wall == 0) { n = v3(-1, 0, 0); alb = v3(0.25, 0.75, 0.25); }
      else if (wall == 1) { n = v3(1, 0, 0); alb = v3(0.75, 0.25, 0.25); }
      else if (wall == 2) {
        n = v3(0, -1, 0);
        if (p.x > LX0 && p.x < LX0 + LW && p.z > LZ0 && p.z < LZ0 + LW) {
          if (specular) col = add(col, scale(thr, LE));
          break;
        }
      } else if (wall == 3) n = v3(0, 1, 0);
      else n = v3(0, 0, 1);
    }
    if (mat == 0) {
      if (dot(n, d) > 0.0) n = scale(n, -1.0);
      V l = v3(LX0 + rnd(s) * LW, 1.0, 0.0);
      l.z = LZ0 + rnd(s) * LW;
      V w = sub(l, p);
      double dist2 = dot(w, w), dist = sqrt(dist2);
      V wn = scale(w, 1.0 / dist);
      double cs = dot(n, wn), cl = wn.y;
      if (cs > 0.0 && cl > 0.0 && !blocked(p, wn, dist)) {
        double g = LE * cs * cl * (LW * LW) / (PI * dist2);
        col = add(col, scale(mul(thr, alb), g));
      }
      thr = mul(thr, alb);
      d = bounce(n, s);
      specular = 0;
    } else if (mat == MIRROR) {
      d = sub(d, scale(n, 2.0 * dot(n, d)));
      thr = mul(thr, alb);
      specular = 1;
    } else {
      int into = dot(n, d) < 0.0;
      V nl = n;
      double eta = 1.0 / 1.5;
      if (!into) { nl = scale(n, -1.0); eta = 1.5; }
      double ddn = dot(d, nl);
      double cos2t = 1.0 - eta * eta * (1.0 - ddn * ddn);
      V refl = sub(d, scale(nl, 2.0 * ddn));
      if (cos2t < 0.0) d = refl;
      else {
        V tdir = unit(sub(scale(d, eta), scale(nl, ddn * eta + sqrt(cos2t))));
        double c = 1.0 + ddn;
        if (!into) c = 1.0 - dot(tdir, n);
        double r0 = 0.04;
        double re = r0 + (1.0 - r0) * c * c * c * c * c;
        double pr = 0.25 + 0.5 * re;
        if (rnd(s) < pr) { d = refl; thr = scale(thr, re / pr); }
        else { d = tdir; thr = scale(thr, (1.0 - re) / (1.0 - pr)); }
      }
      thr = mul(thr, alb);
      specular = 1;
    }
    o = p;
    if (depth >= 3) {
      double q = fmin(fmax(thr.x, fmax(thr.y, thr.z)), 0.95);
      if (rnd(s) >= q) break;
      thr = scale(thr, 1.0 / q);
    }
  }
  return col;
}

static inline unsigned char tone(double v) {
  double c = fmin(fmax(v, 0.0), 1.0);
  return (unsigned char)(int64_t)(sqrt(c) * 255.0 + 0.5);
}

int main(int argc, char **argv) {
  int size = argc > 1 ? atoi(argv[1]) : 256, spp = argc > 2 ? atoi(argv[2]) : 16;
  scene();
  V eye = v3(0.5, 0.5, 1.6);
  double fov = 0.66;
  unsigned char *img = malloc((size_t)size * size * 3);
#pragma omp parallel for schedule(dynamic, 1)
  for (int y = 0; y < size; y++)
    for (int x = 0; x < size; x++) {
      uint64_t s = seed((uint64_t)y * size + x + 1);
      V acc = v3(0, 0, 0);
      for (int i = 0; i < spp; i++) {
        double u = ((double)x + rnd(&s)) / (double)size - 0.5;
        double v = 0.5 - ((double)y + rnd(&s)) / (double)size;
        V d = unit(v3(u * fov, v * fov, -1.0));
        double t = -eye.z / d.z;
        V o = add(eye, scale(d, t));
        if (o.x > 0.0 && o.x < 1.0 && o.y > 0.0 && o.y < 1.0) acc = add(acc, radiance(o, d, &s));
      }
      double inv = 1.0 / (double)spp;
      unsigned char *px = img + ((size_t)y * size + x) * 3;
      px[0] = tone(acc.x * inv);
      px[1] = tone(acc.y * inv);
      px[2] = tone(acc.z * inv);
    }
  printf("P6\n%d %d\n255\n", size, size);
  fwrite(img, 1, (size_t)size * size * 3, stdout);
  return 0;
}
