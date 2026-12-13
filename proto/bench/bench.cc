// The same benchmark with protoc's C++ code (libprotobuf 3.21).
#include "bench.pb.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

int main(int argc, char **argv) {
  const char *mode = argv[1];
  long n = atol(argv[2]);
  bench::Order o;
  o.set_title("order 12345");
  o.set_created(1700000000000LL);
  o.mutable_author()->set_name("Ada Lovelace");
  o.mutable_author()->set_email("ada@example.com");
  o.mutable_author()->set_id(42);
  const char *tags[] = {"red", "large", "sale", "new"};
  for (int i = 0; i < 20; i++) {
    bench::Item *it = o.add_items();
    it->set_id(1000 + i);
    it->set_name("item number " + std::to_string(i));
    it->set_price(9.99 + i);
    it->set_active(i % 2 == 0);
    it->set_qty(i * 3);
    for (int k = 0; k < 1 + i % 3; k++) it->add_tags(tags[(i + k) % 4]);
  }
  for (int i = 0; i < 50; i++) o.add_counts(i * 37);
  std::string bs = o.SerializeAsString();
  long total = 0;
  if (strcmp(mode, "enc") == 0) {
    for (long i = 0; i < n; i++) {
      o.set_created(i);
      total += o.SerializeAsString().size();
    }
  } else {
    for (long i = 0; i < n; i++) {
      bench::Order d;
      d.ParseFromString(bs);
      total += d.items_size() + d.counts_size();
    }
  }
  printf("%zu bytes, total %ld\n", bs.size(), total);
  FILE *f = fopen(argc > 3 ? argv[3] : "/dev/null", "wb");
  fwrite(bs.data(), 1, bs.size(), f);
  fclose(f);
}
