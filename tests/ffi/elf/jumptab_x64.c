/* built with: clang --target=x86_64-linux-gnu -O2 -ffunction-sections -fno-inline -c */
/* the runtime's part */
int g(int x) { return x * 3 + 1; }
int vu_sw(int k) { switch (k) { case 0: return g(1); case 1: return g(7); case 2: return g(3)+1; case 3: return g(9)*2; case 4: return g(4)-3; case 5: return g(11); default: return 0; } }
/* the glue */
int h(int x) { return x * 5 - 2; }
int glue_sw(int k) { switch (k) { case 0: return h(2); case 1: return h(8); case 2: return h(5)+1; case 3: return h(6)*2; case 4: return h(14)-3; case 5: return h(12); default: return 1; } }
