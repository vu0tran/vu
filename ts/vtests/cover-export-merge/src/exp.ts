export function f(x: number) { return x; }
export namespace f { export const tag = "f"; }
export class K { a = 1; }
export namespace K { export const make = () => new K(); }
export const t: number = f.tag;
export const kk: string = K.make().a;
export enum E { A }
export namespace E { export const z = 1; }
export interface I { a: number }
export namespace I { export const d: I = { a: "x" }; }
