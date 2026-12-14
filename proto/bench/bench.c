// The same benchmark with a protobuf encoder and decoder written by hand in C for this one message:
// sizes computed first (as protoc's code does), strings and lists malloc'd and freed on decode.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char *p; size_t n; } Str;
typedef struct { Str name, email; int32_t id; } Author;
typedef struct { int64_t id; Str name; Str *tags; size_t ntags; double price; int active; int32_t qty; } Item;
typedef struct { Str title; int64_t created; Author *author; Item *items; size_t nitems; int32_t *counts; size_t ncounts; } Order;

static size_t vsize(uint64_t v) { size_t n = 1; while (v >= 128) { v >>= 7; n++; } return n; }
static uint8_t *pv(uint8_t *p, uint64_t v) { while (v >= 128) { *p++ = (uint8_t)(v | 128); v >>= 7; } *p++ = (uint8_t)v; return p; }
static uint8_t *ps(uint8_t *p, int tag, Str s) { *p++ = (uint8_t)tag; p = pv(p, s.n); memcpy(p, s.p, s.n); return p + s.n; }
static size_t ssize(Str s) { return 1 + vsize(s.n) + s.n; }

static size_t author_size(const Author *a) {
  size_t n = 0;
  if (a->name.n) n += ssize(a->name);
  if (a->email.n) n += ssize(a->email);
  if (a->id) n += 1 + vsize((uint64_t)(int64_t)a->id);
  return n;
}
static size_t item_size(const Item *it) {
  size_t n = 0;
  if (it->id) n += 1 + vsize((uint64_t)it->id);
  if (it->name.n) n += ssize(it->name);
  for (size_t i = 0; i < it->ntags; i++) n += ssize(it->tags[i]);
  if (it->price != 0) n += 9;
  if (it->active) n += 2;
  if (it->qty) n += 1 + vsize((uint64_t)(int64_t)it->qty);
  return n;
}
static size_t counts_size(const Order *o) {
  size_t n = 0;
  for (size_t i = 0; i < o->ncounts; i++) n += vsize((uint64_t)(int64_t)o->counts[i]);
  return n;
}
static size_t order_size(const Order *o) {
  size_t n = 0;
  if (o->title.n) n += ssize(o->title);
  if (o->created) n += 1 + vsize((uint64_t)o->created);
  if (o->author) { size_t a = author_size(o->author); n += 1 + vsize(a) + a; }
  for (size_t i = 0; i < o->nitems; i++) { size_t a = item_size(&o->items[i]); n += 1 + vsize(a) + a; }
  if (o->ncounts) { size_t c = counts_size(o); n += 1 + vsize(c) + c; }
  return n;
}
static uint8_t *encode(const Order *o, size_t *len) {
  size_t n = order_size(o);
  uint8_t *buf = malloc(n), *p = buf;
  if (o->title.n) p = ps(p, 0x0a, o->title);
  if (o->created) { *p++ = 0x10; p = pv(p, (uint64_t)o->created); }
  if (o->author) {
    const Author *a = o->author;
    *p++ = 0x1a; p = pv(p, author_size(a));
    if (a->name.n) p = ps(p, 0x0a, a->name);
    if (a->email.n) p = ps(p, 0x12, a->email);
    if (a->id) { *p++ = 0x18; p = pv(p, (uint64_t)(int64_t)a->id); }
  }
  for (size_t i = 0; i < o->nitems; i++) {
    const Item *it = &o->items[i];
    *p++ = 0x22; p = pv(p, item_size(it));
    if (it->id) { *p++ = 0x08; p = pv(p, (uint64_t)it->id); }
    if (it->name.n) p = ps(p, 0x12, it->name);
    for (size_t k = 0; k < it->ntags; k++) p = ps(p, 0x1a, it->tags[k]);
    if (it->price != 0) { *p++ = 0x21; memcpy(p, &it->price, 8); p += 8; }
    if (it->active) { *p++ = 0x28; *p++ = 1; }
    if (it->qty) { *p++ = 0x30; p = pv(p, (uint64_t)(int64_t)it->qty); }
  }
  if (o->ncounts) {
    *p++ = 0x2a; p = pv(p, counts_size(o));
    for (size_t i = 0; i < o->ncounts; i++) p = pv(p, (uint64_t)(int64_t)o->counts[i]);
  }
  *len = (size_t)(p - buf);
  return buf;
}

