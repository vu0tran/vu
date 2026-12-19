export function k<T extends { a: number; b?: string }>(x: Partial<T>, y: Required<T>, z: Readonly<T>) { const s: string = x.b; const t: string = y.b; z.a = 1; return x.zz; }
export function l<T extends Record<string, number>>(x: Partial<T>) { const s: string = x.a; }
export function q<T extends { a: number }>(x: { -readonly [K in keyof T]: T[K] }) { x.a = 1; const s: string = x.a; }
