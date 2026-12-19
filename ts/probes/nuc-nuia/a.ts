export {};
declare const ar: string[];
declare const tu: [string, number];
declare const rec: Record<string, string>;
declare const ob: { a: { b: string } };
declare const n: number;
declare const k: string;
if (ar[0]) {}
if (tu[0]) {}
if (tu[n]) {}
if (rec[k]) {}
if (rec.x) {}
const a1 = ar[0] ?? "x";
const a2 = tu[0] ?? "x";
const a3 = tu[1] ?? 1;
const a4 = rec.x ?? "x";
const a5 = rec[k] ?? "x";
const a6 = ar[0]?.length;
const a7 = tu[0]?.length;
const a8 = rec[k]?.length;
const a9 = rec.x?.length;
const a10 = ob["a"]?.b;
const a11 = ob.a?.b;
const a12 = ar[0]!?.length;
const a13 = ar.at(0)?.length;
for (const x of ar) { if (x) {} }
const a14 = ar[0] === undefined;
const a15 = tu[0] === undefined;
const a16 = ob["a"] ?? 1;
declare const objs: { a: string }[];
const a17 = objs[0]?.a?.length;
const a18 = objs[0]!.a?.length;
