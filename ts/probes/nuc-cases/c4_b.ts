export {};
function f1<T>(x: T) { if (x) {} return x ?? 1; }
function f2<T extends string>(x: T) { if (x) {} return x ?? 1; }
function f3<T extends object>(x: T) { if (x) {} return x ?? 1; }
function f4<T extends object | undefined>(x: T) { if (x) {} return x ?? 1; }
function f5<T extends {}>(x: T) { if (x) {} return x ?? 1; }
function f6<T extends null>(x: T) { if (x) {} return x ?? 1; }
function f7<T extends never>(x: T) { if (x) {} return x ?? 1; }
function f8<T extends true>(x: T) { if (x) {} if (!x) {} }
function f9<T extends { a: 1 }>(x: T) { return x?.a; }
function f10<T extends { a?: 1 }>(x: T) { return x.a?.toFixed(); }
function f11<T extends string[]>(x: T) { return x[0]?.length; }
function f12<T>(x: T & {}) { if (x) {} }
function f13<K extends keyof { a: 1 }>(k: K) { if (k) {} }
function f14<T extends { a: string }>(x: T, k: "a") { if (x[k]) {} return x[k] ?? 1; }
function f15<T extends 0 | 1>(x: T) { if (x) {} }
function f16<T extends unknown>(x: T) { if (x) {} }
function f17<T extends any>(x: T) { if (x) {} }
function f18<T extends string | number>(x: T) { if (x === undefined) {} }
function f19<T extends string>(x: T) { if (x === undefined) {} return x === null; }
function f20<T extends 1>(x: T) { return x === 1; }
