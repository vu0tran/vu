namespace globalThis2 { export interface X { a: 1 } }
export function f(globalThis: { Outer: number }) { const x: globalThis.Outer.U = { u: "" }; return x; }
export const g: globalThis2.X = { a: 2 };
