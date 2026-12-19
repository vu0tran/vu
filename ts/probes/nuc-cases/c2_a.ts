interface I { a: number }
class K { x = 1 }
declare const i: I;
declare const k: K;
declare const m: Map<string, number>;
declare const p: Promise<number>;
declare const lit: { a: 1 };
declare const d: Date;
declare const rec: Record<string, number>;
declare const re: RegExp;
declare const fnt: (a: number) => string;
declare const uo: I | K;
declare const ia: I & { b: 2 };
declare const ar: readonly number[];
declare const tu: [number, string];
declare const ct: typeof K;
const ol = { a: 1, b: "x" };
if (i) {}
if (k) {}
if (m) {}
if (p) {}
if (lit) {}
if (d) {}
if (rec) {}
if (re) {}
if (fnt) {}
if (uo) {}
if (ia) {}
if (ar) {}
if (tu) {}
if (ct) {}
if (ol) {}
if (i ?? 1) {}
const q1 = i ?? 1;
const q2 = k ?? 1;
const q3 = lit ?? 1;
const q4 = ol ?? 1;
const q5 = fnt ?? 1;
const q6 = i.a ?? 1;
const q7 = ol.a ?? 1;
const q8 = ar[0] ?? 1;
const q9 = tu[0] ?? 1;
const q10 = rec.x ?? 1;
const q11 = rec["x"] ?? 1;
function g(x: I) { return x.a ?? 2; }
const q12 = (i.a) ?? 1;
const q13 = i?.a ?? 1;
const q14 = i!.a ?? 1;
const q15 = fnt(1) ?? 1;
