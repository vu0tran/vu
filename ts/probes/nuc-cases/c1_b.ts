export {};
declare const s: string;
declare const t: true;
declare const f: false;
declare const os: string | undefined;
declare const o: { a: number };
declare const an: any;
while (t) { break; }
do {} while (f);
for (; t; ) { break; }
const x1 = t ? 1 : 2;
const x2 = !t;
const x3 = t && s;
const x4 = f || s;
const x5 = s && t;
const x6 = os || o;
const x7 = o || os;
const x8 = o && os;
const x9 = !o;
const x10 = !!o;
if (o && s) {}
if (s && o) {}
if (s || o) {}
if (o || s) {}
let y1 = s; y1 ||= "a";
let y2 = o; y2 ||= o;
let y3 = o; y3 &&= o;
let y4 = os; y4 ??= "a";
let y5 = s; y5 ??= "a";
let y6 = null; y6 ??= 1;
const z1 = os ?? "x";
const z2 = s ?? "x";
const z3 = null ?? "x";
const z4 = undefined ?? "x";
const z5 = an ?? "x";
declare const uk: unknown;
const z6 = uk ?? 1;
declare const nv: never;
const z7 = nv ?? 1;
declare const vo: void;
const z8 = vo ?? 1;
const z9 = (o) ?? 1;
const z10 = o.a ?? 1;
