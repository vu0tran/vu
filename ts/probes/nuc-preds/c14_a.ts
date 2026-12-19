export {};
enum E { A, B }
enum S { X = "x", Y = "" }
declare const e: E;
declare const ea: E.A;
declare const eb: E.B;
declare const sy: S.Y;
declare const sx: S.X;
if (e) {}
if (ea) {}
if (eb) {}
if (sy) {}
if (sx) {}
switch (e) { case E.A: break; case 5 as E: break; }
declare const lit: "a" | "b";
switch (lit) { case "a": break; case "c" as any: break; }
switch (true) { case true: break; }
switch ("a" as const) { case "a": break; }
declare function f(): void;
const v1 = f() ?? 1;
if (f()) {}
declare const fn: (() => void) | undefined;
fn?.();
declare const fn2: () => void;
fn2?.();
declare const ob: { m(): void; o?: () => void };
ob.m?.();
ob.o?.();
ob?.m();
declare function g<T>(x: T): T;
if (g(1)) {}
if (g(null)) {}
function h<T extends string>(x: T) { if (x) {} return x ?? 1; }
function h2<T extends object>(x: T) { if (x) {} return x ?? 1; }
function h3<T extends { a: string }>(x: T) { if (x.a) {} return x.a ?? 1; }
function h4<T extends string | undefined>(x: T) { if (x) {} return x ?? 1; }
function h5<T>(x: T) { if (x) {} return x ?? 1; }
function h6<T extends {}>(x: T) { return x ?? 1; }
class C {
  isS(): this is { s: string } { return true; }
  s?: string;
  m() { if (this) {} if (this.s) {} return this ?? 1; }
}
declare const c: C;
if (c.isS()) {}
declare function isStr(x: unknown): x is string;
declare const str: string;
if (isStr(str)) {}
declare function assertStr(x: unknown): asserts x is string;
assertStr(str);
declare const ro: readonly string[];
if (ro[0]) {}
const v2 = ro[0] ?? 1;
const v3 = ro.find(x => x) ?? 1;
ro.filter(x => true);
ro.some(() => 1);
ro.every(() => "");
ro.find(() => null);
ro.findIndex(() => undefined);
ro.findLast((): never => { throw 1; });
[1, 2].filter(x => x);
[1, 2].filter(Boolean);
declare const set: Set<string>;
if (set) {}
declare const m: Map<string, number>;
const v4 = m.get("a") ?? 1;
if (m.get("a")) {}
declare const nev: never;
const v5 = nev ?? 1;
if (nev) {}
declare const bigl: 0n;
if (bigl) {}
declare const nan: number;
if (nan) {}
declare const negz: -0;
if (negz) {}
const v6 = [] ?? 1;
const v7 = {} ?? 1;
const v8 = (() => 1) ?? 1;
const v9 = `a` ?? 1;
const v10 = /a/ ?? 1;
const v11 = new Date() ?? 1;
const v12 = 1 ?? 2;
const v13 = void 0 ?? 1;
declare let lv: string | null;
lv ??= "a";
lv ||= "b";
lv &&= "c";
declare let lw: string;
lw ??= "a";
lw ||= "b";
lw &&= "c";
