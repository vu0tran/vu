#include "inc/a.h"
int counter;
static int hidden_helper(void) { return A_VALUE; }
int glue_value(void) { return hidden_helper() + ++counter; }
char *glue_show(const char *s, int64_t n) {
  vu_str in = vu_lib_in(s, n); if (in.len) in.cap = -1;
  T_Item it = fn_make(&in, 7); vu_str o = deep_show(&it);
  char *r = vu_lib_out(o.data, o.len, 1, 1, NULL); drop_Str(&o); drop_S_Item(&it); return r; }
int64_t glue_sum(int64_t *p, int64_t n) { L_Int l = {p, n, 0}; return deep_sum(&l); }
