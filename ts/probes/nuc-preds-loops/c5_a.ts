export {};
declare const arr: string[];
arr.filter((x): x is string => true);
declare function isString(x: unknown): x is string;
declare const s: string;
if (isString(s)) {}
const f = (x: string): x is string => true;
declare const ob: { a: 1 };
declare function assertTruthy(x: unknown): asserts x;
assertTruthy(ob);
function g(x: string): x is string { return true; }
const h = function (x: number | string): x is number { return true; };
class C { m(x: string): x is string { return true; } }
declare function dd(x: string): x is string;
type FT = (x: string) => x is string;
arr.filter(function (x): x is string { return true; });
arr.find((x): x is "a" => true);
function asrt(x: string): asserts x is string {}
function th(this: string): this is string { return true; }
arr.filter((x, i): i is number => true);
