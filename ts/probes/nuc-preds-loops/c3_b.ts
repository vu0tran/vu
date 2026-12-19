export {};
declare function isString(x: unknown): x is string;
declare function isNum(x: unknown): x is number;
declare function assertStr(x: unknown): asserts x is string;
declare function assertTruthy(x: unknown): asserts x;
declare function assertTruthy2(a: number, x: unknown): asserts x;
declare const s: string;
declare const u: unknown;
declare const n: string | number;
declare const o: { a: 1 };
declare const nl: string | null;
if (isString(s)) {}
if (isString(u)) {}
if (isString(n)) {}
if (isNum(s)) {}
assertStr(s);
assertStr(n);
assertTruthy(o);
assertTruthy(nl);
assertTruthy(null);
assertTruthy2(1, o);
assertTruthy(s);
const lit = isString("a");
class C { isS(x: unknown): x is string { return true; } m() { if (this.isS(s)) {} } }
declare const c: C;
c.isS(s);
isString(...[s]);
function f<T>(x: T, g: (y: unknown) => y is T) { g(x); }
declare function isStrArr(x: unknown): x is string[];
declare const sa: string[];
isStrArr(sa);
declare function isThis(this: void, x: unknown): x is string;
isThis(s);
