export {};
type L = { aaaaaaaaaaaaaaaa: number; bbbbbbbbbbbbbbbbbbbb: string; cccccccccccccccccccc: boolean; dddddddddddddddddddd: number; eeeeeeeeeeeeeeeeeeee: string };
declare const l: L;
declare const ln: L | null;
declare const ls: { aaaaaaaaaaaaaaaa: number; bbbbbbbbbbbbbbbbbbbb: string; cccccccccccccccccccc: boolean; dddddddddddddddddddd: number; eeeeeeeeeeeeeeeeeeee: string };
if (ls) {}
const a = ls?.aaaaaaaaaaaaaaaa;
const b = ls === undefined;
const c0 = ls ?? 1;
declare function isL(x: unknown): x is { aaaaaaaaaaaaaaaa: number; bbbbbbbbbbbbbbbbbbbb: string; cccccccccccccccccccc: boolean; dddddddddddddddddddd: number; eeeeeeeeeeeeeeeeeeee: string };
if (isL(ls)) {}
declare const arr: number[];
arr.filter(() => ls);
arr.filter((): { aaaaaaaaaaaaaaaa: number; bbbbbbbbbbbbbbbbbbbb: string; cccccccccccccccccccc: boolean; dddddddddddddddddddd: number; eeeeeeeeeeeeeeeeeeee: string } => ls);
const lit = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const d = lit === "b";
if (l) {}
