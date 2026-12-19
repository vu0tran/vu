export function f<T extends { a: number }>(x: Required<T>) { const s: string = x.a; return x.a; }
export function g<T extends { a: number }>(x: Partial<T>) { const s: string = x.a; return x.a; }
export function h<T extends { a: number }>(x: Readonly<T>) { const s: string = x.a; return x.a; }
export function i<T extends { a: number }>(x: Pick<T, "a">) { const s: string = x.a; return x.a; }
export function j<T extends { a: number }>(x: { [K in keyof T]: T[K][] }) { const s: string = x.a; return x.a; }
export function m<T extends { a: number }, U extends T>(x: Partial<U>) { const s: string = x.a; }
export function o<T extends { a: () => number }>(x: Readonly<T>) { const s: string = x.a(); }
