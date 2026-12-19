export {};
declare const t: {
  a?(): string | number; b?(): { a: 1 } | { b: 2 }; c?(): string[] | number; d?(): 1 | 2; e?(): never;
  f(): 1 | 2; g?: () => 1 | 2; h?: { (): 1 | 2 }; i?(): boolean; j?(): "x"; k?(): Date | RegExp;
  p?: { q: 1 | 2 }; r?: { s(): 1 | 2 };
};
const a1 = t.a?.()?.valueOf();
const a2 = t.b?.()?.valueOf();
const a3 = t.c?.()?.valueOf();
const a4 = t.d?.()?.valueOf();
const a5 = t.e?.()?.valueOf();
const a6 = t.f?.()?.valueOf();
const a7 = t.g?.()?.valueOf();
const a8 = t.h?.()?.valueOf();
const a9 = t.i?.()?.valueOf();
const a10 = t.j?.()?.valueOf();
const a11 = t.k?.()?.valueOf();
const a12 = t.p?.q?.valueOf();
const a13 = t.r?.s()?.valueOf();
const a14 = t.r?.s?.()?.valueOf();
const a15 = t.d?.().valueOf();
const a16 = t.f()?.valueOf();
declare const u: { d(): 1 | 2 } | undefined;
const a17 = u?.d()?.valueOf();
declare const unk: unknown;
const a18 = unk! ?? 1;
const a19 = (unk as {})! ?? 1;
if (unk!) {}
