export enum Color { Red = 1, Green = 2 }
export namespace Color {
  export function mix(a: Color, b: Color): number { return a + b; }
  export const Red2 = 5;
  export type Shade = "light" | "dark";
}
export const m = Color.mix(Color.Red, Color.Green);
export const n: number = Color[1];
export const k: number = Color.Red2;
export const bad: string = Color.Red;
export const nope = Color.Blue;
export const sh: Color.Shade = "mid";
type K = keyof typeof Color;
export const kk: K = "Blue";
for (const key in Color) { const v: number = key; }
export const vals = Object.values(Color);
export const vv: string = vals;
namespace N { export const a = 1; }
enum N { X = 2 }
export const q: string = N.a + N.X;
export enum Mixed { A = 1, B = "b" }
export namespace Mixed { export function f() { return 1; } }
export const mx: number = Mixed.B;
export const mf: string = Mixed.f();
