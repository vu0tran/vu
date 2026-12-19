type G<T> = { [K in keyof T as `get${Capitalize<string & K>}`]: () => T[K] };
type S<T> = { [K in keyof T as `set${Capitalize<K & string>}`]: (v: T[K]) => void };
type Up<T> = { [K in keyof T as Uppercase<K & string>]: T[K] };
type Lo<T> = { [K in keyof T as `on${Lowercase<string & K>}`]: T[K] };
type Un<T> = { [K in keyof T as Uncapitalize<K & string>]: T[K] };
interface P { name: string; Age: number; 0: boolean; [Symbol.iterator]: () => void }
declare const g: G<P>; declare const s: S<P>; declare const u: Up<P>; declare const l: Lo<P>; declare const un: Un<P>;
export const a1: number = g.getName();
export const a2: string = g.getAge();
export const a3 = g.get0;
s.setName(1);
export const a4: string = u.NAME;
export const a5: string = u.AGE;
export const a6: number = l.onname;
export const a7: number = un.age;
export const a8 = un.Age;
export function mk<T extends object>(o: T): G<T> { return o as any; }
export const a9: number = mk({ x: "s" }).getX();
type GG<T> = keyof G<T>;
export const a10: GG<P> = "getNope";
export function gen<T, K extends keyof T & string>(k: K): `get${Capitalize<K>}` { return `get${k}` as any; }
export const a11: number = gen<P, "name">("name");
export function gen2<K extends string>(k: K): Capitalize<string & K> { return k as any; }
export const a12: number = gen2("abc");
export function gen3<K>(k: K): Capitalize<string & K> { const r: number = k as unknown as Capitalize<string & K>; return r as any; }
