#include <stdio.h>
#include <stdlib.h>
#include "glued.h"
int glue_value(void); char *glue_show(const char*, int64_t); int64_t glue_sum(int64_t*, int64_t); extern int counter;
int main(void){ int64_t a[3]={1,2,3}; char*e=NULL; char*s=glue_show("ab",-1); int64_t r=ex_boom(a,3,1,&e); int64_t r2;
 int v=glue_value(); printf("%d %d %s %lld %lld %lld %s ", v, counter, s, glue_sum(a,3), ex_len("abc",-1), r, e?e:"-"); free(s); free(e); r2=ex_boom(a,3,9,&e); printf("%lld %.40s", r2, e?e:"-"); free(e); ex_boom(a,0,9,&e); printf(" %s\n", e); free(e); return 0; }
