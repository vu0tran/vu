declare global {
  namespace Outer { namespace Inner { interface T { v: number } } interface U { u: string } }
  interface Plain { p: boolean }
}
export const a: globalThis.Outer.U = { u: 1 };
export const b: globalThis.Outer.Inner.T = { v: "x" };
export const c: globalThis.Plain = { p: 1 };
export const d: globalThis.Nope.X = 1;
export const e: globalThis.Outer.Missing = 1;
type Q = globalThis.Outer.Inner.T["v"];
export const f: Q = "s";
export const h: globalThis.Outer.Nope.X = 1;
export function k(globalThis: number) { const z: globalThis.Plain = { p: 3 }; return z; }
