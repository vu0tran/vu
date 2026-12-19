export {};
declare const a1: object | undefined;
declare const a2: ({ x: number } & { y: number }) | undefined;
declare const a3: symbol | undefined;
declare const a4: void | { x: number };
declare const a5: never;
declare const a6: { x: number } | null | undefined;
declare const a7: (() => number) | undefined;
declare const a8: number[] | undefined;
declare const a9: `a${string}` | undefined;
declare const a10: Uppercase<string> | undefined;
enum E { A = 1 }
declare const a11: E | undefined;
declare const a12: true | undefined;
declare const a13: 1 | undefined;
declare const a14: "" | { x: number };
declare const a15: 0n | { x: number };
function g<T extends { x: number } | undefined>(t: T) { return t && t.x; }
function h<T>(t: T & { x: number } | undefined) { return t && t.x; }
const r1 = a1 && a1.toString();
const r2 = a2 && a2.x;
const r3 = a3 && a3.toString();
const r4 = a4 && a4.x;
const r5 = a5 && a5.x;
const r6 = a6 && a6.x;
const r7 = a7 && a7();
const r8 = a8 && a8.length;
const r9 = a9 && a9.length;
const r10 = a10 && a10.length;
const r11 = a11 && a11.toFixed();
const r12 = a12 && a12.valueOf();
const r13 = a13 && a13.toFixed();
const r14 = a14 && a14.x;
const r15 = a15 && a15.x;
const r16 = !a1 || !a1.toString();
const r17 = !a14 || !a14.x;
declare const big: { x: number } | 0;
const r18 = big && big.x;
