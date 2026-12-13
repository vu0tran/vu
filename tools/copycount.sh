#!/bin/bash
# copycount.sh: count the Str copies a Vu program makes, by the Vu source line that makes them.
#   tools/copycount.sh PROG.vu OUT_BINARY [CC_FLAGS...]    then: VU_CNT=counts.txt OUT_BINARY ARGS
# Every vu_str_copy / vu_str_dup in the program's C is wrapped by a macro that counts it under its
# #line (the Vu file and line; runtime templates count under the C file's own line). A copy of static
# or empty text (cap 0) is counted too, though it costs nothing. Built -O1, so don't time it.
# (Programs with C glue may need -I for their headers, e.g. -Its for vlint.)
set -e
src=$1; out=$2; shift 2
here=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
"$here/vu" build "$src" --emit-c "$tmp/p.c" -o "$tmp/p" > /dev/null
cat > "$tmp/hook.h" <<'EOF'
static unsigned vu_cnt_[200][60000]; static const char *vu_cntf_[200]; static int vu_cntn_;
static void vu_cnt_hit(const char *f, int l){ int i=0; for(;i<vu_cntn_;i++) if(vu_cntf_[i]==f) break; if(i==vu_cntn_){ if(i>=199||l>=60000) return; vu_cntf_[i]=f; vu_cntn_++;} if(l<60000) __atomic_fetch_add(&vu_cnt_[i][l],1,__ATOMIC_RELAXED); }
__attribute__((destructor)) static void vu_cnt_dump(void){ const char*p=getenv("VU_CNT"); if(!p) return; FILE*f=fopen(p,"w"); if(!f)return; for(int i=0;i<vu_cntn_;i++) for(int l=0;l<60000;l++) if(vu_cnt_[i][l]) fprintf(f,"%u %s:%d\n",vu_cnt_[i][l],vu_cntf_[i],l); fclose(f);}
#define vu_str_copy(s) (vu_cnt_hit(__FILE__,__LINE__), vu_str_copy(s))
#define vu_str_dup(s) (vu_cnt_hit(__FILE__,__LINE__), vu_str_dup(s))
EOF
line=$(grep -n "^static inline vu_str vu_str_lend(" "$tmp/p.c" | head -1 | cut -d: -f1)
sed "${line}r $tmp/hook.h" "$tmp/p.c" > "$tmp/q.c"
cc -O1 -w -DVU_PAR -I"$here" -I"$(dirname "$src")" "$@" "$tmp/q.c" -o "$out" -lm -lpthread
rm -rf "$tmp"
echo "built $out: run it with VU_CNT=FILE set, then sort -rn FILE | head"