// ---- decoding
typedef struct { const uint8_t *p, *end; int bad; } R;
static uint64_t rv(R *r) {
  uint64_t v = 0;
  for (int s = 0; s < 64; s += 7) {
    if (r->p >= r->end) { r->bad = 1; return 0; }
    uint8_t b = *r->p++;
    v |= (uint64_t)(b & 127) << s;
    if (b < 128) return v;
  }
  r->bad = 1;
  return 0;
}
static Str rs(R *r) {
  uint64_t n = rv(r);
  Str s = {0, 0};
  if (r->bad || n > (uint64_t)(r->end - r->p)) { r->bad = 1; return s; }
  s.p = malloc(n ? n : 1); memcpy(s.p, r->p, n); s.n = n; r->p += n;
  return s;
}
static void skip(R *r, int wt) {
  if (wt == 0) rv(r);
  else if (wt == 1) r->p += 8;
  else if (wt == 5) r->p += 4;
  else if (wt == 2) { uint64_t n = rv(r); r->p += n; }
  else r->bad = 1;
  if (r->p > r->end) r->bad = 1;
}
static R sub(R *r) {
  uint64_t n = rv(r);
  R s = {r->p, r->p + n, 0};
  if (r->bad || n > (uint64_t)(r->end - r->p)) { r->bad = 1; s.end = s.p; }
  r->p += n;
  return s;
}
static void decode_item(R *r, Item *it) {
  size_t cap = 0;
  while (r->p < r->end && !r->bad) {
    uint64_t k = rv(r);
    switch (k) {
      case 0x08: it->id = (int64_t)rv(r); break;
      case 0x12: free(it->name.p); it->name = rs(r); break;
      case 0x1a:
        if (it->ntags == cap) { cap = cap ? cap * 2 : 4; it->tags = realloc(it->tags, cap * sizeof(Str)); }
        it->tags[it->ntags++] = rs(r); break;
      case 0x21: if (r->end - r->p < 8) r->bad = 1; else { memcpy(&it->price, r->p, 8); r->p += 8; } break;
      case 0x28: it->active = rv(r) != 0; break;
      case 0x30: it->qty = (int32_t)rv(r); break;
      default: skip(r, (int)(k & 7));
    }
  }
}
static int decode(const uint8_t *p, size_t n, Order *o) {
  memset(o, 0, sizeof *o);
  R r = {p, p + n, 0};
  size_t icap = 0, ccap = 0;
  while (r.p < r.end && !r.bad) {
    uint64_t k = rv(&r);
    switch (k) {
      case 0x0a: free(o->title.p); o->title = rs(&r); break;
      case 0x10: o->created = (int64_t)rv(&r); break;
      case 0x1a: {
        R s = sub(&r);
        if (!o->author) o->author = calloc(1, sizeof(Author));
        while (s.p < s.end && !s.bad) {
          uint64_t k2 = rv(&s);
          if (k2 == 0x0a) { free(o->author->name.p); o->author->name = rs(&s); }
          else if (k2 == 0x12) { free(o->author->email.p); o->author->email = rs(&s); }
          else if (k2 == 0x18) o->author->id = (int32_t)rv(&s);
          else skip(&s, (int)(k2 & 7));
        }
        r.bad |= s.bad;
        break;
      }
      case 0x22: {
        if (o->nitems == icap) { icap = icap ? icap * 2 : 4; o->items = realloc(o->items, icap * sizeof(Item)); }
        Item *it = &o->items[o->nitems++];
        memset(it, 0, sizeof *it);
        R s = sub(&r);
        decode_item(&s, it);
        r.bad |= s.bad;
        break;
      }
      case 0x2a: {
        R s = sub(&r);
        while (s.p < s.end && !s.bad) {
          if (o->ncounts == ccap) { ccap = ccap ? ccap * 2 : 8; o->counts = realloc(o->counts, ccap * sizeof(int32_t)); }
          o->counts[o->ncounts++] = (int32_t)rv(&s);
        }
        r.bad |= s.bad;
        break;
      }
      default: skip(&r, (int)(k & 7));
    }
  }
  return !r.bad;
}
static void order_free(Order *o) {
  free(o->title.p);
  if (o->author) { free(o->author->name.p); free(o->author->email.p); free(o->author); }
  for (size_t i = 0; i < o->nitems; i++) {
    free(o->items[i].name.p);
    for (size_t k = 0; k < o->items[i].ntags; k++) free(o->items[i].tags[k].p);
    free(o->items[i].tags);
  }
  free(o->items);
  free(o->counts);
}

static Str S(const char *s) { Str r = {strdup(s), strlen(s)}; return r; }

int main(int argc, char **argv) {
  const char *mode = argv[1];
  long n = atol(argv[2]);
  Order o;
  memset(&o, 0, sizeof o);
  o.title = S("order 12345");
  o.created = 1700000000000LL;
  Author a = {S("Ada Lovelace"), S("ada@example.com"), 42};
  o.author = &a;
  const char *tags[] = {"red", "large", "sale", "new"};
  o.items = calloc(20, sizeof(Item));
  o.nitems = 20;
  for (int i = 0; i < 20; i++) {
    Item *it = &o.items[i];
    char name[32];
    snprintf(name, sizeof name, "item number %d", i);
    it->id = 1000 + i; it->name = S(name); it->price = 9.99 + i; it->active = i % 2 == 0; it->qty = i * 3;
    it->ntags = (size_t)(1 + i % 3);
    it->tags = calloc(it->ntags, sizeof(Str));
    for (size_t k = 0; k < it->ntags; k++) it->tags[k] = S(tags[(i + (int)k) % 4]);
  }
  o.counts = calloc(50, sizeof(int32_t));
  o.ncounts = 50;
  for (int i = 0; i < 50; i++) o.counts[i] = i * 37;
  size_t len;
  uint8_t *bs = encode(&o, &len);
  long total = 0;
  if (strcmp(mode, "enc") == 0) {
    for (long i = 0; i < n; i++) {
      size_t l;
      o.created = i;
      uint8_t *b = encode(&o, &l);
      total += (long)l;
      free(b);
    }
  } else {
    for (long i = 0; i < n; i++) {
      Order d;
      if (!decode(bs, len, &d)) { fprintf(stderr, "bad\n"); return 1; }
      total += (long)(d.nitems + d.ncounts);
      order_free(&d);
    }
  }
  printf("%zu bytes, total %ld\n", len, total);
  if (argc > 3) { FILE *f = fopen(argv[3], "wb"); fwrite(bs, 1, len, f); fclose(f); }
  return 0;
}
