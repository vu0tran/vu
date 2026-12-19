export function tuple<const T extends readonly unknown[]>(...xs: T): T { return xs; }
export const a = tuple(1, [2], { x: [3] });
export const an: number = a;
export function m<const T extends unknown[]>(...xs: T): T { return xs; }
export const b = m("a", { y: 1 });
export const bn: number = b;
export function wrap<const T extends readonly string[]>(...xs: T): { [K in keyof T]: `<${T[K]}>` } { return xs as any; }
export const w = wrap("a", "b");
export const wn: number = w;
export function u<const T extends readonly unknown[] | []>(...xs: T): T { return xs; }
export const un: number = u(1, 2);
