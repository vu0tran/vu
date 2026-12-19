export function f1<S extends object>(p: Partial<S> | ((s: S) => Partial<S>), s: S) {
  const a = typeof p === "function" ? p(s) : p;
  const n: number = a;
  if (typeof p !== "function") { const m: number = p; }
  if (typeof p === "object") { const o: number = p; } else { const o2: number = p; }
  if (typeof p === "string") { const o3: number = p; }
  if (typeof p === "undefined") { const o4: number = p; }
}
export function f2<T>(x: Readonly<T> | (() => T)) {
  if (typeof x === "function") { const q: number = x; return x(); }
  const r: number = x;
  return x;
}
export function f3<T extends { a: number }>(x: Required<T> | string) {
  if (typeof x === "string") return x.length;
  const z: string = x;
  return x.a;
}
export function f4<T>(x: { -readonly [K in keyof T]: T[K] } | number) {
  switch (typeof x) {
    case "number": return x + 1;
    case "object": { const w: string = x; return 0; }
    default: { const d: string = x; return 1; }
  }
}
export function f6<T>(x: { [K in keyof T]?: T[K][] } | (() => T)) {
  if (typeof x === "function") { const q: number = x; }
}
export function f7<T extends Function>(x: Partial<T> | (() => void)) {
  if (typeof x === "function") { const q: number = x; }
}
